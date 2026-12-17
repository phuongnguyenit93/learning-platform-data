# Vị trí operator hủy khi pipeline chứa inner subscription

Trong RxJS, một Observable không nhất thiết chỉ đăng ký vào một nguồn đơn giản. Khi dùng `switchMap`, `mergeMap`, `concatMap` hoặc `exhaustMap`, pipeline có thể mở **inner subscription** tới HTTP, WebSocket, timer hoặc luồng sự kiện. Khi component Angular bị hủy, không đủ để chỉ “ngừng nhận sự kiện từ luồng ngoài” nếu các inner subscription vẫn còn hoạt động. Vị trí đặt `takeUntil`, `takeUntilDestroyed` và các operator quản lý vòng đời quyết định **phạm vi subscription thực sự được ngắt**.

Bài nằm trong chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu của module là tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu lỗi thời và kiểm thử các chuyển đổi trạng thái. Vì vậy, ta không chỉ nhìn cách viết ngắn gọn mà còn theo dõi chính xác: **ai sở hữu subscription nào, lúc nào nó kết thúc, và tài nguyên nào được giải phóng**.

> Quy tắc làm việc: Khi muốn hủy **toàn bộ pipeline đang tiêu thụ**, thường đặt `takeUntil` hoặc `takeUntilDestroyed` **sau operator tạo inner subscription**. Nếu đặt trước, tín hiệu hủy có thể chỉ làm luồng ngoài hoàn tất, trong khi inner hiện tại vẫn sống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả cây subscription gồm **outer** (luồng ngoài) và **inner** (luồng con) của các higher-order operator.
2. Phân biệt **outer complete** với **unsubscribe toàn bộ chuỗi** và lý giải vì sao hai hành vi không tương đương.
3. Dự đoán hậu quả khi đặt `takeUntil` hoặc `takeUntilDestroyed` trước và sau `switchMap`, `mergeMap`, `concatMap`, `exhaustMap`.
4. Thiết kế hai tầng hủy riêng: **hủy request cũ khi đầu vào thay đổi** và **hủy mọi công việc khi consumer biến mất**.
5. Sử dụng `finalize` để quan sát cleanup của inner so với cleanup của toàn pipeline; không nhầm cleanup với thành công.
6. Kết hợp `AsyncPipe`, `toSignal`, `takeUntilDestroyed`, NgRx Effect và `shareReplay` theo đúng quyền sở hữu.
7. Kiểm thử việc hủy bằng fake inner Observable, `Subject`, `HttpTestingController` và các phép kiểm tra teardown thực tế.

## 2. Outer và inner subscription khác nhau thế nào?

Một higher-order operator nhận giá trị từ **outer Observable** rồi tạo một **inner Observable**. Kết quả được phát xuống subscriber phía dưới tùy chính sách của operator.

```ts
import { Subject, switchMap } from 'rxjs';

const selectedId$ = new Subject<string>();

const result$ = selectedId$.pipe(
  switchMap(id => loadDetails$(id)),
);

const subscription = result$.subscribe(console.log);
```

Ở đây `loadDetails$` là hàm minh họa trả một `Observable`. Ba thành phần cần phân biệt:

- `selectedId$` là **outer**: luồng người dùng chọn ID.
- `loadDetails$(id)` là **inner**: tác vụ tải dữ liệu tương ứng ID đó.
- `subscription` là **subscription của consumer** vào toàn bộ output `result$`. Nó bao gồm quyền sở hữu các subscription được tạo bên trong operator.

```mermaid
flowchart TD
    A[Consumer subscription] --> B[switchMap]
    B --> C[Outer: selectedId$]
    B --> D[Inner: loadDetails$ của ID hiện tại]
    C -->|ID mới| B
    B -->|unsubscribe inner cũ| E[Cleanup request ID trước]
    F[Consumer unsubscribe toàn pipeline] --> A
    A -->|teardown| G[Hủy outer và inner còn hoạt động]
```

`switchMap` có hành vi quan trọng: khi outer phát một ID mới, nó **unsubscribe inner cũ** rồi subscribe inner mới. Nhưng khi **outer tự complete**, `switchMap` thường **đợi inner đang hoạt động kết thúc** rồi mới hoàn tất output. Điều này rất khác với việc consumer unsubscribe toàn bộ output.

### 2.1. Hai thuật ngữ không được dùng thay nhau

| Hành vi | Tác động chính | Inner có còn chạy không? |
| --- | --- | --- |
| Outer phát giá trị mới vào `switchMap` | Inner cũ bị unsubscribe, inner mới bắt đầu. | Inner mới chạy; inner cũ đã bị ngắt. |
| Outer phát `complete` | Operator không còn nhận giá trị outer mới. | Với `switchMap`, inner hiện tại có thể tiếp tục đến khi kết thúc. |
| Consumer gọi `unsubscribe()` lên **output cuối** | Đóng toàn bộ cây subscription thuộc consumer đó. | Inner còn hoạt động được unsubscribe. |
| `takeUntil(notifier)` đặt **trước** higher-order operator | Làm output của `takeUntil` complete khi notifier phát. | Higher-order operator có thể chờ inner đang hoạt động. |
| `takeUntil(notifier)` đặt **sau** higher-order operator | Ngắt subscription tới toàn bộ upstream khi notifier phát. | Inner hiện tại của operator bị unsubscribe. |

Bảng này mô tả hành vi các flattening operator thường gặp của RxJS. Đừng suy rằng `complete` của **một nguồn con hoặc nguồn cha** luôn có nghĩa toàn bộ pipeline đã đóng; phải xét **operator đứng giữa**.

## 3. Phản ví dụ cốt lõi: `takeUntil` đặt trước `switchMap`

Giả sử component có `destroy$` và muốn dừng lắng nghe khi component bị hủy:

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

const destroy$ = new Subject<void>();

const result$ = selectedId$.pipe(
  takeUntil(destroy$), // ⚠ Chỉ hoàn tất outer đi vào switchMap.
  switchMap(id => loadDetails$(id)),
);
```

Khi `destroy$.next()`:

1. `takeUntil(destroy$)` chấm dứt phần outer và phát thông báo `complete` tới `switchMap`.
2. `switchMap` hiểu rằng không còn ID mới, **nhưng inner hiện tại vẫn có thể còn hoạt động**.
3. Output `result$` chỉ hoàn tất khi inner còn chạy hoàn tất; nếu inner là `interval` hoặc WebSocket không kết thúc, output có thể tiếp tục mãi.
4. Nếu inner là HTTP chưa xong, request có thể tiếp tục, và kết quả vẫn có thể đi tới subscriber dù component đã ngừng phát ID.

**Mấu chốt:** “Outer hoàn tất” không tương đương với “inner bị hủy”.

### 3.1. Đặt `takeUntil` sau `switchMap`

```ts
const result$ = selectedId$.pipe(
  switchMap(id => loadDetails$(id)),
  takeUntil(destroy$), // ✅ Scope hủy bao trùm cả switchMap.
);
```

Khi notifier phát, `takeUntil` kết thúc output của mình và unsubscribe subscription upstream đến `switchMap`. `switchMap` tiến hành teardown cả outer và inner hiện tại.

```text
Sai phạm vi:
selectedId$ ── takeUntil(destroy$) ── switchMap(HTTP$) ── consumer
               ^ stop tại đây        ^ inner có thể còn sống

Đúng phạm vi:
selectedId$ ── switchMap(HTTP$) ── takeUntil(destroy$) ── consumer
                               ^ hủy toàn chuỗi upstream
```

Lưu ý khi chỉ dùng `takeUntil`: **notifier phải phát ít nhất một giá trị** để kích hoạt hủy. Nếu notifier chỉ `complete()` mà chưa phát `next()`, `takeUntil` không dừng nguồn. Tương tự, nếu notifier báo lỗi thì lỗi của notifier được chuyển ra output, chứ không phải một lần hủy thành công thông thường.

### 3.2. Đặt sau operator *cuối cùng* tạo inner thuộc scope cần hủy

Trong pipeline có nhiều cấp higher-order:

```ts
const work$ = selectedProjectId$.pipe(
  switchMap(projectId => timer(0, 5000).pipe(
    exhaustMap(() => api.getSummary(projectId)),
  )),
  takeUntil(destroy$),
);
```

`takeUntil(destroy$)` ở cuối bao phủ cả outer `selectedProjectId$`, timer bên trong `switchMap` và request HTTP bên trong `exhaustMap`. Khi component bị hủy, mọi subscription thuộc cây này được đóng.

Nếu đặt `takeUntil(destroy$)` trước `switchMap`, timer phía trong có thể sống vô hạn. Đây là lỗi nghiêm trọng hơn một HTTP chậm, bởi timer còn tiếp tục khởi tạo các lần HTTP tiếp theo sau khi view biến mất.

## 4. Vì sao lỗi này cũng xuất hiện với `mergeMap`, `concatMap` và `exhaustMap`?

Các operator *flattening* đều subscribe inner Observable, nhưng chúng không có cùng chính sách khi outer phát giá trị mới.

| Operator | Khi outer phát giá trị mới | Khi outer complete còn inner active | Khi **output bị unsubscribe** |
| --- | --- | --- | --- |
| `switchMap` | Hủy inner cũ, bắt đầu inner mới. | Đợi inner hiện tại hoàn tất. | Hủy inner đang hoạt động. |
| `mergeMap` | Bắt đầu thêm inner, có thể chạy nhiều inner song song. | Đợi mọi inner đang hoạt động và các công việc đệm hoàn tất. | Hủy các inner đang hoạt động và không xử lý tiếp hàng đợi. |
| `concatMap` | Đưa công việc mới vào hàng đợi nếu inner hiện tại chưa kết thúc. | Đợi inner và các công việc đã xếp hàng hoàn tất. | Hủy inner hiện tại, loại bỏ những công việc còn trong queue. |
| `exhaustMap` | Bỏ qua outer mới khi inner hiện tại còn chạy. | Đợi inner hiện tại hoàn tất. | Hủy inner đang hoạt động. |

Do đó, anti-pattern tương tự có thể xuất hiện:

```ts
actions$.pipe(
  takeUntil(destroy$),
  mergeMap(action => openLongRunningConnection$(action)),
).subscribe();
```

Khi outer bị complete bởi notifier, các kết nối đã mở bằng `mergeMap` **không tự động bị ngắt chỉ vì outer đã dừng**. Nếu một inner không bao giờ complete, chuỗi kết quả cũng có thể không complete.

Đặt operator dọn vòng đời ở cuối scope:

```ts
actions$.pipe(
  mergeMap(action => openLongRunningConnection$(action)),
  takeUntil(destroy$),
).subscribe();
```

Khi notifier phát, subscription tới toàn chuỗi bị đóng. Tuy nhiên, **không dùng `mergeMap` chỉ vì đã có cleanup đúng**: nếu có nhiều kết nối đang hoạt động cùng lúc, điều đó có thể trái nhu cầu nghiệp vụ. Việc chọn flattening operator và việc đặt cleanup là **hai quyết định độc lập**.

### 4.1. Tình huống `concatMap` có hàng đợi

```text
Outer:       A ---- B ---- C -------- complete
concatMap:   |---- inner A ----|
                              |---- inner B ----|
                                                 |---- inner C ----|

Nếu takeUntil đặt trước concatMap ở lúc B đang chờ:
- Outer không nhận thêm công việc mới.
- Inner A còn chạy và B (đã xếp hàng) vẫn có thể được xử lý.

Nếu takeUntil đặt sau concatMap:
- Toàn output được đóng.
- Inner A đang chạy bị hủy, B và C chưa bắt đầu bị loại khỏi hàng đợi.
```

Đối với **lệnh ghi quan trọng** phải được gửi hết và đúng thứ tự, hủy cả queue có thể không phù hợp. Lúc đó cần một owner bền vững hơn component và một chính sách nghiệp vụ rõ về “ngắt UI” khác với “ngắt công việc”. Đừng chuyển queue vào root service rồi bỏ cleanup chỉ để che một vấn đề vòng đời.

## 5. Hai tầng hủy: đổi đầu vào và kết thúc consumer

Trong Angular thường có **hai lý do hủy**:

1. **Truy vấn cũ không còn hợp lệ**: người dùng chọn ID mới. Ví dụ `switchMap` hủy inner request trước.
2. **Consumer không còn tồn tại**: component bị hủy hoặc người dùng rời tính năng. Ví dụ `AsyncPipe`, `takeUntilDestroyed` hoặc explicit unsubscribe dừng toàn cây.

```mermaid
flowchart LR
    A[selectedId$] --> B[switchMap]
    B --> C[HTTP theo ID]
    D[ID mới] -->|switchMap xử lý| E[Hủy HTTP của ID cũ]
    F[DestroyRef bị hủy] --> G[takeUntilDestroyed ở cuối]
    G -->|unsubscribe upstream| B
    B -->|teardown| H[Hủy HTTP hiện hành]
```

Một thiết kế đúng cần thỏa cả hai:

```ts
this.selectedId$.pipe(
  distinctUntilChanged(),
  switchMap(id => this.api.getById(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(data => this.consume(data));
```

Đoạn này giả định đang ở trong class Angular đã inject `DestroyRef`, đã khai báo `selectedId$`, `api` và `consume`. `switchMap` phụ trách hủy dữ liệu lỗi thời khi ID đổi; `takeUntilDestroyed` ở cuối phụ trách hủy cả cây khi context kết thúc.

`takeUntilDestroyed` **không tự hủy request khi ID đổi**. `switchMap` **không tự ngắt khi view bị hủy** nếu không có consumer cleanup hoặc điểm unsubscribe phù hợp. Hai cơ chế bổ sung cho nhau.

### 5.1. Tránh nhầm lẫn giữa `unsubscribe()` và `complete()`

Khi một consumer gọi `subscription.unsubscribe()` trực tiếp lên subscription cuối cùng, đây là lệnh đóng toàn cây subscription. Observer **không tự nhận** callback `complete` vì lệnh hủy.

Khi `takeUntil(notifier)` nhận giá trị, output **phía sau `takeUntil`** có thể nhận một thông báo `complete` do operator chủ động phát, nhưng operator cũng unsubscribe upstream để dọn tài nguyên. Vì vậy callback `subscribe({ complete })` của output có thể chạy trong trường hợp `takeUntil` hủy, dù đó không phải thành công của HTTP. Không dùng callback `complete` để kết luận giao dịch đã thành công.

## 6. Angular: dùng `takeUntilDestroyed` đúng phạm vi

`takeUntilDestroyed` nằm trong `@angular/core/rxjs-interop`. Operator này sử dụng `DestroyRef` để dừng chuỗi khi injection context tương ứng bị hủy.

### 6.1. Mẫu component có side effect thủ công

```ts
import { Component, DestroyRef, InjectionToken, inject } from '@angular/core';
import { FormControl } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { EMPTY, Observable, distinctUntilChanged, map, switchMap } from 'rxjs';

interface Profile {
  readonly id: string;
  readonly displayName: string;
}

interface ProfileApi {
  getById(id: string): Observable<Profile>;
}

const PROFILE_API = new InjectionToken<ProfileApi>('PROFILE_API');

@Component({
  selector: 'app-profile-status',
  standalone: true,
  template: '<p>Xem trạng thái hồ sơ trong log.</p>',
})
export class ProfileStatusComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly api = inject(PROFILE_API);

  readonly selectedId = new FormControl('', { nonNullable: true });

  constructor() {
    this.selectedId.valueChanges.pipe(
      map(id => id.trim()),
      distinctUntilChanged(),
      // ID rỗng cũng phải hủy inner cũ, dù không gọi HTTP mới.
      switchMap(id => id ? this.api.getById(id) : EMPTY),
      takeUntilDestroyed(this.destroyRef), // Sau switchMap.
    ).subscribe(profile => {
      console.log('Hồ sơ hiện hành:', profile.displayName);
    });
  }
}
```

Đoạn mã là khung minh họa: ứng dụng cần cung cấp provider ánh xạ token `PROFILE_API` đến implementation của API thực tế. `takeUntilDestroyed(this.destroyRef)` nhận `DestroyRef` tường minh, nên không phụ thuộc việc lời gọi operator có diễn ra ngay trong constructor hay không. Đặc biệt, không đặt `filter(id => !!id)` trước `switchMap`: nếu người dùng xóa ID, `switchMap` sẽ không nhận giá trị rỗng để hủy request của ID trước. Với side effect chỉ nhằm hiển thị dữ liệu, ưu tiên chuyển sang một Observable khai báo rồi dùng `AsyncPipe` thay vì subscribe thủ công.

Nếu code tạo subscription trong một hàm `start()` được gọi nhiều lần, `takeUntilDestroyed` **không ngăn tạo nhiều subscription song song**. Phải định nghĩa một phiên tiêu thụ duy nhất hoặc lưu/đóng subscription của phiên trước.

### 6.2. Mẫu sai thường gặp

```ts
this.selectedId.valueChanges.pipe(
  takeUntilDestroyed(this.destroyRef), // ⚠ Trước inner.
  switchMap(id => this.api.getById(id)),
).subscribe(profile => this.consume(profile));
```

Khi destroy, phần `valueChanges` đi vào `switchMap` complete. Nếu HTTP hiện tại chưa xong, `switchMap` có thể tiếp tục giữ inner tới khi HTTP complete/error. Trong khoảng đó, callback `consume` vẫn có thể nhận dữ liệu sau khi component đã bị destroy.

Sửa bằng cách **đưa operator dọn xuống cuối cây**:

```ts
this.selectedId.valueChanges.pipe(
  switchMap(id => this.api.getById(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(profile => this.consume(profile));
```

Một lần nữa, nếu `getById` trả về Promise được bọc bằng `from(promise)`, unsubscribe có thể chỉ ngừng chuyển giá trị xuống consumer chứ **không tự hủy được công việc Promise gốc**. Khả năng hủy request bên dưới phụ thuộc API được gọi.

## 7. Khi dùng `AsyncPipe` hoặc `toSignal`: không cần subscribe thủ công

Với dữ liệu để render, Angular đã có consumer quản lý vòng đời.

### 7.1. `AsyncPipe` sở hữu subscription cuối

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { distinctUntilChanged, of, startWith, switchMap } from 'rxjs';

@Component({
  selector: 'app-profile-view',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <input [formControl]="selectedId" placeholder="Mã hồ sơ" />
    @if (profile$ | async; as profile) {
      <p>{{ profile.displayName }}</p>
    } @else {
      <p>Không có hồ sơ để hiển thị.</p>
    }
  `,
})
export class ProfileViewComponent {
  private readonly api = inject(ProfileApiService);

  readonly selectedId = new FormControl('', { nonNullable: true });

  readonly profile$ = this.selectedId.valueChanges.pipe(
    startWith(this.selectedId.value),
    distinctUntilChanged(),
    switchMap(id => id ? this.api.getById(id) : of(null)),
  );
}
```

`ProfileApiService` là service giả định cung cấp `getById(id): Observable<Profile>`. `AsyncPipe` tạo subscription cho `profile$` khi view hiển thị và unsubscribe khi view bị hủy hoặc biểu thức Observable đổi. Unsubscribe từ **output cuối** ngắt cả `switchMap` và HTTP còn chờ. Không cần thêm `takeUntilDestroyed` chỉ để bảo vệ cùng một subscription này.

Một điểm khác: biểu thức `@if (profile$ | async; as profile)` xem `null` là falsy nên render nhánh else; ở đây đó là chủ ý. Nếu kiểu dữ liệu có giá trị hợp lệ `0` hoặc `false`, nên kiểm tra null tường minh thay vì dùng truthiness.

### 7.2. `toSignal`

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong field initializer có injection context:
readonly profile = toSignal(this.profile$, { initialValue: null });
```

`toSignal` đăng ký ngay khi được tạo và mặc định hủy subscription theo injection context tương ứng. Không tạo `toSignal` liên tiếp trong một `computed` hay event handler để đọc cùng một luồng lạnh, vì mỗi cầu nối có thể tạo subscription/HTTP độc lập.

Nếu đã dùng một service root để chia sẻ dữ liệu lâu dài, cần xem **scope của context sở hữu `toSignal`**: context root có vòng đời lâu hơn component. Cleanup của root service không phải cleanup của từng view.

## 8. Ví dụ thực tế: polling theo ID có hai cấp inner

Một màn hình giám sát job tải trạng thái mỗi 5 giây. Người dùng có thể chuyển job khi HTTP còn chạy, và component có thể bị hủy khi timer vẫn hoạt động.

Thiết kế yêu cầu:

- **Đổi job:** dừng timer và HTTP của job cũ, bắt đầu job mới.
- **Trong một job:** không tạo thêm request nếu request trước chưa xong.
- **Hủy view:** đóng mọi subscription do view sở hữu.
- **Lỗi HTTP:** phát state lỗi và cho phép tick sau tiếp tục; không làm chết toàn chuỗi.
- **Dữ liệu đúng khóa:** state luôn mang `jobId` của request tạo nó.

### 8.1. API và state

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type JobSummary = Readonly<{
  active: number;
  completed: number;
}>;

export type JobView =
  | Readonly<{ kind: 'none' }>
  | Readonly<{ kind: 'loading'; jobId: string }>
  | Readonly<{ kind: 'ready'; jobId: string; data: JobSummary }>
  | Readonly<{ kind: 'error'; jobId: string; message: string }>;

@Injectable({ providedIn: 'root' })
export class JobApi {
  private readonly http = inject(HttpClient);

  getSummary(jobId: string): Observable<JobSummary> {
    return this.http.get<JobSummary>(
      '/api/jobs/' + encodeURIComponent(jobId) + '/summary',
    );
  }
}
```

`JobSummary` là dữ liệu response minh họa, giả định backend cung cấp hai trường số với contract ổn định. Ứng dụng cần khai báo `provideHttpClient()` hoặc cấu hình HTTP tương đương.

### 8.2. Component: `switchMap` ngoài, `exhaustMap` trong

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import {
  catchError,
  distinctUntilChanged,
  exhaustMap,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

// JobApi, JobSummary, JobView đã được khai báo ở trên.

@Component({
  selector: 'app-job-monitor',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (view$ | async; as view) {
      @switch (view.kind) {
        @case ('none') {
          <p>Chưa có mã job.</p>
        }
        @case ('loading') {
          <p>Đang tải job {{ view.jobId }}...</p>
        }
        @case ('ready') {
          <p>Job {{ view.jobId }}: {{ view.data.active }} đang chạy.</p>
        }
        @case ('error') {
          <p>Job {{ view.jobId }}: {{ view.message }}</p>
        }
      }
    }
  `,
})
export class JobMonitorComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(JobApi);

  readonly view$ = this.route.paramMap.pipe(
    map(params => params.get('jobId')),
    distinctUntilChanged(),
    switchMap(jobId => {
      if (!jobId) {
        return of<JobView>({ kind: 'none' });
      }

      return timer(0, 5000).pipe(
        exhaustMap(() => this.api.getSummary(jobId).pipe(
          map((data): JobView => ({
            kind: 'ready',
            jobId,
            data,
          })),
          catchError(() => of<JobView>({
            kind: 'error',
            jobId,
            message: 'Không thể tải trạng thái.',
          })),
          startWith({ kind: 'loading', jobId } as JobView),
        )),
      );
    }),
  );
}
```

**Cây subscription có hai cấp:**

```text
AsyncPipe subscription (đầu ra cuối)
└── route.paramMap (outer)
    └── switchMap theo jobId
        └── timer(0, 5000) của job hiện tại
            └── exhaustMap theo tick
                └── HttpClient.getSummary(jobId)
```

`AsyncPipe` unsubscribe output cuối khi view bị hủy, nên RxJS đi ngược cây và dọn timer, HTTP còn hoạt động và subscription router.

### 8.3. Vì sao không đặt `takeUntilDestroyed` trước `switchMap` trong ví dụ này?

Nếu sửa thành:

```ts
this.route.paramMap.pipe(
  takeUntilDestroyed(this.destroyRef), // ⚠ Ngoài scope inner.
  switchMap(params => timer(0, 5000).pipe(
    exhaustMap(() => this.api.getSummary(params.get('jobId')!)),
  )),
);
```

thì khi `DestroyRef` bị hủy, chỉ luồng `paramMap` phía trước phát complete vào `switchMap`. Inner `timer` là luồng **không tự complete**, vì vậy có thể giữ cây polling sống tiếp nếu output vẫn đang có subscription độc lập (chẳng hạn code đã `subscribe()` thủ công mà không hủy output cuối).

Trong **template dùng `AsyncPipe`**, bản thân pipe còn unsubscribe output khi view bị hủy, nên ở trường hợp đó `AsyncPipe` đã giải quyết cleanup. Lỗi đặt `takeUntilDestroyed` sai vị trí trở nên rõ nhất khi **code subscribe thủ công** và kỳ vọng operator đó là cơ chế dọn duy nhất. Đừng vì `AsyncPipe` che được hậu quả mà coi cách đặt operator sai là an toàn để tái sử dụng ở mọi context.

Với bản subscribe thủ công, đặt `takeUntilDestroyed(this.destroyRef)` **sau `switchMap`**, không phải trước:

```ts
this.route.paramMap.pipe(
  map(params => params.get('jobId')),
  switchMap(jobId => jobId
    ? timer(0, 5000).pipe(
        exhaustMap(() => this.api.getSummary(jobId)),
      )
    : of(null)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(value => this.handle(value));
```

Đoạn cuối giả định ở trong class đã inject `DestroyRef` và khai báo `handle`. Việc chặn ID rỗng đã được mô hình hóa bằng `of(null)`; không cần dấu `!` cho khóa chưa được xác thực. Nếu có nhiều lần gọi cùng một hàm tạo subscription, vẫn cần quản lý tính duy nhất của phiên đăng ký.

## 9. `finalize` theo đúng scope: inner và toàn pipeline

`finalize` hữu ích để kiểm tra khi nào request A bị hủy vì chọn B và khi nào toàn màn hình kết thúc. Vị trí của nó có ý nghĩa giống việc đặt operator hủy: callback thuộc **subscription của đoạn luồng nơi nó được gắn**.

```ts
import { finalize, switchMap } from 'rxjs';

const result$ = selectedId$.pipe(
  switchMap(id => api.getById(id).pipe(
    finalize(() => console.log('inner ended:', id)),
  )),
  finalize(() => console.log('whole consumer chain ended')),
);
```

| Sự kiện | `finalize` inner | `finalize` sau `switchMap` |
| --- | --- | --- |
| Request A complete | Chạy cho A. | Chưa chạy nếu outer còn hoạt động. |
| Chọn B khi A còn chờ | Chạy cho A do `switchMap` hủy inner. | Chưa chạy. |
| Consumer unsubscribe trong lúc B chờ | Chạy cho B. | Chạy cho toàn pipeline. |
| Outer tự complete khi B đang chờ | Chưa chạy cho tới khi B kết thúc hoặc output bị hủy. | Cũng đợi B kết thúc hoặc output bị hủy. |

Không dùng `finalize(() => loading = false)` của **mọi inner request** để điều khiển một cờ loading toàn cục mà không biết request nào còn hiện hành. Cleanup của A có thể tác động spinner của B. Thay vào đó, phát các trạng thái `loading(id)`, `ready(id, data)` và `error(id)` theo khóa, như ví dụ polling ở trên.

**`finalize` không hủy nguồn.** Nó chỉ chạy khi subscription đã đến điểm kết thúc; nếu inner là timer vô hạn và không có cleanup được kích hoạt, `finalize` của inner cũng sẽ không tự chạy.

### 9.1. `catchError` bên trong hay bên ngoài flattening operator?

```ts
// Nên dùng khi một request lỗi nhưng luồng chọn ID phải tiếp tục.
const stable$ = selectedId$.pipe(
  switchMap(id => api.getById(id).pipe(
    catchError(() => of({ kind: 'error', id } as const)),
  )),
  takeUntil(destroy$),
);
```

Lỗi request được chuyển thành một giá trị state trong inner, nên outer vẫn sẵn sàng nhận ID mới. Nếu đặt `catchError` ngoài cùng và thay bằng một Observable hữu hạn như `of(errorState)`, chuỗi ngoài có thể hoàn tất, khiến những lần chọn ID tiếp theo không còn được xử lý.

Với hệ thống yêu cầu lỗi phải làm dừng toàn feature, có thể cố ý để error truyền ra; nhưng khi đó phải ghi rõ hợp đồng và đảm bảo cleanup qua đường lỗi.

## 10. `shareReplay`, multicasting và quyền sở hữu subscription

Một service có thể chia sẻ remote stream giữa nhiều component. Khi đó, việc đặt `takeUntilDestroyed` ở component **chỉ ngắt subscription của component**, chưa chắc ngắt nguồn upstream đang chia sẻ:

```ts
readonly sharedUpdates$ = connectToUpdates$().pipe(
  shareReplay({ bufferSize: 1, refCount: false }),
);
```

Nếu `connectToUpdates$()` là nguồn dài hạn và `refCount: false`, subscription upstream có thể tiếp tục sống sau khi tất cả consumer rời đi. Đặt `takeUntilDestroyed` ở cuối pipeline của từng consumer không thay đổi chính sách giữ upstream của `shareReplay`.

Với mục tiêu “dừng nguồn khi không còn consumer”, cân nhắc:

```ts
readonly sharedUpdates$ = connectToUpdates$().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Khi consumer cuối cùng rời đi, `refCount: true` cho phép unsubcribe upstream đang hoạt động. Đối với nguồn HTTP hữu hạn đã complete, `shareReplay` có ngữ nghĩa cache sau hoàn tất; `refCount` không có nghĩa mọi subscriber mới luôn tạo request mới. Phải xác định riêng thời hạn cache và chính sách refresh.

### 10.1. Trước và sau operator chia sẻ

```ts
const shared$ = source$.pipe(
  finalize(() => console.log('upstream ended')),
  share(),
);

const consumer$ = shared$.pipe(
  finalize(() => console.log('one consumer ended')),
);
```

`finalize` trước `share` quan sát **upstream subscription chung**; `finalize` sau `share` quan sát **mỗi consumer**. Hai consumer cùng dùng một upstream thì consumer A có thể rời đi mà upstream vẫn cần phục vụ B. Không dùng cleanup của consumer A để đóng kết nối toàn cục của service.

### 10.2. Đặt lifecycle theo scope thích hợp

- **Component-scoped:** request, timer hoặc listener chỉ phục vụ view đó; dùng `AsyncPipe`/`toSignal`/`takeUntilDestroyed` theo context của view.
- **Feature-scoped:** polling hoặc socket phục vụ một nhóm màn hình; feature service hoặc NgRx Effect có action dừng tương ứng.
- **Application-scoped:** nguồn cần sống lâu như kết nối quản lý bởi root service; consumer chỉ ngừng lắng nghe, không tự đóng toàn bộ nguồn.

Một root service sống lâu có thể hợp lệ khi chủ ý làm việc liên tục. Vấn đề không phải “mọi subscription dài đều leak” mà là **vòng đời thực tế không khớp với vòng đời mong muốn**.

## 11. NgRx Effect: hủy theo action và theo scope Effect

NgRx Effect có outer là luồng action dài hạn. Với mỗi action chọn job, Effect có thể tạo inner polling hoặc HTTP. Nếu một action `closed` cần hủy phiên, ta phải đặt `takeUntil` **bên trong scope phiên** hoặc dùng outer operator hủy toàn phiên theo cơ chế có chủ đích.

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { of, timer } from 'rxjs';
import {
  catchError,
  exhaustMap,
  map,
  switchMap,
  takeUntil,
} from 'rxjs/operators';

@Injectable()
export class JobEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(JobApi);

  readonly watch$ = createEffect(() => this.actions$.pipe(
    ofType(JobActions.opened),
    switchMap(({ jobId }) =>
      timer(0, 5000).pipe(
        exhaustMap(() => this.api.getSummary(jobId).pipe(
          map(data => JobApiActions.loaded({ jobId, data })),
          catchError(() =>
            of(JobApiActions.loadFailed({ jobId })),
          ),
        )),
        takeUntil(this.actions$.pipe(
          ofType(JobActions.closed),
        )),
      ),
    ),
  ));
}
```

Các action giả định đã được khai báo trong feature: `opened({jobId})`, `closed()`, `loaded({jobId,data})`, `loadFailed({jobId})`. Ví dụ dùng `takeUntil` **sau `exhaustMap` và trong phiên polling**, nên `closed` hủy cả timer và request hiện tại. `switchMap` trên `opened` thay thế phiên job cũ khi người dùng mở job mới.

Nếu chỉ đặt `takeUntil(closed$)` **trước `exhaustMap`** bên trong timer, tín hiệu đóng có thể chỉ hoàn tất timer nhưng để HTTP đang chạy tiếp. Với các inner là kết nối dài hạn, hậu quả còn nghiêm trọng hơn.

Một phiên bản ứng dụng thực tế có thể cần `closed({jobId})` hoặc token phiên để action đóng một màn hình không vô tình hủy job khác. Không gọi `.subscribe()` trực tiếp bên trong `createEffect` cho một công việc mà Effect nên quản lý; như vậy sẽ mất quyền hủy được khai báo bằng pipeline.

## 12. Kiểm thử đặt operator: chứng minh bằng teardown

Nên kiểm thử **điều xảy ra với inner subscription** thay vì chỉ xem outer còn nhận event hay không. Dùng một fake inner Observable có teardown để biết nó thực sự bị unsubscribe.

### 12.1. Sai vị trí: outer hoàn tất nhưng inner chưa bị hủy

```ts
import { Observable, Subject, switchMap, takeUntil } from 'rxjs';

describe('vị trí takeUntil', () => {
  it('đặt trước switchMap vẫn giữ inner đang chạy', () => {
    const keys$ = new Subject<string>();
    const stop$ = new Subject<void>();
    const released: string[] = [];
    let completed = false;

    function inner(key: string): Observable<number> {
      return new Observable<number>(() => {
        // Không next, không complete; chỉ dọn khi unsubscribe.
        return () => { released.push(key); };
      });
    }

    const subscription = keys$.pipe(
      takeUntil(stop$), // Sai phạm vi cleanup của inner.
      switchMap(inner),
    ).subscribe({
      complete: () => { completed = true; },
    });

    keys$.next('A');
    stop$.next();

    expect(released).toEqual([]);
    expect(completed).toBeFalse();
    expect(subscription.closed).toBeFalse();

    // Dọn thủ công để test không giữ subscription mở.
    subscription.unsubscribe();

    expect(released).toEqual(['A']);
  });
});
```

Test cố ý không cho inner complete. Sau khi `stop$.next()`, outer tới `switchMap` đã hoàn tất, nhưng subscription cuối vẫn **chưa đóng** vì inner đang chạy.

### 12.2. Đúng vị trí: hủy cả inner

```ts
it('đặt sau switchMap hủy inner ngay khi notifier phát', () => {
  const keys$ = new Subject<string>();
  const stop$ = new Subject<void>();
  const released: string[] = [];
  let completed = false;

  function inner(key: string): Observable<number> {
    return new Observable<number>(() =>
      () => { released.push(key); }
    );
  }

  const subscription = keys$.pipe(
    switchMap(inner),
    takeUntil(stop$), // Bao phủ toàn cây.
  ).subscribe({
    complete: () => { completed = true; },
  });

  keys$.next('A');
  stop$.next();

  expect(released).toEqual(['A']);
  expect(completed).toBeTrue();
  expect(subscription.closed).toBeTrue();

  subscription.unsubscribe(); // Không teardown thêm lần nữa.
  expect(released).toEqual(['A']);
});
```

Hành vi cần kiểm chứng không chỉ là `completed` mà còn là `released`, biểu diễn cleanup thật của inner.

### 12.3. `switchMap` tự hủy request trước khi ID mới được dùng

```ts
it('ID mới hủy inner cũ; hủy consumer hủy inner mới', () => {
  const selectedId$ = new Subject<string>();
  const released: string[] = [];

  const makeInner = (id: string) => new Observable<string>(() =>
    () => { released.push(id); }
  );

  const subscription = selectedId$.pipe(
    switchMap(makeInner),
  ).subscribe();

  selectedId$.next('A');
  expect(released).toEqual([]);

  selectedId$.next('B');
  expect(released).toEqual(['A']);

  subscription.unsubscribe();
  expect(released).toEqual(['A', 'B']);
});
```

Bài test chứng minh **hủy khi outer có ID mới** và **hủy khi consumer đóng** là hai đường teardown khác nhau nhưng đều quản lý cùng một inner subscription.

### 12.4. Kiểm thử `mergeMap` có nhiều inner

```ts
import { mergeMap } from 'rxjs';

it('dừng toàn bộ các inner đang chạy của mergeMap', () => {
  const source$ = new Subject<number>();
  const stop$ = new Subject<void>();
  const ended: number[] = [];

  const subscription = source$.pipe(
    mergeMap(id => new Observable<number>(() =>
      () => { ended.push(id); }
    )),
    takeUntil(stop$),
  ).subscribe();

  source$.next(1);
  source$.next(2);
  source$.next(3);
  stop$.next();

  expect(ended.sort((a, b) => a - b)).toEqual([1, 2, 3]);
  expect(subscription.closed).toBeTrue();
});
```

Không cần dựa vào **thứ tự teardown giữa các inner** để kiểm chứng invariant “tất cả inner đã được dọn”; sắp xếp ID trước khi so sánh.

### 12.5. Angular HTTP: request bị hủy khi đổi route và khi destroy

Dùng `HttpTestingController` để xác nhận request HTTP đang chờ được unsubscribe phía client:

```ts
import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ActivatedRoute, convertToParamMap, ParamMap } from '@angular/router';
import { Subject } from 'rxjs';

describe('JobMonitorComponent', () => {
  let routeParams$: Subject<ParamMap>;
  let fixture: ComponentFixture<JobMonitorComponent>;
  let http: HttpTestingController;

  beforeEach(() => {
    routeParams$ = new Subject<ParamMap>();
    TestBed.configureTestingModule({
      imports: [JobMonitorComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: routeParams$.asObservable() },
        },
      ],
    });

    fixture = TestBed.createComponent(JobMonitorComponent);
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges(); // AsyncPipe subscribe vào view$.
  });

  afterEach(() => {
    fixture.destroy();
    http.verify();
  });

  it('hủy job A khi chọn B, hủy B khi component bị destroy', fakeAsync(() => {
    routeParams$.next(convertToParamMap({ jobId: 'A' }));
    tick(0);
    fixture.detectChanges();

    const requestA = http.expectOne('/api/jobs/A/summary');

    routeParams$.next(convertToParamMap({ jobId: 'B' }));
    tick(0);
    fixture.detectChanges();

    expect(requestA.cancelled).toBeTrue();
    const requestB = http.expectOne('/api/jobs/B/summary');

    fixture.destroy();
    expect(requestB.cancelled).toBeTrue();
  }));
});
```

`expectOne` lấy đúng request của mỗi job; `cancelled` cho biết subscription tới request đã bị hủy trong bộ test HTTP. Đây là bằng chứng ở **phía client**. Một backend thực có thể đã nhận request và vẫn xử lý nó; không suy ra nghiệp vụ đã rollback chỉ từ `cancelled === true`.

### 12.6. Ma trận test nên có trước khi triển khai

| Trường hợp | Dấu hiệu cần kiểm tra |
| --- | --- |
| `takeUntil` trước `switchMap` với inner vô hạn | Outer ngừng nhưng inner chưa được teardown. |
| `takeUntil` sau `switchMap` | Inner bị teardown ngay khi notifier phát. |
| `mergeMap` có nhiều inner | Ngắt output cuối hủy mọi inner đang hoạt động. |
| `concatMap` có inner đang chạy và queue | Ngắt output hủy inner, không xử lý các công việc chưa bắt đầu. |
| `exhaustMap` dùng timer | Ngắt output hủy timer và request đang chạy. |
| ID A đổi sang B | Request A không thể tạo state của B; callback cleanup A chạy. |
| Component bị hủy trong lúc HTTP B đang chờ | HTTP B bị unsubscribe; consumer không nhận update sau destroy. |
| HTTP lỗi được xử lý trong inner | Outer vẫn nhận sự kiện mới; không cần subscribe lại thủ công. |
| Dùng `shareReplay` ở service | Cleanup consumer không vô tình ngắt upstream còn có consumer; refCount phù hợp. |
| Notifier chỉ complete, không next | `takeUntil` không tự hủy nguồn. |

## 13. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đặt `takeUntilDestroyed` trước `switchMap` | Outer complete nhưng request/timer inner có thể còn sống. | Đặt ở cuối pipeline chứa higher-order operator. |
| Đặt `takeUntil` trước `mergeMap` | Các inner đã mở có thể tiếp tục hoạt động. | Hủy ở output cuối nếu muốn ngắt toàn cây. |
| Đặt `takeUntil` trước `concatMap` | Các công việc đã queue có thể còn được xử lý sau lệnh stop. | Hủy sau `concatMap` nếu policy là bỏ cả queue. |
| Đặt `takeUntil` trước `exhaustMap` | Inner đang chạy vẫn có thể tiếp tục tới khi hoàn tất. | Hủy sau `exhaustMap`. |
| Gọi `destroy$.complete()` nhưng quên `destroy$.next()` | `takeUntil` không có tín hiệu kích hoạt. | Phát giá trị rồi complete, hoặc dùng `takeUntilDestroyed`. |
| Chỉ dùng `takeUntilDestroyed` để xử lý thay đổi ID | Request cũ không bị hủy khi ID mới đến trong lúc component còn sống. | Dùng `switchMap` hoặc chính sách hủy riêng cho đầu vào. |
| Tin rằng `switchMap` sẽ tự cleanup khi outer complete | Inner có thể tiếp tục đến khi kết thúc. | Hủy output cuối qua consumer lifecycle. |
| Dùng `switchMap` cho lệnh ghi cần thực thi đủ | Hủy subscription phía client không bảo đảm backend hoàn tác. | Chọn `concatMap`, `exhaustMap` hoặc mô hình command owner theo nghiệp vụ. |
| Dùng `finalize` như operator tự hủy | Callback không chạy nếu subscription không bao giờ kết thúc. | Có cơ chế stop/unsubscribe thật sự. |
| Dùng một `loading = false` trong mọi inner `finalize` | Cleanup request cũ có thể tắt spinner request mới. | State mang khóa/requestId và từng trạng thái hợp lệ. |
| `shareReplay` giữ upstream dài hạn không giới hạn | Nguồn vẫn chạy khi không còn consumer. | Dùng `refCount: true` hoặc explicit ownership/stop. |
| Mỗi lần click gọi thêm `subscribe()` mà không lưu subscription | Nhiều nguồn chạy trùng và cleanup khó theo dõi. | Tạo một stream action hoặc quản lý phiên subscribe có chủ đích. |
| Dùng `AsyncPipe` và `toSignal` cho cùng cold HTTP không chia sẻ | Có thể tạo các HTTP subscriptions độc lập. | Một consumer chính hoặc chia sẻ nguồn có vòng đời rõ. |

## 14. Bài thực hành: giám sát công việc theo dự án

Một ứng dụng Angular có danh sách dự án. Khi người dùng chọn dự án, ứng dụng theo dõi tiến độ bằng timer mỗi 4 giây và gọi API `GET /api/projects/{projectId}/progress`. Một HTTP request có thể mất 6 giây. Người dùng có thể chuyển dự án, tạm dừng theo dõi, hoặc rời trang.

### Dữ kiện tình huống

| Mốc | Sự kiện |
| --- | --- |
| `t = 0s` | Mở dự án A, timer phát tick đầu và gọi HTTP A#1. |
| `t = 4s` | Tick mới khi HTTP A#1 vẫn chờ. |
| `t = 6s` | HTTP A#1 trả về thành công. |
| `t = 8s` | Tick tiếp theo; gọi HTTP A#2. |
| `t = 9s` | Người dùng chọn dự án B khi HTTP A#2 chưa xong. |
| `t = 10s` | Người dùng tắt theo dõi khi HTTP B#1 còn chờ. |
| `t = 13s` | Người dùng bật lại theo dõi dự án B. |
| `t = 15s` | Người dùng rời màn hình khi B đang theo dõi. |

Các mốc tính bằng giây tương đối, dùng cho bài tập vòng đời. Dữ liệu A và B là hai ngữ cảnh độc lập; không được cho kết quả A xuất hiện dưới nhãn B.

### Nhiệm vụ

1. Vẽ cây subscription có outer `projectId$`, inner timer và HTTP. Chọn operator theo chính sách **không chồng HTTP**.
2. Viết pipeline cập nhật trạng thái theo khóa dự án; dùng `switchMap` khi projectId đổi, `exhaustMap` khi timer tick trong một dự án.
3. Đưa luồng `enabled$` vào scope phù hợp để tắt theo dõi sẽ hủy **cả timer lẫn HTTP đang chờ**. Giải thích vì sao `takeUntil` trước `exhaustMap` không đủ.
4. Khi người dùng rời trang ở `t=15s`, đặt `takeUntilDestroyed` ở đâu trong pipeline nếu component dùng `subscribe()` thủ công? Nếu template dùng `AsyncPipe` thì cơ chế nào sở hữu subscription?
5. Nêu operator nào hủy A#2 ở `t=9s`, operator nào hủy B#1 khi tắt ở `t=10s`, và điều gì xảy ra nếu notifier hủy chỉ `complete()` mà không phát giá trị.
6. Viết ít nhất bốn test chứng minh teardown của inner, không chồng request khi `t=4s`, hủy khi đổi project và hủy khi destroy.

### Gợi ý tự đối chiếu

- `exhaustMap` bỏ tick ở `t=4s` khi A#1 chưa hoàn tất; tick ở `t=8s` được nhận vì A#1 xong ở `t=6s`.
- `switchMap` ở cấp `projectId$` hủy toàn phiên polling A khi chọn B tại `t=9s`, bao gồm request A#2.
- Tắt theo dõi tại `t=10s` cần **unsubscribe cả phiên** đang phát timer và HTTP B#1; có thể dùng `switchMap` theo `enabled$` ở cấp bao ngoài timer/HTTP.
- Khi rời trang, `takeUntilDestroyed` phải bao phủ toàn chuỗi tạo inner nếu code tự `subscribe()`; `AsyncPipe`/`toSignal` đã có cơ chế cleanup khi view/context bị hủy.
- **Không** cho rằng outer complete đồng nghĩa inner hủy. `takeUntil` chỉ phản ứng khi notifier phát giá trị, không phải khi notifier chỉ complete.

## 15. Checklist review vòng đời đăng ký

- [ ] Đã vẽ hoặc xác định cây outer → higher-order operator → inner, nhất là khi có nhiều cấp lồng nhau.
- [ ] Đã phân biệt outer `complete` với unsubscribe toàn output.
- [ ] Nếu muốn hủy toàn pipeline, `takeUntil`/`takeUntilDestroyed` được đặt sau các operator tạo inner thuộc scope cần hủy.
- [ ] Đã chọn đúng `switchMap`/`mergeMap`/`concatMap`/`exhaustMap` theo nghiệp vụ, không chỉ theo cleanup.
- [ ] Có chính sách riêng cho thay đầu vào, tắt/bật tác vụ và component/service bị hủy.
- [ ] Các request không còn hợp lệ mang khóa/requestId hoặc được hủy đúng chỗ, không ghi đè state hiện hành.
- [ ] Error được xử lý ở scope thích hợp để không vô tình làm chết outer lâu dài.
- [ ] `finalize` được gắn theo đúng scope inner/toàn pipeline; không dùng nó thay cho thao tác unsubscribe.
- [ ] `AsyncPipe`/`toSignal` hoặc `takeUntilDestroyed` có owner rõ ràng; không subscribe trùng không cần thiết.
- [ ] Nguồn dùng chung có chính sách `shareReplay`/`refCount` và vòng đời upstream rõ ràng.
- [ ] Test kiểm tra teardown của inner, không chỉ callback `complete` ở phía outer.
- [ ] Không diễn giải hủy HTTP ở client là backend đã hoàn tất/hủy giao dịch.

**Ghi nhớ:** Trong pipeline có inner Observable, vị trí operator hủy quyết định nó có **dừng luồng ngoài** hay **dừng cả cây subscription**. `takeUntil` đặt trước `switchMap` có thể chỉ hoàn tất outer và để inner tiếp tục; đặt sau higher-order operator giúp hủy cả inner đang chạy khi consumer không còn cần kết quả. Kết hợp điều đó với việc chọn flattening operator đúng nghiệp vụ và vòng đời Angular rõ ràng để tránh leak, kết quả cũ và trạng thái sai.
