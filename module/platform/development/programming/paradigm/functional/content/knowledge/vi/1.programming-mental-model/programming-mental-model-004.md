# Bản đồ thuật ngữ: hàm thuần, bất biến, hàm bậc cao và hợp thành

Trong lập trình hàm (*functional programming* — FP), chương trình được nhìn như các phép biến đổi **giá trị đầu vào thành giá trị đầu ra**. Bốn thuật ngữ xuất hiện thường xuyên nhất là **hàm thuần** (*pure function*), **dữ liệu bất biến** (*immutability*), **hàm bậc cao** (*higher-order function*) và **hợp thành hàm** (*function composition*). Chúng giải quyết các vấn đề khác nhau nhưng hỗ trợ nhau khi thiết kế chương trình dễ suy luận, kiểm thử và thay đổi.

Bài này thuộc chương **Mô hình tư duy** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu các khái niệm ở cấp độ mô hình ngôn ngữ, nhận diện tác dụng phụ và biết khi nào nên áp dụng phong cách hàm; các ví dụ TypeScript chỉ là phương tiện minh họa, không yêu cầu dùng một framework cụ thể.

## 1. Bản đồ tổng quan

| Khái niệm | Câu hỏi cốt lõi | Vai trò | Dấu hiệu thường gặp |
| --- | --- | --- | --- |
| **Hàm thuần** (*pure function*) | Gọi hàm này có thể làm thay đổi thế giới bên ngoài hoặc phụ thuộc trạng thái ẩn không? | Giữ phép tính có thể dự đoán từ đầu vào | Hàm chỉ nhận tham số, tính toán và trả kết quả; không sửa dữ liệu dùng chung |
| **Bất biến** (*immutability*) | Sau khi tạo một giá trị, ta có sửa chính giá trị đó không? | Giảm rủi ro thay đổi trạng thái ngoài ý muốn | Tạo bản sao/giá trị mới thay vì sửa đối tượng hiện có |
| **Hàm bậc cao** (*higher-order function*, HOF) | Hàm có nhận một hàm hoặc trả về một hàm khác không? | Biến hành vi thành giá trị có thể truyền và tái sử dụng | `map`, `filter`, `reduce`, hàm tạo điều kiện lọc |
| **Hợp thành** (*composition*) | Có thể nối đầu ra của bước này vào đầu vào của bước sau không? | Xây xử lý lớn từ các biến đổi nhỏ | `f(g(x))`, `compose(f, g)`, các pipeline |

```mermaid
flowchart LR
    I[Giá trị đầu vào] --> P[Hàm thuần: tính toán]
    M[Dữ liệu bất biến: tránh sửa giá trị chia sẻ] -. hỗ trợ suy luận .-> P
    P --> H[Hàm bậc cao: tái sử dụng cách biến đổi]
    H --> C[Hợp thành: ghép các bước]
    C --> O[Giá trị đầu ra]
    E[Tác dụng phụ: I/O, thời gian, trạng thái ngoài] -. xử lý tại ranh giới .-> O
```

**Phân biệt ngay từ đầu:** đây là bốn thuộc tính/kỹ thuật, không phải bốn tên gọi của cùng một thứ. Một hàm có thể là hàm bậc cao nhưng không thuần; một hàm thuần có thể dùng phép tính thông thường mà không cần `map`; dữ liệu bất biến giúp giữ tính thuần nhưng không phải điều kiện duy nhất để một hàm được xem là thuần.

## 2. Hàm thuần (*pure function*)

Một hàm thuần có hai đặc điểm quan trọng:

1. **Kết quả chỉ phụ thuộc vào các đầu vào được cung cấp**, trong cùng ngữ cảnh ngữ nghĩa; cùng đầu vào thì thu được cùng kết quả.
2. **Không gây tác dụng phụ quan sát được từ bên ngoài** (*observable side effect*): không thay đổi biến toàn cục, đối tượng dùng chung, file, cơ sở dữ liệu, giao diện hay gửi yêu cầu mạng khi đang tính toán.

Nhờ vậy, một lời gọi hàm có thể được suy luận như một giá trị. Đây là ý tưởng **tính thay thế bằng giá trị** (*referential transparency*): nếu `double(4)` luôn cho `8` và không làm gì khác, ta có thể thay lời gọi đó bằng `8` mà không đổi ý nghĩa của phần tính toán.

```ts
// Thuần: đầu vào quyết định toàn bộ kết quả.
const double = (value: number): number => value * 2;

double(4); // 8
double(4); // vẫn là 8, không làm thay đổi trạng thái bên ngoài
```

So sánh với một hàm dựa vào trạng thái ẩn:

```ts
let taxRate = 0.1;

// Không thuần: kết quả phụ thuộc taxRate ở bên ngoài.
const calculateTotal = (price: number): number =>
  price * (1 + taxRate);

calculateTotal(100); // 110
taxRate = 0.2;
calculateTotal(100); // 120, dù tham số vẫn là 100

// Phiên bản thuần: mọi yếu tố ảnh hưởng kết quả thành đầu vào.
const calculateTotalPure = (
  price: number,
  rate: number
): number => price * (1 + rate);

calculateTotalPure(100, 0.2); // 120
```

Tác dụng phụ thường gặp là `console.log`, `Date.now()`, `Math.random()`, đọc/ghi file, truy vấn mạng và cập nhật biến hoặc đối tượng mà nơi khác có thể quan sát. Chúng không nhất thiết là việc xấu: ứng dụng thực tế phải giao tiếp với thế giới bên ngoài. Vấn đề thiết kế là **làm rõ nơi tác dụng phụ diễn ra**, để phần tính toán bên trong vẫn dễ kiểm soát.

Một hàm thuần vẫn có thể dùng biến cục bộ, vòng lặp, hoặc tạo rồi thay đổi một cấu trúc tạm **chỉ thuộc phạm vi lời gọi hàm**, miễn là sự thay đổi đó không lộ ra như tác dụng phụ và kết quả vẫn do đầu vào quyết định. Vì thế, “hàm thuần” nói về **hành vi có thể quan sát**, không đơn giản là cấm tất cả câu lệnh gán.

**Lợi ích trực tiếp:** dễ viết kiểm thử theo cặp đầu vào–đầu ra, dễ tái sử dụng, ít phụ thuộc thứ tự gọi và thuận tiện khi tách phần tính toán ra khỏi các thao tác I/O. Tính thuần không tự động bảo đảm chương trình nhanh hơn hay không có lỗi logic.

## 3. Dữ liệu bất biến (*immutability*)

**Bất biến** nghĩa là khi muốn biểu diễn một trạng thái khác, ta tạo **giá trị mới** thay vì sửa giá trị hiện có. Điều này đặc biệt có ích khi nhiều phần chương trình cùng giữ tham chiếu tới một cấu trúc dữ liệu.

```ts
const scores = [7, 8];

// Thay đổi mảng hiện có; nơi khác tham chiếu scores sẽ thấy thay đổi.
scores.push(9);

// Phong cách bất biến: tạo mảng khác.
const originalScores: readonly number[] = [7, 8];
const nextScores = [...originalScores, 9];

// originalScores: [7, 8]
// nextScores:     [7, 8, 9]
```

Cần phân biệt **gán lại biến** với **thay đổi đối tượng**. Trong JavaScript/TypeScript, `const` chặn việc gán lại tên biến, nhưng **không làm đối tượng hoặc mảng trở nên bất biến**:

```ts
const account = { name: "An" };
account.name = "Bình"; // Hợp lệ trong JavaScript dù account là const.
```

`readonly` của TypeScript giúp chặn một số thao tác sửa ở thời điểm kiểm tra kiểu; nó **không tự đóng băng dữ liệu khi chạy**. `Object.freeze` có tác dụng ở runtime nhưng chỉ đóng băng **một lớp** nếu không xử lý các đối tượng lồng nhau. Tương tự, cú pháp spread (`...`) chỉ sao chép nông (*shallow copy*).

Ví dụ thay đổi an toàn một thuộc tính lồng nhau:

```ts
type Settings = Readonly<{
  userId: string;
  preferences: Readonly<{
    theme: "light" | "dark";
    language: string;
  }>;
}>;

const changeTheme = (
  settings: Settings,
  theme: "light" | "dark"
): Settings => ({
  ...settings,
  preferences: {
    ...settings.preferences,
    theme
  }
});

const before: Settings = {
  userId: "u-1",
  preferences: { theme: "light", language: "vi" }
};

const after = changeTheme(before, "dark");
// before.preferences.theme === "light"
// after.preferences.theme  === "dark"
```

Ở đây, `before` vẫn giữ giá trị cũ và `after` mang giá trị mới; phần `preferences` được sao chép rõ ràng. Nếu chỉ sao chép đối tượng ngoài mà sau đó sửa đối tượng lồng bên trong, hai cấu trúc vẫn có thể cùng trỏ đến một giá trị và gây thay đổi ngoài ý muốn.

**Quan hệ với hàm thuần:** dữ liệu bất biến làm việc viết hàm thuần dễ hơn, vì hàm không làm biến đổi đầu vào mà phần khác đang dùng. Tuy nhiên, `Object.freeze` không biến một hàm gọi API thành hàm thuần; ngược lại, một hàm có thể thuần dù dùng cấu trúc tạm có thể thay đổi mà không chia sẻ ra ngoài.

**Đánh đổi:** sao chép dữ liệu lớn có thể tốn thời gian và bộ nhớ. Khi cần cập nhật nhiều lần, có thể dùng cấu trúc dữ liệu chia sẻ phần không đổi (*structural sharing*), gom thay đổi trong phạm vi cục bộ hoặc chọn chiến lược phù hợp với yêu cầu hiệu năng.

## 4. Hàm bậc cao (*higher-order function*)

Trong FP, **hàm cũng là giá trị**: ta có thể lưu nó trong biến, truyền nó làm tham số hoặc trả nó từ một hàm khác. Hàm nào **nhận hàm làm đối số hoặc trả về hàm** là hàm bậc cao.

```ts
const atLeast = (minimum: number) =>
  (value: number): boolean => value >= minimum;

const numbers = [3, 12, 7, 20];
const largeNumbers = numbers.filter(atLeast(10));

// largeNumbers: [12, 20]
```

Ví dụ có hai lớp hàm bậc cao:

- `atLeast` **trả về một hàm** kiểm tra ngưỡng; hàm được trả về giữ giá trị `minimum` thông qua *closure*.
- `filter` **nhận một hàm** điều kiện và gọi nó cho từng phần tử để tạo mảng kết quả.

Ba hàm bậc cao thường gặp trên mảng:

| Hàm | Mục đích | Ví dụ đầu vào → đầu ra |
| --- | --- | --- |
| `map(transform)` | Biến đổi từng phần tử, giữ số lượng phần tử | `[1, 2]` → `[2, 4]` với `x => x * 2` |
| `filter(predicate)` | Giữ phần tử thỏa điều kiện | `[1, 2, 3]` → `[2, 3]` với `x => x > 1` |
| `reduce(reducer, initial)` | Gộp các phần tử thành kết quả tích lũy | `[1, 2, 3]` → `6` với phép cộng, khởi tạo `0` |

```ts
const data = [1, 2, 3, 4];
const squares = data.map(n => n * n);            // [1, 4, 9, 16]
const even = data.filter(n => n % 2 === 0);     // [2, 4]
const total = data.reduce((sum, n) => sum + n, 0); // 10
```

`map`, `filter`, `reduce` chỉ là **công cụ trừu tượng hóa vòng lặp**. Chúng không tự biến callback thành hàm thuần. Ví dụ `data.map(n => { console.log(n); return n * 2; })` vẫn thực hiện tác dụng phụ. Một closure cũng có thể đọc biến bên ngoài đang thay đổi, khiến kết quả phụ thuộc trạng thái ẩn; muốn dễ suy luận nên ưu tiên các giá trị đã được cố định bằng tham số.

Hàm bậc cao giúp tách **cơ chế duyệt** khỏi **quy tắc nghiệp vụ**: thay điều kiện lọc hoặc phép biến đổi mà không phải tự viết lại vòng lặp ở mỗi chỗ.

## 5. Hợp thành hàm (*function composition*)

**Hợp thành** là tạo một hàm lớn bằng cách nối các hàm nhỏ, với điều kiện **kiểu đầu ra của bước trước phù hợp với kiểu đầu vào của bước sau**.

Về toán học:

\[
(f \circ g)(x) = f(g(x))
\]

Đọc từ phải sang trái: áp dụng `g` lên `x`, rồi áp dụng `f` lên kết quả. Trong TypeScript có thể định nghĩa:

```ts
const compose = <A, B, C>(
  outer: (value: B) => C,
  inner: (value: A) => B
): ((value: A) => C) =>
  (value: A) => outer(inner(value));

const trim = (text: string): string => text.trim();
const lowercase = (text: string): string => text.toLowerCase();

const normalizeTopic = compose(lowercase, trim);
normalizeTopic("  Functional Programming  ");
// "functional programming"
```

Nếu muốn đọc các bước theo thứ tự **trái sang phải**, thường dùng tên `pipe`:

```ts
const pipe = <A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C
): ((value: A) => C) =>
  (value: A) => second(first(value));

const normalize = pipe(trim, lowercase);
normalize("  PURE FUNCTION  "); // "pure function"
```

Với những hàm thuần, hợp thành giúp ta suy luận theo từng bước. Nếu bước đầu nhận chuỗi và trả số, bước tiếp theo phải nhận số (hoặc kiểu tương thích); TypeScript sẽ giúp phát hiện nhiều trường hợp không khớp. Những pipeline dài nên có tên mô tả ý nghĩa, tránh lồng hàm tới mức khó đọc.

### Ví dụ kết hợp cả bốn khái niệm

Giả sử một giỏ hàng có các dòng sản phẩm, mỗi dòng có đơn giá, số lượng và trạng thái được chọn. Ta cần tính tổng các dòng được chọn; đơn giá dùng đơn vị số giả định để tập trung vào mô hình tính toán.

```ts
type CartLine = Readonly<{
  sku: string;
  unitPrice: number;
  quantity: number;
  selected: boolean;
}>;

// Các phép biến đổi nhỏ, thuần.
const isSelected = (line: CartLine): boolean => line.selected;
const amountOf = (line: CartLine): number =>
  line.unitPrice * line.quantity;
const sum = (values: readonly number[]): number =>
  values.reduce((acc, n) => acc + n, 0);

// Ghép các bước qua filter -> map -> reduce.
const cartTotal = (lines: readonly CartLine[]): number =>
  sum(lines.filter(isSelected).map(amountOf));

const cart: readonly CartLine[] = [
  { sku: "A", unitPrice: 100, quantity: 2, selected: true },
  { sku: "B", unitPrice: 50, quantity: 1, selected: false },
  { sku: "C", unitPrice: 20, quantity: 3, selected: true }
];

cartTotal(cart); // 260 = 100 * 2 + 20 * 3
```

Có thể đọc lời giải theo bốn góc nhìn:

1. **Thuần:** `cartTotal` phụ thuộc vào `lines`, không ghi trạng thái bên ngoài.
2. **Bất biến:** các callback không sửa phần tử; `filter` và `map` tạo mảng mới, còn `reduce` tính kết quả tích lũy bằng biến cục bộ của callback.
3. **Bậc cao:** `filter`, `map`, `reduce` nhận các hàm mô tả việc cần làm.
4. **Hợp thành:** kết quả lọc đi vào bước biến đổi và tiếp tục đi vào bước cộng tổng.

Trong ứng dụng thật, nếu cần lưu tổng vào cơ sở dữ liệu, thao tác lưu sẽ thuộc lớp **điều phối tác dụng phụ**; phép tính `cartTotal` không cần biết cơ sở dữ liệu hoạt động ra sao:

```ts
async function submitCart(
  lines: readonly CartLine[],
  saveAmount: (amount: number) => Promise<void>
): Promise<void> {
  const amount = cartTotal(lines); // Phần tính toán thuần.
  await saveAmount(amount);        // Ranh giới I/O, có tác dụng phụ.
}
```

Tách như vậy giúp kiểm thử phép tính chỉ bằng dữ liệu đầu vào và kết quả dự kiến. Khi kiểm thử `submitCart`, ta còn có thể truyền hàm `saveAmount` giả để quan sát lời gọi lưu.

## 6. Các thuật ngữ liên quan trên bản đồ FP

Bốn khái niệm trong tiêu đề là nền tảng để hiểu những chủ đề tiếp theo:

| Thuật ngữ | Liên hệ với bốn khái niệm nền tảng | Điều cần tránh hiểu nhầm |
| --- | --- | --- |
| **Tác dụng phụ** (*side effect*) | Là ranh giới cần phân biệt với phép tính thuần; ví dụ I/O, sửa trạng thái ngoài | FP không loại bỏ I/O; chỉ tìm cách biểu diễn và kiểm soát nó rõ ràng |
| **Đệ quy** (*recursion*) | Hàm gọi lại chính mình để mô tả lặp, thường kết hợp với biến đổi bất biến | Không phải mọi thuật toán FP đều cần đệ quy; trong JavaScript đệ quy sâu có thể tràn ngăn xếp |
| **Đánh giá lười** (*lazy evaluation*) | Trì hoãn tính toán cho tới khi cần kết quả; có thể giúp xây các chuỗi biến đổi | `Array.prototype.map` trong JavaScript xử lý mảng ngay khi gọi, không mặc nhiên lazy |
| **Functor** | Trừu tượng hóa ý tưởng áp dụng một hàm lên giá trị **trong một ngữ cảnh** qua thao tác kiểu `map` | Không đồng nghĩa với mọi hàm bậc cao; còn có các quy luật cần bảo toàn |
| **Monad** | Mô hình hóa việc nối các phép tính có ngữ cảnh bằng thao tác kiểu `flatMap`/`bind` | Không chỉ là cú pháp gọi hàm liên tiếp hay cách gọi khác của `Promise`; cần hiểu cấu trúc và quy luật tương ứng |

Chẳng hạn, `Array.map` là một hình ảnh trực quan để bắt đầu học Functor; `Array.flatMap` giúp hình dung việc vừa ánh xạ vừa gộp kết quả khi học Monad. Đây là **ví dụ dẫn nhập**, chưa phải định nghĩa hình thức hay chứng minh các quy luật. Các chủ đề đó trở nên dễ hiểu hơn khi đã quen với việc coi hàm là giá trị và ghép các biến đổi nhỏ.

## 7. Những ngộ nhận cần kiểm tra

| Nhận định | Đánh giá và lý do |
| --- | --- |
| “Dùng `const` là có dữ liệu bất biến.” | **Sai.** Thuộc tính trong đối tượng gán cho `const` vẫn có thể bị sửa. |
| “Bất cứ hàm nào dùng `map` đều thuần.” | **Sai.** Callback của `map` có thể ghi log, sửa biến ngoài hoặc gọi API. |
| “Một hàm thuần không được tạo biến tạm.” | **Sai.** Biến tạm và thao tác cục bộ không quan sát được từ ngoài vẫn có thể phù hợp tính thuần. |
| “Hàm bậc cao là hàm có nhiều tham số.” | **Sai.** Tiêu chí là nhận hàm hoặc trả về hàm, không phải số tham số. |
| “Hợp thành hàm nghĩa là mọi hàm đều nối được với nhau.” | **Sai.** Kiểu dữ liệu và ý nghĩa đầu ra–đầu vào phải tương thích. |
| “Viết theo FP là không được có tác dụng phụ.” | **Sai.** Tác dụng phụ được đặt ở ranh giới rõ ràng; phần xử lý thuần được giữ độc lập khi có thể. |

Khi áp dụng vào thiết kế phần mềm, cách tổ chức này đặc biệt phù hợp với **xử lý danh sách, biến đổi dữ liệu, quy tắc nghiệp vụ, tính toán và kiểm thử**. Với cấu trúc dữ liệu lớn, luồng cập nhật thường xuyên hoặc tác vụ cần tối ưu cấp phát bộ nhớ, hãy đo hiệu năng và cân nhắc cách biểu diễn dữ liệu. Phong cách hàm là một công cụ thiết kế, không phải yêu cầu thay thế mọi vòng lặp hoặc mọi đối tượng.

## 8. Tự kiểm tra nhanh

**Tình huống 1.** Hàm sau có thuần không? Vì sao?

```ts
let visits = 0;
const nextVisit = (): number => ++visits;
```

**Đáp án:** Không. Hàm sửa biến ngoài và mỗi lần gọi có thể trả kết quả khác nhau dù không nhận tham số.

**Tình huống 2.** Viết lại hàm tăng điểm sao cho không sửa mảng truyền vào.

```ts
const addBonus = (scores: number[]): number[] => {
  for (let i = 0; i < scores.length; i++) scores[i] += 1;
  return scores;
};
```

**Một cách sửa:**

```ts
const addBonus = (scores: readonly number[]): number[] =>
  scores.map(score => score + 1);
```

**Tình huống 3.** Nếu `g: A → B` và `f: B → C` thì `compose(f, g)` nhận kiểu gì, trả kiểu gì?

**Đáp án:** Nó là một hàm `A → C`: nhận `A`, chạy `g` để có `B`, rồi chạy `f` để có `C`.

Sau bài này, khi đọc một đoạn mã, hãy tự hỏi: **đầu vào đã tường minh chưa; có dữ liệu dùng chung nào bị sửa không; hành vi có thể truyền thành hàm không; và các bước có thể ghép thành một phép biến đổi dễ đọc không?** Bốn câu hỏi đó là bản đồ thực dụng để bước từ cú pháp sang tư duy lập trình hàm.
