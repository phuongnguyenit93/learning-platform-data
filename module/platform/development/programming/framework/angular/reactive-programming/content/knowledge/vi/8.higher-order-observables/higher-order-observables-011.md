# Tránh nested subscribe và side effect khó truy vết

> **Chương:** Luồng bậc cao  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong một tính năng Angular, một sự kiện thường dẫn đến **một tác vụ bất đồng bộ khác**: thay đổi bộ lọc dẫn đến HTTP tìm kiếm, thay đổi ID trên route dẫn đến tải chi tiết, nhấn Lưu dẫn đến gửi dữ liệu rồi cập nhật trạng thái. Người mới học RxJS rất dễ viết `subscribe` bên trong callback của một `subscribe` khác để hoàn thành các bước này.

Cách viết đó chạy được ở tình huống đơn giản nhưng che khuất các câu hỏi quan trọng: **ai hủy tác vụ cũ**, **hai tác vụ có được chạy đồng thời không**, **lỗi từ tác vụ trong cùng đi về đâu**, **ai chịu trách nhiệm dọn dẹp subscription**, và **thời điểm nào một side effect được phép xảy ra**?

Bài học này xây dựng một nguyên tắc: **mô tả quá trình chuyển từ sự kiện ngoài sang Observable bên trong bằng một pipeline duy nhất, chọn rõ chính sách đồng thời, và đặt subscription/side effect tại ranh giới có chủ sở hữu**. Mục tiêu là tránh trạng thái khó dự đoán, nhất là khi Angular kết hợp RxJS, Signals, API và các store như NgRx.

Sau bài học, người học có thể:

1. Nhận diện nested subscribe dẫn đến race condition, lỗi xử lý phân tán và subscription không được giải phóng.
2. Hiểu Observable bậc cao và vai trò của `switchMap`, `concatMap`, `mergeMap`, `exhaustMap`.
3. Đưa lỗi và trạng thái `loading/success/error` về cùng mô hình, tránh nhiều nơi tùy tiện sửa state.
4. Phân biệt biến đổi dữ liệu thuần với side effect; biết vị trí thích hợp của `tap`, `subscribe`, `finalize`, Angular `toSignal` và NgRx Effects.
5. Kiểm thử thứ tự tác vụ, hủy yêu cầu cũ, hoàn tất, lỗi và vòng đời component.

## 1. Observable bậc cao là gì?

Một Observable thông thường có thể phát số, chuỗi hoặc đối tượng:

~~~ts
import { of } from 'rxjs';

const ids$ = of(1, 2, 3); // Observable<number>
~~~

Nếu mỗi ID dùng để gọi API, hàm ánh xạ có thể trả về **một Observable khác**:

~~~ts
import { map } from 'rxjs';

// api.getProduct(id): Observable<Product>
const requests$ = ids$.pipe(
  map(id => api.getProduct(id))
);
// Observable<Observable<Product>>
~~~

`requests$` lúc này không phát `Product` mà phát từng **Observable của một request**. Loại luồng mà mỗi giá trị lại là một Observable được gọi là **higher-order Observable** (Observable bậc cao).

Để thực sự nhận `Product`, phải có bước **đăng ký các luồng con và đưa giá trị của chúng về luồng kết quả**, hay *flattening*. RxJS cung cấp những toán tử `*Map` vừa ánh xạ sự kiện sang inner Observable vừa quy định cách tổ chức các inner.

~~~mermaid
flowchart LR
    A["Sự kiện ngoài: ID"] --> B["Tạo inner Observable: HTTP theo ID"]
    B --> C{"Chính sách đồng thời"}
    C --> D["switchMap: chỉ inner mới nhất"]
    C --> E["concatMap: xếp hàng"]
    C --> F["mergeMap: chạy đồng thời"]
    C --> G["exhaustMap: giữ inner đang chạy"]
    D --> H["Luồng kết quả"]
    E --> H
    F --> H
    G --> H
~~~

**Một pipeline có thể chỉ dùng một điểm subscription ở biên**, trong khi toán tử flattening quản lý các subscription inner. Điều này giúp quy tắc hủy và xử lý lỗi thể hiện rõ ở cùng một nơi.

## 2. Anti-pattern: subscribe lồng subscribe

Giả sử người dùng nhập từ khóa tìm sản phẩm. Mỗi khi từ khóa thay đổi, ứng dụng gửi HTTP. Phiên bản viết nhanh:

~~~ts
import { Subject } from 'rxjs';

interface Product {
  id: number;
  name: string;
}

const queryChanges$ = new Subject<string>();

// Giả định api.search(query) trả Observable<Product[]>
// và renderProducts(products) cập nhật giao diện.
const outerSubscription = queryChanges$.subscribe(query => {
  api.search(query).subscribe(products => {
    renderProducts(products);
  });
});

// Hủy outer chưa tự động quản lý inner đã tạo.
outerSubscription.unsubscribe();
~~~

Trong ví dụ:

1. Người dùng nhập `'an'`: HTTP A bắt đầu.
2. Người dùng nhanh chóng nhập `'angular'`: HTTP B bắt đầu khi A còn chờ.
3. B trả về trước, giao diện hiển thị đúng kết quả `'angular'`.
4. A trả về muộn, callback A lại gọi `renderProducts`, **ghi đè kết quả mới bằng dữ liệu cũ**.

Đây là **race condition** do hai request độc lập cạnh tranh cập nhật cùng một state. Dòng code nested subscribe không nói rõ request nào có quyền cập nhật khi từ khóa thay đổi.

### 2.1. Vấn đề không dừng ở thứ tự phản hồi

| Dấu hiệu | Vì sao nested subscribe làm khó kiểm soát | Hậu quả |
| --- | --- | --- |
| Subscription ngoài bị hủy nhưng inner còn chạy | Hủy outer không mặc định hủy các inner được tạo bằng `subscribe` riêng | HTTP/timer/listener còn hoạt động sau khi rời màn hình |
| Lỗi của inner | Lỗi đi vào nhánh subscription riêng; xử lý lỗi ở outer không bao phủ nó | Lỗi bị bỏ sót hoặc thông báo không thống nhất |
| Loading | Có thể tắt loading khi một trong nhiều request kết thúc | Loading biến mất trong khi request khác còn chạy |
| Retry | Mỗi inner tự retry, không có quy tắc chung | Lặp tác vụ và khó kiểm soát tác động |
| Thứ tự thao tác ghi | Các request inner thường chạy đồng thời | Dữ liệu có thể bị ghi theo thứ tự ngược |
| Kiểm thử | Callback ẩn trong nhiều điểm subscribe | Cần điều khiển thủ công nhiều subscription/spy |

Nếu tầng trong lại gọi `subscribe` một lần nữa, các vấn đề trên nhân lên. Cấu trúc ấy khiến việc đọc code khó nhìn thấy **quy tắc xử lý theo thời gian**, vốn là lý do quan trọng để dùng RxJS.

### 2.2. Sai lầm thường gặp: giữ một biến Subscription thôi là đủ

~~~ts
import { Subscription } from 'rxjs';

const subs = new Subscription();

subs.add(queryChanges$.subscribe(query => {
  // Subscription inner không được thêm vào subs.
  api.search(query).subscribe(renderProducts);
}));

subs.unsubscribe();
~~~

`Subscription.add(...)` có thể gom subscription nếu chủ động thêm **từng inner**, nhưng khi đó vẫn thiếu chính sách hủy request cũ/xếp hàng/chạy song song. **Chỉ gom các biến subscription không thay thế được toán tử flattening**.

Một số subscription độc lập vẫn có thể hợp lý, chẳng hạn một listener của nút và một observer của WebSocket phục vụ hai mục đích tách biệt. Vấn đề chính là **mối quan hệ phụ thuộc giữa các subscription bị che giấu**. Khi sự kiện A tạo tác vụ B và kết quả B quyết định state của A, hãy đưa mối quan hệ đó vào một pipeline có thể kiểm thử.

## 3. Thay nested subscribe bằng flattening operator

### 3.1. `switchMap`: chỉ công việc mới nhất còn hợp lệ

Tìm kiếm theo từ khóa thường có ngữ nghĩa: **khi có truy vấn mới, kết quả truy vấn trước không còn ý nghĩa**.

~~~ts
import { distinctUntilChanged, switchMap } from 'rxjs';

const results$ = queryChanges$.pipe(
  distinctUntilChanged(),
  switchMap(query => api.search(query))
);

const subscription = results$.subscribe(renderProducts);
~~~

`switchMap` quản lý subscription inner: khi `queryChanges$` phát từ khóa mới, nó unsubscribe inner cũ rồi subscribe inner mới. Kết quả từ request cũ không còn đi vào `results$` sau khi hủy. Vì subscription được tạo bởi toán tử và gắn vào subscription kết quả, khi hủy `subscription` cũng hủy inner đang hoạt động.

Với Angular `HttpClient`, unsubscribe thường hủy request đang chờ ở client, nhưng **không bảo đảm server hoàn tác một thao tác đã nhận**. Bởi vậy `switchMap` phù hợp với tìm kiếm hoặc tải chi tiết theo ID, không mặc định phù hợp với thanh toán.

### 3.2. `concatMap`: giữ tất cả tác vụ, xử lý tuần tự

Khi người dùng chỉnh nhiều phần của một bản nháp và mỗi thay đổi phải được ghi theo thứ tự:

~~~ts
import { concatMap } from 'rxjs';

// updates$: Observable<UpdateCommand>
// api.save(command): Observable<SavedRecord>
const saved$ = updates$.pipe(
  concatMap(command => api.save(command))
);
~~~

Lệnh đến sau được **xếp hàng**, đợi inner trước hoàn tất rồi mới chạy. Quy tắc này giúp giữ thứ tự gửi/tác động theo luồng client, nhưng có nguy cơ tích hàng đợi khi nguồn phát nhanh. `concatMap` không tự giúp server bảo đảm nhất quán nếu có client khác cùng ghi hoặc nếu yêu cầu bị retry/timeout; nghiệp vụ vẫn cần versioning, điều kiện ghi hay giao dịch phù hợp.

### 3.3. `mergeMap`: xử lý các tác vụ độc lập đồng thời

Khi cần tải thumbnail của nhiều sản phẩm, các request có thể chạy song song:

~~~ts
import { from, mergeMap } from 'rxjs';

const productIds = [11, 12, 13, 14, 15];

const thumbnails$ = from(productIds).pipe(
  // Giới hạn tối đa 3 request đang chạy.
  mergeMap(id => api.getThumbnail(id), 3)
);
~~~

`mergeMap` phát kết quả theo **thời điểm inner hoàn thành/phát giá trị**. Nó **không bảo đảm thứ tự output giống thứ tự ID đầu vào**. Khi kết quả gắn với từng sản phẩm, hãy giữ ID trong dữ liệu để ghép đúng phần tử, thay vì suy luận kết quả thứ nhất thuộc ID đầu tiên.

### 3.4. `exhaustMap`: bỏ qua thao tác mới khi tác vụ đang chạy

Nút “Gửi yêu cầu” thường cần tránh người dùng nhấn liên tục tạo nhiều request chồng nhau:

~~~ts
import { exhaustMap } from 'rxjs';

// submitClicks$: Observable<void>
const submits$ = submitClicks$.pipe(
  exhaustMap(() => api.submitForm())
);
~~~

`exhaustMap` nhận click đầu để bắt đầu request; các click đến trong khi inner chưa kết thúc bị **bỏ qua**. Khi request đã hoàn tất, click mới lại được xử lý. Nó không tự tạo khóa chống gửi trùng trên server; các thao tác tài chính vẫn cần idempotency và xác nhận ở hệ thống đích.

### 3.5. Ma trận quyết định

| Yêu cầu nghiệp vụ | Toán tử nên cân nhắc | Với sự kiện mới khi inner cũ chưa hoàn thành |
| --- | --- | --- |
| Tìm kiếm, chọn item để xem chi tiết | `switchMap` | Hủy theo dõi inner trước, chuyển sang inner mới |
| Lưu thay đổi cần tuần tự | `concatMap` | Đưa sự kiện mới vào hàng đợi |
| Tải nhiều tài nguyên độc lập | `mergeMap` | Cho phép nhiều inner cùng hoạt động |
| Chặn submit liên tục | `exhaustMap` | Bỏ sự kiện mới cho đến khi inner hiện tại kết thúc |

Không thể chọn operator chỉ từ loại HTTP GET/POST. **Ý nghĩa của mỗi thao tác và chính sách đồng thời** mới quyết định: hai GET độc lập có thể dùng `mergeMap`, trong khi GET tìm kiếm theo từ khóa dùng `switchMap`; một POST lưu bản nháp tuần tự có thể dùng `concatMap`, trong khi nút submit chỉ cho một request đang chạy có thể dùng `exhaustMap`.

### 3.6. Hình dung hành vi khi A còn chạy và B xuất hiện

Giả sử mỗi tác vụ cần 500 ms; A đến tại mốc 0, B đến tại mốc 100 ms:

| Toán tử | A | B | Kết quả có thể thấy |
| --- | --- | --- | --- |
| `switchMap` | Bắt đầu, bị hủy theo dõi tại 100 ms | Bắt đầu ngay tại 100 ms | Chỉ kết quả B nếu B thành công |
| `concatMap` | Chạy đến khi hoàn tất tại 500 ms | Chờ, bắt đầu tại 500 ms | A rồi B |
| `mergeMap` | Tiếp tục chạy | Bắt đầu ngay tại 100 ms | A/B theo thời điểm từng inner phát |
| `exhaustMap` | Tiếp tục chạy | B bị bỏ qua | Chỉ A |

Mốc thời gian chỉ là giả định để minh họa. Trong code thật, một inner có thể phát nhiều giá trị hoặc báo lỗi; điều kiện kết thúc inner và thứ tự emission quyết định cách các toán tử chuyển tiếp dữ liệu.

## 4. Side effect: phân biệt tạo dữ liệu với hành động bên ngoài

Trong lập trình phản ứng, **biến đổi dữ liệu thuần** nghĩa là cùng đầu vào cho cùng đầu ra, không cập nhật biến ngoài, không gửi HTTP, không ghi log bắt buộc và không điều hướng. **Side effect** là hành động quan sát hoặc thay đổi môi trường bên ngoài luồng: cập nhật trạng thái giao diện, gọi API ghi dữ liệu, ghi log, gửi action, điều hướng, lưu local storage.

Không phải mọi side effect đều xấu. Tác vụ HTTP và cập nhật giao diện là công việc thực sự cần thiết. Vấn đề nằm ở **side effect bị giấu trong nơi người đọc tưởng chỉ đang biến đổi giá trị**, hoặc được thực hiện nhiều lần ngoài dự tính.

### 4.1. Giữ `map` thuần

Một đoạn code khó theo dõi:

~~~ts
import { map } from 'rxjs';

// Anti-pattern: mỗi lần map dữ liệu lại sửa một state nằm ngoài stream.
const cards$ = products$.pipe(
  map(products => {
    loading.set(false);
    totalCount.set(products.length);
    return products.map(product => ({
      id: product.id,
      title: product.name
    }));
  })
);
~~~

Nếu `cards$` có hai subscriber độc lập, `map` trên một Observable cold có thể chạy hai lần. Việc đổi `loading` và `totalCount` xảy ra theo số lượng subscription, không còn chỉ theo một hành động nghiệp vụ. Nếu nguồn dùng cache hoặc retry, các lần chạy bổ sung càng khó đoán.

Tốt hơn là giữ phép biến đổi thuần:

~~~ts
interface ProductCard {
  id: number;
  title: string;
}

const cards$ = products$.pipe(
  map(products => products.map(product => ({
    id: product.id,
    title: product.name
  } satisfies ProductCard)))
);
~~~

Nếu UI cần tổng số lượng, có thể đưa tổng vào ViewModel:

~~~ts
const viewModel$ = products$.pipe(
  map(products => ({
    cards: products.map(product => ({
      id: product.id,
      title: product.name
    })),
    totalCount: products.length
  }))
);
~~~

Template dùng `AsyncPipe` hoặc Angular `toSignal` để đọc **một** ViewModel. Cách này hạn chế nhiều nguồn sự thật cần đồng bộ thủ công.

### 4.2. `tap` là nơi quan sát side effect, không phải nơi điều khiển luồng

`tap` cho phép quan sát các thông báo mà không biến đổi chúng. Nó hữu ích cho log hoặc đo lường:

~~~ts
import { tap } from 'rxjs';

const monitored$ = api.getProducts().pipe(
  tap({
    next: products => metrics.recordCount(products.length),
    error: error => metrics.recordFailure(error)
  })
);
~~~

Tuy nhiên, `tap` vẫn chạy **mỗi khi pipeline được subscribe và có thông báo tương ứng**. Nếu hai subscriber riêng đăng ký một HTTP Observable cold, có thể có hai HTTP request và hai lần ghi metric. Nếu side effect là nghiệp vụ bắt buộc (tạo đơn, trừ tiền), hãy mô hình hóa nó thành tác vụ/command rõ ràng thay vì giấu trong `tap`.

**Không dùng `tap` để tạo nested subscription:**

~~~ts
// Anti-pattern: tap không kiểm soát lifecycle của tác vụ được subscribe bên trong.
const result$ = source$.pipe(
  tap(value => {
    api.save(value).subscribe();
  })
);
~~~

Pipeline `result$` không đợi `save` hoàn tất, không tự bắt lỗi của request đó và khi bị hủy cũng không mặc nhiên hủy `save`. Nếu tác vụ `save` thuộc chính luồng công việc, hãy dùng toán tử flattening phù hợp:

~~~ts
import { concatMap } from 'rxjs';

const result$ = source$.pipe(
  concatMap(value => api.save(value))
);
~~~

### 4.3. `finalize` là dọn dẹp, không phải cam kết thành công

~~~ts
import { finalize } from 'rxjs';

const request$ = api.getProducts().pipe(
  finalize(() => console.log('Request subscription đã kết thúc'))
);
~~~

`finalize` được gọi khi Observable **complete, error hoặc bị unsubscribe**. Trong `switchMap`, request cũ bị hủy cũng chạy `finalize`. Bởi vậy `finalize(() => toast.success('Đã lưu'))` là sai: một lần lưu bị hủy hoặc thất bại cũng có thể hiện thông báo thành công.

Nếu cần phân biệt kết quả, hãy dùng thông báo `next` cho success và `catchError` hoặc kênh `error` cho failure. `finalize` thích hợp để giải phóng tài nguyên hoặc tắt một trạng thái gắn **đúng với vòng đời của request đó**, nhưng cần cẩn trọng khi có nhiều request đồng thời.

### 4.4. Chọn một nơi sở hữu việc chuyển trạng thái

Để tránh side effect phân tán, hãy xác định:

- **Nguồn sự kiện:** route parameter, FormControl, click, action của NgRx.
- **Quy tắc xử lý:** `map`/`filter` thuần, một flattening operator cho quan hệ sự kiện → tác vụ.
- **Kết quả nghiệp vụ:** một kiểu `idle/loading/success/error` hoặc action thành công/thất bại.
- **Nơi thể hiện state:** một Signal/component ViewModel, một service/SignalStore hoặc reducer NgRx.
- **Nơi quan sát side effect thực sự cần thiết:** ranh giới API, Effect, hoặc một subscription do chủ sở hữu quản lý.

Khi mỗi trách nhiệm có nơi rõ ràng, người đọc có thể biết lúc nào một request bắt đầu, được hủy, kết thúc hoặc báo lỗi mà không phải dò tìm nhiều callback lồng nhau.

## 5. Xử lý lỗi trong higher-order Observable

Vị trí của `catchError` đặc biệt quan trọng: đặt **trong inner** giúp nguồn sự kiện ngoài tiếp tục hoạt động; đặt **sau flattening operator** có thể thay thế rồi kết thúc toàn bộ pipeline.

### 5.1. Bắt lỗi bên trong để tiếp tục xử lý lần sau

~~~ts
import {
  catchError, map, of, switchMap
} from 'rxjs';

type SearchResult =
  | { status: 'success'; items: Product[] }
  | { status: 'error'; message: string };

const searchState$ = queryChanges$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(items => ({
        status: 'success',
        items
      } as SearchResult)),
      catchError(() => of<SearchResult>({
        status: 'error',
        message: 'Không thể tìm kiếm. Vui lòng thử lại.'
      }))
    )
  )
);
~~~

Khi HTTP cho từ khóa `'an'` lỗi, inner trả state lỗi và kết thúc **inner đó**. `queryChanges$` vẫn đang được lắng nghe; người dùng nhập `'angular'` thì `switchMap` tạo inner mới.

### 5.2. Bắt lỗi bên ngoài có thể chấm dứt khả năng nhận sự kiện

~~~ts
// Cẩn thận: sau lỗi đầu tiên, catchError chuyển toàn bộ luồng sang of(...)
// rồi complete, không còn theo dõi từ khóa tiếp theo.
const shortLived$ = queryChanges$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of<Product[]>([]))
);
~~~

Sau một lỗi, `of([])` phát giá trị fallback rồi complete. Điều này đúng nếu hợp đồng nghiệp vụ yêu cầu **dừng hẳn luồng**, nhưng thường sai cho ô tìm kiếm cần tiếp tục dùng sau lỗi.

Với yêu cầu lưu tuần tự bằng `concatMap`, bắt lỗi **trong từng tác vụ lưu** cũng giúp hàng đợi tiếp tục xử lý lệnh sau thay vì toàn bộ pipeline kết thúc:

~~~ts
type SaveOutcome =
  | { kind: 'saved'; id: number }
  | { kind: 'failed'; reason: string };

const outcomes$ = updates$.pipe(
  concatMap(command =>
    api.save(command).pipe(
      map(saved => ({
        kind: 'saved',
        id: saved.id
      } as SaveOutcome)),
      catchError(() => of<SaveOutcome>({
        kind: 'failed',
        reason: 'Không lưu được bản cập nhật.'
      }))
    )
  )
);
~~~

Điều này là **chính sách lựa chọn**, không phải luật rằng mọi lỗi phải được nuốt. Một quy trình giao dịch có thể phải dừng ngay khi một bước thất bại. Khi đó cần khai báo rõ tác động của thất bại lên các bước còn lại và cơ chế hoàn tác/bù trừ nếu có.

### 5.3. Trạng thái tải nên gắn với từng inner

~~~ts
import { startWith } from 'rxjs';

type LoadState =
  | { kind: 'loading' }
  | { kind: 'success'; items: Product[] }
  | { kind: 'error'; message: string };

const loadState$ = queryChanges$.pipe(
  switchMap(query => api.search(query).pipe(
    map(items => ({
      kind: 'success',
      items
    } as LoadState)),
    startWith({ kind: 'loading' } as LoadState),
    catchError(() => of<LoadState>({
      kind: 'error',
      message: 'Tìm kiếm thất bại.'
    }))
  ))
);
~~~

Mỗi từ khóa mới tạo inner, inner phát loading **ngay khi được đăng ký**. Nếu đặt `startWith(loading)` sau cả pipeline `switchMap`, chỉ có seed lúc subscription ngoài được thiết lập; các lần tìm kiếm tiếp theo không tự phát loading mới.

Lưu ý: nếu muốn debounce trước khi gửi HTTP, cần quyết định rõ loading xuất hiện khi bắt đầu chờ nhập hay khi HTTP bắt đầu. Vị trí của `debounceTime`, `timer` và `startWith` quyết định hành vi này.

## 6. Vòng đời subscription: hủy outer phải hủy inner

### 6.1. Kết nối subscription với vòng đời Angular

Trong Angular, các cách phổ biến để sở hữu subscription:

| Nơi sử dụng | Cách đọc nguồn | Cách hủy |
| --- | --- | --- |
| Template cần Observable | `AsyncPipe` | Pipe tự unsubscribe khi view hủy/nguồn thay đổi |
| Component cần giá trị reactive hiện tại | `toSignal(source$)` | Mặc định dọn theo `DestroyRef` của injection context |
| Phải chạy `subscribe` thủ công | `takeUntilDestroyed(destroyRef)` | Operator dừng pipeline khi chủ sở hữu bị hủy |
| NgRx Effects cấp ứng dụng/feature | Effects lắng nghe Actions | NgRx quản lý lifecycle effect theo cơ chế đăng ký; nghiệp vụ vẫn quyết định inner concurrency |

Điểm chung là **subscription ở biên** sở hữu toàn bộ cây tác vụ được tạo bởi flattening operator. Khi kết quả bị unsubscribe, inner hiện tại cũng bị hủy. Nếu dùng `subscribe` lồng nhau độc lập, mối quan hệ sở hữu này bị mất.

### 6.2. Vị trí `takeUntilDestroyed` cũng quan trọng

Đặt operator dọn dẹp **sau flattening** giúp việc hủy downstream cắt toàn bộ cây tác vụ:

~~~ts
import {
  switchMap
} from 'rxjs';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';

// destroyRef lấy từ inject(DestroyRef) trong component/service.
const subscription = queryChanges$.pipe(
  switchMap(query => api.search(query)),
  takeUntilDestroyed(destroyRef)
).subscribe(renderProducts);
~~~

Một bẫy:

~~~ts
// Tránh: chỉ làm outer complete; inner có thể vẫn chạy đến khi kết thúc.
const subscription = queryChanges$.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap(query => api.search(query))
).subscribe(renderProducts);
~~~

Khi `takeUntilDestroyed` đứng **trước** `switchMap`, tín hiệu destroy khiến **outer hoàn tất**, nhưng `switchMap` có thể vẫn đợi inner đang chạy hoàn tất rồi mới complete downstream. Nếu inner là Observable lâu dài hoặc HTTP chậm, tác vụ ấy có thể tiếp tục sau khi component đã bị hủy. Đặt cleanup ở cuối là cách thể hiện đúng ý định hủy toàn bộ pipeline. Với `toSignal` hoặc `AsyncPipe`, cơ chế unsubscribe ở downstream cũng quản lý inner.

### 6.3. Ngừng quan sát không phải hoàn tác nghiệp vụ

`switchMap`/unsubscribe có thể hủy timer và request HTTP đang chờ ở client, nhưng không chứng minh server đã ngừng xử lý. Điều này đặc biệt quan trọng khi thay đổi từ luồng **đọc** (tìm kiếm) sang luồng **ghi** (đặt hàng, thanh toán, cập nhật hồ sơ).

Nếu gửi hai lệnh thanh toán và chỉ giữ subscription của lệnh thứ hai, lệnh thứ nhất vẫn có thể đã tạo giao dịch. Sử dụng quy tắc đồng thời thích hợp ở client và idempotency/điều kiện giao dịch ở server; không biến việc “không thấy phản hồi” thành giả định “chưa có thay đổi”.

## 7. Ví dụ Angular đầy đủ: thay đổi route ID và tải chi tiết sản phẩm

Giả sử trang chi tiết có URL `/products/12`. Khi người dùng chuyển nhanh từ sản phẩm 12 sang sản phẩm 13 mà component vẫn được tái sử dụng, yêu cầu của sản phẩm 12 có thể trả về **sau** yêu cầu 13. Yêu cầu nghiệp vụ là chỉ hiển thị dữ liệu của ID hiện tại.

### 7.1. Cách viết nested subscribe dễ tạo race condition

~~~ts
// Minh họa anti-pattern trong component Angular.
this.route.paramMap.subscribe(params => {
  const id = params.get('id');
  if (id === null) return;

  this.api.getById(id).subscribe(product => {
    this.selectedProduct.set(product);
  });
});
~~~

Ngoài lỗi thứ tự, code còn có hai subscription cần quản lý. Nếu route đổi nhiều lần, inner HTTP của các ID cũ có thể vẫn hoạt động. Nếu component bị hủy, chỉ unsubscribe route stream mà không sở hữu các inner sẽ không tự động hủy chúng.

### 7.2. Một pipeline quản lý đầy đủ trạng thái

Định nghĩa API và component:

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  Injectable,
  inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: number;
  name: string;
  price: number;
}

type DetailState =
  | { kind: 'idle' }
  | { kind: 'missing-id' }
  | { kind: 'loading'; id: string }
  | { kind: 'success'; product: Product }
  | { kind: 'error'; id: string; message: string };

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  getById(id: string) {
    return this.http.get<Product>(
      `/api/products/` + encodeURIComponent(id)
    );
  }
}

@Component({
  selector: 'app-product-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let view = state();

    @switch (view.kind) {
      @case ('idle') {
        <p>Đang xác định sản phẩm cần xem.</p>
      }
      @case ('missing-id') {
        <p>Đường dẫn chưa có mã sản phẩm.</p>
      }
      @case ('loading') {
        <p>Đang tải sản phẩm {{ view.id }}...</p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('success') {
        <h2>{{ view.product.name }}</h2>
        <p>Giá: {{ view.product.price }}</p>
      }
    }
  `
})
export class ProductDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ProductApi);

  private readonly id$ = this.route.paramMap.pipe(
    map(params => params.get('id')),
    distinctUntilChanged()
  );

  readonly state = toSignal(
    this.id$.pipe(
      switchMap(id => {
        if (id === null) {
          return of<DetailState>({ kind: 'missing-id' });
        }

        return this.api.getById(id).pipe(
          map(product => ({
            kind: 'success',
            product
          } as DetailState)),
          startWith({ kind: 'loading', id } as DetailState),
          catchError(() => of<DetailState>({
            kind: 'error',
            id,
            message: 'Không thể tải sản phẩm.'
          }))
        );
      })
    ),
    { initialValue: { kind: 'idle' } as DetailState }
  );
}
~~~

Ứng dụng cần có cấu hình route chứa param `id` và `provideHttpClient()`. Ví dụ dùng cú pháp template control flow của Angular hiện đại.

Diễn giải luồng:

1. `paramMap` phát khi route parameter thay đổi; `map` lấy ID, `distinctUntilChanged` tránh gọi lại API nếu ID liên tiếp không đổi.
2. `switchMap` thay đổi inner HTTP theo ID. Khi ID 13 xuất hiện, subscription của request ID 12 bị hủy ở client.
3. Mỗi inner phát `loading` đồng bộ ở lúc bắt đầu, rồi phát `success` khi HTTP trả sản phẩm. Lỗi của request được chuyển thành `error` **bên trong inner**.
4. `toSignal` cung cấp state hiện tại cho template và tự dọn subscription khi component bị hủy. Không cần viết `subscribe` thủ công hay giữ biến `selectedProduct` thứ hai.
5. `initialValue: idle` là state được đọc trước thông báo đầu tiên. Nó không tự phát một sự kiện mới trong RxJS. Nếu route đã có ID, `loading` của inner sẽ nhanh chóng thay thế nó.

Một component route reuse có thể sống qua nhiều thay đổi ID; cơ chế `switchMap` tiếp tục áp dụng đúng cho mỗi lần chuyển. Nếu route thực sự tạo component mới, vòng đời `toSignal` của component cũ cũng được dọn dẹp.

**Khi có dữ liệu cache:** không tự động dùng `startWith({ kind: 'success', product: cachedProduct })` cho mọi ID. Cache phải được khóa theo ID, có chính sách độ mới rõ ràng; nếu muốn hiển thị dữ liệu cũ khi refresh, hãy biểu diễn state `refreshing` có dữ liệu tương ứng, tránh nhầm sản phẩm cũ với ID mới.

### 7.3. Thêm debounce khi nguồn là FormControl

Với ô tìm kiếm, khác route ID, các lần gõ liên tục có thể cần chờ:

~~~ts
import {
  debounceTime, distinctUntilChanged,
  map, switchMap
} from 'rxjs';

const results$ = queryControl.valueChanges.pipe(
  map(value => value.trim()),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(query => api.search(query))
);
~~~

Lưu ý: khi `debounceTime(300)` nằm trước `switchMap`, request cũ chỉ bị hủy khi **từ khóa mới đã đi qua debounce**. Nếu muốn hủy request cũ **ngay khi ký tự mới xuất hiện**, có thể chuyển timer vào inner của `switchMap`:

~~~ts
import { switchMap, timer } from 'rxjs';

const results$ = queryControl.valueChanges.pipe(
  map(value => value.trim()),
  distinctUntilChanged(),
  switchMap(query =>
    timer(300).pipe(
      switchMap(() => api.search(query))
    )
  )
);
~~~

Sự khác biệt quan trọng hơn việc “code ngắn hơn”: thứ tự operator trực tiếp quyết định thời điểm một tác vụ không còn hợp lệ và bị hủy.

## 8. NgRx Effects: điều phối bất đồng bộ mà không gọi subscribe thủ công

NgRx Store quản lý state bằng actions, reducers và selectors. Khi một action yêu cầu tải dữ liệu cần gọi API, **Effects** là ranh giới điều phối luồng sự kiện và I/O phù hợp. Một Effect thường trả về **Observable của action kết quả**, còn NgRx quản lý subscription của effect.

Ví dụ tải sản phẩm theo ID, chỉ giữ request mới nhất:

~~~ts
import { inject, Injectable } from '@angular/core';
import {
  createAction,
  props
} from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

export const loadProduct = createAction(
  '[Product Detail] Load',
  props<{ id: string }>()
);

export const loadProductSuccess = createAction(
  '[Product API] Load Success',
  props<{ product: Product }>()
);

export const loadProductFailure = createAction(
  '[Product API] Load Failure',
  props<{ id: string; message: string }>()
);

@Injectable()
export class ProductEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(loadProduct),
      switchMap(({ id }) =>
        this.api.getById(id).pipe(
          map(product => loadProductSuccess({ product })),
          catchError(() => of(loadProductFailure({
            id,
            message: 'Không thể tải sản phẩm.'
          })))
        )
      )
    )
  );
}
~~~

Ví dụ giả định `Product` và `ProductApi` như mục 7, cùng cấu hình NgRx Store/Effects ở ứng dụng. Component dispatch `loadProduct({ id })`; reducer nhận `loadProductSuccess/Failure` để chuyển state. **Không cần viết nested `subscribe` bên trong Effect chỉ để dispatch action**.

`switchMap` ở đây phù hợp với action “tải chi tiết của ID đang được chọn” nếu **chỉ một lựa chọn mới nhất** có ý nghĩa. Nếu có các action tải chi tiết cho nhiều ID độc lập (ví dụ nhiều ô trên dashboard), một `switchMap` chung có thể vô tình hủy các request khác ID. Khi ấy cân nhắc `mergeMap`, nhóm theo khóa hoặc cơ chế quản lý concurrency phù hợp.

Đối với action **ghi**, lựa chọn flattening operator càng phải bám vào nghiệp vụ: `concatMap` cho hàng đợi lệnh cần đúng thứ tự; `exhaustMap` để chặn submit trùng khi một request đang chạy; `mergeMap` cho tác vụ độc lập có thể song song. Cần bảo đảm action failure không làm effect ngừng nhận action kế tiếp nếu tính năng phải tiếp tục hoạt động.

### 8.1. Không đẩy tác vụ ghi vào reducer

Reducer nên là hàm thuần:

~~~ts
import { createReducer, on } from '@ngrx/store';

interface ProductState {
  selected?: Product;
  loading: boolean;
  error?: string;
}

const initialState: ProductState = {
  loading: false
};

export const productReducer = createReducer(
  initialState,
  on(loadProduct, state => ({
    ...state,
    loading: true,
    error: undefined
  })),
  on(loadProductSuccess, (state, { product }) => ({
    ...state,
    selected: product,
    loading: false,
    error: undefined
  })),
  on(loadProductFailure, (state, { message }) => ({
    ...state,
    loading: false,
    error: message
  }))
);
~~~

Một lưu ý khi thiết kế state: nếu đã cho nhiều ID tải **song song**, reducer dạng một `selected` và một `loading` toàn cục như trên không đủ để biểu diễn từng ID. Phải chọn chủ sở hữu state và mô hình lưu theo ID hoặc tách feature phù hợp; chỉ đổi `switchMap` thành `mergeMap` không tự sửa được mô hình dữ liệu.

### 8.2. Signals và SignalStore cũng cần ranh giới side effect

Với Angular Signals, `computed` dành cho giá trị dẫn xuất thuần. Nếu cần dùng RxJS để gọi HTTP, có thể chuyển kết quả thành một Signal bằng `toSignal` như mục 7. Với NgRx SignalStore, methods chịu trách nhiệm cập nhật state và điều phối bất đồng bộ, còn computed state không nên gọi API hoặc tạo subscription mỗi khi được đọc.

Đừng dùng Angular `effect` chỉ để sao chép giá trị của Signal A sang Signal B khi có thể dùng `computed`. Nếu phải tương tác với hệ thống bên ngoài (router, storage, analytics), cần quy định rõ chủ sở hữu và cleanup để tránh side effect chạy lặp khi dependency thay đổi.

## 9. Kiểm thử: thứ tự, hủy, lỗi và số lần thực thi

Một pipeline viết lại từ nested subscribe cần chứng minh được **hành vi theo thời gian**, không chỉ kết quả của một request thành công. Các test quan trọng gồm: sự kiện đến khi inner cũ còn chạy, phản hồi đến ngược thứ tự, lỗi của inner, hủy component, và nguy cơ đăng ký nhiều lần gây trùng side effect.

### 9.1. Marble test: `switchMap` hủy request cũ

`TestScheduler` cho phép mô phỏng thời gian ảo, kiểm tra cả giá trị phát ra và subscription của từng inner:

~~~ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chỉ phát kết quả truy vấn mới nhất và hủy inner cũ', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('a--b------|', {
      a: 'an',
      b: 'angular'
    });

    const oldRequest$ = cold('-----x|', {
      x: 'kết quả an'
    });
    const newRequest$ = cold('--y|', {
      y: 'kết quả angular'
    });

    const result$ = queries$.pipe(
      switchMap(query =>
        query === 'an' ? oldRequest$ : newRequest$
      )
    );

    expectObservable(result$).toBe('-----y----|', {
      y: 'kết quả angular'
    });

    expectSubscriptions(oldRequest$.subscriptions).toBe('^--!');
    expectSubscriptions(newRequest$.subscriptions).toBe('---^--!');
  });
});
~~~

Diễn giải các mốc: tại 0, truy vấn `an` bắt đầu; tại 3, `angular` xuất hiện, inner cũ bị hủy; nếu không bị hủy nó sẽ phát tại 5. Inner mới bắt đầu ở 3, phát kết quả ở 5, complete ở 6. Luồng ngoài complete ở 10, nên kết quả cuối cùng chỉ có `'kết quả angular'`.

Kỳ vọng `expectSubscriptions` chứng minh chính xác inner cũ bị hủy ở mốc 3. Đây là điều chỉ assert mảng kết quả sẽ chưa cho thấy.

### 9.2. Marble test: `concatMap` không bỏ lệnh ghi đang chờ

~~~ts
import { concatMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('xử lý lệnh B sau khi lệnh A hoàn thành', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const commands$ = hot('a-b----|', {
      a: 'A',
      b: 'B'
    });

    const saveA$ = cold('---x|', { x: 'saved A' });
    const saveB$ = cold('--y|', { y: 'saved B' });

    const saved$ = commands$.pipe(
      concatMap(command =>
        command === 'A' ? saveA$ : saveB$
      )
    );

    expectObservable(saved$).toBe('---x--y|', {
      x: 'saved A',
      y: 'saved B'
    });

    expectSubscriptions(saveA$.subscriptions).toBe('^---!');
    expectSubscriptions(saveB$.subscriptions).toBe('----^--!');
  });
});
~~~

Lệnh B phát ở mốc 2, nhưng inner A chỉ kết thúc ở mốc 4. B bắt đầu tại mốc 4, phát kết quả ở mốc 6, kết thúc mốc 7. Test xác nhận **lệnh B được xếp hàng**, không bị bỏ và không chạy song song với A.

### 9.3. Marble test: lỗi inner không làm luồng nhập kết thúc

~~~ts
import {
  catchError, of, switchMap
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('sau lỗi đầu vẫn nhận yêu cầu mới', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const queries$ = hot('a---b---|', {
      a: 'A',
      b: 'B'
    });

    const requestA$ = cold('--#', undefined, 'lỗi A');
    const requestB$ = cold('-s|', { s: 'thành công B' });

    const state$ = queries$.pipe(
      switchMap(query =>
        (query === 'A' ? requestA$ : requestB$).pipe(
          catchError(() => of('lỗi đã xử lý'))
        )
      )
    );

    expectObservable(state$).toBe('--e--s--|', {
      e: 'lỗi đã xử lý',
      s: 'thành công B'
    });
  });
});
~~~

HTTP giả của A lỗi tại mốc 2 nhưng lỗi được xử lý **trong inner**, nên query B tại mốc 4 vẫn được nhận. Nếu chuyển `catchError` ra ngoài `switchMap` và trả `of('lỗi đã xử lý')`, pipeline ngoài sẽ complete sau lỗi A và không còn nhận B.

### 9.4. Kiểm thử HTTP thật ở biên Angular

Để kiểm tra hành vi hủy của `HttpClient`, có thể dùng `HttpTestingController`. Bài test dưới đây tránh phụ thuộc API ngoài:

~~~ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

it('hủy GET của ID cũ khi ID mới xuất hiện', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);
  const ids$ = new Subject<string>();
  const names: string[] = [];

  const subscription = ids$.pipe(
    switchMap(id => http.get<{ name: string }>(
      '/api/products/' + id
    ))
  ).subscribe(product => names.push(product.name));

  ids$.next('12');
  const oldRequest = httpMock.expectOne('/api/products/12');

  ids$.next('13');
  expect(oldRequest.cancelled).toBeTrue();

  const currentRequest = httpMock.expectOne('/api/products/13');
  currentRequest.flush({ name: 'Sản phẩm 13' });

  expect(names).toEqual(['Sản phẩm 13']);
  subscription.unsubscribe();
  httpMock.verify({ ignoreCancelled: true });
});
~~~

Test này chứng minh subscription của HTTP cũ được hủy **ở phía client**. Nó không chứng minh server đã hủy công việc; với các API ghi dữ liệu, kiểm thử phía server là một trách nhiệm riêng.

### 9.5. Kiểm thử side effect bị gọi nhiều lần vì nhiều subscription

Một Observable cold thường tạo công việc riêng cho từng subscriber:

~~~ts
import { defer, of, shareReplay } from 'rxjs';

it('không giả định subscribe hai lần chỉ chạy producer một lần', () => {
  let calls = 0;

  const cold$ = defer(() => {
    calls += 1;
    return of(42);
  });

  cold$.subscribe();
  cold$.subscribe();

  expect(calls).toBe(2);
});

it('chia sẻ subscription khi có yêu cầu rõ ràng', () => {
  let calls = 0;

  const shared$ = defer(() => {
    calls += 1;
    return of(42);
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  shared$.subscribe();
  shared$.subscribe();

  // Nguồn hoàn tất đồng bộ; shareReplay phát lại giá trị đã cache.
  expect(calls).toBe(1);
});
~~~

`shareReplay` là cơ chế chia sẻ và replay có chính sách riêng về cache, nguồn hoàn tất và `refCount`. Đừng áp dụng vô điều kiện để che lỗi nested subscribe; cần quyết định **ai sở hữu cache, khi nào vô hiệu hóa dữ liệu, và liệu subscriber đến muộn có được dùng lại kết quả cũ không**.

### 9.6. Danh sách ca kiểm thử cho feature thực

| Tình huống | Điều phải chứng minh |
| --- | --- |
| Đổi ID hai lần khi HTTP cũ chưa hoàn tất | Chỉ kết quả ID hiện tại cập nhật UI |
| Hủy component khi request còn chờ | Subscription downstream hủy inner đang chạy |
| HTTP lỗi rồi người dùng thử lại | Nhánh xử lý lỗi không làm mất nguồn sự kiện ngoài |
| Hai lần nhấn Lưu liên tiếp | Theo chính sách đã chọn: tuần tự, song song, bỏ/hủy |
| `mergeMap` chạy nhiều request cùng lúc | Kết quả gắn đúng ID, không dựa vào thứ tự phản hồi |
| Loading request A rồi request B bắt đầu | Trạng thái hiển thị phản ánh request còn hợp lệ |
| Một stream được đọc ở hai nơi | Kiểm tra số lần HTTP/side effect thực sự xảy ra |
| `finalize` chạy vì unsubscribe | Không báo thành công giả khi một request bị hủy |

## 10. Dấu hiệu cần refactor khi đọc code

Một số mùi code giúp phát hiện vấn đề trước khi người dùng thấy lỗi:

1. **`subscribe` xuất hiện trong callback `subscribe`.** Trước tiên xác định quan hệ outer/inner và chọn flattening operator.
2. **`subscribe` nằm trong `map`/`tap`.** Pipeline không quản lý tác vụ bên trong; thay bằng `switchMap/concatMap/mergeMap/exhaustMap` nếu tác vụ thuộc luồng chính.
3. **Cùng một nguồn cập nhật nhiều biến trạng thái độc lập.** Xem có thể dùng một ViewModel/union state hoặc `computed` để tránh đồng bộ thủ công không.
4. **Gán/loading tắt ở nhiều callback.** Với tác vụ đồng thời, một callback có thể tắt loading khi request khác còn chạy; mô hình hóa trạng thái của tác vụ có chủ sở hữu hoặc số request còn hoạt động.
5. **Có nhiều `subscribe()` vào cùng một HTTP Observable cold.** Kiểm tra request bị nhân đôi; chỉ chia sẻ khi có lý do rõ ràng.
6. **Bắt lỗi toàn pipeline rồi trả `of(...)` dù nguồn sự kiện phải sống lâu.** Đặt xử lý lỗi ở inner khi muốn tiếp tục nhận sự kiện mới.
7. **Hủy outer trước flattening mà inner vẫn có thể tiếp tục.** Kiểm tra vị trí `takeUntilDestroyed` và ownership của subscription.
8. **Sử dụng `switchMap` cho mọi thao tác ghi.** Có nguy cơ bỏ theo dõi một lệnh mà server vẫn xử lý; xác định concurrency và idempotency.
9. **Không có giới hạn concurrency cho nguồn phát rất nhanh.** `mergeMap` mặc định có thể khởi chạy nhiều inner; cân nhắc giới hạn hoặc backpressure theo bài toán.
10. **`finalize` luôn hiện success toast.** Dọn dẹp xảy ra cả khi lỗi/hủy, không đại diện cho thành công.
11. **Effect NgRx tự `subscribe` và dispatch lồng nhau.** Trả Observable của action kết quả, để Effects quản lý subscription.
12. **Một test chỉ chờ `setTimeout` thực.** Dùng thời gian ảo và HTTP giả để tái hiện race condition một cách xác định.

## 11. Hai nhu cầu khác: lấy context hiện tại và nối các API phụ thuộc

Nested subscribe thường xuất hiện không chỉ vì muốn gọi một HTTP cho mỗi sự kiện, mà còn vì cần đọc state từ **nguồn khác** hoặc gọi API B sau khi API A trả dữ liệu. Hai tình huống này cần hai cách tổ chức khác nhau.

### 11.1. Lấy giá trị mới nhất của nguồn phụ: `withLatestFrom`

Giả sử người dùng bấm Lưu một bản nháp. Request cần kèm ID của người dùng hiện tại. Cách dễ mắc lỗi là subscribe lấy người dùng rồi subscribe request lưu:

~~~ts
// Anti-pattern: hai subscription lồng nhau.
saveClicks$.subscribe(draft => {
  currentUser$.subscribe(user => {
    api.saveDraft({ ...draft, ownerId: user.id }).subscribe();
  });
});
~~~

Mỗi click có thể mở thêm một subscription vào `currentUser$`. Nếu người dùng thay đổi, một click cũ có thể kích hoạt thêm lần lưu mới; số subscription và số lần ghi tăng khó dự đoán.

Khi click là sự kiện **kích hoạt tác vụ**, còn thông tin người dùng chỉ là **context hiện hành**, có thể dùng `withLatestFrom`:

~~~ts
import { concatMap, withLatestFrom } from 'rxjs';

// saveClicks$: Observable<Draft>
// currentUser$: Observable<User> có giá trị hiện hành.
const saved$ = saveClicks$.pipe(
  withLatestFrom(currentUser$),
  concatMap(([draft, user]) =>
    api.saveDraft({ ...draft, ownerId: user.id })
  )
);
~~~

`withLatestFrom` chỉ phát khi **nguồn chính `saveClicks$`** phát, đồng thời gắn giá trị mới nhất từ `currentUser$`. Một thay đổi của người dùng **không tự tạo thêm yêu cầu lưu**. Đây là sự khác nhau quan trọng với `combineLatest`, vốn có thể phát lại khi **bất cứ nguồn nào** thay đổi sau khi tất cả đã có giá trị.

**Điều kiện:** `withLatestFrom` cần `currentUser$` đã phát ít nhất một giá trị. Nếu người dùng chưa được xác định, click có thể không tạo output. Hãy quyết định rõ trạng thái chưa đăng nhập/đang tải, vô hiệu hóa nút hoặc xử lý một state phân biệt; đừng giả một user ID.

Trong NgRx Effects, có thể sử dụng selector của store với công cụ đọc latest state phù hợp (chẳng hạn `concatLatestFrom` trong hệ sinh thái NgRx) để lấy context cho action, đồng thời giữ công việc bất đồng bộ trong Effect. Không tạo subscription thủ công trong reducer.

### 11.2. API B phụ thuộc kết quả API A: flattening nhiều tầng là hợp lệ

Giả sử chọn một tổ chức trên route: phải lấy thông tin tổ chức trước để biết mã chính sách, rồi mới tải chính sách. Nếu chuyển tổ chức khi đang tải, **cả chuỗi cũ** phải không còn cập nhật UI.

~~~ts
import {
  catchError, distinctUntilChanged,
  map, of, switchMap
} from 'rxjs';

type OrganizationView =
  | { kind: 'success'; organization: Organization; policy: Policy }
  | { kind: 'error'; message: string };

const organizationView$ = selectedOrganizationId$.pipe(
  distinctUntilChanged(),
  switchMap(id =>
    organizationApi.load(id).pipe(
      switchMap(organization =>
        policyApi.load(organization.policyId).pipe(
          map(policy => ({
            kind: 'success',
            organization,
            policy
          } as OrganizationView))
        )
      ),
      catchError(() => of<OrganizationView>({
        kind: 'error',
        message: 'Không thể tải thông tin tổ chức.'
      }))
    )
  )
);
~~~

Ở đây có **hai `switchMap` lồng nhau**, nhưng **không có nested `subscribe`**. Inner thứ hai được quản lý bởi toán tử trong inner thứ nhất; hủy chuỗi tải của tổ chức cũ sẽ hủy cả việc chờ chính sách tương ứng. Các kiểu `Organization`, `Policy` và hai API là hợp đồng ví dụ.

Điều cần phân biệt: **nested operator diễn đạt quan hệ phụ thuộc** vẫn có thể rất rõ ràng; **nested subscribe tạo subscription độc lập** mới là kiểu khó kiểm soát khi thiếu quy tắc sở hữu.

Nếu thực tế chỉ cần nhiều API **độc lập** sau khi có ID, có thể dùng toán tử phối hợp như `forkJoin` trong inner thay vì tạo chuỗi tuần tự không cần thiết. Hãy suy luận quan hệ dữ liệu trước khi chọn cách ghép.

## 12. Bài tập thiết kế

### 12.1. Bối cảnh

Một màn hình quản lý sản phẩm trong Angular có bốn tương tác:

1. Người dùng gõ từ khóa để tìm sản phẩm. Khi nhập từ khóa mới, kết quả của từ khóa cũ không được hiển thị. HTTP có thể trả về sau thời điểm gõ tiếp.
2. Người dùng thay đổi giá của một sản phẩm nhiều lần. Các yêu cầu lưu cho cùng một sản phẩm phải được gửi theo thứ tự thao tác.
3. Người dùng bấm **Xác nhận xuất bản**. Trong khi request còn chạy, các lần bấm tiếp theo không được gửi thêm request.
4. Người dùng mở trang với danh sách 6 hình thu nhỏ. Việc tải từng hình độc lập và ứng dụng muốn giới hạn tối đa 3 request song song.

Màn hình sẽ bị hủy khi điều hướng sang route khác. Người dùng có thể thử tìm kiếm lại sau HTTP lỗi. Các request lưu/xuất bản là thao tác ghi; server có hợp đồng xử lý riêng và không mặc định hoàn tác khi client unsubscribe.

**Yêu cầu A:** chọn toán tử flattening cho từng tương tác, giải thích hậu quả khi dùng sai.

**Yêu cầu B:** thay đoạn nested subscribe dưới đây bằng một pipeline duy nhất quản lý tìm kiếm và lỗi:

~~~ts
const outer = queryChanges$.subscribe(query => {
  api.search(query).subscribe({
    next: items => showItems(items),
    error: () => showError('Không tìm được sản phẩm')
  });
});
~~~

Yêu cầu pipeline phải sống sau một lỗi của HTTP và tránh kết quả cũ ghi đè kết quả mới.

**Yêu cầu C:** khi component bị hủy, phải dọn subscription tìm kiếm. Viết cấu trúc sử dụng `takeUntilDestroyed` với vị trí operator hợp lý; nêu điểm khác khi dùng `toSignal`/`AsyncPipe`.

**Yêu cầu D:** nêu ít nhất năm test để xác nhận hành vi thời gian, lỗi, hủy, thứ tự lưu và số request đồng thời. Hãy tách bài test RxJS theo thời gian ảo khỏi bài test HTTP tích hợp.

### 12.2. Bài tập đọc code: phát hiện tác dụng phụ

~~~ts
const result$ = commands$.pipe(
  map(command => {
    analytics.send('save_clicked');
    api.save(command).subscribe();
    return command;
  }),
  finalize(() => {
    toast.success('Đã lưu tất cả');
  })
);
~~~

Hãy chỉ ra tối thiểu bốn vấn đề trong đoạn code: ai quản lý việc lưu, khi nào `finalize` chạy, điều gì xảy ra khi có hai subscriber và hành vi khi component bị hủy.

### 12.3. Bài tập về thứ tự operator

So sánh:

~~~ts
const a$ = source$.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap(id => api.load(id))
);

const b$ = source$.pipe(
  switchMap(id => api.load(id)),
  takeUntilDestroyed(destroyRef)
);
~~~

Nếu component bị hủy khi `api.load(id)` vẫn đang chờ, pipeline nào thể hiện rõ chủ đích hủy **cả inner hiện tại**? Giải thích vì sao outer complete chưa chắc làm inner complete ngay.

## 13. Gợi ý tự đối chiếu

### 13.1. Chọn toán tử

| Tương tác | Lựa chọn hợp lý | Lý do |
| --- | --- | --- |
| Tìm kiếm theo từ khóa | `switchMap` | Truy vấn mới làm truy vấn cũ không còn hợp lệ |
| Lưu giá nhiều lần cần thứ tự | `concatMap` | Xếp hàng lệnh, tránh chồng chéo do chính client này |
| Xác nhận xuất bản không cho submit chồng | `exhaustMap` | Bỏ click mới khi tác vụ hiện tại đang chạy |
| Tải thumbnail độc lập, tối đa 3 cùng lúc | `mergeMap(project, 3)` | Chạy song song có giới hạn; kết quả có thể đến khác thứ tự |

Với tác vụ ghi, các operator chỉ quyết định chính sách quan sát và đăng ký ở client; server vẫn phải xử lý tính nhất quán, idempotency và lỗi. Nếu lưu giá theo từng sản phẩm có hàng đợi riêng, cần xác định **phạm vi khóa sản phẩm** thay vì một `concatMap` toàn cục cho mọi ID.

### 13.2. Pipeline tìm kiếm có state rõ ràng

~~~ts
import {
  catchError, map, of, startWith,
  switchMap
} from 'rxjs';

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: Product[] }
  | { kind: 'error'; message: string };

const state$ = queryChanges$.pipe(
  switchMap(query => {
    if (!query.trim()) {
      return of<SearchState>({ kind: 'idle' });
    }

    return api.search(query).pipe(
      map(items => ({
        kind: 'success',
        items
      } as SearchState)),
      startWith({ kind: 'loading' } as SearchState),
      catchError(() => of<SearchState>({
        kind: 'error',
        message: 'Không tìm được sản phẩm.'
      }))
    );
  })
);
~~~

Một subscription từ `AsyncPipe` hoặc `toSignal` có thể đọc `state$`. Nếu buộc phải subscribe thủ công thì dùng `takeUntilDestroyed(destroyRef)` **sau `switchMap`**. Trạng thái loading được phát theo từng lần tìm kiếm; bắt lỗi trong inner giữ luồng nhập tiếp tục hoạt động.

### 13.3. Vòng đời

Pipeline **B** ở bài 12.3 thể hiện ý định rõ hơn: khi component bị hủy, `takeUntilDestroyed` nằm sau `switchMap`, hủy subscription downstream và inner hiện tại. Ở pipeline **A**, `takeUntilDestroyed` trước `switchMap` khiến outer complete, còn `switchMap` có thể chờ inner đang chạy hoàn tất. Đây là lý do kiểm tra **thứ tự operator** chứ không chỉ có mặt của `takeUntilDestroyed`.

`toSignal` và `AsyncPipe` quản lý subscription do chúng tạo ở downstream, nên khi chủ sở hữu bị hủy, việc unsubscribe lan đến inner được flatten đúng cách. Không gọi `toSignal` lặp trong template hoặc tạo nhiều subscription độc lập cho cùng HTTP Observable nếu không có chủ đích.

### 13.4. Các test nên có

- **RxJS thời gian ảo:** nhập `A` rồi `B` khi A chưa trả về; xác minh `switchMap` hủy inner A, chỉ nhận B.
- **HTTP integration:** khi query mới đến, `HttpTestingController` xác nhận request cũ đã bị cancel ở client.
- **Error recovery:** A lỗi, sau đó B thành công; state luồng ngoài vẫn tiếp nhận B.
- **Destroy:** component bị hủy trong lúc HTTP còn chờ; không còn cập nhật và teardown được gọi.
- **Lưu tuần tự:** hai lệnh cập nhật xuất hiện sát nhau; request thứ hai chỉ được subscribe khi request thứ nhất hoàn tất.
- **Chống submit trùng:** trong khi request xuất bản đang chạy, click thứ hai không tạo request mới.
- **Giới hạn đồng thời:** tối đa ba thumbnail đang tải tại một thời điểm; kết quả gắn đúng ID.
- **Nhiều subscriber:** xác minh số lần producer/HTTP chạy và xem có cần cơ chế chia sẻ hay không.

### 13.5. Bài tập side effect

Đoạn code ở bài 12.2 có các vấn đề:

1. `api.save(command).subscribe()` tạo subscription riêng; pipeline ngoài **không quản lý** kết thúc, lỗi hay hủy tác vụ lưu.
2. `map` bị dùng để làm side effect; kết quả trả về vẫn là command chứ không thể hiện `save` thành công.
3. `finalize` chạy cả khi complete, error hoặc unsubscribe; toast “Đã lưu tất cả” có thể xuất hiện dù chưa lưu xong, đã lỗi hoặc đã hủy.
4. Có hai subscriber trên Observable cold thì code trong `map` có thể chạy hai lần, gửi hai request lưu và hai event analytics cho một dữ liệu phát ra.
5. Nếu component bị hủy, hủy subscription ngoài không bảo đảm hủy các `subscribe()` được tạo độc lập bên trong.

Hướng sửa là chọn `concatMap`, `mergeMap` hay operator thích hợp cho `api.save`; kết quả thành công/thất bại phải là thông báo hoặc action rõ ràng. Metrics chỉ là side effect quan sát ở ranh giới được kiểm soát; thông báo thành công chỉ xuất hiện sau khi tác vụ nghiệp vụ thật sự thành công.

## 14. Checklist khi bỏ nested subscribe

| Câu hỏi | Quyết định cần kiểm tra |
| --- | --- |
| Sự kiện ngoài tạo Observable con nào? | Viết hàm ánh xạ trả Observable, tránh gọi `subscribe` bên trong callback |
| Sự kiện mới đến khi inner đang chạy thì sao? | Chọn `switchMap/concatMap/mergeMap/exhaustMap` theo nghiệp vụ |
| Inner có thể báo lỗi nhưng outer phải sống tiếp không? | Đặt `catchError` trong inner khi cần tiếp tục lắng nghe |
| Có giá trị dẫn xuất từ dữ liệu hiện có không? | Dùng `map`, `computed` hoặc reducer thuần |
| Side effect bắt buộc nằm ở đâu? | API/Effect/subscription có chủ sở hữu, không giấu trong `map` |
| `tap` và `finalize` có chạy nhiều lần hay do unsubscribe không? | Không dùng chúng như bằng chứng lệnh ghi thành công |
| Khi component hủy, inner có bị dọn không? | `takeUntilDestroyed` ở downstream của flattening hoặc `toSignal/AsyncPipe` |
| Một Observable cold có nhiều subscriber không? | Kiểm tra HTTP/side effect bị thực thi lặp; cân nhắc chia sẻ có lifecycle |
| Có lấy state từ nguồn khác chỉ khi người dùng thao tác không? | Cân nhắc `withLatestFrom` thay vì nested subscribe/`combineLatest` không đúng |
| Hai HTTP có phụ thuộc dữ liệu nhau không? | Ghép inner bằng flattening hoặc phối hợp nguồn; test thứ tự và hủy |
| Trạng thái loading/error/success có phản ánh tác vụ còn hợp lệ? | Dùng state phân biệt, xử lý lỗi theo từng inner |
| Từng hành vi đã có test thời gian và hủy chưa? | `TestScheduler`, Angular `HttpTestingController` và test vòng đời |

**Ghi nhớ:** Observable bậc cao giúp diễn đạt một cách trực tiếp rằng **mỗi sự kiện có thể tạo một tác vụ**. Flattening operator cho biết các tác vụ đó **thay thế, chờ đợi, song song hay bỏ qua** nhau. Đưa side effect và subscription về ranh giới có chủ sở hữu sẽ giúp luồng Angular/RxJS/NgRx dễ đọc, tránh cập nhật state bằng dữ liệu cũ, hủy đúng yêu cầu và kiểm thử được từng chuyển trạng thái mà không phải lần theo nhiều tầng callback.
