# `debounceTime` để chờ người dùng ngừng nhập trong một khoảng

Khi người dùng tìm kiếm tin cho thuê trong Angular, mỗi ký tự gõ vào ô tìm kiếm có thể phát một sự kiện mới. Nếu ứng dụng gửi HTTP ngay cho mọi sự kiện, chuỗi nhập `x → xe → xe đ` sẽ tạo nhiều yêu cầu mà người dùng chưa thực sự muốn xem kết quả. Toán tử RxJS **`debounceTime`** cho phép **đợi một khoảng không có giá trị mới**, sau đó chỉ chuyển tiếp giá trị gần nhất. Đây là công cụ hữu ích để giảm lần gọi API, tính toán và cập nhật giao diện do những đợt sự kiện liên tiếp.

Bài học nằm trong chương **Thời gian và scheduler** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến việc tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là **ngữ nghĩa thời gian của `debounceTime`**, cách scheduler điều phối việc chờ, và cách đặt toán tử này đúng vị trí trong pipeline tìm kiếm.

Ví dụ sử dụng TypeScript ở chế độ `strict`, RxJS 7 và cách viết Angular với Reactive Forms. Thời gian trong ví dụ là thời gian quan sát của luồng sự kiện; khi chạy trên trình duyệt, timer có thể lệch nhẹ do event loop và cơ chế giới hạn timer, vì vậy không nên hiểu độ trễ là một cam kết chính xác tuyệt đối đến từng mili giây.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `debounceTime(dueTime)` giữ giá trị nào, bỏ giá trị nào, và khi nào giá trị được phát.
2. Vẽ dòng thời gian cho các sự kiện nhập liên tiếp, kể cả trường hợp nguồn hoàn tất hoặc gặp lỗi.
3. Phân biệt `debounceTime`, `distinctUntilChanged`, `throttleTime`, `auditTime`, `delay` và `switchMap`.
4. Chọn thứ tự chuẩn hóa, debounce, loại giá trị trùng và gọi HTTP trong Angular.
5. Nhận diện giới hạn quan trọng: request cũ **chưa bị `switchMap` hủy ngay** nếu sự kiện mới đang chờ ở `debounceTime`.
6. Dùng `asyncScheduler` và `TestScheduler` để hiểu/kiểm thử logic thời gian mà không phải chờ đồng hồ thật.
7. Xử lý trường hợp xóa từ khóa, thử lại sau lỗi và kiểm soát vòng đời subscription qua `AsyncPipe`, Signals hoặc NgRx.

## 2. `debounceTime` thực hiện điều gì?

`debounceTime(300)` quan sát một Observable và giữ lại **giá trị gần nhất đang chờ**. Mỗi giá trị mới trước khi khoảng chờ kết thúc sẽ **thay thế giá trị đang chờ và khởi động lại thời gian chờ**. Khi trải qua 300 ms mà không có giá trị mới, giá trị mới nhất được chuyển tiếp đến subscriber.

```ts
import { Subject, debounceTime } from 'rxjs';

const input$ = new Subject<string>();

const subscription = input$.pipe(
  debounceTime(300),
).subscribe(value => console.log('Tìm:', value));

// Trong giao diện thật, input$.next(...) được gọi khi người dùng nhập.
// Mỗi lần phát mới sẽ dời thời điểm có thể chuyển tiếp giá trị.
// Khi không còn sự kiện mới trong 300 ms, in ra giá trị gần nhất.

// Khi không cần theo dõi nữa:
subscription.unsubscribe();
input$.complete();
```

Toán tử **không gộp nhiều chuỗi thành một chuỗi** và cũng không sửa giá trị; nó quyết định **có phát giá trị nào tại thời điểm nào**. `debounceTime` phù hợp với những công việc mà giá trị cuối của một đợt thay đổi nhanh quan trọng hơn các giá trị trung gian, chẳng hạn gõ tìm kiếm hoặc thay kích thước cửa sổ.

### Dòng thời gian chi tiết

Giả sử người dùng gõ theo bảng dưới đây; độ chờ là 300 ms:

| Thời điểm | Giá trị nguồn phát | Giá trị đang chờ | Khi nào có thể phát? |
|---|---|---|---|
| `t = 0 ms` | `'x'` | `'x'` | `t = 300` nếu không có sự kiện khác |
| `t = 100 ms` | `'xe'` | `'xe'` | Hủy thời hạn cũ; dự kiến `t = 400` |
| `t = 240 ms` | `'xe '` | `'xe '` | Hủy thời hạn cũ; dự kiến `t = 540` |
| `t = 540 ms` | Không có sự kiện mới | Không còn giá trị chờ | Phát `'xe '` |
| `t = 1000 ms` | `'xe'` | `'xe'` | Dự kiến `t = 1300` |
| `t = 1300 ms` | Không có sự kiện mới | Không còn giá trị chờ | Phát `'xe'` |
| `t = 1500 ms` | `'máy'` | `'máy'` | Dự kiến `t = 1800` |
| `t = 1800 ms` | Không có sự kiện mới | Không còn giá trị chờ | Phát `'máy'` |

```text
Thời gian (ms):   0      100      240        540      1000     1300  1500  1800
Input:            x       xe       xe_                   xe             máy
                                      └─ im lặng 300 ms ─┘
Output:                                    xe_                     xe          máy
```

Trong biểu đồ, `xe_` biểu diễn chuỗi `'xe '` có khoảng trắng cuối, chỉ để dễ nhìn. Nếu ứng dụng dùng `map(text => text.trim())` trước khi debounce, giá trị đầu ra ở `t = 540` sẽ là `'xe'`. Bảng trên minh họa **`debounceTime` riêng lẻ**, chưa có bước chuẩn hóa hoặc loại giá trị trùng.

**Điểm cốt lõi:** khoảng chờ bắt đầu lại khi có **bất kỳ `next` mới** từ nguồn đi vào toán tử, kể cả khi giá trị mới giống giá trị trước. Điều này khác với `distinctUntilChanged`.

## 3. Khi nguồn hoàn tất hoặc gặp lỗi

Tâm điểm của `debounceTime` là đợi sự yên lặng trong một nguồn vẫn đang hoạt động. Nhưng cần phân biệt hai loại kết thúc của Observable:

- **Nguồn `complete`:** RxJS `debounceTime` phát ngay **giá trị đang chờ gần nhất**, nếu có, rồi hoàn tất. Nó không bắt subscriber đợi đủ phần thời gian còn lại.
- **Nguồn `error`:** thông báo lỗi đi ra, giá trị đang chờ **không được phát**. Cần xử lý lỗi bằng `catchError` ở vị trí phù hợp nếu muốn nguồn sự kiện tiếp tục làm việc.
- **Unsubscribe trước khi timer đến hạn:** subscription và tác vụ hẹn giờ tương ứng bị dọn; giá trị chờ không đi đến subscriber đã hủy.

Một ví dụ dễ làm người học ngạc nhiên:

```ts
import { debounceTime, of } from 'rxjs';

of('x', 'xe', 'xe đạp').pipe(
  debounceTime(300),
).subscribe(console.log);

// In "xe đạp" ngay khi nguồn hoàn tất đồng bộ,
// không đợi 300 ms của đồng hồ thật.
```

`of(...)` phát các giá trị và `complete` trong cùng một lần thực thi đồng bộ. Khi complete, `debounceTime` xả giá trị đang chờ. Vì vậy, ví dụ với `of(...)` **không đại diện cho việc người dùng gõ phím theo thời gian**. Để học và kiểm thử thời gian, dùng `Subject` kết hợp lịch phát có kiểm soát, hoặc `TestScheduler` với marble test.

Một nguồn `valueChanges` của biểu mẫu thường tồn tại lâu và không tự complete sau mỗi lần gõ. Trong trường hợp đó, thời gian chờ của `debounceTime` thực sự có cơ hội trôi qua giữa các lần nhập.

## 4. Scheduler là gì và `debounceTime` sử dụng nó ra sao?

**Scheduler** trong RxJS quy định cách một công việc được **lên lịch thực thi** theo thời gian hoặc thứ tự xử lý. Với `debounceTime`, scheduler được dùng để xác định và điều phối **thời điểm phát giá trị đang chờ**.

Chữ ký thường dùng:

```ts
debounceTime<T>(
  dueTime: number,
  scheduler?: SchedulerLike,
): MonoTypeOperatorFunction<T>
```

`dueTime` được tính bằng **mili giây**. `MonoTypeOperatorFunction<T>` có nghĩa toán tử nhận `Observable<T>` và trả `Observable<T>`: kiểu của giá trị không đổi. Scheduler mặc định là `asyncScheduler`.

```ts
import { asyncScheduler, debounceTime, fromEvent } from 'rxjs';

// Dùng scheduler mặc định:
const a$ = fromEvent<KeyboardEvent>(document, 'keyup').pipe(
  debounceTime(300),
);

// Ghi rõ scheduler để diễn đạt lựa chọn:
const b$ = fromEvent<KeyboardEvent>(document, 'keyup').pipe(
  debounceTime(300, asyncScheduler),
);
```

Hai pipeline có ngữ nghĩa lên lịch tương đương trong tình huống này. `asyncScheduler` dùng cơ chế lên lịch bất đồng bộ theo môi trường thực thi; **nó không tạo một luồng xử lý (thread) riêng**. Nếu tab trình duyệt bị giảm ưu tiên hoặc luồng JavaScript đang bận, thời điểm callback chạy thực tế có thể muộn hơn thời hạn yêu cầu.

Trong chương thời gian và scheduler, cần phân biệt các khái niệm:

| Khái niệm | Vai trò |
|---|---|
| `dueTime` | Độ dài khoảng im lặng cần có, ví dụ 300 ms |
| `asyncScheduler` | Scheduler mặc định dùng cho `debounceTime` và nhiều toán tử có thời gian |
| `TestScheduler` | Đồng hồ ảo và lịch sự kiện giả lập, cho phép test bằng frame |
| `observeOn(scheduler)` | Sắp lịch **chuyển tiếp thông báo** qua một scheduler |
| `subscribeOn(scheduler)` | Sắp lịch **thao tác đăng ký vào nguồn** |

`observeOn` và `subscribeOn` không tự tạo ngữ nghĩa “chờ tới khi ngừng gõ”. Ngược lại, `debounceTime` làm điều đó thông qua việc giữ/thay thế giá trị đang chờ. Đừng thay `debounceTime(300)` bằng `delay(300)` hoặc `observeOn(asyncScheduler)` rồi kỳ vọng các giá trị trung gian biến mất.

Trong test, `TestScheduler.run(...)` cung cấp thời gian ảo để kiểm tra các toán tử thời gian mà không cần `setTimeout` thật. Các toán tử dùng scheduler mặc định tương thích với cơ chế này trong `run` mode. Việc đó làm test nhanh, có thể dự đoán và ít bị lỗi do máy chạy chậm.

## 5. Phân biệt `debounceTime` với toán tử gần giống

| Toán tử | Quy tắc phát | Tình huống phù hợp |
|---|---|---|
| `debounceTime(300)` | Chỉ phát giá trị mới nhất sau 300 ms không có `next` mới | Tìm kiếm sau khi dừng gõ |
| `distinctUntilChanged()` | Bỏ giá trị bằng giá trị **đã phát gần nhất**, không dùng đồng hồ | Tránh xử lý lại bộ lọc giống nhau |
| `throttleTime(300)` | Mặc định phát giá trị đầu, rồi bỏ giá trị trong cửa sổ 300 ms | Hạn chế tần suất phản ứng với sự kiện nhanh |
| `auditTime(300)` | Ở cuối mỗi cửa sổ đang quan sát, phát giá trị mới nhất | Làm thưa luồng thay đổi dày đặc theo khoảng |
| `sampleTime(300)` | Lấy giá trị gần nhất tại các mốc lấy mẫu định kỳ nếu có giá trị phù hợp | Theo dõi tín hiệu theo nhịp cố định |
| `delay(300)` | Dời các giá trị `next` thêm 300 ms, không loại các giá trị trung gian | Mô phỏng hoặc trì hoãn thời điểm nhận |
| `switchMap(...)` | Chuyển sang inner Observable mới và ngắt đăng ký inner trước | Chỉ theo dõi request tìm kiếm mới nhất |

Ví dụ nếu nguồn phát `A` tại 0 ms, `B` tại 100 ms và `C` tại 200 ms:

- `debounceTime(300)` dự kiến chỉ phát `C` tại 500 ms nếu nguồn vẫn hoạt động và không có giá trị mới.
- `delay(300)` vẫn phát cả `A`, `B`, `C` nhưng lần lượt muộn hơn.
- `throttleTime(300)` với cấu hình mặc định thường phát `A` ngay và bỏ `B`, `C` trong cửa sổ đầu.
- `distinctUntilChanged()` phát cả ba vì `A`, `B`, `C` đều khác nhau.

**Không có toán tử nào đơn lẻ giải quyết mọi vấn đề.** Khi muốn vừa đợi người dùng dừng gõ vừa tránh lặp chuỗi và loại kết quả HTTP cũ, có thể cần phối hợp `debounceTime`, `distinctUntilChanged` và `switchMap`.

## 6. Chuẩn hóa, debounce rồi loại giá trị trùng

Người dùng có thể gõ `' xe đạp '` rồi xóa khoảng trắng thành `'xe đạp'`. Hai sự kiện đầu vào khác nhau nhưng từ khóa gửi API có thể tương đương. Hãy chuẩn hóa trước khi gửi, rồi loại các giá trị chuẩn hóa bị lặp liên tiếp:

```ts
import {
  Observable, debounceTime, distinctUntilChanged, map,
} from 'rxjs';

function normalizeKeyword(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ');
}

function normalizedSearch(
  input$: Observable<string>,
): Observable<string> {
  return input$.pipe(
    map(normalizeKeyword),
    debounceTime(300),
    distinctUntilChanged(),
  );
}
```

Trình tự trên diễn đạt nghiệp vụ: **đợi sau sự kiện nhập gần nhất**, rồi **kiểm tra xem từ khóa cuối đã khác từ khóa từng gửi chưa**.

### Vì sao thứ tự hai toán tử quan trọng?

So sánh hai pipeline:

```ts
const afterDebounce$ = input$.pipe(
  map(normalizeKeyword),
  debounceTime(300),
  distinctUntilChanged(),
);

const beforeDebounce$ = input$.pipe(
  map(normalizeKeyword),
  distinctUntilChanged(),
  debounceTime(300),
);
```

Giả sử nguồn phát `'xe'` tại `t = 0` rồi lại `'xe'` tại `t = 200 ms`:

- **`afterDebounce$`:** giá trị thứ hai làm đồng hồ debounce bắt đầu lại; `'xe'` được phát khoảng `t = 500 ms` nếu không có thêm sự kiện.
- **`beforeDebounce$`:** giá trị thứ hai bị `distinctUntilChanged` bỏ ngay, không đến `debounceTime` để đặt lại thời gian; `'xe'` có thể phát khoảng `t = 300 ms`.

Cả hai đều có thể hợp lệ. Nếu UX yêu cầu **300 ms im lặng tính từ mọi lần người dùng gõ**, đặt `debounceTime` trước `distinctUntilChanged` thường phù hợp hơn. Nếu cần xem việc nhập lại cùng giá trị là không có thay đổi và không nên đặt lại lịch, đổi vị trí theo yêu cầu đó.

Tương tự, nếu dùng `distinctUntilChanged` **trước** `map(normalizeKeyword)`, chuỗi `' xe đạp '` và `'xe đạp'` không bằng nhau lúc so sánh, dẫn tới những emission dư sau chuẩn hóa. Khi các phép tương đương phụ thuộc quy tắc nghiệp vụ, hãy so sánh giá trị **đã chuẩn hóa**.

### Khi dùng object thay vì string

`FormGroup.valueChanges` có thể phát object mới cho mỗi lần thay đổi. `distinctUntilChanged()` mặc định so sánh object bằng `===` (tham chiếu), nên hai object khác nhau dù cùng nội dung vẫn có thể được phát. Khi tìm kiếm theo nhiều bộ lọc, dùng comparator:

```ts
type SearchCriteria = Readonly<{
  keyword: string;
  cityId: string | null;
  minPriceVnd: number | null;
}>;

function normalizeCriteria(value: SearchCriteria): SearchCriteria {
  return { ...value, keyword: normalizeKeyword(value.keyword) };
}

function sameCriteria(a: SearchCriteria, b: SearchCriteria): boolean {
  return a.keyword === b.keyword
    && a.cityId === b.cityId
    && a.minPriceVnd === b.minPriceVnd;
}

const criteria$ = criteriaInput$.pipe(
  map(normalizeCriteria),
  debounceTime(300),
  distinctUntilChanged(sameCriteria),
);
```

Ở ví dụ này, `criteriaInput$` là nguồn `Observable<SearchCriteria>` được tạo bởi form hoặc service. Comparator trả **`true` khi hai bộ lọc tương đương và giá trị mới cần bị bỏ**. Phân biệt `null` với `0` nếu chúng có ý nghĩa riêng; không dùng phép kiểm tra truthy để gộp nhầm hai trường hợp.

## 7. Ví dụ Angular: tìm kiếm sau khi người dùng ngừng gõ

Màn hình tìm tin cho thuê có các yêu cầu:

1. Người dùng nhập vào `FormControl<string>`; khoảng trắng thừa được chuẩn hóa.
2. Đợi 300 ms không có nhập mới trước khi quyết định gọi API.
3. Nếu truy vấn đã gửi trước đó giống truy vấn hiện tại, không gọi API lại chỉ vì sự kiện nhập lặp.
4. Chỉ kết quả của truy vấn mới nhất **đã đi tới `switchMap`** được chuyển tới giao diện.
5. Phân biệt `idle`, `loading`, `success` (kể cả mảng rỗng) và `failure`.
6. Sau lỗi HTTP, người dùng vẫn có thể tiếp tục nhập để tìm.

### Kiểu dữ liệu và facade

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable, catchError, concat, debounceTime, distinctUntilChanged,
  map, of, shareReplay, startWith, switchMap,
} from 'rxjs';

export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}

export type SearchView =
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

function normalizeKeyword(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ');
}

@Injectable({ providedIn: 'root' })
export class ListingSearchFacade {
  private readonly http = inject(HttpClient);

  readonly keyword = new FormControl('', { nonNullable: true });

  readonly view$: Observable<SearchView> = this.keyword.valueChanges.pipe(
    map(normalizeKeyword),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') {
        return of<SearchView>({ kind: 'idle' });
      }

      const result$: Observable<SearchView> = this.http
        .get<readonly Listing[]>('/api/listings', {
          params: { q: query },
        })
        .pipe(
          map((items): SearchView => ({
            kind: 'success',
            query,
            items,
          })),
          catchError(() => of<SearchView>({
            kind: 'failure',
            query,
            message: 'Không thể tìm tin. Vui lòng thử lại.',
          })),
        );

      return concat(
        of<SearchView>({ kind: 'loading', query }),
        result$,
      );
    }),
    startWith<SearchView>({ kind: 'idle' }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Trong code này, `FormControl` được khởi tạo bằng chuỗi rỗng, và `startWith({ kind: 'idle' })` nằm **ở luồng trạng thái** để giao diện có giá trị ban đầu ngay khi subscribe. Vì không có `startWith` ở `valueChanges`, facade không tự gửi HTTP cho giá trị khởi tạo; nó bắt đầu tìm khi có thay đổi giá trị biểu mẫu. Nếu cần tự tìm cho một từ khóa đã có sẵn lúc khởi tạo, có thể thêm `startWith(this.keyword.value)` vào **đầu luồng từ khóa**, nhưng chú ý từ khóa khởi tạo cũng sẽ đi qua `debounceTime`.

Giải thích các bước:

1. `valueChanges` phát chuỗi mới theo các lần cập nhật FormControl.
2. `map(normalizeKeyword)` bỏ khoảng trắng đầu/cuối và gộp khoảng trắng ở giữa.
3. `debounceTime(300)` chờ sau lần phát gần nhất; nếu người dùng tiếp tục gõ, lịch chờ được đặt lại.
4. `distinctUntilChanged()` không đưa cùng một truy vấn chuẩn hóa liên tiếp tới HTTP.
5. `switchMap` ngắt subscription của request cũ **khi có truy vấn mới từ bước 4**, rồi mở nhánh mới.
6. `concat` phát `loading` trước khi nhận kết quả; `catchError` ở **trong** request biến lỗi thành `failure` và giữ cho `valueChanges` có thể hoạt động sau đó.
7. `shareReplay({ bufferSize: 1, refCount: true })` cho nhiều người đọc cùng instance `view$` sử dụng chung pipeline, giữ giá trị mới nhất cho subscriber đến sau và ngắt upstream khi không còn người nghe.

Như vậy `debounceTime` giảm **số lần bắt đầu công việc**, còn `switchMap` giải quyết **thay đổi nguồn kết quả bất đồng bộ**. Nếu nhiều component cùng đọc `view$`, phải dùng chung instance facade phù hợp; nếu mỗi component dựng lại một pipeline riêng, chúng vẫn có thể tạo request độc lập.

`HttpClient.get<readonly Listing[]>` chỉ khai báo kiểu với TypeScript, **không tự xác thực JSON lúc chạy**. Khi dữ liệu API không đáng tin cậy, dùng `http.get<unknown>` rồi parse/validate ở biên trước khi phát `success`.

### Template đọc đúng từng trạng thái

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
  [formControl]="facade.keyword"
/>

@if (facade.view$ | async; as view) {
  @if (view.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (view.kind === 'loading') {
    <p role="status">Đang tìm: {{ view.query }}</p>
  } @else if (view.kind === 'failure') {
    <p role="alert">{{ view.message }}</p>
  } @else if (view.kind === 'success') {
    @if (view.items.length === 0) {
      <p>Không có tin phù hợp với “{{ view.query }}”.</p>
    } @else {
      @for (item of view.items; track item.id) {
        <article>
          <h3>{{ item.title }}</h3>
          <p>{{ item.pricePerDayVnd }} VND/ngày</p>
        </article>
      }
    }
  }
}
```

`AsyncPipe` tạo và hủy subscription theo vòng đời view. Trong một component hoặc service tự gọi `subscribe()`, hãy quản lý việc dọn subscription rõ ràng, chẳng hạn `takeUntilDestroyed()` trong Angular injection context. `debounceTime` tự dọn lịch đang chờ khi pipeline bị unsubscribe.

## 8. Giới hạn quan trọng: request cũ có thể trả trong lúc đang debounce

Pipeline phổ biến là:

```ts
query$.pipe(
  debounceTime(300),
  switchMap(query => api.search(query)),
);
```

Ở đây, `query$` là `Observable<string>` và `api.search(query)` trả một Observable kết quả HTTP. Hãy xét tình huống:

| Thời điểm | Sự kiện |
|---|---|
| `t = 0 ms` | Request cho truy vấn `A` đang hoạt động |
| `t = 100 ms` | Người dùng bắt đầu nhập truy vấn `B` |
| `t = 250 ms` | Request A trả kết quả |
| `t = 400 ms` | `debounceTime(300)` mới phát B nếu người dùng không gõ thêm |
| `t = 400 ms` | `switchMap` ngắt A nếu nó còn chạy và bắt đầu B |

Tại `t = 250 ms`, `switchMap` **chưa nhận được B**, nên kết quả A **vẫn có thể được phát**. `debounceTime` không tự báo cho `switchMap` rằng có một sự kiện đầu vào mới đang chờ. Với một màn hình cho phép hiển thị dữ liệu cũ trong lúc người dùng còn gõ, điều này có thể chấp nhận được. Nếu sản phẩm yêu cầu “ngay khi từ khóa thay đổi, không cho kết quả cũ xuất hiện nữa”, cần đổi cấu trúc luồng.

### Ngắt cũ ngay, chỉ trì hoãn request mới

Một cách là để `switchMap` nhận query **trước** giai đoạn chờ, rồi đặt `timer` trong inner:

```ts
import {
  Observable, concat, map, of, switchMap, timer,
} from 'rxjs';

// Trích trong một facade có this.http và this.keyword như ví dụ trước.
const viewWithImmediateCancel$ = this.keyword.valueChanges.pipe(
  map(normalizeKeyword),
  switchMap(query => {
    if (query === '') {
      return of<SearchView>({ kind: 'idle' });
    }

    const delayedResponse$: Observable<SearchView> = timer(300).pipe(
      switchMap(() => this.http.get<readonly Listing[]>(
        '/api/listings', { params: { q: query } },
      ).pipe(
        map((items): SearchView => ({
          kind: 'success', query, items,
        })),
        catchError(() => of<SearchView>({
          kind: 'failure', query, message: 'Không thể tìm tin',
        })),
      )),
    );

    return concat(
      of<SearchView>({ kind: 'loading', query }),
      delayedResponse$,
    );
  }),
);
```

Đoạn code này dùng các import `catchError` và `SearchView` đã định nghĩa trong ví dụ facade; đặt logic trong chính class hoặc điều chỉnh các tên theo dự án. Khi có sự kiện query mới, outer `switchMap` lập tức unsubscribe **cả timer đang đợi hoặc HTTP đang chạy**, rồi phát `loading` cho query mới. Nếu query rỗng, nó chuyển ngay về `idle`. Request mới chỉ bắt đầu sau 300 ms không có sự kiện mới.

Về mặt ý nghĩa, đây là **debounce bằng chuyển nguồn sang timer**. Nó khác cách dùng `debounceTime` trước `switchMap` ở thời điểm hủy request cũ và phát trạng thái. Dùng cấu trúc nào phải dựa trên yêu cầu UI, và cần kiểm thử rõ hai thời điểm **hủy cũ** và **bắt đầu mới**.

Ở phiên bản trên, cả sự kiện nhập lại cùng chuỗi cũng làm timer bắt đầu lại; nếu muốn bỏ lặp thì thêm `distinctUntilChanged` có cân nhắc trước `switchMap`. Việc thêm này khiến các sự kiện giống nhau không còn đặt lại timer, một lựa chọn UX có chủ ý chứ không phải mặc định vô hại.

## 9. Xóa truy vấn rỗng, nút tìm ngay và lệnh thử lại

Ba tình huống cần chính sách khác nhau:

- **Gõ từng ký tự:** thường chờ `debounceTime(300)` để giảm request.
- **Xóa toàn bộ ô tìm kiếm:** nhiều giao diện muốn chuyển ngay về `idle` và hủy request cũ, không chờ 300 ms.
- **Bấm “Tìm ngay” hoặc “Thử lại”:** đây là một **lệnh có chủ đích**, có thể cần thực thi ngay dù từ khóa không đổi.

Không nên làm như sau nếu muốn xóa ô tìm kiếm hủy request cũ:

```ts
const wrong$ = query$.pipe(
  map(normalizeKeyword),
  filter(query => query !== ''),
  debounceTime(300),
  switchMap(query => api.search(query)),
);
```

Vì chuỗi rỗng bị `filter` loại, `switchMap` **không nhận được sự kiện xóa**. Request cũ có thể tiếp tục và state vẫn hiển thị kết quả trước đó. Nếu chỉ cần chuyển về `idle` sau khoảng chờ, giữ chuỗi rỗng trong luồng và xử lý nó ngay trong `switchMap` như ví dụ facade chính.

Khi cần xử lý xóa ngay nhưng vẫn dùng `debounceTime` cho truy vấn khác rỗng, có thể tách thành luồng trạng thái UI và luồng request, hoặc dùng mô hình `switchMap` + `timer` ở mục trước. Tránh ghép hai nguồn sự kiện không được đồng bộ rồi để request chậm ghi đè trạng thái `idle`; nếu tách nhiều luồng, phải quy định rõ nguồn nào được quyền cập nhật state.

### Retry cùng từ khóa không phải dữ liệu nhập trùng

Sau một lỗi, người dùng nhấn “Thử lại” với cùng từ khóa. Nếu lệnh retry bị đưa qua `distinctUntilChanged()` ở dòng từ khóa thì nó có thể bị bỏ, và không có HTTP mới. Một thiết kế rõ ràng là **tách luồng giá trị điều kiện và luồng lệnh**:

```ts
import {
  Subject, merge, shareReplay, withLatestFrom,
} from 'rxjs';

// Trong service:
const retry$ = new Subject<void>();

const canonicalQuery$ = keyword.valueChanges.pipe(
  startWith(keyword.value),
  map(normalizeKeyword),
  debounceTime(300),
  distinctUntilChanged(),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const searchTriggers$ = merge(
  canonicalQuery$,
  retry$.pipe(
    withLatestFrom(canonicalQuery$),
    map(([, query]) => query),
  ),
);

// Chỉ đặt switchMap ở phía sau searchTriggers$.
// Không đặt distinctUntilChanged() sau merge, vì sẽ chặn retry cùng query.
```

Trong snippet này, `keyword` là `FormControl<string>` với `nonNullable: true`. `canonicalQuery$` đại diện cho giá trị đã debounce, còn `retry$` phát **ý định thao tác**. `withLatestFrom` cần luồng query đã phát ít nhất một lần. Khi thiết kế lệnh retry phải dùng được ngay cả trước khi debounce đầu tiên hoàn thành, nên cân nhắc giữ một nguồn query hiện tại riêng hoặc xử lý lệnh bằng giá trị form tại thời điểm nhấn. Với luồng `Subject` thông thường, lệnh khi không có subscriber không được lưu để xử lý về sau.

Nếu UX yêu cầu nút **“Tìm ngay”** chạy trước thời hạn debounce, nên đặt một nguồn trigger riêng đi trực tiếp vào phần gọi API. Không chờ một toán tử debounce trên mọi loại sự kiện, vì người dùng đã thể hiện ý định thực hiện ngay.

## 10. Chọn độ chờ bao nhiêu là hợp lý?

Không tồn tại một giá trị `dueTime` tối ưu cho mọi trường hợp. Giá trị thường dùng cho tìm kiếm văn bản là vài trăm mili giây, nhưng cần cân bằng:

| Độ chờ minh họa | Trải nghiệm thường thấy | Điểm cần đo |
|---|---|---|
| `100–200 ms` | Phản hồi tương đối nhanh, nhưng dễ gửi nhiều request hơn | Số request khi gõ nhanh, tải API |
| `250–400 ms` | Cân bằng giữa độ phản hồi và giảm request cho tìm kiếm nhập tay | Tỷ lệ request bị hủy, thời gian tới kết quả |
| `500–800 ms` | Ít request hơn, nhưng có thể gây cảm giác chậm | Tỷ lệ bỏ tìm kiếm, mức độ người dùng chờ |

Đây là **khoảng tham khảo để thử nghiệm**, không phải quy tắc kỹ thuật cố định. Chọn độ chờ dựa trên tốc độ nhập thực tế, độ trễ mạng, chi phí backend, độ dài từ khóa và kỳ vọng của sản phẩm. Có trường hợp nên dùng `updateOn: 'blur'` hoặc nút “Tìm” rõ ràng thay vì tìm ngay khi gõ. Với dữ liệu trong bộ nhớ có thể tính rất nhanh, debounce đôi khi chỉ làm giao diện có cảm giác chậm hơn mà không tiết kiệm đáng kể.

Ngoài ra, debounce **không giới hạn tổng số request theo thời gian dài**. Người dùng có thể gõ từng ký tự, dừng đủ 300 ms sau mỗi ký tự, và vẫn tạo một request cho mỗi lần dừng. Nếu backend có hạn mức chặt, có thể cần cache, giới hạn tần suất ở tầng API, hoặc thay đổi cách tải dữ liệu.

## 11. Angular Signals, NgRx và quản lý subscription

### Signals

Nếu giao diện đã dùng Signals, có thể chuyển `view$` thành Signal bằng `toSignal`:

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-search-signal',
  standalone: true,
  template: `<p>{{ view().kind }}</p>`,
})
export class SearchSignalComponent {
  private readonly facade = inject(ListingSearchFacade);
  private readonly initialView: SearchView = { kind: 'idle' };

  readonly view = toSignal(this.facade.view$, {
    initialValue: this.initialView,
  });
}
```

`toSignal` tạo subscription khi được gọi và mặc định dọn theo vòng đời injection context. Nó giữ snapshot mới nhất để template đọc bằng `view()`. **Debounce vẫn nên nằm ở trước bước HTTP**, vì việc chặn cập nhật ở Signal không thể hoàn tác request đã được gửi. Nếu chuyển một nguồn `toObservable(signal)` để gọi HTTP, có thể đặt `debounceTime` trên Observable đó với cùng ngữ nghĩa chờ, nhưng cần hiểu thời điểm phát của bridge Signals/RxJS và kiểm thử trường hợp cụ thể.

### NgRx

Một Effect tìm kiếm có thể lắng nghe các action chứa truy vấn. Khi action được phát theo mỗi lần gõ, đặt `debounceTime` trước `switchMap` sẽ giảm số request. Nhưng với một luồng action gồm cả `searchChanged` và `searchSubmitted`, không nên debounce chung tất cả action nếu nút “Tìm” phải chạy ngay.

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, debounceTime, distinctUntilChanged, map, of, switchMap } from 'rxjs';

@Injectable()
export class SearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ListingApiService);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(ListingActions.queryChanged),
    map(action => action.query.trim()),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(query => this.api.search(query).pipe(
      map(items => ListingActions.searchSucceeded({ query, items })),
      catchError(() => of(ListingActions.searchFailed({
        query,
        message: 'Không thể tìm tin',
      }))),
    )),
  ));
}
```

`ListingActions` và `ListingApiService` là các action/service đã định nghĩa trong ứng dụng; đoạn code minh họa vị trí toán tử trong Effect. Khi `query` rỗng, cần xử lý action reset hoặc nhánh `of(reset)` trong `switchMap`, không mặc định gửi HTTP với chuỗi rỗng. Nếu reducer được cập nhật `queryChanged` **ngay khi người dùng gõ**, UI có thể biết query mới trước khi Effect debounce, nhưng Effect vẫn đang theo dõi request cũ tới lúc nhận emission đã debounce. Thiết kế cập nhật state và các hàng rào `requestId` theo phạm vi dữ liệu để tránh phản hồi cũ ghi đè UI.

NgRx selector và Signal `computed` có thể giúp giảm tính toán dẫn xuất, nhưng chúng không thay thế việc giảm **số lần khởi tạo tác vụ bất đồng bộ** ở luồng điều khiển. Chọn chỗ debounce gần nguồn sinh sự kiện có ý nghĩa, và chọn subscription/cache theo phạm vi sử dụng chung.

## 12. Kiểm thử thời gian bằng `TestScheduler`

Đối với toán tử thời gian, test không nên phụ thuộc vào `setTimeout` thực và đoán xem máy CI có chạy nhanh hay không. `TestScheduler` mô phỏng đồng hồ bằng các **frame**. Trong `run` mode, một ký tự `-` trong marble string tương ứng **1 ms thời gian ảo** theo cấu hình mặc định.

Ví dụ nguồn phát `a` ở frame 1, `b` ở frame 3, `c` ở frame 8, hoàn tất ở frame 15; dùng `debounceTime(3)`:

```ts
import { debounceTime } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('debounceTime', () => {
  it('chỉ phát giá trị sau khoảng im lặng', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const input = hot('-a-b----c------|', {
        a: 'x',
        b: 'xe',
        c: 'máy',
      });

      const output = input.pipe(debounceTime(3));

      // a (frame 1) bị b (frame 3) thay thế trước hạn frame 4.
      // b phát ở frame 6; c phát ở frame 11.
      expectObservable(output).toBe('------b----c---|', {
        b: 'xe',
        c: 'máy',
      });
    });
  });
});
```

Test này kiểm tra quy tắc **giá trị mới thay giá trị đang chờ**. Có thể thêm test cho `distinctUntilChanged` sau debounce để kiểm tra hai đợt nhập cách xa nhau nhưng có cùng chuỗi chuẩn hóa chỉ tạo một lần tìm kiếm mới.

### Test nguồn hoàn tất khi vẫn còn giá trị đang chờ

```ts
it('phát giá trị đang chờ khi nguồn complete', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const input = cold('a-b|', { a: 'x', b: 'xe' });
    const output = input.pipe(debounceTime(5));

    // Nguồn complete ở frame 3, trước hạn chờ của b ở frame 7.
    // debounceTime phát b và complete ngay tại frame 3.
    expectObservable(output).toBe('---(b|)', { b: 'xe' });
  });
});
```

### Test lỗi không xả giá trị đang chờ

```ts
it('chuyển error và không phát giá trị đang chờ', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const input = cold('a-#', { a: 'x' }, 'source-error');
    const output = input.pipe(debounceTime(5));

    expectObservable(output).toBe('--#', undefined, 'source-error');
  });
});
```

Các test dùng virtual time cho phép kiểm tra ngữ nghĩa của `debounceTime` không phụ thuộc vào độ chậm của trình duyệt. Kịch bản thực tế còn nên bao gồm: phát trùng liên tiếp, xoá query, retry, đổi query khi HTTP đang chờ, và hủy view trước khi thời hạn debounce kết thúc.

## 13. Kiểm thử tích hợp Angular với HTTP

Với `HttpTestingController`, ta có thể xác minh **trước 300 ms chưa gọi HTTP**, **sau 300 ms chỉ có một request cho đợt nhập**, và **khi query mới đi tới `switchMap`, request cũ được hủy**. Ví dụ sau dành cho `ListingSearchFacade` ở mục 7:

```ts
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ListingSearchFacade', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ListingSearchFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('đợi 300 ms và chỉ nhận kết quả query mới nhất', fakeAsync(() => {
    const facade = TestBed.inject(ListingSearchFacade);
    const httpMock = TestBed.inject(HttpTestingController);
    const states: SearchView[] = [];
    const sub = facade.view$.subscribe(state => states.push(state));

    facade.keyword.setValue('xe');
    tick(150);
    facade.keyword.setValue('xe đạp');

    tick(299);
    httpMock.expectNone('/api/listings');

    tick(1);
    const first = httpMock.expectOne(request =>
      request.url === '/api/listings'
        && request.params.get('q') === 'xe đạp',
    );

    // Lần gõ mới sẽ phải vượt qua debounce trước khi switchMap đổi nguồn.
    facade.keyword.setValue('máy ảnh');
    tick(300);

    expect(first.cancelled).toBeTrue();
    const second = httpMock.expectOne(request =>
      request.url === '/api/listings'
        && request.params.get('q') === 'máy ảnh',
    );
    second.flush([{
      id: 'L-9', title: 'Máy ảnh', pricePerDayVnd: 120_000,
    }]);

    expect(states[states.length - 1].kind).toBe('success');
    sub.unsubscribe();
    httpMock.verify({ ignoreCancelled: true });
  }));
});
```

Test này kiểm tra tương tác giữa `debounceTime` và `switchMap` trong ứng dụng Angular. Nó cũng thể hiện chính xác giới hạn đã nêu: request đầu chỉ được unsubscribe **sau khi** 300 ms của query mới trôi qua. Nếu sản phẩm yêu cầu hủy ngay khi nhập, cần dùng cấu trúc `switchMap` + `timer` và thay test theo thời điểm hủy mới.

Với `fakeAsync` và `tick`, các timer mà zone kiểm soát được tiến theo thời gian giả lập. Với marble test thuần RxJS, `TestScheduler` là công cụ phù hợp hơn để mô tả từng frame; với kiểm thử facade HTTP và Angular DI, `HttpTestingController` giúp xác minh request thật của `HttpClient`.

## 14. Lỗi phổ biến

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Gõ mỗi ký tự đều gọi HTTP | Chưa debounce hoặc đặt toán tử sau HTTP | Đưa `debounceTime` trước việc tạo request |
| Chạy `of('a','b')` mà kết quả xuất hiện ngay | Nguồn hoàn tất đồng bộ, `debounceTime` xả giá trị đang chờ | Dùng nguồn có thời gian hoặc `TestScheduler` để kiểm thử |
| Hai lần nhập cách xa nhau vẫn gọi cùng query | `debounceTime` không so sánh nội dung | Thêm `distinctUntilChanged` sau chuẩn hóa |
| Chuỗi cùng nghĩa nhưng khác khoảng trắng vẫn tạo request | So sánh trước chuẩn hóa | `map(normalizeKeyword)` trước debounce/so sánh |
| Khi xóa input vẫn thấy kết quả cũ trong một lúc | Query rỗng đang chờ debounce | Thiết kế reset ngay hoặc chấp nhận UX chờ theo yêu cầu |
| Phản hồi cũ xuất hiện sau khi đã bắt đầu gõ query mới | `switchMap` chưa nhận query mới do debounce | Chuyển `switchMap` ra ngoài bước chờ nếu cần hủy ngay |
| Lỗi HTTP làm ô tìm kiếm ngừng hoạt động | `catchError` đặt ngoài cùng hoặc chưa xử lý lỗi | Bắt lỗi bên trong từng HTTP inner |
| Nút “Thử lại” cùng từ khóa không làm gì | Lệnh bị lọc bởi `distinctUntilChanged` | Tách luồng lệnh và luồng giá trị |
| Nhiều component cùng đọc mà vẫn có nhiều HTTP | Mỗi component tạo Observable riêng | Chia sẻ một instance với `shareReplay` hoặc service/store chung |
| Test thời gian lúc đúng lúc sai | Dùng `setTimeout` thật và thời gian chờ sát biên | Dùng `TestScheduler` hoặc `fakeAsync`/`tick` |
| Mong `debounceTime` tự hủy subscription HTTP cũ | Toán tử chỉ trì hoãn/loại giá trị nguồn | Dùng `switchMap` và kiểm soát thời điểm outer phát |

## 15. Bài tập vận dụng

Một giao diện tra cứu **thiết bị cho thuê** có ô `keyword` và bộ lọc `cityId`, cập nhật trạng thái mỗi khi người dùng thay đổi. API được gọi bằng `GET /api/equipment?q=...&city=...`. Có trạng thái `idle`, `loading`, `success` và `failure`; `success` có thể chứa danh sách rỗng.

Giả định luồng nhập văn bản có các sự kiện:

| Thời điểm | Giá trị `keyword` |
|---|---|
| 0 ms | `'m'` |
| 90 ms | `'má'` |
| 180 ms | `'máy '` |
| 600 ms | `'máy'` |
| 1050 ms | `'máy ảnh'` |

`cityId` ban đầu là `'HCM'`; người dùng đổi thành `'HN'` ở `t = 1500 ms`. Thời gian debounce cho thay đổi nhập liệu là 300 ms. Quy tắc chuẩn hóa: `trim()` và gộp nhiều khoảng trắng giữa từ thành một khoảng trắng. Bắt buộc hủy/bỏ kết quả tìm kiếm cũ khi query mới được chấp nhận. Nút “Tìm lại” phải cho phép gọi API ngay cả khi bộ lọc không đổi.

**Yêu cầu:**

1. Vẽ dòng thời gian của **chính luồng keyword** sau `map(normalizeKeyword)` và `debounceTime(300)`. Tại những thời điểm nào có giá trị được phát?
2. Thêm `distinctUntilChanged()` sau debounce; xác định sự kiện nào bị loại vì cùng từ khóa đã phát trước đó. Giải thích vì sao `'máy'` tại 600 ms khác về **sự kiện nhập** nhưng không khác về **giá trị chuẩn hóa** so với lần trước.
3. Mở rộng kiểu `SearchCriteria` để gồm `keyword` và `cityId`. Viết comparator so sánh đủ hai trường, bảo đảm đổi thành phố vẫn tạo lượt tải mới dù từ khóa không đổi.
4. Viết pipeline RxJS gọi HTTP bằng `switchMap`, phát state union, bắt lỗi bên trong inner. Khi người dùng xoá chuỗi thành rỗng, bảo đảm luồng có cách chuyển về `idle`.
5. Đề xuất cấu trúc nếu UX yêu cầu **hủy request đang chạy ngay khi người dùng tiếp tục gõ**, đồng thời **đợi 300 ms rồi mới gửi HTTP mới**.
6. Viết marble test cho `debounceTime(3)` với nguồn `-a-b----c------|`, rồi test tích hợp bảo đảm một đợt nhập liên tục chỉ tạo một HTTP request.
7. Thiết kế lệnh “Tìm lại” qua luồng riêng, không bị `distinctUntilChanged` loại mất khi bộ lọc không đổi.

**Gợi ý tự đối chiếu:** Từ `0` đến `180 ms`, debounce chỉ giữ `'máy'` sau chuẩn hóa và phát khoảng `480 ms` nếu không có sự kiện mới. Tại `600 ms` lại có `'máy'`, nên debounce đơn lẻ dự kiến phát `'máy'` khoảng `900 ms`, nhưng `distinctUntilChanged` sẽ loại vì trùng với giá trị đã phát ở `480 ms`. `'máy ảnh'` được phát khoảng `1350 ms`. Khi mở rộng sang `SearchCriteria`, đổi `cityId` tại `1500 ms` phải tạo thay đổi có ý nghĩa sau bước điều phối theo thời gian của luồng kết hợp. Nếu yêu cầu hủy HTTP ngay, cân nhắc `switchMap` bên ngoài `timer(300)` thay vì chỉ đặt `debounceTime` trước `switchMap`. Nút “Tìm lại” là lệnh riêng, cần đi tới phần gọi HTTP ngay cả khi điều kiện tìm kiếm giống lần trước.

## 16. Ghi nhớ

**`debounceTime` chờ một khoảng không có giá trị mới rồi phát giá trị gần nhất.** Mỗi lần `next` mới làm đặt lại khoảng chờ; nguồn complete xả giá trị đang chờ, còn nguồn error không xả giá trị đó. Scheduler quyết định cách hẹn giờ và cung cấp khả năng thay bằng thời gian ảo khi test, nhưng `debounceTime` không tự giải quyết lỗi HTTP hay hủy request cũ.

Trong Angular, nên **chuẩn hóa trước**, dùng `debounceTime` để giảm số lượt xử lý do gõ phím, `distinctUntilChanged` để loại truy vấn tương đương, và `switchMap` để ngắt nguồn bất đồng bộ cũ **khi truy vấn mới đến được nó**. Khi cần hủy ngay lúc nhập, xử lý xóa ngay hoặc giữ lệnh thử lại, phải chủ động điều chỉnh kiến trúc luồng. Cuối cùng, kiểm thử cả **thời điểm phát giá trị**, **số lần gọi HTTP** và **thời điểm subscription bị hủy** để bảo đảm cảm nhận người dùng thống nhất với trạng thái mà ứng dụng hiển thị.
