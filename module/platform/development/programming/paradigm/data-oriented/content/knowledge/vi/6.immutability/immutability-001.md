# Dữ liệu bất biến, tham chiếu không đổi và đối tượng không thể sửa

## Mục tiêu bài học

Trong lập trình, cụm từ “không đổi” thường được dùng cho nhiều ý nghĩa khác nhau. Một biến có thể không được gán lại nhưng đối tượng mà nó trỏ tới vẫn thay đổi. Một kiểu dữ liệu có thể đánh dấu thuộc tính là chỉ đọc trong TypeScript nhưng JavaScript ở runtime vẫn cho phép sửa. Một đối tượng có thể được đóng băng ở lớp ngoài trong khi các mảng và đối tượng lồng bên trong tiếp tục biến đổi.

**Data Oriented Programming** khuyến khích mô tả rõ hợp đồng dữ liệu, giảm trạng thái biến đổi và tách phép xử lý khỏi mô hình dữ liệu. Vì vậy, hiểu chính xác tính bất biến giúp ta xác định nơi được phép ghi, cách chia sẻ dữ liệu và cách tạo phiên bản mới mà không gây tác dụng phụ ngoài dự kiến.

Sau bài học, bạn có thể:

- Phân biệt **binding không đổi**, **tham chiếu không đổi**, **đối tượng bất biến** và **cấu trúc bất biến sâu**.
- Giải thích giới hạn của `const`, `Readonly<T>`, `readonly`, `Object.freeze` và bản sao nông.
- Viết phép biến đổi tạo dữ liệu mới, giữ nguyên đầu vào và chia sẻ an toàn những phần không thay đổi.
- Nhận biết các trường hợp đặc biệt như `Map`, `Set`, `Date` và `TypedArray`.
- Cân nhắc lợi ích về khả năng suy luận, kiểm thử và đọc đồng thời cùng chi phí sao chép, bộ nhớ và garbage collection.

## 1. Bốn khái niệm thường bị nhầm lẫn

Hãy bắt đầu bằng một đối tượng JavaScript đơn giản:

```ts
const order = {
  id: "O-401",
  quantity: 2,
};

order.quantity = 3; // Hợp lệ
// order = { id: "O-402", quantity: 1 }; // Lỗi: không gán lại const
```

Từ ví dụ này có thể phân biệt bốn khái niệm:

| Khái niệm | Điều gì không thay đổi? | Ví dụ |
| --- | --- | --- |
| **Binding không đổi** | Tên biến tiếp tục gắn với cùng giá trị/tham chiếu | `const order = ...` |
| **Tham chiếu không đổi** | Biến không trỏ sang đối tượng khác | `const current = order` |
| **Đối tượng bất biến** | Trạng thái quan sát được của đối tượng không thể bị sửa sau khi tạo | Một snapshot đơn hàng không cho phép thay số lượng |
| **Bất biến sâu** | Đối tượng và mọi cấu trúc con thuộc hợp đồng đều không thể bị sửa | Snapshot gồm đơn hàng, mảng dòng hàng và từng dòng hàng |

Trong JavaScript, đối tượng được truy cập thông qua tham chiếu. Khi gán một object sang biến khác, ta sao chép tham chiếu, không sao chép toàn bộ đối tượng:

```ts
const original = { quantity: 2 };
const alias = original;

console.log(original === alias); // true

alias.quantity = 5;
console.log(original.quantity); // 5
```

Hai tên biến cùng truy cập một đối tượng. Vì vậy, `const` chỉ cấm gán lại binding; nó không cấm sửa thuộc tính của đối tượng. Tương tự, một tham chiếu được giữ nguyên không có nghĩa trạng thái mà tham chiếu đó dẫn đến cũng bất biến.

Một cách diễn đạt chính xác hơn là:

- **Không đổi binding:** không thay biến đang trỏ đến đâu.
- **Không đổi đối tượng:** không thay trạng thái của đối tượng qua bất kỳ đường truy cập nào thuộc hợp đồng.
- **Không đổi snapshot:** mọi reader của snapshot quan sát cùng một phiên bản dữ liệu trong suốt thời gian sử dụng.

Đây là những hợp đồng khác nhau. Khi thiết kế API, cần nói rõ đang bảo vệ điều gì.

## 2. Vì sao trạng thái biến đổi gây khó suy luận?

Giả sử giao diện, báo cáo và chức năng xuất dữ liệu cùng nhận một đối tượng đơn hàng:

```ts
type Order = {
  id: string;
  status: "draft" | "paid";
  quantity: number;
};

const storedOrder: Order = {
  id: "O-401",
  status: "draft",
  quantity: 2,
};

const detailViewOrder = storedOrder;
const reportOrder = storedOrder;

// Một xử lý giao diện thay đổi dữ liệu trực tiếp.
detailViewOrder.quantity = 4;

console.log(reportOrder.quantity); // 4
```

Báo cáo nhìn thấy thay đổi dù nó không yêu cầu thay đổi. Nếu báo cáo được tính trước khi giao diện sửa dữ liệu, kết quả có thể khác với báo cáo tính sau đó. Khi có nhiều nơi cùng giữ tham chiếu, việc tìm nguyên nhân của một giá trị bất ngờ đòi hỏi truy vết tất cả nơi có quyền ghi.

Tính bất biến giúp thu hẹp câu hỏi: một phiên bản dữ liệu đã được tạo thì các reader có thể tin rằng nội dung của nó không tự đổi. Khi cần cập nhật, chương trình tạo một phiên bản mới và chuyển quyền sử dụng sang phiên bản đó.

```mermaid
flowchart TD
    A["Phiên bản Order v1"] --> B["UI đọc v1"]
    A --> C["Báo cáo đọc v1"]
    D["Lệnh cập nhật quantity"] --> E["Hàm biến đổi"]
    A --> E
    E --> F["Phiên bản Order v2"]
    F --> G["Reader mới đọc v2"]
```

Các reader đang dùng v1 vẫn có thể hoàn tất công việc với dữ liệu cũ. Reader bắt đầu sau cập nhật nhận v2. Điều này làm rõ thời điểm dữ liệu thay đổi và giảm các tác dụng phụ khó dự đoán.

Tuy nhiên, tính bất biến không tự giải quyết mọi vấn đề đồng thời. Nếu hai lệnh cùng dựa trên v1, cả hai có thể tạo ra các phiên bản khác nhau. Ứng dụng vẫn cần quy tắc hợp nhất, kiểm tra phiên bản, tuần tự hóa lệnh hoặc giao dịch ở nơi có thẩm quyền.

## 3. TypeScript biểu đạt ý định chỉ đọc như thế nào?

TypeScript cung cấp các modifier giúp trình biên dịch phát hiện nhiều thao tác ghi ngoài ý muốn.

### `const` chỉ cố định binding

```ts
const settings = { theme: "light" };
settings.theme = "dark"; // Hợp lệ
```

Nếu muốn thuộc tính không được gán lại qua kiểu đó, dùng `readonly`:

```ts
type Settings = {
  readonly theme: string;
};

const settings: Settings = { theme: "light" };
// settings.theme = "dark"; // Lỗi kiểm tra kiểu
```

Với mảng, `readonly T[]` hoặc `ReadonlyArray<T>` không cho gọi các phương thức sửa mảng qua tham chiếu đó:

```ts
const ids: readonly string[] = ["O-401", "O-402"];
// ids.push("O-403"); // Lỗi
// ids[0] = "O-999";  // Lỗi
```

Nhưng `readonly` thường chỉ có hiệu lực khi biên dịch. Nó không tự khóa đối tượng JavaScript ở runtime. Nếu một bí danh khác giữ kiểu mutable, bí danh đó vẫn có thể sửa cùng đối tượng:

```ts
type MutableProfile = { name: string };
type ReadonlyProfile = Readonly<MutableProfile>;

const mutable: MutableProfile = { name: "An" };
const reader: ReadonlyProfile = mutable;

// reader.name = "Bình"; // Lỗi qua reader
mutable.name = "Bình";   // Hợp lệ qua mutable
console.log(reader.name); // "Bình"
```

Vì vậy, kiểu chỉ đọc là một phần của hợp đồng API, không phải cơ chế cô lập bộ nhớ. Muốn dữ liệu thực sự ổn định, cần bảo đảm không có writer nào được phép sửa đối tượng đang chia sẻ, hoặc tạo bản sao riêng cho reader.

### `Readonly<T>` là nông

`Readonly<T>` làm các thuộc tính trực tiếp của T thành chỉ đọc. Nó không tự biến mọi đối tượng lồng nhau thành bất biến:

```ts
type Profile = {
  readonly id: string;
  readonly address: {
    city: string;
  };
};

const profile: Profile = {
  id: "U-01",
  address: { city: "Hà Nội" },
};

// profile.id = "U-02"; // Lỗi
profile.address.city = "Đà Nẵng"; // Hợp lệ
```

Nếu hợp đồng yêu cầu chỉ đọc sâu, có thể dùng kiểu đệ quy cho dữ liệu thuần:

```ts
type DeepReadonly<T> =
  T extends (...args: any[]) => any
    ? T
    : T extends readonly (infer U)[]
      ? readonly DeepReadonly<U>[]
      : T extends object
        ? { readonly [K in keyof T]: DeepReadonly<T[K]> }
        : T;

type ImmutableProfile = DeepReadonly<{
  id: string;
  address: { city: string };
  tags: string[];
}>;

const profile: ImmutableProfile = {
  id: "U-01",
  address: { city: "Hà Nội" },
  tags: ["reader"],
};

// profile.address.city = "Đà Nẵng"; // Lỗi kiểm tra kiểu
// profile.tags.push("writer");     // Lỗi kiểm tra kiểu
```

Đây là kiểu minh họa cho object và array thuần. Với `Map`, `Set`, `Date`, class có trạng thái nội bộ, hàm hoặc buffer, cần định nghĩa hợp đồng riêng. Một kiểu đệ quy tổng quát không thể tự suy ra mọi hành vi biến đổi ẩn bên trong các kiểu đó.

## 4. Khóa đối tượng ở runtime: `Object.freeze`

Nếu cần ngăn sửa thuộc tính trực tiếp tại runtime, JavaScript có `Object.freeze`:

```ts
"use strict";

const config = Object.freeze({
  retries: 3,
  mode: "safe",
});

// config.retries = 5; // TypeError trong strict mode
```

Đối tượng được freeze không cho thêm thuộc tính, xóa thuộc tính hoặc thay đổi các thuộc tính dữ liệu đã bị khóa. Với mảng, các thao tác thay đổi như gán phần tử, `push` hoặc `pop` cũng không thể thực hiện thành công.

Điểm quan trọng là `Object.freeze` chỉ **đóng băng nông**:

```ts
"use strict";

const order = Object.freeze({
  id: "O-402",
  customer: {
    name: "Lan",
  },
});

order.customer.name = "Mai"; // Vẫn sửa được
console.log(order.customer.name); // "Mai"
```

Lớp ngoài của `order` bị đóng băng, nhưng `customer` là một đối tượng khác và chưa bị đóng băng. Nếu reader có thể truy cập đối tượng con, trạng thái quan sát được của toàn bộ cấu trúc vẫn có thể thay đổi.

### Đóng băng sâu có điều kiện

Có thể viết hàm đệ quy để freeze object và array thuần, nhưng phải giới hạn rõ miền dữ liệu. Ví dụ dưới đây xử lý object có prototype thông thường hoặc null và array; nó từ chối class instance, accessor và các kiểu built-in thay vì giả vờ khóa được trạng thái nội bộ của chúng:

```ts
function deepFreezePlain(
  value: unknown,
  seen = new WeakSet<object>()
): void {
  if (typeof value === "function") {
    throw new TypeError("Không hỗ trợ function trong dữ liệu snapshot");
  }
  if (value === null || typeof value !== "object") return;

  const object = value as object;
  if (seen.has(object)) return;

  const prototype = Object.getPrototypeOf(object);
  const isArray = Array.isArray(object);
  if (!isArray && prototype !== Object.prototype && prototype !== null) {
    throw new TypeError("Chỉ hỗ trợ object thuần và array");
  }

  seen.add(object);

  for (const key of Reflect.ownKeys(object)) {
    const descriptor = Object.getOwnPropertyDescriptor(object, key);
    if (!descriptor || !("value" in descriptor)) {
      throw new TypeError("Không hỗ trợ accessor trong dữ liệu snapshot");
    }
    deepFreezePlain(descriptor.value, seen);
  }

  Object.freeze(object);
}

const snapshot = {
  id: "O-403",
  lines: [{ sku: "P-01", quantity: 2 }],
};

deepFreezePlain(snapshot);
// snapshot.lines[0].quantity = 5; // Không thể sửa ở runtime
```

Hàm dùng `WeakSet` để tránh lặp vô hạn khi cấu trúc có tham chiếu vòng. Nó chỉ phù hợp với hợp đồng dữ liệu thuần đã nêu. Nếu dữ liệu chứa `Map`, `Set`, `Date`, `TypedArray`, class instance hoặc accessor, cần xử lý theo kiểu cụ thể hoặc chuyển chúng sang một dạng snapshot thuần trước khi freeze.

Không nên mặc định gọi deep freeze trên mọi object trong ứng dụng. Việc duyệt đệ quy có chi phí theo số lượng đối tượng và thuộc tính; cấu trúc lớn hoặc được tạo thường xuyên có thể chịu thêm chi phí đáng kể. Trong nhiều hệ thống, kiểm soát quyền ghi qua API và tạo snapshot có chủ đích là đủ.

### Phân biệt freeze, seal và preventExtensions

| Cơ chế | Thêm thuộc tính mới | Xóa thuộc tính | Gán lại thuộc tính hiện có |
| --- | --- | --- | --- |
| `Object.preventExtensions` | Không | Có thể | Có thể nếu writable |
| `Object.seal` | Không | Không | Có thể nếu writable |
| `Object.freeze` | Không | Không | Không với thuộc tính dữ liệu đã freeze |

Các cơ chế này áp dụng cho object ở mức nông. Chúng kiểm soát hình dạng và descriptor của object, không tự biến các tài nguyên hoặc trạng thái nội bộ được tham chiếu thành bất biến.

## 5. Tạo phiên bản mới thay vì sửa dữ liệu đầu vào

Một phép biến đổi theo hướng bất biến nhận dữ liệu cũ và trả dữ liệu mới. Hàm không sửa object do bên gọi sở hữu.

Dùng ví dụ đơn hàng:

```ts
type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  status: "draft" | "paid";
  lines: readonly OrderLine[];
}>;

function withLineQuantity(
  order: Order,
  lineId: string,
  nextQuantity: number
): Order {
  if (!Number.isSafeInteger(nextQuantity) || nextQuantity <= 0) {
    throw new Error("Số lượng phải là số nguyên dương an toàn");
  }

  let found = false;
  const nextLines = order.lines.map((line) => {
    if (line.lineId !== lineId) return line;
    found = true;
    return { ...line, quantity: nextQuantity };
  });

  if (!found) throw new Error("Không tìm thấy dòng hàng");

  return {
    ...order,
    lines: nextLines,
  };
}

const orderV1: Order = {
  id: "O-404",
  status: "draft",
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const orderV2 = withLineQuantity(orderV1, "L-1", 4);

console.log(orderV1.lines[0].quantity); // 2
console.log(orderV2.lines[0].quantity); // 4
console.log(orderV1 === orderV2); // false
console.log(orderV1.lines === orderV2.lines); // false
console.log(orderV1.lines[1] === orderV2.lines[1]); // true
```

Hàm tạo một object đơn mới, một mảng dòng mới và object mới cho dòng được cập nhật. Dòng không thay đổi được chia sẻ theo tham chiếu. Vì `OrderLine` được khai báo chỉ đọc trong hợp đồng, các bên nhận không được sửa dòng được chia sẻ.

Cách này có ba lợi ích:

1. **Lịch sử rõ ràng:** v1 vẫn giữ số lượng cũ; v2 thể hiện kết quả sau cập nhật.
2. **So sánh dễ dàng:** có thể xác định phiên bản nào được truyền vào một phép tính hoặc một lần render.
3. **Chia sẻ an toàn:** chỉ phần thay đổi cần cấp phát mới, các phần bất biến còn lại có thể được dùng chung.

### Cập nhật một phần tử trong mảng

Với thao tác thêm, lọc hoặc thay thế, có thể tạo mảng mới:

```ts
const added = [...orderV1.lines, {
  lineId: "L-3",
  sku: "P-03",
  quantity: 1,
  unitPriceVnd: 90_000,
}];

const withoutLine = orderV1.lines.filter((line) => line.lineId !== "L-1");

const replaced = orderV1.lines.map((line) =>
  line.lineId === "L-1"
    ? { ...line, quantity: 5 }
    : line
);
```

Các phép toán này không sửa mảng ban đầu. Tuy nhiên, spread và `filter` chỉ tạo mảng mới; những object phần tử được giữ lại vẫn dùng chung. Đó là hành vi mong muốn nếu các phần tử đó bất biến theo hợp đồng.

Với object lồng nhau, cần tạo bản sao ở đúng đường dẫn thay đổi. Ví dụ cập nhật địa chỉ khách hàng:

```ts
const nextState = {
  ...state,
  order: {
    ...state.order,
    customer: {
      ...state.order.customer,
      address: {
        ...state.order.customer.address,
        city: "Đà Nẵng",
      },
    },
  },
};
```

Chỉ các object trên đường dẫn từ state đến `city` được tạo mới. Các nhánh khác được chia sẻ. Nếu một nhánh được chia sẻ vẫn có writer mutable, nó có thể làm nhiều phiên bản bị thay đổi; structural sharing chỉ an toàn khi những phần dùng chung thực sự không bị sửa.

## 6. Structural sharing và persistent data structures

Sao chép toàn bộ cây dữ liệu mỗi khi cập nhật thường tốn kém. **Structural sharing** là kỹ thuật tạo các node mới ở nơi thay đổi và tái sử dụng những node không đổi.

Ví dụ, một đơn có hàng nghìn dòng nhưng chỉ sửa một dòng. Ta không nhất thiết phải clone sâu tất cả các dòng. Có thể tạo mảng mới và một object dòng mới, giữ nguyên tham chiếu của các dòng khác như ví dụ trên.

**Persistent data structure** là cấu trúc dữ liệu giữ lại được các phiên bản cũ sau khi cập nhật. Cấu trúc thường sử dụng cây hoặc trie để chia sẻ nhánh không thay đổi, nhờ vậy cập nhật có thể tránh sao chép toàn bộ tập dữ liệu. Các thư viện immutable collections triển khai các chiến lược khác nhau; cần xem đặc tính của thư viện thay vì cho rằng mọi thao tác đều O(1).

| Cách cập nhật | Công việc điển hình | Đặc điểm |
| --- | --- | --- |
| Sao chép mảng bằng spread | O(n) phần tử được duyệt và sao chép tham chiếu | Đơn giản, phù hợp mảng vừa/nhỏ |
| Map/filter | Thường O(n) cho một lượt duyệt | Dễ đọc và tạo mảng mới |
| Copy-on-write theo đường dẫn | Tạo object/array ở các cấp bị ảnh hưởng | Chia sẻ phần không đổi |
| Persistent tree/trie | Cập nhật các node trên đường dẫn | Có thể hiệu quả với collection lớn, đổi lại cấu trúc và API phức tạp hơn |
| Sửa buffer riêng tại chỗ | Chỉ ghi vùng cần thay đổi | Hiệu quả khi quyền sở hữu độc quyền được bảo đảm |

Không có cấu trúc nào luôn tối ưu. Với một mảng vài chục phần tử, spread thường dễ hiểu và đủ nhanh. Với một collection cực lớn cập nhật thường xuyên, cần đo chi phí tạo phiên bản và cân nhắc cấu trúc persistent phù hợp.

### So sánh bằng identity

Trong nhiều ứng dụng, identity giúp phát hiện phần nào thực sự thay đổi:

```ts
const oldState = {
  user: { id: "U-01", name: "An" },
  settings: { theme: "light" },
};

const newState = {
  ...oldState,
  user: { ...oldState.user, name: "Bình" },
};

console.log(oldState === newState); // false
console.log(oldState.user === newState.user); // false
console.log(oldState.settings === newState.settings); // true
```

Một reader có thể giữ nguyên kết quả xử lý cho `settings` nếu identity của nhánh đó không đổi và hợp đồng bảo đảm nó bất biến. Đây là một trong những lý do các hệ thống state management và giao diện thường khuyến khích cập nhật bất biến có kiểm soát.

Identity chỉ là tín hiệu đáng tin khi không có ai sửa lén object cũ. Nếu một object bị thay đổi tại chỗ nhưng identity giữ nguyên, cơ chế so sánh nông có thể kết luận sai rằng dữ liệu không thay đổi.

## 7. Những kiểu dữ liệu cần lưu ý riêng

Không phải object JavaScript nào cũng được bảo vệ chỉ bằng `Object.freeze`.

### `Map` và `Set`

```ts
const scores = new Map<string, number>();
scores.set("An", 10);

Object.freeze(scores);
scores.set("Bình", 20); // Vẫn thêm được phần tử
console.log(scores.size); // 2
```

`Map` và `Set` giữ dữ liệu trong internal slots. Freeze object không chặn các phương thức `set`, `add`, `delete` hay `clear`. TypeScript có `ReadonlyMap` và `ReadonlySet` để biểu đạt API chỉ đọc, nhưng một bí danh `Map`/`Set` khác vẫn có thể sửa cùng cấu trúc.

Một cách bảo vệ là giữ collection mutable bên trong module và chỉ cung cấp các thao tác đọc hoặc snapshot được tạo riêng. Nếu snapshot trả về một `Map` mới, cần nhớ các object làm key/value vẫn có thể được chia sẻ theo tham chiếu.

### `Date`

`Date` có các phương thức thay đổi trạng thái như `setTime`, `setFullYear`. Đóng băng object Date không ngăn các phương thức đó thay đổi giá trị thời gian nội bộ. Một hợp đồng an toàn hơn có thể lưu thời điểm dưới dạng số timestamp hoặc chuỗi ISO đã chuẩn hóa, rồi tạo Date mới khi cần thao tác.

### `TypedArray` và `ArrayBuffer`

Các phần tử của `TypedArray` có thể được ghi qua chỉ số. Nhiều view có thể chia sẻ cùng một `ArrayBuffer`. `subarray()` tạo view dùng chung vùng nhớ, trong khi `slice()` tạo bản sao các phần tử. Với typed array có phần tử, `Object.freeze` thường ném `TypeError`; không nên dùng nó như một cách đóng băng buffer số.

Trong xử lý dữ liệu hiệu năng cao, việc sửa một buffer riêng có thể là lựa chọn đúng. Hãy xác định rõ owner, vùng chỉ số được phép ghi, thời điểm buffer được công bố cho reader và cách đồng bộ nếu có nhiều worker. Bất biến có thể được bảo đảm ở ranh giới API hoặc theo từng giai đoạn xử lý, ngay cả khi một vùng làm việc nội bộ được cập nhật tại chỗ.

### Object có hành vi hoặc tài nguyên bên ngoài

Class instance có thể chứa trạng thái ẩn, getter/setter hoặc tài nguyên như socket, file handle. Đóng băng các thuộc tính không làm cho tài nguyên bên ngoài trở thành bất biến. Với loại dữ liệu này, nên thiết kế API lệnh và quyền sở hữu rõ ràng, hoặc chuyển thành snapshot thuần để chia sẻ.

## 8. Khi nào bất biến đặc biệt hữu ích?

| Tình huống | Lợi ích | Cách áp dụng |
| --- | --- | --- |
| Nhiều component cùng đọc trạng thái | Reader không thấy thay đổi ngoài ý muốn | Chia sẻ snapshot bất biến |
| Tính toán cần kiểm thử lặp lại | Cùng đầu vào tạo cùng kết quả | Hàm thuần, không sửa đối số |
| Cần giữ lịch sử hoặc undo/redo | Phiên bản trước còn nguyên | Tạo state mới và giữ tham chiếu phiên bản cũ |
| Xử lý bất đồng bộ | Reader có thể hoàn tất trên snapshot ổn định | Chụp phiên bản tại lúc bắt đầu tác vụ |
| Cache hoặc memoization | Identity và nội dung ổn định giúp tái sử dụng kết quả | Dùng structural sharing và khóa cache phù hợp |
| Gửi dữ liệu qua ranh giới worker/module | Hợp đồng quyền ghi dễ xác định hơn | Snapshot hoặc thông điệp dữ liệu độc lập |

Bất biến không có nghĩa mọi dữ liệu phải được sao chép trước khi đọc. Nếu một buffer được một tác vụ sở hữu độc quyền, cập nhật tại chỗ bên trong tác vụ có thể an toàn và hiệu quả. Trước khi công bố buffer cho các reader khác, ứng dụng có thể kết thúc pha ghi và chuyển sang pha chỉ đọc.

Trong kiến trúc ECS, các system có thể được phân lịch để một system ghi component trong pha cập nhật, sau đó các system khác đọc dữ liệu ở pha tiếp theo. Điều này tạo ra một hợp đồng biến đổi theo giai đoạn. Với batch processing, mỗi batch có thể sở hữu một vùng đầu ra riêng rồi hợp nhất kết quả sau khi hoàn thành. Những thiết kế này hạn chế xung đột mà không bắt buộc mọi phép toán nội bộ đều phải cấp phát object mới.

Với **SIMD (Single Instruction, Multiple Data)**, một phép tính có thể xử lý nhiều phần tử số trong các lane cùng lúc. Một pipeline có thể giữ các cột đầu vào ổn định cho nhiều reader và ghi kết quả vector hóa vào một buffer đầu ra riêng. Nếu chọn tính tại chỗ để giảm cấp phát, cần bảo đảm tác vụ có quyền ghi độc quyền trên vùng dữ liệu đó và không có reader nào đang cần phiên bản cũ. SIMD làm tăng thông lượng phép tính; nó không tự cung cấp tính bất biến hay giải quyết quyền sở hữu buffer.

## 9. Chi phí và giới hạn của cách tiếp cận bất biến

Tính bất biến cải thiện khả năng suy luận nhưng có thể tăng chi phí:

- **Cấp phát:** tạo object và array mới làm tăng số lượng allocation.
- **Sao chép:** spread hoặc `map` trên mảng lớn cần duyệt phần tử, dù phần tử chỉ là tham chiếu.
- **Garbage collection:** nhiều phiên bản tạm thời có thể làm tăng áp lực thu gom bộ nhớ.
- **Bộ nhớ giữ lại:** nếu ứng dụng giữ nhiều snapshot cũ, các nhánh được chia sẻ vẫn còn sống cho tới khi không còn tham chiếu.
- **Độ phức tạp cập nhật:** với cấu trúc lồng sâu, việc tạo object mới theo đường dẫn có thể dài dòng nếu không có helper hoặc thư viện phù hợp.
- **Ranh giới mutable:** tích hợp với API, thư viện hoặc buffer vốn mutable vẫn cần quy tắc chuyển đổi và quyền sở hữu.

Một cách cân bằng là phân chia vòng đời:

1. Nhận dữ liệu bên ngoài và kiểm tra hợp đồng.
2. Chuẩn hóa thành snapshot có thể chia sẻ cho reader.
3. Xử lý lệnh bằng hàm biến đổi, tạo phiên bản mới hoặc ghi vào vùng riêng được sở hữu độc quyền.
4. Kiểm tra bất biến và công bố phiên bản mới.
5. Dọn các snapshot cũ khi không còn reader cần chúng.

Không cần deep clone mỗi lần đọc. Cũng không cần freeze toàn bộ object trong production nếu hợp đồng và quyền sở hữu đã được thực thi ở một ranh giới đáng tin cậy. Hãy chọn mức bảo vệ phù hợp với rủi ro và chi phí.

## 10. Kiểm chứng tính bất biến

Một phép kiểm thử tốt phải kiểm tra cả **kết quả mới** và **đầu vào cũ**:

```ts
const original: Order = {
  id: "O-405",
  status: "draft",
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const updated = withLineQuantity(original, "L-1", 3);

if (original.lines[0].quantity !== 2) {
  throw new Error("Hàm đã làm thay đổi đầu vào");
}
if (updated.lines[0].quantity !== 3) {
  throw new Error("Phiên bản mới có số lượng sai");
}
if (original === updated || original.lines === updated.lines) {
  throw new Error("Cấu trúc được cập nhật phải có identity mới");
}
if (original.lines[1] !== updated.lines[1]) {
  throw new Error("Ví dụ này mong đợi chia sẻ dòng không thay đổi");
}
```

Các trường hợp nên bổ sung:

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Cập nhật một dòng hợp lệ | Tạo phiên bản mới, đầu vào giữ nguyên |
| Mã dòng không tồn tại | Báo lỗi, không tạo kết quả cập nhật |
| Số lượng bằng 0, âm hoặc không nguyên | Bị từ chối |
| Danh sách rỗng | Trả phiên bản phù hợp hoặc báo lỗi theo hợp đồng |
| Thay đổi một object con | Các phiên bản cũ không bị ảnh hưởng |
| Dòng không thay đổi | Có thể giữ identity cũ nếu chính sách structural sharing cho phép |
| `Map` hoặc `TypedArray` được chia sẻ | Xác minh writer không thể thay đổi dữ liệu reader đang dùng |
| Hai lệnh cùng dựa trên một phiên bản | Có quy tắc phát hiện xung đột hoặc hợp nhất |

Có thể kiểm tra freeze ở runtime bằng `Object.isFrozen`, nhưng kiểm tra một object ngoài cùng không chứng minh toàn bộ cấu trúc đã được đóng băng sâu. Cần kiểm tra theo hợp đồng của từng kiểu dữ liệu, đồng thời tránh xem kiểm thử là cơ chế thay thế cho quyền sở hữu rõ ràng.

## 11. Bài tập tự luyện

1. **Phân biệt binding và object:** giải thích vì sao `const user = { name: "An" }` vẫn cho phép sửa `user.name`, nhưng không cho gán lại `user`.
2. **Tìm điểm hở của readonly:** cho `type State = Readonly<{ profile: { name: string } }>`. Xác định phép gán nào bị TypeScript từ chối và phép gán nào còn hợp lệ.
3. **Sửa hàm mutable:** viết lại hàm thay số lượng dòng hàng sao cho trả về object mới, không sửa input và giữ tham chiếu của các dòng không đổi.
4. **Đánh giá deep freeze:** giải thích vì sao `Object.freeze(new Map())` không ngăn `set`, và vì sao một `TypedArray` cần hợp đồng buffer riêng.
5. **Chọn chiến lược:** một ứng dụng xử lý hàng chục triệu giá trị số trong vòng lặp nóng. Hãy đề xuất cách sở hữu buffer, pha ghi, pha đọc và thời điểm công bố snapshot. Nêu phép đo cần có trước khi quyết định sao chép hay cập nhật tại chỗ.

## Ghi nhớ

**Bất biến là hợp đồng về trạng thái quan sát được, không đơn giản là một từ khóa.** `const` giữ binding, `readonly` giúp trình biên dịch kiểm tra quyền ghi, `Object.freeze` khóa thuộc tính nông ở runtime, còn bất biến sâu đòi hỏi kiểm soát mọi cấu trúc con và mọi đường tham chiếu có thể sửa dữ liệu. Tạo phiên bản mới và chia sẻ cấu trúc không đổi giúp reader suy luận dễ hơn; với buffer lớn hoặc xử lý theo lô, có thể dùng vùng mutable riêng rồi công bố khi hoàn tất. Hãy chọn mức bất biến theo hợp đồng, quyền sở hữu và phép đo hiệu năng của hệ thống.
