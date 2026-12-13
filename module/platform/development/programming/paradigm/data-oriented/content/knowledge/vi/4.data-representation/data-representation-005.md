# Map, List và JSON tree: mức linh hoạt và chi phí kiểm soát kiểu

> **Chương:** Biểu diễn dữ liệu  
> **Module:** Data Oriented Programming (DOP) — biểu diễn hợp đồng rõ ràng, giảm trạng thái biến đổi và tách xử lý khỏi mô hình dữ liệu; đồng thời cân nhắc chi phí bố trí bộ nhớ và hiệu năng.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích đặc điểm của **Map**, **List** và **JSON tree**, phân biệt khái niệm cấu trúc dữ liệu với cú pháp và thư viện của ngôn ngữ lập trình.
2. Chọn đúng cấu trúc cho nhu cầu tra cứu theo khóa, xử lý chuỗi phần tử có thứ tự, và trao đổi dữ liệu phân cấp.
3. Phân biệt **linh hoạt về hình dạng dữ liệu** với **an toàn kiểu dữ liệu**; chỉ ra lỗi phát sinh khi giá trị động được dùng như giá trị đã có hợp đồng.
4. Xây dựng quy trình **parse → validate → normalize → transform → serialize** với ranh giới tin cậy rõ ràng.
5. Viết ví dụ TypeScript sử dụng `unknown`, bộ kiểm tra kiểu lúc chạy và mô hình miền có kiểu để tránh truy cập trường sai.
6. Phân tích chi phí kiểm soát kiểu, bộ nhớ, cấp phát, truy cập tuần tự và chuyển đổi biểu diễn; liên hệ khi nào nên cân nhắc xử lý theo lô, SoA, ECS hoặc SIMD.
7. Lựa chọn mức linh hoạt phù hợp trong API, cấu hình, dữ liệu sự kiện và lõi xử lý hiệu năng cao.

## 2. Bối cảnh: cùng là “dữ liệu”, nhưng hình dạng có thể rất khác nhau

Trong một hệ thống quản lý đơn hàng, ba nhu cầu sau cùng xuất hiện:

- Cần tìm giỏ hàng theo mã: **tra cứu bằng khóa**.
- Cần giữ các dòng hàng theo thứ tự người dùng thêm vào: **danh sách có thứ tự**.
- Cần nhận hoặc gửi một đơn hàng kèm địa chỉ, dòng hàng và tùy chọn giao nhận: **cây dữ liệu lồng nhau**.

Tất cả đều liên quan đến dữ liệu, nhưng không nên vì thế mà lưu tất cả trong một cấu trúc duy nhất. Chẳng hạn:

```text
Tra cứu theo khóa:
  cartById["C-102"]  → một giỏ hàng

Danh sách:
  cart.items[0], cart.items[1], ... → từng dòng hàng

Cây JSON:
  cart
  ├── cartId
  ├── shipping
  │   ├── city
  │   └── address
  └── items
      ├── [0] → sku, quantity, unitPriceVnd
      └── [1] → sku, quantity, unitPriceVnd
```

Ba hình thức giải quyết ba câu hỏi khác nhau: **lấy phần tử bằng gì**, **duyệt các phần tử thế nào** và **tổ chức một tài liệu có cấu trúc ra sao**.

### 2.1. Thuật ngữ được dùng trong bài

| Thuật ngữ | Nghĩa chung | Ví dụ trong JavaScript/TypeScript |
| --- | --- | --- |
| **Map / dictionary** | Tập các cặp khóa–giá trị | `Map<K, V>`; trong một số bài toán còn dùng object làm bảng tra |
| **List / sequence** | Dãy phần tử, thường có thứ tự và cho phép lặp | `Array<T>`, `ReadonlyArray<T>` |
| **JSON tree** | Cây gồm object, array và các giá trị JSON | Đối tượng tạo bởi `JSON.parse()` sau khi giải mã văn bản hợp lệ |
| **Schema** | Hợp đồng mô tả cấu trúc, kiểu và ràng buộc | JSON Schema; bộ giải mã runtime; quy tắc validate |
| **Domain model** | Mô hình các khái niệm và quy tắc nghiệp vụ | `Cart`, `CartLine`, `ShippingAddress` |
| **Data transformation** | Quy tắc chuyển đầu vào thành kết quả | Lọc dòng hàng, tính tiền, nhóm theo SKU |
| **Data layout** | Cách dữ liệu được tổ chức vật lý | Mảng đối tượng, mảng số liên tục, các cột SoA |

**Lưu ý tên gọi:** “Map” còn có nghĩa là phép biến đổi `Array.map()` trong lập trình hàm. Trong bài này, **Map viết hoa là cấu trúc khóa–giá trị**; phép `map` trên danh sách là một thao tác khác.

## 3. Map: linh hoạt theo khóa, nhưng phải định nghĩa miền khóa và giá trị

**Map** mô hình hóa một tập ánh xạ từ **khóa** đến **giá trị**. Về mặt ý nghĩa, một khóa xác định vị trí tra cứu của giá trị tương ứng.

Ví dụ: với mỗi mã giỏ hàng, hệ thống lưu một giỏ hàng:

```ts
type CartSummary = Readonly<{
  cartId: string;
  totalVnd: number;
}>;

const cartsById = new Map<string, CartSummary>();

cartsById.set("C-102", {
  cartId: "C-102",
  totalVnd: 32000
});

const result = cartsById.get("C-102");
// CartSummary | undefined
```

Hàm `get` có thể trả `undefined` khi không tìm thấy khóa. Vì thế, **kể cả Map có khai báo kiểu rõ ràng, tra cứu vẫn cần xử lý khả năng thiếu dữ liệu**.

### 3.1. Khóa có ý nghĩa gì?

Trong nhiều bài toán, khóa có thể là:

- Mã định danh bất biến: `cartId`, `deviceId`.
- Tên trường cấu hình: `timeoutMs`, `locale`.
- Cặp hoặc bộ khóa: `(deviceId, timestamp)`, nếu được mã hóa thành kiểu khóa phù hợp.
- Định danh đối tượng trong bộ nhớ: nút cây, phần tử DOM hoặc đối tượng miền.

Cần quyết định **duy nhất trong phạm vi nào**, có phân biệt chữ hoa/thường hay không, có cần chuẩn hóa khoảng trắng/Unicode không và khóa có được đổi trong vòng đời không.

Ví dụ `"A01"` và `"a01"` có được xem là một SKU hay hai SKU khác nhau? Cấu trúc Map không tự đưa ra quy tắc nghiệp vụ này.

### 3.2. Phân biệt JavaScript `Map` và object JSON

Hai cách viết sau đều trông như “bảng tra”, nhưng có cơ chế khác nhau:

```ts
const objectLookup: Record<string, number> = {
  A01: 12000,
  B02: 8000
};

const mapLookup = new Map<string, number>([
  ["A01", 12000],
  ["B02", 8000]
]);
```

| Khía cạnh | Object / `Record<string, T>` | `Map<K, V>` |
| --- | --- | --- |
| Khóa | Tên thuộc tính là chuỗi hoặc symbol ở runtime; JSON object chỉ có khóa chuỗi | Nhận nhiều loại khóa, kể cả object |
| Thao tác chuẩn | Truy cập thuộc tính, `Object.keys`, `Object.entries` | `set`, `get`, `has`, `delete`, `entries` |
| Thứ tự duyệt | Có quy tắc thứ tự khóa của object trong JavaScript; không nên coi object là danh sách nghiệp vụ | Duyệt theo thứ tự chèn |
| Tra cứu thiếu | Có thể trả `undefined` hoặc nhận giá trị kế thừa khi dùng object thông thường | `get` trả `undefined` nếu không có khóa |
| Số phần tử | Tính số khóa riêng nếu cần | Có `size` |
| JSON serialization | Thuộc tính có thể xuất qua `JSON.stringify` theo quy tắc JSON | `JSON.stringify(new Map(...))` mặc định không xuất các entry của Map |
| Độ phức tạp thực tế | Phụ thuộc engine, số trường, cách cập nhật | Phụ thuộc engine và mẫu khóa; thường phù hợp bảng tra động |

Không nên tuyên bố mọi thao tác Map có thời gian chính xác `O(1)` trên mọi runtime, hay Map luôn nhanh hơn object. Nên đo với loại khóa, số phần tử và mẫu đọc/ghi thực tế.

Một ví dụ về khác biệt khi chuyển JSON:

```ts
const prices = new Map<string, number>([["A01", 12000]]);

JSON.stringify(prices); // "{}" ở hành vi mặc định

const asObject = Object.fromEntries(prices);
JSON.stringify(asObject); // '{"A01":12000}'
```

Nếu muốn lưu Map trong JSON, phải **chọn quy ước biểu diễn**, chẳng hạn object có khóa chuỗi hoặc mảng các cặp `[key, value]`. Với khóa không phải chuỗi, cần chính sách mã hóa và khôi phục khóa phù hợp; không thể giả định chuyển nguyên trạng qua JSON.

### 3.3. Map không tự bảo đảm dữ liệu hợp lệ

Khai báo `new Map<string, number>()` giúp TypeScript phát hiện nhiều lỗi trong mã được kiểm tra kiểu. Nhưng dữ liệu từ API, file hoặc JavaScript không kiểm tra kiểu vẫn có thể không đúng.

```ts
const raw: unknown = JSON.parse('{"timeoutMs":"3000"}');

if (
  typeof raw === "object" &&
  raw !== null &&
  !Array.isArray(raw)
) {
  // Chưa đủ để coi mọi thuộc tính là số.
}
```

Ngay cả khi tên khóa đúng, `"3000"` là chuỗi còn `3000` là số; không được coi tương đương nếu chưa công bố quy tắc chuyển đổi.

**Nguyên tắc:** mô hình Map cần hợp đồng cho **khóa**, **giá trị**, **giá trị thiếu**, **khóa trùng hoặc ghi đè**, và **vòng đời cập nhật**.

## 4. List: biểu diễn chuỗi phần tử và thao tác theo thứ tự

**List** là cấu trúc của các phần tử trong một dãy. Khác với Map, List thường được truy cập theo **vị trí** và duyệt theo **thứ tự**.

Ví dụ các dòng hàng trong giỏ:

```ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const lines: ReadonlyArray<CartLine> = [
  { sku: "A01", quantity: 2, unitPriceVnd: 12000 },
  { sku: "B02", quantity: 1, unitPriceVnd: 8000 }
];
```

Ở đây `lines[0]` có nghĩa là “dòng đầu tiên”, không phải “dòng có khóa bằng 0”. Nếu muốn truy cập thường xuyên theo SKU, có thể phải tìm trong danh sách hoặc xây chỉ mục bổ sung.

### 4.1. Những câu hỏi phải trả lời khi chọn List

- **Thứ tự có ý nghĩa không?** Ví dụ thứ tự hiển thị mặt hàng hoặc thứ tự phát sinh sự kiện.
- **Phần tử có thể trùng không?** Hai dòng cùng SKU có phải hợp lệ không?
- **Danh sách có thể rỗng không?** Nếu có, phép lấy “phần tử đầu tiên” phải xử lý trường hợp rỗng.
- **Có thêm/xóa ở đầu hoặc giữa thường xuyên không?** Điều đó có thể làm dời vị trí phần tử trong mảng.
- **Danh sách được cập nhật tại chỗ hay tạo giá trị mới?** Vấn đề này ảnh hưởng quyền sở hữu và kiểm thử.
- **Có cần duyệt toàn bộ hay tra cứu ngẫu nhiên?** Mỗi kiểu thao tác tạo ra yêu cầu khác nhau về cấu trúc và chỉ mục.

Trong TypeScript, `ReadonlyArray<CartLine>` mô tả giao diện không cho thao tác thay đổi mảng qua tham chiếu ấy khi kiểm tra kiểu. Nó **không tạo bản sao** và **không đóng băng dữ liệu lúc chạy**.

### 4.2. List đồng nhất và List chứa biến thể

Mảng JavaScript có thể chứa phần tử nhiều loại:

```ts
const mixed: unknown[] = [
  10,
  "ten",
  null,
  { enabled: true }
];
```

Đây là dạng linh hoạt, nhưng code xử lý phải kiểm tra loại phần tử trước khi dùng. Với nghiệp vụ có các trường hợp rõ ràng, kiểu hợp gắn nhãn thường dễ kiểm soát hơn:

```ts
type Event =
  | Readonly<{
      kind: "created";
      cartId: string;
    }>
  | Readonly<{
      kind: "line-added";
      cartId: string;
      sku: string;
      quantity: number;
    }>
  | Readonly<{
      kind: "checked-out";
      cartId: string;
      totalVnd: number;
    }>;

const events: readonly Event[] = [];
```

Khi xử lý, nhánh `kind` cho phép hệ thống biết cần những trường nào. Nếu dùng các object tùy ý mà không có trường phân biệt, các chỗ xử lý sẽ phải tự đoán ý nghĩa từ sự hiện diện của thuộc tính; điều này khó bảo trì khi mở rộng sự kiện.

### 4.3. Các phép xử lý List có thể giữ tính thuần

```ts
const activePrices = [12000, 8000, 15000];

const discounted = activePrices.map((price) =>
  Math.round(price * 0.9)
);

// discounted là mảng mới.
// activePrices không bị sửa bởi map().
```

Phép biến đổi `map` tạo một mảng đầu ra mới; nó khác với **cấu trúc Map** ở mục 3. Tuy vậy, callback truyền cho `map` vẫn có thể gây tác dụng phụ nếu được viết như vậy. Việc gọi `map` **không tự động biến hàm thành thuần**.

Ví dụ cập nhật không làm thay đổi danh sách cũ:

```ts
function replaceQuantity(
  items: readonly CartLine[],
  index: number,
  nextQuantity: number
): CartLine[] {
  if (!Number.isInteger(index) ||
      index < 0 || index >= items.length) {
    throw new RangeError("index không hợp lệ");
  }
  if (!Number.isSafeInteger(nextQuantity) ||
      nextQuantity < 1) {
    throw new RangeError("quantity không hợp lệ");
  }
  return items.map((item, i) =>
    i === index ? { ...item, quantity: nextQuantity } : item
  );
}
```

Thiết kế này dễ so sánh đầu vào–đầu ra nhưng có chi phí tạo mảng mới. Khi xử lý rất nhiều phần tử mỗi khung hình, một bộ đệm có quyền sở hữu rõ và cập nhật tại chỗ có thể phù hợp hơn. **Mục tiêu của DOP là biểu diễn dữ liệu và tác dụng phụ minh bạch**, không phải cấm mọi thay đổi bộ nhớ.

## 5. JSON tree: biểu diễn tài liệu phân cấp, trung lập tương đối với ngôn ngữ

JSON (*JavaScript Object Notation*) là **định dạng trao đổi dữ liệu**. Khi đọc một văn bản JSON, ta thu được một cấu trúc giá trị có thể xem như cây gồm:

- **Object:** tập thuộc tính có khóa là chuỗi, giá trị là một giá trị JSON bất kỳ.
- **Array:** dãy các giá trị JSON.
- **Giá trị lá:** chuỗi, số, boolean hoặc `null`.

Ví dụ:

```json
{
  "cartId": "C-102",
  "shipping": {
    "city": "Da Nang",
    "address": "12 Nguyen Van Linh"
  },
  "items": [
    {
      "sku": "A01",
      "quantity": 2,
      "unitPriceVnd": 12000
    },
    {
      "sku": "B02",
      "quantity": 1,
      "unitPriceVnd": 8000
    }
  ]
}
```

JSON dễ biểu diễn dữ liệu lồng nhau và được nhiều hệ thống hỗ trợ. Nhưng tính linh hoạt khiến việc **diễn giải ý nghĩa và kiểm tra dữ liệu** trở thành trách nhiệm rõ ràng của bên nhận.

### 5.1. JSON không phải cơ sở dữ liệu hay kiểu miền

Cây JSON mô tả **hình dạng** của một tài liệu; nó không tự cho biết:

- `quantity` phải lớn hơn 0 hay có thể bằng 0.
- `unitPriceVnd` có bao gồm thuế hoặc phí hay chưa.
- `cartId` có duy nhất trong hệ thống không.
- `items` có được rỗng không.
- Mã SKU có phải tham chiếu sản phẩm tồn tại không.
- Dữ liệu được cập nhật bởi ai và phải giữ lịch sử trong bao lâu.

Các điều kiện đó thuộc **hợp đồng và quy tắc nghiệp vụ**. Chúng có thể được kiểm tra bằng JSON Schema, bộ giải mã runtime và logic miền riêng.

### 5.2. JSON tree không chứa mọi giá trị JavaScript

Văn bản JSON **không biểu diễn trực tiếp** `undefined`, function, `BigInt`, `Symbol`, `Map`, `Set`, vòng tham chiếu hoặc kiểu ngày riêng. Khi tuần tự hóa các đối tượng JavaScript, một số trường có thể bị bỏ qua hoặc được chuyển theo quy tắc của `JSON.stringify`; ví dụ:

```ts
JSON.stringify({ a: undefined, b: null });
// '{"b":null}'

JSON.stringify([undefined, null]);
// '[null,null]'
```

Các trường hợp quan trọng:

- **Thiếu thuộc tính** khác với thuộc tính có giá trị `null`.
- Trong JavaScript, số JSON được đọc thành kiểu `number` (số thực IEEE 754 dạng double). Các số nguyên lớn có thể mất chính xác.
- `NaN` và `Infinity` không phải giá trị hợp lệ trong văn bản JSON.
- Một object trong bộ nhớ JavaScript có thể chứa tham chiếu chia sẻ hoặc vòng tham chiếu; **văn bản JSON thuần** không có cơ chế biểu diễn tham chiếu vòng như vậy.
- Tài liệu JSON là cây theo cấu trúc lồng nhau, nhưng các thực thể nghiệp vụ liên kết nhiều-nhiều có thể cần biểu diễn bằng ID và quy tắc tham chiếu.

Với tiền tệ, cần thống nhất đơn vị nhỏ nhất, miền số và chính sách làm tròn; nếu vượt giới hạn số nguyên an toàn, xem xét biểu diễn bằng chuỗi số nguyên, số thập phân chính xác hoặc cơ chế số chuyên dụng có hợp đồng chuyển đổi.

### 5.3. Đường dẫn trong cây không phải hợp đồng kiểu

Truy cập:

```ts
const parsed: unknown = JSON.parse(jsonText);
// Không thể an toàn gọi parsed.items[0].unitPriceVnd
// trước khi kiểm tra hình dạng.
```

Một đường dẫn như `$.items[0].unitPriceVnd` mô tả **vị trí**, không chứng minh rằng trường tồn tại, có kiểu số hay có ý nghĩa “đơn giá VND”.

Cùng một đường dẫn có thể vắng mặt ở bản ghi khác; một mảng có thể rỗng; phần tử đầu có thể là `null`; đơn giá có thể là chuỗi. Vì vậy, đường dẫn truy cập và kiểm tra kiểu phải được phân biệt.

## 6. Bảng so sánh ba cách biểu diễn

| Tiêu chí | Map | List | JSON tree |
| --- | --- | --- | --- |
| Ý tưởng chính | Khóa → giá trị | Dãy phần tử | Tài liệu lồng nhau |
| Thao tác nổi bật | Tra cứu/cập nhật theo khóa | Duyệt theo thứ tự, lọc, ánh xạ, tổng hợp | Chuyển qua API/file, truy cập theo nhánh |
| Tính linh hoạt | Khóa động và giá trị có thể biến đổi | Số lượng phần tử thay đổi; phần tử có thể đa dạng | Hình dạng có thể lồng nhiều tầng và chứa biến thể |
| Rủi ro kiểu | Thiếu khóa, kiểu giá trị không đồng nhất | Phần tử không đúng loại, mảng rỗng, phần tử sai vị trí | Trường thiếu/sai kiểu, cấu trúc sâu, phiên bản lược đồ |
| Ràng buộc cần công bố | Kiểu/miền khóa, giá trị, ghi đè | Thứ tự, tính duy nhất, miền phần tử, kích thước | Schema, bất biến, phiên bản, giới hạn kích thước/độ sâu |
| Hiệu năng thường cần xem | Chi phí chỉ mục và cấp phát, kiểu khóa | Duyệt và truy cập vị trí; thêm/xóa | Parse/serialize, số đối tượng, độ sâu, số lần truy cập |
| Thường dùng ở | Cache, chỉ mục, cấu hình theo khóa | Sự kiện, dòng hàng, tập phần tử | Payload API, cấu hình, tài liệu, message |
| Có phải kiểu miền hoàn chỉnh? | Không | Không | Không |

Các cấu trúc không cạnh tranh trực tiếp theo cách “cái nào tốt nhất”. Một tài liệu JSON có thể chứa một List, trong khi ứng dụng đặt nó trong một Map tra theo mã và chuyển các trường số sang bố trí khác để tính toán.

## 7. Cái giá của tính linh hoạt: kiểm soát kiểu ở đâu?

Tính linh hoạt hữu ích khi hình dạng dữ liệu chưa cố định hoặc cần mở rộng theo cấu hình, plugin, dữ liệu người dùng. Đổi lại, chương trình phải làm rõ những câu hỏi mà một mô hình có kiểu tường minh có thể giúp phát hiện sớm.

### 7.1. Sáu nhóm chi phí thường gặp

1. **Kiểm tra lúc chạy:** dữ liệu không tin cậy phải được kiểm tra trường, kiểu, miền và quan hệ giữa các trường.
2. **Xử lý lỗi:** cần thông báo trường nào sai, dữ liệu nào bị từ chối và có thể khôi phục hay không.
3. **Điều kiện rẽ nhánh:** nhiều loại cấu trúc và trường tùy chọn dẫn tới nhiều trường hợp kiểm thử.
4. **Chuyển đổi biểu diễn:** parse JSON, chuẩn hóa, chuyển object sang cấu trúc tối ưu hoặc ngược lại.
5. **Bảo trì hợp đồng:** thêm trường, đổi tên hoặc đổi đơn vị cần quy tắc tương thích phiên bản.
6. **Hiệu năng và bộ nhớ:** truy cập động, kiểm tra kiểu lặp lại và cấp phát đối tượng có thể tốn hơn mô hình phù hợp với mẫu truy cập; mức độ phụ thuộc runtime và workload.

Không nên đồng nhất “linh hoạt” với “thiếu kỷ luật”. Ta có thể cố ý dùng Map/List/JSON tree **tại ranh giới hệ thống** và sớm chuyển về một mô hình miền có kiểu ở lõi nghiệp vụ.

### 7.2. Kiểu tĩnh, kiểu động và kiểm tra lúc chạy

Ví dụ TypeScript:

```ts
type CartLine = {
  sku: string;
  quantity: number;
  unitPriceVnd: number;
};

const source: unknown = JSON.parse(
  '{"sku":"A01","quantity":"2","unitPriceVnd":12000}'
);

// Sai: chỉ ép kiểu không kiểm chứng dữ liệu.
// const line = source as CartLine;
```

`CartLine` được TypeScript kiểm tra ở thời điểm biên dịch đối với mã nằm trong phạm vi kiểm tra của TypeScript. Nó **không tự buộc JSON đầu vào phải có kiểu ấy**.

Một phép ép kiểu như `as CartLine` chỉ nói với trình kiểm tra kiểu rằng lập trình viên khẳng định điều đó. Nó không biến chuỗi `"2"` thành số nguyên `2` hoặc kiểm tra miền giá trị.

### 7.3. Kiểm tra ở ranh giới tin cậy

```mermaid
flowchart LR
    A["JSON / Map động / đầu vào ngoài"] --> B["Parse cú pháp"]
    B --> C["Validate cấu trúc và miền"]
    C --> D["Normalize nếu hợp đồng cho phép"]
    D --> E["Giá trị miền có kiểu"]
    E --> F["Phép biến đổi nghiệp vụ"]
    F --> G["Kết quả"]
    G --> H["Serialize / I/O"]
```

Mỗi bước có trách nhiệm riêng:

| Bước | Đầu vào | Kết quả |
| --- | --- | --- |
| Parse | Chuỗi hoặc byte | Cấu trúc dữ liệu chưa đáng tin cậy; có thể lỗi cú pháp |
| Validate | `unknown` hoặc dữ liệu động | Giá trị thỏa hợp đồng hoặc danh sách lỗi |
| Normalize | Giá trị đã được phép chuyển đổi | Đơn vị, chữ hoa/thường, kiểu và định dạng thống nhất |
| Transform | Mô hình miền đã hợp lệ | Kết quả nghiệp vụ theo quy tắc xác định |
| Serialize | Kết quả miền | JSON hoặc định dạng yêu cầu bên ngoài |
| I/O | Dữ liệu đã biểu diễn | Lưu, gửi hoặc hiển thị; có thể phát sinh tác dụng phụ |

Không nhất thiết phải tạo bản sao ở mỗi bước. Mục tiêu là **phân định rõ trách nhiệm và giả định**. Trong luồng xử lý nóng, có thể gộp một số bước theo cách an toàn và đã đo; trước đó cần bảo đảm không đánh mất khả năng kiểm chứng hợp đồng.

## 8. Ví dụ xuyên suốt: từ JSON tree động sang mô hình giỏ hàng đáng tin cậy

Ta xây dựng một biên nhận JSON rồi chuyển thành mô hình miền có kiểu rõ ràng. Mô hình sau là ví dụ tự chứa; giả định đơn hàng luôn có ít nhất một dòng, giá/đơn vị là VND nguyên và `quantity` là số nguyên dương.

### 8.1. Hình dạng đầu vào

```json
{
  "cartId": "C-102",
  "items": [
    {
      "sku": "A01",
      "quantity": 2,
      "unitPriceVnd": 12000
    },
    {
      "sku": "B02",
      "quantity": 1,
      "unitPriceVnd": 8000
    }
  ]
}
```

Tổng tiền kỳ vọng là:

\[
2 \times 12.000 + 1 \times 8.000 = 32.000\ \text{VND}
\]

Đây là phép tính **trước giảm giá, thuế và vận chuyển**. Nếu nghiệp vụ cần các khoản khác, phải mở rộng mô hình và hợp đồng rõ ràng.

### 8.2. Kiểu miền và cấu trúc lỗi

```ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  cartId: string;
  items: ReadonlyArray<CartLine>;
}>;

type Issue = Readonly<{
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;
```

Đặc điểm quan trọng:

- `CartLine` và `Cart` mô tả **đầu ra đã hợp lệ** của bước giải mã.
- `Result<T>` diễn đạt minh bạch hai kết quả: thành công hoặc thất bại.
- `path` cho biết vị trí lỗi trong cây dữ liệu.
- Các trường kiểu `readonly` hạn chế gán lại trong mã TypeScript được kiểm tra kiểu; chúng không đóng băng sâu dữ liệu ở runtime.

### 8.3. Bộ kiểm tra runtime

```ts
function isRecord(value: unknown):
  value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

function parseCart(value: unknown): Result<Cart> {
  const issues: Issue[] = [];

  if (!isRecord(value)) {
    return {
      ok: false,
      issues: [{ path: "$", message: "Cần object" }]
    };
  }

  const cartId =
    typeof value.cartId === "string"
      ? value.cartId.trim()
      : "";

  if (cartId.length === 0) {
    issues.push({
      path: "$.cartId",
      message: "Cần chuỗi không rỗng"
    });
  }

  const rawItems = value.items;
  const items: CartLine[] = [];

  if (!Array.isArray(rawItems) || rawItems.length === 0) {
    issues.push({
      path: "$.items",
      message: "Cần mảng có ít nhất một phần tử"
    });
  } else {
    rawItems.forEach((rawItem: unknown, index: number) => {
      const path = "$.items[" + index + "]";

      if (!isRecord(rawItem)) {
        issues.push({
          path,
          message: "Cần object"
        });
        return;
      }

      const sku =
        typeof rawItem.sku === "string"
          ? rawItem.sku.trim()
          : "";

      const quantity =
        typeof rawItem.quantity === "number"
          ? rawItem.quantity
          : NaN;

      const unitPriceVnd =
        typeof rawItem.unitPriceVnd === "number"
          ? rawItem.unitPriceVnd
          : NaN;

      const skuValid = sku.length > 0;
      const quantityValid =
        Number.isSafeInteger(quantity) && quantity >= 1;
      const priceValid =
        Number.isSafeInteger(unitPriceVnd) && unitPriceVnd >= 0;

      if (!skuValid) {
        issues.push({
          path: path + ".sku",
          message: "Cần chuỗi không rỗng"
        });
      }
      if (!quantityValid) {
        issues.push({
          path: path + ".quantity",
          message: "Cần số nguyên an toàn từ 1 trở lên"
        });
      }
      if (!priceValid) {
        issues.push({
          path: path + ".unitPriceVnd",
          message: "Cần số nguyên an toàn không âm"
        });
      }

      if (skuValid && quantityValid && priceValid) {
        items.push({ sku, quantity, unitPriceVnd });
      }
    });
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { cartId, items }
  };
}
```

Đây là ví dụ **kiểm tra thủ công**, chưa phải bộ kiểm tra schema đầy đủ cho môi trường sản xuất. Cụ thể, nó chỉ kiểm tra các trường được dùng; **trường lạ được bỏ qua**. Nếu API có hợp đồng nghiêm ngặt, hãy bổ sung chính sách từ chối trường lạ, giới hạn độ dài chuỗi, giới hạn số dòng, kiểm tra ký tự và quy tắc định danh/SKU. Quy tắc kiểm tra SKU có tồn tại thật hay không cũng thường cần truy vấn hoặc dữ liệu tham chiếu khác.

Trong môi trường có thư viện schema/decoder được duy trì tốt, có thể dùng công cụ đó để tránh viết lại các quy tắc phổ biến. Dù chọn cách nào, đầu ra hợp lệ vẫn phải có bất biến được công bố và cách xử lý lỗi rõ ràng.

### 8.4. Tách phép biến đổi khỏi dữ liệu chưa tin cậy

```ts
function totalCartVnd(cart: Cart): number {
  let total = 0;

  for (const item of cart.items) {
    const lineAmount =
      item.quantity * item.unitPriceVnd;
    const nextTotal = total + lineAmount;

    if (
      !Number.isSafeInteger(lineAmount) ||
      !Number.isSafeInteger(nextTotal)
    ) {
      throw new RangeError(
        "Tổng tiền vượt miền số nguyên an toàn"
      );
    }

    total = nextTotal;
  }

  return total;
}

const inputJson = JSON.stringify({
  cartId: "C-102",
  items: [
    { sku: "A01", quantity: 2, unitPriceVnd: 12000 },
    { sku: "B02", quantity: 1, unitPriceVnd: 8000 }
  ]
});

const parsed: unknown = JSON.parse(inputJson);
const decoded = parseCart(parsed);

if (decoded.ok) {
  console.log(totalCartVnd(decoded.value)); // 32000
} else {
  console.log(decoded.issues);
}
```

Hàm `totalCartVnd`:

- Chỉ nhận dữ liệu đã thỏa hợp đồng đầu vào dự kiến.
- Không đọc biến toàn cục hoặc gọi API ngoài.
- Không sửa giỏ hàng.
- Kiểm tra giới hạn số nguyên an toàn trong phép tính.
- Trả kết quả phụ thuộc vào đầu vào và quy tắc đã công bố.

Đây là ví dụ về **phép biến đổi dữ liệu dễ kiểm thử**. Việc I/O, lỗi parse, kiểm tra hợp đồng và tính toán được tách thành trách nhiệm riêng.

### 8.5. Tại sao không dùng Map động khắp chương trình?

Giả sử thay mỗi dòng hàng bằng `Map<string, unknown>` và lưu mọi thông tin trong đó:

```ts
const line = new Map<string, unknown>([
  ["sku", "A01"],
  ["quantity", 2],
  ["unitPriceVnd", 12000]
]);

const quantity = line.get("quantity");
// unknown
```

Bất kỳ nơi nào muốn nhân `quantity` với đơn giá đều phải kiểm tra kiểu, hoặc chấp nhận rủi ro ép kiểu sai. Nếu phải làm vậy hàng chục nơi, hợp đồng bị phân tán và khó sửa. Bằng cách chuyển dữ liệu động thành `CartLine` ngay tại ranh giới, ta tập trung kiểm soát kiểu một lần theo mỗi đầu vào; lõi nghiệp vụ đơn giản hơn.

**Không có nghĩa Map là sai.** Map vẫn rất hợp lý để tra cứu theo `cartId`, lưu metadata mở rộng hoặc đếm theo khóa; vấn đề là **cho phép dữ liệu chưa có hợp đồng đi xuyên toàn bộ hệ thống**.

## 9. Dùng Map, List và JSON tree phối hợp trong một thiết kế

Một kiến trúc thực tế có thể có:

```mermaid
flowchart LR
    A["JSON payload"] --> B["Parse + validate"]
    B --> C["Cart: mô hình miền"]
    C --> D["List các CartLine"]
    D --> E["Tính tổng thuần"]
    C --> F["Map cartId → Cart"]
    E --> G["JSON kết quả"]
    F --> H["Tra cứu theo cartId"]
```

Mỗi cấu trúc có trách nhiệm:

1. **JSON tree** thuận tiện ở ranh giới API, file hoặc message.
2. **List** giữ những dòng hàng có thứ tự cùng cấu trúc.
3. **Map** lập chỉ mục theo khóa cho thao tác tra cứu.
4. **Kiểu miền** nói rõ cấu trúc hợp lệ sau khi validate.
5. **Phép biến đổi** tính ra dữ liệu mới mà không phải tự khám phá kiểu mỗi lượt.

Nếu có hàng triệu bản ghi và nhiều phép quét trên các trường số, có thể thêm một **biểu diễn tính toán** sau bước validate. Cần ghi rõ chi phí chuyển đổi, thời điểm tạo, quyền sở hữu và cách đồng bộ với mô hình nghiệp vụ.

### 9.1. Khi nào nên để một vùng dữ liệu tiếp tục linh hoạt?

Không phải mọi thông tin đều cần cố định toàn bộ schema. Ví dụ ứng dụng cho phép plugin thêm thuộc tính riêng vào một đơn hàng:

```ts
type PrimitiveJson = null | boolean | number | string;

type ExtensionData = Readonly<
  Record<string, PrimitiveJson>
>;

type CartWithExtensions = Readonly<{
  cartId: string;
  items: ReadonlyArray<CartLine>;
  extensions: ExtensionData;
}>;
```

Ở đây `cartId` và `items` có hợp đồng miền chặt, còn `extensions` là một vùng mở có giới hạn: giá trị chỉ được là kiểu JSON nguyên thủy. Hệ thống vẫn cần đặt tên vùng khóa (ví dụ `pluginName.settingName`), giới hạn dung lượng và quy định plugin nào được ghi khóa nào. Dữ liệu mở không đồng nghĩa cho phép bất kỳ nội dung hoặc kích thước nào.

### 9.2. Map cho cấu hình động cũng cần lược đồ theo từng khóa

Một cấu hình có thể chứa:

```json
{
  "timeoutMs": 3000,
  "enableCache": true,
  "locale": "vi-VN"
}
```

Cùng một object chứa cả số, boolean và chuỗi. Nếu dùng `Map<string, unknown>`, bộ giải mã cần biết:

- `timeoutMs` là số nguyên trong giới hạn cho phép.
- `enableCache` là boolean.
- `locale` thuộc tập mã ngôn ngữ được hỗ trợ.

Do đó, linh hoạt theo khóa **không loại bỏ nhu cầu schema**, mà chuyển nơi áp dụng schema sang logic theo từng khóa hoặc dạng cấu hình có phiên bản.

## 10. Cây JSON đệ quy và chi phí duyệt cây

Khi nội dung là cấu trúc động tùy ý (chẳng hạn một trình xem dữ liệu JSON), có thể mô hình hóa kiểu đệ quy:

```ts
type JsonValue =
  | null
  | boolean
  | number
  | string
  | JsonValue[]
  | { [key: string]: JsonValue };
```

Kiểu này mô tả dạng dữ liệu tổng quát ở mức TypeScript, nhưng **không tự xác nhận** rằng một giá trị thực sự đến từ JSON hoặc là số hữu hạn. Nếu tự tạo đối tượng JavaScript, vòng tham chiếu vẫn có thể tồn tại. Vì thế, hãy phân biệt **giá trị được JSON.parse tạo ra** và **cấu trúc giống JSON được xây dựng tùy ý trong RAM**.

### 10.1. Ví dụ duyệt cây

```ts
function countLeaves(value: JsonValue): number {
  if (
    value === null ||
    typeof value !== "object"
  ) {
    return 1;
  }

  if (Array.isArray(value)) {
    return value.reduce(
      (count, child) => count + countLeaves(child),
      0
    );
  }

  return Object.values(value).reduce(
    (count, child) => count + countLeaves(child),
    0
  );
}

const sample: JsonValue = {
  cartId: "C-102",
  items: [
    { sku: "A01", quantity: 2 },
    { sku: "B02", quantity: 1 }
  ]
};

console.log(countLeaves(sample)); // 5
```

Trong mẫu này có năm giá trị lá: `"C-102"`, `"A01"`, `2`, `"B02"` và `1`.

Độ phức tạp thời gian khi duyệt hết cây thường tỷ lệ với số nút và cạnh cần thăm, tức gần `O(n)` đối với một cây không chia sẻ tham chiếu. Tuy nhiên, cách triển khai đệ quy dùng call stack theo độ sâu: cây lồng rất sâu có thể gây tràn ngăn xếp. Khi đọc dữ liệu chưa tin cậy, cần đặt **giới hạn độ sâu**, **giới hạn số nút/byte** và sử dụng chiến lược duyệt phù hợp.

Nếu duyệt dữ liệu có tham chiếu vòng trong RAM, phải thêm cơ chế phát hiện vòng hoặc ngăn chúng ngay từ đầu. Văn bản JSON hợp lệ tự nó không biểu diễn tham chiếu vòng, nên đây là vấn đề ở tầng đối tượng runtime.

### 10.2. Đọc một trường nhiều lần hay chuẩn hóa một lần?

Giả sử phép tính cần `quantity` và `unitPriceVnd` cho hàng trăm nghìn phần tử. Có hai hướng:

- **Đọc động:** mỗi vòng tìm trường trong object JSON và kiểm tra kiểu.
- **Chuẩn hóa:** kiểm tra một lần, chuyển sang kiểu miền hoặc các mảng số, sau đó thực hiện vòng lặp chuyên biệt.

Không có phương án luôn thắng. Nếu chỉ tính một lần cho 10 phần tử, chi phí chuyển đổi có thể không đáng. Nếu quét dữ liệu lớn 1.000 lần, chi phí kiểm tra lặp hoặc truy cập các object có thể đáng quan tâm. Cần đo trên workload thật.

## 11. Linh hoạt và hiệu năng: từ object động đến bố trí dữ liệu

Map, List và JSON tree chủ yếu là **mô hình tổ chức logic**. Hiệu năng thực tế còn phụ thuộc cách runtime lưu dữ liệu, đường truy cập và tần suất biến đổi.

### 11.1. Những loại chi phí cần đo

| Nguồn chi phí | Khi nào đáng chú ý? | Câu hỏi cần hỏi |
| --- | --- | --- |
| Parse/serialize | Nhận/gửi nhiều JSON lớn | Có phải chuyển định dạng quá nhiều lần? |
| Cấp phát object và mảng | Dữ liệu nhiều nút, nhiều chuỗi và thuộc tính | Có thể dùng lô hoặc tái sử dụng bộ đệm không? |
| Tra cứu khóa động | Liên tục tìm thuộc tính hoặc Map entry | Có thể chuẩn hóa trường dùng lặp lại không? |
| Kiểm tra kiểu | Mọi phép biến đổi tự kiểm tra lại dữ liệu | Hợp đồng có được kiểm tra ở ranh giới chưa? |
| Truy cập bộ nhớ | Vòng lặp trên hàng triệu phần tử | Trường nào thường được đọc cùng nhau? |
| Chuyển bố trí | Đổi JSON/object sang typed array | Chi phí chuyển đổi được phân bổ trên bao nhiêu lượt xử lý? |
| Ghi/cập nhật | Dữ liệu sống lâu, cấu trúc thay đổi liên tục | Chỉ mục/cột phụ có cần đồng bộ không? |
| Đồng thời | Nhiều worker cùng cập nhật | Quyền sở hữu và khóa có làm nghẽn không? |

### 11.2. Mảng đối tượng so với mảng trường

Xét mô phỏng hạt cần cập nhật vị trí:

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 4, y: 5, vx: -1, vy: 1 }
];
```

Đây là danh sách các bản ghi ở mức logic. Trong JavaScript, không nên khẳng định các object nằm liên tục như mảng cấu trúc của C. Với workload thường chỉ dùng hai trường `x` và `vx`, có thể cân nhắc bố trí các mảng số:

```ts
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advanceX(
  state: ParticleColumns,
  deltaSeconds: number
): void {
  if (state.x.length !== state.vx.length) {
    throw new Error("Cột x và vx phải cùng độ dài");
  }

  for (let i = 0; i < state.x.length; i++) {
    state.x[i] += state.vx[i] * deltaSeconds;
  }
}
```

`Float32Array` biểu diễn số thực 32 bit; nó có thể làm tròn so với `number` JavaScript. Với mô phỏng số thực, sai số có thể chấp nhận nếu được quy định. Với tiền VND hoặc định danh nguyên lớn, **không chuyển sang Float32Array tùy tiện** vì có nguy cơ mất chính xác.

Cách bố trí trên thường được gọi là **Structure of Arrays (SoA)**. Nó có thể giúp CPU đọc liên tục các trường đang dùng, cải thiện locality và tạo điều kiện thuận lợi cho một số kỹ thuật vector hóa. Nhưng **SoA không tự bảo đảm nhanh hơn**, vì truy cập một hạt đầy đủ, cập nhật rải rác, chuyển đổi dữ liệu và quản lý nhiều mảng có thể làm tăng chi phí.

### 11.3. Cách tiếp cận Data Oriented Programming

Một sự phân chia hữu ích:

- Ở **ranh giới giao tiếp**, dùng JSON tree nếu dữ liệu phân cấp và cần tương thích nhiều hệ thống.
- Ở **mô hình nghiệp vụ**, dùng kiểu và bất biến rõ ràng, xác định nơi được phép thay đổi trạng thái.
- Ở **đoạn xử lý nóng**, cân nhắc bố trí dữ liệu theo mẫu truy cập đo được, ví dụ SoA hoặc xử lý theo lô.
- Ở **ranh giới chuyển đổi**, ghi rõ chi phí, thời điểm tạo bản sao và quyền sở hữu bộ đệm.

Không cần sử dụng SoA, ECS hoặc SIMD chỉ vì hệ thống “theo hướng dữ liệu”. Kỹ thuật nào phù hợp phải xuất phát từ hình dạng, số lượng, vòng đời và mục tiêu hiệu năng đã đo.

## 12. ECS, batch và SIMD liên hệ ra sao với biểu diễn động?

### 12.1. ECS: hệ thống cần kiểu component ổn định

Trong Entity–Component–System:

- **Entity** là định danh.
- **Component** mang dữ liệu như `Position`, `Velocity`, `Health`.
- **System** thực hiện hành vi trên các entity có component phù hợp.

Một hệ thống ECS có thể lưu component dưới dạng các tập dữ liệu đồng nhất để duyệt nhanh. Nếu mỗi component chỉ là `Map<string, unknown>`, mỗi system có thể phải kiểm tra kiểu và tra cứu khóa động trong vòng lặp. Điều này có thể làm mất một phần lợi ích của cấu trúc dữ liệu đồng nhất.

Tuy nhiên, metadata cấu hình hoặc phần mở rộng hiếm truy cập vẫn có thể linh hoạt. **Không cần làm mọi component động hoặc mọi component cứng nhắc**; hãy đặt hợp đồng chặt cho đường xử lý quan trọng, vùng mở cho nhu cầu mở rộng thực sự.

### 12.2. Xử lý theo lô (*batch processing*)

Một danh sách lớn gồm các bản ghi cùng schema thuận tiện cho xử lý theo lô:

```text
JSON events
   │ parse + validate
   ▼
List<Event> hợp lệ
   │ gom theo loại và theo batch
   ▼
Các phép biến đổi chuyên biệt
   │
   ▼
Kết quả + lỗi từng phần tử
```

Batch có thể giảm chi phí gọi hàm, điều phối I/O hoặc chuyển định dạng. Nhưng tăng kích thước lô có thể khiến phần tử đầu lô chờ lâu hơn và làm tăng bộ nhớ. Do đó, cần đo cả **thông lượng** lẫn **độ trễ đầu cuối**.

### 12.3. SIMD và dữ liệu đồng nhất

SIMD (*Single Instruction, Multiple Data*) cho phép cùng một chỉ thị thao tác trên nhiều phần tử dữ liệu. Cấu trúc số liên tục và phép tính ít phụ thuộc giữa các phần tử thường tạo điều kiện thuận lợi hơn cho SIMD so với một cây JSON hỗn hợp kiểu.

Dù vậy, một mảng typed array **không chứng minh** trình biên dịch hoặc engine đã tạo mã SIMD. Cần quan sát mã thực thi và profiler phù hợp. Đồng thời phải bảo toàn tính đúng đắn số học, kể cả sai số phép tính dấu phẩy động và trường hợp số phần tử không chia hết cho độ rộng vector.

## 13. Những rủi ro kiểu và bảo mật cần nghĩ tới

Cấu trúc động làm hệ thống linh hoạt, nhưng đầu vào không tin cậy có thể tạo ra lỗi có tác động vượt xa một thông báo sai kiểu.

### 13.1. Đường dẫn, trường thiếu và `null`

Ba tình huống dưới đây **không đồng nghĩa**:

```json
{}
```

```json
{"shipping": null}
```

```json
{"shipping": {"city": ""}}
```

- Không có `shipping`: trường chưa được cung cấp hoặc không áp dụng.
- `shipping=null`: bên gửi chủ động ghi một giá trị null.
- `shipping.city=""`: có cấu trúc địa chỉ, nhưng tên thành phố là chuỗi rỗng.

Schema cần nói rõ trường nào được thiếu, được null hoặc được rỗng; không nên dùng `if (!value)` một cách tùy tiện khi `0` và `false` là giá trị hợp lệ.

### 13.2. Khóa lạ và nguyên mẫu đối tượng

Object JavaScript thông thường có chuỗi nguyên mẫu (*prototype chain*). Khi xử lý khóa do người dùng cung cấp, đặc biệt các tên như `__proto__`, `constructor` hoặc `prototype`, cần tránh các phép trộn hoặc gán thuộc tính không được kiểm soát gây ảnh hưởng tới đối tượng khác.

`JSON.parse` tự nó không đồng nghĩa với prototype pollution. Rủi ro thường xuất hiện khi một chương trình **gán, trộn sâu hoặc diễn giải khóa** của dữ liệu ngoài theo cách không an toàn.

Các biện pháp phù hợp:

- Dùng schema để xác định tập khóa hợp lệ ở ranh giới quan trọng.
- Với bảng tra khóa động, cân nhắc `Map` hoặc object không có prototype nếu thích hợp.
- Tránh hợp nhất sâu dữ liệu không tin cậy vào object cấu hình nội bộ mà không lọc.
- Dùng cơ chế kiểm tra thuộc tính riêng, ví dụ `Object.hasOwn` trong môi trường hỗ trợ hoặc `Object.prototype.hasOwnProperty.call`.
- Áp dụng giới hạn số khóa, độ dài khóa và độ sâu dữ liệu.

### 13.3. Giới hạn tài nguyên khi xử lý cây JSON

Một tài liệu có thể hợp lệ về cú pháp nhưng quá lớn để xử lý hiệu quả. Ví dụ:

- Một List có hàng chục triệu phần tử.
- Một JSON tree có hàng chục nghìn tầng lồng nhau.
- Hàng triệu khóa khác nhau, mỗi khóa là chuỗi dài.
- Nhiều bản ghi hợp lệ riêng lẻ nhưng tổng tiền hoặc số lượng vượt giới hạn biểu diễn.

Cần giới hạn **byte đầu vào**, **số nút**, **độ sâu**, **số phần tử**, **độ dài chuỗi** và thời gian xử lý theo môi trường ứng dụng. Nếu parser đọc toàn bộ dữ liệu vào RAM trước khi kiểm tra, giới hạn phải được áp dụng từ giai đoạn nhận dữ liệu, không chỉ sau khi đã parse.

### 13.4. Không kiểm tra dữ liệu ở mọi nơi theo cùng một cách

Kiểm tra ở nhiều lớp có thể cần thiết, nhưng mỗi lớp nên có trách nhiệm:

- **Ranh giới đầu vào:** kiểm tra cú pháp, schema, kích thước, quyền truy cập.
- **Logic nghiệp vụ:** kiểm tra quy tắc không thể suy ra chỉ từ kiểu, như tồn kho hoặc điều kiện chuyển trạng thái.
- **Ranh giới lưu trữ:** bảo đảm tính toàn vẹn, khóa duy nhất và giao dịch khi cần.
- **Lõi tính toán:** giả định rõ dữ liệu đã hợp lệ; chỉ kiểm tra thêm những điều kiện liên quan tới thuật toán như tràn số.

Nếu một hàm tính tổng phải lặp lại tất cả kiểm tra JSON mỗi lần gọi, thường dấu hiệu cho thấy ranh giới dữ liệu chưa được tổ chức hợp lý.

## 14. Kiểm soát phiên bản schema khi dữ liệu tiến hóa

Với dữ liệu phân cấp trao đổi giữa nhiều dịch vụ, thay đổi cấu trúc là việc bình thường. Ví dụ phiên bản đầu dùng:

```json
{
  "schemaVersion": 1,
  "cartId": "C-102",
  "items": [
    { "sku": "A01", "quantity": 2, "unitPriceVnd": 12000 }
  ]
}
```

Phiên bản mới có thêm mã tiền tệ:

```json
{
  "schemaVersion": 2,
  "cartId": "C-102",
  "currency": "VND",
  "items": [
    { "sku": "A01", "quantity": 2, "unitPriceMinor": 12000 }
  ]
}
```

Không nên đơn giản đổi tên `unitPriceVnd` thành `unitPriceMinor` mà không quy định:

- Đơn vị `minor` là gì với từng loại tiền tệ?
- Dữ liệu v1 có được chấp nhận nữa không?
- Nếu v1 thiếu `currency`, có được suy mặc định VND không?
- Các bên nhận v2 có hiểu đúng khi giá trị tiền tệ không phải VND không?
- Nếu có thêm trường tùy chọn, bên đọc cũ xử lý ra sao?

Một cách quản lý là giải mã từng phiên bản đầu vào và **chuyển về một mô hình nội bộ thống nhất**, sau đó các phép biến đổi nghiệp vụ không phải rẽ nhánh theo mọi phiên bản.

```text
JSON v1 ─┐
         ├─ decoder + migration → CartDomain → phép xử lý
JSON v2 ─┘
```

Điều này giúp giữ tính linh hoạt ở lớp giao tiếp mà không truyền sự phức tạp của lịch sử schema vào toàn bộ lõi ứng dụng.

## 15. Quy tắc quyết định chọn biểu diễn

Khi bắt đầu một chức năng, hãy trả lời theo thứ tự:

1. **Đang mô tả khái niệm gì?** Là tập tra cứu theo khóa, một dãy phần tử hay một tài liệu phân cấp?
2. **Hợp đồng có ổn định không?** Trường nào bắt buộc, trường nào thật sự mở rộng?
3. **Ai cung cấp dữ liệu?** Dữ liệu từ mạng, file, plugin hoặc người dùng cần mức kiểm tra khác với dữ liệu do hàm nội bộ tạo.
4. **Mẫu truy cập chủ yếu là gì?** Tra cứu bằng khóa, duyệt tuần tự, duyệt nhánh sâu hay tính toán hàng loạt?
5. **Dữ liệu có bao nhiêu phần tử và sống bao lâu?** Một lần parse rồi dùng lâu khác với mỗi yêu cầu parse một lần.
6. **Ai được cập nhật?** Có cần bản chụp bất biến, đồng bộ trạng thái hoặc cơ chế chỉ bổ sung?
7. **Tiêu chí đánh giá là gì?** Tính đúng đắn trước; sau đó mới tới thông lượng, độ trễ, bộ nhớ, độ rõ ràng và chi phí bảo trì.

### 15.1. Bảng lựa chọn nhanh

| Nhu cầu | Biểu diễn khởi đầu phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Tra cứu nhanh theo ID | `Map<ID, DomainType>` hoặc chỉ mục phù hợp | Thiếu khóa, duy nhất, quyền cập nhật |
| Hiển thị thứ tự nhập hàng | `ReadonlyArray<CartLine>` | Trùng phần tử, rỗng, thay đổi thứ tự |
| Trao đổi đơn hàng qua API | JSON tree có schema | Kiểu, miền, phiên bản, kích thước |
| Lưu tùy chọn mở rộng plugin | Vùng object/Map có giới hạn kiểu | Quyền ghi, namespace khóa, quota |
| Xử lý hàng triệu giá trị số | Typed array hoặc bố trí theo cột nếu đo thấy hợp lý | Tính chính xác, chi phí chuyển đổi, bộ nhớ |
| Nhiều entity với component truy cập theo hệ thống | Có thể cân nhắc ECS | Mẫu truy vấn, thêm/xóa component, overhead |
| Cấu hình với một tập khóa đã biết | Kiểu dữ liệu/schema rõ ràng | Giá trị mặc định, tương thích phiên bản |
| Dữ liệu cây tự do cần trình xem | JSON tree với giới hạn độ sâu | Kích thước, vòng tham chiếu khi dùng object runtime |

## 16. Các lỗi phổ biến và cách sửa

| Nhầm lẫn | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| “JSON hợp lệ nghĩa là dữ liệu nghiệp vụ hợp lệ.” | Có thể thiếu trường, sai đơn vị hoặc sai miền | Parse cú pháp rồi validate hợp đồng |
| “Khai báo kiểu TypeScript đủ để bảo vệ API.” | Dữ liệu runtime vẫn sai | Dùng `unknown` ở ranh giới và decoder |
| “Map cho phép khóa tùy ý nên không cần schema.” | Không quản lý được khóa lạ và giá trị sai | Quy định miền khóa, kiểu giá trị và quyền cập nhật |
| “List có phần tử thì có thể truy cập chỉ số 0.” | Lỗi với mảng rỗng | Kiểm tra độ dài hoặc trả kết quả tùy chọn |
| “Cấu trúc JSON lồng nhau phản ánh hoàn hảo quan hệ nghiệp vụ.” | Trùng dữ liệu, liên kết nhiều-nhiều khó kiểm soát | Mô hình khóa tham chiếu và quan hệ rõ ràng |
| “Tất cả dữ liệu nên giữ dạng Map động.” | Kiểm tra kiểu rải khắp code, sai tên trường khó phát hiện | Chuyển về mô hình miền sau validate |
| “Readonly bảo đảm bất biến hoàn toàn lúc chạy.” | Dữ liệu vẫn bị sửa qua tham chiếu khác | Thiết kế quyền sở hữu, bản sao/đóng băng khi cần |
| “SoA, ECS hay SIMD luôn nhanh.” | Phức tạp hệ thống mà chưa chắc cải thiện hiệu năng | Dùng workload đại diện và benchmark |
| “Map nhanh hơn object trong mọi tình huống.” | Quyết định thiếu bằng chứng | Đo thao tác và kích thước thực tế |
| “Mọi giá trị JavaScript tuần tự hóa JSON nguyên vẹn.” | Mất `undefined`, Map entries hoặc độ chính xác số | Định nghĩa rõ quy tắc chuyển đổi |
| “Trường null và trường thiếu giống nhau.” | Áp sai giá trị mặc định hoặc quy tắc cập nhật | Công bố semantics của null và optional |
| “Một schema áp dụng mãi mãi.” | Bên gửi và nhận hiểu khác nhau qua thời gian | Phiên bản hóa và migration có kiểm chứng |

## 17. Bài tập thực hành

### Bài 1 — Chọn cấu trúc

Một dịch vụ có ba nhu cầu:

- Tra số lượt đăng nhập theo `userId`.
- Lưu thứ tự 100 hoạt động gần nhất.
- Nhận qua API một tài liệu hồ sơ người dùng gồm địa chỉ và danh sách sở thích.

Chọn Map, List hoặc JSON tree phù hợp cho từng nhu cầu và giải thích tại sao có thể dùng kết hợp cả ba.

### Bài 2 — Phát hiện lỗi hợp đồng

Cho đầu vào:

```json
{
  "cartId": "C-103",
  "items": [
    { "sku": "A01", "quantity": "2", "unitPriceVnd": 12000 },
    { "sku": "", "quantity": 1, "unitPriceVnd": -3 }
  ]
}
```

Nếu áp dụng bộ kiểm tra ở mục 8, những trường nào gây lỗi? Việc `quantity` chứa chuỗi `"2"` có được chuyển ngầm thành số không?

### Bài 3 — Tính thuần và quyền sở hữu

Tạo hàm tăng `quantity` của dòng hàng thứ hai trong một danh sách mà không sửa danh sách đầu vào. Viết rõ điều kiện khi danh sách có ít hơn hai dòng. Nếu danh sách có hai triệu dòng và được cập nhật liên tục, bạn muốn đo thêm chi phí nào trước khi chọn giải pháp tạo mảng mới?

### Bài 4 — JSON và Map

Đoạn mã sau tạo ra chuỗi nào?

```ts
const index = new Map<string, number>([
  ["A01", 12000]
]);

console.log(JSON.stringify(index));
console.log(JSON.stringify(Object.fromEntries(index)));
```

Vì sao? Nếu khóa Map là object, vấn đề gì xuất hiện khi chuyển sang JSON object?

### Bài 5 — Đánh giá thiết kế

Một hệ thống có JSON tree gồm 1 triệu bản ghi giá và số lượng; mỗi bản ghi được tính tổng một lần rồi loại bỏ. Một thiết kế đề xuất tạo ba mảng typed array để quét nhanh. Hãy nêu ít nhất năm phép đo hoặc tiêu chí cần dùng trước khi chọn phương án chuyển đổi.

### Bài 6 — Phiên bản hóa

API v1 dùng `unitPriceVnd`; API v2 dùng `currency` và `unitPriceMinor`. Đề xuất cách tiếp nhận cả hai phiên bản mà không phải sửa mọi hàm tính tiền. Chỉ ra điều kiện nào cần làm rõ trước khi cho phép đổi tiền tệ.

<details>
<summary>Gợi ý đáp án</summary>

- **Bài 1:** Map cho thống kê theo `userId`; List cho thứ tự 100 hoạt động; JSON tree cho tài liệu hồ sơ qua API. Cần kiểm tra dữ liệu ở ranh giới rồi dùng kiểu miền phù hợp.
- **Bài 2:** `items[0].quantity` là chuỗi, `items[1].sku` rỗng và `items[1].unitPriceVnd` âm. Bộ kiểm tra từ chối cả ba lỗi; không ép kiểu ngầm.
- **Bài 3:** Dùng `items.map((item, index) => index === 1 ? { ...item, quantity: item.quantity + 1 } : item)` sau khi xác minh có dòng thứ hai và số lượng mới hợp lệ. Cần đo cấp phát, thời gian sao chép, GC, quyền sở hữu và tần suất cập nhật.
- **Bài 4:** `"{}"` và `"{\"A01\":12000}"` (chuỗi JSON tương ứng). `Map` mặc định không được serialize entry trực tiếp. Với khóa object, chuyển sang object có khóa chuỗi có thể mất danh tính hoặc gây đụng khóa; nên dùng mảng cặp có định danh được mã hóa nếu cần.
- **Bài 5:** Đo chi phí parse/validate, chi phí chuyển đổi, thời gian quét lõi, thời gian đầu cuối, bộ nhớ đỉnh, cấp phát/GC, độ chính xác số, sai số kiểu và độ phức tạp bảo trì. Một lần quét có thể không đủ để bù chi phí chuyển đổi.
- **Bài 6:** Xây decoder/migration riêng cho v1 và v2, chuyển về một mô hình nội bộ có đơn vị rõ, rồi dùng chung hàm tính toán. Cần định nghĩa đơn vị nhỏ nhất, tỷ giá nếu có quy đổi, chính sách làm tròn, điều kiện tiền tệ hỗ trợ và giới hạn số.

</details>

## 18. Tóm tắt và thuật ngữ cần nhớ

- **Map:** cấu trúc ánh xạ khóa–giá trị; có thể linh hoạt về khóa nhưng vẫn cần hợp đồng.
- **List:** dãy phần tử, phù hợp khi thứ tự và thao tác duyệt có ý nghĩa.
- **JSON tree:** cấu trúc object–array–giá trị dùng để biểu diễn tài liệu; không tự bao hàm quy tắc nghiệp vụ.
- **Static type:** kiểu được kiểm tra trước lúc chạy trong phạm vi ngôn ngữ/công cụ.
- **Runtime validation:** kiểm tra cấu trúc và miền của giá trị khi chương trình đang chạy.
- **Schema:** hợp đồng về kiểu, trường, miền giá trị, quan hệ và phiên bản dữ liệu.
- **Unknown:** kiểu biểu diễn giá trị chưa biết trong TypeScript, buộc người viết kiểm tra trước khi sử dụng.
- **Tagged union:** tập biến thể có trường phân biệt loại dữ liệu.
- **Normalization:** chuyển giá trị về biểu diễn thống nhất theo quy tắc công bố.
- **Immutability:** không sửa giá trị đã tạo; khác với tính thuần của hàm và không đồng nghĩa không có bộ đệm mutable.
- **Data layout:** cách dữ liệu nằm trong bộ nhớ; ảnh hưởng đến tính cục bộ và chi phí truy cập.
- **AoS / SoA:** bố trí theo bản ghi / theo các mảng trường, có lợi ích tùy mẫu truy cập.
- **ECS:** cách tách định danh entity, dữ liệu component và system xử lý.
- **Batch processing / SIMD:** xử lý theo lô / một chỉ thị trên nhiều phần tử, cần điều kiện dữ liệu và phép đo thực tế.
- **Boundary:** ranh giới mà dữ liệu đi từ nguồn chưa tin cậy vào mô hình được phép sử dụng.
- **Ownership:** trách nhiệm kiểm soát việc thay đổi, chia sẻ và vòng đời của dữ liệu.

**Kết luận:** Map, List và JSON tree đem lại cách tổ chức dữ liệu linh hoạt, nhưng độ linh hoạt ấy đi kèm yêu cầu định nghĩa hợp đồng, kiểm soát kiểu và xử lý trường hợp thiếu hoặc sai. Trong Data Oriented Programming, giải pháp cân bằng là đặt kiểm tra tại ranh giới, chuyển dữ liệu về mô hình có ý nghĩa rõ ràng, tách phép xử lý khỏi cấu trúc lưu trữ khi khả thi và chỉ tối ưu bố trí bộ nhớ khi workload và số đo thực tế cho thấy cần thiết.
