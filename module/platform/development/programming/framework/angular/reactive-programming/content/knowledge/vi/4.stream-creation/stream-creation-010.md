# Thiết kế initial value bằng `startWith` theo ý nghĩa nghiệp vụ

> **Chương:** Nguồn và tạo luồng  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Khi giao diện mới mở, một luồng RxJS có thể **chưa phát giá trị**. Điều đó không có nghĩa là giá trị nghiệp vụ của nó bằng `null`, `[]`, `false` hay `0`. Toán tử `startWith` cho phép phát một hoặc nhiều giá trị **ngay khi có subscription, trước các thông báo từ nguồn**, nhưng giá trị được phát phải phản ánh đúng điều ứng dụng đang biết.

Ví dụ, với bộ lọc danh mục, giá trị ban đầu `'all'` có thể có nghĩa chính xác là “hiển thị tất cả”. Với danh sách đơn hàng tải từ server, `[]` lại có nghĩa “đã tải và không có đơn hàng”, trong khi lúc mới mở trang ta mới biết “chưa có kết quả”. Dùng `startWith([])` ở đây có thể hiển thị nhầm “Không có đơn hàng” trước khi HTTP trả lời.

Một thiết kế đúng phải trả lời đồng thời ba câu hỏi:

1. **Giá trị khởi đầu biểu thị sự thật nghiệp vụ nào?** Nó là mặc định được chấp nhận, dữ liệu đang có, chưa biết dữ liệu, hay một lệnh tải?
2. **Ai cần nhận giá trị ấy, vào thời điểm nào?** Mỗi subscriber mới hay chỉ một lần khi feature khởi tạo? Có cần mở khóa `combineLatest`, render trước HTTP hoặc đồng bộ FormControl?
3. **Giá trị khởi đầu ảnh hưởng đến luồng tiếp theo thế nào?** Nó có kích hoạt HTTP, tính tổng, xác thực, thông báo, hoặc hành động ghi dữ liệu ngoài ý muốn không?

Sau bài này, người học có thể chọn seed đúng nghĩa, đặt `startWith` đúng vị trí trong pipeline, kết hợp với Signals/Angular FormControl/NgRx, tránh trạng thái giả và viết kiểm thử cho hành vi khởi tạo.

## 1. `startWith` thực sự làm gì?

`startWith(initial)` trả về Observable mới. Khi có người đăng ký, Observable mới phát `initial` trước, sau đó chuyển các thông báo từ nguồn theo thứ tự của nguồn. Với cách dùng thông thường, giá trị đầu phát **đồng bộ trong quá trình subscribe**.

~~~ts
import { Subject, startWith } from 'rxjs';

const events$ = new Subject<string>();
const state$ = events$.pipe(startWith('ready'));

console.log('A. Trước subscribe');
const subscription = state$.subscribe(value => {
  console.log('next:', value);
});
console.log('B. Sau subscribe');

events$.next('updated');
subscription.unsubscribe();
~~~

Thứ tự:

~~~text
A. Trước subscribe
next: ready
B. Sau subscribe
next: updated
~~~

Lệnh `startWith('ready')` **không gọi** `events$.next('ready')`; giá trị chỉ xuất hiện ở pipeline đã gắn operator. Các subscriber đăng ký thẳng vào `events$` không nhận nó. Nếu có một subscriber mới vào `state$`, subscriber ấy cũng nhận một seed `'ready'` của riêng mình.

Đặc tính quan trọng:

- `startWith` thêm **thông báo mở đầu** vào luồng; nó không biến một Observable thành kho lưu trạng thái có thể sửa được.
- Nó **không chờ HTTP hay Promise** trước khi phát seed. Nếu seed sai nghĩa, giao diện có thể hiện trạng thái sai ngay lập tức.
- Nó **không tự ngăn lỗi**: nguồn có thể `error` sau seed.
- Nó **không giữ giá trị mới nhất** cho subscriber đến muộn; điều đó cần nguồn state hoặc một cơ chế cache/replay thích hợp.
- Nếu nguồn rỗng và hoàn tất, luồng sau `startWith` vẫn phát seed rồi `complete`.

### 1.1. Một hay nhiều seed

~~~ts
import { EMPTY, of, startWith } from 'rxjs';

of('server').pipe(
  startWith('initial')
).subscribe(console.log);
// initial, server

EMPTY.pipe(
  startWith('initial')
).subscribe({
  next: console.log,
  complete: () => console.log('done')
});
// initial, done
~~~

`startWith('initial', 'another')` có thể phát nhiều seed theo thứ tự. Nhưng nếu “khởi tạo” là một quá trình nhiều bước như `idle → loading → success`, hãy mô hình hóa **chuyển trạng thái rõ ràng**, đừng thêm nhiều giá trị không có ý nghĩa nghiệp vụ chỉ để tạo hiệu ứng thị giác.

### 1.2. `startWith` khác với giá trị mặc định trong code

~~~ts
let current = 'all';

// Đây là biến JavaScript, không có sự kiện nào được gửi cho subscriber.
const selectedCategory = current;

// Đây là một thông báo của luồng, subscriber nhận được ngay.
const selectedCategory$ = categoryChanges$.pipe(
  startWith(current)
);
~~~

Một giá trị khởi đầu của biến và một thông báo mở đầu của Observable **có thể cùng mô tả trạng thái**, nhưng chúng không thực hiện cùng công việc. Thông báo trong stream có thể kích hoạt `map`, `switchMap`, `combineLatest`, side effect và cả HTTP.

## 2. Chọn giá trị dựa trên ý nghĩa nghiệp vụ

### 2.1. Ba loại giá trị khởi đầu cần phân biệt

| Trạng thái thật lúc khởi tạo | Ví dụ | Cách biểu diễn gợi ý |
| --- | --- | --- |
| **Đã biết giá trị hợp lệ** | Form chọn danh mục mặc định là “Tất cả” | `'all'` hoặc giá trị từ `FormControl.value` |
| **Đã biết là không có dữ liệu** | Giỏ hàng mới được xác nhận trống | `[]` hoặc `{ items: [] }` với ngữ cảnh rõ |
| **Chưa biết kết quả** | Chưa tải đơn hàng từ server | `{ status: 'loading' }`, `{ status: 'idle' }` hoặc trạng thái `unknown` tùy quy trình |

Chọn `'loading'` nếu việc tải **đang bắt đầu hoặc thực sự đang diễn ra**. Chọn `'idle'` nếu còn chờ người dùng thao tác; chọn `'unknown'` nếu chưa có căn cứ để khẳng định một giá trị. Chỉ dùng `[]` khi chính giá trị danh sách rỗng đã là điều hệ thống biết hoặc mặc định nghiệp vụ.

### 2.2. Lỗi điển hình: nhầm “chưa tải” thành “không có kết quả”

~~~ts
import { startWith } from 'rxjs';

// API Observable sẽ phát danh sách khi HTTP hoàn thành.
const orders$ = http.get<Order[]>('/api/orders');

// Dễ gây hiểu nhầm: [] được xem như đã tải và không có đơn nào.
const misleading$ = orders$.pipe(startWith([] as Order[]));
~~~

Nếu template chỉ dựa vào `orders.length === 0` để hiển thị “Bạn chưa có đơn hàng”, nó sẽ hiện câu này ngay khi chờ HTTP. Nếu dữ liệu thuộc tài khoản mới đăng nhập, điều đó không phản ánh một kết quả có thật.

Thiết kế nên phân biệt các trạng thái:

~~~ts
import { catchError, map, of, startWith } from 'rxjs';

interface Order {
  id: number;
  total: number;
}

type LoadOrdersState =
  | { status: 'loading' }
  | { status: 'success'; orders: Order[] }
  | { status: 'error'; message: string };

const ordersState$ = http.get<Order[]>('/api/orders').pipe(
  map(orders => ({
    status: 'success',
    orders
  } as LoadOrdersState)),
  startWith({ status: 'loading' } as LoadOrdersState),
  catchError(() => of<LoadOrdersState>({
    status: 'error',
    message: 'Không tải được đơn hàng.'
  }))
);
~~~

Chỉ nhánh `success` với `orders.length === 0` mới được hiểu là **đã tải và trống**. Khi lỗi, không giả vờ rằng dữ liệu rỗng là kết quả thành công. Kiểu phân biệt bằng `status` cũng cho phép TypeScript kiểm tra dữ liệu nào tồn tại ở mỗi trạng thái.

### 2.3. Khác biệt giữa `null`, `undefined`, `[]`, `0` và `false`

Các giá trị này không thể hoán đổi tùy tiện:

- `null`: có thể là “người dùng chủ ý không chọn gì”, nhưng chỉ khi hợp đồng dữ liệu nói vậy.
- `undefined`: thường là “chưa cung cấp giá trị” ở tầng kỹ thuật; dùng làm state nghiệp vụ dễ nhập nhằng nếu không có quy ước rõ.
- `[]`: danh sách có **0 phần tử**, khác với chưa biết danh sách.
- `0`: số lượng hay giá trị số bằng **0**; khác với số liệu chưa tải.
- `false`: khẳng định một điều kiện là **sai**; khác với quyền truy cập chưa được xác thực.

Ví dụ nghiêm trọng: `canApprove$.pipe(startWith(false))` có thể phù hợp nếu ứng dụng cố ý **khóa nút khi chưa có quyết định**. Nhưng seed `false` không đồng nghĩa với việc server đã xác nhận “người dùng không có quyền”. Nếu cần phân biệt, hãy dùng `'checking' | 'allowed' | 'denied'`; UI giữ nút disabled trong trạng thái `checking`, đồng thời giải thích đúng lý do cho người dùng.

## 3. Ngữ cảnh quyết định `startWith` có phù hợp hay không

### 3.1. Bộ lọc có mặc định rõ ràng

Giả sử trang sản phẩm mở với danh mục **Tất cả** và cách sắp xếp **Mới nhất**. Giá trị mặc định được xác định bởi yêu cầu sản phẩm, nên phát ngay là đúng:

~~~ts
import { Subject, combineLatest, map, startWith } from 'rxjs';

type Category = 'all' | 'book' | 'course';
type Sort = 'newest' | 'price-asc';

const categoryChanges$ = new Subject<Category>();
const sortChanges$ = new Subject<Sort>();

const viewSettings$ = combineLatest([
  categoryChanges$.pipe(startWith('all' as Category)),
  sortChanges$.pipe(startWith('newest' as Sort))
]).pipe(
  map(([category, sort]) => ({ category, sort }))
);

viewSettings$.subscribe(console.log);
// Ngay khi subscribe: { category: 'all', sort: 'newest' }
~~~

Nếu thiếu `startWith` và các nguồn là `Subject` chưa phát lần nào, `combineLatest` **chưa có đủ giá trị** để phát bộ lọc đầu tiên. Ở ví dụ này, hai giá trị mặc định thực sự tồn tại nên phát chúng giúp giao diện hoạt động đúng ngay khi mở.

### 3.2. Dữ liệu server chưa đến không có mặc định hợp lệ

Giả sử danh sách giá bán chỉ lấy từ server, còn bộ lọc danh mục có giá trị mặc định. Có thể seed **bộ lọc**, nhưng không tùy tiện seed danh sách giá:

~~~ts
const selectedCategory$ = categoryChanges$.pipe(
  startWith('all' as Category)
);

const prices$ = api.loadPrices(); // Chưa có giá trước phản hồi.

const pricedList$ = combineLatest([
  prices$,
  selectedCategory$
]).pipe(
  map(([prices, category]) =>
    category === 'all'
      ? prices
      : prices.filter(item => item.category === category)
  )
);
~~~

`pricedList$` chờ cho đến khi `prices$` có phản hồi đầu tiên. Điều đó **đúng** nếu không được phép hiển thị danh sách trước khi tải dữ liệu. Nếu UI cần thông báo loading, hãy bổ sung một **luồng trạng thái tải** hoặc xử lý trạng thái riêng; đừng giả danh sách trống chỉ để ép `combineLatest` phát sớm.

### 3.3. Một seed có thể gây side effect: cân nhắc trước

~~~ts
import { startWith, switchMap } from 'rxjs';

const request$ = filterChanges$.pipe(
  startWith({ category: 'all' }),
  switchMap(filter => http.get<Product[]>('/api/products', {
    params: { category: filter.category }
  }))
);
~~~

Việc đăng ký `request$` sẽ phát bộ lọc mặc định và **gửi HTTP ngay**. Đây là đúng khi sản phẩm cần tải danh sách ở lần mở đầu. Nhưng nếu chính sách nghiệp vụ là “chỉ tìm khi người dùng bấm Tìm”, việc dùng `startWith` tại đây tạo một request ngoài ý muốn. Khi đó hãy khởi tạo bộ lọc trong UI, nhưng chỉ đưa **sự kiện Submit** vào luồng gọi API.

Không dùng `startWith` như thủ thuật để “làm mọi Observable chạy ngay”. Một giá trị khởi đầu luôn có tác động đến các operator phía sau và phải có ý nghĩa đối với người tiêu thụ.

## 4. Vị trí của `startWith` quyết định ý nghĩa giá trị đầu

Các operator RxJS chạy theo thứ tự trong `pipe(...)`. Cùng một seed có thể được xử lý bởi operator phía sau hoặc đi thẳng tới subscriber, tùy vị trí `startWith`.

### 4.1. Trước hay sau `map`?

~~~ts
import { Subject, map, startWith } from 'rxjs';

const numbers$ = new Subject<number>();

numbers$.pipe(
  startWith(2),
  map(value => value * 10)
).subscribe(value => console.log('A:', value));
// A: 20

numbers$.pipe(
  map(value => value * 10),
  startWith(2)
).subscribe(value => console.log('B:', value));
// B: 2

numbers$.next(3);
// A: 30
// B: 30
~~~

Trường hợp **A** coi `2` là giá trị **ở miền đầu vào** và đưa nó qua `map`. Trường hợp **B** coi `2` là giá trị **đã ở miền đầu ra**. Nếu pipeline chuyển danh sách API sang ViewModel, đặt seed không tương thích với kiểu ViewModel có thể gây lỗi kiểu hoặc làm giao diện hiểu sai dữ liệu.

### 4.2. Trước hay sau `filter`?

~~~ts
import { filter, of, startWith } from 'rxjs';

of('book').pipe(
  startWith(''),
  filter(value => value.length > 0)
).subscribe(console.log);
// Chỉ phát "book": seed "" bị lọc.

of('book').pipe(
  filter(value => value.length > 0),
  startWith('')
).subscribe(console.log);
// Phát "" rồi "book".
~~~

Không có vị trí nào luôn đúng. Nếu UI phải thể hiện một ô tìm kiếm **đang rỗng** thì `''` là một trạng thái hợp lệ. Nếu người tiêu thụ chỉ xử lý từ khóa **không rỗng**, hãy giữ việc lọc ở nơi phù hợp và tránh ép người tiêu thụ nhận dữ liệu không thuộc miền của nó.

### 4.3. Trước hay sau `debounceTime`?

Trong ứng dụng tìm kiếm, người dùng muốn **hiển thị ngay bộ lọc hiện tại**, nhưng các lần gõ tiếp theo cần được chờ 300 ms.

~~~ts
import { debounceTime, startWith } from 'rxjs';

// Hiển thị giá trị ban đầu ngay; chỉ các thay đổi mới bị debounce.
const immediateInitial$ = control.valueChanges.pipe(
  debounceTime(300),
  startWith(control.value)
);

// Giá trị ban đầu cũng bị trì hoãn bởi debounce.
const delayedInitial$ = control.valueChanges.pipe(
  startWith(control.value),
  debounceTime(300)
);
~~~

Nếu yêu cầu “giá trị mặc định phải xuất hiện trước khi HTTP trả về”, phiên bản đầu thường phù hợp hơn. Tuy nhiên, nếu subscriber phía sau gắn `switchMap` gọi API, seed đầu vẫn có thể **kích hoạt request** ngay. Quyết định phát giá trị đầu và quyết định **được phép gọi API** phải được xem cùng nhau.

### 4.4. `startWith` bên trong hay bên ngoài `switchMap`?

Với cùng một màn hình tải dữ liệu nhiều lần, điều quan trọng là **mỗi request mới** phải chuyển về trạng thái loading, không chỉ lần đăng ký đầu.

~~~ts
import { catchError, map, of, startWith, switchMap } from 'rxjs';

type ListState =
  | { kind: 'loading' }
  | { kind: 'success'; items: Product[] }
  | { kind: 'error'; message: string };

// refresh$ là luồng kích hoạt tải lại; api.loadProducts() trả Observable.
const state$ = refresh$.pipe(
  switchMap(() => api.loadProducts().pipe(
    map(items => ({
      kind: 'success',
      items
    } as ListState)),
    startWith({ kind: 'loading' } as ListState),
    catchError(() => of<ListState>({
      kind: 'error',
      message: 'Tải sản phẩm thất bại.'
    }))
  ))
);
~~~

Trong đoạn này, **mỗi lần** `refresh$` phát sự kiện, `switchMap` tạo inner Observable mới. Inner phát `loading` trước rồi mới nhận dữ liệu HTTP. `catchError` đặt trong inner để lần refresh sau vẫn được xử lý sau lỗi.

Nếu chuyển `startWith({ kind: 'loading' })` **ra ngoài** `switchMap`, nó chỉ seed lúc subscription vào pipeline ngoài bắt đầu; các lần refresh sau không tự chuyển loading. Lưu ý ở ví dụ này, `refresh$` phải có một sự kiện mở đầu riêng nếu muốn tự tải ngay khi trang mở; đừng mặc định `startWith(loading)` ở inner sẽ kích hoạt HTTP khi chưa có trigger.

### 4.5. Phân biệt `scan` seed với `startWith` seed

`scan(reducer, initialAccumulator)` dùng giá trị đầu làm **trạng thái tích lũy bên trong**, nhưng không tự phát nó nếu nguồn chưa có sự kiện:

~~~ts
import { Subject, scan, startWith } from 'rxjs';

const clicks$ = new Subject<void>();

const count$ = clicks$.pipe(
  scan(count => count + 1, 0),
  startWith(0)
);

count$.subscribe(console.log); // 0 ngay
clicks$.next();                  // 1
clicks$.next();                  // 2
~~~

Hai giá trị `0` ở `scan(..., 0)` và `startWith(0)` có vai trò khác nhau: một để tính toán, một để **thông báo trạng thái ban đầu**. Với reducer nhận event có kiểu riêng, đừng đẩy seed state vào stream event chỉ để `scan` tính toán; điều đó có thể tạo một event giả.

## 5. Giá trị ban đầu có thể bị cũ khi đăng ký muộn

### 5.1. Bẫy `startWith(control.value)` được tính một lần

Trong Angular, `FormControl.valueChanges` thường **không tự phát giá trị hiện tại khi có subscription mới**. Kết hợp với `startWith(control.value)` là hợp lý, nhưng thời điểm **đọc** `control.value` rất quan trọng:

~~~ts
import { FormControl } from '@angular/forms';
import { startWith } from 'rxjs';

const control = new FormControl('first', { nonNullable: true });
const values$ = control.valueChanges.pipe(startWith(control.value));

// Đổi FormControl trước khi ai đăng ký, không phát valueChanges.
control.setValue('second', { emitEvent: false });

values$.subscribe(console.log);
// "first" — seed đã được chụp khi tạo values$, bị cũ.
~~~

Lý do: đối số truyền cho `startWith(...)` đã được **đánh giá khi xây dựng pipeline**, trong khi giá trị ấy chỉ được phát khi subscribe. Với subscription đến muộn, nó có thể không còn phản ánh state hiện tại.

### 5.2. Dùng `defer` khi seed phải được đọc tại thời điểm subscribe

~~~ts
import { defer, startWith } from 'rxjs';

const currentValues$ = defer(() =>
  control.valueChanges.pipe(startWith(control.value))
);

currentValues$.subscribe(console.log);
// "second" — đọc control.value ngay khi subscriber đăng ký.
~~~

`defer` tạo lại phần Observable bên trong cho **mỗi subscription**, nên `control.value` được đọc ở thời điểm đăng ký. Khi dùng cùng FormControl ở nhiều vị trí có thời điểm khởi tạo khác nhau, đây là cách thể hiện rõ ý định: “gửi giá trị **hiện tại khi bắt đầu quan sát**”.

Tuy vậy, `defer` không tự giải quyết mọi race condition ngoài Observable. Nếu một nguồn khác cập nhật state ở giữa việc đọc và thời điểm lắng nghe, cần kiểm tra đặc tính đồng bộ/đa luồng của nguồn đó và chọn cơ chế state có tính nhất quán phù hợp.

### 5.3. Nhiều subscriber và `shareReplay`: seed có thể lặp

~~~ts
import { map, shareReplay, startWith } from 'rxjs';

type RequestState =
  | { status: 'loading' }
  | { status: 'success'; items: Product[] };

const sharedState$ = api.loadProducts().pipe(
  map(items => ({
    status: 'success', items
  } as RequestState)),
  startWith({ status: 'loading' } as RequestState),
  shareReplay({ bufferSize: 1, refCount: true })
);

const alwaysSeeded$ = api.loadProducts().pipe(
  map(items => ({
    status: 'success', items
  } as RequestState)),
  shareReplay({ bufferSize: 1, refCount: true }),
  startWith({ status: 'loading' } as RequestState)
);
~~~

Trong `sharedState$`, `startWith` đứng **trước** tầng chia sẻ; subscriber đến muộn có thể nhận state thành công được cache, không cần trải qua một loading giả khi cache còn hiệu lực.

Trong `alwaysSeeded$`, `startWith` đứng **sau** tầng chia sẻ; **mỗi subscriber** sẽ nhận `loading` trước, ngay cả khi phần chia sẻ đã có giá trị thành công để replay. Đây có thể là hành vi cố ý ở một số giao diện, nhưng thường làm hiển thị lại trạng thái chờ không có thật.

Hành vi cache khi không còn subscriber còn phụ thuộc `refCount`, thời điểm nguồn complete/error và lifecycle của service. `shareReplay` không phải giải pháp mặc định cho mọi state; cần xác định ai sở hữu dữ liệu và khi nào cần làm mới.

## 6. Sơ đồ trạng thái rõ nghĩa quan trọng hơn giá trị khởi đầu tiện tay

Với một thao tác tải dữ liệu, có thể thiết kế các trạng thái:

~~~mermaid
flowchart TD
  A["idle: chưa yêu cầu tải"] -->|người dùng bấm Tải| B["loading: đang chờ API"]
  B -->|HTTP thành công| C["success: có dữ liệu, kể cả []"]
  B -->|HTTP thất bại| D["error: có thông báo lỗi"]
  C -->|làm mới| B
  D -->|thử lại| B
~~~

Với màn hình **tự tải ngay khi mở**, state mở đầu có thể là `loading` và bỏ qua `idle`; với màn hình **chờ người dùng nhấn nút**, state ban đầu là `idle`. Không có “initial value chuẩn cho mọi HTTP”.

Ví dụ type khuyến khích sự phân biệt:

~~~ts
type RemoteData<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; message: string };
~~~

Nếu yêu cầu **giữ dữ liệu cũ khi làm mới**, mở rộng mô hình thành `{ status: 'refreshing'; data: T }`. Khi đó UI phân biệt được “đã có dữ liệu đang làm mới” với “chưa bao giờ tải”. Đừng chỉ đưa `[]` hoặc `null` vào `startWith` và hy vọng mọi component tự suy luận đúng.

## 7. Ví dụ Angular: initial value cho tìm kiếm có kiểm soát

Xét một màn hình tìm sản phẩm với những quy tắc:

- Input bắt đầu bằng chuỗi rỗng; trước khi người dùng nhập, UI ở trạng thái **idle** và không gọi API.
- Khi từ khóa khác rỗng xuất hiện, đợi người dùng ngừng gõ 300 ms: trạng thái **debouncing**.
- Sau 300 ms, bắt đầu HTTP và chuyển thành **loading**.
- Chỉ dùng kết quả của từ khóa mới nhất; từ khóa mới hủy timer/HTTP cũ.
- HTTP thành công có thể trả `[]` thật (hiển thị “Không có sản phẩm”); HTTP lỗi chuyển sang **error** và vẫn cho phép tìm tiếp.

Nếu chỉ dùng `startWith([])` cho kết quả, ứng dụng sẽ không phân biệt được *chưa tìm* với *tìm thành công nhưng không có sản phẩm*. Vì thế ví dụ dùng một kiểu state phân biệt từng giai đoạn.

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, defer, distinctUntilChanged,
  map, of, startWith, switchMap, timer
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'debouncing' }
  | { status: 'loading' }
  | { status: 'success'; products: Product[] }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input
      type="search"
      [formControl]="query"
      aria-label="Tìm sản phẩm"
    />

    @let view = state();
    @switch (view.status) {
      @case ('idle') {
        <p>Nhập từ khóa để tìm sản phẩm.</p>
      }
      @case ('debouncing') {
        <p>Đang chờ bạn nhập xong...</p>
      }
      @case ('loading') {
        <p>Đang tải kết quả...</p>
      }
      @case ('success') {
        @for (product of view.products; track product.id) {
          <p>{{ product.name }}</p>
        } @empty {
          <p>Không có sản phẩm phù hợp.</p>
        }
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  private readonly query$ = defer(() =>
    this.query.valueChanges.pipe(
      startWith(this.query.value),
      map(value => value.trim()),
      distinctUntilChanged()
    )
  );

  private readonly state$ = this.query$.pipe(
    switchMap(query => {
      if (!query) {
        return of<SearchState>({ status: 'idle' });
      }

      return timer(300).pipe(
        switchMap(() =>
          this.http.get<Product[]>('/api/products', {
            params: { q: query }
          }).pipe(
            map(products => ({
              status: 'success',
              products
            } as SearchState)),
            startWith({ status: 'loading' } as SearchState)
          )
        ),
        startWith({ status: 'debouncing' } as SearchState),
        catchError(() => of<SearchState>({
          status: 'error',
          message: 'Không tải được kết quả, hãy thử lại.'
        }))
      );
    })
  );

  // Nhánh query rỗng phát idle đồng bộ;
  // nhánh có query phát debouncing đồng bộ.
  readonly state = toSignal(this.state$, { requireSync: true });
}
~~~

Ví dụ dùng cú pháp control flow/`@let` của Angular hiện đại. Ứng dụng cần cấu hình `HttpClient` (ví dụ `provideHttpClient()` trong application providers); endpoint `/api/products` được giả định trả về `Product[]`.

**Các vị trí `startWith` đều có lý do riêng:**

1. `startWith(this.query.value)` trong `defer`: cung cấp **giá trị đang có của FormControl tại thời điểm đăng ký**. Nếu chưa nhập gì, nó đúng là `''`, mang nghĩa *chưa đặt từ khóa*.
2. `startWith({ status: 'debouncing' })` sau `timer(300)`: thông báo ngay rằng luồng mới đã nhận đầu vào và đang chờ thời gian gõ, trong khi timer chưa phát.
3. `startWith({ status: 'loading' })` nằm trong Observable HTTP: chỉ thông báo **loading khi chuẩn bị đăng ký request**, sau khi thời gian chờ đã qua.
4. `map(... success ...)` giữ đúng `products: []` nếu server thực sự trả danh sách rỗng; UI hiển thị trạng thái “không có sản phẩm” **chỉ sau success**.
5. `catchError` nằm trong nhánh inner của `switchMap` ngoài: lỗi được đổi thành state lỗi, không khiến luồng nhập từ khóa chết; người dùng có thể thử lại.

Vì mỗi nhánh của `switchMap` ngoài đều phát ít nhất một giá trị **đồng bộ**, `toSignal(..., { requireSync: true })` được dùng có chủ đích. Nếu về sau thêm `observeOn(asyncScheduler)` **sau** toàn bộ pipeline hoặc xóa những seed bảo đảm, thuộc tính này có thể không còn đúng. Khi không thể bảo đảm phát đồng bộ, hãy dùng `toSignal(state$, { initialValue: initialState })`.

**Điểm cần hiểu về hủy:** `switchMap` ngoài hủy luồng timer hoặc HTTP của từ khóa trước **ngay khi từ khóa mới đến**, tránh kết quả cũ ghi đè state mới. Unsubscribe HTTP thường hủy request phía client; không suy ra server đã hoàn tác tác vụ. Tìm kiếm là thao tác đọc nên ngữ nghĩa “chỉ kết quả mới nhất” phù hợp; với thanh toán/ghi dữ liệu, cần chọn concurrency operator khác theo nghiệp vụ.

### 7.1. `toSignal(initialValue)` và `startWith` khác nhau

Một lựa chọn Angular khác:

~~~ts
const state = toSignal(source$, {
  initialValue: { status: 'idle' } as SearchState
});
~~~

`initialValue` ở đây là **giá trị Angular Signal trả về trước khi Observable phát giá trị đầu tiên**. Nó **không thêm một thông báo vào source$**; các subscriber RxJS khác không nhận được seed này, và `combineLatest` phía trước `toSignal` cũng không được “mở khóa”.

Ngược lại:

~~~ts
const state = toSignal(
  source$.pipe(startWith({ status: 'idle' } as SearchState)),
  { requireSync: true }
);
~~~

`startWith` tạo một thông báo thật trong pipeline RxJS; mọi operator **phía sau** và subscriber vào pipeline ấy có thể xử lý nó. Hãy chọn `initialValue` khi chỉ cần một giá trị hiển thị trước thông báo đầu tiên, hoặc chọn `startWith` khi **chính luồng sự kiện** phải nhận trạng thái khởi đầu.

### 7.2. Khi nào dùng `AsyncPipe`?

Nếu template đọc trực tiếp một Observable và không cần truy cập dạng Signal trong logic component, có thể dùng `AsyncPipe`. Khi đó một giá trị seed bằng `startWith` giúp template sớm có state hợp lệ, nhưng `AsyncPipe` tự quản lý subscription và cleanup. Đừng vừa dùng `AsyncPipe` trên cùng một HTTP Observable cold vừa tạo `toSignal` khác từ nó mà không xem xét việc **đăng ký hai lần có thể tạo hai HTTP request**.

Khi một stream cần được chia sẻ bởi nhiều consumer, hãy quyết định rõ cơ chế lưu/chia sẻ theo vòng đời feature, thay vì giả định `startWith` biến nó thành state dùng chung.

## 8. So sánh với các cơ chế khởi tạo khác

| Cơ chế | Giá trị đầu xuất hiện ở đâu? | Có lưu trạng thái mới nhất? | Khi nào nên dùng? |
| --- | --- | --- | --- |
| `startWith(seed)` | Thông báo RxJS gửi cho **mỗi subscription** vào pipeline | Không | Đặt giá trị nghiệp vụ hợp lệ lúc bắt đầu quan sát hoặc khởi tạo trạng thái của mỗi request |
| `toSignal(source$, { initialValue })` | Giá trị Signal đọc trước thông báo đầu | Signal giữ giá trị gần nhất đã nhận | Angular cần giá trị hiển thị ban đầu; không muốn phát một event seed trong Observable |
| `toSignal(source$, { requireSync: true })` | Không tự tạo seed; **yêu cầu source phát ngay** | Signal giữ giá trị gần nhất đã nhận | Chỉ dùng nếu có bảo đảm emission đồng bộ khi subscribe |
| `BehaviorSubject(initial)` | Phát giá trị hiện tại khi subscriber mới đăng ký | Có; `next` cập nhật state lưu trong subject | Có chủ sở hữu state chủ động, cần cập nhật và đọc giá trị hiện tại |
| `shareReplay({ bufferSize: 1, ... })` | Replay thông báo trước đó **nếu đã có** | Cache thông báo theo cấu hình | Chia sẻ một nguồn và replay kết quả thực tế, không mặc định có giá trị lúc đầu |
| `scan(reducer, initial)` | Accumulator nội bộ, chưa phát nếu không có event | Tích lũy theo từng subscription | Tính state kế tiếp từ chuỗi event |
| `defaultIfEmpty(fallback)` | Chỉ phát fallback **khi nguồn complete mà chưa phát next** | Không | Nguồn không có phần tử là trường hợp hợp lệ cần giá trị thay thế |
| NgRx Store `initialState` | State ban đầu của feature/store; selector đọc từ store | Có, theo reducer/action | Quản lý state nghiệp vụ dùng chung với action và quy tắc chuyển trạng thái |

Một điều dễ nhầm: `defaultIfEmpty([])` không hiện “loading” ngay khi bắt đầu; nó đợi nguồn **hoàn tất mà không có giá trị**. Còn `startWith([])` phát ngay, kể cả khi nguồn sau đó trả danh sách khác. Hai toán tử giải quyết hai yêu cầu khác nhau.

### 8.1. NgRx Store đã có state ban đầu thì không cần seed giả

Với NgRx Store, state ban đầu được định nghĩa ở reducer hoặc cấu hình feature; selector quan sát state thuộc store. Ví dụ:

~~~ts
import {
  createAction, createFeature, createReducer,
  createSelector, on
} from '@ngrx/store';

interface CartState {
  items: Array<{ productId: number; quantity: number }>;
}

const initialState: CartState = { items: [] };
const clearCart = createAction('[Session] Clear Cart');

const cartFeature = createFeature({
  name: 'cart',
  reducer: createReducer(
    initialState,
    on(clearCart, () => initialState)
  )
});

// Khi feature đã đăng ký, selector đọc trạng thái giỏ hàng hiện tại.
const selectCartCount = createSelector(
  cartFeature.selectCartState,
  state => state.items.reduce(
    (count, item) => count + item.quantity, 0
  )
);
~~~

Ở ví dụ này, `items: []` là **trạng thái ban đầu do nghiệp vụ giỏ hàng quyết định**, không phải dữ liệu từ server đang chờ. Một selector NgRx đã được cung cấp bởi store không cần thêm `startWith(0)` chỉ để “có giá trị”: việc seed riêng bên ngoài store có thể khiến consumer thấy số lượng giả trước khi selector phát state thật.

Nếu giỏ hàng cần khôi phục từ server hoặc local storage, hãy mô hình hóa thêm quá trình `loading/success/error` của việc khôi phục, không mặc định `[]` luôn đồng nghĩa với “đã khôi phục và trống”.

### 8.2. Dữ liệu đồng bộ: dùng `signal` hoặc `computed` khi phù hợp

Nếu chỉ cần một giá trị hiện tại trong component, Angular Signal đã có initial value tự nhiên:

~~~ts
import { computed, signal } from '@angular/core';

type Category = 'all' | 'book';
interface Product {
  id: number;
  name: string;
  category: Category;
}

const selectedCategory = signal<Category>('all');
// Danh sách trong ví dụ được quản lý cục bộ; [] là trạng thái trống hợp lệ.
const allItems = signal<Product[]>([]);

const visibleItems = computed(() => {
  const selected = selectedCategory();
  return selected === 'all'
    ? allItems()
    : allItems().filter(item => item.category === selected);
});
~~~

Không cần tạo Observable và `startWith` để lưu trạng thái component hoàn toàn đồng bộ. Khi ghép luồng bất đồng bộ (HTTP, timer, WebSocket) với Signal, hãy quyết định xem initial value thuộc **mô hình state** hay chỉ là **thông báo khởi tạo** ở biên RxJS.

## 9. Kiểm thử giá trị khởi đầu và thứ tự sự kiện

Thiết kế seed là một phần của hành vi ứng dụng, vì vậy cần có test chứng minh **giá trị đầu đúng**, **được phát khi nào**, **không gây side effect sai** và **không che giấu kết quả thật**.

### 9.1. Marble test: seed phát ngay trước dữ liệu nguồn

~~~ts
import { TestScheduler } from 'rxjs/testing';
import { startWith } from 'rxjs';

it('phát danh mục mặc định ngay khi đăng ký', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const changes$ = cold('---b--c-|', {
      b: 'book',
      c: 'course'
    });

    const categories$ = changes$.pipe(startWith('all'));

    expectObservable(categories$).toBe('a--b--c-|', {
      a: 'all',
      b: 'book',
      c: 'course'
    });
  });
});
~~~

Trong marble, mỗi dấu `-` biểu diễn một khung thời gian ảo; `|` là complete. Seed `'all'` phát tại mốc 0; nguồn phát `'book'` ở mốc 3 và `'course'` ở mốc 6. Test này phân biệt rõ initial value với sự kiện đầu tiên của nguồn.

### 9.2. Marble test: combineLatest chỉ dùng dữ liệu thực khi có

Giả sử bộ lọc danh mục ban đầu là `'all'`, dữ liệu sản phẩm thật đến ở mốc 2. Bộ lọc đổi sang `'book'` ở mốc 4:

~~~ts
import { combineLatest, map, startWith } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('không giả danh sách trống trước khi sản phẩm tải xong', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const items = [
      { id: 1, category: 'book' },
      { id: 2, category: 'course' }
    ];

    const products$ = cold('--p----|', { p: items });
    const category$ = cold('----b--|', {
      b: 'book'
    }).pipe(startWith('all'));

    const visibleCount$ = combineLatest([
      products$, category$
    ]).pipe(
      map(([products, category]) =>
        products.filter(item =>
          category === 'all' || item.category === category
        ).length
      )
    );

    expectObservable(visibleCount$).toBe('--a-b--|', {
      a: 2,
      b: 1
    });
  });
});
~~~

Ở mốc 0 đã có danh mục, **chưa có sản phẩm** nên `combineLatest` chưa phát. Mốc 2 nhận hai sản phẩm, kết quả là `2`. Mốc 4 đổi danh mục sang sách, kết quả là `1`. Nếu seed sai `products$` bằng mảng rỗng, kết quả `0` giả có thể xuất hiện trước mốc 2.

### 9.3. Test: subscriber đến muộn không tự nhận dữ liệu mới nhất

~~~ts
import { Subject, startWith } from 'rxjs';

it('mỗi subscription nhận seed chứ không replay trạng thái nguồn', () => {
  const changes$ = new Subject<string>();
  const selected$ = changes$.pipe(startWith('all'));
  const first: string[] = [];
  const late: string[] = [];

  selected$.subscribe(value => first.push(value));
  changes$.next('book');
  selected$.subscribe(value => late.push(value));

  expect(first).toEqual(['all', 'book']);
  expect(late).toEqual(['all']);
});
~~~

Subscriber thứ hai chỉ nhận `'all'`, không nhận `'book'` đã xảy ra trước khi đăng ký. Nếu yêu cầu của feature là “mọi consumer mới phải thấy danh mục **đang chọn**”, hãy dùng nguồn giữ state như Signal/`BehaviorSubject`/store, hoặc seed bằng giá trị hiện hành ở thời điểm đăng ký khi điều đó đủ cho phạm vi ứng dụng.

### 9.4. Test: FormControl thay đổi trước khi có subscriber

~~~ts
import { FormControl } from '@angular/forms';
import { defer, startWith } from 'rxjs';

it('đọc FormControl hiện tại thay vì seed đã chụp trước đó', () => {
  const control = new FormControl('old', { nonNullable: true });
  const state$ = defer(() =>
    control.valueChanges.pipe(startWith(control.value))
  );

  control.setValue('new', { emitEvent: false });
  const received: string[] = [];
  const subscription = state$.subscribe(value => received.push(value));

  expect(received).toEqual(['new']);
  subscription.unsubscribe();
});
~~~

Đây là kiểm thử **thời điểm đọc seed**. Nó không cần timer hoặc HTTP; dùng `emitEvent: false` để mô phỏng việc cập nhật control mà không phát sự kiện cho người chưa đăng ký.

### 9.5. Kiểm thử tích hợp Angular/HTTP theo trạng thái

Với component ở mục 7, nên kiểm tra tối thiểu:

| Tình huống | Kỳ vọng quan sát được |
| --- | --- |
| Component mới tạo, query rỗng | State `idle` ngay; **không gửi HTTP** |
| Gõ từ khóa hợp lệ | `debouncing` ngay, chưa có HTTP trước mốc 300 ms |
| Hết 300 ms | Chuyển sang `loading` và bắt đầu đúng một HTTP cho từ khóa mới nhất |
| HTTP trả `[]` | State `success` và hiển thị “Không có sản phẩm”, không phải `idle` |
| HTTP báo lỗi | State `error`; nhập từ khóa khác vẫn tìm được |
| Nhập từ khóa mới khi request cũ chưa xong | Timer/HTTP cũ bị hủy ở client; không hiển thị response cũ |
| Destroy component | Subscription của `toSignal` được dọn theo vòng đời component |

Trong Angular, có thể cấu hình `provideHttpClient()` rồi `provideHttpClientTesting()` trong `TestBed` và dùng `HttpTestingController` để kiểm soát response. Thời gian `timer(300)` cần đồng hồ giả/thời gian ảo; tránh đợi đồng hồ thực bằng `setTimeout` trong unit test.

Các test trên xác nhận hành vi cục bộ của component và client. Chúng không chứng minh server đã hủy xử lý một yêu cầu HTTP sau unsubscribe.

## 10. Những lỗi thiết kế thường gặp

1. **Lấy `[]` làm mặc định cho mọi API danh sách.** Tạo ra kết quả “không có dữ liệu” giả trước khi tải xong; cần state `idle/loading/success/error`.
2. **Dùng `false` cho trạng thái chưa xác minh.** Một quyết định quyền hoặc nghiệp vụ chưa có kết quả không nhất thiết là đã bị từ chối; mô hình hóa `checking` và `denied` tách biệt khi cần.
3. **Seed cứng khác giá trị FormControl hiện tại.** `startWith('all')` không phản ánh bộ lọc đã được khôi phục là `'book'`. Đọc chính state thực tế và cân nhắc `defer` khi subscribe muộn.
4. **Đặt seed trước `debounceTime` dù UI cần kết quả ban đầu ngay.** Giá trị đầu cũng bị trì hoãn; kiểm tra thứ tự operator.
5. **Đặt `startWith(loading)` ở ngoài `switchMap` cho thao tác tải lại.** Có loading lần đầu, nhưng những lần refresh sau không được phát loading mới.
6. **Dùng seed để kích hoạt request ngoài yêu cầu.** Thêm `startWith` vào filter/search pipeline có `switchMap` HTTP sẽ tự chạy request khi đăng ký; chỉ làm vậy nếu tính năng phải tự tải.
7. **Đặt `startWith(loading)` sau `shareReplay` đang giữ success.** Subscriber mới vẫn nhận loading giả trước dữ liệu cache.
8. **Hiểu `startWith` là cơ chế lưu state.** Seed được gửi lại cho subscriber mới, không lưu các cập nhật của `Subject`; cân nhắc state owner thực sự.
9. **Dùng seed để “chữa” nguồn không phát.** Với `combineLatest`, seed chỉ hợp lệ nếu ta có giá trị nghiệp vụ thật; không dùng `null` giả để ép phép tính chạy trên dữ liệu chưa sẵn sàng.
10. **Dùng object seed có thể bị mutate.** Một object/array được truyền vào `startWith` lúc tạo pipeline có thể là cùng tham chiếu gửi cho các subscription; tránh thay đổi trực tiếp dữ liệu đó, ưu tiên state bất biến.
11. **Nhầm seed với xử lý lỗi.** `startWith` không tự bắt lỗi hoặc retry; dùng `catchError` và toán tử retry với chính sách nghiệp vụ rõ ràng.
12. **Dùng `toSignal(requireSync: true)` chỉ vì nguồn “thường rất nhanh”.** Điều kiện là có **bảo đảm** phát đồng bộ trong lần subscribe; nguồn có timer/HTTP chưa được seed đúng vị trí sẽ không thỏa.

## 11. Bài tập vận dụng

### 11.1. Bối cảnh nghiệp vụ

Một trang quản trị khóa học Angular có ba phần:

1. **Bộ lọc:** danh mục mặc định là `'all'`, người dùng có thể chuyển sang `'frontend'` hoặc `'backend'`. Giá trị này được lưu trong một `FormControl`.
2. **Danh sách khóa học:** lấy từ `GET /api/courses`; trước khi HTTP trả kết quả chưa biết có bao nhiêu khóa học. API có thể trả về `[]`, lỗi hoặc danh sách khóa học.
3. **Gửi phê duyệt:** người quản trị cần bấm nút “Phê duyệt” để bắt đầu request ghi; ứng dụng không được tự gửi lệnh phê duyệt khi trang mới mở.

Giả sử lúc xây dựng Observable, FormControl có giá trị `'all'`; ngay trước khi một component con đăng ký vào stream, route khôi phục bộ lọc thành `'frontend'` bằng `control.setValue('frontend', { emitEvent: false })`.

**Yêu cầu:**

1. Chọn initial value phù hợp cho bộ lọc và danh sách khóa học. Giải thích vì sao `startWith([])` ở danh sách API có thể sai.
2. Viết pipeline bộ lọc sao cho component con đăng ký muộn nhận đúng `'frontend'`, không phải `'all'`.
3. Dùng `combineLatest` để kết hợp danh sách **đã tải** và bộ lọc. Quyết định có nên seed chính danh sách HTTP bằng `[]` không.
4. Thiết kế state `loading/success/error` cho lần tải đầu và lần refresh. Nêu nơi đặt `startWith(loading)` nếu refresh phát sự kiện nhiều lần.
5. Cho biết việc thêm `startWith({ courseId: 1 })` vào đầu luồng nút “Phê duyệt” sẽ gây chuyện gì. Nêu một cách ngăn request tự chạy.
6. Đề xuất ít nhất bốn test kiểm tra đúng nghĩa initial value, trạng thái tải, subscription muộn và side effect.

### 11.2. Đoán kết quả từ hai vị trí seed

~~~ts
import { Subject, map, startWith } from 'rxjs';

const priceChanges$ = new Subject<number>();

const a$ = priceChanges$.pipe(
  startWith(100),
  map(value => value * 0.9)
);

const b$ = priceChanges$.pipe(
  map(value => value * 0.9),
  startWith(100)
);

a$.subscribe(value => console.log('A', value));
b$.subscribe(value => console.log('B', value));
priceChanges$.next(200);
~~~

**Câu hỏi:** Thứ tự bốn dòng log là gì? Giá trị `100` trong hai pipeline cùng đại diện cho loại dữ liệu nào không?

### 11.3. Tự đối chiếu

**Câu 1:** Bộ lọc có default nghiệp vụ `'all'`, nhưng phải lấy **giá trị thực tế đang giữ** khi subscribe, có thể đã là `'frontend'`. Danh sách API lúc chưa tải là **unknown/loading**; `[]` chỉ có nghĩa sau khi HTTP đã thành công và thực sự trả rỗng.

**Câu 2:** Có thể viết:

~~~ts
import { defer, distinctUntilChanged, startWith } from 'rxjs';

const category$ = defer(() =>
  control.valueChanges.pipe(
    startWith(control.value),
    distinctUntilChanged()
  )
);
~~~

Khi component con subscribe, `defer` đọc `control.value` mới nhất. Nếu đã đổi thành `'frontend'`, subscriber nhận giá trị này ngay.

**Câu 3:** Dùng `combineLatest([courses$, category$])` và lọc trên dữ liệu danh sách thực; khi `courses$` chưa phát, chưa có danh sách để tính. Không cần seed danh sách bằng `[]` chỉ để `combineLatest` phát sớm. UI hiển thị loading bằng một state độc lập/được mô hình hóa.

**Câu 4:** Tạo nhánh tải trong `switchMap` của luồng refresh, và đặt `startWith({ status: 'loading' })` **bên trong mỗi nhánh**. `map` dữ liệu API sang `success`, `catchError` chuyển lỗi thành `error` bên trong inner để refresh tiếp theo vẫn chạy. Nếu màn hình phải tự tải khi vào, nguồn trigger cần một sự kiện khởi tạo có chủ đích; có thể biểu diễn bằng `startWith({ reason: 'initial-load' })` trên nguồn trigger thay vì giả tạo giá trị danh sách.

**Câu 5:** Seed `{ courseId: 1 }` trước `switchMap` sẽ kích hoạt lệnh ghi phê duyệt ngay khi có subscription. Phải giữ luồng phê duyệt chỉ nhận **sự kiện click/confirm thật**; ban đầu có thể hiển thị nút nhưng không tự gửi request. Với thao tác ghi, cần cơ chế chống gửi trùng và bảo đảm phía server theo nghiệp vụ.

**Câu 6:** Các test điển hình:

- Subscription muộn đọc `'frontend'`.
- Trước khi HTTP xong, state là `loading`; không hiển thị “0 khóa học”.
- HTTP thành công với `[]` mới hiển thị danh sách rỗng.
- HTTP lỗi, state là `error` và refresh lại được.
- Mỗi lần refresh lại phát loading đúng một lần ở đầu request mới.
- Khởi tạo trang không gửi bất kỳ request phê duyệt nào.

**Bài đoán log:** Lúc subscribe A phát `A 90`, sau đó B phát `B 100`. Khi nguồn nhận `200`, A phát `A 180`, rồi B phát `B 180` (theo thứ tự đăng ký). Với A, `100` là giá trị **đầu vào** cần giảm 10%; với B, `100` là giá trị **đầu ra** đã tính xong. Giá trị khởi đầu phải được diễn giải theo vị trí của nó trong pipeline.

## 12. Checklist khi thiết kế initial value

| Câu hỏi | Tiêu chí quyết định |
| --- | --- |
| Người dùng hoặc hệ thống có thực sự biết giá trị đầu không? | Chỉ seed giá trị thật; dùng state `idle/loading/unknown` nếu chưa biết |
| Giá trị đầu là giá trị nguồn hay ViewModel? | Đặt `startWith` ở phía thích hợp của `map`/`filter` |
| Cần hiển thị ngay hay sau khi người dùng ngừng gõ? | Xem vị trí tương đối với `debounceTime` hoặc timer |
| Mỗi request mới có cần loading không? | Đặt loading trong nhánh inner của `switchMap`/cơ chế tải tương đương |
| Subscription có thể đến muộn không? | Seed lấy từ state **đang có** qua `defer` hoặc dùng nguồn lưu state |
| Subscriber mới cần thấy state mới nhất hay một default? | Cân nhắc Signal, `BehaviorSubject`, NgRx Store hoặc cache/replay hợp lý |
| Seed sẽ kích hoạt side effect nào? | Kiểm tra `switchMap` gọi API, `tap`, submit, ghi dữ liệu |
| Cần seed ở RxJS hay chỉ ở template Angular? | Phân biệt `startWith` với `toSignal(initialValue)` |
| Đã kiểm thử dữ liệu rỗng, lỗi và refresh chưa? | Tách `success([])` khỏi loading, kiểm tra vòng đời/hủy yêu cầu |

**Nguyên tắc cốt lõi:** `startWith` là công cụ phát **một thông báo đầu tiên**; ngữ nghĩa của thông báo ấy do bài toán quyết định. Chọn initial value đúng với sự thật tại thời điểm subscription, đặt nó ở đúng miền dữ liệu và đúng phạm vi vòng đời, rồi kiểm thử cả việc nó **có phát** lẫn những side effect nó **không được phép gây ra**. Khi đó luồng RxJS có thể phối hợp nhất quán với Signals và NgRx mà không đánh tráo “chưa có dữ liệu” thành “dữ liệu bằng rỗng”.
