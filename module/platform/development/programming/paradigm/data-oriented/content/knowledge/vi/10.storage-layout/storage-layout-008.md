# Biểu diễn văn bản, mã phân loại và bảng tra cứu

> **Chương:** Cấu trúc lưu trữ  
> **Module:** DATA_ORIENTED_PROGRAMMING — biểu diễn dữ liệu bằng hợp đồng rõ ràng, giảm trạng thái biến đổi không kiểm soát và tách phép xử lý khỏi mô hình dữ liệu; cân nhắc bố trí bộ nhớ, tính cục bộ (*locality*), ECS, xử lý theo lô và SIMD trên cơ sở workload và số đo.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Phân biệt **văn bản để hiển thị**, **định danh**, **giá trị phân loại** và **mã số dùng trong bộ nhớ**; tránh nhầm lẫn ý nghĩa nghiệp vụ của chúng.
2. Giải thích sự khác nhau giữa chuỗi Unicode, mã hóa UTF-8, đơn vị mã UTF-16 trong JavaScript, điểm mã (*code point*) và cụm ký tự hiển thị (*grapheme cluster*).
3. Chọn cách biểu diễn văn bản: chuỗi trực tiếp trong bản ghi, kho byte có offsets, hoặc từ điển các chuỗi được tham chiếu bằng mã.
4. Thiết kế **dictionary encoding** cho trường có ít giá trị phân biệt, có quy tắc rõ cho `null`, giá trị không biết và giá trị ngoài hợp đồng.
5. Xây dựng **bảng tra cứu** (*lookup table*) từ mã số sang mô tả và từ nhãn sang mã, xử lý đúng phiên bản và tính ổn định của mã.
6. Viết ví dụ TypeScript với `Map`, `Uint8Array`, `Uint16Array`, `Uint32Array`, `TextEncoder` và `TextDecoder`.
7. Ước lượng chi phí dung lượng, cấp phát, tra cứu, chuyển đổi và cập nhật; chọn giữa tiết kiệm bộ nhớ, dễ hiểu và tốc độ xử lý.
8. Kiểm thử tính toàn vẹn khi mã hóa/giải mã, đổi phiên bản từ điển, tái sắp xếp bản ghi, xử lý Unicode và dữ liệu không tin cậy.

## 2. Bài toán: một trường chuỗi nhưng nhiều vai trò

Giả sử ứng dụng quản lý một triệu mặt hàng trong kho. Mỗi bản ghi có:

```ts
type StockItem = Readonly<{
  itemId: string;
  sku: string;
  title: string;
  category: string | null;
  status: "active" | "paused" | "archived";
  quantity: number;
}>;
```

Các trường nhìn giống nhau ở chỗ phần lớn là chuỗi, nhưng ý nghĩa rất khác:

| Trường | Vai trò | Cách sử dụng phổ biến |
| --- | --- | --- |
| `itemId` | Định danh thực thể | Tìm chính xác, cập nhật, giữ liên kết |
| `sku` | Mã nghiệp vụ | Tìm kiếm, đối soát với hệ thống khác |
| `title` | Văn bản tự do | Hiển thị, tìm kiếm toàn văn |
| `category` | Giá trị phân loại có thể thiếu | Lọc, nhóm, thống kê, lập chỉ mục |
| `status` | Tập trạng thái hữu hạn | Kiểm tra điều kiện, lọc, xử lý theo nhánh |
| `quantity` | Dữ liệu số | Tính toán hàng loạt |

Nếu giữ mọi thứ dưới dạng object có chuỗi, mô hình có thể rất dễ đọc và đủ nhanh. Nhưng khi quét hàng triệu bản ghi theo `status` hay `category`, việc đọc chuỗi lặp lại có thể làm tăng chi phí lưu trữ, tra cứu hoặc xử lý; lúc đó có thể cân nhắc biểu diễn gọn hơn.

**Không được đổi tất cả chuỗi thành số chỉ để “tối ưu”.** Định danh, nhãn hiển thị và giá trị phân loại có các hợp đồng khác nhau. Cần xác định vai trò trước khi thay đổi biểu diễn.

### 2.1. Ba mức biểu diễn

```mermaid
flowchart LR
    A["API / JSON: chuỗi có ý nghĩa"] --> B["Validate + normalize"]
    B --> C["Mô hình miền: ID, category, status"]
    C --> D["Biểu diễn tính toán: codes, offsets, typed arrays"]
    D --> E["Lọc / nhóm / tính toán"]
    E --> F["Giải mã khi hiển thị / xuất JSON"]
```

Trong tư duy Data Oriented Programming, **mô hình logic** diễn đạt điều gì là hợp lệ; **bố trí lưu trữ** quyết định các bit và byte nằm đâu; **phép xử lý** tiêu thụ dữ liệu theo một hợp đồng rõ. Ba tầng không nhất thiết phải có cùng hình dạng.

## 3. Định nghĩa: text, identifier, category và code

### 3.1. Văn bản (*text*)

Văn bản như tên sản phẩm, mô tả, địa chỉ có thể:

- Có nhiều độ dài khác nhau.
- Chứa Unicode, dấu tiếng Việt, emoji, khoảng trắng và dấu câu.
- Thay đổi tương đối thường xuyên.
- Không có tập giá trị đóng; có thể gần như mọi bản ghi đều khác nhau.

Với loại này, mã hóa bằng từ điển chỉ có lợi đáng kể nếu có **nhiều giá trị lặp lại** hoặc workload thực sự cần index theo văn bản.

### 3.2. Định danh (*identifier*)

Mã `itemId`, `sku` hoặc mã đơn hàng có thể trông giống số, nhưng không nên tự chuyển thành số:

```text
"000123" ≠ "123" nếu mã là chuỗi có số 0 đầu.
"01-A" ≠ "1-A" nếu đó là hai mã hợp lệ khác nhau.
```

Định danh cần những đặc tính như duy nhất, ổn định, phạm vi hiệu lực, quy tắc chuẩn hóa và khả năng so khớp. Nếu phải truyền qua API, **mã bên ngoài** nên có hợp đồng ổn định. Một mã số ngắn nội bộ dùng làm vị trí trong mảng có thể thay đổi và không nên bị lộ như định danh nghiệp vụ.

### 3.3. Giá trị phân loại (*categorical value*)

Trường `status` chỉ nhận `"active"`, `"paused"`, `"archived"` là ví dụ *miền giá trị đóng*. `category` có thể là miền giá trị mở nhưng tổng số loại phân biệt thường nhỏ hơn nhiều so với số bản ghi.

Giá trị phân loại phù hợp để:

- Lọc theo bằng nhau.
- Nhóm và đếm.
- Dùng trong chỉ mục hoặc bitmap.
- Mã hóa thành số nhỏ để quét dày đặc.
- Gắn nhãn hiển thị qua bảng tra cứu.

### 3.4. Mã (*code*) có hai cấp độ

| Loại mã | Ví dụ | Độ ổn định |
| --- | --- | --- |
| **Mã nghiệp vụ hoặc giao thức** | `"active"`, `"SKU-001"`, `"VND"` | Phải ổn định theo hợp đồng/version |
| **Mã nén hoặc chỉ số trong từ điển** | `0`, `1`, `2` dùng trong một batch | Có thể chỉ có ý nghĩa trong **một bộ dữ liệu / phiên từ điển** |

Nếu dữ liệu A dùng mã số 1 cho `"active"`, còn dữ liệu B dùng mã số 1 cho `"paused"`, ghép hai cột mã trực tiếp sẽ làm sai kết quả. **Mã chỉ số không phải định danh ngữ nghĩa** nếu không có cùng từ điển hoặc quy tắc mã cố định.

## 4. Văn bản Unicode không đồng nghĩa một ký tự bằng một byte

Một chuỗi trong TypeScript/JavaScript sử dụng biểu diễn chuỗi theo **đơn vị mã UTF-16** ở cấp ngôn ngữ. Khi truyền hoặc lưu dạng UTF-8, độ dài tính theo byte có thể khác.

Ví dụ:

```ts
const text = "Cà phê";
console.log(text.length); // 6 đơn vị mã UTF-16

const bytes = new TextEncoder().encode(text);
console.log(bytes.length); // 8 byte UTF-8

const emoji = "🚀";
console.log(emoji.length); // 2 đơn vị mã UTF-16
console.log(new TextEncoder().encode(emoji).length); // 4 byte
```

Một ký tự hiển thị còn có thể gồm nhiều điểm mã Unicode. Ví dụ `"e\u0301"` là chữ `e` rồi dấu sắc kết hợp; người đọc có thể thấy một cụm ký tự, nhưng chuỗi chứa nhiều điểm mã.

Cần phân biệt:

| Khái niệm | Đơn vị | Khi nào quan trọng |
| --- | --- | --- |
| `string.length` trong JS | Đơn vị mã UTF-16 | Chỉ số chuỗi, một số giới hạn runtime |
| Số điểm mã Unicode | Unicode code point | Kiểm tra ký tự theo mã Unicode |
| Số cụm grapheme | Cụm ký tự người dùng nhìn thấy | Độ dài hiển thị, cắt văn bản theo “ký tự” |
| `TextEncoder.encode(...).length` | Byte UTF-8 | Giới hạn payload/file/network, cấp phát buffer |

**Không được** dùng `string.length` để ước lượng chính xác số byte UTF-8, hoặc cắt byte tùy ý giữa một ký tự nhiều byte rồi mong văn bản vẫn hợp lệ.

### 4.1. Mã hóa UTF-8 và giải mã

```ts
const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", { fatal: true });

const original = "Sản phẩm 🚀";
const encoded: Uint8Array = encoder.encode(original);
const restored = decoder.decode(encoded);

console.log(restored === original); // true với chuỗi hợp lệ này
```

`fatal: true` khiến decoder báo lỗi khi gặp chuỗi byte UTF-8 sai thay vì thay thế các byte lỗi một cách âm thầm. Điều này quan trọng khi kiểm tra file hoặc dữ liệu mạng có hợp đồng mã hóa nghiêm ngặt.

**Lưu ý về chuỗi bất thường:** JavaScript có thể chứa surrogate không ghép cặp. `TextEncoder` mã hóa chúng thành ký tự thay thế `U+FFFD`, nên không bảo toàn nguyên từng đơn vị mã của một chuỗi JavaScript bất kỳ. Nếu hợp đồng yêu cầu round-trip chính xác ở mức UTF-16, cần chính sách riêng; với văn bản Unicode hợp lệ, UTF-8 là lựa chọn trao đổi phổ biến.

### 4.2. Chuẩn hóa Unicode và so sánh chuỗi

Hai chuỗi có thể hiển thị rất giống nhau nhưng có dãy code point khác nhau:

```ts
const composed = "\u00E9"; // é, một code point
const decomposed = "e\u0301"; // e + dấu sắc

console.log(composed === decomposed); // false
console.log(
  composed.normalize("NFC") === decomposed.normalize("NFC")
); // true
```

Quyết định dùng NFC, NFKC, case folding, trim hay giữ nguyên phải là **quy tắc hợp đồng**. Không tự ý chuẩn hóa định danh hoặc tên pháp lý nếu việc đó có thể gộp hai giá trị vốn phải phân biệt.

### 4.3. Giới hạn đầu vào và an toàn

Với dữ liệu chưa tin cậy, cần giới hạn:

- Số byte UTF-8 trong request/file.
- Số byte hoặc số ký tự tối đa của một trường.
- Số phần tử và số chuỗi trong một lô.
- Độ dài cực đại của một giá trị văn bản.
- Cú pháp/miền ký tự hợp lệ đối với mã phân loại và định danh.

Với tên hiển thị, có thể cho phép đa dạng Unicode; với SKU, có thể chọn một mẫu chặt như `^[A-Z0-9-]{1,32}$`. Đây là hai chính sách khác nhau, không nên dùng một regex cho mọi trường.

## 5. Ba cách bố trí dữ liệu văn bản

### 5.1. Chuỗi trực tiếp trong từng bản ghi

```ts
const rows = [
  { itemId: "I1", category: "food", title: "Cà phê" },
  { itemId: "I2", category: "food", title: "Trà xanh" },
  { itemId: "I3", category: "tools", title: "Búa" }
];
```

Ưu điểm: dễ hiểu, thuận tiện với API và logic nghiệp vụ, dễ đọc khi debug. Nhược điểm có thể gồm nhiều object, tham chiếu, overhead runtime và truy cập phân tán khi quét lượng lớn dữ liệu.

Không thể mặc định rằng ba chuỗi `"food"` được cấp phát thành ba bản sao riêng trong mọi JavaScript engine. Runtime có thể tối ưu, intern hoặc chia sẻ một số chuỗi. Muốn so sánh bộ nhớ thực, hãy đo trên runtime và workload thực tế.

### 5.2. Kho byte cộng offsets (*offsets + values*)

Ta lưu tất cả byte UTF-8 liên tiếp trong một `Uint8Array`, và dùng `offsets` để xác định vùng byte của từng chuỗi:

```text
texts: ["An", "Cà", "B"]

UTF-8 bytes:
  [ A n | C à | B ]
    2      3    1      (số byte)

offsets:
  [0, 2, 5, 6]

Chuỗi thứ i nằm trong:
  bytes[offsets[i] ... offsets[i+1])
```

Cách này phù hợp khi cần truyền/lưu nhiều chuỗi trong cấu trúc cột, giảm số object trung gian hoặc quản lý bộ nhớ bằng buffer. Đổi lại, muốn lấy chuỗi thứ `i` phải đọc offsets rồi giải mã vùng byte; cập nhật một chuỗi khác độ dài có thể đòi hỏi tạo buffer mới hoặc một cấu trúc phức tạp hơn.

### 5.3. Mã từ điển (*dictionary encoding*)

Nếu trường `category` có rất ít giá trị phân biệt so với số bản ghi:

```text
categories:
  ["food", "food", "tools", null, "food"]

dictionary:
  0 = null (sentinel)
  1 = "food"
  2 = "tools"

codes:
  [1, 1, 2, 0, 1]
```

Thay vì đọc chuỗi ở mọi dòng, vòng lọc có thể so sánh số nguyên. Khi cần xuất JSON hoặc hiển thị, lấy lại nhãn từ từ điển.

**Hai biểu diễn có mục tiêu khác nhau**: byte pool đặc biệt hữu ích cho văn bản độ dài biến thiên; dictionary encoding thường hữu ích khi giá trị lặp lại nhiều. Chúng còn có thể kết hợp: từ điển nhãn cũng được lưu trong một kho UTF-8 duy nhất.

## 6. Chọn trường có đáng mã hóa từ điển không?

Hai khái niệm cần phân biệt:

- **Số dòng `N`:** số phần tử đang lưu.
- **Số giá trị phân biệt `K` (*cardinality*):** số nhãn khác nhau của một cột.

Ví dụ:

| Cột | N | K (giả định) | Nhận xét |
| --- | ---: | ---: | --- |
| `status` | 1.000.000 | 3 | Rất phù hợp để thử mã hóa số nhỏ |
| `category` | 1.000.000 | 100 | Nhiều giá trị lặp lại |
| `countryCode` | 1.000.000 | ~200 | Thường có miền giá trị kiểm soát |
| `sku` | 1.000.000 | 950.000 | Ít lặp, từ điển có thể ít lợi hơn |
| `title` | 1.000.000 | 800.000 | Cần đo; lookup và cập nhật có thể tốn |
| `itemId` | 1.000.000 | 1.000.000 | Mỗi ID duy nhất; ưu tiên hợp đồng tra cứu/định danh |

Các con số chỉ là **dữ liệu giả định** phục vụ phân tích, không phải đặc điểm mặc định của mọi sản phẩm.

### 6.1. Ước lượng dung lượng

Với cột có `N` dòng, `K` giá trị phân biệt, mã cố định rộng `w` byte:

\[
M_{\mathrm{dictionary}} \approx N \times w
+ M_{\mathrm{labels}} + M_{\mathrm{lookup}}
\]

Trong đó:

- `N × w` là dung lượng mảng mã.
- `M_labels` là byte/đối tượng cần lưu nhãn phân biệt.
- `M_lookup` là overhead tra cứu nhãn ↔ mã (nếu lưu).

Nếu 1 triệu dòng dùng `Uint16Array`, riêng cột codes cần khoảng:

\[
1.000.000 \times 2 = 2.000.000\ \text{byte}
\]

Chưa bao gồm từ điển, Map, các bảng khác và overhead. Đây là dung lượng **mảng mã**, không phải kết luận tổng bộ nhớ của cả hệ thống bằng 2 MB.

Trong JavaScript, mảng chuỗi có thể được intern/chia sẻ hoặc dùng biểu diễn khác nhau. Vì vậy, không nên tính “tiết kiệm được N lần độ dài chuỗi” mà không đo.

### 6.2. Khi K gần bằng N

Nếu hầu hết chuỗi là duy nhất, từ điển phải giữ gần như tất cả các chuỗi và thêm mảng codes. Lợi ích dung lượng có thể không còn. Một kho byte + offsets, một mảng chuỗi trực tiếp hoặc cấu trúc lưu trữ gốc có thể phù hợp hơn.

### 6.3. Tần suất đọc và cập nhật

Mã hóa từ điển có thể có lợi với workload:

- Quét hàng triệu mã để lọc/nhóm.
- Truy vấn cùng nhãn nhiều lần.
- Dữ liệu tương đối ổn định hoặc nạp theo batch.
- Chỉ cần giải mã nhãn khi hiển thị kết quả.

Đổi lại, khi liên tục thêm nhãn mới, đổi nhãn hoặc gộp dữ liệu nhiều nguồn, chi phí quản lý từ điển và chuyển mã có thể đáng kể. Cần đo tổng pipeline chứ không chỉ một vòng so sánh mã.

## 7. Mã phân loại cố định: hợp đồng ổn định theo phiên bản

Với trạng thái nghiệp vụ gồm ba giá trị, có thể chỉ định mã ổn định:

| Code | Trạng thái | Ý nghĩa |
| ---: | --- | --- |
| 0 | `null` hoặc chưa có trạng thái (nếu hợp đồng cho phép) | Sentinel dành riêng |
| 1 | `active` | Đang hoạt động |
| 2 | `paused` | Tạm dừng |
| 3 | `archived` | Lưu trữ |

Nếu `status` bắt buộc, không nên dùng 0 như một trạng thái hợp lệ; gặp 0 ở dữ liệu đầu vào có thể báo lỗi hoặc chỉ dùng nó làm giá trị sentinel nội bộ.

### 7.1. Kiểu miền tường minh

```ts
type Status = "active" | "paused" | "archived";

const STATUS_TO_CODE: Readonly<Record<Status, number>> = {
  active: 1,
  paused: 2,
  archived: 3
};

const CODE_TO_STATUS: readonly (Status | null)[] = [
  null, "active", "paused", "archived"
];
```

Đây là một hệ thống code ổn định **chỉ khi** các bên cùng tuân theo hợp đồng này và không tự thay đổi ý nghĩa. Không nên coi các phần tử của một `enum` được tự động đánh số là định dạng lưu trữ vĩnh viễn nếu dự án không cố định giá trị rõ ràng.

### 7.2. Giải mã theo chính sách rõ ràng

```ts
function decodeStatusCode(value: number): Status {
  if (!Number.isInteger(value) ||
      value < 1 || value >= CODE_TO_STATUS.length) {
    throw new RangeError("Mã trạng thái không hỗ trợ");
  }

  const result = CODE_TO_STATUS[value];
  if (result === null || result === undefined) {
    throw new RangeError("Mã trạng thái không hợp lệ");
  }
  return result;
}
```

Một mã chưa hỗ trợ **không nên tự động biến thành `active`**. Nếu đây là dữ liệu nhật ký, có thể đưa vào vùng cách ly để đọc lại sau khi nâng cấp decoder; nếu là lệnh thay đổi trạng thái, thường phải từ chối thực thi.

### 7.3. Trường hợp cần giá trị “unknown”

Có ít nhất ba khái niệm:

1. **Thiếu dữ liệu:** không cung cấp trạng thái hoặc `null`.
2. **Trạng thái hợp lệ tên "unknown":** nếu miền nghiệp vụ thực sự định nghĩa nó.
3. **Mã chưa được phiên bản này hỗ trợ:** bên nhận không biết diễn giải giá trị.

Không được gộp cả ba vào một code 0 mà không có chủ đích. Nếu chương trình cũ gặp code 4 của chương trình mới, không thể coi đó là “không có trạng thái”; nó là **một giá trị ngoài hợp đồng phiên bản cũ**.

## 8. Mã hóa từ điển động cho category

Với `category`, danh sách giá trị có thể mở rộng theo dữ liệu. Ta dùng từ điển theo từng bộ dữ liệu, trong đó:

- Code `0` được dành cho `null`.
- Nhãn hợp lệ nhận code từ `1`.
- Nhãn rỗng không được chấp nhận.
- Mỗi nhãn được chuẩn hóa theo chính sách của ứng dụng.
- Với `Uint16Array`, mã hợp lệ tối đa là `65535`.

### 8.1. Kiểu dữ liệu

```ts
type ItemForEncoding = Readonly<{
  itemId: string;
  category: string | null;
}>;

type PackedCategories = Readonly<{
  codes: Uint16Array;
  dictionary: ReadonlyArray<string>;
}>;
```

`dictionary[0]` trong ví dụ được dành riêng và không được giải mã như một category. Dùng mảng chuỗi nhỏ giúp code đơn giản; nếu từ điển rất lớn, bản thân nhãn có thể được lưu dưới dạng UTF-8 byte pool.

### 8.2. Mã hóa

```ts
function packCategories(
  items: readonly ItemForEncoding[]
): PackedCategories {
  const codes = new Uint16Array(items.length);
  const dictionary: string[] = [""]; // Code 0 dành cho null.
  const codeByName = new Map<string, number>();

  for (let i = 0; i < items.length; i++) {
    const rawCategory = items[i].category;

    if (rawCategory === null) {
      codes[i] = 0;
      continue;
    }

    // Giả sử kiểu đầu vào đã được kiểm tra runtime;
    // category phải là string | null.
    const name = rawCategory.trim();

    if (name.length === 0 || name.length > 64) {
      throw new RangeError("category phải dài 1..64");
    }

    let code = codeByName.get(name);
    if (code === undefined) {
      const nextCode = dictionary.length;

      if (nextCode > 0xFFFF) {
        throw new RangeError("Từ điển vượt 65535 nhãn");
      }

      code = nextCode;
      dictionary.push(name);
      codeByName.set(name, code);
    }

    codes[i] = code;
  }

  return {
    codes,
    dictionary: Object.freeze(dictionary.slice())
  };
}
```

Điểm đáng chú ý:

- `Set` hoặc `Map` tra nhãn giúp tránh thêm trùng.
- Code bắt đầu từ 1, không xung đột với sentinel 0.
- Code không bao giờ vượt miền `Uint16`; không có chuyển số âm hoặc tràn ngầm.
- Hàm trả ra từ điển chỉ đọc về mặt giao diện; riêng `codes` là typed array vẫn có phần tử có thể bị sửa ở runtime. Cần quy định ownership.
- Code được gán theo **thứ tự nhãn xuất hiện lần đầu**, nên chỉ có ý nghĩa trong bộ dữ liệu này trừ khi có chiến lược từ điển chung.

### 8.3. Giải mã

```ts
function categoryAt(
  packed: PackedCategories,
  index: number
): string | null {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= packed.codes.length) {
    throw new RangeError("index không hợp lệ");
  }

  const code = packed.codes[index];
  if (code === 0) return null;

  const label = packed.dictionary[code];
  if (label === undefined) {
    throw new Error("Code không có trong dictionary");
  }

  return label;
}

const source: ItemForEncoding[] = [
  { itemId: "I1", category: "food" },
  { itemId: "I2", category: "food" },
  { itemId: "I3", category: "tools" },
  { itemId: "I4", category: null }
];

const packed = packCategories(source);

console.log(Array.from(packed.codes)); // [1, 1, 2, 0]
console.log(categoryAt(packed, 2)); // "tools"
console.log(categoryAt(packed, 3)); // null
```

### 8.4. Code 1 không cố định giữa hai bộ dữ liệu

```ts
const a = packCategories([
  { itemId: "A1", category: "food" },
  { itemId: "A2", category: "tools" }
]);

const b = packCategories([
  { itemId: "B1", category: "tools" },
  { itemId: "B2", category: "food" }
]);

// a.codes[0] === 1 nhưng a.dictionary[1] === "food"
// b.codes[0] === 1 nhưng b.dictionary[1] === "tools"
```

**Không được** so sánh `a.codes[i]` với `b.codes[j]` như thể chúng cùng hệ mã. Muốn ghép hai batch, cần:

1. Giải mã mỗi code về nhãn rồi mã hóa lại bằng từ điển chung; hoặc
2. Xây bảng chuyển mã `oldCode → unifiedCode`; hoặc
3. Dùng một từ điển chung có phiên bản được quản lý từ đầu.

Nếu cần mã ổn định xuyên dịch vụ, hãy dùng mã nghiệp vụ cố định (`categoryId`) và coi dictionary index chỉ là biểu diễn vật lý.

## 9. Bảng tra cứu từ mã đến nhãn và ngược lại

Một **lookup table** là cấu trúc cho phép tìm thông tin theo khóa hoặc mã.

Có thể cần hai chiều:

```text
Mã số → nhãn
  1 → "food"
  2 → "tools"

Nhãn → mã số
  "food" → 1
  "tools" → 2
```

Nếu mã là số nguyên nhỏ, một mảng có thể giúp tra ngược bằng vị trí:

```ts
const labelsByCode = ["", "food", "tools"];
const name = labelsByCode[2]; // "tools"
```

Nếu cần tra theo chuỗi, dùng Map:

```ts
const codeByLabel = new Map<string, number>([
  ["food", 1],
  ["tools", 2]
]);

console.log(codeByLabel.get("food")); // 1
console.log(codeByLabel.get("unknown")); // undefined
```

Không tự coi `undefined` là code 0 nếu code 0 có nghĩa `null`. **Không tìm thấy nhãn** trong một từ điển hiện tại khác với **giá trị category thực sự là null**.

### 9.1. Tra cứu theo ID khác với nén bằng dictionary

Một bảng như:

```ts
type Category = Readonly<{
  id: string;
  code: string;
  displayNameVi: string;
}>;

const categoriesById = new Map<string, Category>();
```

có thể là **dữ liệu tham chiếu nghiệp vụ**. ID và code có thể phải ổn định giữa các hệ thống. Ngược lại, `dictionary[1]` trong một batch chỉ là một mã nén nội bộ. Cả hai có thể tồn tại cùng lúc:

```text
categoryId (bền vững) → Category metadata
dictionaryCode (cục bộ) → categoryId
```

Điều này cho phép nội bộ dùng số nhỏ để quét, nhưng API vẫn gửi mã bền vững có ý nghĩa.

### 9.2. Localization không nên đổi định danh

Giả sử category có ID ổn định `"CAT-FOOD"`:

```text
ID: CAT-FOOD
Tên tiếng Việt: Thực phẩm
Tên tiếng Anh: Food
Tên hiển thị có thể đổi theo locale
```

Không nên dùng `"Thực phẩm"` làm khóa liên kết duy nhất nếu hệ thống cần nhiều ngôn ngữ hoặc có thể đổi tên hiển thị. Khi đó khóa/ID tách khỏi label giúp bảo toàn liên kết.

## 10. Biểu diễn văn bản độ dài biến thiên bằng UTF-8 + offsets

Với văn bản tự do, dictionary encoding có thể ít lợi vì giá trị ít lặp. Một cách bố trí khác là lưu byte liên tục và offsets.

### 10.1. Hợp đồng của cột

Ta biểu diễn danh sách `(string | null)[]` bởi:

- `bytes: Uint8Array` — nối các chuỗi UTF-8 không null.
- `offsets: Uint32Array` — có độ dài `N + 1`; cột thứ `i` nằm trong `[offsets[i], offsets[i+1])`.
- `valid: Uint8Array` — 1 nếu phần tử là chuỗi (kể cả chuỗi rỗng), 0 nếu là null.

Dùng `valid` tách bạch **null** với **chuỗi rỗng**: cả hai có thể có vùng byte dài 0 nhưng ý nghĩa khác nhau.

### 10.2. Hàm đóng gói

```ts
type PackedText = Readonly<{
  bytes: Uint8Array;
  offsets: Uint32Array;
  valid: Uint8Array;
}>;

function packText(
  values: readonly (string | null)[]
): PackedText {
  const encoder = new TextEncoder();

  // Mỗi phần tử được mã hóa đúng một lần.
  const encoded = values.map((value) =>
    value === null ? null : encoder.encode(value)
  );

  let totalBytes = 0;
  for (const entry of encoded) {
    totalBytes += entry === null ? 0 : entry.length;
    if (totalBytes > 0xFFFFFFFF) {
      throw new RangeError(
        "Tổng bytes vượt miền offset Uint32"
      );
    }
  }

  const bytes = new Uint8Array(totalBytes);
  const offsets = new Uint32Array(values.length + 1);
  const valid = new Uint8Array(values.length);

  let cursor = 0;
  offsets[0] = 0;

  for (let i = 0; i < encoded.length; i++) {
    const entry = encoded[i];

    if (entry !== null) {
      valid[i] = 1;
      bytes.set(entry, cursor);
      cursor += entry.length;
    }

    offsets[i + 1] = cursor;
  }

  return { bytes, offsets, valid };
}
```

Thực tế cần thêm giới hạn số phần tử/byte và kiểm tra tài nguyên **trước khi cấp phát** theo chính sách của hệ thống. Miền offset của `Uint32Array` chỉ tới `2^32 - 1`; trong hệ thống cần một buffer lớn hơn, phải chia segment hoặc dùng định dạng offset rộng hơn có hỗ trợ phù hợp.

### 10.3. Hàm giải mã một phần tử

```ts
function textAt(
  column: PackedText,
  index: number
): string | null {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= column.valid.length) {
    throw new RangeError("index không hợp lệ");
  }

  const state = column.valid[index];

  if (state === 0) return null;
  if (state !== 1) {
    throw new Error("Cờ valid không hợp lệ");
  }

  const start = column.offsets[index];
  const end = column.offsets[index + 1];

  if (
    start === undefined ||
    end === undefined ||
    start > end ||
    end > column.bytes.length
  ) {
    throw new Error("Offsets không hợp lệ");
  }

  const decoder = new TextDecoder(
    "utf-8",
    { fatal: true }
  );

  return decoder.decode(column.bytes.subarray(start, end));
}

const column = packText(["An", "Cà", "", null]);

console.log(column.offsets.length); // 5
console.log(textAt(column, 0)); // "An"
console.log(textAt(column, 2)); // "" (chuỗi rỗng)
console.log(textAt(column, 3)); // null
```

### 10.4. Bất biến cột văn bản

Với `N` phần tử:

1. `offsets.length === N + 1`.
2. `valid.length === N`.
3. `offsets[0] === 0`.
4. `offsets[i] <= offsets[i+1]` cho mọi `i`.
5. `offsets[N] === bytes.length`.
6. Mỗi `valid[i]` chỉ bằng 0 hoặc 1.
7. Với `valid[i] === 0`, có thể quy định `offsets[i] === offsets[i+1]` để không lưu byte của giá trị null.
8. Mọi vùng byte có `valid[i] === 1` phải giải mã được thành UTF-8 hợp lệ nếu định dạng yêu cầu strict.

Nếu dữ liệu được đọc từ file/network, phải **kiểm tra các bất biến này** trước khi truy cập cột tùy ý. Các hàm đóng gói nội bộ tạo dữ liệu đúng theo hợp đồng, nhưng một buffer được tải từ nguồn ngoài có thể sai hoặc bị cắt.

### 10.5. Bộ nhớ gần đúng

Với `N` chuỗi và tổng `B` byte UTF-8:

\[
M_{\mathrm{packed}} \approx B + 4(N+1) + N
\]

Công thức này tính byte của ba typed array (`bytes`, `offsets`, `valid`) với mỗi cờ valid chiếm 1 byte. Chưa tính overhead của các object/ArrayBuffer, mảng `encoded` trung gian khi xây, GC, căn chỉnh hay bộ đệm kết quả giải mã.

Một validity bitmap thực sự có thể dùng khoảng `ceil(N/8)` byte thay vì `N` byte, nhưng truy cập/ghi bit phức tạp hơn. Chọn theo mức độ cần tối ưu và khả năng kiểm thử.

## 11. Mã hóa từ điển kết hợp với bố trí cột

Với một triệu bản ghi, chương trình có thể kết hợp:

- `itemId`: danh sách ID hoặc bảng tra cứu.
- `categoryCode`: `Uint16Array` với dictionary.
- `statusCode`: `Uint8Array` theo bảng mã cố định.
- `quantity`: `Uint16Array` nếu hợp đồng quantity tối đa là 65.535.
- `title`: byte pool UTF-8 + offsets.
- Một Map từ ID đến vị trí khi cần tra cứu nhanh theo ID.

### 11.1. Mô hình trong bộ nhớ

```ts
type StockColumns = Readonly<{
  itemIds: ReadonlyArray<string>;
  category: PackedCategories;
  titles: PackedText;
  statusCode: Uint8Array;
  quantity: Uint16Array;
}>;

function rowCount(data: StockColumns): number {
  const n = data.itemIds.length;

  if (
    data.category.codes.length !== n ||
    data.titles.valid.length !== n ||
    data.statusCode.length !== n ||
    data.quantity.length !== n
  ) {
    throw new Error("Các cột có độ dài khác nhau");
  }

  return n;
}
```

Tất cả cột phải có **cùng số dòng** và ý nghĩa vị trí được bảo toàn. Vị trí `i` ở mỗi cột phải mô tả **cùng một mặt hàng**, nếu không số lượng và trạng thái có thể bị gán cho sai ID.

### 11.2. Tạo dữ liệu từ mô hình đã xác thực

```ts
type StockRow = Readonly<{
  itemId: string;
  category: string | null;
  title: string;
  status: Status;
  quantity: number;
}>;

function packStockRows(
  rows: readonly StockRow[]
): StockColumns {
  const category = packCategories(rows);
  const titles = packText(rows.map((row) => row.title));
  const statusCode = new Uint8Array(rows.length);
  const quantity = new Uint16Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      !Number.isSafeInteger(row.quantity) ||
      row.quantity < 0 ||
      row.quantity > 65535
    ) {
      throw new RangeError("quantity ngoài miền Uint16");
    }

    // row.status đã thuộc union Status do decoder bảo đảm.
    statusCode[i] = STATUS_TO_CODE[row.status];
    quantity[i] = row.quantity;
  }

  return {
    itemIds: rows.map((row) => row.itemId),
    category,
    titles,
    statusCode,
    quantity
  };
}
```

**Đầu vào phải được xác thực ở ranh giới.** `StockRow` là khai báo TypeScript nhưng không tự kiểm tra JSON lúc chạy. Trong ví dụ, hàm vẫn kiểm tra `quantity` trước khi đưa vào typed array để tránh chuyển đổi sai miền; cần thêm decoder runtime cho `itemId`, `title`, `status` và `category` khi nhận dữ liệu ngoài.

### 11.3. Truy cập trở lại một dòng

```ts
function stockRowAt(
  data: StockColumns,
  index: number
): StockRow {
  const n = rowCount(data);
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= n) {
    throw new RangeError("index không hợp lệ");
  }

  return {
    itemId: data.itemIds[index],
    category: categoryAt(data.category, index),
    title: checkedTitleAt(data, index),
    status: decodeStatusCode(data.statusCode[index]),
    quantity: data.quantity[index]
  };
}
```

Hàm trên dựa vào bất biến rằng **`title` luôn là chuỗi, không phải null**. Thay vì dùng `textAt(...) ?? ""` để thay giá trị null thành chuỗi rỗng và vô tình che lỗi, hàm dùng `checkedTitleAt` để từ chối cột có giá trị trái hợp đồng. Hàm hỗ trợ được khai báo ngay bên dưới; khai báo hàm trong TypeScript/JavaScript có thể được sử dụng trước vị trí xuất hiện của nó trong tệp.

Để tránh tình huống đó, có thể viết chặt hơn:

```ts
function checkedTitleAt(
  data: StockColumns,
  index: number
): string {
  const value = textAt(data.titles, index);
  if (value === null) {
    throw new Error("title không được null");
  }
  return value;
}
```

Khi triển khai bản chính thức, cần xác thực thêm toàn bộ metadata của cột (độ dài, offsets, UTF-8, các cờ null) trước khi sử dụng dữ liệu tải từ nguồn ngoài; kiểm tra tại một vị trí không thay thế kiểm tra tính toàn vẹn tổng thể.

## 12. Lọc, nhóm và tổng hợp mà không giải mã chuỗi mỗi lượt

Một lợi ích đáng chú ý của mã phân loại là phép xử lý theo cột số.

### 12.1. Lọc theo trạng thái

```ts
function activePositions(
  data: StockColumns
): number[] {
  const n = rowCount(data);
  const result: number[] = [];

  for (let i = 0; i < n; i++) {
    if (data.statusCode[i] === STATUS_TO_CODE.active) {
      result.push(i);
    }
  }

  return result;
}
```

Mỗi vòng so sánh một code nhỏ, không cần giải mã `title` hay `category`. Đường xử lý chỉ đọc đúng cột `statusCode` mà nó cần.

### 12.2. Đếm theo category code

```ts
function countByCategory(
  packed: PackedCategories
): Map<string | null, number> {
  const counts = new Uint32Array(packed.dictionary.length);

  for (const code of packed.codes) {
    if (code >= counts.length) {
      throw new Error("Category code không tồn tại");
    }
    counts[code]++;
  }

  const result = new Map<string | null, number>();
  for (let code = 0; code < counts.length; code++) {
    if (counts[code] === 0) continue;

    const name =
      code === 0 ? null : packed.dictionary[code];
    if (name === undefined) {
      throw new Error("Từ điển không hợp lệ");
    }

    result.set(name, counts[code]);
  }

  return result;
}
```

Kết quả có khóa `null` nếu tồn tại dòng không có category. Nếu ứng dụng cần phân biệt `unknown` với `null`, phải thiết kế thêm mã/bitmap hoặc một union trạng thái rõ, không gộp ngầm.

### 12.3. Lưu ý về dữ liệu phân bố lệch

Một số category có thể chiếm 80% dòng, số khác rất hiếm. Điều đó ảnh hưởng tới:

- Khả năng nén bằng các phương pháp bổ sung như run-length/bit packing.
- Kích thước bucket chỉ mục.
- Lợi ích lọc trước khi đọc các cột đắt hơn.
- Khóa nóng trong cập nhật song song.

Cần benchmark cả phân bố đều và lệch. Một vòng lặp chỉ so sánh code có thể rất nhanh, nhưng nếu truy vấn trả 90% bản ghi, chi phí dựng kết quả và giải mã text vẫn có thể chiếm phần lớn thời gian.

## 13. Chỉ mục tra cứu ID và bảng codebook là hai cấu trúc khác nhau

Một hệ thống có thể đồng thời sử dụng:

```text
itemId → rowIndex
categoryText → categoryCode
categoryCode → categoryText
rowIndex → quantity/status/title
```

- **ID index** phục vụ tra cứu bản ghi cụ thể.
- **Dictionary** phục vụ nén và diễn giải giá trị phân loại.
- **Cột số** phục vụ quét hoặc tính toán.
- **Text pool** phục vụ lấy lại văn bản độ dài biến thiên.

### 13.1. Xây chỉ mục ID → vị trí

```ts
function buildIdPositions(
  ids: readonly string[]
): Map<string, number> {
  const result = new Map<string, number>();

  for (let i = 0; i < ids.length; i++) {
    const id = ids[i];

    if (id.length === 0 || result.has(id)) {
      throw new Error("ID rỗng hoặc trùng: " + id);
    }

    result.set(id, i);
  }

  return result;
}
```

Khi truy cập:

```ts
const positions = buildIdPositions(["I1", "I2", "I3"]);
const index = positions.get("I2");

if (index !== undefined) {
  console.log(index); // 1
}
```

`Map.get` có thể trả `undefined` khi không có khóa. **Không dùng `if (index)`** vì vị trí 0 là hợp lệ.

### 13.2. Vị trí hàng không phải ID bền vững

Nếu xóa phần tử, sort các cột, compact dữ liệu hoặc áp dụng `swap-remove`, vị trí của nhiều bản ghi có thể đổi. Mọi Map từ ID sang vị trí phải được cập nhật tương ứng.

Ví dụ với SoA, di chuyển hàng `i` yêu cầu di chuyển **mọi cột của cùng hàng**, không chỉ `quantity`. Kho văn bản offsets không hỗ trợ swap một phần tử độ dài biến thiên đơn giản như mảng số; có thể cần giữ một indirection từ ID tới slot hoặc tạo lại text pool theo batch.

## 14. Phiên bản từ điển và tính ổn định của mã

Dictionary encoding là một biểu diễn **phụ thuộc ngữ cảnh**. Một file có codes mà không có từ điển kèm theo thường không đủ để khôi phục ý nghĩa.

Một định dạng lưu trữ đơn giản có thể gồm:

```json
{
  "formatVersion": 1,
  "dictionaryId": "categories-v1",
  "dictionary": [null, "food", "tools"],
  "codes": [1, 1, 2, 0]
}
```

Đây là **minh họa logic**, không phải cách biểu diễn bit-level tối ưu. Trong định dạng nhị phân có thể lưu dictionary bytes, offsets, codes và checksum/schema metadata riêng.

### 14.1. Những gì phải tương thích

- `formatVersion`: cách đọc bytes/offsets/codes.
- `dictionaryId` hoặc fingerprint: bộ từ điển nào được dùng.
- Miền code và reserved values.
- Quy tắc chuẩn hóa nhãn.
- Ngữ nghĩa của `null`, unknown và biến thể không hỗ trợ.
- Quy tắc ghép hoặc nâng cấp giữa các dictionary.

Không được giả định `dictionaryId="categories-v1"` đã đủ nếu nội dung từ điển có thể thay đổi mà vẫn giữ ID. Cần quản lý phiên bản thực sự bất biến hoặc fingerprint nội dung đáng tin cậy.

### 14.2. Migration có thể thay đổi mã

Giả sử bảng cũ:

```text
v1: 1 = food, 2 = tools
v2: 1 = tools, 2 = food, 3 = books
```

Đọc cột code v1 bằng từ điển v2 sẽ hoán đổi ý nghĩa hai category. Cách an toàn:

1. Xác định dictionary của nguồn.
2. Giải mã hoặc tạo bảng chuyển mã `v1Code → v2Code`.
3. Dịch toàn bộ codes theo mapping đã kiểm tra.
4. Kiểm tra tổng số phần tử, số lượng từng category và mã ngoài miền.
5. Ghi định dạng mới kèm dictionary/version tương ứng.

Nếu code là **mã nghiệp vụ cố định** như status code ở mục 7, không nên tự gán lại code cũ cho một nghĩa mới. Hãy thêm code mới và thiết kế decoder hỗ trợ phiên bản thay vì tái sử dụng mã đã phát hành.

## 15. Quản lý null, unknown, rỗng và giá trị chưa hỗ trợ

Một lỗi thường gặp là dùng code 0 để đại diện cho mọi trường hợp bất thường.

| Tình huống | Ý nghĩa | Hướng biểu diễn |
| --- | --- | --- |
| `category=null` theo hợp đồng | Cố ý không có category | Sentinel 0 hoặc validity bitmap |
| `category=""` | Chuỗi rỗng | Từ chối hoặc cho phép theo hợp đồng, không mặc nhiên null |
| Category hợp lệ nhưng chưa có trong dictionary cục bộ | Giá trị mới cần thêm code | Mở rộng dictionary nếu chính sách cho phép |
| Category ngoài tập giá trị được phép | Dữ liệu sai hợp đồng | Decoder trả lỗi |
| Mã số không có trong dictionary | Buffer lỗi hoặc sai phiên bản | Từ chối/đối soát, không tự thay bằng giá trị khác |
| Phiên bản cũ không biết category mới | Unsupported value | Cách ly, giữ opaque hoặc cập nhật decoder |

Nếu cần phân biệt thêm **missing** ở API với `null`, thực hiện ở bước parse/validate trước khi chuyển thành cột. Một cột nullable không nhất thiết lưu thông tin “trường gốc từng vắng mặt hay có null” — trừ khi thêm metadata/bitmap tương ứng.

### 15.1. Cảnh giác với giá trị mặc định

`codes[i] = 0` có thể là mặc định của typed array mới cấp phát. Nếu ứng dụng coi 0 là null và quên ghi code của một dòng hợp lệ, lỗi có thể bị che thành “không có category”.

Cần:

- Đảm bảo mọi vị trí được ghi trong quá trình pack.
- Kiểm tra số phần tử đã xử lý.
- Chạy bất biến toàn cột ở test.
- Dùng status/flag khởi tạo hoặc giá trị sentinel riêng nếu thích hợp.
- Tránh coi “khởi tạo bằng 0” là bằng chứng category thật sự null.

## 16. Lookup bằng hash Map, array hay tìm nhị phân?

Tùy hình dạng khóa và truy vấn, có nhiều phương án:

| Cấu trúc | Truy vấn | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| `Map<string, number>` | Nhãn → code | Rõ ràng, linh hoạt | Overhead hash/object, phụ thuộc runtime |
| `Array<string>` | Code liên tục → nhãn | Truy cập trực tiếp theo vị trí | Mã phải trong miền, cần bảo vệ reserved values |
| Mảng sắp xếp + binary search | Tìm nhãn trong dictionary đã sort | Ít cấu trúc phụ, thuận tiện dữ liệu bất biến | So sánh chuỗi `O(log K)` và cần sort |
| Trie/prefix index | Tìm theo tiền tố | Hỗ trợ prefix query | Tốn bộ nhớ/triển khai phức tạp |
| Inverted index | Nhãn → danh sách row ID | Trả nhóm dòng nhanh | Phải cập nhật khi thêm/sửa/xóa |
| Bitmap/bitset | Lọc theo giá trị phân loại | Phù hợp một số workload phân tích | Kích thước/độ chọn lọc cần đo |

Một từ điển nhỏ có 3 nhãn có thể không cần `Map` riêng nếu mã do hợp đồng cố định. Với hàng trăm nghìn nhãn động, Map có thể hữu ích khi xây dictionary, nhưng cần cân nhắc bộ nhớ sau khi hoàn thành quá trình mã hóa: có thể bỏ `codeByName` nếu chỉ cần giải mã.

### 16.1. Mã từ điển khác inverted index

Dictionary:

```text
row 0 → categoryCode 1
row 1 → categoryCode 1
row 2 → categoryCode 2
```

Inverted index:

```text
categoryCode 1 → row IDs [0, 1]
categoryCode 2 → row IDs [2]
```

Dictionary giúp **biểu diễn cột gọn và quét theo code**. Inverted index giúp **đi thẳng đến các dòng có một code**. Cả hai có thể tồn tại đồng thời, nhưng index tăng bộ nhớ và chi phí cập nhật. Nếu thường quét toàn cột, không phải lúc nào inverted index cũng có lợi.

## 17. Cập nhật văn bản và từ điển

Không phải mọi layout đều phù hợp cập nhật tại chỗ.

### 17.1. Đổi category

Nếu một bản ghi đổi từ `"food"` sang `"tools"` và cả hai nhãn đã có trong dictionary, có thể chỉ cần đổi `codes[i]` (sau khi kiểm tra hợp đồng). Nếu nhãn mới chưa tồn tại:

- Có thể thêm nhãn vào dictionary và cấp code mới.
- Có thể gom các thay đổi rồi mã hóa lại cả batch.
- Có thể lưu phần “delta” riêng rồi compact theo lịch.
- Có thể từ chối nếu category là tập giá trị đóng.

Cần đảm bảo mọi index phụ và thống kê dẫn xuất được cập nhật.

### 17.2. Đổi title có độ dài khác

Trong kho UTF-8 + offsets, một chuỗi mới có số byte khác có thể đòi di chuyển các byte sau nó và cập nhật nhiều offsets. Vì vậy, kiểu cột liên tục thường thuận tiện hơn cho **đọc hàng loạt** hoặc **dữ liệu tương đối bất biến**, không nhất thiết thuận tiện cho mỗi thao tác sửa một chuỗi.

Các cách cân nhắc:

- Tạo lại chunk/batch có chứa phần tử đã sửa.
- Dùng một vùng append-only cho text mới và giữ offset/length riêng.
- Dùng indirection tới vùng byte không liên tục.
- Dùng cache object thuận tiện cập nhật, định kỳ tạo snapshot cột để quét.

Mỗi cách có chi phí phân mảnh, compaction, tìm kiếm và đồng bộ riêng. Chọn theo tỷ lệ đọc/ghi.

### 17.3. Ownership và bản sao

Một `Uint16Array` dù được đặt trong `Readonly<...>` vẫn có thể sửa phần tử lúc chạy. Nếu nhiều module cùng giữ tham chiếu, có thể vô tình thay đổi dữ liệu đã kiểm tra.

Với một snapshot bất biến:

- Không công khai buffer writable cho nơi chỉ cần đọc.
- Trả giá trị copy hoặc giao diện chỉ đọc phù hợp.
- Quy định rõ ai sở hữu bộ đệm khi chuyển giữa các worker.
- Nếu dùng SharedArrayBuffer, cần thiết kế đồng bộ và an toàn dữ liệu riêng.
- Khi thay dictionary, tránh để codes cũ tham chiếu từ điển mới mà chưa remap.

**Tính đúng đắn không đến từ việc đặt tên “readonly”; nó đến từ hợp đồng và quyền sở hữu thực tế.**

## 18. Chi phí tính toán và bộ nhớ trong hệ thống thật

Một bảng so sánh định hướng:

| Khía cạnh | Chuỗi trong object | UTF-8 + offsets | Dictionary code |
| --- | --- | --- | --- |
| Dễ đọc và debug | Cao | Cần giải mã | Cần tra dictionary |
| Cập nhật một chuỗi | Thường thuận tiện | Có thể tốn dời dữ liệu/compaction | Thuận tiện nếu code tồn tại |
| Mức lặp giá trị cần thiết | Không yêu cầu | Không yêu cầu | Có lợi hơn khi nhiều giá trị lặp |
| Truy cập ngẫu nhiên chuỗi | Trực tiếp | Đọc offsets và decode | Tra code rồi nhãn |
| Quét/lọc theo category | So sánh chuỗi | Thường phải decode/trích byte | So sánh số nguyên |
| Bộ nhớ overhead | Phụ thuộc runtime | Bytes + offsets + validity | Codes + labels + lookup |
| JSON API | Dễ serialize | Phải giải mã | Phải giải mã |
| Gộp nhiều batch | Đơn giản về mặt schema | Ghép offsets/buffers có kiểm soát | Cần hợp nhất hoặc remap dictionary |
| SIMD | Chuỗi không phải đầu vào số điển hình | Phụ thuộc thuật toán xử lý byte | Codes liên tục có thể hữu ích |
| Sai lệch khi cập nhật | Thường nằm trong object | Offsets và byte pool có thể lệch | Codes và dictionary có thể lệch |

### 18.1. Không đồng nhất “ít byte” với “nhanh hơn”

Dictionary có thể giảm dung lượng cột mã, nhưng một truy vấn hiển thị tên category cho 100% bản ghi vẫn phải giải mã nhãn. Nếu mã hóa rồi giải mã mỗi yêu cầu, thời gian chuyển đổi có thể lớn hơn lợi ích quét.

Với một phép lọc trả vài phần trăm dữ liệu, dùng code để lọc trước rồi chỉ giải mã text của các dòng được chọn thường hợp lý hơn. Cần đo CPU, memory, số lần decode, GC và latency.

### 18.2. Locality và cache

SoA đặt các mã category, status hoặc quantity trong mảng số tương đối liên tục. Khi chỉ cần đọc một trong các cột ấy, CPU có thể truy cập nhiều giá trị gần nhau hơn so với các object rời rạc.

Tuy nhiên:

- Lợi ích phụ thuộc kích thước dữ liệu, cache, kiểu CPU và runtime.
- Lấy nhiều trường của một bản ghi có thể bất lợi hơn một cấu trúc bản ghi gần nhau.
- Các nhánh tra dictionary ngẫu nhiên có thể tạo cache miss.
- Chuyển đổi giữa biểu diễn có thể cấp phát thêm bộ nhớ.

**Đường truy cập quan trọng hơn nhãn kiến trúc**: hãy biết ứng dụng đọc cột nào, với tần suất bao nhiêu, theo thứ tự gì.

### 18.3. SIMD và mã phân loại

Các mã số trong typed array có thể thích hợp cho:

- So sánh một code với nhiều phần tử.
- Tính số lượng theo nhóm.
- Tạo mask lọc.
- Kết hợp với các cột số để tính tổng.

Tuy vậy, dùng typed array **không chứng minh** JavaScript engine tạo lệnh SIMD. Cần dùng profiler/công cụ phù hợp và benchmark trên nền tảng đích. Nếu quét chỉ vài nghìn phần tử một lần, lợi ích vector hóa có thể nhỏ so với parse JSON và cấp phát.

## 19. ECS và hệ thống dùng văn bản/mã phân loại

Trong Entity–Component–System (ECS), các component nóng như `Position` hoặc `Velocity` thường chứa số và được system truy cập liên tục. Văn bản như `displayName` hoặc phân loại như `faction` có mô hình truy cập khác:

```text
EntityId → Position/Velocity (system di chuyển)
EntityId → NameId → text pool (UI khi cần)
EntityId → FactionCode (lọc theo phe)
FactionCode → metadata phe (bảng tra cứu)
```

Một hệ thống tính va chạm có thể không cần giải mã tên entity mỗi frame. Một hệ thống hiển thị chỉ giải mã những entity đang nhìn thấy. Một hệ thống phân đội có thể lọc bằng mã `FactionCode`.

### 19.1. Không phải mọi component đều nên dùng dictionary

Nếu một trò chơi chỉ có 1.000 entity và tên hiển thị cập nhật thường xuyên, giữ chuỗi trực tiếp có thể đơn giản hơn. Nếu có hàng triệu entity nhưng chỉ vài chục trạng thái, mã số có thể tiết kiệm bộ nhớ và giúp quét tốt hơn.

Vấn đề chính:

- Dữ liệu nào dùng trong đường xử lý nóng?
- Có bao nhiêu giá trị phân biệt?
- Bao lâu mới cần giải mã?
- Component có được di chuyển/compact thường xuyên không?
- Có yêu cầu mã ổn định qua save/load hoặc mạng không?

### 19.2. Bảng mã khi lưu game hoặc trao đổi mạng

Một code cục bộ có thể thay đổi khi khởi động lại. Nếu save file chỉ ghi code 2 mà không ghi dictionary/version, phiên sau có thể không biết code 2 nghĩa là gì.

Cần dùng ID ổn định hoặc lưu metadata codebook. Tránh để layout trong RAM vô tình trở thành hợp đồng file/network lâu dài.

## 20. An toàn dữ liệu và quyền riêng tư

Biểu diễn gọn hơn không tự làm dữ liệu an toàn hơn.

### 20.1. Unicode và tên dễ nhầm

Hai giá trị nhìn gần giống có thể khác code point, ví dụ chữ Latin và ký tự trông tương tự từ bảng chữ khác. Không nên dùng “nhìn giống nhau” để khẳng định cùng định danh.

Với tên miền, email, tên tài khoản, SKU hoặc định danh, cần quy tắc Unicode, case folding và chống ký tự dễ gây nhầm theo tiêu chuẩn/hợp đồng của lĩnh vực. Không áp dụng normalize một cách tùy tiện tới văn bản tự do, vì có thể phá ý nghĩa hoặc mất thông tin.

### 20.2. Dictionary và thông tin nhạy cảm

Nếu nhãn là email, số tài khoản hoặc thông tin cá nhân, tạo dictionary có thể làm một danh sách giá trị phân biệt trở nên dễ đọc và tra hơn. Hashing nhãn cũng **không tự trở thành ẩn danh hóa**; mã ít biến thể có thể bị dò hoặc ánh xạ ngược.

Cần áp dụng phân quyền, mã hóa lưu trữ/truyền tải, giới hạn log, retention và quy trình xóa dữ liệu phù hợp. Nếu dữ liệu nguồn cần xóa, các bản sao trong dictionary, index, cache và snapshot cũng cần được xử lý theo chính sách.

### 20.3. Payload độc hại và phân bổ tài nguyên

Một input có một triệu category khác nhau có thể khiến dictionary tăng nhanh. Một giá trị title dài hàng trăm MB có thể gây cấp phát lớn ngay ở bước mã hóa.

Cần giới hạn kích thước trước khi parse, kiểm tra cardinality và độ dài trường, kiểm soát tổng byte. Đừng mặc định dữ liệu từ hệ thống nội bộ luôn có miền hợp lệ.

## 21. Kiểm thử tính đúng đắn: từ byte tới ý nghĩa

Một phép mã hóa phải giữ đúng ý nghĩa dữ liệu trong phạm vi hợp đồng. Các ca kiểm thử cần gồm:

| Nhóm | Ca kiểm thử | Kỳ vọng |
| --- | --- | --- |
| UTF-8 | `"Cà phê"` | Encode/decode đúng |
| UTF-8 | Emoji `"🚀"` | 2 code unit UTF-16, 4 byte UTF-8 |
| Unicode normalization | Composed/decomposed | Chính sách NFC được áp dụng nhất quán nếu được yêu cầu |
| Văn bản rỗng | `""` | Phân biệt với null |
| Văn bản null | `null` | Cờ validity 0 |
| Byte hỏng | UTF-8 không hợp lệ | Decoder strict từ chối |
| Offsets | Giảm dần hoặc vượt bytes.length | Từ chối buffer |
| Category lặp | Hai dòng `"food"` | Cùng code trong cùng dictionary |
| Category null | `null` | Code 0 |
| Category sai | Chuỗi rỗng ngoài hợp đồng | Từ chối |
| Cardinality lớn | Vượt 65.535 giá trị | Không ghi tràn Uint16 |
| Hai dictionary khác thứ tự | Code 1 mang nghĩa khác | Không so mã trực tiếp |
| Mã lỗi | Code vượt độ dài dictionary | Từ chối |
| Trạng thái không biết | Code status 9 | Không tự diễn giải thành active |
| Dòng bị reorder | Các cột bị sort không đồng bộ | Kiểm thử phải phát hiện |
| Đổi title | Văn bản mới khác độ dài byte | Offsets và byte pool vẫn nhất quán |
| ID trùng | Hai dòng cùng ID trong index duy nhất | Từ chối theo hợp đồng |
| Tính toán | Đếm category trước/sau pack | Kết quả tương đương |

### 21.1. Ví dụ test cơ bản

```ts
const input = [
  "Cà phê",
  "",
  null,
  "🚀",
  "Trà xanh"
] as const;

const encodedText = packText(input);

for (let i = 0; i < input.length; i++) {
  if (textAt(encodedText, i) !== input[i]) {
    throw new Error("UTF-8 round-trip sai tại " + i);
  }
}

const inputCategories: ItemForEncoding[] = [
  { itemId: "I1", category: "food" },
  { itemId: "I2", category: "tools" },
  { itemId: "I3", category: null },
  { itemId: "I4", category: "food" }
];

const encodedCategories = packCategories(inputCategories);

for (let i = 0; i < inputCategories.length; i++) {
  if (
    categoryAt(encodedCategories, i) !==
    inputCategories[i].category
  ) {
    throw new Error("Category round-trip sai tại " + i);
  }
}
```

Các test trên kiểm tra round-trip nội bộ với chuỗi Unicode hợp lệ. Với dữ liệu ngoài, còn cần test buffer bị thay đổi, offset thiếu, dictionary sai và giá trị chưa hỗ trợ.

### 21.2. Test theo tính chất

Với dữ liệu được sinh ngẫu nhiên theo seed:

1. `decode(encode(values))` phải tương đương `values` theo chính sách chuẩn hóa đã công bố.
2. Code 0 chỉ xuất hiện ở dòng null (nếu đây là chính sách).
3. Mọi code khác 0 phải có một nhãn tại `dictionary[code]`.
4. Tổng số lần xuất hiện theo các code bằng `N`.
5. Số phần tử của tất cả các cột khớp nhau.
6. Đếm category trên mô hình object phải bằng đếm trên codes.
7. Gộp hai bộ mã theo phép remap phải tương đương giải mã từng bộ rồi ghép.
8. Chuyển đổi sang typed array không làm thay đổi giá trị trong miền hợp đồng.

Các ca biên như `N=0`, mảng một phần tử, category 65.535 giá trị, văn bản rỗng, surrogate không hợp lệ và byte UTF-8 lỗi cần test riêng; bộ sinh ngẫu nhiên có thể không tạo ra chúng.

## 22. Benchmark và chọn bố trí theo workload

Một benchmark công bằng cần so **cùng ngữ nghĩa kết quả** với nhiều biểu diễn:

- Object chứa chuỗi.
- UTF-8 + offsets.
- Dictionary codes với bảng tra.
- Hỗn hợp theo cột (category/status/quantity) và kho text.

### 22.1. Các workload đại diện

| Workload | Phép đo cần lấy | Điều thường quyết định |
| --- | --- | --- |
| W1: lọc `status=active` trên 1 triệu dòng | Latency, rows/s, cache/GC | So sánh code hoặc chuỗi |
| W2: nhóm `category` và đếm | Throughput, peak memory | Cardinality, phân bố lệch |
| W3: hiển thị 100 title | Thời gian giải mã và cấp phát | Random access, UTF-8 decoding |
| W4: cập nhật 10% title | Thời gian sửa, phân mảnh, rebuild | Cấu trúc có hỗ trợ update |
| W5: nạp JSON vào layout | Parse + validate + encode | Chi phí chuyển đổi ban đầu |
| W6: serialize kết quả ra JSON | Decode + format | Tính tương thích API |
| W7: ghép hai batch có dictionary riêng | Remap time, memory | Codebook và ổn định ID |
| W8: khởi tạo lại từ file | Load, validate, rebuild index | Version và độ bền hợp đồng |

### 22.2. Chỉ số nên báo cáo

- p50/p95/p99 latency cho truy vấn quan trọng.
- Thông lượng phần tử/giây hoặc MB/giây.
- Bộ nhớ đỉnh và dung lượng sau khi ổn định.
- Số lượng object/cấp phát và thời gian GC nếu đo được.
- Tổng thời gian parse/validate/pack/compute/decode.
- Cardinality và phân bố nhãn.
- Tỷ lệ đọc/ghi và độ trễ cập nhật.
- Số lần truy vấn tới dictionary hoặc ID index.
- Khả năng tái lập: phiên bản runtime, CPU, dữ liệu mẫu và seed.

### 22.3. Công thức đánh đổi chuyển đổi

Nếu một pipeline cần trả chi phí chuyển dữ liệu sang layout mới:

\[
T_{\mathrm{new}} = T_{\mathrm{encode}}
+ R \times T_{\mathrm{scan,new}}
+ T_{\mathrm{decode}}
\]

Trong khi giữ biểu diễn cũ:

\[
T_{\mathrm{old}} = R \times T_{\mathrm{scan,old}}
\]

Với `R` là số lượt quét, có thể thấy encode chỉ đáng giá khi lợi ích của nhiều lượt quét bù lại chi phí chuyển đổi và giải mã. Phải dùng phép đo thực thay vì mặc định SoA/dictionary luôn nhanh.

### 22.4. Không nhầm tối ưu bộ nhớ với tối ưu latency

Mã hóa từ điển có thể giảm footprint nhưng tăng thời gian khi cần dựng object từ các mã để trả API. Ngược lại, giữ chuỗi trực tiếp có thể thuận tiện hơn cho request hiển thị ngắn. Tối ưu phải theo **mục tiêu đo lường của hệ thống**, không theo kích thước một trường riêng lẻ.

## 23. Quy tắc quyết định nhanh

Khi lựa chọn biểu diễn, hỏi theo thứ tự:

1. **Vai trò trường:** nhãn hiển thị, định danh, category, status hay văn bản tự do?
2. **Hợp đồng:** trường bắt buộc/nullable? Mã bên ngoài ổn định không? Quy tắc Unicode nào được phép?
3. **Phân bố:** `N` và `K` bao nhiêu? Có nhiều giá trị lặp không? Có khóa rất nóng không?
4. **Mẫu truy cập:** quét theo cột, tra theo ID, hiển thị text hay tìm kiếm nội dung?
5. **Vòng đời:** nạp một lần đọc nhiều lần, hay cập nhật liên tục?
6. **Độ chính xác:** miền kiểu số, reserved code và null có được bảo toàn không?
7. **Tương thích:** dictionary có version và remap khi ghép batch không?
8. **Ownership:** ai được thay đổi buffer, khi nào snapshot có hiệu lực?
9. **Chi phí chuyển đổi:** encode/pack/decode có ăn hết lợi ích quét không?
10. **Khả năng kiểm thử:** có thể round-trip, rebuild và đối soát với mô hình logic không?

### 23.1. Bảng lựa chọn

| Nhu cầu | Gợi ý biểu diễn ban đầu | Điều cần kiểm chứng |
| --- | --- | --- |
| Tên hiển thị vài nghìn bản ghi | Chuỗi trong object | Độ rõ ràng, chi phí vừa đủ |
| Lưu văn bản tự do với hàng triệu dòng | UTF-8 + offsets nếu cần cột gọn | Decode, cập nhật, độ dài byte |
| Status có ba giá trị | Mã cố định nhỏ theo hợp đồng | Reserved values, version |
| Category K nhỏ, N lớn | Dictionary encoding | Cardinality, merge/remap, lookup |
| SKU cần tra nhanh | Map/index theo ID hoặc SKU | Duy nhất, chuẩn hóa, quyền cập nhật |
| Category có tên đa ngôn ngữ | Stable categoryId + lookup theo locale | Không dùng nhãn làm ID |
| Quét hàng triệu số lượng | Typed array nếu miền phù hợp | Không cắt/tràn, chi phí pack |
| Component ECS thường truy cập | Layout theo cột/archetype nếu workload phù hợp | Tốc độ truy cập, thay đổi entity |
| Dữ liệu biến động và cập nhật title liên tục | Object/mutable store hoặc append+compact | Chi phí cập nhật của byte pool |
| Payload JSON qua API | Chuỗi/ID có nghĩa bên ngoài | Schema và khả năng tương thích |

## 24. Lỗi thường gặp và cách tránh

| Nhầm lẫn | Hậu quả | Khắc phục |
| --- | --- | --- |
| Coi một ký tự luôn bằng một byte | Tính sai giới hạn và cắt UTF-8 hỏng | Phân biệt UTF-16, code point và UTF-8 bytes |
| Dùng `string.length` làm kích thước mạng | Ước lượng byte sai | Dùng phép đo UTF-8 thực |
| Chuẩn hóa mọi ID giống văn bản hiển thị | Có thể gộp ID khác nhau | Chính sách chuẩn hóa riêng theo trường |
| Chuyển SKU dạng chuỗi sang số | Mất số 0 đầu, sai định danh | Giữ mã theo hợp đồng |
| Dùng dictionary code làm ID bền vững | Ghép dữ liệu từ batch khác bị sai | Dùng stable ID hoặc remap |
| Dùng 0 cho mọi giá trị lỗi | Mất phân biệt null, unknown, unsupported | Dành mã/bitmap và lỗi rõ |
| Cho category mới tự tràn `Uint16` | Code có thể bị cắt/biến đổi | Kiểm tra cardinality trước gán |
| Giữ codes nhưng bỏ dictionary khi lưu file | Không thể giải mã | Lưu dictionary/version đi kèm |
| Đổi dictionary nhưng không remap codes | Sai ý nghĩa phân loại | Migration có kiểm thử |
| Cho rằng typed array readonly runtime | Module khác vẫn sửa được | Quyền sở hữu, copy/snapshot |
| Cập nhật một cột mà không cập nhật các cột khác | Trộn dữ liệu các thực thể | API update đồng bộ tất cả cột |
| Dùng text pool khi mỗi chuỗi đổi liên tục | Tốn compact/rebuild | Chọn layout theo tỷ lệ cập nhật |
| Kết luận dictionary luôn tiết kiệm RAM | Runtime có thể chia sẻ chuỗi; overhead lookup | Đo bộ nhớ thực |
| Bỏ parse/encode khi benchmark | Ước lượng lợi ích toàn hệ thống sai | Đo end-to-end |
| Đồng nhất SoA với SIMD | Khẳng định tối ưu chưa có chứng cứ | Profile/benchmark runtime thực |
| Ghi nguyên dictionary nhạy cảm vào log | Rò dữ liệu phân biệt | Kiểm soát quyền/log/retention |

## 25. Bài tập thực hành

### Bài 1 — Phân loại ý nghĩa trường

Một bảng có `userId`, `displayName`, `countryCode`, `accountStatus` và `bio`. Hãy phân loại trường nào là định danh, nhãn hiển thị, giá trị phân loại có miền đóng và văn bản tự do. Đề xuất biểu diễn lưu trữ cho workload có 2 triệu dòng nhưng chỉ thường lọc theo status/country.

### Bài 2 — Byte và Unicode

Dự đoán `.length` trong JavaScript và độ dài UTF-8 của `"Cà phê"` và `"🚀"`. Vì sao không dùng độ dài JS để giới hạn chính xác payload 10 KB?

### Bài 3 — Dictionary encoding

Cho categories:

```text
["books", null, "tools", "books", "food", "tools"]
```

Sử dụng code 0 cho null và cấp code 1,2,... theo thứ tự xuất hiện lần đầu. Viết dictionary và codes. Nếu một bộ dữ liệu khác duyệt `"tools"` trước `"books"`, có được so sánh mã code giữa hai bộ không?

### Bài 4 — Codebook ổn định

Hai dịch vụ dùng một cột status. Dịch vụ A gán `1=active, 2=paused`; dịch vụ B gán `1=paused, 2=active`. Chỉ ra hậu quả khi trộn dữ liệu và đề xuất cách lưu mã trên API và trong bộ nhớ.

### Bài 5 — Null và chuỗi rỗng

Trong kho UTF-8 có offsets, giá trị `""` và `null` đều tạo vùng byte dài 0. Bạn cần lưu thêm gì để giải mã chính xác? Nếu cần phân biệt “trường thiếu” từ JSON và `null`, bước nào nên xử lý sự khác nhau?

### Bài 6 — Kiểm tra buffer

Viết hàm kiểm tra cột `PackedText`: offsets có độ dài `N+1`, bắt đầu bằng 0, không giảm, kết thúc bằng `bytes.length`, valid chỉ 0/1. Giải thích khi nào cần kiểm tra UTF-8 strict.

### Bài 7 — Tính tổng theo category

Từ `PackedCategories`, viết hàm đếm số lần mỗi code xuất hiện và chuyển kết quả thành nhãn. Điều gì xảy ra nếu có code lớn hơn số mục dictionary? Nên trả lỗi hay tự gán category mặc định?

### Bài 8 — Cập nhật dữ liệu cột

Có một triệu title trong text pool. Mỗi giây 10% title thay đổi độ dài. Phân tích vì sao sửa trực tiếp trong một buffer liên tục có thể tốn chi phí; đề xuất phương án layout khác và benchmark cần thực hiện.

### Bài 9 — Chọn layout theo số liệu

Có 1 triệu dòng, 50 category phân biệt và 900.000 title phân biệt. So sánh dictionary encoding cho category và title. Liệt kê cả dung lượng mã, dictionary, map lookup, chi phí encode/decode và cách cập nhật.

### Bài 10 — ECS và mã phân loại

Một mô phỏng có 500.000 entity, mỗi entity có Position, Velocity, Faction và DisplayName. System chuyển động chạy mỗi frame; UI chỉ vẽ 2.000 entity. Gợi ý cách bố trí và thời điểm nên giải mã DisplayName. Cần đo gì trước khi triển khai SIMD?

### Bài 11 — Migration từ điển

File v1 lưu `dictionary=[null,"food","tools"]` cùng `codes=[1,2,1]`. File v2 lưu `dictionary=[null,"tools","food","books"]`. Viết bảng remap từ v1 sang v2 và kết quả codes sau chuyển. Chỉ ra bất biến cần kiểm thử.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** `userId` là định danh ổn định; `displayName` là nhãn; `countryCode` và `accountStatus` là phân loại; `bio` là văn bản tự do. Có thể giữ ID rõ ràng, mã hóa status/country bằng code có hợp đồng, dùng text pool nếu thực sự cần và đo workload.

**Bài 2.** `"Cà phê".length=6` nhưng UTF-8 dài 8 byte; `"🚀".length=2` nhưng UTF-8 dài 4 byte. `length` đếm đơn vị mã UTF-16, không phải số byte mạng.

**Bài 3.** `dictionary=[null,"books","tools","food"]`; `codes=[1,0,2,1,3,2]`. Hai từ điển cấp code khác nhau thì không được so code trực tiếp; cần giải mã hoặc remap.

**Bài 4.** Cùng code mang hai nghĩa khác nhau nên thao tác lọc/nhóm/hiển thị sai. Dùng mã API ổn định, version rõ, từ điển theo bộ dữ liệu trong bộ nhớ có thể remap khi cần.

**Bài 5.** Dùng validity bitmap/byte hoặc sentinel riêng để phân biệt chuỗi rỗng với null. Missing của JSON được kiểm tra ở bước parse/validate trước khi chuyển về mô hình miền.

**Bài 6.** Kiểm tra độ dài, `offsets[0]=0`, các offsets không giảm và nằm trong miền byte, offset cuối đúng chiều dài, valid chỉ 0/1. Khi đọc byte từ nguồn ngoài theo hợp đồng UTF-8, dùng decoder strict để phát hiện byte hỏng.

**Bài 7.** Có thể duyệt `codes`, tăng bộ đếm rồi giải mã nhãn qua dictionary. Code ngoài miền là lỗi dữ liệu/phiên bản, không nên gán mặc định làm thay đổi kết quả.

**Bài 8.** Title mới dài hơn/nhỏ hơn có thể làm dời nhiều byte và đổi offsets. Cân nhắc append-only + indirection, chunk nhỏ có thể xây lại, hoặc giữ object cho phần mutable rồi định kỳ compact. Đo update latency, fragmentation, memory, compaction và tốc độ đọc.

**Bài 9.** Category có `K=50 \ll N`, thường phù hợp dictionary; title có `K=900.000`, từ điển giữ gần hết chuỗi và thêm codes nên cần đo xem có đáng không. Tính cả bộ nhớ JS thực và chi phí chuyển đổi.

**Bài 10.** Position/Velocity ở các mảng số hoặc archetype phù hợp system nóng; Faction ở code; DisplayName có thể nằm trong pool và chỉ giải mã khi UI cần. Đo tốc độ quét, bộ nhớ, chi phí truy cập ngẫu nhiên, update và xác minh SIMD thực sự.

**Bài 11.** Remap `0→0, 1→2, 2→1`; `codes=[2,1,2]`. Kiểm tra tổng số phần tử không đổi và mọi dòng sau giải mã vẫn có đúng category ban đầu.

</details>

## 26. Bảng kiểm trước khi phát hành

- [ ] Đã phân biệt nhãn hiển thị, định danh, category và mã cục bộ.
- [ ] Đã có hợp đồng chuẩn hóa Unicode cho từng loại trường.
- [ ] Đã giới hạn byte, độ dài, cardinality và số phần tử trước cấp phát lớn.
- [ ] Đã phân biệt null, chuỗi rỗng, missing và giá trị chưa hỗ trợ.
- [ ] Đã chọn kiểu code đủ miền và reserved values.
- [ ] Dictionary được lưu/truyền cùng code khi cần giải mã lâu dài.
- [ ] Có version hoặc ID từ điển không bị thay nghĩa.
- [ ] Có quy tắc remap khi ghép dữ liệu nhiều bộ.
- [ ] Offsets UTF-8 được kiểm tra monotonic, đúng cận và decoding strict nếu cần.
- [ ] Các cột cùng số dòng và không bị lệch khi sort/delete/compact.
- [ ] Ownership của typed arrays và vùng mutable đã được chỉ rõ.
- [ ] Có kiểm thử round-trip và test buffer sai.
- [ ] Đã so sánh chi phí encode, decode, query, update, GC và bộ nhớ đỉnh.
- [ ] Không suy từ việc dùng SoA/typed arrays rằng tự động có SIMD.
- [ ] Đã xác minh dữ liệu nhạy cảm không bị lộ qua dictionary/index/log.

## 27. Thuật ngữ và kết luận

- **Text / văn bản:** nội dung chuỗi có thể dài, đa dạng Unicode và mang ý nghĩa hiển thị.
- **Identifier / định danh:** giá trị dùng để xác định thực thể trong một phạm vi/hợp đồng.
- **Categorical value:** giá trị thuộc một tập nhãn hoặc trạng thái phân biệt.
- **Codebook / dictionary:** bảng ánh xạ từ code sang nhãn hoặc ngược lại.
- **Dictionary encoding:** lưu mã nhỏ cho các giá trị lặp lại, kèm từ điển giải mã.
- **Local code:** mã có ý nghĩa trong một từ điển/batch, không mặc nhiên ổn định.
- **Stable domain ID:** mã nghiệp vụ bền vững, có quy tắc phiên bản và không đổi nghĩa tùy tiện.
- **UTF-8:** cách mã hóa Unicode bằng chuỗi byte độ dài biến thiên.
- **UTF-16 code unit:** đơn vị mã được dùng cho `string.length` trong JavaScript.
- **Code point / grapheme cluster:** điểm mã Unicode / cụm ký tự được người dùng nhìn thấy.
- **Normalization:** quy tắc đưa giá trị về dạng được công bố như NFC hoặc chuẩn hóa category.
- **Offsets + values:** cách lưu dữ liệu độ dài biến thiên bằng kho byte và vị trí bắt đầu/kết thúc.
- **Validity bitmap:** tập cờ đánh dấu phần tử có giá trị hay null.
- **Cardinality:** số giá trị phân biệt trong một cột.
- **Lookup table:** cấu trúc tra cứu theo khóa hoặc code.
- **Inverted index:** ánh xạ từ một giá trị tới danh sách vị trí hoặc ID mang giá trị đó.
- **SoA / AoS:** bố trí các trường thành cột / nhóm trường theo bản ghi.
- **Locality:** mức gần nhau của dữ liệu được truy cập và khả năng tận dụng cache.
- **ECS:** kiến trúc Entity–Component–System để tổ chức dữ liệu component và system xử lý.
- **SIMD:** cơ chế một chỉ thị xử lý nhiều phần tử; cần kiểm chứng trên runtime.
- **Ownership:** quy tắc ai có thể sửa, chia sẻ và giải phóng dữ liệu.

**Kết luận:** Biểu diễn văn bản, mã phân loại và bảng tra cứu là bài toán tách **ý nghĩa dữ liệu** khỏi **cách lưu trong bộ nhớ**. Chuỗi trực tiếp giúp dễ hiểu; UTF-8 cùng offsets giúp quản lý dữ liệu có độ dài biến thiên; dictionary encoding có thể giảm chi phí khi nhiều giá trị lặp và giúp quét theo code. Mọi tối ưu phải giữ nguyên định danh, miền giá trị, null, phiên bản và khả năng giải mã. Theo tư duy Data Oriented Programming, hãy chọn bố trí theo mẫu truy cập thực tế và đo trọn pipeline trước khi đánh đổi tính dễ bảo trì để lấy dung lượng hoặc tốc độ.
