# Xử lý trường thiếu, trường dư và biến thể chưa được hỗ trợ

> **Chương:** Hợp đồng dữ liệu  
> **Module:** Data Oriented Programming (DOP) — mô tả dữ liệu và hợp đồng rõ ràng, chuyển dữ liệu chưa tin cậy thành mô hình hợp lệ, giảm trạng thái biến đổi và tách xử lý khỏi biểu diễn dữ liệu. Khi cần hiệu năng, đánh giá thêm bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **trường thiếu** (*missing field*), trường có giá trị `null`, giá trị rỗng, giá trị sai kiểu và **trường dư/không nhận diện** (*unknown/extra field*).
2. Chọn chính sách xử lý trường thiếu: bắt buộc, tùy chọn, mặc định có chủ đích, tính từ trường khác hoặc chỉ hợp lệ theo một điều kiện.
3. So sánh chính sách **từ chối**, **bỏ qua** và **lưu giữ có kiểm soát** đối với trường dư; nêu được tác động đến tính đúng đắn và tương thích phiên bản.
4. Nhận diện **biến thể chưa được hỗ trợ** trong dữ liệu dùng trường phân biệt (*discriminator/tag*) và biết khi nào cần từ chối, cách ly hoặc chuyển tiếp mà chưa diễn giải.
5. Viết bộ giải mã TypeScript nhận `unknown`, trả kết quả phân biệt thành công/thất bại, với lỗi có đường dẫn và mã lỗi.
6. Thiết kế hợp đồng có khả năng tiến hóa mà không biến việc chấp nhận trường mới thành lỗ hổng nghiệp vụ hoặc rủi ro mất dữ liệu.
7. Kiểm thử các ranh giới dữ liệu và đánh giá chi phí kiểm tra trong pipeline, dữ liệu theo lô và luồng xử lý hiệu năng cao.

## 2. Vì sao ba trường hợp này dễ gây lỗi?

Giả sử một ứng dụng giỏ hàng nhận các sự kiện sau:

```json
{
  "schemaVersion": 1,
  "kind": "item-added",
  "eventId": "E-201",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 2
}
```

Sự kiện biểu diễn: *thêm hai sản phẩm SP-01 vào giỏ C-102*. Sau một thời gian, ứng dụng có thể gặp dữ liệu từ những phiên bản khác:

- **Trường thiếu:** Không có `quantity`; mã xử lý không biết thêm bao nhiêu sản phẩm.
- **Trường dư:** Có `discountPercent` mà phiên bản hiện tại chưa định nghĩa.
- **Biến thể mới:** `kind="item-returned"` nhưng chương trình chỉ hỗ trợ `item-added` và `cart-closed`.

Nếu mỗi đoạn mã tự giải thích những khác biệt này, hệ thống sẽ có các hành vi mâu thuẫn: một chỗ âm thầm đặt số lượng bằng 1; chỗ khác đặt bằng 0; một chỗ bỏ qua loại sự kiện mới; chỗ khác coi nó như sự kiện cũ.

Trong **Data Oriented Programming**, hợp đồng dữ liệu phải nói rõ **hình dạng nào được phép đi vào lõi xử lý** và những trường hợp khác được phản hồi ra sao. Các nhánh kiểm tra nên tập trung ở ranh giới, để phép biến đổi phía sau có đầu vào xác định.

### 2.1. Ba câu hỏi khác nhau

| Tình huống | Câu hỏi | Ví dụ | Rủi ro chính |
| --- | --- | --- | --- |
| **Thiếu trường** | Trường bắt buộc có xuất hiện không? | Thiếu `quantity` | Không đủ thông tin để thực hiện hành vi |
| **Dư trường** | Có khóa mà hợp đồng hiện tại không biết không? | `discountPercent` | Bỏ sót quy tắc quan trọng hoặc lộ dữ liệu không mong muốn |
| **Biến thể không hỗ trợ** | Toàn bộ bản ghi thuộc loại nghiệp vụ nào? | `kind="item-returned"` | Diễn giải sai hành vi hoặc mất sự kiện |

Một trường có tên đúng nhưng **sai kiểu** (ví dụ `quantity="2"`) là một lỗi khác với thiếu trường. Một trường tùy chọn có giá trị `null` cũng không mặc nhiên tương đương trường không tồn tại.

## 3. Mô hình đầu vào và ranh giới tin cậy

Ta dùng hai biến thể sự kiện được hỗ trợ trong **phiên bản schema 1**:

- `item-added`: thêm mặt hàng vào giỏ, cần `sku` và `quantity`, có thể có `note` tùy chọn.
- `cart-closed`: đóng giỏ, cần `reason` là `"paid"` hoặc `"abandoned"`.

Cả hai đều cần:

- `schemaVersion`: số nguyên bằng 1.
- `kind`: chuỗi xác định biến thể.
- `eventId`: mã sự kiện không rỗng.
- `cartId`: mã giỏ hàng không rỗng.

Hợp đồng minh họa:

| Trường | Áp dụng | Quy tắc |
| --- | --- | --- |
| `schemaVersion` | Mọi sự kiện | Bắt buộc, đúng số `1` |
| `kind` | Mọi sự kiện | Bắt buộc; một trong hai loại hỗ trợ |
| `eventId` | Mọi sự kiện | Chuỗi từ 1 đến 64 ký tự sau khi trim |
| `cartId` | Mọi sự kiện | Chuỗi từ 1 đến 64 ký tự sau khi trim |
| `sku` | `item-added` | Chuỗi theo mẫu `^[A-Z0-9-]{1,32}$` |
| `quantity` | `item-added` | Số nguyên an toàn từ 1 đến 1000 |
| `note` | `item-added` | Có thể thiếu; nếu có phải là chuỗi 1–120 ký tự sau trim |
| `reason` | `cart-closed` | Giá trị `"paid"` hoặc `"abandoned"` |

Bài học chủ ý dùng **chính sách strict cho các khóa không biết** và **không chấp nhận `null` làm giá trị thay cho trường thiếu**. Đây là một lựa chọn hợp đồng; các sản phẩm khác có thể chọn chính sách khác nếu được mô tả rõ và kiểm thử.

### 3.1. Phân biệt hợp đồng đầu vào và dữ liệu đã chuẩn hóa

Sau bước giải mã, ta muốn có một mô hình nội bộ mà:

- Tên trường và kiểu đã được kiểm tra.
- Các chuỗi định danh được trim theo quy tắc công bố.
- Không có trường tùy ý rơi vào lõi nghiệp vụ.
- Không có biến thể mà hệ thống chưa biết cách xử lý.
- Mỗi biến thể có đúng những trường nó cần.

Nhờ vậy, hàm áp dụng sự kiện không phải tự kiểm tra sự tồn tại của `quantity` mỗi lần gọi.

```mermaid
flowchart LR
    A["JSON / thông điệp chưa tin cậy"] --> B["Giới hạn + parse"]
    B --> C["Kiểm tra version và kind"]
    C --> D["Kiểm tra trường bắt buộc / tùy chọn"]
    D --> E["Chính sách trường dư"]
    E --> F["Sự kiện đã giải mã"]
    F --> G["Xử lý theo biến thể"]
    C --> X["Không hỗ trợ: từ chối / cách ly"]
    D --> Y["Lỗi hợp đồng"]
    E --> Y
```

## 4. Trường thiếu khác `undefined`, `null` và giá trị rỗng

Đối với object JavaScript, cần hiểu rõ sự khác nhau:

```ts
const a = {};
const b = { quantity: undefined };
const c = { quantity: null };
const d = { quantity: 0 };
const e = { quantity: "" };
```

| Đầu vào | Có thuộc tính riêng `quantity`? | Giá trị khi đọc thuộc tính | Ý nghĩa theo hợp đồng |
| --- | --- | --- | --- |
| `{}` | Không | `undefined` | Thiếu trường |
| `{quantity: undefined}` | Có | `undefined` | Có trường nhưng giá trị không xác định |
| `{quantity: null}` | Có | `null` | Bên gửi cung cấp `null` rõ ràng |
| `{quantity: 0}` | Có | `0` | Có số 0, có thể hợp lệ hoặc sai miền |
| `{quantity: ""}` | Có | Chuỗi rỗng | Có chuỗi, có thể không thỏa yêu cầu |
| `{quantity: false}` | Có | `false` | Có boolean, thường sai kiểu nếu trường cần số |

`JSON.parse` chỉ tạo giá trị từ JSON hợp lệ. **JSON không có `undefined`**: một object chứa thuộc tính `undefined` thường xuất hiện từ mã JavaScript, còn văn bản JSON có thể chứa `null`, số 0, chuỗi rỗng hoặc thiếu khóa.

### 4.1. Dùng kiểm tra sở hữu thuộc tính khi cần phân biệt

```ts
function hasOwn(
  value: object,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

const first = {};
const second = { quantity: undefined };

console.log(hasOwn(first, "quantity"));  // false
console.log(hasOwn(second, "quantity")); // true

console.log((first as { quantity?: number }).quantity);
// undefined
console.log(second.quantity); // undefined
```

Dùng `"quantity" in value` nếu mục tiêu là kiểm tra cả chuỗi prototype; dùng `hasOwn` khi hợp đồng chỉ liên quan những thuộc tính thực sự được cung cấp trong object. Với dữ liệu API, cách thứ hai thường rõ ràng hơn.

Không được dựa vào `if (!value.quantity)` để xác định “thiếu trường”: biểu thức này xem cả `0`, `false` và chuỗi rỗng là falsy.

### 4.2. Optional không đồng nghĩa nullable

Hai kiểu TypeScript sau khác nhau:

```ts
type OptionalNote = {
  note?: string;
};

type NullableNote = {
  note: string | null;
};
```

- `OptionalNote` cho phép không có thuộc tính `note`.
- `NullableNote` yêu cầu thuộc tính `note` xuất hiện, có thể là chuỗi hoặc `null`.
- Trong cấu hình TypeScript, tùy chọn `exactOptionalPropertyTypes` ảnh hưởng cách trình kiểm tra kiểu chấp nhận việc gán tường minh `undefined` cho thuộc tính optional. Nó **không** khiến JSON hỗ trợ `undefined`.
- Sau khi nhận dữ liệu từ ngoài, hai khai báo kiểu đều **không** thay thế kiểm tra runtime.

Với `note` trong bài, ta chọn: *không có thuộc tính là hợp lệ; có thuộc tính thì phải là chuỗi có nội dung*. Gửi `"note": null` là lỗi kiểu.

## 5. Chính sách xử lý trường thiếu

Không thể dùng một giá trị mặc định cho mọi trường. Nên phân loại theo **ý nghĩa nghiệp vụ**, không chỉ theo cú pháp.

| Loại trường | Chính sách | Ví dụ |
| --- | --- | --- |
| **Bắt buộc** | Thiếu là lỗi; không tạo đối tượng miền | `quantity` của `item-added` |
| **Tùy chọn** | Thiếu có ý nghĩa “không cung cấp” | `note` của `item-added` |
| **Có mặc định được công bố** | Thiếu được thay bằng giá trị xác định, tại một bước rõ ràng | Số lần thử tối đa mặc định trong một phiên bản cấu hình |
| **Dẫn xuất** | Không nhận từ nguồn ngoài; tính từ các trường hợp lệ | `subtotalVnd = quantity × unitPriceVnd` |
| **Có điều kiện** | Bắt buộc nếu biến thể hoặc trạng thái thỏa điều kiện | `reason` bắt buộc khi `kind="cart-closed"` |
| **Đã loại bỏ ở phiên bản mới** | Xử lý theo phiên bản dữ liệu, không tái dùng nghĩa cũ | Trường cũ được chuyển đổi ở decoder v1 |

### 5.1. Vì sao mặc định tùy tiện nguy hiểm?

Giả sử sự kiện `item-added` không có `quantity`, một lập trình viên viết:

```ts
const quantity = raw.quantity ?? 1;
```

Đoạn này vừa biến **thiếu** thành 1, vừa biến **`null`** thành 1. Với sự kiện được gửi từ hệ thống khác, hành vi đó có thể biến một thông điệp lỗi thành hành động thật.

Nếu giá trị thiếu có thể thay đổi số dư, tồn kho, hạn mức, quyền truy cập hoặc tiền, cần đặc biệt thận trọng. Mặc định nên được dùng **chỉ khi đó là quy tắc nghiệp vụ đã công bố**, và phải có test cho cả trường thiếu lẫn `null`.

### 5.2. Mặc định phải có phạm vi phiên bản

Một số cấu hình cũ không có `retryCount` vì trước đây mặc định là 3. Nếu phiên bản mới có mặc định là 5, đọc lại cấu hình cũ không được tự động diễn giải thành 5 nếu điều đó làm đổi hành vi lịch sử.

Giải pháp thường là decoder theo phiên bản:

```text
Cấu hình v1 thiếu retryCount
  → decoder v1 áp dụng mặc định 3
  → mô hình cấu hình nội bộ đã chuẩn hóa

Cấu hình v2 thiếu retryCount
  → decoder v2 áp dụng mặc định 5
  → cùng kiểu nội bộ, nhưng theo hợp đồng v2
```

Giá trị mặc định trong **JSON Schema** là một thông tin mô tả; tiêu chuẩn JSON Schema không yêu cầu validator tự chèn thuộc tính mang khóa `default` vào instance. Nếu muốn tự động bổ sung mặc định, phải thực hiện qua decoder/normalizer hoặc tính năng cụ thể của thư viện và có test xác nhận.

### 5.3. PUT và PATCH có thể có ý nghĩa khác nhau

Một **tài liệu thay thế toàn bộ** thường cần đủ các trường bắt buộc để tạo trạng thái hoàn chỉnh. Một **tài liệu cập nhật một phần** có thể diễn giải trường thiếu là “giữ nguyên”.

Ví dụ hợp đồng PATCH tự định nghĩa:

```json
{
  "displayName": "An",
  "phone": null
}
```

Giả sử API công bố: thiếu `email` nghĩa là giữ nguyên email; `phone=null` nghĩa là xóa số điện thoại; `displayName` có chuỗi nghĩa là thay tên. Khi đó phải phân biệt **thiếu**, **`null`** và **giá trị mới**.

```ts
type PatchField<T> =
  | Readonly<{ action: "keep" }>
  | Readonly<{ action: "clear" }>
  | Readonly<{ action: "set"; value: T }>;
```

Hình thức như `PatchField<T>` khiến ý định rõ ràng hơn một giá trị `T | null | undefined` được truyền xuyên nhiều lớp.

**Chú ý:** JSON Merge Patch có quy tắc riêng cho `null` (thường dùng để xóa thành viên object). JSON Patch (danh sách thao tác) lại có biểu diễn khác. Phải theo đúng tiêu chuẩn/giao thức đang áp dụng hoặc định nghĩa rõ hợp đồng tùy chỉnh, không suy luận rằng mọi API PATCH đều xử lý `null` giống nhau.

## 6. Trường dư: từ chối, bỏ qua hay lưu giữ?

**Trường dư** là thuộc tính được cung cấp trong dữ liệu mà schema/bộ giải mã hiện tại không nhận diện.

Ví dụ:

```json
{
  "schemaVersion": 1,
  "kind": "item-added",
  "eventId": "E-201",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 2,
  "discountPercent": 50
}
```

Chương trình hiện tại không biết `discountPercent`. Có ba chính sách chính:

| Chính sách | Hành vi | Lợi ích | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Reject / strict** | Từ chối toàn bộ thông điệp có khóa lạ | Phát hiện sai chính tả, sai phiên bản, giả định sai | Khó tương thích nếu bên gửi bổ sung trường mà bên nhận cũ không biết |
| **Ignore / strip** | Chỉ dùng trường đã biết; bỏ trường lạ khỏi mô hình | Bên đọc cũ có thể tiếp tục xử lý khi thêm trường chỉ mang tính thông tin | Có thể bỏ qua trường **làm thay đổi ý nghĩa**; nếu gửi lại dữ liệu dễ mất thông tin |
| **Preserve / passthrough** | Lưu trường lạ ở vùng được kiểm soát hoặc giữ nguyên envelope | Hữu ích cho chuyển tiếp, lưu trữ/phân tích, plugin | Phải đặt giới hạn kiểu, kích thước, quyền truy cập và tránh diễn giải tùy tiện |

Không có chính sách tối ưu cho mọi ngữ cảnh. **Điều quan trọng là chính sách phải được ghi thành hợp đồng** và không thay đổi âm thầm giữa các dịch vụ.

### 6.1. Khi nào strict là phù hợp?

Chính sách strict thường hữu ích ở:

- Lệnh thay đổi số dư, quyền hạn, giá hoặc tồn kho.
- API nội bộ có phiên bản và tập trường được quản lý chặt.
- Cấu hình nhạy cảm mà lỗi gõ tên khóa phải được phát hiện ngay.
- Đường xử lý mà trường mới có thể làm thay đổi ý nghĩa hành vi cũ.

Ví dụ, nếu một bên gửi thêm `approvalRequired=true` mà bên nhận cũ bỏ qua, việc thực thi lệnh không qua phê duyệt có thể là lỗi nghiêm trọng. Vì vậy, chỉ cần hai hệ thống “cùng đọc được JSON” là chưa đủ để tuyên bố tương thích.

### 6.2. Khi nào bỏ qua trường dư có thể hợp lý?

Chính sách bỏ qua có thể hợp lý khi:

- Trường mới thực sự chỉ để hiển thị hoặc cung cấp metadata.
- Bên gửi cam kết trường mới **không làm thay đổi ngữ nghĩa của các trường cũ**.
- Bên đọc cũ chỉ là một *consumer* cần ít thông tin.
- Dữ liệu không được đọc–ghi lại như thể bảo toàn nguyên trạng.

Ví dụ một event `item-added` bổ sung `correlationId` chỉ để truy vết. Bên xử lý cộng số lượng có thể bỏ qua trường này **nếu hợp đồng cho phép** và hệ thống không bắt buộc lưu nó cho đối soát.

### 6.3. Khi nào cần lưu giữ trường lạ?

Nếu hệ thống là **bộ chuyển tiếp thông điệp** hoặc kho lưu trữ dành cho đọc lại trong tương lai, bỏ trường lạ có thể làm mất dữ liệu. Có thể lưu nguyên envelope có giới hạn hoặc đặt trường mở rộng vào khu vực riêng:

```json
{
  "schemaVersion": 1,
  "kind": "item-added",
  "eventId": "E-201",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 2,
  "extensions": {
    "partnerA.campaign": "SUMMER"
  }
}
```

Vùng mở rộng nên có:

- Không gian tên hoặc quy tắc khóa để tránh đụng các trường chính.
- Miền kiểu cho giá trị, ví dụ chỉ giá trị JSON nguyên thủy hoặc schema riêng.
- Giới hạn số khóa, độ dài khóa, dung lượng tổng và độ sâu.
- Quy định bên nào được ghi/đọc và liệu dữ liệu có chứa thông tin nhạy cảm không.
- Quy tắc chuyển tiếp khi gặp khóa mà hệ thống không biết.

**Lưu giữ** khác với **được phép thực thi**. Không nên đưa dữ liệu trường lạ vào quyết định nghiệp vụ cho tới khi có hợp đồng và bộ giải mã hỗ trợ nó.

### 6.4. Cảnh giác với bảo mật và bản sao dữ liệu

Các khóa như `__proto__`, `constructor` hoặc `prototype` có thể gây rủi ro nếu dữ liệu không tin cậy được gộp vào object có đặc quyền bằng các thao tác không an toàn. `JSON.parse` tự nó không có nghĩa đã xảy ra prototype pollution; rủi ro thường xuất hiện trong thao tác gán, sao chép hoặc trộn object sau đó.

Cần tránh:

- Gộp sâu các trường chưa biết vào cấu hình hệ thống.
- Sao chép các trường lạ sang response mà không có quy tắc lọc.
- Ghi toàn bộ payload chưa kiểm soát vào log hoặc telemetry.
- Biến tên khóa tùy ý thành tên cột SQL hoặc biểu thức truy vấn mà không qua ánh xạ có kiểm soát.

Làm rõ nơi nào là **biên tin cậy**, áp dụng giới hạn trước khi parse và dùng cấu trúc riêng cho metadata không tin cậy.

## 7. Biến thể chưa hỗ trợ nguy hiểm hơn một trường lạ thông thường

Nhiều mô hình dữ liệu sử dụng **kiểu hợp có nhãn** (*tagged/discriminated union*):

```ts
type CartEvent =
  | {
      kind: "item-added";
      sku: string;
      quantity: number;
    }
  | {
      kind: "cart-closed";
      reason: "paid" | "abandoned";
    };
```

Trường `kind` cho biết **dạng và hành vi** của phần dữ liệu còn lại. Đây không phải chỉ là một thuộc tính phụ.

Khi gặp:

```json
{
  "schemaVersion": 1,
  "kind": "item-returned",
  "eventId": "E-202",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 1
}
```

hệ thống cũ **không biết** phải trừ số lượng, hoàn tiền, tăng tồn kho, hay chỉ ghi nhận yêu cầu. Nếu coi `item-returned` như `item-added`, hệ thống có thể làm sai số dư hoặc trạng thái.

### 7.1. Phân biệt ba trạng thái

| Trạng thái | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| **Biến thể đã biết, hợp lệ** | Mọi trường đúng hợp đồng của biến thể | Tạo đối tượng miền và xử lý |
| **Biến thể đã biết, payload sai** | `kind` nhận diện được nhưng thiếu/sai trường bắt buộc | Trả lỗi validation |
| **Biến thể chưa hỗ trợ** | Giá trị `kind` không có trong danh sách đang xử lý | Trả mã `UNSUPPORTED_VARIANT`; tùy kiến trúc từ chối, cách ly hoặc chuyển tiếp opaque |

Cũng cần phân biệt **không hỗ trợ schemaVersion** với **không hỗ trợ kind**. Một bên đọc biết `item-added` nhưng không biết hợp đồng v3 của nó không nên giả vờ rằng v3 có ý nghĩa như v1.

### 7.2. Chính sách với biến thể chưa hỗ trợ

**Lệnh thay đổi trạng thái:** thường nên từ chối và báo không hỗ trợ, không thực hiện tác dụng phụ.

**Luồng sự kiện phục vụ lưu trữ:** có thể giữ message ở dạng opaque, kèm metadata nguồn, version, thời điểm và mã lỗi; đợi triển khai hỗ trợ hoặc đưa vào hàng đợi cách ly (*quarantine/dead-letter queue*) theo chính sách.

**Thành phần trung chuyển:** có thể chuyển tiếp nguyên envelope đã qua giới hạn cơ bản nếu hợp đồng cho phép và không cần hiểu nội dung; không được tự ý chuyển nó thành một biến thể đã biết.

**Bảng điều khiển hiển thị:** có thể thể hiện “Sự kiện loại chưa hỗ trợ” và một phần metadata an toàn; không hiển thị nội dung không tin cậy như lệnh thao tác.

Mọi lựa chọn phải quyết định rõ **thử lại**, **thời gian giữ**, **trùng lặp**, **định danh sự kiện** và **quan sát lỗi**. Không nên xử lý một loại sự kiện mới bằng “nhánh default bỏ qua” rồi ghi nhận là đã hoàn tất nghiệp vụ.

## 8. Bộ giải mã TypeScript: xử lý đủ cả ba trường hợp

Ta xây một decoder tự chứa. Với dữ liệu API chưa tin cậy, tham số đầu vào là `unknown`. Chỉ sau khi xác thực thành công mới tạo `CartEvent`.

### 8.1. Kiểu miền và lỗi

```ts
type ItemAdded = Readonly<{
  schemaVersion: 1;
  kind: "item-added";
  eventId: string;
  cartId: string;
  sku: string;
  quantity: number;
  note?: string;
}>;

type CartClosed = Readonly<{
  schemaVersion: 1;
  kind: "cart-closed";
  eventId: string;
  cartId: string;
  reason: "paid" | "abandoned";
}>;

type CartEvent = ItemAdded | CartClosed;

type IssueCode =
  | "MISSING"
  | "TYPE"
  | "RANGE"
  | "FORMAT"
  | "UNKNOWN_FIELD"
  | "UNSUPPORTED_VARIANT"
  | "UNSUPPORTED_VERSION";

type Issue = Readonly<{
  path: string;
  code: IssueCode;
  message: string;
}>;

type DecodeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;
```

Một biến thể được khai báo tường minh bằng `kind`. Kiểu `note?: string` có nghĩa thuộc tính có thể vắng mặt ở mô hình đã giải mã. Giá trị `null` không được chấp nhận trong hợp đồng hiện tại.

### 8.2. Hàm hỗ trợ kiểm tra

```ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function hasOwn(
  obj: Record<string, unknown>,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

function readRequiredText(
  obj: Record<string, unknown>,
  key: string,
  maxLength: number,
  issues: Issue[]
): string | undefined {
  const path = "$." + key;

  if (!hasOwn(obj, key)) {
    issues.push({
      path, code: "MISSING",
      message: "Thiếu trường bắt buộc"
    });
    return undefined;
  }

  const value = obj[key];
  if (typeof value !== "string") {
    issues.push({
      path, code: "TYPE",
      message: "Cần chuỗi"
    });
    return undefined;
  }

  const text = value.trim();
  if (text.length === 0 || text.length > maxLength) {
    issues.push({
      path, code: "RANGE",
      message: "Độ dài chuỗi ngoài phạm vi cho phép"
    });
    return undefined;
  }

  return text;
}

function checkExtraKeys(
  obj: Record<string, unknown>,
  allowed: readonly string[],
  issues: Issue[]
): void {
  const allowedSet = new Set(allowed);

  for (const key of Object.keys(obj)) {
    if (!allowedSet.has(key)) {
      issues.push({
        path: "$." + key,
        code: "UNKNOWN_FIELD",
        message: "Trường chưa được định nghĩa trong hợp đồng"
      });
    }
  }
}
```

Bộ giải mã dùng `trim()` cho các mã định danh, vì đây là **quy tắc chuẩn hóa được cho phép trong bài**. Với khóa phân biệt `kind`, ta yêu cầu giá trị chính xác; không tự ép chữ hoa/chữ thường hoặc sửa tên biến thể.

### 8.3. Hàm giải mã sự kiện

```ts
function decodeCartEvent(
  input: unknown
): DecodeResult<CartEvent> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "TYPE",
        message: "Sự kiện phải là object"
      }]
    };
  }

  const issues: Issue[] = [];

  // Bước 1: xác định version trước khi diễn giải payload.
  if (!hasOwn(input, "schemaVersion")) {
    issues.push({
      path: "$.schemaVersion",
      code: "MISSING",
      message: "Thiếu phiên bản hợp đồng"
    });
  } else if (input.schemaVersion !== 1) {
    issues.push({
      path: "$.schemaVersion",
      code: "UNSUPPORTED_VERSION",
      message: "Chỉ hỗ trợ schemaVersion = 1"
    });
  }

  // Bước 2: xác định loại sự kiện.
  const rawKind: unknown = input.kind;

  if (!hasOwn(input, "kind")) {
    issues.push({
      path: "$.kind",
      code: "MISSING",
      message: "Thiếu loại sự kiện"
    });
  } else if (typeof rawKind !== "string") {
    issues.push({
      path: "$.kind",
      code: "TYPE",
      message: "kind phải là chuỗi"
    });
  } else if (
    rawKind !== "item-added" &&
    rawKind !== "cart-closed"
  ) {
    issues.push({
      path: "$.kind",
      code: "UNSUPPORTED_VARIANT",
      message: "Biến thể sự kiện chưa được hỗ trợ"
    });
  }

  // Không đoán schema của biến thể hoặc version chưa biết.
  if (issues.length > 0) {
    return { ok: false, issues };
  }

  const eventId =
    readRequiredText(input, "eventId", 64, issues);
  const cartId =
    readRequiredText(input, "cartId", 64, issues);

  const commonKeys = [
    "schemaVersion", "kind", "eventId", "cartId"
  ] as const;

  if (rawKind === "item-added") {
    const sku =
      readRequiredText(input, "sku", 32, issues);
    if (sku !== undefined &&
        !/^[A-Z0-9-]{1,32}$/.test(sku)) {
      issues.push({
        path: "$.sku",
        code: "FORMAT",
        message: "SKU không đúng định dạng"
      });
    }

    let quantity: number | undefined;
    if (!hasOwn(input, "quantity")) {
      issues.push({
        path: "$.quantity",
        code: "MISSING",
        message: "Thiếu số lượng"
      });
    } else if (
      typeof input.quantity !== "number" ||
      !Number.isSafeInteger(input.quantity) ||
      input.quantity < 1 ||
      input.quantity > 1000
    ) {
      issues.push({
        path: "$.quantity",
        code: "RANGE",
        message: "Số lượng phải là số nguyên từ 1 đến 1000"
      });
    } else {
      quantity = input.quantity;
    }

    let note: string | undefined;
    if (hasOwn(input, "note")) {
      const rawNote = input.note;
      if (typeof rawNote !== "string") {
        issues.push({
          path: "$.note",
          code: "TYPE",
          message: "note phải là chuỗi nếu có"
        });
      } else {
        const trimmed = rawNote.trim();
        if (trimmed.length < 1 || trimmed.length > 120) {
          issues.push({
            path: "$.note",
            code: "RANGE",
            message: "note phải dài từ 1 đến 120 ký tự"
          });
        } else {
          note = trimmed;
        }
      }
    }

    checkExtraKeys(
      input,
      [...commonKeys, "sku", "quantity", "note"],
      issues
    );

    if (
      issues.length > 0 ||
      eventId === undefined ||
      cartId === undefined ||
      sku === undefined ||
      quantity === undefined
    ) {
      return { ok: false, issues };
    }

    return {
      ok: true,
      value: {
        schemaVersion: 1,
        kind: "item-added",
        eventId,
        cartId,
        sku,
        quantity,
        ...(note !== undefined ? { note } : {})
      }
    };
  }

  // Ở đây chỉ còn biến thể cart-closed.
  let reason: "paid" | "abandoned" | undefined;

  if (!hasOwn(input, "reason")) {
    issues.push({
      path: "$.reason",
      code: "MISSING",
      message: "Thiếu lý do đóng giỏ"
    });
  } else if (
    input.reason !== "paid" &&
    input.reason !== "abandoned"
  ) {
    issues.push({
      path: "$.reason",
      code: "FORMAT",
      message: "reason không được hỗ trợ"
    });
  } else {
    reason = input.reason;
  }

  checkExtraKeys(
    input,
    [...commonKeys, "reason"],
    issues
  );

  if (
    issues.length > 0 ||
    eventId === undefined ||
    cartId === undefined ||
    reason === undefined
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: {
      schemaVersion: 1,
      kind: "cart-closed",
      eventId,
      cartId,
      reason
    }
  };
}
```

Bộ giải mã trên được thiết kế cho **giá trị plain JSON đã parse**. Nó không bao gồm giới hạn byte trước parse, kiểm tra quyền truy cập hoặc bảo vệ khỏi các đối tượng JavaScript có getter/Proxy tùy ý. Trong triển khai thực tế, ranh giới nhận thông điệp cần đảm bảo giới hạn byte, độ sâu và quy tắc parser trước khi gọi decoder.

**Điểm cần chú ý:** Mã lỗi `RANGE` của `quantity` đang được dùng chung cho số sai kiểu và sai miền để giữ ví dụ gọn. Nếu hệ thống cần phản hồi chi tiết, hãy tách nhánh `TYPE` cho chuỗi, `null` hoặc boolean, và `RANGE` cho số nguyên vượt giới hạn. Kết quả vẫn là **từ chối** với mọi đầu vào không hợp lệ.

### 8.4. Dùng decoder với dữ liệu thực tế

```ts
const raw: unknown = JSON.parse(
  '{"schemaVersion":1,"kind":"item-added",' +
  '"eventId":"E-201","cartId":"C-102",' +
  '"sku":"SP-01","quantity":2}'
);

const result = decodeCartEvent(raw);

if (result.ok) {
  console.log(result.value.kind); // item-added
} else {
  console.log(result.issues);
}
```

Với `quantity` không có, kết quả chứa lỗi mã `MISSING` tại `$.quantity`. Với `discountPercent` dư, kết quả chứa `UNKNOWN_FIELD`. Với `kind="item-returned"`, kết quả chứa `UNSUPPORTED_VARIANT` và không tạo đối tượng `CartEvent`.

Một nơi duy nhất đã quyết định chính sách, nên các hàm miền có thể dựa vào một tập biến thể xác định.

## 9. Xử lý các biến thể đã xác thực bằng nhánh đầy đủ

Sau decoder, dùng `switch` dựa trên `kind` thay vì “thử đọc trường nào tồn tại”.

```ts
type CartChange =
  | Readonly<{
      action: "increase";
      cartId: string;
      sku: string;
      quantity: number;
    }>
  | Readonly<{
      action: "close";
      cartId: string;
      reason: "paid" | "abandoned";
    }>;

function assertNever(value: never): never {
  throw new Error("Biến thể không được xử lý");
}

function toCartChange(event: CartEvent): CartChange {
  switch (event.kind) {
    case "item-added":
      return {
        action: "increase",
        cartId: event.cartId,
        sku: event.sku,
        quantity: event.quantity
      };
    case "cart-closed":
      return {
        action: "close",
        cartId: event.cartId,
        reason: event.reason
      };
    default:
      return assertNever(event);
  }
}
```

Trong TypeScript, nếu sau này định nghĩa `CartEvent` có thêm biến thể mới mà hàm `toCartChange` chưa bổ sung nhánh, phép `assertNever` có thể giúp trình kiểm tra kiểu phát hiện thiếu xử lý khi biên dịch.

Tuy nhiên, **kiểm tra đầy đủ ở compile-time chỉ áp dụng cho union mà mã biết**. Nó không ngăn một HTTP client gửi giá trị `kind` ngoài union. Vì vậy vẫn cần decoder runtime trước khi gọi hàm.

### 9.1. Vì sao không dùng `default: return currentState`?

Cách làm “gặp sự kiện không biết thì giữ nguyên trạng thái” có thể phù hợp với **hiển thị không quan trọng** nếu được công bố rõ. Nhưng với luồng thanh toán, hàng tồn kho hay nhật ký trạng thái, im lặng bỏ qua sự kiện mới có thể khiến dữ liệu dẫn xuất sai mà hệ thống vẫn báo đã xử lý thành công.

Nếu sản phẩm quyết định bỏ qua một biến thể nào đó, điều đó phải là **chính sách hợp đồng có tên, phiên bản và quan sát**, không phải hành vi tình cờ của một nhánh `default`.

## 10. JSON Schema: các quy tắc được diễn đạt thế nào?

JSON Schema có thể mô tả trường bắt buộc, trường tùy chọn và chính sách trường dư. Ví dụ một schema cho `item-added` phiên bản 1:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "kind", "eventId",
    "cartId", "sku", "quantity"
  ],
  "properties": {
    "schemaVersion": { "const": 1 },
    "kind": { "const": "item-added" },
    "eventId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "cartId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "sku": {
      "type": "string",
      "pattern": "^[A-Z0-9-]{1,32}$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000
    },
    "note": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    }
  }
}
```

Các điểm quan trọng:

- `required` liệt kê trường **phải có**.
- `note` có trong `properties` nhưng không trong `required` nên là **tùy chọn**.
- `additionalProperties: false` từ chối các trường nằm ngoài `properties` trong object này.
- `const` gắn giá trị `schemaVersion` và `kind` với đúng biến thể.
- Nếu dữ liệu có `note: null`, nó bị từ chối vì `note` yêu cầu chuỗi.
- Nếu có `note: ""`, nó bị từ chối vì `minLength`.
- Độ dài JSON Schema được kiểm tra trên chuỗi gốc; schema này **không tự trim**. Khác với decoder minh họa ở mục 8, JSON Schema ở đây sẽ từ chối chuỗi `" SP-01 "` vì `pattern` không khớp, trong khi decoder sẽ trim trước rồi kiểm tra. Hai chính sách phải được **đồng bộ** trước khi dùng đồng thời.

Để biểu diễn cả hai biến thể, có thể tạo một schema dùng `oneOf` với hai nhánh (mỗi nhánh có `const` khác nhau cho `kind`). `oneOf` có nghĩa **đúng một** nhánh phải hợp lệ, chứ không có nghĩa validator tự xử lý nghiệp vụ theo biến thể.

### 10.1. `additionalProperties` và mở rộng schema

Nếu đổi thành:

```json
{
  "type": "object",
  "properties": {
    "eventId": { "type": "string" }
  },
  "additionalProperties": true
}
```

thì schema đơn giản này cho phép các trường không khai báo, nhưng nó **không** xác nhận chúng có ý nghĩa hợp lệ. Có thể dùng schema con cho `additionalProperties` để hạn chế kiểu giá trị của trường dư, hoặc tạo vùng `extensions` có schema riêng.

Ở các schema phức tạp dùng `allOf` hoặc `oneOf`, cần hiểu phạm vi áp dụng của `additionalProperties` và `unevaluatedProperties` (draft phù hợp) để không vô tình từ chối/cho phép thuộc tính ở sai nhánh. Nên kiểm thử trên validator và phiên bản JSON Schema thực tế mà ứng dụng sử dụng.

### 10.2. Schema không làm migration hoặc chèn mặc định

Một số validator có tính năng tùy chọn để loại bỏ trường dư, ép kiểu hoặc thêm mặc định. Đây thường là **hành vi do thư viện/cấu hình cung cấp**, không phải điều có thể suy ra từ tài liệu JSON Schema thuần. Nếu sử dụng, hãy test riêng để chắc chắn quá trình validate không vô tình thay đổi dữ liệu ngoài quy tắc đã công bố.

## 11. Tiến hóa hợp đồng: trường mới và biến thể mới khác nhau

Khả năng tương thích giữa phiên bản mới và phiên bản cũ phụ thuộc **hành vi của bên đọc** và **ý nghĩa của trường**.

Giả sử v2 của `item-added` thêm `correlationId` chỉ để truy vết. Một bên đọc v1 **có thể** vẫn tính đúng số lượng nếu bỏ qua trường này. Nhưng nếu bên đọc v1 dùng strict reject, nó sẽ từ chối thông điệp v2 dù trường mới không thay đổi hành vi.

Ngược lại, thêm `kind="item-returned"` tạo ra một **hành vi nghiệp vụ mới**. Bên đọc v1 không thể mặc nhiên xử lý đúng, kể cả khi cấu trúc có `sku` và `quantity` giống biến thể cũ.

### 11.1. Ma trận thay đổi phiên bản

| Thay đổi của bên gửi | Bên đọc cũ strict | Bên đọc cũ bỏ qua trường dư | Đánh giá |
| --- | --- | --- | --- |
| Thêm trường metadata tùy chọn | Có thể từ chối | Có thể tiếp tục nếu ý nghĩa cũ giữ nguyên | Tương thích phải được kiểm chứng |
| Thêm trường bắt buộc nhưng không gửi cho bên đọc cũ | Có thể từ chối nếu thấy trường lạ | Có thể bỏ qua thông tin quan trọng | Có nguy cơ phá vỡ hợp đồng |
| Xóa trường bên đọc yêu cầu | Từ chối vì thiếu | Vẫn từ chối vì thiếu | Phá vỡ hợp đồng |
| Đổi kiểu `quantity` từ number thành string | Từ chối | Từ chối nếu kiểm tra kiểu đúng | Cần decoder/migration |
| Đổi ý nghĩa của một trường mà không đổi tên | Có thể chấp nhận nhưng diễn giải sai | Có thể chấp nhận nhưng diễn giải sai | Rất nguy hiểm, cần version |
| Thêm biến thể `kind` | Không hỗ trợ | Không thể tự xử lý hành vi mới | Cần nâng cấp handler hoặc chính sách cách ly |
| Đổi miền số hoặc đơn vị | Tùy điều kiện và phạm vi | Tùy điều kiện và phạm vi | Phải kiểm chứng ngữ nghĩa và tràn số |

**Không có quy tắc “thêm trường luôn tương thích ngược”.** Nó còn phụ thuộc schema strict/lenient, semantics, khả năng lưu vòng lặp đọc–ghi và cách bên nhận diễn giải trường mới.

### 11.2. Decoder theo phiên bản

Một chiến lược rõ ràng:

```text
Payload v1 ─> Decoder v1 ─┐
                         ├──> Kiểu miền chung ─> xử lý
Payload v2 ─> Decoder v2 ─┘
Payload v3 ─> chưa hỗ trợ ─> lỗi/cách ly/chờ nâng cấp
```

Các decoder có thể chuẩn hóa khác nhau khi hợp đồng có lý do hợp lệ:

- v1 có trường `quantity` mặc định 1 theo quy tắc cũ.
- v2 bắt buộc `quantity` và từ chối khi thiếu.
- v3 có thêm biến thể mới, yêu cầu handler mới.

Phép tính miền chỉ nhận giá trị đã thỏa **hợp đồng nội bộ hiện tại**. Cách này tránh đưa các trường hợp “nếu là dữ liệu v1 thì...” vào mọi hàm xử lý.

### 11.3. Không mất dữ liệu khi đọc–ghi lại

Một bộ đọc chỉ biết v1 có thể **bỏ qua** `correlationId` của v2 để tính toán, nhưng nếu sau đó serialize lại từ mô hình v1, trường này sẽ bị mất. Nếu hệ thống phải giữ nguyên message hoặc làm proxy, cần cơ chế bảo toàn rõ ràng:

- Lưu bản gốc đã qua kiểm soát kích thước và quyền truy cập.
- Hoặc giữ một envelope có metadata và vùng mở rộng rõ ràng.
- Hoặc từ chối việc ghi lại phiên bản chưa được hỗ trợ.

**Bỏ qua để đọc** và **bảo toàn để ghi lại** là hai yêu cầu khác nhau.

## 12. Cách ly dữ liệu không hỗ trợ trong hệ thống sự kiện

Với message queue hoặc luồng sự kiện, không phải lúc nào cũng có thể trả lỗi trực tiếp cho bên gửi. Khi gặp biến thể mới, ứng dụng có thể cần đưa message vào vùng cách ly và tiếp tục xử lý các message khác.

Ví dụ bản ghi cách ly mang metadata tối thiểu:

```json
{
  "source": "cart-events",
  "receivedAt": "2026-12-13T02:00:00Z",
  "eventId": "E-202",
  "schemaVersion": 1,
  "kind": "item-returned",
  "errorCode": "UNSUPPORTED_VARIANT",
  "retryable": false
}
```

Đây là **ví dụ minh họa**; có thể đính kèm tham chiếu tới payload gốc được lưu ở vùng truy cập hạn chế. Không nên mặc định ghi nguyên thông điệp chứa dữ liệu người dùng vào log công khai.

### 12.1. Phân loại lỗi để quyết định thử lại

| Lỗi | Nguyên nhân | Thử lại ngay cùng message? |
| --- | --- | --- |
| Thiếu trường bắt buộc | Payload không đạt schema hiện tại | Thường không, trừ khi có bước sửa hoặc migration |
| Trường sai kiểu | Payload sai hợp đồng | Thường không |
| Trường dư strict | Bên gửi/bên nhận không thống nhất hợp đồng | Không tự sửa; cần thay đổi version hoặc chính sách |
| Biến thể mới | Chương trình chưa có handler | Không thử lặp vô hạn; đợi nâng cấp hoặc xử lý có chủ đích |
| Timeout dịch vụ ngoài | Lỗi vận hành tạm thời | Có thể thử lại có giới hạn và backoff |
| Quyền truy cập không hợp lệ | Lệnh không được phép | Không tự thử lại chỉ để vượt kiểm tra quyền |

Không nên đưa mọi lỗi vào một vòng retry. Một thông điệp **không thể được hiểu bởi phiên bản hiện tại** có thể tạo vòng lặp vô hạn và chặn hàng đợi.

### 12.2. Vị trí dữ liệu trong luồng và thứ tự sự kiện

Giả sử nhật ký sự kiện:

1. `item-added(E-101)`.
2. `item-returned(E-102)` — chưa hỗ trợ.
3. `cart-closed(E-103)`.

Nếu bộ xử lý bỏ qua E-102 rồi vẫn áp dụng E-103, trạng thái có thể khác với trạng thái nghiệp vụ thật. Vì vậy, phải xác định:

- Có được xử lý các sự kiện phía sau khi gặp một sự kiện không hiểu không?
- Hệ thống có cần bảo đảm thứ tự theo `cartId` không?
- Có thể tạm dừng luồng của một giỏ mà vẫn xử lý các giỏ khác không?
- Làm thế nào phát lại sự kiện sau khi nâng cấp mà không gây trùng hiệu ứng?
- Bản snapshot/trạng thái dẫn xuất có được đánh dấu “không đầy đủ” khi bỏ qua sự kiện không?

Tính đúng đắn của hệ thống sự kiện phụ thuộc **cả thứ tự và tập biến thể được xử lý**, không chỉ việc từng payload có thể parse được.

## 13. Những lựa chọn trong Data Oriented Programming

Data Oriented Programming hướng tới dữ liệu tường minh, hợp đồng rõ và phép biến đổi độc lập với cách lưu. Xử lý trường thiếu, trường dư và biến thể mới nên hỗ trợ các mục tiêu đó.

### 13.1. Giữ lõi xử lý nhỏ và xác định

Thay vì để mọi hàm tính toán tự đọc `Map<string, unknown>` hoặc JSON tree động, hãy có một bộ giải mã trả về union nội bộ được giới hạn:

```text
JSON / Map động / Event Envelope
               |
               v
      Decoder theo schema/version
               |
      +--------+---------+
      |                  |
      v                  v
  CartEvent          DecodeIssue
      |
      v
  Hàm nghiệp vụ theo kind
```

Đầu vào của phép biến đổi là một đối tượng đã kiểm tra. Nó có thể được kiểm thử bằng giá trị tường minh và so sánh kết quả. Không cần lan truyền một danh sách `unknown` đi qua toàn bộ ứng dụng.

### 13.2. Khi cấu trúc bị cập nhật trong bộ nhớ

Một sự kiện đã giải mã vẫn có thể bị sửa bởi mã JavaScript nếu quyền sở hữu không được quản lý. `Readonly<T>` trong TypeScript hạn chế phép gán khi kiểm tra kiểu, nhưng **không** tự đóng băng runtime.

Nếu buffer hay component ECS được cập nhật tại chỗ, cần bảo đảm các thay đổi giữ bất biến:

- Kiểu và miền giá trị đúng.
- Trường phân biệt `kind` không bị sửa tùy tiện sau khi kiểm tra.
- Kích thước và chỉ số các mảng vẫn đồng bộ.
- Trạng thái nghiệp vụ được cập nhật qua các đường đi đã định nghĩa.

Một bất biến đúng ngay sau decoder không tự còn đúng nếu giá trị được sửa ngoài hợp đồng.

### 13.3. Mối quan hệ với ECS

Trong Entity–Component–System, một file cấu hình hoặc dữ liệu mạng có thể mô tả component:

```json
{
  "componentType": "Position",
  "x": 10,
  "y": 20
}
```

Nếu chương trình chỉ biết `Position` và `Velocity` nhưng gặp `componentType="Inventory"`, đây là **biến thể component chưa hỗ trợ**, tương tự sự kiện `kind` mới. Không nên ép nó vào component khác vì có các trường trùng tên.

Hãy giải mã/kiểm tra ở ranh giới trước khi đưa component vào kho lưu trữ và system thực thi. Với thành phần mở rộng của plugin, có thể áp dụng hệ thống đăng ký schema theo loại, kèm giới hạn quyền và phiên bản.

### 13.4. Bộ nhớ, xử lý theo lô và SIMD

Sau khi dữ liệu có kiểu đồng nhất, các phép biến đổi lớn có thể chuyển sang mảng liên tục hoặc bố trí SoA để tối ưu tính cục bộ. Ví dụ, một lô `item-added` hợp lệ có thể cung cấp các mảng `quantity` và `skuId` cho phép nhóm/tổng hợp.

- **Validation:** ngăn giá trị sai kiểu/tràn số đi vào typed array, vì phép gán vào kiểu nguyên hẹp có thể thay đổi giá trị.
- **Batch processing:** giảm overhead điều phối, nhưng phải quyết định xử lý một phần tử lỗi hay từ chối cả lô.
- **SIMD:** có thể phù hợp với phép toán đồng nhất trên nhiều phần tử; typed array hoặc SoA không bảo đảm tự động dùng SIMD.
- **Chi phí chuyển đổi:** khi dữ liệu chỉ được xử lý một lần, chi phí parse/validate/chuyển bố trí có thể lớn hơn lợi ích của vòng lặp nhanh.

Một hệ thống **đúng và dễ hiểu** là nền tảng để tối ưu có kiểm chứng. Không nên dùng lý do hiệu năng để biến dữ liệu chưa hiểu thành dữ liệu được phép thực thi.

## 14. Xử lý theo lô: lỗi một bản ghi có làm hỏng cả lô không?

Giả sử nhận một danh sách 100 sự kiện:

- 95 sự kiện hợp lệ.
- 2 sự kiện thiếu `quantity`.
- 1 sự kiện có `discountPercent` dư.
- 2 sự kiện dùng `kind` chưa hỗ trợ.

Chính sách xử lý phải được công bố:

| Chính sách | Kết quả | Khi nào thích hợp |
| --- | --- | --- |
| **Toàn bộ hoặc không gì cả** (*atomic*) | Từ chối 100 sự kiện nếu có bất kỳ lỗi nào | Một lô có ràng buộc tổng thể, giao dịch bắt buộc nguyên tử |
| **Chấp nhận từng phần** | Xử lý 95 sự kiện, báo lỗi và cách ly 5 sự kiện | Các phần tử độc lập, có định danh và cơ chế thử lại |
| **Dừng theo partition/key** | Tạm dừng những luồng ảnh hưởng, vẫn xử lý các khóa khác | Cần giữ thứ tự theo đối tượng trong event stream |
| **Lưu trữ opaque** | Giữ sự kiện không hiểu mà không áp dụng tác dụng phụ | Kho sự kiện phục vụ phát lại trong tương lai |

Đếm 95 thành công không nhất thiết đủ: nếu có một sự kiện `cart-closed` phụ thuộc một sự kiện lỗi trước đó trên cùng `cartId`, việc xử lý tiếp có thể sai trạng thái. Cần xét **phụ thuộc nghiệp vụ** và tính nhất quán của lô.

### 14.1. Mẫu kết quả giải mã hàng loạt

```ts
type BatchResult =
  | Readonly<{
      index: number;
      ok: true;
      value: CartEvent;
    }>
  | Readonly<{
      index: number;
      ok: false;
      issues: ReadonlyArray<Issue>;
    }>;

function decodeBatch(
  values: readonly unknown[]
): BatchResult[] {
  return values.map((value, index) => {
    const result = decodeCartEvent(value);
    return result.ok
      ? { index, ok: true, value: result.value }
      : { index, ok: false, issues: result.issues };
  });
}
```

Đây là một **bước giải mã**, chưa phải lệnh ghi xuống hệ thống. Bên gọi phải xác định chính sách nghiệp vụ trước khi tạo tác dụng phụ.

Khi lượng dữ liệu lớn, nên giới hạn số phần tử và kích thước mỗi message, có backpressure và lưu lỗi có cấu trúc. Nếu lô được streaming, không nhất thiết phải giữ mọi `BatchResult` trong RAM; có thể xử lý tuần tự nhưng cần đảm bảo tính nguyên tử nếu hợp đồng yêu cầu.

## 15. Kiểm thử hợp đồng để chống hồi quy

Một bộ test tốt phải xác minh **quyết định chấp nhận hoặc từ chối**, **mã lỗi** và **khả năng giữ đúng ý nghĩa**.

### 15.1. Ma trận ca kiểm thử

| Ca | Đầu vào thay đổi | Kết quả theo hợp đồng bài học |
| --- | --- | --- |
| Hợp lệ `item-added` | Có đủ khóa, quantity=2 | `ok=true` |
| Hợp lệ `cart-closed` | reason="paid" | `ok=true` |
| Thiếu version | Không có `schemaVersion` | `MISSING` |
| Version chưa hỗ trợ | `schemaVersion=2` | `UNSUPPORTED_VERSION` |
| Thiếu kind | Không có `kind` | `MISSING` |
| Kind chưa hỗ trợ | `kind="item-returned"` | `UNSUPPORTED_VARIANT` |
| Thiếu quantity | Không có `quantity` ở `item-added` | `MISSING` |
| Quantity sai kiểu | `quantity="2"` | Từ chối |
| Quantity sai miền | `quantity=0` hoặc 1001 | Từ chối |
| Trường note thiếu | Không có `note` | Hợp lệ |
| Trường note null | `note=null` | `TYPE` |
| Trường note rỗng | `note=""` | `RANGE` |
| Note có khoảng trắng | `note=" giao chiều "` | Trim, hợp lệ |
| Trường dư | `discountPercent=50` | `UNKNOWN_FIELD` |
| Nhầm trường biến thể | `reason` nằm trong `item-added` | `UNKNOWN_FIELD` |
| Reason chưa hỗ trợ | `reason="refunded"` | Từ chối |
| Root không phải object | `null` hoặc array | `TYPE` |
| Khóa trùng trong JSON text | Hai thuộc tính cùng tên | Cần kiểm soát ở tầng parser nếu hợp đồng cấm |
| Quá nhiều phần tử | Batch vượt giới hạn | Từ chối ở tầng tiếp nhận/giới hạn batch |
| Sai thứ tự trong event stream | Kind mới nằm giữa hai event cũ | Không tiếp tục im lặng khi có phụ thuộc trạng thái |

### 15.2. Ví dụ test có thể chạy cùng decoder

```ts
const valid = {
  schemaVersion: 1,
  kind: "item-added",
  eventId: "E-201",
  cartId: "C-102",
  sku: "SP-01",
  quantity: 2
};

function expectIssue(
  input: unknown,
  code: IssueCode,
  path: string
): void {
  const result = decodeCartEvent(input);
  if (result.ok ||
      !result.issues.some(
        issue => issue.code === code && issue.path === path
      )) {
    throw new Error("Không nhận được lỗi kỳ vọng");
  }
}

const accepted = decodeCartEvent(valid);
if (!accepted.ok ||
    accepted.value.kind !== "item-added" ||
    accepted.value.quantity !== 2) {
  throw new Error("Sự kiện hợp lệ bị từ chối");
}

expectIssue(
  { ...valid, quantity: undefined },
  "RANGE",
  "$.quantity"
);
// Khóa quantity vẫn có mặt, nên không phải MISSING.

const { quantity: unusedQuantity, ...withoutQuantity } = valid;
expectIssue(withoutQuantity, "MISSING", "$.quantity");

expectIssue(
  { ...valid, discountPercent: 50 },
  "UNKNOWN_FIELD",
  "$.discountPercent"
);

expectIssue(
  { ...valid, kind: "item-returned" },
  "UNSUPPORTED_VARIANT",
  "$.kind"
);
```

Ở test `quantity: undefined`, thuộc tính **có mặt** nhưng giá trị sai. Trong decoder minh họa, lỗi là `RANGE` vì nhánh số lượng gộp lỗi kiểu và miền; đây là lý do nên mô tả mã lỗi một cách nhất quán. Nếu tách `TYPE` và `RANGE`, cần cập nhật test tương ứng.

### 15.3. Kiểm thử tương thích phiên bản

Khi ra v2, hãy tạo thêm test với:

- Message v1 do writer v1 phát, reader v1/v2 phải xử lý theo hợp đồng.
- Message v2 có metadata mới, reader v1 theo chính sách strict/bỏ qua dự kiến.
- Message v2 có biến thể mới, reader v1 phải từ chối hoặc cách ly theo chính sách.
- Message v1 được đọc và ghi lại, các trường cần bảo toàn không mất.
- Message có schemaVersion sai kiểu, version không hỗ trợ hoặc tag lạ.
- Trường optional bị xóa, xuất hiện với `null`, chuỗi rỗng hoặc giá trị hợp lệ.
- Message lỗi trùng lặp trong hàng đợi: thử lại không tạo tác dụng phụ nhiều lần.

Thử nghiệm tương thích phải dùng **cùng thông điệp thực tế**, không chỉ so sánh tên hoặc cấu trúc schema.

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Khuyến nghị |
| --- | --- | --- |
| Dùng `if (!value.field)` để tìm trường thiếu | `0`/`false`/`""` bị coi như thiếu | Kiểm tra thuộc tính và miền riêng |
| Dùng `?? default` cho mọi trường | `null` và thiếu đều bị tự ý thay thế | Mặc định theo hợp đồng, phân biệt nullable |
| Giữ tên trường nhưng âm thầm đổi đơn vị | Reader cũ hiểu sai mà không phát hiện | Version và migration có kiểm tra |
| Luôn bỏ qua trường lạ | Có thể bỏ qua quy tắc nghiệp vụ mới | Phân loại metadata và trường ngữ nghĩa |
| Luôn từ chối trường lạ | Tăng gián đoạn khi thêm metadata vô hại | Chọn chính sách theo ngữ cảnh và version |
| Giữ trường mở không giới hạn | Tốn RAM, lộ dữ liệu, mở bề mặt tấn công | Vùng extension có schema/quota |
| Gặp kind lạ thì xử lý như kind mặc định | Trạng thái nghiệp vụ bị sai | Từ chối/cách ly/forward opaque |
| Dùng TypeScript union để tin payload JSON | Compile-time không kiểm tra runtime | Decoder nhận `unknown` |
| Decoder trả một phần model dù có lỗi | Logic phía sau xử lý dữ liệu thiếu bất biến | Trả `Result` rõ ràng, không phát hành giá trị lỗi |
| Bỏ qua event lạ nhưng vẫn báo offset đã xử lý an toàn | Có thể mất sự kiện và sai replay | Chính sách offset, DLQ, theo partition |
| Đo tốc độ handler mà bỏ chi phí validate | Đánh giá sai hiệu năng đầu cuối | Đo cả parse, validation, chuyển đổi và xử lý |
| Chuyển số vào typed array trước khi validate | Giá trị có thể bị cắt hoặc đổi nghĩa | Kiểm tra miền trước khi đổi bố trí |

## 17. Bài tập thực hành

### Bài 1 — Xác định trạng thái của trường

Với hợp đồng `quantity` là số nguyên dương bắt buộc, phân loại các đầu vào:

```json
{}
```

```json
{"quantity": null}
```

```json
{"quantity": 0}
```

```json
{"quantity": "1"}
```

```json
{"quantity": 1}
```

Hãy phân biệt lỗi thiếu, lỗi kiểu, lỗi miền và dữ liệu hợp lệ.

### Bài 2 — Thiết kế chính sách PATCH

Một API cập nhật hồ sơ gồm `displayName`, `phone` và `marketingOptIn`. Hãy định nghĩa ý nghĩa của: không gửi `phone`, gửi `phone=null`, gửi `marketingOptIn=false`, gửi `displayName=""`. Trường nào được phép xóa và trường nào phải từ chối?

### Bài 3 — Tương thích trường mới

V2 thêm `correlationId` vào `item-added`. Reader v1 theo strict sẽ phản hồi thế nào? Reader v1 bỏ qua trường dư có thể tiếp tục xử lý khi nào? Nếu reader phải đọc rồi ghi lại message, cần thêm yêu cầu nào?

### Bài 4 — Biến thể mới trong luồng sự kiện

Một hệ thống v1 chỉ hỗ trợ `item-added` và `cart-closed`; v2 thêm `item-returned`. Message mới xuất hiện giữa hai message cũ trên cùng `cartId`. Mô tả rủi ro nếu v1 bỏ qua message mới và gợi ý chính sách xử lý để không mất tính nhất quán.

### Bài 5 — Viết test bổ sung

Mở rộng các test `decodeCartEvent` để kiểm tra: `note=null`, `note=""`, `note=" giao tối "`, `schemaVersion=2`, `reason="refunded"` và `reason` xuất hiện trong `item-added`. Nêu kết quả kỳ vọng.

### Bài 6 — Tối ưu có giới hạn

Một dịch vụ nhận 500.000 sự kiện mỗi phút, trong đó 2% là biến thể không hỗ trợ. Đề xuất các chỉ số cần theo dõi và cách tổ chức xử lý lô vừa giữ đúng hợp đồng vừa tránh bộ nhớ tăng không kiểm soát. Có nên đưa các bản ghi lỗi vào typed array hoặc tính tổng chung không?

### Bài 7 — So sánh chính sách trường dư

Hãy đề xuất chính sách riêng cho ba hệ thống: API chuyển tiền, kho lưu trữ sự kiện để phát lại và trình xem JSON. Mỗi chính sách cần chỉ rõ trường hợp từ chối, bỏ qua hoặc giữ lại, và điều kiện đi kèm.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** `{}` thiếu; `null` và `"1"` sai kiểu; `0` đúng kiểu số nhưng sai miền; `1` hợp lệ.

**Bài 2.** Trong hợp đồng PATCH tùy chỉnh, có thể quy định thiếu `phone` = giữ nguyên, `phone=null` = xóa số, `marketingOptIn=false` = chủ động tắt và `displayName=""` = từ chối vì tên bắt buộc có nội dung. Phải công bố riêng nếu API dùng JSON Merge Patch/JSON Patch.

**Bài 3.** Reader strict v1 từ chối `correlationId` vì là trường lạ. Reader bỏ qua có thể xử lý nếu metadata không đổi ý nghĩa và hợp đồng cho phép. Nếu cần đọc–ghi lại, phải bảo toàn trường mới hoặc từ chối thao tác không thể bảo toàn.

**Bài 4.** Trạng thái dẫn xuất có thể sai khi bỏ qua sự kiện trả hàng. Cân nhắc tạm dừng theo `cartId`, đưa message vào vùng cách ly, nâng cấp handler, phát lại theo ID/thứ tự có kiểm soát và bảo đảm không nhân đôi tác dụng phụ.

**Bài 5.** `note=null` → `TYPE`; `note=""` → `RANGE`; `note=" giao tối "` → hợp lệ, chuẩn hóa thành `"giao tối"`; `schemaVersion=2` → `UNSUPPORTED_VERSION`; `reason="refunded"` của `cart-closed` → `FORMAT`; `reason` trong `item-added` → `UNKNOWN_FIELD`.

**Bài 6.** Đo thông lượng, p95/p99, tỷ lệ lỗi theo code và version, kích thước hàng đợi, bộ nhớ đỉnh, độ trễ cách ly, tỷ lệ retry và tiến độ consumer theo partition. Bản ghi lỗi cần tách riêng khỏi lõi tính toán; giới hạn lô, quota, backpressure và lưu payload an toàn. Không đưa message chưa hiểu vào mảng số nghiệp vụ.

**Bài 7.** API chuyển tiền thường strict và version rõ; kho sự kiện có thể giữ opaque envelope đã giới hạn, ghi nhận biến thể chưa hỗ trợ và chỉ phát lại khi có decoder; trình xem JSON có thể giữ cấu trúc động nhưng phải kiểm soát dung lượng, độ sâu, escape khi hiển thị và không thực thi trường lạ.

</details>

## 18. Ghi nhớ và kết luận

- **Missing field — Trường thiếu:** thuộc tính không được cung cấp; khác `null`, `undefined` và chuỗi rỗng.
- **Required / optional:** trường bắt buộc hoặc tùy chọn; phải dựa trên hợp đồng và biến thể dữ liệu.
- **Default:** giá trị thay thế theo quy tắc đã công bố, có thể phụ thuộc phiên bản.
- **Nullable:** trường được phép nhận `null`; không đồng nghĩa trường optional.
- **Unknown/extra field — Trường dư:** thuộc tính chưa được schema hiện tại định nghĩa.
- **Strict / strip / preserve:** ba chính sách từ chối, bỏ qua hoặc giữ lại trường dư.
- **Discriminator/tag:** trường xác định một biến thể trong hợp kiểu.
- **Unsupported variant:** giá trị tag chưa có handler/hợp đồng tương ứng.
- **Unsupported version:** phiên bản schema mà reader chưa hỗ trợ.
- **Decoder:** bước nhận dữ liệu chưa tin cậy và tạo giá trị hợp lệ hoặc lỗi tường minh.
- **Forward compatibility:** khả năng bên đọc cũ vẫn chấp nhận được một số thay đổi từ bên gửi mới, khi hợp đồng cho phép.
- **Backward compatibility:** khả năng bên đọc mới tiếp tục xử lý dữ liệu được tạo bởi phiên bản cũ.
- **Quarantine / dead-letter:** vùng giữ hoặc định tuyến thông điệp không thể xử lý theo chính sách đã định.
- **Exhaustive handling:** kiểm tra để mọi biến thể đã biết đều có nhánh xử lý.
- **Ownership:** trách nhiệm thay đổi và bảo toàn bất biến của dữ liệu.
- **Data layout:** bố trí dữ liệu trong bộ nhớ phục vụ mẫu truy cập và hiệu năng.

Trong thiết kế theo hướng dữ liệu, **trường thiếu**, **trường dư** và **biến thể chưa hỗ trợ** là những trạng thái có ý nghĩa khác nhau. Hợp đồng phải mô tả cách giải quyết từng trạng thái trước khi dữ liệu đi vào phép biến đổi. Khi ranh giới tin cậy, chính sách phiên bản và trách nhiệm xử lý được thể hiện rõ, lõi nghiệp vụ sẽ dễ kiểm tra hơn; đồng thời các lựa chọn tối ưu về bố trí bộ nhớ, ECS, xử lý theo lô hay SIMD có thể được đánh giá mà không làm mất tính đúng đắn của dữ liệu.
