# NoSQL injection là gì? Khi dữ liệu không tin cậy trở thành cấu trúc truy vấn

> **Chương:** NoSQL injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Trọng tâm:** Bản chất, điều kiện phát sinh, tác động, ví dụ và cách phòng vệ NoSQL injection trong ứng dụng dùng cơ sở dữ liệu tài liệu, key-value, tìm kiếm và các ngôn ngữ truy vấn phi SQL.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **NoSQL injection** và phân biệt nó với SQL injection: không cần chuỗi đầu vào có cú pháp SQL mới có injection.
2. Nhận diện chỗ dữ liệu người dùng có thể bị diễn giải thành **toán tử**, **đối tượng filter**, **biểu thức**, **script** hoặc **pipeline** của hệ quản trị dữ liệu.
3. Phân tích rủi ro từ JSON object thay vì string, toán tử MongoDB, truy vấn động, update không kiểm soát và dữ liệu đã lưu trước đó.
4. Thiết kế schema validation và query builder để chỉ giá trị được phép thay đổi, trong khi cấu trúc truy vấn do server quản lý.
5. Kết hợp phòng chống injection với xác thực, phân quyền theo bản ghi/tenant, giới hạn tài nguyên, xử lý lỗi và logging.
6. Kiểm thử các trường hợp sai kiểu, toán tử lạ, ký tự đặc biệt, bộ lọc lồng nhau và quyền truy cập chéo tài khoản.

## 1. Khái niệm NoSQL injection

**NoSQL injection** là nhóm lỗ hổng xảy ra khi đầu vào không tin cậy được đưa vào một truy vấn hoặc thao tác cơ sở dữ liệu NoSQL theo cách làm **thay đổi cấu trúc, toán tử hoặc ý nghĩa thực thi mà ứng dụng không cho phép**.

Trong SQL injection, người học thường thấy tình huống nối một chuỗi đầu vào vào câu SQL. Với NoSQL, điểm nguy hiểm có thể xuất hiện ngay cả khi không có một dấu nháy đơn nào: một **JSON object** có field bắt đầu bằng ký tự điều khiển của query language có thể được hệ quản trị hiểu là điều kiện truy vấn thay vì một giá trị thông thường.

Ví dụ với một document database sử dụng query object kiểu MongoDB:

```js
// Ý định nghiệp vụ: tìm tài khoản có email đúng bằng một chuỗi.
const account = await accounts.findOne({
  email: input.email
});
```

Câu lệnh chỉ đúng với giả định `input.email` là **string**. Nếu client được phép gửi object thay cho string, đối số tại `email` có thể trở thành **một điều kiện truy vấn** được driver/database diễn giải.

Một chuỗi email như `"mai@example.test"` là một giá trị; một object như `{"$ne": null}` trong cú pháp truy vấn MongoDB lại có nghĩa là điều kiện **khác null**. Nếu ứng dụng không phân biệt hai kiểu này, nó đã trao quyền chọn toán tử cho người gửi.

**Điểm mấu chốt:** NoSQL injection là vấn đề **ranh giới giữa dữ liệu và ngôn ngữ truy vấn**, không phải chỉ là vấn đề ký tự đặc biệt trong string.

### Không phải mọi hệ NoSQL đều có cùng cú pháp

“NoSQL” không phải tên một ngôn ngữ truy vấn thống nhất. Các hệ quản trị có những mô hình khác nhau:

| Nhóm công nghệ | Cách truy vấn thường gặp | Điểm cần bảo vệ |
|---|---|---|
| Document database, ví dụ MongoDB | JSON/BSON filter, aggregation pipeline, update document | Toán tử `$...`, hình dạng object, stage, update operator, script. |
| Search engine như Elasticsearch/OpenSearch | JSON Query DSL, filter, script, query string | Phạm vi DSL client được phép cấu hình; script và query-string syntax. |
| Graph database như Neo4j | Cypher và tham số truy vấn | Không nối giá trị vào Cypher text; ràng buộc identifier/label/type động. |
| Key-value hoặc cache như Redis | Các lệnh và argument riêng, đôi khi kèm Lua script | Không để client chọn lệnh/script/tên key hoặc phạm vi truy cập tùy ý. |
| Wide-column database | API/truy vấn riêng, ví dụ CQL ở một số hệ | Chọn API bind và chính sách phù hợp; CQL không phải cú pháp MongoDB. |

Bài học dùng **MongoDB** làm ví dụ chủ đạo vì query object dễ minh họa lỗi cấu trúc. Không được suy ra rằng `$ne` hay `$where` tồn tại trong mọi sản phẩm NoSQL; cơ chế phòng vệ phải dựa trên **ngôn ngữ/API thực tế**.

## 2. NoSQL injection khác SQL injection ở đâu?

Cả hai đều vi phạm cùng một nguyên tắc: **input bên ngoài không được tự quyết định cú pháp truy vấn**. Sự khác nhau nằm ở cách ứng dụng xây query và cách database hiểu dữ liệu.

| Khía cạnh | SQL injection | NoSQL injection |
|---|---|---|
| Dạng truy vấn phổ biến | Chuỗi SQL hoặc query builder | JSON/BSON object, Query DSL, biểu thức hoặc chuỗi ngôn ngữ truy vấn. |
| Nguồn cấu trúc nguy hiểm | String bị nối vào SQL text | Object/operator, stage, script, trường/điều kiện động hoặc query text. |
| Ví dụ ranh giới sai | `"WHERE name = '" + input + "'"` | `findOne(req.body)` hoặc `findOne({email: req.body.email})` không kiểm tra kiểu. |
| Phòng vệ chính | Prepared statements, bind giá trị, allowlist identifier | Schema kiểu chặt; dựng query cố định, bind/parameter khi API hỗ trợ, allowlist operator/field. |
| Rủi ro ngoài injection | Quyền truy cập sai, query nặng | Tương tự; thêm tình huống toán tử/aggregation/update bị điều khiển. |

Trong MongoDB, việc dùng driver để gửi **BSON string** bình thường giúp giữ chuỗi đó là dữ liệu; một dấu nháy trong email không tự biến thành điều kiện truy vấn. Điểm sai thường là **truyền cả một object do client quyết định cấu trúc** vào API database, hoặc nối input thành chuỗi script/query language rồi cho database thực thi.

## 3. Luồng dữ liệu gây NoSQL injection

Một API nhận dữ liệu JSON có thể đi qua các bước:

```mermaid
flowchart TD
    A["Browser / đối tác / file / queue"] --> B["HTTP body hoặc query parser"]
    B --> C{"Kiểm tra đúng kiểu và schema?"}
    C -->|Không| D["Object/array/operator tùy ý"]
    D --> E["Đưa trực tiếp vào find, update, aggregate"]
    E --> F["Cấu trúc query bị client ảnh hưởng"]
    C -->|Có| G["String/number/enum theo hợp đồng"]
    G --> H["Server tự dựng filter/stage cố định"]
    H --> I["Database chỉ nhận giá trị được phép"]
    I --> J["Kiểm tra quyền và giới hạn tài nguyên"]
```

Các nguồn **không tin cậy** không chỉ là `req.body`. Dữ liệu từ query string, form, file JSON, webhook, queue, log, database đã lưu hoặc dịch vụ bên thứ ba đều có thể ảnh hưởng đến truy vấn.

Ví dụ query parser hỗ trợ cú pháp bracket có thể biến một tham số HTTP tưởng như dạng string thành **object lồng nhau**, tùy framework và cấu hình. Vì vậy kiểm tra ở frontend hoặc giả định “query parameter luôn là string” không đủ. Hãy kiểm tra giá trị thực nhận tại server và **định nghĩa cách xử lý key lặp, field lạ, array và object**.

### Ranh giới tin cậy phải xuyên suốt

1. **Parse giao thức có chủ đích:** xác định JSON, form hay query string được hỗ trợ; không decode lặp ngoài hợp đồng.
2. **Validate runtime:** field nào là string, enum, số, mảng ID, object có schema cụ thể?
3. **Dựng query phía server:** tên collection, field, operator, stage và sort được chọn từ mã ứng dụng.
4. **Kiểm tra quyền:** user/tenant/owner đến từ danh tính được xác minh, không phải field tự khai.
5. **Giới hạn chi phí query:** số dòng, độ sâu, số điều kiện, thời gian, kích thước response.
6. **Kiểm soát output:** kết quả đọc từ NoSQL vẫn phải escape/encode đúng ngữ cảnh HTML, template hay API khác.

NoSQL injection thường liên quan **bước 3**, nhưng thiếu một trong các bước còn lại cũng có thể tạo tác động bảo mật nghiêm trọng.

## 4. Ví dụ cơ bản: operator injection trong MongoDB

### 4.1. Điều ứng dụng mong muốn

Giả sử API tìm tài khoản theo email:

```json
{"email":"mai@example.test"}
```

Code dưới đây có vấn đề khi `email` không được kiểm tra kiểu:

```js
// KHÔNG AN TOÀN nếu req.body.email có thể là object.
const account = await accounts.findOne({
  email: req.body.email
});
```

### 4.2. Khi dữ liệu mang cấu trúc của bộ truy vấn

Một đối tượng chứa toán tử MongoDB có ý nghĩa khác với string email:

```json
{"email":{"$ne":null}}
```

Trong MongoDB Query Language, `$ne` là toán tử “not equal”. Khi một object như vậy đi vào vị trí điều kiện `email`, nó có thể khiến database chọn các tài liệu thỏa điều kiện **email khác null**, thay vì một email chính xác. Với `findOne`, kết quả còn phụ thuộc dữ liệu và thứ tự truy cập; không nên giả định nó luôn trả một tài khoản cụ thể.

Đây là một ví dụ minh họa rủi ro **operator injection**, không phải một cơ chế bảo đảm hoạt động trên mọi hệ NoSQL. Điều kiện xảy ra là backend **đã chấp nhận object** do client gửi ở vị trí đáng lẽ chỉ được chứa string.

### 4.3. Cách sửa: schema kiểm tra kiểu chặt

```ts
import { z } from "zod";

const lookupSchema = z.object({
  email: z.string().trim().email().max(254)
}).strict();

async function findAccount(rawBody: unknown) {
  const { email } = lookupSchema.parse(rawBody);

  return accounts.findOne({
    email: email
  });
}
```

Khi `email` chỉ có thể là string, một object chứa `$ne` bị **từ chối tại boundary**. Cấu trúc filter `{ email: ... }` do ứng dụng kiểm soát.

Chú ý: tính hợp lệ của cú pháp email không chứng minh email đã thuộc sở hữu người dùng. API còn phải có authorization và giới hạn loại thông tin được trả về. Nếu email được lưu dạng canonical để tìm kiếm, cả khâu đăng ký lẫn tra cứu phải dùng **cùng chính sách canonicalization**.

## 5. Truyền nguyên request body vào query: anti-pattern phổ biến

Một lỗi rất dễ gặp:

```js
// KHÔNG AN TOÀN: cho phép caller chọn toàn bộ filter.
const user = await users.findOne(req.body);
```

Với thiết kế này, người gửi không chỉ cung cấp một **giá trị**, mà có thể quyết định **trường tìm kiếm, object lồng nhau và toán tử** của query. Một payload hợp lệ về JSON chưa chắc hợp lệ về nghiệp vụ.

Các biến thể cần review:

```js
// Chuyển trực tiếp cấu trúc do client tạo thành query.
await orders.find(req.body.filter).toArray();

// Cho client điều khiển cả update document.
await users.updateOne(
  { _id: targetId },
  req.body.update
);

// Nhận nguyên aggregation pipeline từ request.
await reports.aggregate(req.body.pipeline).toArray();
```

Những ví dụ trên **không mặc nhiên luôn bị khai thác**, nhưng chúng để lộ bề mặt điều khiển query rất lớn. Tính an toàn phụ thuộc vào việc ứng dụng đã kiểm soát chính xác cấu trúc, toán tử, quyền và tài nguyên hay chưa. Một endpoint phân tích dữ liệu chuyên biệt có thể cho phép một tập filter có cấu trúc, nhưng cần **schema/allowlist theo từng node**, không chấp nhận một query DSL bất kỳ.

### Cách thay thế

API nên nhận **ý định nghiệp vụ**, ví dụ:

```json
{
  "status": "open",
  "minTotalCents": 100000,
  "sort": "newest",
  "pageSize": 20
}
```

Backend validate `status` là enum, `minTotalCents` là số nguyên trong khoảng, `sort` là lựa chọn có sẵn và `pageSize` bị giới hạn. Sau đó backend tự xây query:

```js
const filter = {
  tenantId: auth.tenantId,
  status: "open",
  totalCents: { $gte: 100000 }
};

const cursor = orders.find(filter)
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

Ở ví dụ này `$gte` là toán tử **cố định trong code server**, không phải toán tử từ client. Giá trị `100000` chỉ là minh họa, sẽ được thay bằng số đã validate. Việc có toán tử `$gte` trong query **không đồng nghĩa** NoSQL injection; nguy cơ là người gửi được phép chọn toán tử hoặc cấu trúc ngoài chính sách.

## 6. Những dạng NoSQL injection và lỗi liên quan

### 6.1. Operator injection

MongoDB dùng các toán tử như `$eq`, `$ne`, `$gt`, `$in`, `$or`, `$regex`. Chúng có ý nghĩa cú pháp trong một vị trí query cụ thể.

Nếu input vốn cần là string/number nhưng thực tế lại là object chứa operator, ứng dụng có thể thực hiện một điều kiện khác với dự kiến.

**Phòng vệ:** kiểm tra kiểu dữ liệu thật, không chấp nhận object tùy ý ở field scalar; dựng toán tử được phép tại server; kiểm tra enum và miền giá trị.

### 6.2. Query-structure injection

Một số API cho phép client gửi `filter`, `sort`, `projection` hoặc aggregation stage như một JSON object. Khi đưa thẳng cấu trúc này vào driver, người gửi có thể thay đổi điều kiện lọc, cột hiển thị hoặc cách tính toán.

**Phòng vệ:** không cung cấp một giao diện “truy vấn database tổng quát” nếu sản phẩm chỉ cần lọc nghiệp vụ; dùng một **DSL giới hạn** do ứng dụng định nghĩa, có kiểm tra schema đệ quy, allowlist field/operator và giới hạn độ sâu.

### 6.3. Injection vào biểu thức/script

Một số công nghệ dữ liệu hỗ trợ thực thi **biểu thức hoặc script** (chẳng hạn một số cơ chế JavaScript phía server, script tìm kiếm hoặc query text của engine). Nếu ứng dụng nối chuỗi người dùng vào source code/script, vấn đề trở lại giống một **code injection**.

Đối với MongoDB, những tính năng JavaScript server-side kiểu `$where` cần được tránh trong code ứng dụng mới khi không có yêu cầu thiết yếu. Hành vi và mức hỗ trợ phụ thuộc phiên bản/config; không coi `$where` là một API lọc dữ liệu thông thường an toàn để ghép input.

**Phòng vệ:** sử dụng toán tử truy vấn và API chuẩn, không tạo source script từ input, loại bỏ khả năng chạy mã trong database nếu không cần và kiểm soát quyền tài khoản DB.

### 6.4. Update-operator injection và mass assignment

Ở MongoDB, thao tác update có các toán tử như `$set`, `$inc`, `$unset`. Nếu client được gửi nguyên update document, họ có thể đề xuất thay đổi field không nằm trong hợp đồng.

```js
// KHÔNG AN TOÀN: cho client kiểm soát update operators.
await accounts.updateOne(
  { _id: accountId },
  req.body
);
```

Đây vừa có thể là **NoSQL query/update injection**, vừa là **mass assignment/authorization bug**: ví dụ thay role, tenant hoặc trạng thái khóa của tài khoản mà người dùng không có quyền.

**Phòng vệ:** tạo object update từ những field cụ thể đã validate, không dùng `...req.body`/spread tùy ý vào `$set`; xác minh quyền với tài nguyên cần cập nhật.

### 6.5. Regex và truy vấn tốn tài nguyên

Một query an toàn về cấu trúc vẫn có thể tốn tài nguyên nếu cho client cung cấp pattern regex phức tạp, danh sách `$in` rất dài, nhiều nhánh `$or` hoặc sort trên trường không có index.

Đây không nhất thiết là injection theo nghĩa thay đổi query syntax, nhưng là phần quan trọng của **phòng thủ đầu vào và DoS**.

**Phòng vệ:** tránh cho phép regex tùy ý khi chức năng chỉ cần tìm chuỗi literal; giới hạn độ dài, số lượng toán tử/điều kiện, số bản ghi, timeout và index phù hợp. Nếu yêu cầu full-text search, dùng API tìm kiếm được thiết kế riêng và giới hạn quyền.

### 6.6. Injection trong Graph query và Search DSL

NoSQL injection không chỉ là MongoDB:

- **Cypher/graph:** nối string vào câu truy vấn có thể làm thay đổi biểu thức. Bind giá trị qua parameter API; label, relationship type hoặc identifier động phải có allowlist/cú pháp an toàn theo driver.
- **Elasticsearch/OpenSearch:** nhận nguyên Query DSL từ client có thể cho phép truy vấn những field, script, sort/aggregation vượt phạm vi cần thiết. Dựng DSL từ lựa chọn nghiệp vụ và giới hạn chi phí. Với `query_string`, các ký tự có ý nghĩa trong ngôn ngữ tìm kiếm khác với một giá trị string literal.
- **Redis/Lua:** không ghép input thành Lua script hay cho client chọn lệnh quản trị; dùng command API, giới hạn key namespace và quyền.

Không thể dùng một bộ lọc chung kiểu “xóa ký tự `$`” cho tất cả. Mỗi API có cú pháp riêng, nên phải **chọn phòng vệ theo sink**.

## 7. Ví dụ xác thực: không để filter quyết định đăng nhập

Một hệ thống đăng nhập cần chứng minh hai điều độc lập: tài khoản tồn tại và người gọi biết bí mật xác thực hợp lệ.

Một anti-pattern của hệ thống cũ là truyền trực tiếp tên đăng nhập và mật khẩu từ request vào bộ lọc database:

```js
// Ví dụ thiết kế cũ sai: vừa tin kiểu input vừa gợi ý
// tìm mật khẩu bằng truy vấn, không phù hợp với lưu password hash.
const user = await users.findOne({
  username: req.body.username,
  password: req.body.password
});
```

Ngoài operator injection khi một trong hai field là object, mẫu này thường dẫn tới thiết kế lưu mật khẩu có thể truy vấn trực tiếp, trái với thực hành lưu **password hash**.

### Thiết kế đúng hơn

1. Validate `username/email` và `password` là **string**, có giới hạn.
2. Tìm tài khoản bằng trường định danh đã validate; query structure do server kiểm soát.
3. Đọc `passwordHash` của tài khoản được tìm, sau đó kiểm tra mật khẩu bằng thuật toán hash mật khẩu phù hợp (chẳng hạn Argon2id hoặc bcrypt được cấu hình đúng), **không so mật khẩu thuần như query value**.
4. Kiểm tra trạng thái tài khoản, MFA (nếu có), rate limit/chống đoán mật khẩu và chính sách đăng nhập.
5. Không để phản hồi phân biệt quá chi tiết “email có tồn tại hay không” ngoài chính sách của sản phẩm.

```ts
import { z } from "zod";

const loginSchema = z.object({
  email: z.string().email().max(254),
  password: z.string().min(1).max(1024)
}).strict();

async function checkCredentials(rawBody: unknown) {
  const { email, password } = loginSchema.parse(rawBody);

  const user = await users.findOne(
    { email, isActive: true },
    { projection: { email: 1, passwordHash: 1, isActive: 1 } }
  );

  // verifyPasswordHash là hàm của thư viện hash mật khẩu
  // được cấu hình và kiểm thử trong ứng dụng thực tế.
  const valid = user
    ? await verifyPasswordHash(user.passwordHash, password)
    : false;

  if (!valid) {
    throw new Error("Invalid credentials");
  }

  return user;
}
```

Đây là phần lõi minh họa, **chưa** bao gồm phát session, MFA, timing defenses, rate limit hoặc xử lý lỗi HTTP. Không trả `passwordHash` ra API response. Trong ứng dụng thực, nên áp dụng biện pháp chống phân biệt thời gian hợp lý đối với tài khoản không tồn tại, lưu unique index cho khóa email theo chính sách canonicalization và kiểm tra quyền mỗi hành động sau đăng nhập.

## 8. Ví dụ API tìm kiếm MongoDB an toàn với TypeScript và Zod

Giả sử ứng dụng cho phép tìm tài khoản thuộc tenant đã xác minh. Người dùng có thể lọc theo `email`, `role` và `pageSize`; không được cung cấp raw MongoDB filter.

### 8.1. Hợp đồng dữ liệu

```ts
import { z } from "zod";
import type { Collection, Filter } from "mongodb";
import { ObjectId } from "mongodb";

const listSchema = z.object({
  email: z.string().trim().email().max(254).optional(),
  role: z.enum(["viewer", "editor"]).optional(),
  pageSize: z.number().int().min(1).max(50).default(20)
}).strict();

type Account = {
  _id: ObjectId;
  tenantId: string;
  email: string;
  role: "viewer" | "editor" | "admin";
  isActive: boolean;
  createdAt: Date;
};

type VerifiedAuth = {
  tenantId: string;
  canReadRoles: boolean;
};
```

Schema nhận **đúng những field được hỗ trợ**. Giá trị `email` bắt buộc là string; `role` là enum; `pageSize` là số nguyên có giới hạn. Nếu request nhận từ query string, cần parse chuỗi thành số theo quy tắc rõ ràng trước khi dùng schema dạng number; không ép kiểu ngầm.

### 8.2. Server dựng filter và projection cố định

```ts
async function listAccounts(
  rawBody: unknown,
  auth: VerifiedAuth,
  accounts: Collection<Account>
) {
  const input = listSchema.parse(rawBody);

  if (input.role !== undefined && !auth.canReadRoles) {
    throw new Error("Forbidden");
  }

  // tenantId không được nhận từ client.
  const filter: Filter<Account> = {
    tenantId: auth.tenantId,
    isActive: true
  };

  if (input.email !== undefined) {
    filter.email = input.email;
  }

  if (input.role !== undefined) {
    filter.role = input.role;
  }

  const cursor = accounts
    .find(filter, {
      projection: {
        _id: 1,
        email: 1,
        role: 1,
        createdAt: 1
      }
    })
    .sort({ createdAt: -1, _id: -1 })
    .limit(input.pageSize);

  return cursor.toArray();
}
```

Điểm an toàn:

- Mọi field trong `filter`, `projection` và `sort` đều do **code server quyết định**.
- `input.email` và `input.role` chỉ đi vào vị trí **giá trị scalar đã được validate**.
- `auth.tenantId` đến từ danh tính/session đã xác minh và phải tương ứng quyền tenant của người gọi; không lấy từ body.
- `pageSize` bị giới hạn, còn thứ tự sắp xếp có khóa phụ duy nhất `_id`.
- Projection tránh vô tình trả `passwordHash`, token hoặc dữ liệu nhạy cảm.
- Quyền xem role được kiểm tra riêng; filter không tự chứng minh người dùng được phép xem mọi account cùng tenant.

Đây là ví dụ mức service, không phải toàn bộ route Express hoặc chính sách xác thực. Ứng dụng cần xử lý lỗi chặt, pagination, truy vấn có index và giới hạn tài nguyên.

### 8.3. Filter động vẫn có thể an toàn

Nếu API cần tìm đơn hàng có tổng tiền tối thiểu:

```ts
const minTotalSchema = z.object({
  minTotalCents: z.number().int().min(0).max(1_000_000_000)
}).strict();

const { minTotalCents } = minTotalSchema.parse(rawBody);

const filter = {
  tenantId: auth.tenantId,
  totalCents: { $gte: minTotalCents }
};

const orders = await orderCollection.find(filter)
  .limit(50)
  .toArray();
```

Toán tử `$gte` là **một phần cố định của query do server tạo**. Chỉ giá trị `minTotalCents` do client cung cấp, sau khi kiểm tra là số nguyên trong miền được phép. Điều này khác hoàn toàn với cho phép client gửi `{"totalCents":{"$gte":...}}` tùy ý như raw filter nếu ứng dụng chưa định nghĩa và kiểm soát DSL.

## 9. Cập nhật tài liệu: chống update injection và mass assignment

Trong API chỉnh sửa hồ sơ, người dùng có thể đổi tên hiển thị nhưng không được đổi role hoặc tenant. Mẫu code nguy hiểm:

```js
// Không an toàn: truyền nguyên object client làm nội dung cập nhật.
await accounts.updateOne(
  { _id: new ObjectId(req.params.id) },
  { $set: req.body }
);
```

Nếu body có field `role`, `tenantId` hoặc `isActive`, ứng dụng có thể cập nhật dữ liệu không được cấp quyền. Vấn đề này còn có thể làm mất tính toàn vẹn của dữ liệu ngay cả khi request không chứa toán tử `$...` nào. Vì vậy cần **tránh mass assignment** song song với việc chống operator injection.

### Mẫu update kiểm soát field

```ts
import { z } from "zod";
import { ObjectId } from "mongodb";

const updateProfileSchema = z.object({
  displayName: z.string().trim().min(1).max(100)
}).strict();

const idSchema = z.string().regex(/^[a-fA-F0-9]{24}$/);

async function changeDisplayName(
  rawId: unknown,
  rawBody: unknown,
  auth: { tenantId: string; userId: string }
) {
  const id = idSchema.parse(rawId);
  const { displayName } = updateProfileSchema.parse(rawBody);

  // Thao tác thực tế còn cần xác minh quyền trên chính account ID.
  const result = await accounts.updateOne(
    {
      _id: new ObjectId(id),
      tenantId: auth.tenantId,
      ownerId: auth.userId
    },
    { $set: { displayName } }
  );

  if (result.matchedCount === 0) {
    throw new Error("Account not found or not accessible");
  }

  return { updated: result.modifiedCount > 0 };
}
```

Ví dụ giả định collection có trường `ownerId` và quy tắc “chỉ chủ tài khoản được đổi tên”. Nếu sản phẩm dùng quyền khác, thay bằng policy phù hợp; **không lấy `ownerId` từ body**. Cấu trúc update `$set` và field `displayName` đều cố định ở backend.

**Cần lưu ý thêm:** cập nhật có thể phải kiểm tra trạng thái tài khoản, version để tránh ghi đè đồng thời, audit, và quyền theo tenant. Việc dùng `matchedCount` không chứng minh một request được phép nếu filter quyền được xây sai.

## 10. Query DSL, aggregation và script phải được giới hạn

Một API báo cáo có thể muốn cho người dùng chọn filter, group, sort hoặc các field tổng hợp. Đây là một nhu cầu hợp lệ, nhưng **không nên cho phép client gửi nguyên aggregation pipeline**:

```js
// Rủi ro: client điều khiển toàn bộ stage của pipeline.
const results = await reports
  .aggregate(req.body.pipeline)
  .toArray();
```

Một pipeline có nhiều stage với ý nghĩa sâu hơn “lọc dữ liệu”: tùy hệ quản trị/quyền, có thể thay phạm vi đọc, tính toán, truy cập collection khác hoặc ghi kết quả. Ngoài injection, nó còn gây rủi ro authorization và DoS.

### Xây pipeline từ schema nghiệp vụ

Ví dụ endpoint chỉ hỗ trợ tổng doanh thu theo trạng thái đã duyệt:

```ts
const reportSchema = z.object({
  status: z.enum(["paid", "refunded"]),
  maxGroups: z.number().int().min(1).max(20).default(10)
}).strict();

const input = reportSchema.parse(rawBody);

const pipeline = [
  {
    $match: {
      tenantId: auth.tenantId,
      status: input.status
    }
  },
  {
    $group: {
      _id: "$currency",
      count: { $sum: 1 },
      totalCents: { $sum: "$totalCents" }
    }
  },
  { $sort: { totalCents: -1 } },
  { $limit: input.maxGroups }
];

const results = await transactions.aggregate(pipeline).toArray();
```

Các stage `$match`, `$group`, `$sort`, `$limit` do server định nghĩa. Giá trị `status` và `maxGroups` đã qua validation. Trên dữ liệu tiền tệ thực tế, cần kiểm soát kiểu và miền giá trị của `totalCents` cũng như ý nghĩa hoàn tiền; đây chỉ là mẫu cấu trúc query.

**Không suy luận rằng một pipeline có `$limit` nhỏ thì tính toán luôn nhẹ:** các stage `$group` hoặc `$sort` có thể phải xử lý rất nhiều document trước khi trả vài nhóm. Cần index, timeout, quota, role database hạn chế và kiểm thử hiệu năng.

### Các yêu cầu DSL hợp pháp hơn

Nếu sản phẩm cần bộ lọc nâng cao, định nghĩa một grammar hẹp như “`field` ∈ {status, category, totalCents}”, “`operator` ∈ {eq, gte, lte} tùy field”, “tối đa 5 điều kiện”, rồi **dịch grammar đó sang query cố định**. Hãy từ chối toán tử hoặc field ngoài danh sách, không cho client đưa thẳng dấu `$` hay source script bất kỳ vào MongoDB.

## 11. Dữ liệu đã lưu cũng có thể tạo second-order injection

Không phải mọi input tới NoSQL đều đến từ request hiện tại. Một người dùng có thể lưu “saved search” hoặc cấu hình báo cáo trong database rồi một tác vụ nền đọc lại để thực thi.

```js
// KHÔNG AN TOÀN: savedFilter có nguồn gốc bên ngoài.
const savedFilter = await savedSearches.findOne({ _id: searchId });
const rows = await orders.find(savedFilter.query).toArray();
```

Nếu `savedFilter.query` từng được cho phép chứa một MongoDB filter tùy ý, bước chạy lại có thể trở thành **second-order injection**: payload được lưu trước, về sau mới bị diễn giải như cấu trúc truy vấn.

Thiết kế đúng hơn:

- Lưu lựa chọn có cấu trúc theo **schema nghiệp vụ**: `status`, `minTotalCents`, `sort`.
- Khi thực thi, **validate lại** saved configuration với schema và version hiện tại.
- Xác minh quyền sở hữu saved search và quyền truy cập dữ liệu **tại thời điểm chạy**; một quyền đã bị thu hồi không được bỏ qua vì search cũ từng hợp lệ.
- Dựng filter tại server và gắn tenant/owner/permission condition.
- Không trộn raw stored JSON trực tiếp vào `find`, `update` hoặc `aggregate`.

Dữ liệu “đã ở trong database” **không đương nhiên đáng tin**. Cùng nguyên tắc này áp dụng cho SQL, HQL, template và prompt injection khi dữ liệu từng lưu bị diễn giải ở các bước sau.

## 12. Những hiểu lầm cần tránh

### 12.1. “Không có SQL nên không có injection”

MongoDB, Elasticsearch, Cypher và script trong data engine đều có **ngôn ngữ truy vấn riêng**. Khi một giá trị không tin cậy được hiểu thành operator, expression hoặc script, ứng dụng vẫn có thể bị injection.

### 12.2. “Chỉ cần lọc dấu `$`”

Ký tự `$` có ý nghĩa trong một số vị trí của MongoDB query, nhưng không có ý nghĩa tương đương trong mọi loại dữ liệu hoặc mọi database. Xóa ký tự này toàn cục có thể làm hỏng giá trị hợp lệ và **không ngăn** việc backend nhận một filter/projection/field sai quyền.

### 12.3. “Mọi truy vấn bằng object đều nguy hiểm”

Không đúng. Một query object do server dựng như `{ email: validatedEmail }` là cách dùng API bình thường. Rủi ro xuất hiện khi input được đặt vào chỗ có thể quyết định **operator hoặc cấu trúc** ngoài hợp đồng. Mục tiêu là phân biệt **object cấu trúc do server tạo** với **giá trị scalar do client gửi**.

### 12.4. “Chỉ cần TypeScript type”

Trong TypeScript, `const email = req.body.email as string` không xác minh kiểu lúc chạy. JSON được nhận từ mạng có thể là object/array/null. Dùng runtime validator như Zod, JSON Schema/Ajv hoặc cơ chế tương ứng.

### 12.5. “Có schema thì không cần authorization”

Một filter được validate đúng vẫn có thể trả bản ghi của tenant khác nếu thiếu điều kiện quyền. Chống injection và kiểm tra quyền là **hai lớp độc lập**.

### 12.6. “Database driver tự escape hết rồi”

Driver gửi BSON/JSON theo API của nó, nhưng nếu code chuyển object tùy ý thành query operator, driver thường **thực hiện đúng cấu trúc** được nhận chứ không biết ý định nghiệp vụ của bạn. Không có “automatic escape” chung cho một query object mà client được toàn quyền chọn.

### 12.7. “Mã hóa Base64 hoặc JSON stringify sẽ an toàn”

Base64 chỉ đổi biểu diễn, JSON stringify chỉ tạo văn bản JSON; nếu sau đó ứng dụng parse lại và dùng như query DSL, dữ liệu vẫn có thể trở thành cú pháp. Canonicalization cũng không tự loại bỏ quyền chọn toán tử.

### 12.8. “Giới hạn một dòng nghĩa là không thể rò nhiều dữ liệu”

`findOne` hoặc `limit(1)` không kiểm tra quyền. Một document ngoài tenant vẫn có thể bị trả về; ngay cả phép thống kê/count có thể tiết lộ thông tin không được phép.

## 13. Kiểm thử NoSQL injection có hệ thống

Kiểm thử phải xác nhận **đúng kiểu**, **đúng cấu trúc query**, **đúng phạm vi quyền** và **không có side effect không mong muốn**.

| Nhóm test | Input hoặc điều kiện | Kỳ vọng |
|---|---|---|
| Giá trị hợp lệ | `{"email":"mai@example.test"}` | Chỉ tra cứu email đúng dạng string. |
| Object trong scalar field | `{"email":{"$ne":null}}` | Schema từ chối, không biến thành operator. |
| Array trong scalar field | `{"email":["a","b"]}` | Từ chối theo hợp đồng. |
| Null thay string | `{"email":null}` | Từ chối trừ khi API chủ đích hỗ trợ null. |
| Field lạ | `{"email":"a@b.test","filter":{}}` | Từ chối field ngoài schema hoặc bỏ qua theo policy đã định; không chuyển thành query. |
| Filter nguyên bản | Client gửi `$or` hoặc `$where` ở root | Không được phép điều khiển query structure. |
| Dạng bracket trong query | Query parser tạo object lồng nhau | Server vẫn kiểm tra kiểu thực, không chỉ text gốc. |
| Key trùng | Hai trường `email` với giá trị khác nhau | Parser/gateway có chính sách nhất quán; không dùng cách hiểu mơ hồ. |
| Giá trị có ký tự đặc biệt | Dấu nháy, ký tự `$` hoặc dấu ngoặc trong tên hợp lệ | Là string data, không đổi truy vấn ngoài ý định. |
| Danh sách dài | `ids` vượt số phần tử giới hạn | Từ chối hoặc xử lý batch theo chính sách. |
| Regex phức tạp | Pattern dài hoặc tốn CPU | Không cho regex tự do khi không cần; timeout/quota có hiệu lực. |
| Sort/projection tùy ý | Client chọn field nhạy cảm | Bị giới hạn bởi allowlist và quyền. |
| Update role/tenant | Client thêm `role`, `tenantId` vào update profile | Không đổi field ngoài schema. |
| Aggregation stage ngoài hợp đồng | Client gửi pipeline/stage lạ | Không được đưa trực tiếp vào database. |
| Truy cập chéo tenant | User A biết ID document của tenant B | Không đọc/sửa dữ liệu B. |
| Saved search | Filter cũ chứa cấu trúc tùy ý | Validate lại; không thực thi raw query. |
| AI/template downstream | Trường text từ NoSQL đưa vào HTML hoặc AI tool | Vẫn tuân output encoding và quyền theo sink. |

### Quan sát điều gì trong integration test?

1. Gửi request **qua HTTP endpoint thật**, bao gồm JSON body và query string để kiểm tra hành vi parser.
2. Kiểm tra **database query thực tế** bằng instrumentation trong môi trường test: cấu trúc filter chỉ do code quyết định và mọi giá trị client có đúng kiểu.
3. Dùng dữ liệu test thuộc ít nhất **hai tenant**; xác nhận không có kết quả và update trái quyền.
4. Theo dõi **side effect**: số bản ghi được sửa, event được phát, dữ liệu bị log, outbound request và tác vụ nền.
5. Đo thời gian/cost khi query có `$in`, regex, sort, aggregation hoặc limit lớn.
6. Không ghi password/token/raw payload nhạy cảm vào production log khi bật debug. Chỉ lưu metadata phù hợp để điều tra.

**Không chỉ dựa vào mã HTTP.** Một endpoint trả `400` sau khi đã chạy query hoặc cập nhật tài liệu vẫn có thể gây tác động; test phải xác nhận dữ liệu và side effect thực tế.

## 14. Tình huống thực hành: tìm tài khoản và cập nhật hồ sơ

Ứng dụng có hai endpoint:

- `POST /accounts/search` nhận JSON để tìm user theo email/role.
- `PATCH /accounts/{id}` cho phép người dùng thay đổi tên hiển thị của chính mình.

Đội phát triển viết:

```js
// Tìm kiếm: client gửi bất kỳ object nào.
const accounts = await users.find(req.body).toArray();

// Chỉnh sửa: client gửi toàn bộ object update.
await users.updateOne(
  { _id: new ObjectId(req.params.id) },
  { $set: req.body }
);
```

**Câu hỏi:**

1. Tại sao `find(req.body)` trao quá nhiều quyền điều khiển cấu trúc query?
2. Dữ liệu `email` phải có kiểu gì? Nếu nó là object chứa `$ne` thì phải xử lý thế nào?
3. Nếu client thêm `tenantId` hoặc `role` vào body PATCH, điều gì có thể xảy ra?
4. Vì sao kiểm tra `ObjectId` hợp lệ thôi chưa đủ để cho phép PATCH một tài khoản?
5. Nếu `role` là filter được API hỗ trợ, làm thế nào để cho phép một tập role mà không nhận raw operator?
6. Nếu saved search từng được lưu vào MongoDB, có thể cho job sau này chạy nguyên `savedSearch.query` không?
7. Nếu danh sách trả về 20 dòng, có chắc mọi dòng đều thuộc tenant người gọi không?

**Gợi ý đáp án:** nhận schema gồm field cụ thể; email là string, role là enum, pageSize có giới hạn. Backend dựng query bằng các field do server cho phép và gắn tenant từ identity đã xác minh. PATCH chỉ tạo `$set` cho `displayName`, lọc theo ID và quyền chủ sở hữu hoặc cơ chế authorization phù hợp. Saved search phải được validate lại và dịch thành query cấu trúc cố định. `limit(20)` chỉ giới hạn số dòng, không thay điều kiện tenant/quyền.

## 15. Checklist review NoSQL injection

- [ ] Đã xác định hệ NoSQL, phiên bản, driver, ngôn ngữ truy vấn và điểm tiêu thụ thực tế.
- [ ] Mọi input từ body/query/form/file/webhook/queue/database đã lưu được coi là không tin cậy cho đến khi validate.
- [ ] Các field scalar được kiểm tra đúng kiểu runtime; không chấp nhận object/array ngoài hợp đồng.
- [ ] Không truyền nguyên `req.body`, `req.query` hay `savedSearch.query` vào `find`/`update`/`aggregate`.
- [ ] Tên field, collection, operator, projection, sort, stage, script và cấu trúc query được server quản lý hoặc qua DSL allowlist chặt.
- [ ] Toán tử `$gte`, `$in`, `$set`... do code tạo; client chỉ cung cấp giá trị đã validate.
- [ ] Không ghép input thành source JavaScript, Cypher, Query DSL hoặc script của database.
- [ ] Update chỉ cho phép field có quyền sửa; không mass assign role, tenant, owner, flag bảo mật.
- [ ] Authentication không phụ thuộc raw query object; mật khẩu được hash và verify an toàn.
- [ ] Tenant/owner/object authorization độc lập với validation và giới hạn số dòng.
- [ ] Dữ liệu đã lưu và saved search được kiểm tra lại khi đưa vào sink (phòng second-order injection).
- [ ] Có giới hạn số điều kiện, độ sâu, số ID, pageSize, regex, timeout và quota.
- [ ] Projection tránh trả dữ liệu nhạy cảm; không xem `findOne` là kiểm tra quyền.
- [ ] Có test JSON sai kiểu, operator injection, key lặp, query parser, aggregation, update và cross-tenant access.
- [ ] Khi output được đưa vào HTML, LDAP/XPath, SQL, shell, template hoặc AI, tiếp tục áp dụng phòng vệ **đúng ngữ cảnh**.

## Ghi nhớ

**NoSQL injection là việc dữ liệu không tin cậy bị diễn giải thành cấu trúc điều khiển của truy vấn NoSQL.** Với MongoDB, rủi ro thường phát sinh khi backend cho phép object hoặc toán tử từ client đi thẳng vào `find`, `update` hoặc `aggregate`. Biện pháp nền tảng là **schema validation theo kiểu thật, query structure do server xây dựng, allowlist lựa chọn, và giới hạn quyền/tài nguyên**. Dùng NoSQL hoặc ORM không tự miễn nhiễm với injection; dù chuỗi đã được chuẩn hóa, mã hóa hay lưu trước đó, nó vẫn phải được xử lý như dữ liệu và chỉ được đưa vào các API an toàn theo đúng ngữ cảnh.
