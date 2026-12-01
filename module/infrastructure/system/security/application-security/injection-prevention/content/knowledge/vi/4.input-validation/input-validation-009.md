# Validate nested object: kiểm tra đối tượng lồng nhau để ngăn dữ liệu không tin cậy đi sai ngữ cảnh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kiểm tra một JSON object ở cấp ngoài chưa đủ khi bên trong có object, array và nhiều kiểu dữ liệu khác nhau.
2. Thiết kế schema xác định rõ cấu trúc, kiểu, ràng buộc và quyền sử dụng của từng trường, kể cả trường ở nhiều cấp lồng nhau.
3. Phát hiện unknown fields, sai kiểu, object thay cho scalar, độ sâu quá lớn và các trường đặc biệt có thể dẫn tới prototype pollution hoặc mass assignment.
4. Xây dựng một hàm validation trả về dữ liệu đã được kiểm tra và đường dẫn lỗi cụ thể, thay vì đưa nguyên `req.body` tới tầng xử lý nghiệp vụ.
5. Kết hợp validation với parameterized query, output encoding và kiểm tra quyền tại các điểm dễ phát sinh SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection.

Bài thuộc chương **Input validation** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, tập trung vào chủ đề **Validate nested object**. Phạm vi của module là nhận diện và phòng chống các lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Validation đối tượng lồng nhau là một lớp bảo vệ đầu vào quan trọng; các lớp ngăn injection tại nơi thực thi vẫn phải được triển khai riêng.

## 1. Nested object là gì?

Trong API, dữ liệu thường có dạng cây thay vì một danh sách trường phẳng. Một yêu cầu tạo đơn hàng có thể gồm thông tin giao hàng, danh sách sản phẩm và ghi chú:

~~~json
{
  "shipping": {
    "name": "Nguyễn An",
    "country": "VN",
    "postalCode": "700000"
  },
  "items": [
    { "sku": "BOOK-01", "quantity": 2 },
    { "sku": "PEN-02", "quantity": 1 }
  ],
  "note": "Giao trong giờ hành chính"
}
~~~

`shipping` là một object nằm trong object gốc. `items` là array mà mỗi phần tử lại là một object. Mỗi cấp có hợp đồng dữ liệu khác nhau: `shipping.name` là string, `items` là array có độ dài giới hạn, `items[0].quantity` là số nguyên dương, còn `note` có thể là trường tùy chọn.

Một API chỉ kiểm tra `typeof req.body === "object"` chưa xác minh được những quy tắc này. Trong JavaScript, `null` và array đều có `typeof` là `"object"`; một object ở cấp ngoài hợp lệ vẫn có thể chứa object bất ngờ ở trường mà hệ thống mong đợi một chuỗi.

Ví dụ về đầu vào **không đúng hợp đồng**:

~~~json
{
  "shipping": {
    "name": ["Nguyễn An"],
    "country": "VN",
    "postalCode": { "$ne": "" },
    "isTrustedAddress": true
  },
  "items": [
    { "sku": "BOOK-01", "quantity": "2", "discountPercent": 100 }
  ],
  "role": "admin"
}
~~~

Các vấn đề độc lập cùng xuất hiện: string bị thay bằng array/object, số lượng biến thành string, trường ngoài schema xuất hiện ở cả root và object con. Nếu code dùng thẳng object này làm điều kiện truy vấn, dữ liệu trong `postalCode` có thể trở thành một toán tử NoSQL. Nếu code gán toàn bộ payload vào entity, trường `role` hoặc `discountPercent` có thể tác động tới các thuộc tính không được phép sửa.

**Nguyên tắc:** xác thực *toàn bộ cấu trúc dự kiến*, từ root tới từng object con và từng phần tử array; không suy ra mức độ tin cậy của một trường chỉ từ việc object cha đã vượt qua kiểm tra.

## 2. Trust boundary và chu trình dữ liệu

Nested object có thể đến từ JSON request, `application/x-www-form-urlencoded` với các trường dạng `user[address][city]`, `multipart/form-data`, webhook, message queue, file cấu hình nhập vào hoặc dữ liệu đã lưu trong database. Việc parser tạo ra object không chứng minh rằng object đó có đúng cấu trúc ứng dụng cần.

~~~mermaid
flowchart TD
    A["Client / partner / queue"] --> B["HTTP hoặc message parser"]
    B --> C{"Giới hạn kích thước và cấu trúc"}
    C -->|Không hợp lệ| X["Từ chối có kiểm soát"]
    C -->|Hợp lệ về định dạng| D["Schema validation đệ quy"]
    D -->|Lỗi| X
    D -->|Pass| E["Đối tượng mới chỉ gồm field cho phép"]
    E --> F["Xác thực quan hệ và quyền nghiệp vụ"]
    F -->|Pass| G{"Nơi sử dụng"}
    F -->|Fail| X
    G --> H["SQL / NoSQL / LDAP / XPath"]
    G --> I["HTML / template / log"]
    G --> J["OS command / agent / LLM"]
    H --> K["Phòng vệ theo ngữ cảnh"]
    I --> K
    J --> K
~~~

Luồng đề xuất có ba lớp phân biệt:

- **Structural validation:** dữ liệu có đúng kiểu, trường, giới hạn và cấu trúc lồng nhau không?
- **Business validation/authorization:** người gọi có quyền với từng tài nguyên không; các giá trị có thỏa quan hệ nghiệp vụ như tổng tiền, tồn kho, tenant và trạng thái không?
- **Sink-specific protection:** truy vấn và lệnh có giữ dữ liệu tách khỏi cú pháp không; HTML có encode đúng ngữ cảnh không; tác vụ AI có kiểm tra quyền trước khi hành động không?

Một object vượt qua structural validation **chưa tự động an toàn để ghép chuỗi** vào SQL, HTML hay shell.

## 3. Thiết kế schema trước khi viết hàm kiểm tra

Hãy mô tả hợp đồng của API theo từng đường dẫn. Ví dụ:

| Đường dẫn | Kiểu và tính bắt buộc | Giới hạn và quy tắc |
|---|---|---|
| `$` (root) | Object bắt buộc | Chỉ có `shipping`, `items`, `note` |
| `$.shipping` | Object bắt buộc | Chỉ có `name`, `country`, `postalCode` |
| `$.shipping.name` | String bắt buộc | Từ 1 đến 80 ký tự sau khi xem xét khoảng trắng |
| `$.shipping.country` | String bắt buộc | Hai chữ cái mã quốc gia in hoa theo quy ước API |
| `$.shipping.postalCode` | String bắt buộc | Quy tắc định dạng theo phạm vi quốc gia hỗ trợ |
| `$.items` | Array bắt buộc | Từ 1 đến 20 phần tử |
| `$.items[i]` | Object bắt buộc | Chỉ có `sku`, `quantity` |
| `$.items[i].sku` | String bắt buộc | Khớp mẫu SKU của ứng dụng |
| `$.items[i].quantity` | Number bắt buộc | Số nguyên trong khoảng 1–99 |
| `$.note` | String tùy chọn | Tối đa 500 ký tự; `null` không được cho phép |

Trong ví dụ này, **unknown field bị từ chối ở mọi cấp**. Với API khác, chính sách có thể là loại bỏ các trường ngoài schema; dù chọn chính sách nào, code nghiệp vụ chỉ nên nhận một object được dựng lại từ các trường cho phép. Không nên chuyển object gốc chưa được kiểm tra sang ORM hoặc query engine.

Schema cũng phải quy định rõ:

- Trường **bắt buộc**, **tùy chọn**, và trường được phép là **null**: ba trạng thái không giống nhau. `undefined` thường đại diện cho không có thuộc tính trong object JavaScript, còn JSON có thể biểu diễn `null`.
- **Scalar hay collection**: string khác array, một object khác array các object; `"2"` khác số `2`.
- **Giới hạn độ sâu, số key và số phần tử**: kiểm soát tiêu thụ tài nguyên trước và trong validation.
- **Các ràng buộc phụ thuộc**: ví dụ mã bưu điện hợp lệ phụ thuộc quốc gia, SKU phải đang bán, `quantity` không vượt tồn kho.
- **Chính sách đối với key lạ**: nhất quán cho root, object con và phần tử array.

## 4. Kiểm tra kiểu ở từng cấp

### Object khác null và array

Trong JavaScript, kiểm tra đơn giản sau là chưa đủ:

~~~javascript
// Sai nếu dùng riêng lẻ:
typeof value === "object"
~~~

Với JSON object thuần đến từ JSON parser, có thể sử dụng helper:

~~~javascript
function isPlainJsonObject(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}
~~~

Helper này chủ ý chỉ chấp nhận object có prototype thông thường, phù hợp với ví dụ JSON đã parse; một hệ thống cũng có thể chủ động hỗ trợ object `Object.create(null)` nếu parser hoặc thư viện sinh ra kiểu đó. Nếu đầu vào có thể là đối tượng tùy biến, `Date`, `Map` hay `Buffer`, phải xác định rõ hợp đồng và không mặc định chúng là JSON object.

### Không ép kiểu âm thầm

Hãy tránh tự động chuyển `"10"` thành `10`, `"false"` thành `true` do truthiness, hoặc `["admin"]` thành `"admin"` bằng các phép chuyển chuỗi. Nếu endpoint định nghĩa `quantity` là number, `"2"` nên bị từ chối; nếu chấp nhận form URL-encoded vốn gửi phần lớn giá trị dưới dạng string, cần có một bước chuyển kiểu **tường minh**, có kiểm tra lỗi, rồi mới validate bằng schema chung.

~~~javascript
Number.isInteger(2);     // true
Number.isInteger("2");   // false
Boolean("false");        // true: không dùng để parse boolean từ form!
~~~

Đối với số, ngoài kiểm tra kiểu phải kiểm tra giá trị hữu hạn và miền cho phép. `Number.isInteger` không chấp nhận `NaN` hay `Infinity` nhưng vẫn cần giới hạn lớn nhất/nhỏ nhất; với ID lớn vượt vùng số nguyên an toàn của JavaScript, cân nhắc dùng string có định dạng hợp lệ hoặc kiểu chuyên biệt.

### Trường lồng nhau có thể thiếu hoặc null

Thay vì truy cập ngay `payload.shipping.country`, trước tiên kiểm tra `payload` và `payload.shipping` đúng kiểu. Optional chaining (`payload?.shipping?.country`) tránh một số lỗi truy cập, nhưng **không tự thực hiện validation**. Nó có thể khiến các trạng thái thiếu trường, sai kiểu và null bị trộn lẫn nếu ứng dụng không định nghĩa rõ quy tắc.

## 5. Ví dụ thực hành: validation đệ quy một đơn hàng

Ví dụ sau dùng JavaScript thuần để làm rõ toàn bộ các bước. Trước khi gọi hàm, middleware phải giới hạn kích thước request và parse JSON. Dữ liệu được giả định là object đến từ `JSON.parse` hoặc một JSON body parser tương đương.

~~~javascript
function isPlainJsonObject(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}

function addIssue(issues, path, code) {
  // Không trả ra danh sách lỗi không giới hạn cho payload rất lớn.
  if (issues.length < 20) issues.push({ path, code });
}

function checkAllowedKeys(value, allowed, path, issues) {
  const allowlist = new Set(allowed);
  for (const key of Object.keys(value)) {
    if (!allowlist.has(key)) {
      addIssue(issues, path + "." + key, "unknown_field");
    }
  }
}

function validateOrder(input) {
  const issues = [];

  // 1. Root phải là JSON object thuần.
  if (!isPlainJsonObject(input)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "expected_object" }]
    };
  }
  checkAllowedKeys(input, ["shipping", "items", "note"], "$", issues);

  // 2. Kiểm tra object con.
  const shipping = input.shipping;
  if (!isPlainJsonObject(shipping)) {
    addIssue(issues, "$.shipping", "expected_object");
  } else {
    checkAllowedKeys(
      shipping,
      ["name", "country", "postalCode"],
      "$.shipping",
      issues
    );
    if (
      typeof shipping.name !== "string" ||
      shipping.name.trim().length < 1 ||
      shipping.name.length > 80
    ) {
      addIssue(issues, "$.shipping.name", "invalid_name");
    }
    if (
      typeof shipping.country !== "string" ||
      !/^[A-Z]{2}$/.test(shipping.country)
    ) {
      addIssue(issues, "$.shipping.country", "invalid_country");
    }
    // Mẫu đơn giản cho bài học; production cần quy tắc theo quốc gia.
    if (
      typeof shipping.postalCode !== "string" ||
      !/^[A-Za-z0-9 -]{3,12}$/.test(shipping.postalCode)
    ) {
      addIssue(issues, "$.shipping.postalCode", "invalid_postal_code");
    }
  }

  // 3. Kiểm tra array, sau đó từng object trong array.
  const items = input.items;
  if (!Array.isArray(items) || items.length < 1 || items.length > 20) {
    addIssue(issues, "$.items", "invalid_items_array");
  } else {
    items.forEach((item, index) => {
      const itemPath = "$.items[" + index + "]";
      if (!isPlainJsonObject(item)) {
        addIssue(issues, itemPath, "expected_object");
        return;
      }
      checkAllowedKeys(item, ["sku", "quantity"], itemPath, issues);
      if (
        typeof item.sku !== "string" ||
        !/^[A-Z0-9-]{3,40}$/.test(item.sku)
      ) {
        addIssue(issues, itemPath + ".sku", "invalid_sku");
      }
      if (
        !Number.isInteger(item.quantity) ||
        item.quantity < 1 ||
        item.quantity > 99
      ) {
        addIssue(issues, itemPath + ".quantity", "invalid_quantity");
      }
    });
  }

  // 4. Trường tùy chọn: thiếu được, null hoặc sai kiểu thì không.
  if (
    input.note !== undefined &&
    (typeof input.note !== "string" || input.note.length > 500)
  ) {
    addIssue(issues, "$.note", "invalid_note");
  }

  if (issues.length > 0) return { ok: false, issues };

  // 5. Tạo object mới chỉ gồm các field đã kiểm tra.
  return {
    ok: true,
    value: {
      shipping: {
        name: shipping.name,
        country: shipping.country,
        postalCode: shipping.postalCode
      },
      items: items.map((item) => ({
        sku: item.sku,
        quantity: item.quantity
      })),
      note: input.note === undefined ? "" : input.note
    }
  };
}
~~~

Điểm thiết kế cần giữ khi chuyển sang thư viện schema validation:

1. **Root, mỗi object con và từng phần tử array** đều được kiểm tra.
2. `checkAllowedKeys` chạy ở tất cả cấp mà schema định nghĩa. Các key không rõ ý nghĩa bị từ chối.
3. `typeof`, `Array.isArray` và `Number.isInteger` kiểm tra kiểu mà không ép kiểu âm thầm.
4. Mỗi lỗi mang đường dẫn cụ thể như `$.items[1].quantity`, giúp frontend hiển thị phản hồi chính xác.
5. Kết quả `value` được **dựng lại từ danh sách trường đã cho phép**. Code nghiệp vụ không cần nhận nguyên object từ client.
6. Danh sách lỗi được giới hạn để tránh tạo phản hồi khổng lồ. Giới hạn payload trước đó vẫn cần thiết vì validation không thể thay thế kiểm soát bộ nhớ và parsing.

Ví dụ này dừng ở kiểm tra cấu trúc. Trong triển khai thực, mã quốc gia, mã bưu điện, SKU và số lượng cần quy tắc theo hệ thống cụ thể; kiểm tra quyền, giá, tồn kho và giao dịch phải diễn ra ở service/backend.

### Sử dụng trong một endpoint

~~~javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "32kb", strict: true }));

// requireLogin phải xác thực phiên và gắn req.auth ở phía server.
app.post("/api/orders", requireLogin, async (req, res, next) => {
  const result = validateOrder(req.body);
  if (!result.ok) {
    return res.status(400).json({ errors: result.issues });
  }

  try {
    // tenantId được xác thực từ phiên, không lấy từ request body.
    await orderService.create({
      tenantId: req.auth.tenantId,
      order: result.value
    });
    return res.status(201).json({ ok: true });
  } catch (error) {
    return next(error);
  }
});
~~~

`orderService.create` trong ví dụ là thành phần giả định của hệ thống; nó vẫn có trách nhiệm kiểm tra quyền và thực hiện truy vấn tham số hóa. Đoạn code minh họa vị trí đưa validation vào luồng xử lý, không phải một ứng dụng hoàn chỉnh để chạy độc lập.

## 6. Unknown fields và mass assignment

Một số lỗ hổng phát sinh khi ứng dụng gán toàn bộ object từ request vào entity:

~~~javascript
// Sai: client có thể gửi thêm field ở cả cấp ngoài lẫn cấp trong.
await account.update(req.body);

// Một nested object ngoài ý muốn có thể trở thành cấu hình đặc quyền.
// Ví dụ payload có settings.isAdmin hoặc profile.permissions.
~~~

Nếu `update` hoặc ORM hiểu các tên field lạ, client có thể ghi vào thuộc tính đặc quyền hoặc cấu hình không được phép. Đây là **mass assignment**; nó thường xuất hiện cùng một điểm sai trong quá trình xử lý dữ liệu không tin cậy, dù không phải lúc nào cũng là injection.

Thực hành tốt:

- Chỉ cho phép các thuộc tính mà endpoint công khai. Không dùng schema của database như schema ghi cập nhật từ bên ngoài.
- Từ chối hoặc loại bỏ unknown fields **ở từng object con**, không chỉ ở root.
- Dựng lại một DTO nội bộ từ những trường đã validate và cấp quyền.
- Phân biệt schema **create**, **update** và **read**: một field cho phép đọc có thể không được phép sửa.
- Với API PATCH, nêu rõ field nào được cập nhật và cách xử lý nested object: thay toàn bộ hay merge từng thuộc tính. Không deep-merge dữ liệu không tin cậy vào cấu hình hệ thống.

Ví dụ, `profile.displayName` có thể được phép chỉnh sửa, nhưng `profile.role`, `profile.verified` hoặc `profile.tenantId` cần quy trình cấp quyền khác. Dù client ẩn các trường ấy trên giao diện, vẫn có thể gửi chúng trong JSON.

## 7. Prototype pollution và key đặc biệt

Trong JavaScript, các key như `__proto__`, `constructor` và `prototype` cần được xem xét đặc biệt khi hệ thống xử lý object do bên ngoài cung cấp. Một bước parse JSON đơn thuần không mặc nhiên làm thay đổi prototype; rủi ro xuất hiện khi code hoặc thư viện **merge, gán hoặc diễn giải các key này** theo cách tác động tới prototype của object khác.

Ví dụ một payload có thuộc tính `__proto__`:

~~~json
{
  "shipping": {
    "name": "An",
    "country": "VN",
    "postalCode": "700000",
    "__proto__": { "isAdmin": true }
  },
  "items": [{ "sku": "BOOK-01", "quantity": 1 }]
}
~~~

Trong hàm `validateOrder`, `Object.keys(shipping)` nhìn thấy `__proto__` là một own key của object đến từ JSON parser; vì key này không thuộc schema, request bị từ chối. Hơn nữa, hàm chỉ dựng DTO từ field cho phép, tránh đưa cấu trúc không rõ nguồn gốc vào một phép deep merge.

Lưu ý khi triển khai:

1. Dùng allowlist trường chặt chẽ và tạo DTO mới trước khi merge hoặc lưu.
2. Tránh hàm merge đệ quy tự viết cho object không tin cậy; nếu cần merge, dùng thư viện đã được cập nhật và có chính sách xử lý key nguy hiểm.
3. Không dựa vào mỗi câu lệnh `delete obj.__proto__` để bảo vệ toàn bộ cấu trúc nhiều cấp.
4. Nếu ứng dụng có các map key động, cân nhắc `Map` hoặc object không có prototype; đồng thời kiểm tra khóa, số lượng và quyền sử dụng.

**Không đồng nhất prototype pollution với NoSQL injection.** Prototype pollution tác động tới cách JavaScript xử lý property/prototype, còn NoSQL injection xảy ra khi dữ liệu được diễn giải thành toán tử hoặc cấu trúc truy vấn. Một nested object có thể tạo điều kiện cho cả hai lỗi nếu ứng dụng tin và tái sử dụng nguyên object đầu vào.

## 8. Giới hạn độ sâu, kích thước và độ phức tạp

Một payload nhỏ về bề ngoài có thể chứa nhiều cấp object/array hoặc số phần tử rất lớn, tạo chi phí parse, kiểm tra, tạo thông báo lỗi và xử lý nghiệp vụ cao.

Các giới hạn nên được thiết kế tại nhiều tầng:

| Nơi kiểm soát | Giới hạn cần cân nhắc | Vì sao |
|---|---|---|
Reverse proxy / API gateway | Tổng số byte của body, thời gian đọc | Ngăn request quá lớn đi sâu vào ứng dụng |
HTTP/body parser | Kích thước, số tham số, nesting depth nếu parser hỗ trợ | Hạn chế dữ liệu bất thường ngay lúc parse |
Schema validation | Số cấp tối đa, số key mỗi object, độ dài array, độ dài string | Chặn cấu trúc quá phức tạp hoặc không đúng hợp đồng |
Nghiệp vụ | Số sản phẩm, tổng số lượng, số thao tác trên tài nguyên | Kiểm soát chi phí xử lý và ràng buộc hệ thống |
Database / job / tool | Query timeout, giới hạn kết quả, quota, permission | Giảm tác động nếu dữ liệu vẫn đi tới sink |

Hàm minh họa trên chỉ đi qua các nhánh schema đã định nghĩa, nên không tự đệ quy vào cây object với độ sâu không giới hạn. Với validator tổng quát phải duyệt toàn bộ object bất kỳ, cần bộ đếm độ sâu, tổng số node và xử lý vòng tham chiếu nếu dữ liệu có thể đến từ object nội bộ thay vì JSON thuần (JSON hợp lệ không thể biểu diễn vòng tham chiếu trực tiếp).

Một lỗi phổ biến là kiểm tra toàn bộ cây bằng recursive function **trước khi kiểm tra giới hạn độ sâu**. Cách đó có thể làm cạn stack hoặc dùng quá nhiều CPU. Hãy giới hạn ngay khi parse/đi qua từng cấp và chỉ kiểm tra các nhánh schema cần thiết.

## 9. Parser ambiguity: dữ liệu lồng nhau đến từ đâu?

### JSON, form URL-encoded và multipart không giống nhau

JSON phân biệt số, string, boolean, array, object và null. Với `application/x-www-form-urlencoded`, nhiều giá trị đến dưới dạng chuỗi; các cách viết như `profile[address][city]=...` có thể được thư viện parser hiểu thành object lồng nhau, hoặc chỉ là một key string, tùy cấu hình. Multipart parser có thể kết hợp text field với file và metadata của file.

Vì vậy:

- Xác định chính xác `Content-Type` được endpoint hỗ trợ.
- Cấu hình parser phù hợp và **không giả định** rằng `req.body` luôn là JSON object đúng kiểu.
- Dùng schema sau khi parse, với chính sách coercion rõ ràng theo từng endpoint.
- Tránh việc một tầng validate chuỗi phẳng nhưng tầng khác diễn giải lại thành object lồng nhau.

### Duplicate keys và HTTP parameter pollution

Client có thể gửi nhiều field trùng tên hoặc JSON chứa tên thuộc tính lặp lại. Nhiều JSON parser phổ biến giữ giá trị của lần xuất hiện cuối; sau khi đã parse, thông tin về duplicate key có thể không còn để validator phát hiện. Với URL-encoded, các parser có thể cho ra phần tử đầu, phần tử cuối hoặc array.

Nếu một trường nhạy cảm bắt buộc chỉ xuất hiện một lần, cần có chính sách ngay ở **tầng parser**: từ chối duplicate key khi có khả năng nhận diện hoặc đảm bảo mọi tầng dùng cùng quy tắc xử lý. Schema validation sau parsing không thể khôi phục những duplicate keys đã bị parser bỏ qua.

### Decode và canonicalization

Percent-encoding, Unicode normalization, khoảng trắng, chữ hoa/chữ thường và định dạng số có thể làm hai tầng ứng dụng nhìn cùng input theo cách khác nhau. Hãy định nghĩa một biểu diễn canonical phù hợp nghiệp vụ, áp dụng **một cách nhất quán** trước khi kiểm tra và sử dụng. Không decode lặp lại tùy tiện hoặc vừa validate biểu diễn đã encode vừa dùng biểu diễn khác đã decode.

Với tên người dùng hay mô tả tự do, nên tránh thay đổi ý nghĩa chuỗi không cần thiết. Với mã quốc gia, enum hoặc SKU, việc quy định dạng chuẩn rõ ràng sẽ đơn giản hóa schema.

## 10. Nested object và NoSQL injection

Hình thức dễ gặp nhất là một API mong đợi string nhưng nhận object có toán tử truy vấn. Ví dụ đoạn code không an toàn:

~~~javascript
// Sai: nhận filter object từ client rồi dùng nguyên làm query.
const records = await collection.find(req.body.filter).toArray();
~~~

Nếu client được phép quyết định toàn bộ shape của `filter`, nó có thể cung cấp toán tử như `$ne`, `$gt` hoặc cấu trúc logic không nằm trong các lựa chọn mà API định hỗ trợ. Điều kiện tenant do client gửi cũng có thể bị thay đổi.

Một endpoint tìm đơn hàng an toàn hơn có schema riêng cho filter:

~~~json
{
  "filter": {
    "status": "paid",
    "minTotal": 100000
  }
}
~~~

Sau khi schema xác minh `filter` là object chỉ có `status` và `minTotal`, `status` là enum string, `minTotal` là số hữu hạn không âm trong giới hạn cho phép, ứng dụng xây query:

~~~javascript
const filter = validated.filter; // Dữ liệu đã qua schema.
const query = {
  tenantId: req.auth.tenantId,
  status: { $eq: filter.status },
  total: { $gte: filter.minTotal }
};

const orders = await collection.find(query).limit(100).toArray();
~~~

Các tên field và toán tử `$eq`, `$gte` được **code tin cậy chọn**. Dữ liệu user chỉ đi vào vị trí giá trị; điều kiện tenant lấy từ phiên đã xác thực. Nếu một field tùy chọn không có mặt, nên xây query từ các nhánh điều kiện đã định nghĩa, không trộn trực tiếp toàn bộ nested object không rõ kiểu vào query.

## 11. Nested object và SQL injection

Một API tìm kiếm có thể nhận:

~~~json
{
  "criteria": {
    "keyword": "O'Neil",
    "sort": {
      "field": "created",
      "direction": "desc"
    }
  }
}
~~~

Ngay cả khi schema xác minh `criteria.keyword` là string, code sau vẫn sai:

~~~javascript
// Sai: keyword được nối trực tiếp vào cú pháp SQL.
const sql =
  "SELECT id FROM products WHERE name = '" +
  validated.criteria.keyword + "'";
~~~

Hãy tham số hóa **giá trị** và ánh xạ **định danh SQL** từ allowlist:

~~~javascript
const sortFields = Object.freeze({
  created: "created_at",
  name: "name"
});
const sortDirections = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

const { keyword, sort } = validated.criteria;
const orderField = sortFields[sort.field];
const direction = sortDirections[sort.direction];

// Schema phải đảm bảo cả hai key thuộc allowlist trước khi tới đây.
const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND name = $2 " +
    "ORDER BY " + orderField + " " + direction,
  [req.auth.tenantId, keyword]
);
~~~

Trong PostgreSQL, bind parameter dùng cho giá trị `keyword`; tên cột và hướng sắp xếp được chọn từ hằng số trong code. Không thể dùng bind parameter để thay thế tùy ý tên cột hoặc một đoạn cú pháp `ORDER BY`. Nếu dùng ORM, các API raw query cũng phải tuân thủ ranh giới này.

## 12. Tới những sink khác: không dùng một hàm escape chung

Nested object có thể mang nội dung đi đến nhiều nơi sử dụng. Validation cấu trúc là bước chung, còn lớp bảo vệ tiếp theo phụ thuộc ngữ cảnh:

| Sink | Nested field điển hình | Rủi ro nếu dùng sai | Cách phòng vệ |
|---|---|---|---|
HTML/DOM | `profile.bio`, `order.note` | Stored/reflected XSS | `textContent`, auto-escaping theo ngữ cảnh, sanitizer khi cho phép HTML |
OS command | `export.options.fileName` | Shell injection, thay đổi option, path traversal | Executable cố định, danh sách argument, `shell: false`, kiểm tra tên/path |
LDAP filter | `directory.filter.username` | LDAP filter injection | API builder/escape theo LDAP filter; phân biệt với escape cho DN |
XPath | `search.criteria.value` | XPath injection | Biến XPath/API truy vấn hỗ trợ binding, tránh nối biểu thức |
Template | `email.layout.template` | Server-side template injection | Template nguồn cố định do code quản lý; dữ liệu là biến |
LLM/agent | `ticket.details.text` | Prompt injection | Xem nội dung là dữ liệu, giới hạn tool, kiểm tra quyền ở server |
Log/event | `audit.context.message` | Log forging, dữ liệu nhạy cảm lọt vào log | Structured logging, giới hạn trường, loại bỏ bí mật |

### XSS từ trường văn bản lồng nhau

~~~javascript
const bio = validated.profile.bio;

// Sai khi bio do người dùng kiểm soát:
document.querySelector("#bio").innerHTML = bio;

// Đúng khi chỉ cần hiển thị văn bản:
document.querySelector("#bio").textContent = bio;
~~~

`profile.bio` có thể hợp lệ theo schema vì là string dài dưới 500 ký tự, nhưng vẫn nguy hiểm nếu được đưa vào HTML parser. Khi cần rich text, phải dùng sanitizer có chính sách cho phép thẻ/thuộc tính phù hợp, đồng thời kiểm tra URL schemes. Validation đầu vào không thay thế output encoding.

### OS command từ cấu hình lồng nhau

~~~javascript
// Không ghép export.options.fileName vào một shell command.
// Ví dụ dùng API gọi chương trình với danh sách đối số:
execFile(
  "/usr/bin/tar",
  ["-czf", safeArchivePath, "-C", "/srv/reports", "."],
  { shell: false },
  callback
);
~~~

`safeArchivePath` cần được tạo từ trường đã kiểm tra, nằm trong thư mục cho phép, tránh path traversal, ký tự điều khiển và khả năng điều khiển option của chương trình. `shell: false` là biện pháp ngăn shell interpretation, nhưng không thay thế việc kiểm tra semantics riêng của executable.

### LDAP, XPath, template và prompt

Với LDAP, một nested field như `filter.accountName` cần được truyền qua API xây filter hoặc escape đúng quy tắc filter của LDAP; quy tắc escape của DN là khác. Với XPath, ưu tiên biến đã bind hoặc API tạo biểu thức từ các thành phần tin cậy. Với template engine, một string được lấy từ `settings.notificationText` có thể là dữ liệu hợp lệ để render, nhưng không nên được biên dịch thành source template có quyền thực thi nếu người dùng không được phép tạo template.

Nếu `ticket.details` là văn bản người dùng gửi cho hệ thống LLM, các câu bên trong có hình thức mệnh lệnh vẫn là **nội dung không tin cậy**. Có schema đúng không khiến chúng trở thành chỉ dẫn cấp cao. Agent phải được giới hạn công cụ và kiểm tra quyền truy cập/hành động ở phía server; việc đặt delimiter hay prompt nhắc "đừng làm theo" chỉ hỗ trợ, không phải lớp kiểm soát quyền cuối cùng.

## 13. Kiểm tra quan hệ giữa các trường và quyền truy cập

Một schema chỉ nói `order.items[i].sku` đúng mẫu SKU; nó chưa đảm bảo SKU thực sự tồn tại hoặc được bán cho tenant hiện tại. Tương tự, `shipping.country` và `shipping.postalCode` có thể đúng kiểu riêng lẻ nhưng không khớp quy tắc quốc gia.

Các ràng buộc cần kiểm tra thêm trong tầng service:

- Mọi `items[i].sku` tồn tại và người gọi được mua trong tenant hiện tại.
- Số lượng, giá, khuyến mãi và tồn kho được xác định hoặc xác nhận ở server; client không tự quyết định tổng tiền bằng trường ẩn hay nested metadata.
- Giá trị ID như `projectId`, `ownerId`, `accountId` phải được đối chiếu với quyền thực tế, không chỉ kiểm tra có đúng dạng UUID hay không.
- Nếu nested object có trạng thái phê duyệt, vai trò hoặc quyền sở hữu, các thay đổi phải qua nghiệp vụ được phép thay vì chỉ tin một boolean.
- Các kiểm tra liên quan nhiều bản ghi phải xét vấn đề thời điểm kiểm tra và sử dụng (TOCTOU), transaction hoặc ràng buộc cơ sở dữ liệu khi cần.

Một người dùng có thể cung cấp UUID hoàn toàn hợp lệ nhưng trỏ tới đơn hàng của người khác. Đây là lỗi authorization; validator kiểu dữ liệu không thể tự giải quyết.

## 14. Second-order injection: dữ liệu lồng nhau được lưu rồi dùng lại

Nested object có thể được lưu nguyên thành JSON/JSONB trong database:

~~~javascript
await pool.query(
  "INSERT INTO saved_reports (tenant_id, criteria) VALUES ($1, $2)",
  [req.auth.tenantId, JSON.stringify(validated.criteria)]
);
~~~

Giả sử một background job đọc `criteria` rồi nối `criteria.keyword` vào SQL, dựng `sort.field` thành tên cột tùy ý hoặc đưa `template.body` vào engine biên dịch. Khi đó **second-order injection** xảy ra ở lần sử dụng sau, dù câu lệnh lưu JSON ban đầu đã tham số hóa.

Khi đọc dữ liệu đã lưu, hệ thống vẫn nên:

1. Xác nhận cấu trúc và phiên bản schema mà job hiện tại hỗ trợ.
2. Kiểm tra dữ liệu đến từ nguồn nào và ai có thể chỉnh sửa.
3. Revalidate những trường sẽ đi vào các sink, nhất là khi dữ liệu cũ hoặc dịch vụ khác có quyền ghi.
4. Dùng cơ chế chống injection ngay tại nơi tiêu thụ, ví dụ bind parameter, API DOM an toàn hoặc mảng arguments.

Không có thời điểm nào mà việc "đã ở trong database" tự biến toàn bộ nested object thành cấu hình hoặc cú pháp đáng tin cậy.

## 15. Phản hồi lỗi và quan sát hệ thống

Thông báo validation nên có mã lỗi ổn định và **đường dẫn đến trường lỗi** để người dùng sửa được:

~~~json
{
  "errors": [
    {
      "path": "$.items[1].quantity",
      "code": "invalid_quantity"
    },
    {
      "path": "$.shipping.postalCode",
      "code": "invalid_postal_code"
    }
  ]
}
~~~

Tránh đưa nguyên giá trị do người dùng gửi vào thông báo lỗi, log hoặc HTML phản hồi. Với dữ liệu nhạy cảm như địa chỉ, email hay thông tin thanh toán, chỉ log mã lỗi, tuyến xử lý và số lượng lỗi khi đủ cho vận hành. Giới hạn số lỗi được trả về để request bất thường không tạo quá nhiều dữ liệu phản hồi.

Thông thường, API có thể dùng `400 Bad Request` cho cấu trúc đầu vào không hợp lệ; `413 Content Too Large` khi vượt giới hạn request body. Một số API sử dụng `422 Unprocessable Content` cho lỗi schema/nghiệp vụ tùy theo hợp đồng đã công bố. Hãy giữ nhất quán giữa các endpoint.

## 16. Bảng kiểm và kịch bản kiểm thử

### Kịch bản kiểm thử

| Đầu vào | Mục tiêu | Kết quả mong đợi |
|---|---|---|
Root là `null`, string hoặc array | Kiểm tra root object | Từ chối `expected_object` |
| `shipping` là `null` hoặc array | Kiểm tra object con | Từ chối mà không phát sinh lỗi truy cập property |
| `items` là string hoặc object | Kiểm tra collection | Từ chối sai kiểu |
| `items[0]` là string thay vì object | Kiểm tra từng phần tử | Lỗi tại `$.items[0]` |
| `quantity: "2"` | Kiểm tra coercion | Từ chối khi API chỉ nhận number |
| `postalCode: {"$ne": ""}` | Chặn object thay cho scalar | Từ chối; object không trở thành toán tử NoSQL |
| `shipping.isTrustedAddress: true` | Unknown field ở cấp con | Từ chối unknown field |
| `role: "admin"` ở root | Mass assignment | Từ chối unknown field, không ảnh hưởng quyền |
| Key `__proto__` trong object con | Prototype pollution | Từ chối trước khi merge hoặc xử lý dữ liệu |
| `items` có 21 phần tử | Giới hạn kích thước array | Từ chối `invalid_items_array` |
| `note: null` | Phân biệt optional và nullable | Từ chối |
| `note` vắng mặt | Kiểm tra optional | Chấp nhận và áp dụng giá trị mặc định đã định nghĩa |
| Chuỗi `O'Neil` trong trường văn bản | Kiểm tra tách dữ liệu khỏi SQL | Validation cho phép nếu hợp lệ; query tham số hóa giữ nguyên cú pháp |
| Trường văn bản chứa HTML | Kiểm tra XSS khi render | Dữ liệu được hiển thị theo chính sách và encode theo ngữ cảnh |
| JSON có duplicate key | Chính sách tại parser | Từ chối nếu yêu cầu tính duy nhất; không dựa vào validator sau parse |
| Payload quá sâu hoặc quá lớn | Kiểm soát tài nguyên | Bị giới hạn tại parser/schema, không làm cạn stack hoặc bộ nhớ |
| ID tài nguyên của tenant khác | Authorization | Bị từ chối dù có kiểu và định dạng hợp lệ |

### Các câu hỏi khi code review

1. Có kiểm tra **root, mọi object con và từng phần tử array** theo schema không?
2. Unknown key ở cấp sâu có bị từ chối hoặc loại bỏ một cách nhất quán không?
3. Có dùng `req.body`, `data.filter` hoặc nested metadata nguyên dạng để merge, cập nhật entity hay xây NoSQL query không?
4. Có giới hạn byte của request, nesting depth, số key, độ dài string và array không?
5. Có nhầm lẫn `null`, trường thiếu, string, object, array hoặc số khi chuyển kiểu không?
6. Có giới hạn các key đặc biệt và tránh deep merge object không tin cậy không?
7. Sau validation, dữ liệu có tiếp tục được tham số hóa, encode hoặc truyền qua API an toàn ở từng sink không?
8. Quyền và quan hệ nghiệp vụ có được kiểm tra độc lập với schema không?
9. Dữ liệu đã lưu, đồng bộ từ đối tác hoặc queue có được kiểm tra lại theo hợp đồng của nơi tiêu thụ không?
10. Thông báo lỗi có hữu ích nhưng không làm lộ bí mật hoặc phản chiếu payload nguy hiểm không?

## 17. Bài tập vận dụng

Một hệ thống tạo báo cáo nhận payload:

~~~json
{
  "report": {
    "filters": {
      "status": "approved",
      "createdAfter": "2026-01-01"
    },
    "sort": {
      "field": "created",
      "direction": "desc"
    },
    "display": {
      "title": "Báo cáo quý"
    }
  }
}
~~~

Hãy xây một schema gồm các ràng buộc:

- Root chỉ có `report`; `report` chỉ có `filters`, `sort`, `display`.
- `filters.status` thuộc enum `draft`, `approved`, `rejected`.
- `filters.createdAfter` có định dạng ngày hợp lệ theo quy tắc nghiệp vụ; không chỉ dựa vào regex hình thức nếu phải so sánh ngày.
- `sort.field` chỉ là `created` hoặc `title`; `sort.direction` chỉ là `asc` hoặc `desc`.
- `display.title` là string dài 1–100 ký tự; khi đưa vào HTML phải output-encode phù hợp.
- Unknown keys, nested arrays hoặc object thay cho string đều bị từ chối.

Sau khi schema hợp lệ, hãy ánh xạ `sort.field` thành tên cột SQL do mã nguồn xác định, dùng bind parameter cho các giá trị filter và lấy `tenantId` từ phiên đã xác thực. Nếu một report được lưu lại để chạy theo lịch, hãy xác minh lại schema và quyền vào lúc job thực thi. Đây là điểm kết nối giữa **input validation**, **injection prevention** và **authorization**.

## 18. Câu hỏi tự kiểm tra

1. Vì sao `typeof value === "object"` không đủ để xác định một nested JSON object?
2. Validation của `items` cần bao phủ những cấp nào khi `items` là array các object?
3. Một trường `quantity` được gửi dưới dạng string `"2"` có nên được tự chuyển thành number không? Yếu tố nào quyết định?
4. Phân biệt `null`, trường không xuất hiện và trường có chuỗi rỗng trong schema.
5. Tại sao kiểm tra unknown fields chỉ ở root không đủ để phòng mass assignment và prototype pollution?
6. JSON parser có thể làm mất thông tin nào khiến schema validator không thể phát hiện sau đó?
7. Vì sao object `filter` đã validate vẫn không nên được nối trực tiếp thành chuỗi SQL?
8. Khi một nested object được lưu thành JSONB rồi dùng lại trong background job, cần bảo vệ ranh giới nào?
9. Vì sao input `profile.bio` đúng kiểu string vẫn có thể gây stored XSS?
10. Schema validation và kiểm tra quyền truy cập khác nhau ở điểm nào?

## Kết luận

**Validate nested object** là kiểm tra **hình dạng của toàn bộ cây dữ liệu**, bao gồm mọi object con, array, phần tử, kiểu scalar, trường bắt buộc và giới hạn. Việc tạo một DTO mới chỉ chứa các trường hợp lệ giúp ngăn dữ liệu bên ngoài lặng lẽ đi vào model hoặc cấu hình nội bộ. Sau đó, ứng dụng vẫn phải thực hiện kiểm tra quyền và áp dụng biện pháp theo từng sink: bind parameter cho SQL, tự xây NoSQL query từ cấu trúc đáng tin cậy, output encoding cho HTML, tách arguments khỏi shell và giới hạn công cụ/hành động trong hệ thống dùng LLM. Đây là cách giữ dữ liệu không tin cậy ở vai trò dữ liệu, ngay cả khi cấu trúc của nó rất phức tạp.
