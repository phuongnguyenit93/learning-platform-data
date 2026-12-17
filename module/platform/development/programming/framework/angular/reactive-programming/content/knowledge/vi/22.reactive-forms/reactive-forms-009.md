# Chuyển trạng thái form sang view model hoặc Signal khi phù hợp

> **Chương:** Biểu mẫu phản ứng  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Angular Reactive Forms có hệ thống trạng thái riêng: `FormControl`/`FormGroup` lưu giá trị, chạy validators, biết control nào `dirty`, `touched`, `valid`, `pending` hoặc `disabled`. Trong khi đó, Angular Signals và RxJS giúp tạo **dữ liệu hiển thị** và phối hợp các sự kiện bất đồng bộ. Khi kết hợp các cơ chế này, câu hỏi thiết kế không phải “có thể chuyển form thành Signal không?”, mà là:

> **“Template cần đọc những thông tin gì, ai là nguồn sự thật của từng thông tin, và thay đổi nào phải làm ViewModel cập nhật?”**

Nếu chỉ có một form nhỏ, template có thể đọc trực tiếp `form.controls.name.invalid` và dùng `[formControl]` mà không cần thêm Signal. Nhưng với màn hình có lỗi theo từng field, trạng thái validation bất đồng bộ, nút Lưu có điều kiện, bản xem trước và thông báo server, một **Form ViewModel** có kiểu giúp tách presentation khỏi nhiều điều kiện lặp lại trong HTML. Khi ứng dụng đã dùng Signals cho trạng thái khác, có thể chuyển **dòng sự kiện của form** thành **một Signal snapshot** và tiếp tục dẫn xuất với `computed`.

Bài này không chủ trương biến mọi `FormControl` thành một writable Signal thứ hai. Cách an toàn thường là **giữ Reactive Forms làm owner của form state**, rồi ánh xạ trạng thái cần hiển thị thành ViewModel hoặc Signal **chỉ đọc**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `value`, `status`, `valid/invalid/pending/disabled`, `dirty/pristine`, `touched/untouched` của Reactive Forms.
2. Hiểu khi nào `valueChanges`, `statusChanges` hoặc `AbstractControl.events` là nguồn cập nhật phù hợp.
3. Thiết kế hàm thuần biến một snapshot của form cùng trạng thái submit thành ViewModel có kiểu.
4. Chọn giữa đọc trực tiếp form, `AsyncPipe` với `vm$` và `toSignal` + `computed` mà không tạo subscription dư thừa.
5. Phân biệt `PENDING` từ async validator với `saving` từ HTTP submit; xử lý lỗi validation và lỗi server khác nhau.
6. Tránh hai chiều đồng bộ FormControl–Signal vô hạn, giá trị stale do `emitEvent:false` và lấy sai dữ liệu từ disabled controls.
7. Quản lý payload snapshot, lỗi, request trùng, lifecycle, cancellation và khả năng tiếp tục chỉnh sửa khi đang lưu.
8. Kiểm thử chính sách ViewModel và các chuyển trạng thái bằng unit test, Angular TestBed, HTTP testing và RxJS TestScheduler.

## 1. Reactive Forms đã có state: đừng tạo bản sao không cần thiết

Ví dụ:

~~~ts
import { FormControl, FormGroup, Validators } from '@angular/forms';

const form = new FormGroup({
  displayName: new FormControl('', {
    nonNullable: true,
    validators: [
      Validators.required,
      Validators.minLength(3)
    ]
  }),
  email: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.email]
  })
});
~~~

`form` là **nguồn sự thật cho giá trị form và trạng thái validation**. Ta có thể đọc:

~~~ts
const name = form.controls.displayName.value;
const status = form.status;                 // VALID / INVALID / PENDING / DISABLED
const valid = form.valid;                   // boolean
const invalid = form.invalid;               // boolean
const pending = form.pending;               // boolean
const disabled = form.disabled;             // boolean
const dirty = form.dirty;                   // boolean
const touched = form.touched;               // boolean
const errors = form.controls.email.errors; // ValidationErrors | null
~~~

**Đừng tự tạo thêm:**

~~~ts
// Anti-pattern: mỗi lần form đổi phải tự đồng bộ nhiều bản sao.
readonly name = signal('');
readonly email = signal('');
readonly formIsValid = signal(false);
readonly emailError = signal<string | null>(null);
~~~

Nếu cả `FormControl` lẫn những Signals trên đều được phép ghi, rất dễ xảy ra trường hợp:

- `FormControl.value` đã đổi nhưng `name()` vẫn cũ.
- Async validator chuyển status từ `PENDING` sang `INVALID` nhưng `formIsValid()` chưa cập nhật.
- `markAsTouched()` làm template cần hiển thị lỗi nhưng Signal `emailError()` không đổi.
- `reset()` reset form mà quên reset Signals phụ.

Nếu cần Signal cho việc dẫn xuất, hãy tạo **một chiều**: `FormGroup → sự kiện → snapshot → Signal/ViewModel`. Chỉ dùng hai chiều khi có một hợp đồng đồng bộ rõ ràng và cơ chế chống vòng lặp.

### 1.1. Các trục trạng thái độc lập của Reactive Forms

| Trục | Giá trị/thuộc tính | Ý nghĩa |
| --- | --- | --- |
| **Value** | `control.value` | Dữ liệu form hiện có |
| **Validity** | `VALID`, `INVALID` | Validators hiện tại chấp nhận hay từ chối |
| **Validation pending** | `PENDING` | Có quá trình xác thực bất đồng bộ chưa hoàn tất |
| **Disabled** | `DISABLED` | Control được loại khỏi một số phép tổng hợp/validation |
| **Interaction** | `pristine/dirty` | Người dùng đã làm thay đổi giá trị qua UI hay chưa, theo semantics Angular |
| **Focus interaction** | `untouched/touched` | Control đã được đánh dấu là touched hay chưa, thường sau blur |
| **Submitted** | `FormGroupDirective.submitted` hoặc state thử submit riêng | Một lần submit đã được yêu cầu; khác với validation result |
| **Remote submit** | `idle/saving/saved/error/unknown` do feature định nghĩa | Server đã xử lý thao tác đến đâu |

Một form có thể vừa `dirty` vừa `valid`; một control có thể `touched` nhưng `pristine`. Không suy rằng `touched` nghĩa “đã sửa giá trị”, hoặc `invalid` nghĩa “đã cố submit”.

### 1.2. `pending` không phải “đang gửi form”

~~~ts
const email = new FormControl('', {
  nonNullable: true,
  asyncValidators: [emailAvailabilityValidator]
});
~~~

Khi async validator chạy, control có thể ở status `PENDING`. Đó là **kiểm tra hợp lệ**, không phải một HTTP POST lưu hồ sơ. Khi validator hoàn thành, status có thể thành `VALID` hoặc `INVALID`, nhưng backend vẫn chưa nhận một lệnh Lưu nào.

Ngược lại, một form đã `VALID` có thể đang ở `saving` vì người dùng nhấn Lưu. Hai trạng thái này phải được mô hình hóa **riêng**.

### 1.3. Quan hệ giữa value, validity và thao tác người dùng

~~~mermaid
flowchart LR
    U["Người dùng sửa / blur / submit"] --> F["FormGroup / FormControl"]
    F --> E["value / status / touched / dirty events"]
    E --> S["Snapshot của form"]
    S --> V["ViewModel chỉ đọc"]
    V --> T["Template"]
    U --> I["Submit intent"]
    I --> A["API / command pipeline"]
    A --> R["Remote submit state"]
    R --> V
~~~

Không có mũi tên từ ViewModel ngược về `FormControl` trong sơ đồ. ViewModel **được dẫn xuất** từ form, chứ không phải một source of truth thứ hai để cập nhật vòng về form.

## 2. Khi nào giữ template đọc form trực tiếp?

Với một form nhỏ:

~~~html
<form [formGroup]="form" (ngSubmit)="submit()">
  <label for="email">Email</label>
  <input id="email" type="email" formControlName="email" />

  @if (form.controls.email.touched &&
       form.controls.email.hasError('required')) {
    <p role="alert">Vui lòng nhập email.</p>
  }

  <button type="submit" [disabled]="form.invalid || form.pending">
    Lưu
  </button>
</form>
~~~

Đây không phải anti-pattern chỉ vì template đọc thuộc tính của Reactive Forms. Nếu có một hoặc hai field, quy tắc hiển thị ngắn, không có nhiều điều kiện lặp lại, cách này **đơn giản và dễ kiểm tra**.

Tuy nhiên, khi một trang có:

- Nhiều field và lỗi ưu tiên theo từng validator.
- Trạng thái `PENDING` của một hoặc nhiều async validators.
- Điều kiện nút submit còn phụ thuộc bản ghi đang lưu, quyền, form dirty, server error.
- Bản xem trước cần formatter/mapper.
- Nhiều thành phần con dùng chung số lỗi, nhãn nút, cảnh báo dữ liệu chưa lưu.

thì việc lặp các biểu thức `form.controls.x.touched && ...` trong nhiều vị trí tăng chi phí bảo trì. Khi ấy, **Form ViewModel** là ranh giới phù hợp.

### 2.1. ViewModel giải quyết một vấn đề cụ thể

Thay vì buộc template tự suy luận:

~~~html
<!-- Dễ lặp và khó thay đổi chính sách hiển thị lỗi. -->
@if ((form.controls.email.dirty || form.controls.email.touched ||
      attemptedSubmit()) && form.controls.email.hasError('email')) {
  <p>Định dạng email không hợp lệ.</p>
}
~~~

template có thể chỉ cần:

~~~html
@if (vm().emailError; as message) {
  <p role="alert">{{ message }}</p>
}
~~~

Quy tắc “khi nào hiển thị lỗi” được kiểm thử trong một mapper/computed và tái sử dụng thống nhất. Đổi chính sách từ “sau blur” sang “sau tương tác hoặc thử submit” không buộc tìm mọi biểu thức HTML.

### 2.2. Không thay thế FormControl bằng Signal chỉ để làm đẹp cú pháp

Nếu đang dùng `formControlName`, `Validators`, `FormArray`, async validators và `ngSubmit`, Reactive Forms vốn đã sở hữu các hành vi ấy. Một Signal snapshot hỗ trợ **đọc trạng thái** không có nghĩa nên dùng nó để tự triển khai lại parser, validation, dirty/touched, reset hoặc disabled state.

Mục tiêu là **tách phần presentation**, không tạo một mini framework biểu mẫu thứ hai.

## 3. Các nguồn sự kiện của form: `valueChanges`, `statusChanges` và `events`

Một ViewModel chỉ đúng khi nó biết **khi nào phải lấy snapshot mới**. Angular có các Observable phát thông báo từ form:

### 3.1. `valueChanges`

~~~ts
const value$ = form.valueChanges;
~~~

Phát khi giá trị form thay đổi theo cơ chế Angular (bao gồm một số thao tác enable/disable có phát event). Nó **không tự phát giá trị ban đầu khi mới subscribe**, nên thường cần `startWith(form.value)` nếu view cần state ngay lập tức.

Một lỗi phổ biến:

~~~ts
const value = toSignal(form.valueChanges);
// Trước emission đầu tiên: Signal có thể là undefined.
~~~

Với form có nhiều field, type của `form.value` có thể là **Partial** bởi disabled controls được loại khỏi value aggregate. Đừng mặc định form.value luôn có đủ mọi key không-null dù từng control dùng `nonNullable`.

### 3.2. `statusChanges`

~~~ts
const status$ = form.statusChanges;
~~~

Phát khi status validation thay đổi. Điều này đặc biệt quan trọng với async validator: `PENDING → VALID/INVALID` có thể xảy ra **sau** lúc người dùng dừng gõ và không có một `valueChanges` mới.

**Nếu ViewModel chỉ dựa vào `valueChanges` để chụp `form.valid`**, nút submit có thể stale khi validator bất đồng bộ hoàn thành.

### 3.3. Kết hợp value và status: vừa đủ cho một số form

~~~ts
import { combineLatest, map, startWith } from 'rxjs';

const baseState$ = combineLatest([
  form.valueChanges.pipe(startWith(form.value)),
  form.statusChanges.pipe(startWith(form.status))
]).pipe(
  map(([value, status]) => ({
    value,
    status,
    canSubmit: status === 'VALID'
  }))
);
~~~

Mẫu này đủ khi UI chỉ quan tâm đến **value và status**. Tuy nhiên, nếu UI còn dựa trên `touched/dirty/pristine`, chỉ ghép `valueChanges/statusChanges` có thể không quan sát hết mọi chuyển trạng thái, ví dụ gọi `markAsTouched()` khi giá trị không đổi.

### 3.4. `AbstractControl.events`: nguồn thống nhất cho các thay đổi trạng thái control

Các phiên bản Angular Reactive Forms hiện đại cung cấp `AbstractControl.events`: Observable thông báo về thay đổi **giá trị, status, pristine/touched** và các loại event liên quan. Có thể dùng nó như trigger để lấy một snapshot trạng thái đang cần hiển thị.

~~~ts
import { FormControl, FormGroup } from '@angular/forms';
import { map, startWith } from 'rxjs';

const profileForm = new FormGroup({
  displayName: new FormControl('', { nonNullable: true }),
  email: new FormControl('', { nonNullable: true })
});

function readFormSnapshot(form: typeof profileForm) {
  return {
    value: form.getRawValue(),
    status: form.status,
    dirty: form.dirty,
    touched: form.touched,
    pending: form.pending,
    disabled: form.disabled
  };
}

const snapshot$ = profileForm.events.pipe(
  startWith(null),
  map(() => readFormSnapshot(profileForm))
);
~~~

`startWith(null)` tạo trigger để đọc **trạng thái hiện có ngay khi subscribe**, kể cả khi form chưa phát event. `map` không phụ thuộc việc phân tích chi tiết loại event; nó chỉ đọc trạng thái từ đúng owner `profileForm`.

**Giới hạn quan trọng:** gọi `markAsTouched({emitEvent: false})`, `setValue(..., {emitEvent:false})` hoặc thao tác khác cố ý tắt events có thể làm snapshot **không cập nhật**. Nếu đã chọn projection dựa trên `form.events`, phải dùng `emitEvent:false` rất có chủ đích và chủ động phát một trigger khác nếu thực sự cần.

### 3.5. Timing của sự kiện con và aggregate ở FormGroup

Angular có quy tắc cập nhật theo tầng control. Với **sự kiện giá trị** của một child, callback trên child `valueChanges` có thể chạy **trước khi parent FormGroup cập nhật aggregate value**. Vì thế:

~~~ts
form.controls.email.valueChanges.subscribe(() => {
  // Có thể vẫn đọc được aggregate form.value ở phiên bản cũ
  // trong callback của child.
  console.log(form.value);
});
~~~

Nếu cần snapshot tổng thể, hãy **subscribe ở mức FormGroup** thích hợp hoặc thiết kế pipeline tránh đọc parent aggregate quá sớm từ event của child. Với các event không phải value, quy tắc thời điểm có thể khác; đọc tài liệu API của phiên bản Angular đang dùng và kiểm thử cho các transition quan trọng.

### 3.6. `updateOn` thay đổi thời điểm commit giá trị

~~~ts
const username = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required],
  updateOn: 'blur'
});
~~~

Với `updateOn:'blur'`, Angular có thể chờ blur trước khi cập nhật value/validation theo cấu hình. `updateOn:'submit'` lại chờ submit của form directive cho một số cập nhật. ViewModel phải phản ánh **state của FormControl tại thời điểm đó**, không suy rằng mỗi DOM `input` đã cập nhật `valueChanges`.

Nếu UX muốn hiển thị chuỗi đang gõ *trước blur* trong một live preview, cần thiết kế nguồn input và policy riêng; không lén đồng bộ Signal thứ hai rồi quên nguồn sự thật là FormControl.

## 4. Thiết kế snapshot thuần: tách dữ liệu form khỏi cách trình bày

Để test ViewModel mà không cần khởi tạo toàn bộ component, trước hết ta định nghĩa **một dữ liệu đầu vào thuần**. Một hàm nhỏ sẽ đọc Reactive Forms và chuyển thành snapshot, sau đó một hàm khác nhận snapshot cùng submit state rồi quyết định thông báo/nút hiển thị.

### 4.1. Kiểu form và field snapshot

~~~ts
import {
  FormControl,
  FormControlStatus,
  FormGroup,
  Validators
} from '@angular/forms';

type ProfileForm = FormGroup<{
  displayName: FormControl<string>;
  email: FormControl<string>;
}>;

interface FieldSnapshot {
  value: string;
  dirty: boolean;
  touched: boolean;
  pending: boolean;
  requiredError: boolean;
  minLengthError: boolean;
  emailError: boolean;
}

interface ProfileFormSnapshot {
  value: {
    displayName: string;
    email: string;
  };
  status: FormControlStatus;
  dirty: boolean;
  touched: boolean;
  name: FieldSnapshot;
  email: FieldSnapshot;
}

function createProfileForm(): ProfileForm {
  return new FormGroup({
    displayName: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.minLength(3)
      ]
    }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.email
      ]
    })
  });
}
~~~

`FormControlStatus` biểu diễn các trạng thái Angular dùng cho validation. `FieldSnapshot` cố ý chứa những thông tin UI **thực sự cần**; không phải serialize toàn bộ object `AbstractControl`, subscriptions, validators hoặc parent references.

### 4.2. Hàm đọc snapshot từ Reactive Forms

~~~ts
import { AbstractControl } from '@angular/forms';

function readFieldSnapshot(
  control: AbstractControl<string>
): FieldSnapshot {
  return {
    value: control.value,
    dirty: control.dirty,
    touched: control.touched,
    pending: control.pending,
    requiredError: control.hasError('required'),
    minLengthError: control.hasError('minlength'),
    emailError: control.hasError('email')
  };
}

function readProfileForm(
  form: ProfileForm
): ProfileFormSnapshot {
  return {
    value: form.getRawValue(),
    status: form.status,
    dirty: form.dirty,
    touched: form.touched,
    name: readFieldSnapshot(form.controls.displayName),
    email: readFieldSnapshot(form.controls.email)
  };
}
~~~

Hàm này **chỉ đọc**, không gọi `setValue`, `markAsTouched`, `updateValueAndValidity` hoặc HTTP. Nó là một adapter đơn giản từ Angular Forms state sang object thuần.

**Lý do dùng `getRawValue()` trong ví dụ:** snapshot lấy được đầy đủ hai field của form và có type rõ. Nhưng `getRawValue()` **bao gồm cả disabled controls**. Một command ghi dữ liệu phải chọn những trường được phép gửi theo hợp đồng API, không tự mặc định gửi toàn bộ raw value nếu có dữ liệu chỉ đọc/nhạy cảm.

### 4.3. Mô hình trạng thái gửi dữ liệu tách khỏi validation

~~~ts
type SubmitState =
  | { kind: 'idle' }
  | { kind: 'saving'; submitted: ProfileFormSnapshot['value'] }
  | {
      kind: 'saved';
      submitted: ProfileFormSnapshot['value'];
      revision: number;
    }
  | { kind: 'rejected'; message: string }
  | { kind: 'unknown'; submitted: ProfileFormSnapshot['value'] };
~~~

Ở đây `rejected` chỉ dùng khi backend **xác nhận request chưa được chấp nhận**, chẳng hạn hợp đồng cụ thể nói status 400 là lỗi validation trước khi ghi. `unknown` biểu diễn trường hợp client **không chắc server đã xử lý hay chưa**; ví dụ network timeout sau khi gửi một thao tác ghi.

`saving` là một trạng thái submit do command pipeline phát; nó **không phải** `FormControlStatus.PENDING`. Nếu form đang chạy async validator trong lúc remote state idle, form vẫn chưa sẵn sàng gửi. Nếu form VALID mà remote state saving, có lệnh ghi đang xử lý.

### 4.4. ViewModel có kiểu và có lý do tồn tại

~~~ts
interface ProfileFormVm {
  displayName: string;
  email: string;
  nameError: string | null;
  emailError: string | null;
  validationPending: boolean;
  canSubmit: boolean;
  submitLabel: string;
  submitMessage: string | null;
  submitTone: 'none' | 'info' | 'success' | 'error';
  hasChangesAfterSave: boolean;
}
~~~

ViewModel chứa những gì template cần: **text sẵn để hiển thị, điều kiện enable, nhãn nút và trạng thái notification**. Template không phải biết Angular dùng `hasError('minlength')` hay HTTP trả revision trong field nào.

### 4.5. Quy tắc hiển thị lỗi có thể kiểm thử thuần

~~~ts
function shouldShowFieldError(
  field: FieldSnapshot,
  attemptedSubmit: boolean
): boolean {
  return attemptedSubmit || field.touched || field.dirty;
}

function nameErrorMessage(
  field: FieldSnapshot,
  attemptedSubmit: boolean
): string | null {
  if (field.pending ||
      !shouldShowFieldError(field, attemptedSubmit)) {
    return null;
  }
  if (field.requiredError) return 'Vui lòng nhập tên hiển thị.';
  if (field.minLengthError) return 'Tên cần ít nhất 3 ký tự.';
  return null;
}

function emailErrorMessage(
  field: FieldSnapshot,
  attemptedSubmit: boolean
): string | null {
  if (field.pending ||
      !shouldShowFieldError(field, attemptedSubmit)) {
    return null;
  }
  if (field.requiredError) return 'Vui lòng nhập email.';
  if (field.emailError) return 'Email không đúng định dạng.';
  return null;
}
~~~

Việc ưu tiên `required` trước `minlength/email` được **định nghĩa một nơi**. Nếu chính sách UX muốn chỉ hiển thị lỗi sau blur, thay điều kiện bằng `attemptedSubmit || field.touched`; test của mapper phải phản ánh sự thay đổi đó.

### 4.6. Pure mapper tạo ViewModel

~~~ts
function toProfileVm(
  form: ProfileFormSnapshot,
  submit: SubmitState,
  attemptedSubmit: boolean
): ProfileFormVm {
  const saving = submit.kind === 'saving';
  const unknown = submit.kind === 'unknown';
  const validationPending = form.status === 'PENDING';
  const valid = form.status === 'VALID';
  const sameAsConfirmed =
    submit.kind === 'saved' &&
    submit.submitted.displayName === form.value.displayName &&
    submit.submitted.email === form.value.email;

  const hasChangesAfterSave =
    submit.kind === 'saved' && !sameAsConfirmed;

  let submitMessage: string | null = null;
  let submitTone: ProfileFormVm['submitTone'] = 'none';

  switch (submit.kind) {
    case 'saving':
      submitMessage = 'Đang lưu thay đổi...';
      submitTone = 'info';
      break;
    case 'saved':
      submitMessage = hasChangesAfterSave
        ? 'Đã lưu bản trước; bạn còn thay đổi mới.'
        : 'Đã lưu phiên bản ' + submit.revision + '.';
      submitTone = 'success';
      break;
    case 'rejected':
      submitMessage = submit.message;
      submitTone = 'error';
      break;
    case 'unknown':
      submitMessage =
        'Chưa xác minh được kết quả lưu. Hãy kiểm tra trước khi gửi lại.';
      submitTone = 'error';
      break;
  }

  return {
    displayName: form.value.displayName,
    email: form.value.email,
    nameError: nameErrorMessage(form.name, attemptedSubmit),
    emailError: emailErrorMessage(form.email, attemptedSubmit),
    validationPending,
    canSubmit:
      valid &&
      form.dirty &&
      !saving &&
      !unknown &&
      !sameAsConfirmed,
    submitLabel: saving ? 'Đang lưu...' : 'Lưu',
    submitMessage,
    submitTone,
    hasChangesAfterSave
  };
}
~~~

Chính sách ở ví dụ:

1. Chỉ cho gửi nếu form VALID và người dùng đã thay đổi form (`dirty`).
2. Không gửi khi validator PENDING, khi HTTP đang saving hoặc kết quả ghi trước chưa xác minh.
3. Sau success, nếu người dùng đã sửa tiếp thì ViewModel thông báo “còn thay đổi mới”.
4. Không gửi lại y nguyên một snapshot vừa được xác nhận.

Đây là **chính sách mẫu của feature**, không phải quy tắc cho mọi form. Một form tạo mới có thể cho submit ngay khi có giá trị hợp lệ, không yêu cầu dirty. Một hành động “Gửi lại email” có thể hợp lệ nhiều lần dù giá trị giống nhau. Đừng sao chép `form.dirty` vào mọi nút Lưu nếu nghiệp vụ không yêu cầu.

### 4.7. Vì sao mapper giúp kiểm thử tốt hơn?

Hàm `toProfileVm` chỉ phụ thuộc vào ba đầu vào thuần: snapshot form, submit state và attempted flag. Có thể kiểm thử:

- Form `PENDING` ⇒ nút submit bị chặn.
- Field INVALID nhưng chưa touched/dirty và chưa attempted ⇒ không hiển thị lỗi quá sớm.
- Sau attemptedSubmit, lỗi được hiển thị đúng ưu tiên.
- Server saving ⇒ nhãn “Đang lưu...” và disable submit.
- Server success cho snapshot A trong khi form hiện là B ⇒ có thay đổi mới chưa lưu.

Không cần dựng template, giả HTTP hay router cho các quy tắc này.

## 5. Chọn Observable ViewModel hoặc Signal: hai ranh giới đọc phù hợp

Có hai cách tiêu thụ dòng trạng thái form phổ biến. Không nên áp dụng cả hai cùng lúc cho cùng một nơi nếu không có nhu cầu thực sự.

### 5.1. Cách A: `vm$` và một `AsyncPipe` trong template

~~~ts
import { combineLatest, map, startWith } from 'rxjs';

// Các nguồn này được tạo một lần trong owner của form.
const snapshot$ = form.events.pipe(
  startWith(null),
  map(() => readProfileForm(form))
);

// submitState$ phát giá trị SubmitState và có initial emission.
// attemptedSubmit$ phát boolean với giá trị ban đầu false.
const vm$ = combineLatest([
  snapshot$,
  submitState$,
  attemptedSubmit$
]).pipe(
  map(([snapshot, submit, attempted]) =>
    toProfileVm(snapshot, submit, attempted)
  )
);
~~~

~~~html
@if (vm$ | async; as vm) {
  <p>{{ vm.submitLabel }}</p>
  @if (vm.emailError) {
    <p role="alert">{{ vm.emailError }}</p>
  }
}
~~~

Trong ví dụ, `vm$` được tạo một lần, và một `AsyncPipe` trong view sở hữu subscription. Đây là lựa chọn tốt khi component đã có nhiều Observable và template chỉ cần **một ranh giới đọc**.

**Lưu ý:** `submitState$` và `attemptedSubmit$` phải có emission khởi tạo. Có thể dùng `BehaviorSubject`, `startWith(initial)` hoặc nguồn phù hợp. Nếu một trong ba luồng chưa phát, `combineLatest` **chưa phát ViewModel**. Đừng cố sửa bằng một `[]` giả làm dữ liệu server thành công.

### 5.2. Cách B: `toSignal` một lần rồi `computed`

~~~ts
import { computed, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map, startWith } from 'rxjs';

// Những field này được đặt trong injection context của component.
readonly attemptedSubmit = signal(false);

readonly formSnapshot = toSignal(
  this.form.events.pipe(
    startWith(null),
    map(() => readProfileForm(this.form))
  ),
  { requireSync: true }
);

readonly vm = computed(() =>
  toProfileVm(
    this.formSnapshot(),
    this.submitState(),
    this.attemptedSubmit()
  )
);
~~~

Đây là **fragment ở bên trong class**; `submitState` là Signal khác thuộc cùng component/owner. `toSignal` được gọi **một lần khi tạo instance**, không nằm trong getter, template hay `computed`.

`requireSync: true` hợp lệ ở ví dụ vì `startWith(null)` bảo đảm observable phát **ngay khi subscribe**; không phải vì `form.events` tự luôn phát đồng bộ một giá trị lúc đăng ký.

### 5.3. Tiêu chí chọn giữa các cách

| Tình huống | Cách đơn giản hơn |
| --- | --- |
| Form nhỏ, vài điều kiện hiển thị | Đọc trực tiếp trạng thái Reactive Forms |
| Component có một `vm$` và template đọc một nơi | `AsyncPipe` với alias |
| Form ViewModel cần kết hợp nhiều Signals khác của component | `toSignal(form.events...)` + `computed` |
| Nhiều nguồn RxJS, timeline/cancellation phức tạp | Giữ logic điều phối trong RxJS; chuyển thành Signal tại ranh giới presentation nếu cần |
| NgRx selector đã trả ViewModel Signal | Có thể dùng thẳng selector Signal; không cần bắc cầu vòng lại Observable |
| Trạng thái submit cần dùng bên ngoài form | Facade/feature state owner rõ; form draft có thể vẫn nằm trong FormGroup |

**Không tạo `toSignal(this.form.valueChanges)` mới trong mỗi lần gọi getter**. Mỗi lời gọi có thể tạo subscription mới, khó cleanup và tăng chi phí. Cũng không tạo nhiều `AsyncPipe` độc lập trên cùng cold HTTP chỉ để lấy các trường khác nhau; hãy gom thành một ViewModel hoặc chia sẻ nguồn đúng owner.

### 5.4. Vì sao `toSignal(form.events)` không biến FormGroup thành Signals Forms?

Nó chỉ **quan sát** FormGroup và cung cấp một snapshot cho Signals. Các API `setValue/patchValue/reset/disable/markAllAsTouched/validators` vẫn thuộc Reactive Forms. Hãy giữ một owner cho thao tác ghi và một luồng dẫn xuất cho presentation.

Nếu team sau này chuyển sang một hệ thống biểu mẫu dựa trên Signals, đó là **quyết định thay state owner và validation model**, không phải cùng một việc với bọc Reactive Forms trong `toSignal`.

## 6. Những chuyển trạng thái dễ làm ViewModel bị stale

### 6.1. `markAsTouched` có thể không làm đổi value/status

~~~ts
form.controls.email.markAsTouched();
~~~

Email có thể vẫn là chuỗi rỗng và status vẫn INVALID, nhưng **lỗi cần xuất hiện sau khi touched**. Nếu ViewModel chỉ nghe `valueChanges`, không có gì bảo đảm một emission mới cho sự kiện touched. Với Angular version có `AbstractControl.events`, hãy quan sát stream tổng hợp hoặc chủ động có một nguồn state UI phù hợp.

**Test nên có:** form invalid ban đầu nhưng chưa touched ⇒ chưa hiện lỗi; gọi `markAsTouched()` ⇒ ViewModel bắt đầu hiện lỗi dù value không thay đổi.

### 6.2. `markAsDirty` và programmatic `setValue` không đồng nghĩa

~~~ts
const control = new FormControl('', { nonNullable: true });

control.setValue('A');
console.log(control.dirty); // Thông thường vẫn là false.

control.markAsDirty();
console.log(control.dirty); // true
~~~

`dirty` mang ý nghĩa tương tác theo cơ chế Angular, không đơn giản là `control.value !== initialValue`. Nếu người dùng nhập A rồi xóa về giá trị đầu, control vẫn có thể dirty. Ngược lại, code `patchValue` để tải dữ liệu từ server không tự có nghĩa người dùng đã chỉnh.

Nếu yêu cầu “có thay đổi chưa lưu” dựa trên **so sánh giá trị hiện hành với snapshot đã xác nhận**, hãy dùng một hàm so sánh domain phù hợp, không đồng nhất nó tuyệt đối với `dirty`.

### 6.3. `emitEvent:false` và sự thật không phát thông báo

~~~ts
form.patchValue(
  { displayName: 'Tên mới' },
  { emitEvent: false }
);
~~~

FormControl đã đổi, nhưng observer của `valueChanges/statusChanges/events` không nhận các emission bị tắt. Nếu Signal snapshot được tạo chỉ từ những dòng đó, nó có thể **giữ giá trị cũ** cho tới một event khác.

Không dùng `emitEvent:false` mặc định với lý do “để tối ưu performance” khi FormViewModel cần phản ứng. Nó có thể phù hợp trong quy trình nạp dữ liệu hoặc tránh vòng feedback, nhưng phải có một **bước đồng bộ hiển thị có chủ đích** sau batch update.

Một cách thường đủ là **không** tắt emit khi `reset/patchValue`; event bình thường sẽ khiến ViewModel lấy snapshot mới. Nếu cần suppress trong một batch, owner có thể dùng một trigger riêng (ví dụ một Subject refresh snapshot do chính owner quản lý), rồi merge với form events.

### 6.4. `disable()` thay đổi aggregation và status

~~~ts
form.controls.email.disable();

console.log(form.value);       // Email có thể bị bỏ khỏi value aggregate.
console.log(form.getRawValue()); // Vẫn bao gồm email.
console.log(form.controls.email.status); // DISABLED
~~~

Disabled controls không tham gia validation của parent như enabled controls; một form có thể VALID dù một field disabled chứa giá trị không hợp lệ. Điều đó đúng theo Reactive Forms, nhưng **không tự có nghĩa người dùng được quyền gửi disabled field**.

Ví dụ UI khóa trường email vì quyền không cho sửa, lệnh cập nhật profile **không nên gửi email** chỉ vì `getRawValue()` có nó, trừ khi API thật sự yêu cầu dữ liệu ấy. Cần tạo command payload bằng cách **chọn đúng field theo domain**.

### 6.5. `reset()` có nhiều tác động, không chỉ xóa text

~~~ts
form.reset({
  displayName: '',
  email: ''
});
~~~

Ngoài value, reset thông thường còn đặt lại touched/pristine về trạng thái ban đầu theo semantics Angular. Nếu feature có `attemptedSubmit` và `remoteSubmitState` riêng, **phải quyết định** reset các state ấy ra sao. Không để form mới reset nhưng ViewModel vẫn báo lỗi submit cũ hoặc “đã lưu bản cũ” gây nhầm.

### 6.6. `updateOn:'blur'`, `updateOn:'submit'` và timing của ViewModel

Với `updateOn:'blur'`, người dùng có thể đã gõ trong input nhưng FormControl chưa commit giá trị mới cho đến blur. Nếu một Preview Signal đọc form value, nó sẽ tuân thủ thời điểm commit này.

Với `updateOn:'submit'`, những giá trị đang chờ có thể được đồng bộ khi Angular xử lý submit của form directive. Hãy kiểm thử đúng đường `(ngSubmit)` thay vì gọi trực tiếp method `submit()` và cho rằng nó tái hiện toàn bộ hành vi DOM.

### 6.7. Bắt sự kiện ở root form để giảm rủi ro thứ tự parent-child

Nếu ViewModel cần đọc **cả FormGroup**, nên quan sát stream ở cấp form group đang sở hữu dữ liệu (hoặc một adapter lập trình rõ) thay vì nghe một child và lập tức đọc toàn bộ `parent.value` trong cùng callback. Một số sự kiện value của child được phát trước khi parent aggregate cập nhật.

Với use case quan trọng, viết test:

1. Người dùng sửa field child.
2. Parent form.value/rawValue đã theo đúng dữ liệu sau thay đổi.
3. Snapshot/ViewModel nhận cùng kết quả.

**Đừng khắc phục mơ hồ bằng `setTimeout(0)` rải rác.** Nếu cần chủ động scheduling, đặt ở một adapter và giải thích lý do/timing, sau đó test.

## 7. Ví dụ Angular hoàn chỉnh: Profile Form → Signal ViewModel

Ta xây dựng một form cập nhật hồ sơ với:

- Tên hiển thị: bắt buộc, ít nhất 3 ký tự.
- Email: bắt buộc, định dạng email hợp lệ.
- Lỗi field xuất hiện sau touched/dirty hoặc khi người dùng thử submit.
- Nút Lưu chỉ hoạt động khi form VALID, đã sửa và không có operation ghi đang chạy/chưa xác minh.
- HTTP success trả revision.
- Người dùng được sửa tiếp trong lúc request đang chạy; response cũ **không ghi đè bản nháp mới**.
- Lỗi validation được server xác nhận khác với lỗi transport chưa xác định.
- Component destroy dọn HTTP subscription phía client.

Mã sử dụng `FormControl`/`FormGroup` typed, `toSignal`/`computed` và RxJS `exhaustMap`. Đoạn này minh họa một **feature cụ thể**, chưa triển khai API đối soát khi kết quả ghi là `unknown`.

### 7.1. API và command có snapshot rõ ràng

~~~ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

interface ProfileValues {
  displayName: string;
  email: string;
}

interface UpdateProfileCommand {
  profileId: string;
  value: ProfileValues;
}

interface UpdateProfileResponse {
  profileId: string;
  revision: number;
}

@Injectable({ providedIn: 'root' })
export class ProfileApi {
  private readonly http = inject(HttpClient);

  update(command: UpdateProfileCommand):
    Observable<UpdateProfileResponse> {
    return this.http.put<UpdateProfileResponse>(
      '/api/profiles/' + encodeURIComponent(command.profileId),
      command.value
    );
  }
}
~~~

Service không nhận DOM event và không tự mutate FormGroup của component. Nó chỉ biết **payload đã chụp tại lúc lệnh được chấp nhận**.

Nếu backend áp dụng optimistic concurrency, command còn cần `expectedRevision` hoặc ETag/If-Match theo hợp đồng. Nếu cần idempotency cho thao tác có side effect, logical operation ID và cơ chế deduplication phía server là trách nhiệm bổ sung, không thể được bảo đảm chỉ từ RxJS.

### 7.2. Component

Đoạn sau sử dụng các type/hàm `ProfileForm`, `ProfileFormSnapshot`, `SubmitState`, `createProfileForm`, `readProfileForm` và `toProfileVm` đã khai báo tại mục 4.

~~~ts
import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal
} from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  exhaustMap,
  map,
  merge,
  of,
  startWith,
  Subject
} from 'rxjs';

@Component({
  selector: 'app-profile-editor',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form" (ngSubmit)="requestSave()">
      @let view = vm();

      <label for="profile-name">Tên hiển thị</label>
      <input id="profile-name"
             formControlName="displayName"
             [attr.aria-invalid]="!!view.nameError"
             [attr.aria-describedby]="view.nameError ? 'name-error' : null" />
      @if (view.nameError) {
        <p id="name-error" role="alert">{{ view.nameError }}</p>
      }

      <label for="profile-email">Email</label>
      <input id="profile-email"
             type="email"
             formControlName="email"
             [attr.aria-invalid]="!!view.emailError"
             [attr.aria-describedby]="view.emailError ? 'email-error' : null" />
      @if (view.emailError) {
        <p id="email-error" role="alert">{{ view.emailError }}</p>
      }

      @if (view.validationPending) {
        <p role="status">Đang kiểm tra dữ liệu...</p>
      }

      <button type="submit" [disabled]="!view.canSubmit">
        {{ view.submitLabel }}
      </button>

      @if (view.submitMessage) {
        @if (view.submitTone === 'error') {
          <p role="alert">{{ view.submitMessage }}</p>
        } @else {
          <p role="status">{{ view.submitMessage }}</p>
        }
      }
    </form>
  `
})
export class ProfileEditorComponent {
  private readonly api = inject(ProfileApi);
  private readonly profileId = 'profile-101';
  private readonly requests$ = new Subject<UpdateProfileCommand>();
  private readonly resetRequested$ = new Subject<void>();

  readonly form = createProfileForm();
  readonly attemptedSubmit = signal(false);

  readonly formSnapshot = toSignal(
    this.form.events.pipe(
      startWith(null),
      map(() => readProfileForm(this.form))
    ),
    { requireSync: true }
  );

  readonly submitState = toSignal(
    merge(
      this.requests$.pipe(
        exhaustMap(command =>
          this.api.update(command).pipe(
            map((response): SubmitState => ({
              kind: 'saved',
              submitted: command.value,
              revision: response.revision
            })),
            startWith({
              kind: 'saving',
              submitted: command.value
            } as SubmitState),
            catchError((error: unknown) =>
              of<SubmitState>(this.classifySaveError(error, command))
            )
          )
        )
      ),
      this.resetRequested$.pipe(
        map((): SubmitState => ({ kind: 'idle' }))
      )
    ),
    { initialValue: { kind: 'idle' } as SubmitState }
  );

  readonly vm = computed(() =>
    toProfileVm(
      this.formSnapshot(),
      this.submitState(),
      this.attemptedSubmit()
    )
  );

  requestSave(): void {
    this.attemptedSubmit.set(true);
    this.form.markAllAsTouched();

    // Guard cả đường submit bằng Enter hoặc method call,
    // không chỉ dựa trên nút disabled trong template.
    if (!this.vm().canSubmit) return;

    this.requests$.next({
      profileId: this.profileId,
      value: {
        displayName: this.form.controls.displayName.value,
        email: this.form.controls.email.value
      }
    });
  }

  resetEditor(): void {
    // Reset ở đây có nghĩa "bắt đầu một bản nháp mới".
    // Feature thực cần xác định xem request đang chạy có được
    // hủy, bỏ kết quả hoặc đối soát trước khi reset hay không.
    if (this.submitState().kind === 'saving' ||
        this.submitState().kind === 'unknown') return;

    this.form.reset({
      displayName: '',
      email: ''
    });
    this.attemptedSubmit.set(false);
    this.resetRequested$.next();
  }

  private classifySaveError(
    error: unknown,
    command: UpdateProfileCommand
  ): SubmitState {
    // Chỉ đúng nếu hợp đồng backend đã cam kết status 400
    // là validation từ chối trước khi áp dụng thao tác ghi.
    if (error instanceof HttpErrorResponse &&
        error.status === 400) {
      return {
        kind: 'rejected',
        message: 'Server từ chối dữ liệu hồ sơ.'
      };
    }

    return {
      kind: 'unknown',
      submitted: command.value
    };
  }
}
~~~

Để chạy ví dụ cần cấu hình `provideHttpClient()` và endpoint mẫu. Form state được sở hữu bởi `FormGroup`; state submit được sở hữu bởi pipeline nhận `requests$`; `vm` là **giá trị chỉ đọc dẫn xuất** từ cả hai.

### 7.3. Luồng trạng thái khi người dùng submit

~~~mermaid
flowchart TD
    U["Click Lưu hoặc ngSubmit"] --> H["requestSave()"]
    H --> V{"Form VALID, dirty và không saving/unknown?"}
    V -->|Không| E["Hiển thị lỗi field / giữ state"]
    V -->|Có| C["Chụp ProfileValues vào command"]
    C --> X["exhaustMap + HTTP PUT"]
    X --> L["saving"]
    X --> R{"Response"}
    R -->|Success| S["saved + revision + snapshot đã gửi"]
    R -->|Validation từ chối| F["rejected"]
    R -->|Transport/kết quả bất định| N["unknown: chờ đối soát"]
    L --> VM["computed Form ViewModel"]
    S --> VM
    F --> VM
    N --> VM
    VM --> T["Template"]
~~~

**Quan trọng:** status `PENDING` của async validator làm `canSubmit=false`; nó không có nghĩa `saving`. Khi user sửa text trong lúc save đang chờ, command giữ snapshot cũ. Kết quả success cập nhật **submitted snapshot** mà không gọi `form.patchValue` ghi đè phần mới.

### 7.4. Vì sao `catchError` ở inner?

Nếu HTTP PUT lỗi và `catchError` ở ngoài `exhaustMap` thay toàn pipeline bằng `of(errorState)`, stream lắng nghe intent có thể complete và không nhận lệnh mới. Bắt lỗi **trong từng HTTP inner** giúp outer command stream vẫn hoạt động. Sau lỗi `rejected`, người dùng có thể sửa form rồi gửi một command mới hợp lệ; sau `unknown`, feature cần đối soát trước khi mở lại submit.

### 7.5. Snapshot đã gửi và nội dung editor hiện tại là hai sự thật khác nhau

Giả sử form đang chứa tên `"An Bình"`, email `"an@example.test"`:

1. Người dùng nhấn Lưu. Command mang đúng cặp giá trị ấy.
2. Trong khi PUT đang pending, user đổi tên thành `"An Bình Mới"`.
3. Server xác nhận phiên bản 7 cho snapshot cũ.
4. `submitState` trở thành `saved(submitted=giá trị cũ, revision=7)`.
5. Form vẫn là `"An Bình Mới"`; `toProfileVm` thấy dữ liệu hiện hành khác snapshot vừa xác nhận nên hiển thị **“Đã lưu bản trước; bạn còn thay đổi mới.”**

Nếu response success gọi `form.reset(responseValue)` vô điều kiện, phần người dùng sửa ở bước 2 có thể bị xóa. Đây là một lý do quan trọng để **không biến response HTTP thành lệnh ghi ngược vào form một cách tự động**.

### 7.6. Giới hạn cố ý của ví dụ

Ví dụ không tự triển khai thao tác đối soát status của PUT đang `unknown`, cũng không cập nhật revision mong đợi cho lần PUT sau. Trong sản phẩm thật cần hợp đồng backend về optimistic locking, idempotency, operation status và quyền ghi; thiết kế Form ViewModel **không thay thế** các ràng buộc ấy.

Ví dụ đã thêm command `resetRequested$`, được gộp vào pipeline `submitState` bằng `merge`. Khi người dùng bắt đầu phiên chỉnh sửa mới, `resetEditor()` reset FormGroup, attempted flag **và** phát state `idle` đúng owner; không giữ nhầm nhãn “Đã lưu phiên bản 7” cho một bản nháp mới. Tuy vậy, ví dụ cố ý chặn reset khi `saving/unknown` để tránh mất context của operation cần theo dõi/đối soát. Một sản phẩm hỗ trợ “hủy chỉnh sửa khi đang lưu” cần thiết kế rõ chính sách riêng.

## 8. Async validators: status PENDING và lỗi kiểm tra phía server

Async validator kiểm tra một điều kiện dữ liệu, chẳng hạn email đã được sử dụng chưa. Đây **không phải** thao tác submit form. Nó cũng không nên tự ghi dữ liệu nghiệp vụ.

### 8.1. Một async validator có debounce và chính sách lỗi rõ

~~~ts
import {
  AbstractControl,
  AsyncValidatorFn,
  ValidationErrors
} from '@angular/forms';
import {
  catchError, map, Observable, of, switchMap, timer
} from 'rxjs';

interface EmailAvailabilityApi {
  isAvailable(email: string): Observable<boolean>;
}

function emailAvailabilityValidator(
  api: EmailAvailabilityApi
): AsyncValidatorFn {
  return (
    control: AbstractControl
  ): Observable<ValidationErrors | null> => {
    const email = String(control.value ?? '').trim();
    if (!email) return of(null);

    return timer(300).pipe(
      switchMap(() => api.isAvailable(email)),
      map(available =>
        available ? null : { emailTaken: true }
      ),
      catchError(() => of({
        availabilityUnknown: true
      }))
    );
  };
}
~~~

**Giả định:** API GET kiểm tra email trả boolean và không gây side effect. Hàm validator không cố chấp nhận một email khi không liên lạc được server: lỗi mạng được biểu diễn thành `availabilityUnknown`. Feature khác có thể chọn chính sách cho phép thử submit rồi backend kiểm tra lại; cần đưa ra lựa chọn có chủ đích.

Khi giá trị control đổi, Angular quản lý subscription async validator hiện hành theo vòng đời validation; một validation run mới có thể hủy subscription cũ. Nhưng **backend luôn phải kiểm tra lại tính duy nhất** khi nhận thao tác ghi, vì kết quả kiểm tra trước đó có thể đã cũ hoặc bị bỏ qua phía client.

### 8.2. Trạng thái validation nên được hiển thị riêng

~~~html
@if (form.controls.email.pending) {
  <p role="status">Đang kiểm tra email...</p>
}

@if (form.controls.email.hasError('emailTaken') &&
     (form.controls.email.touched || attemptedSubmit())) {
  <p role="alert">Email đã được sử dụng.</p>
}

@if (form.controls.email.hasError('availabilityUnknown')) {
  <p role="alert">Không thể kiểm tra email lúc này.</p>
}
~~~

Khi đã có ViewModel, các nhánh này nên được chuyển vào **mapper thông báo field**. Có thể mở rộng `FieldSnapshot` bằng `emailTakenError` và `availabilityUnknownError` thay vì khiến mọi component tự hiểu error keys của validator.

### 8.3. `PENDING → VALID/INVALID` phải cập nhật ViewModel

Giả sử tên hợp lệ và email đúng format:

~~~text
User nhập email
    |
    v
Form status: PENDING  ---> ViewModel validationPending=true,
    |                     canSubmit=false
    |
API availability trả available
    |
    v
Form status: VALID    ---> ViewModel validationPending=false,
                          canSubmit có thể true nếu policy khác cho phép
~~~

Nếu adapter chỉ nghe `valueChanges`, kết quả async validator có thể không tạo một value emission mới, nên UI giữ pending/disabled sai. `statusChanges` hoặc `AbstractControl.events` ở đúng owner là cần thiết.

### 8.4. `PENDING` không phải lỗi, cũng không phải thành công

Trạng thái `PENDING` nghĩa validation chưa có kết quả cuối. Không cho submit chỉ vì `!form.invalid`: trong PENDING, `invalid` có thể false nhưng `valid` cũng false.

~~~ts
// Anti-pattern: PENDING không phải INVALID.
const unsafeCanSubmit = !form.invalid;

// An toàn hơn nếu policy yêu cầu form phải hoàn toàn VALID.
const canSubmitFromValidation = form.status === 'VALID';
~~~

Chính sách còn phải xét disabled, saving, dirty/permission và trạng thái kết quả ghi. Không dùng mỗi `form.valid` để quyết định toàn bộ hành vi submit nếu feature có nhiều ràng buộc.

## 9. FormArray, FormRecord và dữ liệu động

Form không phải lúc nào cũng có số field cố định. Một trang cho phép thêm nhiều địa chỉ hoặc số điện thoại sẽ dùng `FormArray`, `FormRecord` hoặc một form model động.

### 9.1. Ví dụ FormArray có ít nhất một số điện thoại

~~~ts
import {
  FormArray,
  FormControl,
  FormGroup,
  Validators
} from '@angular/forms';

const contactForm = new FormGroup({
  phones: new FormArray<FormControl<string>>([
    new FormControl('', {
      nonNullable: true,
      validators: [Validators.required]
    })
  ])
});

function addPhone(): void {
  contactForm.controls.phones.push(
    new FormControl('', {
      nonNullable: true,
      validators: [Validators.required]
    })
  );
}

function removePhone(index: number): void {
  const phones = contactForm.controls.phones;
  if (phones.length <= 1) return;
  phones.removeAt(index);
}
~~~

Nếu cần nút Xóa bật/tắt theo số dòng, form status và thông báo lỗi cho mỗi dòng, hãy ánh xạ **danh sách controls hiện tại** sang ViewModel khi FormArray phát sự kiện thêm/xóa/đổi giá trị.

### 9.2. Tránh tạo Signal giữ mảng field riêng rồi quên đồng bộ

~~~ts
// Anti-pattern nếu forms và array dưới đây đều là nguồn sửa được:
readonly phoneRows = signal([{ value: '' }]);
readonly phones = new FormArray([new FormControl('')]);
~~~

Thêm/xóa ở `phoneRows` không tự đồng bộ `phones.controls`; reset form có thể để lại dòng UI sai. Nếu Reactive Forms là owner, **danh sách FormControl là nguồn sự thật** về số dòng. ViewModel có thể ánh xạ trạng thái và nhãn của chúng mà không lưu thêm một mảng writable tương đương.

### 9.3. Định danh khi render dòng động

~~~html
<form [formGroup]="contactForm">
  <div formArrayName="phones">
    @for (control of contactForm.controls.phones.controls;
          track control; let index = $index) {
      <label [for]="'phone-' + index">
        Số điện thoại {{ index + 1 }}
      </label>
      <input [id]="'phone-' + index" [formControlName]="index" />
      <button type="button" (click)="removePhone(index)">Xóa</button>
    }
  </div>
</form>
~~~

`track control` sử dụng identity của FormControl hiện còn trong FormArray. Nếu giao diện cho **sắp xếp lại các dòng có dữ liệu server**, nên gắn một ID domain ổn định và bảo đảm mapping giữa ID và FormControl không bị sai sau reorder; không mặc định lấy index làm ID nghiệp vụ.

### 9.4. Hợp đồng của summary ViewModel

Một FormArray ViewModel có thể gồm:

~~~ts
interface PhonesVm {
  count: number;
  canRemove: boolean;
  invalidIndexes: number[];
  validationPending: boolean;
}
~~~

Nhưng nếu template cần render **các FormControl thật** để dùng `[formControlName]`, không nên cố giấu chúng bằng một array string copy rồi tự đồng bộ ngược. Có thể dùng ViewModel cho **trạng thái hiển thị**, còn directive giữ binding với FormArray.

## 10. Khi nào đưa form state vào service hoặc NgRx?

### 10.1. Form draft cục bộ thường thuộc component

Một form chỉnh sửa hồ sơ nằm trong một route, chỉ có một component trực tiếp chỉnh, thường có thể giữ `FormGroup` trong component. Service chuyên API, facade chuyên remote state hoặc store chuyên entity data khi cần.

Không có lý do bắt buộc dispatch NgRx action cho **mỗi ký tự người dùng nhập** nếu chỉ cần gửi payload khi nhấn Lưu. Việc đó có thể tạo nhiều events, tăng coupling và khiến draft khó reset theo vòng đời form.

### 10.2. Command submit có thể đi qua NgRx

Nếu nhiều feature cùng cần biết việc lưu hồ sơ:

~~~ts
import { createAction, props } from '@ngrx/store';

export const profileSaveRequested = createAction(
  '[Profile Editor] Save Requested',
  props<{
    profileId: string;
    value: ProfileValues;
  }>()
);

export const profileSaveSucceeded = createAction(
  '[Profile API] Save Succeeded',
  props<{
    profileId: string;
    revision: number;
  }>()
);

export const profileSaveUnconfirmed = createAction(
  '[Profile API] Save Unconfirmed',
  props<{ profileId: string }>()
);
~~~

Component vẫn giữ FormGroup và khi submit dispatch **snapshot**:

~~~ts
requestSave(): void {
  this.attemptedSubmit.set(true);
  this.form.markAllAsTouched();
  if (!this.vm().canSubmit) return;

  this.store.dispatch(profileSaveRequested({
    profileId: this.profileId,
    value: {
      displayName: this.form.controls.displayName.value,
      email: this.form.controls.email.value
    }
  }));
}
~~~

Reducer/Effect quản lý remote save state, selectors cho biết version, error/unknown, permission nếu cần. Form draft **không bắt buộc chuyển vào global Store**. Khi code này chạy trong component đang dùng NgRx, `vm` cần lấy remote state từ selector hoặc facade tương ứng thay cho local `submitState` của mục 7 để tránh hai owners cạnh tranh.

### 10.3. NgRx Effect xử lý HTTP, không xử lý DOM event

~~~ts
readonly saveProfile$ = createEffect(() =>
  this.actions$.pipe(
    ofType(profileSaveRequested),
    exhaustMap(({ profileId, value }) =>
      this.api.update({ profileId, value }).pipe(
        map(response => profileSaveSucceeded({
          profileId,
          revision: response.revision
        })),
        catchError(() => of(profileSaveUnconfirmed({
          profileId
        })))
      )
    )
  )
);
~~~

Đoạn Effect là ví dụ policy *một save đang chạy trên toàn bộ Effect*. Nếu có nhiều hồ sơ độc lập được phép lưu cùng lúc, `exhaustMap` toàn cục có thể **bỏ nhầm action** của hồ sơ khác. Khi đó cần concurrency theo `profileId`/operation hoặc operator khác theo nghiệp vụ.

**Quan trọng:** reducer sẽ nhận `profileSaveRequested` dù Effect có thể bỏ request do `exhaustMap`. Nếu reducer chuyển state thành `saving` cho một request **chưa được Effect chấp nhận**, UI có thể kẹt. Một workflow production cần guard trước khi dispatch hoặc một action `saveAccepted/Started` do owner phát khi thực sự bắt đầu, cùng operation ID để kiểm tra response.

### 10.4. Form state và server entity state không cùng vòng đời

| Dữ liệu | Owner thường phù hợp |
| --- | --- |
| Text đang gõ, touched/dirty, errors của validator | FormGroup trong component |
| Field hiển thị lỗi hay không | Pure mapper/computed/ViewModel |
| Snapshot vừa submit | Command/operation owner |
| HTTP saving/saved/unknown | Feature service, facade hoặc NgRx |
| Entity đã được server xác nhận | Cache/store server-derived state |
| Dữ liệu phải reset khi user/tenant đổi | State owner cùng auth-context/invalidation policy |

Đừng đặt cùng một bản nháp mutable vừa trong FormGroup vừa trong Store rồi cập nhật hai chiều không có quy tắc. Khi cần giữ draft qua route hoặc reload, phải có **hợp đồng persistence/restore/version**; không chỉ chuyển mọi keystroke vào global Store.

### 10.5. Khi nào hai chiều là có chủ đích?

Có những trường hợp cần đồng bộ form với một nguồn bên ngoài (ví dụ server load draft rồi patch vào form). Cách an toàn là một **ranh giới nạp dữ liệu**:

~~~ts
function loadProfileIntoForm(
  form: ProfileForm,
  server: ProfileValues
): void {
  form.reset({
    displayName: server.displayName,
    email: server.email
  });
}
~~~

Sau đó FormGroup là owner của **bản nháp đang chỉnh** cho tới khi submit. Khi server refresh trong lúc người dùng đang sửa, không tự reset đè dữ liệu; owner cần policy như thông báo “Có phiên bản mới” hoặc lựa chọn giữ/ghép thay đổi.

Đây là quyết định domain, không thể được giải quyết chỉ bằng `effect(() => form.patchValue(storeValue()))`. Effect kiểu đó có thể phá trải nghiệm sửa form hoặc tạo vòng feedback nếu form change lại cập nhật store.

## 11. Unit test: kiểm tra Form ViewModel mà không dựng template

Trước khi kiểm thử HTTP/DOM, hãy kiểm tra **quy tắc hiển thị và gửi** thông qua các input thuần. Đây là mức test nhanh, dễ tái hiện và dễ hiểu nhất.

### 11.1. Fixture snapshot tối thiểu

~~~ts
function field(
  value: string,
  options: Partial<FieldSnapshot> = {}
): FieldSnapshot {
  return {
    value,
    dirty: false,
    touched: false,
    pending: false,
    requiredError: false,
    minLengthError: false,
    emailError: false,
    ...options
  };
}

function profileSnapshot(
  overrides: Partial<ProfileFormSnapshot> = {}
): ProfileFormSnapshot {
  return {
    value: {
      displayName: '',
      email: ''
    },
    status: 'INVALID',
    dirty: false,
    touched: false,
    name: field('', { requiredError: true }),
    email: field('', { requiredError: true }),
    ...overrides
  };
}

const idle: SubmitState = { kind: 'idle' };
~~~

Mỗi bài test tạo một snapshot độc lập. Không dùng một object mutable chung rồi sửa qua lại giữa các test, vì như vậy thứ tự test có thể ảnh hưởng kết quả.

### 11.2. Chỉ hiển thị lỗi khi có lý do

~~~ts
describe('toProfileVm', () => {
  it('không hiển thị required errors trước tương tác', () => {
    const vm = toProfileVm(profileSnapshot(), idle, false);

    expect(vm.nameError).toBeNull();
    expect(vm.emailError).toBeNull();
    expect(vm.canSubmit).toBeFalse();
  });

  it('sau lần thử submit, hiển thị required errors', () => {
    const vm = toProfileVm(profileSnapshot(), idle, true);

    expect(vm.nameError).toBe('Vui lòng nhập tên hiển thị.');
    expect(vm.emailError).toBe('Vui lòng nhập email.');
  });

  it('touched field làm lỗi hiện mà không cần đổi value', () => {
    const snapshot = profileSnapshot({
      name: field('', {
        touched: true,
        requiredError: true
      })
    });

    const vm = toProfileVm(snapshot, idle, false);
    expect(vm.nameError).toBe('Vui lòng nhập tên hiển thị.');
    expect(vm.emailError).toBeNull();
  });
});
~~~

Test không cần FormGroup thật vì nó chứng minh **hàm mapper của UI**, không chứng minh Angular phát event nào. Test tích hợp form.events ở mục sau sẽ đảm bảo adapter cập nhật snapshot đúng.

### 11.3. PENDING không được phép submit

~~~ts
it('chặn submit trong khi async validator còn PENDING', () => {
  const snapshot = profileSnapshot({
    status: 'PENDING',
    dirty: true,
    value: {
      displayName: 'An Bình',
      email: 'an@example.test'
    },
    name: field('An Bình', { dirty: true }),
    email: field('an@example.test', {
      dirty: true,
      pending: true
    })
  });

  const vm = toProfileVm(snapshot, idle, false);

  expect(vm.validationPending).toBeTrue();
  expect(vm.canSubmit).toBeFalse();
  expect(vm.emailError).toBeNull();
});
~~~

Một form đang `PENDING` không phải là form đã được validator xác nhận VALID. Nếu UI chỉ kiểm tra `!form.invalid`, nó có thể mở nút submit quá sớm.

### 11.4. Submit state tách biệt với VALID

~~~ts
function validSnapshot(
  name = 'An Bình',
  email = 'an@example.test'
): ProfileFormSnapshot {
  return profileSnapshot({
    status: 'VALID',
    dirty: true,
    value: { displayName: name, email },
    name: field(name, { dirty: true }),
    email: field(email, { dirty: true })
  });
}

it('saving khóa submit dù form hợp lệ', () => {
  const vm = toProfileVm(
    validSnapshot(),
    {
      kind: 'saving',
      submitted: {
        displayName: 'An Bình',
        email: 'an@example.test'
      }
    },
    true
  );

  expect(vm.validationPending).toBeFalse();
  expect(vm.submitLabel).toBe('Đang lưu...');
  expect(vm.canSubmit).toBeFalse();
});
~~~

### 11.5. Snapshot đã lưu khác form hiện tại

~~~ts
it('không xóa thay đổi mới sau success của bản cũ', () => {
  const vm = toProfileVm(
    validSnapshot('An Bình Mới', 'an@example.test'),
    {
      kind: 'saved',
      submitted: {
        displayName: 'An Bình',
        email: 'an@example.test'
      },
      revision: 7
    },
    true
  );

  expect(vm.hasChangesAfterSave).toBeTrue();
  expect(vm.canSubmit).toBeTrue();
  expect(vm.submitMessage).toContain('còn thay đổi mới');
});

it('không gửi y nguyên bản đã được xác nhận', () => {
  const snapshot = validSnapshot();
  const vm = toProfileVm(
    snapshot,
    {
      kind: 'saved',
      submitted: snapshot.value,
      revision: 7
    },
    true
  );

  expect(vm.hasChangesAfterSave).toBeFalse();
  expect(vm.canSubmit).toBeFalse();
});

it('unknown chặn thao tác ghi tiếp theo', () => {
  const vm = toProfileVm(
    validSnapshot(),
    {
      kind: 'unknown',
      submitted: {
        displayName: 'An Bình',
        email: 'an@example.test'
      }
    },
    true
  );

  expect(vm.canSubmit).toBeFalse();
  expect(vm.submitTone).toBe('error');
});
~~~

**Lưu ý:** test pure mapper không chứng minh việc server lưu đúng hoặc không tạo request trùng. Nó chỉ kiểm chứng **phản ứng của ViewModel đối với state đã được xác định**.

## 12. Angular TestBed: chứng minh adapter FormGroup → Signal

Ở cấp này ta cần kiểm tra **các trường hợp form đổi mà không nhất thiết có value emission**, và ranh giới HTTP.

### 12.1. `markAsTouched` cập nhật Signal mà không đổi value

~~~ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { map, startWith } from 'rxjs';

it('events cập nhật touched dù value không đổi', () => {
  TestBed.configureTestingModule({});
  const form = createProfileForm();
  let valueEmissions = 0;

  const valueSubscription = form.valueChanges.subscribe(() => {
    valueEmissions++;
  });

  const snapshot = TestBed.runInInjectionContext(() =>
    toSignal(
      form.events.pipe(
        startWith(null),
        map(() => readProfileForm(form))
      ),
      { requireSync: true }
    )
  );

  expect(snapshot().email.touched).toBeFalse();
  form.controls.email.markAsTouched();

  expect(snapshot().email.touched).toBeTrue();
  expect(valueEmissions).toBe(0);
  valueSubscription.unsubscribe();
});
~~~

Đây là test **hữu ích nhất** để quyết định xem chỉ nghe `valueChanges` có đủ hay không. Theo yêu cầu của feature, touched ảnh hưởng thông báo lỗi dù value vẫn rỗng.

### 12.2. `emitEvent:false` có thể làm projection stale

~~~ts
it('phải hiểu trường hợp programmatic update tắt emitEvent', () => {
  TestBed.configureTestingModule({});
  const form = createProfileForm();

  const snapshot = TestBed.runInInjectionContext(() =>
    toSignal(
      form.events.pipe(
        startWith(null),
        map(() => readProfileForm(form))
      ),
      { requireSync: true }
    )
  );

  expect(snapshot().value.displayName).toBe('');

  form.controls.displayName.setValue('An Bình', {
    emitEvent: false
  });

  expect(form.controls.displayName.value).toBe('An Bình');
  // Không có event -> Signal snapshot chưa có lý do để cập nhật.
  expect(snapshot().value.displayName).toBe('');

  form.controls.displayName.updateValueAndValidity();
  expect(snapshot().value.displayName).toBe('An Bình');
});
~~~

Test thứ hai **không** khuyến nghị dùng `updateValueAndValidity()` như “hack refresh” mọi nơi. Nó minh họa rằng khi một event mới được cho phép phát, adapter có thể đọc snapshot hiện hành. Tốt hơn là **không tắt emitEvent** nếu ViewModel cần cập nhật, hoặc phát trigger riêng khi thật sự thiết kế batch update.

### 12.3. Async validator cập nhật PENDING rồi VALID/INVALID

~~~ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  fakeAsync,
  TestBed,
  tick
} from '@angular/core/testing';
import { FormControl } from '@angular/forms';

it('async validator chuyển PENDING thành INVALID khi email đã có', fakeAsync(() => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);
  const api: EmailAvailabilityApi = {
    isAvailable(email: string) {
      return http.get<boolean>('/api/email-available', {
        params: { email }
      });
    }
  };

  const email = new FormControl('used@example.test', {
    nonNullable: true,
    asyncValidators: [emailAvailabilityValidator(api)]
  });

  expect(email.pending).toBeTrue();

  tick(300);
  const request = httpMock.expectOne(req =>
    req.url === '/api/email-available' &&
    req.params.get('email') === 'used@example.test'
  );

  request.flush(false); // Email không khả dụng.

  expect(email.pending).toBeFalse();
  expect(email.invalid).toBeTrue();
  expect(email.hasError('emailTaken')).toBeTrue();

  httpMock.verify();
}));
~~~

Ở đây HTTP kiểm tra là một **GET phục vụ validator**, không phải HTTP submit. Nếu validator chạy lại vì giá trị mới, Angular có thể unsubscribe validation run cũ; test thêm tình huống đổi email hai lần để chứng minh kết quả cũ không quyết định validation của giá trị mới.

### 12.4. Disabled control và giá trị raw

~~~ts
it('disabled field không nằm trong value nhưng có trong rawValue', () => {
  const form = createProfileForm();
  form.controls.displayName.setValue('An Bình');
  form.controls.email.setValue('an@example.test');

  form.controls.email.disable();

  expect(form.value.email).toBeUndefined();
  expect(form.getRawValue().email).toBe('an@example.test');
  expect(form.controls.email.status).toBe('DISABLED');
});
~~~

Test cần gắn với **hợp đồng payload** của feature. Chỉ vì rawValue có email không có nghĩa service phải gửi field bị khóa sang backend.

### 12.5. HTTP success sau khi user sửa tiếp không được ghi đè form

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('save xác nhận snapshot cũ, form vẫn giữ phần vừa sửa', () => {
  TestBed.configureTestingModule({
    imports: [ProfileEditorComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ProfileEditorComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  component.form.controls.displayName.setValue('An Bình');
  component.form.controls.email.setValue('an@example.test');
  // setValue bằng code không tự có nghĩa người dùng đã sửa.
  component.form.markAsDirty();

  expect(component.vm().canSubmit).toBeTrue();
  component.requestSave();

  const first = httpMock.expectOne('/api/profiles/profile-101');
  expect(first.request.method).toBe('PUT');
  expect(first.request.body).toEqual({
    displayName: 'An Bình',
    email: 'an@example.test'
  });
  expect(component.submitState().kind).toBe('saving');

  // User tiếp tục chỉnh trong khi request A còn chờ.
  component.form.controls.displayName.setValue('An Bình Mới');
  component.requestSave(); // Guard vì đang saving.
  httpMock.expectNone('/api/profiles/profile-101');

  first.flush({ profileId: 'profile-101', revision: 7 });

  expect(component.form.controls.displayName.value)
    .toBe('An Bình Mới');
  expect(component.submitState().kind).toBe('saved');
  expect(component.vm().hasChangesAfterSave).toBeTrue();
  expect(component.vm().canSubmit).toBeTrue();

  component.requestSave();
  const second = httpMock.expectOne('/api/profiles/profile-101');
  expect(second.request.body.displayName).toBe('An Bình Mới');
  second.flush({ profileId: 'profile-101', revision: 8 });

  fixture.destroy();
  httpMock.verify();
});
~~~

Test kiểm tra payload thực tế, trạng thái command và việc giữ draft. Nó không chỉ khẳng định trên template có nút disabled.

### 12.6. HTTP network error chuyển thành unknown; không tự gửi lại

~~~ts
it('không tự retry PUT khi kết quả có thể chưa xác định', () => {
  TestBed.configureTestingModule({
    imports: [ProfileEditorComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ProfileEditorComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  component.form.controls.displayName.setValue('An Bình');
  component.form.controls.email.setValue('an@example.test');
  component.form.markAsDirty();
  component.requestSave();

  const request = httpMock.expectOne('/api/profiles/profile-101');
  request.error(new ProgressEvent('error'));

  expect(component.submitState().kind).toBe('unknown');
  expect(component.vm().canSubmit).toBeFalse();
  component.requestSave();
  httpMock.expectNone('/api/profiles/profile-101');

  fixture.destroy();
  httpMock.verify();
});
~~~

Timeout hoặc mất kết nối không chứng minh backend chưa xử lý. Để cho phép retry an toàn, backend cần hợp đồng đối soát/idempotency/optimistic version; UI không được chỉ dựa trên số lần click.

### 12.7. Destroy dọn subscription HTTP ở client

~~~ts
it('component destroy hủy PUT subscription đang chờ ở client', () => {
  TestBed.configureTestingModule({
    imports: [ProfileEditorComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ProfileEditorComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  component.form.controls.displayName.setValue('An Bình');
  component.form.controls.email.setValue('an@example.test');
  component.form.markAsDirty();
  component.requestSave();

  const request = httpMock.expectOne('/api/profiles/profile-101');
  expect(request.cancelled).toBeFalse();

  fixture.destroy();
  expect(request.cancelled).toBeTrue();

  httpMock.verify({ ignoreCancelled: true });
});
~~~

`toSignal` tạo subscription trong injection context của component và mặc định cleanup theo vòng đời đó. Đây là **hành vi phía client**; việc unsubscribe không bảo đảm server rollback một PUT đã nhận. Tác vụ ghi cần hợp đồng an toàn độc lập với UI lifecycle.

## 13. Marble test: tách thời gian RxJS khỏi giao diện form

Marble tests hữu ích khi cần chứng minh **thứ tự thông báo** hoặc **subscription của request nào bị hủy**. Không nên dùng marble chỉ để kiểm tra một message thuần như “Email không đúng định dạng”; unit test mapper rẻ và rõ hơn.

### 13.1. Status đổi bất đồng bộ dù value giữ nguyên

Ví dụ Observable value của một field phát một lần, còn status lần lượt INVALID, PENDING, VALID:

~~~ts
import {
  combineLatest,
  distinctUntilChanged,
  map
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('VALID mới được phép submit, không cần value emission mới', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const value$ = hot('a-------|', { a: 'an@example.test' });
    const status$ = hot('i---p-v-|', {
      i: 'INVALID',
      p: 'PENDING',
      v: 'VALID'
    });

    const canSubmit$ = combineLatest([
      value$,
      status$
    ]).pipe(
      map(([value, status]) =>
        value.length > 0 && status === 'VALID'
      ),
      distinctUntilChanged()
    );

    expectObservable(canSubmit$).toBe('a-----b-|', {
      a: false,
      b: true
    });
  });
});
~~~

Test cho thấy **lần phát status VALID** đủ để thay `canSubmit` từ false sang true, dù value không đổi. Đây là lý do ViewModel chỉ subscribe `valueChanges` có thể lỗi với async validators.

### 13.2. Double-submit và `exhaustMap`

Giả định A đến tại frame 1, B tại frame 3, C tại frame 8. Mỗi request trả kết quả sau ba frame rồi complete ở frame thứ tư.

~~~ts
import { exhaustMap, map } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('bỏ intent trùng trong khi inner save còn chạy', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  const accepted: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const intents$ = hot('-a-b----c------|', {
      a: 'A', b: 'B', c: 'C'
    });

    const outcomes$ = intents$.pipe(
      exhaustMap(command => {
        accepted.push(command);
        return cold('---r|').pipe(
          map(() => command)
        );
      })
    );

    expectObservable(outcomes$).toBe('----a------c---|', {
      a: 'A',
      c: 'C'
    });
  });

  expect(accepted).toEqual(['A', 'C']);
});
~~~

B đến khi A còn chạy nên không có HTTP tương ứng trong projection. Nhưng nếu B là một thao tác nghiệp vụ **độc lập** đáng lẽ phải lưu, `exhaustMap` là policy **sai**. Bài học của test không phải “exhaustMap luôn tốt” mà là “concurrency phải phản ánh ý định”.

### 13.3. Truy vấn kiểm tra remote: latest wins

~~~ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('query mới không cho kết quả cũ ghi đè', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const queries$ = hot('a-b-----|', { a: 'A', b: 'B' });
    const requestA$ = cold('----x|', { x: 'A-result' });
    const requestB$ = cold('--y|', { y: 'B-result' });

    const result$ = queries$.pipe(
      switchMap(query => query === 'A' ? requestA$ : requestB$)
    );

    expectObservable(result$).toBe('----y---|', {
      y: 'B-result'
    });
    expectSubscriptions(requestA$.subscriptions).toBe('^-!');
    expectSubscriptions(requestB$.subscriptions).toBe('--^--!');
  });
});
~~~

Tại frame 2, B đến và unsubscribe A; B phát giá trị ở frame 4. Với **GET tìm kiếm/validation**, việc chỉ quan tâm kết quả mới thường hợp lý. Với **POST/PUT ghi**, unsubscribe ở client không bảo đảm hoàn tác phía server; phải dùng chính sách thao tác ghi riêng.

### 13.4. Timeout của form submit và kết quả bất định

Một timeout từ HTTP PUT có thể xảy ra **sau khi server đã chấp nhận thao tác**. Nếu UI cần diễn đạt uncertainty, test phải xác nhận pipeline tạo `{kind:'unknown'}`, không tự retry không có idempotency.

Marble test có thể mô phỏng `source$ = cold('---#')` và `catchError(() => of({kind:'unknown'}))`, nhưng test **không chứng minh server đã hoặc chưa commit**; chỉ chứng minh state mapping phía client.

### 13.5. Khi nào dùng TestScheduler, TestBed và backend test?

| Điều cần xác minh | Công cụ phù hợp |
| --- | --- |
| Ưu tiên thông báo lỗi field | Pure unit test `toProfileVm` |
| PENDING/VALID thay đổi theo thời gian | Marble test hoặc async validator integration |
| `markAsTouched` phát event và snapshot cập nhật | TestBed + `toSignal(form.events)` |
| `emitEvent:false` gây stale snapshot | TestBed integration |
| Click submit phát đúng payload | Component/handler test |
| Chống hai PUT client trùng | Marble `exhaustMap` + `HttpTestingController` |
| Response cũ không đè draft mới | HTTP integration test |
| Destroy hủy HTTP ở client | Angular fixture + `HttpTestingController.cancelled` |
| Server không double-commit với cùng operation ID | Backend/integration test |
| Validation và authorization thật | Backend test, không dựa riêng form client |

## 14. Anti-pattern thường gặp khi chuyển form state sang Signal/ViewModel

| Anti-pattern | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Giữ một writable Signal cho mỗi field **song song** với FormControl | Hai owners có thể lệch giá trị | FormGroup làm source of truth; Signal snapshot chỉ đọc |
| Chỉ nghe `valueChanges` cho lỗi touched/dirty | Blur/markAsTouched có thể không làm value đổi | Dùng `events` hoặc trigger trạng thái thích hợp |
| Chỉ nghe `valueChanges` cho async validation | PENDING→VALID có thể không tạo value emission | Theo dõi `statusChanges/events` |
| Dùng `!form.invalid` làm canSubmit | PENDING có thể không INVALID | Yêu cầu `status==='VALID'` khi policy cần |
| Coi `form.pending` là HTTP đang lưu | Nhầm validator với submit | Tách validation state và submit state |
| Gọi `toSignal(form.valueChanges)` trong getter | Tạo nhiều subscription và lifecycle khó kiểm soát | Tạo một lần trong injection context |
| Gọi `form.patchValue(..., {emitEvent:false})` tùy tiện | Signal/ViewModel stale | Có policy phát event hoặc trigger refresh riêng |
| Gọi `form.reset(serverResponse)` khi request cũ về | Mất phần user vừa gõ trong lúc chờ | Giữ command snapshot và so sánh bản nháp hiện tại |
| Dùng `dirty` như phép so sánh tuyệt đối với server | Dirty biểu diễn tương tác, không phải mọi thay đổi ngữ nghĩa | So sánh snapshot nếu cần “unsaved changes” |
| Đọc `form.value` rồi giả mọi field đều có | Disabled controls có thể bị loại khỏi aggregate | Chọn payload đúng hợp đồng; phân biệt rawValue |
| Dùng `getRawValue` rồi gửi mọi field, kể cả field disabled | Có thể gửi dữ liệu bị khóa/không được phép | Whitelist fields theo domain và kiểm tra server |
| Template tự gọi HTTP hoặc xử lý subscribe | Presentation gắn chặt I/O | Handler phát command; pipeline/Effect sở hữu HTTP |
| Xử lý `catchError` ở ngoài stream lắng nghe form lâu sống | Một request lỗi có thể đóng stream | Catch trong inner nếu cần tiếp tục |
| Dùng `finalize` để báo “đã lưu” | Chạy cả error/unsubscribe | Chỉ xác nhận từ response/event nghiệp vụ |
| Tự retry PUT/POST sau timeout | Có thể ghi trùng nếu server đã commit | Unknown state, idempotency/đối soát |
| Đồng bộ hai chiều FormControl↔Signal không guard | Vòng feedback, event trùng, reset sai | Một owner và ranh giới nạp dữ liệu rõ |
| Đưa mọi keypress vào global NgRx Store | Tăng coupling và giảm scope cục bộ | Giữ FormGroup local, dispatch snapshot lúc submit |
| Một `exhaustMap` toàn cục cho nhiều form độc lập | Bỏ mất command hợp lệ ở form khác | Concurrency theo entity/owner |
| Biến mọi `errors` thành một chuỗi trong template | Khó test ưu tiên lỗi và chính sách touched | Pure mapper tạo field error messages |
| Dùng async validator làm bằng chứng server sẽ chấp nhận ghi | Kết quả validator có thể stale | Backend kiểm tra lại invariant khi ghi |
| Test chỉ nút disabled sau render | Không chứng minh HTTP count, snapshot, cancellation | Unit + HTTP + marble tests theo ranh giới |

### 14.1. Có phải càng ít biểu thức template càng tốt?

Không tuyệt đối. Một biểu thức đơn giản như `[disabled]="form.invalid"` có thể rõ hơn việc tạo năm lớp abstraction chỉ để đọc một boolean. Ngược lại, điều kiện:

~~~html
<button
  [disabled]="form.invalid || form.pending ||
              isSaving() || resultUnknown() ||
              !hasPermission() || !hasChangedSinceSave()">
  Lưu
</button>
~~~

có thể trở thành một `vm.canSubmit` với owner rõ, test được. Tiêu chí là **ngữ nghĩa và khả năng kiểm thử**, không phải đếm số ký tự trong HTML.

### 14.2. Không thay Observable bằng Signal chỉ để né lỗi lifecycle

`toSignal` giúp Angular quản lý subscription theo injection context, nhưng **không tự chọn concurrency, retry, error/complete hay cache** cho HTTP/Observable upstream. Nếu pipeline có nested subscribe hoặc side effect trùng, bọc pipeline bằng `toSignal` không tự làm nó đúng.

### 14.3. Phân loại state trước khi render

Một lỗi validation dạng `required` khác với HTTP 503, và khác với “đã submit nhưng chưa biết server có ghi hay không”. Nếu tất cả được gộp thành `hasError=true`, template có thể hiển thị sai hướng giải quyết. Một ViewModel tốt có thể kết hợp nhiều state, nhưng phải **giữ ý nghĩa riêng** của từng trục trước khi diễn đạt cho người dùng.

## 15. Bài tập thực hành

Các bài dưới đây **độc lập**, không cộng dồn state giữa các bài trừ khi đề nêu rõ chuỗi thao tác. Dữ kiện được định nghĩa đủ để người học tính kết quả và kiểm thử trước khi xem đáp án.

### 15.1. Bài A — Đọc các trạng thái của Profile Form

Dùng form ở mục 4 với hai field:

- `displayName`: `required`, `minLength(3)`.
- `email`: `required`, `email`.
- Ban đầu cả hai rỗng, chưa touched, chưa dirty; submit state `idle`; `attemptedSubmit=false`.
- Chính sách mapper đúng như `toProfileVm` mục 4.

Các bước **theo thứ tự**:

1. Đọc ViewModel ban đầu.
2. Gọi `form.controls.email.markAsTouched()`, không đổi value.
3. Giả lập người dùng nhập `displayName='An'` và `email='an@example.test'`; hai controls được đánh dấu `dirty`.
4. Sửa displayName thành `'An Bình'`; form vẫn dirty.
5. Người dùng nhấn Lưu, command A được chấp nhận; submit state thành `saving` với snapshot bước 4.
6. Trong lúc A chờ HTTP, người dùng sửa tên thành `'An Bình Mới'`.
7. Server trả success cho A, `revision=4`; form không bị reset.

**Yêu cầu:** với từng bước, xác định `nameError`, `emailError`, `canSubmit` và `hasChangesAfterSave` (khi áp dụng). Giải thích tại sao bước 7 có thể báo “còn thay đổi chưa lưu” dù server đã trả success.

### 15.2. Bài B — Chọn Observable VM hay Signal VM

Hai component độc lập:

- **C1:** Form ba field, một template chỉ đọc một `vm$` từ RxJS; không có local Signal nào khác; tất cả luồng đã được gom thành một ViewModel.
- **C2:** Form profile kết hợp `attemptedSubmit` Signal, `permissions` Signal, `submitState` Signal và có nhiều `computed` khác cần FormSnapshot.

**Yêu cầu:**

1. C1 nên ưu tiên `AsyncPipe` hay `toSignal`? Vì sao?
2. C2 nên cân nhắc cách nào?
3. Nếu hai `AsyncPipe` độc lập cùng subscribe một HTTP cold có thể gây điều gì?
4. Nếu gọi `toSignal(form.events)` trong một getter chạy mỗi lần change detection, rủi ro gì?
5. Có nên tự tạo một writable Signal cho từng FormControl ở cả hai component không?

### 15.3. Bài C — Vì sao `valueChanges` không đủ?

Giả định một form có:

~~~ts
const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required]
});
~~~

Ta tạo:

~~~ts
const snapshot$ = email.valueChanges.pipe(
  startWith(email.value),
  map(value => ({
    value,
    touched: email.touched,
    error: email.hasError('required')
  }))
);
~~~

**Yêu cầu:**

1. Sau subscribe, `snapshot$` phát gì?
2. Nếu chỉ gọi `email.markAsTouched()`, snapshot có chắc phát thêm không?
3. Nếu gọi `email.setValue('a@b.test', {emitEvent:false})`, snapshot có cập nhật không?
4. Đề xuất một nguồn sự kiện để quan sát cả touched, status và value của control.
5. Nêu một trường hợp mà snapshot còn stale dù đã dùng `control.events`.

### 15.4. Bài D — Async validator

Một field email có validator đồng bộ đúng format và async validator availability. Người dùng nhập `'used@example.test'`; async validator gửi GET trả kết quả **false** sau 300 ms. Chính sách mapping: `false → { emailTaken: true }`.

**Yêu cầu:**

1. Trong lúc chờ HTTP, control có thể có status nào?
2. Khi HTTP trả false, status và error hợp lý là gì?
3. Vì sao `!form.invalid` chưa đủ để mở nút submit lúc pending?
4. Nếu dùng `valueChanges` làm nguồn duy nhất, có nguy cơ bỏ lỡ chuyển trạng thái nào?
5. Nếu HTTP kiểm tra availability trả lỗi mạng, nên coi email là hợp lệ vô điều kiện không? Giải thích theo policy đã định nghĩa.
6. Vì sao backend vẫn phải kiểm tra uniqueness khi submit?

### 15.5. Bài E — Disabled control và payload

Giả định:

~~~ts
const form = new FormGroup({
  displayName: new FormControl('An Bình', { nonNullable: true }),
  email: new FormControl('an@example.test', { nonNullable: true })
});
form.controls.email.disable();
~~~

**Yêu cầu:**

1. `form.value` có những field nào theo ngữ nghĩa Angular?
2. `form.getRawValue()` có những field nào?
3. Nếu UI disable email vì không được quyền sửa, có nên gửi raw email lên API update profile không?
4. Nếu cần giữ email để hiển thị read-only, điều đó có buộc email phải là một phần của command ghi không?
5. Viết unit test phân biệt value aggregate và rawValue.

### 15.6. Bài F — `dirty`, `reset` và so sánh snapshot

Một FormControl ban đầu có value `'A'`, pristine. Người dùng nhập `'B'` rồi sửa ngược về `'A'`. Trong tình huống khác, code gọi `control.setValue('B')` khi đang nạp dữ liệu server mà không đánh dấu dirty.

**Yêu cầu:**

1. Sau tương tác A→B→A, control có thể vẫn `dirty` không?
2. Khi gọi `setValue('B')` bằng code, `dirty` có chắc trở thành true không?
3. Nếu quy tắc “có thay đổi chưa lưu” nghĩa **giá trị khác snapshot đã xác nhận**, nên dùng gì thay vì chỉ dùng dirty?
4. Khi `form.reset(...)`, điều gì xảy ra với touched/pristine?
5. State `attemptedSubmit` và `submitState` bên ngoài form có tự reset theo không?

### 15.7. Bài G — Double-submit và nội dung thay đổi trong lúc chờ

Một form đã VALID và dirty với nội dung `'Bản A'`. Command stream dùng `exhaustMap`, HTTP PUT A bắt đầu tại 0 ms và thành công ở 300 ms. Người dùng:

- 40 ms: sửa nội dung thành `'Bản B'` và bấm Lưu khi A còn chạy.
- 350 ms: bấm Lưu lần nữa.
- HTTP PUT thứ hai bắt đầu nếu policy cho phép, và trả success tại 650 ms.

Giả định UI guard chặn submit khi remote state saving và so sánh snapshot đã xác nhận.

**Yêu cầu:**

1. Có bao nhiêu HTTP PUT thực sự bắt đầu?
2. Payload từng PUT là gì?
3. Ngay sau khi A success nhưng trước click 350 ms, ViewModel nên báo gì?
4. Tại sao `exhaustMap` không đủ để bảo đảm backend không double-commit khi xảy ra timeout?
5. Nếu HTTP A lỗi network ở 300 ms và kết quả server chưa xác định, click 350 ms có được tự động gửi command mới không?

### 15.8. Bài H — FormArray động

Form ban đầu có một số điện thoại rỗng và validator `required`. Người dùng lần lượt:

1. Nhập `'0901'` vào dòng 1.
2. Thêm dòng 2 rỗng.
3. Xóa dòng 1.

Giả định policy yêu cầu **ít nhất một dòng** và mọi dòng đang có phải không rỗng.

**Yêu cầu:**

- Sau mỗi bước, số dòng và tính hợp lệ của FormArray như thế nào?
- FormArray nào là owner của danh sách dòng?
- Khi dùng `@for`, vì sao identity của FormControl hoặc ID domain ổn định tốt hơn dùng index làm ID nghiệp vụ?
- ViewModel nên chứa những thông tin presentation nào?
- Có cần writable Signal thứ hai cho mảng phone rows không?

### 15.9. Bài I — Local draft và NgRx

Một trang chỉnh sửa hồ sơ có các thuộc tính:

- Draft chỉ được chỉnh ở một component.
- Cả dashboard và account menu cần biết **revision đã lưu**.
- Một request lưu có thể lỗi/timeout.
- Backend phải kiểm tra quyền và optimistic version.

**Yêu cầu:**

1. Nên đặt giá trị đang gõ và touched/dirty ở đâu?
2. Khi nhấn Lưu, action NgRx nên mang gì?
3. Khi click, có được dispatch `saveSucceeded` ngay không?
4. State nào nên nằm ở feature/global Store?
5. Vì sao một `exhaustMap` toàn cục có thể sai nếu sau này có nhiều form độc lập?
6. Test nào chứng minh một response cũ không ghi đè revision mới?

### 15.10. Bài J — Ma trận kiểm thử quyết định

Thiết kế tối thiểu một test cho từng trường hợp:

- Required error chỉ hiện sau touched hoặc attemptedSubmit.
- Status đổi `PENDING → VALID` mà không có value emission mới.
- `emitEvent:false` để lại Signal snapshot stale.
- Disabled field không nằm trong `form.value` nhưng còn ở `getRawValue`.
- Hai click Lưu lúc HTTP pending chỉ có một request.
- User sửa tiếp trong lúc lưu; response success không ghi đè phần mới.
- HTTP timeout cho thao tác ghi chuyển thành unknown, không tự retry.
- Component destroy hủy subscription nhưng không chứng minh server rollback.

Hãy chọn **pure unit test**, **Angular TestBed**, **RxJS TestScheduler**, **HttpTestingController** hoặc **backend integration test** theo điều cần chứng minh. Giải thích vì sao không thể chỉ chụp ảnh giao diện sau khi click.

## 16. Gợi ý đáp án và tự đối chiếu

### 16.1. Đáp án bài A — Bảy bước của Profile Form

| Bước | `nameError` | `emailError` | `canSubmit` | `hasChangesAfterSave` |
| --- | --- | --- | --- | --- |
| 1. Ban đầu, chưa tương tác | `null` | `null` | false | false |
| 2. Chỉ touch email | `null` | “Vui lòng nhập email.” | false | false |
| 3. Tên `An` và email hợp lệ, dirty | “Tên cần ít nhất 3 ký tự.” | `null` | false | false |
| 4. Sửa tên thành `An Bình` | `null` | `null` | true | false |
| 5. Submit A đang saving | `null` | `null` | false | false |
| 6. Sửa tên khi A còn saving | `null` | `null` | false | false |
| 7. Server xác nhận A, form vẫn là tên mới | `null` | `null` | true | true |

Ở bước 2, FormControl email đã touched nên lỗi required được hiển thị dù giá trị chưa thay đổi. Ở bước 3, tên có độ dài 2 nên vẫn INVALID; email đã đúng format. Ở bước 4, form VALID và dirty nên có thể submit.

Bước 5–6 remote state là `saving`, dù form đang chứa giá trị hợp lệ và user tiếp tục gõ. Ở bước 7, server xác nhận **snapshot A** (tên “An Bình”), trong khi draft hiện tại là “An Bình Mới”. Vì hai giá trị khác nhau, `hasChangesAfterSave=true`: không được xóa thay đổi mới hoặc báo toàn bộ bản nháp hiện tại đã được lưu.

### 16.2. Đáp án bài B — Chọn nơi đọc ViewModel

1. **C1:** một `AsyncPipe` với alias là lựa chọn đơn giản. Component đã có `vm$` hoàn chỉnh, không cần đưa vào Signals chỉ để đổi cú pháp.
2. **C2:** `toSignal(form.events.pipe(startWith(...), map(...)))` **một lần**, sau đó `computed` kết hợp attempted/permission/submit Signals. Điều này cho phép các giá trị dẫn xuất dùng chung một Signal snapshot.
3. Nhiều `AsyncPipe` độc lập trên cùng **Observable HTTP cold** có thể tạo nhiều subscriptions và nhiều GET; nên dùng một ViewModel hoặc chia sẻ đúng owner.
4. `toSignal` trong getter có thể tạo subscription mới mỗi lần getter chạy, khó cleanup, dư tài nguyên hoặc nhân đôi tác vụ.
5. Không nên tạo writable Signal cho mỗi field **chỉ để nhân bản FormControl state**. FormGroup đã có value/validation/touched/dirty. Dùng một cầu đọc một chiều nếu cần Signals.

### 16.3. Đáp án bài C — Những sự kiện không làm value đổi

1. `startWith(email.value)` phát ban đầu `{value:'', touched:false, error:true}`.
2. `markAsTouched()` **không bắt buộc** làm `valueChanges` phát mới: snapshot trong ví dụ có thể vẫn giữ `touched:false`.
3. `setValue(...,{emitEvent:false})` đổi FormControl, nhưng source valueChanges không phát theo thao tác ấy, nên snapshot có thể stale.
4. `control.events.pipe(startWith(null), map(() => snapshotFrom(control)))` là một hướng phù hợp trên Angular version hỗ trợ API này; dùng ở đúng cấp owner nếu cần parent aggregates.
5. Dù dùng `events`, việc **cố ý tắt events** bằng `emitEvent:false` có thể làm Signal snapshot cũ cho tới trigger tiếp theo.

### 16.4. Đáp án bài D — Async validation

1. Trong lúc chờ HTTP, control có thể ở status **PENDING**.
2. API trả `false` ⇒ validator trả `{emailTaken:true}`; control trở thành **INVALID** khi validation run đó có kết quả và không bị thay bởi input mới.
3. Trong PENDING, `form.invalid` có thể false nhưng `form.valid` cũng false. Vì vậy `!form.invalid` không chứng minh hoàn toàn VALID.
4. Sau cùng một giá trị, status có thể chuyển `PENDING → INVALID/VALID` mà không tạo một `valueChanges` mới.
5. Theo validator mẫu, HTTP error ⇒ `{availabilityUnknown:true}`, không tự coi email đã được xác nhận hợp lệ. Có thể chọn policy khác nhưng phải rõ ràng, và không được thay bằng “đã kiểm tra thành công” giả.
6. Kết quả kiểm tra ở client có thể stale giữa thời điểm check và thời điểm ghi; backend vẫn phải xác minh tính duy nhất/quyền theo transaction hợp lệ.

### 16.5. Đáp án bài E — Disabled không có nghĩa được phép gửi

`form.value` theo FormGroup còn enabled fields thường có **displayName**, không có `email`; `getRawValue()` có cả **displayName** và **email**.

~~~ts
expect(form.value).toEqual({
  displayName: 'An Bình'
});
expect(form.getRawValue()).toEqual({
  displayName: 'An Bình',
  email: 'an@example.test'
});
~~~

Nếu email bị khóa vì quyền, payload update phải tuân theo API contract: có thể chỉ gửi `{displayName}`. Email vẫn có thể hiện dạng read-only trong UI **mà không là field người dùng có quyền cập nhật**. Kiểm tra quyền server vẫn bắt buộc.

### 16.6. Đáp án bài F — Dirty khác “giá trị khác snapshot”

1. User tương tác A→B→A có thể khiến control **vẫn dirty**, dù giá trị cuối bằng ban đầu.
2. Gọi `setValue('B')` trong code **không tự bảo đảm dirty=true**; Angular phân biệt cập nhật bằng code với tương tác người dùng.
3. Nếu nghiệp vụ muốn biết dữ liệu hiện tại khác snapshot đã lưu, hãy dùng **so sánh giá trị theo domain** (có thể chuẩn hóa whitespace/format) giữa draft và baseline. Với object lớn, cần comparator thích hợp.
4. `reset()` thường đưa control về pristine/untouched và set lại value theo input/default.
5. `attemptedSubmit` và submitState nằm **ngoài FormGroup**, không tự reset theo method ấy. Owner phải quyết định cách reset phiên chỉnh sửa, nhất là khi đang saving/unknown.

### 16.7. Đáp án bài G — Double-submit

Có **hai HTTP PUT**:

- **PUT A tại 0 ms** với payload `'Bản A'`.
- Click tại 40 ms **không tạo PUT** vì đang saving; nội dung editor đã là B nhưng command A không đổi.
- A success tại 300 ms. Từ thời điểm này tới click 350 ms, UI nên báo **bản A đã lưu, còn bản B chưa lưu**.
- **PUT B tại 350 ms** với payload `'Bản B'`; server trả success tại 650 ms.

`exhaustMap` chỉ kiểm soát những command tới **một subscription client**. Nếu request A timeout sau khi backend đã commit, tạo request mới với operation ID khác có thể gây side effect trùng; backend cần idempotency/concurrency hợp lệ. Khi A có kết quả **unknown** tại 300 ms, UI không mặc nhiên mở lại nút Lưu ở 350 ms mà phải đối soát trước.

### 16.8. Đáp án bài H — FormArray

| Bước | Số dòng | Tính hợp lệ theo required |
| --- | ---: | --- |
| Ban đầu | 1 | INVALID vì rỗng |
| Nhập `0901` vào dòng 1 | 1 | VALID |
| Thêm dòng 2 rỗng | 2 | INVALID |
| Xóa dòng 1 | 1 | INVALID vì chỉ còn dòng 2 rỗng |

`FormArray.controls` là owner số dòng, không cần một writable Signal khác giữ array rows. Với `@for` có thể `track control` để giữ identity control qua thêm/xóa; ID domain ổn định cần được bảo tồn khi reorder hoặc đồng bộ backend.

ViewModel có thể chứa `count`, `canRemove`, danh sách index lỗi, và pending/validation summary. Nhưng template dùng Angular form directives vẫn nên bind các FormControl thực, không tạo text input “nhái” từ snapshot rồi tự patch ngược vào FormArray.

### 16.9. Đáp án bài I — Local draft và global result

1. Text đang gõ, touched/dirty và validation thường nên ở **FormGroup của component**.
2. Action `profileSaveRequested` mang **profileId + immutable snapshot** (và expectedRevision/operation ID nếu backend yêu cầu).
3. Không dispatch success khi click: click chỉ tạo intent, chưa có phản hồi server.
4. Revision đã xác nhận, remote save status, shared entity và permission/cache context có thể thuộc feature/global Store.
5. `exhaustMap` toàn cục sẽ bỏ yêu cầu từ form B khi form A đang chạy, dù A/B độc lập. Cần policy theo owner hoặc entity ID.
6. Test gửi operation ID/revision 1 rồi operation 2; response của operation 1 đến sau. Reducer chỉ chấp nhận kết quả tương ứng operation hiện hành và không hạ revision đã xác nhận bởi operation mới hơn.

### 16.10. Đáp án bài J — Ma trận test

| Hành vi | Mức test | Điều chứng minh |
| --- | --- | --- |
| Lỗi required chỉ hiện sau touched/attempted | Unit mapper + TestBed touched integration | Chính sách và nguồn event đều đúng |
| PENDING→VALID không có value mới | TestScheduler status stream + async validator TestBed | ViewModel cập nhật khi validation hoàn tất |
| `emitEvent:false` tạo stale projection | TestBed + `toSignal(form.events)` | Không có emission, snapshot chưa được làm mới |
| Disabled field vs rawValue | Reactive Forms unit test | Payload có đủ/thiếu field đúng theo API |
| Double-submit chỉ một HTTP | Marble `exhaustMap` + HttpTestingController | Concurrency có hiệu lực ở client |
| User sửa trong lúc save; success A không đè draft B | TestBed + HttpTestingController | Command snapshot và current form tách rời |
| Timeout PUT tạo unknown, không tự retry | HTTP integration | UI không tạo command ghi mới thiếu đối soát |
| Destroy hủy subscription client | Fixture.destroy + HttpTestingController.cancelled | Cleanup ở client, không chứng minh server rollback |
| Server không ghi trùng/không cho ghi sai quyền | Backend/integration tests | Idempotency, version, authorization thật |

Không thể chỉ chụp screenshot cuối vì UI có thể trông đúng trong khi **hai request đã được gửi**, kết quả server đến muộn, hoặc subscription còn chạy sau destroy. Test cần đo chính xác **đường event và side effect**, không chỉ text hiển thị.

## 17. Checklist review trước khi dùng Form ViewModel hoặc Signal

| Câu hỏi review | Dấu hiệu đạt |
| --- | --- |
| **Form state thuộc ai?** | `FormGroup/FormControl` vẫn là nguồn sự thật cho value/validation/touched/dirty |
| **Có cần ViewModel không?** | Chỉ tạo khi giúp gom điều kiện hiển thị, error policy hoặc nhiều consumer; form nhỏ có thể đọc trực tiếp |
| **Signal được dùng để làm gì?** | Snapshot/derived state chỉ đọc, không nhân đôi writable state của từng FormControl |
| **Đọc từ nguồn event nào?** | `valueChanges` cho value, `statusChanges` cho validation; `events` khi cần touched/pristine và các thay đổi khác |
| **Có emission khởi tạo không?** | Dùng `startWith` hoặc `initialValue` để template không phải đoán state chưa phát |
| **`requireSync` có thực sự hợp lệ không?** | Nguồn phát đồng bộ qua `startWith`/hợp đồng, không áp trực tiếp lên HTTP bất đồng bộ |
| **Có dùng `emitEvent:false` không?** | Hiểu projection có thể stale; có chính sách refresh snapshot nếu cần |
| **Có đang đọc parent aggregate từ child callback quá sớm không?** | Subscriptions ở mức owner phù hợp; timing được test |
| **Validation và submit có bị trộn không?** | `PENDING` của async validator khác `saving` của HTTP |
| **Nút submit có xét PENDING không?** | Chỉ mở khi status `VALID` nếu policy yêu cầu validation hoàn tất |
| **Có dùng `!form.invalid` để quyết định VALID không?** | Không; PENDING/DISABLED cần được hiểu đúng |
| **Thông báo lỗi field xuất hiện khi nào?** | Có policy touched/dirty/attempted rõ, test bằng mapper thuần |
| **Thông báo lỗi từ API có được phân loại không?** | Validation từ chối khác timeout/unknown/forbidden |
| **Disabled fields xử lý thế nào?** | Phân biệt `form.value` và `getRawValue()`; payload chọn đúng field được phép gửi |
| **Có phụ thuộc ngầm vào `dirty` như so sánh với server không?** | Dirty là interaction state; unsaved changes cần snapshot comparison nếu nghiệp vụ yêu cầu |
| **Async validator có policy lỗi và backend recheck không?** | GET check không phải bằng chứng cuối; server xác nhận invariant khi ghi |
| **FormArray có một owner cho danh sách controls không?** | Không tạo array writable thứ hai chỉ để render |
| **Có một subscription owner rõ ràng không?** | Một `AsyncPipe` hoặc `toSignal` trong injection context, cleanup đúng lifecycle |
| **HTTP submit có concurrency policy không?** | `exhaustMap/concatMap/mergeMap/switchMap` chọn theo command, không theo thói quen |
| **Lỗi request có đóng stream form dài hạn không?** | `catchError` ở inner khi outer cần tiếp tục |
| **Command ghi có payload snapshot không?** | Chụp giá trị lúc được chấp nhận, không đọc object mutable về sau |
| **Response cũ có xóa nội dung người dùng vừa sửa không?** | Giữ draft hiện hành, đối chiếu snapshot được server xác nhận |
| **HTTP timeout có tự bị coi là failed chắc chắn không?** | Có `unknown` và policy đối soát khi kết quả ghi chưa rõ |
| **Reset có xử lý state ngoài FormGroup không?** | attempted/remote state được reset đúng owner và chỉ khi operation an toàn |
| **NgRx có thực sự cần giữ mọi keystroke không?** | Chỉ đưa lên store dữ liệu cần chia sẻ; local draft có thể ở form |
| **Template có dùng nhãn, error và canSubmit từ cùng một ViewModel không?** | Ít điều kiện lặp, không tự điều phối HTTP ở markup |
| **Đã kiểm tra accessibility chưa?** | Label, disabled submit, mô tả lỗi, role status/alert theo trạng thái |
| **Test đủ nhiều cấp chưa?** | Pure mapper, TestBed events, async validator, marble concurrency, HttpTestingController, backend invariants |

### 17.1. Sơ đồ chọn mức thiết kế

~~~mermaid
flowchart TD
    A["Một Reactive Form trong component"] --> B{"UI có nhiều quy tắc hiển thị dẫn xuất?"}
    B -->|Không| C["Đọc form trực tiếp trong template"]
    B -->|Có| D{"Component đã có Observable VM và ít Signals?"}
    D -->|Có| E["Tạo vm$ + một AsyncPipe"]
    D -->|Không| F["toSignal(form.events...) một lần + computed VM"]
    E --> G{"Có HTTP submit / validator bất đồng bộ?"}
    F --> G
    G -->|Có| H["Tách validation state và remote submit state; dùng RxJS owner"]
    G -->|Không| I["Chỉ cần pure mapper và form state"]
    H --> J{"Remote state cần chia sẻ nhiều feature?"}
    J -->|Có| K["Facade / NgRx cho result; FormGroup vẫn giữ local draft"]
    J -->|Không| L["Feature-local command stream + Signal/ViewModel"]
~~~

Sơ đồ nhằm định hướng thiết kế, không phải quy tắc bắt buộc. Nếu chỉ có một control và một lỗi required, đừng tạo abstraction chỉ vì ứng dụng đang dùng Signals. Nếu có nhiều ràng buộc thay đổi theo async status và response server, hãy làm rõ owner và ViewModel **trước khi** thêm thư viện mới.

### 17.2. Mẫu quyết định kiến trúc có thể ghi trong pull request

~~~text
Feature: Profile Editor
Owner: FormGroup trong ProfileEditorComponent
Form values: displayName, email
Validation: required, minLength(3), email
Form events: form.events + startWith(initial)
Presentation: toSignal một lần + computed toProfileVm
Local UI state: attemptedSubmit Signal
Submit stream: Subject<UpdateProfileCommand> + exhaustMap
Remote states: idle/saving/saved/rejected/unknown
Error policy: field errors sau touched/dirty/attempted
Concurrency: không nhận submit thứ hai khi PUT còn chạy
Snapshot: command giữ dữ liệu tại thời điểm chấp nhận
Cleanup: toSignal theo component DestroyRef
Tests: mapper unit, touched/events, async validator,
       PUT payload/count, network unknown, destroy cancellation
Đánh giá lại khi: nhiều route cùng chỉnh profile,
                 cần offline queue/versioned conflict
~~~

### 17.3. Quy tắc ghi nhớ

**Reactive Forms** sở hữu dữ liệu người dùng đang chỉnh và validation metadata. **RxJS** điều phối các luồng sự kiện, async validators và HTTP requests theo chính sách thời gian. **Signals** giúp Angular đọc snapshot hiện hành và tính giá trị dẫn xuất. **NgRx** có thể sở hữu remote/result state hoặc workflow chia sẻ khi feature cần, nhưng không phải nơi mặc định để lưu từng keystroke.

**Kết luận:** Chuyển trạng thái form sang ViewModel hoặc Signal là một **quyết định về ranh giới đọc và cách trình bày**, không phải yêu cầu thay thế Reactive Forms. Hãy bắt đầu bằng cách xác định rõ nguồn sự thật, theo dõi đủ các event `value/status/touched/dirty`, tạo snapshot chỉ đọc, dùng mapper thuần để tính error messages, `canSubmit` và nhãn UI, rồi chọn một `AsyncPipe` hoặc `toSignal` + `computed` theo nhu cầu. Đặc biệt, phải tách **PENDING của validator** khỏi **saving của HTTP**, giữ **snapshot đã gửi** khác **draft hiện hành**, và kiểm thử các tình huống bất đồng bộ/hủy lỗi. Khi ranh giới này đúng, form Angular vừa dễ render vừa có thể chứng minh từng chuyển trạng thái quan trọng bằng các test nhỏ, rõ nghĩa.








