# Ánh xạ trên danh sách, giá trị tùy chọn và kết quả có thể lỗi

Trong **FUNCTIONAL_PROGRAMMING**, một nhu cầu xuất hiện liên tục là biến đổi dữ liệu bằng một hàm nhưng **giữ lại ngữ cảnh** chứa dữ liệu đó. Một danh sách chứa nhiều phần tử, một giá trị tùy chọn có thể hiện diện hoặc vắng mặt, còn một kết quả tính toán có thể thành công hoặc mang thông tin lỗi. Cả ba đều có thể hỗ trợ thao tác **map**: nếu có giá trị phù hợp, áp dụng hàm biến đổi; đồng thời giữ nguyên quy tắc của cấu trúc bao quanh.

Bài học thuộc chương **Functor**, tập trung vào ba hình thức ánh xạ cụ thể: **danh sách (List/Array)**, **giá trị tùy chọn (Option)** và **kết quả có thể lỗi (Result)**. Qua đó, ta hình thành trực giác về Functor như một mô hình ngôn ngữ, liên hệ với hàm bậc cao, dữ liệu bất biến, tính thuần túy, hợp thành hàm và các quy luật đại số. Ta cũng sẽ thấy khi nào **map** là đủ, khi nào cần **flatMap**, và những đánh đổi khi áp dụng phong cách hàm vào mã TypeScript thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả **map** như phép biến đổi từ **A** sang **B** trong khi giữ lại dạng ngữ cảnh **F**.
2. Dùng **Array.map**, viết **mapOption** và **mapResult** với kiểu tổng quát và ví dụ dễ kiểm chứng.
3. Giải thích vì sao **None** không gọi hàm biến đổi và **Err** được truyền tiếp mà không bị thay bằng giá trị thành công.
4. Phát biểu hai luật Functor: **đồng nhất (identity)** và **hợp thành (composition)**, rồi kiểm tra chúng trên ba cấu trúc.
5. Phân biệt map với **filter, flatMap, xử lý lỗi** và việc thực hiện tác dụng phụ.
6. Chọn ngữ cảnh dữ liệu phù hợp cho quy trình nghiệp vụ, nhận diện trường hợp biên và chi phí triển khai.

## 1. Vì sao cùng một kiểu biến đổi lại xuất hiện trong nhiều ngữ cảnh?

Giả sử có hàm thuần túy chuyển số lượng sản phẩm thành nhãn:

~~~ts
const quantityLabel = (quantity: number): string =>
  quantity + " sản phẩm";
~~~

Ta có thể cần áp dụng hàm ấy lên ba loại dữ liệu:

- **Danh sách:** có 0, 1 hoặc nhiều số lượng; cần đổi từng số lượng thành nhãn.
- **Giá trị tùy chọn:** có thể chưa biết số lượng; nếu không có thì giữ trạng thái không có.
- **Kết quả có thể lỗi:** số lượng đã được phân tích thành công, hoặc việc phân tích thất bại với một lý do; nếu thất bại thì giữ nguyên lỗi.

Điểm chung không phải là thao tác trên số, mà là **cách đưa hàm vào bên trong ngữ cảnh** để tác động lên phần giá trị.

| Ngữ cảnh | Ví dụ đầu vào | Kết quả khi map quantityLabel | Điều được giữ |
| --- | --- | --- | --- |
| Array | [2, 5] | ["2 sản phẩm", "5 sản phẩm"] | Dạng danh sách, vị trí và số phần tử |
| Option | Some(2) | Some("2 sản phẩm") | Trạng thái Some/None |
| Option | None | None | Sự vắng mặt |
| Result | Ok(2) | Ok("2 sản phẩm") | Trạng thái thành công |
| Result | Err("Sai dữ liệu") | Err("Sai dữ liệu") | Trạng thái lỗi và thông tin lỗi |

Chữ ký khái niệm của map là:

~~~text
map : F<A> × (A -> B) -> F<B>
~~~

Ở đây **F** không phải một hàm xử lý dữ liệu; nó biểu thị **dạng cấu trúc chứa giá trị**, chẳng hạn Array, Option hoặc Result với kiểu lỗi được giữ cố định. **A -> B** là hàm biến đổi giá trị bên trong. Kết quả đổi phần giá trị từ A thành B nhưng vẫn dùng **cùng dạng cấu trúc F**.

Không phải mọi API có tên map đều là Functor hợp lệ. Ngoài chữ ký kiểu, phép ánh xạ còn phải thỏa **hai quy luật** sẽ phân tích ở mục 6.

## 2. Ánh xạ trên danh sách: Array.map

### 2.1. Áp dụng một hàm lên từng phần tử

JavaScript/TypeScript đã có **Array.prototype.map**:

~~~ts
const quantities = [2, 5, 1];

const labels = quantities.map(
  quantity => quantity + " sản phẩm",
);

console.log(labels);
// ["2 sản phẩm", "5 sản phẩm", "1 sản phẩm"]
console.log(quantities);
// [2, 5, 1] — mảng nguồn vẫn có các giá trị cũ.
~~~

Với mảng thông thường gồm các phần tử hiện diện, map lần lượt gọi hàm biến đổi trên từng phần tử và xây dựng một mảng kết quả. Hàm nhận **phần tử A** và trả về **phần tử B**; số vị trí của mảng được giữ nguyên.

~~~text
[A1, A2, A3] --map(f)--> [f(A1), f(A2), f(A3)]

[]           --map(f)--> []
~~~

Điều này khác **filter**: filter quyết định phần tử nào được giữ, nên có thể tạo mảng ít phần tử hơn. Map diễn đạt một phép **biến đổi phần tử**.

### 2.2. Map là một hàm bậc cao

~~~ts
type Product = Readonly<{
  sku: string;
  unitPrice: number;
}>;

const products: readonly Product[] = [
  { sku: "A", unitPrice: 120 },
  { sku: "B", unitPrice: 80 },
];

const skus = products.map(product => product.sku);
// ["A", "B"]

const displayPrices = products.map(
  product => product.unitPrice + " đơn vị tiền",
);
// ["120 đơn vị tiền", "80 đơn vị tiền"]
~~~

Hàm map nhận một **hàm khác** làm đối số, do đó là **hàm bậc cao**. Cùng một nguồn dữ liệu có thể được ánh xạ qua những hàm khác nhau mà không viết lại vòng lặp duyệt mảng.

### 2.3. Những bảo đảm và giới hạn

Array.map tạo mảng mới; nhưng nếu callback sửa đối tượng tham số hoặc biến bên ngoài, thao tác đó vẫn gây tác dụng phụ. **Map không tự biến một callback có tác dụng phụ thành phép tính thuần túy**.

~~~ts
const mutable = [{ count: 1 }];

const mapped = mutable.map(item => {
  item.count += 1; // Sửa đối tượng nằm trong mảng gốc.
  return item.count;
});

console.log(mapped);           // [2]
console.log(mutable[0].count); // 2: dữ liệu nguồn đã bị sửa.
~~~

Ngoài ra, Array.map xử lý **mảng thưa (sparse array)** theo quy tắc JavaScript: những vị trí trống không được gọi callback và vẫn là vị trí trống trong mảng kết quả. Mô hình “gọi hàm đúng N lần” chỉ đúng khi N phần tử thật sự hiện diện.

Với một mảng N phần tử hiện diện, số lượt gọi callback là N, thường có chi phí **O(N)** cộng chi phí của callback và bộ nhớ cho mảng kết quả. Nếu không cần giữ một mảng mới, có thể cân nhắc phép duyệt hoặc fold phù hợp.

## 3. Ánh xạ trên giá trị tùy chọn: Option

Danh sách có thể chứa nhiều giá trị, còn **Option<A>** diễn đạt **một giá trị kiểu A có thể hiện diện hoặc không**. Trong mô hình có hai nhánh:

~~~text
Option<A> = Some(A) | None
~~~

Đây là kiểu dữ liệu tổng (*sum type*), còn gọi là *discriminated union* trong TypeScript khi mỗi nhánh có trường phân biệt.

### 3.1. Cài đặt Option tự chứa

~~~ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };

function some<T>(value: T): Option<T> {
  return { tag: "some", value };
}

function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : none;
}
~~~

Nếu **Some(value)**, mapOption gọi transform một lần và bao kết quả trong **Some**. Nếu **None**, nó trả về None mà **không gọi transform**.

~~~ts
const knownQuantity = some(3);
const missingQuantity: Option<number> = none;

const knownLabel = mapOption(
  knownQuantity,
  n => n + " sản phẩm",
);
// { tag: "some", value: "3 sản phẩm" }

const missingLabel = mapOption(
  missingQuantity,
  n => n + " sản phẩm",
);
// { tag: "none" }
~~~

Mẫu này cho phép biểu diễn “chưa có dữ liệu” mà không phải đặt nhiều nhánh kiểm tra null tại mỗi bước biến đổi. Tuy nhiên, ở **ranh giới hiển thị hoặc nghiệp vụ**, ta vẫn cần xử lý nhánh None rõ ràng.

### 3.2. None khác với giá trị có vẻ như rỗng

Some(0), Some(false), Some(""), thậm chí Some(undefined) đều là **Some** nếu lập trình viên chủ động tạo như vậy. **None** là một nhánh riêng:

~~~ts
const zero = some(0);
const blank = some("");
const explicitUndefined = some(undefined);

console.log(mapOption(zero, n => n + 1));
// Some(1)

console.log(mapOption(blank, s => s.length));
// Some(0)

console.log(explicitUndefined.tag); // "some"
~~~

Không dùng điều kiện **if (value)** để quyết định Some/None: nó sẽ nhầm số 0, false và chuỗi rỗng thành thiếu giá trị.

Nếu cần chuyển đầu vào nullable sang Option, định nghĩa rõ quy tắc:

~~~ts
function fromNullable<T>(
  value: T | null | undefined,
): Option<T> {
  return value == null ? none : some(value);
}

fromNullable(null);      // None
fromNullable(undefined); // None
fromNullable(0);         // Some(0)
fromNullable("");        // Some("")
~~~

Kiểm tra **value == null** ở đây có chủ đích: trong JavaScript, nó kiểm tra cả null và undefined, không bao gồm các giá trị falsy khác.

### 3.3. Ví dụ nghiệp vụ: mã khuyến mại tùy chọn

~~~ts
type Cart = Readonly<{
  id: string;
  couponCode: string | null;
}>;

const cart: Cart = {
  id: "C-001",
  couponCode: " save10 ",
};

const normalizedCoupon: Option<string> = mapOption(
  fromNullable(cart.couponCode),
  code => code.trim().toUpperCase(),
);

console.log(normalizedCoupon);
// Some("SAVE10")
~~~

Giả sử couponCode = null, kết quả là None. Nếu couponCode là chuỗi chỉ chứa khoảng trắng, ví dụ này cho **Some("")** vì hàm trim chỉ biến đổi giá trị; nó **không quyết định** chuỗi rỗng có hợp lệ hay không. Muốn loại bỏ giá trị không hợp lệ, cần một phép kiểm tra hoặc kết hợp ngữ cảnh thích hợp, thường là **flatMap** hoặc một hàm xác thực.

## 4. Ánh xạ trên kết quả có thể lỗi: Result

**Result<E, A>** diễn đạt một phép tính có thể **thành công với giá trị A** hoặc **thất bại với lỗi E**:

~~~text
Result<E, A> = Ok(A) | Err(E)
~~~

Khác Option chỉ nói “có hay không”, Result còn giữ **lý do thất bại**. Ở đây E có thể là chuỗi, mã lỗi, đối tượng mô tả lỗi hoặc một kiểu lỗi được thiết kế riêng.

### 4.1. Định nghĩa Result và mapResult

~~~ts
type Result<E, A> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

function ok<A>(value: A): Result<never, A> {
  return { tag: "ok", value };
}

function err<E>(error: E): Result<E, never> {
  return { tag: "err", error };
}

function mapResult<E, A, B>(
  input: Result<E, A>,
  transform: (value: A) => B,
): Result<E, B> {
  return input.tag === "ok"
    ? ok(transform(input.value))
    : input;
}
~~~

Hàm mapResult chỉ gọi transform trên giá trị **Ok**. Với **Err**, nó giữ nguyên đối tượng lỗi, không chuyển lỗi thành thành công và không loại bỏ thông tin lỗi.

~~~ts
const successful: Result<string, number> = ok(4);
const failed: Result<string, number> = err("Không có số lượng");

console.log(mapResult(successful, n => n + " sản phẩm"));
// Ok("4 sản phẩm")

console.log(mapResult(failed, n => n + " sản phẩm"));
// Err("Không có số lượng")
~~~

Lưu ý kiểu **E không đổi** trong mapResult; ta chỉ biến đổi giá trị thành công từ A sang B. Khi muốn biến đổi dữ liệu lỗi, cần một hàm riêng như **mapError**, không nên trộn hai trách nhiệm.

### 4.2. Ví dụ: phân tích số lượng rồi định dạng

~~~ts
function parsePositiveInteger(raw: string): Result<string, number> {
  if (raw.trim().length === 0) {
    return err("Số lượng đang để trống");
  }

  const number = Number(raw);
  if (!Number.isSafeInteger(number) || number <= 0) {
    return err("Số lượng phải là số nguyên dương an toàn");
  }
  return ok(number);
}

const displayQuantity = (raw: string): Result<string, string> =>
  mapResult(
    parsePositiveInteger(raw),
    quantity => quantity + " sản phẩm",
  );

console.log(displayQuantity("3"));
// Ok("3 sản phẩm")

console.log(displayQuantity("abc"));
// Err("Số lượng phải là số nguyên dương an toàn")

console.log(displayQuantity(""));
// Err("Số lượng đang để trống")
~~~

Phép **parsePositiveInteger** ở ví dụ này chấp nhận một số chuỗi mà Number có thể chuyển thành số nguyên dương, ví dụ "3.0". Nếu nghiệp vụ yêu cầu ký tự đầu vào **chỉ gồm chữ số**, cần kiểm tra cú pháp chuỗi trước khi gọi Number; điều kiện kiểm tra số nguyên của kết quả chưa đủ để ràng buộc định dạng văn bản.

Phép mapResult ở cuối chỉ đổi **số lượng đã hợp lệ** thành nhãn. Nếu thất bại, nó **không gọi** hàm định dạng và truyền lỗi về caller.

### 4.3. Map không tự bắt ngoại lệ

~~~ts
const result: Result<string, number> = ok(5);

// Callback này sẽ ném một ngoại lệ tại thời điểm mapResult chạy.
// Nó KHÔNG tự động biến ngoại lệ thành Err.
//
// mapResult(result, () => {
//   throw new Error("Sự cố ngoài dự kiến");
// });
~~~

Result là một giá trị chứa **kết quả thành công hoặc lỗi đã được biểu diễn**. Nó không tự bắt mọi ngoại lệ phát sinh trong callback. Nếu cần chuyển ngoại lệ của một API thành Err, hãy làm điều đó tại ranh giới thích hợp bằng **try/catch**, rồi đưa Result vào luồng biến đổi; cần phân biệt lỗi nghiệp vụ đã dự đoán với lỗi lập trình không nên nuốt đi.

## 5. Ba ngữ cảnh, một nguyên tắc ánh xạ

Quan sát cùng hàm **f(n) = n × 10** trên ba dạng dữ liệu:

~~~text
Array:
  [1, 2, 3]  --map(f)--> [10, 20, 30]
  []         --map(f)--> []

Option:
  Some(2)    --map(f)--> Some(20)
  None       --map(f)--> None

Result:
  Ok(2)      --map(f)--> Ok(20)
  Err("X")   --map(f)--> Err("X")
~~~

| Câu hỏi | Array | Option | Result |
| --- | --- | --- | --- |
| Dữ liệu biểu diễn gì? | Nhiều phần tử | Có hoặc thiếu một giá trị | Thành công hoặc lỗi |
| Khi nào callback chạy? | Trên các phần tử hiện diện | Chỉ ở Some | Chỉ ở Ok |
| Điều gì được giữ? | Thứ tự và dạng danh sách | Some/None | Ok/Err và lỗi khi Err |
| Có thể có phần tử giá trị 0 không? | Có | Some(0) | Ok(0) |
| Muốn loại bỏ/thêm nhánh ngữ cảnh? | Dùng filter/flatMap hoặc thao tác khác | Dùng flatMap hoặc kiểm tra nhánh | Dùng flatMap/khôi phục lỗi theo hợp đồng |

Điểm cốt lõi của Functor là **biến đổi bên trong mà vẫn giữ cấu trúc bao quanh**. Ta có thể tập trung vào hàm thuần túy **A -> B** và để từng kiểu dữ liệu quyết định **có bao nhiêu giá trị** được biến đổi và **khi nào bỏ qua** hàm đó.

## 6. Hai quy luật Functor

Một hàm có kiểu **F<A> × (A -> B) -> F<B>** chưa đủ để bảo đảm cấu trúc là Functor đúng nghĩa. Phép map còn phải thỏa hai quy luật **đồng nhất** và **hợp thành**. Chúng giúp suy luận và tái cấu trúc pipeline.

### 6.1. Luật đồng nhất (identity)

Nếu không thay đổi giá trị bên trong, kết quả sau map phải **tương đương** với cấu trúc ban đầu:

~~~text
identity(x) = x

map(context, identity) = context
~~~

Ví dụ:

~~~ts
const identity = <T>(x: T): T => x;

const values = [1, 2];
console.log(values.map(identity));         // [1, 2]
console.log(mapOption(some(7), identity));  // Some(7)
console.log(mapOption(none, identity));     // None
console.log(mapResult(ok(7), identity));    // Ok(7)
console.log(mapResult(err("Sai"), identity)); // Err("Sai")
~~~

Hai kết quả **tương đương về giá trị quan sát được** theo hợp đồng của cấu trúc; không nhất thiết có cùng tham chiếu. Chẳng hạn Array.map luôn tạo mảng kết quả mới, nên **values.map(identity) === values** trả false dù mảng chứa cùng phần tử.

### 6.2. Luật hợp thành (composition)

Nếu có hai hàm thuần túy **f: A -> B** và **g: B -> C**, map lần lượt qua f rồi g phải tương đương với map **một lần** qua hàm hợp thành **g ∘ f**:

~~~text
map(map(context, f), g)
    =
map(context, x => g(f(x)))
~~~

Ví dụ với danh sách:

~~~ts
const f = (n: number): number => n + 2;
const g = (n: number): string => "Kết quả: " + (n * 3);

const input = [1, 2, 3];

const twoMaps = input.map(f).map(g);
const oneMap = input.map(n => g(f(n)));

console.log(twoMaps);
// ["Kết quả: 9", "Kết quả: 12", "Kết quả: 15"]
console.log(oneMap);
// ["Kết quả: 9", "Kết quả: 12", "Kết quả: 15"]
~~~

Với Option:

~~~ts
const optional: Option<number> = some(4);

const optionTwo = mapOption(mapOption(optional, f), g);
const optionOne = mapOption(optional, x => g(f(x)));
// Cả hai đều Some("Kết quả: 18")

const absent: Option<number> = none;
// Cả hai cách đều trả None và không gọi f, g.
~~~

Với Result:

~~~ts
const success: Result<string, number> = ok(4);
const failure: Result<string, number> = err("Thiếu đầu vào");

const resultTwo = mapResult(mapResult(success, f), g);
const resultOne = mapResult(success, x => g(f(x)));
// Cả hai đều Ok("Kết quả: 18").

const failureTwo = mapResult(mapResult(failure, f), g);
const failureOne = mapResult(failure, x => g(f(x)));
// Cả hai đều Err("Thiếu đầu vào").
~~~

Hai luật này làm rõ vì sao có thể tối ưu hoặc tái cấu trúc các bước map **khi các hàm biến đổi thuần túy và có ngữ nghĩa ổn định**. Chúng **không** có nghĩa là mọi cách tái cấu trúc giữ nguyên số lần gọi hàm, cấp phát, thứ tự log, thời gian lỗi hay các tác dụng phụ.

### 6.3. Vì sao phải cẩn thận với callback có tác dụng phụ?

~~~ts
const seen: number[] = [];
const addOne = (x: number): number => {
  seen.push(x); // Ghi vào biến bên ngoài.
  return x + 1;
};

const double = (x: number): number => {
  seen.push(-x);
  return x * 2;
};

// [1, 2].map(addOne).map(double)
// và [1, 2].map(x => double(addOne(x)))
// có thể tạo cùng mảng giá trị, nhưng thứ tự ghi vào seen khác nhau.
~~~

Hai lần map riêng chạy addOne trên **mọi phần tử trước**, rồi mới chạy double trên mọi phần tử. Khi hợp thành vào một lần map, addOne và double lần lượt chạy theo từng phần tử. Với log hoặc trạng thái bên ngoài, hành vi có thể khác rõ rệt. **Luật Functor là quy tắc suy luận về phép ánh xạ**, còn việc biến đổi chương trình thực tế cần lưu ý tính thuần túy và điều được quan sát.

## 7. Map khác flatMap như thế nào?

Map yêu cầu callback chỉ trả **giá trị B**. Nếu callback trả **một cấu trúc ngữ cảnh F<B>**, map sẽ giữ kết quả ấy bên trong một ngữ cảnh nữa, tạo kiểu lồng:

~~~text
map :     F<A> × (A -> B)    -> F<B>
flatMap : F<A> × (A -> F<B>) -> F<B>
~~~

FlatMap vừa áp dụng hàm trả ngữ cảnh, vừa **làm phẳng một tầng ngữ cảnh cùng loại** theo quy tắc của cấu trúc đó. Đây là bước chuyển quan trọng sang các phép kết hợp mô hình Monad, nhưng ta có thể thấy ngay nhu cầu qua ví dụ cụ thể.

### 7.1. Danh sách: mỗi phần tử tạo nhiều phần tử mới

~~~ts
const nested = [1, 2].map(n => [n, n * 10]);
// [[1, 10], [2, 20]]

const flattened = [1, 2].flatMap(n => [n, n * 10]);
// [1, 10, 2, 20]
~~~

**Array.map** giữ mảng con do callback trả về ở vị trí phần tử tương ứng. **Array.flatMap** nối các mảng con theo thứ tự thành một mảng kết quả. Nếu callback trả mảng rỗng, phần tử đó có thể không đóng góp phần tử kết quả.

### 7.2. Option: kiểm tra có thể làm mất giá trị

Giả sử một hàm phân tích chỉ trả Some khi chuỗi biểu diễn số nguyên dương:

~~~ts
function readPositive(raw: string): Option<number> {
  if (raw.trim() === "") return none;

  const n = Number(raw);
  return Number.isSafeInteger(n) && n > 0
    ? some(n)
    : none;
}

const source: Option<string> = some("12");

const nestedOption = mapOption(source, readPositive);
// Option<Option<number>> = Some(Some(12))
~~~

Nếu mục tiêu là **Option<number>**, không phải Option<Option<number>>, cần flatMap:

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

const quantity = flatMapOption(source, readPositive);
// Some(12)

const invalid = flatMapOption(some("xyz"), readPositive);
// None
~~~

Từ **Some("xyz")**, readPositive trả None. FlatMap giữ đúng việc “không có kết quả hợp lệ”, còn map sẽ trả **Some(None)**, tức vẫn có một giá trị và giá trị đó là một Option trống.

### 7.3. Result: bước tiếp theo cũng có thể lỗi

~~~ts
function ensureSmallQuantity(
  quantity: number,
): Result<string, number> {
  return quantity <= 10
    ? ok(quantity)
    : err("Vượt giới hạn 10 sản phẩm");
}

function flatMapResult<E, A, B>(
  input: Result<E, A>,
  next: (value: A) => Result<E, B>,
): Result<E, B> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}

const checked = flatMapResult(
  parsePositiveInteger("12"),
  ensureSmallQuantity,
);
// Err("Vượt giới hạn 10 sản phẩm")

const valid = flatMapResult(
  parsePositiveInteger("3"),
  ensureSmallQuantity,
);
// Ok(3)
~~~

Nếu dùng **mapResult(parsePositiveInteger("12"), ensureSmallQuantity)**, ta sẽ nhận **Ok(Err(...))**, vì hàm biến đổi trả về một Result mới nhưng map chỉ bọc nó bên trong Ok. FlatMap cho phép bước tiếp theo **chuyển sang Err** và trả về Result cùng mức.

Trong ví dụ, các hàm dùng cùng kiểu lỗi **string**, nên flatMapResult có thể giữ E cố định. Với các bước trả lỗi khác kiểu, ứng dụng cần thiết kế một kiểu lỗi chung hoặc hợp nhất các kiểu lỗi một cách rõ ràng.

**Ghi nhớ:** map để **thay đổi giá trị đang có**; flatMap để **nối tiếp một bước có thể thay đổi chính ngữ cảnh** như thiếu dữ liệu, trả nhiều phần tử hoặc thất bại.

## 8. Kết hợp Option và Result trong một quy trình thực tế

Một biểu mẫu đơn hàng gồm:

- **quantityText**: bắt buộc và phải là số lượng hợp lệ; nếu sai cần biết lý do.
- **note**: thông tin tùy chọn; thiếu ghi chú không phải lỗi.

Hai yêu cầu này có ngữ nghĩa khác nhau, nên dùng **Result** cho số lượng và **Option** cho ghi chú.

~~~ts
type OrderInput = Readonly<{
  quantityText: string;
  note: string | null;
}>;

type OrderView = Readonly<{
  quantityLabel: string;
  formattedNote: Option<string>;
}>;

function toOrderView(
  input: OrderInput,
): Result<string, OrderView> {
  return mapResult(
    parsePositiveInteger(input.quantityText),
    quantity => ({
      quantityLabel: quantity + " sản phẩm",
      formattedNote: mapOption(
        fromNullable(input.note),
        text => text.trim(),
      ),
    }),
  );
}

const firstOrder = toOrderView({
  quantityText: "2",
  note: " Gói cẩn thận ",
});
// Ok({ quantityLabel: "2 sản phẩm",
//      formattedNote: Some("Gói cẩn thận") })

const secondOrder = toOrderView({
  quantityText: "4",
  note: null,
});
// Ok({ quantityLabel: "4 sản phẩm",
//      formattedNote: None })

const thirdOrder = toOrderView({
  quantityText: "abc",
  note: null,
});
// Err("Số lượng phải là số nguyên dương an toàn")
~~~

Ở đây **Result<string, OrderView>** biểu diễn thành công/thất bại của toàn bộ bước chuyển đổi. Bên trong **OrderView**, trường **formattedNote** mang Option vì một bản ghi thành công vẫn có thể không có ghi chú. Không cần coi thiếu ghi chú là lỗi chỉ để dùng cùng một kiểu cho mọi trường.

Nếu ghi chú toàn khoảng trắng phải bị coi là **thiếu**, có thể bổ sung bước xác thực riêng hoặc dùng flatMapOption để trả None khi text.trim() rỗng. Nếu cần thông báo **lỗi ghi chú** thay vì thiếu, nên biểu diễn quy tắc đó bằng Result chứ không âm thầm loại bỏ thông tin lỗi.

## 9. Ánh xạ nhiều lớp ngữ cảnh

Khi một cấu trúc nằm bên trong cấu trúc khác, muốn biến đổi **giá trị sâu bên trong** cần map qua từng lớp.

~~~ts
const nestedInput: Result<string, Option<number>> =
  ok(some(10));

const mappedNested = mapResult(
  nestedInput,
  optional => mapOption(optional, value => value * 2),
);

// Result<string, Option<number>>
// = Ok(Some(20))
~~~

Đường đi của phép biến đổi:

~~~mermaid
flowchart LR
    A["Result: Ok"] --> B["Option: Some"]
    B --> C["Số 10"]
    C -->|"Hàm nhân đôi"| D["Số 20"]
    D --> E["Option: Some"]
    E --> F["Result: Ok"]
~~~

Nếu lớp ngoài là Err, mapResult không chạy hàm bên trong. Nếu lớp ngoài Ok nhưng Option bên trong là None, mapOption không chạy hàm nhân đôi. Nhờ đó, quy tắc “chỉ biến đổi dữ liệu đã tồn tại và hợp lệ” được phân bố rõ theo từng lớp.

Vì thế, nhiều kiểu dữ liệu đều có thao tác map **không có nghĩa** chúng luôn thay thế được cho nhau. Một Result chứa Option có thể phân biệt được **lỗi**, **thành công nhưng thiếu dữ liệu**, và **thành công có dữ liệu**; đổi thứ tự hoặc làm phẳng ngữ cảnh sẽ cần một quy tắc chuyển đổi riêng.

## 10. Kiểm thử quy luật và phát hiện sai sót

Hai luật identity và composition có thể được kiểm tra bằng những ví dụ xác định hoặc **property-based testing** với nhiều đầu vào. Ví dụ sau minh họa cách so sánh kết quả trên **giá trị đơn giản**:

~~~ts
const addThree = (x: number): number => x + 3;
const toText = (x: number): string => "Số " + x;
const id = <T>(value: T): T => value;

function sameSimpleValue(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

const samples: readonly Option<number>[] = [
  none,
  some(0),
  some(5),
];

for (const item of samples) {
  // Identity
  console.assert(
    sameSimpleValue(mapOption(item, id), item),
  );

  // Composition
  console.assert(
    sameSimpleValue(
      mapOption(mapOption(item, addThree), toText),
      mapOption(item, x => toText(addThree(x))),
    ),
  );
}
~~~

Để kiểm tra **Result**, cần thử **cả Ok và Err**; để kiểm tra **Array**, cần thử **mảng rỗng, một phần tử và nhiều phần tử**. Có thể áp dụng cùng hình thức kiểm tra bằng các hàm map tương ứng.

Đây là phép thử minh họa, **không phải chứng minh toán học**. JSON.stringify không phải quan hệ bằng nhau tổng quát: nó không phù hợp với mọi kiểu đối tượng, Map, Set, hàm, chu trình tham chiếu hoặc trường hợp cần phân biệt biểu diễn dữ liệu khác nhau. Trong bộ kiểm thử thực tế nên dùng **bộ so sánh theo cấu trúc và ngữ nghĩa** của kiểu dữ liệu.

### 10.1. Những hiện thực sai cần tránh

**Sai 1: biến None thành giá trị mặc định ngay trong map.**

~~~ts
// Sai ngữ nghĩa map Option:
function badMapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
  fallback: B,
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : some(fallback); // None bị biến thành Some.
}
~~~

Kết quả của **mapOption(None, identity)** phải là None theo luật identity. Việc cung cấp một giá trị thay thế là một thao tác **khác**, cần tên và hợp đồng khác (chẳng hạn getOrElse hoặc xử lý ranh giới hiển thị).

**Sai 2: nuốt lỗi hoặc thay Err bằng Ok.** Một mapResult tự thay Err bằng giá trị mặc định vừa làm mất lý do lỗi, vừa có thể vi phạm luật identity. Muốn phục hồi lỗi, hãy dùng API riêng diễn đạt rõ chính sách phục hồi.

**Sai 3: dùng map để thực hiện side effect.** Nếu chỉ muốn gửi log hoặc cập nhật trạng thái, map sẽ tạo một cấu trúc kết quả thường không cần thiết và dễ khiến các phép biến đổi về sau khó suy luận.

**Sai 4: nhầm map và flatMap.** Nếu callback trả Option hoặc Result mới, map giữ lớp lồng; phải chọn flatMap khi cần tiếp tục phép tính trong **cùng loại ngữ cảnh**.

**Sai 5: đồng nhất map trên Array với lazy evaluation.** Trong JavaScript, Array.map thực thi callback ngay khi gọi trên mảng hiện có. Một generator có phép map tự xây dựng mới có thể trì hoãn xử lý từng phần tử; đây là chiến lược đánh giá khác, không phải đặc tính chung của từ “map”.

## 11. Đánh đổi trong thiết kế

| Vấn đề | Lợi ích của map/Functor | Điều cần cân nhắc |
| --- | --- | --- |
| Dễ đọc | Hàm biến đổi tập trung vào giá trị A → B | Quá nhiều tầng ngữ cảnh có thể làm kiểu khó đọc |
| Tái sử dụng | Một hàm thuần túy dùng được cho Array, Option và Result | Mỗi cấu trúc vẫn cần cách ánh xạ tương ứng |
| Tính đúng đắn | Giữ rõ None và Err qua pipeline | Cần xử lý nhánh thiếu/lỗi ở ranh giới |
| Kiểm thử | Có hai luật identity/composition để kiểm tra | Kiểu TypeScript không tự chứng minh luật |
| Hiệu năng | Loại bỏ vòng lặp thủ công lặp lại | Map trên Array tạo mảng mới; nhiều map có thể tạo nhiều mảng trung gian |
| Tác dụng phụ | Khuyến khích tách biến đổi thuần túy | Callback có thể vẫn sửa dữ liệu ngoài hoặc ném ngoại lệ |
| Kiểu dữ liệu | Option và Result làm trạng thái hiển thị trong kiểu | Chuyển đổi ở ranh giới API cần chính sách rõ ràng |

Một pipeline như **items.map(f).map(g)** thường dễ hiểu vì từng bước có ý nghĩa. Với dữ liệu rất lớn, có thể dùng một map hợp thành **items.map(x => g(f(x)))** để tránh mảng trung gian, **nếu f và g thuần túy** và hành vi lỗi/thứ tự thực thi không đòi hỏi khác. Cũng có thể dùng iterator/generator để trì hoãn việc tạo kết quả nếu ứng dụng cần tiêu thụ từng phần.

Việc dùng Option hay Result không tự động bảo đảm hiệu năng hoặc an toàn. Nó giúp làm rõ trạng thái trong hợp đồng kiểu; chương trình vẫn cần quản lý dữ liệu mutable, lỗi I/O và quy tắc nghiệp vụ ngoài phạm vi phép map.

## 12. Bài tập thực hành

### Bài 1 — Nhận diện kết quả map

Cho hàm **f(x) = x + 1**, hãy dự đoán:

1. Array.map trên [2, 4] và [].
2. mapOption trên Some(2), Some(0) và None.
3. mapResult trên Ok(2) và Err("Không hợp lệ").

Giải thích trường hợp nào f được gọi, trường hợp nào không.

### Bài 2 — Viết mapOption và mapResult

Tự viết lại hai hàm với **discriminated union**. Hãy giữ kiểu lỗi của Result khi map từ A sang B. Thử với callback biến number thành string và đảm bảo không truy cập **value** ở nhánh Err.

### Bài 3 — Kiểm tra luật Functor

Với f(x) = 2x và g(x) = "Số " + x, thử hai luật identity và composition trên:

- Mảng [1, 2, 3], mảng rỗng.
- Some(1), None.
- Ok(1), Err("Thiếu giá trị").

Phân biệt **bằng nhau về giá trị** với **cùng tham chiếu**.

### Bài 4 — Phân biệt map và flatMap

Cho hàm readPositive(raw) trả **Option<number>**. Dự đoán kiểu và kết quả của **mapOption(Some("12"), readPositive)** so với **flatMapOption(Some("12"), readPositive)**. Lặp lại với chuỗi "xyz" và giải thích sự khác nhau giữa Some(None) với None.

### Bài 5 — Đầu vào tùy chọn và lỗi

Một biểu mẫu có **email** bắt buộc và **nickname** tùy chọn. Hãy thiết kế kiểu trả về để phân biệt:

- Email không hợp lệ và có lý do.
- Email hợp lệ, nickname không có.
- Email hợp lệ, nickname có và được chuẩn hóa.

Nêu vị trí nên dùng **Option**, **Result**, **map** và khi nào cần **flatMap**.

### Bài 6 — Tác dụng phụ và hợp thành

Hai callback f và g cùng ghi nhật ký vào mảng bên ngoài. Dự đoán thứ tự nhật ký của **[1, 2].map(f).map(g)** và **[1, 2].map(x => g(f(x)))**. Vì sao giá trị trả về giống nhau vẫn chưa đủ để kết luận hai chương trình tương đương?

### Gợi ý đáp án

- **Bài 1:** [3, 5] và []; Some(3), Some(1), None; Ok(3) và Err("Không hợp lệ"). Callback chỉ chạy với phần tử hiện diện, Some hoặc Ok.
- **Bài 2:** mapOption giữ None; mapResult giữ Err và kiểu lỗi E; callback chỉ xử lý Some/Ok.
- **Bài 3:** Ánh xạ identity không đổi giá trị của ngữ cảnh; map lần lượt qua f rồi g bằng map qua g ∘ f về giá trị. Mảng mới hoặc Some mới không nhất thiết cùng tham chiếu.
- **Bài 4:** Map tạo Some(Some(12)) hoặc Some(None); flatMap tạo Some(12) hoặc None. Hai kiểu lồng và không lồng biểu diễn trạng thái khác nhau.
- **Bài 5:** Có thể trả **Result<EmailError, Profile>**, trong Profile chứa **nickname: Option<string>**. Kiểm tra email có thể dùng Result; chuẩn hóa nickname có thể dùng mapOption. Nếu một bước xác thực tiếp theo có thể thất bại, dùng flatMapResult.
- **Bài 6:** Với hai map, tất cả f chạy trước tất cả g. Với map hợp thành, mỗi f được theo ngay bởi g của cùng phần tử. Nhật ký ghi ở ngoài khiến thứ tự tác dụng phụ khác nhau.

## Ghi nhớ

- **Functor** là mô hình cho khả năng **map một hàm A → B vào bên trong F<A> để nhận F<B>** mà vẫn giữ dạng ngữ cảnh F.
- **Array.map** biến đổi các phần tử; **mapOption** chỉ biến đổi Some; **mapResult** chỉ biến đổi Ok và truyền tiếp Err.
- Hai luật cần có là **identity** và **composition**. Chúng giúp suy luận về phép ánh xạ, nhất là khi dùng hàm thuần túy và dữ liệu ổn định.
- **Map không tự xử lý lỗi**, không xóa tác dụng phụ và không tự làm phép tính lazy. Khi callback trả một ngữ cảnh cùng loại, **flatMap** thường là công cụ để kết hợp các bước.
- Chọn **Option** khi chỉ cần diễn đạt có/không; chọn **Result** khi phải giữ thông tin thất bại; kết hợp chúng khi nghiệp vụ cần phân biệt cả **thiếu dữ liệu** và **lỗi**.

Khi hiểu cùng một phép biến đổi diễn ra ra sao trên danh sách, Option và Result, bạn sẽ nhận ra **Functor** là cách mô tả thống nhất việc biến đổi giá trị **trong một ngữ cảnh**. Đây là cơ sở để học sâu hơn về hợp thành và những kiểu tính toán có ngữ cảnh trong lập trình hàm.
