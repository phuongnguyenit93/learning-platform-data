# Quản lý trạng thái loading và error riêng theo từng thao tác

Một giao diện Angular có thể **đang tải danh sách**, đồng thời người dùng **lưu bản nháp** và **xóa một phần tử**. Nếu chỉ có một biến `isLoading` và một chuỗi `error` dùng chung, bất kỳ thao tác nào cũng có thể khóa cả màn hình hoặc xóa nhầm thông báo lỗi của thao tác khác. Khi hai HTTP request hoàn tất không cùng lúc, một callback cũ còn có thể đưa UI về `loading = false` dù request mới vẫn đang chạy.

Bài học thuộc chương **Trạng thái cục bộ** trong module `ANGULAR_REACTIVE_PROGRAMMING`. Mục tiêu là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát subscription, hủy request cũ khi thích hợp và kiểm thử các chuyển đổi trạng thái.

**Nguyên tắc trung tâm:** trạng thái `loading` và `error` cần có **chủ sở hữu và phạm vi rõ ràng**. Mỗi thao tác độc lập — hoặc mỗi thực thể khi thao tác có thể chạy song song theo ID — phải được nhận diện bằng một state riêng. Biến `isBusyAnywhere` dùng để hiển thị tổng quan có thể được **dẫn xuất** từ các state ấy, nhưng không thay thế chúng.

## 1. Vấn đề của một biến loading toàn trang

Giả sử trang quản lý sản phẩm có ba thao tác:

1. `loadProducts`: GET danh sách sản phẩm.
2. `createProduct`: POST tạo sản phẩm mới.
3. `deleteProduct(productId)`: DELETE theo từng ID, có thể xóa hai sản phẩm khác nhau đồng thời.

Mẫu dễ viết nhưng rất khó quản lý:

```ts
// Ví dụ SAI về mô hình trạng thái.
isLoading = false;
error = '';

loadProducts(): void {
  this.isLoading = true;
  this.http.get<Product[]>('/api/products').subscribe({
    next: products => {
      this.products = products;
      this.isLoading = false;
    },
    error: () => {
      this.error = 'Lỗi tải danh sách';
      this.isLoading = false;
    }
  });
}

deleteProduct(id: string): void {
  this.isLoading = true;
  this.http.delete('/api/products/' + id).subscribe({
    next: () => { this.isLoading = false; },
    error: () => {
      this.error = 'Lỗi xóa sản phẩm';
      this.isLoading = false;
    }
  });
}
```

### Tình huống lỗi không cần backend phức tạp

```text
t=0   GET /products bắt đầu           isLoading = true
t=1   DELETE /products/P01 bắt đầu    isLoading = true
t=2   DELETE hoàn tất                  isLoading = false
t=3   GET vẫn chưa trả lời             UI đã báo "không loading" (SAI)
t=4   GET thất bại                     error = "Lỗi tải danh sách"
t=5   Người dùng retry DELETE         error cũ vẫn còn hoặc bị xóa nhầm
```

Ở `t=2`, `isLoading = false` chỉ chứng minh **DELETE đã xong**, không chứng minh **GET đã xong**. Một spinner chung dựa vào boolean này đang phản ánh sai tình trạng hệ thống.

Mặt khác, nếu request GET thất bại trong khi POST thành công, một trường `error` dùng chung không thể cho UI biết lỗi đó thuộc **danh sách** hay **biểu mẫu tạo mới**.

### Ba chiều cần tách

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Operation** | Đang làm loại việc gì? | `load`, `create`, `delete` |
| **Target/key** | Thao tác tác động lên thực thể nào? | `delete('P01')`, `delete('P02')` |
| **Request instance** | Trong cùng operation/key, đây là lượt thứ mấy? | Tìm kiếm `'an'` rồi `'angular'`; refresh lần 1 rồi lần 2 |

Không phải màn hình nào cũng cần quản lý cả ba chiều ngay. Nhưng khi có thao tác đồng thời hoặc request có thể tới sai thứ tự, phải thiết kế **ít nhất đủ thông tin để kết quả của lượt cũ không ghi đè lượt mới**.

## 2. Định nghĩa rõ `loading`, `success`, `error` và `idle`

`loading` mô tả **một thao tác được chấp nhận và đang chờ kết quả**; không phải một cờ đồng nghĩa “toàn ứng dụng bận”. `error` phải gắn với **thao tác gây ra lỗi**, không phải một hộp lỗi vô danh.

Một state machine cơ bản:

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: thực hiện thao tác
    loading --> success: API thành công
    loading --> error: API thất bại
    loading --> idle: hủy / reset (nếu chính sách yêu cầu)
    error --> loading: thử lại
    success --> loading: thực hiện lại
    error --> idle: đóng thông báo / reset
    success --> idle: reset theo màn hình
```

Tùy nghiệp vụ, **cancelled** có thể là một nhánh riêng nếu người dùng cần biết thao tác đã bị hủy:

```ts
type OperationState =
  | { phase: 'idle' }
  | { phase: 'loading' }
  | { phase: 'success' }
  | { phase: 'error'; message: string }
  | { phase: 'cancelled' };
```

Đây là **discriminated union**. Khi state là `{ phase: 'error', message: '...' }`, TypeScript biết trường `message` tồn tại. Với state `{ phase: 'success' }`, không có thông báo lỗi cũ bị giữ nhầm.

Một phiên bản đơn giản hơn nếu màn hình không cần phân biệt success:

```ts
type RequestStatus =
  | { kind: 'idle' }
  | { kind: 'pending' }
  | { kind: 'failed'; message: string };
```

Điều quan trọng là chọn kiểu **đủ dùng** và nhất quán trong mỗi thao tác, không bắt buộc phải có đúng bốn trạng thái cho mọi API.

### Phân biệt operation state với dữ liệu server

Ví dụ danh sách sản phẩm:

```ts
interface Product {
  id: string;
  name: string;
}

readonly products = signal<readonly Product[]>([]);
readonly loadState = signal<OperationState>({ phase: 'idle' });
```

`products` là **dữ liệu đang được hiển thị**. `loadState` mô tả **lượt tải hiện tại/gần nhất**. Khi refresh thất bại, ứng dụng có thể giữ danh sách đã tải lần trước nhưng hiển thị một cảnh báo lỗi refresh.

Không nên xóa `products` ngay khi load bắt đầu nếu UX muốn hiển thị *last known data*. Ngược lại, nếu ID/query đổi làm dữ liệu cũ không còn hợp lệ, cần gắn kết quả với ID/query hiện tại hoặc chuyển giao diện sang trạng thái rõ ràng, tránh nhìn nhầm dữ liệu cũ là dữ liệu mới.

## 3. Mô hình state độc lập cho từng operation

Một màn hình có ba operation có thể giữ ba state:

```ts
import { computed, signal } from '@angular/core';

type OperationState =
  | { phase: 'idle' }
  | { phase: 'loading' }
  | { phase: 'success' }
  | { phase: 'error'; message: string };

const loadState = signal<OperationState>({ phase: 'idle' });
const createState = signal<OperationState>({ phase: 'idle' });
const exportState = signal<OperationState>({ phase: 'idle' });

const isLoadingList = computed(
  () => loadState().phase === 'loading'
);

const isCreating = computed(
  () => createState().phase === 'loading'
);

const isExporting = computed(
  () => exportState().phase === 'loading'
);

const isAnythingLoading = computed(
  () => isLoadingList() || isCreating() || isExporting()
);
```

Mỗi thao tác thay đổi **chỉ state thuộc phạm vi của mình**. `isAnythingLoading` là một **computed**, không phải biến writable mà ba callback độc lập cùng ghi.

| Thao tác | State được phép đổi | Không nên vô tình sửa |
|---|---|---|
| GET danh sách | `loadState` | `createState`, `exportState` |
| POST tạo sản phẩm | `createState` | `loadState`, `exportState` |
| Xuất tệp | `exportState` | `loadState`, `createState` |

Khi POST thành công, UI **có thể chủ động** yêu cầu GET làm mới danh sách. Đây là **hai bước riêng**: POST kết thúc thành công và một lượt GET mới bắt đầu. `createState` không cần chờ GET mới thành công trừ khi contract sản phẩm định nghĩa “tạo thành công” bao gồm cả việc đồng bộ lại danh sách.

### Tại sao không giữ thêm một `globalLoading` writable?

```ts
// Dễ tạo hai nguồn sự thật mâu thuẫn.
globalLoading.set(true);
loadState.set({ phase: 'loading' });
```

Nếu có lúc quên cập nhật một trong hai, UI trở nên không nhất quán. Với một thông tin **có thể suy ra từ state nguồn**, dùng `computed` để không cần đồng bộ thủ công.

### Biểu diễn error riêng

```ts
const createError = computed(() => {
  const state = createState();
  return state.phase === 'error' ? state.message : null;
});

const loadError = computed(() => {
  const state = loadState();
  return state.phase === 'error' ? state.message : null;
});
```

Template có thể hiển thị lỗi cạnh nút tương ứng:

```html
@if (loadError(); as message) {
  <p role="alert">Danh sách: {{ message }}</p>
}

@if (createError(); as message) {
  <p role="alert">Tạo mới: {{ message }}</p>
}
```

Đừng để thông báo lỗi từ POST thay thế một cảnh báo GET đang diễn ra. Chỉ một màn hình có nhiều khu vực là đủ khiến **phân tách lỗi theo operation** trở nên quan trọng.

## 4. Khi thao tác lặp lại theo ID: state theo key

Giả sử danh sách có các nút “Xóa” riêng cho sản phẩm P01, P02 và P03. Nếu chỉ có một `deleteState`, khi P01 đang bị xóa, tất cả các nút Xóa có thể bị disable vô cớ. Nếu P02 xóa lỗi, UI không biết nên đặt thông báo cạnh hàng nào.

Một cách mô hình hóa gọn là **Map theo ID**, đặt bên trong Signal và cập nhật bất biến:

```ts
import { computed, signal } from '@angular/core';

type OperationState =
  | { phase: 'idle' }
  | { phase: 'loading' }
  | { phase: 'success' }
  | { phase: 'error'; message: string };

const deleteById = signal<Readonly<Record<string, OperationState>>>({});

function setDeleteState(id: string, state: OperationState): void {
  deleteById.update(previous => ({
    ...previous,
    [id]: state
  }));
}

function deleteIsLoading(id: string): boolean {
  return deleteById()[id]?.phase === 'loading';
}

function deleteError(id: string): string | null {
  const state = deleteById()[id];
  return state?.phase === 'error' ? state.message : null;
}

const anyDeleteLoading = computed(() =>
  Object.values(deleteById()).some(state => state.phase === 'loading')
);
```

Lúc P01 và P02 cùng tải:

```ts
setDeleteState('P01', { phase: 'loading' });
setDeleteState('P02', { phase: 'loading' });

// Chỉ P01 trả lỗi:
setDeleteState('P01', {
  phase: 'error',
  message: 'Không thể xóa P01'
});

// P02 vẫn loading; lỗi của P01 không xóa state P02.
```

**Cập nhật bất biến** là cần thiết: `deleteById.update(old => ({ ...old, [id]: state }))` tạo object mới để Signal thông báo cho template/`computed`.

Không nên:

```ts
// SAI: mutate object cũ, không tạo state mới cho Signal.
deleteById()[id] = { phase: 'loading' };
```

### `Record` hay `Map`?

`Readonly<Record<string, OperationState>>` dễ đọc từ template và serialize. Nếu số khóa lớn, key có ký tự đặc biệt hoặc cần xóa/duyệt thường xuyên, có thể dùng `Map<string, OperationState>` trong Signal:

```ts
const deletes = signal<ReadonlyMap<string, OperationState>>(new Map());

function setOne(id: string, state: OperationState): void {
  deletes.update(current => {
    const next = new Map(current);
    next.set(id, state);
    return next;
  });
}
```

**Đừng mutate `Map` cũ rồi trả chính tham chiếu cũ**, vì equality của Signal thường không nhận ra một giá trị mới. Dù chọn object hay Map, cần có chính sách **dọn state theo key** khi item bị xóa, filter/route đổi, hoặc component không còn sở hữu các key cũ.

## 5. Ai được phép đổi state? Thiết kế owner và quy tắc chuyển đổi

Một state nên có **một owner tường minh**. Ví dụ:

```text
Component / Facade
   |
   +-- startLoad()   ----> loadState
   |                      products (khi có response)
   |
   +-- create()      ----> createState
   |
   +-- delete(P01)   ----> deleteById['P01']
   +-- delete(P02)   ----> deleteById['P02']
   |
   +-- computed(anyBusy) <--- chỉ đọc các state nguồn
```

Một quy tắc dễ kiểm tra:

1. **Bắt đầu** thao tác: chỉ state của thao tác ấy chuyển `loading`.
2. **Thành công**: state ấy chuyển `success`; cập nhật dữ liệu liên quan nếu cần.
3. **Thất bại**: state ấy chuyển `error` với message thích hợp; giữ state khác nguyên vẹn.
4. **Thử lại**: state cùng phạm vi chuyển từ `error` → `loading`, không xóa lỗi của thao tác khác.
5. **Hủy**: chọn `cancelled` hoặc `idle` theo UX; đừng giả success.
6. **Destroy**: dọn subscription, không nhất thiết phát “người dùng hủy” lên backend.

### Lỗi thuộc thao tác nào?

Một API GET bị `500` trong lúc POST thành công:

- `loadState = error`.
- `createState = success`.
- Nút tạo mới không cần bị báo “tạo thất bại”.
- Danh sách có thể giữ dữ liệu lần tải trước kèm nhãn cũ nếu được thiết kế.
- Nếu POST thành công đã kích hoạt GET refresh và refresh lỗi, cần báo đúng: **“Đã tạo sản phẩm; chưa thể cập nhật danh sách.”**

Một thông báo chung “Có lỗi” không đủ thông tin cho người dùng quyết định nên thử lại thao tác nào.

## 6. Ví dụ Angular hoàn chỉnh: load, create và delete theo từng ID

Dưới đây là một standalone component có đủ ba phạm vi state. Mục đích là cho thấy các thao tác **có thể đồng thời** nhưng không xóa trạng thái của nhau.

Điều kiện giả định:

- `GET /api/products` trả `Product[]`.
- `POST /api/products` nhận `{ name }` và trả `Product` đã tạo.
- `DELETE /api/products/:id` trả response thành công; API xóa có kiểm tra quyền.
- Ứng dụng cấu hình `provideHttpClient()`.
- Màn hình chỉ cho **một create đang hoạt động**, nhưng cho delete **nhiều ID khác nhau** đồng thời.
- Lệnh refresh mới nhất thay thế GET refresh trước bằng `switchMap`.

### 6.1. Toàn bộ component

```ts
import { HttpErrorResponse, HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, DestroyRef,
  computed, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, map, of, switchMap } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type OperationState =
  | { phase: 'idle' }
  | { phase: 'loading' }
  | { phase: 'success' }
  | { phase: 'error'; message: string };

type LoadResult =
  | { kind: 'ready'; products: Product[] }
  | { kind: 'error'; message: string };

function describeHttpError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return 'Không thể kết nối máy chủ.';
    if (error.status === 401) return 'Cần đăng nhập lại.';
    if (error.status === 403) return 'Bạn không có quyền thực hiện.';
    if (error.status === 404) return 'Bản ghi không còn tồn tại.';
    if (error.status === 409) return 'Dữ liệu đã thay đổi; hãy tải lại.';
    return 'Máy chủ trả lỗi ' + error.status + '.';
  }

  return 'Đã xảy ra lỗi không xác định.';
}

@Component({
  selector: 'app-product-actions',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Danh sách sản phẩm">
      <h2>Sản phẩm</h2>

      <button type="button"
              (click)="reload()"
              [disabled]="loadState().phase === 'loading'">
        Tải lại danh sách
      </button>

      @if (loadState().phase === 'loading') {
        <p role="status">Đang tải danh sách...</p>
      }
      @if (loadError(); as message) {
        <p role="alert">Lỗi danh sách: {{ message }}</p>
      }

      <ul>
        @for (product of products(); track product.id) {
          <li>
            {{ product.name }}
            <button type="button"
                    [disabled]="deleteIsLoading(product.id)"
                    (click)="delete(product.id)">
              {{ deleteIsLoading(product.id) ? 'Đang xóa...' : 'Xóa' }}
            </button>

            @if (deleteError(product.id); as message) {
              <span role="alert">{{ message }}</span>
            }
          </li>
        } @empty {
          <li>Chưa có sản phẩm trong danh sách hiện tại.</li>
        }
      </ul>
    </section>

    <section aria-label="Tạo sản phẩm">
      <h2>Thêm sản phẩm</h2>
      <input [value]="draftName()"
             (input)="onNameInput($event)"
             aria-label="Tên sản phẩm" />

      <button type="button"
              (click)="create()"
              [disabled]="createState().phase === 'loading'">
        {{ createState().phase === 'loading'
            ? 'Đang tạo...' : 'Tạo mới' }}
      </button>

      @if (createError(); as message) {
        <p role="alert">Lỗi tạo mới: {{ message }}</p>
      }
      @if (createState().phase === 'success') {
        <p role="status">Đã tạo sản phẩm.</p>
      }
    </section>
  `
})
export class ProductActionsComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly refreshRequests$ = new Subject<void>();

  readonly products = signal<readonly Product[]>([]);
  readonly draftName = signal('');

  readonly loadState = signal<OperationState>({ phase: 'idle' });
  readonly createState = signal<OperationState>({ phase: 'idle' });
  readonly deleteById = signal<Readonly<Record<string, OperationState>>>({});

  readonly loadError = computed(() => {
    const state = this.loadState();
    return state.phase === 'error' ? state.message : null;
  });

  readonly createError = computed(() => {
    const state = this.createState();
    return state.phase === 'error' ? state.message : null;
  });

  readonly anyBusy = computed(() =>
    this.loadState().phase === 'loading' ||
    this.createState().phase === 'loading' ||
    Object.values(this.deleteById()).some(
      state => state.phase === 'loading'
    )
  );

  constructor() {
    this.refreshRequests$.pipe(
      switchMap(() => {
        this.loadState.set({ phase: 'loading' });

        return this.http.get<Product[]>('/api/products').pipe(
          map(products =>
            ({ kind: 'ready' as const, products })
          ),
          catchError((error: unknown) =>
            of({
              kind: 'error' as const,
              message: describeHttpError(error)
            })
          )
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((result: LoadResult) => {
      if (result.kind === 'ready') {
        this.products.set(result.products);
        this.loadState.set({ phase: 'success' });
      } else {
        // Giữ products cũ nhưng thông báo refresh thất bại.
        this.loadState.set({
          phase: 'error',
          message: result.message
        });
      }
    });

    // Subscriber đã tồn tại, nên phát yêu cầu tải ban đầu ngay.
    this.refreshRequests$.next();
  }

  reload(): void {
    this.refreshRequests$.next();
  }

  onNameInput(event: Event): void {
    const element = event.target as HTMLInputElement;
    this.draftName.set(element.value);
    // Lỗi POST cũ được giữ đến khi bắt đầu POST mới hoặc reset rõ ràng.
  }

  create(): void {
    const name = this.draftName().trim();

    if (!name || this.createState().phase === 'loading') return;

    this.createState.set({ phase: 'loading' });

    this.http.post<Product>('/api/products', { name }).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: () => {
        this.createState.set({ phase: 'success' });
        this.draftName.set('');
        // Đây là một thao tác GET mới, có state riêng.
        this.reload();
      },
      error: (error: unknown) => {
        this.createState.set({
          phase: 'error',
          message: describeHttpError(error)
        });
      }
    });
  }

  deleteIsLoading(id: string): boolean {
    return this.deleteById()[id]?.phase === 'loading';
  }

  deleteError(id: string): string | null {
    const state = this.deleteById()[id];
    return state?.phase === 'error' ? state.message : null;
  }

  private setDeleteState(id: string, state: OperationState): void {
    this.deleteById.update(previous => ({
      ...previous,
      [id]: state
    }));
  }

  delete(id: string): void {
    if (this.deleteIsLoading(id)) return;

    this.setDeleteState(id, { phase: 'loading' });

    this.http.delete<void>(
      '/api/products/' + encodeURIComponent(id)
    ).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: () => {
        this.setDeleteState(id, { phase: 'success' });

        // Cập nhật danh sách cục bộ ngay khi server xác nhận xóa.
        this.products.update(current =>
          current.filter(product => product.id !== id)
        );

        // Có thể GET lại để đồng bộ dữ liệu có thẩm quyền.
        this.reload();
      },
      error: (error: unknown) => {
        this.setDeleteState(id, {
          phase: 'error',
          message: describeHttpError(error)
        });
      }
    });
  }
}
```

Ví dụ tập trung vào **operation state**. Trong dự án thật, cần thêm validation biểu mẫu, quyền xóa, phản hồi i18n, trạng thái tải đầu tiên so với refresh, confirmation xóa và chính sách cập nhật cache/Store.

### 6.2. Cách các state hoạt động độc lập

Giả sử:

```text
t0    GET danh sách bắt đầu
      loadState = loading
      createState = idle
      deleteById = {}

t1    Người dùng tạo "Chuột"
      loadState = loading
      createState = loading

t2    POST thành công, tạo GET refresh mới
      createState = success
      loadState = loading (request GET cũ được hủy nếu chưa xong)

t3    Người dùng xóa P01
      deleteById['P01'] = loading
      createState vẫn success

t4    DELETE P01 lỗi
      deleteById['P01'] = error
      loadState không tự thành error do DELETE
      createState không tự mất success
```

Trạng thái mỗi thao tác có owner rõ ràng. Template disable **nút xóa của P01** trong khi P01 đang xóa, nhưng không nhất thiết disable toàn bộ nút xóa khác hoặc nút tạo mới.

### 6.3. Vì sao không dùng một `finalize(() => loading.set(false))` chung?

Trong ví dụ, một GET refresh mới khiến `switchMap` hủy GET trước. Nếu GET cũ có `finalize` và callback đó ghi **state dùng chung** sau khi request mới đã bắt đầu, rất dễ làm state loading của request mới thành `false` sai thời điểm.

Ở ví dụ trên, mỗi kết quả GET chỉ được xử lý khi thuộc **subscription hiện hành** do `switchMap` quản lý. Toán tử `catchError` nằm trong inner để một lỗi GET không làm chết luồng refresh. Không dùng `finalize` làm bằng chứng thành công; nó cũng chạy khi error hoặc unsubscribe.

### 6.4. Giới hạn thiết kế của ví dụ

Đoạn component dùng **một instance** cho màn hình và cùng ID sản phẩm. Nếu component được tái sử dụng để hiển thị **một danh mục khác**, không chỉ gọi lại `reload()`; cần gắn request với `catalogId`/route params mới và tránh dữ liệu danh mục cũ ghi đè khi request cũ hoàn tất.

Khi nhiều người dùng hoặc nhiều tab cùng chỉnh sửa, GET sau POST/DELETE chỉ là cách đồng bộ lại snapshot. Nó không tự giải quyết **cạnh tranh cập nhật** trên server. API phải có ràng buộc nghiệp vụ, quyền truy cập và concurrency control nếu cần.

## 7. Quy tắc concurrency của từng thao tác không giống nhau

“Loading riêng” là một phần của thiết kế; phần còn lại là **request nào được chạy, bỏ, xếp hàng hoặc hủy**. Chọn toán tử theo từng operation.

| Operation | Chính sách thường gặp | Toán tử/điều kiện | Lý do |
|---|---|---|---|
| Search/refresh theo query mới nhất | Request mới thay request cũ | `switchMap` | Không hiển thị dữ liệu truy vấn cũ |
| Bấm “Lưu” lặp khi một lần lưu đang chạy | Bỏ lần bấm mới | `exhaustMap` hoặc disable + guard | Tránh POST/PUT đồng thời trên cùng form |
| Ghi nhiều công việc phải giữ thứ tự | Xếp hàng có chủ đích | `concatMap` | Không làm mất command, đổi lấy độ trễ |
| Xóa **nhiều ID độc lập** | Có thể chạy đồng thời | `mergeMap` hoặc subscribe theo từng ID có guard | Không khóa tất cả các hàng |
| Xóa **cùng một ID** nhiều lần | Chỉ một request mỗi ID đang bận | Guard theo key hoặc group theo ID | Tránh DELETE trùng |
| Export công việc nền theo ID | Theo dõi job riêng | Effect/service có owner và keyed state | Không gắn kết quả job A vào job B |

**Không có một toán tử dùng cho mọi thao tác.** `switchMap` rất phù hợp khi user chọn bản ghi mới nhất; nhưng với lệnh ghi quan trọng như thanh toán, việc hủy subscription không có nghĩa backend đã rollback. `exhaustMap` có thể phù hợp để chặn submit trùng; `concatMap` phù hợp khi không được bỏ lệnh, nhưng có thể tạo backlog.

### 7.1. Ví dụ hai luồng có chính sách khác nhau

```ts
import {
  Subject, catchError, exhaustMap, map, of, switchMap
} from 'rxjs';

// http: HttpClient đã inject.
// Query chỉ quan tâm từ khóa mới nhất.
const query$ = new Subject<string>();

const searchResult$ = query$.pipe(
  switchMap(q =>
    http.get<string[]>('/api/search', {
      params: { q }
    }).pipe(
      map(items => ({ kind: 'ready' as const, items })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Lỗi tìm kiếm' })
      )
    )
  )
);

// Submit chỉ chấp nhận một công việc đang chạy.
const submit$ = new Subject<{ name: string }>();

const createResult$ = submit$.pipe(
  exhaustMap(payload =>
    http.post('/api/products', payload).pipe(
      map(() => ({ kind: 'success' as const })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Lỗi tạo mới' })
      )
    )
  )
);
```

Đây là các **Observable chưa tự chạy**; cần consumer subscribe, `AsyncPipe` hoặc `toSignal`/Effect. Khi gắn vào component, đảm bảo subscription được dọn đúng vòng đời.

Điều đáng chú ý: nếu `submit$` phát hai lần khi inner POST còn chạy, `exhaustMap` **bỏ** lần thứ hai, không xếp hàng. State `createState` được chuyển thành loading ở nơi **lượt thực sự được chấp nhận**, không phải mỗi lần user click mà có thể bị bỏ.

## 8. Lỗi cũng phải có phạm vi: business error, HTTP error và validation

Một object `{ phase: 'error', message: string }` giúp phân loại trạng thái đơn giản, nhưng error của các thao tác có thể khác bản chất:

- **Network/transport**: không kết nối, request timeout, DNS, mất mạng.
- **Authentication/authorization**: `401`, `403`; có thể dẫn tới luồng đăng nhập/quyền riêng.
- **Validation**: API `400`/`422` kèm lỗi field; cần hiển thị **trong biểu mẫu**, không phải banner chung.
- **Conflict**: `409` khi bản ghi bị thay đổi ở nơi khác; có thể cần tải lại dữ liệu và hỏi người dùng.
- **Server error**: `5xx`; có thể thử lại theo policy.
- **Business failure**: HTTP thành công nhưng body có trạng thái `REJECTED`, `FAILED` theo contract; không tự động là lỗi RxJS.

Có thể mở rộng union cho từng operation:

```ts
interface FieldErrors {
  name?: string;
  sku?: string;
}

type CreateState =
  | { phase: 'idle' }
  | { phase: 'loading' }
  | { phase: 'success'; productId: string }
  | { phase: 'validation-error'; fields: FieldErrors }
  | { phase: 'error'; message: string };
```

`validation-error` chỉ thuộc **tạo sản phẩm**, không phải GET danh sách. Các lỗi field trong UI có thể gắn với form controls, còn state operation cho biết **lượt submit** có được chấp nhận hay không.

### Không hiển thị nguyên mọi lỗi backend

`HttpErrorResponse` có thể chứa thông tin kỹ thuật, URL, stack trace hoặc dữ liệu nhạy cảm. UI nên ánh xạ sang thông điệp **an toàn, rõ thao tác và có hướng xử lý**. Log kỹ thuật ở tầng phù hợp nếu được cho phép; đừng tự động hiển thị `error.message` từ server cho người dùng cuối.

### Có xóa lỗi cũ khi người dùng bắt đầu thao tác mới không?

Thông thường **có**, nhưng chỉ trong phạm vi cùng operation/key:

```ts
// Khi bắt đầu lần create mới:
createState.set({ phase: 'loading' });

// Không làm:
loadState.set({ phase: 'idle' });
deleteById.set({});
```

Một số UX cần xóa lỗi field khi người dùng sửa input thay vì đợi submit lại. Đó là policy validation riêng; không nên tự xóa một lỗi network của DELETE P01 khi người dùng sửa tên trong form tạo mới.

## 9. Request ID/generation để tránh kết quả cũ ghi đè state mới

Tách state theo operation vẫn chưa đủ nếu **hai lượt của cùng operation** có thể chồng lấn.

Ví dụ user đổi từ query `'an'` sang `'angular'`:

```text
t0     Request A cho "an" bắt đầu
t1     Request B cho "angular" bắt đầu
t2     B trả kết quả mới
t3     A trả kết quả cũ -> nếu gán state trực tiếp, UI sai
```

Với Observable HTTP, `switchMap` thường giải quyết ở tầng stream. Nếu thao tác do API không hỗ trợ cancel hoặc Promise đã khởi động riêng, có thể thêm **request generation** tại owner của state để chỉ lượt mới nhất được ghi kết quả:

```ts
import { signal } from '@angular/core';

type LoadState<T> =
  | { phase: 'idle' }
  | { phase: 'loading'; requestId: number }
  | { phase: 'ready'; requestId: number; data: T }
  | { phase: 'error'; requestId: number; message: string };

const selectedId = signal('P01');
const detail = signal<LoadState<Product>>({ phase: 'idle' });

let generation = 0;

async function loadDetail(): Promise<void> {
  const requestId = ++generation;
  const id = selectedId();

  detail.set({ phase: 'loading', requestId });

  try {
    // apiLoadProduct(id) là Promise từ một API giả định.
    const result = await apiLoadProduct(id);

    if (generation !== requestId) return; // Phản hồi cũ: bỏ.
    detail.set({ phase: 'ready', requestId, data: result });
  } catch {
    if (generation !== requestId) return;
    detail.set({ phase: 'error', requestId, message: 'Không tải được' });
  }
}
```

Đoạn code này minh họa **chặn ghi state từ kết quả cũ**, **không hủy công việc Promise**. Khi rời component, cũng phải quyết định có invalidation `generation`, abort/teardown hoặc owner khác phù hợp hay không.

**Quan trọng:** một request ID chỉ giúp so sánh đúng phiên; nó không giới hạn số request đồng thời và không tiết kiệm tải mạng như hủy/không khởi chạy request cũ. Với RxJS và `HttpClient`, ưu tiên thiết kế concurrency đúng ở stream, rồi mới thêm ID nếu state được nhiều luồng ghi hoặc có nhiều tác vụ không thể abort.

### Reset khi input/query đổi

Đổi ID cũng cần reset đúng state:

```ts
// Khi route từ P01 sang P02:
// - Hủy/hết hiệu lực lượt tải P01.
// - State detail của P02 chuyển loading.
// - Không dùng lỗi P01 làm lỗi P02.
// - Không hiển thị kết quả P01 như kết quả P02.
```

Nếu operation state nằm trong `Map` theo ID, có thể giữ lỗi P01 để user quay lại thấy lịch sử gần nhất — **nếu đó là policy UX có chủ đích**. Nếu không, xóa key khi rời item để tránh state cũ hoặc memory growth.

## 10. `finalize` là cleanup, không phải tín hiệu thành công

Trong RxJS, `finalize` chạy khi nguồn:

- `complete` bình thường,
- `error`,
- hoặc subscription bị `unsubscribe`.

Do đó:

```ts
// SAI: finalize chạy cả khi API lỗi hoặc bị hủy.
http.post('/api/products', body).pipe(
  finalize(() => createState.set({ phase: 'success' }))
).subscribe();
```

Không dùng `finalize` để đánh dấu success. `success` phải đến từ **response hoặc action nghiệp vụ hợp lệ**.

Nếu operation dùng một boolean `isLoading` và **bảo đảm tại một thời điểm chỉ có một request**, có thể dùng `finalize` để dọn loading, nhưng vẫn phải xét trạng thái kết quả và sự thay thế request:

```ts
// Ví dụ chỉ áp dụng nếu request này có quyền sở hữu loading duy nhất.
saving.set(true);

http.post('/api/products', body).pipe(
  finalize(() => saving.set(false))
).subscribe({
  next: response => { /* cập nhật success */ },
  error: error => { /* cập nhật error */ }
});
```

Nếu một request mới cùng operation có thể bắt đầu trước khi request cũ được teardown, `finalize` của request cũ có thể **tắt cờ của request mới**. Muốn cleanup an toàn, thêm request ID/guard hoặc quản lý lượt hiện hành bằng `switchMap`/state machine.

### `catchError` ở đâu?

Với outer event stream dài hạn:

```ts
const reload$ = new Subject<void>();

const listState$ = reload$.pipe(
  switchMap(() =>
    http.get<Product[]>('/api/products').pipe(
      map(products => ({ kind: 'ready' as const, products })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Lỗi tải danh sách' })
      )
    )
  )
);
```

Đặt `catchError` **trong inner HTTP** giúp một GET lỗi biến thành một kết quả lỗi cho **lượt đó**, trong khi `reload$` vẫn tiếp tục nhận lệnh tải sau.

Nếu đặt `catchError` ngoài toàn bộ `switchMap` rồi trả `of(errorState)`, outer stream có thể hoàn tất sau lỗi và **không nhận được lần reload tiếp**.

## 11. “Loading của nút” và “loading tổng quan” phục vụ mục tiêu khác nhau

Một màn hình có thể cần:

- Spinner riêng cho **GET danh sách**.
- Trạng thái disabled của nút **Tạo mới** khi POST đang chạy.
- Spinner/disabled **theo từng hàng** khi DELETE ID tương ứng đang chạy.
- Một banner tổng quan **“Đang xử lý thay đổi…”** khi bất kỳ write nào đang chạy.

State nguồn vẫn nên giữ riêng; banner là computed:

```ts
const anyWritePending = computed(() =>
  createState().phase === 'loading' ||
  Object.values(deleteById()).some(
    state => state.phase === 'loading'
  )
);

const anyPending = computed(() =>
  loadState().phase === 'loading' || anyWritePending()
);
```

**Không dùng `anyPending()` để disable mọi nút theo mặc định.** Một thao tác đọc còn chờ có thể không có lý do gì để chặn nút tạo mới. Một DELETE P01 đang hoạt động không nhất thiết ngăn DELETE P02.

Các cờ tổng hợp thường có ích cho:

- Thông báo tổng quan.
- Điều kiện điều hướng nếu đang có **tác vụ ghi không được mất**.
- Kiểm thử “có ít nhất một việc đang làm”.
- Analytics/observability.

Nhưng một cờ tổng hợp không thể thay thế thông tin **việc gì đang chạy** và **ai bị lỗi**.

### Phân biệt “có task đang chạy” với “UI phải khóa”

`anyPending() === true` là một **sự thật về trạng thái**, không tự quyết định policy tương tác. UI chỉ khóa những thao tác có nguy cơ xung đột theo domain.

Ví dụ khi tạo sản phẩm thành công đang chờ refresh:

- Nút **Tạo mới** có thể đã được bật lại.
- Spinner danh sách hiển thị GET refresh.
- Nút Xóa các item cũ có thể còn dùng được nếu thiết kế cho phép; nếu phải khóa để bảo vệ tính nhất quán, hãy nêu rõ lý do nghiệp vụ và thể hiện bằng một computed policy riêng.

## 12. Trạng thái theo từng form field, row, dialog và tab

“Trạng thái cục bộ” không có nghĩa chỉ có **một màn hình**; mỗi UI element/feature có owner và scope.

| Phạm vi UI | Operation state đề xuất | Ví dụ |
|---|---|---|
| Toàn bộ một trang | `loadState`, `refreshState` | GET trang danh sách |
| Form/modal | `submitState`, `validationErrors` | POST/PUT từ dialog |
| Mỗi hàng trong danh sách | `deleteById[id]`, `toggleById[id]` | DELETE và PATCH từng ID |
| Mỗi tab | `tabLoadByKey[tabId]` | Tải nội dung tab độc lập |
| Mỗi nhóm thao tác | `uploadByFileId[fileId]` | Upload nhiều file |
| Lựa chọn hiện hành | `detailState` kèm `selectedId`/`requestId` | GET detail theo route |

Nên tránh **state trùng lặp**: nếu một form control đã có validation state có thẩm quyền, không cần thêm hai bản sao lỗi field ở local Signal và một service mutable khác trừ khi có lý do hợp đồng.

### Khi nào xóa state theo key?

Ví dụ sau khi DELETE P01 thành công và sản phẩm biến mất khỏi danh sách, entry `deleteById['P01']` có thể được dọn nếu không còn UI nào cần đọc. Một cách xóa bất biến:

```ts
function clearDeleteState(id: string): void {
  deleteById.update(previous => {
    const next = { ...previous };
    delete next[id];
    return next;
  });
}
```

Nhưng nếu bạn xóa entry **ngay khi HTTP success**, không thể hiển thị trạng thái “Đã xóa” cạnh hàng nữa. Vì vậy dọn lúc nào là **quyết định UX/vòng đời**, không phải quy tắc kỹ thuật tuyệt đối.

Nếu một feature rất nhiều ID, đừng lưu error/operation state của hàng nghìn ID đã rời màn hình mãi trong singleton service; cần cleanup theo owner, route hoặc cache policy.

## 13. Khi hủy, có nên giữ error/success của thao tác khác?

Hủy subscription là một hoạt động về **vòng đời quan sát**, còn trạng thái user-facing mô tả **ý nghĩa của sự kiện đã xảy ra**.

Ví dụ user nhấn “Hủy tải chi tiết P01”:

- Chỉ subscription liên quan P01 nên được dừng.
- `detailState['P01']` có thể chuyển `cancelled` hoặc `idle`.
- `createState` và `loadListState` không nên tự đổi.
- Không suy luận **server đã hủy nghiệp vụ** chỉ vì client unsubscribe.

Một notifier `takeUntil(cancel$)` phải phát một **giá trị `next`** để dừng nguồn; `cancel$.complete()` đơn lẻ **không** kích hoạt takeUntil.

```ts
import { Subject, takeUntil } from 'rxjs';

const cancelCurrent$ = new Subject<void>();

const result$ = http.get('/api/details/P01').pipe(
  takeUntil(cancelCurrent$)
);

// Sau khi đã subscribe result$:
cancelCurrent$.next(); // Hủy subscription theo takeUntil.
// cancelCurrent$.complete() chỉ đóng notifier, không thay thế next().
```

Đối với Angular component, `takeUntilDestroyed` phụ trách dọn theo **vòng đời component**; nút Hủy của người dùng cần sự kiện riêng. Nếu người dùng chỉ đóng modal theo dõi một job server, có thể ngừng polling mà **không gửi lệnh hủy job**.

### Hủy một inner hay cả luồng?

```ts
const start$ = new Subject<void>();
const cancel$ = new Subject<void>();

// Hủy request đang chạy, nhưng vẫn cho phép user bắt đầu lần mới.
const result$ = start$.pipe(
  switchMap(() =>
    http.get('/api/detail').pipe(
      takeUntil(cancel$)
    )
  )
);
```

Đặt `takeUntil(cancel$)` **trong inner** nghĩa là hủy lượt hiện hành; outer `start$` vẫn lắng nghe lần bấm tiếp. Đặt ở ngoài `switchMap` nghĩa là hủy **cả pipeline**, không thể tiếp tục qua cùng subscription.

Một operation state riêng chỉ có ý nghĩa khi **phạm vi hủy** cũng được thiết kế tương ứng.

## 14. RxJS, Signals và NgRx nên phân vai thế nào?

Đừng biến mỗi vấn đề state nhỏ thành một Store toàn cục hoặc mỗi command thành một Signal boolean. Cần phân vai:

```text
User event / route / FormControl
             |
      RxJS operation pipeline
             |
       HttpClient Observable
             |
    map / catchError / cancellation
             |
       Component/Facade Signal
     loadState | createState | deleteById
             |
      computed (anyBusy, errors)
             |
      Angular OnPush template

Khi state cần dùng xuyên nhiều feature:
  Action -> NgRx Effect -> Action kết quả -> Reducer
                                      |
                          Selector / selectSignal
                                      |
                              UI component
```

### 14.1. Khi nào local Signals là đủ?

Ưu tiên local state khi:

- Spinner/error chỉ thuộc một form, dialog, tab hoặc component.
- Không có feature khác cần đọc cùng lịch sử operation.
- Destroy component cũng là lúc bỏ trạng thái operation của nó.
- Dữ liệu server có thể được lấy qua một service, nhưng trạng thái **nút nào đang tải** vẫn thuộc UI.

`signal` chứa state nguồn; `computed` suy ra cờ tổng quan. `HttpClient` và RxJS quản lý bất đồng bộ và concurrency.

### 14.2. Khi nào đưa operation state vào NgRx?

Đưa vào Store nếu:

- Nhiều component cần chia sẻ cùng trạng thái action đang thực hiện.
- Job kéo dài qua nhiều route/component, không nên bị destroy cùng một modal.
- Cần history/actions cho debug, recovery hoặc test feature.
- Cần state theo entity key trên phạm vi toàn ứng dụng.
- Có cơ chế permission, retry hoặc workflow đa bước phức tạp.

Một state NgRx ví dụ:

```ts
interface EntityOperationState {
  load: OperationState;
  saveById: Readonly<Record<string, OperationState>>;
  deleteById: Readonly<Record<string, OperationState>>;
}

interface ProductFeatureState {
  entities: Readonly<Record<string, Product>>;
  operations: EntityOperationState;
}
```

Reducer cập nhật **bất biến** và **đúng key**. Effect dispatch action kết quả kèm `productId`/`requestId` để không gán lỗi thao tác P01 cho P02.

### 14.3. NgRx action có ý nghĩa theo operation

```ts
import { createAction, props } from '@ngrx/store';

export const deleteRequested = createAction(
  '[Products] Delete Requested',
  props<{ productId: string; requestId: string }>()
);

export const deleteSucceeded = createAction(
  '[Products API] Delete Succeeded',
  props<{ productId: string; requestId: string }>()
);

export const deleteFailed = createAction(
  '[Products API] Delete Failed',
  props<{
    productId: string;
    requestId: string;
    message: string;
  }>()
);
```

Khi hai delete chạy cùng lúc, action kết quả mang ID của từng request giúp reducer cập nhật `deleteById[productId]`. Nếu cùng productId có nhiều request thế hệ khác nhau, reducer nên kiểm tra `requestId` trước khi cập nhật operation state, không đơn giản nhận mọi `deleteSucceeded`.

**Cẩn thận với `exhaustMap` toàn cục trong Effect:** nếu áp dụng trên mọi `deleteRequested`, trong lúc xóa P01 nó có thể bỏ luôn yêu cầu xóa P02 dù hai ID độc lập. Muốn một delete mỗi ID nhưng cho phép các ID chạy song song, cần concurrency **theo key** hoặc guard ở nơi dispatch/Effect; không nhầm “không chồng lấn toàn cục” với “không chồng lấn theo thực thể”.

### 14.4. Trạng thái Store không phải nút loading của mọi component

Nếu Store đã lưu `deleteById` làm nguồn sự thật toàn ứng dụng, không nên vừa ghi vào Store vừa duy trì một local Signal `deleteById` khác mà không có quy tắc đồng bộ. Local component có thể **dẫn xuất** trạng thái từ selector:

```ts
// Trong component đã inject Store:
readonly deleteStates = this.store.selectSignal(selectDeleteStates);
readonly deletingP01 = computed(
  () => this.deleteStates()['P01']?.phase === 'loading'
);
```

`selectDeleteStates` là selector giả định được định nghĩa trong feature. NgRx Store quản lý shared operation state; component chỉ chọn phần mình cần để render.

## 15. Không dùng một `Subject<boolean>` chung làm toàn bộ state machine

Một số ứng dụng tạo `loading$ = new BehaviorSubject(false)` và cho mọi service gọi `loading$.next(true/false)`. Điều này gặp lại chính vấn đề một boolean toàn cục: mỗi request độc lập đều có quyền chuyển cờ chung.

Nếu UI **chỉ cần biết có bao nhiêu request đang hoạt động**, có thể dùng **counter** thay vì boolean:

```ts
import { computed, signal } from '@angular/core';

const activeRequests = signal(0);

const anyLoading = computed(() => activeRequests() > 0);

function begin(): void {
  activeRequests.update(n => n + 1);
}

function end(): void {
  activeRequests.update(n => Math.max(0, n - 1));
}
```

Nhưng counter có giới hạn:

- Phải cân bằng mỗi begin/end, kể cả error và unsubscribe.
- Không biết request nào thất bại hoặc đang chạy.
- Không biết nên disable nút nào hay retry operation nào.
- Có thể bị sai nếu begin/end bị gọi thừa hoặc quên.
- Có thể che request cũ và mới trộn lẫn trong cùng operation.

Counter chỉ là **giá trị tổng hợp** phục vụ một mục đích cụ thể, không thay thế các state theo operation/key. Với đa số UI, computed từ các operation states đáng tin cậy hơn.

## 16. Kiểm thử: có thể độc lập loading/error thật không?

Một test tốt phải kiểm những thao tác **đồng thời**, không chỉ kiểm mỗi request một mình.

### 16.1. Test GET và POST có loading riêng

Với component ở phần 6, test bằng `HttpTestingController`:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

describe('ProductActionsComponent - trạng thái độc lập', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('POST kết thúc không làm GET đang chờ biến mất', () => {
    const fixture = TestBed.createComponent(ProductActionsComponent);
    const page = fixture.componentInstance;
    const httpMock = TestBed.inject(HttpTestingController);

    // GET đầu tiên được component kích hoạt trong constructor.
    const firstGet = httpMock.expectOne('/api/products');
    expect(firstGet.request.method).toBe('GET');
    expect(page.loadState().phase).toBe('loading');

    page.draftName.set('Chuột');
    page.create();

    const post = httpMock.expectOne(request =>
      request.method === 'POST' &&
      request.url === '/api/products'
    );

    expect(page.loadState().phase).toBe('loading');
    expect(page.createState().phase).toBe('loading');

    post.flush({ id: 'P02', name: 'Chuột' });

    expect(page.createState().phase).toBe('success');
    // POST thành công kích hoạt GET refresh mới;
    // switchMap hủy GET cũ chưa hoàn tất.
    expect(firstGet.cancelled).toBeTrue();

    const nextGet = httpMock.expectOne('/api/products');
    expect(page.loadState().phase).toBe('loading');

    nextGet.flush([{ id: 'P02', name: 'Chuột' }]);
    expect(page.loadState().phase).toBe('success');
    expect(page.products().map(p => p.id)).toEqual(['P02']);

    fixture.destroy();
    httpMock.verify();
  });
});
```

Test này có hai phát hiện quan trọng: `createState` chuyển success **độc lập** với `loadState`, và việc POST trigger refresh không khiến một GET cũ còn có quyền ghi dữ liệu.

### 16.2. Hai DELETE khác ID chạy song song, lỗi riêng

```ts
it('P01 lỗi không ảnh hưởng trạng thái DELETE P02', () => {
  const fixture = TestBed.createComponent(ProductActionsComponent);
  const page = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  httpMock.expectOne('/api/products').flush([
    { id: 'P01', name: 'Bàn phím' },
    { id: 'P02', name: 'Chuột' }
  ]);

  page.delete('P01');
  page.delete('P02');

  expect(page.deleteIsLoading('P01')).toBeTrue();
  expect(page.deleteIsLoading('P02')).toBeTrue();

  const delete1 = httpMock.expectOne('/api/products/P01');
  const delete2 = httpMock.expectOne('/api/products/P02');

  delete1.flush(
    { message: 'Server error' },
    { status: 500, statusText: 'Server Error' }
  );

  expect(page.deleteIsLoading('P01')).toBeFalse();
  expect(page.deleteError('P01')).toContain('500');
  expect(page.deleteIsLoading('P02')).toBeTrue();

  delete2.flush(null);

  expect(page.deleteById()['P02']?.phase).toBe('success');
  expect(page.deleteById()['P01']?.phase).toBe('error');

  // Xóa P02 thành công tạo một GET đồng bộ lại danh sách.
  httpMock.expectOne('/api/products').flush([
    { id: 'P01', name: 'Bàn phím' }
  ]);

  fixture.destroy();
  httpMock.verify();
});
```

Ở đây, P01 lỗi **không** khiến P02 tự chuyển error; P02 thành công cũng **không** xóa lỗi P01. Đây là yêu cầu cốt lõi của “error riêng theo từng thao tác”.

### 16.3. Ngăn submit trùng của cùng một operation

```ts
it('không gửi hai POST tạo sản phẩm khi lượt trước chưa xong', () => {
  const fixture = TestBed.createComponent(ProductActionsComponent);
  const page = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  httpMock.expectOne('/api/products').flush([]);

  page.draftName.set('Bàn phím');
  page.create();
  page.create(); // Guard: createState đang loading.

  const requests = httpMock.match(request =>
    request.method === 'POST' &&
    request.url === '/api/products'
  );

  expect(requests.length).toBe(1);

  requests[0].flush({ id: 'P01', name: 'Bàn phím' });
  httpMock.expectOne('/api/products').flush([
    { id: 'P01', name: 'Bàn phím' }
  ]);

  fixture.destroy();
  httpMock.verify();
});
```

Nếu code dùng `exhaustMap` cho submit, test tương đương phải kiểm trigger thứ hai **bị bỏ qua khi inner chưa complete**, và state loading chỉ được set cho request được chấp nhận.

### 16.4. Test refresh lỗi không xóa lỗi của create/delete

```ts
it('lỗi GET refresh nằm riêng ở loadState', () => {
  const fixture = TestBed.createComponent(ProductActionsComponent);
  const page = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  httpMock.expectOne('/api/products').flush([]);

  page.draftName.set('Chuột');
  page.create();

  httpMock.expectOne(request =>
    request.method === 'POST' &&
    request.url === '/api/products'
  ).flush({ id: 'P02', name: 'Chuột' });

  httpMock.expectOne('/api/products').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(page.createState().phase).toBe('success');
  expect(page.loadState().phase).toBe('error');
  expect(page.createError()).toBeNull();
  expect(page.loadError()).toContain('503');

  fixture.destroy();
  httpMock.verify();
});
```

Ứng dụng có thể hiện cả hai thông điệp “Đã tạo thành công” và “Lỗi cập nhật danh sách”. Đó không phải mâu thuẫn: chúng mô tả **hai operation khác nhau**.

### 16.5. Kiểm thử hủy request cũ khi refresh nhanh

```ts
it('GET refresh mới thay request GET cũ', () => {
  const fixture = TestBed.createComponent(ProductActionsComponent);
  const page = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  const initial = httpMock.expectOne('/api/products');
  page.reload();

  expect(initial.cancelled).toBeTrue();
  expect(page.loadState().phase).toBe('loading');

  const latest = httpMock.expectOne('/api/products');
  latest.flush([{ id: 'P03', name: 'Màn hình' }]);

  expect(page.products()[0].id).toBe('P03');
  expect(page.loadState().phase).toBe('success');

  fixture.destroy();
  httpMock.verify();
});
```

Các test HTTP ở đây xác nhận lifecycle phía **client**; thuộc tính `cancelled` không chứng minh backend đã dừng xử lý request thực tế.

### 16.6. Các nhánh biên khác cần test

| Ca thử | Mong đợi |
|---|---|
| GET lỗi khi DELETE một ID đang pending | `loadState=error`; DELETE ID đó vẫn loading |
| POST validation lỗi 422 | `createState` hoặc form field errors; không gắn sang `loadState` |
| DELETE P01 lỗi, retry P01 | Chỉ `deleteById['P01']` chuyển lại loading |
| DELETE P01 đang chạy, bấm lại P01 | Không tạo DELETE trùng khi policy cấm |
| DELETE P01 đang chạy, DELETE P02 | Hai request độc lập được phép nếu domain cho phép |
| Component destroy khi HTTP đang pending | Subscription được dọn, Signal UI không còn là owner |
| Load query/route A rồi B | Kết quả A không ghi đè B |
| GET refresh lỗi nhưng có dữ liệu cũ | Data còn hiển thị với banner lỗi phù hợp |
| HTTP request đã thành công nhưng GET refresh sau đó lỗi | Giữ success của operation write, chỉ báo lỗi read |
| Logout/chuyển tenant | Reset/cache invalidation đúng phạm vi, không hiện dữ liệu người trước |

**Test DOM** cũng hữu ích: assert spinner xóa chỉ xuất hiện ở hàng P01, lỗi tạo mới nằm cạnh form, nút refresh không bị disable chỉ vì DELETE P02. Khi component dùng Signals trong OnPush template, Angular theo dõi các Signal đã đọc để đánh dấu view cần kiểm tra.

## 17. Khi nào một state đơn là đủ, và khi nào cần tách hơn nữa?

Không nên biến mọi click thành một cấu trúc state 10 field. Chọn mức chi tiết dựa trên concurrency và UX:

### Trường hợp A — Một nút độc lập

Một nút “Đồng bộ ngay” không chạy đồng thời với chính nó, không ảnh hưởng nút khác. Có thể dùng:

```ts
const syncState = signal<OperationState>({ phase: 'idle' });
```

Một state là đủ. Nếu chỉ cần spinner và không cần success/error, một boolean cục bộ có thể đủ, miễn **không dùng chung cho thao tác khác**.

### Trường hợp B — Hai thao tác độc lập

Ví dụ `load` và `save`: cần `loadState` và `saveState` riêng. UI có thể đồng thời đang tải dữ liệu và đang lưu chỉnh sửa.

### Trường hợp C — Một thao tác lặp theo nhiều ID

Ví dụ DELETE/LIKE/UPLOAD theo item ID: dùng `stateById`. Không nhất thiết tạo `signal` riêng cho hàng nghìn item; Map keyed theo phạm vi component/facade dễ kiểm soát hơn.

### Trường hợp D — Nhiều lượt cùng một ID có thể chồng lấn

Thêm `requestId` hoặc policy concurrency. Không để response lượt cũ ghi state của lượt mới.

### Trường hợp E — Nhiều route/component dùng chung một job

Cân nhắc một **service owner** hoặc **NgRx Store/Effect** quản lý state theo key và vòng đời lâu hơn một component. Không để component destroy làm mất thông tin job backend vẫn đang chạy.

### Trường hợp F — Server state có cache và nhiều subscriber

Có thể cần một query/cache layer, `shareReplay` có vòng đời phù hợp hoặc NgRx entities. Nhưng **operation UI state** vẫn phải giải thích hành động cụ thể đang chờ/lỗi. Đừng thêm nhiều nguồn sự thật mà thiếu chính sách invalidation.

## 18. Các bẫy và hướng sửa

| Bẫy | Hệ quả | Cách sửa |
|---|---|---|
| Một `isLoading` cho GET, POST, DELETE | Request hoàn tất sớm tắt spinner của request còn chạy | State theo operation |
| Một `error` string cho mọi thao tác | Lỗi ở nút này ghi đè lỗi nút khác | Error thuộc operation/key |
| Chỉ có một `deleteLoading` cho mọi hàng | Xóa P01 khóa cả P02 | `deleteById['P01']`, `deleteById['P02']` |
| Khi retry POST, xóa luôn GET error | Mất lỗi không liên quan | Chỉ reset `createState` |
| Dùng `finalize` để set success | Error và unsubscribe cũng thành công giả | Chỉ set success từ response hợp lệ |
| Dùng `finalize` chung không có request ownership | Request cũ có thể tắt loading của request mới | `switchMap`/generation guard |
| POST và GET refresh dùng cùng loading | Không phân biệt lệnh ghi thành công nhưng reload thất bại | State write và read riêng |
| Cập nhật object/Map Signal tại chỗ | Angular có thể không nhận identity mới | Update bất biến |
| Dùng `switchMap` cho mọi POST quan trọng | Client bỏ theo dõi lệnh cũ nhưng backend có thể vẫn ghi | Chọn concurrency theo domain, idempotency |
| Dùng `exhaustMap` toàn cục cho mọi delete | P01 đang xóa làm P02 bị bỏ | Concurrency theo ID |
| Không có request ID khi nhiều callback độc lập | Kết quả cũ ghi đè state mới | Guard generation/requestId |
| Chỉ dựa vào spinner để đo có request thực | UI có thể hiển thị sai do state race | Test số HTTP request và state độc lập |
| Không dọn state keyed khi route/item bị bỏ | Map giữ dữ liệu lỗi cũ và tăng bộ nhớ | Cleanup theo owner/route |
| Dùng global Store cho mọi hover/click loading | State thừa và nhiều action không cần thiết | Giữ local state khi scope nhỏ |
| Dùng local Signal cho job phải sống sau khi component mất | Mất owner của tác vụ quan trọng | Dời owner sang service/Store/backend |
| Cho người dùng thấy lỗi backend thô | Rò thông tin hoặc thông báo khó hiểu | Ánh xạ lỗi an toàn, phù hợp thao tác |

## 19. Bài tập tự thực hành

### Bài A — Phân tích race condition

Một màn hình có `isLoading` dùng chung. GET danh sách bắt đầu ở `t=0` và kết thúc `t=8`. DELETE P01 bắt đầu ở `t=2` và hoàn tất `t=4`.

1. Ở `t=4` có nên set `isLoading=false` không?
2. State tối thiểu nên tách thế nào?
3. Nút Xóa P02 có cần disable vì P01 đang xóa không?

<details>
<summary>Đáp án bài A</summary>

1. **Không**, vì GET vẫn đang chạy tới `t=8`; gán `false` sẽ báo sai “không còn công việc nào”.
2. Tách ít nhất `loadState` và `deleteById['P01']`. Một cờ `anyBusy` nếu thật sự cần thì là `computed` từ các trạng thái nguồn.
3. Không bắt buộc. Nếu xóa hai sản phẩm độc lập được phép chạy đồng thời, P02 vẫn có thể được xóa; cần guard theo ID để không xóa lặp **cùng P01**.

</details>

### Bài B — Hai lỗi khác nhau

GET danh sách thất bại với HTTP 503. Người dùng thử tạo sản phẩm, POST thành công; sau đó GET refresh cũng bị 503.

1. Trạng thái nào là success?
2. Trạng thái nào là error?
3. Vì sao không nên hiển thị “Tạo sản phẩm thất bại”?
4. Retry GET có nên xóa thông báo lỗi DELETE P01 nếu DELETE cũng đang lỗi?

<details>
<summary>Đáp án bài B</summary>

1. `createState = success` vì POST đã được server xác nhận thành công.
2. `loadState = error` vì GET/refresh thất bại.
3. Thành công của POST và lỗi GET là **hai thao tác độc lập**; câu “Tạo thất bại” sẽ sai nghiệp vụ.
4. **Không**. Retry GET chỉ chuyển `loadState` về loading; lỗi DELETE P01 vẫn thuộc phạm vi P01 trừ khi có hành động reset riêng.

</details>

### Bài C — Chọn operator theo operation

Có ba luồng: `search(query)` chỉ cần kết quả mới nhất; `submitOrder()` không được submit hai lần trong lúc một lượt đang chạy; `deleteProduct(id)` cho phép nhiều ID khác nhau xóa song song nhưng cùng ID chỉ một request.

Hãy chọn chính sách concurrency và giải thích vì sao một `exhaustMap` duy nhất cho mọi DELETE là không phù hợp.

<details>
<summary>Đáp án bài C</summary>

- Search: `switchMap` để request query mới thay subscription query cũ.
- Submit: `exhaustMap` hoặc disable + guard để bỏ submit trùng trong lúc bận; lệnh quan trọng vẫn cần idempotency backend.
- DELETE theo ID: concurrency **theo key**; P01 và P02 độc lập, guard ngăn DELETE P01 trùng. `exhaustMap` toàn cục bỏ cả P02 khi P01 bận, thường sai nếu các ID không phụ thuộc nhau.
- State cũng cần `searchState`, `submitState` và `deleteById`; không dùng chung một `error` string.

</details>

### Bài D — Viết test cho state theo ID

Cho `deleteById` với dữ liệu ban đầu:

```ts
{
  P01: { phase: 'loading' },
  P02: { phase: 'loading' }
}
```

Backend DELETE P01 trả 500, P02 trả 204. Hãy viết các assertion cuối quan trọng và nêu thêm một test khác liên quan đến request trùng.

<details>
<summary>Đáp án bài D</summary>

Các assertion chính:

```ts
expect(deleteById()['P01']?.phase).toBe('error');
expect(deleteById()['P02']?.phase).toBe('success');

expect(deleteIsLoading('P01')).toBeFalse();
expect(deleteIsLoading('P02')).toBeFalse();

expect(deleteError('P01')).not.toBeNull();
expect(deleteError('P02')).toBeNull();
```

Thêm test: gọi `delete('P01')` hai lần khi request đầu chưa trả; `HttpTestingController` chỉ thấy **một DELETE /api/products/P01** nếu chính sách là không gửi trùng cùng ID. Đồng thời gọi `delete('P02')` vẫn được nếu hai ID độc lập.

</details>

## 20. Checklist trước khi hoàn thiện operation state

- [ ] Có những **operation độc lập** nào trên màn hình? `load`, `save`, `delete`, `export` hay `upload`?
- [ ] Mỗi operation có `loading` và `error` riêng theo nhu cầu UX không?
- [ ] Operation lặp theo nhiều item đã dùng state **theo ID/key** chưa?
- [ ] Cùng một ID có thể có **nhiều request instance** chồng lấn không? Đã có policy/`requestId` chưa?
- [ ] `success` xuất phát từ response nghiệp vụ hợp lệ, không từ `finalize`?
- [ ] `error` có phân biệt transport, validation, permission, conflict và business failure?
- [ ] Retry thao tác A có tránh xóa error của thao tác B?
- [ ] UI disable **đúng nút/hàng** thay vì khóa toàn trang không cần thiết?
- [ ] Các cờ tổng hợp `anyBusy`/`anyWritePending` được **computed** từ state nguồn?
- [ ] Không mutate object/Map Signal tại chỗ và không giữ hai bản state mâu thuẫn?
- [ ] `switchMap`, `exhaustMap`, `concatMap`, `mergeMap` được chọn theo **ngữ nghĩa từng operation**?
- [ ] HTTP lỗi có `catchError` ở đúng nơi để outer event stream còn hoạt động?
- [ ] Khi request cũ bị unsubscribe, nó không còn được phép tắt spinner/ghi kết quả của request mới?
- [ ] Có hiểu unsubscribe ở client không tự chứng minh backend đã rollback?
- [ ] Subscription thuộc component được dọn bằng `takeUntilDestroyed`, `AsyncPipe` hoặc `toSignal`?
- [ ] State local có thực sự nên sống cùng component hay phải đưa owner lên service/NgRx?
- [ ] Có dọn keyed state khi item/route/tenant bị thay và không còn người quan sát?
- [ ] Có test **hai request đồng thời**, error độc lập, submit trùng, response đến muộn và destroy?
- [ ] Thông báo UI có nêu rõ **thao tác nào thất bại** và cách retry đúng thao tác đó?

**Ghi nhớ:** `loading` và `error` không phải thuộc tính chung của mọi API trong màn hình. Hãy giữ **state riêng cho từng thao tác**, mở rộng thành **state theo key** khi có nhiều thực thể, và dùng **request ID hoặc toán tử concurrency** khi nhiều lượt của cùng thao tác có thể cạnh tranh. Angular Signals lưu trạng thái cục bộ, `computed` suy ra cờ tổng quan, RxJS/HttpClient quản lý công việc bất đồng bộ và lifecycle; NgRx chỉ cần thiết khi trạng thái hoặc tác vụ có owner vượt ra ngoài component. UI đúng phải trả lời được: **việc gì đang chạy, lỗi thuộc việc nào và người dùng nên thử lại ở đâu**.

---

### Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, cập nhật bất biến và OnPush.
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed): dọn subscription theo `DestroyRef`.
- [Angular — HTTP client](https://angular.dev/guide/http): request Observable, xử lý dữ liệu từ server.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `exhaustMap`, `catchError` và `finalize`.
- [NgRx — Store và Effects](https://ngrx.io/guide/store): phân tách state, actions, reducers, selectors và Effects.
