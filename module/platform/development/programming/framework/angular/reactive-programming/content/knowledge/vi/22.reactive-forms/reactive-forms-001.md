# Reactive Forms với FormControl, FormGroup và kiểu dữ liệu

> **Chương:** Biểu mẫu phản ứng  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một biểu mẫu không chỉ là tập hợp các ô nhập. Mỗi trường còn có **giá trị hiện tại**, **trạng thái hợp lệ**, **đã được chạm hay chưa**, **có bị vô hiệu hóa không** và **khi nào phát sự kiện thay đổi**. Trong Angular, Reactive Forms mô hình hóa những thông tin này bằng các đối tượng `FormControl`, `FormGroup`, `FormArray` và các API liên quan. Việc dùng đúng kiểu dữ liệu giúp phát hiện lỗi trước khi chạy ứng dụng, đặc biệt với trường có thể `null`, checkbox boolean và những control có thể bị disable.

Bài học này giới thiệu Reactive Forms với trọng tâm **strongly typed forms**: cách khai báo `FormControl<T>`, cách `FormGroup<TControls>` quản lý một tập control, vì sao `form.value` có thể thiếu trường, khi nào cần `getRawValue()`, sự khác nhau giữa `setValue()` và `patchValue()`, cùng cách dùng validator và quan sát `valueChanges` bằng RxJS. Phần cuối kết nối Reactive Forms với Signals và cách kiểm thử trạng thái, phù hợp với định hướng `ANGULAR_REACTIVE_PROGRAMMING`.

## 1. Reactive Forms giải quyết vấn đề gì?

Với template-driven forms, phần lớn việc tổ chức form dựa trên directive trong template. Reactive Forms chọn cách khác: **mô hình control được tạo tường minh bằng TypeScript**, template liên kết với mô hình đó. Nhờ vậy, validation, reset, thay giá trị và các sự kiện thay đổi có thể được kiểm thử ngay trên đối tượng form, không nhất thiết phải thao tác với DOM.

Ví dụ form đăng ký có bốn trường:

| Trường | Kiểu dữ liệu mong muốn | Validation | Ý nghĩa |
| --- | --- | --- | --- |
| Họ tên | `string` | Bắt buộc, tối thiểu 2 ký tự | Giá trị văn bản |
| Email | `string` | Bắt buộc, định dạng email | Giá trị văn bản |
| Tuổi | `number \| null` | Nếu nhập, phải từ 18 trở lên | `null` nghĩa là chưa khai báo |
| Nhận bản tin | `boolean` | Không bắt buộc | Checkbox true/false |

Ta cần một form có cấu trúc đủ mạnh để mã TypeScript không thể vô tình đặt tuổi thành chuỗi hoặc checkbox thành số.

```mermaid
flowchart LR
    A[FormGroup: registration] --> B[FormControl: fullName, string]
    A --> C[FormControl: email, string]
    A --> D[FormControl: age, number hoặc null]
    A --> E[FormControl: newsletter, boolean]
    B --> F[Giá trị, errors, touched, dirty]
    C --> F
    D --> F
    E --> F
    A --> G[Form status và valueChanges]
    G --> H[Submit, validation, RxJS]
```

Reactive Forms không bắt buộc phải dùng NgRx hoặc Signals để có tính phản ứng. Bản thân mỗi control đã công bố `valueChanges` và `statusChanges` dưới dạng Observable. Khi cần kết hợp với những Signal của Angular, ta có thể dùng các API tương tác ở một **ranh giới rõ ràng**, thay vì giữ hai bản state có thể ghi độc lập.

## 2. `FormControl<T>`: một trường có kiểu và trạng thái

Một control chứa giá trị và metadata:

```ts
import { FormControl, Validators } from '@angular/forms';

const name = new FormControl('An');

console.log(name.value); // 'An'
console.log(name.valid); // true nếu chưa có validator nào báo lỗi.
console.log(name.touched); // false khi chưa được đánh dấu chạm.

name.setValue('Bình');
console.log(name.value); // 'Bình'
```

Các API thường dùng:

| Thuộc tính / phương thức | Mục đích |
| --- | --- |
| `value` | Giá trị hiện tại, truy cập dạng thuộc tính |
| `setValue(value)` | Đặt giá trị mới |
| `reset()` | Đưa control về giá trị reset và trạng thái pristine/untouched |
| `valid` / `invalid` | Tình trạng hợp lệ theo validators |
| `errors` / `hasError(name)` | Thông tin lỗi validation |
| `dirty` / `pristine` | Có thay đổi qua tương tác UI hay chưa |
| `touched` / `untouched` | Đã tương tác và rời control hay chưa |
| `disabled` / `enabled` | Bị vô hiệu hóa hay đang tham gia form |
| `pending` | Có validation bất đồng bộ đang chờ |
| `valueChanges` | Observable phát khi giá trị control thay đổi |
| `statusChanges` | Observable phát khi trạng thái validation thay đổi |

**Phân biệt:** `dirty` không đồng nghĩa `invalid`, và `touched` không đồng nghĩa đã sửa dữ liệu. Người dùng có thể focus rồi blur một trường mà không đổi nội dung: control có thể `touched === true` nhưng `dirty === false`.

### 2.1. Vì sao `new FormControl('')` thường là `FormControl<string | null>`?

Một điểm dễ gây bất ngờ của typed Reactive Forms:

```ts
const email = new FormControl('');

// TypeScript suy ra FormControl<string | null>, không chỉ string.
email.setValue('user@example.com');
email.reset();
console.log(email.value); // null mặc định với nullable control.
```

FormControl truyền thống cho phép `reset()` đưa giá trị về `null`. Vì vậy, dù giá trị đầu là chuỗi, TypeScript cần phản ánh rằng `email.value` có thể là `null` ở một thời điểm khác.

Nếu muốn trường **không bao giờ nhận null khi reset**, dùng `nonNullable: true`:

```ts
const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.email]
});

// TypeScript: FormControl<string>.
email.setValue('user@example.com');
email.reset();
console.log(email.value); // '' — giá trị mặc định đã khai báo.

// email.setValue(null);
// Lỗi kiểu khi bật strict TypeScript và form có kiểu chặt.
```

`nonNullable` **không chỉ làm đẹp kiểu**. Nó thay đổi hành vi runtime của `reset()`: control không nullable sẽ reset về **giá trị khởi tạo**, trừ khi ta truyền một giá trị reset cụ thể.

Nếu về mặt nghiệp vụ không nhập gì là một trạng thái hợp lệ, hãy khai báo `null` tường minh:

```ts
const age = new FormControl<number | null>(null, {
  validators: [Validators.min(18)]
});

age.setValue(20);
age.setValue(null); // Hợp lệ với kiểu dữ liệu.
age.reset();        // Về null theo hành vi nullable.
```

**Lưu ý:** `Validators.min(18)` kiểm tra số khi có giá trị nhưng không tự bắt người dùng phải nhập. Nếu tuổi là bắt buộc, bổ sung `Validators.required`. Kiểu dữ liệu TypeScript không thay thế validation: một input HTML hoặc payload bên ngoài vẫn cần xử lý dữ liệu thực tế.

### 2.2. Kiểu dữ liệu không đồng nghĩa validation nghiệp vụ

```ts
const quantity = new FormControl(1, {
  nonNullable: true,
  validators: [
    Validators.required,
    Validators.min(1),
    Validators.max(99)
  ]
});

// quantity là FormControl<number>; TypeScript không cấm số -5.
quantity.setValue(-5);
console.log(quantity.invalid); // true vì Validators.min(1).
```

Kiểu `number` chỉ mô tả loại giá trị; nó không chứng minh số dương, số nguyên hay giới hạn 99. Nếu yêu cầu số nguyên, cần validator riêng hoặc xác thực ở tầng nghiệp vụ. Ngược lại, `Validators.required` không làm TypeScript tự loại `null` khỏi kiểu `FormControl<string | null>`.

## 3. `FormGroup<TControls>`: cấu trúc nhóm các control

`FormGroup` kết hợp những control theo tên. Generic của FormGroup mô tả **bản đồ các đối tượng control**, không phải interface giá trị thô.

```ts
import { FormControl, FormGroup, Validators } from '@angular/forms';

type LoginControls = {
  email: FormControl<string>;
  password: FormControl<string>;
};

const loginForm = new FormGroup<LoginControls>({
  email: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.email]
  }),
  password: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(8)]
  })
});

loginForm.controls.email.setValue('an@example.com');
loginForm.controls.password.setValue('secret-123');

console.log(loginForm.getRawValue());
// { email: 'an@example.com', password: 'secret-123' }
```

Một lỗi khai báo phổ biến:

```ts
interface LoginValue {
  email: string;
  password: string;
}

// Sai hướng: generic của FormGroup phải là map control,
// không phải trực tiếp các giá trị string.
// const form = new FormGroup<LoginValue>(...);
```

FormGroup có thể **suy luận kiểu** khi nhận một object control có kiểu cụ thể; dùng alias `LoginControls` khi form cần chia sẻ contract giữa các class hoặc muốn khai báo rõ.

### 3.1. Truy cập control và dữ liệu

```ts
const emailControl = loginForm.controls.email;
// emailControl: FormControl<string>.

const emailValue: string = emailControl.value;
// Không cần ép kiểu, vì control được khai báo nonNullable.

const raw = loginForm.getRawValue();
// raw: { email: string; password: string }.
```

Với tên cố định, dùng `form.controls.email` sẽ được TypeScript kiểm tra tên/kiểu. Cách `form.get('email')` vẫn hữu ích cho đường dẫn lồng nhau hoặc tên động, nhưng có thể trả `null` khi đường dẫn không tồn tại và không cho phép mọi thao tác mạnh về kiểu như khi truy cập thuộc tính `controls`.

### 3.2. Vì sao `form.value` có kiểu Partial?

Khác biệt quan trọng nhất giữa **giá trị của control đơn** và **giá trị của nhóm** là một control bị disable có thể **bị loại khỏi giá trị tổng hợp** của FormGroup.

```ts
loginForm.controls.email.disable();

console.log(loginForm.value);
// Thông thường: { password: 'secret-123' }.
// Không có thuộc tính email khi control email bị disable.

console.log(loginForm.getRawValue());
// { email: 'an@example.com', password: 'secret-123' }.
```

Do đó, với typed FormGroup:

```ts
// form.value có kiểu tương đương:
type LoginPartialValue = Partial<{
  email: string;
  password: string;
}>;

// getRawValue() giữ cả hai trường theo cấu trúc control:
type LoginRawValue = {
  email: string;
  password: string;
};
```

**Ngoại lệ hành vi:** khi **chính FormGroup bị disable hoàn toàn**, Angular có thể trả tất cả giá trị child trong `form.value`. Vì vậy không nên dùng `form.value` như hợp đồng luôn đủ dữ liệu. Khi cần lấy toàn bộ giá trị kể cả disabled controls, dùng `getRawValue()` có chủ đích và kiểm tra nghiệp vụ.

**Bảo mật:** trường bị disable ở frontend **không phải là cơ chế phân quyền**. Dù `getRawValue()` trả đầy đủ giá trị, backend vẫn phải kiểm tra quyền và những trường client được phép gửi hoặc sửa. Không gửi nguyên form raw nếu API không cho phép thay đổi một trường chỉ đọc.

## 4. Ví dụ Angular đầy đủ: form đăng ký có kiểu chặt

Một component standalone dùng `ReactiveFormsModule`, các control có kiểu riêng và template liên kết bằng `formGroup`/`formControlName`:

```ts
import { Component } from '@angular/core';
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  Validators
} from '@angular/forms';

type RegistrationControls = {
  fullName: FormControl<string>;
  email: FormControl<string>;
  age: FormControl<number | null>;
  newsletter: FormControl<boolean>;
};

type RegistrationPayload = {
  fullName: string;
  email: string;
  age: number | null;
  newsletter: boolean;
};

@Component({
  selector: 'app-registration-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="onSubmit()">
      <label for="fullName">Họ tên</label>
      <input
        id="fullName"
        type="text"
        autocomplete="name"
        formControlName="fullName" />
      @if (form.controls.fullName.touched &&
           form.controls.fullName.hasError('required')) {
        <p role="alert">Vui lòng nhập họ tên.</p>
      }
      @if (form.controls.fullName.touched &&
           form.controls.fullName.hasError('minlength')) {
        <p role="alert">Họ tên phải có ít nhất 2 ký tự.</p>
      }

      <label for="email">Email</label>
      <input
        id="email"
        type="email"
        autocomplete="email"
        formControlName="email" />
      @if (form.controls.email.touched &&
           form.controls.email.hasError('required')) {
        <p role="alert">Email không được rỗng.</p>
      }
      @if (form.controls.email.touched &&
           form.controls.email.hasError('email')) {
        <p role="alert">Email chưa đúng định dạng.</p>
      }

      <label for="age">Tuổi (không bắt buộc)</label>
      <input
        id="age"
        type="number"
        min="18"
        formControlName="age" />
      @if (form.controls.age.touched &&
           form.controls.age.hasError('min')) {
        <p role="alert">Tuổi phải từ 18 trở lên.</p>
      }

      <label for="newsletter">
        <input
          id="newsletter"
          type="checkbox"
          formControlName="newsletter" />
        Đăng ký nhận bản tin
      </label>

      <button type="submit" [disabled]="form.pending">
        Gửi đăng ký
      </button>
    </form>
  `
})
export class RegistrationFormComponent {
  readonly form = new FormGroup<RegistrationControls>({
    fullName: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.minLength(2)
      ]
    }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.email
      ]
    }),
    age: new FormControl<number | null>(null, {
      validators: [Validators.min(18)]
    }),
    newsletter: new FormControl(false, {
      nonNullable: true
    })
  });

  onSubmit(): void {
    this.form.markAllAsTouched();

    if (this.form.invalid || this.form.pending) {
      return;
    }

    // Đây là một snapshot hợp lệ về kiểu, nhưng khi gửi đến API
    // thực tế vẫn phải xác định field nào backend cho phép cập nhật.
    const payload: RegistrationPayload = this.form.getRawValue();
    console.log('Payload form đã hợp lệ:', payload);
  }
}
```

Ví dụ dùng `console.log()` để tập trung vào cơ chế form, không phải một API đăng ký thực. Trong sản phẩm, `onSubmit()` nên gọi một service/use case rõ ràng, quản lý trạng thái pending của **HTTP submission**, xử lý lỗi và tránh gửi lặp. `form.pending` ở đây chỉ phản ánh **validation bất đồng bộ**, không tự có nghĩa request lưu form đang chờ.

### Những điểm cần quan sát

1. `form.controls.fullName` là `FormControl<string>`; không phải `FormControl<string | null>` nhờ `nonNullable`.
2. `form.controls.age` cố ý là `FormControl<number | null>`, vì tuổi là tùy chọn.
3. `type="number"` với Angular value accessor thông thường đưa giá trị number hoặc null vào control; không giả định mọi custom input hoặc component third-party đều tự tuân theo kiểu này.
4. `(ngSubmit)` chỉ xử lý sự kiện gửi; kiểm tra `invalid`/`pending` ở TypeScript vẫn cần thiết ngay cả khi button bị disable.
5. Việc đánh dấu `markAllAsTouched()` cho phép hiển thị validation sau lần submit không hợp lệ. Không cần tự lưu thêm bốn biến boolean “đã chạm” trong component.
6. `getRawValue()` trả một snapshot dữ liệu thô của form để chuẩn bị payload, kể cả control bị disable.

## 5. `setValue()`, `patchValue()`, `reset()` khác nhau thế nào?

Ba API đều thay đổi dữ liệu form, nhưng thể hiện các ý định khác nhau.

### 5.1. `setValue()` yêu cầu đủ cấu trúc

```ts
// Với FormGroup registration đã định nghĩa ở phần trên.
form.setValue({
  fullName: 'Mai Trần',
  email: 'mai@example.com',
  age: 22,
  newsletter: false
});

// Thiếu trường newsletter: không đúng hợp đồng của setValue.
// form.setValue({ fullName: 'Mai Trần', email: 'mai@example.com' });
```

`setValue()` dùng khi dữ liệu mới phải khớp đầy đủ cấu trúc control. Typed form cho phép TypeScript phát hiện thiếu trường hoặc đặt sai kiểu từ sớm. Ở runtime, Angular cũng kiểm tra cấu trúc và có thể ném lỗi nếu object không khớp.

### 5.2. `patchValue()` thay một phần

```ts
form.patchValue({
  email: 'contact@example.com'
});

// Những control khác giữ nguyên giá trị hiện tại.
```

`patchValue()` phù hợp với cập nhật một phần, ví dụ thông tin người dùng chỉ thay email. Vì có thể bỏ trường nên đừng coi một `patchValue()` thành bằng chứng form đã nhận đầy đủ dữ liệu từ backend. Với payload tùy ý từ ngoài, phải validate key và giá trị trước khi patch.

### 5.3. `reset()` đưa về trạng thái ban đầu

```ts
form.reset();

// Sau reset:
// fullName: ''      (nonNullable)
// email: ''         (nonNullable)
// age: null        (nullable)
// newsletter: false (nonNullable)

console.log(form.pristine); // true
console.log(form.untouched); // true
```

Muốn reset về dữ liệu cụ thể:

```ts
form.reset({
  fullName: 'Bình',
  email: 'binh@example.com',
  age: null,
  newsletter: true
});
```

Với `reset({ email: '...' })`, **các trường không được cung cấp cũng bị reset** theo quy tắc của từng control, chứ không giữ nguyên như `patchValue()`. Đây là điểm rất quan trọng trong form nhiều trường.

### 5.4. Chỉ lấy giá trị khi cần

Một form có nhiều trường có thể nhận bản ghi từ API, nhưng không phải lúc nào cũng nên copy toàn bộ object API vào form. Nên ánh xạ những trường mà UI thực sự được phép chỉnh sửa.

```ts
interface UserProfileDto {
  readonly id: string;
  readonly displayName: string;
  readonly email: string;
  readonly role: 'admin' | 'member';
}

function fillEditableFields(
  profile: UserProfileDto,
  form: FormGroup<{
    displayName: FormControl<string>;
    email: FormControl<string>;
  }>
): void {
  form.setValue({
    displayName: profile.displayName,
    email: profile.email
  });
}
```

Trường `role` thuộc dữ liệu server xác nhận và không được tùy tiện gửi qua form chỉnh hồ sơ. Kiểu dữ liệu và giới hạn API giúp tránh việc cập nhật ngoài ý muốn, nhưng server vẫn phải kiểm tra quyền.

## 6. `nonNullable` và `NonNullableFormBuilder`

Khi một form có nhiều control chuỗi và boolean không nullable, có thể dùng `NonNullableFormBuilder` để giảm phần khai báo lặp:

```ts
import { Injectable, inject } from '@angular/core';
import {
  NonNullableFormBuilder,
  Validators
} from '@angular/forms';

@Injectable()
export class LoginFormFactory {
  private readonly fb = inject(NonNullableFormBuilder);

  create() {
    return this.fb.group({
      email: ['', [Validators.required, Validators.email]],
      password: ['', [Validators.required, Validators.minLength(8)]],
      rememberMe: false
    });
  }
}
```

Với control được builder **tạo tự động**, những trường như `email` sẽ là `FormControl<string>` và reset về chuỗi ban đầu thay vì `null`. Tương đương, có thể inject `FormBuilder` rồi dùng `fb.nonNullable.group(...)`.

Lưu ý: `NonNullableFormBuilder` không biến một `FormControl<string | null>` **đã tạo thủ công** và truyền vào group trở thành nonNullable. Mỗi control được tạo sẵn vẫn giữ chính hợp đồng kiểu và hành vi reset của nó:

```ts
import { FormBuilder, FormControl } from '@angular/forms';

const fb = new FormBuilder().nonNullable;
const form = fb.group({
  name: '',
  age: new FormControl<number | null>(null)
});

// name là nonNullable; age vẫn là number | null.
```

Không ép mọi trường về nonNullable chỉ vì muốn tránh kiểm tra null. Nếu một control có ý nghĩa “chưa chọn ngày”, “chưa xác định quốc gia” hoặc “chưa nhập tuổi”, kiểu `T | null` giúp thể hiện trạng thái đó trung thực.

## 7. Validation, status và trạng thái tương tác

Angular phân biệt tình trạng validation với việc người dùng đã tương tác:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `VALID` | Tất cả validator liên quan đã đạt |
| `INVALID` | Có ít nhất một lỗi validation |
| `PENDING` | Đang chờ validation bất đồng bộ |
| `DISABLED` | Control không tham gia validation/value tổng hợp của parent như control enabled |

`form.valid` là boolean của trạng thái `VALID`, còn `form.invalid` là boolean của trạng thái `INVALID`. Khi `PENDING` hoặc `DISABLED`, không nên suy ra `!invalid` tức “đã xác thực hợp lệ”. Kiểm tra `form.valid` là điều kiện rõ hơn trước khi gửi dữ liệu; bên cạnh đó vẫn phải kiểm tra việc form có quyền submit và trạng thái request nghiệp vụ.

### 7.1. Validator đồng bộ

```ts
const username = new FormControl('', {
  nonNullable: true,
  validators: [
    Validators.required,
    Validators.minLength(3),
    Validators.maxLength(24),
    Validators.pattern(/^[a-zA-Z0-9_]+$/)
  ]
});

username.setValue('a!');
console.log(username.invalid); // true
console.log(username.hasError('minlength')); // true
console.log(username.hasError('pattern'));   // true
```

Một control có thể đồng thời có nhiều lỗi. UI cần ưu tiên lỗi có ích nhất và chỉ hiển thị khi phù hợp (ví dụ `touched` hoặc người dùng đã submit). Khi thêm hay bỏ validator sau khi form đã tạo, phải gọi `updateValueAndValidity()` để tính lại trạng thái.

### 7.2. Validation giữa nhiều trường của FormGroup

Ví dụ xác nhận mật khẩu:

```ts
import {
  AbstractControl,
  FormControl,
  FormGroup,
  ValidationErrors,
  ValidatorFn,
  Validators
} from '@angular/forms';

const passwordsMatch: ValidatorFn = (
  group: AbstractControl
): ValidationErrors | null => {
  const password = group.get('password')?.value;
  const confirm = group.get('confirmPassword')?.value;

  if (typeof password !== 'string' ||
      typeof confirm !== 'string' ||
      !password || !confirm) {
    return null; // Validators.required xử lý trường rỗng.
  }

  return password === confirm
    ? null
    : { passwordMismatch: true };
};

const passwords = new FormGroup({
  password: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required]
  }),
  confirmPassword: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required]
  })
}, { validators: [passwordsMatch] });

passwords.controls.password.setValue('abc12345');
passwords.controls.confirmPassword.setValue('abc123');
console.log(passwords.hasError('passwordMismatch')); // true
```

Validator này trả lỗi lên **FormGroup**, không tự gắn `passwordMismatch` vào control `confirmPassword`. Nếu template muốn hiển thị lỗi ở ngay trường xác nhận, có thể kiểm tra `passwords.hasError('passwordMismatch')` kết hợp `confirmPassword.touched`. Tránh tự gọi `setErrors()` tùy tiện trong validator, vì có thể ghi đè lỗi khác và tạo luồng validation khó dự đoán.

### 7.3. Khi validation hoặc cập nhật giá trị xảy ra?

Mặc định, nhiều thay đổi control được cập nhật theo sự kiện nhập. Với biểu mẫu lớn hoặc cần xác nhận sau khi rời ô, có thể chọn:

```ts
const emailOnBlur = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.email],
  updateOn: 'blur'
});

const passwordOnSubmit = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required],
  updateOn: 'submit'
});
```

`updateOn: 'change' | 'blur' | 'submit'` ảnh hưởng thời điểm Angular cập nhật model/validation theo sự kiện từ view. Nếu cập nhật **bằng code** qua `setValue()`, không nên giả định thao tác đó sẽ chờ blur/submit mới có hiệu lực.

### 7.4. Async validator và trạng thái PENDING

Khi cần kiểm tra tên tài khoản đã tồn tại trên server, có thể dùng `AsyncValidatorFn`. Đây là xác thực giá trị form, khác với HTTP POST tạo tài khoản:

```ts
import { AsyncValidatorFn } from '@angular/forms';
import { catchError, map, of } from 'rxjs';

// api.usernameExists(name) là Observable<boolean> do service cung cấp.
const uniqueUsername = (api: UsernameApi): AsyncValidatorFn =>
  control => {
    const name = String(control.value ?? '').trim();
    if (!name) return of(null);

    return api.usernameExists(name).pipe(
      map(exists => exists ? { usernameTaken: true } : null),
      catchError(() => of({
        usernameCheckUnavailable: true
      }))
    );
  };
```

Trong quá trình async validation, control có thể ở trạng thái `PENDING`; không được hiểu `!form.invalid` là đủ để submit. Khi người dùng đổi giá trị, Angular có thể unsubscribe validation Observable trước để không dùng kết quả đã lỗi thời. Backend vẫn phải kiểm tra tính duy nhất ở lần tạo bản ghi thật, vì nhiều người dùng có thể chọn cùng tên giữa hai thời điểm.

## 8. Disable, enable và payload gửi server

`disable()` và `enable()` ảnh hưởng cả validation lẫn giá trị tổng hợp:

```ts
const form = new FormGroup({
  title: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required]
  }),
  externalId: new FormControl('EXT-1', {
    nonNullable: true
  })
});

form.controls.title.setValue('Đơn hàng mẫu');
form.controls.externalId.disable();

console.log(form.value);
// { title: 'Đơn hàng mẫu' }.

console.log(form.getRawValue());
// { title: 'Đơn hàng mẫu', externalId: 'EXT-1' }.

form.controls.externalId.enable();
```

Khi gọi `disable()`, Angular mặc định có thể phát `valueChanges` và `statusChanges` dù giá trị nội tại không đổi, vì giá trị tổng hợp và trạng thái control thay đổi. Nếu cần tránh emission phụ trong một thao tác reset nội bộ, có thể dùng option `{ emitEvent: false }` và cân nhắc lúc nào cần cập nhật downstream.

**Quy tắc payload:** Tạo DTO theo đúng quyền và hợp đồng API. Nếu `externalId` chỉ để hiển thị và không được phép sửa, không gửi field đó chỉ vì nó có trong `getRawValue()`. Ngược lại, nếu backend cần một mã ổn định trong payload, việc lấy nó từ nguồn nghiệp vụ độc lập (route, store xác thực) có thể an toàn và rõ hơn đọc từ input bị khóa.

## 9. FormArray và FormRecord: khi cấu trúc form thay đổi

`FormGroup` phù hợp khi tập key **được biết trước**. Khi số lượng control thay đổi theo người dùng, dùng `FormArray` hoặc `FormRecord`.

### 9.1. FormArray cho danh sách cùng kiểu

```ts
import { FormArray, FormControl, Validators } from '@angular/forms';

const tags = new FormArray<FormControl<string>>([]);

tags.push(new FormControl('angular', {
  nonNullable: true,
  validators: [Validators.required]
}));

tags.push(new FormControl('rxjs', { nonNullable: true }));

console.log(tags.getRawValue()); // ['angular', 'rxjs']
tags.removeAt(0);
console.log(tags.getRawValue()); // ['rxjs']
```

`FormArray<FormControl<string>>` mô tả danh sách control string. Nếu mỗi phần tử là một nhóm có nhiều trường, có thể dùng `FormArray<FormGroup<...>>`. Với dữ liệu động, nhớ theo dõi identity ổn định trong template để tránh làm mất trạng thái khi thêm/xóa phần tử.

### 9.2. FormRecord cho key động cùng kiểu

```ts
import { FormControl, FormRecord } from '@angular/forms';

const permissions = new FormRecord<FormControl<boolean>>({});

permissions.addControl(
  'canEdit',
  new FormControl(false, { nonNullable: true })
);
permissions.addControl(
  'canReview',
  new FormControl(true, { nonNullable: true })
);

console.log(permissions.getRawValue());
// { canEdit: false, canReview: true }
```

Chọn cấu trúc theo dữ liệu:

| Dữ liệu | Kiểu form |
| --- | --- |
| Biết trước các field email, password | `FormGroup` |
| Danh sách số điện thoại thay đổi độ dài | `FormArray` |
| Một tập key động nhưng mọi giá trị là boolean | `FormRecord` |
| Một form vừa có nhóm cố định vừa có list động | `FormGroup` chứa `FormArray` |

Với FormGroup có cấu trúc thay đổi nhưng key đã được định nghĩa là **tùy chọn**, TypeScript cũng hỗ trợ optional controls. Tránh chọn `UntypedFormGroup` chỉ để né lỗi kiểu; chỉ dùng untyped forms khi thực sự không thể biểu diễn cấu trúc hoặc trong giai đoạn chuyển đổi mã cũ.

## 10. Reactive Forms kết hợp RxJS: valueChanges và statusChanges

`AbstractControl.valueChanges` là Observable phát khi giá trị thay đổi. Nó **không tự phát giá trị ban đầu chỉ vì được subscribe**, vì vậy các luồng cần một snapshot khởi tạo có thể dùng `startWith(control.value)`.

```ts
import {
  debounceTime,
  distinctUntilChanged,
  startWith
} from 'rxjs';

const email = new FormControl('', { nonNullable: true });

const normalizedEmail$ = email.valueChanges.pipe(
  startWith(email.value),
  debounceTime(300),
  distinctUntilChanged()
);
```

Luồng này phù hợp để quan sát giá trị email tương đối ổn định trước khi làm gợi ý hoặc kiểm tra bổ sung. Lưu ý thứ tự operator: với `startWith` **trước** `debounceTime`, ngay cả emission khởi tạo cũng đi qua debounce. Nếu cần hiển thị giá trị đầu ngay lập tức nhưng debounce các lần sau, hãy thiết kế thứ tự hoặc dùng giá trị initial riêng.

Nếu dùng subscription trực tiếp trong component Angular, phải quản lý vòng đời:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

class EmailObserver {
  private readonly destroyRef = inject(DestroyRef);
  readonly email = new FormControl('', { nonNullable: true });

  start(): void {
    this.email.valueChanges.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => {
      console.log('Giá trị email đã ổn định:', value);
    });
  }
}
```

Mã ví dụ giả định `EmailObserver` được Angular tạo trong injection context phù hợp; nếu là class TypeScript tự tạo bằng `new` ngoài DI, `inject(DestroyRef)` sẽ không hợp lệ. Thay vì tạo subscription nhiều lần mỗi khi mở form, chỉ gọi `start()` tại một điểm sở hữu vòng đời rõ ràng.

### Sự kiện của control con và giá trị FormGroup cha

Một điều tinh tế: callback `child.valueChanges` có thể chạy ngay khi child đổi, **trước khi giá trị tổng hợp của parent FormGroup được cập nhật hoàn chỉnh**. Nếu trong callback của control email lại đọc `form.value` để suy ra trạng thái toàn form, ta có nguy cơ quan sát một snapshot cha chưa đồng bộ.

Khi cần phản ứng với giá trị **toàn nhóm**, ưu tiên nghe `form.valueChanges` (hoặc API events phù hợp với phiên bản Angular), rồi xử lý đối tượng giá trị của nhóm:

```ts
const form = new FormGroup({
  email: new FormControl('', { nonNullable: true }),
  consent: new FormControl(false, { nonNullable: true })
});

form.valueChanges.subscribe(groupValue => {
  console.log('Giá trị nhóm đã cập nhật:', groupValue);
});
```

Ở ứng dụng thật, subscription này cũng phải được dọn theo owner. Đừng dùng `distinctUntilChanged()` mặc định trên các object giá trị nhóm rồi kỳ vọng so sánh sâu từng trường: toán tử mặc định dùng equality theo tham chiếu. Có thể `map` ra primitive cần quan tâm hoặc viết comparator rõ ràng.

## 11. Khi form gặp Signals: tránh hai nguồn sự thật

Trong Angular hiện đại, nhiều component đã sử dụng `signal()` và `computed()` cho trạng thái giao diện. Reactive Forms lại có **mô hình trạng thái riêng** do các control quản lý. Cách kết hợp an toàn là xác định ranh giới: **form sở hữu dữ liệu đang nhập**, còn Signal có thể nhận giá trị dẫn xuất để phục vụ template hoặc phần khác của ứng dụng.

### 11.1. Chuyển một luồng thay đổi thành Signal đọc

```ts
import { Component, computed } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import { debounceTime, distinctUntilChanged } from 'rxjs';

@Component({
  selector: 'app-email-preview',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="email-preview">Email</label>
    <input id="email-preview" [formControl]="email" />
    <p>Đã chuẩn hóa: {{ normalizedEmail() }}</p>
  `
})
export class EmailPreviewComponent {
  readonly email = new FormControl('', { nonNullable: true });

  // Một adapter đọc dữ liệu từ form; không có setter riêng.
  readonly emailSignal = toSignal(
    this.email.valueChanges.pipe(
      debounceTime(250),
      distinctUntilChanged()
    ),
    { initialValue: this.email.value }
  );

  readonly normalizedEmail = computed(
    () => this.emailSignal().trim().toLowerCase()
  );
}
```

`toSignal()` subscribe một lần khi được tạo trong injection context của component và tự dọn theo vòng đời mặc định. `emailSignal` ở đây **chỉ đọc**, không phải một nguồn ghi thứ hai cần đồng bộ ngược vào form. `computed` dẫn xuất giá trị chuẩn hóa từ tín hiệu đã được adapter cung cấp.

Vì `debounceTime(250)` làm các emission đến sau thời gian chờ, không dùng `requireSync: true` chỉ để loại `undefined`. Option `initialValue` cung cấp giá trị đầu hợp lý. Nếu cập nhật form bằng `setValue(value, { emitEvent: false })`, adapter không nhận emission; đó là một quyết định có chủ đích và cần được xem xét trong thiết kế luồng dữ liệu.

### 11.2. Không sao chép form sang Signal rồi trở lại bằng hai effect

```ts
// Anti-pattern minh họa, không nên triển khai:
// effect(() => form.controls.email.setValue(emailSignal()));
// form.controls.email.valueChanges.subscribe(v => emailSignal.set(v));
```

Hai đường ghi có thể lặp, làm nhảy con trỏ input, gây validation thừa hoặc khiến ai là nguồn sự thật trở nên không rõ. Nếu form đang chỉnh một bản nháp nhận từ store/Signal, hãy **khởi tạo hoặc reset form ở ranh giới sự kiện rõ ràng** (mở form, đổi bản ghi), sau đó dùng form làm nguồn của draft cho tới khi người dùng submit hoặc hủy. Nếu cần đồng bộ hai chiều liên tục, phải định nghĩa ownership, so sánh giá trị và chính sách `emitEvent`/cleanup cẩn thận thay vì gắn hai effect đối xứng.

### 11.3. NgRx: gửi hành động khi submit, không dispatch mọi phím gõ mặc định

Với một form đăng ký, các phím đang nhập thường là **local draft state**. Sau khi user submit hợp lệ, có thể dispatch một action NgRx hoặc gọi facade:

```ts
onSubmit(): void {
  this.form.markAllAsTouched();
  if (!this.form.valid) return;

  const draft = this.form.getRawValue();
  this.store.dispatch(profileSaveRequested({ draft }));
}
```

Đoạn ví dụ giả định component đã inject NgRx `Store` và khai báo action `profileSaveRequested`. Nó nhấn mạnh **ranh giới nghiệp vụ ở hành động submit**, không bắt buộc cập nhật toàn bộ Store theo từng ký tự người dùng gõ. Nếu sản phẩm có autosave, đó là luồng khác cần chính sách debounce, hủy request cũ, lỗi và lưu draft phù hợp.

## 12. Kiểm thử typed Reactive Forms

Unit test có thể kiểm tra FormControl/FormGroup **không cần DOM**, sau đó integration test component xác minh template và hành vi submit. Những bài test đặc biệt có giá trị là nullability, validation, enable/disable và việc phân biệt `value` với `getRawValue()`.

### 12.1. `FormControl` nullable và nonNullable

```ts
import { FormControl, FormGroup, Validators } from '@angular/forms';

describe('FormControl nullability', () => {
  it('reset nullable control về null', () => {
    const age = new FormControl<number | null>(18);
    age.setValue(25);
    age.reset();
    expect(age.value).toBeNull();
  });

  it('reset nonNullable control về giá trị khởi tạo', () => {
    const name = new FormControl('Bình', { nonNullable: true });
    name.setValue('Mai');
    name.reset();
    expect(name.value).toBe('Bình');
  });

  it('validator kiểm tra nghiệp vụ, không chỉ kiểm tra kiểu', () => {
    const quantity = new FormControl(1, {
      nonNullable: true,
      validators: [Validators.min(1)]
    });
    quantity.setValue(0);
    expect(quantity.hasError('min')).toBeTrue();
    quantity.setValue(2);
    expect(quantity.valid).toBeTrue();
  });
});
```

### 12.2. `FormGroup.value` thiếu disabled controls

```ts
describe('FormGroup raw value', () => {
  it('giữ field disable trong getRawValue', () => {
    const form = new FormGroup({
      name: new FormControl('An', { nonNullable: true }),
      externalId: new FormControl('EXT-7', { nonNullable: true })
    });

    form.controls.externalId.disable();

    expect(form.value).toEqual({ name: 'An' });
    expect(form.getRawValue()).toEqual({
      name: 'An',
      externalId: 'EXT-7'
    });
  });

  it('patchValue chỉ sửa trường được truyền', () => {
    const form = new FormGroup({
      name: new FormControl('An', { nonNullable: true }),
      email: new FormControl('an@example.com', { nonNullable: true })
    });

    form.patchValue({ name: 'Mai' });

    expect(form.getRawValue()).toEqual({
      name: 'Mai',
      email: 'an@example.com'
    });
  });
});
```

### 12.3. Integration test component submit

```ts
import { TestBed } from '@angular/core/testing';
import { RegistrationFormComponent } from './registration-form.component';

describe('RegistrationFormComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [RegistrationFormComponent]
    }).compileComponents();
  });

  it('không hợp lệ khi thiếu họ tên/email', () => {
    const fixture = TestBed.createComponent(RegistrationFormComponent);
    const component = fixture.componentInstance;

    expect(component.form.invalid).toBeTrue();
    component.onSubmit();

    expect(component.form.controls.fullName.touched).toBeTrue();
    expect(component.form.controls.email.touched).toBeTrue();
  });

  it('nhận payload đúng kiểu khi dữ liệu hợp lệ', () => {
    const fixture = TestBed.createComponent(RegistrationFormComponent);
    const component = fixture.componentInstance;

    component.form.setValue({
      fullName: 'Nguyễn An',
      email: 'an@example.com',
      age: null,
      newsletter: true
    });

    expect(component.form.valid).toBeTrue();
    expect(component.form.getRawValue()).toEqual({
      fullName: 'Nguyễn An',
      email: 'an@example.com',
      age: null,
      newsletter: true
    });
  });
});
```

Test này chưa kiểm chứng việc gọi API vì ví dụ component chỉ `console.log()`. Khi kết nối một facade thật, hãy mock service/Store và assert **đúng một lần gửi dữ liệu sau submit hợp lệ**, đồng thời kiểm tra pending, lỗi server và chống bấm gửi lặp. Những lỗi runtime của custom ControlValueAccessor hoặc HTML input nên được kiểm tra bằng integration test thực tế, vì type annotation của FormControl không tự kiểm tra mọi đường dữ liệu ngoài.

## 13. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| `new FormControl('')` nhưng giả định `value` luôn string | `reset()` có thể cho `null` | Dùng `nonNullable` nếu null không có ý nghĩa; nếu không, xử lý nullable |
| Khai báo `FormGroup<MyValue>` với các field primitive | Generic không phải map các control | Khai báo `FormGroup<{ x: FormControl<T> }>` |
| Dùng `form.value` làm DTO đầy đủ | Control disabled có thể bị thiếu | Chọn `getRawValue()` khi thực sự cần toàn bộ field |
| Dùng `getRawValue()` rồi gửi tất cả lên server | Có thể gửi cả field chỉ đọc/không có quyền | Ánh xạ payload theo hợp đồng API và kiểm tra quyền server |
| Dùng `setValue` để cập nhật chỉ một field | Thiếu cấu trúc, lỗi kiểu/runtime | Dùng `patchValue` cho cập nhật một phần |
| Dùng `patchValue` để xác nhận payload API đã đầy đủ | Dữ liệu thiếu vẫn bị chấp nhận | Parse/validate input trước khi nạp dữ liệu |
| Chỉ kiểm tra `!form.invalid` khi submit | `PENDING` không phải `VALID` | Dùng `form.valid` và trạng thái submit riêng |
| Dùng `Validators.required` để suy kiểu non-null | TypeScript không được thu hẹp tự động | Khai báo kiểu đúng và dùng `nonNullable` khi phù hợp |
| Quên `ReactiveFormsModule` ở standalone component | Các directive form không hoạt động như mong muốn | Import `ReactiveFormsModule` |
| Subscribe `valueChanges` ở nhiều nơi mà không cleanup | Rò rỉ subscription hoặc xử lý lặp | `takeUntilDestroyed()`, `AsyncPipe` hoặc `toSignal()` một lần |
| Mirror form ↔ Signal bằng hai effect | Hai nguồn sự thật, vòng cập nhật | Xác định form là draft owner; chuyển dữ liệu qua ranh giới rõ |
| Đặt timeout thực trong test debounce | Test chậm và không quyết định | Dùng fake time hoặc RxJS `TestScheduler` |
| Dùng type `number` để tin input luôn là số dương | Không bảo đảm validation nghiệp vụ | Dùng validator và kiểm tra server |

## 14. Bài thực hành: form tạo yêu cầu đặt thuê

Một màn hình Angular có form đăng ký thuê thiết bị với các field:

- `customerName`: chuỗi bắt buộc, tối thiểu 2 ký tự, không nullable.
- `email`: chuỗi bắt buộc, đúng định dạng email, không nullable.
- `durationDays`: số nguyên từ 1 đến 30, giá trị mặc định 1.
- `pickupDate`: chuỗi định dạng ngày `YYYY-MM-DD` hoặc `null` khi chưa chọn.
- `includeInsurance`: boolean mặc định false.
- `notes`: chuỗi tùy chọn, mặc định rỗng.

Giá cơ bản là **50.000 xu/ngày**; nếu chọn bảo hiểm, cộng thêm **10.000 xu/ngày**. Giá dự kiến chỉ phục vụ UI, không phải giá server đã xác nhận. Form chưa được gửi đến endpoint nào cho tới khi user bấm nút xác nhận.

**Yêu cầu:**

1. Khai báo `FormGroup<TControls>` với kiểu của từng `FormControl` đúng ý nghĩa, đặc biệt `pickupDate: FormControl<string | null>`.
2. Hiển thị validation khi trường đã touched hoặc sau lần submit không hợp lệ; sử dụng `Validators.required`, `min`, `max` và một validator số nguyên cho `durationDays`.
3. Dùng `setValue()` cho một bộ dữ liệu đầy đủ và `patchValue()` để chỉ thay ghi chú. Kiểm tra `reset()` với các trường nonNullable.
4. Nếu `notes` bị disable theo nghiệp vụ, so sánh kết quả `form.value` và `form.getRawValue()`. Quyết định field nào thực sự được phép đi vào payload API.
5. Tạo một **giá trị dẫn xuất** của tổng tiền dự kiến (có thể dùng `valueChanges` + RxJS/`toSignal()` + `computed()`), không duy trì hai writable state giá tiền và số ngày.
6. Viết unit test cho giá trị mặc định, nullability, validation, chuyển chọn bảo hiểm, reset và submit khi `PENDING`/`INVALID`.

**Dữ kiện tự đối chiếu:** thuê 3 ngày không bảo hiểm có giá dự kiến `3 × 50.000 = 150.000` xu; với bảo hiểm là `3 × (50.000 + 10.000) = 180.000` xu. Nếu `durationDays = 0` hoặc `31`, form không hợp lệ. Nếu chưa chọn ngày nhận, `pickupDate` có thể là `null` về mặt kiểu, nhưng cần quyết định nó có bắt buộc trước khi submit hay không.

**Lưu ý nghiệp vụ:** số tiền server xác nhận sau khi tính thuế, ưu đãi hoặc điều kiện thuê có thể khác số dự kiến ở client. Backend vẫn phải validate ngày, số lượng và các điều kiện thanh toán; typed Reactive Forms không phải ranh giới bảo mật.

## 15. Checklist trước khi triển khai biểu mẫu

1. **Đã khai báo loại control phù hợp?** `FormControl<T>` cho trường đơn, `FormGroup<TControls>` cho nhóm, `FormArray`/`FormRecord` cho cấu trúc động.
2. **Null có ý nghĩa nghiệp vụ không?** Dùng `nonNullable` khi thật sự cần; đừng xóa `null` khỏi type chỉ để né guard.
3. **Đã phân biệt form model và DTO?** Generic của FormGroup là bản đồ control, không phải type của payload thô.
4. **Có xét disabled controls?** `form.value` có thể thiếu key; `getRawValue()` gồm cả key disabled.
5. **Dùng đúng phương thức cập nhật?** `setValue` cho đầy đủ, `patchValue` cho một phần, `reset` cho đặt lại giá trị và trạng thái.
6. **Validation và type đã tách bạch?** Kiểm tra required, giới hạn, định dạng và quy tắc server ngay cả khi type đã đúng.
7. **Có xử lý PENDING?** Async validator chưa xong thì chưa thể khẳng định form hợp lệ.
8. **Có hiểu thời điểm emission?** `valueChanges` là RxJS stream; cân nhắc `startWith`, `debounceTime`, `updateOn` và các option `emitEvent`.
9. **Vòng đời subscription đã được quản lý?** Dùng `AsyncPipe`, `takeUntilDestroyed` hoặc `toSignal` tại owner phù hợp.
10. **Có tránh hai nguồn sự thật?** Giữ form làm chủ draft, chỉ dẫn xuất/đọc bằng Signals nếu cần; submit mới gửi action nghiệp vụ.
11. **Component standalone đã import ReactiveFormsModule?** Đảm bảo directive được cung cấp tại đúng scope.
12. **Đã kiểm thử trạng thái cốt lõi?** Nullability, reset, disabled, validation, form values và luồng submit.

## Kết luận

Reactive Forms giúp biểu mẫu Angular có **mô hình trạng thái được khai báo tường minh và kiểm thử được**. `FormControl<T>` quản lý một giá trị và trạng thái của nó; `FormGroup<TControls>` tổ chức các control thành một cấu trúc có kiểu. Hai chi tiết không được bỏ qua là **nullability của `FormControl`** và **giá trị `Partial` của `FormGroup.value` khi có disabled controls**. Khi cần payload đầy đủ, dùng `getRawValue()` có chủ đích và ánh xạ lại theo hợp đồng API. Kết hợp validator, `valueChanges`/`statusChanges`, RxJS và Signals tại đúng ranh giới sẽ giữ dữ liệu nhất quán, tránh subscription thừa và cho phép kiểm thử rõ ràng từng chuyển đổi trạng thái trong ứng dụng Angular.

## Tham khảo

- Angular — [Reactive forms](https://angular.dev/guide/forms/reactive-forms): tổ chức biểu mẫu, liên kết template và validation.
- Angular — [Strictly typed reactive forms](https://angular.dev/guide/forms/typed-forms): nullability, FormGroup, FormArray, FormRecord và FormBuilder.
- Angular — [FormControl API](https://angular.dev/api/forms/FormControl): giá trị, trạng thái, reset và options.
- Angular — [FormGroup API](https://angular.dev/api/forms/FormGroup): typed controls, `value`, `getRawValue()` và các API cập nhật.
- Angular — [RxJS interop with Angular signals](https://angular.dev/ecosystem/rxjs-interop): `toSignal()` và quản lý vòng đời subscription.
