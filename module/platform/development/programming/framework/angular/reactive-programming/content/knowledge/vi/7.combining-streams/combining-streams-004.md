# zip để ghép giá trị theo thứ tự phát

Trong RxJS, khi có nhiều luồng dữ liệu, câu hỏi quan trọng không chỉ là *“những giá trị nào đã xuất hiện?”* mà còn là *“giá trị của luồng này cần ghép với giá trị nào của luồng kia?”*. Toán tử **`zip`** giải quyết một quy tắc rất cụ thể: ghép **giá trị thứ nhất** của mỗi nguồn thành một bộ, rồi **giá trị thứ hai** thành bộ tiếp theo, tiếp tục như vậy theo **thứ tự phát của từng nguồn**.

Bài thuộc chương **Kết hợp luồng** của module `ANGULAR_REACTIVE_PROGRAMMING`. Chủ đề này liên kết **RxJS** dùng để phối hợp luồng đồng bộ và bất đồng bộ với **Angular Signals** dùng để đọc trạng thái hiện tại, và **NgRx** dùng để quản lý trạng thái, action và hiệu ứng. Nắm vững `zip` giúp chọn đúng cách kết hợp dữ liệu, dọn subscription và kiểm thử các chuyển đổi trạng thái khi các nguồn phát với tốc độ khác nhau.

## 1. Quy tắc cốt lõi: ghép theo chỉ số lần phát

Giả sử có hai nguồn:

- Luồng A lần lượt phát `A1`, `A2`, `A3`.
- Luồng B lần lượt phát `B1`, `B2`, `B3`.

`zip(A$, B$)` tạo các bộ:

```text
A$:       A1 ───────── A2 ─ A3 ──|
B$:       ─── B1 ─ B2 ───────── B3 ─|
zip:      ─── [A1,B1] ─ [A2,B2] ─ [A3,B3] ─|
                  1          2         3
```

Dấu `|` biểu diễn hoàn tất. Sơ đồ chỉ minh họa quan hệ thứ tự, không thể hiện chính xác thời gian thực thi.

**Nguyên tắc:** `zip` không ghép các giá trị xảy ra cùng thời điểm, cũng không chọn giá trị mới nhất của luồng còn lại. Nó **giữ lại các giá trị đã phát nhưng chưa ghép** trong hàng đợi riêng theo từng nguồn; khi mỗi hàng đợi đều có ít nhất một phần tử, nó lấy phần tử đầu mỗi hàng đợi và phát một bộ.

Với hai nguồn `A$` và `B$`:

\[
\operatorname{zip}(A,B)_i=[A_i,B_i]
\]

Công thức trên chỉ mô tả những bộ **thực sự tạo được**, khi mỗi nguồn đều đã cung cấp giá trị thứ `i`. Không phải mọi giá trị của mọi nguồn đều có một đối tác tương ứng.

Ví dụ TypeScript:

```ts
import { of, zip } from 'rxjs';

const letters$ = of('A', 'B', 'C');
const numbers$ = of(10, 20, 30);

zip(letters$, numbers$).subscribe({
  next: pair => console.log(pair),
  complete: () => console.log('Hoàn tất')
});

// ['A', 10]
// ['B', 20]
// ['C', 30]
// Hoàn tất
```

Ở mỗi lần `next`, subscriber nhận **một tuple** `[string, number]`. `zip` đã tạo ba lần phát, chứ không phát từng giá trị `'A'` rồi `10` riêng lẻ.

## 2. API của `zip` và kiểu dữ liệu kết quả

Trong RxJS hiện đại, `zip` là **hàm tạo Observable**, nhận nhiều nguồn có thể chuyển thành Observable. Nguồn có thể là Observable, Promise hoặc iterable phù hợp; trong ứng dụng Angular, các đối số thường là Observable.

```ts
import { from, map, of, zip } from 'rxjs';

const productCodes$ = from(['P01', 'P02', 'P03']);
const quantities$ = of(2, 1, 4);

const lines$ = zip(productCodes$, quantities$).pipe(
  map(([productId, quantity]) => ({ productId, quantity }))
);

lines$.subscribe(line => console.log(line));

// { productId: 'P01', quantity: 2 }
// { productId: 'P02', quantity: 1 }
// { productId: 'P03', quantity: 4 }
```

Trong callback `map(([productId, quantity]) => ...)`, cú pháp destructuring lấy phần tử đầu và thứ hai của tuple. Kiểu có thể được suy ra thành `Observable<{ productId: string; quantity: number }>`, giúp trình biên dịch phát hiện thao tác dùng sai kiểu.

Có thể kết hợp ba luồng hoặc nhiều hơn:

```ts
import { of, zip } from 'rxjs';

const codes$ = of('P01', 'P02');
const quantities$ = of(2, 3);
const units$ = of('chiếc', 'hộp');

zip(codes$, quantities$, units$).subscribe(
  ([code, quantity, unit]) =>
    console.log(code, quantity, unit)
);

// P01 2 chiếc
// P02 3 hộp
```

Mỗi bộ được phát chỉ khi **tất cả các nguồn** đều có sẵn phần tử tương ứng. Với ba nguồn, `zip` cần một giá trị từ **mỗi** nguồn để hình thành một tuple ba phần tử.

Nếu đang có pipeline cho nguồn thứ nhất, có thể dùng toán tử `zipWith`:

```ts
import { of, zipWith } from 'rxjs';

const ids$ = of('U01', 'U02');
const roles$ = of('admin', 'viewer');

ids$.pipe(
  zipWith(roles$)
).subscribe(([id, role]) => console.log(id, role));

// U01 admin
// U02 viewer
```

`zip(ids$, roles$)` và `ids$.pipe(zipWith(roles$))` có cùng ý nghĩa ghép theo thứ tự. Chọn cách viết thuận tiện với cấu trúc code.

## 3. Nguồn phát nhanh, nguồn phát chậm: `zip` giữ hàng đợi

Dùng `Subject` để chủ động quyết định thứ tự sự kiện, không cần phụ thuộc vào timer:

```ts
import { Subject, zip } from 'rxjs';

const left$ = new Subject<string>();
const right$ = new Subject<number>();

zip(left$, right$).subscribe(pair => console.log('Ghép:', pair));

left$.next('A1');
left$.next('A2');
right$.next(10);
right$.next(20);
right$.next(30);
left$.next('A3');

// Ghép: ['A1', 10]
// Ghép: ['A2', 20]
// Ghép: ['A3', 30]
```

Theo dòng thời gian:

| Bước | Sự kiện | Hàng đợi A trước khi ghép | Hàng đợi B trước khi ghép | Kết quả |
|---|---|---|---|---|
| 1 | A phát `A1` | `[A1]` | `[]` | Chưa có |
| 2 | A phát `A2` | `[A1, A2]` | `[]` | Chưa có |
| 3 | B phát `10` | `[A1, A2]` | `[10]` | `[A1, 10]` |
| 4 | B phát `20` | `[A2]` | `[20]` | `[A2, 20]` |
| 5 | B phát `30` | `[]` | `[30]` | Chưa có |
| 6 | A phát `A3` | `[A3]` | `[30]` | `[A3, 30]` |

Hàng đợi được mô tả để giải thích **ngữ nghĩa**; code người dùng không truy cập trực tiếp các hàng đợi nội bộ của `zip`.

Điểm cần nhớ:

- Nguồn A có thể phát trước nhiều giá trị; `zip` sẽ đợi B chứ không bỏ qua chúng.
- B có thể phát nhanh hơn; các giá trị chưa ghép của B cũng phải chờ A.
- Kết quả chỉ phát khi có **đủ một phần tử từ từng nguồn**.
- Thứ tự trong mỗi nguồn được giữ nguyên. `zip` không sắp xếp lại theo giá trị hoặc timestamp.

### Ví dụ một luồng dùng `interval`

```ts
import { interval, map, take, zip } from 'rxjs';

const fast$ = interval(100).pipe(
  take(3),
  map(index => 'F' + index)
);

const slow$ = interval(350).pipe(
  take(3),
  map(index => 'S' + index)
);

zip(fast$, slow$).subscribe(pair => console.log(pair));

// Sau khi S0 có mặt: ['F0', 'S0']
// Sau khi S1 có mặt: ['F1', 'S1']
// Sau khi S2 có mặt: ['F2', 'S2']
```

`fast$` hoàn tất sớm hơn sau khi phát đủ ba giá trị, nhưng `zip` vẫn có thể dùng những giá trị đã lưu để ghép với `slow$` đang tiếp tục phát. Thời gian thực tế phụ thuộc bộ lập lịch; điều chắc chắn là **chỉ số phát phải khớp**.

## 4. Hoàn tất khi nào? Không phải lúc mọi nguồn cùng complete

Giả sử một nguồn chỉ phát hai lần, còn nguồn khác phát bốn lần:

```ts
import { of, zip } from 'rxjs';

zip(
  of('A', 'B'),
  of(1, 2, 3, 4)
).subscribe({
  next: pair => console.log(pair),
  complete: () => console.log('Hoàn tất')
});

// ['A', 1]
// ['B', 2]
// Hoàn tất
```

Hai giá trị `3` và `4` không được ghép vì luồng chữ cái không có phần tử thứ ba và thứ tư. `zip` chỉ có thể phát **hai bộ**.

**Quy tắc kết thúc chính xác:** nếu một nguồn đã `complete` **và hàng đợi chưa ghép của nguồn đó đã hết**, `zip` không còn khả năng tạo bộ mới, nên output `complete`. Điều này có thể xảy ra ngay lúc nguồn hoàn tất hoặc sau khi dùng hết các giá trị đã được đệm.

### 4.1. Nguồn đã complete nhưng vẫn còn giá trị trong hàng đợi

```ts
import { Subject, zip } from 'rxjs';

const ids$ = new Subject<string>();
const labels$ = new Subject<string>();

zip(ids$, labels$).subscribe({
  next: pair => console.log(pair),
  complete: () => console.log('Đã hoàn tất')
});

ids$.next('P01');
ids$.next('P02');
ids$.complete(); // Hoàn tất nguồn IDs, nhưng còn 2 IDs đang chờ.

labels$.next('Bút');   // ['P01', 'Bút']
labels$.next('Sách');  // ['P02', 'Sách'], rồi zip hoàn tất.

// ['P01', 'Bút']
// ['P02', 'Sách']
// Đã hoàn tất
```

Đừng áp dụng quy tắc sai rằng “chỉ cần một nguồn complete là `zip` kết thúc ngay”. Nếu nguồn đã complete **vẫn còn dữ liệu chưa ghép**, `zip` có thể tiếp tục phát những bộ tương ứng.

### 4.2. Một nguồn complete rỗng

```ts
import { EMPTY, of, zip } from 'rxjs';

zip(
  of('A', 'B'),
  EMPTY
).subscribe({
  next: pair => console.log('Ghép:', pair),
  complete: () => console.log('Hoàn tất không có cặp nào')
});

// Hoàn tất không có cặp nào
```

`EMPTY` không phát bất kỳ giá trị nào. Vì vậy không thể hình thành **bộ đầu tiên**. `zip` hoàn tất mà không phát `next`.

### 4.3. Nguồn `NEVER`: có thể chờ vô hạn

```ts
import { NEVER, of, zip } from 'rxjs';

zip(
  of('A', 'B'),
  NEVER
).subscribe({
  next: pair => console.log(pair),
  complete: () => console.log('Hoàn tất')
});

// Không có next, không có complete, nếu không bị hủy đăng ký.
```

`NEVER` không phát và không hoàn tất. Nguồn còn lại đã complete nhưng có hai giá trị đang chờ; `zip` vẫn chờ đối tác tương ứng. Do đó một pipeline có thể treo nếu một nguồn mãi không phát hoặc không complete.

Khi nghiệp vụ có deadline, cần chính sách `timeout`, `takeUntil` hoặc hủy subscription theo vòng đời; `zip` không tự đặt thời hạn.

## 5. Lỗi và hủy đăng ký trong `zip`

Khi một nguồn báo `error`, `zip` báo lỗi cho subscriber và đóng subscription của bộ kết hợp; các giá trị đang chờ không tiếp tục được phát thành cặp.

```ts
import { Subject, zip } from 'rxjs';

const codes$ = new Subject<string>();
const prices$ = new Subject<number>();

zip(codes$, prices$).subscribe({
  next: pair => console.log('Cặp:', pair),
  error: error => console.log('Lỗi:', error.message),
  complete: () => console.log('Hoàn tất')
});

codes$.next('P01'); // Đang chờ giá.
prices$.error(new Error('Không thể tải bảng giá'));

// Lỗi: Không thể tải bảng giá
// Không có cặp nào được phát.
```

Cần phân biệt:

- **`complete`**: nguồn đã kết thúc thành công; `zip` có thể xử lý các giá trị đệm còn ghép được.
- **`error`**: đầu ra báo lỗi ngay, không cố ghép phần đệm còn lại.
- **`unsubscribe`**: người quan sát dừng nhận, upstream subscriptions được hủy và teardown phù hợp được chạy.

### Vị trí `catchError` thay đổi ý nghĩa

```ts
import { catchError, of, zip } from 'rxjs';

interface Product {
  id: string;
}

// productsRequest$ và promotionsRequest$ là Observable do API cung cấp.
declare const productsRequest$: import('rxjs').Observable<Product[]>;
declare const promotionsRequest$: import('rxjs').Observable<string[]>;

const fallbackProducts$ = productsRequest$.pipe(
  catchError(() => of([] as Product[]))
);

zip(fallbackProducts$, promotionsRequest$).subscribe(
  ([products, promotions]) => {
    console.log(products.length, promotions.length);
  }
);
```

Ở đây lỗi từ `productsRequest$` được biến thành **một giá trị danh sách rỗng**, nên `zip` vẫn có thể hình thành bộ nếu `promotionsRequest$` phát. Nhưng việc coi lỗi là danh sách rỗng **là quyết định nghiệp vụ**, không phải lúc nào cũng đúng. Nên dùng trạng thái tải có kiểu nếu cần phân biệt “không có dữ liệu” với “tải thất bại”.

Đặt `catchError` **sau toàn bộ `zip`** thì xử lý lỗi của phép kết hợp nói chung, có thể thay cả stream bằng một trạng thái lỗi hoặc kết thúc pipeline; nó không “chữa riêng” nguồn đã lỗi để tiếp tục ghép như trước.

## 6. Phân biệt `zip` với `combineLatest`, `forkJoin` và `withLatestFrom`

Đây là chỗ dễ nhầm nhất khi kết hợp luồng. Các toán tử đều đọc nhiều nguồn, nhưng **quy tắc tạo output** rất khác.

| Công cụ | Khi nào phát? | Lấy dữ liệu nào? | Hợp với nhu cầu nào? |
|---|---|---|---|
| `zip(A$, B$)` | Khi mỗi nguồn có phần tử chưa ghép tương ứng | `A_i` với `B_i` | Ghép tuần tự theo **chỉ số phát** |
| `combineLatest([A$, B$])` | Sau khi cả hai từng phát ít nhất một lần; rồi khi **bất kỳ nguồn nào** phát mới | Giá trị **mới nhất** của mỗi nguồn | Tính UI/view model từ nhiều trạng thái hiện tại |
| `forkJoin([A$, B$])` | Khi **tất cả nguồn** complete và mỗi nguồn có giá trị | Giá trị **cuối cùng** của từng nguồn | Đợi nhiều tác vụ hữu hạn hoàn tất |
| `A$.pipe(withLatestFrom(B$))` | Khi **A phát** và B đã có ít nhất một giá trị | Giá trị A mới và B **mới nhất** | Ghép sự kiện kích hoạt với trạng thái phụ |
| `merge(A$, B$)` | Khi **bất kỳ nguồn nào** phát | Từng giá trị riêng, không ghép tuple | Hợp nhất các sự kiện cùng hoặc khác loại |

### 6.1. `zip` và `combineLatest` với dữ liệu thay đổi liên tục

Cùng một lịch phát sự kiện:

```text
Thời điểm:      t1      t2      t3      t4
A$:            A1              A2
B$:                    B1              B2

zip:                   [A1,B1]         [A2,B2]
combineLatest:         [A1,B1] [A2,B1] [A2,B2]
```

`combineLatest` phản ánh **trạng thái mới nhất của hai nguồn**, nên A2 được kết hợp ngay với B1 dù B chưa phát giá trị thứ hai. `zip` thì đợi B2 để ghép với A2.

Mô phỏng chính xác bằng Subject:

```ts
import { Subject, combineLatest, zip } from 'rxjs';

const a$ = new Subject<string>();
const b$ = new Subject<string>();

zip(a$, b$).subscribe(pair => console.log('zip:', pair));
combineLatest([a$, b$]).subscribe(pair =>
  console.log('combineLatest:', pair)
);

a$.next('A1');
b$.next('B1');
a$.next('A2');
b$.next('B2');

// zip:           ['A1','B1']
// combineLatest: ['A1','B1']
// combineLatest: ['A2','B1']
// zip:           ['A2','B2']
// combineLatest: ['A2','B2']
```

Các dòng log thực tế được xen theo thời điểm hai subscriber xử lý mỗi sự kiện; phần quan trọng là **số bộ và nội dung bộ**. Với hai Subject này, `zip` có hai output và `combineLatest` có ba output.

**Ứng dụng Angular:** khi kết hợp `query$` và `sortOrder$` của một màn hình tìm kiếm, thường cần dữ liệu mới nhất của cả hai để tải danh sách. `combineLatest` phù hợp hơn `zip`, vì số lần thay đổi bộ lọc và thứ tự sắp xếp không nhất thiết bằng nhau.

### 6.2. `zip` và `forkJoin` với các nguồn hữu hạn

```ts
import { forkJoin, of, zip } from 'rxjs';

const ids$ = of('A', 'B', 'C');
const prices$ = of(10, 20, 30);

zip(ids$, prices$).subscribe(pair => console.log('zip:', pair));
forkJoin([ids$, prices$]).subscribe(pair =>
  console.log('forkJoin:', pair)
);

// zip: ['A', 10]
// zip: ['B', 20]
// zip: ['C', 30]
// forkJoin: ['C', 30]
```

`zip` phát **từng cặp theo thứ tự**. `forkJoin` đợi các nguồn hoàn tất rồi chỉ phát **một bộ giá trị cuối**. Nếu một nguồn không complete, `forkJoin` cũng có thể chờ mãi. Nếu một nguồn complete mà không phát gì, `forkJoin` hoàn tất mà không phát kết quả tổng hợp.

Khi tải hai HTTP request `HttpClient.get(...)` thông thường, mỗi nguồn hay chỉ phát **một body rồi complete**. Lúc đó cả `zip` và `forkJoin` có thể cho một tuple như nhau; `forkJoin` thường bộc lộ ý định **“đợi tất cả tác vụ hoàn tất”** rõ ràng hơn.

### 6.3. `zip` và `withLatestFrom`

`withLatestFrom` chỉ phát khi **nguồn chính** phát, nếu các nguồn phụ đã có giá trị. Ví dụ người dùng bấm Lưu (nguồn chính) và cần nội dung form **mới nhất** tại lúc bấm. Nếu dùng `zip`, mỗi click lại đợi một thay đổi form tương ứng, có thể dẫn tới cặp dữ liệu sai thời điểm. Với sự kiện click là nguồn kích hoạt, `withLatestFrom` hoặc đọc snapshot Signal/form tại thời điểm click thường đúng nghĩa hơn.

```ts
import { Subject, BehaviorSubject, withLatestFrom } from 'rxjs';

const saveClicks$ = new Subject<void>();
const draft$ = new BehaviorSubject('Bản nháp A');

saveClicks$.pipe(
  withLatestFrom(draft$)
).subscribe(([, draft]) => console.log('Lưu:', draft));

saveClicks$.next(); // Lưu: Bản nháp A
draft$.next('Bản nháp B');
saveClicks$.next(); // Lưu: Bản nháp B
```

Một lần click không cần “thay đổi form thứ n” đi kèm. Nó cần **giá trị form hiện tại**.

## 7. Khi nào việc ghép theo thứ tự là hợp lệ?

`zip` đúng khi hai nguồn có **mối quan hệ một–một theo vị trí**, và hệ thống có thể bảo đảm cả hai duy trì cùng một thứ tự logic.

Ví dụ một hệ thống học tập phát hai luồng riêng, cùng tuân thủ một thứ tự bản ghi do nguồn điều phối:

```ts
import { from, map, zip } from 'rxjs';

const questionIds$ = from(['Q01', 'Q02', 'Q03']);
const points$ = from([5, 10, 5]);

const scoredQuestions$ = zip(questionIds$, points$).pipe(
  map(([questionId, points]) => ({ questionId, points }))
);

scoredQuestions$.subscribe(value => console.log(value));

// { questionId: 'Q01', points: 5 }
// { questionId: 'Q02', points: 10 }
// { questionId: 'Q03', points: 5 }
```

Việc ghép chỉ đúng vì dữ liệu bài toán **quy định** phần tử thứ `i` của hai nguồn thuộc cùng câu hỏi. Nếu `points$` có thể bỏ sót một phần tử hoặc phát khác thứ tự, cặp thứ hai trở đi có thể bị lệch.

### Không dùng `zip` như phép join theo ID

Giả sử hai API độc lập trả kết quả theo tốc độ xử lý:

```text
Yêu cầu:        Q01      Q02
Điểm số về:    Q02:10   Q01:5
Tên câu hỏi:   Q01:"A"  Q02:"B"
zip sẽ ghép:   (Q01,10) (Q02,5)  <-- sai liên kết!
```

`zip` **không đọc khóa `questionId`**. Nó chỉ ghép lần phát thứ nhất với thứ nhất. Nếu cần liên kết theo khóa, hãy giữ ID trong payload và ghép bằng Map/index hoặc một cấu trúc keyed join phù hợp; nếu muốn kết hợp kết quả của từng request theo cùng ID, hãy tạo cặp ngay trong tác vụ của ID đó.

Ví dụ an toàn hơn khi nguồn điểm có thể đến không đúng thứ tự:

```ts
interface ScoreResult {
  questionId: string;
  points: number;
}

const questionIds = ['Q01', 'Q02'];

const scoreResults: ScoreResult[] = [
  { questionId: 'Q02', points: 10 },
  { questionId: 'Q01', points: 5 }
];

const pointsById = new Map(
  scoreResults.map(item => [item.questionId, item.points])
);

const joined = questionIds.map(questionId => ({
  questionId,
  points: pointsById.get(questionId) ?? null
}));

console.log(joined);
// [{questionId:'Q01',points:5}, {questionId:'Q02',points:10}]
```

Đây là phép ghép theo **ID nghiệp vụ**, khác với phép ghép theo **thứ tự phát**. Nó cho phép nhận diện bản ghi thiếu bằng `null` thay vì ghép nhầm.

## 8. Ví dụ Angular: hai nguồn sự kiện và một Signal hiển thị cặp đã ghép

Xây dựng một màn hình minh họa hai nguồn nhập độc lập: một nút phát mã sản phẩm, nút còn lại phát nhãn. Trong bài tập, ta **giả định rõ** mã và nhãn được đưa vào theo cùng thứ tự cần ghép. Mỗi khi đủ một mã và một nhãn, giao diện hiển thị một cặp mới.

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, zip } from 'rxjs';

interface MatchedItem {
  order: number;
  code: string;
  label: string;
}

@Component({
  selector: 'app-pairing-demo',
  standalone: true,
  template: `
    <button type="button" (click)="sendCode()">Phát mã</button>
    <button type="button" (click)="sendLabel()">Phát nhãn</button>

    <p>Đã ghép {{ matches().length }} cặp</p>
    <ul>
      @for (item of matches(); track item.order) {
        <li>{{ item.code }} — {{ item.label }}</li>
      }
    </ul>
  `
})
export class PairingDemoComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly codes = new Subject<string>();
  private readonly labels = new Subject<string>();

  private codeCount = 0;
  private labelCount = 0;

  readonly matches = signal<readonly MatchedItem[]>([]);

  constructor() {
    zip(this.codes, this.labels).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(([code, label]) => {
      this.matches.update(items => [
        ...items,
        { order: items.length + 1, code, label }
      ]);
    });
  }

  sendCode(): void {
    this.codeCount += 1;
    this.codes.next('P' + this.codeCount);
  }

  sendLabel(): void {
    this.labelCount += 1;
    this.labels.next('Nhãn ' + this.labelCount);
  }
}
```

Hãy thử bấm **Phát mã** hai lần trước, rồi **Phát nhãn** một lần:

- Sau hai lần phát mã: `zip` chưa có bộ nào; `matches()` vẫn là mảng rỗng.
- Sau một lần phát nhãn: xuất hiện cặp `['P1', 'Nhãn 1']`.
- Sau lần phát nhãn tiếp theo: xuất hiện cặp `['P2', 'Nhãn 2']`.
- Nếu chỉ phát thêm nhãn, nhãn mới sẽ đợi một mã tương ứng.

Những chi tiết Angular cần chú ý:

1. `Subject` là nguồn sự kiện do component sở hữu; không cần nhiều service chỉ để minh họa ghép.
2. `zip(...)` tạo **luồng cặp**, trong khi `matches` là **Signal chứa danh sách cặp hiện tại** cho template đọc.
3. `takeUntilDestroyed(this.destroyRef)` dừng subscription khi component bị hủy, tránh giữ việc quan sát ngoài vòng đời UI.
4. `matches.update(...)` tạo mảng mới. Tránh `this.matches().push(...)` vì sửa trực tiếp mảng không thông báo một thay đổi Signal rõ ràng.
5. Ví dụ chứng minh cơ chế `zip`, **không** chứng minh liên kết nghiệp vụ giữa mã và nhãn. Sản phẩm thật nên gửi chung `{ code, label }` hoặc dùng ID để xác thực liên kết nếu hai kênh có nguy cơ mất/thay đổi thứ tự.

Nếu chỉ cần **cặp mới nhất** thay vì danh sách lịch sử, có thể chuyển Observable sang Signal bằng `toSignal` với `initialValue` thích hợp trong injection context. `toSignal` lưu giá trị mới nhất, nên không dùng nó để tự động “ghi lịch sử mọi lần phát” nếu không có phép tích lũy riêng.

## 9. Dùng `zip` với HTTP trong Angular: được nhưng cần chọn đúng ngữ nghĩa

Hai yêu cầu HTTP trả một body mỗi lần:

```ts
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { map, zip } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

interface LearningPreferences {
  showCompleted: boolean;
}

// Trong service hoặc component có injection context:
const http = inject(HttpClient);

const viewModel$ = zip(
  http.get<Course[]>('/api/courses'),
  http.get<LearningPreferences>('/api/preferences')
).pipe(
  map(([courses, preferences]) => ({ courses, preferences }))
);
```

Giả định ứng dụng đã cấu hình `provideHttpClient()` và endpoint trả đúng hai kiểu dữ liệu như ví dụ. Với hai lời gọi `get` mặc định, mỗi request thường phát **một kết quả rồi hoàn tất**; `zip` phát một tuple khi cả hai trả dữ liệu.

Trong trường hợp chỉ cần đợi **cả hai tác vụ HTTP hoàn thành**, `forkJoin` thường diễn đạt ý định rõ hơn:

```ts
import { forkJoin } from 'rxjs';

const viewModel$ = forkJoin({
  courses: http.get<Course[]>('/api/courses'),
  preferences: http.get<LearningPreferences>('/api/preferences')
});
```

Sự khác biệt bộc lộ khi mỗi nguồn có thể phát **nhiều lần**. Nếu dùng `HttpClient` với `observe: 'events'` để quan sát tiến độ, `zip` sẽ ghép các sự kiện tiến độ theo chỉ số, **không mặc nhiên trả hai HTTP body cuối cùng**. Khi đó cần xác định lại loại thông báo nào muốn lấy và cách phối hợp chúng.

### Truy vấn thay đổi và hủy yêu cầu cũ

Nếu view model phụ thuộc vào bộ lọc người dùng thay đổi, mỗi thay đổi có thể cần **khởi tạo một nhóm request mới**. `zip` tự nó không xử lý việc “nhóm request nào còn là nhóm mới nhất”.

```ts
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, switchMap, zip
} from 'rxjs';

// queryControl: FormControl<string> được khai báo trong component.
// http: HttpClient đã được inject ở component.
const result$ = queryControl.valueChanges.pipe(
  map(query => query.trim()),
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query =>
    zip(
      http.get<Course[]>('/api/courses', { params: { q: query } }),
      http.get<LearningPreferences>('/api/preferences')
    ).pipe(
      map(([courses, preferences]) => ({
        kind: 'ready' as const, courses, preferences
      })),
      catchError(() => of({ kind: 'error' as const }))
    )
  )
);
```

Đây là đoạn code minh họa trong phạm vi class/ngữ cảnh đã có `queryControl` và `http`, chưa phải component đầy đủ. `switchMap` hủy subscription của **nhóm request trước** khi từ khóa mới đã vượt qua debounce/lọc. `zip` chỉ chịu trách nhiệm ghép hai kết quả **bên trong một nhóm**; các toán tử giải quyết hai bài toán khác nhau.

Cần thêm quản lý vòng đời khi `subscribe` ở component, ví dụ `takeUntilDestroyed` hoặc `toSignal`. Trong khoảng `debounceTime`, nhóm request cũ vẫn có thể hoạt động; nếu yêu cầu UI phải khớp ngay với ký tự vừa gõ, cần cơ chế gắn kết quả với từ khóa hoặc đổi chính sách hủy sớm hơn.

**Đặc biệt với tác vụ ghi:** hủy subscription HTTP ở client không đồng nghĩa backend đã hủy giao dịch. Không dùng `zip` hoặc `switchMap` để ngụ ý tự động bảo đảm các lệnh thanh toán/tạo đơn được thực hiện đúng một lần.

## 10. `zip` không thay thế mô hình state trong NgRx

`zip` nhận các **emission theo thứ tự**. Còn các selector của NgRx thường phản ánh **trạng thái mới nhất** được chọn từ Store.

Giả sử có `selectCart` và `selectDiscount`. Hai selector có thể phát với **tần suất khác nhau** tùy state nào thay đổi. Dùng:

```ts
// Không nên dùng như một cách ghép "giỏ hàng hiện tại + khuyến mãi hiện tại":
const summary$ = zip(
  store.select(selectCart),
  store.select(selectDiscount)
);
```

có thể khiến dữ liệu hiển thị bị ghép với các lần cập nhật **khác thời điểm**, hoặc chờ mãi bên selector không phát thêm lần tương ứng.

Để tính view model từ các trạng thái hiện tại trong **cùng Store**, hãy ưu tiên một selector suy ra dữ liệu:

```ts
import { createSelector } from '@ngrx/store';

// Giả định selectCart và selectDiscount đã được định nghĩa hợp lệ.
const selectCheckoutSummary = createSelector(
  selectCart,
  selectDiscount,
  (cart, discount) => ({
    cart,
    discount
  })
);

// Component:
// readonly checkoutSummary = store.selectSignal(selectCheckoutSummary);
```

`createSelector` tính giá trị từ các selector đầu vào và cho phép đọc bằng `selectSignal`. Nếu các nguồn thực sự độc lập và mục tiêu là kết hợp **giá trị mới nhất**, `combineLatest` là lựa chọn RxJS phù hợp.

Trong **NgRx Effects**, `zip` có thể hữu ích khi hai luồng độc lập được **bảo đảm tương ứng theo thứ tự**, nhưng nó không thể thay thế việc gắn `requestId`/`entityId` cho action, cũng không giải quyết chính sách concurrency. Nếu phản hồi API có thể đến sai thứ tự, nên đối chiếu theo ID và lựa chọn `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap` theo nghiệp vụ thay vì ghép action và response tùy tiện bằng `zip`.

## 11. Chi phí bộ đệm và những nguy cơ thực tế

`zip` phải đệm các giá trị đã phát nhưng chưa có đối tác. Điều này quan trọng nếu một nguồn rất nhanh hoặc vô hạn:

```ts
import { interval, NEVER, zip } from 'rxjs';

const fast$ = interval(10);
const silent$ = NEVER;

const combined$ = zip(fast$, silent$);

// Nếu subscribe combined$ và không hủy, fast$ liên tục phát,
// còn silent$ không bao giờ phát: không có tuple nào được tạo.
// Các giá trị từ fast$ có thể tích tụ trong bộ đệm.
```

Nguy cơ là **bộ đệm tăng không giới hạn** và dùng bộ nhớ ngày càng nhiều. `zip` **không phải** cơ chế backpressure tự động hay hàng đợi nghiệp vụ có giới hạn.

Các câu hỏi cần trả lời trước khi dùng `zip` với nguồn dài hạn:

- Có bảo đảm mọi nguồn đều tiếp tục phát và cùng tốc độ trung bình tương đối phù hợp không?
- Có thể mất sự kiện ở một nguồn, khiến toàn bộ giá trị sau đó bị ghép lệch không?
- Luồng có điểm dừng rõ ràng (`take(n)`, `takeUntil`, vòng đời component) không?
- Có cần chính sách giới hạn, chia lô hoặc bỏ qua giá trị từ nguồn quá nhanh không?
- Nếu bắt buộc ghép từng giao dịch, có thể dùng **ID** và hàng đợi nghiệp vụ được quản lý riêng thay vì chờ theo vị trí không?

Với stream vô hạn của UI, không nên tự động `zip` hai nguồn `valueChanges` chỉ vì chúng cùng ở một form. Một input có thể thay đổi mười lần còn input kia chỉ một lần; `zip` sẽ giữ nhiều giá trị chờ, trong khi UI thường muốn **giá trị hiện tại** của cả hai.

## 12. Kiểm thử `zip` theo thứ tự phát và hoàn tất

Với `Subject`, có thể kiểm thử các thứ tự phát **đồng bộ, xác định**, không cần chờ timer.

### 12.1. Phát nhanh/chậm và subscriber nhận đúng từng cặp

```ts
import { Subject, zip } from 'rxjs';

describe('zip', () => {
  it('ghép phần tử thứ i của mỗi nguồn, không ghép theo thời điểm', () => {
    const left$ = new Subject<string>();
    const right$ = new Subject<number>();
    const received: Array<[string, number]> = [];

    const sub = zip(left$, right$).subscribe(value => {
      received.push(value);
    });

    left$.next('A1');
    left$.next('A2');
    expect(received).toEqual([]);

    right$.next(10);
    expect(received).toEqual([['A1', 10]]);

    right$.next(20);
    expect(received).toEqual([['A1', 10], ['A2', 20]]);

    sub.unsubscribe();
  });
});
```

### 12.2. Complete sau khi dùng hết các giá trị đệm

```ts
import { Subject, zip } from 'rxjs';

it('vẫn ghép phần đệm của nguồn đã complete', () => {
  const left$ = new Subject<string>();
  const right$ = new Subject<number>();
  const received: Array<[string, number]> = [];
  let completed = false;

  zip(left$, right$).subscribe({
    next: pair => received.push(pair),
    complete: () => { completed = true; }
  });

  left$.next('A');
  left$.next('B');
  left$.complete();

  expect(completed).toBeFalse();

  right$.next(1);
  expect(completed).toBeFalse();

  right$.next(2);
  expect(received).toEqual([['A', 1], ['B', 2]]);
  expect(completed).toBeTrue();
});
```

### 12.3. Một nguồn không phát thì không có cặp

```ts
import { EMPTY, of, zip } from 'rxjs';

it('complete rỗng khi một nguồn là EMPTY', () => {
  const received: unknown[] = [];
  let completed = false;

  zip(of('A'), EMPTY).subscribe({
    next: value => received.push(value),
    complete: () => { completed = true; }
  });

  expect(received).toEqual([]);
  expect(completed).toBeTrue();
});
```

Với nguồn dùng thời gian, có thể kiểm tra thứ tự emission bằng `TestScheduler` hoặc marble tests. Chẳng hạn giả lập A phát liên tiếp `A1`, `A2` trước B phát lần đầu để chứng minh output đầu chỉ xuất hiện khi B có `B1`. Điều cần chứng minh là **thứ tự, điều kiện có đủ nguồn, giới hạn số bộ và việc teardown**, không phải kiểm thử nội bộ RxJS.

Với Angular, bổ sung kiểm thử component bị destroy trước khi có cặp thứ hai, nhằm xác nhận subscription không tiếp tục ghi Signal sau khi component đã mất. Với HTTP, kiểm thêm trường hợp một request lỗi hoặc một truy vấn mới thay thế nhóm request cũ.

## 13. Bài tập dự đoán luồng

### Bài A — Ghép theo lần phát, không theo thời điểm

Có hai nguồn Subject và các lệnh:

```ts
import { Subject, zip } from 'rxjs';

const x$ = new Subject<number>();
const y$ = new Subject<string>();
const results: Array<[number, string]> = [];

zip(x$, y$).subscribe(pair => results.push(pair));

x$.next(1);
x$.next(2);
y$.next('a');
x$.next(3);
y$.next('b');
y$.next('c');
```

Hãy dự đoán mảng `results` sau mỗi lần `y$.next(...)`.

<details>
<summary>Đáp án bài A</summary>

- Sau `y$.next('a')`: `[[1, 'a']]`.
- Sau `y$.next('b')`: `[[1, 'a'], [2, 'b']]`.
- Sau `y$.next('c')`: `[[1, 'a'], [2, 'b'], [3, 'c']]`.

`zip` ghép theo **vị trí thứ nhất, thứ hai, thứ ba**, bất kể hai nguồn phát xen kẽ như thế nào.

</details>

### Bài B — Số bộ tối đa và phần thừa

Dự đoán số lần `next` và giá trị:

```ts
import { of, zip } from 'rxjs';

const result$ = zip(
  of('A', 'B', 'C', 'D'),
  of(1, 2)
);
```

<details>
<summary>Đáp án bài B</summary>

`result$` phát **hai bộ**: `['A', 1]` và `['B', 2]`, rồi hoàn tất. `'C'` và `'D'` không có đối tác từ nguồn thứ hai nên không thành output.

</details>

### Bài C — Chọn toán tử thích hợp

Cho bốn mục tiêu độc lập:

1. Ghép bản ghi thứ `i` của hai nguồn được bảo đảm cùng thứ tự.
2. UI cần cập nhật ngay khi thay đổi bộ lọc hoặc giá trị sắp xếp.
3. Đợi hai HTTP request hữu hạn hoàn tất rồi lấy kết quả cuối mỗi nguồn.
4. Khi người dùng bấm Lưu, lấy dữ liệu form mới nhất dù chưa có sự kiện thay đổi form mới.

Chọn giữa `zip`, `combineLatest`, `forkJoin` và `withLatestFrom`.

<details>
<summary>Đáp án bài C</summary>

1. `zip` vì yêu cầu ghép theo **chỉ số phát**.
2. `combineLatest` vì UI cần **giá trị mới nhất** của mọi nguồn khi một nguồn thay đổi.
3. `forkJoin` vì chỉ cần **kết quả cuối** sau khi các nguồn hoàn tất.
4. `withLatestFrom` với click Lưu làm nguồn chính và form state làm nguồn phụ; hoặc đọc snapshot form/Signal trong handler.

</details>

### Bài D — Chọn đúng cách ghép theo nghiệp vụ

API A phát `{ id: 'Q1', name: 'Câu 1' }` rồi `{ id: 'Q2', name: 'Câu 2' }`. API B phát `{ id: 'Q2', score: 10 }` rồi `{ id: 'Q1', score: 5 }`.

1. Nếu dùng `zip` trực tiếp, hai tuple có đúng cùng `id` không?
2. Cách ghép nào đáp ứng yêu cầu “mỗi câu hỏi đi với điểm số của chính nó”?
3. Nếu B không bao giờ phát tiếp sau bản ghi đầu, `zip` có thể gặp vấn đề gì?

<details>
<summary>Đáp án bài D</summary>

1. **Không.** Tuple đầu có `Q1` với điểm của `Q2`; tuple thứ hai có `Q2` với điểm của `Q1`.
2. Ghép theo khóa `id`, ví dụ lập `Map` từ dữ liệu điểm rồi tra theo `id` của câu hỏi. Nếu nhận dữ liệu dần theo thời gian, dùng cơ chế lưu/đối chiếu theo khóa được quản lý rõ ràng.
3. `zip` có thể giữ các phần tử chưa có đối tác trong hàng đợi. Nếu nguồn B im lặng mà không complete, bộ thứ hai sẽ chờ vô thời hạn; với nguồn A phát liên tục có thể tích tụ bộ đệm.

</details>

## 14. Checklist trước khi dùng `zip`

- [ ] Hai hoặc nhiều nguồn có thực sự **cùng thứ tự logic** và số lần phát tương ứng không?
- [ ] Bài toán cần ghép theo **chỉ số phát**, thay vì giá trị mới nhất hoặc ID nghiệp vụ?
- [ ] Nếu một nguồn nhanh hơn nhiều, hàng đợi chưa ghép có thể tăng lớn không?
- [ ] Nguồn nào có thể phát rỗng, `complete` sớm hoặc không bao giờ phát?
- [ ] Có hiểu `zip` vẫn có thể dùng những giá trị đệm của nguồn đã complete không?
- [ ] Nếu một nguồn `error`, cả pipeline cần chuyển sang lỗi hay dùng fallback có ý nghĩa?
- [ ] Có cần `combineLatest` cho trạng thái UI, `forkJoin` cho các tác vụ hữu hạn, hay `withLatestFrom` cho hành động + snapshot không?
- [ ] Với HTTP trong Angular, có thật sự cần `zip` hay chỉ là đợi hai request một lần?
- [ ] Pipeline dài hạn đã hủy subscription bằng `takeUntilDestroyed`, `toSignal` hoặc cơ chế tương đương chưa?
- [ ] Các yêu cầu cũ và mới có được quản lý riêng bằng toán tử phù hợp như `switchMap` khi cần không?
- [ ] Với NgRx, có đang ghép nhầm những emission selector lệch nhịp thay vì dùng selector tổng hợp?
- [ ] Kiểm thử đã bao quát thứ tự phát lệch nhau, nguồn rỗng, nguồn complete sớm, lỗi và vòng đời destroy chưa?

**Ghi nhớ:** `zip` ghép **lần phát thứ `i` của mọi nguồn** thành một tuple, giữ các giá trị chưa ghép cho đến khi đủ đối tác và dừng khi không còn khả năng hình thành bộ mới. Nó không tự hiểu khóa nghiệp vụ, không chọn giá trị mới nhất và không tự đặt giới hạn bộ đệm. Chọn `zip` khi **thứ tự là hợp đồng dữ liệu**; với trạng thái hiện tại của Angular Signals/NgRx hoặc các luồng UI thay đổi lệch nhịp, hãy xét các phép kết hợp khác phù hợp hơn.
