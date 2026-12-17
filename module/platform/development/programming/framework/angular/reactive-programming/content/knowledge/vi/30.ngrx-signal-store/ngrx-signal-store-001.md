# Xác định khi SignalStore phù hợp với feature hoặc state cục bộ

Một ứng dụng Angular quản lý thiết bị cho thuê có ba nhu cầu rất khác nhau: mở/đóng một hộp thoại, tìm thiết bị theo từ khóa và thành phố, và duy trì phiên đăng nhập cùng danh sách yêu cầu thuê xuyên nhiều màn hình. Tất cả đều có “state”, nhưng **không nhất thiết cần cùng một công cụ quản lý**. Dùng NgRx Store toàn cục cho một nút mở tooltip có thể quá nặng; gom luồng tìm kiếm phức tạp vào một component có nhiều `subscribe()` lại khó kiểm thử; đưa dữ liệu thuộc một tenant vào singleton service mà không reset đúng vòng đời dễ gây rò thông tin giữa các phiên.

**NgRx SignalStore** là một lựa chọn cho những nơi cần **một đơn vị sở hữu state có cấu trúc**, có giá trị dẫn xuất và phương thức thay đổi rõ ràng, tích hợp trực tiếp với Angular Signals. Nó không tự động tốt hơn `signal()` cục bộ, cũng không mặc nhiên thay cho mọi NgRx Store/Effects. Quyết định đúng phải xuất phát từ **phạm vi chia sẻ, vòng đời, quy tắc nghiệp vụ, luồng bất đồng bộ và nhu cầu quan sát/kiểm thử**.

Bài thuộc chương **NgRx SignalStore** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử chuyển trạng thái. Trọng tâm trực tiếp là **xác định khi SignalStore phù hợp với feature hoặc state cục bộ**. Các ví dụ sử dụng thiết bị E-14/E-27 với dữ liệu giả lập; chúng không phải quy định nghiệp vụ thật của Rental App.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải SignalStore là gì và nó giải quyết vấn đề nào so với Signals thuần.
2. Phân biệt **component local state**, **feature-scoped state** và **application-wide shared state**.
3. Chọn giữa `signal()/computed()`, service chứa Signals, SignalStore và NgRx Store/Actions/Reducers/Effects bằng tiêu chí cụ thể.
4. Tạo SignalStore với `signalStore`, `withState`, `withComputed`, `withMethods` và `patchState`.
5. Quyết định nơi cung cấp store bằng Angular DI: tại component, route/feature hay root.
6. Đưa HTTP Observable vào SignalStore bằng `rxMethod` và toán tử RxJS theo chính sách đúng.
7. Tránh nhân đôi dữ liệu nguồn, state dẫn xuất và giá trị Reactive Forms.
8. Nhận diện tình huống cần request ID, hủy request, giới hạn concurrency hoặc quản lý cache theo tenant.
9. Kiểm thử một SignalStore bằng `TestBed`, fake service và `HttpTestingController`.
10. Biện luận khi nào nên giữ NgRx Store/Effects hoặc chỉ cần state cục bộ đơn giản, thay vì di cư theo xu hướng.

## 2. SignalStore là gì, và không phải là gì?

`@ngrx/signals` cung cấp cách định nghĩa một store dựa trên **Angular Signals**. Một store thường có:

- **State**: nguồn dữ liệu gốc, được khai báo qua `withState`.
- **Computed signals**: dữ liệu suy ra từ state, khai báo qua `withComputed`.
- **Methods**: thao tác thay đổi state hoặc điều phối tác vụ, khai báo qua `withMethods`.
- **Lifecycle hooks**: mã chạy khi store được khởi tạo/hủy, nếu cần, qua `withHooks`.
- **Tính kết hợp feature**: có thể ghép các khả năng store thành đơn vị tái sử dụng khi mô hình lớn hơn.

```mermaid
flowchart LR
  U["UI event / Route / Form"] --> M["SignalStore methods"]
  M --> S["withState: state nguồn"]
  S --> C["withComputed: dẫn xuất"]
  C --> T["Template / OnPush"]
  M --> R["rxMethod / RxJS"]
  R --> A["Data-access API"]
  A --> M
```

**Những điều SignalStore không tự làm:**

- Không biến một dữ liệu component thành **global state** nếu bạn không cung cấp store ở phạm vi chia sẻ thích hợp.
- Không tự quyết định **request mới hủy request cũ**; phải chọn toán tử và scope luồng.
- Không tự xác thực quyền truy cập, phân vùng dữ liệu theo tenant hoặc bảo đảm backend rollback thao tác ghi khi client unsubscribe.
- Không tự thay thế một **chuẩn action log/replay và reducer/effect architecture** của NgRx Store nếu ứng dụng đang phụ thuộc chặt vào mô hình đó.
- Không bắt buộc mọi state nhỏ đều phải đưa vào store; một `signal(false)` đôi khi là đủ.

SignalStore là **một mô hình cấu trúc state**, không phải quy tắc rằng mọi Angular component cần có store riêng.

## 3. Trước khi chọn thư viện, trả lời năm câu hỏi

| Câu hỏi | Nếu câu trả lời là… | Hàm ý thiết kế |
|---|---|---|
| **Ai sở hữu state?** | Chỉ một component | Có thể dùng `signal()`, `computed()` tại component |
| **Ai cần chia sẻ?** | Nhiều component trong một feature/route | Cân nhắc SignalStore cung cấp ở host hoặc route |
| **State có quy tắc chuyển đổi không?** | Chỉ một boolean đơn giản | Không cần store abstraction lớn |
| **Có xử lý HTTP, debounce, cancellation, retry không?** | Có và thuộc một workflow của feature | SignalStore + `rxMethod` hoặc một facade là ứng viên |
| **Có cần global action history, tracing, replay, chính sách Store thống nhất?** | Có, nhiều feature cùng dispatch | NgRx Store/Effects có thể phù hợp hơn |

Không có câu trả lời “state nhiều dòng thì dùng Store”. Một state có hai field nhưng gắn quyền và nhiều request cạnh tranh có thể phức tạp; ngược lại một danh sách readonly hàng trăm item chỉ dùng trong một component có thể vẫn quản lý tốt bằng Signals thuần.

### Quyết định phải có lý do có thể kiểm chứng

Một lựa chọn tốt có thể được phát biểu:

> Màn hình tìm thiết bị có bộ lọc, phân trang, trạng thái tải và request mới thay thế request cũ. Ba component con cùng dùng kết quả trong một route, nhưng không cần lưu khi rời route. Vì vậy cung cấp **SignalStore tại feature shell** và dùng `rxMethod` cho tìm kiếm là hợp lý.

Ngược lại:

> Nút mở tooltip chỉ chứa trạng thái `isOpen` riêng cho card. Không có I/O, không chia sẻ qua component khác. Dùng một `signal(false)` cục bộ là đủ.

Cách lý giải theo **vòng đời và workflow** giúp tránh hai thái cực: “mọi thứ là global Store” và “mọi thứ là một chuỗi Signals rời rạc”.

## 4. Ma trận lựa chọn: bốn cách quản lý state

| Tiêu chí | Component Signals | Service có Signals | NgRx SignalStore | NgRx Store + Effects |
|---|---|---|---|---|
| Đơn vị sở hữu | Component | Tùy provider service | Store do DI cung cấp | Feature/root Store |
| Cú pháp state | `signal`, `computed` | `signal`, `computed` | `withState`, `withComputed` | State + reducer + selector |
| Cập nhật state | `set()/update()` | Phương thức service | `patchState` trong methods | Dispatch actions |
| Bất đồng bộ | Component/service tự điều phối | RxJS/facade | `rxMethod` hoặc Observable theo thiết kế | Effects/handlers |
| Phạm vi chia sẻ | Cục bộ; truyền input/output | Theo scope DI | Theo scope DI | Chia sẻ qua Store |
| Action-centric trace/replay | Không mặc định | Không mặc định | Không mặc định là luồng action Redux | Nổi bật với action architecture |
| Chi phí ban đầu | Thấp nhất | Thấp | Vừa; cần cấu trúc features | Cao hơn với action/reducer/effect |
| Phù hợp điển hình | UI state đơn giản | Logic cục bộ chia sẻ nhẹ | Local/feature state có nghiệp vụ | State toàn app và hành vi cross-feature phức tạp |

**Không coi bảng là phân hạng tốt/xấu.** Service chứa Signals có thể làm gần giống SignalStore về hành vi nếu được tổ chức tốt. SignalStore mang lại các quy ước/tính năng của `@ngrx/signals` giúp code thống nhất; NgRx Store mang lại kiến trúc event/action rõ ràng cho hệ thống lớn.

Trong một ứng dụng Angular, **các cách có thể cùng tồn tại**: tooltip local Signal, màn hình tìm kiếm feature SignalStore, session/đơn hàng theo NgRx Store, và HTTP/data-access qua service. Điều cần tránh là **hai nơi cùng sở hữu và sửa cùng một dữ liệu nguồn mà không có hợp đồng đồng bộ**.

## 5. Sơ đồ ra quyết định

```mermaid
flowchart TD
  A["Có state cần quản lý?"] -->|Không| Z["Không tạo store"]
  A -->|Có| B{"Chỉ một component và rất đơn giản?"}
  B -->|Có| C["signal + computed tại component"]
  B -->|Không| D{"Dùng chung trong một feature/route?"}
  D -->|Có| E{"Cần methods, state transition, async workflow?"}
  E -->|Có| F["SignalStore scoped tại feature"]
  E -->|Không| G["Service Signals hoặc input/output"]
  D -->|Không| H{"Cần action-centric trace, cross-feature effects?"}
  H -->|Có| I["Cân nhắc NgRx Store + Effects"]
  H -->|Không| J["SignalStore hoặc service ở scope được kiểm soát"]
```

Sơ đồ chỉ là **heuristic**, không phải một bộ luật. Ví dụ, SignalStore có thể được dùng tại component nếu state cục bộ cần nhiều tính năng; NgRx Store có thể được sử dụng trong một feature nhỏ khi toàn tổ chức đã có chuẩn action-centric và tooling mạnh.

### Ba điểm dễ quyết sai

**(1) “Nhiều component dùng” không tự động nghĩa root singleton.** Ba component con trong cùng một route có thể dùng chung instance SignalStore được cung cấp ở **feature shell**, không cần tồn tại xuyên logout.

**(2) “Có HTTP” không tự động nghĩa NgRx Effects.** Một workflow GET tìm kiếm nằm gọn trong một trang có thể dùng SignalStore với `rxMethod`. Nhưng nếu nhiều feature cùng phản ứng với một command hoặc yêu cầu audit action log chặt chẽ, NgRx Store/Effects đáng cân nhắc.

**(3) “Dữ liệu quan trọng” không đồng nghĩa phải giữ trong client singleton.** Thông tin nhạy cảm có thể phù hợp hơn với service theo session/route, reset khi đổi tài khoản và API kiểm tra quyền. Root-scoped state là một quyết định vòng đời, không phải nhãn “enterprise”.

## 6. Vòng đời provider quyết định vòng đời dữ liệu

SignalStore được tạo bằng `signalStore(...)` là một injectable store. **Cùng một định nghĩa** có thể được cung cấp ở các scope DI khác nhau:

| Nơi cung cấp | Phạm vi instance | Khi nào hợp lý | Rủi ro nếu dùng sai |
|---|---|---|---|
| `providers: [StoreType]` ở một component | Component và cây con của nó | Feature shell/card cần state tạm | Tạo nhiều instance nếu mỗi card cung cấp cùng store |
| `providers` trong cấu hình route | Injector của route | State tồn tại trong phạm vi route | Vòng đời tùy cấu hình router/reuse; phải test |
| `signalStore({ providedIn: 'root' }, ...)` | Application injector | State thực sự chia sẻ xuyên nhiều route | Dữ liệu có thể sống quá lâu qua logout/đổi tenant |
| Một host feature cung cấp store và các child inject | Một instance cho feature subtree | Nhiều UI con cùng workflow | Child tự provide lần nữa có thể “shadow” instance cha |

Ví dụ feature shell cung cấp store:

```ts
import { Component } from '@angular/core';

@Component({
  selector: 'app-equipment-search-shell',
  standalone: true,
  providers: [EquipmentSearchStore],
  template: `
    <app-search-filters />
    <app-search-results />
    <app-search-summary />
  `,
})
export class EquipmentSearchShellComponent {}
```

Đoạn này là ví dụ **cấu trúc provider**; trong một app chạy thực tế, shell cần import các child standalone component hoặc dùng route outlet/thiết lập tương ứng. `EquipmentSearchStore` sẽ được định nghĩa ở mục 11.

Ba component con có thể `inject(EquipmentSearchStore)` và cùng dùng **một instance** nếu không tự tạo provider của riêng chúng. Khi shell bị hủy, injector liên quan hủy store theo vòng đời DI. Nếu router có cơ chế giữ lại route/component, không được giả định store tự mất chỉ vì URL thay đổi; kiểm thử kiến trúc route đang dùng.

### Vì sao không vội dùng `providedIn: 'root'`?

Nếu search state lưu tên thành phố, bộ lọc hoặc item theo quyền của tenant A, instance root sống xuyên đổi route/tenant. Khi user chuyển sang tenant B, dù component khác đã được render, dữ liệu A có thể vẫn tồn tại trong store nếu không reset. Root không tự gây rò dữ liệu, nhưng **tạo nghĩa vụ reset, phân vùng cache và kiểm tra auth lâu dài hơn**.

Mặc định cho một feature độc lập có vòng đời rõ: **provide ở feature shell**; nâng lên root chỉ khi có nhu cầu chia sẻ thật và chính sách lifecycle/authorization đã được thiết kế.

## 7. Tình huống xuyên suốt: tìm thiết bị cho thuê

Một màn hình tìm thiết bị có:

- **Query text**: người dùng nhập `'xe'` hoặc `'máy'`.
- **Bộ lọc thành phố**: `HCM`, `HN` hoặc tất cả.
- **Kết quả**: những thiết bị API trả cho query và city ở ngữ cảnh hiện hành.
- **Pha tải**: `idle`, `loading`, `success`, `error`.
- **Thông báo lỗi**: có mã ngắn để hiển thị và quyết định retry.
- **Danh sách dẫn xuất**: chỉ thiết bị có `available = true` nếu bật bộ lọc, tổng số item phù hợp và nhãn kết quả.

Hai thiết bị giả lập:

| ID | Tên | Thành phố | Giá/ngày | Sẵn sàng |
|---|---|---|---:|---|
| `E-14` | Xe đạp địa hình | `HCM` | 60.000 VND | Có |
| `E-27` | Máy ảnh | `HN` | 120.000 VND | Có |

Ở ví dụ này API trả **toàn bộ tập kết quả cho từ khóa/thành phố được yêu cầu**; bộ lọc `onlyAvailable` được áp dụng cục bộ. Nếu backend chỉ trả một trang theo server paging, tổng số toàn bộ kết quả phải lấy từ `totalCount` của API, không lấy `items.length` sau khi lọc.

### Tiêu chí chọn store cho màn hình này

Một hộp tìm kiếm, danh sách và thanh tóm tắt đều cần đọc cùng query/kết quả; request mới phải hủy request cũ; lỗi HTTP cần trả về UI; state không cần được giữ sau khi rời feature. **SignalStore ở phạm vi shell** là lựa chọn hợp lý: một chủ sở hữu state, các methods có tên, computed không nhân bản dữ liệu, RxJS xử lý HTTP.

Nếu màn hình chỉ hiển thị danh sách tĩnh và một nút `expand`, Signals cục bộ đơn giản hơn. Nếu toàn ứng dụng cần điều phối đơn hàng, thanh toán và lịch sử action giữa nhiều feature, việc dùng SignalStore riêng cho một search page **không buộc** thay NgRx Store chung của ứng dụng.

## 8. Cùng yêu cầu, nếu chỉ cần Signals thuần thì sao?

Trước khi thêm thư viện, hãy hình dung một component chỉ lọc **danh sách đã có trong bộ nhớ**, không HTTP, không cần chia sẻ state:

```ts
import { ChangeDetectionStrategy, Component, computed, signal } from '@angular/core';

interface LocalEquipment {
  readonly id: string;
  readonly title: string;
}

@Component({
  selector: 'app-tiny-equipment-filter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input #queryInput
           [value]="query()"
           (input)="query.set(queryInput.value)" />

    @for (item of filtered(); track item.id) {
      <p>{{ item.title }}</p>
    }
  `,
})
export class TinyEquipmentFilterComponent {
  readonly query = signal('');
  readonly items = signal<readonly LocalEquipment[]>([
    { id: 'E-14', title: 'Xe đạp địa hình' },
    { id: 'E-27', title: 'Máy ảnh' },
  ]);

  readonly filtered = computed(() => {
    const keyword = this.query().trim().toLocaleLowerCase('vi');
    return this.items().filter(item =>
      item.title.toLocaleLowerCase('vi').includes(keyword)
    );
  });
}
```

Đoạn trên có **một nguồn trạng thái query**, một nguồn dữ liệu items và một phép dẫn xuất. Không có lifecycle phụ trợ, API hoặc nhiều consumer. Việc bọc tất cả trong một SignalStore không sai, nhưng chưa đem lại lợi ích rõ rệt tương xứng với cấu trúc thêm vào.

SignalStore bắt đầu đáng cân nhắc khi:

- Nhiều component con phải chia sẻ một workflow, như filters/results/summary.
- State gồm các field có **bất biến liên quan nhau**: bắt đầu tải phải reset lỗi, tải thành công phải gắn kết quả với query tương ứng, đổi scope phải xóa dữ liệu.
- Có nhiều methods mang ý nghĩa nghiệp vụ như `setCity`, `reload`, `resetForSession`; muốn tránh component tự gọi `patchState` rải rác.
- Workflow có HTTP, cancellation hoặc error handling cần test độc lập khỏi DOM.
- Team muốn một quy ước thống nhất để ghép state, computed và methods thay vì mỗi service tự có một kiểu tổ chức.

**Không có “ngưỡng số dòng” nào làm Signals thuần đột nhiên thành sai.** Dùng đơn giản nhất nhưng đủ làm rõ quyền sở hữu và cách thay đổi state.

## 9. Thiết kế state trước khi định nghĩa SignalStore

Trong feature tìm thiết bị, phân biệt dữ liệu **nguồn** và **dẫn xuất**:

```ts
// equipment-search.models.ts
export interface EquipmentSummary {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly available: boolean;
  readonly pricePerDayVnd: number;
}

export interface EquipmentSearchCriteria {
  readonly text: string;
  readonly cityId: string | null;
}

export type SearchStatus = 'idle' | 'loading' | 'success' | 'error';
export type SearchErrorCode = 'NETWORK_OR_SERVER' | 'INVALID_RESPONSE';

export interface EquipmentSearchState {
  readonly text: string;
  readonly cityId: string | null;
  readonly onlyAvailable: boolean;
  readonly results: readonly EquipmentSummary[];
  readonly status: SearchStatus;
  readonly errorCode: SearchErrorCode | null;
}

export const initialEquipmentSearchState: EquipmentSearchState = {
  text: '',
  cityId: null,
  onlyAvailable: false,
  results: [],
  status: 'idle',
  errorCode: null,
};
```

`text`, `cityId` và `onlyAvailable` là lựa chọn hiện hành của người dùng. `results` là dữ liệu nguồn từ API **cho text/city đã tải**. `status` và `errorCode` diễn đạt trạng thái I/O. **Không lưu thêm `visibleResults`, `visibleCount` hoặc `showEmpty` vào state**, vì chúng có thể tính thuần từ `results`, `onlyAvailable`, `status`.

Chính sách UX của bài:

1. Khi gửi HTTP mới, đặt `status = 'loading'`, `errorCode = null`, `results = []` để tránh hiển thị nhầm dữ liệu query trước.
2. Khi API thành công, thay `results` và đặt `status = 'success'`.
3. Khi API lỗi, đặt `status = 'error'`, giữ `results = []`, có mã lỗi cho UI.
4. Khi chỉ bật/tắt `onlyAvailable`, lọc trên kết quả đã tải, **không gửi HTTP mới**.
5. Khi rời feature, injector hủy store; khi đổi tenant trong lúc feature còn sống, phải hủy request và reset dữ liệu.

Đây là **một quyết định cụ thể**, không phải mô hình duy nhất. Một UX “stale-while-revalidate” có thể giữ `results` trong loading, nhưng phải có cờ freshness, query key và guard scope để không hiển thị dữ liệu cũ như hiện hành.

## 10. Bắt đầu với `signalStore`, `withState` và `withComputed`

Một SignalStore không nhất thiết có HTTP từ ngày đầu. Khai báo nền tảng:

```ts
// equipment-search.store.ts — phiên bản đồng bộ trước khi thêm API
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';

export const EquipmentSearchStore = signalStore(
  withState(initialEquipmentSearchState),

  withComputed(({ results, onlyAvailable, status }) => ({
    visibleResults: computed(() =>
      onlyAvailable()
        ? results().filter(item => item.available)
        : results()
    ),
    visibleCount: computed(() =>
      onlyAvailable()
        ? results().filter(item => item.available).length
        : results().length
    ),
    isLoading: computed(() => status() === 'loading'),
    isEmpty: computed(() =>
      status() === 'success'
      && (onlyAvailable()
        ? results().every(item => !item.available)
        : results().length === 0)
    ),
  })),

  withMethods(store => ({
    setText(text: string): void {
      patchState(store, { text });
    },
    setCity(cityId: string | null): void {
      patchState(store, { cityId });
    },
    setOnlyAvailable(onlyAvailable: boolean): void {
      patchState(store, { onlyAvailable });
    },
    reset(): void {
      patchState(store, initialEquipmentSearchState);
    },
  })),
);
```

Ở phiên bản đồng bộ này, component chỉ dùng `store.text()`, `store.visibleResults()` và gọi `store.setText(...)`. Dữ liệu từ API chưa được đưa vào: mục đích là hiểu cấu trúc SignalStore.

Lưu ý **`visibleCount` trong minh họa tính lại cùng phép lọc**. Với phép tính đắt hơn, có thể tách một computed chung hoặc `withComputed` thành các bước, để `visibleCount` đọc `visibleResults()` và không lặp logic. Chọn thiết kế đơn giản trước khi tối ưu; quan trọng là **không lưu visible count như state có thể sửa độc lập**.

### Các feature của store có thứ tự

`withComputed` cần những Signal được `withState` công bố. `withMethods` gọi `patchState` để thay nguồn state. Không đặt một method giả như `setVisibleCount(n)` nếu số đếm phải được tính từ kết quả; điều đó tạo thêm khả năng đưa state vào tổ hợp mâu thuẫn.

Người dùng bên ngoài store **không nên thay state tùy ý**. Viết methods mang nghĩa hành vi giúp tập trung validation, reset và quy tắc cập nhật. Trong ứng dụng lớn hơn, có thể tách các feature tái sử dụng, nhưng không cần làm từ đầu khi một store còn gọn và dễ đọc.

## 11. Phiên bản có API: `withMethods` + `rxMethod`

`rxMethod` từ `@ngrx/signals/rxjs-interop` kết nối input gọi method với một **RxJS pipeline**. Nó phù hợp khi một method của SignalStore cần debounce, switch sang request mới, bắt lỗi và cập nhật state.

Trước hết, service chỉ chịu trách nhiệm gửi HTTP và kiểm tra response:

```ts
// equipment-search-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class EquipmentSearchResponseError extends Error {
  constructor() {
    super('Response tìm thiết bị không đúng hợp đồng');
    this.name = 'EquipmentSearchResponseError';
  }
}

function parseEquipmentSummaries(value: unknown): EquipmentSummary[] {
  if (!Array.isArray(value)) throw new EquipmentSearchResponseError();

  return value.map(raw => {
    if (typeof raw !== 'object' || raw === null) {
      throw new EquipmentSearchResponseError();
    }
    const item = raw as Record<string, unknown>;
    const price = item['pricePerDayVnd'];

    if (typeof item['id'] !== 'string'
      || item['id'].trim().length === 0
      || typeof item['title'] !== 'string'
      || typeof item['cityId'] !== 'string'
      || typeof item['available'] !== 'boolean'
      || typeof price !== 'number'
      || !Number.isFinite(price)
      || !Number.isInteger(price)
      || price < 0) {
      throw new EquipmentSearchResponseError();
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
export class EquipmentSearchApiService {
  private readonly http = inject(HttpClient);

  search(criteria: EquipmentSearchCriteria):
    Observable<readonly EquipmentSummary[]> {
    let params = new HttpParams()
      .set('q', criteria.text.trim());

    if (criteria.cityId !== null) {
      params = params.set('city', criteria.cityId);
    }

    return this.http.get<unknown>('/api/equipment/search', {
      params,
    }).pipe(map(parseEquipmentSummaries));
  }
}
```

`HttpParams` là cấu trúc bất biến: `params.set(...)` trả đối tượng mới nên phải gán lại. Ví dụ endpoint trả trực tiếp **một mảng dữ liệu**; nếu API của dự án trả dạng `{items, totalCount}`, parser/state phải theo hợp đồng đó. `get<unknown>` và parser đảm bảo TypeScript generic không bị nhầm với runtime validation.

### SignalStore đầy đủ cho một feature search

Thay **toàn bộ** phiên bản store đơn giản ở mục 10 bằng định nghĩa dưới đây trong ứng dụng thực; không khai báo hai `EquipmentSearchStore` cùng tên trong một module.

```ts
// equipment-search.store.ts — phiên bản sử dụng HTTP
import { computed, inject } from '@angular/core';
import {
  patchState, signalStore, withComputed, withMethods, withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { Subject, pipe, switchMap, takeUntil, tap } from 'rxjs';

export const EquipmentSearchStore = signalStore(
  withState(initialEquipmentSearchState),

  withComputed(({ results, onlyAvailable, status }) => {
    const visibleResults = computed(() =>
      onlyAvailable()
        ? results().filter(item => item.available)
        : results()
    );

    return {
      visibleResults,
      visibleCount: computed(() => visibleResults().length),
      isLoading: computed(() => status() === 'loading'),
      isEmpty: computed(() =>
        status() === 'success' && visibleResults().length === 0
      ),
    };
  }),

  withMethods((store, api = inject(EquipmentSearchApiService)) => {
    const scopeChanged$ = new Subject<void>();

    const executeSearch = rxMethod<EquipmentSearchCriteria>(pipe(
      tap(() => patchState(store, {
        status: 'loading',
        errorCode: null,
        results: [],
      })),
      switchMap(criteria => api.search(criteria).pipe(
        // Dừng HTTP đang chạy khi scope thay đổi trong cùng route.
        takeUntil(scopeChanged$),
        tapResponse({
          next: results => patchState(store, {
            results,
            status: 'success',
            errorCode: null,
          }),
          error: (error: unknown) => patchState(store, {
            results: [],
            status: 'error',
            errorCode: error instanceof EquipmentSearchResponseError
              ? 'INVALID_RESPONSE'
              : 'NETWORK_OR_SERVER',
          }),
        }),
      )),
    ));

    return {
      setText(text: string): void {
        patchState(store, { text });
      },
      setCity(cityId: string | null): void {
        patchState(store, { cityId });
      },
      setOnlyAvailable(onlyAvailable: boolean): void {
        patchState(store, { onlyAvailable });
      },
      reload(): void {
        executeSearch({
          text: store.text().trim(),
          cityId: store.cityId(),
        });
      },
      resetForScopeChange(): void {
        // Không chỉ reset UI: ngắt HTTP để callback cũ không ghi lại state.
        scopeChanged$.next();
        patchState(store, initialEquipmentSearchState);
      },
    };
  }),
);
```

`reload()` chụp giá trị `text`/`cityId` **ở thời điểm gọi**, rồi đưa vào pipeline. `switchMap` đảm bảo GET mới thay GET cũ trong cùng instance store. `tapResponse` chuẩn hóa cả nhánh thành công và lỗi mà không làm luồng `rxMethod` dài hạn kết thúc chỉ vì một HTTP lỗi.

**Điểm quan trọng về reset:** `resetForScopeChange()` phát `scopeChanged$` để hủy **HTTP đang chạy**, rồi reset state. Nếu chỉ `patchState` về ban đầu mà không dừng request, response cũ có thể ghi dữ liệu tenant trước vào store sau reset. Trong sản phẩm thực, auth/session adapter phải gọi phương thức này **khi đổi phiên đã được xác minh**; client-side reset không thay thế quyền backend.

Với `rxMethod`, vòng đời subscription của method gắn với injection context sở hữu store. Khi store ở feature shell bị hủy, những subscription được quản lý bởi `rxMethod` cũng được dọn. Nếu bạn tự `subscribe()` bên ngoài, tự quản lý subscription đó; đừng hiểu rằng mọi Observable trong ứng dụng đều tự được hủy nhờ SignalStore.

### Vì sao code không tự debounce ở `reload()`?

`reload()` là một **lệnh tường minh**: người dùng có thể nhấn “Tải lại” và mong HTTP chạy ngay dù query không đổi. Nếu đặt `debounceTime` hoặc `distinctUntilChanged` bừa trên mọi lệnh, có thể vô tình bỏ lượt reload có ý nghĩa. Với **input gõ tự động**, nên debounce riêng ở luồng giá trị form hoặc ở một method `searchWhileTyping` có hợp đồng rõ.

`switchMap` hợp lý cho **GET tìm kiếm chỉ cần dữ liệu mới nhất**. Không bê chính sách hủy này sang thao tác POST tạo hợp đồng, vì unsubscribe không bảo đảm backend đã rollback yêu cầu ghi.

## 12. Component con đọc cùng một feature store

Một feature shell cung cấp **một instance**, ba component con dùng cùng state/methods. Đây chính là trường hợp SignalStore giúp tách workflow khỏi DOM mà vẫn không cần nâng lên application-wide global Store.

```ts
// equipment-search-filters.component.ts
import { Component, ChangeDetectionStrategy, inject } from '@angular/core';

@Component({
  selector: 'app-search-filters',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm thiết bị</label>
    <input #queryInput id="query"
           [value]="store.text()"
           (input)="store.setText(queryInput.value)" />

    <label for="city">Thành phố</label>
    <select #city id="city"
            [value]="store.cityId() ?? ''"
            (change)="store.setCity(city.value || null)">
      <option value="">Tất cả</option>
      <option value="HCM">TP. Hồ Chí Minh</option>
      <option value="HN">Hà Nội</option>
    </select>

    <label>
      <input #available type="checkbox"
             [checked]="store.onlyAvailable()"
             (change)="store.setOnlyAvailable(available.checked)" />
      Chỉ thiết bị sẵn sàng
    </label>

    <button type="button" (click)="store.reload()">Tìm kiếm</button>
  `,
})
export class EquipmentSearchFiltersComponent {
  readonly store = inject(EquipmentSearchStore);
}
```

```ts
// equipment-search-results.component.ts
import { Component, ChangeDetectionStrategy, inject } from '@angular/core';

@Component({
  selector: 'app-search-results',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @switch (store.status()) {
      @case ('idle') {
        <p>Nhập điều kiện và nhấn Tìm kiếm.</p>
      }
      @case ('loading') {
        <p role="status">Đang tìm thiết bị...</p>
      }
      @case ('error') {
        <p role="alert">
          Không thể tải kết quả ({{ store.errorCode() }}).
        </p>
      }
      @case ('success') {
        @if (store.isEmpty()) {
          <p>Không có thiết bị phù hợp.</p>
        } @else {
          @for (item of store.visibleResults(); track item.id) {
            <article>
              <h3>{{ item.title }}</h3>
              <p>{{ item.cityId }} — {{ item.pricePerDayVnd }} VND/ngày</p>
            </article>
          }
        }
      }
    }
  `,
})
export class EquipmentSearchResultsComponent {
  readonly store = inject(EquipmentSearchStore);
}
```

```ts
// equipment-search-summary.component.ts
import { Component, ChangeDetectionStrategy, inject } from '@angular/core';

@Component({
  selector: 'app-search-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (store.status() === 'success') {
      <p>Đang hiển thị {{ store.visibleCount() }} thiết bị.</p>
    }
  `,
})
export class EquipmentSearchSummaryComponent {
  readonly store = inject(EquipmentSearchStore);
}
```

Shell lắp các component con và cung cấp store:

```ts
// equipment-search-shell.component.ts
import { Component, ChangeDetectionStrategy } from '@angular/core';

@Component({
  selector: 'app-equipment-search-shell',
  standalone: true,
  imports: [
    EquipmentSearchFiltersComponent,
    EquipmentSearchResultsComponent,
    EquipmentSearchSummaryComponent,
  ],
  providers: [EquipmentSearchStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <app-search-filters />
    <app-search-summary />
    <app-search-results />
  `,
})
export class EquipmentSearchShellComponent {}
```

**Không thêm `providers: [EquipmentSearchStore]` ở ba component con** nếu chúng phải chia sẻ cùng state: mỗi child tự provide sẽ tạo instance mới, filter ở nơi này không thay kết quả ở nơi kia. Nếu nhiều shell được render, mỗi shell sẽ có store riêng, phù hợp với yêu cầu **state cục bộ theo feature instance**.

`OnPush` không cản template cập nhật từ Signals. Khi component đọc `store.status()` hoặc `store.visibleResults()`, Angular biết view phụ thuộc vào các Signals đó và sẽ kiểm tra khi dữ liệu thay đổi. Không suy rằng cập nhật DOM xảy ra đồng bộ ngay sau từng `patchState`; trong tests nên đợi ổn định/render đúng cách.

## 13. `rxMethod` không tự thay thế mọi loại luồng sự kiện

SignalStore phù hợp với **một workflow có giới hạn**, nhưng cách chọn RxJS vẫn quan trọng.

| Tình huống | Chính sách hợp lý | Ghi chú |
|---|---|---|
| Người dùng gõ từ khóa và muốn kết quả mới nhất | `debounceTime` + `distinctUntilChanged` + `switchMap` | Chỉ bỏ intermediate queries khi được phép |
| Bấm nút Tìm kiếm thủ công | `switchMap` cho GET newest-wins | Reload cùng query có thể vẫn cần gửi request |
| Bấm nhiều lần tạo yêu cầu thuê POST | Không mặc định dùng `switchMap` | Server có thể đã xử lý POST cũ |
| Một job upload cần xếp hàng | `concatMap` hoặc queue theo chính sách | Unsubscribe không nhất thiết hoàn tác job |
| Nhiều ID cần tải đồng thời | `mergeMap` theo ID/partition | Cần guard response theo request ID nếu cùng ID |
| Đổi tenant/logout | Dừng các luồng thuộc phiên cũ | Reset state/cache và xác minh scope ở backend |

### Tự động tìm khi người dùng ngừng gõ

Một cách là để Reactive Forms phát query ổn định rồi gọi method store:

```ts
// Phác thảo bên trong component có FormControl:
import { FormControl } from '@angular/forms';
import { debounceTime, distinctUntilChanged, map } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

readonly queryControl = new FormControl('', { nonNullable: true });

constructor() {
  this.queryControl.valueChanges.pipe(
    map(text => text.trim()),
    debounceTime(300),
    distinctUntilChanged(),
    takeUntilDestroyed(),
  ).subscribe(text => {
    this.store.setText(text);
    this.store.reload();
  });
}
```

Đoạn này là **phác thảo component** với `store = inject(EquipmentSearchStore)` và `ReactiveFormsModule` nếu template dùng `formControlName` hoặc `[formControl]`. Khi dùng code này, **`queryControl` là nguồn sự thật của input**; không đồng thời gắn thêm input listener gọi `store.setText()` như template ở mục 12, vì sẽ tạo hai đường cập nhật khác nhau.

Một chi tiết thời gian: khi dùng `debounceTime(300)` **trước** `reload()`, HTTP tìm kiếm cũ chỉ bị `switchMap` ngắt khi query mới đã qua debounce — không phải ngay lúc người dùng gõ ký tự đầu tiên. Nếu yêu cầu sản phẩm là “hủy request cũ ngay khi input thay đổi nhưng chỉ gửi request mới sau 300 ms”, phải thiết kế một notifier cancel riêng cho input thô hoặc đặt cấu trúc operator khác và kiểm thử thời điểm unsubscribe.

`takeUntilDestroyed()` dọn subscription của component khi nó bị hủy; `rxMethod` tự quản vòng đời của phần pipeline do store sở hữu. Cả hai trách nhiệm khác nhau, không nên cho rằng có một trong hai thì mọi subscription đều an toàn.

## 14. `withHooks`: khởi tạo có chủ đích, không tạo HTTP bí mật

`withHooks` có thể chạy logic khi store được tạo và khi injector sở hữu nó bị hủy. Chẳng hạn, một trang có chính sách tải mặc định khi mở có thể dùng:

```ts
// Minh họa thêm feature này cuối định nghĩa signalStore(...)
import { withHooks } from '@ngrx/signals';

withHooks({
  onInit(store) {
    store.reload();
  },
});
```

Đây là **mảnh code để ghép vào `signalStore(...)` đã định nghĩa**, không phải lời gọi tự đứng một mình. Nếu `onInit` gọi reload, **việc inject store có thể khởi phát HTTP**; điều này ảnh hưởng tests, SSR/hydration và caching. Chỉ làm vậy khi sản phẩm thực sự muốn tải mặc định. Ví dụ chính ở mục 11 **không tự tải khi khởi tạo** để event “Tìm kiếm” là nguồn phát request có chủ đích.

Ngoài `onInit`, `onDestroy` có thể dùng để dọn những resource **tự tạo thêm** trong methods, như timer hoặc một subscription thủ công. Không lặp lại cơ chế unsubscribe mà `rxMethod` đã quản lý, và không tạo timer/subscription mới chỉ để có code trong hook.

### Lưu ý về SSR và thời điểm khởi tạo

Khi ứng dụng có server-side rendering, store có thể được tạo trong giai đoạn render phía server. Nếu `onInit` tự gọi HTTP, cần xét tính an toàn khi render server, TransferState/hydration, tác vụ trùng client/server và quyền truy cập theo request server. Tránh truy cập trực tiếp `window`, `localStorage` trong constructor/hook khi không kiểm tra môi trường. **SignalStore không tự giải quyết SSR data fetching**.

## 15. Local state hay feature state? Hai cấu trúc cùng một StoreType

Giả sử một dashboard mở hai hộp tìm kiếm độc lập:

```text
Dashboard
 ├─ SearchPanel A: tìm trong HCM
 └─ SearchPanel B: tìm trong HN
```

Nếu cung cấp `EquipmentSearchStore` ở dashboard cha, cả A và B cùng chia sẻ query và kết quả: gõ ở A làm B thay đổi. Nếu đó **không phải yêu cầu**, cung cấp store ở **mỗi SearchPanel instance**:

```ts
@Component({
  selector: 'app-search-panel',
  standalone: true,
  imports: [
    EquipmentSearchFiltersComponent,
    EquipmentSearchResultsComponent,
  ],
  providers: [EquipmentSearchStore],
  template: `
    <app-search-filters />
    <app-search-results />
  `,
})
export class SearchPanelComponent {}
```

```ts
@Component({
  selector: 'app-dashboard-with-two-searches',
  standalone: true,
  imports: [SearchPanelComponent],
  template: `
    <app-search-panel />
    <app-search-panel />
  `,
})
export class DashboardWithTwoSearchesComponent {}
```

Hai panel có **hai instance khác nhau**, mỗi panel sở hữu state/results/request của nó. Điều này thể hiện:

- **Provider ở feature shell**: nhiều child cùng làm một workflow, nên chia sẻ.
- **Provider ở mỗi panel**: hai workflow độc lập, không chia sẻ.
- **Provider root**: nhiều route hoặc component đều đọc cùng state lâu dài, cần kế hoạch reset.

**Vòng đời và ranh giới DI là quyết định thiết kế đầu tiên**, trước cả việc có dùng `withState` hay `rxMethod`. Nếu scope sai, một store viết hoàn toàn đúng cú pháp vẫn cho hành vi sai nghiệp vụ.

## 16. Quan hệ với NgRx Store/Effects hiện có

Một dự án Angular có thể đang dùng NgRx Store để quản lý session, request thuê và những sự kiện xuyên feature. Việc giới thiệu SignalStore **không bắt buộc di cư tất cả**.

```text
NgRx Store (scope ứng dụng):
  session, rental requests, global notifications

SignalStore (scope route tìm thiết bị):
  search text, city, local GET result, loading/error,
  computed visible results

Component Signals:
  accordionOpen, hoveredCard, temporary disclosure
```

Nếu SignalStore cần biết tài khoản/tenant hiện hành từ NgRx Store, hãy **đọc một nguồn đã được xác minh** qua adapter có vòng đời rõ, và reset khi scope thay đổi. Không tự giữ thêm một `tenantId` editable rồi coi nó là bằng chứng quyền.

### Khi nào giữ NgRx Store/Effects?

Ưu tiên giữ kiến trúc action-centric khi sản phẩm phụ thuộc vào:

- Một chuỗi command/action được nhiều feature độc lập theo dõi hoặc phản ứng.
- Các reducer/effects hiện hữu có test tốt và mô hình dữ liệu đã chuẩn hóa.
- Debugging/auditing dựa trên action types, action log, replay hoặc policy của team.
- Những workflow phức tạp xuyên màn hình, chạy lâu hơn component hoặc route.
- Một hệ sinh thái tooling, conventions và developer experience tập trung vào Store.

SignalStore **cũng có thể được thiết kế cho state chia sẻ hoặc các workflow phức tạp**; đây không phải giới hạn kỹ thuật cứng. Nhưng nếu việc chuyển sang SignalStore làm mất các bảo đảm cần thiết mà không có giải pháp thay thế, đổi thư viện không phải là cải tiến.

### Tránh hai nguồn sự thật

Chống mẫu:

```ts
// Pseudocode: vừa lưu cùng danh sách source ở NgRx Store,
// vừa lưu bản sao có thể chỉnh sửa ở SignalStore.
ngrxStore.dispatch(loadEquipmentSucceeded({ items }));
patchState(localSignalStore, { results: items });
```

Nếu cả hai bên có khả năng tự cập nhật danh sách, sau một event mới hoặc action cũ đến muộn, dữ liệu có thể lệch. Có ba lựa chọn hợp lý hơn:

1. **NgRx Store là nguồn dữ liệu**; SignalStore chỉ giữ query và dùng adapter/selector đọc kết quả, không sở hữu bản sao mutable không cần thiết.
2. **SignalStore sở hữu data trong feature**; NgRx Store chỉ giữ những thông tin ứng dụng thật sự dùng chung.
3. **Có cache/denormalized snapshot có chủ đích**, nhưng phải định nghĩa bên nào authoritative, thời điểm invalidate, scope, TTL và sync policy rõ ràng.

Chia nhỏ theo trách nhiệm là tốt; **nhân đôi cùng dữ liệu không có hợp đồng** là rủi ro.

## 17. Reactive Forms, router và SignalStore: chọn nơi sở hữu giá trị

**Reactive Forms** đã có một mô hình sở hữu input/validation riêng: `FormControl`, `FormGroup`, `valueChanges`, `statusChanges`. Nếu form phức tạp và cần hiển thị lỗi, đánh dấu touched/dirty, async validator, không cần biến mọi control thành state Signals trong SignalStore.

Một cách phân chia:

| Dữ liệu | Chủ sở hữu phù hợp | Ghi chú |
|---|---|---|
| Giá trị input đang gõ, trạng thái touched/dirty | Reactive Form | Không copy thủ công mọi lần gõ nếu không cần |
| Query đã chuẩn hóa để thực hiện search | Method/payload tại lần submit | Snapshot tại thời điểm tạo request |
| HTTP results và status | SignalStore của feature | Một nơi điều phối lifecycle async |
| Danh sách visible và tổng số | `withComputed` | Không lưu thêm state dẫn xuất |
| Query chia sẻ qua URL | Router query params | Chọn URL làm nguồn sự thật nếu cần deep-link |
| Tenant và quyền đang hoạt động | Auth/session feature tin cậy | SignalStore reset theo thay đổi scope |

Ví dụ một form có hai field:

```ts
import { FormControl, FormGroup } from '@angular/forms';

const searchForm = new FormGroup({
  text: new FormControl('', { nonNullable: true }),
  cityId: new FormControl('', { nonNullable: true }),
});

// Khi người dùng nhấn tìm kiếm:
const snapshot = searchForm.getRawValue();
const text = snapshot.text.trim();
const cityId = snapshot.cityId || null;

store.setText(text);
store.setCity(cityId);
store.reload();
```

Trong snippet này, `store` là instance `EquipmentSearchStore` đã được inject. `getRawValue()` lấy snapshot hiện tại (cả những control disabled nếu có), nhưng **không nên gửi thẳng raw value cho API**: cần chọn field phù hợp và kiểm tra quyền/validation theo hợp đồng. Nếu form chỉ dùng để tìm kiếm, đôi khi form không cần thiết; input event + SignalStore như mục 12 đơn giản hơn.

### Khi query thuộc URL

Nếu bộ lọc phải hỗ trợ sao chép URL/back-forward, route query params nên điều khiển query. Một adapter đọc `ActivatedRoute.queryParamMap`, chuẩn hóa rồi gọi method store; nút chọn filter thực hiện `router.navigate` để đổi URL. Đừng vừa cập nhật SignalStore trực tiếp vừa cập nhật URL theo hai luồng độc lập không có thứ tự rõ ràng: quay lại bằng Back có thể hiển thị filter mới nhưng kết quả cũ.

Đây vẫn là **lý do để dùng SignalStore cho phần HTTP/result của feature**, không phải lý do để nhân đôi toàn bộ Router state trong store.

## 18. Chọn chính sách tải thay vì mặc định “mọi request đều latest-wins”

SignalStore có methods nhưng không làm mất những quyết định đã học về RxJS:

| Nghiệp vụ | Ví dụ | Chính sách |
|---|---|---|
| Search query độc nhất của một panel | `'xe' → 'máy'` | `switchMap`: chỉ kết quả mới nhất |
| Click tải khi đang tải cùng query | Nhấn nút nhiều lần | Có thể dùng `exhaustMap` để bỏ trùng hoặc `switchMap` để refresh; phải chọn |
| Hai card E-14/E-27 độc lập | Hai GET cùng loại | `mergeMap` phân vùng theo ID hoặc store con |
| Ghi từng thao tác theo thứ tự | Hai lệnh thay đổi hợp đồng | `concatMap` / command queue và API idempotency |
| Đổi tài khoản/tenant | Session A → B | Hủy scope cũ và xóa state/cache |

Nếu một feature cần tải **nhiều entity ID độc lập**, ví dụ E-14 và E-27 cùng lúc, một `rxMethod` với `switchMap` chung trong mục 11 sẽ hủy request E-14 khi E-27 được gửi. Điều đó **không đúng** với nhiều card độc lập. Khi ấy có thể dùng **một instance store trên mỗi card** (nếu các card thật sự độc lập), hoặc một store theo dictionary `byId[entityId]` với `requestId` và concurrency theo ID, hoặc giữ kiến trúc NgRx Effects nếu đã phù hợp.

**Điểm chọn kiến trúc:** SignalStore quản lý **state và API methods của một owner**; việc lựa chọn phương pháp RxJS vẫn phải phản ánh đúng phạm vi song song. Đừng chọn SignalStore chỉ vì API nghe “ngắn gọn” nếu mô hình dữ liệu/concurrency cần nhiều entity lane chưa được thiết kế.

### Bảng dấu hiệu phải nâng cấp mô hình

| Dấu hiệu mới xuất hiện | Không nên vá bằng | Cách cân nhắc |
|---|---|---|
| Hai panel phải hoạt động độc lập | Một `loading` toàn page | Hai store instance hoặc state theo key |
| Một request cũ vẫn cập nhật sau khi đổi tenant | Chỉ `patchState(initialState)` | Hủy subscription, epoch guard, reset cache |
| Cần lưu response của nhiều query server | Một `results` chung không có query key | Cache theo query+scope với TTL/invalidation |
| Nhiều màn hình cần cùng command/status | Copy cùng state vào mỗi SignalStore | Một owner chung hoặc NgRx Store/action flow |
| Nhiều loại command ghi cần audit | Đổi tên method cho giống action | Action-centric Store/Effects hoặc logging/reconciliation rõ |

## 19. Kiểm thử SignalStore thuần với fake API

SignalStore là injectable. Có thể test state và methods mà **không render component**; điều này làm rõ logic feature trước khi test DOM.

```ts
// equipment-search.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { of, Subject, throwError } from 'rxjs';

const e14: EquipmentSummary = {
  id: 'E-14',
  title: 'Xe đạp địa hình',
  cityId: 'HCM',
  available: true,
  pricePerDayVnd: 60000,
};

const e27: EquipmentSummary = {
  id: 'E-27',
  title: 'Máy ảnh',
  cityId: 'HN',
  available: false,
  pricePerDayVnd: 120000,
};

describe('EquipmentSearchStore', () => {
  it('computed lọc dữ liệu nguồn mà không thêm source state', () => {
    const api = {
      search: jasmine.createSpy('search').and.returnValue(of([e14, e27])),
    };
    TestBed.configureTestingModule({
      providers: [
        EquipmentSearchStore,
        { provide: EquipmentSearchApiService, useValue: api },
      ],
    });

    const store = TestBed.inject(EquipmentSearchStore);
    store.reload();
    expect(store.status()).toBe('success');
    expect(store.visibleCount()).toBe(2);

    store.setOnlyAvailable(true);
    expect(store.visibleCount()).toBe(1);
    expect(store.visibleResults().map(item => item.id))
      .toEqual(['E-14']);
    expect(api.search).toHaveBeenCalledTimes(1); // Chỉ lọc ở client.
  });

  it('request mới hủy request cũ và chỉ commit kết quả mới', () => {
    const first = new Subject<readonly EquipmentSummary[]>();
    const second = new Subject<readonly EquipmentSummary[]>();
    const api = {
      search: jasmine.createSpy('search').and.returnValues(
        first.asObservable(),
        second.asObservable(),
      ),
    };
    TestBed.configureTestingModule({
      providers: [
        EquipmentSearchStore,
        { provide: EquipmentSearchApiService, useValue: api },
      ],
    });

    const store = TestBed.inject(EquipmentSearchStore);
    store.setText('xe');
    store.reload();
    expect(store.status()).toBe('loading');
    expect(first.observers.length).toBe(1);

    store.setText('máy');
    store.reload();
    expect(first.observers.length).toBe(0);
    expect(second.observers.length).toBe(1);

    // Dù một nơi nào đó gọi next() lên Subject cũ,
    // inner đã bị unsubscribe, state không đổi.
    first.next([e14]);
    expect(store.status()).toBe('loading');

    second.next([e27]);
    second.complete();
    expect(store.status()).toBe('success');
    expect(store.results().map(item => item.id)).toEqual(['E-27']);
  });

  it('một HTTP error không làm rxMethod ngừng nhận lần gọi sau', () => {
    const api = {
      search: jasmine.createSpy('search').and.returnValues(
        throwError(() => new EquipmentSearchResponseError()),
        of([e14]),
      ),
    };
    TestBed.configureTestingModule({
      providers: [
        EquipmentSearchStore,
        { provide: EquipmentSearchApiService, useValue: api },
      ],
    });

    const store = TestBed.inject(EquipmentSearchStore);
    store.reload();
    expect(store.status()).toBe('error');
    expect(store.errorCode()).toBe('INVALID_RESPONSE');

    store.reload();
    expect(store.status()).toBe('success');
    expect(store.visibleCount()).toBe(1);
    expect(api.search).toHaveBeenCalledTimes(2);
  });
});
```

Ba ca này kiểm tra:

1. **Dẫn xuất**: đổi `onlyAvailable` không gọi API, không cần lưu `visibleCount` riêng.
2. **Cancellation**: request cũ mất subscriber khi request mới đến, kết quả cũ không thể overwrite.
3. **Resilience**: `tapResponse` xử lý lỗi inner để `rxMethod` vẫn hoạt động ở lần `reload` sau.

Nếu đang dùng Vitest/Jest thay vì Jasmine, thay `jasmine.createSpy` và matcher bằng API tương ứng. Đây là unit/integration-light test của store; vẫn cần HTTP-level test để chứng minh query params thật.

## 20. Kiểm thử HTTP params, reset scope và vòng đời

`HttpTestingController` giúp kiểm tra rằng SignalStore gọi đúng API và hủy đúng request cũ:

```ts
// equipment-search-http.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentSearchStore với HttpClient', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        EquipmentSearchStore,
        EquipmentSearchApiService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('dùng query mới và hủy GET cũ, sau đó lọc availability cục bộ', () => {
    const store = TestBed.inject(EquipmentSearchStore);
    const http = TestBed.inject(HttpTestingController);

    store.setText('xe');
    store.setCity('HCM');
    store.reload();
    const first = http.expectOne(req =>
      req.url === '/api/equipment/search'
      && req.params.get('q') === 'xe'
      && req.params.get('city') === 'HCM'
    );

    store.setText('máy');
    store.setCity(null);
    store.reload();
    const second = http.expectOne(req =>
      req.url === '/api/equipment/search'
      && req.params.get('q') === 'máy'
      && !req.params.has('city')
    );

    expect(first.cancelled).toBeTrue();
    second.flush([e14, e27]);
    expect(store.status()).toBe('success');
    expect(store.results().length).toBe(2);

    store.setOnlyAvailable(true);
    expect(store.visibleResults().map(item => item.id))
      .toEqual(['E-14']);
    http.expectNone('/api/equipment/search');
    http.verify({ ignoreCancelled: true });
  });

  it('đổi scope hủy HTTP và xóa dữ liệu của lượt cũ', () => {
    const store = TestBed.inject(EquipmentSearchStore);
    const http = TestBed.inject(HttpTestingController);

    store.setText('xe');
    store.reload();
    const active = http.expectOne('/api/equipment/search');
    expect(store.status()).toBe('loading');

    store.resetForScopeChange();
    expect(active.cancelled).toBeTrue();
    expect(store.text()).toBe('');
    expect(store.results()).toEqual([]);
    expect(store.status()).toBe('idle');

    http.verify({ ignoreCancelled: true });
  });
});
```

Trong test đầu, `e14/e27` dùng fixture được định nghĩa ở mục 19. API ở bài học **không tự lọc theo text** ở test giả lập: `flush([e14, e27])` mô phỏng server trả hai item; store chỉ thực hiện filter `onlyAvailable` sau khi nhận dữ liệu. Ở production, backend phải thực hiện query `text/city` theo hợp đồng; test HTTP chỉ kiểm tra request params và dữ liệu client nhận được.

`HttpTestingController.expectOne(...)` match request đang chờ theo URL và params; `cancelled === true` chứng minh subscription client đã unsubscribe, **không** chứng minh backend chưa nhận GET. `http.verify({ ignoreCancelled: true })` chấp nhận request đã bị hủy khi kết thúc test.

### Vòng đời store theo component provider

Muốn xác nhận injector thực sự sở hữu store, render một feature shell, inject store từ **injector của shell**, không phải root:

```ts
// Trích đoạn test component trong cùng TestBed setup HTTP.
const fixture = TestBed.createComponent(EquipmentSearchShellComponent);
const store = fixture.debugElement.injector.get(EquipmentSearchStore);
const http = TestBed.inject(HttpTestingController);

fixture.detectChanges();
store.setText('xe');
store.reload();
const request = http.expectOne('/api/equipment/search');

fixture.destroy(); // Destroy component-scoped store injector.
expect(request.cancelled).toBeTrue();
http.verify({ ignoreCancelled: true });
```

Đây là **một trích đoạn**, giả định `TestBed` đã đăng ký `provideHttpClient()`, `provideHttpClientTesting()` và các component standalone tương ứng. Store được cung cấp tại shell như mục 12, nên `fixture.debugElement.injector.get` nhận instance của shell. Khi shell bị destroy, `rxMethod` được dọn theo injection context của store; một singleton `providedIn: 'root'` sẽ có vòng đời khác.

## 21. Test ranh giới DI và DOM: hai panel phải độc lập

Cùng một loại SignalStore có thể được dùng trong hai instance search panel để tạo state độc lập. Đây là **test kiến trúc provider**, không chỉ test biến state.

```ts
// equipment-search-panels.spec.ts
import { By } from '@angular/platform-browser';
import { TestBed } from '@angular/core/testing';

describe('Feature-scoped SignalStore', () => {
  it('hai panel độc lập có hai store instance khác nhau', async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardWithTwoSearchesComponent],
      providers: [
        { provide: EquipmentSearchApiService, useValue: {
          search: () => of([]),
        }},
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(DashboardWithTwoSearchesComponent);
    fixture.detectChanges();

    const panels = fixture.debugElement.queryAll(
      By.directive(SearchPanelComponent)
    );
    expect(panels.length).toBe(2);

    const storeA = panels[0].injector.get(EquipmentSearchStore);
    const storeB = panels[1].injector.get(EquipmentSearchStore);
    expect(storeA).not.toBe(storeB);

    storeA.setText('xe');
    storeB.setText('máy');
    expect(storeA.text()).toBe('xe');
    expect(storeB.text()).toBe('máy');

    storeA.reload();
    expect(storeA.status()).toBe('success');
    expect(storeB.status()).toBe('idle');

    fixture.destroy();
  });
});
```

Test dùng `of` từ `rxjs`; cần import tương ứng. Chỉ một panel gọi `reload()`, nên dù cả hai panel dùng cùng class store và cùng fake API service, chúng không chia sẻ `status` hay `text`.

### Test hai child dùng chung shell store

Ngược lại, `EquipmentSearchShellComponent` cung cấp store cho cả filters và results. Có thể kiểm tra trong DOM:

```ts
// Trích đoạn trong TestBed có mock EquipmentSearchApiService.
const fixture = TestBed.createComponent(EquipmentSearchShellComponent);
fixture.detectChanges();

const store = fixture.debugElement.injector.get(EquipmentSearchStore);
const textInput = (fixture.nativeElement as HTMLElement)
  .querySelector('#query') as HTMLInputElement;
textInput.value = 'xe';
textInput.dispatchEvent(new Event('input', { bubbles: true }));

expect(store.text()).toBe('xe');
const button = (fixture.nativeElement as HTMLElement)
  .querySelector('button') as HTMLButtonElement;
button.click();

await fixture.whenStable();
fixture.detectChanges();
expect(store.status()).toBe('success');
fixture.destroy();
```

Với fake API trả `of([e14])`, kết quả phải xuất hiện trong `<app-search-results>` và tổng số ở `<app-search-summary>`. Khi test đúng nghĩa end-to-end DOM, hãy thêm assertions vào hai vùng đó, không chỉ kiểm tra state trong store. **Signals không có nghĩa DOM thay đổi trong cùng call stack**; `whenStable()/detectChanges()` làm điểm đồng bộ test phù hợp.

## 22. Các sai lầm thường gặp khi chọn SignalStore

| Dấu hiệu | Lỗi thiết kế | Cách khắc phục |
|---|---|---|
| Component chỉ có `isExpanded` nhưng tạo cả store | Abstraction không thêm giá trị | Dùng `signal(false)` tại component |
| Ba child cùng feature mà không chia sẻ kết quả | Mỗi child tự `providers: [Store]` | Provide ở một feature shell chung |
| Hai panel độc lập làm thay query của nhau | Store bị provide ở parent quá cao/root | Scope store tại từng panel |
| Logout nhưng kết quả tenant trước còn lại | Root singleton không reset/invalidate | Scope phù hợp hoặc reset/hủy request/cache có chủ đích |
| Query form và SignalStore lệch nhau | Hai nguồn dữ liệu input cùng writable | Chọn FormControl hoặc Store làm nguồn authoritative |
| URL hiển thị filter cũ, Store filter mới | Router và Store đồng bộ hai chiều không quy tắc | Chọn URL làm nguồn hoặc lập flow sync rõ ràng |
| `visibleCount` không khớp `visibleResults` | Lưu số đếm dưới dạng state sửa độc lập | Dùng `computed` dẫn xuất từ cùng nguồn |
| HTTP query A trả sau query B và ghi đè kết quả | Không có cancellation/correlation | `switchMap` và guard đúng scope |
| `patchState(initial)` mà HTTP cũ vẫn trả data | Reset UI không dọn resource | Hủy Observable đang chạy trước reset |
| Mọi lỗi HTTP khiến method không nhận command mới | Error thoát pipeline dài hạn | Bắt lỗi inner bằng `tapResponse` hoặc `catchError` đúng cấp |
| `rxMethod` được dùng cho một boolean đồng bộ | Áp công cụ async sai việc | Method sync + `patchState` đủ |
| Tự tạo `subscribe()` trong mỗi component | Subscription phân tán khó cleanup | SignalStore method hoặc `AsyncPipe`/`takeUntilDestroyed` |
| Dùng `switchMap` cho mọi command ghi | Nhầm GET latest-wins với POST nghiệp vụ | Chọn concurrency theo tác dụng của command |
| Request E-27 hủy E-14 dù hai card độc lập | Một pipeline `switchMap` toàn cục | Store per-card hoặc keyed concurrency/state |
| Cùng data nguồn nằm ở SignalStore và NgRx Store | Hai nguồn sự thật | Chọn owner, dẫn xuất/adapter thay vì copy mutable |
| Dùng client tenant ID để cho phép xem dữ liệu | Nhầm state UI với phân quyền | Server xác thực quyền và tenant mỗi request |
| `withHooks.onInit` gây HTTP ngoài dự kiến | Side effect tự chạy khi inject | Chỉ auto-load khi workflow thực sự yêu cầu |
| Có nhiều query server nhưng chỉ lưu `results` chung | Không có query key/cache status | Model response theo query+scope và invalidation |
| App cần action replay nhưng bỏ hết actions | Di cư làm mất contract/tooling | Giữ NgRx Store hoặc thiết kế giải pháp tương đương trước |
| Store quá lớn chứa mọi domain concern | Feature state không còn một trách nhiệm | Tách theo owner/lifecycle và hợp đồng chia sẻ |

### Checklist ra quyết định trước khi viết `signalStore(...)`

1. **State thuộc ai?** Một component, một feature shell, một route hay toàn ứng dụng?
2. **Ai được sửa?** Có methods mô tả nghiệp vụ, hay bất kỳ consumer nào cũng vá state?
3. **Có dữ liệu nào có thể dẫn xuất không?** Tránh thêm các field source không cần thiết.
4. **Khi tạo/destroy provider thì chuyện gì xảy ra?** Request, timer, subscription và cache còn sống bao lâu?
5. **Có mấy request cạnh tranh?** Một query mới nhất hay nhiều entity độc lập?
6. **Cần giữ state qua điều hướng không?** Nếu có, phạm vi provider nào phù hợp?
7. **Khi đổi user/tenant/logout, dữ liệu nào phải xóa và request nào phải hủy?**
8. **Có phụ thuộc hành vi NgRx action log/effects đang tồn tại không?** Di cư có làm mất một contract quan trọng?
9. **Có thể test state và I/O không cần render DOM không?** Nếu không, store đang trộn quá nhiều trách nhiệm?
10. **Lợi ích có lớn hơn độ phức tạp không?** Nếu một `signal` và một `computed` giải quyết đủ, không cần thêm abstraction.

## 23. Bài tập thực hành: chọn phương án và triển khai một feature

Một ứng dụng cho thuê thiết bị có các tình huống độc lập:

| Tình huống | Phạm vi sử dụng | Yêu cầu |
|---|---|---|
| A. Tooltip trên một card | Một component | Chỉ mở/đóng; không HTTP |
| B. Search thiết bị trong một route | Filters, results, summary | Query, GET, lỗi, hủy yêu cầu cũ |
| C. Hai panel Search trên dashboard | Hai workflow độc lập | Mỗi panel có query/kết quả riêng |
| D. Session và quyền người dùng | Nhiều route/feature | Logout, đổi tenant, bảo vệ dữ liệu |
| E. Tạo yêu cầu thuê | Nhiều màn hình, event chéo | Action/command, POST, idempotency, audit |

Dataset của trường hợp B/C gồm:

| Thiết bị | `cityId` | `available` | Giá/ngày |
|---|---|---|---:|
| `E-14` — Xe đạp địa hình | `HCM` | `true` | 60.000 VND |
| `E-27` — Máy ảnh | `HN` | `false` | 120.000 VND |

Phần này giả định API trả **cả hai thiết bị trong một response giả** để người học tập trung vào state; khi dùng server thật, backend chịu trách nhiệm lọc theo query. Không cộng hai mức giá thành một kết quả thuê, vì các thiết bị là bản ghi độc lập.

### Phần A — Quyết định kiến trúc

1. Với tình huống A, giải thích vì sao `signal(false)` phù hợp hơn một SignalStore chỉ chứa `isOpen`.
2. Với B, liệt kê các source fields, computed values và methods tối thiểu. Đặt provider ở đâu để filters/results/summary dùng cùng store?
3. Với C, dashboard render hai `SearchPanel`. Nếu cung cấp store ở dashboard thay vì từng panel, điều gì xảy ra khi người dùng gõ ở panel A?
4. Với D, bạn sẽ chọn NgRx Store, SignalStore root hay một auth service? Nêu điều kiện để lựa chọn đúng, thay vì trả lời bằng tên công cụ duy nhất.
5. Với E, điều gì khiến NgRx Store/Effects hoặc command handler có action-centric trace đáng cân nhắc hơn một store chỉ xử lý GET của feature?

### Phần B — Implement SignalStore cho B

6. Tạo `EquipmentSearchState` với `text`, `cityId`, `onlyAvailable`, `results`, `status`, `errorCode` và trạng thái ban đầu.
7. Dùng `withComputed` tạo `visibleResults`, `visibleCount`, `isEmpty`. Khi `onlyAvailable = true`, kết quả hiện những ID nào nếu API trả `[E-14,E-27]`?
8. Dùng `withMethods` viết `setText`, `setCity`, `setOnlyAvailable`, `reload`, `resetForScopeChange`.
9. Dùng `rxMethod` và `switchMap` để lần tìm kiếm thứ hai thay thế HTTP đang pending của lượt đầu. Vì sao không chỉ reset state khi query mới đến?
10. Trong request có text `'xe'`, city `'HCM'`, API service phải gửi những query params nào? Khi city `null` thì không được gửi tham số nào?
11. Khi API lỗi, làm sao chuyển state sang error nhưng luồng `rxMethod` vẫn nhận được lần `reload()` sau?
12. Nếu backend chuyển sang server-side paging, tại sao `visibleCount` của mảng client không đồng nghĩa tổng toàn hệ thống? Hợp đồng response cần thêm gì?

### Phần C — Vòng đời, concurrency và bảo mật

13. Khi người dùng chuyển tenant A sang tenant B trong khi GET A chưa xong, cần hủy gì, reset gì và kiểm tra gì phía backend?
14. Nếu route bị giữ lại bằng cơ chế route reuse, vì sao không thể mặc định provider sẽ destroy khi URL đổi?
15. Khi một feature cần tải **E-14 và E-27 độc lập cùng lúc**, một `switchMap` chung sẽ gây lỗi gì? Đề xuất hai thiết kế đúng hơn.
16. Nếu bắt đầu tạo hợp đồng bằng HTTP POST thay vì search GET, vì sao không được coi unsubscribe là hủy giao dịch server?
17. Nếu Store toàn cục đã giữ `equipmentEntities`, có nên copy toàn bộ vào SignalStore query local rồi cùng cập nhật hai phía không? Nêu chính sách owner phù hợp.

### Phần D — Kiểm thử

18. Viết test store với API giả `of([E-14, E-27])`, bật `onlyAvailable`, xác minh `visibleCount = 1` và không có HTTP lần hai.
19. Dùng hai `Subject` làm hai GET: gọi `reload()` lần 1, đổi text rồi `reload()` lần 2; xác minh subscription request 1 bị hủy và kết quả cuối chỉ chứa E-27.
20. Dùng `HttpTestingController` kiểm tra `q=xe`, `city=HCM`, hủy GET cũ khi query mới được gửi, và không gửi city khi `null`.
21. Viết test tạo hai `SearchPanel` dưới một dashboard, xác nhận hai injector trả **hai instance** store khác nhau; test đổi text A không ảnh hưởng B.
22. Viết test destroy shell trong lúc GET pending, xác minh `TestRequest.cancelled` là true. Nó **không** chứng minh điều gì về công việc server?

### Tự đối chiếu kết quả

**A:** `signal(false)` là đủ khi chỉ có boolean cục bộ. **B:** feature SignalStore được provide ở một shell chung để filters/results/summary đọc cùng một instance, dùng methods cho thay đổi state và `rxMethod` cho GET. **C:** provide tại **mỗi panel** để không chia sẻ query/results. **D/E:** quyết định theo vòng đời, tính chia sẻ, khả năng quan sát action và hợp đồng quyền, không dựa vào “cái nào mới hơn”.

Với response giả `[E-14,E-27]`, bật `onlyAvailable` chỉ còn **E-14**, `visibleCount = 1`, không phải lấy E-14 + E-27 thành một giao dịch. Query `text='xe'`, `cityId='HCM'` gửi `q=xe` và `city=HCM`; khi `cityId=null`, bỏ tham số `city`. Lần gọi `reload()` mới thay request cũ theo `switchMap`; `resetForScopeChange` phải **hủy HTTP trước khi reset** để ngăn response cũ làm hồi sinh dữ liệu.

Một root-scoped singleton có thể phù hợp với state toàn ứng dụng nếu cần chia sẻ và reset đúng phiên, nhưng không phải mặc định an toàn hơn. HTTP GET bị unsubscribe có thể abort phía client; với POST/PATCH không được suy backend đã rollback. Việc lựa chọn SignalStore không thay thế authorization server-side, data ownership hay chính sách idempotency.

## 24. Ghi nhớ

**SignalStore phù hợp khi một phạm vi component/feature cần một chủ sở hữu state rõ ràng, computed values, methods có nghĩa và luồng bất đồng bộ được quản lý theo vòng đời injector.** Nó đặc biệt hữu ích cho một màn hình có nhiều component con dùng chung query/result/loading/error nhưng không cần đưa mọi chi tiết UI lên NgRx Store toàn cục.

Không phải mọi state đều cần SignalStore: với một boolean UI, `signal()` đã đủ; với form phức tạp, `FormGroup` vẫn có nhiệm vụ riêng; với kiến trúc action-centric nhiều feature và yêu cầu audit/replay, NgRx Store/Effects vẫn là lựa chọn tốt. Chọn **phạm vi provider trước**, xác định **nguồn dữ liệu thật**, rồi mới quyết định `withState`, `withComputed`, `withMethods` và `rxMethod`.

Cuối cùng, **SignalStore không tự bảo đảm concurrency và bảo mật**. Request mới có hủy request cũ hay không phụ thuộc toán tử RxJS; đổi tenant đòi hỏi dọn request, reset cache và kiểm tra quyền ở backend. Kiểm thử state/computed, HTTP, cancellation, vòng đời provider và sự độc lập của nhiều instance sẽ chứng minh lựa chọn kiến trúc thực sự phù hợp, thay vì chỉ làm code ngắn hơn.
