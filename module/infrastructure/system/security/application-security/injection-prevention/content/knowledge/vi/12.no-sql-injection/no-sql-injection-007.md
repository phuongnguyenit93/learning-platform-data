# NoSQL regex injection: khi biểu thức chính quy trở thành cú pháp truy vấn

Một chức năng tìm kiếm thường nhận chuỗi từ người dùng: tên khách hàng, tiêu đề sản phẩm, mã tài liệu hoặc từ khóa. Trong cơ sở dữ liệu NoSQL như MongoDB, lập trình viên có thể dùng toán tử **$regex** để tìm bản ghi phù hợp. Nếu chuỗi người dùng được coi là **biểu thức chính quy (regular expression)** thay vì **văn bản cần tìm**, các ký tự đặc biệt có thể làm thay đổi toàn bộ ý nghĩa truy vấn.

**NoSQL regex injection** là tình huống dữ liệu không tin cậy được đưa vào vị trí **cú pháp regex** hoặc một **cấu trúc truy vấn regex** mà không có kiểm soát phù hợp. Hậu quả có thể là khớp nhiều bản ghi hơn dự kiến, bỏ qua điều kiện tìm kiếm, dò thông tin, gây truy vấn nặng hoặc tạo biểu thức có thời gian xử lý rất lớn (**Regular Expression Denial of Service – ReDoS**).

Bài này thuộc chương **NoSQL injection** của module phòng chống injection. Trọng tâm là phân biệt regex-pattern injection với NoSQL operator injection, mô hình nguồn dữ liệu và sink, cách dùng MongoDB driver an toàn, giới hạn độ phức tạp, bảo vệ quyền theo tenant và kiểm thử theo ngữ cảnh. Nguyên tắc xuyên suốt vẫn là **giữ dữ liệu không tin cậy ở vai trò dữ liệu**, không trao quyền điều khiển truy vấn hay cú pháp thực thi nếu chức năng không yêu cầu.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Giải thích **$regex** trong MongoDB và khác biệt giữa tìm **chuỗi literal** với đánh giá **regex pattern**.
- Phân biệt **regex-pattern injection**, **NoSQL operator injection** và **ReDoS**, kể cả khi chúng cùng xuất phát từ JSON request.
- Thiết kế API chỉ nhận scalar string, kiểm tra độ dài, ký tự/encoding, quyền tenant và hạn mức kết quả.
- Escape ký tự regex khi nghiệp vụ là tìm chuỗi literal, hoặc dùng **exact match**, **prefix index** hay hệ thống search phù hợp thay vì regex tùy ý.
- Nhận biết các rủi ro khi truyền pattern/flags động cho **$regex**, **$regexMatch** hoặc thư viện **RegExp** trong ứng dụng.
- Kiểm thử input chứa dấu chấm, sao, neo, nhóm, lựa chọn, escape sequence, object chứa operator, chuỗi dài và dữ liệu cross-tenant.
- Kết hợp phòng vệ truy vấn với validation, authorization, timeout, quyền database tối thiểu và kiểm soát tải.

## 2. Regex là một ngôn ngữ, không chỉ là chuỗi văn bản

Regex có ngữ pháp riêng. Các ký tự như **.**, **\***, **+**, **?**, **^**, **$**, dấu ngoặc và dấu **|** có thể mang ý nghĩa cú pháp. Trong chức năng tìm kiếm tên, người dùng có thể chỉ muốn tra đúng các ký tự đó.

Ví dụ:

| Chuỗi người dùng gửi | Nếu được hiểu là văn bản literal | Nếu dùng trực tiếp như regex pattern |
| --- | --- | --- |
| **a.b** | Tìm chuỗi có dấu chấm giữa a và b | Dấu **.** có thể khớp ký tự bất kỳ |
| **a*** | Tìm đúng ký tự a kèm dấu sao | **\*** có thể lặp phần đứng trước |
| **^admin** | Tìm chuỗi có ký tự mũ ở đầu | **^** có thể là neo đầu chuỗi |
| **a|b** | Tìm chuỗi chứa dấu gạch đứng | **|** có thể tạo hai nhánh lựa chọn |
| **(test)** | Tìm cả dấu ngoặc | Ngoặc có thể tạo một nhóm biểu thức |
| **.*** | Tìm hai ký tự dấu chấm và dấu sao | Mẫu có thể khớp rất nhiều giá trị |

**Tình huống gây lỗi:** giao diện nói “Tìm tên chứa văn bản bạn nhập”, nhưng backend chuyển nguyên văn bản đó thành regex. Người dùng đang được cấp quyền điều khiển **ngôn ngữ truy vấn** ngoài hợp đồng.

Cần phân biệt:

- **Literal search:** người dùng nhập văn bản; mọi ký tự được hiểu theo nghĩa thông thường.
- **Regex search:** người dùng chủ ý nhập một biểu thức có grammar; sản phẩm phải thiết kế tính năng, chính sách, giới hạn và quyền riêng cho loại đầu vào này.
- **Database filter object:** người dùng gửi một object có thể chứa toán tử đặc biệt; đây là cấp điều khiển **cấu trúc truy vấn NoSQL** rộng hơn một regex pattern.

Ba kiểu dữ liệu này không nên dùng chung một trường API mơ hồ.

## 3. $regex trong MongoDB và hai dạng injection dễ nhầm

MongoDB có toán tử truy vấn **$regex**. Một filter do server định nghĩa có thể trông như sau:

~~~javascript
const filter = {
  displayName: {
    $regex: "^An"
  }
};
~~~

Mẫu **^An** tìm chuỗi bắt đầu bằng **An** theo ngữ nghĩa regex. Nếu pattern được ứng dụng xây dựng từ lựa chọn do server kiểm soát và văn bản đã được xử lý đúng, đây có thể là chức năng hợp lệ.

### 3.1. Regex-pattern injection: người dùng điều khiển pattern

~~~javascript
// KHÔNG AN TOÀN nếu nghiệp vụ chỉ yêu cầu tìm văn bản literal.
const filter = {
  displayName: { $regex: req.body.query }
};
~~~

Nếu người dùng nhập **.***, database có thể thực hiện một truy vấn rộng hơn rất nhiều so với việc tìm hai ký tự literal **.***. Nếu họ nhập mẫu nhiều nhánh, nhóm lặp hoặc neo, kết quả và chi phí xử lý có thể thay đổi.

**Điểm lỗi:** ứng dụng truyền dữ liệu văn bản đến **regex parser** mà không định nghĩa rõ ngôn ngữ được phép.

### 3.2. NoSQL operator injection: người dùng điều khiển filter object

~~~javascript
// KHÔNG AN TOÀN: nhận nguyên object filter từ HTTP request.
const filter = req.body.filter;
const rows = await collection.find(filter).toArray();
~~~

Nếu client tự gửi **$regex**, **$ne**, **$or** hoặc các operator khác, họ không chỉ điều khiển một pattern mà còn có thể quyết định **cây điều kiện**. Đây là NoSQL operator injection hoặc query-structure injection.

Ví dụ một object không nên chấp nhận nếu API quy định **email là string**:

~~~json
{
  "email": {
    "$regex": ".*"
  }
}
~~~

Cách phòng vệ là **schema yêu cầu email kiểu string**, sau đó **server tự tạo filter**. Không truyền nguyên request body vào **find()**, **update()** hay aggregation pipeline.

### 3.3. ReDoS: xử lý regex tiêu tốn tài nguyên

Một số mẫu regex có cấu trúc lặp lồng nhau có thể khiến bộ máy regex dùng rất nhiều bước xử lý với chuỗi không khớp. Ví dụ mang tính minh họa:

~~~text
Mẫu:
  ^(a+)+$

Dữ liệu cần kiểm tra:
  chuỗi gồm nhiều ký tự a rồi kết thúc bằng b
~~~

Với regex engine dùng backtracking, việc thử nhiều cách phân nhóm lặp có thể gây tăng thời gian xử lý bất thường. Cường độ phụ thuộc engine, pattern, input và giới hạn tài nguyên.

**Regex injection và ReDoS có liên hệ nhưng không đồng nhất:**

- Regex-pattern injection có thể khiến truy vấn sai ngữ nghĩa ngay cả khi pattern chạy nhanh.
- ReDoS có thể xảy ra khi ứng dụng dùng một pattern cố định nhưng thiết kế kém trên input do user kiểm soát.
- Một pattern do user điều khiển có thể gây cả hai.
- Một truy vấn regex không tận dụng index có thể rất nặng dù không có catastrophic backtracking.

Cần xác định **bộ máy nào thực thi regex**: JavaScript trong ứng dụng, MongoDB ở phía database, hoặc thư viện search khác. Giới hạn của một thành phần không tự động bảo vệ thành phần còn lại.

## 4. Dòng dữ liệu và ranh giới tin cậy

~~~mermaid
flowchart TD
    A["HTTP JSON, form, webhook,<br/>saved search hoặc message queue"] --> B["Kiểm tra kích thước và parse"]
    B --> C["Schema: chỉ nhận string,<br/>enum, độ dài và format"]
    C --> D["Xác thực danh tính, tenant,<br/>quyền xem dữ liệu"]
    D --> E{"Nghiệp vụ cần kiểu tìm kiếm nào?"}
    E --> F["Exact match: giá trị literal"]
    E --> G["Prefix / contains: xây pattern<br/>từ text đã escape"]
    E --> H["Regex nâng cao: grammar riêng<br/>và resource budget"]
    F --> I["Filter do server tạo<br/>không nhận operator tùy ý"]
    G --> I
    H --> I
    I --> J["MongoDB/search engine<br/>index, giới hạn kết quả, timeout"]
    J --> K["Kết quả giới hạn theo quyền<br/>encode đúng khi hiển thị"]
~~~

Đối với một yêu cầu tìm kiếm, cần trả lời:

1. Input là **văn bản literal** hay một **ngôn ngữ truy vấn** có cú pháp được công bố?
2. Có lớp nào decode, normalize hoặc nối input thành regex pattern sau khi validation?
3. Client có thể chọn **tên field**, **operator**, **flags**, **pipeline** hoặc **aggregation expression** không?
4. Điều kiện **tenant/owner** được dựng từ identity đáng tin cậy hay từ dữ liệu client khai báo?
5. Regex chạy ở **database** hay trong tiến trình ứng dụng, và có giới hạn chi phí thực thi không?

Lỗ hổng xuất hiện khi hai lớp diễn giải dữ liệu theo những hợp đồng khác nhau: API nhận text, nhưng query builder lại hiểu text là regex grammar; schema nhận object, nhưng driver lại hiểu object là MongoDB query operator.

## 5. Phòng vệ ưu tiên: không cần regex thì đừng dùng regex

Cách sửa tốt nhất không nhất thiết là một hàm escape; trước tiên hãy xét nghiệp vụ thật sự cần gì.

| Nhu cầu nghiệp vụ | Thiết kế ưu tiên | Vì sao |
| --- | --- | --- |
| Tìm chính xác một email/ID | Equality trên trường có index | Không cần grammar regex |
| Tìm đúng mã sản phẩm | Equality theo khóa chuẩn hóa có kiểm soát | Dễ kiểm tra kiểu và quyền |
| Tìm tên bắt đầu bằng chuỗi | Prefix search với index hoặc công cụ search thích hợp | Giới hạn ngữ nghĩa, có thể tối ưu |
| Tìm từ khóa trong mô tả dài | Full-text/search index được thiết kế cho search | Tránh tự tạo regex quét toàn bộ dữ liệu |
| Tìm gần đúng, sai chính tả | Search service có relevance/fuzzy query và quota | Regex không phải giải pháp tìm kiếm tổng quát |
| Cho admin dùng regex nâng cao | DSL/grammar giới hạn, role riêng và resource budget | Rõ quyền và chi phí, không mặc định mở toàn bộ regex |

Ví dụ tìm chính xác email:

~~~javascript
const input = emailSchema.parse(req.body);

// email là string, không phải filter object.
const account = await accounts.findOne({
  tenantId: authenticatedTenantId,
  email: input.email
});
~~~

Trong truy vấn này, giá trị **email** chỉ là dữ liệu so sánh; không có regex parser nào nhận input. Tuy nhiên, vẫn phải kiểm tra người gọi có quyền trên tenant và chức năng không làm lộ thông tin tài khoản ngoài phạm vi.

### Trường hợp cần tìm không phân biệt hoa/thường

Ưu tiên xác định **chính sách chuẩn hóa nhất quán** cho giá trị lưu và truy vấn, hoặc collation/search-index phù hợp. Không tùy tiện đổi chữ hoa/thường cho identifier có ngữ nghĩa phân biệt case.

Với tên hiển thị Unicode, việc normalize, bỏ dấu hay case folding có thể phức tạp; cần dùng cùng thuật toán/locale và chính sách khi tạo search key và xử lý query, đồng thời kiểm thử dữ liệu thực tế.

## 6. Escape regex literal khi phải dùng $regex

Nếu chức năng thực sự là **tìm văn bản**, nhưng backend dùng regex cho nhu cầu prefix hoặc contains, mọi ký tự regex đặc biệt trong input cần được xử lý như **literal text**.

Ý tưởng:

~~~text
Input:
  a.b

Ý nghĩa yêu cầu:
  tìm đúng ba ký tự a, dấu chấm, b

Regex cho tìm prefix:
  ^a\.b

Không phải:
  ^a.b
~~~

Một implementation JavaScript minh họa:

~~~javascript
// Danh sách metacharacter thường có ý nghĩa trong regex.
const REGEX_META = new Set([
  "\\", "^", "$", ".", "|", "?", "*", "+",
  "(", ")", "[", "]", "{", "}"
]);

function escapeRegexLiteral(value) {
  let output = "";
  for (const character of value) {
    output += REGEX_META.has(character)
      ? "\\" + character
      : character;
  }
  return output;
}

console.log(escapeRegexLiteral("a.b")); // a\.b
console.log(escapeRegexLiteral(".*"));  // \.\*
~~~

Hàm minh họa xử lý các ký tự regex metacharacter phổ biến khi chèn **văn bản literal** vào pattern thông thường. Với dialect hoặc flags đặc biệt của regex engine, cần dùng cơ chế literal-escaping đáng tin cậy cho **ngữ cảnh thực thi thực tế** hoặc tránh biểu thức tự do.

**Không nhầm các kiểu escape:**

- JSON escaping giúp JSON parser đọc đúng.
- HTML encoding giúp nội dung an toàn khi hiển thị ở HTML context.
- Regex literal escaping giữ ký tự dữ liệu không trở thành toán tử của regex.
- SQL parameter binding tách giá trị khỏi SQL text; nó không thay regex escaping.
- URI encoding phục vụ URL; nó không phải regex escaping.

Một chuỗi đã được JSON.parse hoặc một object đã được bind qua MongoDB driver vẫn có thể được MongoDB regex engine diễn giải như pattern nếu nó nằm trong **$regex**.

### 6.1. Neo prefix nên do server quyết định

Nếu nghiệp vụ là **tìm tên bắt đầu bằng từ khóa**, ứng dụng có thể tạo mẫu:

~~~javascript
const escaped = escapeRegexLiteral(validatedQuery);
const pattern = "^" + escaped;

// Mẫu có prefix anchor do server sở hữu.
// validatedQuery chỉ được xem là văn bản literal.
const filter = {
  tenantId: authenticatedTenantId,
  displayName: { $regex: pattern }
};
~~~

Người dùng không thể thay **^** bằng một cấu trúc khác; mọi ký tự thuộc phần người dùng nhập đã được escape. Điều kiện **tenantId** phải lấy từ ngữ cảnh đã kiểm tra quyền.

**Không bảo đảm hiệu năng chỉ nhờ có dấu ^:** MongoDB có thể tận dụng index hiệu quả hơn với một số mẫu prefix đơn giản, đặc biệt khi so khớp phân biệt hoa/thường, nhưng kết quả phụ thuộc loại index, collation, pattern, cardinality và kế hoạch truy vấn. Hãy kiểm tra bằng **explain**, đo thời gian thực và đặt timeout/quota phù hợp.

### 6.2. Khi nghiệp vụ là contains search

Pattern có dạng **escaped literal** nhưng không có neo prefix có thể buộc database kiểm tra nhiều giá trị hơn, nhất là với tập dữ liệu lớn. Nếu nhu cầu là substring search trên hàng triệu bản ghi, nên cân nhắc search index/ngram/full-text phù hợp.

**Truy vấn đúng ngữ nghĩa vẫn có thể là truy vấn tốn tài nguyên**. Regex escaping ngăn người dùng điều khiển cú pháp pattern, không đảm bảo query rẻ hoặc luôn dùng index.

## 7. Ví dụ TypeScript/Node.js với MongoDB driver và Zod

Giả sử API tìm khách hàng theo **tiền tố tên hiển thị**. Để đơn giản, ví dụ chỉ hỗ trợ **case-sensitive literal prefix search**; hệ thống thật có thể dùng một trường search key chuẩn hóa và index theo chính sách riêng.

Request:

~~~json
{
  "query": "An."
}
~~~

Ngữ nghĩa: tìm khách hàng có **displayName bắt đầu bằng ba ký tự literal An.**; dấu chấm không có ý nghĩa wildcard.

~~~typescript
import express from "express";
import { MongoClient } from "mongodb";
import { z } from "zod";

const app = express();
const client = new MongoClient(process.env.MONGODB_URI!);
const customers = client.db("app").collection("customers");

const searchSchema = z.object({
  query: z.string()
    .trim()
    .min(1)
    .max(60)
    .refine(
      (value) => Buffer.byteLength(value, "utf8") <= 180,
      { message: "query exceeds byte limit" }
    )
}).strict();

const REGEX_META = new Set([
  "\\", "^", "$", ".", "|", "?", "*", "+",
  "(", ")", "[", "]", "{", "}"
]);

function escapeRegexLiteral(value: string): string {
  let output = "";
  for (const character of value) {
    output += REGEX_META.has(character)
      ? "\\" + character
      : character;
  }
  return output;
}

// Minh họa: cần middleware authn/authz chạy trước route này.
app.post(
  "/api/customers/prefix-search",
  express.json({ limit: "8kb", strict: true }),
  async (req, res, next) => {
    const parsed = searchSchema.safeParse(req.body);
    if (!parsed.success) {
      return res.status(422).json({ error: "invalid_search_input" });
    }

    const tenantId = res.locals.tenantId as string | undefined;
    if (!tenantId) return res.sendStatus(401);

    const pattern = "^" + escapeRegexLiteral(parsed.data.query);

    try {
      const rows = await customers.find(
        {
          tenantId,
          displayName: { $regex: pattern }
        },
        {
          projection: { _id: 1, displayName: 1 },
          limit: 20,
          maxTimeMS: 500
        }
      ).toArray();

      return res.json({ items: rows });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

### 7.1. Những ranh giới được bảo vệ trong ví dụ

**Schema:** Chỉ nhận field **query** là string, không nhận object chứa operator. **.strict()** từ chối field lạ. **.trim()** là lựa chọn nghiệp vụ của endpoint; nếu khoảng trắng đầu/cuối có ý nghĩa đối với search, hợp đồng phải điều chỉnh.

**Độ dài:** **max(60)** trong JavaScript/Zod đo chiều dài theo đơn vị UTF-16, còn **Buffer.byteLength** đo byte UTF-8; đây là hai thước đo khác nhau. Hạn mức được chọn để hạn chế dữ liệu đầu vào, không thay thế việc kiểm soát query cost.

**Pattern:** Dấu **^** do server thêm; các metacharacter trong phần người dùng nhập được escape. **query=".*"** sẽ tìm tên bắt đầu bằng hai ký tự literal **.***, không mở rộng thành pattern khớp mọi tên.

**Filter:** Các key **tenantId**, **displayName** và toán tử **$regex** được viết cố định bởi server. Request không được gửi nguyên filter object.

**Authorization:** **tenantId** giả định lấy từ middleware đã xác thực và xác định quyền. Nếu user được phép xem nhiều tenant, backend cần kiểm tra tenant mục tiêu trước khi dùng, không tin tenantId do client khai báo.

**Tài nguyên:** **limit** giới hạn số kết quả và **maxTimeMS** đặt giới hạn thời gian xử lý cho database operation theo API driver; nó không phải cam kết mọi trường hợp đều bị hủy chính xác tại ngưỡng, và không thay thế index, rate limit hay kiểm soát concurrency.

**Quyền MongoDB:** Tài khoản DB nên có quyền tối thiểu, truy vấn chỉ projection những trường cần thiết. Nếu hệ thống có nhiều đường truy cập, mỗi đường phải giữ điều kiện tenant/owner.

### 7.2. Phạm vi và điều chưa triển khai

Đây là ví dụ mô tả kiến trúc, không phải dịch vụ production hoàn chỉnh. Nó chưa triển khai kết nối/pooling lifecycle, middleware xác thực, error handler, index, monitoring và cơ chế phân trang cho tập kết quả lớn.

Chức năng **case-sensitive prefix** là một quyết định rõ ràng, không mặc định đáp ứng mọi yêu cầu tìm kiếm ngôn ngữ tự nhiên. Một hệ thống lớn có thể cần search key chuẩn hóa, collation hoặc dịch vụ search chuyên dụng; hãy chọn theo ngữ nghĩa và khả năng index thực tế.

**Lưu ý đặc biệt:** Nếu API chuyển sang nhận regex nâng cao do user viết, không được giữ nguyên giả định rằng **escapeRegexLiteral** vừa nêu là bộ kiểm soát duy nhất. Khi đó contract, grammar, giới hạn thực thi và quyền phải được thiết kế lại.

## 8. Regex flags và sự khác biệt giữa các engine

Regex có thể có các tùy chọn ảnh hưởng đến cách khớp chuỗi. Trong MongoDB, **$options** có thể điều khiển những tính chất như phân biệt hoa/thường, xử lý nhiều dòng hoặc cách dấu chấm khớp newline. Không truyền nguyên **options** hoặc flags từ client nếu nghiệp vụ không cần.

Ví dụ không nên làm:

~~~javascript
// Client quyết định pattern lẫn flags.
const filter = {
  displayName: {
    $regex: req.body.pattern,
    $options: req.body.flags
  }
};
~~~

Nếu API chỉ hỗ trợ tìm prefix phân biệt hoa/thường, hãy giữ cấu trúc và flags cố định. Nếu cho phép chọn chế độ tìm kiếm, map một enum như **caseSensitive | caseInsensitive** sang cách xử lý đã kiểm soát, đồng thời đánh giá khả năng sử dụng index.

### 8.1. JavaScript RegExp và MongoDB regex không hoàn toàn giống nhau

MongoDB có thể sử dụng regex dialect và engine khác với JavaScript **RegExp**. Đặc biệt, syntax hỗ trợ, option và hành vi hiệu năng có thể khác giữa **PCRE2** phía database và JS regex engine trong Node.js.

Không nên:

1. Dùng JS **RegExp** kiểm tra rằng một pattern “trông hợp lệ”.
2. Gửi nguyên pattern ấy cho MongoDB.
3. Giả định hai engine sẽ diễn giải y hệt hoặc có độ phức tạp tương đương.

Nếu chỉ nhận văn bản literal, hãy **escape để tạo pattern theo dialect thực sự sử dụng** hoặc dùng equality/search API không cần regex. Nếu phải hỗ trợ regex nâng cao, cần thiết kế grammar và kiểm thử ở chính engine sẽ thực thi.

### 8.2. Case-insensitive regex và index

Một truy vấn prefix phân biệt hoa/thường có thể có cơ hội dùng index tốt hơn một mẫu không neo. Ngược lại, những truy vấn **$regex** với tùy chọn **i** không đơn giản tự tận dụng được mọi case-insensitive index/collation như equality query; hiệu quả phụ thuộc thiết kế index và engine.

Đừng tự động thêm **i** vào mọi pattern rồi coi lookup sẽ nhanh. Cần benchmark với dữ liệu thực, dùng **explain**, và cân nhắc một trường **searchKey** được tạo theo quy tắc chuẩn hóa thống nhất nếu nhu cầu tìm kiếm yêu cầu không phân biệt case.

### 8.3. Unicode, dấu kết hợp và chuẩn hóa

Hai chuỗi trông giống nhau có thể có biểu diễn Unicode khác nhau. Một regex prefix literal có thể không khớp nếu giá trị lưu và query được chuẩn hóa không nhất quán.

Nếu xây dựng search key, cần định nghĩa rõ:

- Có dùng Unicode normalization như NFC hay không.
- Có phân biệt chữ hoa/thường và dấu tiếng Việt không.
- Có trim hoặc gộp whitespace không.
- Dùng locale/collation nào.
- Chính sách có nhất quán giữa lúc ghi và lúc tìm kiếm hay không.

Không tự coi normalize Unicode, URL decoding hoặc lowercasing là “sanitizer chống injection”. Đây là quyết định về **ngữ nghĩa dữ liệu**, còn regex escaping và quyền truy vấn là các lớp khác.

## 9. Regex trong aggregation pipeline: $regexMatch

MongoDB còn hỗ trợ **$regexMatch** trong aggregation expression. Ví dụ một bước match có thể chứa biểu thức regex:

~~~javascript
const pipeline = [
  { $match: { tenantId: authenticatedTenantId } },
  {
    $match: {
      $expr: {
        $regexMatch: {
          input: "$displayName",
          regex: "^" + escapeRegexLiteral(validatedQuery)
        }
      }
    }
  },
  { $project: { _id: 1, displayName: 1 } },
  { $limit: 20 }
];
~~~

Trong ví dụ, **tên field**, các stage **$match**, **$expr**, **$regexMatch**, **$project**, **$limit** đều do code sở hữu. Client chỉ cung cấp văn bản sau khi đã validate và escape.

Tuy nhiên, pipeline kiểu này có thể tốn tài nguyên và không nhất thiết tận dụng index giống một filter prefix thông thường. Cần kiểm tra kế hoạch thực thi, thứ tự lọc, quota và quyền.

**Không bao giờ nhận nguyên aggregation pipeline từ request** để chạy trực tiếp nếu endpoint chỉ cung cấp một chức năng tìm kiếm cụ thể. Một pipeline tùy ý có thể thay đổi cả cấu trúc truy vấn, phép ghép dữ liệu, đầu ra và side effect tùy những operator database cho phép.

### 9.1. Biểu thức được lưu trong database

Một dashboard có thể lưu **savedSearch** với trường pattern/flags hoặc aggregation stages. Nếu record được người dùng tạo, nó vẫn là dữ liệu không tin cậy. Một worker về sau đọc record rồi dựng pipeline phải kiểm tra lại schema, quyền, grammar và giới hạn tài nguyên.

Đây là biến thể **second-order injection**: dữ liệu được lưu an toàn ở bước trước, nhưng đến khi được diễn giải như regex/query structure ở bước sau mới phát sinh rủi ro.

## 10. Regex injection và nguy cơ lạm dụng tài nguyên

### 10.1. Có ba loại chi phí riêng

| Loại chi phí | Nguyên nhân điển hình | Cách giảm |
| --- | --- | --- |
| Biên dịch pattern | Pattern phức tạp hoặc quá dài | Không nhận pattern tự do, giới hạn độ dài/grammar |
| Khớp pattern | Backtracking, lặp lồng nhau, input dài | Literal search, engine phù hợp, giới hạn kích thước và thời gian |
| Quét dữ liệu database | Regex không tận dụng index hoặc khớp rất rộng | Index/search phù hợp, tenant restriction, limit và timeout |

Một truy vấn khớp mọi bản ghi có thể gây lộ số lượng dữ liệu hoặc tạo tải lớn ngay cả khi pattern không có backtracking nguy hiểm. Ngược lại, một biểu thức khó có thể khiến tiến trình xử lý regex tốn CPU ngay cả khi kết quả không nhiều.

### 10.2. maxTimeMS không thay thế an toàn pattern

Ở MongoDB, **maxTimeMS** có thể đặt hạn mức thực thi operation theo cơ chế của server. Nhưng:

- Giới hạn không thay cho việc kiểm soát regex grammar và index.
- Thời gian bị tiêu tốn ở tầng Node.js **trước khi gọi database** không được MongoDB maxTimeMS kiểm soát.
- Nhiều request đồng thời có thể gây quá tải trước khi từng request tới ngưỡng.
- Timeout không khôi phục ngay toàn bộ tài nguyên đã bị tiêu thụ; cần giới hạn concurrency, connection pool, rate limit và giám sát.

Nếu ứng dụng tự chạy **new RegExp(userPattern).test(veryLongText)** trong event loop, một regex backtracking phức tạp có thể chặn event loop. Cần tránh user pattern tùy ý hoặc chọn engine/kiến trúc phù hợp cho sản phẩm regex chuyên dụng, không chỉ đặt database timeout.

### 10.3. Khi thật sự phải hỗ trợ regex do người dùng viết

Đối với chức năng chuyên biệt dành cho người dùng nâng cao, nên thiết kế như một **ngôn ngữ có kiểm soát**, không phải chỉ đổi tên field **query** thành **regex**:

1. Xác định ai có quyền sử dụng regex và trên những trường dữ liệu nào.
2. Định nghĩa dialect/grammar được hỗ trợ, flags được phép và hành vi Unicode.
3. Kiểm soát độ dài pattern, số nhóm, toán tử, nested quantifier, chiều sâu và các cấu trúc có chi phí không dự đoán được.
4. Xác thực bằng parser phù hợp với engine đích; không giả định kiểm tra qua một engine khác tương đương.
5. Xem xét engine có bảo đảm độ phức tạp tuyến tính như RE2 khi bài toán cho phép; lưu ý engine ấy có thể không hỗ trợ toàn bộ cú pháp PCRE.
6. Đặt hạn mức dữ liệu cần quét, số bản ghi, thời gian, concurrency và quota.
7. Tách quyền đọc dữ liệu, kiểm soát tenant/owner và log an toàn.
8. Test trên dữ liệu thực và input bất thường, đo tài nguyên chứ không chỉ kiểm tra cú pháp.

**Chú ý:** Dùng một engine an toàn hơn ở bước validate không làm MongoDB tự chuyển sang engine đó. Nếu pattern được đánh giá bởi MongoDB, cần bảo đảm cấu trúc và chi phí hợp lệ với chính môi trường thực thi MongoDB.

## 11. Operator injection không được giải quyết chỉ bằng regex escaping

Hãy xem endpoint này:

~~~javascript
// KHÔNG AN TOÀN: client tự quyết định toàn bộ cây filter.
const result = await customers.find(req.body.filter).toArray();
~~~

Dù một helper nào đó escape string chứa regex, client vẫn có thể gửi object với **$or**, **$ne**, **$exists** hoặc toán tử khác. Vấn đề nằm ở việc client được chọn **key và cấu trúc filter**, không chỉ nội dung pattern.

Thiết kế phù hợp:

~~~javascript
const input = searchSchema.parse(req.body);
const filter = {
  tenantId: authenticatedTenantId,
  displayName: {
    $regex: "^" + escapeRegexLiteral(input.query)
  }
};

const results = await customers
  .find(filter, { limit: 20 })
  .toArray();
~~~

Ở đây:

- Input bị buộc là một string theo schema.
- Client không có quyền thêm toán tử NoSQL.
- Các key trong filter là hằng số do developer định nghĩa.
- Tenant đến từ ngữ cảnh server.
- Pattern được dựng theo hợp đồng tìm literal prefix.

**Không dùng bộ lọc chỉ xóa các key bắt đầu bằng dấu $ rồi cho qua phần còn lại** như biện pháp duy nhất. Cấu trúc có thể lồng nhau, có nhiều operator và đường diễn giải khác nhau; tốt hơn là dựng object mới từ **các field được cho phép**.

### 11.1. Lỗi tương tự trong update/aggregation

Nếu backend truyền nguyên request vào **updateOne()**, **findOneAndUpdate()** hoặc một aggregation pipeline, client có thể điều khiển update operators, projection hoặc các stage mà nghiệp vụ không cho phép. Đây là lỗi cấu trúc NoSQL, không đơn thuần là regex injection.

Cần tạo update document và pipeline từ các field đã kiểm tra, đồng thời giới hạn quyền trên từng thao tác và loại bản ghi.

## 12. Authorization: regex an toàn vẫn có thể tìm sai dữ liệu

Một truy vấn được escape tốt nhưng thiếu tenant restriction vẫn có thể đọc dữ liệu ngoài quyền:

~~~javascript
// Không có regex injection nhưng thiếu ràng buộc tenant.
await customers.find({
  displayName: { $regex: "^" + escapedQuery }
}).toArray();
~~~

Đúng hướng:

~~~javascript
await customers.find({
  tenantId: authenticatedTenantId,
  displayName: { $regex: "^" + escapedQuery }
}).toArray();
~~~

Tùy nghiệp vụ, tenantId vẫn có thể chưa đủ; có thể cần kiểm tra role, owner, trạng thái bản ghi, field visibility và mục đích sử dụng.

Một anti-pattern đáng chú ý là tạo filter như sau:

~~~javascript
const filter = {
  tenantId: authenticatedTenantId,
  ...req.body.filter
};
~~~

Nếu request chứa **tenantId** trùng key, quá trình trải object có thể **ghi đè điều kiện tenant**. Đây là lỗi phân quyền/structural injection. Không dùng object spread với filter không tin cậy sau khi đặt restriction quan trọng.

### Dùng OR đúng ngữ nghĩa

Một tính năng tìm theo hai field có thể tạo:

~~~javascript
const filter = {
  tenantId: authenticatedTenantId,
  $or: [
    { displayName: { $regex: pattern } },
    { alias: { $regex: pattern } }
  ]
};
~~~

Cấu trúc này buộc tenant áp dụng cho cả hai nhánh OR trong cùng filter. Nếu một nhánh được thêm vào bằng cách sai hoặc client kiểm soát toàn bộ **$or**, cần kiểm tra lại rằng không nhánh nào vượt phạm vi quyền.

## 13. Đa tầng bảo vệ khi thiết kế API tìm kiếm

| Tầng | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Ingress | Chặn request quá lớn/chậm | JSON body limit, timeout, rate limit |
| Parser/schema | Xác nhận dữ liệu đúng hợp đồng | String, trim policy, length, enum, strict object |
| Chính sách truy vấn | Quyết định chính xác search mode | Exact, literal prefix, search index, regex advanced |
| Regex literal layer | Không biến text thành regex syntax | Escape metacharacter theo engine/context |
| NoSQL structure | Không cho client chọn operator/stage tùy ý | Filter object do server dựng |
| Authorization | Chỉ đọc đúng tập dữ liệu | Tenant/owner/role từ identity |
| Database/search engine | Giới hạn công việc | Index, limit, maxTimeMS, quota, connection pool |
| Logging/monitoring | Phát hiện tải và lỗi | Duration, timeout rate, request ID, không log secret |
| Downstream | Ngăn second-order và injection khác | Revalidate saved search, encode HTML khi render |

Không có một biện pháp nào thay thế các lớp còn lại. **Regex escaping** bảo vệ ngữ nghĩa của văn bản literal; **schema** ngăn operator object lọt vào; **authorization** xác định phạm vi dữ liệu; **giới hạn tài nguyên** giảm rủi ro DoS.

## 14. Những cách làm sai thường gặp

### 14.1. “Regex do client gửi đã là string nên an toàn”

String vẫn có thể là một ngôn ngữ biểu thức. Nếu backend chèn string vào **$regex**, database diễn giải nó thành pattern, chứ không nhất thiết thành văn bản literal.

### 14.2. “Đã parse JSON nên không thể NoSQL injection”

JSON parser xác nhận cú pháp JSON. Nó không cấm object chứa **$regex**, **$ne** hay **$or**, và cũng không xác định string có phải regex literal hay không.

### 14.3. “Chỉ cần giới hạn chiều dài pattern”

Một pattern ngắn vẫn có thể chứa lặp lồng nhau hoặc làm thay đổi ý nghĩa tìm kiếm. Giới hạn độ dài hữu ích, nhưng phải kết hợp grammar/escaping, query plan và timeout.

### 14.4. “Cấm dấu sao và dấu chấm là đủ”

Regex còn nhiều metacharacter và cú pháp khác. Blacklist một vài ký tự dễ bỏ sót và làm hỏng văn bản hợp lệ. Nếu cần literal search, escape đúng ngữ cảnh hoặc tránh regex.

### 14.5. “Thêm dấu ^ luôn làm query nhanh”

Không phải lúc nào cũng vậy. Prefix anchor có thể hỗ trợ một số tối ưu, nhưng index, collation, pattern, flags và điều kiện lọc đều ảnh hưởng. Phải đo query plan và tải thực tế.

### 14.6. “Chỉ cần maxTimeMS, không cần schema”

Timeout không sửa lỗi regex matching quá rộng, không giới hạn tài nguyên trước khi gọi database và không thay thế tenant restriction. Cần schema, quyền, kiểm soát tài nguyên và giám sát.

### 14.7. “Dùng JS RegExp kiểm tra rồi MongoDB chạy thì giống nhau”

Không thể giả định hai regex engine/dialect có cùng syntax, Unicode semantics và độ phức tạp. Hãy validate và test theo engine thực tế hoặc dùng API search không nhận regex tùy ý.

### 14.8. “Đã lưu pattern trong database thì nó đáng tin”

Một saved search có thể mang pattern/flags do user tạo từ trước. Khi job định kỳ sử dụng lại, vẫn phải kiểm tra schema, quyền, độ phức tạp và chế độ tìm kiếm. Đây là rủi ro second-order.

### 14.9. “Escape regex cũng ngăn được $or hoặc $ne”

Không. Regex escaping xử lý **ký tự của pattern**. NoSQL operator injection điều khiển **cây truy vấn**; phải xây filter từ cấu trúc đã được allowlist và đúng kiểu.

## 15. Kiểm thử NoSQL regex injection

Các test cần kiểm tra cả **ngữ nghĩa kết quả** và **tài nguyên tiêu thụ**. Hệ thống chặn một input bất thường không chứng minh rằng các input khác sẽ không làm sai kết quả hoặc vượt quyền.

### 15.1. Ma trận test đầu vào

| Trường hợp | Input | Kỳ vọng nếu API là literal prefix |
| --- | --- | --- |
| Chuỗi thường | **An** | Chỉ tìm tên bắt đầu bằng An |
| Dấu chấm | **a.b** | Dấu chấm được hiểu literal |
| Dấu sao | **a*** | Dấu sao được hiểu literal |
| Mẫu khớp rộng | **.*** | Không biến thành regex khớp mọi tên |
| Neo đầu/cuối | **^admin**, **end$** | Dấu ^ và $ thuộc phần dữ liệu |
| Nhóm/lựa chọn | **(test)**, **a|b** | Dấu ngoặc/gạch đứng là literal |
| Escape/backslash | Chuỗi chứa **\\** | Giữ đúng ký tự, không tạo cú pháp regex ngoài ý muốn |
| Object thay string | **{"$regex":".*"}** | Schema từ chối |
| Operator lạ | **{"$ne":null}** | Không đi vào filter |
| Flags tự do | **"i"**, **"m"** trong field không công bố | Schema từ chối; server quyết định mode |
| Chuỗi rỗng | **""** hoặc chỉ khoảng trắng | Từ chối theo contract |
| Chuỗi dài | Vượt byte/UTF-16 limit | Từ chối sớm |
| Unicode | Tiếng Việt, emoji, dấu kết hợp | Khớp theo policy Unicode/collation công bố |
| Hàng loạt request | Nhiều tìm kiếm nặng song song | Rate limit, quota, timeout phát huy tác dụng |
| Cross-tenant | Tên cùng tồn tại ở tenant A và B | Chỉ trả bản ghi tenant có quyền |
| Saved pattern | Search đã lưu chứa cú pháp cũ | Revalidate, không tự thực thi như regex advanced |
| Aggregation tự do | Request gửi pipeline/stage | Không chấp nhận ngoài use case |

### 15.2. Test helper escape regex

Một số test minh họa với JavaScript:

~~~javascript
import assert from "node:assert/strict";

assert.equal(escapeRegexLiteral("a.b"), "a\\.b");
assert.equal(escapeRegexLiteral(".*"), "\\.\\*");
assert.equal(escapeRegexLiteral("(x)|y"), "\\(x\\)\\|y");

// Ký tự regex được tìm như văn bản.
const literalPrefix = new RegExp("^" + escapeRegexLiteral("a.b"));

assert.equal(literalPrefix.test("a.b demo"), true);
assert.equal(literalPrefix.test("axb demo"), false);
~~~

Các test này kiểm tra ý định xử lý **literal prefix** với JavaScript RegExp. Khi truy vấn thực chạy trong MongoDB, vẫn cần **integration test trên MongoDB** để xác nhận parser, flags, index và kết quả thực tế theo dialect của server.

### 15.3. Test cross-tenant và logic OR

Chuẩn bị dữ liệu thử:

- Tenant A có khách hàng **An. Store**.
- Tenant B có khách hàng **An. Private**.
- Các bản ghi khác có tên gần giống nhưng không bắt đầu bằng chuỗi literal đã nhập.

Gọi endpoint bằng identity tenant A với **query = "An."**. Kiểm tra chỉ bản ghi thuộc A được trả và dấu chấm không khớp một ký tự bất kỳ. Lặp lại với cấu hình tìm hai field theo OR và xác minh không có nhánh nào bỏ qua điều kiện tenant.

### 15.4. Test hiệu năng và ReDoS

Đối với chức năng nhận regex nâng cao, cần test trong môi trường cô lập với các mẫu được thiết kế để làm lộ backtracking hoặc quét dữ liệu rộng, nhưng **không chạy thử nghiệm nặng trên hệ production**.

Đo các chỉ số:

- Thời gian parse/compile pattern.
- CPU và thời gian thực thi query.
- Số document examined so với returned.
- Tỷ lệ timeout, chờ connection và queue.
- Tác động khi nhiều request đồng thời.
- Lượng log/response có thể phình ra bởi truy vấn rộng.

Ngưỡng test phải phù hợp dataset và hạ tầng thực tế. Không khẳng định một pattern “an toàn” chỉ vì nó chạy nhanh trên dữ liệu mẫu nhỏ.

## 16. Checklist review pull request

- [ ] API quy định rõ **exact**, **literal prefix**, **contains**, hay **advanced regex**.
- [ ] Input được parse theo schema chặt; field tìm kiếm bắt buộc là string nếu hợp đồng yêu cầu string.
- [ ] Không truyền nguyên request/filter/aggregation pipeline không tin cậy vào MongoDB driver.
- [ ] Mọi operator, field, stage và search mode đều do server dựng hoặc chọn qua allowlist.
- [ ] Văn bản literal được escape đúng cho regex context, hoặc dùng equality/search API không cần regex.
- [ ] Regex flags/options không do client tùy ý quyết định.
- [ ] Có byte limit, độ dài, số điều kiện và giới hạn cấu trúc phù hợp.
- [ ] Tenant/owner/role được xác lập từ danh tính đáng tin cậy và áp dụng cho mọi nhánh.
- [ ] Query có index/plan phù hợp; có giới hạn số dòng, thời gian, rate limit và concurrency.
- [ ] Đã xét sự khác biệt giữa JavaScript RegExp và MongoDB regex engine.
- [ ] Nếu hỗ trợ advanced regex, có grammar/resource budget và test trên engine đích.
- [ ] Saved search và message từ queue được revalidate khi sử dụng lại.
- [ ] Test kiểm tra dấu chấm, sao, neo, backslash, object operator, Unicode, cross-tenant và timeout.
- [ ] Không log nguyên dữ liệu nhạy cảm hoặc trả lỗi database nội bộ cho client.

## 17. Câu hỏi tự đánh giá

**Câu 1.** API nhận **query = "a.b"** và đưa trực tiếp vào **$regex**. Vì sao có thể không đúng yêu cầu “tìm đúng văn bản a.b”?

**Trả lời:** Dấu chấm trong regex thường khớp ký tự bất kỳ. Nếu API là literal search, phải escape regex metacharacter hoặc dùng phương pháp tìm kiếm không cần regex.

**Câu 2.** Payload **{"email":{"$regex":".*"}}** đi vào một endpoint yêu cầu email string. Đây chỉ là vấn đề regex escaping không?

**Trả lời:** Không. Object chứa toán tử **$regex** đang điều khiển cấu trúc filter NoSQL. Cần schema từ chối object, rồi server tự xây query. Regex escaping chỉ xử lý phần văn bản pattern nếu có.

**Câu 3.** Tại sao **maxTimeMS** không đủ để giải quyết ReDoS?

**Trả lời:** maxTimeMS là giới hạn phía database theo khả năng của MongoDB; nó không sửa pattern xấu, không kiểm soát regex chạy ở tầng ứng dụng, không thay thế index/rate limit và không ngăn mọi kiểu quá tải đồng thời.

**Câu 4.** Một pattern đã được escape đúng, nhưng query không có điều kiện tenant. Có thể coi an toàn không?

**Trả lời:** Không. Nó có thể an toàn về regex grammar nhưng vẫn truy cập dữ liệu ngoài quyền. Phải kiểm tra authorization và thêm restriction theo tenant/owner.

**Câu 5.** Vì sao **/^prefix/** có thể dễ tối ưu hơn một regex tìm substring tùy ý, nhưng không nên khẳng định lúc nào cũng nhanh?

**Trả lời:** Một số trường hợp prefix neo đầu có thể tận dụng index, nhưng hiệu quả tùy index, collation, flags, độ chọn lọc và kế hoạch thực thi. Cần đo bằng explain và dataset thực tế.

**Câu 6.** Tại sao kiểm tra pattern bằng JavaScript RegExp rồi chạy trong MongoDB vẫn có rủi ro?

**Trả lời:** Hai engine/dialect có thể hỗ trợ grammar và đặc điểm hiệu năng khác nhau. Phải test/validate theo engine thực thi hoặc tránh cho input điều khiển regex grammar.

**Câu 7.** Một hệ thống cho phép người dùng lưu advanced regex hôm nay và job ngày mai chạy lại mà không kiểm tra. Vấn đề gì xảy ra?

**Trả lời:** Stored pattern vẫn là dữ liệu không tin cậy và có thể bị lạm dụng khi sử dụng lại. Đây là nguy cơ second-order injection và DoS; consumer phải kiểm tra lại schema, quyền, grammar và quota.

**Câu 8.** Nếu ứng dụng cần tìm chính xác mã khách hàng, tại sao dùng equality với index thường tốt hơn biến mã thành regex?

**Trả lời:** Equality phản ánh đúng ngữ nghĩa, không mở regex grammar, dễ tối ưu và tránh công việc kiểm tra pattern không cần thiết. Vẫn phải kiểm tra mã và quyền trên bản ghi.

## Kết luận

**NoSQL regex injection xuất hiện khi văn bản không tin cậy được trao vai trò điều khiển regex pattern hoặc cấu trúc NoSQL query.** Phòng vệ đúng bắt đầu từ việc chọn tính năng tìm kiếm tối thiểu: equality hoặc search API phù hợp nếu không cần regex; khi dùng regex để tìm literal, escape metacharacter và giữ flags, operator, field do server quyết định. Cùng lúc phải thực thi schema, authorization, giới hạn tài nguyên, index phù hợp và kiểm thử trên engine thực tế. Regex escaping giải quyết một ranh giới cú pháp, không thay thế NoSQL structural allowlist hay quyền truy cập dữ liệu.
