# Type validation: kiểm tra kiểu dữ liệu tại ranh giới tin cậy

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kiểu dữ liệu do client khai báo không tự trở thành kiểu dữ liệu đáng tin cậy ở backend.
2. Phân biệt **type validation** với kiểm tra định dạng, phạm vi giá trị, quy tắc nghiệp vụ, xác thực và phân quyền.
3. Thiết kế hợp đồng kiểu dữ liệu rõ ràng cho JSON body, query parameter, path parameter, header, form và thông điệp nhận từ hệ thống khác.
4. Nhận diện lỗi ép kiểu ngầm, giá trị `null`, object/array ngoài ý muốn, số không an toàn và các cách dữ liệu thay đổi cấu trúc truy vấn.
5. Áp dụng kiểm tra kiểu trước khi dữ liệu được đưa vào SQL/NoSQL, command, LDAP/XPath, template, HTML hoặc hệ thống AI.
6. Xây dựng bộ kiểm thử để chứng minh server từ chối kiểu dữ liệu không phù hợp, kể cả khi yêu cầu không đi qua giao diện ứng dụng.

## 1. Type validation là gì?

**Type validation** là bước xác định dữ liệu nhận được có thuộc **kiểu dữ liệu mà hợp đồng đầu vào cho phép** hay không. Ví dụ, endpoint tạo đơn hàng có thể yêu cầu:

- `productId`: chuỗi định danh sản phẩm.
- `quantity`: số nguyên trong phạm vi cho phép.
- `giftWrap`: boolean (`true` hoặc `false`), có thể không gửi.
- `note`: chuỗi văn bản tùy chọn, có giới hạn độ dài.

Request hợp lệ về kiểu có dạng:

```json
{
  "productId": "sku-42",
  "quantity": 2,
  "giftWrap": false,
  "note": "Giao trong giờ hành chính"
}
```

Những biến thể sau thể hiện **khác kiểu**, dù một số biến thể có vẻ “đọc được” đối với con người:

```json
{
  "productId": 42,
  "quantity": "2",
  "giftWrap": "false",
  "note": ["Giao sớm"]
}
```

Trường hợp nghiêm trọng hơn là client gửi một **đối tượng** ở nơi server dự kiến nhận chuỗi:

```json
{
  "username": { "$ne": null }
}
```

Nếu backend truyền `username` nguyên dạng vào bộ dựng truy vấn MongoDB, object có thể bị hiểu thành **toán tử truy vấn**. Như vậy, lỗi xác nhận kiểu có thể tạo đường cho **NoSQL operator injection**. Việc kiểm tra `typeof username === "string"` tại biên sẽ loại bỏ riêng nhánh tấn công này, nhưng vẫn cần kiểm tra cấu trúc truy vấn và quyền truy cập ở các bước tiếp theo.

Điểm then chốt: **dữ liệu đến từ client, API đối tác, hàng đợi sự kiện hoặc file nhập vào đều là input chưa được xác minh**. TypeScript, kiểu biến trong ứng dụng mobile, biểu mẫu chỉ nhận số hay JSON hiển thị trên tài liệu API đều không thay thế kiểm tra ở điểm backend nhận dữ liệu.

## 2. Kiểu, cấu trúc, giá trị và ngữ cảnh là các lớp kiểm tra khác nhau

| Lớp kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Type validation** | Đây có thật là kiểu dự kiến? | `quantity` phải là số nguyên, không phải chuỗi hay object |
| **Shape/schema validation** | Object có đúng trường, danh sách và kiểu phần tử? | `items` phải là array các object có `productId` và `quantity` |
| **Format validation** | Chuỗi có đúng biểu diễn được quy định? | `orderId` theo định dạng UUID; `date` theo ISO 8601 đã quy định |
| **Range/length validation** | Giá trị có nằm trong giới hạn? | `1 <= quantity <= 100`; `note` tối đa 500 ký tự |
| **Semantic/business validation** | Giá trị có hợp lệ trong nghiệp vụ hiện tại? | Sản phẩm đang bán, còn tồn kho, mã giảm giá chưa hết hạn |
| **Authentication/authorization** | Ai đang gọi và có quyền thực hiện? | User chỉ được xem đơn hàng của họ |
| **Sink-specific protection** | Dữ liệu có bị hiểu thành cú pháp/lệnh khi sử dụng? | Truy vấn tham số hóa; output encoding; gọi tiến trình không qua shell |

Một chuỗi `"SELECT ..."` hoàn toàn **đúng kiểu string**. Nó chỉ trở thành injection nếu được đặt vào ngữ cảnh cho phép diễn giải thành cú pháp SQL. Vì vậy, type validation là một lớp phòng vệ quan trọng, **không phải giải pháp chống mọi dạng injection**.

Tương tự, một định danh `"123"` có thể đúng kiểu và đúng định dạng nhưng vẫn tham chiếu đến dữ liệu của người khác. Type validation không chứng minh người gọi có quyền truy cập đối tượng đó.

## 3. Bắt đầu bằng hợp đồng kiểu ở từng đầu vào

### 3.1. JSON body giữ được các loại giá trị JSON

JSON phân biệt `string`, `number`, `boolean`, `null`, `array` và `object`. Khi parser JSON chuẩn tạo giá trị trong chương trình, server cần xác minh **đúng từng loại** và cấu trúc bên trong.

Một số chi tiết dễ gây nhầm:

- `null` khác với trường bị thiếu: `{"note":null}` và `{}` không tương đương nếu hợp đồng không cho phép `null`.
- `[]` là array; `{}` là object. Hai loại này không thể thay thế cho string hoặc boolean.
- JSON number không bảo đảm đó là **số nguyên an toàn** trong ngôn ngữ lập trình hay đủ chính xác để biểu diễn số tiền.
- Một object có thể có trường không khai báo, trường lồng sâu hoặc tên trường đặc biệt như `__proto__`; xử lý nó tùy tiện có thể tạo thêm rủi ro.
- Parser khác nhau có thể xử lý **khóa JSON trùng lặp** khác nhau. Nếu upstream và downstream không thống nhất, cần từ chối input mơ hồ ngay tại điểm phân tích hoặc dùng parser/chính sách nhất quán.

### 3.2. Query, path và phần lớn giá trị HTTP header bắt đầu như chuỗi

Ví dụ:

```http
GET /orders/42?page=2&active=false HTTP/1.1
Host: api.example.com
X-Limit: 20
```

Ở mức HTTP, `42`, `2`, `false` và `20` không tự động là số nguyên hay boolean. Framework có thể parse query khác nhau, ví dụ cho phép một khóa xuất hiện nhiều lần hoặc tạo array/object tùy cấu hình. Backend phải áp dụng quy tắc riêng cho từng trường:

1. Bắt buộc nhận đúng **một giá trị string** nếu hợp đồng quy định một giá trị.
2. Kiểm tra biểu diễn đầu vào trước khi chuyển kiểu, chẳng hạn chỉ chữ số thập phân nếu muốn số nguyên dương.
3. Chuyển kiểu bằng API rõ ràng, sau đó kiểm tra giới hạn và độ chính xác.
4. Xác định hành vi khi trường vắng mặt, rỗng hoặc được lặp nhiều lần.

Ví dụ JavaScript, lấy số trang từ query với điều kiện chấp nhận chuỗi thập phân dương:

```js
function parsePage(raw) {
  if (typeof raw !== "string" || !/^[1-9][0-9]{0,5}$/.test(raw)) {
    throw new Error("page phải là một số nguyên dương dạng thập phân");
  }

  const page = Number(raw);
  if (!Number.isSafeInteger(page) || page > 10000) {
    throw new Error("page vượt giới hạn");
  }
  return page;
}
```

Với hợp đồng này, `"2"` được phép ở **lớp query string** vì có quy trình parse được định nghĩa; còn `"2"` trong JSON body yêu cầu kiểu number phải bị từ chối nếu hợp đồng JSON nghiêm ngặt. Điều quan trọng là **định nghĩa quy tắc chuyển kiểu trước**, thay vì để runtime tự ép kiểu ngầm ở các phép so sánh hoặc điều kiện.

### 3.3. Form, multipart, CSV, XML, protobuf và hàng đợi thông điệp

Các định dạng khác cũng cần hợp đồng rõ ràng. Form truyền thống thường biểu diễn nhiều trường dưới dạng chuỗi; multipart có thể chứa tệp hoặc trường văn bản; CSV lưu dữ liệu dạng văn bản; XML có cấu trúc do parser đọc; protobuf cung cấp schema ở mức wire nhưng ứng dụng vẫn phải kiểm tra giá trị và quyền. Khi nhận sự kiện từ message broker hoặc kết quả API đối tác, đừng coi dữ liệu mặc nhiên đáng tin chỉ vì hệ thống gửi là nội bộ.

Đối với file và danh sách, phải kiểm tra **kiểu của từng phần tử, độ sâu lồng nhau, tổng số phần tử và kích thước** để tránh parser làm việc quá tải hoặc cấp phát tài nguyên vượt mức.

## 4. Các bẫy type validation thường gặp

### 4.1. Ép kiểu ngầm làm mất hợp đồng

```js
// KHÔNG NÊN dùng để kiểm tra input từ JSON:
if (req.body.isAdmin) {
  // "false" là một string không rỗng, nên biểu thức này là true.
}

const quantity = parseInt(req.body.quantity, 10);
// parseInt("12abc", 10) trả 12; input sai vẫn bị chấp nhận.
```

Nếu trường phải là boolean trong JSON, chỉ chấp nhận `true` hoặc `false`. Nếu trường phải là số nguyên, kiểm tra kiểu number và tính nguyên trước khi xử lý. Các phép chuyển `Boolean(value)`, `Number(value)`, `parseInt(value)` hoặc so sánh lỏng `==` có thể thay đổi ý nghĩa của input khi không được thiết kế như một hợp đồng rõ ràng.

```js
function isValidQuantity(value) {
  return Number.isSafeInteger(value) && value >= 1 && value <= 100;
}

function isValidGiftWrap(value) {
  return typeof value === "boolean";
}
```

Trong JavaScript, `typeof null === "object"` và `typeof [] === "object"`. Khi yêu cầu plain JSON object, cần tách riêng `null` và array:

```js
function isJsonRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
```

Hàm này phù hợp để kiểm tra object sinh ra từ JSON parser thông thường. Nó **không** nhằm xác nhận mọi object tùy ý do JavaScript tạo trong bộ nhớ, chẳng hạn `Date`, `Map` hay instance của class.

### 4.2. Số nguyên, độ chính xác và số tiền

Trong JavaScript, kiểu `number` sử dụng số thực dấu phẩy động IEEE 754. Một số nguyên quá lớn có thể bị làm tròn khi parse. Với ID số, offset, quantity hoặc số tiền:

- Dùng `Number.isSafeInteger` để kiểm tra các số nguyên thực sự biểu diễn an toàn trong JS; kiểm tra thêm min/max nghiệp vụ.
- Với định danh rất lớn, có thể giữ dưới dạng **chuỗi được kiểm tra định dạng** rồi dùng `BigInt` hoặc kiểu số nguyên phù hợp ở tầng ứng dụng/database, theo hợp đồng của hệ thống.
- Với tiền, thường dùng **đơn vị nhỏ nhất** dưới dạng số nguyên có giới hạn, hoặc kiểu decimal có độ chính xác xác định; không lấy `number` dấu phẩy động làm phép tính tài chính khi cần kết quả chính xác tuyệt đối.
- JSON chuẩn không có token `NaN` và `Infinity`, nhưng các giá trị đó vẫn có thể xuất hiện khi chuyển đổi hoặc tính toán trong runtime. Kiểm tra `Number.isFinite` nếu chấp nhận số thực.

Ví dụ, `amountCents: 1999` là number và là số nguyên an toàn, nhưng **chưa đủ** để backend tin số tiền đó: giá sản phẩm phải được lấy hoặc tính từ nguồn có thẩm quyền phía server.

### 4.3. Boolean, enum và dữ liệu tùy chọn

Các cách biểu diễn `"false"`, `0`, `"0"`, `""` và `null` không được tự coi là boolean `false`. Nếu một API query quy định `active=true|false`, hãy parse chính xác hai chuỗi đó. Nếu trường JSON có kiểu boolean, không cần parse chuỗi.

```js
function parseBooleanQuery(value) {
  if (value === "true") return true;
  if (value === "false") return false;
  throw new Error("Giá trị phải là true hoặc false");
}
```

Với các trường như `status`, `direction`, `sortBy` hay `reportType`, kiểu `string` vẫn quá rộng. Dùng một tập enum/allowlist do server định nghĩa:

```js
const directions = new Set(["asc", "desc"]);
if (typeof req.query.direction !== "string" ||
    !directions.has(req.query.direction)) {
  return res.status(400).json({ error: "direction không hợp lệ" });
}
```

Tùy chọn **không gửi trường** khác với gửi giá trị `null`. Hãy quyết định rõ trường nào có thể vắng mặt, trường nào có thể `null`, và giá trị mặc định. Điều này tránh việc client chuyển `null` thành tín hiệu xóa dữ liệu hoặc bỏ qua kiểm tra một cách ngoài ý muốn.

## 5. Ví dụ đầy đủ: kiểm tra kiểu trước khi tạo đơn hàng

Giả sử endpoint `POST /api/orders` nhận một JSON object chứa `productId`, `quantity`, `giftWrap` và `note`. Backend phải từ chối các trường không khai báo như `ownerId`, `priceCents` hay `isAdmin`, lấy danh tính từ phiên đã xác thực và lấy giá từ database.

Ví dụ với Express và PostgreSQL, rút gọn để tập trung vào validation:

```js
import express from "express";

const app = express();
app.use(express.json({ limit: "32kb" }));

function isJsonRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function validateCreateOrder(body) {
  if (!isJsonRecord(body)) {
    return { ok: false, field: "body" };
  }

  const allowedKeys = new Set(["productId", "quantity", "giftWrap", "note"]);
  if (Object.keys(body).some(key => !allowedKeys.has(key))) {
    return { ok: false, field: "body" };
  }

  if (
    typeof body.productId !== "string" ||
    !/^sku-[A-Za-z0-9]{1,24}$/.test(body.productId)
  ) {
    return { ok: false, field: "productId" };
  }

  if (
    !Number.isSafeInteger(body.quantity) ||
    body.quantity < 1 ||
    body.quantity > 100
  ) {
    return { ok: false, field: "quantity" };
  }

  const hasGiftWrap = Object.prototype.hasOwnProperty.call(body, "giftWrap");
  if (hasGiftWrap && typeof body.giftWrap !== "boolean") {
    return { ok: false, field: "giftWrap" };
  }

  const hasNote = Object.prototype.hasOwnProperty.call(body, "note");
  if (
    hasNote &&
    (typeof body.note !== "string" || [...body.note].length > 500)
  ) {
    return { ok: false, field: "note" };
  }

  return {
    ok: true,
    data: {
      productId: body.productId,
      quantity: body.quantity,
      giftWrap: hasGiftWrap ? body.giftWrap : false,
      note: hasNote ? body.note : ""
    }
  };
}

app.post("/api/orders", requireAuth, async (req, res, next) => {
  const parsed = validateCreateOrder(req.body);
  if (!parsed.ok) {
    return res.status(400).json({
      code: "INVALID_INPUT",
      field: parsed.field
    });
  }

  try {
    const { productId, quantity, giftWrap, note } = parsed.data;

    const found = await db.query(
      "SELECT id, price_cents FROM products " +
        "WHERE sku = $1 AND is_active = TRUE",
      [productId]
    );
    if (found.rowCount === 0) {
      return res.status(404).json({ code: "PRODUCT_NOT_FOUND" });
    }

    // Dùng req.auth.userId từ middleware xác thực, không lấy userId từ body.
    // Tầng nghiệp vụ tiếp tục kiểm tra tồn kho, tính tiền và tạo đơn
    // trong transaction phù hợp. Không dùng giá do client tự khai.
    const order = await orderService.create({
      userId: req.auth.userId,
      product: found.rows[0],
      quantity,
      giftWrap,
      note
    });
    return res.status(201).json({ id: order.id });
  } catch (error) {
    return next(error);
  }
});
```

`requireAuth`, `db` và `orderService` là các thành phần giả định của hệ thống, được lược bỏ phần triển khai để làm rõ điểm kiểm tra kiểu. Ứng dụng thực tế cũng cần middleware xử lý lỗi parser, kiểm soát loại nội dung được hỗ trợ, log an toàn, giới hạn tần suất và các quy tắc giao dịch.

Đoạn mã thể hiện bốn nguyên tắc:

1. **Từ chối sai kiểu trước khi xử lý:** `quantity: "2"`, `giftWrap: "false"` và `note: []` đều không đạt hợp đồng JSON.
2. **Từ chối trường ngoài schema:** tránh vô tình đưa `isAdmin` hoặc `priceCents` vào phép gán hàng loạt (*mass assignment*).
3. **Chuyển sang dữ liệu đã xác minh:** các tầng tiếp theo nhận object `parsed.data` được dựng từ trường hợp lệ; không cần dùng lại nguyên `req.body`.
4. **Bảo vệ tại sink và kiểm tra quyền:** `productId` được truyền qua placeholder SQL; danh tính đến từ phiên đã xác thực. Kiểm tra kiểu không thay thế parameterization hay authorization.

### Nếu dùng TypeScript, kiểu tĩnh có đủ không?

```ts
type CreateOrder = {
  productId: string;
  quantity: number;
  giftWrap?: boolean;
};

// Kiểu TypeScript mất đi ở runtime; request có thể chứa mọi giá trị JSON.
const claimed = req.body as CreateOrder;
```

Câu lệnh `as CreateOrder` chỉ hướng dẫn bộ kiểm tra kiểu khi biên dịch, **không thực hiện runtime validation**. Một lựa chọn thực tế là sử dụng thư viện xác thực schema phù hợp, hoặc một hàm kiểm tra như ví dụ trên, để chuyển dữ liệu từ `unknown` thành kiểu nội bộ đã được chứng minh. Khi dùng thư viện, cần biết thư viện đang ở chế độ **strict** hay tự ép chuỗi số/boolean, có từ chối trường dư và các object lồng nhau hay không.

## 6. Liên hệ trực tiếp với các dạng injection

### 6.1. NoSQL operator injection: kiểu object thay cho string

```js
// Không an toàn nếu req.body.username chưa được kiểm tra kiểu.
const user = await users.findOne({ username: req.body.username });
```

Một request như `{"username":{"$ne":null}}` có thể làm thay đổi cấu trúc điều kiện trong MongoDB nếu driver/query builder hiểu object ấy như toán tử. Kiểm tra `typeof username === "string"`, giới hạn độ dài và chỉ dựng điều kiện theo schema do backend quản lý sẽ chặn đường đi này. Không truyền trực tiếp `req.body` vào các phép tìm kiếm hoặc cập nhật, đặc biệt là các toán tử như `$where`, `$set` hay bộ lọc động.

```js
const username = req.body?.username;
if (typeof username !== "string" || username.length < 1 || username.length > 64) {
  return res.status(400).json({ code: "INVALID_USERNAME" });
}

const user = await users.findOne({ username });
```

Sau bước kiểm tra, backend vẫn phải áp dụng chính sách cho username và chỉ thực hiện các thao tác mà người gọi được quyền.

### 6.2. SQL injection: đúng kiểu vẫn có thể chứa cú pháp

```js
// Sai: search là string đúng kiểu nhưng vẫn bị nối thành SQL.
const sql = "SELECT id FROM products WHERE name LIKE '%" + search + "%'";
```

Chuỗi chứa dấu nháy hoặc toán tử vẫn là string hợp lệ. Truy vấn an toàn cần tách mã SQL khỏi dữ liệu:

```js
if (typeof search !== "string" || search.length > 100) {
  return res.status(400).json({ code: "INVALID_SEARCH" });
}

const result = await db.query(
  "SELECT id FROM products WHERE name ILIKE $1",
  [`%${search}%`]
);
```

Trong PostgreSQL, placeholder giữ chuỗi tìm kiếm là một giá trị SQL. Nếu nghiệp vụ muốn tìm **ký tự nguyên văn** khi người dùng nhập `%` hoặc `_`, còn cần escape wildcard cho cú pháp `LIKE` theo quy tắc đã chọn. Đó là khác biệt giữa chống SQL injection và kiểm soát ngữ nghĩa phép tìm kiếm.

### 6.3. OS command, LDAP/XPath và template injection

Kiểu `string` không bảo đảm an toàn khi chuỗi đi vào shell, filter LDAP, biểu thức XPath hoặc template engine. Ngoài kiểm tra kiểu, cần xác định **vị trí mà giá trị được sử dụng**:

- Với OS command, ưu tiên API thư viện; nếu phải gọi tiến trình, dùng executable cố định, danh sách đối số rõ ràng, `shell: false`, allowlist cho option hoặc subcommand. Đừng coi việc truyền array đối số là đủ nếu dữ liệu có thể bị chương trình đích hiểu như flag hoặc đường dẫn nguy hiểm.
- Với LDAP/XPath, dùng API dựng filter/biểu thức hoặc escape theo đúng ngữ pháp và ngữ cảnh; không nối chuỗi đầu vào thành biểu thức.
- Với template, ánh xạ tên template vào danh sách cố định; render dữ liệu dưới dạng biến với autoescape thích hợp. Không coi chuỗi template do client nhập là mã template được phép thực thi.
- Với HTML/JavaScript, mã hóa đầu ra theo ngữ cảnh hoặc dùng DOM API như `textContent` để hiển thị văn bản. Đúng kiểu string không ngăn XSS.
- Với LLM, văn bản đúng kiểu string vẫn có thể chứa **prompt injection**. Đánh dấu nguồn không tin cậy, tách nội dung dữ liệu khỏi chỉ dẫn có đặc quyền và giới hạn quyền các công cụ AI.

Type validation giúp loại các *hình dạng dữ liệu bất ngờ* trước khi đến những sink này; biện pháp đặc thù theo ngữ cảnh mới ngăn dữ liệu bị diễn giải thành cú pháp thực thi.

## 7. Kiểu dữ liệu lồng nhau và nguyên tắc không đưa raw object vào nghiệp vụ

Giả sử một API tìm kiếm chấp nhận:

```json
{
  "filters": {
    "category": "books",
    "minPriceCents": 1000
  },
  "sortBy": "price",
  "tags": ["security", "backend"]
}
```

Không chỉ kiểm tra `filters` có kiểu object và `tags` có kiểu array. Cần kiểm tra **từng trường và từng phần tử**, ví dụ `filters.category` là string, `filters.minPriceCents` là số nguyên an toàn không âm, `tags` là array tối đa 10 string, mỗi string dài tối đa 32 ký tự. Cần quyết định có chấp nhận trường thừa hay không và giới hạn độ sâu JSON.

Nếu server ghép `sortBy` vào câu SQL, chỉ cho phép tên khóa nghiệp vụ như `price`, `newest`, rồi ánh xạ sang biểu thức cố định:

```js
const sortSql = Object.freeze({
  price: "price_cents ASC",
  newest: "created_at DESC"
});

if (
  typeof req.body.sortBy !== "string" ||
  !Object.prototype.hasOwnProperty.call(sortSql, req.body.sortBy)
) {
  return res.status(400).json({ code: "INVALID_SORT" });
}

// Chỉ ghép một trong các biểu thức hằng được định nghĩa tại server.
const orderBy = sortSql[req.body.sortBy];
```

Cách này bảo vệ trường hợp **tên cột hoặc cú pháp điều khiển** không thể dùng placeholder như một giá trị. Với đối tượng động, đừng mở rộng `req.body` trực tiếp vào object cập nhật database hoặc object cấu hình. Hãy dựng object mới chỉ gồm những trường đã kiểm tra.

## 8. Dữ liệu vắng mặt, null, mặc định và cập nhật từng phần

Một lỗi phổ biến trong endpoint PATCH là trộn lẫn ba trạng thái: **không gửi trường**, **gửi `null`**, và **gửi giá trị cụ thể**. Ví dụ:

| JSON PATCH | Diễn giải có thể có | Chính sách cần công bố |
| --- | --- | --- |
| `{}` | Không thay đổi trường nào | Cho phép hoặc từ chối patch rỗng |
| `{"nickname":null}` | Xóa nickname | Chỉ cho phép nếu trường có thể null và người gọi có quyền |
| `{"nickname":""}` | Đặt nickname thành chuỗi rỗng | Kiểm tra có hợp lệ hay không |
| `{"newsletter":false}` | Tắt lựa chọn | Phải giữ được boolean false, không nhầm với “không gửi” |
| `{"newsletter":"false"}` | Sai kiểu trong JSON | Từ chối thay vì ép kiểu tùy tiện |

Trong JavaScript, dùng `Object.prototype.hasOwnProperty.call(body, "field")` để phân biệt có trường hay không. Không dùng `if (body.newsletter)` để quyết định có cập nhật boolean, vì `false` là giá trị hợp lệ nhưng nhánh đó sẽ bị bỏ qua.

Cần đặc biệt thận trọng với **mass assignment**: ngay cả khi `isAdmin` có kiểu boolean hợp lệ, nó cũng không phải trường người dùng thông thường được phép sửa. Hợp đồng schema và phân quyền ở mức trường phải quy định rõ những thuộc tính được cập nhật.

## 9. Thứ tự kiểm tra trong một API

```mermaid
flowchart TD
    A["Request từ nguồn không tin cậy"] --> B["Giới hạn kích thước và chọn parser"]
    B --> C["Parse và xác nhận loại dữ liệu gốc"]
    C --> D["Schema: trường, kiểu, array/object lồng nhau"]
    D --> E["Định dạng, giới hạn, chuẩn hóa theo hợp đồng"]
    E --> F["Xác thực, phân quyền và ràng buộc nghiệp vụ"]
    F --> G["Sử dụng API an toàn theo ngữ cảnh"]
    G --> H["Mã hóa đầu ra, phản hồi và log an toàn"]
```

Đây là luồng khái niệm. Trong hệ thống thực tế, xác thực thường chạy sớm, trước hoặc cùng bước validation, để giới hạn tài nguyên và chính sách API. Các thành phần cần thống nhất về loại đầu vào, thứ tự parse và cách báo lỗi. Tránh tình huống proxy, middleware và service tự diễn giải một trường theo ba kiểu khác nhau.

Khi kiểm tra thất bại:

- Trả mã `400 Bad Request` cho input sai cấu trúc/kiểu; một số API dùng `422 Unprocessable Content` cho dữ liệu đúng cú pháp nhưng sai ràng buộc. Chọn một hợp đồng nhất quán.
- Thông báo tên trường và điều kiện hợp lệ ở mức vừa đủ, tránh phản chiếu payload thô hoặc lộ stack trace, SQL, schema database nội bộ.
- Giới hạn body, số lượng phần tử, độ sâu object, độ dài string và tần suất request ngay cả trước khi business logic xử lý.
- Log có cấu trúc, che thông tin nhạy cảm như token, cookie, mật khẩu; chỉ lưu những thông tin phục vụ phân tích lỗi và bảo mật.
- Với API thay đổi schema, quản lý phiên bản và kiểm thử tương thích; việc tự “dễ dãi” ép kiểu có thể che giấu lỗi của client và làm tăng bề mặt tấn công.

## 10. Bộ kiểm thử type validation

Cần kiểm thử **trực tiếp qua API** bằng client HTTP hoặc test runner, vì giao diện mobile/web có thể chặn sai kiểu trước khi gửi. Test phải kiểm tra cả kết quả trả về lẫn tác động trong database.

| Trường hợp | Payload minh họa | Kết quả mong đợi |
| --- | --- | --- |
| Số nguyên hợp lệ | `{"quantity":2}` | Được tiếp tục kiểm tra nghiệp vụ |
| Chuỗi thay số | `{"quantity":"2"}` | Từ chối nếu JSON schema yêu cầu number |
| Số thực thay số nguyên | `{"quantity":2.5}` | Từ chối |
| Boolean dạng chuỗi | `{"giftWrap":"false"}` | Từ chối; không được hiểu là `true` |
| Boolean hợp lệ | `{"giftWrap":false}` | Chấp nhận giá trị `false` |
| Null thay string | `{"productId":null}` | Từ chối nếu trường không nullable |
| Object thay string | `{"username":{"$ne":null}}` | Từ chối trước khi truy vấn NoSQL |
| Array thay object | `[{"productId":"sku-42"}]` | Từ chối nếu root cần object |
| Trường thừa | `{"isAdmin":true}` | Từ chối hoặc bỏ qua theo schema chặt; không đổi quyền |
| Thiếu trường bắt buộc | `{"quantity":2}` | Từ chối nếu `productId` bắt buộc |
| Số quá lớn | `{"quantity":999999999999999999999}` | Từ chối vì vượt giới hạn/độ chính xác |
| Query lặp | `?page=2&page=3` | Theo hợp đồng: từ chối nếu chỉ cho một giá trị |
| Danh sách sai phần tử | `{"tags":["safe",12]}` | Từ chối cả danh sách |
| Nested object quá sâu | Object lồng nhiều cấp | Bị giới hạn trước khi tốn tài nguyên quá mức |
| Chuỗi hợp lệ nhưng chứa SQL | `{"search":"a' OR '1'='1"}` | Vẫn được truyền bằng parameterization, không sửa cú pháp SQL |
| ID đúng kiểu nhưng khác chủ sở hữu | `{"orderId":"ord-99"}` | Phân quyền chặn nếu không thuộc người gọi |

Ví dụ hai câu lệnh thử nghiệm với endpoint giả định:

```bash
# Request đúng kiểu JSON.
curl -i "https://api.example.test/api/orders" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <test-token>" \
  --data '{"productId":"sku-42","quantity":2,"giftWrap":false}'

# Sai kiểu: quantity là string. API phải từ chối theo hợp đồng.
curl -i "https://api.example.test/api/orders" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <test-token>" \
  --data '{"productId":"sku-42","quantity":"2","giftWrap":false}'
```

Để kiểm thử sâu hơn, dùng property-based testing hoặc fuzzing sinh biến thể `null`, array, object, string quá dài, số ở biên, khóa trùng, giá trị lồng nhau và thứ tự trường khác nhau. Mục tiêu là tìm **khác biệt giữa hợp đồng và cách parser/runtime thực sự xử lý**, đồng thời khẳng định lỗi bị chặn trước khi chạm vào sink nhạy cảm.

## 11. Bài tập tình huống: lọc và xuất hóa đơn

Một endpoint nhận:

```json
{
  "customerId": 123,
  "period": "2026-11",
  "includeArchived": "false",
  "sortBy": "created_at",
  "limit": "50",
  "filter": {"$ne": null}
}
```

Hợp đồng yêu cầu `customerId` là string định danh, `period` là chuỗi tháng có định dạng `YYYY-MM`, `includeArchived` là boolean, `sortBy` là enum `newest|oldest`, `limit` là số nguyên từ 1 đến 100, và **không có** trường `filter`. Backend hiện nối `sortBy` vào `ORDER BY`, truyền `filter` vào truy vấn NoSQL và dùng `customerId` từ body làm chủ sở hữu dữ liệu.

Hãy chỉ ra ít nhất sáu vấn đề và đề xuất trình tự sửa.

**Gợi ý đáp án:**

1. `customerId: 123` sai kiểu string, nhưng ngay cả `"123"` cũng không thể tự cấp quyền xem hóa đơn. Lấy customer có thẩm quyền từ phiên xác thực hoặc xác minh người gọi được phép xem ID được chọn.
2. `includeArchived: "false"` sai kiểu boolean; ép kiểu theo truthiness có thể khiến dữ liệu lưu trữ bị bật ngoài ý muốn.
3. `limit: "50"` sai kiểu number theo hợp đồng JSON; số hợp lệ phải là số nguyên an toàn và nằm trong giới hạn.
4. `sortBy: "created_at"` không thuộc enum nghiệp vụ. Chỉ ánh xạ `newest`/`oldest` sang biểu thức `ORDER BY` cố định tại server.
5. `filter` là trường ngoài schema và chứa cấu trúc có thể bị hiểu là toán tử NoSQL; phải từ chối, không truyền raw object sang query builder.
6. `period` tuy là string đúng kiểu vẫn cần kiểm tra định dạng và lịch thực tế (tháng 01–12); nếu đem dùng trong SQL thì vẫn phải tham số hóa.
7. Backend cần giới hạn kích thước request, xác thực, phân quyền theo hóa đơn, dựng object dữ liệu mới từ các trường đạt schema và dùng cơ chế an toàn ở từng sink.

## Ghi nhớ

**Type validation là bước đưa dữ liệu từ trạng thái “chưa biết có đúng kiểu không” sang một hợp đồng kiểu rõ ràng tại ranh giới tin cậy.** Nó giảm rủi ro object/array hoặc chuỗi bị hiểu sai, hạn chế ép kiểu mơ hồ và ngăn một số con đường injection như toán tử NoSQL lẩn vào trường string. Tuy nhiên, **đúng kiểu không đồng nghĩa an toàn để thực thi**: dữ liệu vẫn phải được kiểm tra theo định dạng, phạm vi, quyền và nghiệp vụ, rồi đi qua parameterization, output encoding hoặc API an toàn phù hợp với nơi được sử dụng.
