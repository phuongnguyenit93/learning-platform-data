# XQuery expression: hiểu biểu thức và ngăn XQuery injection

## 1. XQuery expression là gì?

**XQuery** là ngôn ngữ truy vấn và biến đổi dữ liệu có cấu trúc, đặc biệt là XML. XQuery được thiết kế để chọn node, lọc, sắp xếp, kết hợp và tạo kết quả mới từ tài liệu hoặc tập dữ liệu được biểu diễn theo **XQuery and XPath Data Model (XDM)**. Một chương trình XQuery gồm các **biểu thức (expressions)**; mỗi biểu thức được đánh giá trong một ngữ cảnh và tạo ra một *sequence* gồm không, một hoặc nhiều item.

Trong chương **XPath và XQuery** của mô-đun **Injection Prevention**, trọng tâm bảo mật là phân biệt:

- **Biểu thức XQuery:** mã mà engine phải phân tích cú pháp và thực thi, ví dụ `$u/role = "admin"` hoặc `for $u in ... return ...`.
- **Giá trị dữ liệu:** chuỗi, số, node hoặc sequence do người gọi cung cấp để biểu thức xử lý.
- **Ngữ cảnh thực thi:** tài liệu XML, namespace, external variables, các hàm có khả năng truy cập tài nguyên và quyền của ứng dụng.

Nếu dữ liệu từ HTTP request, file tải lên, API khác hoặc XML lưu trong hệ thống được **nối thành query source**, nó có thể thay đổi cấu trúc biểu thức. Đây là **XQuery injection**, cùng họ nguyên nhân với SQL injection, XPath injection, LDAP injection hay template injection: dữ liệu ít tin cậy bị diễn giải như **cú pháp có thẩm quyền**.

Ngược lại, nếu ứng dụng giữ query source cố định và **bind giá trị vào external variable**, chuỗi nhập vào vẫn là dữ liệu trong biểu thức, kể cả khi chứa dấu nháy, dấu ngoặc hoặc các từ khóa XQuery.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Đọc và giải thích các loại biểu thức XQuery thường gặp, đặc biệt là path expression, predicate, comparison, conditional và FLWOR.
2. Nhận biết điểm injection khi dữ liệu từ client bị nội suy vào query source, tên node, namespace, tên hàm hoặc biểu thức động.
3. Sử dụng external variables hoặc API binding của XQuery processor thay vì dựng literal bằng phép nối chuỗi.
4. Kiểm soát những lựa chọn cấu trúc không thể bind bằng enum và mapping phía server.
5. Giới hạn quyền đọc XML, resolver, module import, dynamic evaluation, thời gian thực thi và output.
6. Kiểm thử để chứng minh dữ liệu không trở thành code, đồng thời không lộ tài nguyên ngoài quyền.

## 2. XQuery đánh giá những loại biểu thức nào?

Giả sử ứng dụng có một tài liệu XML đơn giản. Các tên, ID và quyền dưới đây chỉ là dữ liệu giả để học cách truy vấn:

```xml
<users>
  <user>
    <id>u-100</id>
    <login>alice</login>
    <name>Alice</name>
    <role>viewer</role>
    <active>true</active>
  </user>
  <user>
    <id>u-200</id>
    <login>bob</login>
    <name>Bob</name>
    <role>editor</role>
    <active>true</active>
  </user>
</users>
```

### 2.1. Path expression và predicate

XQuery có thể sử dụng các biểu thức đường dẫn XPath để chọn node:

```xquery
/users/user
/users/user[role = "viewer"]
/users/user[active = "true"]/name
```

Trong biểu thức `/users/user[role = "viewer"]`, phần trong dấu `[...]` là **predicate** để lọc user. Nếu ứng dụng chèn raw input vào bên trong predicate, nó đang đưa dữ liệu vào một nơi có khả năng diễn giải các phép so sánh và toán tử logic.

Đường dẫn cũng có thể được dùng với descendant axis, attribute axis và function:

```xquery
/users/user[@enabled = "yes"]
/users/user/name/text()
count(/users/user)
```

Các biểu thức trên được định nghĩa bởi code; không nên cho caller tự gửi một chuỗi XPath/XQuery bất kỳ rồi thực thi dưới quyền service.

### 2.2. Sequence và atomic value

XQuery không chỉ trả một node duy nhất. Một biểu thức có thể trả *sequence* gồm nhiều item:

```xquery
("alice", "bob", "carol")
(1, 2, 3)
for $u in /users/user return string($u/login)
```

Các giá trị atomic phổ biến gồm `xs:string`, `xs:boolean`, `xs:integer`, `xs:decimal`, `xs:date` và `xs:dateTime`. Việc kiểm tra kiểu quan trọng vì một external variable được bind thành *sequence* hay node không tương đương một chuỗi tài khoản đơn lẻ.

Một số XQuery engine có quy tắc tự chuyển kiểu hoặc hàm mở rộng riêng. Khi hợp đồng API yêu cầu chuỗi ID, nên khai báo kiểu biến và bind đúng kiểu thay vì dựa vào chuyển kiểu ngầm.

### 2.3. FLWOR expression

**FLWOR** là mẫu biểu thức thường dùng để duyệt và biến đổi dữ liệu:

- `for`: duyệt từng item.
- `let`: đặt tên một giá trị hoặc sequence trung gian.
- `where`: lọc theo điều kiện.
- `order by`: sắp xếp kết quả.
- `return`: tạo sequence kết quả.

Ví dụ:

```xquery
for $u in /users/user
let $login := string($u/login)
where $u/active = "true"
order by $login ascending
return <account>
         <id>{string($u/id)}</id>
         <login>{$login}</login>
       </account>
```

Phần `<account>...` là **direct element constructor** của XQuery. Biểu thức trong `{...}` được đánh giá và chèn kết quả vào node mới. Khi dữ liệu được xây dựng như text node và serialize thành XML đúng cách, những ký tự như `<` và `&` được xử lý theo cú pháp XML; tuy nhiên không nên lấy XML output rồi chèn raw vào HTML/JavaScript mà bỏ qua encoding của sink tiếp theo.

### 2.4. Conditional, comparison và quantified expression

Một số biểu thức quan trọng khi review logic truy vấn:

```xquery
if (/users/user[login = "alice"])
then "found"
else "not-found"

some $u in /users/user satisfies ($u/role = "editor")
```

XQuery có **general comparison** (`=`, `!=`, `<`, `>` ...) và **value comparison** (`eq`, `ne`, `lt`, `gt` ...). General comparison có thể so khớp theo ngữ nghĩa sequence; value comparison hướng đến toán hạng atomic đơn. Khi một trường nghiệp vụ phải có đúng một giá trị, nên chuyển/kiểm tra kiểu theo hợp đồng thay vì để sự khác nhau về cardinality tạo kết quả bất ngờ.

Không phải mọi XPath expression đều có đầy đủ đặc tính của một chương trình XQuery, và không phải mọi processor hỗ trợ cùng phiên bản/tập extension. Hãy kiểm tra phiên bản XQuery/XPath và các tính năng được cấu hình trong runtime thực tế.

## 3. Cơ chế XQuery injection: dữ liệu biến thành query source

Giả sử API tìm user theo `login`. Mẫu code sau **không an toàn** vì xây câu XQuery bằng phép nối chuỗi:

```java
// KHÔNG AN TOÀN: ví dụ minh họa lỗi thiết kế.
String expression =
    "for $u in /users/user " +
    "where $u/login = '" + loginFromRequest + "' " +
    "return $u";

// xqueryCompiler.compile(expression) sẽ phân tích cả input thành code.
```

Dòng `loginFromRequest` vốn là dữ liệu. Nhưng sau phép nối, nó nằm trong literal do XQuery parser đọc trực tiếp. Với đầu vào chứa dấu nháy và cú pháp logic, query được tạo có thể mang ý nghĩa khác:

```text
Giá trị ví dụ trong môi trường test:
' or true() or 'x'='x

Cấu trúc sai sau khi nối:
where $u/login = '' or true() or 'x'='x'
```

Đoạn này chỉ dùng để nhìn thấy sự thay đổi cú pháp trong một **lab có dữ liệu giả**. Mức độ ảnh hưởng thực tế phụ thuộc query, XQuery processor, quyền và cách ứng dụng xử lý kết quả. Mấu chốt là: **chương trình thay vì dữ liệu đã trở thành đầu vào của compiler/parser**.

### Các vị trí thường có nguy cơ

| Vị trí trong XQuery | Anti-pattern | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Literal trong `where` | Ghép username vào `'...'` | Dấu nháy có thể thay đổi điều kiện. |
| Predicate `[...]` | Ghép raw filter | Thay đổi toán tử logic hoặc tập node. |
| Path expression | Ghép raw tên node/attribute | Truy cập node ngoài phạm vi hoặc gây lỗi. |
| `order by` | Ghép raw sort expression | Caller điều khiển biểu thức và chi phí query. |
| Tên hàm/namespace | Ghép raw QName hoặc import | Gọi nhầm hàm hoặc mở rộng bề mặt engine. |
| `doc()` / `collection()` | Nhận URI hoặc collection name tùy ý | Có thể đọc tài nguyên ngoài phạm vi nếu resolver/quyền cho phép. |
| Dynamic evaluation extension | Gọi `eval` với chuỗi của client | Dữ liệu trở thành **một chương trình XQuery mới**. |
| XML output | Nhúng output vào HTML raw | Có nguy cơ XSS độc lập với XQuery injection. |

**Lưu ý:** `doc($uri)` nhận biến URI **không nhất thiết là XQuery injection** nếu URI là một giá trị bind. Nhưng nếu caller được chọn URI mà engine có quyền đọc, nó vẫn tạo rủi ro **truy cập tài nguyên trái phép/SSRF/path traversal**. Phòng vệ phải xét thêm *quyền của hàm đích*, không chỉ cách bind biến.

## 4. Phòng vệ cốt lõi: query cố định và external variable binding

Đường an toàn là **giữ nguyên query source** và truyền giá trị qua API của XQuery processor:

```xquery
declare variable $requestedLogin as xs:string external;

for $u in /users/user
where string($u/login) eq $requestedLogin
return <account>
         <id>{string($u/id)}</id>
         <name>{string($u/name)}</name>
       </account>
```

Tại đây, `$requestedLogin` là **external variable** do ứng dụng bind trước khi evaluate. Nếu giá trị chứa `'`, `"`, `/`, `]` hoặc chuỗi giống XQuery, engine vẫn nhìn thấy một giá trị kiểu `xs:string` ở vị trí biến; giá trị đó **không được parse lại** thành một phần của chương trình.

### Quy trình an toàn

```mermaid
flowchart LR
    A["Client: raw login"] --> B["Parse / validate theo schema"]
    B --> C["Bind external variable với kiểu rõ ràng"]
    D["Query source cố định"] --> E["XQuery compiler / evaluator"]
    C --> E
    F["Nguồn XML được cho phép"] --> E
    E --> G["Kiểm tra quyền và giới hạn kết quả"]
    G --> H["Serialize / encode theo output sink"]
```

Có hai ranh giới khác nhau cần giữ:

1. **Từ ứng dụng sang XQuery:** giá trị được bind thay vì nối vào expression text.
2. **Từ XQuery sang tài nguyên:** query chỉ được đọc XML/collection/module được phép với quyền phù hợp.

Một cơ chế binding an toàn **không thay thế authorization**. Nếu query lọc theo `userId` nhưng không giới hạn tenant/owner, caller vẫn có thể đọc bản ghi của người khác bằng ID hợp lệ. Tương tự, binding không tự giới hạn các hàm hoặc URI mà query cố định có thể sử dụng.

## 5. Ví dụ Java với Saxon s9api: bind biến thay vì ghép chuỗi

Đây là ví dụ minh họa cách dùng một XQuery processor có **API external-variable binding**. Chọn Java/Saxon s9api để thấy rõ ràng ranh giới giữa query text và dữ liệu đầu vào. Phiên bản API và policy XML parser cần được xác minh theo dependency đang dùng trong dự án.

```java
import java.io.File;
import javax.xml.transform.stream.StreamSource;
import net.sf.saxon.s9api.*;

public final class SafeUserLookup {
    private static final String XQUERY = """
        declare variable $requestedLogin as xs:string external;

        for $u in /users/user
        where string($u/login) eq $requestedLogin
        return <account>
                 <id>{string($u/id)}</id>
                 <name>{string($u/name)}</name>
               </account>
        """;

    public static XdmValue search(String loginFromRequest)
            throws SaxonApiException {
        // Giới hạn dữ liệu theo hợp đồng trước khi evaluate.
        if (loginFromRequest == null
                || !loginFromRequest.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid login");
        }

        Processor processor = new Processor(false);
        XQueryCompiler compiler = processor.newXQueryCompiler();
        XQueryExecutable prepared = compiler.compile(XQUERY);

        // File nguồn cố định do ứng dụng quản lý.
        XdmNode doc = processor.newDocumentBuilder().build(
                new StreamSource(new File("/srv/app/data/users.xml")));

        XQueryEvaluator evaluator = prepared.load();
        evaluator.setContextItem(doc);
        evaluator.setExternalVariable(
                new QName("requestedLogin"),
                new XdmAtomicValue(loginFromRequest));

        return evaluator.evaluate();
    }
}
```

**Phân tích:**

- `XQUERY` là **hằng số** chứa toàn bộ code XQuery, không có phép nối `loginFromRequest` vào query source.
- `declare variable ... as xs:string external` đặt hợp đồng kiểu cho một giá trị từ bên ngoài.
- `setExternalVariable` truyền dữ liệu dưới dạng `XdmAtomicValue`. Kể cả nếu validation username được mở rộng để chấp nhận dấu nháy, ký tự đó vẫn không được biên dịch thành XQuery.
- File XML là đường dẫn server cố định, không do caller quyết định. Ví dụ giả định file này đáng tin cậy và được phân quyền. Nếu XML là input từ nguồn ít tin cậy, cần cấu hình parser an toàn với DTD/entity và giới hạn kích thước trước khi xây XDM.
- `XQueryExecutable` có thể được chuẩn bị cho một query cố định rồi dùng với evaluator/binding phù hợp; không compile lại một source được ghép theo từng request.

Mã minh họa không bao gồm kiểm soát kết quả theo tenant, giới hạn tốc độ, timeout của XQuery engine hoặc cấu hình resolver. Đối với hệ thống có nhiều người dùng, phải triển khai những lớp đó trong cùng đường xử lý thực tế.

### Tại sao “escape dấu nháy” không phải giải pháp ưu tiên?

XQuery có thể chứa string literal bằng dấu `'` hoặc `"`; một literal có thể biểu diễn dấu nháy cùng loại bằng cách lặp dấu nháy theo quy tắc ngôn ngữ. Dù vậy, tự nối chuỗi literal vẫn dễ sai khi có đường đi khác như QName, path, function call hoặc biểu thức động. **External-variable binding tách code khỏi dữ liệu theo cấu trúc của API**, nên đáng tin cậy và dễ kiểm thử hơn một hàm “escape XQuery” tự viết.

Nếu processor không hỗ trợ binding cho một tình huống, ưu tiên đổi API hoặc thiết kế lại câu query. Không tạo một bộ escape tổng quát rồi giả định nó đúng cho mọi vị trí.

## 6. Cấu trúc XQuery động: chỉ dùng enum và mapping đáng tin cậy

Binding dành cho **giá trị**, không dùng để thay **tên hàm, cú pháp `order by`, QName, axis hoặc cả một path expression**. Một ứng dụng báo cáo đôi khi cần cho người dùng chọn cột sắp xếp hoặc kiểu thống kê; lựa chọn đó là **ý định nghiệp vụ**, không phải quyền viết XQuery.

Ví dụ không an toàn:

```java
// KHÔNG AN TOÀN: sortExpression là raw XQuery từ client.
String query = "for $u in /users/user order by " +
               sortExpression + " return $u";
```

Thiết kế nên chọn một trong hai hướng:

**Hướng A — Viết query cố định có điều kiện trên biến enum.** Các nhánh đều là expression do server định nghĩa:

```xquery
declare variable $sortKey as xs:string external;

for $u in /users/user
order by
  (if ($sortKey eq "login")
   then lower-case(string($u/login))
   else lower-case(string($u/name))) ascending
return <user>
         <login>{string($u/login)}</login>
         <name>{string($u/name)}</name>
       </user>
```

Ứng dụng phải validate `$sortKey` chỉ nhận `"login"` hoặc `"name"` trước khi bind. Query trên không cấp quyền cho client gửi nguyên đoạn `order by`.

**Hướng B — Chọn trong một registry query source cố định.** Nếu chiều sort (`ascending`/`descending`) hoặc hình dạng kết quả cần thay đổi, service ánh xạ enum đã xác minh sang các **XQuery template hằng số** do lập trình viên viết sẵn. Dữ liệu dùng trong từng template vẫn được bind. Không cho client nhập expression rồi đưa vào registry dưới dạng “query name” tùy ý.

| Thành phần động | Cách làm phù hợp |
| --- | --- |
| Giá trị `login` hoặc `id` | External variable `xs:string` với binding. |
| Số kết quả tối đa | Validate số nguyên trong khoảng rồi bind `xs:integer`; có thể dùng `subsequence` theo ngữ nghĩa nghiệp vụ. |
| Chọn tên field | Enum nghiệp vụ → biểu thức XPath/XQuery cố định. |
| Chiều sắp xếp | Enum → chọn trong các query/nhánh do server định nghĩa. |
| Chọn namespace/element name | Registry QName đáng tin cậy, không nối raw QName. |
| Chọn tài liệu/collection | Ánh xạ ID tài nguyên sang URI/handle được phân quyền; giới hạn resolver. |
| Chọn module/function | Không cho client tự gửi import hoặc tên hàm thực thi. |

**Lưu ý về tên node/namespace:** XQuery dùng **QName**. Namespace prefix là một phần của ngữ cảnh tĩnh và không nhất thiết trùng với namespace URI thật. Một prefix do client nhập không thể được xem là tên field nghiệp vụ an toàn chỉ nhờ regex chữ/số. Hãy dùng namespace declaration và mapping ổn định phía server.

## 7. Dynamic evaluation và truy cập tài nguyên

### 7.1. Dynamic evaluation là ranh giới nguy hiểm

Nhiều XQuery processor cung cấp **hàm mở rộng** để đánh giá query string tại runtime (ví dụ một số hàm có tên `eval` trong hệ sinh thái sản phẩm). Đây không phải một API chung có cùng cú pháp trên mọi bản XQuery. Nếu caller có thể điều khiển source đưa vào hàm này, dữ liệu sẽ trở thành **một chương trình mới**.

```text
Không an toàn:

HTTP request (expression/rawQuery)
    → API service
    → query = input
    → engine dynamic-eval(query)
    → thực thi trong ngữ cảnh/quyền của service
```

Nguyên tắc phòng thủ:

- Không cung cấp endpoint “evaluate arbitrary XQuery” cho user thông thường.
- Dùng registry template đã duyệt nếu cần nhiều loại truy vấn.
- Tắt/giới hạn extension và host-language interop không cần thiết.
- Nếu thật sự cần chạy query do người dùng viết như một sản phẩm riêng, phải có môi trường cô lập, dataset/quyền theo từng user, resolver giới hạn, ngân sách CPU/bộ nhớ và chính sách audit riêng. Escape input không giải quyết được bài toán “người dùng được quyền viết code” này.

### 7.2. `doc()`, `collection()` và module import

Ngay cả source được compile cố định vẫn có thể nhận biến điều khiển URI:

```xquery
declare variable $targetUri as xs:string external;
doc($targetUri)//user
```

Trong trường hợp này, `$targetUri` vẫn là một **giá trị được bind**, nhưng dữ liệu đó quyết định **tài nguyên** mà engine sẽ truy cập. Nếu processor cho phép `file:`, `http:` hoặc đường dẫn nội bộ theo quyền service, đây có thể là lỗi truy cập tài nguyên, SSRF hoặc đọc file trái phép.

Đừng coi query an toàn chỉ vì đã bind biến. Thay vào đó, backend nhận một **ID tài nguyên**, kiểm tra quyền rồi ánh xạ nó tới nguồn dữ liệu cho phép. Hạn chế URI resolver, base URI, module resolver, file/network access và quyền hệ điều hành tùy công cụ. Ưu tiên truyền XDM context/handle tài liệu đáng tin cậy từ ứng dụng thay vì cho input quyết định URI trực tiếp.

### 7.3. XML parser và XXE là lớp rủi ro riêng

Dữ liệu XML đến từ file upload hoặc API đối tác có thể chứa DTD và entity. Nếu parser được cấu hình không an toàn, có thể phát sinh **XML External Entity (XXE)** hoặc tải tài nguyên ngoài ý muốn khi tạo cây XML trước khi XQuery chạy. Đây không phải XQuery injection nhưng thường cùng đường xử lý:

1. Giới hạn kích thước, độ sâu và số node XML.
2. Tắt DTD/external entities hoặc cấu hình resolver an toàn theo thư viện.
3. Hạn chế truy cập file/network của XML/XQuery processor.
4. Sau parse, kiểm tra schema và quyền dữ liệu trước khi query.
5. Giới hạn kết quả và tài nguyên của engine.

Không giả định việc bind biến XQuery sẽ bảo vệ bước XML parsing ở phía trước.

## 8. XQuery output, XML constructor và sink tiếp theo

Biểu thức `return` có thể tạo node XML mới:

```xquery
declare variable $displayName as xs:string external;

<profile>
  <name>{$displayName}</name>
</profile>
```

Khi engine xử lý biến như dữ liệu kiểu string và serialize thành XML, những ký tự cần escape trong text node sẽ được biểu diễn theo quy tắc XML. Nhưng kết quả có thể tiếp tục đi sang HTML template, JavaScript, SQL, log hoặc prompt LLM.

| Đích tiếp theo | Phòng vệ bổ sung |
| --- | --- |
| XML output | Dùng XDM node constructors/serializer phù hợp; không ghép raw markup từ input. |
| HTML text | Output encoding theo HTML text context hoặc gán `textContent`. |
| HTML attribute | Auto-escape/encoding cho attribute, quote và kiểm tra URL nếu là `href`. |
| SQL query | Bind parameters của database; XML escaping không chống SQLi. |
| Log | Tránh lộ PII/secret; xử lý ký tự điều khiển. |
| Prompt LLM | Giữ dữ liệu XML và kết quả tìm kiếm ở mức không tin cậy; giới hạn tool và quyền. |

**Tách hai lớp:** bảo vệ XQuery expression khỏi injection khi biên dịch/evaluate; bảo vệ dữ liệu được trả về ở *sink cuối cùng*. Một giá trị lưu trong XML hoặc được XQuery trả ra không tự trở nên an toàn cho mọi hệ thống khác.

## 9. Kiểm thử XQuery expression và injection prevention

Kiểm thử trên XML giả và processor dành cho development/QA. Mục tiêu không chỉ là query “không lỗi” mà là **query source không thay đổi theo giá trị đầu vào**, **binding giữ đúng kiểu**, tài nguyên và kết quả đều nằm trong phạm vi cho phép.

| Ca kiểm thử | Input/trạng thái | Kỳ vọng |
| --- | --- | --- |
| Login hợp lệ | `alice` | Trả đúng entry theo điều kiện và quyền. |
| Dấu nháy đơn | `O'Reilly` với schema cho phép | Biến `xs:string` chứa nguyên dấu nháy, không làm vỡ query source. |
| Chuỗi giống biểu thức | `' or true() or 'x'='x` | Nếu không hợp đồng thì từ chối; nếu cho phép thì chỉ là string, không thay đổi `where`. |
| Dấu nháy kép/ngoặc | `"])}` | Không đóng expression hoặc constructor khi bind. |
| Path-like text | `/users/user` | Không biến thành path expression. |
| Function-like text | `doc('file:///...')` | Không tự gọi `doc()` khi truyền như string. |
| Trường sort tùy ý | `sort=doc(...)` | Bị enum từ chối, không được compile vào `order by`. |
| Chọn namespace lạ | Prefix/URI không nằm trong registry | Không cho caller điều khiển namespace declaration. |
| Số lượng/kiểu biến | Array khi chỉ cho một login | Schema/binding từ chối kiểu hoặc cardinality sai. |
| Query trả nhiều entry | Dữ liệu test trùng login | Không mặc định lấy entry đầu tiên làm người dùng đã xác thực. |
| Tài nguyên ngoài quyền | ID tài liệu của tenant khác | Không được resolve/đọc khi chưa có quyền. |
| URI ngoài allowlist | `file:` hoặc `http:` từ caller | Bị chặn bởi policy trước resolver; không xuất phát request ra ngoài. |
| XML có DTD/entity | Tài liệu thử nghiệm không tin cậy | Parser xử lý theo chính sách chặn external entity/DTD. |
| Output chứa ký tự HTML | `<b>test</b>` dưới dạng giá trị text | XML serializer/HTML sink không tự biến nó thành thẻ ngoài ý định. |
| Dữ liệu second-order | Chuỗi lưu trong XML giống code XQuery | Khi đọc lại vẫn là dữ liệu, không đưa vào dynamic-eval. |
| Input lớn hoặc query tốn kém | Chuỗi dài, nhiều node hoặc result lớn | Bị giới hạn về kích thước, số kết quả và thời gian. |

### Unit test cho biến ngoài

Trong test có thể dùng một processor thật với query cố định và tài liệu XML in-memory. Thay giá trị external variable trong nhiều lần evaluate, rồi khẳng định **cùng một query text** được sử dụng; kết quả chỉ thay đổi theo so sánh dữ liệu. Ví dụ pseudocode:

```text
querySource = FIXED_XQUERY
values = ["alice", "O'Reilly", "' or true() or 'x'='x", "/users/user"]

for each value:
    evaluator = compiledQuery.load()
    evaluator.bindExternalVariable("requestedLogin", value)
    result = evaluator.evaluate(allowedXmlDocument)

    assert compiledSource == FIXED_XQUERY
    assert no new query/function/resource execution
    assert results satisfy authorization and expected equality semantics
```

Pseudocode chỉ giải thích tiêu chí. Với Java/Saxon s9api, cách kiểm tra thực tế là bind `QName`, gọi `evaluate` và so sánh node/kết quả trên fixture. Với quyền truy cập resource, test phải kiểm tra cấu hình resolver và effective privileges, không chỉ assert đầu ra rỗng.

## 10. Sai lầm phổ biến

- **“XQuery chỉ đọc XML nên không có injection.”** Query source vẫn là code; một số processor còn có extension, hàm truy cập URI và khả năng update tùy môi trường.
- **“Escape dấu nháy là đủ.”** XQuery có nhiều loại expression và ngữ cảnh như path, QName, function, namespace và dynamic evaluation.
- **“External variable bind được cả đoạn XPath.”** Biến mang giá trị XDM, không trở thành cú pháp path hoặc tên hàm.
- **“`doc($uri)` đã bind nên không cần kiểm soát URI.”** Binding ngăn query-source injection nhưng không cấp phép đọc tài nguyên.
- **“Dữ liệu XML đã được lưu thì đáng tin.”** Một chuỗi đã lưu có thể bị đưa lại vào query source ở bước sau (*second-order injection*).
- **“XQuery output tự an toàn cho HTML.”** XML escaping khác HTML/JS/URL encoding theo sink.
- **“Chỉ dựa vào validation regex cho input.”** Validation hữu ích nhưng không thay thế ranh giới binding.
- **“Processor sẽ tự ngăn mọi file/network access.”** Cần kiểm tra và cấu hình URI/module/XML resolvers theo nền tảng cụ thể.
- **“Không có quyền sửa dữ liệu thì không sao.”** Đọc dữ liệu trái quyền, enumeration và denial-of-service vẫn nghiêm trọng.
- **“Dùng library wrapper là mặc nhiên an toàn.”** Phải xem wrapper truyền giá trị qua external-variable binding hay nối chuỗi làm code.

## 11. Checklist khi review một tính năng XQuery

1. Có nơi nào build query source bằng cách nối dữ liệu từ HTTP, XML, database, file, API ngoài hoặc cấu hình ít tin cậy không?
2. Những giá trị lọc/login/id có được khai báo external variable với kiểu và cardinality phù hợp rồi bind qua processor API không?
3. Có cho client điều khiển toàn bộ expression, path, QName, tên hàm, namespace, sort expression hoặc module import không? Nếu cần lựa chọn, đã có enum/mapping chưa?
4. Có extension dynamic-eval hoặc host-language extension không cần thiết nào có thể nhận chuỗi từ client không?
5. Query có truy cập `doc()`, `collection()`, `unparsed-text()`, module import hoặc URI resolver không? Nguồn dữ liệu và URI đã được phân quyền/allowlist chưa?
6. Nếu XML đầu vào không đáng tin, parser đã giới hạn DTD/entity/file/network cùng kích thước tài liệu chưa?
7. Effective role, tenant boundary và quyền xem node/attribute có được kiểm tra độc lập với việc query có injection hay không?
8. Có giới hạn input, độ sâu tài liệu, số kết quả, thời gian, bộ nhớ, tần suất và concurrency không?
9. Output sẽ đi đến XML, HTML, SQL, template, log hay LLM? Mỗi sink đã được bảo vệ theo ngữ cảnh chưa?
10. Test đã chứng minh query source cố định khi input thay đổi, dữ liệu là variable binding và truy cập tài nguyên ngoài quyền bị chặn chưa?

**Nguyên tắc cốt lõi:** **XQuery expression là code, còn dữ liệu từ người dùng phải là dữ liệu**. Giữ query source cố định hoặc chọn từ các template đã duyệt; bind giá trị bằng external variables; giới hạn mọi lựa chọn cấu trúc, quyền truy cập tài liệu và extension của processor. Nhờ đó ứng dụng có thể khai thác sức mạnh của XQuery mà không biến input ít tin cậy thành lệnh truy vấn có thẩm quyền.
