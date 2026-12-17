# Quản lý optimistic update và hoàn tác khi yêu cầu thất bại

Người dùng bấm biểu tượng **Yêu thích** bên cạnh khóa học. Nếu ứng dụng đợi máy chủ phản hồi rồi mới đổi biểu tượng, thao tác có thể có cảm giác chậm, nhất là trên mạng di động. **Optimistic update** giải quyết điều này bằng cách cập nhật trạng thái giao diện ngay khi người dùng thực hiện hành động, *dự đoán* rằng yêu cầu ghi sẽ thành công. Sau đó, hệ thống hoặc **xác nhận kết quả từ server**, hoặc **hoàn tác phần thay đổi lạc quan** và báo lỗi khi yêu cầu thất bại.

Thách thức không chỉ là gọi `set(!value)` rồi đảo lại khi có lỗi. Hệ thống thực tế có thể có nhiều thao tác đang chờ, nhiều bản ghi độc lập, request trả về không theo thứ tự, lỗi xung đột phiên bản, component bị hủy hoặc mất kết nối khi server đã kịp ghi dữ liệu. Nếu snapshot và quyền sở hữu không rõ, rollback của thao tác A có thể vô tình xóa kết quả thành công của thao tác B.

Bài thuộc chương **HTTP phản ứng** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề ở đây là một **giao dịch UI có ba giai đoạn**: áp dụng lạc quan, xác nhận kết quả server, và xử lý thất bại bằng rollback hoặc reconciliation.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **optimistic** và **pessimistic update**, xác định khi nào nên/không nên áp dụng.
2. Định nghĩa chính xác trạng thái `idle/pending/confirmed/failed` và lưu snapshot đủ để rollback **đúng bản ghi**.
3. Tổ chức luồng `user command → optimistic state → HttpClient request → success/rollback` mà không khởi động side effect trong template hoặc `computed`.
4. Giải thích vì sao `switchMap` không mặc nhiên phù hợp với **POST/PATCH/DELETE** và cách tránh response lỗi thời của thao tác trước ghi đè thao tác sau.
5. Thiết kế chính sách **mỗi ID chỉ một mutation đang chạy**, cho phép các ID khác cập nhật độc lập.
6. Phân biệt lỗi mạng, HTTP 4xx/5xx, lỗi xung đột `409/412` và **trạng thái không chắc chắn** khi không biết server đã ghi hay chưa.
7. Kết hợp **Angular Signals, RxJS, HttpClient và NgRx**, kiểm thử chính xác request, rollback, race, reset phiên và hủy subscription.

## 2. Optimistic update là một giả định tạm thời, không phải dữ liệu server đã xác nhận

Giả sử máy chủ trả:

```json
{
  "id": "C-101",
  "title": "Angular Signals",
  "favorite": false
}
```

Khi người dùng bấm Yêu thích, hai chiến lược thường gặp:

| Tiêu chí | Pessimistic update | Optimistic update |
| --- | --- | --- |
| Lúc thay đổi giao diện | Sau khi server phản hồi thành công | Ngay khi nhận command |
| Trạng thái chờ | Thường giữ giá trị cũ kèm spinner | Hiển thị giá trị mới kèm dấu “Đang lưu” |
| Khi server thành công | Hiển thị dữ liệu được server xác nhận | Giữ hoặc thay bằng dữ liệu canonical từ server |
| Khi server lỗi | Giữ giá trị cũ, thông báo lỗi | Hoàn tác/đồng bộ lại, thông báo lỗi |
| Độ phức tạp | Thấp hơn | Cao hơn vì snapshot, thứ tự, xung đột |
| Thường phù hợp | Thanh toán, giao dịch khó đảo ngược, quyền quan trọng | Yêu thích, like, sắp xếp đơn giản, thay đổi có thể khôi phục |

Một vòng đời optimistic:

```text
server: favorite=false
                  người dùng click
                         |
                         v
UI: favorite=true, pending=true ------> PATCH favorite=true
                         |                    |
                         |           +--------+---------+
                         |           |                  |
                         |       HTTP 2xx          error/timeout
                         |           |                  |
                         v           v                  v
                    xác nhận          saved           rollback
             favorite của server   favorite=true     favorite=false
                      pending=false                pending=false + error
```

**Điểm phân biệt quan trọng:** giá trị đang hiển thị trong khi `pending` là **dự đoán cục bộ**. Không nên gọi nó là “đã lưu thành công”. Cần thể hiện trạng thái chờ, thường disable nút khi không hỗ trợ thao tác lặp trên cùng bản ghi.

### Chính sách trước khi viết code

Định nghĩa một mutation UI như sau:

- **Intent**: người dùng muốn đổi `favorite` cho đúng ID `C-101`.
- **Base state**: snapshot của Course **ngay trước mutation**.
- **Optimistic state**: `favorite` mới hiển thị trong khi yêu cầu chờ.
- **Operation identity**: token/operation ID để biết callback thuộc đúng lần ghi nào.
- **Commit**: dùng response chuẩn của server nếu thành công.
- **Rollback**: khôi phục **chỉ Course C-101** nếu lỗi, không ghi lại toàn bộ danh sách.
- **Reconciliation**: khi kết quả server không chắc chắn hoặc có xung đột, tải lại dữ liệu có thẩm quyền.

Không có một dòng `catchError(() => of(previous))` nào tự giải quyết tất cả những nghĩa vụ trên. Những quyết định này phải nằm trong hợp đồng của service/store.

## 3. Những lỗi của cách viết “đảo lại khi error”

### 3.1. Anti-pattern: sao chép cả mảng rồi gán lại

```ts
// KHÔNG NÊN: ví dụ mô tả lỗi thiết kế.
const beforeEverything = this.courses();
this.courses.update(items =>
  items.map(item =>
    item.id === id
      ? { ...item, favorite: !item.favorite }
      : item
  )
);

this.http.patch('/api/courses/' + id + '/favorite', {
  favorite: true
}).subscribe({
  error: () => this.courses.set(beforeEverything)
});
```

Giả sử A = C-101 và B = C-202:

```text
T0: A=false, B=false
T1: thao tác A optimistic -> A=true, B=false
T2: thao tác B optimistic -> A=true, B=true
T3: B thành công ở server -> A=true, B=true
T4: A thất bại -> gán lại *cả mảng* ở T0
                    A=false, B=false   ❌ mất thành công của B
```

**Sửa:** snapshot và rollback theo **entity ID**, không restore toàn bộ collection từ một thời điểm trong quá khứ. Nếu nhiều field cùng được cập nhật độc lập, cần quyết định phạm vi rollback tới **đúng field hoặc đúng mutation**.

### 3.2. Anti-pattern: toggle lần nữa thay vì khôi phục snapshot

```ts
// KHÔNG NÊN:
error: () => {
  this.courses.update(rows =>
    rows.map(row =>
      row.id === id
        ? { ...row, favorite: !row.favorite }
        : row
    )
  );
}
```

Đảo giá trị hiện tại khi lỗi **không bảo đảm quay về giá trị ban đầu**. Nếu một thao tác khác đã thay đổi bản ghi, một response canonical đã đến hoặc phiên người dùng đã đổi, `!row.favorite` có thể tạo giá trị hoàn toàn khác.

**Sửa:** lưu `before.favorite`/snapshot trước mutation và chỉ rollback khi callback vẫn thuộc **operation còn hiệu lực**. Với chính sách mỗi ID chỉ một mutation đang chạy, độ phức tạp giảm đáng kể.

### 3.3. Anti-pattern: dùng `switchMap` để “hủy thao tác lưu cũ”

`switchMap` thích hợp cho **GET tìm kiếm**: query mới thay thế query cũ, bỏ kết quả lỗi thời. Với một yêu cầu **ghi**, unsubscribe ở client không đồng nghĩa server đã hoàn tác. A có thể đã được server xử lý nhưng response A bị client hủy, sau đó B tiếp tục ghi; thứ tự thực tế trở nên khó đoán.

| Higher-order operator | Semantics | Khi nào cân nhắc với mutation |
| --- | --- | --- |
| `switchMap` | Hủy subscription inner cũ khi command mới đến | Chỉ khi tác vụ có thể thay thế an toàn và API server hỗ trợ semantics đó; không mặc định cho ghi |
| `exhaustMap` | Bỏ command mới khi inner đang chạy | Hợp nút gửi không nhận click lặp, nhưng nếu áp lên cả danh sách sẽ vô tình bỏ thao tác của ID khác |
| `concatMap` | Xếp hàng command theo thứ tự | Hợp các mutation phải thực hiện lần lượt; cần quy định backlog và snapshot |
| `mergeMap` | Cho mutation độc lập chạy song song | Hợp các ID khác nhau; cùng ID cần kiểm soát thứ tự và response cũ |

Trong bài, ta chọn **single-flight theo ID**: chỉ một PATCH mỗi ID đang pending, nhưng các ID khác vẫn có thể PATCH song song. Hợp đồng này phù hợp với nút Yêu thích trên danh sách và dễ kiểm thử hơn việc cho phép toggle không giới hạn trên cùng bản ghi.

## 4. Mô hình dữ liệu và bất biến cần bảo vệ

Giả định API:

| API | Dữ liệu | Hợp đồng |
| --- | --- | --- |
| `GET /api/courses` | `Course[]` | Lấy snapshot danh sách ban đầu hoặc đồng bộ lại sau xung đột |
| `PATCH /api/courses/:id/favorite` | Body `{ favorite: boolean }` | Trả về **Course canonical** của ID đã yêu cầu |

Kiểu dữ liệu:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

// Đây là dữ liệu nghiệp vụ: nguồn sự thật sau thành công là response server.
// Nếu server trả 204 No Content thay cho Course,
// cần thiết kế response/commit khác; không cast 204 thành Course.
```

Các bất biến của store:

1. **I1 — Mọi thay đổi mảng là immutable:** tạo mảng/object mới; không mutate snapshot đã phát.
2. **I2 — Mỗi ID tối đa một PATCH pending:** click lặp cùng ID không khởi động request mới.
3. **I3 — Nhiều ID độc lập:** rollback A không thay đổi B.
4. **I4 — Callback theo token:** chỉ response của operation đang giữ quyền với ID mới được commit/rollback.
5. **I5 — Không đè optimistic state bằng GET:** không chạy refresh danh sách trong lúc còn mutation pending (chính sách đơn giản của ví dụ).
6. **I6 — Error là state hiển thị, không là một exception bị giấu:** lưu thông báo cho đúng ID, cho phép người dùng thử lại/đồng bộ lại.
7. **I7 — Session reset:** khi thay người dùng/tenant, hủy subscription cũ và xóa dữ liệu/operation state trước khi dùng dữ liệu phiên mới.

Đây là **hợp đồng phía client**. Nó không thay cho kiểm tra phân quyền, điều kiện cập nhật hay idempotency trên server.

## 5. Service hoàn chỉnh: Signal giữ state, HttpClient thực hiện mutation

Ví dụ dùng một **root service** để việc PATCH không tự bị hủy chỉ vì người dùng rời màn hình danh sách. Service vẫn có `resetSession()` để xử lý logout/chuyển tài khoản và đăng ký cleanup khi root injector bị destroy.

Tệp `favorite-courses.store.ts`:

```ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import {
  HttpClient, HttpErrorResponse
} from '@angular/common/http';
import { Subscription, finalize } from 'rxjs';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

interface PendingMutation {
  readonly operationId: number;
  readonly before: Course;
  readonly cancel: Subscription;
}

@Injectable({ providedIn: 'root' })
export class FavoriteCoursesStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly coursesState = signal<ReadonlyArray<Course>>([]);
  private readonly loadingState = signal(false);
  private readonly listErrorState = signal<string | null>(null);
  private readonly pendingIdsState = signal<ReadonlyArray<string>>([]);
  private readonly rowErrorsState =
    signal<Readonly<Record<string, string>>>({});

  private readonly mutations = new Map<string, PendingMutation>();
  private nextOperationId = 0;
  private loadSubscription: Subscription | null = null;

  readonly courses = this.coursesState.asReadonly();
  readonly loading = this.loadingState.asReadonly();
  readonly listError = this.listErrorState.asReadonly();
  readonly pendingIds = this.pendingIdsState.asReadonly();
  readonly rowErrors = this.rowErrorsState.asReadonly();

  readonly favoriteCount = computed(() =>
    this.courses().filter(course => course.favorite).length
  );

  constructor() {
    this.destroyRef.onDestroy(() => this.cancelAllRequests());
  }

  isPending(id: string): boolean {
    return this.pendingIds().includes(id);
  }

  // Explicit refresh GET. Guard tránh GET ghi đè mutation đang chờ.
  load(): boolean {
    if (this.loadingState() || this.mutations.size > 0) {
      return false;
    }

    this.loadingState.set(true);
    this.listErrorState.set(null);

    this.loadSubscription = this.http.get<Course[]>('/api/courses')
      .pipe(
        finalize(() => {
          this.loadingState.set(false);
          this.loadSubscription = null;
        })
      )
      .subscribe({
        next: courses => {
          // Snapshot server là nguồn sự thật sau GET.
          this.coursesState.set(courses.map(course => ({ ...course })));
          this.rowErrorsState.set({});
        },
        error: () => {
          this.listErrorState.set(
            'Không tải được danh sách. Hãy thử lại.'
          );
        }
      });

    return true;
  }

  toggleFavorite(id: string): boolean {
    // Chặn đồng thời cùng ID, và chặn PATCH khi GET đang chạy.
    if (this.loadingState() || this.mutations.has(id)) {
      return false;
    }

    const before = this.coursesState().find(course => course.id === id);
    if (!before) return false;

    const wanted = !before.favorite;
    const operationId = ++this.nextOperationId;
    const cancel = new Subscription();

    this.mutations.set(id, { operationId, before, cancel });
    this.pendingIdsState.update(ids => [...ids, id]);
    this.rowErrorsState.update(errors => {
      const next = { ...errors };
      delete next[id];
      return next;
    });

    // OPTIMISTIC: cập nhật đúng Course và phát state ngay cho template.
    this.coursesState.update(courses =>
      courses.map(course =>
        course.id === id
          ? { ...course, favorite: wanted }
          : course
      )
    );

    const request = this.http.patch<Course>(
      '/api/courses/' + encodeURIComponent(id) + '/favorite',
      { favorite: wanted }
    ).pipe(
      finalize(() => {
        // Chỉ operation đang sở hữu ID mới được dọn pending.
        if (this.mutations.get(id)?.operationId !== operationId) return;
        this.mutations.delete(id);
        this.pendingIdsState.update(ids =>
          ids.filter(pendingId => pendingId !== id)
        );
      })
    ).subscribe({
      next: savedCourse => {
        if (this.mutations.get(id)?.operationId !== operationId) return;

        // API contract yêu cầu trả về đúng Course đang được PATCH.
        if (!savedCourse || savedCourse.id !== id) {
          this.rollback(
            id,
            operationId,
            before,
            'Phản hồi server không khớp bản ghi. Hãy tải lại.'
          );
          return;
        }

        // COMMIT: server canonical có thể chuẩn hóa dữ liệu đã gửi.
        this.coursesState.update(courses =>
          courses.map(course =>
            course.id === id ? { ...savedCourse } : course
          )
        );
      },
      error: error => {
        this.rollback(
          id,
          operationId,
          before,
          this.messageFor(error)
        );
      }
    });

    cancel.add(request);
    return true;
  }

  // Gọi khi logout/chuyển tenant để không giữ state của phiên cũ.
  resetSession(): void {
    this.cancelAllRequests();
    this.coursesState.set([]);
    this.loadingState.set(false);
    this.listErrorState.set(null);
    this.pendingIdsState.set([]);
    this.rowErrorsState.set({});
  }

  private rollback(
    id: string,
    operationId: number,
    before: Course,
    message: string
  ): void {
    // Không cho một callback đã lỗi thời sửa state của operation mới.
    if (this.mutations.get(id)?.operationId !== operationId) return;

    // ROLLBACK CHỈ ID NÀY, không restore toàn bộ mảng.
    this.coursesState.update(courses =>
      courses.map(course =>
        course.id === id ? { ...before } : course
      )
    );
    this.rowErrorsState.update(errors => ({
      ...errors,
      [id]: message
    }));
  }

  private messageFor(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      if (error.status === 409 || error.status === 412) {
        return 'Dữ liệu trên server đã thay đổi. Hãy tải lại trước khi thử.';
      }
      if (error.status === 0) {
        return 'Không xác nhận được kết quả do lỗi mạng. Hãy đồng bộ lại.';
      }
    }
    return 'Không lưu được yêu thích. Đã hoàn tác tại giao diện.';
  }

  private cancelAllRequests(): void {
    this.loadSubscription?.unsubscribe();
    this.loadSubscription = null;

    for (const mutation of [...this.mutations.values()]) {
      mutation.cancel.unsubscribe();
    }
    this.mutations.clear();
  }
}
```

### 5.1. Vì sao phải lưu cả snapshot lẫn operation ID?

`before` lưu đúng dữ liệu trước mutation A. `operationId` phân biệt một PATCH với mọi lần PATCH khác có thể xảy ra **sau này** cho cùng ID. Trong implementation hiện tại, UI chặn mutation lặp trên cùng ID khi pending; token vẫn hữu ích để bảo vệ callback nếu sau này có chức năng reset, retry, hoặc thay đổi chính sách concurrency.

Ví dụ:

```text
C-101 before.favorite=false, op=41
    -> optimistic favorite=true, pending(C-101)
    -> PATCH C-101 favorite=true
    -> lỗi -> kiểm op=41 vẫn sở hữu C-101
    -> chỉ C-101 trở lại favorite=false
    -> rowErrors['C-101'] = thông báo lỗi
    -> finalize dọn pending(C-101)
```

Không cần giữ snapshot **toàn bộ** `Course[]` để rollback một cờ `favorite`. Khi patch thay đổi nhiều field cùng lúc, snapshot phải chứa đúng các field mà operation sở hữu; một mutation khác trên cùng entity chỉ an toàn khi có cơ chế serialize/version tương ứng.

### 5.2. Vì sao success dùng response server thay vì chỉ xóa pending?

Client dự đoán `favorite=true`, nhưng server có thể trả về dữ liệu canonical (chẳng hạn cờ/metadata sau khi áp business rule). Việc commit `savedCourse` giúp UI phản ánh **dữ liệu đã được server xác nhận**. Ví dụ giả định API luôn trả đầy đủ Course; nếu endpoint trả `204 No Content` hoặc chỉ trả `{favorite}`, phải điều chỉnh kiểu response/commit để khớp hợp đồng thật.

Nếu response có `savedCourse.id !== id`, store coi là lỗi giao thức và rollback. Đây là phòng vệ cho case response không đúng bản ghi, không phải cách thay thế schema validation toàn diện.

### 5.3. Vì sao dọn pending trong `finalize`?

`finalize` chạy khi Observable **complete, error hoặc bị unsubscribe**. Nó giải phóng trạng thái pending dù request kết thúc kiểu nào, nhưng **không tự thực hiện rollback**:

- **Success**: handler `next` commit Course từ server.
- **HTTP error**: handler `error` rollback đúng ID và lưu thông báo.
- **Unsubscribe do `resetSession`**: hủy subscription và xóa toàn state phiên; không coi đây là lỗi HTTP cần hiển thị cho tài khoản mới.

Không được suy rằng `finalize` chứng minh server đã commit hay rollback. Nó chỉ mô tả **vòng đời subscription phía client**.

### 5.4. Vì sao `load()` và `toggleFavorite()` chặn nhau?

Nếu một GET toàn danh sách được gửi khi PATCH A đang pending, response GET có thể mang snapshot server **trước khi A commit**, rồi ghi đè optimistic state A. Ngược lại, nếu GET pending và người dùng PATCH, response GET có thể đến sau và đè thay đổi vừa áp dụng.

Ví dụ chọn chính sách đơn giản: **không cho GET và PATCH của danh sách chồng nhau**. Các PATCH của ID khác nhau vẫn song song. Trong sản phẩm cần refresh nền khi mutation pending, phải **merge snapshot server với overlay optimistic theo ID/operation**, không dùng `coursesState.set(serverRows)` vô điều kiện.

### 5.5. Giới hạn trách nhiệm của root service

`providedIn: 'root'` giúp mutation không bị hủy chỉ vì một component list bị destroy. Nó **không bảo đảm kết quả của thao tác POST/PATCH tồn tại qua browser refresh** hoặc hai tab. `resetSession()` hủy các subscription còn lại và xóa dữ liệu local khi thay phiên; nếu server đã nhận request trước lúc client hủy, cần GET lại hoặc xác minh trạng thái server ở phiên thích hợp.

**Lưu ý bảo mật:** Root service không nên giữ cache của tài khoản A sang tài khoản B. Hãy gọi `resetSession()` tại ranh giới logout/chuyển tenant và bảo đảm API không cache dữ liệu nhạy cảm xuyên phiên. Đừng dùng một request GET dữ liệu cá nhân chia sẻ giữa nhiều tài khoản chỉ vì URL giống nhau.

## 6. Component Angular: cập nhật ngay nhưng vẫn cho biết đang lưu

Tệp `favorite-courses.component.ts`:

```ts
import { Component, OnInit, inject } from '@angular/core';
import { FavoriteCoursesStore } from './favorite-courses.store';

@Component({
  selector: 'app-favorite-courses',
  standalone: true,
  template: `
    <section>
      <h1>Khóa học</h1>
      <p>Đã yêu thích {{ store.favoriteCount() }} khóa học.</p>

      <button type="button"
              (click)="store.load()"
              [disabled]="store.loading() || store.pendingIds().length > 0">
        Tải lại danh sách
      </button>

      @if (store.loading()) {
        <p role="status">Đang tải danh sách...</p>
      }

      @if (store.listError(); as message) {
        <p role="alert">{{ message }}</p>
      }

      @for (course of store.courses(); track course.id) {
        <article>
          <h2>{{ course.title }}</h2>

          <button
            type="button"
            [disabled]="store.loading() || store.isPending(course.id)"
            (click)="store.toggleFavorite(course.id)">
            {{ course.favorite ? 'Bỏ yêu thích' : 'Yêu thích' }}
          </button>

          @if (store.isPending(course.id)) {
            <span role="status">Đang lưu...</span>
          }

          @if (store.rowErrors()[course.id]; as error) {
            <p role="alert">{{ error }}</p>
            <button type="button"
                    [disabled]="store.loading() || store.pendingIds().length > 0"
                    (click)="store.load()">
              Đồng bộ lại từ server
            </button>
          }
        </article>
      } @empty {
        @if (!store.loading()) {
          <p>Chưa có khóa học.</p>
        }
      }
    </section>
  `
})
export class FavoriteCoursesComponent implements OnInit {
  readonly store = inject(FavoriteCoursesStore);

  ngOnInit(): void {
    this.store.load();
  }
}
```

Component chỉ đọc `store.courses()`, `store.pendingIds()`, `store.rowErrors()` và gọi command trong handler. Không có `http.patch(...).subscribe()` trong template, getter hoặc `computed`. Giá trị `favorite` đổi **ngay khi `toggleFavorite` được gọi**, trước response HTTP, nên UI phản hồi lập tức.

**Ý nghĩa của nút bị disable:** trong ví dụ, khi C-101 đang pending, nút C-101 bị khóa để không phát thêm PATCH cho chính ID đó. Nút C-202 vẫn có thể dùng nếu không pending. Khi bất kỳ PATCH nào pending, việc **GET tải lại cả danh sách** bị khóa vì ví dụ chủ ý không hòa trộn snapshot GET với optimistic overlay.

**Lưu ý về lifecycle và cache:** component gọi `load()` ở `ngOnInit` nên mỗi lần màn hình được tạo lại có thể thực hiện một GET mới nếu store không bận. Đây là lựa chọn minh họa “lấy trạng thái hiện tại”; để cache/TTL qua navigation, hãy bổ sung cờ `loaded` và chính sách freshness trong root store, không suy rằng `providedIn: 'root'` tự tạo cache HTTP thông minh.

### Diễn tiến thật khi server trả thành công

| Thời điểm | State ở UI | Network | Người dùng thấy |
| --- | --- | --- | --- |
| T0, sau GET | C-101 favorite=false, pending=[] | Không còn GET | Nút “Yêu thích” |
| T1, bấm nút | C-101 favorite=true, pending=[C-101] | PATCH đang chạy | Nút “Bỏ yêu thích”, dấu “Đang lưu...” |
| T2, response 200 | C-101 lấy từ response server | PATCH hoàn tất | Bỏ dấu pending, trạng thái đã xác nhận |
| T3, nếu lỗi thay vì 200 | C-101 favorite=false, rowError[C-101] có thông báo | PATCH thất bại | Nút trở lại “Yêu thích”, lỗi và tùy chọn đồng bộ |

Ở T1, UI có thể đồng thời hiển thị nhiều thao tác optimistic của các ID khác nhau. Mỗi callback chỉ thay đúng ID của nó, không ghi đè toàn danh sách.

## 7. Xử lý race condition và nhiều thao tác liên tiếp

### 7.1. Hai bản ghi khác nhau được cập nhật song song

Giả sử A = C-101, B = C-202:

```text
T0  A=false, B=false
T1  toggle(A)  -> A=true  [pending A]
T2  toggle(B)  -> B=true  [pending B]
T3  PATCH(B) thành công -> B=true confirmed
T4  PATCH(A) thất bại   -> A=false rollback

Cuối: A=false, B=true ✓
```

Nếu ở T4 khôi phục cả mảng của T0, ta làm mất kết quả B. Store mẫu sử dụng:

```ts
// Ý tưởng rút gọn từ rollback():
this.coursesState.update(courses =>
  courses.map(course =>
    course.id === failedId ? { ...before } : course
  )
);
```

Lưu ý rằng rollback cả `Course` của **một ID** vẫn có thể làm mất thay đổi *field khác trên cùng Course* nếu hệ thống cho phép cập nhật độc lập các field đó cùng lúc. Ví dụ cố ý có **một write operation cho mỗi ID**, đồng thời chặn GET làm mới danh sách. Khi cho phép nhiều field/operation trên cùng entity, cần rollback **patch cụ thể**, kiểm tra revision hoặc hợp nhất theo transaction.

### 7.2. Hai click liên tiếp trên cùng ID

```text
Click C-101 lần 1 -> set favorite=true, PATCH pending
Click C-101 lần 2 -> toggleFavorite trả false, KHÔNG PATCH mới
PATCH lần 1 hoàn tất -> dọn pending, cho phép click tiếp
```

Đây là chính sách **single-flight**, không phải “người dùng bấm hai lần nên chắc chắn thích rồi bỏ thích”. Nếu sản phẩm yêu cầu ghi nhận mọi ý định đảo trạng thái, phải thiết kế **hàng đợi theo ID** hoặc **last-intent-wins** với một trạng thái `desired` và một vòng lặp đối chiếu với server:

- **Queue theo ID:** các intent được serialize; snapshot của command sau chỉ chụp khi command đó bắt đầu. Có thể dùng `groupBy(id)` + `concatMap` nhưng phải tính chuyện nhóm dài hạn và cleanup.
- **Last-intent-wins:** cập nhật UI theo click cuối, giữ `desired`; khi request hiện tại kết thúc, nếu server khác `desired` thì gửi tiếp request mới. Phải tính các response đến muộn, lỗi, phiên và idempotency.
- **Chặn click khi pending:** dễ giải thích và dễ kiểm thử nhất cho bài học này.

Không chọn `switchMap` cho hai PATCH cùng ID chỉ vì muốn “bỏ request trước”: unsubscribe phía client không biết server đã commit PATCH trước hay chưa.

### 7.3. Operation ID ngăn callback cũ sửa state mới

Nếu một tương tác A đã bị hủy và một tương tác B của cùng ID bắt đầu sau đó, callback A không được quyền rollback/commit B. Điều kiện:

```ts
if (this.mutations.get(id)?.operationId !== operationId) {
  return; // Không còn quyền ghi state cho ID này.
}
```

Ở implementation với HttpClient hiện tại, `unsubscribe` thường ngăn callback cũ đến subscription đã bị hủy. Token là **lớp phòng vệ bổ sung**, đặc biệt hữu ích nếu sau này nối SDK/callback/Promise có cancellation không hoàn toàn. Không thay thế thiết kế teardown thực sự bằng token.

### 7.4. Vì sao không restore toàn bộ snapshot khi có `409/412`?

Lỗi conflict chỉ nói phiên bản mà client dùng để ghi đã không còn hợp lệ; nó **không có nghĩa có thể tự gán toàn bộ snapshot cũ thành sự thật**. Rollback phần hiển thị optimistic là một hành động UI, còn việc xác định trạng thái server hiện tại cần **GET/reconciliation** theo ID hoặc toàn danh sách.

Trong ví dụ, lỗi `409/412` hiển thị thông báo “Dữ liệu trên server đã thay đổi” và đưa ra nút đồng bộ. Nếu cần tự động reconciliation, hãy điều phối GET **sau khi mutation kết thúc** để không vi phạm chính sách chặn GET chồng PATCH.

## 8. Lỗi HTTP và chính sách hoàn tác

| Tình huống | Có nên rollback UI? | Có chắc server không ghi? | Phản ứng đề xuất |
| --- | --- | --- | --- |
| HTTP 400 (request không hợp lệ) | Có nếu API từ chối mutation | Thường dựa theo hợp đồng API, nhưng không suy máy móc | Rollback, hiển thị lỗi validation |
| HTTP 401/403 | Có | Phụ thuộc xác thực/ủy quyền và API | Rollback, xử lý phiên/quyền; không tự retry vô hạn |
| HTTP 409/412 | Có, sau đó reconcile | Không lấy snapshot cũ làm server truth | Tải lại dữ liệu/version, cho phép người dùng thử lại |
| HTTP 429 | Thường rollback hoặc giữ pending theo policy | Không thể suy chỉ từ mã trạng thái | Tôn trọng Retry-After nếu retry được phép |
| HTTP 500/503 | Thường rollback UI | Không chắc với mọi backend | Thông báo, reconcile nếu hậu quả không rõ |
| Status 0/mất mạng/timeout | Có thể rollback UI | **Không chắc** server đã ghi hay chưa | Đánh dấu “chưa xác nhận”, tải lại khi kết nối ổn định |
| Client unsubscribe/đóng tab | Không nhất thiết có response lỗi | **Không** | Không hứa server hoàn tác; đồng bộ lại khi mở app |
| Response 200 nhưng dữ liệu canonical khác dự đoán | Không; dùng dữ liệu server | Server đã trả kết quả có thẩm quyền theo contract | Commit response server, giải thích business rule nếu cần |

### 8.1. Rollback UI là quyết định sản phẩm; reconciliation là xác minh server

Với status 0, client có thể rollback để không tiếp tục hiển thị “đã lưu thành công” khi chưa xác nhận. Nhưng server **có thể đã xử lý PATCH** và response bị mất. Nếu sau đó người dùng bấm nút lần nữa, rất có thể họ đang gửi lệnh dựa trên local state không còn khớp server.

Với tính năng yêu thích, một lựa chọn đơn giản là thông báo **“Không xác nhận được kết quả; hãy đồng bộ lại”**, rồi GET lại trước khi retry. Với thay đổi quan trọng hơn, nên có một state tường minh `unknown/reconciling` thay vì chỉ “failed”.

### 8.2. Tránh lệnh toggle ở server khi cần retry

So sánh hai API:

```http
PATCH /api/courses/C-101/favorite
Content-Type: application/json

{"favorite": true}
```

và

```http
POST /api/courses/C-101/toggle-favorite
```

Lệnh đầu phát biểu **trạng thái đích** (`favorite=true`). Với server xử lý theo semantics “đặt đúng giá trị”, lặp lại cùng request thường vẫn cho cùng trạng thái. Lệnh thứ hai phát biểu **hành động đảo trạng thái**: retry mù có thể đảo thêm lần nữa và làm sai kết quả. Tuy vậy, ngay cả PATCH đặt trạng thái đích cũng có thể gây side effect khác ở server (audit/event/trigger); cần xem hợp đồng API trước khi kết luận một retry hoàn toàn an toàn.

Với nghiệp vụ như đơn hàng/thanh toán, nên gửi **idempotency key** hoặc revision/operation ID do server hỗ trợ; không trông chờ một operator RxJS loại bỏ hoàn toàn giao dịch lặp.

### 8.3. Xung đột phiên bản bằng ETag/`If-Match`

Nếu Course có version/ETag do server trả:

```ts
import { HttpClient, HttpHeaders } from '@angular/common/http';
import type { Course } from './favorite-courses.store';

// Ví dụ request ở API adapter; server phải hỗ trợ ETag precondition.
function saveFavoriteWithVersion(
  http: HttpClient,
  id: string,
  desired: boolean,
  etag: string
) {
  return http.patch<Course>(
    '/api/courses/' + encodeURIComponent(id) + '/favorite',
    { favorite: desired },
    {
      headers: new HttpHeaders({ 'If-Match': etag })
    }
  );
}
```

Server chỉ áp dụng update nếu ETag đang khớp, nếu không có thể trả `412 Precondition Failed`. Khi gặp `412`, client rollback phần optimistic và GET lại để lấy Course + ETag mới, hoặc mời người dùng giải quyết conflict. **Không tự retry với ETag cũ** liên tục.

ETag giúp tránh **lost update giữa các client**, khác với operation token chỉ bảo vệ callback trong một JavaScript store. Hai loại version này giải quyết hai ranh giới khác nhau.

## 9. Đặt side effect ở ranh giới HTTP, không đặt trong `computed`/template

Trong ví dụ store:

```text
Template (click)
   -> store.toggleFavorite(id)                 command
       -> snapshot + Signal update           optimistic state
       -> HttpClient.patch                  asynchronous side effect
           -> next(savedCourse)                  commit
           -> error(HttpErrorResponse)           rollback
           -> finalize                           cleanup pending
       -> template đọc Signal                render
```

Đây là luồng một chiều có owner rõ. `Signal` là **state hiện tại**, không phải hàng đợi event; `HttpClient` là ranh giới I/O; `Subscription` thuộc store, nên không có nhiều component tự subscribe cùng một thao tác ghi.

Không nên làm:

```ts
// KHÔNG NÊN: mỗi lần computed được đánh giá có thể tạo PATCH.
const favoriteView = computed(() => {
  if (this.favorite()) {
    this.http.patch('/api/course/favorite', {}).subscribe();
  }
  return this.favorite();
});
```

`computed` là phép dẫn xuất có cache, có thể được tính lại khi consumer đọc và phụ thuộc đổi. Nó không định nghĩa một lệnh ghi “mỗi click đúng một lần”. Tương tự, gọi `http.patch(...).subscribe()` trong getter/template khiến side effect phụ thuộc vào số lần Angular đánh giá binding.

### 9.1. Nếu command đến từ RxJS `Subject`

Thay vì gọi `subscribe` bên trong mỗi handler, một facade có thể tập trung xử lý command:

```ts
import { DestroyRef, Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import type { Course } from './favorite-courses.store';
import {
  Subject, catchError, exhaustMap, map, of
} from 'rxjs';

interface SaveCommand {
  readonly id: string;
  readonly desired: boolean;
}

type SaveResult =
  | { readonly ok: true; readonly course: Course }
  | { readonly ok: false; readonly id: string };

@Injectable()
export class SingleWriteCommandFacade {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly commands$ = new Subject<SaveCommand>();

  readonly results: SaveResult[] = [];

  constructor() {
    this.commands$.pipe(
      // Đây là chính sách CHỈ MỘT mutation trong cả facade.
      exhaustMap(command =>
        this.http.patch<Course>(
          '/api/courses/' + encodeURIComponent(command.id) + '/favorite',
          { favorite: command.desired }
        ).pipe(
          map((course): SaveResult => ({ ok: true, course })),
          catchError(() => of<SaveResult>({
            ok: false,
            id: command.id
          }))
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(result => this.results.push(result));
  }

  save(id: string, desired: boolean): void {
    this.commands$.next({ id, desired });
  }
}
```

Đây là **ví dụ về ranh giới command**, **không phải một store optimistic hoàn chỉnh**: nó không lưu snapshot/rollback; `results` chỉ ghi nhận kết quả để quan sát. `exhaustMap` ở đây **bỏ mọi command mới** khi một request đang chạy, kể cả command của ID khác. Vì vậy nó không có cùng hợp đồng concurrency như `FavoriteCoursesStore` ở mục 5. Đừng thay thế cả store bằng ví dụ này khi sản phẩm yêu cầu cập nhật nhiều hàng song song.

Muốn giữ mỗi ID chỉ một mutation mà cho các ID khác song song, nên quản lý Map `id → pending operation` như store chính, hoặc phân nhóm stream theo ID với chính sách cleanup rõ ràng.

### 9.2. Vì sao không dùng `retry(3)` vô điều kiện trên PATCH?

`retry` subscribe lại source khi có lỗi. Với `HttpClient.patch`, điều đó có nghĩa **gửi lại mutation**. Đôi khi đây là chính sách đúng (API đặt trạng thái đích idempotent và server bảo đảm xử lý an toàn); đôi khi nó tạo thao tác trùng, event audit trùng hoặc xung đột version.

Phải phân loại lỗi:

- Retry có giới hạn cho lỗi tạm thời **chỉ nếu** hợp đồng mutation cho phép.
- Không retry mù với `401/403` hoặc `409/412`.
- Với lỗi mạng không rõ server đã ghi hay chưa, ưu tiên **reconciliation** hoặc idempotency key, không dùng retry như một cách “hy vọng”.
- Nếu có retry, **pending optimistic state** phải bao trùm *toàn bộ vòng retry*, không rollback sau lần lỗi đầu tiên rồi tiếp tục retry trong nền.

### 9.3. `HttpClient` là cold nhưng store không để consumer tự subscribe mutation

`HttpClient.patch<Course>(...)` trả Observable cold: chỉ bắt đầu HTTP khi `subscribe`. Nếu hai consumer tự subscribe cùng Observable cold, về nguyên tắc có thể khởi động hai PATCH. Do đó, không expose raw `mutation$` để nhiều nơi subscribe tùy ý khi mục đích là một lệnh nghiệp vụ. Trong store chính, một command tạo **một subscription do store sở hữu**; các component chỉ quan sát Signal phản ánh kết quả.

`shareReplay` có thể chia sẻ subscription trong một số trường hợp, nhưng **không phải giải pháp chống double-submit xuyên tab hoặc server**. Cơ chế đảm bảo duy nhất cho giao dịch quan trọng phải được thực thi ở backend.

## 10. Khi dùng NgRx: optimistic action, success và rollback action

Với nhiều component cùng thao tác một entity list, NgRx có thể làm rõ timeline dưới dạng **action**. Reducer thực hiện cập nhật optimistic **thuần**, Effect gửi HTTP và dispatch action thành công/thất bại. Trong ví dụ sau, ta chọn **xử lý các toggle tuần tự trên toàn feature** để snapshot cho lệnh sau được chụp **khi lệnh đến lượt thực hiện**. Đây là lựa chọn an toàn, dễ hiểu nhưng **khác** chính sách song song theo ID của Signal store phía trên.

### 10.1. Định nghĩa actions

Tệp `favorite.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

export const favoriteToggleClicked = createAction(
  '[Courses UI] Favorite Toggle Clicked',
  props<{ id: string }>()
);

export const favoriteOptimisticApplied = createAction(
  '[Courses API] Favorite Optimistic Applied',
  props<{
    id: string;
    operationId: number;
    desired: boolean;
  }>()
);

export const favoriteSaveSucceeded = createAction(
  '[Courses API] Favorite Save Succeeded',
  props<{
    id: string;
    operationId: number;
    savedCourse: Course;
  }>()
);

export const favoriteSaveFailed = createAction(
  '[Courses API] Favorite Save Failed',
  props<{
    id: string;
    operationId: number;
    message: string;
  }>()
);
```

### 10.2. Reducer lưu snapshot tại lúc áp dụng optimistic

Tệp `favorite.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import {
  Course, favoriteOptimisticApplied,
  favoriteSaveSucceeded, favoriteSaveFailed
} from './favorite.actions';

interface Pending {
  readonly operationId: number;
  readonly before: Course;
}

export interface FavoriteState {
  readonly byId: Readonly<Record<string, Course>>;
  readonly pending: Readonly<Record<string, Pending>>;
  readonly errors: Readonly<Record<string, string>>;
}

export const initialFavoriteState: FavoriteState = {
  byId: {},
  pending: {},
  errors: {}
};

function withoutKey<T>(
  record: Readonly<Record<string, T>>,
  id: string
): Record<string, T> {
  const next = { ...record };
  delete next[id];
  return next;
}

export const favoriteReducer = createReducer(
  initialFavoriteState,
  on(favoriteOptimisticApplied, (state, action): FavoriteState => {
    const before = state.byId[action.id];
    if (!before || state.pending[action.id]) return state;

    return {
      ...state,
      byId: {
        ...state.byId,
        [action.id]: { ...before, favorite: action.desired }
      },
      pending: {
        ...state.pending,
        [action.id]: { operationId: action.operationId, before }
      },
      errors: withoutKey(state.errors, action.id)
    };
  }),
  on(favoriteSaveSucceeded, (state, action): FavoriteState => {
    if (state.pending[action.id]?.operationId !== action.operationId) {
      return state;
    }
    if (action.savedCourse.id !== action.id) return state;

    return {
      ...state,
      byId: {
        ...state.byId,
        [action.id]: action.savedCourse
      },
      pending: withoutKey(state.pending, action.id)
    };
  }),
  on(favoriteSaveFailed, (state, action): FavoriteState => {
    const current = state.pending[action.id];
    if (!current || current.operationId !== action.operationId) {
      return state;
    }

    return {
      ...state,
      byId: {
        ...state.byId,
        [action.id]: current.before
      },
      pending: withoutKey(state.pending, action.id),
      errors: {
        ...state.errors,
        [action.id]: action.message
      }
    };
  })
);
```

**Giả định:** ví dụ reducer sẽ được tích hợp vào một feature có `byId` đã nạp Course từ GET. `initialFavoriteState` không chứa dữ liệu vì nó chỉ minh họa phần mutation; cần có action load success để đưa danh sách vào `byId` trong ứng dụng hoàn chỉnh.

Selector tối thiểu ở tệp `favorite.selectors.ts`, giả định reducer được đăng ký bằng feature key `'favorites'`:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import type { FavoriteState } from './favorite.reducer';

const selectFavoriteState =
  createFeatureSelector<FavoriteState>('favorites');

export const selectCourseById = (id: string) =>
  createSelector(selectFavoriteState, state => state.byId[id]);
```

### 10.3. Effect tuần tự hóa command rồi gửi action optimistic

Tệp `favorite.effects.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  EMPTY, catchError, concat, concatMap,
  map, of, switchMap, take
} from 'rxjs';
import type { Course } from './favorite.actions';
import {
  favoriteToggleClicked,
  favoriteOptimisticApplied,
  favoriteSaveSucceeded, favoriteSaveFailed
} from './favorite.actions';
import { selectCourseById } from './favorite.selectors';

@Injectable()
export class FavoriteEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);
  private readonly store = inject(Store);
  private sequence = 0;

  readonly toggle$ = createEffect(() => this.actions$.pipe(
    ofType(favoriteToggleClicked),
    // Xử lý các click theo thứ tự toàn feature.
    concatMap(({ id }) =>
      this.store.select(selectCourseById(id)).pipe(
        take(1),
        switchMap(course => {
          if (!course) return EMPTY;

          const operationId = ++this.sequence;
          const desired = !course.favorite;

          return concat(
            // Reducer lưu snapshot trước rồi đổi UI.
            of(favoriteOptimisticApplied({
              id, operationId, desired
            })),
            this.http.patch<Course>(
              '/api/courses/' + encodeURIComponent(id) + '/favorite',
              { favorite: desired }
            ).pipe(
              map(savedCourse =>
                savedCourse && savedCourse.id === id
                  ? favoriteSaveSucceeded({
                      id, operationId, savedCourse
                    })
                  : favoriteSaveFailed({
                      id,
                      operationId,
                      message: 'Phản hồi server không khớp bản ghi.'
                    })
              ),
              catchError(() => of(favoriteSaveFailed({
                id,
                operationId,
                message: 'Không lưu được yêu thích.'
              })))
            )
          );
        })
      )
    )
  ));
}
```

Selector `selectCourseById(id)` ở đây là selector factory của feature, cần được định nghĩa để đọc entity hiện tại từ `FavoriteState.byId`. Với `concatMap` toàn feature, click thứ hai (kể cả ID khác) sẽ **chờ** HTTP của click đầu hoàn tất rồi mới lấy snapshot; do đó không có hai mutation chồng nhau trong effect này. Đổi lại, UI của click đang nằm trong hàng đợi **chưa** optimistic ngay — đây là trade-off đã nêu rõ, không được trình bày như thể hai cách Signal và NgRx hoàn toàn giống nhau.

Effect cũng chuyển response bị thiếu Course hoặc có ID sai thành `favoriteSaveFailed` để reducer dọn pending và rollback; nếu chỉ bỏ qua response sai trong reducer, một operation có thể mắc kẹt ở trạng thái pending. Với response `204 No Content`, hãy sửa hợp đồng Effect để không chờ `Course` canonical như ví dụ này.

**Một lưu ý quan trọng:** trong reducer, action `favoriteOptimisticApplied` chỉ áp dụng khi entity tồn tại và chưa pending. Effect đang dựa vào hợp đồng **toàn feature được serialize**; nếu hệ thống có Effect khác cũng phát optimistic action lên cùng entity hoặc dữ liệu bị reset giữa hàng đợi, phải bổ sung gate/epoch/skip request theo phiên. Không thể chỉ “bỏ qua action trong reducer” rồi mặc định Effect sẽ tự bỏ qua HTTP tương ứng.

Để triển khai song song giữa các ID, có thể thêm bộ điều phối keyed ở facade/store, `groupBy` + `exhaustMap/concatMap` với cơ chế giải phóng group, hoặc một operation registry. Không nên thay `concatMap` bằng `mergeMap` đơn thuần nếu cùng ID có thể cập nhật liên tiếp và rollback dựa trên snapshot.

## 11. Kiểm thử Angular: optimistic state, commit và rollback bằng HTTP thật giả lập

`HttpTestingController` cho phép assert **đúng request HTTP, method, body, số lần gửi và kết quả**. Test không cần gọi backend thật; nó điều khiển được lúc nào request A/B trả response để kiểm tra thứ tự lỗi/hoàn tất.

Các test này dùng `FavoriteCoursesStore` ở mục 5. Vì `HttpClient` trả Observable cold và store subscribe ngay trong command, request PATCH xuất hiện sau `toggleFavorite`. `req.flush(...)` đưa response giả vào subscription. Không cần `fakeAsync` hay đợi timer vì luồng này không có delay.

### 11.1. Cấu hình TestBed và seed dữ liệu

Tệp `favorite-courses.store.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  Course, FavoriteCoursesStore
} from './favorite-courses.store';

describe('FavoriteCoursesStore optimistic update', () => {
  let store: FavoriteCoursesStore;
  let controller: HttpTestingController;

  const initial: Course[] = [
    { id: 'C-101', title: 'Angular', favorite: false },
    { id: 'C-202', title: 'RxJS', favorite: false }
  ];

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    store = TestBed.inject(FavoriteCoursesStore);
    controller = TestBed.inject(HttpTestingController);
  });

  function seed(): void {
    expect(store.load()).toBeTrue();
    const request = controller.expectOne('/api/courses');
    expect(request.request.method).toBe('GET');
    request.flush(initial);

    expect(store.loading()).toBeFalse();
    expect(store.courses()).toEqual(initial);
  }

  afterEach(() => {
    controller.verify({ ignoreCancelled: true });
  });

  it('optimistic ngay, thành công commit response server', () => {
    seed();

    expect(store.toggleFavorite('C-101')).toBeTrue();

    // Chưa flush HTTP, nhưng UI state đã đổi ngay.
    expect(store.courses()[0].favorite).toBeTrue();
    expect(store.isPending('C-101')).toBeTrue();
    expect(store.favoriteCount()).toBe(1);

    const request = controller.expectOne(
      '/api/courses/C-101/favorite'
    );
    expect(request.request.method).toBe('PATCH');
    expect(request.request.body).toEqual({ favorite: true });

    request.flush({
      id: 'C-101',
      title: 'Angular (server canonical)',
      favorite: true
    } satisfies Course);

    expect(store.courses()[0].title)
      .toBe('Angular (server canonical)');
    expect(store.courses()[0].favorite).toBeTrue();
    expect(store.isPending('C-101')).toBeFalse();
    expect(store.rowErrors()['C-101']).toBeUndefined();
  });

  it('rollback A không xóa kết quả thành công của B', () => {
    seed();

    expect(store.toggleFavorite('C-101')).toBeTrue();
    expect(store.toggleFavorite('C-202')).toBeTrue();
    expect(store.favoriteCount()).toBe(2);

    const requestA = controller.expectOne(
      '/api/courses/C-101/favorite'
    );
    const requestB = controller.expectOne(
      '/api/courses/C-202/favorite'
    );

    // Cho B thành công trước, A lỗi sau.
    requestB.flush({
      id: 'C-202', title: 'RxJS', favorite: true
    } satisfies Course);
    expect(store.isPending('C-202')).toBeFalse();

    requestA.flush({ message: 'Database unavailable' }, {
      status: 503,
      statusText: 'Service Unavailable'
    });

    expect(store.courses().find(c => c.id === 'C-101')?.favorite)
      .toBeFalse();
    expect(store.courses().find(c => c.id === 'C-202')?.favorite)
      .toBeTrue();
    expect(store.favoriteCount()).toBe(1);
    expect(store.isPending('C-101')).toBeFalse();
    expect(store.rowErrors()['C-101']).toContain('Không lưu');
    expect(store.rowErrors()['C-202']).toBeUndefined();
  });

  it('hai click cùng ID khi pending không tạo hai PATCH', () => {
    seed();

    expect(store.toggleFavorite('C-101')).toBeTrue();
    expect(store.toggleFavorite('C-101')).toBeFalse();

    const request = controller.expectOne(
      '/api/courses/C-101/favorite'
    );
    controller.expectNone(
      '/api/courses/C-202/favorite'
    );
    request.flush({
      id: 'C-101', title: 'Angular', favorite: true
    } satisfies Course);

    // Sau khi request hoàn tất có thể nhận command khác.
    expect(store.toggleFavorite('C-101')).toBeTrue();
    const second = controller.expectOne(
      '/api/courses/C-101/favorite'
    );
    expect(second.request.body).toEqual({ favorite: false });
    second.flush({
      id: 'C-101', title: 'Angular', favorite: false
    } satisfies Course);
    expect(store.courses()[0].favorite).toBeFalse();
  });

  it('409 rollback đúng ID và yêu cầu đồng bộ phiên bản', () => {
    seed();
    store.toggleFavorite('C-101');

    const request = controller.expectOne(
      '/api/courses/C-101/favorite'
    );
    request.flush({ message: 'Version conflict' }, {
      status: 409,
      statusText: 'Conflict'
    });

    expect(store.courses()[0].favorite).toBeFalse();
    expect(store.rowErrors()['C-101']).toContain('server');

    // Sau lỗi, có thể GET dữ liệu có thẩm quyền.
    expect(store.load()).toBeTrue();
    controller.expectOne('/api/courses').flush([
      { id: 'C-101', title: 'Angular (new revision)', favorite: true },
      { id: 'C-202', title: 'RxJS', favorite: false }
    ] satisfies Course[]);

    expect(store.courses()[0].title).toBe('Angular (new revision)');
    expect(store.courses()[0].favorite).toBeTrue();
    expect(store.rowErrors()['C-101']).toBeUndefined();
  });

  it('chặn GET ghi đè optimistic patch đang pending', () => {
    seed();
    store.toggleFavorite('C-101');

    expect(store.load()).toBeFalse();
    controller.expectNone('/api/courses');

    const request = controller.expectOne(
      '/api/courses/C-101/favorite'
    );
    request.flush({
      id: 'C-101', title: 'Angular', favorite: true
    } satisfies Course);

    // Lúc không còn mutation, người dùng được phép đồng bộ lại.
    expect(store.load()).toBeTrue();
    controller.expectOne('/api/courses').flush([
      { id: 'C-101', title: 'Angular', favorite: true },
      { id: 'C-202', title: 'RxJS', favorite: false }
    ] satisfies Course[]);
  });
});
```

Các test bên trong `describe` trên chia sẻ một helper `seed` và `beforeEach`. `satisfies Course` dùng TypeScript hỗ trợ toán tử `satisfies`; nếu codebase dùng TS cũ không có toán tử này, có thể gán mock vào biến có type `Course`. Trong code Angular hiện đại, dùng `satisfies` giúp phát hiện thiếu field trong response giả.

### 11.2. Test reset phiên: abort request và xóa optimistic state

Thêm test sau vào cùng `describe`:

```ts
it('resetSession dừng PATCH cũ và xóa state phiên cũ', () => {
  seed();
  store.toggleFavorite('C-101');

  const request = controller.expectOne(
    '/api/courses/C-101/favorite'
  );
  expect(request.cancelled).toBeFalse();
  expect(store.courses()[0].favorite).toBeTrue();

  store.resetSession();

  expect(request.cancelled).toBeTrue();
  expect(store.courses()).toEqual([]);
  expect(store.pendingIds()).toEqual([]);
  expect(store.rowErrors()).toEqual({});
  expect(store.listError()).toBeNull();
  expect(store.favoriteCount()).toBe(0);

  // Phiên mới có thể tải dữ liệu của chính mình.
  expect(store.load()).toBeTrue();
  controller.expectOne('/api/courses').flush([
    { id: 'C-303', title: 'NgRx', favorite: false }
  ] satisfies Course[]);
  expect(store.courses()[0].id).toBe('C-303');
});
```

Test này chứng minh **teardown phía client và xóa cache local**, không chứng minh server đã rollback PATCH C-101. Nếu server kịp xử lý trước lúc client hủy, dữ liệu của phiên cũ có thể đã thay đổi; hệ thống cần ngữ cảnh auth và cơ chế xác nhận phía server.

### 11.3. Test GET đang tải chặn optimistic PATCH

Thêm vào cùng `describe`:

```ts
it('không cho PATCH khi GET đang nạp danh sách', () => {
  expect(store.load()).toBeTrue();
  const pendingGet = controller.expectOne('/api/courses');

  expect(store.loading()).toBeTrue();
  expect(store.toggleFavorite('C-101')).toBeFalse();
  controller.expectNone('/api/courses/C-101/favorite');

  pendingGet.flush(initial);
  expect(store.loading()).toBeFalse();
  expect(store.toggleFavorite('C-101')).toBeTrue();

  controller.expectOne('/api/courses/C-101/favorite').flush({
    id: 'C-101', title: 'Angular', favorite: true
  } satisfies Course);
});
```

### 11.4. Test reducer NgRx thuần: stale operation không được rollback

Không cần HTTP để kiểm thử reducer:

```ts
import {
  favoriteOptimisticApplied, favoriteSaveFailed
} from './favorite.actions';
import {
  favoriteReducer, initialFavoriteState
} from './favorite.reducer';

it('NgRx rollback đúng snapshot và bỏ action stale', () => {
  const seedState = {
    ...initialFavoriteState,
    byId: {
      'C-101': {
        id: 'C-101', title: 'Angular', favorite: false
      }
    }
  };

  const optimistic = favoriteReducer(
    seedState,
    favoriteOptimisticApplied({
      id: 'C-101', operationId: 7, desired: true
    })
  );
  expect(optimistic.byId['C-101'].favorite).toBeTrue();

  const stale = favoriteReducer(
    optimistic,
    favoriteSaveFailed({
      id: 'C-101',
      operationId: 6, // Operation khác, không còn quyền rollback.
      message: 'Old error'
    })
  );
  expect(stale).toBe(optimistic);

  const restored = favoriteReducer(
    optimistic,
    favoriteSaveFailed({
      id: 'C-101',
      operationId: 7,
      message: 'Server unavailable'
    })
  );
  expect(restored.byId['C-101'].favorite).toBeFalse();
  expect(restored.pending['C-101']).toBeUndefined();
  expect(restored.errors['C-101']).toBe('Server unavailable');
});
```

Reducer test kiểm logic thuần: một failure có token cũ không được làm thay đổi state, còn failure khớp operation phục hồi snapshot. Nhưng nó **không thay** test Effect/HTTP: ở production vẫn phải đảm bảo một command không tạo nhiều PATCH ngoài ý muốn.

## 12. Marble test: thứ tự command khác với việc hoàn tác HTTP thực tế

NgRx Effect ở mục 10 dùng `concatMap` để serialize mutation toàn feature. Có thể chứng minh **thứ tự các inner Observable** bằng `TestScheduler`:

```ts
import { concatMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('concatMap đợi mutation A complete trước khi bắt đầu B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    // A ở frame 1, B ở frame 3; outer complete ở frame 8.
    const commands$ = hot('-a-b----|', {
      a: 'C-101',
      b: 'C-202'
    });

    // Mỗi mutation cần 3 frame để phát và frame thứ 4 complete.
    const output$ = commands$.pipe(
      concatMap(id => cold('---x|', { x: id }))
    );

    expectObservable(output$).toBe('----a---b|', {
      a: 'C-101',
      b: 'C-202'
    });
  });
});
```

Trong test này, B được phát khi A còn chạy, nhưng `concatMap` **chưa subscribe B** cho tới khi A complete. `TestScheduler` kiểm thời gian **Observable**, không phải network. Để chứng minh PATCH B thực sự chỉ bắt đầu sau A, cần kết hợp Effect với `HttpTestingController` trong test tích hợp.

### Phân biệt ba cấp kiểm thử

| Cấp | Dữ liệu kiểm | Ví dụ |
| --- | --- | --- |
| Reducer/state thuần | Snapshot, token và biến đổi state có đúng không? | Test `favoriteReducer` hoặc Signal store |
| RxJS scheduling | Command có bị queue/bỏ/thay thế theo operator không? | `TestScheduler` cho `concatMap`/`exhaustMap` |
| HTTP integration | Có bao nhiêu request? Request cũ có bị abort? Body và response ra sao? | `HttpTestingController`, `expectOne`, `flush`, `cancelled` |

Muốn kiểm được **rollback khi lỗi** thì phải assert cả **state sau lỗi** và **request đã thất bại**. Một dòng `console.log('rollback')` không chứng minh giao diện không làm mất cập nhật thành công khác.

## 13. Optimistic UI phức tạp hơn: overlay và reconciliation

Ví dụ Signal store ở mục 5 cố ý chặn GET trong lúc còn mutation. Nếu ứng dụng có WebSocket, polling, nhiều tab hoặc cần refresh nền liên tục, chính sách ấy có thể quá hạn chế. Khi đó, nên tách:

1. **Server base:** snapshot mới nhất đã được xác nhận từ API.
2. **Pending operations:** danh sách mutation lạc quan đang chờ, mỗi operation có ID, entity ID và desired patch.
3. **Rendered view:** dữ liệu được tính từ base và overlay các operation đang pending.

```text
serverBase:     C-101.favorite=false, C-202.favorite=true
pendingOverlay: [op42: C-101.favorite=true]
renderedView:   C-101.favorite=true, C-202.favorite=true

Nếu op42 thành công:
  cập nhật base theo response server;
  xóa op42 khỏi overlay;
  view vẫn đúng dữ liệu đã commit.

Nếu op42 thất bại:
  xóa op42 khỏi overlay;
  view tự trở về C-101.favorite=false theo base;
  không sửa C-202.
```

Đây là một **mô hình** chứ không phải lời khuyên phải viết lại mọi store bằng overlay. Nó giải quyết bài toán GET/realtime cập nhật đồng thời optimistic; đổi lại cần chính sách merge khi phiên bản server mới không khớp snapshot mutation.

### 13.1. Phác thảo dẫn xuất overlay bằng `computed`

```ts
import { computed, signal } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

interface FavoriteOperation {
  readonly operationId: number;
  readonly id: string;
  readonly desired: boolean;
}

const serverBase = signal<ReadonlyArray<Course>>([]);
const pending = signal<ReadonlyArray<FavoriteOperation>>([]);

const rendered = computed(() => {
  const latestById = new Map<string, FavoriteOperation>();
  for (const operation of pending()) {
    latestById.set(operation.id, operation);
  }

  return serverBase().map(course => {
    const operation = latestById.get(course.id);
    return operation
      ? { ...course, favorite: operation.desired }
      : course;
  });
});
```

`computed` **chỉ tính dữ liệu**, không gọi HTTP. Nếu GET trả snapshot mới, cập nhật `serverBase`; overlay của mutation còn pending vẫn tiếp tục được áp. Nếu mutation thất bại, xóa đúng operation ID khỏi `pending`; view tự dẫn xuất lại. Nếu thành công, cập nhật base theo server trước rồi mới xóa overlay để tránh nhấp nháy về giá trị cũ.

**Không đủ cho mọi race:** ví dụ chọn operation mới nhất theo ID khi có nhiều operation pending, nhưng không định nghĩa thứ tự thực thi trên server, rollback dependency chain hay conflict resolution. Muốn cho phép nhiều mutation chồng trên cùng entity, cần một giao thức nhất quán **theo revision/opId** với backend hoặc một hàng đợi serialize theo key. `computed` không thể tự giải quyết thứ tự commit mạng.

### 13.2. Cách xử lý giá trị canonical khác optimistic

Giả sử client gửi favorite=true, nhưng server trả:

```json
{
  "id": "C-101",
  "title": "Angular Signals",
  "favorite": false
}
```

Nếu API nói response là kết quả **đã lưu sau khi áp business rule**, hãy dùng `favorite=false` từ server. Không giữ giá trị optimistic `true` chỉ vì HTTP trả 2xx. Có thể hiển thị chú thích về lý do server không nhận cập nhật nếu API có mã nghiệp vụ thích hợp.

Nếu server trả `202 Accepted` cho job bất đồng bộ chưa hoàn tất, **không được tự suy rằng dữ liệu đã commit**. Hợp đồng cần một trạng thái `queued/processing` và cơ chế polling/subscription để xác định kết quả sau cùng trước khi chuyển sang confirmed.

### 13.3. Ranh giới undo của người dùng khác rollback do lỗi

Hai hành động có vẻ giống nhau nhưng bản chất khác:

- **Rollback do lỗi:** khôi phục tác động tạm thời vì operation không được xác nhận, không nhất thiết tạo request bù.
- **Undo theo yêu cầu người dùng sau khi save thành công:** server đã commit A; muốn đảo ngược cần một **mutation B mới** hoặc một endpoint undo do server hỗ trợ.

Ví dụ người dùng bấm “Hoàn tác” sau khi PATCH favorite=true đã hoàn tất thành công: bạn **không** chỉ `signal.set(false)` rồi coi server đã biết. Phải gửi PATCH favorite=false (hoặc action undo có ý nghĩa nghiệp vụ), theo dõi pending/error như mutation bình thường.

## 14. Checklist khi thiết kế hoặc chẩn đoán rollback

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra/sửa |
| --- | --- | --- |
| Bấm Yêu thích nhưng UI chậm mới đổi | Đang dùng pessimistic update | Nếu thao tác có thể đảo, cân nhắc optimistic state trước HTTP |
| HTTP lỗi nhưng biểu tượng vẫn bật | Quên rollback hoặc nuốt error bằng `EMPTY` | Catch error đúng subscription, phục hồi snapshot và báo lỗi |
| A lỗi làm B mất kết quả đã lưu | Restore cả mảng cũ | Rollback theo ID/field/operation, cập nhật bất biến |
| Double-click cùng hàng gây nhiều PATCH | Không có pending guard hoặc command queue | Single-flight theo ID, disable hàng pending |
| Bấm B bị bỏ khi A đang pending | `exhaustMap` ở scope **toàn danh sách** | Dùng keyed concurrency hoặc pending Map nếu cần khác ID song song |
| Request cũ trả sau và ghi đè state mới | Thiếu operation token/version | Kiểm token; dùng server revision/ETag khi cần |
| Dùng `switchMap` hủy PATCH rồi cho rằng backend không ghi | Client unsubscribe không hoàn tác server | Serialize/đặt state đích, idempotency và reconcile |
| GET trong lúc PATCH pending làm UI nhấp nháy | GET base ghi đè optimistic state | Chặn GET tạm thời hoặc thiết kế overlay server-base |
| HTTP 200 nhưng response khác dự đoán | Server có canonical result | Commit response thật; xử lý validation/business rule |
| HTTP 204 mà code mong `Course` | Sai contract response | Đổi kiểu/commit policy, đừng cast `void` thành Course |
| Mất mạng, UI rollback nhưng server đã đổi | Không chắc kết quả ghi | Hiển thị trạng thái chưa xác nhận, GET/reconcile |
| 409/412 mà client retry mãi | Version đã cũ | Lấy bản mới và ETag mới; để user giải quyết conflict |
| POST lặp làm tạo hai giao dịch | Không có idempotency trên server | Dùng idempotency key, constraint phía server |
| Đổi tài khoản nhưng thấy Course cũ | Root state/cache không reset | Hủy subscription, reset state theo session |
| Component destroy làm mất request đang ghi | State/HTTP sở hữu bởi component ngắn hạn | Định nghĩa owner phù hợp; không mặc định auto-cancel mutation |
| Lỗi HTTP làm toàn bộ command stream chết | `catchError` đặt ngoài luồng action lâu dài | Catch trong inner và phát state/action lỗi |
| Không biết request nào sinh từ click nào | Thiếu operation ID/correlation ID | Gắn ID vào command, state và log phù hợp |
| Test chỉ nhìn màu nút, không kiểm network | Không bắt số PATCH và thứ tự response | `HttpTestingController.expectOne`, body, `flush` và rollback state |

## 15. Bài tập thực hành

### Bài 1 — Chọn optimistic hay pessimistic

Đối với mỗi nghiệp vụ dưới đây, chọn optimistic, pessimistic hoặc một chiến lược hai giai đoạn và giải thích rủi ro:

1. Bật/tắt Yêu thích một khóa học.
2. Chuyển tiền giữa hai tài khoản.
3. Đổi tên hiển thị của hồ sơ người dùng.
4. Xóa vĩnh viễn một tài liệu không thể phục hồi.
5. Gửi yêu cầu tham gia khóa học mà server phải duyệt.

Hãy phân biệt phản hồi UI “đã nhận thao tác” với thông báo “server đã xác nhận thành công”.

### Bài 2 — Tìm lỗi rollback toàn danh sách

Ban đầu:

```text
Course A: favorite=false
Course B: favorite=false
```

A optimistic thành true; tiếp theo B optimistic thành true. B được server xác nhận, nhưng A nhận lỗi `503`. Một implementation gán lại **toàn bộ** `Course[]` được snapshot trước khi A bắt đầu. Kết quả sẽ là gì? Kết quả đúng phải là gì? Viết hàm TypeScript `rollbackOnlyId` không làm mất thành công của B.

### Bài 3 — Hai click cùng ID

Người dùng bấm Yêu thích C-101 hai lần trong 100 ms, PATCH đầu chưa hoàn tất. Với ba chính sách sau, click thứ hai được xử lý thế nào?

- `exhaustMap` toàn danh sách.
- `concatMap` toàn danh sách.
- `Map<string, PendingMutation>` kiểm tra theo ID như service bài học.

Giải thích vì sao `exhaustMap` toàn danh sách có thể không phù hợp khi người dùng đồng thời bấm C-202.

### Bài 4 — HTTP 2xx nhưng giá trị khác dự đoán

Client vừa optimistic `favorite=true` cho C-101, server trả `200` cùng `{id:'C-101',favorite:false,title:'Angular'}`. Nên dùng optimistic value hay response server? Nếu server trả `204 No Content` thay cho Course thì cần đổi gì ở API và service?

### Bài 5 — Trường hợp server đã commit nhưng mất response

Client gửi `PATCH favorite=true`, server đã lưu rồi nhưng kết nối đứt trước response. Client nhận `HttpErrorResponse status=0`. Nếu UI rollback thành false, có thể xuất hiện bất nhất gì? Thiết kế bước **reconciliation** trước khi người dùng gửi retry; nên hiển thị trạng thái nào?

### Bài 6 — Xung đột phiên bản `409/412`

Client A đọc Course version 5, client B cập nhật thành version 6. Client A thử lưu với `If-Match` chứa ETag version 5, server trả `412`. Nêu thứ tự thao tác đúng trên UI; vì sao không tự retry mãi cùng ETag? Operation token trong Angular có thay thế ETag ở server được không?

### Bài 7 — Kiểm thử rollback có concurrency

Viết test `HttpTestingController` thực hiện:

```text
GET -> A=false, B=false
toggle(A) -> PATCH A pending, A=true
toggle(B) -> PATCH B pending, B=true
flush PATCH B thành công
flush PATCH A lỗi 500
EXPECT: A=false, B=true, pendingIds=[]
```

Test phải kiểm body của cả hai PATCH và không dùng HTTP thật. Tại sao assert mỗi thông báo lỗi thôi chưa đủ?

### Bài 8 — Kiểm tra owner và reset

Một root store còn PATCH pending khi user A logout. User B login trên cùng tab. Nếu callback A chạy sau khi dữ liệu B đã được GET, hậu quả là gì? Hãy dùng `Subscription`, token và `resetSession()` để bảo đảm không còn dữ liệu/callback của A ảnh hưởng B. Việc cancel client có chứng minh server A không xử lý không?

### Bài 9 — Overlay optimistic

Thiết kế hai Signal:

```ts
const serverBase = signal<ReadonlyArray<Course>>([]);
const pending = signal<ReadonlyArray<{
  operationId: number;
  id: string;
  desired: boolean;
}>>([]);
```

Viết `computed` để hiển thị `favorite` từ mutation pending của cùng ID nếu có; ngược lại dùng snapshot server. Khi request thất bại, cần sửa Signal nào? Khi thành công, nên cập nhật gì **trước** khi xóa overlay để tránh nhấp nháy?

### Bài 10 — Phân biệt undo và rollback

Người dùng đã yêu thích thành công C-101. Năm giây sau, họ bấm “Hoàn tác”. Đây có phải rollback của một request lỗi không? Chỉ sửa `Signal` có đủ không? Hãy mô tả mutation bù và cách xử lý lỗi của chính mutation bù.

### Bài 11 — Review một implementation sai

Xét đoạn rút gọn:

```ts
toggle(id: string): void {
  const before = this.courses();
  this.courses.update(rows =>
    rows.map(row => row.id === id
      ? { ...row, favorite: !row.favorite }
      : row
    )
  );

  this.http.patch('/api/toggle/' + id, {}).pipe(
    switchMap(() => this.http.get<Course[]>('/api/courses'))
  ).subscribe({
    next: rows => this.courses.set(rows),
    error: () => this.courses.set(before)
  });
}
```

Tìm tối thiểu **sáu rủi ro** về semantics toggle, rollback, concurrency, response đến trễ, request hủy, số subscription, hoặc lỗi mạng. Đề xuất thay đổi theo từng rủi ro.

## 16. Đáp án gợi ý

1. **Bài 1:** Yêu thích thường hợp optimistic với rollback; đổi tên hồ sơ cũng có thể optimistic nếu dữ liệu đơn giản và có validation/reconciliation. Chuyển tiền và xóa vĩnh viễn nên đợi xác nhận có thẩm quyền, hoặc hiển thị `pending` rõ ràng thay vì “đã hoàn tất”. Yêu cầu cần duyệt chỉ có thể optimistic ở trạng thái “đã gửi yêu cầu”, không giả lập “đã được chấp nhận”.
2. **Bài 2:** Restore cả mảng về trước A khiến B=false dù B đã thành công — sai. Đúng là A=false, B=true. `rollbackOnlyId(rows,id,before)` trả `rows.map(row => row.id === id ? { ...before } : row)`; cần token guard nếu có nhiều operation cùng ID.
3. **Bài 3:** `exhaustMap` toàn danh sách bỏ click sau trong khi request trước chạy, kể cả click khác ID. `concatMap` đưa click thứ hai vào queue, chờ request trước complete; snapshot phải chụp khi đến lượt. Pending Map theo ID trả false cho click C-101 thứ hai nhưng vẫn cho phép C-202. Không dùng `switchMap` để tin rằng PATCH cũ đã được server rollback.
4. **Bài 4:** Dùng dữ liệu server canonical `favorite=false` và giải thích nếu business rule có lý do từ chối. Nếu endpoint trả `204`, đừng dùng `patch<Course>` để đọc thuộc tính Course; khai báo kiểu `void`, và sau thành công hoặc giữ giá trị gửi đã được xác nhận theo hợp đồng, hoặc GET lại để có Course canonical.
5. **Bài 5:** UI có thể hiển thị false trong khi server thực sự đã lưu true. Nên hiển thị trạng thái “kết quả chưa xác nhận”, cho người dùng GET/reconcile dữ liệu hiện tại rồi mới retry có chủ đích. Với ghi quan trọng, dùng idempotency key/operation ID được backend hỗ trợ.
6. **Bài 6:** Khi `412`, rollback optimistic cục bộ, báo conflict, GET Course/ETag mới, hiển thị khác biệt và cho người dùng áp dụng lại dựa trên version mới nếu phù hợp. Operation token trong client chỉ ngăn callback lỗi thời, **không** ngăn client khác ghi lên server.
7. **Bài 7:** Dùng `provideHttpClient()` + `provideHttpClientTesting()`, `controller.expectOne` cho GET/PATCH, `request.flush(...)` theo thứ tự B rồi A, assert cả mảng và pending. Chỉ kiểm tra lỗi không phát hiện B bị xóa nhầm bởi rollback A.
8. **Bài 8:** Nếu không reset, callback A có thể chèn dữ liệu riêng của A vào state của B, gây lỗi bảo mật. Unsubscribe các request thuộc A, xóa state và operation registry, tăng/kiểm token phiên; request gốc có thể vẫn đã được server xử lý. Tải dữ liệu mới dưới identity B với auth phù hợp.
9. **Bài 9:** `computed` đọc `serverBase()` và overlay những operation từ `pending()` theo ID. Khi thất bại, xóa operation tương ứng khỏi pending, không mutate base; khi thành công, cập nhật base theo response server **trước** rồi xóa overlay. Nếu nhiều pending cùng ID, phải quy định thứ tự/phiên bản hoặc serialize.
10. **Bài 10:** Undo sau success là **mutation mới**, ví dụ PATCH favorite=false, không phải rollback lỗi. Phải có pending/success/error riêng cho lệnh bù. Chỉ đổi Signal có thể khiến UI và server lệch nhau.
11. **Bài 11:** (i) Snapshot cả mảng làm mất update khác; (ii) server endpoint toggle khó retry an toàn; (iii) không guard double-click; (iv) thiếu operation ID và xử lý response cũ; (v) GET sau PATCH có thể ghi đè optimistic operation khác; (vi) lỗi network không chắc server chưa ghi; (vii) method không xác định scope/lifecycle và teardown subscription; (viii) không xử lý canonical response/validation/conflict. Sửa theo chính sách single-flight per ID, PATCH đặt trạng thái đích, rollback đúng entity, token, owner, error state và reconciliation.

## 17. Ghi nhớ

**Optimistic update không phải “đổi Signal rồi đảo lại nếu lỗi”; đó là một giao thức ghi tạm giữa UI và server.** Đối với mỗi command, hãy xác định:

1. **Giá trị trước thao tác** và phạm vi snapshot cần phục hồi.
2. **Operation ID** gắn với entity hoặc phiên để callback cũ không có quyền ghi state mới.
3. **Chính sách concurrency**: chặn cùng ID, serialize theo ID, hay quản lý overlay nhiều mutation.
4. **Kết quả server**: response canonical nào được commit và lỗi nào cần rollback/reconciliation.
5. **Owner/lifecycle**: ai giữ subscription và ai hủy khi logout, destroy, đổi route.
6. **Khả năng không chắc chắn**: client mất response không đồng nghĩa backend chưa ghi.

Trong Angular, có thể giữ state bằng **Signals**, xử lý tác vụ với **HttpClient/RxJS**, hoặc dùng **NgRx actions/reducer/Effects** khi state chia sẻ nhiều feature. Với thao tác đơn giản, cập nhật ngay và rollback theo ID giúp UI nhanh mà không làm mất dữ liệu bản ghi khác. Với thao tác nhiều người dùng hoặc giá trị quan trọng, phải bổ sung **version/ETag, idempotency và reconciliation phía server**.

**Tiêu chí kiểm thử tối thiểu:** UI đổi trước response; request body đúng; success commit canonical; failure rollback **đúng mutation**; các ID khác không bị ảnh hưởng; click trùng không tạo PATCH ngoài ý muốn; reset phiên không để request cũ sửa state mới.

## Tài liệu tham khảo

- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): `HttpClient`, request Observable cold và phương thức PATCH.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush` và kiểm tra hủy.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, cập nhật state và equality.
- [Angular — Dependency injection](https://angular.dev/guide/di): phạm vi service, root injector, provider và vòng đời.
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef): cleanup theo injection context.
- [RxJS — Observable](https://rxjs.dev/guide/observable): subscribe, teardown và terminal events.
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize): cleanup khi complete/error/unsubscribe.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy luồng con khi có command mới; phù hợp với GET latest-wins.
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap): bỏ command mới khi một request đang chạy.
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap): queue mutation theo thứ tự.
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap): chạy các thao tác độc lập song song.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): kiểm thử thứ tự xử lý command.
- [NgRx — Store](https://ngrx.io/guide/store): reducer, action và state bất biến.
- [NgRx — Effects](https://ngrx.io/guide/effects): tác vụ bất đồng bộ theo action.
- [MDN — HTTP PATCH](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/PATCH): semantics của PATCH và idempotency theo hợp đồng.
- [MDN — If-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match): điều kiện cập nhật bằng ETag và lỗi `412`.







