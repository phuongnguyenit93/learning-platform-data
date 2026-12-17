# Giữ lựa chọn còn hợp lệ khi danh sách thay đổi bằng linkedSignal

## 1. Bài toán: danh sách thay đổi, lựa chọn của người dùng phải còn ý nghĩa

Giả sử một màn hình Angular hiển thị danh sách sản phẩm. Người dùng chọn **P02** để xem chi tiết. Sau đó, dữ liệu danh sách được tải lại, lọc theo từ khóa hoặc cập nhật từ máy chủ:

- Nếu danh sách mới vẫn có **P02**, lựa chọn của người dùng nên được **giữ lại**.
- Nếu **P02** không còn xuất hiện, lựa chọn ấy phải được **điều chỉnh** theo quy tắc nghiệp vụ: chọn mục đầu tiên, hoặc chuyển về trạng thái “chưa chọn”.
- Nếu danh sách tạm ở trạng thái **đang tải**, không nên tự kết luận P02 đã bị xóa; ứng dụng có thể tạm giữ ID đã chọn nhưng không hiển thị dữ liệu cũ như kết quả hiện hành.
- Nếu API trả thành công **mảng rỗng**, không được giữ một “mục đang chọn” không thuộc danh sách ấy.

Vấn đề này có hai loại thông tin khác nhau:

1. **Nguồn dữ liệu phụ thuộc:** danh sách sản phẩm hiện được phép chọn.
2. **Ý định người dùng:** mục đang được chọn bằng thao tác click.

Một `computed` thông thường có thể dẫn xuất “mục đầu tiên của danh sách”, nhưng **không thể được gọi `set()` để ghi nhận lựa chọn thủ công**. Một `signal` thông thường ghi nhận lựa chọn thủ công được, nhưng **không tự áp dụng quy tắc khi danh sách thay đổi**. `linkedSignal` kết hợp hai nhu cầu: *giá trị có thể ghi* và *tự tính lại theo một nguồn phản ứng*.

Trong chương **Giá trị dẫn xuất** thuộc module **ANGULAR_REACTIVE_PROGRAMMING**, bài này tập trung dùng `linkedSignal` để duy trì **bất biến lựa chọn hợp lệ**, phối hợp `computed`, Angular Signals, RxJS và các trạng thái tải bất đồng bộ. Nhờ đó việc cập nhật UI, hủy GET cũ và kiểm thử chuyển đổi state có thể được diễn đạt bằng quy tắc rõ ràng thay vì một chuỗi effect tự sửa lẫn nhau.

**Sau bài học, bạn có thể:**

1. Phân biệt `signal`, `computed` và `linkedSignal` qua khả năng ghi và phản ứng với dependency.
2. Dùng `linkedSignal({ source, computation })` và `previous?.value` để giữ lựa chọn còn hợp lệ.
3. Chọn ID ổn định thay cho object tham chiếu, xử lý danh sách rỗng, reorder và phần tử bị loại.
4. Tách trạng thái `loading/ready/failed` khỏi dữ liệu, tránh xóa lựa chọn chỉ vì API chưa phản hồi.
5. Xây component Angular kết hợp `toObservable`, `switchMap`, `toSignal`, `linkedSignal` và `computed`.
6. Viết kiểm thử cho thay đổi danh sách, thao tác người dùng, kết quả HTTP đến muộn và việc hủy subscription.

## 2. Định nghĩa bất biến trước khi viết Signal

Giả sử danh sách hợp lệ là `products` và lựa chọn được lưu bằng `selectedId: string | null`. Khi **danh sách đã tải thành công**, ta muốn:

```text
products = []                           => selectedId === null
products = [P01, P02, P03]              => selectedId thuộc {P01,P02,P03}
selectedId = P02; products = [P02,P04] => giữ P02
selectedId = P02; products = [P04,P05] => chọn fallback theo chính sách
```

Đặt bất biến thành công thức:

\[
\operatorname{ready}(L) \Longrightarrow
\left((|L|=0 \land s=\text{null})\ \lor\
(|L|>0 \land s\in\operatorname{ids}(L))\right)
\]

Trong đó `L` là danh sách hiện đã được xác nhận và `s` là ID đang chọn. Công thức này giả định **chính sách chọn mục đầu khi danh sách không rỗng**. Nếu sản phẩm yêu cầu người dùng tự chọn, có thể cho phép `selectedId === null` dù danh sách không rỗng; khi đó bất biến phải được điều chỉnh theo yêu cầu thực.

### Ví dụ dữ liệu

```ts
interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

const initialProducts: readonly Product[] = [
  { id: 'P01', name: 'Bàn phím', price: 320_000 },
  { id: 'P02', name: 'Chuột', price: 180_000 },
  { id: 'P03', name: 'Màn hình', price: 2_500_000 },
];
```

Danh sách thay đổi có thể do tìm kiếm, đổi danh mục, phân trang, tải lại từ HTTP, trạng thái Store hoặc một phản hồi WebSocket. Lựa chọn người dùng không nên trở thành một dữ liệu **được suy ra hoàn toàn** từ danh sách, nhưng cũng không được tự do trỏ vào mục đã không còn hợp lệ.

### Cần một nguồn sự thật cho tính hợp lệ

Trong bài này, **danh sách được xác nhận là nguồn sự thật cho tập ID hợp lệ**, còn `selectedId` là state có thể ghi nhưng bị ràng buộc với danh sách. Không nên giữ song song `selectedProductObject` và `selectedId` như hai WritableSignal độc lập rồi cố đồng bộ bằng effect: dễ xuất hiện một ID thuộc danh sách mới nhưng object lại là phiên bản cũ.

## 3. So sánh `signal`, `computed` và `linkedSignal`

| API | Đọc bằng `()` | Ghi bằng `set()/update()` | Tự dẫn xuất lại khi dependency thay đổi | Trường hợp phù hợp |
| --- | --- | --- | --- | --- |
| `signal(initial)` | Có | Có | Không tự chạy một phép tính nối với nguồn khác | Giá trị nhập từ người dùng, state độc lập. |
| `computed(() => expr)` | Có | Không | Có; tính lười và ghi nhớ kết quả | Tổng tiền, sản phẩm đang chọn suy ra từ ID và danh sách. |
| `linkedSignal(() => expr)` | Có | Có | Có; nguồn thay đổi có thể tính lại giá trị | Giá trị ghi đè được nhưng cần đặt lại theo dependency. |
| `linkedSignal({ source, computation })` | Có | Có | Có; có thể tham chiếu `previous` | Giữ mục được chọn nếu vẫn thuộc danh sách mới. |

Đối với bài toán “đang chọn P02, danh sách tải lại nhưng P02 vẫn còn”, ba lựa chọn tạo ra hệ quả khác nhau.

### Chỉ dùng `computed`: không cho người dùng chọn thủ công

```ts
import { computed, signal } from '@angular/core';

const products = signal<readonly Product[]>(initialProducts);
const selectedId = computed(() => products()[0]?.id ?? null);

console.log(selectedId()); // P01.
// selectedId.set('P02'); // Không hợp lệ: computed là Signal chỉ đọc.
```

`computed` luôn diễn đạt quy tắc “mục đầu danh sách”. Nó **không** đại diện cho ý định “người dùng chọn P02”.

### Chỉ dùng `signal`: có thể tạo lựa chọn mồ côi

```ts
const products = signal<readonly Product[]>(initialProducts);
const selectedId = signal<string | null>('P02');

products.set([
  { id: 'P04', name: 'Tai nghe', price: 450_000 },
]);

console.log(selectedId()); // Vẫn P02; không còn nằm trong danh sách.
```

`selectedId` không tự biết mối quan hệ với `products`. Ta có thể thêm logic cập nhật trong từng handler, nhưng nếu danh sách đổi từ nhiều nguồn khác nhau, quy tắc sẽ bị phân tán. Một `effect` đọc `products` rồi `selectedId.set(...)` có thể hoạt động trong trường hợp đơn giản, nhưng tạo **truyền state qua tác dụng phụ**, khó kiểm soát thứ tự, và phải xử lý vấn đề vòng phản hồi/lifecycle.

### `linkedSignal` mô tả cả hai nhu cầu

`linkedSignal` cung cấp một giá trị **có thể ghi thủ công**, nhưng khi nguồn phụ thuộc được cập nhật, giá trị đó có thể được tính lại theo quy tắc. Điều này khớp với mô hình “lựa chọn người dùng trong tập tùy chọn hiện hành”.

## 4. Bắt đầu với `linkedSignal` dạng rút gọn

Khi **mỗi lần danh sách đổi đều được phép chọn mục đầu**, không cần nhớ lựa chọn trước đó, biểu thức đơn giản nhất là:

```ts
import { linkedSignal, signal } from '@angular/core';

const products = signal<readonly Product[]>(initialProducts);

const selectedId = linkedSignal<string | null>(
  () => products()[0]?.id ?? null,
);

console.log(selectedId()); // P01.

selectedId.set('P02');     // Người dùng chọn P02.
console.log(selectedId()); // P02.

products.set([
  { id: 'P02', name: 'Chuột', price: 180_000 },
  { id: 'P03', name: 'Màn hình', price: 2_500_000 },
]);
console.log(selectedId()); // P02: tình cờ cũng là mục đầu.

products.set([
  { id: 'P03', name: 'Màn hình', price: 2_500_000 },
  { id: 'P02', name: 'Chuột', price: 180_000 },
]);
console.log(selectedId()); // P03: linkedSignal tính lại theo mục đầu.
```

Với dạng rút gọn, **ghi thủ công chỉ tồn tại cho tới khi dependency thay đổi và phép tính được đánh giá lại**. Nó không biết mục trước có còn hợp lệ hay không. Nếu chỉ đổi thứ tự danh sách mà muốn giữ P02, phải dùng biến thể có `previous`.

> Quy tắc lựa chọn không phải chi tiết của framework. `linkedSignal` không tự biết “giữ lựa chọn nào”; chính hàm `computation` của ứng dụng quyết định.

## 5. Giữ lựa chọn hợp lệ bằng `source` và `previous?.value`

Với `linkedSignal({ source, computation })`, Angular cung cấp giá trị nguồn mới cho hàm `computation` và có thể cung cấp thông tin lần tính trước qua `previous`, trong đó `previous.value` phản ánh giá trị trước đó của linked Signal, kể cả lựa chọn do người dùng ghi thủ công.

### Phiên bản khuyến nghị: lưu ID ổn định

```ts
import { linkedSignal, signal } from '@angular/core';

const products = signal<readonly Product[]>(initialProducts);

const selectedId = linkedSignal<readonly Product[], string | null>({
  source: products,
  computation: (newProducts, previous) => {
    const priorId = previous?.value ?? null;

    if (priorId !== null &&
        newProducts.some(product => product.id === priorId)) {
      return priorId; // Giữ lựa chọn người dùng nếu vẫn hợp lệ.
    }

    return newProducts[0]?.id ?? null; // Fallback: đầu tiên hoặc null.
  },
});

console.log(selectedId()); // P01.
selectedId.set('P02');
console.log(selectedId()); // P02.

products.set([
  { id: 'P03', name: 'Màn hình mới', price: 2_300_000 },
  { id: 'P02', name: 'Chuột mới', price: 170_000 },
]);
console.log(selectedId()); // P02, dù thứ tự đã thay đổi.

products.set([
  { id: 'P04', name: 'Tai nghe', price: 450_000 },
  { id: 'P05', name: 'Loa', price: 720_000 },
]);
console.log(selectedId()); // P04, vì P02 không còn hợp lệ.

products.set([]);
console.log(selectedId()); // null.
```

### Giải thích từng phần

1. `source: products` khai báo danh sách hiện hành là nguồn điều khiển việc xác định lại lựa chọn.
2. `newProducts` là giá trị của nguồn trong lần đánh giá mới, không cần gọi lại `products()` để kiểm tra cùng dữ liệu.
3. `previous?.value` cho phép biết lựa chọn cũ. Lần đầu tính có thể chưa có `previous`, vì vậy `?? null` tạo giá trị khởi đầu rõ ràng.
4. `some(product => product.id === priorId)` kiểm tra **tính hợp lệ theo ID**, thay vì đòi đúng cùng object reference.
5. Nếu ID cũ vẫn có trong danh sách mới, giữ nó. Nếu không, lấy ID phần tử đầu hoặc `null` khi không có phần tử nào.
6. `selectedId.set('P02')` là thao tác thủ công hợp lệ. Lần thay đổi danh sách tiếp theo sẽ kiểm tra lại giá trị ấy.

Đây là **một state điều chỉnh theo nguồn**, không phải một phép nối đơn thuần của hai Signal như `computed(() => ...)`. Bất biến hợp lệ được đặt trong đúng một hàm.

### Theo dõi chuỗi sự kiện

| Thời điểm | Danh sách mới | Hành động | `selectedId()` |
| --- | --- | --- | --- |
| Khởi tạo | P01, P02, P03 | Chưa click | P01 |
| Sau click | Không đổi | Chọn P02 | P02 |
| Tải lại | P03, P02 | Danh sách đổi thứ tự | **P02** |
| Tải lại | P04, P05 | P02 bị loại | **P04** |
| Tải lại | Rỗng | API trả `[]` | **null** |
| Tải lại | P05, P06 | Có dữ liệu trở lại | **P05** |

Đối với một yêu cầu “chỉ giữ lựa chọn còn hợp lệ”, bảng này là tài liệu hành vi cần được chuyển thành unit test.

## 6. Vì sao nên lưu ID thay vì giữ object sản phẩm?

Một sản phẩm có thể được tải lại thành **object mới cùng ID**:

```ts
const oldProduct = {
  id: 'P02',
  name: 'Chuột',
  price: 180_000,
};

const refreshedProduct = {
  id: 'P02',
  name: 'Chuột',
  price: 170_000,
};

console.log(oldProduct === refreshedProduct); // false.
console.log(oldProduct.id === refreshedProduct.id); // true.
```

Nếu `selectedProduct` giữ object cũ và kiểm tra bằng `newProducts.includes(selectedProduct)`, việc tải lại có thể làm ứng dụng tưởng sản phẩm không còn tồn tại dù ID P02 vẫn có. Ngoài ra, object cũ có thể chứa giá, trạng thái hoặc quyền đã lỗi thời.

Nên lưu:

```ts
const selectedId = linkedSignal<readonly Product[], string | null>({
  source: products,
  computation: (list, previous) => {
    const id = previous?.value ?? null;
    return id !== null && list.some(item => item.id === id)
      ? id
      : (list[0]?.id ?? null);
  },
});

const selectedProduct = computed(
  () => products().find(product => product.id === selectedId()) ?? null,
);
```

Ở đây `selectedProduct` là **computed chỉ đọc**; nó luôn lấy object thuộc danh sách hiện hành. Người dùng chỉ ghi `selectedId`, không ghi đồng thời hai nguồn sự thật.

### Quy tắc ID phải thực sự ổn định

Việc dùng ID không có nghĩa mọi trường `id` đều đáng tin:

- ID phải duy nhất trong tập lựa chọn hiện hành.
- Một ID không được dùng lại cho một thực thể khác theo cách làm sai nghĩa lựa chọn.
- Nếu ID chỉ duy nhất trong một danh mục hoặc tenant, cần dùng **khóa ghép** như `tenantId + ':' + productId`.
- Khi thay nguồn dữ liệu sang một ngữ cảnh hoàn toàn khác, việc giữ ID giống nhau có thể không còn đúng nghiệp vụ; cần thêm ngữ cảnh vào nguồn hoặc đặt lại lựa chọn có chủ đích.

`linkedSignal` giải quyết **quy tắc liên kết state**, không tự sửa một hợp đồng định danh dữ liệu bị thiết kế sai.

## 7. Chỉ cho chọn những ID hợp lệ

Hàm `computation` xác minh lựa chọn khi **nguồn thay đổi**, nhưng ứng dụng vẫn cần kiểm soát đầu vào người dùng lúc gọi `set()`. Nếu một handler tùy ý gọi `selectedId.set('P999')` khi danh sách không chứa P999, linked Signal có thể giữ giá trị không hợp lệ **cho đến lần nguồn thay đổi tiếp theo**.

Giải pháp đơn giản là chỉ cho UI chọn ID có trong danh sách hiện hành:

```ts
function chooseProduct(id: string): void {
  const list = products();

  if (!list.some(product => product.id === id)) {
    return; // Bỏ ý định chọn một mục không có trong nguồn hợp lệ.
  }

  selectedId.set(id);
}
```

Đoạn code này nằm trong ngữ cảnh có `products` và `selectedId` như phần trước. Nó tạo **hai chốt bảo vệ khác nhau**:

1. **Đầu vào:** không nhận ID không có trong danh sách hiện hành.
2. **Cập nhật nguồn:** khi danh sách thay đổi, `linkedSignal` tự điều chỉnh giá trị đã chọn theo danh sách mới.

Nếu người dùng chọn trong lúc dữ liệu đang tải, cần có hợp đồng UI rõ ràng: khóa nút, chờ dữ liệu xác nhận, hoặc chấp nhận thao tác vào một danh sách đã xác nhận trước đó với nhãn phù hợp. Đừng chỉ kiểm tra tính hợp lệ dựa trên một danh sách rỗng giả được phát lúc HTTP chưa trả lời.

## 8. Fallback khi lựa chọn biến mất là quyết định nghiệp vụ

Hàm ví dụ chọn **mục đầu danh sách** nếu ID cũ không còn. Nhưng đó không phải lựa chọn duy nhất:

| Chính sách | Quy tắc | Phù hợp khi |
| --- | --- | --- |
| Chọn mục đầu | `list[0]?.id ?? null` | Màn hình cần luôn có mục được chọn khi có dữ liệu. |
| Không chọn gì | `null` | Người dùng phải chủ động chọn, hoặc lựa chọn cũ biến mất cần được thông báo. |
| Chọn mục gần vị trí cũ | Tính theo vị trí trước và độ dài danh sách mới | Danh sách liên tục như hộp thư, nơi giữ vị trí giúp thao tác nhanh. |
| Chọn theo ưu tiên | Chọn mục được đánh dấu mặc định, mục gần nhất hoặc có quyền sử dụng | Nghiệp vụ có tiêu chí rõ hơn thứ tự danh sách. |
| Giữ tạm nhưng đánh dấu không hợp lệ | Tách `requestedId` và `validatedSelection` | Cần giải thích rằng lựa chọn cũ không còn và đề nghị người dùng quyết định. |

Nếu muốn **không tự chọn mục khác** khi mục trước bị loại:

```ts
const selectedId = linkedSignal<readonly Product[], string | null>({
  source: products,
  computation: (list, previous) => {
    const oldId = previous?.value ?? null;

    return oldId !== null && list.some(item => item.id === oldId)
      ? oldId
      : null;
  },
});
```

Khi danh sách ban đầu có sản phẩm nhưng chưa từng chọn, `selectedId` vẫn `null`. Đây là hành vi hợp lệ nếu yêu cầu UI là “không được tự chọn”. Điều quan trọng là người học phải **viết rõ hợp đồng của fallback** trước khi chọn implementation.

### Thông báo khi mục đã chọn bị loại

Không nên dùng chính `linkedSignal` để gửi toast ngay trong `computation`:

```ts
// Không nên: tạo tác dụng phụ bên trong computation.
const selection = linkedSignal({
  source: products,
  computation: (list, previous) => {
    // toast.error('Sản phẩm đã mất');  // Tránh.
    return list[0]?.id ?? null;
  },
});
```

Hàm `computation` cần mô tả phép tính trạng thái. Nếu nghiệp vụ muốn thông báo, có thể phát **một sự kiện ở ranh giới xử lý dữ liệu** hoặc có một effect riêng theo dõi một **transition đã định nghĩa**. Tách tính state khỏi tác dụng phụ để tránh thông báo lặp khi dependency được đánh giá lại.

## 9. Khi nguồn đang tải: đừng coi `loading` là danh sách rỗng

Trong ứng dụng có HTTP, một mô hình thường gặp là:

```ts
type CatalogState =
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'failed'; query: string; message: string };
```

Nếu viết:

```ts
const visibleProducts = computed(() =>
  catalog().kind === 'ready' ? catalogProducts(catalog()) : [],
);
```

và dùng `visibleProducts` làm `source` cho `linkedSignal`, mỗi lần tải mới có thể khiến danh sách tạm thành `[]`, từ đó xóa lựa chọn dù **chưa có bằng chứng sản phẩm bị loại**. Đoạn trên chỉ là sơ đồ logic, trong đó `catalog` và `catalogProducts` được giả định đã định nghĩa.

Có hai chiến lược hợp lệ:

1. **Reset ngay khi bắt đầu truy vấn:** lựa chọn cũ không còn ý nghĩa khi đổi bộ lọc/ngữ cảnh. Khi đó xóa ở `loading` là quyết định có chủ đích.
2. **Giữ ID trong lúc chờ:** chỉ xác minh lại khi nguồn có trạng thái `ready` với danh sách được xác nhận. Trong lúc `loading` hoặc `failed`, không trình bày chi tiết cũ như kết quả hiện hành.

Bài này dùng chiến lược thứ hai:

```ts
type CatalogState =
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'failed'; query: string; message: string };

const catalog = signal<CatalogState>({
  kind: 'loading',
  query: '',
});

const selectedId = linkedSignal<CatalogState, string | null>({
  source: catalog,
  computation: (state, previous) => {
    const priorId = previous?.value ?? null;

    if (state.kind !== 'ready') {
      return priorId; // Chưa có danh sách mới để xác minh.
    }

    return priorId !== null &&
      state.products.some(product => product.id === priorId)
      ? priorId
      : (state.products[0]?.id ?? null);
  },
});

const selectedProduct = computed(() => {
  const state = catalog();
  if (state.kind !== 'ready') return null;

  return state.products.find(item => item.id === selectedId()) ?? null;
});
```

### Phân biệt giữ ID và hiển thị chi tiết

- **`selectedId`** có thể giữ P02 trong lúc tải, để nếu P02 vẫn còn ở danh sách mới thì không mất thao tác người dùng.
- **`selectedProduct`** trả `null` trong lúc `loading` hoặc `failed`. UI không ghép giá/tên của P02 từ danh sách cũ vào truy vấn chưa xác nhận.
- Khi `ready([P02, P03])` đến, `linkedSignal` giữ P02.
- Khi `ready([P04])` đến, `linkedSignal` đổi sang P04.
- Khi `ready([])` đến, `linkedSignal` đổi sang `null`.

Đây là sự khác biệt giữa **ký ức về lựa chọn** và **một kết quả đã được xác minh trong dữ liệu hiện hành**.

## 10. Component Angular hoàn chỉnh: tìm kiếm, tải lại và giữ lựa chọn

Ví dụ sử dụng một ô tìm kiếm, một danh sách sản phẩm và khu vực chi tiết. API giả định `GET /api/products?q=...` trả `Product[]`. Ứng dụng đã cấu hình `provideHttpClient()` trong phần bootstrap.

Điểm thiết kế chính:

- `query` là Signal do người dùng cập nhật.
- `toObservable(query)` đưa query vào RxJS; `switchMap` điều phối HTTP GET theo truy vấn mới nhất.
- `catchError` ở **inner HTTP** để một request lỗi không chấm dứt luồng nhập liệu.
- `toSignal()` cung cấp trạng thái tải/ready/failed cho Angular template và quản lý subscription.
- `linkedSignal` gắn lựa chọn với **danh sách đã tải thành công**, dùng `previous?.value` khi nguồn thay đổi.
- `computed` dẫn xuất object sản phẩm hiện hành từ ID và danh sách, tránh giữ object cũ.

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  linkedSignal,
  signal,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

type CatalogState =
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'failed'; query: string; message: string };

@Component({
  selector: 'app-product-picker',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search">Tìm sản phẩm</label>
    <input
      id="search"
      type="search"
      [value]="query()"
      (input)="changeQuery($event)"
    />

    @if (visibleState(); as state) {
      @switch (state.kind) {
        @case ('loading') {
          <p role="status">Đang tải "{{ state.query }}"...</p>
        }
        @case ('failed') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('ready') {
          @if (state.products.length === 0) {
            <p>Không có sản phẩm phù hợp.</p>
          } @else {
            <fieldset>
              <legend>Chọn sản phẩm</legend>
              @for (product of state.products; track product.id) {
                <label>
                  <input
                    type="radio"
                    name="selected-product"
                    [value]="product.id"
                    [checked]="selectedId() === product.id"
                    (change)="chooseProduct(product.id)"
                  />
                  {{ product.name }}
                </label>
              }
            </fieldset>

            @if (selectedProduct(); as selected) {
              <section>
                <h2>{{ selected.name }}</h2>
                <p>Giá: {{ selected.price }} đ</p>
              </section>
            }
          }
        }
      }
    }
  `,
})
export class ProductPickerComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  private readonly requestState = toSignal(
    toObservable(this.query).pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query =>
        this.http.get<readonly Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((products): CatalogState => ({
            kind: 'ready',
            query,
            products,
          })),
          catchError(() =>
            of<CatalogState>({
              kind: 'failed',
              query,
              message: 'Không thể tải danh sách. Hãy thử lại.',
            }),
          ),
          startWith({ kind: 'loading', query } as CatalogState),
        ),
      ),
    ),
    {
      initialValue: {
        kind: 'loading',
        query: '',
      } as CatalogState,
    },
  );

  // Nếu input đổi trước khi toObservable phát truy vấn mới,
  // không tạm hiển thị danh sách của query cũ dưới nhãn query mới.
  readonly visibleState = computed<CatalogState>(() => {
    const query = this.query().trim();
    const state = this.requestState();
    return state.query === query
      ? state
      : { kind: 'loading', query };
  });

  readonly selectedId = linkedSignal<CatalogState, string | null>({
    source: this.visibleState,
    computation: (state, previous) => {
      const priorId = previous?.value ?? null;

      if (state.kind !== 'ready') {
        return priorId; // Giữ ID khi đang tải/lỗi, không xác minh vội.
      }

      if (priorId !== null &&
          state.products.some(product => product.id === priorId)) {
        return priorId;
      }

      return state.products[0]?.id ?? null;
    },
  });

  readonly selectedProduct = computed(() => {
    const state = this.visibleState();
    if (state.kind !== 'ready') return null;

    const id = this.selectedId();
    return state.products.find(product => product.id === id) ?? null;
  });

  changeQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }

  chooseProduct(id: string): void {
    const state = this.visibleState();
    if (state.kind !== 'ready') return;

    if (!state.products.some(product => product.id === id)) return;
    this.selectedId.set(id);
  }
}
```

### Đọc luồng trạng thái theo thời gian

```text
t0: query = ""; API trả [P01, P02]
    visibleState = ready([P01, P02])
    selectedId = P01; selectedProduct = object P01 hiện hành

t1: người dùng chọn P02
    selectedId.set("P02")
    selectedProduct = object P02 hiện hành

t2: người dùng nhập "chuột"; HTTP mới bắt đầu
    visibleState = loading("chuột")
    selectedId có thể nhớ P02; selectedProduct = null

t3: HTTP trả [P03, P02] với object P02 được cập nhật
    visibleState = ready([P03, P02])
    selectedId = P02; selectedProduct = object P02 MỚI

t4: người dùng tìm "tai nghe"; HTTP trả [P04]
    selectedId = P04; selectedProduct = object P04

t5: API trả []
    selectedId = null; selectedProduct = null
```

Đây là **hành vi phản ứng với nguồn**, không phải một chuỗi lệnh imperative cần nhớ cập nhật ở nhiều nơi. `linkedSignal` chịu trách nhiệm giữ/chuyển ID; `computed` chịu trách nhiệm ánh xạ ID sang object hiện hành; RxJS chịu trách nhiệm điều phối yêu cầu bất đồng bộ.

### Vì sao có `visibleState`?

`toObservable(query)` dựa trên cơ chế effect/stabilization của Angular. Khi `query.set(...)` chạy, Observable mới **không nhất thiết phát đồng bộ trong cùng call stack**. Có thể tồn tại một khoảng ngắn mà input đã hiển thị query mới nhưng `requestState` vẫn giữ response của query trước.

`visibleState` đối chiếu `requestState.query` với `query().trim()` và tạm hiển thị `loading` nếu chưa khớp. Điều này tránh trình bày dữ liệu A dưới từ khóa B. Khi HTTP mới phát `ready` hoặc `failed` với query hiện hành, `visibleState` chuyển theo.

Nếu nghiệp vụ muốn giữ dữ liệu cũ trong lúc tải lại (*stale-while-revalidate*), phải ghi rõ `previousQuery` và trạng thái `refreshing`, không để người dùng hiểu nhầm danh sách ấy thuộc truy vấn mới.

### Vai trò của `switchMap` và vòng đời

`switchMap` unsubscribe inner HTTP cũ khi query Observable phát một từ khóa mới. Nó ngăn kết quả cũ được chuyển vào luồng VM đang theo dõi. Tuy vậy, nếu đầu vào có bước ổn định hoặc debounce, thời điểm hủy phụ thuộc **lúc query mới thực sự phát vào `switchMap`**, không mặc nhiên đúng thời điểm từng ký tự được nhập.

`toSignal` mặc định tự dọn subscription theo injection context của component. Vì vậy không cần gọi `subscribe()` thủ công chỉ để đọc danh sách. Việc unsubscribe/abort HTTP ở phía client **không phải bằng chứng máy chủ đã rollback một tác vụ ghi**; ví dụ này dùng GET chỉ để đọc dữ liệu.

## 11. Chi tiết `previous` và ranh giới tính lại

Ở dạng `linkedSignal({ source, computation })`, `previous` cho phép tham khảo giá trị tính lần trước, nhưng không phải một kho lịch sử vô hạn. Nó cung cấp ngữ cảnh của lần tính trước theo API:

```ts
const selectedId = linkedSignal<readonly Product[], string | null>({
  source: products,
  computation: (currentList, previous) => {
    // previous có thể undefined ở lần tính đầu.
    const lastId = previous?.value ?? null;
    // previous?.source là giá trị nguồn của lần tính trước.

    return lastId !== null &&
      currentList.some(product => product.id === lastId)
      ? lastId
      : (currentList[0]?.id ?? null);
  },
});
```

**Hai lưu ý:**

1. Đừng nhầm `previous.value` với giá trị của chính `source`. `previous.value` là **giá trị của linked Signal**; `previous.source` là nguồn của lần tính trước.
2. Không dùng `selectedId()` bên trong hàm `computation` để “đọc lại lựa chọn của chính mình”. Bạn đang tính chính `selectedId`; cách đó tạo vòng phụ thuộc/đọc không có ý nghĩa. Dùng `previous?.value` được API cung cấp.

### Phụ thuộc động có thể làm kết quả bị tính lại ngoài dự định

Signal/`computed` theo dõi các Signal được đọc trong lần thực thi. Để quy tắc lựa chọn dễ dự đoán, hàm `computation` nên dựa vào `source` được cung cấp và `previous`, tránh đọc thêm Signal khác nếu không thực sự là dependency của lựa chọn.

Nếu danh sách hợp lệ phụ thuộc vào **cả danh mục và quyền truy cập**, hãy tạo một nguồn gồm các yếu tố ấy:

```ts
const context = computed(() => ({
  category: currentCategory(),
  available: products(),
  permissions: permissionState(),
}));

const selectedId = linkedSignal({
  source: context,
  computation: (ctx, previous) => {
    const allowed = ctx.available.filter(product =>
      ctx.permissions.canSelect(product.id, ctx.category),
    );
    const prior = previous?.value ?? null;
    return prior !== null && allowed.some(product => product.id === prior)
      ? prior
      : (allowed[0]?.id ?? null);
  },
});
```

Đoạn này là **mẫu kiến trúc** trong ngữ cảnh có `currentCategory`, `products`, `permissionState` đã định nghĩa. Một computed nguồn tập hợp các yếu tố xác định tính hợp lệ để lý do reset được tường minh. Trong hệ thống thật, quy tắc quyền phải có dữ liệu đã xác nhận; không suy ra không có quyền chỉ vì permission API chưa phản hồi.

### Bình đẳng giá trị và việc thay đổi danh sách

Nếu nguồn là `signal<readonly Product[]>`, **cập nhật bất biến** sẽ giúp Angular nhận biết thay đổi:

```ts
products.update(list =>
  list.map(item => item.id === 'P02'
    ? { ...item, price: 190_000 }
    : item,
  ),
);
```

Không sửa trực tiếp `products().push(...)` hoặc mutate object rồi `products.set(sameArray)`. Với so sánh mặc định theo `Object.is`, giữ nguyên tham chiếu có thể làm dependency không được thông báo. Nếu nguồn không báo thay đổi, `linkedSignal` cũng không có cơ sở tính lại hợp lệ.

Không nên dùng hàm `equal` tùy chỉnh để “che” mọi thay đổi về danh sách: nếu equality coi hai danh sách khác nhau là bằng nhau thì quy tắc lựa chọn có thể không được đánh giá lại khi thực tế một ID bị xóa. Bất kỳ tối ưu equality nào cũng phải bảo toàn các thay đổi có ảnh hưởng đến tính hợp lệ.

## 12. Những tình huống biên phải định nghĩa từ đầu

### Danh sách được sắp xếp lại

Lựa chọn **không nên đổi** chỉ vì thứ tự thay đổi nếu ID cũ vẫn tồn tại. Quy tắc `some(id === previous.value)` đáp ứng điều đó. Dạng rút gọn chỉ lấy `list[0]` thì không.

### Mục bị xóa

`selectedId` phải theo fallback. Nếu business yêu cầu “nhắc người dùng chọn lại”, fallback `null` thường đúng hơn tự động chuyển sang một sản phẩm khác.

### Cùng ID nhưng dữ liệu object thay đổi

Giữ ID và để `selectedProduct = computed(...)` đọc **object mới** từ danh sách mới. Đừng giữ `selectedProductObject` độc lập không được đồng bộ.

### Danh sách thành công rỗng

`ready([])` xác nhận không có lựa chọn hợp lệ → `selectedId === null`. Đây là kết quả dữ liệu, không phải lỗi.

### Loading hoặc error

Không tự thay bằng `[]` nếu chưa có kết quả cuối. Theo chính sách của bài, giữ `selectedId` tạm thời nhưng không dùng để hiển thị chi tiết đã xác nhận khi state chưa `ready`.

### Danh sách mới là một trang phân trang

“Hợp lệ” có thể nghĩa là thuộc **trang hiện tại** hoặc thuộc **toàn bộ tập kết quả**. Nếu muốn giữ lựa chọn xuyên trang, không thể chỉ kiểm tra `itemsOnCurrentPage.some(...)` rồi kết luận ID đã mất khỏi toàn bộ dữ liệu. Cần chuyển nguồn xác minh thành tập ID hợp lệ đúng phạm vi, hoặc cho phép lựa chọn nằm ngoài trang đang xem với trạng thái riêng.

### Đổi tài khoản/tenant

Nếu ID P02 ở tenant A và tenant B là hai thực thể khác, không được giữ P02 chỉ vì chuỗi ID trùng. Đưa namespace vào khóa hoặc đặt lại khi tenant đổi. Quy tắc này thuộc **miền nghiệp vụ**, không phải mặc định của `linkedSignal`.

### Người dùng chọn ID không có trong danh sách

`linkedSignal.set()` vẫn là API ghi; dùng validation ở handler/service để giữ invariant ngay tại thời điểm thao tác, không chờ nguồn đổi lần nữa.

## 13. Kiểm thử không cần DOM: giữ lựa chọn theo từng lần đổi nguồn

Một ưu điểm của `linkedSignal` là có thể kiểm thử logic state đồng bộ bằng `signal()` và các giá trị giả lập, không cần HTTP thực.

### Test 1: vẫn giữ P02 sau reorder, đổi sang fallback khi mất P02

```ts
import { linkedSignal, signal } from '@angular/core';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

describe('linkedSignal selection', () => {
  it('giữ ID hợp lệ và chọn fallback khi ID biến mất', () => {
    const products = signal<readonly Product[]>([
      { id: 'P01', name: 'Bàn phím', price: 320_000 },
      { id: 'P02', name: 'Chuột', price: 180_000 },
      { id: 'P03', name: 'Màn hình', price: 2_500_000 },
    ]);

    const selectedId = linkedSignal<readonly Product[], string | null>({
      source: products,
      computation: (list, previous) => {
        const prior = previous?.value ?? null;
        return prior !== null && list.some(item => item.id === prior)
          ? prior
          : (list[0]?.id ?? null);
      },
    });

    expect(selectedId()).toBe('P01');
    selectedId.set('P02');
    expect(selectedId()).toBe('P02');

    products.set([
      { id: 'P03', name: 'Màn hình', price: 2_400_000 },
      { id: 'P02', name: 'Chuột mới', price: 175_000 },
    ]);
    expect(selectedId()).toBe('P02'); // Vẫn hợp lệ dù reorder.

    products.set([
      { id: 'P04', name: 'Tai nghe', price: 450_000 },
    ]);
    expect(selectedId()).toBe('P04'); // Fallback.

    products.set([]);
    expect(selectedId()).toBeNull();
  });
});
```

Test này có cả thao tác ghi thủ công `set('P02')` và các lần thay đổi nguồn. Nó kiểm tra trực tiếp yêu cầu quan trọng nhất của bài: **không làm mất lựa chọn còn hợp lệ, nhưng không giữ lựa chọn mồ côi**.

### Test 2: khác biệt giữa loading và ready rỗng

```ts
import { linkedSignal, signal } from '@angular/core';

type CatalogState =
  | { kind: 'loading' }
  | { kind: 'ready'; ids: readonly string[] }
  | { kind: 'failed' };

describe('selection with async state', () => {
  it('không xóa ID khi chỉ đang tải, nhưng xóa khi ready([])', () => {
    const catalog = signal<CatalogState>({
      kind: 'ready',
      ids: ['P01', 'P02'],
    });

    const selectedId = linkedSignal<CatalogState, string | null>({
      source: catalog,
      computation: (state, previous) => {
        const prior = previous?.value ?? null;
        if (state.kind !== 'ready') return prior;

        return prior !== null && state.ids.includes(prior)
          ? prior
          : (state.ids[0] ?? null);
      },
    });

    expect(selectedId()).toBe('P01');
    selectedId.set('P02');
    catalog.set({ kind: 'loading' });
    expect(selectedId()).toBe('P02');

    catalog.set({ kind: 'ready', ids: ['P03', 'P02'] });
    expect(selectedId()).toBe('P02');

    catalog.set({ kind: 'ready', ids: [] });
    expect(selectedId()).toBeNull();
  });
});
```

Lưu ý: trong bài toán thật, **không được suy ra state `ready` từ một giá trị khởi tạo giả**. Test này chủ động đưa vào các trạng thái đã biết để xác minh quy tắc.

### Test 3: selectedProduct phải dùng object mới

```ts
import { computed, linkedSignal, signal } from '@angular/core';

describe('selectedProduct derived from current list', () => {
  it('giữ ID nhưng đọc lại giá mới từ object mới', () => {
    const products = signal<readonly Product[]>([
      { id: 'P01', name: 'Chuột', price: 100 },
    ]);
    const selectedId = linkedSignal<readonly Product[], string | null>({
      source: products,
      computation: (list, previous) => {
        const prior = previous?.value ?? null;
        return prior !== null && list.some(item => item.id === prior)
          ? prior
          : (list[0]?.id ?? null);
      },
    });
    const selectedProduct = computed(() =>
      products().find(item => item.id === selectedId()) ?? null,
    );

    expect(selectedId()).toBe('P01');
    expect(selectedProduct()?.price).toBe(100);

    products.set([{ id: 'P01', name: 'Chuột', price: 120 }]);
    expect(selectedId()).toBe('P01');
    expect(selectedProduct()?.price).toBe(120);
  });
});
```

Ở đây `Product` là interface đã định nghĩa ở Test 1; khi tách các test thành file độc lập, hãy import kiểu chung từ một module model. Mục đích test là xác minh **cùng ID nhưng dữ liệu hiển thị mới nhất**, không phải so sánh object cũ với object mới theo tham chiếu.

## 14. Kiểm thử tích hợp Angular và HTTP: response cũ không điều khiển lựa chọn

Kiểm thử với `HttpTestingController` giúp xác minh một request GET cũ bị hủy ở phía client khi truy vấn mới phát. Với component ví dụ ở phần 10, có thể dựng một test Angular rồi điều khiển HTTP theo ý muốn.

### Kịch bản tích hợp

1. Tạo `ProductPickerComponent` và cho nguồn query ban đầu phát.
2. Flush response ban đầu với `[P01, P02]`.
3. Chọn P02. Xác minh `selectedId() === 'P02'`.
4. Đổi query sang bộ lọc mới; xác minh vùng hiển thị chuyển sang loading (không trình bày danh sách cũ).
5. Cho response mới chứa `[P03, P02]` với giá mới; xác minh vẫn chọn P02 và hiển thị giá mới.
6. Đổi query lần nữa khi request trước vẫn chờ; xác minh request cũ bị unsubscribe theo backend test.
7. Flush `[P04]`; xác minh lựa chọn đổi sang P04.
8. Flush `[]` ở lượt tiếp theo; xác minh `selectedId()` là `null`.

### Ví dụ kiểm thử state của component

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { ProductPickerComponent } from './product-picker.component';

describe('ProductPickerComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('giữ P02 khi danh sách tải lại vẫn có P02', fakeAsync(() => {
    const backend = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ProductPickerComponent);
    fixture.detectChanges();
    tick(); // Cho các hiệu ứng đồng bộ hóa Angular phát query ban đầu.

    const initial = backend.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === '',
    );
    initial.flush([
      { id: 'P01', name: 'Bàn phím', price: 320_000 },
      { id: 'P02', name: 'Chuột', price: 180_000 },
    ]);
    fixture.detectChanges();
    expect(fixture.componentInstance.selectedId()).toBe('P01');

    fixture.componentInstance.chooseProduct('P02');
    expect(fixture.componentInstance.selectedId()).toBe('P02');

    fixture.componentInstance.query.set('chuột');
    fixture.detectChanges();
    tick(); // Xử lý query mới, không chờ HTTP chưa được flush.

    const refreshed = backend.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === 'chuột',
    );
    refreshed.flush([
      { id: 'P03', name: 'Màn hình', price: 2_400_000 },
      { id: 'P02', name: 'Chuột mới', price: 175_000 },
    ]);
    fixture.detectChanges();

    expect(fixture.componentInstance.selectedId()).toBe('P02');
    expect(fixture.componentInstance.selectedProduct()?.price).toBe(175_000);

    fixture.destroy();
    backend.verify();
  }));
});
```

**Lưu ý kiểm thử Angular:** thời điểm `toObservable()` phát phụ thuộc quá trình đồng bộ hóa/effect của Angular. Ví dụ sử dụng `fixture.detectChanges()` và `tick()` trong vùng `fakeAsync` để xử lý tác vụ đang chờ của test trước khi kiểm tra request. Không dùng `whenStable()` để chờ trong lúc HTTP giả lập chưa được `flush()`, vì request đang mở có thể khiến ứng dụng chưa ổn định. Trong ứng dụng cụ thể, cần dùng cơ chế flush phù hợp với phiên bản Angular và môi trường test (Zone.js hoặc zoneless); không dùng `setTimeout` cố định như bằng chứng luôn đúng.

Khi muốn kiểm thử hủy request cũ, hãy tạo request A nhưng **chưa flush**, thay query sang B, chờ các effect phù hợp rồi kiểm tra `requestA.cancelled` ở tầng HTTP test. Đó là xác minh hủy subscription phía client; không khẳng định máy chủ đã hủy toàn bộ việc xử lý A.

## 15. Bẫy triển khai thường gặp

### Bẫy 1: dùng `computed(() => products()[0])` làm selection nhưng vẫn muốn `set()`

`computed` là Signal dẫn xuất chỉ đọc. Nếu cần người dùng ghi lựa chọn, dùng `linkedSignal` hoặc một WritableSignal với quy tắc cập nhật riêng. `computed` phù hợp cho `selectedProduct` sau khi đã có ID.

### Bẫy 2: dùng `signal('P02')` rồi bỏ quên lúc danh sách thay đổi

`signal` không tự kiểm tra membership. Nếu bỏ mọi thứ vào event handler, một lần cập nhật danh sách từ HTTP hoặc store có thể bỏ qua việc sửa lựa chọn.

### Bẫy 3: dùng `linkedSignal(() => list()[0])` và tưởng nó sẽ giữ mục đã chọn

Dạng rút gọn đặt lại theo biểu thức khi nguồn thay đổi. Muốn **giữ giá trị cũ nếu còn hợp lệ**, dùng `previous?.value` trong biến thể `{ source, computation }`.

### Bẫy 4: dùng `includes(object)` để kiểm tra lựa chọn sau API refetch

Object mới cùng ID không cùng reference; việc so sánh object có thể làm mất lựa chọn. Lưu ID và dẫn xuất object mới từ danh sách hiện hành.

### Bẫy 5: phát `[]` lúc HTTP đang loading

`[]` là dữ liệu rỗng đã được xác nhận **chỉ khi API thật sự trả rỗng**. Nếu thay dữ liệu chưa có bằng mảng rỗng, linked Signal có thể xóa lựa chọn quá sớm.

### Bẫy 6: chỉ dựa vào `computation` để chặn mọi `set()` không hợp lệ

`computation` bảo vệ khi **source thay đổi**; code khác vẫn có thể gọi `selectedId.set('bad-id')`. Kiểm tra đầu vào ở API chọn/handler, hoặc thiết kế lớp state hạn chế quyền ghi.

### Bẫy 7: giữ object cũ như state độc lập và quên làm mới chi tiết

Với cùng ID P02, server có thể trả giá mới. `selectedProduct = computed(() => currentList.find(...))` giúp không hiển thị giá cũ đã lỗi thời.

### Bẫy 8: chuyển dữ liệu sang tenant khác nhưng vẫn giữ ID cũ theo chuỗi

ID giống nhau không đủ bảo đảm cùng thực thể trong mọi phạm vi. Chọn khóa gồm ngữ cảnh hoặc reset khi thay đổi miền dữ liệu.

### Bẫy 9: thực hiện HTTP hoặc toast bên trong `computation`

`linkedSignal` là ranh giới dẫn xuất state, không phải nơi thích hợp để sinh tác dụng phụ. Dùng handler/effect có kiểm soát cho thao tác ngoài, giữ phép tính lựa chọn thuần túy.

### Bẫy 10: mutate mảng sản phẩm mà không tạo reference mới

Nếu Signals không nhận biết nguồn thay đổi, linked Signal không có cơ sở tính lại. Dùng `set([...newList])` hoặc `update()` bất biến, tránh `push()` trên mảng đang được giữ.

### Bẫy 11: diễn giải `loading` là “ID không còn”

Đang chờ API không chứng minh mục bị xóa. Quyết định reset ở thời điểm loading phải là chính sách có chủ đích; nếu muốn giữ lựa chọn còn hợp lệ, xác minh lại khi có danh sách `ready`.

### Bẫy 12: dùng nguồn chỉ gồm trang dữ liệu hiện tại cho lựa chọn xuyên trang

Một ID không nằm trong trang 2 không có nghĩa nó bị xóa khỏi mọi trang. Phạm vi kiểm tra hợp lệ phải phù hợp mục tiêu chọn xuyên trang hay chỉ chọn trong trang hiện hành.

## 16. Bài tập thực hành: giữ bộ lọc và lựa chọn sản phẩm

**Bối cảnh:** Màn hình Angular cho phép tìm sản phẩm theo từ khóa và chọn một sản phẩm để xem chi tiết. Danh sách được tải lại qua HTTP khi query thay đổi. API có thể trả kết quả chậm, trả rỗng hoặc lỗi. Người dùng có thể chọn bất kỳ sản phẩm **đang có trong danh sách đã xác nhận**.

**Dữ liệu ban đầu cho bài tập:**

| ID | Tên | Giá |
| --- | --- | ---: |
| P01 | Bàn phím | 320.000 đ |
| P02 | Chuột | 180.000 đ |
| P03 | Màn hình | 2.500.000 đ |

**Chuỗi tình huống độc lập để kiểm tra quy tắc chọn:**

1. Mở trang với `[P01, P02, P03]`, chưa có thao tác chọn. Chính sách fallback là chọn mục đầu.
2. Người dùng chọn P02, sau đó API trả `[P03, P02]` với object P02 mới có giá **175.000 đ**.
3. API trả `[P04, P05]`, P02 không còn trong danh sách.
4. API trả thành công `[]`.
5. API của một lượt khác đang `loading` trước khi trả kết quả.

**Nhiệm vụ:**

1. Định nghĩa `Product`, `products` và `selectedId` với `linkedSignal({ source, computation })`. Giải thích tại sao chọn ID thay vì giữ object.
2. Viết quy tắc `previous?.value` để giữ P02 khi danh sách mới còn P02, kể cả khi P02 đổi vị trí và giá.
3. Xác định fallback khi P02 không còn: chọn mục đầu hoặc `null` theo một chính sách được ghi rõ. Phân biệt hai chính sách trong test.
4. Tạo `selectedProduct = computed(...)` để lấy object hiện hành. Kiểm tra giá hiển thị của P02 chuyển từ 180.000 đ sang 175.000 đ sau khi refresh.
5. Xử lý trạng thái `loading/ready/failed`. Không xóa lựa chọn chỉ vì đang tải nếu chính sách muốn giữ ID tạm thời; không hiển thị chi tiết cũ như kết quả query mới.
6. Tạo handler `chooseProduct(id)` kiểm tra ID có trong danh sách `ready` trước khi gọi `selectedId.set(id)`.
7. Kết hợp `toObservable(query)`, `switchMap`, `HttpClient.get` và `toSignal`; chứng minh response GET cũ không ghi đè danh sách đang hiển thị.
8. Viết unit test cho các trường hợp reorder, ID bị loại, danh sách rỗng và object mới cùng ID.
9. Viết một Angular HTTP test: chọn P02, tải lại danh sách còn P02, xác minh radio vẫn chọn P02 và phần chi tiết đọc giá mới.
10. Mở rộng: nếu lựa chọn cần tồn tại xuyên trang phân trang, hãy xác định vì sao chỉ kiểm tra mảng sản phẩm của trang hiện tại là chưa đủ.

### Tự đối chiếu

Với chính sách **chọn mục đầu khi không còn lựa chọn hợp lệ**, kết quả tương ứng là:

```text
[P01, P02, P03] -> P01
click P02        -> P02
[P03, P02]       -> P02 (giá hiển thị từ object mới)
[P04, P05]       -> P04
[]               -> null
loading          -> chỉ giữ ID tạm theo chính sách, không xác nhận dữ liệu
```

Bạn nên tự trả lời được: **“Tại lần cập nhật này, có đủ bằng chứng để kết luận ID cũ không hợp lệ chưa?”** Nếu câu trả lời là chưa, đừng thay nó bằng một giá trị giả chỉ để màn hình có dữ liệu.

## 17. Tổng kết

1. **`linkedSignal` phù hợp với state vừa dẫn xuất vừa cho phép người dùng ghi đè.** Lựa chọn một item là ví dụ điển hình: phụ thuộc danh sách nhưng vẫn nhận thao tác click.
2. **`computed` không thay thế được một lựa chọn có thể ghi.** Nó thích hợp để tính `selectedProduct` từ `selectedId` và danh sách hiện hành.
3. **Giữ lựa chọn qua thay đổi danh sách cần `previous?.value`.** Dùng `source/computation` để giữ ID nếu còn hợp lệ; nếu không, áp dụng fallback rõ ràng.
4. **So sánh theo định danh ổn định, không theo object reference.** Object từ API có thể đổi dù ID không đổi; phần chi tiết nên đọc object hiện hành.
5. **Phân biệt loading với ready rỗng.** Chưa có dữ liệu không đồng nghĩa không có mục hợp lệ. Việc giữ hay xóa ID khi loading phải là quyết định nghiệp vụ.
6. **Kiểm soát cả đầu vào và nguồn cập nhật.** Handler chặn `set()` không hợp lệ; linked Signal kiểm tra lại khi danh sách mới đến.
7. **Dữ liệu bất đồng bộ vẫn cần RxJS điều phối.** `switchMap` bỏ kết quả GET lỗi thời, `catchError` giữ luồng sự kiện, `toSignal` cung cấp state và vòng đời cho Angular.
8. **Không tạo tác dụng phụ trong `computation`.** Giữ các phép tính state thuần túy, tách HTTP/toast/điều hướng sang ranh giới phù hợp.
9. **Kiểm thử cả hành vi giữ và điều chỉnh.** Reorder, cập nhật object cùng ID, loại bỏ item, danh sách rỗng, loading, kết quả HTTP đến muộn và thay đổi ngữ cảnh đều cần được xem xét.

**Nguyên tắc cuối:** một lựa chọn tốt không chỉ là ID người dùng vừa click, mà là **ID vẫn có ý nghĩa trong tập dữ liệu hiện hành**. `linkedSignal` giúp diễn đạt quy tắc ấy ngay tại nơi sở hữu state, thay vì sửa lựa chọn thủ công ở mọi callback cập nhật danh sách.
