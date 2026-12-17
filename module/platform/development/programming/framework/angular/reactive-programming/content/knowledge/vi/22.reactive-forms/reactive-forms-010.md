# Tự động lưu với chiến lược tuần tự, hủy hoặc gộp đúng nghiệp vụ

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular kết hợp **Signals, RxJS và NgRx** để quản lý trạng thái, luồng sự kiện và dữ liệu bất đồng bộ. **Reactive Forms** cung cấp `valueChanges`, `statusChanges` và các API cập nhật control; RxJS giúp biến thay đổi form thành luồng HTTP có **chính sách đồng thời** (*concurrency policy*) tường minh.

Tự động lưu (*autosave*) nghe có vẻ đơn giản: người dùng sửa biểu mẫu thì gửi `PUT` hoặc `PATCH`. Nhưng một biểu mẫu có thể phát nhiều thay đổi trong lúc request trước chưa hoàn tất. Nếu các request đến server hoặc được xác nhận không đúng thứ tự, bản nháp mới có thể bị dữ liệu cũ ghi đè. Nếu dùng toán tử hủy không phù hợp, thay đổi quan trọng có thể không được lưu. Nếu dùng toán tử bỏ sự kiện mới, người dùng có thể mất các chỉnh sửa trong khi nút vẫn hiện “Đã lưu”.

Bài thuộc chương **Biểu mẫu phản ứng**, đúng đề mục **“Tự động lưu với chiến lược tuần tự, hủy hoặc gộp đúng nghiệp vụ”**. Trọng tâm là **chọn toán tử RxJS dựa trên hợp đồng nghiệp vụ**, không chọn theo thói quen.

Sau bài này, bạn có thể:

1. Phân biệt **thay đổi đang nhập**, **snapshot hợp lệ chờ lưu**, **request đang chạy** và **revision đã được server xác nhận**.
2. Chọn `concatMap` cho những lần lưu cần **tuần tự**, `switchMap` cho tác vụ **chỉ quan tâm kết quả mới nhất**, `mergeMap` cho các tác vụ **độc lập**, và `exhaustMap` cho lệnh **không nhận click mới khi đang chạy**.
3. Phối hợp `valueChanges` với `debounceTime`, `distinctUntilChanged`, validation, `getRawValue()` và `takeUntilDestroyed`.
4. Thiết kế trạng thái `idle / pending / saving / saved / error / invalid` và tránh báo “Đã lưu” khi một chỉnh sửa mới hơn còn chờ.
5. Phân biệt **hủy subscription ở client** với **cam kết server không ghi dữ liệu**; nhận biết nhu cầu version/`ETag` và chống ghi đè giữa nhiều phiên.
6. Viết một component Angular có **hàng đợi lưu tuần tự**, nút thử lại, teardown và các Signal trạng thái chỉ đọc.
7. Kiểm thử bằng `HttpTestingController`: debounce, thứ tự request, lỗi, retry, form không hợp lệ và hủy khi component bị destroy.

> **Nguyên tắc:** `debounceTime` quyết định **lúc nào đưa một snapshot vào luồng lưu**; `concatMap`, `switchMap`, `mergeMap` và `exhaustMap` quyết định **chuyện gì xảy ra khi còn request chưa xong**. Hai nhóm quyết định này **không thay thế nhau**.

## 1. Bài toán: ba lần chỉnh sửa, hai request HTTP

Giả sử người dùng đang biên tập bản nháp khóa học `draft-42`. API giả định:

```text
PUT /api/drafts/draft-42

Body:
{ "title": "Angular Reactive", "notes": "..." }

Response:
{ "savedAt": "2026-12-16T08:00:00Z" }
```

Dữ kiện thời gian dưới đây **chỉ là ví dụ học tập**, không dựa trên mạng thật:

| Thời điểm | Sự kiện | Snapshot |
| --- | --- | --- |
| T0 | Form đang có dữ liệu cũ | `title = 'Angular'` |
| T1 | Người dùng sửa title | `'Angular R'` |
| T2 | Người dùng tiếp tục sửa | `'Angular Reactive'` |
| T3 | Sau khoảng debounce, request #1 bắt đầu | `'Angular Reactive'` |
| T4 | Trong lúc #1 còn chờ, người dùng sửa tiếp | `'Angular Reactive Programming'` |
| T5 | Request #2 được hình thành | Snapshot mới hơn |
| T6 | Server phản hồi hoặc xử lý hai yêu cầu | Thứ tự có thể khác nhau |

Điều mong muốn thường là: **server cuối cùng giữ bản nháp mới nhất đã được xác nhận**. Nhưng điều này phải được định nghĩa ở hai cấp:

- **Trong một phiên biên tập:** request của phiên đó cần có chính sách thứ tự hoặc kiểm soát phiên bản.
- **Giữa nhiều tab/thiết bị/người dùng:** thứ tự client đơn lẻ chưa đủ; cần hợp đồng **optimistic concurrency** hoặc hòa giải xung đột ở server.

### 1.1. Timeline: lỗi với hai request song song

```text
thời gian ─────────────────────────────────────────────────────────>

edit:            S1 ───────────── S2
                  │                │
HTTP save S1:     [──────────────────────── response S1 ]
HTTP save S2:                      [───── response S2 ]
                                         │                │
server state nếu hoàn thành theo response:
                                         S2 ──────────── S1  ✗
```

Nếu server áp dụng ghi theo thứ tự hoàn tất và S1 hoàn tất **sau** S2, nội dung cũ có thể ghi đè nội dung mới. Thứ tự response không phải lúc nào cũng tương ứng chính xác với thời điểm commit, nên bài kiểm thử client cần xác định rõ giả định backend.

Một giải pháp cho **một luồng ghi cùng bản nháp** là không gửi S2 trước khi S1 kết thúc:

```text
edit:          S1 ──── S2
HTTP save:     [ S1 ] [ S2 ]
server state:     S1     S2  ✓ (nếu server xác nhận sau khi đã commit)
```

Đây là mô hình phổ biến của `concatMap`. Tuy nhiên nếu mất mạng hoặc server trả lỗi, ta vẫn cần mô hình trạng thái và retry rõ ràng; chỉ đổi operator không tự giải quyết mọi failure mode.

## 2. Bốn flattening operator, bốn chính sách khác nhau

Một Observable nguồn có thể phát các snapshot form. Hàm `save(snapshot)` trả về một **inner Observable** HTTP. Flattening operator quyết định cách quản lý các inner khi snapshot mới xuất hiện.

| Operator | Khi request cũ chưa xong mà snapshot mới đến | Tình huống thường phù hợp | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| `concatMap` | **Xếp hàng** và bắt đầu request tiếp theo sau khi request trước hoàn tất | Lưu cùng bản nháp cần giữ thứ tự | Hàng đợi dài, chậm, cần quản lý lỗi và trạng thái |
| `switchMap` | **Unsubscribe** request cũ, chỉ theo dõi request mới | Tra cứu gợi ý, kiểm tra server, preview mới nhất | Hủy phía client **không bảo đảm** server không ghi bản cũ |
| `mergeMap` | Chạy **song song** các request; có thể giới hạn concurrency | Upload/tác vụ của các thực thể độc lập | Ghi cùng bản nháp có thể hoàn tất đảo thứ tự |
| `exhaustMap` | **Bỏ qua** emission mới khi request cũ chưa xong | Chống bấm lặp nút Gửi/Thanh toán | Tự động lưu có thể **mất** chỉnh sửa phát sinh trong lúc đang lưu |

### 2.1. Minh họa với các snapshot A, B, C

```text
Nguồn form:       A ── B ── C
                  │    │    │

concatMap:        [save A] [save B] [save C]
switchMap:        [save A ×] [save B ×] [save C]
mergeMap:         [save A ──────]
                       [save B ──]
                            [save C ───]
exhaustMap:       [save A ──────]    (B và C bị bỏ qua)
```

Ký hiệu `×` mô tả **hủy subscription của inner cũ**, không khẳng định server đã rollback dữ liệu. Trong thực tế, nếu A hoàn thành trước khi B phát thì `switchMap` vẫn chuyển kết quả A; nó chỉ thay thế inner **đang hoạt động** khi emission mới tới.

### 2.2. Một operator không quyết định toàn bộ kiến trúc

Ngoài chọn operator, cần trả lời:

- **Một hay nhiều bản nháp?** Một hàng đợi cho toàn ứng dụng có thể gây nghẽn không cần thiết; nhiều hàng đợi độc lập cần key theo entity.
- **Snapshot được tạo khi nào?** Tại `valueChanges`, sau debounce, hay khi click?
- **Form có hợp lệ không?** Nếu invalid, có được gửi nháp chưa hoàn chỉnh không?
- **Server xác nhận điều gì?** Thành công HTTP nghĩa là dữ liệu đã được commit hay chỉ nhận vào hàng đợi xử lý?
- **Các lần save có idempotent không?** `PUT` cùng body thường idempotent về ý nghĩa, `POST` tạo bản ghi mới thì không mặc định.
- **Có nhiều tab không?** Cần version/token chống xung đột.

## 3. `valueChanges` không phải một Observable dữ liệu đã được lưu

Reactive Forms cung cấp luồng thay đổi của control và group:

```ts
import { FormControl, FormGroup, Validators } from '@angular/forms';

const form = new FormGroup({
  title: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.maxLength(80)]
  }),
  notes: new FormControl('', {
    nonNullable: true,
    validators: [Validators.maxLength(500)]
  })
});

form.valueChanges.subscribe(value => {
  console.log('Form changed:', value);
});
```

`valueChanges` phát khi giá trị của form/control thay đổi theo cơ chế Angular. Nó có thể phát khi code gọi `setValue`/`patchValue`/`reset`, hoặc khi enable/disable control, tùy tùy chọn `emitEvent`.

**Không đồng nghĩa:** mỗi emission là một lần người dùng đã xác nhận lưu, một giá trị hợp lệ, hay một bản ghi chắc chắn đã được server chấp nhận.

### 3.1. Typed forms và `getRawValue()`

`form.value` là biểu diễn của các control đang enabled theo quy tắc Reactive Forms; khi có control bị disable, object có thể thiếu một số trường. `form.getRawValue()` trả giá trị gồm cả các control bị disable.

```ts
const draft = form.getRawValue();
// Với mẫu này, draft có dạng { title: string; notes: string }.
```

Nếu API save **phải** nhận cả trường bị disable, `getRawValue()` giúp lấy payload đầy đủ. Nếu server **không cho phép client sửa** trường bị disable, không nên gửi nó chỉ vì `getRawValue()` trả về; cần tạo DTO với những field có quyền ghi.

**Nguyên tắc:** thiết kế payload theo hợp đồng API, không tự đồng nhất FormGroup với DTO của server.

### 3.2. Dùng snapshot, không đọc form muộn bên trong request

Phản ví dụ:

```ts
form.valueChanges.pipe(
  debounceTime(400),
  concatMap(() =>
    http.put('/api/drafts/draft-42', form.getRawValue())
  )
);
```

Đoạn trên có thể vẫn gửi dữ liệu hiện tại khi inner được subscribe, nhưng **không giữ rõ snapshot của emission đã được xếp hàng**. Nếu inner chỉ được khởi chạy sau một request cũ, `form.getRawValue()` lúc đó có thể đã thay đổi lần nữa. Thứ tự emission và payload sẽ khó giải thích.

Cách diễn đạt ý định rõ hơn:

```ts
form.valueChanges.pipe(
  debounceTime(400),
  map(() => form.getRawValue()),
  concatMap(snapshot =>
    http.put('/api/drafts/draft-42', snapshot)
  )
);
```

Snapshot được tạo **trước khi xếp hàng** vào `concatMap`; HTTP luôn dùng dữ liệu được gắn với sự kiện đã emit. Nếu cần giữ dấu phiên sửa, đưa thêm `revision` vào snapshot.

### 3.3. `debounceTime` và `distinctUntilChanged`

```ts
import {
  debounceTime,
  distinctUntilChanged,
  map
} from 'rxjs';

interface DraftPayload {
  readonly title: string;
  readonly notes: string;
}

function sameDraft(a: DraftPayload, b: DraftPayload): boolean {
  return a.title === b.title && a.notes === b.notes;
}

const snapshots$ = form.valueChanges.pipe(
  map(() => form.getRawValue()),
  distinctUntilChanged(sameDraft),
  debounceTime(400)
);
```

- `distinctUntilChanged(sameDraft)` bỏ **hai snapshot liên tiếp bằng nhau về nội dung**; không dùng equality mặc định cho object mới do `getRawValue()` trả về.
- `debounceTime(400)` chỉ phát snapshot sau khi luồng yên 400 ms.
- Chúng giảm request thừa **trong các giai đoạn nhập liên tiếp**, không đảm bảo không có hai save chồng nhau nếu server chậm.
- Không dùng `JSON.stringify` như comparator mặc định cho mọi form phức tạp có Date, File, thứ tự field, dữ liệu nhiều MB hoặc custom equality; hãy so sánh theo payload thực sự được lưu.

### 3.4. Validation đồng bộ, bất đồng bộ và `updateOn`

```ts
const title = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required],
  updateOn: 'blur'
});
```

Với `updateOn: 'blur'`, control có thể chờ blur mới cập nhật giá trị; `debounceTime` sẽ tính thời gian từ emission đó, không phải từng phím gõ.

Ví dụ chính của bài dùng **validator đồng bộ**. Nếu có **async validator**, `form.status` có thể chuyển `PENDING → VALID` sau khi `valueChanges` đã phát. `filter(() => form.valid)` ở đúng thời điểm đó có thể **bỏ một snapshot hợp lệ khi kết quả async validator đến muộn**; muốn hỗ trợ async validation, phải kết hợp thêm `statusChanges`, xử lý pending và đối chiếu revision/snapshot hiện tại thay vì chỉ lọc một emission `valueChanges`.

**Tránh auto-save khi form invalid** không nhất thiết là yêu cầu phổ quát. Một ứng dụng có thể lưu **bản nháp chưa hoàn chỉnh** để chống mất dữ liệu, trong khi một ứng dụng khác chỉ chấp nhận payload hợp lệ. Hợp đồng API quyết định chính sách.

## 4. Mẫu đúng cho tự động lưu tuần tự: `concatMap`

Để minh họa rõ ràng, ta lấy hợp đồng:

- Chỉ có **một bản nháp `draft-42`** trong phạm vi component.
- Form có hai trường `title` bắt buộc (tối đa 80 ký tự) và `notes` (tối đa 500 ký tự).
- Server chấp nhận `PUT` toàn bộ snapshot của hai trường và chỉ trả thành công sau khi lưu bền vững.
- Một request lưu phải hoàn tất trước khi request mới được gửi trong **cùng component**.
- Nhập liên tục được debounce 400 ms; mỗi snapshot hợp lệ sau debounce được xếp hàng.
- Lỗi một request không kết thúc luồng autosave; người dùng có thể thử lại phiên bản mới nhất.
- UI phân biệt **đã sửa**, **đang lưu**, **lỗi** và **đã lưu đến revision nào**.

Đây là **chính sách tuần tự tại một client instance**, không thay thế versioning cho nhiều tab cùng ghi `draft-42`.

### 4.1. State tối thiểu cho trạng thái lưu

```ts
type SaveUiStatus =
  | 'idle'
  | 'invalid'
  | 'pending'
  | 'saving'
  | 'saved'
  | 'error';

interface SaveCommand {
  readonly revision: number;
  readonly draft: DraftPayload;
}

type SaveOutcome =
  | { kind: 'success'; revision: number }
  | { kind: 'failure'; revision: number };

interface SaveResponse {
  savedAt: string;
}
```

Mỗi lần **nội dung form thật sự khác** một snapshot vừa phát trước đó, tăng `editRevision`. Khi HTTP xác nhận một snapshot, tăng `savedRevision` tới revision đã lưu. Nếu `editRevision > savedRevision`, còn thay đổi chưa được xác nhận, **không hiển thị “Đã lưu”**, dù request cũ vừa thành công.

```text
editRevision = 4
savedRevision = 2

⇒ Bản nháp đang hiện có thay đổi chưa được server xác nhận.
⇒ Không được chỉ nhìn HTTP 200 của request #2 rồi ghi "Đã lưu".
```

### 4.2. Component Angular hoàn chỉnh

Ví dụ dưới đây dùng Angular standalone component, `ReactiveFormsModule`, `HttpClient`, Signals, RxJS và `takeUntilDestroyed`. Dự án phải cấu hình `provideHttpClient()` ở bootstrap/test. Đây là đoạn code minh họa một **bản nháp đang mở**; đổi draft ID khi đang có queue là một bài toán vòng đời bổ sung ở mục 10.

```ts
import {
  Component,
  DestroyRef,
  computed,
  inject,
  signal
} from '@angular/core';
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  Validators
} from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  concatMap,
  debounceTime,
  defer,
  distinctUntilChanged,
  filter,
  finalize,
  map,
  merge,
  of,
  tap
} from 'rxjs';

interface DraftPayload {
  readonly title: string;
  readonly notes: string;
}

interface SaveCommand {
  readonly revision: number;
  readonly draft: DraftPayload;
}

type SaveOutcome =
  | { kind: 'success'; revision: number }
  | { kind: 'failure'; revision: number };

interface SaveResponse {
  savedAt: string;
}

type SaveUiStatus =
  | 'idle'
  | 'invalid'
  | 'pending'
  | 'saving'
  | 'saved'
  | 'error';

function sameDraft(a: DraftPayload, b: DraftPayload): boolean {
  return a.title === b.title && a.notes === b.notes;
}

@Component({
  selector: 'app-autosave-draft',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form">
      <label>
        Tiêu đề
        <input
          formControlName="title"
          placeholder="Tên bản nháp"
          autocomplete="off"
        />
      </label>

      <label>
        Ghi chú
        <textarea formControlName="notes"></textarea>
      </label>
    </form>

    @if (saveStatus() === 'idle') {
      <p>Chưa có thay đổi mới.</p>
    } @else if (saveStatus() === 'invalid') {
      <p>Biểu mẫu chưa hợp lệ; các thay đổi này chưa được lưu.</p>
    } @else if (saveStatus() === 'pending') {
      <p>Đang chờ lưu bản nháp...</p>
    } @else if (saveStatus() === 'saving') {
      <p>Đang lưu...</p>
    } @else if (saveStatus() === 'saved') {
      <p role="status">Đã lưu bản nháp hiện tại.</p>
    } @else if (saveStatus() === 'error') {
      <p role="alert">{{ saveError() }}</p>
      <button
        type="button"
        [disabled]="form.invalid"
        (click)="retrySave()"
      >
        Thử lưu lại
      </button>
    }

    <p>
      Phiên sửa: {{ editRevision() }};
      phiên đã xác nhận: {{ savedRevision() }}
    </p>
  `
})
export class AutosaveDraftComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly retryRequested = new Subject<void>();

  readonly form = new FormGroup({
    title: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.maxLength(80)
      ]
    }),
    notes: new FormControl('', {
      nonNullable: true,
      validators: [Validators.maxLength(500)]
    })
  });

  // Số phiên sửa là state mô tả ý định ở client,
  // không phải version đồng bộ với server/ETag.
  readonly editRevision = signal(0);
  readonly savedRevision = signal(0);

  readonly formInvalid = signal(false);
  readonly inFlight = signal(0);
  readonly saveError = signal<string | null>(null);

  readonly saveStatus = computed<SaveUiStatus>(() => {
    const edited = this.editRevision();
    const saved = this.savedRevision();

    if (this.formInvalid()) return 'invalid';
    if (this.saveError() && edited > saved) return 'error';
    if (this.inFlight() > 0) return 'saving';
    if (edited > saved) return 'pending';

    return edited === 0 ? 'idle' : 'saved';
  });

  constructor() {
    const editedSnapshots$ = this.form.valueChanges.pipe(
      // Lấy payload ngay tại emission của form.
      map((): DraftPayload => this.form.getRawValue()),
      distinctUntilChanged(sameDraft),
      tap(() => {
        this.editRevision.update(current => current + 1);
        this.formInvalid.set(this.form.invalid);
        this.saveError.set(null);
      }),
      debounceTime(400),
      // Chính sách ví dụ: chỉ lưu snapshot khi form valid.
      filter(() => this.form.valid),
      map((draft): SaveCommand => ({
        revision: this.editRevision(),
        draft
      }))
    );

    const retrySnapshots$ = this.retryRequested.pipe(
      filter(() =>
        this.form.valid &&
        this.inFlight() === 0 &&
        this.editRevision() > this.savedRevision()
      ),
      map((): SaveCommand => ({
        revision: this.editRevision(),
        draft: this.form.getRawValue()
      }))
    );

    merge(editedSnapshots$, retrySnapshots$).pipe(
      concatMap(command =>
        // defer chạy khi tới lượt bắt đầu request, không phải
        // khi emission bị xếp vào queue.
        defer(() => {
          // Nếu một retry trùng đã được request trước xác nhận,
          // bỏ lượt dư thừa.
          if (command.revision <= this.savedRevision()) {
            return EMPTY;
          }

          this.inFlight.update(count => count + 1);

          return this.http.put<SaveResponse>(
            '/api/drafts/draft-42',
            command.draft
          ).pipe(
            map((): SaveOutcome => ({
              kind: 'success',
              revision: command.revision
            })),
            // Bắt lỗi ở inner để queue không bị chết sau 503.
            catchError(() => of<SaveOutcome>({
              kind: 'failure',
              revision: command.revision
            })),
            finalize(() => {
              this.inFlight.update(count => count - 1);
            })
          );
        })
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(outcome => {
      if (outcome.kind === 'success') {
        this.savedRevision.update(previous =>
          Math.max(previous, outcome.revision)
        );
        this.saveError.set(null);
        return;
      }

      // Lỗi của revision cũ không ghi đè thông báo về
      // một lần chỉnh sửa mới hơn đã có trong form.
      if (outcome.revision === this.editRevision()) {
        this.saveError.set(
          'Lưu bản nháp thất bại. Có thể thử lại.'
        );
      }
    });
  }

  retrySave(): void {
    this.retryRequested.next();
  }
}
```

### 4.3. Những chi tiết quan trọng của ví dụ

**Một — nguồn sự kiện chỉ được kết nối một lần.** Subscription được tạo trong constructor, **không** tạo `toSignal` hay `subscribe` trong getter/template.

**Hai — revision tăng ngay khi có thay đổi**, trước `debounceTime`. Nếu người dùng đã sửa tiếp trong khi request cũ đang chạy, UI biết `editRevision > savedRevision`, kể cả khi snapshot mới chưa được gửi.

**Ba — snapshot được chụp trước `concatMap`**. Payload và revision tương ứng với một lần emission, không bị thay bằng `form.getRawValue()` tại thời điểm request cuối cùng được chạy.

**Bốn — `concatMap` tuần tự hóa request.** Với một bản nháp tại một component, request sau không bắt đầu trước khi request hiện tại kết thúc.

**Năm — lỗi được bắt trong từng inner HTTP**, trả về `SaveOutcome`. Nếu request #1 trả 503, queue vẫn có thể xử lý #2. Lỗi không làm complete luồng `valueChanges` dài hạn.

**Sáu — `retrySave()` phát một **event** chứ không tạo subscription mới. Nếu request trước đang chạy, ví dụ bỏ click retry. Nếu retry đã được xếp hàng nhưng snapshot trước đó vừa được xác nhận, guard `revision <= savedRevision` tránh gửi cùng phiên sửa không cần thiết.

**Bảy — `takeUntilDestroyed` sở hữu teardown.** Khi component bị hủy, subscription và request HTTP đang chờ bị hủy theo vòng đời client. **Không có bảo đảm** bản nháp cuối sẽ được lưu nếu người dùng rời trang trước khi request được xác nhận.

### 4.4. Đừng đánh đồng revision client với version server

`editRevision` trong component chỉ là bộ đếm cục bộ, bắt đầu từ 0 khi component được tạo. Nó giúp UI biết đã lưu tới **phiên chỉnh sửa nào** trong phiên làm việc hiện tại, **không** phát hiện xung đột giữa hai tab hoặc hai thiết bị.

Để phát hiện cập nhật đồng thời trên server, cần `ETag`/`If-Match`, số version do server cấp hoặc một cơ chế khóa/hòa giải tương ứng; mục 11 phân tích chi tiết.

### 4.5. Vì sao đoạn code không dùng `distinctUntilChanged` sau debounce theo revision?

`distinctUntilChanged(sameDraft)` được đặt **trước** bước tăng revision. Nếu hai emission có cùng payload liên tiếp, không tăng bộ đếm và không tạo thêm yêu cầu. Khi thay từ A sang B rồi quay về A, A cuối vẫn **khác snapshot ngay trước là B**, nên được coi là một chỉnh sửa thật dù từng có A trong lịch sử.

Nếu tăng revision trước rồi mới bỏ các snapshot trùng bằng comparator, `editRevision` có thể tăng nhưng không có request tương ứng, khiến UI **mãi ở trạng thái pending**. Vị trí operator và bước tăng revision cần nhất quán.

## 5. Truy vết request tuần tự và trạng thái “Đã lưu”

Giả sử `editRevision` tăng khi nhập liệu; hai snapshot hợp lệ S1 và S2 đã vượt qua debounce.

| Mốc | Sự kiện | `editRevision` | `savedRevision` | Kỳ vọng |
| --- | --- | ---: | ---: | --- |
| T0 | Chưa chỉnh sửa | 0 | 0 | `idle` |
| T1 | S1 được tạo | 1 | 0 | `pending` rồi `saving` |
| T2 | S2 được tạo khi S1 còn chờ | 2 | 0 | S2 xếp hàng, chưa gửi |
| T3 | HTTP của S1 thành công | 2 | 1 | **Chưa “Đã lưu”** vì S2 chưa xác nhận |
| T4 | HTTP của S2 bắt đầu | 2 | 1 | `saving` |
| T5 | HTTP của S2 thành công | 2 | 2 | `saved` |

Việc hiện text “Đã lưu” chỉ vì **request vừa trả HTTP 200** là không đủ. Phải so sánh **nội dung đang chỉnh sửa hiện tại** với **lần lưu đã được xác nhận**.

### 5.1. Khi một request thất bại nhưng vẫn có yêu cầu sau

```text
S1 → HTTP 503 → đã có S2 hợp lệ chờ queue
S2 → HTTP 200
```

Trong ví dụ, lỗi S1 là một `SaveOutcome`, không giết source stream. S2 được xử lý sau đó. Nếu S2 là **snapshot đầy đủ** và được lưu thành công, server giữ toàn bộ nội dung mới, nên failure S1 có thể không cần retry riêng.

Nhưng nếu API dùng **patch tương đối** (ví dụ “tăng số lượng thêm 1” thay vì “đặt số lượng = 3”), bỏ một patch thất bại có thể làm state cuối sai. Những lệnh phụ thuộc nhau cần hợp đồng xử lý lỗi, idempotency và thứ tự chặt chẽ hơn; không được mặc định “lần cuối thành công là đủ”.

### 5.2. Trường hợp form trở nên invalid

Nếu người dùng xóa hết title:

- `editRevision` tăng vì giá trị thực đã đổi.
- `formInvalid` thành `true`.
- Snapshot invalid không được gửi theo chính sách ví dụ.
- `saveStatus` là `invalid`, **không phải saved**, ngay cả khi request trước đó vừa trả thành công.
- Khi title hợp lệ trở lại và form phát giá trị mới, autosave tiếp tục.

Đây là chính sách “chỉ lưu dữ liệu hợp lệ”. Nếu sản phẩm yêu cầu **lưu nháp chưa hoàn thành**, hãy thiết kế endpoint chấp nhận draft partial và bỏ điều kiện `form.valid` cho những trường có thể thiếu; validation khi **xuất bản** sẽ khác validation khi **lưu nháp**.

### 5.3. Nếu request rất chậm, queue có thể dài

`debounceTime(400)` gộp các thay đổi ở khoảng ngắn, nhưng nếu server mất 10 giây và người dùng sửa liên tục theo từng đợt dài hơn 400 ms, hàng đợi có thể chứa nhiều snapshot.

`concatMap` bảo toàn thứ tự nhưng **không tự gom hết hàng chờ thành snapshot cuối**. Khi nghiệp vụ chỉ cần bản nháp mới nhất, cân nhắc coalescing với quy tắc rõ ở mục 10. Đừng vội đổi `concatMap` thành `switchMap` nếu server chưa có cơ chế chống ghi đè từ request bị hủy.

## 6. `switchMap`: phù hợp với preview/kiểm tra, không mặc định cho save

Một form thường cần nhiều tác vụ bất đồng bộ khác nhau:

- Tìm gợi ý tên khóa học từ từ khóa mới nhất.
- Kiểm tra mã khóa học có trùng trên server không.
- Render bản xem trước Markdown mới nhất.
- Tự động lưu bản nháp có tính bền vững.

Ba tác vụ đầu thường **chỉ quan tâm kết quả của input mới nhất**. Tự động lưu thì **không mặc định** được phép bỏ request trước nếu server có thể đã xử lý.

### 6.1. Ví dụ preview phản ứng với nội dung mới nhất

```ts
import { FormControl } from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Preview {
  html: string;
}

type PreviewState =
  | { kind: 'loading' }
  | { kind: 'ready'; html: string }
  | { kind: 'error' };

const markdownControl = new FormControl('', {
  nonNullable: true
});

const previewState$ = markdownControl.valueChanges.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(markdown =>
    http.post<Preview>('/api/preview', { markdown }).pipe(
      map((result): PreviewState => ({
        kind: 'ready',
        html: result.html
      })),
      startWith({ kind: 'loading' } as PreviewState),
      catchError(() => of<PreviewState>({ kind: 'error' }))
    )
  )
);
```

Khi text B thay A, `switchMap` unsubscribe request preview A nếu còn hoạt động, nên response preview cũ không được dùng để hiển thị cho text B **sau khi emission B tới switchMap**.

**Ranh giới thời gian:** trong khoảng `debounceTime(300)`, preview A có thể vẫn hoàn thành trước khi B phát vào pipeline. Nếu UI tuyệt đối không được hiển thị preview A sau khi người dùng gõ B, cần gắn query key/revision với preview và đối chiếu với giá trị đang nhập, hoặc có cơ chế hủy sớm hơn.

**Ranh giới bảo mật:** HTML trả từ server để xem trước phải được hiển thị theo chính sách sanitization/trust của Angular, không tự `bypassSecurityTrustHtml` cho dữ liệu không đáng tin.

### 6.2. Tại sao `switchMap(http.put(...))` có thể nguy hiểm?

```ts
// Cần xem xét kỹ, KHÔNG phải mặc định autosave an toàn:
form.valueChanges.pipe(
  debounceTime(400),
  switchMap(() =>
    http.put('/api/drafts/draft-42', form.getRawValue())
  )
);
```

Khi B đến, client hủy subscription của A. Nhưng **server vẫn có thể đã nhận và tiếp tục xử lý A**. Nếu server commit A sau B, dữ liệu cũ có thể ghi đè mới dù client chỉ nhìn thấy response B.

`switchMap` chỉ bảo đảm luồng **không chuyển tiếp kết quả từ inner đã bị unsubscribe**. Nó **không** bảo đảm mọi side effect ngoài client đã bị đảo ngược.

### 6.3. Khi nào hủy save thật sự phù hợp?

Chỉ cân nhắc khi hợp đồng server hỗ trợ điều đó, ví dụ:

- Save được chuyển thành thao tác **set version N** và server từ chối mọi version cũ hơn version hiện tại.
- Backend có kiểm tra **`If-Match`/version** đủ để response cũ không ghi đè thay đổi mới.
- Cập nhật là **tạm thời**, không phải dữ liệu cần bảo đảm lưu, và sản phẩm chấp nhận bỏ phiên cũ.
- Tác vụ là **preview/validation** chứ không phải ghi dữ liệu chính thức.

Ngay cả khi có versioning, cần xử lý `409 Conflict`/`412 Precondition Failed`, retry và thông báo UI đúng, không chỉ chọn một operator.

## 7. `mergeMap`: song song tác vụ độc lập, không song song ghi cùng bản nháp

`mergeMap` xử lý nhiều inner Observable đồng thời. Đây là lợi thế khi công việc **không phụ thuộc thứ tự**.

### 7.1. Tình huống phù hợp: upload nhiều tệp đính kèm độc lập

```ts
import { Subject, mergeMap } from 'rxjs';

interface UploadJob {
  readonly file: File;
  readonly attachmentId: string;
}

const uploadRequested = new Subject<UploadJob>();

const uploads$ = uploadRequested.pipe(
  // Tối đa 3 upload cùng lúc.
  mergeMap(job =>
    uploadService.upload(job.attachmentId, job.file),
    3
  )
);
```

Trong ví dụ, `uploadService` là service giả định của ứng dụng. Mỗi attachment có ID riêng và server xử lý chúng độc lập. Giới hạn concurrency 3 giúp tránh gửi quá nhiều upload đồng thời.

Nếu các job đều cập nhật một **danh sách thứ tự** có yêu cầu trước–sau, kết quả cần được gắn ID/position và reducer gộp theo quy tắc, không dựa vào thứ tự response.

### 7.2. Vì sao `mergeMap` không phù hợp mặc định cho cùng draft?

```ts
// Dễ race khi các payload cùng ghi một bản nháp.
form.valueChanges.pipe(
  mergeMap(value =>
    http.put('/api/drafts/draft-42', value)
  )
);
```

HTTP A và HTTP B chạy song song. Server có thể commit B rồi A, khiến draft cũ đè draft mới. Chỉ nên cho phép nếu:

- Mỗi request ghi **đối tượng/khóa độc lập**, hoặc
- Server có **version/CAS** và trả lỗi cho request lỗi thời, hoặc
- Phép cập nhật có **tính giao hoán/commutative** được backend bảo đảm, không phải full replacement của một document.

### 7.3. Nhiều draft song song nhưng tuần tự theo từng draft

Nếu người dùng biên tập nhiều bản nháp cùng lúc, một hàng đợi `concatMap` toàn ứng dụng sẽ xếp hàng cả những bản nháp độc lập, làm giảm throughput. Mô hình cần là:

```text
draft A: save A1 → save A2 → save A3
draft B: save B1 → save B2

A và B có thể chạy song song,
nhưng trong cùng một draft thì giữ thứ tự.
```

Một lựa chọn RxJS là `groupBy(documentId)`, `concatMap` bên trong từng group và `mergeMap` giữa các group:

```ts
import { groupBy, mergeMap, concatMap } from 'rxjs';

interface DraftSaveJob {
  readonly draftId: string;
  readonly revision: number;
  readonly payload: DraftPayload;
}

const saves$ = saveJobs$.pipe(
  groupBy(job => job.draftId),
  mergeMap(
    group$ => group$.pipe(
      concatMap(job =>
        draftApi.save(job.draftId, job.payload)
      )
    ),
    4
  )
);
```

`saveJobs$` và `draftApi` là nguồn/service của ứng dụng thật. Đây là **mẫu chính sách**, không phải kiến trúc hoàn chỉnh:

- Mỗi group tồn tại theo vòng đời nguồn; cần xem xét **kết thúc/eviction group** khi có rất nhiều document ID để tránh giữ vô hạn.
- `mergeMap(..., 4)` giới hạn số group hoạt động, không đảm bảo fairness tuyệt đối cho mọi ID nếu có group sống mãi.
- Bắt lỗi tại request bên trong trước khi để lỗi làm chết group.
- Nếu cùng ID được ghi từ nhiều tab hoặc nhiều instance service, thứ tự trong một process chưa đủ; server vẫn cần optimistic concurrency.

## 8. `exhaustMap`: chống gửi lệnh trùng, nhưng có thể bỏ mất chỉnh sửa

`exhaustMap` bỏ emission mới trong thời gian inner đang hoạt động.

### 8.1. Phù hợp với nút “Gửi biểu mẫu” khi đang gửi

```ts
import { Subject, exhaustMap, catchError, of } from 'rxjs';

const submitClicked = new Subject<void>();

const submitResult$ = submitClicked.pipe(
  exhaustMap(() =>
    api.submit(form.getRawValue()).pipe(
      catchError(error => of({ kind: 'error', error }))
    )
  )
);
```

Nếu người dùng bấm nhiều lần khi request trước chưa kết thúc, chỉ lần bấm đầu khởi động request; các lần sau bị bỏ qua. Điều này có thể là chính sách phù hợp cho **submit chống double click**, nhưng **backend vẫn cần idempotency** nếu hành động có thể bị gửi lại qua retry/tab khác.

### 8.2. Vì sao sai cho autosave thông thường?

Giả sử:

```text
T1: người dùng nhập A → save A bắt đầu
T2: người dùng sửa B → valueChanges phát B
T3: người dùng sửa C → valueChanges phát C
T4: save A hoàn tất
```

Với `exhaustMap` trực tiếp trên stream autosave, B và C bị **bỏ qua** trong lúc A đang lưu. Nếu không còn emission sau T4, server mãi giữ A và UI có thể không biết C chưa được lưu.

### 8.3. Khi nào có thể dùng `exhaustMap` trong autosave?

Chỉ khi có **cơ chế dirty/pending-latest** riêng để sau request hiện tại hoàn tất, hệ thống tự kiểm tra lại bản nháp mới nhất và gửi thêm nếu còn chưa lưu. Khi đó `exhaustMap` chỉ bảo vệ **một lượt save đang chạy**, còn việc bảo đảm không mất bản nháp nằm ở state machine xung quanh nó.

Đây là giải pháp nâng cao; nếu không có yêu cầu tối ưu hàng đợi hoặc server cần coalescing đặc biệt, `concatMap` với snapshot rõ ràng thường dễ hiểu và kiểm thử hơn.

## 9. “Gộp” có hai nghĩa: đồng thời và coalescing

Trong thực hành, từ “gộp” có thể mô tả hai thứ rất khác:

1. **`mergeMap`**: cho nhiều công việc chạy đồng thời, kết quả đến lúc nào thì chuyển tiếp lúc ấy.
2. **Coalescing**: gộp nhiều thay đổi nhỏ thành **một snapshot mới nhất**, giảm số lần gọi API.

`mergeMap` **không tự gộp** các chỉnh sửa thành một request. Trên thực tế, nó có thể tạo **nhiều request hơn** nếu nguồn phát liên tục.

### 9.1. Gộp thay đổi nhờ `debounceTime`

```ts
const autosaveSnapshots$ = form.valueChanges.pipe(
  map(() => form.getRawValue()),
  distinctUntilChanged(sameDraft),
  debounceTime(500)
);
```

Gõ liên tục trong 500 ms sẽ cho một snapshot cuối cùng tại lúc luồng yên. Đây là coalescing **trước khi vào queue**; nó không lấy đi các snapshot đã được emit và đang chờ trong `concatMap`.

### 9.2. Gộp snapshot còn chờ sau request hiện tại

Một yêu cầu tối ưu thường gặp:

> “Nếu save A đang chạy, người dùng sửa B, C rồi D, khi A xong chỉ cần gửi **D** thay vì gửi riêng B, C và D.”

Đây là chính sách **một in-flight + một pending-latest**, khác với `concatMap` thuần. Thiết kế state machine có thể là:

```mermaid
flowchart TD
  E["Form edit"] --> P["pendingLatest = snapshot mới nhất"]
  P --> Q{"Có HTTP đang chạy?"}
  Q -- "Có" --> WAIT["Giữ lại pendingLatest, ghi đè snapshot chờ cũ"]
  Q -- "Không" --> SEND["Gửi pendingLatest và đánh dấu inFlight"]
  SEND --> DONE["HTTP hoàn tất / lỗi được xử lý"]
  DONE --> CHECK{"Có pendingLatest mới hơn?"}
  CHECK -- "Có" --> SEND
  CHECK -- "Không" --> IDLE["Không còn việc chờ"]
```

Điểm bắt buộc:

- Không được bỏ qua lần chỉnh sửa cuối chỉ vì nó xuất hiện khi request cũ đang chạy.
- Nếu một snapshot không hợp lệ, cần xác định **có được lưu draft partial hay không**; đừng tự gửi dữ liệu invalid do cơ chế gộp.
- Sau lỗi, phải quyết định retry snapshot nào và liệu snapshot mới hơn đã thay thế bản lỗi.
- Khi ID bản nháp đổi, pending của bản cũ không được gửi sang ID mới.
- Khi component destroy, không được mặc định rằng pending đã được lưu.

Một triển khai có thể dùng service quản lý queue theo ID/revision hoặc một RxJS reducer theo sự kiện; không nên “giả lập” coalescing bằng cách thay `concatMap` thành `switchMap` nếu server không bảo đảm hủy ghi.

### 9.3. Những tình huống không được gộp tùy tiện

| Sự kiện | Được gộp thành latest snapshot? |
| --- | --- |
| Đặt toàn bộ nội dung draft `PUT` | Thường có thể, nếu server bảo vệ thứ tự/version |
| Cập nhật một trường scalar bằng `set value` | Có thể nếu thay đổi sau thay thế hoàn toàn trước |
| Tăng số lượng bằng `increment +1` | **Không** được bỏ các increment nếu mỗi lần là một lệnh |
| Gửi tin nhắn/chat | **Không** được gộp mất message |
| Tạo khoản thanh toán | **Không** được gộp hoặc retry tùy ý |
| Đánh dấu đã xem một item | Có thể idempotent tùy API |
| Tải preview theo text hiện tại | Có thể chỉ giữ kết quả mới nhất, dùng `switchMap` |

**Chọn chính sách theo ngữ nghĩa payload**, không chỉ nhìn tần suất emission.

## 10. Đổi ID bản nháp, hủy component và dữ liệu chưa lưu

### 10.1. Không lấy ID hiện tại quá muộn

Đoạn code:

```ts
form.valueChanges.pipe(
  debounceTime(400),
  concatMap(snapshot =>
    http.put(
      '/api/drafts/' + selectedDraftId(),
      snapshot
    )
  )
);
```

có nguy cơ gửi **snapshot của draft A** tới **URL draft B** nếu ID thay đổi trước khi một snapshot đang xếp hàng bắt đầu. Đây là lỗi trộn identity giữa payload và đích ghi.

Cách tối thiểu là đưa ID vào command lúc chụp snapshot:

```ts
interface SaveJob {
  readonly draftId: string;
  readonly revision: number;
  readonly payload: DraftPayload;
}

const job: SaveJob = {
  draftId: selectedDraftId(),
  revision: currentRevision,
  payload: form.getRawValue()
};
```

Cách tốt hơn cho một editor là **mỗi instance editor sở hữu đúng một draft ID ổn định**. Khi route đổi sang draft khác, tạo/reinitialize một scope phù hợp, xử lý pending/unsaved của draft cũ theo quy tắc trước khi phá hủy nó. Đừng dùng một hàng đợi toàn cục cho nhiều draft mà không gắn key.

### 10.2. Hủy subscription khi component bị hủy

`takeUntilDestroyed(this.destroyRef)` ngắt subscription trong component ở ví dụ chính. Với `HttpClient`, việc unsubscribe thường hủy HTTP còn chờ ở phía client.

**Nhưng**:

- Dữ liệu người dùng đang nhập nhưng chưa qua debounce có thể chưa từng được gửi.
- Snapshot đã xếp hàng trong `concatMap` nhưng chưa bắt đầu có thể bị loại khi unsubscribe.
- Request đang chạy có thể bị hủy phía client nhưng server vẫn đã commit.
- Hủy component không có nghĩa backend có một bản nháp mới nhất.

Nếu autosave là tính năng ngăn mất dữ liệu quan trọng, cần thêm cơ chế như **route guard khi có pending**, nút **Lưu ngay**, bộ nhớ nháp cục bộ có kiểm soát quyền riêng tư, hoặc dịch vụ có vòng đời đủ dài và trạng thái xác nhận. Không dựa vào `ngOnDestroy` để khởi động một HTTP lưu cuối cùng rồi tin rằng request chắc chắn hoàn thành.

### 10.3. `canDeactivate` và trạng thái dirty

Trong một app có router, guard có thể kiểm tra:

```ts
const hasUnconfirmedEdits = computed(() =>
  editRevision() > savedRevision()
);
```

Khi có thay đổi chưa được xác nhận, guard có thể yêu cầu người dùng chọn **Lưu / Rời trang / Ở lại** theo chính sách sản phẩm. Chỉ dùng `form.dirty` không đủ để khẳng định server đã lưu, vì `dirty` mô tả quan hệ tương tác của form với Angular, **không phải lần xác nhận HTTP**.

Ngược lại, chỉ dùng `inFlight > 0` cũng không đủ: một snapshot còn trong `debounceTime` có thể chưa có request nào đang chạy nhưng vẫn là dữ liệu chưa được lưu.

### 10.4. Khôi phục ban đầu không nên kích hoạt autosave ngoài ý muốn

Khi tải bản nháp từ server và đổ vào form:

```ts
form.patchValue(
  {
    title: serverDraft.title,
    notes: serverDraft.notes
  },
  { emitEvent: false }
);

form.markAsPristine();
```

`emitEvent: false` giúp không coi việc **hydrate dữ liệu ban đầu** là một chỉnh sửa người dùng cần autosave. Cần đồng bộ lại revision/ETag/dirty state phù hợp lúc khởi tạo, đặc biệt khi mở **một draft khác** trong cùng component.

Đây là ví dụ lý do không nên dùng `startWith(form.value)` bừa bãi trong autosave: nó có thể lập tức gửi lại dữ liệu vừa tải mà người dùng chưa sửa.

## 11. Lỗi, retry, idempotency và optimistic concurrency

### 11.1. Đừng để một lỗi HTTP kết thúc toàn bộ stream

```ts
// Dễ làm chết luồng valueChanges sau lỗi:
form.valueChanges.pipe(
  concatMap(value => api.save(value))
).subscribe({
  error: () => showError()
});
```

Một lỗi inner không được catch sẽ propagate ra ngoài; subscription có thể kết thúc, các lần sửa tiếp không còn được lưu.

Cách đúng:

```ts
form.valueChanges.pipe(
  concatMap(snapshot =>
    api.save(snapshot).pipe(
      map(() => ({ kind: 'saved' as const })),
      catchError(() =>
        of({ kind: 'error' as const })
      )
    )
  )
);
```

Đặt `catchError` **trong inner** giúp luồng autosave bên ngoài tiếp tục sống, đồng thời cho subscriber một kết quả có kiểu rõ ràng.

### 11.2. Không retry vô hạn và không coi mọi lỗi giống nhau

| Lỗi | Hướng xử lý thường phù hợp |
| --- | --- |
| `400 / 422` | Payload sai hợp đồng, cần sửa form/validation |
| `401 / 403` | Quyền hoặc đăng nhập; tránh retry mù |
| `409 / 412` | Xung đột phiên bản; cần đọc version mới và xử lý conflict |
| `408 / 429` | Có thể retry với giới hạn, tôn trọng Retry-After nếu server hỗ trợ |
| `502 / 503 / 504` | Có thể retry có giới hạn/backoff cho PUT idempotent phù hợp |
| Mạng `status = 0` | Báo offline/khôi phục kết nối, tránh mất trạng thái chưa lưu |
| Timeout không rõ server đã commit chưa | Cần idempotency/version và xác minh lại, không đoán |

Đối với `POST` tạo một bản ghi mới, retry tự động không có idempotency key có thể tạo **hai bản ghi**. Đối với `PUT` thay toàn bộ draft, lặp lại cùng payload thường idempotent theo ngữ nghĩa HTTP nhưng vẫn cần xét version/conflict.

### 11.3. `ETag` và `If-Match` chống lost update giữa nhiều tab

Một trình tự giả định:

```text
Tab A: GET draft-42 → ETag "v7"
Tab B: GET draft-42 → ETag "v7"

Tab A: PUT If-Match: "v7" → thành công, ETag mới "v8"
Tab B: PUT If-Match: "v7" → server từ chối 412

Tab B phải tải/so sánh bản mới, không được im lặng ghi đè.
```

`concatMap` trong Tab A chỉ xếp hàng các request **của Tab A**. Nó không xếp hàng tác vụ đến từ Tab B. Nếu server là nguồn sự thật dùng chung, **chống lost update phải nằm ở server hoặc giao thức đồng bộ**.

### 11.4. Ví dụ HTTP với version điều kiện

```ts
interface VersionedDraft {
  readonly payload: DraftPayload;
  readonly etag: string;
}

// Đây là đoạn logic rút gọn, giả định etag đến từ GET gần nhất.
const request = http.put<SaveResponse>(
  '/api/drafts/draft-42',
  snapshot,
  {
    headers: {
      'If-Match': currentEtag
    },
    observe: 'response'
  }
);
```

Sau response thành công, cần lấy ETag mới (nếu backend trả) và cập nhật token cho **request tiếp theo**. Khi dùng queue tuần tự, token mới phải được áp dụng **lúc inner tiếp theo bắt đầu**, không phải bị chụp sớm từ token cũ trước khi xếp hàng.

Nếu nhận `412`, không tự gắn token mới đoán được rồi ghi lại; phải xác định conflict strategy: yêu cầu người dùng hòa giải, tự merge những trường độc lập, hoặc giữ bản local để chọn lại.

### 11.5. “Đã lưu” là phát biểu về phía server

HTTP 200/204 chỉ có ý nghĩa theo **hợp đồng endpoint**. Nếu server chỉ nhận job rồi trả `202 Accepted`, ta **chưa thể nói đã commit bền vững**. UI nên phân biệt `accepted/pending-processing` với `saved`, hoặc poll/subscribe một trạng thái xác nhận cuối nếu sản phẩm yêu cầu.

Trong component mẫu, ta **giả định** `PUT` trả thành công **sau khi server lưu xong**. Nếu backend không có hợp đồng đó, phải đổi nhãn và cách tính `savedRevision`.

## 12. Signals, NgRx và những bề mặt state khác

### 12.1. Dùng Signal để đọc trạng thái, không để điều phối mỗi HTTP bằng effect

Trong component mẫu:

- Reactive Form là nguồn cho **dữ liệu người dùng nhập**.
- RxJS quản lý **debounce, queue, request và lỗi**.
- Signals `editRevision`, `savedRevision`, `saveError` mô tả **trạng thái UI đồng bộ**.
- `computed(saveStatus)` dẫn xuất nhãn hiển thị.

Không cần `effect(() => http.put(...))`. Một effect đọc giá trị form rồi tự subscribe HTTP rất dễ tạo subscription chồng nhau và khó thể hiện `concatMap`/`switchMap`/`mergeMap`.

### 12.2. `toSignal` cho kết quả thay vì subscribe thủ công

Có thể xây:

```ts
readonly saveOutcome = toSignal(
  saveCommands$.pipe(
    concatMap(command =>
      this.api.save(command).pipe(
        map(() => ({ kind: 'success' as const, command })),
        catchError(() =>
          of({ kind: 'failure' as const, command })
        )
      )
    )
  ),
  { initialValue: { kind: 'idle' as const } }
);
```

Nếu dùng cách này, cần đưa revision/dirty state vào **một state machine** rõ ràng để tránh “outcome cuối thành công = mọi thứ đã lưu”, nhất là khi người dùng đã chỉnh sửa thêm nhưng chưa phát command mới. Không tạo `toSignal` trong getter hoặc template; bridge chỉ tạo một lần ở scope phù hợp.

### 12.3. NgRx Effects cũng phải chọn concurrency theo action

Ví dụ một NgRx Effect tuần tự hóa yêu cầu lưu bản nháp:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, concatMap, map, of } from 'rxjs';

@Injectable()
export class DraftEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(DraftApi);

  readonly saveDraft$ = createEffect(() =>
    this.actions$.pipe(
      ofType(DraftActions.saveRequested),
      concatMap(({ draftId, revision, payload }) =>
        this.api.save(draftId, payload).pipe(
          map(() => DraftActions.saveSucceeded({
            draftId,
            revision
          })),
          catchError(() => of(DraftActions.saveFailed({
            draftId,
            revision
          })))
        )
      )
    )
  );
}
```

`DraftApi` và `DraftActions` là các thành phần ứng dụng giả định. Trong ví dụ này, `concatMap` **xếp hàng toàn bộ action save** đi qua Effect — kể cả từ draft khác. Với nhiều editor độc lập, có thể tách scope/queue **theo draft ID** như mục 7, thay vì vô tình tạo một hàng đợi toàn cục.

Reducer nhận `saveSucceeded` nên đối chiếu `draftId/revision` với state hiện hành. Không đánh dấu một draft khác là đã lưu chỉ vì action thành công của draft trước.

### 12.4. NgRx selector hoặc `computed` không thay autosave

Selector và `computed` là phép dẫn xuất thuần. Chúng không tự xử lý request, cancel, retry hoặc save; nhưng giúp biểu diễn trạng thái:

```ts
const hasPendingChanges = computed(() =>
  editedRevision() > savedRevision()
);
```

Nếu dùng NgRx Store, selector tương ứng có thể tính từ `editedRevision` và `savedRevision` trong Store. Đừng tạo thêm state writable `isSaved` phải cập nhật từ nhiều nơi nếu nó hoàn toàn tính được từ trạng thái nguồn.

## 13. Kiểm thử autosave bằng `HttpTestingController`

Các bài test ở mục này dựa trên `AutosaveDraftComponent` ở mục 4, dùng Angular TestBed, `fakeAsync` và `tick` để điều khiển debounce 400 ms. Không gọi API thật và không dùng `setTimeout` tùy ý.

### 13.1. Cấu hình TestBed

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('AutosaveDraftComponent', () => {
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [AutosaveDraftComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('debounce gộp gõ nhanh thành một PUT cuối', fakeAsync(() => {
    const fixture = TestBed.createComponent(AutosaveDraftComponent);
    const component = fixture.componentInstance;
    fixture.detectChanges();

    component.form.controls.title.setValue('Angular');
    tick(150);

    component.form.controls.title.setValue('Angular R');
    tick(150);

    component.form.controls.title.setValue('Angular Reactive');
    tick(400);

    const request = httpMock.expectOne('/api/drafts/draft-42');

    expect(request.request.method).toBe('PUT');
    expect(request.request.body).toEqual({
      title: 'Angular Reactive',
      notes: ''
    });

    httpMock.expectNone('/api/drafts/draft-42');

    request.flush({ savedAt: '2026-12-16T08:00:00Z' });

    expect(component.saveStatus()).toBe('saved');
    fixture.destroy();
  }));
});
```

Test kiểm tra chỉ **một snapshot cuối** được gửi sau đợt gõ, thay vì ba request. Nó không chứng minh gì về thứ tự request khi server chậm; test kế tiếp mới xử lý điều đó.

### 13.2. Bắt buộc tuần tự và không báo “Đã lưu” quá sớm

```ts
it('xếp hàng S2 sau S1 và chỉ saved khi S2 thành công', fakeAsync(() => {
  const fixture = TestBed.createComponent(AutosaveDraftComponent);
  const component = fixture.componentInstance;
  fixture.detectChanges();

  component.form.controls.title.setValue('Bản A');
  tick(400);

  const first = httpMock.expectOne('/api/drafts/draft-42');
  expect(first.request.body.title).toBe('Bản A');

  // S1 vẫn chưa được flush, người dùng sửa S2.
  component.form.controls.title.setValue('Bản B');
  tick(400);

  // concatMap chưa subscribe HTTP S2.
  httpMock.expectNone('/api/drafts/draft-42');
  expect(component.editRevision()).toBe(2);
  expect(component.savedRevision()).toBe(0);

  // S1 thành công, queue mới gửi S2.
  first.flush({ savedAt: '2026-12-16T08:00:01Z' });

  expect(component.savedRevision()).toBe(1);
  expect(component.saveStatus()).not.toBe('saved');

  const second = httpMock.expectOne('/api/drafts/draft-42');
  expect(second.request.body.title).toBe('Bản B');
  expect(second.request.method).toBe('PUT');

  second.flush({ savedAt: '2026-12-16T08:00:02Z' });

  expect(component.savedRevision()).toBe(2);
  expect(component.editRevision()).toBe(2);
  expect(component.saveStatus()).toBe('saved');

  fixture.destroy();
}));
```

Kết quả quan trọng: **khi first còn chờ, không có second HTTP được subscribe**. Sau khi first được xác nhận, second mới xuất hiện. UI không báo saved ở khoảng giữa hai lần xác nhận.

### 13.3. Lỗi HTTP rồi người dùng thử lại

```ts
it('giữ source stream sống sau lỗi và retry cùng bản mới nhất', fakeAsync(() => {
  const fixture = TestBed.createComponent(AutosaveDraftComponent);
  const component = fixture.componentInstance;
  fixture.detectChanges();

  component.form.controls.title.setValue('Bản cần lưu');
  tick(400);

  const failed = httpMock.expectOne('/api/drafts/draft-42');
  failed.flush('Service Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(component.saveStatus()).toBe('error');
  expect(component.editRevision()).toBe(1);
  expect(component.savedRevision()).toBe(0);

  component.retrySave();

  const retry = httpMock.expectOne('/api/drafts/draft-42');

  expect(retry.request.body.title).toBe('Bản cần lưu');

  retry.flush({ savedAt: '2026-12-16T08:01:00Z' });

  expect(component.saveStatus()).toBe('saved');
  expect(component.savedRevision()).toBe(1);

  fixture.destroy();
}));
```

Trong một ứng dụng thực tế, cần phân loại lỗi trước khi cho phép retry. Ví dụ `412` không nên chỉ gửi lại cùng ETag và kỳ vọng thành công.

### 13.4. Không gửi form invalid

```ts
it('không tự lưu snapshot invalid', fakeAsync(() => {
  const fixture = TestBed.createComponent(AutosaveDraftComponent);
  const component = fixture.componentInstance;
  fixture.detectChanges();

  // title là trường bắt buộc; thay từ trống sang một
  // chuỗi chỉ có 81 ký tự -> lỗi maxLength.
  component.form.controls.title.setValue('X'.repeat(81));
  tick(400);

  httpMock.expectNone('/api/drafts/draft-42');
  expect(component.form.invalid).toBeTrue();
  expect(component.saveStatus()).toBe('invalid');

  // Sửa lại hợp lệ -> một snapshot mới được lưu.
  component.form.controls.title.setValue('Bản hợp lệ');
  tick(400);

  const request = httpMock.expectOne('/api/drafts/draft-42');
  request.flush({ savedAt: '2026-12-16T08:02:00Z' });

  expect(component.saveStatus()).toBe('saved');
  fixture.destroy();
}));
```

**Lưu ý:** `Validators.required` mặc định không coi chuỗi toàn dấu cách là rỗng. Nếu title chỉ chứa khoảng trắng không được phép, cần validator custom có `trim()` theo hợp đồng ứng dụng.

### 13.5. Hủy HTTP khi component bị hủy

```ts
it('hủy subscription HTTP đang chờ khi destroy', fakeAsync(() => {
  const fixture = TestBed.createComponent(AutosaveDraftComponent);
  const component = fixture.componentInstance;
  fixture.detectChanges();

  component.form.controls.title.setValue('Chưa xác nhận');
  tick(400);

  const pending = httpMock.expectOne('/api/drafts/draft-42');

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
}));
```

`pending.cancelled` thể hiện behavior của **HTTP testing backend** khi subscriber hủy. Nó **không** chứng minh backend thật chưa commit. Nếu ứng dụng cần lưu bền khi rời trang, phải có policy riêng như `canDeactivate` và xác nhận save.

### 13.6. Bổ sung test nhập trong lúc debounce

Một tình huống dễ bỏ sót: S1 vừa thành công, người dùng đã gõ S2 nhưng **chưa đủ 400 ms** để có emission mới. Vì `editRevision` tăng trước debounce, UI vẫn phải là `pending`, không phải `saved`.

```ts
it('không báo saved khi có sửa mới vẫn đang debounce', fakeAsync(() => {
  const fixture = TestBed.createComponent(AutosaveDraftComponent);
  const component = fixture.componentInstance;
  fixture.detectChanges();

  component.form.controls.title.setValue('S1');
  tick(400);
  const first = httpMock.expectOne('/api/drafts/draft-42');

  component.form.controls.title.setValue('S2');
  tick(100); // S2 chưa qua debounce.

  first.flush({ savedAt: '2026-12-16T08:03:00Z' });

  expect(component.editRevision()).toBe(2);
  expect(component.savedRevision()).toBe(1);
  expect(component.saveStatus()).toBe('pending');

  tick(300); // Đủ 400 ms kể từ S2.
  const second = httpMock.expectOne('/api/drafts/draft-42');
  expect(second.request.body.title).toBe('S2');

  second.flush({ savedAt: '2026-12-16T08:03:01Z' });
  expect(component.saveStatus()).toBe('saved');

  fixture.destroy();
}));
```

Test này xác nhận **thời điểm ghi nhận edit** không bị trì hoãn cùng `debounceTime`. Đây là một khác biệt rất quan trọng khi xây nhãn “Đã lưu” đáng tin cậy.

### 13.7. Ma trận kiểm thử nên có

| Tình huống | Bất biến cần kiểm tra |
| --- | --- |
| Gõ nhiều ký tự trong 400 ms | Một snapshot cuối, không phải mỗi phím một HTTP |
| Hai snapshot được emit khi HTTP đầu còn chờ | `concatMap` không gửi request sau sớm |
| HTTP đầu thành công, còn revision mới | Chưa được báo `saved` |
| HTTP cuối thành công | `savedRevision === editRevision` |
| HTTP lỗi 503 | Luồng `valueChanges` vẫn sống; cho thử lại |
| Form invalid | Không gửi theo chính sách ví dụ; UI không báo saved |
| Async validator ở trạng thái PENDING | Không coi snapshot đã được kiểm tra hợp lệ |
| Chỉnh sửa trong khoảng debounce | UI biết còn unsaved edit |
| Retry cùng revision đã thành công | Không gửi request dư thừa |
| Dữ liệu hydrate từ server | Không kích hoạt autosave ngoài ý muốn |
| Component destroy khi HTTP pending | Subscription bị teardown |
| Đổi draft ID | Không gửi snapshot A vào URL của B |
| Hai tab cùng sửa cùng ID | Có `ETag/version` hoặc chính sách conflict |
| Server chỉ trả 202 | Không tuyên bố dữ liệu đã commit bền vững |

## 14. Những lỗi thiết kế phổ biến

### 14.1. Dùng `switchMap` cho mọi lần lưu vì “request cũ không cần nữa”

Đúng với tìm kiếm/preview, **không mặc định đúng với mutation**. Client abort không chứng minh server đã bỏ ghi; server có thể commit bản cũ sau bản mới. Cần hợp đồng version/idempotency hoặc chọn tuần tự.

### 14.2. Dùng `mergeMap` gửi song song nhiều bản thay thế của cùng một draft

Response và commit có thể đảo thứ tự, khiến dữ liệu cũ ghi đè. Chỉ song song tác vụ độc lập hoặc có cơ chế server giải quyết conflict.

### 14.3. Dùng `exhaustMap` rồi mất mọi chỉnh sửa lúc request đang chạy

`exhaustMap` bỏ emission mới trong khi request chưa xong. Nếu không có pending-latest state machine, autosave có thể để lại bản nháp cũ vĩnh viễn.

### 14.4. Dùng `debounceTime` rồi tin rằng không có hai HTTP cùng lúc

Debounce chỉ giảm tần suất emission; nó không đợi HTTP hoàn tất. Concurrency policy vẫn phải được chọn rõ.

### 14.5. Đọc `form.value` hoặc `form.getRawValue()` quá muộn

Nếu snapshot được xếp hàng nhưng URL/payload đọc lại tại lúc HTTP thật sự bắt đầu, data có thể khác ý định ban đầu. Chụp snapshot/ID/revision trước khi đưa vào queue.

### 14.6. Ghi “Đã lưu” ngay khi một request thành công

Có thể người dùng đã chỉnh sửa thêm trong lúc request cũ chờ. Theo dõi revision hiện tại và revision được xác nhận; đừng suy saved chỉ từ HTTP 200.

### 14.7. Để `catchError` ngoài pipeline autosave

Một lỗi có thể hoàn tất toàn bộ stream, các chỉnh sửa tiếp theo không còn được lưu. Bắt lỗi ở từng inner, phát trạng thái thất bại và tiếp tục xử lý event.

### 14.8. Bỏ qua trạng thái invalid hoặc async validation

Validation thay đổi theo thời gian. Nếu async validator chuyển sang `VALID` sau valueChanges, chỉ lọc tại emission valueChanges có thể bỏ sót lần lưu cần thiết. Thiết kế rõ khi nào draft được phép lưu.

### 14.9. Tạo autosave subscription mới mỗi lần change detection

Không đặt `subscribe`, `toSignal` hoặc `toObservable` vào getter/template. Tạo một pipeline theo scope owner, dọn bằng `takeUntilDestroyed`.

### 14.10. Tự động gửi request từ `effect` nhưng không dọn HTTP trước

Effect có thể tạo nhiều subscription nếu mỗi lần state đổi lại gọi `http.put(...).subscribe(...)`; không có concurrency policy rõ ràng. Đưa event form vào RxJS và chọn flattening operator.

### 14.11. Chỉ dùng `form.dirty` để kết luận dữ liệu đã lưu

`dirty` phản ánh thao tác của user trong Angular, không phải ack server. Có thể đã sửa nhưng chưa lưu, đang lưu hoặc lưu thất bại; cần trạng thái xác nhận.

### 14.12. Giữ queue sau khi draft ID thay nhưng không gắn ID vào job

Snapshot của draft A có thể được gửi vào URL draft B. Gắn `draftId` vào từng command và quản lý queue theo scope bản nháp.

### 14.13. Retry vô hạn hoặc retry `POST` không idempotent

Mạng lỗi không đồng nghĩa request chưa được server xử lý. Dùng retry có giới hạn, phân loại lỗi và idempotency key/version khi phù hợp.

### 14.14. Chỉ có test “một lần gõ → một HTTP 200”

Test này không phát hiện đảo thứ tự, hàng đợi, thay đổi trong khoảng debounce, error stream chết hoặc mất dữ liệu khi destroy. Dùng `HttpTestingController` giữ request đầu đang chờ rồi phát thay đổi thứ hai.

### 14.15. Quên ranh giới bảo mật và quyền riêng tư

Nội dung bản nháp có thể chứa dữ liệu nhạy cảm. Không log toàn bộ form tùy tiện, không lưu trong localStorage vô thời hạn nếu không có chính sách; kiểm tra authorization trên backend và tránh chia sẻ cache/queue giữa người dùng.

## 15. Bài tập thực hành

Một ứng dụng Angular có form **biên tập mô tả khóa học** với hai trường:

- `title`: bắt buộc, tối đa 80 ký tự.
- `description`: tối đa 500 ký tự; có thể rỗng.

Đang chỉnh bản nháp ID **`D42`**. API giả định:

```text
PUT /api/drafts/D42

Body:
{
  "title": "<title>",
  "description": "<description>"
}

Response 200:
{ "savedVersion": 1 }
```

Lưu ý: `savedVersion` trong ví dụ phản hồi là version **do server cung cấp**, khác với revision đếm lần sửa ở client.

### 15.1. Ca A — gõ nhanh trong một khoảng debounce

Chính sách `debounceTime(500)`. Người dùng nhập lần lượt:

| Mốc | Giá trị title | Cách nhau với lần trước |
| --- | --- | ---: |
| T0 | `Angular` | Bắt đầu |
| T0 + 120 ms | `Angular R` | 120 ms |
| T0 + 250 ms | `Angular Reactive` | 130 ms |

Sau đó không sửa gì thêm ít nhất 500 ms. Yêu cầu: **một PUT** với title cuối `Angular Reactive`; không có ba request riêng.

### 15.2. Ca B — request đang chờ, có bản nháp mới

Hai snapshot hợp lệ **S1** và **S2** đã vượt qua debounce; chúng được tạo ở hai thời điểm khác nhau:

- S1: `title='Bản nháp 1'`, revision client 1.
- S2: `title='Bản nháp 2'`, revision client 2.
- Request S1 chưa có response khi S2 đến.

Yêu cầu với chính sách **tuần tự**:

1. S1 là request đầu tiên.
2. Khi S1 chưa hoàn tất, **không** có HTTP S2.
3. Sau khi S1 trả 200, mới gửi S2.
4. Sau ack S1, không báo “Đã lưu” vì revision 2 chưa được xác nhận.
5. Chỉ sau ack S2 mới báo “Đã lưu”.

### 15.3. Ca C — những tác vụ độc lập và tác vụ chỉ cần mới nhất

Ứng dụng còn có:

- Nút xem trước mô tả HTML từ nội dung hiện tại.
- Upload ảnh đại diện và tệp PDF bổ sung **độc lập**, được phép chạy tối đa 2 upload cùng lúc.
- Nút “Xuất bản” không được nhận thêm click trong khi một request xuất bản đang hoạt động.

Hãy chọn một trong `concatMap`, `switchMap`, `mergeMap`, `exhaustMap` cho từng tác vụ và giải thích vì sao.

### 15.4. Ca D — lưu thất bại và rời trang

- S1 đang được lưu và trả HTTP 503.
- Form vẫn chứa snapshot S1, người dùng chưa chỉnh gì thêm.
- Người dùng bấm **Thử lại**.
- Sau đó họ sửa S2 nhưng rời trang khi còn debounce 500 ms.

Yêu cầu:

1. HTTP 503 không làm chết `valueChanges`.
2. Retry dùng snapshot hiện tại, giữ revision/ID đúng.
3. Không tự báo “Đã lưu” sau 503.
4. Khi rời trang trước khi S2 được gửi/xác nhận, phải có UX hoặc cơ chế bảo vệ **unsaved changes**; không giả định `ngOnDestroy` đảm bảo HTTP cuối hoàn thành.

### 15.5. Yêu cầu triển khai

1. Dùng typed `FormGroup` với hai control và validators.
2. Thiết kế `DraftPayload`, `SaveCommand` và một state đọc được biểu diễn `idle/pending/saving/saved/error/invalid`.
3. Tạo luồng snapshots với `distinctUntilChanged` và `debounceTime(500)`; tránh lưu dữ liệu hydrate ban đầu bằng `emitEvent:false`.
4. Dùng `concatMap` cho save S1/S2 và `catchError` bên trong mỗi HTTP.
5. Gắn `draftId` và revision vào command để tránh trộn ID khi đổi màn hình.
6. Theo dõi revision chỉnh sửa và revision đã xác nhận, không lấy `form.dirty` làm bằng chứng đã lưu.
7. Viết test bằng `HttpTestingController` cho Ca A và B; test 503/retry ở Ca D.
8. Giải thích vì sao `switchMap` không được coi là đủ để ngăn backend ghi dữ liệu cũ.
9. Đề xuất `ETag/If-Match` hoặc số version do server cấp nếu hai tab có thể sửa cùng bản nháp.
10. Nêu cách thiết kế “một in-flight + một pending-latest” nếu muốn gộp các snapshot chờ thành một lần lưu cuối.

### 15.6. Tự đối chiếu

| Ca | Chiến lược phù hợp | Kết quả cần đạt |
| --- | --- | --- |
| A | `debounceTime(500)` trước save | Một PUT `Angular Reactive` |
| B | `concatMap` | HTTP S1 xong mới bắt đầu S2; ack S1 chưa phải saved |
| C — preview | `switchMap` | Chỉ hiển thị preview tương ứng input mới nhất khi emission mới tới |
| C — upload độc lập | `mergeMap(..., 2)` | Có thể chạy hai upload cùng lúc, nhận kết quả theo ID |
| C — xuất bản chống click lặp | `exhaustMap` | Bỏ click thêm khi request xuất bản đang chạy |
| D — retry 503 | `catchError` inner + retry có kiểm soát | Luồng còn sống, không đánh dấu saved khi thất bại |
| D — rời trang với S2 chưa lưu | Guard/pending policy | Người dùng không bị đánh lừa rằng đã lưu |

**Các ca là độc lập**, trừ các bước được nêu liên tục trong từng ca. Không cộng dồn revision hoặc request giữa Ca A, B, C và D. Các con số thời gian chỉ dùng để kiểm thử debounce và thứ tự; không cần gọi mạng thật.

## Ghi nhớ

- **Tự động lưu phải có chính sách đồng thời đúng nghiệp vụ.** Không có một flattening operator tốt nhất cho mọi mutation.
- **`concatMap`** tuần tự hóa request; thích hợp khi cùng một bản nháp phải được ghi theo thứ tự. **`switchMap`** chỉ giữ inner mới nhất; phù hợp preview/validation nhưng **không đảm bảo server rollback save cũ**.
- **`mergeMap`** chạy song song các tác vụ độc lập; **`exhaustMap`** bỏ event khi đang bận và chỉ phù hợp khi việc bỏ event được chấp nhận.
- **Debounce không phải concurrency control.** Gộp phím gõ trước HTTP khác với gộp pending-latest trong lúc server đang lưu.
- **Snapshot phải gắn với ID/revision tại thời điểm phát command.** Không đọc lại ID hoặc payload muộn khi request đang xếp hàng.
- **“Đã lưu” nghĩa là revision hiện tại đã được xác nhận**, theo đúng hợp đồng response server. HTTP 200 của revision cũ không đủ.
- **Lỗi phải được bắt ở từng inner request** để luồng autosave tiếp tục xử lý lần sửa mới; retry cần giới hạn, phân loại và idempotency/version khi phù hợp.
- **Teardown không đảm bảo lưu thành công.** Khi rời trang, cần chính sách unsaved changes hoặc lưu bền phù hợp; khi nhiều tab cùng sửa, cần optimistic concurrency ở backend.
- **Kiểm thử bằng thứ tự request có kiểm soát**: snapshot sau debounce, hàng đợi S1/S2, UI pending sau ack S1, lỗi/retry, invalid form và hủy khi destroy.
