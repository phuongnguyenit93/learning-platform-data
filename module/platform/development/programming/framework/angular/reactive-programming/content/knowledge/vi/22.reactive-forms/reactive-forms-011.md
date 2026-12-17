# Kiểm thử trạng thái pending, invalid, pristine và thao tác reset

Một biểu mẫu đăng ký Angular có trường tên đăng nhập, tên hiển thị và nút **Lưu**. Trường tên đăng nhập phải có ít nhất ba ký tự và được backend kiểm tra trùng. Người dùng gõ tên `minh`: validator đồng bộ chấp nhận, nhưng HTTP kiểm tra tên vẫn chưa trả lời. Trong thời điểm này, biểu mẫu **không phải `VALID`, cũng không phải `INVALID`; nó đang `PENDING`**. Nếu component chỉ kiểm tra `!form.invalid` để cho phép gửi, một dữ liệu chưa xác thực có thể vượt qua bước bảo vệ UI.

Cũng ở biểu mẫu đó, người dùng gõ `minh` rồi bấm **Đặt lại** khi request kiểm tra tên còn chờ. Giá trị phải về mặc định, các cờ `dirty/touched` phải được đặt lại theo hợp đồng, request không còn phù hợp phải dừng và lỗi từ kết quả cũ không được quay lại làm hỏng form. Một bài test chỉ kiểm tra `form.value` sau reset sẽ bỏ sót nhiều lỗi như vậy.

Bài thuộc chương **Biểu mẫu phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request lỗi thời và kiểm thử chuyển trạng thái. Trọng tâm là **kiểm thử trạng thái `PENDING`, `INVALID`, `pristine` và `reset`** của Angular Reactive Forms; những ví dụ HTTP và Signals phục vụ trực tiếp cho các hợp đồng đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `status === 'VALID'`, `'INVALID'`, `'PENDING'` và `'DISABLED'`; không coi `!invalid` là đồng nghĩa `valid`.
2. Giải thích cách validator đồng bộ và bất đồng bộ phối hợp, khi nào một control/form bắt đầu hoặc kết thúc `PENDING`.
3. Viết test với `fakeAsync`/`tick` và `HttpTestingController` để kiểm soát async validator mà không dùng mạng thật.
4. Kiểm tra request async validator cũ bị unsubscribe khi giá trị được thay thế, reset hoặc control mất hiệu lực theo chính sách form.
5. Phân biệt `pristine/dirty` với `untouched/touched` và biết vì sao `setValue` bằng mã không nhất thiết đánh dấu dirty.
6. Kiểm chứng `reset()` khôi phục giá trị theo `defaultValue`/`nonNullable`, cùng cờ pristine/untouched và validation status được tính lại.
7. Phân biệt `markAsPristine()`, `markAsUntouched()`, `setErrors()`, `patchValue()` và `reset()` theo mục đích thực tế.
8. Test `emitEvent: false`, `updateOn: 'blur'` và ảnh hưởng đến `valueChanges`/`statusChanges` hoặc Signal dẫn xuất.
9. Thiết kế form có guard submit đúng khi pending, invalid, disabled và request lưu đang chạy.
10. Tổ chức các kiểm thử unit cho `FormControl`, integration cho template/DOM, và các invariant khi dùng RxJS, Signals hoặc NgRx.

## 2. Bốn trạng thái validation, không phải hai

Mỗi `AbstractControl` trong Angular Forms có một thuộc tính `status`. Các trạng thái thường dùng gồm:

| `status` | Ý nghĩa | `valid` | `invalid` | `pending` |
| --- | --- | --- | --- | --- |
| `VALID` | Các quy tắc validation hiện tại đã đạt. | `true` | `false` | `false` |
| `INVALID` | Có lỗi validation đã được xác định. | `false` | `true` | `false` |
| `PENDING` | Đang chờ validation bất đồng bộ hoặc được đánh dấu pending. | `false` | `false` | `true` |
| `DISABLED` | Control bị vô hiệu hóa; không tham gia validation tổng hợp như control enabled. | `false` | `false` | `false` |

**Hệ quả quan trọng:**

```ts
// Sai: cho phép cả PENDING và DISABLED.
if (!this.form.invalid) {
  this.save(this.form.getRawValue());
}
```

Điều kiện `!form.invalid` đúng ở cả `VALID`, `PENDING` và `DISABLED`. Nếu yêu cầu chỉ gửi sau khi biểu mẫu đã được kiểm tra hợp lệ, hãy viết:

```ts
if (this.form.status !== 'VALID') return;
// Hoặc: if (!this.form.valid) return;
this.save(this.form.getRawValue());
```

Đối với thao tác lưu thực tế, cần thêm guard tác vụ `saving` và kiểm tra quyền ở backend. Validation client là hỗ trợ trải nghiệm, **không thay** validation và authorization server.

### 2.1. `pending` không có nghĩa “đang gửi form”

`form.pending` phản ánh **validation đang chờ**, không phải request lưu dữ liệu sau khi submit. Hai quá trình độc lập:

```text
Người dùng chỉnh tên -> sync validation -> async validator -> PENDING
                                                         -> VALID/INVALID

Người dùng Submit (chỉ nếu VALID)
                    -> Save HTTP -> saving -> saved/error
```

Đừng dùng một boolean `isLoading` chung cho cả “đang kiểm tra tên” và “đang lưu hồ sơ”. Nó khiến UI không biết cần chặn nút nào hoặc cho phép nhập trong lúc nào.

### 2.2. Trạng thái của `FormGroup` là trạng thái tổng hợp

Một `FormGroup` chứa nhiều control. Khi một control đang có validator bất đồng bộ, group có thể ở trạng thái `PENDING`. Không giả định rằng chỉ cần một control khác có lỗi required thì `form.invalid` luôn đúng: trạng thái được tính theo ưu tiên và lỗi ở cấp group/control, trong đó `PENDING` của một thành viên có thể khiến tổng thể pending dù thành viên khác đang invalid.

Do đó điều kiện submit đúng là **`form.valid`**, không dùng các suy luận kiểu “pending nhưng không invalid thì vẫn gửi được”.

## 3. Validation state và interaction state là hai trục độc lập

`pristine/dirty` và `untouched/touched` không phải trạng thái validation.

| Thuộc tính | Câu hỏi | Khi nào thay đổi thông thường? |
| --- | --- | --- |
| `pristine` | Người dùng đã làm thay đổi giá trị qua tương tác UI chưa? | Ban đầu `true`; user edit làm `dirty`. |
| `dirty` | Đã có tương tác thay đổi giá trị qua UI? | Ban đầu `false`; thường `true` sau input của người dùng. |
| `untouched` | Control đã trải qua sự kiện blur/touch theo giao diện chưa? | Ban đầu `true`. |
| `touched` | Người dùng đã rời control hay code chủ động đánh dấu touched? | Thường thành `true` sau blur. |
| `valid/invalid/pending` | Giá trị đã qua quy tắc validation chưa? | Thay đổi khi validation được chạy/hoàn tất. |

Một control có thể vừa `dirty` vừa `VALID`, hoặc `pristine` nhưng `INVALID` do required, hoặc `touched` mà vẫn `pristine` vì người dùng chỉ focus rồi blur.

### 3.1. Không đồng nhất `dirty` với “giá trị khác mặc định”

`dirty` là metadata về **tương tác**, không phải phép so sánh dữ liệu hiện tại với giá trị khởi tạo.

```ts
import { FormControl } from '@angular/forms';

const name = new FormControl('An', { nonNullable: true });

expect(name.pristine).toBeTrue();

name.setValue('Bình'); // Cập nhật bằng mã chương trình.
expect(name.value).toBe('Bình');
expect(name.pristine).toBeTrue(); // setValue không tự markAsDirty.

name.markAsDirty();
expect(name.dirty).toBeTrue();

name.setValue('An'); // Bằng lại giá trị gốc nhưng vẫn có cờ dirty.
expect(name.dirty).toBeTrue();
```

Nếu muốn biết form có **thay đổi chưa lưu so với snapshot server**, nên so sánh dữ liệu hoặc quản lý bản nháp/baseline riêng; chỉ nhìn `dirty` có thể chưa đủ, nhất là khi hydrate form bằng code.

### 3.2. `markAsTouched` không thay đổi `pristine`

```ts
const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required],
});

email.markAsTouched();

expect(email.touched).toBeTrue();
expect(email.pristine).toBeTrue();
expect(email.invalid).toBeTrue();
```

Đoạn minh họa cần import `FormControl` và `Validators` từ `@angular/forms`. Người dùng chưa thay giá trị, nhưng việc để trống đã vi phạm `required`; touched thường được dùng để quyết định **khi nào hiển thị** thông báo lỗi.

### 3.3. Công thức hiển thị lỗi thường dùng

```ts
const showError =
  control.invalid && (control.touched || submitAttempted);
```

Ở đây `submitAttempted` là boolean hoặc Signal do component quản lý. Công thức này không hiển thị lỗi required quá sớm khi form mới mở, nhưng hiển thị sau blur hoặc sau khi người dùng bấm submit.

Trong template:

```html
@if (username.invalid && (username.touched || attempted())) {
  @if (username.hasError('required')) {
    <p>Vui lòng nhập tên đăng nhập.</p>
  }
  @if (username.hasError('minlength')) {
    <p>Tên đăng nhập cần ít nhất 3 ký tự.</p>
  }
}
```

Đây là đoạn minh họa trong một component có `username` và `attempted()`. Cần bố trí `aria-describedby`/`aria-invalid` phù hợp để người dùng công nghệ hỗ trợ nhận thông báo, và kiểm tra rằng lỗi được hiển thị đúng lúc.

## 4. Thứ tự sync validator và async validator

Async validator dùng cho kiểm tra cần thời gian: tên đăng nhập đã tồn tại, mã khuyến mãi còn hiệu lực hoặc tên dự án trùng. Angular thường xử lý:

1. Nhận giá trị mới.
2. Chạy **validator đồng bộ**.
3. Nếu sync validation chưa đạt, control `INVALID` và thường **không chạy async validator** cho giá trị đó.
4. Khi sync validation qua, chạy async validator; status chuyển `PENDING`.
5. Async validator trả kết quả hoặc lỗi đã xử lý; status trở thành `VALID` hay `INVALID` tương ứng.

```mermaid
flowchart TD
    A[Giá trị mới] --> B[Chạy sync validators]
    B --> C{Có sync error?}
    C -->|Có| D[INVALID, không cần hỏi server]
    C -->|Không| E[PENDING]
    E --> F[Async validator Observable/Promise]
    F --> G{Kết quả?}
    G -->|null| H[VALID]
    G -->|ValidationErrors| I[INVALID]
    F --> J[Giá trị khác/reset]
    J --> K[Hủy subscription validator cũ nếu có]
    K --> A
```

### 4.1. Một async validator phải hoàn tất

Một `AsyncValidatorFn` trả `Promise<ValidationErrors | null>` hoặc `Observable<ValidationErrors | null>`. Giá trị `null` nghĩa là **không có lỗi**; một object lỗi nghĩa là **invalid**.

Nếu Observable không bao giờ hoàn tất (ví dụ một `Subject` sống mãi, WebSocket không cắt), control có thể kẹt ở trạng thái `PENDING`. Với `HttpClient.get`, nguồn HTTP hữu hạn thông thường complete sau response. Với stream dài hạn, cần chọn một kết quả và hoàn tất bằng `take(1)` hoặc cách phù hợp.

**Không subscribe thủ công bên trong validator** rồi trả `void`. Hãy **return Observable** để Angular sở hữu subscription, có thể ngắt kết quả cũ khi giá trị đổi.

### 4.2. `PENDING` không phải lỗi

Khi status `PENDING`:

```ts
expect(control.pending).toBeTrue();
expect(control.valid).toBeFalse();
expect(control.invalid).toBeFalse();
```

Nếu template kiểm tra mỗi `control.errors` trong lúc pending, nó có thể không cho biết toàn bộ câu chuyện: request chưa có kết luận, và tùy tình huống có thể có lỗi sync/group đang hiện hữu. Hiển thị một trạng thái “Đang kiểm tra…” riêng và disable submit dựa trên `!form.valid`.

## 5. Ví dụ API kiểm tra tên đăng nhập có thể test

Chúng ta xây một feature quản lý hồ sơ để tạo các trạng thái có thể kiểm thử mà **không cần backend thật**.

### 5.1. Service chỉ phụ trách HTTP

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';

export type UsernameAvailabilityResponse = Readonly<{
  available: boolean;
}>;

@Injectable({ providedIn: 'root' })
export class UsernameAvailabilityApi {
  private readonly http = inject(HttpClient);

  isAvailable(username: string): Observable<boolean> {
    return this.http.get<UsernameAvailabilityResponse>(
      '/api/users/availability',
      { params: { username } },
    ).pipe(
      map(response => response.available),
    );
  }
}
```

Trong test, `HttpTestingController` sẽ intercept đúng endpoint `GET /api/users/availability?username=...`. TypeScript generic chỉ biểu diễn kiểu mong đợi, không chứng minh response thật đã đúng schema.

### 5.2. Async validator tường minh, trả Observable

```ts
import {
  AbstractControl,
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';
import { Observable, catchError, map, of } from 'rxjs';

export function usernameAvailableValidator(
  api: UsernameAvailabilityApi,
): AsyncValidatorFn {
  return (
    control: AbstractControl,
  ): Observable<ValidationErrors | null> => {
    const username = String(control.value ?? '').trim();

    if (!username) {
      return of(null);
    }

    return api.isAvailable(username).pipe(
      map(available =>
        available ? null : { usernameTaken: true },
      ),
      // Ở ví dụ, không thể xác nhận tên hợp lệ khi mạng lỗi.
      catchError(() => of({ availabilityCheckFailed: true })),
    );
  };
}
```

**Ý nghĩa:**

- Tên trống sẽ bị `Validators.required` chặn trước khi cần gọi server.
- API trả `available: true` → validator phát `null` → nếu các validator khác đạt thì `VALID`.
- API trả `available: false` → validator phát `{ usernameTaken: true }` → `INVALID`.
- HTTP lỗi → phát `{ availabilityCheckFailed: true }` để control không bị đánh dấu hợp lệ một cách im lặng.

Đây là lựa chọn **fail closed về validation**: khi server chưa xác nhận thì không cho coi tên là hợp lệ. Một feature khác có thể chọn policy offline khác, nhưng phải được đặc tả và kiểm thử. Không tự coi mọi network failure là “tên còn trống” (`of(null)`).

### 5.3. Debounce trong async validator là lựa chọn riêng

Nếu cần chờ 300 ms trước khi gọi server, có thể đặt timer **bên trong** Observable mà validator trả:

```ts
import { timer, switchMap } from 'rxjs';

// Ý tưởng, đặt trong return của validator:
return timer(300).pipe(
  switchMap(() => api.isAvailable(username)),
  map(available =>
    available ? null : { usernameTaken: true },
  ),
  catchError(() => of({ availabilityCheckFailed: true })),
);
```

Khi control nhận giá trị khác, Angular sẽ quản lý việc unsubscribe validator Observable trước đó. Một timer chưa phát sẽ không tạo HTTP. Trong suốt thời gian đợi timer, trạng thái có thể là `PENDING`.

**Đừng trộn hai cơ chế debounce mà không tính thời gian:** nếu input được debounce ở `valueChanges` rồi validator lại có timer riêng, người dùng có thể phải đợi quá lâu và test sai mốc. Các test chính bên dưới sử dụng bản validator **không có timer** ở mục 5.2, nhằm tập trung vào pending, invalid, reset và HTTP cancellation.

## 6. Form typed có một nguồn sự thật

```ts
import {
  FormControl,
  FormGroup,
  Validators,
} from '@angular/forms';

export type ProfileDraft = Readonly<{
  username: string;
  displayName: string;
}>;

// Trong một component/facade đã inject UsernameAvailabilityApi:
readonly form = new FormGroup({
  username: new FormControl('', {
    nonNullable: true,
    validators: [
      Validators.required,
      Validators.minLength(3),
    ],
    asyncValidators: [
      usernameAvailableValidator(this.availabilityApi),
    ],
  }),
  displayName: new FormControl('Khách', {
    nonNullable: true,
    validators: [Validators.required],
  }),
});
```

FormGroup là nguồn sự thật của **dữ liệu biểu mẫu, errors, status và interaction flags**. Không tạo một bản sao writable chứa cả form rồi đồng bộ hai chiều bằng effect.

**Initial state của ví dụ**:

- `username = ''`, required không đạt → `username.invalid === true`, không cần HTTP.
- `displayName = 'Khách'`, đạt required.
- `form.invalid === true`, `form.pristine === true`, `form.untouched === true`.
- `attempted = false` ở component, vì chưa có thao tác submit.

Một form có thể **INVALID nhưng vẫn pristine/untouched** khi mới mở. Điều này là bình thường; chỉ nên hiển thị thông báo lỗi theo chính sách UX.

## 7. Component đầy đủ: guard submit và reset

Ví dụ dưới dùng Angular Reactive Forms với Signals cho **state UI nằm ngoài form**: người dùng đã từng submit hay chưa. Khi form `VALID`, component phát một command `saveRequested` để host/service khác xử lý lưu, thay vì giả định validation đồng nghĩa lưu backend thành công.

```ts
import {
  Component,
  inject,
  output,
  signal,
} from '@angular/core';
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';

@Component({
  selector: 'app-profile-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <label for="username">Tên đăng nhập</label>
      <input
        id="username"
        type="text"
        formControlName="username"
        [attr.aria-invalid]="username.invalid &&
          (username.touched || attempted())"
      />

      @if (username.pending) {
        <p>Đang kiểm tra tên đăng nhập...</p>
      }

      @if (username.invalid &&
           (username.touched || attempted())) {
        @if (username.hasError('required')) {
          <p>Vui lòng nhập tên đăng nhập.</p>
        }
        @if (username.hasError('minlength')) {
          <p>Tên đăng nhập cần ít nhất 3 ký tự.</p>
        }
        @if (username.hasError('usernameTaken')) {
          <p>Tên đăng nhập đã được sử dụng.</p>
        }
        @if (username.hasError('availabilityCheckFailed')) {
          <p>Không kiểm tra được tên. Hãy thử lại.</p>
        }
      }

      <label for="display-name">Tên hiển thị</label>
      <input
        id="display-name"
        type="text"
        formControlName="displayName"
      />

      @if (displayName.invalid &&
           (displayName.touched || attempted())) {
        <p>Vui lòng nhập tên hiển thị.</p>
      }

      <p>Trạng thái validation: {{ form.status }}</p>
      <p>Pristine: {{ form.pristine }}</p>

      <button
        type="submit"
        [disabled]="form.status !== 'VALID' || saving()"
      >
        Lưu
      </button>
      <button type="button" (click)="resetDraft()">
        Đặt lại
      </button>
    </form>
  `,
})
export class ProfileFormComponent {
  private readonly availabilityApi = inject(UsernameAvailabilityApi);

  readonly attempted = signal(false);

  // Host có thể truyền chính sách đang lưu; ví dụ ở đây
  // chủ động để saving là trạng thái do host cập nhật qua API.
  readonly saving = signal(false);

  readonly saveRequested = output<ProfileDraft>();

  readonly form = new FormGroup({
    username: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.minLength(3),
      ],
      asyncValidators: [
        usernameAvailableValidator(this.availabilityApi),
      ],
    }),
    displayName: new FormControl('Khách', {
      nonNullable: true,
      validators: [Validators.required],
    }),
  });

  get username() {
    return this.form.controls.username;
  }

  get displayName() {
    return this.form.controls.displayName;
  }

  setSaving(value: boolean): void {
    // Host/feature gọi khi trạng thái HTTP save thực sự thay đổi.
    // Không đồng nhất saving với form.pending.
    this.saving.set(value);
  }

  submit(): void {
    this.attempted.set(true);
    this.form.markAllAsTouched();

    // Đúng cho cả INVALID, PENDING và DISABLED.
    if (this.form.status !== 'VALID' || this.saving()) return;

    this.saveRequested.emit(this.form.getRawValue());
  }

  resetDraft(): void {
    this.form.reset({
      username: '',
      displayName: 'Khách',
    });

    // Các state UI bên ngoài FormGroup không tự reset.
    this.attempted.set(false);
  }
}
```

**Giới hạn mẫu:** `saving` là state của quá trình lưu bên ngoài validation. `setSaving` chỉ là điểm tích hợp minh họa; host/feature service cần cập nhật nó theo trạng thái thực của HTTP save, khử double-submit và xử lý lỗi. Có thể thay field bằng Angular `input(false)` nếu host kiểm soát trạng thái qua property binding; ví dụ dùng Signal đơn giản để tập trung vào tests Reactive Forms.

### 7.1. Vì sao gọi `markAllAsTouched()` khi submit?

Khi người dùng nhấn Lưu trên form invalid, component cần hiển thị lỗi của cả các trường chưa từng focus. `markAllAsTouched()` thay đổi cờ touched, **không sửa giá trị** và **không biến form thành dirty**.

Nếu form đang `PENDING`, thông báo “Đang kiểm tra…” vẫn cần hiển thị. Đừng chỉ kiểm tra `invalid` rồi hiển thị tất cả lỗi trong lúc backend chưa xác nhận.

### 7.2. Tại sao cả button guard và handler guard?

`[disabled]="form.status !== 'VALID' || saving()"` hỗ trợ UX, nhưng kiểm tra trong `submit()` vẫn cần thiết vì code có thể gọi method trực tiếp, hoặc một sự kiện xảy ra trước khi giao diện cập nhật. **Backend vẫn phải kiểm tra lại** mọi dữ liệu và quyền.

### 7.3. Reset có phạm vi nghiệp vụ

`form.reset(...)` cập nhật FormGroup và các cờ interaction. Nó **không tự** đặt `attempted=false` hoặc `saving=false` vì đó là Signals ngoài form.

Nếu đang có HTTP save pending, không tùy tiện đặt `saving=false` chỉ vì người dùng bấm Reset: request lưu cũ có thể vẫn đang chạy. Cần chính sách riêng cho việc hủy/giữ save request, đánh dấu submission và đối chiếu response theo request ID.

## 8. Kiểm thử thuần `FormControl`: nhanh và độc lập DOM

Trước khi dùng `TestBed`, test các invariant không cần Angular component.

### 8.1. Required: invalid dù pristine

```ts
import { FormControl, Validators } from '@angular/forms';

describe('FormControl sync status', () => {
  it('bắt đầu INVALID nhưng vẫn pristine và untouched', () => {
    const control = new FormControl('', {
      nonNullable: true,
      validators: [Validators.required],
    });

    expect(control.status).toBe('INVALID');
    expect(control.invalid).toBeTrue();
    expect(control.pristine).toBeTrue();
    expect(control.untouched).toBeTrue();
  });

  it('đủ giá trị thì VALID nhưng setValue không tự làm dirty', () => {
    const control = new FormControl('', {
      nonNullable: true,
      validators: [Validators.required],
    });

    control.setValue('Minh');

    expect(control.valid).toBeTrue();
    expect(control.dirty).toBeFalse();
  });
});
```

Vì `setValue` gọi từ code không mô phỏng đầy đủ sự kiện input của người dùng, test `dirty` thông qua DOM cần một ca integration riêng ở mục 13.

### 8.2. Trạng thái touched và pristine không phụ thuộc nhau

```ts
it('chỉ markAsTouched không làm dirty', () => {
  const control = new FormControl('An', {
    nonNullable: true,
  });

  control.markAsTouched();

  expect(control.touched).toBeTrue();
  expect(control.pristine).toBeTrue();

  control.markAsDirty();
  expect(control.touched).toBeTrue();
  expect(control.dirty).toBeTrue();
});
```

### 8.3. Dấu hiệu form từng bị chỉnh sửa không tự xóa khi giá trị quay về như cũ

```ts
it('dirty không phải phép so sánh value với defaultValue', () => {
  const control = new FormControl('An', {
    nonNullable: true,
  });

  control.markAsDirty();
  control.setValue('Bình');
  control.setValue('An');

  expect(control.value).toBe('An');
  expect(control.dirty).toBeTrue();
});
```

Nếu nghiệp vụ muốn nút “Lưu” chỉ sáng khi draft **khác bản đã được lưu**, nên tính `hasChanges` từ dữ liệu/baseline hoặc state owner riêng, không chỉ nhìn `form.dirty`.

## 9. Test `PENDING` với `HttpTestingController`

### 9.1. Cấu hình TestBed và API giả

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { FormControl, Validators } from '@angular/forms';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('username async validator', () => {
  let api: UsernameAvailabilityApi;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    api = TestBed.inject(UsernameAvailabilityApi);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  function makeControl(): FormControl<string> {
    return new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.minLength(3),
      ],
      asyncValidators: [usernameAvailableValidator(api)],
    });
  }

  function expectCheck(username: string) {
    return httpMock.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/users/availability' &&
      request.params.get('username') === username,
    );
  }

  // Các case test ở mục 9–11 dùng khung này.
});
```

Với API dùng `HttpClient`, test backend không phát response cho tới khi gọi `flush(...)`. Vì vậy test có thể quan sát chính xác lúc control đang `PENDING` và quyết định khi nào nó chuyển sang `VALID/INVALID`.

### 9.2. Sync invalid không gọi async HTTP

```ts
it('required/minlength chặn async validator khi chưa đạt', () => {
  const control = makeControl();

  expect(control.invalid).toBeTrue();
  expect(control.hasError('required')).toBeTrue();

  control.setValue('ab'); // Chỉ hai ký tự.
  expect(control.invalid).toBeTrue();
  expect(control.hasError('minlength')).toBeTrue();

  httpMock.expectNone(request =>
    request.url === '/api/users/availability',
  );
});
```

Nếu viết async validator thành một subscription ngoài form không gắn đúng validation lifecycle, test có thể phát HTTP kể cả với dữ liệu sync invalid. Mẫu đúng tránh yêu cầu mạng không cần thiết.

### 9.3. Pending rồi VALID

```ts
it('PENDING trước response, VALID khi server xác nhận', fakeAsync(() => {
  const control = makeControl();
  const seen: string[] = [];

  const sub = control.statusChanges.subscribe(status => {
    seen.push(status);
  });

  control.setValue('minh');

  expect(control.status).toBe('PENDING');
  expect(control.pending).toBeTrue();
  expect(control.valid).toBeFalse();
  expect(control.invalid).toBeFalse();

  const request = expectCheck('minh');
  expect(request.cancelled).toBeFalse();

  request.flush({ available: true });
  tick();

  expect(control.status).toBe('VALID');
  expect(control.valid).toBeTrue();
  expect(control.errors).toBeNull();

  expect(seen).toContain('PENDING');
  expect(seen.at(-1)).toBe('VALID');

  sub.unsubscribe();
}));
```

Không kiểm tra bằng `setTimeout(..., 2000)` hoặc gọi backend thật. Test điều khiển response tại `request.flush`, rồi flush các microtask liên quan bằng `tick()`.

### 9.4. Pending rồi INVALID do tên bị trùng

```ts
it('PENDING thành INVALID khi usernameTaken', fakeAsync(() => {
  const control = makeControl();

  control.setValue('admin');
  expect(control.pending).toBeTrue();

  expectCheck('admin').flush({ available: false });
  tick();

  expect(control.invalid).toBeTrue();
  expect(control.hasError('usernameTaken')).toBeTrue();
  expect(control.pending).toBeFalse();
}));
```

Không suy từ `HTTP 200` rằng form hợp lệ. HTTP 200 có thể chứa **kết quả nghiệp vụ không đạt validation**, ví dụ `{ available: false }`.

### 9.5. Network error chuyển thành validation error, không kẹt pending

```ts
it('HTTP lỗi đưa control về INVALID với mã lỗi rõ', fakeAsync(() => {
  const control = makeControl();

  control.setValue('minh');
  expect(control.pending).toBeTrue();

  expectCheck('minh').flush(
    { code: 'SERVICE_UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' },
  );
  tick();

  expect(control.pending).toBeFalse();
  expect(control.invalid).toBeTrue();
  expect(control.hasError('availabilityCheckFailed')).toBeTrue();
}));
```

Mẫu validator dùng `catchError` để phát một `ValidationErrors` và **complete**. Nếu async validator bỏ mặc error terminal hoặc trả Observable không bao giờ complete, UI có thể không nhận được trạng thái kết thúc như dự định.

## 10. Kiểm thử hủy async validation lỗi thời

Trường hợp thường gặp: người dùng vừa nhập `minh`, HTTP kiểm tra tên A đang chờ, sau đó đổi sang `minh2`. Kết quả của A không được làm `minh2` bị invalid.

### 10.1. Giá trị mới thay thế request cũ

```ts
it('đổi tên hủy request validator cũ', fakeAsync(() => {
  const control = makeControl();

  control.setValue('minh');
  const requestA = expectCheck('minh');

  expect(requestA.cancelled).toBeFalse();

  control.setValue('minh2');

  expect(requestA.cancelled).toBeTrue();
  expect(control.pending).toBeTrue();

  const requestB = expectCheck('minh2');
  requestB.flush({ available: true });
  tick();

  expect(control.value).toBe('minh2');
  expect(control.valid).toBeTrue();
  expect(control.hasError('usernameTaken')).toBeFalse();
}));
```

Đây là **cancellation ở subscription phía Angular client**. Nó không chứng minh backend đã dừng xử lý request A. Quan trọng là **kết quả A không còn quyền cập nhật validation state của tên B**.

**Không gọi `requestA.flush(...)` sau khi đã hủy** để cố mô phỏng A trả muộn: testing backend có thể từ chối flush request cancelled. Test đã chứng minh chính sách hủy qua `cancelled`; nếu cần mô phỏng hai response thực sự về đảo thứ tự, dùng pipeline khác giữ cả hai request hoạt động và guard theo request ID.

### 10.2. Reset trong khi pending

```ts
it('reset hủy check cũ, trả trạng thái mặc định', fakeAsync(() => {
  const control = makeControl();

  control.setValue('minh');
  control.markAsDirty();
  control.markAsTouched();

  const request = expectCheck('minh');
  expect(control.pending).toBeTrue();

  control.reset();

  // Vì control nonNullable có defaultValue = '',
  // Validators.required lập tức làm nó INVALID.
  expect(request.cancelled).toBeTrue();
  expect(control.value).toBe('');
  expect(control.invalid).toBeTrue();
  expect(control.hasError('required')).toBeTrue();
  expect(control.pending).toBeFalse();
  expect(control.pristine).toBeTrue();
  expect(control.untouched).toBeTrue();

  httpMock.expectNone(req =>
    req.url === '/api/users/availability',
  );
  tick();
}));
```

**Nhận xét:** Reset không có nghĩa status luôn `VALID` hoặc `idle`. Reset **chạy lại validation** cho giá trị sau reset. Nếu giá trị mặc định rỗng và field required, trạng thái hợp lệ của control sau reset là **INVALID nhưng pristine/untouched**.

### 10.3. Chuyển từ async pending sang sync-invalid

```ts
it('giá trị không đạt sync rule hủy pending check', fakeAsync(() => {
  const control = makeControl();

  control.setValue('minh');
  const request = expectCheck('minh');

  control.setValue('ab');

  expect(request.cancelled).toBeTrue();
  expect(control.invalid).toBeTrue();
  expect(control.hasError('minlength')).toBeTrue();
  expect(control.pending).toBeFalse();

  httpMock.expectNone(req =>
    req.url === '/api/users/availability',
  );
  tick();
}));
```

Vì `'ab'` chưa đạt `minLength(3)`, Angular không cần mở HTTP mới. Một test tốt kiểm tra **cả việc hủy request A lẫn việc không tạo request B**.

## 11. Reset: giá trị mặc định, trạng thái và sự kiện

`reset()` có nhiều tác động hơn `setValue(...)`:

- Đặt giá trị về mặc định hoặc giá trị được truyền vào.
- Đặt lại các cờ **pristine** và **untouched** của control/group theo cơ chế Forms.
- Tính lại validation state theo giá trị mới.
- Có thể phát `valueChanges`/`statusChanges`, trừ khi cấu hình `emitEvent: false`.
- Có thể khởi động async validator mới nếu giá trị reset **đạt sync validation**.

### 11.1. Nullable và nonNullable cho kết quả `reset()` khác nhau

```ts
import { FormControl } from '@angular/forms';

it('nullable reset về null, nonNullable về defaultValue', () => {
  const nullable = new FormControl('An');
  const nonNullable = new FormControl('An', {
    nonNullable: true,
  });

  nullable.setValue('Bình');
  nonNullable.setValue('Bình');

  nullable.reset();
  nonNullable.reset();

  expect(nullable.value).toBeNull();
  expect(nonNullable.value).toBe('An');
});
```

Đây là khác biệt về **hợp đồng khởi tạo**, không phải lỗi reset. Trong typed forms, `nonNullable: true` thường giúp giảm tình huống phải xử lý `null` sau reset.

### 11.2. Reset với giá trị tường minh

```ts
it('reset về một giá trị được chỉ định', () => {
  const control = new FormControl('An', {
    nonNullable: true,
  });

  control.setValue('Bình');
  control.markAsDirty();
  control.markAsTouched();

  control.reset('Minh');

  expect(control.value).toBe('Minh');
  expect(control.pristine).toBeTrue();
  expect(control.untouched).toBeTrue();
  expect(control.valid).toBeTrue();
});
```

**Chú ý:** Lần `reset('Minh')` này không tự biến `defaultValue` khởi tạo thành `'Minh'`. Khi cần “chốt baseline mới sau lưu thành công”, hãy có quy tắc lưu baseline hoặc khởi tạo control theo dữ liệu đã load; đừng giả định một `reset(value)` luôn thay đổi giá trị mặc định lâu dài.

### 11.3. Reset FormGroup và một phần giá trị

```ts
const group = new FormGroup({
  username: new FormControl('An', { nonNullable: true }),
  city: new FormControl('Huế', { nonNullable: true }),
});

group.patchValue({ username: 'Bình' });
group.markAllAsTouched();
group.controls.username.markAsDirty();

group.reset({
  username: 'Minh',
  city: 'Đà Nẵng',
});

expect(group.getRawValue()).toEqual({
  username: 'Minh',
  city: 'Đà Nẵng',
});
expect(group.pristine).toBeTrue();
expect(group.untouched).toBeTrue();
```

Với FormGroup, nếu reset bằng object thiếu key, cần hiểu từng control nhận giá trị gì theo kiểu control/defaultValue; **đừng mong giá trị thiếu luôn được giữ nguyên**. Khi thiết kế nút “Đặt lại bộ lọc”, nên truyền **đủ snapshot mặc định** và kiểm thử cho từng field.

### 11.4. `markAsPristine()` không phải `reset()`

```ts
it('markAsPristine không hoàn tác giá trị', () => {
  const control = new FormControl('An', {
    nonNullable: true,
  });

  control.setValue('Bình');
  control.markAsDirty();
  control.markAsTouched();

  control.markAsPristine();

  expect(control.value).toBe('Bình');
  expect(control.pristine).toBeTrue();
  expect(control.touched).toBeTrue(); // Không tự mark untouched.
});
```

`markAsPristine()` phù hợp khi **chủ động đánh dấu** giá trị hiện tại đã được chấp nhận là bản không cần sửa tiếp, nhưng bản thân nó không lưu dữ liệu ở backend, không hủy HTTP save và không thay đổi errors.

### 11.5. Reset khi có control disabled

```ts
import { FormControl } from '@angular/forms';

const control = new FormControl('An', { nonNullable: true });

control.reset({
  value: 'Minh',
  disabled: true,
});

expect(control.value).toBe('Minh');
expect(control.disabled).toBeTrue();
expect(control.status).toBe('DISABLED');
expect(control.valid).toBeFalse();
expect(control.invalid).toBeFalse();
```

Một control disabled **không đồng nghĩa một giá trị hợp lệ**. Với FormGroup, các control disabled có thể vắng mặt trong `form.value`; `form.getRawValue()` lấy cả các giá trị disabled. Đừng dùng `getRawValue()` để vượt qua quy tắc không cho gửi trường disabled nếu backend không cho phép.

## 12. `emitEvent: false`: trạng thái thay đổi nhưng stream có thể im lặng

`reset`, `setValue` và `patchValue` có tùy chọn `emitEvent`. Với `false`, thay đổi vẫn tác động tới giá trị, cờ hoặc validation state, nhưng không phát notifications thông thường qua `valueChanges`/`statusChanges` cho thao tác đó.

```ts
it('reset emitEvent:false không phát change stream', () => {
  const control = new FormControl('An', {
    nonNullable: true,
  });

  const values: string[] = [];
  const statuses: string[] = [];

  const a = control.valueChanges.subscribe(v => values.push(v));
  const b = control.statusChanges.subscribe(s => statuses.push(s));

  control.setValue('Bình');
  control.markAsDirty();
  control.markAsTouched();

  values.length = 0;
  statuses.length = 0;

  control.reset('An', { emitEvent: false });

  expect(control.value).toBe('An');
  expect(control.pristine).toBeTrue();
  expect(control.untouched).toBeTrue();
  expect(values).toEqual([]);
  expect(statuses).toEqual([]);

  a.unsubscribe();
  b.unsubscribe();
});
```

**Rủi ro khi dùng Signals:** Nếu một `toSignal(form.valueChanges, ...)` đang lưu snapshot cuối, `reset({ emitEvent: false })` **không khiến bridge nhận event mới**. Lúc đó form và Signal dẫn xuất có thể lệch nhau. Nếu thật sự cần làm việc im lặng, phải tổ chức đường cập nhật đồng bộ rõ ràng.

### 12.1. `onlySelf` và parent status

Tùy chọn `onlySelf: true` ở một số thao tác chỉ cập nhật control hiện tại, không tự lan truyền thay đổi tới ancestor như mặc định. Vì vậy, test cần phân biệt **status của child** với **status của FormGroup**.

Nếu code chủ động dùng `onlySelf` để tối ưu một loạt thay đổi, phải gọi `updateValueAndValidity()` tại parent đúng lúc và kiểm thử sau khi đồng bộ hóa; không mặc định parent luôn được cập nhật ngay.

### 12.2. Không tắt emission để “chặn vòng lặp” mà thiếu hợp đồng

Ví dụ cùng lúc có:

- FormGroup là nguồn giá trị;
- Signal `draft` được cập nhật từ `form.valueChanges`;
- Một effect khác đọc `draft` rồi `form.patchValue`.

Đây là **hai nguồn sự thật đồng bộ hai chiều**, dễ tạo vòng lặp. `emitEvent:false` chỉ che triệu chứng. Thiết kế đơn giản hơn là để **FormGroup sở hữu giá trị form**, còn Signal chỉ là projection đọc và được khởi tạo bằng `toSignal`.

## 13. Integration test: thao tác DOM mới phản ánh dirty/touched của người dùng

Unit test gọi `control.setValue` không giống người dùng nhập trong input. Với Angular Reactive Forms, `ControlValueAccessor` kết nối sự kiện DOM và trạng thái của control.

### 13.1. Cấu hình fixture

```ts
import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('ProfileFormComponent template behavior', () => {
  let fixture: ComponentFixture<ProfileFormComponent>;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ProfileFormComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    fixture = TestBed.createComponent(ProfileFormComponent);
    httpMock = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
  });

  afterEach(() => {
    fixture.destroy();
    httpMock.verify();
  });

  function usernameInput(): HTMLInputElement {
    return fixture.nativeElement.querySelector('#username');
  }

  function typeUsername(value: string): void {
    const input = usernameInput();
    input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
  }

  function expectCheck(username: string) {
    return httpMock.expectOne(request =>
      request.url === '/api/users/availability' &&
      request.params.get('username') === username,
    );
  }

  // Test ở 13.2–13.5 nằm trong describe này.
});
```

Khi tạo component lần đầu, `username=''` không đạt `Validators.required` nên **không** phát request kiểm tra tên ban đầu. Các test chỉ cần flush request mà chính thao tác nhập hợp lệ khởi động.

### 13.2. Input event đánh dấu dirty

```ts
it('người dùng gõ input làm control dirty', fakeAsync(() => {
  const component = fixture.componentInstance;
  const username = component.username;

  expect(username.pristine).toBeTrue();

  typeUsername('minh');

  expect(username.value).toBe('minh');
  expect(username.dirty).toBeTrue();
  expect(component.form.dirty).toBeTrue();
  expect(username.pending).toBeTrue();

  expectCheck('minh').flush({ available: true });
  tick();

  expect(username.valid).toBeTrue();
}));
```

Bằng chứng dirty là **sự kiện input thực sự đi qua Angular Forms**, không phải một lệnh `markAsDirty()` trong test. Việc dùng `typeUsername` thay vì gọi `control.setValue` giúp kiểm tra dây nối DOM/form.

### 13.3. Blur đánh dấu touched

```ts
it('blur làm touched nhưng không tự đổi giá trị', () => {
  const username = fixture.componentInstance.username;

  expect(username.untouched).toBeTrue();
  expect(username.pristine).toBeTrue();

  usernameInput().dispatchEvent(
    new Event('blur', { bubbles: true }),
  );
  fixture.detectChanges();

  expect(username.touched).toBeTrue();
  expect(username.pristine).toBeTrue();
  expect(username.invalid).toBeTrue();

  expect(fixture.nativeElement.textContent)
    .toContain('Vui lòng nhập tên đăng nhập.');
});
```

Blur không tự làm một input rỗng thành dirty. Nó thay đổi cờ touched và theo template có thể làm hiện lỗi required.

### 13.4. Submit khi pending phải bị chặn

```ts
it('không phát saveRequested khi username đang PENDING', fakeAsync(() => {
  const component = fixture.componentInstance;
  const saved: ProfileDraft[] = [];

  const sub = component.saveRequested.subscribe(payload => {
    saved.push(payload);
  });

  typeUsername('minh');
  const request = expectCheck('minh');

  expect(component.form.pending).toBeTrue();
  expect(component.form.invalid).toBeFalse();

  component.submit();

  expect(component.attempted()).toBeTrue();
  expect(component.username.touched).toBeTrue();
  expect(saved).toEqual([]);

  request.flush({ available: true });
  tick();
  fixture.detectChanges();

  expect(component.form.valid).toBeTrue();

  component.submit();
  expect(saved).toEqual([
    { username: 'minh', displayName: 'Khách' },
  ]);

  sub.unsubscribe();
}));
```

Đây là test trực tiếp cho bug `if (!form.invalid) save()`. Khi đang `PENDING`, `invalid` là false nhưng `valid` cũng false. Method phải dựa vào `form.status === 'VALID'` hoặc `form.valid`.

### 13.5. Ngăn submit lặp trong lúc đang saving

```ts
it('chặn gửi lần hai khi save HTTP chưa hoàn tất', fakeAsync(() => {
  const component = fixture.componentInstance;
  const saved: ProfileDraft[] = [];
  const sub = component.saveRequested.subscribe(payload => {
    saved.push(payload);
  });

  typeUsername('minh');
  expectCheck('minh').flush({ available: true });
  tick();

  expect(component.form.valid).toBeTrue();

  component.submit();
  component.setSaving(true); // Giả lập host bắt đầu xử lý save.
  component.submit();

  expect(saved).toEqual([
    { username: 'minh', displayName: 'Khách' },
  ]);

  component.setSaving(false);
  sub.unsubscribe();
}));
```

Ở đây form vẫn `VALID` trong lúc save đang chạy; guard `saving()` độc lập chặn lần submit sau. Test giả lập state save do host quản lý, **không** tuyên bố đã gửi hay đã hoàn tất một HTTP save thật.

### 13.6. Reset từ DOM hủy validation và làm sạch interaction flags

```ts
it('reset trong lúc pending trở về invalid pristine untouched', fakeAsync(() => {
  const component = fixture.componentInstance;

  typeUsername('minh');
  usernameInput().dispatchEvent(
    new Event('blur', { bubbles: true }),
  );

  const request = expectCheck('minh');

  expect(component.username.dirty).toBeTrue();
  expect(component.username.touched).toBeTrue();
  expect(component.form.pending).toBeTrue();

  component.resetDraft();
  fixture.detectChanges();

  expect(request.cancelled).toBeTrue();
  expect(component.form.getRawValue()).toEqual({
    username: '',
    displayName: 'Khách',
  });
  expect(component.form.pristine).toBeTrue();
  expect(component.form.untouched).toBeTrue();
  expect(component.username.invalid).toBeTrue();
  expect(component.username.hasError('required')).toBeTrue();
  expect(component.attempted()).toBeFalse();
  expect(fixture.nativeElement.textContent)
    .not.toContain('Tên đăng nhập đã được sử dụng.');

  tick();
}));
```

**Quan trọng:** Reset làm form về giá trị ban đầu rỗng, nên **invalid là trạng thái đúng**. Test chỉ mong `VALID` sau reset sẽ thất bại về mặt nghiệp vụ ngay cả khi code hoạt động chính xác.

## 14. `updateOn`: 'change', 'blur', 'submit' thay đổi mốc validation

Reactive Forms cho phép chọn thời điểm cập nhật/validation qua `updateOn`:

| `updateOn` | Thời điểm cập nhật thường gặp qua UI | Rủi ro test sai |
| --- | --- | --- |
| `'change'` (mặc định) | Sau mỗi thay đổi input được ControlValueAccessor gửi. | Test giả định chỉ validation sau blur. |
| `'blur'` | Khi input blur, mới commit giá trị pending từ UI. | Test chỉ dispatch `input` rồi mong HTTP xuất hiện. |
| `'submit'` | Khi ngữ cảnh form submit để đồng bộ thay đổi bị trì hoãn. | Test gọi riêng `control.setValue` rồi xem đó như thao tác submit DOM. |

### 14.1. Control với `updateOn: 'blur'`

```ts
const username = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required],
  asyncValidators: [usernameAvailableValidator(api)],
  updateOn: 'blur',
});
```

Người dùng gõ vào input rồi **chưa blur**: form có thể chưa commit giá trị mới lên control và chưa chạy async check. Khi blur, nó mới áp dụng giá trị và thực hiện validation.

### 14.2. Test nên dùng input và blur event, không dùng `setValue`

```ts
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed, fakeAsync, tick } from '@angular/core/testing';

@Component({
  standalone: true,
  imports: [ReactiveFormsModule],
  template: '<input id="blur-username" [formControl]="username" />',
})
class BlurUsernameHost {
  private readonly api = inject(UsernameAvailabilityApi);

  readonly username = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required],
    asyncValidators: [usernameAvailableValidator(this.api)],
    updateOn: 'blur',
  });
}

it('updateOn blur không gọi HTTP lúc gõ, gọi sau blur', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [BlurUsernameHost],
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });

  const fixture = TestBed.createComponent(BlurUsernameHost);
  const httpMock = TestBed.inject(HttpTestingController);
  const control = fixture.componentInstance.username;
  fixture.detectChanges();

  const input = fixture.nativeElement.querySelector(
    '#blur-username',
  ) as HTMLInputElement;

  input.value = 'minh';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  fixture.detectChanges();

  // Giá trị gõ đang chờ blur, chưa commit vào FormControl.
  expect(control.value).toBe('');
  expect(control.invalid).toBeTrue();
  expect(control.pristine).toBeTrue();
  httpMock.expectNone(req =>
    req.url === '/api/users/availability',
  );

  input.dispatchEvent(new Event('blur'));
  fixture.detectChanges();

  expect(control.value).toBe('minh');
  expect(control.dirty).toBeTrue();
  expect(control.pending).toBeTrue();

  const request = httpMock.expectOne(req =>
    req.url === '/api/users/availability' &&
    req.params.get('username') === 'minh',
  );

  request.flush({ available: true });
  tick();

  expect(control.valid).toBeTrue();

  fixture.destroy();
  httpMock.verify();
}));
```

Test này tự tạo host **có `updateOn: 'blur'`**, tách biệt với `ProfileFormComponent` ở mục 7 vốn dùng mặc định `'change'`. Hai assertion `control.value === ''` trước blur và `control.value === 'minh'` sau blur chứng minh **thời điểm commit từ UI**, thay vì chỉ kiểm tra rằng HTTP cuối cùng thành công.

### 14.3. `setValue` bằng mã không bị trì hoãn như input UI

`updateOn` điều khiển pipeline cập nhật từ tương tác form. Một lời gọi `control.setValue('minh')` bằng code vẫn thực hiện cập nhật/validation theo API mà không phải đợi blur DOM. Vì vậy test kiểm tra `updateOn: 'blur'` bằng `setValue` sẽ dễ cho kết luận sai.

## 15. Reset và async validator là hai lifecycle giao nhau

Khi người dùng bấm Reset, ba việc có thể xảy ra gần nhau:

1. Control thay giá trị từ `'minh'` về `''`.
2. Async validator của `'minh'` không còn phù hợp và subscription cũ cần được dừng.
3. Form tính validation cho giá trị mới, ví dụ required → `INVALID`, đồng thời interaction flags về pristine/untouched.

```text
t0  input minh    -> VALID sync -> PENDING -> HTTP A pending
t1  reset()       -> value=''     -> cancel HTTP A
                  -> required     -> INVALID
                  -> pristine=true, untouched=true
t2  A hoàn tất ở backend (có thể)
                  -> không được cập nhật validator của value=''
```

Nếu defaultValue sau reset là một tên hợp lệ như `'An'`, reset **có thể mở một async validation mới** và state sau reset trở thành `PENDING` cho giá trị `'An'`. Do đó không có quy tắc “mọi reset đều đưa status về VALID/INVALID ngay”. Kết quả phụ thuộc giá trị và validators.

### 15.1. `reset` không tự hủy HTTP save

Một request lưu dữ liệu do submit là luồng khác với async validator. Form reset có thể ngắt validation cũ khi update value, nhưng **không tự ngắt mọi subscription save HTTP do component tạo**.

Nếu người dùng đã bấm Lưu, sau đó reset trong lúc HTTP save còn pending:

- Backend có thể đã nhận request và tiếp tục xử lý.
- Component phải có chính sách chấp nhận kết quả của submission cũ hay không.
- Tránh một callback save cũ gọi `form.reset(...)` và ghi đè dữ liệu người dùng vừa nhập mới.
- Dùng request ID, snapshot submitted hoặc `switchMap`/`exhaustMap`/`concatMap` theo semantics của lệnh save.

Với thanh toán hoặc thao tác ghi quan trọng, **không** coi `switchMap` unsubscribe là rollback server.

## 16. Kết hợp Signals, `valueChanges` và kiểm thử đồng bộ hóa

`FormControl.valueChanges` và `statusChanges` là Observable. Nếu template Signals cần đọc các trạng thái đó, Angular cung cấp `toSignal`:

```ts
import { Component, computed, inject } from '@angular/core';
import { FormControl, Validators } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-status-panel',
  standalone: true,
  template: `
    <p>Status: {{ status() }}</p>
    <p>Có thể gửi: {{ canSubmit() }}</p>
  `,
})
export class StatusPanelComponent {
  readonly username = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required],
  });

  readonly status = toSignal(this.username.statusChanges, {
    initialValue: this.username.status,
  });

  readonly canSubmit = computed(() =>
    this.status() === 'VALID',
  );
}
```

Vì `statusChanges` **không tự replay** status đầu tiên khi subscribe, `initialValue` lấy trạng thái hiện tại. `toSignal` subscribe ngay khi được tạo trong injection context và mặc định cleanup khi component bị hủy.

### 16.1. Một giới hạn khi dùng `emitEvent: false`

```ts
this.username.reset('', { emitEvent: false });
```

Control thực sự reset, nhưng `statusChanges` không phát thông báo cho thao tác này. Signal `status` có thể còn giữ snapshot cũ. Vì vậy khi dùng `toSignal` cho form state, hãy **không tắt event vô cớ**; hoặc thiết kế một đường cập nhật chủ động đảm bảo view đọc trạng thái đúng.

### 16.2. Signal dùng cho interaction UI ngoài form

Các state như `attempted`, `savePhase`, `dialogOpen` rất phù hợp với Signal:

```ts
type SavePhase = 'idle' | 'saving' | 'saved' | 'error';

readonly attempted = signal(false);
readonly savePhase = signal<SavePhase>('idle');
```

Đừng trộn `form.pending` và `savePhase === 'saving'`. Một form đã VALID có thể đang lưu và phải chặn submit lần hai; ngược lại form đang PENDING có thể chưa từng gửi request lưu nào.

### 16.3. NgRx không cần quản lý từng cờ `touched/dirty`

Khi hồ sơ cần chia sẻ giữa nhiều màn hình, NgRx có thể quản lý dữ liệu đã lưu, trạng thái server và action `saveRequested/saveSucceeded/saveFailed`. Thông thường `FormGroup` vẫn giữ metadata local như touched, pristine, pending và validation errors.

Nếu reducer cập nhật dữ liệu server sau save, component cần xác định **khi nào hydrate form**, **khi nào markAsPristine** và **không ghi đè draft mới**. NgRx Store không tự giải quyết một async validator đang PENDING trong component.

## 17. Kiểm thử hoàn chỉnh quy tắc submit và reset của UI

Một test tốt nên kiểm tra **cả state và side effect được phép**.

### 17.1. Guard submit là hợp đồng trạng thái, không chỉ nút disabled

| Trạng thái form | `form.invalid` | `form.valid` | Có phát command save? |
| --- | --- | --- | --- |
| `INVALID` | true | false | **Không** |
| `PENDING` | false | false | **Không** |
| `DISABLED` | false | false | **Không** |
| `VALID` và `saving=false` | false | true | **Có**, nếu người dùng submit |
| `VALID` nhưng `saving=true` | false | true | **Không**, chặn trùng |

Nếu test chỉ nhấn một button đang disabled, một bug trong handler `submit()` có thể không được phát hiện. Cần thêm test **gọi handler trực tiếp** hoặc phát event submit theo ngữ cảnh thích hợp để chứng minh guard nằm trong logic xử lý.

### 17.2. Tách điều kiện hiển thị lỗi và điều kiện cho phép lưu

`INVALID` từ required có thể xuất hiện khi form vừa mở nhưng không nhất thiết phải hiện thông báo đỏ ngay. Đây là vấn đề UX dựa vào touched/submitted, không làm form trở nên VALID.

Ngược lại, user có thể chưa blur, nhưng sau submit `markAllAsTouched()` khiến error xuất hiện. Test nên kiểm tra:

- Form vẫn `INVALID` ngay lúc mở.
- Lỗi có thể được ẩn khi `attempted=false` và control `untouched`.
- Sau submit, touched true và thông báo required hiện.
- Reset đưa attempted=false và untouched=true, khiến thông báo ẩn dù status vẫn INVALID.

### 17.3. Reset không phải lệnh lưu

Không phát `saveRequested` từ `resetDraft()`. Reset là thay đổi draft cục bộ; backend không tự biết có thay đổi cho tới khi có một command có chủ đích. Nếu yêu cầu “Reset về giá trị đã lưu gần nhất”, phải giữ baseline thật từ backend, không dùng mặc định hard-coded trừ khi baseline chính là giá trị đó.

## 18. Các lỗi thiết kế và kiểm thử thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chặn submit bằng `form.invalid` thay vì `!form.valid` | `PENDING` và `DISABLED` có thể lọt qua. | Chỉ chấp nhận `status === 'VALID'`. |
| Coi `PENDING` là “đang lưu” | Trộn validation và HTTP save. | Tách `form.pending` khỏi `savePhase`. |
| Coi `!control.errors` là đã xác thực thành công | Async chưa trả lời có thể chưa có errors. | Kiểm tra status hợp lệ cuối cùng. |
| Async validator tự `subscribe()` nhưng không return stream | Angular không sở hữu và không hủy được request cũ. | Return `Observable<ValidationErrors|null>` hữu hạn. |
| Async validator trả Observable không complete | Control có thể kẹt pending. | Chọn một kết quả rồi hoàn tất. |
| Map HTTP error thành `null` mà không có chính sách | Mất khả năng xác minh nhưng form bị coi VALID. | Error code validation hoặc policy offline rõ. |
| Dùng `setValue` trong test và assert control trở thành dirty | Programmatic update không tự đánh dấu dirty. | Dispatch DOM `input` hoặc `markAsDirty` khi đó là chủ đích. |
| Coi touched và dirty như một cờ | Blur bị nhầm với thay giá trị. | Test riêng hai trục interaction. |
| Chỉ assert `reset` đổi value | Có thể bỏ sót touched/dirty/status/request cũ. | Assert giá trị, flags, status, cancellation. |
| Mong reset always VALID | Giá trị default có thể vi phạm required. | Assert theo validators/default thực tế. |
| Mong `reset(value)` luôn đổi baseline mặc định | Lần reset sau có thể trở về defaultValue ban đầu. | Quản lý snapshot đã lưu riêng. |
| Dùng `markAsPristine` để hoàn tác nội dung | Value không đổi. | Dùng `reset(snapshot)` khi muốn hoàn tác. |
| Dùng `emitEvent:false` mà UI đọc `toSignal(valueChanges)` | Form đổi nhưng Signal projection im lặng. | Phát event bình thường hoặc đồng bộ có chủ đích. |
| Dùng `updateOn:'blur'` nhưng test chỉ gọi `setValue` | Không kiểm tra thời điểm validation theo UI. | Test DOM input/blur trên host đúng cấu hình. |
| Quên flush request pending trong HTTP test | Test còn request đang chờ hoặc teardown sai. | `expectOne`, `flush/error` và `verify`. |
| Flush request đã bị cancel để mô phỏng race | Không phản ánh subscription còn sống. | Assert `cancelled` hoặc dùng pipeline giữ nhiều request active để test ordering. |
| Chỉ test form status, không test submit command | Handler vẫn có thể gửi khi pending. | Subscribe output/spy save API và assert 0 lần. |
| Reset trong lúc save HTTP mà quên request identity | Callback save cũ có thể ghi đè form mới. | Snapshot/request ID và policy rõ theo nghiệp vụ. |
| Đưa toàn bộ metadata touched/pristine vào global NgRx Store | Khó đồng bộ, sai phạm vi. | Giữ state tương tác trong FormGroup tại view. |
| Coi validation client là kiểm tra bảo mật | Backend vẫn có thể nhận payload giả/sai quyền. | Luôn validate và authorize phía server. |

## 19. Bài thực hành: form đăng ký có kiểm tra tên bất đồng bộ

Một màn hình đăng ký tài khoản có:

- `username`: mặc định rỗng, bắt buộc, ít nhất **3 ký tự**, async validator gọi `GET /api/users/availability?username=...`.
- `displayName`: mặc định `'Khách'`, bắt buộc.
- Nút **Lưu** chỉ hoạt động khi form `VALID` và không có request save đang chạy.
- Nút **Đặt lại** trả các field về mặc định, làm sạch pristine/touched và ẩn thông báo lỗi chưa được người dùng xác nhận.
- Async validator dùng kết quả `available: true/false`, còn HTTP lỗi 503 tạo `availabilityCheckFailed`.

### 19.1. Timeline cố định

| Mốc logic | Tác động | State mong đợi |
| --- | --- | --- |
| `t0` | Mở form, username `''` | `INVALID` do required, nhưng `pristine=true` và `untouched=true`. |
| `t1` | Người dùng nhập `'mi'` | `INVALID` do minlength, dirty, chưa gọi HTTP. |
| `t2` | Người dùng nhập `'minh'` | `PENDING`, HTTP A đang chờ. |
| `t3` | User bấm Lưu khi A chưa trả | **Không** phát save command. |
| `t4` | User đổi thành `'minh2'` | HTTP A bị hủy; HTTP B bắt đầu, form vẫn `PENDING`. |
| `t5` | HTTP B trả `{available:false}` | `INVALID`, có `usernameTaken`. |
| `t6` | User đổi thành `'minh3'` | HTTP C bắt đầu, `PENDING`. |
| `t7` | HTTP C trả `{available:true}` | `VALID` nếu displayName vẫn hợp lệ. |
| `t8` | User bấm Lưu | Có **một** save command với `username='minh3'`. |
| `t9` | User nhập `'minh4'` rồi bấm Reset khi HTTP D đang chờ | HTTP D bị hủy; username rỗng, form `INVALID`, pristine/untouched. |

Các mốc là các bước kiểm thử có thứ tự **do test điều khiển**. Không cần thời gian thực; HTTP response chỉ xảy ra khi `flush`. Ví dụ dùng validator không có debounce.

### 19.2. Nhiệm vụ

1. Định nghĩa typed `FormGroup` với `nonNullable`, `Validators.required`, `Validators.minLength(3)` và async validator trả Observable hữu hạn.
2. Dùng `HttpTestingController` assert `t1` không phát HTTP, `t2` có đúng request A và form `PENDING`.
3. Khi submit ở `t3`, chứng minh không có save command bằng output subscription/spy, không chỉ nhìn button disabled.
4. Đổi username ở `t4`, assert `requestA.cancelled === true` và có đúng request B.
5. Flush B `available:false`, assert `INVALID` và `usernameTaken`; flush C `available:true`, assert `VALID`.
6. Test submit hợp lệ ở `t8` tạo đúng một payload. Nếu đang saving, chứng minh một lần submit tiếp theo bị chặn.
7. Tại `t9`, dùng `resetDraft()` và assert các field về mặc định, `pristine/untouched=true`, `attempted=false`, request D bị cancel, status lại `INVALID` do required.
8. Thử riêng `new FormControl('An')` và `new FormControl('An', {nonNullable:true})` để so sánh `reset()`.
9. Tạo một control `updateOn:'blur'` trong host riêng. Gửi DOM input trước, blur sau; chỉ assert HTTP bắt đầu sau blur.
10. Nối `statusChanges` với `toSignal` và thử `reset({emitEvent:false})`; giải thích vì sao việc đọc Signal projection có thể lệch trạng thái form thật.

### 19.3. Gợi ý tự đối chiếu

- `t0`: required lỗi ngay, chưa có tương tác. Form có thể `INVALID` nhưng thông báo được ẩn cho tới blur/submit.
- `t1`: `minlength` là lỗi đồng bộ, không cần gọi backend.
- `t2`: cả `valid` và `invalid` đều false vì status `PENDING`. Bảo vệ `!form.valid` chặn submit.
- `t4`: request A bị unsubscribe khi validator của giá trị mới thay thế; không flush A sau cancellation.
- `t5`: API thành công về HTTP nhưng kết quả `available:false` vẫn tạo lỗi validation.
- `t7`: `available:true` trả `null` từ async validator; form có thể `VALID`.
- `t8`: submit hợp lệ phát payload hiện hành; không tự coi đó là backend đã lưu.
- `t9`: reset về username rỗng nên `INVALID`, nhưng `pristine/untouched` được phục hồi. HTTP D không còn hợp lệ.
- `markAsPristine` chỉ thay cờ, **không** biến giá trị mới thành mặc định và không hoàn tác nội dung.
- Tắt `emitEvent` có thể khiến consumers qua `statusChanges`/`valueChanges` không được thông báo, dù control đã đổi.

## 20. Checklist trước khi chấp nhận test Reactive Forms

- [ ] Đã phân biệt `VALID`, `INVALID`, `PENDING` và `DISABLED`, không dùng `!invalid` thay cho `valid`.
- [ ] Đồng bộ và bất đồng bộ validator có trách nhiệm riêng; sync invalid không phát HTTP dư.
- [ ] Async validator return Observable/Promise hợp lệ và có kết quả kết thúc.
- [ ] Network failure tạo trạng thái có ý nghĩa, không im lặng coi là valid nếu nghiệp vụ không cho phép.
- [ ] Test pending **trước flush**, rồi assert valid/invalid **sau flush**.
- [ ] Khi giá trị đổi, request validator cũ bị cancel hoặc bị loại khỏi state hợp lệ.
- [ ] Reset trong lúc pending không để kết quả cũ gắn lên giá trị mới.
- [ ] Pristine/dirty được kiểm thử riêng với touched/untouched.
- [ ] Có test DOM `input`/`blur` để kiểm tra hành vi từ tương tác thật, không chỉ `setValue`.
- [ ] Reset kiểm tra đủ giá trị, defaultValue/nullability, cờ interaction và status.
- [ ] Không nhầm `markAsPristine` với hoàn tác nội dung hay lưu backend.
- [ ] `emitEvent:false` và `onlySelf` có chủ đích, consumers qua stream được kiểm tra.
- [ ] `updateOn:'blur'/'submit'` được test bằng UI events và host đúng cấu hình.
- [ ] Guard submit nằm cả trong handler, không chỉ ở thuộc tính `disabled`.
- [ ] Trạng thái đang save riêng với `form.pending` do validation.
- [ ] `HttpTestingController.verify()` và việc flush/cancel request được thực hiện đúng scope.
- [ ] Với Signals/NgRx, không tạo hai nguồn writable cùng sở hữu dữ liệu form.
- [ ] Backend vẫn validate và authorize dữ liệu khi nhận submit.

**Ghi nhớ:** Một Reactive Form có thể **INVALID nhưng pristine**, hoặc **PENDING mà cả valid và invalid đều false**. `reset()` đặt lại giá trị và interaction flags, rồi tính lại validation — không hứa làm form VALID; `markAsPristine()` chỉ thay cờ. Async validator phải trả một luồng có thể được Angular quản lý, để request lỗi thời được unsubscribe khi nhập mới hoặc reset. Hãy kiểm thử cả **status**, **pristine/touched**, **số HTTP**, **cancellation** và **submit command**; chỉ như vậy mới xác nhận biểu mẫu phản ứng hoạt động đúng trong các tình huống bất đồng bộ thực tế.
