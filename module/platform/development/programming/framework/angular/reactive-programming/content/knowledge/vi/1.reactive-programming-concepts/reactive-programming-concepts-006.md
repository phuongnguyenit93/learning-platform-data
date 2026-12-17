# Thiết kế luồng dữ liệu một chiều và điểm cập nhật trạng thái

Trong Angular, lập trình phản ứng giúp giao diện thay đổi theo dữ liệu và sự kiện mà không cần ra lệnh cập nhật từng phần tử DOM. Tuy nhiên, ứng dụng vẫn dễ trở nên khó kiểm soát nếu nhiều component, subscription và callback cùng sửa một trạng thái. Cách thiết kế bền vững là **xác định nguồn dữ liệu gốc, cho sự kiện đi theo một chiều, quy định rõ nơi được phép cập nhật trạng thái và suy ra phần còn lại từ trạng thái đó**.

Bài này thuộc chương **Tư duy phản ứng** của học phần **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện với Angular Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **sự kiện**, **trạng thái nguồn**, **giá trị dẫn xuất** và **tác vụ bất đồng bộ**.
2. Vẽ được đường đi một chiều từ ý định người dùng đến trạng thái và giao diện.
3. Chọn đúng điểm cập nhật trạng thái bằng Signals, service hoặc NgRx Store.
4. Xử lý phản hồi HTTP đến không đúng thứ tự, trạng thái tải/lỗi và vòng đời subscription.
5. Viết kiểm thử cho các chuyển đổi trạng thái quan trọng.

## 1. Luồng dữ liệu một chiều là gì?

Giả sử màn hình tìm kiếm khóa học có ô nhập từ khóa, danh sách kết quả, trạng thái đang tải và thông báo lỗi. Khi người dùng gõ từ khóa, ta có thể mô tả luồng như sau:

~~~mermaid
flowchart LR
    A["Người dùng / sự kiện ngoài"] --> B["Điểm nhận sự kiện"]
    B --> C["Cập nhật trạng thái nguồn"]
    C --> D["Trạng thái hiện tại"]
    D --> E["computed / selector / template"]
    B --> F["Luồng bất đồng bộ: HTTP, timer..."]
    F --> G["Kết quả thành công / lỗi"]
    G --> H["Điểm cập nhật được chỉ định"]
    H --> D
~~~

Mũi tên chỉ **hướng phụ thuộc và thay đổi**. Giao diện đọc trạng thái để hiển thị; tương tác trên giao diện tạo sự kiện mới. Một lần hiển thị không tự ý sửa ngược dữ liệu mà nó đang đọc.

Ví dụ với một lượt tìm kiếm:

1. Người dùng nhập “signals” → xuất hiện sự kiện đổi từ khóa.
2. Điểm xử lý sự kiện cập nhật từ khóa từ rỗng thành “signals”.
3. Luồng tìm kiếm quan sát từ khóa mới, đặt trạng thái “đang tải” và gửi yêu cầu HTTP.
4. Khi nhận kết quả hợp lệ, luồng phát trạng thái “thành công” cùng danh sách khóa học.
5. Template đọc trạng thái mới, hiển thị kết quả. Tổng số khóa học có thể được tính trực tiếp từ danh sách thay vì lưu thêm một bản sao riêng.

**Một chiều không có nghĩa là ứng dụng không có phản hồi:** người dùng vẫn có thể thao tác tiếp. Nó có nghĩa là mỗi vòng tương tác mới bắt đầu bằng **một sự kiện tường minh**, rồi đi qua những điểm cập nhật đã biết, tránh vòng lặp cập nhật giữa các thành phần.

### Bốn khái niệm không nên trộn lẫn

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| Sự kiện/ý định | Người dùng nhập từ khóa, bấm chọn khóa học | Mô tả **điều vừa xảy ra** hoặc điều cần làm |
| Trạng thái nguồn | Từ khóa hiện tại, ID đang chọn | Giá trị có quyền thay đổi tại một vị trí xác định |
| Giá trị dẫn xuất | Số khóa học được chọn, nhãn hiển thị | Tính lại từ trạng thái nguồn; không cần cơ chế ghi riêng |
| Tác vụ bất đồng bộ | Gọi API, đọc router, nhận WebSocket | Quan sát sự kiện/trạng thái và phát **kết quả** về luồng |

Chẳng hạn, nếu đã có danh sách khóa học được chọn, việc lưu thêm biến số lượng rồi cập nhật cả hai bằng tay tạo ra nguy cơ **hai giá trị không khớp**. Số lượng nên là giá trị dẫn xuất.

## 2. Tìm đúng điểm cập nhật trạng thái

Trước khi viết code, hãy trả lời ba câu hỏi cho mỗi dữ liệu: **Ai sở hữu? Ai được phép thay đổi? Ai chỉ đọc?**

| Dữ liệu | Nguồn sự thật | Điểm cập nhật | Nơi đọc/suy ra |
| --- | --- | --- | --- |
| Từ khóa trong một màn hình | Signal của component hoặc feature | Handler của sự kiện nhập | Luồng tìm kiếm và template |
| Tập ID được chọn trong component | Signal lưu tập ID | Hàm `toggleSelection` | `computed` tính số mục chọn |
| Kết quả từ API | Một trạng thái bất đồng bộ của feature | Phản hồi của luồng HTTP hoặc action thành công/lỗi | Template, selector |
| Giỏ hàng dùng chung nhiều màn hình | Service/store dùng chung | Method có chủ đích hoặc reducer | Các component liên quan |
| Dữ liệu chỉ định từ server | Phản hồi API | Điểm tiếp nhận dữ liệu đã chuẩn hóa | Những nơi tiêu thụ dữ liệu |

Những nguyên tắc quan trọng:

- **Một nguồn sự thật cho mỗi thông tin:** tránh cùng lưu “từ khóa hiện tại” ở nhiều nơi rồi phải đồng bộ hai chiều.
- **Quyền ghi hẹp, quyền đọc rộng:** expose trạng thái chỉ đọc ra ngoài; đưa các thay đổi qua method hoặc action được đặt tên theo nghiệp vụ.
- **Không ghi giá trị dẫn xuất:** ưu tiên `computed` với Signals hoặc selector với NgRx. Với RxJS, ưu tiên `map` và các operator biến đổi.
- **Chuyển đổi trạng thái rõ ràng:** trạng thái tải, thành công, không có dữ liệu và lỗi cần được mô hình hóa để UI không phải đoán từ nhiều boolean.
- **Giữ bất biến khi cập nhật object/array/set:** tạo tham chiếu mới để biểu diễn thay đổi và tránh việc đột biến một giá trị đang được các nơi khác đọc.

### Ví dụ Signals: một điểm ghi, nhiều nơi đọc

~~~typescript
import { computed, signal } from '@angular/core';

export class SelectionState {
  // Chỉ phương thức của lớp này cập nhật tập ID.
  private readonly _selectedIds = signal<ReadonlySet<number>>(new Set());

  // Bên ngoài chỉ nhận Signal để đọc, không gọi set/update được.
  readonly selectedIds = this._selectedIds.asReadonly();
  readonly selectedCount = computed(() => this._selectedIds().size);

  toggleSelection(id: number): void {
    this._selectedIds.update(current => {
      const next = new Set(current); // không sửa trực tiếp current
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }
}
~~~

Ở đây, `toggleSelection` là **điểm ghi duy nhất** cho tập lựa chọn. `selectedCount` tự tính lại khi tập ID thay đổi; template chỉ cần đọc `selectedIds()` hoặc `selectedCount()`. `asReadonly()` ngăn người gọi bên ngoài dùng `set/update`, nhưng không làm object/set bên trong tự trở thành bất biến sâu; vì vậy vẫn phải tránh sửa trực tiếp giá trị trả về.

## 3. Một luồng tìm kiếm Angular: Signals kết hợp RxJS

Signals phù hợp để biểu diễn dữ liệu đồng bộ mà template đọc. RxJS phù hợp để mô tả chuỗi sự kiện theo thời gian: đợi nhập xong, hủy yêu cầu cũ, gọi HTTP và đổi lỗi thành một giá trị có thể hiển thị.

Ví dụ dưới đây có một nguồn từ khóa `query` và một nguồn trạng thái tìm kiếm `searchState`. Component **không** tự giữ thêm `results`, `isLoading`, `hasError` dưới dạng ba biến có thể ghi độc lập.

### Định nghĩa dữ liệu và API

~~~typescript
import { inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';

export interface Course {
  id: number;
  title: string;
}

export type SearchState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; items: Course[] }
  | { status: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  search(query: string) {
    return this.http.get<Course[]>('/api/courses', {
      params: { q: query }
    });
  }
}
~~~

Đường dẫn API chỉ để minh họa; ứng dụng thực tế cần cấu hình `provideHttpClient()` và dùng endpoint phù hợp. Dùng kiểu hợp `SearchState` giúp mỗi trạng thái chỉ chứa dữ liệu đúng với nó: `items` xuất hiện khi thành công, `message` xuất hiện khi lỗi.

### Component tạo luồng và đọc trạng thái

~~~typescript
import {
  ChangeDetectionStrategy, Component, inject, signal
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged, map, of,
  switchMap, timer
} from 'rxjs';
import { CourseApi, SearchState } from './course-api';

@Component({
  selector: 'app-course-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="keyword">Tìm khóa học</label>
    <input id="keyword" [value]="query()" (input)="onInput($event)" />

    @let state = searchState();
    @switch (state.status) {
      @case ('idle') {
        <p>Nhập từ khóa để tìm khóa học.</p>
      }
      @case ('loading') {
        <p role="status">Đang tìm kiếm...</p>
      }
      @case ('error') {
        <p role="alert">{{ state.message }}</p>
      }
      @case ('success') {
        <ul>
          @for (course of state.items; track course.id) {
            <li>{{ course.title }}</li>
          } @empty {
            <li>Không tìm thấy khóa học phù hợp.</li>
          }
        </ul>
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly api = inject(CourseApi);
  readonly query = signal('');

  readonly searchState = toSignal(
    toObservable(this.query).pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(keyword => {
        if (!keyword) {
          return of<SearchState>({ status: 'idle' });
        }

        // Mỗi từ khóa mới hủy toàn bộ nhánh xử lý từ khóa trước.
        return concat(
          of<SearchState>({ status: 'loading' }),
          timer(300).pipe(
            switchMap(() => this.api.search(keyword)),
            map((items): SearchState => ({ status: 'success', items })),
            catchError(() =>
              of<SearchState>({
                status: 'error',
                message: 'Không thể tải kết quả. Hãy thử lại.'
              })
            )
          )
        );
      })
    ),
    { initialValue: { status: 'idle' } as SearchState }
  );

  onInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.query.set(value);
  }
}
~~~

**Đọc luồng từ trên xuống:**

1. `onInput` nhận sự kiện DOM và chỉ thay đổi `query`.
2. `toObservable(this.query)` đưa thay đổi của Signal vào luồng RxJS. `trim` và `distinctUntilChanged` loại các thay đổi từ khóa không có ý nghĩa cho tìm kiếm.
3. `switchMap` ngoài cùng quản lý **một nhánh tìm kiếm đang hoạt động**. Khi từ khóa mới được phát, nhánh trước bị unsubscribe; nhờ đặt `timer(300)` bên trong nhánh này, cả thời gian chờ và HTTP cũ đều bị hủy theo.
4. Nhánh mới phát `loading`, sau đó chờ 300 ms trước khi gửi yêu cầu. Phản hồi được đổi thành `success`; lỗi được đổi thành `error` ngay trong nhánh để luồng từ khóa vẫn sống cho lần tìm tiếp theo.
5. `toSignal` biến luồng kết quả thành một Signal chỉ đọc cho template. Component không phải tự `subscribe` rồi gọi nhiều lệnh `set` để giữ dữ liệu, trạng thái tải và lỗi đồng bộ.

Lưu ý: `toObservable` quan sát các giá trị ổn định của Signal theo cơ chế scheduling của Angular; nếu nhiều lệnh `set` xảy ra liên tục trong cùng một chu kỳ đồng bộ, không nên mặc định mọi giá trị trung gian đều thành một emission. Với tương tác gõ phím bình thường, mỗi sự kiện được xử lý qua luồng. Việc unsubscribe một yêu cầu `HttpClient` giúp ngừng quan sát/hủy yêu cầu ở phía client; không thể bảo đảm tác vụ ở server chưa thực thi.

### Vì sao không lưu ba boolean?

Hãy xét cách lưu riêng `loading`, `error`, `results`. Nếu một callback đặt `loading = false` nhưng quên xóa lỗi cũ, giao diện có thể đồng thời hiển thị lỗi và kết quả mới. Với kiểu hợp ở trên, tại một thời điểm màn hình nhận **một trạng thái hợp lệ**. `success` với mảng rỗng khác với `idle`: tình huống đầu là “đã tìm nhưng không có kết quả”, tình huống sau là “chưa tìm”.

## 4. Hủy yêu cầu cũ và chọn chiến lược cho luồng sự kiện

Các toán tử gộp luồng trong RxJS thể hiện **chính sách xử lý nhiều sự kiện đến gần nhau**. Chọn sai toán tử có thể tạo bug dù cấu trúc dữ liệu một chiều đã đúng.

| Toán tử | Khi sự kiện mới đến | Trường hợp phù hợp |
| --- | --- | --- |
| `switchMap` | Ngừng đăng ký nhánh cũ, chuyển sang nhánh mới | Tìm kiếm, lọc dữ liệu, thay đổi trang mà chỉ cần kết quả mới nhất |
| `concatMap` | Xếp hàng; xử lý nhánh sau khi nhánh trước hoàn tất | Lưu các thao tác cần giữ thứ tự |
| `exhaustMap` | Bỏ qua sự kiện mới khi nhánh hiện tại chưa xong | Ngăn gửi trùng một thao tác đăng nhập/thanh toán đang xử lý |
| `mergeMap` | Cho phép nhiều nhánh chạy đồng thời | Các yêu cầu độc lập, không có ràng buộc thứ tự hiển thị |

Ví dụ người dùng gõ lần lượt “ang”, “angular”, “angular signals”. Nếu cả ba HTTP cùng được gửi và dùng `mergeMap`, phản hồi của “ang” có thể đến sau cùng rồi ghi đè kết quả mới. Với `switchMap`, khi nhánh “angular signals” bắt đầu, kết quả của các nhánh cũ không còn được đưa vào trạng thái tìm kiếm.

**Không áp dụng máy móc `switchMap` cho ghi dữ liệu.** Với thao tác ghi quan trọng, hủy subscription không đồng nghĩa server hoàn tác. Cần xác định nghiệp vụ cho phép thay thế, xếp hàng hay chặn yêu cầu trùng trước khi chọn toán tử. Nếu dữ liệu vẫn có thể đến từ nhiều nguồn ngoài luồng này (ví dụ WebSocket), phải có thêm cơ chế nhận diện phiên/yêu cầu, đối chiếu version hoặc quy tắc xử lý xung đột.

## 5. Khi nào dùng component Signal, service hay NgRx?

Nguyên lý một chiều giữ nguyên, nhưng vị trí lưu và đổi trạng thái phụ thuộc phạm vi chia sẻ và độ phức tạp.

| Mức độ | Điểm cập nhật khuyến nghị | Khi phù hợp |
| --- | --- | --- |
| Trạng thái giao diện cục bộ | Handler + `signal.set/update` trong component | Ô nhập, tab mở, vùng chọn trong một màn hình |
| Trạng thái của một feature | Service/facade đóng gói writable Signal hoặc Observable | Nhiều component cùng đọc/ghi một tập dữ liệu |
| Trạng thái ứng dụng có nhiều nghiệp vụ | NgRx actions → reducers → Store | Cần lịch sử action, chuyển đổi dễ kiểm thử, hiệu ứng bất đồng bộ có tổ chức |

Với service dùng Signals, chỉ service sở hữu writable Signal; bên ngoài được expose phiên bản `asReadonly()` và gọi method như `addItem(item)`, `removeItem(id)`. Với NgRx, UI phát action; **reducer** quyết định trạng thái mới dựa trên trạng thái cũ và action, còn **effect** thực hiện việc bất đồng bộ rồi phát action kết quả.

~~~mermaid
flowchart LR
    UI["Component"] -->|"dispatch action"| A["Actions"]
    A --> R["Reducer"]
    R --> S["NgRx Store"]
    S -->|"selector"| V["Component / UI"]
    A --> FX["Effect"]
    FX --> API["HTTP / nguồn ngoài"]
    API --> FX
    FX -->|"success / failure action"| A
~~~

### Minh họa điểm ghi trong NgRx

Đoạn sau là **phương án thay thế** cho luồng Signal/RxJS ở mục 3 nếu feature dùng NgRx; không cần dùng đồng thời cả hai kiểu lưu trạng thái cho cùng một kết quả.

~~~typescript
import { createAction, createReducer, on, props } from '@ngrx/store';
import { Course } from './course-api';

export const searchRequested = createAction(
  '[Courses] Search Requested', props<{ query: string }>()
);
export const searchSucceeded = createAction(
  '[Courses] Search Succeeded', props<{ items: Course[] }>()
);
export const searchFailed = createAction(
  '[Courses] Search Failed', props<{ message: string }>()
);

interface CourseState {
  query: string;
  status: 'idle' | 'loading' | 'success' | 'error';
  items: Course[];
  error: string | null;
}

export const initialState: CourseState = {
  query: '', status: 'idle', items: [], error: null
};

export const coursesReducer = createReducer(
  initialState,
  on(searchRequested, (state, { query }): CourseState => ({
    ...state,
    query,
    status: query.trim() ? 'loading' : 'idle',
    items: [],
    error: null
  })),
  on(searchSucceeded, (state, { items }): CourseState => ({
    ...state, status: 'success', items, error: null
  })),
  on(searchFailed, (state, { message }): CourseState => ({
    ...state, status: 'error', items: [], error: message
  }))
);
~~~

Reducer là hàm đồng bộ, thuần: nhận `state` và `action`, trả **state mới**, không gọi HTTP hoặc sửa object cũ. Luồng HTTP được đặt trong effect:

~~~typescript
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, EMPTY, map, of, switchMap, timer } from 'rxjs';
import { CourseApi } from './course-api';
import {
  searchFailed, searchRequested, searchSucceeded
} from './courses.actions';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CourseApi);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(({ query }) => {
      const keyword = query.trim();
      if (!keyword) return EMPTY; // reducer đã trở về idle

      return timer(300).pipe(
        switchMap(() => this.api.search(keyword)),
        map(items => searchSucceeded({ items })),
        catchError(() =>
          of(searchFailed({ message: 'Không thể tải kết quả.' }))
        )
      );
    })
  ));
}
~~~

Component NgRx dispatch `searchRequested({ query })` khi người dùng nhập; selector chọn state để vẽ UI. Cấu hình ứng dụng phải đăng ký reducer/effect tương ứng. Cần dùng **một luồng hành động nhất quán**: nếu effect này xử lý tìm kiếm, đừng tạo thêm subscription thứ hai trong component cũng ghi kết quả vào Store.

## 6. Ranh giới của side effect và vòng đời subscription

Không phải mọi việc đều là phép tính thuần. HTTP, local storage, router navigation, analytics và giao tiếp với thư viện bên ngoài đều có side effect. Thiết kế rõ ràng thường tách:

- **Chuyển đổi thuần:** tính giá trị từ dữ liệu đầu vào bằng `computed`, `map`, selector hoặc reducer.
- **Tác vụ ngoài hệ thống trạng thái:** gọi API trong RxJS pipeline/NgRx effect, rồi biểu diễn kết quả thành giá trị hoặc action.
- **Tác động trình bày cần thiết:** như focus ô nhập hoặc tương tác API DOM đặc biệt; chỉ dùng Angular `effect` khi thật sự cần đồng bộ với hệ thống bên ngoài.

Không nên dùng `effect` chỉ để sao chép Signal A sang Signal B, rồi một `effect` khác lại ghi từ B về A. Cấu trúc đó khó xác định điểm ghi, dễ gây vòng lặp và trạng thái trung gian. Nếu B chỉ là hàm của A, hãy dùng `computed`.

Về tài nguyên, `toSignal` quản lý subscription theo vòng đời ngữ cảnh Angular tạo nó (mặc định). Nếu cần `subscribe` thủ công trong component, kết hợp `takeUntilDestroyed` để dọn đăng ký khi component bị hủy:

~~~typescript
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

listenToUpdates(source$: Observable<string>): void {
  source$
    .pipe(takeUntilDestroyed(this.destroyRef))
    .subscribe(value => this.applyExternalUpdate(value));
}
~~~

Đây là ví dụ cắt gọn: `Observable` và `applyExternalUpdate` phải được khai báo trong lớp sử dụng. Ưu tiên `async` pipe hoặc `toSignal` khi mục tiêu chỉ là đưa luồng tới template. Với stream sống lâu như WebSocket, quản lý vòng đời giúp tránh subscription tiếp tục chạy sau khi màn hình biến mất. Với yêu cầu HTTP đơn lẻ, Observable thường tự hoàn tất, nhưng hủy khi component không còn cần kết quả vẫn hữu ích.

## 7. Kiểm thử đường đi của trạng thái

Kiểm thử nên tập trung vào **đầu vào → trạng thái mong đợi**, không dựa vào chi tiết implementation như gọi bao nhiêu lần `set`.

| Tình huống | Hành động | Điều cần khẳng định |
| --- | --- | --- |
| Chưa nhập | Mở màn hình | `idle`; không gửi request khi từ khóa rỗng |
| Bắt đầu tìm | Nhập “angular” | `loading`; UI không hiển thị lỗi cũ |
| Thành công | API trả hai khóa học | `success` và đúng hai phần tử |
| Không có dữ liệu | API trả mảng rỗng | Vẫn `success`, hiển thị thông báo rỗng |
| Lỗi mạng | API phát lỗi | `error`; lần nhập sau vẫn có thể tìm tiếp |
| Phản hồi đến sai thứ tự | Nhập “ang”, rồi “angular”; request cũ hoàn tất muộn | Chỉ kết quả của từ khóa mới được hiển thị |
| Hủy component | Rời màn hình khi stream đang chạy | Không còn xử lý subscription thuộc vòng đời component |

Với NgRx, reducer có thể kiểm thử trực tiếp vì không phụ thuộc Angular DOM hay HTTP:

~~~typescript
import {
  coursesReducer, initialState, searchRequested, searchSucceeded
} from './courses.state';

describe('coursesReducer', () => {
  it('đặt loading và xóa dữ liệu cũ khi bắt đầu tìm', () => {
    const previous = {
      ...initialState,
      status: 'error' as const,
      error: 'Lỗi cũ'
    };

    const next = coursesReducer(
      previous,
      searchRequested({ query: 'signals' })
    );

    expect(next.status).toBe('loading');
    expect(next.error).toBeNull();
    expect(next.query).toBe('signals');
    expect(next.items).toEqual([]);
    expect(previous.error).toBe('Lỗi cũ'); // không đột biến state cũ
  });

  it('đưa dữ liệu vào state khi tìm thành công', () => {
    const loading = coursesReducer(
      initialState, searchRequested({ query: 'angular' })
    );
    const result = coursesReducer(
      loading,
      searchSucceeded({ items: [{ id: 1, title: 'Angular' }] })
    );

    expect(result.status).toBe('success');
    expect(result.items.map(item => item.id)).toEqual([1]);
  });
});
~~~

Để kiểm tra tính đúng đắn của `switchMap`, có thể dùng RxJS `TestScheduler`/marble test hoặc nguồn HTTP giả điều khiển được thời gian. Bài kiểm thử cần phát từ khóa A, sau đó B, cố cho phản hồi A đến muộn và khẳng định luồng không phát `success` từ A sau khi B đã trở thành từ khóa đang tìm. Đồng thời kiểm tra nhánh lỗi có `catchError` bên trong để một lỗi không làm chết luồng tìm kiếm tương lai.

## 8. Các lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Template, service và callback đều gọi `set` lên cùng một state | Không quy định quyền ghi | Giữ writable Signal ở một owner; lộ ra readonly và method có tên |
| Lưu cả danh sách và biến `count` rồi sửa bằng tay | Nhân đôi nguồn sự thật | Tính `count` từ danh sách bằng `computed`/selector |
| Kết quả tìm kiếm nhảy về từ khóa cũ | Yêu cầu cũ vẫn có quyền cập nhật | Dùng `switchMap` cho luồng chỉ cần kết quả mới nhất; bổ sung request ID/version nếu cần |
| Sau lỗi HTTP, nhập từ khóa mới không chạy | `catchError` đặt ngoài cùng khiến stream kết thúc | Bắt lỗi trong nhánh HTTP và phát trạng thái lỗi |
| Component bị hủy nhưng callback vẫn hoạt động | Subscription sống lâu không được dọn | Dùng `toSignal`, `async` pipe hoặc `takeUntilDestroyed` |
| Trạng thái mới bị sửa ngoài reducer | Thay đổi ngoài Store làm mất tính nhất quán | Dispatch action, xử lý trong reducer và effect |
| Dùng `effect` để ghi qua lại giữa các Signal | Vòng phụ thuộc và bản sao trạng thái | Dùng `computed` cho dữ liệu dẫn xuất; xác định đúng event boundary |

## 9. Bài tập tự kiểm tra

**Tình huống:** một màn hình quản lý khóa học có ô tìm kiếm, bộ lọc “chỉ khóa đang mở” và danh sách kết quả. Người dùng có thể đổi nhanh từ khóa và bộ lọc. Server trả dữ liệu bất đồng bộ. Hãy thiết kế:

1. Trạng thái nào là nguồn sự thật? Trạng thái nào nên là dẫn xuất?
2. Sự kiện nào được phép cập nhật từ khóa và bộ lọc? Đặt điểm ghi ở component, service hay Store?
3. Ghép hai đầu vào thế nào để mỗi lần thay đổi đều tạo một điều kiện tìm kiếm thống nhất?
4. Làm sao để phản hồi của điều kiện lọc cũ không ghi đè kết quả của điều kiện lọc mới?
5. Sẽ kiểm thử ít nhất ba chuyển đổi/trường hợp cạnh nào?

**Gợi ý tự đối chiếu:** từ khóa và giá trị bộ lọc là trạng thái nguồn; số kết quả là dẫn xuất từ trạng thái thành công. Có thể dùng `computed(() => ({ keyword: query().trim(), openOnly: openOnly() }))` để tạo điều kiện tìm kiếm, rồi chuyển sang Observable và `switchMap` cho request hiện hành. Đặt handler để ghi hai Signal, nhưng chỉ một pipeline chịu trách nhiệm chuyển điều kiện tìm kiếm thành `idle/loading/success/error`. Trong bài kiểm thử, bắt buộc có tình huống kết quả cũ về trễ và tình huống API lỗi rồi người dùng tìm lại.

## Tổng kết kiến thức

Thiết kế luồng dữ liệu một chiều bắt đầu từ câu hỏi **“đâu là trạng thái nguồn và ai được phép cập nhật?”**. Signals biểu diễn trạng thái đồng bộ và giá trị dẫn xuất; RxJS điều phối sự kiện bất đồng bộ, chọn chiến lược hủy/xếp hàng/chạy song song; NgRx đưa các thay đổi dùng chung vào action, reducer và effect. Khi các điểm ghi được định nghĩa rõ, giao diện chỉ việc đọc, bug do ghi đè hoặc trạng thái mâu thuẫn giảm đi và kiểm thử chuyển đổi trạng thái trở nên đơn giản hơn.
