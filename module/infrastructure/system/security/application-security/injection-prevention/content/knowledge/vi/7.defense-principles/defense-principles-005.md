# Allowlist cấu trúc: kiểm soát những cú pháp mà dữ liệu bên ngoài được phép lựa chọn

Khi một ứng dụng nhận dữ liệu để tạo truy vấn, gọi chương trình, dựng mẫu hiển thị hoặc giao việc cho AI agent, rủi ro injection thường xuất hiện ở bước **dữ liệu từ bên ngoài được diễn giải như một phần của cấu trúc thực thi**. Người dùng có thể được phép cung cấp tên khách hàng cần tìm, nhưng điều đó không có nghĩa họ được quyết định tên bảng SQL, toán tử NoSQL, lệnh shell hay công cụ mà agent được gọi.

**Allowlist cấu trúc** (structural allowlisting) là nguyên tắc **định nghĩa trước những thành phần cú pháp, nhánh xử lý và tổ hợp thao tác hợp lệ**, rồi chỉ cho dữ liệu không tin cậy chọn trong tập được kiểm soát đó. Ứng dụng tự xây dựng cấu trúc cuối cùng; input chỉ là **giá trị** hoặc **khóa lựa chọn** được ánh xạ qua các quy tắc rõ ràng.

Trong phạm vi phòng chống injection, nguyên tắc này bổ trợ cho **tham số hóa truy vấn**, **output encoding**, **parser an toàn**, **phân quyền** và **nguyên tắc đặc quyền tối thiểu**. Allowlist cấu trúc không thể thay thế các biện pháp ấy: ngay cả một giá trị thuộc tập cho phép vẫn phải được xử lý đúng ngữ cảnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **allowlist giá trị**, **allowlist cấu trúc** và **kiểm tra quyền**.
- Xác định trường nào trong dữ liệu có thể quyết định **bảng, cột, toán tử, hàm, nhánh, template hoặc hành động**.
- Thiết kế API nhận **enum hoặc mô hình dữ liệu có kiểu** thay vì nhận fragment SQL, shell command hay biểu thức tùy ý.
- Dựng truy vấn động an toàn bằng **schema, ánh xạ allowlist và parameter binding**, kể cả khi có filter, sort, pagination và nhiều toán tử.
- Ứng dụng nguyên tắc tương ứng cho NoSQL, lệnh hệ điều hành, LDAP/XPath, template, HTML và AI agent.
- Kiểm thử cả input hợp lệ, cấu trúc bị cấm, tổ hợp vượt quyền và những đường đi mà dữ liệu được diễn giải ở bước sau.

## 2. Allowlist cấu trúc thực sự kiểm soát điều gì?

Xét một API tìm kiếm đơn hàng. Client có thể gửi:

~~~json
{
  "status": "paid",
  "sort": "newest",
  "limit": 20
}
~~~

Ứng dụng quyết định:

- **status** là giá trị của cột cố định **status**;
- **sort = newest** ánh xạ sang **ORDER BY created_at DESC** đã được định nghĩa trước;
- **limit** là số nguyên trong khoảng cho phép, được truyền bằng cơ chế bind hoặc API query builder tương ứng;
- **tenant_id** lấy từ danh tính đã xác thực, không lấy từ JSON do client tự khai báo.

Client **không** được gửi:

~~~json
{
  "whereSql": "1=1",
  "sortExpression": "any SQL expression",
  "table": "arbitrary_table",
  "join": "arbitrary_relation"
}
~~~

Đây là khác biệt cốt lõi: client được phép **chọn một tính năng**, còn ứng dụng chịu trách nhiệm định nghĩa **cấu trúc thực thi của tính năng đó**.

### 2.1. Ba lớp thường bị nhầm lẫn

| Lớp | Ví dụ | Câu hỏi bảo mật | Cách kiểm soát |
| --- | --- | --- | --- |
| **Giá trị** | Email, mã đơn, số tiền | Dữ liệu có đúng kiểu và miền giá trị không? | Schema, range limit, tham số hóa/encoding |
| **Cấu trúc** | Tên cột, toán tử, hướng sort, lệnh, template | Thành phần cú pháp hoặc nhánh nào được phép tồn tại? | Enum, allowlist, cây biểu thức được dựng bởi code |
| **Quyền** | Tenant, chủ tài liệu, vai trò, tool có tác dụng ghi | Chủ thể này được phép thao tác lên tài nguyên nào? | Authentication, authorization, quyền tối thiểu |

Một cấu trúc SQL hợp lệ có thể vẫn đọc sai tenant nếu thiếu kiểm tra quyền. Một giá trị đúng schema có thể vẫn chứa dấu nháy và phải được bind vào SQL. Và một danh sách tên cột được quote đúng vẫn không chứng minh người dùng được quyền truy cập tất cả các cột đó.

### 2.2. Allowlist khác blacklist ra sao?

**Blacklist** tìm và chặn một số đoạn bị coi là nguy hiểm, ví dụ chuỗi SQL keyword, dấu chấm phẩy hoặc dấu **../**. Danh sách chặn thường không bao phủ hết biến thể encoding, cú pháp và cách các parser diễn giải dữ liệu.

**Allowlist cấu trúc** bắt đầu từ **những khả năng nghiệp vụ thực sự cần**. Ví dụ một báo cáo chỉ hỗ trợ ba kiểu sắp xếp:

| Lựa chọn client gửi | Cột do server chọn | Hướng |
| --- | --- | --- |
| **newest** | **created_at** | **DESC** |
| **oldest** | **created_at** | **ASC** |
| **amount_high** | **total_cents** | **DESC** |

Không có đường hợp lệ nào để client cung cấp tên cột mới hoặc hướng SQL tùy ý. Nếu cần thêm tính năng, lập trình viên phải chủ động mở rộng hợp đồng API, mã ánh xạ và kiểm thử.

Allowlist không nhất thiết yêu cầu từ chối mọi ký tự lạ trong **giá trị**. Tên khách hàng có dấu nháy hoặc ký tự Unicode có thể hoàn toàn hợp lệ; nó chỉ phải đi vào sink như **dữ liệu**.

## 3. Trust boundary: nơi dữ liệu trở thành cấu trúc

~~~mermaid
flowchart TD
  A["Input không tin cậy<br/>HTTP, file, queue, partner, nội dung lưu trước"] --> B["Giới hạn tài nguyên và parse"]
  B --> C["Schema: field, kiểu, enum, range, độ sâu"]
  C --> D["Kiểm tra quyền và trạng thái nghiệp vụ"]
  D --> E["Ánh xạ các lựa chọn hợp lệ<br/>sang cấu trúc do ứng dụng định nghĩa"]
  E --> F["Cây truy vấn / lời gọi API / template<br/>không nhận mã lệnh tùy ý"]
  F --> G["Giá trị được bind hoặc encode<br/>đúng ngữ cảnh"]
  G --> H["SQL / NoSQL / OS / HTML / LLM tools"]
  H --> I["Giới hạn quyền và tài nguyên tại sink"]
~~~

**Điểm cần kiểm tra khi review:** input chỉ có quyền thay đổi **giá trị hoặc lựa chọn đã công bố**, hay có thể đưa một phần của *ngôn ngữ bên đích* vào cấu trúc cuối cùng?

Những đoạn nguy hiểm thường mang tên **query**, **expression**, **raw**, **script**, **predicate**, **sortBy**, **filter**, **template**, **command**, **toolName** hoặc **path**. Tên field không quyết định mức độ an toàn; cần xem nó được **parse, ánh xạ và sử dụng** thế nào.

Trong thực tế có thể có nhiều ranh giới liên tiếp: một bộ lọc được lưu vào database hôm nay, sau đó được worker lấy ra và ghép vào câu SQL ngày mai. Bản ghi đã nằm trong database không làm nó trở thành cú pháp đáng tin cậy. Đây là một dạng **second-order injection**.

## 4. Thiết kế allowlist cấu trúc theo từng bước

### 4.1. Bước 1: Liệt kê các lựa chọn nghiệp vụ cần hỗ trợ

Thay vì thiết kế một endpoint nhận **arbitrary query**, hãy xác định các thao tác cụ thể:

- Người dùng được lọc đơn theo **status** và **createdAt**.
- Người dùng được chọn sắp xếp **newest**, **oldest**, **amount_high**.
- Người dùng được yêu cầu tối đa **100** kết quả.
- Hệ thống luôn áp dụng điều kiện **tenant** từ danh tính đã xác thực.
- Chỉ vai trò phù hợp mới được xem trường có tính nhạy cảm.

Một đặc tả hữu ích cần mô tả **đầu vào, kiểu, miền giá trị, cấu trúc được tạo, chi phí tối đa và quyền** của từng lựa chọn. Việc này tạo ra ranh giới rõ ràng để kiểm thử và review.

### 4.2. Bước 2: Dùng schema có kiểu, từ chối cấu trúc ngoài hợp đồng

Thay một object filter tự do bằng schema nghiêm ngặt:

~~~typescript
import { z } from "zod";

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  sort: z.enum(["newest", "oldest", "amount_high"])
    .default("newest"),
  limit: z.number().int().min(1).max(100).default(20)
}).strict();
~~~

**.strict()** từ chối field không công bố, chẳng hạn **rawWhere** hoặc **tenantId**. Nó không tự bảo đảm mọi JSON parser đều từ chối key trùng hoặc mọi library đều an toàn với prototype pollution; những rủi ro đó cần được xử lý ở tầng parse và xử lý object tương ứng.

Một API khác có thể chọn chính sách bỏ qua field lạ theo yêu cầu tương thích; nếu vậy, phải chắc chắn **field bị bỏ qua không bao giờ được forward đến nơi có quyền diễn giải cú pháp**. Khi liên quan tới bảo mật và phân quyền, schema từ chối field không hợp đồng thường dễ kiểm chứng hơn.

### 4.3. Bước 3: Ánh xạ enum sang cấu trúc cố định

~~~typescript
const SORT_RULES = {
  newest: { column: "created_at", direction: "desc" },
  oldest: { column: "created_at", direction: "asc" },
  amount_high: { column: "total_cents", direction: "desc" }
} as const;
~~~

Giá trị **sort** chỉ được dùng để chọn một entry trong map sau khi đã qua schema. Tên cột và hướng sắp xếp được lưu trực tiếp trong code; client không truyền chúng như fragment SQL.

Không đánh đồng hai việc:

1. **Identifier quoting** giúp thư viện escape tên cột đúng theo ngữ pháp SQL.
2. **Structural allowlisting** xác định chính xác cột nào ứng dụng cho phép sử dụng trong tính năng này.

Một tên cột được quote đúng vẫn có thể là lựa chọn sai nghiệp vụ hoặc chứa thông tin không được phép tiết lộ.

### 4.4. Bước 4: Bind giá trị riêng

Giá trị như **status**, mã đơn hay khoảng tiền được truyền qua prepared statement/query builder API. Hầu hết SQL parameter placeholder biểu diễn **giá trị**, không thể thay thế tùy ý tên bảng, tên cột, toán tử hay nguyên mệnh đề **ORDER BY**.

~~~sql
-- Hướng đúng: tên cột cố định, giá trị được bind.
SELECT id, status
FROM orders
WHERE tenant_id = $1 AND status = $2;

-- Không dùng $1 như một identifier động cho ORDER BY.
SELECT id FROM orders ORDER BY $1;
~~~

Ngay cả khi ứng dụng dùng query builder, raw SQL fragment ghép từ input vẫn là đường nguy hiểm. Cấu trúc phải do ứng dụng sở hữu; giá trị phải được bind theo API đang dùng.

### 4.5. Bước 5: Kiểm tra quyền độc lập với cấu trúc

Một request chọn **amount_high** có thể hợp lệ về cấu trúc nhưng người gọi chưa chắc được phép xem mức tiền. Một **orderId** hợp lệ vẫn có thể thuộc tenant khác. Do đó:

- Danh tính và tenant phải được suy ra từ credential/session và dữ liệu server.
- Mỗi thao tác và trường dữ liệu có thể cần kiểm tra role/scope riêng.
- Bộ lọc do client chọn phải được kết hợp với bộ lọc phân quyền do server quyết định.
- Những lựa chọn mở rộng báo cáo/aggregation có thể cần quota và giới hạn chi phí.

### 4.6. Bước 6: Giới hạn độ phức tạp của cấu trúc

Ngay cả những thành phần riêng lẻ thuộc allowlist cũng có thể bị lạm dụng nếu client được kết hợp chúng **không giới hạn**. Cần kiểm soát số điều kiện, chiều sâu, phép OR/AND, join, tổng phần tử, tổng byte, số dòng kết quả và thời gian xử lý.

Ví dụ: 100 filter riêng lẻ đều hợp lệ nhưng kết hợp theo hàng trăm nhánh OR có thể tạo truy vấn rất tốn tài nguyên. **Grammar được phép** phải quy định cả **cách tổ hợp**, không chỉ danh sách các từ khóa hợp lệ.

## 5. Ví dụ TypeScript: query builder với allowlist cho filter và sort

Ví dụ minh họa sử dụng **Zod** để xác thực, **Knex** để dựng SQL cho PostgreSQL và một ngữ cảnh người dùng đã xác thực. Dữ liệu request được phép chọn hai kiểu filter: **createdAt** hoặc **totalCents**, với toán tử tương ứng. Mỗi lựa chọn được định nghĩa trước và ứng dụng tự dựng truy vấn.

### 5.1. Contract nhận input

~~~json
{
  "status": "paid",
  "sort": "amount_high",
  "limit": 20,
  "filters": [
    {"field": "totalCents", "operator": "gte", "value": 5000},
    {"field": "createdAt", "operator": "lt", "value": "2026-12-01T00:00:00Z"}
  ]
}
~~~

Không có field nào nhận đoạn SQL tự do. API chỉ cho tối đa **5 filter**. Đây là ngưỡng minh họa; với hệ thống thật cần điều chỉnh theo dữ liệu và khả năng truy vấn.

### 5.2. Schema và ánh xạ cấu trúc

~~~typescript
import type { Knex } from "knex";
import { z } from "zod";

const amountFilter = z.object({
  field: z.literal("totalCents"),
  operator: z.enum(["gte", "lte"]),
  value: z.number().int().min(0).max(1_000_000_000)
}).strict();

const timeFilter = z.object({
  field: z.literal("createdAt"),
  operator: z.enum(["gte", "lt"]),
  value: z.string().datetime({ offset: true })
}).strict();

const filterSchema = z.discriminatedUnion("field", [
  amountFilter,
  timeFilter
]);

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  sort: z.enum(["newest", "oldest", "amount_high"])
    .default("newest"),
  limit: z.number().int().min(1).max(100).default(20),
  filters: z.array(filterSchema).max(5).default([])
}).strict();

const SORT_RULES = {
  newest: { column: "created_at", direction: "desc" },
  oldest: { column: "created_at", direction: "asc" },
  amount_high: { column: "total_cents", direction: "desc" }
} as const;

const COMPARISON = {
  gte: ">=",
  lte: "<=",
  lt: "<"
} as const;
~~~

Phần **discriminatedUnion** buộc mỗi giá trị **field** đi với tập toán tử và kiểu dữ liệu phù hợp. **totalCents** không thể được so sánh bằng một toán tử tùy ý do client gửi; **createdAt** được yêu cầu là một timestamp có offset.

### 5.3. Dựng query theo các nhánh do code kiểm soát

~~~typescript
export function buildOrderQuery(
  db: Knex,
  authenticatedTenantId: string,
  requestBody: unknown
) {
  const input = searchSchema.parse(requestBody);

  const query = db("orders")
    .select("id", "status", "total_cents", "created_at")
    .where("tenant_id", authenticatedTenantId);

  if (input.status !== undefined) {
    query.andWhere("status", input.status);
  }

  for (const filter of input.filters) {
    if (filter.field === "totalCents") {
      const operator = COMPARISON[filter.operator];
      query.andWhere("total_cents", operator, filter.value);
    } else {
      const operator = COMPARISON[filter.operator];
      query.andWhere("created_at", operator, filter.value);
    }
  }

  const sortRule = SORT_RULES[input.sort];

  return query
    .orderBy(sortRule.column, sortRule.direction)
    .orderBy("id", "asc")
    .limit(input.limit);
}
~~~

**Đặc điểm cần phân tích:**

1. Client chỉ đưa các token **totalCents**, **createdAt**, **gte**, **lte**, **lt**, **newest**, **oldest**, **amount_high** đã được schema chấp nhận.
2. Tên cột thực tế **total_cents** và **created_at** đến từ code. Toán tử SQL **>=**, **<=**, **<** cũng đến từ map cố định.
3. Input **value** được query builder truyền như giá trị; không được nối vào SQL string.
4. Điều kiện **tenant_id** là phần cố định do server tạo. Hàm gọi phải lấy **authenticatedTenantId** từ ngữ cảnh xác thực và kiểm tra quyền cho tenant ấy.
5. Truy vấn chỉ hỗ trợ filter được công bố, tối đa 5 filter và tối đa 100 dòng. Tầng database vẫn cần index, timeout và quyền tối thiểu.
6. Sắp xếp phụ theo **id** giúp thứ tự ổn định khi nhiều dòng có cùng giá trị sort.
7. Đây là ví dụ cho thiết kế structural allowlist; phần xác thực, kiểm tra quyền chi tiết, transaction, database schema, logging và phản hồi lỗi phải được bổ sung trong hệ thống thật.

### 5.4. Nếu cần nhiều nhóm OR/AND thì sao?

Không nhận chuỗi điều kiện tự do như **"A OR B AND C"**. Hãy thiết kế một **cây biểu thức được định kiểu**, với những node cụ thể và giới hạn:

~~~text
FilterNode:
  - Comparison(field, operator, scalarValue)
  - And(children: 1..5)
  - Or(children: 1..3)

Giới hạn:
  depth <= 3
  totalNodes <= 20
  field/operator từ allowlist
  mỗi giá trị tuân theo schema của field
~~~

Parser cần đếm depth và tổng node trong lúc xây dựng cây. Khi biên dịch sang SQL, ứng dụng tự đặt ngoặc và ràng buộc điều kiện tenant ngoài toàn bộ cây filter. Tránh để một nhánh **OR** làm mất điều kiện tenant:

~~~sql
-- Sai về logic phân quyền:
WHERE tenant_id = $1 AND status = 'paid' OR status = 'pending';

-- Đúng về cách nhóm:
WHERE tenant_id = $1
  AND (status = 'paid' OR status = 'pending');
~~~

Cả hai câu có thể không mắc SQL injection, nhưng câu đầu cho phép nhánh **status = pending** thoát khỏi ràng buộc tenant do ưu tiên toán tử. **Allowlist cấu trúc phải bảo vệ cả tính hợp lệ của cây logic**.

## 6. Những cấu trúc SQL cần được allowlist riêng

| Vị trí cấu trúc | Input thường gặp | Cách thiết kế |
| --- | --- | --- |
| **ORDER BY** | Tên cột, ASC/DESC | Map enum sang cặp cột/hướng cố định |
| **SELECT** | Danh sách field trả về | Map view/report type sang tập cột được phép |
| **WHERE operator** | =, <, >, LIKE, IN | Enum toán tử theo từng kiểu field |
| **JOIN** | Quan hệ giữa bảng | Mẫu truy vấn cố định; không nhận bảng/join expression tự do |
| **GROUP BY** | Nhóm theo ngày, trạng thái | Enum nhóm sang biểu thức đã định nghĩa |
| **Aggregate** | COUNT, SUM, AVG | Enum metric sang truy vấn do server sở hữu |
| **JSON path** | Tên thuộc tính JSON hoặc biểu thức path | Allowlist key/path, bind giá trị theo API |
| **Table/schema** | Tên bảng được chọn lúc chạy | Ưu tiên use case cụ thể; map tên logic sang identifier cố định |
| **Full-text search mode** | Query operators và ngôn ngữ tìm kiếm | Parse grammar hoặc chọn hàm xử lý text literal |
| **LIMIT/OFFSET** | Kích thước trang, trang hiện tại | Số nguyên có range và cơ chế bind/driver phù hợp |

**Trường hợp tên bảng/cột động:** SQL parameter placeholder thường không đại diện cho identifier. Có thể sử dụng API quote identifier của query builder/driver, nhưng chỉ sau khi **ánh xạ từ tập identifier được cho phép**. Quoting ngăn hỏng cú pháp; allowlist xác định đúng những lựa chọn nghiệp vụ.

### 6.1. LIKE/ILIKE và wildcard

Một input được bind an toàn vẫn có thể điều khiển **ngữ nghĩa** của mẫu LIKE qua ký tự **%** hoặc **_**. Nếu API là tìm chuỗi literal, hãy escape wildcard theo escape character xác định trong SQL. Nếu API cho phép người dùng viết mẫu wildcard, phải công bố rõ và giới hạn độ dài, chi phí truy vấn.

Điều này cho thấy hai tầng khác nhau:

- **Parameter binding:** chuỗi không trở thành cú pháp SQL.
- **Grammar/meaning control:** ứng dụng quyết định các ký tự có được mang ý nghĩa wildcard hay không.

### 6.2. Hàm SQL, raw expression và report DSL

Một dashboard cho chọn **metric=total_revenue** có thể ánh xạ sang **SUM(total_cents)**. Không để client gửi nguyên chuỗi **SUM(...)** hoặc biểu thức SQL tùy ý.

Nếu sản phẩm cần hỗ trợ query language riêng (DSL), cần định nghĩa grammar nhỏ, parser, AST, giới hạn độ sâu/tổng node, kiểm tra kiểu, phân quyền trên field và bộ biên dịch sang API SQL có tham số. **Đổi nhãn một fragment SQL thành DSL không làm nó trở nên an toàn.**

## 7. NoSQL: allowlist toán tử và cấu trúc filter

NoSQL injection có thể xảy ra khi client được gửi object làm filter, update hoặc aggregation pipeline. Khác với SQL string interpolation, dữ liệu độc hại ở đây có thể là **một object hợp lệ** nhưng chứa toán tử có ý nghĩa đặc biệt.

Ví dụ payload minh họa:

~~~json
{
  "email": {"$ne": null}
}
~~~

Nếu API định dùng **email là chuỗi** nhưng chuyển nguyên object sang filter, cấu trúc **$ne** có thể thay đổi điều kiện truy vấn. Hệ thống không được dựa vào việc object này là JSON hợp lệ.

Ví dụ an toàn hơn với MongoDB:

~~~typescript
const inputSchema = z.object({
  email: z.string().email(),
  status: z.enum(["active", "suspended"]).optional()
}).strict();

const input = inputSchema.parse(requestBody);

const filter = {
  tenantId: authenticatedTenantId,
  email: input.email,
  ...(input.status ? { status: input.status } : {})
};

const accounts = await collection
  .find(filter)
  .limit(50)
  .toArray();
~~~

Ở đây:

- Tên field filter là **tenantId**, **email**, **status** do code xác định.
- Email được schema buộc là **string**; client không thể đặt toán tử NoSQL vào field này dưới dạng object.
- Tenant đến từ identity đã xác thực.
- Query có giới hạn kết quả; các policy về quyền và hiệu năng vẫn cần thực thi.

Đối với update, tự dựng một object **$set** chứa các trường được phép thay vì truyền nguyên request vào thao tác update. Đối với aggregation pipeline, định nghĩa sẵn từng stage và tham số được nhận; không cho client tùy ý gửi **$lookup**, **$project**, **$where** hoặc operator khác nếu nghiệp vụ không yêu cầu.

**Lưu ý:** Phòng vệ phải theo đúng database/driver. Object mapping, document validation, update modifier, query selectors và serialization của mỗi hệ NoSQL có semantics riêng.

## 8. OS command: allowlist executable, thao tác và đối số

Một endpoint chuyển đổi file có thể được viết sai:

~~~javascript
// Nguy hiểm: thao tác và tham số trở thành shell command.
exec("image-tool " + req.body.operation + " " + req.body.filename);
~~~

Chuỗi **operation** hoặc **filename** từ client có thể khiến shell hoặc chương trình nhận cú pháp ngoài dự kiến. Áp dụng allowlist cấu trúc nghĩa là ứng dụng chỉ hỗ trợ một tập **thao tác nghiệp vụ**, chẳng hạn **resize** hoặc **thumbnail**, rồi tự xây dựng lời gọi API.

~~~typescript
import { spawn } from "node:child_process";
import { z } from "zod";

const operationSchema = z.object({
  operation: z.enum(["thumbnail", "resize"]),
  width: z.number().int().min(32).max(2048)
}).strict();

function convertImage(
  requestBody: unknown,
  trustedInputPath: string,
  trustedOutputPath: string
) {
  const input = operationSchema.parse(requestBody);

  // Mapping thao tác sang argument do ứng dụng định nghĩa.
  // Các đường dẫn phải là file do server kiểm soát; helper là
  // chương trình tin cậy, có giao thức đối số được kiểm tra.
  const mode = input.operation === "thumbnail"
    ? "thumbnail"
    : "resize";

  return spawn(
    "/usr/local/bin/image-helper",
    [
      "--mode", mode,
      "--width", String(input.width),
      "--input", trustedInputPath,
      "--output", trustedOutputPath
    ],
    {
      shell: false,
      stdio: ["ignore", "pipe", "pipe"],
      timeout: 10000
    }
  );
}
~~~

Đoạn minh họa **giả định có một chương trình image-helper nội bộ** hỗ trợ chính xác các argument trên. Không thể sao chép và chạy ngay nếu chương trình đó không tồn tại.

Điểm chính:

- **Executable** được quyết định bởi ứng dụng, không nhận từ client.
- **mode** chỉ là một trong hai lựa chọn do server ánh xạ.
- **width** có range rõ ràng.
- **trustedInputPath** và **trustedOutputPath** do server chọn, lưu trong vùng được kiểm soát, không dùng nguyên filename upload.
- **shell: false** giúp tránh diễn giải qua shell; tuy nhiên vẫn phải xét **option injection** và ngữ nghĩa đối số của chính executable. Một số CLI xem giá trị bắt đầu bằng dấu **-** như option nếu vị trí argument không được thiết kế đúng.
- Tiến trình cần quyền tối thiểu, sandbox, giới hạn CPU/RAM, output, timeout và xử lý lỗi. API thư viện chuyên dụng thường phù hợp hơn gọi chương trình ngoài nếu có thể.

**Đặc biệt:** allowlist tên executable không bảo vệ nếu client vẫn được truyền các flag nguy hiểm, path tùy ý, network destination tùy ý hoặc file có thể khai thác lỗi parser. Cấu trúc cho phép phải bao quát **toàn bộ thao tác**, không chỉ từ đầu tiên.

## 9. LDAP, XPath và các ngôn ngữ truy vấn có cấu trúc khác

### 9.1. LDAP filter

Một ứng dụng tìm user theo thuộc tính LDAP có thể cần chọn **uid** hoặc **mail**. Không cho client gửi nguyên LDAP filter hoặc tên attribute tự do.

~~~text
Lựa chọn nghiệp vụ:
  lookupBy = "username" | "email"

Mapping phía server:
  "username" -> uid
  "email"    -> mail
~~~

Ứng dụng chọn attribute từ mapping, còn **giá trị lookup** được escape theo **ngữ pháp LDAP filter** hoặc dùng API tham số nếu thư viện hỗ trợ. Những ký tự có ý nghĩa như dấu sao, ngoặc và backslash phải được xử lý theo quy tắc của LDAP filter, không sử dụng một hàm escape SQL hoặc HTML chung.

Nếu library hỗ trợ building filter bằng AST, ưu tiên API đó. Phải kiểm tra **distinguished name (DN)** riêng với **LDAP filter** vì hai loại cú pháp có quy tắc escaping khác nhau.

### 9.2. XPath

Cho client chọn một đường dẫn XPath bất kỳ có thể trao quyền điều khiển biểu thức truy vấn XML. Thiết kế tốt hơn là dùng lựa chọn như **field = title | author | price** và ứng dụng map sang XPath tĩnh; giá trị so sánh dùng **XPath variables** nếu thư viện hỗ trợ.

Khi bắt buộc xây dựng string expression, cần escaping dành riêng cho literal XPath và kiểm tra grammar của biểu thức. **Tự nối dấu nháy** quanh giá trị không đủ khi input chứa dấu nháy cùng kiểu hoặc biểu thức đặc biệt.

### 9.3. GraphQL và API có ngôn ngữ truy vấn riêng

GraphQL đã có schema định nghĩa field và operation, nên cung cấp một loại allowlist cấu trúc ở tầng type system. Tuy vậy, tùy sản phẩm cần kiểm soát thêm:

- Authorization **theo field và object**, không chỉ theo tên operation.
- Giới hạn depth, complexity, alias, batch và pagination.
- Query cost và timeout ở resolver/database.
- Không chuyển nguyên argument thành SQL fragment hoặc NoSQL operator.
- Chỉ cho phép những mutation thuộc quyền người gọi.

Một schema GraphQL hợp lệ không tự chứng minh truy vấn rẻ hoặc không tiết lộ thông tin.

## 10. Template, XSS và HTML: allowlist có đúng vai trò của nó

### 10.1. Template do server sở hữu

Nếu ứng dụng cho người dùng chọn email template, hợp đồng có thể là:

~~~json
{
  "template": "invoice_reminder",
  "orderId": "ORD-123"
}
~~~

Ứng dụng map **invoice_reminder** sang một template đã triển khai và chỉ bind **orderId** dưới dạng dữ liệu. Không biên dịch một chuỗi template do client gửi thành template server, nhất là khi engine hỗ trợ biểu thức truy cập object, gọi hàm hoặc thực thi.

~~~text
templateKey: "invoice_reminder"
  -> server-owned template
  -> dữ liệu đã được kiểm tra
  -> render bằng cơ chế escape theo ngữ cảnh
~~~

Nếu sản phẩm thực sự cung cấp **template editor**, cần thiết kế một ngôn ngữ riêng có giới hạn: allowlist biến, helper, filter, vòng lặp, độ sâu, quyền đọc dữ liệu và resource budget. Không cho template tự ý truy cập filesystem, environment, network hoặc chức năng server.

### 10.2. HTML allowlist và sanitization

Trong tính năng rich text, ứng dụng có thể cho phép một tập tag/attribute cụ thể (ví dụ **p**, **strong**, **em**, **a** với các attribute giới hạn). Đây là trường hợp dùng allowlist cấu trúc HTML.

Tuy nhiên, việc tự viết regex lọc tag thường không an toàn vì HTML parser có nhiều quy tắc khôi phục markup, thực thể và ngữ cảnh. Cần dùng **HTML sanitizer đã được bảo trì** với allowlist rõ ràng; đối với URL trong attribute, cần kiểm tra scheme, ví dụ chỉ cho **https** khi phù hợp.

Nếu nghiệp vụ chỉ yêu cầu **plain text**, giải pháp đơn giản là lưu text và dùng **output encoding** khi render. Không cần nhận HTML tùy ý.

| Loại nội dung | Cách xử lý |
| --- | --- |
| Văn bản thuần | Encode theo HTML text/attribute context khi hiển thị |
| Rich text giới hạn | Sanitizer chuyên dụng với allowlist tag/attribute/URL policy |
| JavaScript/URL/CSS context | Cơ chế xử lý riêng theo context; không dùng HTML escape chung |
| Template expression | Không compile từ dữ liệu người dùng nếu không có sandbox và DSL có giới hạn |

**Allowlist tag** không thay thế **output encoding** ở các ngữ cảnh không phải HTML markup. Một string an toàn để hiển thị trong text node chưa chắc an toàn khi nối vào URL, JavaScript hoặc CSS.

## 11. Prompt injection: allowlist hành động phải được thực thi ngoài mô hình

Khi LLM đọc tài liệu từ partner, trang web hoặc file tải lên, nội dung đó có thể chứa câu yêu cầu agent bỏ qua chỉ dẫn và thực hiện hành động khác. Đây là **dữ liệu không tin cậy**, không phải một yêu cầu có thẩm quyền.

Một agent có thể được phép hỗ trợ ba loại thao tác:

~~~text
Allowed capabilities:
  - summarize_document(documentId)
  - search_public_catalog(query)
  - draft_reply(message)

Denied by policy:
  - send_email(to, content) without approval
  - export_private_data(destination)
  - run_arbitrary_shell(command)
~~~

Các capability phải được quyết định và kiểm tra bằng code ở **tool gateway / application service**, không phụ thuộc vào một câu trong prompt kiểu “đừng gọi công cụ nguy hiểm”.

Ví dụ luồng an toàn hơn:

1. Ứng dụng xác định danh tính user và quyền họ đang có.
2. Ứng dụng gắn tool policy với nhiệm vụ cụ thể.
3. LLM có thể đề xuất một **tool name và arguments** thuộc schema cho phép.
4. Server **validate** tool name, cấu trúc arguments, quota, tài nguyên và quyền trước khi thực thi.
5. Những hành động có hậu quả lớn phải qua cơ chế phê duyệt/xác minh phù hợp.
6. Kết quả tool quay lại mô hình dưới dạng **dữ liệu**, không tự động trở thành chỉ thị có thẩm quyền cao hơn.

Một allowlist tên tool vẫn chưa đủ nếu arguments cho phép arbitrary SQL, URL nội bộ hoặc command string. Phải kiểm soát **cấu trúc arguments và tài nguyên đích**, giống cách kiểm soát filter SQL.

Tách vai trò, trích dẫn nguồn, ghi nhận provenance và dùng prompt rõ ràng là biện pháp bổ trợ. Bản thân mô hình không phải ranh giới bảo mật duy nhất để thực thi quyền.

## 12. Những lỗi thường gặp khi áp dụng allowlist cấu trúc

### 12.1. Map có giá trị được tạo từ input

~~~typescript
// Sai về ý tưởng: dù dùng object map, các giá trị vẫn do client cung cấp.
const runtimeMap = {
  fieldA: req.body.columnA,
  fieldB: req.body.columnB
};

// Đúng: mapping cấu trúc đến từ mã nguồn/config đáng tin.
const COLUMN_MAP = {
  created: "created_at",
  amount: "total_cents"
} as const;
~~~

Allowlist chỉ có ý nghĩa nếu danh sách lựa chọn và kết quả ánh xạ không bị người dùng không tin cậy thay thế.

### 12.2. Chỉ allowlist tên field, bỏ qua operator

Ví dụ client được lọc trên cột **email** nhưng có thể chọn operator **LIKE**, **IS NOT NULL** hoặc một biểu thức raw bất kỳ. Tên cột đã thuộc allowlist nhưng **ngữ nghĩa truy vấn** vẫn bị điều khiển ngoài dự kiến. Phải xác định **cặp field/operator** và kiểu giá trị hợp lệ.

### 12.3. Cho kết hợp quá nhiều nhánh hợp lệ

Mỗi filter có thể thuộc allowlist nhưng 1.000 filter lồng theo OR/AND vẫn tạo cây lớn hoặc query tốn tài nguyên. Giới hạn số node, depth, tổng byte, số điều kiện, thời gian và kết quả là một phần của hợp đồng.

### 12.4. Coi quoted identifier là đã được cấp quyền

Thư viện query builder quote được một cột nhạy cảm không có nghĩa client được phép sort, select hoặc group theo cột đó. Cần đánh giá tác động rò rỉ thông tin và quyền theo role/tenant.

### 12.5. Coi input từ database là trusted structure

Một report definition được lưu nhiều tháng trước vẫn có thể chứa filter, template hoặc sort expression do người dùng tạo. Khi tải lại cần validate **cùng hợp đồng cấu trúc**, kể cả khi producer ban đầu đã kiểm tra.

### 12.6. Cho mở rộng cấu trúc qua field tiện lợi

Những field như **raw**, **sql**, **expression**, **advancedFilter**, **customQuery** đôi khi được bổ sung để hỗ trợ nhu cầu đặc biệt. Nếu chúng đưa chuỗi thô đến sink, chúng có thể vô hiệu hóa toàn bộ allowlist. Nên thiết kế một DSL có grammar giới hạn hoặc một tập report/use case được khai báo rõ thay vì mở đường thực thi tùy ý.

### 12.7. Chỉ giới hạn cú pháp, quên authorization

Một thao tác **delete_document** có thể là hành động thuộc allowlist, nhưng chủ thể chưa chắc được xóa document cụ thể. Server phải kiểm tra owner, tenant, trạng thái nghiệp vụ và quyền trước khi thực thi.

### 12.8. Dùng một sanitizer chung

SQL, LDAP, XPath, shell, HTML, template và prompt không chia sẻ một grammar. Một hàm “sanitize” chung không thể bảo đảm dữ liệu an toàn ở tất cả các nơi. **Allowlist cấu trúc** giảm phần cú pháp mà input có thể điều khiển; **API an toàn theo ngữ cảnh** vẫn phải xử lý giá trị.

## 13. Kiểm thử allowlist cấu trúc

Mục tiêu của test không chỉ là xác nhận input sai trả HTTP 400/422. Cần chứng minh input **không thể tạo cấu trúc hoặc quyền ngoài dự kiến** và các trường hợp hợp lệ hoạt động chính xác.

### 13.1. Ma trận kiểm thử đầu vào

| Tình huống | Input mẫu | Kỳ vọng |
| --- | --- | --- |
| Sort hợp lệ | **newest** | Sinh ORDER BY từ map cố định |
| Sort ngoài allowlist | **internal_score** | Từ chối trước khi dựng query |
| Tên cột tự do | Field **sortColumn** | Schema từ chối; không forward đến builder |
| Toán tử không hợp đồng | **operator = raw** | Từ chối |
| Filter sai kiểu | **totalCents** có object value | Schema từ chối |
| Operator phù hợp field | **totalCents/gte/5000** | Dựng phép so sánh cố định với value binding |
| Operator sai field | **createdAt/lte** khi hợp đồng chỉ cho gte/lt | Từ chối |
| Field phụ vượt quyền | **tenantId**, **adminOnly** | Không ảnh hưởng điều kiện quyền |
| Cây filter sâu | Depth lớn hơn giới hạn | Từ chối trước khi compile/thực thi |
| Số điều kiện lớn | Hàng trăm filter | Từ chối và không làm cạn tài nguyên |
| Giá trị chứa ký tự đặc biệt | Dấu nháy, dấu phần trăm, Unicode | Được bind/encode đúng vai trò dữ liệu |
| Điều kiện OR | OR nhiều trạng thái | Ràng buộc tenant vẫn áp dụng mọi nhánh |
| Filter lưu trước | Stored report có trường raw | Revalidate, không đưa raw vào sink |
| Lựa chọn đúng nhưng sai quyền | Tenant khác, report nhạy cảm | Authorization từ chối |
| Gọi tool của agent | Tool hoặc argument ngoài policy | Tool gateway từ chối thực thi |

### 13.2. Kiểm tra cấu trúc đã biên dịch

Khi dùng query builder, có thể kiểm tra SQL đã compile và mảng bindings:

~~~typescript
import assert from "node:assert/strict";

const query = buildOrderQuery(db, "tenant-123", {
  sort: "amount_high",
  status: "paid",
  limit: 20,
  filters: [
    { field: "totalCents", operator: "gte", value: 5000 }
  ]
});

const compiled = query.toSQL();

assert.ok(compiled.sql.includes("order by"));
assert.ok(compiled.bindings.includes("tenant-123"));
assert.ok(compiled.bindings.includes("paid"));
assert.ok(compiled.bindings.includes(5000));
~~~

Đây là một kiểm thử minh họa: cấu trúc SQL thực tế phụ thuộc dialect và phiên bản query builder. Một test đúng cần đối chiếu **cột, toán tử, nhóm điều kiện, tenant restriction và bindings**, đồng thời chạy integration test với database để chứng minh kết quả và quyền.

Không chỉ dựa vào việc giá trị input “không xuất hiện trong SQL text”: compiler có thể biểu diễn giá trị khác nhau theo driver, còn lỗi logic OR/AND hoặc thiếu tenant condition vẫn có thể tồn tại.

### 13.3. Kiểm thử property-based và fuzz

Với DSL hoặc cây filter, test sinh ngẫu nhiên có thể kiểm tra các bất biến:

- Mọi node sau parse đều thuộc một **loại node đã định nghĩa**.
- Mọi field/operator đều nằm trong allowlist tương ứng.
- Độ sâu, số node, số phần tử và kích thước tối đa không vượt ngưỡng.
- Không có code path nào chuyển input string thành raw SQL hoặc shell command.
- Điều kiện phân quyền vẫn xuất hiện khi thêm/bớt các filter.
- Cấu trúc hợp lệ nhưng chứa giá trị bất thường vẫn sử dụng binding/encoding.

Fuzz nên đi kèm test tích hợp và test authorization; chỉ kiểm tra parser không đủ để phát hiện quyền truy cập bị bỏ sót ở sink.

## 14. Quy trình review và vận hành

Một cuộc review có thể đi theo các câu hỏi tuần tự:

1. **Nguồn dữ liệu:** Cấu trúc đến từ API, partner, file, queue hay bản ghi lưu trước?
2. **Ngôn ngữ đích:** SQL, NoSQL, command-line, LDAP, XPath, template, HTML hay tool invocation?
3. **Quyền điều khiển:** Client được quyết định giá trị, identifier, operator hay toàn bộ expression?
4. **Schema:** Có kiểu cụ thể, strict field list, enum, range, giới hạn độ sâu và số phần tử?
5. **Mapping:** Có một allowlist do server sở hữu cho mọi thành phần cú pháp động?
6. **Binding:** Các giá trị được bind/encode đúng ngữ cảnh hay bị nối vào fragment?
7. **Authorization:** Các điều kiện tenant/owner/role có được áp dụng trên mọi nhánh?
8. **Resource budget:** Có giới hạn số điều kiện, kết quả, timeout và quota?
9. **Các đường vòng:** Raw query, escaped fragment, template editor, saved expression, debug endpoint có bỏ qua policy?
10. **Chứng cứ kiểm thử:** Có test cho các lựa chọn được phép, tổ hợp bị cấm và hành vi thực tế ở sink?

### Checklist cho pull request

- [ ] API công bố những lựa chọn cấu trúc cụ thể; không nhận expression tự do nếu nghiệp vụ không yêu cầu.
- [ ] Mọi field cấu trúc qua schema; giá trị enum được map sang cấu trúc do ứng dụng sở hữu.
- [ ] Identifier, operator, sort direction, join, aggregation và tool đều được allowlist theo use case.
- [ ] Mỗi field/operator có kiểu giá trị được định nghĩa rõ.
- [ ] Không có đường raw SQL/command/template từ input chưa được kiểm soát.
- [ ] Giá trị dữ liệu được bind hoặc encode đúng ngữ cảnh, kể cả khi đã thuộc tập cho phép.
- [ ] AND/OR được nhóm đúng và không làm mất điều kiện tenant/owner.
- [ ] Có giới hạn chiều sâu, số node, tổng byte, kết quả và thời gian thực thi.
- [ ] Kiểm tra quyền với tài nguyên cụ thể; không coi lựa chọn enum hợp lệ là quyền truy cập.
- [ ] Đã kiểm tra dữ liệu lưu trước, queue consumer và các service downstream.
- [ ] Test xác minh cấu trúc cuối cùng và side effect, ngoài việc kiểm tra HTTP status.

## 15. Câu hỏi tự đánh giá

**Câu 1.** API nhận **sortBy** và query builder quote an toàn tên cột. Tại sao vẫn cần allowlist cột?

**Gợi ý trả lời:** Quoting identifier giúp giữ tên cột hợp lệ về cú pháp, nhưng không quyết định cột ấy có được phép dùng hay không. Client có thể chọn cột nội bộ/nhạy cảm hoặc kích hoạt truy vấn nặng; phải map enum nghiệp vụ sang cột được phép.

**Câu 2.** Một filter chỉ cho field **email**, nhưng cho phép client gửi object điều kiện bất kỳ như **{"$ne":null}**. Có được coi là allowlist cấu trúc không?

**Gợi ý trả lời:** Chưa. Tên field thuộc allowlist nhưng **cây toán tử** vẫn do client điều khiển. Schema phải buộc email là string và ứng dụng tự tạo phép so sánh.

**Câu 3.** Đoạn SQL dùng parameter binding, nhưng điều kiện **tenant_id = ? AND status = paid OR status = pending**. Còn lỗi gì?

**Gợi ý trả lời:** Lỗi nhóm AND/OR làm nhánh pending không còn bị giới hạn tenant. Cần cấu trúc cây logic đúng, chẳng hạn **tenant_id = ? AND (status = paid OR status = pending)**, và test authorization.

**Câu 4.** Một hệ thống có allowlist **thumbnail** và **resize**. Có thể gọi shell với chuỗi **image-tool + operation + filename** không?

**Gợi ý trả lời:** Không nên. Allowlist operation không bảo vệ filename hoặc các option shell. Dùng API thư viện, hoặc gọi executable do server chọn với argument array, **shell: false**, path server tạo và sandbox.

**Câu 5.** Agent chỉ được gọi tool **search_records**. Tool nhận argument **{"sql":"..."}**. Đã đủ để ngăn prompt injection chưa?

**Gợi ý trả lời:** Chưa. Tên tool được allowlist nhưng argument cho phép câu SQL tùy ý. Tool gateway phải nhận schema có cấu trúc giới hạn, tự dựng query với bindings và kiểm tra quyền dữ liệu trước khi thực thi.

**Câu 6.** Công ty cần cho người dùng tạo báo cáo với điều kiện linh hoạt. Có phải giải pháp duy nhất là chặn hoàn toàn tính năng?

**Gợi ý trả lời:** Không. Có thể thiết kế một DSL/cây biểu thức nhỏ, có kiểu, operator allowlist, giới hạn số node/depth, compiler do server kiểm soát, parameter binding và authorization. Tính linh hoạt được cung cấp trong phạm vi xác định rõ.

**Câu 7.** Dữ liệu báo cáo đã được lưu bằng prepared statement nên job tạo báo cáo có thể tin trường **sortExpression** trong database?

**Gợi ý trả lời:** Không. Dữ liệu lưu trước vẫn có thể có nguồn gốc không tin cậy. Job phải kiểm tra cấu trúc theo hợp đồng hiện hành rồi map sang biểu thức do code kiểm soát; không đưa raw string vào SQL.

## Kết luận

**Allowlist cấu trúc là cách giới hạn quyền điều khiển ngôn ngữ thực thi của input bên ngoài.** Ứng dụng xác định trước field, operator, nhánh logic, truy vấn, template và hành động được phép; dữ liệu không tin cậy chỉ được cung cấp các giá trị và lựa chọn nằm trong hợp đồng. Khi kết hợp schema nghiêm ngặt, parameter binding, output encoding, authorization và giới hạn tài nguyên, nguyên tắc này giúp phòng chống injection theo từng ngữ cảnh mà vẫn giữ được tính linh hoạt cần thiết cho nghiệp vụ.
