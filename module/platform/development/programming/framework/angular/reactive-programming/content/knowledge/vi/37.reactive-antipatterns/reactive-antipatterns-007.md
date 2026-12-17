# Đọc giá trị state bằng snapshot không phù hợp thời điểm

## 1. Một giá trị đúng ở thời điểm cũ có thể là dữ liệu sai ở thời điểm mới

Người dùng mở màn hình danh sách tài liệu trong workspace **W-A**. Lúc component được tạo, bộ lọc là `angular`; sau đó người dùng đổi sang `rxjs`, rồi chuyển sang workspace **W-B**. Một callback HTTP được đăng ký lúc còn ở W-A tiếp tục sử dụng biến `workspaceId` đã chụp trước đó, hoặc một Effect đọc workspace hiện hành quá muộn rồi gán dữ liệu trả về của W-A cho W-B. Giao diện có thể hiển thị dữ liệu chéo workspace hoặc kết quả đã lỗi thời, dù từng giá trị được đọc hoàn toàn đúng **tại lúc nó được đọc**.

Đây là anti-pattern **đọc giá trị state bằng snapshot không phù hợp thời điểm**: lấy một ảnh chụp trạng thái, cất vào biến hoặc closure, rồi tiếp tục dùng nó trong luồng tương tác mà state đã thay đổi. Lỗi không nằm ở bản thân việc chụp snapshot — có những lúc snapshot là cần thiết — mà ở **hợp đồng thời điểm và tuổi thọ giá trị không được định nghĩa rõ**.

Bài thuộc chương **Mẫu và lỗi thường gặp** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

### Sau bài học, bạn có thể

1. Phân biệt **snapshot**, **reactive read**, **event-time sampling** và **result-time validation**.
2. Nhận diện giá trị chụp một lần trong constructor/`ngOnInit`/closure nhưng bị dùng cho state có thể thay đổi.
3. Chọn `computed`, `Store.select`, `selectSignal` hoặc RxJS operators để tạo giá trị dẫn xuất luôn theo dữ liệu hiện hành.
4. Biết lúc nào dùng `take(1)`, `firstValueFrom`, `withLatestFrom` hoặc `concatLatestFrom` để lấy state **tại sự kiện**.
5. Giải thích vì sao snapshot đúng ở thời điểm **request bắt đầu** phải gắn metadata với request, còn kết quả phải được **kiểm tra lại khi commit**.
6. Tránh đọc lại context mới rồi gắn nhầm nó vào response của request cũ.
7. Phân biệt Angular Router `snapshot` với `paramMap`/`queryParamMap` stream.
8. Test được race với workspace/generation, query và request ID bằng unit, marble, HTTP và component tests xác định.
9. Tránh các sửa chữa giả như `setTimeout`, subscription thủ công không teardown hoặc đồng bộ hai bản sao writable state.
10. Lập một checklist chọn thời điểm đọc trước khi thiết kế Reactive UI.

## 2. Bốn thời điểm cần đặt tên rõ

| Mốc | Tên gọi | Ý nghĩa | Giá trị nào phù hợp? |
| --- | --- | --- | --- |
| `T0` | **Khởi tạo owner** | Component/service/Effect instance được tạo. | Cấu hình bất biến trong suốt lifecycle; dependency được inject. |
| `T1` | **User intent/event** | Click, submit, route event hoặc action được phát. | Giá trị cần xác định **ý định lần này**, ví dụ query và workspace của lệnh. |
| `T2` | **Async start/subscribe** | HTTP hoặc công việc bất đồng bộ thực sự bắt đầu. | Snapshot đã qua kiểm tra và correlation metadata của **request này**. |
| `T3` | **Async result/commit** | Response/notification hoàn tất và Store được cập nhật. | Kết quả gắn với `T1/T2`, nhưng chỉ commit nếu **ngữ cảnh hiện tại vẫn cho phép**. |

```mermaid
flowchart LR
    A["T0: Tạo component W-A"] --> B["T1: Submit query r1 ở W-A"]
    B --> C["T2: GET r1 bắt đầu"]
    C --> D["User chuyển sang W-B"]
    D --> E["T3: Response r1 đến"]
    E --> F{"W-A/r1 còn active?"}
    F -->|"Có"| G["Commit theo hợp đồng"]
    F -->|"Không"| H["Bỏ result, không ghi data W-A vào W-B"]
```

**Quy tắc:** chụp các dữ liệu **quy định ý nghĩa của lệnh** tại `T1`, mang theo chúng trong `T2` và **đối chiếu với state hiện hành tại `T3`**. Không tự thay nhãn workspace của response cũ bằng workspace mới vừa đọc ở `T3`.

### Một câu hỏi giúp phân biệt

Hỏi: **“Giá trị này phải phản ánh hiện tại ngay mỗi khi UI đọc, hay phải là giá trị đúng lúc sự kiện xảy ra?”**

- “Tên workspace đang hiển thị trên header” → **reactive read** hiện tại.
- “Workspace mà người dùng vừa ra lệnh tải dữ liệu” → **snapshot tại event**.
- “Request nào còn được phép thay Store sau response” → **result-time guard**.
- “Đường dẫn API cố định theo cấu hình build” → có thể lấy một lần ở **khởi tạo** nếu thật sự bất biến.

## 3. Nhận diện snapshot trong Angular, RxJS và NgRx

| Biểu thức | Có phải snapshot? | Có tự cập nhật khi source đổi? | Bẫy chính |
| --- | --- | --- | --- |
| `const current = countSignal()` | Có, tại lúc gọi. | Không; biến `current` không đổi. | Dùng biến trong callback về sau. |
| `const current = store.selectSignal(selector)()` | Có, tại lúc gọi. | Không với `current`; Signal nguồn vẫn reactive. | Nhầm giá trị với Signal. |
| `const state = behaviorSubject.value` | Có. | Không với `state`. | Tạo quyết định dài hạn từ lần đọc cũ. |
| `route.snapshot.paramMap.get('id')` | Có, tại thời điểm đọc. | Không tự cập nhật trong biến đã gán. | Component được reuse khi route params đổi. |
| `source$.pipe(take(1))` | Snapshot của emission đầu khi subscribe. | Tự complete sau một giá trị. | Subscribe quá sớm/quá muộn; chưa có dữ liệu thật. |
| `firstValueFrom(source$)` | Promise của emission đầu tại subscription. | Không; không lắng nghe về sau. | Source chưa emit/never-completing, race sau `await`. |
| `computed(() => countSignal() * 2)` | Không phải biến snapshot; là derivation reactive. | Có khi dependency thay đổi và consumer đọc. | Dùng side effect trong computed hoặc dependency không reactive. |
| `store.select(selector)` | Observable state theo thời gian. | Có nếu selector emission mới vượt equality/filtering. | Subscribe thủ công không cleanup, copy sang biến local. |
| `combineLatest([a$, b$])` | Kết hợp các giá trị gần nhất **theo thời gian**. | Có khi một trong các source emit sau khi đủ seed. | Gửi request mới khi auxiliary state đổi ngoài ý muốn. |
| `withLatestFrom(state$)` | Lấy latest state khi **primary phát**. | Output phát theo primary, không theo state một mình. | Auxiliary chưa emit; event bị bỏ. |
| `concatLatestFrom(() => state$)` | Lấy latest state theo action, factory lazy. | Output phát theo primary action khi có giá trị phụ. | Dùng sai với HTTP cold source không emit đồng bộ. |

**Snapshot không phải phản diện.** Anti-pattern là **dùng snapshot có tuổi thọ lâu hơn phạm vi mà nó còn đúng**, hoặc đọc snapshot ở mốc không phản ánh ý định nghiệp vụ.

## 4. Phân biệt biến snapshot và reference tới Signal

```ts
// state-vs-signal.ts — ví dụ TypeScript/Angular.
import { computed, signal } from '@angular/core';

const quantity = signal(1);

const fixedQuantity = quantity();          // number = 1
const quantitySignal = quantity;            // reference đến Signal
const doubleQuantity = computed(() => quantity() * 2);

quantity.set(3);

console.log(fixedQuantity);    // 1 — snapshot cũ.
console.log(quantitySignal()); // 3 — đọc Signal hiện hành.
console.log(doubleQuantity()); // 6 — derivation theo dependency.
```

`fixedQuantity` không tự thay chỉ vì `quantity` đã đổi. Việc truyền một getter/Signal vào component con khác hoàn toàn với truyền giá trị đã gọi `quantity()` một lần rồi lưu vào class field.

### Khi nào gọi `signal()` một lần vẫn đúng?

Khi một handler cần một **định danh bền vững cho lần thao tác hiện tại**:

```ts
sendInvitation(): void {
  const recipientId = this.selectedRecipientId();
  if (!recipientId) return;
  this.store.dispatch(
    InvitationActions.sendRequested({ recipientId }),
  );
}
```

`recipientId` phải là **người nhận được chọn khi user nhấn Gửi**, không phải người đang được chọn vài giây sau khi HTTP kết thúc. Thứ cần tránh không phải snapshot ở đây, mà là **đọc lại `selectedRecipientId()` lúc response về rồi coi đó là người nhận ban đầu**.

## 5. Anti-pattern: snapshot trong constructor rồi dùng suốt đời component

```ts
// KHÔNG NÊN: constructor chụp một lần nhưng form có thể đổi.
@Component({
  selector: 'app-search-bad',
  standalone: true,
  template: `<button (click)="run()">Tìm</button>`,
})
export class SearchBadComponent {
  private readonly store = inject(Store);
  private readonly query = signal('angular');
  private readonly initialQuery = this.query();

  run(): void {
    this.store.dispatch(
      SearchActions.submitted({ query: this.initialQuery }),
    );
  }
}
```

Giả sử user đã đổi `query.set('rxjs')` qua UI khác, nhưng `run()` vẫn dispatch `angular`. Cách sửa tùy contract:

```ts
// ĐÚNG: lấy snapshot tại thời điểm event.
run(): void {
  const query = this.query().trim();
  if (!query) return;
  this.store.dispatch(SearchActions.submitted({ query }));
}
```

Trong ví dụ trên, `SearchActions`/`Store` là dependency minh họa. Phần 13–19 sẽ xây đầy đủ model/action/reducer/Effect cho bài tập cụ thể. **Không cần subscription** chỉ để đọc một Signal ở event handler; gọi Signal đúng lúc thường đã đủ.

## 6. Anti-pattern: giá trị dẫn xuất được tính một lần

```ts
// KHÔNG NÊN
readonly selected = signal(['A01', 'A02']);
readonly selectedCount = this.selected().length;
// selectedCount là number, không phải reactive value.
```

Khi `selected` đổi, `selectedCount` vẫn mang giá trị cũ.

```ts
// NÊN: derivation khai báo phụ thuộc.
readonly selected = signal<readonly string[]>(['A01', 'A02']);
readonly selectedCount = computed(() => this.selected().length);
```

Trong template:

```html
<p>Đã chọn {{ selectedCount() }} mục</p>
```

Nếu derived value phụ thuộc nhiều nguồn, đưa chúng vào cùng `computed` hoặc selector phù hợp. **Đừng dùng `effect` chỉ để đẩy kết quả computed sang một writable signal khác**; hành động đó tạo state nhân bản, dễ xuất hiện vòng cập nhật hoặc lệch thời điểm.

## 7. Anti-pattern: cache thủ công một lần đọc `Store.selectSignal`

```ts
// KHÔNG NÊN: property này chỉ chứa number lúc class được tạo.
readonly countSignal = this.store.selectSignal(selectVisibleCount);
readonly countAtCreation = this.countSignal();

// Template nếu đọc countAtCreation sẽ không theo state mới.
```

`selectSignal(selector)` trả Signal; **Signal reference mới là reactive**. Cách đúng:

```ts
readonly count = this.store.selectSignal(selectVisibleCount);
// Template: {{ count() }}
```

Với code imperative:

```ts
exportCsv(): void {
  // Cần chụp đúng danh sách khi user nhấn Export.
  const rows = this.rowsSignal();
  this.exportService.download(rows);
}
```

**Điểm phân biệt:** việc render count cần reactive read; việc xuất file cần snapshot **tại lần click**. Nếu export mất thời gian và dữ liệu có thể đổi trong khi export chạy, quyết định rõ output là snapshot khi click hay snapshot mới nhất lúc hoàn tất — hai hợp đồng khác nhau.

## 8. NgRx selector Observable: không subscribe rồi ghi sang mutable field

```ts
// KHÔNG NÊN: copy state vào field và không quản lý lifecycle.
private selectedWorkspaceId = '';

ngOnInit(): void {
  this.store.select(selectWorkspaceId).subscribe(id => {
    this.selectedWorkspaceId = id ?? '';
  });
}
```

Nếu không unsubscribe, component bị destroy nhưng subscription có thể còn sống; nếu state update bất đồng bộ, code callback ngoài owner vẫn có thể chạy. Ngay cả khi thêm teardown, việc có **hai nơi nắm một state đọc** (`Store` và mutable field) làm tăng nguy cơ lệch thời điểm.

**Ưu tiên:**

```ts
readonly workspaceId = this.store.selectSignal(selectWorkspaceId);
// Template đọc workspaceId(); event handler cũng đọc workspaceId()
// tại đúng thời điểm cần snapshot.
```

Hoặc trong template:

```html
@if (workspaceId$ | async; as workspaceId) {
  <p>{{ workspaceId }}</p>
}
```

`AsyncPipe` quản lý subscription cùng vòng đời embedded view. Nếu bắt buộc subscribe thủ công vì side effect, sử dụng `takeUntilDestroyed` với `DestroyRef` thuộc **đúng owner** và không dùng nó để biến Store thành một writable cache thứ hai.

## 9. `take(1)` và `firstValueFrom`: snapshot ở **lúc subscribe**

`take(1)` hữu ích khi công việc **cố ý cần một giá trị tại một mốc duy nhất**. Nhưng mốc đó là thời điểm source được subscribe/phát giá trị đầu, không tự động là thời điểm user click hoặc lúc HTTP response tới.

```ts
import { BehaviorSubject, firstValueFrom, take } from 'rxjs';

const activeWorkspace$ = new BehaviorSubject('W-A');

const firstSubscription = activeWorkspace$
  .pipe(take(1))
  .subscribe(id => console.log(id)); // W-A

activeWorkspace$.next('W-B');

// Một lần subscribe mới sẽ nhận snapshot W-B ngay lập tức.
const currentAtNewSubscription = await firstValueFrom(
  activeWorkspace$,
);
console.log(currentAtNewSubscription); // W-B

firstSubscription.unsubscribe(); // Đã complete sẵn; minh họa idempotency.
```

**Bẫy 1 — Chụp quá sớm:** code lấy `firstValueFrom(store.select(...))` ngay khi service được tạo, cache giá trị đó trong Promise rồi dùng nhiều lần. Promise đã resolve W-A; những lần dùng sau vẫn W-A.

**Bẫy 2 — Chụp quá muộn:** click xảy ra tại W-A, nhưng một callback `await prepareDraft()` xong mới gọi `firstValueFrom(workspace$)`. Nếu user đã chuyển W-B trong lúc await, request của click W-A lại bị gắn W-B.

### Cách sửa khi ý định phải gắn với context lúc click

```ts
async function saveAtClick(
  draft: string,
  currentWorkspace: () => string,
  prepare: () => Promise<string>,
): Promise<void> {
  const workspaceId = currentWorkspace(); // Snapshot T1.
  const payload = await prepare();

  // Request bên ngoài ví dụ phải dùng workspaceId đã capture tại T1,
  // không đọc lại currentWorkspace() rồi gắn nhãn sai ý định.
  console.log({ workspaceId, draft, payload });
}
```

Nếu operation cần **ngừng** khi workspace đổi thì capture là chưa đủ; phải kiểm tra context/session generation trước commit hoặc cấp tín hiệu hủy. Ngược lại, nếu nghiệp vụ cho phép hoàn tất công việc W-A sau khi UI đổi W-B, result phải được lưu trong scope W-A, không giả làm kết quả của W-B.

### Nguồn chưa có giá trị

`firstValueFrom(EMPTY)` reject với `EmptyError` nếu không có default; `firstValueFrom(NEVER)` có thể **không bao giờ resolve**. Với source async, nên định nghĩa trạng thái “chưa có”, timeout/cancel và không gọi `take(1)` trên nguồn phát giá trị sentinel chưa sẵn sàng rồi coi nó là dữ liệu thật.

## 10. `BehaviorSubject.value`: đọc đồng bộ được, nhưng có đúng **thời điểm**?

`BehaviorSubject` có giá trị hiện hành và `getValue()`/`value` đọc nó đồng bộ. Điều đó không làm một snapshot đã lưu trở nên reactive.

```ts
import { BehaviorSubject } from 'rxjs';

interface Profile {
  readonly userId: string;
  readonly displayName: string;
}

const profile$ = new BehaviorSubject<Profile>({
  userId: 'u1',
  displayName: 'Người dùng A',
});

const saved = profile$.value;
profile$.next({ userId: 'u2', displayName: 'Người dùng B' });

console.log(saved.userId);         // u1
console.log(profile$.value.userId); // u2
```

Lỗi còn khó hơn nếu state object bị **mutate in-place**: một snapshot reference có thể bất ngờ thay nội dung dù code không subscribe. Vì vậy **immutable state** và **đọc đúng thời điểm** là hai yêu cầu bổ sung cho nhau. Không “sửa” snapshot lỗi bằng cách mutate object đang được nhiều nơi dùng chung.

### Quy tắc API

- Service truyền read-only Observable/Signal cho consumer khi consumer cần theo dõi thay đổi.
- Một method `submit` có thể đọc `getValue()` tại **thời điểm nhận command** nếu đó là hợp đồng.
- Một callback async không nên đọc `getValue()` sau await rồi sử dụng làm metadata của operation đã bắt đầu trước đó.
- Không dùng `BehaviorSubject` chỉ vì muốn có `.value` ở mọi nơi; với Angular Signals/NgRx selectors, lựa chọn read model nên nhất quán với owner.

## 11. `withLatestFrom`: latest **khi trigger phát**, không phải reactive join hai chiều

`withLatestFrom` thường dùng để ghép một event stream với state hiện tại:

```ts
import { Subject, BehaviorSubject, withLatestFrom } from 'rxjs';

const submit$ = new Subject<string>();
const workspace$ = new BehaviorSubject('W-A');

const emitted: Array<[string, string]> = [];
const sub = submit$.pipe(
  withLatestFrom(workspace$),
).subscribe(pair => emitted.push(pair));

submit$.next('angular'); // ['angular', 'W-A']
workspace$.next('W-B');  // Chỉ đổi auxiliary; chưa có output mới.
submit$.next('rxjs');    // ['rxjs', 'W-B']

console.log(emitted);
// [['angular', 'W-A'], ['rxjs', 'W-B']]
sub.unsubscribe();
```

Đây là event-time sampling hợp lệ: **query thuộc event**, workspace lấy từ auxiliary state tại lúc event phát. Nhưng cần nhớ:

1. Nếu auxiliary chưa **phát ít nhất một giá trị**, `withLatestFrom` không thể tạo tuple; primary emissions trước đó sẽ không tự được phát bù.
2. Output chỉ phát khi **primary** phát. Auxiliary thay đổi một mình không kích hoạt request mới.
3. Với cold auxiliary có side effect, `withLatestFrom` subscribe auxiliary khi pipeline được subscribe, có thể bắt đầu công việc quá sớm.
4. Đọc được W-A ở event không chứng minh kết quả W-A vẫn được phép commit sau khi context chuyển W-B.

### Cần chọn primary đúng

`submit$.pipe(withLatestFrom(workspace$))` nghĩa là **gửi lệnh theo submit**, không phải theo mọi lần workspace đổi. Nếu muốn **tải lại khi workspace đổi**, cần thiết kế một intent rõ (ví dụ `Context Changed` khởi động load) hoặc stream kết hợp có semantics chủ đích; không đảo vị trí operators tùy tiện để sửa symptom.

## 12. `combineLatest`: cập nhật theo **bất kỳ dependency**, không phải “một lần cho mỗi click”

`combineLatest([query$, workspace$])` phát kết quả sau khi cả hai source đã phát ít nhất một lần, rồi phát lại khi **bất kỳ source** thay đổi:

```ts
import { BehaviorSubject, combineLatest } from 'rxjs';

const query$ = new BehaviorSubject('angular');
const workspace$ = new BehaviorSubject('W-A');
const pairs: string[] = [];

const sub = combineLatest([query$, workspace$])
  .subscribe(([query, workspace]) =>
    pairs.push(workspace + ':' + query),
  );

workspace$.next('W-B');
query$.next('rxjs');

console.log(pairs);
// ['W-A:angular', 'W-B:angular', 'W-B:rxjs']
sub.unsubscribe();
```

**Đúng** nếu một view model/derived state phải luôn phản ánh kết hợp query–workspace. Nhưng nếu đây là pipeline **gửi request khi user bấm Tìm**, việc workspace đổi có thể vô tình gửi thêm GET cho query cũ. Khác với `withLatestFrom`, `combineLatest` **không giới hạn emission ở user intent**.

### Thiết kế theo yêu cầu, không theo operator yêu thích

| Yêu cầu | Cách diễn đạt phù hợp | Vì sao |
| --- | --- | --- |
| Render số lượng item phù hợp bộ lọc mới nhất | `combineLatest`/`computed`/selector | Reactive derivation theo mọi dependency. |
| Click submit lấy workspace hiện hành | `withLatestFrom` hoặc đọc Signal trong handler | Một request theo một intent. |
| Action NgRx cần snapshot state khi được xử lý | `concatLatestFrom` với selector đồng bộ | Lazy action-time sampling. |
| Query mới hủy GET cũ | `switchMap` ở stream commands được chấp nhận | Latest-wins theo intent. |
| Lưu response vào Store | Reducer guard `requestId`/context | Chỉ commit kết quả còn hợp lệ. |

**Một anti-pattern phổ biến:** dùng `combineLatest` để tạo Effect load nhưng lại mong “mỗi lần submit chỉ đúng một request”, rồi thêm nhiều `skip(1)`, `debounceTime`, `distinctUntilChanged` để che việc trigger sai. Hãy đặt lại **semantics của primary event** trước khi xếp thêm toán tử.

## 13. Case study: tìm tài liệu ở nhiều workspace

Giả sử danh sách tài liệu như sau:

| Workspace | Generation | ID | Title |
| --- | --- | --- | --- |
| W-A | 7 | A01 | Angular Signals |
| W-A | 7 | A02 | RxJS trong Angular |
| W-B | 8 | B01 | NgRx SignalStore |

**Một tình huống**:

1. `T0`: Component khởi tạo trong W-A/generation 7.
2. `T1`: User submit `angular` với request `r1`.
3. `T2`: HTTP GET của W-A/r1 đang pending.
4. User submit `rxjs` với request `r2`, khiến GET r1 bị unsubscribe.
5. Response r2 có item A02 và được commit.
6. Nguồn cache khác phát lại `Succeeded(r1)`; result này phải bị bỏ.
7. User chuyển W-B/generation 8; state cũ được xóa.
8. Một response từ W-A/generation 7 vẫn đến; không được ghi dữ liệu W-A vào W-B.

Mô hình dữ liệu:

```ts
// search.model.ts
export interface SearchContext {
  readonly workspaceId: string;
  readonly generation: number;
}

export interface SearchItem {
  readonly id: string;
  readonly workspaceId: string;
  readonly title: string;
}

export type SearchStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface SearchState {
  readonly context: SearchContext | null;
  readonly query: string;
  readonly items: readonly SearchItem[];
  readonly status: SearchStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const INITIAL_SEARCH_STATE: SearchState = {
  context: null,
  query: '',
  items: [],
  status: 'idle',
  activeRequestId: null,
  error: null,
};

export const CONTEXT_A: SearchContext = {
  workspaceId: 'W-A',
  generation: 7,
};

export const CONTEXT_B: SearchContext = {
  workspaceId: 'W-B',
  generation: 8,
};

export const ITEM_A1: SearchItem = {
  id: 'A01', workspaceId: 'W-A', title: 'Angular Signals',
};
export const ITEM_A2: SearchItem = {
  id: 'A02', workspaceId: 'W-A', title: 'RxJS trong Angular',
};
export const ITEM_B1: SearchItem = {
  id: 'B01', workspaceId: 'W-B', title: 'NgRx SignalStore',
};

export function normalizeQuery(input: string): string {
  return input.trim().slice(0, 80);
}

export function sameContext(
  a: SearchContext | null,
  b: SearchContext | null,
): boolean {
  if (a === null || b === null) return a === b;
  return a.workspaceId === b.workspaceId &&
    a.generation === b.generation;
}
```

`generation` là phiên ngữ cảnh do owner tin cậy cấp, không phải giờ hiện tại. Logout rồi login lại **cùng workspace W-A** có thể cần generation mới. Request ID chỉ để correlation trong client, **không thay thế backend authorization hoặc server version**.

## 14. Action: đóng gói snapshot tại **thời điểm ý định**

```ts
// search.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type {
  SearchContext,
  SearchItem,
} from './search.model';

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Context Changed': props<{ context: SearchContext | null }>(),
  },
});

export const SearchPageActions = createActionGroup({
  source: 'Search Page',
  events: {
    'Submitted': props<{
      workspaceId: string;
      generation: number;
      query: string;
      requestId: string;
    }>(),
    'Cleared': emptyProps(),
  },
});

export const SearchApiActions = createActionGroup({
  source: 'Search API',
  events: {
    'Succeeded': props<{
      workspaceId: string;
      generation: number;
      query: string;
      requestId: string;
      items: readonly SearchItem[];
    }>(),
    'Failed': props<{
      workspaceId: string;
      generation: number;
      query: string;
      requestId: string;
      message: string;
    }>(),
  },
});
```

Action `Submitted` mang **workspace/generation/query/requestId của ý định đó**, không được tự thay context theo Store mới khi response về. Action result mang metadata của **chính request đã sinh ra nó**.

### Có nên đưa cả object state vào action?

Không. Đóng gói **định danh và input cần thiết** chứ không đưa toàn `SearchState`. Payload gọn giúp phân biệt “giá trị của lần thao tác” với “Store state còn sống”; dữ liệu nhạy cảm và credential không nên đưa vào action chỉ để debug.

## 15. Reducer: chỉ chấp nhận kết quả của lượt vẫn active

```ts
// search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  INITIAL_SEARCH_STATE,
  normalizeQuery,
  sameContext,
} from './search.model';
import type { SearchState } from './search.model';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';

function contextMatches(
  state: SearchState,
  action: { workspaceId: string; generation: number },
): boolean {
  return state.context !== null &&
    state.context.workspaceId === action.workspaceId &&
    state.context.generation === action.generation;
}

function resultIsCurrent(
  state: SearchState,
  action: {
    workspaceId: string;
    generation: number;
    query: string;
    requestId: string;
  },
): boolean {
  return state.status === 'loading' &&
    contextMatches(state, action) &&
    state.query === action.query &&
    state.activeRequestId === action.requestId;
}

export const searchReducer = createReducer(
  INITIAL_SEARCH_STATE,

  on(SessionActions.contextChanged, (
    state, { context },
  ): SearchState => {
    if (sameContext(state.context, context)) return state;
    return {
      ...INITIAL_SEARCH_STATE,
      context,
    };
  }),

  on(SearchPageActions.submitted, (
    state, action,
  ): SearchState => {
    if (!contextMatches(state, action) || !action.requestId) {
      return state;
    }
    const query = normalizeQuery(action.query);
    if (!query) return state;

    // Duplicate submit cùng query đang loading:
    // KHÔNG đánh mất request đang active.
    if (state.status === 'loading' && state.query === query) {
      return state;
    }

    return {
      ...state,
      query,
      items: [],
      status: 'loading',
      activeRequestId: action.requestId,
      error: null,
    };
  }),

  on(SearchPageActions.cleared, (state): SearchState => {
    if (state.context === null ||
        (state.query === '' &&
         state.status === 'idle' &&
         state.items.length === 0 &&
         state.activeRequestId === null &&
         state.error === null)) {
      return state;
    }
    return {
      ...state,
      query: '',
      items: [],
      status: 'idle',
      activeRequestId: null,
      error: null,
    };
  }),

  on(SearchApiActions.succeeded, (
    state, action,
  ): SearchState => {
    if (!resultIsCurrent(state, action)) return state;

    // Contract phía client: kiểm tra scope dữ liệu hiển thị.
    if (action.items.some(item =>
      item.workspaceId !== state.context!.workspaceId,
    )) {
      return {
        ...state,
        status: 'failed',
        activeRequestId: null,
        error: 'Phản hồi sai workspace.',
      };
    }

    return {
      ...state,
      items: action.items.map(item => ({ ...item })),
      status: 'ready',
      activeRequestId: null,
      error: null,
    };
  }),

  on(SearchApiActions.failed, (
    state, action,
  ): SearchState => {
    if (!resultIsCurrent(state, action)) return state;
    return {
      ...state,
      status: 'failed',
      activeRequestId: null,
      error: action.message,
    };
  }),
);
```

**Điểm quan trọng:** reducer không dùng giá trị “workspace mới nhất” để **gán lại nguồn gốc** của response; reducer so **metadata gốc** với context hiện hành rồi quyết định chấp nhận hay bỏ. Đây là **result-time validation**, không phải snapshot sai thời điểm.

### Ngay cả `switchMap` cũng không thay thế reducer guard

`switchMap` unsubscribe Observable inner cũ, nhưng một producer cache, một worker, một webhook stream hoặc action dispatch ngoài Effect vẫn có thể phát `Succeeded(r1)`. Reducer là điểm commit cuối bảo vệ state chung.

## 16. Selector/Signal: UI phải đọc state hiện hành

```ts
// search.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { searchReducer } from './search.reducer';
import type {
  SearchContext,
  SearchItem,
  SearchStatus,
} from './search.model';

export const searchFeature = createFeature({
  name: 'search',
  reducer: searchReducer,
});

export interface SearchVm {
  readonly context: SearchContext | null;
  readonly query: string;
  readonly items: readonly SearchItem[];
  readonly status: SearchStatus;
  readonly error: string | null;
}

export const selectSearchVm = createSelector(
  searchFeature.selectContext,
  searchFeature.selectQuery,
  searchFeature.selectItems,
  searchFeature.selectStatus,
  searchFeature.selectError,
  (context, query, items, status, error): SearchVm => ({
    context, query, items, status, error,
  }),
);

export const selectReadyCount = createSelector(
  searchFeature.selectStatus,
  searchFeature.selectItems,
  (status, items) => status === 'ready' ? items.length : 0,
);
```

`selectSearchVm` là **derivation reactive**: nó nhận input từ feature state NgRx; component đọc `store.selectSignal(selectSearchVm)`. Nếu người dùng đổi workspace, reducer reset state, selector trả view model cho context mới. Không cần sao chép `items` vào field local rồi tự đồng bộ thủ công bằng `subscribe`.

## 17. Functional Effect: đọc đúng lúc xử lý action, không “chụp từ constructor”

Một Effect kiểu:

```ts
// KHÔNG NÊN — pseudocode sai vì cố định workspace một lần.
const workspaceAtEffectCreation =
  store.selectSignal(searchFeature.selectContext)();

return actions$.pipe(
  ofType(SearchPageActions.submitted),
  switchMap(action =>
    api.search(workspaceAtEffectCreation!.workspaceId, action.query),
  ),
);
```

lưu context khi Effect được tạo, không theo các lần submit kế tiếp. Context có thể null ở thời điểm đó hoặc đã đổi sau này. Thay vào đó, action đã đóng gói scope của user intent ở phần 14; Effect cần **xác nhận action vừa được reducer chấp nhận** và dùng **metadata của chính action** để gọi API.

```ts
// search.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import type { Observable } from 'rxjs';
import type { SearchItem } from './search.model';

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(
    workspaceId: string,
    query: string,
  ): Observable<readonly SearchItem[]> {
    return this.http.get<readonly SearchItem[]>(
      '/api/workspaces/' +
        encodeURIComponent(workspaceId) + '/search',
      { params: new HttpParams().set('q', query) },
    );
  }
}
```

```ts
// search.effects.ts
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY,
  catchError,
  distinctUntilChanged,
  filter,
  map,
  merge,
  of,
  switchMap,
} from 'rxjs';
import { SearchApi } from './search.api';
import { sameContext } from './search.model';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';
import { searchFeature } from './search.selectors';

type Command =
  | {
      readonly kind: 'run';
      readonly workspaceId: string;
      readonly generation: number;
      readonly requestId: string;
      readonly query: string;
    }
  | { readonly kind: 'cancel' };

export const searchEffect = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(SearchApi),
  ) => {
    const run$ = actions$.pipe(
      ofType(SearchPageActions.submitted),

      // Lấy state theo T1 của action, không lấy ở constructor.
      // NgRx đã đưa action qua reducers trước khi Effects quan sát.
      concatLatestFrom(() =>
        store.select(searchFeature.selectSearchState),
      ),

      // Reducer không chấp nhận action trùng/sai scope =>
      // Effect phải bỏ trước switchMap, không hủy GET hợp lệ.
      filter(([action, state]) =>
        state.status === 'loading' &&
        state.context !== null &&
        state.context.workspaceId === action.workspaceId &&
        state.context.generation === action.generation &&
        state.activeRequestId === action.requestId,
      ),
      map(([action, state]): Command => ({
        kind: 'run',
        // Query đã normalize trong reducer của request được chấp nhận.
        workspaceId: action.workspaceId,
        generation: action.generation,
        requestId: action.requestId,
        query: state.query,
      })),
      // Phòng trường hợp action của CÙNG requestId được replay.
      // Reducer đã no-op nhưng activeRequestId vẫn trùng ID cũ:
      // không được unsubscribe/resubscribe GET chỉ vì replay.
      distinctUntilChanged((prev, curr) =>
        prev.kind === 'run' && curr.kind === 'run' &&
        prev.workspaceId === curr.workspaceId &&
        prev.generation === curr.generation &&
        prev.requestId === curr.requestId &&
        prev.query === curr.query,
      ),
    );

    const clear$ = actions$.pipe(
      ofType(SearchPageActions.cleared),
      map((): Command => ({ kind: 'cancel' })),
    );

    const contextChange$ = actions$.pipe(
      ofType(SessionActions.contextChanged),
      // Cùng workspace + generation lặp lại là reducer no-op,
      // không được hủy request đang chạy vì event trùng.
      distinctUntilChanged((a, b) =>
        sameContext(a.context, b.context),
      ),
      map((): Command => ({ kind: 'cancel' })),
    );

    return merge(run$, clear$, contextChange$).pipe(
      switchMap(command => {
        if (command.kind === 'cancel') return EMPTY;

        const { workspaceId, generation, requestId, query } = command;
        return api.search(workspaceId, query).pipe(
          map(items => SearchApiActions.succeeded({
            workspaceId, generation, requestId, query, items,
          })),
          catchError(() => of(SearchApiActions.failed({
            workspaceId, generation, requestId, query,
            message: 'Không thể tải kết quả.',
          }))),
        );
      }),
    );
  },
  { functional: true },
);
```

### Vì sao có cả snapshot action lẫn `concatLatestFrom`?

`action` mang **ý định đã đóng gói**. `concatLatestFrom` cung cấp **state sau reducer xử lý action đó** để Effect kiểm tra action có được chấp nhận hay không. Nếu action duplicate bị reducer no-op mà Effect vẫn dùng `switchMap` với nó, request hợp lệ hiện tại có thể bị hủy và state kẹt loading.

**Hai dạng lặp khác nhau:** submit r2 **ID mới** nhưng query trùng bị reducer từ chối và `filter` loại; replay cùng action r1 **cùng ID đang active** vẫn có thể qua filter vì active ID là r1, nên `distinctUntilChanged` trên chuỗi run commands ngăn subscribe lại r1. Điều này dựa vào hợp đồng mỗi request logic có ID duy nhất. Một ứng dụng cho phép ID được tái sử dụng theo scope cần một key bổ sung hoặc policy rõ thay vì chỉ so ID.

**Giới hạn của dedupe context:** `distinctUntilChanged` chỉ so các `Context Changed` mà **chính Effect đã quan sát**. Nếu Effect được đăng ký **sau khi** context hiện hành đã được hydrate, event `Context Changed(W-A,7)` đầu tiên mà Effect thấy có thể là no-op trong reducer nhưng vẫn được nhận như event đầu tiên ở nhánh cancel. Trong dự án có lazy registration/hydration, Session Coordinator nên phát **chỉ các chuyển đổi thật**, hoặc cung cấp revision/accepted-change event mà Effect có thể kiểm tra; test riêng case này. Không giả định so event liên tiếp luôn chứng minh action được reducer chấp nhận.

**Không dùng `concatLatestFrom(() => api.get(...))` với nguồn HTTP cold chưa phát đồng bộ** để cố lấy dữ liệu side stream: action có thể bị bỏ vì auxiliary Observable chưa có giá trị đúng lúc primary phát. `concatLatestFrom` phù hợp nhất với selectors có emission đồng bộ như NgRx Store; dữ liệu async mới nên là công việc ở inner flattening operator.

## 18. Component: đọc context tại submit, render bằng Signal hiện hành

```ts
// request-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIds {
  private counter = 0;

  next(): string {
    return 'req-' + (++this.counter);
  }
}
```

```ts
// search-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';
import { RequestIds } from './request-ids';
import { SearchPageActions } from './search.actions';
import { normalizeQuery } from './search.model';
import { selectSearchVm } from './search.selectors';

@Component({
  selector: 'app-search-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm().context; as ctx) {
      <p>Workspace {{ ctx.workspaceId }}</p>

      <form (submit)="submit($event)">
        <label for="query">Từ khóa</label>
        <input id="query" [formControl]="draft" />
        <button type="submit">Tìm kiếm</button>
        <button id="clear" type="button" (click)="clear()">Xóa</button>
      </form>

      @switch (vm().status) {
        @case ('idle')    { <p>Chưa tìm kiếm.</p> }
        @case ('loading') { <p>Đang tìm {{ vm().query }}.</p> }
        @case ('failed')  { <p role="alert">{{ vm().error }}</p> }
        @case ('ready') {
          @if (vm().items.length === 0) {
            <p>Không có kết quả.</p>
          } @else {
            <ul>
              @for (item of vm().items; track item.id) {
                <li>{{ item.title }}</li>
              }
            </ul>
          }
        }
      }
    } @else {
      <p>Chưa chọn workspace.</p>
    }
  `,
})
export class SearchPageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIds);

  readonly draft = new FormControl('', { nonNullable: true });
  readonly vm = this.store.selectSignal(selectSearchVm);

  // Dependency là identity nghiệp vụ, không phải toàn SearchVm:
  // VM còn có thể đổi vì status/items/error.
  readonly contextKey = computed(() => {
    const context = this.vm().context;
    return context
      ? context.workspaceId + '/' + context.generation
      : 'none';
  });

  constructor() {
    effect(() => {
      // Effect chỉ cần chạy lại khi contextKey thực sự thay.
      this.contextKey();
      this.draft.setValue('', { emitEvent: false });
    });
  }

  submit(event: Event): void {
    event.preventDefault();
    const context = this.vm().context;
    const query = normalizeQuery(this.draft.value);
    if (!context || !query) return;

    // Snapshot T1: đúng query + context tại chính lần click.
    this.store.dispatch(SearchPageActions.submitted({
      workspaceId: context.workspaceId,
      generation: context.generation,
      requestId: this.ids.next(),
      query,
    }));
  }

  clear(): void {
    this.draft.setValue('');
    this.store.dispatch(SearchPageActions.cleared());
  }
}
```

**Hai loại state có trách nhiệm riêng:**

- `draft` là **giá trị đang gõ**, có thể khác query đã submit. Không đọc draft mới vài giây sau rồi gắn vào response r1.
- `vm` là **state đã được reducer chấp nhận**, luôn đọc từ Signal tại lần render. Không sao chép items thành `readonly oldItems = this.vm().items` khi tạo component.

### Vì sao reset draft theo `contextKey`?

Nếu W-A và W-B đều có `query=''` nhưng user đã gõ bản nháp chưa submit của W-A, chỉ theo dõi **query applied** sẽ không nhận ra cần xóa draft khi chuyển W-B. `contextKey` gắn với workspace/generation mới, nên local draft được reset đúng scope. Với ứng dụng thật, cần đặc tả UX: có thể lưu draft riêng **theo workspace** nếu sản phẩm yêu cầu, nhưng không để bản nháp W-A vô tình được submit trong W-B.

### Lưu ý về lịch effect

Angular Signal effect có lịch thực thi theo change detection. Đừng trông đợi callback effect phải chạy ngay **đồng bộ** sau `dispatch` trong mọi phiên bản. Test component nên chạy change detection/flush scheduler phù hợp trước khi kiểm tra draft. Không dùng effect để vá race của reducer; context guard ở Store vẫn bắt buộc.

## 19. Một bản ghi request là snapshot **đúng chỗ**

Nhiều người cố “không dùng snapshot” nên đọc context mới nhất **khi response về**:

```ts
// SAI: response của W-A bị gắn workspace mới nhất ở T3.
switchMap(({ query }) =>
  api.search(workspaceAtRequestTime, query).pipe(
    map(items => SearchApiActions.succeeded({
      workspaceId: currentWorkspaceSignal()!.workspaceId,
      generation: currentWorkspaceSignal()!.generation,
      query: currentDraftSignal(),
      requestId: currentRequestIdSignal(),
      items,
    })),
  ),
);
```

Ở đây `workspaceAtRequestTime` là biến khác với `currentWorkspaceSignal()`; đoạn code cố ý **minh họa anti-pattern**, không phải một snippet độc lập đầy đủ. Nếu user chuyển context trong khi HTTP đang chạy, action result có thể mang **nhãn W-B** dù items thuộc W-A, tạo lỗi nghiêm trọng.

**Cách đúng:** lấy snapshot vào một command immutable tại `T1/T2`, giữ metadata đó qua `map/catchError`, và để reducer so với context **ở T3**.

```ts
// Một phiên làm việc cụ thể:
const request = {
  workspaceId: 'W-A',
  generation: 7,
  query: 'angular',
  requestId: 'r1',
} as const;

// Response từ request này PHẢI mang metadata gốc:
const action = SearchApiActions.succeeded({
  ...request,
  items: [ITEM_A1],
});

// Tại T3, reducer quyết định action có còn được phép commit.
```

**Không lấy snapshot mới hơn để “sửa” kết quả của một công việc đã bắt đầu với context cũ.** Nếu nghiệp vụ là giao dịch không thể hủy, giữ nó gắn với context cũ và thiết kế xác nhận server phù hợp; không lén đưa dữ liệu đó vào view của context mới.

## 20. Angular Router: `route.snapshot` không tự theo cùng component khi params đổi

Với Angular Router, snapshot dùng cho trạng thái **tại một navigation point**. Nếu component được giữ lại khi chuyển từ `/docs/A01` sang `/docs/A02`, một ID lưu trong constructor có thể cũ:

```ts
// SAI khi component được reuse qua navigation với param thay.
@Component({ template: `<p>Đang xem {{ id }}</p>` })
class DocumentBadComponent {
  private readonly route = inject(ActivatedRoute);
  readonly id = this.route.snapshot.paramMap.get('id');
}
```

Với một component phải theo params:

```ts
// document.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

@Component({
  selector: 'app-document',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Đang xem {{ documentId() ?? 'không có ID' }}</p>`,
})
export class DocumentComponent {
  private readonly route = inject(ActivatedRoute);

  readonly documentId = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
    ),
    { initialValue: this.route.snapshot.paramMap.get('id') },
  );
}
```

`initialValue` chỉ dùng để cung cấp trạng thái trước emission đầu; subscription của `toSignal` tiếp tục cập nhật từ `paramMap`. Nếu route parameter phải kích hoạt tải HTTP, dùng stream `paramMap` → `distinctUntilChanged` → `switchMap` (hoặc dispatch action có request ID), không chụp `snapshot.paramMap` một lần trong `ngOnInit` rồi giả định URL không bao giờ đổi.

### Snapshot của Router không phải luôn sai

Trong một resolver/guard xử lý **một lần điều hướng cụ thể**, `ActivatedRouteSnapshot` có thể chính là dữ liệu đúng cho navigation đó. Anti-pattern xảy ra khi dùng cùng snapshot làm nguồn dữ liệu **dài hạn của component đang được reuse**. Với `queryParamMap`, cùng quy tắc: cần theo biến động thì dùng Observable, cần chụp một navigation thì snapshot có thể phù hợp.

## 21. Callback `await`: snapshot trước hay sau bất đồng bộ?

```ts
// SAI với hợp đồng "lưu cho workspace lúc nhấn Save".
async save(): Promise<void> {
  const prepared = await this.preparePayload();
  const workspaceId = this.workspaceId(); // Có thể là workspace khác.
  await this.api.save(workspaceId, prepared);
}
```

Nếu user click Save trong W-A rồi chuyển sang W-B khi `preparePayload()` đang chạy, code gửi payload của W-A tới endpoint W-B.

```ts
// ĐÚNG cho event-time ownership:
async save(): Promise<void> {
  const context = this.context();
  if (!context) return;
  const { workspaceId, generation } = context;

  const prepared = await this.preparePayload();

  // Nếu policy là "không lưu khi context đã đổi":
  const stillCurrent = this.context();
  if (!stillCurrent ||
      stillCurrent.workspaceId !== workspaceId ||
      stillCurrent.generation !== generation) {
    return; // Bỏ thao tác trước khi bắt đầu lưu.
  }

  await this.api.save(workspaceId, prepared);
}
```

**Giới hạn:** guard trước `api.save` giảm rủi ro khởi động request trong scope đã đổi, nhưng context có thể thay **sau** guard, hoặc server đã commit trước khi client hủy. Với mutation thật cần backend authorization, version/ETag/idempotency và outcome reconciliation. Nếu policy cho phép thao tác W-A tiếp tục sau khi UI đổi, không return khi context đổi; thay vào đó xử lý trạng thái request độc lập theo W-A.

## 22. `toSignal`: tạo một lần, đọc tại đúng thời điểm

`toSignal` chuyển Observable thành Signal trong Angular injection context và **subscribe ngay** khi được tạo. Đừng tạo `toSignal` mới mỗi khi một handler chạy:

```ts
// KHÔNG NÊN: có nguy cơ thêm subscription mỗi lần gọi.
lookup(): void {
  const latest = toSignal(this.store.select(selectSearchVm), {
    initialValue: null,
  });
  this.process(latest());
}
```

Ở method chạy sau constructor, `toSignal` không truyền injector còn có thể gặp lỗi injection context. Thay vào đó:

```ts
// Trong class component:
readonly vm = this.store.selectSignal(selectSearchVm);

lookup(): void {
  // Snapshot T1 ngay lúc method được gọi.
  const current = this.vm();
  this.process(current);
}
```

Khi cần phản ứng liên tục, render `vm()` hoặc dùng `computed(() => this.vm()...)`. Khi cần một snapshot tại event, đọc `vm()` **trong handler**. Hai mục đích khác nhau nhưng đều dùng cùng source of truth.

## 23. SignalStore: `patchState` không cho phép dùng snapshot cũ làm nguồn ghi

Một SignalStore có thể giữ local filter. Anti-pattern là đọc state một lần, giữ trong closure rồi `patchState` lâu sau:

```ts
// Pseudocode NgRx SignalStore; state/filter shape tùy project.
const initialFilter = store.filter(); // Chụp T0.

function toggleCompletedLater(): void {
  patchState(store, {
    filter: { ...initialFilter, showCompleted: true },
  });
}
```

Nếu filter hiện tại đã có `keyword='rxjs'` nhưng initialFilter vẫn là `'angular'`, callback trên **ghi đè keyword mới bằng giá trị cũ**.

### Chọn đọc state hiện hành tại lúc mutation

```ts
// Pseudocode minh họa ý tưởng:
function enableCompletedNow(): void {
  const current = store.filter(); // Đọc T1, khi command xảy ra.
  patchState(store, {
    filter: { ...current, showCompleted: true },
  });
}
```

Trong project thật, dùng đúng NgRx SignalStore APIs và typed state đã khai báo. Với workflows nhiều commands bất đồng bộ, snapshot tại event và logic chống stale update vẫn cần — `patchState` không tự biết một HTTP response mang dữ liệu từ context cũ.

### Không đồng bộ hai writable stores bằng effect nếu có thể tránh

Nếu global NgRx Store đã sở hữu items, SignalStore local chỉ nên giữ **state cục bộ** (draft, panel, temporary UI flags) hoặc derived read model. Copy items sang writable local SignalStore bằng một Effect dễ tạo race: Source A cập nhật, Source B cập nhật muộn rồi ghi đè. Chọn **một owner** cho dữ liệu nguồn, những nơi khác subscribe/derive thay vì mirror vô điều kiện.

## 24. Cache và `shareReplay`: “giá trị gần nhất” không đồng nghĩa “đúng scope”

`shareReplay({bufferSize:1,refCount:true})` replay emission cuối của **một subscription chia sẻ**. Nó không biết giá trị ấy thuộc workspace/generation/query nào:

```ts
// Anti-pattern: một Subject cache chung cho mọi workspace.
private readonly lastItems = new ReplaySubject<SearchItem[]>(1);

// Khi W-B subscribe, nó có thể nhận items W-A được cache trước.
```

**Cách sửa:** thiết kế cache key gồm tối thiểu những chiều ảnh hưởng validity:

```ts
interface SearchCacheKey {
  readonly workspaceId: string;
  readonly generation: number;
  readonly query: string;
}

function keyOf(k: SearchCacheKey): string {
  // Không chỉ nối bằng delimiter không được escape trong hệ thống thực.
  return JSON.stringify([k.workspaceId, k.generation, k.query]);
}
```

Ngoài key còn cần chính sách **TTL, invalidate, quyền truy cập, tính mới** theo nghiệp vụ. `refCount:true` liên quan đến việc ngắt upstream khi consumer cuối rời; nó **không tự invalidate data đã cache ở tầng ứng dụng**. Đừng sửa lỗi stale read chỉ bằng thêm `shareReplay` vào Observable đang có owner sai.

## 25. Khi action bị xếp hàng: `concatMap` đổi **thời điểm xử lý**, không đổi ý định ban đầu

Giả sử người dùng gửi hai lệnh lưu vào queue:

```text
T1: User W-A submit Save(r1) — state W-A.
T2: Save(r1) đang xử lý, user chuyển W-B.
T3: User W-B submit Save(r2) — state W-B.
T4: Queue bắt đầu xử lý Save(r2).
```

Nếu lệnh r2 cần giữ ý nghĩa “lưu cho W-B lúc user click”, **workspace của r2 phải nằm trong action payload**. Khi `concatMap` xử lý r2 ở T4, đọc lại `currentWorkspace()` có thể trả W-C nếu user đã chuyển tiếp lần nữa. Không được ngầm đổi target của command chỉ vì thời gian chờ hàng đợi.

```ts
// ANTI-PATTERN: đọc scope khi command ra khỏi queue, quá muộn.
commands$.pipe(
  concatMap(command =>
    api.save(currentWorkspaceSignal()!, command.payload),
  ),
);
```

```ts
// ĐÚNG cho command được scope tại T1.
commands$.pipe(
  concatMap(command =>
    api.save(command.workspaceId, command.payload),
  ),
);
```

**Nhưng còn một quyết định riêng:** khi context cũ bị invalidate, có phải các command đang xếp hàng cần **bị hủy trước khi chạy** không? Nếu có, thêm một policy validation/cancel tại mốc bắt đầu execute; không chỉ dựa vào `concatMap`. Với mutation server, hủy subscription không phải đảm bảo rollback.

### Chọn flattening operator theo nghiệp vụ

| Operator | Hành vi khi có intent tiếp theo | Thời điểm snapshot dễ sai |
| --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ, lấy inner mới. | Response cũ dùng state mới khi commit; hoặc duplicate làm hủy inner hợp lệ. |
| `concatMap` | Xếp hàng inner theo thứ tự. | Đọc context quá muộn khi item bắt đầu sau queue. |
| `mergeMap` | Chạy song song các inner. | Response về khác thứ tự; đọc lại form/context tại T3 để gán nhầm. |
| `exhaustMap` | Bỏ trigger mới khi inner đang chạy. | Reducer vẫn đổi active ID cho trigger bị bỏ, state kẹt loading. |

Không có operator nào tự tạo **request ID**, tự định nghĩa **session generation**, hoặc tự bảo vệ **reducer commit**. Operator chỉ điều phối subscriptions.

## 26. Marble test: `withLatestFrom` lấy workspace tại đúng event

Ta có event `a` tại frame 1, workspace đổi W-A → W-B tại frame 4, event `b` tại frame 7. Kết quả phải là `(a,W-A)` và `(b,W-B)`, **không** tự phát event mới khi workspace đổi.

```ts
// state-sampling.marble.spec.ts
import { map, withLatestFrom } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('event-time snapshot', () => {
  it('kết hợp workspace gần nhất tại từng submit', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const submit$ = hot('-a-----b------|', {
        a: 'angular',
        b: 'rxjs',
      });
      const context$ = hot('s---t---------|', {
        s: 'W-A',
        t: 'W-B',
      });

      const result$ = submit$.pipe(
        withLatestFrom(context$),
        map(([query, workspace]) => workspace + ':' + query),
      );

      expectObservable(result$).toBe('-x-----y------|', {
        x: 'W-A:angular',
        y: 'W-B:rxjs',
      });
    });
  });
});
```

**Giải thích frame:**

```text
frame:      0 1 2 3 4 5 6 7 8 ...
submit:       a           b
context:    W-A     W-B
output:       W-A:a       W-B:b
```

Nếu đổi `withLatestFrom` thành `combineLatest`, việc context đổi tại frame 4 sẽ phát thêm tuple sử dụng query cuối, không còn phù hợp với **một request theo một submit**.

### Auxiliary chưa emit: primary có thể bị bỏ

```ts
it('withLatestFrom không có latest context thì không phát', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const submit$ = hot('-a-----b---|', {
      a: 'angular',
      b: 'rxjs',
    });
    const context$ = hot('----s------|', { s: 'W-A' });

    const result$ = submit$.pipe(withLatestFrom(context$));

    expectObservable(result$).toBe('-------x---|', {
      x: ['rxjs', 'W-A'],
    });
  });
});
```

`a` phát trước khi `context$` có emission, nên không được phát bù; `b` tại frame 7 có context W-A nên tạo output. Nếu “không có context” phải hiển thị lỗi thay vì im lặng bỏ submit, hãy model state có sentinel hoặc **disable submit đến khi context sẵn sàng**, không để dữ liệu trống bị diễn giải là một workspace hợp lệ.

## 27. Unit test reducer: snapshot cũ phải bị từ chối khi commit

```ts
// search.reducer.spec.ts
import {
  CONTEXT_A,
  CONTEXT_B,
  INITIAL_SEARCH_STATE,
  ITEM_A1,
  ITEM_A2,
} from './search.model';
import type { SearchItem, SearchState } from './search.model';
import { searchReducer } from './search.reducer';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';

const submitA = (requestId: string, query: string) =>
  SearchPageActions.submitted({
    workspaceId: 'W-A',
    generation: 7,
    requestId, query,
  });

const resultA = (
  requestId: string,
  query: string,
  items: readonly SearchItem[],
) => SearchApiActions.succeeded({
  workspaceId: 'W-A',
  generation: 7,
  requestId, query, items,
});

describe('searchReducer validates result-time scope', () => {
  it('r1 không ghi đè r2 dù đến sau', () => {
    let state: SearchState = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    state = searchReducer(state, submitA('r1', 'angular'));
    state = searchReducer(state, submitA('r2', 'rxjs'));

    expect(state.activeRequestId).toBe('r2');
    const ready = searchReducer(state, resultA(
      'r2', 'rxjs', [ITEM_A2],
    ));
    expect(ready.items.map(x => x.id)).toEqual(['A02']);
    expect(ready.status).toBe('ready');

    const afterLateR1 = searchReducer(
      ready, resultA('r1', 'angular', [ITEM_A1]),
    );
    expect(afterLateR1).toBe(ready);
    expect(afterLateR1.items.map(x => x.id)).toEqual(['A02']);
  });

  it('đổi W-A/7 → W-B/8 loại response W-A cũ', () => {
    let state = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    state = searchReducer(state, submitA('r1', 'angular'));

    const moved = searchReducer(
      state,
      SessionActions.contextChanged({ context: CONTEXT_B }),
    );
    expect(moved.items).toEqual([]);
    expect(moved.status).toBe('idle');
    expect(moved.context).toEqual(CONTEXT_B);
    expect(moved.activeRequestId).toBeNull();

    const afterOldResponse = searchReducer(
      moved, resultA('r1', 'angular', [ITEM_A1]),
    );
    expect(afterOldResponse).toBe(moved);
  });

  it('stale failure không thay state request mới', () => {
    let state = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    state = searchReducer(state, submitA('r1', 'angular'));
    state = searchReducer(state, submitA('r2', 'rxjs'));

    const afterStaleFailure = searchReducer(
      state, SearchApiActions.failed({
        workspaceId: 'W-A', generation: 7,
        requestId: 'r1', query: 'angular',
        message: 'Lỗi đến muộn',
      }),
    );

    expect(afterStaleFailure).toBe(state);
    expect(state.status).toBe('loading');
    expect(state.activeRequestId).toBe('r2');
    expect(state.error).toBeNull();
  });

  it('submit trùng không làm đổi activeRequestId', () => {
    let state = searchReducer(
      INITIAL_SEARCH_STATE,
      SessionActions.contextChanged({ context: CONTEXT_A }),
    );
    state = searchReducer(state, submitA('r1', 'angular'));

    const duplicate = searchReducer(
      state, submitA('r2', ' angular '),
    );
    expect(duplicate).toBe(state);
    expect(duplicate.activeRequestId).toBe('r1');
  });
});
```

**Điều được chứng minh:** metadata cũ không còn được phép thay Store tại T3; error cũ cũng bị guard. Test reducer **không** chứng minh request cũ thật sự bị hủy ở transport — đó là bài toán HTTP/Effect.

## 28. Marble test: `switchMap` hủy inner cũ tại frame intent mới

```ts
// switch-timing.marble.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('r2 đến ở frame 8 hủy r1, chỉ result r2 được nhận', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const requests$ = hot('-a------b----------|');
    const old$ = cold('----------x|');
    const new$ = cold('--y|');

    const results$ = requests$.pipe(
      switchMap(request => request === 'a' ? old$ : new$),
    );

    expectObservable(results$).toBe('----------y--------|');
    expectSubscriptions(old$.subscriptions).toBe('-^------!');
    expectSubscriptions(new$.subscriptions).toBe('--------^--!');
  });
});
```

Timeline:

```text
frame 1:  r1 subscribe (x nếu còn sống sẽ phát frame 11)
frame 8:  r2 emit; r1 unsubscribe; r2 subscribe
frame 10: r2 phát y
frame 11: r2 complete
frame 19: outer complete → output complete
```

`expectObservable` chứng minh giá trị đến observer. `expectSubscriptions` chứng minh **tài nguyên inner r1 thực sự ngừng được subscribe**. Với HTTP do custom Promise/fetch không có teardown, `switchMap` có thể chỉ chặn observer mà tác vụ bên ngoài tiếp tục — test adapter riêng nếu yêu cầu abort.

## 29. HTTP integration: không gắn nhầm response với context mới

```ts
// search.http.spec.ts
import { provideHttpClient, type HttpRequest } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  SearchApiActions,
  SearchPageActions,
  SessionActions,
} from './search.actions';
import {
  CONTEXT_A,
  CONTEXT_B,
  ITEM_A1,
  ITEM_A2,
} from './search.model';
import type { SearchState } from './search.model';
import { searchReducer } from './search.reducer';
import { searchEffect } from './search.effects';
import { searchFeature } from './search.selectors';

const isGet = (workspaceId: string, query: string) =>
  (r: HttpRequest<unknown>): boolean =>
    r.url === '/api/workspaces/' + workspaceId + '/search' &&
    r.params.get('q') === query;

describe('Search real Store + Effects + HTTP', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ search: searchReducer }),
        provideEffects({ searchEffect }),
      ],
    });
  });

  it('đổi query hủy GET trước, result stale không commit', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let current!: SearchState;
    const sub = store.select(searchFeature.selectSearchState)
      .subscribe(s => { current = s; });

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
    }));
    const req1 = backend.expectOne(isGet('W-A', 'angular'));

    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r2', query: 'rxjs',
    }));
    expect(req1.cancelled).toBeTrue();
    expect(current.activeRequestId).toBe('r2');

    // Producer khác vẫn có thể phát action kết quả r1:
    const pendingR2 = current;
    store.dispatch(SearchApiActions.succeeded({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
      items: [ITEM_A1],
    }));
    expect(current).toBe(pendingR2);
    expect(current.status).toBe('loading');

    backend.expectOne(isGet('W-A', 'rxjs')).flush([ITEM_A2]);
    expect(current.status).toBe('ready');
    expect(current.items.map(x => x.id)).toEqual(['A02']);

    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });

  it('đổi context hủy GET và loại result W-A ở W-B', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let current!: SearchState;
    const sub = store.select(searchFeature.selectSearchState)
      .subscribe(s => { current = s; });

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    store.dispatch(SearchPageActions.submitted({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
    }));
    const pending = backend.expectOne(isGet('W-A', 'angular'));

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_B }));
    expect(pending.cancelled).toBeTrue();
    expect(current.context).toEqual(CONTEXT_B);
    expect(current.items).toEqual([]);
    expect(current.status).toBe('idle');

    const beforeOldResult = current;
    store.dispatch(SearchApiActions.succeeded({
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
      items: [ITEM_A1],
    }));
    expect(current).toBe(beforeOldResult);

    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });
});
```

**Hai lớp test riêng:**

- `TestRequest.cancelled===true` cho biết Angular HTTP testing backend thấy client unsubscribe.
- `expect(current).toBe(previous)` cho biết reducer từ chối action stale, kể cả khi action do **một producer khác** dispatch.

Không cố `flush` một `TestRequest` đã canceled để giả lập response cũ: nó không còn là subscription live. Với response cũ từ cache/websocket, dispatch action stale trực tiếp vào Store như ví dụ. Client cancellation **không chứng minh server đã rollback** một mutation.

### Test bổ sung: action cùng request ID bị replay không mở GET mới

```ts
// Thêm vào describe Search real Store + Effects + HTTP ở trên,
// để dùng cùng beforeEach và helper isGet(...).
it('replay cùng request ID không restart GET đang pending', () => {
  const store = TestBed.inject(Store);
  const backend = TestBed.inject(HttpTestingController);
  let current!: SearchState;
  const sub = store.select(searchFeature.selectSearchState)
    .subscribe(s => { current = s; });

  store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
  const command = SearchPageActions.submitted({
    workspaceId: 'W-A', generation: 7,
    requestId: 'r1', query: 'angular',
  });
  store.dispatch(command);
  const pending = backend.expectOne(isGet('W-A', 'angular'));

  store.dispatch(command); // Cùng object action/ID được phát lần nữa.
  expect(current.activeRequestId).toBe('r1');
  expect(pending.cancelled).toBeFalse();
  backend.expectNone(isGet('W-A', 'angular'));

  pending.flush([ITEM_A1]);
  expect(current.status).toBe('ready');
  sub.unsubscribe();
  backend.verify();
});
```

**Vì sao test này khác submit ID mới nhưng query trùng?** `filter` theo `activeRequestId` chặn action ID mới bị reducer từ chối. Action **cùng ID** vẫn khớp active state, vì thế phải có `distinctUntilChanged` trên run command stream để tránh resubscribe GET r1. Một lần submit hợp lệ mới sau đó cần **request ID mới** theo policy cấp ID.

## 30. DOM test: bản nháp của W-A không đi theo sang W-B

Một unit test reducer có thể xanh nhưng local FormControl vẫn giữ dữ liệu W-A sau khi Store đã reset sang W-B. Khi đó user có thể vô tình submit bản nháp W-A ở workspace mới. Cần test **component thật** và effect reset draft theo `contextKey`.

```ts
// search-page.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';
import { SearchPageComponent } from './search-page.component';
import { searchEffect } from './search.effects';
import { searchReducer } from './search.reducer';
import { SessionActions } from './search.actions';
import { CONTEXT_A, CONTEXT_B } from './search.model';

describe('SearchPageComponent snapshot lifecycle', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SearchPageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ search: searchReducer }),
        provideEffects({ searchEffect }),
      ],
    });
  });

  it('W-A draft chưa submit bị xóa khi chuyển W-B', async () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(SearchPageComponent);

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    fixture.detectChanges();
    await fixture.whenStable();

    const input = fixture.nativeElement.querySelector('#query')
      as HTMLInputElement;
    expect(input).not.toBeNull();

    // Mới sửa draft, chưa submit nên không có GET.
    input.value = 'bản nháp riêng W-A';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    expect(input.value).toBe('bản nháp riêng W-A');

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_B }));
    fixture.detectChanges();
    await fixture.whenStable();

    expect(input.value).toBe('');
    expect(fixture.nativeElement.textContent).toContain('Workspace W-B');
    backend.expectNone(req => req.url.includes('/search'));

    fixture.destroy();
    backend.verify();
  });

  it('submit W-A tạo request W-A, chuyển W-B hủy request', async () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(SearchPageComponent);

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_A }));
    fixture.detectChanges();
    await fixture.whenStable();

    const input = fixture.nativeElement.querySelector('#query')
      as HTMLInputElement;
    input.value = 'angular';
    input.dispatchEvent(new Event('input', { bubbles: true }));

    const form = fixture.nativeElement.querySelector('form')
      as HTMLFormElement;
    form.dispatchEvent(new Event('submit', {
      bubbles: true,
      cancelable: true,
    }));

    const pending = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'angular',
    );
    expect(pending.cancelled).toBeFalse();

    store.dispatch(SessionActions.contextChanged({ context: CONTEXT_B }));
    fixture.detectChanges();
    await fixture.whenStable();

    expect(pending.cancelled).toBeTrue();
    expect(input.value).toBe('');
    expect(fixture.nativeElement.textContent).toContain('Workspace W-B');

    fixture.destroy();
    backend.verify({ ignoreCancelled: true });
  });
});
```

**Điều test chứng minh:** action được chụp tại submit W-A; HTTP request dùng URL W-A chứ không tự đọc lại W-B; khi context đổi, Effect hủy GET cũ và local draft cũng được reset. Không dùng `sleep(300)` để đợi effect: `fixture.detectChanges()`/`whenStable()` là các công cụ kiểm thử Angular, cần phối hợp đúng phiên bản/test runner.

### Một ca biên nên thêm nếu project có Session Coordinator

Nếu Coordinator phát lại `Context Changed(W-A,7)` bằng **object mới nhưng cùng giá trị**, reducer no-op và Effect **không được hủy GET**. Trong implementation ở phần 17, `distinctUntilChanged(sameContext)` trên context events giúp tránh hủy một request đang active vì notification trùng. Test integration có thể dispatch event ấy khi HTTP đang pending, assert `pending.cancelled===false`, rồi mới dispatch W-B để kiểm tra canceled thật.

## 31. Router test: một component, hai param snapshots

`DocumentComponent` ở phần 20 dùng `route.paramMap` làm source. Ta có thể mock stream param map để test việc thay ID khi **component không được tạo lại**:

```ts
// document.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { DocumentComponent } from './document.component';

it('giữ component nhưng ID đổi A01 → A02 được render lại', () => {
  const params$ = new BehaviorSubject(
    convertToParamMap({ id: 'A01' }),
  );
  const routeStub = {
    snapshot: {
      paramMap: convertToParamMap({ id: 'A01' }),
    },
    paramMap: params$.asObservable(),
  };

  TestBed.configureTestingModule({
    imports: [DocumentComponent],
    providers: [{
      provide: ActivatedRoute,
      useValue: routeStub,
    }],
  });

  const fixture = TestBed.createComponent(DocumentComponent);
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('A01');

  // Không destroy/recreate fixture.
  params$.next(convertToParamMap({ id: 'A02' }));
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('A02');
  expect(fixture.nativeElement.textContent).not.toContain('A01');

  fixture.destroy();
  params$.complete();
});
```

Nếu thay `documentId` thành một field cố định gán từ `route.snapshot.paramMap.get('id')` khi tạo component, test sẽ vẫn hiện A01. Với một resolver/guard ở một navigation, dùng snapshot có thể đúng; với **component sống qua param changes**, cần reactive source.

## 32. Test anti-pattern của một snapshot Signal bị giữ lại

Test nhỏ sau không cần NgRx hay Angular TestBed. Nó chỉ chứng minh **giá trị lấy ra tại thời điểm A không trở thành reactive reference**:

```ts
// snapshot-signal.spec.ts
import { computed, signal } from '@angular/core';

it('snapshot cố định, computed phản ánh giá trị mới', () => {
  const selectedIds = signal<readonly string[]>(['A01']);
  const oldCount = selectedIds().length;
  const currentCount = computed(() => selectedIds().length);

  expect(oldCount).toBe(1);
  expect(currentCount()).toBe(1);

  selectedIds.set(['A01', 'A02']);

  expect(oldCount).toBe(1);       // Không tự động cập nhật.
  expect(currentCount()).toBe(2); // Reactive derivation.
});
```

### Còn snapshot tại event thì sao?

```ts
it('mỗi lần gọi handler sẽ đọc state hiện tại', () => {
  const selectedId = signal('A01');
  const savedTargets: string[] = [];

  const save = () => {
    savedTargets.push(selectedId()); // Event-time snapshot.
  };

  save();
  selectedId.set('A02');
  save();

  expect(savedTargets).toEqual(['A01', 'A02']);
});
```

Trong test này, mỗi lần `save()` chụp một giá trị độc lập. Nếu biến `const id = selectedId()` được khai báo **ngoài handler**, cả hai lần gọi sẽ ghi `A01`. Đây là test nhỏ giúp nhận ra điểm “đọc state” trong code review.

## 33. Chẩn đoán bằng mốc thời gian thay vì thêm delay

Khi thấy dữ liệu cũ, dựng trace có **mốc event, request và result**:

```text
time   source          workspace/gen  reqId  query    ý nghĩa
T0     component       W-A/7          -      -        init
T1     user submit     W-A/7          r1     angular  intent
T2     HTTP start      W-A/7          r1     angular  subscribe GET
T3     user submit     W-A/7          r2     rxjs     intent mới
T4     cancel          W-A/7          r1     angular  unsubscribe
T5     HTTP result     W-A/7          r2     rxjs     success
T6     reducer commit  W-A/7          r2     rxjs     ready [A02]
T7     stale producer  W-A/7          r1     angular  dispatch cũ
T8     reducer guard   W-A/7          r1     angular  no-op
T9     context changed W-B/8          -      -        reset
```

Đây là **trace minh họa**, không phải telemetry thực. Nguyên tắc debug:

1. Tìm **lần đọc snapshot**: ở constructor, handler, subscription, sau await hay khi result tới?
2. Hỏi snapshot mô tả **ý định**, **scope của request** hay **state hiện hành**.
3. Tìm source of truth: NgRx Store, SignalStore, Router param stream, form draft hay cache?
4. Xem action/result có correlation metadata từ **T1/T2** hay không.
5. Xem reducer guard tại T3 có so với **current scope** không.
6. Test subscription/cancellation riêng, không suy từ “không có success cũ”.
7. Kiểm tra owner/lifetime: component destroy, route param reuse, root service sống lâu.

**Không sửa bằng cách tăng `debounceTime(500)` hay thêm `setTimeout(100)` để “đợi state cập nhật”** nếu chưa xác định sai lệch xảy ra ở boundary nào. Delay chỉ làm race khó tái hiện, không định nghĩa đúng snapshot validity.

## 34. Hai mươi tám anti-pattern liên quan snapshot sai thời điểm

### Lỗi 1: Lưu `const workspace = signal()` trong constructor rồi dùng mọi lúc

Giá trị là snapshot `T0`, không tự cập nhật. Giữ **Signal reference** cho UI; đọc `signal()` trong handler khi cần event-time snapshot.

### Lỗi 2: Gán `count = selectedIds().length` rồi render như derived state

`count` không reactive. Dùng `computed(() => selectedIds().length)` hoặc selector memoized.

### Lỗi 3: Lưu `store.selectSignal(selector)()` thay vì lưu Signal

Bạn đã gọi Signal và chỉ nhận một giá trị. Lưu `store.selectSignal(selector)`, template đọc `()` tại lần render.

### Lỗi 4: Đọc form draft ở callback HTTP thay vì lúc submit

User có thể sửa text khi HTTP đang pending. Request result phải gắn query của **lượt đã submit**, không phải query đang gõ ở T3.

### Lỗi 5: Sau `await` mới đọc workspace cho thao tác đã bắt đầu trước đó

Trong thời gian await, context có thể đổi. Capture scope tại event và xác thực lại trước mutation/commit theo policy.

### Lỗi 6: Đọc workspace mới nhất để gán nhãn cho response cũ

Result W-A được gắn label W-B gây data consistency/cross-tenant issue. Outcome phải giữ `workspaceId`/generation của request gốc.

### Lỗi 7: Chỉ bảo vệ success, bỏ qua failure

`Failed(r1)` đến muộn có thể làm request r2 hiện lỗi. Cả success và failure phải dùng **cùng result-time guard**.

### Lỗi 8: Chỉ so query mà không có request ID

Hai lần cùng query có thể thuộc session hoặc refresh khác. So active request ID, context generation và status.

### Lỗi 9: Chỉ so workspace ID khi user logout rồi login lại

Workspace W-A của phiên mới chưa chắc giống phiên cũ. Cần `generation`/session epoch do owner cấp.

### Lỗi 10: Tưởng `switchMap` là đủ thay cho reducer guard

Một producer khác vẫn có thể dispatch result cũ. `switchMap` quản lý inner subscriptions; reducer quản lý **quyền commit**.

### Lỗi 11: Action no-op vẫn đi vào `switchMap`

Reducer bỏ duplicate nhưng Effect vẫn hủy GET cũ. Lọc action theo active ID/state trước khi flattening.

### Lỗi 12: Action cùng ID bị replay mà Effect mở GET mới

Vì active ID vẫn trùng, filter đơn giản có thể cho replay qua. Dedupe **run command** theo logical ID/context/query; không tái sử dụng ID cho lượt mới.

### Lỗi 13: Lấy context một lần khi Effect root được tạo

Effect có thể sống suốt ứng dụng, context thì đổi. Lấy context theo action và validation tại event/commit.

### Lỗi 14: Dùng `withLatestFrom` khi auxiliary chưa có emission

Primary event có thể bị bỏ. Seed trạng thái “chưa sẵn sàng” có nghĩa rõ, hoặc disable intent cho tới khi scope hợp lệ.

### Lỗi 15: Dùng `concatLatestFrom` với HTTP cold Observable chưa emit

Action có thể không tạo output tuple vì phụ Observable chưa có giá trị đồng bộ. Dùng nó với Store selector; đưa HTTP vào flattening operator.

### Lỗi 16: Dùng `combineLatest` để gửi “một request cho mỗi click”

Workspace đổi có thể tạo request không mong đợi với query cũ. Dùng event-time sampling khi request chỉ theo submit.

### Lỗi 17: Dùng `firstValueFrom` trong constructor rồi dùng Promise result mãi

Promise chỉ giải quyết một emission; không tạo mối quan hệ reactive. Lấy snapshot đúng mốc hoặc subscribe/Signal theo nhu cầu.

### Lỗi 18: Dùng `BehaviorSubject.value` làm cache mutable thứ hai

Một biến đã lấy từ `.value` không theo `next`; nếu giữ object mutable, có thể bị thay bất ngờ qua alias. Sử dụng owner/read-only stream rõ.

### Lỗi 19: Chụp `route.snapshot.paramMap` khi component được reuse

Route param mới không tự đi vào field. Dùng `paramMap`/`queryParamMap` Observable hoặc Signal interop.

### Lỗi 20: Tạo `toSignal` mỗi lần user click

Có thể tạo subscription mới hoặc lỗi injection context. Tạo một Signal trong owner hợp lệ, đọc nó trong handler.

### Lỗi 21: `effect` sao chép state nguồn vào writable state phụ

Tạo hai nguồn sự thật và nguy cơ loop/timing drift. Dùng `computed`/selector cho derived state; Effect cho side effect thật.

### Lỗi 22: `patchState` từ snapshot filter cũ

Ghi đè các field mới bằng object T0. Lấy current state tại command hoặc dùng functional state updater có semantics rõ của API tương ứng.

### Lỗi 23: Cache `shareReplay` chung giữa workspace

Replay data W-A cho subscriber W-B nếu không có key/invalidation đúng. Key theo scope, query, generation và policy authorization.

### Lỗi 24: Xem `refCount:true` là tự xóa dữ liệu lỗi thời

`refCount` điều khiển upstream subscription; không tự đặt TTL, ownership hoặc cache invalidation.

### Lỗi 25: Queued `concatMap` đọc scope khi được xử lý, không theo intent

Command r2 gửi W-B nhưng tới lượt chạy user đã ở W-C, scope bị đổi nhầm. Đính scope vào action và có policy cancel/validate trước execute nếu cần.

### Lỗi 26: `exhaustMap` bỏ intent nhưng reducer vẫn đổi active request ID

Effect không chạy r2, reducer lại đợi r2 → state kẹt loading. Quy tắc accept/drop phải nhất quán giữa reducer và operator.

### Lỗi 27: Sửa race bằng sleep/debounce tùy tiện

Delay không xác định nguồn snapshot nào sai và có thể làm bug ít xuất hiện nhưng khó tái hiện. Dùng request ID, cancellation và test virtual-time.

### Lỗi 28: Dùng client snapshot để quyết định quyền hoặc server commit

Client request ID/context có thể giả mạo; backend phải xác thực quyền và áp dụng concurrency/version/idempotency theo nhu cầu. Unsubscribe không đảm bảo rollback server.

## 35. Bài tập thực hành: chọn mốc đọc state phù hợp

**Tất cả các tình huống A–L độc lập.** Khi một tình huống dùng workspace W-A/7, W-B/8 hoặc request r1/r2, **không cộng dồn** các lần chuyển state hay request của tình huống khác. Dùng model và kết quả giả ở phần 13 nếu không có thông tin bổ sung.

### Tình huống A — Count được chụp lúc tạo component

```ts
readonly ids = signal<readonly string[]>(['A01']);
readonly count = this.ids().length;
```

User chọn thêm A02. **Yêu cầu:** giải thích vì sao `count===1`, sửa bằng `computed` và viết test trước/sau `ids.set(...)`.

### Tình huống B — Một lần click, hai giá trị khác nhau

User ở W-A/7 nhấn Save cho item A01. Trong khi chuẩn bị payload, user sang W-B/8. Code sau await đọc `this.context()` và lưu item A01 vào W-B.

**Yêu cầu:** chụp scope tại click, chọn policy **cancel nếu context đổi** hoặc **tiếp tục lưu cho W-A**, và giải thích vì sao hai policy đều có thể hợp lệ tùy nghiệp vụ nhưng **không** được tự đổi target.

### Tình huống C — `withLatestFrom` có context đến sau

`submit$` phát `angular` tại frame 1, `context$` chỉ phát W-A lần đầu ở frame 4; submit tiếp `rxjs` tại frame 7.

**Yêu cầu:** output chỉ chứa `('rxjs','W-A')` tại frame 7. Dùng `TestScheduler` và giải thích tại sao submit frame 1 không được replay tự động.

### Tình huống D — `combineLatest` không đúng semantics request

`query$='angular'`, `workspace$='W-A'`; user đổi workspace W-B nhưng chưa click tìm lại.

**Yêu cầu:** cho biết `combineLatest` có thể phát `('angular','W-B')`. Nếu policy là “chỉ request khi submit”, thay cách kết hợp bằng event-time sampling. Nếu policy là “tự tải lại khi scope đổi”, giữ reactive combination nhưng thêm cancellation/guard.

### Tình huống E — r1 về sau r2

`Submitted(r1,angular) → Submitted(r2,rxjs) → Succeeded(r2,[A02]) → Succeeded(r1,[A01])`.

**Yêu cầu:** kết quả cuối phải là ready [A02]. Unit test reducer `afterStale===ready`; HTTP/marble test xác minh r1 bị unsubscribe khi r2 đến.

### Tình huống F — Logout/login cùng workspace

1. W-A/generation 7 gửi r1.
2. Logout, state về context null.
3. Login lại W-A/generation 9.
4. Result r1/W-A/7 tới.

**Yêu cầu:** so cả workspace **và generation**, không nhận result phiên cũ dù workspace ID bằng nhau. Phân biệt client guard và backend authorization.

### Tình huống G — NgRx Effect chụp context lúc root injection

Effect root tạo trong W-A. Sau khi user chuyển W-B, `Submitted(r2)` vẫn gọi API W-A vì biến `initialWorkspace`.

**Yêu cầu:** chuyển đọc scope sang action-time, giữ metadata action qua inner HTTP. Dùng test giả dispatch context B rồi submit B để kiểm tra URL GET là W-B.

### Tình huống H — Event replay cùng request ID

`Submitted(W-A/7,r1,angular)` được dispatch hai lần liền nhau khi GET đầu chưa complete.

**Yêu cầu:** reducer lần hai no-op; Effect không được unsubscribe/resubscribe GET r1; dùng `distinctUntilChanged` trên run command và kiểm tra `HttpTestingController.expectNone(...)` cho GET thứ hai.

### Tình huống I — Router component được giữ lại

Người dùng chuyển `/docs/A01` → `/docs/A02` nhưng component không destroy/recreate. Field `id` lấy từ `route.snapshot` trong constructor vẫn A01.

**Yêu cầu:** dùng `route.paramMap` → `toSignal` (hoặc Observable + AsyncPipe), test param stream phát hai ID trong một fixture.

### Tình huống J — SignalStore dùng filter snapshot cũ

Khi mở panel, filter là `{keyword:'angular',showCompleted:false}`. User gõ `rxjs`, rồi callback dùng `initialFilter` để bật `showCompleted:true`.

**Yêu cầu:** state cuối phải là `{keyword:'rxjs',showCompleted:true}`; không quay keyword về angular. Viết method cập nhật từ current filter ở mốc callback.

### Tình huống K — Cache chia sẻ nhầm scope

W-A query `angular` đã cache [A01]. User chuyển W-B query `angular`, `shareReplay(1)` chung phát [A01] ngay cho W-B.

**Yêu cầu:** phân biệt stale cache và HTTP race; thiết kế key workspace/generation/query + invalidate policy; test không có data W-A trong W-B.

### Tình huống L — Có `concatMap` queue

r1 thuộc W-A, r2 thuộc W-B và được xếp hàng trong lúc r1 chưa hoàn tất. Khi r2 bắt đầu, current context đã sang W-C.

**Yêu cầu:** chứng minh r2 vẫn phải có target W-B nếu contract là snapshot lúc submit. Nếu policy yêu cầu cancel r2 vì W-B không còn active, kiểm tra validity **trước khi chạy queued inner**; không tự thay target bằng W-C.

### Tự đối chiếu

| Ca | Mốc đọc/điều kiện đúng |
| --- | --- |
| A | `computed` đọc Signal mỗi khi dependency đổi. |
| B | Capture context khi click; validate/cancel hoặc xử lý đúng scope cũ theo policy. |
| C | `withLatestFrom` chỉ output khi submit xảy ra **sau** auxiliary emission. |
| D | `combineLatest` reactive theo cả hai nguồn; event-time stream khi chỉ tải theo click. |
| E | r2 success được commit; r1 stale no-op và upstream r1 bị hủy nếu còn pending. |
| F | Generation khác làm result cũ bị từ chối dù workspace ID giống. |
| G | Effect dùng metadata action + state acceptance, không dùng T0 snapshot. |
| H | Duplicate/replay cùng ID không tạo HTTP subscription thứ hai. |
| I | Param stream cập nhật component đang tồn tại, snapshot constructor không theo. |
| J | Patch từ current filter ở thời điểm command, không dùng initialFilter. |
| K | Cache có đúng scope/validity, không replay dữ liệu cross-workspace. |
| L | Command giữ target của T1; policy validity quyết định chạy hay bỏ ở T2. |

**Bài tập nâng cao:** xây một trace runner reducer nhận 6 action `ContextChanged`, `Submitted`, `Succeeded`, `Failed` xen kẽ. Giữ từng snapshot state, assert sau mỗi action và kiểm tra một result đến muộn không thay bản ghi hiện hành. Với HTTP, dùng `HttpTestingController` để điều khiển thứ tự response thay vì `sleep`.

## 36. Checklist chọn đúng thời điểm đọc state

### Khi review Component và Angular Signals

1. **Định nghĩa nguồn sự thật:** NgRx Store, SignalStore, Angular Signal, Reactive Form hay Router?
2. **Biết snapshot có tuổi thọ bao lâu:** chỉ constructor, một click, một request hay toàn session?
3. **Đừng lưu derived value vào property số/string cố định** nếu UI cần theo thay đổi; dùng `computed`/selector.
4. **Lưu Signal reference, không lưu giá trị của lần gọi Signal** để render liên tục.
5. **Đọc Signal trong handler** khi giá trị phải mô tả lần user intent hiện tại.
6. **Tách form draft với query applied:** thay đổi ô nhập không tự sửa metadata request đã gửi.
7. **Reset hoặc scope form draft** khi workspace/generation đổi, theo đúng UX policy.
8. **Đừng subscribe Store rồi chép sang mutable field** khi đã có `selectSignal`/`AsyncPipe`.
9. **Đừng tạo `toSignal` lại trong mỗi click/computed:** khởi tạo một lần ở injection context.
10. **Router reuse:** dùng `paramMap`/`queryParamMap` nếu component cần theo navigation.
11. **Sử dụng `route.snapshot` có chủ đích** cho một navigation/guard/resolver, không coi nó là luôn reactive.
12. **Đọc đúng thời điểm sau await:** nếu target thuộc intent, capture target trước await.

### Khi review RxJS stream

13. **Xác định primary event:** một request theo click hay reactive load theo mỗi dependency?
14. **`withLatestFrom`:** auxiliary đã có emission chưa, output chỉ khi primary phát?
15. **`combineLatest`:** có đang vô tình phát request khi auxiliary state đổi?
16. **`take(1)`/`firstValueFrom`:** snapshot được lấy lúc subscribe, có đúng lúc cần không?
17. **`concatLatestFrom`:** auxiliary là selector có giá trị đồng bộ, không phải HTTP cold source?
18. **`switchMap`:** latest-wins đúng nghiệp vụ và upstream có teardown không?
19. **`concatMap`:** queued command giữ context của event, có validation lúc bắt đầu xử lý?
20. **`mergeMap`/`exhaustMap`:** kết quả đồng thời/intent bị bỏ có khớp reducer policy?
21. **`shareReplay`/cache:** key và invalidation theo workspace/generation/query chứ không chỉ replay cuối.
22. **Không nhầm `refCount` với cache validity** hoặc backend authorization.

### Khi review NgRx Store/Effects

23. **Đóng gói metadata từ event:** requestId, workspaceId, generation và query.
24. **Reducer xác minh intent hợp lệ:** không chấp nhận action khác context hoặc duplicate đang loading.
25. **Effect gate trước flattening:** action reducer no-op không được hủy GET đang active.
26. **Dedupe replay cùng logical ID** trước khi mở lại HTTP.
27. **Giữ nguyên metadata của request** trong success/failure, không đọc lại context khi response về.
28. **Guard mọi outcome tại commit:** active request ID, context, query và status phải khớp.
29. **Đổi context reset state một cách nguyên tử**, không lộ items của scope trước.
30. **Hủy GET cũ khi cần:** clear/logout/context change phải phát tín hiệu cancel có nghĩa.
31. **Context event trùng là no-op:** không hủy request vì cùng workspace/generation được phát lại.
32. **Không dùng client snapshot để thay authorization/server concurrency**; backend vẫn phải kiểm tra quyền.

### Khi kiểm thử và chẩn đoán

33. **Unit test snapshot theo event** với Signal/`withLatestFrom`.
34. **Unit test reducer stale result** cho success và failure, kiểm tra `toBe` no-op.
35. **Marble test subscription timeline** cho `switchMap`/cancel ở frame chính xác.
36. **HTTP test đúng request và cancellation** với `HttpTestingController`.
37. **DOM test local draft + Router params** trong component không cần recreate.
38. **Test cùng workspace khác generation** cho logout/login race.
39. **Test duplicate cùng ID và duplicate khác ID** với HTTP request count.
40. **Đừng dùng sleep/fake delay không có hợp đồng** để đoán khi nào state đã sẵn sàng.
41. **Quan sát đúng công cụ:** action/state history cho NgRx, subscriptions/Network cho HTTP, Angular DevTools cho render.
42. **Trace không log credential/PII**; requestId dùng để correlation chứ không phải secret.
43. **Xác minh dữ liệu qua cả ba mốc T1/T2/T3**, không chỉ kết quả UI sau cùng.
44. **Đối chiếu phiên bản Angular/NgRx/RxJS** khi dùng `selectSignal`, `concatLatestFrom` và Router interop.

## 37. Tài liệu chính thức nên đối chiếu theo phiên bản

- [Angular Signals — đọc Signal, computed và effect](https://angular.dev/guide/signals).
- [Angular RxJS interop — toSignal](https://angular.dev/ecosystem/rxjs-interop).
- [Angular Router — ActivatedRoute](https://angular.dev/api/router/ActivatedRoute).
- [Angular Router — ActivatedRouteSnapshot](https://angular.dev/api/router/ActivatedRouteSnapshot).
- [Angular Reactive Forms](https://angular.dev/guide/forms/reactive-forms).
- [Angular HTTP testing](https://angular.dev/guide/http/testing).
- [NgRx Store — Actions, Reducers, Selectors](https://ngrx.io/guide/store).
- [NgRx Effects — xử lý side effects theo action](https://ngrx.io/guide/effects).
- [NgRx Operators — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [NgRx Store — createFeature](https://ngrx.io/api/store/createFeature).
- [NgRx SignalStore — state/methods](https://ngrx.io/guide/signals/signal-store).
- [RxJS — withLatestFrom](https://rxjs.dev/api/operators/withLatestFrom).
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — firstValueFrom](https://rxjs.dev/api/index/function/firstValueFrom).
- [RxJS — TestScheduler / Marble testing](https://rxjs.dev/guide/testing/marble-testing).

Các đường dẫn chỉ để người học tự kiểm tra **API ở version dự án đang dùng**; hành vi cụ thể của toolchain có thể thay đổi. Khi code snippets được chuyển vào project, cần cung cấp đầy đủ imports/providers đã nêu và chạy test/build tương thích, không coi ví dụ giảng dạy là một package đã được biên dịch.

## 38. Tổng kết: snapshot đúng mốc, reactive ở nơi cần theo dõi, guard ở điểm commit

**Không phải mọi snapshot đều sai.** Một snapshot đúng khi nó được lấy tại **thời điểm mà dữ liệu cần được cố định**, có phạm vi hiệu lực và owner rõ ràng:

- **Render hiện tại:** dùng Signal/`computed`, selector NgRx, `AsyncPipe` hoặc Observable reactive, không dùng property chụp một lần ở constructor.
- **Ý định người dùng (T1):** đọc query, lựa chọn và workspace **tại event**, gắn chúng vào action/request metadata.
- **Bắt đầu async (T2):** sử dụng metadata của command được chấp nhận; nếu queued command có thể đã hết hiệu lực, validate hoặc cancel theo policy, không đổi target ngầm.
- **Kết quả async (T3):** giữ nguyên nguồn gốc request, nhưng **chỉ commit khi current state vẫn cho phép** theo requestId, context generation, query và status.
- **RxJS semantics:** `withLatestFrom` lấy state tại primary event, `combineLatest` phản ứng với nhiều dependency, `switchMap` hủy inner cũ; không toán tử nào thay thế server authorization hay reducer guard.
- **Angular lifecycle:** Router `snapshot` không tự theo component reuse, `toSignal` nên được tạo ở owner phù hợp, FormControl draft cần scope rõ theo context.
- **NgRx Effect:** không cache workspace ở lúc root Effect được tạo; không đọc workspace mới để gán cho response cũ; lọc action no-op và replay trước khi ảnh hưởng HTTP.
- **Kiểm thử:** cần kiểm tra **mốc phát action, mốc subscribe/unsubscribe, state ngay trước/sau commit và local DOM**, không chỉ giá trị cuối hoặc sleep theo đồng hồ thật.

**Nguyên tắc cuối:** trước bất kỳ lệnh `signal()`, `firstValueFrom`, `getValue()`, `route.snapshot` hoặc `withLatestFrom` nào, hãy trả lời: **“Giá trị này thuộc về thời điểm nào, cần sống bao lâu và điều kiện nào khiến nó không còn hợp lệ?”**. Khi câu trả lời được biểu diễn bằng reactive reads, event-time metadata và result-time guards, các luồng trạng thái Angular sẽ không còn dễ bị lỗi vì một snapshot vốn đúng nhưng đã quá hạn.
