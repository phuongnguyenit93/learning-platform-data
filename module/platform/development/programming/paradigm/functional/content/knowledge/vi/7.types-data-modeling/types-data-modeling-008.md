# So khớp mẫu (pattern matching) và xử lý đủ các trường hợp

## Mục tiêu học tập

Trong một hệ thống thực, một đối tượng thường **không tồn tại ở một trạng thái duy nhất**. Đơn hàng có thể là bản nháp, đã gửi, đã thanh toán, đã hủy hoặc đã hoàn tiền. Một phép tính có thể thành công hoặc thất bại. Một trường dữ liệu có thể chứa giá trị, vắng mặt hoặc sai định dạng. Nếu tất cả được mã hóa bằng một object với nhiều cờ boolean và trường tùy chọn, những tổ hợp **vô nghĩa** rất dễ tồn tại trong bộ nhớ và lan truyền qua ứng dụng.

**So khớp mẫu (pattern matching)** giúp lựa chọn nhánh xử lý dựa vào **hình dạng hoặc biến thể của dữ liệu**, đồng thời trích những giá trị mà nhánh đó được phép sử dụng. Kết hợp với **kiểu tổng (sum type / tagged union)**, ta có thể buộc chương trình xử lý **đủ tất cả các trường hợp** (*exhaustiveness*). Khi thêm một trạng thái mới, compiler có thể chỉ ra các vị trí cần cập nhật, thay vì để một biến thể mới âm thầm lọt vào nhánh `default` quá rộng.

Bài học thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Bạn sẽ vận dụng tư duy **pure function, dữ liệu bất biến, hợp thành, xử lý lỗi như dữ liệu**, suy luận về tác dụng phụ và các đánh đổi khi tích hợp lập trình hàm vào thiết kế. Mục tiêu không phải buộc mọi ngôn ngữ phải có cùng một cú pháp `match`, mà là hiểu **mô hình đại số của dữ liệu và trách nhiệm xử lý từng biến thể**.

Sau bài, bạn có thể:

1. Phân biệt **kiểu tích** (*product type*) và **kiểu tổng** (*sum type*), từ đó mô hình các trạng thái loại trừ nhau.
2. Nhận ra khi nào những trường optional/cờ boolean tạo ra **trạng thái bất hợp lệ có thể biểu diễn**.
3. Dùng **discriminated union** và `switch` của TypeScript để so khớp theo trường phân biệt (`tag` hoặc `kind`).
4. Phân biệt **exhaustive check ở compile time** với **validation ở runtime** đối với dữ liệu `unknown`.
5. Sử dụng `never` và `assertNever` để phát hiện trường hợp chưa xử lý khi mở rộng union.
6. Hiểu ý nghĩa của `default`, `throw`, `return` và các nhánh gộp; tránh dùng fallback che lỗi hợp đồng.
7. So khớp **các mẫu lồng nhau**, chẳng hạn `Result<OrderState, DomainError>`.
8. Thiết kế **state transition thuần**: nhận trạng thái và sự kiện, trả trạng thái mới hoặc lỗi có kiểu.
9. Lập **ma trận trạng thái × sự kiện** để xác định rõ chuyển đổi hợp lệ và không hợp lệ.
10. So sánh lựa chọn **fail-fast**, tích lũy lỗi và thay thế các chuỗi `if/else` bằng mô hình có biến thể rõ.
11. Viết test cho **đầy đủ nhánh, không làm đổi input, invariant** và hồi quy khi thêm variant.
12. Nhận diện giới hạn của mô hình kiểu: JavaScript runtime, ép kiểu `as`, dữ liệu JSON, concurrency, I/O và quy tắc bảo mật.

> **Ngôn ngữ minh họa chính:** TypeScript với cấu hình `strict: true` và JavaScript tương thích ES2020. TypeScript **không có biểu thức `match` nguyên thủy tương đương Rust/Haskell**; trong bài, ta dùng `switch` với **narrowing của discriminated union** để có hiệu quả so khớp theo biến thể. Cuối bài có đối chiếu ngắn với Rust và Java. Ví dụ chạy độc lập ở mục 21 không yêu cầu thư viện ngoài; các kiểm tra trong `main` là bài thực hành, chưa thay thế vòng QA học thuật STEP 6.

## 1. Vì sao kiểm tra đủ trường hợp lại quan trọng?

Xem đoạn mã xử lý trạng thái đơn hàng:

```ts
type Order = {
  id: string;
  submitted: boolean;
  paid: boolean;
  cancelled: boolean;
  refunded: boolean;
  paymentReference?: string;
  refundReference?: string;
};
```

Về lý thuyết, bốn boolean tạo \(2^4=16\) tổ hợp, chưa kể các trường optional. Một số tổ hợp vô nghĩa:

- `paid=true` nhưng `submitted=false`.
- `cancelled=true` và `paid=true` nếu nghiệp vụ không cho hủy sau thanh toán.
- `refunded=true` khi chưa từng thanh toán.
- `paid=true` nhưng không có `paymentReference`.
- `refunded=true` nhưng không có `refundReference`.

Code có thể lặp lại nhiều điều kiện tự vệ:

```ts
if (order.refunded) {
  if (!order.paymentReference || !order.refundReference) {
    throw new Error("Invalid state");
  }
  // ...
}
```

Ta đang trả **chi phí kiểm tra invariant tại nhiều điểm**, vì mô hình cho phép biểu diễn quá nhiều trạng thái không hợp lệ.

### 1.1. Giải pháp không phải thêm nhiều cờ

Thay vì bổ sung `isRefundedSuccessfully` hay `paymentWasAttempted`, hãy hỏi: **Có bao nhiêu trạng thái nghiệp vụ thực sự khác nhau? Mỗi trạng thái cần dữ liệu gì?**

Mô hình tốt khiến nhánh xử lý đọc được từ kiểu:

```text
Draft       → có danh sách dòng hàng
Submitted   → có số tiền và thời điểm gửi
Paid        → có mã thanh toán
Cancelled   → có lý do hủy
Refunded    → có mã hoàn tiền và thông tin thanh toán gốc
```

### 1.2. “Không biểu diễn được trạng thái sai” là mục tiêu, không là phép màu

Type union giúp **loại bỏ nhiều tổ hợp sai ở mức kiểu**. Nhưng compiler không tự chứng minh mã thanh toán đã tồn tại ở provider, thời gian đúng chuẩn hay đơn được cập nhật nguyên tử trong database. Những điều đó vẫn cần **runtime validation, transaction và test**.

## 2. Product type và sum type

Hai công cụ cơ bản của **algebraic data types (ADT)** là kiểu tích và kiểu tổng.

### 2.1. Kiểu tích — có đồng thời các thành phần

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;
```

Một `LineItem` phải có **cả ba** trường `sku`, `unitPriceCents` và `quantity`. Nếu tập giá trị của ba trường có kích thước \(a\), \(b\), \(c\), số cách kết hợp lý thuyết là:

\[
|LineItem| = a \times b \times c
\]

Với các kiểu vô hạn hoặc miền ràng buộc, công thức chỉ giúp **trực giác đại số**, không phải cách đếm thực tế.

### 2.2. Kiểu tổng — chọn một trong nhiều biến thể

```ts
type PaymentState =
  | Readonly<{ tag: "pending" }>
  | Readonly<{ tag: "authorized"; authorizationId: string }>
  | Readonly<{ tag: "declined"; reason: string }>;
```

Một `PaymentState` thuộc **một nhánh** của union. Trường `authorizationId` chỉ được phép dùng khi `tag === "authorized"`. Theo trực giác đại số:

\[
|PaymentState| =
|Pending| + |Authorized| + |Declined|
\]

Công thức chỉ mang tính mô hình vì giá trị string có miền rộng; ý chính là các **lựa chọn loại trừ nhau**, thay vì mọi trường luôn đồng thời tồn tại.

### 2.3. Kết hợp tích trong tổng

```text
PaymentState
  = Pending
  + Authorized(authorizationId)
  + Declined(reason)
```

Đây là cấu trúc dữ liệu rất phổ biến trong FP. Mỗi biến thể có thể chứa nhiều trường (product), còn toàn kiểu là một tập lựa chọn (sum).

### 2.4. Ý nghĩa đối với thiết kế phần mềm

Nếu chỉ có nhánh `Authorized` chứa `authorizationId`, bạn không phải luôn hỏi “nếu trạng thái pending thì authorizationId có undefined không?”. **Kiểu biến thể cho phép compiler thu hẹp trường** khi nhánh đã xác định.

## 3. Discriminated union: gắn nhãn để phân biệt biến thể

TypeScript dùng một trường literal chung làm **discriminant**:

```ts
type LoadState<T> =
  | Readonly<{ tag: "idle" }>
  | Readonly<{ tag: "loading"; startedAt: string }>
  | Readonly<{ tag: "success"; value: T }>
  | Readonly<{ tag: "failure"; error: string }>;
```

Trường `tag` có cùng tên nhưng **literal type khác nhau**. Từ `tag`, TypeScript biết nhánh hiện tại.

```ts
function describeLoad<T>(state: LoadState<T>): string {
  switch (state.tag) {
    case "idle":
      return "Chưa tải";
    case "loading":
      return "Đang tải từ " + state.startedAt;
    case "success":
      return "Có dữ liệu";
    case "failure":
      return "Lỗi: " + state.error;
  }
}
```

Khi compiler đã biết `state.tag === "loading"`, nó cho phép truy cập `startedAt`. Trong nhánh `idle`, truy cập `state.value` bị từ chối ở mức kiểu.

### 3.1. Vì sao chọn `tag` tường minh?

Có thể suy kiểu qua `"value" in state`, nhưng dùng trường `tag` thường:

- Trực tiếp thể hiện trạng thái miền.
- Dễ log/serialize theo hợp đồng.
- Dễ kiểm tra đầy đủ mọi biến thể.
- Dễ phân biệt trường tùy chọn thực sự với dữ liệu chung tên khác nghĩa.
- Hạn chế lỗi khi nhiều biến thể có những thuộc tính trùng tên.

### 3.2. Dùng literal cụ thể, không dùng `tag: string`

```ts
// Quá rộng: compiler không biết đây là biến thể nào.
type BadState = {
  tag: string;
  value?: number;
};
```

Muốn union narrowing có tác dụng, các nhánh phải dùng literal như `tag: "success"`, không chỉ một trường string chung.

### 3.3. Không cần đẩy mọi field vào mọi nhánh

Nếu `error` chỉ có trong `failure`, nó nên nằm **chỉ ở nhánh đó**. Việc khai báo `error?: string` trong tất cả nhánh sẽ tạo lại tình huống “success nhưng chứa error không liên quan”.

## 4. Pattern matching trong TypeScript: `switch` và thu hẹp kiểu

Ta thường gọi việc phân nhánh theo `tag` là **so khớp mẫu trên biến thể**. TypeScript dùng **control-flow analysis** để thu hẹp biến union.

```ts
type RemoteData<T, E> =
  | { tag: "empty" }
  | { tag: "loaded"; data: T }
  | { tag: "failed"; error: E };

function showRemote<T, E>(r: RemoteData<T, E>): string {
  switch (r.tag) {
    case "empty":
      return "Không có dữ liệu";
    case "loaded":
      return "Đã tải";
    case "failed":
      return "Không thể tải";
  }
}
```

### 4.1. Một nhánh có thể dùng dữ liệu riêng

```ts
if (remote.tag === "loaded") {
  // remote.data có kiểu T.
}
```

Nhờ đó, các phép tính trên biến thể không phải ép kiểu liên tục.

### 4.2. Phân biệt `if/else` có đầy đủ với `switch`

Một chuỗi `if/else` **cũng có thể exhaustive** nếu có kiểm tra `never`. `switch` chỉ giúp tổ chức rõ hơn khi số biến thể nhiều. Không nên khẳng định “phải dùng `switch` mới an toàn kiểu”.

### 4.3. Không phải mọi `switch` đã đầy đủ

```ts
function display(state: RemoteData<string, string>): string {
  switch (state.tag) {
    case "loaded":
      return state.data;
    default:
      return "Không có dữ liệu";
  }
}
```

Code trên trộn `empty` và `failed`. Nếu sau này thêm `loading`, nó cũng tự rơi vào `default`. Compiler không bắt buộc báo rằng cách xử lý trạng thái mới đã bị bỏ qua.

**Có đủ nhánh ở thời điểm hiện tại** và **có rào chắn để compiler phát hiện nhánh mới** là hai mức bảo đảm khác nhau.

## 5. Exhaustiveness: đảm bảo không quên nhánh

Một hàm xử lý đầy đủ một union phải định nghĩa kết quả cho **mọi biến thể được khai báo**.

Với:

```ts
type Mode = "view" | "edit" | "preview";
```

Hàm sau xử lý đủ ba biến thể:

```ts
function modeLabel(mode: Mode): string {
  switch (mode) {
    case "view":
      return "Xem";
    case "edit":
      return "Sửa";
    case "preview":
      return "Xem trước";
  }
}
```

Nhưng nếu thêm `"archive"` vào union, TypeScript có thể báo thiếu đường trả về tùy cài đặt compiler (`strictNullChecks`, `noImplicitReturns`, signature) — **không nên chỉ trông cậy vào điều đó** khi lập trình các hàm trả `void`, có fallback hoặc kiểu trả về rộng.

### 5.1. Dùng kiểu `never` để kiểm tra đầy đủ

`never` đại diện cho tập giá trị **không thể xảy ra** trong hệ thống kiểu. Nếu mọi nhánh union đã được loại trừ, biến còn lại có thể được thu hẹp thành `never`.

```ts
function assertNever(value: never): never {
  throw new Error("Unhandled variant: " + String(value));
}

function modeLabelStrict(mode: Mode): string {
  switch (mode) {
    case "view":
      return "Xem";
    case "edit":
      return "Sửa";
    case "preview":
      return "Xem trước";
    default:
      return assertNever(mode);
  }
}
```

Khi thêm `"archive"` nhưng quên xử lý, trong `default` biến `mode` có kiểu `"archive"` thay vì `never`, làm trình kiểm tra TypeScript báo lỗi ở `assertNever(mode)`.

### 5.2. Runtime `throw` không thay thế bảo đảm compiler

`assertNever` có hai tác dụng khác nhau:

1. **Compile-time:** tham số kiểu `never` bắt compiler chứng minh không còn variant chưa xử lý.
2. **Runtime:** nếu dữ liệu sai lọt qua hệ thống kiểu hoặc code JavaScript gọi trực tiếp, nó ném lỗi rõ ràng thay vì im lặng.

Chỉ thêm `throw new Error(...)` ở `default` **không đủ** để bắt lỗi ngay lúc mở rộng union nếu không có kiểm tra `never`.

### 5.3. `never` không có nghĩa dữ liệu ngoài không thể sai

```ts
const value = JSON.parse(raw) as Mode;
```

Ép kiểu `as Mode` **không kiểm tra runtime**. Nếu JSON chứa `"delete-everything"`, chương trình vẫn có thể chạy tới `default`. Do đó boundary phải validate các giá trị `unknown` trước khi chuyển chúng vào core.

## 6. `default` và fallback: khi nào đúng, khi nào nguy hiểm?

Không phải mọi `default` đều là lỗi. Cần phân biệt **tập lựa chọn đóng** và **tập lựa chọn mở**.

### 6.1. Tập đóng

```ts
type OrderStatus = "DRAFT" | "SUBMITTED" | "PAID";
```

Nếu trạng thái mới phải được toàn ứng dụng xử lý, dùng exhaustive `switch` + `assertNever`. Trả mặc định `"DRAFT"` cho mọi status lạ sẽ che lỗi.

### 6.2. Tập mở

Một API có thể trả mã trạng thái từ đối tác, hợp đồng cho phép mã chưa biết:

```ts
type PartnerStatus =
  | { kind: "known"; code: "READY" | "DONE" }
  | { kind: "unknown"; rawCode: string };
```

Lúc này **`unknown` là một biến thể được thiết kế tường minh**. Hàm match vẫn exhaustive trên hai nhánh `known` và `unknown`, thay vì có `default` không biết đang nuốt lỗi nào.

### 6.3. Lỗi mới không nên “hạ cấp” thành thành công

```ts
function toHttpStatus(error: DomainError): number {
  switch (error.code) {
    // ...
    default:
      return 200; // Nguy hiểm: lỗi lạ thành thành công.
  }
}
```

Nếu thêm lỗi miền mà API chưa map, compiler nên yêu cầu cập nhật cách phản hồi; hoặc boundary cần một chính sách fallback **thật sự là lỗi** được document và test.

### 6.4. Ưu tiên nhánh rõ nghĩa

Đối với union nhỏ, không nhất thiết phải có nhiều abstraction. Một `switch` 5–10 nhánh với ý nghĩa rõ ràng thường dễ debug hơn một cơ chế “match engine” tự xây phức tạp.

## 7. Không quên `return`, `break` và fall-through

Trong một `switch` JavaScript, nhánh `case` có thể **rơi xuống nhánh sau** nếu không kết thúc bằng `return`, `throw` hoặc `break`.

```ts
function labelUnsafe(tag: "a" | "b"): string {
  let result = "";

  switch (tag) {
    case "a":
      result = "A";
      // Thiếu break: chạy tiếp case "b".
    case "b":
      result = "B";
  }

  return result;
}
```

`labelUnsafe("a")` trả `"B"` — sai.

### 7.1. Ưu tiên trả về ngay khi đã có kết quả

```ts
function labelSafe(tag: "a" | "b"): string {
  switch (tag) {
    case "a":
      return "A";
    case "b":
      return "B";
    default:
      return assertNever(tag);
  }
}
```

### 7.2. Gộp nhiều trường hợp chỉ khi cùng semantics

```ts
switch (event.type) {
  case "pay":
  case "refund":
    return rejectTransition();
  // ...
}
```

Gộp nhánh như trên có thể hợp lệ **nếu thực sự cùng hành vi**. Nhưng nếu sau này `refund` cần thông báo lỗi khác, việc gộp có thể làm chính sách khó thay đổi. Hãy dùng gộp nhánh có chủ đích, test từng biến thể.

### 7.3. Không dựa vào kiểm tra exhaustiveness để phát hiện mọi fall-through

Trình kiểm tra `never` nhằm phát hiện **variant chưa được loại trừ**, không phải thay thế toàn bộ quy tắc kiểm tra luồng điều khiển. Bật các kiểm tra compiler/linter phù hợp như `noFallthroughCasesInSwitch` và viết test cho semantics nghiệp vụ.

## 8. Chọn discriminant duy nhất, rõ nghĩa và ổn định

Một số tên thường gặp: `tag`, `kind`, `type`, `status`. Không có một tên bắt buộc; quan trọng là **mọi biến thể dùng cùng tên với literal không chồng chéo**.

```ts
type Command =
  | { type: "create"; payload: { name: string } }
  | { type: "delete"; id: string }
  | { type: "rename"; id: string; name: string };
```

### 8.1. Dùng string literal thay vì boolean flag

`type: "rename"` rõ nghĩa hơn `isRename: true`, đặc biệt khi union thêm nhiều loại lệnh.

### 8.2. Literal widening ở TypeScript

```ts
const request = { type: "create", payload: { name: "A" } };
```

Trong nhiều ngữ cảnh, property `request.type` có thể bị suy thành `string` (object có thể sửa), không phải literal `"create"`. Có thể dùng type annotation hoặc `as const` theo nhu cầu:

```ts
const createCommand: Command = {
  type: "create",
  payload: { name: "A" }
};
```

Không lạm dụng `as any` hoặc ép kiểu trực tiếp từ JSON, vì chúng tắt những hàng rào đang cần.

### 8.3. Đừng để hai variant có cùng tag nhưng payload khác nghĩa

Nếu hai nhánh đều có `type: "update"` nhưng một nhánh đòi `price` và nhánh kia đòi `email`, compiler sẽ khó thu hẹp chính xác. Có thể dùng tag khác nhau (`updatePrice`, `updateEmail`) hoặc lồng thêm discriminant hợp lệ.

## 9. Pattern matching lồng nhau: `Result` và trạng thái

Xét một kết quả tải đơn hàng:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type OrderView =
  | Readonly<{ tag: "draft"; itemCount: number }>
  | Readonly<{ tag: "paid"; receiptId: string }>;
```

Đây là **hai tầng lựa chọn**: thành công/lỗi; nếu thành công, một trong hai trạng thái đơn hàng.

```ts
function display(
  outcome: Result<OrderView, string>
): string {
  if (!outcome.ok) {
    return "Lỗi: " + outcome.error;
  }

  const order = outcome.value;

  switch (order.tag) {
    case "draft":
      return "Nháp: " + order.itemCount + " dòng";
    case "paid":
      return "Đã trả: " + order.receiptId;
    default:
      return assertNever(order);
  }
}
```

### 9.1. Số trường hợp lý thuyết

`Result<OrderView,E>` không đơn giản có mọi tổ hợp của các cờ. Nó có **một nhánh lỗi** hoặc **một nhánh thành công chứa đúng một trạng thái**. Mô hình tổng/tích giúp loại bỏ những cặp vô nghĩa như “thất bại nhưng vẫn có `receiptId` bắt buộc”.

### 9.2. Không bắt buộc tạo `if` lồng vô hạn

Nếu xử lý nhiều tầng khó đọc, tách:

```ts
function showOrder(view: OrderView): string {
  switch (view.tag) {
    case "draft":
      return "Nháp";
    case "paid":
      return "Đã thanh toán";
    default:
      return assertNever(view);
  }
}
```

rồi `display` chỉ lo nhánh Result. **Chia trách nhiệm theo kiểu** giúp dễ test và thay đổi.

## 10. Exhaustiveness của lỗi miền

Không chỉ thành công cần xử lý đủ. Với:

```ts
type ValidationError =
  | { code: "MISSING_SKU"; index: number }
  | { code: "INVALID_PRICE"; index: number }
  | { code: "OVERFLOW" };
```

Ta có thể dùng `switch(error.code)`:

```ts
function messageForError(error: ValidationError): string {
  switch (error.code) {
    case "MISSING_SKU":
      return "Thiếu SKU ở dòng " + error.index;
    case "INVALID_PRICE":
      return "Giá sai ở dòng " + error.index;
    case "OVERFLOW":
      return "Tổng vượt miền số";
    default:
      return assertNever(error);
  }
}
```

### 10.1. Khi thêm lỗi mới

Nếu thêm:

```ts
| { code: "INVALID_CURRENCY"; currency: string }
```

thì mọi hàm exhaustively match `ValidationError` sẽ **báo lỗi biên dịch** cho tới khi bạn viết cách xử lý mới. Đó là lợi ích quan trọng của union đóng.

### 10.2. Phân biệt lỗi miền với lỗi hạ tầng

`INVALID_PRICE` là lỗi người dùng/dữ liệu dự kiến. Database timeout, network failure hoặc process termination không nên bị biến thành `INVALID_PRICE` bằng catch-all. Có thể có một **kiểu lỗi application** khác ở lớp ngoài, kết hợp theo quy tắc phản hồi phù hợp.

### 10.3. Không làm mất dữ liệu lỗi

Một error payload như `index` hoặc `field` có thể giúp người dùng sửa dữ liệu. Nhưng dữ liệu nhạy cảm (token, số thẻ, thông tin cá nhân) không nên tự đưa vào log thông qua `JSON.stringify(error)`. Error model và observability vẫn cần chính sách bảo mật.

## 11. Total function, partial function và trường hợp bất hợp lệ

Một hàm **toàn phần (total)** có kết quả theo hợp đồng với mọi đầu vào trong miền mà kiểu/hợp đồng cho phép. Một hàm **bộ phận (partial)** có thể không định nghĩa kết quả cho một số đầu vào.

Ví dụ:

```ts
function first<T>(items: readonly T[]): T {
  return items[0]!;
}
```

Hàm này không thể trả một `T` có ý nghĩa khi `items` rỗng; dấu `!` chỉ im lời cảnh báo, không tạo giá trị.

Một mô hình tốt hơn:

```ts
type Option<T> =
  | Readonly<{ tag: "none" }>
  | Readonly<{ tag: "some"; value: T }>;

function firstOption<T>(items: readonly T[]): Option<T> {
  return items.length === 0
    ? { tag: "none" }
    : { tag: "some", value: items[0] as T };
}
```

### 11.1. Một lưu ý về dấu `as T`

Ví dụ `firstOption` kiểm tra độ dài trước khi truy cập index. Trong TypeScript, với một số cấu hình như `noUncheckedIndexedAccess`, compiler vẫn có thể chưa suy ra index chắc chắn tồn tại. Dấu `as T` ở đây dựa trên **chứng cứ runtime ngay trước đó**, khác với ép JSON bất kỳ thành kiểu miền. Có thể thay bằng helper non-empty tuple nếu API thường xuyên cần điều đó.

### 11.2. Exhaustive không có nghĩa không ném exception

Một `switch` có đầy đủ tag vẫn có thể tính `1/0`, gọi network, dereference nested null hoặc ném lỗi trong callback. **Tính đầy đủ biến thể** chỉ giải quyết một phần của tính đúng.

### 11.3. Dữ liệu bên ngoài cần miền hợp lệ tường minh

Một giá trị `unknown` chưa phải `Option<T>`/`OrderState` hợp lệ. Decode và validate là bước chuyển từ miền input rất rộng sang miền đã kiểm soát; sau đó các hàm total/exhaustive mới có nền tảng đáng tin.

## 12. Mô hình trạng thái đơn hàng bằng kiểu tổng

Ta dùng một bài toán xuyên suốt. Một đơn hàng có năm trạng thái:

```text
Draft(items)
  └── submit ──> Submitted(total, submittedAt)
                  ├── pay ───> Paid(total, paymentRef, paidAt)
                  │             └── refund ──> Refunded(total, paymentRef, refundRef, refundedAt)
                  └── cancel ─> Cancelled(total, reason, cancelledAt)
```

Những trạng thái khác không thể chuyển tùy tiện theo hợp đồng ví dụ.

### 12.1. Kiểu dữ liệu từng biến thể

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type OrderState =
  | Readonly<{
      tag: "draft";
      orderId: string;
      items: readonly LineItem[];
    }>
  | Readonly<{
      tag: "submitted";
      orderId: string;
      totalCents: number;
      submittedAt: string;
    }>
  | Readonly<{
      tag: "paid";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      paidAt: string;
    }>
  | Readonly<{
      tag: "cancelled";
      orderId: string;
      totalCents: number;
      reason: string;
      cancelledAt: string;
    }>
  | Readonly<{
      tag: "refunded";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      refundRef: string;
      refundedAt: string;
    }>;
```

### 12.2. Những invariant được encode

- `draft` có `items`, không có mã thanh toán.
- `submitted` có tổng tiền và thời điểm gửi, chưa có `paymentRef`.
- `paid` phải có `paymentRef` theo kiểu (nhưng có thể là chuỗi rỗng nếu không validate).
- `cancelled` lưu lý do hủy, không tự mang mã hoàn tiền.
- `refunded` chỉ được dựng theo logic chuyển từ `paid`, giữ mã payment và refund.

### 12.3. Kiểu không tự bảo đảm nguồn gốc của variant

Caller có thể tự dựng object `{tag:"refunded",...}` mà không qua nghiệp vụ nếu API công khai constructor/kiểu. Để kiểm soát mạnh hơn, cung cấp **constructor/smart constructor và module boundary**, che cách tạo giá trị khi cần. Trong TypeScript, runtime vẫn cho phép ép kiểu, nên dữ liệu ngoài luôn phải decode.

### 12.4. Hợp đồng minh họa không phải quy tắc chung của mọi cửa hàng

Một sản phẩm có thể cho hủy trước submit, refund từng phần, payment nhiều giai đoạn hoặc chargeback. Khi đó cần mở rộng state machine và test; không mặc định các nhánh bài này là chuẩn thương mại toàn cầu.

## 13. Sự kiện là một union khác

Các lệnh kích hoạt thay đổi trạng thái:

```ts
type OrderEvent =
  | Readonly<{ type: "submit"; at: string }>
  | Readonly<{ type: "pay"; at: string; paymentRef: string }>
  | Readonly<{ type: "cancel"; at: string; reason: string }>
  | Readonly<{ type: "refund"; at: string; refundRef: string }>;
```

Thay vì một event có mọi trường optional, mỗi biến thể có **những tham số riêng phù hợp**.

### 13.1. Một sự kiện không tự là side effect

```ts
const event: OrderEvent = {
  type: "pay",
  at: "2026-12-07T00:00:00Z",
  paymentRef: "PAY-001"
};
```

Đây là **dữ liệu mô tả** một sự kiện đã được phía ngoài ghi nhận, không phải lời gọi charge thẻ tín dụng. Việc **tạo một object event** có thể thuần, còn việc thực sự thanh toán/sending mail là I/O.

### 13.2. Inject thời gian bằng dữ liệu

Thay vì core gọi `Date.now()`, event chứa `at` do lớp ngoài cấp. Điều đó giúp test tái hiện chính xác thời điểm và làm state transition xác định trên cùng input.

### 13.3. Parse thời gian ở boundary

Chỉ đưa event có timestamp hợp lệ (ví dụ ISO UTC đã chuẩn hóa) vào core. Nếu core cần tự kiểm tra an toàn bổ sung, nó có thể gọi một **pure validator** trên string; vẫn không cần đọc thời gian hệ thống.

## 14. Ma trận state × event: định nghĩa tất cả kết quả

Có năm trạng thái và bốn loại event. Ma trận sau ghi rõ từng trường hợp:

| Trạng thái hiện tại | Submit | Pay | Cancel | Refund |
| --- | --- | --- | --- | --- |
| **Draft** | Thành Submitted | Không hợp lệ | Không hợp lệ | Không hợp lệ |
| **Submitted** | Không hợp lệ | Thành Paid | Thành Cancelled | Không hợp lệ |
| **Paid** | Không hợp lệ | Không hợp lệ | Không hợp lệ | Thành Refunded |
| **Cancelled** | Không hợp lệ | Không hợp lệ | Không hợp lệ | Không hợp lệ |
| **Refunded** | Không hợp lệ | Không hợp lệ | Không hợp lệ | Không hợp lệ |

### 14.1. “Không hợp lệ” là kết quả có kiểu

Không nhất thiết phải throw exception mỗi lần nhận event sai thứ tự. Core có thể trả:

```ts
type DomainError =
  | Readonly<{
      code: "INVALID_TRANSITION";
      state: OrderState["tag"];
      event: OrderEvent["type"];
    }>
  | Readonly<{ code: "INVALID_LINE"; index: number }>
  | Readonly<{ code: "EMPTY_ORDER" }>
  | Readonly<{ code: "OVERFLOW" }>
  | Readonly<{ code: "MISSING_REFERENCE"; field: string }>
  | Readonly<{ code: "INVALID_TIMESTAMP" }>
  | Readonly<{ code: "INVALID_ORDER_ID" }>;
```

Lỗi `INVALID_TRANSITION` ghi **state và event** để test và shell biết tại sao một lệnh bị từ chối.

### 14.2. Ma trận là oracle của test

Trước khi code, hãy viết kiểm thử cho:

- Ba chuyển đổi hợp lệ theo nhánh công việc chính: submit, pay, refund.
- Nhánh submit rồi cancel.
- **Mọi ô không hợp lệ** trong ma trận.
- Không làm đổi state cũ khi chuyển thành công.
- Không làm đổi state cũ khi bị từ chối.

### 14.3. Khi thêm trạng thái

Nếu thêm `partiallyRefunded`, ma trận phải mở thêm **một hàng** và các use case liên quan. Exhaustive switch sẽ làm compiler nhắc cập nhật những nơi match `OrderState`, nhưng vẫn cần người thiết kế **xác nhận luật mới đúng nghiệp vụ**.

## 15. Transition function: nhận giá trị, trả giá trị mới

Một chữ ký tập trung vào mô hình:

```ts
function evolve(
  state: OrderState,
  event: OrderEvent
): Result<OrderState, DomainError> {
  // Pure decision only.
}
```

Input là **snapshot** và **sự kiện đã chuẩn hóa**; output là trạng thái tiếp theo hoặc lỗi miền.

### 15.1. Không có I/O trong `evolve`

Không đưa vào:

```text
database.save(...)
mail.send(...)
paymentProvider.charge(...)
Date.now()
Math.random()
log.info(...)
```

Những thứ đó nằm ở **imperative shell**. Core có thể trả một lệnh dữ liệu/outbox event cho shell nếu nghiệp vụ cần, nhưng **không thực thi hiệu ứng**.

### 15.2. Match hai chiều phải có chiến lược đầy đủ

Một cách viết dễ kiểm tra:

```ts
switch (state.tag) {
  case "draft":
    switch (event.type) {
      case "submit":
        // transition hợp lệ
      case "pay":
      case "cancel":
      case "refund":
        // lỗi INVALID_TRANSITION
      default:
        return assertNever(event);
    }
  // các state khác...
  default:
    return assertNever(state);
}
```

Nếu chỉ có `default: return INVALID_TRANSITION` ở mỗi cấp mà **không có `assertNever`**, khi thêm event mới compiler có thể không yêu cầu cập nhật ma trận.

### 15.3. Có cần liệt kê 20 trường hợp không?

Không nhất thiết viết 20 thân xử lý dài. Có thể **gộp các loại event không hợp lệ** khi chúng có chung semantics. Điều quan trọng là **liệt kê tag của chúng tường minh**, giữ nhánh `default` để compiler chứng minh union đã xét đủ.

### 15.4. Chi phí của exhaustive code

Khi số trạng thái × số event rất lớn, nested switch có thể trở nên cồng kềnh. Có thể phân theo bounded context, loại event được nhận theo trạng thái, hoặc dùng **transition table** với types/validator rõ. Nhưng table động thường giảm khả năng compiler chứng minh từng cell; chọn kiến trúc dựa trên **tính rõ ràng và yêu cầu bảo trì**, không chỉ số dòng.

## 16. Chuyển trạng thái không hợp lệ và xử lý lỗi đúng tầng

Ví dụ request “refund” đến khi đơn còn `draft`:

```ts
{
  ok: false,
  error: {
    code: "INVALID_TRANSITION",
    state: "draft",
    event: "refund"
  }
}
```

Đây là **lỗi nghiệp vụ dự kiến** của state machine, có thể trả thông điệp phù hợp cho người gọi.

### 16.1. Không nhầm với sự kiện lặp từ hạ tầng

Nếu payment gateway gửi lại một webhook `pay` đã được xử lý, state hiện tại là `paid` và `evolve` có thể trả `INVALID_TRANSITION`. Nhưng đây **không tự giải quyết idempotency** ở hệ thống thực. Shell nên kiểm tra **event ID / transaction ID đã xử lý**, version và hợp đồng replay trước khi quyết định có gọi core lại hay trả biên nhận cũ.

### 16.2. Không coi catch-all là giải pháp

```ts
try {
  // handle all transitions
} catch {
  return { ok: false, error: { code: "INVALID_TRANSITION" } };
}
```

Cách đó có thể nuốt bug, lỗi database, lỗi lập trình và gắn nhầm nhãn “event không hợp lệ”. Hãy biểu diễn **nhánh lỗi dự kiến** bằng Result, để lỗi infrastructure/programmer được xử lý đúng tầng.

### 16.3. Lỗi cuối cùng vẫn cần mapping

`DomainError` có thể được map thành HTTP 400/409 hoặc message UI tùy ngữ cảnh. Việc mapping cũng nên match exhaustive theo `error.code`, tránh mã lỗi mới bị trả 200 hoặc thông báo thành công.

## 17. Pattern matching và dữ liệu bất biến

Ta thường kết hợp union với `Readonly`:

```ts
type Draft = Readonly<{
  tag: "draft";
  orderId: string;
  items: readonly LineItem[];
}>;
```

Khi transition thành công, core tạo **object mới**:

```ts
const next: OrderState = {
  tag: "submitted",
  orderId: old.orderId,
  totalCents: 30_000,
  submittedAt: event.at
};
```

Không cần xóa `old.items` hoặc gán `old.tag = "submitted"`.

### 17.1. Readonly là ràng buộc ở compile time

TypeScript `Readonly` không ngăn JavaScript khác sửa object runtime qua alias hoặc cast. Nếu hệ thống cần runtime invariants mạnh, có thể dùng `Object.freeze` cho những object phù hợp, defensive copy khi nhận collection, hoặc value objects của ngôn ngữ/thư viện có bảo đảm khác.

### 17.2. Snapshot phải không chia sẻ object mutable ngoài ý muốn

`readonly LineItem[]` không deep-freeze bản thân array và từng phần tử. Nếu một caller còn giữ `LineItem` mutable và đổi quantity, trạng thái `draft` có thể thay đổi “xuyên thời gian” nếu chỉ copy array nhưng không copy phần tử.

Trong demo, smart constructor sẽ **copy từng dòng hàng rồi freeze** các object để dạy rõ ranh giới ownership. Điều này không biến mọi JavaScript object thành bất biến sâu tổng quát, nhưng đủ cho `LineItem` chỉ chứa các trường primitive.

### 17.3. Hợp đồng bằng nhau theo giá trị

Hai lần gọi `evolve` với cùng giá trị input có thể trả **hai object mới**, nghĩa là `===` false, nhưng trạng thái có thể **tương đương về nội dung**. Suy luận pure function thường xét **value equivalence**, không yêu cầu cùng reference identity.

## 18. Validation tại boundary: JSON `unknown` chưa phải union hợp lệ

Mã TypeScript được biên dịch thành JavaScript và type annotation biến mất. Một payload JSON có thể mang:

```json
{"type":"pay","at":"yesterday","paymentRef":null}
```

Nếu ép trực tiếp:

```ts
const event = JSON.parse(raw) as OrderEvent;
```

compiler **không xác nhận** chuỗi thời gian hợp lệ, cũng không xác nhận `paymentRef` là string.

### 18.1. Decode thành Result

```ts
function decodeEvent(
  input: unknown
): Result<OrderEvent, DecodeError> {
  // Kiểm tra object, discriminant, timestamp,
  // rồi các field riêng của từng variant.
}
```

Một decoder rõ ràng giúp biến **input không tin cậy** thành **dữ liệu có hợp đồng** mà core sử dụng.

### 18.2. Có thể giới hạn tập biến thể của input

Trong decoder, `type` ban đầu là `unknown` hoặc `string`. `switch(type)` cần **fallback xử lý sự kiện lạ ở runtime**, vì nguồn là tập mở chưa tin cậy; không dùng `assertNever(type)` ở đó. Sau khi decoder trả `OrderEvent`, core mới được lợi từ exhaustive match trên **tập đóng**.

### 18.3. Thời gian phải nhất quán

Bài dùng mốc UTC có dạng:

```text
2026-12-07T00:00:00Z
```

Để tránh so nhầm thời điểm, decoder giới hạn định dạng canonical đến giây. Không xem chuỗi `2026-02-30T00:00:00Z` là hợp lệ chỉ vì khớp regex; cần kiểm tra ngày thực sự tồn tại. Demo sẽ kết hợp regex với round-trip UTC.

### 18.4. Decode có thể mang nhiều lỗi hoặc dừng sớm

Đối với một webhook, có thể chỉ cần từ chối ở lỗi đầu tiên; đối với import CSV, có thể muốn tích lũy mọi lỗi. **Exhaustive pattern matching** xử lý biến thể kết quả, còn **chiến lược tích lũy lỗi** là quyết định độc lập.

## 19. Các kỹ thuật kiểm tra exhaustiveness khác

### 19.1. Exhaustive mapping với `satisfies`

Khi mỗi biến thể chỉ cần ánh xạ tới một label cố định:

```ts
type Tab = "overview" | "billing" | "security";

const labels = {
  overview: "Tổng quan",
  billing: "Thanh toán",
  security: "Bảo mật"
} satisfies Record<Tab, string>;
```

Nếu thêm `"notifications"` vào `Tab` mà quên key tương ứng, TypeScript có thể báo lỗi. `satisfies` được hỗ trợ từ TypeScript 4.9; cần kiểm tra compiler version của dự án.

### 19.2. Record table không thay thế mọi state transition

Một bảng `Record<EventType, Handler>` đơn giản có thể xử lý sự kiện chung, nhưng **không tự kiểm tra ma trận state × event**, nhất là khi payload mỗi event khác nhau. Muốn table typed mạnh hơn cần mapped types/conditional types và test tương ứng.

### 19.3. Exhaustive `if/else`

```ts
function boolLabel(value: true | false): string {
  if (value === true) return "Đúng";
  if (value === false) return "Sai";

  return assertNever(value);
}
```

Có thể dùng cấu trúc nào rõ nhất. Bài học không phải “chỉ `switch` mới đúng”, mà là **cần để kiểu còn lại thành `never`**.

### 19.4. `noImplicitReturns`, `strictNullChecks`, `noFallthroughCasesInSwitch`

Các tùy chọn này giúp tăng chất lượng kiểm tra nhưng có phạm vi khác nhau. `noImplicitReturns` phát hiện đường không trả về; `strictNullChecks` làm `null`/`undefined` rõ; `noFallthroughCasesInSwitch` cảnh báo nhánh rơi qua không mong muốn. **Chúng bổ trợ nhưng không thay thế thiết kế union đúng**.

### 19.5. Chú ý type assertions và `any`

`any` có thể vô hiệu hóa kiểm tra. Nếu một branch còn là `any`, việc truyền vào `assertNever` có thể không còn cung cấp bảo đảm như mong đợi. Hãy giữ dữ liệu ngoài ở `unknown` cho đến khi decode, và tránh dùng `as never` để “làm compiler im lặng”.

## 20. Kiểm thử: bao phủ biến thể, chuyển trạng thái và invariant

Một bộ test tốt không chỉ thực hiện một trường hợp happy path. Với ma trận 5 trạng thái × 4 sự kiện:

- Kiểm tra **20 ô** trong ma trận, đặc biệt 4 ô hợp lệ.
- Kiểm tra tiền điều kiện cho mỗi event: mã payment/refund không rỗng, timestamp hợp lệ, dòng hàng đúng miền số.
- Kiểm tra **old state không đổi** sau transition hợp lệ và không hợp lệ.
- Kiểm tra tính xác định: cùng state/event → cùng kết quả giá trị.
- Kiểm tra **sum of line totals** bằng expected tính tay, không phụ thuộc implementation.
- Kiểm tra thứ tự các lỗi theo hợp đồng (ví dụ event sai timestamp được từ chối trước khi kiểm tra transition).
- Kiểm tra decoder với `unknown`, thiếu field, sai tag, ngày không tồn tại và field sai kiểu.
- Kiểm tra mọi hàm render/mapping lỗi không bỏ quên variant.
- Kiểm tra khi thêm variant mới bằng TypeScript compile-time, không chỉ runtime unit tests.

### 20.1. Bảng test biên

| Input | Expected |
| --- | --- |
| Draft với BOOK 2×12.000 và PEN 1×6.000 | Submit thành tổng 30.000 cent |
| Draft rỗng | `EMPTY_ORDER` |
| Quantity = 0 | `INVALID_LINE` |
| Giá âm | `INVALID_LINE` |
| `Number.MAX_SAFE_INTEGER × 2` | `OVERFLOW` nếu giá/số lượng đầu vào được chấp nhận ở mức riêng |
| Pay ở Draft | `INVALID_TRANSITION` |
| Refund ở Submitted | `INVALID_TRANSITION` |
| Pay với `paymentRef=""` ở Submitted | `MISSING_REFERENCE` |
| Timestamp `2026-02-30T...Z` | `INVALID_TIMESTAMP` |
| Cancel ở Submitted với lý do hợp lệ | Thành Cancelled |
| Refund ở Paid với ref hợp lệ | Thành Refunded |
| Refund ở Refunded | `INVALID_TRANSITION` |

### 20.2. Property của state transition

Với một `Success(next)`:

- `next.orderId === state.orderId`.
- Những trường payload bắt buộc của `next.tag` tồn tại.
- Old state vẫn bằng snapshot ban đầu.
- Không tạo ra transition bị ma trận cấm.

Với `Failure(error)`:

- Không có state mới để commit.
- State cũ vẫn nguyên.
- Error code và payload phản ánh đúng nhánh đã gặp.

### 20.3. Compile-time test khác runtime test

Để kiểm tra exhaustiveness, có thể **thêm tạm một variant trong nhánh thử nghiệm** và xác nhận compiler báo thiếu `assertNever` đúng vị trí. Nhưng **không cần để variant giả đó trong mã production**. Kiểm thử runtime vẫn cần để phát hiện lỗi điều kiện và dữ liệu biên.

### 20.4. Mutation testing

Các mutation có chủ đích:

- Đổi `pay` ở `draft` từ lỗi sang thành công.
- Bỏ kiểm tra `paymentRef.trim()`.
- Thay `Math`/safe-integer validation bằng phép nhân im lặng.
- Bỏ một nhánh `cancelled`.
- Chuyển `default: assertNever(...)` thành `default: return ...`.
- Dùng `state.tag` của biến ngoài thay vì biến truyền vào.

Các test nên phát hiện **hành vi sai**; kiểm tra compile-time nên phát hiện **mẫu chưa được xét khi mở rộng union**.

## 21. Chương trình TypeScript hoàn chỉnh: state machine exhaustiveness

Lưu mã sau vào `PatternMatchingExhaustiveDemo.ts`. Chương trình sử dụng **các giá trị bất biến, sự kiện có kiểu, `Result`, các `switch` exhaustive và decoder runtime**. Nó tự kiểm tra các transition hợp lệ/không hợp lệ, snapshot đầu vào và dữ liệu lỗi. Không gọi database, payment provider hay mail service.

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type OrderState =
  | Readonly<{
      tag: "draft";
      orderId: string;
      items: readonly LineItem[];
    }>
  | Readonly<{
      tag: "submitted";
      orderId: string;
      totalCents: number;
      submittedAt: string;
    }>
  | Readonly<{
      tag: "paid";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      paidAt: string;
    }>
  | Readonly<{
      tag: "cancelled";
      orderId: string;
      totalCents: number;
      reason: string;
      cancelledAt: string;
    }>
  | Readonly<{
      tag: "refunded";
      orderId: string;
      totalCents: number;
      paymentRef: string;
      refundRef: string;
      refundedAt: string;
    }>;

type OrderEvent =
  | Readonly<{ type: "submit"; at: string }>
  | Readonly<{
      type: "pay";
      at: string;
      paymentRef: string;
    }>
  | Readonly<{
      type: "cancel";
      at: string;
      reason: string;
    }>
  | Readonly<{
      type: "refund";
      at: string;
      refundRef: string;
    }>;

type DomainError =
  | Readonly<{ code: "INVALID_ORDER_ID" }>
  | Readonly<{ code: "EMPTY_ORDER" }>
  | Readonly<{ code: "INVALID_LINE"; index: number }>
  | Readonly<{ code: "OVERFLOW" }>
  | Readonly<{ code: "INVALID_TIMESTAMP" }>
  | Readonly<{
      code: "MISSING_REFERENCE";
      field: "paymentRef" | "refundRef" | "reason";
    }>
  | Readonly<{
      code: "INVALID_TRANSITION";
      state: OrderState["tag"];
      event: OrderEvent["type"];
    }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function succeed<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function fail<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function assertNever(value: never): never {
  throw new Error("Unreachable variant: " + String(value));
}

function invalidTransition(
  state: OrderState["tag"],
  event: OrderEvent["type"]
): Result<never, DomainError> {
  return fail<DomainError>({
    code: "INVALID_TRANSITION",
    state,
    event
  });
}

// Kiểm tra mốc UTC chính xác đến giây; không đọc giờ hiện tại.
function isCanonicalUtcTime(value: unknown): value is string {
  if (
    typeof value !== "string"
    || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)
  ) {
    return false;
  }

  const millis = Date.parse(value);

  if (!Number.isFinite(millis)) {
    return false;
  }

  // Round-trip phát hiện những ngày bị Date.parse normalize.
  try {
    return new Date(millis).toISOString()
      === value.replace("Z", ".000Z");
  } catch {
    return false;
  }
}

// Kiểm tra invariant từng dòng trước khi cộng tổng.
function isValidLine(line: LineItem): boolean {
  return line.sku.trim() !== ""
    && Number.isSafeInteger(line.unitPriceCents)
    && line.unitPriceCents >= 0
    && Number.isSafeInteger(line.quantity)
    && line.quantity > 0;
}

// Hàm thuần: tổng tiền bằng cent với Number safe-integer.
function totalOf(
  items: readonly LineItem[]
): Result<number, DomainError> {
  if (items.length === 0) {
    return fail<DomainError>({ code: "EMPTY_ORDER" });
  }

  let total = 0;

  for (let index = 0; index < items.length; index++) {
    const line = items[index];

    // Trong chương trình này, LineItem đã có đúng shape.
    if (!isValidLine(line)) {
      return fail<DomainError>({
        code: "INVALID_LINE",
        index
      });
    }

    const lineTotal =
      line.unitPriceCents * line.quantity;

    if (
      !Number.isSafeInteger(lineTotal)
      || !Number.isSafeInteger(total + lineTotal)
    ) {
      return fail<DomainError>({ code: "OVERFLOW" });
    }

    total += lineTotal;
  }

  return succeed(total);
}

// Smart constructor: snapshot cả array lẫn từng item.
function makeDraft(
  orderId: string,
  items: readonly LineItem[]
): Result<OrderState, DomainError> {
  if (orderId.trim() === "") {
    return fail<DomainError>({ code: "INVALID_ORDER_ID" });
  }

  if (items.length === 0) {
    return fail<DomainError>({ code: "EMPTY_ORDER" });
  }

  // Draft chỉ cần từng dòng hợp lệ; overflow của tổng
  // được phát hiện khi Submit tính tổng toàn đơn.
  for (let index = 0; index < items.length; index++) {
    if (!isValidLine(items[index])) {
      return fail<DomainError>({
        code: "INVALID_LINE",
        index
      });
    }
  }

  const snapshot: readonly LineItem[] = Object.freeze(
    items.map(item => Object.freeze({ ...item }))
  );

  return succeed<OrderState>(
    Object.freeze({
      tag: "draft",
      orderId,
      items: snapshot
    })
  );
}

// Pure state transition: mọi state và event đều được xét.
function evolve(
  state: OrderState,
  event: OrderEvent
): Result<OrderState, DomainError> {
  if (!isCanonicalUtcTime(event.at)) {
    return fail<DomainError>({
      code: "INVALID_TIMESTAMP"
    });
  }

  switch (state.tag) {
    case "draft":
      switch (event.type) {
        case "submit": {
          const total = totalOf(state.items);

          if (!total.ok) {
            return total;
          }

          return succeed<OrderState>({
            tag: "submitted",
            orderId: state.orderId,
            totalCents: total.value,
            submittedAt: event.at
          });
        }

        case "pay":
        case "cancel":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "submitted":
      switch (event.type) {
        case "pay":
          if (event.paymentRef.trim() === "") {
            return fail<DomainError>({
              code: "MISSING_REFERENCE",
              field: "paymentRef"
            });
          }

          return succeed<OrderState>({
            tag: "paid",
            orderId: state.orderId,
            totalCents: state.totalCents,
            paymentRef: event.paymentRef,
            paidAt: event.at
          });

        case "cancel":
          if (event.reason.trim() === "") {
            return fail<DomainError>({
              code: "MISSING_REFERENCE",
              field: "reason"
            });
          }

          return succeed<OrderState>({
            tag: "cancelled",
            orderId: state.orderId,
            totalCents: state.totalCents,
            reason: event.reason,
            cancelledAt: event.at
          });

        case "submit":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "paid":
      switch (event.type) {
        case "refund":
          if (event.refundRef.trim() === "") {
            return fail<DomainError>({
              code: "MISSING_REFERENCE",
              field: "refundRef"
            });
          }

          return succeed<OrderState>({
            tag: "refunded",
            orderId: state.orderId,
            totalCents: state.totalCents,
            paymentRef: state.paymentRef,
            refundRef: event.refundRef,
            refundedAt: event.at
          });

        case "submit":
        case "pay":
        case "cancel":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "cancelled":
      switch (event.type) {
        case "submit":
        case "pay":
        case "cancel":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    case "refunded":
      switch (event.type) {
        case "submit":
        case "pay":
        case "cancel":
        case "refund":
          return invalidTransition(state.tag, event.type);

        default:
          return assertNever(event);
      }

    default:
      return assertNever(state);
  }
}

// Pattern matching trên union thứ hai.
function describeState(state: OrderState): string {
  switch (state.tag) {
    case "draft":
      return "Nháp: " + state.items.length + " dòng";

    case "submitted":
      return "Đã gửi: " + state.totalCents + " cent";

    case "paid":
      return "Đã trả: " + state.paymentRef;

    case "cancelled":
      return "Đã hủy: " + state.reason;

    case "refunded":
      return "Đã hoàn: " + state.refundRef;

    default:
      return assertNever(state);
  }
}

// Kênh lỗi cũng được xử lý exhaustive.
function describeError(error: DomainError): string {
  switch (error.code) {
    case "INVALID_ORDER_ID":
      return "Mã đơn không hợp lệ";

    case "EMPTY_ORDER":
      return "Đơn chưa có dòng hàng";

    case "INVALID_LINE":
      return "Dòng không hợp lệ: " + error.index;

    case "OVERFLOW":
      return "Tổng tiền vượt miền số an toàn";

    case "INVALID_TIMESTAMP":
      return "Thời gian không hợp lệ";

    case "MISSING_REFERENCE":
      return "Thiếu dữ liệu: " + error.field;

    case "INVALID_TRANSITION":
      return "Không thể " + error.event
        + " khi đơn ở trạng thái " + error.state;

    default:
      return assertNever(error);
  }
}

type DecodeError = Readonly<{
  code:
    | "NOT_OBJECT"
    | "UNKNOWN_EVENT"
    | "INVALID_TIME"
    | "INVALID_FIELD";
}>;

function decodeFailure(
  code: DecodeError["code"]
): Result<never, DecodeError> {
  return fail<DecodeError>({ code });
}

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

// Runtime boundary: unknown -> Result<OrderEvent, DecodeError>.
function decodeEvent(
  input: unknown
): Result<OrderEvent, DecodeError> {
  if (!isRecord(input)) {
    return decodeFailure("NOT_OBJECT");
  }

  const type = input.type;
  const at = input.at;

  if (!isCanonicalUtcTime(at)) {
    return decodeFailure("INVALID_TIME");
  }

  switch (type) {
    case "submit":
      return succeed<OrderEvent>({
        type: "submit",
        at
      });

    case "pay":
      if (
        typeof input.paymentRef !== "string"
        || input.paymentRef.trim() === ""
      ) {
        return decodeFailure("INVALID_FIELD");
      }

      return succeed<OrderEvent>({
        type: "pay",
        at,
        paymentRef: input.paymentRef
      });

    case "cancel":
      if (
        typeof input.reason !== "string"
        || input.reason.trim() === ""
      ) {
        return decodeFailure("INVALID_FIELD");
      }

      return succeed<OrderEvent>({
        type: "cancel",
        at,
        reason: input.reason
      });

    case "refund":
      if (
        typeof input.refundRef !== "string"
        || input.refundRef.trim() === ""
      ) {
        return decodeFailure("INVALID_FIELD");
      }

      return succeed<OrderEvent>({
        type: "refund",
        at,
        refundRef: input.refundRef
      });

    default:
      // Đây là boundary của giá trị unknown,
      // không dùng assertNever cho một string lạ.
      return decodeFailure("UNKNOWN_EVENT");
  }
}

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) throw new Error(message);
}

function expectOk<T, E>(result: Result<T, E>): T {
  if (!result.ok) {
    throw new Error(
      "Expected success: " + JSON.stringify(result.error)
    );
  }

  return result.value;
}

function expectDomainError(
  result: Result<OrderState, DomainError>,
  expected: DomainError["code"]
): void {
  check(!result.ok, "Expected domain error");
  check(result.error.code === expected,
    "Wrong error: " + describeError(result.error));
}

// Những kiểm tra minh họa chạy hoàn toàn trong bộ nhớ.
function runDemo(): void {
  const mutableItems: LineItem[] = [
    { sku: "BOOK", unitPriceCents: 12_000, quantity: 2 },
    { sku: "PEN", unitPriceCents: 6_000, quantity: 1 }
  ];

  const draft = expectOk(
    makeDraft("ORD-001", mutableItems)
  );

  check(draft.tag === "draft", "Must begin as draft");

  // Ranh giới sở hữu: sửa nguồn không làm đổi draft.
  mutableItems[0] = {
    sku: "BOOK",
    unitPriceCents: 1,
    quantity: 99
  };

  check(
    draft.items[0].quantity === 2,
    "Draft leaked mutable item reference"
  );

  const submitAt = "2026-12-07T00:00:00Z";
  const payAt = "2026-12-07T00:05:00Z";
  const refundAt = "2026-12-07T01:00:00Z";

  // 1) Draft không thể pay trực tiếp.
  expectDomainError(
    evolve(draft, {
      type: "pay",
      at: payAt,
      paymentRef: "PAY-001"
    }),
    "INVALID_TRANSITION"
  );

  // 2) Draft -> Submitted.
  const submitted = expectOk(
    evolve(draft, {
      type: "submit",
      at: submitAt
    })
  );

  check(submitted.tag === "submitted",
    "Submit should transition to submitted");
  check(submitted.totalCents === 30_000,
    "Wrong total");

  check(draft.tag === "draft",
    "Original draft changed");
  check(draft.items.length === 2,
    "Draft items changed");

  // 3) Submitted -> Paid.
  const paid = expectOk(
    evolve(submitted, {
      type: "pay",
      at: payAt,
      paymentRef: "PAY-001"
    })
  );

  check(paid.tag === "paid", "Payment transition failed");
  check(paid.paymentRef === "PAY-001",
    "Missing payment reference");

  // 4) Paid -> Refunded.
  const refunded = expectOk(
    evolve(paid, {
      type: "refund",
      at: refundAt,
      refundRef: "REF-001"
    })
  );

  check(refunded.tag === "refunded",
    "Refund transition failed");
  check(refunded.paymentRef === "PAY-001",
    "Must keep old payment reference");

  // 5) Submitted -> Cancelled là nhánh khác.
  const cancelled = expectOk(
    evolve(submitted, {
      type: "cancel",
      at: "2026-12-07T00:02:00Z",
      reason: "Người mua yêu cầu"
    })
  );

  check(cancelled.tag === "cancelled",
    "Cancel transition failed");

  // 6) Không cho refund khi mới submitted.
  expectDomainError(
    evolve(submitted, {
      type: "refund",
      at: refundAt,
      refundRef: "REF-999"
    }),
    "INVALID_TRANSITION"
  );

  // 7) Không cho refund lần hai theo ma trận.
  expectDomainError(
    evolve(refunded, {
      type: "refund",
      at: refundAt,
      refundRef: "REF-002"
    }),
    "INVALID_TRANSITION"
  );

  // 8) Các yêu cầu thiếu dữ liệu riêng.
  expectDomainError(
    evolve(submitted, {
      type: "pay",
      at: payAt,
      paymentRef: ""
    }),
    "MISSING_REFERENCE"
  );

  expectDomainError(
    evolve(paid, {
      type: "refund",
      at: refundAt,
      refundRef: ""
    }),
    "MISSING_REFERENCE"
  );

  // 9) Event timestamp sai bị từ chối.
  expectDomainError(
    evolve(submitted, {
      type: "cancel",
      at: "2026-02-30T00:00:00Z",
      reason: "Test"
    }),
    "INVALID_TIMESTAMP"
  );

  // 10) Số học dùng Number safe-integer.
  const large = expectOk(makeDraft("ORD-LARGE", [
    {
      sku: "EXPENSIVE",
      unitPriceCents: Number.MAX_SAFE_INTEGER,
      quantity: 2
    }
  ]));

  expectDomainError(
    evolve(large, {
      type: "submit",
      at: submitAt
    }),
    "OVERFLOW"
  );

  // 11) Decoder phân biệt dữ liệu unknown.
  const decoded = decodeEvent({
    type: "pay",
    at: payAt,
    paymentRef: "PAY-002"
  });

  check(decoded.ok && decoded.value.type === "pay",
    "Valid event rejected");

  const malformed = decodeEvent({
    type: "refund",
    at: refundAt,
    refundRef: 123
  });

  check(!malformed.ok
      && malformed.error.code === "INVALID_FIELD",
    "Invalid shape not rejected");

  const unknown = decodeEvent({
    type: "reopen",
    at: submitAt
  });

  check(!unknown.ok
      && unknown.error.code === "UNKNOWN_EVENT",
    "Unknown variant not rejected");

  // 12) Pure: cùng input cho kết quả cùng giá trị.
  const first = evolve(draft, {
    type: "submit", at: submitAt
  });
  const second = evolve(draft, {
    type: "submit", at: submitAt
  });

  check(JSON.stringify(first) === JSON.stringify(second),
    "State transition not deterministic");

  // 13) Xử lý đầy đủ union ở cấp hiển thị.
  check(describeState(refunded) === "Đã hoàn: REF-001",
    "Wrong state description");
  check(describeState(cancelled).startsWith("Đã hủy:"),
    "Wrong cancelled description");

  console.log(
    "PASS: exhaustive matching, transitions, errors, immutability"
  );
  console.log("Draft: " + describeState(draft));
  console.log("Submitted: " + describeState(submitted));
  console.log("Paid: " + describeState(paid));
  console.log("Refunded: " + describeState(refunded));
}

runDemo();
```

Đầu ra dự kiến:

```text
PASS: exhaustive matching, transitions, errors, immutability
Draft: Nháp: 2 dòng
Submitted: Đã gửi: 30000 cent
Paid: Đã trả: PAY-001
Refunded: Đã hoàn: REF-001
```

### 21.1. Phạm vi chương trình đã kiểm tra

- Tính tổng đúng ở ca BOOK/PEN theo expected tính tay.
- Không đi thẳng từ Draft sang Paid.
- Các transition hợp lệ Submit, Pay, Refund và Cancel.
- Không Refund khi chỉ Submitted; không Refund lặp khi đã Refunded.
- Báo lỗi thiếu `paymentRef`/`refundRef`.
- Phát hiện timestamp ngày không tồn tại.
- Phát hiện overflow của tổng cent an toàn.
- Snapshot Draft không bị sửa khi nguồn mutable thay đổi.
- Decoder runtime phân biệt event hợp lệ, field sai kiểu và tag lạ.
- `describeState`/`describeError` xử lý các variant với `assertNever`.
- Cùng input của state transition cho kết quả tương đương theo nội dung.

### 21.2. Giới hạn đã được cố ý nêu rõ

- Ví dụ dùng `number` an toàn tới `Number.MAX_SAFE_INTEGER`, không phải mô hình tiền tệ production. Với số tiền cực lớn hoặc quy tắc decimal phức tạp, cân nhắc `bigint`/decimal library và quy tắc làm tròn riêng.
- `Date.parse`/`Date` được dùng để validate chuỗi UTC trong **miền canonical của ví dụ**; không thay thế hệ thống time-zone/calendar nghiệp vụ tổng quát.
- `Object.freeze` trong smart constructor chỉ bảo vệ những object được freeze. Các trạng thái mới từ `evolve` có `Readonly` ở mức TypeScript nhưng không tự deep-freeze runtime.
- Không có actual payment/refund API, DB transaction, idempotency key hoặc optimistic locking; đây là **pure state machine**, không phải full service.
- Không có exhaustive runtime test cho tất cả 20 ô; ma trận là cơ sở viết thêm test, còn compile-time check phát hiện biến thể mới ở vị trí match.
- Một số trường event như `at` được kiểm tra lại trong core; các field riêng của event cũng được kiểm tra ở nhánh chuyển đổi. Decoder runtime kiểm tra payload trước khi truyền vào core.
- `decodeEvent` chấp nhận trường thừa theo hợp đồng minh họa; nếu API yêu cầu schema strict, phải từ chối trường lạ ở boundary.
- `JSON.stringify` trong test chỉ được dùng để đối chiếu value của các object nhỏ đã biết, không thay một thư viện equality tổng quát.

## 22. Đối chiếu các ngôn ngữ: TypeScript, Rust và Java

### 22.1. TypeScript — structural tagged union

```ts
type Shape =
  | { kind: "circle"; radius: number }
  | { kind: "rectangle"; width: number; height: number };

function area(shape: Shape): number {
  switch (shape.kind) {
    case "circle":
      return Math.PI * shape.radius * shape.radius;
    case "rectangle":
      return shape.width * shape.height;
    default:
      return assertNever(shape);
  }
}
```

Ưu điểm: gần JavaScript, thuận tiện với dữ liệu JSON đã decode; union và narrowing kiểm tra compile time. Giới hạn: type erased ở runtime, người dùng có thể bypass bằng `any`/ép kiểu và object không được runtime đóng băng.

### 22.2. Rust — `enum` và `match`

```rust
enum Payment {
    Pending,
    Authorized { reference: String },
    Declined { reason: String },
}

fn describe(state: &Payment) -> &'static str {
    match state {
        Payment::Pending => "Chưa xử lý",
        Payment::Authorized { .. } => "Đã cấp phép",
        Payment::Declined { .. } => "Bị từ chối",
    }
}
```

Rust có `match` là cấu trúc ngôn ngữ, kiểm tra tính đầy đủ của các pattern trên enum; compiler cũng xét ownership/borrowing. Không đồng nhất cơ chế của Rust với TypeScript vì **ngôn ngữ và bảo đảm runtime khác nhau**.

### 22.3. Java 17 — sealed type và `instanceof` pattern

```java
sealed interface Outcome
    permits Completed, Rejected {}

record Completed(String receiptId) implements Outcome {}
record Rejected(String reason) implements Outcome {}

static String describe(Outcome outcome) {
    if (outcome instanceof Completed ok) {
        return "Đã xong: " + ok.receiptId();
    }

    if (outcome instanceof Rejected bad) {
        return "Từ chối: " + bad.reason();
    }

    throw new IllegalStateException("Unexpected variant");
}
```

Java 17 hỗ trợ sealed classes/interfaces và pattern matching cho `instanceof`. **Pattern matching trong `switch` trên type pattern không phải tính năng chuẩn ổn định của Java 17**; các cú pháp switch pattern đầy đủ cần xét phiên bản Java mới hơn (Java 21 đưa pattern matching for switch vào dạng chuẩn). Vì vậy đừng chép ví dụ Java 21 sang một dự án yêu cầu Java 17 rồi khẳng định nó biên dịch ổn định.

### 22.4. Haskell và kiểu đại số

```haskell
data Payment
  = Pending
  | Authorized String
  | Declined String

describe :: Payment -> String
describe payment =
  case payment of
    Pending       -> "Chưa xử lý"
    Authorized _  -> "Đã cấp phép"
    Declined _    -> "Bị từ chối"
```

Mỗi ngôn ngữ biểu đạt pattern matching khác nhau; ý tưởng chung là **mô hình hóa lựa chọn bằng variant và khai báo cách xử lý từng variant**.

## 23. Những nhầm lẫn phổ biến

1. **“Pattern matching chỉ là viết `switch`.”** Không: khái niệm là so khớp cấu trúc/biến thể theo kiểu và ràng buộc; `switch` là một cách hiện thực.
2. **“Mọi `switch` đều exhaustive.”** Không: `default` rộng có thể che trường hợp mới.
3. **“Có `default: throw` thì compiler luôn bắt được variant mới.”** Không, cần ràng buộc `never` hoặc cơ chế exhaustive chuyên biệt.
4. **“`never` kiểm tra dữ liệu JSON runtime.”** Không: `never` thuộc hệ thống kiểu biên dịch.
5. **“Ép `as OrderState` là validate.”** Sai: ép kiểu không kiểm tra shape hoặc invariant runtime.
6. **“Thêm tag mới mà không cần sửa nơi xử lý cũ.”** Chỉ đúng khi cách xử lý đã có hợp đồng open-world; với union đóng cần cập nhật.
7. **“Kiểu có nhiều boolean là mô hình ADT tốt.”** Không: rất nhiều tổ hợp cờ vô nghĩa.
8. **“Optional field trong mọi trạng thái cũng tốt như payload theo từng variant.”** Thường kém an toàn vì field có thể vắng mặt sai ngữ nghĩa.
9. **“Product type và sum type giống nhau.”** Không: product có các thành phần đồng thời, sum là một trong các nhánh.
10. **“Discriminant kiểu `string` cũng narrow như literal.”** Không: thường phải dùng literal riêng.
11. **“`tag` nào cũng có thể trùng giữa hai variant.”** Trùng tag khiến narrowing không phân biệt payload rõ.
12. **“Có thể dùng `any` mà vẫn giữ exhaustiveness.”** `any` làm mất nhiều bảo đảm kiểu.
13. **“`assertNever` được gọi trên mọi nhánh.”** Không: nó chỉ là rào cuối khi còn variant không được xử lý hoặc dữ liệu runtime sai.
14. **“`assertNever` không bao giờ ném lỗi runtime.”** Có thể ném khi dữ liệu không đáng tin lọt vào.
15. **“Exhaustive chứng minh mọi quy tắc nghiệp vụ đúng.”** Không: nhánh có thể chứa logic sai.
16. **“Result với error string chung luôn diễn đạt đủ loại lỗi.”** Có thể cần error union có mã và payload rõ.
17. **“Không tìm thấy, lỗi và pending đều là `null`.”** Không: chúng có nghĩa khác nhau, nên dùng Option/Result/State.
18. **“Validation runtime không cần nếu TypeScript compile được.”** Sai với JSON/API/database không tin cậy.
19. **“`Object.freeze` là deep freeze vô điều kiện.”** Không: phải xét object lồng và cấu trúc được copy/freeze.
20. **“`Readonly` ngăn tất cả mutation trong JavaScript runtime.”** Không: chỉ ràng buộc ở thời điểm type-check.
21. **“Một hàm có `switch` trên union chắc chắn thuần.”** Không nếu nó gọi DB, clock, random, log...
22. **“Mỗi biến thể nhất định phải là một class riêng.”** Không: tagged object unions thường đủ rõ trong TypeScript.
23. **“`default` luôn xấu.”** Không với input mở chưa tin cậy; nên định nghĩa unknown variant hoặc lỗi rõ.
24. **“Lỗi transition sai luôn là exception hệ thống.”** Không: có thể là lỗi miền dự kiến được trả như dữ liệu.
25. **“Refund lần hai tự động được xử lý idempotent nhờ state machine.”** Không: cần cơ chế dedup/idempotency ở shell.
26. **“Có union thì database update tự atomic.”** Không: còn transaction/optimistic concurrency.
27. **“`Date.now()` trong core không gây vấn đề.”** Là dependency thời gian ẩn, gây test kém xác định.
28. **“Tạo event object đồng nghĩa đã gọi API ngoài.”** Không: event data khác hiệu ứng thực.
29. **“Khi thêm variant mới chỉ cần compiler pass.”** Còn phải sửa ma trận nghiệp vụ và test expected.
30. **“Tất cả lỗi cần tích lũy.”** Không: có bước phụ thuộc cần fail-fast.
31. **“Nested match càng sâu càng functional.”** Không: có thể tách helper theo miền để dễ đọc.
32. **“Lỗi hệ thống nên map thành INVALID_TRANSITION.”** Sai: làm mất nguyên nhân hạ tầng.
33. **“Có một test happy path là đủ.”** Không: cần ca âm/biên/variant mới.
34. **“`noImplicitReturns` thay thế hoàn toàn `assertNever`.”** Không: một `default` trả fallback hợp lệ vẫn che variant mới.
35. **“So sánh hai Result bằng `===` sẽ kiểm tra cùng giá trị.”** Không: đây là so object reference.
36. **“Java 17 đã có mọi cú pháp switch pattern của Java 21.”** Không: phải chú ý phiên bản ngôn ngữ.
37. **“Chỉ Rust/Haskell mới học được ý tưởng exhaustive matching.”** Không: TypeScript, Java và ngôn ngữ khác có cơ chế tương ứng.
38. **“Pattern matching và Monad là cùng khái niệm.”** Không: match là phân tích variant, Monad là trừu tượng hợp thành ngữ cảnh.
39. **“Các trạng thái invalid hoàn toàn biến mất khi dùng sum type.”** Không: còn giá trị chuỗi rỗng, số sai, dữ liệu runtime và invariant liên trạng thái.
40. **“Mô hình đúng là đủ cho service production.”** Không: còn auth, I/O, idempotency, concurrency, observability và recovery.

## 24. Bài tập thực hành

**Bài 1 — Kiểu tổng và kiểu tích.** Cho `User(name,email)` và `PaymentState=Pending|Paid(receipt)|Failed(reason)`. Cái nào là product, cái nào là sum? Giải thích.

**Bài 2 — Trạng thái sai.** Từ object có bốn boolean `submitted, paid, cancelled, refunded`, liệt kê ít nhất bốn tổ hợp vô nghĩa và đề xuất union thay thế.

**Bài 3 — Discriminated union.** Viết kiểu `ApiState<T>` gồm `idle`, `loading`, `success(value)` và `failure(error)`. Viết hàm đọc label bằng `switch`.

**Bài 4 — Exhaustiveness.** Thêm variant `"stale"` vào `ApiState`; `assertNever` nên phát hiện lỗi ở đâu? Vì sao `default: return "unknown"` không có cùng lợi ích?

**Bài 5 — `never`.** Giải thích vì sao tham số của `assertNever(value: never)` không nhận một union còn trường hợp chưa xử lý.

**Bài 6 — Runtime boundary.** JSON có `{"type":"pay","paymentRef":42}`. Tại sao ép `as OrderEvent` không đủ? Nêu các bước decode.

**Bài 7 — Option và Result.** Dùng một ví dụ tìm người dùng không tồn tại và một ví dụ parse giá sai để chọn kiểu phù hợp.

**Bài 8 — Lỗi có kiểu.** Thiết kế union `PriceError` cho `INVALID_CURRENCY`, `NEGATIVE_PRICE` và `OVERFLOW`, rồi viết `message(error)` exhaustive.

**Bài 9 — Fall-through.** Viết một `switch` có lỗi thiếu `break` rồi sửa bằng `return` ở từng case. Test nào phát hiện lỗi?

**Bài 10 — Literal widening.** Vì sao object `{type:"pay"}` có thể suy thành `type:string`? Sửa bằng annotation hoặc `as const`.

**Bài 11 — Union lồng.** Với `Result<OrderState,DomainError>`, viết code xử lý lỗi trước, rồi `switch` trên state đã thành công.

**Bài 12 — Ma trận trạng thái.** Từ bảng 5×4 ở mục 14, đếm có bao nhiêu ô hợp lệ và liệt kê từng chuyển đổi.

**Bài 13 — Pure transition.** Viết chữ ký `evolve(state,event)` và giải thích vì sao không nhận repository hay clock trực tiếp.

**Bài 14 — Timestamp.** Vì sao `"2026-02-30T00:00:00Z"` không thể được coi là hợp lệ chỉ vì đúng regex?

**Bài 15 — Smart constructor.** Viết `makeDraft` giữ copy của list và các line items. Phân biệt `Readonly` và `Object.freeze`.

**Bài 16 — Overflow.** Với `unitPriceCents=Number.MAX_SAFE_INTEGER` và `quantity=2`, hàm tính tiền nên trả gì và vì sao?

**Bài 17 — Illegal transition.** Dự đoán kết quả `evolve(draft,pay)`, `evolve(submitted,refund)` và `evolve(refunded,refund)`.

**Bài 18 — Nhánh hợp lệ.** Tự dựng chuỗi `Draft→Submitted→Paid→Refunded`, ghi những trường bắt buộc xuất hiện thêm ở từng trạng thái.

**Bài 19 — Nhánh cancel.** Vì sao bài cho `Submitted→Cancelled` nhưng không cho `Paid→Cancelled`? Nếu nghiệp vụ đổi, cần sửa những gì?

**Bài 20 — Idempotency.** Một webhook `pay` được gửi hai lần. Vì sao state machine exhaustive chưa đủ để bảo đảm không thu tiền/lưu biên nhận hai lần?

**Bài 21 — Property test.** Viết ba invariant của `evolve` và một test non-interference trên Draft.

**Bài 22 — Exhaustive mapping.** Với `type Role = "admin"|"editor"|"viewer"`, dùng `satisfies Record<Role,string>` để bắt thiếu key khi thêm role.

**Bài 23 — So sánh ngôn ngữ.** Nêu sự khác nhau giữa `switch` trên TypeScript discriminated union, Rust `match` trên enum và Java 17 `instanceof` pattern.

**Bài 24 — Tổng hợp.** Một dịch vụ hoàn trả hàng cần các trạng thái `Requested, Approved, Rejected, PaidOut`; thiết kế union, sự kiện, ma trận, lỗi miền, một hàm transition thuần, decoder dữ liệu đầu vào và ma trận test. Nêu giới hạn không giải quyết được chỉ bằng pattern matching.

### Gợi ý đáp án

- **Bài 1:** `User(name,email)` là product có đồng thời hai field; `PaymentState` là sum gồm ba trường hợp; biến thể Paid/Failed có product payload.
- **Bài 2:** Ví dụ paid nhưng chưa submitted, refunded nhưng chưa paid, paid và cancelled cùng true, refunded mà thiếu reference. Thay bằng union có `tag` rõ.
- **Bài 3:** `type ApiState<T>={tag:"idle"}|{tag:"loading"}|{tag:"success";value:T}|{tag:"failure";error:string}`; `switch(state.tag)` trả label từng case.
- **Bài 4:** Trong `default: assertNever(state)`, kiểu còn lại là `stale` nên compiler báo lỗi. Fallback string thông thường vẫn nhận variant mới.
- **Bài 5:** Sau khi loại hết variant, biến được narrow thành `never`. Nếu còn nhánh, kiểu không phải `never` và không truyền hợp lệ.
- **Bài 6:** Ép kiểu không kiểm tra runtime; phải kiểm tra object, `type` trong tập cho phép, timestamp và `paymentRef` đúng kiểu/không rỗng.
- **Bài 7:** Tìm không thấy như trường hợp bình thường có thể dùng Option; parse giá sai cần lý do nên Result với lỗi có kiểu.
- **Bài 8:** Union `{code:"INVALID_CURRENCY";currency:string}|{code:"NEGATIVE_PRICE"}|{code:"OVERFLOW"}`; dùng `switch(error.code)` và `assertNever`.
- **Bài 9:** Hai case gán cùng biến thiếu break làm case sau ghi đè; thay bằng `return` ngay mỗi case và test đầu vào của case trước.
- **Bài 10:** Object property mutable có thể widen thành string; dùng `const event:OrderEvent={...}` hoặc `as const` khi phù hợp.
- **Bài 11:** `if(!result.ok) return showError(result.error); switch(result.value.tag){...}`.
- **Bài 12:** Bốn ô hợp lệ: Draft+Submit, Submitted+Pay, Submitted+Cancel, Paid+Refund; 16 ô khác trả lỗi.
- **Bài 13:** `function evolve(state:OrderState,event:OrderEvent):Result<OrderState,DomainError>`; data input làm core thuần và test xác định.
- **Bài 14:** Regex chỉ xác nhận hình dạng string; ngày 30/2 không tồn tại, cần parser/round-trip calendar check.
- **Bài 15:** Copy array và từng item, freeze các object phù hợp; `Readonly` chỉ bảo vệ kiểu tĩnh, freeze bảo vệ các object được đóng ở runtime.
- **Bài 16:** `OVERFLOW` vì tích vượt `Number.MAX_SAFE_INTEGER`; không âm thầm làm tròn thành số tiền khác.
- **Bài 17:** Cả ba là `INVALID_TRANSITION` theo ma trận của bài.
- **Bài 18:** Submitted có total và submittedAt; Paid có paymentRef/paidAt; Refunded giữ paymentRef và thêm refundRef/refundedAt.
- **Bài 19:** Đây là hợp đồng demo không cho hủy sau thanh toán; nếu thay phải sửa ma trận, transition, variant data và tests, cân nhắc refund/chargeback.
- **Bài 20:** Cần event/request ID, lưu outcome đã xử lý, version/transaction và idempotency ở shell/provider. Exhaustive switch chỉ xử lý sự kiện được đưa vào.
- **Bài 21:** ID giữ nguyên, trạng thái cũ không đổi, state mới đúng variant, event sai trả lỗi; so snapshot Draft trước/sau.
- **Bài 22:** `const labels={admin:"...",editor:"...",viewer:"..."} satisfies Record<Role,string>;`; thêm role mới làm thiếu property.
- **Bài 23:** TypeScript dựa vào control-flow narrowing và type erased runtime; Rust có `match` ngôn ngữ cùng bảo đảm ownership; Java 17 có sealed + `instanceof`, pattern switch chuẩn cần Java 21.
- **Bài 24:** Union trạng thái và union event theo payload; match đầy đủ trong core; decode `unknown`; test mọi state×event, lỗi/biên/immutability. Transaction, thanh toán, retry, auth và concurrency cần lớp ngoài.

## Kết luận

**So khớp mẫu và xử lý đủ các trường hợp** đưa một ý tưởng quan trọng của Functional Programming vào thiết kế hàng ngày: **lựa chọn xử lý phải phản ánh các biến thể dữ liệu được mô hình rõ ràng**, thay vì dựa vào tập cờ boolean và trường optional có thể mâu thuẫn nhau. Với **product type** và **sum type**, ta định nghĩa các trạng thái có nghĩa; với **discriminated union** và `switch`, ta xử lý từng trạng thái; với **`never`/`assertNever`**, compiler nhắc chúng ta khi mở rộng tập biến thể.

Đổi lại, **compile-time exhaustiveness không tự bảo đảm runtime data đúng, chuyển trạng thái đúng nghiệp vụ, dữ liệu bất biến sâu hay hiệu ứng I/O an toàn**. Đầu vào từ API phải được decode, nhánh xử lý cần test oracle và invariant, còn thanh toán, giao dịch database, idempotency và cạnh tranh phải được điều phối ở imperative shell.

Hãy thực hành từ một union nhỏ, viết ma trận biến thể trước khi code, dùng `assertNever` ở các match thuộc miền đóng, và giữ **dữ liệu, lỗi, trạng thái cùng các bước chuyển đổi** rõ ràng. Mục tiêu sau cùng là **khi xuất hiện một trường hợp mới, hệ thống chủ động chỉ ra nơi cần quyết định**, thay vì âm thầm chọn một nhánh mặc định và tạo ra lỗi khó truy tìm.
