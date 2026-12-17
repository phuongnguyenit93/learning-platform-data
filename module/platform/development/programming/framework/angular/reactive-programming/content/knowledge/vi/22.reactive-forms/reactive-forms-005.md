# Async validator và cách xử lý kết quả đến muộn

Người dùng đang đăng ký tài khoản trong một ứng dụng Angular. Khi họ nhập tên `'anna'`, ứng dụng gọi API kiểm tra tên đã có người dùng chưa. Trong khi máy chủ chưa trả lời, họ đổi thành `'annabelle'`. Nếu kết quả dành cho `'anna'` đến muộn và được gán vào form đang chứa `'annabelle'`, giao diện có thể báo sai “Tên đã được sử dụng”. Trường hợp ngược lại cũng nguy hiểm: kết quả *còn trống* của tên cũ làm biểu mẫu hiện tại được xem là hợp lệ.

**Async validator** giải bài toán kiểm tra dựa trên dữ liệu bất đồng bộ, như kiểm tra tên đăng nhập, mã ưu đãi, mã nhân viên hoặc tổ hợp dữ liệu phải đối chiếu server. Nhưng thiết kế đúng không chỉ là “gọi GET trong validator”. Phải xác định **snapshot giá trị được kiểm tra**, **trạng thái `PENDING`**, **cách hủy lượt kiểm tra cũ**, **đường đi của lỗi HTTP**, và **tính đúng đắn cuối cùng tại thời điểm lưu trên backend**.

Bài thuộc chương **Biểu mẫu phản ứng** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi mô-đun là tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Chủ đề trực tiếp: **“Async validator và cách xử lý kết quả đến muộn”**. Bài cung cấp lý thuyết, code Angular, sơ đồ timeline, bảng quyết định, kiểm thử và thực hành tự đối chiếu.

Sau khi học, bạn có thể:

- Viết đúng `AsyncValidatorFn` trả `Observable<ValidationErrors | null>` hoặc `Promise<ValidationErrors | null>`.
- Hiểu khác biệt giữa `VALID`, `INVALID`, `PENDING` và `DISABLED`; biết khi nào Angular chạy async validator.
- Đặt khoảng chờ bằng `timer` trong từng lượt validate mà vẫn giữ được cơ chế hủy.
- Giải thích vì sao `debounceTime` đặt trên `of(value)` hoặc `valueChanges` bên trong validator dễ sai mục đích.
- Hiểu Angular ngừng theo dõi lượt validate cũ khi control đổi, và giới hạn cancellation của Promise.
- Không dùng `setErrors` trong callback HTTP của validator để sửa trực tiếp control.
- Viết UI chính xác khi đang kiểm tra, tên trùng, lỗi mạng hoặc người dùng submit giữa lúc `PENDING`.
- Kiểm thử input đổi nhanh A → B, request A bị hủy, Promise A đến muộn và kết quả B được giữ nguyên.
- Phân biệt kiểm tra tính khả dụng phía client với ràng buộc duy nhất phải được **server bảo đảm** ở thời điểm lưu.

## 1. Vì sao validator đồng bộ không đủ?

Validator đồng bộ nhận giá trị hiện tại và trả ngay kết quả. Ví dụ tên đăng nhập phải có từ 3–20 ký tự và chỉ chứa chữ, số, dấu gạch dưới có thể kiểm tra ngay trên client:

~~~typescript
import {
  FormControl,
  Validators,
} from '@angular/forms';

const username = new FormControl('', {
  nonNullable: true,
  validators: [
    Validators.required,
    Validators.minLength(3),
    Validators.maxLength(20),
    Validators.pattern(/^[a-zA-Z][a-zA-Z0-9_]{2,19}$/),
  ],
});

username.setValue('a');
console.log(username.invalid); // true: chưa đủ ký tự.

username.setValue('angular_user');
console.log(username.valid); // true nếu chỉ có sync validators.
~~~

Nhưng “Tên `angular_user` đã tồn tại trên server chưa?” không thể được xác định chỉ từ `Validators.pattern`. Cần hỏi API. Async validator tham gia **hệ thống validation của Angular Forms**, thay vì để một HTTP subscription bên ngoài tự động gọi `control.setErrors(...)`.

### Ví dụ hợp đồng API

Giả sử backend hỗ trợ:

~~~text
GET /api/users/availability?username=anna

HTTP 200
{ "available": false }

GET /api/users/availability?username=annabelle

HTTP 200
{ "available": true }
~~~

Một lần kiểm tra thành công trả boolean `available`. HTTP 503 hay dữ liệu không đúng hợp đồng **không đồng nghĩa** tên trống hoặc tên trùng; ứng dụng cần chính sách lỗi riêng.

| Input | Kiểm tra sync | Có nên gọi async? | Trạng thái mong muốn |
|---|---|---|---|
| `''` | required sai | Không | `INVALID` |
| `'ab'` | minLength sai | Không | `INVALID` |
| `'anna'` | sync đúng | Có | `PENDING` → `INVALID` nếu server trả available=false |
| `'annabelle'` | sync đúng | Có | `PENDING` → `VALID` nếu server trả available=true |
| `'anna!'` | pattern sai | Không | `INVALID` |
| `'anna'`, HTTP 503 | sync đúng | Có | Xử lý lỗi theo chính sách sản phẩm; không giả là available |

**Nguyên tắc:** dữ liệu được server biết nên cần kiểm tra bất đồng bộ; dữ liệu có thể kiểm tra cục bộ thì dùng validator đồng bộ trước để tránh gửi request không cần thiết.

## 2. Giao diện AsyncValidatorFn và ngữ nghĩa của ValidationErrors

Angular Forms cung cấp `AsyncValidatorFn`, nhận một `AbstractControl` và trả kết quả bất đồng bộ:

~~~typescript
import type {
  AbstractControl,
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';
import type { Observable } from 'rxjs';

// Mô tả kiểu tư duy đơn giản hóa:
type MyAsyncValidator = (
  control: AbstractControl
) => Promise<ValidationErrors | null>
  | Observable<ValidationErrors | null>;
~~~

API thực cho phép cả Promise và Observable, và các type của framework có thể sử dụng những kiểu rộng hơn cho khả năng tương thích. **Giá trị kết quả** vẫn phải tuân thủ:

- `null`: validator **không tìm thấy lỗi của chính nó**.
- `{ usernameTaken: true }`: validator phát hiện một lỗi với khóa `usernameTaken`.
- `{ availabilityCheckFailed: true }`: kiểm tra không hoàn tất được và theo chính sách *fail closed*, form chưa được phép submit.
- `{ reservedName: { reason: 'system' } }`: payload lỗi có thể là object; UI truy cập bằng `hasError('reservedName')`.

~~~typescript
import type {
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';
import { of } from 'rxjs';

const alwaysFree: AsyncValidatorFn = () => {
  return of<ValidationErrors | null>(null);
};

const alwaysTaken: AsyncValidatorFn = () => {
  return of<ValidationErrors>({
    usernameTaken: true,
  });
};
~~~

`AsyncValidatorFn` không trả `boolean` mang nghĩa available. `true` không phải cách tiêu chuẩn để báo “tên hợp lệ”; Angular kỳ vọng `null` hoặc object chứa lỗi.

### Validator là phép kiểm tra, không phải nơi ra lệnh thay đổi FormControl

Không nên làm thế này:

~~~typescript
// PHẢN VÍ DỤ:
const badValidator: AsyncValidatorFn = (control) => {
  http.get<{ available: boolean }>('/api/users/availability', {
    params: { username: String(control.value) },
  }).subscribe(({ available }) => {
    // Sai: callback tự sửa errors từ ngoài cơ chế validation.
    control.setErrors(available ? null : { usernameTaken: true });
  });

  // Sai: không trả luồng kết quả validation.
  return of(null);
};
~~~

**Vì sao sai?** Validator đã trả `of(null)` và báo xong, trong khi subscription HTTP còn chạy độc lập. Kết quả cũ có thể gọi `setErrors` sau khi người dùng thay giá trị, ghi đè trạng thái của lượt kiểm tra mới; request cũng không được Angular Forms quản lý qua kết quả Observable trả về. Thậm chí không nhất thiết cần một vòng lặp để tạo bug — chỉ một callback đến muộn là đủ.

**Đúng:** *return* Observable HTTP (hoặc Observable gồm timer + HTTP); Angular Forms sở hữu việc subscribe/unsubscribe theo vòng đời validation.

## 3. Các trạng thái VALID, INVALID, PENDING và DISABLED

Một `AbstractControl` có `status` trong các giá trị:

| Trạng thái | Ý nghĩa | UI nên làm gì? |
|---|---|---|
| `VALID` | Những validation đã chạy không còn báo lỗi; không pending | Có thể xét bước submit, nhưng vẫn phải kiểm tra trạng thái toàn form |
| `INVALID` | Có ít nhất một lỗi đồng bộ/bất đồng bộ được nhận | Hiển thị thông báo phù hợp sau touched/dirty hoặc submit |
| `PENDING` | Đang đợi validation bất đồng bộ | Hiển thị đang kiểm tra, không cho gửi command đòi hỏi đã xác minh |
| `DISABLED` | Control bị vô hiệu hóa, không tham gia validation và giá trị thông thường của form | Không đồng nhất với `VALID`; xử lý theo UX |

~~~typescript
import { FormControl, Validators } from '@angular/forms';
import type { AsyncValidatorFn } from '@angular/forms';

declare const usernameAvailable: AsyncValidatorFn;

const username = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.minLength(3)],
  asyncValidators: [usernameAvailable],
});

username.setValue('ab');
// Đồng bộ minLength thất bại, thường không chạy async.
console.log(username.status); // INVALID.

username.setValue('anna');
// Sync pass; bắt đầu async validation.
console.log(username.pending); // true trong thời gian chờ kết quả.
~~~

Angular chỉ chạy async validation cho control sau khi những validation đồng bộ cần thiết **đã qua**. Nếu async validator trả Observable chưa hoàn tất, control có thể ở `PENDING` kéo dài. Khi async validation hoàn tất, lỗi được hợp nhất theo hợp đồng Angular, và status chuyển tương ứng.

**Quan trọng với nhiều async validator:** mỗi validator phải **phát kết quả và hoàn tất**. Một Observable vô hạn có thể khiến `PENDING` không kết thúc, đặc biệt khi nhiều validator cùng tham gia. `statusChanges` là Observable hữu ích để quan sát chuyển đổi trạng thái; `control.pending` là property đọc đồng bộ.

### FormGroup kế thừa tình trạng đang chờ từ control con

~~~typescript
import { FormControl, FormGroup } from '@angular/forms';

const form = new FormGroup({
  username,
  displayName: new FormControl('', { nonNullable: true }),
});

const blocked = form.invalid || form.pending;
// Không gửi lệnh tạo tài khoản khi chưa xác minh username.
~~~

Nếu form pending thì `form.valid` là false nhưng `form.invalid` **cũng có thể là false** khi status là `PENDING`. Vì vậy, để khóa nút Submit, không chỉ kiểm tra `form.invalid`; cách dễ hiểu là `form.invalid || form.pending` hoặc `!form.valid` (và các điều kiện saving, chính sách disabled/submit của ứng dụng).

## 4. Điều gì xảy ra khi A đang kiểm tra mà người dùng đổi sang B?

Hãy xét diễn tiến:

~~~mermaid
sequenceDiagram
  participant U as Người dùng
  participant C as FormControl
  participant V as Async validator
  participant H as HttpClient
  participant API as Server

  U->>C: setValue("anna")
  C->>V: Validate snapshot A
  V->>H: GET availability(A)
  H->>API: Request A

  U->>C: setValue("annabelle")
  C->>V: Hủy subscription validation A
  C->>V: Validate snapshot B
  V->>H: GET availability(B)
  H->>API: Request B
  API-->>H: Kết quả B: available=true
  H-->>V: ValidationErrors=null
  V-->>C: B VALID
~~~

Trong một chuỗi validation thông thường, khi value đổi, Angular Forms thay lượt async validation đang chạy bằng lượt mới, **unsubscribe Observable của lượt trước**. Nếu Observable được trả về có inner `HttpClient`, unsubscribe thường hủy HTTP đang chờ phía client. Quan trọng hơn, kết quả A từ subscription cũ **không còn là kết quả validation của control B**.

### Ba lớp “hủy” khác nhau

1. **Bỏ đăng ký kết quả:** Angular không nhận kết quả từ Observable validator cũ sau unsubscribe.
2. **Hủy công việc I/O:** nguồn có hỗ trợ teardown (như `HttpClient`) sẽ cố hủy request đang chờ. Một Promise không tự dừng chỉ vì consumer không còn lắng nghe.
3. **Hủy xử lý tại server:** không được bảo đảm. Server có thể đã nhận và hoàn tất kiểm tra A; client không có quyền đòi hỏi backend rollback chỉ nhờ unsubscribe.

Chỉ có (1) luôn là mục tiêu quan trọng để tránh lỗi kết quả đến muộn của form; (2) là tối ưu tài nguyên; (3) phụ thuộc hợp đồng server. Với async validator, **tuyệt đối không tự ghi side effect vào control từ Promise/HTTP cũ**, vì sẽ đi vòng qua cơ chế bảo vệ ở (1).

### Timeline cụ thể

| Mốc tương đối | Sự kiện | Trạng thái/ý nghĩa |
|---|---|---|
| t=0 ms | Người dùng nhập `'anna'` (sync hợp lệ) | Async validator A bắt đầu, control `PENDING` |
| t=150 ms | Timer chờ 350 ms của A chưa hết | Chưa có GET A |
| t=220 ms | Người dùng đổi thành `'annabelle'` | Validator A unsubscribe; timer A bị hủy |
| t=570 ms | Timer 350 ms của B hết | GET B bắt đầu |
| t=680 ms | Server trả `available=true` cho B | Validator B phát `null` rồi complete, `VALID` |
| t=730 ms | Một tác vụ cũ A ngoài Observable vẫn trả kết quả | Không được tự gọi `setErrors` cho control B |

Nếu A đã vượt qua timer và GET A đang pending, việc đổi sang B sẽ unsubscribe chuỗi `timer → HTTP`, thường hủy GET A trên client. Dữ liệu HTTP về sau của A không được gán qua validator cũ.

## 5. Cách debounce đúng bên trong AsyncValidatorFn: timer rồi HTTP

Một lỗi phổ biến là mang pipeline tìm kiếm `debounceTime → distinctUntilChanged → switchMap` vào validator mà không nhận ra **đặc điểm vòng đời của mỗi lần validate**.

### Sai lầm 1: of(value).pipe(debounceTime(...))

~~~typescript
import { debounceTime, of } from 'rxjs';

// DỄ SAI: of(value) phát đồng bộ rồi hoàn tất ngay.
const misguided: AsyncValidatorFn = (control) =>
  of(String(control.value)).pipe(
    debounceTime(350),
    // ... gọi HTTP sau đây ...
  );
~~~

`debounceTime` thường **xả emission đang giữ khi source hoàn tất**. `of(value)` phát và complete ngay, nên bạn có thể không nhận khoảng chờ 350 ms như mong muốn. **Không dùng mẫu này để khẳng định đã debounce request.**

### Sai lầm 2: subscribe control.valueChanges trong validator

~~~typescript
// PHẢN VÍ DỤ:
const misguidedAgain: AsyncValidatorFn = (control) =>
  control.valueChanges.pipe(
    debounceTime(350),
    // ... HTTP ...
  );
~~~

Validator được gọi **vì control đang cần kiểm tra giá trị hiện tại**. Observable `valueChanges` chỉ phát khi có thay đổi tiếp theo; nếu người dùng dừng gõ, lượt validator đang chạy có thể không nhận emission nào và control cứ `PENDING`. Thêm `take(1)` có thể hoàn tất nhưng lại kiểm tra **giá trị lần kế tiếp**, không phải snapshot của lượt được gọi.

### Đúng: snapshot + timer + switchMap

~~~typescript
import {
  AbstractControl,
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import {
  catchError,
  map,
  of,
  switchMap,
  timer,
} from 'rxjs';

interface AvailabilityResponse {
  available: boolean;
}

export function usernameAvailabilityValidator(
  http: HttpClient,
): AsyncValidatorFn {
  return (control: AbstractControl) => {
    const input: unknown = control.value;

    // FormControl mong đợi string; phòng vệ khi runtime sai hợp đồng.
    if (typeof input !== 'string') {
      return of<ValidationErrors>({ invalidInputType: true });
    }

    const username = input.trim().toLowerCase();

    // Sync required/pattern có nhiệm vụ chặn giá trị không hợp lệ.
    // Guard bổ sung để validator tự chứa.
    if (username.length < 3) {
      return of<ValidationErrors | null>(null);
    }

    return timer(350).pipe(
      switchMap(() =>
        http.get<AvailabilityResponse>(
          '/api/users/availability',
          { params: { username } }
        )
      ),
      map((response): ValidationErrors | null => {
        if (typeof response?.available !== 'boolean') {
          return { availabilityCheckFailed: true };
        }

        return response.available
          ? null
          : { usernameTaken: true };
      }),
      catchError(() =>
        of<ValidationErrors>({
          availabilityCheckFailed: true,
        })
      )
    );
  };
}
~~~

Điều quan trọng:

- `username` được **chụp một lần** khi Angular gọi validator. Callback HTTP không đọc lại `control.value` sau `timer`, nên không có nguy cơ gửi query khác với lượt validation ban đầu.
- `timer(350)` phát một lần sau 350 ms rồi hoàn tất; `switchMap` tạo một GET và chuỗi hoàn tất khi GET hoàn tất. Đây là **một Observable hữu hạn**.
- Angular hủy Observable khi value mới làm lượt validator cũ trở nên không còn hợp lệ; timer và inner HTTP được teardown.
- `map` trả `null` nếu tên trống, hoặc object `{usernameTaken:true}` nếu tên đã dùng.
- Lỗi mạng hoặc dữ liệu trả không đúng hợp đồng được chuyển thành `availabilityCheckFailed` theo chính sách **fail closed** của ví dụ; không giả rằng tên trống.
- Không tự gọi `control.setErrors`, `markAsPending` hoặc `subscribe` trong validator.

### Cân nhắc phép chuẩn hóa

Ví dụ dùng `trim().toLowerCase()` vì hợp đồng API giả định **tên đăng nhập không phân biệt hoa/thường**. Nếu backend phân biệt case, không được đổi case tùy tiện. Nếu client cho phép khoảng trắng trong một số identifier, cũng không được tự `trim` làm đổi ý nghĩa.

Khi kiểm tra tên duy nhất, **backend phải sử dụng cùng quy tắc canonical hóa và chỉ mục ràng buộc duy nhất**. Việc client gửi `'Anna'` dưới dạng `'anna'` nhưng server lại so case-sensitive có thể khiến cả validation lẫn thao tác tạo tài khoản bị mâu thuẫn.

## 6. Lỗi mạng: fail closed hay fail open?

Câu hỏi “Nếu API kiểm tra availability bị lỗi thì trả `null` hay ValidationErrors?” là **quyết định nghiệp vụ**, không chỉ là sở thích về RxJS.

| Chính sách | Khi GET bị lỗi | Ưu điểm | Rủi ro |
|---|---|---|---|
| **Fail closed** | `{availabilityCheckFailed:true}` → `INVALID` | Không cho submit khi chưa xác minh, thông báo rõ | Có thể chặn form lâu nếu API phụ bị gián đoạn |
| **Fail open** | `null` → tạm coi validator không có lỗi | Người dùng có thể tiếp tục nhập/submit | Không có nghĩa tên thực sự available; backend **bắt buộc** kiểm tra lại |
| **Tách tình trạng dịch vụ riêng** | Validator và UI có trạng thái kiểm tra đặc biệt | UX linh hoạt, có nút thử lại | Cần thiết kế trạng thái và command kỹ hơn |

Với tên đăng nhập duy nhất, ví dụ chọn fail closed. UI hiển thị “Không thể xác minh, thử lại” thay vì “Tên đã có người dùng”, vì đây là hai điều khác nhau.

~~~typescript
import { of } from 'rxjs';
import { catchError } from 'rxjs/operators';

// Trong Observable HTTP của validator:
catchError(() =>
  of({ availabilityCheckFailed: true })
);
~~~

Nếu sản phẩm chọn fail open, vẫn phải ghi rõ **validation phía client chỉ là kiểm tra sơ bộ**. Không cho phép tạo hai tài khoản trùng tên vì API kiểm tra gặp sự cố; database/backend phải đảm bảo uniqueness trong transaction ghi.

### Tại sao không retry vô hạn?

Một validator có thể được gọi rất nhiều lần khi người dùng gõ. Nếu mỗi lần tự retry vô hạn, form có thể `PENDING` lâu, tạo tải lên backend và gây khó hiểu. Nếu cần retry, hãy dùng số lần hữu hạn, delay phù hợp, phân loại lỗi đáng thử lại và để cơ chế unsubscribe hủy toàn bộ chuỗi khi control đổi.

Với HTTP 401/403, tránh retry mù quáng: auth/session đã có vấn đề, cần xử lý phiên theo chính sách. Với HTTP 429, tôn trọng giới hạn tốc độ và chính sách `Retry-After` nếu backend cung cấp.

## 7. Component Angular hoàn chỉnh: form đăng ký với trạng thái PENDING

Ví dụ độc lập dưới đây sử dụng:

- `FormControl<string>` typed và `nonNullable`.
- `Validators.required`, độ dài và `pattern` để chặn đầu vào không hợp lệ trước khi gọi API.
- `usernameAvailabilityValidator(http)` trả Observable có `timer(350)`/`HttpClient`.
- Một `FormGroup` làm nguồn chân lý của dữ liệu nhập.
- Template đọc `username.pending`, `hasError(...)` và `form.valid`; không tạo writable Signal duplicate cho username.
- Một **command submit riêng** với backend kiểm tra uniqueness lần cuối.

Giả sử backend có `GET /api/users/availability?username=...` và `POST /api/users`. API POST trả `{id, username}`, hoặc HTTP 409 nếu tên bị đăng ký bởi người khác giữa validation và submit.

~~~typescript
import {
  ChangeDetectorRef,
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  usernameAvailabilityValidator,
} from './username-availability.validator';

interface CreatedUser {
  id: string;
  username: string;
}

@Component({
  selector: 'app-register-account',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()" novalidate>
      <label for="username">Tên đăng nhập</label>
      <input
        id="username"
        type="text"
        autocomplete="username"
        formControlName="username"
        [readOnly]="saving()"
        [attr.aria-invalid]="username.invalid && (username.touched || username.dirty)"
        aria-describedby="username-help"
      />

      <p id="username-help">
        3–20 ký tự, bắt đầu bằng chữ cái;
        chỉ dùng chữ, số và dấu gạch dưới.
      </p>

      @if (username.pending) {
        <p role="status">Đang kiểm tra tên đăng nhập...</p>
      } @else if (username.touched || username.dirty) {
        @if (username.hasError('required')) {
          <p role="alert">Hãy nhập tên đăng nhập.</p>
        } @else if (
          username.hasError('minlength')
          || username.hasError('maxlength')
          || username.hasError('pattern')
        ) {
          <p role="alert">Tên không đúng định dạng quy định.</p>
        } @else if (username.hasError('usernameTaken')) {
          <p role="alert">Tên đăng nhập đã được sử dụng.</p>
        } @else if (username.hasError('availabilityCheckFailed')) {
          <p role="alert">
            Chưa kiểm tra được tên. Hãy thử lại.
          </p>
          <button
            type="button"
            (click)="retryUsernameCheck()"
          >
            Kiểm tra lại
          </button>
        }
      }

      <button
        type="submit"
        [disabled]="!form.valid || saving()"
      >
        Tạo tài khoản
      </button>

      @if (saving()) {
        <p role="status">Đang tạo tài khoản...</p>
      }

      @if (submitMessage()) {
        <p role="status">{{ submitMessage() }}</p>
      }

      @if (submitError()) {
        <p role="alert">{{ submitError() }}</p>
      }
    </form>
  `,
})
export class RegisterAccountComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly cdr = inject(ChangeDetectorRef);

  readonly saving = signal(false);
  readonly submitMessage = signal<string | null>(null);
  readonly submitError = signal<string | null>(null);

  readonly username = new FormControl('', {
    nonNullable: true,
    validators: [
      Validators.required,
      Validators.minLength(3),
      Validators.maxLength(20),
      Validators.pattern(/^[a-zA-Z][a-zA-Z0-9_]{2,19}$/),
    ],
    asyncValidators: [
      usernameAvailabilityValidator(this.http),
    ],
    updateOn: 'change',
  });

  readonly form = new FormGroup({
    username: this.username,
  });

  constructor() {
    // Với OnPush, chủ động yêu cầu refresh view khi async
    // validator chuyển từ PENDING sang VALID/INVALID.
    this.username.statusChanges.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(() => this.cdr.markForCheck());
  }

  retryUsernameCheck(): void {
    if (this.username.pending || this.saving()) {
      return;
    }

    // Trigger lượt async validation mới cho cùng value.
    this.username.updateValueAndValidity();
  }

  submit(): void {
    this.form.markAllAsTouched();

    // PENDING không được coi là VALID;
    // button cũng đã disabled khi form.valid = false.
    if (!this.form.valid || this.form.pending || this.saving()) {
      return;
    }

    // Ghi snapshot để message trả về không dựa vào input đến muộn.
    const username = this.username.value.trim().toLowerCase();
    this.saving.set(true);
    this.submitError.set(null);
    this.submitMessage.set(null);

    this.http.post<CreatedUser>('/api/users', {
      username,
    }).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: (created) => {
        // Backend trả người dùng thực sự đã tạo.
        this.submitMessage.set(
          'Đã tạo tài khoản: ' + created.username
        );
        this.saving.set(false);
      },
      error: (error: HttpErrorResponse) => {
        this.submitError.set(
          error.status === 409
            ? 'Tên vừa được đăng ký bởi người khác. '
              + 'Hãy chọn tên khác và kiểm tra lại.'
            : 'Không tạo được tài khoản. Vui lòng thử lại.'
        );
        this.saving.set(false);

        if (error.status === 409) {
          // Gọi lại kiểm tra availability có thể cho lỗi usernameTaken;
          // không tự setErrors từ async validator callback.
          this.username.updateValueAndValidity();
        }
      },
    });
  }
}
~~~

Trong mã này, POST là hành động xác nhận thực sự và `saving` là trạng thái của **command gửi server**, khác với `username.pending` của **async validator GET**. Không dùng `effect` để tự POST mỗi khi `username.valueChanges` có emission.

**Các giả định vận hành:**

- Dự án đã cấu hình `provideHttpClient()`, và hai endpoint có hợp đồng như mô tả.
- `usernameAvailabilityValidator` ở mục 5 được export trong file riêng tương ứng.
- Với chiến lược `OnPush`, component dùng `statusChanges` và `ChangeDetectorRef.markForCheck()` để bảo đảm thông báo từ validator bất đồng bộ được render khi trạng thái đổi. Subscription này được dọn bằng `takeUntilDestroyed`; callback chỉ đánh dấu view, không gọi `setErrors`.
- `[readOnly]="saving()"` ngăn nhập thêm trong lúc gửi POST trên UI thông thường; backend vẫn là bên quyết định tính hợp lệ và uniqueness.
- Dữ liệu từ server có thể sai hoặc không tin cậy: trong dự án thực cần validate response POST/GET, không chỉ tin vào generic TypeScript.
- Khi component bị hủy, subscription POST của client bị ngừng theo vòng đời; **không đồng nghĩa backend chắc chắn chưa tạo tài khoản** nếu request đã được nhận.

### Vì sao không luôn bật nút submit ngay sau khi tên có vẻ hợp lệ?

Sau sync validators, form có thể chuyển vào `PENDING` trong lúc GET availability chưa xong. Chỉ cho gửi khi `form.valid` là true và không saving. Nhưng ngay cả khi `VALID`, **server vẫn có thể từ chối** do người khác đăng ký tên vào khoảng giữa hai request. Vì vậy `HTTP 409` ở bước POST là một nhánh nghiệp vụ cần được xử lý, không phải “lỗi bất thường không thể xảy ra”.

## 8. Diễn tiến đầy đủ: trạng thái control và trạng thái submit là hai việc

~~~text
Control ban đầu ""
  -> INVALID (required), không GET

Người dùng nhập "an"
  -> INVALID (minlength), không GET

Người dùng nhập "anna"
  -> sync pass
  -> PENDING trong lúc timer và HTTP
  -> GET /availability?username=anna
  -> server available=false
  -> INVALID, errors.usernameTaken=true

Người dùng nhập "annabelle"
  -> invalidate/cancel lượt trước nếu còn pending
  -> PENDING
  -> GET /availability?username=annabelle
  -> server available=true
  -> VALID, errors=null

Người dùng bấm "Tạo tài khoản"
  -> POST /api/users (đây KHÔNG phải async validator)
  -> server quyết định tạo hay trả 409
~~~

Một điểm thiết kế quan trọng là **hai loại “chờ” khác nhau**:

| Loại chờ | Nguồn | Bắt đầu lúc nào? | Kết thúc khi nào? |
|---|---|---|---|
| `username.pending` | GET availability trong validator | Khi một lượt async validation khởi chạy | Khi validator trả lỗi/null và complete hoặc control đổi/hủy lượt |
| `saving()` | POST tạo tài khoản | Khi user submit một form được chấp nhận | Khi command HTTP báo success/error hoặc lifecycle hủy |
| Input đang được chỉnh nhưng chưa đủ ký tự | Sync validator | Mỗi lần value đổi | Khi đủ điều kiện hoặc chuyển trạng thái khác |
| Dữ liệu user đã được backend xác nhận | Server state | Sau response POST thành công | Theo chính sách data state của ứng dụng |

Đừng dùng một cờ `isLoading` duy nhất cho cả GET validation và POST. Nếu GET cũ kết thúc trong lúc POST mới đang chờ, code rất dễ set `isLoading=false` sai và bật lại nút submit trước khi mutation kết thúc.

## 9. Promise đến muộn: bỏ qua kết quả không giống hủy được công việc

`AsyncValidatorFn` có thể trả Promise. Khi control đổi giá trị, Angular Forms ngừng nhận kết quả từ lượt validate cũ thông qua cơ chế subscription quản lý validation. Nhưng **Promise bản thân không có giao diện unsubscribe**, nên tác vụ phía dưới vẫn có thể tiếp tục chạy đến khi resolve/reject.

~~~typescript
import {
  AbstractControl,
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';

declare function checkUsernameWithPromise(
  name: string
): Promise<boolean>;

const promiseValidator: AsyncValidatorFn = (
  control: AbstractControl
): Promise<ValidationErrors | null> => {
  const snapshot = String(control.value).trim().toLowerCase();

  return checkUsernameWithPromise(snapshot).then((available) =>
    available ? null : { usernameTaken: true }
  );
};
~~~

Nếu `checkUsernameWithPromise('anna')` vẫn pending khi input đổi thành `'annabelle'`, Angular không nên áp kết quả validation cũ cho B. Nhưng Promise A có thể vẫn hoàn tất công việc network/tính toán. Vì vậy:

- **Tốt:** return Promise/Observable và để Angular Forms sở hữu việc nhận kết quả.
- **Không tốt:** trong `.then(...)` tự gọi `control.setErrors(...)` hoặc `someSignal.set(...)` từ một tác vụ cũ không có guard.
- **Tốt hơn khi I/O cần hủy thật:** dùng Observable có teardown từ `HttpClient` hoặc tự tích hợp `AbortController` đúng cách.

### Phản ví dụ side effect qua Promise

~~~typescript
// PHẢN VÍ DỤ: dù Angular có thể bỏ kết quả validator cũ,
// callback này vẫn trực tiếp ghi một trạng thái khác.
const badPromiseValidator: AsyncValidatorFn = (control) => {
  const snapshot = String(control.value);

  return checkUsernameWithPromise(snapshot).then((available) => {
    availabilityMessage.set(
      available ? 'Có thể dùng' : 'Tên đã có người dùng'
    );

    // Câu lệnh trên không chịu sự quản lý validation của Angular.
    return available ? null : { usernameTaken: true };
  });
};
~~~

Khi A resolve sau B, `availabilityMessage` có thể hiển thị thông tin của A ngay cạnh FormControl B. Hãy suy ra thông báo từ `control.errors`/`status` theo lần validation đang áp dụng, không duy trì một writable thông báo ngoài luồng. Nếu phải lưu thêm thông tin mô tả, **gắn dữ liệu với snapshot hoặc ID lượt kiểm tra** và kiểm tra nó còn là lượt hiện hành trước mọi lần ghi.

### Tự tạo AbortController có phù hợp không?

Nếu validator dùng native `fetch` và cần cancel mạng thật, có thể tạo controller trong **Observable tùy biến** và gọi `controller.abort()` trong hàm teardown, thay vì chỉ wrap `fetch` trong Promise không thể dừng.

~~~typescript
import { Observable } from 'rxjs';
import type {
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';

interface AvailabilityResponse {
  available: boolean;
}

function availabilityWithFetch(
  name: string
): Observable<ValidationErrors | null> {
  return new Observable<ValidationErrors | null>((subscriber) => {
    const controller = new AbortController();

    const url = '/api/users/availability?username='
      + encodeURIComponent(name);

    fetch(url, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }

        return await response.json() as AvailabilityResponse;
      })
      .then(({ available }) => {
        if (subscriber.closed) {
          return;
        }

        subscriber.next(
          available ? null : { usernameTaken: true }
        );
        subscriber.complete();
      })
      .catch(() => {
        if (subscriber.closed) {
          return;
        }

        subscriber.next({
          availabilityCheckFailed: true,
        });
        subscriber.complete();
      });

    // Angular Forms unsubscribe khi lượt validator không còn hợp lệ.
    return () => controller.abort();
  });
}

const fetchValidator: AsyncValidatorFn = (control) =>
  availabilityWithFetch(
    String(control.value).trim().toLowerCase()
  );
~~~

`controller.abort()` trong teardown cũng có thể được gọi **sau** khi fetch hoàn tất do Observable complete; khi ấy không có request pending để hủy. Điều quan trọng là callback sau abort phải kiểm tra `subscriber.closed` trước khi phát dữ liệu; vì mã này **không viết side effect ngoài Observable**, phản hồi cũ không làm bẩn control mới.

Đoạn native fetch là ví dụ cơ chế cancellation, chưa xử lý validate schema và khoảng debounce. Trong ứng dụng dùng Angular `HttpInterceptor` cho xác thực, CSRF, logging hoặc retry, `HttpClient` thường thuận tiện hơn native fetch vì tuân thủ HTTP stack Angular.

## 10. updateOn: 'change', 'blur' và 'submit' thay đổi lúc nào validator được kích hoạt

Reactive Forms cung cấp `updateOn` để quyết định **khi nào thay đổi UI được commit vào FormControl và kích hoạt validation**.

| Cấu hình | Khi nhập bằng tương tác người dùng | Ưu điểm | Đổi lại |
|---|---|---|---|
| `updateOn: 'change'` (mặc định) | Control cập nhật khi input thay đổi | Phản hồi liên tục, trạng thái có thể cập nhật sớm | Async validator có thể được tạo nhiều lần; cần chờ/cancel |
| `updateOn: 'blur'` | Sau khi người dùng rời ô | Giảm request, không báo lỗi khi đang gõ dở | Thông báo trễ đến khi blur |
| `updateOn: 'submit'` | Khi form được submit qua directive | Phù hợp form muốn kiểm tra lúc xác nhận | Cần xử lý lượt `PENDING` sau submit; có thể phải đợi hoặc yêu cầu xác nhận lại |

~~~typescript
import {
  FormControl,
  Validators,
} from '@angular/forms';

const username = new FormControl('', {
  nonNullable: true,
  validators: [
    Validators.required,
    Validators.minLength(3),
  ],
  asyncValidators: [
    usernameAvailabilityValidator(http),
  ],
  updateOn: 'blur',
});
~~~

Với `updateOn: 'blur'`, người dùng gõ nhiều ký tự rồi chuyển focus sẽ thường tạo một lượt validation sau blur, thay vì nhiều lượt trong khi nhập. Tùy UX, có thể vẫn thêm khoảng delay trong validator nếu muốn hạn chế request khi liên tục blur/re-focus.

**Lưu ý quan trọng:** `updateOn` điều khiển cập nhật đến từ **view/FormControl directive**. Nếu code gọi trực tiếp `control.setValue(...)` hoặc `updateValueAndValidity()`, Angular có thể chạy validation ngay theo lời gọi đó. Vì vậy, test `updateOn:'blur'` muốn chứng minh behavior khi blur phải phát event `input/blur` từ DOM, không chỉ gọi `setValue` rồi suy ra hành vi người dùng.

### Tránh vòng lặp “submit lần đầu mới bắt đầu validation nhưng nút luôn disabled”

Nếu dùng `updateOn:'submit'` và khóa nút submit từ trước dựa trên trạng thái chưa được validate, người dùng có thể không có sự kiện submit để kích hoạt validation. Mẫu thường dễ làm đúng hơn cho kiểm tra availability là **`updateOn:'change'` kết hợp timer**, hoặc **`updateOn:'blur'`** và khóa thao tác tạo dữ liệu khi form pending.

Với `updateOn:'submit'`, thiết kế riêng luồng xác nhận: nhận sự kiện submit, chờ/quan sát kết quả validation cho lần đó và chỉ gửi command server sau khi valid. Không mặc định một lần bấm là đã có kết quả GET đồng bộ.

## 11. distinctUntilChanged và debounceTime có phải đặt trong validator?

Một `AsyncValidatorFn` được Angular gọi **lại từ đầu** cho mỗi lượt giá trị cần xác minh. Observable trả về thường được tạo mới cho **một snapshot**, chứ không phải stream liên tục của tất cả lần gõ. Điều này dẫn đến khác biệt so với một tính năng tìm kiếm:

| Vấn đề | Search stream | Async validator |
|---|---|---|
| Đầu vào | `valueChanges` liên tục | Giá trị snapshot trong một lần gọi validator |
| Debounce | `debounceTime` trên stream input | `timer(delay)` cho mỗi lần validate |
| Bỏ query trùng liên tiếp | `distinctUntilChanged` có state của stream | Mỗi Observable mới không có lịch sử lần validate trước |
| Thay GET cũ | `switchMap` chuyển inner khi query mới đến | Angular Forms unsubscribe Observable validation cũ |
| Kết quả | Items/state tùy query | `ValidationErrors | null` và complete |
| Loading | State do app tạo | `control.pending`/`statusChanges` |

~~~typescript
// Không có tác dụng "nhớ lần validate trước":
const wrongIdea: AsyncValidatorFn = (control) => {
  return timer(350).pipe(
    map(() => String(control.value)),
    distinctUntilChanged(), // Chỉ thấy một emission của timer.
    switchMap((name) => api.check(name))
  );
};
~~~

`distinctUntilChanged` trong Observable chỉ phát **một giá trị** sẽ không giúp ngăn các lượt API liên tiếp có tên giống nhau. Nếu code thường gọi `setValue('anna')` hoặc `updateValueAndValidity()` với cùng giá trị, Angular vẫn có thể chạy lại validator — đôi khi **đó là điều bạn muốn** để kiểm tra trạng thái hiện tại sau khi server thay đổi.

Muốn giảm request trùng ở quy mô lớn, có thể cân nhắc:

- `updateOn:'blur'`, cache ngắn hạn theo key, hoặc không validate lại khi tương tác không thay đổi giá trị thực.
- Dùng service cache có thời hạn/invalidation rõ, biết cả scope user/tenant và chính sách API.
- Chỉ dùng `shareReplay` khi đã làm rõ lifecycle và không giữ lỗi/trạng thái riêng tư quá lâu.
- Không cache vô hạn một kết luận “tên trống” vì **người khác có thể đăng ký tên ngay sau đó**.

**Điểm cuối cùng:** dù kiểm tra GET trả available=true trước đó, thao tác POST vẫn có thể nhận 409. Async validator **nâng chất lượng UX**, không thay thế uniqueness constraint của backend.

## 12. Khi một control có nhiều async validator

Ví dụ một username cần đồng thời kiểm tra “chưa được dùng” và “không nằm trong danh sách bị cấm ở server”. Có thể khai báo một danh sách:

~~~typescript
import {
  AsyncValidatorFn,
  FormControl,
  Validators,
} from '@angular/forms';

declare const availableValidator: AsyncValidatorFn;
declare const reservedValidator: AsyncValidatorFn;

const username = new FormControl('', {
  nonNullable: true,
  validators: [
    Validators.required,
    Validators.minLength(3),
  ],
  asyncValidators: [
    availableValidator,
    reservedValidator,
  ],
});
~~~

Angular kết hợp kết quả các validator phù hợp. Cần bảo đảm **mọi Observable đều hoàn tất**, vì một validator chạy vô hạn có thể khiến control tiếp tục `PENDING`. Nếu một nguồn trả kết quả nhưng không complete (như `Subject` dài hạn), không nên dùng trực tiếp làm validator; biến nó thành một stream kiểm tra hữu hạn có `take(1)` hoặc cơ chế hoàn tất xác định.

~~~typescript
import {
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';
import {
  Observable,
  map,
  take,
} from 'rxjs';

// api.checkReserved(name) trong ví dụ này trả một
// Observable dài hạn được thiết kế phát ít nhất một value.
declare const api: {
  checkReserved(name: string): Observable<boolean>;
};

const reservedValidator: AsyncValidatorFn = (control) =>
  api.checkReserved(String(control.value)).pipe(
    take(1),
    map((reserved: boolean): ValidationErrors | null =>
      reserved ? { reservedName: true } : null
    )
  );
~~~

`take(1)` không tự chữa một stream **không bao giờ phát**. Với luồng có thể treo lâu, cân nhắc `timeout` và chính sách lỗi mạng:

~~~typescript
import {
  catchError,
  map,
  of,
  timeout,
} from 'rxjs';

// Bên trong validator async có source trả Observable:
return source$.pipe(
  timeout({ first: 4_000 }),
  map((value): ValidationErrors | null =>
    value ? null : { unavailable: true }
  ),
  catchError(() =>
    of<ValidationErrors>({ availabilityCheckFailed: true })
  )
);
~~~

Khi có nhiều validator cùng kiểm tra **cùng một endpoint** hoặc cùng dữ liệu, hai request riêng có thể không cần thiết. Nếu hợp đồng server cho phép, gộp thành **một API kiểm tra** và một validator trả object lỗi tương ứng. Không nên tối ưu bằng cache phức tạp khi chưa xác định được mức tải thực.

### Async validation cho FormGroup

Khi điều kiện hợp lệ phụ thuộc **nhiều field** như mã giảm giá và ID cửa hàng, gắn một validator ở cấp `FormGroup` có thể tự nhiên hơn gắn vào một control rồi đọc sibling không có cơ chế cập nhật rõ.

~~~typescript
import {
  AbstractControl,
  AsyncValidatorFn,
  ValidationErrors,
} from '@angular/forms';
import {
  HttpClient,
} from '@angular/common/http';
import {
  catchError,
  map,
  of,
  switchMap,
  timer,
} from 'rxjs';

interface CodeCheckResponse {
  allowed: boolean;
}

function promotionValidator(
  http: HttpClient,
): AsyncValidatorFn {
  return (group: AbstractControl) => {
    const storeId = group.get('storeId')?.value;
    const code = group.get('promotionCode')?.value;

    if (
      typeof storeId !== 'string'
      || typeof code !== 'string'
      || !storeId
      || !code.trim()
    ) {
      return of<ValidationErrors | null>(null);
    }

    const snapshot = {
      storeId,
      code: code.trim().toUpperCase(),
    };

    return timer(300).pipe(
      switchMap(() =>
        http.get<CodeCheckResponse>('/api/promotions/check', {
          params: snapshot,
        })
      ),
      map((result): ValidationErrors | null =>
        result.allowed
          ? null
          : { promotionNotAllowed: true }
      ),
      catchError(() =>
        of<ValidationErrors>({
          promotionCheckUnavailable: true,
        })
      )
    );
  };
}
~~~

Đoạn code kiểm tra group có tham số snapshot; để dùng thực tế, khai báo `asyncValidators:[promotionValidator(http)]` ở FormGroup và quy định sync validators cho các field. Kiểm tra runtime structure của response trong code production; `get<...>()` và generic HTTP không tự bảo vệ server payload.

**Chính sách cross-field:** khi mã hoặc cửa hàng đổi, group sẽ cần xác minh lại. Nếu có các field thay đổi không liên quan trong cùng group, có thể phát kiểm tra dư; cần quyết định owner/mức dữ liệu của nhóm và điều kiện revalidate. Đừng dùng `setErrors` trên control con từ một callback HTTP ngoài vòng quản lý của group validator.

## 13. Cấu trúc trạng thái để người dùng không hiểu nhầm PENDING và lỗi

Một vấn đề UX phổ biến: người dùng thấy dấu tick xanh ngay sau nhập tên hợp lệ theo regex, trước khi async validator trả lời. Điều đó sai nếu dấu tick có nghĩa “server xác nhận chưa trùng”.

| Tình huống | Có thể hiển thị | Không nên hiển thị |
|---|---|---|
| Chưa chạm vào ô, giá trị rỗng | Hướng dẫn định dạng | Lỗi đỏ đột ngột khi chưa tương tác |
| Sai định dạng đồng bộ | “Tên cần 3–20 ký tự...” | Spinner gọi server |
| Định dạng đúng, đang `PENDING` | “Đang kiểm tra tên...” | “Tên chắc chắn dùng được” |
| `INVALID` với `usernameTaken` | “Tên đã có người dùng” | “Lỗi kết nối” |
| `INVALID` với `availabilityCheckFailed` | “Chưa xác minh được, thử lại” | “Tên đã được dùng” |
| `VALID` sau async | “Tên hiện có thể dùng” | “Đã tạo tài khoản thành công” |
| POST trả 409 | “Tên vừa được người khác đăng ký” | “Form hợp lệ nên server sai” |
| POST trả success | “Đã tạo tài khoản” theo response server | Thông báo thành công chỉ vì GET availability trả true |

**Không đánh đồng dirty/touched với pending:**

- `dirty`: giá trị đã bị thay đổi qua tương tác so với pristine.
- `touched`: người dùng đã tương tác và rời control.
- `pending`: hệ thống đang thực hiện async validation.
- `errors`: bản đồ lỗi của validation hiện hành.
- `valid`/`invalid`: trạng thái kiểm tra, không cho biết người dùng đã chạm hay chưa.

Để UI thân thiện, có thể chỉ hiện các lỗi định dạng khi `dirty || touched`, nhưng trạng thái “đang kiểm tra” có thể xuất hiện ngay khi async bắt đầu.

### OnPush và cập nhật thông báo từ async statusChanges

Khi dùng `ChangeDetectionStrategy.OnPush`, một số tổ hợp Reactive Forms/async validation có thể khiến view không được đánh dấu cập nhật theo cách bạn mong muốn chỉ vì trạng thái `PENDING → INVALID` thay đổi. Ví dụ component ở mục 7 dùng:

~~~typescript
import {
  ChangeDetectorRef,
  DestroyRef,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

const cdr = inject(ChangeDetectorRef);
const destroyRef = inject(DestroyRef);

// Trong constructor, sau khi username FormControl đã được tạo:
this.username.statusChanges.pipe(
  takeUntilDestroyed(destroyRef)
).subscribe(() => cdr.markForCheck());
~~~

Đây là **bridge cho change detection**, không phải một effect thay đổi validation: subscription chỉ gọi `markForCheck`. Không gọi `control.updateValueAndValidity()` bên trong `statusChanges` một cách vô điều kiện, vì nó có thể tạo vòng validation lại chính nó.

Một lựa chọn khác là chuyển `statusChanges` thành Signal chỉ đọc bằng `toSignal`, rồi để template tiêu thụ state đó; nhưng đừng tạo một writable `status` thứ hai rồi dùng effect đồng bộ hai nơi. Nếu UI phụ thuộc cả `errors` chi tiết, cần bảo đảm những thay đổi lỗi được cập nhật kể cả khi chuỗi `status` vẫn là `INVALID`; chỉ dựa vào một Signal chứa trạng thái với equality không đổi có thể không đủ để phản ánh thay đổi error payload.

## 14. Validator không phải command tạo dữ liệu: TOCTOU và uniqueness thật

Một lần GET trả “available=true” ở `t=0` không đồng nghĩa tên sẽ còn trống ở `t=2 giây`.

~~~text
Người dùng A                     Server / database                    Người dùng B
     |                                  |                                  |
     | GET available("anna")            |                                  |
     |------------------------------->  |                                  |
     | <------ available=true           |                                  |
     |                                  |  <--- POST username="anna"        |
     |                                  |  Insert B OK, uniqueness locked   |
     | POST username="anna"             |                                  |
     |------------------------------->  |                                  |
     | <------ 409 Conflict             |                                  |
~~~

Đây là lỗi **time-of-check to time-of-use (TOCTOU)** nếu dựa hoàn toàn vào lần kiểm tra cũ. Giải pháp không phải đặt debounce thật ngắn hoặc retry GET mãi, mà là **backend bảo đảm ràng buộc duy nhất khi ghi**:

- Database/index unique trên username canonical hoặc transaction có isolation phù hợp.
- Server trả lỗi có cấu trúc cho tên trùng (`409 Conflict` là một lựa chọn; một số API có code khác theo hợp đồng).
- Client giữ bản nháp và chỉ rõ thông báo sau POST.
- Nếu người dùng đổi tên sau 409, async validator kiểm tra lại snapshot mới.
- Không coi một kết quả `VALID` là authorization hoặc thành công của thao tác ghi.

**Bảo mật/riêng tư:** endpoint kiểm tra tên có thể bị dùng để dò tài khoản. Backend cần rate limiting, kiểm soát tiết lộ thông tin, chống abuse và chính sách bảo vệ danh tính theo sản phẩm. Không đưa token hay thông tin nhạy cảm vào URL mà không đánh giá khả năng URL bị ghi log/referrer. Angular client không thay thế các kiểm tra đó.

## 15. Reactive Forms, RxJS, Signals và NgRx nên chia trách nhiệm thế nào?

Vì mô-đun học về lập trình phản ứng Angular, cần tránh hiểu lầm rằng “có Signals thì phải viết lại toàn bộ Forms”.

| Công cụ | Trách nhiệm phù hợp | Điều cần tránh |
|---|---|---|
| Reactive Forms | Nguồn writable của input, sync/async validators, dirty/touched/errors | Tạo một writable Signal thứ hai rồi đồng bộ hai chiều |
| RxJS | Timer, HTTP Observable, cancellation qua unsubscribe, composition | Đặt `valueChanges` vô hạn làm kết quả của mỗi lượt validator |
| Angular Signals | Local UI state và derived presentation; đọc state thông qua bridge | Effect gọi `setErrors`/HTTP mỗi lần status đổi |
| NgRx Store/SignalStore | Dữ liệu nghiệp vụ chia sẻ nhiều view, command/response có owner rõ | Đưa từng `dirty`/`touched` của mọi ô nhập vào root Store |
| Backend/database | Uniqueness, phân quyền, transaction, giới hạn tốc độ | Tin vào kết luận GET availability trên client khi ghi |

### FormControl là nguồn chân lý; Signal nếu cần chỉ là cầu đọc

~~~typescript
import {
  computed,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { startWith } from 'rxjs';

// Đoạn mẫu đặt trong component với FormControl username đã khai báo.
const value = toSignal(
  username.valueChanges.pipe(
    startWith(username.value)
  ),
  { initialValue: username.value }
);

const normalized = computed(() =>
  value().trim().toLowerCase()
);
~~~

`normalized` là **giá trị dẫn xuất** cho UI. Không gọi `username.setValue(...)` trong một effect chỉ vì `normalized` đổi; việc cập nhật input nên đến từ sự kiện/form owner có chủ đích. Việc thông báo thay đổi status cho OnPush được xử lý riêng bằng `statusChanges` như mục 13.

### Async validator có cần phát NgRx action không?

**Không mặc định.** Một validator lý tưởng là phép kiểm tra theo snapshot: trả lỗi/null và hoàn tất. Nếu bên trong validator dispatch action rồi chờ một selector Store, kết quả có thể khó gắn với lượt input tương ứng, cache/scope phức tạp và dễ pending vô hạn. Với tra cứu tên khả dụng cục bộ của form, HTTP Observable ngay trong validator thường đơn giản hơn.

Nếu backend state được chia sẻ và đã do NgRx quản lý, có thể xây một API/service tra cứu được Store/validator cùng sử dụng, với **key/scope rõ ràng**, nhưng validator vẫn nên trả kết quả theo snapshot và có khả năng hủy/ignore lượt cũ. Không dùng Store làm lý do để bỏ quản lý validation lifecycle.

## 16. Khi nào nên cache kết quả async validation?

Kiểm tra từng ký tự có thể gây nhiều GET nếu người dùng đổi lại một tên cũ. Một cache ngắn hạn giảm tải nhưng phải phân biệt **tính đúng của API** và **độ mới dữ liệu**.

Ví dụ key:

~~~text
availability:v1:
  tenantId=<tenant>:
  username=<canonicalUsername>:
  policyVersion=<serverPolicy>
~~~

Đó là minh họa cấu trúc key, không phải lời khuyên đưa thông tin nhạy cảm vào console/log. Cần xét:

- Cùng tên đăng nhập ở tenant A và B có thể có kết luận khác nhau.
- Nếu backend đổi chính sách reserved names, cache cũ có thể sai.
- `available=true` là dữ liệu **có thể hết hiệu lực rất nhanh**.
- Nếu người dùng logout, cache private phải được invalidated/reset theo scope.
- Nếu cache trả Promise đang pending cho nhiều lượt, cancellation một consumer có thể không hủy được request nếu các consumer khác còn dùng; đó là khác biệt giữa cache chia sẻ và một validator riêng lẻ.
- Lệnh submit vẫn phải chấp nhận 409 dù cache vừa báo available.

Đừng cache lỗi 503 như kết luận “tên đã được dùng” hoặc “tên trống”. Có thể dùng TTL ngắn cho thông tin ít biến động, nhưng phải thiết kế cơ chế refresh/retry và giữ backend làm nguồn chân lý.

## 17. Kiểm thử bằng TestBed, fakeAsync và HttpTestingController

Một bộ test tốt không chỉ xác minh rằng tên trùng trả `INVALID`. Nó phải chứng minh **không gửi GET khi sync validation fail**, **timer hoạt động đúng**, **request cũ bị hủy khi control đổi**, **lỗi HTTP không bị hiểu là tên trống** và **Promise đến muộn không thay status hiện hành**.

Các ví dụ dùng Angular TestBed, Jasmine, `fakeAsync`/`tick` và `HttpTestingController`. Đăng ký `provideHttpClient()` **trước** `provideHttpClientTesting()`.

### 17.1. Setup và tạo FormControl cần kiểm thử

~~~typescript
import { HttpClient } from '@angular/common/http';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  FormControl,
  Validators,
} from '@angular/forms';
import {
  TestBed,
  fakeAsync,
  flushMicrotasks,
  tick,
} from '@angular/core/testing';
import { usernameAvailabilityValidator } from './username-availability.validator';

describe('usernameAvailabilityValidator', () => {
  let http: HttpTestingController;
  let httpClient: HttpClient;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    http = TestBed.inject(HttpTestingController);
    httpClient = TestBed.inject(HttpClient);
  });

  function createUsernameControl(): FormControl<string> {
    return new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.minLength(3),
        Validators.pattern(/^[a-zA-Z][a-zA-Z0-9_]{2,19}$/),
      ],
      asyncValidators: [
        usernameAvailabilityValidator(httpClient),
      ],
    });
  }

  // Đặt các it(...) tiếp theo trong describe này.
});
~~~

Không phải mọi test bên dưới đều cần tạo component. Vì factory validator nhận một `HttpClient` được cung cấp từ TestBed, có thể kiểm tra riêng control và request mà không thêm chi phí render template. Test tích hợp component và accessibility nên bổ sung sau.

### 17.2. Sync validator fail → không gửi request async

~~~typescript
it('không gọi API khi username không đạt quy tắc đồng bộ',
  fakeAsync(() => {
    const control = createUsernameControl();

    expect(control.invalid).toBeTrue();

    control.setValue('ab');    // Quá ngắn.
    tick(1_000);

    expect(control.hasError('minlength')).toBeTrue();
    expect(control.pending).toBeFalse();

    http.expectNone((req) =>
      req.url === '/api/users/availability'
    );

    http.verify();
  })
);
~~~

Điều này chứng minh sync validation giúp giảm request thừa, không phải chỉ `timer` làm điều đó.

### 17.3. Chờ 350 ms, sau đó response trả tên đã dùng

~~~typescript
it('đợi 350 ms rồi đánh INVALID khi tên đã được dùng',
  fakeAsync(() => {
    const control = createUsernameControl();

    control.setValue('Anna');

    expect(control.status).toBe('PENDING');

    tick(349);
    http.expectNone((req) =>
      req.url === '/api/users/availability'
    );

    tick(1);

    const request = http.expectOne((req) =>
      req.method === 'GET'
      && req.url === '/api/users/availability'
      && req.params.get('username') === 'anna'
    );

    expect(control.pending).toBeTrue();

    request.flush({ available: false });
    flushMicrotasks();

    expect(control.status).toBe('INVALID');
    expect(control.hasError('usernameTaken')).toBeTrue();
    expect(control.pending).toBeFalse();

    http.verify();
  })
);
~~~

Test xác nhận tên được chuẩn hóa `'Anna' → 'anna'` trước GET theo hợp đồng giả định và `PENDING` kết thúc khi server phản hồi.

### 17.4. Đổi A khi timer còn chờ → không tạo GET A

~~~typescript
it('hủy timer A khi gõ B trước khi hết 350 ms',
  fakeAsync(() => {
    const control = createUsernameControl();

    control.setValue('anna');
    tick(200);

    control.setValue('annabelle');

    // Nếu không cancel timer A, request anna có thể xuất hiện
    // ở mốc 350 ms tính từ lúc setValue('anna').
    tick(150);

    http.expectNone((req) =>
      req.url === '/api/users/availability'
    );

    // Đến mốc 550 ms (350 ms sau khi B được nhập).
    tick(200);

    const requestB = http.expectOne((req) =>
      req.url === '/api/users/availability'
      && req.params.get('username') === 'annabelle'
    );

    requestB.flush({ available: true });
    flushMicrotasks();

    expect(control.valid).toBeTrue();
    expect(control.errors).toBeNull();

    http.verify();
  })
);
~~~

Timeline: A ở t=0, B ở t=200, timer B hết t=550. Test chạy đến t=350 mà không thấy A; sau đó chỉ thấy GET B.

### 17.5. Đổi A khi HTTP A pending → request A bị cancel

~~~typescript
it('hủy HTTP A khi thay bằng B và giữ kết quả B',
  fakeAsync(() => {
    const control = createUsernameControl();

    control.setValue('anna');
    tick(350);

    const requestA = http.expectOne((req) =>
      req.url === '/api/users/availability'
      && req.params.get('username') === 'anna'
    );

    expect(requestA.cancelled).toBeFalse();

    // Bắt đầu lượt mới: Angular unsubscribe validator A.
    control.setValue('annabelle');

    expect(requestA.cancelled).toBeTrue();
    expect(control.pending).toBeTrue();

    tick(349);
    http.expectNone((req) =>
      req.params.get('username') === 'annabelle'
    );

    tick(1);
    const requestB = http.expectOne((req) =>
      req.url === '/api/users/availability'
      && req.params.get('username') === 'annabelle'
    );

    requestB.flush({ available: true });
    flushMicrotasks();

    expect(control.value).toBe('annabelle');
    expect(control.valid).toBeTrue();
    expect(control.hasError('usernameTaken')).toBeFalse();

    // A đã được match ở phía trên; chỉ ignoreCancelled khi test
    // muốn cho phép request bị hủy có chủ đích.
    http.verify({ ignoreCancelled: true });
  })
);
~~~

**Không gọi `requestA.flush(...)` sau khi nó đã bị hủy** chỉ để giả lập “response A đến muộn”: mock HTTP có thể từ chối flush một request đã cancelled. Để kiểm thử callback bất đồng bộ không có cancellation thực sự, dùng Promise có thể resolve về sau như test tiếp theo.

### 17.6. Lỗi HTTP không làm tên trở thành available giả

~~~typescript
it('HTTP 503 tạo availabilityCheckFailed và có thể retry',
  fakeAsync(() => {
    const control = createUsernameControl();

    control.setValue('annabelle');
    tick(350);

    http.expectOne((req) =>
      req.params.get('username') === 'annabelle'
    ).flush(
      { error: 'service unavailable' },
      {
        status: 503,
        statusText: 'Service Unavailable',
      }
    );
    flushMicrotasks();

    expect(control.invalid).toBeTrue();
    expect(control.hasError('availabilityCheckFailed')).toBeTrue();
    expect(control.hasError('usernameTaken')).toBeFalse();

    // Nút "Kiểm tra lại" kích hoạt một lượt async mới.
    control.updateValueAndValidity();
    expect(control.pending).toBeTrue();

    tick(350);
    http.expectOne((req) =>
      req.params.get('username') === 'annabelle'
    ).flush({ available: true });
    flushMicrotasks();

    expect(control.valid).toBeTrue();
    expect(control.errors).toBeNull();

    http.verify();
  })
);
~~~

Nếu chọn chính sách fail open, test phải mô tả và chứng minh chính sách đó một cách tường minh, thay vì mặc định `null` sau mọi lỗi.

### 17.7. Promise A đến muộn không được ghi đè validation B

~~~typescript
import {
  AsyncValidatorFn,
  ValidationErrors,
  Validators,
  FormControl,
} from '@angular/forms';
import {
  fakeAsync,
  flushMicrotasks,
} from '@angular/core/testing';

it('bỏ qua Promise validation cũ khi B đã hợp lệ',
  fakeAsync(() => {
    const pending: Array<{
      value: string;
      resolve: (result: ValidationErrors | null) => void;
    }> = [];

    const delayed: AsyncValidatorFn = (control) =>
      new Promise<ValidationErrors | null>((resolve) => {
        pending.push({
          value: String(control.value),
          resolve,
        });
      });

    const control = new FormControl('', {
      nonNullable: true,
      validators: [Validators.required],
      asyncValidators: [delayed],
    });

    // '' không qua required, chưa tạo Promise.
    expect(pending.length).toBe(0);

    control.setValue('anna');
    control.setValue('annabelle');

    expect(pending.map((item) => item.value)).toEqual([
      'anna',
      'annabelle',
    ]);
    expect(control.pending).toBeTrue();

    // B trả về trước; tên B available.
    pending[1].resolve(null);
    flushMicrotasks();

    expect(control.value).toBe('annabelle');
    expect(control.valid).toBeTrue();

    // Promise A vẫn chạy nhưng kết quả cũ không được áp lại.
    pending[0].resolve({ usernameTaken: true });
    flushMicrotasks();

    expect(control.value).toBe('annabelle');
    expect(control.valid).toBeTrue();
    expect(control.errors).toBeNull();
  })
);
~~~

Test này không nói rằng Promise A đã bị hủy: **nó vẫn resolve**. Điều được khẳng định là **Angular không áp kết quả validation lỗi thời** cho control B khi cả hai đều được quản lý qua cơ chế validator chính thức. Nếu trong Promise A có side effect tự gọi `control.setErrors` hoặc ghi Signal khác, test này không bảo vệ những side effect đó; chúng cần được loại bỏ hoặc kiểm soát riêng.

### 17.8. Submit không được chấp nhận khi đang PENDING

~~~typescript
it('không coi PENDING là VALID',
  fakeAsync(() => {
    const control = createUsernameControl();

    control.setValue('annabelle');

    expect(control.pending).toBeTrue();
    expect(control.valid).toBeFalse();
    expect(control.invalid).toBeFalse();

    const maySubmit =
      control.valid && !control.pending;

    expect(maySubmit).toBeFalse();

    tick(350);

    http.expectOne((req) =>
      req.params.get('username') === 'annabelle'
    ).flush({ available: true });
    flushMicrotasks();

    expect(control.valid).toBeTrue();
    expect(control.pending).toBeFalse();

    http.verify();
  })
);
~~~

Nên có test integration cho component để xác nhận **POST không được phát** trước khi async validation hoàn tất. Trong test đó, dùng `HttpTestingController.expectNone((req) => req.method === 'POST')` khi pending và `expectOne('POST')` chỉ sau khi GET validation trả available=true và người dùng submit.

### Lưu ý về môi trường kiểm thử

Các test giả định Angular TestBed/Jasmine với `fakeAsync`, timer RxJS được quản lý bởi cơ chế test và module HTTP testing. Ứng dụng zoneless hoặc runner khác có thể cần cơ chế flush/scheduler tương ứng. **Giữ nguyên điều kiện nghiệp vụ cần chứng minh**: không có GET trước timer, GET cũ bị cancel khi control đổi, Promise cũ không ghi đè, 503 không thành success và PENDING không được submit.

## 18. Lỗi thường gặp và phương pháp chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng sửa |
|---|---|---|
| Vừa tạo form đã gửi GET dù input rỗng | Thiếu sync required/pattern hoặc guard | Sync validators + guard trước async |
| Tên sai định dạng vẫn ở `PENDING` | Async chạy không đúng điều kiện hoặc stream không hoàn tất | Chặn bằng sync, kiểm tra Observable finite |
| `debounceTime(350)` không tạo khoảng chờ | Dùng `of(value)` rồi source complete ngay | Dùng `timer(350)` trong mỗi lượt validate |
| Control đứng `PENDING` mãi | Trả `control.valueChanges` hoặc Subject không complete | Trả một Observable hữu hạn; `take(1)`/timeout nếu phù hợp |
| Tên cũ A báo “trùng” khi input là B | Callback ngoài validator gọi `setErrors` hoặc cập nhật Signal | Return Observable; không tự subscribe và ghi errors |
| GET A không bị cancel khi B nhập | Dùng Promise không hỗ trợ hủy; HTTP nằm ngoài Observable trả về | Return HttpClient Observable hoặc fetch có teardown |
| Promise A vẫn chạy sau B | Promise không có cancel mặc định | Angular ignore result cũ; không có side effect ngoài luồng |
| HTTP 503 khiến form được coi là hợp lệ | `catchError(() => of(null))` không có chủ đích | Chọn fail closed/open minh bạch, backend luôn kiểm tra |
| HTTP 503 bị báo “Tên đã dùng” | Gộp lỗi mạng vào `usernameTaken` | Khóa lỗi riêng `availabilityCheckFailed` |
| Hai username hợp lệ rồi POST vẫn nhận 409 | TOCTOU, người khác đã đăng ký tên | Xử lý 409 và backend uniqueness |
| Nhập lại cùng giá trị tạo GET mới | Mỗi validation là một lần kiểm tra, distinct trong inner không cache | Cân nhắc `updateOn`/cache có TTL, không giả định distinct |
| `OnPush` không cập nhật thông báo khi async xong | View chưa được đánh dấu khi statusChanges phát | MarkForCheck/statusChanges bridge đúng vòng đời |
| Submit vẫn chạy khi pending | Chỉ kiểm tra `!form.invalid` | Yêu cầu `form.valid` hoặc chặn `form.pending` |
| Async validator cấp group dùng giá trị sibling mới khi HTTP cũ trả | Đọc lại `group.value` trong callback, không snapshot | Chụp toàn bộ fields trước timer |
| Đổi workspace vẫn dùng kết quả availability phiên cũ | Cache/key không có scope | Cache theo tenant/session, reset khi đổi phạm vi |
| Mỗi lần gọi validate tạo hai GET giống nhau | Nhiều async validators cùng gọi endpoint hoặc code tự subscribe | Gộp validation, một owner HTTP rõ ràng |
| Logout nhưng GET/Store còn dữ liệu user A | Request/cache sống rộng hơn phiên | Hủy/reset theo session, kiểm tra quyền server |
| Test hủy request A nhưng vẫn cố `flush(A)` | HttpTestingController nhận request đã cancelled | Test `cancelled`; dùng fake Promise để mô phỏng late resolve |

### Chẩn đoán theo từng bước

1. **Xác định source:** `FormControl.value` có đúng snapshot đang kiểm tra không? Có nơi nào gọi `setValue`/`patchValue` ngoài input handler không?
2. **Kiểm tra sync errors:** control có `required`, `pattern` hoặc `minlength` làm async không cần chạy không?
3. **Kiểm tra lifecycle:** factory validator trả Observable hữu hạn hay tự `subscribe` rồi trả `of(null)`?
4. **Đếm timer và GET:** tại mốc nào timer bắt đầu, lúc nào request được subscribe?
5. **Quan sát status:** `statusChanges` phát `PENDING`, `INVALID`, `VALID` khi nào; có stream không complete không?
6. **Kiểm tra hủy:** GET A có bị unsubscribe khi B được set; mock test có `cancelled=true` không?
7. **Tìm side effect:** callback HTTP/Promise có gọi `setErrors`, `markAsPending`, `updateValueAndValidity` hoặc ghi một Signal khác không?
8. **Kiểm tra hợp đồng server:** case normalization, 409 khi tạo, 429/rate limit, schema response và auth scope.
9. **Thử kịch bản lỗi:** 503, 404 theo hợp đồng, mạng chậm, đổi nhanh, logout giữa request và submit lại.
10. **Dọn teardown:** subscriptions do component tạo qua `statusChanges` có `takeUntilDestroyed` hay không.

Nếu thêm logging trong validator để debug, **không log username/email đầy đủ ở production** nếu có khả năng đó là thông tin nhận dạng. Log kỹ thuật nên có request ID không nhạy cảm, timestamp, trạng thái và kết quả tổng quát theo chính sách của hệ thống.

## 19. Bài thực hành: tên đăng nhập thay đổi nhanh và Promise đến muộn

Một form đăng ký với dữ liệu học tập độc lập:

- Control `username` bắt buộc 3–20 ký tự, chỉ chữ/số/gạch dưới, bắt đầu bằng chữ cái.
- Async validator kiểm tra `GET /api/users/availability?username=...`; HTTP 200 trả `{available:boolean}`.
- Client chuẩn hóa bằng `trim().toLowerCase()` theo hợp đồng backend không phân biệt hoa/thường.
- Validator chờ `350 ms` trước GET; nếu input đổi, lượt validate cũ phải ngừng được nhận. Khi còn HTTP pending, unsubscribe request cũ.
- GET trả 503 được chuyển thành `{availabilityCheckFailed:true}`.
- Chỉ POST khi form `VALID`; POST có thể trả 409 khi uniqueness bị tranh chấp.
- Component dùng `OnPush` và phải hiển thị thông báo khi async status đổi.

### Tình huống A — timer chưa hết

| Mốc | Sự kiện |
|---|---|
| t=0 ms | Nhập `'anna'`, sync pass, validator A `PENDING` |
| t=150 ms | Chưa có GET A |
| t=220 ms | Đổi thành `'annabelle'`, validator B `PENDING` |
| t=350 ms | Đây từng là hạn timer A |
| t=570 ms | Hạn timer B; gửi GET B |
| t=680 ms | B trả `{available:true}` |

**Câu hỏi:** GET A có được gửi không? Khi nào B hết pending? `distinctUntilChanged` đặt trong một Observable chỉ phát một giá trị có giúp chặn lần check trùng về sau không?

### Tình huống B — A đã có HTTP pending

| Mốc | Sự kiện |
|---|---|
| t=0 ms | Nhập `'anna'` |
| t=350 ms | GET A bắt đầu |
| t=390 ms | Đổi thành `'annabelle'` |
| t=500 ms | Backend A có thể đã xử lý xong ở server |
| t=740 ms | GET B bắt đầu |
| t=800 ms | B trả `{available:false}` |

**Câu hỏi:** Khi B bắt đầu validation ở t=390 ms, GET A có tiếp tục được Angular Forms theo dõi không? Với HttpClient đang pending, `requestA.cancelled` thường ra sao? Form B nên hiện “Tên đã dùng” hay “Tên trống” sau t=800 ms?

### Tình huống C — Promise A resolve sau B

| Mốc | Sự kiện |
|---|---|
| t=0 ms | Promise validation A được tạo cho `'anna'` |
| t=100 ms | Đổi thành `'annabelle'`, tạo Promise B |
| t=250 ms | Promise B resolve `null`, FormControl B `VALID` |
| t=400 ms | Promise A resolve `{usernameTaken:true}` |

**Câu hỏi:** Angular có tự cancel Promise A đang chạy không? Kết quả A có được phép làm FormControl B `INVALID` không? Nếu trong `then` của Promise A có câu `control.setErrors(...)`, vì sao nguy hiểm?

### Tình huống D — kiểm tra thành công rồi tạo tài khoản bị 409

| Mốc | Sự kiện |
|---|---|
| t=0 ms | GET availability cho `'anna'` trả available=true |
| t=150 ms | Người dùng nhấn Tạo tài khoản, gửi POST |
| t=175 ms | Tài khoản khác vừa đăng ký `'anna'` thành công |
| t=230 ms | Server từ chối POST của người dùng hiện tại với HTTP 409 |

**Câu hỏi:** Đây có phải bug của `switchMap` hoặc AsyncValidatorFn không? Ai phải chịu trách nhiệm uniqueness thật? UI nên làm gì với dữ liệu người dùng đã nhập?

### Yêu cầu tự triển khai

1. Tạo `FormControl<string>` nonNullable, sync + async validator theo hợp đồng.
2. Viết factory `AsyncValidatorFn` dùng snapshot, `timer(350)`, `HttpClient` và trả `null/ValidationErrors`.
3. Không gọi `subscribe` hay `setErrors` trong validator.
4. Làm rõ chính sách xử lý HTTP 503 và lỗi JSON.
5. Thiết kế template hiển thị `PENDING`/tên trùng/lỗi kết nối riêng biệt.
6. Khóa lệnh tạo khi form pending/invalid; phản hồi POST 409 không xóa bản nháp.
7. Viết test timer A bị hủy trước GET và GET A bị cancel khi đổi sang B.
8. Viết test Promise A resolve sau Promise B nhưng B vẫn giữ trạng thái chính xác.
9. Nêu cách dùng `updateOn:'blur'` nếu không muốn kiểm tra khi đang gõ.
10. Giải thích vì sao cần backend unique constraint dù đã có async validator.

### Gợi ý tự đối chiếu

1. **A:** Không có GET A vì timer A bị unsubscribe lúc t=220 ms. B GET ở t=570 ms, trả available=true lúc t=680 ms → `VALID` và không còn `PENDING`. Distinct trong mỗi Observable một emission không nhớ lượt kiểm tra trước.
2. **B:** Angular Forms unsub validator A khi B thay value; `HttpClient` thường cancel request A đang chờ. B trả available=false → `INVALID` với `usernameTaken`, **không phải** lỗi của A.
3. **C:** Promise A có thể vẫn chạy; Angular bỏ qua kết quả validator cũ theo lifecycle. Nếu tự gọi `setErrors` từ `then` A thì đã đi vòng qua cơ chế đó và có thể làm B sai.
4. **D:** Đây là TOCTOU. Backend unique constraint và xử lý transaction bảo đảm không tạo trùng. Client giữ input, báo 409, cho chọn tên mới và kiểm tra lại.
5. `PENDING` phải khóa submit; `form.invalid` một mình không phải điều kiện đủ vì status `PENDING` có thể khiến `invalid=false`.
6. `updateOn:'blur'` dời validation từ lần input người dùng sang blur, nhưng `setValue` từ code vẫn có thể revalidate ngay.
7. Có thể thêm `statusChanges.pipe(takeUntilDestroyed(...)).subscribe(() => cdr.markForCheck())` cho OnPush; không tạo effect điều chỉnh `errors`.
8. Test HttpTestingController xác nhận `cancelled`; test fake Promise xác nhận kết quả lỗi thời **không được áp**. Hai test kiểm tra hai khía cạnh khác nhau của cancellation.

## 20. Checklist thiết kế async validator không bị kết quả đến muộn

- [ ] Validator trả **Observable/Promise của chính lượt kiểm tra**, không tự subscribe rồi setErrors?
- [ ] Đã chụp snapshot `control.value` trước timer/HTTP, không đọc lại value từ callback cũ?
- [ ] Sync required/minLength/pattern chạy trước để tránh GET vô nghĩa?
- [ ] Nếu cần delay mỗi lần validate, đã dùng `timer` thay vì `debounceTime(of(value))`?
- [ ] Observable async validator phát kết quả và **complete**, không treo `PENDING` vô hạn?
- [ ] Khi value đổi, validator cũ được Angular unsubscribe; nguồn HTTP có teardown phù hợp?
- [ ] Nếu dùng Promise, có hiểu việc bỏ nhận kết quả **không tự ngừng tác vụ** không?
- [ ] Không có callback Promise/HTTP cũ tự sửa control hoặc writable Signal ngoài vòng quản lý?
- [ ] `ValidationErrors` có khóa riêng cho tên trùng, lỗi không kiểm tra được và các lỗi đặc thù?
- [ ] UI phân biệt `INVALID`, `PENDING`, `VALID` và không báo “đã lưu” từ GET availability?
- [ ] Form chỉ submit khi thực sự valid, không pending và không có POST đang chạy?
- [ ] Lỗi mạng có chính sách fail closed/open rõ, không che lỗi bằng `null` tùy tiện?
- [ ] Có xử lý POST 409/412 khi dữ liệu đổi giữa GET validation và thời điểm ghi?
- [ ] Backend có ràng buộc uniqueness/phân quyền/rate-limit thật, không tin hoàn toàn client?
- [ ] `updateOn:'blur'/'submit'` đã được kiểm thử theo DOM interaction, không chỉ dùng `setValue`?
- [ ] OnPush async status được đánh dấu cập nhật giao diện khi cần?
- [ ] Cache theo key và TTL nếu có; có invalidation khi đổi tenant, session hoặc chính sách?
- [ ] Đã kiểm thử sync invalid không GET, timer cancel, HTTP cancel, Promise đến muộn, lỗi 503, retry và PENDING block submit?

**Điểm cần ghi nhớ:** Async validator không phải HTTP listener tự do. Nó là **một phép kiểm tra gắn với lượt validation hiện hành của FormControl**, phải trả `null` hoặc `ValidationErrors` và hoàn tất. Với kiểm tra qua mạng, dùng `timer → HttpClient Observable` để Angular có thể unsubscribe lượt cũ, không viết `setErrors` trong callback đến muộn, và không nhầm `PENDING` với `VALID`. Sau cùng, dù client vừa nhận “tên còn trống”, **backend vẫn quyết định duy nhất và hợp lệ khi ghi**.

### Tài liệu tham khảo

- [Angular — Validating form input](https://angular.dev/guide/forms/form-validation)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — AsyncValidatorFn](https://angular.dev/api/forms/AsyncValidatorFn)
- [Angular — AsyncValidator](https://angular.dev/api/forms/AsyncValidator)
- [Angular — AbstractControl](https://angular.dev/api/forms/AbstractControl)
- [Angular — FormControl](https://angular.dev/api/forms/FormControl)
- [Angular — FormGroup](https://angular.dev/api/forms/FormGroup)
- [Angular — ChangeDetectorRef](https://angular.dev/api/core/ChangeDetectorRef)
- [Angular — HttpClient](https://angular.dev/guide/http/making-requests)
- [Angular — HTTP testing](https://angular.dev/guide/http/testing)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [RxJS — timer](https://rxjs.dev/api/index/function/timer)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — take](https://rxjs.dev/api/operators/take)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)
- [NgRx — Effects](https://ngrx.io/guide/effects)



