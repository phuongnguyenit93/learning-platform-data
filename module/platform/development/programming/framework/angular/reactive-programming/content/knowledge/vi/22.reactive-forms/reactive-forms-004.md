# Debounce và giảm sự kiện lặp cho kiểm tra hoặc tìm kiếm

Trong Angular Reactive Forms, một ô nhập có thể phát `valueChanges` ở mỗi lần người dùng gõ, xóa, dán văn bản hoặc khi code thay đổi giá trị bằng `setValue`/`patchValue`. Nếu cứ mỗi emission là gửi một HTTP GET tìm kiếm hay kiểm tra tên đăng nhập, một vài giây thao tác có thể tạo hàng chục request, khiến giao diện nhấp nháy và kết quả cũ có nguy cơ về sau kết quả mới.

Hai công cụ RxJS thường đi cùng nhau là **`debounceTime`** (đợi người dùng ngừng thay đổi trong một khoảng thời gian) và **`distinctUntilChanged`** (bỏ qua những giá trị liên tiếp được coi là giống nhau). Nhưng giảm request chỉ đúng khi chúng được đặt ở **đúng vị trí trong luồng**, có chính sách **chuẩn hóa dữ liệu**, **hủy công việc cũ** và **vòng đời subscription** rõ ràng.

Bài học thuộc chương **Biểu mẫu phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Ta sẽ đi từ `FormControl.valueChanges`, RxJS operators và `HttpClient` đến Angular async validators, rồi kết nối với Signals/NgRx, tập trung vào cách tổ chức state và event, hủy yêu cầu lỗi thời và kiểm thử các chuyển trạng thái.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `valueChanges` phát khi nào; phân biệt giá trị FormControl với sự kiện người dùng.
2. Sử dụng `debounceTime` và `distinctUntilChanged` đúng thứ tự, hiểu trường hợp phải chuẩn hóa chuỗi trước khi so sánh.
3. Không nhầm **debounce** với **throttle**, **audit** hoặc `updateOn: 'blur'`/`'submit'`.
4. Tạo pipeline tìm kiếm có `idle/loading/ready/empty/error`, dùng `switchMap` để hủy HTTP GET cũ.
5. Tránh gửi request thừa do `FormGroup.valueChanges` phát object mới, giá trị cùng nội dung hoặc `AsyncPipe` subscribe nhiều lần.
6. Thiết kế **`AsyncValidatorFn`** có khoảng chờ bằng `timer`, trả về `ValidationErrors | null`, kết thúc Observable và hủy lượt kiểm tra cũ khi control đổi.
7. Giải thích vì sao `debounceTime` trên `of(control.value)` và `distinctUntilChanged` bên trong một validator factory **không** tự loại các lượt kiểm tra trùng.
8. Kết hợp kiểm tra đồng bộ, bất đồng bộ và submit mà không coi client validation là cơ chế bảo mật cuối cùng.
9. Kiểm thử debounce bằng thời gian ảo, duplicate suppression, lỗi/retry, cancellation và cleanup bằng `fakeAsync`, `tick` và `HttpTestingController`.

## 1. FormControl.valueChanges: nguồn sự kiện của biểu mẫu

Reactive Forms quản lý dữ liệu thông qua `FormControl`, `FormGroup` và `FormArray`. Mỗi control có giá trị hiện tại và những Observable để quan sát sự thay đổi.

~~~ts
import { FormControl } from '@angular/forms';

const termControl = new FormControl('', {
  nonNullable: true,
});

console.log(termControl.value); // ''

const subscription = termControl.valueChanges.subscribe(value => {
  console.log('Giá trị mới:', value);
});

termControl.setValue('angular');
// In: Giá trị mới: angular.

subscription.unsubscribe();
~~~

`valueChanges` là **Observable**, trong khi `termControl.value` là **snapshot hiện tại**. Mỗi lần đăng ký vào `valueChanges` sẽ nhận các emission về sau; **mặc định nó không replay giá trị khởi tạo** cho subscriber mới.

### 1.1. Những nguyên nhân phát valueChanges

| Thao tác | Có thể phát valueChanges? | Lưu ý |
| --- | --- | --- |
| Gõ vào input đang liên kết FormControl | Có | Với `updateOn: 'change'`, cập nhật theo input |
| Xóa/dán văn bản | Có | Cũng là thay đổi giá trị |
| Gọi `control.setValue('abc')` | Có, mặc định | Kể cả thay đổi bằng code |
| Gọi `control.patchValue('abc')` | Có, mặc định | Với FormControl thường tương tự setValue |
| Gọi `control.setValue('abc', {emitEvent:false})` | Không phát lần đó | Giá trị control vẫn đổi |
| `enable()` hoặc `disable()` | Có thể phát | Mặc định có thể phát value/status events |
| Gắn `updateOn: 'blur'` | Thường khi blur | Không còn mỗi lần gõ trong giao diện |
| Gắn `updateOn: 'submit'` | Theo vòng submit của form | Không phù hợp nếu muốn live search từng lần gõ |

**Quan trọng:** `emitEvent: false` tắt emission của thao tác ấy, **không có nghĩa bỏ mọi tác động đến giá trị và validation**. Nếu phải gọi API theo một command, không nên dựa vào `valueChanges` một cách ngầm định khi code còn sử dụng `emitEvent:false`.

### 1.2. valueChanges không phải là nhật ký mọi ý định

Giá trị `'rxjs'` có thể được phát do người dùng gõ hoặc vì một component gọi `setValue('rxjs')`. Nếu người dùng nhấn nút **Làm mới** hai lần mà giá trị ô nhập vẫn là `'rxjs'`, không có lý do nào buộc `valueChanges` phát hai event.

Vì vậy:

- **Giá trị từ khóa hiện tại:** thuộc FormControl/Signal.
- **Event nhấn Tìm hoặc Làm mới:** cần một handler, `Subject` hoặc NgRx action nếu phải xử lý từng lần.
- **Kết quả HTTP hiện hành:** một view-model có trạng thái, không chỉ một mảng dữ liệu.

## 2. `debounceTime`: đợi khoảng yên lặng trước khi xử lý

Giả sử người dùng gõ lần lượt `a`, `an`, `ang` và mỗi ký tự cách nhau 100 ms. Với `debounceTime(300)`, chỉ sau khi **không có giá trị mới trong 300 ms**, giá trị cuối mới được phát.

~~~ts
import { debounceTime } from 'rxjs';

const debouncedTerms$ = termControl.valueChanges.pipe(
  debounceTime(300),
);
~~~

### 2.1. Trục thời gian

~~~text
Thời điểm (ms):     0       100      200                500
Input:             "a"      "an"     "ang"               
                                    |<--- 300 ms --->|
Emission sau debounce:                               "ang"
~~~

- Emission `a` tạo bộ đếm chờ 300 ms.
- `an` xuất hiện trước khi hết thời gian, nên hủy kế hoạch phát `a`.
- `ang` lại xuất hiện, thay `an` làm giá trị đang chờ.
- Không có input mới trong 300 ms kể từ `ang` → phát `ang`.

Điều này **giảm số lần bắt đầu công việc**; nó không thay thế việc hủy một HTTP GET đã chạy từ một lần tìm kiếm trước.

### 2.2. Debounce không có nghĩa mọi event phải bị chậm

Khi yêu cầu là **“người dùng nhấn Tìm thì chạy ngay”**, không nên đặt debounce chung lên cả nút submit và ô nhập. Nút bấm là một **command** khác với stream thay đổi giá trị.

~~~ts
// Nguồn nhập tự động được debounce.
const autoTerm$ = termControl.valueChanges.pipe(
  debounceTime(300),
);

// Command submit không nhất thiết debounce.
const submit$ = submitClicks.pipe(
  map(() => termControl.value),
);
~~~

Hai nguồn này có thể được quản lý theo chính sách chung sau đó, nhưng không nên kéo dài hành động bấm nút chỉ vì đang debounce input.

### 2.3. Chọn thời gian bao nhiêu?

| Khoảng chờ minh họa | Tình huống có thể phù hợp | Đánh đổi |
| --- | --- | --- |
| 150–250 ms | Gợi ý nhanh, bộ lọc tại chỗ ít tốn tài nguyên | Nhiều request hơn khi gõ chậm |
| 300–400 ms | Tìm kiếm HTTP thông thường | Cân bằng độ trễ và số request |
| 500–800 ms | Kiểm tra tài khoản/nguồn có rate limit nghiêm | Cảm giác phản hồi chậm hơn |

Các con số là **gợi ý UX, không phải chuẩn bắt buộc**. Chọn dựa vào độ trễ API, tốc độ gõ thực tế, chi phí backend và khả năng truy cập; kiểm thử với nhóm người dùng mục tiêu nếu cần.

## 3. `distinctUntilChanged`: bỏ giá trị được coi là lặp

`distinctUntilChanged` so sánh **giá trị mới với giá trị đã phát gần nhất**. Với số hoặc chuỗi đơn giản, comparator mặc định thường là đủ.

~~~ts
import {
  debounceTime,
  distinctUntilChanged,
} from 'rxjs';

const terms$ = termControl.valueChanges.pipe(
  debounceTime(300),
  distinctUntilChanged(),
);
~~~

Nếu `'angular'` xuất hiện hai lần liên tiếp trong stream sau debounce, operator chỉ cho phép lần đầu đi tiếp.

### 3.1. Không đồng nhất “giá trị input khác” với “query khác”

Giả sử API tìm kiếm không phân biệt khoảng trắng đầu/cuối hay chữ hoa/chữ thường:

~~~text
"Angular"
" Angular "
"angular"
"ANGULAR"
~~~

Nếu để nguyên, `distinctUntilChanged` coi đây là **bốn chuỗi khác nhau**. Muốn loại sự kiện trùng về **ngữ nghĩa**, phải chuẩn hóa trước khi so sánh:

~~~ts
function normalizeTerm(value: string): string {
  return value
    .trim()
    .replace(/\s+/g, ' ')
    .toLocaleLowerCase('vi-VN');
}

const query$ = termControl.valueChanges.pipe(
  map(normalizeTerm),
  debounceTime(300),
  distinctUntilChanged(),
);
~~~

Kết quả của bốn chuỗi trên đều là `'angular'`; sau lần phát đầu, các giá trị cùng nội dung sẽ bị bỏ.

**Không tự loại dấu tiếng Việt** chỉ để tìm kiếm “không phân biệt dấu” nếu backend chưa có quy tắc tương ứng. Chuẩn hóa phải theo **hợp đồng tìm kiếm thực tế**; có thể giữ cả dấu, dùng Unicode normalization hoặc dùng chính sách của API.

### 3.2. Thứ tự operator ảnh hưởng hành vi

Hai cách sau không hoàn toàn tương đương:

~~~ts
// A: mọi emission raw đều có thể reset bộ đếm debounce.
source$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
);

// B: giá trị trùng liên tiếp bị bỏ trước khi reset debounce.
source$.pipe(
  distinctUntilChanged(),
  debounceTime(300),
);
~~~

Ví dụ `'angular'` lặp nhiều lần do code gọi `setValue` cùng giá trị: ở cách A, mỗi emission có thể kéo dài thời gian chờ; ở cách B, emission trùng bị bỏ sớm.

Với tìm kiếm, thường chọn **chuẩn hóa trước**, sau đó quyết định chỗ đặt `distinctUntilChanged` và `debounceTime` theo UX. Mẫu dễ hiểu trong bài dùng `map(normalizeTerm) → debounceTime → distinctUntilChanged` để chỉ xử lý giá trị sau khi người dùng ngừng gõ; khi input lặp rất nhiều do code, có thể đặt comparator trước debounce.

### 3.3. distinctUntilChanged không triệt tiêu request đang chạy

Operator chỉ ngăn **query trùng** đi tiếp. Khi query mới khác query trước và HTTP A đang pending, cần thêm **`switchMap`** để unsubscribe HTTP A. Nếu dùng `mergeMap`, A và B cùng chạy; dữ liệu cũ có thể đến muộn và được xử lý.

## 4. Phân biệt debounce, throttle, audit và updateOn

Các cơ chế khác nhau không nên được chọn chỉ vì đều “giảm event”.

| Cơ chế | Giữ emission nào? | Dùng khi |
| --- | --- | --- |
| `debounceTime(300)` | Giá trị **cuối** sau 300 ms im lặng | Tìm kiếm sau khi ngừng gõ |
| `throttleTime(300)` | Thường giá trị **đầu** rồi giới hạn phát trong khoảng | Chống xử lý quá dày khi kéo/thao tác liên tục |
| `auditTime(300)` | Giá trị **cuối** vào cuối cửa sổ đang mở | Lấy mẫu trạng thái với nhịp giới hạn |
| `distinctUntilChanged` | Bỏ những giá trị **liên tiếp giống nhau** | Giảm xử lý lặp theo nội dung |
| `updateOn: 'blur'` | Control cập nhật giá trị/view-model khi rời input | Validation theo lần rời trường |
| `updateOn: 'submit'` | Control cập nhật theo submit form | Chỉ cần đánh giá khi submit |

`updateOn` là **chiến lược cập nhật của Angular Forms**, không phải RxJS operator. Debounce xử lý Observable **sau khi control đã tạo emission**. Ví dụ:

~~~ts
const username = new FormControl('', {
  nonNullable: true,
  updateOn: 'blur',
});
~~~

Khi người dùng gõ trong input rồi mới blur, control có thể chỉ đưa giá trị mới vào pipeline tại mốc blur. Thêm `debounceTime(300)` sau `valueChanges` lúc ấy thường chỉ tạo thêm độ trễ sau blur, có thể không cần.

### 4.1. Có nên dùng updateOn: 'submit' cho live search?

Thường không. Với `updateOn:'submit'`, các lần gõ chưa tạo valueChanges như mong đợi cho live search, nên `debounceTime` không có nguyên liệu để hoạt động. Hãy chọn theo **hành vi mong muốn**, không theo tên “reactive” của API.

### 4.2. Khi nào debounceTime không phù hợp?

- Một nút thanh toán cần phản hồi ngay và chỉ chấp nhận một command trong lúc bận → cân nhắc `exhaustMap`, disable button, idempotency.
- Mỗi sự kiện lưu quan trọng phải được xử lý → không dùng debounce để âm thầm bỏ lệnh; cân nhắc `concatMap`.
- Kiểm tra hợp lệ phải phản ánh ngay lỗi đồng bộ như trường bắt buộc → chạy validator đồng bộ ngay, chỉ trì hoãn phần **kiểm tra máy chủ**.

## 5. Pipeline tìm kiếm nên tạo một view-model có trạng thái

Đừng chỉ trả một `Observable<Product[]>` và tự suy đoán:

~~~ts
// Dễ gây nhầm: null, [] và lỗi có nghĩa gì?
readonly results$ = termControl.valueChanges.pipe(
  switchMap(term => http.get<Product[]>('/api/products')),
);
~~~

Một view-model rõ kiểu giúp phân biệt:

~~~ts
interface SearchItem {
  readonly id: string;
  readonly title: string;
}

type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: readonly SearchItem[] }
  | { kind: 'empty'; query: string }
  | { kind: 'error'; query: string; message: string };
~~~

- **idle:** chưa nhập đủ ký tự để tìm; không nên gọi API.
- **loading:** HTTP cho query hiện hành đang pending.
- **ready:** HTTP thành công và có dữ liệu.
- **empty:** HTTP thành công nhưng không có kết quả.
- **error:** request thất bại; cần thông điệp/retry riêng.

Mẫu này còn giữ `query` trên từng trạng thái để biết **kết quả thuộc bộ lọc nào**. Dữ liệu của request A không được dùng làm kết quả của query B nếu B đã là yêu cầu hiện hành.

## 6. Ví dụ Angular hoàn chỉnh: tìm sản phẩm khi ngừng gõ

Ta xây dựng standalone component với các tiêu chí:

1. Có `FormControl<string>` không null.
2. Chuẩn hóa term bằng `trim`, gộp khoảng trắng và chuyển về chữ thường.
3. Chỉ gọi GET khi term dài từ **2 ký tự**.
4. Khi người dùng ngừng gõ trong **300 ms**, gửi query mới nếu khác query trước.
5. Có một request khởi tạo **chỉ khi term mặc định hợp lệ**; với term rỗng thì hiển thị idle ngay.
6. Request mới sẽ hủy subscription request GET cũ.
7. Lỗi HTTP tạo `SearchVm.error` nhưng luồng vẫn nhận tìm kiếm về sau.
8. Component dùng **một `AsyncPipe`** và dọn subscription khi view bị destroy.

### 6.1. Component

~~~ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  merge,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

interface SearchItem {
  readonly id: string;
  readonly title: string;
}

type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: readonly SearchItem[] }
  | { kind: 'empty'; query: string }
  | { kind: 'error'; query: string; message: string };

function normalizeTerm(value: string): string {
  return value
    .trim()
    .replace(/\s+/g, ' ')
    .toLocaleLowerCase('vi-VN');
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-term">Tìm sản phẩm</label>
    <input
      id="product-term"
      type="search"
      autocomplete="off"
      [formControl]="termControl"
    />

    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự để tìm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ vm.query }}"...</p>
        }
        @case ('ready') {
          <p>Có {{ vm.items.length }} kết quả.</p>
          <ul>
            @for (item of vm.items; track item.id) {
              <li>{{ item.title }}</li>
            }
          </ul>
        }
        @case ('empty') {
          <p>Không có sản phẩm phù hợp.</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly termControl = new FormControl('', {
    nonNullable: true,
  });

  // Một nguồn query hiệu lực cho toàn màn hình.
  private readonly normalizedQuery$ = merge(
    // Phát giá trị khởi tạo tức thì; không chờ debounce.
    of(normalizeTerm(this.termControl.value)),

    // Những cập nhật về sau phải qua debounce.
    this.termControl.valueChanges.pipe(
      map(normalizeTerm),
      debounceTime(300),
    ),
  ).pipe(
    // Comparator có thể nhìn thấy cả query đầu tiên.
    distinctUntilChanged(),
  );

  readonly vm$ = this.normalizedQuery$.pipe(
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchVm>({ kind: 'idle' });
      }

      return this.http.get<SearchItem[]>('/api/products', {
        params: { q: query },
      }).pipe(
        map((items): SearchVm =>
          items.length === 0
            ? { kind: 'empty', query }
            : { kind: 'ready', query, items },
        ),
        catchError(() => of<SearchVm>({
          kind: 'error',
          query,
          message: 'Không thể tải dữ liệu. Hãy thử lại.',
        })),
        startWith({
          kind: 'loading' as const,
          query,
        }),
      );
    }),
    shareReplay({
      bufferSize: 1,
      refCount: true,
    }),
  );
}
~~~

Giả định ứng dụng cung cấp `provideHttpClient()` và API `GET /api/products?q=...` trả mảng `SearchItem[]`. Cú pháp template `@switch`/`@for` yêu cầu Angular tương ứng; ví dụ tập trung vào **cơ chế Reactive Forms + RxJS**.

### 6.2. Vì sao dùng merge cho giá trị khởi tạo?

`FormControl.valueChanges` **không phát giá trị ban đầu khi có subscriber**. Một cách đơn giản khác là:

~~~ts
termControl.valueChanges.pipe(
  startWith(termControl.value),
  map(normalizeTerm),
  debounceTime(300),
  distinctUntilChanged(),
);
~~~

Cách này hợp lệ nhưng **emission ban đầu cũng bị trễ 300 ms**. Trong ví dụ chính, `merge(of(initial), valueChanges.pipe(...))` phát `''` ngay để UI vào idle, còn chỉ **những thay đổi về sau** mới debounce.

`distinctUntilChanged` đặt sau `merge` giúp nó thấy cả giá trị ban đầu; nếu control khởi tạo `'angular'` và sau đó user nhập lại đúng `'angular'`, pipeline có thể nhận ra trùng giá trị hiệu lực.

### 6.3. Vì sao `catchError` nằm trong HTTP inner?

~~~ts
switchMap(query =>
  http.get<SearchItem[]>('/api/products', {
    params: { q: query },
  }).pipe(
    catchError(() => of<SearchVm>({
      kind: 'error',
      query,
      message: 'Không tải được.',
    })),
  ),
);
~~~

Một request lỗi chỉ tạo state error cho lượt ấy. **Luồng `normalizedQuery$` vẫn sống**, nên lần nhập tiếp theo lại có thể tìm kiếm.

Nếu đặt `catchError` bên ngoài `switchMap` rồi trả một `of(errorVm)` hoàn tất, toàn pipeline có thể complete sau lỗi đầu và không nhận input mới.

### 6.4. Vì sao chỉ dùng một AsyncPipe?

~~~html
@if (vm$ | async; as vm) {
  <!-- Mọi binding bên trong dùng biến vm. -->
}
~~~

`HttpClient` là nguồn cold. Hai lần gọi `vm$ | async` ở hai chỗ template có thể tạo hai subscriptions nếu pipeline không share; ở ví dụ này `shareReplay` có `refCount:true` để consumer đồng thời dùng chung upstream. Tuy vậy, **một alias duy nhất** giúp quyền sở hữu subscription dễ hiểu hơn.

### 6.5. Sơ đồ xử lý

~~~mermaid
flowchart TD
  A[FormControl term] --> B[valueChanges]
  B --> C[normalizeTerm]
  C --> D[debounceTime 300 ms]
  E[Giá trị ban đầu] --> F[merge]
  D --> F
  F --> G[distinctUntilChanged]
  G --> H{Query dài từ 2 ký tự?}
  H -->|Không| I[SearchVm idle]
  H -->|Có| J[switchMap GET]
  J --> K[loading / ready / empty / error]
  I --> L[shareReplay]
  K --> L
  L --> M[AsyncPipe]
  M --> N[Angular OnPush template]
~~~

## 7. Tập trung vào cancellation: debounce không thay switchMap

Giả sử người dùng đã nhập `'angular'`, HTTP A đang chạy. Sau đó người dùng gõ `'rxjs'`.

~~~text
T0: query hiệu lực "angular" -> GET A bắt đầu
T1: người dùng bắt đầu gõ "rxjs"
T1..T1+300ms: đang debounce query mới
T2: query hiệu lực "rxjs" -> switchMap hủy A, GET B bắt đầu
T3: GET B trả về -> UI hiển thị B
~~~

**Lưu ý tinh tế:** trong kiến trúc trên, **GET A chỉ bị unsubscribe khi query B đi qua debounce và đến `switchMap`**. Nếu A trả về trong khoảng T1–T2, UI có thể tạm hiển thị kết quả A, dù người dùng vừa sửa input. Đây không phải “A ghi đè B sau khi B đã được gửi”, vì B **chưa bắt đầu**.

### 7.1. Nếu muốn hủy request ngay lúc giá trị hiệu lực đổi?

Có thể đặt `switchMap` **trước khoảng chờ timer**, để mọi thay đổi query đã chuẩn hóa hủy công việc trước ngay, còn HTTP mới chỉ bắt đầu sau 300 ms:

~~~ts
import { of, timer } from 'rxjs';
import {
  distinctUntilChanged,
  map,
  startWith,
  switchMap,
} from 'rxjs/operators';

const state$ = termControl.valueChanges.pipe(
  startWith(termControl.value),
  map(normalizeTerm),
  distinctUntilChanged(),

  switchMap(query => {
    if (query.length < 2) {
      return of<SearchVm>({ kind: 'idle' });
    }

    return timer(300).pipe(
      switchMap(() =>
        http.get<SearchItem[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((items): SearchVm =>
            items.length === 0
              ? { kind: 'empty', query }
              : { kind: 'ready', query, items },
          ),
          catchError(() => of<SearchVm>({
            kind: 'error',
            query,
            message: 'Không tải được dữ liệu.',
          })),
          startWith({
            kind: 'loading' as const,
            query,
          }),
        ),
      ),
      startWith({
        kind: 'loading' as const,
        query,
      }),
    );
  }),
);
~~~

Đây là mẫu **rút gọn để so sánh thời điểm hủy** (giả định `termControl`, `http` và các kiểu/hàm đã khai báo, đồng thời cần import `catchError`/`timer` đúng dự án). Vì `startWith(loading)` xuất hiện cả trước timer và trong HTTP inner, mẫu này có thể phát loading hai lần; khi dùng production hãy phân biệt `debouncing` với `loading` hoặc chỉ phát trạng thái phù hợp một lần.

Ý nghĩa chính: **outer `switchMap` nhận input đã chuẩn hóa ngay**, hủy timer/GET của query cũ; HTTP query mới chỉ bắt đầu sau khoảng chờ. Mẫu này có UX khác với `debounceTime → switchMap` và cần test riêng.

### 7.2. Tránh hủy vô ích khi input chỉ thay khoảng trắng

`distinctUntilChanged` sau chuẩn hóa cho phép `'rxjs'` và `' rxjs '` được xem là cùng một query; outer `switchMap` không cần hủy/restart GET vì một thay đổi không có ý nghĩa với API.

### 7.3. Hủy client không bảo đảm server đã dừng

`switchMap` unsubscribe HTTP Observable cũ, và Angular thường hủy request phía client. Tuy nhiên server có thể đã nhận và xử lý GET. Với tìm kiếm GET, bỏ kết quả cũ thường hợp lệ. Với POST/PUT quan trọng, cần operator/idempotency theo hợp đồng ghi dữ liệu.

## 8. FormGroup.valueChanges: so sánh object theo nội dung

Khi có nhiều điều kiện tìm kiếm:

~~~ts
import { FormControl, FormGroup } from '@angular/forms';

type Category = 'all' | 'books' | 'software';

const filtersForm = new FormGroup({
  term: new FormControl('', { nonNullable: true }),
  category: new FormControl<Category>('all', {
    nonNullable: true,
  }),
});
~~~

`filtersForm.valueChanges` thường phát **object mới** cho mỗi lần thay đổi. Comparator mặc định của `distinctUntilChanged` dựa trên equality phù hợp với giá trị tham chiếu; hai object có cùng field nhưng khác tham chiếu vẫn được coi là khác.

~~~ts
// Không đủ để so sánh ý nghĩa filter:
filtersForm.valueChanges.pipe(
  distinctUntilChanged(),
);
~~~

### 8.1. Chuẩn hóa trước, rồi so sánh các field liên quan

~~~ts
interface SearchFilters {
  term: string;
  category: Category;
}

function readNormalizedFilters(): SearchFilters {
  const raw = filtersForm.getRawValue();

  return {
    term: normalizeTerm(raw.term),
    category: raw.category,
  };
}

const filters$ = filtersForm.valueChanges.pipe(
  map(() => readNormalizedFilters()),
  debounceTime(300),
  distinctUntilChanged((a, b) =>
    a.term === b.term &&
    a.category === b.category,
  ),
);
~~~

`getRawValue()` đọc cả các control bị disable, trong khi `form.value` có thể bỏ các control disabled khỏi object. Dùng cách nào phải theo **hợp đồng filter**: nếu disabled category không nên có hiệu lực, không nên tự động gửi nó trong request chỉ vì `getRawValue` lấy được.

### 8.2. Không JSON.stringify toàn FormGroup một cách máy móc

~~~ts
// Dễ lạm dụng cho object phức tạp:
distinctUntilChanged(
  (a, b) => JSON.stringify(a) === JSON.stringify(b),
);
~~~

Cách này có chi phí, phụ thuộc thứ tự property và không tạo định nghĩa equality nghiệp vụ rõ ràng. Với form lớn hoặc nested/array, hãy **project các trường có ý nghĩa** thành một kiểu nhỏ rồi so sánh tường minh. Nếu dùng cấu trúc bất biến lớn, có thể cân nhắc hàm equality phù hợp với domain.

### 8.3. Debounce toàn FormGroup có thể trì hoãn cả category

Nếu `filtersForm.valueChanges.pipe(debounceTime(300))`, đổi category cũng bị chờ 300 ms. UX có thể muốn **term debounce nhưng category áp dụng ngay**. Khi đó tách hai nguồn:

~~~ts
import { merge, map, debounceTime } from 'rxjs';

const filterEvents$ = merge(
  filtersForm.controls.term.valueChanges.pipe(
    debounceTime(300),
  ),
  filtersForm.controls.category.valueChanges,
).pipe(
  map(() => readNormalizedFilters()),
  distinctUntilChanged((a, b) =>
    a.term === b.term && a.category === b.category,
  ),
);
~~~

Nhờ `readNormalizedFilters()` đọc snapshot cả hai control tại thời điểm event, đổi category dùng category và term hiện tại, ngay cả khi term đang chờ debounce. Emission trùng sau debounce của term sẽ bị comparator bỏ.

**Với phân trang:** khi filter hiệu lực đổi, cần reset page về 1 trong cùng một transition; đừng phát filter mới rồi page reset thành hai HTTP request trung gian. Có thể dùng `scan` reducer hoặc một Signal chứa cả filter và page.

## 9. `updateOn` và async validation: kiểm tra cái gì, vào thời điểm nào?

Một form đăng ký có thể cần ba tầng:

1. **Kiểm tra đồng bộ:** required, min length, pattern; phản hồi ngay theo `updateOn`.
2. **Kiểm tra bất đồng bộ:** gọi API xem username đã tồn tại hay chưa; tránh gửi request sau mỗi ký tự.
3. **Xác nhận trên server lúc submit:** không tin client validation là kiểm soát duy nhất, vì dữ liệu và quyền truy cập có thể đổi.

Angular cho phép dùng `AsyncValidatorFn` để giữ việc kiểm tra thuộc **vòng đời validation của FormControl**, thay vì viết `valueChanges.subscribe(...)` rồi tự `setErrors` cho từng kết quả.

### 9.1. Phân biệt sync validator và async validator

~~~ts
import {
  FormControl,
  Validators,
} from '@angular/forms';

const username = new FormControl('', {
  nonNullable: true,
  validators: [
    Validators.required,
    Validators.minLength(3),
  ],
});
~~~

Lỗi `required` hoặc `minlength` được xác định **đồng bộ**, không cần HTTP, không cần debounce. Khi đồng bộ chưa hợp lệ, Angular thường **không chạy async validator** cho giá trị ấy.

Async validator nên dành cho điều kiện thực sự cần nguồn bất đồng bộ như **tên đã được dùng**, **mã voucher hợp lệ tại server** hoặc **email thuộc danh sách cấm**.

## 10. AsyncValidatorFn có debounce bằng timer và teardown đúng

Một validator kiểm tra username duy nhất cần:

- Chuẩn hóa input theo chính sách server (ví dụ trim/lowercase).
- Không gọi API nếu input không đạt điều kiện đồng bộ.
- Đợi 400 ms trước khi gửi request.
- Khi control đổi giá trị và validation mới thay thế validation cũ, Observable cũ bị unsubscribe.
- Phát đúng **một kết quả `ValidationErrors | null`** rồi complete.
- Nếu API lỗi, thể hiện lỗi kiểm tra không sẵn sàng hoặc chính sách fallback rõ; không mặc nhiên coi “tên hợp lệ” chỉ vì server không phản hồi.

### 10.1. Service kiểm tra tên

~~~ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class UsernameApi {
  private readonly http = inject(HttpClient);

  isAvailable(username: string): Observable<boolean> {
    return this.http.get<{ available: boolean }>(
      '/api/usernames/availability',
      {
        params: { username },
      },
    ).pipe(
      map(response => response.available),
    );
  }
}
~~~

Giả định backend cung cấp `GET /api/usernames/availability?username=...` trả object `{available: boolean}`. Đây chỉ là endpoint minh họa; API thực tế phải giới hạn rate, kiểm tra dữ liệu và có chính sách riêng về lộ thông tin tài khoản.

### 10.2. Validator factory

~~~ts
import {
  AbstractControl,
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';
import {
  catchError,
  map,
  of,
  switchMap,
  take,
  timer,
} from 'rxjs';

export function uniqueUsernameValidator(
  api: UsernameApi,
): AsyncValidatorFn {
  return (
    control: AbstractControl,
  ) => {
    const username = String(control.value ?? '')
      .trim()
      .toLocaleLowerCase('vi-VN');

    if (username.length < 3) {
      return of(null);
    }

    return timer(400).pipe(
      switchMap(() => api.isAvailable(username)),
      map((available): ValidationErrors | null =>
        available ? null : { usernameTaken: true },
      ),
      catchError(() => of<ValidationErrors>({
        availabilityUnavailable: true,
      })),
      take(1),
    );
  };
}
~~~

Điều cần phân biệt:

- **`timer(400)`** tạo một Observable có phát giá trị sau 400 ms, rồi hoàn tất.
- **`switchMap`** nối timer với HTTP Observable.
- **Angular Forms** là nơi đăng ký vào Observable do validator trả về. Khi control thay đổi và validation mới được chạy, Angular có thể **unsubscribe lượt async validation cũ**; teardown của timer/HTTP được thực hiện theo subscription.
- **`map`** chuyển kết quả API thành `null` nếu hợp lệ hoặc object `ValidationErrors` nếu trùng.
- **`catchError`** ở đây trả lỗi `availabilityUnavailable`: không đánh đồng lỗi mạng với “tên khả dụng”. Chính sách UI có thể cho phép thử lại.
- **`take(1)`** bảo đảm kết quả chỉ lấy emission đầu và kết thúc, hữu ích nếu nguồn service không chắc chỉ phát một lần. Với `HttpClient.get` đơn giản, request thường tự complete sau response.

Không lưu `control.value` vào một mutable biến global dùng chung giữa các lượt kiểm tra. Lời gọi validator đã chụp `username` hiện tại; nếu lượt cũ bị hủy, result của nó không được dùng để đánh giá lượt mới.

### 10.3. Tại sao không debounce một `of(control.value)`?

Một anti-pattern:

~~~ts
// Có thể không chờ đủ 400 ms như mong đợi:
return of(control.value).pipe(
  debounceTime(400),
  switchMap(username => api.isAvailable(username)),
);
~~~

`of(control.value)` **phát một lần rồi complete đồng bộ**. `debounceTime` có thể **flush giá trị pending khi source complete**, không tạo khoảng chờ như mong đợi. Dùng `timer(400)` (hoặc một nguồn delay có hợp đồng tương đương) mới biểu diễn rõ việc **chưa khởi động HTTP cho tới mốc 400 ms**.

### 10.4. Tại sao distinctUntilChanged trong validator không đủ?

~~~ts
// Không có tác dụng so sánh giữa hai lần Angular gọi validator:
return of(username).pipe(
  distinctUntilChanged(),
  switchMap(value => api.isAvailable(value)),
);
~~~

Mỗi lần Angular chạy `AsyncValidatorFn`, code trên tạo **một Observable mới với một emission**, tức là operator không có giá trị trước của lần kiểm tra khác để so sánh. Nó không thể tự nhớ rằng lần trước username cũng là `'angular'`.

Để tránh kiểm tra trùng, bạn có thể:

- Chọn `updateOn:'blur'` nếu chỉ cần kiểm tra lúc rời input.
- Chuẩn hóa và giảm event trên luồng `valueChanges` nếu bài toán chỉ là live search.
- Thiết kế cache kết quả theo tên trong service với **TTL/invalidation và quyền truy cập rõ**, nếu bài toán async validation thực sự cần cache.
- Không thay `AsyncValidatorFn` bằng một subscription dài hạn nằm ngoài Angular Forms chỉ để có comparator mà không quản lý cleanup.

## 11. Dùng async validator trong standalone component

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';

@Component({
  selector: 'app-username-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="username">Tên đăng nhập</label>
    <input
      id="username"
      [formControl]="username"
      autocomplete="username"
      aria-describedby="username-help"
    />

    <p id="username-help">
      Từ 3 ký tự; chỉ dùng chữ Latin, chữ số và dấu gạch dưới.
    </p>

    @if (username.touched || username.dirty) {
      @if (username.hasError('required')) {
        <p role="alert">Bạn cần nhập tên đăng nhập.</p>
      }
      @if (username.hasError('minlength')) {
        <p role="alert">Tên phải dài ít nhất 3 ký tự.</p>
      }
      @if (username.hasError('pattern')) {
        <p role="alert">Tên có ký tự không được chấp nhận.</p>
      }
      @if (username.pending) {
        <p role="status">Đang kiểm tra tên...</p>
      }
      @if (username.hasError('usernameTaken')) {
        <p role="alert">Tên này đã có người sử dụng.</p>
      }
      @if (username.hasError('availabilityUnavailable')) {
        <p role="alert">
          Không kiểm tra được. Hãy thử lại.
        </p>
      }
    }

    <button
      type="button"
      [disabled]="username.invalid || username.pending"
      (click)="submit()"
    >
      Tiếp tục
    </button>
  `,
})
export class UsernameFormComponent {
  private readonly api = inject(UsernameApi);

  readonly username = new FormControl('', {
    nonNullable: true,
    validators: [
      Validators.required,
      Validators.minLength(3),
      Validators.pattern(/^[a-zA-Z0-9_]+$/),
    ],
    asyncValidators: [
      uniqueUsernameValidator(this.api),
    ],
    updateOn: 'change',
  });

  submit(): void {
    this.username.markAsTouched();

    if (this.username.invalid || this.username.pending) {
      return;
    }

    // Chỉ tiếp tục bước tiếp theo; server phải tự kiểm tra lại.
  }
}
~~~

Ví dụ cố ý quy định username ASCII để regex khớp mô tả; ứng dụng hỗ trợ tên Unicode cần thống nhất validator với hợp đồng backend.

### 11.1. Trạng thái `PENDING` là gì?

Khi một giá trị vượt qua sync validators và Angular chạy async validator, control có thể chuyển sang `PENDING`. Trong lúc timer/HTTP chưa trả:

- `username.pending === true`.
- Không nên trình bày “Tên khả dụng” chỉ vì chưa có `usernameTaken`.
- Không nên cho phép submit chỉ dựa vào `!username.invalid`, vì khi pending, trạng thái chưa được xác nhận.

Với server validation quan trọng, submit handler cần có guard **`invalid || pending`**, và backend **phải kiểm tra lại** trước khi lưu.

### 11.2. Async validation không thay thế kiểm tra tại server

Ngay cả khi API trả `available: true`, tên có thể bị người khác đăng ký trước khi submit. Đó là **time-of-check/time-of-use race**. Endpoint tạo tài khoản phải kiểm tra uniqueness theo constraint giao dịch/phía dữ liệu, trả lỗi thích hợp (ví dụ `409`) nếu tên đã được sử dụng.

Không nên coi `AsyncValidatorFn` là một hình thức khóa tên hay xác nhận sở hữu.

### 11.3. Có nên cache kết quả tên khả dụng?

Cache có thể giảm request, nhưng **tính khả dụng thay đổi theo thời gian**. Nếu cache kết quả “available” quá lâu, UI có thể gợi ý sai. Nếu cần cache, định nghĩa TTL, key theo username đã chuẩn hóa và chính sách invalidation; vẫn validate lại lúc submit.

## 12. Trục thời gian một lượt async validation

Giả sử người dùng gõ:

~~~text
T0: username = "ang"
    Sync validators hợp lệ
    Angular subscribe Observable validator V1
    timer V1 bắt đầu chờ 400 ms

T0+200ms: username = "angu"
    Angular chạy validation cho giá trị mới
    V1 không còn được dùng -> unsubscribe timer V1
    Subscribe V2, timer V2 bắt đầu

T0+600ms: timer V2 phát
    HTTP GET ?username=angu bắt đầu

T0+700ms: username = "angular"
    Validation V2 bị thay thế
    Subscription HTTP cho "angu" bị hủy ở client
    Subscribe V3, timer mới bắt đầu

T0+1100ms: timer V3 phát
    HTTP GET ?username=angular bắt đầu

HTTP V3 trả {available:false}
    Validator phát {usernameTaken:true} rồi complete
    Control chuyển khỏi PENDING và mang lỗi usernameTaken
~~~

**Lưu ý:** Các mốc giả định chỉ minh họa một luồng không có gián đoạn scheduler khác. Trong test, cần dùng fake clock cho timer và `HttpTestingController` cho response; không sử dụng sleep thật và suy luận từ thứ tự ngẫu nhiên.

### 12.1. Kiểm soát hủy một lượt cũ

Với Angular async validator, **Angular Forms có trách nhiệm quản lý subscription validator** theo giá trị control. Đừng tự gọi `api.isAvailable(...).subscribe(...)` trong validator rồi trả `of(null)`: subscription HTTP ấy nằm ngoài contract trả về và không được hủy đúng cách khi control đổi.

~~~ts
// Sai: HTTP bị subscribe bên ngoài Observable mà Angular sở hữu.
function brokenValidator(
  control: AbstractControl,
) {
  api.isAvailable(control.value).subscribe(result => {
    // Tự setErrors ở thời điểm không chắc còn đúng giá trị.
  });

  return of(null);
}
~~~

Cách đúng là **trả về Observable đại diện toàn bộ công việc**, để Angular có thể subscribe và unsubscribe.

### 12.2. Xử lý lỗi API kiểm tra tên

Không nên tự động coi error HTTP là hợp lệ:

~~~ts
// Chỉ hợp lý nếu nghiệp vụ chấp nhận fail-open và đã xác định rõ:
catchError(() => of(null));
~~~

Mẫu bài này dùng:

~~~ts
catchError(() => of<ValidationErrors>({
  availabilityUnavailable: true,
}));
~~~

để thông báo kiểm tra tạm không sẵn sàng. Với sản phẩm khác, có thể cần cho phép người dùng tiếp tục và xác minh lại lúc submit; chính sách phải dựa vào domain, không phải thói quen “bắt lỗi để không crash”.

## 13. Trường hợp FormGroup cần so sánh nhiều điều kiện

Giả sử có form lọc gồm `keyword`, `category` và checkbox `inStock`.

~~~ts
type Category = 'all' | 'books' | 'software';

const searchForm = new FormGroup({
  keyword: new FormControl('', { nonNullable: true }),
  category: new FormControl<Category>('all', {
    nonNullable: true,
  }),
  inStock: new FormControl(false, { nonNullable: true }),
});
~~~

Mục tiêu là không tạo request nếu `keyword` chỉ thay khoảng trắng hoặc nếu code set lại cùng category.

~~~ts
interface FilterQuery {
  keyword: string;
  category: Category;
  inStock: boolean;
}

function normalizedFilters(): FilterQuery {
  const raw = searchForm.getRawValue();

  return {
    keyword: normalizeTerm(raw.keyword),
    category: raw.category,
    inStock: raw.inStock,
  };
}

const filters$ = searchForm.valueChanges.pipe(
  startWith(searchForm.getRawValue()),
  map(() => normalizedFilters()),
  debounceTime(250),
  distinctUntilChanged((a, b) =>
    a.keyword === b.keyword &&
    a.category === b.category &&
    a.inStock === b.inStock,
  ),
);
~~~

Mẫu này **debounce cả form**, có thể thích hợp với bộ lọc tại chỗ. Nếu category/checkbox cần phản hồi ngay, tách các nguồn và chỉ debounce `keyword.valueChanges` như mục 8.3.

### 13.1. “Object khác reference” không đồng nghĩa query khác

~~~ts
{ keyword: 'rxjs', category: 'books', inStock: true }
{ keyword: 'rxjs', category: 'books', inStock: true }
~~~

Hai object được tạo riêng biệt có thể khác tham chiếu nhưng cùng ngữ nghĩa. Comparator phải trả true khi những field quyết định API đều giống nhau.

### 13.2. Lưu ý trạng thái control disabled

`FormGroup.value` có thể không chứa các control bị disable, còn `getRawValue()` vẫn chứa chúng. Nếu disable một filter có nghĩa là không áp dụng nó vào request, cần đưa chính sách ấy vào hàm chuẩn hóa, ví dụ:

~~~ts
const category = searchForm.controls.category.disabled
  ? 'all'
  : searchForm.controls.category.value;
~~~

Không vô tình gửi filter mà UX đã disable. Và nhớ rằng `disable()`/`enable()` có thể phát `valueChanges/statusChanges` theo mặc định; comparator giúp giảm GET trùng nếu query hiệu lực vẫn như cũ.

## 14. Nút Tải lại cùng query: khác hoàn toàn với distinct value

`distinctUntilChanged` hợp lý khi mục tiêu là **“chỉ tìm khi query hiệu lực khác”**. Nhưng người dùng có thể bấm **Tải lại** để cập nhật dữ liệu server khi term vẫn là `'angular'`.

Sai:

~~~ts
// Không phát event mới nếu value vốn không đổi theo ngữ nghĩa:
refresh(): void {
  termControl.setValue(termControl.value);
}
~~~

Ngay cả khi `FormControl` phát `valueChanges` cho `setValue` cùng giá trị, `distinctUntilChanged` ở pipeline vẫn có thể loại emission. Và tự ghi cùng giá trị chỉ để làm mới gây hiểu nhầm state và command.

### 14.1. Dùng nguồn intent riêng

~~~ts
import { Subject } from 'rxjs';

const refreshClicks = new Subject<void>();

function refresh(): void {
  refreshClicks.next();
}
~~~

Sau đó cần kết hợp với query hiện tại theo chính sách rõ. Ví dụ:

~~~ts
type RequestAction =
  | { kind: 'input'; query: string }
  | { kind: 'refresh'; query: string };

interface RequestState {
  query: string;
  revision: number;
}

const requestActions$ = merge(
  termControl.valueChanges.pipe(
    map(normalizeTerm),
    debounceTime(300),
    map(query => ({ kind: 'input' as const, query })),
  ),
  refreshClicks.pipe(
    map(() => ({
      kind: 'refresh' as const,
      query: normalizeTerm(termControl.value),
    })),
  ),
);

const requestState$ = requestActions$.pipe(
  scan(
    (current: RequestState, action: RequestAction) => {
      if (
        action.kind === 'input' &&
        action.query === current.query
      ) {
        return current;
      }

      return {
        query: action.query,
        revision: current.revision + 1,
      };
    },
    { query: normalizeTerm(termControl.value), revision: 0 },
  ),
  startWith({
    query: normalizeTerm(termControl.value),
    revision: 0,
  }),
  distinctUntilChanged((a, b) => a === b),
);
~~~

Đoạn này minh họa **reducer đơn giản**; giả định đã import `map`, `merge`, `debounceTime`, `scan`, `startWith`, `distinctUntilChanged`. Khi đưa `requestState$` qua `switchMap` HTTP, mỗi refresh sẽ tăng revision dù query giống. Nếu user bấm refresh ngay sau khi vừa sửa term nhưng debounce chưa phát, handler đọc **snapshot FormControl hiện tại**; emission input tới sau với query giống sẽ là no-op, tránh GET trùng.

### 14.2. Có bảo đảm mọi lần refresh thật nhanh đều được thực hiện?

Với một `Subject`, mỗi `next` biểu diễn một event riêng; nhưng nếu downstream dùng `switchMap`, request trước có thể bị hủy khi request sau đến. Đây là **chính sách latest-only**, không phải mất event do distinct.

Nếu mọi lần refresh phải hoàn thành, ví dụ ghi nhận lệnh kiểm tra quan trọng, cần chọn operator khác (`concatMap`/`exhaustMap`) theo yêu cầu. Đừng hiểu `revision` là hàng đợi bền có bảo đảm khi mất mạng.

## 15. Kết hợp Signals và Forms interop khi nào?

Angular Signals giúp đọc **state đồng bộ hiện tại**; RxJS cung cấp điều phối thời gian và bất đồng bộ. Có thể đưa kết quả tìm kiếm từ Observable về Signal:

~~~ts
import { toSignal } from '@angular/core/rxjs-interop';

readonly vm = toSignal(this.vm$, {
  initialValue: { kind: 'idle' } as SearchVm,
});
~~~

Khi `toSignal` được tạo trong injection context, nó **subscribe ngay** vào Observable và mặc định tự dọn theo `DestroyRef` của owner. Sau đó template đọc `vm()`, component có thể dùng `computed(() => ...)` trên view-model.

**Không dùng cùng lúc `vm$ | async` và `toSignal(vm$)` một cách vô tình** nếu pipeline là cold mà chưa chia sẻ: hai consumer có thể tạo hai subscriptions/HTTP. Chọn một cơ chế trình bày theo nhu cầu.

### 15.1. FormControl.valueChanges → toSignal

~~~ts
readonly termState = toSignal(
  this.termControl.valueChanges.pipe(
    startWith(this.termControl.value),
  ),
  { initialValue: this.termControl.value },
);
~~~

Đây là state snapshot của control sau những emission mà pipeline nhận. Nếu chủ yếu cần lấy giá trị **ngay khi bấm nút**, đọc `termControl.value` trực tiếp thường đơn giản và đồng bộ hơn.

### 15.2. toObservable có thể gom các lần set Signal

Nếu thay FormControl bằng một Signal draft:

~~~ts
readonly query = signal('');
readonly query$ = toObservable(this.query);
~~~

`toObservable` dùng effect của Angular để quan sát Signal và phát vào RxJS. Các lần `set` liên tiếp có thể được **gom theo giai đoạn ổn định** và không tạo emission tương ứng với mọi lần set. Điều đó thường phù hợp khi tìm kiếm chỉ cần **trạng thái hiệu lực mới nhất**, nhưng không thay thế một `Subject`/NgRx action khi phải xử lý mọi click.

### 15.3. Đừng subscribe trong computed/effect chỉ để chạy HTTP

~~~ts
// Anti-pattern: computed phải là phép tính thuần.
readonly bad = computed(() => {
  this.http.get('/api/products', {
    params: { q: this.query() },
  }).subscribe();

  return this.query();
});
~~~

`computed` lazy/memoized, không phải owner của HTTP subscription. Dùng RxJS pipeline hoặc resource API phù hợp, có teardown và trạng thái lỗi/loading rõ.

## 16. NgRx Effects: cùng nguyên tắc giảm sự kiện trước HTTP

Trong ứng dụng có nhiều feature, thay vì component sở hữu pipeline có thể dispatch action `searchChanged` hoặc `searchSubmitted` vào NgRx Effects.

Mẫu ý tưởng:

~~~ts
// Giả định đã có Actions, CatalogActions, catalogApi và imports:
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(CatalogActions.searchChanged),
    map(action => normalizeTerm(action.term)),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(query =>
      this.catalogApi.search(query).pipe(
        map(items =>
          CatalogActions.searchSucceeded({ query, items }),
        ),
        catchError(() => of(
          CatalogActions.searchFailed({ query }),
        )),
      ),
    ),
  ),
);
~~~

Mã chỉ minh họa bố cục Effect, cần các action và class Effects thực tế. **Không luôn đặt debounce trên luồng action chung**: nếu cả `searchSubmitted`/`refreshRequested` đi qua `debounceTime`, có thể vô tình trì hoãn hoặc bỏ command. Chỉ debounce loại action **đổi từ khóa tự động**; submit/refresh có chính sách riêng.

### 16.1. NgRx Selector không thay operator hủy request

Selector/Signal tính state đầu ra; Effects/RxJS quyết định tác vụ nào bắt đầu, bị hủy hoặc xếp hàng. Việc state query cuối cùng đúng không chứng minh request cũ đã được unsubscribe.

### 16.2. Ghi log/audit nên bắt event gốc

Nếu cần audit “người dùng đã nhấn Tìm N lần”, ghi nhận sự kiện tại handler/action, **trước** những operator cố tình bỏ emission như `debounceTime`/`distinctUntilChanged`. Sau pipeline tìm kiếm, số HTTP request không nhất thiết bằng số thao tác người dùng.

## 17. Kiểm thử debounce bằng fake clock

Test RxJS timing nên điều khiển thời gian ảo, không chờ `setTimeout(1000)` thật.

Giả sử có `ProductSearchComponent` của mục 6 và provider HTTP testing:

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
~~~

### 17.1. Không gửi request trước 300 ms

~~~ts
it('chờ ngừng gõ mới gọi HTTP', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  // Term ban đầu rỗng => idle, không có GET.
  http.expectNone(req => req.url === '/api/products');

  component.termControl.setValue('a');
  tick(100);

  component.termControl.setValue('ang');

  tick(299);
  http.expectNone(req => req.url === '/api/products');

  tick(1);

  const request = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'ang',
  );

  request.flush([
    { id: 'a', title: 'Angular' },
  ]);

  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('Angular');

  http.verify();
  fixture.destroy();
}));
~~~

Đây là phép kiểm tra **ngưỡng thời gian**, không chỉ kết quả cuối: sau 299 ms từ lần gõ cuối chưa có GET; sau 300 ms mới có.

### 17.2. Trường hợp min length

~~~ts
it('không tìm kiếm nếu query ngắn hơn 2 ký tự', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  component.termControl.setValue('x');
  tick(300);

  http.expectNone(req => req.url === '/api/products');

  fixture.destroy();
}));
~~~

Lọc độ dài nằm **trong `switchMap`**, trả `idle`. Nếu trước đó có request còn pending và một query ngắn mới đi qua debounce, `switchMap` cũng unsubscribe request cũ, không chỉ “bỏ request mới”.

## 18. Test distinct với dữ liệu chuẩn hóa

~~~ts
it('không gọi GET lại khi query chỉ khác khoảng trắng/chữ hoa', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  component.termControl.setValue('Angular');
  tick(300);

  const first = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular',
  );

  first.flush([
    { id: 'p1', title: 'Angular căn bản' },
  ]);

  component.termControl.setValue(' ANGULAR  ');
  tick(300);

  http.expectNone(req => req.url === '/api/products');

  fixture.destroy();
  http.verify();
}));
~~~

Test này chứng minh **giảm query trùng theo ngữ nghĩa**, không chỉ cùng raw string. Nếu API có phân biệt hoa/thường, test cần chọn normalization phù hợp, không ép backend nhận một chuỗi đã biến đổi sai ý nghĩa.

### 18.1. Test FormGroup custom comparator

~~~ts
it('bỏ filter object mới nhưng cùng nội dung', () => {
  const values: SearchFilters[] = [
    { term: 'rxjs', category: 'books' },
    { term: 'rxjs', category: 'books' },
    { term: 'angular', category: 'books' },
  ];

  const emitted: SearchFilters[] = [];

  of(...values).pipe(
    distinctUntilChanged((a, b) =>
      a.term === b.term &&
      a.category === b.category,
    ),
  ).subscribe(value => emitted.push(value));

  expect(emitted).toEqual([
    { term: 'rxjs', category: 'books' },
    { term: 'angular', category: 'books' },
  ]);
});
~~~

Đoạn này cần import `of` và `distinctUntilChanged` trong test, và không yêu cầu Angular TestBed; nó trực tiếp kiểm tra comparator.

## 19. Test HTTP cũ bị hủy khi từ khóa mới đến

~~~ts
it('switchMap unsubscribe GET cũ sau khi query mới qua debounce', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  component.termControl.setValue('angular');
  tick(300);

  const requestA = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  // Giữ A pending.
  component.termControl.setValue('rxjs');

  tick(299);

  // Với kiến trúc debounce -> switchMap, A chưa bị hủy.
  expect(requestA.cancelled).toBe(false);

  tick(1);

  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne(req =>
    req.params.get('q') === 'rxjs',
  );

  requestB.flush([
    { id: 'r1', title: 'Học RxJS' },
  ]);

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Học RxJS');

  http.verify({ ignoreCancelled: true });
  fixture.destroy();
}));
~~~

Test này cố ý kiểm tra **thời điểm hủy** chứ không chỉ giá trị cuối. Nó phân biệt rõ hai chính sách:

- `debounceTime → switchMap`: request cũ bị hủy khi query **mới đã qua debounce**.
- `switchMap → timer → HTTP`: request cũ có thể bị hủy **ngay khi input hiệu lực đổi**.

Không nên khẳng định mọi lần gõ đều ngay lập tức hủy GET khi pipeline thực tế vẫn chờ debounce.

## 20. Test lỗi rồi tìm lại

~~~ts
it('một HTTP lỗi không làm chết luồng tìm kiếm', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  component.termControl.setValue('angular');
  tick(300);

  const failed = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  failed.flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Không thể tải dữ liệu');

  component.termControl.setValue('rxjs');
  tick(300);

  const recovered = http.expectOne(req =>
    req.params.get('q') === 'rxjs',
  );

  recovered.flush([
    { id: 'ok', title: 'RxJS căn bản' },
  ]);

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('RxJS căn bản');

  http.verify();
  fixture.destroy();
}));
~~~

Nếu đặt `catchError` ở sai cấp, lần tìm tiếp theo không được xử lý. Đó là lý do phải test chuỗi **error → new query → ready**, không chỉ test một HTTP error rồi kết thúc.

## 21. Test async validator: chưa gọi API trước timer, hủy lượt cũ

### 21.1. Test chờ 400 ms

~~~ts
import {
  FormControl,
  Validators,
} from '@angular/forms';

it('chỉ kiểm tra tên sau 400 ms', fakeAsync(() => {
  TestBed.configureTestingModule({
    providers: [
      UsernameApi,
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const api = TestBed.inject(UsernameApi);
  const http = TestBed.inject(HttpTestingController);

  const control = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(3)],
    asyncValidators: [uniqueUsernameValidator(api)],
  });

  control.setValue('angular');

  expect(control.pending).toBe(true);

  tick(399);
  http.expectNone(req =>
    req.url === '/api/usernames/availability',
  );

  tick(1);

  const request = http.expectOne(req =>
    req.url === '/api/usernames/availability' &&
    req.params.get('username') === 'angular',
  );

  request.flush({ available: false });

  expect(control.pending).toBe(false);
  expect(control.hasError('usernameTaken')).toBe(true);

  http.verify();
}));
~~~

Bài test kiểm tra **sync validators hợp lệ → PENDING → timer → HTTP → INVALID**.

### 21.2. Test hủy lượt kiểm tra cũ

~~~ts
it('đổi username hủy HTTP validation cũ', fakeAsync(() => {
  TestBed.configureTestingModule({
    providers: [
      UsernameApi,
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const api = TestBed.inject(UsernameApi);
  const http = TestBed.inject(HttpTestingController);

  const control = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(3)],
    asyncValidators: [uniqueUsernameValidator(api)],
  });

  control.setValue('angu');
  tick(400);

  const oldRequest = http.expectOne(req =>
    req.params.get('username') === 'angu',
  );

  // Trước khi oldRequest có response:
  control.setValue('angular');

  expect(oldRequest.cancelled).toBe(true);

  tick(400);

  const latest = http.expectOne(req =>
    req.params.get('username') === 'angular',
  );

  latest.flush({ available: true });

  expect(control.valid).toBe(true);
  expect(control.pending).toBe(false);

  http.verify({ ignoreCancelled: true });
}));
~~~

Ở đây không có `switchMap` trên `control.valueChanges` của người viết test: **Angular Forms tự unsubscribe Observable của async validator cũ** khi validation mới được chạy. Công việc phải được trả về dưới dạng Observable của validator để Angular sở hữu subscription.

### 21.3. Test sync invalid không gửi HTTP

~~~ts
it('không gọi async API nếu sync validator không hợp lệ', fakeAsync(() => {
  TestBed.configureTestingModule({
    providers: [
      UsernameApi,
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const api = TestBed.inject(UsernameApi);
  const http = TestBed.inject(HttpTestingController);

  const control = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(3)],
    asyncValidators: [uniqueUsernameValidator(api)],
  });

  control.setValue('ab');
  tick(500);

  expect(control.hasError('minlength')).toBe(true);
  http.expectNone(req =>
    req.url === '/api/usernames/availability',
  );

  http.verify();
}));
~~~

Đừng dùng HTTP validation thay cho những luật có thể xác định ngay, như required, min length hoặc pattern.

## 22. statusChanges và thông điệp validation: tránh giật giao diện

Ngoài `valueChanges`, FormControl còn có `statusChanges`. Một control có thể lần lượt mang `VALID`, `INVALID`, `PENDING` hoặc `DISABLED`.

~~~ts
const subscription = username.statusChanges.subscribe(status => {
  console.log('Trạng thái validation:', status);
});
~~~

### 22.1. Không suy ra mọi emission là một lần kiểm tra server

Một cập nhật control có thể tạo nhiều trạng thái và event theo thời gian. Nếu test đếm `statusChanges` rồi cho rằng mỗi event là một HTTP request, rất dễ sai.

Nên kiểm tra:

- `username.pending` trong lúc async check đang chạy.
- `username.hasError('usernameTaken')` sau HTTP kết thúc.
- `username.valid` khi không có lỗi.
- Số lượng/request params chính xác qua `HttpTestingController`.

### 22.2. Gợi ý hiển thị UX

- Không báo “Tên hợp lệ” trong lúc `pending`.
- Chỉ hiển thị lỗi cho trường đã `dirty` hoặc `touched` tùy quy ước UX.
- Tách “Tên đã có người dùng” khỏi “Không thể kiểm tra do mạng”.
- Tránh text nhấp nháy từ thông báo success/error cũ trong khoảng chờ kiểm tra mới.
- Dùng `aria-describedby`, `role="alert"`/`role="status"` phù hợp để người dùng công nghệ hỗ trợ nhận thông tin.

### 22.3. updateOn blur có thể phù hợp hơn debounce liên tục

Với một ô username ít cần phản hồi ngay mỗi ký tự, có thể cân nhắc:

~~~ts
readonly username = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.minLength(3)],
  asyncValidators: [uniqueUsernameValidator(this.api)],
  updateOn: 'blur',
});
~~~

Lúc ấy Angular thường chạy validation khi input mất focus. Nếu validator vẫn có `timer(400)`, người dùng sẽ phải chờ thêm 400 ms **sau blur**. Cần cân nhắc bỏ timer hoặc rút ngắn, tùy API rate limit và trải nghiệm mong muốn.

## 23. Vòng đời subscription và nguồn lạnh khi nhiều consumer

### 23.1. AsyncPipe tự quản lý subscription theo view

Với `vm$` trong `ProductSearchComponent`, `AsyncPipe` subscribe khi pipe được sử dụng trong view. Khi view/component bị destroy, pipe unsubscribe. Do `shareReplay({refCount:true})`, nếu không còn subscriber khác, upstream cũng có thể được dọn, bao gồm HTTP pending.

### 23.2. Subscribe thủ công phải có cleanup

~~~ts
import {
  DestroyRef,
  inject,
} from '@angular/core';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

ngOnInit(): void {
  this.someStream$.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(value => {
    this.current.set(value);
  });
}
~~~

Đây là đoạn minh họa các field/method trong component. `takeUntilDestroyed` giúp subscription dừng khi owner destroy, nhưng không thay thế `switchMap`: nó **không tự hủy request A khi query B đến trong lúc component còn sống**.

### 23.3. Không subscribe trùng trong getter hoặc mỗi lần render

~~~ts
// Anti-pattern: mỗi lần gọi có thể tạo subscription mới.
get results() {
  return this.http.get('/api/products').subscribe();
}
~~~

Subscription cần một owner và lifecycle rõ. Nếu nhiều consumer cần cùng một source, cân nhắc một view-model chung hoặc service scope phù hợp. `shareReplay` có thể giúp chia sẻ upstream, nhưng cần hiểu cache/replay/refCount và chính sách refresh dữ liệu.

### 23.4. Test destroy khi HTTP còn pending

~~~ts
it('hủy GET pending khi component bị destroy', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  component.termControl.setValue('angular');
  tick(300);

  const pending = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  fixture.destroy();

  expect(pending.cancelled).toBe(true);

  http.verify({ ignoreCancelled: true });
}));
~~~

Test chứng minh **client HTTP subscription đã được hủy**. Nó không chứng minh server chưa nhận request hoặc đã hoàn tác công việc.

## 24. Các anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Subscribe HTTP trực tiếp trong mỗi `valueChanges` callback | Nhiều request chạy song song; phải tự hủy | Dùng một pipeline `switchMap` |
| Chỉ thêm `debounceTime` mà không hủy GET cũ | Request cũ có thể về muộn | Thêm `switchMap` hoặc policy latest-only |
| Không chuẩn hóa trước `distinctUntilChanged` | `'Angular'` và `' angular '` vẫn gây hai GET | `map(normalizeTerm)` trước comparator |
| Dùng default distinct cho FormGroup object | Object mới vẫn bị coi khác | Project/comparator theo các field có ý nghĩa |
| Debounce mọi click submit và refresh | Trì hoãn hoặc nuốt command | Chỉ debounce input tự động |
| Đặt async validator như một subscription bên ngoài | Angular không sở hữu HTTP để hủy khi value đổi | Return Observable từ `AsyncValidatorFn` |
| `of(value).pipe(debounceTime(...))` trong validator | Source complete sớm, không đảm bảo delay | `timer(delay)` |
| `distinctUntilChanged` trong mỗi validator invocation | Mỗi lần chỉ có một emission, không so lịch sử | Chọn updateOn, cache có chính sách hoặc luồng valueChanges nếu phù hợp |
| Bắt lỗi thành `null` một cách vô điều kiện | Lỗi mạng bị hiểu “valid” | Error state/validation unavailable theo domain |
| Submit khi `pending` | Validator chưa xác định kết quả | Guard `invalid || pending` và validate server |
| Dùng `emitEvent:false` rồi mong valueChanges tải lại | Không có emission để trigger search | Command refresh riêng hoặc emit có chủ đích |
| Dùng cùng `vm$ | async` tại nhiều chỗ | Có thể tạo nhiều subscription cold | Một alias, share nếu cần |
| Dùng `switchMap` cho lệnh thanh toán | Client cancel không bảo đảm server chưa xử lý | Operator/command policy riêng + idempotency |
| Mong request A bị hủy ngay khi gõ B, dù B đang debounce | Sai hiểu thứ tự operator | Test đúng thời điểm hoặc chuyển switchMap lên trước timer |
| Chỉ test response cuối, không test request count | Lọt lỗi duplicate GET | `expectOne`/`expectNone` + cancellation |
| Dùng sleep thật trong test | Chậm và flaky | `fakeAsync`, `tick`, HTTP testing |
| Đọc `FormGroup.value` mà quên disabled controls | Query thiếu/mập mờ filter | Chọn `value`/`getRawValue` có chủ đích |
| Coi validation ở client là bảo đảm duy nhất | Có race/bypass | Server phải xác thực lại |

## 25. Checklist thiết kế một form phản ứng có debounce

Trước khi coi tính năng tìm kiếm/kiểm tra hoàn tất, hãy trả lời:

1. **Giá trị đầu vào đến từ đâu?** `FormControl`, `FormGroup` hay Signal?
2. **Khi nào control phát event?** `updateOn` nào được chọn?
3. **Giá trị được chuẩn hóa ra sao?** Trim, khoảng trắng, chữ hoa, Unicode và hợp đồng API?
4. **Cần chờ bao lâu?** Khoảng debounce có lý do UX/chi phí?
5. **Có phải bỏ emission trùng không?** So sánh primitive hay object theo field?
6. **Nút submit/refresh có cần chạy dù query không đổi không?** Nếu có, tách event khỏi state.
7. **HTTP GET cũ bị hủy khi nào?** Sau debounce hay ngay khi input hiệu lực đổi?
8. **Một request lỗi có làm luồng chính complete không?** `catchError` có nằm trong inner?
9. **Có state idle/loading/empty/error rõ không?** Không nhầm lỗi với empty.
10. **Có sync validators chạy trước async không?** Không gửi HTTP cho input chắc chắn sai.
11. **AsyncValidatorFn có Observable hữu hạn trả `ValidationErrors|null` không?** Không subscribe bên ngoài.
12. **Lúc control đổi, validator cũ có được unsubscribe không?** Test HTTP cancellation.
13. **Submit có chặn `PENDING` không?** Không khẳng định đã hợp lệ quá sớm.
14. **Server có xác thực lại lúc ghi không?** Tránh race và bypass client.
15. **Ai quản lý subscription?** AsyncPipe, toSignal, service hay manual + takeUntilDestroyed?
16. **Test có điều khiển thời gian và request không?** Không dùng sleep thật.
17. **Có test duplicate input, network error, destroy không?** Không chỉ happy path.
18. **Nếu có nhiều filter/page, trạng thái truy vấn có nhất quán không?** Đổi filter cần reset page theo một transition.

### 25.1. Bộ test tối thiểu gợi ý

| Test | Điều cần chứng minh |
| --- | --- |
| Query ban đầu rỗng | Idle, không HTTP |
| Gõ nhanh | Không request trước khoảng debounce |
| Sau 300 ms | Một GET cho query cuối |
| Chuẩn hóa term | Không GET lại với cùng ngữ nghĩa |
| Đổi query khi A pending | A bị hủy khi query mới đến switchMap |
| API lỗi | Có error state và query tiếp vẫn chạy |
| View destroy | HTTP pending bị unsubscribe |
| Sync validator invalid | Không gọi API kiểm tra |
| Async validator PENDING | Timer trước HTTP, trạng thái đúng |
| Async validator đổi giá trị | Request cũ bị cancel |
| Async validator API lỗi | Trả validation error/chính sách rõ |
| Refresh cùng query | Command tạo request mới nếu chính sách yêu cầu |
| FormGroup object | Comparator theo field, không theo reference |

## 26. Bài tập tự luyện

**Bài 1 — Dự đoán emission.** Người dùng gõ `a` tại t=0 ms, `an` tại t=120 ms, `ang` tại t=240 ms. Với `debounceTime(300)` và không có input mới, thời điểm nào phát giá trị? Nếu nhập tiếp `angu` tại t=450 ms thì điều gì đổi?

**Bài 2 — Trùng về ngữ nghĩa.** Một API tìm kiếm không phân biệt chữ hoa và khoảng trắng đầu/cuối. Viết pipeline để `'Angular'`, `' angular '`, `'ANGULAR'` chỉ gây GET một lần khi các giá trị tới ở những lượt đã qua debounce. Giải thích vai trò của `map` trước `distinctUntilChanged`.

**Bài 3 — FormGroup.** Một form gồm `term`, `category`, `inStock`. Viết comparator không dùng `JSON.stringify`. Thảo luận hệ quả nếu category đang disabled mà code dùng `getRawValue()`.

**Bài 4 — Timing cancellation.** GET A đang pending. User sửa term sang B nhưng B chưa qua debounce. Trong pipeline `debounceTime → switchMap`, A đã bị unsubscribe chưa? Nếu muốn hủy ngay, nên đổi kiến trúc operator thế nào?

**Bài 5 — Validator bất đồng bộ.** Viết `AsyncValidatorFn` kiểm tra email còn khả dụng: sync `Validators.email` trước; async timer 400 ms, HTTP GET và return `{emailTaken:true}` hoặc `null`. Phân biệt lỗi mạng với email trùng.

**Bài 6 — Bẫy `of().pipe(debounceTime())`.** Giải thích vì sao dùng một `of(control.value)` rồi debounce trong một lần gọi validator có thể không chờ như mong đợi. Viết lại với `timer`.

**Bài 7 — Duplicate trong validator.** Giải thích vì sao `distinctUntilChanged` nằm trong mỗi Observable được validator trả về không nhớ giá trị giữa các lần Angular gọi validator. Nêu ít nhất hai chiến lược hạn chế kiểm tra trùng hợp lý.

**Bài 8 — Refresh.** Người dùng tìm `rxjs`, HTTP thành công. Người dùng bấm Làm mới hai lần mà input không đổi. Vì sao không nên gọi `setValue('rxjs')` để mô hình event? Hãy thiết kế Subject/action refresh riêng.

**Bài 9 — Error recovery.** HTTP đầu trả 503; người dùng sửa term mới rồi chờ debounce. Viết test bảo đảm luồng vẫn gửi GET mới, và chỉ lỗi của request cũ không được gán cho query mới.

**Bài 10 — Kiểm thử lifecycle.** Tạo component có `vm$ | async`, bật HTTP pending rồi destroy fixture. Kiểm tra `TestRequest.cancelled`; kết luận điều này nói gì và **không** nói gì về server.

**Bài 11 — FormControl updateOn.** So sánh `'change'`, `'blur'`, `'submit'` cho màn hình tìm kiếm và form đăng ký. Khi chọn `'blur'`, có nên giữ thêm 500 ms timer cho async validator không?

**Bài 12 — Thiết kế thực tế.** Màn hình có filter term, category và page. Term cần debounce, category/page cần áp dụng ngay, đổi filter phải reset page1, refresh cùng params vẫn gửi HTTP. Hãy đề xuất state/query reducer và giải thích vì sao không nên ghép ba subscription gọi HTTP độc lập.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Nếu ký tự cuối là `ang` tại 240 ms, phát ở **540 ms**. Nếu `angu` xuất hiện ở 450 ms, lịch cũ bị thay, phát `angu` vào **750 ms** nếu không có input mới.
2. `valueChanges.pipe(map(v => v.trim().toLocaleLowerCase('vi-VN')), debounceTime(300), distinctUntilChanged(), switchMap(...))`. Chuẩn hóa quyết định equality theo hợp đồng API.
3. So sánh từng field `term/category/inStock`. `getRawValue` bao gồm disabled control, nên chỉ dùng nó nếu những giá trị disabled vẫn có ý nghĩa trong query.
4. A thường chỉ bị unsubscribe khi B đã qua debounce và đến `switchMap`. Để hủy sớm, đặt outer `switchMap` ngay sau nguồn query đã chuẩn hóa, delay việc tạo GET bằng `timer(300)` ở inner.
5. Đồng bộ từ chối email sai trước; validator async return `timer(400).pipe(switchMap(() => api.check(...)), map(available => available ? null : {emailTaken:true}), catchError(...), take(1))`. Lỗi mạng có thể là `checkUnavailable`, không mặc nhiên email trùng.
6. `of` complete ngay và `debounceTime` có thể phát giá trị pending khi source complete. `timer(400).pipe(switchMap(...))` thể hiện delay chính xác hơn.
7. Mỗi Observable từ AsyncValidatorFn có riêng lịch sử emission. Giảm check bằng `updateOn:'blur'` hoặc cache có TTL/invalidation và xác nhận server khi submit; không kỳ vọng một distinct trong một invocation nhớ lần trước.
8. Refresh là event không đồng nhất với state query. Dùng `Subject<void>`/NgRx action rồi kết hợp snapshot term tại thời điểm click; operator concurrency quyết định hủy/xếp hàng.
9. `catchError` ở inner HTTP, response lỗi thành state error; sau query mới `switchMap` tải lại. Test `HttpTestingController` nên kiểm soát cả params và cancel.
10. `cancelled===true` chứng minh Angular client đã unsubscribe HTTP. Không chứng minh backend chưa nhận/hủy/hoàn tác xử lý.
11. `change` phù hợp live search; `blur` phù hợp kiểm tra khi rời trường; `submit` phù hợp form chỉ cần đánh giá lúc gửi. Timer thêm sau blur làm tăng độ trễ, cần xác định yêu cầu UX.
12. Term debounce riêng, category/page/refresh tạo action trực tiếp; dùng reducer `scan` hoặc Signal query duy nhất để reset page1 cùng lúc đổi filter; `switchMap` tạo một HTTP pipeline; refresh không bị `distinctUntilChanged` loại vì là một action riêng.

</details>

## Ghi nhớ

- **`debounceTime` giảm tần suất xử lý sau khoảng yên lặng; `distinctUntilChanged` bỏ giá trị liên tiếp giống nhau.** Đây là hai mục tiêu khác nhau.
- **Chuẩn hóa trước so sánh** nếu “giống nhau” là giống theo ý nghĩa API, không phải raw string.
- **`FormGroup.valueChanges` thường phát object mới**, nên cần comparator theo các field quan trọng.
- **`switchMap` quyết định hủy HTTP GET cũ**; nếu đặt sau debounce, thời điểm hủy cũng diễn ra sau debounce.
- **`AsyncValidatorFn` phải trả Observable hữu hạn**, để Angular quản lý subscription và hủy lượt kiểm tra cũ khi control đổi. Dùng `timer` để chờ, không trông cậy vào `debounceTime` của một `of(...)` hoàn tất ngay.
- **Lỗi sync khác lỗi async.** Client validation giúp UX nhưng server phải kiểm tra lại khi ghi dữ liệu.
- **Refresh là command**, không phải đổi lại cùng một value. Đừng để `distinctUntilChanged` làm mất event có ý nghĩa.
- **Dọn subscription theo owner:** `AsyncPipe`/`toSignal` hoặc `takeUntilDestroyed`; dùng `HttpTestingController` để kiểm chứng cancellation và tránh GET trùng.
- **Viết test kiểm tra thời điểm:** trước/sau debounce, khi request A pending, khi B đến, lúc lỗi và khi view bị hủy.

Một pipeline Reactive Forms đáng tin không chỉ **“gõ ít request hơn”**. Nó phải làm rõ **giá trị nào được coi là khác, khi nào HTTP được bắt đầu, luồng cũ bị hủy lúc nào và kết quả nào được phép cập nhật UI**. Tách đúng state và event, chọn operator theo thời gian và kiểm thử các mốc ấy sẽ giúp ứng dụng Angular dễ dự đoán hơn.
