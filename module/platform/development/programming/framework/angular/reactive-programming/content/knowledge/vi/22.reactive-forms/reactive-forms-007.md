# Phân biệt disabled control, giá trị form và dữ liệu gửi đi

Một màn hình **chỉnh sửa thiết bị cho thuê** có mã thiết bị, tên, thành phố, đơn giá/ngày và ghi chú. Mã thiết bị đã được cấp nên người dùng không thể sửa; thành phố cũng có thể bị khóa theo hợp đồng. Trong Angular Reactive Forms, ta thường gọi `control.disable()` để khóa một trường. Nhưng điều đó kéo theo một hệ quả ít hiển nhiên: **giá trị tổng hợp `form.value` có thể không chứa trường bị disabled, trong khi `form.getRawValue()` vẫn có trường ấy**.

Nếu dùng `form.value` làm payload một cách máy móc, API có thể thiếu trường bắt buộc. Nếu dùng `getRawValue()` rồi gửi thẳng lên server, API có thể nhận cả mã thiết bị, giá trị bị khóa hoặc trường chỉ dành cho hiển thị. Cả hai cách đều lẫn lộn **giá trị của biểu mẫu** với **hợp đồng dữ liệu mà backend cho phép cập nhật**.

Bài thuộc chương **Biểu mẫu phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module học cách tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm của bài là **disabled control, giá trị form và dữ liệu gửi đi**: hiểu đúng hành vi Angular, xây payload có chủ đích và tránh những lỗi vòng đời hoặc bảo mật liên quan.

Ví dụ sử dụng Angular Reactive Forms kiểu hóa (typed forms), TypeScript `strict`, component standalone và RxJS 7. Endpoint HTTP trong ví dụ mang tính minh họa; khi triển khai ứng dụng, cần cấu hình `provideHttpClient()` và xác thực/phân quyền tại backend.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích `disabled` ảnh hưởng thế nào đến **giá trị tổng hợp**, **validation** và **trạng thái** của FormControl/FormGroup.
2. Phân biệt `control.value`, `form.value` và `form.getRawValue()` trong nhóm có control bị vô hiệu hóa.
3. Nhận diện ngoại lệ khi **cả FormGroup bị disabled**, và khác biệt khi dùng `FormArray` hoặc nested `FormGroup`.
4. Dùng typed forms để thấy `form.value` có kiểu chứa trường **có thể vắng mặt**, trong khi `getRawValue()` có cấu trúc đầy đủ hơn.
5. Chọn đúng `readonly`, `disabled` hoặc ẩn khỏi biểu mẫu tùy yêu cầu UX và nghiệp vụ.
6. Khởi tạo/reset trạng thái enabled/disabled nhất quán khi đổi bản ghi hoặc phiên làm việc.
7. Xây **DTO gửi API** rõ nghĩa từ form thay vì gửi trực tiếp mọi field.
8. Kiểm soát `enable()/disable()`, `emitEvent`, validation và các luồng `valueChanges` để tránh request không chủ đích.
9. Viết test cho disabled control, DTO, Angular template và request HTTP.

## 2. Ba lớp giá trị không đồng nghĩa

Đầu tiên, hãy tách ba khái niệm:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **State của control** | `enabled`, `disabled`, `VALID`, `INVALID`, `PENDING` | Control có tham gia tính hợp lệ và giá trị tổng hợp của cha hay không |
| **Giá trị biểu mẫu** | `form.value`, `form.getRawValue()` | Snapshot mà Angular cung cấp theo quy tắc Reactive Forms |
| **Dữ liệu gửi đi** | `UpdateEquipmentDto` | Hợp đồng API: trường nào được cập nhật, trường nào phải bỏ và quy tắc chuẩn hóa |

Một biểu mẫu có thể chứa trường chỉ để hiển thị như `code`, hoặc trường `cityId` bị khóa theo chính sách. Chúng vẫn là một phần của **form model**, nhưng không nhất thiết là một phần của **request body**.

```mermaid
flowchart TD
  A[Snapshot thiết bị từ API] --> B[FormGroup với control state]
  B --> C[.value: giá trị tổng hợp theo enabled/disabled]
  B --> D[.getRawValue: tất cả giá trị control]
  C --> E{Hợp đồng DTO + quy tắc nghiệp vụ}
  D --> E
  E --> F[UpdateEquipmentDto]
  F --> G[HttpClient PUT/PATCH]
  G --> H[Backend xác thực quyền và validate]
```

**Quy tắc cốt lõi:** `form.value` và `getRawValue()` là hai cách **đọc form**; không cách nào tự động trở thành “payload đúng”. Cần một bước **chuyển đổi DTO theo hợp đồng API**.

## 3. Một ví dụ đủ để thấy khác biệt

```ts
import { FormControl, FormGroup } from '@angular/forms';

const form = new FormGroup({
  code: new FormControl(
    { value: 'EQ-014', disabled: true },
    { nonNullable: true },
  ),
  name: new FormControl('Xe đạp địa hình', { nonNullable: true }),
  cityId: new FormControl('HCM', { nonNullable: true }),
  pricePerDayVnd: new FormControl(60000, { nonNullable: true }),
});

console.log(form.controls.code.disabled); // true
console.log(form.controls.code.value);    // 'EQ-014'

console.log(form.value);
// {
//   name: 'Xe đạp địa hình',
//   cityId: 'HCM',
//   pricePerDayVnd: 60000
// }

console.log(form.getRawValue());
// {
//   code: 'EQ-014',
//   name: 'Xe đạp địa hình',
//   cityId: 'HCM',
//   pricePerDayVnd: 60000
// }
```

Trong ví dụ này:

- **`form.controls.code.value` vẫn bằng `'EQ-014'`.** Disabled không có nghĩa FormControl bị xóa giá trị.
- **`form.value` bỏ `code`** vì nhóm cha đang enabled và control `code` bị disabled.
- **`form.getRawValue()` giữ `code`** để code có thể đọc cả dữ liệu của trường bị khóa.
- FormGroup không tự biết rằng `code` là định danh không được gửi lên API. Nếu gửi thẳng raw value, `code` vẫn vào JSON.

Thử tiếp:

```ts
form.controls.cityId.disable();

console.log(form.value);
// { name: 'Xe đạp địa hình', pricePerDayVnd: 60000 }

console.log(form.getRawValue());
// { code: 'EQ-014', name: 'Xe đạp địa hình',
//   cityId: 'HCM', pricePerDayVnd: 60000 }

form.controls.cityId.enable();
console.log(form.value.cityId); // 'HCM'
```

**Không đồng nhất “không có trong `form.value`” với “không tồn tại trong control”.** Dữ liệu vẫn có thể được đọc từ control riêng hoặc raw value, và có thể được đưa trở lại nhóm khi control enabled.

### Một ngoại lệ quan trọng: chính FormGroup bị disabled

```ts
form.disable();
console.log(form.disabled); // true
console.log(form.value);
// Khi cả FormGroup disabled, Angular có thể tổng hợp
// giá trị của tất cả control con trong chính nhóm đó.
console.log(form.getRawValue()); // Tất cả giá trị, kể cả disabled.
```

Theo hợp đồng Reactive Forms, **`value` của một FormGroup đang enabled** gồm giá trị các control con enabled, nhưng **`value` của FormGroup đang disabled** gồm giá trị các control con. Do đó không được viết quy tắc tuyệt đối “`form.value` luôn bỏ mọi trường disabled”. Việc **disable cả nhóm để khóa UI trong lúc lưu** có thể khiến cấu trúc `form.value` thay đổi theo cách không mong đợi.

Trong thực tế, nếu mục đích chỉ là ngăn người dùng nhấn nút **Lưu** trong lúc request đang chạy, thường nên disable **nút submit** theo state `saving`, thay vì disable toàn bộ FormGroup chỉ để ngăn thao tác. Nếu cần khóa các control, hãy tiếp tục tạo payload bằng một mapper có hợp đồng rõ ràng.

## 4. Bảng quy tắc của control và nhóm

| Trường hợp | `control.value` | `form.value` của parent enabled | `form.getRawValue()` |
|---|---|---|---|
| Control con enabled | Có giá trị | Có trường đó | Có trường đó |
| Control con disabled | Có giá trị | **Không có** trường đó | **Vẫn có** trường đó |
| Control con được enable lại | Có giá trị | Trường xuất hiện trở lại | Có trường đó |
| Cả FormGroup bị disabled | Mỗi con vẫn giữ giá trị | **Chính nhóm disabled có thể trả mọi child value** | Có mọi child value |
| Nhóm con disabled nằm trong nhóm cha enabled | Mỗi child vẫn giữ giá trị | Nhóm con không nằm trong tổng hợp của cha | Raw value của cha vẫn chứa nhóm con |

Với một **FormControl đơn lẻ**, `control.getRawValue()` tương đương giá trị hiện tại của chính control; sự khác biệt lớn xuất hiện khi **cha tổng hợp giá trị của nhiều control**.

Các trường hợp nested group/FormArray được trình bày kỹ ở mục 9. Đừng lập quy tắc payload bằng cách giả định mọi đối tượng form đều có cùng hành vi tổng hợp.

## 5. Typed Forms: vì sao `form.value` có thể là `Partial`

Angular typed forms phản ánh khả năng một control bị vô hiệu hóa. Với nhóm ví dụ ở mục 3, TypeScript hiểu `form.value` có thể **không có** một hay nhiều trường, còn `getRawValue()` biểu diễn hình dạng đầy đủ hơn:

```ts
const value = form.value;
// Tương tự:
// Partial<{
//   code: string;
//   name: string;
//   cityId: string;
//   pricePerDayVnd: number;
// }>

const raw = form.getRawValue();
// Tương tự:
// {
//   code: string;
//   name: string;
//   cityId: string;
//   pricePerDayVnd: number;
// }
```

Đây là lý do đoạn code sau **không an toàn** trong chế độ TypeScript strict:

```ts
const name: string = form.value.name;
// Có thể báo lỗi kiểu: string | undefined không gán cho string.
```

Ngay cả khi hiện tại `name` đang enabled, trong vòng đời ứng dụng nó có thể bị disabled theo điều kiện khác. Không dùng `!` hoặc ép `as string` chỉ để tắt cảnh báo:

```ts
// Nên tránh: che mất trường hợp field bị loại khỏi aggregate value.
const name = form.value.name!;
```

Thay vào đó:

```ts
const raw = form.getRawValue();
const normalizedName = raw.name.trim();
```

Nhưng nhớ rằng **có giá trị trong raw không có nghĩa được quyền gửi nó**. Bước chọn trường phải diễn ra sau khi đọc snapshot.

### `nonNullable` không có nghĩa “luôn có trong `form.value`”

`new FormControl('', { nonNullable: true })` làm giá trị của **chính control** có kiểu `string` thay vì `string | null`, và ảnh hưởng cách `reset()` không truyền giá trị đưa control về mặc định ban đầu. Nó **không** khiến disabled child luôn xuất hiện trong tổng hợp `FormGroup.value`. Hai khái niệm *nullable* và *disabled* là độc lập.

## 6. Disabled ảnh hưởng đến validation và status

Khi một `AbstractControl` bị disabled, nó được **loại khỏi việc kiểm tra hợp lệ và tính toán giá trị của ancestor đang enabled**. Angular gán trạng thái `DISABLED` cho control đó. Điều này khác với `VALID`.

```ts
import { FormControl, Validators } from '@angular/forms';

const title = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required],
});

console.log(title.status);  // 'INVALID'
console.log(title.valid);   // false

title.disable();
console.log(title.status);   // 'DISABLED'
console.log(title.disabled); // true
console.log(title.valid);    // false
console.log(title.invalid);  // false

title.enable();
console.log(title.status);  // 'INVALID': required được xét lại.
```

Ba ý cần nhớ:

1. **Disabled không phải valid.** Cờ `valid` của control có status `DISABLED` không tự thành `true`. Đừng dùng `if (!control.invalid)` để suy rằng control hợp lệ.
2. **Validator của control bị disabled không tham gia tính hợp lệ của nhóm enabled.** Nếu một trường được disabled nhưng dữ liệu của nó vẫn cần được gửi, backend **vẫn phải validate**; client không được coi nó đã hợp lệ chỉ vì form không báo lỗi.
3. **Async validation và trạng thái `PENDING`** cần được xử lý khi control được enable lại. Một form đang `PENDING` không đồng nghĩa `VALID`, dù `invalid` có thể là `false`.

Ví dụ không nên gửi:

```ts
if (!form.invalid) {
  // Sai: form có thể PENDING hoặc DISABLED, không hẳn VALID.
  sendRequest();
}
```

Nên kiểm tra theo yêu cầu thực sự:

```ts
form.markAllAsTouched();
if (form.disabled || form.pending || form.status !== 'VALID') {
  return;
}
// Vẫn phải tạo DTO rõ ràng trước khi gửi.
```

Nếu chính sách ứng dụng cho phép gửi từ một biểu mẫu **có control bị disabled** thì kiểm tra `form.disabled` ở trên chỉ chặn **toàn bộ FormGroup bị disabled**, không chặn riêng `code` hoặc `cityId` đã khóa trong một nhóm đang enabled.

## 7. `disabled` khác với `readonly` và khác với dữ liệu bí mật

| Biện pháp | Tác động trên UI | Trong tổng hợp `FormGroup.value` | Validation | Bảo mật? |
|---|---|---|---|---|
| `control.disable()` | Control không tương tác theo trạng thái disabled | Thường bị loại nếu parent enabled | Không chạy validator của control disabled | **Không** |
| Input HTML `readonly` (được hỗ trợ) | Người dùng không sửa bằng input thông thường | Vẫn được tính nếu FormControl enabled | Vẫn được validate | **Không** |
| Ẩn field khỏi template | Người dùng không thấy trực tiếp | Vẫn còn trong form nếu control còn ở model | Theo trạng thái control | **Không** |
| Không đưa field vào DTO | API không nhận field đó từ mapper chuẩn | Không phụ thuộc `form.value` | Theo hợp đồng API | Có ích cho thiết kế, nhưng backend vẫn phải phân quyền |

Với trường `code` bất biến, có thể hiển thị bằng một thẻ văn bản đơn giản thay vì tạo FormControl:

```html
<p>Mã thiết bị: {{ equipmentCode }}</p>
```

Nếu vẫn cần FormControl để trình bày một biểu mẫu thống nhất, `disabled` hợp lý về mặt UX; nhưng **đừng gửi code chỉ vì nó có trong `getRawValue()`**. Nếu trường chỉ cần hiển thị mà không nằm trong biểu mẫu, loại nó khỏi FormGroup còn rõ ràng hơn.

**`readonly` không áp dụng đồng nhất cho mọi widget.** Thuộc tính HTML `readonly` có ý nghĩa với nhiều kiểu `input` văn bản và `textarea`, nhưng không phải cơ chế khóa phù hợp cho `select`, checkbox hoặc mọi custom ControlValueAccessor. Với các widget ấy, chọn UI/state phù hợp và thiết kế rõ quyền sửa. `readonly` cũng không ngăn code JavaScript hoặc request thủ công gửi giá trị khác.

Đừng dùng `[disabled]` trực tiếp trên input có `formControlName` để thay cho state của Reactive Forms. Hãy gọi `control.disable()/enable()` hoặc khởi tạo `{ value, disabled }` để control model và DOM thống nhất. Thuộc tính `[disabled]` trên **nút submit** là bình thường khi nút đó không phải form control.

## 8. Disabled có thể phát sự kiện và kích hoạt pipeline RxJS

`valueChanges` không chỉ phát khi người dùng gõ. Thao tác `enable()` và `disable()` có thể phát giá trị mới của control và các control ancestor, vì **aggregate value** của nhóm đã thay đổi. `statusChanges` cũng có thể phát trạng thái mới.

```ts
import { FormControl, FormGroup } from '@angular/forms';

const filters = new FormGroup({
  query: new FormControl('', { nonNullable: true }),
  cityId: new FormControl('HCM', { nonNullable: true }),
});

const snapshots: unknown[] = [];
const subscription = filters.valueChanges.subscribe(value => {
  snapshots.push(value);
});

filters.controls.cityId.disable();
// Mặc định valueChanges có thể phát:
// { query: '' }

filters.controls.cityId.enable();
// Mặc định valueChanges có thể phát:
// { query: '', cityId: 'HCM' }

subscription.unsubscribe();
```

Nếu có pipeline:

```ts
filters.valueChanges.pipe(
  debounceTime(300),
  distinctUntilChanged(compareFilters),
  switchMap(criteria => api.search(criteria)),
);
```

thì thao tác disable `cityId` có thể vô tình gây một request mới, đặc biệt nếu mapper lấy trực tiếp `filters.value`. Đây chỉ là **khung pipeline**: `debounceTime/distinctUntilChanged/switchMap` nhập từ `rxjs`, `compareFilters` và `api` là phần do ứng dụng cung cấp. Không gắn nó vào biểu mẫu thật trước khi định nghĩa rõ chính sách dữ liệu và thời điểm phát.

Có thể điều khiển phát sự kiện:

```ts
filters.controls.cityId.disable({ emitEvent: false });
filters.controls.cityId.enable({ emitEvent: false });
```

`emitEvent: false` chỉ **ngăn emission của thao tác ấy**; nó không có nghĩa control vẫn enabled trong validation hoặc aggregate value. Nếu một computed/pipeline khác giữ snapshot từ lần phát trước, việc không phát event có thể khiến nó **chưa nhận trạng thái mới**. Hãy chọn một nguồn sự thật và phát một sự kiện **có chủ đích** khi thay đổi trạng thái cần kích hoạt truy vấn mới.

`onlySelf: true` là một tùy chọn khác: nó hạn chế việc cập nhật ancestor ngay trong thao tác control tương ứng. Không nên dùng `onlySelf` như cách “ẩn” disabled khỏi parent lâu dài; nếu thao tác nhiều control theo lô, cần cập nhật lại ancestor bằng `updateValueAndValidity()` ở thời điểm phù hợp.

## 9. Nested `FormGroup` và `FormArray`: không suy diễn theo chỉ số

Một biểu mẫu thực tế thường có địa chỉ lồng nhau và danh sách các hạng mục. Quy tắc enabled/disabled **được áp dụng ở từng tầng tổng hợp**, vì thế giá trị có thể thay đổi cấu trúc hoặc số phần tử.

```ts
import { FormArray, FormControl, FormGroup } from '@angular/forms';

const contact = new FormGroup({
  address: new FormGroup({
    street: new FormControl('15 Nguyễn Trãi', { nonNullable: true }),
    cityId: new FormControl(
      { value: 'HCM', disabled: true },
      { nonNullable: true },
    ),
  }),
  tags: new FormArray([
    new FormControl('xe', { nonNullable: true }),
    new FormControl(
      { value: 'nội bộ', disabled: true },
      { nonNullable: true },
    ),
    new FormControl('cho thuê', { nonNullable: true }),
  ]),
});

console.log(contact.value);
// {
//   address: { street: '15 Nguyễn Trãi' },
//   tags: ['xe', 'cho thuê']
// }

console.log(contact.getRawValue());
// {
//   address: { street: '15 Nguyễn Trãi', cityId: 'HCM' },
//   tags: ['xe', 'nội bộ', 'cho thuê']
// }
```

Với `FormArray`, disabled entry bị **bỏ khỏi mảng giá trị tổng hợp khi array enabled**. Đây không chỉ là vấn đề thiếu field: **chỉ số phần tử có thể thay đổi**. Nếu form array có ba dòng ID A/B/C và dòng B bị disabled, `array.value[1]` có thể là dòng C, không phải dòng B.

**Không dùng chỉ số của `array.value` làm ID nghiệp vụ** khi có thể disable một số dòng. Hãy dùng khóa bản ghi ổn định và mapper xử lý từng `FormGroup` con theo chính sách. Nếu API yêu cầu giữ thứ tự và trạng thái cả dòng bị khóa, dùng `getRawValue()` nhưng **chọn rõ những thuộc tính được gửi**.

Nếu disabled **cả `address` group**, thì `contact.value` của parent đang enabled có thể **không có `address`**; `contact.getRawValue()` vẫn chứa toàn bộ nhóm con. Nếu disabled cả `contact`, hãy nhớ quy tắc riêng của `FormGroup.value` đã nêu ở mục 3.

### Với custom ControlValueAccessor

Một custom component có thể gói **nhiều control nội bộ** nhưng chỉ cung cấp một giá trị ra FormGroup cha qua `ControlValueAccessor`. Parent nhìn thấy **hợp đồng giá trị mà custom control xuất ra**, không được tự động truy cập mọi control nằm sâu bên trong custom component.

Nếu ứng dụng cần giữ cả dữ liệu bị disabled trong custom control, hãy thiết kế **giá trị CVA đầy đủ và nhất quán**, kiểm thử `setDisabledState` và khả năng đồng bộ với parent. Đừng mặc định `parent.getRawValue()` có thể xuyên qua mọi boundary của CVA để lấy bất kỳ trường nội bộ nào; sự khác biệt này cần được giải quyết ở hợp đồng của custom component.

## 10. Mô hình một màn hình chỉnh sửa thiết bị

Ta xây dựng ví dụ xuyên suốt: thiết bị `EQ-014` được tải từ API. `code` chỉ dùng để hiển thị và không thể sửa. `cityId` có thể bị khóa do quy tắc nghiệp vụ, còn `name`, `pricePerDayVnd` và `note` có thể chỉnh sửa.

```ts
// equipment-editor.models.ts
export interface EquipmentSnapshot {
  readonly id: string;
  readonly code: string;
  readonly name: string;
  readonly cityId: string;
  readonly pricePerDayVnd: number;
  readonly note: string;
  readonly cityLocked: boolean;
}

export interface UpdateEquipmentDto {
  readonly name: string;
  readonly pricePerDayVnd: number;
  readonly note: string;
  readonly cityId?: string;
}
```

Hợp đồng cập nhật định nghĩa:

- **`id`:** ID thiết bị dùng trong URL, không phải field chỉnh sửa trong request body.
- **`code`:** mã định danh chỉ để hiển thị, **không có trong DTO**.
- **`name`:** bắt buộc, tối đa 120 ký tự và được chuẩn hóa bằng `trim()` trước khi gửi.
- **`pricePerDayVnd`:** số VND/ngày không âm; API phải xác minh đó là số hữu hạn và thuộc chính sách giá.
- **`note`:** ghi chú tùy chọn về nội dung, tối đa 500 ký tự; ở ví dụ này body luôn gửi string, có thể rỗng.
- **`cityId`:** chỉ gửi khi người dùng được phép sửa thành phố theo ngữ cảnh đã được backend xác nhận; nếu `cityLocked` thì mapper **bỏ field**, dù raw form vẫn giữ giá trị.

Ở đây **“không gửi `cityId`”** được backend hiểu là *không yêu cầu thay đổi thành phố*. Đây là một phần hợp đồng API minh họa, cần được backend thực sự hỗ trợ. Với API `PUT` yêu cầu một document đầy đủ hoặc API dùng `null` mang nghĩa khác, phải thiết kế một DTO tương ứng; không tự giả định `undefined`, thiếu field và `null` đều giống nhau.

Ví dụ snapshot:

```ts
const sample: EquipmentSnapshot = {
  id: 'E-14',
  code: 'EQ-014',
  name: 'Xe đạp địa hình',
  cityId: 'HCM',
  pricePerDayVnd: 60000,
  note: 'Đã kiểm tra phanh',
  cityLocked: true,
};
```

## 11. Tạo typed form với trạng thái disabled rõ ràng

Tách việc tạo FormGroup thành một factory thuần giúp dễ tái sử dụng trong test. Chỉ **`code`** bị disabled từ đầu; `cityId` sẽ được khóa khi snapshot yêu cầu.

```ts
// equipment-editor.form.ts
import {
  FormControl,
  FormGroup,
  Validators,
} from '@angular/forms';

export function createEquipmentForm() {
  return new FormGroup({
    code: new FormControl(
      { value: '', disabled: true },
      { nonNullable: true },
    ),
    name: new FormControl('', {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.maxLength(120),
      ],
    }),
    cityId: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required],
    }),
    pricePerDayVnd: new FormControl(0, {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.min(0),
      ],
    }),
    note: new FormControl('', {
      nonNullable: true,
      validators: [Validators.maxLength(500)],
    }),
  });
}

export type EquipmentForm = ReturnType<typeof createEquipmentForm>;
```

Với `nonNullable`, control `name` có giá trị `string`; `pricePerDayVnd` là `number`. `form.value` vẫn có thể thiếu `code/cityId` vì chúng có thể disabled. Khi đọc dữ liệu để chuẩn hóa DTO, `getRawValue()` hữu ích, nhưng không thay cho việc lựa chọn field.

### Nạp bản ghi và trạng thái khóa bằng `reset`

```ts
export function loadEquipmentForm(
  form: EquipmentForm,
  snapshot: EquipmentSnapshot,
): void {
  form.reset({
    code: { value: snapshot.code, disabled: true },
    name: snapshot.name,
    cityId: {
      value: snapshot.cityId,
      disabled: snapshot.cityLocked,
    },
    pricePerDayVnd: snapshot.pricePerDayVnd,
    note: snapshot.note,
  }, { emitEvent: false });
}
```

`reset` được truyền **giá trị và trạng thái disabled** của những control cần khóa. Nhờ vậy, khi chuyển từ bản ghi có `cityLocked = true` sang bản ghi `false`, field thành phố được enable theo snapshot mới; không mang nhầm chính sách khóa của bản ghi trước sang bản ghi sau.

Trong trường hợp `reset` gọi với giá trị thiếu trường, các control không được cung cấp có thể reset theo kiểu/default value và trạng thái không đúng với nghiệp vụ. Với màn hình đổi record, nên **nạp đầy đủ các control quan trọng**. Sử dụng `emitEvent: false` chỉ khi bên ngoài đã có cơ chế điều phối việc chuyển record; nếu pipeline cần nhận sự kiện “bản ghi mới đã nạp”, phát **một lệnh rõ nghĩa** sau khi hoàn tất reset, không dựa vào hàng loạt `valueChanges` riêng lẻ.

Một lưu ý: trạng thái **disabled** không phải bằng chứng quyền sửa. `snapshot.cityLocked` từ backend là chỉ dẫn UI, còn backend vẫn phải xác minh quyền khi có request cập nhật.

## 12. Ánh xạ form sang DTO: không gửi thẳng `value` hay `getRawValue`

Hàm mapper lấy snapshot raw để có kiểu đầy đủ, sau đó **tự chọn field được phép cập nhật** theo hợp đồng ở mục 10:

```ts
// equipment-editor.dto.ts
export function buildUpdateEquipmentDto(
  form: EquipmentForm,
  cityLocked: boolean,
): UpdateEquipmentDto {
  const raw = form.getRawValue();

  const common = {
    name: raw.name.trim(),
    pricePerDayVnd: raw.pricePerDayVnd,
    note: raw.note.trim(),
  };

  return cityLocked
    ? common
    : { ...common, cityId: raw.cityId };
}
```

Với snapshot `EQ-014` và `cityLocked = true`:

```ts
const form = createEquipmentForm();
loadEquipmentForm(form, sample);

console.log(form.value);
// {
//   name: 'Xe đạp địa hình',
//   pricePerDayVnd: 60000,
//   note: 'Đã kiểm tra phanh'
// }

console.log(form.getRawValue());
// {
//   code: 'EQ-014',
//   name: 'Xe đạp địa hình',
//   cityId: 'HCM',
//   pricePerDayVnd: 60000,
//   note: 'Đã kiểm tra phanh'
// }

console.log(buildUpdateEquipmentDto(form, sample.cityLocked));
// {
//   name: 'Xe đạp địa hình',
//   pricePerDayVnd: 60000,
//   note: 'Đã kiểm tra phanh'
// }
```

**Cố tình không có `code` và `cityId` trong payload**, nhưng lý do khác nhau: `code` chưa bao giờ là field cập nhật; `cityId` có thể cập nhật **khi được phép**. Khi nạp một snapshot `cityLocked = false`, mapper thêm `cityId` vào DTO. Việc trường có mặt hay không **được quyết định bởi hợp đồng nghiệp vụ**, không bởi hành vi ngẫu nhiên của `form.value` khi control được disable để phục vụ UX.

### Tại sao không dùng spread raw?

```ts
// Không nên:
const payload = { ...form.getRawValue() };
api.update(equipmentId, payload);
```

Đoạn này gửi cả `code` và `cityId` bị khóa. Nếu sau này thêm `ownerId`, `internalPriceFloor` hoặc token chỉ dùng nội bộ vào form, chúng có nguy cơ bị đẩy lên endpoint mà không được review hợp đồng DTO. Đặc biệt khi backend dùng mass assignment không đúng cách, gửi dư field có thể dẫn tới vấn đề nghiêm trọng.

### Tại sao không dùng spread `form.value`?

```ts
// Cũng không phải hợp đồng DTO rõ ràng:
const payload = { ...form.value };
```

Payload phụ thuộc **trạng thái disabled tại đúng thời điểm đọc**. Nếu toàn form bị disable trong lúc lưu, một số trường bị khóa có thể lại xuất hiện. Nếu `cityId` tạm bị disabled vì một lý do UX không liên quan quyền sửa, nó có thể bị bỏ dù API yêu cầu field đó. Hàm mapper có tên và test riêng dễ bảo trì hơn nhiều.

### Khi nào dùng `Partial` cho PATCH?

`UpdateEquipmentDto` có `cityId?` vì API minh họa hiểu **thiếu trường là giữ nguyên**. Với các endpoint hỗ trợ patch từng field, có thể tạo `Partial<EditableEquipment>` theo các field người dùng thực sự sửa; nhưng phải phân biệt:

- **Omitted/undefined:** không yêu cầu cập nhật field (tùy hợp đồng API).
- **`null`:** yêu cầu đặt giá trị null, nếu API cho phép.
- **Chuỗi rỗng `''`:** là một giá trị thực, có thể dùng để xóa ghi chú hoặc bị validation từ chối.

`JSON.stringify` thường bỏ thuộc tính object có giá trị `undefined`, nhưng không bỏ `null` và không tự biết nghiệp vụ PATCH. Đừng dựa vào serialization để thay quyết định DTO.

## 13. DTO không phải cơ chế phân quyền

Một người dùng có thể mở developer tools, tự sửa DOM, gọi `form.controls.cityId.enable()`, thay dữ liệu hoặc gửi trực tiếp HTTP khác. **Mọi trạng thái disabled/readonly ở frontend đều có thể bị vượt qua**. Vì vậy:

1. Client chỉ gửi các field đúng hợp đồng và đúng UX được phép hiện tại.
2. Backend xác thực tài khoản, quyền với thiết bị `E-14`, trạng thái khóa `cityLocked` theo dữ liệu tin cậy và danh sách field được phép cập nhật.
3. Backend không chấp nhận `code` hoặc `ownerId` chỉ vì request body có những field ấy.
4. Backend validate số tiền, giới hạn độ dài, ID thành phố và tính nhất quán nghiệp vụ.
5. Với thay đổi quyền/phiên khi request đang chờ, không giả định hủy ở browser hoàn tác thao tác server đã nhận.

Nếu người dùng không thể sửa `cityId` vì thiết bị đã có hợp đồng đang hiệu lực, backend phải **từ chối yêu cầu thay thành phố**, kể cả khi API nhận một JSON body do client tự dựng. UI disabled là một phần hướng dẫn tương tác, không phải hàng rào bảo mật.

## 14. Data-access service chỉ nhận DTO đã chọn trường

Tầng HTTP không cần biết control nào đang disabled. Nó nhận một ID và **`UpdateEquipmentDto` đã được tạo từ quy tắc của màn hình**, rồi thực hiện request.

```ts
// equipment-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class EquipmentApiService {
  private readonly http = inject(HttpClient);

  update(
    id: string,
    payload: UpdateEquipmentDto,
  ): Observable<void> {
    return this.http.patch<void>(
      '/api/equipment/' + encodeURIComponent(id),
      payload,
    );
  }
}
```

Ví dụ dùng `PATCH` vì DTO có thể **bỏ `cityId` khi không yêu cầu đổi trường đó**. Nếu API của dự án quy định `PUT` với đầy đủ document, phải đổi cả hợp đồng và cách xây payload. Không tùy tiện đổi method rồi tiếp tục dùng DTO partial khi backend không hỗ trợ.

`update()` **không tự subscribe**. Component hoặc facade có thể dùng `takeUntilDestroyed` hoặc chính sách điều phối lệnh để quản lý vòng đời. Một HTTP PATCH đã gửi có thể được backend xử lý ngay cả khi phía client unsubscribe; vì vậy hủy request không phải cơ chế rollback.

## 15. Component Angular: nạp dữ liệu, khóa đúng control và submit DTO

Component dưới đây tạo một form ổn định, nạp snapshot bằng phương thức có chủ đích, không dựng Observable mới trong getter. UI state `saving` và `saveStatus` là Signals; RxJS quản lý subscription HTTP khi lưu.

```ts
// equipment-editor.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, finalize, takeUntil } from 'rxjs';

type SaveStatus = 'idle' | 'saving' | 'saved' | 'failed';

@Component({
  selector: 'app-equipment-editor',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './equipment-editor.component.html',
})
export class EquipmentEditorComponent {
  private readonly api = inject(EquipmentApiService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly contextChanges = new Subject<void>();

  readonly form = createEquipmentForm();
  readonly saving = signal(false);
  readonly saveStatus = signal<SaveStatus>('idle');

  private equipmentId: string | null = null;
  private cityLocked = false;
  private editEpoch = 0;

  load(snapshot: EquipmentSnapshot): void {
    // Ngắt subscription của lượt edit trước nếu đang chờ.
    // Không bảo đảm backend hoàn tác PATCH đã nhận.
    this.editEpoch++;
    this.contextChanges.next();

    this.equipmentId = snapshot.id;
    this.cityLocked = snapshot.cityLocked;
    loadEquipmentForm(this.form, snapshot);

    this.saving.set(false);
    this.saveStatus.set('idle');
  }

  save(): void {
    if (this.equipmentId === null || this.saving()) return;

    this.form.markAllAsTouched();
    if (this.form.disabled
      || this.form.pending
      || this.form.status !== 'VALID') {
      return;
    }

    const id = this.equipmentId;
    const epoch = this.editEpoch;
    const payload = buildUpdateEquipmentDto(this.form, this.cityLocked);

    this.saving.set(true);
    this.saveStatus.set('saving');

    this.api.update(id, payload).pipe(
      takeUntil(this.contextChanges),
      takeUntilDestroyed(this.destroyRef),
      finalize(() => {
        if (this.editEpoch === epoch) this.saving.set(false);
      }),
    ).subscribe({
      next: () => {
        if (this.editEpoch === epoch) this.saveStatus.set('saved');
      },
      error: () => {
        if (this.editEpoch === epoch) this.saveStatus.set('failed');
      },
    });
  }
}
```

Khi nạp bản ghi mới, `load()` tăng phiên bản chỉnh sửa và phát `contextChanges` để subscription của PATCH trước bị unsubscribe; các callback `next/error/finalize` của lượt cũ cũng kiểm tra `epoch` trước khi sửa UI. Đây là chính sách **không cho phản hồi từ bản ghi cũ cập nhật màn hình mới**, không phải lời hứa hủy ghi dữ liệu đã tới server.

Với các thao tác lưu **bắt buộc hoàn tất và phải xác nhận**, sản phẩm có thể chọn **không cho đổi record cho tới khi lưu xong**, hoặc dùng một command queue ở service với kết quả gắn ID/epoch. Không mặc định áp dụng `switchMap` để bỏ các POST/PATCH quan trọng; hãy chọn chính sách lệnh phù hợp với nghiệp vụ.

`takeUntilDestroyed(this.destroyRef)` dọn subscription khi component bị hủy, còn `takeUntil(this.contextChanges)` dọn khi **đổi bản ghi trong cùng component**. Hai vòng đời này khác nhau. `finalize` chạy cả khi complete, error hoặc unsubscribe; vì vậy không dùng `finalize` để tự suy rằng lưu đã thành công.

### Template dùng `formControlName`, không tự set `disabled` trên input

```html
<!-- equipment-editor.component.html -->
<form [formGroup]="form" (ngSubmit)="save()">
  <label for="code">Mã thiết bị</label>
  <input id="code" formControlName="code" />
  <p>Mã được cấp bởi hệ thống, không thể sửa.</p>

  <label for="name">Tên thiết bị</label>
  <input id="name" formControlName="name" />
  @if (form.controls.name.touched && form.controls.name.invalid) {
    <p role="alert">Tên thiết bị không hợp lệ.</p>
  }

  <label for="cityId">Thành phố</label>
  <select id="cityId" formControlName="cityId">
    <option value="">Chọn thành phố</option>
    <option value="HCM">TP. Hồ Chí Minh</option>
    <option value="HN">Hà Nội</option>
  </select>
  <p>Thành phố có thể bị khóa theo hợp đồng.</p>

  <label for="pricePerDayVnd">Giá/ngày (VND)</label>
  <input
    id="pricePerDayVnd"
    type="number"
    min="0"
    formControlName="pricePerDayVnd"
  />
  @if (form.controls.pricePerDayVnd.touched
       && form.controls.pricePerDayVnd.invalid) {
    <p role="alert">Giá phải hợp lệ và không âm.</p>
  }

  <label for="note">Ghi chú</label>
  <textarea id="note" formControlName="note"></textarea>

  <button
    type="submit"
    [disabled]="saving() || form.disabled || form.status !== 'VALID'"
  >
    {{ saving() ? 'Đang lưu...' : 'Lưu thay đổi' }}
  </button>

  @if (saveStatus() === 'saved') {
    <p role="status">Đã lưu.</p>
  } @else if (saveStatus() === 'failed') {
    <p role="alert">Lưu thất bại. Vui lòng thử lại.</p>
  }
</form>
```

Angular `ReactiveFormsModule` gắn model `FormControl` với input tương ứng, bao gồm trạng thái disabled. Không cần thêm `[disabled]="..."` vào input `code` hoặc `cityId`; trạng thái đã được thiết lập trong `createEquipmentForm()` và `loadEquipmentForm()`.

**Nút submit** không phải một FormControl trong ví dụ, nên `[disabled]` ở đó là bình thường. Khi `saving()` thay đổi, template `OnPush` được Angular đánh dấu cần kiểm tra vì nó đã đọc Signal.

Ở đây không dùng async validator; trạng thái nút phụ thuộc `form.status` và sự kiện input Angular. Nếu có async validator hoàn tất ngoài event của view, cần thiết kế cách template nhận `statusChanges` (ví dụ `AsyncPipe` hoặc `toSignal` tạo một lần) và bảo đảm UI được cập nhật đúng; không suy rằng mọi thay đổi status là một thao tác Signal.

### Validation runtime vẫn quan trọng

`Validators.required` kiểm tra chuỗi rỗng nhưng không có nghĩa `'   '` bị xem là thiếu. Nếu nghiệp vụ yêu cầu tên không chỉ có khoảng trắng, cần validator riêng:

```ts
import {
  AbstractControl,
  ValidationErrors,
  ValidatorFn,
} from '@angular/forms';

export const nonBlank: ValidatorFn = (
  control: AbstractControl,
): ValidationErrors | null =>
  typeof control.value === 'string'
    && control.value.trim().length > 0
      ? null
      : { nonBlank: true };
```

Thêm `nonBlank` vào `validators` của `name` trong factory nếu đó là chính sách sản phẩm. Tương tự, browser number input có thể phát `null` khi người dùng xóa nội dung, dù form control đã khai báo `nonNullable: true`; flag TypeScript không bảo vệ mọi giá trị runtime từ ControlValueAccessor. Kiểm tra `form.status`, chuẩn hóa DTO và **validate lại trên backend** là những lớp bảo vệ bổ sung.

## 16. Khi đổi bản ghi, người dùng hoặc phiên làm việc

Một form có thể còn sống trong khi route thay từ thiết bị `E-14` sang `E-15`. Nếu không nạp lại **cả giá trị và disabled state**, thiết bị mới có thể bị khóa city nhầm theo bản ghi trước hoặc giữ note cũ.

Đúng:

```ts
editor.load({
  id: 'E-15',
  code: 'EQ-015',
  name: 'Máy ảnh',
  cityId: 'HN',
  pricePerDayVnd: 120000,
  note: '',
  cityLocked: false,
});
```

Sau khi nạp:

- `code` vẫn disabled nhưng giá trị thành `EQ-015`.
- `cityId` được enable vì `cityLocked: false`.
- `name`, `pricePerDayVnd`, `note` nhận giá trị của E-15, không còn giữ E-14.
- Lượt PATCH E-14 đang chờ (nếu có) không được phép ghi `saveStatus` sang màn hình E-15.
- DTO của E-15 có thể chứa `cityId: 'HN'`, nhưng không chứa `code`.

Khi **logout hoặc chuyển tài khoản/tenant**, bài toán còn nghiêm ngặt hơn: state form có thể chứa ghi chú, địa chỉ hoặc thông tin nhạy cảm. Ứng dụng cần reset/ẩn dữ liệu không còn thuộc quyền hiện hành, hủy subscription của scope cũ và không cho response đến muộn tái hiện dữ liệu phiên trước. Việc đặt `cityLocked` trên frontend không thay thế kiểm tra quyền của API theo session.

Nếu một form có dữ liệu chưa lưu, việc chuyển record có thể cần hỏi người dùng trước khi bỏ nội dung. Nhưng nếu quyền truy cập đã bị thu hồi, không được giữ hiển thị dữ liệu nhạy cảm chỉ vì cần hỏi xác nhận. Chính sách giữ draft cần được xác định theo phạm vi user/tenant, không dùng chung vô điều kiện.

### `patchValue`, `setValue` và `reset` không cùng mục đích

| API | Ý nghĩa thực tế | Cảnh báo khi đổi bản ghi |
|---|---|---|
| `patchValue(partial)` | Cập nhật một phần control hiện có | Field không được truyền có thể giữ giá trị bản ghi cũ |
| `setValue(full)` | Cập nhật đầy đủ giá trị theo cấu trúc group | Không tự diễn đạt chính sách disabled trừ khi xử lý riêng |
| `reset(valuesOrStates)` | Reset trạng thái thao tác/giá trị; có thể nhận `{value, disabled}` | Phù hợp khi nạp bản ghi mới với lock policy rõ ràng |
| `disable()/enable()` | Thay trạng thái control và validation | Có thể phát `valueChanges`/`statusChanges` nếu không tắt emission |

Không chọn `patchValue` cho một snapshot mới **chỉ vì nó viết ít dòng**, nếu việc thiếu một field khiến UI giữ dữ liệu cũ. Với form có control disabled từ trước, `setValue` thay giá trị nhưng không bảo đảm đưa mọi disabled state về đúng chính sách của bản ghi mới; phải thiết lập trạng thái khóa có chủ đích.

## 17. RxJS cho form: sự kiện thay đổi không phải DTO

`form.valueChanges` phát **các giá trị tổng hợp** khi form thay đổi; nó không phải hợp đồng backend. Với form có disabled controls, kiểu kết quả có thể thiếu trường; một thao tác enable/disable có thể làm số field trong emission thay đổi.

Nếu cần hiển thị một **bản xem trước** theo dữ liệu hiện tại:

```ts
import {
  map,
  startWith,
} from 'rxjs';

const preview$ = form.valueChanges.pipe(
  startWith(form.value),
  map(() => {
    const raw = form.getRawValue();
    return {
      title: raw.name.trim(),
      displayedPrice: raw.pricePerDayVnd + ' VND/ngày',
    };
  }),
);
```

Đoạn code này giả định `form` là `EquipmentForm` đã tạo ở mục 11. `preview$` là **giá trị trình bày**, không phải body gửi API. Nếu phương thức `loadEquipmentForm` dùng `emitEvent: false`, subscriber `preview$` sẽ **không tự biết lần nạp ấy qua `valueChanges`**; khi cần preview phản ánh bản ghi mới, hãy tạo một trigger tải rõ ràng hoặc dùng một Signal snapshot do tầng điều phối sở hữu. Không lẫn `emitEvent: false` với “Angular không đổi giá trị form”.

### Debounce để tìm kiếm khác với xác nhận lưu

Một ô tìm kiếm từ danh sách có thể dùng:

```ts
const search$ = queryControl.valueChanges.pipe(
  map(value => value.trim()),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(query => api.search(query)),
);
```

`queryControl` là `FormControl<string>`, `api.search` trả Observable HTTP, các toán tử nhập từ `rxjs`. Nếu chỉ cần kết quả tìm kiếm mới nhất, `switchMap` hợp lý. Tuy nhiên, đặt `debounceTime` trước `switchMap` có nghĩa request cũ chỉ bị unsubscribe **khi query mới đi qua debounce**, không nhất thiết ngay lúc nhập ký tự mới.

Với **lệnh lưu thay đổi**, không mặc nhiên dùng `switchMap` vì request ghi cũ có thể đã được backend nhận. Dùng nút submit đã khóa khi `saving` như mục 15, hoặc tạo một command stream chọn `concatMap` nếu mọi lệnh lưu phải được xếp hàng, `exhaustMap` nếu cần bỏ lần nhấn lặp trong lúc đang lưu, hay một chính sách request idempotent theo nghiệp vụ. Chọn toán tử theo **tác dụng của lệnh**, không theo tên biểu mẫu.

**Không dùng `distinctUntilChanged` lên raw `form.value` mà không có comparator phù hợp.** FormGroup thường phát object mới và so mặc định theo reference có thể không lọc được các field tương đương. Nếu muốn tránh request lặp, chuẩn hóa điều kiện đầu vào và dùng comparator xét đủ field liên quan, kể cả khi một số control đang disabled.

## 18. Kiểm thử sự khác nhau giữa `value`, raw value và DTO

Những quy tắc disabled là hành vi của Angular Reactive Forms, không cần mở trình duyệt hay gọi backend để test. Một bộ unit test trực tiếp trên `FormGroup` giúp kiểm tra chính xác cả **shape dữ liệu** lẫn **quy tắc gửi API**.

### 18.1. Control bị disabled không biến mất khỏi raw value

```ts
import { FormArray, FormControl } from '@angular/forms';

describe('EquipmentForm disabled values', () => {
  it('form.value bỏ field disabled, getRawValue giữ chúng', () => {
    const form = createEquipmentForm();
    loadEquipmentForm(form, sample);

    expect(form.controls.code.disabled).toBeTrue();
    expect(form.controls.cityId.disabled).toBeTrue();
    expect(form.controls.code.value).toBe('EQ-014');
    expect(form.controls.cityId.value).toBe('HCM');

    expect(form.value).toEqual({
      name: 'Xe đạp địa hình',
      pricePerDayVnd: 60000,
      note: 'Đã kiểm tra phanh',
    });

    expect(form.getRawValue()).toEqual({
      code: 'EQ-014',
      name: 'Xe đạp địa hình',
      cityId: 'HCM',
      pricePerDayVnd: 60000,
      note: 'Đã kiểm tra phanh',
    });
  });

  it('mapper không gửi code và bỏ cityId khi bị khóa', () => {
    const form = createEquipmentForm();
    loadEquipmentForm(form, sample);

    expect(buildUpdateEquipmentDto(form, true)).toEqual({
      name: 'Xe đạp địa hình',
      pricePerDayVnd: 60000,
      note: 'Đã kiểm tra phanh',
    });
  });

  it('nạp bản ghi không khóa cityId thì DTO có cityId', () => {
    const form = createEquipmentForm();
    const unlocked: EquipmentSnapshot = {
      ...sample,
      id: 'E-15',
      code: 'EQ-015',
      cityId: 'HN',
      cityLocked: false,
    };
    loadEquipmentForm(form, unlocked);

    expect(form.controls.cityId.enabled).toBeTrue();
    expect(form.value.cityId).toBe('HN');
    expect(buildUpdateEquipmentDto(form, unlocked.cityLocked))
      .toEqual({
        name: 'Xe đạp địa hình',
        pricePerDayVnd: 60000,
        note: 'Đã kiểm tra phanh',
        cityId: 'HN',
      });
  });

  it('disable toàn FormGroup không thể dùng làm quy tắc lọc DTO', () => {
    const form = createEquipmentForm();
    loadEquipmentForm(form, sample);

    form.disable({ emitEvent: false });

    expect(form.status).toBe('DISABLED');
    expect(form.valid).toBeFalse();
    expect(form.value).toEqual(form.getRawValue());

    // Quy tắc DTO vẫn rõ ràng dù cả group bị disabled.
    expect('code' in buildUpdateEquipmentDto(form, true)).toBeFalse();
    expect('cityId' in buildUpdateEquipmentDto(form, true)).toBeFalse();
  });

  it('FormArray bỏ disabled element khỏi value, raw giữ đủ', () => {
    const tags = new FormArray([
      new FormControl('A', { nonNullable: true }),
      new FormControl(
        { value: 'B', disabled: true },
        { nonNullable: true },
      ),
      new FormControl('C', { nonNullable: true }),
    ]);

    expect(tags.value).toEqual(['A', 'C']);
    expect(tags.getRawValue()).toEqual(['A', 'B', 'C']);
  });
});
```

Test **cả nhóm disabled** là trường hợp biên quan trọng vì nó phá giả định “lấy `form.value` là tự loại field khóa”. Unit test không nên chỉ test tình huống một control disabled lúc ban đầu rồi cho rằng mọi biến thể đều tương đương.

### 18.2. Validation và `emitEvent`

```ts
describe('disabled status và emissions', () => {
  it('control disabled được loại khỏi validation của group', () => {
    const form = createEquipmentForm();
    loadEquipmentForm(form, { ...sample, cityLocked: false });

    form.controls.cityId.setValue('');
    expect(form.controls.cityId.invalid).toBeTrue();
    expect(form.invalid).toBeTrue();

    form.controls.cityId.disable();
    expect(form.controls.cityId.status).toBe('DISABLED');
    expect(form.controls.cityId.valid).toBeFalse();
    expect(form.controls.cityId.invalid).toBeFalse();
    expect(form.valid).toBeTrue();

    form.controls.cityId.enable();
    expect(form.controls.cityId.status).toBe('INVALID');
    expect(form.invalid).toBeTrue();
  });

  it('emitEvent: false không làm control giữ nguyên trạng thái', () => {
    const form = createEquipmentForm();
    loadEquipmentForm(form, { ...sample, cityLocked: false });
    const events: unknown[] = [];

    const subscription = form.valueChanges.subscribe(value => {
      events.push(value);
    });

    form.controls.cityId.disable({ emitEvent: false });
    expect(form.controls.cityId.disabled).toBeTrue();
    expect(form.value.cityId).toBeUndefined();
    expect(events).toEqual([]);

    form.controls.cityId.enable();
    expect(events.length).toBe(1);
    expect(form.value.cityId).toBe('HCM');

    subscription.unsubscribe();
  });
});
```

`form.valid` trong test trên chỉ thành `true` sau khi disable `cityId` vì các control enabled còn lại đã có giá trị hợp lệ từ `sample`. Nếu trường `name` cũng rỗng, nhóm vẫn có thể `INVALID`. Test không chứng minh “disabled form là valid”, mà chứng minh **validator của disabled child không còn đóng góp vào validation của parent enabled**.

## 19. Kiểm thử HTTP payload và DOM

Test integration đảm bảo rằng:

1. Control `code` và `cityId` hiển thị đúng trạng thái disabled trên DOM.
2. Submit đọc một snapshot có kiểu, sau đó gửi **DTO được chọn field**, không gửi raw form.
3. Khi chuyển bản ghi trong lúc save request còn đang chờ, phản hồi của lượt cũ không được sửa trạng thái của bản ghi mới.

### 19.1. Test submit với `HttpTestingController`

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentEditorComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EquipmentEditorComponent],
      providers: [
        EquipmentApiService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();
  });

  it('gửi PATCH đúng DTO, bỏ code và cityId bị khóa', () => {
    const fixture = TestBed.createComponent(EquipmentEditorComponent);
    const editor = fixture.componentInstance;
    const http = TestBed.inject(HttpTestingController);

    editor.load(sample);
    fixture.detectChanges();

    const element = fixture.nativeElement as HTMLElement;
    const code = element.querySelector('#code') as HTMLInputElement;
    const city = element.querySelector('#cityId') as HTMLSelectElement;

    expect(code.disabled).toBeTrue();
    expect(city.disabled).toBeTrue();

    editor.save();
    const request = http.expectOne(req =>
      req.method === 'PATCH'
      && req.url === '/api/equipment/E-14'
    );

    expect(request.request.body).toEqual({
      name: 'Xe đạp địa hình',
      pricePerDayVnd: 60000,
      note: 'Đã kiểm tra phanh',
    });
    expect(editor.saving()).toBeTrue();

    request.flush(null); // Endpoint trả thành công, không có body.
    expect(editor.saveStatus()).toBe('saved');
    expect(editor.saving()).toBeFalse();

    fixture.destroy();
    http.verify();
  });

  it('không gửi nếu một control enabled bắt buộc bị rỗng', () => {
    const fixture = TestBed.createComponent(EquipmentEditorComponent);
    const editor = fixture.componentInstance;
    const http = TestBed.inject(HttpTestingController);

    editor.load(sample);
    editor.form.controls.name.setValue('');
    expect(editor.form.invalid).toBeTrue();

    editor.save();
    http.expectNone(req => req.url.startsWith('/api/equipment/'));

    fixture.destroy();
    http.verify();
  });
});
```

`request.flush(null)` mô phỏng PATCH thành công. Ở backend thật, thành công phải tuân thủ xác thực, validation và hợp đồng response; unit test payload chỉ chứng minh client **không tự ý gửi dư field**, không chứng minh quyền sửa ngoài server.

### 19.2. Test đổi record trong lúc PATCH đang chờ

```ts
it('không để PATCH E-14 ghi trạng thái vào E-15', () => {
  const fixture = TestBed.createComponent(EquipmentEditorComponent);
  const editor = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  editor.load(sample);
  editor.save();

  const oldRequest = http.expectOne(req =>
    req.url === '/api/equipment/E-14' && req.method === 'PATCH'
  );
  expect(oldRequest.cancelled).toBeFalse();

  editor.load({
    ...sample,
    id: 'E-15',
    code: 'EQ-015',
    name: 'Máy ảnh',
    cityId: 'HN',
    cityLocked: false,
  });

  expect(oldRequest.cancelled).toBeTrue();
  expect(editor.saveStatus()).toBe('idle');
  expect(editor.saving()).toBeFalse();
  expect(editor.form.controls.cityId.enabled).toBeTrue();
  expect(editor.form.controls.code.value).toBe('EQ-015');

  // Không gửi request E-15 nếu người dùng chưa nhấn Lưu.
  http.expectNone('/api/equipment/E-15');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
```

Test này thuộc cùng `describe` và `beforeEach` của mục 19.1. Nó chứng minh subscription client bị hủy bằng cờ `cancelled` và UI của E-15 không nhận trạng thái cũ. **Không thể suy ra backend đã rollback PATCH E-14**; nếu giao dịch đó bắt buộc hoàn tất, chính sách phù hợp có thể là khóa chuyển trang hoặc xác nhận kết quả từ server thay vì hủy ngầm.

### 19.3. Test cập nhật giao diện sau khi thay control state

```ts
it('DOM phản ánh disabled state của bản ghi mới', async () => {
  const fixture = TestBed.createComponent(EquipmentEditorComponent);
  const editor = fixture.componentInstance;

  editor.load(sample);
  fixture.detectChanges();

  const city = (fixture.nativeElement as HTMLElement)
    .querySelector('#cityId') as HTMLSelectElement;
  expect(city.disabled).toBeTrue();

  editor.load({ ...sample, cityLocked: false });
  await fixture.whenStable();
  fixture.detectChanges();

  expect(city.disabled).toBeFalse();
  expect(editor.form.getRawValue().cityId).toBe('HCM');

  fixture.destroy();
});
```

Lời gọi `loadEquipmentForm(..., { emitEvent:false })` thay control state của Reactive Forms ngay tại model; Angular ControlValueAccessor cập nhật disabled trên widget. Test dùng `fixture.detectChanges()/whenStable()` để kiểm tra **DOM thực tế**, không chỉ thuộc tính `form.controls.cityId.disabled`.

## 20. Những lỗi phổ biến khi chuyển form thành request

| Dấu hiệu | Nguyên nhân | Hướng xử lý |
|---|---|---|
| API báo thiếu `cityId` dù UI có hiển thị | Field bị disabled nên bị loại khỏi `form.value` | Quyết định DTO theo hợp đồng; dùng raw value có chọn trường nếu cần |
| API nhận cả `code` hoặc `ownerId` không được phép sửa | Gửi thẳng `getRawValue()` | Mapper allowlist field cập nhật; backend từ chối field trái quyền |
| `form.value` bất ngờ chứa field disabled sau khi khóa toàn form | Disabled **cả FormGroup** có quy tắc tổng hợp khác | Không dựa vào `value` làm bộ lọc payload; test case này |
| TypeScript báo `string \| undefined` | Typed `form.value` có dạng `Partial` | Xử lý missing hoặc đọc raw value rồi map DTO |
| Form bị disabled nhưng code kiểm tra `!form.invalid` vẫn cho submit | `DISABLED` không phải `VALID` | Kiểm tra `status === 'VALID'`, chặn form.disabled/pending |
| Dữ liệu trông đúng nhưng validator không chạy trên control khóa | Disabled được loại khỏi validation | Backend validate, kiểm tra khi enable lại |
| Sau đổi record, thành phố vẫn khóa như record trước | Dùng `patchValue` mà không reset disabled state | `reset({ value, disabled })` hoặc enable/disable theo snapshot |
| Disabled làm `valueChanges` gửi HTTP ngoài dự kiến | `disable()/enable()` mặc định có thể phát sự kiện | `emitEvent:false` khi thích hợp, hoặc điều phối lệnh rõ nghĩa |
| `emitEvent:false` khiến preview không đổi | Preview chỉ đọc emissions cũ | Đồng bộ preview qua trigger/nơi sở hữu state |
| `FormArray.value` dịch vị trí các dòng | Disabled entries không nằm trong aggregate array | Dùng ID ổn định, map từ raw có chính sách |
| Custom CVA mất field nội bộ khi parent đọc raw | Giá trị CVA không chứa field cần xuất | Thiết kế CVA value contract và test boundary |
| `readonly` checkbox/select không khóa như mong đợi | HTML readonly không có hiệu lực như trên text input | Dùng trạng thái UI/form thích hợp |
| Lưu lúc request trước chưa xong gửi nhiều PATCH cạnh tranh | Không có chính sách concurrency | Block submit, queue lệnh hoặc thiết kế idempotency |
| Lỗi cũ hiện trên form của bản ghi mới | Callback không kiểm tra context/epoch | Teardown khi đổi record + guard kết quả |
| Xóa số trong input vẫn nhận `null` dù control typed number | Runtime của input accessor khác khẳng định compile-time | Validation runtime và backend; xử lý giá trị null rõ ràng |
| UI disable field rồi cho rằng không thể bị sửa qua HTTP | Nhầm điều khiển giao diện với phân quyền | Backend xác minh ID, quyền và danh sách field |

Một cách review hữu ích là ghi rõ trong code **bốn câu hỏi**: field được hiển thị hay không, người dùng có được nhập không, field có tham gia validation không, và API có nhận trường ấy không. Không suy ra câu trả lời thứ tư chỉ từ ba câu đầu.

## 21. Bài tập thực hành: biểu mẫu cập nhật thiết bị

Một ứng dụng quản lý **thiết bị cho thuê** có hai bản ghi độc lập:

| Thuộc tính | Thiết bị `E-14` | Thiết bị `E-15` |
|---|---|---|
| `code` | `EQ-014` | `EQ-015` |
| `name` | Xe đạp địa hình | Máy ảnh |
| `cityId` | `HCM` | `HN` |
| `pricePerDayVnd` | 60.000 VND | 120.000 VND |
| `note` | Đã kiểm tra phanh | Chuẩn bị pin dự phòng |
| `cityLocked` | `true` | `false` |

API cập nhật dùng `PATCH /api/equipment/:id`. Chỉ nhận `name`, `pricePerDayVnd`, `note`; có thể nhận thêm `cityId` **nếu city không bị khóa**. Không được nhận `code` trong body. Thiết bị đã khóa city phải giữ thành phố cũ ở backend. API xác thực người dùng và kiểm tra quyền chỉnh sửa riêng.

### Phần A — Phân biệt giá trị form

1. Tạo typed `FormGroup` có `code`, `name`, `cityId`, `pricePerDayVnd`, `note`. Dùng `nonNullable` phù hợp, `Validators.required`, giới hạn chiều dài và số tiền không âm.
2. Khi nạp `E-14`, đặt `code` disabled và `cityId` disabled. Viết ra kết quả kỳ vọng của `form.controls.cityId.value`, `form.value` và `form.getRawValue()`.
3. Khi nạp `E-15`, giữ `code` disabled nhưng enable `cityId`. Dự đoán trường nào xuất hiện lại trong `form.value`.
4. Sau đó gọi `form.disable()` cho cả nhóm. Kiểm tra `form.status`, `form.valid` và hình dạng `form.value`. Vì sao không được coi `form.value` là bộ lọc field gửi API?
5. Tạo một `FormArray` gồm ba `FormControl` giá trị `'A'`, `'B'`, `'C'`, disable mục `'B'`. So sánh `array.value` và `array.getRawValue()`. Điều gì xảy ra nếu dùng index của `array.value` như ID dòng?

### Phần B — Mapper và gửi request

6. Viết `buildUpdateEquipmentDto(form, cityLocked)` với **danh sách trường được phép gửi**. Với `E-14`, không gửi `cityId` và `code`. Với `E-15`, gửi `cityId: 'HN'` nhưng không gửi `code`.
7. Thêm một field `ownerId` vào FormGroup, disabled và chỉ để hiển thị. Mapper có cần thay đổi không? Vì sao cách gửi thẳng `getRawValue()` trở nên nguy hiểm hơn?
8. Giả sử người dùng nhập `name = '   '`. `Validators.required` thông thường có đủ để bảo đảm tên hợp lệ sau `trim()` không? Hãy viết thêm custom validator và nêu yêu cầu kiểm tra của backend.
9. Nếu người dùng xóa ô nhập giá thuộc `input type="number"`, giá trị runtime có thể là gì dù FormControl được khai báo `nonNullable`? Thiết kế cách ngăn submit và xử lý lỗi.
10. Thiết kế chính sách khi người dùng nhấn Lưu hai lần nhanh, hoặc chuyển E-14 → E-15 trong lúc PATCH của E-14 chưa hoàn tất. Phân biệt hủy subscription với rollback phía backend.

### Phần C — Angular và kiểm thử

11. Tạo standalone component sử dụng `ReactiveFormsModule`, `formControlName` và `OnPush`. Không bind `[disabled]` thủ công vào input đang dùng `formControlName`; trạng thái khóa lấy từ FormControl.
12. Viết test `HttpTestingController` xác nhận request `PATCH /api/equipment/E-14` **không có `code` và `cityId`**, dù hai trường vẫn tồn tại trong raw form.
13. Viết test kiểm tra `form.disable()` làm cả nhóm có `status === 'DISABLED'`, nhưng mapper vẫn không gửi các trường bị cấm.
14. Viết test chuyển từ bản ghi `cityLocked: true` sang `cityLocked: false`, xác minh widget `cityId` được enable ở DOM và field ấy xuất hiện trong DTO của bản ghi mới.
15. Nếu form được reset với `{ emitEvent: false }` trong khi một preview phụ thuộc `valueChanges`, preview có tự nhận emission mới không? Thiết kế một nơi phát thông báo tải record có chủ đích.
16. Mô tả cách backend xử lý request cố ý chứa `{ cityId: 'HN', code: 'EQ-999' }` cho thiết bị `E-14` đang bị khóa city.

### Tự đối chiếu kết quả

**Trường hợp E-14** (với form model và DTO ở mục 10–12):

```ts
const locked: EquipmentSnapshot = {
  id: 'E-14',
  code: 'EQ-014',
  name: 'Xe đạp địa hình',
  cityId: 'HCM',
  pricePerDayVnd: 60000,
  note: 'Đã kiểm tra phanh',
  cityLocked: true,
};

const form = createEquipmentForm();
loadEquipmentForm(form, locked);

// Control disabled vẫn giữ value:
form.controls.cityId.value; // 'HCM'

// Parent enabled chỉ tổng hợp các control con enabled:
form.value;
// {
//   name: 'Xe đạp địa hình',
//   pricePerDayVnd: 60000,
//   note: 'Đã kiểm tra phanh'
// }

// Raw snapshot:
form.getRawValue();
// {
//   code: 'EQ-014', name: 'Xe đạp địa hình',
//   cityId: 'HCM', pricePerDayVnd: 60000,
//   note: 'Đã kiểm tra phanh'
// }

// DTO gửi PATCH:
buildUpdateEquipmentDto(form, locked.cityLocked);
// {
//   name: 'Xe đạp địa hình',
//   pricePerDayVnd: 60000,
//   note: 'Đã kiểm tra phanh'
// }
```

**Trường hợp E-15** là một ca khác, không cộng dồn giá trị của hai thiết bị. Nạp snapshot mới:

```ts
loadEquipmentForm(form, {
  id: 'E-15',
  code: 'EQ-015',
  name: 'Máy ảnh',
  cityId: 'HN',
  pricePerDayVnd: 120000,
  note: 'Chuẩn bị pin dự phòng',
  cityLocked: false,
});

form.value;
// {
//   name: 'Máy ảnh',
//   cityId: 'HN',
//   pricePerDayVnd: 120000,
//   note: 'Chuẩn bị pin dự phòng'
// }

buildUpdateEquipmentDto(form, false);
// {
//   name: 'Máy ảnh',
//   pricePerDayVnd: 120000,
//   note: 'Chuẩn bị pin dự phòng',
//   cityId: 'HN'
// }
```

Khi gọi `form.disable()`, cả nhóm chuyển `DISABLED`; `valid` và `invalid` đều không có nghĩa `true`. `form.value` của **nhóm disabled** có thể chứa tất cả field; điều đó **không được phép** làm mapper gửi thêm `code` hay `ownerId`. Với FormArray `['A', 'B', 'C']` có B disabled, `array.value` là `['A', 'C']`, còn raw là `['A', 'B', 'C']`.

`Validators.required` không tự loại chuỗi chỉ chứa khoảng trắng sau `trim`; cần custom non-blank validator ở client và kiểm tra lại ở backend. Khi `input type=number` bị xóa, giá trị runtime có thể là `null`; tuyệt đối không chỉ dựa vào `nonNullable` trong type để giả định dữ liệu từ DOM luôn là number hợp lệ.

Backend phải từ chối thay đổi `cityId` của E-14 và field `code` không thuộc hợp đồng cập nhật, kể cả khi client tự enable control rồi gửi HTTP. Test frontend chứng minh UI tạo DTO đúng; kiểm thử phân quyền backend là trách nhiệm riêng.

## 22. Ghi nhớ

**Disabled là một trạng thái của control, không phải quy tắc chọn dữ liệu gửi API.** Với nhóm enabled, `form.value` thường bỏ các child disabled; `getRawValue()` chứa cả giá trị bị khóa. Khi chính FormGroup bị disabled, `form.value` có thể lại chứa mọi child value. `FormControl.value` vẫn giữ giá trị của một control bị disabled. Với `FormArray`, việc bỏ disabled entry còn có thể làm thay đổi vị trí trong mảng tổng hợp.

Hãy tạo **DTO theo danh sách trường được phép gửi**, sau khi đọc snapshot phù hợp từ form; tách ID trong URL, dữ liệu hiển thị và field được cập nhật. `disabled` làm control không tham gia validation khi parent enabled, nhưng không chứng minh dữ liệu hợp lệ hay người dùng có quyền. Chỉ dùng `readonly` khi widget hỗ trợ và đúng mục tiêu UX; backend luôn chịu trách nhiệm xác thực, phân quyền và kiểm tra hợp đồng.

Khi nạp bản ghi mới, dùng `reset` với giá trị và trạng thái enabled/disabled có chủ đích, không để field bị khóa “rò” từ bản ghi trước. Khi form có `valueChanges`, nhớ rằng `enable()/disable()` có thể phát sự kiện; `emitEvent: false` ngăn emission chứ không giữ nguyên trạng thái form. RxJS xử lý request, hủy subscription và lỗi theo vòng đời, còn Signal có thể giữ state hiển thị; thao tác PATCH đã tới server không tự được rollback chỉ vì frontend unsubscribe.

Cuối cùng, kiểm thử **cả ba đầu ra**: giá trị control, giá trị tổng hợp/raw và **JSON thực sự được gửi**. Một thiết kế Reactive Forms đáng tin cậy không chỉ ngăn người dùng sửa nhầm field trên giao diện, mà còn gửi đúng những gì API cho phép — không thiếu và không thừa.
