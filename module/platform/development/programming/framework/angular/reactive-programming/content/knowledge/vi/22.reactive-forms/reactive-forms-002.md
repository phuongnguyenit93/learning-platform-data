# Đọc valueChanges, statusChanges và trạng thái control

Một màn hình Angular có thể hiển thị đúng giá trị người dùng vừa gõ nhưng **không biết lúc nào biểu mẫu hợp lệ**, hoặc vừa gọi kiểm tra email bất đồng bộ đã vội bật nút “Lưu”. Lỗi thường đến từ việc xem Reactive Forms chỉ là một tập input HTML, trong khi thật ra **mỗi `AbstractControl` là một mô hình trạng thái có giá trị, validation status, lỗi và lịch sử tương tác**, đồng thời phát sự kiện quan sát được bằng RxJS.

Bài học thuộc chương **Biểu mẫu phản ứng**, module `ANGULAR_REACTIVE_PROGRAMMING`: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm là **đọc đúng `valueChanges`, `statusChanges` và các cờ của control**, tránh trộn form validation với trạng thái request gửi lên server.

Sau khi học, bạn sẽ có thể:

- Dùng `FormControl`, `FormGroup` và typed forms để đọc dữ liệu hiện tại và theo dõi thay đổi.
- Phân biệt `valueChanges` với `statusChanges`, không đồng nhất `VALID`, `INVALID`, `PENDING` và `DISABLED`.
- Giải thích `dirty/pristine`, `touched/untouched`, `errors`, `pending` và `disabled`.
- Hiểu thời điểm phát event, quan hệ control con–cha, `updateOn`, `emitEvent` và `onlySelf`.
- Kết nối Observable form với Angular `AsyncPipe`, `toSignal` và OnPush, kiểm soát HTTP bất đồng bộ.
- Viết kiểm thử quyết định cho state và chuỗi emission bằng Jasmine, TestBed, `HttpTestingController`.

## 1. Reactive Forms là mô hình trạng thái, không chỉ là giá trị input

Angular Reactive Forms gồm ba lớp quan trọng:

- **`FormControl<T>`**: một control đơn lẻ, ví dụ email hoặc số lượng.
- **`FormGroup<TControls>`**: nhóm nhiều control có tên, ví dụ một biểu mẫu đăng ký.
- **`FormArray<TControl>`**: dãy control có số lượng thay đổi, ví dụ các dòng sản phẩm.

Các lớp trên kế thừa **`AbstractControl`**, cung cấp state và stream quan sát được.

```ts
import {
  FormControl, FormGroup, Validators
} from '@angular/forms';

const form = new FormGroup({
  name: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(3)]
  }),
  email: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.email]
  })
});

console.log(form.controls.name.value); // ''
console.log(form.value);                // { name: '', email: '' }
console.log(form.valid);                // false: hai trường required còn rỗng.
console.log(form.status);               // 'INVALID'
```

Giá trị trong control hiện tại được đọc **đồng bộ** bằng `control.value` hoặc `form.getRawValue()`. Còn các stream `valueChanges` và `statusChanges` dùng khi cần **phản ứng với những thay đổi xảy ra về sau**.

```text
                User input / setValue / reset / enable / disable
                                  |
                             AbstractControl
                          /        |          \
                         v         v           v
                      value      status     interaction flags
                         |         |           |
                  valueChanges statusChanges   events
                         \         |           /
                          \        v          /
                        Angular component / facade
                                    |
                    AsyncPipe / toSignal / subscription
                                    |
                               OnPush template
```

**Điểm phân biệt:** `control.value` là *snapshot hiện tại*, còn `control.valueChanges` là **Observable các lần thay đổi**, không phải một `BehaviorSubject` tự phát giá trị hiện có ngay khi subscribe.

## 2. Đọc `valueChanges`: khi nào có emission?

`valueChanges` là Observable đa hướng do Angular cung cấp. Nó phát khi giá trị control được cập nhật theo contract của Forms, bao gồm **thay đổi từ UI và cập nhật bằng API**, trừ khi caller tắt emission bằng tùy chọn thích hợp.

```ts
import { FormControl } from '@angular/forms';

const quantity = new FormControl(1, { nonNullable: true });

const received: number[] = [];
const subscription = quantity.valueChanges.subscribe(value => {
  received.push(value);
});

console.log(received); // []: subscribe không tự phát giá trị 1.

quantity.setValue(2);
quantity.patchValue(3);

console.log(quantity.value); // 3
console.log(received);       // [2, 3]

subscription.unsubscribe();
```

Nếu giao diện cần **giá trị ban đầu lẫn các giá trị sau**, có thể dùng `startWith`:

```ts
import { startWith } from 'rxjs';

const quantity$ = quantity.valueChanges.pipe(
  startWith(quantity.value)
);
```

Trong trường hợp giá trị có thể đã đổi **trước thời điểm một consumer đến muộn subscribe**, có thể đọc snapshot khi đăng ký bằng `defer`:

```ts
import { defer, startWith } from 'rxjs';

const currentAndFuture$ = defer(() =>
  quantity.valueChanges.pipe(
    startWith(quantity.value)
  )
);
```

Sự khác biệt nhỏ nhưng quan trọng: `startWith(quantity.value)` được truyền giá trị tại **lúc xây dựng pipeline**; `defer` cho phép lấy `quantity.value` đúng **lúc consumer subscribe**.

### 2.1. `valueChanges` không chỉ dành cho người dùng gõ phím

```ts
const name = new FormControl('', { nonNullable: true });

name.valueChanges.subscribe(value => console.log('next:', value));

name.setValue('An');       // Phát 'An'.
name.patchValue('Bình');   // Phát 'Bình'.
name.reset();              // Phát '' vì nonNullable + defaultValue.

name.disable();            // Mặc định cũng có thể phát valueChanges.
name.enable();             // Mặc định cũng có thể phát valueChanges.
```

Đặc biệt, **`disable()` và `enable()` có thể phát `valueChanges` lẫn `statusChanges`**, mặc dù text người dùng không đổi. Vì vậy nếu một pipeline gửi request chỉ vì có emission, hãy kiểm tra ngữ nghĩa: đó có phải thay đổi cần query không, hay chỉ là control vừa được disable?

Nếu muốn phân biệt **thao tác người dùng thực sự** với **việc code gán giá trị**, không nên xem `valueChanges` là bằng chứng nguồn thay đổi. Cần sự kiện/intent riêng khi nghiệp vụ đòi hỏi, hoặc dùng `emitEvent: false` một cách có chủ đích cho các lần đồng bộ state không nên kích hoạt pipeline.

### 2.2. Emission có thể lặp lại cùng giá trị

`setValue('An')` nhiều lần vẫn có thể tạo các emission mặc dù giá trị bằng nhau. Khi chỉ cần phản ứng nếu nội dung thực sự khác, thêm `distinctUntilChanged`:

```ts
import { distinctUntilChanged, map } from 'rxjs';

const normalizedName$ = name.valueChanges.pipe(
  map(value => value.trim()),
  distinctUntilChanged()
);
```

Với `FormGroup.valueChanges` trả object mới, `distinctUntilChanged()` mặc định so sánh **tham chiếu**, không tự so sánh sâu tất cả field. Nếu cần so sánh theo dữ liệu nghiệp vụ, hãy chọn những field quan trọng hoặc viết comparator rõ ràng.

## 3. Đọc `statusChanges`: giá trị hợp lệ, lỗi và quá trình kiểm tra

Mỗi control có một chuỗi trạng thái validation, biểu diễn bằng `status` và `statusChanges`.

| `status` | Ý nghĩa | Các cờ liên quan |
|---|---|---|
| `'VALID'` | Các điều kiện validation hiện tại hợp lệ | `valid === true` |
| `'INVALID'` | Có lỗi validation hiện tại | `invalid === true`, thường `errors !== null` ở control phù hợp |
| `'PENDING'` | Đang chờ validator bất đồng bộ hoàn tất | `pending === true` |
| `'DISABLED'` | Control bị vô hiệu hóa, loại khỏi nhiều quy tắc validation/aggregate của cha | `disabled === true` |

Không được viết `if (!control.valid)` rồi coi tất cả là lỗi validation: `!valid` cũng đúng khi `PENDING` hoặc `DISABLED`. Để quyết định nút submit, có thể disable khi **`form.invalid || form.pending || form.disabled`**, hoặc chủ động chỉ cho gửi khi `form.status === 'VALID'`.

```ts
import { FormControl, Validators } from '@angular/forms';

const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.email]
});

console.log(email.status); // 'INVALID'

const statuses: string[] = [];
const sub = email.statusChanges.subscribe(status => {
  statuses.push(status);
});

email.setValue('person@example.com');
console.log(email.status); // 'VALID'
console.log(statuses);     // Thường chứa 'VALID'.

email.setValue('not-an-email');
console.log(email.status); // 'INVALID'

sub.unsubscribe();
```

**`statusChanges` không phải chỉ phát khi status khác status trước**: nếu validator được chạy lại qua các API cập nhật, stream có thể phát status giống lần trước. Nếu consumer chỉ cần **chuyển trạng thái**, có thể dùng:

```ts
import { distinctUntilChanged, startWith } from 'rxjs';

const status$ = email.statusChanges.pipe(
  startWith(email.status),
  distinctUntilChanged()
);
```

### 3.1. `PENDING` là trạng thái có ý nghĩa

Nếu control có async validator (ví dụ kiểm email đã tồn tại), status thường đi qua:

```text
Người dùng nhập email
      |
  Đồng bộ Validators.required / email
      |
  Nếu sync validation đủ điều kiện
      |
   AsyncValidatorFn chạy
      |
  status = PENDING
      |
  HTTP hoặc Promise hoàn tất
      |
  status = VALID hoặc INVALID
```

Không thể coi `PENDING` là “hợp lệ vì hiện chưa có errors”. Trước khi async validator trả kết quả, yêu cầu xác thực dữ liệu chưa hoàn tất. Tương tự, khi một field có lỗi sync, Angular có thể **không chạy async validator**, vì điều kiện đồng bộ chưa đạt.

### 3.2. Khi status của cha khác status của con

Một `FormGroup` tổng hợp trạng thái từ các con:

- Nếu một con bị invalid, nhóm có thể `INVALID`.
- Khi có async validation chưa xong, nhóm có thể `PENDING`.
- Khi các con hợp lệ, nhóm có thể `VALID`.
- Khi nhóm bị disable, status là `DISABLED`.

Đừng suy ra toàn form hợp lệ chỉ vì riêng `email.status === 'VALID'`. Các control khác, cross-field validators và trạng thái group có thể khác.

## 4. Các cờ trạng thái: `dirty`, `touched`, `pristine`, `untouched`

Validation status nói về **dữ liệu hợp lệ không**; interaction flags nói về **người dùng đã tương tác như thế nào**.

| Thuộc tính | Ý nghĩa | Thường dùng để |
|---|---|---|
| `pristine` | Control chưa được đánh dấu đã thay đổi từ tương tác UI | Quyết định có hiển thị trạng thái “chưa chỉnh sửa” |
| `dirty` | Control đã được đánh dấu thay đổi qua tương tác UI hoặc gọi API mark | Hiển thị “có thay đổi cần lưu” với điều kiện bổ sung |
| `untouched` | Control chưa được đánh dấu người dùng rời khỏi/đụng tới | Hoãn hiện lỗi khi người dùng chưa tương tác |
| `touched` | Control được đánh dấu đã chạm, thường sau `blur` | Bắt đầu hiển thị lỗi theo UX |
| `valid / invalid` | Kết quả kiểm tra dữ liệu | Validation và submit |
| `pending` | Validator bất đồng bộ đang chạy | Trạng thái “đang kiểm tra” |
| `disabled / enabled` | Control có tham gia biểu mẫu/validation theo chính sách | Bật/tắt tương tác và payload |
| `errors` | Object lỗi validation hoặc `null` | Thông điệp lỗi theo loại |

### 4.1. `dirty` khác với “giá trị hiện tại khác giá trị server”

```ts
const title = new FormControl('Ban đầu', { nonNullable: true });

console.log(title.pristine); // true
title.setValue('Bản mới');

console.log(title.value); // 'Bản mới'
console.log(title.dirty); // Không được mặc định là true
                          // chỉ vì gọi setValue bằng code.

title.markAsDirty();
console.log(title.dirty); // true
title.markAsPristine();
console.log(title.pristine); // true
```

Theo cơ chế Reactive Forms, `dirty` chủ yếu ghi nhận thay đổi từ **tương tác UI** hoặc thay đổi state qua API `markAsDirty`; gán giá trị bằng `setValue` theo chương trình **không đồng nghĩa** tự đánh dấu người dùng đã chỉnh sửa.

Ngược lại, người dùng sửa rồi hoàn nguyên giá trị ban đầu, `dirty` vẫn có thể true. Nếu cần biết **có thay đổi thực sự so với dữ liệu server hay không**, so sánh snapshot hiện tại với bản gốc theo field có ý nghĩa, đừng dùng `dirty` làm bằng chứng duy nhất.

### 4.2. `touched` khác với `dirty`

Một input có thể được focus rồi blur mà chưa đổi ký tự: `touched=true` nhưng `dirty=false`. Một input có thể được người dùng sửa khi còn focus: `dirty=true` nhưng `touched=false` cho đến khi blur.

Ví dụ chính sách UX:

```ts
function shouldShowEmailError(control: FormControl<string>,
                              submitted: boolean): boolean {
  return control.invalid && (control.touched || submitted);
}
```

**Tại sao không dùng `invalid` đơn độc?** Vì một trường `required` rỗng thường đã `INVALID` ngay lúc tạo form; báo lỗi đỏ trước khi người dùng làm gì có thể gây khó chịu.

### 4.3. `markAllAsTouched()` không tương đương submit API

Khi người dùng bấm Lưu trên form sai:

```ts
form.markAllAsTouched();

if (form.invalid || form.pending) {
  return;
}
```

`markAllAsTouched()` giúp lỗi hiện ở các trường đã thiếu dữ liệu; nó **không sửa giá trị**, không gửi HTTP và không làm field hợp lệ. Cần thêm chính sách business error cho POST/PUT phía server sau khi validation client hoàn thành.

## 5. `errors`: đọc lỗi theo key, không nhầm với lỗi HTTP

`control.errors` là `ValidationErrors | null`. Đối với `Validators.required`, `Validators.email` và `Validators.minLength`, object có các key lỗi tương ứng.

```ts
import { FormControl, Validators } from '@angular/forms';

const username = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.minLength(3)]
});

console.log(username.hasError('required'));  // true

username.setValue('ab');
console.log(username.hasError('minlength')); // true
console.log(username.getError('minlength')); // Object mô tả
                                           // requiredLength/actualLength.

username.setValue('alice');
console.log(username.valid);                // true
console.log(username.errors);               // null
```

Trong template, thông điệp nên đọc theo loại lỗi:

```html
@if (form.controls.username.touched &&
     form.controls.username.hasError('required')) {
  <p id="username-required">Vui lòng nhập tên.</p>
} @else if (form.controls.username.touched &&
            form.controls.username.hasError('minlength')) {
  <p id="username-short">Tên cần ít nhất 3 ký tự.</p>
}
```

Không hiển thị trực tiếp toàn bộ `errors` object như một câu lỗi cho người dùng. Việc có key lỗi phù hợp giúp localization, accessibility và xử lý field-level error tốt hơn.

### 5.1. Lỗi validation và lỗi submit là hai phạm vi khác

Ví dụ `form.controls.email.hasError('email')` nghĩa là email sai cú pháp trên client. Còn `POST /api/register` có thể trả `409` “đã đăng ký” khi mọi field validation client đều hợp lệ.

Đó là **submit operation error**, không tự động là `statusChanges === 'INVALID'` của control. Có thể dùng:

```ts
type SubmitState =
  | { kind: 'idle' }
  | { kind: 'submitting' }
  | { kind: 'success' }
  | { kind: 'error'; message: string };
```

và giữ bằng Signal/service riêng. Nếu backend trả lỗi field có cấu trúc, có thể ánh xạ sang control theo policy rõ ràng, nhưng phải nhớ các lỗi gán qua `setErrors` có thể bị **ghi đè khi validation chạy lại**.

### 5.2. `setErrors` không phải kho lưu lỗi vĩnh viễn

```ts
const code = new FormControl('ABC', { nonNullable: true });

code.setErrors({ serverConflict: true });
console.log(code.invalid); // true

code.setValue('DEF');      // Revalidation có thể thay errors
                           // theo validators hiện tại.
```

Vì vậy, nếu cần giữ lỗi nghiệp vụ qua nhiều lượt sửa hoặc retry, nên có mô hình riêng hoặc validator phù hợp. Không dùng `setErrors` như một biến toàn cục không có chủ sở hữu.

## 6. FormGroup và FormControl con: thời điểm emission quan trọng

Khi đọc `child.valueChanges`, giá trị của chính child đã được cập nhật, nhưng **giá trị aggregate của parent có thể chưa được cập nhật tại thời điểm callback đó chạy**.

```ts
import { FormControl, FormGroup } from '@angular/forms';

const form = new FormGroup({
  first: new FormControl('', { nonNullable: true }),
  last: new FormControl('', { nonNullable: true })
});

form.controls.first.valueChanges.subscribe(first => {
  console.log('child:', first);
  console.log('parent snapshot:', form.value);
  // Snapshot parent ở đúng callback này có thể còn là bản trước.
});

form.valueChanges.subscribe(current => {
  console.log('form aggregate:', current);
});

form.controls.first.setValue('An');
```

Tại thời điểm Angular phát `valueChanges` của control con, parent được cập nhật theo cơ chế truyền trạng thái sau đó. Vì vậy đừng viết logic phụ thuộc **aggregate parent mới nhất** bên trong callback giá trị của child rồi coi thứ tự đó luôn đúng.

**Giải pháp:**

- Nếu cần **cả form**, subscribe `form.valueChanges` thay vì từng child.
- Nếu chỉ cần một field, đọc chính giá trị `value` được callback cung cấp.
- Nếu muốn gộp state/flags của root, dùng `form.events` trên **control cha** ở phiên bản Angular hỗ trợ.
- Tránh “sửa” timing bằng `setTimeout(0)` nếu bài toán chỉ cần chọn đúng stream.

### 6.1. Parent `statusChanges` cũng có ngữ nghĩa riêng

Trong một form có cross-field validator, status cuối của nhóm có thể khác status từng field. Hãy subscribe `form.statusChanges` nếu quyết định “có thể submit cả form hay không”, không chỉ `email.statusChanges`.

```ts
const formStatus$ = form.statusChanges.pipe(
  startWith(form.status),
  distinctUntilChanged()
);
```

Nếu chỉ quan tâm một control, theo dõi chính control đó; tránh biến mọi validation update của cả form thành công việc nặng không cần thiết.

## 7. Unified `events`: đọc value, status, touched và pristine cùng một nơi

Trong Angular hiện đại, `AbstractControl.events` cung cấp luồng sự kiện có kiểu cho **value/status và các thay đổi trạng thái tương tác**, giúp giảm việc phải nối nhiều stream khi view model cần cả `touched`, `dirty` và `status`.

Một số event classes thường gặp:

| Event | Thông tin | Tình huống |
|---|---|---|
| `ValueChangeEvent` | `value` | Control thay đổi giá trị |
| `StatusChangeEvent` | `status` | Kết quả validation/control status thay đổi |
| `TouchedChangeEvent` | `touched` | Control được mark touched/untouched |
| `PristineChangeEvent` | `pristine` | Control được mark pristine/dirty |
| `FormResetEvent` | Sự kiện reset form | Form được reset |
| `FormSubmittedEvent` | Sự kiện submit form | Form submit qua directive |

```ts
import {
  FormControl,
  ValueChangeEvent,
  StatusChangeEvent,
  TouchedChangeEvent,
  PristineChangeEvent
} from '@angular/forms';

const control = new FormControl('', { nonNullable: true });

const sub = control.events.subscribe(event => {
  if (event instanceof ValueChangeEvent) {
    console.log('Giá trị:', event.value);
  } else if (event instanceof StatusChangeEvent) {
    console.log('Status:', event.status);
  } else if (event instanceof TouchedChangeEvent) {
    console.log('Touched:', event.touched);
  } else if (event instanceof PristineChangeEvent) {
    console.log('Pristine:', event.pristine);
  }
});

control.setValue('An');
control.markAsTouched();
sub.unsubscribe();
```

`events` rất hữu ích khi template OnPush cần được thông báo **khi chỉ flag thay đổi**, ví dụ `markAsTouched()` mà không sửa giá trị. Nếu chỉ subscribe `valueChanges` để tạo snapshot, bạn có thể bỏ lỡ thời điểm UI cần cập nhật lỗi sau blur/touched.

### 7.1. `events` cũng không tự phát snapshot đầu tiên

Tương tự `valueChanges`, `events` là luồng thay đổi, không phải store có initial snapshot. Dùng `startWith` để đưa trạng thái hiện tại vào view model:

```ts
import { map, startWith } from 'rxjs';

const state$ = control.events.pipe(
  startWith(null),
  map(() => ({
    value: control.value,
    status: control.status,
    touched: control.touched,
    dirty: control.dirty,
    errors: control.errors
  }))
);
```

Đây là **một giá trị dẫn xuất từ control hiện tại** mỗi khi nhận event. Khi dùng trên `FormGroup`, subscribe **`form.events`** để quan sát trạng thái tổng hợp sau khi cập nhật parent. Nếu quan sát event ở control con và đọc `form.value` trong cùng callback, vẫn phải để ý thứ tự cập nhật như phần 6.

### 7.2. `event.source` giúp xác định nguồn

Với nhóm nhiều control, các event cung cấp thông tin nguồn phát. Có thể dùng `event.source` để biết control nào khởi phát một thay đổi. Nhưng không nên hardcode toàn bộ business logic vào việc so sánh identity của hàng trăm control; nếu cần state theo từng field, cân nhắc định danh field rõ ràng ở layer form/facade.

## 8. `updateOn`: khi nào value/validation từ UI được commit?

Mặc định, control dùng chiến lược `updateOn: 'change'`; Angular còn hỗ trợ `'blur'` và `'submit'`.

```ts
import { FormControl, Validators } from '@angular/forms';

const search = new FormControl('', {
  nonNullable: true,
  updateOn: 'change'
});

const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.email],
  updateOn: 'blur'
});
```

| `updateOn` | Thay đổi từ UI thường được áp dụng khi nào? | Thường phù hợp |
|---|---|---|
| `'change'` | Khi người dùng nhập/thay đổi giá trị | Tìm kiếm tức thời, phụ thuộc field |
| `'blur'` | Khi input mất focus | Giảm validation khi gõ, kiểm field sau khi rời |
| `'submit'` | Khi form được submit qua ngữ cảnh form directive | Form lớn, muốn xử lý sau khi người dùng gửi |

### 8.1. `updateOn: 'blur'` không phải `debounceTime`

`debounceTime(300)` nhận emission sau 300 ms không có giá trị mới. Còn `updateOn: 'blur'` **trì hoãn việc chuyển giá trị nhập từ UI vào model control đến blur**, có thể kéo dài tùy ý cho tới khi focus mất. Hai cơ chế không tương đương.

```ts
const username = new FormControl('', {
  nonNullable: true,
  validators: [Validators.minLength(3)],
  updateOn: 'blur'
});

username.valueChanges.subscribe(value => {
  console.log('Committed value:', value);
});
```

Khi người dùng gõ `'abc'` nhưng chưa blur, `username.value` từ UI có thể chưa cập nhật theo lịch `updateOn`; khi blur, Angular mới commit giá trị và chạy validation thích hợp.

### 8.2. `setValue` theo chương trình vẫn là cập nhật chủ động

```ts
username.setValue('admin');
console.log(username.value); // 'admin' ngay.
```

`updateOn` chủ yếu kiểm thời điểm **cập nhật từ view/UI**. Không nên diễn giải rằng mọi lệnh `setValue` đều bị hoãn tới blur/submit.

### 8.3. Group có thể cung cấp mặc định cho child

```ts
const form = new FormGroup(
  {
    name: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required]
    }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.email]
    })
  },
  { updateOn: 'submit' }
);
```

Các control không cấu hình `updateOn` riêng có thể kế thừa chiến lược từ parent. Khi dùng `'submit'`, cần có `ReactiveFormsModule` và form directive để việc submit từ view được xử lý theo cơ chế Forms; gọi một method `save()` bất kỳ không nhất thiết tương đương một sự kiện submit qua directive.

**Quy tắc chọn:** nếu màn hình cần live search, `updateOn: 'submit'` sẽ làm stream nhập liệu không phát theo từng ký tự như bạn mong. Nếu kiểm username bất đồng bộ có chi phí lớn, `updateOn: 'blur'` hoặc chiến lược RxJS debounce theo đúng UX có thể phù hợp hơn.

## 9. `emitEvent: false`, `onlySelf` và cập nhật có chủ đích

Nhiều API Forms hỗ trợ options điều chỉnh **thông báo** và **lan truyền lên parent**.

### 9.1. `emitEvent: false` không có nghĩa “không đổi giá trị”

```ts
const city = new FormControl('Hà Nội', { nonNullable: true });

const values: string[] = [];
city.valueChanges.subscribe(value => values.push(value));

city.setValue('Đà Nẵng', { emitEvent: false });

console.log(city.value); // 'Đà Nẵng': giá trị đã đổi.
console.log(values);     // []: không có emission từ lần set này.
```

Tùy chọn này hữu ích khi:

- Nạp dữ liệu server vào form nhưng không muốn tạo request preview/search ngay.
- Chuẩn hóa một giá trị sau khi người dùng nhập, cần tránh vòng `valueChanges -> setValue -> valueChanges`.
- Khởi tạo lại field từ một nguồn state có thẩm quyền.

Nhưng nó cũng có chi phí: các subscriber dựa vào `valueChanges/statusChanges/events` **không được thông báo** về cập nhật này. Nếu một `toSignal` đang lấy state chỉ từ stream ấy, snapshot Signal có thể không phản ánh lần cập nhật bị tắt event. Hãy sử dụng có chủ đích và đồng bộ state cần thiết ở layer owner.

### 9.2. `onlySelf: true` giới hạn lan truyền lên parent

```ts
const form = new FormGroup({
  a: new FormControl(1, { nonNullable: true }),
  b: new FormControl(2, { nonNullable: true })
});

form.controls.a.setValue(10, {
  onlySelf: true
});

// Control a đã đổi; aggregate của parent có thể chưa được cập nhật
// cho tới khi có lần update chính thức.
form.updateValueAndValidity();
```

`onlySelf` chủ yếu dùng khi đang thực hiện nhiều cập nhật con và muốn quyết định khi nào parent tổng hợp lại. Không nên thêm `onlySelf: true` tùy tiện rồi mong `form.valueChanges` vẫn phản ánh mọi thao tác con ngay lập tức.

### 9.3. Tạo vòng lặp vì lắng nghe rồi ghi lại cùng control

```ts
const code = new FormControl('', { nonNullable: true });

// KHÔNG nên: có thể tự kích hoạt lại valueChanges vô hạn.
code.valueChanges.subscribe(value => {
  code.setValue(value.trim());
});
```

Một cách có guard:

```ts
code.valueChanges.subscribe(value => {
  const trimmed = value.trim();
  if (trimmed !== value) {
    code.setValue(trimmed, { emitEvent: false });
  }
});
```

Đây là ví dụ **trường hợp bắt buộc ghi đồng bộ lại input**, không phải khuyến nghị luôn chuẩn hóa bằng subscribe. Thường có thể áp dụng `map/trim` trong luồng dữ liệu đọc hoặc chuẩn hóa khi submit, tránh sửa model lặp và khó xác định source of truth.

## 10. `setValue`, `patchValue`, `reset` và dữ liệu control disabled

### 10.1. `setValue` khác `patchValue`

```ts
const form = new FormGroup({
  name: new FormControl('', { nonNullable: true }),
  email: new FormControl('', { nonNullable: true })
});

// setValue của FormGroup đòi hỏi tất cả key cần thiết:
form.setValue({
  name: 'An',
  email: 'an@example.com'
});

// patchValue cập nhật một phần:
form.patchValue({
  name: 'Bình'
});
```

Nếu UI nhận một response API có thiếu field, `patchValue` có thể thích hợp để nạp phần có sẵn; nhưng đừng dùng nó để che sai contract của một response đáng lẽ phải đầy đủ.

### 10.2. `reset()` và `nonNullable`

```ts
const nullable = new FormControl('ban đầu');
nullable.reset();
console.log(nullable.value); // null theo mặc định.

const nonNullable = new FormControl('ban đầu', {
  nonNullable: true
});

nonNullable.setValue('đã sửa');
nonNullable.reset();

console.log(nonNullable.value); // 'ban đầu'.
```

`nonNullable: true` vừa giúp kiểu TypeScript, vừa thay đổi giá trị reset mặc định. Với một form soạn thảo, cần quyết định reset về **giá trị mặc định khi tạo control** hay về **snapshot nhận từ server**. Nếu muốn reset theo dữ liệu server mới, cung cấp giá trị cụ thể trong `reset(...)`.

`reset` còn tác động đến interaction flags (thường trả pristine/untouched), đồng thời có thể phát stream theo options. Đừng chỉ nhìn `valueChanges` để suy ra người dùng có bấm nút “Reset” hay không.

### 10.3. Disabled controls và `getRawValue()`

```ts
const form = new FormGroup({
  id: new FormControl('P01', { nonNullable: true }),
  name: new FormControl('Bàn phím', { nonNullable: true })
});

form.controls.id.disable();

console.log(form.controls.id.value); // 'P01' vẫn tồn tại.
console.log(form.value);            // Thường là { name: 'Bàn phím' }
console.log(form.getRawValue());    // { id: 'P01', name: 'Bàn phím' }
```

Khi nhóm còn enabled, disabled child thường **không nằm trong aggregate `form.value`** và không tham gia validation của parent như control enabled. `getRawValue()` lấy cả giá trị disabled; đây là khác biệt quan trọng khi tạo payload gửi server.

**Cẩn thận:** disabled không phải cơ chế bảo mật. Người dùng vẫn có thể sửa request mạng bằng công cụ bên ngoài. Server phải xác thực ID, quyền và giá trị cho phép theo chính sách nghiệp vụ.

### 10.4. `DISABLED` không đồng nghĩa `VALID`

```ts
const control = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required]
});

control.disable();
console.log(control.status);  // 'DISABLED'
console.log(control.valid);   // false
console.log(control.invalid); // false
```

Một control disabled **không có kết quả validation hợp lệ theo nghĩa `VALID`**. Vì vậy nút submit nên dựa vào trạng thái toàn form và policy nghiệp vụ, không chỉ kiểm `!form.invalid` nếu `PENDING` hoặc `DISABLED` có thể xảy ra.

## 11. Angular OnPush: nối trạng thái form vào template

Reactive Forms cập nhật DOM input qua các directive của Forms, nhưng một component OnPush muốn hiển thị **giá trị trạng thái tổng hợp** vẫn cần một đường notification rõ ràng.

Hai lựa chọn phổ biến:

- `AsyncPipe` tiêu thụ Observable view model.
- `toSignal` chuyển Observable thành Signal để dùng `computed` và template.

### 11.1. Chọn root `form.events` khi cần cả flags

Một component ngắn:

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy, Component
} from '@angular/core';
import {
  FormControl, FormGroup, ReactiveFormsModule, Validators
} from '@angular/forms';
import { map, startWith } from 'rxjs';

@Component({
  selector: 'app-feedback-form',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <label for="topic">Chủ đề</label>
      <input id="topic" formControlName="topic" />

      @if (view$ | async; as view) {
        <p>Giá trị: {{ view.topic }}</p>
        <p>Status: {{ view.status }}</p>
        <p>Dirty: {{ view.dirty }}</p>
        <p>Touched: {{ view.touched }}</p>

        @if (view.showTopicRequired) {
          <p role="alert">Vui lòng nhập chủ đề.</p>
        }
      }

      <button type="submit" [disabled]="form.pending">
        Gửi
      </button>
    </form>
  `
})
export class FeedbackFormComponent {
  readonly form = new FormGroup({
    topic: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required]
    })
  });

  readonly view$ = this.form.events.pipe(
    startWith(null),
    map(() => {
      const control = this.form.controls.topic;

      return {
        topic: control.value,
        status: this.form.status,
        dirty: control.dirty,
        touched: control.touched,
        showTopicRequired:
          control.touched && control.hasError('required')
      };
    })
  );

  submit(): void {
    this.form.markAllAsTouched();
    if (this.form.status !== 'VALID') return;

    // Gọi service submit theo nghiệp vụ; không làm I/O trong validator.
  }
}
```

Trong ví dụ:

- `form.events` là nguồn thông báo mỗi khi một thay đổi form/control được báo theo contract.
- `startWith(null)` tạo snapshot đầu cho `AsyncPipe`.
- `map` đọc **giá trị hiện tại** và flags, không lưu thêm bản sao mutable.
- `AsyncPipe` mark OnPush view để các nhãn trạng thái hiển thị thay đổi.
- `markAllAsTouched` có thể phát các event touched, giúp xuất hiện lỗi khi submit không hợp lệ.

**Lưu ý:** nội dung snippet này cho mục đích minh họa trạng thái; API gửi form thật sẽ cần `SubmitState` độc lập và dọn subscription/khả năng cancel đúng nghiệp vụ.

### 11.2. `toSignal` khi component cần đọc state đồng bộ

```ts
import { computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map, startWith } from 'rxjs';

// Đoạn code bên trong component có thuộc tính form.
readonly formSnapshot = toSignal(
  this.form.events.pipe(
    startWith(null),
    map(() => ({
      status: this.form.status,
      value: this.form.getRawValue(),
      touched: this.form.touched,
      dirty: this.form.dirty
    }))
  ),
  {
    initialValue: {
      status: this.form.status,
      value: this.form.getRawValue(),
      touched: this.form.touched,
      dirty: this.form.dirty
    }
  }
);

readonly canSubmit = computed(
  () => this.formSnapshot().status === 'VALID'
);
```

`toSignal` **subscribe ngay lúc được tạo** và tự dọn theo injection context mặc định. `computed` chỉ suy ra một điều kiện từ snapshot. Không cần `toSignal` cho từng field nếu root view model đã đủ và bạn muốn một nguồn trạng thái UI nhất quán.

Nếu code dùng `form.patchValue(..., { emitEvent: false })`, stream không được báo, nên `formSnapshot()` có thể chưa phản ánh giá trị đó. Đây là lý do quan trọng phải kiểm soát `emitEvent` theo ownership của form.

### 11.3. Chỉ đọc `control.touched` trong template có đủ không?

Một biểu thức `{{ form.controls.email.touched }}` đọc **boolean thường** từ Forms, không phải một Signal. Nếu programmatically gọi `markAsTouched` từ một callback mà OnPush view không được đánh dấu, template có thể không render lại đúng lúc.

Đọc form flags qua `form.events` và `AsyncPipe/toSignal` là một cách tạo cầu nối có chủ đích. Sự kiện blur của UI thường cũng dẫn đến check view, nhưng đừng dựa vào một click/blur khác xuất hiện tình cờ khi trạng thái được đổi từ service/SDK.

## 12. Ví dụ end-to-end: form hồ sơ với trạng thái hiển thị rõ ràng

Mục tiêu:

1. Email và tên có sync validation.
2. UI cho biết status, flags và lỗi từng field.
3. Submit chỉ chạy khi form `VALID` và chưa gửi request khác.
4. Lỗi HTTP lưu trong **submit state riêng**, không gán nhầm vào `form.errors`.
5. Ngăn submit trùng cùng biểu mẫu.
6. Khi component bị destroy, subscription HTTP thuộc component được dọn.

### 12.1. Component hoàn chỉnh

```ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, DestroyRef,
  computed, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  FormControl, FormGroup, ReactiveFormsModule, Validators
} from '@angular/forms';
import { map, startWith } from 'rxjs';

interface ProfilePayload {
  fullName: string;
  email: string;
}

type SubmitState =
  | { kind: 'idle' }
  | { kind: 'submitting' }
  | { kind: 'success' }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-profile-editor',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()" novalidate>
      @if (formVm$ | async; as vm) {
        <div>
          <label for="profile-name">Họ tên</label>
          <input id="profile-name"
                 formControlName="fullName"
                 aria-describedby="name-error" />

          @if (vm.showNameRequired) {
            <p id="name-error" role="alert">Vui lòng nhập họ tên.</p>
          } @else if (vm.showNameTooShort) {
            <p id="name-error" role="alert">
              Họ tên cần ít nhất 3 ký tự.
            </p>
          }

          <p>Đã chạm: {{ vm.nameTouched }}</p>
          <p>Đã sửa: {{ vm.nameDirty }}</p>
        </div>

        <div>
          <label for="profile-email">Email</label>
          <input id="profile-email"
                 type="email"
                 formControlName="email"
                 aria-describedby="email-error" />

          @if (vm.showEmailRequired) {
            <p id="email-error" role="alert">Vui lòng nhập email.</p>
          } @else if (vm.showEmailInvalid) {
            <p id="email-error" role="alert">
              Email không đúng định dạng.
            </p>
          }
        </div>
      }

      <button type="submit"
              [disabled]="form.status !== 'VALID' ||
                          submitState().kind === 'submitting'">
        {{ submitState().kind === 'submitting'
            ? 'Đang lưu...' : 'Lưu hồ sơ' }}
      </button>

      @if (submitState().kind === 'success') {
        <p role="status">Đã lưu hồ sơ.</p>
      }
      @if (submitError(); as message) {
        <p role="alert">{{ message }}</p>
      }
    </form>
  `
})
export class ProfileEditorComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly form = new FormGroup({
    fullName: new FormControl('', {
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

  readonly submitState = signal<SubmitState>({ kind: 'idle' });

  readonly submitError = computed(() => {
    const state = this.submitState();
    return state.kind === 'error' ? state.message : null;
  });

  readonly formVm$ = this.form.events.pipe(
    startWith(null),
    map(() => {
      const name = this.form.controls.fullName;
      const email = this.form.controls.email;

      return {
        nameTouched: name.touched,
        nameDirty: name.dirty,
        showNameRequired:
          name.touched && name.hasError('required'),
        showNameTooShort:
          name.touched && name.hasError('minlength'),
        showEmailRequired:
          email.touched && email.hasError('required'),
        showEmailInvalid:
          email.touched && email.hasError('email')
      };
    })
  );

  submit(): void {
    this.form.markAllAsTouched();

    if (this.form.status !== 'VALID') return;
    if (this.submitState().kind === 'submitting') return;

    const payload: ProfilePayload = this.form.getRawValue();
    this.submitState.set({ kind: 'submitting' });

    this.http.put<void>('/api/profile', payload).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: () => {
        this.submitState.set({ kind: 'success' });
        this.form.markAsPristine();
      },
      error: () => {
        this.submitState.set({
          kind: 'error',
          message: 'Không thể lưu hồ sơ. Hãy thử lại.'
        });
      }
    });
  }
}
```

Giả định ứng dụng đã đăng ký `provideHttpClient()` và endpoint `PUT /api/profile` nhận đúng payload. Ví dụ chỉ cho phép **một request submit đang chạy** nhờ guard `submitState.kind`.

### 12.2. Tại sao không dùng `form.pending` làm trạng thái submit?

`form.pending` chỉ liên quan đến **validation bất đồng bộ của form**. Nó không tự biết một `HttpClient.put` sau validation đang chờ trả lời.

```text
Control/form validation: VALID / INVALID / PENDING / DISABLED
Submit operation:        idle / submitting / success / error
```

Có thể có `form.status === 'VALID'` và `submitState.kind === 'submitting'` **cùng lúc**. Đây không mâu thuẫn: form có dữ liệu hợp lệ, nhưng thao tác gửi lên server chưa xong. Giữ hai state riêng giúp UI không báo nhầm “email đang được kiểm tra” khi thực ra đang PUT.

### 12.3. Dùng một `AsyncPipe` qua alias cho cả biểu mẫu

Trong template đầy đủ ở trên, `formVm$ | async` được đọc **một lần qua alias `vm` bao ngoài hai nhóm field**. Nhờ đó chỉ cần một subscription của pipe tới `formVm$` trong view. Nếu mỗi nhóm field đặt một `| async` riêng biệt trên cùng Observable, sẽ có **hai subscriptions**, dù `form.events` bản thân không gửi HTTP và chỉ ánh xạ flags.

Khi một view model được dùng ở nhiều nơi, cách tổ chức nên là:

```html
@if (formVm$ | async; as vm) {
  <div>...</div>
  <div>...</div>
}
```

Hoặc tạo `toSignal` một lần rồi đọc `formVm()`. Với mô hình forms đơn giản, nhiều pipe đọc cùng stream không gây request tự động; song sử dụng một cầu nối chung vẫn dễ kiểm soát và test.

### 12.4. Khi người dùng sửa form trong lúc PUT đang chạy

Ví dụ trên gửi payload đã chụp tại lúc submit. Nếu vẫn cho sửa fields trong lúc HTTP đang chạy, success sẽ đánh dấu form pristine dù người dùng vừa thay đổi sau lúc gửi. Đây là một **race về UX** cần xử lý theo chính sách:

- Disable form trong lúc submit (nhưng cân nhắc tác động của disabled controls, status và payload).
- Hoặc chụp **revision/requestId** của form khi gửi, chỉ mark pristine nếu snapshot hiện tại vẫn khớp payload đã lưu.
- Hoặc yêu cầu người dùng chờ bằng UI, chặn submit trùng và không reset dirty nếu dữ liệu đã khác.

Không suy ra “POST thành công” đồng nghĩa “mọi chỉnh sửa hiện có đều đã được lưu”. Một response chỉ xác nhận **payload của lượt gửi ấy**.

## 13. Async validator: theo dõi `PENDING` và tránh HTTP chồng lấn

Kiểm tra email đã tồn tại là ví dụ thường gặp. Lúc người dùng gõ, ta cần:

- Kiểm cú pháp email bằng validator đồng bộ trước.
- Chỉ gọi kiểm tra server khi dữ liệu hợp lệ về cú pháp.
- Diễn đạt trạng thái đang kiểm tra bằng `PENDING`.
- Không để kết quả kiểm tra email cũ quyết định giá trị email mới.
- Luôn xử lý error và bảo đảm validator Observable phát kết quả rồi hoàn tất.

### 13.1. `AsyncValidatorFn` trả Observable kết quả validation

```ts
import { HttpClient } from '@angular/common/http';
import {
  AbstractControl, AsyncValidatorFn, ValidationErrors
} from '@angular/forms';
import {
  catchError, map, of, switchMap, take, timer
} from 'rxjs';

interface AvailabilityDto {
  available: boolean;
}

export function emailAvailableValidator(
  http: HttpClient
): AsyncValidatorFn {
  return (control: AbstractControl) => {
    const email = String(control.value ?? '').trim();

    if (!email) {
      return of(null);
    }

    return timer(300).pipe(
      switchMap(() =>
        http.get<AvailabilityDto>('/api/emails/availability', {
          params: { email }
        })
      ),
      map(response =>
        response.available
          ? null
          : ({ emailTaken: true } as ValidationErrors)
      ),
      catchError(() =>
        of({ availabilityUnavailable: true } as ValidationErrors)
      ),
      take(1)
    );
  };
}
```

Cách gắn validator vào control:

```ts
import {
  FormControl, Validators
} from '@angular/forms';

// http đã được inject trong component/service có injection context.
const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.email],
  asyncValidators: [emailAvailableValidator(http)]
});
```

Angular quản lý subscription validator theo lifecycle của control validation. Khi giá trị đổi và lần kiểm tra mới được kích hoạt, lượt async validation cũ được ngắt subscription theo cơ chế Forms; nếu inner dùng `HttpClient`, client thường có thể abort request cũ. Nhưng backend có thể đã nhận request — điều đó không thể kết luận chỉ từ unsubscribe.

**Không tự subscribe trong `AsyncValidatorFn` rồi trả về `null` ngay.** Validator cần **trả** Promise/Observable mà Angular theo dõi để cập nhật `PENDING → VALID/INVALID` đúng lúc.

### 13.2. Tại sao cần `take(1)`?

Một async validator phải cung cấp một kết quả validation hoàn chỉnh rồi kết thúc. Nếu bạn vô tình trả một Observable vô hạn như `interval`/`valueChanges` không hoàn tất, control có thể giữ trạng thái `PENDING` ngoài ý muốn. `HttpClient.get` thường phát một kết quả rồi complete; `take(1)` trong ví dụ thể hiện ranh giới mong muốn và bảo vệ khi nguồn thay đổi.

### 13.3. Xử lý lỗi kiểm tra email là quyết định nghiệp vụ

Trong ví dụ, network error trả `{ availabilityUnavailable: true }` nên control thành `INVALID` và template có thể thông báo “Không thể xác minh email”. Đây là chính sách **fail closed**.

Có hệ thống cho phép tiếp tục submit khi dịch vụ kiểm tra tạm lỗi (fail open), lúc đó validator có thể `catchError(() => of(null))`. Nhưng phải **nêu rõ policy**, không âm thầm xem mọi network failure là “email hợp lệ” mà không cân nhắc rủi ro.

### 13.4. `statusChanges` hiển thị tiến độ

```ts
email.statusChanges.subscribe(status => {
  if (status === 'PENDING') {
    console.log('Đang kiểm tra email trên server');
  }
  if (status === 'INVALID') {
    console.log('Lỗi:', email.errors);
  }
});
```

Trong component OnPush, ưu tiên `email.events` + `AsyncPipe/toSignal` để template phản ứng; đoạn subscribe trên chỉ minh họa thứ tự trạng thái. Tự subscribe lâu dài trong component cần cleanup bằng `takeUntilDestroyed`.

## 14. `valueChanges` trong tìm kiếm: hủy request cũ đúng thời điểm

Một form control có thể là nguồn đầu vào cho HTTP search. Hai yêu cầu thường bị nhầm:

1. **Giảm số request** khi người dùng gõ nhanh.
2. **Không để kết quả query cũ** xuất hiện như kết quả mới.

Mẫu thường gặp:

```ts
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, switchMap
} from 'rxjs';

const results$ = searchControl.valueChanges.pipe(
  map(query => query.trim()),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(query =>
    query
      ? http.get<string[]>('/api/search', {
          params: { q: query }
        }).pipe(
          catchError(() => of([] as string[]))
        )
      : of([] as string[])
  )
);
```

Mẫu này trì hoãn **cả lúc query mới tới `switchMap`** trong khoảng debounce. Vì thế request A đang chạy **có thể vẫn phát kết quả trong 300 ms chờ B**, dù user đã gõ B. Nếu yêu cầu UX là *hủy A ngay khi B được nhập*, hãy đặt thời gian chờ **bên trong** outer `switchMap`:

```ts
import {
  catchError, distinctUntilChanged, map, of,
  switchMap, timer
} from 'rxjs';

const results$ = searchControl.valueChanges.pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
  switchMap(query =>
    query
      ? timer(300).pipe(
          switchMap(() =>
            http.get<string[]>('/api/search', {
              params: { q: query }
            })
          ),
          catchError(() => of([] as string[]))
        )
      : of([] as string[])
  )
);
```

Bây giờ sự kiện input mới tới outer `switchMap` **ngay lập tức**, hủy inner của query cũ, rồi chờ 300 ms trước khi gửi HTTP mới.

**Nhưng:** `catchError(() => of([]))` ở hai ví dụ đơn giản này làm UI không phân biệt “không có kết quả” và “tải lỗi”. Với ứng dụng thật, dùng view model `idle/loading/ready/error` để tránh che lỗi.

### 14.1. Đừng `filter` mất sự kiện query rỗng

```ts
// Có thể sai nếu muốn hủy HTTP cũ khi người dùng xóa hết chữ:
searchControl.valueChanges.pipe(
  filter(query => query.trim().length > 0),
  switchMap(query => http.get('/api/search', {
    params: { q: query }
  }))
);
```

Khi query chuyển về `''`, `filter` bỏ emission đó, nên `switchMap` không biết cần hủy request trước. Cách đúng là cho `switchMap` nhận **cả query rỗng**, trả state `idle`/mảng rỗng hợp lệ mà **không tạo HTTP**.

### 14.2. Subscription và view ownership

Nếu `results$` chỉ dùng trong template, `AsyncPipe` có thể subscribe/unsubscribe theo view. Nếu chuyển `toSignal(results$, { initialValue: ... })`, nó subscribe ngay trong injection context và dọn khi owner bị destroy. Không cần `subscribe` thủ công chỉ để set một biến component.

`switchMap` giải quyết **hủy inner khi query đổi**; `AsyncPipe`/`toSignal` giải quyết **vòng đời consumer**. Hai trách nhiệm không thay thế nhau.

## 15. NgRx: form là UI state, Store là source of truth có chủ đích

Một biểu mẫu chỉnh sửa product có thể đọc dữ liệu ban đầu từ NgRx Store, nhưng không nhất thiết phải dispatch **mọi lần gõ** vào Store.

```text
NgRx Store / server entity
         |
   nạp form ban đầu (reset/patch)
         |
  Angular FormGroup + validation + flags
         |
      NgSubmit
         |
  Action saveRequested(payload)
         |
   NgRx Effect / HTTP
         |
 saveSucceeded / saveFailed
         |
 Reducer cập nhật entity / operation state
         |
 UI nhận success/error theo selector
```

Với màn hình nhỏ, form và submit state có thể ở component/facade. Với workflow được nhiều route dùng chung, NgRx có thể sở hữu entity và trạng thái submit, còn **`FormControl.touched/dirty`** vẫn là chi tiết trải nghiệm cục bộ trừ khi nghiệp vụ đòi hỏi chia sẻ.

### 15.1. Cẩn thận khi đồng bộ Store → Form

```ts
// Ví dụ trong component đã có form và product từ Store:
this.form.patchValue(
  {
    fullName: product.name,
    email: product.email
  },
  { emitEvent: false }
);
```

Việc `emitEvent: false` tránh kích hoạt một số pipeline xử lý input khi đang nạp dữ liệu server, nhưng cũng **không thông báo** cho những Signal dựng từ form streams. Tại thời điểm nạp, có thể cần cập nhật snapshot UI theo cách khác hoặc chọn để emission diễn ra nếu hợp đồng cho phép.

Không tự động patch lại mọi lần Store selector phát khi user đang sửa, vì có thể **ghi đè bản nháp chưa lưu**. Chỉ nạp khi identity/entity version phù hợp, hoặc yêu cầu user giải quyết xung đột.

### 15.2. Form validity không quyết định Effect concurrency

`form.valid === true` không có nghĩa hai lần `saveRequested` được gửi sát nhau phải chạy đồng thời. Một Effect có thể dùng `exhaustMap` để bỏ submit trùng, `concatMap` nếu phải giữ thứ tự, hoặc cơ chế request ID/guard khác theo nghiệp vụ.

Đối với một form, khi request save đang chạy, UI thường disable nút và Effect/service cũng cần guard phù hợp — tránh dựa hoàn toàn vào việc nút disable vì action vẫn có thể đến từ nơi khác.

### 15.3. Lỗi từ backend có thể được ánh xạ về field

Nếu API trả lỗi theo field, một Effect có thể dispatch `saveFailed({ fieldErrors })`. Component theo dõi selector và quyết định hiện lỗi:

- Lỗi cú pháp email → validator `email` trên client.
- Lỗi uniqueness do server → có thể gắn key lỗi hoặc state riêng.
- Lỗi mạng toàn request → submit error banner.
- Lỗi conflict version → workflow refresh/merge; không biến thành “email sai”.

Cần kiểm **nguồn dữ liệu có thẩm quyền** và thời điểm reset server errors khi người dùng đổi field. `setErrors` bị ghi đè bởi revalidation nên không nên dùng làm một store lỗi backend vĩnh viễn.

## 16. Kiểm thử `valueChanges` và `statusChanges`

Với state sync của forms, test không cần HTTP và có thể chạy như unit test TypeScript. Kiểm tra cả **giá trị hiện tại** và **thứ tự/điều kiện emission**.

### 16.1. `valueChanges` không phát initial snapshot

```ts
import { FormControl } from '@angular/forms';

describe('FormControl.valueChanges', () => {
  it('chỉ phát khi có cập nhật sau khi subscribe', () => {
    const control = new FormControl(1, { nonNullable: true });
    const values: number[] = [];

    const sub = control.valueChanges.subscribe(value => {
      values.push(value);
    });

    expect(values).toEqual([]);

    control.setValue(2);
    control.setValue(3);

    expect(control.value).toBe(3);
    expect(values).toEqual([2, 3]);
    sub.unsubscribe();
  });
});
```

### 16.2. `emitEvent: false` giữ giá trị mới nhưng không phát stream

```ts
it('setValue emitEvent false vẫn sửa value', () => {
  const control = new FormControl('', { nonNullable: true });
  const values: string[] = [];
  const statuses: string[] = [];

  const valueSub = control.valueChanges.subscribe(value => {
    values.push(value);
  });
  const statusSub = control.statusChanges.subscribe(status => {
    statuses.push(status);
  });

  control.setValue('An', { emitEvent: false });

  expect(control.value).toBe('An');
  expect(values).toEqual([]);
  expect(statuses).toEqual([]);

  valueSub.unsubscribe();
  statusSub.unsubscribe();
});
```

### 16.3. Kiểm `VALID/INVALID` với sync validator

```ts
import { FormControl, Validators } from '@angular/forms';

it('đọc status và errors theo validation', () => {
  const control = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(3)]
  });

  const statuses: string[] = [];
  const sub = control.statusChanges.subscribe(status => {
    statuses.push(status);
  });

  expect(control.status).toBe('INVALID');
  expect(control.hasError('required')).toBeTrue();

  control.setValue('ab');
  expect(control.invalid).toBeTrue();
  expect(control.hasError('minlength')).toBeTrue();

  control.setValue('abc');
  expect(control.status).toBe('VALID');
  expect(control.errors).toBeNull();
  expect(statuses).toContain('VALID');

  sub.unsubscribe();
});
```

### 16.4. `touched` có thể đổi mà không cần `valueChanges`

```ts
import { TouchedChangeEvent } from '@angular/forms';

it('markAsTouched phát control event, không cần đổi value', () => {
  const control = new FormControl('', { nonNullable: true });
  const values: string[] = [];
  const touchedValues: boolean[] = [];

  const subValue = control.valueChanges.subscribe(value => {
    values.push(value);
  });
  const subEvents = control.events.subscribe(event => {
    if (event instanceof TouchedChangeEvent) {
      touchedValues.push(event.touched);
    }
  });

  control.markAsTouched();

  expect(control.touched).toBeTrue();
  expect(values).toEqual([]);
  expect(touchedValues).toContain(true);

  subValue.unsubscribe();
  subEvents.unsubscribe();
});
```

Test này giải thích vì sao một view model hiển thị lỗi theo touched không nên **chỉ** dựa vào `valueChanges`.

## 17. Kiểm thử async validator với `HttpTestingController`

Một async validator trả RxJS HTTP Observable có thể được test **không dùng mạng thật**. Dùng `TestBed` cấp test backend, đẩy control qua trạng thái `PENDING` rồi trả response giả.

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { AbstractControl, FormControl, Validators } from '@angular/forms';
import { map } from 'rxjs';

describe('emailAvailableValidator', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('VALID khi server xác nhận email khả dụng', () => {
    const http = TestBed.inject(HttpClient);
    const httpMock = TestBed.inject(HttpTestingController);

    // Validator trực tiếp không có timer để test HTTP quyết định.
    const validator = (control: AbstractControl) =>
      http.get<{ available: boolean }>('/api/check-email', {
        params: { email: control.value }
      }).pipe(
        map(result =>
          result.available ? null : { emailTaken: true }
        )
      );

    const control = new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
      asyncValidators: [validator]
    });

    control.setValue('an@example.com');
    expect(control.pending).toBeTrue();

    const request = httpMock.expectOne(req =>
      req.url === '/api/check-email' &&
      req.params.get('email') === 'an@example.com'
    );

    request.flush({ available: true });

    expect(control.status).toBe('VALID');
    expect(control.errors).toBeNull();
    httpMock.verify();
  });
});
```

Trong đoạn này, `map` được import từ `rxjs` cùng các import khác của test file. Chữ ký của validator nhận `AbstractControl` theo hợp đồng `AsyncValidatorFn`, không thu hẹp tham số hàm thành `FormControl<string>`. Validator không có `timer`, nên không cần đợi 300 ms. Mục tiêu là xác nhận **`PENDING → VALID`**, không kiểm chính sách debounce. Test timer thực/ảo là một bài test khác.

### 17.1. Async validator có thể bị ngắt khi value đổi

Để test hủy lượt kiểm tra email cũ:

```ts
it('loại kết quả async validator cũ khi nhập email mới', () => {
  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);

  const validator = (control: AbstractControl) =>
    http.get<{ available: boolean }>('/api/check-email', {
      params: { email: control.value }
    }).pipe(
      map(result =>
        result.available ? null : { emailTaken: true }
      )
    );

  const control = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.email],
    asyncValidators: [validator]
  });

  control.setValue('old@example.com');
  const oldReq = httpMock.expectOne(req =>
    req.params.get('email') === 'old@example.com'
  );

  control.setValue('new@example.com');
  expect(oldReq.cancelled).toBeTrue();

  const newReq = httpMock.expectOne(req =>
    req.params.get('email') === 'new@example.com'
  );

  newReq.flush({ available: false });

  expect(control.status).toBe('INVALID');
  expect(control.hasError('emailTaken')).toBeTrue();
  httpMock.verify();
});
```

`cancelled` trong HTTP testing chứng minh request ở phía **Angular client** bị unsubscribe; không chứng minh backend đã dừng một công việc đã nhận.

### 17.2. Test DOM OnPush và trạng thái sau blur

Một component test cần kiểm:

1. Form được tạo với email rỗng, status `INVALID`.
2. Người dùng focus/blur hoặc gọi `markAsTouched`, view hiện thông báo required.
3. Nhập email hợp lệ, status chuyển `PENDING` nếu có async validator.
4. Sau khi fake HTTP phản hồi, status chuyển `VALID` hoặc `INVALID` đúng.
5. Nút submit disabled khi form không `VALID` hoặc khi `submitState=submitting`.
6. Component destroy giữa request thì cleanup theo owner; không cập nhật state UI sau destroy.

Đừng chỉ assert `control.status` rồi kết luận DOM đã render; với OnPush cần test view notification qua `AsyncPipe`, `toSignal` hoặc sự kiện Angular tương ứng.

## 18. Những lỗi thiết kế thường gặp

| Mẫu sai hoặc thiếu | Hệ quả | Cách sửa |
|---|---|---|
| Nghĩ `valueChanges` phát giá trị khi subscribe | View model thiếu snapshot đầu tiên | `startWith` hoặc `defer + startWith` |
| Dùng `valueChanges` làm bằng chứng user đã gõ | `setValue/reset/enable/disable` cũng có thể emit | Phân biệt intent và programmatic updates |
| Dùng `!form.valid` đồng nghĩa form invalid | `PENDING/DISABLED` cũng không `VALID` | Kiểm `status` hoặc `pending/disabled` |
| Chỉ nghe `statusChanges` để hiển thị giá trị | Không có dữ liệu value mới trong callback | Kết hợp đúng stream/snapshot |
| Đọc `form.value` ngay trong child `valueChanges` | Parent aggregate có thể chưa cập nhật | Theo dõi `form.valueChanges/events` |
| Chỉ nghe `valueChanges` để nhận `touched` | `markAsTouched` không nhất thiết đổi value | Nghe `events` |
| Dùng `dirty` thay cho “payload khác server” | Người dùng sửa rồi hoàn nguyên vẫn có thể dirty | So sánh snapshot có chủ đích |
| Gọi `setValue` và nghĩ nó tự mark dirty | Programmatic write không đồng nghĩa UI interaction | Dùng đúng flags/mark API |
| Gọi `updateOn:'blur'` rồi nghĩ là debounce 300ms | Blur xảy ra khi mất focus, không theo thời lượng | Chọn blur hoặc RxJS debounce đúng UX |
| Dùng `emitEvent:false` nhưng kỳ vọng Signal từ stream tự đổi | Consumer không nhận event | Điều phối cập nhật đồng bộ ở owner |
| Dùng `onlySelf:true` rồi đòi parent phát ngay | Chưa lan truyền aggregation | `updateValueAndValidity` khi phù hợp |
| Không phân biệt `form.value` với `getRawValue()` | Disabled fields bị loại khỏi payload | Chọn API theo contract server |
| Gán `setErrors` rồi nghĩ giữ mãi | Revalidation có thể ghi đè | Dùng validator hoặc operation error model |
| Async validator trả stream không complete | Control có thể kẹt PENDING | Trả một kết quả rồi complete |
| Async validator tự subscribe, trả null sớm | Angular không theo dõi kết quả HTTP | Trả Promise/Observable trực tiếp |
| Nghe query rồi `filter` bỏ empty trước `switchMap` | Không hủy request query cũ khi user xóa hết | Cho empty đi vào `switchMap` |
| Catch HTTP error thành `[]` cho mọi tình huống | Che khác biệt lỗi tải và danh sách rỗng | View model `idle/loading/ready/error` |
| Coi `form.pending` là POST đang chạy | Pending chỉ là validation | Submit state riêng |
| Patch form từ Store mỗi lần selector emit | Ghi đè draft user chưa lưu | So sánh entity ID/version, ownership rõ |
| Subscribe thủ công mà không teardown | Rò listener/HTTP khi component rời đi | `AsyncPipe`, `toSignal`, `takeUntilDestroyed` |
| Chỉ test valid cuối mà không test emission | Không phát hiện lỗi timing/emitEvent | Test `valueChanges/statusChanges/events` và HTTP |

### Sơ đồ chẩn đoán nhanh

```text
Giao diện không hiển thị đúng?
           |
       Form value đúng?
       /          \
     Không        Có
      |            |
  Kiểm updateOn   Stream nào phát?
  patch/reset      |
  FormControl      +-- valueChanges?
                   +-- statusChanges?
                   +-- events (touched/dirty)?
                         |
                    Có consumer / AsyncPipe / toSignal?
                         |
                    OnPush view có được mark?
                         |
                    Data có stale do request cũ / Store patch?
```

Một log trong `control.valueChanges.subscribe` chỉ chứng minh **giá trị tới observer**; không chứng minh form đã hợp lệ, HTTP submit đã thành công hoặc OnPush DOM đã phản ánh state.

## 19. Bài tập tự thực hành

### Bài A — Đoán emission và value hiện tại

```ts
const control = new FormControl('A', { nonNullable: true });

const values: string[] = [];
control.valueChanges.subscribe(value => values.push(value));

control.setValue('B');
control.setValue('C', { emitEvent: false });
control.patchValue('D');

console.log(control.value);
console.log(values);
```

Dự đoán hai kết quả được log. Giải thích tại sao `'C'` không có trong mảng nhưng vẫn là giá trị control ở thời điểm giữa.

<details>
<summary>Đáp án bài A</summary>

`control.value` là **`'D'`**. Mảng `values` là **`['B', 'D']`**. Subscription không tự phát initial `'A'`; `setValue('B')` phát B; `setValue('C', { emitEvent: false })` **đổi giá trị** nhưng không phát vào `valueChanges`; `patchValue('D')` phát D. `emitEvent` kiểm thông báo, không chặn cập nhật giá trị.

</details>

### Bài B — Trạng thái tương tác và validation

Một control email có `Validators.required`. Khi mới tạo nó `INVALID` nhưng `untouched` và `pristine`. Người dùng focus rồi blur mà không nhập gì.

1. Cờ nào thay đổi?
2. Có thể biết user đã sửa dữ liệu chưa?
3. Khi nào nên hiển thị lỗi “Bắt buộc”?
4. Nếu thêm async validator và status đang `PENDING` thì form được submit ngay không?

<details>
<summary>Đáp án bài B</summary>

1. Thường `touched` chuyển `true`, `untouched` thành `false`; `dirty` có thể vẫn `false` vì nội dung chưa thay đổi.
2. Chưa thể khẳng định họ đã sửa giá trị: `touched` là thông tin tương tác, không phải thay đổi dữ liệu.
3. Một policy phổ biến là `control.invalid && (control.touched || formSubmitted)`.
4. Không nên: `PENDING` nghĩa là validation chưa có kết luận, `form.status !== 'VALID'` nên chặn submit theo policy thông thường.

</details>

### Bài C — Sửa đoạn đọc parent trong child callback

```ts
form.controls.first.valueChanges.subscribe(() => {
  const payload = form.value;
  callPreviewApi(payload);
});
```

Vì sao `payload` đôi khi có `first` cũ? Hãy đưa ra hai cách sửa tùy mục tiêu.

<details>
<summary>Đáp án bài C</summary>

`valueChanges` của child phát khi giá trị **child** đã đổi, nhưng aggregate của **parent** có thể chưa được cập nhật trong chính callback đó.

- Nếu API cần **toàn form**, dùng `form.valueChanges` hoặc `form.events` ở root form để lấy aggregate sau cập nhật, kết hợp debounce/cancellation tùy nghiệp vụ.
- Nếu chỉ cần **first**, dùng chính tham số `first` của `child.valueChanges.subscribe(first => ...)`, không đọc `form.value`.
- Nếu cần dữ liệu disabled, xác định rõ policy và đọc `form.getRawValue()` ở thời điểm parent đã cập nhật.

Không dùng `setTimeout` như cách sửa mặc định.

</details>

### Bài D — Kết hợp async validation và submit state

Một màn hình có email async validator kiểm uniqueness và nút “Tạo tài khoản”. Khi người dùng nhập email hợp lệ về cú pháp, server kiểm uniqueness đang chạy; một lúc sau kiểm tra trả `available=true`. Người dùng bấm Tạo, POST mất 3 giây rồi lỗi mạng.

1. Form đi qua những status nào?
2. Khi POST đang chạy, `form.pending` có bắt buộc `true` không?
3. Lỗi POST thuộc `control.errors` hay `submitState`?
4. Nút submit cần disable theo những điều kiện nào?
5. Nếu email đổi trong lúc async validator cũ đang chờ, điều gì phải xảy ra với kết quả cũ?

<details>
<summary>Gợi ý bài D</summary>

1. Sau khi sync validators chấp nhận email, form/control thường `PENDING` trong lúc async validation rồi `VALID` nếu response cho biết email khả dụng và các field khác hợp lệ.
2. **Không**. `form.pending` chỉ phản ánh **validation bất đồng bộ**, không phải POST gửi biểu mẫu.
3. Lỗi mạng của POST nên thuộc **`submitState = error`**, có thông điệp phù hợp, không tự biến thành lỗi cú pháp email.
4. Chỉ cho submit khi `form.status === 'VALID'`, chưa có POST đang `submitting`, và các điều kiện nghiệp vụ khác được đáp ứng. Nếu form disabled hoặc PENDING thì không submit.
5. Lượt async validator cũ phải bị coi không còn hợp lệ; Angular quản lý subscription validator, còn network adapter phải hỗ trợ cancel nếu mong hủy công việc phía client. Không được để response email cũ quyết định validity của email mới.

</details>

## 20. Checklist đọc trạng thái Reactive Forms đúng cách

- [ ] Đã phân biệt `control.value` là snapshot và `valueChanges` là stream các thay đổi chưa?
- [ ] Consumer cần initial value đã dùng `startWith`/`defer` phù hợp chưa?
- [ ] Có tính tới việc `setValue/patchValue/reset/enable/disable` có thể phát event không?
- [ ] `statusChanges` được dùng để theo dõi validation, không nhầm với submit HTTP operation state?
- [ ] Đã phân biệt `VALID`, `INVALID`, `PENDING` và `DISABLED` chưa?
- [ ] Có tránh `!valid === invalid` khi status có thể pending/disabled không?
- [ ] Lỗi validation được đọc qua `errors/hasError/getError` theo key đúng không?
- [ ] Error do POST/PUT server có owner riêng, không đè lỗi của field khác không?
- [ ] Có hiểu `touched` không đồng nghĩa `dirty` và `dirty` không đồng nghĩa khác snapshot server không?
- [ ] Khi cần flags touched/pristine, đã cân nhắc `AbstractControl.events` thay vì chỉ `valueChanges`?
- [ ] Có tránh đọc aggregate `form.value` quá sớm trong `child.valueChanges` không?
- [ ] `updateOn: change/blur/submit` được chọn theo trải nghiệm và timing đúng không?
- [ ] Có phân biệt `updateOn: blur` với debounce theo thời gian không?
- [ ] Mỗi lần dùng `emitEvent:false` đã biết subscriber `valueChanges/statusChanges/events` sẽ không nhận event ấy chưa?
- [ ] Có hiểu `onlySelf:true` ảnh hưởng lan truyền lên parent không?
- [ ] `setValue`/`patchValue` và `reset` có đúng hợp đồng type/giá trị mặc định không?
- [ ] Payload cần disabled fields thì đã chọn `getRawValue()` đúng lý do chưa?
- [ ] Async validator có trả Observable/Promise phát kết quả rồi complete và xử lý lỗi không?
- [ ] Khi query/ID đổi, đã kiểm concurrency và request cũ không ghi đè kết quả mới chưa?
- [ ] Template OnPush có dùng `AsyncPipe`/`toSignal` hoặc cơ chế mark phù hợp để phản ánh flags không?
- [ ] Subscription thủ công có cleanup theo owner, ví dụ `takeUntilDestroyed`, không?
- [ ] NgRx Store/Effect và form local có một nguồn dữ liệu có thẩm quyền, không patch đè draft user ngoài ý muốn?
- [ ] Đã test cả emission, status transitions, touched/dirty, emitEvent false và pending async validation chưa?
- [ ] Đã test DOM, submit trùng, phản hồi đến muộn và component destroy khi cần chưa?

**Ghi nhớ:** `valueChanges` cho biết **control phát thay đổi giá trị**, `statusChanges` cho biết **trạng thái validation**, còn `dirty/touched/errors/pending/disabled` mô tả những khía cạnh khác của control. Khi cần snapshot đầy đủ của biểu mẫu, `events` kết hợp `AsyncPipe` hoặc `toSignal` giúp Angular OnPush nhận thông báo rõ ràng. Đừng biến validation `PENDING` thành POST `submitting`, đừng trộn error của field với lỗi gửi form, và đừng dùng `emitEvent:false` nếu consumer vẫn cần emission. RxJS, Signals và NgRx mỗi công cụ giữ đúng trách nhiệm sẽ làm biểu mẫu dễ dự đoán, dễ hủy request cũ và dễ kiểm thử.

---

### Tài liệu tham khảo

- [Angular — Reactive forms](https://angular.dev/guide/forms/reactive-forms): mô hình Reactive Forms và `FormControl/FormGroup`.
- [Angular — AbstractControl API](https://angular.dev/api/forms/AbstractControl): `valueChanges`, `statusChanges`, `events`, trạng thái và options.
- [Angular — FormControl API](https://angular.dev/api/forms/FormControl): `setValue`, `patchValue`, `reset`, `nonNullable`.
- [Angular — Form validation](https://angular.dev/guide/forms/form-validation): validators đồng bộ và bất đồng bộ.
- [Angular — Signals](https://angular.dev/guide/signals): Signals, computed và OnPush.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `takeUntilDestroyed` và vòng đời subscription.
- [Angular — Test HTTP requests](https://angular.dev/guide/http/testing): `HttpTestingController`.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `startWith`, `distinctUntilChanged`, `switchMap`, `catchError`.
