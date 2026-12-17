# Tính lazy, memoization và điều kiện tính lại

Trong Angular, một Signal lưu giá trị nguồn, còn một giá trị dẫn xuất thường được tính từ các Signal khác: tổng giỏ hàng, số sản phẩm phù hợp bộ lọc, trạng thái hợp lệ của biểu mẫu hoặc bản ghi đang chọn. Khi dữ liệu nguồn thay đổi liên tục, không nên tính lại mọi phép biến đổi mỗi khi ứng dụng chạy change detection. Angular cung cấp **`computed`** để suy ra giá trị theo cơ chế **lazy (chỉ tính khi được đọc), memoization (nhớ kết quả) và theo dõi dependency động**.

Bài thuộc chương **Giá trị dẫn xuất** của module `ANGULAR_REACTIVE_PROGRAMMING`: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ta cũng phân biệt `computed` với **`linkedSignal`** — giá trị vừa được dẫn xuất, vừa cho phép người dùng chỉnh sửa — và với các công cụ như `toSignal`, `effect` và NgRx selector.

**Kết quả mong đợi:** giải thích chính xác khi nào một `computed` chạy lần đầu, khi nào chỉ trả giá trị cache, khi nào bị đánh dấu cần tính lại, dependency nào thật sự được theo dõi, và vì sao một thay đổi upstream không nhất thiết tạo một lần tính hoặc render downstream.

## 1. Mô hình tư duy: invalidation không đồng nghĩa recomputation

Hãy hình dung chuỗi phản ứng:

```text
Signal nguồn thay đổi
        |
        v
Các consumer phụ thuộc có thể bị đánh dấu "cần cập nhật"
        |
        v
Có ai đọc computed hay không?
       / \
     Không Có
      |     |
      |  computed kiểm tra độ mới dependency / tính lại khi cần
      |     |
      |  Ghi kết quả mới vào cache
      |     |
      |  Trả kết quả cho người đọc
      |
Không phải thực thi hàm tính ngay chỉ vì source.set(...)
```

Có ba khái niệm riêng:

1. **Dependency tracking:** một phép tính phụ thuộc vào những Signal nào được **đọc thực sự trong lần chạy gần nhất** của hàm dẫn xuất?
2. **Invalidation / stale:** dependency thay đổi khiến kết quả đã cache có thể không còn đúng; Angular biết cần kiểm tra lại khi kết quả được yêu cầu.
3. **Recomputation / evaluation:** chạy lại callback của `computed` khi có nhu cầu đọc và cache không còn hợp lệ.

Cơ chế **memoization** giữ giá trị đã tính để các lần đọc lặp lại không chạy callback nếu dependency chưa thay đổi có ý nghĩa. Nó **không** là một Map chứa mọi kết quả cho mọi tổ hợp tham số từng thấy.

Công thức khái niệm:

\[
\mathrm{derived} = f(\mathrm{source}_1, \mathrm{source}_2, \dots)
\]

Nhưng không phải tất cả `source` đều nhất thiết được theo dõi: dependency được xác lập **khi callback chạy**, có thể phụ thuộc điều kiện `if`.

### Một quy tắc quan trọng

**`source.set(next)` không có nghĩa callback `computed` chạy ngay đúng một lần.** Nếu chưa có người đọc, Angular có thể chỉ đánh dấu kết quả cần kiểm tra. Khi nhiều `set` xảy ra trước lần đọc tiếp, callback có thể tính một lần với giá trị hiện tại.

Điều này khác với việc người lập trình tự gọi một hàm:

```ts
function calculateTotal() {
  return items().reduce((sum, item) => sum + item.price, 0);
}

// Mỗi lần gọi calculateTotal() thực sự chạy reduce.
const a = calculateTotal();
const b = calculateTotal();
```

Với `computed`, callback có cache phụ thuộc các Signal đã đọc.

## 2. Chứng minh tính lazy và memoization bằng số lần thực thi

Không cần DOM hay timer để kiểm tra hành vi cốt lõi.

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
let calculations = 0;

const doubled = computed(() => {
  calculations += 1;
  return quantity() * 2;
});

console.log(calculations); // 0: mới tạo computed, chưa đọc.

console.log(doubled());    // 4
console.log(calculations); // 1: lần đọc đầu tiên mới tính.

console.log(doubled());    // 4
console.log(doubled());    // 4
console.log(calculations); // 1: đọc lại giá trị đã cache.

quantity.set(3);
console.log(calculations); // 1: set chưa buộc callback chạy ngay.

console.log(doubled());    // 6
console.log(calculations); // 2: đã cần kết quả mới.

console.log(doubled());    // 6
console.log(calculations); // 2: vẫn dùng cache.
```

Từ ví dụ:

- `computed(...)` khởi tạo một **Signal chỉ đọc** có khả năng dẫn xuất; không thực thi callback ngay lúc tạo.
- `doubled()` là **một lần đọc** giá trị hiện tại, khác `doubled.set(...)`: computed không có API để gán trực tiếp.
- Khi dependency không đổi, các lần đọc lặp lại dùng cache.
- Khi dependency thay đổi rồi có lần đọc mới, Angular xác định cache đã cũ và tính lại.

### 2.1. Nhiều lần `set` trước một lần đọc

```ts
import { computed, signal } from '@angular/core';

const count = signal(0);
let runs = 0;

const triple = computed(() => {
  runs++;
  return count() * 3;
});

triple();                 // runs = 1, kết quả 0.
count.set(1);
count.set(2);
count.set(3);

console.log(runs);        // 1
console.log(triple());    // 9
console.log(runs);        // 2
```

Ở đây không cần chạy hàm ba lần để lần lượt tính `3`, `6`, `9`; lần đọc sau cùng chỉ cần `9`. **Lazy không có nghĩa bỏ mất sự kiện**: `count` là **state hiện tại**, nên chỉ giá trị cuối cùng là cần cho phép dẫn xuất. Nếu nghiệp vụ phải ghi nhận **mỗi lần thanh toán/click**, cần một event stream hoặc action có kiểu, không dùng `computed` làm bộ đếm sự kiện bảo đảm mọi lần phát.

### 2.2. Khi nào vẫn có tính toán?

Nếu template thường xuyên đọc `triple()`, mỗi đợt change detection có thể có lần đọc. Những lần đọc khi cache còn hợp lệ vẫn không chạy lại callback. Tuy nhiên, khi upstream đổi và template cần kết quả, callback sẽ tính lại như bình thường. **Memoization không khiến một phép tính đắt đỏ trở thành miễn phí nếu dependency thực sự thay đổi liên tục.**

## 3. Điều gì được tính là dependency?

Angular tự ghi nhận những Signal được **đọc trong callback đang được theo dõi**:

```ts
import { computed, signal } from '@angular/core';

const unitPrice = signal(100);
const quantity = signal(2);
const discount = signal(10);

const total = computed(() => {
  const gross = unitPrice() * quantity();
  return gross - discount();
});

console.log(total()); // 190
```

`total` đọc ba Signal, nên chúng là các dependency của lần chạy này. Khi giá, số lượng hoặc mức giảm thay đổi theo quy tắc equality, `total` có thể cần tính lại ở lần đọc tiếp theo.

### 3.1. Đọc bên ngoài callback sẽ không tạo dependency của computed

```ts
const unitPrice = signal(100);
const quantity = signal(2);

// LỖI NGỮ NGHĨA: chụp một giá trị thường bên ngoài callback.
const capturedPrice = unitPrice();

const wrongTotal = computed(() => capturedPrice * quantity());

unitPrice.set(200);
console.log(wrongTotal()); // Vẫn phụ thuộc capturedPrice = 100.
```

`wrongTotal` chỉ đọc `quantity()` trong callback; thay đổi `unitPrice` không làm `capturedPrice` tự thay đổi.

Sửa:

```ts
const correctTotal = computed(() => unitPrice() * quantity());
```

Nếu một hàm helper được gọi **bên trong** computed và helper đọc Signal, việc đọc vẫn được ghi nhận trong ngữ cảnh reactive của computed:

```ts
function currentPrice(): number {
  return unitPrice();
}

const derived = computed(() => currentPrice() * quantity());
```

Dependency được quyết định bởi **các lần đọc lúc thực thi**, không phải chỉ nhìn danh sách tên biến trong callback.

### 3.2. Thay đổi không liên quan không làm callback tính lại

```ts
const price = signal(100);
const quantity = signal(2);
const theme = signal('light');

let runs = 0;
const total = computed(() => {
  runs++;
  return price() * quantity();
});

total();            // runs = 1
theme.set('dark');  // theme không được đọc trong callback.
total();

console.log(runs);  // 1
```

Đừng giả định “bất kỳ Signal nào trong component thay đổi thì tất cả computed đều chạy lại”. Angular sử dụng **đồ thị dependency**, không tính lại vô điều kiện mọi giá trị dẫn xuất.

## 4. Dependency động: chỉ nhánh thực sự được đọc mới được theo dõi

Đây là điểm phân biệt Angular computed với cách lập danh sách dependency tĩnh.

```ts
import { computed, signal } from '@angular/core';

const showCount = signal(false);
const count = signal(0);
let evaluations = 0;

const label = computed(() => {
  evaluations++;

  if (!showCount()) {
    return 'Đang ẩn';
  }

  return 'Số lượng: ' + count();
});
```

Quan sát từng bước:

| Hành động | Giá trị `label()` | Dependency được đọc trong lần tính gần nhất |
|---|---|---|
| Lần đầu đọc, `showCount=false` | `'Đang ẩn'` | `showCount` |
| `count.set(1)` rồi đọc lại | Vẫn `'Đang ẩn'`, không cần chạy callback | Vẫn chỉ `showCount` |
| `showCount.set(true)` rồi đọc | `'Số lượng: 1'` | `showCount` và `count` |
| `count.set(2)` rồi đọc | `'Số lượng: 2'` | Cả hai |
| `showCount.set(false)` rồi đọc | `'Đang ẩn'` | Chỉ `showCount` |
| `count.set(3)` rồi đọc | Vẫn `'Đang ẩn'` | `count` không còn là dependency |

Các dependency **có thể được thêm và loại bỏ** khi callback chạy lại. Khi nhánh `if` không đọc `count()`, thay đổi count không còn làm invalidation của `label`.

### Vì sao điều này quan trọng?

- Một màn hình chỉ tính chi tiết khi `expanded() === true` sẽ không phụ thuộc vào danh sách chi tiết trong nhánh thu gọn.
- Một computed dựa vào `selectedItemId` có thể chỉ đọc một phần state khi có item được chọn.
- Việc bật/tắt chế độ lọc có thể làm thay đổi dependency graph.

### Bẫy: quên đọc dependency ở nhánh cần theo dõi

```ts
const filterEnabled = signal(false);
const query = signal('angular');

// KHÔNG nhận query là dependency khi filterEnabled() = false.
const activeQuery = computed(() =>
  filterEnabled() ? query().trim() : ''
);
```

Khi filter tắt, việc đổi query không khiến `activeQuery` tính lại. Đây là **hành vi đúng**, không phải Signal bị lỗi. Khi filter bật trở lại, computed đọc query mới nhất.

Ngược lại, nếu logic **luôn phải phụ thuộc vào query**, hãy đọc query trong mọi nhánh có ý nghĩa:

```ts
const activeQueryAlwaysReads = computed(() => {
  const normalizedQuery = query().trim();
  return filterEnabled() ? normalizedQuery : '';
});
```

Nhưng đừng cố tình đọc thêm dependency chỉ vì muốn callback chạy nhiều hơn; hãy quyết định theo ý nghĩa dữ liệu, không theo mong muốn log.

## 5. Equality: thay đổi Signal và giá trị dẫn xuất có thể bằng nhau

Signals dùng một quy tắc **so sánh bằng nhau** để quyết định giá trị mới có thật sự khác giá trị cũ không. Mặc định, Angular Signals sử dụng so sánh kiểu `Object.is`.

```ts
import { computed, signal } from '@angular/core';

const count = signal(2);
const parity = computed(() => count() % 2 === 0);

console.log(parity()); // true

count.set(4);
console.log(parity()); // true
```

`count` đã đổi từ 2 thành 4, nên `parity` có thể **phải kiểm tra lại tính toán** khi đọc. Nhưng kết quả dẫn xuất vẫn là `true`; không nên đồng nhất **“computed đã tính lại”** với **“giá trị công khai của computed đã thay đổi”**.

Hệ thống có thể tránh làm các consumer sâu hơn cập nhật không cần thiết khi kết quả dẫn xuất giữ nguyên theo equality. Điều này đặc biệt hữu ích với các phép dẫn xuất gom nhiều dữ liệu thành **trạng thái đơn giản** như `isValid`, `isEmpty`, `isEven`.

### 5.1. `signal.set` với giá trị bằng nhau

```ts
const quantity = signal(3);

quantity.set(3);  // Theo equality mặc định, giá trị không đổi.
quantity.set(4);  // Có thay đổi thực sự.
```

Với object/array, cùng tham chiếu được coi là cùng giá trị theo equality mặc định:

```ts
interface Item {
  id: string;
  quantity: number;
}

const items = signal<Item[]>([
  { id: 'P01', quantity: 1 }
]);

// SAI: mutate mảng và đặt lại chính tham chiếu cũ.
const sameArray = items();
sameArray[0].quantity = 2;
items.set(sameArray);
```

Computed đọc `items()` không được thông báo một giá trị mới theo cách cập nhật này. Sửa bằng cập nhật bất biến:

```ts
items.update(old =>
  old.map(item =>
    item.id === 'P01'
      ? { ...item, quantity: 2 }
      : item
  )
);
```

Nguyên tắc này cũng giúp Input OnPush, pure pipe và NgRx selector memoization hoạt động dễ đoán.

### 5.2. Custom equality là công cụ, không phải lối tắt

Có thể khai báo equality cho một computed khi kết quả là object nhưng chỉ một số trường có ý nghĩa cho consumer:

```ts
import { computed, signal } from '@angular/core';

const count = signal(0);

const rounded = computed(
  () => ({ bucket: Math.floor(count() / 10) }),
  {
    equal: (previous, current) =>
      previous.bucket === current.bucket
  }
);
```

Khi count đổi từ 11 sang 12, callback có thể tạo object mới, nhưng `bucket` vẫn là 1. Equality cho phép downstream xem kết quả như chưa đổi nếu hai object tương đương theo **quy tắc đã chọn**.

**Cảnh báo:** không dùng comparator chỉ kiểm tra `id` nếu consumer còn hiển thị `name`, `price` hay `status`. Equality quá rộng có thể cố tình che thay đổi cần thiết, khiến UI nhìn như bị stale. Comparator cũng có chi phí; so sánh sâu toàn bộ cây object trên mọi cập nhật có thể đắt hơn chính phép tính dẫn xuất.

### 5.3. Memoization không phải cache theo mọi tham số

`computed` thường giữ **giá trị cache hiện tại** dựa trên những dependency đã đọc gần nhất. Nếu nguồn lần lượt đổi A → B → A, không nên mặc định nghĩ computed có một Map ghi nhớ kết quả A cũ để bỏ toàn bộ công việc khi quay về A. Nếu cần cache kết quả theo `productId`/query hay request, hãy thiết kế một lớp cache có key rõ ràng.

## 6. `computed` chỉ đọc, `linkedSignal` có thể chỉnh sửa

Một bài toán thường gặp là **giá trị mặc định được dẫn xuất, nhưng người dùng được phép đổi lựa chọn**. Ví dụ danh sách tùy chọn đến từ API, UI chọn phần tử đầu làm mặc định; sau đó người dùng chọn phần tử thứ hai.

Nếu dùng `computed` thuần:

```ts
import { computed, signal } from '@angular/core';

const options = signal(['Mặc định', 'Nhanh', 'Tiết kiệm']);

const selected = computed(() => options()[0]);

console.log(selected()); // 'Mặc định'

// selected.set('Nhanh'); // Lỗi: computed là Signal chỉ đọc.
```

Một `computed` diễn đạt **“giá trị này luôn do công thức quyết định”**, không phải **“giá trị này ban đầu theo công thức nhưng cho phép override”**.

### 6.1. `linkedSignal` kết hợp dẫn xuất và khả năng ghi

`linkedSignal` tạo một **WritableSignal** có giá trị khởi tạo/phụ thuộc nguồn nhưng có thể chỉnh sửa trực tiếp:

```ts
import { linkedSignal, signal } from '@angular/core';

const options = signal<readonly string[]>([
  'Mặc định', 'Nhanh', 'Tiết kiệm'
]);

const selected = linkedSignal(() => options()[0] ?? null);

console.log(selected()); // 'Mặc định'

selected.set('Nhanh');
console.log(selected()); // 'Nhanh': người dùng đã override.

// Nguồn danh sách thay đổi:
options.set(['Mới', 'Khác']);

// Giá trị liên kết được tính lại theo nguồn.
console.log(selected()); // 'Mới'
```

`selected` khác `computed` ở điểm có thể gọi `set`/`update`. Nhưng nó vẫn được liên kết với dependency: **khi nguồn làm giá trị liên kết cần tính lại, override trước đó có thể bị thay thế**.

**Hỏi đúng trước khi dùng:** khi dữ liệu nguồn thay đổi, lựa chọn người dùng có nên bị reset về giá trị mặc định? Nếu đúng, linkedSignal dạng đơn giản rõ ràng. Nếu muốn cố gắng giữ lựa chọn cũ nếu nó vẫn còn hợp lệ, cần chính sách tính lại phù hợp.

### 6.2. Giữ lựa chọn cũ khi vẫn còn trong danh sách

Dạng object của `linkedSignal` cho phép xem nguồn mới và giá trị trước đó:

```ts
import { linkedSignal, signal } from '@angular/core';

interface Option {
  id: string;
  label: string;
}

const options = signal<readonly Option[]>([
  { id: 'standard', label: 'Tiêu chuẩn' },
  { id: 'express', label: 'Nhanh' }
]);

const selectedId = linkedSignal({
  source: options,
  computation: (currentOptions, previous) => {
    const retained = currentOptions.find(
      option => option.id === previous?.value
    );

    return retained?.id ?? currentOptions[0]?.id ?? null;
  }
});

console.log(selectedId()); // 'standard'
selectedId.set('express');

options.set([
  { id: 'express', label: 'Nhanh' },
  { id: 'pickup', label: 'Tự nhận' }
]);

console.log(selectedId()); // 'express': vẫn hợp lệ nên được giữ.

options.set([
  { id: 'pickup', label: 'Tự nhận' }
]);

console.log(selectedId()); // 'pickup': lựa chọn cũ không còn hợp lệ.
```

Trong callback object, `previous?.value` biểu diễn **giá trị linked signal trước đó**. Khi nguồn cập nhật, ta chọn giữ giá trị này nếu vẫn hợp lệ, hoặc dùng lựa chọn đầu tiên/`null` khi danh sách rỗng.

**Điểm thiết kế:** source có thể là mảng HTTP đã được chuyển sang Signal, một tập quyền của user hoặc các tùy chọn theo route. Callback nên **thuần và đồng bộ**, không gọi HTTP hoặc mutate Signal khác để “đồng bộ” state. Nếu options thay đổi quá thường xuyên, hãy quyết định có thực sự cần reset selection trên mỗi lần cập nhật hay không.

### 6.3. Điều kiện tính lại của `linkedSignal`

`linkedSignal` cũng đọc các Signal nguồn trong tính toán và làm việc theo cơ chế dẫn xuất. Điều kiện để nó tính lại liên quan **những Signal nó phụ thuộc**, không phải mọi biến trong component. Một lần `selected.set(...)` là **ghi thủ công** vào linked value; khi source dependency thay đổi có ý nghĩa, hàm liên kết có thể được chạy lại và áp dụng policy của nó.

Đừng dùng linkedSignal thay cho một **event queue** hoặc log hành động người dùng: nó lưu giá trị chọn **hiện tại**, không bảo đảm lưu mọi lần click. Đừng dùng `computed` để reset một Signal writable khác bằng side effect; `linkedSignal` hoặc mô hình state rõ ràng là công cụ phù hợp hơn.

## 7. So sánh `signal`, `computed`, `linkedSignal` và `effect`

| Công cụ | Có thể `set/update` trực tiếp? | Khi nào tính/thực thi? | Vai trò |
|---|---|---|---|
| `signal(initial)` | Có | Người sở hữu chủ động cập nhật | Lưu state nguồn |
| `computed(() => ...)` | Không | **Lazy**, tính khi được đọc và cache cần làm mới | Giá trị dẫn xuất thuần |
| `linkedSignal(() => ...)` | Có | Có liên kết/reactive computation theo nguồn, đồng thời cho phép ghi | Giá trị dẫn xuất **có override** và reset policy |
| `effect(() => ...)` | Không có giá trị trả về để đọc như Signal | Được Angular lên lịch chạy để quan sát thay đổi dependency | Side effect có chủ đích, ví dụ logging hoặc kết nối imperative |
| `toSignal(observable$)` | Thông thường Signal đầu ra chỉ đọc | **Subscribe ngay** vào Observable khi được tạo; cập nhật khi nguồn phát | Cầu nối state bất đồng bộ → Signal |

### 7.1. Không dùng `effect` để tự sao chép state có thể dẫn xuất

Mẫu dễ tạo state thừa:

```ts
const price = signal(100);
const quantity = signal(2);
const total = signal(0);

effect(() => {
  total.set(price() * quantity());
});
```

Cách này dùng side effect để đẩy dữ liệu giữa các Signal, gây thêm trạng thái cần đồng bộ và có thể dẫn đến vòng phản ứng khó hiểu. Với quan hệ thuần `total = price * quantity`, nên viết:

```ts
const total = computed(() => price() * quantity());
```

`computed` biểu diễn quan hệ khai báo, không cần subscription thủ công, và có lazy/memoization.

`effect` hữu ích khi cần **giao tiếp với hệ thống imperative bên ngoài reactive graph**, như lưu một giá trị đã ổn định vào API có kiểm soát, logging hoặc cập nhật một thư viện UI; vẫn phải quản lý vòng đời và tránh tạo side effect lặp hoặc vòng phản ứng.

### 7.2. Computed phải đồng bộ và thuần

Không viết:

```ts
// Sai về thiết kế: computed không phải nơi thực hiện I/O bất đồng bộ.
const product = computed(async () => {
  const id = selectedId();
  const response = await fetch('/api/products/' + id);
  return response.json();
});
```

Callback `async` sẽ tạo **Promise** như kết quả computed; computed không tự chờ, hủy hay phân loại HTTP response. Khi ID đổi, request Promise cũ có thể vẫn chạy; không có chính sách “latest wins” của RxJS.

Để xử lý tải dữ liệu, dùng Observable/`HttpClient` cùng `switchMap` khi cần hủy yêu cầu cũ, rồi chuyển **state kết quả** sang Signal. Computed sau đó đọc Signal state để suy ra số lượng, cờ hợp lệ, câu chữ UI.

## 8. Angular OnPush: đọc `computed` trong template có ý nghĩa gì?

Khi một Signal được đọc trong template OnPush, Angular theo dõi dependency của view để đánh dấu cần kiểm tra khi giá trị liên quan thay đổi. Đọc một computed ở template không có nghĩa mọi vòng change detection đều chạy lại callback của computed.

Ví dụ một component thuần Signal:

```ts
import {
  ChangeDetectionStrategy, Component, computed, signal
} from '@angular/core';

interface CartLine {
  id: string;
  unitPrice: number;
  quantity: number;
}

@Component({
  selector: 'app-cart-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Tổng số lượng: {{ itemCount() }}</p>
    <p>Thành tiền: {{ total() }}</p>

    <button type="button" (click)="increaseFirst()">
      Tăng số lượng
    </button>
  `
})
export class CartSummaryComponent {
  readonly lines = signal<readonly CartLine[]>([
    { id: 'P01', unitPrice: 100, quantity: 1 },
    { id: 'P02', unitPrice: 75, quantity: 2 }
  ]);

  readonly itemCount = computed(() =>
    this.lines().reduce((sum, item) => sum + item.quantity, 0)
  );

  readonly total = computed(() =>
    this.lines().reduce(
      (sum, item) => sum + item.unitPrice * item.quantity,
      0
    )
  );

  increaseFirst(): void {
    this.lines.update(current =>
      current.map((item, index) =>
        index === 0
          ? { ...item, quantity: item.quantity + 1 }
          : item
      )
    );
  }
}
```

Ban đầu:

- Tổng số lượng = `1 + 2 = 3`.
- Thành tiền = `100 × 1 + 75 × 2 = 250`.
- Khi nhấn tăng số lượng đầu tiên, mảng mới được tạo; số lượng = `2 + 2 = 4`, tiền = `100 × 2 + 75 × 2 = 350`.

Ở đây:

1. `lines` là state nguồn.
2. `itemCount` và `total` là giá trị dẫn xuất, **không lưu bản sao mutable**.
3. Template đọc computed; OnPush không cần `subscribe` thủ công để biết state thay đổi.
4. `lines.update(...)` tạo tham chiếu mới, giúp dependency được invalidated khi dữ liệu thay đổi.
5. Nếu template không đọc `total()` và không có consumer khác, callback tính `total` không nhất thiết chạy.

**Đừng diễn giải memoization sai:** có hai computed khác nhau `itemCount` và `total`, mỗi cái có cache riêng; chúng có thể đều phải đọc `lines`. Nếu phép biến đổi chung rất đắt, cân nhắc một computed chung tạo view model hoặc tách source theo phạm vi để giảm công việc lặp.

## 9. Dynamic dependency trong component: chỉ tính bảng chi tiết khi mở

```ts
import { computed, signal } from '@angular/core';

interface Product {
  id: string;
  title: string;
}

const expanded = signal(false);
const products = signal<readonly Product[]>([
  { id: 'P01', title: 'Bàn phím' },
  { id: 'P02', title: 'Chuột' }
]);

let listCalculations = 0;

const visibleTitles = computed(() => {
  if (!expanded()) {
    return [] as readonly string[];
  }

  listCalculations++;
  return products().map(item => item.title.toUpperCase());
});
```

Với `expanded=false`, computed không đọc `products()`. Thay đổi product khi panel ẩn không buộc computed đi theo những thay đổi đó. Khi panel được mở và computed được đọc, nó lấy **danh sách mới nhất**.

Đừng gọi `visibleTitles()` trong một `effect` chỉ để ép nó luôn tính, nếu không có nhu cầu nghiệp vụ. Làm thế có thể mất lợi thế lazy.

### Phép biến đổi có tạo array mới thì sao?

`products().map(...)` tạo mảng mới **mỗi lần callback thực sự chạy**. Vì computed có cache, nó không tạo lại mảng chỉ do một binding đọc lặp khi dependency không đổi.

Nếu `products` thực sự thay đổi và callback chạy lại, một mảng mới là kết quả hợp lệ. Nhưng nếu bạn muốn tránh downstream cập nhật khi **nội dung dẫn xuất thực sự không đổi**, cần xem xét thiết kế source (tách state nhỏ hơn), phép biến đổi ít churn hoặc equality có chủ đích — không mặc định deep equality toàn bộ mảng.

## 10. Phối hợp RxJS bất đồng bộ với computed lazy

Khi dữ liệu đến từ HTTP hoặc FormControl, phân công trách nhiệm rõ ràng:

```text
Sự kiện input/route
       |
  RxJS switchMap  -----> hủy subscription request cũ
       |
  HttpClient Observable
       |
  map/catchError/startWith -> ViewModel có kind
       |
  toSignal (subscribe và giữ state mới nhất)
       |
  computed (thuần, lazy, memoized)
       |
  Template OnPush
```

Ví dụ component có dữ liệu tìm kiếm, còn số kết quả là một computed:

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, map, of, startWith, switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-productive-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="query" placeholder="Tìm sản phẩm" />
    <p>{{ summary() }}</p>
  `
})
export class ProductiveSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  private readonly searchState$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(text => text.trim()),
    switchMap(query =>
      query === ''
        ? of({ kind: 'idle' } as const)
        : this.http.get<Product[]>('/api/products', {
            params: { q: query }
          }).pipe(
            map(products => ({
              kind: 'ready' as const,
              query,
              products
            })),
            catchError(() =>
              of({
                kind: 'error' as const,
                query,
                message: 'Không thể tải sản phẩm'
              })
            ),
            startWith({ kind: 'loading' as const, query })
          )
    )
  );

  readonly state = toSignal(this.searchState$, {
    initialValue: { kind: 'idle' } as const
  });

  readonly summary = computed(() => {
    const value = this.state();

    switch (value.kind) {
      case 'idle': return 'Nhập từ khóa để tìm';
      case 'loading': return 'Đang tải ' + value.query;
      case 'error': return value.message;
      case 'ready':
        return 'Tìm thấy ' + value.products.length +
          ' sản phẩm cho ' + value.query;
    }
  });
}
```

Giả định Angular đã cấu hình `provideHttpClient()` và endpoint trả đúng mảng `Product[]`.

**Phân ranh giới:**

- `toSignal` **subscribe ngay khi tạo**, khác với việc `computed` chỉ tính khi được đọc.
- `switchMap` quyết định kết quả của query nào còn hợp lệ. `computed` **không tự hủy HTTP cũ**.
- `state()` lưu snapshot hiện tại; `summary()` chỉ dẫn xuất một chuỗi từ state, không tạo HTTP.
- `catchError` nằm **trong inner HTTP**, để lỗi một lần tìm kiếm không giết luồng `valueChanges`.

Nếu cần trì hoãn search để giảm request, thêm debounce/timer đúng vị trí: `debounceTime` đặt trước `switchMap` làm việc hủy request cũ có thể bị trì hoãn; muốn hủy ngay khi query mới tới, đặt `timer(delay)` bên trong `switchMap`.

### `toObservable` không phải event log mọi lần `set`

`toObservable(signal)` cho phép một Signal trở thành Observable để dùng với RxJS, nhưng không nên giả định mỗi lần `signal.set(...)` đồng bộ đều tạo một emission riêng tương ứng. Việc đồng bộ hóa Signal qua hiệu ứng có thể **coalesce** những thay đổi liên tiếp trước khi ổn định. Nếu yêu cầu xử lý **mọi sự kiện** như mỗi lần click thanh toán, dùng một luồng event có kiểu; không xây event queue dựa trên một Signal lưu state hiện tại.

## 11. So sánh memoization của computed và selector NgRx

NgRx `createSelector` cũng dùng memoization để giảm tính toán view model không cần thiết, nhưng cơ chế vận hành không hoàn toàn giống computed.

```ts
import { createSelector } from '@ngrx/store';

// Giả định selectCartLines và selectDiscount là
// các selector trả readonly CartLine[] và number.
export const selectCartTotal = createSelector(
  selectCartLines,
  selectDiscount,
  (lines, discount) => {
    const subtotal = lines.reduce(
      (sum, line) => sum + line.unitPrice * line.quantity,
      0
    );
    return Math.max(subtotal - discount, 0);
  }
);
```

**Tương đồng:**

- Đều thể hiện **giá trị dẫn xuất** thay vì tự duy trì thêm một biến tổng tiền.
- Đều có cơ chế ghi nhớ kết quả để tránh chạy lại phép biến đổi khi đầu vào phù hợp chưa thay đổi.
- Đều cần **cập nhật bất biến** ở nguồn để đường thay đổi dễ nhận diện.

**Khác biệt cần nhớ:**

| Góc nhìn | Angular `computed` | NgRx `createSelector` |
|---|---|---|
| Cách đọc dependency | Signal được đọc **động khi callback chạy** | Input selectors được **khai báo tường minh** |
| Đọc dữ liệu | Gọi `total()` như Signal | `store.select(selector)` hoặc `store.selectSignal(selector)` |
| Lazy/memo | Computation lazy theo lần đọc và cache | Projector memoized theo input selector results; gọi selector theo cơ chế Store/select |
| Khi state đổi | Dynamic dependency graph và equality của Signals | Input selector results, memoization/equality và cơ chế Store |
| Dùng trong OnPush | Template đọc Signal được Angular theo dõi | `AsyncPipe` từ `store.select` hoặc `selectSignal` |

Nếu reducer mutate `state.lines[0].quantity++` rồi trả cùng state object, selector có thể không nhìn thấy thay đổi theo tham chiếu và UI không cập nhật đúng. Không phải cứ thêm `computed` ở component thì sửa được mutation sai trong Store.

### 11.1. Không thêm cache lồng nhau một cách máy móc

Một component có `vm = store.selectSignal(selectCartVm)` không nhất thiết cần `computed(() => this.vm())` chỉ để “memoize thêm”. Signal trả từ Store đã có đường notification. Chỉ tạo computed mới khi cần **một phép dẫn xuất có ý nghĩa** hoặc cần gom dependency cục bộ.

Khi dữ liệu HTTP được lưu vào Store, không nên duy trì thêm một cache `shareReplay` và bản sao writable Signal mà không có quy tắc đồng bộ; đó là nguy cơ state cũ khác state mới, không phải tối ưu hữu ích.

## 12. Tối ưu hiệu năng và `untracked`: dùng đúng phạm vi

### 12.1. Đừng làm việc đắt đỏ trực tiếp trong template mỗi lần check

```ts
// Không khuyến khích dùng trực tiếp liên tục trong template:
calculateFilteredCount() {
  return this.products().filter(
    product => product.name.includes(this.query())
  ).length;
}
```

Nếu template gọi `calculateFilteredCount()`, hàm thông thường chạy lại mỗi lần được gọi. Một computed phù hợp hơn:

```ts
readonly filteredCount = computed(() => {
  const normalized = this.query().trim().toLowerCase();

  return this.products().filter(product =>
    product.name.toLowerCase().includes(normalized)
  ).length;
});
```

Nó có cache theo dependency. Tuy nhiên, phép `filter` vẫn chạy khi dependency cần cập nhật và kết quả được đọc. Với danh sách rất lớn và input gõ liên tục, có thể cần giảm tần suất query update, lập chỉ mục tìm kiếm, phân trang, worker phía UI hoặc phân tầng state — `computed` không tự làm những tối ưu đó.

### 12.2. `untracked`: đọc một Signal mà không tạo dependency

Trong một ngữ cảnh reactive, đôi khi cần đọc một Signal **chỉ để lấy bối cảnh tức thời**, không muốn nó trở thành nguyên nhân tính lại.

```ts
import { computed, signal, untracked } from '@angular/core';

const basePrice = signal(100);
const diagnosticsTag = signal('v1');

const diagnosticLabel = computed(() => {
  const price = basePrice();

  // Không thêm diagnosticsTag vào dependency graph của computed.
  const tag = untracked(() => diagnosticsTag());

  return price + ' / ' + tag;
});

console.log(diagnosticLabel()); // '100 / v1'
diagnosticsTag.set('v2');
console.log(diagnosticLabel()); // Vẫn có thể là '100 / v1'.

basePrice.set(200);
console.log(diagnosticLabel()); // '200 / v2'
```

**Cảnh báo quan trọng:** vì `diagnosticsTag` không được theo dõi, output có thể **cũ khi chỉ tag thay đổi**. `untracked` không phải cách “tắt reactivity nhưng vẫn luôn nhận dữ liệu mới”. Chỉ dùng nó khi việc giá trị phụ chưa cập nhật ngay là có thể chấp nhận và có ý nghĩa thiết kế; không dùng cho thông tin người dùng nhất thiết phải luôn đồng bộ.

### 12.3. Không side effect trong computed

Không gọi HTTP, log sự kiện nghiệp vụ, dispatch action hoặc sửa Signal khác bên trong `computed`. Callback có thể chạy **ít lần hơn dự kiến** do memoization/lazy, và thời điểm chạy phụ thuộc consumer đọc. Side effect cần vòng đời rõ ràng nên dùng event handler, RxJS pipeline/NgRx Effect hoặc `effect` nếu thật sự cần theo dõi thay đổi state.

Một computed chỉ nên **tính và trả về giá trị**; cùng trạng thái dependency thì kết quả nên có thể dự đoán, không dựa vào `Date.now()`, random hay việc đọc DOM bất định.

## 13. Những bẫy thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Callback `computed` chưa log gì ngay sau khi khởi tạo | **Lazy:** chưa có ai đọc nó | Đọc khi cần; không dựa vào callback để chạy side effect |
| Đọc computed nhiều lần nhưng callback chỉ chạy một lần | **Memoization** trả cache hợp lệ | Đây là hành vi đúng |
| `source.set` rồi log số lần chạy không tăng | Cache mới chỉ bị invalidated, chưa có read | Đọc computed để yêu cầu giá trị mới |
| Đổi một Signal nhưng computed không thay | Signal không nằm trong dependency lần chạy gần nhất, hoặc value bằng nhau | Kiểm tra nhánh điều kiện, equality và các lần đọc thực |
| Đổi Signal ở nhánh `if` không được chọn không làm computed chạy | **Dynamic dependencies** | Nếu đúng nghiệp vụ thì giữ; nếu cần theo dõi, đọc dependency phù hợp |
| `state().items.push(...)` rồi UI không đổi | Mutate tham chiếu cũ, không có notification đúng | `state.update(...)` tạo array/object mới |
| Computed luôn tạo array mới dù kết quả logic giống | Dependency thực sự thay đổi và phép biến đổi tạo object | Tách nguồn, chọn equality chính xác nếu cần |
| Dùng comparator chỉ so sánh `id` rồi UI không thấy `name` đổi | Equality sai nghiệp vụ | So sánh đủ trường liên quan hoặc để default |
| Muốn user đổi selection nhưng dùng `computed` | Computed không writable | Dùng `linkedSignal` hoặc Signal nguồn với rule rõ |
| Dùng `linkedSignal` rồi lựa chọn bị reset khi options đổi | Chính sách computation chọn mặc định mỗi lần | Dùng dạng `source/computation` giữ previous khi hợp lệ |
| Tạo HTTP trong `computed(async () => ...)` | Computed không quản lý Promise cancellation | RxJS `switchMap`/HttpClient, `toSignal` cho state |
| Dùng `toSignal` rồi nghĩ nó lazy như computed | `toSignal` subscribe ngay | Chọn vòng đời và vị trí tạo hợp lý |
| Coi computed như event log mọi click | Computed chỉ mô tả state mới nhất và có thể coalesce lần cập nhật | Dùng Subject/action/event stream |
| Reducer NgRx mutate state cũ | Selector memoization/OnPush có thể bỏ thay đổi | Reducer thuần, cập nhật bất biến |

### Checklist chẩn đoán nhanh bằng log

Nếu giá trị dẫn xuất “không tính lại”, hãy kiểm tra theo thứ tự:

1. Có ai **đọc** computed sau thay đổi không?
2. Signal nguồn đã được thay bằng một **giá trị khác theo equality** chưa?
3. Callback lần trước có thực sự **đọc Signal đó** trong nhánh đã chạy không?
4. Có `untracked` hoặc phép chụp giá trị ngoài callback khiến dependency không được ghi nhận không?
5. Computed có trả về một giá trị bằng trước đó, khiến downstream không cần cập nhật không?
6. Nếu UI chưa đổi, liệu vấn đề là template không đọc Signal/OnPush chưa mark, hay dữ liệu thực sự stale?
7. Nếu dữ liệu đến từ NgRx/HTTP, có response cũ, reducer mutation hoặc subscription lifecycle sai không?

## 14. Kiểm thử lazy, memoization và dynamic dependencies

Có thể dùng test Jasmine với `signal` và `computed` trực tiếp; không cần timer hoặc TestBed để kiểm cơ chế tính thuần.

### 14.1. Chỉ tính ở lần đọc đầu, dùng cache cho lần đọc tiếp

```ts
import { computed, signal } from '@angular/core';

describe('computed lazy/memoized', () => {
  it('không tính trước khi đọc và chỉ tính lại khi cần', () => {
    const quantity = signal(2);
    let runs = 0;

    const double = computed(() => {
      runs++;
      return quantity() * 2;
    });

    expect(runs).toBe(0);
    expect(double()).toBe(4);
    expect(double()).toBe(4);
    expect(runs).toBe(1);

    quantity.set(3);
    expect(runs).toBe(1);

    expect(double()).toBe(6);
    expect(runs).toBe(2);
  });
});
```

### 14.2. Dynamic dependency được thêm và loại bỏ theo nhánh

```ts
import { computed, signal } from '@angular/core';

it('không theo dõi dependency ở nhánh chưa được đọc', () => {
  const enabled = signal(false);
  const source = signal(10);
  let runs = 0;

  const output = computed(() => {
    runs++;
    return enabled() ? source() : -1;
  });

  expect(output()).toBe(-1);
  expect(runs).toBe(1);

  source.set(11);
  expect(output()).toBe(-1);
  expect(runs).toBe(1); // source chưa là dependency.

  enabled.set(true);
  expect(output()).toBe(11);
  expect(runs).toBe(2);

  source.set(12);
  expect(output()).toBe(12);
  expect(runs).toBe(3);

  enabled.set(false);
  expect(output()).toBe(-1);
  expect(runs).toBe(4);

  source.set(13);
  expect(output()).toBe(-1);
  expect(runs).toBe(4); // source đã bị loại khỏi dependencies.
});
```

Test này khẳng định **đúng dependency graph**, không chỉ giá trị cuối của một phép biến đổi.

### 14.3. `linkedSignal` vừa cho ghi, vừa reset khi nguồn đổi

```ts
import { linkedSignal, signal } from '@angular/core';

it('cho phép override nhưng cập nhật khi danh sách nguồn đổi', () => {
  const options = signal<readonly string[]>(['A', 'B']);
  const selected = linkedSignal(() => options()[0] ?? null);

  expect(selected()).toBe('A');

  selected.set('B');
  expect(selected()).toBe('B');

  options.set(['C', 'D']);
  expect(selected()).toBe('C');
});
```

Nếu policy mong giữ lựa chọn cũ khi còn hợp lệ, viết test riêng cho dạng `linkedSignal({source, computation})` ở phần 6.2, gồm ít nhất ba ca: selection còn hợp lệ, selection bị xóa khỏi options, và options rỗng.

### 14.4. Kiểm thử OnPush template thật sự nhận giá trị dẫn xuất

Đối với việc tích hợp vào UI, kiểm cả DOM:

```ts
import {
  ChangeDetectionStrategy, Component, computed, signal
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-derived-test',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>{{ doubled() }}</p>`
})
class DerivedTestComponent {
  readonly count = signal(1);
  readonly doubled = computed(() => this.count() * 2);
}

it('OnPush hiển thị computed khi dependency đổi', async () => {
  const fixture = TestBed.createComponent(DerivedTestComponent);
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent).toContain('2');

  fixture.componentInstance.count.set(3);
  await fixture.whenStable();
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent).toContain('6');
});
```

Component test cho thấy template được thông báo khi state cần cập nhật; các test trước đó chứng minh callback không chạy lại không cần thiết. Hai loại test bổ sung cho nhau.

### 14.5. Kiểm thử dữ liệu bất đồng bộ và phản hồi muộn

Nếu giá trị source của computed đến từ `toSignal(http$.pipe(...))`, cần thêm ca:

- Query A rồi B: request A bị hủy subscription hoặc kết quả A không ghi đè state B.
- Request B thành công: state Signal đổi sang `ready`, computed summary đọc đúng.
- Request B lỗi: state chuyển `error`, computed không dùng kết quả cũ như kết quả mới.
- Component destroy: subscription từ `toSignal` được dọn theo vòng đời.
- NgRx reducer: state update bất biến, selector không nhận mutation cũ.

Dùng `HttpTestingController` để điều khiển HTTP, hoặc `Subject`/`TestScheduler` để mô phỏng timing. Đừng dựa vào việc một test tính tổng thuần thành công để kết luận toàn bộ pipeline HTTP/DOM đã đúng.

## 15. Bài tập dự đoán hành vi

### Bài A — Đếm số lần computed thực thi

```ts
import { computed, signal } from '@angular/core';

const x = signal(1);
let runs = 0;

const squared = computed(() => {
  runs++;
  return x() * x();
});

x.set(2);
x.set(3);
console.log(runs);
console.log(squared());
console.log(squared());
console.log(runs);
```

Hãy dự đoán bốn giá trị được log. Vì sao hai lần `set` không tạo hai lần chạy callback ngay?

<details>
<summary>Đáp án bài A</summary>

Các log lần lượt là **`0`, `9`, `9`, `1`**. Computed chưa được đọc trước hai lệnh `set`, nên callback vẫn chưa chạy. Lần đọc đầu lấy giá trị hiện tại `x=3` và tính `9` một lần; lần đọc tiếp dùng cache. `computed` là giá trị dẫn xuất lazy, không phải nơi ghi nhận mọi sự kiện `set`.

</details>

### Bài B — Dependency nào đang được theo dõi?

```ts
const mode = signal<'basic' | 'advanced'>('basic');
const base = signal(10);
const extra = signal(5);

const result = computed(() =>
  mode() === 'advanced'
    ? base() + extra()
    : base()
);
```

1. Khi `mode='basic'`, đổi `extra` có làm `result` tính lại không?
2. Khi chuyển sang `advanced`, những Signal nào được đọc?
3. Khi chuyển lại `basic`, có còn theo dõi `extra` không?

<details>
<summary>Đáp án bài B</summary>

1. **Không**, vì nhánh basic không đọc `extra()`.
2. Computed đọc `mode()`, `base()` và `extra()`.
3. Sau lần tính ở basic, dependency `extra` được loại khỏi đồ thị. Chuyển nhánh có thể thay đổi tập dependency động qua mỗi lần callback chạy.

</details>

### Bài C — Chọn giữa `computed` và `linkedSignal`

Một màn hình cho người dùng chọn phương thức giao hàng. Backend trả danh sách mới khi đổi địa chỉ:

- Mặc định chọn lựa chọn đầu tiên.
- Người dùng được chọn phương thức khác.
- Khi danh sách phương thức thay đổi, nếu lựa chọn cũ còn trong danh sách thì giữ; nếu không thì chọn lựa chọn đầu hoặc `null` khi danh sách rỗng.

Chọn công cụ phù hợp và mô tả logic xử lý.

<details>
<summary>Đáp án bài C</summary>

**`linkedSignal` dạng `source/computation`** phù hợp vì selection vừa có giá trị dẫn xuất từ options, vừa được user `set`. Callback tính lại có thể dùng `previous?.value` để tra ID cũ trong danh sách mới; giữ nếu còn, ngược lại dùng phần tử đầu hoặc `null`.

`computed(() => options()[0])` không cho người dùng ghi lựa chọn. Một cặp Signal+effect sao chép/reset state có thể làm được nhưng dễ tạo logic đồng bộ thừa, nên `linkedSignal` diễn đạt policy rõ ràng hơn.

</details>

### Bài D — Có nên gọi HTTP trong computed?

Một lập trình viên viết:

```ts
const result = computed(async () => {
  return await fetch('/api/products/' + selectedId());
});
```

Hãy chỉ ra ba vấn đề và đề xuất mô hình thay thế để đảm bảo kết quả của ID cũ không ghi đè ID mới.

<details>
<summary>Đáp án bài D</summary>

1. Computed trả về **Promise**, không tự chuyển response thành một trạng thái UI có kiểu.
2. Callback computed chạy **lazy theo lần đọc**, không phải tác nhân chủ động điều phối HTTP.
3. Khi ID thay đổi, computed không tự hủy Promise/request cũ hoặc bảo đảm response mới nhất được hiển thị.

Hướng đúng: chuyển ID thành Observable theo vòng đời phù hợp, dùng `switchMap` tạo `HttpClient.get` để ngừng subscription request cũ khi ID mới đến, `catchError`/`startWith` để tạo state `loading/ready/error`, `toSignal` cho state hiện tại; cuối cùng `computed` chỉ suy ra thông tin đồng bộ như `displayName` hoặc số lượng sản phẩm từ state.

</details>

## 16. Checklist trước khi dùng giá trị dẫn xuất

- [ ] Giá trị này là **state nguồn có thể ghi**, hay một **giá trị suy ra** từ state khác?
- [ ] Nếu chỉ suy ra bằng công thức thuần, đã chọn `computed` thay vì một Signal copy + `effect` chưa?
- [ ] Đã hiểu callback computed **lazy** và không chạy ngay lúc khởi tạo chưa?
- [ ] Đã phân biệt **invalidation**, **recomputation** và **giá trị đầu ra thật sự đổi** chưa?
- [ ] Dependency có được **đọc bên trong callback**, không phải chụp biến thường từ trước, không?
- [ ] Có nhánh `if` khiến một số dependency được thêm/loại bỏ động không?
- [ ] Khi source đổi mà computed không thay, đã kiểm equality và dependency graph chưa?
- [ ] Có mutate object/array tại chỗ khiến Signal không phát thông báo mới không?
- [ ] Custom equality có che field thật sự cần render không?
- [ ] Có hiểu computed memoize theo giá trị hiện tại, **không phải cache theo mọi ID/parameter** không?
- [ ] Người dùng có được phép override giá trị dẫn xuất không? Nếu có, đã cân nhắc `linkedSignal` chưa?
- [ ] Khi source của linkedSignal đổi, policy giữ lựa chọn cũ hay reset mặc định đã rõ chưa?
- [ ] Computed có **thuần và đồng bộ**, không gọi HTTP, dispatch action hay ghi Signal khác không?
- [ ] Dữ liệu async đã được quản lý ở RxJS/HttpClient/NgRx, còn computed chỉ đọc snapshot state chưa?
- [ ] `toSignal` được tạo một lần ở injection context, đã hiểu việc subscribe ngay khác tính lazy của computed chưa?
- [ ] Template OnPush đã đọc Signal/computed hoặc dùng AsyncPipe theo đúng cầu nối chưa?
- [ ] NgRx reducer/selector có cập nhật bất biến và không tạo hai nguồn cache lệch nhau chưa?
- [ ] Đã test **số lần callback chạy**, dynamic dependencies, linkedSignal reset và DOM OnPush chưa?

**Ghi nhớ:** `computed` **lazy**, **memoized**, và ghi nhận **những Signal thật sự được đọc trong lần chạy gần nhất**. Dependency có thể thay đổi theo nhánh điều kiện; nguồn thay đổi không luôn khiến callback chạy ngay hoặc làm giá trị dẫn xuất khác đi. `linkedSignal` dùng khi giá trị vừa có logic suy ra từ nguồn, vừa cho phép chỉnh sửa và áp dụng policy giữ/reset khi nguồn đổi. RxJS/NgRx tiếp tục chịu trách nhiệm về sự kiện, request bất đồng bộ và trạng thái có thẩm quyền; Signals/computed thể hiện **giá trị hiện tại** một cách khai báo, có thể kiểm thử và dễ phối hợp với OnPush.
