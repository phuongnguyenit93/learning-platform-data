# Vẽ sơ đồ luồng từ sự kiện đến cập nhật giao diện

Khi giao diện Angular hiển thị dữ liệu sai hoặc cập nhật chậm, câu hỏi đầu tiên thường là: **sự kiện nào đã xảy ra, dữ liệu đã đi qua đâu và ai là nơi quyết định trạng thái mới?** Một sơ đồ luồng rõ ràng giúp trả lời câu hỏi đó trước khi đi sâu vào component, service hay thư viện quản lý trạng thái.

Bài học thuộc chương **Mô hình luồng dữ liệu**, trong module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Vì vậy, mục tiêu ở đây là **vẽ được đường đi của dữ liệu và tác động lên giao diện** theo từng cơ chế, không chỉ học cú pháp Mermaid.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các nút cần có trong sơ đồ: **event → xử lý → state → giá trị dẫn xuất → template → DOM**.
2. Thể hiện đúng điểm ghi trạng thái, vùng bất đồng bộ, nhánh lỗi, điều kiện hủy và thời điểm cập nhật giao diện.
3. Vẽ cả **flowchart**, **sequence diagram** và **state diagram** cho một tình huống Angular.
4. Đọc cùng một nghiệp vụ theo ba cách tổ chức: **component/Signals**, **RxJS pipeline** và **NgRx Store**.
5. Dùng sơ đồ để tìm lỗi ghi đè phản hồi cũ, trùng nguồn dữ liệu, vòng phụ thuộc và subscription không được dọn.

## 1. Một sơ đồ luồng cần nói rõ điều gì?

Ví dụ người dùng nhập từ khóa vào ô tìm khóa học. Có ba câu hỏi khác nhau:

- **Ai phát sinh sự kiện?** Ô input phát sự kiện; handler nhận giá trị người dùng nhập.
- **Ai quyết định dữ liệu hiện tại?** Signal, Observable biến đổi thành Signal hoặc Store giữ phiên bản trạng thái được giao diện đọc.
- **Khi nào giao diện phản ánh dữ liệu?** Template đọc trạng thái; Angular đánh dấu/chạy việc kiểm tra phù hợp rồi cập nhật phần DOM cần thay đổi. Việc ghi Signal và việc DOM hiển thị không nhất thiết xảy ra trong cùng một thời điểm tức thì.

Sơ đồ khái niệm tối thiểu:

~~~mermaid
flowchart LR
    E["Sự kiện người dùng / hệ thống"] --> H["Handler / Action"]
    H --> P["Quy tắc xử lý"]
    P --> W["Điểm cập nhật trạng thái"]
    W --> S[("State")]
    S --> D["Computed / Selector / Biến đổi"]
    D --> V["Template đọc"]
    V --> U["Angular cập nhật giao diện"]
~~~

**Luồng dữ liệu một chiều** nghĩa là mỗi đường thay đổi đi từ sự kiện qua một điểm xử lý đến trạng thái và giao diện. Nếu người dùng thao tác tiếp, đó là **sự kiện mới**, không phải template âm thầm sửa ngược lại trạng thái đang hiển thị.

### Quy ước ký hiệu dễ dùng

| Hình/đường trong sơ đồ | Ý nghĩa | Ví dụ Angular |
| --- | --- | --- |
| Hộp “Sự kiện” | Điều vừa xảy ra, có thể tạo lượt xử lý mới | DOM input, click, action, router event |
| Hộp “Xử lý” | Chuyển đổi, lọc hoặc quyết định | handler, RxJS operator, reducer |
| Hình trụ “State” | Nguồn dữ liệu hiện được chấp nhận | writable Signal, trạng thái Store, Signal từ toSignal |
| Hộp “Tác vụ ngoài” | Công việc có kết quả về sau hoặc hiệu ứng phụ | HTTP, WebSocket, storage |
| Hình thoi “Điều kiện?” | Rẽ nhánh có/không | Từ khóa rỗng? API thành công? |
| Mũi tên liền | Thông tin/sự kiện đi tới bước tiếp theo | action → reducer, response → trạng thái |
| Mũi tên nét đứt | Quan hệ đọc/phụ thuộc, khi cần phân biệt với lệnh ghi | state → computed, selector → template |

Các hình chỉ là **quy ước trình bày** của bài học, không phải sơ đồ thuật toán change detection nội bộ của Angular. Đặt **tên dữ liệu hoặc sự kiện lên mũi tên** giúp người đọc biết chính xác thứ gì đang được truyền.

## 2. Phương pháp vẽ sơ đồ trong sáu bước

Trước khi mở công cụ vẽ, viết một câu mô tả kết quả cần thấy trên màn hình, ví dụ: “Người dùng nhập từ khóa, ứng dụng hiển thị đang tải, rồi đưa ra kết quả mới nhất hoặc lỗi”.

**Bước 1 — Liệt kê điểm bắt đầu.** Tìm tất cả nguồn phát sự kiện: click, input, route change, HTTP response, timer, WebSocket, hành động từ component khác. Mỗi nguồn cần có tên cụ thể.

**Bước 2 — Phân biệt dữ liệu nguồn và dữ liệu suy ra.** Với màn hình tìm kiếm, từ khóa là state nguồn; trạng thái tìm kiếm là state mà UI nhận. Số phần tử trong danh sách là dữ liệu suy ra từ danh sách kết quả, không cần thêm một biến có quyền ghi độc lập.

**Bước 3 — Xác định chủ sở hữu và điểm ghi.** Điểm nào được phép thay đổi từ khóa? Điểm nào được phép tiếp nhận kết quả HTTP? Nếu nhiều callback cùng sửa một object, đánh dấu đó là vùng cần thiết kế lại.

**Bước 4 — Vẽ đường đồng bộ trước.** Đi từ sự kiện đến handler, đến state nguồn, đến giá trị dẫn xuất và template. Đường này không cần HTTP hoặc timer.

**Bước 5 — Bổ sung vùng bất đồng bộ.** Vẽ nhánh “chờ”, “gọi API”, “thành công”, “lỗi”, “hủy yêu cầu cũ” và kết quả cuối cùng được nhận vào state. Nếu tác vụ có thể hoàn tất sai thứ tự, sơ đồ phải ghi rõ **kết quả nào còn quyền cập nhật UI**.

**Bước 6 — Kiểm tra mọi đường kết thúc.** Mỗi sự kiện có đường tới kết quả quan sát được hoặc lý do bị bỏ qua/hủy. Mọi nhánh thành công/lỗi đều dẫn về một trạng thái hợp lệ, không bỏ lại UI ở tình trạng “đang tải” vô hạn.

## 3. Ví dụ xuyên suốt: ô tìm kiếm khóa học

**Yêu cầu nghiệp vụ:**

- Khi từ khóa rỗng, màn hình hiển thị hướng dẫn nhập.
- Khi có từ khóa, UI hiển thị trạng thái đang tải; sau khi người dùng ngừng nhập khoảng 300 ms, ứng dụng gọi API.
- Chỉ kết quả của từ khóa đang dùng được hiển thị; khi từ khóa mới đến, nhánh xử lý cũ mất quyền cập nhật màn hình.
- Khi thành công, hiển thị danh sách hoặc thông báo “không có khóa học”. Khi lỗi, hiển thị thông báo và cho phép tìm tiếp.
- Khi rời màn hình, các đăng ký gắn với vòng đời component được dọn.

### Bảng đầu vào và trạng thái

| Tên | Loại | Ai tạo/cập nhật? | Ai đọc? |
| --- | --- | --- | --- |
| inputEvent | Sự kiện DOM | Người dùng | Handler của component |
| keyword | State nguồn đồng bộ | Handler dùng Signal.set | Luồng tìm kiếm, template |
| searchRequest | Tác vụ bất đồng bộ | RxJS pipeline | HTTP API |
| searchState | State kết quả: idle/loading/success/error | Pipeline phát giá trị; toSignal giữ giá trị mới nhất | Template |
| displayedCount | Giá trị dẫn xuất | Tính từ items của trạng thái success | Chỉ UI |

Điểm quan trọng: **keyword** và **searchState** có nhiệm vụ khác nhau. Từ khóa mô tả điều kiện người dùng đang yêu cầu; searchState mô tả tiến trình/kết quả hiện tại. Không nên lưu thêm các bản sao riêng của results, loading và error mà không có một nguồn sự thật thống nhất.

### 3.1. Flowchart: đường từ event đến giao diện

~~~mermaid
flowchart TD
    U["Người dùng nhập từ khóa"] --> H["onInput(event)"]
    H --> Q[("Signal: keyword")]
    Q --> O["toObservable; trim; bỏ giá trị trùng"]
    O --> SW["switchMap: thay nhánh đang hoạt động"]
    SW --> X{"Từ khóa rỗng?"}
    X -- "Có" --> I["Phát trạng thái idle"]
    X -- "Không" --> L["Phát trạng thái loading"]
    L --> T["Chờ 300 ms"]
    T --> A["HTTP GET /api/courses"]
    A -->|Thành công| SU["Phát success(items)"]
    A -->|Lỗi được bắt| ER["Phát error(message)"]
    I --> TS[("toSignal: searchState")]
    L --> TS
    SU --> TS
    ER --> TS
    TS -. "Template đọc" .-> V["Angular kiểm tra và render"]
    V --> DOM["UI: hướng dẫn / loading / kết quả / lỗi"]
~~~

Hãy đọc sơ đồ theo hai đường:

1. **Đường đồng bộ:** input → handler → Signal keyword. Handler không trực tiếp gửi request và không thao tác DOM bằng tay.
2. **Đường bất đồng bộ:** từ keyword → RxJS → trạng thái theo tiến trình → toSignal → template. Mọi nhánh đều hội tụ về **một đầu ra có cấu trúc rõ**.

Trong hình, “switchMap: thay nhánh” là **chính sách của luồng**. Nếu từ khóa mới được phát, RxJS unsubscribe nhánh tìm kiếm trước đó, bao gồm thời gian chờ hoặc HTTP đang hoạt động. HTTP ở client có thể được hủy, nhưng việc unsubscribe không chứng minh rằng server chưa xử lý yêu cầu.

### 3.2. Sequence diagram: ai làm gì và theo thứ tự nào?

Flowchart nhấn mạnh **đường đi**. Sequence diagram nhấn mạnh **thời gian** và **thành phần gửi/nhận**.

Giả sử người dùng nhập “ang”, chờ đủ 300 ms để request A bắt đầu, rồi nhập “angular” trước khi request A trả kết quả:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Component
    participant Q as keyword Signal
    participant R as RxJS
    participant API as HTTP API
    participant S as searchState Signal
    participant V as Template
    U->>C: input = "ang"
    C->>Q: set("ang")
    Q-->>R: toObservable phát "ang"
    R->>S: loading("ang")
    S-->>V: Trạng thái được đọc khi Angular kiểm tra view
    Note over R,API: Sau thời gian chờ 300 ms
    R->>API: GET q=ang (request A)
    U->>C: input = "angular"
    C->>Q: set("angular")
    Q-->>R: Phát "angular"
    R-xAPI: Unsubscribe request A
    R->>S: loading("angular")
    Note over R,API: Sau thời gian chờ 300 ms
    R->>API: GET q=angular (request B)
    API-->>R: Thành công với dữ liệu B
    R->>S: success(items B)
    S-->>V: Đọc kết quả B khi Angular cập nhật view
~~~

**Phân biệt mũi tên sự kiện và mũi tên hiển thị:** template đọc Signal khi Angular thực hiện lượt cập nhật; sơ đồ dùng mũi tên từ Signal đến template để biểu đạt phụ thuộc dữ liệu, không ngụ ý template là một subscription HTTP hay được gọi trực tiếp sau mỗi lệnh set.

Nếu từ khóa “angular” xuất hiện **trước khi hết 300 ms** của A, nhánh A có thể bị hủy ngay ở giai đoạn timer, nghĩa là request A chưa từng được gửi. Đây là tình huống kiểm thử khác với việc hủy một HTTP đã bắt đầu.

### 3.3. State diagram: những trạng thái nào hợp lệ?

Một sơ đồ trạng thái tập trung vào **các chuyển đổi hợp lệ**, không phụ thuộc component cụ thể nào đang hiển thị.

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: Nhập từ khóa khác rỗng
    loading --> success: HTTP trả dữ liệu
    loading --> error: HTTP thất bại
    loading --> loading: Từ khóa mới
    success --> loading: Tìm tiếp
    error --> loading: Thử lại / từ khóa mới
    loading --> idle: Xóa từ khóa
    success --> idle: Xóa từ khóa
    error --> idle: Xóa từ khóa
~~~

Trong trạng thái **success**, mảng kết quả có thể rỗng: đó vẫn là một yêu cầu **đã hoàn tất**, khác với **idle** là chưa cần tìm. Nếu trạng thái hiển thị bao gồm query, hãy ghi thêm query tương ứng vào loading/success/error khi cần hiển thị hoặc chẩn đoán.

Ví dụ kiểu dữ liệu cho state:

~~~typescript
interface Course {
  id: number;
  title: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; keyword: string }
  | { kind: 'success'; keyword: string; items: readonly Course[] }
  | { kind: 'error'; keyword: string; message: string };
~~~

Kiểu hợp (discriminated union) ngăn trạng thái mâu thuẫn kiểu “vừa success vừa error” trong cùng một object. Khi vẽ sơ đồ, mỗi trạng thái nên tương ứng một nhánh rõ ràng của kiểu dữ liệu.

## 4. Ánh xạ sơ đồ sang Angular Signals và RxJS

Sơ đồ cần ánh xạ được vào code. Ví dụ dưới đây dùng Signal làm nguồn nhập, RxJS xử lý trình tự bất đồng bộ, và một Signal kết quả để template đọc. Các đoạn code giả định Angular có hỗ trợ Signals, template control flow và package RxJS tương ứng; endpoint API chỉ mang tính minh họa.

**course-api.ts** — điểm tích hợp với nguồn bên ngoài:

~~~typescript
import { inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface Course {
  id: number;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  search(keyword: string): Observable<readonly Course[]> {
    return this.http.get<Course[]>('/api/courses', {
      params: { q: keyword }
    });
  }
}
~~~

**course-search.component.ts** — code đi theo các nút của flowchart:

~~~typescript
import {
  ChangeDetectionStrategy, Component, inject, signal
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged, map,
  of, switchMap, timer
} from 'rxjs';
import { Course, CourseApi } from './course-api';

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; keyword: string }
  | { kind: 'success'; keyword: string; items: readonly Course[] }
  | { kind: 'error'; keyword: string; message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  templateUrl: './course-search.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CourseSearchComponent {
  private readonly api = inject(CourseApi);

  // Nút State nguồn trong sơ đồ.
  readonly keyword = signal('');

  // Một pipeline điều phối toàn bộ tiến trình tìm kiếm.
  readonly searchState = toSignal(
    toObservable(this.keyword).pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(keyword => {
        if (!keyword) {
          return of<SearchState>({ kind: 'idle' });
        }

        return concat(
          of<SearchState>({ kind: 'loading', keyword }),
          timer(300).pipe(
            switchMap(() => this.api.search(keyword)),
            map((items): SearchState => ({
              kind: 'success', keyword, items
            })),
            catchError(() => of<SearchState>({
              kind: 'error',
              keyword,
              message: 'Không thể tải khóa học. Vui lòng thử lại.'
            }))
          )
        );
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );

  // Điểm ghi keyword duy nhất của tương tác nhập liệu.
  onInput(event: Event): void {
    this.keyword.set((event.target as HTMLInputElement).value);
  }
}
~~~

**course-search.component.html** — template chỉ đọc dữ liệu đã mô hình hóa:

~~~html
<label for="course-keyword">Tìm khóa học</label>
<input
  id="course-keyword"
  [value]="keyword()"
  (input)="onInput($event)"
/>

@let state = searchState();
@switch (state.kind) {
  @case ('idle') {
    <p>Hãy nhập từ khóa để tìm kiếm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tìm "{{ state.keyword }}"...</p>
  }
  @case ('error') {
    <p role="alert">{{ state.message }}</p>
  }
  @case ('success') {
    <p>Tìm thấy {{ state.items.length }} khóa học.</p>
    <ul>
      @for (course of state.items; track course.id) {
        <li>{{ course.title }}</li>
      } @empty {
        <li>Không có khóa học phù hợp.</li>
      }
    </ul>
  }
}
~~~

Ứng dụng cần đăng ký HTTP provider, ví dụ **provideHttpClient()** trong cấu hình ứng dụng. Các đường dẫn file minh họa phải được đặt phù hợp với cấu trúc dự án thực tế.

### Đối chiếu từng hộp của sơ đồ

| Hộp sơ đồ | Vị trí tương ứng trong code | Kết quả quan sát được |
| --- | --- | --- |
| Sự kiện input | Sự kiện (input) trong template | Handler được gọi với Event |
| Điểm ghi từ khóa | onInput → keyword.set | Keyword Signal mang giá trị mới |
| Đưa dữ liệu sang luồng | toObservable(keyword) | Observable phát giá trị Signal đã ổn định |
| Chuẩn hóa và loại trùng | map(trim) + distinctUntilChanged | Hạn chế xử lý lại từ khóa tương đương |
| Chọn nhánh mới | switchMap ngoài cùng | Nhánh cũ bị unsubscribe |
| Loading | of rồi concat | UI có trạng thái chờ hợp lệ |
| Chờ trước request | timer(300) | Chỉ gửi HTTP nếu nhánh vẫn còn hoạt động |
| Tác vụ ngoài | CourseApi.search | Observable trả dữ liệu hoặc lỗi |
| Kết quả API | map / catchError | Phát success hoặc error, không làm chết luồng chính |
| Điểm nhận state của UI | toSignal | Giữ SearchState mới nhất mà template đọc |
| Giao diện | @switch và @for | Angular render đúng một nhánh của trạng thái |

**Tại sao đặt timer bên trong switchMap ngoài cùng?** Nếu đặt debounce trước switchMap, một từ khóa mới có thể chờ hết thời gian debounce trước khi thay nhánh cũ; trong khoảng chờ đó, request cũ vẫn có thể phát kết quả. Ở ví dụ này, nhánh cũ bị unsubscribe khi từ khóa mới phát ra, còn HTTP mới chỉ bắt đầu sau 300 ms. Đó là sự khác biệt cần thể hiện khi vẽ sơ đồ thời gian.

Lưu ý: **toObservable** đưa các giá trị Signal vào RxJS theo cơ chế ổn định/scheduling của Angular; nhiều lần set đồng bộ liên tiếp có thể được gộp để chỉ quan sát giá trị cuối. Không mặc định mỗi lần set luôn tương ứng một emission, một HTTP request hay một lần DOM repaint.

## 5. Tách điểm ghi, phép tính và side effect trên sơ đồ

Một sơ đồ chính xác cho biết **cái gì có quyền ghi**, **cái gì chỉ tính toán** và **cái gì giao tiếp với bên ngoài**.

~~~mermaid
flowchart LR
    H["Handler / Action"] --> W["Điểm ghi hợp lệ"]
    W --> S[("State nguồn")]
    S -. "đọc" .-> C["computed / selector"]
    C -. "đọc" .-> T["Template"]
    H --> E["Pipeline / Effect"]
    E --> A["HTTP / WebSocket"]
    A --> N["Kết quả / Action mới"]
    N --> W
~~~

Với **Signals**:

- Chủ sở hữu giữ writable Signal; nơi khác nhận readonly Signal hoặc API đọc.
- Giá trị dẫn xuất nên đặt trong **computed**. Không dùng effect chỉ để sao chép A sang B rồi cập nhật ngược B về A.
- **asReadonly()** chỉ ngăn các phương thức set/update từ bên ngoài, không tự tạo bất biến sâu cho object/set nằm trong Signal.
- Khi cập nhật mảng/object/set, tránh đột biến trực tiếp giá trị đang được chia sẻ; tạo giá trị mới qua update nếu nghiệp vụ cần thay đổi.

Với **RxJS**:

- **map/filter** thể hiện xử lý thuần.
- **switchMap/concatMap/exhaustMap/mergeMap** biểu diễn chính sách đối với các tác vụ bất đồng bộ chồng lấp.
- **catchError** tại nhánh HTTP đổi lỗi thành dữ liệu trạng thái; đặt sai bên ngoài luồng dài có thể khiến việc tìm tiếp không còn hoạt động.
- **async pipe**, **toSignal** hoặc **takeUntilDestroyed** là các cách quản lý subscription theo vòng đời phù hợp; sơ đồ vòng đời cần thể hiện điểm bắt đầu/kết thúc nếu stream sống lâu.

Với **NgRx**:

- Component **dispatch action** thay vì trực tiếp sửa object state.
- **Reducer** tính trạng thái mới một cách đồng bộ, không gọi API.
- **Effect** lắng nghe action, gọi nguồn ngoài và phát **action thành công/thất bại**.
- **Selector** lấy dữ liệu từ Store để template đọc; selector không phải điểm ghi Store.

## 6. Vẽ cùng một tính năng theo mô hình NgRx

Nếu tính năng cần chia sẻ trạng thái giữa nhiều component, action log và các chuyển đổi tập trung, có thể mô hình bằng NgRx. Đây là **một phương án thiết kế khác** cho cùng bài toán tìm kiếm, không phải thêm một bản sao state NgRx vào ví dụ Signal/RxJS ở mục 4.

~~~mermaid
flowchart LR
    UI["Input event tại Component"] --> A["dispatch searchRequested"]
    A --> R["Reducer: loading + query"]
    R --> S[("NgRx Store")]
    S -. "select" .-> SEL["Selector / Component"]
    SEL --> T["Angular Template"]
    A --> FX["Effect: switchMap + timer"]
    FX --> API["HTTP Search API"]
    API -->|Thành công| OK["searchSucceeded(items)"]
    API -->|Lỗi| ERR["searchFailed(message)"]
    OK --> R
    ERR --> R
~~~

Điểm cập nhật khác nhau theo công nghệ:

| Cách tổ chức | Event đi qua | Điểm cập nhật trạng thái | UI lấy dữ liệu |
| --- | --- | --- | --- |
| Component Signals | DOM event → handler | signal.set/update hoặc kết quả toSignal | Gọi Signal trong template |
| Service có Signals/RxJS | DOM event → facade method | Service giữ writable Signal hoặc một nguồn state Observable | Readonly Signal/Observable |
| NgRx | DOM event → dispatch action | Reducer tạo phiên bản Store state mới | Selector, selectSignal hoặc Observable |

Khi vẽ sơ đồ NgRx, cần thêm **mũi tên quay về Actions từ effect**. Effect không trực tiếp gọi reducer như một hàm xử lý riêng, và reducer không tự khởi chạy HTTP. Đường action thành công/thất bại lại đi vào Store thông qua cơ chế dispatch/action của NgRx.

### Quy tắc với phản hồi cũ

NgRx effect dùng switchMap cho tìm kiếm chỉ cần dữ liệu mới nhất để kết quả của request cũ không được dispatch sau khi đã chuyển nhánh. Dù vậy, nếu dữ liệu còn đến từ WebSocket, cache hoặc effect khác, có thể cần **request ID, version hoặc điều kiện so khớp query hiện tại** tại điểm nhận action. Sơ đồ phải cho thấy nơi thực thi quy tắc chống ghi đè; đừng ghi chú “chỉ lấy mới nhất” nếu code không bảo đảm điều đó.

## 7. Chọn loại sơ đồ nào cho từng câu hỏi?

| Muốn trả lời câu hỏi | Nên vẽ | Trọng tâm |
| --- | --- | --- |
| Sự kiện đi qua những lớp nào trước khi UI thay đổi? | Flowchart | Điểm chuyển đổi và hướng dữ liệu |
| Có request nào đang chạy khi người dùng nhập tiếp? | Sequence diagram | Thứ tự thời gian, hủy và phản hồi muộn |
| UI có những trạng thái nào và chuyển đổi ra sao? | State diagram | Tập trạng thái và điều kiện chuyển |
| Mỗi component/service/store có quyền gì? | Flowchart theo ranh giới trách nhiệm | Chủ sở hữu state và điểm ghi |
| Sau khi component bị hủy thì subscription còn sống không? | Sequence/lifecycle diagram | Khởi tạo, unsubscribe, cleanup |

Với một tính năng nhiều bất đồng bộ, **không cần nhồi toàn bộ thông tin vào một hình**. Một flowchart chung và một sequence diagram cho tình huống phản hồi muộn thường dễ bảo trì hơn một sơ đồ chằng chịt.

## 8. Dùng sơ đồ để tìm lỗi trước khi code

Hãy đọc lần lượt từng mũi tên từ điểm bắt đầu. Những mẫu lỗi thường lộ rõ:

| Dấu hiệu trên sơ đồ | Rủi ro | Cách điều chỉnh |
| --- | --- | --- |
| Hai component cùng ghi vào một state không rõ owner | Race condition và khó lần vết | Gom điểm ghi về service/facade hoặc reducer |
| Kết quả HTTP đi thẳng vào DOM, bỏ qua state | Giao diện thiếu nguồn dữ liệu nhất quán | Chuyển kết quả thành state/action, để template đọc |
| Một giá trị dẫn xuất vừa đọc state vừa bị ghi độc lập | Hai nguồn sự thật bất đồng | Thay bằng computed/selector |
| API thành công có đường về UI nhưng API lỗi không có | Loading có thể kéo dài hoặc stream kết thúc | Thêm nhánh lỗi và trạng thái error |
| Nhiều request song song cùng được phép ghi kết quả | Kết quả cũ ghi đè mới | Chọn toán tử phù hợp hoặc thêm request ID/version |
| Không có đường kết thúc subscription | Rò rỉ tài nguyên, callback chạy sau khi rời màn hình | toSignal/async pipe/takeUntilDestroyed hoặc cleanup thích hợp |
| Mũi tên từ template ngược về derived state khi render | Vòng cập nhật khó kiểm soát | Mọi thay đổi bắt đầu từ event/command rõ ràng |

**Phân biệt lỗi dữ liệu và lỗi hiển thị:** nếu state đã đúng nhưng DOM chưa đúng, kiểm tra cách template đọc state, chiến lược change detection và thời điểm Angular cập nhật. Nếu state đã sai, lần theo các mũi tên tới điểm ghi hoặc tác vụ bất đồng bộ trước khi sửa template.

## 9. Biến sơ đồ thành kịch bản kiểm thử

Mỗi mũi tên chuyển trạng thái và mỗi nhánh quyết định đều gợi ý một kiểm thử. Với ví dụ tìm kiếm:

| Test | Đầu vào/diễn biến | Kết quả cần xác nhận |
| --- | --- | --- |
| Từ khóa trống | Mở trang, chưa nhập gì | State idle; không gọi API |
| Bắt đầu tìm | Nhập “signal” | State loading; sau khoảng chờ mới gửi HTTP |
| Đang chờ rồi nhập tiếp | Nhập A, trước 300 ms nhập B | Không gửi request A nếu nhánh A đã bị hủy khi còn trong timer |
| Request cũ đang chạy | Gửi A, sau đó nhập B | Nhánh A unsubscribe; kết quả của A không ghi đè B |
| Thành công có dữ liệu | API B trả hai khóa học | State success(items B), UI hiển thị hai mục |
| Thành công không có dữ liệu | API trả mảng rỗng | State success, hiển thị thông báo rỗng |
| Lỗi API | API báo lỗi | State error; nhập từ khóa mới vẫn tìm được |
| Rời trang | Hủy component khi đang tìm | Subscription do component sở hữu được dọn |

Có thể dùng **HttpTestingController** để kiểm thử request và việc hủy ở lớp Angular, hoặc **RxJS TestScheduler** để kiểm tra logic thời gian. Với reducer NgRx, kiểm thử trực tiếp đầu vào state/action và state mới. Không cần khẳng định số lần Angular repaint chính xác để chứng minh luồng dữ liệu đúng.

### Checklist duyệt sơ đồ

1. Có thể chỉ ra **một nguồn sự thật** cho từng giá trị quan trọng không?
2. Mọi mũi tên ghi trạng thái có đi vào điểm cập nhật được đặt tên không?
3. Có phân biệt đường **đồng bộ** với các tác vụ **bất đồng bộ** không?
4. Có nhánh loading, success, error và trường hợp rỗng không?
5. Nếu có nhiều event liên tiếp, đã ghi rõ hủy, xếp hàng, bỏ qua hay chạy song song chưa?
6. Sau khi state thay đổi, template đọc dữ liệu gì? Có đang mô tả nhầm một lần set thành DOM cập nhật tức thì không?
7. Có thể suy ra các kiểm thử thành công, lỗi và phản hồi sai thứ tự từ các mũi tên không?

## 10. Bài thực hành: thêm bộ lọc “chỉ khóa học đang mở”

**Đề bài:** mở rộng màn hình tìm kiếm với checkbox “Chỉ khóa học đang mở”. Khi nhập từ khóa **hoặc** đổi checkbox, ứng dụng tải dữ liệu theo cặp điều kiện mới nhất gồm từ khóa và giá trị checkbox. Nếu từ khóa rỗng, không cần gọi API. UI vẫn phải xử lý loading, success, error và dữ liệu rỗng.

Hãy thực hiện:

1. Liệt kê event, state nguồn, state dẫn xuất và tác vụ bất đồng bộ.
2. Vẽ flowchart từ hai event đầu vào đến state tìm kiếm rồi giao diện. Ghi rõ hai event hội tụ ở đâu.
3. Vẽ sequence diagram cho trường hợp request A với onlyOpen=false đang chạy, rồi người dùng bật checkbox thành true.
4. Chọn chính sách hủy/xếp hàng và lý giải vì sao phù hợp nghiệp vụ.
5. Viết ít nhất bốn test tương ứng những nhánh trên sơ đồ.

**Gợi ý tự đối chiếu (xem sau khi tự vẽ):**

- Hai state nguồn có thể là **keyword** và **onlyOpen**. Một **computed** tạo điều kiện hiện tại từ cả hai, rồi luồng bất đồng bộ đọc điều kiện đó. Không cần sao chép thủ công cặp điều kiện sang một biến thứ ba có quyền ghi độc lập.
- Nếu dùng Observable, phải so sánh điều kiện theo **giá trị từng trường** khi loại trùng, bởi một object điều kiện mới có thể khác tham chiếu dù các trường giống nhau.
- Luồng chỉ cần kết quả mới nhất nên dùng **switchMap**; việc đổi checkbox hủy nhánh cũ và khởi tạo nhánh điều kiện mới.
- Sơ đồ cuối phải có hai điểm vào event, một điểm tạo điều kiện thống nhất, các nhánh HTTP và một điểm nhận SearchState để template đọc.
- Kiểm thử nên có: từ khóa rỗng, bật/tắt checkbox trong lúc request chạy, thành công rỗng, lỗi rồi tìm lại.

## Tổng kết

Một sơ đồ luồng Angular tốt không dừng ở “user click → API → UI”. Nó cho biết **event nào khởi động xử lý, state nằm ở đâu, ai có quyền ghi, tác vụ bất đồng bộ có thể bị hủy khi nào và template đọc phiên bản dữ liệu nào**. Flowchart cho góc nhìn đường đi, sequence diagram cho góc nhìn thời gian và state diagram cho các chuyển đổi hợp lệ. Kết hợp ba góc nhìn giúp triển khai cùng nghiệp vụ nhất quán dù dùng Signals, RxJS hay NgRx, đồng thời tạo cơ sở cụ thể cho việc kiểm thử.
