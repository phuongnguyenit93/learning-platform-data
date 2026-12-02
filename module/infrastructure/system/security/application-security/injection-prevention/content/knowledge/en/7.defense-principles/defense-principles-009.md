# Không dựa obfuscation: phòng chống injection bằng cơ chế an toàn, không bằng che giấu

> **Chương:** Nguyên tắc phòng thủ  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Đề bài:** Không dựa obfuscation – giải thích vì sao thay đổi hình thức biểu diễn, che giấu mã hoặc tên API không phải lớp phòng chống injection đáng tin cậy; hướng dẫn cách thiết kế và kiểm thử những cơ chế phòng vệ có thể xác minh.

## Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Phân biệt **obfuscation**, **encoding**, **encryption**, **canonicalization**, **validation** và **phòng vệ injection tại điểm tiêu thụ**.
2. Nhận diện giả định sai khi dùng URL khó đoán, JavaScript đã minify, đổi tên field, Base64 hoặc bộ lọc từ khóa để thay cho biện pháp bảo mật.
3. Giải thích vì sao dữ liệu có thể bị kiểm tra dưới một biểu diễn nhưng được bộ thông dịch xử lý theo biểu diễn khác.
4. Thiết kế truy vấn SQL/NoSQL, lệnh hệ điều hành, XPath, template, HTML và AI tool theo nguyên tắc **dữ liệu không được trở thành chỉ thị điều khiển**.
5. Xây dựng các bất biến bảo mật, lớp phòng vệ bổ sung và test để chứng minh ứng dụng không phụ thuộc vào việc đối phương thiếu thông tin.

## 1. Obfuscation là gì?

**Obfuscation** là làm cho mã, cấu trúc hoặc nội dung khó đọc, khó nhận biết hoặc khó phân tích hơn mà vẫn giữ chức năng mong muốn. Một số ví dụ:

- **Minify hoặc obfuscate JavaScript:** đổi tên biến thành `a`, `b`, rút gọn source hoặc làm phức tạp control flow.
- **Che giấu tên tài nguyên:** đặt route dài khó đoán, đổi tên field hoặc không hiển thị chức năng quản trị trong giao diện.
- **Thay biểu diễn dữ liệu:** dùng Base64, percent-encoding, Unicode escape, HTML entities hoặc cách ghép chuỗi khác nhau.
- **Làm rối câu chữ:** viết cùng nội dung theo cách gián tiếp, chia nhỏ hoặc dùng từ thay thế.

Những thao tác này có thể phục vụ một mục đích chính đáng: giảm kích thước bundle, bảo vệ một phần tài sản trí tuệ, truyền byte qua giao thức chỉ hỗ trợ text hoặc tăng chi phí phân tích. Chúng **không chứng minh** ứng dụng đã phân biệt dữ liệu với truy vấn, lệnh hay cú pháp thực thi.

Một API có thể bị gọi trực tiếp mà không đi qua JavaScript của website. Người gửi request có thể tự chọn giá trị của path, query, body, header, cookie hay file upload. Vì vậy, **server không thể dựa vào việc người dùng chưa biết tên field hoặc chưa nhìn thấy nút bấm**.

### Hai nghĩa cần tách biệt

| Tình huống | Bản chất | Điều cần nhớ |
|---|---|---|
| Nhà phát triển làm rối mã frontend | Làm mã khó đọc hơn | Không cấp quyền hoặc kiểm tra input ở server. |
| Nhà phát triển đổi tên endpoint | Giảm khả năng khám phá ngẫu nhiên | Endpoint vẫn cần xác thực và phân quyền. |
| Client gửi giá trị Base64 | Thay hình thức mang dữ liệu | Sau khi giải mã, giá trị vẫn không tin cậy. |
| Đối phương thay cách encode payload | Có thể khiến các tầng diễn giải khác nhau | Cần một hợp đồng parse/decode thống nhất. |
| Ứng dụng dùng HTTPS | Mã hóa đường truyền theo TLS | Không xác nhận nội dung client là hợp lệ hoặc được phép. |

**Encryption khác obfuscation.** Mã hóa bằng thuật toán mật mã và khóa được bảo vệ có thể tạo tính bí mật cho dữ liệu. Base64 hoặc đổi tên biến không có thuộc tính đó. Tuy nhiên, dữ liệu đã được TLS giải mã để đưa vào SQL hoặc shell vẫn phải qua những cơ chế chống injection riêng.

## 2. Tại sao không thể lấy che giấu làm ranh giới bảo mật?

Một cơ chế phòng vệ mạnh cần giữ được tính chất của nó dù đối phương biết quy tắc hoạt động. Đây là cách áp dụng nguyên tắc không phụ thuộc vào **security through obscurity** trong thiết kế hệ thống.

Ví dụ, giả sử chỉ nhân viên quản trị được phê duyệt đơn hàng. API hiện có đường dẫn:

```http
POST /api/ops/approve-9fb29a7 HTTP/1.1
Content-Type: application/json

{"orderId":"o-102","approved":true}
```

Nếu endpoint chỉ kiểm tra người gọi đã đăng nhập, một tài khoản bình thường biết được URL có thể thử gửi request trực tiếp. Tên route khó đoán **không xác định được ai có quyền duyệt đơn hàng**. Quyết định phải thực hiện phía server: xác minh danh tính, quyền phê duyệt, phạm vi cửa hàng/tài khoản và trạng thái đơn có thể chuyển đổi.

Có những hệ thống chủ động dùng **capability token** ngẫu nhiên, entropy cao, gắn với quyền giới hạn (chẳng hạn liên kết chia sẻ có thời hạn). Trong mô hình đó, tính khó đoán là thuộc tính được thiết kế của token, kết hợp với scope, thời hạn, thu hồi và kiểm soát rò rỉ. Nó khác với việc tùy tiện giấu một URL hay tên biến rồi coi như authorization.

Tương tự, ẩn stack trace hay hạn chế tiết lộ cấu trúc hệ thống có ích để giảm rò rỉ thông tin, nhưng những biện pháp đó **không sửa** một câu SQL đang ghép chuỗi từ input.

## 3. Mối liên hệ giữa obfuscation, canonicalization và injection

**Injection** xảy ra khi dữ liệu không tin cậy bị bộ thông dịch hiểu thành cấu trúc điều khiển. Điểm nguy hiểm nằm ở **cách ứng dụng sử dụng giá trị**, không phải mức độ khó đọc của giá trị lúc ban đầu.

```mermaid
flowchart TD
    A["Dữ liệu client / nguồn ngoài"] --> B["Encoding hoặc làm rối biểu diễn"]
    B --> C["Framework / parser / decoder"]
    C --> D["Giá trị ứng dụng thực sự sử dụng"]
    D --> E{"Đích tiêu thụ"}
    E --> F["Ghép SQL / shell / XPath / template: nguy cơ injection"]
    E --> G["Dùng tham số, biến, text node, API an toàn: giữ vai trò dữ liệu"]
```

Nếu middleware kiểm tra raw URL còn code ứng dụng sử dụng URL đã được percent-decode, **kiểm tra và sử dụng có thể diễn ra trên hai giá trị khác nhau**.

Ví dụ về một tên hợp lệ:

```text
Trong URL thô:     name=O%27Neil
Sau URL parsing:   name = O'Neil
```

Nếu hệ thống dựa vào việc raw URL không chứa dấu nháy, nó bỏ qua việc sau parse giá trị có dấu nháy. Cách xử lý đúng không phải cấm tên `O'Neil`; cần truyền nó vào SQL dưới dạng **tham số giá trị**.

### 3.1. Encoding không biến dữ liệu thành an toàn

Base64 là một định dạng biểu diễn byte, không phải bộ lọc bảo mật:

```js
const encoded = "TydOZWls";
const name = Buffer.from(encoded, "base64").toString("utf8");

console.log(name); // O'Neil
```

Nếu backend giải mã chuỗi này rồi nối `name` vào lệnh SQL, rủi ro vẫn tồn tại. Dù thay Base64 bằng percent-encoding, JSON escape hay HTML entities, bản chất tương tự: sau bước decode, dữ liệu vẫn có thể được dùng không an toàn.

### 3.2. Không decode lặp ngoài hợp đồng

Giả sử một chuỗi đi qua hai lớp xử lý:

```text
%252e%252e%252f  --decode 1-->  %2e%2e%2f
%2e%2e%2f       --decode 2-->  ../
```

Nếu tầng kiểm tra path chỉ nhìn sau lần decode thứ nhất, còn tầng truy cập tệp giải mã lần nữa, hai tầng đang hiểu khác nhau về đường dẫn. Đây là một dạng **canonicalization mismatch**.

Phòng vệ gồm: xác định tầng nào chịu trách nhiệm percent-decoding, không decode lặp ngoài yêu cầu giao thức, validate trên dạng thật sự được dùng và ràng buộc tài nguyên bằng API path/phân quyền. Không nên decode đệ quy mọi chuỗi “cho đến khi hết thay đổi”, vì điều đó có thể tự biến dữ liệu hợp lệ thành cú pháp mới.

### 3.3. Không tự ý xóa ký tự “nguy hiểm”

Các ký tự như `'`, `"`, `;`, `<`, `>` và dấu gạch chéo thường là **dữ liệu hợp lệ** trong tên người, bài viết, địa chỉ, văn bản kỹ thuật hoặc mã sản phẩm.

Cách làm kiểu `replaceAll("'", "")` có thể làm mất dữ liệu nhưng không bảo đảm an toàn ở SQL, HTML, shell, XPath hay template. Một bộ “sanitize mọi input” rất khó đúng vì **mỗi bộ thông dịch có ngôn ngữ và ngữ cảnh riêng**.

## 4. Vì sao blacklist từ khóa không giải quyết injection?

Mẫu code sau có vẻ đang phát hiện SQL nguy hiểm:

```ts
// Không phải biện pháp phòng ngừa SQL injection tin cậy.
function accepted(value: string): boolean {
  return !/(select|union|drop|insert)/i.test(value);
}
```

Nó có hai hạn chế quan trọng:

- **False positive:** tên sản phẩm “Select Edition” bị từ chối dù đó là nội dung văn bản hợp lệ.
- **Không chứng minh tính an toàn:** SQL có nhiều cấu trúc cú pháp, biểu diễn và cách xử lý ở các tầng. Dù danh sách từ khóa dài thêm, việc nối input vào query vẫn tạo ranh giới dữ liệu/cú pháp yếu.

Với HTML, chỉ chặn chuỗi `<script>` cũng không chứng minh một giá trị an toàn trong HTML attribute, URL hay DOM sink. Với shell, chỉ xóa dấu chấm phẩy không giải quyết toàn bộ ngữ nghĩa expansion và argument. Với prompt injection, chỉ lọc một cụm từ chỉ dẫn dễ bỏ sót các cách diễn đạt khác.

**Hướng tiếp cận đúng:** xác định **cấu trúc đầu vào hợp lệ**, sau đó đảm bảo input chỉ đi vào **vị trí dữ liệu** bằng API phù hợp với nơi tiêu thụ. Blacklist/WAF có thể là lớp phát hiện bổ sung, không nên là hàng rào duy nhất.

## 5. SQL injection: cấu trúc truy vấn không được phụ thuộc giá trị input

### 5.1. Mẫu nguy hiểm

```ts
const name = req.body.name;

// SQL bị ghép từ input; obfuscate nguồn hay encode tên không sửa lỗi.
const sql =
  "SELECT id FROM customers WHERE display_name = '" + name + "'";
const result = await db.query(sql);
```

Ngay cả khi `req.body.name` đã qua schema kiểm tra kiểu string hoặc độ dài, câu SQL trên vẫn ghép dữ liệu vào cú pháp.

### 5.2. Mẫu an toàn hơn

```ts
const name = validatedBody.name;

const result = await db.query(
  "SELECT id FROM customers WHERE display_name = $1",
  [name]
);
```

Ví dụ dùng PostgreSQL, `$1` là placeholder cho **giá trị**. Ký tự nháy hay từ khóa trong `name` vẫn chỉ là dữ liệu. Cấu trúc câu SQL do developer quyết định.

**Bất biến bảo mật:** thay đổi giá trị `name` không làm thay đổi cấu trúc SQL được gửi đi để thực thi.

### 5.3. Khi người dùng chọn tên cột hoặc hướng sắp xếp

Một số thành phần SQL như tên cột, tên bảng, hướng `ORDER BY` không được bind như giá trị bằng placeholder trong nhiều driver. Không nối trực tiếp `req.query.sort`; hãy chọn giữa các biểu thức **cố định**:

```ts
const ORDER_BY = {
  newest: "created_at DESC",
  oldest: "created_at ASC",
} as const;

type SortOption = keyof typeof ORDER_BY;

function parseSort(value: unknown): SortOption {
  if (value === "newest" || value === "oldest") {
    return value;
  }
  throw new Error("Unsupported sort");
}

// Hai câu SQL đều do ứng dụng xác định hoàn toàn.
const sort = parseSort(req.query.sort ?? "newest");
const sql = sort === "newest"
  ? "SELECT id FROM orders WHERE account_id = $1 ORDER BY created_at DESC LIMIT $2"
  : "SELECT id FROM orders WHERE account_id = $1 ORDER BY created_at ASC LIMIT $2";

const rows = await db.query(sql, [auth.accountId, 20]);
```

`auth.accountId` phải đến từ ngữ cảnh xác thực đã được kiểm chứng; backend còn cần xác minh quyền trên tài khoản/tài nguyên. Việc giấu tên cột hoặc gửi `sort` bằng Base64 không thay thế quy tắc allowlist này.

## 6. NoSQL: không để client tự chọn hình dạng query

Một API có thể mắc lỗi injection dù không sử dụng SQL:

```js
// Không an toàn: client kiểm soát trực tiếp cấu trúc filter.
const user = await users.findOne(req.body.filter);
```

Nếu database hiểu các object chứa toán tử truy vấn, người gửi có thể đưa cấu trúc không mong muốn vào bộ lọc. Việc đổi tên field `filter` hoặc mã hóa JSON không ngăn việc parser/backend cuối cùng sử dụng object đó làm query.

Hãy kiểm tra **schema field và kiểu dữ liệu** rồi dựng query bằng cấu trúc do server xác định:

```ts
import { z } from "zod";

const bodySchema = z.object({
  email: z.string().email().max(254),
}).strict();

const { email } = bodySchema.parse(req.body);
const user = await users.findOne({ email });
```

Trong ví dụ, `email` chỉ là string; không chấp nhận object hoặc operator tùy ý. Đây là một ví dụ schema đơn giản, chưa thay thế logic xác thực email hoặc quyền truy cập vào thông tin người dùng.

## 7. OS command injection: tránh shell, không giấu shell

Giả sử backend cần chuyển đổi ảnh và nhận tên file từ request:

```js
import { exec } from "node:child_process";

// Không an toàn nếu fileName đến từ client.
exec("image-tool --input " + fileName + " --output result.png");
```

Dù tên `image-tool` đã bị làm rối trong source, shell cuối cùng vẫn nhận câu lệnh có chứa chuỗi từ client.

**Ưu tiên** dùng thư viện xử lý ảnh không gọi shell. Khi cần chạy chương trình ngoài, có thể sử dụng API nhận executable và mảng argument:

```js
import { execFile } from "node:child_process";

// Các đường dẫn đã được server ánh xạ từ ID file có quyền truy cập.
// Không đưa tên đường dẫn do client tự khai vào đây.
const storedInput = "/srv/uploads/7b1a-input.png";
const storedOutput = "/srv/results/7b1a-output.png";

execFile(
  "/usr/local/bin/image-tool",
  ["--input", storedInput, "--output", storedOutput],
  { shell: false, timeout: 5000, maxBuffer: 1024 * 1024 },
  (error, stdout, stderr) => {
    // Xử lý lỗi và output theo chính sách của ứng dụng.
  }
);
```

Việc truyền mảng đối số giảm nguy cơ shell injection. Tuy nhiên, chương trình được gọi vẫn có thể diễn giải một đối số bắt đầu bằng `-` thành **option**, hoặc đọc/ghi file ngoài phạm vi mong muốn. Hãy kiểm soát ngữ nghĩa argument, dùng đường dẫn do server quản lý, giới hạn tài nguyên và chạy tiến trình với quyền tối thiểu.

**Bất biến:** input không thể thay tên executable, thêm thao tác shell hoặc đổi phạm vi file mà backend được phép xử lý.

## 8. LDAP/XPath và template: tách giá trị khỏi biểu thức

### 8.1. XPath/LDAP

Mẫu XPath sau nối input vào cấu trúc truy vấn:

```python
# Nguy hiểm: input có thể thay đổi cú pháp XPath.
xpath = "//user[@name='" + name + "']"
```

Thay vào đó, dùng API **bind biến** khi có, như XPath trong lxml:

```python
from lxml import etree

# root phải được lấy từ XML parser đã cấu hình an toàn.
select_user = etree.XPath(".//user[@name=$wanted_name]")
matching_nodes = select_user(root, wanted_name=name)
```

Ở đây `name` được đưa vào như giá trị biến. Nếu người dùng được quyền chọn tên thuộc tính hoặc XPath axis, thiết kế allowlist các biểu thức cố định thay vì nối ký tự tùy ý.

LDAP filter cũng có cú pháp riêng: ưu tiên API cho phép tham số hóa; khi không có, escape đúng quy tắc filter LDAP và giới hạn field được phép. Không dùng phép escape dành cho SQL hoặc HTML thay cho XPath/LDAP.

### 8.2. Server-side template injection

Nếu ứng dụng cho phép một chuỗi từ client trở thành **template source**, engine có thể diễn giải nội dung đó như biểu thức:

```js
// Không phù hợp khi message do người dùng gửi.
const html = templateEngine.compile(req.body.message)(context);
```

Cách phù hợp cho tính năng hiển thị lời nhắn là dùng template cố định và đưa nội dung người dùng vào **biến dữ liệu**:

```js
const html = renderTemplate("welcome-message", {
  message: validatedBody.message,
});
```

Với engine có autoescape, cần đảm bảo escape phù hợp với loại output. Nếu sản phẩm thật sự cho phép viết template, phải áp dụng sandbox, hạn chế ngôn ngữ/extension, quyền và tài nguyên theo yêu cầu – đây là một tính năng có mô hình rủi ro riêng.

## 9. XSS: mã hóa đầu ra theo ngữ cảnh, không xóa ký tự đầu vào

Một bình luận có thể chứa HTML markup hoặc ký tự đặc biệt. Nếu mục tiêu là **hiển thị văn bản**, tránh đưa chuỗi không tin cậy vào `innerHTML`:

```js
// Nguy hiểm nếu commentFromApi chưa được kiểm soát theo HTML context.
commentElement.innerHTML = commentFromApi;

// An toàn khi mục tiêu là hiển thị thuần văn bản.
commentElement.textContent = commentFromApi;
```

Một bộ lọc chỉ cấm `<script>` không giải quyết mọi ngữ cảnh HTML, attribute, URL và JavaScript. Khi chèn dữ liệu vào HTML template, cần **output encoding đúng context**; khi cho phép HTML giới hạn, dùng sanitizer đáng tin cậy theo chính sách. Không decode thêm sau bước sanitize theo cách thay đổi ý nghĩa cú pháp.

**Bất biến:** nội dung người dùng được phép hiển thị như văn bản không tự tạo ra element, thuộc tính hoặc script có khả năng thực thi.

## 10. Prompt injection: nội dung đã obfuscate vẫn là dữ liệu ngoài

Một AI agent có thể nhận nội dung từ chat, tài liệu, email hoặc website. Văn bản này có thể chứa câu lệnh cố chuyển mục tiêu của agent, đôi khi được viết vòng vo, chia nhỏ hoặc thay biểu diễn để né bộ lọc từ khóa.

Chỉ chặn một cụm cố định như `ignore previous instructions` không bảo đảm an toàn. Ngược lại, tài liệu học bảo mật có thể chứa đúng cụm đó như một ví dụ vô hại.

Phòng vệ có ý nghĩa hơn:

1. Xác định rõ **vai trò của chỉ thị hệ thống** và **dữ liệu nguồn ngoài** trong kiến trúc prompt.
2. Chỉ cấp công cụ và quyền truy cập cần thiết; backend kiểm tra quyền đối với từng hành động/tài nguyên.
3. Không cho văn bản chưa tin cậy tự tăng scope, thay policy, truy cập tài liệu bí mật hoặc gửi dữ liệu ra ngoài.
4. Xác thực tham số và đầu ra của tool trước khi thực hiện tác động thật; có bước xác nhận khi hành động nhạy cảm cần phê duyệt.
5. Kiểm thử tài liệu có chỉ dẫn trái nhiệm vụ, kể cả cách diễn đạt hoặc biểu diễn khác nhau.

Canonicalization hoặc decode chỉ giúp hệ thống **hiểu biểu diễn**, không biến tài liệu nguồn ngoài thành chỉ thị có thẩm quyền.

## 11. Phòng vệ nhiều lớp: obfuscation có thể hỗ trợ nhưng không quyết định

| Biện pháp | Giá trị thực tế | Giới hạn |
|---|---|---|
| Obfuscate/minify mã JS | Giảm dung lượng và đôi khi tăng chi phí phân tích | Không thay backend validation, auth hay kiểm soát query. |
| Đổi tên route/field | Giảm nhận diện ngẫu nhiên | Client vẫn có thể gửi request trực tiếp; cần authorization. |
| Giảm thông tin stack trace/error | Hạn chế rò rỉ chi tiết triển khai | Không sửa sink bị injection. |
| WAF/IDS | Phát hiện và giảm một số lưu lượng đáng ngờ | Có false positive/negative, phụ thuộc cách decode và luật nhận diện. |
| Rate limit và quota | Giảm lạm dụng/DoS và tác động của nhiều request | Một request hợp lệ về tần suất vẫn có thể mắc injection. |
| Logging/monitoring | Phát hiện, điều tra và cảnh báo | Là khả năng quan sát, không đảm bảo dữ liệu được dùng đúng cách. |
| HTTPS và quản lý secrets | Bảo vệ kênh truyền, khóa hoặc dữ liệu bí mật | Không tự kiểm tra nghiệp vụ hay cú pháp SQL/shell. |
| Parameterized query / API không qua shell / output encoding | Bảo vệ trực tiếp từng ngữ cảnh | Phải chọn đúng API và cấu hình phù hợp với sink. |

WAF và các kiểm soát quan sát có vai trò quan trọng trong **defense in depth**. Tuy vậy, thiết kế nên giả định đối phương biết rõ giao thức, route và cấu trúc payload: request vẫn phải được xử lý an toàn ở điểm tiêu thụ.

### Những bất biến cần được bảo đảm

| Nơi sử dụng dữ liệu | Bất biến bảo mật |
|---|---|
| SQL | Giá trị đầu vào không làm thay đổi cú pháp truy vấn do ứng dụng chọn. |
| NoSQL | Client không tự quyết định operator/filter ngoài hợp đồng được cấp phép. |
| Shell | Dữ liệu không thể trở thành thêm một lệnh hoặc option ngoài dự kiến. |
| XPath/LDAP | Giá trị tìm kiếm không trở thành biểu thức điều khiển. |
| Template | Dữ liệu không tự biến thành source template có quyền thực thi. |
| HTML/DOM | Text từ người dùng không tự biến thành DOM markup/script. |
| AI tool | Nội dung ngoài không tự cấp quyền hoặc thực hiện hành động ngoài phạm vi. |
| Authorization | Biết ID hoặc URL không tạo quyền truy cập tài nguyên. |

## 12. Ví dụ endpoint phòng vệ theo nguyên tắc trên

Giả sử API tìm kiếm đơn hàng chấp nhận tên khách hàng và thứ tự sắp xếp. Thiết kế này không cần giấu tên field hoặc cấm dấu nháy đơn.

```ts
import { z } from "zod";

const searchSchema = z.object({
  customerName: z.string().trim().min(1).max(120),
  sort: z.enum(["newest", "oldest"]).default("newest"),
}).strict();

type AuthContext = {
  accountId: string;
};

async function searchOrders(body: unknown, auth: AuthContext) {
  // auth phải đến từ session/token đã xác minh.
  // Server phải kiểm tra tài khoản trong phạm vi người gọi.
  const { customerName, sort } = searchSchema.parse(body);

  const sql = sort === "newest"
    ? "SELECT id, customer_name FROM orders WHERE account_id = $1 AND customer_name = $2 ORDER BY created_at DESC LIMIT $3"
    : "SELECT id, customer_name FROM orders WHERE account_id = $1 AND customer_name = $2 ORDER BY created_at ASC LIMIT $3";

  return db.query(sql, [auth.accountId, customerName, 50]);
}
```

Ý nghĩa:

- `customerName` có kiểu và độ dài rõ ràng; các ký tự hợp lệ trong tên được giữ lại.
- `sort` là enum; chỉ chọn giữa hai câu SQL do ứng dụng viết sẵn.
- `accountId` lấy từ danh tính đã xác minh và phải được kiểm tra quyền. Không cho client tự chọn account tùy ý.
- PostgreSQL bind `customerName` thành tham số `$2`, không ghép nó vào SQL.
- Dù caller biết toàn bộ mã endpoint và tên field, những ranh giới bảo mật vẫn phải đúng.

Đây là code minh họa, cần ghép với middleware xác thực, kết nối database, xử lý lỗi, giới hạn tài nguyên và chính sách phân quyền thực tế.

## 13. Bài thực hành nhận diện “an toàn giả”

Đội phát triển triển khai API:

```http
POST /api/orders/search HTTP/1.1
Content-Type: application/json

{
  "customerName": "O'Neil",
  "sort": "newest",
  "accountId": "account-123"
}
```

Họ áp dụng các biện pháp: đổi route thành URL dài khó đoán; minify JavaScript; cấm từ khóa `SELECT` và dấu nháy; Base64-encode `customerName` trên browser; backend decode rồi ghép vào SQL; lấy `accountId` trực tiếp từ body.

**Câu hỏi:**

1. Những biện pháp nào chỉ làm tăng độ khó khám phá chứ không bảo vệ điểm SQL?
2. Vì sao tên hợp lệ `O'Neil` không nên tự động bị xóa dấu nháy?
3. Sau khi decode Base64, truy vấn SQL có được bảo vệ thêm không?
4. Trường `sort` phải được kiểm tra và đưa vào câu lệnh thế nào?
5. Trường `accountId` đến từ đâu và cần kiểm tra quyền ra sao?
6. Có ích gì khi đặt WAF/rate limit nếu backend đã dùng parameterized query?

**Gợi ý giải:** thực thi authentication/authorization phía server, giới hạn field được client cung cấp, dùng tham số SQL cho tên, dùng enum/allowlist cho `sort`, lấy account từ ngữ cảnh đã xác thực, kiểm tra tài nguyên theo người gọi. WAF và rate limit vẫn hỗ trợ phát hiện/chặn lạm dụng, nhưng không thay các cơ chế ở source code.

## 14. Kiểm thử tính an toàn mà không dựa vào obfuscation

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Gọi API trực tiếp không qua UI | Server vẫn kiểm tra schema, danh tính và quyền. |
| Biết chính xác route hoặc tên field bí mật trước đây | Không thể thực hiện thao tác ngoài quyền. |
| Gửi dữ liệu hợp lệ có dấu nháy, dấu chấm phẩy | Lưu/tìm kiếm đúng giá trị; không thay câu truy vấn. |
| Gửi giá trị ở các biểu diễn hợp lệ khác nhau | Parse/decode nhất quán; các biện pháp ở sink vẫn áp dụng. |
| Gửi object vào field NoSQL yêu cầu string | Bị từ chối, không trở thành operator. |
| Gửi tham số sort không thuộc enum | Bị từ chối, không điều khiển `ORDER BY`. |
| Gửi tên file/argument đặc biệt | Không tạo thêm lệnh hoặc truy cập file ngoài phạm vi. |
| Gửi HTML trong bình luận | Render theo chính sách, không có DOM thực thi ngoài ý muốn. |
| Gửi ID tài nguyên của tài khoản khác | Không truy cập hay thay đổi dữ liệu trái quyền. |
| Tài liệu chứa chỉ dẫn cho AI tool | Công cụ vẫn tuân quyền của ứng dụng, không tự nâng quyền. |
| WAF có lỗi hoặc bị bypass trong môi trường test | Endpoint tiếp tục xử lý an toàn nhờ kiểm soát ở backend. |

Để kiểm thử hiệu quả, so sánh dữ liệu **raw, sau parser và tại sink** để tìm khác biệt giữa các tầng. Không chỉ kiểm tra HTTP status; hãy kiểm tra bản ghi, file, outbound request, nội dung render và những side effect khác. Với input hợp lệ có ký tự đặc biệt, cần đảm bảo ứng dụng **vẫn hoạt động đúng** thay vì chặn tất cả.

## 15. Checklist thiết kế và code review

- [ ] Không coi URL khó đoán, field khó đọc hoặc JS đã minify là lớp xác thực/phân quyền.
- [ ] Không coi Base64, URL encoding, HTML entities hay Unicode escapes là cơ chế chống injection.
- [ ] Parser/decoder có hợp đồng rõ và không giải mã thêm ngoài dự kiến.
- [ ] Có runtime schema validation phía server cho field, kiểu và giới hạn nghiệp vụ.
- [ ] Không dùng blacklist từ khóa hoặc xóa ký tự làm cơ chế chống injection chính.
- [ ] SQL sử dụng prepared statement/parameterized query; identifier được chọn từ allowlist.
- [ ] NoSQL filter/update được dựng từ field và operator do ứng dụng kiểm soát.
- [ ] Shell được tránh nếu có thư viện phù hợp; nếu cần chạy executable, tách argument và kiểm soát option/path.
- [ ] LDAP/XPath dùng bind biến hoặc escaping đúng cú pháp.
- [ ] Template engine chỉ diễn giải template do ứng dụng kiểm soát; dữ liệu đi vào biến.
- [ ] HTML dùng output encoding theo đúng ngữ cảnh, DOM text hoặc sanitizer đúng chính sách.
- [ ] AI agent giữ ranh giới giữa chỉ thị tin cậy và nội dung ngoài, hạn chế quyền tool.
- [ ] Xác thực và phân quyền thực hiện theo tài nguyên, không dựa vào thông tin tự khai của browser.
- [ ] WAF, giám sát, quota, ẩn lỗi được dùng để tăng lớp phòng vệ và giảm tác động.
- [ ] Kiểm thử cả payload có encoding khác nhau, dữ liệu hợp lệ có ký tự đặc biệt và tình huống vượt quyền.

## Ghi nhớ

**Không dựa obfuscation** nghĩa là ứng dụng vẫn phải an toàn khi đối phương biết tên API, cấu trúc request, hình thức encoding và cách xử lý dữ liệu. Những kỹ thuật che giấu hoặc làm rối có thể tăng công sức phân tích nhưng không giữ được ranh giới giữa **dữ liệu không tin cậy** và **lệnh, truy vấn, cú pháp thực thi**. Hãy đặt bảo vệ ở nơi dữ liệu được sử dụng: validation theo hợp đồng, kiểm tra quyền, parameterized query, API không qua shell, XPath có biến, template cố định, output encoding theo ngữ cảnh và kiểm soát quyền của AI tool.
