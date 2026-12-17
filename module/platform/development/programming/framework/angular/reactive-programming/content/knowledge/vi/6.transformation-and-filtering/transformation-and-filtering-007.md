# Giảm cập nhật lặp bằng `distinctUntilChanged` và comparator

Một người dùng nhập từ khóa “xe đạp”, sửa khoảng trắng, chọn lại cùng bộ lọc rồi mở thêm một component cùng đọc kết quả. Không phải mọi sự kiện đầu vào đều tạo ra **thay đổi có ý nghĩa**. Nếu cứ tính toán lại danh sách, phát trạng thái mới hoặc gọi HTTP cho những giá trị tương đương, giao diện Angular dễ làm việc thừa, đặc biệt khi kết hợp RxJS với Signals và NgRx.

Trong chương **Biến đổi và lọc** của module **ANGULAR_REACTIVE_PROGRAMMING**, toán tử `distinctUntilChanged` giúp loại các **giá trị liên tiếp được coi là giống nhau** trước khi chúng đi qua những bước tốn công hơn. Điểm quyết định không chỉ là đặt toán tử vào `pipe`, mà còn là chọn **quy tắc bằng nhau (comparator)** phù hợp với dữ liệu và nghiệp vụ.

Module này tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển pha. Bài tập trung vào cách dùng `distinctUntilChanged` để giảm cập nhật lặp mà không làm mất những sự kiện quan trọng như xóa truy vấn, thử lại sau lỗi hoặc tải lại dữ liệu.

## 1. Sau bài học, bạn làm được gì?

- Phân biệt một sự kiện mới với một **giá trị mới có ý nghĩa** trong luồng Observable.
- Dự đoán kết quả `distinctUntilChanged()` mặc định, kể cả chuỗi `A → B → A`, giá trị `null`, object và array.
- Viết comparator thuần cho object, bộ lọc nhiều trường và danh sách; hiểu vì sao comparator trả `true` là **bỏ qua** giá trị hiện tại.
- Chuẩn hóa dữ liệu trước khi so sánh, đồng thời chọn đúng thứ tự `map`, `debounceTime`, `distinctUntilChanged`, `switchMap`.
- Dùng toán tử trong Angular Reactive Forms, tránh request trùng và vẫn xử lý hủy yêu cầu HTTP trước đó.
- Xác định khi nào cần giữ sự kiện lặp có chủ đích, chẳng hạn nhấn “Tải lại”, và khi nào không nên loại các giá trị có cùng một phần dữ liệu.
- Kiểm thử trình tự phát, comparator, thay đổi tham chiếu và hiệu ứng lên luồng bất đồng bộ.

## 2. “Lặp” nghĩa là gì trong một Observable?

Trong RxJS, `distinctUntilChanged` luôn phát giá trị đầu tiên. Với mỗi giá trị tiếp theo, nó so sánh với **giá trị gần nhất đã thực sự phát ra**. Nếu comparator kết luận hai giá trị bằng nhau thì giá trị mới bị bỏ qua, và giá trị đã phát gần nhất **không đổi**.

```ts
import { distinctUntilChanged, of } from 'rxjs';

const source$ = of('A', 'A', 'B', 'B', 'A', 'A');

source$.pipe(
  distinctUntilChanged(),
).subscribe(value => console.log(value));

// A
// B
// A
```

| Giá trị đi vào | Giá trị đã phát gần nhất | Có phát tiếp? | Lý do |
|---|---|---|---|
| `A` | Chưa có | Có | Phần tử đầu luôn được phát |
| `A` | `A` | Không | Hai giá trị bằng nhau |
| `B` | `A` | Có | Giá trị đã thay đổi |
| `B` | `B` | Không | Bị lặp ngay sau `B` |
| `A` | `B` | Có | Quay về `A` vẫn là một thay đổi |
| `A` | `A` | Không | Bị lặp ngay sau `A` |

Vì thế, `distinctUntilChanged` **không xóa mọi giá trị từng xuất hiện**. Chuỗi `A → B → A` vẫn phát đủ ba lần. Toán tử `distinct()` có cơ chế khác: mặc định nhớ các khóa từng thấy trong phạm vi subscription và bỏ những lần lặp lại sau đó, kể cả khi có giá trị khác xen giữa. Với nguồn dài hạn có nhiều giá trị phân biệt, việc nhớ các khóa có thể tốn bộ nhớ; không dùng `distinct()` thay `distinctUntilChanged()` chỉ vì tên giống nhau.

Một cách đọc khác:

```text
Nguồn:          A ─ A ─ B ─ B ─ A ─ A ─ C
                        distinctUntilChanged()
Giá trị phát:   A ───── B ───── A ───── C
```

Toán tử không thêm độ trễ thời gian, không gộp một khoảng thời gian như `debounceTime`, không tự hủy HTTP và cũng không kết thúc nguồn. Nó chỉ quyết định **có chuyển tiếp giá trị `next` hiện tại hay không**.

## 3. Mặc định so sánh bằng `===`

Nếu không truyền comparator, RxJS sử dụng phép so sánh tương đương với **strict equality `===`** của JavaScript. Với kiểu nguyên thủy như `string`, `number` thông thường và `boolean`, đây thường là điều ta muốn. Với object và array, `===` so sánh **tham chiếu**, không tự đi sâu vào nội dung.

```ts
import { distinctUntilChanged, of } from 'rxjs';

const sameReference = { city: 'HCM' };

of(
  sameReference,
  sameReference,
  { city: 'HCM' },
  { city: 'HCM' },
).pipe(distinctUntilChanged())
 .subscribe(value => console.log(value.city));

// "HCM" ba lần:
// object thứ nhất, object mới thứ ba, object mới thứ tư.
```

Các object khác nhau có cùng `city` vẫn không bằng nhau theo `===`. Angular `FormGroup.valueChanges`, các thao tác `map` tạo object mới, hoặc HTTP trả danh sách mới thường gặp tình huống này.

| Hai giá trị liên tiếp | `===` | Có bị coi là lặp mặc định? |
|---|---:|---|
| `'xe'` và `'xe'` | `true` | Có |
| `0` và `0` | `true` | Có |
| `0` và `-0` | `true` | Có |
| `NaN` và `NaN` | `false` | Không |
| `null` và `null` | `true` | Có |
| Hai lần phát cùng một object | `true` | Có |
| Hai object riêng đều là `{ city: 'HCM' }` | `false` | Không |
| Hai mảng riêng đều là `[1, 2]` | `false` | Không |

Đừng nhầm với `Object.is`: hàm đó coi hai `NaN` là bằng nhau và phân biệt `+0` với `-0`. Nếu nghiệp vụ cần những quy tắc ấy, bạn có thể truyền `Object.is` làm comparator; nhưng việc lựa chọn phải xuất phát từ ý nghĩa dữ liệu chứ không đơn thuần từ tối ưu hiệu năng.

## 4. Comparator: định nghĩa thế nào là “không đổi”

Chữ ký khái niệm của toán tử:

```ts
distinctUntilChanged<T>(
  compare?: (previous: T, current: T) => boolean
)
```

**Quy ước cần nhớ:** comparator trả **`true` nếu muốn coi giá trị mới là tương đương và không phát**; trả `false` khi hai giá trị khác nhau và cần phát tiếp. Đây là hàm **kiểm tra bằng nhau**, khác với hàm dùng cho `Array.sort` (thường trả số âm, 0 hoặc dương).

```ts
import { distinctUntilChanged, of } from 'rxjs';

type Filter = Readonly<{
  cityId: string;
  keyword: string;
  maxPriceVnd: number | null;
}>;

function sameFilter(previous: Filter, current: Filter): boolean {
  return previous.cityId === current.cityId
    && previous.keyword === current.keyword
    && previous.maxPriceVnd === current.maxPriceVnd;
}

const filters$ = of<Filter>(
  { cityId: 'HCM', keyword: 'xe đạp', maxPriceVnd: null },
  { cityId: 'HCM', keyword: 'xe đạp', maxPriceVnd: null },
  { cityId: 'HCM', keyword: 'xe đạp', maxPriceVnd: 100_000 },
);

filters$.pipe(distinctUntilChanged(sameFilter))
  .subscribe(filter => console.log(filter));

// Phát bản đầu và bản có maxPriceVnd = 100_000.
```

Comparator không cần so sánh mọi trường trong object, nhưng nó phải so sánh **đủ các trường ảnh hưởng tới kết quả phía sau**. Nếu request còn phụ thuộc `page`, `sortBy` hoặc `onlyAvailable`, không được bỏ chúng khỏi quy tắc bằng nhau chỉ vì giao diện hiện tại chưa hiển thị chúng.

Một comparator tốt nên:

1. **Thuần:** không sửa `previous`, `current`, không gọi API, không tăng bộ đếm, không thay đổi hành vi theo thời gian.
2. **Ổn định:** cùng một cặp đầu vào cho cùng kết quả; quan hệ tương đương cần nhất quán (thường phản xạ, đối xứng, bắc cầu).
3. **Đúng nghiệp vụ:** bỏ qua khác biệt không ảnh hưởng đến công việc, nhưng vẫn phát khi bất kỳ khác biệt quan trọng nào xuất hiện.
4. **Có chi phí hợp lý:** tránh so sánh sâu toàn bộ dữ liệu lớn ở mọi emission nếu có thể tạo một khóa so sánh nhỏ hơn.

### Lỗi đảo ngược điều kiện

```ts
// Sai: trả true khi khác nhau => bỏ mất các thay đổi có ý nghĩa.
const wrong = (a: Filter, b: Filter) => a.cityId !== b.cityId;

// Đúng nếu chỉ quan tâm việc cityId có thay đổi hay không.
const sameCity = (a: Filter, b: Filter) => a.cityId === b.cityId;
```

`sameCity` chỉ đúng cho luồng mà **thành phố là thông tin duy nhất cần quan sát**. Nếu đặt comparator này trước thao tác tìm kiếm phụ thuộc cả thành phố và từ khóa, thay đổi từ khóa trong cùng thành phố sẽ bị bỏ qua. Cách viết hợp lệ về TypeScript chưa chắc đã hợp lệ về nghiệp vụ.

## 5. Chuẩn hóa trước khi loại giá trị trùng

Người dùng có thể nhập `' xe đạp '` rồi `'xe đạp'`. Hai chuỗi khác nhau theo `===`, nhưng nhiều màn hình tìm kiếm coi chúng tương đương. Ta có thể chuẩn hóa trước:

```ts
import { distinctUntilChanged, map, of } from 'rxjs';

function normalizeKeyword(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ');
}

of(' xe đạp ', 'xe đạp', 'xe  đạp', 'máy ảnh').pipe(
  map(normalizeKeyword),
  distinctUntilChanged(),
).subscribe(console.log);

// "xe đạp"
// "máy ảnh"
```

Đặt `map(normalizeKeyword)` **trước** `distinctUntilChanged` là chủ ý: toán tử so sánh giá trị *đã được chuẩn hóa*. Nếu cần không phân biệt chữ hoa/chữ thường, có thể dùng `toLocaleLowerCase('vi-VN')`, nhưng chỉ khi quy tắc tìm kiếm của máy chủ cũng coi sự khác biệt đó là không quan trọng. Với ID, mã hợp đồng hoặc trường phân biệt chữ hoa/chữ thường, không tự ý chuyển chữ.

Trường hợp nhiều tiêu chí:

```ts
type SearchCriteria = Readonly<{
  keyword: string;
  regionId: string | null;
  minPriceVnd: number | null;
}>;

function normalizeCriteria(value: SearchCriteria): SearchCriteria {
  return {
    keyword: normalizeKeyword(value.keyword),
    regionId: value.regionId,
    minPriceVnd: value.minPriceVnd,
  };
}

function sameCriteria(a: SearchCriteria, b: SearchCriteria): boolean {
  return a.keyword === b.keyword
    && a.regionId === b.regionId
    && a.minPriceVnd === b.minPriceVnd;
}

const normalizedCriteria$ = criteriaInput$.pipe(
  map(normalizeCriteria),
  distinctUntilChanged(sameCriteria),
);
```

Trong đoạn này `criteriaInput$` là nguồn `Observable<SearchCriteria>` do lớp ứng dụng cung cấp. Bước chuẩn hóa tạo object mới; bước so sánh nội dung giúp bỏ qua object mới nhưng tương đương. Nếu `regionId` đổi từ `'HCM'` sang `'HN'`, hoặc `minPriceVnd` đổi từ `null` sang `0`, cần phát giá trị mới. Đừng dùng điều kiện truthy để coi `0` và `null` như nhau.

### Dùng `distinctUntilKeyChanged` hoặc `keySelector`

Khi chỉ quan sát **một thuộc tính**, có thể dùng `distinctUntilKeyChanged`:

```ts
import { distinctUntilKeyChanged } from 'rxjs';

const cityChanges$ = normalizedCriteria$.pipe(
  distinctUntilKeyChanged('regionId'),
);
```

Luồng `cityChanges$` vẫn phát **toàn bộ object `SearchCriteria`**, nhưng chỉ khi `regionId` khác lần đã phát trước. Đây là lựa chọn phù hợp cho một tác vụ chỉ phụ thuộc thành phố; **không phù hợp** nếu người nhận còn cần phản ứng với thay đổi từ khóa hoặc mức giá.

`distinctUntilChanged` cũng hỗ trợ dạng hai tham số với `keySelector`: trích khóa trước rồi so sánh khóa, nhưng giá trị đi qua luồng vẫn là giá trị gốc.

```ts
const keywordChanges$ = normalizedCriteria$.pipe(
  distinctUntilChanged(
    (oldKey, newKey) => oldKey === newKey,
    criteria => criteria.keyword,
  ),
);
```

Ở đây comparator làm việc với hai **chuỗi từ khóa**; output vẫn là `Observable<SearchCriteria>`. So với `map(criteria => criteria.keyword).pipe(distinctUntilChanged())`, sự khác biệt là luồng đầu ra giữ nguyên object để các bước sau có thể dùng phần còn lại. Nếu nhiều thuộc tính ảnh hưởng đến kết quả, comparator trực tiếp như `sameCriteria` thường dễ đọc hơn việc ghép nhiều trường thành một chuỗi khóa dễ xung đột.

## 6. Object, array và cập nhật bất biến

`distinctUntilChanged()` mặc định thường hoạt động đúng khi trạng thái được quản lý bất biến và tham chiếu chỉ thay đổi **khi nội dung cần quan sát thực sự thay đổi**. Tuy nhiên, nguồn tạo object mới cho mọi lần phát có thể gây ra cập nhật dư; ngược lại, sửa trực tiếp cùng một object có thể khiến toán tử **bỏ sót thay đổi**.

```ts
import { Subject, distinctUntilChanged } from 'rxjs';

type Counter = { count: number };
const counter$ = new Subject<Counter>();
const current: Counter = { count: 1 };

counter$.pipe(distinctUntilChanged()).subscribe(console.log);
counter$.next(current); // Phát count = 1.

current.count = 2;
counter$.next(current); // Bị bỏ qua: cùng tham chiếu.
```

Ngay cả comparator so sánh `a.count === b.count` cũng không cứu được trường hợp trên: cả `previous` và `current` đều trỏ tới **cùng object đã bị sửa**, nên cùng nhìn thấy `count = 2` khi so sánh. Sửa bằng cách tạo snapshot mới, không sửa object đã phát:

```ts
type ReadonlyCounter = Readonly<{ count: number }>;
const safeCounter$ = new Subject<ReadonlyCounter>();

const first: ReadonlyCounter = { count: 1 };
safeCounter$.next(first);
safeCounter$.next({ ...first, count: 2 });
```

Với danh sách tin cho thuê, có thể viết comparator cho đúng những trường quyết định render:

```ts
interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
}

function sameVisibleListings(
  a: readonly Listing[],
  b: readonly Listing[],
): boolean {
  return a.length === b.length && a.every((item, index) =>
    item.id === b[index].id
    && item.title === b[index].title
    && item.pricePerDayVnd === b[index].pricePerDayVnd
  );
}

const visibleListings$ = apiListings$.pipe(
  distinctUntilChanged(sameVisibleListings),
);
```

Giả sử `apiListings$` là `Observable<readonly Listing[]>`. Comparator trên coi **thứ tự mảng là có ý nghĩa**; đổi thứ tự tin sẽ phát danh sách mới. Nếu giao diện thực sự không quan tâm thứ tự, cần định nghĩa lại quy tắc theo nghiệp vụ thay vì giả định mọi mảng là tập hợp. Nếu còn hiển thị `isAvailable`, `updatedAt` hay trạng thái đặt thuê, phải đưa các trường đó vào phép so sánh. Lọc nhầm một thay đổi có thể nguy hiểm hơn việc render dư.

Chi phí comparator là `O(n)` cho mỗi cặp danh sách; với lượng dữ liệu lớn, hãy cân nhắc selector có memoization, version/revision đáng tin, khóa thay đổi nhỏ hoặc cập nhật bất biến có kỷ luật. Không mặc định dùng `JSON.stringify(a) === JSON.stringify(b)`: phép tuần tự hóa có chi phí, có các giới hạn đối với `undefined`, `Date`, kiểu đặc biệt, tham chiếu vòng và có thể phụ thuộc thứ tự thuộc tính. Nó cũng thường che khuất chính xác trường nào được coi là quan trọng.

## 7. Thứ tự operator quyết định hiệu quả và ý nghĩa

Hai toán tử hay xuất hiện cạnh nhau:

- `debounceTime(250)`: đợi đầu vào **ngừng phát trong 250 ms** rồi mới chuyển tiếp giá trị mới nhất; phù hợp giảm số sự kiện khi người dùng gõ.
- `distinctUntilChanged()`: so sánh với **giá trị đã phát gần nhất**; không có khái niệm thời gian.

Một pipeline tìm kiếm cơ bản:

```ts
const normalizedQuery$ = input$.pipe(
  map((text: string) => text.trim()),
  debounceTime(250),
  distinctUntilChanged(),
);
```

Đầu vào `input$` là `Observable<string>`. Pipeline trên chỉ phát khi giá trị đã ổn định 250 ms **và** khác giá trị chuẩn hóa đã phát trước đó. Đặt `distinctUntilChanged` trước `debounceTime` vẫn có thể hợp lệ, nhưng lúc đó lặp lại cùng giá trị đầu vào không làm khởi động lại thời gian debounce; đặt sau debounce là lựa chọn thường dùng khi muốn bảo đảm sự yên lặng của toàn bộ dòng sự kiện nhập.

Ví dụ với các lần gõ:

| Thời điểm | Giá trị sau trim | Nếu yên lặng đủ 250 ms |
|---|---|---|
| `t = 0 ms` | `'xe'` | Chưa phát vì còn gõ |
| `t = 100 ms` | `'xe '` → `'xe'` | Đặt lại thời gian chờ |
| `t = 400 ms` | Không có sự kiện mới | Phát `'xe'` |
| `t = 900 ms` | `'xe'` | Chờ debounce, sau đó loại vì trùng |
| `t = 1400 ms` | `'máy'` | Nếu không gõ tiếp, phát `'máy'` |

Không được hiểu `distinctUntilChanged` là chống **mọi** request trùng nhau. Ví dụ người dùng tìm `'xe'`, sau đó `'máy'`, rồi quay lại `'xe'` thì cả ba giá trị đều được phát, vì đây là ba chuyển đổi trạng thái có nghĩa. Muốn cache theo khóa qua nhiều thời điểm cần một cơ chế cache riêng, với chính sách hết hạn/làm mới rõ ràng.

### Quan trọng: xóa truy vấn phải được chuyển tiếp

Nếu loại chuỗi rỗng bằng `filter(query => query !== '')` **trước** `switchMap`, khi người dùng xóa hộp tìm kiếm, `switchMap` không nhận sự kiện mới để hủy request đang chờ. Phản hồi từ truy vấn cũ vẫn có thể đến và cập nhật giao diện không đúng thời điểm.

```ts
// Có rủi ro: truy vấn rỗng bị loại, không báo cho switchMap hủy request cũ.
const problematic$ = query$.pipe(
  filter(query => query.length > 0),
  switchMap(query => searchApi(query)),
);

// Đúng ý nghĩa hơn: giữ sự kiện xóa để switchMap chuyển pha.
const safer$ = query$.pipe(
  switchMap(query => query === ''
    ? of<readonly Listing[]>([])
    : searchApi(query)),
);
```

Ở ví dụ ngắn này, `query$` là `Observable<string>`, `searchApi` trả `Observable<readonly Listing[]>`. Khi cần phân biệt “chưa tìm” với “tìm thành công nhưng không có kết quả”, nên phát **union trạng thái** riêng thay vì dùng `[]` cho cả hai tình huống như minh họa rút gọn.

## 8. Ví dụ Angular hoàn chỉnh: giảm HTTP trùng và hủy request cũ

Giả sử người dùng gõ từ khóa tìm tin cho thuê. Ta cần:

1. Chuẩn hóa khoảng trắng, bỏ qua các truy vấn liên tiếp tương đương.
2. Hủy luồng HTTP cũ **ngay khi một truy vấn mới có ý nghĩa xuất hiện**.
3. Chờ 250 ms trước khi **bắt đầu** HTTP mới, để tránh request khi gõ liên tục.
4. Phát `idle`, `loading`, `success` hoặc `failure` để template hiển thị đúng pha.
5. Cho nhiều view dùng chung state và quản lý vòng đời đăng ký.

Để phân biệt hai thời điểm **hủy request cũ** và **bắt đầu request mới**, ví dụ đặt `switchMap` ngoài cùng quanh `timer(250)`, thay vì chỉ đặt `debounceTime(250)` trước `switchMap`. Nếu đặt debounce ở ngoài, việc báo thay đổi cho `switchMap` và hủy request cũ sẽ xảy ra sau thời gian chờ; request trước đó có thể trả kết quả trong khoảng này.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable,
  catchError,
  concat,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

type SearchState =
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

@Injectable({ providedIn: 'root' })
export class ListingSearchFacade {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly state$: Observable<SearchState> = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(normalizeKeyword),
    distinctUntilChanged(),
    switchMap(query => {
      // Xóa từ khóa: hủy subscription HTTP trước đó và trở về idle.
      if (query === '') {
        return of<SearchState>({ kind: 'idle' });
      }

      // Timer bị hủy ngay nếu người dùng nhập một query mới có ý nghĩa.
      const response$: Observable<SearchState> = timer(250).pipe(
        switchMap(() =>
          this.http.get<readonly Listing[]>('/api/listings', {
            params: { q: query },
          }).pipe(
            map((items): SearchState => ({
              kind: 'success',
              query,
              items,
            })),
            catchError(() => of<SearchState>({
              kind: 'failure',
              query,
              message: 'Không thể tìm tin. Vui lòng thử lại.',
            })),
          ),
        ),
      );

      return concat(
        of<SearchState>({ kind: 'loading', query }),
        response$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

**Diễn biến khi người dùng nhập `'xe'` rồi `'xe đạp'` trong lúc request đầu còn chờ:**

- Với `'xe'`, `distinctUntilChanged` phát truy vấn; `switchMap` phát ngay `loading('xe')` và lên lịch bắt đầu HTTP sau 250 ms.
- Khi `'xe đạp'` xuất hiện, `distinctUntilChanged` nhận ra khác biệt; `switchMap` hủy subscription của toàn bộ nhánh `'xe'` (cả timer hoặc HTTP chưa hoàn tất), rồi phát `loading('xe đạp')`.
- HTTP mới chỉ bắt đầu sau 250 ms không có truy vấn mới có ý nghĩa. Nếu API thất bại, `catchError` nội bộ chuyển lỗi thành giá trị `failure`; lần gõ sau vẫn được xử lý.
- Hai component subscribe vào **cùng `state$`** sẽ dùng chung pipeline upstream nhờ `shareReplay` và nhận state gần nhất. `refCount: true` giúp ngắt upstream khi không còn subscriber; với một nguồn dài hạn từ `valueChanges`, đây là quy tắc quản lý vòng đời hữu ích.

Với HTTP Angular, hủy subscription thường hủy request chưa hoàn tất ở phía client; không bảo đảm máy chủ chưa xử lý request cũ. Nếu kết quả còn đi qua nhiều nguồn không thể hủy hoặc được ghi vào store riêng, có thể bổ sung `requestId` để reducer bỏ phản hồi cũ.

`distinctUntilChanged` tránh **truy vấn trùng liên tiếp**; `switchMap` giải quyết **kết quả bất đồng bộ đến trễ**. Hai toán tử giải quyết hai vấn đề khác nhau, nên thường phối hợp với nhau.

Đoạn `http.get<readonly Listing[]>` khai báo kiểu ở thời điểm biên dịch; nó không tự xác thực JSON thực tế. Với API không đáng tin cậy, lấy `unknown` và parse/validate trước khi tạo state `success`.

### Đưa state vào template hoặc Signal

Một component có thể dùng `AsyncPipe`, nhờ đó subscription được Angular tự hủy khi view bị phá hủy:

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ReactiveFormsModule } from '@angular/forms';

@Component({
  standalone: true,
  selector: 'app-listing-search',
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
  [formControl]="facade.queryControl"
/>

@if (facade.state$ | async; as view) {
  @if (view.kind === 'idle') {
    <p>Nhập từ khóa để bắt đầu.</p>
  } @else if (view.kind === 'loading') {
    <p role="status">Đang tìm: {{ view.query }}</p>
  } @else if (view.kind === 'failure') {
    <p role="alert">{{ view.message }}</p>
  } @else if (view.kind === 'success') {
    @if (view.items.length === 0) {
      <p>Không có tin phù hợp.</p>
    } @else {
      @for (item of view.items; track item.id) {
        <article>{{ item.title }} — {{ item.pricePerDayVnd }} VND/ngày</article>
      }
    }
  }
}
```

Nếu dùng Signal thay `AsyncPipe`, `toSignal(facade.state$, { initialValue: ... })` sẽ tạo subscription trong injection context; có thể đưa `initialValue` kiểu `SearchState` là `{ kind: 'idle' }` để Signal luôn có kiểu rõ ràng. `toSignal` cần được tạo một lần ở nơi có vòng đời phù hợp, thay vì gọi lại trong hàm render. `distinctUntilChanged` vẫn có tác dụng ở **luồng đầu vào**: tránh gọi HTTP và tính toán dư trước khi chuyển thành Signal.

## 9. Không phải sự kiện lặp nào cũng nên bị bỏ

Trong màn hình vừa nêu, nếu cùng một từ khóa vừa trả lỗi, người dùng bấm **“Thử lại”** thì lần thử lại là **một ý định mới**, dù chuỗi query không đổi. Nếu tất cả sự kiện đều đi qua `distinctUntilChanged()` theo chuỗi query, thao tác thử lại có thể bị chặn.

Hãy tách **giá trị điều kiện** (cần loại lặp liên tiếp) khỏi **lệnh thực thi** (cần giữ mỗi lần nhấn):

```ts
import {
  Observable, Subject, merge, distinctUntilChanged, map,
  shareReplay, startWith, withLatestFrom,
} from 'rxjs';

const reloadCommands$ = new Subject<void>();

const canonicalQuery$: Observable<string> = queryControl.valueChanges.pipe(
  startWith(queryControl.value),
  map(normalizeKeyword),
  distinctUntilChanged(),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const searchTriggers$: Observable<string> = merge(
  canonicalQuery$,
  reloadCommands$.pipe(
    withLatestFrom(canonicalQuery$),
    map(([, query]) => query),
  ),
);

function reload(): void {
  reloadCommands$.next();
}
```

Giả sử `queryControl` ở đây là một `FormControl<string>` có `nonNullable: true`. `canonicalQuery$` chia sẻ từ khóa đã chuẩn hóa. `searchTriggers$` phát khi từ khóa **thực sự đổi** *hoặc* khi có lệnh `reload()`; mỗi sự kiện của nhánh reload được giữ, kể cả cùng một query. Đặt `switchMap` **sau** `searchTriggers$` để xử lý việc hủy request cũ. Không đặt `distinctUntilChanged()` trên `searchTriggers$` nếu nghiệp vụ phải cho phép tải lại cùng từ khóa.

`withLatestFrom` cần `canonicalQuery$` đã phát giá trị ít nhất một lần; `startWith` và việc subscribe đồng bộ với luồng `merge` ở trên đáp ứng điều này khi `searchTriggers$` có subscriber. Lệnh reload khi không ai subscribe vào luồng vẫn là sự kiện thoáng qua vì `Subject` thông thường không lưu lịch sử; điều đó có thể phù hợp cho nút bấm trên view. Nếu cần hành vi khác, thiết kế cơ chế lưu/lập lịch riêng.

Các sự kiện cần giữ dù payload giống nhau còn có: gửi lại yêu cầu thanh toán theo nút nhấn (theo quy tắc nghiệp vụ), xác nhận lại, thử kết nối lại hoặc yêu cầu đồng bộ dữ liệu. **Toán tử so sánh giá trị không thay thế quy tắc xử lý lệnh.**

## 10. Vị trí comparator trong mô hình trạng thái Angular

RxJS, Signals và NgRx đều có cách tránh cập nhật dư, nhưng không đặt cùng một loại kiểm tra ở mọi chỗ:

| Vị trí | Mục đích | Điều cần cẩn trọng |
|---|---|---|
| Trước `switchMap` gọi HTTP | Bỏ truy vấn tương đương để tránh request không cần thiết | Không chặn lệnh reload có chủ đích; giữ sự kiện xóa query |
| Sau `map` chọn dữ liệu hiển thị | Tránh phát lại khi **projection** không thay đổi | Comparator phải bao gồm mọi trường UI phụ thuộc |
| Sau `scan` tạo state | Bỏ snapshot không đổi | Không so sánh quá ít trường làm mất pha `loading`/`failure` |
| Angular Signal với tùy chọn `equal` | Quy định khi nào giá trị Signal mới được coi là tương đương | Tác động vào cơ chế cập nhật của Signal, không tự giảm số HTTP đã gửi |
| NgRx selector / memoized selector | Tính lại/đọc projection có kỷ luật | Duy trì bất biến; đừng thêm so sánh sâu khi memoization tham chiếu đã đủ |

Ví dụ Signal lưu bộ lọc:

```ts
import { signal } from '@angular/core';

const selectedFilter = signal<SearchCriteria>(
  { keyword: '', regionId: null, minPriceVnd: null },
  { equal: sameCriteria },
);

selectedFilter.set({
  keyword: '',
  regionId: null,
  minPriceVnd: null,
});
// Giá trị được coi là tương đương; các consumer không cần nhận cập nhật mới.
```

`equal` của Signal giúp tránh thông báo thay đổi trạng thái tương đương **tại chỗ lưu state**. `distinctUntilChanged` làm việc trên các giá trị Observable **theo từng subscription**. Nếu một pipeline gọi HTTP trước khi phát đến Signal, comparator của Signal sẽ không tự ngăn request đó: cần chặn tại luồng điều khiển HTTP.

Với NgRx, reducer cần tạo state mới khi thực sự thay đổi; selector memoization có thể giữ kết quả dẫn xuất khi input không đổi. `store.select(...)` cũng được dùng để đọc luồng giá trị state; không cần rải comparator khắp nơi. Hãy đo và xác định nơi lặp có chi phí thực sự trước khi tối ưu. Lọc quá nhiều có thể làm mất những chuyển pha quan trọng cho logic kiểm thử hoặc UI.

### Không dùng comparator quá hẹp cho union trạng thái

```ts
type LoadState =
  | { readonly kind: 'loading'; readonly query: string }
  | { readonly kind: 'success'; readonly query: string; readonly count: number }
  | { readonly kind: 'failure'; readonly query: string; readonly message: string };

// Sai nếu dùng để quyết định cập nhật toàn bộ UI:
const sameQueryOnly = (a: LoadState, b: LoadState) =>
  a.query === b.query;
```

Với `sameQueryOnly`, chuỗi `loading('xe') → success('xe')` bị coi là trùng và UI có thể kẹt ở `loading`. Nếu cần lọc chỉ theo query, hãy áp dụng comparator đó **trước khi chuyển query thành các pha trạng thái**. Nếu thực sự cần so sánh state đầu ra, phải so sánh đủ `kind` và payload tương ứng với mọi pha.

## 11. Phân biệt `distinctUntilChanged` với một số toán tử khác

| Toán tử | Câu hỏi mà nó trả lời | Ví dụ phù hợp |
|---|---|---|
| `map` | Giá trị mới được tính từ giá trị cũ như thế nào? | Chuẩn hóa từ khóa, tạo projection |
| `filter` | Giá trị hiện tại có thỏa một điều kiện không? | Chỉ giữ bản ghi có giá dương |
| `distinctUntilChanged` | Giá trị này có tương đương **giá trị vừa phát** không? | Không tìm lại cùng bộ lọc liên tiếp |
| `distinct` | Khóa này đã từng xuất hiện trong subscription chưa? | Mỗi ID chỉ xử lý một lần trong phạm vi được kiểm soát |
| `debounceTime` | Đã yên lặng đủ một khoảng thời gian chưa? | Đợi người dùng ngừng gõ |
| `throttleTime` | Có đang trong khoảng giới hạn tần suất không? | Hạn chế số sự kiện kéo chuột |
| `auditTime` | Lấy giá trị gần nhất ở cuối khoảng quan sát nào? | Định kỳ làm thưa chuỗi sự kiện nhanh |
| `switchMap` | Khi có nguồn mới, xử lý subscription của tác vụ bất đồng bộ cũ thế nào? | Chỉ dùng kết quả tìm kiếm mới nhất |

Các toán tử có thể kết hợp nhưng không thay thế chức năng của nhau. Ví dụ `debounceTime` có thể chỉ còn một giá trị từ nhiều lần gõ, nhưng **hai đợt gõ cách xa nhau vẫn có thể cùng cho một chuỗi**; `distinctUntilChanged` giúp loại đợt thứ hai nếu nghiệp vụ coi là trùng.

## 12. Kiểm thử comparator và hiệu quả giảm cập nhật

Không chỉ thử kết quả cuối cùng: test nên làm rõ giá trị **nào được phát**, giá trị **nào bị bỏ**, và việc hủy request cũ hoạt động khi có truy vấn mới. Phần đầu có thể kiểm tra bằng một Observable đồng bộ:

```ts
import { firstValueFrom, from, toArray } from 'rxjs';

describe('distinctUntilChanged', () => {
  it('loại giá trị lặp liên tiếp, nhưng vẫn giữ A -> B -> A', async () => {
    const result = await firstValueFrom(
      from(['A', 'A', 'B', 'B', 'A']).pipe(
        distinctUntilChanged(),
        toArray(),
      ),
    );
    expect(result).toEqual(['A', 'B', 'A']);
  });

  it('so sánh nội dung của bộ lọc, dù object có tham chiếu mới', async () => {
    const values: SearchCriteria[] = [
      { keyword: ' xe đạp ', regionId: 'HCM', minPriceVnd: null },
      { keyword: 'xe  đạp', regionId: 'HCM', minPriceVnd: null },
      { keyword: 'xe đạp', regionId: 'HCM', minPriceVnd: 0 },
      { keyword: 'xe đạp', regionId: 'HN', minPriceVnd: 0 },
    ];

    const result = await firstValueFrom(from(values).pipe(
      map(normalizeCriteria),
      distinctUntilChanged(sameCriteria),
      toArray(),
    ));

    expect(result).toHaveLength(3);
    expect(result[0].keyword).toBe('xe đạp');
    expect(result[1].minPriceVnd).toBe(0);
    expect(result[2].regionId).toBe('HN');
  });
});
```

`TestScheduler` cho phép kiểm tra chính xác chuỗi thời gian mà không dùng timer thật:

```ts
import { TestScheduler } from 'rxjs/testing';
import { distinctUntilChanged, switchMap } from 'rxjs';

describe('distinctUntilChanged với thời gian', () => {
  it('chỉ chuyển tiếp A, B, A khi có các lần lặp liên tiếp', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const input = hot('-a-a-b-b-a-|', { a: 'A', b: 'B' });
      const result = input.pipe(distinctUntilChanged());

      expectObservable(result).toBe('-a---b---a-|', {
        a: 'A',
        b: 'B',
      });
    });
  });

  it('switchMap chỉ phát phản hồi của query mới nhất', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const queries = hot('-a--b-------|', {
        a: 'xe',
        b: 'máy ảnh',
      });

      const result = queries.pipe(
        distinctUntilChanged(),
        switchMap(query => cold('-----x|', { x: query })),
      );

      // A phát tại t=1 nhưng bị B tại t=4 hủy trước t=6.
      // Chỉ B đến tại t=9; outer hoàn tất tại t=12.
      expectObservable(result).toBe('---------b--|', {
        b: 'máy ảnh',
      });
    });
  });
});
```

Trong kiểm thử Angular với `HttpTestingController`, nên theo dõi số request: nhập cùng truy vấn chuẩn hóa hai lần liên tiếp phải tạo một lượt tìm mới duy nhất, thay đổi thành phố hoặc giá phải tạo request mới, và xóa truy vấn phải hủy/bỏ qua kết quả HTTP cũ. Nếu facade hỗ trợ lệnh reload, hãy có test riêng bảo đảm **cùng truy vấn vẫn có thể gửi request mới qua lệnh reload**. Với comparator object, thêm test thay đổi trường UI phụ thuộc nhưng giữ nguyên các trường khác để phát hiện trường hợp so sánh quá hẹp.

Các test ở trên minh họa logic thuần và thời gian của toán tử; kiểm thử tích hợp HTTP và subscription thực tế cần được triển khai trong dự án Angular tương ứng.

## 13. Những lỗi hay gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| Gọi HTTP nhiều lần dù bộ lọc trông giống nhau | Object khác tham chiếu; comparator mặc định là `===` | Chuẩn hóa và so sánh đúng các trường quan trọng |
| Thay từ khóa nhưng không cập nhật | Comparator chỉ so sánh `cityId` | Thêm `keyword` vào phép so sánh hoặc đổi vị trí toán tử |
| Màn hình kẹt `loading` | Lọc `LoadState` chỉ dựa trên `query` | Giữ các pha `kind` khác nhau, so sánh ở đầu vào |
| Xóa ô tìm kiếm nhưng kết quả cũ vẫn hiện | `filter` loại `''` trước `switchMap` | Cho phép `''` đi vào `switchMap` để chuyển sang `idle` |
| Không thể “Thử lại” cùng từ khóa | Lệnh reload bị đưa qua `distinctUntilChanged` của query | Tách dòng lệnh và dòng giá trị điều kiện |
| Object đổi nội dung nhưng không có emission | Sửa trực tiếp object đã phát, tham chiếu không đổi | Cập nhật bất biến; tạo snapshot mới |
| Cùng mảng nội dung nhưng cứ render lại | API hoặc `map` tạo mảng mới mỗi lần | So sánh projection cần thiết nếu đáng chi phí |
| Comparator trả `true` khi dữ liệu khác | Nhầm với hàm so sánh dùng cho `sort` | Trả `true` khi **bằng nhau** để bỏ qua |
| Dùng `JSON.stringify` để so sánh mọi object | Chi phí và ngữ nghĩa khó kiểm soát | Viết comparator rõ trường, hoặc dùng selector/version đáng tin |
| Mong `distinctUntilChanged` tự ngừng HTTP cũ | Toán tử này chỉ lọc emission | Dùng `switchMap` và quản lý subscription |

## 14. Bài tập thực hành

Một màn hình tìm **thiết bị cho thuê** có ba điều kiện:

```ts
type EquipmentQuery = Readonly<{
  keyword: string;
  districtId: string | null;
  minDailyPriceVnd: number | null;
}>;
```

Quy tắc nghiệp vụ: loại khoảng trắng đầu/cuối và gộp nhiều khoảng trắng giữa các từ; `districtId` và `minDailyPriceVnd` đều ảnh hưởng đến HTTP; `null` nghĩa là không đặt điều kiện, còn `0` là mức giá tối thiểu bằng 0 VND. Có nút **“Tìm lại”** phải tạo một request mới ngay cả khi query không đổi. Khi nhập query mới, chỉ kết quả từ request mới nhất được dùng.

**Yêu cầu:**

1. Viết `normalizeEquipmentQuery` và `sameEquipmentQuery`; cho biết vì sao hai object mới có cùng nội dung nên được coi là tương đương.
2. Với các giá trị liên tiếp dưới đây, dự đoán có bao nhiêu emission sau `map(normalizeEquipmentQuery)` và `distinctUntilChanged(sameEquipmentQuery)`:

   ```ts
   const inputs: EquipmentQuery[] = [
     { keyword: ' máy ảnh ', districtId: 'D1', minDailyPriceVnd: null },
     { keyword: 'máy  ảnh', districtId: 'D1', minDailyPriceVnd: null },
     { keyword: 'máy ảnh', districtId: 'D1', minDailyPriceVnd: 0 },
     { keyword: 'máy ảnh', districtId: 'D3', minDailyPriceVnd: 0 },
     { keyword: 'máy ảnh', districtId: 'D1', minDailyPriceVnd: 0 },
   ];
   ```

3. Nối luồng điều kiện với `switchMap` gọi API, cho phép query rỗng đưa UI về `idle`, và giải thích thời điểm hủy request cũ nếu có bước chờ 250 ms.
4. Tạo luồng lệnh `Subject<void>` cho nút “Tìm lại”. Bảo đảm nút được bấm hai lần thì có hai **ý định** tìm kiếm dù query không đổi; chọn operator xử lý request phù hợp để chỉ kết quả cuối cùng được hiển thị.
5. Viết ít nhất ba test: lặp nội dung qua object mới, thay `null` thành `0`, và kết quả A đến sau khi query B đã được gửi.

**Gợi ý tự đối chiếu:** Chuẩn hóa hai chuỗi đầu thành `'máy ảnh'` khiến lần thứ hai bị bỏ. Ba giá trị sau có `minDailyPriceVnd` hoặc `districtId` thay đổi; kể cả quay lại `D1` cũng là thay đổi có nghĩa. Tổng cộng **4 emission**. Comparator so sánh đủ ba trường; phần reload phải đi ngoài bộ lọc điều kiện, còn `switchMap` quyết định hủy subscription cũ.

## 15. Ghi nhớ

`distinctUntilChanged` là **bộ lọc thay đổi liên tiếp**, không phải bộ cache lịch sử hay bộ điều phối request. Giá trị đầu tiên luôn đi qua; từ giá trị thứ hai trở đi, comparator trả `true` nếu hai giá trị được xem là tương đương, khiến giá trị mới bị bỏ. Với object, mặc định `===` dựa trên tham chiếu; vì vậy cần **dữ liệu bất biến**, quy tắc chuẩn hóa và comparator đúng những trường quan trọng.

Trong Angular, đặt so sánh ở **đúng chỗ gây công việc thừa**: trước việc gọi HTTP hoặc trước projection tốn chi phí, đồng thời giữ các pha trạng thái và lệnh reload có ý nghĩa. Kết hợp nó với `debounceTime` khi cần giới hạn tần suất, `switchMap` khi cần hủy yêu cầu cũ, và Signals/NgRx khi cần tổ chức trạng thái và cập nhật giao diện nhất quán. Một comparator tốt giúp giảm cập nhật, nhưng **một comparator sai có thể giấu lỗi nghiệp vụ**, nên hãy kiểm thử cả sự kiện bị bỏ và sự kiện phải được giữ.
