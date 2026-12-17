# Di trú BehaviorSubject sang Signals khi hợp đồng sử dụng phù hợp

Trong một ứng dụng Angular quản lý thuê thiết bị, service cũ giữ bộ lọc danh sách bằng `BehaviorSubject`. Component dùng `state$ | async` để hiển thị, một số nơi đọc `getValue()` trước khi gửi request, một số nơi kết hợp `state$` với danh sách từ server qua `combineLatest`. Nhóm muốn chuyển sang Angular Signals để template đọc `state()`, dùng `computed` cho derived state và giảm subscription thủ công.

Thay `new BehaviorSubject(initial)` bằng `signal(initial)` có vẻ đơn giản. Tuy nhiên, **BehaviorSubject và Signal không có hợp đồng quan sát hoàn toàn giống nhau**: một bên là Observable có next/error/complete và subscription; bên kia là primitive lưu giá trị hiện hành với dependency tracking và equality. Chúng khác nhau ở emissions đồng bộ, nhiều lần phát cùng một giá trị, vòng đời, khả năng phát lại và cách kết nối với RxJS. Nếu di trú bằng một lệnh thay kiểu dữ liệu mà không điều tra consumers, UI có thể vẫn đúng trong happy path nhưng mất sự kiện, đổi thời điểm cập nhật hoặc mở thêm HTTP request.

Bài thuộc chương **Di trú và kiến trúc** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử những chuyển đổi trạng thái. Chủ đề là **chỉ di trú BehaviorSubject sang Signals khi hợp đồng sử dụng cho phép**, và thực hiện bằng những bước có regression tests rõ ràng. Không có ghi chú đặc biệt hay bộ dữ liệu thực hành bổ sung cho bài này.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập danh sách consumers của một `BehaviorSubject` và phân loại họ theo **state snapshot**, **derived state**, **event stream** hoặc **async workflow**.
2. Nêu chính xác khác biệt giữa `BehaviorSubject` và `Signal` về đọc giá trị hiện tại, subscription, phát đồng bộ, equality, error/complete và lifecycle.
3. Quyết định use case nào có thể chuyển sang Signals mà không đổi hợp đồng, use case nào cần thay đổi contract có chủ đích.
4. Không nhầm `BehaviorSubject.next(x)` với `signal.set(x)` về số lần notification, đặc biệt khi `x` bằng giá trị hiện tại.
5. Di trú từng bước bằng `toSignal` khi `BehaviorSubject` vẫn là chủ sở hữu state, rồi chuyển quyền sở hữu sang writable Signal sau khi consumers đã sẵn sàng.
6. Sử dụng `toSignal(..., { requireSync: true })` đúng khi nguồn thực sự phát đồng bộ ở lúc subscribe.
7. Đánh giá `toObservable` như một **adapter của state** và biết vì sao nó không tự bảo toàn số lần/timing emissions của BehaviorSubject.
8. Bảo vệ một source of truth, dùng `asReadonly()`/method cập nhật có chủ đích và `computed` thay cho các cache writable song song.
9. Giữ lại `Subject`/NgRx actions hoặc command queue cho những nghiệp vụ bắt buộc xử lý **mọi event**.
10. Giữ RxJS ở ranh giới HTTP, cancellation, retry, debounce và các tác vụ bất đồng bộ phù hợp.
11. Kiểm thử hợp đồng cũ/mới bằng TestBed, subscription logs, emitted values, state equality và DOM.
12. Đánh giá phạm vi provider, teardown, stale request, workspace isolation và đường rollback khi rollout.
13. Viết migration plan theo từng lớp consumer, với tiêu chí chấp nhận và tiêu chí dừng.

## 2. “Di trú” nghĩa là đổi hợp đồng nào?

Một service giữ state thường có bốn trách nhiệm:

- **Lưu state hiện hành:** query nào đang chọn, bộ lọc nào bật, item nào đang được chọn.
- **Cho consumers đọc state:** đồng bộ, reactive template, Observable cho pipeline.
- **Nhận command:** đổi query, reset bộ lọc, chọn item, đổi workspace.
- **Tổ chức side effects:** HTTP GET theo query, cache, lỗi, hủy request, retry.

Không phải cả bốn phải đổi cùng lúc. Di trú tốt có thể chuyển **read model** sang Signal trước trong khi vẫn để RxJS xử lý HTTP và command events. Hãy coi đây là bài toán **hợp đồng tiêu thụ dữ liệu**, không phải cuộc thi loại bỏ mọi Observable.

### 2.1. Phân biệt state và event ngay từ đầu

| Dữ liệu | Bản chất | Phù hợp với Signal lưu current value? | Vì sao |
| --- | --- | --- | --- |
| Từ khóa hiện hành `query` | State | Có | Chỉ giá trị mới nhất có ý nghĩa |
| Bật/tắt “còn hàng” | State | Có | Không cần xử lý riêng mọi lần set cùng giá trị |
| ID thiết bị đang chọn | State | Có | Chỉ một lựa chọn hiện tại |
| Danh sách kết quả mới nhất | State/read model | Có, cùng async owner đúng | UI cần ảnh chụp state hiện tại |
| Mỗi lần bấm “Tạo hợp đồng” | Command event | **Không mặc định** | Hai click cùng payload có thể phải được ghi nhận riêng |
| Mỗi lần “Đẩy telemetry” | Event | Không mặc định | Nhiều event giống nhau vẫn có ý nghĩa |
| Tiến trình upload 0→10→50→100% | Chuỗi events và current progress | Cần xem use case | UI current progress có thể là Signal; log mọi progress cần stream |
| Error/complete của network stream | Terminal protocol | Không tương đương một Signal thường | Cần state union và lifetime rõ |

**Nguyên tắc:** Signals ưu tiên **giá trị hiện hành và phụ thuộc**; RxJS ưu tiên **chuỗi notifications, operators và vòng đời subscription**. Không nên đánh giá một primitive chỉ bằng việc cả hai đều cập nhật được template.

## 3. So sánh hợp đồng BehaviorSubject với Signal

### 3.1. Bảng những khác biệt phải xem xét

| Khía cạnh | `BehaviorSubject<T>` | `Signal<T>` | Hệ quả khi di trú |
| --- | --- | --- | --- |
| Lưu giá trị hiện hành | Có, `getValue()`/`value` | Có, gọi `state()` | Snapshot dễ chuyển |
| Giá trị ban đầu | Bắt buộc lúc tạo | Bắt buộc lúc tạo | Có thể giữ cùng initial state |
| Consumer đọc | `subscribe` hoặc `pipe` | Gọi hàm Signal trong reactive context | Thay cơ chế subscription |
| Subscriber mới khi source **đang hoạt động** | Nhận current value **đồng bộ** | Đọc current value đồng bộ; `toObservable` có quy tắc scheduling riêng | Không mặc định giữ timing stream |
| Hai lần ghi cùng giá trị | `next` phát mỗi lần | Mặc định equality có thể bỏ notification khi bằng nhau | Có thể mất event-like behavior |
| Error và complete | Có terminal notifications | Không có error/complete notification trực tiếp | Cần mô hình explicit status |
| Unsubscribe | Subscriber chủ động teardown | Dependency tracking và owner/injection lifecycle | Chuyển trách nhiệm cleanup |
| Compose stream | `switchMap`, `mergeMap`, `debounceTime`, v.v. | `computed`, `effect`, `toObservable` | Không ép async pipeline sang computed |
| Chia sẻ multicasting | Subject là hot, chia sẻ giữa subscribers | State là nguồn đọc chia sẻ | Không đồng nghĩa chia sẻ cold HTTP |
| Mutation object tại chỗ | `next(sameRef)` vẫn phát | `set(sameRef)` mặc định có thể bị equality chặn | Immutable state bắt buộc được kiểm chứng |
| Derived values | `map`/`distinctUntilChanged` hoặc selectors | `computed` lazy/memoized | Đổi cả scheduling của derived output nếu chuyển API |
| Hoàn tất service | Có thể `complete()` Subject | Không có finish operation tương tự | Consumer đang dùng completion phải thiết kế lại |

**Chi tiết về subscribe muộn:** `BehaviorSubject` đang mở phát current value ngay khi subscribe. Nhưng nếu Subject đã `complete()`, subscriber mới nhận complete thay vì được phát lại current value; nếu đã `error()`, subscriber mới nhận error. `Signal` không có terminal state cùng loại, nên không thể nói chúng tương đương chỉ vì đều có initial value.

### 3.2. `next` hai lần không giống `set` hai lần

```ts
import { BehaviorSubject } from 'rxjs';
import { signal } from '@angular/core';

const legacy$ = new BehaviorSubject<number>(0);
const messages: number[] = [];

const sub = legacy$.subscribe(n => messages.push(n));

legacy$.next(1);
legacy$.next(1);

expect(messages).toEqual([0, 1, 1]);

const current = signal(0);
current.set(1);
current.set(1);

expect(current()).toBe(1);

// Signal không cung cấp "một event cho mỗi set" như
// hai notifications 1,1 của BehaviorSubject ở trên.

sub.unsubscribe();
```

**Đừng suy rằng `current.set(1)` hai lần tạo hai lần `effect` hoặc hai emissions từ `toObservable`.** Signals dùng equality và effect scheduling; các thay đổi đồng bộ có thể được gộp trước khi consumers phản ứng. Nếu nghiệp vụ cần biết **cả hai lần nhấn nút**, hãy giữ event channel rõ ràng.

### 3.3. Snapshot đồng bộ giống nhau về mục tiêu, không giống nhau về API

```ts
const subject = new BehaviorSubject('camera');
expect(subject.getValue()).toBe('camera');

const query = signal('camera');
expect(query()).toBe('camera');
```

Cả hai trả current value đồng bộ. Nhưng `getValue()` trên `BehaviorSubject` đã error có thể throw; Signal không tự error/complete. Nếu code cũ bắt `getValue()` throw hoặc phụ thuộc `complete()` để đóng UI, đó là **hợp đồng cần thiết kế lại**, không phải mechanical rename.

## 4. Khảo sát consumers trước khi viết một dòng migration

Không cần rà soát cả repository trong bài tập này; trong dự án thực, nhóm phải **lập inventory của mọi consumer** trước khi đổi implementation.

### 4.1. Phiếu khảo sát từng consumer

| Câu hỏi | Ví dụ | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Có đọc snapshot đồng bộ không? | `store.snapshot.query` | API mới phải cho đọc đồng bộ |
| Có mong subscribe nhận current value ngay không? | `state$.subscribe(render)` | `toObservable` có thể thay timing |
| Có đếm **mọi** emissions kể cả giá trị trùng không? | Autosave/analytics | Signal có thể coalesce |
| Có dùng `take(1)`/`firstValueFrom` không? | Init guard | Emission đầu tiên/timing có thể đổi |
| Có đợi `complete` mới chốt workflow không? | `concatMap` queue | Signal không có completion |
| Có map/filter/combine với HTTP không? | `combineLatest([state$,remote$])` | Cần giữ RxJS ở async boundary |
| Có dùng `skip(1)` để bỏ initial emission không? | Log changes | Initial state/timing phải test |
| Có unsubscribe ở component destroy không? | `takeUntilDestroyed` | Owner/lifetime thay đổi |
| Có subscriber subscribe lại ở giữa phiên không? | Lazy route/component | Cần replay/current snapshot contract |
| Có ghi state trực tiếp không? | `subject.next(...)` từ component | Cần gom quyền ghi về owner |
| Có nhiều providers/scopes không? | Root và route service | Chuyển scope sai có thể mất/chia sẻ state ngoài ý muốn |

### 4.2. Nhóm consumer theo chiến lược

- **Nhóm A – Chỉ đọc current state/derived value:** ứng viên chuyển sang `Signal`/`computed` trước.
- **Nhóm B – Đọc current state và Observable nhưng không quan tâm từng emission:** có thể dùng adapter tạm, **sau khi test lại timing**.
- **Nhóm C – Dựa vào `next` đồng bộ, số lượng notifications, `skip/take` hoặc terminal behavior:** không thay bằng `toObservable(signal)` mà chưa đổi contract.
- **Nhóm D – Điều phối HTTP/time/cancellation:** giữ RxJS operators ở chỗ thích hợp; Signal có thể chỉ làm input/output state.
- **Nhóm E – Event phải xử lý từng lần:** giữ `Subject`, NgRx actions hoặc queue có semantics rõ ràng.

### 4.3. Red flags: nên dừng lại và thiết kế lại hợp đồng

Nếu consumer dùng `state$.pipe(pairwise(), filter(...))` để phát một hành động nghiệp vụ cho **mỗi lần `next`**, hoặc dùng `concatMap` để ghi mỗi thay đổi vào server, Signal là current state có thể không bảo toàn tất cả transitions. Cần xác định đó là log sự kiện, stream của phiên trạng thái, hay chỉ cần cập nhật cuối; rồi chọn owner phù hợp trước khi migration.

## 5. Kịch bản xuyên suốt: bộ lọc danh mục thiết bị

Dữ liệu dưới đây là giả định học tập, không phải API của một tổ chức cụ thể.

### 5.1. State bất biến và initial value

```ts
export type FiltersState = Readonly<{
  workspaceId: string;
  query: string;
  onlyAvailable: boolean;
  selectedId: string | null;
}>;

export const INITIAL_FILTERS: FiltersState = {
  workspaceId: 'W1',
  query: '',
  onlyAvailable: false,
  selectedId: null,
};

export type Equipment = Readonly<{
  id: string;
  name: string;
  workspaceId: string;
  available: boolean;
}>;

export const CAMERA_A: Equipment = {
  id: 'CAM-A',
  name: 'Máy ảnh A',
  workspaceId: 'W1',
  available: true,
};

export const LENS_B: Equipment = {
  id: 'LENS-B',
  name: 'Ống kính B',
  workspaceId: 'W1',
  available: false,
};
```

Hợp đồng state:

1. `workspaceId` xác định phạm vi. Khi đổi workspace, query/selection phải được reset theo policy.
2. `query` là chuỗi đã trim, đại diện **bộ lọc hiện tại**, không phải lịch sử mọi lần gõ.
3. `onlyAvailable` là boolean.
4. `selectedId` là selection hiện tại, có thể `null`.
5. Mọi cập nhật phải trả một **object state mới**, không mutate dữ liệu đã được consumers đọc.

### 5.2. Sơ đồ migration hai pha

```mermaid
flowchart TD
  OLD[BehaviorSubject là state owner] --> P1[Pha 1: giữ BehaviorSubject]
  P1 --> OBS[Legacy state$ consumers còn nguyên]
  P1 --> BRIDGE[toSignal requireSync]
  BRIDGE --> SIG[Signals / computed / OnPush UI]
  P1 --> AUDIT{Còn consumer phụ thuộc next timing?}
  AUDIT -->|Có| KEEP[Giữ owner BehaviorSubject, sửa consumer contract trước]
  AUDIT -->|Không| P2[Pha 2: writable Signal làm state owner]
  P2 --> READ[Readonly Signal + computed]
  P2 --> RX[toObservable cho use case state mới chấp nhận async scheduling]
  RX --> REMOVE[Ngừng adapter cũ khi consumers đã chuyển xong]
```

**Không có một thời điểm bắt buộc phải bỏ toàn bộ RxJS.** Có thể dừng ở pha 1 rất lâu nếu service cũ có contract đồng bộ không dễ thay. Một migration đúng nghĩa phải giữ behavior đã cam kết cho consumers chứ không chỉ đạt mục tiêu thay import.

## 6. Baseline: service `BehaviorSubject` hiện tại

```ts
import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

@Injectable()
export class LegacyFiltersStore {
  private readonly subject =
    new BehaviorSubject<FiltersState>({ ...INITIAL_FILTERS });

  readonly state$ = this.subject.asObservable();

  get snapshot(): FiltersState {
    return this.subject.getValue();
  }

  setQuery(rawQuery: string): void {
    const query = rawQuery.trim();

    this.subject.next({
      ...this.snapshot,
      query,
      selectedId: null,
    });
  }

  setAvailableOnly(onlyAvailable: boolean): void {
    this.subject.next({
      ...this.snapshot,
      onlyAvailable,
    });
  }

  selectItem(id: string | null): void {
    this.subject.next({
      ...this.snapshot,
      selectedId: id,
    });
  }

  changeWorkspace(workspaceId: string): void {
    this.subject.next({
      workspaceId,
      query: '',
      onlyAvailable: false,
      selectedId: null,
    });
  }

  reset(): void {
    this.subject.next({ ...INITIAL_FILTERS });
  }
}
```

**Các đặc tính của baseline:**

- Mỗi subscription đang hoạt động vào `state$` nhận ngay snapshot hiện hành.
- Mỗi method gọi `subject.next`, **kể cả khi giá trị mới bằng giá trị cũ**. Bản thân `BehaviorSubject` không chạy `distinctUntilChanged`.
- Các methods không expose `subject.next` cho consumers ngoài service; service vẫn là state writer duy nhất.
- `snapshot` đọc đồng bộ. Nếu service đã tự `complete`/`error` subject trong codebase thực, cần bổ sung contract test terminal behavior; ví dụ baseline không có API terminal đó.
- State object được cập nhật bất biến nên việc chuyển view sang OnPush/Signals có ranh giới identity rõ.

### 6.1. Baseline TestBed không cần HTTP

```ts
import { TestBed } from '@angular/core/testing';

describe('LegacyFiltersStore contract', () => {
  let store: LegacyFiltersStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [LegacyFiltersStore],
    });

    store = TestBed.inject(LegacyFiltersStore);
  });

  // Các ca cụ thể ở phần tiếp theo dùng setup này.
});
```

Giữ mỗi `it` độc lập để không cộng dồn state/counters của test trước. Trong bước di trú, những contract tests này là **đường cơ sở** trước khi đổi source of truth.

## 7. Kiểm thử baseline trước khi sửa state owner

### 7.1. Subscriber nhận giá trị hiện hành ngay

```ts
it('subscriber mới nhận snapshot hiện hành đồng bộ', () => {
  store.setQuery('camera');

  const seen: string[] = [];

  const sub = store.state$.subscribe(state => {
    seen.push(state.query);
  });

  // Không cần tick hoặc khiStable.
  expect(seen).toEqual(['camera']);
  sub.unsubscribe();
});
```

Đây là một hợp đồng khá mạnh: observer có thể đọc snapshot trong **chính lời gọi `subscribe()`**. Đừng mặc định `toObservable(signal)` luôn giữ nguyên mọi chi tiết timing này; nó phụ thuộc scheduling của Angular effect.

### 7.2. Hai lệnh cùng giá trị tạo hai emissions

```ts
it('BehaviorSubject phát mỗi lần next, dù query không đổi', () => {
  const seen: string[] = [];

  const sub = store.state$.subscribe(s =>
    seen.push(s.query),
  );

  store.setQuery('camera');
  store.setQuery('camera');

  expect(seen).toEqual([
    '',
    'camera',
    'camera',
  ]);

  sub.unsubscribe();
});
```

`LegacyFiltersStore` tạo object state mới ở mỗi lần `setQuery`; điều đó có thể khiến các subscribers nhận ba notifications (initial + hai commands). Nhưng một consumer dùng `distinctUntilChanged((a,b)=>a.query===b.query)` lại có thể bỏ giá trị thứ ba. Khi inventory, phải kiểm tra **pipeline của consumer**, không chỉ source.

### 7.3. Snapshot và Observable cùng nguồn

```ts
it('snapshot khớp với giá trị cuối của state$', () => {
  const seen: FiltersState[] = [];
  const sub = store.state$.subscribe(s => seen.push(s));

  store.setAvailableOnly(true);
  store.selectItem('CAM-A');

  expect(store.snapshot).toEqual({
    workspaceId: 'W1',
    query: '',
    onlyAvailable: true,
    selectedId: 'CAM-A',
  });

  expect(seen[seen.length - 1]).toEqual(store.snapshot);
  sub.unsubscribe();
});
```

Nếu store cũ có nhiều writable caches, việc các giá trị lệch nhau phải được sửa trước migration; thay một cache bằng Signal không tự giải quyết quyền sở hữu state.

### 7.4. Đổi workspace reset đúng phạm vi

```ts
it('đổi workspace reset query, filter và selection', () => {
  store.setQuery('camera');
  store.setAvailableOnly(true);
  store.selectItem('CAM-A');

  store.changeWorkspace('W2');

  expect(store.snapshot).toEqual({
    workspaceId: 'W2',
    query: '',
    onlyAvailable: false,
    selectedId: null,
  });
});
```

Đây là **business invariant** quan trọng hơn kiểu reactive primitive. Nếu Signal Store mới giữ selection từ W1 sau khi đổi W2, migration bị sai dù template cập nhật nhanh hơn.

## 8. Pha 1: giữ BehaviorSubject làm chủ sở hữu, thêm Signal facade đọc

Đây thường là bước migration an toàn nhất khi consumers cũ vẫn yêu cầu `state$` và snapshot đồng bộ. **Không tạo writable Signal thứ hai** để giữ cùng state; thay vào đó, chuyển stream hiện hành thành readonly Signal bằng `toSignal`.

### 8.1. Service bridge

```ts
import {
  Injectable,
  computed,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Injectable()
export class FiltersSignalsFacade {
  private readonly legacy = inject(LegacyFiltersStore);

  // BehaviorSubject đang mở phát current value ngay
  // khi toSignal subscribe, nên requireSync phù hợp.
  readonly state = toSignal(this.legacy.state$, {
    requireSync: true,
  });

  readonly query = computed(() => this.state().query);
  readonly onlyAvailable = computed(
    () => this.state().onlyAvailable,
  );

  readonly hasSelection = computed(
    () => this.state().selectedId !== null,
  );

  readonly activeFilterCount = computed(() => {
    const state = this.state();

    return Number(state.query.length > 0) +
      Number(state.onlyAvailable);
  });

  setQuery(rawQuery: string): void {
    this.legacy.setQuery(rawQuery);
  }

  setAvailableOnly(value: boolean): void {
    this.legacy.setAvailableOnly(value);
  }

  selectItem(id: string | null): void {
    this.legacy.selectItem(id);
  }

  changeWorkspace(id: string): void {
    this.legacy.changeWorkspace(id);
  }

  reset(): void {
    this.legacy.reset();
  }
}
```

**Ý nghĩa kiến trúc:**

- `LegacyFiltersStore` vẫn là **source of truth** duy nhất.
- `FiltersSignalsFacade.state` là **readonly Signal** được cập nhật từ stream, không có `set()` công khai.
- Mọi writes vẫn đi qua methods cũ. Không có hai state stores cùng có quyền ghi.
- Consumers cũ vẫn dùng `legacy.state$` và `legacy.snapshot` như trước.
- Consumers mới có thể dùng `facade.state()`, `facade.query()` và `facade.activeFilterCount()`.
- `toSignal` đăng ký một subscription tới nguồn hot `BehaviorSubject`; không tự tạo HTTP mới ở ví dụ này.

### 8.2. Vì sao `requireSync: true` ở đây có căn cứ?

`BehaviorSubject` đang hoạt động phát initial/current value ngay khi có subscriber mới. Vì vậy `toSignal(state$, {requireSync:true})` biết có giá trị lúc hàm trả về, không phải `Signal<FiltersState | undefined>`.

Nhưng nếu `state$` bị thay thành `state$.pipe(debounceTime(...))`, `observeOn(asyncScheduler)` hoặc một cold HTTP Observable chưa phát đồng bộ, `requireSync:true` không còn phù hợp. Nếu Subject đã complete/error trước khi tạo bridge, cũng không thể mặc nhiên dựa vào phát current value. **Kiểm tra contract tại đúng nguồn thực sự được inject.**

### 8.3. Không lẫn `toSignal` với subscribe trong `computed`

```ts
// Sai: tạo subscription khi tính derived value.
// Recompute có thể tạo subscriptions mới ngoài ý muốn.
const wrong = computed(() =>
  toSignal(legacy.state$)(),
);
```

`toSignal` nên được tạo **một lần trong injection context** của owner, rồi các `computed` đọc Signal đó. Không gọi `toSignal` nhiều lần trong template/getter/computed như một toán tử pure. Với cold Observable, mỗi lời gọi `toSignal` có thể tạo **subscription và side effect riêng**.

## 9. Kiểm thử pha 1: cả API cũ và Signal mới cùng đúng

Một test suite TestBed inject đồng thời store cũ và facade. Không cần HTTP, timer hoặc fake scheduler vì `BehaviorSubject` phát đồng bộ.

### 9.1. Fixture

```ts
import { TestBed } from '@angular/core/testing';

describe('FiltersSignalsFacade migration bridge', () => {
  let legacy: LegacyFiltersStore;
  let facade: FiltersSignalsFacade;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        LegacyFiltersStore,
        FiltersSignalsFacade,
      ],
    });

    legacy = TestBed.inject(LegacyFiltersStore);
    facade = TestBed.inject(FiltersSignalsFacade);
  });

  // Các tests sau dùng fixture này.
});
```

### 9.2. Initial state không bị mất

```ts
it('Signal facade có initial value ngay khi tạo', () => {
  expect(facade.state()).toEqual(INITIAL_FILTERS);
  expect(facade.query()).toBe('');
  expect(facade.activeFilterCount()).toBe(0);

  expect(legacy.snapshot).toEqual(INITIAL_FILTERS);
});
```

### 9.3. Một command cập nhật cả read models, không nhân đôi nguồn

```ts
it('legacy owner và Signal facade đọc cùng state', () => {
  const oldSeen: FiltersState[] = [];

  const sub = legacy.state$.subscribe(s => oldSeen.push(s));

  facade.setQuery('  camera  ');
  facade.setAvailableOnly(true);
  facade.selectItem('CAM-A');

  expect(legacy.snapshot).toEqual({
    workspaceId: 'W1',
    query: 'camera',
    onlyAvailable: true,
    selectedId: 'CAM-A',
  });

  expect(facade.state()).toEqual(legacy.snapshot);
  expect(facade.query()).toBe('camera');
  expect(facade.hasSelection()).toBeTrue();
  expect(facade.activeFilterCount()).toBe(2);

  // Initial + ba method calls.
  expect(oldSeen.length).toBe(4);

  sub.unsubscribe();
});
```

Quan trọng: đọc `Signal` trực tiếp sau `legacy.subject.next(...)` qua method là hợp lệ vì `toSignal` nhận `BehaviorSubject` emission đồng bộ. Nhưng việc Angular **render template** sau change detection vẫn có scheduling khác; test DOM nằm ở mục 10.

### 9.4. Command từ legacy consumer cũng cập nhật Signal

```ts
it('consumer cũ vẫn cập nhật được view Signal', () => {
  legacy.setQuery('lens');
  expect(facade.query()).toBe('lens');

  legacy.changeWorkspace('W2');

  expect(facade.state()).toEqual({
    workspaceId: 'W2',
    query: '',
    onlyAvailable: false,
    selectedId: null,
  });
});
```

Test này giúp phát hiện lỗi migration tạo **hai writable stores** mà một bên không nhận writes từ bên kia.

### 9.5. Consumer cũ vẫn nhận mọi lần phát cùng query

```ts
it('bridge không làm giảm số lần emission ở state$ cũ', () => {
  const seen: string[] = [];

  const sub = legacy.state$.subscribe(s =>
    seen.push(s.query),
  );

  facade.setQuery('camera');
  facade.setQuery('camera');

  expect(seen).toEqual(['', 'camera', 'camera']);
  expect(facade.query()).toBe('camera');

  sub.unsubscribe();
});
```

**Kết luận:** giai đoạn bridge cho phép consumers mới đọc Signal mà **không thay semantics của Observable cũ**. Khi chuyển sang Signal làm owner ở pha 2, cần đánh giá lại những semantics đó.

## 10. Đưa Signal facade vào OnPush template mà không đổi store cũ

### 10.1. Standalone component mới

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-inventory-filters',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Bộ lọc">
      <p class="workspace">
        Workspace: {{ facade.state().workspaceId }}
      </p>

      <p class="query">
        Tìm kiếm: {{ facade.query() }}
      </p>

      <p class="filter-count">
        Bộ lọc đang bật: {{ facade.activeFilterCount() }}
      </p>

      <button
        type="button"
        (click)="facade.reset()">
        Đặt lại
      </button>
    </section>
  `,
})
export class InventoryFiltersComponent {
  readonly facade = inject(FiltersSignalsFacade);
}
```

Component chỉ đọc Signals hoặc phát command qua facade. Không tự `subscribe()` đến `legacy.state$` rồi gán thêm một state field.

### 10.2. Test template với state owner cũ

```ts
import { TestBed } from '@angular/core/testing';

it('Signal facade làm OnPush template cập nhật',
  async () => {
    TestBed.configureTestingModule({
      imports: [InventoryFiltersComponent],
      providers: [
        LegacyFiltersStore,
        FiltersSignalsFacade,
      ],
    });

    const fixture =
      TestBed.createComponent(InventoryFiltersComponent);

    const legacy = TestBed.inject(LegacyFiltersStore);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const text = (selector: string) =>
      root.querySelector(selector)?.textContent?.trim();

    expect(text('.query')).toBe('Tìm kiếm:');

    legacy.setQuery('camera');
    await fixture.whenStable();

    expect(text('.query')).toBe('Tìm kiếm: camera');

    const resetButton = root.querySelector('button')!;
    resetButton.click();
    await fixture.whenStable();

    expect(text('.query')).toBe('Tìm kiếm:');

    fixture.destroy();
  },
);
```

**Hai cấp được kiểm tra riêng:**

- Service unit test (mục 9): `facade.query()` thay đổi đồng bộ cùng `BehaviorSubject`.
- Component test: template OnPush được thông báo và DOM phản ánh giá trị khi Angular stable.

Test không dùng timer thật hay HTTP; hành vi cần đo ở đây chỉ là reactive state + view binding.

## 11. Tách derived state khỏi luồng sự kiện

### 11.1. Derived state có thể chuyển sang `computed`

Legacy có thể tính:

```ts
import {
  map,
  distinctUntilChanged,
} from 'rxjs';

const activeFilterCount$ = legacy.state$.pipe(
  map(s =>
    Number(s.query.length > 0) +
    Number(s.onlyAvailable),
  ),
  distinctUntilChanged(),
);
```

Khi consumer chỉ cần **giá trị số filter hiện hành**, `computed(() => ...)` trong facade thể hiện rõ ý nghĩa hơn. Nhưng `computed` lazy/memoized và không phát event qua `subscribe`; test cần đọc `activeFilterCount()` hoặc template.

### 11.2. Consumer dùng operator để xử lý mỗi lần emit thì khác

```ts
// Có thể là business event stream, KHÔNG nên
// thay bằng computed rồi ngầm giả định event tương đương.
legacy.state$.pipe(
  skip(1),
  pairwise(),
).subscribe(([before, after]) => {
  if (before.query !== after.query) {
    analytics.recordQueryChange({
      from: before.query,
      to: after.query,
    });
  }
});
```

Đây là ví dụ minh họa một analytics service với API `recordQueryChange` chưa được khai báo trong fixture; nó không nằm trong code component chính. Nếu analytics thực sự cần một event cho mỗi command (kể cả query giữ nguyên), phải chuyển logic sang **command handler/event source** có contract như vậy. Nếu chỉ cần các trạng thái khác nhau, có thể chuyển sang `computed`/`effect` với chính sách batching được chấp nhận.

### 11.3. Không dùng Angular `effect` để đồng bộ hai writable caches

```ts
// Anti-pattern: hai nguồn ghi và một đồng bộ bất đồng bộ.
effect(() => {
  otherWritableSignal.set(primarySignal());
});
```

Một `effect` được scheduler thực thi theo Angular lifecycle, không phải phép gán đồng bộ mọi lúc. Nếu hai nguồn có thể thay độc lập, dễ tạo race, loop hoặc state lệch nhau. Dùng **một writable owner**, phần còn lại là readonly Signal, `computed` hoặc adapter có boundary rõ ràng.

## 12. Điều kiện chuyển sang pha 2: Signal làm nguồn state chính

Chỉ đổi quyền sở hữu khi các điều kiện sau được đáp ứng:

1. Các consumers cũ còn tồn tại không đòi `next` đồng bộ cho **mỗi** write.
2. Không còn business operation phụ thuộc `complete/error` của Subject để kết thúc request.
3. Những nơi dùng `getValue()` đã chuyển sang method/snapshot contract `state()`.
4. Những consumers cần Observable hiểu rằng adapter từ Signal đại diện **current state theo stabilization**, không phải event log.
5. HTTP/retry/debounce/cancellation vẫn có owner và unit/integration tests.
6. Providers có scope phù hợp; root/route/component không thay quyền sở hữu dữ liệu một cách ngoài ý muốn.
7. Regression tests của pha 1 và contract tests mới chạy đúng.
8. Có bước rollback bằng cách giữ implementation cũ hoặc flag/feature boundary rõ, không duy trì hai sources of truth lâu dài.

Nếu một consumer vẫn yêu cầu `subscribe` phát ngay snapshot và từng lần `next` đồng bộ như `BehaviorSubject`, **chưa đạt điều kiện pha 2 bằng một adapter `toObservable` đơn giản**. Có thể tiếp tục giữ BehaviorSubject làm owner cho consumer đó hoặc đàm phán thay đổi contract được test.

## 13. Pha 2: writable Signal là state owner duy nhất

Khi các consumers đã chấp nhận contract đọc current state và không còn phụ thuộc từng emission đồng bộ, ta có thể thay `BehaviorSubject` bằng một private writable Signal. Public API chỉ expose readonly Signal và methods cập nhật.

### 13.1. Implementation

```ts
import {
  Injectable,
  computed,
  signal,
} from '@angular/core';

@Injectable()
export class SignalFiltersStore {
  private readonly writable = signal<FiltersState>({
    ...INITIAL_FILTERS,
  });

  readonly state = this.writable.asReadonly();

  readonly query = computed(() => this.state().query);

  readonly activeFilterCount = computed(() => {
    const state = this.state();

    return Number(state.query.length > 0) +
      Number(state.onlyAvailable);
  });

  readonly hasSelection = computed(
    () => this.state().selectedId !== null,
  );

  setQuery(rawQuery: string): void {
    const query = rawQuery.trim();

    this.writable.update(state => ({
      ...state,
      query,
      selectedId: null,
    }));
  }

  setAvailableOnly(value: boolean): void {
    this.writable.update(state => ({
      ...state,
      onlyAvailable: value,
    }));
  }

  selectItem(id: string | null): void {
    this.writable.update(state => ({
      ...state,
      selectedId: id,
    }));
  }

  changeWorkspace(workspaceId: string): void {
    this.writable.set({
      workspaceId,
      query: '',
      onlyAvailable: false,
      selectedId: null,
    });
  }

  reset(): void {
    this.writable.set({ ...INITIAL_FILTERS });
  }
}
```

**Hợp đồng mới:**

- `store.state()` đọc snapshot đồng bộ.
- `store.query()` và `store.activeFilterCount()` là derived state; không cần tự subscribe.
- `store.state` không có `set`/`update` công khai (ngoại trừ việc `asReadonly` không deep-freeze object, nên callers vẫn phải tuân thủ immutable policy).
- Mỗi method quyết định một update nhất quán. Không cần Subject để phát current state.
- Không có `complete/error` ở signal core; các trạng thái lifecycle/async cần được model hóa **rõ ràng**.

### 13.2. Unit tests độc lập với Angular fixture

```ts
import { TestBed } from '@angular/core/testing';

describe('SignalFiltersStore', () => {
  let store: SignalFiltersStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [SignalFiltersStore],
    });

    store = TestBed.inject(SignalFiltersStore);
  });

  it('khởi tạo snapshot và computed đúng', () => {
    expect(store.state()).toEqual(INITIAL_FILTERS);
    expect(store.query()).toBe('');
    expect(store.activeFilterCount()).toBe(0);
  });

  it('các methods update bất biến và giữ scope', () => {
    const original = store.state();

    store.setQuery(' camera ');
    store.setAvailableOnly(true);
    store.selectItem('CAM-A');

    expect(store.state()).toEqual({
      workspaceId: 'W1',
      query: 'camera',
      onlyAvailable: true,
      selectedId: 'CAM-A',
    });

    expect(store.state()).not.toBe(original);
    expect(original).toEqual(INITIAL_FILTERS);
    expect(store.activeFilterCount()).toBe(2);
    expect(store.hasSelection()).toBeTrue();
  });

  it('đổi workspace xóa state thuộc scope trước', () => {
    store.setQuery('lens');
    store.selectItem('LENS-B');

    store.changeWorkspace('W2');

    expect(store.state()).toEqual({
      workspaceId: 'W2',
      query: '',
      onlyAvailable: false,
      selectedId: null,
    });
  });

  it('reset trả về initial state độc lập', () => {
    store.setQuery('camera');
    store.reset();

    expect(store.state()).toEqual(INITIAL_FILTERS);
  });
});
```

Những tests này xác nhận **state machine**, không xác nhận số lượt `toObservable` emit hoặc scheduler render. Đó là hai câu hỏi khác nhau.

### 13.3. Không dùng hai writable stores trong pha 2

Một migration sai có thể giữ:

```ts
// Anti-pattern: hai writable owners cùng được dùng công khai.
private readonly subject =
  new BehaviorSubject<FiltersState>(INITIAL_FILTERS);

private readonly writable =
  signal<FiltersState>(INITIAL_FILTERS);
```

Nếu consumer A `subject.next(...)` còn consumer B `writable.set(...)`, state sẽ lệch. Một số teams giữ adapter tương thích dưới dạng BehaviorSubject mirror chỉ được cập nhật qua **một owner method**. Đó là thiết kế chuyển tiếp cần test rất chặt về ordering/reentrancy; không nên thêm một mirror chỉ vì muốn giữ tên `state$`. Khi consumer đòi đồng bộ/tất cả emissions, **giữ BehaviorSubject làm owner ở pha 1** thường an toàn và đơn giản hơn.

## 14. Adapter `toObservable`: hợp lệ cho state, không đồng nhất với `BehaviorSubject`

Khi Signal là state owner, RxJS consumers có thể cần Observable để kết hợp với HTTP, timer hoặc các nguồn khác. Angular cung cấp `toObservable`, nhưng phải hiểu contract của nó.

### 14.1. Adapter rõ tên và mục đích

```ts
import { Injectable, inject } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Injectable()
export class FiltersRxAdapter {
  private readonly filters = inject(SignalFiltersStore);

  // Observable của CURRENT STATE theo Angular stabilization.
  // Không cam kết phát một lần cho mỗi state.set().
  readonly snapshots$ = toObservable(this.filters.state);
}
```

Tên `snapshots$` có chủ đích: đây là stream quan sát current state, **không hứa tương đương byte-for-byte/timing với `LegacyFiltersStore.state$`**. `toObservable` dùng một Angular effect để theo dõi Signal; nó đòi injection context hoặc một injector được truyền rõ, và tự có lifecycle của effect/subject nội bộ.

### 14.2. Phát giá trị ban đầu có thể đồng bộ, các cập nhật thường theo scheduling

`toObservable` có thể phát giá trị đầu tiên đồng bộ nếu giá trị đã có trong bộ đệm nội bộ tại lúc subscribe. Nhưng những thay đổi sau đó được phản ánh qua Angular effect và thời điểm stabilization. Vì thế **không được hứa**:

```ts
// KHÔNG nên viết test giả định tất cả emissions đều đồng bộ:
store.setQuery('camera');
expect(lastFromObservable).toBe('camera'); // Timing chưa được bảo đảm.
```

Đọc `store.state().query` ngay sau `store.setQuery` là đồng bộ; chờ `snapshots$` next là một contract khác.

### 14.3. Các cập nhật liên tiếp có thể bị gộp

```ts
// Lịch giả định: một turn đồng bộ.
store.setQuery('c');
store.setQuery('ca');
store.setQuery('camera');

// store.state().query === 'camera' ngay sau các calls.
// snapshots$ có thể chỉ phản ánh giá trị ổn định cuối
// ở lượt Angular effect tiếp theo, không phải c, ca, camera
// như ba next đồng bộ ở BehaviorSubject cũ.
```

Nếu tính năng chỉ cần **latest query** để tải search, coalescing có thể phù hợp. Nếu cần ghi nhận **từng phím** hoặc log **mỗi command**, không dùng `toObservable` như bus sự kiện.

### 14.4. Kiểm thử adapter theo contract chấp nhận được

Một test đúng cho state adapter kiểm tra **giá trị cuối sau Angular stable**, không khẳng định có đúng ba emissions:

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-filter-test-reader',
  standalone: true,
  template: `
    <span class="current">{{ store.query() }}</span>
  `,
})
class FiltersTestReader {
  readonly store = inject(SignalFiltersStore);
}

it('Signal state cuối đúng sau nhiều writes đồng bộ',
  async () => {
    TestBed.configureTestingModule({
      imports: [FiltersTestReader],
      providers: [SignalFiltersStore, FiltersRxAdapter],
    });

    const fixture = TestBed.createComponent(FiltersTestReader);
    const store = TestBed.inject(SignalFiltersStore);
    const adapter = TestBed.inject(FiltersRxAdapter);

    const received: FiltersState[] = [];
    const sub = adapter.snapshots$.subscribe(s =>
      received.push(s),
    );

    fixture.detectChanges();

    store.setQuery('c');
    store.setQuery('ca');
    store.setQuery('camera');

    expect(store.query()).toBe('camera');

    await fixture.whenStable();

    const currentText =
      (fixture.nativeElement as HTMLElement)
        .querySelector('.current')?.textContent?.trim();

    expect(currentText).toBe('camera');
    expect(received.length).toBeGreaterThan(0);
    expect(received[received.length - 1].query)
      .toBe('camera');

    // Không assert ["", "c", "ca", "camera"].

    sub.unsubscribe();
    fixture.destroy();
  },
);
```

Điểm test bảo vệ là **current state được quan sát sau stabilization**, không phải số lần phát. Các consumer đòi mọi emissions phải giữ stream cũ hoặc chuyển sang một event channel có hợp đồng riêng.

### 14.5. Không dùng `skip(1)` một cách máy móc sau chuyển đổi

`BehaviorSubject` có initial emission đồng bộ khi subscribe; code cũ thường dùng:

```ts
legacy.state$.pipe(
  skip(1),
).subscribe(onSubsequentChange);
```

Với `toObservable`, thời điểm initial emission và các updates có thể khác. Nếu một consumer cần “sự kiện user thật sự đổi query”, cách an toàn hơn là phát **command/event** rõ từ handler thay vì suy event từ việc bỏ emission đầu. Nếu chỉ muốn không gửi HTTP cho query rỗng, sử dụng `filter`/`distinctUntilChanged` theo **semantic key**, không dựa vào số emission khởi tạo.

## 15. Giữ nguyên hợp đồng đồng bộ khi consumer chưa sẵn sàng

Không phải migration nào cũng có quyền đổi timing của public API ngay.

### 15.1. Ba phương án hợp lệ

| Phương án | Khi nào chọn | Chi phí |
| --- | --- | --- |
| Giữ `BehaviorSubject` làm owner, thêm `toSignal` facade | Legacy subscribers cần sync replay/each-next | Còn giữ RxJS state owner |
| Đổi consumer sang Signal/`computed` trước, rồi đổi owner | State-only consumers có thể chấp nhận scheduling mới | Cần refactor và regression test |
| Duy trì **adapter tương thích riêng** có contract được định nghĩa lại | Bắt buộc giữ API Observable trong một giai đoạn | Cần chứng minh ordering, teardown, reentrancy; tránh hai writable owners |

### 15.2. Một compatibility contract không nên nói mơ hồ

Không viết tài liệu API kiểu “state$ vẫn như cũ” nếu thực ra được lấy từ `toObservable(signal)`. Hãy công bố rõ:

- Subscriber mới có được đảm bảo nhận snapshot **ngay trong subscribe()** hay không?
- Có nhận đủ từng `set/update` không, kể cả các giá trị bằng nhau?
- Các emissions có thể được gộp không?
- Có `error/complete` trong API này không?
- Có need unsubscribe/cancel hay hoàn tất tự động theo owner?
- Có phát đúng thứ tự mọi command hay chỉ phản ánh state ổn định cuối?

**Nếu không thể trả lời các câu hỏi này một cách tương đương với legacy tests, đó là breaking contract.** Breaking change có thể hợp lý, nhưng phải được chấp thuận/test như một migration có chủ đích.

### 15.3. Một test so sánh không nên dùng giá trị cuối làm bằng chứng duy nhất

```ts
// Cả hai có thể cho state cuối = "camera":
legacy.setQuery('c');
legacy.setQuery('ca');
legacy.setQuery('camera');

modern.setQuery('c');
modern.setQuery('ca');
modern.setQuery('camera');

expect(legacy.snapshot.query).toBe('camera');
expect(modern.state().query).toBe('camera');
```

Test trên chứng minh **snapshot parity** nhưng không chứng minh **emission parity, side-effect count hoặc scheduling parity**. Dùng bảng test contract theo từng consumer ở mục 23 thay vì coi một assertion là đủ.

## 16. Command events: không thay `Subject` bằng Signal current payload

Một số services cũ dùng tên `state$` nhưng thực chất phát **commands** hoặc “đã bấm nút”. Nếu họ cần tất cả notifications, cần giữ stream kiểu event.

### 16.1. Ví dụ hai lần nhấn lưu cùng payload

```ts
import { Subject } from 'rxjs';

type SaveCommand = Readonly<{
  documentId: string;
  revision: number;
}>;

const saveCommands$ = new Subject<SaveCommand>();

const seen: SaveCommand[] = [];
const sub = saveCommands$.subscribe(command =>
  seen.push(command),
);

const command: SaveCommand = {
  documentId: 'CONTRACT-001',
  revision: 4,
};

saveCommands$.next(command);
saveCommands$.next(command);

expect(seen).toEqual([command, command]);

sub.unsubscribe();
```

Đây là **hai sự kiện**, dù payload giống nhau. Nếu đổi thành:

```ts
const latestSave = signal<SaveCommand | null>(null);

latestSave.set(command);
latestSave.set(command);
```

`latestSave()` chỉ cho biết command đang được lưu gần nhất, không bảo toàn hai lần phát. Đó là việc đổi semantics từ **event log** sang **current state**.

### 16.2. Kiến trúc kết hợp hợp lý

```mermaid
flowchart LR
  UI[User intent] --> COMMANDS[Subject / NgRx Actions]
  COMMANDS --> FLOW[RxJS concatMap/exhaustMap/retry theo contract]
  FLOW --> OUTCOME[Outcome / reducer]
  OUTCOME --> STATE[Signal current UI state]
  STATE --> VIEW[Angular template]
```

Cần giữ “mỗi lần yêu cầu lưu” ở command stream; giữ “đang lưu hay đã xong?” ở Signal state. Hai primitive có vai trò bổ trợ.

### 16.3. Chính sách save khác chính sách search

- Search latest-only thường dùng `switchMap` và state hiện hành có thể vào Signal.
- Save mọi thay đổi theo thứ tự có thể dùng `concatMap` trên command stream.
- Double-submit trong lúc pending có thể dùng `exhaustMap` theo UX.
- Upload nhiều file độc lập có thể dùng `mergeMap` với giới hạn concurrency.

**Không vì đã chuyển UI state sang Signals mà bỏ luôn RxJS operators điều phối side effects.** `computed` không phải nơi thực hiện HTTP; Angular `effect` cũng không thay thế hoàn toàn một queue hay cancellation policy.

## 17. Error và complete: phải mô hình hóa khi bỏ Subject terminal channel

### 17.1. Một state union tường minh

```ts
export type AsyncData<T> =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{ tag: 'loading'; requestId: number }>
  | Readonly<{
      tag: 'ready';
      requestId: number;
      data: T;
    }>
  | Readonly<{
      tag: 'failure';
      requestId: number;
      message: string;
    }>;

export const IDLE_DATA: AsyncData<readonly Equipment[]> = {
  tag: 'idle',
};
```

`failure` là **giá trị trạng thái** để UI hiển thị, khác với việc gọi `BehaviorSubject.error()` làm source chết vĩnh viễn. Nếu consumer trước đây dựa vào Observable complete để đóng một workflow, tạo một state `completed` hoặc một outcome/event có nghĩa và test nó, không lặng lẽ bỏ terminal behavior.

### 17.2. Lỗi từ `toSignal` nếu nguồn Observable error

Nếu đưa một Observable có thể error thẳng vào `toSignal` mà không xử lý, khi Observable error, Signal có thể ném lỗi **khi được đọc**. Đó là contract khác với state `failure` có thể render một cách có chủ đích. Với HTTP, hãy `catchError` và map thành một state union **trước** khi `toSignal`.

```ts
import {
  catchError,
  map,
  of,
} from 'rxjs';

const state$ = api.loadItems().pipe(
  map(data => ({
    tag: 'ready',
    requestId: 1,
    data,
  } as AsyncData<readonly Equipment[]>)),

  catchError(() => of({
    tag: 'failure',
    requestId: 1,
    message: 'Không tải được dữ liệu.',
  } as AsyncData<readonly Equipment[]>)),
);
```

`api.loadItems()` là ví dụ minh họa từ một API bất đồng bộ; nó cần adapter thực trong ứng dụng. Không dùng đoạn code này làm policy retry mặc định: việc load theo query, cancel khi đổi workspace và thời điểm loading còn cần tổ chức ở owner thích hợp.

### 17.3. `requireSync` không hợp lệ với đa số HTTP

Một `BehaviorSubject` chứa initial value phát đồng bộ, nhưng cold HTTP GET thường **chưa phát** khi subscribe. Vì vậy:

```ts
// Không dùng requireSync chỉ để làm type bớt undefined:
const data = toSignal(http.get('/api/items'), {
  requireSync: true,
});
```

Đúng hơn, cung cấp `initialValue` (ví dụ `idle/loading`) và xử lý success/error thành union state. Nếu một endpoint không bao giờ complete và app cần teardown, xác định rõ owner của `toSignal` và khi nào nó được destroy.

### 17.4. Subject completion không tự đồng nghĩa logout/reset

Một số service cũ `complete()` Subject khi logout; nếu service instance được tái sử dụng sau đó, subscribers mới không nhận state và `next` mới không hợp lệ. Khi chuyển sang Signals, định nghĩa lại lifecycle: khi logout phải **reset state, hủy HTTP cũ, xóa cache scope**, và khi session mới bắt đầu phải tạo owner/identity mới thích hợp. Đừng thay “complete trên logout” chỉ bằng `state.set(INITIAL_FILTERS)` mà quên hủy side effects và phân quyền.

## 18. HTTP, cancellation và Signals: giữ đúng async owner

Migrating filter state không có nghĩa thay `switchMap`/`catchError` bằng `computed`. Mỗi request HTTP có lifecycle riêng và có thể đến muộn. Một thiết kế hợp lý:

- `SignalFiltersStore` giữ bộ lọc hiện hành.
- Một ViewModel/service owner chuyển state cần thiết thành Observable và mở GET bằng `switchMap`.
- Kết quả/lỗi/loading được đưa vào một **Signal state union** cho UI đọc.
- Request key và workspace scope được kiểm tra khi nhận response; backend vẫn chịu trách nhiệm authorization.

### 18.1. API port

```ts
import { InjectionToken } from '@angular/core';
import type { Observable } from 'rxjs';

export type SearchKey = Readonly<{
  workspaceId: string;
  query: string;
}>;

export interface InventorySearchGateway {
  search(key: SearchKey): Observable<readonly Equipment[]>;
}

export const INVENTORY_SEARCH_GATEWAY =
  new InjectionToken<InventorySearchGateway>(
    'INVENTORY_SEARCH_GATEWAY',
  );

export type SearchResultState =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{ tag: 'loading'; key: SearchKey }>
  | Readonly<{
      tag: 'ready';
      key: SearchKey;
      items: readonly Equipment[];
    }>
  | Readonly<{
      tag: 'failure';
      key: SearchKey;
      message: string;
    }>;
```

### 18.2. ViewModel kết nối Signal state với RxJS HTTP

```ts
import {
  Injectable,
  inject,
} from '@angular/core';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  concat,
  defer,
  distinctUntilChanged,
  filter,
  map,
  of,
  switchMap,
} from 'rxjs';

@Injectable()
export class SearchResultVm {
  private readonly filters = inject(SignalFiltersStore);
  private readonly api = inject(INVENTORY_SEARCH_GATEWAY);

  readonly result = toSignal(
    toObservable(this.filters.state).pipe(
      // Chỉ workspace + query ảnh hưởng HTTP.
      // Toggle "onlyAvailable" là filter nội bộ UI.
      map(state => ({
        workspaceId: state.workspaceId,
        query: state.query,
      })),

      distinctUntilChanged((a, b) =>
        a.workspaceId === b.workspaceId &&
        a.query === b.query,
      ),

      switchMap(key => {
        if (!key.query) {
          return of({
            tag: 'idle',
          } as SearchResultState);
        }

        return concat(
          of({
            tag: 'loading',
            key,
          } as SearchResultState),

          defer(() => this.api.search(key)).pipe(
            map(items => ({
              tag: 'ready',
              key,
              items: [...items],
            } as SearchResultState)),

            catchError(() => of({
              tag: 'failure',
              key,
              message: 'Không tải được danh sách.',
            } as SearchResultState)),

            // Chặn outcome cũ trong khoảng rất ngắn
            // Signal đã đổi nhưng toObservable chưa xử lý.
            filter(() => {
              const current = this.filters.state();

              return current.workspaceId === key.workspaceId &&
                current.query === key.query;
            }),
          ),
        );
      }),
    ),
    {
      initialValue: {
        tag: 'idle',
      } as SearchResultState,
    },
  );
}
```

**Cách đọc pipeline:**

1. `toObservable(this.filters.state)` đưa current filter state vào RxJS khi Angular stabilization chạy.
2. `map` tạo key theo workspace/query, bỏ những fields không ảnh hưởng network.
3. `distinctUntilChanged` tránh GET mới khi chỉ bật/tắt local-only filter.
4. `switchMap` unsubscribe GET cũ khi một **search key mới đã đến pipeline**.
5. `concat(of(loading), request$)` cho UI biết loading trước khi response.
6. `catchError` nằm trong inner, nên một lỗi không làm luồng nghe filter tương lai chết.
7. `filter` cuối inner từ chối result nếu key không còn khớp Signal hiện tại.
8. `toSignal` cấp state cho template đọc và tự quản lý subscription theo owner.

### 18.3. Coalescing có thể là ưu điểm đối với latest-only search

Nếu user nhập ba giá trị liên tục trong cùng turn đồng bộ:

```ts
filters.setQuery('c');
filters.setQuery('ca');
filters.setQuery('camera');
```

`toObservable` có thể chỉ chuyển giá trị ổn định cuối đến `switchMap`; khi UX chỉ quan tâm query mới nhất, tránh mở các GET trung gian có thể là đúng. Nhưng nếu tính năng cần lưu **mỗi** query transition vào audit log, pipeline này **không đủ**.

### 18.4. Cẩn trọng với yêu cầu hủy ngay trong cùng call stack

`toObservable` có scheduling qua Angular effect, nên sau khi gọi `filters.setQuery('lens')`, GET `camera` có thể chưa được unsubscribe **ngay trong cùng call stack**. Việc `filter` kiểm tra key hiện hành giúp chặn stale success/error, nhưng nếu nghiệp vụ yêu cầu *hủy vận chuyển ngay lập tức*, không thể chỉ suy từ một lần `Signal.set` rồi dựa vào effect schedule.

Trong trường hợp có yêu cầu nghiêm ngặt, dùng **command stream riêng** cho HTTP controller hoặc gọi một method owner thực hiện unsubscribe ngay và cập nhật Signal state, sau đó test cả notification và teardown. Có thể giữ `BehaviorSubject`-driven RxJS workflow ở pha 1 cho tới khi consumer chấp nhận semantics mới.

### 18.5. ABA problem: cùng query nhưng là yêu cầu khác nhau

Một phiên có thể chuyển `A → B → A` rất nhanh; value-based key chỉ chứa query/workspace có thể không phân biệt A cũ với A mới. Nếu mỗi lần request phải khác, thêm `generation/requestId` **vào contract** hoặc dùng command stream có ID duy nhất, không chỉ kiểm tra hai chuỗi bằng nhau. Một Signal current state **không phải log đầy đủ của những intents thoáng qua**.

### 18.6. Không hủy rollback tác vụ ghi trên server

`switchMap` unsubscribe một GET cũ có thể abort network phía client, nhưng không bảo đảm server chưa xử lý. Với POST tạo hợp đồng, unsubscribe càng **không** phải rollback. Nếu chuyển một workflow ghi từ `BehaviorSubject`/`Subject` sang Signals, cần giữ idempotency key, reconciliation và chính sách retry đã được kiểm chứng.

## 19. Fake điều khiển request: test pha 2 với nguồn bất đồng bộ

Một unit test chỉ gọi `SignalFiltersStore.setQuery` và assert `state()` chưa chứng minh HTTP được hủy hoặc response cũ không ghi đè. Dùng fake cold Observable giữ từng subscription pending.

### 19.1. Request giả có lifecycle rõ

```ts
import {
  Observable,
  Subscriber,
} from 'rxjs';

type RequestStatus =
  | 'pending'
  | 'completed'
  | 'failed'
  | 'cancelled';

class ControlledSearchRequest {
  status: RequestStatus = 'pending';

  constructor(
    readonly key: SearchKey,
    private readonly sink:
      Subscriber<readonly Equipment[]>,
  ) {}

  respond(items: readonly Equipment[]): boolean {
    if (this.status !== 'pending' || this.sink.closed) {
      return false;
    }

    this.status = 'completed';
    this.sink.next(items);
    this.sink.complete();
    return true;
  }

  fail(reason: unknown): boolean {
    if (this.status !== 'pending' || this.sink.closed) {
      return false;
    }

    this.status = 'failed';
    this.sink.error(reason);
    return true;
  }

  teardown(): void {
    if (this.status === 'pending') {
      this.status = 'cancelled';
    }
  }
}

class FakeInventorySearchGateway
    implements InventorySearchGateway {
  readonly requests: ControlledSearchRequest[] = [];

  search(key: SearchKey): Observable<readonly Equipment[]> {
    return new Observable(subscriber => {
      // Request chỉ được tạo khi cold Observable
      // thực sự được subscribe.
      const request = new ControlledSearchRequest(
        { ...key },
        subscriber,
      );

      this.requests.push(request);

      return () => request.teardown();
    });
  }

  pending(query: string): ControlledSearchRequest {
    const matches = this.requests.filter(r =>
      r.key.query === query &&
      r.status === 'pending',
    );

    if (matches.length !== 1) {
      throw new Error(
        'Cần đúng một pending request cho query ' +
        query + ', nhận ' + matches.length,
      );
    }

    return matches[0];
  }
}
```

`completed` khác `cancelled`: RxJS chạy teardown sau completion/error, nên fake chỉ coi teardown lúc status còn pending là **cancellation**. Không phát một “late response” vào `Subscriber` đã đóng; fake `respond` trả `false` để chứng minh teardown hoạt động.

### 19.2. TestBed fixture với ViewModel và fake

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-search-test-host',
  standalone: true,
  template: `
    <p class="search-status">{{ vm.result().tag }}</p>
  `,
})
class SearchTestHost {
  readonly vm = inject(SearchResultVm);
}

describe('Signal migration with controlled HTTP fake', () => {
  let filters: SignalFiltersStore;
  let vm: SearchResultVm;
  let fake: FakeInventorySearchGateway;

  beforeEach(() => {
    fake = new FakeInventorySearchGateway();

    TestBed.configureTestingModule({
      imports: [SearchTestHost],
      providers: [
        SignalFiltersStore,
        SearchResultVm,
        {
          provide: INVENTORY_SEARCH_GATEWAY,
          useValue: fake,
        },
      ],
    });

    filters = TestBed.inject(SignalFiltersStore);
    vm = TestBed.inject(SearchResultVm);
  });

  // Các cases tiếp theo dùng fixture/host riêng.
});
```

### 19.3. Hai query kế tiếp: B chỉ nhận kết quả B

```ts
it('A bị hủy khi B được ổn định vào pipeline',
  async () => {
    const fixture = TestBed.createComponent(SearchTestHost);
    fixture.detectChanges();

    filters.setQuery('camera');
    await fixture.whenStable();

    const a = fake.pending('camera');
    expect(a.status).toBe('pending');
    expect(vm.result().tag).toBe('loading');

    filters.setQuery('lens');
    await fixture.whenStable();

    const b = fake.pending('lens');

    expect(a.status).toBe('cancelled');
    expect(b.status).toBe('pending');
    expect(a.respond([CAMERA_A])).toBeFalse();

    expect(b.respond([LENS_B])).toBeTrue();

    expect(vm.result()).toEqual({
      tag: 'ready',
      key: { workspaceId: 'W1', query: 'lens' },
      items: [LENS_B],
    });

    fixture.destroy();
  },
);
```

Test **đợi Angular stabilization** trước khi assert cancellation A. Nó **không** đặt một hợp đồng hủy đồng bộ vào `SignalFiltersStore.setQuery`. Nếu sản phẩm cần hủy ngay sau method call, phải dùng command-owner API khác và test tại đúng thời điểm.

### 19.4. Lỗi A không làm mất khả năng nhận B

```ts
it('A lỗi, B vẫn có thể được tải thành công',
  async () => {
    const fixture = TestBed.createComponent(SearchTestHost);
    fixture.detectChanges();

    filters.setQuery('camera');
    await fixture.whenStable();

    const a = fake.pending('camera');
    expect(a.fail(new Error('503'))).toBeTrue();

    expect(vm.result().tag).toBe('failure');

    filters.setQuery('lens');
    await fixture.whenStable();

    const b = fake.pending('lens');
    b.respond([LENS_B]);

    expect(vm.result().tag).toBe('ready');
    fixture.destroy();
  },
);
```

`catchError` ở inner cho phép cùng `SearchResultVm` nghe state mới sau lỗi. Đó là **regression test RxJS workflow** phải đi cùng migration sang Signals.

### 19.5. Đổi workspace khi GET pending

```ts
it('đổi workspace reset query và hủy GET cũ',
  async () => {
    const fixture = TestBed.createComponent(SearchTestHost);
    fixture.detectChanges();

    filters.setQuery('camera');
    await fixture.whenStable();

    const a = fake.pending('camera');

    filters.changeWorkspace('W2');
    await fixture.whenStable();

    expect(a.status).toBe('cancelled');
    expect(filters.state().workspaceId).toBe('W2');
    expect(filters.state().query).toBe('');
    expect(vm.result().tag).toBe('idle');

    fixture.destroy();
  },
);
```

Khi session/workspace đổi, backend vẫn phải kiểm tra quyền dữ liệu. Việc client hủy W1 GET và reset state chỉ giúp **không render stale data**; nó không thay thế authorization.

### 19.6. Bật local filter không gây GET thừa

```ts
it('chỉ đổi onlyAvailable không mở request mới',
  async () => {
    const fixture = TestBed.createComponent(SearchTestHost);
    fixture.detectChanges();

    filters.setQuery('camera');
    await fixture.whenStable();

    const initialRequests = fake.requests.length;
    expect(initialRequests).toBe(1);

    filters.setAvailableOnly(true);
    await fixture.whenStable();

    expect(fake.requests.length).toBe(1);
    expect(fake.pending('camera').status).toBe('pending');

    fixture.destroy();
  },
);
```

Đây là lý do `map` chỉ chọn `workspaceId/query` rồi `distinctUntilChanged` trước `switchMap`: một trạng thái UI khác thay đổi không đồng nghĩa phải tạo HTTP mới.

## 20. Injection context và subscription owner khi di trú

Việc chuyển từ RxJS service sang Signal service có thể làm thay đổi **ai sở hữu subscription** và khi nào resource bị hủy. Scope provider là một phần hợp đồng, không phải chi tiết nhỏ của TestBed.

### 20.1. Khi `toSignal` được tạo

`toSignal` cần injection context hoặc `injector` được cung cấp theo API, vì nó phải gắn subscription cleanup vào vòng đời Angular owner. Tạo `toSignal` trong field initializer/constructor của service được Angular DI khởi tạo là phù hợp:

```ts
@Injectable()
class BridgeOwner {
  private readonly legacy = inject(LegacyFiltersStore);

  readonly current = toSignal(this.legacy.state$, {
    requireSync: true,
  });
}
```

Không tạo `toSignal` trong `ngOnChanges` lặp đi lặp lại hoặc một helper gọi ngoài injection context tùy tiện. Không gọi `toSignal` trên HTTP cold Observable cho mỗi lần template render; có thể tạo duplicate subscriptions/HTTP.

### 20.2. Root vs component vs route ownership

| Provider scope | Lifetime dự kiến | Rủi ro khi thay |
| --- | --- | --- |
| Root service | Gần vòng đời ứng dụng | State/user cũ có thể giữ lại sau route change nếu không reset |
| Route/feature provider | Theo route/feature injector | Rời route hủy bridge và active subscriptions thuộc owner |
| Component provider | Theo component instance | Nhiều component sẽ có các store độc lập nếu mỗi component cung cấp một instance |
| Shared root NgRx Store | Global feature state theo cấu hình | Không tự trở thành local component state chỉ vì dùng `selectSignal` |

Nếu một `BehaviorSubject` cũ được share ở root và một Signal store mới vô tình được provide tại **mỗi card**, UI có thể hiển thị các bộ lọc khác nhau; đó là migration bug dù type API đúng.

### 20.3. Teardown test cho bridge

```ts
import { Injectable, inject, InjectionToken } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';
import { TestBed } from '@angular/core/testing';

it('destroy injector hủy subscription của toSignal bridge',
  () => {
    let subscribed = 0;
    let released = 0;

    const state$ = new Observable<FiltersState>(observer => {
      subscribed++;
      observer.next({ ...INITIAL_FILTERS });

      return () => {
        released++;
      };
    });

    // Ví dụ một owner test riêng, không dùng
    // LegacyFiltersStore từ fixture khác.
    const TOKEN = new InjectionToken<
      Observable<FiltersState>
    >('TEST_SYNC_STATE');

    @Injectable()
    class TestBridge {
      private readonly source$ = inject(TOKEN);

      readonly state = toSignal(this.source$, {
        requireSync: true,
      });
    }

    TestBed.configureTestingModule({
      providers: [
        TestBridge,
        { provide: TOKEN, useValue: state$ },
      ],
    });

    const bridge = TestBed.inject(TestBridge);
    expect(bridge.state()).toEqual(INITIAL_FILTERS);
    expect(subscribed).toBe(1);
    expect(released).toBe(0);

    TestBed.resetTestingModule();

    expect(released).toBe(1);
  },
);
```

Đoạn test không truy cập HTTP; nó chỉ kiểm tra một active Observable subscription được dọn theo injector destroy. Việc cung cấp `TestBridge` ở TestBed injector giúp `toSignal` có owner rõ ràng.

### 20.4. Complete/error behavior của nguồn cũ trong bridge

Nếu nguồn `BehaviorSubject` hoàn tất **sau khi** bridge đã subscribe, Signal thường giữ giá trị đã nhận, vì Signal không có complete notification của riêng nó. Nếu nguồn error mà không có `catchError`, đọc Signal có thể ném lỗi. Nếu nguồn complete **trước khi** tạo `toSignal(..., {requireSync:true})` và không phát current value lúc subscribe, invariant requireSync có thể bị vi phạm.

Vì vậy nếu service cũ có `complete()/error()` theo session/route, hãy test các transitions ở ranh giới lifetime; không áp dụng pha 1 như một chuyển đổi mechanical nếu lifecycle không giống giả định hot BehaviorSubject luôn hoạt động.

## 21. NgRx Store, SignalStore và Signals: không tạo duplicate owners

Bài học nhắc đến NgRx vì một ứng dụng lớn có thể không chỉ dùng một local BehaviorSubject. Migration phải phân biệt **dịch vụ tự quản lý state** và **state đang thuộc NgRx**.

### 21.1. Khi Store đã là owner

Nếu NgRx Store giữ state của feature, consumer thường dùng:

```ts
// Existing observable selector:
readonly filters$ = this.store.select(selectFilters);

// New Signal read API (nếu feature hỗ trợ):
readonly filters = this.store.selectSignal(selectFilters);
```

Cả hai là **read interfaces** từ cùng một NgRx Store. Không tạo thêm một `BehaviorSubject` và một writable Signal để mirror selector result, rồi cho hai nơi ghi state độc lập. Writes vẫn là actions/reducer, async side effects vẫn ở Effects.

### 21.2. NgRx SignalStore ở local/feature scope

Một feature có thể chọn NgRx SignalStore để tổ chức state, `withComputed` và `withMethods` khi mức độ phức tạp hợp lý. Đó là một **quyết định về owner/architecture** lớn hơn việc đổi `BehaviorSubject` sang Angular `signal`. Nên test:

- Provider scope của SignalStore.
- State update methods và computed consistency.
- HTTP `rxMethod`/cancellation/error semantics.
- Entity identity và immutable updates nếu có `withEntities`.
- Không có một facade BehaviorSubject thứ hai giữ writable state riêng.

Không lấy việc SignalStore có tên “Store” làm lý do mặc định chuyển mọi local state vào global NgRx Store.

### 21.3. Phân định global, feature và component state

| State | Owner thường hợp lý | Điểm kiểm tra |
| --- | --- | --- |
| User session/permissions | Auth owner/global store | Reset/scope isolation, backend authorization |
| Danh sách entities dùng nhiều screens | Feature/global Store | Cache invalidation, IDs, stale outcomes |
| Filter của một route | Route-scoped Signal service/SignalStore hoặc URL state | Rời route có cần reset/replay không |
| Tab/accordion đang mở | Component Signal | Không chia sẻ rộng ngoài ý muốn |
| Mỗi click tạo hợp đồng | Event/NgRx action stream | Không mất hai events trùng payload |
| Đang tải GET theo query hiện tại | VM/Effect/async owner | Hủy response cũ, lỗi/retry và loading state |

### 21.4. Không biến `computed` thành Effect

`computed` dùng để **tính giá trị** từ dependencies. Gọi HTTP hoặc dispatch NgRx action bên trong computed tạo side effects khi được đọc và phụ thuộc memoization; rất khó kiểm soát lifecycle. Giữ command handler, Effect, `rxMethod` hoặc RxJS pipeline làm chủ side effect; Signal cung cấp current UI state.

## 22. Đo hiệu năng sau migration mà vẫn bảo đảm correctness

Signals có thể giúp Angular theo dõi dependencies của template và tạo derived state gọn hơn, nhưng **không tự bảo đảm hiệu năng tốt hơn**. Một service cũ kết hợp `distinctUntilChanged`/`shareReplay` đã tối ưu tốt có thể không có bottleneck đáng kể.

### 22.1. Trước/sau cần đo gì?

| Metric | Vì sao cần | Không thể tự kết luận |
| --- | --- | --- |
| Số HTTP requests theo một lần đổi query | Migration có mở request dư không | UI đúng hoàn toàn |
| Số subscriptions còn active | Lifetime/teardown có thay đổi không | Server đã hủy tác vụ |
| Số consumers dùng computed vs stream | Adoption progress | Runtime nhanh hơn |
| Số lần view/`ngDoCheck` ở subtree | Notification/OnPush behavior | FPS hoặc paint count |
| Computed recomputation count | Derived calculation có bị lặp không | Tổng browser latency |
| DOM correctness khi stale result | Chống race | Network cancellation đã đúng |
| Angular DevTools Profiler | Change detection cost có bối cảnh | Backend latency |
| Chrome Performance, p95 interaction latency | Cảm nhận và scripting/rendering | Lợi ích hoàn toàn do Signals |

### 22.2. Không tạo “tăng hiệu năng” giả bằng cách bỏ event

Nếu code cũ xử lý 100 events và code Signal mới chỉ xử lý state cuối, số HTTP requests/số callbacks có thể giảm mạnh. Nhưng nếu requirement là **ghi đủ 100 commands**, đó là một bug, không phải tối ưu. Hãy xác minh **nghĩa vụ nghiệp vụ** trước khi đánh giá throughput.

### 22.3. Không so sánh dữ liệu không tương đương

Giữ browser, build mode, route, dataset, trạng thái cache và mạng giống nhau khi đo. Đặc biệt, nếu một pipeline mới có coalescing, đo cả thời gian phản hồi và sự khác biệt về số commands thực sự xử lý; không chỉ ghi “ít emissions hơn”.

### 22.4. Khi migration không đem lại lợi ích, không nhất thiết phải tiến thêm

Nếu BehaviorSubject service có contract tốt, phạm vi nhỏ và không có subscription leak, giữ nó có thể ít rủi ro hơn việc đổi một loạt adapters. Signals có thể bắt đầu ở UI/read model, còn HTTP/effects tiếp tục dùng RxJS. Kiến trúc hướng đến **tính đúng, quyền sở hữu rõ và khả năng kiểm thử**, không phải xóa tên RxJS khỏi codebase.

## 23. Kế hoạch migration từng bước, có tiêu chí chấp nhận và rollback

Một lộ trình an toàn nên giúp nhóm có thể **dừng ở bất cứ pha nào** mà hệ thống vẫn chạy đúng, thay vì một pull request thay toàn bộ BehaviorSubject bằng Signals.

### 23.1. Bước 0 – Chốt hợp đồng trước khi đổi implementation

Ghi lại cho mỗi consumer:

- Đường đọc: snapshot đồng bộ, Observable, AsyncPipe, derived selector, event callback.
- Giá trị initial: có/không, cần đồng bộ hay cho phép pending.
- Số lượng emissions có ý nghĩa: mọi `next` hay chỉ current state.
- Dữ liệu trùng: có bắt buộc phát lại hay không.
- Terminal behavior: consumer có bắt `complete/error` không.
- Lifetime: root, feature, route hoặc component.
- HTTP side effects: có phụ thuộc từng emission hoặc operator nào.
- Quy tắc scope: query, workspace, session, requestId.
- Test hiện tại: unit/DOM/integration có kiểm chứng những điểm ấy chưa.

**Output của bước 0:** bảng contract và một bộ regression tests cho service cũ, không chỉ danh sách nơi cần sửa import.

### 23.2. Bước 1 – Khóa quyền ghi vào state owner

Nếu code cũ expose `BehaviorSubject` công khai:

```ts
// Anti-pattern:
readonly stateSubject = new BehaviorSubject(INITIAL_FILTERS);

// Component bất kỳ có thể:
service.stateSubject.next(newState);
```

Đổi sang:

```ts
private readonly subject =
  new BehaviorSubject<FiltersState>(INITIAL_FILTERS);

readonly state$ = this.subject.asObservable();

setQuery(query: string): void {
  this.subject.next({
    ...this.subject.getValue(),
    query: query.trim(),
    selectedId: null,
  });
}
```

Đây là refactor **quyền sở hữu**, chưa phải migration Signals. Test rằng các consumers dùng methods công khai; không giữ bất kỳ caller nào còn `.next` trực tiếp. Nếu quyền ghi rải khắp feature, migration ngay sang Signal chỉ làm vấn đề owner phức tạp hơn.

### 23.3. Bước 2 – Thêm Signal read API không phá Observable cũ

- Cung cấp `FiltersSignalsFacade` bằng `toSignal(legacy.state$, {requireSync:true})`.
- Chuyển các OnPush templates và những readers chỉ cần snapshot sang `state()`/`computed`.
- Giữ `legacy.state$` và `snapshot` cho consumers còn cần Observable/synchronous replay.
- Test đọc cả hai APIs sau cùng một command.
- Không tạo `toSignal` lặp đi lặp lại trong template hoặc getters.

**Go/No-go:** state parity, OnPush rendering, provider scope và request counts đều đúng. Nếu bridge không có sync initial value, điều tra nguồn thực tế và dừng `requireSync`; không ép test bằng cách tự `next` trong constructor.

### 23.4. Bước 3 – Chuyển từng consumer sang contract đúng

Ví dụ:

| Consumer cũ | Chuyển đổi có thể chấp nhận | Phải kiểm tra |
| --- | --- | --- |
| Template `state$ | async` | `facade.state()` hoặc computed | OnPush/DOM sau command |
| `state$.pipe(map(s=>s.query))` để hiển thị | `facade.query()` | Derived value đúng |
| `state$.subscribe(s=>this.query=s.query)` | Đọc Signal trực tiếp | Bỏ manual subscription đúng |
| `combineLatest([state$,items$])` | Giữ RxJS nếu async combine còn cần, hoặc Signal computed khi sources đã là Signals | Ordering, initial value, stale data |
| `state$.pipe(skip(1))` cho analytics | Command event stream rõ | Không mất mọi events cần ghi |
| `state$.pipe(switchMap(search))` | Giữ ở RxJS boundary hoặc thay Signal→Observable nếu chấp nhận stabilization | HTTP count, cancellation, retry |
| `getValue()` trong command handler | `state()` | Đồng bộ/atomic snapshot |
| `complete` khi logout | Reset/scope/teardown contract riêng | Không giữ dữ liệu sai session |

### 23.5. Bước 4 – Chuyển owner khi không còn breaking consumers

- Đưa `SignalFiltersStore` vào cùng scope mà owner cũ đảm nhiệm.
- Chuyển public facade methods sang writable Signal methods; **một** owner duy nhất.
- Nếu vẫn cần RxJS cho state, cung cấp adapter có tên/contract rõ `snapshots$`.
- Không tự quảng cáo `snapshots$` tương đương `BehaviorSubject.state$` về timing/emissions.
- Giữ async workflows và event channels độc lập.
- Test state parity, latest-only search, error/reset, workspace đổi và route teardown.

### 23.6. Bước 5 – Release theo feature và giám sát

Tùy kiến trúc, có thể dùng feature flag/route-level provider để rollout theo cohort. **Không cấp hai stores cùng ghi vào một feature** chỉ để bật/tắt flag trong cùng phiên; chọn một implementation tại owner boundary. Ghi lại:

- Tần suất lỗi UI stale, duplicate HTTP và subscription leak.
- Số lần dispatch/command bị mất so với baseline nếu có event contract.
- Hiệu năng và responsiveness theo workload thực tế.
- Những consumers còn dùng adapter cũ.
- Điều kiện rollback nếu mismatch về scope, permission, network count hoặc data correctness.

### 23.7. Rollback cũng phải có kế hoạch

Rollback an toàn là quay về **owner cũ có contract tests** qua một boundary rõ, không đồng thời cho old/new stores cùng nhận writes. Nếu dữ liệu đã đổi format hoặc có cache local, cần chuyển đổi/clear cache có kiểm soát. Một migration không có rollback path đối với state quan trọng có thể tăng rủi ro vận hành.

## 24. Ma trận regression: không kiểm tra mỗi giá trị cuối

Chia test thành các lớp rõ ràng để khi lỗi có thể biết hỏng ở contract nào.

### 24.1. Ma trận cho BehaviorSubject baseline, pha 1, pha 2

| Hợp đồng | Legacy | Pha 1 (`toSignal` bridge) | Pha 2 (`Signal` owner) |
| --- | --- | --- | --- |
| Initial snapshot đồng bộ | Bắt buộc | Bắt buộc với `requireSync` hợp lệ | Bắt buộc với `state()` |
| Query trim/reset | Có | Phải giống | Phải giống |
| Workspace đổi reset selection | Có | Phải giống | Phải giống |
| Observer cũ subscribe nhận current sync | Có | **Giữ nguyên** ở `legacy.state$` | Không hứa với `toObservable` adapter |
| Mỗi `next` (dù trùng) tạo emission | Có | **Giữ nguyên** ở `legacy.state$` | Không hứa |
| `computed` state hiện tại đúng | N/A | Có | Có |
| OnPush template cập nhật | Via AsyncPipe/legacy | Via Signal bridge | Via Signal store |
| HTTP search A→B cancellation | Theo workflow cũ | Không được thay | Phải test lại nếu driver đổi |
| Error A không giết workflow B | Theo contract cũ | Không được thay | Phải test lại |
| Terminal complete/error | Nếu consumers có dùng | Legacy API còn giữ | Thiết kế lại explicitly |
| Teardown theo injector | Cần theo owner | `toSignal` cleanup | Signal/Rx adapters cleanup |
| Duplicate HTTP subscriptions | Phải không tăng bất ngờ | Bridge BS hot không mở HTTP thêm | Phải test owner mới |

### 24.2. Kiểm tra cùng một hành động ở nhiều tầng

Một ca **đổi workspace W1 → W2** có thể cần:

1. **State unit test:** `workspaceId==='W2'`, query/selection reset.
2. **Facade API test:** old/new read APIs (nếu cùng tồn tại) cho snapshot tương ứng.
3. **Async pipeline test:** GET W1 bị hủy hoặc stale outcome bị guard; GET W2 chỉ mở theo policy.
4. **Component test:** W1 không còn hiện như dữ liệu W2.
5. **Backend integration:** quyền dữ liệu W2 được kiểm tra ở server.

**Không suy** một state unit test bảo đảm server không trả dữ liệu trái quyền. Cũng không suy HTTP `cancelled` có nghĩa server chưa xử lý request.

### 24.3. Kiểm thử event conservation

Với mọi consumer có yêu cầu xử lý mỗi command:

```ts
import { Subject } from 'rxjs';

it('event channel giữ hai lần cùng payload', () => {
  const events$ = new Subject<string>();
  const handled: string[] = [];

  const sub = events$.subscribe(id => handled.push(id));

  events$.next('CONTRACT-001');
  events$.next('CONTRACT-001');

  expect(handled).toEqual([
    'CONTRACT-001',
    'CONTRACT-001',
  ]);

  sub.unsubscribe();
});
```

Nếu một refactor thay event channel bằng Signal current value, test này phải được chuyển sang contract tương đương cho **command handler mới**; không thay assertion thành “Signal có giá trị cuối đúng” rồi coi như đã bảo toàn hai commands.

### 24.4. Test async scheduling khác state unit test

Một bộ test có thể xác nhận `SignalFiltersStore.state().query` thay ngay sau `setQuery`. Nhưng adapter `toObservable` và HTTP pipeline có thể xử lý update ở lượt Angular effect tiếp theo. Vì vậy:

- Test state snapshot **đồng bộ** khi đó là contract.
- Test Observable/HTTP **sau stabilization**, hoặc qua fake TestScheduler/controlled sources.
- Test teardown theo owner và đếm request/subscription.
- Không gọi `fixture.detectChanges` như một “bộ sửa lỗi mọi scheduling” trước khi kiểm tra contract tự chạy.

## 25. Những anti-pattern khi chuyển BehaviorSubject sang Signals

| Anti-pattern | Điều có thể hỏng | Hướng sửa |
| --- | --- | --- |
| Find/replace `BehaviorSubject` → `signal` | Thay cả event, error, completion, timing | Inventory consumers/contract trước |
| Nghĩ Signal “phát một event cho mỗi `set`” | Có thể mất commands lặp | Giữ `Subject`/NgRx actions |
| Nghĩ `toObservable` luôn replay sync như BS | Consumer `take(1)`/init có thể thay timing | Dùng `state()` hoặc giữ legacy owner |
| Dùng `requireSync` với HTTP lạnh | Nguồn không emit lúc subscribe | `initialValue` và state union |
| Tạo `toSignal` trong computed/getter | Tạo subscriptions/side effects mới | Tạo một lần trong DI owner |
| Hai writable stores cùng giữ state | Divergence, race | Một source of truth |
| Dùng `effect` để copy Signal sang writable khác | Async timing/loops | Readonly/computed/adapter |
| Cho component gọi `.next` hoặc `.set` trực tiếp | Ghi state phân tán, thiếu invariants | Methods/commands qua owner |
| Mutate object rồi `signal.set(sameRef)` | Equality không notify, computed stale | Immutable updates |
| Copy tất cả objects mỗi lần để “force” OnPush | Tốn check, mất memoization | Chỉ clone items đổi |
| Bỏ `distinctUntilChanged`/semantic key | HTTP thừa khi local filter thay | Key projection + distinct |
| Dùng `toObservable` để gửi từng keystroke bắt buộc log | Coalescing có thể mất bước trung gian | Event channel riêng |
| Chuyển `concatMap` queue sang `computed` | Không còn thứ tự xử lý commands | RxJS/NgRx Effect |
| Chuyển POST vào `switchMap` mà không xét backend | Unsub không rollback | Idempotency/transaction contract |
| Bỏ `catchError` vì Signal không có error channel | Error khi đọc Signal hoặc workflow chết | Async union state/error handling |
| Quên logout/session reset | Lộ stale dữ liệu workspace/phiên | Scope key/reset/cancel/cache |
| Move service root→component vô tình | Nhiều stores độc lập, mất shared state | Giữ provider scope |
| Move component→root vô tình | State bị share sai user/route | Scope/lifecycle tests |
| Đo ít emissions rồi kết luận nhanh hơn | Có thể mất business events | Assert event conservation |
| Coi `asReadonly()` là deep immutable | Callers vẫn có thể mutate nested object | Readonly DTO + immutable policy |
| Chỉ test final state bằng `toEqual` | Mất semantics timing/emission | Contract tests riêng |
| Gán `state$ = toObservable(signal)` nhưng hứa API cũ không đổi | Breaking change âm thầm | Đặt tên/contract adapter mới |
| Thêm Subject mirror không có kiểm thử reentrancy | Ordering sai, duplicate emissions | Giữ owner cũ hoặc test adapter nghiêm |
| Chuyển AsyncPipe sang Signal rồi subscribe HTTP hai lần | Duplicate network requests | Một request owner/shared cache |
| Đặt HTTP trong `computed` | Side effect theo lúc đọc/recompute | Service/Effect/`rxMethod` riêng |
| Không có rollback khi release | Khó khôi phục data contract | Phased flag/owner boundary |
| Chỉ xem UI hiển thị đúng | Request dư, leak, auth sai có thể ẩn | Unit+integration+backend tests |

### 25.1. Anti-pattern nguy hiểm: Signal đại diện lệnh lưu

Ví dụ một button gọi `saveCommand.set({id:'A'})` hai lần liền; UI chỉ cần current saved state nhưng backend lại cần **hai intents** hoặc tối thiểu một idempotent retry. Nếu code cũ dùng Subject với `concatMap`, thay bằng `effect` nghe Signal có thể làm mất occurrence hoặc đổi thứ tự. Cách đúng là giữ command channel và dùng Signal cho `saving/status/error`.

### 25.2. Anti-pattern nguy hiểm: di trú bên đọc mà quên source lạnh

`BehaviorSubject` là hot state source, nhưng một `HttpClient.get` thường là cold Observable. Mỗi lần tạo `toSignal(http$)` ở nhiều components có thể tạo nhiều HTTP subscriptions. Khi muốn chia sẻ remote cache, cần một owner phù hợp hoặc NgRx state/cache, không phải dựa vào việc có từ “Signal” để suy network chỉ gọi một lần.

### 25.3. Anti-pattern nguy hiểm: cùng query nhưng khác request session

Hai requests đều có `query='camera'` nhưng có thể thuộc workspace/session khác hoặc yêu cầu khác generation. Một adapter so sánh chỉ query có thể chấp nhận stale data. Test phải dùng scope và correlation ID phù hợp; backend vẫn là nơi thực thi authorization.

## 26. Bài thực hành: quyết định nên di trú hay giữ RxJS

Sử dụng **chính các dữ kiện giả định** ở mục 5 và hai implementations ở mục 6/13. Mỗi case độc lập, không cộng dồn emissions của test khác.

### 26.1. Dữ kiện cho bài tập

- Trạng thái ban đầu: workspace W1, `query=''`, `onlyAvailable=false`, `selectedId=null`.
- Thiết bị CAM-A: W1, còn hàng; LENS-B: W1, đã thuê.
- Có một legacy `BehaviorSubject<FiltersState>`, `state$`, `snapshot`.
- Có một Signal bridge chỉ đọc (`FiltersSignalsFacade`) và một implementation pha 2 (`SignalFiltersStore`), **không dùng đồng thời như hai owners trong sản phẩm**.
- Các hành động cần đánh giá: `setQuery('camera')`, `setAvailableOnly(true)`, `selectItem('CAM-A')`, `changeWorkspace('W2')` và `reset()`.
- Số lần gọi command là dữ kiện có nghĩa riêng với event channel; không tự cộng dồn requests của các kịch bản.

### 26.2. Phân loại 12 consumers

| ID | Consumer hiện tại | Câu hỏi người học cần trả lời |
| --- | --- | --- |
| C1 | Template hiển thị `query` hiện hành bằng AsyncPipe | Có thể đọc Signal trực tiếp không? |
| C2 | Derived counter của `onlyAvailable` và query | Có nên dùng computed? |
| C3 | Guard đọc `snapshot.workspaceId` đồng bộ | Có thể đổi sang `state().workspaceId`? |
| C4 | Component mới subscribe `state$` và yêu cầu callback đồng bộ trong `subscribe()` | `toObservable` thay trực tiếp được không? |
| C5 | Telemetry ghi nhận **mọi** `next`, kể cả hai query giống nhau | Có được chuyển sang `effect` nghe Signal? |
| C6 | HTTP search latest-only dựa trên workspace/query | Dùng Signal với RxJS bridge khi nào hợp lý? |
| C7 | Queue lưu mọi thao tác chỉnh sửa qua `concatMap` | Có nên đổi sang computed không? |
| C8 | Component route-local cần state tự reset khi rời route | Provider scope phải ra sao? |
| C9 | Dashboard root phải chia sẻ bộ lọc giữa routes | Scope component được không? |
| C10 | Consumer dùng `skip(1)` và `pairwise` để phát lệnh | Hợp đồng nào có thể bị đổi? |
| C11 | Consumer đợi `complete` để kết thúc job | Signal thay được mà không đổi protocol không? |
| C12 | Danh sách nhận kết quả GET từ W1, user chuyển W2 trước khi response | Migration state thôi đã đủ an toàn chưa? |

### 26.3. Bài thực hành theo pha

**Pha baseline:**

1. Viết tests cho `LegacyFiltersStore`: initial sync snapshot, synchronous subscribe replay, hai `next` cùng query, workspace reset.
2. Xác nhận `state$` chỉ là readonly Observable, không expose `subject.next` cho component.
3. Xác định consumer nào phụ thuộc complete/error của source.

**Pha bridge:**

4. Tạo `FiltersSignalsFacade` với `toSignal(requireSync:true)`, không tạo writable Signal mirror.
5. Viết test một command từ legacy store cập nhật `facade.query()` ngay sau khi gọi method.
6. Viết test state$ cũ vẫn phát ba notifications: initial, `camera`, `camera`.
7. Tạo OnPush component đọc Signal, test DOM sau `whenStable()` và event reset.
8. Thay nguồn BehaviorSubject bằng một cold async Observable chưa emit; giải thích vì sao `requireSync` không còn đúng.

**Pha Signal owner:**

9. Tạo `SignalFiltersStore` với private writable, public readonly và computed.
10. Viết tests initial/trim/reset/workspace và immutable references.
11. Thêm `FiltersRxAdapter.snapshots$` rồi viết test latest value **sau stabilization**, không hardcode mọi emissions.
12. Cho ba lệnh query `'c'→'ca'→'camera'` trong cùng turn. Nêu vì sao adapter có thể không phát đủ ba.
13. Viết một event channel giữ hai lần save cùng payload và test đúng hai occurrences.
14. Nếu feature còn consumer C4/C5/C10/C11 chưa sửa, quyết định **Go/No-go** cho pha 2.

**Async và lifecycle:**

15. Dùng `SearchResultVm` để test A pending→B→A cancelled theo stabilization.
16. Test A error rồi B success, không làm stream chết.
17. Test chỉ thay `onlyAvailable` không mở GET mới.
18. Test đổi W1→W2 làm reset query/selection và hủy W1 GET.
19. Trình bày cách xử lý ABA `A→B→A` nếu mọi command đều phải có requestId.
20. Viết provider-scope/teardown test để không giữ state W1 sang phiên W2.
21. Đề xuất rollback path khi adapter mới làm mất sync emissions của một consumer legacy.

### 26.4. Bài mẫu: consumer vẫn đòi phát mỗi lần `next`

```ts
it('legacy contract phát lặp cùng một query', () => {
  const legacy = new LegacyFiltersStore();
  const seen: string[] = [];

  const sub = legacy.state$.subscribe(s => {
    seen.push(s.query);
  });

  legacy.setQuery('camera');
  legacy.setQuery('camera');

  expect(seen).toEqual(['', 'camera', 'camera']);

  sub.unsubscribe();
});
```

**Đánh giá:** nếu consumer này là telemetry cần lưu mọi lần người dùng ra lệnh, không thay `state$` của nó bằng `toObservable(signal)` một cách âm thầm. Có thể viết lại consumer để lắng nghe command events, sau đó di trú state owner khi không còn contract phát-lặp.

### 26.5. Bài mẫu: Signal owner vẫn giữ state semantics

```ts
it('signal giữ state hiện hành và reset workspace', () => {
  const store = new SignalFiltersStore();

  store.setQuery(' camera ');
  store.selectItem('CAM-A');

  expect(store.state().query).toBe('camera');
  expect(store.state().selectedId).toBe('CAM-A');

  store.changeWorkspace('W2');

  expect(store.state()).toEqual({
    workspaceId: 'W2',
    query: '',
    onlyAvailable: false,
    selectedId: null,
  });
});
```

Điểm test ở đây là snapshot/transition đúng, không phải Observable subscription semantics. Nếu người học chỉ chạy bài mẫu 26.5 mà không có baseline test 26.4, họ chưa xác minh **hợp đồng cũ có được giữ hay đã đổi có chủ ý**.

## 27. Đáp án tự đối chiếu và quyết định kiến trúc

### 27.1. Phân loại consumers C1–C12

| Consumer | Hướng xử lý hợp lý | Điều kiện chấp nhận |
| --- | --- | --- |
| C1 – Template chỉ đọc query | `facade.query()` hoặc `store.query()` | DOM/OnPush phản ánh state mới |
| C2 – Counter derived | `computed` | Đúng giá trị, không có side effect |
| C3 – Snapshot sync | `store.state().workspaceId` | Method/read đồng bộ, đúng scope |
| C4 – Subscribe phải nhận snapshot sync | **Giữ BehaviorSubject ở pha 1** hoặc đổi contract | `toObservable` không được hứa timing cũ |
| C5 – Telemetry mọi `next` | **Event stream riêng** | Hai commands giống nhau vẫn có hai records |
| C6 – GET latest-only | RxJS `switchMap` với Signal state input nếu chấp nhận stabilization | Cancellation, key guard và error tested |
| C7 – Queue mọi edit | Giữ `concatMap`/command queue | Không bỏ lệnh, giữ thứ tự |
| C8 – Route-local state | Route/component provider phù hợp | Teardown/reset khi rời scope |
| C9 – Shared dashboard state | Root/feature state owner | Không có nhiều owner khác nhau |
| C10 – `skip(1)/pairwise` phát command | Đổi sang event contract rõ trước | Không suy event từ số lần state emit |
| C11 – Await `complete` | **Không thay mechanical** | Thiết kế outcome/terminal protocol |
| C12 – W1 response sau W2 | RxJS cancellation + scope/request guard | Không render sai workspace |

### 27.2. Kết luận Go/No-go cho pha 2

Nếu C4, C5, C10 hoặc C11 vẫn cần hành vi cũ mà chưa được thay contract:

**No-go cho việc thay `LegacyFiltersStore.state$` trực tiếp bằng `toObservable(Signal)`**. Pha 1 vẫn có thể được triển khai: old consumers tiếp tục dùng BehaviorSubject, new consumers dùng Signal bridge. Chỉ chuyển owner sang Signal sau khi các breaking contracts đã được giải quyết và có regression tests.

### 27.3. Dự đoán một timeline

Cho ba thao tác đồng bộ:

```text
T0: query = ""
T1: setQuery("c")
T2: setQuery("ca")
T3: setQuery("camera")
T4: Angular effect/stabilization xử lý current state
```

- Legacy BehaviorSubject đang mở có thể phát `""` (khi subscribe), rồi `"c"`, `"ca"`, `"camera"` đồng bộ tương ứng từng `next`.
- `SignalFiltersStore.state().query` sẽ đọc `"camera"` ngay sau T3.
- `toObservable(store.state)` có thể chỉ phản ánh `"camera"` ở lượt effect tại T4, không phát mọi giá trị trung gian.
- Nếu chức năng chỉ cần search query cuối, đó có thể là contract hợp lý.
- Nếu chức năng cần telemetry mỗi thay đổi, current state không đủ; giữ event source.

### 27.4. Trả lời về error/complete

Không dùng một writable Signal để thay thế trực tiếp `BehaviorSubject.complete()/error()`. Nếu business muốn biểu diễn “đã hoàn tất” hoặc “thất bại”, dùng state union như `{tag:'completed'}`/`{tag:'failure'}`, hoặc một event/Observable riêng theo contract. Nếu source lỗi từ HTTP được đưa qua `toSignal`, xử lý `catchError` thành trạng thái có nghĩa trước khi template đọc.

### 27.5. Trả lời về ABA và data isolation

Khi có `A→B→A`, query string cuối là A nhưng không chứng minh một response của request A trước còn phù hợp. Nếu business yêu cầu mỗi intent mở request mới, phải có requestId/generation hoặc một command stream không coalesce; response chỉ được commit khi ID và workspace/session scope còn đúng. Backend vẫn phải thực thi quyền đọc/ghi với từng request.

### 27.6. Trả lời về rollback

Rollback nên đổi lại **một owner tại boundary** có regression tests, ví dụ giữ BehaviorSubject implementation khi một consumer cũ còn đồng bộ, chứ không bật cả writable BehaviorSubject và writable Signal rồi phát writes cho cả hai một cách không kiểm soát. Kế hoạch phải nêu cách reset cache/scope và tránh người dùng thấy state của phiên trước.

## 28. Checklist migration BehaviorSubject → Signals

### 28.1. Trước khi thay implementation

- [ ] Đã xác định BehaviorSubject đang giữ **state** hay đang bị dùng như **event channel**.
- [ ] Có inventory tất cả consumers và quyền ghi `next`.
- [ ] Biết consumers nào đọc `getValue()`/`value` đồng bộ.
- [ ] Biết consumers nào yêu cầu initial emission đồng bộ lúc subscribe.
- [ ] Biết consumers nào yêu cầu mọi `next`, kể cả giá trị giống nhau.
- [ ] Biết ai dùng `skip(1)`, `take(1)`, `firstValueFrom`, `pairwise` hoặc `distinctUntilChanged`.
- [ ] Biết ai phụ thuộc `complete/error`.
- [ ] Biết async workflows nào dùng `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap`.
- [ ] State owner/root/route/component lifetime đã rõ.
- [ ] Có baseline contract tests cho value, timing, emission và teardown.
- [ ] Đã giới hạn quyền ghi state qua methods/action owner.

### 28.2. Trong pha 1

- [ ] `BehaviorSubject` vẫn là **source of truth duy nhất**.
- [ ] `toSignal` được tạo một lần trong injection context.
- [ ] `requireSync:true` chỉ dùng khi source thật phát đồng bộ lúc subscribe.
- [ ] Không tạo duplicate writable Signal để giữ cùng state.
- [ ] Old `state$`/`snapshot` tiếp tục có đúng hành vi đã công bố.
- [ ] New Signal/computed readers nhìn thấy command từ legacy.
- [ ] New OnPush templates hiển thị đúng sau Angular stability.
- [ ] Không tạo thêm HTTP subscriptions khi thêm Signal facade.
- [ ] Teardown của bridge và owner được kiểm tra.
- [ ] Đổi workspace/session không giữ selection hoặc cache sai.

### 28.3. Trước khi chuyển pha 2

- [ ] Các consumers còn cần sync replay/each-next đã chuyển contract hoặc được giữ ở owner cũ.
- [ ] Không có event nghiệp vụ nào vô tình đổi thành current state coalescing.
- [ ] Terminal error/complete semantics đã được thiết kế thành state/events tương ứng.
- [ ] Có quyết định rõ tên và semantics của Observable adapter từ Signal.
- [ ] Không quảng cáo `toObservable` là drop-in `BehaviorSubject`.
- [ ] Một provider scope duy nhất được chọn cho state owner mới.
- [ ] Public API là readonly Signal + command methods, không expose writable nội bộ.
- [ ] All state transitions dùng immutable updates.
- [ ] Derived values là `computed` thuần, không side effects.
- [ ] Regression test snapshot, scope và selection đã pass.

### 28.4. Sau chuyển pha 2

- [ ] Test latest Signal state trực tiếp ngay sau commands.
- [ ] Test Observable adapter sau stabilization, không hardcode số lượng emissions không được bảo đảm.
- [ ] Test HTTP A pending→B, cancellation theo policy và stale outcome guard.
- [ ] Test một request lỗi không làm workflow tiếp theo chết.
- [ ] Test reset/query rỗng không tạo GET thừa.
- [ ] Test local filter không tự mở request nếu không ảnh hưởng network key.
- [ ] Test ABA/generation khi mỗi intent cần identity riêng.
- [ ] Test destroy owner giải phóng subscriptions và không ghi state sai sau đó.
- [ ] Test NgRx Store/SignalStore không có duplicate writable state owners.
- [ ] Test backend authorization và idempotency ở cấp thích hợp.
- [ ] So sánh HTTP counts, memory/subscriptions và DOM correctness với baseline.
- [ ] Có rollback path, feature rollout policy và tiêu chí dừng.
- [ ] Khi lợi ích chưa rõ hoặc contract chưa tương thích, chấp nhận **giữ RxJS/BehaviorSubject đúng chỗ**.

## 29. Tổng kết: điều kiện quan trọng hơn cú pháp

| Nếu hệ thống cần… | Lựa chọn đầu tiên nên xem xét | Vì sao |
| --- | --- | --- |
| Chỉ current state/derived data | Signal + `computed` | Đọc đồng bộ, dependency rõ |
| Giữ legacy synchronous Observable contract | BehaviorSubject làm owner + `toSignal` bridge | Không phá consumer cũ |
| Observable của current Signal state | `toObservable` với contract mới được chấp nhận | Phục vụ RxJS composition, có stabilization |
| Ghi nhận mọi command kể cả trùng | `Subject`/NgRx actions | Không mất occurrence |
| Điều phối HTTP/latest-only | `switchMap` và request key | Cancellation + stale guard |
| Queue mọi tác vụ theo thứ tự | `concatMap` | Không làm mất command |
| Lỗi/đang tải/đã xong | Explicit state union | Signal không mang terminal protocol RxJS |
| Scope state theo route/session | Provider owner + reset/teardown | Không rò state sai phạm vi |
| Kiểm chứng migration | Contract tests + TestBed + HTTP fake | Không chỉ so giá trị cuối |
| Rollout an toàn | Pha 1→consumer audit→pha 2 có rollback | Tránh breaking changes ngầm |

**Ghi nhớ:** `BehaviorSubject` là một Observable hot có current value, emissions, subscriptions và terminal protocol; `Signal` là current reactive value với equality và dependency tracking. Chúng có phần giao nhưng **không phải hai cách viết của cùng một hợp đồng**. Hãy kiểm kê consumers trước, giữ BehaviorSubject làm owner khi còn yêu cầu phát đồng bộ/từng event, thêm `toSignal` cho UI/derived reads, rồi chuyển sang Signal làm owner **chỉ sau khi những contracts không tương thích đã được thay có chủ đích và được kiểm thử**. Với HTTP, cancellation, retry và command queues, tiếp tục dùng RxJS/NgRx ở ranh giới phù hợp. Thành công của migration là **đúng state, không mất sự kiện, đúng vòng đời, không sai scope và không tăng side effects**, không chỉ là việc xóa một import `BehaviorSubject`.
