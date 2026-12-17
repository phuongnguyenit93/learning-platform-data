# Đánh giá giữ nguyên hay di trú sang cách tổ chức Signals phù hợp dự án

Một ứng dụng Angular quản lý thiết bị cho thuê đã dùng **NgRx ComponentStore** nhiều năm. Màn hình tìm thiết bị hoạt động ổn định: bộ lọc nằm trong state của feature, một `vm$` kết hợp danh sách và trạng thái tải, `effect` dùng RxJS hủy GET cũ, còn `AsyncPipe` cập nhật giao diện `OnPush`. Khi đội phát triển muốn dùng Angular **Signals** và **NgRx SignalStore**, câu hỏi không nên là “API mới có ngắn hơn không?”, mà là:

**Nên giữ ComponentStore, chỉ chuyển cách đọc state của UI sang Signals, hay di trú cả chủ sở hữu state và luồng bất đồng bộ?**

Một lần chuyển đổi cú pháp có thể vô tình đổi những quy tắc sản phẩm đang dựa vào: một GET mới phải thay GET cũ; kết quả tenant trước không được xuất hiện sau khi đổi tài khoản; query hiển thị phải khớp với kết quả đã tải; nhiều component con phải dùng đúng một instance state; lỗi một HTTP không được làm chết những lần tìm kiếm sau. Vì vậy **di trú là một thay đổi kiến trúc có tiêu chí và kiểm thử hồi quy**, không chỉ thay `select` bằng `computed`.

Bài thuộc chương **NgRx ComponentStore** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx, kết hợp dữ liệu đồng bộ với bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử các chuyển đổi state. Trọng tâm trực tiếp là **đánh giá giữ nguyên hay di trú sang cách tổ chức Signals phù hợp dự án**. Không có yêu cầu chuyển toàn bộ ứng dụng sang một thư viện.

Những ID, số tiền, endpoint và thời điểm trong bài là **dữ liệu minh họa**, không phải dữ liệu nội bộ thật. Các ví dụ TypeScript giả định Angular standalone, `strict` và những API thích hợp của `@ngrx/component-store`, `@ngrx/signals`, RxJS; phiên bản thư viện cụ thể của dự án vẫn cần được kiểm tra trước khi áp dụng code.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **mô hình sở hữu state** và **cơ chế UI đọc state**.
2. Đánh giá ba phương án: **giữ ComponentStore**, **giữ store nhưng đổi adapter view sang Signals**, và **di trú feature sang SignalStore/Signals có chủ sở hữu rõ ràng**.
3. Xác định tác động của migration lên phạm vi Angular DI, vòng đời component/route, subscription và cache.
4. Phân biệt `Observable` (luồng sự kiện qua thời gian) với `Signal` (giá trị hiện hành và dẫn xuất đồng bộ).
5. Giữ nguyên contract về loading/error/empty, selected ID, lọc/sort, HTTP cancellation và kết quả lỗi thời.
6. Viết adapter `toSignal(vm$)` an toàn, tránh tạo subscription trong `computed`/getter.
7. Thiết kế một SignalStore tương đương bằng `withState`, `withComputed`, `withMethods`, `patchState` và `rxMethod`.
8. Phát hiện nguy cơ **hai nguồn sự thật** khi ComponentStore và SignalStore tạm cùng tồn tại.
9. Đo hiệu quả bằng test và dữ liệu thực tế thay vì dựa trên nhận xét “Signals luôn nhanh hơn”.
10. Lập kế hoạch di trú từng bước, tiêu chí hoàn tất và rollback nếu hành vi hoặc khả năng quan sát bị suy giảm.

## 2. Tách hai quyết định: state ở đâu, view đọc bằng gì?

Đây là sai lầm phổ biến nhất khi thảo luận migration: coi việc template muốn dùng Signals đồng nghĩa phải thay **toàn bộ store và Effect**.

```mermaid
flowchart LR
  A["ComponentStore sở hữu state"] --> B["selectors: Observable vm$"]
  B --> C["AsyncPipe / OnPush"]
  B --> D["toSignal(vm$) một lần"]
  D --> E["Signal computed / template"]
  F["SignalStore sở hữu state"] --> G["Signals + computed"]
  G --> E
  F --> H["rxMethod / RxJS HTTP"]
  A --> I["ComponentStore.effect / RxJS HTTP"]
```

Có **hai trục độc lập**:

| Trục | Câu hỏi chính | Ví dụ |
|---|---|---|
| **State ownership** | Ai giữ state nguồn, nhận lệnh, bảo đảm invariant? | `ComponentStore<State>`, service Signals, `signalStore(...)`, NgRx Store |
| **Read API / view binding** | Component/template đọc giá trị hiện hành qua đâu? | `vm$ | async`, `toSignal(vm$)`, `selectSignal(...)`, SignalStore signals |

Nếu yêu cầu chỉ là giảm số `async` pipe trong component mới, **không bắt buộc di trú state ownership**. Một adapter `toSignal` có thể đủ. Ngược lại, muốn thống nhất phương pháp cập nhật state giữa nhiều feature có thể là lý do đáng cân nhắc SignalStore, nhưng việc đó **không tự làm HTTP trở thành đồng bộ**.

### Những điều phải giữ nguyên dù chọn trục nào

- **Single source of truth:** dữ liệu gốc chỉ có một nơi được quyền cập nhật.
- **Lifecycle:** store được tạo/hủy ở scope DI phù hợp.
- **State transitions:** idle/loading/success/error và các trạng thái không hợp lệ được ngăn.
- **Concurrency:** request mới có được hủy request cũ hay không là quy tắc nghiệp vụ.
- **Session isolation:** đổi user/tenant phải reset/invalidate đúng lúc.
- **Testability:** logic dẫn xuất, I/O và DOM phải kiểm chứng độc lập được.

Thay thư viện mà mất một trong các hợp đồng ấy là **regression**, dù code nhìn ngắn hơn.

## 3. Bốn lựa chọn, không phải một cuộc thi giữa hai thư viện

| Cách tổ chức | Nguồn state | Cách cập nhật | Phù hợp điển hình |
|---|---|---|---|
| **ComponentStore hiện tại** | State trong một instance `ComponentStore` | `updater`, `effect`, `setState/patchState` | Feature đã ổn định, selectors/effects/test tốt |
| **ComponentStore + Signals tại view** | Vẫn là ComponentStore | Không đổi hoặc cải tiến nhỏ | Muốn dùng `computed` và template Signals nhưng chưa có lý do đổi owner |
| **Service/component Signals thuần** | `signal()` trong component/service | `set/update`, methods tự viết | State nhỏ, ranh giới đơn giản, ít quy tắc async |
| **NgRx SignalStore** | `withState` + DI instance | `patchState` qua `withMethods`, `rxMethod` | Feature có nhiều state/derived values/methods, cần chuẩn hóa kiến trúc Signals |

NgRx Store toàn cục cùng Actions/Reducers/Effects là **một phương án bổ sung** khi workflow phải được nhiều feature theo dõi, log/replay hoặc có cấu trúc action-centric đang hoạt động tốt. Không nên chuyển state global nhiều consumer vào nhiều local SignalStore chỉ vì nhóm muốn dùng Signals.

**Không có kết luận “ComponentStore cũ = sai, SignalStore mới = đúng”.** ComponentStore vẫn diễn đạt tự nhiên những workflow dựa trên RxJS và Observable; SignalStore giúp tổ chức Signals theo feature và dễ kết hợp giá trị dẫn xuất. Quyết định phụ thuộc bài toán, chứ không phải tuổi đời của API.

## 4. Khi nào **giữ nguyên ComponentStore**?

Giữ là một lựa chọn chủ động có cơ sở, không phải từ chối đổi mới. Các tín hiệu tốt để giữ:

1. Feature có **Observable pipeline rõ ràng**: `valueChanges`, `route.paramMap`, WebSocket, HTTP, cancel/retry/backpressure được tổ chức tốt.
2. Store có **updater thuần**, projector/selector dễ test, không rò subscription và ít lỗi do lifecycle.
3. Nhiều component con đã dùng `vm$` qua `AsyncPipe`; UI không có nhu cầu dẫn xuất Signal đặc biệt.
4. Dữ liệu nguồn và hợp đồng API đã ổn định, migration không đem lại lợi ích cụ thể cho user hoặc bảo trì.
5. Các test, debugging và conventions của team đang bao phủ trường hợp race/đổi phiên.
6. Phiên bản Angular/NgRx hiện tại hoặc lịch release không thuận lợi để đổi package/API.

Ví dụ: một màn hình lịch thuê đang sử dụng một EventSource dài hạn, `combineLatest`, `retry` và `takeUntilDestroyed` đúng nơi; chuyển toàn bộ sang Signals chỉ để đổi `async` pipe có thể tăng số adapter mà không giải quyết một vấn đề thực sự.

### Giữ không có nghĩa bỏ mặc nợ kỹ thuật

Ngay cả khi không di trú, vẫn nên sửa những vấn đề tồn tại: selector tạo object mới vô ích, `subscribe()` trong getter, effect bắt lỗi sai cấp, state bị nhân đôi, HTTP request cũ ghi dữ liệu mới hoặc store `providedIn:'root'` nhưng chứa thông tin tenant không được reset. **Sửa lỗi không đòi phải đổi thư viện**.

## 5. Khi nào chỉ chuyển **lớp hiển thị sang Signals**?

Phương án trung gian rất hữu ích khi state/effect đang đúng nhưng component mới muốn dùng:

- Signal inputs như `input.required<T>()`.
- `computed` cho một phép tính view cục bộ phụ thuộc cả state từ store lẫn state của component.
- Template gọi `vm()` thay vì dùng nhiều pipe.
- Một ranh giới Observable → Signal rõ ràng, có vòng đời.

Ví dụ, `vm$` đã phát `CatalogVm` đúng. Chỉ cần **một lần `toSignal`** trong component, không cần tạo SignalStore mới, không đổi nơi HTTP được gọi.

Ngược lại, nếu view vẫn chỉ cần `vm$ | async`, việc thêm `toSignal` **không tạo lợi ích mặc định**. Một chuyển đổi không cần thiết còn làm tăng nơi phải quan sát error, initial value và lifecycle.

## 6. Khi nào cân nhắc **di trú cả feature sang SignalStore**?

Di trú feature là ứng viên khi nhiều điều sau đúng:

- Các giá trị state nguồn chủ yếu được **đọc đồng bộ trong view**, và projectors có thể trở thành `computed` đơn giản.
- Team muốn một chuẩn `withState/withComputed/withMethods` để quản lý hàng chục feature tương tự.
- State được chia sẻ bởi vài component trong **cùng một route/feature**, có owner DI rõ.
- Methods chủ yếu là những chuyển đổi state đồng bộ hoặc workflow async có ranh giới xác định.
- ComponentStore hiện hữu có nhiều lớp adapter không cần thiết, và một bản prototype SignalStore chứng minh giảm complexity **mà không đổi contract**.
- Có thời gian và test đủ để chứng minh request cancellation, error handling, selector equality và reset scope vẫn đúng.

Di trú cũng có thể hợp lý khi **bắt đầu một feature mới** và team đã chuẩn hóa SignalStore. Nhưng với feature đang chạy production, một lời hứa “Signals nhanh hơn” không phải bằng chứng đủ: cần so sánh đúng use case, phiên bản framework và số subscription/render thực tế.

## 7. Bảng quyết định thực dụng

| Tình huống | Lựa chọn đầu tiên nên xem xét | Vì sao |
|---|---|---|
| Một tooltip chỉ mở/đóng | `signal(false)` cục bộ | Không cần abstraction cho một boolean |
| Trang có `vm$` tốt, chỉ một component muốn dùng `computed` | `toSignal(vm$)` | Đổi read API, giữ state owner |
| Feature RxJS phức tạp đã có test tốt | Giữ ComponentStore | Tránh migration rủi ro khi lợi ích chưa rõ |
| Một route mới có filters/results/summary cần cùng state | SignalStore tại shell | Chung owner, computed và methods rõ ràng |
| Hai bảng tìm kiếm độc lập trên cùng dashboard | Hai store instance hoặc local Signals | Không cho query của panel A ghi đè B |
| Nhiều route cùng dispatch nghiệp vụ theo action log | Giữ/cân nhắc NgRx Store + Effects | Cross-feature trace và event contract |
| Feature đang chứa cả form values, UI cache và HTTP response lặp nhau | Thiết kế lại owner trước | Đổi thư viện không chữa mô hình nguồn sự thật sai |
| Dữ liệu user/tenant sống qua logout | Xử lý scope/reset trước migration | Ranh giới quyền quan trọng hơn cú pháp |

Quyết định tốt không cần tính một “điểm số thần kỳ”, nhưng **nên có tiêu chí đo và điều kiện dừng**. Mục 23–26 cung cấp checklist đánh giá và kế hoạch migration cụ thể.

## 8. Tình huống xuyên suốt: tìm thiết bị theo thành phố

Ứng dụng đã có một route tìm thiết bị với input từ khóa, thành phố, bộ lọc `onlyAvailable`, nút tải lại và vùng chi tiết theo `selectedId`. Một HTTP GET lấy kết quả theo từ khóa/thành phố; bộ lọc available chạy cục bộ trên kết quả của query đó.

| ID | Thiết bị | Thành phố | Available | Giá VND/ngày |
|---|---|---|---|---:|
| `E-14` | Xe đạp địa hình | `HCM` | Có | 60.000 |
| `E-27` | Máy ảnh | `HN` | Có | 120.000 |
| `E-31` | Ống kính | `HCM` | Không | 45.000 |
| `E-42` | Máy khoan | `HCM` | Có | 85.000 |

Dataset là minh họa để tự kiểm tra phép lọc. Hai truy vấn **độc lập**:

- Truy vấn `cityId = HCM`, `onlyAvailable = true`, sắp giá tăng: nếu API trả đúng các thiết bị HCM trong bảng thì kết quả là **E-14 (60.000), E-42 (85.000)**, tổng **2**.
- Truy vấn `cityId = HN`, `onlyAvailable = true`: chỉ có **E-27 (120.000)**.

Không cộng hai kết quả thành một danh sách chung rồi gọi đó là response của một query. Nếu server chỉ trả trang đầu của một danh sách dài, `results.length` **không phải** tổng số thiết bị trên server.

### Các quy tắc phải bảo toàn

1. **Một query/route chỉ có một kết quả hiện hành**; reload mới thay GET cũ.
2. **Không hiển thị dữ liệu query trước như query mới** khi đang tải.
3. **Lỗi từng GET không kết thúc** khả năng thực hiện GET tiếp theo.
4. **Đổi tenant/user** làm vô hiệu request/cache cũ.
5. **Selected ID** được hiểu là lựa chọn từ tập `results` hiện hành; nếu ID không còn trong kết quả, VM trả `null` thay vì giữ object cũ.
6. Các component filters, list, summary thuộc một shell phải dùng **cùng owner state**; không tạo một owner mới trong mỗi child.

Tùy sản phẩm, có thể chọn UX giữ stale data và đánh dấu refreshing, nhưng đó là **một contract khác** cần migration và tests riêng. Bài này chọn cách clear data khi bắt đầu GET để tập trung so sánh kiến trúc.

## 9. Định nghĩa contract chung trước khi thử migration

Để so sánh công bằng, hai cách cài đặt phải **cùng nhận dữ liệu và cùng trả VM có nghĩa giống nhau**. Nếu bản SignalStore mới bỏ error state, thay cách tính số đếm hoặc không giữ selected ID đúng khi reload, ta đang **đổi yêu cầu sản phẩm**, không chỉ migration.

```ts
// equipment-search.models.ts
export interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly available: boolean;
  readonly pricePerDayVnd: number;
}

export interface SearchCriteria {
  readonly text: string;
  readonly cityId: string | null;
}

export type SearchErrorCode = 'NETWORK_OR_SERVER' | 'INVALID_RESPONSE';

export type SearchPhase =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly requestId: number }
  | { readonly kind: 'success'; readonly requestId: number }
  | {
      readonly kind: 'error';
      readonly requestId: number;
      readonly reason: SearchErrorCode;
    };

export interface EquipmentSearchState {
  readonly scopeEpoch: number;
  readonly sessionActive: boolean;
  readonly draft: SearchCriteria;
  readonly applied: SearchCriteria | null;
  readonly onlyAvailable: boolean;
  readonly items: readonly Equipment[];
  readonly selectedId: string | null;
  readonly phase: SearchPhase;
}

export const initialSearchState: EquipmentSearchState = {
  scopeEpoch: 0,
  sessionActive: false,
  draft: { text: '', cityId: null },
  applied: null,
  onlyAvailable: false,
  items: [],
  selectedId: null,
  phase: { kind: 'idle' },
};

export interface EquipmentSearchVm {
  readonly phase: SearchPhase;
  readonly draft: SearchCriteria;
  readonly applied: SearchCriteria | null;
  readonly rows: readonly Equipment[];
  readonly count: number;
  readonly selected: Equipment | null;
  readonly canSearch: boolean;
  readonly emptyReason: 'no-data' | 'no-available-matches' | null;
}
```

### Vì sao có cả `draft` và `applied`?

Người dùng có thể sửa từ khóa từ “xe” sang “máy” mà **chưa nhấn Tìm kiếm**. Nếu template hiển thị query mới bên cạnh kết quả query cũ, nó đang phát biểu sai. Hai giá trị có nghĩa khác:

- `draft` là điều kiện người dùng đang chỉnh sửa.
- `applied` là snapshot điều kiện đã thực sự gửi đến API cho request/kết quả hiện hành.

Trong ví dụ này, thay `draft` sẽ **hủy request đang chờ và trả VM về idle**, cho tới khi người dùng submit lại. Cách khác là giữ kết quả cũ với nhãn “kết quả theo applied query” cho tới lần submit mới; cả hai hợp lệ nếu UX tuyên bố rõ. Không được lẫn hai ý nghĩa chỉ để giảm một field.

### Union state thay cho các cờ dễ mâu thuẫn

Với `SearchPhase`, không thể có đồng thời `isLoading=true`, `isSuccess=true` và `error!=null` như khi giữ các boolean độc lập. `requestId` trong `loading` và kết quả giúp chặn request cũ. `scopeEpoch` bảo vệ dữ liệu khi session đổi; nó **không phải** kiểm tra phân quyền ở backend.

## 10. Tách projector thuần để dùng chung giữa hai phiên bản

Trước khi chạm vào ComponentStore, trích phép biến đổi đồng bộ thành hàm thuần:

```ts
// equipment-search.projectors.ts
export function normalizeCriteria(
  value: SearchCriteria,
): SearchCriteria {
  return {
    text: value.text.trim().toLocaleLowerCase('vi'),
    cityId: value.cityId?.trim() || null,
  };
}

export function sameCriteria(
  a: SearchCriteria,
  b: SearchCriteria,
): boolean {
  const left = normalizeCriteria(a);
  const right = normalizeCriteria(b);
  return left.text === right.text && left.cityId === right.cityId;
}

export function deriveRows(
  items: readonly Equipment[],
  onlyAvailable: boolean,
): readonly Equipment[] {
  const kept = onlyAvailable
    ? items.filter(item => item.available)
    : [...items];

  return kept.sort((a, b) =>
    a.pricePerDayVnd - b.pricePerDayVnd
    || a.id.localeCompare(b.id)
  );
}

export function deriveSelected(
  items: readonly Equipment[],
  selectedId: string | null,
): Equipment | null {
  return selectedId === null
    ? null
    : items.find(item => item.id === selectedId) ?? null;
}

export function deriveVm(state: EquipmentSearchState):
  EquipmentSearchVm {
  const visible = deriveRows(state.items, state.onlyAvailable);
  const ready = state.sessionActive && state.phase.kind === 'success';
  const rows = ready ? visible : [];
  const count = rows.length;

  return {
    phase: state.sessionActive ? state.phase : { kind: 'idle' },
    draft: state.draft,
    applied: ready ? state.applied : null,
    rows,
    count,
    selected: ready
      ? deriveSelected(state.items, state.selectedId)
      : null,
    canSearch: state.sessionActive,
    emptyReason: !ready || count > 0
      ? null
      : state.items.length === 0
        ? 'no-data'
        : 'no-available-matches',
  };
}
```

Hàm `deriveRows` sao chép dữ liệu khi cần sắp xếp, không gọi `items.sort(...)` trực tiếp. `deriveVm` không đọc đồng hồ, Router, HTTP hay Angular DI. Hai store có thể dùng **chung một projector và chung bộ test** để bảo đảm di trú không âm thầm đổi kết quả.

**Giới hạn của projector này:** backend được giả định đã lọc theo `text/cityId` và trả toàn bộ tập phù hợp. `onlyAvailable` là điều kiện client. Nếu backend có server paging, `rows.length` chỉ là số bản ghi đang giữ ở client, không phải tổng `totalCount` server.

### Kết quả cần tính bằng tay

Nếu API trả các item E-14, E-31, E-42 cho HCM, bật onlyAvailable sẽ giữ E-14 và E-42. Giá tăng dần là **60.000**, **85.000 VND/ngày**. `count = 2`. Nếu `selectedId='E-31'`, `selected` vẫn là “Ống kính” vì nó tra toàn bộ kết quả đã tải, không chỉ visible rows. Nếu sản phẩm muốn selected luôn nằm trong visible rows, phải sửa **contract projector của cả hai phiên bản**, không tự sửa riêng phiên bản mới.

## 11. Baseline ComponentStore: state hiện hành và selector

Trước khi di trú, mô tả được **store đang thực sự làm gì**. Đoạn sau minh họa cách đọc state bằng ComponentStore; các updater và Effect ở mục 12 bổ sung vào cùng class.

```ts
// equipment-search.component-store.ts
import { Injectable, inject } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import { EMPTY, Subject, catchError, filter, switchMap, takeUntil, tap } from 'rxjs';

interface SearchCommand {
  readonly criteria: SearchCriteria;
  readonly scopeEpoch: number;
  readonly requestId: number;
}

interface SearchOutcome extends SearchCommand {
  readonly items: readonly Equipment[];
}

interface SearchFailure extends SearchCommand {
  readonly reason: SearchErrorCode;
}

@Injectable()
export class EquipmentSearchComponentStore
  extends ComponentStore<EquipmentSearchState> {
  private readonly api = inject(EquipmentSearchApi);
  private readonly invalidate$ = new Subject<void>();
  private sequence = 0;

  readonly items$ = this.select(state => state.items);
  readonly draft$ = this.select(state => state.draft);
  readonly applied$ = this.select(state => state.applied);
  readonly selectedId$ = this.select(state => state.selectedId);
  readonly onlyAvailable$ = this.select(state => state.onlyAvailable);
  readonly phase$ = this.select(state => state.phase);
  readonly active$ = this.select(state => state.sessionActive);

  readonly rows$ = this.select(
    this.items$,
    this.onlyAvailable$,
    (items, onlyAvailable) => deriveRows(items, onlyAvailable),
  );

  readonly selected$ = this.select(
    this.items$,
    this.selectedId$,
    (items, selectedId) => deriveSelected(items, selectedId),
  );

  readonly vm$ = this.select(
    this.state$,
    state => deriveVm(state),
  );

  constructor() {
    super(initialSearchState);
  }

  // Updaters, effect và methods ở mục tiếp theo.
}
```

`rows$` và `selected$` minh họa selector composition; `vm$` dùng chung `deriveVm` để đối chiếu trực tiếp với bản SignalStore. Trong một feature lớn, `vm$` cũng có thể kết hợp `this.select({phase: ...,rows: ...,selected: ...})` từ nhiều selector thành phần; chọn cách nào đảm bảo output contract và equality behavior đáp ứng UI.

Lưu ý `deriveVm(state)` tạo một object mới khi projector được gọi; mặc định output được so theo reference. Nếu performance profile cho thấy VM phát quá thường, hãy dùng selector composition ổn định hoặc kiểm tra updater đã tránh tạo state mới khi không đổi, **không vội thêm deep-equality comparator trên toàn VM**.

## 12. Baseline ComponentStore: cập nhật và HTTP có guard

API adapter không tự quyết định cập nhật state. Nó chỉ trả một Observable kết quả:

```ts
// equipment-search.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class EquipmentResponseError extends Error {}

function parseEquipment(value: unknown): readonly Equipment[] {
  if (!Array.isArray(value)) throw new EquipmentResponseError();

  return value.map(raw => {
    if (typeof raw !== 'object' || raw === null) {
      throw new EquipmentResponseError();
    }
    const item = raw as Record<string, unknown>;
    const price = item['pricePerDayVnd'];
    if (typeof item['id'] !== 'string'
      || typeof item['title'] !== 'string'
      || typeof item['cityId'] !== 'string'
      || typeof item['available'] !== 'boolean'
      || typeof price !== 'number'
      || !Number.isFinite(price) || price < 0) {
      throw new EquipmentResponseError();
    }
    return {
      id: item['id'],
      title: item['title'],
      cityId: item['cityId'],
      available: item['available'],
      pricePerDayVnd: price,
    };
  });
}

@Injectable({ providedIn: 'root' })
export class EquipmentSearchApi {
  private readonly http = inject(HttpClient);

  search(criteria: SearchCriteria): Observable<readonly Equipment[]> {
    const normalized = normalizeCriteria(criteria);
    let params = new HttpParams().set('q', normalized.text);
    if (normalized.cityId) {
      params = params.set('city', normalized.cityId);
    }
    return this.http.get<unknown>('/api/equipment/search', {
      params,
    }).pipe(map(parseEquipment));
  }
}
```

`get<unknown>` không tin JSON tự động có kiểu đúng; parser xác nhận các trường cần thiết trước khi đưa vào state. API vẫn phải kiểm tra **đăng nhập, tenant và quyền truy cập**, không tin vào UI hoặc `scopeEpoch` truyền từ client. Ví dụ chỉ dùng GET, không có tác vụ ghi.

Các updater và effect cần được khai báo **trong cùng `EquipmentSearchComponentStore`** sau những selector:

```ts
// Các thành viên bổ sung vào EquipmentSearchComponentStore
private readonly begin = this.updater(
  (state, command: SearchCommand): EquipmentSearchState =>
    !state.sessionActive
    || state.scopeEpoch !== command.scopeEpoch
    || !sameCriteria(state.draft, command.criteria)
      ? state
      : {
          ...state,
          applied: command.criteria,
          items: [],
          selectedId: null,
          phase: { kind: 'loading', requestId: command.requestId },
        },
);

private readonly succeeded = this.updater(
  (state, result: SearchOutcome): EquipmentSearchState =>
    state.sessionActive
    && state.scopeEpoch === result.scopeEpoch
    && state.phase.kind === 'loading'
    && state.phase.requestId === result.requestId
      ? {
          ...state,
          items: [...result.items],
          phase: { kind: 'success', requestId: result.requestId },
        }
      : state,
);

private readonly failed = this.updater(
  (state, result: SearchFailure): EquipmentSearchState =>
    state.sessionActive
    && state.scopeEpoch === result.scopeEpoch
    && state.phase.kind === 'loading'
    && state.phase.requestId === result.requestId
      ? {
          ...state,
          items: [],
          phase: {
            kind: 'error',
            requestId: result.requestId,
            reason: result.reason,
          },
        }
      : state,
);

readonly search = this.effect<SearchCommand>(commands$ =>
  commands$.pipe(
    filter(command => {
      const state = this.get();
      return state.sessionActive
        && state.scopeEpoch === command.scopeEpoch
        && sameCriteria(state.draft, command.criteria);
    }),
    tap(command => this.begin(command)),
    switchMap(command =>
      this.api.search(command.criteria).pipe(
        takeUntil(this.invalidate$),
        tap(items => this.succeeded({ ...command, items })),
        catchError((error: unknown) => {
          this.failed({
            ...command,
            reason: error instanceof EquipmentResponseError
              ? 'INVALID_RESPONSE'
              : 'NETWORK_OR_SERVER',
          });
          return EMPTY;
        }),
      ),
    ),
  ),
);

setCriteria(value: SearchCriteria): void {
  // Hủy request thuộc điều kiện trước khi thay draft.
  this.invalidate$.next();
  this.patchState({
    draft: normalizeCriteria(value),
    applied: null,
    items: [],
    selectedId: null,
    phase: { kind: 'idle' },
  });
}

setOnlyAvailable(value: boolean): void {
  this.patchState({ onlyAvailable: value });
}

selectItem(id: string | null): void {
  this.patchState({ selectedId: id });
}

reload(): void {
  const state = this.get();
  if (!state.sessionActive) return;
  this.search({
    criteria: normalizeCriteria(state.draft),
    scopeEpoch: state.scopeEpoch,
    requestId: ++this.sequence,
  });
}

applyVerifiedSession(scopeEpoch: number, active: boolean): void {
  if (scopeEpoch <= this.get().scopeEpoch) return;
  this.invalidate$.next();
  this.setState({ ...initialSearchState, scopeEpoch, sessionActive: active });
}
```

Những điểm thiết yếu trong baseline:

1. `reload()` chụp **query snapshot** và tạo `requestId` cho một lượt GET.
2. `switchMap` chỉ dùng vì **một feature search cần kết quả mới nhất**. Không bê nó sang nhiều entity GET độc lập hoặc POST tạo đơn.
3. `takeUntil(invalidate$)` hủy khi draft/scope đổi mà **chưa có reload mới**.
4. `succeeded/failed` chỉ commit khi **requestId + scopeEpoch + loading phase** còn đúng.
5. `catchError` ở **inner HTTP** giữ luồng Effect sống sau lỗi riêng lẻ.
6. `applyVerifiedSession` chỉ được caller tin cậy gọi sau khi phiên/ngữ cảnh thay đổi thực sự được xác minh; không phải cơ chế xác thực.

Giữ cả **cancellation** lẫn **correlation guard** có chủ đích: unsubscribe thường ngăn Observable cũ phát tiếp, nhưng callback SDK hoặc kết quả được dispatch từ nơi khác có thể vẫn tới muộn. Guard giữ logic cập nhật state đúng ngay cả khi tầng hủy không bao phủ mọi nguồn.

## 13. Phương án A: giữ hoàn toàn ComponentStore và `AsyncPipe`

Nếu baseline đúng, component chỉ cần một `vm$`:

```ts
// equipment-search-legacy.component.ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-equipment-search-legacy',
  standalone: true,
  imports: [AsyncPipe],
  providers: [EquipmentSearchComponentStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (store.vm$ | async; as vm) {
      <section>
        <label for="keyword">Từ khóa</label>
        <input #keyword id="keyword" [value]="vm.draft.text"
               (input)="onText(keyword.value, vm.draft.cityId)" />
        <button type="button"
                [disabled]="!vm.canSearch"
                (click)="store.reload()">
          Tìm kiếm
        </button>

        @switch (vm.phase.kind) {
          @case ('idle') { <p>Chưa tìm kiếm.</p> }
          @case ('loading') { <p role="status">Đang tải...</p> }
          @case ('error') { <p role="alert">Không tải được kết quả.</p> }
          @case ('success') {
            <p>Hiển thị {{ vm.count }} thiết bị.</p>
            @for (item of vm.rows; track item.id) {
              <article>{{ item.title }}</article>
            }
            @if (vm.emptyReason !== null) {
              <p>Không có kết quả phù hợp.</p>
            }
          }
        }
      </section>
    }
  `,
})
export class EquipmentSearchLegacyComponent implements OnInit {
  readonly store = inject(EquipmentSearchComponentStore);

  ngOnInit(): void {
    // Demo: session đã được xác minh trước khi user mở route.
    this.store.applyVerifiedSession(7, true);
    // Không auto-load ở đây: user nhấn nút mới tìm.
  }

  onText(text: string, cityId: string | null): void {
    this.store.setCriteria({ text, cityId });
  }
}
```

`AsyncPipe` subscribe theo vòng đời view và thông báo cho `OnPush` khi có emission. Component không gọi `subscribe()` để lưu bản sao `vm`. Cách này là **một kết quả hợp lệ của quá trình đánh giá**: quyết định chưa migration khi không thấy lợi ích đáng kể.

**Lưu ý:** `applyVerifiedSession(7,true)` trong `ngOnInit` chỉ là cách cấp dữ liệu demo, **không phải quy tắc thật**. Trong sản phẩm, sự kiện session phải đến từ auth/session feature đã xác minh, có epoch tăng khi user/tenant thay đổi; một component không được tự tuyên bố đăng nhập thành công chỉ để bỏ qua guard.

### Lợi ích của lựa chọn giữ

Các Effect, projector, tests và component ổn định tiếp tục được dùng. Team có thể cải tiến phần quan trọng hơn như xử lý stale data, dead subscriptions, e2e tests hoặc tối ưu request, thay vì dành chu kỳ phát triển cho một migration không thay đổi hành vi.

## 14. Phương án B: giữ ComponentStore, chuyển VM sang Signal tại ranh giới view

Nếu UI mới cần `computed` hoặc Signal input, không có lý do bắt buộc phải di trú owner:

```ts
// equipment-search-signal-view.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-equipment-search-signal-view',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  // Store có thể được provide tại parent feature shell.
  template: `
    @if (vm(); as data) {
      <p>Trạng thái: {{ data.phase.kind }}</p>
      @if (data.phase.kind === 'success') {
        <p>{{ summary() }}</p>
        @for (item of data.rows; track item.id) {
          <article>{{ item.title }}</article>
        }
      }
    }
  `,
})
export class EquipmentSearchSignalViewComponent {
  private readonly legacy = inject(EquipmentSearchComponentStore);

  // Chỉ tạo subscription adapter MỘT LẦN.
  readonly vm = toSignal(this.legacy.vm$, { initialValue: null });

  // State chỉ có ý nghĩa trong component, không cần đưa vào Store.
  readonly showPrices = signal(true);

  readonly summary = computed(() => {
    const vm = this.vm();
    if (vm?.phase.kind !== 'success') return '';
    return this.showPrices()
      ? 'Có ' + vm.count + ' thiết bị, giá tính theo VND/ngày.'
      : 'Có ' + vm.count + ' thiết bị.';
  });
}
```

Ở ví dụ này:

- **ComponentStore vẫn sở hữu** query, items, phase, request ID và Effect.
- `toSignal` chỉ **biến Observable VM thành Signal đọc được** trong component.
- `showPrices` là state trình bày cục bộ, không làm thay đổi query/API.
- `computed` chỉ dẫn xuất từ các Signal đã có; không gọi HTTP hoặc tạo subscription.

`toSignal` cần injection context và mặc định quản lý subscription theo vòng đời owner. Nếu selector có debounce hoặc Observable không phát đồng bộ, `initialValue: null` tránh giả định sai rằng `vm$` luôn có giá trị ngay lúc gọi. Khi `vm$` error, `toSignal` có thể ném lỗi lúc đọc Signal; cần bảo đảm những lỗi HTTP đã được Effect chuyển thành state, không để rò lỗi ra Observable UI.

**Không dùng**:

```ts
// Chống mẫu: tạo một subscription mới trong computed.
// readonly vm = computed(() => toSignal(this.legacy.vm$)());
```

Một ranh giới `Observable → Signal` ổn định gần UI là đủ. Nếu đồng thời biến lại thành Observable để đưa về đúng ComponentStore không có lý do, ta đang tạo vòng `toSignal → toObservable → ...` không cần thiết và khó đo thứ tự emission.

### `selectSignal` trên ComponentStore khi phiên bản hỗ trợ

Một số phiên bản `@ngrx/component-store` cung cấp `selectSignal` để đọc slice trực tiếp:

```ts
// Biến thể bên trong ComponentStore nếu package version hỗ trợ:
readonly statusSignal = this.selectSignal(state => state.phase);
```

Khi xem xét phương án này, **kiểm tra chính xác API/type definitions của phiên bản NgRx trong dự án**. Nó là một khả năng interop chứ không phải lý do để giả định toàn bộ ComponentStore cũ đã có một API giống hệt SignalStore. Nếu đang có `vm$` tốt, adapter `toSignal(vm$)` vẫn là lựa chọn dễ so sánh.

## 15. Phương án C: di trú owner sang SignalStore

Với feature search có ba child component cùng dùng query/results, một SignalStore được provide ở shell có thể thay vai trò ComponentStore. Trước khi viết code, **giữ nguyên contract** ở mục 9–10:

```text
ComponentStore:
  state → select/projector → vm$ → AsyncPipe hoặc toSignal
  command → effect/RxJS → updater → state

SignalStore:
  withState → withComputed → vm() → template
  method → rxMethod/RxJS → patchState → state

Không đổi:
  SearchCriteria, Equipment, SearchPhase, request ID,
  scopeEpoch, kết quả rows/count/selected, policy GET.
```

### Định nghĩa store dùng cùng dữ liệu nguồn

```ts
// equipment-search.signal-store.ts
import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { Subject, filter, pipe, switchMap, takeUntil, tap } from 'rxjs';

export const EquipmentSearchSignalStore = signalStore(
  withState<EquipmentSearchState>(initialSearchState),

  withComputed(({
    items,
    onlyAvailable,
    selectedId,
    phase,
    draft,
    applied,
    sessionActive,
  }) => {
    const rows = computed(() =>
      deriveRows(items(), onlyAvailable())
    );
    const selected = computed(() =>
      deriveSelected(items(), selectedId())
    );
    const vm = computed<EquipmentSearchVm>(() => {
      const ready = sessionActive() && phase().kind === 'success';
      const visible = ready ? rows() : [];
      const statePhase: SearchPhase = sessionActive()
        ? phase()
        : { kind: 'idle' };

      return {
        phase: statePhase,
        draft: draft(),
        applied: ready ? applied() : null,
        rows: visible,
        count: visible.length,
        selected: ready ? selected() : null,
        canSearch: sessionActive(),
        emptyReason: !ready || visible.length > 0
          ? null
          : items().length === 0
            ? 'no-data'
            : 'no-available-matches',
      };
    });

    return { rows, selected, vm };
  }),

  withMethods((store, api = inject(EquipmentSearchApi)) => {
    const invalidate$ = new Subject<void>();
    let sequence = 0;

    function canCommit(command: SearchCommand): boolean {
      const phase = store.phase();
      return store.sessionActive()
        && store.scopeEpoch() === command.scopeEpoch
        && phase.kind === 'loading'
        && phase.requestId === command.requestId;
    }

    const execute = rxMethod<SearchCommand>(pipe(
      filter(command =>
        store.sessionActive()
        && store.scopeEpoch() === command.scopeEpoch
        && sameCriteria(store.draft(), command.criteria)
      ),

      tap(command => patchState(store, {
        applied: command.criteria,
        items: [],
        selectedId: null,
        phase: { kind: 'loading', requestId: command.requestId },
      })),

      switchMap(command =>
        api.search(command.criteria).pipe(
          takeUntil(invalidate$),
          tapResponse({
            next: items => {
              if (!canCommit(command)) return;
              patchState(store, {
                items: [...items],
                phase: {
                  kind: 'success',
                  requestId: command.requestId,
                },
              });
            },
            error: (error: unknown) => {
              if (!canCommit(command)) return;
              patchState(store, {
                items: [],
                phase: {
                  kind: 'error',
                  requestId: command.requestId,
                  reason: error instanceof EquipmentResponseError
                    ? 'INVALID_RESPONSE'
                    : 'NETWORK_OR_SERVER',
                },
              });
            },
          }),
        )
      ),
    ));

    return {
      setCriteria(value: SearchCriteria): void {
        invalidate$.next();
        patchState(store, {
          draft: normalizeCriteria(value),
          applied: null,
          items: [],
          selectedId: null,
          phase: { kind: 'idle' },
        });
      },
      setOnlyAvailable(value: boolean): void {
        patchState(store, { onlyAvailable: value });
      },
      selectItem(id: string | null): void {
        patchState(store, { selectedId: id });
      },
      reload(): void {
        if (!store.sessionActive()) return;
        execute({
          criteria: normalizeCriteria(store.draft()),
          scopeEpoch: store.scopeEpoch(),
          requestId: ++sequence,
        });
      },
      applyVerifiedSession(scopeEpoch: number, active: boolean): void {
        if (scopeEpoch <= store.scopeEpoch()) return;
        invalidate$.next();
        patchState(store, {
          ...initialSearchState,
          scopeEpoch,
          sessionActive: active,
        });
      },
    };
  }),
);
```

### Tại sao không dùng mỗi `withState` là đủ?

`withState` sở hữu nguồn `items/draft/phase`; `withComputed` dẫn xuất `rows/selected/vm`; `withMethods` bảo vệ cách thay đổi state và gọi `rxMethod` cho I/O. Nếu chỉ bày các WritableSignal công khai cho component tự sửa, team mất chỗ tập trung các quy tắc “reset khi đổi scope”, “chỉ nhận request hiện hành” và “clear dữ liệu khi bắt đầu GET”.

`tapResponse` xử lý cả kết quả và lỗi **bên trong request** để luồng `rxMethod` có thể tiếp tục nhận lần `reload()` sau. `switchMap` thay request cũ vì đây là **một kết quả search hiện hành cho cả feature**. `takeUntil(invalidate$)` hủy request đang chạy khi user sửa draft hoặc chuyển session mà không submit search mới. `canCommit` là lớp guard bổ sung theo **requestId + epoch**, không chỉ dựa vào cancellation.

**Đây là hai triển khai thay thế nhau**, không khai báo cả `EquipmentSearchComponentStore` và `EquipmentSearchSignalStore` như hai nguồn dữ liệu chủ động trong cùng feature production. Trong giai đoạn di trú, phải chọn rõ store nào authoritative trước khi cho user sử dụng.

## 16. Kiểm tra sự tương đương của VM, không chỉ hình thức API

Hai store có cú pháp selector khác nhau nhưng **output phải có cùng ý nghĩa**:

| Contract | ComponentStore | SignalStore |
|---|---|---|
| Trạng thái nguồn | `EquipmentSearchState` | Cùng `EquipmentSearchState` |
| List derivation | `this.select(..., deriveRows)` | `computed(() => deriveRows(...))` |
| Lựa chọn theo ID | `this.select(items$,selectedId$,...)` | `computed(() => deriveSelected(...))` |
| View model | `vm$: Observable<EquipmentSearchVm>` | `vm(): EquipmentSearchVm` |
| Cập nhật đồng bộ | `updater/patchState` | Method `patchState` |
| HTTP | `ComponentStore.effect` | `rxMethod` |
| Hủy GET trước | `switchMap` | `switchMap` |
| Hủy khi đổi scope/draft | `takeUntil(invalidate$)` | `takeUntil(invalidate$)` |
| Kết quả lỗi thời | Guard request ID và epoch trong updater | Guard trước `patchState` |
| Vòng đời | Injector sở hữu ComponentStore | Injector sở hữu SignalStore |

Khác biệt đáng đo đạc là **emission của Observable và invalidation của Signal**, không phải khả năng diễn đạt cùng một state. NgRx ComponentStore `select` có thể lọc các giá trị trùng/ghép emission; `computed` của Signals có caching và tracking dependency khác. Không nên tự suy số lần render giống nhau, nhưng giá trị và hành vi **người dùng quan sát được** phải tương đương.

### Một nguồn state, hai kiểu đọc không tạo hai chủ sở hữu

Trong phương án B, `toSignal(vm$)` đọc state ComponentStore; không có dữ liệu được cập nhật độc lập ở hai nơi. Trong phương án C, `withState` thay owner; lúc đó UI phải dừng dispatch vào ComponentStore cũ. **Adapter chỉ đọc** và **store thứ hai có thể sửa** là hai khái niệm rất khác nhau.

## 17. Angular DI scope: migration không được đổi vòng đời một cách vô tình

Một lần thay `ComponentStore` bằng `SignalStore` có thể vô ý thay chỗ cung cấp provider:

```text
Trước:
  EquipmentSearchShell
    providers: [EquipmentSearchComponentStore]
    ├─ Filters
    ├─ Results
    └─ Summary

Sau (tương đương về scope):
  EquipmentSearchShell
    providers: [EquipmentSearchSignalStore]
    ├─ Filters
    ├─ Results
    └─ Summary
```

Cùng một shell, cùng quyền sở hữu state, cùng thời điểm một store instance được tạo/hủy. Với component con, chỉ inject store từ cha; **không thêm provider vào từng child** nếu chúng phải nhìn cùng query và kết quả.

```ts
// equipment-search-shell.component.ts
import { ChangeDetectionStrategy, Component } from '@angular/core';

@Component({
  selector: 'app-equipment-search-shell',
  standalone: true,
  imports: [
    EquipmentSearchFiltersComponent,
    EquipmentSearchResultsComponent,
    EquipmentSearchSummaryComponent,
  ],
  providers: [EquipmentSearchSignalStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <app-equipment-search-filters />
    <app-equipment-search-summary />
    <app-equipment-search-results />
  `,
})
export class EquipmentSearchShellComponent {}
```

Đoạn trên minh họa **chỗ provide và các component con**; cần định nghĩa ba component và khai báo import đúng trong dự án. Không dùng cả `providers: [EquipmentSearchComponentStore]` và `providers: [EquipmentSearchSignalStore]` ở shell rồi để hai bên tự gọi HTTP, trừ khi đó là một test so sánh có chủ đích.

| Vị trí | Hệ quả | Khi hợp lý |
|---|---|---|
| Component panel | Mỗi instance panel có store riêng | Hai panel search độc lập trong dashboard |
| Feature shell | Filters/results/summary dùng chung một instance | Một workflow của một route |
| Route providers | State theo injector của route | Feature có vòng đời route được thiết kế rõ |
| Root singleton | Sống lâu và được chia sẻ xuyên nhiều route | Dữ liệu toàn app thực sự dùng chung, có chính sách reset |

### Route reuse thay đổi giả định về teardown

Nếu Router hoặc chiến lược cache giữ lại component/route, rời URL không nhất thiết làm injector/store bị destroy. Vì vậy cần kiểm thử **thời điểm hủy thực tế**, không chỉ đọc code providers và suy “đổi URL là dọn sạch”. Nếu root store cũ vốn sống xuyên route còn SignalStore mới scoped theo shell, dữ liệu có thể bị mất khi điều hướng; điều đó cũng là **hành vi thay đổi** cần đánh giá.

## 18. Forms và Router: tránh nhân đôi nguồn query trong lúc migration

Reactive Forms đã có chủ sở hữu cho giá trị input, touched/dirty, validation và `valueChanges`. Router cũng có quyền sở hữu query params nếu bộ lọc cần deep-link/back-forward. Việc đổi ComponentStore sang SignalStore **không yêu cầu copy mọi control/URL param thành writable Signal**.

Một phân chia phổ biến:

| Nguồn | Dữ liệu có thẩm quyền | Cách tích hợp |
|---|---|---|
| `FormGroup` | Input và trạng thái validation | Tạo snapshot hợp lệ khi submit, gọi `setCriteria` + `reload` |
| `ActivatedRoute.queryParamMap` | URL query đang hiển thị | Parse/normalize, cập nhật store một chiều |
| Store local | Kết quả GET, loading/error, selectedId | Dẫn xuất VM cho view |
| Auth/session feature | User/tenant/scope hiện hành đã xác minh | Phát sự kiện cập nhật scope tới feature |

```ts
// Ví dụ adapter khi FormGroup là nguồn query đầu vào.
// Đặt trong component có form typed và một store được inject.
onSubmit(): void {
  if (this.form.invalid) return;

  const raw = this.form.getRawValue();
  this.store.setCriteria({
    text: raw.text,
    cityId: raw.cityId || null,
  });
  this.store.reload();
}
```

Nếu dùng `valueChanges` để cập nhật query mỗi khi gõ, cần giữ rõ chính sách: `setCriteria` trong baseline/SignalStore đã **hủy HTTP hiện hành**; việc tự động `reload` có thể debounce ở input stream theo UX. `debounceTime(300)` chờ yên lặng 300 ms khác với `switchMap` hủy request cũ khi command mới đến; không thể hoán đổi vai trò hai toán tử.

Nếu URL là nguồn thật, component **nên điều hướng Router khi user đổi filter**, để listener route cập nhật Store. Không đồng thời có hai đường “UI cập nhật Store” và “URL cập nhật Store” không có thứ tự, vì nút Back có thể làm URL hiện HCM trong khi query state vẫn là HN.

### Trước và sau migration phải giữ nguyên một chiều dữ liệu

```text
Form submit / URL navigation
     → normalized criteria
     → owner state (ComponentStore hoặc SignalStore)
     → effect/rxMethod → API
     → owner state → VM → template
```

Nếu migration thêm một vòng VM → form → store → VM liên tục, đó là vấn đề **sync hai chiều**, không phải đặc tính bắt buộc của Signals.

## 19. RxJS vẫn cần cho sự kiện bất đồng bộ

Signals phù hợp với **trạng thái hiện hành và phép dẫn xuất đồng bộ**; Observable đặc biệt hữu ích với **luồng sự kiện, cancellation, backpressure và điều phối nhiều nguồn**. Di trú owner sang SignalStore **không biến `HttpClient` thành phép tính đồng bộ**.

Chọn operator theo chính sách nghiệp vụ:

| Workflow | Quy tắc | Operator thường dùng |
|---|---|---|
| Một ô tìm kiếm, chỉ kết quả mới nhất | Newest wins | `switchMap` trong Effect/`rxMethod` |
| Nhiều ID cần tải đồng thời | Các ID khác nhau độc lập | `mergeMap` hoặc lane theo key |
| Một ID đang tải, bỏ nút tải lặp | Bỏ lượt mới trong lúc bận | `exhaustMap` theo key |
| Hai lệnh ghi bắt buộc thực hiện theo thứ tự | Queue | `concatMap` và idempotency |
| User đổi tenant giữa request | Dừng mọi request scope cũ | Notifier `takeUntil` + generation guard |
| WebSocket nhiều cập nhật | Event stream dài hạn | RxJS cho subscriptions, Signals cho latest derived view |

**Không mặc định mọi tác vụ ghi dùng `switchMap`.** Một POST đã tới backend có thể hoàn tất sau khi client unsubscribe; điều đó không có nghĩa đơn thuê đã bị hủy. Cần API idempotency, truy vấn trạng thái giao dịch hoặc cơ chế bù trừ nếu nghiệp vụ yêu cầu.

### Hai request cùng entity và dữ liệu đến muộn

Nếu feature tải song song E-14 và E-27, không nên dùng một `rxMethod` duy nhất với `switchMap` toàn cục, vì E-27 sẽ hủy GET E-14. Có thể tạo store per-card nếu mỗi card có vòng đời độc lập, hoặc model `byId[entityId]` với request ID/epoch và concurrency theo key. Migration sang Signals **không làm biến mất nhu cầu phân vùng concurrency**.

Đây là điểm cần kiểm tra trước khi thay ComponentStore Effect hiện có: nó đang xử lý **một query toàn feature** hay **nhiều resource độc lập**? Sao chép operator mà không giữ cấu trúc khóa có thể làm thay đổi hành vi âm thầm.

## 20. Session, quyền và cache xuyên scope

Chuyển user A → user B → user A có thể lặp lại cùng ID `E-14`. Một cache không phân biệt phiên có thể cho B đọc kết quả A dù cùng entity ID. Vì vậy contract migration phải gồm:

1. Tất cả command/result liên quan HTTP mang hoặc được gắn với **scope/generation hiện hành**.
2. Khi session adapter xác nhận đổi scope, **hủy request**, **reset/invalidate state**, đồng thời **vô hiệu hóa cache khác** theo chính sách.
3. Kết quả đến muộn phải qua guard của owner mới, dù HTTP client đã được unsubscribe.
4. Backend kiểm tra quyền của từng request, không dựa vào việc client gửi đúng `scopeEpoch`.
5. UI không hiển thị lại dữ liệu đã rời scope; nếu cần giữ cache nhiều tenant vì UX, nó phải được phân vùng và bảo vệ rõ.

```text
Tại epoch 7 (tenant A):  GET E-14 chờ
Context chuyển sang epoch 8 (tenant B)
    → cancel GET cũ
    → owner state reset: items=[]
    → VM idle hoặc loading B
Outcome epoch 7 đến muộn qua callback ngoài
    → guard requestId + epoch từ chối
```

**`patchState(initialState)` một mình chưa đủ** nếu request/SDK vẫn còn callback active. Tương tự, destroy ComponentStore đúng lúc chưa bảo đảm xóa cache `shareReplay` được giữ trong một root service. Migration cần liệt kê **từng tầng giữ dữ liệu**: state owner, HTTP cache, query cache, persistence và cả SSR/hydration.

### Auth vẫn là nguồn đáng tin cậy duy nhất

`applyVerifiedSession` trong ví dụ là method nhận sự kiện **đã được hệ thống auth xác nhận**. Không dùng một biến `sessionActive: true` ở client làm bằng chứng user có quyền truy cập. Route guard, API backend và chính sách dữ liệu phải được thực hiện độc lập với lựa chọn ComponentStore hay SignalStore.

## 21. SSR, hydration và thời điểm sinh tác vụ

Khi Angular chạy với server-side rendering, một store có thể được tạo khi server dựng view. Việc chuyển từ ComponentStore sang SignalStore không được **vô tình thêm HTTP tự chạy** trong constructor hoặc `withHooks.onInit` nếu phiên bản trước chỉ tải khi người dùng bấm nút.

```ts
// Minh họa rủi ro: auto-load khi injectable store được tạo.
// withHooks({ onInit: store => store.reload() })
```

Cần kiểm tra:

- Server render có được phép gọi API đó theo session hiện hành không?
- Khi client hydrate, có gọi thêm một GET vô ích không?
- TransferState/cache có bị share nhầm giữa các request/user không?
- Code có truy cập `window`, `localStorage` trước khi ở browser không?
- Store được provide ở request/route scope hay singleton dài hạn trong server environment?

Đây là các quyết định **vòng đời dữ liệu**. SignalStore không tự giải quyết mọi vấn đề SSR. Nếu trước migration dữ liệu chỉ tải khi event explicit, hãy giữ cách đó cho tới khi team quyết định thay đổi UX và có tests phù hợp.

## 22. Đo đúng tác động: hiệu năng, độ phức tạp, khả năng quan sát

Không kết luận migration nhanh hơn chỉ bằng số dòng code hoặc số lần dùng `computed`. Thực hiện phép đo có đối chứng trên cùng luồng:

| Hạng mục | Đo/quan sát gì | Vì sao quan trọng |
|---|---|---|
| **Correctness** | VM theo query, selected item, error/empty, scope | Bắt buộc không hồi quy |
| **Network** | Số GET, request cancelled, retry, duplicate requests | Cú pháp mới có thể tạo I/O dư |
| **Rendering** | Số lần change detection/render, thời gian hiển thị | Chỉ tối ưu khi có số đo |
| **Memory** | Subscriptions, caches, injector instances còn sống | Tránh leak khi tạo/destroy route |
| **Latency** | Từ action đến loading; từ response đến UI | Tương tác người dùng phải nhất quán |
| **Debugging** | Khả năng trace query/epoch/request ID | Đừng mất khả năng điều tra race |
| **Maintenance** | Số adapter, độ rõ state ownership, effort sửa lỗi | Lợi ích dài hạn |
| **Migration cost** | Độ lớn diff, vùng ảnh hưởng, tests, rollout | Không tạo rủi ro quá mức so lợi ích |

Một protocol đơn giản: chạy cùng tập test và cùng một interaction script trên baseline và bản migration, ghi số request, kết quả VM, memory snapshot khi mở/đóng route nhiều lần, và độ trễ UI trong điều kiện tương đương. **Không tự bịa ra tỷ lệ tăng tốc 20–30%** từ việc dùng Signals.

### Không đánh giá chỉ qua `distinctUntilChanged` hoặc số emission

ComponentStore `select` phát Observable theo quy tắc distinct; Signal `computed` có dependency tracking và caching. Số emission khác nhau không nhất thiết dẫn đến số lần render DOM khác nhau. Điều đáng kiểm tra là **UI có bị lag, có render dư với tập dữ liệu lớn, và state có đúng không**. Dùng profiling theo phiên bản/framework thực tế, tránh đo “microbenchmark” không phản ánh ứng dụng.

## 23. Phiếu đánh giá ra quyết định cho một feature đang vận hành

Trước khi mở pull request migration, lập một bảng ghi **bằng chứng**, không chỉ ý kiến:

| Câu hỏi | Bằng chứng cần có | Hành động nếu chưa có |
|---|---|---|
| ComponentStore đang gây lỗi cụ thể nào? | Issue, test fail, số subscription, flame chart | Chưa migration để “sửa lỗi vô danh” |
| UI có thực sự cần Signals không? | Một use case `computed` hoặc Signal inputs rõ ràng | Có thể giữ `AsyncPipe` |
| Có thể chỉ thêm `toSignal(vm$)`? | Prototype view adapter chạy đúng | Ưu tiên chuyển ít hơn nếu đủ |
| Store có bao nhiêu owner/consumer? | Sơ đồ providers và feature boundaries | Thiết kế DI trước khi đổi |
| Luồng Effect có bao nhiêu concurrency policy? | Danh sách switch/exhaust/concat/merge và các key | Thêm tests race trước migration |
| State/caches gắn với user/tenant ra sao? | Map scope, invalidation, logout flow | Chặn nguy cơ dữ liệu phiên cũ |
| Test hiện hành có bao phủ không? | Projector, Effect/HTTP, DOM, navigation | Bổ sung test baseline |
| Bản mới có giảm sự phức tạp không? | Code review của team, số adapter/owner | Không đánh đổi clarity lấy cú pháp |
| Có thể rollback độc lập feature không? | Ranh giới DI/router, release flag khả dụng | Thu nhỏ phạm vi migration |

### Một thang đánh giá có giải thích

Có thể đánh dấu mỗi tiêu chí theo ba mức: **Đạt**, **Cần cải thiện**, **Chưa có bằng chứng**. Không cần nhân các mức thành một con số “khách quan giả”; ví dụ mất authorization guard là **không chấp nhận** bất kể phần mã mới ngắn hơn bao nhiêu.

**Đề xuất quyết định mẫu:**

- **Giữ nguyên:** ComponentStore rõ ràng, test tốt, không có vấn đề DX/performance đáng kể.
- **Adapter view:** Có nhu cầu Signals cục bộ nhưng giữ Effect/ownership hiện hành là an toàn và đơn giản.
- **Migration feature:** Có lợi ích rõ, scope có thể cô lập, toàn bộ behavior contract được test, và team sẵn sàng duy trì API mới.

**Stop condition bắt buộc:** nếu migration làm xuất hiện kết quả tenant sai, request ghi bị hủy sai chính sách, lỗi HTTP làm chết pipeline hoặc create/destroy component rò subscription, không coi đó là “khác biệt nhỏ chấp nhận được”.

## 24. Quy trình di trú theo từng giai đoạn, có điểm kiểm tra

Không cần đổi tất cả trong một pull request. Một lộ trình giảm rủi ro:

1. **Giai đoạn 0 — Chốt hiện trạng.** Vẽ state ownership, DI scope, API flows, selectors/projectors và các request policy. Ghi lại contract VM và hành vi theo user/tenant.
2. **Giai đoạn 1 — Bịt lỗ hổng.** Thêm tests cho response đến ngược thứ tự, logout khi pending, query đổi trước submit, 404/network failure và route reuse. Không migration khi baseline chưa kiểm soát được các case ấy.
3. **Giai đoạn 2 — Trích logic thuần.** Chuyển `deriveRows`, `deriveSelected` và `deriveVm` thành hàm độc lập; cả hai triển khai dùng chung cùng một bộ test.
4. **Giai đoạn 3 — Thử adapter nhỏ.** Trong một component, dùng `toSignal(vm$)` nếu có nhu cầu. Nếu đã giải quyết vấn đề UX/code, có thể dừng tại đây.
5. **Giai đoạn 4 — Spike SignalStore cô lập.** Viết SignalStore trong một nhánh/feature thử nghiệm, cùng scope DI và cùng API parser. Test equivalence trước khi cho user dispatch vào nó.
6. **Giai đoạn 5 — Chọn một owner duy nhất.** Chuyển injection/call-site cho feature và ngắt pipeline cũ. Không để ComponentStore cũ và SignalStore mới đồng thời tự tải/sửa cùng `items`.
7. **Giai đoạn 6 — Validate và rollout.** Chạy contract tests, HTTP cancellation tests, DOM/e2e và đo performance. Có thể bật theo feature/route để dễ tắt nếu phát hiện hồi quy.
8. **Giai đoạn 7 — Dọn sau khi ổn định.** Xóa adapter/logic cũ không còn dùng và cập nhật conventions. Không xóa baseline/rollback path trước khi mức rủi ro đã được chấp nhận.

> **Chú ý về lộ trình:** Mỗi giai đoạn có thể kết thúc bằng quyết định **giữ ComponentStore**. “Đã tạo SignalStore spike” không đồng nghĩa phải deploy nó. Migration tốt có quyền dừng khi không có lợi ích đủ lớn.

### Định nghĩa “hoàn tất migration”

Migration chỉ hoàn tất khi:

- Đã xác định rõ **một authoritative state owner**.
- UI và API theo cùng contract input/output, không có yêu cầu phát HTTP đôi.
- Các test bắt buộc ở mục 25–28 đạt với phiên bản package của dự án.
- Không còn store/service cũ giữ subscription hoặc cache dữ liệu nhạy cảm vô tình.
- Documentation của feature phản ánh scope và cách sử dụng thực tế.
- Có đường debug/rollback rõ nếu user báo lỗi.

Đổi hết file extension hoặc đổi tất cả tên `vm$` thành `vm` **không phải tiêu chí hoàn tất**.

## 25. Unit test projector và parity VM của hai owner

Test đầu tiên **không cần Angular**: cùng input phải cho cùng kết quả dẫn xuất ở cả hai phương án.

```ts
// equipment-search.fixtures.ts — dữ liệu test của bài
export const e14: Equipment = {
  id: 'E-14',
  title: 'Xe đạp địa hình',
  cityId: 'HCM',
  available: true,
  pricePerDayVnd: 60000,
};
export const e27: Equipment = {
  id: 'E-27',
  title: 'Máy ảnh',
  cityId: 'HN',
  available: true,
  pricePerDayVnd: 120000,
};
export const e31: Equipment = {
  id: 'E-31',
  title: 'Ống kính',
  cityId: 'HCM',
  available: false,
  pricePerDayVnd: 45000,
};
export const e42: Equipment = {
  id: 'E-42',
  title: 'Máy khoan',
  cityId: 'HCM',
  available: true,
  pricePerDayVnd: 85000,
};
```

```ts
// equipment-search.projectors.spec.ts
describe('projector contract dùng chung', () => {
  it('lọc availability, sort giá và không mutate source', () => {
    const source = [e42, e31, e14];
    const before = source.map(item => item.id);
    const rows = deriveRows(source, true);

    expect(rows.map(item => item.id)).toEqual(['E-14', 'E-42']);
    expect(source.map(item => item.id)).toEqual(before);
  });

  it('selected theo toàn bộ items không phụ thuộc onlyAvailable', () => {
    const state: EquipmentSearchState = {
      ...initialSearchState,
      scopeEpoch: 7,
      sessionActive: true,
      draft: { text: '', cityId: 'HCM' },
      applied: { text: '', cityId: 'HCM' },
      onlyAvailable: true,
      items: [e14, e31, e42],
      selectedId: 'E-31',
      phase: { kind: 'success', requestId: 1 },
    };

    const vm = deriveVm(state);
    expect(vm.rows.map(item => item.id)).toEqual(['E-14', 'E-42']);
    expect(vm.count).toBe(2);
    expect(vm.selected?.title).toBe('Ống kính');
    expect(vm.emptyReason).toBeNull();
  });

  it('không gọi empty khi request chưa thành công', () => {
    const state: EquipmentSearchState = {
      ...initialSearchState,
      scopeEpoch: 7,
      sessionActive: true,
      phase: { kind: 'loading', requestId: 2 },
    };

    expect(deriveVm(state).emptyReason).toBeNull();
    expect(deriveVm(state).rows).toEqual([]);
  });

  it('phân biệt tập API rỗng với bị lọc hết', () => {
    const base: EquipmentSearchState = {
      ...initialSearchState,
      scopeEpoch: 7,
      sessionActive: true,
      phase: { kind: 'success', requestId: 3 },
    };
    expect(deriveVm(base).emptyReason).toBe('no-data');
    expect(deriveVm({
      ...base,
      items: [e31],
      onlyAvailable: true,
    }).emptyReason).toBe('no-available-matches');
  });
});
```

### So sánh hai store chạy trên cùng API giả

Trong một test **cô lập** (không đưa cả hai vào production), tạo hai instances với cùng service fake:

```ts
// equipment-search.parity.spec.ts
import { TestBed } from '@angular/core/testing';
import { firstValueFrom, of } from 'rxjs';

describe('migration VM parity', () => {
  it('ComponentStore vm$ và SignalStore vm() có cùng output', async () => {
    const api = {
      search: jasmine.createSpy('search')
        .and.callFake((criteria: SearchCriteria) =>
          of(criteria.cityId === 'HCM'
            ? [e14, e31, e42]
            : [e27])
        ),
    };

    TestBed.configureTestingModule({
      providers: [
        EquipmentSearchComponentStore,
        EquipmentSearchSignalStore,
        { provide: EquipmentSearchApi, useValue: api },
      ],
    });

    const legacy = TestBed.inject(EquipmentSearchComponentStore);
    const migrated = TestBed.inject(EquipmentSearchSignalStore);

    legacy.applyVerifiedSession(7, true);
    migrated.applyVerifiedSession(7, true);

    const criteria: SearchCriteria = { text: '', cityId: 'HCM' };
    legacy.setCriteria(criteria);
    migrated.setCriteria(criteria);
    legacy.setOnlyAvailable(true);
    migrated.setOnlyAvailable(true);

    legacy.reload();
    migrated.reload();

    legacy.selectItem('E-31');
    migrated.selectItem('E-31');

    const originalVm = await firstValueFrom(legacy.vm$);
    const signalVm = migrated.vm();

    expect(originalVm).toEqual(signalVm);
    expect(signalVm.rows.map(row => row.id))
      .toEqual(['E-14', 'E-42']);
    expect(signalVm.selected?.id).toBe('E-31');
    expect(api.search).toHaveBeenCalledTimes(2);
  });
});
```

Đây là **test so sánh**, nên cố ý có hai calls API fake. **Production không được phát đôi** chỉ để giữ hai state owners đồng bộ. Test này chỉ xác minh **snapshot success**; vẫn cần HTTP, cancellation, scope và DOM tests để chứng minh các state transitions quan trọng cũng tương đương.

Nếu dự án dùng Jest/Vitest thay vì Jasmine, thay spy/matcher tương ứng. Trong code production, không bắt buộc trả về object VM có cùng tham chiếu; yêu cầu là **cùng semantics và cấu trúc dữ liệu**, có thể so `toEqual`.

## 26. Test HTTP và cancellation của bản migration

Một bản migration có thể qua test `deriveVm` nhưng lại sai khi HTTP về ngược thứ tự. Vì vậy **HTTP testing phải kiểm tra subscription thật**, không chỉ state cuối.

```ts
// equipment-search.signal-store.http.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('SignalStore search HTTP contract', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        EquipmentSearchSignalStore,
        EquipmentSearchApi,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('query mới thay GET cũ, không phát kết quả cũ', () => {
    const store = TestBed.inject(EquipmentSearchSignalStore);
    const http = TestBed.inject(HttpTestingController);
    store.applyVerifiedSession(7, true);

    store.setCriteria({ text: 'xe', cityId: 'HCM' });
    store.reload();
    const first = http.expectOne(req =>
      req.url === '/api/equipment/search'
      && req.params.get('q') === 'xe'
      && req.params.get('city') === 'HCM'
    );
    expect(store.phase().kind).toBe('loading');

    // Thay điều kiện khi GET cũ còn đang chạy.
    store.setCriteria({ text: 'máy', cityId: 'HN' });
    expect(first.cancelled).toBeTrue();
    expect(store.phase().kind).toBe('idle');
    expect(store.items()).toEqual([]);

    store.reload();
    const second = http.expectOne(req =>
      req.url === '/api/equipment/search'
      && req.params.get('q') === 'máy'
      && req.params.get('city') === 'HN'
    );
    second.flush([e27]);

    expect(store.vm().phase.kind).toBe('success');
    expect(store.vm().rows.map(item => item.id)).toEqual(['E-27']);
    expect(store.vm().applied?.cityId).toBe('HN');
    http.verify({ ignoreCancelled: true });
  });

  it('một HTTP lỗi không giết khả năng reload', () => {
    const store = TestBed.inject(EquipmentSearchSignalStore);
    const http = TestBed.inject(HttpTestingController);
    store.applyVerifiedSession(7, true);
    store.setCriteria({ text: '', cityId: 'HCM' });

    store.reload();
    http.expectOne(req =>
      req.url === '/api/equipment/search'
      && req.params.get('city') === 'HCM'
    ).flush(
      { message: 'Lỗi máy chủ' },
      { status: 503, statusText: 'Service Unavailable' },
    );

    expect(store.vm().phase.kind).toBe('error');
    expect(store.vm().rows).toEqual([]);

    store.reload();
    http.expectOne(req =>
      req.url === '/api/equipment/search'
      && req.params.get('city') === 'HCM'
    ).flush([e14, e31, e42]);

    expect(store.vm().phase.kind).toBe('success');
    expect(store.vm().count).toBe(3);
    http.verify();
  });

  it('đổi session hủy GET và không cho reload khi signed-out', () => {
    const store = TestBed.inject(EquipmentSearchSignalStore);
    const http = TestBed.inject(HttpTestingController);
    store.applyVerifiedSession(7, true);
    store.reload();
    const pending = http.expectOne(req =>
      req.url === '/api/equipment/search'
    );

    store.applyVerifiedSession(8, false);
    expect(pending.cancelled).toBeTrue();
    expect(store.scopeEpoch()).toBe(8);
    expect(store.sessionActive()).toBeFalse();
    expect(store.items()).toEqual([]);
    expect(store.vm().phase.kind).toBe('idle');

    store.reload();
    http.expectNone(req =>
      req.url === '/api/equipment/search'
    );
    http.verify({ ignoreCancelled: true });
  });

  it('payload không hợp đồng chuyển sang INVALID_RESPONSE', () => {
    const store = TestBed.inject(EquipmentSearchSignalStore);
    const http = TestBed.inject(HttpTestingController);
    store.applyVerifiedSession(7, true);
    store.reload();

    http.expectOne(req =>
      req.url === '/api/equipment/search'
    ).flush({
      wrongShape: true,
    });

    expect(store.vm().phase).toEqual({
      kind: 'error',
      requestId: 1,
      reason: 'INVALID_RESPONSE',
    });
    http.verify();
  });
});
```

**Cách đọc test:** `first.cancelled === true` chứng minh HTTP client **đã unsubscribe** khi query đổi, không chứng minh backend chưa nhận GET. Không gọi `flush` cho request đã hủy để giả lập một response mà Angular không thể gửi tới subscriber cũ. Nếu cần kiểm tra callback bên ngoài HTTP, tạo test riêng dispatch một outcome sai `requestId/epoch` vào reducer/updater hoặc mock SDK không hỗ trợ cancel.

Khi so sánh với ComponentStore cũ, **chạy cùng kịch bản**: HCM/xe pending → đổi HN/máy → GET đầu bị cancel → HN/máy success. Khác biệt về Observable vs Signal không được đổi số lượng GET hoặc trạng thái người dùng nhìn thấy.

### Test trạng thái ngược thứ tự bằng fake Observable

Một fake API dùng `Subject` giúp xác minh effect không nhận emission sau unsubscribe:

```ts
import { Subject } from 'rxjs';

const old$ = new Subject<readonly Equipment[]>();
const newest$ = new Subject<readonly Equipment[]>();
const api = {
  search: jasmine.createSpy('search').and.returnValues(
    old$.asObservable(),
    newest$.asObservable(),
  ),
};

// Trong TestBed test riêng, provide EquipmentSearchSignalStore và
// { provide: EquipmentSearchApi, useValue: api }.
const store = TestBed.inject(EquipmentSearchSignalStore);
store.applyVerifiedSession(7, true);
store.setCriteria({ text: 'xe', cityId: 'HCM' });
store.reload();
store.setCriteria({ text: 'máy', cityId: 'HN' });
store.reload();

expect(old$.observers.length).toBe(0);
old$.next([e14]); // Inner cũ không còn subscriber.
expect(store.vm().phase.kind).toBe('loading');

newest$.next([e27]);
newest$.complete();
expect(store.vm().rows.map(item => item.id)).toEqual(['E-27']);
```

Đây là **mảnh code nằm trong một spec có setup TestBed**, không phải toàn bộ spec độc lập. Điều cần chứng minh là *một query cũ không còn quyền quyết định VM*.

## 27. Kiểm thử DOM và ranh giới DI sau migration

Kiểm thử store thuần không chứng minh Angular template `OnPush` đang đọc đúng instance. Một preview component nhỏ giúp test từ method đến DOM:

```ts
// equipment-search-preview.component.ts — component test tối giản
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

@Component({
  selector: 'app-equipment-search-preview',
  standalone: true,
  providers: [EquipmentSearchSignalStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button"
            [disabled]="!store.vm().canSearch"
            (click)="store.reload()">Tải</button>

    @if (store.vm(); as vm) {
      @switch (vm.phase.kind) {
        @case ('loading') { <p role="status">Đang tải...</p> }
        @case ('error') { <p role="alert">Lỗi tải.</p> }
        @case ('success') {
          <p>Tìm thấy {{ vm.count }} thiết bị.</p>
          @for (item of vm.rows; track item.id) {
            <article>{{ item.title }}</article>
          }
        }
      }
    }
  `,
})
export class EquipmentSearchPreviewComponent {
  readonly store = inject(EquipmentSearchSignalStore);
}
```

```ts
// equipment-search-preview.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('SignalStore migration DOM', () => {
  it('OnPush hiển thị dữ liệu mới và clear khi đổi scope', async () => {
    await TestBed.configureTestingModule({
      imports: [EquipmentSearchPreviewComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(
      EquipmentSearchPreviewComponent
    );
    const store = fixture.debugElement.injector
      .get(EquipmentSearchSignalStore);
    const http = TestBed.inject(HttpTestingController);

    store.applyVerifiedSession(7, true);
    store.setCriteria({ text: '', cityId: 'HCM' });
    store.setOnlyAvailable(true);
    fixture.detectChanges();

    const button = (fixture.nativeElement as HTMLElement)
      .querySelector('button')!;
    button.click();
    http.expectOne(req =>
      req.url === '/api/equipment/search'
      && req.params.get('city') === 'HCM'
    ).flush([e14, e31, e42]);

    await fixture.whenStable();
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text()).toContain('Tìm thấy 2 thiết bị');
    expect(text()).toContain('Xe đạp địa hình');
    expect(text()).toContain('Máy khoan');
    expect(text()).not.toContain('Ống kính');

    store.applyVerifiedSession(8, false);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(text()).not.toContain('Xe đạp địa hình');
    expect(button.disabled).toBeTrue();

    fixture.destroy();
    http.verify();
  });
});
```

Test này chủ động lấy store từ **injector của component**, không lấy nhầm một root singleton khác. `whenStable()/detectChanges()` làm điểm đồng bộ DOM; không giả định một lần `patchState` tự render ngay trước câu lệnh tiếp theo.

### Hai panel độc lập không được dùng chung state

Nếu dashboard chứa hai instance `EquipmentSearchPreviewComponent` và mỗi instance có `providers: [EquipmentSearchSignalStore]`, thì:

```ts
// Trích đoạn assertion từ test host có hai preview components.
const panels = hostFixture.debugElement.queryAll(
  By.directive(EquipmentSearchPreviewComponent)
);
const storeA = panels[0].injector.get(EquipmentSearchSignalStore);
const storeB = panels[1].injector.get(EquipmentSearchSignalStore);

expect(storeA).not.toBe(storeB);
storeA.setCriteria({ text: 'xe', cityId: 'HCM' });
expect(storeB.draft().text).toBe('');
```

`By` ở đây được import từ `@angular/platform-browser`, `hostFixture` là fixture của host test đã render hai panel. Đây là **trích đoạn minh họa**, không phải một bài test có thể chạy độc lập ngoài setup. Phép so này phát hiện regression **DI scope** mà test một store instance không thể thấy.

### Destroy khi request còn pending

Nếu SignalStore được provide ở preview component và `rxMethod` gắn vào injection context ấy, hủy component trong lúc GET còn pending phải teardown subscription:

```ts
// Trong một test riêng với cùng providers HttpTestingController.
const fixture = TestBed.createComponent(EquipmentSearchPreviewComponent);
const store = fixture.debugElement.injector.get(EquipmentSearchSignalStore);
const http = TestBed.inject(HttpTestingController);

store.applyVerifiedSession(7, true);
store.reload();
const pending = http.expectOne(req =>
  req.url === '/api/equipment/search'
);

fixture.destroy();
expect(pending.cancelled).toBeTrue();
http.verify({ ignoreCancelled: true });
```

Nếu một migration vô ý chuyển store thành `providedIn:'root'`, destroy component không còn đảm bảo dọn request theo component. Kết quả test sẽ thay đổi, cho thấy **chuyển scope provider** không phải một chi tiết cú pháp.

## 28. Những dấu hiệu migration sai và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Template chuyển sang Signals nhưng cả store cũ và mới cùng gọi GET | Hai authoritative owners | Chỉ dùng adapter đọc hoặc chọn một owner |
| App có `vm()` nhưng vẫn có nhiều `subscribe()` thủ công trong component | Chuyển cú pháp, chưa sửa lifecycle | Dùng một `toSignal(vm$)`, `AsyncPipe` hoặc method có owner |
| `toSignal` được gọi trong `computed` | Tạo subscription trong phép dẫn xuất | Khai báo `toSignal` một lần ở injection context |
| Đổi từ khóa nhưng kết quả cũ hiện dưới nhãn từ khóa mới | Trộn `draft` với `applied` | Tách snapshot truy vấn và điều kiện đang nhập |
| Query A trả sau B, ghi đè B | Bỏ `switchMap` hoặc guard request | Khôi phục cancellation + requestId |
| Hủy request nhưng phase vẫn loading mãi | Không có transition khi cancel không có request thay thế | Reset phase hoặc trạng thái cancelled theo hợp đồng |
| Một lỗi GET khiến chức năng search ngừng hoạt động | Bắt lỗi sai cấp | Inner `catchError/tapResponse`, test reload sau lỗi |
| User B nhìn kết quả tenant A | Scope/store cache không reset | Invalidate request, state và cache theo ngữ cảnh |
| GET của E-27 hủy GET E-14 | Một `switchMap` toàn cục cho nhiều entity | Chọn lane theo ID hoặc store instance riêng |
| Nhiều child nhìn query khác nhau | Child mỗi nơi provide một store | Provide ở feature shell chung |
| Hai panel độc lập lại thay query của nhau | Scope provider quá cao | Provide tại mỗi panel |
| UI render nhiều lần hơn sau migration | Computed/input tạo object mới, hoặc adapters thừa | Profile, giữ reference ổn định, giảm bridge không cần |
| Component bị destroy nhưng HTTP còn active | Store chuyển sang root scope hoặc subscribe ngoài owner | Sửa DI scope và teardown |
| SSR gọi GET hai lần | Auto-load hook/constructor mới | Thiết kế data-fetching/hydration có chủ đích |
| Route Back/Forward hiển thị sai bộ lọc | URL và store đều writable không có điều phối | Chọn Router hoặc Store làm nguồn query |
| `visibleCount` là field mutable, lệch rows | Nhân bản dữ liệu dẫn xuất | Dùng `computed` hoặc selector thuần |
| Form validity mất sau khi đưa toàn bộ vào store | Thay FormGroup bằng nhiều fields không có contract | Giữ form cho input/validation, store cho workflow |
| NgRx actions bị xóa, DevTools mất luồng quan trọng | Di trú vượt quá feature boundary | Giữ global Store/Effects hoặc thay bằng tracing có kiểm chứng |
| Backend POST bị gọi lại/hủy nhầm | Sao chép latest-wins GET sang tác vụ ghi | Thiết kế idempotency, queue, xác nhận server |
| Test cũ toàn pass nhưng user thấy lỗi | Chỉ test projector, bỏ HTTP/DOM/scope | Viết contract và integration tests xuyên ranh giới |
| “Tối ưu” code ngắn hơn nhưng tăng số adapter | Không đo migration cost | So sánh net complexity, giữ phiên bản đơn giản hơn |

### Những việc không nên làm trong cùng một pull request

Không đồng thời **đổi state model**, **di trú thư viện**, **thay REST API**, **thay UX loading** và **đổi Angular Router strategy** nếu không có yêu cầu buộc làm chung. Các thay đổi ấy làm khó xác định lỗi: test fail vì signal scheduling, vì endpoint mới hay vì một invariant đã đổi?

Hợp lý hơn là trích projectors và bổ sung tests trước; sau đó đổi một owner; rồi mới cân nhắc thay workflow. Nếu cần thay nhiều thứ cùng lúc, phải có acceptance criteria cho **từng thay đổi**, không coi đó chỉ là “migration kỹ thuật”.

## 29. Bài tập thực hành: ra quyết định cho ba feature

Một nhóm Angular đang lập kế hoạch nâng cấp từ ComponentStore sang các APIs dựa trên Signals. Ba feature sau **độc lập**, không cộng số liệu hoặc trạng thái của chúng:

| Feature | Cách dùng hiện tại | Yêu cầu mới |
|---|---|---|
| **A — Tooltip thiết bị** | Component có boolean `isOpen` | Chỉ mở/đóng; không HTTP; không cần chia sẻ |
| **B — Search thiết bị** | ComponentStore `vm$` + Effect GET | Filters/results/summary chung route, có cancellation, lỗi, đổi tenant |
| **C — Quản lý yêu cầu thuê** | NgRx Store/Actions/Reducers/Effects | Nhiều route theo dõi action, POST có idempotency và audit |

Với feature B, dữ liệu minh họa được backend xác thực trả về:

| ID | Tên | Thành phố | Available | Giá VND/ngày |
|---|---|---|---|---:|
| `E-14` | Xe đạp địa hình | HCM | Có | 60.000 |
| `E-27` | Máy ảnh | HN | Có | 120.000 |
| `E-31` | Ống kính | HCM | Không | 45.000 |
| `E-42` | Máy khoan | HCM | Có | 85.000 |

**Luồng sự kiện của B:**

```text
S0: Session epoch 7 được xác minh, feature active.
S1: Nhập query text='xe', cityId='HCM'; gọi reload -> req-1.
S2: Chưa có kết quả req-1, đổi cityId='HN'.
S3: Gọi reload -> req-2.
S4: Backend cho req-2 trả E-27.
S5: Một SDK callback cũ cố gửi kết quả req-1.
S6: Session chuyển sang epoch 8 (user đăng xuất).
```

Đây là một luồng mô phỏng để xác định **kết quả nào còn quyền hiển thị**. Ở S4, kết quả E-27 thuộc HN với `available=true`; không được ghép thêm E-14/E-42 từ query HCM vào response hiện hành.

### Phần A — Chọn kiến trúc và giải thích

1. Với A, chọn giữa `signal(false)` tại component, ComponentStore và SignalStore. Nêu **lý do**, không chỉ tên thư viện.
2. Với B, đề xuất hai phương án tối thiểu: (i) giữ ComponentStore nhưng UI dùng Signals; (ii) di trú toàn bộ feature sang SignalStore. Khi nào mỗi phương án có lợi?
3. Với C, liệu yêu cầu dùng Signals trong một component mới có buộc bỏ NgRx Store/Effects không? Nếu cần Signal view adapter, nó nên làm gì và **không** nên làm gì?
4. Feature B có hai search panel độc lập trên dashboard. Store nên được provide ở dashboard, mỗi panel, hay root?
5. Trường hợp B có ba child cùng nhìn **một search** (filters/results/summary). Nơi nào nên provide store?

### Phần B — Bảo toàn contract của feature B

6. Khai báo `SearchCriteria`, `SearchPhase` và `EquipmentSearchState` theo bài. Vì sao cần cả `draft` và `applied`?
7. Viết một `deriveRows(items, onlyAvailable)` thuần; với HCM/available, có những ID nào, sắp giá tăng ra sao?
8. Viết `deriveVm` phân biệt idle/loading/success/error và selected item theo ID. Khi nào được hiển thị thông báo empty?
9. Viết ComponentStore `vm$` trả `Observable<EquipmentSearchVm>`; viết phiên bản view dùng `toSignal(vm$)` một lần.
10. Viết SignalStore dùng `withState`, `withComputed`, `withMethods`, `rxMethod`; giữ cùng `EquipmentSearchVm` và cùng projector.
11. Tại S2, chỉ `patchState({draft})` mà không hủy req-1 có thể gây lỗi gì? Viết chính sách cancel và state transition phù hợp.
12. Tại S4/S5, request nào được commit? Điều kiện cần kiểm tra ở reducer/updater hoặc trước `patchState` là gì?
13. Tại S6, nếu một Promise từ scope 7 giải quyết sau logout, cần guard gì ngoài việc cố unsubscribe?

### Phần C — Vòng đời, SSR, nguồn dữ liệu

14. Feature B nằm trong route có thể được reuse. Vì sao không được giả định mỗi lần đổi URL store bị destroy?
15. Nếu query được phản ánh trong URL, hãy chọn URL hay Store làm nguồn sự thật và thiết kế chiều dữ liệu.
16. Nếu search dùng Reactive Forms có async validation, tại sao không cần đưa mọi `FormControl` vào SignalStore?
17. Nếu API chỉ trả 20 item của trang 1 trên tổng 800 item, có được dùng `vm.count=20` làm số tổng server không? Nêu metadata cần có.
18. Một `withHooks.onInit` mới tự gọi GET trong SSR. Có thể phát sinh những tác vụ trùng hoặc rủi ro nào?
19. Nếu API POST tạo yêu cầu thuê ở C bị timeout, có được dùng `switchMap` để hủy giao dịch cũ và coi như server chưa tạo đơn không?

### Phần D — Kiểm thử và quyết định cuối

20. Viết test projector E-14/E-42 theo HCM/available; test giữ E-31 selected khi item bị ẩn khỏi visible rows.
21. Viết test parity: ComponentStore `vm$` và SignalStore `vm()` nhận cùng kết quả API phải tương đương.
22. Dùng `HttpTestingController` kiểm tra req-1 bị hủy khi đổi query, req-2 vẫn active và kết quả HN hiện đúng.
23. Viết test HTTP 503 rồi retry thành công, bảo đảm luồng nhận lệnh sau lỗi không chết.
24. Viết test logout khi GET pending và test không gọi API khi `sessionActive=false`.
25. Viết test hai provider scopes: (a) cùng shell có nhiều child dùng chung store; (b) hai panel độc lập có store riêng.
26. Lập bảng so sánh before/after về số GET, hiện tượng lỗi thời, render, subscriptions và độ khó bảo trì. Bạn sẽ **giữ nguyên**, **adapter view** hay **di trú hoàn toàn** nếu kết quả ngang nhau nhưng code mới thêm nhiều adapter?
27. Nêu ba điều kiện dừng/rollback nếu migration gặp lỗi trong staging hoặc rollout.

### Tự đối chiếu kết quả

**Feature A:** một `signal(false)` là đủ vì state chỉ thuộc một component, không I/O hoặc workflow chia sẻ. **Feature C:** giữ NgRx Store/Effects nếu action log, event contracts và idempotency đang là yêu cầu hệ thống; một component có thể đọc selector qua adapter Signals mà không tự tạo owner thứ hai.

**Feature B:** nếu nhu cầu chỉ là template dùng `computed`, phương án **ComponentStore + `toSignal(vm$)`** có phạm vi thay đổi nhỏ hơn. Di trú **SignalStore** hợp lý khi muốn chuẩn hóa owner/methods ở cấp feature và có đủ tests chứng minh tương đương. Store được provide ở **mỗi panel** nếu hai panel độc lập; ở **shell cha chung** nếu filters/results/summary là một workflow.

**Luồng S1–S6:** req-1 thuộc HCM, req-2 thuộc HN. Khi draft đổi ở S2, hủy req-1 và trả về idle; S3 mở req-2; S4 chỉ commit E-27. Callback req-1 ở S5 không được ghi đè vì request ID không còn hiện hành. S6 đổi epoch 8, hủy request, reset items và không chấp nhận outcome epoch 7. **Request ID, scope epoch và phase loading** là những guard cần phối hợp.

**Kết quả theo bộ lọc:** HCM/available có **E-14 (60.000), E-42 (85.000)**, count **2**. E-31 không available nhưng có thể vẫn là selected item nếu selectedId theo toàn bộ results. Trạng thái loading/error với `items=[]` **không phải** bằng chứng server không có dữ liệu; empty chỉ có nghĩa sau success. Với server paging, tổng số lấy từ metadata `totalCount` của API, không từ `rows.length`.

**Đo lường:** nếu tính đúng và performance tương đương, code mới lại tăng số adapters/owners, thì **giữ hiện trạng hoặc chọn adapter nhỏ** thường có lý hơn migration toàn bộ. Một regression về quyền dữ liệu, request cancellation hoặc HTTP error resilience là điều kiện dừng bắt buộc, không đánh đổi lấy cú pháp gọn.

## 30. Ghi nhớ

**Đánh giá di trú bắt đầu từ contract, không bắt đầu từ tên thư viện.** ComponentStore tốt không cần bị thay chỉ vì Signals tồn tại. Nếu UI cần Signal, hãy thử **`toSignal(vm$)` ở một ranh giới đọc ổn định** trước. Nếu feature cần thay cách sở hữu state, SignalStore có thể tổ chức `withState`, `withComputed`, `withMethods` và `rxMethod`, nhưng phải giữ đúng state transitions, concurrency, DI scope và quyền truy cập.

Hãy tách ba câu hỏi: **Dữ liệu nguồn thuộc ai? Giao diện đọc bằng gì? Luồng bất đồng bộ được điều phối thế nào?** `Observable` và RxJS vẫn hữu ích với HTTP, event streams, hủy và retry; `computed` phù hợp với phép dẫn xuất đồng bộ từ các Signal; cả hai có thể cùng tồn tại mà không cần chuyển đổi qua lại liên tục.

Cuối cùng, migration chỉ thành công khi **có một source of truth**, query và scope đúng, kết quả lỗi thời bị chặn, HTTP lỗi không phá luồng, component/route dọn subscription đúng lúc và tests chứng minh VM/UI không hồi quy. Quyết định **giữ**, **thêm adapter** hay **chuyển hẳn owner** đều có thể đúng; giá trị nằm ở sự đơn giản, tính đúng và khả năng duy trì được kiểm chứng trong dự án thực.
