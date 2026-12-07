# Biểu diễn chuyển trạng thái bằng hàm nhận trạng thái cũ và trả trạng thái mới

Một ứng dụng luôn có những phần dữ liệu thay đổi theo thời gian: số lượng sản phẩm trong giỏ hàng, bước hiện tại của biểu mẫu, trạng thái đơn hàng, danh sách tác vụ hay phiên làm việc của người dùng. Trong phong cách lập trình mệnh lệnh, ta thường sửa trực tiếp một biến hoặc đối tượng rồi yêu cầu các phần khác của chương trình tự theo dõi sự thay đổi ấy. Cách làm này có thể ngắn gọn, nhưng khi nhiều bước cùng chỉnh sửa dữ liệu, việc xác định **trạng thái đã thay đổi khi nào, bởi hành động nào, và có vi phạm quy tắc nào không** trở nên khó khăn.

Lập trình hàm đưa ra một mô hình khác: **trạng thái mới là kết quả tính từ trạng thái cũ và một đầu vào tường minh**. Thay vì sửa đối tượng đang tồn tại, ta viết một hàm chuyển trạng thái (*state transition function*) trả về một giá trị mới. Nếu hàm thuần và đầu vào được giữ bất biến, ta có thể kiểm thử, phát lại chuỗi hành động, suy luận theo từng bước và tách nghiệp vụ khỏi thao tác đọc/ghi bên ngoài.

Bài thuộc chương **Trạng thái và tác dụng phụ** trong module **FUNCTIONAL_PROGRAMMING**. Nội dung liên kết *pure function*, bất biến, hàm bậc cao, phép gấp (*fold*) và khái niệm State Monad với một bài toán thực tế. Mục tiêu không phải tuyên bố mọi biến đều phải bất biến trong mọi nơi, mà là biết **đặt ranh giới rõ ràng giữa chuyển đổi trạng thái và tác dụng phụ**.

## 1. Mô hình cốt lõi: trạng thái cũ → hàm → trạng thái mới

Ký hiệu `S` là kiểu trạng thái, `A` là kiểu hành động hoặc sự kiện. Một hàm chuyển trạng thái có dạng:

\[
\operatorname{transition}: S \times A \rightarrow S.
\]

Với cùng `state` và `action`, một hàm chuyển trạng thái thuần tạo ra cùng **kết quả dữ liệu có ý nghĩa**, không dựa vào đồng hồ, biến toàn cục, mạng hoặc trạng thái ẩn.

~~~text
       Trạng thái cũ (S) -----------\
                                     \
                                      v
                               transition(S, A) ----> Trạng thái mới (S)
                                      ^
                                     /
       Hành động (A) ----------------/

Không chỉnh sửa S cũ; S mới mô tả kết quả của một bước.
~~~

Ví dụ một bộ đếm:

~~~ts
type CounterState = Readonly<{
  count: number;
}>;

type CounterAction =
  | Readonly<{ type: "increment" }>
  | Readonly<{ type: "decrement" }>
  | Readonly<{ type: "reset" }>;

function nextCounter(
  state: CounterState,
  action: CounterAction
): CounterState {
  switch (action.type) {
    case "increment":
      return { count: state.count + 1 };
    case "decrement":
      return { count: state.count - 1 };
    case "reset":
      return { count: 0 };
  }
}

const before: CounterState = { count: 3 };
const after = nextCounter(before, { type: "increment" });

console.log(before.count); // 3
console.log(after.count);  // 4
~~~

`before` không bị sửa. `after` là một giá trị trạng thái khác, diễn đạt một bước tiến của chương trình. Trạng thái và hành động đều được truyền **qua tham số** nên dễ quan sát toàn bộ phụ thuộc của phép tính.

Ví dụ chỉ minh họa phép chuyển đơn giản; khi bộ đếm phải tuân thủ giới hạn miền số hoặc không cho giảm dưới `0`, cần đưa các quy tắc ấy vào hàm chuyển và biểu diễn lỗi hoặc quyết định chặn hành động một cách tường minh.

### Hàm nhận trạng thái cũ rồi trả trạng thái mới

Không phải mọi phép chuyển đều cần tham số hành động. Một phép chuyển đơn lẻ có thể được viết là:

\[
f:S\rightarrow S.
\]

~~~ts
const increment = (state: CounterState): CounterState => ({
  count: state.count + 1
});

const reset = (_state: CounterState): CounterState => ({
  count: 0
});
~~~

Có thể xem `nextCounter(state, action)` là cách **chọn một phép `S -> S` dựa trên hành động**. Dạng `S × A -> S` thuận tiện khi chương trình có nhiều loại sự kiện và cần gom quy tắc xử lý vào một bộ chuyển trạng thái (*reducer*).

## 2. Phân biệt “thay đổi dữ liệu” và “tác dụng phụ”

Hai khái niệm dễ bị đánh đồng:

- **Biến đổi trạng thái theo mô hình:** tính ra một cấu trúc dữ liệu mới biểu thị hệ thống sau một hành động.
- **Tác dụng phụ (*side effect*):** thay đổi hoặc tương tác với thứ bên ngoài lời gọi hàm, như sửa biến chia sẻ, ghi cơ sở dữ liệu, phát thông báo, gửi email, gọi API, ghi tệp hoặc đọc đồng hồ.

Một hàm thuần có thể **mô tả dữ liệu thay đổi theo thời gian** mà không tự tạo ra tác dụng phụ. Ví dụ:

~~~ts
const a = { count: 4 };
const b = increment(a);

// Thay đổi được mô tả trong b, không phải thực thi
// bằng việc sửa a hoặc ghi dữ liệu ra bên ngoài.
console.log(a.count); // 4
console.log(b.count); // 5
~~~

Ngược lại, một cách viết mệnh lệnh sửa trực tiếp đối tượng:

~~~ts
function incrementInPlace(state: { count: number }): void {
  state.count += 1;
}

const shared = { count: 4 };
incrementInPlace(shared);
console.log(shared.count); // 5: chính đối tượng cũ đã bị sửa.
~~~

Khi nhiều thành phần cùng tham chiếu `shared`, việc sửa tại chỗ có thể làm kết quả của các hàm khác phụ thuộc vào **thứ tự thực thi và những lần sửa ẩn**.

Không phải mọi mutation đều bị cấm: dùng một biến hoặc bộ đệm **cục bộ do hàm sở hữu** có thể là tối ưu hợp lý. Điều cần kiểm soát là **mutation có rò ra ngoài ranh giới hàm và làm đổi dữ liệu của người gọi hay không**.

## 3. Dùng kiểu trạng thái và hành động để làm rõ nghiệp vụ

Một ví dụ thực tế hơn là giỏ hàng: người dùng có thể đặt số lượng cho từng mã sản phẩm hoặc xóa toàn bộ giỏ. Mỗi hành động tạo ra một giỏ mới, trong khi giỏ cũ vẫn dùng được để kiểm tra hoặc so sánh.

~~~ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type CartState = Readonly<{
  lines: readonly CartLine[];
}>;

type CartAction =
  | Readonly<{
      type: "setQuantity";
      sku: string;
      quantity: number;
    }>
  | Readonly<{ type: "clear" }>;

const emptyCart: CartState = { lines: [] };
~~~

Ta đưa ra các **bất biến nghiệp vụ** (*invariants*):

1. Mỗi `sku` không rỗng và đã được chuẩn hóa bằng `trim`.
2. Một `sku` chỉ xuất hiện tối đa một lần trong `lines`.
3. `quantity` lưu trong trạng thái luôn là số nguyên an toàn, nằm trong khoảng `1` đến `999`.
4. Hành động `setQuantity` với số lượng `0` có nghĩa xóa dòng hàng đó.
5. `clear` xóa mọi dòng hàng; không giữ giá trị số lượng `0` bên trong giỏ.

Những bất biến này thuộc về **miền nghiệp vụ cụ thể**, không phải quy tắc bắt buộc cho mọi hệ thống giỏ hàng.

### Khi hành động không hợp lệ, hãy trả kết quả có kiểu

Hàm `S × A -> S` là đủ nếu mọi hành động đều hợp lệ. Nhưng dữ liệu giao diện hoặc API có thể chứa `sku` rỗng, số âm, số thập phân hoặc số lượng vượt giới hạn. Khi đó ta có thể dùng:

\[
\operatorname{transition}:S\times A
\rightarrow \operatorname{Result}(S,E).
\]

Với `Result`, thành công trả trạng thái mới, thất bại trả một lỗi có nghĩa. Người gọi giữ nguyên trạng thái cũ khi phép tính thất bại.

~~~ts
type CartError = Readonly<{
  code: "INVALID_SKU" | "INVALID_QUANTITY";
  message: string;
}>;

type TransitionResult<S> =
  | Readonly<{ ok: true; state: S }>
  | Readonly<{ ok: false; error: CartError }>;

const accepted = <S>(state: S): TransitionResult<S> => ({
  ok: true,
  state
});

function rejected(
  code: CartError["code"],
  message: string
): TransitionResult<CartState> {
  return {
    ok: false,
    error: { code, message }
  };
}
~~~

Nếu có lỗi, `TransitionResult` không chứa một “trạng thái mới đã ghi một nửa”. Kết quả được trả ra như một giá trị; chỉ nơi điều phối bên ngoài mới quyết định có **lưu hoặc áp dụng** trạng thái đó hay không.

## 4. Cài đặt chuyển trạng thái giỏ hàng không sửa dữ liệu cũ

~~~ts
function nextCart(
  state: CartState,
  action: CartAction
): TransitionResult<CartState> {
  if (action.type === "clear") {
    return state.lines.length === 0
      ? accepted(state)
      : accepted({ lines: [] });
  }

  const sku = action.sku.trim();
  const quantity = action.quantity;

  if (sku.length === 0) {
    return rejected("INVALID_SKU", "Mã sản phẩm không được rỗng");
  }

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 0 ||
    quantity > 999
  ) {
    return rejected(
      "INVALID_QUANTITY",
      "Số lượng phải là số nguyên trong khoảng 0..999"
    );
  }

  const existing = state.lines.find(line => line.sku === sku);

  if (quantity === 0) {
    return existing === undefined
      ? accepted(state)
      : accepted({
          lines: state.lines.filter(line => line.sku !== sku)
        });
  }

  if (existing?.quantity === quantity) {
    return accepted(state);
  }

  if (existing === undefined) {
    return accepted({
      lines: [...state.lines, { sku, quantity }]
    });
  }

  return accepted({
    lines: state.lines.map(line =>
      line.sku === sku
        ? { ...line, quantity }
        : line
    )
  });
}
~~~

Điểm quan trọng không phải `switch` hay `if` mà là **quy tắc cập nhật**:

- `filter`, `map` và toán tử trải mảng `...` tạo **mảng mới** khi cần đổi danh sách.
- Cập nhật dòng hàng tạo đối tượng `{ ...line, quantity }` mới cho dòng bị đổi; các dòng khác có thể được dùng lại theo tham chiếu.
- Khi không có gì thay đổi, trả lại chính `state` cũ là một lựa chọn tối ưu hợp lệ. **Bất biến không có nghĩa mỗi lần gọi đều phải tạo đối tượng mới**.
- Không gọi API, `Date.now()`, `Math.random()`, `console.log()` hoặc ghi dữ liệu ngoài trong `nextCart`.
- Quy tắc kiểm tra giá trị không hợp lệ nằm ở một chỗ thay vì rải rác trong nhiều event handler.

Ví dụ áp dụng một bước:

~~~ts
const start: CartState = { lines: [] };

const first = nextCart(
  start,
  { type: "setQuantity", sku: " SKU-A ", quantity: 2 }
);

if (first.ok) {
  console.log(start.lines); // []: trạng thái cũ không đổi.
  console.log(first.state.lines);
  // [{ sku: "SKU-A", quantity: 2 }]

  const second = nextCart(
    first.state,
    { type: "setQuantity", sku: "SKU-A", quantity: 3 }
  );

  if (second.ok) {
    console.log(first.state.lines[0].quantity);  // 2
    console.log(second.state.lines[0].quantity); // 3
  }
}
~~~

Đoạn này chỉ đúng trên miền trạng thái ban đầu hợp lệ, tức giỏ không có `sku` trùng, số lượng đúng miền. Nếu hệ thống nhận một snapshot từ nguồn bên ngoài không đáng tin cậy, cần **kiểm tra hoặc chuẩn hóa trạng thái đầu vào** trước khi cho nó đi vào hàm chuyển.

### Tại sao phải tránh sửa đối tượng lồng nhau?

Bản sao nông chỉ tạo bản sao của đối tượng ngoài:

~~~ts
const shallowCopy = { ...start };

// shallowCopy.lines và start.lines trỏ đến cùng một mảng.
console.log(shallowCopy.lines === start.lines); // true
~~~

Nếu sửa `shallowCopy.lines` bằng `push` hoặc sửa một `CartLine` dùng chung, trạng thái cũ có thể bị ảnh hưởng. Vì vậy, cần **sao chép đúng những nhánh bị sửa** hoặc dùng cấu trúc dữ liệu bất biến bền vững (*persistent data structure*) khi trạng thái lồng nhau phức tạp.

`readonly` trong TypeScript là giới hạn tại thời điểm kiểm tra kiểu. Nó không tự đóng băng sâu các đối tượng lúc chạy; hợp đồng bất biến còn cần sự tuân thủ của các hàm và việc không đưa ra tham chiếu có thể bị sửa từ bên ngoài.

## 5. Biểu diễn cả một lịch sử bằng phép gấp

Một hành động tạo một bước `state -> state'`. Nhiều hành động tạo thành một **chuỗi các bước chuyển**:

\[
s_1=T(s_0,a_1),\quad
s_2=T(s_1,a_2),\quad
\dots,\quad
s_n=T(s_{n-1},a_n).
\]

Nếu hành động đều hợp lệ, có thể gấp danh sách hành động với trạng thái ban đầu bằng `reduce`. Vì `nextCart` có thể trả lỗi, bộ tích lũy dùng `TransitionResult<CartState>` và **dừng về mặt ngữ nghĩa** sau lỗi đầu tiên:

~~~ts
function runCartActions(
  initial: CartState,
  actions: readonly CartAction[]
): TransitionResult<CartState> {
  return actions.reduce<TransitionResult<CartState>>(
    (current, action) =>
      current.ok
        ? nextCart(current.state, action)
        : current,
    accepted(initial)
  );
}
~~~

Khi đã gặp lỗi, callback vẫn có thể được `Array.reduce` gọi với các phần tử còn lại, nhưng không gọi `nextCart` nữa; kết quả lỗi được giữ nguyên. Nếu cần **dừng vòng lặp thực sự** vì hiệu năng, có thể dùng `for...of` và `return` sớm.

~~~ts
const actions: readonly CartAction[] = [
  { type: "setQuantity", sku: "SKU-A", quantity: 2 },
  { type: "setQuantity", sku: "SKU-B", quantity: 1 },
  { type: "setQuantity", sku: "SKU-A", quantity: 3 },
  { type: "setQuantity", sku: "SKU-B", quantity: 0 }
];

const finalCart = runCartActions(emptyCart, actions);

console.log(finalCart);
// { ok: true, state: { lines: [{ sku: "SKU-A", quantity: 3 }] } }

console.log(emptyCart); // { lines: [] }
~~~

**Tập hành động rỗng** trả `accepted(initial)`. Đây là quy tắc đơn vị: không có hành động thì không có chuyển đổi trạng thái.

Việc tính toàn bộ chuỗi trong bộ nhớ và chỉ lưu kết quả khi mọi bước thành công có thể mang lại tính “được hoặc không được” **ở mức tính toán thuần**. Tuy nhiên, nó **không tự tạo một giao dịch cơ sở dữ liệu**. Nếu đã ghi các trạng thái trung gian ra ngoài, hoặc có hai yêu cầu cập nhật đồng thời, cần cơ chế giao dịch/đồng bộ riêng.

## 6. Phép hợp thành chuyển trạng thái và thứ tự hành động

Mỗi phép chuyển thuần `f: S -> S` có thể ghép với phép khác `g: S -> S`. Nếu định nghĩa `andThen(f, g)` nghĩa là **chạy f trước, rồi g**, ta có:

~~~ts
type StateChange<S> = (state: S) => S;

function andThen<S>(
  first: StateChange<S>,
  second: StateChange<S>
): StateChange<S> {
  return state => second(first(state));
}

const plusOne: StateChange<CounterState> =
  s => ({ count: s.count + 1 });

const double: StateChange<CounterState> =
  s => ({ count: s.count * 2 });

const change = andThen(plusOne, double);

console.log(change({ count: 3 })); // { count: 8 }
~~~

Cách ghép này có hai tính chất quan trọng:

**Đơn vị.** Hàm \(\operatorname{id}(s)=s\) không thay đổi trạng thái khi ghép ở bên trái hoặc bên phải.

**Tính kết hợp.** Cách đặt dấu ngoặc khi ghép ba hàm không thay đổi kết quả:

\[
(h\circ g)\circ f=h\circ(g\circ f).
\]

Nhưng **thứ tự thường không hoán đổi được**. Với `count = 3`:

- Tăng `1` rồi nhân `2` cho kết quả `8`.
- Nhân `2` rồi tăng `1` cho kết quả `7`.

Cũng vậy, đặt số lượng một sản phẩm bằng `2` rồi bằng `3` sẽ khác thứ tự ngược lại. Do đó, **ghi lại đúng thứ tự hành động là điều kiện** để tái tạo trạng thái bằng phát lại.

### Luật gấp một chuỗi hành động

Với phép chuyển không lỗi `T` và hai danh sách hành động `xs`, `ys`:

\[
\operatorname{fold}(s, [])=s
\]

và

\[
\operatorname{fold}(s, xs\mathbin{+\!\!+}ys)
=
\operatorname{fold}(\operatorname{fold}(s,xs),ys).
\]

Ở đây, \(xs\mathbin{+\!\!+}ys\) là phép nối giữ **thứ tự**. Luật này giúp chia một chuỗi hành động thành nhiều đoạn, xử lý đoạn đầu rồi dùng trạng thái thu được để xử lý đoạn sau. Nó không cho phép tráo đổi các đoạn tùy ý.

Với trường hợp lỗi, phải bổ sung quy tắc lan truyền lỗi: nếu đoạn đầu thất bại thì không chạy các chuyển đổi nghiệp vụ của đoạn sau. Khi đó, luật hợp thành cần được hiểu trong ngữ cảnh `Result`.

## 7. Bất biến nghiệp vụ và dữ liệu dẫn xuất

Một hàm chuyển trạng thái tốt cần **bảo toàn các bất biến**:

\[
\operatorname{Valid}(s)\land
\operatorname{Accepted}(T(s,a))
\Rightarrow
\operatorname{Valid}(s').
\]

Với giỏ hàng, nếu trạng thái ban đầu không có dòng hàng trùng nhau, lượng hàng thuộc miền hợp lệ, thì `nextCart` có nhiệm vụ không tạo ra một trạng thái vi phạm những điều ấy. Nếu hành động không hợp lệ, nó trả `CartError` mà không sửa trạng thái cũ.

Đôi khi hệ thống còn lưu một đại lượng **có thể tính được từ trạng thái**, ví dụ tổng số sản phẩm. Nếu lưu cả `lines` và `totalQuantity`, mỗi thao tác phải cập nhật hai nơi; quên một lần sẽ làm chúng lệch nhau.

Ta có thể **tính đại lượng dẫn xuất** khi cần:

~~~ts
function totalUnits(state: CartState): bigint {
  return state.lines.reduce(
    (sum, line) => sum + BigInt(line.quantity),
    0n
  );
}

const exampleCart: CartState = {
  lines: [
    { sku: "SKU-A", quantity: 3 },
    { sku: "SKU-B", quantity: 2 }
  ]
};

console.log(totalUnits(exampleCart)); // 5n
~~~

Ví dụ dùng `bigint` để tránh làm tròn khi tổng qua rất nhiều dòng; còn giao diện sản phẩm có thể chọn biểu diễn số khác theo miền đã kiểm soát. Với trạng thái lớn, có thể ghi nhớ (*memoize*) giá trị dẫn xuất theo một snapshot bất biến hoặc quản lý bộ đệm cẩn thận, nhưng đừng lưu bản sao dư thừa khi không có lý do hiệu năng rõ ràng.

### Trạng thái “không đổi” cũng là kết quả hợp lệ

Nếu đặt `SKU-A` thành số lượng nó đang có, `nextCart` trả `accepted(state)`. Điều đó giúp phép `setQuantity` **idempotent** trên một giỏ hợp lệ:

\[
T(T(s,\operatorname{set}(k,q)),\operatorname{set}(k,q))
=
T(s,\operatorname{set}(k,q))
\]

xét theo **giá trị trạng thái**, với hành động hợp lệ và không có thay đổi từ nơi khác. Nhưng hành động `increment` **không idempotent** vì gọi lần hai tăng thêm một lần nữa. Không được tự suy ra mọi hành động đều an toàn khi thực hiện lại.

## 8. Đặt tác dụng phụ ở ranh giới I/O

Trong ứng dụng thật, trạng thái thường được tải từ cơ sở dữ liệu hoặc từ bộ lưu trữ, sau đó lưu lại. Ta có thể phân tách:

~~~text
  Nguồn bên ngoài (database / API / UI)
                 |
                 | I/O: tải trạng thái + nhận hành động
                 v
          state cũ, action
                 |
                 | Hàm thuần: nextCart(state, action)
                 v
       Result<state mới, lỗi nghiệp vụ>
                 |
                 | I/O: lưu / hiển thị / phát sự kiện
                 v
         Hệ thống bên ngoài
~~~

Ví dụ lớp điều phối:

~~~ts
interface CartRepository {
  load(cartId: string): Promise<CartState>;
  save(cartId: string, next: CartState): Promise<void>;
}

async function handleCartAction(
  repository: CartRepository,
  cartId: string,
  action: CartAction
): Promise<TransitionResult<CartState>> {
  const previous = await repository.load(cartId);
  const result = nextCart(previous, action);

  if (!result.ok) {
    return result; // Không ghi trạng thái mới khi sai nghiệp vụ.
  }

  if (result.state !== previous) {
    await repository.save(cartId, result.state);
  }

  return result;
}
~~~

Hàm `nextCart` vẫn có thể được gọi độc lập mà không truy cập database. `handleCartAction` chịu trách nhiệm I/O, còn quy tắc nghiệp vụ nằm trong hàm chuyển trạng thái.

**Giới hạn của ví dụ:** `load` hoặc `save` có thể thất bại và khiến `Promise` bị từ chối. Kết quả `TransitionResult` ở đây chỉ nói về **lỗi nghiệp vụ**, không mã hóa lỗi hạ tầng. Một ứng dụng đầy đủ nên quyết định chính sách xử lý timeout, retry và lỗi lưu trữ tại ranh giới I/O; có thể chuyển chúng sang `Result` riêng nếu phù hợp.

### Đừng đặt tác dụng phụ vào reducer

Ví dụ không nên làm:

~~~ts
// Không khuyến khích: vừa tính trạng thái vừa gửi yêu cầu ra ngoài.
function nextCartWithSideEffect(
  state: CartState,
  action: CartAction
): CartState {
  // fetch("/audit", { method: "POST", body: JSON.stringify(action) });
  return state;
}
~~~

Hàm này không thực sự biểu diễn đầy đủ việc cập nhật nghiệp vụ, đồng thời ẩn một tác dụng phụ có thể chạy lại khi người gọi thử tính trạng thái nhiều lần. Nếu có cơ chế phát lại, thử lại hoặc đánh giá lại hàm chuyển, yêu cầu I/O có nguy cơ bị gửi lặp.

Thay vì gửi thông báo ngay trong `transition`, có thể **trả về một mô tả hiệu ứng** hoặc một sự kiện miền kèm trạng thái mới; lớp điều phối quyết định thời điểm và chính sách gửi. Điều đó tách việc *quyết định cần làm gì* khỏi việc *thực hiện I/O*.

## 9. Đồng hồ, số ngẫu nhiên và phụ thuộc ẩn

Giả sử một trạng thái phiên làm việc cần lưu thời gian hoạt động cuối. Cách viết sau làm hàm phụ thuộc vào đồng hồ hệ thống:

~~~ts
type SessionState = Readonly<{
  lastActivityMs: number;
}>;

// Không thuần: cùng state nhưng gọi lúc khác có thể trả khác.
function touchImpure(state: SessionState): SessionState {
  return { lastActivityMs: Date.now() };
}
~~~

Có thể truyền thời gian như **đầu vào tường minh**:

~~~ts
type SessionAction = Readonly<{
  type: "activity";
  occurredAtMs: number;
}>;

function nextSession(
  state: SessionState,
  action: SessionAction
): SessionState {
  if (!Number.isFinite(action.occurredAtMs)) {
    return state; // Chính sách minh họa: bỏ qua mốc thời gian sai.
  }

  return {
    lastActivityMs: Math.max(
      state.lastActivityMs,
      action.occurredAtMs
    )
  };
}

// Lớp I/O quyết định thời điểm và tạo action.
const current: SessionState = { lastActivityMs: 1000 };
const next = nextSession(
  current,
  { type: "activity", occurredAtMs: 1500 }
);

console.log(next.lastActivityMs); // 1500
~~~

Với cùng trạng thái và sự kiện, kết quả nghiệp vụ luôn giống nhau. Nếu dùng số ngẫu nhiên để sinh mã, có thể chuyển một **mã đã sinh ở ranh giới** vào hành động, hoặc truyền một nguồn ngẫu nhiên được mô hình hóa rõ ràng. Không nên để sự phụ thuộc này ẩn trong reducer.

Trong hệ thống phân tán, “thời gian từ client” chưa chắc đáng tin; lớp biên phải quyết định lấy mốc thời gian từ nguồn được xác thực nào. Việc đưa thời gian vào tham số chỉ cải thiện **tính tường minh**, không tự giải quyết xác thực hoặc đồng bộ đồng hồ.

## 10. Bất biến không tự giải quyết cập nhật đồng thời

Hàm thuần giúp mỗi lần chuyển trạng thái **dễ suy luận**, nhưng không ngăn hai yêu cầu ghi đè nhau. Giả sử A và B cùng đọc giỏ hàng rỗng:

~~~text
A: load() -> S0  -> thêm SKU-A -> SA
B: load() -> S0  -> thêm SKU-B -> SB

A: save(SA)
B: save(SB)

Kết quả cuối có thể chỉ còn SKU-B: cập nhật của A bị mất.
~~~

Cả `nextCart(S0, actionA)` lẫn `nextCart(S0, actionB)` đều có thể thuần và đúng. Vấn đề nằm ở **cơ chế đọc-ghi chia sẻ** của kho dữ liệu.

Một giải pháp thường gặp là **optimistic concurrency control**:

1. Lấy trạng thái cùng một `version`.
2. Tính trạng thái mới bằng hàm chuyển thuần.
3. Ghi có điều kiện “chỉ cập nhật nếu `version` vẫn là phiên bản đã đọc”.
4. Nếu bị xung đột, đọc lại và quyết định thử lại hành động hoặc yêu cầu người dùng xử lý.

Điều kiện kiểm tra phiên bản phải được thực hiện **nguyên tử tại kho lưu trữ**, không chỉ là so sánh trong bộ nhớ ứng dụng. Tính thuần còn giúp phép chuyển dễ tính lại trên phiên bản mới, nhưng phải xem hành động có an toàn khi thử lại, có chứa tác dụng phụ ngoài không và trạng thái nghiệp vụ đã thay đổi thế nào.

**Lưu ý:** một thao tác đặt số lượng tuyệt đối có thể idempotent theo giá trị trong một snapshot; điều đó không có nghĩa thao tác ấy luôn phù hợp để tự động retry khi một người khác vừa thay đổi cùng sản phẩm.

## 11. Từ `S -> S` đến mô hình `State<S, A>`

Đôi khi một bước chuyển không chỉ cần trạng thái mới mà còn cần **trả một giá trị cho bước sau**. Ví dụ, đặt một mã thứ tự vừa cấp phát; bước kế tiếp cần mã đó và bộ đếm mới.

Mô hình trừu tượng:

\[
\operatorname{State}(S,A)=S\rightarrow(A,S).
\]

Trong TypeScript, một phép tính State nhận trạng thái `S` rồi trả cặp `[A, S]`: kết quả `A` và trạng thái mới.

~~~ts
type State<S, A> = (state: S) => readonly [A, S];

function pureState<S, A>(value: A): State<S, A> {
  return state => [value, state];
}

function flatMapState<S, A, B>(
  first: State<S, A>,
  next: (value: A) => State<S, B>
): State<S, B> {
  return initial => {
    const [value, updated] = first(initial);
    return next(value)(updated);
  };
}

function getState<S>(): State<S, S> {
  return state => [state, state];
}

function modifyState<S>(
  change: (state: S) => S
): State<S, void> {
  return state => [undefined, change(state)];
}
~~~

Ta có thể kết hợp hai phép mà không cần tự truyền trạng thái qua từng lời gọi:

~~~ts
type SequenceState = Readonly<{ nextId: number }>;

const advance = modifyState<SequenceState>(
  state => ({ nextId: state.nextId + 1 })
);

const advanceAndRead: State<SequenceState, SequenceState> =
  flatMapState(advance, () => getState<SequenceState>());

const [observed, afterAdvance] = advanceAndRead({ nextId: 4 });

console.log(observed.nextId);     // 5
console.log(afterAdvance.nextId); // 5
~~~

`flatMapState` **truyền trạng thái mới** của phép trước sang phép sau. Không cần dùng một biến toàn cục để giữ “trạng thái hiện tại”. Khi các hàm thành phần thuần, toàn bộ phép tính State cũng có thể được kiểm tra như một hàm thuần.

Đây là trực giác dẫn tới **State Monad**: `pureState` đưa một giá trị vào ngữ cảnh trạng thái mà không thay đổi nó; `flatMapState` kết hợp các phép tính có thể phụ thuộc vào kết quả trước và luân chuyển trạng thái. Trong sản phẩm thông thường, không nhất thiết phải dùng State Monad nếu một reducer rõ ràng đã đủ; mô hình trừu tượng hữu ích khi phải hợp thành nhiều phép tính vừa có kết quả vừa có trạng thái.

## 12. Reducer thuần không đồng nghĩa với event sourcing

Một hệ thống dùng `nextCart(state, action)` có thể tính lại trạng thái từ một chuỗi hành động. Nhưng **event sourcing** là một quyết định kiến trúc rộng hơn: lưu **chuỗi sự kiện miền đã xảy ra** làm nguồn dữ liệu chính, rồi dựng trạng thái hiện tại bằng cách áp dụng các sự kiện ấy.

Không phải danh sách `CartAction` nào cũng là event log:

- `setQuantity` từ UI có thể là **lệnh yêu cầu** thay đổi, còn sự kiện miền có thể là `QuantityChanged` sau khi đã kiểm tra và chấp nhận.
- Nếu lưu lịch sử, phải quyết định thứ tự, định danh sự kiện, version của schema, chính sách tái phát và xử lý sự kiện trùng.
- Nếu phát lại bằng hàm có I/O, các email, thanh toán hoặc thông báo có thể bị phát sinh lại không mong muốn.

Một reducer thuần **là thành phần có ích** cho event sourcing nhưng không tự động biến hệ thống thành event-sourced. Ở mức cơ bản, chỉ cần hiểu rằng **hành động là đầu vào**, **hàm chuyển là quy tắc nghiệp vụ** và **trạng thái mới là kết quả**.

## 13. Kiểm thử chuyển trạng thái có hệ thống

Ưu điểm rất thực tế của cách biểu diễn này là không cần khởi động UI hay database mới kiểm tra được quy tắc chuyển trạng thái. Có thể lập bảng các trường hợp:

| Trạng thái trước | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| Giỏ rỗng | Đặt `SKU-A` thành `2` | Một dòng `SKU-A: 2` |
| `SKU-A: 2` | Đặt `SKU-A` thành `3` | `SKU-A: 3`; dữ liệu cũ vẫn là `2` |
| `SKU-A: 3` | Đặt `SKU-A` thành `0` | Giỏ rỗng |
| Giỏ rỗng | `clear` | Giỏ vẫn rỗng |
| Giỏ rỗng | Đặt `SKU-A` thành `-1` | `INVALID_QUANTITY`; không có trạng thái mới |
| Giỏ rỗng | Đặt mã chỉ gồm dấu cách | `INVALID_SKU` |
| Giỏ rỗng | Không có hành động nào | Trạng thái không đổi |

Ví dụ mã kiểm tra đơn giản bằng TypeScript, không phụ thuộc framework:

~~~ts
const original: CartState = { lines: [] };

const invalidAction = nextCart(original, {
  type: "setQuantity",
  sku: "SKU-A",
  quantity: -1
});

console.log(invalidAction.ok); // false
console.log(original.lines.length); // 0

const changed = nextCart(original, {
  type: "setQuantity",
  sku: "SKU-A",
  quantity: 2
});

console.log(changed.ok); // true
console.log(original.lines.length); // 0

if (changed.ok) {
  console.log(changed.state.lines[0].quantity); // 2

  const unchanged = nextCart(changed.state, {
    type: "setQuantity",
    sku: "SKU-A",
    quantity: 2
  });

  console.log(unchanged.ok); // true
}
~~~

Một bộ kiểm thử đầy đủ còn nên xem **các tính chất tổng quát**:

- Sau mỗi hành động được chấp nhận, không có `sku` rỗng/trùng và mọi số lượng đều thuộc miền hợp lệ.
- Trạng thái truyền vào không bị sửa, kể cả khi hành động bị từ chối.
- Cùng dữ liệu đầu vào tạo cùng kết quả nghiệp vụ.
- Không hành động nào tương đương với giữ nguyên trạng thái.
- Thứ tự xử lý của chuỗi hành động được giữ nguyên.
- Các tác dụng phụ như lưu database và phát thông báo chỉ được thử ở lớp điều phối.

Có thể sử dụng **property-based testing** để sinh nhiều trạng thái/hành động hợp lệ và kiểm tra các bất biến; nhưng kiểm thử hữu hạn không thay thế suy luận hoặc chứng minh trên toàn miền.

## 14. Đánh đổi giữa bất biến và hiệu năng

Tạo trạng thái mới có thể phát sinh thêm cấp phát. Với mảng `N` dòng, việc tìm và cập nhật một dòng trong cài đặt `nextCart` có chi phí **O(N)** ở bước quét và có thể tạo mảng mới O(N) phần tử tham chiếu. Đối với giỏ hàng nhỏ, lợi ích rõ ràng của tính bất biến thường đáng giá; với bộ dữ liệu rất lớn, có thể cân nhắc:

- Dùng cấu trúc ánh xạ phù hợp để tra cứu nhanh hơn.
- Dùng cấu trúc bất biến bền vững có **structural sharing**.
- Gộp nhiều bước trong một hàm sở hữu bộ đệm thay đổi cục bộ rồi xuất snapshot bất biến ở ranh giới.
- Tránh lưu nhiều bản sao đầy đủ của trạng thái nếu không cần lịch sử.
- Chỉ tối ưu sau khi đã đo bộ nhớ và thời gian theo trường hợp sử dụng thực tế.

**Structural sharing** nghĩa là snapshot mới có thể dùng lại các phần không đổi của snapshot trước. Bất biến không bắt buộc sao chép sâu mọi đối tượng. Nhưng nếu một đối tượng được chia sẻ sau đó bị sửa, các snapshot cùng tham chiếu sẽ cùng bị ảnh hưởng; vì thế các thành phần dùng chung phải được quản lý theo quy tắc bất biến.

## 15. Các nhầm lẫn thường gặp

| Nhận định | Làm rõ |
| --- | --- |
| “Trạng thái bất biến nghĩa là ứng dụng không bao giờ đổi.” | Ứng dụng đi qua **nhiều giá trị trạng thái**, chỉ không sửa snapshot cũ. |
| “Một reducer phải có tác dụng phụ để cập nhật UI.” | Reducer tính dữ liệu; runtime/UI có thể quyết định áp dụng và render kết quả ở ranh giới. |
| “Cứ trả đối tượng mới là hàm thuần.” | Chưa đủ; hàm vẫn có thể đọc đồng hồ, mạng hoặc sửa biến chia sẻ. |
| “Hàm thuần giải quyết được cập nhật đồng thời.” | Chưa đủ; cần cơ chế đồng bộ hoặc ghi có điều kiện ở kho dữ liệu. |
| “Mỗi hành động phải thay đổi trạng thái.” | Hành động no-op có thể trả chính trạng thái cũ. |
| “`Readonly` làm đối tượng bất biến tại runtime.” | Không; đây chủ yếu là ràng buộc kiểu của TypeScript. |
| “Có thể đảo thứ tự các hành động nếu đều thuần.” | Không; chuyển trạng thái thường không giao hoán. |
| “Reducer và event sourcing là một.” | Không; event sourcing đòi thiết kế lưu và phát lại sự kiện miền. |
| “Bộ đếm hoặc tổng dẫn xuất bắt buộc được lưu trong state.” | Không; có thể tính từ dữ liệu nguồn để tránh bất nhất. |
| “State Monad chính là một biến toàn cục ẩn.” | Không; mô hình `S -> (A,S)` truyền trạng thái qua hàm và có thể thuần. |

## 16. Bài tập vận dụng

**Bài 1 — sửa code có mutation.** Cho hàm `function addOne(s: {count:number}) { s.count += 1; return s; }`. Viết lại thành `(s: Readonly<{count:number}>) => Readonly<{count:number}>` mà không sửa đầu vào. So sánh giá trị snapshot trước/sau.

**Bài 2 — mở rộng reducer.** Thêm hành động `decrease` vào `CounterAction`. Nếu hệ thống không cho phép `count` âm, nên trả lỗi, chặn ở `0` hay dùng một quy tắc khác? Hãy nêu rõ hợp đồng rồi cài đặt.

**Bài 3 — bất biến giỏ hàng.** Với `CartState` có `SKU-A: 3`, hãy áp dụng `setQuantity(SKU-A, 0)`. Vì sao kết quả đúng phải **xóa dòng** thay vì giữ `quantity: 0` theo hợp đồng đã đặt?

**Bài 4 — lỗi và trạng thái.** Giả sử `nextCart` nhận số lượng `1000`. Kiểu kết quả là gì? Trạng thái cũ có bị thay đổi không? Vì sao `TransitionResult` giúp người gọi tránh lưu một bản cập nhật không hợp lệ?

**Bài 5 — chuỗi hành động.** Bắt đầu từ giỏ rỗng. Áp dụng lần lượt các hành động `setQuantity(A,2)`, `setQuantity(B,1)`, `setQuantity(A,3)`, `setQuantity(B,0)`. Kết quả cuối là gì? Nếu đổi thứ tự của hai hành động cho A, kết quả có khác không?

**Bài 6 — thời gian là đầu vào.** Viết một phiên bản `nextSession` trả lỗi khi `occurredAtMs` không hợp lệ, thay vì im lặng bỏ qua. Giải thích vì sao `Date.now()` nên được gọi ở lớp tạo sự kiện chứ không trong hàm chuyển trạng thái.

**Bài 7 — dữ liệu dẫn xuất.** Một giỏ hàng lưu cả `lines` lẫn `totalUnits`. Hãy nêu một lỗi cập nhật có thể làm hai giá trị lệch nhau và đề xuất cách tính `totalUnits` dựa trên `lines`.

**Bài 8 — phụ thuộc dữ liệu với State Monad.** Với `State<S,A> = S -> [A,S]`, giải thích vai trò của cặp kết quả. Dùng `flatMapState` để tăng bộ đếm rồi đọc trạng thái mới mà không sửa biến toàn cục.

**Bài 9 — đồng thời.** Hai yêu cầu cùng đọc phiên bản giỏ `v7`, mỗi yêu cầu thêm một sản phẩm khác nhau. Vì sao việc cả hai dùng reducer thuần vẫn có nguy cơ mất cập nhật? Nêu cách dùng `expectedVersion` tại kho lưu trữ.

**Gợi ý đối chiếu:** Bài 1 trả `{...s,count:s.count+1}`. Bài 2 cần quy tắc nghiệp vụ tường minh; lỗi hoặc chặn đều có thể hợp lệ nếu đúng hợp đồng. Bài 3 `filter` loại dòng. Bài 4 `{ok:false,error:{code:"INVALID_QUANTITY",...}}`; snapshot cũ giữ nguyên. Bài 5 chỉ còn A với số lượng `3`, thay thứ tự sẽ làm A có số lượng `2`. Bài 6 thời gian được chọn bên ngoài và truyền làm dữ liệu. Bài 7 dùng `reduce` từ `lines`. Bài 8 `A` là kết quả, `S` là trạng thái mới. Bài 9 ghi có điều kiện theo version trong database và xử lý xung đột.

---

**Ghi nhớ:** Trong lập trình hàm, có thể xem cập nhật trạng thái là **một phép tính thuần từ trạng thái cũ và hành động đến trạng thái mới**. Điều này cho phép giữ snapshot cũ, kiểm thử độc lập, hợp thành các bước bằng fold và tách quy tắc nghiệp vụ khỏi I/O. Nếu một bước có thể thất bại, trả `Result` thay vì sửa nửa chừng; nếu bước vừa trả giá trị vừa truyền trạng thái, mô hình `State<S,A> = S -> (A,S)` là một mở rộng tự nhiên. Tính bất biến hỗ trợ suy luận, nhưng **đồng thời, lưu trữ, hủy tác vụ và tác dụng phụ vẫn cần được quản lý tại ranh giới hệ thống**.
