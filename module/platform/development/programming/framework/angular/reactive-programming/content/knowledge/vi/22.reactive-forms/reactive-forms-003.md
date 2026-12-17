# Khởi tạo luồng từ giá trị hiện tại thay vì chỉ chờ thay đổi mới

Một trang tìm khóa học trong Angular có ô nhập **Từ khóa** mặc định là `"angular"` và hộp chọn **Cấp độ** mặc định là `"all"`. Khi trang vừa hiển thị, người dùng mong nhìn thấy kết quả tương ứng với **hai giá trị đã có sẵn**. Tuy nhiên, nếu code chỉ lắng nghe `FormControl.valueChanges`, luồng sẽ **chưa phát giá trị nào** cho tới khi một trường thay đổi. Kết quả là request đầu tiên không được gửi, `combineLatest` không tính bộ lọc, hoặc nút tìm kiếm không phản ứng ngay lần bấm đầu.

Chủ đề của bài là **khởi tạo luồng từ giá trị hiện tại thay vì chỉ chờ thay đổi mới**: dùng `startWith`, hiểu đúng thời điểm chụp giá trị qua `defer`, xử lý `FormGroup` và phối hợp luồng Reactive Forms với RxJS, Signals, HTTP và NgRx.

Bài thuộc chương **Biểu mẫu phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Sau bài học, bạn có thể:

1. Phân biệt **giá trị hiện tại** (`control.value`) và **sự kiện thay đổi** (`control.valueChanges`).
2. Sử dụng `startWith` để một luồng có ngay snapshot đầu tiên khi được subscribe.
3. Dùng `defer` để tránh snapshot cũ nếu Observable được khai báo trước nhưng subscribe sau.
4. Khởi tạo `combineLatest` khi các control có giá trị mặc định.
5. Phân biệt `FormGroup.value` và `getRawValue()` khi có control bị vô hiệu hóa.
6. Áp dụng `distinctUntilChanged`, `pairwise` và `withLatestFrom` đúng hợp đồng.
7. Đưa luồng form sang Signal bằng `toSignal` mà không tạo subscription dư.
8. Chạy truy vấn HTTP đầu tiên từ giá trị form có sẵn, đồng thời hủy request cũ khi người dùng đổi bộ lọc.
9. Kiểm thử lần phát đầu, `emitEvent: false`, reset, teardown và race condition.

## 1. Lỗi thường gặp: form có giá trị nhưng luồng chưa phát

Ví dụ dùng Reactive Forms typed:

```ts
import { FormControl } from '@angular/forms';

const queryControl = new FormControl('angular', {
  nonNullable: true,
});

console.log(queryControl.value); // 'angular'

const received: string[] = [];

queryControl.valueChanges.subscribe(value => {
  received.push(value);
});

console.log(received); // []: chưa có sự kiện nào.

queryControl.setValue('rxjs');

console.log(received); // ['rxjs']
```

`queryControl.value` là **snapshot đồng bộ**. `queryControl.valueChanges` là **Observable phát khi giá trị thay đổi** theo cơ chế của form.

`valueChanges` không mặc nhiên phát giá trị hiện tại ngay khi subscriber xuất hiện. Cơ chế này giống một **luồng sự kiện nóng (*hot*)**: subscriber mới không được phát lại các giá trị đã tồn tại trước khi đăng ký.

Một dòng thời gian đơn giản:

```text
t = 0    FormControl được tạo với 'angular'
t = 10   code subscribe vào valueChanges
t = 50   chưa có thao tác ⇒ chưa có next
t = 90   người dùng nhập 'rxjs' ⇒ next('rxjs')
```

Hậu quả trong ứng dụng:

- `http.get(...)` nằm sau `switchMap` chưa chạy lần đầu.
- `combineLatest` đợi tất cả control phát `next` nên có thể không hiển thị bộ lọc nào.
- `withLatestFrom(form.valueChanges)` có thể bỏ qua click đầu nếu form chưa từng thay đổi.
- `toSignal(form.valueChanges)` không có giá trị ban đầu, trả `undefined` nếu không cấu hình `initialValue` hoặc không có emission khác.
- Một thao tác mở trang với giá trị form đã được khởi tạo từ URL/route sẽ **không tự kích hoạt** tìm kiếm chỉ bởi việc subscribe vào `valueChanges`.

Đây không phải lỗi Angular. Người lập trình đã dùng **luồng thay đổi** để giải bài toán cần **giá trị hiện tại cộng các thay đổi tương lai**.

## 2. Hai câu hỏi khác nhau: trạng thái hiện tại và lịch sử thay đổi

Một form có thể được xem dưới hai góc nhìn:

| Câu hỏi | API thích hợp | Thời điểm có dữ liệu |
| --- | --- | --- |
| Từ khóa đang là gì ngay bây giờ? | `control.value` | Đọc đồng bộ |
| Từ khóa thay đổi tiếp theo là gì? | `control.valueChanges` | Khi có emission mới |
| Từ khóa hiện tại **và** mọi thay đổi sau đó? | `valueChanges.pipe(startWith(control.value))` | Phát snapshot đầu khi subscribe, rồi tiếp tục |
| Lấy snapshot tại **thời điểm mỗi subscriber đăng ký**? | `defer(() => valueChanges.pipe(startWith(control.value)))` | Phát snapshot mới cho mỗi subscription |
| Chỉ cần đưa giá trị mới nhất vào template? | `AsyncPipe` hoặc `toSignal` với nguồn đã seed | Theo vòng đời view/component |

Sơ đồ nguồn dữ liệu:

```mermaid
flowchart LR
  C["FormControl có value = 'angular'"] --> V["control.value: đọc đồng bộ"]
  C --> E["control.valueChanges: chỉ thay đổi mới"]
  V --> S["startWith(value hiện tại)"]
  E --> S
  S --> O["Observable giá trị hiện tại và tương lai"]
  O --> RX["RxJS operators / HTTP"]
  O --> SI["toSignal / AsyncPipe"]
```

**`startWith` không biến FormControl thành BehaviorSubject.** Nó chỉ **chèn một hoặc nhiều giá trị đã chỉ định ở đầu của mỗi subscription**. Angular vẫn sở hữu giá trị form; bản thân `startWith` không cập nhật control.

## 3. Mẫu cơ bản với `startWith`

Mẫu đơn giản nhất:

```ts
import { FormControl } from '@angular/forms';
import { startWith } from 'rxjs';

const query = new FormControl('angular', { nonNullable: true });

const query$ = query.valueChanges.pipe(
  startWith(query.value),
);

const observed: string[] = [];
const subscription = query$.subscribe(value => {
  observed.push(value);
});

console.log(observed); // ['angular']

query.setValue('rxjs');
console.log(observed); // ['angular', 'rxjs']

subscription.unsubscribe();
```

Khi `subscribe` được gọi:

1. `startWith` phát **giá trị seed** `'angular'` cho subscriber.
2. Subscriber tiếp tục nhận mọi `next` từ `valueChanges`.
3. `query.setValue('rxjs')` phát `'rxjs'` theo quy tắc mặc định của Reactive Forms.

Các giá trị được chèn bằng `startWith` được phát **đồng bộ** theo cấu hình thường dùng, trừ khi pipeline còn các operator/lịch xử lý làm trì hoãn đầu ra.

### Khi dùng `FormControl<number>`

```ts
const page = new FormControl(1, { nonNullable: true });

const page$ = page.valueChanges.pipe(
  startWith(page.value),
);
// Observable<number>: đầu tiên là 1.
```

`nonNullable: true` giúp kiểu của FormControl không chứa `null` và ảnh hưởng hành vi `reset()` về giá trị mặc định. Nếu khai báo `new FormControl('angular')` không có tùy chọn này, kiểu suy ra thường là `string | null`, vì `reset()` có thể đưa control về `null`.

### Điều `startWith` **không** làm

Nó không:

- Kích hoạt `control.setValue()` hoặc phát sự kiện vào control.
- Tự đồng bộ trạng thái với backend.
- Bảo đảm giá trị seed đúng thời điểm nếu bạn đã **chụp snapshot quá sớm**.
- Tự ngăn giá trị trùng lặp.
- Tự hủy request HTTP trước nếu bạn đặt `debounceTime` sai chỗ.
- Bảo đảm mỗi subscription vào HTTP lạnh sẽ dùng chung request.

Hãy coi đây là một operator **khởi tạo đầu ra của Observable**.

## 4. Vấn đề tinh vi: `startWith(control.value)` chụp giá trị khi tạo pipeline

Dòng code dưới thường đúng khi tạo và subscribe ngay trong constructor/component:

```ts
const query$ = queryControl.valueChanges.pipe(
  startWith(queryControl.value),
);
```

Tuy nhiên, **biểu thức `queryControl.value` được tính khi tạo Observable**, không tự được đọc lại ở mỗi lần `subscribe`.

Giả sử:

```ts
import { FormControl } from '@angular/forms';
import { startWith, take } from 'rxjs';

const query = new FormControl('angular', { nonNullable: true });

// Chụp snapshot 'angular' tại thời điểm khai báo.
const query$ = query.valueChanges.pipe(
  startWith(query.value),
);

// Đổi form nhưng cố ý không phát valueChanges.
query.setValue('rxjs', { emitEvent: false });

query$.pipe(take(1)).subscribe(value => {
  console.log(value); // 'angular': SEED CŨ!
});

console.log(query.value); // 'rxjs': giá trị hiện tại thực.
```

Ở đây pipeline đã giữ `'angular'` như một tham số cố định của `startWith`. Việc `emitEvent: false` chặn emission của thay đổi `rxjs`, nên subscriber chỉ thấy snapshot cũ.

Đây là bẫy thường gặp khi:

- Định nghĩa `filters$` trong facade sống lâu, nhưng view đăng ký muộn.
- Cập nhật form từ route/API trước khi subscription được khởi tạo.
- Có nhiều người đăng ký ở những thời điểm khác nhau.
- Một subscriber rời đi rồi subscriber khác quay lại.
- Chương trình dùng `setValue`/`patchValue` với `emitEvent: false` trong khởi tạo form.

**Điều cần phân biệt:** nếu một subscription đã hoạt động từ trước và có `setValue(..., { emitEvent:false })`, không có emission mới. Thay `startWith` bằng `defer` **không** tự làm subscriber đang hoạt động được thông báo về một thay đổi đã cố tình tắt emission. `defer` chỉ bảo đảm **snapshot đúng lúc subscription bắt đầu**.

## 5. Giải pháp khi cần snapshot mới cho từng subscriber: `defer`

RxJS `defer` tạo Observable theo factory **mỗi khi có subscriber mới**. Bởi vậy, đặt phép đọc `control.value` bên trong factory sẽ lấy giá trị hiện tại **tại thời điểm subscribe**.

```ts
import { FormControl } from '@angular/forms';
import { defer, startWith } from 'rxjs';

const query = new FormControl('angular', { nonNullable: true });

const query$ = defer(() =>
  query.valueChanges.pipe(
    startWith(query.value),
  ),
);

// Form đổi sau khi pipeline được khai báo:
query.setValue('rxjs', { emitEvent: false });

const subscription = query$.subscribe(value => {
  console.log(value); // 'rxjs', không phải 'angular'.
});

subscription.unsubscribe();
```

So sánh:

```text
Tạo Observable ở t0, query = 'angular'
     │
     ├── Không defer: startWith('angular') được giữ cố định
     │
     └── Có defer: factory chưa chạy, chưa đọc value
                 │
                 ▼
Subscribe ở t1, query = 'rxjs'
     │
     ├── Không defer → next('angular')
     └── Có defer   → next('rxjs')
```

### Helper tái sử dụng

```ts
import { FormControl } from '@angular/forms';
import { defer, startWith } from 'rxjs';

function currentAndChanges<T>(
  control: FormControl<T>,
) {
  return defer(() =>
    control.valueChanges.pipe(startWith(control.value)),
  );
}

const category = new FormControl('all', { nonNullable: true });
const category$ = currentAndChanges(category);
```

Helper này có ý nghĩa: **tại mỗi lần đăng ký, phát snapshot hiện tại trước, sau đó tiếp tục nghe thay đổi**. Dùng với một `FormControl<T>` như ví dụ; với `FormGroup` cần cân nhắc `.value` và `.getRawValue()` ở phần sau.

### `defer` có tạo subscription nhiều lần không?

Mỗi subscription mới sẽ tạo một subscription tới `control.valueChanges`. Điều đó bình thường với Observable. Nếu downstream là HTTP, việc dùng lại một pipeline lạnh với nhiều subscriber có thể tạo **nhiều request**. `defer` sửa **thời điểm lấy snapshot**, không tự chia sẻ subscription. Quyền sở hữu và chia sẻ vẫn phải thiết kế riêng.

### Lưu ý về thứ tự sự kiện

Trong JavaScript đồng bộ thông thường, `startWith` sẽ phát snapshot trước khi đăng ký nguồn `valueChanges`. Trong các trường hợp có thao tác gây mutation form **ngay trong callback của seed**, cần thiết kế cẩn thận vì thao tác phát tại thời điểm subscription chưa hoàn tất có thể làm phát sinh hành vi khó đoán. Tránh chỉnh form trong callback `startWith`; khởi tạo form **trước**, rồi tạo luồng thuần để quan sát.

## 6. `FormGroup`: `.value` và `.getRawValue()` không cùng nghĩa

Khi có nhiều control, Angular `FormGroup` có hai cách lấy snapshot thường gặp:

```ts
import { FormControl, FormGroup } from '@angular/forms';

type Level = 'all' | 'beginner' | 'advanced';

const form = new FormGroup({
  query: new FormControl('angular', { nonNullable: true }),
  level: new FormControl<Level>('all', { nonNullable: true }),
  includeArchived: new FormControl(false, { nonNullable: true }),
});

console.log(form.value);
// { query: 'angular', level: 'all', includeArchived: false }

console.log(form.getRawValue());
// { query: 'angular', level: 'all', includeArchived: false }
```

Trong form đang enable đầy đủ, hai kết quả nhìn giống nhau. Nhưng nếu control `includeArchived` bị disable:

```ts
form.controls.includeArchived.disable();

console.log(form.value);
// Với FormGroup đang enabled: không gồm includeArchived.

console.log(form.getRawValue());
// { query: 'angular', level: 'all', includeArchived: false }
```

`FormGroup.value` của một group đang enabled thường **chỉ gồm các control được enabled**; TypeScript typed forms biểu diễn điều này bằng các thuộc tính **có thể vắng mặt**. `getRawValue()` bao gồm cả control disabled.

**Chọn snapshot theo hợp đồng nghiệp vụ:**

| Nhu cầu | Lựa chọn |
| --- | --- |
| Payload submit chỉ lấy các trường enabled | `form.value`, xử lý tính optional theo typed forms |
| Cần toàn bộ trạng thái bộ lọc, kể cả control bị disable | `form.getRawValue()` |
| Chỉ cần `query` | `form.controls.query.value` |
| Cần kết quả đã chuẩn hóa | `map` snapshot thành kiểu domain riêng |
| Cần cả giá trị và tính hợp lệ | Kết hợp luồng form/sự kiện với việc đọc `form.status` hoặc sử dụng một snapshot view model |

Không tự động gửi mọi giá trị từ `getRawValue()` tới API nếu trường disabled không được phép tham gia request. `getRawValue()` là thao tác **đọc đầy đủ**, không phải chính sách xác thực hay bảo mật.

### Mẫu seed cho `FormGroup`

```ts
import { defer, map, startWith } from 'rxjs';

const formState$ = defer(() =>
  form.valueChanges.pipe(
    startWith(form.getRawValue()),
    // Đọc snapshot hiện tại sau mỗi emission, thay vì tin rằng kiểu
    // payload của valueChanges luôn đủ mọi trường disabled.
    map(() => form.getRawValue()),
  ),
);
```

Trong ví dụ này `map` không sử dụng giá trị emission trực tiếp; nó chủ động lấy **snapshot đầy đủ hiện tại**. Đây là lựa chọn **cố ý**: cả seed và các lần thay đổi đều xuất ra một cùng kiểu shape.

Nếu màn hình chỉ cần trường được enable, có thể thay bằng `form.value`, nhưng phải xử lý các thuộc tính tùy chọn trong typed forms.

### Cảnh báo khi đọc parent form từ child callback

Khi một child control cập nhật, `child.valueChanges` có thể phát **trước khi giá trị tổng hợp của parent FormGroup được cập nhật**. Vì thế không nên coi `form.value` đọc ngay trong callback `child.valueChanges` là snapshot tổng hợp đã ổn định.

```ts
// Dễ thấy dữ liệu parent chưa đồng bộ tại đúng thời điểm child phát:
form.controls.query.valueChanges.subscribe(() => {
  console.log(form.value);
});
```

Nếu cần snapshot của cả group, hãy quan sát `form.valueChanges` ở cấp parent; với Angular mới, `form.events` cũng có thể hỗ trợ quan sát sự kiện ở cấp cần thiết. Dùng các API theo phiên bản Angular dự án đang chạy.

## 7. `combineLatest`: vì sao phải seed từng nguồn trước khi gộp?

Màn hình tìm kiếm có ba giá trị: từ khóa, cấp độ và cờ bao gồm khóa học lưu trữ. `combineLatest` chỉ phát **khi mỗi nguồn đã phát ít nhất một giá trị**.

Không seed:

```ts
import { combineLatest } from 'rxjs';

const filters$ = combineLatest([
  form.controls.query.valueChanges,
  form.controls.level.valueChanges,
  form.controls.includeArchived.valueChanges,
]);
```

Ngay cả khi form đã có giá trị mặc định, `filters$` có thể chờ **cả ba control phải thay đổi ít nhất một lần**. Người dùng chỉ sửa từ khóa chưa đủ để có một emission nếu level và includeArchived chưa từng phát.

### Seed từng control bằng `startWith`

```ts
import { combineLatest, defer, map, startWith } from 'rxjs';

const query$ = defer(() =>
  form.controls.query.valueChanges.pipe(
    startWith(form.controls.query.value),
  ),
);

const level$ = defer(() =>
  form.controls.level.valueChanges.pipe(
    startWith(form.controls.level.value),
  ),
);

const includeArchived$ = defer(() =>
  form.controls.includeArchived.valueChanges.pipe(
    startWith(form.controls.includeArchived.value),
  ),
);

const filters$ = combineLatest([
  query$, level$, includeArchived$,
]).pipe(
  map(([query, level, includeArchived]) => ({
    query: query.trim(),
    level,
    includeArchived,
  })),
);
```

Mỗi nguồn có seed đồng bộ khi được subscribe. Khi `combineLatest` đăng ký đủ ba nguồn, `filters$` phát:

```ts
{
  query: 'angular',
  level: 'all',
  includeArchived: false,
}
```

Sau đó, sửa **bất kỳ** control nào đều có thể phát một bộ lọc mới mà không cần chờ các control còn lại phát lần đầu.

### Sơ đồ phát

```text
query$           --angular---------rxjs--------->
level$           --all----------------advanced--->
includeArchived$ --false-------------------------->
filters$         --(angular,all,false)
                              --(rxjs,all,false)
                                             --(rxjs,advanced,false)
```

Các vị trí `--` chỉ minh họa thứ tự, không phải thời gian thực.

### Seed ở sau `combineLatest` không giải quyết cùng bài toán

```ts
// Không đủ cho yêu cầu cập nhật từng control ngay từ đầu:
const filters$ = combineLatest([
  queryControl.valueChanges,
  levelControl.valueChanges,
]).pipe(
  startWith(['angular', 'all']),
);
```

Cách này **phát một giá trị đầu**, nhưng bên trong `combineLatest` vẫn chưa có latest value của từng nguồn. Sau khi query đổi, `combineLatest` vẫn **đợi level đổi** để bắt đầu phát các tổ hợp thực sự. Muốn `combineLatest` cập nhật sau **bất kỳ** control thay đổi đầu tiên, hãy **seed từng nguồn**.

## 8. Nếu dùng một `FormGroup`: có thể không cần `combineLatest`

Khi tất cả bộ lọc thuộc cùng một `FormGroup`, việc quan sát **form-level `valueChanges`** thường đơn giản hơn gộp từng control.

```ts
interface SearchFilters {
  readonly query: string;
  readonly level: Level;
  readonly includeArchived: boolean;
}

const filters$ = defer(() =>
  form.valueChanges.pipe(
    startWith(form.getRawValue()),
    map((): SearchFilters => {
      const raw = form.getRawValue();
      return {
        query: raw.query.trim(),
        level: raw.level,
        includeArchived: raw.includeArchived,
      };
    }),
  ),
);
```

Ưu điểm:

- Có ngay một object đầy đủ lúc subscribe.
- Mỗi thay đổi được phát ở cấp `FormGroup`.
- Không cần seed riêng ba control.
- Dễ tạo một kiểu domain `SearchFilters` bất biến, rõ các trường tham gia truy vấn.

Nhược điểm/giới hạn:

- Group event phản ánh các thay đổi của group theo quy tắc Reactive Forms; không tự bắt các cập nhật đặt `emitEvent: false`.
- Một hành động nhiều bước `setValue`/`patchValue` liên tiếp có thể phát nhiều snapshot trung gian, trừ khi bạn batch/điều phối sự kiện có chủ đích.
- `getRawValue()` có thể đưa vào output cả các trường disabled; phải chọn đúng hợp đồng.
- Nếu nhóm nguồn nằm ở nhiều component/service không cùng parent FormGroup, `combineLatest` thường phù hợp hơn.

**Chọn mức trừu tượng nhỏ nhất đủ đúng:** một form → quan sát group; nhiều nguồn độc lập → `combineLatest` có seed phù hợp.

## 9. `distinctUntilChanged`: sau khi seed nên tránh request trùng

`startWith` tạo một emission ban đầu. Trong một số màn hình, FormControl có thể được `setValue` lại bằng **cùng giá trị** hoặc được reset về giá trị cũ. Khi đó pipeline HTTP có thể tạo request không cần thiết.

```ts
import { distinctUntilChanged, map } from 'rxjs';

const normalizedQuery$ = currentAndChanges(queryControl).pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
);
```

Với string nguyên thủy, `distinctUntilChanged()` so sánh giá trị liên tiếp theo equality mặc định; `' angular '` và `'angular'` đều được normalize thành `'angular'` rồi bị coi là trùng.

### Không dùng equality tham chiếu cho object filter nếu cần so nội dung

Mỗi lần `FormGroup.valueChanges` phát có thể cung cấp một object mới. Nếu dùng `distinctUntilChanged()` mặc định trên object, hai object có cùng nội dung vẫn được coi là **khác tham chiếu**.

```ts
interface Filters {
  readonly query: string;
  readonly level: Level;
  readonly includeArchived: boolean;
}

function sameFilters(a: Filters, b: Filters): boolean {
  return a.query === b.query
    && a.level === b.level
    && a.includeArchived === b.includeArchived;
}

const distinctFilters$ = filters$.pipe(
  distinctUntilChanged(sameFilters),
);
```

Comparator này hợp lý nếu cả ba trường **đều quyết định kết quả API**. Nếu sau này thêm `page`, `sortOrder` hay `language`, phải cập nhật kiểu `Filters` và comparator. Một comparator chỉ so `query` có thể làm **bỏ qua việc đổi bộ lọc**.

### Cẩn thận với retry cùng query

Khi người dùng bấm “Thử lại” cho cùng từ khóa, thao tác đó là **event mới** dù filter object giống hệt. Không đặt `distinctUntilChanged` lên luồng **đã gộp click retry với thay đổi filter** nếu nghiệp vụ yêu cầu mỗi retry tạo request.

Để hỗ trợ retry, có thể merge **hai loại trigger**: filter thay đổi đã distinct và event retry riêng; phần thử lại này nên được xử lý ở lớp điều phối, không dựa vào việc giả tạo thay đổi form.

## 10. `pairwise`: cần seed nếu muốn biết giá trị cũ ngay lần thay đổi đầu

`pairwise()` chỉ phát sau khi nhận **hai giá trị đầu vào**. Vì vậy, với `control.valueChanges` chưa có emission ban đầu:

```ts
import { pairwise } from 'rxjs';

const changes$ = queryControl.valueChanges.pipe(
  pairwise(),
);

// Sau 1 lần người dùng đổi, chưa có cặp để phát.
// Cần 2 lần đổi thực sự mới có [previousChange, currentChange].
```

Muốn cặp đầu tiên là **giá trị trước khi sửa → giá trị sau khi sửa**:

```ts
const transitions$ = currentAndChanges(queryControl).pipe(
  pairwise(),
);

const pairs: Array<[string, string]> = [];

transitions$.subscribe(([before, after]) => {
  pairs.push([before, after]);
});

queryControl.setValue('rxjs');
// pairs === [['angular', 'rxjs']]
```

Nếu bạn còn muốn loại những lần đặt lại giá trị trùng nhau, có thể dùng:

```ts
const meaningfulTransitions$ = currentAndChanges(queryControl).pipe(
  distinctUntilChanged(),
  pairwise(),
);
```

`distinctUntilChanged` trước `pairwise` khiến cặp phản ánh **hai giá trị có thay đổi thật** theo comparator, không phải hai event liên tiếp. Điều này đúng khi phân tích chuyển trạng thái giá trị, nhưng không đúng nếu nghiệp vụ cần ghi nhận **mọi lệnh setValue**, kể cả giá trị trùng.

## 11. `withLatestFrom`: submit đầu tiên không nên bị bỏ qua

Có những form không gửi HTTP trên mỗi thay đổi; người dùng bấm nút **Tìm**. Ta có một luồng click `submitClicks$` và muốn lấy filter mới nhất.

```ts
import { Subject, withLatestFrom } from 'rxjs';

const submitClicks = new Subject<void>();

const submittedFilters$ = submitClicks.pipe(
  withLatestFrom(distinctFilters$),
);
```

`withLatestFrom` chỉ phát khi **source chính** (`submitClicks`) phát và các nguồn phụ đã có **ít nhất một emission**.

Nếu dùng `form.valueChanges` không seed, lần click đầu có thể **không phát gì** vì form chưa từng thay đổi. Dùng `filters$` seeded bằng `startWith` như phần 8 giải quyết điều kiện có latest value.

```ts
submittedFilters$.subscribe(([, filters]) => {
  console.log('Tìm theo:', filters);
});

submitClicks.next();
// Luồng đã seed nên click đầu nhận được filter mặc định.
```

### Phân biệt `withLatestFrom` và `combineLatest`

- `combineLatest([filters$, extra$])`: phát khi **bất kỳ nguồn nào** cập nhật sau khi tất cả đã có giá trị.
- `submitClicks.pipe(withLatestFrom(filters$))`: chỉ phát khi **submitClicks** phát; thay đổi form không tự gửi lệnh.

Nếu chỉ cần snapshot tại thời điểm click, cách đơn giản hơn là đọc `form.getRawValue()` trong handler:

```ts
onSubmit(): void {
  const filters = this.form.getRawValue();
  this.search(filters);
}
```

Đừng ép dùng RxJS cho một handler đơn giản khi không có nhu cầu compose. `withLatestFrom` có ích khi submit là một **event stream** được kết hợp với các nguồn khác, cần quản lý concurrency hoặc cancellation.

## 12. Đưa form stream sang Angular Signal: `toSignal` và `requireSync`

Module **ANGULAR_REACTIVE_PROGRAMMING** kết hợp RxJS với Signals. Nếu component cần đọc giá trị form đồng bộ bằng cú pháp `filters()`, có thể dùng `toSignal`.

```ts
import { Component, computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { defer, startWith } from 'rxjs';

@Component({
  selector: 'app-search-preview',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" />
    <p>Đang tìm theo: {{ currentQuery() }}</p>
    <p>Số ký tự: {{ queryLength() }}</p>
  `,
})
export class SearchPreviewComponent {
  readonly queryControl = new FormControl('angular', {
    nonNullable: true,
  });

  private readonly query$ = defer(() =>
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
    ),
  );

  readonly currentQuery = toSignal(this.query$, {
    initialValue: this.queryControl.value,
  });

  readonly queryLength = computed(() => this.currentQuery().length);
}
```

`toSignal` **subscribe ngay khi được tạo** (trong field initializer của component), giữ lại giá trị mới nhất và tự hủy subscription theo vòng đời injection context mặc định. Đọc `currentQuery()` hay `queryLength()` nhiều lần **không tạo thêm subscription**.

### Có cần `requireSync: true`?

Với luồng luôn phát `startWith(...)` **đồng bộ tại thời điểm subscribe**, có thể dùng:

```ts
readonly currentQuery = toSignal(this.query$, {
  requireSync: true,
});
```

Điều này hợp lý khi bạn bảo đảm hợp đồng nguồn luôn phát một giá trị ngay trong subscribe. Nếu sau đó chèn `debounceTime(250)` **sau** `startWith` trên cùng luồng, emission đầu cũng có thể bị trì hoãn; `requireSync: true` không còn phù hợp và có thể ném lỗi khi tạo Signal.

Dùng `initialValue` thường dễ hiểu hơn khi một pipeline có HTTP hoặc scheduler có thể khiến kết quả đầu đến bất đồng bộ. **Không dùng `requireSync` cho `HttpClient.get` trực tiếp**, vì HTTP thường không phát `next` đồng bộ.

### Khác với `AsyncPipe`

Nếu chỉ render một Observable trong template:

```html
@if (query$ | async; as query) {
  <p>{{ query }}</p>
}
```

`AsyncPipe` cũng tự quản lý subscribe/unsubscribe theo view. Dùng `toSignal` khi cần `computed`, kết hợp với Signal khác hoặc đọc snapshot trong class. Không cần tạo cả `AsyncPipe` và `toSignal` cho cùng một pipeline chỉ vì có thể.

## 13. Component hoàn chỉnh: chạy tìm kiếm từ giá trị form ban đầu

Ví dụ này tích hợp:

- Hai `FormControl` có **giá trị mặc định thật**.
- `defer` + `startWith` để mọi subscription có snapshot mới.
- `combineLatest` để tạo bộ lọc ngay lần đầu.
- `distinctUntilChanged` với comparator theo ý nghĩa bộ lọc.
- `switchMap` ngoài cùng để hủy request cũ **ngay khi filter đổi**.
- `timer(250)` để giảm request khi người dùng gõ nhanh mà không trì hoãn việc hủy HTTP cũ.
- `toSignal` tạo một bridge duy nhất, xử lý lifecycle tự động.
- `catchError` trong HTTP để lỗi không kết thúc luồng form.

Endpoint `/api/courses?q=angular&level=all` là ví dụ. Ứng dụng cần cấu hình `provideHttpClient()`.

### 13.1. Code standalone component

```ts
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, combineLatest, concat, defer,
  distinctUntilChanged, map, of, startWith,
  switchMap, timer,
} from 'rxjs';

type Level = 'all' | 'beginner' | 'advanced';

interface Course {
  readonly id: string;
  readonly title: string;
}

interface Filters {
  readonly query: string;
  readonly level: Level;
}

type SearchVm =
  | { readonly kind: 'idle'; readonly filters: Filters }
  | { readonly kind: 'waiting'; readonly filters: Filters }
  | { readonly kind: 'loading'; readonly filters: Filters }
  | {
      readonly kind: 'success';
      readonly filters: Filters;
      readonly courses: readonly Course[];
    }
  | {
      readonly kind: 'error';
      readonly filters: Filters;
      readonly message: string;
    };

const DEFAULT_FILTERS: Filters = {
  query: 'angular',
  level: 'all',
};

function sameFilters(a: Filters, b: Filters): boolean {
  return a.query === b.query && a.level === b.level;
}

@Component({
  selector: 'app-initial-form-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="query">Từ khóa</label>
    <input id="query" [formControl]="queryControl" />

    <label for="level">Cấp độ</label>
    <select id="level" [formControl]="levelControl">
      <option value="all">Tất cả</option>
      <option value="beginner">Cơ bản</option>
      <option value="advanced">Nâng cao</option>
    </select>

    @if (state(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập từ khóa để tìm kiếm.</p>
        }
        @case ('waiting') {
          <p>Đang chờ nhập xong: {{ vm.filters.query }}</p>
        }
        @case ('loading') {
          <p>Đang tải: {{ vm.filters.query }}</p>
        }
        @case ('error') {
          <p role="alert">Không tải được: {{ vm.message }}</p>
        }
        @case ('success') {
          <p>{{ resultCount() }} khóa học</p>
          @if (vm.courses.length === 0) {
            <p>Không có kết quả phù hợp.</p>
          } @else {
            <ul>
              @for (course of vm.courses; track course.id) {
                <li>{{ course.title }}</li>
              }
            </ul>
          }
        }
      }
    }
  `,
})
export class InitialFormSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl(DEFAULT_FILTERS.query, {
    nonNullable: true,
  });

  readonly levelControl = new FormControl<Level>(DEFAULT_FILTERS.level, {
    nonNullable: true,
  });

  // Snapshot được chụp tại thời điểm subscribe, không phải khi khai báo.
  private readonly query$ = defer(() =>
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
    ),
  );

  private readonly level$ = defer(() =>
    this.levelControl.valueChanges.pipe(
      startWith(this.levelControl.value),
    ),
  );

  // Có ngay bộ lọc ban đầu ('angular', 'all') mà user không cần gõ.
  private readonly filters$ = combineLatest([
    this.query$, this.level$,
  ]).pipe(
    map(([query, level]): Filters => ({
      query: query.trim(),
      level,
    })),
    distinctUntilChanged(sameFilters),
  );

  private readonly state$ = this.filters$.pipe(
    // Filter đổi => hủy timer/HTTP cũ ngay lập tức.
    switchMap(filters => {
      if (!filters.query) {
        return of<SearchVm>({ kind: 'idle', filters });
      }

      return concat(
        of<SearchVm>({ kind: 'waiting', filters }),
        timer(250).pipe(
          switchMap(() =>
            concat(
              of<SearchVm>({ kind: 'loading', filters }),
              this.http.get<readonly Course[]>('/api/courses', {
                params: {
                  q: filters.query,
                  level: filters.level,
                },
              }).pipe(
                map((courses): SearchVm => ({
                  kind: 'success',
                  filters,
                  courses,
                })),
                catchError(() => of<SearchVm>({
                  kind: 'error',
                  filters,
                  message: 'Hãy thử lại sau.',
                })),
              ),
            ),
          ),
        ),
      );
    }),
  );

  // toSignal tạo một subscription khi component khởi tạo.
  readonly state = toSignal(this.state$, {
    initialValue: {
      kind: 'idle',
      filters: DEFAULT_FILTERS,
    } as SearchVm,
  });

  readonly resultCount = computed(() => {
    const vm = this.state();
    return vm.kind === 'success' ? vm.courses.length : 0;
  });
}
```

### 13.2. Timeline của request ban đầu

```text
t=0ms      Component tạo queryControl='angular', levelControl='all'
           toSignal subscribe state$
           query$ seed 'angular'; level$ seed 'all'
           combineLatest phát Filters('angular','all')
           state() ⇒ waiting ngay, không cần user sửa form

t≈250ms    timer xong, state() ⇒ loading
           HTTP GET /api/courses?q=angular&level=all bắt đầu

t≈400ms    HTTP trả lời → state() ⇒ success
           template hiện danh sách từ API
```

Nếu query đổi lúc HTTP đang chạy:

```text
t=0ms      GET cho 'angular' đang chạy
t=50ms     người dùng nhập 'rxjs'
           switchMap ngoài hủy HTTP 'angular' NGAY
           state() ⇒ waiting('rxjs')
t≈300ms    GET 'rxjs' mới bắt đầu
```

`switchMap` loại thông báo cũ bằng cách hủy inner subscription. Việc hủy phía client không bảo đảm backend dừng mọi xử lý đã nhận, nhưng subscriber của request cũ không còn quyền ghi state.

### Vì sao không chỉ dùng `debounceTime(250)` trước `switchMap`?

Nếu viết:

```ts
filters$.pipe(
  debounceTime(250),
  switchMap(filters => http.get(...)),
);
```

request đang chạy của filter A **chưa bị hủy** khi người dùng chuyển sang B; `switchMap` chỉ nhận B sau khi debounce kết thúc. Trong khoảng đó, A có thể trả về và được hiển thị như dữ liệu hiện hành.

Mẫu trong component đưa `timer(250)` **vào inner của `switchMap` ngoài**. Như vậy, mỗi lần filter đổi, nhánh trước (timer hoặc HTTP) bị hủy ngay, còn request mới vẫn chỉ được bắt đầu sau thời gian chờ.

## 14. `emitEvent: false`, `reset`, `patchValue`: các thay đổi không tự phát

Khởi tạo stream bằng `startWith` không có nghĩa mọi thay đổi form về sau đều được phát. Angular cho phép **chủ động tắt emission**.

### `setValue` hoặc `patchValue` với `emitEvent: false`

```ts
const control = new FormControl('angular', { nonNullable: true });

const events: string[] = [];
control.valueChanges.subscribe(x => events.push(x));

control.setValue('rxjs', { emitEvent: false });

console.log(control.value); // 'rxjs'
console.log(events);        // []: không có next.
```

Nếu một `toSignal` đã subscribe vào `currentAndChanges(control)` trước đó, Signal có thể tiếp tục giữ `'angular'` vì không có thông báo mới để cập nhật.

**Không nhầm:**

- `defer` khắc phục snapshot **tại thời điểm subscription mới**.
- `emitEvent: false` chặn **mọi subscriber hiện có** nhận emission của thao tác đó.
- Nếu một thao tác lập trình phải làm pipeline xử lý giá trị mới, đừng tắt event trừ khi bạn có chiến lược phát thay thế/đồng bộ riêng.

### Khởi tạo form từ route/API

Thường có hai chiến lược:

**Chiến lược A — khởi tạo form rồi mới tạo subscription:** dữ liệu route đồng bộ được đưa vào constructor/factory, sau đó stream seed giá trị tương ứng. Dùng `defer` khi subscriber đến muộn.

**Chiến lược B — form đã có subscriber, sau đó API trả giá trị mặc định:** gọi `patchValue(...)` với `emitEvent` mặc định để pipeline nhận thay đổi nếu đó là hành động cần cập nhật tìm kiếm.

Nếu muốn đặt giá trị mà **không gọi HTTP ngay** vì chỉ đang hydrate dữ liệu, có thể dùng `emitEvent:false` và một action/trigger rõ ràng sau hydrate. Nhưng đừng để UI và Signal giữ hai snapshot khác nhau mà không có kế hoạch đồng bộ.

### `reset()` cũng có thể phát thay đổi

```ts
const control = new FormControl('angular', {
  nonNullable: true,
});

const values: string[] = [];
control.valueChanges.subscribe(value => values.push(value));

control.setValue('rxjs');
control.reset();

console.log(control.value); // 'angular'
console.log(values);        // ['rxjs', 'angular']
```

Với `nonNullable`, `reset()` không tham số thường đưa control về giá trị mặc định ban đầu. Nếu không dùng chế độ non-nullable, reset có thể đặt thành `null`, nên phải xử lý `string | null` trong stream.

`reset({ ... }, { emitEvent: false })` hoặc `setValue(...,{ emitEvent:false })` không phát thay đổi theo đường đó; test cần xét đúng option được dùng.

## 15. `updateOn`, validation và `statusChanges`: seed đúng thứ cần quan sát

Không phải mọi control đều cập nhật form state ngay mỗi phím gõ. Reactive Forms có `updateOn: 'change' | 'blur' | 'submit'`.

```ts
import { FormControl, Validators } from '@angular/forms';

const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.email],
  updateOn: 'blur',
});
```

Với `updateOn:'blur'`, dữ liệu nhận được từ tương tác UI có thể chỉ được cập nhật vào FormControl khi blur, thay vì phát trên mỗi phím gõ. `startWith(email.value)` vẫn cung cấp **giá trị model hiện tại** lúc subscribe; nó không ép Angular phát mỗi keystroke.

### `statusChanges` cũng không phải BehaviorSubject

`statusChanges` là Observable của **các thay đổi trạng thái validation**, không mặc định phát trạng thái hiện tại cho subscriber mới. Có thể seed bằng:

```ts
import { defer, startWith } from 'rxjs';

const status$ = defer(() =>
  email.statusChanges.pipe(
    startWith(email.status),
  ),
);
```

Một component cần kiểm tra **có thể submit ngay ở thời điểm mở trang** nên đọc `form.valid` hoặc seed luồng status tương ứng, thay vì chờ validator chạy lại mới biết trạng thái.

### Async validator và trạng thái `PENDING`

Validator bất đồng bộ có thể làm `status` chuyển `PENDING` rồi tới `VALID`/`INVALID`. Đừng coi `PENDING` là `VALID`, và đừng giả định các sự kiện `valueChanges` và `statusChanges` của cùng một thao tác được phát như **một transaction nguyên tử**.

Đối với một form có validation phức tạp, nếu cần một view model nhất quán, có thể thiết kế luồng **sự kiện cấp form** rồi đọc snapshot từ form sau mỗi sự kiện cần thiết, hoặc tạo một command kiểm tra `form.valid`, `form.pending` ngay tại lúc submit. Tên API event phụ thuộc phiên bản Angular, nên kiểm tra tài liệu đang dùng.

### `enable`/`disable` có thể tạo emission

Các lời gọi `enable()`/`disable()` có thể phát `valueChanges` và `statusChanges` theo cấu hình mặc định. Với `FormGroup`, việc disable child còn đổi shape của `.value`, trong khi `.getRawValue()` vẫn giữ trường đó. Do vậy `distinctUntilChanged` phải so sánh đúng dữ liệu nghiệp vụ, không chỉ `query` nếu trạng thái enabled cũng làm đổi request.

## 16. Quản lý subscription: một nguồn chân lý, một owner rõ ràng

Khi code có nhiều consumer, phải quyết định luồng có được chia sẻ hay không.

### Tạo một Signal từ form để nhiều nơi đọc

```ts
readonly filters = toSignal(this.filters$, {
  initialValue: {
    query: 'angular',
    level: 'all',
  } as Filters,
});

readonly hasQuery = computed(
  () => this.filters().query.length > 0,
);
```

Dùng `filters()` trong template và nhiều `computed` không tạo thêm subscription tới `valueChanges`. Một bridge theo component sẽ tự dọn khi component destroy.

### Nếu phải công khai Observable cho nhiều subscriber

```ts
import { shareReplay } from 'rxjs';

// Thuộc tính của facade, tạo một lần ở scope mong muốn.
readonly filters$ = rawFilters$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`shareReplay` chia sẻ upstream giữa các subscriber đang cùng sử dụng pipeline và phát lại snapshot gần nhất trong thời gian buffer được giữ. Khi consumer cuối unsubscribe trong lúc nguồn còn hoạt động, `refCount:true` có thể teardown upstream; subscriber mới sau đó có thể tạo một subscription upstream mới.

**Nhưng:** tạo `toSignal(http$)` hai lần vẫn có thể tạo hai subscription vào HTTP lạnh nếu không có chia sẻ nguồn. `shareReplay` cũng không biến `valueChanges` thành owner trạng thái độc lập với FormControl; giá trị thật vẫn nằm ở form.

### Hủy pipeline khi component bị destroy

Nếu dùng `subscribe()` thủ công:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

ngOnInit(): void {
  this.filters$.pipe(
    switchMap(filters => this.api.search(filters)),
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(result => this.saveResult(result));
}
```

Đây là **snippet bên trong component**, không phải một file TypeScript độc lập. `takeUntilDestroyed` đặt sau `switchMap` giúp dừng cả outer form stream và request HTTP inner khi destroy.

Nếu `toSignal` là subscriber duy nhất và dùng cleanup mặc định, không cần tạo thêm một subscription thủ công chỉ để đọc dữ liệu trong template.

### Khi form kết hợp state NgRx

Nếu quyền hoặc bộ lọc mặc định đến từ **NgRx Store**, có thể kết hợp một luồng form đã seed với selector. Ví dụ trong facade hoặc component có `Store`:

```ts
import { combineLatest, map } from 'rxjs';

// queryControl: FormControl<string> của form.
// store: NgRx Store đã được inject.
// selectCanSearch: selector boolean của feature.
const allowedQuery$ = combineLatest([
  currentAndChanges(queryControl),
  store.select(selectCanSearch),
]).pipe(
  map(([query, canSearch]) => ({
    query: query.trim(),
    canSearch,
  })),
);
```

Selector Store thông thường cung cấp state hiện tại cho subscriber; `FormControl.valueChanges` thì **không tự làm vậy**, nên cần seed phía form. Nếu pipeline selector có operator trì hoãn hoặc filter không phát, `combineLatest` vẫn phải đợi giá trị đầu từ selector. Không tùy tiện `startWith(true)` cho quyền tìm kiếm khi quyền thực tế chưa được xác nhận. Store tiếp tục là **nguồn chân lý của quyền**, form là nguồn chân lý của query, còn `allowedQuery$` chỉ là giá trị dẫn xuất; không sao chép hai state này thành các WritableSignal độc lập rồi đồng bộ qua effect.

## 17. Unit test: chứng minh lần subscribe đầu nhận snapshot

Các test dưới dùng Jasmine, `FormControl` và RxJS; không cần mock HTTP.

### 17.1. `valueChanges` không tự phát, còn `startWith` có seed

```ts
import { FormControl } from '@angular/forms';
import { startWith } from 'rxjs';

describe('valueChanges and initial emission', () => {
  it('valueChanges không tự phát giá trị hiện tại', () => {
    const control = new FormControl('angular', {
      nonNullable: true,
    });

    const received: string[] = [];
    const sub = control.valueChanges.subscribe(x => received.push(x));

    expect(received).toEqual([]);

    control.setValue('rxjs');
    expect(received).toEqual(['rxjs']);

    sub.unsubscribe();
  });

  it('startWith phát ngay giá trị đã có', () => {
    const control = new FormControl('angular', {
      nonNullable: true,
    });

    const received: string[] = [];
    const sub = control.valueChanges.pipe(
      startWith(control.value),
    ).subscribe(x => received.push(x));

    expect(received).toEqual(['angular']);

    control.setValue('rxjs');
    expect(received).toEqual(['angular', 'rxjs']);

    sub.unsubscribe();
  });
});
```

Hai ca test trả lời rõ **tại sao cần seed**: `valueChanges` không phát `angular` khi đăng ký, còn `startWith` bảo đảm subscriber nhận ngay một giá trị trước mọi thao tác khác.

### 17.2. Test thời điểm snapshot: `defer` sửa seed cũ

```ts
import { FormControl } from '@angular/forms';
import { defer, startWith, take } from 'rxjs';

it('defer đọc giá trị mới nhất vào lúc subscribe', () => {
  const control = new FormControl('A', { nonNullable: true });

  const earlySnapshot$ = control.valueChanges.pipe(
    startWith(control.value),
  );

  const subscriptionSnapshot$ = defer(() =>
    control.valueChanges.pipe(startWith(control.value)),
  );

  control.setValue('B', { emitEvent: false });

  let oldValue = '';
  let currentValue = '';

  earlySnapshot$.pipe(take(1)).subscribe(value => oldValue = value);
  subscriptionSnapshot$.pipe(take(1))
    .subscribe(value => currentValue = value);

  expect(oldValue).toBe('A');
  expect(currentValue).toBe('B');
  expect(control.value).toBe('B');
});
```

Test cố ý dùng `emitEvent:false` để cô lập **giá trị seed** khỏi một emission phát ra khi set. Nếu có subscriber đang hoạt động từ trước, phải kiểm thử riêng việc không có emission sau thao tác `setValue(...,{emitEvent:false})`.

### 17.3. Test `combineLatest` có giá trị ngay khi subscribe

```ts
import {
  combineLatest, defer, startWith,
} from 'rxjs';
import { FormControl } from '@angular/forms';

it('seed từng control để combineLatest có ngay bộ lọc', () => {
  const query = new FormControl('angular', {
    nonNullable: true,
  });
  const level = new FormControl<'all' | 'advanced'>('all', {
    nonNullable: true,
  });

  const query$ = defer(() =>
    query.valueChanges.pipe(startWith(query.value)),
  );
  const level$ = defer(() =>
    level.valueChanges.pipe(startWith(level.value)),
  );

  const received: Array<[string, 'all' | 'advanced']> = [];

  const subscription = combineLatest([query$, level$]).subscribe(
    ([q, l]) => received.push([q, l]),
  );

  expect(received).toEqual([['angular', 'all']]);

  query.setValue('rxjs');

  expect(received).toEqual([
    ['angular', 'all'],
    ['rxjs', 'all'],
  ]);

  subscription.unsubscribe();
});
```

Nếu bỏ `startWith` trên `level$`, lần thay đổi `query` vẫn chưa khiến `combineLatest` phát, bởi level chưa có first emission.

### 17.4. Test `pairwise` có cặp đầu tiên đúng

```ts
import { FormControl } from '@angular/forms';
import { pairwise, startWith } from 'rxjs';

it('pairwise phát [giá trị ban đầu, giá trị đầu tiên sau đổi]', () => {
  const query = new FormControl('angular', { nonNullable: true });

  const pairs: Array<[string, string]> = [];

  const sub = query.valueChanges.pipe(
    startWith(query.value),
    pairwise(),
  ).subscribe(pair => pairs.push(pair));

  expect(pairs).toEqual([]);

  query.setValue('rxjs');

  expect(pairs).toEqual([['angular', 'rxjs']]);

  sub.unsubscribe();
});
```

## 18. Integration test Angular: request từ giá trị mặc định và hủy request cũ

Với component ở phần 13, test cần chứng minh **hai điều**:

1. **Chưa có thao tác người dùng vẫn tạo GET đầu tiên** từ `"angular"` và `"all"` sau 250 ms.
2. Khi filter mới xuất hiện, request cũ được **hủy ngay**, không chờ thêm 250 ms.

### 18.1. `HttpTestingController` cùng thời gian ảo

Ví dụ sau dùng `fakeAsync` và `tick` trong môi trường Angular testing có hỗ trợ Zone.js. Với cấu hình zoneless, dùng công cụ kiểm soát thời gian tương thích thay vì giả định `fakeAsync` hoạt động y hệt.

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  TestBed, fakeAsync, tick,
} from '@angular/core/testing';

import { InitialFormSearchComponent } from './initial-form-search.component';

describe('InitialFormSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [InitialFormSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('gửi HTTP từ giá trị form mặc định khi đủ 250 ms', fakeAsync(() => {
    const fixture = TestBed.createComponent(InitialFormSearchComponent);
    const component = fixture.componentInstance;
    const httpMock = TestBed.inject(HttpTestingController);

    // Không hề gọi setValue: stream đã được seed bằng startWith.
    expect(component.queryControl.value).toBe('angular');
    expect(component.levelControl.value).toBe('all');
    expect(component.state().kind).toBe('waiting');

    tick(249);
    httpMock.expectNone(req => req.url === '/api/courses');

    tick(1);
    const request = httpMock.expectOne(req =>
      req.method === 'GET'
      && req.url === '/api/courses'
      && req.params.get('q') === 'angular'
      && req.params.get('level') === 'all',
    );

    request.flush([
      { id: 'A', title: 'Angular căn bản' },
    ]);

    expect(component.state().kind).toBe('success');
    expect(component.resultCount()).toBe(1);

    fixture.destroy();
    httpMock.verify();
  }));

  it('filter mới hủy GET cũ trước khi timer mới kết thúc', fakeAsync(() => {
    const fixture = TestBed.createComponent(InitialFormSearchComponent);
    const component = fixture.componentInstance;
    const httpMock = TestBed.inject(HttpTestingController);

    tick(250);

    const oldRequest = httpMock.expectOne(req =>
      req.url === '/api/courses'
      && req.params.get('q') === 'angular',
    );

    component.queryControl.setValue('rxjs');

    // Chính thời điểm query mới xuất hiện, GET cũ phải bị hủy.
    expect(oldRequest.cancelled).toBeTrue();
    expect(component.state().kind).toBe('waiting');

    httpMock.expectNone(req =>
      req.url === '/api/courses'
      && req.params.get('q') === 'rxjs',
    );

    tick(250);

    const currentRequest = httpMock.expectOne(req =>
      req.url === '/api/courses'
      && req.params.get('q') === 'rxjs'
      && req.params.get('level') === 'all',
    );

    currentRequest.flush([{ id: 'B', title: 'RxJS' }]);

    const state = component.state();
    expect(state.kind).toBe('success');
    if (state.kind === 'success') {
      expect(state.filters.query).toBe('rxjs');
      expect(state.courses.map(course => course.id)).toEqual(['B']);
    }

    fixture.destroy();
    httpMock.verify();
  }));
});
```

`TestRequest.cancelled` là assertion **vòng đời HTTP**, không chỉ kết quả dữ liệu. Khi request đã bị hủy, không cần cố gọi `flush` lên request cũ để xem response có bị bỏ qua hay không.

### 18.2. Những ca integration test bổ sung

| Tình huống | Điều cần xác minh |
| --- | --- |
| Giá trị mặc định `query=''` | `idle`, không gửi GET |
| `query` đổi hai lần trong vòng 250 ms | Timer cũ bị hủy, không gửi HTTP cho query trung gian |
| `level` đổi khi HTTP query cũ đang chạy | GET cũ bị hủy; GET mới dùng level mới |
| API trả danh sách rỗng | `success` với `courses=[]`, không nhầm thành `error` |
| API lỗi 500 | `error`, sau đó user nhập tiếp vẫn tạo GET |
| `emitEvent:false` sau khi đã subscribe | Form đổi nhưng `state` không tự được cập nhật từ emission bị chặn |
| Component destroy khi timer pending | Không có GET gửi sau khi destroy |
| Component destroy khi HTTP đang chạy | `request.cancelled === true` |
| Nhiều template đọc `state()` | Không nhân đôi HTTP vì vẫn chỉ có một `toSignal` |

Khi có lỗi, `catchError` nằm **bên trong mỗi HTTP inner**, không làm outer `FormControl.valueChanges` kết thúc. Đừng đặt `catchError` ngoài toàn bộ pipeline rồi trả `of([])` nếu cần tiếp tục tìm kiếm sau một lỗi.

## 19. `TestScheduler`: chứng minh seed đúng frame và hành vi gộp

`TestScheduler` phù hợp để kiểm tra operator RxJS mà không phụ thuộc HTTP hay timer thật.

Ví dụ test việc dùng `startWith` để mở khóa `combineLatest`. Ở đây `hot` mô phỏng nguồn thay đổi của control, còn giá trị hiện tại được chèn vào đầu bằng `startWith`.

```ts
import {
  combineLatest, map, startWith,
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('combineLatest phát ngay filter mặc định rồi cập nhật khi query đổi', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const queryChanges$ = hot('---q----|', { q: 'rxjs' });
    const levelChanges$ = hot('--------|');

    const filters$ = combineLatest([
      queryChanges$.pipe(startWith('angular')),
      levelChanges$.pipe(startWith('all')),
    ]).pipe(
      map(([query, level]) => `${query}:${level}`),
    );

    expectObservable(filters$).toBe(
      'a--b----|',
      {
        a: 'angular:all',
        b: 'rxjs:all',
      },
    );
  });
});
```

Điểm cần hiểu:

- Hai seed được phát ở **frame 0** của subscription.
- Khi query đổi ở frame 3, `combineLatest` đã có latest level `'all'` nên phát ngay.
- Completion của luồng tổng hợp xảy ra khi các source hoàn thành theo hợp đồng operator; ở đây cả hai source complete ở frame 8.

Nếu bỏ seed của `levelChanges$`, `combineLatest` **không có latest level**, và test sẽ không nhận được các emission đầu.

### Test thứ tự hủy khi kết hợp HTTP

Đối với `switchMap`, dùng `cold` để mô phỏng các request và `expectSubscriptions` để chứng minh inner cũ bị hủy khi filter mới tới. Với debounce nằm trong inner, có thể kiểm tra `timer` bị hủy trước khi nó tạo HTTP.

Test không cần kiểm chứng ngay toàn bộ Angular component bằng marble; hãy tách toán tử phức tạp thành helper nhận Observable input và một hàm `search`, để test pure RxJS nhanh, rồi dùng HTTP testing xác nhận integration ở phần 18.

## 20. Checklist và lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ subscribe `valueChanges` | Không có giá trị mặc định ngay khi mở form | `startWith(control.value)` |
| `combineLatest` các `valueChanges` chưa seed | Chờ tất cả control được sửa ít nhất một lần | Seed **từng** control hoặc quan sát FormGroup |
| Chỉ đặt `startWith` sau `combineLatest` | Chỉ tạo một seed tổng hợp, không mở khóa từng nguồn | Đặt trước `combineLatest` |
| Tạo pipeline lâu trước khi subscribe | `startWith(control.value)` có thể chụp snapshot cũ | `defer(() => ... startWith(control.value))` |
| Nghĩ `defer` khôi phục emission bị tắt | Subscriber hiện có vẫn không nhận `emitEvent:false` | Dùng event mặc định hoặc trigger đồng bộ rõ ràng |
| Dùng `form.value` như object luôn đủ trường | Trường disabled có thể bị thiếu | Xem xét `.getRawValue()` và chính sách payload |
| Đọc parent `.value` trong callback child | Parent tổng hợp có thể chưa cập nhật | Quan sát `form.valueChanges` |
| Dùng `distinctUntilChanged()` mặc định cho object | Object mới cùng nội dung vẫn phát | Comparator theo field nghiệp vụ |
| Comparator chỉ so query khi level/page đổi | Có thể bỏ qua request cần thiết | So đủ tham số ảnh hưởng kết quả |
| `pairwise()` mà không seed | Không có cặp ở lần thay đổi đầu | `startWith` trước `pairwise` |
| `withLatestFrom` form chưa seed | Click đầu bị bỏ qua | Cung cấp latest value ngay khi subscribe |
| `toSignal(form.valueChanges)` không initial | Signal có thể là `undefined` trước lần đổi | Seed stream, `initialValue` hoặc `requireSync` có bảo đảm |
| Dùng `requireSync` cho HTTP không phát đồng bộ | Lỗi runtime | `initialValue`/state `loading` |
| `debounceTime` trước `switchMap` | Có thể nhận response cũ trong khoảng chờ | `switchMap` ngoài, timer bên trong nếu cần hủy ngay |
| Đặt `catchError` ngoài toàn bộ luồng form | Lỗi HTTP đầu có thể khiến tìm kiếm ngừng hoạt động | Bắt lỗi trong từng request |
| Gọi `toSignal` lại nhiều lần | Nhiều subscription và side effect thừa | Tạo một bridge ở đúng owner |
| Gọi `subscribe` nhưng không cleanup | Request/timer tồn tại sau destroy | `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal` |
| Nghĩ `reset` luôn trả về string | `FormControl` nullable có thể reset về null | Dùng `nonNullable` hoặc xử lý null |
| Dùng `updateOn:'blur'` nhưng mong mọi phím gõ phát | UI phản ứng chậm hơn mong đợi | Xác định rõ `updateOn` theo UX |

### Checklist review

- [ ] Đã xác định cần **giá trị hiện tại + thay đổi** hay chỉ **thay đổi tương lai**.
- [ ] Control có snapshot seed đúng với default/route/API tại thời điểm subscribe.
- [ ] Nếu pipeline có thể được subscribe muộn, đã cân nhắc `defer`.
- [ ] `combineLatest` nhận seed từ **mọi nguồn cần giá trị đầu tiên**.
- [ ] Với `FormGroup`, đã chọn rõ `.value` hay `.getRawValue()` và xét control disabled.
- [ ] Có normalization/comparator chỉ bỏ qua thay đổi **thực sự không có ý nghĩa**.
- [ ] `emitEvent:false`, `reset`, `patchValue`, `updateOn` được test nếu có dùng.
- [ ] `toSignal`/`AsyncPipe` hoặc manual subscription có một owner rõ ràng.
- [ ] Query HTTP ban đầu được chạy từ **giá trị form hiện tại** khi sản phẩm yêu cầu.
- [ ] Query mới hủy HTTP cũ theo đúng thời điểm mong muốn.
- [ ] Test có assertion **emission đầu**, cập nhật sau đó và teardown.
- [ ] Không dùng việc seed luồng để thay thế hành động submit/retry có ý nghĩa nghiệp vụ riêng.

## 21. Bài tập: bộ lọc khóa học có giá trị mặc định

Một ứng dụng Angular có bộ lọc:

```ts
interface Filters {
  readonly query: string;
  readonly level: 'all' | 'beginner' | 'advanced';
  readonly includeArchived: boolean;
}

const initial: Filters = {
  query: 'signals',
  level: 'all',
  includeArchived: false,
};
```

Ba `FormControl` được tạo từ `initial`. Người dùng chưa thao tác gì khi màn hình mở. Các bài toán sau là **những trường hợp độc lập**; không cộng dồn thời gian và state giữa chúng nếu không được nêu rõ.

| Trường hợp | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| A | Subscribe `query.valueChanges` ngay khi mở | Chưa có `next` nào |
| B | Subscribe `query.valueChanges.pipe(startWith(query.value))` | Nhận ngay `'signals'` |
| C | Tạo pipeline khi query `'signals'`, sau đó đổi thành `'rxjs'` bằng `emitEvent:false` rồi mới subscribe | Seed thường có thể cũ; `defer` đọc `'rxjs'` |
| D | `combineLatest` ba `valueChanges` chưa seed | Chưa có bộ lọc đầu tiên |
| E | Seed cả ba nguồn trước `combineLatest` | Nhận ngay `('signals','all',false)` |
| F | Chỉ đổi `level` thành `'advanced'` sau khi đã seed | Phát `('signals','advanced',false)` |
| G | `includeArchived` bị disable | `form.value` có thể thiếu trường; `getRawValue()` vẫn có |
| H | HTTP đang chạy cho query `'signals'`, người dùng đổi sang `'rxjs'` | Nếu cần hủy ngay, HTTP cũ phải unsubscribe trước thời gian debounce mới |
| I | Người dùng nhấn submit lần đầu mà chưa sửa gì | Submit phải đọc được bộ lọc mặc định |
| J | Component destroy khi HTTP còn pending | Không còn subscription HTTP đang chạy |

### Yêu cầu thực hành

1. Giải thích bằng lời tại sao `valueChanges` không mặc nhiên phát `initial.query`.
2. Viết `query$ = defer(() => query.valueChanges.pipe(startWith(query.value)))`.
3. Viết một test cho C chứng minh snapshot được chụp **khi subscribe**, không phải khi khai báo.
4. Dùng `combineLatest` và `startWith` để tạo `Filters` đầu tiên cho E.
5. Viết comparator `sameFilters(a,b)` so sánh đầy đủ ba trường.
6. Viết `FormGroup` typed và chỉ ra khác biệt giữa `.value` và `.getRawValue()` khi một control bị disable.
7. Viết `pairwise()` để phát cặp `('signals','rxjs')` ngay lần đổi đầu.
8. Dùng `withLatestFrom` để event submit đầu tiên có snapshot bộ lọc.
9. Tạo một `toSignal(filters$, { initialValue: initial })` rồi `computed` kiểm tra query có rỗng không.
10. Viết pipeline `switchMap` ngoài, `timer(250)` trong inner để HTTP cũ bị hủy ngay khi filter đổi.
11. Viết test HTTP: GET A đã hoạt động, thay query B, assert `requestA.cancelled === true` ngay lúc B đến.
12. Giải thích tại sao `emitEvent:false` không được xem là một event mà mọi subscriber phải nhận.
13. So sánh việc dùng `startWith` một lần trong component với seed một Observable công khai từ facade sống lâu; khi nào cần `defer`?
14. Nêu ba tình huống làm luồng `toSignal` có thể giữ giá trị cũ dù `form.value` thực tế đã đổi.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `valueChanges` là stream của **thay đổi**, không phải observable phát lại state hiện tại cho subscriber.
2. `defer` chạy factory mỗi lần subscribe nên đọc `query.value` mới ở thời điểm đó.
3. Tạo pipeline lúc `'signals'`, `setValue('rxjs',{emitEvent:false})`, rồi subscribe. Seed trong `defer` là `'rxjs'`.
4. Seed `query`, `level`, `includeArchived` **từng nguồn** trước khi dùng `combineLatest`.
5. `a.query===b.query && a.level===b.level && a.includeArchived===b.includeArchived`.
6. `FormGroup.value` có thể không chứa field disabled; `getRawValue()` chứa đầy đủ các field.
7. `query$.pipe(pairwise())` với query$ đã seed, lần đổi đầu tạo cặp.
8. `submitClicks$.pipe(withLatestFrom(filters$))` với filters$ có seed.
9. `const filters = toSignal(filters$, {initialValue: initial}); const hasQuery = computed(() => filters().query.length>0);`
10. `filters$.pipe(switchMap(f => concat(of(waiting), timer(250).pipe(switchMap(() => http.get(...))))))`.
11. Test `HttpTestingController` cần khởi tạo A thật trước, thay B, assert `cancelled` **trước** khi tick 250 ms cho B.
12. `emitEvent:false` cố ý chặn emission. Seed mới chỉ được lấy khi có subscription mới, không cập nhật subscriber cũ.
13. Nếu pipeline được khai báo rất sớm nhưng view subscribe muộn, `startWith(control.value)` ngoài `defer` có thể giữ seed cũ.
14. `emitEvent:false`; nguồn bị hủy/owner destroy; comparator đã loại bỏ thay đổi hoặc có lớp lọc như `distinctUntilChanged` theo hợp đồng sai.

</details>

## Ghi nhớ

**`FormControl.valueChanges` cho biết các thay đổi mới, không tự cung cấp giá trị đang có.** Khi một màn hình phải khởi tạo kết quả ngay từ giá trị mặc định của Reactive Forms, dùng `startWith(control.value)`. Nếu Observable được tạo trước nhưng subscribe sau, dùng **`defer(() => control.valueChanges.pipe(startWith(control.value)))`** để chụp snapshot đúng lúc đăng ký. Với nhiều control, seed **từng nguồn** trước `combineLatest`, hoặc quan sát `FormGroup.valueChanges` kèm snapshot của group. Chọn rõ `.value` hay `.getRawValue()`, xử lý `emitEvent:false`, reset và validation; đừng áp comparator bỏ qua thay đổi có ý nghĩa. Khi nối sang HTTP, đặt `switchMap` đúng chỗ để hủy truy vấn cũ; khi nối sang Signals, tạo một `toSignal` có vòng đời rõ ràng. Hãy kiểm thử **emission ban đầu, dữ liệu sau thay đổi và teardown** thay vì chỉ kiểm tra trạng thái UI sau cùng.

## Tham khảo

- [Angular — Reactive forms](https://angular.dev/guide/forms/reactive-forms): xây dựng và theo dõi các form phản ứng.
- [Angular — FormControl API](https://angular.dev/api/forms/FormControl): `valueChanges`, `setValue`, `reset`, `emitEvent`, `updateOn`.
- [Angular — FormGroup API](https://angular.dev/api/forms/FormGroup): `value`, `getRawValue`, nhóm control typed và sự kiện.
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `requireSync`, cleanup.
- [RxJS — startWith](https://rxjs.dev/api/operators/startWith): seed giá trị khi subscription được khởi tạo.
- [RxJS — defer](https://rxjs.dev/api/index/function/defer): tạo Observable từ factory mỗi lần subscribe.
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest): kết hợp các giá trị mới nhất sau khi mỗi nguồn có ít nhất một emission.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): bỏ qua giá trị liên tiếp tương đương.
