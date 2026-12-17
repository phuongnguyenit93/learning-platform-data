# Xử lý trạng thái không hợp lệ hoặc thiếu dữ liệu trong giá trị dẫn xuất

> **Chương:** Giá trị dẫn xuất  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, `computed()` giúp tính trạng thái từ một hoặc nhiều Signal, còn `linkedSignal()` hỗ trợ trạng thái có thể ghi nhưng cần được điều chỉnh lại khi nguồn thay đổi. Hai cơ chế này đặc biệt hữu ích khi một màn hình chọn sản phẩm, tài khoản hoặc gói dịch vụ theo dữ liệu vừa tải từ API. Tuy nhiên, dữ liệu có thể **chưa tải xong**, **tải lỗi**, **rỗng**, **thiếu trường bắt buộc** hoặc khiến lựa chọn cũ **không còn hợp lệ**. Một phép dẫn xuất được viết sơ sài có thể hiển thị số 0 gây hiểu nhầm, truy cập `undefined` hoặc giữ mã phần tử đã bị xóa.

Bài học tập trung vào cách biểu diễn các tình huống đó như một phần hợp đồng trạng thái, để phép dẫn xuất an toàn, UI phân biệt được các nguyên nhân và việc cập nhật vẫn có thể kiểm thử. Đây là một phần của `ANGULAR_REACTIVE_PROGRAMMING`: kết hợp trạng thái đồng bộ từ Signals với kết quả bất đồng bộ của RxJS, giới hạn quyền ghi và kiểm tra các chuyển đổi trạng thái.

## 1. Không gom mọi tình huống thiếu dữ liệu thành một giá trị mặc định

Xét dashboard hiển thị gói dịch vụ đang chọn. Khi `selectedPlan()` trả về `null`, có thể đang xảy ra nhiều tình huống rất khác nhau:

| Tình huống | Ý nghĩa | Cách phản hồi phù hợp |
| --- | --- | --- |
| Chưa có thao tác tải | Chưa phát yêu cầu | Hiển thị hướng dẫn hoặc chờ hành động |
| Đang tải | Chưa biết dữ liệu cuối cùng | Hiển thị loading, tránh kết luận “không có gói” |
| Tải thất bại | Không có kết quả đáng tin cậy | Hiển thị lỗi và phương án thử lại |
| Tải thành công nhưng danh sách rỗng | Không có dữ liệu đáp ứng điều kiện | Hiển thị empty state |
| Danh sách có dữ liệu nhưng không mục nào hợp lệ | Các mục không đáp ứng quy tắc nghiệp vụ | Giải thích điều kiện lọc hoặc thông báo hết lựa chọn |
| Mã đã chọn không tồn tại trong nguồn mới | Lựa chọn trở nên lỗi thời | Reset, tự chọn mục hợp lệ hoặc yêu cầu chọn lại |
| Dữ liệu thiếu trường bắt buộc | Phản hồi sai hợp đồng | Xử lý lỗi xác thực dữ liệu, không âm thầm tính toán sai |

**Thiếu dữ liệu** không giống **giá trị bằng 0**. Giá `0` có thể hợp lệ cho gói miễn phí; `false` có thể là trạng thái hợp lệ; mảng `[]` chỉ thực sự có nghĩa “không có mục” sau khi truy vấn đã thành công.

Ví dụ anti-pattern:

```ts
const total = computed(() => report()?.total ?? 0);
```

Nếu `report() === null` vì request chưa trả lời, UI vẫn hiển thị `0` như thể đã tính xong. Với dashboard tài chính, số này dễ bị hiểu nhầm là dữ liệu xác thực. Có hai hướng sửa: giữ kết quả nullable như `number | null` và hiển thị trạng thái riêng, hoặc dẫn xuất một **view state** có nhãn rõ ràng như `loading`, `error` và `ready`.

## 2. Biểu diễn trạng thái tải bằng discriminated union

Thay vì dùng ba biến `isLoading`, `error` và `data` độc lập (có thể tạo tổ hợp mâu thuẫn), dùng một union với thuộc tính phân biệt:

```ts
export type LoadState<T> =
  | { readonly status: 'idle' }
  | { readonly status: 'loading' }
  | { readonly status: 'success'; readonly data: T }
  | { readonly status: 'error'; readonly message: string };

export interface Plan {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
  readonly available: boolean;
}

type PlansState = LoadState<readonly Plan[]>;
```

Trong nhánh `success`, TypeScript biết có `data`. Ở nhánh `loading` hoặc `error`, không thể tùy tiện lấy `state.data[0]`. Sự phân biệt này loại bỏ nhiều truy cập không an toàn ngay khi biên dịch.

Không cần viết `data?: T` trong mọi nhánh: cách đó vẫn cho phép trạng thái `{ status: 'success', data: undefined }` nếu thiết kế kiểu không chặt, và buộc tất cả nơi đọc đều đoán dữ liệu đã sẵn sàng hay chưa. Mỗi nhánh nên mang đúng thông tin cần thiết.

Một `computed()` an toàn dùng narrowing rõ ràng:

```ts
import { computed, signal } from '@angular/core';

const plansState = signal<PlansState>({ status: 'idle' });

const availablePlans = computed<readonly Plan[]>(() => {
  const current = plansState();
  if (current.status !== 'success') return [];
  return current.data.filter(plan => plan.available);
});

const totalAvailablePrice = computed<number | null>(() => {
  const current = plansState();
  if (current.status !== 'success') return null;

  return current.data
    .filter(plan => plan.available)
    .reduce((sum, plan) => sum + plan.priceCents, 0);
});
```

`availablePlans()` là một danh sách hỗ trợ thao tác kỹ thuật; khi chưa thành công, nó trả `[]` để consumer không gặp lỗi. Tuy nhiên, **không được dùng riêng danh sách này để quyết định “dữ liệu đã tải xong và rỗng”**. Chỉ khi `plansState().status === 'success'` mới biết `[]` thực sự là kết quả. Với `totalAvailablePrice()`, `null` diễn đạt “chưa có con số đủ tin cậy”; `0` trong nhánh `success` là kết quả hợp lệ.

### `??`, `?.` và giá trị falsy

```ts
const selectedAmount = signal<number | null>(0);

const wrong = computed(() => selectedAmount() || 999);
const correct = computed(() => selectedAmount() ?? 999);

console.log(wrong());   // 999: mất giá trị 0 hợp lệ.
console.log(correct()); // 0: giữ được giá trị 0.
```

Toán tử `??` chỉ thay thế khi vế trái là `null` hoặc `undefined`. Toán tử `||` còn thay cả `0`, `false` và chuỗi rỗng. `?.` giúp tránh truy cập thuộc tính trên `null`/`undefined`, nhưng không chứng minh các trường có đúng định dạng nghiệp vụ. Một giá trị `NaN`, `-100` hoặc ngày tháng sai định dạng vẫn cần được xác thực riêng.

## 3. Phân biệt vai trò của `computed()` và `linkedSignal()`

| Đặc điểm | `computed()` | `linkedSignal()` |
| --- | --- | --- |
| Giá trị phụ thuộc nguồn | Có, tính lại theo dependency | Có, tính lại khi source thay đổi |
| Consumer có thể gọi `set()` | Không | Có, nếu được cấp `WritableSignal` |
| Dùng khi | Số lượng, tổng tiền, danh sách lọc, nội dung hiển thị | Lựa chọn mặc định nhưng cho phép người dùng chọn khác |
| Khi nguồn thay đổi | Giá trị được dẫn xuất theo quy tắc hiện tại | Có thể giữ lựa chọn cũ nếu còn hợp lệ hoặc tạo lựa chọn mới |
| Rủi ro cần xử lý | Thiếu dữ liệu, division by zero, trường sai | Lựa chọn lỗi thời, reset vô ý, trỏ tới item không tồn tại |

Ví dụ `computed()` không thích hợp cho lựa chọn thủ công:

```ts
const options = signal(['Tiêu chuẩn', 'Nhanh']);
const selected = computed(() => options()[0] ?? null);

// Người dùng không thể dùng selected.set('Nhanh').
```

Ngược lại, nếu dùng `signal(options()[0])` một lần, lựa chọn sẽ không tự thích ứng khi danh sách options đổi. `linkedSignal()` giải quyết tình huống giữa hai cực đó:

```ts
import { linkedSignal, signal } from '@angular/core';

const options = signal<readonly string[]>(['Tiêu chuẩn', 'Nhanh']);

const selectedOption = linkedSignal<readonly string[], string | null>({
  source: options,
  computation: (items, previous) => {
    const lastChoice = previous?.value;
    if (lastChoice !== null && lastChoice !== undefined &&
        items.includes(lastChoice)) {
      return lastChoice;
    }
    return items[0] ?? null;
  }
});

selectedOption.set('Nhanh'); // Lựa chọn thủ công hợp lệ.
options.set(['Nhanh', 'Hỏa tốc']);
console.log(selectedOption()); // 'Nhanh': vẫn tồn tại nên được giữ.

options.set(['Tiêu chuẩn']);
console.log(selectedOption()); // 'Tiêu chuẩn': mục cũ bị loại.

options.set([]);
console.log(selectedOption()); // null: không còn lựa chọn.
```

Tham số `previous?.value` là **giá trị trước đó của linked signal**, kể cả sau khi consumer đã gọi `set()`. Ta chỉ giữ giá trị này nếu nó còn xuất hiện trong source mới. Trong quy tắc fallback, `items[0] ?? null` tạo kết quả xác định ngay cả khi mảng trống. Quy tắc “tự chọn mục đầu tiên” là quyết định của sản phẩm; với thanh toán hoặc thao tác nhạy cảm, có thể ưu tiên reset thành `null` để người dùng xác nhận lựa chọn mới.

**Giới hạn cần nhớ:** `linkedSignal` giúp đồng bộ tính hợp lệ theo dữ liệu nguồn **đang có**, nhưng không tự hiểu dữ liệu là đúng hay API response nào mới nhất. Xác thực dữ liệu và xử lý request cũ vẫn phải được thực hiện ở nơi tải dữ liệu.

## 4. Ví dụ Angular hoàn chỉnh: chọn gói từ danh sách thay đổi

Giả sử màn hình chọn gói có thể tải danh sách mới theo khu vực. Người dùng được chọn một gói còn khả dụng; khi API trả danh sách khác, nếu lựa chọn cũ vẫn còn thì giữ lại, nếu không thì chọn gói khả dụng đầu tiên. Trong lúc loading/error, không hiển thị lựa chọn cũ như thể đã được xác minh.

Định nghĩa view state để giao diện không phải đoán tình huống chỉ từ `selectedPlan() === null`:

```ts
type PlanView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'error'; readonly message: string }
  | { readonly kind: 'empty' }
  | { readonly kind: 'invalid'; readonly message: string }
  | {
      readonly kind: 'ready';
      readonly plans: readonly Plan[];
      readonly selected: Plan;
    };
```

Store giữ state và linked signal riêng tư, chỉ cấp quyền quan sát ra ngoài. Component không được tự đặt ID bất kỳ ngoài tập lựa chọn:

```ts
import { Injectable, computed, linkedSignal, signal } from '@angular/core';

@Injectable()
export class PlanSelectionStore {
  private readonly _load = signal<PlansState>({ status: 'idle' });
  readonly load = this._load.asReadonly();

  readonly availablePlans = computed<readonly Plan[]>(() => {
    const state = this._load();
    return state.status === 'success'
      ? state.data.filter(plan => plan.available)
      : [];
  });

  private readonly _selectedId =
    linkedSignal<readonly Plan[], string | null>({
      source: this.availablePlans,
      computation: (plans, previous) => {
        const oldId = previous?.value;
        if (oldId !== null && oldId !== undefined &&
            plans.some(plan => plan.id === oldId)) {
          return oldId;
        }
        return plans[0]?.id ?? null;
      }
    });

  readonly selectedId = this._selectedId.asReadonly();

  readonly selectedPlan = computed<Plan | null>(() => {
    const id = this.selectedId();
    if (id === null) return null;
    return this.availablePlans().find(plan => plan.id === id) ?? null;
  });

  readonly view = computed<PlanView>(() => {
    const state = this._load();
    switch (state.status) {
      case 'idle':
        return { kind: 'idle' };
      case 'loading':
        return { kind: 'loading' };
      case 'error':
        return { kind: 'error', message: state.message };
      case 'success': {
        const plans = this.availablePlans();
        if (plans.length === 0) return { kind: 'empty' };
        const selected = this.selectedPlan();
        if (selected === null) {
          // Lộ invariant bị vi phạm thay vì dùng ! hoặc giấu lỗi.
          return {
            kind: 'invalid',
            message: 'Không xác định được gói đang chọn.'
          };
        }
        return { kind: 'ready', plans, selected };
      }
    }
  });

  beginLoading(): void {
    this._load.set({ status: 'loading' });
  }

  loadSuccess(plans: readonly Plan[]): void {
    // Store giữ các object của riêng mình, không chia sẻ tham chiếu
    // mutable có thể vẫn được caller giữ.
    const copied = plans.map(plan => ({
      id: plan.id,
      name: plan.name,
      priceCents: plan.priceCents,
      available: plan.available
    }));
    this._load.set({ status: 'success', data: copied });
  }

  loadFailure(message: string): void {
    this._load.set({ status: 'error', message });
  }

  choosePlan(id: string): boolean {
    const current = this._load();
    if (current.status !== 'success') return false;
    const exists = current.data.some(
      plan => plan.id === id && plan.available
    );
    if (!exists) return false;
    this._selectedId.set(id);
    return true;
  }

  reset(): void {
    this._load.set({ status: 'idle' });
  }
}
```

Đoạn mã dùng `linkedSignal({ source, computation })` để kiểm tra sự tồn tại của ID mỗi khi tập gói khả dụng thay đổi. Trạng thái `availablePlans` được dẫn xuất bằng `computed`. `selectedId` ở ngoài store là Signal chỉ đọc; `choosePlan()` là đường ghi có xác minh. `view` diễn đạt cả loading, error, empty, ready và trường hợp invariant bị vi phạm, tránh truy cập bắt buộc kiểu `selectedPlan()!`.

Ở đây `beginLoading()` khiến `availablePlans()` trở thành `[]` và lựa chọn liên kết về `null`. Đó là **chính sách xóa lựa chọn trong lúc tải**. Nếu muốn giữ kết quả cũ trên màn hình trong lúc refresh, nên thiết kế trạng thái tải có `data` hiện có và `isRefreshing` riêng, đồng thời xác định rõ khi nào dữ liệu được xem là cũ/chưa xác minh. Đừng tùy tiện trộn kết quả của hai tài khoản hoặc hai phạm vi quyền truy cập.

### Hiển thị các trạng thái trong template

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-plan-picker',
  standalone: true,
  providers: [PlanSelectionStore],
  template: `
    @let vm = store.view();
    @switch (vm.kind) {
      @case ('idle') {
        <p>Hãy chọn khu vực để tải danh sách gói.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải gói...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('empty') {
        <p>Chưa có gói khả dụng cho lựa chọn hiện tại.</p>
      }
      @case ('invalid') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('ready') {
        <label for="plan">Gói</label>
        <select id="plan" [value]="vm.selected.id" (change)="onChoose($event)">
          @for (plan of vm.plans; track plan.id) {
            <option [value]="plan.id">{{ plan.name }}</option>
          }
        </select>
        <p>Giá: {{ vm.selected.priceCents }} xu</p>
      }
    }
  `
})
export class PlanPickerComponent {
  readonly store = inject(PlanSelectionStore);

  onChoose(event: Event): void {
    const selectedId = (event.target as HTMLSelectElement).value;
    this.store.choosePlan(selectedId);
  }
}
```

Store được cung cấp tại component nên mỗi instance của màn hình sở hữu lựa chọn riêng. Trong ứng dụng thật, một adapter/facade có thể gọi `beginLoading()`, `loadSuccess()` và `loadFailure()` theo kết quả API; template không tự quyết định kết quả HTTP. Giá `priceCents` được giữ ở đơn vị số nguyên, tránh sai số khi lưu tiền; cách định dạng hiển thị sẽ tùy đơn vị và ngôn ngữ sản phẩm.

## 5. Bảo toàn hay reset lựa chọn khi dữ liệu thay đổi?

Một lựa chọn vừa hợp lệ có thể trở nên không hợp lệ vì bị xóa, bị disable, chuyển khu vực hoặc chuyển tài khoản. Không có quy tắc fallback nào đúng cho mọi tính năng.

| Chính sách | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| Giữ nếu còn hợp lệ, nếu không chọn mục đầu | Tab hiển thị, bộ lọc xem dữ liệu | Chọn mặc định không gây tác dụng phụ quan trọng |
| Giữ nếu còn hợp lệ, nếu không trả `null` | Phương thức thanh toán, tài khoản nhận tiền | Người dùng phải xác nhận lại khi nguồn thay đổi |
| Luôn reset khi tập nguồn đổi | Form phụ thuộc mã tài khoản/khu vực | Ngay cả ID trùng nhau cũng không đủ bảo đảm cùng ý nghĩa |
| Giữ dữ liệu cũ trong lúc refresh, kiểm tra lại khi xong | Dashboard thông tin | Dữ liệu cũ chỉ mang tính tham khảo, có nhãn stale rõ ràng |

Ví dụ thay đổi chính sách `linkedSignal` để **buộc xác nhận lại khi ID cũ không còn hợp lệ**:

```ts
const manuallySelected = linkedSignal<readonly Plan[], string | null>({
  source: availablePlans,
  computation: (plans, previous) => {
    const oldId = previous?.value;
    return oldId !== null && oldId !== undefined &&
      plans.some(plan => plan.id === oldId)
      ? oldId
      : null;
  }
});
```

Đoạn này cố tình không chọn `plans[0]`. Nếu một giao dịch cần chọn gói hoặc tài khoản trước khi gửi, nên đặt thêm guard tại hành động cuối:

```ts
function canSubmit(plan: Plan | null): boolean {
  return plan !== null && plan.available;
}
```

**Lưu ý:** kiểm tra tính hợp lệ trong UI không thay thế kiểm tra phía server khi thực hiện giao dịch. Dữ liệu có thể đổi sau thời điểm người dùng chọn, và quyền thao tác không thể được bảo đảm chỉ bằng Signal trên client.

## 6. Dữ liệu không hợp lệ khác dữ liệu thiếu

TypeScript chỉ kiểm tra kiểu tại thời điểm phát triển; response HTTP thực tế có thể chứa `id` trống, giá âm, duplicate ID, giá `NaN` hoặc trường `available` không phải boolean. Nếu chuyển các bản ghi này thẳng vào store và áp dụng fallback, phép dẫn xuất có thể trông hợp lệ nhưng thực chất sai.

Nên kiểm tra tại **ranh giới nhận dữ liệu** trước khi gọi `loadSuccess()`. Ví dụ hàm kiểm tra một đối tượng:

```ts
function isPlan(value: unknown): value is Plan {
  if (typeof value !== 'object' || value === null) return false;
  const record = value as Record<string, unknown>;

  return typeof record['id'] === 'string' &&
    record['id'].trim().length > 0 &&
    typeof record['name'] === 'string' &&
    typeof record['priceCents'] === 'number' &&
    Number.isSafeInteger(record['priceCents']) &&
    (record['priceCents'] as number) >= 0 &&
    typeof record['available'] === 'boolean';
}

function parsePlans(payload: unknown): readonly Plan[] {
  if (!Array.isArray(payload) || !payload.every(isPlan)) {
    throw new Error('Dữ liệu gói không đúng định dạng.');
  }

  const ids = new Set<string>();
  for (const plan of payload) {
    if (ids.has(plan.id)) {
      throw new Error('Có ID gói bị trùng.');
    }
    ids.add(plan.id);
  }
  return payload.map(plan => ({ ...plan }));
}
```

Hàm này dùng `unknown` tại biên dữ liệu, kiểm tra trường bắt buộc và ID trùng trước khi công bố mảng kiểu `Plan[]`. Quy tắc ví dụ coi giá âm hoặc không phải số nguyên là lỗi; sản phẩm khác có thể dùng mô hình tiền tệ hay điều kiện hợp lệ khác. Một adapter có thể `try/catch` lỗi parse rồi chuyển sang nhánh `error`, thay vì biến payload lỗi thành `[]` và hiển thị thông báo “không có gói”.

Nếu nguồn hợp lệ nhưng các phần tử đều có `available: false`, đó là trường hợp **empty do điều kiện nghiệp vụ**, không phải response sai định dạng. Cần phân biệt hai nguyên nhân này ở thông điệp UI hoặc metric.

## 7. Kết hợp kết quả RxJS bất đồng bộ an toàn

`computed()` chỉ tính dựa vào các giá trị Signal có sẵn; nó không tự quản lý race condition giữa nhiều HTTP request. Ví dụ người dùng đổi bộ lọc từ “Bắc” sang “Nam”, request “Bắc” trả về chậm hơn. Nếu callback cũ cứ ghi vào `_load`, một danh sách lỗi thời có thể làm `linkedSignal` reset lựa chọn theo dữ liệu sai.

Với luồng tìm kiếm, dùng `switchMap` để hủy subscription của request cũ và nhận kết quả của request gần nhất:

```ts
import {
  catchError, map, of, startWith, switchMap
} from 'rxjs';

// query$ là Observable<string> được phát khi bộ lọc thay đổi.
// api.loadPlans(query) trả Observable<readonly Plan[]>.
const loadState$ = query$.pipe(
  switchMap(query => api.loadPlans(query).pipe(
    map(plans => ({ status: 'success', data: plans } as const)),
    startWith({ status: 'loading' } as const),
    catchError(() => of({
      status: 'error',
      message: 'Không tải được danh sách gói.'
    } as const))
  ))
);
```

Sau đó adapter hoặc facade subscribe ở vòng đời phù hợp để cập nhật state, hoặc dùng `toSignal()` để đọc `loadState$` như một Signal. Nếu sử dụng subscription thủ công trong Angular, quản lý vòng đời bằng `takeUntilDestroyed()` hoặc cơ chế tương đương phù hợp. Có thể cần `debounceTime` và `distinctUntilChanged` trên đầu vào nếu bộ lọc đến từ ô tìm kiếm.

`switchMap` hủy **subscription** trước; với Angular `HttpClient`, unsubscribe thường giúp hủy request đang chờ. Khi API ngoài có tác dụng phụ không thể hủy, server vẫn có thể xử lý request cũ; cần chính sách nghiệp vụ phía server nếu tính nhất quán yêu cầu. `linkedSignal` chỉ điều chỉnh selection theo tập dữ liệu được nhận, không phân biệt response cũ/mới nếu tầng tải phát sai thứ tự.

Với NgRx, selector hoặc `selectSignal` có thể làm nguồn đọc cho `computed`. Quy tắc tương tự: mô hình state tải bằng union rõ nghĩa, dẫn xuất những thuộc tính thuần và cập nhật theo action/reducer hoặc phương thức của SignalStore. Không ghi trạng thái dẫn xuất sang một signal/store thứ hai bằng effect nếu chỉ để giữ bản sao của dữ liệu đã có.

## 8. Kiểm thử đủ các chuyển đổi trạng thái

Một bài test không nên chỉ kiểm tra tình huống “có một gói”. Cần kiểm tra cả giá trị không hợp lệ, trạng thái trống và lựa chọn người dùng sau khi nguồn đổi. Với Signal và `linkedSignal`, các phép thay đổi đồng bộ có thể được kiểm tra bằng cách đọc giá trị sau mỗi hành động.

```ts
import { TestBed } from '@angular/core/testing';

const basic: Plan = {
  id: 'basic',
  name: 'Cơ bản',
  priceCents: 0,
  available: true
};

const pro: Plan = {
  id: 'pro',
  name: 'Nâng cao',
  priceCents: 100_000,
  available: true
};

describe('PlanSelectionStore', () => {
  let store: PlanSelectionStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [PlanSelectionStore]
    });
    store = TestBed.inject(PlanSelectionStore);
  });

  it('phân biệt idle, loading, empty và error', () => {
    expect(store.view().kind).toBe('idle');

    store.beginLoading();
    expect(store.view().kind).toBe('loading');
    expect(store.selectedId()).toBeNull();

    store.loadSuccess([]);
    expect(store.view().kind).toBe('empty');
    expect(store.selectedPlan()).toBeNull();

    store.loadFailure('Lỗi kết nối');
    expect(store.view()).toEqual({
      kind: 'error',
      message: 'Lỗi kết nối'
    });
  });

  it('giữ lựa chọn khi còn hợp lệ, thay khi bị loại', () => {
    store.loadSuccess([basic, pro]);
    expect(store.selectedId()).toBe('basic');
    expect(store.choosePlan('pro')).toBe(true);

    store.loadSuccess([{ ...pro, priceCents: 120_000 }, basic]);
    expect(store.selectedId()).toBe('pro');
    expect(store.selectedPlan()?.priceCents).toBe(120_000);

    store.loadSuccess([basic]);
    expect(store.selectedId()).toBe('basic');

    store.loadSuccess([{ ...basic, available: false }]);
    expect(store.selectedId()).toBeNull();
    expect(store.view().kind).toBe('empty');
  });

  it('từ chối chọn ID không còn trong danh sách khả dụng', () => {
    store.loadSuccess([basic, pro]);
    expect(store.choosePlan('missing')).toBe(false);
    expect(store.selectedId()).toBe('basic');
  });

  it('giữ giá bằng 0 khi nguồn thực sự đã tải thành công', () => {
    store.loadSuccess([basic]);
    expect(store.view()).toEqual({
      kind: 'ready',
      plans: [basic],
      selected: basic
    });
    expect(store.selectedPlan()?.priceCents).toBe(0);
  });
});
```

Ở test cuối, `toEqual` kiểm tra nội dung object, không yêu cầu cùng tham chiếu với `basic` vì `loadSuccess()` đã copy dữ liệu. Test có thể mở rộng bằng cách thay đổi object đầu vào sau `loadSuccess()` rồi xác nhận store không bị ảnh hưởng. Với nguồn bất đồng bộ, nên dùng `HttpTestingController` hoặc `TestScheduler`/marble test để tạo response đến sai thứ tự và xác nhận luồng cũ được hủy.

### Ma trận trường hợp biên nên có

| Đầu vào / chuyển đổi | Kỳ vọng |
| --- | --- |
| `idle → loading` | Không báo empty, không coi giá tiền là 0 |
| `loading → success([])` | Empty state rõ ràng |
| `loading → error` | Có lỗi, không hiển thị dữ liệu sai |
| Có gói giá `0` | Vẫn giữ giá 0 hợp lệ |
| Lựa chọn cũ vẫn tồn tại trong nguồn mới | Giữ lựa chọn nếu chính sách cho phép |
| Lựa chọn cũ bị xóa/disable | Chọn lại theo fallback hoặc trả `null` |
| Người dùng chọn ID không hợp lệ | Không thay đổi state |
| Response sai định dạng | Xử lý lỗi parse, không biến thành danh sách rỗng |
| Đổi tài khoản hoặc khu vực | Không làm lộ dữ liệu/lựa chọn sai phạm vi |

## 9. Bài thực hành: bộ lọc theo tài khoản

Một màn hình Angular có danh sách `accountId` lấy từ API. Người dùng chọn một tài khoản để hiển thị giao dịch. Khi quyền truy cập thay đổi, tài khoản được chọn có thể biến mất khỏi danh sách được phép. Hai request có thể về sai thứ tự.

**Yêu cầu:** thiết kế `AccountsState` phân biệt `idle/loading/success/error`; dùng `computed` để lấy danh sách tài khoản được phép và giá trị hiển thị; dùng `linkedSignal` để giữ tài khoản cũ chỉ khi nó còn hợp lệ. Khi danh sách trống, phải thể hiện `null` và empty state; nếu API lỗi, phải hiện lỗi thay vì thông báo không có tài khoản. Thêm phương thức `chooseAccount(id)` để chặn ID ngoài danh sách. Trong RxJS layer, dùng `switchMap` để bỏ kết quả của truy vấn cũ; ở UI, không cho phép gửi yêu cầu giao dịch khi selection chưa được xác minh.

**Tự đối chiếu:** kiểm tra lựa chọn đang hợp lệ → quyền bị thu hồi → selection bị reset; tài khoản mới có ID khác → không vô tình giữ dữ liệu của tài khoản cũ; success với danh sách rỗng khác error; loading không hiển thị giao dịch cũ như dữ liệu mới. Nếu muốn giữ stale data khi refresh, hãy thêm trạng thái rõ ràng cho phần dữ liệu đó và cấm dùng nó để phê duyệt thao tác cần quyền truy cập hiện tại.

## 10. Checklist thiết kế phép dẫn xuất an toàn

1. **Đã định nghĩa rõ trạng thái chưa có dữ liệu?** Dùng union hoặc kiểu nullable phù hợp, không dựa vào `[]` và `0` để suy loading/error.
2. **Nguồn đã được kiểm tra?** Xác thực dữ liệu ngoài, ID trùng, trường bắt buộc, phạm vi tài khoản và giá trị số.
3. **Phép dẫn xuất có totality?** Mọi nhánh trả kết quả hợp lệ, không truy cập phần tử đầu tiên bằng `[0]!` khi có thể rỗng.
4. **Có phân biệt chọn thủ công và dẫn xuất thuần?** Dùng `computed` cho giá trị chỉ tính; dùng `linkedSignal` cho lựa chọn có ghi và có quy tắc khôi phục.
5. **Chính sách fallback có rõ?** Giữ ID nếu còn hợp lệ, chọn đầu, reset `null` hoặc yêu cầu xác nhận lại tùy nghiệp vụ.
6. **Đã bảo vệ đường ghi?** Giữ linked signal riêng tư, chỉ expose Signal chỉ đọc và method xác minh ID nếu cần.
7. **Đã xử lý request cũ?** Dùng `switchMap` hoặc cơ chế đồng bộ phù hợp ở tầng RxJS/API; không kỳ vọng `computed` tự giải quyết race.
8. **Đã kiểm thử chuyển đổi trạng thái?** Bao gồm loading/error/empty, giá 0, ID hết hợp lệ, thứ tự response và reset theo phạm vi.

## Kết luận

Phép dẫn xuất tốt không chỉ tính đúng trong tình huống đủ dữ liệu mà còn phải có **ngữ nghĩa rõ ràng khi dữ liệu chưa sẵn sàng, lỗi hoặc không còn hợp lệ**. `computed()` dùng cho giá trị thuần được suy ra từ nguồn; `linkedSignal()` dùng cho trạng thái có thể chỉnh sửa nhưng cần tái đánh giá theo nguồn mới. Kết hợp discriminated union, kiểm tra đầu vào, fallback có chủ đích, quyền ghi được giới hạn và kiểm thử vòng đời bất đồng bộ giúp tránh hiển thị sai, lỗi `undefined` và lựa chọn lỗi thời trong ứng dụng Angular.
