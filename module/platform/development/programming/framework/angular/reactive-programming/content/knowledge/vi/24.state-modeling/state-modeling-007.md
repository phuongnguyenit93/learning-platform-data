# Thiết kế trạng thái thao tác thay vì một loading flag toàn cục

Một trang Angular thường thực hiện nhiều công việc bất đồng bộ: tải danh sách, lưu tùy chọn, xóa một dòng, gửi biểu mẫu hoặc kiểm tra dữ liệu từ server. Cách làm ban đầu rất dễ gặp là tạo một Signal `loading = signal(false)`, đặt `true` trước mọi HTTP request và đặt `false` trong `finalize`.

Cách này hoạt động khi trang **chỉ có đúng một tác vụ và không bao giờ chồng lấn**. Nhưng trong giao diện thực tế, HTTP GET A có thể đang chạy trong khi người dùng lưu tùy chọn B, hoặc tìm kiếm mới C đến khiến GET A bị hủy. Khi cả A, B và C cùng ghi vào `loading`, một lần hoàn tất hoặc hủy của A có thể tắt spinner của B/C, mở lại nút submit quá sớm hoặc khiến toàn màn hình bị khóa vì một tác vụ không liên quan.

Giải pháp là **trạng thái theo thao tác (operation-specific state)**: mỗi nhóm công việc có owner, vòng đời và state machine riêng. Có thể dẫn xuất một chỉ báo tổng hợp để hiển thị khi *bất kỳ* công việc nào đang chạy, nhưng **không dùng chỉ báo tổng hợp làm nguồn sự thật duy nhất để ra quyết định nghiệp vụ**.

Bài này thuộc chương **Thiết kế trạng thái** của module **ANGULAR_REACTIVE_PROGRAMMING**: kết hợp Angular Signals, RxJS và NgRx để tổ chức state và luồng event, kiểm soát subscription, hủy request lỗi thời và kiểm thử các chuyển trạng thái. Trọng tâm là mô hình hóa **mỗi thao tác như một quá trình có danh tính và kết quả**, thay vì chỉ bật/tắt một boolean chung.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân tích vì sao một `loading` toàn cục gây race condition khi nhiều HTTP/Observable chồng lấn.
2. Tách các thao tác `loadCatalog`, `savePreferences` và `deleteItem(id)` thành state riêng.
3. Dùng **discriminated union** thay vì nhiều boolean có thể mâu thuẫn (`loading`, `success`, `error`).
4. Định nghĩa transition hợp lệ: `idle → running → success/error`, cùng nhánh hủy và thử lại khi phù hợp.
5. Gắn **request ID / operation ID** vào state để bảo vệ kết quả khỏi một công việc lỗi thời.
6. Chọn đúng concurrency theo nghiệp vụ: `switchMap` cho GET latest-only, `exhaustMap` hoặc `concatMap` cho command ghi, `mergeMap` cho tác vụ độc lập.
7. Hiểu `finalize` chạy khi complete, error **hoặc unsubscribe**; không dùng nó để tuyên bố thành công hoặc xóa trạng thái của thao tác khác.
8. Viết service dùng private WritableSignal, public readonly Signal/`computed` và command method rõ ràng.
9. Thiết kế trạng thái theo từng ID trong danh sách, thay vì khóa tất cả các nút Xóa bằng một cờ.
10. Kiểm thử hai thao tác đồng thời, GET cũ bị cancel, một lần lưu trùng bị từ chối, lỗi và retry, destroy owner và các invariant.

## 1. Một loading flag toàn cục: lỗi xảy ra thế nào?

Mẫu thường gặp:

~~~ts
import { signal } from '@angular/core';
import { finalize } from 'rxjs';

readonly loading = signal(false);

loadCatalog(): void {
  this.loading.set(true);

  this.http.get('/api/catalog').pipe(
    finalize(() => this.loading.set(false)),
  ).subscribe();
}

savePreferences(): void {
  this.loading.set(true);

  this.http.put('/api/preferences', this.draft()).pipe(
    finalize(() => this.loading.set(false)),
  ).subscribe();
}
~~~

Code trông có vẻ đúng: mỗi thao tác bật cờ khi bắt đầu, rồi tắt cờ khi subscription kết thúc. Nhưng `loading` đang cố mô tả **hai trạng thái độc lập chỉ bằng một bit**.

### 1.1. Diễn tiến race condition

~~~text
Thời gian     GET danh mục        PUT tùy chọn       loading toàn cục
t0            bắt đầu                              true
t1                                 bắt đầu          true
t2            hoàn tất                             false  <-- SAI
t3                                 vẫn đang chạy    false  <-- SAI
t4                                 hoàn tất         false
~~~

Tại `t2`, GET hoàn tất và chạy `finalize(() => loading.set(false))`. Nhưng PUT vẫn pending. Nếu nút Lưu có `[disabled]="loading()"`, người dùng có thể bấm Lưu lần nữa trong khi request cũ chưa xong.

Trường hợp ngược lại: một tác vụ upload kéo dài vô tình khóa nút Tìm kiếm không liên quan chỉ vì cả hai cùng đọc `loading()`.

### 1.2. Hủy request cũ còn khó thấy hơn

~~~text
t0: GET A bắt đầu            loading=true
t1: GET B thay A bằng switchMap
    - A bị unsubscribe
    - finalize của A chạy     loading=false (có thể sai)
    - B vẫn đang pending
t2: GET B trả thành công     loading=false
~~~

`finalize` **không chỉ chạy khi hoàn tất thành công**. Nó còn chạy khi lỗi hoặc unsubscribe. Tắt cờ chung từ callback của A có thể đè lên trạng thái của B.

### 1.3. Boolean không cho biết điều quan trọng

`loading() === true` không trả lời được:

- Công việc nào đang chạy: tải danh sách, lưu biểu mẫu hay xóa ID `p42`?
- Lần tải này thuộc từ khóa nào?
- Request mới đã thay thế request cũ chưa?
- Có thể cho phép thao tác B trong lúc A chạy không?
- Sau lỗi, nên retry request nào?
- Đã lưu thành công hay chỉ vừa hết loading?
- Nếu một request bị hủy vì điều hướng, cần hiển thị gì?

Một boolean chỉ có thể là **giá trị dẫn xuất** cho nhu cầu rất hẹp, không phải toàn bộ mô hình trạng thái thao tác.

## 2. Định nghĩa ranh giới thao tác trước khi viết code

Trước khi chọn operator RxJS, phân loại công việc theo **ý định nghiệp vụ và phạm vi độc lập**.

| Thao tác | Input | Có thể chồng lấn với thao tác khác? | Concurrency mong muốn | UI phụ thuộc |
| --- | --- | --- | --- | --- |
| `loadCatalog(query)` | Từ khóa đã gửi | Có, có thể chạy đồng thời với lưu tùy chọn | Chỉ giữ GET mới nhất | Khu vực danh mục |
| `savePreferences(prefs)` | Snapshot tùy chọn | Có, không chặn GET danh mục | Một lần lưu tại một thời điểm | Nút Lưu tùy chọn |
| `deleteItem(id)` | ID sản phẩm | Có, có thể xóa các ID khác nhau | Một DELETE cho mỗi ID đang chạy | Nút Xóa của chính dòng |
| `uploadFile(file)` | File và ID upload | Có thể song song theo giới hạn | Theo ID hoặc hàng đợi | Progress của từng tệp |
| `submitPayment(command)` | Mã giao dịch, idempotency key | Không thể tùy tiện bỏ lần đã chấp nhận | Theo hợp đồng server | Submit/transaction state |

Một thao tác **không nhất thiết bằng một endpoint**. Ví dụ “đặt hàng” có thể gồm kiểm tra tồn kho, tạo đơn và xác nhận; đó là một nghiệp vụ có owner/lifecycle riêng, không nên tách tùy tiện thành ba cờ boolean rời để caller tự phối hợp.

### 2.1. Đừng tạo một state cho mỗi dòng code

Mô hình quá chi tiết cũng khó bảo trì. Các bước nội bộ của một command có thể thuộc cùng một operation nếu chúng có chung:

- Quyền sở hữu và thời điểm bắt đầu/kết thúc.
- Chính sách hủy/kiểm tra lại.
- UI và quyết định cho phép hành động tiếp theo.
- Một kết quả thành công/thất bại có ý nghĩa với người dùng.

Chọn ranh giới theo **điều người dùng làm được và điều backend bảo đảm**, không theo số hàm gọi HTTP.

### 2.2. Tách “load dữ liệu” và “lưu dữ liệu”

Hai hoạt động độc lập có thể cần hiển thị đồng thời:

~~~text
Khu vực danh mục:      Đang tải danh sách...
Khu vực tùy chọn:      Đã lưu thành công.
Nút Làm mới danh mục:  Đang bận theo GET.
Nút Lưu tùy chọn:      Cho phép lưu lần mới.
~~~

Điều này không mâu thuẫn. Nó chỉ khó biểu diễn bằng một `loading` chung.

## 3. Từ boolean sang discriminated union

Thay vì:

~~~ts
interface WeakOperationState {
  loading: boolean;
  success: boolean;
  error: boolean;
}
~~~

mô hình trên cho phép các tổ hợp vô nghĩa:

~~~ts
{ loading: true, success: true, error: true }
~~~

Hãy dùng một trường phân biệt:

~~~ts
type BasicOperationState =
  | { kind: 'idle' }
  | { kind: 'running' }
  | { kind: 'succeeded' }
  | { kind: 'failed'; message: string };
~~~

Mỗi giá trị chỉ đại diện cho một trạng thái. TypeScript hỗ trợ thu hẹp kiểu khi kiểm tra `kind`.

~~~ts
function messageFor(state: BasicOperationState): string {
  switch (state.kind) {
    case 'idle':
      return 'Chưa có thao tác';
    case 'running':
      return 'Đang thực hiện';
    case 'succeeded':
      return 'Hoàn tất';
    case 'failed':
      return state.message;
  }
}
~~~

### 3.1. Vì sao cần dữ liệu của chính thao tác?

Trong ứng dụng thực, biết trạng thái `running` chưa đủ. Ta muốn biết **lượt nào**, **đối tượng nào** và **snapshot tham số nào** đang được xử lý.

~~~ts
type LoadCatalogState =
  | { kind: 'idle' }
  | {
      kind: 'loading';
      requestId: number;
      query: string;
    }
  | {
      kind: 'success';
      requestId: number;
      query: string;
      items: readonly Product[];
    }
  | {
      kind: 'empty';
      requestId: number;
      query: string;
    }
  | {
      kind: 'error';
      requestId: number;
      query: string;
      message: string;
    };
~~~

Giá trị thành công/empty/error mang theo `query` và `requestId` để UI biết nó thuộc **lượt tải nào**. Nút “Thử lại” có thể gửi lại `query` đã thất bại, ngay cả khi người dùng đã chỉnh draft trong ô nhập.

### 3.2. State lưu có ngữ nghĩa khác state tải

~~~ts
interface Preferences {
  readonly emailEnabled: boolean;
}

type SavePreferencesState =
  | { kind: 'idle' }
  | {
      kind: 'saving';
      operationId: number;
      submitted: Preferences;
    }
  | {
      kind: 'saved';
      operationId: number;
      persisted: Preferences;
    }
  | {
      kind: 'error';
      operationId: number;
      submitted: Preferences;
      message: string;
    };
~~~

Đây là một **state machine riêng**. Không ép cả GET và PUT vào cùng một biến `operationState` nếu chúng có thể diễn ra song song.

### 3.3. Không phải mọi trạng thái đều phải có trong mỗi operation

Một GET trả `[]` nên có thể tách `empty` với `error`. Một PUT lưu tùy chọn có thể không cần `empty` nhưng cần `saved`. Một upload cần thêm `progress`. Một cancel do người dùng chủ động có thể cần `cancelled`; còn cancel vì query mới thay thế có thể chỉ cần chuyển trực tiếp sang `loading` của lượt mới.

**Từng thao tác có hợp đồng và trạng thái hợp lý của riêng nó.** Không thêm variant chỉ vì thấy một enum tổng quát có nhiều giá trị.

## 4. Sơ đồ state machine cho thao tác

Một thao tác tải latest-only:

~~~mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Loading: search(query)
  Loading --> Loading: search(query mới) / hủy inner cũ
  Loading --> Success: HTTP có item
  Loading --> Empty: HTTP trả []
  Loading --> Error: HTTP thất bại
  Success --> Loading: refresh/search
  Empty --> Loading: refresh/search
  Error --> Loading: retry/search
  Loading --> Idle: query không hợp lệ
~~~

Một lệnh lưu một lần tại một thời điểm:

~~~mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Saving: save(snapshot)
  Saving --> Saved: server xác nhận
  Saving --> Error: server trả lỗi
  Saving --> Saving: click trùng / từ chối
  Saved --> Saving: save lần mới
  Error --> Saving: retry(snapshot)
~~~

Hai sơ đồ khác nhau ở chỗ: **lượt GET mới có thể thay thế GET cũ**, còn **lượt lưu mới khi đang saving** cần một chính sách riêng (bỏ qua, xếp hàng hoặc trả “busy”). Không áp dụng `switchMap` mặc định cho lệnh ghi quan trọng.

### 4.1. Một state transition phải gắn với owner

Khi tác vụ hoàn tất, chỉ state của **tác vụ ấy** được đổi:

~~~ts
// Đúng ranh giới:
catalogState.set({ kind: 'success', ... });
saveState.set({ kind: 'saved', ... });

// Không dùng:
globalLoading.set(false);
~~~

Nếu cần một spinner cấp trang, hãy **dẫn xuất** từ các state thành phần:

~~~ts
const isAnyBusy = computed(() =>
  catalogState().kind === 'loading' ||
  saveState().kind === 'saving',
);
~~~

`isAnyBusy` là thông tin tổng hợp hợp lệ, nhưng không nên dùng nó làm lý do khóa tất cả các nút nếu nghiệp vụ cho phép hoạt động song song.

## 5. Danh tính request và nguyên tắc “kết quả cũ không được thắng”

Giả sử bộ lọc được gửi lần lượt:

~~~text
Request 41: query="angular"  -> GET A
Request 42: query="rxjs"     -> GET B
~~~

Nếu kết quả của A tới sau khi B bắt đầu, không được cập nhật màn hình như thể A còn là truy vấn hiệu lực.

`switchMap` giải quyết phần lớn trường hợp bằng cách **unsubscribe inner A khi request B được xử lý**. Gắn thêm `requestId` trong state giúp:

- Diễn giải log/test dễ dàng.
- Bảo vệ callback/adapter nằm ngoài chuỗi hủy khi cần.
- Biết state nào là kết quả của request nào.
- Không dùng chung một `finally` không có danh tính để cập nhật trạng thái hiện tại.

### 5.1. Snapshot input tại thời điểm nhận command

~~~ts
search(rawQuery: string): void {
  const query = rawQuery.trim();
  const requestId = ++this.loadSerial;

  this.loadRequested.next({ requestId, query });
}
~~~

Nếu người dùng sửa ô nhập sau khi gửi, request vẫn dùng `query` đã chụp. Nút Retry cần biết **query đã thất bại**, không tự đọc draft mới rồi phát hiện server nhận thứ khác.

### 5.2. Operation ID không tự giải quyết concurrency

Một ID giúp nhận diện lượt, nhưng không thay thế operator hủy:

~~~ts
// Chỉ check ID sau khi mọi GET đều chạy đến kết thúc:
mergeMap(command => api.load(command.query))
~~~

Nếu các request tốn tài nguyên, việc để tất cả chạy rồi bỏ kết quả cũ vẫn lãng phí. Với GET latest-only, `switchMap` thường tốt hơn; ID guard có thể là **lớp bảo vệ bổ sung**.

## 6. Chọn concurrency theo thao tác, không theo thói quen

| Operator | Khi event mới đến | Trường hợp điển hình |
| --- | --- | --- |
| `switchMap` | Hủy subscription inner cũ, theo dõi inner mới | GET tìm kiếm, xem chi tiết ID mới |
| `exhaustMap` | Bỏ event mới khi inner còn chạy | Nút Submit chỉ nhận một lần lúc bận |
| `concatMap` | Xếp hàng các event, xử lý tuần tự | Lệnh ghi đã chấp nhận cần giữ thứ tự |
| `mergeMap` | Cho phép nhiều inner song song | Upload/tác vụ độc lập, có thể giới hạn concurrency |

Không có operator nào “luôn đúng”. Chính sách phụ thuộc hợp đồng:

- GET chỉ cần dữ liệu mới nhất → `switchMap`.
- Mỗi thao tác thanh toán đã chấp nhận phải được xử lý → hàng đợi/idempotency và xác nhận server; không tùy tiện hủy.
- Một form không được bấm Lưu hai lần trong lúc bận → `exhaustMap` hoặc guard trước khi gửi.
- Xóa hai dòng khác nhau → có thể cho chạy song song nhưng **giữ trạng thái theo ID**.

### 6.1. `finalize` không phải success callback

~~~ts
return http.get('/api/catalog').pipe(
  finalize(() => {
    // Chạy khi complete, error hoặc unsubscribe.
  }),
);
~~~

Nếu một GET bị `switchMap` hủy, `finalize` của GET đó **cũng chạy**. Vì thế:

~~~ts
// Sai khi nhiều công việc cùng dùng cờ:
finalize(() => globalLoading.set(false))
~~~

Giải pháp không phải “đặt nhiều setTimeout để sửa thứ tự”; giải pháp là **đúng state owner**, và nếu cần cleanup kỹ thuật thì `finalize` chỉ dọn tài nguyên thuộc subscription đó.

### 6.2. Không đồng nhất client unsubscribe với server rollback

`HttpClient` có thể hủy request phía client khi unsubscribe, nhưng backend có thể đã nhận và xử lý. Điều này đặc biệt quan trọng với PUT/POST/DELETE: **không coi việc UI rời màn hình hoặc một subscription dừng là bằng chứng thao tác ghi đã được hoàn tác**.

Với các command quan trọng, cần operation key, versioning/idempotency và xác nhận từ server theo nghiệp vụ.

## 7. Thiết kế một service có hai state độc lập

Bối cảnh ví dụ: trang quản trị có **danh mục sản phẩm** cần tìm kiếm và một mục **tùy chọn nhận email** cần lưu. Hai phần độc lập về dữ liệu và có thể chồng lấn:

- Tìm từ khóa mới phải hủy GET cũ; một GET không liên quan không được khóa nút lưu tùy chọn.
- Nút Lưu phải tránh gửi hai PUT đồng thời khi đang saving, nhưng không được khóa khu vực tìm kiếm.
- Mỗi phần hiển thị loading, success/error riêng.
- Retry GET dùng query thất bại; retry PUT dùng **snapshot tùy chọn** đã gửi mà server từ chối.
- State được công bố chỉ đọc để component không thể gán trạng thái “đã lưu” trước khi có phản hồi.

### 7.1. Model nghiệp vụ

~~~ts
export interface Product {
  readonly id: string;
  readonly name: string;
}

export interface Preferences {
  readonly emailEnabled: boolean;
}

export type CatalogState =
  | { kind: 'idle' }
  | {
      kind: 'loading';
      requestId: number;
      query: string;
    }
  | {
      kind: 'success';
      requestId: number;
      query: string;
      items: readonly Product[];
    }
  | {
      kind: 'empty';
      requestId: number;
      query: string;
    }
  | {
      kind: 'error';
      requestId: number;
      query: string;
      message: string;
    };

export type SaveState =
  | { kind: 'idle' }
  | {
      kind: 'saving';
      operationId: number;
      submitted: Preferences;
    }
  | {
      kind: 'saved';
      operationId: number;
      persisted: Preferences;
    }
  | {
      kind: 'error';
      operationId: number;
      submitted: Preferences;
      message: string;
    };
~~~

State GET mang `query`, state PUT mang `submitted`/`persisted`. Mỗi nhánh có dữ liệu đủ để render và để test quy tắc retry.

### 7.2. Kiểu command nội bộ và kết quả

~~~ts
interface LoadCommand {
  readonly requestId: number;
  readonly query: string;
}

interface SaveCommand {
  readonly operationId: number;
  readonly submitted: Preferences;
}

type CatalogOutcome = Extract<
  CatalogState,
  { kind: 'success' | 'empty' | 'error' }
>;

type SaveOutcome = Extract<
  SaveState,
  { kind: 'saved' | 'error' }
>;
~~~

Các kiểu nội bộ giúp operator `map`/`catchError` trả đúng variant. Command được gửi qua `Subject` **private**; component không có quyền `next` trực tiếp hay sửa ID.

## 8. Ví dụ Angular hoàn chỉnh: CatalogPreferencesStore

Service sau dùng Signals để giữ state, RxJS để điều phối event và HTTP. Nó minh họa hai pipeline độc lập, mỗi pipeline có lifecycle theo service instance.

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  exhaustMap,
  map,
  of,
  switchMap,
} from 'rxjs';

interface Product {
  readonly id: string;
  readonly name: string;
}

interface Preferences {
  readonly emailEnabled: boolean;
}

type CatalogState =
  | { kind: 'idle' }
  | { kind: 'loading'; requestId: number; query: string }
  | {
      kind: 'success';
      requestId: number;
      query: string;
      items: readonly Product[];
    }
  | { kind: 'empty'; requestId: number; query: string }
  | {
      kind: 'error';
      requestId: number;
      query: string;
      message: string;
    };

type SaveState =
  | { kind: 'idle' }
  | {
      kind: 'saving';
      operationId: number;
      submitted: Preferences;
    }
  | {
      kind: 'saved';
      operationId: number;
      persisted: Preferences;
    }
  | {
      kind: 'error';
      operationId: number;
      submitted: Preferences;
      message: string;
    };

type CatalogOutcome = Extract<
  CatalogState,
  { kind: 'success' | 'empty' | 'error' }
>;

type SaveOutcome = Extract<
  SaveState,
  { kind: 'saved' | 'error' }
>;

interface LoadCommand {
  readonly requestId: number;
  readonly query: string;
}

interface SaveCommand {
  readonly operationId: number;
  readonly submitted: Preferences;
}

@Injectable()
export class CatalogPreferencesStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private loadSerial = 0;
  private saveSerial = 0;

  private readonly loadRequested = new Subject<LoadCommand>();
  private readonly saveRequested = new Subject<SaveCommand>();

  private readonly catalogSource = signal<CatalogState>({
    kind: 'idle',
  });

  private readonly saveSource = signal<SaveState>({
    kind: 'idle',
  });

  private readonly persistedSource = signal<Preferences>({
    emailEnabled: false,
  });

  // Bên ngoài chỉ đọc, không gọi .set() hoặc .update().
  readonly catalogState = this.catalogSource.asReadonly();
  readonly saveState = this.saveSource.asReadonly();
  readonly persistedPreferences = this.persistedSource.asReadonly();

  readonly isCatalogLoading = computed(
    () => this.catalogState().kind === 'loading',
  );

  readonly isSavingPreferences = computed(
    () => this.saveState().kind === 'saving',
  );

  // Chỉ để hiển thị tình trạng tổng hợp.
  readonly activeOperationCount = computed(() =>
    Number(this.isCatalogLoading()) +
    Number(this.isSavingPreferences()),
  );

  readonly isAnyBusy = computed(
    () => this.activeOperationCount() > 0,
  );

  constructor() {
    // Pipeline 1: GET mới nhất thay thế GET cũ.
    this.loadRequested.pipe(
      switchMap(({ requestId, query }) => {
        if (query.length < 2) {
          this.catalogSource.set({ kind: 'idle' });
          return EMPTY;
        }

        this.catalogSource.set({
          kind: 'loading',
          requestId,
          query,
        });

        return this.http.get<Product[]>('/api/catalog', {
          params: { q: query },
        }).pipe(
          map((items): CatalogOutcome =>
            items.length === 0
              ? { kind: 'empty', requestId, query }
              : {
                  kind: 'success',
                  requestId,
                  query,
                  items,
                },
          ),
          catchError(() => of<CatalogOutcome>({
            kind: 'error',
            requestId,
            query,
            message: 'Không tải được danh mục. Hãy thử lại.',
          })),
        );
      }),
      // Owner destroy -> outer + HTTP inner đều được dọn.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(outcome => {
      // Lớp bảo vệ: kết quả không thuộc request hiệu lực
      // không được cập nhật state.
      if (outcome.requestId === this.loadSerial) {
        this.catalogSource.set(outcome);
      }
    });

    // Pipeline 2: chỉ nhận một PUT trong lúc đang saving.
    this.saveRequested.pipe(
      exhaustMap(({ operationId, submitted }) => {
        this.saveSource.set({
          kind: 'saving',
          operationId,
          submitted,
        });

        return this.http.put<Preferences>(
          '/api/preferences',
          submitted,
        ).pipe(
          map((persisted): SaveOutcome => ({
            kind: 'saved',
            operationId,
            persisted,
          })),
          catchError(() => of<SaveOutcome>({
            kind: 'error',
            operationId,
            submitted,
            message: 'Không lưu được tùy chọn. Hãy thử lại.',
          })),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(outcome => {
      if (outcome.operationId !== this.saveSerial) {
        return;
      }

      if (outcome.kind === 'saved') {
        this.persistedSource.set(outcome.persisted);
      }

      this.saveSource.set(outcome);
    });
  }

  searchCatalog(rawQuery: string): void {
    const query = rawQuery.trim();
    const requestId = ++this.loadSerial;

    // Request mới hoặc query không hợp lệ đều làm inner cũ
    // bị switchMap unsubscribe.
    this.loadRequested.next({ requestId, query });
  }

  retryFailedCatalog(): boolean {
    const state = this.catalogState();

    if (state.kind !== 'error') {
      return false;
    }

    this.searchCatalog(state.query);
    return true;
  }

  refreshCatalog(): boolean {
    const state = this.catalogState();

    if (state.kind === 'idle') {
      return false;
    }

    this.searchCatalog(state.query);
    return true;
  }

  savePreferences(next: Preferences): boolean {
    // Guard công khai: gọi lần hai khi bận trả về từ chối.
    if (this.saveState().kind === 'saving') {
      return false;
    }

    const operationId = ++this.saveSerial;

    // Chụp snapshot; không giữ reference mutable từ caller.
    const submitted: Preferences = {
      emailEnabled: next.emailEnabled,
    };

    this.saveRequested.next({ operationId, submitted });
    return true;
  }

  retryFailedSave(): boolean {
    const state = this.saveState();

    if (state.kind !== 'error') {
      return false;
    }

    return this.savePreferences(state.submitted);
  }
}
~~~

### 8.1. Tại sao state được giữ private?

`catalogSource`, `saveSource` và `persistedSource` là WritableSignals thuộc service. Component chỉ có thể đọc `catalogState()`, `saveState()` và gọi command. Nó không được tự viết:

~~~ts
// Không tồn tại trên public Signal:
store.saveState.set({ kind: 'saved', ... });
~~~

Điều này bảo đảm **trạng thái thành công chỉ được tạo sau response HTTP phù hợp**, không do một nút bấm tự gán.

### 8.2. Vì sao có hai Subject và hai pipeline?

- `loadRequested` mang lệnh GET; policy `switchMap` hủy GET cũ.
- `saveRequested` mang lệnh PUT; policy `exhaustMap` không nhận PUT mới khi PUT cũ chưa kết thúc.
- Hai pipeline không cản trở nhau, nên GET và PUT **có thể cùng pending**.
- `takeUntilDestroyed` đặt **sau higher-order operator**, bảo đảm khi owner destroy, inner HTTP còn sống được unsubscribe.

Subject không được công bố public: component chỉ gọi `searchCatalog()`/`savePreferences()`, để service kiểm soát input và ngữ nghĩa concurrency.

### 8.3. Không có `finalize` cập nhật state trong ví dụ

Kết quả `success/empty/error` đến từ **emission của inner Observable được chấp nhận**. Khi GET A bị hủy để thay bằng B, không có emission “thành công giả” từ A. Bắt đầu B đặt `catalogState = loading(B)`, không phụ thuộc callback `finalize(A)`.

Nếu cần `finalize` để dọn timer/diagnostic của **chính subscription** thì được, nhưng không dùng nó để tắt một loading flag toàn cục.

### 8.4. Số thứ tự request được cập nhật trước khi phát command

Trong `searchCatalog()`, `loadSerial` tăng **trước** `loadRequested.next(...)`. Vì Subject phát đồng bộ đến subscriber hiện hành, nếu nguồn inner có emission đồng bộ (ví dụ test double `of(...)`), guard `outcome.requestId === loadSerial` vẫn đúng.

Tương tự, `saveSerial` tăng trước khi phát `saveRequested.next(...)`. Guard `saving` trả false cho lần submit lặp; `exhaustMap` là lớp bảo vệ concurrency trong pipeline.

### 8.5. Cảnh báo về code chạy sau owner destroy

Service đã bị destroy không nên tiếp tục được gọi từ event callback còn treo bên ngoài. `takeUntilDestroyed` kết thúc subscriptions, nhưng method như `searchCatalog()` vẫn là method JavaScript nếu ai đó giữ reference của object cũ. Hãy giao quyền sở hữu và teardown callback đúng scope; không coi việc gọi vào một service đã destroy là luồng hợp lệ cần hỗ trợ.

## 9. Component chỉ đọc state từng thao tác

Một component demo cho phép thử song song GET và PUT. Các nút đọc **state của riêng thao tác liên quan**, không đọc `isAnyBusy` để khóa cả màn hình.

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-catalog-preferences',
  standalone: true,
  providers: [CatalogPreferencesStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-labelledby="catalog-heading">
      <h2 id="catalog-heading">Danh mục</h2>

      <label for="catalog-query">Tìm sản phẩm</label>
      <input
        id="catalog-query"
        [value]="queryDraft()"
        (input)="onQueryInput($event)"
      />

      <button
        type="button"
        (click)="search()"
      >
        Tìm
      </button>

      <button
        type="button"
        (click)="store.refreshCatalog()"
        [disabled]="store.catalogState().kind === 'idle'"
      >
        Làm mới danh mục
      </button>

      @if (store.catalogState(); as catalog) {
        @switch (catalog.kind) {
          @case ('idle') {
            <p>Nhập ít nhất hai ký tự để tìm.</p>
          }
          @case ('loading') {
            <p role="status">
              Đang tải "{{ catalog.query }}"...
            </p>
          }
          @case ('success') {
            <ul>
              @for (item of catalog.items; track item.id) {
                <li>{{ item.name }}</li>
              }
            </ul>
          }
          @case ('empty') {
            <p>Không có sản phẩm phù hợp.</p>
          }
          @case ('error') {
            <p role="alert">{{ catalog.message }}</p>
            <button
              type="button"
              (click)="store.retryFailedCatalog()"
            >
              Thử tải lại
            </button>
          }
        }
      }
    </section>

    <section aria-labelledby="prefs-heading">
      <h2 id="prefs-heading">Tùy chọn</h2>

      <label for="email">
        <input
          id="email"
          type="checkbox"
          [checked]="emailDraft()"
          (change)="onEmailChange($event)"
        />
        Nhận thông báo qua email
      </label>

      <button
        type="button"
        (click)="save()"
        [disabled]="store.isSavingPreferences()"
      >
        Lưu tùy chọn
      </button>

      @if (store.saveState(); as saveOperation) {
        @switch (saveOperation.kind) {
          @case ('idle') {
            <p>Chưa lưu trong phiên này.</p>
          }
          @case ('saving') {
            <p role="status">Đang lưu tùy chọn...</p>
          }
          @case ('saved') {
            <p>Đã lưu thành công.</p>
          }
          @case ('error') {
            <p role="alert">{{ saveOperation.message }}</p>
            <button
              type="button"
              (click)="store.retryFailedSave()"
            >
              Thử lưu lại
            </button>
          }
        }
      }
    </section>

    <p>
      Số thao tác đang hoạt động:
      {{ store.activeOperationCount() }}
    </p>
  `,
})
export class CatalogPreferencesComponent {
  readonly store = inject(CatalogPreferencesStore);

  readonly queryDraft = signal('');
  readonly emailDraft = signal(false);

  onQueryInput(event: Event): void {
    const element = event.target as HTMLInputElement | null;

    if (element) {
      this.queryDraft.set(element.value);
    }
  }

  onEmailChange(event: Event): void {
    const element = event.target as HTMLInputElement | null;

    if (element) {
      this.emailDraft.set(element.checked);
    }
  }

  search(): void {
    this.store.searchCatalog(this.queryDraft());
  }

  save(): void {
    this.store.savePreferences({
      emailEnabled: this.emailDraft(),
    });
  }
}
~~~

Giả định ứng dụng đã cấu hình `provideHttpClient()`, API `GET /api/catalog?q=...` trả `Product[]` và `PUT /api/preferences` trả `Preferences` đã được server xác nhận. Component không bắt đầu tải ban đầu để ví dụ dễ quan sát: tìm kiếm chỉ chạy khi người dùng bấm Tìm. Nếu muốn tìm theo mỗi lần gõ, có thể chuyển luồng `queryDraft` sang RxJS `debounceTime`/`distinctUntilChanged` và giữ chính sách `switchMap` trong service.

### 9.1. Nút nào bị disable?

Nút **Lưu tùy chọn** chỉ disable khi `saveState.kind === 'saving'`. Nó vẫn dùng được trong lúc GET danh mục pending. Nút **Tìm** vẫn dùng được khi PUT pending; truy vấn mới có thể thay GET cũ.

Nếu muốn chống double click Tìm cùng query, đó là một chính sách khác (debounce, distinct hoặc guard). Không dùng một `loading` chung để vô tình khóa mọi thao tác.

### 9.2. Tại sao không dùng `activeOperationCount() > 0` để khóa tất cả?

`activeOperationCount` phục vụ hiển thị tổng thể: “hiện đang có hai công việc”. Nó **không nói** công việc nào phải chặn một button cụ thể.

Một nút Lưu không được phép hoạt động dựa vào **`isSavingPreferences()`**, không phải `isAnyBusy()`. Một dòng Xóa phải dựa vào state của chính ID đó, không phải số tác vụ toàn trang.

### 9.3. Khác nhau giữa draft và snapshot đã gửi

`emailDraft()` là lựa chọn đang hiển thị/được chỉnh sửa. Khi nhấn Lưu, service chụp một `submitted: Preferences` riêng. Nếu người dùng chỉnh checkbox trong lúc PUT đang pending, **response hiện hành thuộc snapshot lúc bấm**, không tự động biến thành xác nhận rằng draft mới nhất đã được lưu.

Giao diện thật có thể khóa chỉnh draft khi saving, hoặc hiển thị nhãn “bạn có thay đổi chưa lưu” bằng cách so sánh draft với `persistedPreferences()`. Quy tắc này là **derived UI state**, không phải một lý do quay về cờ loading toàn cục.

## 10. Dòng thời gian hai thao tác độc lập

~~~mermaid
sequenceDiagram
  participant U as Người dùng
  participant C as Component
  participant S as CatalogPreferencesStore
  participant G as GET /api/catalog
  participant P as PUT /api/preferences
  U->>C: Bấm Tìm "angular"
  C->>S: searchCatalog("angular")
  S->>S: catalog=loading(A)
  S->>G: subscribe GET A
  U->>C: Bấm Lưu tùy chọn
  C->>S: savePreferences(snapshot)
  S->>S: save=saving(1)
  S->>P: subscribe PUT 1
  G-->>S: GET A thành công
  S->>S: catalog=success(A)
  Note over S: save vẫn saving
  P-->>S: PUT 1 thành công
  S->>S: save=saved(1)
~~~

Nếu GET hoàn tất trước PUT, `saveState` **không** bị sửa. Nếu PUT lỗi, `catalogState` **không** bị chuyển sang error. Mỗi vùng giao diện có thể trình bày đúng lỗi và quyền thao tác của mình.

### 10.1. Bảng trạng thái theo thời gian

| Mốc | `catalogState` | `saveState` | `activeOperationCount` |
| --- | --- | --- | ---: |
| Ban đầu | idle | idle | 0 |
| GET A bắt đầu | loading(A) | idle | 1 |
| PUT B bắt đầu | loading(A) | saving(B) | 2 |
| GET A thành công | success(A) | saving(B) | 1 |
| PUT B lỗi | success(A) | error(B) | 0 |
| Người dùng thử lưu B | success(A) | saving(B2) | 1 |

Một `loading` boolean không thể phân biệt trạng thái ở mốc thứ hai, thứ ba và thứ tư cho từng khu vực.

## 11. GET A → B: hủy lượt cũ mà không làm hỏng state mới

`loadRequested` được xử lý bằng `switchMap`. Nếu B tới khi GET A chưa hoàn tất:

~~~text
searchCatalog("angular") -> requestId=10
    catalogState=loading(10,"angular")
    HTTP GET A pending

searchCatalog("rxjs") -> requestId=11
    switchMap unsubscribe GET A
    catalogState=loading(11,"rxjs")
    HTTP GET B bắt đầu

GET A đã bị unsubscribe:
    Không phát success/error vào subscriber hiện hành.

GET B thành công:
    catalogState=success(11,"rxjs",itemsB)
~~~

### 11.1. Tại sao không đặt loading false trong finalize(A)?

Vì `finalize(A)` có thể chạy **ngay khi switchMap thay A bằng B**. Nếu callback đó ghi vào state chung, nó không có quyền quyết định B đã xong. Trong thiết kế này, trạng thái của B được chuyển bằng action B và response B; không cần A gửi tín hiệu “tắt spinner”.

### 11.2. Khi query trở nên không hợp lệ

`searchCatalog(' ')` tạo command với `query=''`. `switchMap` unsubscribe GET hiện hành; service đặt `catalogState={kind:'idle'}` rồi trả `EMPTY`, nghĩa là **không gửi GET**.

Điều này khác việc bỏ action ngay trong method mà vẫn để GET A chạy: khi người dùng chủ động xóa bộ lọc, có thể cần hủy yêu cầu không còn liên quan. Quy tắc nghiệp vụ được biểu diễn ngay trong pipeline.

### 11.3. Khi server đã nhận GET A

Hủy subscription Angular không bảo đảm server dừng xử lý. Với GET chỉ cần kết quả mới nhất, việc không cho response A cập nhật UI là mục tiêu hợp lý. Với một lệnh ghi đã được chấp nhận, cần hợp đồng khác và không dùng việc client cancel làm bằng chứng rollback.

## 12. PUT đang pending: chặn submit trùng theo chính thao tác

Mẫu service dùng cả **guard method** và **`exhaustMap`**:

~~~ts
savePreferences(next: Preferences): boolean {
  if (this.saveState().kind === 'saving') {
    return false;
  }

  const operationId = ++this.saveSerial;
  const submitted = { emailEnabled: next.emailEnabled };

  this.saveRequested.next({ operationId, submitted });
  return true;
}
~~~

Vì `Subject.next` đồng bộ tới subscriber trong pipeline đang active, `exhaustMap` đặt `saveState=saving` ngay khi nhận lần đầu. Một lần gọi thứ hai ngay sau đó sẽ thấy state đang saving và trả `false`.

### 12.1. Vì sao cần exhaustMap nếu đã có guard?

Guard là **hợp đồng public** giúp caller biết command được nhận hay bị từ chối. `exhaustMap` là chính sách concurrency ở tầng Observable, phòng trường hợp sau này command đến từ nguồn nội bộ khác hoặc người viết sửa API.

Nếu muốn **xếp hàng mọi lần lưu** thay vì từ chối khi bận, dùng `concatMap` với trạng thái queue rõ ràng. Không âm thầm đổi operator mà giữ nguyên thông điệp UX “đã bỏ lần bấm”.

### 12.2. “Đã gửi request” chưa phải “đã lưu”

~~~text
Click Lưu
   |
   v
saveState = saving
   |
   v
PUT được subscribe
   |
   +--> HTTP response thành công -> saved
   |
   +--> HTTP response lỗi        -> error
~~~

Không chuyển state sang `saved` trong handler trước khi có response. Nếu backend cần xử lý bất đồng bộ kéo dài và trả mã `202 Accepted`, “đã được chấp nhận” còn khác “đã hoàn tất”; state machine nên phản ánh đúng hợp đồng API đó.

### 12.3. Lưu cần idempotency khi hậu quả nghiêm trọng

PUT tùy chọn đơn giản có thể an toàn hơn POST tạo tài nguyên, nhưng không nên suy từ tên HTTP method rằng mọi retry không có rủi ro. Với giao dịch quan trọng, cần mã operation/idempotency và xác nhận server. `exhaustMap` chỉ điều phối **các event trong một subscription client**, không ngăn được request trùng từ tab khác hoặc sau reconnect.

## 13. State theo ID cho thao tác từng dòng

Một danh sách 100 dòng có nút Xóa cho từng item. Dùng `deleting = signal(false)` để disable toàn bộ 100 nút khiến thao tác ở dòng A vô tình khóa dòng B.

Cần một cấu trúc theo khóa:

~~~ts
type RowDeleteState =
  | { kind: 'idle' }
  | { kind: 'deleting' }
  | { kind: 'deleted' }
  | { kind: 'error'; message: string };

type RowStateById = Readonly<Record<string, RowDeleteState>>;
~~~

UI có thể hỏi:

~~~ts
rowState('p42').kind === 'deleting'
~~~

thay vì hỏi “có bất kỳ dòng nào đang xóa không?”.

### 13.1. Immutable update trạng thái theo khóa

~~~ts
private readonly rowStatesSource =
  signal<RowStateById>({});

readonly rowStates = this.rowStatesSource.asReadonly();

private setRowState(id: string, next: RowDeleteState): void {
  this.rowStatesSource.update(current => ({
    ...current,
    [id]: next,
  }));
}

rowState(id: string): RowDeleteState {
  return this.rowStates()[id] ?? { kind: 'idle' };
}
~~~

Mỗi cập nhật tạo một object top-level mới để Angular Signal nhận thấy thay đổi theo equality mặc định. Không mutate:

~~~ts
// Sai: sửa object hiện tại tại chỗ.
this.rowStatesSource()[id] = { kind: 'deleting' };
~~~

`asReadonly()` chặn việc gọi `set/update` qua public Signal, nhưng **không tự deep-freeze** object lồng bên trong. Kết hợp type readonly, immutable update và ranh giới private là thiết kế mặc định hợp lý; cần harden thêm nếu data được đưa qua thư viện có quyền mutate.

### 13.2. Một service xóa theo ID, cho phép các ID độc lập

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  DestroyRef,
  Injectable,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';

type RowDeleteState =
  | { kind: 'idle' }
  | { kind: 'deleting' }
  | { kind: 'deleted' }
  | { kind: 'error'; message: string };

@Injectable()
export class RowDeleteStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly activeIds = new Set<string>();

  private readonly statesSource =
    signal<Readonly<Record<string, RowDeleteState>>>({});

  readonly states = this.statesSource.asReadonly();

  rowState(id: string): RowDeleteState {
    return this.states()[id] ?? { kind: 'idle' };
  }

  delete(id: string): boolean {
    if (!id.trim()) return false;

    if (this.activeIds.has(id)) {
      return false; // Chỉ một DELETE đồng thời cho cùng ID.
    }

    if (this.rowState(id).kind === 'deleted') {
      return false; // Đã xóa trong scope hiện hành.
    }

    this.activeIds.add(id);
    this.setState(id, { kind: 'deleting' });

    this.http.delete<void>(
      '/api/products/' + encodeURIComponent(id),
    ).pipe(
      // Chỉ dọn bookkeeping của chính ID.
      finalize(() => {
        this.activeIds.delete(id);
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      complete: () => {
        this.setState(id, { kind: 'deleted' });
      },
      error: () => {
        this.setState(id, {
          kind: 'error',
          message: 'Không xóa được sản phẩm.',
        });
      },
    });

    return true;
  }

  private setState(id: string, next: RowDeleteState): void {
    this.statesSource.update(current => ({
      ...current,
      [id]: next,
    }));
  }
}
~~~

**Chú ý về hợp đồng:** ví dụ cho phép DELETE `pA` và DELETE `pB` cùng lúc nhưng **ngăn hai DELETE `pA` trùng khi pending**. Mã sử dụng một subscription thủ công **có cleanup theo DestroyRef**. `finalize` chỉ xóa `activeIds` cho chính ID; nó **không đánh dấu thành công**.

Nếu backend trả lỗi, callback `error` cập nhật riêng ID đó. Sau lỗi, người dùng có thể retry ID ấy. Nếu component bị destroy khi DELETE pending, subscription phía client bị unsubscribe, nhưng server **có thể đã xóa**; nếu trạng thái thực tế phải được khôi phục sau điều hướng, cần truy vấn xác nhận hoặc chiến lược giao dịch phù hợp.

### 13.3. Khi nào keyed state cần Map thay vì Record?

Với lượng ID lớn hoặc không kiểm soát được key, một `Map<string, RowDeleteState>` có thể phù hợp. Khi dùng Signals, phải **tạo Map mới khi cập nhật**:

~~~ts
this.statesMapSource.update(current => {
  const next = new Map(current);
  next.set(id, { kind: 'deleting' });
  return next;
});
~~~

Không mutate Map đang lưu bằng `current.set(...)` rồi trả `current` nếu muốn equality mặc định phát hiện state mới.

Cần chính sách **xóa entry không còn hiện diện** sau khi rời danh sách, phân trang hoặc ID bị xóa vĩnh viễn. Không giữ state theo hàng triệu ID trong một service root nếu không có giới hạn bộ nhớ.

## 14. Từ trạng thái riêng đến aggregate state

Một trang có thể vẫn cần hiển thị “đang có hoạt động nền” hoặc ngăn **rời trang khi có thay đổi đang lưu**. Khi đó, tổng hợp là hợp lý — nhưng phải xác định **phạm vi** và **ý nghĩa**.

~~~ts
readonly activeOperationCount = computed(() =>
  Number(this.isCatalogLoading()) +
  Number(this.isSavingPreferences()),
);

readonly isAnyBusy = computed(() =>
  this.activeOperationCount() > 0,
);
~~~

Nếu thêm keyed deletes:

~~~ts
readonly activeDeletes = computed(() =>
  Object.values(this.rowStates()).filter(
    state => state.kind === 'deleting',
  ).length,
);
~~~

Sau đó có thể hiển thị tổng số công việc. Nhưng nút Lưu vẫn dựa vào `isSavingPreferences()` và nút Xóa dòng vẫn dựa vào `rowState(id)`.

### 14.1. Aggregate flag không có ngữ nghĩa cho mọi nút

| Câu hỏi UI | Derived state đúng |
| --- | --- |
| Nút Lưu phải disable không? | `saveState.kind === 'saving'` |
| Nút Xóa ID p42 phải disable không? | `rowState('p42').kind === 'deleting'` |
| Vùng danh mục có spinner không? | `catalogState.kind === 'loading'` |
| Có cần hiện biểu tượng hoạt động toàn trang? | Tổng active operations |
| Có được rời trang khi có lưu chưa xác nhận không? | Các **write operations** chưa hoàn tất theo policy |
| Có cần chặn toàn app vì GET danh mục? | Thường **không** |

Một spinner tổng hợp có thể hợp lý, nhưng **quyền thao tác** phải dựa trên nhóm công việc liên quan, không dựa trên bất kỳ request nào của trang.

### 14.2. “Busy” không bằng “có thay đổi chưa lưu”

Một form có thể có thay đổi chưa lưu dù không có HTTP pending. Ngược lại, HTTP GET pending không có nghĩa form đang dirty.

Nếu cần guard rời trang:

~~~ts
const hasUnsavedChanges = computed(() =>
  !samePreferences(draft(), persistedPreferences()),
);
~~~

Đây là ví dụ ý tưởng, giả định có `samePreferences`. Guard thực tế có thể xét cả `hasUnsavedChanges` và `saveState.kind==='saving'`, chứ không dùng một `loading` duy nhất.

## 15. Error phải thuộc thao tác gây ra nó

Nếu GET danh mục trả 503 nhưng PUT tùy chọn thành công:

~~~text
catalogState = error(query="angular")
saveState    = saved(persisted=...)
~~~

UI không nên hiện một global error “Lưu thất bại” chỉ vì danh mục lỗi. Tương tự, lỗi PUT không làm danh sách thành empty.

### 15.1. Không dùng một `errorMessage` cho mọi endpoint

~~~ts
// Anti-pattern:
readonly errorMessage = signal<string | null>(null);
~~~

Nếu cả GET và PUT cùng ghi vào field này, thông báo có thể bị thao tác mới xóa nhầm hoặc hiển thị ở khu vực sai.

Tốt hơn: mỗi variant `error` giữ thông điệp phù hợp với chính operation. Nếu cần toast toàn cục, hãy chuyển đổi **outcome cụ thể** thành notification event, thay vì dùng toast làm nguồn sự thật của status.

### 15.2. Error không đồng nghĩa empty

- GET thành công và trả `[]` → `empty`.
- GET thất bại mạng/status 500 → `error`.
- PUT thành công → `saved`.
- PUT bị 409 conflict → `error` với chính sách xử lý conflict, không tự coi là saved.
- Request mới thay cũ → `loading` của request mới, không nhất thiết phát `error` cho request cũ đã cancel.

### 15.3. Tránh lộ lỗi nội bộ

`HttpErrorResponse` có thông tin kỹ thuật, status/URL và payload có thể nhạy cảm. UI nên ánh xạ thành thông điệp an toàn, có thể riêng cho network/401/403/429/5xx theo domain. Không hiển thị raw stack trace hoặc response chứa dữ liệu bí mật ra template.

## 16. Retry đúng snapshot, không lẫn với draft hiện tại

Một lỗi dễ bỏ qua:

~~~text
T0: người dùng nhập "angular", nhấn Tìm.
T1: GET "angular" báo lỗi.
T2: người dùng sửa ô nhập thành "rxjs" nhưng chưa nhấn Tìm.
T3: người dùng bấm "Thử tải lại".
~~~

Nút Retry trong thông báo lỗi **thường nên thử lại request "angular" vừa thất bại**, không âm thầm chạy "rxjs". Trong mẫu `CatalogPreferencesStore`, state lỗi giữ `query`:

~~~ts
retryFailedCatalog(): boolean {
  const state = this.catalogState();

  if (state.kind !== 'error') {
    return false;
  }

  this.searchCatalog(state.query);
  return true;
}
~~~

Tương tự, lỗi PUT giữ `submitted: Preferences`. Nút “Thử lưu lại” sử dụng **snapshot cũ**, không trộn lẫn với draft đang được chỉnh sửa.

### 16.1. Có thể chọn chính sách retry khác không?

Có. Sản phẩm có thể muốn nút “Tìm theo từ khóa mới” đọc draft hiện tại. Nhưng lúc ấy **tên nút và command phải khác** với “thử lại yêu cầu thất bại”. Điều cần giữ là **ý định rõ và test được**.

### 16.2. Không tự động retry command ghi vô hạn

Với GET idempotent, retry có giới hạn/backoff sau lỗi tạm thời có thể hợp lý. Với POST/PUT/DELETE có side effect, request có thể đã được server xử lý dù response bị mất; chỉ retry khi hợp đồng/idempotency cho phép.

`retry` không biết một lỗi là mạng tạm thời hay conflict nghiệp vụ trừ khi bạn **phân loại lỗi** trong policy.

## 17. Vòng đời subscription của operation state

Một state machine đẹp vẫn có thể rò rỉ nếu stream được subscribe mà không dọn đúng owner.

Trong ví dụ service:

~~~ts
this.loadRequested.pipe(
  switchMap(command => this.http.get(...)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(...);
~~~

`takeUntilDestroyed` nằm **sau `switchMap`** để khi service owner destroy, cả subscription vào `loadRequested` và HTTP inner đều kết thúc.

### 17.1. Service ở scope nào?

| Owner | Lifetime thường thấy | Ảnh hưởng |
| --- | --- | --- |
| Component `providers:[CatalogPreferencesStore]` | Theo component instance | Rời component dọn cả hai pipeline |
| Feature parent provider | Theo feature instance | Các child chia sẻ state, không tạo store lặp |
| Route provider | Theo route environment injector | Cần kiểm tra reuse/config trước khi giả định destroy |
| Root provider | Theo root injector | Đóng một màn hình không tự hủy service root |

Nếu service root sở hữu một connection dùng cho toàn app, lifetime dài là chủ đích. Nhưng nếu service root đang giữ upload/search của một modal, cần xem lại scope. Một state `saving` tồn tại sau khi modal bị đóng có thể có ý nghĩa hoặc không — phải dựa trên nghiệp vụ.

### 17.2. Destroy không phải một kết quả lưu thành công

Khi component destroy, HTTP client subscription của PUT có thể bị hủy. Không vì thế tự đánh dấu `saved` hay `error` nếu server chưa xác nhận. Trong nghiệp vụ phải bảo đảm lưu cho tới cùng, nên chọn owner dài hơn view hoặc kiến trúc bền vững phía server — **không đơn giản bỏ takeUntilDestroyed** rồi để subscription vô chủ.

### 17.3. Khi nào dùng AsyncPipe hoặc toSignal?

Nếu service chỉ cần cung cấp Observable view-model, `AsyncPipe` tự quản lý subscription theo view. Nếu component cần dùng Observable thành state đồng bộ, `toSignal` có thể dùng và mặc định dọn theo injection context. Nhưng cần:

- Tạo **một bridge** trong owner, không gọi trong getter/template.
- Biết `toSignal` subscribe **ngay khi được gọi**.
- Nếu nguồn là HTTP cold và dùng hai bridge/AsyncPipe độc lập, có thể tạo HTTP trùng.
- Không dùng `manualCleanup:true` cho nguồn vô hạn nếu không có shutdown rõ.

Mẫu service này chủ động subscribe một lần vào mỗi command stream; nó phù hợp khi service thực sự **sở hữu cả luồng event lẫn state phản ứng**.

## 18. NgRx: status riêng cho từng loại action

Khi ứng dụng dùng NgRx Store/Effects, ý tưởng vẫn giống:

~~~ts
interface WorkspaceState {
  readonly catalog: CatalogState;
  readonly savePreferences: SaveState;
  readonly deletingById: Readonly<Record<string, RowDeleteState>>;
}
~~~

Các action mô tả **công việc cụ thể**:

~~~text
catalogSearchRequested({query, requestId})
catalogSearchSucceeded({items, query, requestId})
catalogSearchFailed({message, query, requestId})

preferencesSaveRequested({submitted, operationId})
preferencesSaveSucceeded({persisted, operationId})
preferencesSaveFailed({message, submitted, operationId})

productDeleteRequested({id})
productDeleteSucceeded({id})
productDeleteFailed({id, message})
~~~

Reducer cập nhật **nhánh state tương ứng**, không một `isLoading` chung.

### 18.1. Reducer chỉ sửa đúng operation

~~~ts
import { createReducer, on } from '@ngrx/store';

const reducer = createReducer(
  initialWorkspaceState,

  on(WorkspaceActions.catalogSearchRequested, (state, action) => ({
    ...state,
    catalog: {
      kind: 'loading' as const,
      requestId: action.requestId,
      query: action.query,
    },
  })),

  on(WorkspaceActions.preferencesSaveRequested, (state, action) => ({
    ...state,
    savePreferences: {
      kind: 'saving' as const,
      operationId: action.operationId,
      submitted: action.submitted,
    },
  })),
);
~~~

Đây là **mảnh reducer minh họa**, giả định đã định nghĩa `WorkspaceActions` và `initialWorkspaceState`. Nhánh GET không được vô tình xóa `savePreferences`. Mỗi action có payload đủ để reducer lưu đúng snapshot.

### 18.2. Effect chọn concurrency theo action

~~~ts
// Mã cấu trúc, cần class Effects và inject dependencies:
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(WorkspaceActions.catalogSearchRequested),
    switchMap(action =>
      this.api.search(action.query).pipe(
        map(items => WorkspaceActions.catalogSearchSucceeded({
          items,
          query: action.query,
          requestId: action.requestId,
        })),
        catchError(() => of(
          WorkspaceActions.catalogSearchFailed({
            query: action.query,
            requestId: action.requestId,
            message: 'Không tải được.',
          }),
        )),
      ),
    ),
  ),
);
~~~

Một Effect lưu tùy chọn có thể dùng `exhaustMap` hoặc `concatMap` theo hợp đồng. Lưu ý: dùng `exhaustMap` trong Effect chỉ làm **bỏ qua action mới tại tầng side effect**, trong khi reducer có thể đã ghi `saving` cho action vừa bị bỏ. Vì vậy phải phối hợp **accept/reject policy và reducer** để không cho state kẹt ở operation bị drop. Có thể phát action `saveAccepted` sau khi bảo đảm command được nhận, hoặc tách state request/accepted rõ ràng.

### 18.3. Guard kết quả lỗi thời trong reducer

Ngay cả khi Effect dùng `switchMap`, có thể có kết quả từ nguồn khác/adapter. Reducer có thể so:

~~~ts
on(WorkspaceActions.catalogSearchSucceeded, (state, action) => {
  const current = state.catalog;

  if (
    current.kind !== 'loading' ||
    current.requestId !== action.requestId
  ) {
    return state;
  }

  return {
    ...state,
    catalog: {
      kind: 'success' as const,
      requestId: action.requestId,
      query: action.query,
      items: action.items,
    },
  };
}),
~~~

Guard này chỉ cho **lượt hiệu lực** cập nhật state. Khi request A đã được thay bằng B, success(A) không được ghi đè success/loading(B).

### 18.4. Đừng tạo hai nguồn sự thật

Nếu NgRx đã sở hữu operation states, không nên tạo một service khác có WritableSignal copy các states đó và cho phép ghi độc lập. Dùng selector/`selectSignal` hoặc một adapter chỉ đọc theo phiên bản NgRx để component nhận state, tránh những bản sao có thể lệch nhau.

## 19. Kiểm thử state machine bằng các chuỗi hành động

Để phát hiện race, test một trạng thái cuối là chưa đủ. Cần quan sát **nhiều mốc** và **những invariant** sau mỗi mốc.

### 19.1. Invariant cho CatalogState

~~~ts
function expectCatalogInvariant(state: CatalogState): void {
  if (state.kind === 'idle') return;

  expect(Number.isInteger(state.requestId)).toBe(true);
  expect(state.requestId).toBeGreaterThan(0);
  expect(state.query.length).toBeGreaterThanOrEqual(2);

  if (state.kind === 'success') {
    expect(state.items.length).toBeGreaterThan(0);
  }

  if (state.kind === 'error') {
    expect(state.message.length).toBeGreaterThan(0);
  }
}
~~~

Ở ví dụ này, `empty` không có `items`, nên không thể vô tình hiển thị “đã thành công có dữ liệu” trong khi mảng rỗng. Từng variant chứa đúng payload theo contract.

### 19.2. Invariant chéo giữa hai operation

Một GET hoàn tất **không** được thay `saveState`. Một PUT lỗi **không** được thay `catalogState`. Có thể assert cùng tham chiếu state chưa liên quan hoặc so sánh deep equality:

~~~ts
const saveBefore = store.saveState();

requestCatalog.flush([{ id: 'p1', name: 'A' }]);

expect(store.saveState()).toBe(saveBefore);
~~~

State của GET có thể đổi từ loading sang success, nhưng save vẫn đúng object hiện hành.

### 19.3. Cần kiểm thử no-op và command bị từ chối

- `retryFailedCatalog()` khi state chưa error → trả false, không gửi request.
- `savePreferences(...)` lần hai khi đang saving → trả false, không gửi PUT mới.
- `retryFailedSave()` sau saved → trả false.
- `searchCatalog('')` → idle và hủy GET pending theo policy.
- Xóa ID đang deleting → false; xóa ID B khi ID A đang deleting → có thể true.

Các test no-op quan trọng vì chúng kiểm tra **không có side effect thừa**, không chỉ giá trị cuối.

## 20. TestBed: thiết lập HTTP testing cho service

Ví dụ với `CatalogPreferencesStore`:

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

function setup() {
  TestBed.configureTestingModule({
    providers: [
      CatalogPreferencesStore,
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  return {
    store: TestBed.inject(CatalogPreferencesStore),
    http: TestBed.inject(HttpTestingController),
  };
}
~~~

Các test sử dụng `HttpTestingController` để kiểm tra:

- Request method/URL/params/body đúng.
- Request A bị unsubscribe khi B đến.
- GET và PUT có thể pending đồng thời.
- Lỗi một operation không kết thúc pipeline của operation khác.
- Nút retry gửi lại đúng snapshot.
- Sau destroy owner, subscription còn pending được dọn.

**Lưu ý scope test:** service cung cấp trong `TestBed.providers` thuộc test injector; chỉ `fixture.destroy()` của một component khác **không mặc nhiên destroy test injector**. Nếu muốn test cleanup khi component owner destroy, cần provide store **trong component**, như mục 26.

## 21. Kiểm thử quan trọng nhất: hai thao tác đang chạy cùng lúc

~~~ts
it('GET và PUT có state độc lập khi chồng lấn', () => {
  const { store, http } = setup();

  store.searchCatalog('angular');

  const catalogRequest = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog' &&
    req.params.get('q') === 'angular',
  );

  expect(store.catalogState().kind).toBe('loading');
  expect(store.saveState().kind).toBe('idle');
  expect(store.activeOperationCount()).toBe(1);

  const accepted = store.savePreferences({
    emailEnabled: true,
  });

  expect(accepted).toBe(true);

  const saveRequest = http.expectOne(req =>
    req.method === 'PUT' &&
    req.url === '/api/preferences',
  );

  expect(saveRequest.request.body)
    .toEqual({ emailEnabled: true });

  expect(store.catalogState().kind).toBe('loading');
  expect(store.saveState().kind).toBe('saving');
  expect(store.activeOperationCount()).toBe(2);

  // GET hoàn tất trước: PUT vẫn phải còn saving.
  catalogRequest.flush([
    { id: 'a', name: 'Angular' },
  ]);

  expect(store.catalogState().kind).toBe('success');
  expect(store.saveState().kind).toBe('saving');
  expect(store.activeOperationCount()).toBe(1);

  // PUT hoàn tất sau.
  saveRequest.flush({ emailEnabled: true });

  expect(store.saveState().kind).toBe('saved');
  expect(store.persistedPreferences().emailEnabled).toBe(true);
  expect(store.activeOperationCount()).toBe(0);

  http.verify();
});
~~~

Đây là test bắt trực tiếp lỗi **“GET A finalize tắt loading dù PUT B còn pending”**. Nếu service chỉ có global loading flag, không thể đồng thời mô tả đúng trạng thái `loading + saving` như test yêu cầu.

### 21.1. Biến thể PUT lỗi khi GET thành công

Giữ GET kết thúc thành công, sau đó:

~~~ts
saveRequest.flush('Service unavailable', {
  status: 503,
  statusText: 'Service Unavailable',
});

expect(store.catalogState().kind).toBe('success');
expect(store.saveState().kind).toBe('error');
~~~

Đây là đoạn bổ sung **trong một test có `saveRequest` và `store` đã khởi tạo**, không phải test độc lập. Nó chứng minh mỗi vùng UI hiển thị lỗi đúng operation.

## 22. Kiểm thử GET A bị hủy khi B đến

~~~ts
it('query mới hủy GET cũ và giữ state của B', () => {
  const { store, http } = setup();

  store.searchCatalog('angular');

  const requestA = http.expectOne(req =>
    req.method === 'GET' &&
    req.params.get('q') === 'angular',
  );

  const stateA = store.catalogState();
  expect(stateA.kind).toBe('loading');

  // A vẫn pending khi B thay A.
  store.searchCatalog('rxjs');

  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne(req =>
    req.method === 'GET' &&
    req.params.get('q') === 'rxjs',
  );

  const stateB = store.catalogState();
  expect(stateB.kind).toBe('loading');

  if (stateA.kind === 'loading' && stateB.kind === 'loading') {
    expect(stateB.requestId).toBeGreaterThan(stateA.requestId);
    expect(stateB.query).toBe('rxjs');
  }

  requestB.flush([
    { id: 'r1', name: 'RxJS căn bản' },
  ]);

  const final = store.catalogState();

  expect(final.kind).toBe('success');

  if (final.kind === 'success') {
    expect(final.query).toBe('rxjs');
    expect(final.items[0].id).toBe('r1');
  }

  http.verify({ ignoreCancelled: true });
});
~~~

`requestA.cancelled` kiểm chứng hủy subscription phía Angular, không chứng minh server đã dừng xử lý. Khi A bị cancel, không cố `flush` A như một request đang còn active.

### 22.1. Khi input thành rỗng phải hủy GET

~~~ts
it('query không hợp lệ dọn GET đang chạy', () => {
  const { store, http } = setup();

  store.searchCatalog('angular');

  const pending = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  store.searchCatalog('  ');

  expect(pending.cancelled).toBe(true);
  expect(store.catalogState().kind).toBe('idle');

  http.expectNone(req => req.url === '/api/catalog');

  http.verify({ ignoreCancelled: true });
});
~~~

Test này đặc biệt quan trọng nếu bạn từng viết `if (!query) return;` **ở ngoài pipeline** rồi để request cũ tiếp tục. Ở đây “không còn query hợp lệ” là một action được xử lý, không chỉ là không làm gì.

## 23. Kiểm thử lưu trùng bị từ chối, không khóa GET

~~~ts
it('chỉ nhận một PUT khi đang saving', () => {
  const { store, http } = setup();

  const firstAccepted = store.savePreferences({
    emailEnabled: true,
  });

  expect(firstAccepted).toBe(true);

  const request = http.expectOne(req =>
    req.method === 'PUT' &&
    req.url === '/api/preferences',
  );

  const secondAccepted = store.savePreferences({
    emailEnabled: false,
  });

  expect(secondAccepted).toBe(false);
  expect(store.saveState().kind).toBe('saving');

  // Không có PUT thứ hai trong lúc request đầu pending.
  http.expectNone(req =>
    req.method === 'PUT' &&
    req.url === '/api/preferences',
  );

  // Nhưng GET khác vẫn được phép:
  store.searchCatalog('angular');

  const getRequest = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog',
  );

  expect(store.activeOperationCount()).toBe(2);

  request.flush({ emailEnabled: true });
  expect(store.saveState().kind).toBe('saved');

  getRequest.flush([]);
  expect(store.catalogState().kind).toBe('empty');

  http.verify();
});
~~~

Bài test kiểm tra đồng thời:

- Một PUT đang chạy thì PUT khác bị từ chối.
- GET vẫn được phép chạy.
- Khi PUT hoàn tất, GET vẫn còn được theo dõi độc lập.
- Danh sách rỗng được biểu diễn bằng `empty`, không phải `error`.

Nếu nghiệp vụ cần xếp hàng hai lần lưu, bài test phải đổi kỳ vọng và implement `concatMap`/queue phù hợp; không để một operator âm thầm thay đổi hợp đồng.

## 24. Kiểm thử lỗi, retry và snapshot

### 24.1. GET lỗi rồi retry đúng query

~~~ts
it('retry GET dùng query thất bại', () => {
  const { store, http } = setup();

  store.searchCatalog('angular');

  const first = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  first.flush('Internal error', {
    status: 500,
    statusText: 'Internal Server Error',
  });

  const failed = store.catalogState();
  expect(failed.kind).toBe('error');

  // Caller có thể đã sửa draft ngoài store; retry vẫn
  // đọc query từ chính CatalogState.error.
  const retried = store.retryFailedCatalog();

  expect(retried).toBe(true);

  const second = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  second.flush([{ id: 'p', name: 'Angular' }]);

  expect(store.catalogState().kind).toBe('success');
  expect(store.retryFailedCatalog()).toBe(false);

  http.verify();
});
~~~

### 24.2. PUT lỗi rồi retry snapshot đã gửi

~~~ts
it('retry PUT giữ snapshot cũ, không lấy draft khác', () => {
  const { store, http } = setup();

  store.savePreferences({ emailEnabled: true });

  const first = http.expectOne(req =>
    req.method === 'PUT',
  );

  first.flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  expect(store.saveState().kind).toBe('error');

  const accepted = store.retryFailedSave();
  expect(accepted).toBe(true);

  const retried = http.expectOne(req =>
    req.method === 'PUT',
  );

  expect(retried.request.body).toEqual({
    emailEnabled: true,
  });

  retried.flush({ emailEnabled: true });

  expect(store.saveState().kind).toBe('saved');
  expect(store.retryFailedSave()).toBe(false);

  http.verify();
});
~~~

Đây là demo retry kỹ thuật cho PUT tùy chọn. Trong sản phẩm thật, cần xác minh API có hợp đồng retry/idempotency phù hợp và server trả trạng thái có thể tin cậy. Retry không được tự mở rộng vô hạn cho lệnh ghi nguy hiểm.

### 24.3. Hai lỗi độc lập phải được hiển thị riêng

Một test bổ sung nên cho GET trả 500 và PUT trả 409:

~~~text
catalogState.kind = error    (không tải được danh mục)
saveState.kind = error       (không lưu được tùy chọn)
~~~

Hai error variants giữ thông điệp/snapshot riêng. Retry GET không làm PUT tự chạy lại; retry PUT không khởi chạy GET trừ khi command đã định nghĩa điều đó.

## 25. Kiểm thử hàng loạt state theo ID

Với `RowDeleteStore`, một test hợp đồng quan trọng:

~~~ts
it('DELETE A không khóa DELETE B', () => {
  TestBed.configureTestingModule({
    providers: [
      RowDeleteStore,
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const store = TestBed.inject(RowDeleteStore);
  const http = TestBed.inject(HttpTestingController);

  expect(store.delete('A')).toBe(true);

  const requestA = http.expectOne('/api/products/A');

  expect(store.rowState('A').kind).toBe('deleting');
  expect(store.rowState('B').kind).toBe('idle');

  expect(store.delete('A')).toBe(false);
  expect(store.delete('B')).toBe(true);

  const requestB = http.expectOne('/api/products/B');

  expect(store.rowState('B').kind).toBe('deleting');

  requestA.flush(null);

  expect(store.rowState('A').kind).toBe('deleted');
  expect(store.rowState('B').kind).toBe('deleting');

  requestB.flush('Conflict', {
    status: 409,
    statusText: 'Conflict',
  });

  expect(store.rowState('A').kind).toBe('deleted');
  expect(store.rowState('B').kind).toBe('error');

  http.verify();
});
~~~

Sự thành công của A không đánh dấu B thành công và không xóa trạng thái `deleting` của B. Đây là phiên bản theo entity của cùng nguyên tắc: **mỗi operation có quyền sở hữu state riêng**.

### 25.1. Dọn trạng thái ID cũ

Nếu ID A đã bị xóa khỏi danh sách, state `deleted(A)` không nhất thiết phải lưu mãi. Feature có thể có method `clearStaleRowStates(visibleIds)` hoặc dọn khi load danh sách mới, miễn là không làm mất trạng thái của request active ngoài dự kiến.

Một store root không giới hạn số ID có thể lớn dần theo thời gian. Tối ưu memory cần dựa trên lifecycle và policy của dữ liệu, không chỉ dựa vào type `Record` hay `Map`.

## 26. Kiểm thử destroy owner khi HTTP đang pending

Để test vòng đời component, provide store ở **component scope**, không ở test injector root.

~~~ts
import { Component, inject } from '@angular/core';

@Component({
  standalone: true,
  providers: [CatalogPreferencesStore],
  template: `<p>Host</p>`,
})
class WorkspaceHost {
  readonly store = inject(CatalogPreferencesStore);
}
~~~

Test:

~~~ts
it('destroy component dọn cả GET và PUT còn pending', () => {
  TestBed.configureTestingModule({
    imports: [WorkspaceHost],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(WorkspaceHost);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.searchCatalog('angular');

  const getRequest = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog',
  );

  store.savePreferences({ emailEnabled: true });

  const putRequest = http.expectOne(req =>
    req.method === 'PUT' &&
    req.url === '/api/preferences',
  );

  fixture.destroy();

  expect(getRequest.cancelled).toBe(true);
  expect(putRequest.cancelled).toBe(true);

  http.verify({ ignoreCancelled: true });
});
~~~

Test khẳng định **cả hai HTTP subscriptions phía Angular được dọn khi owner destroy**. Đừng suy từ đó rằng backend chưa nhận PUT hoặc đã rollback. Với nghiệp vụ phải lưu bền qua việc đóng màn hình, cần owner/phương án server khác thay vì dựa vào request gắn component.

### 26.1. Chỉ kiểm tra DOM không đủ

Một component có thể biến mất khỏi DOM nhưng subscription của nó vẫn còn sống. Do đó kiểm thử lifecycle cần đo `TestRequest.cancelled`, bộ đếm active subscribers hoặc teardown của Observable. Kiểm thử giao diện và kiểm thử cleanup là **hai hợp đồng khác nhau**.

## 27. Thiết kế màn hình tải theo nhiều vùng dữ liệu

Operation-specific state không chỉ dành cho cặp GET/PUT. Trang dashboard có thể có:

~~~ts
interface DashboardState {
  readonly revenue: DataLoadState<RevenueReport>;
  readonly users: DataLoadState<UserSummary>;
  readonly alerts: DataLoadState<Alert[]>;
}
~~~

Nếu báo cáo doanh thu bị lỗi, hai vùng khác vẫn có thể hiển thị dữ liệu. Một global loading spinner che toàn bộ dashboard tới khi **mọi** request xong làm UX xấu đi và khó quản lý lỗi một phần.

### 27.1. Có nên gom thành một state object?

Có thể nếu các operation thuộc cùng một feature và cần snapshot phối hợp:

~~~ts
private readonly source = signal<DashboardState>({
  revenue: { kind: 'idle' },
  users: { kind: 'idle' },
  alerts: { kind: 'idle' },
});
~~~

Nhưng command cập nhật phải **chỉ đổi nhánh liên quan**, bằng immutable update:

~~~ts
this.source.update(current => ({
  ...current,
  alerts: { kind: 'loading' },
}));
~~~

Trong một service nhỏ, nhiều Signals private riêng có thể dễ đọc hơn. Chọn dựa trên **ranh giới nghiệp vụ, tính nhất quán và mức độ chia sẻ**, không có quy tắc bắt buộc mọi operation phải ở chung một object.

### 27.2. Dữ liệu cũ trong lúc refresh

Một số màn hình muốn tiếp tục hiển thị dữ liệu cũ khi refresh:

~~~ts
type RefreshableState<T> =
  | { kind: 'idle' }
  | {
      kind: 'loading';
      requestId: number;
      previous?: T;
    }
  | {
      kind: 'success';
      requestId: number;
      data: T;
    }
  | {
      kind: 'error';
      requestId: number;
      message: string;
      previous?: T;
    };
~~~

Nếu giữ `previous`, UI phải ghi nhãn “đang làm mới” hoặc “dữ liệu trước đó” để tránh hiểu nhầm. Với tìm kiếm theo từ khóa mới, không nên trình bày item của query A như thể là kết quả của query B; cần giữ cả **query key** nếu có cache theo tham số.

Mẫu `CatalogPreferencesStore` đơn giản không giữ stale data khi GET mới bắt đầu. Đây là một policy có chủ đích, không phải hạn chế của Signals/RxJS.

## 28. Những anti-pattern thường gặp

| Anti-pattern | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Một `loading` cho GET, PUT và DELETE | Các tác vụ chồng lấn ghi đè trạng thái nhau | State riêng theo operation |
| Mọi `finalize` đều `loading.set(false)` | Finalize chạy cả khi bị unsubscribe | Teardown chỉ dọn tài nguyên của chính lượt |
| `loading=false` đồng nghĩa success | HTTP có thể lỗi/hủy | Variant `success/error/cancelled` |
| Một `errorMessage` cho tất cả API | Lỗi ở vùng này xuất hiện vùng khác | Error thuộc operation gây ra |
| Nút Lưu disable khi bất kỳ GET nào đang tải | Khóa thao tác độc lập | Disable bằng `isSaving` |
| Xóa item A khóa tất cả nút Xóa | Mất khả năng thao tác độc lập | State theo ID |
| `Record/Map` bị mutate tại chỗ | Signal có thể không thấy identity đổi | Immutable update, tạo object/Map mới |
| Lưu `success=true` trước HTTP response | Báo thành công sai | Cập nhật sau xác nhận backend |
| Không gắn query vào error state | Retry dễ gửi nhầm draft mới | Giữ snapshot của request lỗi |
| `catchError` ở outer event stream | Một lỗi khiến command sau không hoạt động | Catch lỗi bên trong inner HTTP |
| `switchMap` cho mọi POST | Hủy client không bảo đảm server rollback | Concurrency theo nghiệp vụ |
| `exhaustMap` bỏ event nhưng reducer vẫn set saving | State kẹt vì operation không được xử lý | Accept/reject policy thống nhất |
| Guard ID nhưng vẫn để mọi GET chạy bằng mergeMap | Không nhận data cũ nhưng lãng phí request | `switchMap` cho latest-only GET |
| Hai `toSignal` vào một HTTP cold | Có thể hai request trùng | Một bridge/service đúng scope |
| Đặt `takeUntilDestroyed` trước higher-order operator | Inner có thể tiếp tục sau outer complete | Đặt sau flattening |
| Coi client unsubscribe là rollback | Sai với server side effects | Idempotency/xác nhận trạng thái |
| Test chỉ assert UI cuối | Không bắt race trung gian | Test mỗi checkpoint và teardown |
| Đưa mọi state feature vào root service | Giữ state và subscription quá lâu | DI scope theo owner |
| Dùng aggregate count để quyết định mọi button | Mất ngữ nghĩa operation | Derived busy cụ thể cho từng action |

## 29. Checklist triển khai operation-specific state

1. **Có những operation nào thật sự độc lập?** Phân loại theo hành vi và owner.
2. **Mỗi operation có input snapshot không?** Query, ID, phiên bản, payload?
3. **State của từng operation là union có kiểu không?** Không tạo tổ hợp boolean vô nghĩa.
4. **Ai được quyền ghi state?** Private WritableSignal/reducer, không phải mọi component.
5. **Operation có danh tính không?** Request/operation ID giúp bỏ outcome lỗi thời.
6. **GET mới có hủy GET cũ không?** `switchMap`, kiểm thử cancellation.
7. **Lệnh ghi có policy chống trùng rõ không?** `exhaustMap`, queue, guard hoặc idempotency.
8. **Có cho phép operation độc lập chạy song song không?** Không khóa bằng cờ toàn cục.
9. **`finalize` chỉ dọn tài nguyên của subscription đó không?** Không tự ghi success.
10. **Error/empty/success được phân biệt không?** Có thông điệp phù hợp với mỗi vùng.
11. **Retry dùng snapshot nào?** Không nhầm với draft người dùng chưa gửi.
12. **Có keyed state cho thao tác từng dòng không?** ID A không khóa ID B vô cớ.
13. **Có policy xóa các entry keyed cũ không?** Tránh tăng memory vô hạn.
14. **Aggregate busy có đúng mục đích không?** Chỉ dùng cho thông tin tổng/guard theo domain.
15. **DI scope đúng owner không?** Component/feature/root không bị nhầm.
16. **Subscription có teardown khi owner destroy không?** `takeUntilDestroyed`/`AsyncPipe`/`toSignal`.
17. **Server có xác nhận lệnh ghi không?** Client cancel không phải rollback.
18. **Có test hai operation chồng lấn không?** Đây là test chính chống global flag.
19. **Có test old request cancelled, duplicate save rejected và retry không?**
20. **Có test lỗi một operation không phá state của operation khác không?**

### 29.1. Ma trận test tối thiểu

| Kịch bản | Assertion quan trọng |
| --- | --- |
| GET bắt đầu | catalog loading, save giữ nguyên |
| PUT bắt đầu khi GET pending | cả hai state chạy, count = 2 |
| GET xong trước PUT | save vẫn saving, count = 1 |
| GET A → B | A cancelled, catalog loading B |
| Query rỗng | Hủy GET, chuyển idle, không GET mới |
| PUT trùng lúc pending | Lần hai bị từ chối, không có PUT thứ hai |
| GET chạy trong lúc PUT pending | Không bị khóa vô cớ |
| GET HTTP 500 | catalog error, save không thay đổi |
| PUT HTTP 503 | save error, catalog không thay đổi |
| Retry GET | Gửi đúng query thất bại |
| Retry PUT | Gửi đúng snapshot tùy chọn đã thất bại |
| DELETE A và B | Xong A không thay state B |
| Component destroy | GET/PUT pending bị unsubscribe |
| Đã xong mọi tác vụ | activeOperationCount = 0 |

## 30. Bài tập tự luyện

**Bài 1 — Phát hiện race.** Trang có GET A, PUT B và một `loading`. A bắt đầu t=0, B bắt đầu t=20, A kết thúc t=50, B kết thúc t=200. Hãy ghi `loading` theo code bật true khi bắt đầu và tắt false trong finalize. Mốc nào sai? Đề xuất state riêng và derived count.

**Bài 2 — State machine.** Thiết kế union cho upload tệp: idle, uploading với `fileId` và `progress`, succeeded với URL, failed với thông điệp, cancelled khi người dùng hủy. Nêu trường nào chỉ tồn tại trong variant phù hợp.

**Bài 3 — Retry snapshot.** Một GET query A thất bại, sau đó người dùng sửa ô thành B nhưng chưa gửi. Nút Retry nên làm gì nếu tên nút là “Thử lại yêu cầu vừa lỗi”? Viết method đọc query trong error state thay vì draft.

**Bài 4 — Concurrency.** Với thao tác (a) tìm kiếm theo input, (b) gửi form đăng ký một lần khi bận, (c) lưu tuần tự các bản thay đổi đã chấp nhận, (d) tải nhiều file độc lập, chọn `switchMap`, `exhaustMap`, `concatMap`, `mergeMap` và giải thích.

**Bài 5 — Finalize.** GET A đang chạy, GET B mới đến và switchMap hủy A. Nếu `finalize(A)` đặt `loading=false` toàn cục, điều gì có thể xảy ra? Viết cách mô hình trạng thái theo request ID để loại lỗi.

**Bài 6 — Bảng xóa.** Có 20 dòng, Xóa A đang pending, người dùng muốn Xóa B. Hãy thiết kế keyed state cho A và B để UI chỉ disable A, không disable B; viết immutable update.

**Bài 7 — Hai operation đồng thời.** Viết test `HttpTestingController`: GET và PUT cùng pending, flush GET trước, assert PUT vẫn saving; flush PUT, assert cả hai đã kết thúc. Vì sao test này tốt hơn chỉ assert spinner cuối bằng false?

**Bài 8 — Bỏ GET cũ.** Viết test GET A rồi GET B chưa flush A, kiểm tra `requestA.cancelled===true` trước khi flush B. Giải thích chính xác điều đó chứng minh gì, không chứng minh gì.

**Bài 9 — Duplicate save.** Người dùng bấm Lưu hai lần trong lúc PUT đầu pending. Định nghĩa hợp đồng method trả boolean accepted/rejected; dùng `exhaustMap` hoặc guard, viết test không có PUT thứ hai. Nếu chuyển sang `concatMap` thì UX và state phải thay đổi thế nào?

**Bài 10 — NgRx.** Một Effect dùng `exhaustMap` để bỏ PUT mới, nhưng reducer vẫn xử lý mọi `saveRequested` thành saving với ID mới. Vì sao state có thể kẹt? Đề xuất phân biệt request và accepted hoặc thiết kế guard.

**Bài 11 — Lifecycle.** Service được provide trong component, GET và PUT cùng pending; component destroy. Viết test assert cả hai request cancelled. Vì sao kết quả test không đủ để khẳng định PUT đã được hoàn tác phía server?

**Bài 12 — Thiết kế dashboard.** Trang có ba widget độc lập. Widget doanh thu lỗi, widget người dùng thành công, widget cảnh báo vẫn loading. Viết kiểu state hợp lý và phần UI nào được phép hoạt động. Có nên dùng một global full-screen spinner không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tại t=50 loading bị đặt false dù PUT B chưa xong tới t=200. Dùng `catalogState` và `saveState` riêng; derived count lần lượt 1 → 2 → 1 → 0.
2. Dùng discriminated union theo `kind`; `progress` chỉ ở uploading, URL chỉ ở succeeded, error message chỉ ở failed. ID file có thể xuất hiện ở mọi variant sau idle.
3. Retry đọc `state.query==='A'`. Nếu muốn gửi draft B, nên có command/nút “Tìm theo giá trị mới”, không gọi đó là retry request A.
4. (a) `switchMap`; (b) `exhaustMap`; (c) `concatMap`; (d) `mergeMap` có concurrency limit nếu cần. Chọn theo hợp đồng, không chỉ loại HTTP.
5. Finalize chạy khi unsubscribe A và có thể tắt loading B. Trạng thái `loading(requestId=B)` chỉ được thay bởi outcome B; không để A ghi state dùng chung.
6. `Record<string,DeleteState>` hoặc Map clone theo ID. Update bằng spread/new Map; disable chỉ nút có `rowState(id).kind==='deleting'`.
7. Test ở từng checkpoint phát hiện race: sau GET xong nhưng PUT pending, count vẫn 1 và save vẫn saving. Spinner cuối false có thể đúng tình cờ dù từng mốc sai.
8. `cancelled===true` chứng minh Angular HTTP subscription phía client đã bị hủy; không bảo đảm backend chưa nhận hoặc đã dừng xử lý.
9. Guard khi saveState.kind==='saving' trả false và không gọi Subject.next lần nữa; `exhaustMap` bảo vệ thêm. Với `concatMap` cần queue state và nói rõ mọi command được nhận sẽ chạy tuần tự.
10. Reducer có thể ghi operation ID của action bị Effect bỏ, nên response của operation cũ không khớp ID mới; state kẹt saving. Chỉ đánh dấu accepted khi command thực sự được nhận, hoặc phối hợp guard và reducer.
11. `fixture.destroy()` làm các subscription theo DestroyRef kết thúc; PUT đã đến server có thể vẫn được thực thi. Muốn bảo đảm cần transaction/idempotency/xác nhận server.
12. Ba state riêng hoặc một object có ba nhánh discriminated union; mỗi widget hiển thị đúng trạng thái của mình. Spinner toàn trang không nên che widget thành công khi widget khác lỗi/loading, trừ khi nghiệp vụ yêu cầu dữ liệu phối hợp nguyên tử.

</details>

## Ghi nhớ

- **Không dùng một loading flag làm nguồn sự thật cho nhiều operation chồng lấn.** Một completion hoặc cancellation không có quyền quyết định trạng thái của tác vụ khác.
- **Mỗi operation có state machine của riêng nó:** `idle/running/success/error` cùng payload, snapshot và ID thích hợp. GET có thể có `empty`; upload có thể có `progress`.
- **`switchMap`, `exhaustMap`, `concatMap` và `mergeMap` biểu diễn chính sách concurrency khác nhau.** Chọn theo nghiệp vụ, không theo thói quen.
- **`finalize` chạy cả khi unsubscribe**, nên chỉ dọn tài nguyên của chính subscription; không tự báo thành công hay tắt cờ chung của công việc khác.
- **Giữ WritableSignal private, công bố API đọc và command rõ.** Component không được tự sửa trạng thái “đã lưu”.
- **Trạng thái theo ID** giúp Xóa A và Xóa B độc lập; cập nhật Record/Map bất biến và có policy dọn entry cũ.
- **Aggregate busy nên là `computed`**, phục vụ hiển thị tổng hoặc một guard nghiệp vụ thật sự cần tổng hợp, không để khóa vô cớ mọi nút.
- **Retry dùng snapshot đã thất bại**, không âm thầm đọc draft chưa được gửi. Error của GET không phải error của PUT.
- **Kiểm thử theo thời điểm:** GET+PUT chồng lấn, A bị hủy khi B tới, lưu trùng bị từ chối, lỗi và retry, cleanup khi owner destroy.
- **Client unsubscribe không phải server rollback.** Với command ghi có hậu quả, cần idempotency và xác nhận từ backend.

Một mô hình trạng thái tốt không chỉ trả lời **“có đang tải không?”**, mà trả lời **“thao tác nào đang chạy, với input nào, ai sở hữu nó, kết quả thuộc lượt nào và khi nào nó được quyền thay đổi UI?”** Khi mọi thao tác có ranh giới và state riêng, Angular Signals, RxJS và NgRx có thể phối hợp mà không cần những cờ toàn cục dễ race và khó kiểm thử.
