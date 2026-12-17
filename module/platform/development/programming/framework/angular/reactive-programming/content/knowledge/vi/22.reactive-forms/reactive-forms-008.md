# Quản lý patchValue, reset và emitEvent để tránh vòng lặp

Một trang Angular có bộ lọc khóa học gồm từ khóa, trạng thái lưu trữ và cách sắp xếp. Người dùng nhập “RxJS”, đồng thời URL hoặc NgRx Store cung cấp trạng thái bộ lọc mới. Component gọi `form.patchValue(...)` để đưa trạng thái bên ngoài vào Reactive Form. Nếu nó cũng subscribe vào `form.valueChanges` để gửi mọi thay đổi ngược lên Store, việc cập nhật từ Store có thể bị coi nhầm là **thao tác người dùng**, phát sinh thêm action, HTTP request hoặc thậm chí một **vòng lặp hai chiều**.

Để xử lý đúng, không thể chỉ ghi nhớ mẹo “thêm `{ emitEvent: false }`”. Cần hiểu **ai là nguồn sự thật**, một phép gán đang mang ý nghĩa **khởi tạo/khôi phục từ bên ngoài** hay **ý định mới của người dùng**, `patchValue` và `reset` thực sự thay đổi những gì, và vì sao việc chặn event không đồng nghĩa chặn validation hoặc cập nhật view.

Bài thuộc chương **Biểu mẫu phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module học cách tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử chuyển đổi trạng thái. Bài này tập trung trực tiếp vào **“Quản lý patchValue, reset và emitEvent để tránh vòng lặp”**, với ví dụ form có kiểu, đồng bộ state ngoài, xử lý bất đồng bộ và kiểm thử.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `setValue`, `patchValue` và `reset` trên `FormControl`, `FormGroup` và `FormArray`.
2. Hiểu ý nghĩa `emitEvent`, `onlySelf` và các tùy chọn liên quan đến cập nhật control.
3. Giải thích vì sao thay đổi **bằng code** cũng có thể phát `valueChanges`, `statusChanges` hoặc `events`.
4. Dùng `{ emitEvent: false }` khi đưa dữ liệu **từ URL/Store/API vào form**, không tạo “echo” ngược lên chính nguồn đó.
5. Chọn đúng ngữ nghĩa `reset` cho form nullable/non-nullable, disabled controls, `pristine` và `touched`.
6. Phân biệt việc **khôi phục dữ liệu** với một **event người dùng** cần debounce, validate và gửi HTTP.
7. Thiết kế hướng dữ liệu rõ giữa Reactive Forms, Signals, RxJS và NgRx; tránh cập nhật hai chiều vô điều kiện.
8. Viết kiểm thử xác minh số event, giá trị/validation, hủy yêu cầu cũ, lựa chọn ưu tiên nguồn và trạng thái form.

## 1. Nhìn một form thành hai phần: giá trị và luồng thay đổi

Reactive Form cung cấp cả **trạng thái hiện hành** lẫn các **Observable** thông báo khi trạng thái thay đổi.

~~~typescript
import { FormControl } from '@angular/forms';

const query = new FormControl('', { nonNullable: true });

console.log(query.value); // '' — snapshot đồng bộ.

const subscription = query.valueChanges.subscribe(value => {
  console.log('Form phát giá trị:', value);
});

query.setValue('Angular'); // valueChanges phát 'Angular'.
query.setValue('RxJS');    // valueChanges phát 'RxJS'.

subscription.unsubscribe();
~~~

Ba khái niệm cần tách:

- **Giá trị:** `control.value` hoặc `form.getRawValue()` cho biết giá trị ngay tại thời điểm đọc.
- **Notification:** `valueChanges` và `statusChanges` là Observable; một lần `setValue` bằng code cũng có thể phát, **không chỉ input từ người dùng**.
- **Tác vụ phát sinh:** subscribe và gọi API/Store khi nhận notification là **quyết định của ứng dụng**, không phải hành vi bắt buộc của form.

Nếu ứng dụng subscribe như sau:

~~~typescript
form.valueChanges.subscribe(value => {
  facade.updateFilters(value);
});
~~~

thì mọi lần chương trình gọi `patchValue` hoặc `reset` với mặc định `emitEvent: true` **cũng có thể kích hoạt `updateFilters`**. Nếu facade phát dữ liệu mới khiến component patch ngược lại, một chu trình phản hồi xuất hiện.

~~~mermaid
flowchart LR
    USER["Người dùng nhập liệu"] --> FORM["Reactive Form"]
    FORM -->|"valueChanges"| STORE["Facade / NgRx Store"]
    STORE -->|"state mới"| PATCH["form.patchValue(...)"]
    PATCH -->|"mặc định phát event"| FORM
    PATCH -. "emitEvent:false cắt echo" .-> STOP["Không phát valueChanges khi restore"]
~~~

**Mấu chốt:** `valueChanges` không tự phân biệt “người dùng vừa sửa” và “ứng dụng vừa đồng bộ dữ liệu”. Developer phải thiết kế **nguồn gốc thay đổi** bằng kiến trúc hoặc explicit event/command, thay vì suy luận mọi event là hành động người dùng.

## 2. setValue, patchValue và reset không giống nhau

Trước khi chọn `emitEvent`, hãy chọn **đúng phương thức** theo nghiệp vụ.

| API | Ý nghĩa chính | Hành vi quan trọng |
| --- | --- | --- |
| `control.setValue(value, options?)` | Đặt một giá trị cho FormControl | Gọi validation và theo mặc định phát event |
| `control.patchValue(value, options?)` | FormControl đơn lẻ: tương đương thực tế với `setValue` | Không có “partial object” đặc biệt trên FormControl |
| `formGroup.setValue(fullObject, options?)` | Đặt đầy đủ những field đã khai báo | Kiểm tra cấu trúc, lỗi nếu thiếu/không khớp field cần thiết |
| `formGroup.patchValue(partialObject, options?)` | Chỉ cập nhật các field được cung cấp | Các field khác được giữ nguyên; field lạ không được dùng để thêm control |
| `formArray.setValue(values, options?)` | Đặt giá trị theo đúng cấu trúc các control trong mảng | Không tự tạo/xóa control |
| `formArray.patchValue(values, options?)` | Đặt một phần theo các vị trí control hiện có | Không thay `push/insert/removeAt/clear` |
| `control.reset(valueOrState?, options?)` | Đưa lại giá trị, trạng thái tương tác và validation | Đánh dấu pristine/untouched; có thể thay trạng thái disabled |

### Ví dụ nhóm control có kiểu

~~~typescript
import { FormControl, FormGroup } from '@angular/forms';

type SortMode = 'recent' | 'title';

const filters = new FormGroup({
  query: new FormControl('', { nonNullable: true }),
  includeArchived: new FormControl(false, { nonNullable: true }),
  sort: new FormControl<SortMode>('recent', { nonNullable: true })
});

filters.setValue({
  query: 'signals',
  includeArchived: true,
  sort: 'title'
}); // Đặt toàn bộ nhóm.

filters.patchValue({ query: 'rxjs' });
console.log(filters.getRawValue());
// { query: 'rxjs', includeArchived: true, sort: 'title' }
~~~

Đối với typed forms, TypeScript giúp phát hiện trường hợp truyền object không đúng cấu trúc từ khi viết code. Nhưng dữ liệu đọc từ JSON/URL vẫn cần validation ở runtime: ép kiểu `as Filters` **không** biến dữ liệu bên ngoài thành hợp lệ.

### Khi nào dùng setValue?

Dùng `setValue` khi có một snapshot **đầy đủ và đã kiểm tra** toàn bộ các trường. Nếu backend yêu cầu một schema cụ thể, việc `setValue` báo thiếu field có thể giúp phát hiện lỗi tích hợp sớm.

### Khi nào dùng patchValue?

Dùng `patchValue` khi chỉ muốn đổi một tập con, ví dụ cập nhật `query` mà vẫn giữ `sort` và `includeArchived`. Đừng gọi `patchValue` với một object thiếu field rồi **mong các field còn lại tự reset**; chúng sẽ giữ giá trị trước đó.

### Khi nào dùng reset?

Dùng `reset` khi đây là **một lần bắt đầu lại ngữ cảnh form**: xóa bộ lọc, mở bản ghi khác, hủy thao tác soạn thảo hoặc đưa form về snapshot khôi phục rồi đánh dấu là chưa chỉnh sửa. `reset` không chỉ gán giá trị: nó còn ảnh hưởng những cờ tương tác như `pristine` và `touched`.

## 3. Tùy chọn emitEvent: false thực sự làm gì?

Các API cập nhật Reactive Forms chấp nhận `{ emitEvent: false }` ở mức phù hợp để **không phát các thông báo Observable của form/control cho thao tác đó**.

~~~typescript
import { FormControl } from '@angular/forms';

const control = new FormControl('', { nonNullable: true });
const received: string[] = [];

control.valueChanges.subscribe(value => received.push(value));

control.setValue('A');
control.patchValue('B', { emitEvent: false });
control.reset('C', { emitEvent: false });

console.log(control.value); // 'C'
console.log(received);      // ['A']
~~~

Trong ví dụ này, **giá trị vẫn được cập nhật đầy đủ**. Chỉ có notification từ `patchValue` và `reset` bị chặn.

### Những điều không nên suy ra từ emitEvent: false

- **Không phải “không cập nhật value”**: `control.value`/`form.value` có thể đã đổi.
- **Không phải “bỏ qua validators”**: Angular vẫn có thể tính lại validity; async validators còn có thể thực thi dù notification bị tắt.
- **Không phải “không cập nhật input DOM”**: việc thông báo `valueChanges` và cơ chế model-to-view của ControlValueAccessor là hai hợp đồng khác nhau.
- **Không phải “chỉ ảnh hưởng người dùng”**: event từ code cũng bị chặn; các subscriber analytics/autosave/search sẽ không nhận event ấy.
- **Không phải cơ chế phân quyền**: ai có tham chiếu writable control vẫn có thể sửa giá trị.
- **Không phải transaction toàn cục**: nếu code **chủ động** dispatch action, gửi HTTP hoặc gọi service bên ngoài ngay sau patch thì `emitEvent:false` không chặn những thao tác ấy.

**Câu nên nhớ:** `emitEvent:false` chặn notification của thao tác cập nhật form, **không chặn bản thân thao tác cập nhật**.

### So sánh valueChanges, statusChanges và events

~~~typescript
import { FormControl, Validators } from '@angular/forms';

const email = new FormControl('', {
  nonNullable: true,
  validators: [Validators.required, Validators.email]
});

const valueLog: string[] = [];
const statusLog: string[] = [];

email.valueChanges.subscribe(value => valueLog.push(value));
email.statusChanges.subscribe(status => statusLog.push(status));

email.patchValue('invalid-email', { emitEvent: false });

console.log(email.value);   // 'invalid-email'
console.log(email.invalid); // true: validation vẫn được tính.
console.log(valueLog);      // []
console.log(statusLog);     // []

email.patchValue('learner@example.com');
console.log(email.valid);   // true.
console.log(valueLog);      // ['learner@example.com']
~~~

Kể cả một giá trị được gán giống trước đó, `setValue/patchValue` vẫn có thể phát event theo mặc định; **Reactive Forms không mặc định dùng `distinctUntilChanged` cho mỗi giá trị**. Nếu cần loại thay đổi tương đương khi gửi HTTP hoặc action, hãy đặt logic so sánh phù hợp **trong pipeline của consumer**.

## 4. onlySelf khác emitEvent

`onlySelf` kiểm soát **việc lan cập nhật tới control cha**, không phải cách duy nhất để chặn event. Hai tùy chọn là hai trục khác nhau.

| Tùy chọn | Mục đích | Tình huống |
| --- | --- | --- |
| `emitEvent: false` | Không phát notification cho cập nhật tương ứng | Restore/patch từ Store mà không echo vào `valueChanges` |
| `onlySelf: true` | Giới hạn việc tính/lan cập nhật lên ancestor | Thay nhiều child theo batch có chủ đích rồi cập nhật group cha |
| `emitModelToViewChange: false` trên `FormControl.setValue` | Ảnh hưởng cập nhật từ model tới view qua callback đã đăng ký | Trường hợp CVA chuyên biệt, **không đồng nghĩa** emitEvent |
| `emitViewToModelChange: false` trên `FormControl.setValue` | Ảnh hưởng kênh view-to-model liên quan đến binding tương ứng | Không dùng như cách thường quy để hủy `valueChanges` |

### Một batch có kiểm soát với onlySelf

~~~typescript
import { FormControl, FormGroup } from '@angular/forms';

const form = new FormGroup({
  query: new FormControl('', { nonNullable: true }),
  page: new FormControl(1, { nonNullable: true })
});

form.controls.query.setValue('RxJS', {
  onlySelf: true,
  emitEvent: false
});
form.controls.page.setValue(2, {
  onlySelf: true,
  emitEvent: false
});

// Sau khi cập nhật các child, đồng bộ giá trị/validation lên group.
form.updateValueAndValidity({ emitEvent: false });
console.log(form.getRawValue()); // { query: 'RxJS', page: 2 }
~~~

Nếu dùng `onlySelf:true` rồi **quên cập nhật ancestor**, snapshot `form.value` hoặc validation tổng thể có thể chưa nhất quán với child. Ngược lại, khi chỉ cần patch cả group một lần, `form.patchValue({...}, {emitEvent:false})` thường dễ hiểu hơn việc thao tác từng control và tự quản lý batch.

**Chi tiết API cần lưu ý:** `FormGroup.patchValue` có mặc định `onlySelf:true` theo tài liệu API Angular; nếu group nằm trong một group cha và yêu cầu **parent cũng được tính lại ngay**, hãy quyết định truyền `onlySelf:false` một cách rõ ràng. Đừng suy ra mặc định của `FormGroup.patchValue` giống mọi phương thức khác trên mọi kiểu control.

## 5. FormGroup và FormArray không tự biến patchValue thành đồng bộ cấu trúc

`patchValue` chỉ cập nhật các control **đã tồn tại**; nó không tự làm nhiệm vụ normalize array, tạo nhóm con hoặc xóa field cũ.

~~~typescript
import { FormArray, FormControl } from '@angular/forms';

const tags = new FormArray([
  new FormControl('Angular', { nonNullable: true }),
  new FormControl('RxJS', { nonNullable: true })
]);

tags.patchValue(['NgRx'], { emitEvent: false });
console.log(tags.getRawValue()); // ['NgRx', 'RxJS'].

tags.clear({ emitEvent: false });
tags.push(new FormControl('Signals', { nonNullable: true }), {
  emitEvent: false
});
tags.updateValueAndValidity({ emitEvent: false });
console.log(tags.getRawValue()); // ['Signals'].
~~~

Nếu khôi phục một danh sách từ server có số phần tử khác, phải quy định cách **đồng bộ cấu trúc control** (clear/push/insert/removeAt hoặc tái tạo FormArray). Chỉ truyền mảng mới vào `patchValue` rồi hy vọng độ dài tự thay đổi có thể để lại control cũ, validator cũ hoặc dữ liệu không mong muốn.

### setValue không phải “thêm field”

Với một `FormGroup`, danh sách control là cấu trúc do Angular quản lý. Khi cần thêm field động, dùng `addControl`/`removeControl`/`setControl` hoặc tái cấu trúc form; một object JSON chứa key mới không đủ để tạo `FormControl` tương ứng.

## 6. reset: giá trị, pristine, touched và nullability

Một form mới khởi tạo có thể ở trạng thái `pristine` và `untouched`. Sau khi người dùng nhập và rời input, nó có thể `dirty` và `touched`. Gọi `reset` đưa các cờ tương tác về trạng thái chưa chỉnh sửa.

~~~typescript
import { FormControl } from '@angular/forms';

const query = new FormControl('ban đầu', { nonNullable: true });
query.setValue('RxJS');
query.markAsDirty();
query.markAsTouched();

query.reset(undefined, { emitEvent: false });
console.log(query.value);      // 'ban đầu'
console.log(query.pristine);   // true
console.log(query.untouched);  // true
~~~

**Đừng nhầm:** gọi `setValue` bằng code **không tự động biến control thành dirty**. Những cờ `dirty/touched` chủ yếu gắn với đường cập nhật và tương tác trong view, hoặc thay đổi thủ công qua `markAs...`. Trong ví dụ trên ta chủ động đánh dấu trước khi gọi reset để minh họa sự khác biệt.

### nullable khác nonNullable

~~~typescript
import { FormControl } from '@angular/forms';

const nullable = new FormControl('Angular');
nullable.reset();
console.log(nullable.value); // null (kiểu string | null).

const strict = new FormControl('Angular', { nonNullable: true });
strict.reset();
console.log(strict.value);   // 'Angular'.
~~~

Theo quy tắc của `FormControl`, `nonNullable:true` thay đổi **giá trị mặc định khi reset**. Nó không phải validator dữ liệu từ server và không tự làm mọi API ngoài form non-null.

### reset có thể đặt lại disabled

~~~typescript
import { FormControl } from '@angular/forms';

const identifier = new FormControl('C-001', { nonNullable: true });
identifier.reset(
  { value: 'C-002', disabled: true },
  { emitEvent: false }
);

console.log(identifier.value);     // 'C-002'
console.log(identifier.disabled);  // true
~~~

`{ value, disabled }` là một **FormControlState** hợp lệ cho `reset`; không nhầm nó với object value của domain.

### getRawValue và disabled controls

~~~typescript
import { FormControl, FormGroup } from '@angular/forms';

const editForm = new FormGroup({
  title: new FormControl('Signals', { nonNullable: true }),
  code: new FormControl({
    value: 'C-001',
    disabled: true
  }, { nonNullable: true })
});

console.log(editForm.value);
// Với group đang enabled: chỉ có title, vì code disabled.
console.log(editForm.getRawValue());
// { title: 'Signals', code: 'C-001' }
~~~

Trong một group đang enabled, giá trị của control disabled **không có trong `form.value`** nhưng có trong `getRawValue()`. Điều đó ảnh hưởng typed forms, payload submit và bảo mật: **disabled không phải quyền truy cập**. Backend vẫn phải xác thực những field được phép thay đổi, kể cả nếu UI không cho sửa.

## 7. Sơ đồ vòng lặp: form → Store → form

Một cách đồng bộ sai điển hình:

~~~typescript
// PHẢN VÍ DỤ — không triển khai nguyên mẫu:
form.valueChanges.subscribe(values => {
  store.dispatch(filtersChanged({ filters: values }));
});

store.select(selectFilters).subscribe(filters => {
  form.patchValue(filters); // Mặc định emitEvent:true.
});
~~~

Vòng lặp có thể diễn ra:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant F as FormGroup
    participant VC as valueChanges
    participant S as Store/Reducer
    participant SEL as Selector
    U->>F: nhập từ khóa
    F->>VC: phát giá trị
    VC->>S: dispatch filtersChanged
    S->>SEL: state mới
    SEL->>F: form.patchValue(filters)
    F->>VC: phát tiếp valueChanges
    Note over F,SEL: Có thể lặp hoặc gây side effect thừa
~~~

Một số selector hoặc reducer có equality guard nên vòng lặp có thể **dừng sau một vài lượt**; nhưng vẫn có request/action dư thừa. Nếu mỗi lượt tạo object mới và subscriber cứ ghi lại không điều kiện, nó có thể thành vòng lặp phản hồi thực sự. Việc “không bị stack overflow trong thử nghiệm nhỏ” không chứng minh kiến trúc đã đúng.

### Bản vá tối thiểu: silent patch có kiểm tra

~~~typescript
// Khi nhận external state:
store.select(selectFilters).pipe(
  takeUntilDestroyed(destroyRef)
).subscribe(filters => {
  form.patchValue(filters, { emitEvent: false });
});
~~~

Trong snippet trên, `store`, `selectFilters`, `form` và `destroyRef` là các dependency của component đã được khai báo trong ứng dụng. Việc patch **không phát `form.valueChanges` cho thao tác đó**, nên không echo ngược lên cùng subscription outgoing.

Tuy nhiên, đây mới là **một phần** của giải pháp: còn cần chuẩn hóa dữ liệu, tránh patch không cần thiết, xử lý thay đổi ngoài tới trong lúc đang debounce user input, cleanup và quyền ưu tiên giữa hai nguồn.

## 8. Thiết kế hai chiều không có nghĩa hai nguồn sự thật

Ở một feature lớn, UI có thể vừa nhận state từ URL/NgRx vừa phát intent người dùng. Ta cần xác định:

- **Nguồn sự thật:** chẳng hạn facade/Store giữ bộ lọc đã áp dụng.
- **Bản đang chỉnh sửa:** FormGroup tạm thời phản ánh input hiện trên màn hình.
- **Hướng đi vào:** external state → form patch **im lặng**; không biến restore thành edit.
- **Hướng đi ra:** user changes → debounce/validate/normalize → gửi **intent** tới facade.
- **Quy tắc xung đột:** external state tới khi user input đang chờ debounce thì **external ưu tiên**, hoặc cần chiến lược merge theo field nếu nghiệp vụ yêu cầu giữ draft.

~~~mermaid
flowchart LR
    URL["Router / Server / NgRx"]
    STORE["Canonical filter state"]
    PATCH["FormGroup.patchValue(..., emitEvent:false)"]
    FORM["Reactive Form (draft UI)"]
    EDITS["valueChanges (user edits)"]
    RX["debounce / validation / cancel stale"]
    URL --> STORE
    STORE --> PATCH
    PATCH --> FORM
    FORM --> EDITS
    EDITS --> RX
    RX --> STORE
    PATCH -. "không echo qua valueChanges" .-> RX
~~~

**Không nên dựa hoàn toàn vào một boolean `isPatching`** để ngăn vòng lặp nếu dữ liệu phát sinh bất đồng bộ. Một cờ tạm quanh `patchValue` chỉ bảo vệ một khoảng đồng bộ; request cũ, timer hoặc Effect khác vẫn có thể hoàn tất muộn. Thiết kế event riêng, policy rõ về quyền ghi và cleanup sẽ dễ kiểm thử hơn.

## 9. Ví dụ xuyên suốt: bộ lọc khóa học có state bên ngoài

Ta xây một component **standalone, OnPush** với ba field:

- `query` — từ khóa người dùng nhập.
- `includeArchived` — có đưa khóa đã lưu trữ vào danh sách không.
- `sort` — `'recent'` hoặc `'title'`.

Giả định một feature facade giữ **bộ lọc đã áp dụng**, còn form là **bản đang được chỉnh sửa**. Component cần phản ứng với:

1. Người dùng gõ nhanh: **chỉ commit bản cuối** sau 250 ms.
2. Facade nhận state từ URL hoặc một tác vụ ngoài: cập nhật form bằng `patchValue(..., {emitEvent:false})`.
3. External state tới khi người dùng **chưa hết debounce**: external có quyền ưu tiên, hủy commit user đang chờ; không để input stale ghi đè source mới.
4. Người dùng nhấn **Đặt lại**: form phải trở về giá trị mặc định, pristine/untouched; facade phải nhận intent reset ngay, không chờ debounce.
5. Component bị hủy: mọi subscription và timer đang chờ được dọn.

**Policy ưu tiên trong bài này: external wins**. Đây là quyết định minh họa có chủ ý; ứng dụng soạn thảo dài có thể cần merge theo field hoặc hỏi người dùng trước khi bỏ thay đổi chưa lưu.

### Định nghĩa model chung và so sánh theo ngữ nghĩa

~~~typescript
// catalog-filters.model.ts
export type SortMode = 'recent' | 'title';

export interface CatalogFilters {
  readonly query: string;
  readonly includeArchived: boolean;
  readonly sort: SortMode;
}

export const DEFAULT_FILTERS: Readonly<CatalogFilters> = {
  query: '',
  includeArchived: false,
  sort: 'recent'
};

export function sameFilters(
  a: Readonly<CatalogFilters>,
  b: Readonly<CatalogFilters>
): boolean {
  return (
    a.query === b.query &&
    a.includeArchived === b.includeArchived &&
    a.sort === b.sort
  );
}
~~~

So sánh này không cần thư viện deep equality. Khi dữ liệu gồm vài primitive có ý nghĩa rõ, một hàm so sánh theo domain vừa dễ hiểu vừa ít chi phí. Không dùng `JSON.stringify(a) === JSON.stringify(b)` cho mọi state chỉ vì ngắn: thứ tự property, cấu trúc lồng, kiểu dữ liệu và chi phí serialize có thể gây vấn đề.

### Facade: một nguồn state đã áp dụng

~~~typescript
// catalog-filters.facade.ts
import { Injectable, signal } from '@angular/core';
import { BehaviorSubject } from 'rxjs';
import {
  CatalogFilters, DEFAULT_FILTERS, sameFilters
} from './catalog-filters.model';

@Injectable()
export class CatalogFiltersFacade {
  private readonly currentSubject =
    new BehaviorSubject<CatalogFilters>({ ...DEFAULT_FILTERS });

  readonly filters$ = this.currentSubject.asObservable();
  readonly formCommitCount = signal(0); // Phục vụ quan sát/test ví dụ.

  get snapshot(): CatalogFilters {
    return this.currentSubject.value;
  }

  // Được gọi từ Router/Store/server (external).
  replaceExternal(filters: Readonly<CatalogFilters>): void {
    // Vẫn phát ngay cả khi các field giống hệt: một sự kiện
    // external explicit sẽ vô hiệu hóa user debounce đang chờ.
    this.currentSubject.next({ ...filters });
  }

  // Chỉ commit kết quả user edit nếu khác state đã áp dụng.
  commitFromForm(filters: Readonly<CatalogFilters>): void {
    if (sameFilters(this.currentSubject.value, filters)) return;
    this.formCommitCount.update(value => value + 1);
    this.currentSubject.next({ ...filters });
  }

  // Reset là một lệnh người dùng rõ ràng, không chỉ patch im lặng.
  resetFromUser(): void {
    this.formCommitCount.update(value => value + 1);
    this.currentSubject.next({ ...DEFAULT_FILTERS });
  }
}
~~~

`BehaviorSubject` ở ví dụ này giữ state mới nhất và phát đồng bộ cho subscriber mới; do đó `toSignal(..., { requireSync:true })` có thể được dùng hợp lệ. Nếu ứng dụng đã dùng NgRx Store, facade có thể thay bằng selector/action; không nhất thiết tạo một `BehaviorSubject` khác để sao chép Store.

**Vì sao `replaceExternal` vẫn phát cùng giá trị?** Nó đại diện một **ý định thay nguồn** rõ ràng, dùng để hủy user edit đang chờ. Nếu chỉ dedupe theo giá trị state ở mọi nơi, một external navigation “về lại URL canonical hiện hành” có thể không phát event, và một user debounce chưa commit vẫn có thể ghi đè trạng thái ấy. Một ứng dụng cần phân biệt đầy đủ có thể thiết kế event `{source, version, filters}`, thay vì lấy mọi cập nhật từ một Observable snapshot.

### Component OnPush với đồng bộ hai chiều có kiểm soát

~~~typescript
// catalog-filters.component.ts
import {
  ChangeDetectionStrategy, Component, DestroyRef, inject
} from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import {
  toSignal, takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import { EMPTY, map, merge, switchMap, timer } from 'rxjs';
import {
  CatalogFilters, DEFAULT_FILTERS, SortMode, sameFilters
} from './catalog-filters.model';
import { CatalogFiltersFacade } from './catalog-filters.facade';

type FilterEvent =
  | { kind: 'external'; filters: CatalogFilters }
  | { kind: 'user'; filters: CatalogFilters };

@Component({
  selector: 'app-catalog-filters',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [CatalogFiltersFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form">
      <label for="catalog-query">Tìm khóa học</label>
      <input id="catalog-query" formControlName="query" />

      <label>
        <input type="checkbox" formControlName="includeArchived" />
        Hiện khóa đã lưu trữ
      </label>

      <label for="catalog-sort">Sắp xếp</label>
      <select id="catalog-sort" formControlName="sort">
        <option value="recent">Mới nhất</option>
        <option value="title">Tên khóa học</option>
      </select>
    </form>

    <button type="button" (click)="resetToDefaults()">
      Đặt lại bộ lọc
    </button>

    <p>Giá trị đã áp dụng: {{ applied().query || '(trống)' }}</p>
    <p>Chế độ: {{ applied().sort }}</p>
    <p>Số lần commit từ form: {{ facade.formCommitCount() }}</p>
  `
})
export class CatalogFiltersComponent {
  readonly facade = inject(CatalogFiltersFacade);
  private readonly destroyRef = inject(DestroyRef);

  readonly form = new FormGroup({
    query: new FormControl('', { nonNullable: true }),
    includeArchived: new FormControl(false, { nonNullable: true }),
    sort: new FormControl<SortMode>('recent', {
      nonNullable: true
    })
  });

  // BehaviorSubject phát đồng bộ nên requireSync là hợp lệ.
  readonly applied = toSignal(this.facade.filters$, {
    requireSync: true
  });

  constructor() {
    const external$ = this.facade.filters$.pipe(
      map((filters): FilterEvent => ({
        kind: 'external', filters
      }))
    );

    const user$ = this.form.valueChanges.pipe(
      map((): FilterEvent => ({
        kind: 'user',
        filters: this.form.getRawValue()
      }))
    );

    merge(external$, user$).pipe(
      switchMap(event => {
        if (event.kind === 'external') {
          const current = this.form.getRawValue();
          if (!sameFilters(current, event.filters)) {
            this.form.patchValue(event.filters, {
              emitEvent: false,
              onlySelf: false
            });
          }
          // Event external mới hủy mọi timer của user cũ.
          return EMPTY;
        }

        // Chỉ user edit mới đi qua timer debounce 250 ms.
        return timer(250).pipe(map(() => event.filters));
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(filters => {
      this.facade.commitFromForm(filters);
    });
  }

  resetToDefaults(): void {
    // Event reset explicit từ user sẽ hủy timer đang chờ.
    this.facade.resetFromUser();

    // Reset cả giá trị và touched/dirty mà không tạo edit event.
    this.form.reset({ ...DEFAULT_FILTERS }, {
      emitEvent: false,
      onlySelf: false
    });
  }
}
~~~

**Diễn giải theo từng hướng:**

1. Facade phát `filters$` (ban đầu phát snapshot từ `BehaviorSubject`). `external$` đưa giá trị vào form bằng `patchValue(..., emitEvent:false)`.
2. Người dùng thao tác input: Reactive Forms phát `valueChanges`. `user$` chụp `getRawValue()` ngay ở thời điểm event.
3. `switchMap` tạo timer 250 ms cho user event, thay thế timer của lần nhập trước nếu user tiếp tục gõ.
4. Nếu external event đến trong lúc timer còn sống, `switchMap` đóng timer và patch form theo external; **không có commit stale** vào facade.
5. Nếu 250 ms trôi qua mà không có event mới, `commitFromForm` cập nhật state đã áp dụng. Facade phát snapshot mới; nhánh external nhận lại nhưng patch im lặng, tránh tạo echo.
6. `resetToDefaults` là lệnh explicit: facade cập nhật ngay, timer cũ bị hủy, còn `form.reset(..., emitEvent:false)` đưa các cờ tương tác về trạng thái mới.
7. Khi component bị hủy, `takeUntilDestroyed` đóng chain và timer; `toSignal` cũng dọn bridge. State của facade tồn tại theo **component provider scope** ví dụ này, không phải root; nếu muốn sống qua route, chuyển provider lên feature owner.

### Đồ thị không có vòng lặp phản hồi

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant F as FormGroup
    participant RX as RxJS merge/switchMap
    participant S as Facade canonical state
    U->>F: nhập "rxjs"
    F->>RX: user event (snapshot)
    Note over RX: chờ 250 ms
    RX->>S: commitFromForm(...)
    S->>RX: external event
    RX->>F: patchValue(... emitEvent:false)
    Note over F,RX: Không có event user mới từ patch
~~~

### Tại sao dùng switchMap cho timer, không chỉ debounceTime?

Nếu chỉ viết:

~~~typescript
form.valueChanges.pipe(
  debounceTime(250)
).subscribe(value => facade.commitFromForm(value));
~~~

thì một external update **không nằm trong luồng form.valueChanges** (vì patch im lặng) sẽ **không tự hủy timer debounce** đã tạo trước đó. Sau 250 ms, bản input user cũ có thể commit và ghi đè external state.

Ví dụ đầy đủ đưa **external event lẫn user event vào cùng `merge(...)` trước `switchMap`**, nên external có quyền hủy việc user đang chờ theo policy đã nêu. Nếu sản phẩm muốn giữ draft của người dùng trước một cập nhật bên ngoài, phải thay chính sách này (chẳng hạn giữ conflict state/version) chứ không âm thầm cho dữ liệu mới nhất theo thời điểm timer thắng.

### Khi bản sao từ nguồn ngoài luôn được coi là “mới”?

Một số ứng dụng muốn **không** patch nếu external payload có version cũ. Khi đó cần kiểm tra `revision`, `requestId` hoặc `updatedAt` **trước khi gọi `replaceExternal`**. `emitEvent:false` không biết dữ liệu nào cũ hay mới; nó chỉ kiểm soát notification của Reactive Forms.

## 10. Có nên dùng reset thay cho patch trong external subscription?

Điều này tùy nghiệp vụ:

| Tình huống | Đề xuất | Vì sao |
| --- | --- | --- |
| Server trả thêm một số field không ảnh hưởng form còn lại | `patchValue(partial, {emitEvent:false})` | Giữ các field không được cập nhật |
| Đổi sang **một bản ghi khác** và muốn form trở về chưa chỉnh sửa | `reset(fullSnapshot, {emitEvent:false})` | Đặt lại touched/dirty và đầy đủ giá trị |
| URL đổi bộ lọc nhưng người dùng đang nhập field khác cần giữ | Reconcile theo field với conflict policy | Patch/Reset toàn form có thể xóa draft |
| Bấm nút “Xóa bộ lọc” | `reset(defaults, {emitEvent:false})` + **event reset explicit** | Có command nghiệp vụ nhưng không phát edit event dư |
| Khôi phục bản nháp đã lưu khi mở màn hình | Thường `reset(validatedDraft, {emitEvent:false})` | Khôi phục mà không coi là thao tác gõ mới |
| Chỉ cập nhật ô hiển thị metadata không cho người dùng sửa | `patchValue` control liên quan, hoặc hiển thị trực tiếp state ngoài | Tránh tạo writable state dư thừa |

**Điểm khác biệt lớn:** `patchValue` không tự đánh dấu form là pristine/untouched sau một bản ghi mới. Nếu component đang mở Course A, người dùng sửa title rồi chuyển sang Course B, chỉ patch title có thể giữ cờ `dirty` của A trong form của B. Nếu yêu cầu “mỗi bản ghi mới bắt đầu sạch”, dùng `reset` với snapshot hợp lệ hoặc chủ động đánh dấu cờ phù hợp.

## 11. Ranh giới của reset: không phải mọi lần restore đều được xóa dirty

Giả sử người dùng đang viết một đoạn mô tả dài, và dữ liệu từ server tới muộn:

~~~text
t0: form tải bản ghi A, hiển thị skeleton.
t1: người dùng có quyền nhập và bắt đầu gõ: "Nội dung mới".
t2: GET A trả về dữ liệu cũ: "Nội dung cũ".
t3: code gọi form.reset(serverData, {emitEvent:false}).
t4: nội dung người dùng vừa gõ bị ghi đè không phát cảnh báo.
~~~

`emitEvent:false` **không bảo vệ dữ liệu người dùng trước ghi đè**. Nó chỉ làm việc ghi đè diễn ra im lặng hơn.

Những chính sách an toàn có thể chọn:

- **Khóa input khi đang tải bản ghi gốc**, chỉ cho chỉnh sửa sau khi restore hoàn tất.
- **Kiểm tra `form.pristine`** trước khi apply server snapshot: nếu người dùng đã sửa, không tự động ghi đè.
- **Gắn requestId/record ID/version**, chỉ apply khi response thuộc đúng entity hiện hành và không thua revision mới hơn.
- **Tạo conflict UI** khi phải hợp nhất thay đổi từ nhiều nơi; không tự quyết định một bản ghi đè bản khác.

~~~typescript
// Minh họa gate khi nhận response từ API:
function applyServerSnapshot(
  recordId: string,
  response: { id: string; title: string }
): void {
  if (response.id !== recordId) return;
  if (form.dirty) {
    // Giữ draft và đề nghị người dùng giải quyết xung đột.
    return;
  }
  form.reset({ title: response.title }, { emitEvent: false });
}
~~~

Trong snippet này, `form` là form đã được khai báo và `recordId` phải phản ánh **identity hiện hành**, không phải một tham số đóng băng khi request cũ bắt đầu. Với UI mà form có thể bị user sửa bằng code nhưng không đặt dirty, cần **generation/revision** thay vì chỉ dựa vào dirty flag.

## 12. Gán cùng giá trị không bảo đảm không phát notification

Reactive Forms không hứa hẹn rằng `control.setValue(x)` tự bỏ qua một giá trị giống `control.value`.

~~~typescript
import { FormControl } from '@angular/forms';
import { distinctUntilChanged } from 'rxjs';

const query = new FormControl('rxjs', { nonNullable: true });
const raw: string[] = [];
const distinct: string[] = [];

query.valueChanges.subscribe(value => raw.push(value));
query.valueChanges.pipe(
  distinctUntilChanged()
).subscribe(value => distinct.push(value));

query.setValue('rxjs');
query.setValue('rxjs');
query.setValue('ngrx');

console.log(raw);      // ['rxjs', 'rxjs', 'ngrx']
console.log(distinct); // ['rxjs', 'ngrx']
~~~

`distinctUntilChanged` mặc định so sánh các emission **liên tiếp của cùng subscription** theo equality phù hợp với giá trị primitive. Với object/group, mỗi lần `form.valueChanges` có thể tạo object mới, nên so sánh tham chiếu mặc định thường không đủ để loại thay đổi tương đương. Dùng `distinctUntilChanged((a,b)=>sameFilters(a,b))` nếu dữ liệu đúng kiểu và bộ lọc có ngữ nghĩa rõ.

**Dedupe không phải giải pháp thay thế cho `emitEvent:false`.** Nếu patch đến từ Store được phát như một edit, toán tử distinct chỉ có thể chặn khi giá trị giống hệt; nếu state ngoài khác form, nó vẫn bị dispatch ngược như một hành động người dùng. Chặn echo tại **điểm restore**, rồi mới dedupe cho luồng user events.

## 13. Thứ tự phát event của FormControl con và FormGroup cha

Khi một child FormControl đổi giá trị, `child.valueChanges` có thể phát **trước khi FormGroup cha đã tổng hợp lại `parent.value`**. Đọc giá trị cha ngay trong callback của child có thể thấy snapshot cũ.

~~~typescript
import { FormControl, FormGroup } from '@angular/forms';

const form = new FormGroup({
  query: new FormControl('ban đầu', { nonNullable: true }),
  sort: new FormControl('recent', { nonNullable: true })
});

const seenAtChild: string[] = [];
const seenAtParent: string[] = [];

form.controls.query.valueChanges.subscribe(() => {
  seenAtChild.push(form.value.query ?? '');
});

form.valueChanges.subscribe(value => {
  seenAtParent.push(value.query ?? '');
});

form.controls.query.setValue('RxJS');

console.log(seenAtChild);  // ['ban đầu'] ở đường cập nhật thông thường.
console.log(seenAtParent); // ['RxJS']
console.log(form.value.query); // 'RxJS' sau khi toàn bộ cập nhật kết thúc.
~~~

Để phối hợp **toàn bộ form**, subscribe vào `form.valueChanges` thay vì đọc parent từ child callback. Khi chỉ cần biết một child cụ thể, dùng ngay giá trị callback của `child.valueChanges`; đừng bắt buộc parent snapshot đã cập nhật trong cùng thời điểm.

Angular còn có Observable `events` cho những thay đổi của control như value, status, touched/pristine. Trình tự notification và loại event cụ thể cần đọc theo hợp đồng API phiên bản Angular đang dùng; **`emitEvent:false` cũng tác động tới các notification này**. Không dựa vào việc đọc parent value từ một value event của child để đồng bộ toàn bộ form.

### Hệ quả với code gọi patch nhiều child

~~~typescript
// Cách thường rõ hơn khi khôi phục một snapshot:
form.patchValue({
  query: 'Angular',
  sort: 'title'
}, { emitEvent: false, onlySelf: false });
~~~

Thay vì gọi `query.setValue` rồi `sort.setValue` với event mặc định, tạo ra nhiều snapshot trung gian mà subscription có thể hiểu nhầm là nhiều ý định search độc lập.

## 14. updateOn: blur/submit không phải tùy chọn hủy notification khi patch

Angular Reactive Forms cho phép quyết định khi nào **giá trị từ tương tác UI** được cập nhật/validate, chẳng hạn `updateOn:'change'` (thường mặc định), `'blur'` hoặc `'submit'`.

~~~typescript
import { FormControl } from '@angular/forms';

const keyword = new FormControl('', {
  nonNullable: true,
  updateOn: 'blur'
});

keyword.valueChanges.subscribe(value => {
  console.log('Giá trị đã commit qua control:', value);
});
~~~

Với `updateOn:'blur'`, thay đổi từ **ControlValueAccessor của input** thường được commit khi input blur, không phải mỗi lần gõ. Nhưng **gọi `keyword.setValue('RxJS')` từ code vẫn cập nhật control trực tiếp** và có thể phát `valueChanges` mặc định. `updateOn` không thay `emitEvent:false` cho việc restore bằng code.

| Trường hợp | Thời điểm update / notification đáng chú ý |
| --- | --- |
| Người dùng gõ vào control `updateOn:'change'` | Theo thay đổi từ view |
| Người dùng gõ vào control `updateOn:'blur'` | Khi blur phù hợp |
| Người dùng thao tác form `updateOn:'submit'` | Khi submit phù hợp |
| Code gọi `setValue(..., {emitEvent:true})` | Cập nhật programmatic trực tiếp |
| Code gọi `patchValue(..., {emitEvent:false})` | Giá trị cập nhật, Observable notification của lần patch bị tắt |

Nếu ứng dụng cần **tìm kiếm tức thời khi nhập**, `updateOn:'blur'` có thể không đáp ứng UX. Nếu muốn giảm HTTP mà vẫn hiển thị input mới nhất, dùng event stream và `debounceTime`/`switchMap` theo yêu cầu. Ngược lại, với form nhập liệu dài cần validate khi rời trường, `updateOn:'blur'` có thể phù hợp.

## 15. Validation và async validator vẫn có vòng đời riêng

`emitEvent:false` không được dùng như một cách “tạm dừng validation”. Khi giá trị thay đổi, Angular vẫn tính validity theo các validator được đăng ký. Async validator có thể chạy và hoàn tất ở một thời điểm khác.

~~~typescript
import { FormControl, Validators } from '@angular/forms';

const title = new FormControl('', {
  nonNullable: true,
  validators: [
    Validators.required,
    Validators.minLength(3)
  ]
});

const emittedStatus: string[] = [];
title.statusChanges.subscribe(status =>
  emittedStatus.push(status)
);

title.patchValue('Rx', { emitEvent: false });

console.log(title.value);       // 'Rx'
console.log(title.invalid);     // true: minLength(3)
console.log(emittedStatus);     // []: không phát notification cho patch.
~~~

### Async validator: không tự gọi API hai lần

Một form kiểm tra trùng tên khóa học có thể có:

- Validator đồng bộ: required, minLength.
- Async validator: hỏi backend tên đã tồn tại chưa.
- Luồng tìm kiếm/autocomplete: gợi ý tên khóa học khi người dùng gõ.

Đây là **hai yêu cầu nghiệp vụ khác nhau**. Nếu cùng một API được gọi cả từ async validator và từ `valueChanges.subscribe(http)` mà không thiết kế chia sẻ, dễ tạo request trùng. Hãy quyết định ai sở hữu từng tác vụ, có debounce/cache phù hợp hay không, và liệu việc restore form có nên kiểm tra server.

**Quan trọng:** `patchValue({..}, {emitEvent:false})` có thể **vẫn kích hoạt async validation**, dù các notification `statusChanges` có thể bị chặn. Nếu không muốn truy vấn validation trước khi dữ liệu được khôi phục, cần chính sách khác như gắn async validator sau hydration, dùng `updateOn` phù hợp hoặc vô hiệu hóa đúng phần validation cho giai đoạn đang khởi tạo. Không coi `emitEvent:false` là cơ chế tắt request của validator.

### Disabled controls và event mặc định

`disable()` và `enable()` cũng có thể phát `valueChanges`/`statusChanges` theo mặc định, dù giá trị văn bản của control không đổi. Khi code quản lý quyền chỉnh sửa:

~~~typescript
const control = new FormControl('Mã khóa học', {
  nonNullable: true
});

const emitted: string[] = [];
control.valueChanges.subscribe(value => emitted.push(value));

control.disable({ emitEvent: false });
control.enable({ emitEvent: false });

console.log(emitted); // []
~~~

Ở form tổng thể, disable/enable còn làm thay đổi những field được tính vào `form.value` và validity. Không ghi nhận mọi emission `valueChanges` thành “người dùng đã sửa text” vì trạng thái disabled cũng có thể tạo notification.

## 16. Signals interop: silent patch sẽ không phát cho toSignal(valueChanges)

Một lỗi ít được chú ý khi trộn Angular Signals và Reactive Forms là tạo một Signal từ `form.valueChanges` rồi giả định nó luôn đồng bộ với `form.getRawValue()`.

~~~typescript
import { toSignal } from '@angular/core/rxjs-interop';
import { startWith } from 'rxjs';

// Trong injection context hợp lệ:
const formValueSignal = toSignal(
  form.valueChanges.pipe(
    startWith(form.getRawValue())
  ),
  { requireSync: true }
);

form.patchValue({ query: 'Từ URL' }, {
  emitEvent: false
});

console.log(form.getRawValue().query); // 'Từ URL'
// formValueSignal() có thể vẫn giữ snapshot trước đó:
// vì valueChanges KHÔNG phát trong lần patch im lặng.
~~~

**Đây là hệ quả đúng theo hợp đồng.** `toSignal` không đọc thẳng internal state của `FormGroup`; nó cập nhật theo emission của Observable được truyền vào. Khi `emitEvent:false`, Observable không có emission tương ứng để bridge.

### Cách tránh mất đồng bộ

1. Nếu **Store/facade là nguồn sự thật** cho trạng thái hiển thị đã áp dụng, hãy đưa **Store selector/`filters$` thành Signal**, không dùng `form.valueChanges` làm nguồn cho dữ liệu canonical. Ví dụ `applied = toSignal(facade.filters$, {requireSync:true})` ở mục 9.
2. Nếu thực sự cần **Signal snapshot của draft form**, tạo một API cập nhật duy nhất cho cả user lẫn programmatic writes. API này gọi `patchValue(..., emitEvent:false)` rồi **cập nhật snapshot Signal một cách tường minh**; test mọi đường ghi.
3. Hoặc không mirror form thành Signal: đọc `form.controls.x.value` khi xử lý event, để Reactive Forms làm chủ form state; dùng `AsyncPipe`/Signals cho dữ liệu khác.

Ví dụ một boundary cập nhật có chủ đích:

~~~typescript
import { signal } from '@angular/core';
import { FormControl, FormGroup } from '@angular/forms';

const filterForm = new FormGroup({
  query: new FormControl('', { nonNullable: true })
});
const filterSnapshot = signal(filterForm.getRawValue());

function restoreQuery(query: string): void {
  filterForm.patchValue({ query }, { emitEvent: false });
  filterSnapshot.set(filterForm.getRawValue());
}

function onUserQueryChange(query: string): void {
  filterForm.controls.query.setValue(query, { emitEvent: false });
  filterSnapshot.set(filterForm.getRawValue());
}
~~~

Ví dụ trên **không** gắn form input qua `formControlName` và các user event tự động; nó minh họa một adapter có **hai writer đều đi qua cùng API**, thay vì một subscription `valueChanges` đứng riêng mà quên trường hợp silent patch. Nếu dùng Reactive Forms template trực tiếp, phải bảo đảm thay đổi từ ControlValueAccessor cũng cập nhật snapshot (qua event đã nối hoặc valueChanges) và không tạo vòng lặp hai chiều.

### NgRx: tránh sao chép Store vô điều kiện

~~~typescript
// Trong component có Store đã inject, cùng form và destroyRef:
store.select(selectCatalogFilters).pipe(
  takeUntilDestroyed(destroyRef)
).subscribe(filters => {
  form.patchValue(filters, {
    emitEvent: false,
    onlySelf: false
  });
});

form.valueChanges.pipe(
  debounceTime(250),
  takeUntilDestroyed(destroyRef)
).subscribe(() => {
  store.dispatch(catalogFiltersEdited({
    filters: form.getRawValue()
  }));
});
~~~

Đây là **mẫu nền tảng về phân hướng**, không phải giải pháp đầy đủ cho xung đột debounce: nếu selector phát external state lúc user event đang chờ, pipeline `debounceTime` phải được hủy hoặc có request/version guard như mục 9. Quan trọng hơn, reducer cần validate payload và không tạo state mới vô hạn khi không có khác biệt nghiệp vụ. Đừng dùng một `effect` chỉ để đọc Store rồi `form.patchValue` mặc định emit event, khiến State → Form → Action → State lặp lại.

## 17. URL và server restore: một lần patch không được biến thành navigation mới

Một màn hình dùng query params để giữ bộ lọc:

~~~text
/courses?q=rxjs&sort=title
~~~

Khi Angular Router phát `queryParamMap`, component khôi phục form:

~~~typescript
import { ActivatedRoute, Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Đặt trong component có route/router/destroyRef/form:
route.queryParamMap.pipe(
  takeUntilDestroyed(destroyRef)
).subscribe(params => {
  const query = (params.get('q') ?? '').slice(0, 100);
  const sort = params.get('sort') === 'title' ? 'title' : 'recent';
  form.patchValue(
    { query, sort },
    { emitEvent: false, onlySelf: false }
  );
});
~~~

Nếu không dùng `emitEvent:false`, một subscription `form.valueChanges` có thể gọi `router.navigate` ngay vì **đang đọc URL**, từ đó URL phát lại, rồi form lại patch. Khi xử lý URL như nguồn canonical, mọi hành động ghi URL mới cần đi từ **user intent**, không từ việc render/restore cùng URL đó.

**Kiểm tra ngay cả khi emitEvent false:** nếu có một timer debounce từ user input trước đó, nó vẫn có thể hoàn tất sau URL restore và ghi lại URL cũ. Hãy dùng cùng event-stream để external navigation hủy pending user edit như mục 9, hoặc áp dụng revision/dirty gate rõ ràng.

### Khôi phục form từ API có Identity

~~~typescript
interface CourseDraft {
  readonly id: number;
  readonly title: string;
  readonly summary: string;
}

// Trong một handler có currentId, form và quyền ghi hợp lệ:
function restoreDraft(
  response: CourseDraft,
  currentId: number,
  form: FormGroup<{
    title: FormControl<string>;
    summary: FormControl<string>;
  }>
): void {
  if (response.id !== currentId) return;
  if (form.dirty) return; // Policy minh họa: giữ nội dung user sửa.

  form.reset({
    title: response.title,
    summary: response.summary
  }, { emitEvent: false });
}
~~~

**Quan trọng:** `response.id === currentId` bảo vệ identity nhưng không đủ cho **A → B → A** nếu request A cũ hoàn tất sau request A mới. Với nhiều request cùng ID hoặc dữ liệu có version, cần thêm `requestId`/`revision` tại điểm commit. `switchMap` có thể unsubscribe HTTP cũ; với SDK Promise không abort, guard vẫn cần thiết.

## 18. FormArray: restore từ server không nên làm phát hàng chục event

Giả sử bài học có danh sách tag động. Khi server trả 30 tag, nếu code lần lượt gọi `tags.clear()` rồi `tags.push(...)` với mặc định emit event, downstream có thể nhận nhiều snapshot trung gian — gây revalidate, autosave hoặc request lặp.

~~~typescript
import { FormArray, FormControl } from '@angular/forms';

const tags = new FormArray<FormControl<string>>([]);

function restoreTags(values: readonly string[]): void {
  tags.clear({ emitEvent: false });
  for (const value of values) {
    tags.push(
      new FormControl(value, { nonNullable: true }),
      { emitEvent: false }
    );
  }
  tags.updateValueAndValidity({ emitEvent: false });
}
~~~

Với một nested form, sau khi cấu trúc mảng con thay đổi, hãy kiểm tra propagation tới FormGroup cha và gọi `updateValueAndValidity` ở ancestor phù hợp nếu đã dùng `onlySelf` hoặc chỉnh theo batch. Không tự sinh một “submit” chỉ vì restore xong; nếu cần chạy search/validate nghiệp vụ sau khi restore, phát **một command tường minh** với snapshot cuối cùng.

**Một cảnh báo khác:** `FormArray.patchValue([...])` không làm số control dài ra/ngắn lại để khớp server array. Để tái cấu trúc, dùng API structural hoặc tạo FormArray mới có lifecycle thích hợp.

## 19. Kiểm thử đơn vị: patchValue có hoặc không phát event

Các test dưới đây dùng Jasmine và Reactive Forms thuần; không cần TestBed khi chỉ kiểm tra logic của control.

~~~typescript
import { FormControl, FormGroup, Validators } from '@angular/forms';

describe('emitEvent trên Reactive Forms', () => {
  it('patchValue silent vẫn thay value và validity', () => {
    const control = new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(3)]
    });
    const values: string[] = [];
    const statuses: string[] = [];
    control.valueChanges.subscribe(value => values.push(value));
    control.statusChanges.subscribe(status => statuses.push(status));

    control.patchValue('Rx', { emitEvent: false });
    expect(control.value).toBe('Rx');
    expect(control.invalid).toBeTrue();
    expect(values).toEqual([]);
    expect(statuses).toEqual([]);

    control.patchValue('RxJS');
    expect(control.valid).toBeTrue();
    expect(values).toEqual(['RxJS']);
    expect(statuses).toContain('VALID');
  });

  it('setValue và patchValue phát mặc định kể cả khi value giống cũ', () => {
    const control = new FormControl('A', { nonNullable: true });
    const values: string[] = [];
    control.valueChanges.subscribe(value => values.push(value));

    control.setValue('A');
    control.patchValue('A');
    control.setValue('B', { emitEvent: false });
    expect(control.value).toBe('B');
    expect(values).toEqual(['A', 'A']);
  });

  it('patchValue partial giữ nguyên field không được truyền', () => {
    const form = new FormGroup({
      query: new FormControl('', { nonNullable: true }),
      sort: new FormControl('recent', { nonNullable: true })
    });
    const snapshots: unknown[] = [];
    form.valueChanges.subscribe(value => snapshots.push(value));

    form.patchValue({ query: 'RxJS' }, { emitEvent: false });
    expect(form.getRawValue()).toEqual({
      query: 'RxJS', sort: 'recent'
    });
    expect(snapshots).toEqual([]);

    form.patchValue({ sort: 'title' });
    expect(form.getRawValue()).toEqual({
      query: 'RxJS', sort: 'title'
    });
    expect(snapshots.length).toBe(1);
  });
});
~~~

Ở test đầu, `statusChanges` không phát cho lần silent patch dù `invalid` đã là true. Điều đó minh họa vì sao **không được dùng “không có statusChanges” để kết luận validator chưa chạy**.

## 20. Kiểm thử reset: pristine, touched, default và disabled

~~~typescript
import { FormControl, FormGroup } from '@angular/forms';

describe('reset form', () => {
  it('reset nonNullable về default và không phát event khi silent', () => {
    const form = new FormGroup({
      query: new FormControl('Ban đầu', { nonNullable: true }),
      includeArchived: new FormControl(false, { nonNullable: true })
    });
    const events: unknown[] = [];
    form.valueChanges.subscribe(value => events.push(value));

    form.controls.query.setValue('Đã sửa');
    form.controls.query.markAsDirty();
    form.controls.query.markAsTouched();
    form.markAsDirty();
    form.markAsTouched();
    events.length = 0; // Xóa log, không xóa state.

    form.reset(undefined, { emitEvent: false });
    expect(form.getRawValue()).toEqual({
      query: 'Ban đầu', includeArchived: false
    });
    expect(form.pristine).toBeTrue();
    expect(form.untouched).toBeTrue();
    expect(form.controls.query.pristine).toBeTrue();
    expect(form.controls.query.untouched).toBeTrue();
    expect(events).toEqual([]);
  });

  it('nullable reset về null còn nonNullable giữ initial value', () => {
    const nullable = new FormControl('x');
    const nonNullable = new FormControl('x', {
      nonNullable: true
    });

    nullable.reset();
    nonNullable.reset();
    expect(nullable.value).toBeNull();
    expect(nonNullable.value).toBe('x');
  });

  it('FormControlState có thể khôi phục disabled mà không phát event', () => {
    const form = new FormGroup({
      title: new FormControl('A', { nonNullable: true }),
      identifier: new FormControl('C-1', { nonNullable: true })
    });
    const values: unknown[] = [];
    form.valueChanges.subscribe(value => values.push(value));

    form.reset({
      title: 'B',
      identifier: { value: 'C-2', disabled: true }
    }, { emitEvent: false });

    expect(form.controls.identifier.disabled).toBeTrue();
    expect(form.value).toEqual({ title: 'B' });
    expect(form.getRawValue()).toEqual({
      title: 'B', identifier: 'C-2'
    });
    expect(values).toEqual([]);
  });
});
~~~

Test chú ý cả **giá trị đã reset**, **trạng thái tương tác** và **event bị chặn**. Nếu chỉ assert `form.value`, có thể bỏ sót bug form giữ `dirty` cũ hoặc control disabled không đúng.

## 21. Kiểm thử onlySelf và thứ tự parent–child

~~~typescript
import { FormControl, FormGroup } from '@angular/forms';

describe('propagation trong control tree', () => {
  it('onlySelf giới hạn cập nhật ancestor tới khi chủ động đồng bộ', () => {
    const form = new FormGroup({
      query: new FormControl('', { nonNullable: true }),
      page: new FormControl(1, { nonNullable: true })
    });

    form.controls.query.setValue('angular', {
      onlySelf: true,
      emitEvent: false
    });

    expect(form.controls.query.value).toBe('angular');
    // form.value là snapshot tổng hợp chưa được tính lại.
    expect(form.value.query).toBe('');

    form.updateValueAndValidity({ emitEvent: false });
    expect(form.value.query).toBe('angular');
  });

  it('nghe FormGroup để nhận snapshot tổng hợp ổn định', () => {
    const form = new FormGroup({
      query: new FormControl('trước', { nonNullable: true }),
      sort: new FormControl('recent', { nonNullable: true })
    });
    const parentSnapshots: string[] = [];

    form.valueChanges.subscribe(value => {
      parentSnapshots.push(value.query ?? '');
    });
    form.controls.query.setValue('sau');

    expect(parentSnapshots).toEqual(['sau']);
    expect(form.getRawValue().query).toBe('sau');
  });
});
~~~

Khi chủ động dùng `onlySelf` để batch, test nên xác nhận parent được cập nhật tại đúng điểm. Không dùng nó để “che” lỗi vòng lặp nếu người khác đang cần nghe trạng thái form cha.

## 22. Test tích hợp OnPush: external patch không tạo user commit

Sử dụng component và facade của mục 9; `fakeAsync/tick` điều khiển timer 250 ms, không chờ thời gian thực.

~~~typescript
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CatalogFiltersComponent } from './catalog-filters.component';
import { CatalogFiltersFacade } from './catalog-filters.facade';

describe('CatalogFiltersComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CatalogFiltersComponent]
    });
  });

  it('external state patch form nhưng không phát user edit', fakeAsync(() => {
    const fixture = TestBed.createComponent(CatalogFiltersComponent);
    const component = fixture.componentInstance;
    const facade = fixture.debugElement.injector.get(CatalogFiltersFacade);
    fixture.detectChanges();

    facade.replaceExternal({
      query: 'angular',
      includeArchived: true,
      sort: 'title'
    });

    expect(component.form.getRawValue()).toEqual({
      query: 'angular', includeArchived: true, sort: 'title'
    });
    expect(component.applied().query).toBe('angular');
    tick(300);
    expect(facade.formCommitCount()).toBe(0);

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('angular');
    fixture.destroy();
  }));

  it('chỉ commit edit sau 250 ms và không echo lần nữa', fakeAsync(() => {
    const fixture = TestBed.createComponent(CatalogFiltersComponent);
    const component = fixture.componentInstance;
    const facade = fixture.debugElement.injector.get(CatalogFiltersFacade);
    fixture.detectChanges();

    component.form.controls.query.setValue('an');
    tick(100);
    component.form.controls.query.setValue('angular');

    tick(249);
    expect(facade.snapshot.query).toBe('');
    expect(facade.formCommitCount()).toBe(0);

    tick(1);
    expect(facade.snapshot.query).toBe('angular');
    expect(facade.formCommitCount()).toBe(1);

    tick(500);
    // Facade phát external snapshot nhưng patch silent.
    expect(facade.formCommitCount()).toBe(1);
    fixture.destroy();
  }));

  it('external thắng và hủy user debounce chưa hoàn tất', fakeAsync(() => {
    const fixture = TestBed.createComponent(CatalogFiltersComponent);
    const component = fixture.componentInstance;
    const facade = fixture.debugElement.injector.get(CatalogFiltersFacade);
    fixture.detectChanges();

    component.form.controls.query.setValue('draft chưa áp dụng');
    tick(100);

    facade.replaceExternal({
      query: 'từ URL',
      includeArchived: false,
      sort: 'recent'
    });
    expect(component.form.controls.query.value).toBe('từ URL');

    tick(500);
    expect(facade.snapshot.query).toBe('từ URL');
    expect(facade.formCommitCount()).toBe(0);
    fixture.destroy();
  }));

  it('reset là intent riêng, đưa form về pristine và hủy debounce', fakeAsync(() => {
    const fixture = TestBed.createComponent(CatalogFiltersComponent);
    const component = fixture.componentInstance;
    const facade = fixture.debugElement.injector.get(CatalogFiltersFacade);
    fixture.detectChanges();

    component.form.controls.query.setValue('đang gõ');
    component.form.controls.query.markAsDirty();
    component.form.controls.query.markAsTouched();
    tick(100);

    component.resetToDefaults();
    expect(component.form.getRawValue()).toEqual({
      query: '', includeArchived: false, sort: 'recent'
    });
    expect(component.form.pristine).toBeTrue();
    expect(component.form.untouched).toBeTrue();
    expect(facade.formCommitCount()).toBe(1); // Intent reset.

    tick(500);
    expect(facade.snapshot.query).toBe('');
    expect(facade.formCommitCount()).toBe(1);
    fixture.destroy();
  }));

  it('destroy trước hạn chờ không commit user edit', fakeAsync(() => {
    const fixture = TestBed.createComponent(CatalogFiltersComponent);
    const component = fixture.componentInstance;
    const facade = fixture.debugElement.injector.get(CatalogFiltersFacade);
    fixture.detectChanges();

    component.form.controls.query.setValue('bỏ dở');
    tick(100);
    fixture.destroy();
    tick(500);

    expect(facade.formCommitCount()).toBe(0);
  }));
});
~~~

### Kết quả mong đợi từ test

| Tình huống | Giá trị form | State facade | Số lần commit từ form |
| --- | --- | --- | --- |
| External `replaceExternal('angular')` | Cập nhật thành angular | angular | 0 |
| User gõ nhiều lần trong 250 ms | Hiển thị ký tự mới nhất ngay | Chưa đổi đến hết timer | 1 sau timer |
| External tới giữa timer user | Form theo external | External được giữ | 0 |
| User nhấn reset trước khi timer hết | Defaults + pristine/untouched | Defaults ngay | 1 intent reset |
| Component destroy giữa timer | Instance được dọn | Không commit pending | 0 |

Các test ở đây chứng minh **logic RxJS và state** bằng virtual time, không tuyên bố hiệu năng thực tế của toàn bộ UI. Nếu chạy trong môi trường Angular zoneless hoặc fake timers khác Zone.js, hãy điều khiển clock và scheduler theo test runner đang dùng. Với test tích hợp DOM, luôn kiểm tra sau khi change detection/fixture ổn định phù hợp.

### Kiểm thử đúng một input event thực

Trong component có `ReactiveFormsModule`, người dùng gõ qua DOM và ControlValueAccessor. Một test có thể dispatch event để chứng minh form nhận giá trị, thay vì chỉ gọi `setValue`:

~~~typescript
const fixture = TestBed.createComponent(CatalogFiltersComponent);
fixture.detectChanges();

const input: HTMLInputElement = fixture.nativeElement.querySelector(
  '#catalog-query'
);
input.value = 'rxjs';
input.dispatchEvent(new Event('input'));

expect(fixture.componentInstance.form.controls.query.value).toBe('rxjs');
fixture.destroy();
~~~

**Lưu ý:** khi dispatch input, timer debounce 250 ms đã được tạo. Test độc lập nên dùng `fakeAsync/tick` hoặc tiêu hủy fixture ngay để dọn timer, không để test này vô tình làm ảnh hưởng các ca khác.

## 23. Silent patch không gửi HTTP: khi nào là đúng?

Giả sử form có `valueChanges` để tìm khóa học:

~~~typescript
// Mô hình tối giản:
form.valueChanges.pipe(
  switchMap(() => api.search(form.getRawValue().query))
).subscribe(...);
~~~

Nếu URL đổi query và component gọi `form.patchValue({query:'RxJS'}, {emitEvent:false})`, pipeline này **không biết URL vừa thay đổi**. Điều đó là đúng theo định nghĩa `emitEvent:false` — nhưng có thể **không đúng yêu cầu nghiệp vụ** nếu URL mới phải kích hoạt tải danh sách mới.

Đừng “sửa” bằng cách bỏ `emitEvent:false` rồi chấp nhận vòng lặp form–URL. Thay vào đó, hãy để **nguồn bộ lọc canonical** phát request, dù state canonical đến từ user edit hay Router.

### Request theo state đã áp dụng của facade

~~~typescript
// catalog-search-state.ts
export interface CourseSummary {
  readonly id: number;
  readonly title: string;
}

export type CoursesLoadState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly CourseSummary[] }
  | { kind: 'error'; query: string; message: string };
~~~

~~~typescript
// Phần field minh họa trong một Angular component/facade
// đang inject cùng instance CatalogFiltersFacade với form.
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged,
  map, of, switchMap
} from 'rxjs';
import { sameFilters } from './catalog-filters.model';
import { CatalogFiltersFacade } from './catalog-filters.facade';
import {
  CourseSummary, CoursesLoadState
} from './catalog-search-state';

private readonly http = inject(HttpClient);
private readonly facade = inject(CatalogFiltersFacade);

readonly loadState = toSignal(
  this.facade.filters$.pipe(
    map(filters => ({
      query: filters.query.trim(),
      includeArchived: filters.includeArchived,
      sort: filters.sort
    })),
    distinctUntilChanged(sameFilters),
    switchMap(filters => {
      if (filters.query.length < 2) {
        return of<CoursesLoadState>({ kind: 'idle' });
      }

      return concat(
        of<CoursesLoadState>({
          kind: 'loading', query: filters.query
        }),
        this.http.get<readonly CourseSummary[]>('/api/courses', {
          params: {
            q: filters.query,
            archived: String(filters.includeArchived),
            sort: filters.sort
          }
        }).pipe(
          map((items): CoursesLoadState => ({
            kind: 'success', query: filters.query, items
          })),
          catchError(() => of<CoursesLoadState>({
            kind: 'error',
            query: filters.query,
            message: 'Không tải được khóa học.'
          }))
        )
      );
    })
  ),
  { initialValue: { kind: 'idle' } as CoursesLoadState }
);
~~~

**Đây là field snippet đặt trong class có injection context**, không phải một file TypeScript độc lập để dán ngoài class. Với component mẫu mục 9, có thể đặt các field tương ứng vào chính component đó và dùng **cùng `facade` đã inject**, không khai báo trùng tên `facade`. Ứng dụng phải cấu hình `provideHttpClient()`.

Luồng này có ưu điểm:

- **External restore:** facade phát state mới → form patch im lặng, nhưng **HTTP vẫn khởi chạy từ facade state**, không chờ một event form giả.
- **User edit:** sau 250 ms, facade nhận trạng thái đã áp dụng → HTTP tải từ query mới.
- **Thay query khi GET đang chạy:** `switchMap` đóng request cũ, chỉ cho response mới nhất đi tới consumer.
- **HTTP lỗi:** `catchError` nằm trong inner nên state thành `error`, luồng facade tiếp tục nhận bộ lọc mới.
- **Kết quả rỗng:** `success(items: [])` khác `error`.
- **Lifecycle:** `toSignal` tạo một subscription theo owner Angular; khi owner bị hủy, pipeline HTTP được dọn.

### Đồng bộ trạng thái không đồng nghĩa refresh mọi lần

`distinctUntilChanged(sameFilters)` lọc các bộ lọc tương đương. Nếu người dùng nhấn **Làm mới** với cùng query, phải thiết kế **event refresh riêng** hoặc revision/nonce có ý nghĩa. Không ép một `form.patchValue(filters)` trùng giá trị chỉ để “lừa” pipeline phát lại.

**Quan trọng về quyền ưu tiên:** trong ví dụ mục 9, external thay đổi hủy debounce còn chờ. Với luồng HTTP trên canonical facade, request cũng phản ứng theo **state đã áp dụng**, không theo bản draft user chưa commit. Hai đường này nhất quán về nghiệp vụ; không có chuyện một request dùng query cũ nhưng input lại hiển thị query mới mà không có policy rõ ràng.

### Test HTTP: external patch im lặng nhưng canonical request vẫn cập nhật

Ví dụ này kiểm tra riêng hợp đồng **form notification** và **HTTP cancellation** bằng `HttpTestingController`. Nó dùng một facade local và một form đơn giản, không cần render component.

~~~typescript
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { FormControl, FormGroup } from '@angular/forms';
import { of, switchMap } from 'rxjs';
import {
  CatalogFiltersFacade
} from './catalog-filters.facade';
import { DEFAULT_FILTERS } from './catalog-filters.model';

it('URL/facade đổi gây GET mới nhưng không echo qua form', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const testing = TestBed.inject(HttpTestingController);
  const facade = new CatalogFiltersFacade();
  const form = new FormGroup({
    query: new FormControl('', { nonNullable: true })
  });

  const userEchoes: string[] = [];
  form.valueChanges.subscribe(value =>
    userEchoes.push(value.query ?? '')
  );

  const formProjection = facade.filters$.subscribe(filters =>
    form.patchValue({ query: filters.query }, { emitEvent: false })
  );

  const received: unknown[] = [];
  const httpSubscription = facade.filters$.pipe(
    switchMap(filters => filters.query.length >= 2
      ? http.get('/api/courses', {
          params: { q: filters.query }
        })
      : of([])
    )
  ).subscribe(items => received.push(items));

  facade.replaceExternal({ ...DEFAULT_FILTERS, query: 'angular' });
  const first = testing.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  );

  facade.replaceExternal({ ...DEFAULT_FILTERS, query: 'rxjs' });
  expect(first.cancelled).toBeTrue();
  const second = testing.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'rxjs'
  );
  second.flush([{ id: 2, title: 'RxJS' }]);

  expect(form.controls.query.value).toBe('rxjs');
  expect(userEchoes).toEqual([]); // External patch không phải user edit.
  expect(received[received.length - 1])
    .toEqual([{ id: 2, title: 'RxJS' }]);

  httpSubscription.unsubscribe();
  formProjection.unsubscribe();
  testing.verify({ ignoreCancelled: true });
});
~~~

Test minh họa hai cấp độ độc lập: `userEchoes` rỗng chứng minh patch form không phát edit notification; `first.cancelled` chứng minh client HTTP request A bị hủy khi canonical state B tới. Nó **không** chứng minh máy chủ thật đã hủy công việc A, và cũng không yêu cầu form emit event giả chỉ để bắt đầu request B.

## 24. Khi nào cần phát event một lần sau khi silent patch?

Đôi khi hệ thống cần một bước “khôi phục → tính toán xong → chạy một hành động duy nhất”:

~~~typescript
// Một orchestration helper với FormGroup có kiểu.
import { FormControl, FormGroup } from '@angular/forms';
import {
  CatalogFilters, SortMode
} from './catalog-filters.model';
import { CatalogFiltersFacade } from './catalog-filters.facade';

type CatalogFilterForm = FormGroup<{
  query: FormControl<string>;
  includeArchived: FormControl<boolean>;
  sort: FormControl<SortMode>;
}>;

function restoreAndSearch(
  filters: CatalogFilters,
  form: CatalogFilterForm,
  facade: CatalogFiltersFacade
): void {
  form.reset(filters, {
    emitEvent: false,
    onlySelf: false
  });
  facade.replaceExternal(filters); // Một intent external rõ ràng.
}
~~~

Thay vì:

~~~typescript
// Phản ví dụ:
form.patchValue(filters); // Phát valueChanges lần 1.
form.updateValueAndValidity(); // Có thể phát event thêm lần 2.
facade.replaceExternal(filters); // External event lần 3.
~~~

Mục tiêu là **một điểm phát intent** và một nơi sở hữu quy tắc tìm kiếm. Helper dùng một `FormGroup` có kiểu khớp với `CatalogFilters`; nếu dùng trong component mẫu mục 9, nó phải nhận **cùng facade instance** mà component đang sở hữu. Không tạo facade mới khi khôi phục, vì như vậy HTTP và UI có thể nghe hai nguồn khác nhau.

**Đừng tự động gọi `form.updateValueAndValidity({emitEvent:true})` sau một silent patch chỉ để “bắt event chạy lại”**. Thao tác đó phát trạng thái form, nhưng không diễn đạt rõ intent “đã đổi route”, “người dùng lưu” hay “đề nghị refresh”. Phát command ở facade/Store sẽ có ngữ nghĩa dễ kiểm thử hơn.

## 25. Những sai lầm thường gặp

| Cách hiểu hoặc cách làm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| “Chỉ người dùng nhập mới phát `valueChanges`.” | Programmatic patch phát event và tạo action giả | Phân biệt external patch và user intent |
| “`emitEvent:false` không cập nhật giá trị.” | Hiểu sai snapshot/control behavior | Giá trị vẫn đổi, notification bị chặn |
| “`emitEvent:false` tắt luôn validation.” | Async validator vẫn có thể chạy ngoài ý muốn | Có chính sách validator/hydration riêng |
| “`emitEvent:false` khiến DOM không đổi.” | Nhầm với `emitModelToViewChange` | Phân biệt Observable notification và CVA |
| “`onlySelf:true` tương đương `emitEvent:false`.” | Parent stale hoặc child vẫn phát | Quản lý hai trục riêng, sync ancestor đúng lúc |
| “`patchValue` reset các field bị thiếu.” | Giữ dữ liệu cũ của bản ghi trước | Dùng `reset`/full snapshot khi đổi context |
| “`FormArray.patchValue` thay số lượng control.” | Thừa/thiếu control sau restore | Dùng structural methods |
| “`reset()` lúc nào cũng đặt giá trị thành null.” | NonNullable có default khác | Kiểm tra type và `defaultValue` |
| “`setValue` bằng code làm control dirty.” | Cờ dirty/touched sai kỳ vọng | Đánh dấu chủ động nếu nghiệp vụ cần |
| “Disabled field xuất hiện trong `form.value`.” | Payload thiếu field hoặc kiểm tra sai | Phân biệt `value` và `getRawValue` |
| “Control con phát xong thì parent.value đã cập nhật.” | Đọc snapshot parent cũ | Nghe `form.valueChanges` cho toàn form |
| “`updateOn:'blur'` ngăn patch phát event.” | Restore vẫn kích hoạt subscriber | Dùng emitEvent false cho programmatic writes |
| Subscribe Store → `patchValue` mặc định | Echo action, HTTP lặp hoặc vòng lặp | Silent patch + source ownership |
| Subscribe form → HTTP và patch silent từ URL | URL mới không kích hoạt HTTP | Tải từ canonical state, không từ edit event |
| Chỉ dùng `distinctUntilChanged` thay cho silent patch | External value khác vẫn bị coi là edit | Chặn echo tại nguồn programmatic patch |
| Dùng `toSignal(form.valueChanges)` rồi silent patch | Signal snapshot cũ so với form hiện tại | Chọn canonical Signal hoặc explicit sync adapter |
| Reset trong lúc debounce mà không hủy timer | User edit cũ commit sau reset | Đưa reset/external vào luồng cancel chung |
| Reset khi response server tới muộn | Xóa nội dung người dùng đang gõ | ID/version/dirty gate và conflict policy |
| Gọi `enable/disable` không kiểm soát event | Search/autosave chạy dù text không đổi | Dùng options phù hợp và tách intent |
| Không dọn `valueChanges.subscribe` | Listener/timer sống quá component | `AsyncPipe`, `takeUntilDestroyed`, owner đúng |
| Dùng `switchMap` cho mọi lệnh ghi | Bỏ kết quả của thao tác đã commit server | Chọn operator theo nghiệp vụ, idempotency |
| Test chỉ kiểm tra form.value | Bỏ sót dirty, touched, status, event count | Test cả snapshot và notification/lifecycle |

## 26. Checklist thiết kế vòng đời và dữ liệu form

Trước khi triển khai một Reactive Form đồng bộ với URL, Signals, API hoặc NgRx:

1. **Xác định state nguồn:** FormGroup là nguồn duy nhất hay chỉ là draft của Store/facade?
2. **Phân loại writers:** người dùng nhập, external URL, server restore, reset button, auto-fill, async validator.
3. **Chọn đúng phương thức:** `setValue` cho snapshot đầy đủ, `patchValue` cho phần được cập nhật, `reset` khi đổi ngữ cảnh/cần đặt lại cờ tương tác.
4. **Đặt emitEvent có chủ đích:** external restore không phát edit event; user action có command riêng khi cần.
5. **Kiểm tra onlySelf:** sau batch, parent group/array đã có value và validity nhất quán chưa?
6. **Kiểm tra nullability và disabled:** `reset` trở về null hay initial, `form.value` khác `getRawValue()` như thế nào?
7. **Phân biệt validation và side effect:** silent patch có thể vẫn validate; HTTP tìm kiếm và async validator có bị nhân đôi không?
8. **Bảo vệ dữ liệu người dùng:** external response muộn có được phép reset draft đang dirty không?
9. **Xử lý timer cạnh tranh:** external state/reset có hủy user debounce đang pending không?
10. **Tách current state và event:** Signal/selector cho state đã áp dụng, Subject/action cho lệnh cần bảo đảm mỗi lần xử lý.
11. **Quản lý subscription:** dọn bằng `takeUntilDestroyed` hoặc owner tương đương; tránh tạo bridge lặp.
12. **Viết test đa chiều:** giá trị, cờ pristine/touched, emission count, parent propagation, timer cancellation, request stale và destroy.

## 27. Bài tập thực hành: bộ lọc có URL, reset và form draft

**Tình huống:** trang quản lý khóa học Angular có ba input:

- `query`: từ khóa tìm kiếm, mặc định rỗng.
- `includeArchived`: checkbox, mặc định `false`.
- `sort`: `'recent'` hoặc `'title'`, mặc định `'recent'`.

URL có thể chứa:

~~~text
/courses?q=signals&archived=1&sort=title
~~~

Yêu cầu:

1. Khi mở URL, khôi phục bộ lọc **không phát event “người dùng sửa form”** và không tạo một vòng gọi `router.navigate`.
2. Người dùng sửa query, sau 300 ms không có thay đổi mới thì facade mới nhận filter; các lần gõ trong khoảng chờ không commit riêng.
3. Nếu người dùng nhấn Back khiến URL đổi **trong lúc 300 ms đang đếm**, giá trị từ URL thắng và user debounce cũ **không được ghi đè**.
4. Nút **Reset** ngay lập tức đưa form về mặc định và đánh dấu pristine/untouched; reset này vẫn là một hành động nghiệp vụ có thể được ghi nhận.
5. Một request GET tìm kiếm đang chạy phải bị hủy khi canonical query mới được áp dụng; response cũ không được ghi đè state mới.
6. Một server response khôi phục Course A không được tự reset form khi người dùng đã mở Course B hoặc đã chỉnh sửa draft.
7. Khi component bị hủy, timer debounce và subscription phải được dọn.

### Phần A — Thiết kế state

Hãy phân loại ba loại luồng:

| Luồng | Vai trò | Gợi ý |
| --- | --- | --- |
| `ActivatedRoute.queryParamMap` | External state/navigation | Parse và cập nhật canonical facade |
| `FormGroup.valueChanges` | Những cập nhật của form cần diễn giải theo source | Chỉ coi là user edit khi programmatic writers đã được xử lý silent |
| `facade.filters$` | Canonical filters đã áp dụng | Cấp view state và trigger HTTP |

Giải thích vì sao không chọn `form.valueChanges` làm **nguồn duy nhất** cho cả khôi phục URL và query HTTP khi vẫn muốn dùng `emitEvent:false`.

### Phần B — Viết code

- Khai báo typed `FormGroup` với ba control `nonNullable`.
- Viết `parseFilters(params: ParamMap): CatalogFilters` xử lý query dài tối đa 100 ký tự, boolean `archived` và mode sort hợp lệ.
- Khai báo source `external$` và `user$`, cho `switchMap` ưu tiên một external event so với user debounce đang chờ.
- Đảm bảo external patch dùng `{ emitEvent:false, onlySelf:false }`.
- Viết `resetToDefaults()` bằng lệnh explicit và `form.reset(defaults, {emitEvent:false})`.
- Viết luồng HTTP dựa trên **canonical filters** có `switchMap` và `catchError` trong inner.
- Kiểm tra có cần một event refresh riêng khi query giữ nguyên hay không.

### Phần C — Bộ test bắt buộc

Viết test cho chuỗi:

~~~text
1. Ban đầu: query='', includeArchived=false, sort='recent'.
2. URL phát q='angular', sort='title':
   form được cập nhật; user-commit count vẫn là 0.
3. User nhập 'ng', rồi 'ngrx' sau 100 ms:
   sau tổng 299 ms kể từ 'ngrx', chưa commit;
   tại 300 ms, facade có query='ngrx' và commit count = 1.
4. User nhập 'draft' và đợi 100 ms; URL chuyển q='rxjs':
   form lập tức có 'rxjs'; qua thêm 400 ms, facade vẫn là 'rxjs'.
5. User nhấn Reset khi form dirty:
   form trở về defaults, pristine/untouched;
   pending debounce không được commit sau reset.
6. Destroy trước khi timer 300 ms hết:
   không có thêm commit/HTTP từ instance đã hủy.
~~~

### Tự đối chiếu: chọn đúng phương thức

| Ý định | API đề xuất | Phát user-edit event? |
| --- | --- | --- |
| URL truyền bộ lọc mới | `form.patchValue(filters, {emitEvent:false})` | Không |
| User nhập input | ControlValueAccessor → `valueChanges` | Có, theo policy |
| User bấm Reset | `facade.resetFromUser()` và `form.reset(defaults, {emitEvent:false})` | Không qua edit stream; **có command reset riêng** |
| Server trả field `title` của cùng bản ghi đang pristine | `form.patchValue({title}, {emitEvent:false})` | Không |
| Đổi sang bản ghi mới và cần pristine | `form.reset(validSnapshot, {emitEvent:false})` | Không |
| Có pending user debounce, external state mới tới | `switchMap` hủy timer trước patch | Không commit draft cũ |
| Muốn tải lại HTTP với cùng query | Event refresh tường minh | Không cần patch form giả |

**Lưu ý:** bài tập dùng ngữ nghĩa “external wins” đã chọn trong bài. Nếu sản phẩm ưu tiên **giữ bản nháp người dùng**, hãy trình bày một chiến lược khác có kiểm tra conflict thay vì silently overwrite. Hai chính sách có thể cùng đúng nhưng **không thể thực hiện đồng thời** cho cùng tình huống mà không có quy tắc giải quyết xung đột.

## Tài liệu đối chiếu

- [Angular — Reactive forms](https://angular.dev/guide/forms/reactive-forms): mô hình control, FormGroup và phản ứng với các giá trị biểu mẫu.
- [Angular — FormControl API](https://angular.dev/api/forms/FormControl): `setValue`, `patchValue`, `reset`, `nonNullable` và tùy chọn `emitEvent`.
- [Angular — FormGroup API](https://angular.dev/api/forms/FormGroup): cập nhật toàn bộ/một phần nhóm, `onlySelf`, `reset` và `getRawValue`.
- [Angular — FormArray API](https://angular.dev/api/forms/FormArray): phương thức thay giá trị và thao tác cấu trúc mảng control.
- [Angular — AbstractControl API](https://angular.dev/api/forms/AbstractControl): `valueChanges`, `statusChanges`, `events`, trạng thái disabled/pristine/touched và validation.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và `takeUntilDestroyed` trong component/service.

## Tổng kết

**`patchValue`, `reset` và `emitEvent` là công cụ quản lý thay đổi form, không phải cơ chế giải quyết xung đột state tự động.** `patchValue` cập nhật một phần control và giữ field khác; `reset` còn thay các cờ tương tác như pristine/untouched và chịu ảnh hưởng của nullable/nonNullable/disabled; `emitEvent:false` chặn notification Observable **nhưng vẫn đổi giá trị và có thể chạy validation**. Khi Reactive Forms nhận state từ URL, Signals, RxJS hoặc NgRx, hãy giữ **một nguồn sự thật**, patch/reset dữ liệu ngoài một cách có chủ đích, phát **intent người dùng riêng**, hủy debounce/request cũ theo policy và kiểm thử đầy đủ cả event count lẫn trạng thái. Như vậy form sẽ không tự phản hồi vô hạn qua Store, không gửi HTTP thừa sau restore và không để một cập nhật cũ âm thầm ghi đè công việc mới.
