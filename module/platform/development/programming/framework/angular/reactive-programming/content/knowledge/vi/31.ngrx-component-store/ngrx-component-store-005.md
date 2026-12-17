# Tổ chức effect cho input và công việc bất đồng bộ

Một ô tìm kiếm Angular có thể phát hàng chục lần `valueChanges` trong vài giây. Nếu mỗi lần thay đổi lại `subscribe` một yêu cầu HTTP, kết quả của từ khóa cũ có thể trở về sau kết quả mới, lỗi API có thể làm luồng xử lý dừng, và subscription có thể tồn tại lâu hơn component. Với thao tác **lưu dữ liệu**, câu chuyện còn phức tạp hơn: một cách hủy request phù hợp cho GET tìm kiếm có thể không phù hợp cho PATCH đang cập nhật dữ liệu server.

**NgRx ComponentStore** cho phép tổ chức các luồng này bằng method `effect` đặt cạnh state, updaters và selectors của một component/feature owner. Effect nhận **input** (một giá trị hoặc Observable đầu vào), biến nó thành luồng RxJS, điều phối các công việc bất đồng bộ và đưa kết quả trở lại state. **ComponentStore effect không phải Angular `effect()` dành cho Signals, không phải `createEffect` nghe action toàn cục, và cũng không phải `rxMethod` của NgRx SignalStore** — dù chúng có một số ý tưởng phản ứng tương đồng.

Bài học thuộc chương **NgRx ComponentStore** của module **ANGULAR_REACTIVE_PROGRAMMING**, với trọng tâm tổ chức trạng thái và luồng sự kiện bằng Angular Signals, RxJS và NgRx. Chủ đề trực tiếp là **“Tổ chức effect cho input và công việc bất đồng bộ”**: chọn input đúng, quyết định operator theo ý nghĩa nghiệp vụ, quản lý trạng thái idle/loading/ready/error, hủy yêu cầu cũ, tránh lệnh ghi trùng và kiểm thử các bước chuyển trạng thái.

Ví dụ xuyên suốt là **Issue Explorer**: một màn hình tìm issue theo từ khóa và cho phép đổi tiêu đề từng issue. Ta sẽ triển khai đầy đủ từ model, service HTTP, ComponentStore, Angular form đến bộ test với `HttpTestingController`; đồng thời thảo luận các giới hạn của cancellation, retry, caching và phạm vi dependency injection.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích hợp đồng `ComponentStore.effect<T>(origin$ => ...)` và cách trigger bằng **giá trị** hoặc **Observable<T>**.
2. Phân biệt event input từ FormControl/Router/handler với state được lưu trong ComponentStore.
3. Biết khi nào `effect<void>` đủ dùng và khi nào phải nhận một payload có kiểu rõ ràng.
4. Dùng `map`, `filter`, `distinctUntilChanged`, `debounceTime` hoặc `timer` theo đúng ý nghĩa event.
5. Chọn `switchMap`, `exhaustMap`, `concatMap`, `mergeMap` với các chính sách **latest-only, ignore-while-busy, queue, parallel**.
6. Xử lý lỗi **bên trong inner Observable** để effect vẫn nhận yêu cầu sau một lỗi HTTP.
7. Phân biệt **unsubscribe GET**, **bỏ kết quả lỗi thời** và **rollback công việc trên server**.
8. Mô hình state rõ ràng cho chuẩn bị tìm kiếm, đang tải, thành công rỗng, thành công có dữ liệu và lỗi.
9. Tách trạng thái một GET hiện hành khỏi nhiều PATCH độc lập theo ID.
10. Tránh stale response bằng correlation/request ID và bảo vệ việc ghi state khi có nhiều nguồn kết quả.
11. Dùng updaters/`patchState` để cập nhật dữ liệu bất biến và giữ snapshot đúng lúc user submit.
12. Tích hợp ComponentStore vào component standalone bằng `provideComponentStore` và đọc bằng `selectSignal`/`AsyncPipe`.
13. Hiểu vòng đời instance và teardown khi component, route hoặc feature owner bị hủy.
14. Kiểm thử thời gian debounce, số HTTP, yêu cầu bị hủy, lỗi/retry và lệnh ghi song song hoặc trùng ID.
15. Nhận diện khi nào nên dùng local ComponentStore thay vì global NgRx Store, SignalStore hoặc một luồng RxJS cục bộ đơn giản.

## 1. Effect trong ComponentStore giải quyết vấn đề gì?

Hãy bắt đầu với code thiếu điều phối:

~~~ts
// Không khuyến nghị: mỗi event tạo subscription độc lập.
onSearchInput(term: string): void {
  this.api.search(term).subscribe(issues => {
    this.issues = issues;
  });
}
~~~

Giả sử user gõ:

~~~text
t0: "a"       -> GET A bắt đầu (chậm)
t1: "an"      -> GET B bắt đầu
t2: "angular" -> GET C bắt đầu
t3: GET C trả ["Angular 1", "Angular 2"] -> UI đúng
t4: GET A trả ["API issue"]             -> UI bị ghi lùi
~~~

Nếu không lưu/huỷ subscriptions, component còn phải dọn từng request khi destroy. Nếu một HTTP lỗi mà callback error không có, có thể còn xuất hiện lỗi không được xử lý.

ComponentStore cho phép định nghĩa **một pipeline được subscribe theo lifetime của store**:

~~~ts
readonly search = this.effect<string>(term$ =>
  term$.pipe(
    switchMap(term => this.api.search(term)),
    tap(issues => this.setIssues(issues)),
  ),
);
~~~

Đây chỉ là **phác thảo đầu tiên**, chưa có loading/error. Với `switchMap`, đầu vào mới sẽ unsubscribe inner request cũ; component không phải tự quản một `Subscription[]` cho từng lần gõ.

### 1.1. Đầu vào là command, kết quả là state

~~~mermaid
flowchart LR
  A[FormControl / click / route] -->|input value hoặc Observable| B[ComponentStore effect]
  B --> C[RxJS operators]
  C --> D[HTTP / timer / side effect]
  D --> E[updater / patchState]
  E --> F[ComponentStore state]
  F --> G[selector / selectSignal / AsyncPipe]
  G --> H[Angular template]
~~~

Điểm quan trọng: **effect điều phối thời gian và side effect; updater định nghĩa state transition; selector dẫn xuất state để đọc**.

### 1.2. Effect khác updater

| Tiêu chí | `updater` / `patchState` | `effect` |
| --- | --- | --- |
| Mục tiêu | Biến đổi state từ input đã biết | Xử lý luồng input và side effect |
| Đồng bộ/bất đồng bộ | Phép biến đổi state về bản chất đồng bộ | Thường dùng HTTP, timer, event stream |
| Dùng `switchMap`/`concatMap` | Không cần | Thường cần theo policy |
| Trả Observable HTTP | Không phải trách nhiệm | Có thể subscribe/điều phối |
| Phải giữ bất biến khi ghi state | Có | Vẫn phải ghi qua updater/patch |
| Quyết định timeout/retry/cancel | Không | Phù hợp tại effect/service |
| Dễ unit test thuần | Có | Test với source/time/HTTP |

### 1.3. Effect khác global `@ngrx/effects`

Global NgRx Effects thường quan sát `Actions` đã dispatch vào root Store và phát action mới sau side effect. ComponentStore effect nhận **input gọi trực tiếp từ component** hoặc một Observable đã truyền, và update state của **ComponentStore instance**.

Không phải tạo `createActionGroup` và `provideEffects` cho một form tìm kiếm local chỉ vì đã dùng NgRx ComponentStore.

### 1.4. Effect khác Angular Signal `effect()`

Angular `effect(() => ...)` chạy khi các Signals được đọc thay đổi, phục vụ đồng bộ với hệ thống không reactive hoặc một side effect phù hợp. ComponentStore `this.effect(origin$ => ...)` là **RxJS pipeline** có input và concurrency operator; không tự theo dõi dependency Signal nếu bạn chưa nối nó vào Observable.

## 2. Hợp đồng API của `ComponentStore.effect`

Mẫu tổng quát:

~~~ts
import { Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import {
  Observable,
  tap,
} from 'rxjs';

interface DemoState {
  readonly lastValue: string;
}

@Injectable()
export class DemoStore extends ComponentStore<DemoState> {
  constructor() {
    super({ lastValue: '' });
  }

  readonly receiveValue = this.effect<string>(
    (origin$: Observable<string>) =>
      origin$.pipe(
        tap(value => this.patchState({ lastValue: value })),
      ),
  );
}
~~~

Với implementation NgRx ComponentStore hiện đại, `effect` tạo trigger nhận input và duy trì subscription cho pipeline được trả về trong lifetime của store. Trigger trả một `Subscription`, nhưng **gọi trigger với giá trị đơn không đồng nghĩa phải tự subscribe vào HTTP**.

### 2.1. Trigger bằng giá trị đơn

~~~ts
store.receiveValue('angular');
store.receiveValue('rxjs');
~~~

Mỗi lời gọi phát một input vào `origin$`. Bạn có thể gọi trong click handler, constructor/`ngOnInit` đúng lifecycle, hoặc một facade của feature.

### 2.2. Trigger bằng một Observable

~~~ts
const terms$: Observable<string> =
  searchControl.valueChanges;

store.receiveValue(terms$);
~~~

ComponentStore sẽ subscribe vào input Observable và chuyển các emissions thành input của effect. Với FormControl/Router, cần chắc chắn Observable thuộc owner phù hợp và không được truyền cùng một nguồn nhiều lần một cách vô ý.

### 2.3. `effect<void>` cho command không cần payload

~~~ts
readonly reload = this.effect<void>(trigger$ =>
  trigger$.pipe(
    tap(() => this.patchState({ /* loading state */ })),
    // Thêm switchMap/exhaustMap khi nối HTTP.
  ),
);

// Gọi:
store.reload();
~~~

`void` hợp lý cho “Reload dữ liệu đang chọn” khi effect lấy query hiện tại theo một quy tắc rõ. Nếu effect cần biết ID, page hoặc payload submit, truyền nó tường minh để tránh đọc một state đã đổi sau lúc user thực hiện command.

### 2.4. Input Observable không phải output Observable

~~~ts
// Sai về tư duy:
const results$ = store.receiveValue('angular');
results$.subscribe(...);
~~~

`receiveValue` là **trigger function**, không phải `Observable<Book[]>` trả kết quả API. Đầu ra đọc qua `select(...)`/`selectSignal(...)` hoặc một API trạng thái khác. Đừng giả định “một lần gọi effect trả một Promise” để hiển thị thành công.

### 2.5. Trigger nhận giá trị vs nguồn sống lâu

Khi gọi `store.effectName(value)`, input phát một lần. Khi gọi `store.effectName(source$)`, bạn đang nối **một nguồn liên tục**. Nếu nối FormControl `valueChanges` nhiều lần mỗi khi render, các emissions sau đó có thể được xử lý lặp. Thường chỉ nối nguồn một lần ở owner setup, hoặc gọi trigger từng event có chủ đích.

## 3. Nguyên tắc phân loại input trước khi chọn operator

Không phải event nào cũng có cùng hợp đồng.

| Input | Ý nghĩa | Chính sách thường hợp lý |
| --- | --- | --- |
| Người dùng gõ tìm kiếm | Chỉ quan tâm query mới nhất | Debounce + latest-only |
| Bấm Refresh | Mỗi lần bấm có thể là ý định mới | Không dedupe như input state thuần |
| Đổi route ID | View mới thay view cũ | Latest-only theo route/instance |
| Submit form tạo đơn | Không được tự hủy server write | Ignore-while-busy hoặc queue |
| Lưu draft liên tiếp | Mỗi lệnh cần commit theo thứ tự? | Queue/concatMap, hoặc single-flight |
| Xóa nhiều bản ghi khác ID | Các operation độc lập | Parallel/mergeMap theo policy |
| Đồng bộ một ID từ websocket | Mọi event có thể quan trọng | Không tự distinct nếu event có ý nghĩa |
| Tải trang phân trang | Các key độc lập có thể chạy song song | Keyed cache + concurrency |
| Người dùng chọn checkbox | State mới nhất là đủ | Updater đồng bộ, có thể không cần effect |

### 3.1. Event và state khác nhau

Đổi text từ `'ang'` sang `'angular'` mang ý nghĩa **state hiện hành**: chỉ query mới nhất thường cần kết quả. Còn hai lần bấm “Gửi lại” cùng payload là **hai command**; dùng `distinctUntilChanged` trên toàn bộ lệnh có thể vô tình xóa lần bấm thứ hai.

### 3.2. Debounce giúp giảm request, không phải bảo đảm cancel tất cả

~~~ts
origin$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(term => api.search(term)),
);
~~~

Cách này chỉ đưa term mới vào `switchMap` **sau khi qua debounce**. Khi user bắt đầu gõ term B, HTTP A đang pending vẫn có thể tiếp tục cho đến khi B qua ngưỡng 300 ms. Nếu yêu cầu A phải bị hủy **ngay lúc** nhập B, cần đặt việc trì hoãn bên trong một outer `switchMap` nhận raw input (xem mục 13).

### 3.3. Chuẩn hóa input là business rule

`'  Angular  '` và `'angular'` có thể là cùng query nếu backend không phân biệt khoảng trắng/hoa thường. Nhưng nếu backend hỗ trợ tìm kiếm phân biệt chữ hoa hoặc dấu, tự chuẩn hóa sẽ thay đổi semantics. Mã ví dụ chỉ chuẩn hóa theo **giả định API không phân biệt case và khoảng trắng dư**.

## 4. Bốn operator điều phối công việc bất đồng bộ

**switchMap** — lượt mới thay lượt cũ.

~~~ts
input$.pipe(
  switchMap(query => api.search(query)),
);
~~~

- Hợp với GET tìm kiếm, preview, route-driven reads.
- Unsubscribe inner trước khi đăng ký công việc mới.
- Không bảo đảm server đã dừng xử lý, đặc biệt với write.

**exhaustMap** — đang bận thì bỏ lượt mới.

~~~ts
submit$.pipe(
  exhaustMap(form => api.submit(form)),
);
~~~

- Hợp với nút submit nếu policy là “trong lúc gửi, bỏ double-click”.
- Không phù hợp nếu phải lưu **mọi** sự kiện.
- Nếu áp trên toàn stream save của nhiều ID, request ID B có thể bị bỏ vì ID A đang chạy.

**concatMap** — xếp hàng và xử lý tuần tự.

~~~ts
commands$.pipe(
  concatMap(command => api.save(command)),
);
~~~

- Hợp với command phải giữ thứ tự.
- Queue có thể dài nếu input đến nhanh hơn backend xử lý.
- Không tự bảo đảm backend idempotency.

**mergeMap** — cho phép nhiều inner hoạt động song song.

~~~ts
ids$.pipe(
  mergeMap(id => api.loadDetails(id)),
);
~~~

- Hợp với GET/operation độc lập theo nhiều ID.
- Có thể đặt giới hạn concurrency bằng tham số `mergeMap(project, concurrent)`.
- Nếu cùng ID phát nhiều PATCH, kết quả có thể đến ngược thứ tự.

### 4.1. Bảng timeline ngắn

Giả sử A bắt đầu ở t0, B tới t1 khi A chưa hoàn tất:

| Operator | Xử lý B | Xử lý A |
| --- | --- | --- |
| `switchMap` | Bắt đầu B | Unsubscribe A |
| `exhaustMap` | Bị bỏ qua | Tiếp tục A |
| `concatMap` | Vào queue | Tiếp tục, rồi mới B |
| `mergeMap` | Bắt đầu song song | Tiếp tục A |

Không có một operator “tốt nhất” cho mọi event. Trước khi chọn, hãy viết bằng lời **lượt mới có được thay, bỏ, xếp hàng hay song song với lượt cũ không**.

### 4.2. Hủy ở client và hiệu lực ở server khác nhau

Một POST đang xử lý trên server có thể vẫn commit dù HTTP ở client bị unsubscribe. Chọn `switchMap` chỉ để không hiển thị response cũ **không tự là một chính sách rollback**. Backend cần idempotency/versioning hoặc xác nhận trạng thái cuối nếu command ghi quan trọng.

## 5. Bài toán xuyên suốt: Issue Explorer

Người dùng có hai thao tác:

1. Nhập từ khóa tìm issue theo tiêu đề.
2. Bấm lưu tiêu đề một issue.

Yêu cầu cụ thể:

- Text được chuẩn hóa, gõ input có khoảng đợi 300 ms.
- Ngay khi có input mới, GET cũ của lượt tìm trước bị unsubscribe.
- Refresh là command độc lập: có thể GET lại **cùng** từ khóa.
- State phân biệt `idle`, `debouncing`, `loading`, `ready`, `error`.
- GET `[]` thành công phải là `ready` với danh sách rỗng; không phải lỗi.
- Một lỗi HTTP không giết effect; user có thể thử lại.
- PATCH của issue A và B có thể chạy song song; cùng issue A đang lưu thì bỏ lần bấm trùng.
- Tiêu đề trong danh sách chỉ đổi khi server xác nhận (non-optimistic).
- Khi issue không còn thuộc kết quả tìm kiếm, response PATCH muộn không tự thêm issue ấy vào danh sách.
- Component destroy phải dọn subscriptions/HTTP đang hoạt động theo ComponentStore owner.
- Không dùng một boolean `loading` cho cả GET và nhiều PATCH.

### 5.1. Mô hình response API

~~~http
GET /api/issues?q=angular

[
  {
    "id": "i1",
    "title": "Fix Angular router",
    "kind": "bug",
    "updatedAt": "2026-12-01T08:00:00Z"
  }
]
~~~

~~~http
PATCH /api/issues/i1
Content-Type: application/json

{"title":"Fix Angular router guards"}
~~~

PATCH trả về **Issue đầy đủ** có title/time được backend xác nhận, không chỉ một mã `200 OK` rỗng.

### 5.2. Giới hạn giả định

Đây là ví dụ **một view** với một GET tìm kiếm hiện hành; không phải multi-query cache theo TTL. Khi user rời trang và quay lại với instance mới, kết quả có thể được tải lại. Nếu nhiều route cần chia sẻ entity server cache, cần thiết kế owner/cache khác hoặc tích hợp NgRx Store toàn cục có policy.

## 6. Models: trạng thái tìm kiếm và lưu theo ID

~~~ts
// issue.models.ts
export interface Issue {
  readonly id: string;
  readonly title: string;
  readonly kind: 'bug' | 'feature';
  readonly updatedAt: string;
}

export type SearchCommand =
  | {
      readonly kind: 'typed';
      readonly term: string;
    }
  | {
      readonly kind: 'refresh';
      readonly term: string;
    };

export interface SaveTitleCommand {
  readonly id: string;
  readonly title: string;
}

export type SearchStatus =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'debouncing';
      readonly term: string;
    }
  | {
      readonly kind: 'loading';
      readonly term: string;
      readonly requestId: number;
    }
  | {
      readonly kind: 'ready';
      readonly term: string;
      readonly fetchedAt: number;
    }
  | {
      readonly kind: 'error';
      readonly term: string;
      readonly message: string;
    };

export type SaveStatus =
  | {
      readonly kind: 'saving';
      readonly operationId: number;
      readonly submittedTitle: string;
    }
  | {
      readonly kind: 'error';
      readonly message: string;
    };

export interface IssueExplorerState {
  readonly query: string;
  readonly issues: readonly Issue[];
  readonly status: SearchStatus;
  readonly saves: Readonly<Record<string, SaveStatus>>;
}

export const initialIssueExplorerState: IssueExplorerState = {
  query: '',
  issues: [],
  status: { kind: 'idle' },
  saves: {},
};
~~~

### 6.1. Vì sao không dùng `loading:boolean`?

GET có thể chuẩn bị debounce, đang pending, đã trả mảng rỗng, đã trả dữ liệu hoặc lỗi. Mặt khác có thể có hai PATCH song song. Một cờ `loading` toàn cục không đủ nói thao tác nào đang bận hoặc user có được bấm nút nào.

### 6.2. `requestId` và `operationId` không giống nhau

- `requestId`: tương quan một lượt **GET tìm kiếm** hiện hành.
- `operationId`: tương quan một lượt **PATCH cho một issue**.

Cả hai đều là metadata **để kiểm tra outcome còn hiệu lực**, không tự hủy HTTP và không thay thế revision/idempotency phía server.

### 6.3. `saves` theo ID

~~~ts
{
  i1: {kind:'saving',operationId:5,submittedTitle:'A'},
  i2: {kind:'error',message:'Không lưu được.'}
}
~~~

Nếu i1 đang lưu, i2 vẫn có thể chỉnh; UI hiển thị trạng thái phù hợp cho từng row. Sau success, có thể xóa entry `saves[id]`; sau fail giữ error để user thấy và retry.

### 6.4. `ready` với `issues=[]` khác `idle`

`ready` và mảng rỗng nghĩa API đã thành công nhưng không tìm thấy issue. `idle` nghĩa chưa có query hợp lệ hoặc chưa thực hiện tìm kiếm. Gộp hai trạng thái khiến retry/empty UI mơ hồ.

## 7. API HTTP và chuẩn hóa query

~~~ts
// issue.api.ts
import {
  HttpClient,
  HttpParams,
} from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Issue } from './issue.models';

@Injectable({ providedIn: 'root' })
export class IssueApi {
  private readonly http = inject(HttpClient);

  search(term: string): Observable<readonly Issue[]> {
    const params = new HttpParams().set('q', term);

    return this.http.get<readonly Issue[]>(
      '/api/issues',
      { params },
    );
  }

  saveTitle(
    id: string,
    title: string,
  ): Observable<Issue> {
    return this.http.patch<Issue>(
      '/api/issues/' + encodeURIComponent(id),
      { title },
    );
  }
}
~~~

`HttpClient` trả Observable lạnh cho mỗi lần gọi GET/PATCH theo cách sử dụng thông thường. Mỗi **subscription** có thể kích hoạt một HTTP request mới; `ComponentStore.effect` chịu trách nhiệm subscribe theo chính sách.

### 7.1. Chuẩn hóa query là một phép tính thuần

~~~ts
// issue-query.ts
export function normalizeSearchTerm(value: string): string {
  return value
    .trim()
    .replace(/\s+/g, ' ')
    .toLocaleLowerCase('vi-VN');
}
~~~

Nếu backend phân biệt chữ hoa hoặc khoảng trắng, không dùng normalization này; mã chỉ phù hợp với hợp đồng API demo.

### 7.2. Không gửi payload form toàn bộ khi chỉ cần title

PATCH chỉ gửi `{title}`. Không cần đưa token hay mật khẩu vào state/command payload. Server vẫn phải xác thực user có quyền sửa issue ID đó và kiểm tra xung đột phiên bản.

## 8. Đọc state bằng selector Observable và Signal

NgRx ComponentStore cung cấp `select` trả Observable và `selectSignal` trả Signal.

~~~ts
// Trong class extends ComponentStore<IssueExplorerState>.
readonly issues$ = this.select(state => state.issues);
readonly status$ = this.select(state => state.status);

readonly issues = this.selectSignal(state => state.issues);
readonly status = this.selectSignal(state => state.status);
readonly saves = this.selectSignal(state => state.saves);
readonly query = this.selectSignal(state => state.query);
~~~

Cả hai cách **đọc cùng ComponentStore state**. Chúng không tạo thêm bản sao writable cần đồng bộ thủ công.

### 8.1. `vm$` có thể gom dữ liệu template

~~~ts
readonly vm$ = this.select(
  {
    issues: this.issues$,
    status: this.status$,
  },
  { debounce: true },
);
~~~

Tùy phiên bản NgRx, `select` hỗ trợ kết hợp Observable selectors thành view-model và cấu hình `debounce` để coalesce một số cập nhật state **đồng bộ trong cùng microtask**.

**`select(..., {debounce:true})` không phải debounce 300 ms cho input FormControl** và cũng không thay thế `debounceTime`/`timer` trong effect tìm kiếm. Đây là hai tầng có mục đích khác nhau.

### 8.2. Không tạo selector mới trong getter/template

~~~ts
// Tránh tạo Observable mỗi khi getter được đánh giá.
get results$() {
  return this.select(state => state.issues);
}
~~~

Tạo selector property **một lần** và để template dùng `issues$ | async`, hoặc dùng `issues()` từ `selectSignal`.

### 8.3. ComponentStore không tự động là global cache

Nếu ComponentStore được provide ở component scope, hai component instances có thể có **hai store instances riêng**, kể cả cùng class. Muốn một kết quả shared trên nhiều route, phải đặt provider ở đúng shared owner hoặc sử dụng giải pháp store/cache có lifetime phù hợp.

## 9. Updaters: giữ phép cập nhật state độc lập với HTTP

Effect nên điều phối input và gọi các updaters có tên. Updater là hàm thuần trên state cũ.

~~~ts
// Các thành viên đặt trong IssueExplorerStore.
readonly setDebouncing = this.updater(
  (state, term: string): IssueExplorerState => ({
    ...state,
    query: term,
    status: { kind: 'debouncing', term },
  }),
);

readonly setSearchLoading = this.updater(
  (
    state,
    payload: { term: string; requestId: number },
  ): IssueExplorerState => ({
    ...state,
    query: payload.term,
    status: {
      kind: 'loading',
      term: payload.term,
      requestId: payload.requestId,
    },
  }),
);

readonly clearSearch = this.updater(
  (state): IssueExplorerState => ({
    ...state,
    query: '',
    issues: [],
    status: { kind: 'idle' },
  }),
);
~~~

Các method ở đây không HTTP, không subscribe và không đọc đồng hồ. Chúng tạo state mới, giữ nguyên các nhánh không đổi nếu không cần sửa. Ví dụ sẽ dùng một số method private bổ sung để xử lý kết quả.

### 9.1. Không mutate state/array cũ

~~~ts
// Sai:
state.issues.push(nextIssue);
return state;
~~~

Mỗi update phải trả reference mới cho nhánh thay đổi, chẳng hạn `issues: [...state.issues, nextIssue]` hoặc `issues: state.issues.map(...)`. ComponentStore selectors và Angular Signals dựa vào sự thay đổi state/reference để cập nhật có ý nghĩa.

### 9.2. Một updater có thể cập nhật nhiều field

Khi GET hoàn tất:

~~~ts
this.patchState({
  issues: response,
  status: {
    kind: 'ready',
    term,
    fetchedAt,
  },
});
~~~

Hai trường liên quan được cập nhật trong một transition. Không patch `issues` rồi sau đó mới patch `status` nếu view không nên nhìn thấy dữ liệu mới kèm trạng thái loading cũ.

## 10. Làm rõ chức năng `tapResponse`

Trong NgRx hiện đại, import từ:

~~~ts
import { tapResponse } from '@ngrx/operators';
~~~

Với HTTP inner:

~~~ts
api.search(term).pipe(
  tapResponse({
    next: issues => this.acceptIssues(issues),
    error: (_error: unknown) => this.setError(),
  }),
);
~~~

`tapResponse` giúp bắt buộc xử lý cả next/error và chuyển lỗi Observable thành một kết thúc **của inner request**, không làm cả effect không nhận được input tiếp theo.

### 10.1. Không import từ package cũ

Một số tutorial trước NgRx v18 dùng:

~~~ts
// Legacy: không dùng làm mẫu cho các phiên bản hiện đại.
import { tapResponse } from '@ngrx/component-store';
~~~

Từ NgRx v18, `tapResponse` được chuyển sang `@ngrx/operators`. Khi dự án dùng phiên bản rất cũ, đọc đúng tài liệu/version thực tế, không trộn code của hai đời API.

### 10.2. `tapResponse` có thể có `finalize` nhưng phải guard

~~~ts
tapResponse({
  next: result => { /* ... */ },
  error: error => { /* ... */ },
  finalize: () => { /* cleanup... */ },
});
~~~

`finalize` cũng chạy khi inner bị unsubscribe. Nếu GET A bị thay bởi B, callback cleanup của A có thể chạy; đừng vô điều kiện đặt `loading=false` làm mất trạng thái của B.

### 10.3. Vì sao lỗi phải được xử lý trong inner?

~~~ts
// Rủi ro: catch ngoài flattening có thể làm luồng kết thúc.
origin$.pipe(
  switchMap(term => api.search(term)),
  catchError(() => EMPTY),
);
~~~

Nếu trả `EMPTY` từ catch ngoài mà không có cơ chế resubscribe, outer stream có thể hoàn tất sau lỗi đầu và bỏ các input về sau. Đặt `catchError` hoặc `tapResponse` **bên trong inner** để mỗi request thất bại độc lập nhưng effect còn sống.

## 11. Định nghĩa API của effect bằng command rõ ràng

Tìm kiếm và Refresh đều có từ khóa nhưng **không có cùng chính sách**:

~~~ts
type SearchCommand =
  | { kind: 'typed'; term: string }
  | { kind: 'refresh'; term: string };
~~~

- `typed`: muốn coalesce các keystrokes, thường chờ 300 ms.
- `refresh`: command chủ động, không nên bị `distinctUntilChanged` loại bỏ khi query giống lần trước.

### 11.1. Tại sao không chỉ truyền string?

Nếu tất cả input đều `string` và pipeline có `distinctUntilChanged()`, bấm Refresh cùng query sẽ không phát HTTP mới trong một số tình huống. Nếu bỏ distinct, gõ cùng normalized text có thể phát GET thừa. Dùng discriminated union làm rõ intent và cho phép test.

### 11.2. Nguồn query và nguồn trigger

~~~text
Input FormControl "Angular"
   -> {kind:'typed',term:'Angular'}

Click Refresh
   -> {kind:'refresh',term:control.value}

Cùng một ComponentStore search effect
   -> normalize
   -> chọn delay theo kind
   -> latest-only GET
   -> status + issues
~~~

Hai loại command đi qua **cùng một outer `switchMap`**, nên Refresh có thể thay GET đang chạy từ tìm kiếm và ngược lại. Nếu tách thành hai effects độc lập mà không có cơ chế hợp nhất, mỗi effect có thể giữ HTTP riêng và ghi đè kết quả của nhau.


## 12. ComponentStore hoàn chỉnh: tìm kiếm và lưu theo ID

Sau đây là phiên bản chính của `IssueExplorerStore`. Để dùng từng snippet thực tế, tạo các file model/API theo mục 6–7 và đưa những imports còn lại vào cùng file store.

~~~ts
// issue-explorer.store.ts
import { Injectable, inject } from '@angular/core';
import {
  ComponentStore,
} from '@ngrx/component-store';
import { tapResponse } from '@ngrx/operators';
import {
  EMPTY,
  filter,
  map,
  mergeMap,
  of,
  switchMap,
  timer,
  distinctUntilChanged,
} from 'rxjs';

import { IssueApi } from './issue.api';
import {
  Issue,
  IssueExplorerState,
  SaveTitleCommand,
  SearchCommand,
  initialIssueExplorerState,
} from './issue.models';
import { normalizeSearchTerm } from './issue-query';

interface ActiveSave {
  readonly id: string;
  readonly title: string;
  readonly operationId: number;
}

@Injectable()
export class IssueExplorerStore extends
  ComponentStore<IssueExplorerState> {

  private readonly api = inject(IssueApi);
  private nextSearchId = 0;
  private nextSaveId = 0;

  constructor() {
    super(initialIssueExplorerState);
  }

  // Read-only selectors cho Angular UI.
  readonly query = this.selectSignal(state => state.query);
  readonly issues = this.selectSignal(state => state.issues);
  readonly status = this.selectSignal(state => state.status);
  readonly saves = this.selectSignal(state => state.saves);

  readonly issues$ = this.select(state => state.issues);
  readonly status$ = this.select(state => state.status);

  readonly vm$ = this.select(
    {
      issues: this.issues$,
      status: this.status$,
    },
    { debounce: true },
  );

  // Input là command có phân biệt nhập từ khóa và Refresh.
  readonly search = this.effect<SearchCommand>(commands$ =>
    commands$.pipe(
      map(command => ({
        ...command,
        term: normalizeSearchTerm(command.term),
      })),

      // Chỉ bỏ các event gõ liên tiếp cùng query chuẩn hóa;
      // Refresh vẫn luôn là một command mới.
      distinctUntilChanged((previous, current) =>
        previous.kind === 'typed' &&
        current.kind === 'typed' &&
        previous.term === current.term,
      ),

      switchMap(command => {
        const term = command.term;

        if (term.length === 0) {
          this.clearSearch();
          return EMPTY;
        }

        if (command.kind === 'typed') {
          this.markDebouncing(term);
        }

        // Raw input mới đã tới outer switchMap, nên HTTP
        // trước đó bị unsubscribe ngay lúc này.
        const readiness$ =
          command.kind === 'typed'
            ? timer(300)
            : of(0);

        return readiness$.pipe(
          switchMap(() => {
            const requestId = ++this.nextSearchId;

            this.markLoading({ term, requestId });

            return this.api.search(term).pipe(
              tapResponse({
                next: issues =>
                  this.acceptSearch(
                    term,
                    requestId,
                    issues,
                  ),

                error: (_error: unknown) =>
                  this.rejectSearch(term, requestId),
              }),
            );
          }),
        );
      }),
    ),
  );

  // Ghi: hai ID khác nhau có thể chạy song song;
  // một ID đang saving không nhận lệnh thứ hai.
  readonly saveTitle = this.effect<SaveTitleCommand>(
    commands$ =>
      commands$.pipe(
        map(command => this.claimSave(command)),

        filter(
          (operation): operation is ActiveSave =>
            operation !== null,
        ),

        mergeMap(operation =>
          this.api
            .saveTitle(operation.id, operation.title)
            .pipe(
              tapResponse({
                next: issue =>
                  this.acceptSave(operation, issue),

                error: (_error: unknown) =>
                  this.rejectSave(operation),
              }),
            ),
        ),
      ),
  );

  readonly clearSaveError = this.updater(
    (state, id: string): IssueExplorerState => {
      if (state.saves[id]?.kind !== 'error') {
        return state;
      }

      const saves = { ...state.saves };
      delete saves[id];

      return {
        ...state,
        saves,
      };
    },
  );

  private markDebouncing(term: string): void {
    this.patchState({
      query: term,
      status: { kind: 'debouncing', term },
    });
  }

  private markLoading(input: {
    term: string;
    requestId: number;
  }): void {
    this.patchState({
      query: input.term,
      status: {
        kind: 'loading',
        term: input.term,
        requestId: input.requestId,
      },
    });
  }

  private clearSearch(): void {
    this.patchState({
      query: '',
      issues: [],
      status: { kind: 'idle' },
    });
  }

  private isCurrentSearch(
    term: string,
    requestId: number,
  ): boolean {
    const status = this.get().status;

    return (
      status.kind === 'loading' &&
      status.term === term &&
      status.requestId === requestId
    );
  }

  private acceptSearch(
    term: string,
    requestId: number,
    issues: readonly Issue[],
  ): void {
    if (!this.isCurrentSearch(term, requestId)) {
      return; // Kết quả không còn được phép commit.
    }

    this.patchState({
      issues: issues.map(issue => ({ ...issue })),
      status: {
        kind: 'ready',
        term,
        fetchedAt: Date.now(),
      },
    });
  }

  private rejectSearch(
    term: string,
    requestId: number,
  ): void {
    if (!this.isCurrentSearch(term, requestId)) {
      return;
    }

    this.patchState({
      issues: [],
      status: {
        kind: 'error',
        term,
        message: 'Không tải được issue. Hãy thử lại.',
      },
    });
  }

  private claimSave(
    command: SaveTitleCommand,
  ): ActiveSave | null {
    const id = command.id;
    const title = command.title.trim();
    const state = this.get();

    const issue = state.issues.find(
      item => item.id === id,
    );

    // Không gửi PATCH nếu ID không hiển thị, title rỗng
    // hoặc một request cùng ID đang pending.
    if (
      !issue ||
      title.length === 0 ||
      issue.title === title ||
      state.saves[id]?.kind === 'saving'
    ) {
      return null;
    }

    const operation: ActiveSave = {
      id,
      title,
      operationId: ++this.nextSaveId,
    };

    this.patchState(current => ({
      saves: {
        ...current.saves,
        [id]: {
          kind: 'saving',
          operationId: operation.operationId,
          submittedTitle: title,
        },
      },
    }));

    return operation;
  }

  private isCurrentSave(operation: ActiveSave): boolean {
    const save = this.get().saves[operation.id];

    return (
      save?.kind === 'saving' &&
      save.operationId === operation.operationId
    );
  }

  private acceptSave(
    operation: ActiveSave,
    confirmed: Issue,
  ): void {
    if (!this.isCurrentSave(operation)) {
      return;
    }

    // Bảo vệ hợp đồng API: endpoint của id X phải trả X.
    if (confirmed.id !== operation.id) {
      this.rejectSave(operation);
      return;
    }

    this.patchState(state => {
      const saves = { ...state.saves };
      delete saves[operation.id];

      // Nếu view đã chuyển query và không có ID này,
      // đừng vô tình thêm item mới vào kết quả hiện hành.
      const exists = state.issues.some(
        issue => issue.id === confirmed.id,
      );

      return {
        saves,
        issues: exists
          ? state.issues.map(issue =>
              issue.id === confirmed.id
                ? { ...confirmed }
                : issue,
            )
          : state.issues,
      };
    });
  }

  private rejectSave(operation: ActiveSave): void {
    if (!this.isCurrentSave(operation)) {
      return;
    }

    this.patchState(state => ({
      saves: {
        ...state.saves,
        [operation.id]: {
          kind: 'error',
          message: 'Không lưu được tiêu đề issue.',
        },
      },
    }));
  }
}
~~~

### 12.1. Ba trách nhiệm được tách rõ

**Effect `search`** quyết định khi nào GET diễn ra và GET nào còn hiệu lực. **Effect `saveTitle`** quyết định PATCH nào được nhận và có thể chạy song song. Các method private/updater làm nhiệm vụ ghi state bất biến.

- `markDebouncing`/`markLoading` chỉ cập nhật trạng thái.
- `acceptSearch`/`rejectSearch` kiểm tra request ID trước khi commit.
- `claimSave` chặn cùng ID khi pending **trước khi tạo HTTP**.
- `acceptSave`/`rejectSave` kiểm tra operation ID và cập nhật đúng phần tử.
- `clearSaveError` cho UI xóa thông báo lỗi nếu cần.

### 12.2. Nguồn ID được kiểm soát trong một store instance

`nextSearchId` và `nextSaveId` là counters của instance. Với một ComponentStore được provide ở từng trang, mỗi instance có vùng state và counters riêng. Nếu ứng dụng chuyển sang cache chia sẻ/global hoặc nhận callback từ nhiều systems, correlation identity phải có phạm vi tương xứng.

### 12.3. State `saves` không tự biến thành cache dài hạn

Ví dụ giữ lỗi save của ID cho đến khi user retry hoặc clear. Nếu một trang có hàng nghìn issue IDs từng bị lỗi, nên có policy dọn lỗi khi query đổi/owner destroy hoặc eviction phù hợp. Đừng để map operation metadata tăng vô hạn chỉ vì state là object.

### 12.4. Source HTTP không được tự thay bằng global Store

Đoạn code trên không phụ thuộc `@ngrx/store` root, `Actions` hay `createReducer`. Nó dùng **ComponentStore class**, RxJS, Angular DI và một HTTP service. Đó là phạm vi phù hợp của chương này.

## 13. Hủy ngay khi user gõ mới: đặt debounce bên trong `switchMap`

Hãy so sánh hai cách đặt debounce.

### 13.1. Cách A: debounce trước switchMap

~~~ts
origin$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(term => api.search(term)),
);
~~~

Timeline:

~~~text
t0: A qua debounce -> GET A bắt đầu.
t1: User nhập B -> B đang đợi debounce.
t2: GET A có thể trả trước lúc B được phát.
t3: B qua 300ms -> switchMap mới hủy A/bắt đầu B.
~~~

Nếu UI không được phép render A kể từ lần gõ B, khoảng thời gian t1–t3 là rủi ro.

### 13.2. Cách B: outer switchMap nhận raw input, inner timer trì hoãn GET

~~~ts
origin$.pipe(
  switchMap(term =>
    timer(300).pipe(
      switchMap(() => api.search(term)),
    ),
  ),
);
~~~

Timeline:

~~~text
t0: A qua 300ms -> GET A bắt đầu.
t1: User nhập B -> outer switchMap unsubscribe GET A ngay.
t1–t2: Đợi 300ms của B.
t2: GET B bắt đầu.
~~~

**Đây là policy của IssueExplorerStore ở mục 12.** Lưu ý: request của A có thể đã được server nhận; cancellation chỉ là phía subscription client.

### 13.3. Khi kết hợp Refresh

~~~ts
const readiness$ =
  command.kind === 'typed'
    ? timer(300)
    : of(0);
~~~

Refresh bỏ qua timer, vì đó là thao tác người dùng chủ động. Cả hai vẫn nằm trong cùng một outer `switchMap` nên nhận input mới luôn hủy pipeline GET cũ.

### 13.4. Dedupe cần biết loại input

~~~ts
distinctUntilChanged((a, b) =>
  a.kind === 'typed' &&
  b.kind === 'typed' &&
  a.term === b.term,
)
~~~

Hai event gõ liên tiếp có cùng normalized term có thể bỏ event sau. Nhưng hai lần Refresh cùng term không bị coi là cùng state update — đó là hai commands hợp lệ.

### 13.5. Khi không nên debounce

Đừng đặt 300 ms trên một button “Gửi biểu mẫu” nếu user chỉ bấm một lần và muốn feedback ngay, trừ khi thiết kế UX yêu cầu. Debounce không phải cách đúng để bảo vệ double-submit; `exhaustMap` hoặc một policy single-flight thường diễn đạt intent rõ hơn.

### 13.6. Khi có nhiều luồng input độc lập

Trong một dialog có ba ô search độc lập, đặt chúng vào **cùng một `switchMap` global** sẽ khiến input ô B hủy GET của ô A. Khi mỗi query có owner riêng, tạo ComponentStore theo instance hoặc điều phối theo key rõ ràng. Không áp một effect instance cho mọi tác vụ chỉ vì dễ đăng ký.

## 14. Lệnh PATCH theo ID: guard effect trước HTTP

Với một thao tác ghi, việc giảm duplicate commands nên xảy ra **trước khi HTTP được tạo**.

~~~ts
readonly saveTitle = this.effect<SaveTitleCommand>(
  commands$ =>
    commands$.pipe(
      map(command => this.claimSave(command)),
      filter(
        (operation): operation is ActiveSave =>
          operation !== null,
      ),
      mergeMap(operation =>
        this.api.saveTitle(operation.id, operation.title).pipe(
          tapResponse({
            next: issue => this.acceptSave(operation, issue),
            error: () => this.rejectSave(operation),
          }),
        ),
      ),
    ),
);
~~~

### 14.1. Vì sao không chỉ guard trong updater?

Một sai lầm phổ biến:

~~~ts
readonly saveTitle = this.effect<SaveTitleCommand>(
  commands$ => commands$.pipe(
    tap(command => {
      if (this.get().saves[command.id]?.kind !== 'saving') {
        this.patchState(/* chuyển sang saving */);
      }
    }),
    mergeMap(command =>
      this.api.saveTitle(command.id, command.title),
    ),
  ),
);
~~~

Dù `tap` bỏ qua việc patch khi ID đang saving, **giá trị command vẫn đi tới `mergeMap` và tạo PATCH**. Phải `filter`/`EMPTY` trước inner HTTP hoặc có gate ở facade.

### 14.2. Vì sao guard khác với `exhaustMap` trên toàn stream?

Nếu effect dùng `exhaustMap` trực tiếp, PATCH issue i1 đang pending có thể khiến PATCH issue i2 bị bỏ, dù hai issue độc lập. Guard `saves[id]` chặn trùng **theo khóa** và `mergeMap` cho các ID khác chạy song song.

### 14.3. Có nên cho phép gửi lại cùng ID sau khi lỗi?

Trong demo, `claimSave` chỉ chặn khi `kind==='saving'`. Sau lỗi, state là `error`, nên người dùng có thể gửi lại. Nếu lỗi 409 conflict, có thể phải tải lại entity hoặc yêu cầu giải quyết phiên bản; không nên retry mù quáng vô hạn.

### 14.4. Phải giới hạn concurrency nếu volume lớn

Một batch update 10.000 IDs không nên mặc định gửi 10.000 PATCH song song. `mergeMap(project, concurrent)` có thể giới hạn số request đang chạy, nhưng queue/batching/rate limit vẫn cần quy tắc nghiệp vụ. Bài này minh họa tối đa vài row từ UI.

### 14.5. Operation ID không thay server version

`operationId` giúp bỏ callback của operation cũ trên một store instance. Nó không thể ngăn tab khác hoặc client khác lưu dữ liệu cùng issue. Server cần version, ETag hoặc conditional update nếu có nguy cơ lost update.

## 15. Component standalone: nối FormControl vào effect một lần

Component cung cấp ComponentStore ở **component injector**, để store và subscriptions/HTTP có cùng vòng đời với view.

~~~ts
// issue-explorer.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  OnInit,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import {
  provideComponentStore,
} from '@ngrx/component-store';
import {
  map,
  startWith,
} from 'rxjs';

import { IssueExplorerStore } from './issue-explorer.store';
import { Issue } from './issue.models';

@Component({
  selector: 'app-issue-explorer',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [provideComponentStore(IssueExplorerStore)],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h2>Tìm issue</h2>

      <label for="issue-term">Từ khóa</label>
      <input
        id="issue-term"
        type="search"
        [formControl]="term"
      />

      <button type="button" (click)="refresh()">
        Làm mới
      </button>

      @if (store.status(); as state) {
        @switch (state.kind) {
          @case ('idle') {
            <p>Nhập từ khóa để bắt đầu.</p>
          }
          @case ('debouncing') {
            <p role="status">Đang nhận từ khóa...</p>
          }
          @case ('loading') {
            <p role="status">Đang tải...</p>
          }
          @case ('error') {
            <p role="alert">{{ state.message }}</p>
          }
          @case ('ready') {
            @if (store.issues().length === 0) {
              <p>Không có kết quả phù hợp.</p>
            } @else {
              <ul>
                @for (issue of store.issues(); track issue.id) {
                  <li>
                    <span>{{ issue.title }}</span>
                    <button
                      type="button"
                      [attr.data-testid]="'save-' + issue.id"
                      [disabled]="store.saves()[issue.id]?.kind === 'saving'"
                      (click)="saveExample(issue)"
                    >
                      Lưu tiêu đề
                    </button>

                    @if (
                      store.saves()[issue.id]?.kind === 'saving'
                    ) {
                      <span role="status">Đang lưu...</span>
                    }

                    @if (
                      store.saves()[issue.id]?.kind === 'error'
                    ) {
                      <span role="alert">
                        Không lưu được. Hãy thử lại.
                      </span>
                    }
                  </li>
                }
              </ul>
            }
          }
        }
      }
    </section>
  `,
})
export class IssueExplorerComponent implements OnInit {
  readonly store = inject(IssueExplorerStore);

  readonly term = new FormControl('', {
    nonNullable: true,
  });

  ngOnInit(): void {
    // Chỉ kết nối valueChanges một lần theo owner.
    this.store.search(
      this.term.valueChanges.pipe(
        startWith(this.term.value),
        map(term => ({
          kind: 'typed' as const,
          term,
        })),
      ),
    );
  }

  refresh(): void {
    this.store.search({
      kind: 'refresh',
      term: this.term.value,
    });
  }

  saveExample(issue: Issue): void {
    // Chỉ là button demo: gửi title mới rõ ràng.
    this.store.saveTitle({
      id: issue.id,
      title: issue.title + ' (reviewed)',
    });
  }
}
~~~

### 15.1. ComponentStore có lifecycle riêng nhờ DI

`providers: [provideComponentStore(IssueExplorerStore)]` tạo một store gắn với instance component. Khi component bị destroy, Angular destroy provider instance và ComponentStore hoàn tất các subscriptions được quản lý bởi effect.

Nếu cùng class được provide ở root, nó có thể sống cho tới khi app hủy, nên không tự có semantics “rời màn hình là hủy GET”.

### 15.2. Vì sao dùng `provideComponentStore`?

`provideComponentStore` hỗ trợ đăng ký ComponentStore cùng lifecycle hooks `OnStoreInit`/`OnStateInit` khi có dùng. Với một store không dùng hooks, provider class trực tiếp có thể hoạt động, nhưng `provideComponentStore` là lựa chọn rõ ràng, nhất quán cho scope component trong ví dụ.

### 15.3. FormControl và state không phải bản sao hai chiều

`term` giữ giá trị input đang gõ; `store.query` giữ query đã được effect chấp nhận/chuẩn hóa. Trong 300 ms debounce, chúng có thể khác nhau. Đó là **hai nghĩa khác nhau**, không phải hai writable sources cho cùng một giá trị phải ép đồng bộ ngay.

### 15.4. Trong sản phẩm thật nên có form đổi tiêu đề

`saveExample` chỉ tạo title minh họa khi bấm. Một UI thật nên có `FormControl` cho từng row/dialog, validation và trạng thái dirty. Khi user bấm Lưu, lấy **snapshot title tại thời điểm submit** rồi gọi `saveTitle({id,title})`. Không đặt HTTP trực tiếp vào template hoặc đọc FormControl muộn sau khi Promise resolve.

### 15.5. Trigger input source không cần `subscribe()` riêng

Đừng viết:

~~~ts
this.term.valueChanges.subscribe(value => {
  this.store.search({
    kind: 'typed',
    term: value,
  });
});
~~~

rồi quên dọn subscription. Kết nối `this.store.search(this.term.valueChanges.pipe(...))` trực tiếp khi owner trùng lifetime giúp ComponentStore quản lý subscription nguồn. Nếu bạn chọn manual subscribe vì cần logic riêng, hãy dùng `takeUntilDestroyed` hoặc teardown tương ứng.

## 16. Nguồn input khác: route, dialog và filter

ComponentStore effect nhận input từ nhiều nguồn, nhưng **đừng hợp nhất chúng thiếu chính sách**.

### 16.1. Route param theo URL

~~~ts
import { ActivatedRoute } from '@angular/router';
import {
  map,
  distinctUntilChanged,
} from 'rxjs';

// Trong một component/owner:
const route = inject(ActivatedRoute);

const issueId$ = route.paramMap.pipe(
  map(params => params.get('id')),
  distinctUntilChanged(),
);
~~~

Nếu effect tải detail:

~~~ts
readonly loadDetail = this.effect<string | null>(id$ =>
  id$.pipe(
    switchMap(id => {
      if (!id) {
        this.clearDetail();
        return EMPTY;
      }

      return this.api.loadById(id).pipe(
        tapResponse({
          next: item => this.setDetail(item),
          error: () => this.setDetailError(),
        }),
      );
    }),
  ),
);
~~~

Đoạn này **minh họa một store khác có `api.loadById`/`clearDetail`/`setDetail`/`setDetailError`**, không phải API có sẵn trong `IssueExplorerStore` của ví dụ chính. Nó cho thấy khi ID thay đổi, latest-only GET là chính sách tự nhiên cho view detail được router tái sử dụng.

### 16.2. Form valueChanges có thể phát nhiều lần cùng nghĩa

Một form có `valueChanges` ở cấp group phát object mới mỗi lần; `distinctUntilChanged()` mặc định so reference, không tự deep-compare fields. Nếu chỉ cần `term`, dùng `map(value => value.term)` rồi `distinctUntilChanged()`, không so object toàn bộ hoặc stringify tùy tiện.

### 16.3. Hai input phải được phân loại theo intent

Một input stream từ Router và một stream click Refresh không nên nối với `mergeMap` vào cùng HTTP nếu UX yêu cầu chỉ một result hiện hành. Có thể map về cùng `SearchCommand`/`DetailCommand` rồi dùng một `switchMap`, tương tự ví dụ chính.

### 16.4. Input hợp lệ và input rỗng

Một source `string | null` cần xử lý null rõ. Không gọi `api.loadById(null as string)`. Nếu user xóa query tìm kiếm, effect có thể patch về `idle` và unsubscribe GET đang chạy; không phải hiển thị lỗi HTTP.

## 17. Trạng thái `debouncing` là một bước chuyển thật

Thông thường app chỉ có `loading:boolean` và bỏ qua giai đoạn chờ input. Nhưng với yêu cầu hủy GET ngay khi user gõ, có thể hữu ích khi phân biệt:

~~~mermaid
stateDiagram-v2
  [*] --> idle
  idle --> debouncing: Typed(term khác rỗng)
  debouncing --> debouncing: Typed mới
  debouncing --> loading: Chờ 300ms
  loading --> debouncing: Typed mới
  loading --> loading: Refresh ngay
  loading --> ready: GET thành công
  loading --> error: GET lỗi
  ready --> debouncing: Typed mới
  ready --> loading: Refresh
  error --> loading: Refresh
  debouncing --> idle: Xóa query
  loading --> idle: Xóa query
  ready --> idle: Xóa query
  error --> idle: Xóa query
~~~

### 17.1. State và input tương ứng

| Đang ở | Event | Effect làm gì | State tiếp theo |
| --- | --- | --- | --- |
| idle | Typed “angular” | Chưa GET, đặt timer 300ms | debouncing |
| debouncing “ang” | Typed “angular” | Hủy timer ang | debouncing “angular” |
| loading A | Typed B | Unsubscribe HTTP A ngay | debouncing B |
| debouncing B | 300 ms trôi qua | Gửi GET B | loading B |
| loading B | HTTP trả `[]` | Ghi empty list, fetchedAt | ready B |
| loading B | HTTP lỗi | Ghi error, cho retry | error B |
| ready B | Refresh B | Bắt đầu GET B mới | loading B |
| bất kỳ | Typed rỗng | Hủy công việc cũ, clear results | idle |

### 17.2. UI có nên giữ kết quả cũ trong lúc debouncing?

Ví dụ giữ `issues` trong state khi `debouncing/loading` nhưng template **chỉ render danh sách ở `ready`**, nên user không hiểu nhầm dữ liệu của query A là query B. Một app muốn stale-while-revalidate có thể hiển thị kết quả cũ kèm nhãn “Dữ liệu trước đó”; đó là UX và caching policy riêng.

### 17.3. Vì sao không chỉ clear `issues` khi typed?

Có thể clear ngay nếu sản phẩm yêu cầu, nhưng sẽ tạo nhiều updates hơn trong lúc gõ và có thể khiến UI nhấp nháy. Ví dụ chọn giữ list nội bộ nhưng ẩn khi status không ready. Quan trọng nhất là **view không gắn nhầm list với query hiện hành**.

## 18. Selectors, `AsyncPipe` và `selectSignal` trong cùng UI

Có hai phong cách tiêu thụ hợp lệ.

### 18.1. Observable + AsyncPipe

~~~html
@if (store.vm$ | async; as vm) {
  <p>{{ vm.issues.length }} issue</p>
}
~~~

Cần import `AsyncPipe` từ `@angular/common` vào component standalone. `AsyncPipe` subscribe/unsubscribe theo lifecycle view.

### 18.2. Signal read bridge

~~~html
@if (store.status(); as state) {
  <p>Trạng thái: {{ state.kind }}</p>
}
~~~

`selectSignal` trả Signal để template đọc trực tiếp. Chúng chỉ đọc state của ComponentStore; không tự tạo HTTP.

### 18.3. Đừng dùng cả hai chỉ vì “càng reactive càng tốt”

Nếu một template đã dùng Signals cho status/issues, không cần vừa subscribe vào `vm$` vừa tạo một writable `vmSignal` để copy dữ liệu. Chọn một hình thức đọc chủ đạo theo nhu cầu component.

### 18.4. Debounce selector khác debounce command

- `select(...,{debounce:true})`: coalesces emissions của selectors khi các state updates xảy ra đồng bộ trong microtask (theo API/version).
- `timer(300)`/`debounceTime(300)` trên input: trì hoãn **việc tạo HTTP** từ user event.

Chúng khác nguồn, mục đích và kết quả. Test `vm$` emit mấy lần không thể thay test HTTP request có được giảm hay không.


## 19. Vòng đời: effect được subscribe đến khi nào?

`ComponentStore.effect` tạo pipeline được subscribe trong lifetime của **ComponentStore instance**. Điều này thường giúp dọn các inner subscriptions khi store bị destroy.

~~~text
Component IssueExplorerComponent
  |
  +-- provider IssueExplorerStore
         |
         +-- search effect subscription
         |     +-- FormControl valueChanges source
         |     +-- debounce timer hoặc GET đang pending
         |
         +-- saveTitle effect subscription
               +-- PATCH cho issue i1
               +-- PATCH cho issue i2
~~~

Khi component/provider thực sự destroy, ComponentStore hoàn tất/teardown các streams đang quản lý. Việc unsubscribe HTTP client không bảo đảm mọi backend side effect đã rollback.

### 19.1. Scope là điều quyết định, không phải tên class

| Cách provide | Lifetime thường gặp | Hệ quả |
| --- | --- | --- |
| Component `providers` | Component instance | Mỗi component có state/effects riêng |
| Dialog `providers` | Dialog/overlay instance | Đóng dialog có thể dọn theo injector |
| Shared parent component | Parent và children | Nhiều child cùng một instance |
| Route/environment injector | Theo route/injector thực tế | Có thể liên quan lazy loading/reuse |
| Root provider | App lifetime | Không tự dọn khi một page rời view |

Nếu store root nhận input từ một FormControl component ngắn hạn, phải nắm đúng lifetime của subscription được nối. ComponentStore không thể đoán rằng “rời route là không còn cần” nếu owner thật còn sống.

### 19.2. `provideComponentStore` và lifecycle hooks

~~~ts
import {
  ComponentStore,
  OnStateInit,
  OnStoreInit,
  provideComponentStore,
} from '@ngrx/component-store';
import { Component, Injectable } from '@angular/core';

@Injectable()
class PanelStore extends ComponentStore<{ open: boolean }>
  implements OnStoreInit, OnStateInit {

  constructor() {
    super({ open: false });
  }

  ngrxOnStoreInit(): void {
    // Chạy khi store instance được khởi tạo qua provider.
  }

  ngrxOnStateInit(): void {
    // Chạy sau khi state khởi tạo lần đầu.
  }
}

@Component({
  selector: 'app-panel-demo',
  standalone: true,
  template: '',
  providers: [provideComponentStore(PanelStore)],
})
class PanelDemoComponent {}
~~~

Đây là snippet minh họa hook cùng component provider hợp lệ. `provideComponentStore` hỗ trợ cơ chế gọi hooks đúng thứ tự theo provider. Không gọi `ngrxOnStoreInit()` hoặc `ngrxOnStateInit()` thủ công.

### 19.3. RouteReuseStrategy và destroy không chắc chắn trùng navigation

Một route được cache/reuse có thể giữ component hoặc provider lâu hơn việc thay URL. Nếu cleanup quan trọng cho request user A khi đổi phiên, dùng explicit session-change/cancel policy bên cạnh lifecycle; không chỉ dựa vào `ngOnDestroy`.

### 19.4. Subscription đầu vào được nối một lần

~~~ts
// Tốt khi run một lần ở ngOnInit:
this.store.search(this.term.valueChanges.pipe(/* map */));
~~~

Nếu chạy câu này ở mọi `ngAfterViewChecked` hoặc mỗi click, cùng một Observable có thể được subscribe nhiều lần, khiến một lần gõ phát nhiều trigger. Tính năng tự teardown **không sửa được duplicate subscription trong lúc store vẫn sống**.

### 19.5. Nguồn ngoài Observable

Không phải mọi listener, timer hoặc WebSocket mở ngoài Observable đều tự dọn. Nếu effect dùng `fromEvent` hoặc custom Observable có teardown đúng, unsubscribe có thể dọn listener. Nếu method tự gọi `window.addEventListener` hoặc `setInterval` mà không trả teardown, ComponentStore không thể tự loại bỏ tài nguyên đó.

## 20. Khi cần dữ liệu hiện tại từ Store trong effect

Một command có thể chỉ chứa ID nhưng API request cần kèm filter/current user scope. Có hai hướng:

1. Truyền **snapshot cần thiết trong command** lúc user thực hiện thao tác.
2. Kết hợp với **state stream tại thời điểm xử lý** bằng `withLatestFrom`/`concatLatestFrom` hoặc `this.get()` theo hợp đồng.

### 20.1. Snapshot lúc user bấm Submit

~~~ts
interface SubmitCommand {
  readonly issueId: string;
  readonly title: string;
  readonly editorRevision: number;
}

const command: SubmitCommand = {
  issueId: issue.id,
  title: titleForm.value.trim(),
  editorRevision: revisionAtSubmit,
};

store.submit(command);
~~~

Nếu user tiếp tục gõ sau lúc bấm, payload đã submit phải giữ **giá trị của thời điểm nhấn**, không tự đổi thành text hiện tại khi HTTP response tới.

### 20.2. Dùng latest state khi đó là ý nghĩa cần thiết

~~~ts
readonly refresh = this.effect<void>(trigger$ =>
  trigger$.pipe(
    map(() => this.get().query),
    filter(term => term.length > 0),
    switchMap(term => this.api.search(term)),
  ),
);
~~~

Đây là **một đoạn minh họa rút gọn** chưa patch loading/error và không nên dùng song song với `search` trong cùng store nếu cả hai có thể GET và ghi cùng result. Nó chỉ cho thấy command “refresh query hiện hành” có thể lấy query lúc xử lý.

### 20.3. `withLatestFrom` cần nguồn đã phát giá trị

~~~ts
origin$.pipe(
  withLatestFrom(this.query$),
  // [command, latestQuery]
);
~~~

Nếu Observable phụ chưa phát lần nào, một command có thể chưa tạo output từ `withLatestFrom`. ComponentStore selectors với state khởi tạo thường cung cấp giá trị cho subscriber, nhưng **vẫn phải đảm bảo nguồn state đã init** và hiểu timing.

### 20.4. Không kéo state thay đổi sau await về thời điểm submit

Nếu command cần lưu `title='A'`, đừng đến lúc response mới đọc `formControl.value==='B'` rồi ghi nhận đó là title đã được server lưu. Snapshot payload và server-confirmed response là hai dữ kiện khác nhau.

## 21. Phân biệt retry, refresh và revalidation

Ba thao tác có thể đều gây HTTP nhưng mang ý nghĩa khác:

- **Retry:** sau lỗi, người dùng yêu cầu lại cùng command vì lần trước không thành công.
- **Refresh:** người dùng yêu cầu lấy dữ liệu mới kể cả khi query không đổi.
- **Revalidate:** cache policy quyết định dữ liệu đã stale và cần xác thực lại.

### 21.1. Retry sau lỗi trong ComponentStore

`tapResponse` hoặc inner `catchError` giữ effect stream còn sống. UI có thể gọi:

~~~ts
store.search({
  kind: 'refresh',
  term: store.query(),
});
~~~

Với status error, ví dụ chuyển sang loading và gửi GET mới. Không cần phá store instance rồi tạo lại chỉ để khôi phục một luồng bị lỗi nếu effect đã được viết đúng.

### 21.2. Auto retry phải có giới hạn

~~~ts
import {
  retry,
  timer,
} from 'rxjs';

api.search(term).pipe(
  retry({
    count: 2,
    delay: (_error, attempt) =>
      timer(attempt * 500),
  }),
);
~~~

Đây là ý tưởng tối đa hai lần retry bổ sung; trong product cần xét mã lỗi, exponential backoff, jitter, rate-limit, offline status và điều kiện hủy request. Không retry vô hạn lệnh POST/PATCH mà không có idempotency contract.

### 21.3. Đặt retry trong inner để policy hủy được áp dụng

Nếu retry nằm trong HTTP inner thuộc `switchMap`, khi query mới đến, retry timer và HTTP cũ cũng bị unsubscribe. Nếu retry ở ngoài toàn bộ effect, nó có thể resubscribe cả stream theo cách bạn không mong muốn.

### 21.4. Refresh không phải một thay đổi của query state

`query='angular'` rồi bấm Refresh không cần `query` đổi để hành động có ý nghĩa. Dùng `SearchCommand {kind:'refresh'}` thay vì `signal.set(sameValue)` và hy vọng equality sẽ tạo event mới.

## 22. Loading, error và kết quả rỗng: tránh các trạng thái mâu thuẫn

State quá đơn giản:

~~~ts
interface BadSearchState {
  readonly loading: boolean;
  readonly hasError: boolean;
  readonly issues: readonly Issue[];
}
~~~

Có thể xuất hiện `loading=true` và `hasError=true` không có quy tắc rõ. Một transition GET A bị hủy rồi GET B bắt đầu có thể khiến cleanup A đặt `loading=false`.

### 22.1. Discriminated union thể hiện các bước

~~~ts
type SearchStatus =
  | { kind: 'idle' }
  | { kind: 'debouncing'; term: string }
  | { kind: 'loading'; term: string; requestId: number }
  | { kind: 'ready'; term: string; fetchedAt: number }
  | { kind: 'error'; term: string; message: string };
~~~

Bạn có thể thêm `stale`, `offline` hoặc `unauthorized` nếu domain cần, nhưng đừng mở rộng chỉ vì “có thể xảy ra” mà chưa có UX/transition rõ ràng.

### 22.2. Không đồng nhất `ready + []` với lỗi HTTP

Một GET trả `[]` là kết quả thành công. Component template:

~~~html
@case ('ready') {
  @if (store.issues().length === 0) {
    <p>Không có issue phù hợp.</p>
  }
}
~~~

Nếu API lỗi, hiển thị `error` và nút Retry/Refresh; không trả `[]` từ `catchError` rồi nói với user “không có kết quả” như một sự thật nghiệp vụ.

### 22.3. Đừng để cleanup request A ghi đè status B

~~~ts
// Anti-pattern:
switchMap(term =>
  api.search(term).pipe(
    finalize(() => this.patchState({ status: {kind:'idle'} })),
  ),
);
~~~

Khi A bị unsubscribe bởi B, `finalize` A sẽ chạy ngay. Tuỳ thời điểm B đặt loading, state có thể nhấp nháy hoặc sai. Nếu cần finalize để dọn tài nguyên, kiểm tra request ID/owner trước khi patch.

### 22.4. Thời điểm tăng request ID

Trong ví dụ, request ID tăng **khi HTTP thực sự bắt đầu sau timer**, không tăng cho từng keystroke bị debounce. Khi user gõ B trong lúc A đang pending, outer `switchMap` đã unsubscribe A; status chuyển sang debouncing B. Một callback A ngoài pipeline nếu còn đến sau vẫn phải qua guard trạng thái/request ID để được phép ghi.

## 23. Cùng một resource: nhiều đường trigger có cần hợp nhất?

Hai effects độc lập cùng ghi `issues`:

~~~ts
readonly loadOnType = this.effect<string>(...);
readonly loadOnRefresh = this.effect<void>(...);
~~~

Không có gì tự động bảo đảm hai hiệu ứng phối hợp về thứ tự.

Timeline:

~~~text
t0: loadOnType("ang") -> GET A
t1: loadOnRefresh()  -> GET B
t2: GET B về, ghi kết quả B
t3: GET A về, ghi kết quả A, dù A không còn mong muốn
~~~

**Một outer `switchMap` chung** (như IssueExplorerStore chính) làm rõ latest-only giữa tất cả trigger thuộc một view. Nếu cần điều phối phức tạp hơn, tạo command bus/event union hoặc resource service có key/correlation contract.

### 23.1. Không gom các resource độc lập thành một switchMap

Tải danh sách issue và tải profile user là hai resource độc lập. Nếu bạn đưa cả hai vào một `switchMap` với mục tiêu “mỗi lúc chỉ một HTTP toàn màn hình”, mỗi lần refresh profile có thể hủy tìm issue. Tách owner/effect khi có hai resource độc lập, hoặc keyed concurrency khi nhiều query keys.

### 23.2. Chọn operator bằng ranh giới resource

| Tình huống | Ranh giới | Chính sách |
| --- | --- | --- |
| Search query đang xem | Một result panel | Latest-only |
| Issue detail theo ID Router | Một detail view | Latest-only theo route |
| Save title nhiều issue | Từng issue ID | Parallel khác ID, single-flight cùng ID |
| Submit form một order | Một form operation | Exhaust/queue/idempotency |
| Import file từng batch | Queue hoặc worker pool | Concurrency giới hạn |
| Thông báo websocket | Luồng events độc lập | Xử lý từng event, retry/reconnect |

### 23.3. `mergeMap(project, 4)` là throttle concurrency, không phải dedup

Giới hạn bốn HTTP đồng thời giúp không tạo quá nhiều connections, nhưng nếu cùng ID phát hai commands, cả hai vẫn vào queue. Dedup theo key cần logic riêng.

## 24. Cache, TTL và ComponentStore effect

Effect tổ chức HTTP **không tự cache kết quả nghiệp vụ**. Mỗi lần Refresh được chấp nhận có thể gửi GET mới, ngay cả khi `issues` đang chứa kết quả fresh.

### 24.1. Một cache hit cần quy tắc riêng

~~~ts
interface SearchCacheEntry {
  readonly queryKey: string;
  readonly issues: readonly Issue[];
  readonly fetchedAt: number;
  readonly status: 'ready';
}
~~~

Muốn cache theo query, phải định nghĩa:

- Key có đủ query, page, sort, filter, user/tenant scope không?
- TTL còn hợp lệ không?
- Query đang loading có chặn request trùng không?
- Khi PATCH title, query indexes nào phải invalidated?
- Cache có bị clear khi logout không?
- Có limit bộ nhớ/eviction không?

### 24.2. Không để `Date.now()` trong selector mà mong TTL tự tick

~~~ts
const fresh = this.selectSignal(state =>
  Date.now() - state.status.fetchedAt < 30_000,
);
~~~

Nếu timestamp không phải dependency có đổi, selector/Signal không tự phát mỗi khi 30 giây trôi qua. Kiểm tra TTL tại **thời điểm command** với clock có thể test được hoặc đưa tick Signal rõ ràng nếu UI phải hiển thị countdown.

### 24.3. Local ComponentStore có thể không cần query cache

Nếu Issue Explorer chỉ sống vài phút và người dùng muốn luôn tìm mới theo từng query, debounce + switchMap có thể đủ. Đừng tự xây Map cache theo mọi string chỉ để tiết kiệm một request chưa đo được.

### 24.4. Khi data phải shared giữa nhiều views

Có thể chuyển ownership tới shared feature service/NgRx Store hoặc một query-cache service; không phải mọi component cần cùng một ComponentStore root. Cần kiểm tra auth scope, SSR isolation và invalidation, không chỉ refactor tên provider.

## 25. Tính nhất quán của PATCH: non-optimistic và optimistic

Ví dụ chính chọn **non-optimistic**:

~~~text
User bấm Save (title mới)
  -> saves[id] = saving
  -> HTTP PATCH
  -> server xác nhận Issue
  -> update issues[id] bằng response đầy đủ
  -> xóa saves[id]
~~~

Nếu PATCH lỗi, `issues[id]` vẫn là bản đã được xác nhận trước đó; `saves[id]` chuyển error.

### 25.1. Lợi ích của non-optimistic

- Không phải rollback một title đã hiển thị sớm.
- Dễ test: trước khi flush HTTP, title vẫn cũ.
- Khi lỗi, dữ liệu nguồn không bị thay bằng draft chưa lưu.

Đổi lại, UI phải cho feedback pending rõ để user không nghĩ Save không hoạt động.

### 25.2. Optimistic update cần snapshot và operation ID

Nếu muốn thay title ngay, cần giữ bản cũ và có guard rollback:

~~~ts
type OptimisticSave = {
  readonly operationId: number;
  readonly issueId: string;
  readonly previousTitle: string;
  readonly submittedTitle: string;
};
~~~

Khi lỗi, **chỉ rollback nếu operationId còn hiện hành**, và không ghi đè thay đổi mới hơn của user hoặc cập nhật server khác. Một snapshot toàn bộ danh sách trước HTTP rồi thay lại sau lỗi là nguy hiểm vì có thể xóa những cập nhật hợp lệ xảy ra trong khi chờ.

### 25.3. PATCH success của issue không còn trong view

Ví dụ `acceptSave` kiểm tra ID vẫn nằm trong `issues` hiện hành trước khi map. Nếu user đã đổi query sang danh sách không chứa i1, PATCH i1 vẫn có thể thành công phía server nhưng không được tự thêm i1 vào result panel đang hiển thị query khác.

Nếu muốn cache entity chung, cần owner normalized entity/cache khác; đừng coi search result list là toàn bộ database.

### 25.4. HTTP cancel không rollback write

Khi component destroy sau khi gửi PATCH, subscription có thể bị hủy. Server có thể vẫn hoàn tất. Nếu nghiệp vụ cần xác nhận giao dịch, nên truy vấn lại trạng thái đã commit từ server, hoặc chọn owner operation dài hơn component, cùng idempotency/version policy.

## 26. Bảo mật và phạm vi dữ liệu

- Không đưa access token, mật khẩu hay OTP vào `SearchCommand`, `SaveTitleCommand` hoặc client-side logs chỉ để debug.
- Đừng tin `issueId` trong component là bằng chứng user có quyền sửa; backend phải kiểm tra.
- Nếu search response cá nhân hóa, không dùng chung cache mutable toàn server giữa SSR requests khác người dùng.
- Khi logout/chuyển tenant, bỏ hoặc cô lập state/query cache phiên cũ.
- HTTP error có thể chứa URL/token/raw stack; UI nên hiển thị thông điệp được kiểm soát, logging phải lọc dữ liệu nhạy cảm.
- Một request bị unsubscribe không có nghĩa server đã quên dữ liệu hoặc thu hồi thay đổi.

### 26.1. Client operation ID không phải security boundary

`requestId`/`operationId` giúp state không nhận stale callback; chúng không ngăn người dùng cố ý gửi request trái phép và không thay thế server authorization.

### 26.2. Scope instance có ý nghĩa với SSR

Đặt ComponentStore ở component/route provider theo render request có thể giúp tránh state leak khi framework xử lý đúng scope. Nhưng một mutable module-level Map hoặc singleton root process tự tạo không được cô lập theo request có thể làm lộ kết quả user A cho user B. Khi SSR, kiểm tra owner ở **server request boundary**.


## 27. Chuẩn bị bộ test ComponentStore với HTTP giả

Muốn chứng minh effect có hủy request, gửi lệnh trùng hay tiếp tục sau lỗi, chỉ test reducer/updater là chưa đủ. Dùng `HttpTestingController` để quan sát method, params, request pending và cờ `cancelled`.

~~~ts
// issue-explorer.store.spec.ts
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
import { provideComponentStore } from '@ngrx/component-store';
import { Subject } from 'rxjs';

import { IssueExplorerStore } from './issue-explorer.store';
import { Issue, SearchCommand } from './issue.models';

const issueA: Issue = {
  id: 'i1',
  title: 'Fix Angular router',
  kind: 'bug',
  updatedAt: '2026-12-01T08:00:00Z',
};

const issueB: Issue = {
  id: 'i2',
  title: 'Review RxJS operators',
  kind: 'feature',
  updatedAt: '2026-12-02T08:00:00Z',
};

function configureStoreTest() {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideComponentStore(IssueExplorerStore),
    ],
  });

  return {
    store: TestBed.inject(IssueExplorerStore),
    http: TestBed.inject(HttpTestingController),
  };
}

function expectSearch(
  http: HttpTestingController,
  term: string,
) {
  return http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/issues' &&
    req.params.get('q') === term,
  );
}

function loadInitialIssues(
  store: IssueExplorerStore,
  http: HttpTestingController,
): void {
  store.search({
    kind: 'refresh',
    term: 'Angular',
  });

  expectSearch(http, 'angular').flush([
    issueA,
    issueB,
  ]);
}
~~~

### 27.1. Vì sao test HTTP thay vì chỉ spy updater?

Một updater có thể tạo state cuối chính xác ngay cả khi effect đã gửi **hai HTTP trùng**, request A chưa được hủy hoặc error làm outer stream chết. `HttpTestingController.expectOne/expectNone` phân biệt các trường hợp đó.

### 27.2. Cấu hình providers phải đúng thứ tự

~~~ts
providers: [
  provideHttpClient(),
  provideHttpClientTesting(),
]
~~~

`provideHttpClientTesting()` thay HTTP backend sau khi `provideHttpClient()` cấu hình client. TestBed cần được reset giữa các `it` theo cấu hình runner để không dùng lại ComponentStore instance hoặc pending timers từ test khác.

## 28. Test debounce, distinct và hủy GET ngay khi input mới

### 28.1. Typed chỉ tạo GET sau 300 ms

~~~ts
it('typed chờ 300ms trước HTTP', fakeAsync(() => {
  const { store, http } = configureStoreTest();

  store.search({
    kind: 'typed',
    term: '  Angular  ',
  });

  expect(store.query()).toBe('angular');
  expect(store.status().kind).toBe('debouncing');

  tick(299);
  http.expectNone(req => req.url === '/api/issues');

  tick(1);

  expect(store.status().kind).toBe('loading');

  expectSearch(http, 'angular').flush([issueA]);

  expect(store.status().kind).toBe('ready');
  expect(store.issues()).toEqual([issueA]);

  http.verify();
}));
~~~

Nếu GET được gửi ngay ở event typed, test `expectNone` sẽ thất bại. Đừng chỉ assert kết quả sau 300 ms mà bỏ qua thời điểm request bắt đầu.

### 28.2. Keystroke B thay timer của A

~~~ts
it('typed B hủy timer A, chỉ gửi GET B', fakeAsync(() => {
  const { store, http } = configureStoreTest();

  store.search({ kind: 'typed', term: 'ang' });
  tick(100);

  store.search({
    kind: 'typed',
    term: 'angular',
  });

  tick(299);
  http.expectNone(req => req.url === '/api/issues');

  tick(1);

  expectSearch(http, 'angular').flush([issueA]);

  expect(store.issues().map(item => item.id))
    .toEqual(['i1']);

  http.verify();
}));
~~~

Vì outer `switchMap` nhận raw command, timer của `ang` bị unsubscribe trước khi tạo HTTP. Chỉ query cuối vượt 300 ms yên tĩnh mới gửi GET.

### 28.3. HTTP A bị hủy **trước khi** B chờ đủ 300 ms

~~~ts
it('typed B hủy HTTP A ngay khi B tới', fakeAsync(() => {
  const { store, http } = configureStoreTest();

  store.search({
    kind: 'refresh',
    term: 'angular',
  });

  const requestA = expectSearch(http, 'angular');

  store.search({
    kind: 'typed',
    term: 'rxjs',
  });

  // Không tick(300) mà A đã bị unsubscribe.
  expect(requestA.cancelled).toBe(true);
  expect(store.status().kind).toBe('debouncing');

  tick(299);
  http.expectNone(req => req.url === '/api/issues');

  tick(1);

  const requestB = expectSearch(http, 'rxjs');
  requestB.flush([issueB]);

  expect(store.issues()).toEqual([issueB]);
  expect(store.status().kind).toBe('ready');

  http.verify({ ignoreCancelled: true });
}));
~~~

Nếu đặt `debounceTime(300)` **trước** `switchMap`, A có thể chưa bị unsubscribe ngay lúc B vừa nhập. Test này phân biệt hai policy chứ không chỉ cùng kết quả cuối.

### 28.4. Typed cùng normalized term liên tiếp không tạo duplicate GET

~~~ts
it('typed cùng query chuẩn hóa được dedup', fakeAsync(() => {
  const { store, http } = configureStoreTest();

  store.search({
    kind: 'typed',
    term: ' Angular ',
  });

  store.search({
    kind: 'typed',
    term: 'angular',
  });

  tick(300);

  expectSearch(http, 'angular').flush([issueA]);

  http.expectNone(req => req.url === '/api/issues');
  expect(store.query()).toBe('angular');

  http.verify();
}));
~~~

Trong ví dụ, chỉ **hai event typed kề nhau** cùng term chuẩn hóa được bỏ lượt sau. `Refresh` vẫn là command mới; không có `distinctUntilChanged` vô điều kiện cho mọi loại input.

## 29. Test Refresh, lỗi HTTP, rỗng và xóa query

### 29.1. Refresh cùng query phải gửi GET mới

~~~ts
it('hai Refresh cùng query vẫn là hai commands', () => {
  const { store, http } = configureStoreTest();

  store.search({ kind: 'refresh', term: 'Angular' });
  const first = expectSearch(http, 'angular');

  store.search({ kind: 'refresh', term: 'Angular' });

  expect(first.cancelled).toBe(true);

  expectSearch(http, 'angular').flush([issueA]);

  expect(store.status().kind).toBe('ready');
  http.verify({ ignoreCancelled: true });
});
~~~

### 29.2. Lỗi HTTP không kết thúc effect

~~~ts
it('GET lỗi rồi Refresh vẫn chạy', () => {
  const { store, http } = configureStoreTest();

  store.search({ kind: 'refresh', term: 'angular' });

  expectSearch(http, 'angular').flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  expect(store.status().kind).toBe('error');
  expect(store.issues()).toEqual([]);

  store.search({ kind: 'refresh', term: 'angular' });

  expectSearch(http, 'angular').flush([issueA]);

  expect(store.status().kind).toBe('ready');
  expect(store.issues()).toEqual([issueA]);

  http.verify();
});
~~~

`tapResponse` nằm ở HTTP inner nên lỗi một GET không khiến outer effect bỏ các input tiếp theo.

### 29.3. Thành công rỗng là `ready`, không phải error

~~~ts
it('GET [] là kết quả thành công rỗng', () => {
  const { store, http } = configureStoreTest();

  store.search({
    kind: 'refresh',
    term: 'khong-co-ket-qua',
  });

  expectSearch(http, 'khong-co-ket-qua').flush([]);

  expect(store.status().kind).toBe('ready');
  expect(store.issues()).toEqual([]);

  http.verify();
});
~~~

### 29.4. Xóa term hủy GET và chuyển idle

~~~ts
it('term rỗng hủy request pending và clear UI state', () => {
  const { store, http } = configureStoreTest();

  store.search({ kind: 'refresh', term: 'Angular' });

  const pending = expectSearch(http, 'angular');

  store.search({ kind: 'typed', term: '   ' });

  expect(pending.cancelled).toBe(true);
  expect(store.query()).toBe('');
  expect(store.issues()).toEqual([]);
  expect(store.status().kind).toBe('idle');

  http.verify({ ignoreCancelled: true });
});
~~~

Xóa query là một hành động nhập liệu dẫn đến `idle`; nó không đồng nghĩa server trả `[]` thành công cho một query đã gửi.

## 30. Test lệnh PATCH: cùng ID chặn trùng, khác ID song song

### 30.1. Cùng issue đang saving chỉ gửi một HTTP

~~~ts
it('một ID đang saving không nhận PATCH thứ hai', () => {
  const { store, http } = configureStoreTest();

  loadInitialIssues(store, http);

  store.saveTitle({
    id: 'i1',
    title: 'Fix Angular guards',
  });

  const first = http.expectOne(req =>
    req.method === 'PATCH' &&
    req.url === '/api/issues/i1',
  );

  expect(first.request.body).toEqual({
    title: 'Fix Angular guards',
  });

  expect(store.saves()['i1']?.kind).toBe('saving');

  store.saveTitle({
    id: 'i1',
    title: 'Do not send',
  });

  http.expectNone('/api/issues/i1');

  // Non-optimistic: trước HTTP success, title vẫn cũ.
  expect(store.issues().find(i => i.id === 'i1')?.title)
    .toBe('Fix Angular router');

  first.flush({
    ...issueA,
    title: 'Fix Angular guards',
  });

  expect(store.saves()['i1']).toBeUndefined();
  expect(store.issues().find(i => i.id === 'i1')?.title)
    .toBe('Fix Angular guards');

  http.verify();
}));
~~~

Điều được chứng minh không chỉ là state saving ổn, mà là **lần bấm thứ hai không tạo PATCH**.

### 30.2. i1 và i2 có thể lưu song song, response đảo thứ tự

~~~ts
it('hai ID độc lập đều lưu dù i2 về trước', () => {
  const { store, http } = configureStoreTest();

  loadInitialIssues(store, http);

  store.saveTitle({ id: 'i1', title: 'Angular A' });
  store.saveTitle({ id: 'i2', title: 'RxJS B' });

  const patchA = http.expectOne('/api/issues/i1');
  const patchB = http.expectOne('/api/issues/i2');

  expect(store.saves()['i1']?.kind).toBe('saving');
  expect(store.saves()['i2']?.kind).toBe('saving');

  patchB.flush({
    ...issueB,
    title: 'RxJS B',
  });

  expect(store.saves()['i2']).toBeUndefined();
  expect(store.saves()['i1']?.kind).toBe('saving');

  patchA.flush({
    ...issueA,
    title: 'Angular A',
  });

  expect(store.saves()['i1']).toBeUndefined();

  expect(store.issues().find(i => i.id === 'i1')?.title)
    .toBe('Angular A');

  expect(store.issues().find(i => i.id === 'i2')?.title)
    .toBe('RxJS B');

  http.verify();
});
~~~

Một `exhaustMap` global có thể bỏ lệnh i2 khi i1 pending; `mergeMap` cùng `claimSave` theo ID cho policy của ví dụ.

### 30.3. HTTP PATCH lỗi: không sửa title nguồn, cho retry

~~~ts
it('PATCH lỗi giữ title cũ và có thể retry', () => {
  const { store, http } = configureStoreTest();

  loadInitialIssues(store, http);

  store.saveTitle({
    id: 'i1',
    title: 'Angular reviewed',
  });

  http.expectOne('/api/issues/i1').flush('Conflict', {
    status: 409,
    statusText: 'Conflict',
  });

  expect(store.saves()['i1']?.kind).toBe('error');
  expect(store.issues().find(i => i.id === 'i1')?.title)
    .toBe('Fix Angular router');

  store.saveTitle({
    id: 'i1',
    title: 'Angular reviewed',
  });

  http.expectOne('/api/issues/i1').flush({
    ...issueA,
    title: 'Angular reviewed',
  });

  expect(store.saves()['i1']).toBeUndefined();
  expect(store.issues().find(i => i.id === 'i1')?.title)
    .toBe('Angular reviewed');

  http.verify();
});
~~~

Bài test cho thấy effect vẫn nghe lệnh mới và status cho phép retry. Với 409 thực tế, phải có chính sách giải quyết conflict/version; không hiểu test này là khuyến nghị retry mù quáng mọi request 409.

### 30.4. Command không hợp lệ không phát HTTP

~~~ts
it('ID không tồn tại, title rỗng hoặc bằng cũ đều no-op', () => {
  const { store, http } = configureStoreTest();

  loadInitialIssues(store, http);
  const previous = store.issues();

  store.saveTitle({ id: 'missing', title: 'X' });
  store.saveTitle({ id: 'i1', title: '   ' });
  store.saveTitle({
    id: 'i1',
    title: 'Fix Angular router',
  });

  http.expectNone(req => req.method === 'PATCH');

  expect(store.issues()).toBe(previous);
  expect(Object.keys(store.saves())).toEqual([]);

  http.verify();
});
~~~

`claimSave` kiểm tra input, ID và trạng thái đang saving **trước HTTP**. Nó không nên clone state hay gửi request nếu command không có ý nghĩa.


## 31. Response PATCH về sau khi người dùng đã đổi query

PATCH theo ID và GET theo query là **hai operation khác nhau**. Một PATCH có thể hoàn tất khi issue đó không còn nằm trong search result list.

~~~ts
it('PATCH i1 về sau query khác không hồi sinh i1', () => {
  const { store, http } = configureStoreTest();

  loadInitialIssues(store, http);

  store.saveTitle({
    id: 'i1',
    title: 'Angular updated',
  });

  const patch = http.expectOne('/api/issues/i1');

  // Người dùng đổi view trong khi PATCH i1 còn pending.
  store.search({
    kind: 'refresh',
    term: 'rxjs',
  });

  expectSearch(http, 'rxjs').flush([issueB]);

  expect(store.issues().map(issue => issue.id))
    .toEqual(['i2']);

  patch.flush({
    ...issueA,
    title: 'Angular updated',
  });

  // Không tự thêm i1 vào result panel đang xem query khác.
  expect(store.issues().map(issue => issue.id))
    .toEqual(['i2']);

  expect(store.saves()['i1']).toBeUndefined();
  expect(store.status().kind).toBe('ready');

  http.verify();
});
~~~

### 31.1. Vì sao không hủy PATCH theo query?

User đã bấm Save title cho i1. Việc chuyển search query không đồng nghĩa yêu cầu lưu phải bị hủy/rollback. Bởi vậy demo dùng **hai effects độc lập** theo hai resource: latest-only GET cho result panel, PATCH theo từng issue ID.

### 31.2. Mục đích của guard trong `acceptSave`

`acceptSave` nhận response server nhưng chỉ map cập nhật `issues` khi ID vẫn còn trong danh sách. Nó **không biến search result array thành entity dictionary toàn ứng dụng**. Nếu nhiều màn hình cần chia sẻ issue i1 ngoài view này, cần một owner/cache khác với policy version và invalidation.

### 31.3. Khi nào phải dọn `saves` ngoài view?

Nếu i1 không còn trong kết quả mà PATCH vẫn pending, giữ operation metadata đến khi outcome về giúp tránh command trùng nếu i1 xuất hiện lại trước khi hoàn tất. Nhưng nếu màn hình tìm kiếm nhiều ID và error metadata cũ không được dọn, `saves` có thể lớn dần. Có thể evict error entries theo query/TTL sau khi UI đã hiển thị lỗi, trong khi pending operations nên có ownership rõ ràng.

## 32. Test kết nối input Observable và unsub đúng phạm vi

Một điểm đặc thù của ComponentStore effect: trigger có thể nhận **nguồn Observable liên tục**, đồng thời cũng chấp nhận các giá trị đơn.

~~~ts
it('ngắt input source không phá effect instance', () => {
  const { store, http } = configureStoreTest();

  const source = new Subject<SearchCommand>();

  const connection = store.search(source);

  source.next({
    kind: 'refresh',
    term: 'angular',
  });

  expectSearch(http, 'angular').flush([issueA]);

  // Chỉ ngắt subscription của input source.
  connection.unsubscribe();

  source.next({
    kind: 'refresh',
    term: 'rxjs',
  });

  http.expectNone(req => req.url === '/api/issues');

  // Effect vẫn có thể nhận lệnh trực tiếp.
  store.search({
    kind: 'refresh',
    term: 'rxjs',
  });

  expectSearch(http, 'rxjs').flush([issueB]);

  expect(store.issues()).toEqual([issueB]);
  http.verify();
});
~~~

### 32.1. Subscription của connection khác lifetime effect

`store.search(source$)` trả subscription để nối nguồn `source$` vào effect. `connection.unsubscribe()` ngắt **nguồn này**, không hủy toàn bộ pipeline gắn với ComponentStore instance. Một trigger giá trị trực tiếp sau đó vẫn hoạt động nếu store còn sống.

### 32.2. Tránh kết nối một Observable hai lần

~~~ts
store.search(source$);
store.search(source$);
~~~

Khi cả hai connections đang sống, một emission từ `source$` có thể được chuyển thành **hai trigger**. `switchMap` có thể hủy GET của trigger đầu gần như tức thì nên state cuối vẫn đúng, nhưng tạo request thừa hoặc loading nhấp nháy. Nối source đúng một lần trong `ngOnInit` hoặc lifecycle owner.

### 32.3. Nguồn Observable có teardown tốt

~~~ts
const events$ = new Observable<string>(subscriber => {
  const listener = (event: Event) => {
    subscriber.next((event.target as HTMLInputElement).value);
  };

  element.addEventListener('input', listener);

  return () => element.removeEventListener('input', listener);
});
~~~

Ví dụ minh họa custom Observable với cleanup. Nếu callback đăng ký DOM listener ngoài Observable và không trả cleanup, unsubscribe từ ComponentStore sẽ không tự xóa listener ấy. Trong Angular nên cân nhắc `FormControl.valueChanges`, `fromEvent`, hoặc lifecycle-aware APIs.

## 33. Test component, FormControl và owner destroy

Khi `IssueExplorerStore` được provide trong `IssueExplorerComponent`, **không lấy store bằng `TestBed.inject(IssueExplorerStore)`** nếu nó chỉ có ở component injector. Dùng `fixture.debugElement.injector.get(...)`.

### 33.1. Gõ input → GET → UI hiển thị

~~~ts
// issue-explorer.component.spec.ts
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { IssueExplorerComponent } from './issue-explorer.component';
import { IssueExplorerStore } from './issue-explorer.store';

it('FormControl input cập nhật UI sau GET', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [IssueExplorerComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(
    IssueExplorerComponent,
  );

  const http = TestBed.inject(HttpTestingController);
  const store = fixture.debugElement.injector.get(
    IssueExplorerStore,
  );

  fixture.detectChanges();

  const input: HTMLInputElement =
    fixture.nativeElement.querySelector('#issue-term');

  input.value = '  Angular ';
  input.dispatchEvent(new Event('input'));
  fixture.detectChanges();

  expect(store.status().kind).toBe('debouncing');

  tick(300);

  http.expectOne(req =>
    req.url === '/api/issues' &&
    req.params.get('q') === 'angular',
  ).flush([issueA]);

  fixture.detectChanges();

  expect(store.status().kind).toBe('ready');
  expect(fixture.nativeElement.textContent)
    .toContain('Fix Angular router');

  http.verify();
  fixture.destroy();
}));
~~~

### 33.2. Destroy provider hủy GET pending

~~~ts
it('hủy component cũng unsubscribe GET pending', () => {
  TestBed.configureTestingModule({
    imports: [IssueExplorerComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(
    IssueExplorerComponent,
  );

  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const store = fixture.debugElement.injector.get(
    IssueExplorerStore,
  );

  store.search({
    kind: 'refresh',
    term: 'angular',
  });

  const pending = http.expectOne(req =>
    req.url === '/api/issues' &&
    req.params.get('q') === 'angular',
  );

  expect(pending.cancelled).toBe(false);

  fixture.destroy();

  expect(pending.cancelled).toBe(true);
  http.verify({ ignoreCancelled: true });
});
~~~

Test xác nhận **client-side unsubscribe** khi instance/provider bị destroy thực tế. Với một store provided ở root, cùng test destroy component sẽ không hủy store; không viết assertion này mà không xác minh scope DI.

### 33.3. PATCH đang gửi khi destroy

Nếu component destroy trong lúc PATCH đang chạy, HTTP client subscription cũng có thể bị hủy, nhưng server vẫn có thể commit. Với nghiệp vụ yêu cầu trạng thái lưu được theo dõi xuyên navigation, cân nhắc command owner dài hơn view, tracking ở backend và revalidation khi người dùng trở lại.

### 33.4. Test router navigation không chỉ là gọi `fixture.destroy`

`fixture.destroy()` kiểm tra teardown của owner khi thực sự destroy. Test điều hướng phải xét `RouteReuseStrategy`, lazy route providers và cache component; thay URL không chắc đồng nghĩa provider bị hủy ngay.


## 34. Những anti-pattern thường gặp khi tổ chức effect

| Anti-pattern | Vấn đề | Cách thay thế |
| --- | --- | --- |
| Mỗi input gọi `api.get().subscribe()` | Nhiều request đua nhau ghi state, teardown khó | ComponentStore effect với flattening operator |
| `mergeMap` cho ô tìm kiếm latest-only | GET A có thể về sau B | `switchMap` theo resource tìm kiếm |
| `switchMap` cho mọi POST/PATCH | Cancel client không rollback server | Policy command riêng: exhaust, queue, keyed merge |
| `exhaustMap` global cho PATCH i1/i2 | i2 bị bỏ khi i1 đang lưu | Single-flight theo ID, song song khác ID |
| `concatMap` mọi keystroke | Queue nhiều truy vấn lỗi thời | Debounce + latest-only |
| `debounceTime` trước `switchMap` khi muốn cancel ngay | GET cũ còn hoạt động lúc đang debounce input mới | Outer `switchMap` nhận raw input |
| `distinctUntilChanged` cho cả Refresh | Hai lần bấm Refresh bị dedupe | Discriminated command `typed/refresh` |
| Hai effects ghi cùng `issues` | Không có policy thắng-thua chung | Hợp nhất command stream cùng resource |
| Catch lỗi bên ngoài flattening rồi trả `EMPTY` | Outer effect có thể complete sau lỗi đầu | Catch/`tapResponse` trong inner |
| `finalize` GET A luôn set idle | Có thể đè loading của GET B | Guard request identity khi cleanup |
| Chỉ chặn `saving` trong updater | Effect vẫn tạo PATCH trùng | Gate/filter **trước HTTP** |
| Chỉ assert state cuối | Bỏ sót duplicate/cancel không đúng | `expectOne`, `expectNone`, `cancelled` |
| Kết nối `valueChanges` nhiều lần | Một lần gõ tạo nhiều triggers | Subscribe/connect một lần theo owner |
| ComponentStore local được provide ở root | Dữ liệu và HTTP sống lâu hơn view | Provider tại component/feature phù hợp |
| Tin rằng đổi route tự destroy store | Router có thể reuse | Kiểm tra lifecycle injector thật |
| Coi `effect(value)` là Promise kết quả | Nhầm hợp đồng API | Đọc `select`/`selectSignal` |
| `select({debounce:true})` để delay GET | Debounce selector khác debounce input | Timer/`debounceTime` ở effect |
| HTTP error biến thành `issues=[]` ready | UI nói không có kết quả sai | Phân biệt ready rỗng và error |
| Một boolean loading cho GET và nhiều PATCH | Spinner/nút sai operation | Status riêng và `saves[id]` |
| PATCH success thêm issue vào query hiện tại | Query result không nhất quán | Chỉ cập nhật item còn trong result |
| Rollback toàn list khi PATCH lỗi | Mất các cập nhật mới khác | Rollback đúng ID/revision |
| Coi hủy client là rollback server | Thông báo giao dịch sai | Server version/idempotency/tracking |
| Root cache giữ dữ liệu sau logout | Rò rỉ state phiên cũ | Clear/isolate theo phiên và server authorization |

### 34.1. Khi nào không cần effect?

Một toggle boolean đồng bộ thường chỉ cần updater:

~~~ts
readonly togglePanel = this.updater(
  (state): PanelState => ({
    ...state,
    open: !state.open,
  }),
);
~~~

`PanelState` là một state model minh họa riêng. Không cần gửi mọi click đồng bộ qua HTTP hoặc tạo một pipeline RxJS chỉ để đảo boolean.

### 34.2. Khi nào phải tách effect?

Tách khi hai nhóm input có **resource owner hoặc concurrency policy khác nhau**: search GET latest-only và save PATCH theo ID là hai ví dụ. Nếu hai effects cùng ghi một result panel, phải có request identity/coordination rõ, không chỉ dựa vào thứ tự response.

## 35. Checklist review ComponentStore effect

1. **Input là giá trị đơn, Observable sống lâu hay command union?**
2. **Đã nối `valueChanges`/Router source đúng một lần chưa?**
3. **Input là state mới nhất hay event phải xử lý mọi lần?**
4. **Payload đã snapshot lúc user thực hiện command chưa?**
5. **Có chuẩn hóa/validation đúng hợp đồng API không?**
6. **Debounce ở đâu?** Có hủy GET cũ ngay khi raw input tới không?
7. **Có dedup không?** Có vô tình bỏ Refresh/Retry không?
8. **Operator switch/exhaust/concat/merge có đúng concurrency policy không?**
9. **Ranh giới xử lý là một view, một query key hay một entity ID?**
10. **Các trigger cùng ghi một resource có phối hợp không?**
11. **Mỗi HTTP inner có `catchError`/`tapResponse` không?**
12. **Lỗi có giữ effect còn nhận command mới không?**
13. **Có phân biệt idle/debouncing/loading/ready/error không?**
14. **GET thành công rỗng có khác error không?**
15. **Request/operation identity có được kiểm tra trước khi commit không?**
16. **`finalize` có guard khi request cũ bị unsubscribe không?**
17. **Lệnh ghi trùng có bị lọc *trước* khi tạo HTTP không?**
18. **Hai entity IDs khác nhau có được xử lý song song nếu cần không?**
19. **Command ghi có version/idempotency server khi quan trọng không?**
20. **Có hiểu rằng cancel client không phải rollback backend không?**
21. **Updater có bất biến và chỉ sửa state slice cần thiết không?**
22. **Selector/Signal có bị sao chép thành WritableSignal thứ hai không?**
23. **Provider có đúng lifetime owner không?**
24. **Khi component destroy, HTTP nguồn nào được teardown?**
25. **Router reuse/SSR/session change có thay đổi lifecycle không?**
26. **Cache key, TTL, invalidation có cần policy riêng không?**
27. **Test có `expectNone` trước debounce không?**
28. **Test có chứng minh A.cancelled ngay khi B typed không?**
29. **Test có chứng minh Refresh cùng query vẫn GET không?**
30. **Test có thử error → retry và success `[]` không?**
31. **Test có kiểm tra duplicate PATCH, parallel IDs và response đảo thứ tự không?**
32. **Test có chứng minh PATCH sau đổi query không hồi sinh item không?**
33. **Test có unsubscribe source và destroy provider không?**
34. **Đã nêu các giả định API, dữ liệu cá nhân và version hỗ trợ chưa?**

### 35.1. Ma trận kiểm thử tối thiểu

| Hành vi | Điều phải thấy |
| --- | --- |
| Typed lần đầu | Chờ 300 ms, sau đó một GET |
| Typed B trong 300 ms của A | A chưa tạo GET, timer A bị hủy |
| Typed B khi GET A pending | A.cancelled trước khi B đủ 300 ms |
| Typed cùng normalized term | Không phát GET thừa |
| Refresh cùng query | GET mới được tạo |
| Term rỗng | Idle + xóa result/hủy GET |
| GET `[]` | Ready với mảng rỗng |
| GET lỗi 503 | Error, effect vẫn nhận retry |
| PATCH i1 pending | Một request; title confirmed chưa đổi |
| PATCH i1 lần hai | Không có request mới |
| PATCH i2 độc lập | Có thể chạy song song với i1 |
| PATCH lỗi | Title cũ vẫn giữ; status error |
| PATCH xong sau đổi query | Không thêm issue cũ vào result mới |
| Unsubscribe nguồn input | Ngắt nguồn, effect còn nhận trigger trực tiếp |
| Component/provider destroy | Subscription HTTP bị hủy đúng owner |
| Logout/chuyển phiên | Dữ liệu user cũ không còn dùng lại sai phạm vi |

## 36. Bài tập tự luyện

**Bài 1 — Chọn operator.** Một trang có ô search, nút Refresh, nút Submit và các nút Delete theo row. Phân loại input thành state hiện hành hoặc command; chọn flattening operator cho từng tác vụ.

**Bài 2 — Hai kiểu trigger.** Viết `ComponentStore.effect<string>` nhận `FormControl.valueChanges` và nêu khác biệt giữa `store.search('angular')` với `store.search(control.valueChanges)`.

**Bài 3 — Cancel trước debounce.** GET A đang pending, user gõ B. Vì sao `debounceTime(300)` đứng trước `switchMap` không hủy A ngay? Viết lại với outer `switchMap` rồi inner `timer(300)`.

**Bài 4 — Refresh.** `distinctUntilChanged()` đang chặn lần Refresh thứ hai cùng query. Thiết kế `SearchCommand` và comparator chỉ dedup `typed`.

**Bài 5 — Search state.** Định nghĩa `idle/debouncing/loading/ready/error`, nêu field của từng nhánh và giải thích vì sao không dùng một boolean.

**Bài 6 — Kết quả rỗng.** GET trả `[]` thành công phải hiện gì? HTTP 503 phải khác thế nào?

**Bài 7 — Error placement.** Effect dùng `switchMap(api.get)` rồi `catchError(() => EMPTY)` ở outer. Vì sao lệnh tiếp theo có thể không chạy? Sửa với inner `tapResponse`.

**Bài 8 — Finalize race.** GET A bị B thay nhưng finalize A đặt idle. Mô tả lỗi và sửa bằng operation identity.

**Bài 9 — Hai source một result panel.** Tách một effect cho typed và một effect cho Refresh đều ghi `issues`. Dựng timeline chứng minh response A ghi đè B rồi đề xuất pipeline hợp nhất.

**Bài 10 — Hai resource độc lập.** Profile header và Issue search cùng đi qua một switchMap khiến Refresh profile hủy search. Nên tổ chức owner/effect thế nào?

**Bài 11 — PATCH cùng ID.** Updater không đổi state khi đang saving nhưng effect vẫn gửi HTTP. Chặn trùng trước `mergeMap` bằng `filter/claim` và viết test.

**Bài 12 — PATCH khác ID.** i1 đang lưu, i2 cũng bấm Save. Vì sao `exhaustMap` global có thể bỏ i2? Nêu keyed policy.

**Bài 13 — Đổi query khi PATCH pending.** Sau khi chuyển từ query angular sang rxjs, PATCH i1 về. Không thêm i1 vào result mới; nếu có shared entity cache, cần cập nhật gì?

**Bài 14 — Nối source trùng.** Component gọi `store.search(control.valueChanges)` hai lần. Một emission có thể thành bao nhiêu triggers? Sửa ở ngOnInit/lifecycle.

**Bài 15 — Destroy view.** Dựng fixture với component-scoped provider, tạo GET pending, destroy fixture và assert `TestRequest.cancelled`. Hủy này có rollback server không?

**Bài 16 — Đổi provider.** Store từ component scope chuyển lên root. Vì sao rời trang không tự dọn request? Đề xuất tách owner hoặc explicit cancellation.

**Bài 17 — Retry/backoff.** GET lỗi 503 cần retry tối đa hai lần. Đặt `retry({count,delay})` ở đâu để query mới hủy được retry cũ?

**Bài 18 — Snapshot lúc Submit.** User nhấn Save khi title=A rồi sửa tiếp thành B. Làm sao giữ server payload A và không nhầm B đã được lưu?

**Bài 19 — Cache.** Effect đã dùng `switchMap` và `selectSignal` nhưng quay lại cùng query vẫn GET. Đó có phải lỗi memoization không? Cần key/status/TTL/invalidation nào?

**Bài 20 — Đối chiếu công cụ.** So ComponentStore `effect`, SignalStore `rxMethod` và global NgRx `createEffect` theo input, lifetime, state owner và cách phát kết quả.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Search thường latest-only, Refresh là command, Submit có thể single-flight/queue, Delete theo ID cần policy và server idempotency.
2. Giá trị đơn phát một trigger; Observable nối nguồn phát nhiều trigger và cần owner/teardown.
3. Debounce trước switchMap trì hoãn B đi vào cancel; outer switchMap với inner timer hủy A ngay lúc raw B tới.
4. Dùng union `typed/refresh` và comparator chỉ bỏ hai typed liên tiếp cùng normalized term.
5. Idle chưa tải; debouncing có term; loading có term/requestId; ready có term/fetchedAt; error có term/message.
6. `[]` thành công là ready/empty; 503 là error với Retry, không nói “không có kết quả”.
7. Outer catch trả EMPTY có thể complete effect stream. Bắt lỗi trong từng HTTP inner với tapResponse/catchError.
8. Cleanup A có thể đè loading B; guard requestId/operationId trước khi patch.
9. Hai effects có subscriptions độc lập; gom commands và dùng một switchMap cho resource result panel.
10. Tách independent resources, không dùng một global latest-only stream cho profile và search.
11. Filter/claim trước HTTP, test PATCH request count bằng `expectNone`.
12. ExhaustMap global bỏ i2 nếu i1 pending; guard same ID và mergeMap khác ID.
13. Không thêm i1 vào result không liên quan; shared cache cần entity revision và invalidate/reconcile query indices.
14. Có thể hai triggers; nối một lần và quản lý connection đúng lifetime.
15. Assert `cancelled===true` nếu provider bị destroy; không chứng minh backend rollback.
16. Root owner sống lâu hơn view; scope lại provider hoặc explicit cancel/session owner.
17. Đặt retry trong HTTP inner của switchMap để query mới unsubscribe cả retry timer.
18. Snapshot A trong command lúc Save, dùng server confirmed response/operation ID để commit.
19. Selector/Signal không tự cache HTTP; cần business query key, TTL, in-flight và invalidation.
20. ComponentStore effect nhận local input value/Observable; rxMethod gắn SignalStore/DI; global createEffect thường nghe Actions và dispatch outcome actions. Chọn theo owner và nhu cầu chia sẻ.

</details>

## 37. Tài liệu tham khảo và phạm vi áp dụng

- [NgRx ComponentStore API](https://ngrx.io/api/component-store/ComponentStore): `effect`, `select`, `selectSignal`, `updater`, `patchState`, `destroy$`.
- [NgRx ComponentStore effects guide](https://ngrx.io/guide/component-store/effect): luồng input và async side effects.
- [NgRx Operators — tapResponse](https://github.com/ngrx/platform/blob/main/modules/operators/src/tap-response.ts): bắt lỗi và cleanup inner Observable.
- [NgRx ComponentStore lifecycle](https://ngrx.io/guide/component-store/lifecycle): hooks và `provideComponentStore`.
- [Angular HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và standalone providers.
- [RxJS reference](https://rxjs.dev/api): các flattening operators, timer, retry và teardown.

Ví dụ API `/api/issues`, payload và UI là tình huống học tập. Các code snippets rời cần imports/type từ phần liên quan khi đưa thành file chạy. Hãy đối chiếu major version Angular/NgRx thật của dự án; bài này **chưa thực hiện vòng Content QA/refactor chuyên môn** của bước tiếp theo.

## 38. Tổng kết

- **`ComponentStore.effect` nhận input value hoặc Observable, tạo pipeline RxJS sống theo ComponentStore instance.** Trigger không trả payload HTTP; kết quả được đưa về state và đọc qua selectors/Signals.
- **Chọn concurrency theo ý nghĩa:** latest-only search, ignore-while-busy submit, queue command cần thứ tự, parallel task độc lập.
- **Đặt debounce có chủ đích.** Muốn hủy GET A ngay khi typed B tới, outer switchMap phải nhận raw input trước timer.
- **Refresh là command, không chỉ state change.** Không dedup mọi lần gửi cùng query.
- **Đặt error handler trong inner HTTP** để effect tiếp tục nhận input sau lỗi; đừng để finalize A dọn state của B.
- **Search status và saves theo ID tách biệt.** Không dùng một loading boolean cho mọi operation.
- **Bảo vệ trước HTTP, không chỉ sau HTTP.** Lệnh PATCH trùng phải được filter/gate trước mergeMap nếu cần tiết kiệm network.
- **Cancel client không rollback server.** Với write quan trọng, cần idempotency/version/confirmation phía backend.
- **Tôn trọng provider lifetime.** Component scope khác root scope; kết nối input Observable đúng một lần.
- **Giữ draft, confirmed data và query-result list có nghĩa khác nhau.** Không ghi title chưa được xác nhận hay hồi sinh issue ngoài query.
- **Effect không tự cache dữ liệu nghiệp vụ.** Key, TTL, invalidation, eviction và session isolation là chính sách riêng.
- **Test thời gian, request count và teardown**, không chỉ state cuối: `fakeAsync/tick`, `expectOne/expectNone`, `TestRequest.cancelled`, error→retry, keyed PATCH và component destroy.

Một ComponentStore effect tốt phải trả lời tường minh: **input nào tạo công việc, công việc mới có thay/hủy/đợi công việc cũ hay không, kết quả nào được phép ghi state, lỗi được biểu diễn ra sao và subscription thuộc vòng đời nào**. Khi mỗi quyết định có mã và test tương ứng, các luồng sự kiện trong Angular có thể phản ứng nhanh mà không đánh đổi tính nhất quán của dữ liệu.
