# Biểu diễn sự vắng mặt bằng kiểu tùy chọn thay cho null

Trong chương trình thực tế, không phải phép tính nào cũng luôn trả về một giá trị: tìm người dùng theo mã có thể không thấy, đọc cấu hình có thể chưa có khóa, tìm phần tử trong danh sách có thể không khớp, hay một khách hàng có thể chưa chọn khu vực giao hàng. Cách viết quen thuộc là trả `null` hoặc `undefined`. Tuy nhiên, khi chúng bị trộn lẫn với các giá trị hợp lệ, người gọi rất dễ quên kiểm tra, đưa ra giá trị mặc định sai hoặc làm phát sinh lỗi truy cập thuộc tính khi chương trình chạy.

**Kiểu tùy chọn** (*Option*, còn gọi là *Maybe*) biến “có giá trị hoặc không có giá trị” thành một trường hợp **hiển thị rõ trong kiểu dữ liệu**. Thay vì ngầm hiểu một giá trị đặc biệt là vắng mặt, ta phân biệt hai khả năng: `Some(value)` và `None`. Những phép xử lý như `map`, `flatMap` và `match` giúp xây dựng pipeline mà không phải kiểm tra `null` bằng tay ở mỗi bước.

Bài thuộc chương **Lỗi và giá trị thiếu** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu vì sao biểu diễn sự vắng mặt bằng kiểu tùy chọn giúp suy luận rõ hơn trong lập trình hàm; cách chuyển dữ liệu nullable ở ranh giới hệ thống; cách hợp thành hàm thuần, dùng dữ liệu bất biến và phân biệt “không có giá trị” với **lỗi**, **chưa tải dữ liệu** hay **giá trị rỗng nhưng hợp lệ**.

> **Nguyên tắc:** `None` có nghĩa “không có giá trị” theo hợp đồng của phép tính. Nó **không có nghĩa** “đã xảy ra bất kỳ lỗi nào” và cũng **không nên tự động được thay bằng `0`, `false` hay chuỗi rỗng**.

## 1. Vì sao `null` dễ gây nhầm lẫn?

Giả sử một hàm tìm người dùng theo mã:

~~~ts
type User = Readonly<{
  id: string;
  name: string;
}>;

const users: readonly User[] = [
  { id: "U1", name: "Lan" },
  { id: "U2", name: "Minh" }
];

function findUserOrNull(id: string): User | null {
  return users.find(user => user.id === id) ?? null;
}

const found = findUserOrNull("U9");

// Nếu quên kiểm tra null, việc đọc found.name có thể gây lỗi.
// console.log(found.name);
~~~

Với chế độ `strictNullChecks` được bật, TypeScript sẽ cảnh báo nếu người viết truy cập `found.name` mà chưa thu hẹp kiểu. Nhưng rủi ro chưa biến mất: mã JavaScript không có kiểm tra tĩnh; dữ liệu từ JSON, API hoặc ép kiểu thiếu an toàn có thể lọt qua; một hàm lớn vẫn dễ xử lý `null` thiếu nhất quán.

Một số kiểu sai phổ biến:

~~~ts
const user = findUserOrNull("U9");

// Dùng ! để ép TypeScript tin rằng giá trị chắc chắn tồn tại:
// console.log(user!.name); // Có thể lỗi tại runtime.

// Có thể che giấu việc người dùng không tồn tại:
const displayName = user?.name ?? "Khách";

// displayName là cách xử lý hợp lệ nếu UI thật sự muốn nhãn dự phòng.
// Nhưng nó không thay thế được việc phân biệt "không tìm thấy"
// với lỗi tải dữ liệu hoặc vấn đề phân quyền.
~~~

Điều cần tránh không phải bản thân `null`. JavaScript và TypeScript có nhiều công cụ xử lý giá trị nullable hữu ích. Vấn đề là khi **sự vắng mặt mang ý nghĩa nghiệp vụ nhưng lại không được thiết kế và xử lý như một khả năng rõ ràng**.

## 2. Mô hình Option: hai nhánh có tên và có kiểu

Về mặt khái niệm, ta định nghĩa:

\[
\operatorname{Option}(A)=\operatorname{None}+\operatorname{Some}(A).
\]

Dấu cộng ở đây là **kiểu tổng** (*sum type*): một giá trị thuộc đúng một trong hai trường hợp. Với TypeScript, có thể dùng *discriminated union*:

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}

function none<T>(): Option<T> {
  return { kind: "none" };
}
~~~

Các giá trị minh họa:

~~~ts
const presentCount: Option<number> = some(0);
const absentCount: Option<number> = none<number>();

const presentFlag: Option<boolean> = some(false);
const emptyButPresent: Option<string> = some("");

// some(0), some(false), some("") đều là Có giá trị.
// none<number>() mới biểu diễn Không có số.
~~~

Tại sao điều này quan trọng? Trong phép tính nghiệp vụ, `0` có thể là tiền miễn phí vận chuyển, `false` có thể là một câu trả lời xác nhận và `""` có thể là nội dung hợp lệ trong một số miền. Chúng **không tự đồng nghĩa với không tồn tại**.

### 2.1. Phân nhánh an toàn bằng `kind`

~~~ts
function describeCount(result: Option<number>): string {
  if (result.kind === "none") {
    return "Không tìm thấy số lượng";
  }

  // Ở đây TypeScript biết result có thuộc tính value.
  return "Số lượng: " + String(result.value);
}

console.log(describeCount(some(0)));         // "Số lượng: 0"
console.log(describeCount(none<number>())); // "Không tìm thấy số lượng"
~~~

Không có thao tác `result.value!` để ép giá trị tồn tại. Nhánh `kind` cho phép bộ kiểm tra kiểu hiểu giá trị đang ở trường hợp nào.

### 2.2. Kiểu Option chỉ bảo đảm điều gì?

`Option<T>` giúp giao diện nói rõ kết quả có thể thiếu. Nó **không tự bảo đảm** mọi `T` không chứa `null`: nếu cố ý chọn `T = string | null`, giá trị `some(null)` vẫn có thể biểu diễn được. Trong các API thông thường, nên quy ước rõ **dùng `None` cho trường hợp không tồn tại** và dùng `Some(T)` cho những giá trị hợp lệ của miền.

`Readonly` cũng chỉ hạn chế sửa trường ở cấp kiểm tra kiểu TypeScript, không tự đóng băng đối tượng lồng nhau tại runtime. Tính bất biến và tính thuần còn phụ thuộc cách tạo và quản lý giá trị.

## 3. Chuyển `null` và `undefined` sang Option ở ranh giới

Trong JavaScript, nhiều API có thể trả `undefined`, `null` hoặc giá trị khác. Ta không cần buộc mọi thư viện bên ngoài phải thay đổi. Thay vào đó, **chuyển nullable sang Option khi dữ liệu đi vào phần logic nghiệp vụ**:

~~~ts
function fromNullable<T>(
  input: T | null | undefined
): Option<T> {
  return input === null || input === undefined
    ? none<T>()
    : some(input);
}

const firstUser = fromNullable(users.find(user => user.id === "U1"));
const missingUser = fromNullable(users.find(user => user.id === "U9"));

console.log(firstUser);
// { kind: "some", value: { id: "U1", name: "Lan" } }

console.log(missingUser);
// { kind: "none" }
~~~

`fromNullable` chỉ gộp hai giá trị đặc biệt `null` và `undefined` thành `none`; các giá trị hợp lệ như `0`, `false` hay `""` được giữ nguyên.

~~~ts
console.log(fromNullable(0));        // { kind: "some", value: 0 }
console.log(fromNullable(false));    // { kind: "some", value: false }
console.log(fromNullable(""));       // { kind: "some", value: "" }
console.log(fromNullable(null));     // { kind: "none" }
console.log(fromNullable(undefined));// { kind: "none" }
~~~

Một giới hạn quan trọng: `fromNullable` phù hợp khi **cả null lẫn undefined đều có cùng nghĩa vắng mặt**. Có những API phân biệt rõ “trường không được cung cấp”, “người dùng cố tình đặt null” và “có giá trị”. Khi đó, gộp tất cả thành `None` sẽ làm **mất thông tin**; cần giữ ba trường hợp bằng một kiểu tổng riêng thay vì dùng `fromNullable`.

### 3.1. Tránh đánh đồng `||` với kiểm tra sự vắng mặt

~~~ts
const freeShipping = 0;

console.log(freeShipping || 30_000); // 30000: sai nếu 0 là miễn phí.
console.log(freeShipping ?? 30_000); // 0: giữ giá trị hợp lệ.

const maybeFee: number | undefined = undefined;
console.log(maybeFee ?? 30_000);     // 30000: chỉ thay nullish.
~~~

Toán tử `||` dùng giá trị *falsy* (`0`, `false`, `""`, `null`, `undefined`, `NaN`), còn `??` chỉ thay `null` hoặc `undefined`. Với `Option`, lựa chọn có/không được ghi tường minh bằng `kind`, giảm nguy cơ vô tình dùng kiểm tra truthiness.

## 4. Xử lý Option bằng `map`: biến đổi giá trị khi nó tồn tại

Một trong những phép quan trọng nhất là `map`. Nó nhận `Option<A>` và một hàm thuần `A -> B`, rồi trả `Option<B>`:

\[
\operatorname{map}:(A\to B)\to\operatorname{Option}(A)
\to\operatorname{Option}(B).
\]

~~~ts
function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B
): Option<B> {
  return input.kind === "some"
    ? some(f(input.value))
    : none<B>();
}

const userName = mapOption(firstUser, user => user.name);
const missingUserName = mapOption(
  missingUser,
  user => user.name
);

console.log(userName);        // { kind: "some", value: "Lan" }
console.log(missingUserName); // { kind: "none" }
~~~

Khi `input` là `none`, `f` **không được gọi**. Điều này giúp xây một chuỗi phép biến đổi mà không cần viết `if (value !== null)` nhiều lần.

~~~ts
const displayNameUpper = mapOption(
  mapOption(firstUser, user => user.name),
  name => name.toUpperCase()
);

console.log(displayNameUpper);
// { kind: "some", value: "LAN" }
~~~

Nếu callback đọc đồng hồ, sửa biến toàn cục hay gọi I/O, nó có thể không còn là hàm thuần. `mapOption` giúp tổ chức luồng dữ liệu, nhưng không tự loại bỏ tác dụng phụ của hàm được truyền vào.

## 5. Dùng `flatMap` khi bước tiếp theo cũng có thể thiếu

`map` phù hợp nếu `f: A -> B`. Nhưng nếu bước tiếp theo tự trả `Option<B>`, dùng `map` sẽ tạo `Option<Option<B>>`. Khi các bước **phụ thuộc vào kết quả trước đó**, `flatMap` (hay `bind`/`chain`) là lựa chọn tự nhiên:

\[
\operatorname{flatMap}:
\operatorname{Option}(A)\times(A\to\operatorname{Option}(B))
\to\operatorname{Option}(B).
\]

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.kind === "some"
    ? next(input.value)
    : none<B>();
}
~~~

Ví dụ, một hàm đọc số nguyên dương từ chuỗi:

~~~ts
function parsePositiveInteger(raw: string): Option<number> {
  const text = raw.trim();

  if (!/^[1-9]\d*$/.test(text)) {
    return none<number>();
  }

  const numberValue = Number(text);

  return Number.isSafeInteger(numberValue)
    ? some(numberValue)
    : none<number>();
}

const parsed = flatMapOption(
  some("42"),
  parsePositiveInteger
);

const invalid = flatMapOption(
  some("42x"),
  parsePositiveInteger
);

console.log(parsed);  // { kind: "some", value: 42 }
console.log(invalid); // { kind: "none" }
~~~

Điểm khác nhau so với `mapOption`:

~~~ts
const nested = mapOption(some("42"), parsePositiveInteger);
// Option<Option<number>>

const flattened = flatMapOption(
  some("42"),
  parsePositiveInteger
);
// Option<number>
~~~

`flatMap` không “xóa một lớp dữ liệu” một cách tùy tiện; nó **ghép phép tính và giữ đúng ngữ nghĩa của Option**: nếu không có giá trị ở bất kỳ bước nào, kết quả cuối là `none`.

## 6. Ví dụ thực tế: tra cứu phí giao hàng tùy chọn

Giả sử cần tạo báo giá giao hàng từ mã khách hàng. Một khách hàng có thể chưa chọn khu vực, khu vực có thể không có trong bảng phí, và phí giao hàng hợp lệ có thể bằng `0`.

~~~ts
type Customer = Readonly<{
  id: string;
  name: string;
  preferredZoneId: string | null;
}>;

type ShippingQuote = Readonly<{
  customerName: string;
  zoneId: string;
  feeVnd: number;
}>;

const customers: readonly Customer[] = [
  { id: "C1", name: "Lan", preferredZoneId: "Z-N" },
  { id: "C2", name: "Minh", preferredZoneId: null },
  { id: "C3", name: "An", preferredZoneId: "Z-X" }
];

const fees: Readonly<Record<string, number | undefined>> = {
  "Z-N": 0,
  "Z-S": 30_000
};

function findCustomer(id: string): Option<Customer> {
  return fromNullable(customers.find(customer => customer.id === id));
}

function zoneOf(customer: Customer): Option<string> {
  return fromNullable(customer.preferredZoneId);
}

function findFeeVnd(zoneId: string): Option<number> {
  return fromNullable(fees[zoneId]);
}
~~~

Giờ ghép các bước thành một hàm trả `Option<ShippingQuote>`:

~~~ts
function quoteShipping(id: string): Option<ShippingQuote> {
  return flatMapOption(findCustomer(id), customer =>
    flatMapOption(zoneOf(customer), zoneId =>
      mapOption(findFeeVnd(zoneId), feeVnd => ({
        customerName: customer.name,
        zoneId,
        feeVnd
      }))
    )
  );
}

console.log(quoteShipping("C1"));
// { kind: "some", value: {
//   customerName: "Lan", zoneId: "Z-N", feeVnd: 0
// } }

console.log(quoteShipping("C2")); // { kind: "none" }
console.log(quoteShipping("C3")); // { kind: "none" }
console.log(quoteShipping("C9")); // { kind: "none" }
~~~

Chuỗi xử lý có ba tình huống thiếu độc lập về nguyên nhân:

1. Không tìm thấy khách hàng.
2. Khách hàng chưa có khu vực giao hàng.
3. Khu vực có tên nhưng không có biểu phí.

Tất cả đều được ánh xạ thành `None` nếu **hợp đồng của hàm chỉ quan tâm có thể tạo báo giá hay không**. Riêng `C1` có phí `0`, vẫn trả `Some(quote)`. Đây là điểm mà một phép kiểm tra truthiness có thể làm sai nghiệp vụ.

Các bước có một dòng trách nhiệm rõ ràng. `findCustomer` và `findFeeVnd` đọc dữ liệu mẫu bất biến; `zoneOf` chỉ chuyển trường nullable; `mapOption` cuối xây đối tượng báo giá từ các giá trị đã được xác nhận tồn tại.

### Vì sao không trả `null` tại mọi bước?

Có thể viết cùng thuật toán bằng các điều kiện `if` và trả `null`. Điều đó không tự động sai. Ưu điểm của Option xuất hiện khi **nhiều hàm cần hợp thành**, cần truyền tính “có/không” qua nhiều tầng nhưng không muốn lặp đi lặp lại phép kiểm tra nullable và khi người đọc cần nhận biết rõ ngữ nghĩa này trong chữ ký của API.

## 7. `match` và `getOrElse`: xử lý trường hợp thiếu ở ranh giới

Không nên để `Option` đi qua tất cả tầng ứng dụng vô thời hạn. Tới nơi hiển thị UI, tạo phản hồi HTTP hoặc quyết định hành động, ta thường phải **xử lý dứt điểm hai trường hợp**.

### 7.1. `matchOption`: bắt buộc nêu cả hai nhánh

~~~ts
function matchOption<A, R>(
  input: Option<A>,
  onNone: () => R,
  onSome: (value: A) => R
): R {
  return input.kind === "some"
    ? onSome(input.value)
    : onNone();
}

function renderQuote(id: string): string {
  return matchOption(
    quoteShipping(id),
    () => "Không thể lập báo giá giao hàng",
    quote => quote.customerName + ": " + quote.feeVnd + " VND"
  );
}

console.log(renderQuote("C1")); // "Lan: 0 VND"
console.log(renderQuote("C2")); // "Không thể lập báo giá giao hàng"
~~~

`matchOption` có lợi khi hai trường hợp cần **hai hành vi khác nhau**. Người gọi không thể quên nhánh `None` mà vẫn dùng đúng chữ ký hàm này.

### 7.2. `getOrElse`: lấy giá trị dự phòng có chủ đích

~~~ts
function getOrElse<T>(
  input: Option<T>,
  fallback: () => T
): T {
  return input.kind === "some"
    ? input.value
    : fallback();
}

const quotedFee = mapOption(
  quoteShipping("C1"),
  quote => quote.feeVnd
);

console.log(getOrElse(quotedFee, () => 30_000)); // 0

const noFee = mapOption(
  quoteShipping("C2"),
  quote => quote.feeVnd
);

console.log(getOrElse(noFee, () => 30_000)); // 30000
~~~

Tham số `fallback` là **hàm không đối số** để chỉ chạy khi đầu vào là `None`. Điều này giúp tránh tính toán dự phòng không cần thiết; nếu hàm dự phòng có I/O, nó cũng không bị gọi trong nhánh `Some`. Tuy nhiên, việc chọn `30_000` làm giá dự phòng chỉ đúng nếu nghiệp vụ **thực sự cho phép ước tính phí mặc định**. Không nên dùng `getOrElse` để che giấu tình trạng thiếu biểu phí có thể gây sai lệch tiền thanh toán.

### 7.3. `orElse`: thử một nguồn khác mà vẫn giữ Option

~~~ts
function orElseOption<T>(
  input: Option<T>,
  alternative: () => Option<T>
): Option<T> {
  return input.kind === "some"
    ? input
    : alternative();
}

const preferredFee = findFeeVnd("Z-X");
const fallbackFee = orElseOption(
  preferredFee,
  () => findFeeVnd("Z-S")
);

console.log(fallbackFee); // { kind: "some", value: 30000 }
~~~

Phép `orElseOption` có ích cho các nguồn dữ liệu dự phòng **được phép thay thế** theo hợp đồng. Nếu cần thông báo nguyên nhân vắng mặt, có thể không nên chuyển ngay sang nguồn khác mà bỏ mất thông tin.

## 8. Các thao tác bổ sung: lọc một Option và duyệt danh sách

Một phép `filterOption` giữ giá trị khi tồn tại và thỏa điều kiện; ngược lại trả `None`:

~~~ts
function filterOption<T>(
  input: Option<T>,
  predicate: (value: T) => boolean
): Option<T> {
  if (input.kind === "none") {
    return none<T>();
  }

  return predicate(input.value)
    ? input
    : none<T>();
}

const affordable = filterOption(
  some(25_000),
  fee => fee <= 30_000
);

const tooExpensive = filterOption(
  some(35_000),
  fee => fee <= 30_000
);

console.log(affordable);  // { kind: "some", value: 25000 }
console.log(tooExpensive);// { kind: "none" }
~~~

Trong danh sách, ta thường cần **chuyển một loạt giá trị thành loạt Option**, sau đó chỉ thành công nếu tất cả đều có giá trị. Đây là cách áp dụng ý tưởng `sequence`/`traverse` của Applicative:

~~~ts
function traverseOption<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  const collected: B[] = [];

  for (const item of items) {
    const result = f(item);

    if (result.kind === "none") {
      return none<readonly B[]>();
    }

    collected.push(result.value);
  }

  return some<readonly B[]>(collected);
}

const numbers = traverseOption(
  ["12", "30", "5"],
  parsePositiveInteger
);

const invalidNumbers = traverseOption(
  ["12", "oops", "5"],
  parsePositiveInteger
);

console.log(numbers);
// { kind: "some", value: [12, 30, 5] }

console.log(invalidNumbers); // { kind: "none" }
console.log(traverseOption([], parsePositiveInteger));
// { kind: "some", value: [] }
~~~

`traverseOption` trong ví dụ dùng mảng cục bộ thay đổi được để thu thập kết quả; dữ liệu này chỉ được trả ra sau khi hoàn tất. Điều đó có thể phù hợp với **tính thuần ở ranh giới hàm** khi callback cũng thuần. Nếu đầu vào rỗng, không có phần tử nào thất bại nên kết quả là `Some([])`, không phải `None`.

Cũng lưu ý: traversal này **dừng ngay ở trường hợp `None` đầu tiên**. Nếu cần ghi nhận mọi lỗi phân tích độc lập, phải dùng kiểu như `Validation` có cơ chế tích lũy lỗi, không thể chỉ dựa vào `Option`.

## 9. Phân biệt “không có” với “lỗi” và “chưa tải”

Đây là phần quan trọng nhất khi thiết kế API thực tế. `Option<T>` cho ta hai nhánh: có hoặc vắng mặt. Nhưng ba trạng thái dưới đây thường **không tương đương**:

| Tình huống | Ý nghĩa | Kiểu nên cân nhắc |
| --- | --- | --- |
| Tra thành công nhưng không thấy khách hàng | Vắng mặt là kết quả hợp lệ | `Option<Customer>` |
| Cơ sở dữ liệu không kết nối được | Phép tra cứu thất bại | `Result<Customer, DbError>` hoặc `Result<Option<Customer>, DbError>` |
| Giao diện chưa tải xong | Chưa biết kết quả là gì | Kiểu trạng thái `Loading / Loaded / Failed` |
| Người dùng đặt `0` làm phí | Giá trị có tồn tại, bằng 0 | `Some(0)` |
| Người dùng chưa chọn khu vực | Chưa có lựa chọn | `None` |
| Dữ liệu chứa giá trị không hợp lệ | Vi phạm quy tắc miền | `Result<T, ValidationError>` |

### 9.1. `Result` giữ được nguyên nhân thất bại

~~~ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type DbError = Readonly<{
  code: "timeout" | "disconnected";
  message: string;
}>;

type FindCustomerResponse = Result<Option<Customer>, DbError>;
~~~

Kiểu `Result<Option<Customer>, DbError>` chứa **ba ý nghĩa phân biệt**:

- `ok: true`, `value: Some(Customer)`: truy vấn thành công và tìm thấy.
- `ok: true`, `value: None`: truy vấn thành công nhưng không thấy.
- `ok: false`: có lỗi truy vấn cần được xử lý hoặc báo cáo.

Nếu API chỉ trả `Option<Customer>` rồi biến cả lỗi database thành `None`, hệ thống có thể hiển thị sai “không tìm thấy khách hàng” khi thực tế dịch vụ đang gặp sự cố.

### 9.2. Trạng thái tải dữ liệu cần kiểu riêng

~~~ts
type LoadState<T> =
  | Readonly<{ status: "idle" }>
  | Readonly<{ status: "loading" }>
  | Readonly<{ status: "loaded"; data: T }>
  | Readonly<{ status: "failed"; message: string }>;

function describeCustomerState(
  state: LoadState<Option<Customer>>
): string {
  switch (state.status) {
    case "idle":
      return "Chưa bắt đầu tải";
    case "loading":
      return "Đang tải dữ liệu";
    case "failed":
      return "Không thể tải: " + state.message;
    case "loaded":
      return matchOption(
        state.data,
        () => "Không tìm thấy khách hàng",
        customer => "Xin chào " + customer.name
      );
  }
}
~~~

Kiểu này biểu diễn **vòng đời yêu cầu** bên ngoài, còn `Option` biểu diễn việc có thấy khách hàng trong **kết quả tải thành công** hay không. Chỉ dùng `null` cho cả “đang tải”, “không tìm thấy” và “lỗi” sẽ làm mất ba ngữ nghĩa khác nhau.

## 10. Kiểu tùy chọn và các phương tiện sẵn có trong TypeScript

Dù Option tường minh hữu ích, không phải mọi dự án TypeScript đều cần một thư viện Option riêng. TypeScript đã hỗ trợ **union với `undefined`/`null`**, `?.`, `??` và khả năng thu hẹp kiểu.

~~~ts
function findDisplayName(id: string): string | undefined {
  return users.find(user => user.id === id)?.name;
}

const name = findDisplayName("U9");
const nameForUI = name ?? "Chưa có tên";
~~~

Đây vẫn có thể là thiết kế tốt nếu phạm vi nhỏ, quy ước rõ và không cần hợp thành nhiều phép có ngữ cảnh. Điểm mạnh của `Option` xuất hiện khi:

- Muốn **đặt tên** cho hai trường hợp và buộc nơi tiêu thụ xử lý chúng.
- Có nhiều phép `A -> Option<B>` cần nối với `flatMap`.
- Muốn dùng chung các phép `map`, `filter`, `match`, `traverse` hoặc chiến lược thay thế.
- Muốn giữ hợp đồng kiểu thống nhất giữa nhiều module/ngôn ngữ.

Điểm đánh đổi là thêm đối tượng bao, các hàm phụ trợ và công sức đào tạo API. Với đường xử lý rất nóng về hiệu năng, nên đo chi phí tạo giá trị `Some`/`None` và cân nhắc biểu diễn phù hợp. **Đừng biến mục tiêu tránh `null` thành yêu cầu hình thức phải bọc mọi giá trị trong Option.**

### 10.1. Thuộc tính tùy chọn không hoàn toàn giống Option

Trong TypeScript, `nickname?: string` cho phép thuộc tính vắng mặt; nó không tự định nghĩa một API `Some/None`. Khi đọc thuộc tính, kiểu thường là `string | undefined`, và ta có thể chuyển thành Option nếu muốn xử lý thống nhất:

~~~ts
type AccountDto = Readonly<{
  id: string;
  nickname?: string;
}>;

function nicknameOption(account: AccountDto): Option<string> {
  return fromNullable(account.nickname);
}

console.log(nicknameOption({ id: "A1" })); // { kind: "none" }
console.log(nicknameOption({ id: "A2", nickname: "" }));
// { kind: "some", value: "" }
~~~

Nếu việc **thiếu khóa** và việc **khóa có giá trị undefined** mang ý nghĩa khác nhau ở ranh giới JSON/patch, cần kiểm tra sự hiện diện của thuộc tính và dùng mô hình có nhiều trạng thái hơn. `Option` hai nhánh có thể không đủ cho một số API cập nhật từng phần.

## 11. Luật Functor và Monad làm cho Option dễ hợp thành

`Option` là một ví dụ đơn giản để thấy lợi ích của các **định luật đại số**. Định luật là về hành vi theo giá trị/ý nghĩa, không chỉ tên phương thức.

### 11.1. Luật của `mapOption`

**Đồng nhất:**

\[
\operatorname{mapOption}(x,\mathrm{id})\simeq x.
\]

**Hợp thành:**

\[
\operatorname{mapOption}(\operatorname{mapOption}(x,f),g)
\simeq
\operatorname{mapOption}(x,g\circ f).
\]

Ví dụ:

~~~ts
const id = <T>(x: T): T => x;
const double = (n: number): number => n * 2;
const label = (n: number): string => "Số " + n;

const base: Option<number> = some(12);

const identityMapped = mapOption(base, id);
const mappedTwice = mapOption(
  mapOption(base, double),
  label
);
const mappedComposed = mapOption(
  base,
  n => label(double(n))
);

// So sánh các Option theo kind/value, không theo tham chiếu ===.
console.log(identityMapped); // { kind: "some", value: 12 }
console.log(mappedTwice);     // { kind: "some", value: "Số 24" }
console.log(mappedComposed);  // { kind: "some", value: "Số 24" }
~~~

### 11.2. Ba luật Monad của `flatMapOption`

Với `pure(a) = some(a)`:

1. **Đơn vị trái:** \(\operatorname{flatMap}(\operatorname{some}(a),f)\simeq f(a)\).
2. **Đơn vị phải:** \(\operatorname{flatMap}(ma,\operatorname{some})\simeq ma\).
3. **Kết hợp:** \(\operatorname{flatMap}(\operatorname{flatMap}(ma,f),g)\simeq\operatorname{flatMap}(ma,a\mapsto\operatorname{flatMap}(f(a),g))\).

Những luật này cho phép tổ chức lại cách ghép các bước xử lý thuần mà không làm đổi ngữ nghĩa có/không. Không nên hiểu chúng là quyền **đổi thứ tự** của mọi bước; nếu phép tính sau cần kết quả trước, thứ tự phụ thuộc vẫn quan trọng. Luật cũng không biến callback có tác dụng phụ thành hàm thuần.

Kiểm tra vài ví dụ giúp phát hiện sai cài đặt, nhưng không chứng minh toàn bộ luật với mọi giá trị. Với các ứng dụng phức tạp, có thể dùng *property-based testing* và suy luận từ cách cài đặt.

## 12. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `if (value)` để kiểm tra có giá trị | Nhầm `0`, `false`, `""` thành thiếu | Phân nhánh `kind` hoặc kiểm tra nullish chính xác |
| Dùng `Some(null)` trong khi quy ước null là thiếu | Mô hình hai trạng thái không nhất quán | Chuyển nullable sang Option tại ranh giới |
| Dùng `getOrElse` với mặc định tùy tiện | Che giấu dữ liệu thiếu và sai nghiệp vụ | Chọn mặc định theo hợp đồng, hoặc xử lý `None` riêng |
| Đổi mọi exception thành `None` | Mất thông tin lỗi và khó giám sát | Dùng `Result` cho thất bại có nguyên nhân |
| Dùng `map` với hàm trả `Option` rồi không xử lý | Tạo `Option<Option<T>>` ngoài ý muốn | Dùng `flatMap` khi bước tiếp theo trả Option |
| Dùng `Option` cho trạng thái đang tải | Nhầm chưa biết với không tồn tại | Tách `LoadState` và `Option` |
| Dùng `!.` hoặc ép kiểu để bỏ qua kiểm tra null | Lỗi runtime dù biên dịch thành công | Giữ ràng buộc kiểu và xử lý hai trường hợp |
| Bọc mọi biến cục bộ vào Option | Thêm độ phức tạp không cần thiết | Chỉ dùng nơi sự vắng mặt là phần hợp đồng |

Một trường hợp đặc biệt là **giá trị giả định an toàn**: trong màn hình hiển thị, thay tên trống bằng “Khách” có thể hợp lý; trong tính tiền, thay phí thiếu bằng `0` có thể làm thất thoát doanh thu. Cùng một phép kỹ thuật `getOrElse` có thể đúng hoặc sai tùy ngữ cảnh nghiệp vụ.

## 13. Quy trình thiết kế API xử lý giá trị thiếu

Khi một hàm có thể không tạo ra kết quả, hãy tự hỏi theo thứ tự:

1. **Sự vắng mặt có phải kết quả bình thường không?** Nếu không tìm thấy là hợp lệ, `Option<T>` có thể phù hợp. Nếu có lỗi cần báo nguyên nhân, cân nhắc `Result<T,E>`.
2. **Có bao nhiêu trạng thái thực sự?** Chưa tải, tải thất bại và tải thành công nhưng không tìm thấy không nên bị gộp thành một `None`.
3. **Miền dữ liệu có giá trị hợp lệ nào dễ bị nhầm?** Kiểm tra `0`, `false`, `""`, danh sách rỗng và cả `NaN` nếu dữ liệu số có thể không hợp lệ.
4. **Chuyển đổi ở ranh giới.** Dữ liệu từ thư viện, cơ sở dữ liệu hoặc JSON có thể nullable; dùng `fromNullable` khi cả null/undefined thật sự cùng nghĩa vắng mặt.
5. **Hợp thành bằng phép đúng ý định.** Dùng `map` cho biến đổi `A -> B`, `flatMap` cho bước `A -> Option<B>`, `match` để phân nhánh đầu ra và `traverse` cho danh sách phép tính.
6. **Đặt mặc định tại điểm quyết định nghiệp vụ.** Không mặc định hóa quá sớm và làm mất dấu vết về việc thiếu dữ liệu.
7. **Giữ các bước nghiệp vụ thuần và đầu vào bất biến khi có thể.** Tách I/O khỏi việc xử lý Option; kiểm thử riêng `Some`, `None` và các giá trị biên.

## 14. Bài tập vận dụng

**Bài 1 — ba giá trị không đồng nghĩa.** Với `Some(0)`, `Some(false)`, `Some("")` và `None`, hãy xác định trường hợp nào thực sự là vắng mặt. Vì sao `if (value)` không biểu diễn đúng kết quả?

**Bài 2 — chuyển ở ranh giới.** Viết một hàm `findProduct(id: string): Option<Product>` lấy dữ liệu từ mảng và dùng `Array.find` nhưng không để lộ `undefined` ở kiểu trả về.

**Bài 3 — map hay flatMap?** Cho `getUser(id): Option<User>`, `getManagerId(user): Option<string>` và `formatName(user): string`. Hãy chọn `mapOption` hoặc `flatMapOption` cho từng bước nếu mục tiêu là lấy `Option<string>` chứa mã người quản lý, và một phép khác lấy tên người dùng.

**Bài 4 — không đánh mất số 0.** Bảng phí của khu vực `Z-N` có giá `0`, còn `Z-X` không có phí. Hãy giải thích vì sao `findFeeVnd("Z-N")` phải là `Some(0)` nhưng `findFeeVnd("Z-X")` là `None`.

**Bài 5 — phân loại thiếu và lỗi.** Một dịch vụ tìm khách hàng có thể gặp (a) tìm thấy, (b) không thấy, (c) hết thời gian kết nối. Thiết kế chữ ký kiểu phản ánh cả ba trường hợp và giải thích vì sao `Option<Customer>` đơn lẻ chưa đủ.

**Bài 6 — chi phí mặc định.** Một ứng dụng giao hàng sử dụng `getOrElse(findFeeVnd(zone), () => 0)`. Khi nào lựa chọn này có thể làm sai giá thu? Hãy đề xuất cách xử lý `None` tốt hơn nếu thiếu biểu phí là tình trạng cần báo lỗi.

**Bài 7 — danh sách các số.** Dùng `traverseOption` và `parsePositiveInteger` với `["2","3","4"]`, `["2","x","4"]` và `[]`. Giải thích trường hợp nào trả `Some` và tại sao danh sách rỗng không làm phép duyệt thất bại.

**Bài 8 — suy luận bằng luật.** Với `Option<number>`, kiểm tra bằng ví dụ rằng `mapOption(x, n => n)` tương đương `x`. Khi so sánh hai giá trị `Some` chứa đối tượng khác tham chiếu nhưng cùng nội dung, nên chọn quan hệ bằng nhau nào?

**Gợi ý đối chiếu:** Bài 1: chỉ `None` vắng mặt. Bài 2: `fromNullable(products.find(product => product.id === id))`. Bài 3: `flatMapOption(getUser(id), getManagerId)` và `mapOption(getUser(id), formatName)`. Bài 4: số 0 là phí hợp lệ, còn khóa không tồn tại mới thiếu. Bài 5: `Result<Option<Customer>, DbError>` hoặc kiểu tổng tương đương. Bài 6: xử lý `None` bằng thông báo/loại lỗi, không tự cho miễn phí. Bài 7: lần lượt `Some([2,3,4])`, `None`, `Some([])`. Bài 8: luật đồng nhất; so sánh cấu trúc/giá trị thay vì đòi trùng tham chiếu.

---

**Ghi nhớ:** `Option<T>` biến sự vắng mặt từ một quy ước ngầm của `null` thành một **khả năng có tên, có kiểu và có thể hợp thành**. `Some` giữ mọi giá trị hợp lệ, kể cả `0` và `false`; `None` biểu diễn không có giá trị. Dùng `map` để biến đổi, `flatMap` để nối các bước có thể thiếu, `match` để quyết định đầu ra và `getOrElse` khi mặc định là chính sách có chủ đích. Quan trọng nhất: **đừng gộp vắng mặt, lỗi và chưa tải thành cùng một trạng thái**; hãy chọn kiểu diễn đạt đúng ý nghĩa nghiệp vụ.
