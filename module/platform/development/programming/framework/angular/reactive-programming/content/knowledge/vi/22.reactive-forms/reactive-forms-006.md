# Kết hợp nhiều trường để tính lựa chọn hoặc dữ liệu phụ thuộc

Một biểu mẫu Angular cho phép người dùng chọn **vùng giao hàng**, **thành phố**, **phương thức vận chuyển**, **giá trị giỏ hàng** và **mã ưu đãi**. Những trường này không độc lập:

- Danh sách thành phố phụ thuộc vùng đã chọn.
- Phương thức giao hàng khả dụng cũng phụ thuộc vùng.
- Phí vận chuyển phụ thuộc vùng, phương thức giao hàng và giá trị đơn hàng **sau giảm**.
- Tổng thanh toán phụ thuộc đồng thời tiền hàng, mã ưu đãi và phí giao hàng.
- Khi người dùng đổi vùng, lựa chọn thành phố trước đó có thể không còn hợp lệ.
- Nếu một lựa chọn yêu cầu tải dữ liệu từ server, response cũ không được ghi đè kết quả của lựa chọn mới.

Dùng một `subscribe()` cho từng trường rồi liên tục gọi `setValue()`/`patchValue()` lên trường khác thường tạo **phụ thuộc ngầm**, trạng thái trung gian và vòng phản hồi. Mô hình tốt hơn là phân biệt **nguồn nhập của biểu mẫu** với **giá trị dẫn xuất**, kết hợp các trường thành một view model có kiểu rõ ràng và chỉ cập nhật các control thật sự cần sửa bằng event handler có chủ đích.

Bài nằm trong chương **Biểu mẫu phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module bao gồm tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm của bài là **kết hợp nhiều trường để tính lựa chọn hoặc dữ liệu phụ thuộc** bằng Reactive Forms, `combineLatest`, `FormGroup.valueChanges`, Signals và các kiểm thử về thứ tự/điều kiện hợp lệ.

> **Phiên bản và giả định:** ví dụ dùng typed Reactive Forms với `FormControl`, `FormGroup`, `ReactiveFormsModule`, RxJS 7, template control flow `@if`/`@for` và các API interop Signals của Angular hiện đại. Cần đối chiếu với phiên bản `@angular/core`/`@angular/forms` thực cài trước khi chép vào dự án cũ. Dữ liệu vùng, thành phố, giá và chính sách giảm phí ở đây là **dữ kiện minh họa của bài**, không phải bảng cước của một doanh nghiệp thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **FormControl/FormGroup là nguồn sự thật** và **các lựa chọn, giá, tổng tiền là giá trị dẫn xuất**.
2. Sử dụng `valueChanges`, `startWith`, `combineLatest`, `map` và `distinctUntilChanged` đúng ngữ nghĩa để kết hợp trường.
3. Chọn `FormGroup.valueChanges` thay cho việc đọc `form.value` từ callback của control con khi cần một snapshot nhóm nhất quán.
4. Tạo danh sách lựa chọn **vùng → thành phố → phương thức giao hàng** mà không cần nhân bản danh sách thành writable state.
5. Tính giảm giá, phí vận chuyển và tổng thanh toán bằng các hàm thuần có thể kiểm thử độc lập.
6. Đặt **cross-field validator** cho các tổ hợp không hợp lệ; phân biệt validation với tự động sửa giá trị.
7. Thay đổi nhiều control liên quan bằng một thao tác có chủ đích, hiểu tác động của `emitEvent:false`, `disable/enable` và `updateOn`.
8. Gắn một nguồn dữ liệu HTTP phụ thuộc nhiều trường bằng `switchMap`, xử lý loading/error và response đến muộn.
9. Kết nối Reactive Forms với `AsyncPipe` hoặc `toSignal` mà không mở nhiều subscription HTTP không cần thiết.
10. Kiểm thử kết quả, thứ tự emission, tính hợp lệ, request cancellation và cleanup theo vòng đời component.

## 2. Nhận diện nguồn nhập và đồ thị phụ thuộc

Trước khi tạo Observable, hãy phân loại dữ liệu:

| Dữ liệu | Ai thay đổi? | Nên biểu diễn bằng gì? |
| --- | --- | --- |
| `region` (vùng giao hàng) | Người dùng hoặc giá trị khởi tạo từ bản nháp | `FormControl<Region>` |
| `city` (thành phố) | Người dùng, hoặc reset có chủ đích khi đổi vùng | `FormControl<CityCode|null>` |
| `delivery` | Người dùng, hoặc reset khi vùng mới không hỗ trợ | `FormControl<Delivery>` |
| `subtotalVnd` | Giỏ hàng đã tính từ sản phẩm; ví dụ biểu mẫu nhận snapshot số tiền | Control hoặc nguồn Signal/Store riêng tùy owner |
| `coupon` | Người dùng | `FormControl<Coupon>` |
| Danh sách thành phố khả dụng | Hàm thuần từ vùng | `map`/`computed` |
| Danh sách vận chuyển khả dụng | Hàm thuần từ vùng | `map`/`computed` |
| `discountVnd`, `shippingVnd`, `payableVnd` | Tính từ các nguồn trên | Observable view model hoặc `computed` |
| Đơn hàng được ghi lên server | Ý định submit, kết quả xác thực | HTTP/NgRx Effect; **không** gọi trong `computed` |

Đồ thị đúng nên có hướng rõ:

```mermaid
flowchart TD
  R["region: FormControl"] --> C["cityOptions: derived"]
  R --> D["deliveryOptions: derived"]
  CITY["city: FormControl"] --> VALID["cross-field validation"]
  DEL["delivery: FormControl"] --> VALID
  R --> VALID
  AMT["subtotalVnd: nguồn giỏ hàng"] --> DISC["discountVnd: derived"]
  COUP["coupon: FormControl"] --> DISC
  AMT --> AFTER["afterDiscountVnd: derived"]
  DISC --> AFTER
  AFTER --> SHIP["shippingVnd: derived"]
  R --> SHIP
  DEL --> SHIP
  SHIP --> TOTAL["payableVnd: derived"]
  AFTER --> TOTAL
  VALID --> UI["view model / template"]
  TOTAL --> UI
```

Không có cạnh từ `payableVnd` ghi ngược vào `subtotalVnd` hoặc `coupon`. Cũng không có một effect gửi HTTP chỉ vì template đọc `payableVnd`.

### 2.1. Khi nào một control phụ thuộc cần được reset?

Nếu user đổi vùng từ Bắc sang Nam, `city='HN'` không còn nằm trong danh sách thành phố Nam. Có hai cách chính:

- **Giữ giá trị cũ nhưng đánh dấu không hợp lệ**, buộc người dùng chọn lại. Cách này hữu ích nếu muốn tránh xóa dữ liệu nhập ngoài ý muốn.
- **Reset có chủ đích** `city=null` trong cùng hành động đổi vùng, đồng thời chọn lại `delivery` hợp lệ. Cách này phù hợp với wizard đặt hàng đơn giản.

Dù chọn cách nào, validation vẫn cần kiểm tra cặp vùng/thành phố: dữ liệu form có thể được nạp từ API, deep link, test, hoặc `patchValue` mà không đi qua nút bấm dùng để reset.

## 3. Typed Reactive Forms và sự kiện thay đổi

Một form có kiểu rõ ràng giúp phân biệt giá trị không có lựa chọn với chuỗi rỗng:

```ts
import { FormControl, FormGroup } from '@angular/forms';

type Region = 'north' | 'south';
type CityCode = 'HN' | 'HP' | 'HCM' | 'CT';
type Delivery = 'standard' | 'express';
type Coupon = 'NONE' | 'SAVE10';

const form = new FormGroup({
  region: new FormControl<Region>('north', {
    nonNullable: true
  }),
  city: new FormControl<CityCode | null>(null),
  delivery: new FormControl<Delivery>('standard', {
    nonNullable: true
  }),
  subtotalVnd: new FormControl(320_000, {
    nonNullable: true
  }),
  coupon: new FormControl<Coupon>('SAVE10', {
    nonNullable: true
  })
});
```

`nonNullable:true` giúp typed FormControl không tự có `null` do `reset()`, nhưng **không thay thế validation runtime** đối với dữ liệu JSON, input HTML, cast sai kiểu hoặc việc người dùng xóa một trường number. Trường `city` có thể thật sự chưa chọn nên dùng `null` tường minh.

### 3.1. `valueChanges` phát khi nào?

`FormControl.valueChanges` phát khi người dùng thay đổi control qua UI hoặc code gọi `setValue/patchValue` với `emitEvent` mặc định. Nó cũng có thể phát khi `enable()`/`disable()`, trừ khi truyền `{emitEvent:false}`. `FormGroup.valueChanges` phát khi giá trị aggregate của nhóm cập nhật theo API form.

```ts
const observed: string[] = [];

const subscription = form.controls.region.valueChanges.subscribe(
  region => observed.push(region)
);

form.controls.region.setValue('south');
// observed === ['south'].

form.controls.region.setValue('north', { emitEvent: false });
// observed vẫn là ['south'] dù control thực tế là 'north'.

subscription.unsubscribe();
```

**Không coi `emitEvent:false` là một lần emit bị delay**: Angular không tự “bù lại” emission ấy ở bước sau. Những pipeline đọc `valueChanges` có thể giữ view model cũ cho tới lần emit kế tiếp.

### 3.2. Cảnh báo thứ tự: control con phát trước khi parent cập nhật

Angular ghi rõ rằng **value emission của control con xảy ra ngay sau khi giá trị control đó thay đổi**, trong khi parent FormGroup cập nhật aggregate value sau đó.

```ts
// PHẢN VÍ DỤ khi muốn snapshot FormGroup nhất quán.
form.controls.region.valueChanges.subscribe(region => {
  console.log(region);
  console.log(form.value); // Có thể còn aggregate value cũ.
});
```

Khi cần xem **toàn bộ form sau thay đổi**, subscribe ở **parent**:

```ts
form.valueChanges.subscribe(() => {
  const current = form.getRawValue();
  console.log(current.region, current.city);
});
```

Với các tính toán độc lập từ từng trường, `combineLatest` vẫn có ích, nhưng phải hiểu nó kết hợp **emission gần nhất của từng stream**, không hứa một transaction atomic trên toàn FormGroup.

### 3.3. `FormGroup.value` và `getRawValue()` khác nhau

Trong typed Angular Forms, `form.value` là một object có kiểu **Partial** vì control bị disable có thể **bị bỏ khỏi giá trị aggregate**. `form.getRawValue()` trả các giá trị kể cả control bị disable.

```ts
form.controls.city.setValue('HN');
form.controls.city.disable();

console.log(form.value.city);       // Có thể undefined.
console.log(form.getRawValue().city); // 'HN' (giá trị vẫn còn).

form.controls.city.enable();
```

`getRawValue()` **không tự động chứng minh dữ liệu hợp lệ hoặc được phép submit**. Khi một field bị disable theo nghiệp vụ, đừng mù quáng đưa nó vào payload chỉ vì `getRawValue` có chứa trường đó.

## 4. `combineLatest` và `startWith`: kết hợp trường thế nào?

Giả sử phí giao hàng phụ thuộc `region`, `delivery` và `subtotalVnd`. Ta có thể kết hợp các stream của những control ấy:

```ts
import {
  combineLatest,
  distinctUntilChanged,
  map,
  startWith
} from 'rxjs';

const region$ = form.controls.region.valueChanges.pipe(
  startWith(form.controls.region.value),
  distinctUntilChanged()
);

const delivery$ = form.controls.delivery.valueChanges.pipe(
  startWith(form.controls.delivery.value),
  distinctUntilChanged()
);

const amount$ = form.controls.subtotalVnd.valueChanges.pipe(
  startWith(form.controls.subtotalVnd.value),
  distinctUntilChanged()
);

const inputs$ = combineLatest({
  region: region$,
  delivery: delivery$,
  subtotalVnd: amount$
}).pipe(
  map(({ region, delivery, subtotalVnd }) => ({
    region,
    delivery,
    subtotalVnd
  }))
);
```

### 4.1. Vì sao cần `startWith`?

`combineLatest` chỉ phát lần đầu sau khi **mỗi nguồn con phát ít nhất một giá trị**. `valueChanges` không tự replay giá trị của control trước khi subscribe. Nếu user chỉ sửa `region` mà `delivery` chưa từng phát, một `combineLatest` không có `startWith` có thể **chưa có output**.

```text
region.valueChanges:    ----north--------south----->
delivery.valueChanges:  ---------------express------>
combineLatest:          ---------------(...)-------->
                        ^ chờ đủ hai nguồn đầu tiên
```

Với `startWith(control.value)`:

```text
region$:    north----------------south---->
delivery$:  standard---------express------>
output:     (north,standard) (north,express) (south,express)
```

Đây là các tuple emission minh họa theo các lượt thao tác khác nhau. Nếu nhiều control được patch **trong cùng một hành động**, vẫn có thể xuất hiện tuple trung gian khi subscribe từng control riêng, tùy thứ tự emission. Với một thao tác logic cần snapshot đồng bộ cả nhóm, ưu tiên parent `FormGroup.valueChanges`.

### 4.2. Không gọi `combineLatest` là “mọi giá trị cùng thời điểm”

`combineLatest` giữ **giá trị được phát gần nhất của từng source**. Ví dụ user đổi vùng từ Bắc sang Nam nhưng `delivery='express'` vẫn còn từ lần chọn trước; output có thể tạm là `(south, express)`, một tổ hợp bị business rule cấm.

Vì thế:

1. Luôn có **validator hoặc guard** cho tổ hợp không hợp lệ.
2. Reset các control phụ thuộc trong một handler rõ nghĩa nếu muốn.
3. Không tự gửi HTTP/submit khi chỉ thấy một tuple chưa được validate.
4. Nếu cần một snapshot đồng bộ, lấy dữ liệu từ `FormGroup` đã cập nhật và tính lại bằng **một hàm thuần**.

### 4.3. Chọn đúng operator theo ngữ nghĩa

| Operator | Khi nào phát? | Dùng cho trường hợp nào? |
| --- | --- | --- |
| `combineLatest([a$, b$])` | Sau khi cả hai có giá trị; rồi mỗi lần **bất kỳ** nguồn nào phát | View model phụ thuộc nhiều trường thay đổi tự do |
| `withLatestFrom(b$)` | Khi **nguồn chính a$** phát và b$ đã có giá trị | Nút submit click lấy snapshot form hiện hành |
| `zip(a$, b$)` | Ghép cặp theo thứ tự phát của hai nguồn | Protocol cần cặp emission thứ n; **không** thích hợp để tính giá form |
| `forkJoin([a$, b$])` | Sau khi **mọi nguồn complete** và đã có giá trị | Tập hợp nhiều HTTP hữu hạn; **không** dùng với `valueChanges` không complete |
| `FormGroup.valueChanges` | Khi parent aggregate value được cập nhật | Một snapshot nhiều trường trong cùng form |
| `toSignal(vm$)` | Subscribe Observable để có state đọc đồng bộ từ template | Kết nối RxJS với Signals, có scope và initial value |

Không dùng `forkJoin([controlA.valueChanges, controlB.valueChanges])` để tính lựa chọn sống: các form streams thường không complete khi form vẫn tồn tại, nên forkJoin có thể không bao giờ phát.

### 4.4. Dùng `withLatestFrom` khi có một trigger chính

Nếu nút submit phát từ một Subject riêng, có thể lấy snapshot form đã validate:

```ts
import { Subject, filter, map, withLatestFrom } from 'rxjs';

const submitClicks$ = new Subject<void>();

const formSnapshot$ = form.valueChanges.pipe(
  startWith(form.value),
  map(() => form.getRawValue())
);

const submitted$ = submitClicks$.pipe(
  withLatestFrom(formSnapshot$),
  filter(() => form.valid),
  map(([, snapshot]) => snapshot)
);
```

`withLatestFrom` **không tự gửi HTTP**. Một subscriber/NgRx Effect hoặc event owner phải chịu trách nhiệm xử lý command và teardown. Khi nhấn submit, có thể đơn giản dùng handler đọc `form.getRawValue()` sau `form.invalid`; không bắt buộc phải dựng Subject cho biểu mẫu nhỏ.

## 5. Dữ kiện nghiệp vụ: vùng, thành phố, giao hàng và ưu đãi

Ta dùng dữ liệu cố định **để dạy cách kết hợp trường**, tất cả số tiền đều là **VND nguyên**.

| Vùng | Thành phố cho phép | Phương thức giao hàng | Phí cơ bản |
| --- | --- | --- | --- |
| Bắc (`north`) | HN (Hà Nội), HP (Hải Phòng) | `standard`, `express` | 25.000 VND thường; 50.000 VND nhanh |
| Nam (`south`) | HCM (TP.HCM), CT (Cần Thơ) | `standard` | 20.000 VND thường |

Giả định giảm giá:

1. Coupon `SAVE10` giảm **10%** giá trị hàng nếu subtotal ít nhất **200.000 VND**. Số giảm làm tròn xuống VND nguyên.
2. Coupon `NONE` không giảm.
3. Tiền sau giảm: `afterDiscountVnd = max(0, subtotalVnd - discountVnd)`.
4. Giao thường được **miễn phí** nếu tiền sau giảm từ **500.000 VND**; giao nhanh **không** được miễn theo ngưỡng này.
5. Nếu số tiền là **0 VND**, phí ship là 0 chỉ khi đã có lựa chọn giao hàng hợp lệ.
6. Không tính tổng thanh toán nếu vùng/thành phố/phương thức giao hàng **không hợp lệ** hoặc subtotal sai kiểu/âm.

**Một ví dụ số học:** `region=north`, `city=HN`, `delivery=standard`, `subtotal=320.000` và `coupon=SAVE10` cho giảm giá 32.000; sau giảm 288.000; ship 25.000; **tổng 313.000 VND**.

Nếu đổi sang `south/HCM/standard` cùng tiền hàng, ship 20.000, tổng **308.000 VND**. Nếu dùng `north/HP/express`, ship 50.000, tổng **338.000 VND**. Nếu subtotal là 600.000 và coupon SAVE10, sau giảm là 540.000, ship thường miễn phí, tổng **540.000 VND**.

### 5.1. Hàm thuần cho danh sách lựa chọn

```ts
type Region = 'north' | 'south';
type CityCode = 'HN' | 'HP' | 'HCM' | 'CT';
type Delivery = 'standard' | 'express';
type Coupon = 'NONE' | 'SAVE10';

interface Option<T extends string> {
  code: T;
  label: string;
}

const CITIES: Record<Region, readonly Option<CityCode>[]> = {
  north: [
    { code: 'HN', label: 'Hà Nội' },
    { code: 'HP', label: 'Hải Phòng' }
  ],
  south: [
    { code: 'HCM', label: 'TP. Hồ Chí Minh' },
    { code: 'CT', label: 'Cần Thơ' }
  ]
};

const DELIVERIES: Record<Region, readonly Option<Delivery>[]> = {
  north: [
    { code: 'standard', label: 'Giao thường' },
    { code: 'express', label: 'Giao nhanh' }
  ],
  south: [
    { code: 'standard', label: 'Giao thường' }
  ]
};
```

Hai bảng là nguồn **cấu hình demo bất biến**, không cần tạo một `signal()` có thể ghi cho danh sách thành phố rồi đồng bộ bằng `effect`. Khi vùng đổi, một phép `map` thuần sẽ trả options tương ứng.

### 5.2. Hàm thuần cho giá và trạng thái hợp lệ

```ts
interface OrderInputs {
  region: Region;
  city: CityCode | null;
  delivery: Delivery;
  subtotalVnd: number;
  coupon: Coupon;
}

interface OrderVm {
  cityOptions: readonly Option<CityCode>[];
  deliveryOptions: readonly Option<Delivery>[];
  validCity: boolean;
  validDelivery: boolean;
  validAmount: boolean;
  subtotalVnd: number;
  discountVnd: number;
  afterDiscountVnd: number;
  shippingVnd: number | null;
  payableVnd: number | null;
  canSubmit: boolean;
}

function calculateOrder(input: OrderInputs): OrderVm {
  const cityOptions = CITIES[input.region];
  const deliveryOptions = DELIVERIES[input.region];

  const validCity = input.city !== null &&
    cityOptions.some(option => option.code === input.city);

  const validDelivery = deliveryOptions.some(
    option => option.code === input.delivery
  );

  const validAmount =
    typeof input.subtotalVnd === 'number' &&
    Number.isFinite(input.subtotalVnd) &&
    Number.isInteger(input.subtotalVnd) &&
    input.subtotalVnd >= 0;

  const subtotal = validAmount ? input.subtotalVnd : 0;
  const discount = input.coupon === 'SAVE10' && subtotal >= 200_000
    ? Math.floor(subtotal * 0.10)
    : 0;

  const afterDiscount = Math.max(0, subtotal - discount);
  const canSubmit = validCity && validDelivery && validAmount;

  let shipping: number | null = null;

  if (canSubmit) {
    if (afterDiscount === 0) {
      shipping = 0;
    } else if (
      input.delivery === 'standard' &&
      afterDiscount >= 500_000
    ) {
      shipping = 0;
    } else if (input.delivery === 'express') {
      shipping = 50_000;
    } else {
      shipping = input.region === 'north' ? 25_000 : 20_000;
    }
  }

  return {
    cityOptions,
    deliveryOptions,
    validCity,
    validDelivery,
    validAmount,
    subtotalVnd: subtotal,
    discountVnd: discount,
    afterDiscountVnd: afterDiscount,
    shippingVnd: shipping,
    payableVnd: shipping === null ? null : afterDiscount + shipping,
    canSubmit
  };
}
```

Hàm này **không** đọc FormControl, **không** gọi HTTP, **không** patch form, **không** cập nhật Signal. Nó chỉ nhận snapshot và trả view model. Điều đó giúp kiểm thử từng công thức và tổ hợp lựa chọn mà không cần Angular TestBed.

**Quan trọng:** `canSubmit` trong hàm mới xét điều kiện nghiệp vụ minh họa. Trong form có validator khác, trạng thái `form.valid` cũng phải được kiểm tra lúc submit. Backend phải tự xác minh số tiền/ưu đãi, không tin công thức hoặc payload phía client như hóa đơn chính thức.

## 6. Cross-field validation: đúng cặp trường, không tự sửa field

Hàm tính view model trả `validCity`/`validDelivery` để hiển thị, nhưng **đừng chỉ ẩn nút gửi và bỏ qua validation**. Dữ liệu có thể được nạp từ URL, local storage hoặc API mà không đi qua event handler đổi vùng. Một group-level validator bảo đảm `FormGroup.invalid` phản ánh tổ hợp không hợp lệ.

```ts
import {
  AbstractControl,
  ValidationErrors,
  ValidatorFn
} from '@angular/forms';

const amountVndValidator: ValidatorFn = (
  control: AbstractControl
): ValidationErrors | null => {
  const value: unknown = control.value;

  return typeof value === 'number' &&
    Number.isFinite(value) &&
    Number.isInteger(value) &&
    value >= 0
      ? null
      : { invalidAmount: true };
};

const locationValidator: ValidatorFn = (
  control: AbstractControl
): ValidationErrors | null => {
  const region = control.get('region')?.value as Region | undefined;
  const city = control.get('city')?.value as CityCode | null | undefined;
  const delivery = control.get('delivery')?.value as Delivery | undefined;

  if (!region || !CITIES[region] || !DELIVERIES[region]) {
    return { invalidRegion: true };
  }

  const errors: ValidationErrors = {};

  if (!city || !CITIES[region].some(item => item.code === city)) {
    errors['invalidCity'] = true;
  }

  if (!DELIVERIES[region].some(item => item.code === delivery)) {
    errors['invalidDelivery'] = true;
  }

  return Object.keys(errors).length ? errors : null;
};
```

Một validator **không nên gọi `setValue()` để “sửa luôn” control**. Validator được Angular chạy trong quá trình cập nhật validity; nếu nó sửa lại form, có thể gây reentrant updates hoặc vòng phát xạ. Hãy **trả về errors**. Nếu muốn tự reset lựa chọn, làm trong một **handler có chủ ý** như `chooseRegion` ở mục sau.

Validator group-level có lỗi ở `form.errors`, không nhất thiết ở `form.controls.city.errors`. UI và test cần đọc đúng vị trí:

```ts
form.hasError('invalidCity');       // Lỗi ở group.
form.controls.city.hasError('required'); // Chỉ khi field có validator ấy.
```

Khi cần hiển thị lỗi sát field, có thể map lỗi group sang một thông báo cạnh field hoặc dùng validator phù hợp cho từng trường. Không cần liên tục gọi `city.setErrors(...)` từ subscriber của group để nhân bản trạng thái validation.

## 7. Component hoàn chỉnh: dẫn xuất tất cả từ một FormGroup

Mẫu này kết hợp năm trường, danh sách lựa chọn, tổng tiền và validation; chỉ có **một nguồn dữ liệu form**. `vm$` nhận emission từ **parent FormGroup**, đọc snapshot mới nhất sau khi aggregate form cập nhật, rồi gọi hàm thuần.

Các type, constants và helper `OrderInputs`, `OrderVm`, `calculateOrder`, `amountVndValidator`, `locationValidator` đã được định nghĩa ở mục 5–6 và được import từ module nghiệp vụ tương ứng khi tách thành nhiều file.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component
} from '@angular/core';
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule
} from '@angular/forms';
import { map, shareReplay, startWith } from 'rxjs';

@Component({
  selector: 'app-delivery-preferences',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Lựa chọn giao hàng">
      <p>Vùng giao hàng</p>
      <button type="button" (click)="chooseRegion('north')">
        Miền Bắc
      </button>
      <button type="button" (click)="chooseRegion('south')">
        Miền Nam
      </button>

      @if (vm$ | async; as vm) {
        <label>
          Thành phố
          <select [formControl]="form.controls.city">
            <option [ngValue]="null">Chọn thành phố</option>
            @for (option of vm.cityOptions; track option.code) {
              <option [ngValue]="option.code">{{ option.label }}</option>
            }
          </select>
        </label>

        <label>
          Vận chuyển
          <select [formControl]="form.controls.delivery">
            @for (option of vm.deliveryOptions; track option.code) {
              <option [ngValue]="option.code">{{ option.label }}</option>
            }
          </select>
        </label>

        <label>
          Mã ưu đãi
          <select [formControl]="form.controls.coupon">
            <option [ngValue]="'NONE'">Không dùng</option>
            <option [ngValue]="'SAVE10'">SAVE10</option>
          </select>
        </label>

        <p>Tiền hàng: {{ vm.subtotalVnd }} VND</p>
        <p>Giảm giá: {{ vm.discountVnd }} VND</p>
        <p>Sau giảm: {{ vm.afterDiscountVnd }} VND</p>

        @if (vm.shippingVnd !== null) {
          <p>Phí giao: {{ vm.shippingVnd }} VND</p>
          <strong>Tổng: {{ vm.payableVnd }} VND</strong>
        } @else {
          <p>Chọn địa chỉ và phương thức hợp lệ để xem tổng.</p>
        }

        @if (form.hasError('invalidCity')) {
          <p role="alert">Thành phố không thuộc vùng hiện tại.</p>
        }

        <button
          type="button"
          [disabled]="!vm.canSubmit || form.invalid"
          (click)="submit()"
        >
          Tiếp tục
        </button>
      }
    </section>
  `
})
export class DeliveryPreferencesComponent {
  readonly form = new FormGroup({
    region: new FormControl<Region>('north', {
      nonNullable: true
    }),
    city: new FormControl<CityCode | null>(null),
    delivery: new FormControl<Delivery>('standard', {
      nonNullable: true
    }),
    subtotalVnd: new FormControl(320_000, {
      nonNullable: true,
      validators: [amountVndValidator]
    }),
    coupon: new FormControl<Coupon>('SAVE10', {
      nonNullable: true
    })
  }, {
    validators: [locationValidator]
  });

  readonly vm$ = this.form.valueChanges.pipe(
    // Có snapshot cho lần render đầu ngay cả khi user chưa thao tác.
    startWith(this.form.getRawValue()),
    // Đọc parent snapshot thay vì object Partial từ form.value.
    map(() => calculateOrder(this.form.getRawValue())),
    // Nếu template/service có thêm consumer, dùng một derivation.
    shareReplay({ bufferSize: 1, refCount: true })
  );

  chooseRegion(next: Region): void {
    // Một ý định, cập nhật ba control cùng một lần ở group.
    this.form.patchValue({
      region: next,
      city: null,
      delivery: 'standard'
    });
  }

  changeSubtotal(value: number): void {
    this.form.controls.subtotalVnd.setValue(value);
  }

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    const snapshot: OrderInputs = this.form.getRawValue();
    const estimate = calculateOrder(snapshot);

    if (!estimate.canSubmit || estimate.payableVnd === null) {
      return;
    }

    // Ranh giới command: ứng dụng thật dispatch action / gọi owner HTTP.
    // Không xem estimate từ client là số tiền server đã xác nhận.
    this.onValidSnapshot(snapshot);
  }

  private onValidSnapshot(snapshot: OrderInputs): void {
    // Adapter/NgRx action được triển khai ở tầng ứng dụng.
    void snapshot;
  }
}
```

### 7.1. Vì sao chọn `FormGroup.valueChanges` cho ví dụ này?

`chooseRegion` dùng một `form.patchValue({region,city,delivery})`. Angular FormGroup thực hiện cập nhật các child rồi phát event ở parent khi group cập nhật xong (với cấu hình mặc định). Nhờ vậy `vm$` nhận **một snapshot logic** với `city=null` và `delivery='standard'`, không cần ghép ba emission tạm có thể mâu thuẫn từ các child streams.

Mô hình này không phủ nhận `combineLatest`. Khi các trường là **nguồn độc lập ngoài một FormGroup**, hoặc cần kết hợp form với server/state khác, `combineLatest` là công cụ hợp lý. Khi nhiều trường cùng thuộc một form và bạn muốn snapshot của **toàn form**, parent stream thường đơn giản và bớt rủi ro thứ tự hơn.

### 7.2. `AsyncPipe` đảm nhiệm subscription và notification

`AsyncPipe` subscribe `vm$` khi template dùng pipe, đánh dấu Angular kiểm tra view khi giá trị mới tới và unsubscribe khi view bị destroy. Với zoneless, đây là đường notification hợp lệ. Không cần `ngOnInit(){ vm$.subscribe(vm => this.vm=vm); }` chỉ để sao chép view model sang một plain field.

`shareReplay({bufferSize:1,refCount:true})` giúp các consumer của **cùng vm$ instance** chia sẻ một phép dẫn xuất và giá trị cuối; nó không phải cache HTTP bền vững. Một view duy nhất chỉ có một `AsyncPipe` có thể hoạt động tốt ngay cả không có `shareReplay`.

### 7.3. Không nhầm giá ước tính với số tiền server đã chốt

Frontend tính `payableVnd` phục vụ UX. Endpoint đặt hàng cần tự lấy giá, áp dụng coupon, phí vận chuyển, kiểm tra tồn kho và quyền; kết quả cuối có thể khác ước tính. Hãy gửi **ý định và lựa chọn** có schema rõ ràng, không coi một con số trong FormControl là giá trị server bắt buộc chấp nhận.

## 8. Trạng thái trung gian, reset và vòng phản hồi

Một lỗi thường gặp là subscribe hai chiều:

```ts
// PHẢN VÍ DỤ: có thể tạo vòng hoặc emission không cần thiết.
form.controls.region.valueChanges.subscribe(region => {
  form.controls.city.setValue(
    region === 'north' ? 'HN' : 'HCM'
  );
});

form.controls.city.valueChanges.subscribe(city => {
  // Vô tình đổi lại region theo city.
  form.controls.region.setValue(city === 'HN' ? 'north' : 'south');
});
```

Các callback có thể lần lượt kích hoạt nhau. Dù cùng giá trị không đổi theo một số rule, Angular Forms có thể vẫn emit khi `setValue` được gọi; không dựa vào một vòng “may tự dừng”.

### 8.1. Ba phương án thay thế

**Phương án A — diễn giải lựa chọn hợp lệ thay vì tự sửa:**

```ts
const validCity$ = form.valueChanges.pipe(
  startWith(form.getRawValue()),
  map(() => {
    const { region, city } = form.getRawValue();
    return city !== null &&
      CITIES[region].some(option => option.code === city);
  })
);
```

Giữ lại city cũ nhưng cho form invalid; user tự chọn lại.

**Phương án B — một handler đặt trạng thái mới nhất quán:**

```ts
function chooseRegion(next: Region): void {
  form.patchValue({
    region: next,
    city: null,
    delivery: 'standard'
  });
}
```

Đây là cách dùng trong component đầy đủ. Không tạo emission riêng cho từng `city.setValue` để nghe rồi thay vùng ngược.

**Phương án C — trường phụ thuộc là state riêng có thể chỉnh:**

Nếu dự án dùng Signals và cần giá trị **vừa phụ thuộc danh sách khả dụng vừa cho phép người dùng sửa**, có thể cân nhắc `linkedSignal` (API tùy phiên bản), nhưng tránh giữ một FormControl và một writable Signal **cùng làm source of truth** cho `city` rồi đồng bộ hai chiều bằng hai effect.

### 8.2. `emitEvent:false` là công cụ chính xác, không phải cách chữa mọi vòng

```ts
form.controls.city.setValue(null, { emitEvent: false });
```

Điều này tránh phát `valueChanges`/`statusChanges` của thao tác ấy. Nó phù hợp trong một quy trình cập nhật hàng loạt được thiết kế cẩn thận, **nhưng** mọi pipeline/view model dựa vào emission có thể **không biết** giá trị city đã đổi.

Nếu cần atomic update cho ba control, thường nên gọi `form.patchValue({...})` **một lần với emitEvent mặc định** như ví dụ hoàn chỉnh, thay vì gọi `emitEvent:false` nhiều chỗ rồi quên phát cập nhật cuối.

### 8.3. Lỗi “subscribe rồi set lại chính nguồn”

```ts
// PHẢN VÍ DỤ nếu người dùng nhập string và code tự ghi lại liên tục:
form.controls.coupon.valueChanges.subscribe(value => {
  form.controls.coupon.setValue(value.trim().toUpperCase());
});
```

Cách xử lý tốt hơn:

- Chuẩn hóa ngay trong event handler của input khi có yêu cầu UX rõ.
- Hoặc chỉ **dẫn xuất giá trị đã chuẩn hóa** bằng `map(value => value.trim().toUpperCase())` nếu không cần ghi ngược control.
- Nếu bắt buộc ghi vào control, so sánh với giá trị hiện tại và xác định rõ `emitEvent`/validation; đừng tạo logic hai chiều không kiểm thử.

`distinctUntilChanged` chỉ ngăn emission lặp **ở phía downstream của nơi đặt operator**; nó không làm một callback `setValue` bên trong subscription trở nên thuần hoặc tự giải quyết một vòng ghi.

## 9. Validation phụ thuộc nhiều trường và trạng thái `PENDING`

Tính lựa chọn hợp lệ và quyết định **cho phép submit** là hai trách nhiệm liên quan nhưng không hoàn toàn giống nhau.

- **Pure derivation**: tính `cityOptions`, `deliveryOptions`, `shipping`, `payable`.
- **Synchronous validation**: xác định vùng/thành phố, delivery hoặc subtotal sai.
- **Asynchronous validation**: kiểm tra mã ưu đãi/địa chỉ với server nếu hợp đồng yêu cầu, có thể ở trạng thái `PENDING`.
- **Submit policy**: không gửi nếu form `INVALID` hoặc `PENDING`; dữ liệu cần được server validate lại.

### 9.1. Khi nào cần `statusChanges` cùng `valueChanges`?

Nếu chỉ tính phí từ giá trị các control, `form.valueChanges` là đủ. Nhưng nếu UI cần đổi trạng thái nút submit khi **async validator** chuyển `PENDING → VALID/INVALID` mà value **không đổi**, phải theo dõi status:

```ts
import { combineLatest, map, startWith } from 'rxjs';

const submissionState$ = combineLatest({
  value: form.valueChanges.pipe(startWith(form.value)),
  status: form.statusChanges.pipe(startWith(form.status))
}).pipe(
  map(() => {
    const snapshot = form.getRawValue();
    const vm = calculateOrder(snapshot);

    return {
      status: form.status, // VALID, INVALID, PENDING, DISABLED.
      vm,
      canSubmit: form.valid && vm.canSubmit
    };
  })
);
```

`form.valid` chỉ true khi status là `VALID`. Trong thời gian `PENDING`, không tự suy rằng đã có kết quả kiểm tra từ server. Đừng dùng `form.invalid === false` làm điều kiện submit duy nhất vì nó cũng có thể false khi form `PENDING` hoặc `DISABLED`.

### 9.2. Cross-field validator nên là hàm thuần

Một validator tốt chỉ đọc values của control đang được validate rồi trả `ValidationErrors|null`. Nó không:

- subscribe HTTP ngay trong synchronous `ValidatorFn`;
- gọi `setValue` trên sibling;
- dispatch NgRx action;
- gửi log/ghi storage;
- đặt side effect trong `computed`.

Async validator dùng `AsyncValidatorFn` trả Promise hoặc Observable kết thúc theo hợp đồng. Với kiểm tra phụ thuộc nhiều trường, đặt validator ở **FormGroup** hoặc tạo một coordinator riêng có key/version rõ ràng; test cần bao gồm response cũ và trạng thái `PENDING`. Không để một request lỗi khiến form mắc kẹt ở `PENDING` không có fallback.

### 9.3. `updateOn: 'change' | 'blur' | 'submit'` ảnh hưởng thời điểm phát

```ts
const email = new FormControl('', {
  nonNullable: true,
  updateOn: 'blur'
});
```

Với `updateOn:'blur'`, việc người dùng **gõ** chưa nhất thiết cập nhật model/form value và các pipeline phụ thuộc cho tới khi blur. `updateOn:'submit'` hoãn cập nhật theo form submit, trong khi một lệnh `setValue` qua code có hành vi programmatic riêng.

Đừng viết test cho form `updateOn:'blur'` rồi giả định mỗi ký tự gõ phải tạo một `valueChanges`. Nếu feature cần gợi ý sống, chọn đúng hook hoặc lấy sự kiện input có chủ đích thay vì chờ một behavior không thuộc cấu hình.

## 10. Phụ thuộc bất đồng bộ: lựa chọn từ HTTP theo nhiều trường

Các bảng `CITIES` và `DELIVERIES` trong ví dụ có thể nằm trên server: phương thức vận chuyển thực tế phụ thuộc **vùng, thành phố và mã bưu chính**. Khi người dùng đổi các trường này liên tục, không được để response cũ cập nhật danh sách của lựa chọn mới.

Giả sử backend có endpoint:

```text
GET /api/delivery-options?region=north&city=HN&postalCode=10000

Response:
{ "options": [{ "code": "standard", "label": "Giao thường" }] }
```

Một key request phải chứa **tất cả tham số ảnh hưởng tới kết quả**. Với dịch vụ yêu cầu đăng nhập, backend/cache còn phải phân biệt auth scope/tenant và quyền. Không bao giờ dựa vào UI dropdown để bỏ kiểm tra quyền tại server.

### 10.1. Model trạng thái HTTP rõ ràng

```ts
interface RemoteDeliveryOption {
  code: string;
  label: string;
}

interface RemoteDeliveryResponse {
  options: readonly RemoteDeliveryOption[];
}

type DeliveryLookupState =
  | { kind: 'incomplete' }
  | { kind: 'loading'; key: string }
  | {
      kind: 'success';
      key: string;
      options: readonly RemoteDeliveryOption[];
    }
  | { kind: 'error'; key: string };
```

`success([])` nghĩa là server trả **danh sách rỗng hợp lệ**, khác với chưa chọn thành phố hoặc lỗi HTTP.

### 10.2. `switchMap` cho request GET phụ thuộc trường

```ts
import {
  Component,
  Injectable,
  inject
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  FormControl,
  FormGroup
} from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

@Injectable({ providedIn: 'root' })
export class DeliveryLookupApi {
  private readonly http = inject(HttpClient);

  lookup(region: Region, city: CityCode, postalCode: string) {
    return this.http.get<RemoteDeliveryResponse>(
      '/api/delivery-options',
      { params: { region, city, postalCode } }
    );
  }
}

@Component({
  selector: 'app-remote-delivery-lookup',
  standalone: true,
  template: `
    @if (optionsState(); as vm) {
      @if (vm.kind === 'loading') {
        <p>Đang tải phương thức giao...</p>
      } @else if (vm.kind === 'success') {
        <p>Có {{ vm.options.length }} lựa chọn.</p>
      } @else if (vm.kind === 'error') {
        <p role="alert">Không thể tải lựa chọn.</p>
      }
    }
  `
})
export class RemoteDeliveryLookupComponent {
  private readonly api = inject(DeliveryLookupApi);

  readonly form = new FormGroup({
    region: new FormControl<Region>('north', {
      nonNullable: true
    }),
    city: new FormControl<CityCode | null>(null),
    postalCode: new FormControl('', {
      nonNullable: true
    })
  });

  private readonly requestKey$ = this.form.valueChanges.pipe(
    startWith(this.form.getRawValue()),
    map(() => this.form.getRawValue()),
    map(({ region, city, postalCode }) => ({
      region,
      city,
      postalCode: postalCode.trim()
    })),
    distinctUntilChanged((a, b) =>
      a.region === b.region &&
      a.city === b.city &&
      a.postalCode === b.postalCode
    )
  );

  private readonly state$ = this.requestKey$.pipe(
    switchMap(({ region, city, postalCode }) => {
      if (city === null || postalCode.length === 0) {
        return of<DeliveryLookupState>({ kind: 'incomplete' });
      }

      // Key được giữ trong state để tránh nhầm response với scope khác.
      const key = JSON.stringify([region, city, postalCode]);

      return this.api.lookup(region, city, postalCode).pipe(
        map(response => ({
          kind: 'success' as const,
          key,
          options: response.options
        })),
        catchError(() =>
          of<DeliveryLookupState>({ kind: 'error', key })
        ),
        startWith({ kind: 'loading', key } as const)
      );
    })
  );

  readonly optionsState = toSignal(this.state$, {
    initialValue: { kind: 'incomplete' } as DeliveryLookupState
  });
}
```

Tại sao thiết kế này đúng với một luồng **lựa chọn GET**?

1. `FormGroup.valueChanges` cho snapshot sau khi nhóm cập nhật; `startWith` xử lý trạng thái ban đầu.
2. `distinctUntilChanged` chỉ phát khi **key có ý nghĩa** thay đổi, không tạo HTTP lặp vì một field khác của form không liên quan.
3. `switchMap` unsubscribe HTTP A khi key B **được phát**, chuyển về `loading(B)`.
4. `catchError` nằm trong inner, nên request A lỗi không làm các thay đổi form tiếp theo ngừng hoạt động.
5. `toSignal` subscribe một lần theo component injector và cung cấp state cho template.
6. `key` giữ ngữ cảnh trong kết quả; khi cache/NgRx hoặc reducer tham gia, cũng cần guard không nhận response của scope/request cũ.

**Giới hạn hủy:** unsubscribe HTTP phía client không chứng minh server đã dừng tính toán. Tuy nhiên với **GET tìm lựa chọn**, chỉ quan tâm kết quả key mới nhất thường là chính sách phù hợp. Không bê nguyên `switchMap` này sang POST ghi đơn hàng có ý nghĩa bắt buộc xử lý.

### 10.3. Khi nên debounce và khi không nên

Với `postalCode` gõ từng ký tự, có thể debounce một cách có chủ đích để giảm HTTP. Nhưng nếu đặt `debounceTime` **sau toàn bộ `requestKey$`** trước `switchMap`, request cũ có thể còn active trong khoảng debounce chờ giá trị mới.

Một chính sách rõ hơn có thể tách:

- Vùng/thành phố: phản hồi nhanh, hủy request cũ sớm.
- Postal code: chỉ lookup khi đã chuẩn hóa, đủ độ dài hoặc sau một khoảng debounce.
- Key cuối: vẫn bao gồm **mọi trường** ảnh hưởng tới response.
- UI: phân biệt state `editing`/`waiting` với `loading` nếu có debounce.

Không bắt buộc mọi biểu mẫu dùng debounce. Test cần xác minh thời điểm cancellation mà nghiệp vụ yêu cầu, không chỉ số request cuối.

## 11. Signals: lấy view model từ form mà không nhân bản nguồn

Angular Signals phù hợp khi component cần sử dụng `computed`, template có nhiều derived values hoặc chia sẻ trạng thái hiển thị trong phạm vi component. Để đưa `FormGroup.valueChanges` sang Signal, dùng `toSignal` **một lần**:

```ts
import { Component, computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  FormControl,
  FormGroup
} from '@angular/forms';
import { map, startWith } from 'rxjs';

@Component({
  selector: 'app-form-summary',
  standalone: true,
  template: '<p>Tổng: {{ payable() }} VND</p>'
})
export class FormSummaryComponent {
  readonly form = new FormGroup({
    subtotalVnd: new FormControl(320_000, {
      nonNullable: true
    }),
    coupon: new FormControl<Coupon>('SAVE10', {
      nonNullable: true
    })
  });

  private readonly raw = toSignal(
    this.form.valueChanges.pipe(
      startWith(this.form.getRawValue()),
      map(() => this.form.getRawValue())
    ),
    { requireSync: true }
  );

  readonly discount = computed(() => {
    const { subtotalVnd, coupon } = this.raw();
    return coupon === 'SAVE10' && subtotalVnd >= 200_000
      ? Math.floor(subtotalVnd * 0.10)
      : 0;
  });

  readonly payable = computed(() =>
    this.raw().subtotalVnd - this.discount()
  );
}
```

`startWith` làm Observable emit **đồng bộ khi subscribe**, nên `requireSync:true` phù hợp **trong ví dụ này**. Không dùng `requireSync` cho HTTP hoặc `Subject` chưa phát ngay. `toSignal` gắn subscription với injection context tạo nó; thường tự dọn khi component bị hủy.

### 11.1. Vì sao không dùng hai chiều effect?

```ts
// PHẢN VÍ DỤ: hai nguồn writable nhân bản cho cùng một thông tin.
readonly couponSignal = signal<Coupon>('NONE');

constructor() {
  effect(() => {
    this.form.controls.coupon.setValue(this.couponSignal());
  });

  this.form.controls.coupon.valueChanges.subscribe(coupon => {
    this.couponSignal.set(coupon);
  });
}
```

Đây là vòng `Signal → FormControl → Signal`, có thể phát cập nhật lặp và khó phân biệt ai là owner. Trong biểu mẫu này, **FormControl là nguồn**, còn `toSignal` chỉ cung cấp cách đọc dẫn xuất. Nếu ứng dụng bắt đầu từ Signal owner, hãy thiết kế adapter nhập liệu với **một chiều cập nhật có chủ ý** thay vì hai effect tự đồng bộ lẫn nhau.

### 11.2. Form events và `toObservable` có ngữ nghĩa khác nhau

`FormControl.valueChanges` phản ánh các event mà Angular Forms đã emit. `toObservable(signal)` phản ánh **snapshot Signal sau Angular effect stabilization** và có thể gộp nhiều lần `Signal.set` trong cùng lượt. Đừng chuyển chuỗi command submit bắt buộc xử lý đủ qua một Signal rồi `toObservable` và kỳ vọng mỗi lệnh đều được giữ.

Nếu người dùng click “Lưu” nhiều lần và mỗi lệnh là nghiệp vụ độc lập, dùng event stream/NgRx Actions; dùng `computed` để hiển thị state hiện tại, không dùng nó làm queue.

### 11.3. Tránh hai subscription HTTP khi đã có một bridge

```ts
// PHẢN VÍ DỤ nếu request$ lạnh:
readonly first = toSignal(this.api.loadOptions(), {
  initialValue: null
});
readonly second = toSignal(this.api.loadOptions(), {
  initialValue: null
});
// Có thể gửi hai HTTP requests.
```

Tạo một Signal hoặc share Observable đúng scope nếu có nhiều consumer. Với `shareReplay`, xác định `refCount`, cache key theo query/auth scope và policy invalidation. Một `shareReplay(1)` đặt nhầm ở root có thể giữ lựa chọn của user/tenant cũ.

## 12. Subscription, teardown và thay đổi thứ tự

### 12.1. Khi nào dùng `takeUntilDestroyed`?

`AsyncPipe` và `toSignal` thường tự quản lý subscription ở đúng scope của chúng. Nếu cần `subscribe` thủ công vì side effect ngoài template:

```ts
import {
  DestroyRef,
  inject
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { tap } from 'rxjs';

// Trong một component có form và vm$:
private readonly destroyRef = inject(DestroyRef);

constructor() {
  this.vm$.pipe(
    tap(vm => this.analytics.record('form_estimate', {
      available: vm.canSubmit
    })),
    takeUntilDestroyed(this.destroyRef)
  ).subscribe();
}
```

Ví dụ giả định `analytics` là một adapter đã được inject. Với telemetry thật, cần sự đồng ý của người dùng, không log thông tin nhạy cảm và không coi mỗi emission là một event audit chính xác. Khi chỉ render dữ liệu, **không cần subscribe thủ công**.

### 12.2. Teardown sau `switchMap`

```ts
this.form.valueChanges.pipe(
  map(() => this.form.getRawValue()),
  switchMap(raw => this.api.lookup(raw.region, raw.city)),
  takeUntilDestroyed(this.destroyRef)
).subscribe(result => this.useResult(result));
```

`takeUntilDestroyed` đặt **sau flattening** để đóng cả outer và inner hiện hành khi component destroy. Nếu đặt trước `switchMap`, outer complete lúc destroy nhưng inner hiện hành có thể được giữ tới lúc nó complete. Nếu dùng `toSignal` đúng component injection context, subscription outer/inner sẽ được dọn theo mặc định, không phải thêm `takeUntilDestroyed` chỉ để lặp cleanup.

### 12.3. API ngoài Angular phải có owner

Một callback bên ngoài có thể gọi `form.patchValue` bất kỳ lúc nào. Điều đó tạo emission FormGroup nếu `emitEvent` mặc định, nhưng code mở listener/WebSocket phải dọn riêng bằng `DestroyRef` hoặc teardown Observable tương ứng. Đừng để API trả response cũ cho component đã destroy rồi cố gọi `detectChanges()` trên view không còn tồn tại.

## 13. Kiểm thử hàm thuần và giá trị tính toán

Trước khi mount component, kiểm thử hàm `calculateOrder` như một business transformation. Không cần HTTP, Angular TestBed hay timer.

### 13.1. Bảng cases

| Snapshot | Discount | Shipping | Payable | Hợp lệ? |
| --- | --- | --- | --- | --- |
| Bắc / HN / thường / 320.000 / SAVE10 | 32.000 | 25.000 | **313.000** | Có |
| Nam / HCM / thường / 320.000 / SAVE10 | 32.000 | 20.000 | **308.000** | Có |
| Bắc / HP / nhanh / 320.000 / SAVE10 | 32.000 | 50.000 | **338.000** | Có |
| Bắc / HN / thường / 600.000 / SAVE10 | 60.000 | 0 | **540.000** | Có |
| Bắc / HN / thường / 199.999 / SAVE10 | 0 | 25.000 | **224.999** | Có |
| Nam / HN / thường / 320.000 / SAVE10 | 32.000 | — | — | **Không** |
| Nam / HCM / nhanh / 320.000 / SAVE10 | 32.000 | — | — | **Không** |
| Bắc / chưa chọn city / thường / 320.000 / SAVE10 | 32.000 | — | — | **Không** |

### 13.2. Unit test hàm thuần

```ts
describe('calculateOrder', () => {
  const base: OrderInputs = {
    region: 'north',
    city: 'HN',
    delivery: 'standard',
    subtotalVnd: 320_000,
    coupon: 'SAVE10'
  };

  it('tính giảm giá và ship ở miền Bắc', () => {
    const vm = calculateOrder(base);

    expect(vm.discountVnd).toBe(32_000);
    expect(vm.afterDiscountVnd).toBe(288_000);
    expect(vm.shippingVnd).toBe(25_000);
    expect(vm.payableVnd).toBe(313_000);
    expect(vm.canSubmit).toBeTrue();
  });

  it('miễn phí ship thường sau giảm từ 500.000', () => {
    const vm = calculateOrder({
      ...base,
      subtotalVnd: 600_000
    });

    expect(vm.discountVnd).toBe(60_000);
    expect(vm.shippingVnd).toBe(0);
    expect(vm.payableVnd).toBe(540_000);
  });

  it('không báo tổng hợp lệ khi cặp vùng-thành phố sai', () => {
    const vm = calculateOrder({
      ...base,
      region: 'south',
      city: 'HN'
    });

    expect(vm.validCity).toBeFalse();
    expect(vm.shippingVnd).toBeNull();
    expect(vm.payableVnd).toBeNull();
    expect(vm.canSubmit).toBeFalse();
  });

  it('không cho chọn giao nhanh nếu vùng không hỗ trợ', () => {
    const vm = calculateOrder({
      ...base,
      region: 'south',
      city: 'HCM',
      delivery: 'express'
    });

    expect(vm.validDelivery).toBeFalse();
    expect(vm.canSubmit).toBeFalse();
  });

  it('không chấp nhận số tiền âm hoặc không phải số hữu hạn', () => {
    expect(calculateOrder({
      ...base,
      subtotalVnd: -1
    }).canSubmit).toBeFalse();

    expect(calculateOrder({
      ...base,
      subtotalVnd: Number.NaN
    }).canSubmit).toBeFalse();
  });
});
```

Nếu quy tắc giảm giá đổi, test hàm thuần chỉ cần thay theo policy mới. Không dùng một `effect` để ghi sẵn `discountVnd` thành writable FormControl rồi test đồng bộ hai chiều.

## 14. Test RxJS: phát ban đầu, kết hợp từng trường và emission cuối

### 14.1. `combineLatest` cần đủ nguồn

```ts
import { Subject, combineLatest, startWith } from 'rxjs';

it('combineLatest phát từ giá trị ban đầu và phản ánh nguồn mới nhất', () => {
  const region = new Subject<Region>();
  const delivery = new Subject<Delivery>();

  const values: string[] = [];

  const sub = combineLatest([
    region.pipe(startWith('north' as Region)),
    delivery.pipe(startWith('standard' as Delivery))
  ]).subscribe(([r, d]) => values.push(r + '/' + d));

  expect(values).toEqual(['north/standard']);

  region.next('south');
  delivery.next('express');

  expect(values).toEqual([
    'north/standard',
    'south/standard',
    'south/express'
  ]);

  sub.unsubscribe();
});
```

Test này cố tình cho ra một tuple cuối **không hợp lệ** theo business rule demo. Đó là lý do cần validation và không tự gửi HTTP khi `combineLatest` nhận một tổ hợp trường chưa được chuẩn hóa.

### 14.2. Không có `startWith` thì chờ đủ nguồn

```ts
it('combineLatest không phát nếu một control stream chưa emit', () => {
  const a = new Subject<string>();
  const b = new Subject<string>();

  const observed: string[] = [];
  const sub = combineLatest([a, b]).subscribe(([x, y]) => {
    observed.push(x + y);
  });

  a.next('A');
  expect(observed).toEqual([]);

  b.next('B');
  expect(observed).toEqual(['AB']);

  sub.unsubscribe();
});
```

### 14.3. Marble test cho combineLatest

```ts
import { TestScheduler } from 'rxjs/testing';
import { combineLatest, map } from 'rxjs';

it('ghi rõ thứ tự emission khi hai trường đổi ở các frame', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const region$ = hot('a---b---|', {
      a: 'north',
      b: 'south'
    });

    const delivery$ = hot('--x---y-|', {
      x: 'standard',
      y: 'express'
    });

    const text$ = combineLatest([region$, delivery$]).pipe(
      map(([r, d]) => r + ':' + d)
    );

    expectObservable(text$).toBe('--p-q-r-|', {
      p: 'north:standard',
      q: 'south:standard',
      r: 'south:express'
    });
  });
});
```

Timeline: `region` phát tại frame 0; `delivery` lần đầu tại frame 2 nên output `p` xuất hiện frame 2; region đổi tại frame 4 cho `q`; delivery đổi tại frame 6 cho `r`; hai nguồn complete tại frame 8, output complete frame 8. Test này kiểm tra **RxJS thuần**, không tự kiểm tra lịch change detection của Angular.

## 15. TestBed: reset nhiều trường nhất quán và validation

`DeliveryPreferencesComponent` ở mục 7 dùng `form.patchValue` một lần, nên có thể kiểm tra snapshot group, trạng thái validator và DOM.

### 15.1. Reset city khi đổi vùng

```ts
import { TestBed } from '@angular/core/testing';
import { DeliveryPreferencesComponent } from './delivery-preferences';

it('đổi vùng reset city và giữ delivery hợp lệ', async () => {
  const fixture = TestBed.createComponent(
    DeliveryPreferencesComponent
  );
  await fixture.whenStable();

  const component = fixture.componentInstance;

  component.form.controls.city.setValue('HN');
  await fixture.whenStable();

  expect(component.form.valid).toBeTrue();

  component.chooseRegion('south');
  await fixture.whenStable();

  expect(component.form.getRawValue()).toEqual({
    region: 'south',
    city: null,
    delivery: 'standard',
    subtotalVnd: 320_000,
    coupon: 'SAVE10'
  });

  expect(component.form.hasError('invalidCity')).toBeTrue();
  expect(component.form.valid).toBeFalse();

  component.form.controls.city.setValue('HCM');
  await fixture.whenStable();

  expect(component.form.valid).toBeTrue();
  expect(fixture.nativeElement.textContent)
    .toContain('308000 VND');

  fixture.destroy();
});
```

Nếu test chỉ đọc `form.controls.region.value` mà không kiểm tra `city`/`delivery` và group validity, bug giữ thành phố cũ sau khi đổi vùng dễ bị bỏ sót.

### 15.2. Parent stream phát một snapshot cho patch group

```ts
it('patchValue của group phát một aggregate value event', () => {
  const fixture = TestBed.createComponent(
    DeliveryPreferencesComponent
  );

  const component = fixture.componentInstance;
  const observed: OrderInputs[] = [];

  const sub = component.form.valueChanges.subscribe(() => {
    observed.push(component.form.getRawValue());
  });

  component.chooseRegion('south');

  expect(observed.length).toBe(1);
  expect(observed[0].region).toBe('south');
  expect(observed[0].city).toBeNull();
  expect(observed[0].delivery).toBe('standard');

  sub.unsubscribe();
  fixture.destroy();
});
```

Với từng `form.controls.region.valueChanges` và `form.controls.city.valueChanges` riêng rẽ, một lần `patchValue` có thể tạo nhiều child events. Không được mặc định `combineLatest` của chúng cũng chỉ phát một snapshot.

### 15.3. `emitEvent:false` không cập nhật một Observable VM đã subscribe

```ts
it('emitEvent false không phát sang pipeline valueChanges', () => {
  const fixture = TestBed.createComponent(
    DeliveryPreferencesComponent
  );

  const component = fixture.componentInstance;
  const observed: OrderVm[] = [];

  const sub = component.vm$.subscribe(vm => observed.push(vm));
  const before = observed.length;

  component.form.controls.subtotalVnd.setValue(
    600_000,
    { emitEvent: false }
  );

  expect(component.form.getRawValue().subtotalVnd).toBe(600_000);
  expect(observed.length).toBe(before);

  sub.unsubscribe();
  fixture.destroy();
});
```

Nếu dùng `toSignal(vm$)`, Signal cũng có thể giữ snapshot trước lần patch im lặng. Khi thực sự muốn cập nhật view model, hãy thiết kế một emission có chủ đích; không tự gọi `detectChanges()` để chữa thiếu notification trong pipeline.

### 15.4. Kiểm thử `PENDING` và submit

Trong ứng dụng có async validator, một test nên đặt form vào trạng thái `PENDING` rồi xác nhận **không cho gửi**, cho tới khi validator trả `VALID`. Test chỉ dùng `form.invalid` có thể sai vì `PENDING` không đồng nghĩa `INVALID`. Trong handler submit, dùng điều kiện `form.valid`, không chỉ “không invalid”, và phân loại lỗi 422/409 từ backend sau khi gửi.

## 16. HttpTestingController: phụ thuộc key và response đến muộn

Phần tính lựa chọn cục bộ dùng hàm thuần; phần HTTP ở mục 10 cần test riêng để không đoán thời gian mạng. Có thể kiểm tra ngữ nghĩa `switchMap` bằng một `Subject` key phát trực tiếp; TestBed của `toSignal` và FormGroup được kiểm riêng như những tầng khác.

### 16.1. Test hủy request GET A khi B đến

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

it('lookup key B hủy request A và chỉ nhận dữ liệu B', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);

  const key$ = new Subject<string>();
  const seen: unknown[] = [];

  const sub = key$.pipe(
    switchMap(key =>
      http.get('/api/delivery-options', {
        params: { key }
      })
    )
  ).subscribe(value => seen.push(value));

  key$.next('A');
  const reqA = httpMock.expectOne(r =>
    r.url === '/api/delivery-options' &&
    r.params.get('key') === 'A'
  );

  key$.next('B');
  expect(reqA.cancelled).toBeTrue();

  const reqB = httpMock.expectOne(r =>
    r.url === '/api/delivery-options' &&
    r.params.get('key') === 'B'
  );

  reqB.flush({ options: [{ code: 'standard', label: 'B' }] });

  expect(seen).toEqual([
    { options: [{ code: 'standard', label: 'B' }] }
  ]);

  sub.unsubscribe();
  httpMock.verify({ ignoreCancelled: true });
});
```

Test này chứng minh **HTTP inner cancellation**, không chứng minh Angular DOM đã render hay chính sách coalescing của `toObservable`. Với pipeline trong `RemoteDeliveryLookupComponent`, bổ sung một test component phát giá trị form và đọc `optionsState()`/DOM sau `fixture.whenStable()` theo phiên bản Angular thực tế.

### 16.2. Nếu B lỗi, event form tiếp theo vẫn phải hoạt động

```ts
import { catchError, map, of, startWith } from 'rxjs';

const state$ = key$.pipe(
  switchMap(key =>
    http.get<RemoteDeliveryResponse>('/api/delivery-options', {
      params: { key }
    }).pipe(
      map(response => ({
        kind: 'success' as const,
        key,
        options: response.options
      })),
      catchError(() =>
        of<DeliveryLookupState>({ kind: 'error', key })
      ),
      startWith({ kind: 'loading', key } as const)
    )
  )
);
```

`catchError` ở inner để một lỗi không làm chết `key$`; nếu đặt ngoài `switchMap` rồi trả `of(...)`, stream tổng thường complete sau fallback và các key về sau không được xử lý. Dùng state riêng cho empty, loading và error, không tự đồng nhất tất cả thành `options:[]`.

### 16.3. Đổi trạng thái theo phiên/tenant

Nếu lựa chọn từ server phụ thuộc tài khoản, chi nhánh, kho, quyền hoặc tenant, request key phải chứa scope ấy và cache cần invalidate khi scope thay đổi. Khi logout phát `null`, đừng lọc mất event logout trước `switchMap` rồi để HTTP của user cũ còn chạy. Không sử dụng danh sách options client để quyết định quyền thực thi giao dịch; backend phải xác minh lại.

## 17. Những sai lầm phổ biến

### 17.1. Kết hợp hai `valueChanges` nhưng quên `startWith`

Form render lần đầu không có lựa chọn vì `combineLatest` còn chờ một trường người dùng chưa động vào. Thêm `startWith(control.value)` cho từng nguồn, hoặc dùng parent FormGroup stream với giá trị khởi tạo.

### 17.2. Đọc `form.value` ngay trong callback con

Parent aggregate value có thể chưa được cập nhật. Đọc trong `form.valueChanges` hoặc xử lý chính giá trị control con được emit và kết hợp thông tin một cách có chủ đích.

### 17.3. Tạo một writable Signal/FormControl cho tổng dẫn xuất

`subtotal` → `discount` → `total` bị copy bằng nhiều subscription và set lại qua lại. Dùng phép tính thuần từ source; chỉ ghi source khi có ý định người dùng.

### 17.4. Vừa patch field vừa subscribe chính field để patch ngược

Có thể tạo vòng emission hoặc trạng thái giữa chừng không hợp lệ. Đặt validator thuần và một handler `chooseRegion` cập nhật các control liên quan với một lần patch group.

### 17.5. `emitEvent:false` rồi tưởng mọi view model đã refresh

Control thực tế đổi nhưng stream `valueChanges` không emit. Test cần kiểm tra cả state form và emission của view model, không chỉ DOM sau `fixture.detectChanges()`.

### 17.6. Không phân biệt disabled và missing

`form.value` có thể bỏ control disabled; `getRawValue` giữ nó nhưng không khiến giá trị được phép submit. Chọn payload theo hợp đồng nghiệp vụ.

### 17.7. Dùng `forkJoin` trên stream sống của form

`valueChanges` thường không complete khi form đang sử dụng, nên forkJoin có thể không phát. Dùng `combineLatest` hoặc parent `valueChanges`.

### 17.8. Gọi HTTP trong `computed`/validator đồng bộ

Mỗi lần tính/validation có thể tạo request mới, khó hủy và dễ vòng phản hồi. Dùng luồng request có owner, `switchMap` và state `loading/success/error`; validator async chỉ dùng khi có hợp đồng kiểm tra tính hợp lệ thực sự.

### 17.9. Response lựa chọn cũ ghi vào form mới

User đổi A → B nhưng response A tới muộn lại thay options của B. Dùng `switchMap`/request key/scope guard; reset lựa chọn lỗi thời chỉ khi có ý định xử lý rõ ràng.

### 17.10. Dùng nhiều `AsyncPipe` trên cùng HTTP lạnh không chia sẻ

Mỗi subscription có thể gửi request mới. Dùng một view model/Signal hoặc `shareReplay` đúng scope, refCount và cache key.

### 17.11. Xem `PENDING` như VALID vì `invalid === false`

Form chưa có kết quả async validator nhưng đã cho submit. Dùng `form.valid`, theo dõi `statusChanges` và test trạng thái pending.

### 17.12. Đánh đồng UI quote và giao dịch server

Client hiển thị tổng ước tính không có nghĩa server chấp nhận giá/coupon/phí. Submit phải qua xác thực, phân quyền và tính lại ở backend.

## 18. Bài thực hành: cấu hình giao hàng phụ thuộc ba trường

Một checkout demo có năm trường:

- `region`: `north` hoặc `south`.
- `city`: HN/HP thuộc north, HCM/CT thuộc south.
- `delivery`: north hỗ trợ standard/express; south chỉ standard.
- `subtotalVnd`: số nguyên VND không âm.
- `coupon`: NONE hoặc SAVE10, giảm 10% khi subtotal từ 200.000 VND.

Phí giao được tính như mục 5: north standard 25.000, north express 50.000, south standard 20.000; miễn phí standard khi **sau giảm** đạt ít nhất 500.000, phí 0 nếu đơn hợp lệ có số tiền sau giảm bằng 0.

### 18.1. Tình huống

Bắt đầu với `north/HN/standard`, `subtotal=320.000`, `coupon=SAVE10`. Người dùng thực hiện các bước:

| Bước | Thao tác |
| --- | --- |
| T0 | Render form lần đầu, chưa có người dùng thay đổi |
| T1 | Chọn `south` bằng một handler cũng reset city và delivery |
| T2 | Chọn thành phố `HCM` |
| T3 | Thay subtotal thành `600.000`, giữ SAVE10 |
| T4 | Chọn `north`, city reset về null |
| T5 | Chọn `HP` và chọn `express` |
| T6 | Submit một snapshot hợp lệ |

Một biến thể HTTP: danh sách phương thức giao theo vùng/thành phố được tải từ server. User chọn A rồi B khi A chưa trả; response A tới muộn sau B.

### 18.2. Câu hỏi

1. Vẽ đồ thị phụ thuộc giữa năm FormControl, danh sách options, discount, phí giao và total; xác định node nào **không nên writable**.
2. Viết `combineLatest` của `region.valueChanges` và `delivery.valueChanges`, có emission ban đầu dù user chưa thao tác.
3. Giải thích vì sao parent `FormGroup.valueChanges` phù hợp hơn ghép control con nếu `chooseRegion` cần reset ba giá trị trong một hành động.
4. Với T0–T6, tính **discount, shipping và payable** ở những bước hợp lệ; nêu bước nào chưa thể submit.
5. Viết group-level validator cho cặp vùng/thành phố và phương thức giao, không gọi `setValue` bên trong validator.
6. Cho biết điều gì xảy ra nếu reset city bằng `{emitEvent:false}` nhưng không tạo emission mới từ parent.
7. Nếu người dùng nhập postal code cần gọi HTTP, nên dùng `switchMap` hay `concatMap` và vì sao? Xử lý response cũ và lỗi ở đâu?
8. Viết tối thiểu năm test: giá trị tính thuần; combineLatest emission đầu; reset city và validation; `emitEvent:false`; HTTP A→B cancel; một test `PENDING` nếu có async validator.
9. Nếu khu vực/giá cước phụ thuộc tenant, request key và cache phải gắn thêm dữ kiện nào?
10. Khi submit, client có quyền tự quyết định tổng tiền chính thức hay không?

### 18.3. Tự đối chiếu

| Bước | Hợp lệ? | Discount | Shipping | Payable |
| --- | --- | --- | --- | --- |
| T0: north/HN/standard, 320.000, SAVE10 | Có | 32.000 | 25.000 | **313.000 VND** |
| T1: south, city=null, standard | Không | 32.000 | Không tính | Không tính |
| T2: south/HCM/standard, 320.000 | Có | 32.000 | 20.000 | **308.000 VND** |
| T3: south/HCM/standard, 600.000 | Có | 60.000 | 0 | **540.000 VND** |
| T4: north, city=null, standard | Không | 60.000 | Không tính | Không tính |
| T5: north/HP/express, 600.000 | Có | 60.000 | 50.000 | **590.000 VND** |
| T6: submit | Có nếu form không PENDING/INVALID | Giữ snapshot T5 | 50.000 | **590.000 VND ước tính** |

**Kiến trúc đúng:** FormControls là nguồn đầu vào; `cityOptions`, `deliveryOptions`, `discount`, `shipping` và `payable` là giá trị dẫn xuất thuần. `chooseRegion` có thể gọi một `form.patchValue({region,city:null,delivery:'standard'})`. Cross-field validator vẫn bắt cặp city/delivery sai khi form bị patch từ nguồn khác.

**Kết hợp stream:** `combineLatest` với `startWith` cho output ban đầu; parent `FormGroup.valueChanges`/`getRawValue()` phù hợp cho snapshot logic cả nhóm sau một patch. `emitEvent:false` không tự cập nhật VM stream; không dùng nó chỉ để làm vòng phản hồi “biến mất” nếu pipeline vẫn cần nhận thay đổi.

**HTTP:** `switchMap` đúng cho GET tìm phương thức giao của key hiện hành, hủy subscription A khi B đến; `catchError` ở inner giữ outer form stream sống. Nếu endpoint thay đổi đơn hàng (POST/PATCH), phải chọn flattening theo hợp đồng mutation thay vì mặc định switchMap.

**Server:** mọi giá, coupon, phí và quyền cần được backend xác minh lại. Scope theo user/tenant/permission phải nằm trong request/caching policy khi ảnh hưởng tới data.

## 19. Checklist và nguồn tham khảo

Trước khi chốt một biểu mẫu nhiều trường, hãy kiểm tra:

- Đã xác định **nguồn sự thật** và **giá trị dẫn xuất**; không nhân bản total/options thành nhiều writable state?
- Có dùng typed controls và biểu diễn giá trị “chưa chọn” bằng `null`/union rõ ràng?
- Khi dùng `combineLatest`, mọi nguồn `valueChanges` đã có `startWith` hoặc emission ban đầu cần thiết?
- Đã phân biệt `combineLatest`, `withLatestFrom`, `zip` và `forkJoin` theo nghĩa phát/complete?
- Nếu nhiều child cùng thay trong một hành động, đã cân nhắc parent `FormGroup.valueChanges` để có snapshot nhất quán?
- Có đọc `form.value` trong callback `child.valueChanges` và có thể gặp parent stale không?
- Danh sách lựa chọn có được dẫn xuất từ vùng/đầu vào thay vì subscribe rồi copy state?
- Cặp vùng–thành phố, vùng–delivery có validator và test cả nguồn programmatic?
- Handler thay vùng có reset phụ thuộc theo một policy rõ ràng, không xóa dữ liệu người dùng ngoài ý muốn?
- Có dùng `emitEvent:false` và vô tình khiến VM/Signal stale không?
- Có phân biệt `form.value` (có thể Partial) và `form.getRawValue` (gồm disabled) khi dựng payload?
- Có theo dõi `statusChanges` nếu async validator có thể đổi `PENDING` thành `VALID/INVALID` mà value không đổi?
- `updateOn` được cấu hình phù hợp nhịp cập nhật dự kiến?
- HTTP lựa chọn phụ thuộc nhiều trường có request key chứa đủ tham số, `switchMap`, `catchError` inner và state loading/error?
- Có dùng `toSignal` đúng một lần hoặc `AsyncPipe`, quản lý subscription theo vòng đời component?
- Có test response cũ, teardown, lỗi API và scope user/tenant/permission không?
- Nếu dùng Signals bên cạnh form, có tránh đồng bộ hai chiều qua effect/subscription gây vòng không?
- Kết quả hiển thị có được ghi rõ là **ước tính** và được backend tính lại khi submit?
- Có unit test hàm thuần, test RxJS emission và test Angular DOM/validation ở đúng từng tầng?

### Tài liệu chính thức

- [Angular — Reactive forms](https://angular.dev/guide/forms/reactive-forms).
- [Angular — Strictly typed reactive forms](https://angular.dev/guide/forms/typed-forms).
- [Angular — FormControl API](https://angular.dev/api/forms/FormControl).
- [Angular — FormGroup API](https://angular.dev/api/forms/FormGroup).
- [Angular — AbstractControl: valueChanges, events, statusChanges](https://angular.dev/api/forms/AbstractControl).
- [Angular — Reactive Forms validation](https://angular.dev/guide/forms/form-validation).
- [Angular — RxJS interoperability với Signals](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest).
- [RxJS — withLatestFrom](https://rxjs.dev/api/operators/withLatestFrom).

**Ghi nhớ:** trong Reactive Forms, nhiều trường có thể cùng quyết định một lựa chọn, validator hoặc tổng tiền. `combineLatest` kết hợp **emission gần nhất** của các nguồn và thường cần `startWith`; `FormGroup.valueChanges` giúp lấy **snapshot nhóm** sau khi parent cập nhật. Để tránh vòng và state sai, giữ FormControl làm nguồn đầu vào, đặt phép tính trong hàm thuần/`computed`, dùng validator để nhận diện tổ hợp sai và handler để reset có chủ đích. Với lựa chọn tải từ server, dùng `switchMap` cho GET mới nhất, xử lý lỗi và teardown đúng scope, rồi kiểm thử cả giá trị, thứ tự và request cũ đến muộn.
