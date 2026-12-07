# Phân biệt thay đổi cục bộ có kiểm soát và thay đổi quan sát được

## Mục tiêu học tập

Khi mới tìm hiểu **lập trình hàm (Functional Programming)**, người học dễ tiếp nhận một khẩu hiệu tuyệt đối: *“Hàm thuần không được thay đổi bất kỳ biến nào.”* Khẩu hiệu đó hữu ích để cảnh báo về tác dụng phụ, nhưng **không chính xác ở mức mô hình ngôn ngữ**. Một hàm có thể sử dụng biến đếm cục bộ, cấp phát danh sách tạm rồi thêm phần tử vào danh sách ấy, miễn các thay đổi đó không ảnh hưởng đến trạng thái mà bên ngoài hàm có thể quan sát và không làm kết quả phụ thuộc vào các nguồn trạng thái ẩn.

Điều cần phân biệt là:

- **Thay đổi cục bộ có kiểm soát:** cập nhật một vùng dữ liệu chỉ thuộc về lời gọi hiện tại, chưa bị chia sẻ hoặc rò rỉ; bên ngoài chỉ thấy kết quả cuối cùng theo một hợp đồng xác định.
- **Thay đổi quan sát được:** sửa đối số hoặc object mà caller đang giữ, cập nhật biến toàn cục, thay đổi trạng thái của closure dùng lại qua nhiều lần gọi, ghi file, gửi request, ghi log hoặc làm thay đổi thứ gì mà các phần khác của chương trình có thể nhận thấy.

Bài học thuộc chương **Tính thuần khiết** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là suy luận về **pure function, bất biến, tác dụng phụ và ranh giới sở hữu dữ liệu**, tạo nền tảng cho hàm bậc cao, composition, recursion, lazy evaluation và các cấu trúc Functor/Monad sau này.

Sau bài học, bạn có thể:

1. Định nghĩa tính thuần theo **đầu vào xác định** và **không có hiệu ứng quan sát được**.
2. Nhận ra vì sao một biến được khai báo trong thân hàm vẫn có thể trỏ tới object thuộc người gọi.
3. Phân biệt **mutable local variable** với **mutable shared object** và **mutation của object mới được cấp phát**.
4. Viết phép biến đổi **copy-on-write** mà không sửa input, kể cả khi sử dụng builder tạm.
5. Phân tích aliasing, reference identity, closure capture và việc rò rỉ tham chiếu.
6. Hiểu giới hạn của `readonly`, `Object.freeze`, shallow copy và deep immutability trong TypeScript.
7. Xác định hiệu ứng gián tiếp từ callback, getter, logging, thời gian và nguồn ngẫu nhiên.
8. Thiết kế phép tính có thể kiểm thử bằng input/output và kiểm tra **non-interference**.
9. Lựa chọn giữa mutation cục bộ, cấu trúc bất biến và các ranh giới hiệu ứng theo hiệu năng và trách nhiệm thiết kế.

> Ví dụ chính dùng **TypeScript** với kiểu `strict` và JavaScript hiện đại. Các nguyên tắc tương tự áp dụng cho Java, C#, Kotlin và nhiều ngôn ngữ khác. `readonly` là ràng buộc kiểu của TypeScript, không phải công cụ đóng băng bộ nhớ tại runtime. Không cần sử dụng thư viện bên ngoài để hiểu hoặc thực hiện các ví dụ.

## 1. “Có thay đổi” và “có tác dụng phụ” không đồng nghĩa

Xét phép cộng các số trong danh sách:

```ts
function sum(values: readonly number[]): number {
  let total = 0;

  for (const value of values) {
    total += value; // Thay đổi một biến cục bộ.
  }

  return total;
}

console.log(sum([2, 4, 6])); // 12
```

Biến `total` được gán lại trong mỗi vòng lặp. Nhưng:

- Mỗi lần gọi `sum` tạo một biến `total` mới.
- Không có tham chiếu bên ngoài nào truy cập được biến `total`.
- Mảng đầu vào không bị sửa.
- Trong miền input là các giá trị số đã xác định, kết quả chỉ phụ thuộc các phần tử đã cho.

Theo mô hình nghiệp vụ thông thường, `sum` là một **phép tính thuần dù có phép gán cục bộ**.

Ngược lại:

```ts
let globalTotal = 0;

function addToGlobal(values: readonly number[]): number {
  for (const value of values) {
    globalTotal += value;
  }
  return globalTotal;
}
```

Hàm thứ hai:

- Ghi vào `globalTotal`, một vùng trạng thái được chia sẻ.
- Kết quả phụ thuộc tổng trước các lần gọi.
- Hai lần gọi với cùng input có thể trả kết quả khác nhau.

Nó **không thuần**. Vấn đề không nằm ở cú pháp `+=` mà ở **phạm vi ảnh hưởng và lịch sử của dữ liệu bị thay đổi**.

### 1.1. Tại sao sự phân biệt này quan trọng?

Nếu cấm mọi phép gán, ta có thể phải tạo nhiều object trung gian không cần thiết, hoặc viết code khó đọc hơn dù không đạt thêm lợi ích về suy luận. Nếu lại cho phép mọi thay đổi vì “chúng nằm trong method”, ta dễ tạo bug aliasing và concurrency.

Hướng đúng là phân tích **điều gì thay đổi, ai có thể giữ tham chiếu tới nó, và khi nào họ có thể quan sát**.

## 2. Một hàm thuần cần hai tính chất, không chỉ “không ghi biến global”

Mô hình ý tưởng:

\[
f : A \rightarrow B
\]

Hàm thuần thường được hiểu có hai tính chất:

**Tính xác định theo đầu vào:** với cùng các giá trị đầu vào có ý nghĩa trong hợp đồng, phép tính cho cùng kết quả theo quan hệ tương đương giá trị đã chọn.

**Không có hiệu ứng quan sát được:** phép tính không sửa trạng thái bên ngoài, không xuất thông tin ra I/O hoặc gây ra hiệu ứng khiến ngữ cảnh xung quanh phải thay đổi cách suy luận.

Ví dụ:

```ts
function square(x: number): number {
  return x * x;
}
```

So với:

```ts
function squareAndLog(x: number): number {
  console.log("Đang tính", x);
  return x * x;
}
```

Hai hàm có thể trả cùng số `9` cho input `3`, nhưng hàm thứ hai còn **ghi ra console**. Việc console hiển thị, hook giám sát nhận dữ liệu hoặc test bắt được log là hiệu ứng quan sát được.

### 2.1. Đầu ra đúng không đủ

Một hàm có thể trả kết quả xác định nhưng vẫn không thuần:

```ts
const events: string[] = [];

function doubleWithAudit(x: number): number {
  events.push("double:" + x);
  return 2 * x;
}
```

Với `x = 4`, kết quả luôn là `8`. Tuy nhiên, `events` thay đổi sau mỗi lần gọi. **Deterministic output không đồng nghĩa purity**.

### 2.2. Không ghi nhưng đọc trạng thái ẩn cũng có vấn đề

```ts
let discountRate = 0.1;

function afterDiscount(price: number): number {
  return price * (1 - discountRate);
}
```

Hàm không tự ghi biến global, nhưng trả kết quả khác khi `discountRate` bị thành phần khác thay đổi. Thay bằng tham số tường minh:

```ts
function afterDiscountPure(
  price: number,
  discountRate: number
): number {
  return price * (1 - discountRate);
}
```

Lưu ý: với tiền thật, nên dùng đơn vị nguyên nhỏ nhất hoặc kiểu số thập phân thích hợp; phép nhân số thực ở đây chỉ minh họa phụ thuộc dữ liệu.

## 3. Cục bộ của tên biến khác cục bộ của object

Xét:

```ts
function appendMessage(messages: string[]): number {
  const localName = messages;
  localName.push("DONE");
  return localName.length;
}

const outside = ["START"];

appendMessage(outside);

console.log(outside); // ["START", "DONE"]
```

Tên `localName` là **biến local**, nhưng giá trị của nó là **tham chiếu tới mảng do caller giữ**. `messages`, `localName` và `outside` đang trỏ đến cùng object.

Sơ đồ:

```mermaid
flowchart LR
  C["Caller: outside"] --> A["Cùng một Array"]
  P["Parameter: messages"] --> A
  L["Local: localName"] --> A
  A --> M["push('DONE')"]
```

Phép `push` thay đổi object chung, nên caller thấy thay đổi sau khi hàm hoàn tất.

### 3.1. Quy tắc nhận diện alias

*Aliasing* xảy ra khi có nhiều tham chiếu dẫn đến cùng một vùng dữ liệu mutable.

```ts
const a = { count: 1 };
const b = a; // b là alias của a.

b.count += 1;

console.log(a.count); // 2
```

Muốn biết một phép gán có bị quan sát bên ngoài không, hãy hỏi:

- Object này được tạo **bên ngoài hay bên trong** lời gọi?
- Có tham chiếu nào dẫn tới nó trước thời điểm mutation?
- Có truyền nó cho callback, lưu vào global, cache hoặc trả về trước khi mutation kết thúc không?
- Có đường tham chiếu gián tiếp qua object khác hoặc property lồng nhau không?

**Biến local không tự tạo ra ownership riêng của object.**

### 3.2. Mutable parameter không đồng nghĩa phải sửa

```ts
function countPositive(values: number[]): number {
  let count = 0;

  for (const n of values) {
    if (n > 0) count++;
  }

  return count;
}
```

Dù TypeScript ghi tham số là `number[]` có thể sửa, implementation này **không sửa mảng**. Nên dùng `readonly number[]` ở chữ ký nếu muốn biểu đạt ràng buộc của hàm:

```ts
function countPositiveSafe(
  values: readonly number[]
): number {
  let count = 0;

  for (const n of values) {
    if (n > 0) count++;
  }

  return count;
}
```

Tuy nhiên, `readonly` chỉ ngăn thao tác sửa **thông qua kiểu đó ở thời điểm biên dịch**; nó không đóng băng array tại runtime hoặc ngăn caller giữ tham chiếu mutable khác.

## 4. Mutation bên trong một vùng dữ liệu mới có thể được kiểm soát

So sánh hai phương thức tạo danh sách gấp đôi các số.

**Cách có tác dụng phụ:**

```ts
function doubleInPlace(values: number[]): number[] {
  for (let i = 0; i < values.length; i++) {
    values[i] *= 2;
  }

  return values;
}

const input = [1, 2, 3];
doubleInPlace(input);

console.log(input); // [2, 4, 6]
```

**Cách tạo kết quả riêng:**

```ts
function doubled(
  values: readonly number[]
): number[] {
  const result: number[] = [];

  for (const value of values) {
    result.push(value * 2);
  }

  return result;
}

const input = [1, 2, 3];
const result = doubled(input);

// input  = [1, 2, 3]
// result = [2, 4, 6]
```

Ở phiên bản thứ hai, `result` là object **được cấp phát trong lời gọi hiện tại**. Chỉ có thân hàm giữ tham chiếu đến nó trong lúc `push`. Không có caller nào quan sát trạng thái trung gian của `result`; sau khi xây xong, hàm trả một giá trị mới.

Trong mô hình **quan sát bằng nội dung**, đây là cách hiện thực một phép biến đổi thuần bằng **mutation cục bộ có kiểm soát**.

### 4.1. Điều kiện thực sự của tính cục bộ

Một builder mutable có thể dùng an toàn trong lõi thuần nếu:

1. Được tạo mới cho lần gọi hiện tại.
2. Không alias một input hoặc object chia sẻ.
3. Không bị công bố ra ngoài khi còn đang xây dựng.
4. Không bị callback hoặc tác vụ khác giữ rồi thay đổi bất ngờ.
5. Kết quả cuối đúng theo đầu vào và không dựa vào nguồn dữ liệu ẩn.

Điều kiện thứ ba và thứ tư rất quan trọng: **object mới** không đồng nghĩa **object luôn riêng tư**.

### 4.2. Return một mutable array có làm hàm thiếu thuần không?

`doubled(input)` trả mảng mới, và caller có thể sửa mảng **sau khi nhận**. Việc caller tự sửa output không đồng nghĩa bản thân hàm đã sửa state ngoài trong lúc thực hiện.

Tuy nhiên, để duy trì một API **giá trị bất biến** và tránh caller gây nhiễu logic kế tiếp, có thể trả kiểu `readonly number[]` hoặc đóng băng kết quả theo nhu cầu. `readonly` là cam kết tĩnh; `Object.freeze` là cơ chế runtime nhưng thường chỉ **shallow**.

## 5. Kiểu hiện thực copy-on-write: sửa bản sao thay vì sửa nguồn

Một phép biến đổi phổ biến là thêm phần tử:

```ts
function appendPure<T>(
  source: readonly T[],
  value: T
): T[] {
  const copy = [...source];
  copy.push(value); // Chỉ sửa mảng mới.
  return copy;
}

const before = ["A", "B"];
const after = appendPure(before, "C");

// before = ["A", "B"]
// after  = ["A", "B", "C"]
```

**Copy-on-write** theo nghĩa thực dụng: trước khi thực hiện thay đổi cần quan sát ở trạng thái mới, tạo bản sao thích hợp, sửa bản sao và giữ bản cũ.

Cùng ý tưởng có thể viết bằng spread bất biến theo cú pháp:

```ts
function appended<T>(
  source: readonly T[],
  value: T
): T[] {
  return [...source, value];
}
```

Hai cách đều bảo toàn mảng nguồn ở mức cấu trúc. Cách đầu có builder mutation cục bộ; cách sau dùng biểu thức dựng giá trị mới.

### 5.1. `sort()` và `reverse()` thường làm thay đổi array

```ts
const scores = [8, 3, 5];

const sorted = scores.sort((a, b) => a - b);

// scores đã là [3, 5, 8].
```

`Array.prototype.sort` và `reverse` thay đổi chính mảng nhận lời gọi.

Cách sao chép trước khi sắp xếp:

```ts
function sortedNumbers(
  scores: readonly number[]
): number[] {
  const copy = [...scores];
  copy.sort((a, b) => a - b);
  return copy;
}
```

Với môi trường JavaScript hiện đại hỗ trợ `toSorted`, có thể dùng:

```ts
const sorted = scores.toSorted((a, b) => a - b);
```

`toSorted` trả một array mới, nhưng cần kiểm tra hỗ trợ runtime và target/lib TypeScript của dự án. Cả hai cách **không deep-copy các object phần tử**.

### 5.2. Comparator cũng có thể gây hiệu ứng

```ts
let compareCount = 0;

const result = [...scores].sort((a, b) => {
  compareCount++; // Hiệu ứng bên ngoài.
  return a - b;
});
```

Array đã được sao chép, nhưng callback so sánh làm thay đổi state ngoài. Việc sửa bản sao chỉ giải quyết **một đường hiệu ứng**; cần xét cả callback được gọi trong quá trình biến đổi.

Không nên dựa vào số lần comparator được gọi: thuật toán sắp xếp có thể thực hiện số phép so sánh khác nhau tùy input và implementation.

## 6. Sao chép nông: object ngoài có thể còn giữ các phần tử lồng

Ví dụ:

```ts
type Item = {
  sku: string;
  quantity: number;
};

const original: Item[] = [
  { sku: "BOOK", quantity: 1 }
];

const copy = [...original];

copy[0].quantity = 5;

console.log(original[0].quantity); // 5
```

`copy` là mảng mới nhưng `copy[0]` và `original[0]` cùng trỏ tới **object Item**. Việc sửa `quantity` vẫn bị quan sát qua input.

### 6.1. Sao chép đúng tầng có ý nghĩa

Nếu chỉ cần thay một phần tử:

```ts
function changedQuantity(
  items: readonly Readonly<Item>[],
  sku: string,
  nextQuantity: number
): Item[] {
  return items.map(item =>
    item.sku === sku
      ? { ...item, quantity: nextQuantity }
      : { ...item }
  );
}
```

Ở đây mỗi Item được tạo mới để giảm aliasing với input. Tuy nhiên, nếu Item có property trỏ tới object mutable khác, `{ ...item }` vẫn là **shallow copy**.

### 6.2. Trường lồng sâu hơn

```ts
type Product = {
  sku: string;
  tags: string[];
};

const source: Product = {
  sku: "BOOK",
  tags: ["education"]
};

const next = { ...source };
next.tags.push("featured");

console.log(source.tags);
// ["education", "featured"]
```

Cần sao chép ở đúng đường thay đổi:

```ts
const nextSafe: Product = {
  ...source,
  tags: [...source.tags, "featured"]
};
```

Nếu phần tử của `tags` là object mutable thay vì string, cần tiếp tục xét alias của phần tử đó.

### 6.3. Không mặc định deep-copy mọi thứ

Sao chép sâu cả đồ thị dữ liệu có thể tốn bộ nhớ, làm mất các quan hệ identity cần thiết hoặc gặp object không thể sao chép bằng một thao tác chung (resource handle, class instance, function, circular structures...).

Thay vì deep-copy vô điều kiện, hãy xác định **ownership, các tầng thực sự cần cập nhật, và kiểu dữ liệu bất biến**. Với dữ liệu lớn hoặc nhiều phiên bản, *persistent data structures* và *structural sharing* có thể giảm chi phí sao chép.

## 7. `readonly`, `Object.freeze` và bất biến sâu là ba tầng khác nhau

Trong TypeScript:

```ts
type Configuration = Readonly<{
  retries: number;
  endpoints: string[];
}>;
```

`Readonly<...>` ngăn gán lại property ở mức kiểu, nhưng **không tự làm `endpoints` thành readonly array** nếu kiểu của property vẫn là `string[]`.

```ts
const config: Configuration = {
  retries: 3,
  endpoints: ["api-1"]
};

config.endpoints.push("api-2"); // Vẫn hợp lệ theo kiểu này.
```

Một khai báo sâu hơn ở nhánh array:

```ts
type SafeConfiguration = Readonly<{
  retries: number;
  endpoints: readonly string[];
}>;
```

Giờ `config.endpoints.push` không hợp lệ **theo static type** khi dùng một biến thuộc kiểu `SafeConfiguration`.

### 7.1. Runtime vẫn có thể mutate qua alias khác

```ts
const mutableEndpoints = ["api-1"];

const safe: SafeConfiguration = {
  retries: 3,
  endpoints: mutableEndpoints
};

mutableEndpoints.push("api-2");

// safe.endpoints quan sát thêm phần tử.
```

Nghĩa là **chữ ký readonly không thay cho ranh giới sở hữu dữ liệu**.

### 7.2. `Object.freeze` là shallow

```ts
const frozen = Object.freeze({
  retries: 3,
  endpoints: ["api-1"]
});

// frozen.retries = 4; // TypeScript báo lỗi.
// Tại runtime strict mode, ghi property frozen có thể ném TypeError.

frozen.endpoints.push("api-2"); // Mảng lồng vẫn có thể sửa.
```

Nếu muốn snapshot sâu, cần sao chép và/hoặc đóng băng đủ các tầng theo **miền dữ liệu**. Một utility deep freeze phải xử lý cycle, loại object đặc biệt và những tham chiếu có thể nằm ngoài quyền sở hữu; không thể mặc định phù hợp cho mọi đối tượng JavaScript.

### 7.3. Suy luận về tính thuần từ hợp đồng giá trị

Lõi thuần nên được gọi trên **giá trị ổn định trong khoảng tính toán**. Nếu caller cố tình thay dữ liệu cùng lúc hoặc một callback tác động vào các object lồng, TypeScript không tự ngăn kết quả phụ thuộc lịch sử state.

Bất biến là cách giúp thực thi giả định này, không phải một từ khóa thay thế toàn bộ phân tích ownership.

## 8. Rò rỉ tham chiếu làm mutation cục bộ thành hiệu ứng quan sát được

Ví dụ bắt đầu bằng một array mới:

```ts
const leaked: number[][] = [];

function buildBroken(values: readonly number[]): number[] {
  const result: number[] = [];

  leaked.push(result); // Công bố result khi chưa hoàn thành.

  for (const value of values) {
    result.push(value * 2);
  }

  return result;
}
```

`result` được tạo bên trong hàm, nhưng sau `leaked.push(result)`, nó đã trở thành **object có thể quan sát qua biến bên ngoài**. Những lần `result.push` tiếp theo sửa một vùng dữ liệu mà thành phần khác có thể truy cập.

### 8.1. Gửi object cho callback cũng có thể làm lộ

```ts
function buildAndNotify(
  values: readonly number[],
  notify: (draft: number[]) => void
): number[] {
  const result: number[] = [];

  notify(result); // Callback có thể giữ reference.

  for (const value of values) {
    result.push(value * 2);
  }

  return result;
}
```

Nếu `notify` ghi log, thêm vào cache hoặc giữ bản tham chiếu, việc xây dựng không còn được bao bọc bằng một ranh giới thuần kín. Ngay cả khi callback là do caller truyền, **hợp đồng của nó quyết định nó có tạo hiệu ứng hoặc rò rỉ**.

### 8.2. “Không ai nhìn thấy giữa các bước” là vấn đề hợp đồng

Trong một lời gọi đồng bộ đơn giản của JavaScript, code ngoài thường không xen vào giữa từng dòng theo cách tùy ý. Tuy nhiên, callback, getter, proxy, closure được lưu hoặc các công cụ quan sát state có thể mở đường quan sát. Trong các ngôn ngữ có multithreading và object chia sẻ thực sự, nguy cơ còn rõ hơn.

Vì vậy tiêu chí đúng không phải “thân hàm chạy nhanh nên chắc không ai nhìn thấy”, mà là **không công bố tham chiếu mutable khi chưa hoàn tất và không có alias ngoài**.

## 9. Closure: biến ở trong hàm nhưng hiệu ứng sống qua nhiều lần gọi

Ví dụ:

```ts
function makeCounter(): () => number {
  let count = 0;

  return () => {
    count += 1;
    return count;
  };
}

const counter = makeCounter();

console.log(counter()); // 1
console.log(counter()); // 2
console.log(counter()); // 3
```

`count` được khai báo bên trong `makeCounter`, nhưng closure trả ra **giữ quyền truy cập đến biến ấy sau khi hàm tạo kết thúc**. Lời gọi `counter()` có trạng thái nội bộ và lần thứ hai trả giá trị khác lần thứ nhất dù không có tham số mới.

**Không thể gọi `counter()` là hàm thuần chỉ vì biến `count` không nằm ở scope global.**

### 9.1. Factory có thể tạo một giá trị chức năng stateful

`makeCounter()` bản thân tạo một closure mới mỗi lần gọi; việc tạo closure không nhất thiết sửa state ngoài. Nhưng closure trả về **là một chức năng có trạng thái khi được gọi**.

Cần phân biệt:

- **Tính thuần của lời gọi tạo factory** theo các quan sát đã chọn.
- **Tính thuần của callback mà factory trả về** qua nhiều lần sử dụng.

### 9.2. Chuyển state thành dữ liệu tường minh

```ts
type CounterState = Readonly<{ count: number }>;

function increment(
  state: CounterState
): CounterState {
  return { count: state.count + 1 };
}

const s0: CounterState = { count: 0 };
const s1 = increment(s0);
const s2 = increment(s1);

// s0.count = 0
// s1.count = 1
// s2.count = 2
```

Bây giờ phép biến đổi là:

\[
\operatorname{increment}: State \rightarrow State
\]

Không có biến đóng kín mutable được cập nhật qua những lần gọi. Đây là nền tảng của cách mô hình hóa **state transition thuần**, có thể mở rộng thành:

\[
\operatorname{step}: (State, Command)\rightarrow(NewState, Result)
\]

### 9.3. Khi closure mutable vẫn hợp lý

Một counter stateful, cache nội bộ hoặc iterator có thể hoàn toàn phù hợp trong **lớp thực thi** hoặc một object có ownership rõ. Vấn đề là **nhận diện đúng bản chất** để không áp dụng nhầm các quy luật của pure function cho nó.

## 10. Hàm bậc cao có thể mang hiệu ứng từ callback

Một hàm nhận callback:

```ts
function transformAll<T, U>(
  values: readonly T[],
  mapper: (value: T) => U
): U[] {
  const output: U[] = [];

  for (const value of values) {
    output.push(mapper(value));
  }

  return output;
}
```

Về mặt cấu trúc, `transformAll` chỉ tạo mảng output mới và sửa nó cục bộ. Nhưng nếu callback có side effect:

```ts
const audit: number[] = [];

const result = transformAll([1, 2, 3], value => {
  audit.push(value);
  return value * 2;
});
```

thì toàn bộ lời gọi **gây hiệu ứng** qua `audit.push`.

### 10.1. Một hàm bậc cao không tự bảo đảm mapper thuần

Kiểu `(value: T) => U` trong TypeScript **không mã hóa purity**. Cần hợp đồng về callback: chỉ phụ thuộc input, không mutate state ngoài, không phụ thuộc clock/random/I/O, và không thay đổi các đối số bằng alias.

### 10.2. Getter và Proxy có thể gây hiệu ứng khi đọc

```ts
let reads = 0;

const source = {
  get value(): number {
    reads += 1;  // Tác dụng phụ trong getter.
    return 5;
  }
};

function readValue(
  input: { readonly value: number }
): number {
  return input.value * 2;
}

readValue(source); // reads thay đổi.
```

Thậm chí việc **chỉ đọc property** có thể thực thi code có hiệu ứng. Vì vậy, để kết luận một phép biến đổi thuần, cần hiểu bản chất của dữ liệu đầu vào chứ không chỉ nhìn kiểu object.

### 10.3. Thực thi lười và phép tính theo ngữ cảnh

Trong pipeline lazy, callback có thể được gọi **sau thời điểm xây dựng pipeline**, hoặc không được gọi nếu kết quả không được tiêu thụ. Khi callback có side effect, thay đổi cách hợp thành, dừng sớm hoặc thực thi song song có thể đổi **thời điểm và số lần hiệu ứng**.

Đó là một lý do dùng callback thuần trong `map`, `filter` và các cấu trúc kiểu Functor giúp suy luận dễ hơn.

## 11. Reference identity và tính minh bạch tham chiếu: giới hạn cần nói rõ

**Referential transparency** thường được mô tả: thay một biểu thức bằng giá trị của nó mà không đổi hành vi quan sát được của chương trình.

Với giá trị số:

```ts
const a = square(3) + square(3);
const b = 9 + 9;

// a và b cùng là 18.
```

Với object được cấp phát mới:

```ts
function doubleValues(
  values: readonly number[]
): number[] {
  return values.map(x => x * 2);
}

const first = doubleValues([1, 2]);
const second = doubleValues([1, 2]);

console.log(first);            // [2, 4]
console.log(second);           // [2, 4]
console.log(first === second); // false
```

Hai output có **nội dung bằng nhau** nhưng không phải cùng tham chiếu. Nếu client quan sát `===`, identity của object mới có thể được phân biệt.

### 11.1. Đừng đồng nhất equality theo giá trị với identity

Trong một mô hình FP dựa trên giá trị, ta quan tâm đến **nội dung và hợp đồng**; việc tạo object mới thường được xem là chi tiết triển khai không làm đổi ý nghĩa biến đổi.

Nhưng JavaScript cho phép quan sát:

- `===` giữa hai object,
- Dùng object làm key trong `Map` hoặc `WeakMap`,
- Tham chiếu đối tượng được giữ qua các lần gọi.

Do đó, nói “mọi hàm tạo object mới đều hoàn toàn thay thế được bằng cùng một object vật lý” là **không chính xác trong mọi ngữ cảnh JavaScript**.

### 11.2. Quy luật ở mức nào?

Nếu API mô hình hóa danh sách như **giá trị**, có thể kiểm tra:

```ts
const sameContents =
  JSON.stringify(first) === JSON.stringify(second);

// true trong ví dụ đơn giản với mảng số có thứ tự.
```

`JSON.stringify` không phải hàm so sánh tổng quát cho mọi object (property order, `undefined`, cycle, Map/Set, giá trị đặc biệt...). Ví dụ chỉ minh họa **quan hệ bằng nhau theo nội dung** trên dãy số hữu hạn.

Một thư viện FP nghiêm túc cần xác định **nghĩa của equality**, thay vì dựa vào mọi chi tiết identity của host language.

### 11.3. Cấp phát bộ nhớ cũng có tác động tài nguyên

Việc tạo array mới ảnh hưởng đến bộ nhớ, GC và thời gian. Ở cấp độ hiệu năng, đây là những khác biệt có thể đo. Nhưng chúng thường không được xem là **tác dụng phụ miền nghiệp vụ** khi nói một phép biến đổi là thuần về giá trị.

Phân biệt **ngữ nghĩa giá trị** và **hành vi tài nguyên/identity của runtime** giúp tránh phát biểu tuyệt đối sai.

## 12. Exception, logging, thời gian và random: phân tích theo loại quan sát

Một số tình huống không thể kết luận chỉ bằng câu “có/không có phép gán”.

| Hành vi | Tính chất cần quan tâm |
| --- | --- |
| Tăng biến đếm local | Có thể chỉ là chi tiết tính toán |
| Ghi biến global | Hiệu ứng quan sát được |
| Sửa array đầu vào | Hiệu ứng qua alias |
| `console.log` | Hiệu ứng I/O |
| `Date.now()` | Đọc nguồn thời gian ngoài input |
| `Math.random()` | Đọc/tiến hóa trạng thái RNG ngầm |
| `throw new RangeError(...)` | Kết thúc bằng exception; cần xét mô hình lỗi và totality |
| Cấp phát array mới | Quan sát bằng identity/tài nguyên, nhưng thường hợp lệ trong mô hình giá trị |
| `Object.freeze` trên object mới riêng tư | Mutation cục bộ khi xây giá trị |
| `Object.freeze` trên object của caller | Làm thay đổi khả năng sửa của dữ liệu ngoài; tác dụng phụ |

### 12.1. Một phép kiểm tra có thể báo lỗi xác định

```ts
function reciprocal(x: number): number {
  if (x === 0) {
    throw new RangeError("Không chia cho 0");
  }

  return 1 / x;
}
```

Với cùng input `0`, hàm luôn đi vào nhánh lỗi theo hợp đồng. Điều đó khác với đọc đồng hồ hoặc sửa state chia sẻ.

Tuy nhiên, exception ảnh hưởng đến **control flow** và cho thấy hàm không trả một giá trị số thành công trên toàn bộ miền `number`. Khi cần suy luận đại số hoặc xử lý lỗi như dữ liệu, ta có thể chuyển sang kiểu kết quả.

### 12.2. Biểu diễn lỗi như dữ liệu

```ts
type Result<T, E> =
  | { readonly ok: true; readonly value: T }
  | { readonly ok: false; readonly error: E };

function reciprocalResult(
  x: number
): Result<number, "ZERO"> {
  if (x === 0) {
    return { ok: false, error: "ZERO" };
  }

  return { ok: true, value: 1 / x };
}
```

Kiểu `Result` giúp caller xử lý hai nhánh **bằng phép biến đổi dữ liệu**. Vẫn cần xác định chính sách với `NaN`, infinity và số không hữu hạn nếu miền nghiệp vụ không cho phép chúng.

### 12.3. Thời gian và nguồn ngẫu nhiên nên được đưa thành input

```ts
function expiresAt(
  expirationMillis: number,
  nowMillis: number
): boolean {
  return nowMillis > expirationMillis;
}
```

`nowMillis` được lấy ở lớp ngoài bằng `Date.now()`. Hàm quyết định ở trên chỉ nhận các giá trị đã biết.

Tương tự, quyết định dựa vào một số ngẫu nhiên có thể nhận **giá trị đã sinh** hoặc một trạng thái generator được chuyển tường minh, thay vì gọi `Math.random()` ẩn trong lõi.

## 13. Tư duy ownership: ai được phép thay đổi dữ liệu?

Một cách suy luận hữu ích là chia object thành ba nhóm:

1. **Owned local:** object mới chỉ thuộc lời gọi hiện tại, chưa bị chia sẻ.
2. **Borrowed input:** object caller truyền vào; hàm nên đọc mà không sửa nếu hợp đồng thuần.
3. **Shared/external:** dữ liệu toàn cục, cache, file, database, UI hoặc resource được nhiều phần chương trình giữ.

Ta có thể thiết kế:

```text
Input bất biến / borrowed
        ↓ chỉ đọc
  Function body
        ↓
 Local builder mới (owned)
        ↓ mutation chỉ ở đây
 Snapshot / result hoàn chỉnh
        ↓
      Caller
```

### 13.1. Ownership là một hợp đồng, không chỉ từ khóa

Một số ngôn ngữ có hệ thống ownership/borrowing mạnh hơn TypeScript. Trong TypeScript, hệ thống kiểu không luôn chứng minh được không alias/mutation, nên thiết kế API, review và test cần cùng bảo vệ giả định.

### 13.2. Biến local giữ một global vẫn là chia sẻ

```ts
const shared: number[] = [];

function addOne(): void {
  const local = shared;
  local.push(1);
}
```

`local` không biến `shared` thành dữ liệu riêng. Tính cục bộ **phải áp dụng cho object/vùng nhớ**, không chỉ cho tên biến.

### 13.3. Mutation có chủ sở hữu rõ ràng không phải lúc nào cũng xấu

Một object builder trong lớp ngoài, một state machine điều phối hoặc repository cập nhật database có thể cần mutation. Quan trọng là:

- Ai được phép ghi?
- Khi nào object được công bố?
- Có giao thức đồng bộ nào?
- Kết quả ghi có thể kiểm thử/rollback hay không?
- Lõi nghiệp vụ có thể được tách thành pure transitions không?

Tính thuần là một **công cụ thiết kế để giảm vùng khó suy luận**, không phải lệnh cấm mọi thay đổi cần thiết của hệ thống.

## 14. Ví dụ thực tế: xây bản báo giá bằng mutable builder cục bộ

Giả sử ứng dụng tính báo giá cho danh sách sản phẩm. Yêu cầu:

- Không sửa danh sách hoặc từng dòng hàng từ caller.
- Đơn giá và số lượng phải là số nguyên an toàn trong miền hợp lệ.
- Chiết khấu tính trên tổng tiền và làm tròn xuống đơn vị cent.
- Kết quả có các dòng được sắp theo SKU **mà không sắp xếp input**.
- Mỗi lần gọi tạo một báo giá có nội dung xác định từ cùng input.
- Không gọi database, clock, logging hoặc API bên ngoài trong lõi.

Mô hình:

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CartInput = Readonly<{
  lines: readonly LineItem[];
  discountPercent: number;
}>;

type QuotedLine = Readonly<{
  sku: string;
  totalCents: number;
}>;

type Quote = Readonly<{
  rows: readonly QuotedLine[];
  grossCents: number;
  discountCents: number;
  netCents: number;
}>;
```

### 14.1. Lõi sử dụng vòng lặp và push cục bộ

```ts
function checkedAdd(a: number, b: number): number {
  const sum = a + b;

  if (!Number.isSafeInteger(sum)) {
    throw new RangeError("Tổng vượt miền số nguyên an toàn");
  }

  return sum;
}

function quoteCart(input: CartInput): Quote {
  const percent = input.discountPercent;

  if (!Number.isInteger(percent) || percent < 0 || percent > 100) {
    throw new RangeError("Phần trăm phải từ 0 đến 100");
  }

  const rows: QuotedLine[] = [];
  let gross = 0;

  for (const line of input.lines) {
    if (line.sku.trim().length === 0) {
      throw new RangeError("SKU rỗng");
    }

    if (!Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new RangeError("Đơn giá hoặc số lượng sai");
    }

    const lineTotal = line.unitPriceCents * line.quantity;

    if (!Number.isSafeInteger(lineTotal)) {
      throw new RangeError("Dòng hàng bị tràn số");
    }

    gross = checkedAdd(gross, lineTotal);

    // Object row chỉ được tạo và giữ trong lời gọi này.
    rows.push({
      sku: line.sku,
      totalCents: lineTotal
    });
  }

  // sort() thay đổi rows, nhưng rows được tạo mới và chưa rò rỉ.
  rows.sort((a, b) =>
    a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
  );

  const scaledDiscount = gross * percent;

  if (!Number.isSafeInteger(scaledDiscount)) {
    throw new RangeError("Chiết khấu bị tràn số");
  }

  const discount = Math.floor(scaledDiscount / 100);

  // Output chỉ mang các giá trị primitive trong ví dụ.
  return Object.freeze({
    rows: Object.freeze(rows.map(row => Object.freeze(row))),
    grossCents: gross,
    discountCents: discount,
    netCents: gross - discount
  });
}
```

Ở đây có **ba dạng mutation cục bộ**:

- `gross = checkedAdd(...)` gán lại biến của lời gọi.
- `rows.push(...)` bổ sung phần tử vào array mới.
- `rows.sort(...)` sắp xếp array mới.

Những thay đổi đó không làm thay đổi `input.lines` hay các object `line`. Hàm xây một giá trị đầu ra mới từ dữ liệu đầu vào, có kiểm tra các invariant được mô tả.

### 14.2. Vì sao output được đóng băng?

`rows` được cấp phát riêng và có các `QuotedLine` chỉ chứa `sku: string` và `totalCents: number`. Đóng băng mỗi row, mảng và object Quote giúp hạn chế caller làm thay đổi **kết quả sau khi được công bố**.

Không được suy rộng rằng `Object.freeze` ở trên là một tiện ích deep-freeze tổng quát: nó phù hợp vì **cấu trúc output cụ thể này nông và chỉ chứa các trường primitive**.

### 14.3. Kết quả nghiệp vụ tính tay

Input:

```text
BOOK: 2 × 12.000 = 24.000 cent
PEN:  1 ×  6.000 =  6.000 cent
discountPercent = 10

gross = 30.000 cent
discount = floor(30.000 × 10 / 100) = 3.000 cent
net = 27.000 cent
```

Một báo giá đúng phải có `grossCents=30000`, `discountCents=3000` và `netCents=27000`. Các row được sắp theo SKU để đầu ra có thứ tự rõ ràng, không phụ thuộc thứ tự nhập.

### 14.4. Giới hạn của ví dụ tiền tệ

- Giới hạn giá trị bằng `Number.isSafeInteger` và phép nhân trung gian.
- Không mang đơn vị currency; hệ thống nhiều đồng tiền cần một `Money` value object.
- Không tính thuế, phí hoặc chính sách làm tròn phức tạp.
- Không bao gồm lỗi hạ tầng; mọi lỗi được xét trong ví dụ là lỗi input hoặc số học.
- Caller phải cung cấp **dữ liệu ổn định khi thực thi**. `readonly` không ngăn một alias mutable hoặc getter có side effect ngoài hợp đồng.

## 15. Chương trình TypeScript hoàn chỉnh để tự chạy và kiểm tra

Đoạn dưới là một tệp `local-mutation-demo.ts` độc lập về mặt kiến thức. Có thể biên dịch với TypeScript đặt `strict: true` và thư viện JavaScript hiện đại hỗ trợ `Object.freeze`, `Number.isSafeInteger`. Nó gồm cả triển khai và các ca kiểm tra không sửa input, kết quả đúng, kết quả rỗng, đầu vào sai và độc lập identity.

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CartInput = Readonly<{
  lines: readonly LineItem[];
  discountPercent: number;
}>;

type QuotedLine = Readonly<{
  sku: string;
  totalCents: number;
}>;

type Quote = Readonly<{
  rows: readonly QuotedLine[];
  grossCents: number;
  discountCents: number;
  netCents: number;
}>;

function checkedAdd(a: number, b: number): number {
  const result = a + b;
  if (!Number.isSafeInteger(result)) {
    throw new RangeError("Tổng không an toàn");
  }
  return result;
}

function quoteCart(input: CartInput): Quote {
  const percent = input.discountPercent;

  if (!Number.isInteger(percent) || percent < 0 || percent > 100) {
    throw new RangeError("Phần trăm sai");
  }

  const rows: QuotedLine[] = [];
  let gross = 0;

  for (const line of input.lines) {
    if (!line.sku.trim()) {
      throw new RangeError("SKU rỗng");
    }

    if (!Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new RangeError("Giá hoặc số lượng sai");
    }

    const rowTotal = line.unitPriceCents * line.quantity;

    if (!Number.isSafeInteger(rowTotal)) {
      throw new RangeError("Dòng hàng bị tràn số");
    }

    gross = checkedAdd(gross, rowTotal);
    rows.push({ sku: line.sku, totalCents: rowTotal });
  }

  rows.sort((a, b) =>
    a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
  );

  const scaledDiscount = gross * percent;

  if (!Number.isSafeInteger(scaledDiscount)) {
    throw new RangeError("Chiết khấu bị tràn số");
  }

  const discount = Math.floor(scaledDiscount / 100);

  return Object.freeze({
    rows: Object.freeze(rows.map(row => Object.freeze(row))),
    grossCents: gross,
    discountCents: discount,
    netCents: gross - discount
  });
}

function check(value: unknown, message: string): asserts value {
  if (!value) throw new Error(message);
}

function expectRangeError(action: () => unknown): void {
  let observed = false;

  try {
    action();
  } catch (error) {
    if (!(error instanceof RangeError)) throw error;
    observed = true;
  }

  check(observed, "Phải có RangeError");
}

function runDemo(): void {
  const book = {
    sku: "BOOK",
    unitPriceCents: 12_000,
    quantity: 2
  };

  const pen = {
    sku: "PEN",
    unitPriceCents: 6_000,
    quantity: 1
  };

  const lines = [pen, book];
  const cart: CartInput = {
    lines,
    discountPercent: 10
  };

  const first = quoteCart(cart);
  const second = quoteCart(cart);

  check(first.grossCents === 30_000, "Sai gross");
  check(first.discountCents === 3_000, "Sai discount");
  check(first.netCents === 27_000, "Sai net");
  check(first.rows[0]?.sku === "BOOK", "Sai thứ tự row");
  check(first.rows[1]?.sku === "PEN", "Sai thứ tự row");

  // Không sửa thứ tự array của caller.
  check(lines[0] === pen, "Đã sửa thứ tự input");
  check(lines[1] === book, "Đã sửa thứ tự input");
  check(book.quantity === 2, "Đã sửa phần tử đầu vào");

  // Nội dung kết quả có ý nghĩa giống nhau;
  // không đòi reference identity giống nhau.
  check(first !== second, "Mong mỗi lần gọi tạo Quote mới");
  check(
    first.netCents === second.netCents,
    "Cùng input phải ra cùng net"
  );

  // Chỉ sửa dữ liệu của caller SAU khi lời gọi hoàn tất.
  // Kết quả cũ giữ snapshot của các scalar đã tính.
  book.quantity = 10;

  check(first.netCents === 27_000, "Output cũ bị thay đổi");

  const afterChange = quoteCart(cart);
  check(afterChange.netCents === 113_400, "Sai theo input mới");

  const empty = quoteCart({
    lines: [],
    discountPercent: 10
  });

  check(empty.grossCents === 0, "Giỏ rỗng phải có gross=0");
  check(empty.netCents === 0, "Giỏ rỗng phải có net=0");

  expectRangeError(() =>
    quoteCart({
      lines: [{ sku: "BAD", unitPriceCents: -1, quantity: 1 }],
      discountPercent: 10
    })
  );

  expectRangeError(() =>
    quoteCart({
      lines: [{ sku: "MAX", unitPriceCents: Number.MAX_SAFE_INTEGER,
                quantity: 2 }],
      discountPercent: 10
    })
  );

  console.log("PASS: local mutation and input non-interference");
  console.log(first);
}

runDemo();
```

### 15.1. Chú ý sửa input sau khi gọi không làm phép tính trước đó thiếu thuần

Trong chương trình, `book.quantity = 10` xảy ra **sau** khi `first` và `second` đã được tạo. Đây là mutation **do caller thực hiện**, không phải do `quoteCart`. Kết quả cũ giữ các giá trị scalar được tính khi hàm được gọi.

Một lần gọi mới `quoteCart(cart)` có **input mang nội dung khác**, nên kết quả khác không vi phạm tính xác định.

Đặc biệt, với `book` từ 2 lên 10:

```text
BOOK: 10 × 12.000 = 120.000
PEN:   1 ×  6.000 =   6.000

gross = 126.000
discount 10% = 12.600
net = 113.400
```

### 15.2. Vì sao chương trình không chỉ kiểm tra output?

Các assert về `lines[0]`, `lines[1]` và `book.quantity` giúp phát hiện **tác dụng phụ lên input** — một lỗi mà test chỉ so `netCents` có thể bỏ sót.

### 15.3. Tại sao không lấy log trong `quoteCart`?

`console.log` thuộc **lớp quan sát/thực thi** của `runDemo`, không nằm trong lõi. Việc tách này giúp `quoteCart` chỉ diễn đạt phép tính và dễ sử dụng trong pipeline thuần, test hoặc xử lý song song khi đầu vào ổn định.

### 15.4. Một giới hạn kiểm thử cần ghi nhớ

Bộ test ví dụ không chứng minh tổng quát tính thuần. Một hàm vẫn có thể ghi state ngoài mà test chưa quan sát. Cần kết hợp **hợp đồng, review đường tham chiếu và các phép kiểm tra non-interference**.

## 16. Kiểm thử: giá trị đúng và input không bị can thiệp

Một kế hoạch kiểm thử riêng cho chủ đề này nên có hai trục.

**Trục A — tính đúng của phép tính:**

- Input bình thường → expected được tính tay.
- Input rỗng → kết quả theo hợp đồng.
- Điểm biên → chính sách kiểm tra giá trị.
- Input sai/overflow → error type mong đợi.
- Cùng input ổn định → kết quả tương đương về giá trị.

**Trục B — không tạo hiệu ứng quan sát được:**

- Mảng nguồn giữ nguyên thứ tự, độ dài và phần tử.
- Object lồng không bị sửa.
- Không ghi vào cache/global trong lõi.
- Builder không rò rỉ qua callback hoặc thuộc tính bên ngoài.
- Sau khi gọi, thay đổi dữ liệu input ở caller không làm đổi snapshot output đã nhận.

### 16.1. Test phát hiện mutation của `sort`

```ts
function sortedCopy(input: readonly number[]): number[] {
  const result = [...input];
  result.sort((a, b) => a - b);
  return result;
}

const source = [8, 2, 5];
const before = [...source];
const sorted = sortedCopy(source);

check(sorted.join(",") === "2,5,8", "Sai kết quả");
check(source.join(",") === before.join(","), "Đã sửa input");
```

Nếu người viết vô tình đổi `result.sort` thành `input.sort` (bằng cách nới kiểu), test non-interference có thể phát hiện.

### 16.2. Kiểm tra nested aliases

```ts
const items = [{ sku: "A", quantity: 1 }];

const changed = items.map(item => ({
  ...item,
  quantity: item.quantity + 1
}));

check(items[0].quantity === 1, "Đã sửa nested input");
check(changed[0].quantity === 2, "Sai output");
```

Khi object lồng sâu hơn, phải tạo test ở chính đường tham chiếu có nguy cơ bị sửa.

### 16.3. Không lạm dụng `Object.freeze` trong test

Có thể đóng băng input để làm lộ một số thao tác sửa sai:

```ts
const frozen = Object.freeze([1, 2, 3]);

// frozen.push(4); // Lỗi kiểu;
// ở runtime strict mode, thao tác sửa array frozen thường ném.
```

Nhưng `Object.freeze` là shallow. Nếu phần tử là object mutable, đóng băng array không cấm sửa property của phần tử. Test không nên coi một lần `freeze` là bằng chứng không có side effect ở mọi tầng.

### 16.4. Kiểm thử property: cấu trúc đầu ra được xác định từ input

Với `doubled`:

```ts
const values = [1, -2, 0, 5];
const result = doubled(values);

check(result.length === values.length, "Sai độ dài");

for (let i = 0; i < values.length; i++) {
  check(result[i] === 2 * values[i], "Sai phép map");
}
```

Có thể dùng property-based generator để kiểm tra nhiều dãy input trong miền không gây sai khác số học ngoài ý muốn. Tuy nhiên, property không thay thế ví dụ expected cụ thể và kiểm tra không sửa input.

## 17. Liên hệ với hợp thành, Functor, Monad và bất biến

Một phép biến đổi thuần có thể được **hợp thành**:

```ts
const trim = (text: string): string => text.trim();
const upper = (text: string): string => text.toUpperCase();

const normalized = (text: string): string =>
  upper(trim(text));
```

Vì không có hiệu ứng ngoài, ta có thể suy luận kết quả từ chuỗi phép tính, không phải theo dõi lịch sử ghi state.

### 17.1. Luật Functor được phát biểu theo giá trị

Với `Array.map` và hai hàm thuần `f`, `g`:

\[
map(g, map(f, xs)) \equiv map(g\circ f, xs)
\]

ở đây `≡` có nghĩa **nội dung kết quả tương đương theo hợp đồng**. Phải tránh diễn giải thành mọi object trong hai pipeline có **reference identity** giống nhau.

Nếu callback viết log hoặc sửa object bên ngoài, các cách hợp thành có thể khác hành vi quan sát, nhất là với lazy evaluation, dừng sớm hoặc song song hóa.

### 17.2. State chuyển thành giá trị, thay vì state ẩn

Một phép chuyển:

```ts
type State = Readonly<{ balanceCents: number }>;

function deposit(
  state: State,
  amountCents: number
): State {
  if (!Number.isSafeInteger(amountCents) || amountCents < 0) {
    throw new RangeError("Số tiền nạp sai");
  }

  const newBalance = state.balanceCents + amountCents;

  if (!Number.isSafeInteger(newBalance)) {
    throw new RangeError("Số dư vượt miền");
  }

  return { balanceCents: newBalance };
}
```

giữ state cũ và trả state mới. Mô hình này hỗ trợ suy luận về stateful computations qua kiểu dữ liệu như `State<S,A>` trong các thư viện FP, nhưng không yêu cầu người mới học phải triển khai Monad ngay.

### 17.3. Điều kiện để các luật đại số có ý nghĩa

- Hàm nhận các giá trị trong miền hợp lệ.
- Quan hệ equality được xác định rõ.
- Callback không gây hiệu ứng làm thay đổi ngữ cảnh.
- Không có nguồn dữ liệu ẩn thay đổi kết quả.
- Những lỗi/ngoại lệ được xử lý theo cùng mô hình.

Một thư viện có kiểu `map` không tự chứng minh mọi callback người dùng cung cấp là pure.

## 18. Functional core – imperative shell và ranh giới hiệu ứng

Một ứng dụng thật luôn cần hiệu ứng: lưu dữ liệu, gửi email, cập nhật UI, đọc đồng hồ hoặc gọi gateway. Mục tiêu của functional style không phải phủ nhận I/O, mà là **giữ những hiệu ứng ấy ở ranh giới rõ ràng**.

Sơ đồ:

```mermaid
flowchart TD
  R["Request / Input bên ngoài"] --> V["Validate & snapshot"]
  V --> P["Functional core: quyết định thuần"]
  P --> Q["Value / New state / Command data"]
  Q --> X["Imperative shell: thực thi I/O"]
  X --> O["DB / Network / UI / Log"]
```

### 18.1. Tách tính toán khỏi gửi email

Không nên trộn:

```ts
async function calculateAndSend(
  cart: CartInput,
  email: string
): Promise<Quote> {
  const quote = quoteCart(cart);

  // Giả định: sendEmail là thao tác network có hiệu ứng.
  await sendEmail(email, quote);

  return quote;
}
```

Đây là một hàm điều phối **có hiệu ứng**, dù `quoteCart` bên trong vẫn là lõi thuần. Không nên gọi toàn bộ `calculateAndSend` là pure.

### 18.2. Biểu diễn ý định như dữ liệu

```ts
type EmailCommand = Readonly<{
  to: string;
  subject: string;
  amountCents: number;
}>;

function buildReceipt(
  email: string,
  quote: Quote
): EmailCommand {
  return {
    to: email,
    subject: "Xác nhận đơn hàng",
    amountCents: quote.netCents
  };
}
```

`buildReceipt` chỉ tạo **mô tả của hành động**, không tự gửi. Một adapter thực thi `EmailCommand` sau khi quyết định nghiệp vụ hoàn tất.

Không nhầm **tạo command/event data** với **thực thi command/event**. Việc thực thi bên ngoài còn cần xử lý retry, idempotency và lỗi hạ tầng.

### 18.3. Local mutation trong shell có thể là hợp lệ

Một HTTP handler, repository hoặc lớp lưu cache có thể phải sửa state. Hãy xác định ownership và trách nhiệm của chúng. Quan trọng là **quy tắc tính toán cốt lõi** không cần biết chi tiết những hiệu ứng đó khi test và tái sử dụng.

## 19. Đánh đổi hiệu năng, bộ nhớ và đồng thời

Chọn mutation cục bộ thường là một cách cân bằng:

| Cách làm | Lợi ích | Điều cần lưu ý |
| --- | --- | --- |
| Không mutation, luôn tạo giá trị qua spread/map | Dễ đọc theo hướng khai báo | Có thể tạo nhiều object tạm |
| Builder mutable riêng cho lời gọi | Giảm cấp phát trung gian, dễ dùng vòng lặp | Phải bảo đảm không alias/rò rỉ |
| Sửa trực tiếp input | Có thể tiết kiệm một bản sao | Phá hợp đồng pure, dễ gây lỗi dùng chung |
| Persistent data structure | Giữ nhiều phiên bản với chia sẻ cấu trúc | Độ phức tạp và đặc điểm truy cập khác |
| Memoization nội bộ | Tránh tính lại ở một số workload | Cần giải quyết trạng thái ẩn và đồng thời |
| Mutation trong shell được kiểm soát | Phù hợp hệ thống có I/O | Cần transaction/locking/ownership phù hợp |

### 19.1. Local builder có thể giúp CPU và GC

```ts
function squares(values: readonly number[]): number[] {
  const out: number[] = [];

  for (const value of values) {
    out.push(value * value);
  }

  return out;
}
```

Cách này có thể tránh tạo nhiều array trung gian như `values.map(...).filter(...).map(...)` khi xử lý nhiều bước. Nhưng **không nên khẳng định nó luôn nhanh hơn**: JIT, thư viện, kích thước input và tối ưu runtime có thể làm kết quả khác nhau.

Cần benchmark workload thực trước khi lựa chọn vì lý do hiệu năng.

### 19.2. Không rò rỉ builder giữa các tác vụ

Nếu hai tác vụ cùng ghi vào một array global hoặc một builder static, tính cục bộ bị mất. Với Java hoặc môi trường JavaScript dùng worker/shared memory, race và synchronization trở thành vấn đề.

Nếu mỗi tác vụ xử lý trên snapshot riêng và trả kết quả riêng, không cần khóa để bảo vệ **chính builder riêng tư của nó**. Bước gộp kết quả vẫn phải đúng luật, đặc biệt khi parallel reduction có nhiều cách chia.

### 19.3. Bất biến không tự bảo đảm transaction

Hai request có thể cùng tính một quyết định thuần dựa trên cùng snapshot tồn kho và cùng trả “đủ hàng”. Nếu cả hai cùng commit mà không có atomic check/versioning, có thể xảy ra bán quá số lượng.

**Pure decision** giúp kiểm thử logic; **transaction / concurrency control** vẫn cần ở ranh giới thực thi.

### 19.4. Đừng tối ưu trước khi xác định nơi có tác dụng phụ

Làm rõ aliasing và ownership trước, test tính đúng và non-interference, sau đó mới đo cấp phát, CPU, GC và tranh chấp. Một phép biến đổi làm sai dữ liệu input dù nhanh hơn không phải một tối ưu chấp nhận được nếu hợp đồng yêu cầu thuần.

## 20. Những nhầm lẫn phổ biến

1. **“Hàm thuần không được dùng `let`.”** Sai: gán lại biến local riêng tư không nhất thiết là hiệu ứng quan sát được.
2. **“Cứ thấy `push` là hàm không thuần.”** Chưa đúng: `push` vào array mới riêng tư có thể là chi tiết xây kết quả.
3. **“Tên biến local bảo đảm object thuộc riêng hàm.”** Sai: biến có thể giữ alias của tham số hoặc global.
4. **“Không có setter nên object bất biến.”** Chưa chắc: reference lồng nhau hoặc accessor có thể thay đổi state.
5. **“`readonly` đóng băng object JavaScript tại runtime.”** Sai: chủ yếu là ràng buộc kiểu của TypeScript.
6. **“`Object.freeze` mặc định đóng băng sâu.”** Sai: nó tác động nông lên chính object được truyền.
7. **“Spread `{...obj}` sao chép sâu mọi property.”** Sai: các reference lồng vẫn được chia sẻ.
8. **“Array `sort()` trả mảng mới mà không sửa input.”** Sai: `sort` sửa mảng nhận lời gọi.
9. **“Một callback nhận `(x)=>y` chắc chắn thuần.”** Sai: kiểu hàm không mã hóa tác dụng phụ.
10. **“Đọc một property luôn thuần.”** Sai: getter và Proxy có thể thực thi logic có hiệu ứng.
11. **“Biến đóng kín trong closure là local nên không gây state.”** Sai: closure giữ trạng thái qua nhiều lời gọi.
12. **“Hai mảng có nội dung bằng nhau phải thỏa `===`.”** Sai: reference identity khác value equality.
13. **“Nếu hàm luôn trả cùng số, nó chắc chắn thuần.”** Sai: có thể ghi log, cache hoặc biến global.
14. **“Nếu hàm không ghi state ngoài, nó chắc chắn thuần.”** Chưa đủ: có thể đọc đồng hồ/random hoặc mutable global.
15. **“Exception luôn giống một lần ghi dữ liệu.”** Không: exception là control effect/lỗi; cần định nghĩa mô hình lỗi và totality riêng.
16. **“Tạo object mới luôn không thể quan sát được.”** Không tuyệt đối trong JavaScript vì identity và tài nguyên có thể quan sát.
17. **“Một lần test output đúng chứng minh không có side effect.”** Không: cần xét alias, state ngoài và callback.
18. **“Sửa input sau khi hàm return chứng minh hàm impure.”** Sai: đó là mutation của caller; kết quả cũ có thể vẫn ổn định.
19. **“Cứ copy mảng ngoài là đủ để bảo vệ mọi object lồng.”** Sai: shallow copy không xử lý nested aliases.
20. **“Local mutation làm mất khả năng hợp thành mọi hàm.”** Không khi mutation được đóng gói và không lộ ra ngoài, theo quan hệ giá trị thích hợp.
21. **“Sử dụng `map` hoặc `reduce` tự động bảo đảm purity.”** Sai: callback vẫn có thể gây hiệu ứng.
22. **“Bất biến khiến mọi xử lý song song tự động an toàn.”** Sai: còn safe publication, gộp đúng luật và transaction/I/O.
23. **“Cấm mọi mutation luôn tối ưu tài nguyên.”** Không: có thể tạo nhiều bản sao và tăng áp lực bộ nhớ.
24. **“Functional Programming không thể dùng builder.”** Sai: builder riêng tư là chiến lược hiện thực hợp lý trong nhiều hệ thống.
25. **“Đóng băng object của caller là mutation cục bộ.”** Sai: thay đổi object bên ngoài đã tồn tại là hiệu ứng quan sát được.
26. **“Có thể gọi cache global trong pure method nếu nó chỉ giúp tăng tốc.”** Không tự động; cache global có trạng thái và cần xem liệu kết quả hay các hiệu ứng có phụ thuộc vào nó.
27. **“Bọc I/O trong một hàm tên `compute` khiến nó thuần.”** Sai: tên hàm không thay đổi bản chất hành vi.
28. **“Tính thuần yêu cầu mọi output phải cùng reference.”** Sai: thường suy luận theo giá trị, không theo identity vật lý.
29. **“Một callback đồng bộ không thể rò rỉ builder.”** Sai: callback có thể lưu reference ra ngoài.
30. **“Ownership chỉ liên quan C++/Rust.”** Sai: TypeScript/Java dù không kiểm soát ownership bằng kiểu mạnh vẫn chịu mọi vấn đề aliasing thực tế.

## 21. Bài tập thực hành

**Bài 1 — Biến local.** Phân tích hàm tính tổng bằng `let sum` và vòng `for`. Vì sao phép `sum += value` chưa đủ để gọi hàm là impure?

**Bài 2 — Alias.** Có `function f(xs: number[]) { const ys = xs; ys.push(1); }`. Vì sao `ys` là biến cục bộ nhưng `f` vẫn sửa dữ liệu của caller?

**Bài 3 — Copy-on-write.** Viết hai phiên bản thêm phần tử vào array: một phiên bản sửa input, một phiên bản không sửa. Đề xuất test phân biệt chúng.

**Bài 4 — sort.** Viết `sortedAsc(values: readonly number[]): number[]` bằng `slice().sort(...)`. Kiểm tra kết quả và input sau khi gọi.

**Bài 5 — Shallow copy.** Vì sao `const copy=[...objects]; copy[0].count++` có thể sửa object trong mảng gốc? Sửa phép biến đổi bằng cách tạo object phần tử mới.

**Bài 6 — readonly.** Phân tích `Readonly<{ items: string[] }>` và `Readonly<{ items: readonly string[] }>`. Điều gì khác nhau khi gọi `push`? Điều gì vẫn có thể xảy ra qua alias mutable từ caller?

**Bài 7 — Object.freeze.** Đóng băng `{ nested: { value: 1 } }`. Có thể sửa `nested.value` không? Làm sao hạn chế sửa tầng lồng trong cấu trúc cụ thể?

**Bài 8 — Closure.** Tạo một `makeCounter` dùng `let count` và callback increment. Vì sao callback trả về không thuần? Viết phiên bản `step(state) → state mới`.

**Bài 9 — Callback.** `mapValues(xs, fn)` tạo array riêng rồi gọi `fn`. Nếu `fn` sửa global audit, lời gọi `mapValues` có thuần không?

**Bài 10 — Getter.** Một object có getter `value` tăng biến global mỗi khi đọc. Một hàm chỉ gọi `input.value` có gây hiệu ứng không?

**Bài 11 — Reference identity.** Hai lời gọi `doubleValues([1,2])` trả hai mảng mới cùng nội dung. Phân biệt `===` và kiểm tra giá trị, giải thích mô hình tương đương khi áp dụng quy luật Functor.

**Bài 12 — Error.** Hàm `parsePositive(text)` có thể gặp input sai. Hãy so sánh ném `RangeError` và trả `Result<number, ParseError>` khi muốn tiếp tục hợp thành nhiều phép tính.

**Bài 13 — Thời gian.** Sửa `isExpired(deadline)` gọi `Date.now()` bên trong thành phép tính thuần có tham số thời gian tường minh. Viết test trước, bằng và sau deadline.

**Bài 14 — Hiệu ứng ẩn.** `const result=[...input].sort((a,b)=>{log.push(a);return a-b;})`. Có còn là phép biến đổi thuần không? Vì sao chỉ copy input chưa đủ?

**Bài 15 — Rò rỉ builder.** Viết một ví dụ tạo array mới nhưng lưu nó vào global trước khi thêm phần tử. Xác định thời điểm tham chiếu bị công bố.

**Bài 16 — Báo giá.** Với giỏ BOOK hai món giá 12.000 và PEN một món giá 6.000, giảm 10%, tính expected `Quote`. Nêu ba phép mutation cục bộ trong code ở mục 14.

**Bài 17 — Non-interference.** Lập bộ test ngắn chứng minh `quoteCart` không sửa thứ tự input, số lượng của item, không thay đổi kết quả đã trả khi caller sửa dữ liệu sau đó.

**Bài 18 — Performance.** Vì sao builder local có thể giảm số array trung gian, nhưng không được kết luận luôn nhanh hơn `map/filter/reduce`? Đề xuất cách benchmark công bằng.

**Bài 19 — Concurrency.** Hai request dùng chung snapshot input nhưng mỗi request tạo builder output riêng. Phần nào không cần khóa? Phần nào vẫn cần transaction nếu cả hai quyết định trừ cùng số dư?

**Bài 20 — Thiết kế kiến trúc.** Một hàm tính giá, ghi log và gửi email. Tách nó thành pure function xây `Quote`/`EmailCommand` và imperative shell thực thi I/O. Vì sao đây là ranh giới tốt?

### Gợi ý đáp án

- **Bài 1:** `sum` thuộc lần gọi hiện tại, không có alias ngoài; phép cộng chỉ xây giá trị kết quả.
- **Bài 2:** `ys` và `xs` cùng tham chiếu tới mảng của caller; `push` thay đổi object chung.
- **Bài 3:** In-place dùng `xs.push(x)`; copy-on-write dùng `const next=[...xs]; next.push(x); return next`. Test assert nội dung input không đổi.
- **Bài 4:** `const out=values.slice(); out.sort((a,b)=>a-b); return out;`. Test `[8,3,5]→[3,5,8]` và input vẫn `[8,3,5]`.
- **Bài 5:** `copy[0]` là alias của object gốc; sửa bằng `objects.map(o=>({...o,count:o.count+1}))` nếu các trường liên quan là scalar.
- **Bài 6:** Loại thứ hai cấm `push` qua biến kiểu readonly; cả hai vẫn cần kiểm soát alias mutable ở runtime.
- **Bài 7:** `Object.freeze` shallow nên nested object có thể mutable; sao chép/đóng băng đúng đường lồng hoặc dùng value object bất biến.
- **Bài 8:** Callback ghi `count` được giữ trong closure và trả kết quả khác qua mỗi lần gọi; `step(state)` trả state mới không sửa state cũ.
- **Bài 9:** Không, toàn bộ lời gọi làm thay đổi audit qua callback; hợp đồng mapper thuần là điều kiện.
- **Bài 10:** Có, getter chạy code mỗi khi truy cập; đọc property không mặc định chỉ là đọc dữ liệu thuần.
- **Bài 11:** `===` false cho hai array mới; giá trị có thể bằng nhau theo từng phần tử. Luật Functor thường xét tương đương theo giá trị chứ không identity.
- **Bài 12:** Exception là một cách biểu diễn lỗi nhưng ảnh hưởng control flow; `Result` biến lỗi thành dữ liệu có kiểu cho pipeline thích hợp.
- **Bài 13:** `isExpiredAt(deadline,now) {return now > deadline;}`; test trước/bằng → false, sau → true nếu hợp đồng dùng dấu `>`.
- **Bài 14:** Không thuần vì comparator thêm dữ liệu vào global `log`, dù array đã được copy.
- **Bài 15:** `const out=[]; shared.push(out); out.push(x)`; tham chiếu bị công bố tại `shared.push(out)`.
- **Bài 16:** `gross=30_000`, `discount=3_000`, `net=27_000`; mutation cục bộ: `gross`, `rows.push` và `rows.sort`.
- **Bài 17:** Chụp input trước, gọi `quoteCart`, assert mảng và item không đổi; sau đó caller sửa item, output cũ giữ primitive scalar đã tính.
- **Bài 18:** Có thể tránh tạo nhiều collection trung gian, nhưng runtime/JIT/GC ảnh hưởng; dùng benchmark cùng input, warmup và terminal tiêu thụ output.
- **Bài 19:** Builder riêng từng request không cần khóa để bảo vệ chính builder; cập nhật số dư dùng chung vẫn cần atomic check/transaction/version.
- **Bài 20:** Lõi tạo dữ liệu `Quote` và `EmailCommand` thuần; adapter gọi logger/email/DB, xử lý timeout, retry và idempotency.

## Kết luận

**Thay đổi cục bộ có kiểm soát khác với thay đổi quan sát được ở ranh giới sở hữu và khả năng aliasing, chứ không chỉ ở vị trí khai báo biến.** Một `let` thay đổi trong vòng lặp hay một array builder được tạo mới rồi `push`/`sort` trước khi trả kết quả có thể là chi tiết hiện thực của phép biến đổi thuần. Nhưng nếu cùng thao tác ấy sửa input, global state, object đã rò rỉ hoặc closure được dùng lại, nó sẽ tạo tác dụng phụ mà caller có thể quan sát.

Để thiết kế theo Functional Programming, hãy **xác định rõ dữ liệu đầu vào, kiểm soát quyền sở hữu của vùng mutable, tránh rò rỉ builder, hiểu giới hạn của shallow copy và readonly, và kiểm tra cả output lẫn non-interference**. Khi cần I/O, clock, random hoặc commit, đưa chúng ra ranh giới imperative shell và để lõi quyết định làm việc với giá trị đã xác định.

Cách nhìn này giúp chúng ta không cực đoan cấm mọi phép gán, đồng thời vẫn giữ lợi ích quan trọng của hàm thuần: **kết quả dễ suy luận, phép biến đổi dễ hợp thành, kiểm thử có ý nghĩa và giảm phụ thuộc vào trạng thái chia sẻ**.
