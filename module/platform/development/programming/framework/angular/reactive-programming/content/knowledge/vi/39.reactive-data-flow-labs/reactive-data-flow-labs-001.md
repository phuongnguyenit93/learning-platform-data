# Xây dựng tìm kiếm có debounce và hủy yêu cầu cũ

Trong **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu không còn cần thiết và kiểm thử trạng thái sau mỗi sự kiện. Ở chương **Thực hành tổng hợp**, bài lab này xây dựng **một ô tìm kiếm dữ liệu thực tế** với `FormControl`, `debounceTime`, `distinctUntilChanged`, `switchMap`, `HttpClient` và một view model có kiểu rõ ràng.

Khi người dùng gõ liên tiếp “an”, “ang”, “angular”, ứng dụng không nên gửi GET cho mỗi phím. Khi một yêu cầu cũ vẫn đang chờ mà truy vấn mới đã đủ điều kiện tìm kiếm, kết quả cũ không được ghi đè kết quả mới. Khi người dùng rời màn hình, subscription thuộc màn hình phải được dọn. Khi API lỗi, ô tìm kiếm phải tiếp tục hoạt động để người dùng sửa từ khóa và thử lại. **Bốn yêu cầu này liên quan nhưng không đồng nghĩa**: debounce điều chỉnh tần suất phát, `switchMap` điều chỉnh inner subscription, cơ chế render giữ trạng thái nhất quán, còn `AsyncPipe` hoặc `toSignal` quản lý consumer lifetime.

> **Mục tiêu:** Đến cuối bài, bạn có một luồng tìm kiếm **có thể chạy thử và kiểm tra bằng test**, chứ không chỉ một đoạn `valueChanges.pipe(debounceTime(...))` chưa xử lý lỗi, loading hay vòng đời.

Các ví dụ giả định Angular hỗ trợ **standalone components** và cú pháp template `@if`/`@switch`, RxJS 7, và một API đọc dữ liệu. Đây là kiến trúc mẫu, **không** là tuyên bố về phiên bản/cấu hình dự án riêng của bạn; khi áp dụng cần đối chiếu Angular, RxJS, chính sách auth và backend thực tế.

## 1. Kết quả học tập và tiêu chí hoàn thành

Sau bài này, bạn có thể:

1. Giải thích vì sao `FormControl.valueChanges` kết hợp `debounceTime(300)` giúp giảm số truy vấn trung gian.
2. Phân biệt **chuẩn hóa từ khóa**, **lọc lặp bằng `distinctUntilChanged`**, **độ dài tối thiểu** và **thời điểm gọi API**.
3. Dùng `switchMap` để chỉ theo dõi **GET phù hợp với query mới nhất đã được luồng chấp nhận**.
4. Giải thích vì sao `unsubscribe`/`TestRequest.cancelled` chỉ chứng minh **phía client ngừng theo dõi**, không chứng minh backend rollback.
5. Tạo `SearchVm` có các trạng thái **hint, loading, success, error** và xử lý riêng trường hợp kết quả rỗng.
6. Bắt HTTP error **bên trong `switchMap`**, để một lỗi không làm chết luồng nhập.
7. Dùng **`AsyncPipe`** hoặc **`toSignal`** làm consumer có owner, tránh `subscribe()` thủ công chỉ để gán field.
8. Kiểm thử thời gian bằng `fakeAsync/tick`, request hủy bằng `HttpTestingController` và subscription timeline bằng `TestScheduler.run`.
9. Phân biệt hai chính sách: **debounce trước khi hủy GET cũ** và **hủy GET ngay khi input thô thay đổi, nhưng chờ debounce mới gửi GET mới**.
10. Bổ sung **Refresh**, route changes, pagination hoặc cache mà không đánh mất contract request identity/lifecycle.
11. Nhận diện khi `switchMap` **không phù hợp**: Save/POST/PATCH là các command phải bảo toàn mọi yêu cầu.
12. Lập bảng đo request count, cancellation và UI state trong cùng một kịch bản, rồi tự đối chiếu bằng bài tập.

**Đầu ra của lab:** source types/API, một component baseline cố ý sai, một component sửa đúng, các test có thể tái hiện, một biến thể hủy ngay, bài tập cùng lời giải và checklist nghiệm thu.

## 2. Bài toán sản phẩm và hợp đồng tìm kiếm

Giả sử một màn hình tìm kiếm **khóa học**. Người dùng nhập từ khóa, ứng dụng gọi:

```http
GET /api/courses?term=angular
Accept: application/json
```

API giả định trả về mảng courses có `id`, `title` và `level`. Mỗi GET là **read-only**, không tạo nghiệp vụ ghi. Nếu người dùng đã chuyển từ “ang” sang “angular”, kết quả “ang” không còn là đáp án cần hiển thị của màn hình hiện tại.

### 2.1. Quy tắc nghiệp vụ cho bài lab

| Mã | Yêu cầu | Kết quả mong đợi |
| --- | --- | --- |
| R1 | Chuẩn hóa khoảng trắng đầu/cuối và khoảng trắng lặp | `'  angular   rxjs  '` thành `'angular rxjs'`. |
| R2 | Chỉ tìm với từ khóa có **ít nhất 2 ký tự** | Chuỗi rỗng/`'a'` hiển thị hướng dẫn; không GET. |
| R3 | Chờ người dùng ngừng gõ **300 ms** | Không tạo GET cho các từ khóa trung gian trong cùng đợt gõ nhanh. |
| R4 | Bỏ emissions từ khóa trùng sau chuẩn hóa | `'angular '` và `'angular'` không tạo hai GET liên tiếp. |
| R5 | Khi query mới đủ điều kiện tới `switchMap`, hủy GET cũ | Kết quả query cũ không phát ra qua consumer đó. |
| R6 | Hiển thị rõ hint/loading/success/error | Không trộn HTTP 503 với “0 kết quả”. |
| R7 | Lỗi một GET không làm vô hiệu ô tìm kiếm | Query mới vẫn gọi API sau lỗi. |
| R8 | Đóng component hủy subscription thuộc view | GET active bị unsubscribe khi view owner destroy. |
| R9 | Không tạo GET trùng do nhiều consumers vô ý | Một read model boundary/consumer hoặc sharing có chủ đích. |
| R10 | Từ khóa tiếng Việt được giữ nguyên ký tự Unicode | Không xóa dấu/viết thường nếu không có yêu cầu từ backend. |

**Phạm vi:** Đây là client-side search có latest-only GET; không có lưu offline, thanh toán, thay đổi dữ liệu hay durable command queue. API trả dữ liệu không đáng tin tuyệt đối về schema: cần runtime validation ở ứng dụng production nếu backend contract yêu cầu.

### 2.2. Dữ liệu cố định để tự kiểm thử

```ts
// course.models.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'beginner' | 'intermediate' | 'advanced';
}

export const angularCourse: Course = {
  id: 'course-101',
  title: 'Angular Reactive Programming',
  level: 'intermediate'
};

export const legacyCourse: Course = {
  id: 'course-009',
  title: 'Angular cơ bản (kết quả cũ)',
  level: 'beginner'
};
```

### 2.3. Hai mốc thời gian quan trọng

**Mốc input:** Khi người dùng thật sự nhập một giá trị mới trong `FormControl`. **Mốc search:** Khi giá trị đã vượt qua `debounceTime`/`distinctUntilChanged` và được chuyển tới `switchMap`.

Trong **phiên bản chính của lab**, `switchMap` nhận **search intent sau debounce**. Vì vậy việc người dùng bắt đầu gõ query mới **không đồng nghĩa** GET cũ bị hủy ngay lập tức. Mục 14 trình bày biến thể yêu cầu hủy ngay khi raw input đổi.

## 3. Chuỗi sự kiện mẫu để tái hiện race

Chúng ta dùng **virtual time** với quy ước:

```text
t=0 ms     User nhập "an".
t=100 ms   User nhập "ang" (chưa có GET vì debounce 300 ms).
t=400 ms   "ang" ổn định 300 ms → subscribe GET A /api/courses?term=ang.
t=420 ms   User nhập "angular".
t=720 ms   "angular" ổn định 300 ms → unsubscribe GET A,
           subscribe GET B /api/courses?term=angular.
t=730 ms   Test flush GET B thành công.
t=740 ms   Test muốn mô phỏng GET A về muộn.
           Với pipeline cải tiến, A đã bị hủy phía client,
           vì thế không flush A đã canceled.
```

### 3.1. Bảng expected behavior

| Checkpoint | Search intent được chấp nhận | GET A | GET B | UI |
| --- | --- | --- | --- | --- |
| t0 | Chưa có | Không có | Không có | Hint/khởi tạo. |
| t100 | Chưa có | Không có | Không có | Hint/đang chờ debounce theo thiết kế. |
| t400 | `ang` | Pending | Chưa có | Loading `ang`. |
| t420 | Vẫn là `ang` | Pending | Chưa có | Có thể vẫn loading `ang`. |
| t720 | `angular` | **Canceled ở client** | Pending | Loading `angular`. |
| t730 | `angular` | Canceled | Success | Hiện kết quả `angular`. |
| t740 | `angular` | Canceled | Done | Không bị ghi đè bởi `ang`. |

Vì hai từ khóa đều hợp lệ, bài kiểm thử sẽ phải nhìn thấy **hai GET attempts**, trong đó A được tạo ở t400 rồi bị hủy ở t720, B hoàn tất ở t730. Riêng đợt gõ `'an' → 'ang'` chỉ tạo **một GET**, không tạo request cho `'an'`.

### 3.2. Điều chúng ta không suy ra từ timeline

- Hủy HTTP phía Angular không xác nhận backend đã ngừng xử lý request A.
- `debounceTime` không bảo đảm user dừng gõ “đúng 300 ms ngoài thực tế”; đó là timer policy của Observable.
- Một response B nhanh không chứng minh request A đã không tiêu thụ tài nguyên trước khi bị hủy.
- Kết quả đúng ở DOM cuối **chưa đủ**; test còn cần kiểm tra subscription của A, lỗi và teardown.

## 4. Chuẩn bị Angular standalone và API service

### 4.1. Cấu hình HTTP ở bootstrap

Ví dụ ứng dụng standalone có thể cung cấp `HttpClient` như sau:

```ts
// app.config.ts — fragment trong cấu hình thực tế của ứng dụng.
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient()
  ]
};
```

Nếu ứng dụng đã cấu hình routing, hydration, interceptors hoặc zone/change detection providers, **giữ chúng nguyên vẹn**; fragment trên chỉ cho biết dependency cần thiết cho bài lab. Trong test, `provideHttpClientTesting()` được khai báo **sau** `provideHttpClient()`.

### 4.2. Xây API service có kiểu trả về rõ

```ts
// course-search.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient, HttpParams
} from '@angular/common/http';
import { Observable } from 'rxjs';
import { Course } from './course.models';

@Injectable({ providedIn: 'root' })
export class CourseSearchApi {
  private readonly http = inject(HttpClient);

  search(term: string): Observable<readonly Course[]> {
    const params = new HttpParams().set('term', term);
    return this.http.get<readonly Course[]>(
      '/api/courses',
      { params }
    );
  }
}
```

API service **chỉ định nghĩa** cách tạo cold HTTP Observable; không tự subscribe, không lưu state kết quả và không tự quyết định debounce. View/facade chịu trách nhiệm **khi nào cần GET** và **khi nào kết quả không còn hợp lệ**. Khi dùng nhiều views độc lập, cần đưa concurrency boundary về đúng scope.

### 4.3. Hàm chuẩn hóa từ khóa — thuần, dễ test

```ts
// normalize-term.ts
export function normalizeTerm(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ');
}

export function isSearchableTerm(term: string): boolean {
  return term.length >= 2;
}
```

**Giải thích:** `trim` bỏ khoảng trắng đầu/cuối; `replace(/\s+/g,' ')` gom nhóm whitespace thành một space. `term.length` tính **UTF-16 code units**, không phải số grapheme clusters nhìn thấy; nếu yêu cầu “ít nhất 2 ký tự người dùng cảm nhận” với emoji/chữ ghép, cần một quy tắc đếm Unicode khác. Trong lab với từ khóa phổ biến `ang/angular`, đây là điều kiện đơn giản được công bố rõ. Không tự loại bỏ dấu tiếng Việt; backend nên đảm nhiệm search normalization theo contract.

### 4.4. Các file mẫu được mô tả trong bài

| Vai trò | File minh họa |
| --- | --- |
| Kiểu dữ liệu | `course.models.ts` |
| Chuẩn hóa input | `normalize-term.ts` |
| API GET | `course-search.api.ts` |
| Phiên bản cố ý sai | `bad-search.component.ts` |
| Phiên bản sau cải tiến | `course-search.component.ts` |
| Test component | `course-search.component.spec.ts` |
| Test operator RxJS | `search-operators.spec.ts` |

Đây là **tên file minh họa trong nội dung học**, không phải các file đã được tạo trên workspace. Chỉ tệp Markdown bài học đang được ghi trong nhiệm vụ hiện tại.

## 5. Anti-pattern khởi đầu: subscribe lồng nhau và ghi đè state

Trước cải tiến, một component có thể subscribe `valueChanges`, rồi subscribe HTTP bên trong:

```ts
// bad-search.component.ts — VÍ DỤ CỐ Ý CÓ LỖI.
import {
  Component, OnDestroy, OnInit, inject
} from '@angular/core';
import {
  FormControl, ReactiveFormsModule
} from '@angular/forms';
import { Subscription } from 'rxjs';
import { Course } from './course.models';
import { CourseSearchApi } from './course-search.api';

@Component({
  standalone: true,
  selector: 'app-bad-search',
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="searchControl" />
    <p>{{ loading ? 'Đang tìm' : 'Đã xong' }}</p>
    @for (course of courses; track course.id) {
      <p>{{ course.title }}</p>
    }
  `
})
export class BadSearchComponent implements OnInit, OnDestroy {
  private readonly api = inject(CourseSearchApi);
  private readonly subscriptions = new Subscription();

  readonly searchControl = new FormControl('', {
    nonNullable: true
  });
  courses: readonly Course[] = [];
  loading = false;
  error = '';

  ngOnInit(): void {
    this.subscriptions.add(
      this.searchControl.valueChanges.subscribe(raw => {
        const term = raw.trim();
        if (term.length < 2) return;

        this.loading = true;

        // Lỗi: HTTP subscription nằm ngoài collection.
        this.api.search(term).subscribe({
          next: courses => {
            this.courses = courses;
            this.loading = false;
          },
          error: () => {
            this.error = 'Tìm kiếm thất bại';
            this.loading = false;
          }
        });
      })
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }
}
```

### 5.1. Điều gì sai?

1. `valueChanges` phát theo mỗi lần thay đổi FormControl, tạo GET quá nhiều.
2. GET `'ang'` có thể hoàn thành sau GET `'angular'`; callback cũ **ghi đè `courses`**.
3. `ngOnDestroy` chỉ unsubscribe FormControl subscription; **không** hủy HTTP subscriptions được tạo trong callback.
4. `loading` là boolean chung: request A có thể set `false` trong lúc B vẫn đang chờ.
5. `error` và `courses` có thể cùng chứa dữ liệu cũ, không có state machine rõ.
6. Không có cách truy vết outcome theo query; component không biết result thuộc input nào.

### 5.2. Tại sao thêm `debounceTime` thôi chưa đủ?

```ts
// VẪN CHƯA ĐỦ nếu mỗi emission tạo một HTTP subscribe mới.
this.searchControl.valueChanges.pipe(
  debounceTime(300)
).subscribe(term => {
  this.api.search(term).subscribe(result => {
    this.courses = result;
  });
});
```

Đoạn này giảm tần suất **outer emissions**, nhưng các GET ở nhiều đợt nhập cách nhau trên 300 ms vẫn có thể overlap và phát ngược thứ tự. Cần dùng **higher-order mapping operator** phù hợp: `switchMap` cho latest-only, kèm consumer lifecycle rõ.

### 5.3. Tại sao thêm `takeUntilDestroyed` ngoài cùng vẫn chưa giải quyết race?

`takeUntilDestroyed` giải quyết **subscription của owner khi component bị hủy**. Nó không quyết định GET A hay B là kết quả được phép hiển thị khi component **vẫn sống**. Ta cần kết hợp cancellation theo query ở `switchMap` với teardown của `AsyncPipe/toSignal`.

## 6. Thiết kế view model bằng discriminated union

Thay vì ba biến mutable `loading`, `error` và `courses` độc lập, ta tạo một **view model** mà mỗi trạng thái có dữ liệu đúng nghĩa.

```ts
// search.vm.ts
import { Course } from './course.models';

export type SearchVm =
  | {
      readonly kind: 'hint';
      readonly query: string;
      readonly message: string;
    }
  | {
      readonly kind: 'loading';
      readonly query: string;
    }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };
```

### 6.1. Bốn trạng thái và quy tắc chuyển

| Event | Trạng thái mới | Ý nghĩa |
| --- | --- | --- |
| Query chuẩn hóa ngắn hơn 2 ký tự | `hint` | Không cần gọi API; UI hướng dẫn nhập tiếp. |
| Query hợp lệ được chấp nhận | `loading` | Bắt đầu một GET tương ứng với query đó. |
| GET hiện hành thành công | `success` | Hiển thị mảng, kể cả mảng rỗng. |
| GET hiện hành lỗi | `error` | Hiển thị lỗi và vẫn chờ query tiếp theo. |
| Query mới đến trong khi GET cũ active | `loading` query mới | GET cũ bị unsubscribe; không phát result cũ qua pipeline. |

### 6.2. Empty success không phải error

`{kind:'success', courses:[]}` nghĩa là server đã trả 200 nhưng không có kết quả. `{kind:'error', message:'...'}` nghĩa là không lấy được dữ liệu đáng tin. Hai trường hợp cần UI và telemetry khác nhau.

### 6.3. Tại sao có `query` trong từng state?

Nếu UI hiển thị một kết quả khi ô input đã thay đổi nhưng chưa vượt debounce, người dùng cần biết danh sách đang thuộc **query nào**. `query` cho phép gắn nhãn `“Kết quả cho: ang”`, hoặc dùng một guard bổ sung nếu policy không cho hiển thị dữ liệu cũ trong lúc gõ. Nếu state không gắn query, test rất khó phân biệt result đúng nhưng thuộc input cũ.

### 6.4. Không cần writable `resultCount`

Trong `success`, số khóa học là `vm.courses.length`. Nếu dùng Signals, tính bằng `computed`; không tạo một biến writable mới rồi phải đồng bộ thủ công sau mỗi HTTP response.

## 7. Xây source Observable của từ khóa

Tầng đầu tiên nhận **input người dùng**, chuẩn hóa, debounce và loại các giá trị lặp trước khi tạo GET.

### 7.1. Source từ `FormControl`

```ts
// Fragment trong class component có searchControl.
import {
  debounceTime, distinctUntilChanged,
  map, merge, of
} from 'rxjs';
import { normalizeTerm } from './normalize-term';

private readonly term$ = merge(
  // Initial term phát ngay khi view model có subscriber.
  of(this.searchControl.value),
  // Chỉ những thay đổi do FormControl phát mới debounce.
  this.searchControl.valueChanges.pipe(
    debounceTime(300)
  )
).pipe(
  map(normalizeTerm),
  distinctUntilChanged()
);
```

Ở đây `merge(of(initial), valueChanges.pipe(debounceTime(300)))` là một quyết định UX: **nếu ô tìm kiếm có giá trị ban đầu**, ta tải nó ngay thay vì chờ 300 ms; còn các lần người dùng gõ được debounce. Nếu ô bắt đầu rỗng, initial term chỉ tạo trạng thái `hint`.

### 7.2. Đặt `map(normalizeTerm)` trước `distinctUntilChanged`

Giả sử user nhập:

```text
"angular"  -> normalize: "angular"
"angular " -> normalize: "angular"
" angular" -> normalize: "angular"
```

Nếu so sánh **raw strings trước chuẩn hóa**, ba input có thể bị coi khác nhau và gửi GET trùng. Khi chuẩn hóa trước, `distinctUntilChanged` loại emissions có nội dung tìm kiếm thực tế không đổi.

### 7.3. Debounce không phải throttle

- `debounceTime(300)`: chỉ phát **giá trị mới nhất** nếu đã im lặng 300 ms.
- `throttleTime(300)`: có thể phát một giá trị sớm rồi bỏ các giá trị kế tiếp trong khoảng khóa; không có cùng nghĩa “chờ user gõ xong”.
- `auditTime(300)`: phát giá trị mới nhất theo cửa sổ thời gian xác định; có thể phát giữa lúc user vẫn đang gõ.
- `sampleTime(300)`: lấy mẫu theo nhịp thời gian, không phải theo khoảng im lặng từ input cuối.

Với ô tìm kiếm gợi ý kiểu **“chờ người dùng ngừng nhập”**, `debounceTime` là lựa chọn tự nhiên. Còn một autocomplete cần phản hồi liên tục/leading-edge có thể có policy khác, phải được ghi rõ.

### 7.4. Hai vị trí có thể đặt `distinctUntilChanged`

```ts
// Phương án A: chuẩn hóa, distinct rồi debounce.
const termA$ = searchControl.valueChanges.pipe(
  map(normalizeTerm),
  distinctUntilChanged(),
  debounceTime(300)
);

// Phương án B: debounce rồi chuẩn hóa, distinct.
const termB$ = searchControl.valueChanges.pipe(
  debounceTime(300),
  map(normalizeTerm),
  distinctUntilChanged()
);
```

Cả hai đều có thể đáp ứng search, nhưng **thời điểm phát** có thể khác khi có nhiều raw events nhưng nội dung sau chuẩn hóa vẫn giống nhau. Ở A, các events bị `distinctUntilChanged` loại **không reset timer** của `debounceTime`; ở B, mọi raw events vẫn reset timer, rồi mới loại giá trị trùng. Lab chính dùng **B** và ghi nhận rõ semantics đó. Không coi hai chuỗi operators luôn hoán đổi tự do.

### 7.5. Không tự phát search một cách imperative ở mỗi click

```ts
// Không nên vừa có reactive search trên valueChanges
// vừa có một subscribe thứ hai trong DOM input handler.
onInput(): void {
  this.api.search(this.searchControl.value).subscribe();
}
```

Nếu template đã dùng `[formControl]`, hãy để `valueChanges` là nguồn query intent. Tạo request ở cả handler và RxJS pipeline có thể nhân đôi GET và làm cancellation khó theo dõi.

## 8. Xây phiên bản hoàn chỉnh: `CourseSearchComponent`

### 8.1. Component standalone với `AsyncPipe`

```ts
// course-search.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import {
  FormControl, ReactiveFormsModule
} from '@angular/forms';
import {
  Observable, catchError, debounceTime,
  distinctUntilChanged, map, merge, of,
  shareReplay, startWith, switchMap
} from 'rxjs';
import { CourseSearchApi } from './course-search.api';
import {
  normalizeTerm, isSearchableTerm
} from './normalize-term';
import { SearchVm } from './search.vm';

@Component({
  standalone: true,
  selector: 'app-course-search',
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Tìm kiếm khóa học">
      <label for="course-search-input">Từ khóa</label>
      <input
        id="course-search-input"
        type="search"
        autocomplete="off"
        [formControl]="searchControl"
      />

      @if (vm$ | async; as vm) {
        <p data-testid="state">{{ vm.kind }}</p>

        @switch (vm.kind) {
          @case ('hint') {
            <p data-testid="hint">{{ vm.message }}</p>
          }
          @case ('loading') {
            <p role="status">
              Đang tìm: {{ vm.query }}
            </p>
          }
          @case ('error') {
            <p role="alert" data-testid="error">
              {{ vm.message }}
            </p>
          }
          @case ('success') {
            <p data-testid="query">
              Kết quả cho: {{ vm.query }}
            </p>
            @if (vm.courses.length === 0) {
              <p data-testid="empty">Không có kết quả</p>
            } @else {
              <ul>
                @for (course of vm.courses; track course.id) {
                  <li data-testid="course">
                    {{ course.title }}
                  </li>
                }
              </ul>
            }
          }
        }
      }
    </section>
  `
})
export class CourseSearchComponent {
  private readonly api = inject(CourseSearchApi);

  readonly searchControl = new FormControl('', {
    nonNullable: true
  });

  private readonly term$ = merge(
    of(this.searchControl.value),
    this.searchControl.valueChanges.pipe(
      debounceTime(300)
    )
  ).pipe(
    map(normalizeTerm),
    distinctUntilChanged()
  );

  readonly vm$: Observable<SearchVm> = this.term$.pipe(
    switchMap(term => {
      if (!isSearchableTerm(term)) {
        return of<SearchVm>({
          kind: 'hint',
          query: term,
          message: 'Nhập ít nhất 2 ký tự để tìm kiếm'
        });
      }

      return this.api.search(term).pipe(
        map((courses): SearchVm => ({
          kind: 'success',
          query: term,
          courses
        })),
        catchError(() => of<SearchVm>({
          kind: 'error',
          query: term,
          message: 'Không thể tải kết quả, hãy thử từ khóa khác'
        })),
        startWith<SearchVm>({
          kind: 'loading',
          query: term
        })
      );
    }),
    // Hữu ích khi một component/facade thực sự có nhiều consumers.
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

### 8.2. Đọc pipeline từ trên xuống

1. `FormControl` nắm **giá trị input hiện hành**.
2. `merge` phát initial value ngay và các changes sau debounce.
3. `normalizeTerm` chuẩn hóa đầu vào.
4. `distinctUntilChanged` bỏ các từ khóa trùng sau chuẩn hóa.
5. `switchMap` nhận term mới, unsubscribe mọi inner GET cũ rồi xử lý term hiện hành.
6. Với term ngắn, trả `hint` **mà không tạo HTTP**.
7. Với term hợp lệ, `startWith(loading)` phát trạng thái đang tải đồng bộ khi inner được subscribe.
8. Thành công map sang `success`; lỗi map sang `error` **bên trong inner**.
9. `AsyncPipe` là consumer duy nhất của `vm$` trong template, tự subscribe/unsubscribe theo vòng đời view.

**Đặc điểm quan trọng:** `shareReplay` đặt cuối có thể chia sẻ một `vm$` instance giữa các consumers, nhưng trong template hiện tại chỉ có một `AsyncPipe`. Đây không phải cache bền qua reload và không thay chính sách invalidation/authentication. Có thể bỏ `shareReplay` nếu không có nhu cầu sharing.

### 8.3. Hủy request khi xóa từ khóa

Khi user thay `'angular'` thành `''`, sau debounce 300 ms, term rỗng tới `switchMap`: inner GET cũ bị unsubscribe và `hint` được phát. Trong **khoảng debounce**, GET cũ vẫn có thể active và phát result. Nếu yêu cầu là **xóa ô tìm kiếm ⇒ hủy GET và clear UI ngay**, chọn biến thể `switchMap` trên raw input ở mục 14 thay vì giả định pipeline hiện tại làm như vậy ngay lập tức.

### 8.4. Lỗi API không giết input stream

Vì `catchError` ở **inside `api.search(term).pipe`**, nếu GET `ang` lỗi, view model phát `error`; khi user nhập `angular` và qua debounce, outer `term$` vẫn còn subscription để bắt đầu GET mới. Nếu `catchError` được đặt **sau toàn bộ `switchMap`** và trả một `of(errorVm)` hữu hạn, toàn pipeline có thể complete sau lỗi đầu, khiến các input tiếp theo không còn được xử lý.

### 8.5. Một lưu ý về initial query

`merge(of(this.searchControl.value), ...changes)` đảm bảo initial value của control phát ngay **khi có subscriber**, không nhất thiết lúc class được tạo. Với giá trị mặc định `''`, nhánh `hint` phát ngay. Nếu control được prefill bằng `'angular'`, GET sẽ bắt đầu ngay khi view consumer subscribe — đây là một chính sách có chủ đích của ví dụ; nếu sản phẩm muốn prefilled value cũng chờ debounce, phải đổi source.

## 9. Vòng đời rõ: `AsyncPipe`, `toSignal` và imperative subscription

### 9.1. Tại sao template chỉ dùng một `AsyncPipe`?

```html
@if (vm$ | async; as vm) {
  <p>{{ vm.kind }}</p>
  @if (vm.kind === 'success') {
    <p>{{ vm.courses.length }} khóa học</p>
  }
}
```

Một `AsyncPipe` subscribe `vm$`; mọi chỗ trong khối dùng cùng local `vm`. Nếu viết hai expressions `(vm$ | async)` riêng trên cold source không có sharing, có thể tạo hai subscriptions/GET. `shareReplay` được dùng có chủ đích vẫn nên có test request count.

### 9.2. Có cần `ngOnDestroy` trong `CourseSearchComponent` không?

Không cần cho pipeline này: `AsyncPipe` sở hữu subscription tới `vm$` và sẽ dọn khi view bị destroy. Khi đó outer term stream và active inner GET cũng được teardown, nếu **không còn consumer khác** giữ source sống.

### 9.3. Khi nào dùng `toSignal` thay `AsyncPipe`?

Khi component/feature đã dùng Signals, cần `computed` hoặc muốn template đọc giá trị bằng `vm()`, `toSignal` là lựa chọn. Nó tạo subscription trong injection context, cần một owner `DestroyRef` phù hợp và khởi tạo một lần; mục 17 triển khai chi tiết.

### 9.4. `takeUntilDestroyed` phù hợp với side effect thật

Nếu có một subscription **để gọi API imperative bên ngoài template**, như đồng bộ document title hoặc event bridge, dùng:

```ts
// Fragment trong component đã inject DestroyRef.
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

startAuditSideEffect(): void {
  auditEvents$.pipe(
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(event => {
    // Side effect có owner rõ.
  });
}
```

`auditEvents$` là dependency minh họa cần khai báo trong class thực. Không dùng imperative `subscribe` chỉ để gán `courses` khi đã có `AsyncPipe/toSignal`. Khi method có thể được gọi nhiều lần, cần chặn tạo duplicate subscriptions; `takeUntilDestroyed` không tự bảo đảm chỉ subscribe một lần.

### 9.5. Client cancellation không bằng backend rollback

Trong Angular, unsubscribe một `HttpClient` Observable thường hủy/abort phía client ở transport tương ứng, nhưng server có thể đã xử lý một phần hoặc toàn bộ request. Đối với **GET read-only**, bỏ kết quả lỗi thời là hợp lý. Đối với Save/POST/PATCH **must-preserve commands**, không áp `switchMap` mà không có contract cho phép bỏ command/ACK.

## 10. Chuẩn bị unit test Angular với `HttpTestingController`

Mỗi test cần tạo instance component mới, HTTP testing backend mới và bắt request đúng `term`. Ta điều khiển mọi response với `flush` để tránh race ngẫu nhiên do mạng.

### 10.1. Một test suite hoàn chỉnh

```ts
// course-search.component.spec.ts
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { CourseSearchComponent } from './course-search.component';
import {
  angularCourse, legacyCourse
} from './course.models';

describe('CourseSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('shows hint initially and does not send an empty search', () => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);

    fixture.detectChanges(); // AsyncPipe bắt đầu subscribe.
    const host: HTMLElement = fixture.nativeElement;

    expect(host.querySelector('[data-testid="state"]')
      ?.textContent?.trim()).toBe('hint');
    expect(host.querySelector('[data-testid="hint"]')
      ?.textContent).toContain('Nhập ít nhất 2 ký tự');
    http.expectNone(req => req.url === '/api/courses');

    fixture.destroy();
    http.verify();
  });

  it('debounces quick input and searches only the stabilized term',
    fakeAsync(() => {
      const fixture = TestBed.createComponent(CourseSearchComponent);
      const http = TestBed.inject(HttpTestingController);
      fixture.detectChanges();

      fixture.componentInstance.searchControl.setValue('an'); // t0
      tick(100);
      fixture.componentInstance.searchControl.setValue('ang'); // t100

      tick(299); // t399: chưa hết debounce của "ang".
      http.expectNone(req => req.url === '/api/courses');

      tick(1); // t400: phát "ang".
      const request = http.expectOne(req =>
        req.method === 'GET' &&
        req.url === '/api/courses' &&
        req.params.get('term') === 'ang'
      );

      fixture.detectChanges();
      expect(fixture.nativeElement
        .querySelector('[data-testid="state"]')
        ?.textContent?.trim()).toBe('loading');

      request.flush([legacyCourse]);
      fixture.detectChanges();
      expect(fixture.nativeElement
        .querySelector('[data-testid="course"]')
        ?.textContent).toContain('Angular cơ bản');

      fixture.destroy();
      http.verify();
    })
  );

  it('cancels old GET when a newer stabilized term arrives',
    fakeAsync(() => {
      const fixture = TestBed.createComponent(CourseSearchComponent);
      const http = TestBed.inject(HttpTestingController);
      fixture.detectChanges();

      fixture.componentInstance.searchControl.setValue('ang');
      tick(300); // Tạo GET A.
      const oldRequest = http.expectOne(req =>
        req.method === 'GET' &&
        req.params.get('term') === 'ang'
      );
      expect(oldRequest.cancelled).toBeFalse();

      fixture.componentInstance.searchControl.setValue('angular');
      tick(299); // Chưa vượt debounce mới.
      expect(oldRequest.cancelled).toBeFalse();
      http.expectNone(req =>
        req.url === '/api/courses' &&
        req.params.get('term') === 'angular'
      );

      tick(1); // B tới switchMap, A bị unsubscribe.
      expect(oldRequest.cancelled).toBeTrue();
      const newRequest = http.expectOne(req =>
        req.method === 'GET' &&
        req.url === '/api/courses' &&
        req.params.get('term') === 'angular'
      );

      newRequest.flush([angularCourse]);
      fixture.detectChanges();
      const host: HTMLElement = fixture.nativeElement;
      expect(host.querySelector('[data-testid="query"]')
        ?.textContent).toContain('angular');
      expect(host.querySelectorAll('[data-testid="course"]')
        .length).toBe(1);
      expect(host.textContent).toContain('Angular Reactive Programming');
      expect(host.textContent)
        .not.toContain('Angular cơ bản (kết quả cũ)');

      fixture.destroy();
      http.verify({ ignoreCancelled: true });
    })
  );
});
```

**Cách đọc ba tests:**

- Test 1 chứng minh input rỗng không tạo request và UI hiện hint.
- Test 2 chứng minh user nhập liên tiếp **chỉ tạo GET cho từ khóa đã ổn định** sau 300 ms.
- Test 3 chứng minh request A **thực sự đang active khi B đến** và bị unsubscribe khi B vượt debounce; UI chỉ hiển thị response B.

### 10.2. Vì sao không `flush` request A đã hủy?

`HttpTestingController` tạo `TestRequest` mock. Sau khi `oldRequest.cancelled===true`, **không nên `oldRequest.flush(...)`** để chứng minh response server cũ, vì consumer phía client đã unsubscribe. Thay vào đó:

1. Giữ A pending cho tới khi B tới.
2. Assert A bị canceled ở client.
3. Assert GET B được tạo đúng params.
4. `flush` B và assert DOM đúng B.
5. Nếu cần bảo vệ state khỏi result cũ **từ nguồn khác** (cache/websocket/NgRx action), viết riêng test request identity guard ở tầng reducer/facade.

### 10.3. `http.verify()` không thay thế assertions về cancellation

Sau `http.expectOne(...)`, request đó đã được **match** và không còn trong danh sách unmatched của controller. `http.verify()` chỉ kiểm tra các requests còn unmatched theo cách hoạt động của testing backend, nên không tự chứng minh tất cả requests đã complete/cancel. Cần giữ `TestRequest` reference và assert `cancelled`/`flush` ở đúng mốc.

### 10.4. Vì sao phải có `fixture.detectChanges()` trong tests này?

`AsyncPipe` được tạo khi view render. `fixture.detectChanges()` kích hoạt lần render đầu để subscribe `vm$`. Sau `flush`, `fixture.detectChanges()` giúp assert **DOM đúng khi change detection được kích hoạt**. Nếu muốn kiểm tra Angular tự schedule render nhờ `AsyncPipe` trong cấu hình test hiện hành, có thể dùng `await fixture.whenStable()` và assert DOM **không ép render thủ công sau notification**; đó là một hợp đồng bổ sung khác.

## 11. Kiểm thử lỗi, dữ liệu rỗng và phục hồi sau lỗi

Một search component đúng phải xử lý ba outcomes khác nhau: **success có kết quả**, **success rỗng**, **HTTP error**.

### 11.1. HTTP 503 phải hiện error chứ không phải empty

Đặt các `it` sau trong cùng `describe`/`beforeEach` của mục 10:

```ts
it('shows error on 503 and searches again after user changes term',
  fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.searchControl.setValue('ang');
    tick(300);
    const failed = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'ang'
    );
    failed.flush('Service unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    fixture.detectChanges();
    const host: HTMLElement = fixture.nativeElement;
    expect(host.querySelector('[data-testid="state"]')
      ?.textContent?.trim()).toBe('error');
    expect(host.querySelector('[data-testid="error"]')
      ?.textContent).toContain('Không thể tải kết quả');
    expect(host.querySelector('[data-testid="empty"]')).toBeNull();

    // Outer term$ vẫn sống sau khi inner API trả error.
    fixture.componentInstance.searchControl.setValue('angular');
    tick(300);
    const recovered = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );
    recovered.flush([angularCourse]);
    fixture.detectChanges();

    expect(host.querySelector('[data-testid="state"]')
      ?.textContent?.trim()).toBe('success');
    expect(host.textContent).toContain('Angular Reactive Programming');

    fixture.destroy();
    http.verify();
  })
);
```

### 11.2. Success rỗng phải hiển thị “Không có kết quả”

```ts
it('distinguishes successful empty result from HTTP error',
  fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.searchControl.setValue('zzzz');
    tick(300);
    http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'zzzz'
    ).flush([]);

    fixture.detectChanges();
    const host: HTMLElement = fixture.nativeElement;
    expect(host.querySelector('[data-testid="state"]')
      ?.textContent?.trim()).toBe('success');
    expect(host.querySelector('[data-testid="empty"]')
      ?.textContent).toContain('Không có kết quả');
    expect(host.querySelector('[data-testid="error"]')).toBeNull();

    fixture.destroy();
    http.verify();
  })
);
```

**Không** bắt lỗi bằng `catchError(() => of([]))` rồi luôn map thành success. Hành vi đó sẽ khiến người dùng thấy “không có kết quả” ngay cả khi backend đang ngừng hoạt động.

### 11.3. Error race: A lỗi sau B bắt đầu

Nếu GET A đã bị unsubscribe khi B tới `switchMap`, error hoặc success phát từ inner A **không được đi vào consumer hiện hành**. Với `HttpTestingController`, không cần cố `flush` A đã canceled. Nếu backend/cache phát stale action từ một nhánh độc lập, cần `requestId`/query-key guard ở tầng state model.

### 11.4. Thông báo lỗi không nên lộ backend internals

UI chỉ hiển thị một message thân thiện. Nếu muốn logging, dùng diagnostics có quyền truy cập phù hợp; không hiển thị stack trace, token, raw URL hoặc query riêng tư từ `HttpErrorResponse` lên trang. Error boundary nên giúp người dùng sửa query hoặc Retry đúng ngữ cảnh.

## 12. Kiểm thử từ khóa ngắn, khoảng trắng và query trùng

### 12.1. Hàm chuẩn hóa thuần

```ts
// normalize-term.spec.ts
import {
  normalizeTerm, isSearchableTerm
} from './normalize-term';

describe('normalizeTerm', () => {
  it('trims and collapses whitespace without deleting Vietnamese marks', () => {
    expect(normalizeTerm('  angular   rxjs  '))
      .toBe('angular rxjs');
    expect(normalizeTerm('  lập   trình  '))
      .toBe('lập trình');
    expect(normalizeTerm('')).toBe('');
  });

  it('applies the published minimum length rule', () => {
    expect(isSearchableTerm('')).toBeFalse();
    expect(isSearchableTerm('a')).toBeFalse();
    expect(isSearchableTerm('an')).toBeTrue();
  });
});
```

### 12.2. Input một ký tự không được tạo GET

```ts
// Thêm vào describe('CourseSearchComponent') có TestBed setup.
it('keeps hint and does not send HTTP for short terms',
  fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.searchControl.setValue('a');
    tick(300);
    fixture.detectChanges();

    http.expectNone(req => req.url === '/api/courses');
    expect(fixture.nativeElement
      .querySelector('[data-testid="state"]')
      ?.textContent?.trim()).toBe('hint');

    fixture.destroy();
    http.verify();
  })
);
```

### 12.3. Hai chuỗi khác nhau nhưng cùng query normalized

```ts
it('does not repeat GET for equivalent normalized query',
  fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.searchControl.setValue('  angular  ');
    tick(300);
    const first = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );
    first.flush([angularCourse]);

    fixture.componentInstance.searchControl.setValue('angular ');
    tick(300);
    http.expectNone(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );

    fixture.destroy();
    http.verify();
  })
);
```

Ở ví dụ trên, `distinctUntilChanged` hoạt động **sau `normalizeTerm`**. Nó chỉ bỏ emission nếu giá trị query normalized giống emission trước trong cùng subscription. Nó không phải HTTP cache, không giúp tránh GET khi view bị destroy rồi được tạo lại, và có thể ảnh hưởng tính năng Retry/Refresh nếu ta coi chúng như cùng một event “query changed”.

## 13. Kiểm thử destroy khi một GET vẫn đang chờ

Test tìm kiếm không thể chỉ kiểm tra GET A được hủy do query B. **Destroy component** là một cancellation trigger độc lập.

### 13.1. Giữ GET pending, rồi destroy

```ts
it('unsubscribes active GET when component is destroyed',
  fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.searchControl.setValue('angular');
    tick(300);
    const pending = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );
    expect(pending.cancelled).toBeFalse();

    fixture.destroy();
    expect(pending.cancelled).toBeTrue();

    http.verify({ ignoreCancelled: true });
  })
);
```

**Điểm quyết định:** `pending` phải **thật sự active trước `fixture.destroy()`**. Nếu đã `flush` rồi mới destroy, test chỉ chứng minh rằng một request đã complete không còn active — không kiểm thử chính sách teardown.

### 13.2. Dừng stream trong thời gian đang chờ debounce

Nếu component bị destroy trước mốc 300 ms, `AsyncPipe` unsubscribe `term$`, nên timer `debounceTime` gắn với source consumer cũng được hủy; không được tạo một GET mới sau destroy.

```ts
it('does not issue delayed GET after destroy during debounce',
  fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.searchControl.setValue('angular');
    tick(150);
    fixture.destroy();
    tick(500);

    http.expectNone(req => req.url === '/api/courses');
    http.verify();
  })
);
```

### 13.3. Owner bên ngoài component có thể đổi semantics

Nếu `vm$` được chuyển vào một **root service** với một consumer còn sống ngoài view, destroy component không nhất thiết hủy GET. Cần chọn rõ owner: component-scoped facade cho search chỉ phục vụ view, feature/root coordinator nếu dữ liệu được chủ động chia sẻ. Test phải kiểm tra **lifetime được hứa**, không áp giả định cleanup view lên root service.

### 13.4. Test không đo backend rollback

`TestRequest.cancelled===true` chỉ cho biết HTTP test backend quan sát unsubscribe ở client side. Nó không chứng minh server đã ngừng/rollback, cũng không đo request có đi qua network thật hay không. Ở search GET read-only, điều ta muốn xác nhận là **consumer không nhận result cũ**.

## 14. Biến thể nâng cao: hủy GET ngay khi input thô đổi

Pipeline chính có dạng:

```ts
searchControl.valueChanges.pipe(
  debounceTime(300),
  switchMap(term => api.search(term))
);
```

Nghĩa là B chỉ tới `switchMap` sau 300 ms. Nếu A trả response **trong khoảng đợi B qua debounce**, kết quả A vẫn có thể được hiển thị. Có hai chính sách sản phẩm:

- **Policy P1 — Debounced latest-only:** chỉ thay request khi B đã ổn định; cho phép A hoàn tất trong khi chờ, có nhãn query rõ. Đây là pipeline chính.
- **Policy P2 — Immediate cancel + delayed new request:** raw B xuất hiện là hủy A ngay; GET B chỉ bắt đầu sau khi input không đổi 300 ms. Phù hợp khi UI tuyệt đối không được show result của query cũ sau khi người dùng đã thay input.

Không có chính sách nào “đúng mọi trường hợp”; cần làm rõ **khi nào data cũ được phép hiển thị**.

### 14.1. Vẽ khác biệt ở cùng timeline

```text
Time:             t300             t420             t720
                    │                │                │
GET A starts ───────┤                │                │
Raw query B arrives ─────────────────►│                │
Query B stabilized ──────────────────────────────────►│

P1: debounce → switchMap
GET A             subscribe ────────────────────── cancel at t720
GET B                                             subscribe at t720

P2: raw input → switchMap → timer
GET A             subscribe ───────── cancel at t420
Timer B                                start ───────── complete t720
GET B                                             subscribe at t720
```

Với P2, **UI có thể chuyển ngay sang loading B tại t420**, dù GET B chưa được gửi tới t720. Cần làm rõ accessibility/UX: “đang chờ người dùng ngừng gõ” và “đang chờ server” là hai giai đoạn khác nhau. Nếu muốn khác nhau, thêm `kind:'debouncing'` vào union.

### 14.2. Code đầy đủ cho P2

```ts
// immediate-cancel-search.component.ts — phương án thay thế.
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import {
  FormControl, ReactiveFormsModule
} from '@angular/forms';
import {
  Observable, catchError, distinctUntilChanged,
  map, merge, of, startWith, switchMap, timer
} from 'rxjs';
import { Course } from './course.models';
import { CourseSearchApi } from './course-search.api';
import {
  isSearchableTerm, normalizeTerm
} from './normalize-term';
import { SearchVm } from './search.vm';

type SearchIntent =
  | { readonly source: 'initial'; readonly term: string }
  | { readonly source: 'typed'; readonly term: string };

@Component({
  standalone: true,
  selector: 'app-immediate-cancel-search',
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Tìm khóa học
      <input [formControl]="searchControl" />
    </label>
    @if (vm$ | async; as vm) {
      <p data-testid="state">{{ vm.kind }}</p>
      @if (vm.kind === 'success') {
        @for (course of vm.courses; track course.id) {
          <p data-testid="course">{{ course.title }}</p>
        }
      }
    }
  `
})
export class ImmediateCancelSearchComponent {
  private readonly api = inject(CourseSearchApi);

  readonly searchControl = new FormControl('', {
    nonNullable: true
  });

  private readonly intents$ = merge(
    of<SearchIntent>({
      source: 'initial',
      term: normalizeTerm(this.searchControl.value)
    }),
    this.searchControl.valueChanges.pipe(
      map((raw): SearchIntent => ({
        source: 'typed',
        term: normalizeTerm(raw)
      }))
    )
  ).pipe(
    distinctUntilChanged((a, b) => a.term === b.term)
  );

  readonly vm$: Observable<SearchVm> = this.intents$.pipe(
    switchMap(({ source, term }): Observable<SearchVm> => {
      if (!isSearchableTerm(term)) {
        return of<SearchVm>({
          kind: 'hint',
          query: term,
          message: 'Nhập ít nhất 2 ký tự'
        });
      }

      // Initial prefilled value có thể tải ngay.
      // Input người dùng mới sẽ chờ timer 300 ms.
      const request$: Observable<readonly Course[]> =
        source === 'initial'
          ? this.api.search(term)
          : timer(300).pipe(
              switchMap(() => this.api.search(term))
            );

      return request$.pipe(
        map((courses): SearchVm => ({
          kind: 'success', query: term, courses
        })),
        catchError(() => of<SearchVm>({
          kind: 'error',
          query: term,
          message: 'Không thể tải kết quả'
        })),
        startWith<SearchVm>({
          kind: 'loading',
          query: term
        })
      );
    })
  );
}
```

**Đọc thiết kế P2:** `intents$` phát mỗi raw input đã chuẩn hóa và khác term trước ngay lúc `setValue`. Outer `switchMap` unsubscribe toàn bộ inner của A, **kể cả GET đang active hoặc timer đang đợi**. Inner mới phát loading B ngay, sau 300 ms mới subscribe GET B. Initial term hợp lệ có branch gọi GET ngay, không chờ timer. Không có HTTP cho term ngắn.

### 14.3. Test khác biệt đúng thời điểm hủy

```ts
// immediate-cancel-search.component.spec.ts
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ImmediateCancelSearchComponent
} from './immediate-cancel-search.component';
import { angularCourse } from './course.models';

describe('ImmediateCancelSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ImmediateCancelSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('cancels A immediately, but delays GET B', fakeAsync(() => {
    const fixture = TestBed.createComponent(
      ImmediateCancelSearchComponent
    );
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.searchControl.setValue('ang');
    tick(300);
    const oldRequest = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'ang'
    );
    expect(oldRequest.cancelled).toBeFalse();

    // Không tick: intent B vừa đến là A phải bị hủy.
    fixture.componentInstance.searchControl.setValue('angular');
    expect(oldRequest.cancelled).toBeTrue();
    http.expectNone(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );

    tick(299);
    http.expectNone(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );
    tick(1);
    const newRequest = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );
    newRequest.flush([angularCourse]);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Angular Reactive Programming');
    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  }));
});
```

### 14.4. Một đánh đổi với input bị sửa nhưng normalized term không đổi

`distinctUntilChanged((a,b)=>a.term===b.term)` ngăn request bị hủy khi người dùng chỉ thay khoảng trắng nhưng query normalized không đổi. Nếu sản phẩm yêu cầu **mỗi raw keystroke** đều reset timer dù normalized term giống nhau, cần đổi comparator/đặt distinct ở chỗ khác và test lại. Không vô tình tuyên bố cả hai policies là cùng một thiết kế.

### 14.5. Test user xóa input khi đang chờ GET

Với P2, `searchControl.setValue('')` làm outer `switchMap` unsubscribe GET cũ **ngay**, đồng thời phát `hint`. Với P1, hành vi đó xảy ra **sau** debounce. Hãy viết test cho yêu cầu thật của UI, đặc biệt nếu search hiển thị thông tin liên quan quyền truy cập/customer/tenant.

## 15. Test toán tử thuần bằng `TestScheduler.run`

Unit test Angular chứng minh HTTP và DOM; `TestScheduler` giúp chứng minh **thứ tự emissions/subscriptions** mà không cần Angular TestBed.

### 15.1. Marble mô phỏng `switchMap` hủy GET A

```ts
// search-operators.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('search concurrency policy', () => {
  it('unsubscribes obsolete A when B arrives', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const input$ = hot('-a--b------|', {
        a: 'ang',
        b: 'angular'
      });
      const slowA$ = cold('------x|', { x: 'old' });
      const fastB$ = cold('--x|', { x: 'new' });

      const result$ = input$.pipe(
        switchMap(term =>
          term === 'ang' ? slowA$ : fastB$
        )
      );

      expectObservable(result$).toBe(
        '------b----|',
        { b: 'new' }
      );
      expectSubscriptions(slowA$.subscriptions)
        .toBe('-^--!');     // A t1..t4 (cancel khi B tới).
      expectSubscriptions(fastB$.subscriptions)
        .toBe('----^--!');  // B t4..t7.
    });
  });
});
```

**Đếm frame:** input A tại frame 1, B tại frame 4. A dự kiến next ở frame 7 nhưng đã unsubscribe frame 4. B next frame 6, complete frame 7. Outer input complete frame 11, vì vậy output complete frame 11. `expectSubscriptions` cho biết nguyên nhân mất A là **unsubscribe khi B tới**, không phải backend không có kết quả.

### 15.2. Marble kiểm tra `debounceTime`

```ts
// Thêm vào describe('search concurrency policy').
import { debounceTime } from 'rxjs';

it('debounce emits only the latest value after quiet time', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    // a tại t0; b tại t2; nguồn complete t9.
    const typed$ = hot('a-b------|', {
      a: 'an',
      b: 'ang'
    });

    const stable$ = typed$.pipe(
      debounceTime(3, scheduler)
    );

    // b được phát ở t5, sau 3 frames im lặng.
    expectObservable(stable$).toBe(
      '-----b---|',
      { b: 'ang' }
    );
  });
});
```

Trong `TestScheduler.run`, một `'-'` biểu diễn một frame ảo của ví dụ; `debounceTime(3,scheduler)` là 3 frames, không cần chờ 3 milliseconds thật ngoài test. Để tránh mơ hồ khi một input đến đúng frame timer của input trước, test cố ý cho B tới **trước** deadline của A.

### 15.3. Test `distinctUntilChanged` sau normalization

```ts
import {
  distinctUntilChanged, map
} from 'rxjs';
import { normalizeTerm } from './normalize-term';

it('does not emit equivalent normalized terms twice', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const raw$ = hot('-a-b-c---|', {
      a: ' angular ',
      b: 'angular',
      c: 'rxjs'
    });
    const terms$ = raw$.pipe(
      map(normalizeTerm),
      distinctUntilChanged()
    );

    expectObservable(terms$).toBe(
      '-a---c---|',
      { a: 'angular', c: 'rxjs' }
    );
  });
});
```

### 15.4. Kiểm thử hủy do consumer destroy khác hủy do query B

```ts
it('unsubscribes GET when the outer consumer ends', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const query$ = hot('-a---------|', { a: 'ang' });
    const get$ = cold('------x|', { x: 'old' });

    const result$ = query$.pipe(
      switchMap(() => get$)
    );

    // Unsubscribe consumer ở frame 4, trước GET next frame 7.
    expectObservable(result$, '^---!').toBe('----');
    expectSubscriptions(get$.subscriptions).toBe('-^--!');
  });
});
```

Test này mô phỏng `AsyncPipe`/`toSignal` cleanup khi owner destroy, dù **không có input B**. Đó là cancellation boundary thứ hai của hệ thống tìm kiếm.

### 15.5. Không trộn `TestScheduler.run` và `fakeAsync/tick` vào một clock

`TestScheduler.run` quản lý virtual-time operators. `fakeAsync/tick` quản lý fake async tasks trong Angular test zone. Dù cùng phục vụ test timing, **không mặc định mọi scheduler/timer nằm chung một queue**. Hãy dùng TestScheduler cho **operator semantics** và fakeAsync/HttpTestingController cho **component + HTTP + DOM**; chỉ tích hợp khi đã hiểu và kiểm soát scheduler của từng nguồn.

## 16. Retry hoặc Refresh: cùng từ khóa nhưng là yêu cầu mới

`distinctUntilChanged` bảo vệ khỏi input trùng, nhưng có một đánh đổi: nếu GET `angular` lỗi và người dùng bấm **Thử lại** mà giá trị FormControl vẫn là `angular`, `valueChanges` không có emission mới (hoặc distinct lọc nó). Một nút Retry/Refresh phải được mô hình hóa như **một intent riêng**, không giả vờ rằng từ khóa đã đổi.

### 16.1. Thiết kế event sources có ý nghĩa khác nhau

```text
FormControl changed
  └── debounce + normalize + distinct ──┐
                                        ├── search intents ── switchMap(GET)
Retry clicked with current stable term ──┘
```

Cùng term `angular` có thể được tìm lại theo một lệnh Retry có chủ ý, **khác** với việc người dùng gõ thêm một space rồi xóa space.

### 16.2. Một facade mẫu hỗ trợ Retry không làm chết search

```ts
// retryable-search.facade.ts
import { Injectable, inject } from '@angular/core';
import { FormControl } from '@angular/forms';
import {
  Subject, Observable, catchError, debounceTime,
  distinctUntilChanged, map, merge, of,
  shareReplay, startWith, switchMap, withLatestFrom
} from 'rxjs';
import { CourseSearchApi } from './course-search.api';
import {
  normalizeTerm, isSearchableTerm
} from './normalize-term';
import { SearchVm } from './search.vm';

@Injectable()
export class RetryableSearchFacade {
  private readonly api = inject(CourseSearchApi);
  private readonly retryClicks$ = new Subject<void>();

  readonly searchControl = new FormControl('', {
    nonNullable: true
  });

  private readonly stableTerm$ = merge(
    of(this.searchControl.value),
    this.searchControl.valueChanges.pipe(
      debounceTime(300)
    )
  ).pipe(
    map(normalizeTerm),
    distinctUntilChanged(),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  private readonly intents$ = merge(
    this.stableTerm$,
    this.retryClicks$.pipe(
      withLatestFrom(this.stableTerm$),
      map(([, term]) => term)
    )
  );

  readonly vm$: Observable<SearchVm> = this.intents$.pipe(
    switchMap(term => {
      if (!isSearchableTerm(term)) {
        return of<SearchVm>({
          kind: 'hint',
          query: term,
          message: 'Nhập ít nhất 2 ký tự'
        });
      }

      return this.api.search(term).pipe(
        map((courses): SearchVm => ({
          kind: 'success', query: term, courses
        })),
        catchError(() => of<SearchVm>({
          kind: 'error',
          query: term,
          message: 'Không thể tải kết quả'
        })),
        startWith<SearchVm>({
          kind: 'loading', query: term
        })
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  retry(): void {
    this.retryClicks$.next();
  }
}
```

### 16.3. Component giữ facade theo đúng view scope

```ts
// retryable-search.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ReactiveFormsModule } from '@angular/forms';
import { RetryableSearchFacade } from './retryable-search.facade';

@Component({
  standalone: true,
  selector: 'app-retryable-search',
  imports: [AsyncPipe, ReactiveFormsModule],
  providers: [RetryableSearchFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input aria-label="Tìm khóa học"
           [formControl]="facade.searchControl" />
    @if (facade.vm$ | async; as vm) {
      <p data-testid="state">{{ vm.kind }}</p>
      @if (vm.kind === 'error') {
        <p role="alert">{{ vm.message }}</p>
        <button type="button" (click)="facade.retry()">
          Thử lại
        </button>
      }
      @if (vm.kind === 'success') {
        @for (course of vm.courses; track course.id) {
          <p data-testid="course">{{ course.title }}</p>
        }
      }
    }
  `
})
export class RetryableSearchComponent {
  readonly facade = inject(RetryableSearchFacade);
}
```

`RetryableSearchFacade` được provide **ở component**, nên khi view bị hủy, subscription do `AsyncPipe` sở hữu cũng kết thúc. `stableTerm$` được share có `refCount:true` giữa nhánh filter và `withLatestFrom`, để không tạo hai independent upstream form subscriptions; với một VM consumer, chủ động giữ owner đơn giản.

### 16.4. Test Retry với chính query cũ

```ts
// Fragment test; TestBed cần import RetryableSearchComponent
// và provideHttpClient(), provideHttpClientTesting().
it('retries same term after HTTP error without editing input',
  fakeAsync(() => {
    const fixture = TestBed.createComponent(
      RetryableSearchComponent
    );
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    fixture.componentInstance.facade.searchControl
      .setValue('angular');
    tick(300);
    const first = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );
    first.flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Thử lại');
    fixture.componentInstance.facade.retry();

    // Retry tạo một request mới dù term không đổi.
    const second = http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('term') === 'angular'
    );
    second.flush([angularCourse]);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Angular Reactive Programming');
    fixture.destroy();
    http.verify();
  })
);
```

**Lưu ý:** Fragment test giả định đã có imports `TestBed`, `fakeAsync/tick`, `HttpTestingController`, `RetryableSearchComponent` và `angularCourse` như ở các suites trước. Nó có **setup riêng**, không được nhúng vào `describe('CourseSearchComponent')` mà không thay component providers/imports.

### 16.5. Retry khi input đã thay nhưng chưa vượt debounce

`withLatestFrom(stableTerm$)` đọc **từ khóa đã ổn định gần nhất**. Nếu user đang gõ B nhưng B chưa vượt debounce và bấm Retry, hành động đó có thể gửi lại A. Đây là **policy cụ thể**, không phải lỗi RxJS. Nếu button hiển thị dưới `errorVm(query=A)`, có thể để Retry gắn trực tiếp với `vm.query=A` hoặc disable Retry trong lúc raw input khác stable term; phải test theo UX mong muốn.

### 16.6. Tại sao không chỉ `retry()` toán tử?

RxJS `retry` tự resubscribe HTTP theo lỗi và có thể hợp lý cho **GET tạm thời** với giới hạn rõ. Nhưng một button “Thử lại” sau lỗi hiển thị là **user intent** mới; nên mô hình hóa riêng. Với POST/PATCH có side effect, tự retry vô hạn có thể tạo lệnh trùng nếu backend không có idempotency.

## 17. Dùng Signals để render mà vẫn giữ RxJS orchestration

Một dự án Angular ưu tiên Signals có thể giữ nguyên pipeline `vm$` ở mục 8 nhưng dùng `toSignal` làm **consumer**. Signals phù hợp state snapshot, `computed` phù hợp derived state; RxJS vẫn xử lý time/cancellation.

### 17.1. Thay một `AsyncPipe` bằng một Signal bridge

```ts
// Fragment trong CourseSearchComponent ở injection context.
import { computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

readonly vm = toSignal(this.vm$);

readonly count = computed(() => {
  const state = this.vm();
  return state?.kind === 'success'
    ? state.courses.length
    : 0;
});
```

Template đọc một Signal:

```html
@if (vm(); as state) {
  <p data-testid="state">{{ state.kind }}</p>
  @if (state.kind === 'success') {
    <p data-testid="count">Số kết quả: {{ count() }}</p>
    @for (course of state.courses; track course.id) {
      <p data-testid="course">{{ course.title }}</p>
    }
  }
} @else {
  <p data-testid="state">Đang khởi tạo</p>
}
```

Đây là phương án **thay thế** render `vm$ | async`, không phải thêm vào để dùng đồng thời hai consumers không cần thiết. `toSignal` subscribe ngay khi bridge được khởi tạo, thường trong field initializer/constructor injection context; `AsyncPipe` subscribe khi template render.

### 17.2. Initial value và `requireSync`

Trong code `CourseSearchComponent` của bài, initial `term$` phát đồng bộ từ `of(searchControl.value)`, rồi `vm$` phát `hint` hoặc `loading` thông qua `of`/`startWith`. Nhưng nếu sau này nguồn query chuyển sang Router/Store async chưa phát đồng bộ, `toSignal(vm$, {requireSync:true})` có thể không còn hợp lệ.

Khuyến nghị trong lab: dùng `toSignal(this.vm$)` và template xử lý `undefined` lúc khởi tạo, hoặc dùng một `initialValue` mang nghĩa “initializing” rõ ràng. Đừng chọn `initialValue:{kind:'success',courses:[]}` vì nó làm UI tưởng backend đã xác nhận empty result.

### 17.3. Có cần `effect()` để gọi API không?

Không cần nếu đã có RxJS `vm$`. Một anti-pattern là:

```ts
// CỐ Ý KHÔNG KHUYẾN NGHỊ:
effect(() => {
  const term = querySignal();
  api.search(term).subscribe(result => {
    coursesSignal.set(result);
  });
});
```

Nếu không quản lý cleanup riêng cho mỗi re-run của effect, nhiều HTTP subscriptions có thể tồn tại, và result cũ có thể ghi đè mới. Với Signal-first design, dùng `toObservable(querySignal)` → `switchMap` → `toSignal` hoặc cấu trúc có `onCleanup` đúng, và phải hiểu scheduling/coalescing. Với latest-only HTTP, pipeline RxJS trong bài vừa rõ semantics vừa dễ marble test.

### 17.4. Signal snapshot không phải event history

`toObservable(signal)` có thể coalesce nhiều `signal.set` đồng bộ trước khi effect chạy; đừng dùng nó làm queue ghi mọi Save command cần bảo toàn. Đối với query search chỉ quan tâm latest, coalescing có thể phù hợp, nhưng hãy test exact latency/cancellation policy.

## 18. Route parameters và phân tách customer/tenant scope

Trong ứng dụng thực, query có thể đi cùng route `/customers/:customerId/courses`. Khi route đổi từ customer A sang B, cùng term `angular` không có nghĩa kết quả cũ được phép hiển thị.

### 18.1. Thêm route vào search intent

```ts
// Fragment trong component/facade với ActivatedRoute.
import { ActivatedRoute } from '@angular/router';
import {
  combineLatest, distinctUntilChanged, map,
  of, switchMap
} from 'rxjs';

private readonly route = inject(ActivatedRoute);

private readonly customerId$ = this.route.paramMap.pipe(
  map(params => params.get('customerId')),
  distinctUntilChanged()
);

private readonly scopedQuery$ = combineLatest([
  this.customerId$,
  this.term$
]);

// Khi customerId hoặc term đã ổn định thay, switchMap
// cần hủy GET trước và tạo request thuộc đúng scope.
```

Đây là fragment mở rộng cho cấu trúc mục 8; API cần thêm `customerId` và backend phải kiểm tra authorization. Không ghép đoạn này nguyên xi vào class đang có cùng tên fields mà không thay source và API contract.

### 18.2. Route mới không phải lúc nào cũng chờ debounce

`combineLatest([customerId$,term$])` phát **ngay khi customerId thay** dựa trên **term đã được debounce gần nhất**. Nếu user đang gõ query B chưa ổn định, route mới có thể tạm GET với term A. Điều đó có thể tạo request trung gian; nếu UX không cho phép, dùng event-kind policy: route change cancels current GET ngay và quyết định fetch khi term mới ổn định, hoặc reset query theo route.

### 18.3. Đừng dùng `filter(Boolean)` rồi giữ dữ liệu scope cũ

Nếu customerId biến mất khỏi route, chỉ filter missing ID **trước** `switchMap` có thể khiến inner GET trước đó vẫn active và UI còn dữ liệu customer cũ. Hãy phát một state `no-scope` và hủy GET cũ trong `switchMap`:

```ts
// Ý tưởng branch trong switchMap.
switchMap(([customerId, term]) => {
  if (!customerId) {
    return of({
      kind: 'no-scope' as const
    });
  }
  // Request theo đúng customerId/term hiện hành.
  return api.searchCourses(customerId, term);
})
```

`api.searchCourses` là method minh họa **khác** `CourseSearchApi.search(term)` trong lab chính, nên cần tự định nghĩa khi triển khai route-scoped API. Nếu cùng component hiển thị cả dữ liệu local và server, cần rõ nguồn sự thật của scope.

### 18.4. Hai panels không nên dùng một `switchMap` root duy nhất

Hai instances độc lập của component có `vm$` riêng thì mỗi `switchMap` chỉ hủy GET của instance đó. Nếu chuyển sang một root NgRx Effect nghe mọi `searchRequested`, action của panel B có thể hủy GET panel A dù chúng độc lập. Cần partition theo scope ID hoặc owner/view-aware cancellation; đừng vô tình biến latest-only **toàn ứng dụng** thành latest-only **mỗi panel**.

### 18.5. Backend authorization không được thay bằng frontend cancellation

Khi search trả dữ liệu có quyền truy cập, backend phải xác thực customer/tenant/role. Client hủy GET cũ và không render stale result không phải cơ chế phân quyền. Cache/search indexes phải partition theo auth scope và invalidation phù hợp.

## 19. Mở rộng sang NgRx: Effect làm GET, reducer chặn stale action

Khi nhiều component chia sẻ dữ liệu, ta có thể chuyển search state sang NgRx. **Quy tắc RxJS không thay đổi:** GET latest-only có thể dùng `switchMap`, nhưng **owner và scope của Effect** phải được xác định. Reducer nên bảo vệ state khỏi result không còn hợp lệ, đặc biệt khi có nhiều Effects, caches hoặc WebSocket.

### 19.1. Typed actions mang request identity

```ts
// course-search.actions.ts
import { createAction, props } from '@ngrx/store';
import { Course } from './course.models';

export const searchRequested = createAction(
  '[Course Search] Requested',
  props<{
    readonly requestId: string;
    readonly term: string;
  }>()
);

export const searchSucceeded = createAction(
  '[Course API] Search Succeeded',
  props<{
    readonly requestId: string;
    readonly term: string;
    readonly courses: readonly Course[];
  }>()
);

export const searchFailed = createAction(
  '[Course API] Search Failed',
  props<{
    readonly requestId: string;
    readonly term: string;
    readonly message: string;
  }>()
);
```

`requestId` phải được tạo khi chấp nhận một logical search intent; cùng `term` không có nghĩa hai lần Retry là cùng request. Khi mở rộng nhiều panels, payload cũng nên mang `scopeId`. Không đưa raw DOM element, `FormControl` hoặc `Observable` vào NgRx action vì chúng không serializable.

### 19.2. Effect latest-only

```ts
// course-search.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import {
  catchError, map, of, switchMap
} from 'rxjs';
import { CourseSearchApi } from './course-search.api';
import {
  searchRequested, searchSucceeded, searchFailed
} from './course-search.actions';

@Injectable()
export class CourseSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CourseSearchApi);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(({ requestId, term }) =>
      this.api.search(term).pipe(
        map(courses => searchSucceeded({
          requestId,
          term,
          courses
        })),
        catchError(() => of(searchFailed({
          requestId,
          term,
          message: 'Không thể tải kết quả'
        })))
      )
    )
  ));
}
```

Đây là **ví dụ một search scope duy nhất**. Nếu hai màn hình độc lập dispatch `searchRequested` vào cùng root Effect, mỗi action mới hủy inner GET trước **dù thuộc view khác**. Khi app có nhiều scopes, cần tạo feature-scoped owner hoặc partition theo `scopeId` với lifecycle cleanup rõ. Đừng nhân bản Effect hoặc subscribe trực tiếp `effects.search$` bên cạnh runner, vì có thể tạo HTTP trùng.

### 19.3. Reducer không nhận success lỗi thời

```ts
// course-search.reducer.ts
import {
  createReducer, on
} from '@ngrx/store';
import { Course } from './course.models';
import {
  searchRequested, searchSucceeded, searchFailed
} from './course-search.actions';

export interface CourseSearchState {
  readonly activeRequestId: string | null;
  readonly term: string;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly courses: readonly Course[];
  readonly message: string | null;
}

export const initialCourseSearchState: CourseSearchState = {
  activeRequestId: null,
  term: '',
  status: 'idle',
  courses: [],
  message: null
};

export const courseSearchReducer = createReducer(
  initialCourseSearchState,
  on(searchRequested, (state, action): CourseSearchState => ({
    ...state,
    activeRequestId: action.requestId,
    term: action.term,
    status: 'loading',
    courses: [],
    message: null
  })),
  on(searchSucceeded, (state, action): CourseSearchState => {
    if (state.activeRequestId !== action.requestId ||
        state.term !== action.term) {
      return state;
    }
    return {
      ...state,
      activeRequestId: null,
      status: 'success',
      courses: action.courses,
      message: null
    };
  }),
  on(searchFailed, (state, action): CourseSearchState => {
    if (state.activeRequestId !== action.requestId ||
        state.term !== action.term) {
      return state;
    }
    return {
      ...state,
      activeRequestId: null,
      status: 'error',
      message: action.message
    };
  })
);
```

`activeRequestId` chặn success/failure của request không còn active ghi đè state. Dù `switchMap` đã hủy HTTP cũ trong Effect này, vẫn có thể có stale actions từ **nguồn khác** hoặc do một Effect khác dispatch, nên reducer guard có giá trị riêng.

### 19.4. Test stale action trực tiếp vào reducer

```ts
// course-search.reducer.spec.ts
import {
  courseSearchReducer, initialCourseSearchState
} from './course-search.reducer';
import {
  searchRequested, searchSucceeded
} from './course-search.actions';
import { legacyCourse } from './course.models';

it('ignores outdated search result from request A', () => {
  const afterA = courseSearchReducer(
    initialCourseSearchState,
    searchRequested({
      requestId: 'req-A',
      term: 'ang'
    })
  );
  const afterB = courseSearchReducer(
    afterA,
    searchRequested({
      requestId: 'req-B',
      term: 'angular'
    })
  );

  const stale = courseSearchReducer(
    afterB,
    searchSucceeded({
      requestId: 'req-A',
      term: 'ang',
      courses: [legacyCourse]
    })
  );

  expect(stale).toBe(afterB);
  expect(stale.activeRequestId).toBe('req-B');
  expect(stale.status).toBe('loading');
  expect(stale.courses).toEqual([]);
});
```

Reducer test **không chứng minh GET A bị hủy**. Để kiểm tra operator của Effect, dùng `provideMockActions` với cold API Observable/TestScheduler hoặc `HttpTestingController` rồi assert unsubscribe A. Ngược lại, HTTP test không tự bảo vệ state trước một action stale được dispatch từ nguồn khác.

### 19.5. Component đọc Store, không copy selector thủ công

```ts
// Fragment trong component đã có Store được inject.
import { Store } from '@ngrx/store';
import { createFeatureSelector, createSelector } from '@ngrx/store';

const selectCourseSearchState =
  createFeatureSelector<CourseSearchState>('courseSearch');

const selectCourseSearchStatus = createSelector(
  selectCourseSearchState,
  state => state.status
);

readonly status = this.store.selectSignal(
  selectCourseSearchStatus
);
```

Fragment cần cấu hình `provideStore({courseSearch:courseSearchReducer})` hoặc feature registration tương ứng trong ứng dụng; `this.store` là dependency class, không phải biến toàn cục. Template đọc `status()`. Không cần `store.select(...).subscribe(value=>this.status=value)` chỉ để hiển thị.

### 19.6. Không đưa debounce vào reducer

Reducer là pure synchronous function; không có timers, HTTP hay subscriptions. Debounce nên nằm trong component/facade nơi nhận query events hoặc tại một upstream Effects policy có test rõ. Effect làm HTTP, reducer nhận transition; Store selectors dẫn xuất state cho view.

## 20. Đo chất lượng: request count, cancellation và UI state

Một bài lab thành công phải chứng minh **không phát thừa** và **không nhận stale result**, không chỉ có code “nhìn đúng”.

### 20.1. Bảng dự kiến cho kịch bản mục 3

Với input `'an'` tại t0, `'ang'` tại t100, `'angular'` tại t420:

| Chỉ số client | Baseline: subscribe thủ công, không debounce | Improved P1: debounce + switchMap |
| --- | --- | --- |
| GET bắt đầu do `'an'` | 1 | 0 |
| GET bắt đầu do `'ang'` | 1 | 1 (t400) |
| GET bắt đầu do `'angular'` | 1 | 1 (t720) |
| **Tổng GET attempts** | **3** | **2** |
| GET `ang` bị hủy khi `angular` ổn định | Không tự hủy | Có, tại t720 nếu A còn active. |
| Result `ang` về sau `angular` | Có thể ghi đè UI | Không phát qua inner A đã hủy. |
| Owner destroy khi còn GET pending | Inner subscriptions có thể còn sống | AsyncPipe teardown active inner của view. |
| HTTP 503 rồi query mới | Có thể xử lý nếu callbacks đúng nhưng state thủ công dễ sai | Inner catchError cho outer sống. |

**Giả định:** GET A vẫn pending tới t720 và B được flush thành công; không có retries/cache, một consumer của `vm$`. Đây là **số dự kiến suy ra từ semantics của ví dụ**, không phải kết quả benchmark production.

### 20.2. Phần trăm giảm request trong đúng kịch bản

\[
\frac{3-2}{3}\times100\%\approx33{,}3\%.
\]

Không được đổi câu đó thành **“UI nhanh hơn 33,3%”**, **“server dùng ít CPU hơn 33,3%”** hoặc **“giảm toàn bộ traffic production một phần ba”**. Lab chưa đo latency, bytes hay backend work. Thực tế debounce còn **thêm thời gian chờ** cho query mới; cần đánh giá độ trễ từ input cuối tới DOM hợp lệ.

### 20.3. Một bộ đếm subscriptions đơn giản

```ts
// subscription-meter.ts
import {
  MonoTypeOperatorFunction, defer, finalize
} from 'rxjs';

export class SubscriptionMeter {
  started = 0;
  ended = 0;
  active = 0;

  track<T>(): MonoTypeOperatorFunction<T> {
    return source$ => defer(() => {
      this.started += 1;
      this.active += 1;

      return source$.pipe(
        finalize(() => {
          this.ended += 1;
          this.active -= 1;
        })
      );
    });
  }
}
```

Nếu đặt `track()` trên **inner API Observable**, bộ đếm đo subscriptions tới inner đó. Nếu đặt trên **vm$ consumer**, nó đo subscription tới view model. Không cộng hai tầng thành một “tổng request”.

### 20.4. `finalize` không tự chứng minh success

`finalize` chạy khi source **complete**, **error** hoặc **unsubscribe**. Do đó `ended` chỉ có nghĩa “subscription đã kết thúc”; muốn đo HTTP outcomes phải phân loại **response success/error/client cancel** riêng hoặc dùng `TestRequest.cancelled` trong unit tests.

### 20.5. Phương trình kiểm tra số đo

Với các HTTP attempts được instrument đầy đủ trong cùng khoảng:

\[
R_{\mathrm{started}} =
R_{\mathrm{succeeded}}+
R_{\mathrm{failed}}+
R_{\mathrm{cancelled}}+
R_{\mathrm{active}}.
\]

Với subscriptions:

\[
S_{\mathrm{started}}=S_{\mathrm{ended}}+S_{\mathrm{active}}.
\]

Nếu số liệu không khớp, kiểm tra double-count, thiếu source, timing của snapshot, `shareReplay`, retry/re-subscription và việc dùng `finalize` sai nhãn. Các phương trình này là accounting tại **phía client**, không phải công thức trạng thái server.

### 20.6. DOM trace và request identity

```text
Checkpoint t400: vm = loading(query='ang')
Checkpoint t420: vm có thể vẫn là loading(query='ang')
Checkpoint t720: vm = loading(query='angular')
Checkpoint t730: vm = success(query='angular', [course-101])
Checkpoint t740: UI vẫn là success của 'angular'
```

Nếu muốn phát hiện stale UI, kiểm tra **`vm.query` so với query được UI tuyên bố đang hiển thị**, không chỉ text title. Trong P1, khoảng chờ debounce có thể làm VM query cũ hơn raw input, là một **đặc tính policy được chấp nhận hoặc cần xử lý thêm**, không được giấu trong báo cáo.

### 20.7. Làm sao đo thật trong browser?

Test deterministic dùng `HttpTestingController`/`TestScheduler`. Muốn đo response time/bytes trên browser thật có thể dùng Network panel, performance marks và telemetry được cấp phép. Cần cùng input replay, phân biệt warm/cold cache, device/network conditions, vài lần chạy và distribution p50/p95 khi phù hợp. Không tự thu search term, customer ID, token hoặc payload nhạy cảm chỉ để đo request count.

## 21. Cách sửa các lỗi thường gặp trong bài lab

| Triệu chứng | Nguyên nhân có thể | Test/hướng sửa |
| --- | --- | --- |
| Gõ một ký tự vẫn tạo GET | Thiếu min-length guard hoặc guard đặt sau API. | `expectNone(GET)` cho `'a'` sau timer. |
| Gõ `an→ang` tạo hai GET | Debounce thiếu hoặc đặt sai nhánh. | `fakeAsync/tick` xác minh chỉ GET `ang`. |
| GET A ghi đè result B | Nested subscribe/`mergeMap` trong latest-only flow. | Test A pending, B xong trước; `switchMap`. |
| GET A vẫn active trong 300 ms sau khi gõ B | Debounce đứng trước `switchMap`. | Đúng theo P1; dùng P2 nếu cần cancel ngay. |
| Xóa ô tìm kiếm nhưng list chưa biến mất ngay | P1 chờ input mới qua debounce. | P2 hoặc xử lý clear intent riêng. |
| UI lúc nào cũng “Đang tìm” | Inner không complete, mock không flush, loading không có success/error mapping. | Bắt GET đúng, flush, assert `success`/`error`. |
| Lỗi 503 làm search ngừng hoạt động | `catchError` ở outer hoặc Error Observable complete chain. | Catch trong inner, test recovery. |
| Error bị hiện thành empty result | `catchError(() => of([]))` rồi map success. | Typed `error` vs `success([])`. |
| Query trùng vẫn gửi GET | Chưa normalize hoặc `distinctUntilChanged` đứng trước normalize. | Unit test normalized equivalents. |
| Retry cùng query không tạo request | `distinctUntilChanged` chặn query không đổi. | Retry intent riêng, test same-term Retry. |
| Refresh xảy ra trong debounce nhưng query không đúng | `withLatestFrom` dùng last stable term. | Định nghĩa Retry target/disable khi input đang đổi. |
| Có hai GET dù chỉ một input | Hai `AsyncPipe`/`toSignal` consumers trên cold source. | Một alias hoặc sharing có kiểm chứng. |
| Test pass với `switchMap` sai vì mock `of(data)` | Inner A complete đồng bộ trước B, không overlap. | Giữ A pending trong `HttpTestingController` hoặc cold marble. |
| `TestRequest.cancelled` false sau B gõ | B chưa qua debounce P1. | Tick đủ 300 ms rồi assert; hoặc chuyển P2. |
| Destroy view nhưng GET còn chạy | HTTP inner được subscribe độc lập hoặc owner là root. | Test pending GET trước destroy; đúng owner/AsyncPipe. |
| `toSignal(requireSync:true)` lỗi | Source không bảo đảm emit đồng bộ lúc subscribe. | Dùng `initialValue` hợp nghĩa hoặc xử lý `undefined`. |
| `toSignal` bị gọi trong getter mỗi render | Nhiều subscriptions, có thể thiếu injection context. | Tạo bridge một lần trong class initializer. |
| NgRx result A cũ còn ghi state | Thiếu requestId/scope guard. | Reducer stale-action unit test. |
| Panel B hủy HTTP của panel A | `switchMap` root Effect không partition scope. | Per-scope owner/partition, concurrency test. |
| Search cache hiện dữ liệu tenant cũ | Cache key/auth scope không tách. | Reset/invalidate cache khi logout/tenant change. |
| Bài test không tìm thấy request mới | Chưa tiến fake clock, view chưa subscribe, hoặc query bị guard. | `fixture.detectChanges()`, `tick(300)`, assert term. |
| Test flaky khi chạy cả suite | Reuse Subject, TestBed/global counters giữa tests. | Tạo mới dependencies trong `beforeEach`. |
| Thành công “ít request” nhưng user không thấy kết quả | `exhaustMap`/filter bỏ cả request cần thiết. | Đo request count và validity/DOM cùng lúc. |
| Dùng `switchMap` cho Save làm mất ACK | Đã áp read latest-only policy cho command ghi. | Queue đúng contract và backend idempotency. |

### 21.1. Thứ tự debug nhanh

1. Kiểm tra raw input và normalized term trong test.
2. Kiểm tra thời gian phát sau `debounceTime`.
3. Kiểm tra `distinctUntilChanged` có đang loại emission hợp lệ.
4. Kiểm tra GET đã được tạo và params có đúng.
5. Kiểm tra `TestRequest.cancelled` của request cũ.
6. Kiểm tra inner `catchError` không làm chết outer.
7. Kiểm tra VM query/kind và DOM sau một render thích hợp.
8. Kiểm tra component ownership/`AsyncPipe` teardown.

### 21.2. Phân biệt lỗi dữ liệu và lỗi đo

Nếu HTTP A bị cancel như kỳ vọng nhưng DOM vẫn có dữ liệu A, có thể UI đang đọc một **cache/store khác** hoặc vẫn giữ stale success state trước khi B loading. Nếu DOM đúng nhưng metrics đếm hai request, có thể có hai consumers. Tránh “sửa số đo” bằng cách bỏ assertions; hãy truy theo từng source/owner.

## 22. Bài tập thực hành

Hãy tự làm trước khi mở phần lời giải ở mục 23. **Các bài dùng kịch bản t0/t100/t400/t420/t720/t730 của mục 3**, trừ khi ghi rõ một tình huống riêng. Mỗi biến thể là **một bài độc lập**, không cộng số HTTP của nó vào số đo chung. Nếu viết test, hãy ghi cả **điều kiện A còn pending trước khi B tới**.

### Bài 1 — Ghép operator với trách nhiệm

Hãy giải thích trong một câu chức năng của `debounceTime`, `distinctUntilChanged`, `switchMap` và `AsyncPipe`. Toán tử/công cụ nào chịu trách nhiệm hủy GET A khi query B tới? Công cụ nào hủy active GET khi view bị destroy?

### Bài 2 — Tính timer debounce

User nhập `an` tại t0, `ang` tại t100 và không nhập tiếp. `debounceTime(300)` đặt trước API. Từ khóa nào được phát, ở mốc nào? Có GET `an` không?

### Bài 3 — Ba lần nhập với một GET pending

Theo timeline bài lab, tại t400 GET `ang` được tạo; user gõ `angular` tại t420. Ở **P1** (debounce trước `switchMap`), tại t421 `TestRequest(GET ang).cancelled` bằng gì nếu GET còn pending? Đến mốc nào mới thành true?

### Bài 4 — Hủy ngay theo P2

Cùng timeline như bài 3 nhưng dùng raw-input `switchMap` rồi `timer(300)`. GET `ang` bị hủy ở t420 hay t720? GET `angular` được tạo lúc nào?

### Bài 5 — Khoảng trắng và query trùng

Cho input `'  angular   rxjs '`, `'angular rxjs'`, `'angular rxjs '`, mỗi input cách nhau 500 ms. Sau `normalizeTerm` và `distinctUntilChanged`, có bao nhiêu search emissions được chấp nhận?

### Bài 6 — Từ khóa quá ngắn

`searchControl.setValue('a')` rồi `tick(300)`. Với quy tắc ít nhất 2 code units, view model nên là `kind` gì? API có được gọi không?

### Bài 7 — Loading không được đi cùng error/success

Một component có `loading=true`, `error='Lỗi'` và `courses=[old]` cùng lúc. Vì sao typed `SearchVm` giúp giảm trạng thái mâu thuẫn? Nếu muốn giữ stale data trong khi loading, nên làm thế nào thay vì tự gán ba field tùy ý?

### Bài 8 — Success rỗng và lỗi HTTP

Hãy mô tả kết quả UI cho (a) GET trả HTTP 200 với `[]` và (b) HTTP 503. Tại sao `catchError(() => of([]))` không phù hợp nếu UI cần phân biệt?

### Bài 9 — Error boundary

Viết skeleton `term$.pipe(switchMap(...))` sao cho GET A lỗi nhưng term B đến sau vẫn được xử lý. `catchError` cần nằm ở đâu?

### Bài 10 — Test tái hiện race thật

Nếu API mock `search(term)` luôn trả `of(courses)` đồng bộ, test A/B thường không bắt được lỗi nào? Hãy nêu cách sửa test bằng `HttpTestingController` và hai assertions bắt buộc.

### Bài 11 — Không flush canceled GET

Sau `switchMap`, `oldRequest.cancelled===true`. Có nên gọi `oldRequest.flush(staleCourses)` để “chứng minh server vẫn trả dữ liệu cũ” không? Test nào mới chứng minh đúng client behavior?

### Bài 12 — Marble switchMap

Cho outer `hot('-a--b------|')`, A inner `cold('------x|')`, B inner `cold('--x|')`. Tính frame emit/complete và subscription marbles của A/B khi dùng `switchMap`.

### Bài 13 — Marble debounce

Cho outer `hot('a-b------|')` (A t0, B t2, complete t9), `debounceTime(3,scheduler)`. Giá trị nào được phát và tại frame nào?

### Bài 14 — So sánh `mergeMap` và `switchMap`

Hai GET thuộc query khác nhau, A chậm hơn B. Nếu dùng `mergeMap` thay `switchMap`, điều gì có thể xảy ra ở UI? Khi nào `mergeMap` vẫn là lựa chọn hợp lệ cho requests?

### Bài 15 — Test destroy có ý nghĩa

Một test `flush` GET rồi mới `fixture.destroy()`, sau đó thấy không có request active. Vì sao chưa chứng minh view teardown? Hãy viết thứ tự hành động đúng.

### Bài 16 — Destroy trong lúc chờ debounce

User gõ `angular`, `tick(150)`, component destroy, `tick(500)`. Kết quả mong đợi về số GET `angular` là gì? Giải thích tại sao.

### Bài 17 — Double subscription

Template dùng `(vm$ | async)` tại hai vị trí tách biệt, còn `vm$` là cold GET pipeline không share. Có thể tạo bao nhiêu HTTP attempts cho cùng một term? Nêu hai cách giảm trùng request.

### Bài 18 — `toSignal` ban đầu

Khi dùng `toSignal(vm$)`, subscription bắt đầu ở thời điểm nào? Tại sao không nên tự thêm `requireSync:true` khi source có thể không phát đồng bộ? Cách template xử lý giá trị initial?

### Bài 19 — Retry cùng từ khóa

GET `angular` lỗi. User bấm Retry nhưng không thay input. Vì sao pipeline chỉ dựa `valueChanges` + `distinctUntilChanged` không tạo request mới? Đề xuất cách tạo Retry intent.

### Bài 20 — Retry trong lúc user đang gõ query mới

Trong `RetryableSearchFacade`, `withLatestFrom(stableTerm$)` lấy term nào nếu raw input đã là `angular` nhưng stableTerm$ vẫn là `ang`? Nêu hai UX policies để không gây bất ngờ.

### Bài 21 — URL/router scope

Trang tìm kiếm theo customer đổi route c-1→c-2 trong lúc GET c-1 active. Chọn pipeline dựa trên `combineLatest`/`switchMap` hay nested subscribe? Điều gì xảy ra nếu lọc customerId null trước `switchMap`?

### Bài 22 — Hai panels độc lập

Panel A và B cùng dispatch `searchRequested` vào một root NgRx Effect dùng `switchMap`. B mới tới khi A pending. Nếu hai panels phải độc lập, bug gì có thể xảy ra và test nào phát hiện?

### Bài 23 — Stale success từ NgRx action khác

Reducer đang chờ `req-B`/`angular`; một `searchSucceeded(req-A,'ang')` đến từ cache/Effect khác. Reducer nên làm gì? Vì sao test HTTP cancellation một mình chưa đủ?

### Bài 24 — Phân biệt GET và Save

App có search GET và nút “Lưu ghi chú” gửi PATCH. User bấm Save A rồi Save B khi A active. Có nên copy `switchMap` của search sang Save không? Những câu hỏi business nào cần trả lời?

### Bài 25 — Đo số request trước–sau

Với input `an` t0, `ang` t100, `angular` t420, baseline gửi GET ngay mỗi input; improved P1 gửi GET `ang` tại t400 và `angular` tại t720. Tổng GET của hai variants và tỷ lệ giảm là bao nhiêu? Được phép suy điều gì, không được phép suy điều gì?

### Bài 26 — Conservation equation

Sau t730, improved đã start 2 GET, A bị hủy, B success, không lỗi. Tính `active`. Nếu `SubscriptionMeter` ghi started=3, ended=2 thì `active` bằng mấy, với giả định probe bao phủ đúng ba subscriptions?

### Bài 27 — Kiểm thử DOM thay vì chỉ kiểm HTTP

Sau khi GET B được flush, bạn đã assert A canceled và GET B đúng URL. Để xác minh UI, cần kiểm tra ít nhất ba điều gì về `SearchVm` hoặc DOM?

### Bài 28 — Định nghĩa hoàn thành cho bài lab

Hãy lập một checklist có ít nhất **tám test cases** gồm debounce, normalization, hủy request cũ, empty/error, recovery, destroy, Retry và multi-scope. Mỗi test phải có **expected assertion** cụ thể, không chỉ tên test.

## 23. Đáp án và hướng dẫn tự đối chiếu

<details>
<summary>Mở đáp án chi tiết cho 28 bài tập</summary>

**Bài 1.** `debounceTime(300)` đợi 300 ms không có emission mới rồi phát latest value; `distinctUntilChanged` loại emissions bằng nhau theo comparator; `switchMap` unsubscribe inner cũ và subscribe inner mới khi **một outer emission mới tới**; `AsyncPipe` subscribe/unsubscribe view model theo view lifecycle và đưa giá trị vào template. `switchMap` hủy GET A khi B tới operator; `AsyncPipe` hủy active GET khi view/pipe consumer teardown (trong cấu trúc không có consumer khác).

**Bài 2.** `an` t0 đang chờ 300 ms; `ang` t100 thay thế nó. Sau 300 ms không có input mới, `ang` phát ở **t400**. Không có GET `an`. Lưu ý: nếu source có initial value khác và kết quả initial GET đang chạy, nó có thể còn active tới lúc term `ang` tới `switchMap`.

**Bài 3.** Ở **P1**, t421 chỉ mới 1 ms sau raw input `angular`, term B chưa vượt debounce, nên `oldRequest.cancelled===false` nếu GET A còn pending. Đến **t720** (300 ms sau t420), B tới `switchMap`, A bị unsubscribe và `cancelled===true`. Không báo P1 hủy ngay lúc user gõ.

**Bài 4.** Ở P2, raw input B tới outer `switchMap` **ngay t420** nên A bị hủy tại t420. Inner B đợi `timer(300)` rồi subscribe GET mới ở **t720**. Hai policies có số GET attempts giống nhau trong tình huống này nhưng **cancellation latency khác nhau 300 ms**.

**Bài 5.** Cả ba input normalize thành `'angular rxjs'`. `distinctUntilChanged` chỉ cho **một emission** nếu chúng nằm trong cùng subscription và không có query khác xen vào. Nếu muốn mỗi lần user bấm Refresh dù cùng term đều GET, cần một refresh intent riêng.

**Bài 6.** `isSearchableTerm('a')===false`, ViewModel `{kind:'hint',query:'a',message:'...'}` và **0 GET**. Trên template nên có hint, không gắn “Không có kết quả” vì backend chưa được hỏi.

**Bài 7.** Typed union khiến state `success` có `courses`, `error` có `message` và `loading` không buộc giữ các biến success/error writable song song; giảm kết hợp mâu thuẫn. Nếu muốn stale-while-revalidate, thiết kế union explicit như `{kind:'loading',query,staleCourses:Course[]|null}` và gắn nguồn query của stale data, không để fields cũ rơi tự do.

**Bài 8.** (a) HTTP 200 `[]` ⇒ `success` với `courses=[]`, UI “Không có kết quả”. (b) HTTP 503 ⇒ `error`, UI “Không thể tải kết quả”, có thể cho Retry. `catchError(() => of([]))` gộp hai trường hợp thành “success rỗng” nên che API outage.

**Bài 9.** Đặt `catchError` **bên trong inner**:

```ts
const vm$ = term$.pipe(
  switchMap(term =>
    api.search(term).pipe(
      map((courses): SearchVm => ({
        kind: 'success', query: term, courses
      })),
      catchError(() => of<SearchVm>({
        kind: 'error', query: term,
        message: 'Không thể tải kết quả'
      }))
    )
  )
);
```

Khi A lỗi, inner A phát `error` và complete, nhưng `term$` vẫn được lắng nghe. B tới sẽ tạo inner B. Nếu catch đặt ngoài `switchMap`, cả chain có thể complete sau error tùy replacement Observable.

**Bài 10.** `of(courses)` có thể complete đồng bộ ngay khi subscribe, trước lúc action B xuất hiện; do đó không tạo overlap để `switchMap` hủy A, làm anti-pattern `mergeMap`/nested subscribe khó lộ. Dùng `HttpTestingController` giữ A pending, phát B sau debounce; assert **`oldRequest.cancelled===true`** và **`http.expectOne(GET B)`**; sau đó flush B và assert DOM đúng B.

**Bài 11.** Không. `oldRequest.flush` trên request đã canceled không mô phỏng một callback client còn sống; nó làm test không có cơ sở. Đúng: assert A canceled sau B, B request đúng params, flush B rồi assert `vm.query==='angular'` và không hiện old course. Nếu một result A vẫn có thể đến **qua Store/cache khác**, test riêng reducer request identity guard.

**Bài 12.** A input tại frame 1, B input tại frame 4. A cold `'------x|'` dự kiến emit frame 7 nhưng bị cancel frame 4; subscription A `-^--!`. B subscribe frame 4, next frame 6, complete frame 7; subscription B `----^--!`. Outer complete frame 11, output `------b----|` với `b='new'`; output complete frame 11.

**Bài 13.** A t0 được lên lịch emit t3, nhưng B t2 tới trước deadline và reset timer. B phát tại frame **5**, không có A; output `-----b---|` (source complete t9). Trong `TestScheduler` đây là **virtual frames**, không phải milliseconds thật của browser.

**Bài 14.** `mergeMap` giữ A và B cùng active; B có thể về trước nhưng A về sau và ghi đè `courses` nếu component gán mọi result vào một field. `mergeMap` vẫn phù hợp khi các requests độc lập, **mỗi result đều cần xử lý** và response order không tạo state race (hoặc có identity guard/merge policy). Search latest-only thường dùng `switchMap`.

**Bài 15.** Nếu GET đã complete, destroy không còn active inner để hủy; test không chứng minh cleanup. Thứ tự đúng: render fixture → tạo GET A hợp lệ → **giữ pending** → assert `cancelled===false` → `fixture.destroy()` → assert `cancelled===true` → `http.verify({ignoreCancelled:true})`. Nếu service có root owner khác, điều kiện expected phải theo contract scope.

**Bài 16.** Không có GET `angular` nào được tạo. Value mới ở t0 làm timer debounce bắt đầu; destroy ở t150 unsubscribe consumer/timer; tiến thêm 500 ms không được phát query tới HTTP. Test `http.expectNone(req=>req.url==='/api/courses')`.

**Bài 17.** Có thể tạo **hai subscriptions** vào cold `vm$` và hai HTTP attempts cho cùng term. Cách 1: một alias `@if(vm$ | async;as vm)` và dùng `vm` trong toàn khối; cách 2: `shareReplay({bufferSize:1,refCount:true})` trên **cùng Observable instance**, với test đảm bảo một upstream HTTP. Không tự gọi sharing là cache bền.

**Bài 18.** `toSignal` subscribe khi bridge được **khởi tạo trong injection context** (thường field initializer/constructor), không đợi template render như `AsyncPipe`. `requireSync:true` chỉ hợp lệ nếu source chắc chắn phát ngay khi subscribe. Nếu source Router/API có thể async, dùng `toSignal(vm$)` và template `@if(vm();as state)...@else initializing` hoặc initialValue `initializing` có type/semantics phù hợp.

**Bài 19.** ValueChanges chỉ phát khi input thực sự emit, còn `distinctUntilChanged` loại các emissions term trùng; click Retry không phải query change. Tạo `retryClicks$` và merge với `stableTerm$` qua `withLatestFrom`, để mỗi Retry click tạo **intent mới** có cùng term rồi `switchMap` GET. Test GET thứ hai xuất hiện sau error mà không đổi `FormControl.value`.

**Bài 20.** `withLatestFrom(stableTerm$)` đọc term **'ang'** vì `'angular'` còn đang debounce. Hai policies: (1) Retry có nghĩa “thử lại request lỗi đang hiển thị” gắn vào `vm.query='ang'`; (2) disable nút Retry trong khi raw term khác stable term, hoặc gửi query raw mới theo policy riêng. Không để label “Thử lại angular” trong khi thực tế gửi GET ang.

**Bài 21.** Tạo stream route `customerId$` và `term$`, kết hợp bằng `combineLatest` rồi `switchMap` một GET scoped. Route c-2 phát mới làm inner c-1 bị unsubscribe, nếu đó là một view read model. Nếu chỉ `filter(id=>!!id)` trước `switchMap`, route missing ID bị lọc bỏ và GET cũ có thể tiếp tục. Branch missing ID trong `switchMap` nên phát `no-scope` và hủy A. Backend vẫn cần auth.

**Bài 22.** Root `switchMap` nhận B sẽ unsubscribe GET A dù hai panels độc lập, làm panel A mất kết quả không có lý do. Test dispatch A(panel-left), giữ pending, dispatch B(panel-right), assert `GET A.cancelled===false` nếu chúng phải độc lập, cả A/B có kết quả; thêm test `scopeClosed(left)` chỉ hủy left. Có thể dùng feature-scoped facade/Effects hoặc partition theo `scopeId` với lifecycle phù hợp.

**Bài 23.** Reducer phải **return state cũ** khi `action.requestId !== state.activeRequestId` hoặc term/scope không khớp. `switchMap` trong một Effect chỉ điều phối inner của Effect đó, không quản lý các nguồn stale actions khác. Test reducer guard và HTTP cancellation là **hai bằng chứng riêng**.

**Bài 24.** Không tự copy. Mỗi Save có thể là một command cần ACK ngay cả khi B tới khi A pending; `switchMap` có thể làm mất ACK của A trong khi backend đã commit. Cần hỏi **có được bỏ A không, có được bỏ B không, có cần thứ tự không, có thể song song không, retry có idempotency không, queue sống qua navigation/reload không**. `concatMap` phù hợp must-preserve ordered trong lifetime queue, `mergeMap` cho commands độc lập; backend chịu trách nhiệm idempotency/version/commit.

**Bài 25.** Baseline tạo **3 GET** cho `an, ang, angular`. Improved P1 tạo **2 GET** cho `ang` và `angular`, bỏ trung gian `an`. Mức giảm `(3−2)/3≈33,3%` **HTTP starts trong kịch bản**. Có thể nói request trung gian được loại và A bị hủy khi B ổn định; không thể nói UI nhanh hơn 33,3%, traffic server giảm 33,3% hoặc backend chắc chắn không xử lý A.

**Bài 26.** Với GET metrics, `active=2−1(succeeded)−1(cancelled)−0(failed)=0`. Với SubscriptionMeter, `active=started−ended=3−2=1` nếu cả ba subscriptions được probe bao phủ và không có double-count. Hai con số đo **hai tập đối tượng khác nhau**; không được kết luận HTTP còn active vì SubscriptionMeter còn một outer consumer.

**Bài 27.** Ít nhất: (1) state `kind==='success'` và `query==='angular'`; (2) DOM có đúng course `Angular Reactive Programming`; (3) DOM **không có** course của A và không hiển thị error/loading cũ. Với success rỗng, cần assert `Không có kết quả` thay cho course list. Nếu dùng AsyncPipe, assert sau một render phù hợp, không chỉ đọc Observable output.

**Bài 28.** Một bộ chấp nhận có thể gồm 12 tests:

1. **Initial hint:** empty control ⇒ `hint`, `http.expectNone(GET)`.
2. **Min length:** `'a'` sau 300 ms ⇒ không GET.
3. **Debounce burst:** `an` t0, `ang` t100 ⇒ t399 không GET, t400 đúng một GET ang.
4. **Normalization:** `' angular  '` ⇒ GET term=angular; input tương đương không GET thứ hai.
5. **Latest-only cancel P1:** A pending, B stabilized ⇒ A.cancelled true, GET B tồn tại.
6. **Immediate cancel P2:** B raw tới ⇒ A.cancelled true ngay, B chưa GET trước timer.
7. **Success empty:** GET trả `[]` ⇒ UI success/empty, không error.
8. **HTTP 503:** GET trả 503 ⇒ UI error, không empty.
9. **Recovery:** sau error A, B ⇒ GET B success, outer còn sống.
10. **Destroy active:** GET pending rồi fixture.destroy ⇒ canceled true.
11. **Destroy timer:** destroy khi debounce chưa hết ⇒ không GET sau tick.
12. **Retry same term:** Retry sau error ⇒ GET mới dù term giữ nguyên.
13. **NgRx requestId:** stale success A sau B ⇒ reducer không đổi.
14. **Multi-scope:** panel B không hủy GET của panel A nếu độc lập.

`HttpTestingController` thích hợp cho requests/cancellation/error; `TestScheduler` cho subscription virtual time; `ComponentFixture` cho DOM; reducer unit test cho stale action. Không test nào trong nhóm này chứng minh backend đã rollback một command write.

</details>

## 24. Checklist nghiệm thu một màn hình search reactive

### 24.1. Input và search semantics

1. **Nguồn input:** Có một nguồn write duy nhất (FormControl/Signal/URL), không vừa `valueChanges` vừa imperative DOM handler gửi GET?
2. **Chuẩn hóa:** Input được `trim`/chuẩn hóa theo contract; vẫn giữ dấu tiếng Việt/Unicode đúng yêu cầu?
3. **Độ dài:** Query rỗng/ngắn hơn ngưỡng phát hint mà **không** tạo HTTP?
4. **Debounce:** Thời gian chờ (300 ms trong lab) được đo từ **input cuối**, không phải input đầu?
5. **Initial value:** Prefilled query có tải ngay hay chờ debounce? Test khớp quyết định này?
6. **Distinct:** `distinctUntilChanged` so giá trị đã normalize và không vô tình loại Retry/Refresh?
7. **GET policy:** Tất cả GET trong luồng này có đúng nghĩa latest-only? Có read-only/backend semantics phù hợp?
8. **Cancel timing:** Product muốn P1 (sau debounce) hay P2 (ngay khi gõ)? Tests assert **đúng thời điểm**?
9. **Clear input:** Xóa từ khóa có hủy GET và clear result đúng deadline/UX không?
10. **Kết quả thuộc query:** State/DOM có chứa query identity hoặc request ID để nhận diện stale không?

### 24.2. View model và render

11. **State union:** Có hint/loading/success/error rõ và không lẫn HTTP 503 với success empty?
12. **Loading:** Mỗi GET mới phát loading đúng term; request cũ không set loading=false của request mới?
13. **Error boundary:** `catchError` trong inner để outer input stream còn sống sau HTTP lỗi?
14. **Empty state:** GET 200 `[]` hiện “Không có kết quả” mà không báo lỗi?
15. **Error state:** HTTP 503 hiện message an toàn và cho phép user sửa từ khóa/Retry?
16. **Stale data:** Kết quả cũ không ghi đè B sau khi B đã được search intent chấp nhận?
17. **Accessibility:** Input có label, thông báo loading có `role="status"`, lỗi có `role="alert"` khi phù hợp?
18. **One consumer:** Template dùng một `AsyncPipe` alias hoặc một `toSignal`, không nhân đôi cold GET vô ý?
19. **Initial render:** Template xử lý undefined/initial VM đúng ngữ nghĩa khi dùng `toSignal`?
20. **Derived state:** Count/noResults dẫn xuất từ VM, không là writable copies đồng bộ thủ công?

### 24.3. Subscription owner và concurrency

21. **Owner:** Consumer của view có lifetime đúng component/facade, không mặc nhiên chuyển sang root service?
22. **Destroy:** Destroy component khi GET active khiến `TestRequest.cancelled===true` trong cấu hình view-owned?
23. **Debounce teardown:** Destroy trước khi timer hết không tạo request muộn?
24. **No nested subscribe:** Không có `api.search(...).subscribe(...)` bên trong `valueChanges.subscribe(...)`?
25. **Shared/cache:** Nếu dùng `shareReplay`, biết rõ refCount, lifetime, authorization scope và invalidation?
26. **Retry policy:** Retry cùng term tạo intent mới; nút Retry không vô tình gửi last stable term sai label?
27. **Route scope:** Khi route/tenant/customer đổi, có hủy GET sai scope và không hiện cache cũ?
28. **Multi-instance:** Hai panels độc lập không bị một root `switchMap` hủy chéo?
29. **Write separation:** Save/POST/PATCH commands không vô ý chạy qua latest-only search pipeline?
30. **Backend authority:** Client cancellation không bị coi là transaction rollback hoặc cơ chế phân quyền?

### 24.4. Test và báo cáo

31. **Debounce test:** Với `an` t0, `ang` t100, t399 chưa GET, t400 chỉ GET ang?
32. **Overlap test:** Giữ A pending trước B; assert A canceled khi B tới đúng boundary?
33. **Request assertions:** Có `http.expectOne` kiểm tra method, URL, params và request count?
34. **Cancellation assertions:** Có giữ `TestRequest` đã match để assert `cancelled`, không chỉ dựa `http.verify()`?
35. **Marble test:** Có `TestScheduler.run`/`expectSubscriptions` cho A/B và owner teardown?
36. **Recovery test:** HTTP 503 rồi term khác vẫn tạo GET và DOM success?
37. **Normalization test:** Raw query tương đương không tạo GET trùng?
38. **Empty vs error test:** 200 `[]` và 503 có UI khác nhau?
39. **DOM test:** Kết quả B render đúng và course A không xuất hiện dưới query B?
40. **Metrics:** Đếm request starts/cancel/success riêng, không gọi `finalize` là success?
41. **Comparability:** Bảng trước–sau có cùng input timeline và không suy giảm requests thành giảm latency/CPU?
42. **Test isolation:** Mỗi spec có TestBed/HTTP backend mới; timers/requests được cleanup đúng?
43. **Security/privacy:** Không gửi raw search terms, tokens hay URL nhạy cảm vào telemetry không cần thiết?
44. **NgRx guard:** Nếu nhiều sources phát results, reducer kiểm tra requestId/term/scope trước khi update?

### 24.5. Definition of Done cho bài thực hành

Một lời giải đạt khi học viên có thể chứng minh:

- Với **`an` t0 → `ang` t100**, **không có GET an**, **đúng một GET ang tại t400**.
- Khi A pending và B mới vượt debounce, **GET A bị unsubscribe**, B được tạo đúng query và DOM hiển thị dữ liệu B.
- Query dưới ngưỡng phát hint, API không được gọi.
- HTTP 200 mảng rỗng và HTTP 503 được phân biệt; sau 503, query tiếp theo vẫn hoạt động.
- Khi view bị destroy với GET/timer pending, không có callback/request vô chủ sau teardown.
- Thời điểm hủy của **P1** và **P2** được nêu và test khác nhau, không mô tả sai debounce.
- Nếu bổ sung Retry, cùng term vẫn có thể GET lại bằng một intent độc lập.
- Báo cáo số request, cancellation và UI chỉ đưa ra **kết luận trong phạm vi chứng minh của test**, không phóng đại sang backend/performance.

## 25. Tổng kết

Để **xây dựng tìm kiếm có debounce và hủy yêu cầu cũ** trong Angular, hãy tách đúng bốn trách nhiệm. `FormControl.valueChanges` là nguồn input; `normalizeTerm` và `distinctUntilChanged` loại query tương đương; `debounceTime` giảm emissions khi người dùng gõ liên tục; và `switchMap` hủy **subscription của GET không còn phù hợp** khi một search intent mới tới. Typed `SearchVm` mô tả hint, loading, success và error; `AsyncPipe` hoặc `toSignal` sở hữu consumer theo đúng vòng đời view.

Trong bài lab, từ khóa `an` rồi `ang` cách nhau 100 ms chỉ tạo **một GET ang ở t400**; khi `angular` ổn định sau đó, GET ang đang pending bị hủy và GET angular bắt đầu. Điều quan trọng không chỉ là **ít request**, mà là **không để response cũ ghi đè state hiện hành**, không làm stream chết sau lỗi, không báo “không có kết quả” khi server 503 và không để HTTP tiếp tục vô chủ sau destroy.

**Phân biệt timing** là kỹ năng then chốt: đặt `debounceTime` **trước** `switchMap` khiến request cũ chỉ bị hủy khi query mới đã ổn định; đặt `switchMap` **trước timer debounce** khiến GET cũ bị hủy ngay khi raw input thay đổi, nhưng GET mới vẫn đợi 300 ms. Chọn policy theo UX và chứng minh bằng `fakeAsync/tick`, `HttpTestingController` và `TestScheduler.run` — không đoán theo tên operator.

Khi mở rộng sang **Signals, NgRx và nhiều routes/panels**, giữ ranh giới ownership, request identity và state guard rõ ràng. Search GET latest-only có thể được hủy; **Save commands có ACK bắt buộc không thể bị coi là truy vấn tìm kiếm để dùng `switchMap` tùy tiện**. Với phương pháp thử nghiệm có timeline cố định, assertions về HTTP lifecycle và DOM đúng ngữ cảnh, bạn có thể xây dựng luồng tìm kiếm **dễ hiểu, dễ bảo trì và có thể kiểm chứng** trong kiến trúc Angular Reactive Programming.
