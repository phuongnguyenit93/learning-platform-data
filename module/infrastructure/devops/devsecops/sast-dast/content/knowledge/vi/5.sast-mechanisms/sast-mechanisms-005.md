# Nguồn dữ liệu, điểm sử dụng nguy hiểm và hàm làm sạch trong phân tích taint

## 1. Vai trò của taint analysis trong SAST

Trong module **DEVSECOPS_SAST_DAST**, SAST (Static Application Security Testing) hỗ trợ tìm các điểm yếu bảo mật trong mã nguồn trước khi triển khai; DAST (Dynamic Application Security Testing) kiểm tra hành vi của ứng dụng khi chạy. Một cơ chế quan trọng của SAST là **taint analysis**: theo dõi dữ liệu từ nơi đi vào hệ thống, qua những phép gán hoặc biến đổi, đến thao tác có thể gây rủi ro.

Tên bài thuộc chương **Cơ chế SAST**. Sau khi học, người đọc có thể:

1. Phân biệt **source** (nguồn dữ liệu không đáng tin), **sink** (điểm sử dụng nhạy cảm), **sanitizer** (bước làm dữ liệu an toàn cho ngữ cảnh cụ thể) và **propagator** (bước lan truyền trạng thái tainted).
2. Vẽ được đường đi dữ liệu từ HTTP request, message hoặc file đến SQL, HTML, lệnh hệ điều hành, URL hay hệ thống tệp.
3. Giải thích khi nào *validation*, *encoding*, *parameterization* và *authorization* giúp xử lý một rủi ro, cũng như vì sao chúng không thay thế cho nhau.
4. Đọc, xác minh và phân loại cảnh báo từ công cụ như **Semgrep** và **CodeQL**, bao gồm **false positive** và giới hạn phân tích.
5. Liên hệ kết quả SAST với kiểm chứng DAST bằng **OWASP ZAP** trong môi trường được phép và thiết kế quy trình kiểm tra phù hợp trong CI/CD.

**Taint không có nghĩa dữ liệu chắc chắn chứa mã độc.** Trong một mô hình taint bảo mật, “tainted” thường có nghĩa *chưa có đủ bằng chứng để tin rằng giá trị an toàn khi đi vào thao tác đang xét*. Báo cáo taint flow là một **giả thuyết có căn cứ** cần đối chiếu với mã, ngữ cảnh và khả năng thực thi.

## 2. Bốn thành phần cần nhận diện trước tiên

| Thành phần | Câu hỏi kiểm tra | Ví dụ minh họa |
| --- | --- | --- |
| **Source** | Dữ liệu từ đâu tới, ai có thể kiểm soát? | `request.args.get("name")`, JSON body, WebSocket message, nội dung file upload |
| **Propagator** | Dữ liệu được sao chép hoặc biến đổi ra sao? | Gán biến, nối chuỗi, gọi hàm, đưa vào danh sách, truyền giữa các lớp |
| **Sanitizer / barrier** | Bước nào bảo đảm dữ liệu đáp ứng đúng yêu cầu an toàn tại sink? | Truy vấn có tham số, HTML escaping đúng ngữ cảnh, định dạng ID được kiểm tra cùng quyền truy cập |
| **Sink** | Thao tác nào có thể diễn giải dữ liệu thành mã lệnh, đường dẫn, URL hoặc nội dung nguy hiểm? | Thực thi SQL, shell, xuất HTML, truy cập file, gửi HTTP đến host do client chọn |

Ví dụ đường đi đơn giản:

~~~mermaid
flowchart LR
    A["HTTP query: name"] --> B["Source: request.args"]
    B --> C["Propagator: nối chuỗi"]
    C --> D{"Đã xử lý đúng ngữ cảnh?"}
    D -->|Chưa| E["Sink: SQL execute"]
    D -->|Có| F["Truy vấn tham số hóa"]
~~~

Hai đường đi có thể dẫn đến cùng một lệnh `execute`; **cách xây dựng câu truy vấn** mới quyết định có rủi ro SQL injection hay không. Vì vậy, quy tắc chỉ tìm sự xuất hiện của hàm `execute` thường gây nhiễu. Phân tích taint tìm mối quan hệ giữa nguồn dữ liệu và **đối số nhạy cảm** của thao tác.

### 2.1. Source phụ thuộc mô hình tin cậy

Các nguồn thường được đánh dấu *không đáng tin*:

- **HTTP:** path parameter, query string, form data, JSON body, header, cookie.
- **API khác:** GraphQL arguments/variables; WebSocket message; gRPC request fields/metadata.
- **Tệp và luồng:** file upload, nội dung tệp nhập khẩu, dữ liệu đọc từ pipe, hàng đợi hoặc message broker.
- **Dịch vụ khác:** webhook, response của bên thứ ba và bản ghi database từng được ghi từ nguồn người dùng.
- **Cấu hình có thể thay đổi:** biến môi trường, file cấu hình, giá trị trong kho dữ liệu, khi người ít quyền hơn có thể chỉnh sửa.

Không phải mọi giá trị từ database hoặc biến môi trường đều tự động đáng tin. **Nguồn phụ thuộc ranh giới tin cậy**: ai ghi được giá trị, giá trị đã được kiểm tra bằng điều kiện nào và có được kiểm tra lại trước khi sử dụng hay không.

Trong một số mô hình riêng như **privacy taint**, “source” lại có nghĩa **dữ liệu nhạy cảm** (token, thông tin cá nhân) cần ngăn chảy ra log, telemetry hoặc dịch vụ không được phép. Mục tiêu khi đó là **ngăn rò rỉ bí mật**, khác với luồng dữ liệu không đáng tin dẫn đến injection. Phải đọc mô tả rule để biết loại taint đang được theo dõi.

### 2.2. Sink phụ thuộc ngữ cảnh sử dụng

Một giá trị đầu vào có thể an toàn khi in dạng văn bản thuần nhưng nguy hiểm nếu được chèn vào câu SQL, dòng lệnh shell hoặc HTML mà không có biện pháp phù hợp:

| Sink / ngữ cảnh | Rủi ro điển hình | Điều cần xem xét |
| --- | --- | --- |
| **SQL execution** | SQL injection | Query có ghép đầu vào vào cú pháp SQL không? Có prepared statement/parameterized query đúng cách không? |
| **Shell/OS command** | Command injection, argument/option injection | Có gọi qua shell không? Dữ liệu có được phép trở thành option hoặc tên chương trình? |
| **HTML/DOM output** | Cross-site scripting (XSS) | Dữ liệu xuất ở text node, thuộc tính, URL, JavaScript string hay HTML thô? |
| **File operation** | Path traversal, đọc/ghi nhầm tài nguyên | Dữ liệu có quyết định đường dẫn, có chuẩn hóa/cô lập thư mục và kiểm soát symlink không? |
| **HTTP client / URL fetch** | Server-side request forgery (SSRF) | Client có kiểm soát scheme, host, redirect, DNS hoặc địa chỉ IP đích không? |
| **Template/deserialization** | Template injection, thực thi hành vi ngoài dự kiến | Có diễn giải chuỗi như cú pháp template hoặc object không an toàn không? |
| **Log** | Log forging, rò rỉ secret | Giá trị có làm sai lệch log hoặc chứa token/PII cần che không? |
| **Business operation** | Bỏ qua phân quyền, lạm dụng logic | Giá trị định danh có bị sử dụng để truy cập đối tượng ngoài quyền không? |

**Sink không đồng nghĩa lỗ hổng.** Ví dụ `cursor.execute` thường là API hợp lệ; rủi ro xuất hiện khi **đối số câu truy vấn** được tạo từ dữ liệu không đáng tin theo cách biến nó thành cú pháp SQL. Với BOLA/IDOR, nguồn là ID đối tượng nhưng biện pháp cần có là **kiểm tra quyền của chủ thể trên đối tượng đó**, chứ không chỉ escape ký tự.

## 3. Dòng dữ liệu lan truyền như thế nào?

Xét mã Python đơn giản:

~~~python
from flask import request

raw_name = request.args.get("name", "")  # SOURCE
name = raw_name.strip()                  # giá trị vẫn do client kiểm soát
search_term = "%" + name + "%"         # truyền taint qua nối chuỗi
sql = "SELECT * FROM items WHERE name LIKE '" + search_term + "'"
cursor.execute(sql)                     # SINK: đối số câu SQL
~~~

Đường đi:

~~~text
request.args["name"]
    -> raw_name
    -> name = raw_name.strip()
    -> search_term = "%" + name + "%"
    -> sql = ... + search_term + ...
    -> cursor.execute(sql)
~~~

**`strip()` không phải sanitizer cho SQL injection**: nó chỉ bỏ ký tự khoảng trắng ở đầu/cuối. `lower()`, `replace()` hoặc việc đổi encoding cũng không mặc nhiên loại bỏ rủi ro. Một phép biến đổi có thể giảm khả năng gặp payload nhất định nhưng không thiết lập tính an toàn đối với mọi cú pháp mà sink có thể diễn giải.

### 3.1. Những dạng propagation thường gặp

| Tình huống | Ví dụ | Vấn đề cho engine phân tích |
| --- | --- | --- |
| Gán biến | `b = a` | Taint truyền từ `a` sang `b` |
| Nối/định dạng chuỗi | `q = "..." + a` | Chỉ cần một phần không đáng tin có thể làm chuỗi đầu ra tainted |
| Hàm trung gian | `q = build_query(a)` | Cần biết dữ liệu đi qua input/output hàm |
| Object / collection | `payload["name"] = a` | Cần theo dõi trường/phần tử chứ không chỉ biến gốc |
| Trả về và callback | `return a`, async handler | Phải xét luồng qua các phạm vi thực thi |
| Serialization | JSON encode/decode | Tính không đáng tin thường vẫn tồn tại sau mã hóa và parse |
| Cơ sở dữ liệu | Ghi vào DB rồi đọc lại | Có thể thành **second-order injection** ở một luồng khác |
| Chuyển service | Queue, RPC, HTTP nội bộ | Có thể cần truy vết liên dịch vụ mà rule cục bộ không tự làm được |

Một công cụ có thể theo dõi nội bộ một hàm, nhiều hàm, một file hoặc cả chương trình tùy **engine, ngôn ngữ, cấu hình và mô hình thư viện**. Không nên mặc định phân tích taint luôn xuyên qua database, network hay mọi thư viện bên thứ ba.

### 3.2. Taint của một giá trị không phải lúc nào cũng làm nhiễm toàn bộ object

~~~python
user = {
    "id": request.args.get("id"),  # không đáng tin
    "role": "viewer"                # hằng do server kiểm soát
}
~~~

Một công cụ phân tích *field-sensitive* có thể phân biệt `user["id"]` với `user["role"]`; công cụ kém chi tiết hơn có thể đánh dấu cả `user`. Đây là một lý do phổ biến cho khác biệt giữa các báo cáo.

Tương tự, phân tích *path-sensitive* có thể nhận biết những nhánh chỉ xảy ra sau điều kiện cụ thể, trong khi phân tích kém nhạy theo đường đi có thể gộp nhiều nhánh, tạo cảnh báo trên một luồng không thực sự khả thi. Mức hỗ trợ có thể khác nhau giữa Semgrep, CodeQL và từng loại truy vấn.

## 4. Sanitize, validate, encode và parameterize: chọn đúng biện pháp

Từ **sanitizer** trong công cụ SAST là tên gọi mô hình phân tích: một thao tác được quy tắc coi là làm mất tính tainted **cho một sink hoặc loại rủi ro xác định**. Trong mã ứng dụng, có nhiều nhóm biện pháp:

| Biện pháp | Mục đích | Ví dụ đúng ngữ cảnh | Giới hạn |
| --- | --- | --- | --- |
| **Validation** | Từ chối dữ liệu không thỏa schema/ràng buộc | ID chỉ được là UUID chuẩn, page là số nguyên dương có giới hạn | UUID hợp lệ vẫn có thể thuộc người khác; validation không thay authorization |
| **Output encoding/escaping** | Tránh dữ liệu trở thành cú pháp ở đích xuất | Escape HTML cho text node, encode URL component đúng chỗ | Escape HTML không dùng được để làm an toàn cú pháp JavaScript/SQL/shell |
| **Parameterization** | Tách dữ liệu khỏi cú pháp câu lệnh | SQL query dùng placeholder và bound parameters | Placeholder thường không áp dụng cho tên bảng/cột; cần allowlist identifier |
| **Allowlist** | Chỉ chấp nhận các lựa chọn hợp lệ | Tên cột sort nằm trong danh sách cố định | Chọn allowlist phải dựa trên hợp đồng API, không chỉ lọc vài ký tự |
| **Canonicalization + containment** | Giữ thao tác file trong vùng cho phép | Chuẩn hóa đường dẫn và kiểm tra nằm trong thư mục gốc | Cần xét symlink, giải mã nhiều lần và tranh chấp thay đổi file |
| **Authorization** | Bảo đảm chủ thể có quyền với tài nguyên/hành động | Kiểm tra user có quyền đọc `orderId` | Mã hóa dữ liệu đầu vào không thay được phân quyền |
| **Isolation / egress control** | Hạn chế tác động tại runtime | Chặn outbound HTTP đến mạng nội bộ trong chức năng fetch URL | Là lớp bảo vệ thêm; không thay logic xác thực URL |

### 4.1. Cùng một chuỗi, “an toàn” ở ngữ cảnh này có thể không an toàn ở ngữ cảnh khác

Giả sử người dùng nhập:

~~~text
Alice's <b>note</b>
~~~

Nếu đưa vào SQL, hãy dùng **bind parameter**. Nếu hiển thị như văn bản trong HTML, hãy dùng **HTML text escaping** hoặc API gán text của DOM. Nếu đưa vào giá trị URL, hãy dùng **URL component encoding** và xác minh scheme/host nếu URL được dùng làm đích request. Nếu đưa vào shell, ưu tiên gọi chương trình bằng **argument array không qua shell** và kiểm soát option/đối số.

Không thể viết một hàm `sanitizeAll()` chung để biến mọi đầu vào thành an toàn cho mọi sink. Bộ mã hóa HTML, SQL, JavaScript, URL, shell có cú pháp khác nhau. Ngay cả HTML escaping cũng có các ngữ cảnh riêng: text node, HTML attribute, URL attribute và JavaScript inline.

### 4.2. Vì sao “xóa ký tự nguy hiểm” thường không đủ?

~~~python
def pseudo_sanitize(value):
    return value.replace("'", "")
~~~

Hàm trên không phải giải pháp tổng quát cho SQL injection: cú pháp truy vấn, kiểu dữ liệu, encoding, escaping của driver và database có thể khác nhau; xử lý dựa trên blacklist dễ bỏ sót. Một rule SAST coi hàm này là sanitizer tuyệt đối có thể tạo **false negative**.

Một mô hình tốt phải chỉ ra **sink được bảo vệ**, **điều kiện đầu vào**, **biến thể framework/driver** và **bằng chứng** rằng phép biến đổi đáp ứng ngữ cảnh cụ thể.

## 5. Ví dụ xuyên suốt: từ request đến SQL injection

### 5.1. Phiên bản dễ bị lỗi

Ứng dụng Flask và SQLite dưới đây minh họa một luồng dữ liệu không an toàn:

~~~python
import sqlite3
from flask import Flask, jsonify, request

app = Flask(__name__)

@app.get("/users")
def users():
    name = request.args.get("name", "")  # SOURCE
    with sqlite3.connect("lab.db") as conn:
        statement = (
            "SELECT id, name FROM users WHERE name = '" + name + "'"
        )
        rows = conn.execute(statement).fetchall()  # SINK
    return jsonify(rows)
~~~

Ở đây **HTTP query parameter `name`** đi qua phép nối chuỗi rồi trở thành **một phần cú pháp SQL**. Câu hỏi SAST cần trả lời không chỉ là “có `sqlite3.execute` không?”, mà là “có đường đi từ dữ liệu request tới đối số chứa câu SQL không, và câu SQL được xây bằng cách nào?”.

Đường đi được diễn giải:

~~~text
Source: request.args.get("name")
   -> value: name
   -> propagation: string concatenation
   -> value: statement
   -> sink: conn.execute(statement)
   -> risk: SQL injection
~~~

Nếu công cụ hiển thị một trace như trên, phải mở mã tại mỗi bước để xác minh chỗ dữ liệu được ghép vào cú pháp truy vấn. Kết quả SAST **chưa tự động chứng minh** ứng dụng có thể bị khai thác qua môi trường cụ thể; cần xét route có thể gọi được, cấu hình, quyền và hành vi runtime.

### 5.2. Sửa nguyên nhân bằng tham số hóa

~~~python
import sqlite3
from flask import Flask, jsonify, request

app = Flask(__name__)

@app.get("/users")
def users():
    name = request.args.get("name", "")
    if len(name) > 100:
        return jsonify({"error": "name too long"}), 400

    with sqlite3.connect("lab.db") as conn:
        rows = conn.execute(
            "SELECT id, name FROM users WHERE name = ?",
            (name,)
        ).fetchall()
    return jsonify(rows)
~~~

Giá trị `name` vẫn do client kiểm soát, nhưng driver nhận nó như **dữ liệu trong bound parameter**, thay vì một đoạn cú pháp SQL. Kiểm tra độ dài hỗ trợ quy tắc nghiệp vụ và giới hạn tài nguyên, nhưng chính **parameterization** mới xử lý nguyên nhân SQL injection ở câu lệnh trên.

Một công cụ taint có thể diễn giải `conn.execute` là sink, nhưng cần mô hình được sự khác biệt giữa **đối số chứa câu SQL** và **đối số chứa dữ liệu bind**. Nếu quy tắc đánh dấu tất cả đối số của `execute` là sink nguy hiểm, nó có thể báo sai đối với bản đã sửa.

### 5.3. Trường hợp identifier không thể truyền bằng bound parameter

Ví dụ API cho phép chọn cột sắp xếp theo query string. Nhiều SQL driver **không hỗ trợ bind parameter thay cho tên cột hoặc tên bảng**. Với yêu cầu này, dùng một bản đồ các lựa chọn hợp lệ:

~~~python
SORT_COLUMNS = {
    "name": "name",
    "created": "created_at",
}

requested_sort = request.args.get("sort", "name")
sort_column = SORT_COLUMNS.get(requested_sort)
if sort_column is None:
    return jsonify({"error": "invalid sort"}), 400

query = f"SELECT id, name FROM users ORDER BY {sort_column}"
rows = conn.execute(query).fetchall()
~~~

Giá trị được đưa vào cú pháp SQL là **một hằng cố định do ứng dụng kiểm soát** chọn từ allowlist; không phải chuỗi tùy ý từ request. Vẫn cần kiểm tra các trường khác và quyền truy cập dữ liệu. Đây là một dạng *validation/selection* khác với bind parameter.

## 6. Hai ví dụ thêm: XSS và thao tác lệnh hệ điều hành

### 6.1. XSS: sink thay đổi theo vị trí xuất dữ liệu

Giả sử một frontend lấy lời nhắn từ API và chèn vào trang:

~~~javascript
const message = apiResponse.message;  // có thể do người dùng kiểm soát
document.querySelector("#message").innerHTML = message;
~~~

`innerHTML` diễn giải chuỗi như **HTML markup**; với dữ liệu không đáng tin, đây có thể là DOM XSS. Nếu yêu cầu chỉ là hiển thị văn bản, nên dùng:

~~~javascript
document.querySelector("#message").textContent = message;
~~~

`textContent` đặt nội dung là văn bản, nên không diễn giải markup như HTML. Nếu nghiệp vụ cần hiển thị **HTML do người dùng cung cấp**, phải áp dụng bộ lọc HTML phù hợp với cấu trúc cho phép và kiểm thử ngữ cảnh, không xem `textContent` là giải pháp cho yêu cầu giữ HTML.

Một trace XSS có thể bắt đầu từ **location.search**, response API hoặc dữ liệu đã lưu trong database. Với stored XSS, nguồn đầu tiên có thể xuất hiện lúc ghi dữ liệu, còn sink xảy ra ở một request khác. Phân tích chỉ trong một hàm hoặc một file rất dễ bỏ sót **luồng hai giai đoạn** như vậy.

### 6.2. OS command: không chỉ xét ký tự `;`

Mã Node.js sau tạo chuỗi lệnh shell từ dữ liệu client:

~~~javascript
const { exec } = require("node:child_process");
const { URL } = require("node:url");

function queryHost(host) {
  exec("nslookup " + host, (error, stdout) => {
    if (error) return;
    console.log(stdout);
  });
}
~~~

Đầu vào không đáng tin đi vào một **shell command string**. Cách cải tiến thường là tách tên chương trình và đối số, **không chạy qua shell**:

~~~javascript
const { execFile } = require("node:child_process");

function queryHost(host) {
  if (!/^[a-z0-9.-]{1,253}$/i.test(host)) {
    throw new Error("invalid hostname");
  }
  execFile("nslookup", [host], { shell: false }, (error, stdout) => {
    if (error) return;
    console.log(stdout);
  });
}
~~~

Ví dụ này minh họa việc **không đưa dữ liệu vào shell command string**. Trong sản phẩm thật cần bổ sung kiểm tra cấu trúc hostname, chặn giá trị có thể bị hiểu thành **option** (chẳng hạn chuỗi bắt đầu bằng dấu `-` nếu chương trình có cách diễn giải đó), kiểm soát timeout/output và áp dụng hạn chế mạng theo mục đích. Gọi bằng argument array giảm rủi ro shell injection nhưng **không tự giải quyết option injection, SSRF hay lạm dụng tài nguyên**.

## 7. Source và sink trong các giao diện ứng dụng

| Giao diện | Source cụ thể | Sink cần theo dõi | Điểm cần xác minh thủ công |
| --- | --- | --- | --- |
| REST API | Route params, query, JSON/form body | SQL, file path, HTTP client, HTML response | Input nào thực sự đến được sink? Có kiểm tra quyền trên đối tượng không? |
| GraphQL | Arguments/variables trong resolver | Database call, template, fetch URL, mutation | Quy tắc có hiểu `context`, nested resolver và field permissions không? |
| WebSocket | Handshake, message type, payload | Command handler, publish/event route, DB | Taint có đi qua parser, state machine và callback bất đồng bộ không? |
| gRPC | Protobuf request fields, metadata | Repository/service call, OS API | Phân tích có theo dõi request object, interceptor, stream message không? |
| Background job | Queue payload, event data | Mail, payment, webhook, file/DB | Payload có nguồn gốc từ client dù qua nhiều service không? |

Trong taint analysis, một **nguồn đầu vào không đáng tin không nhất thiết dẫn đến injection**. Ví dụ `orderId` từ REST được parse thành UUID và dùng trong truy vấn tham số hóa có thể đã tránh SQL injection, nhưng nếu thiếu kiểm tra quyền, user B vẫn có thể đọc đơn hàng của user A. Đây là **lỗi authorization**, cần mô hình/kiểm thử khác. Không đánh đồng “taint đã được xử lý cho SQL” với “ứng dụng an toàn tổng thể”.

## 8. Cơ chế một engine taint analysis cần mô hình hóa

Một phân tích taint thường thực hiện các bước khái niệm:

~~~mermaid
flowchart TD
    A["Parse mã nguồn thành cấu trúc phân tích"] --> B["Xác định sources / sinks / sanitizers"]
    B --> C["Theo dõi gán, lời gọi hàm, biến đổi dữ liệu"]
    C --> D{"Có luồng từ source đến sink?"}
    D -->|Không tìm thấy| E["Không tạo finding trong phạm vi mô hình"]
    D -->|Có| F{"Có sanitizer hợp lệ trên luồng?"}
    F -->|Có| G["Không báo theo rule, hoặc ghi nhận đường đã xử lý"]
    F -->|Không| H["Finding + trace + vị trí mã"]
    H --> I["Triage thủ công, kiểm thử phù hợp"]
~~~

Tùy công cụ và loại rule, engine có thể dựa trên **AST**, mô hình **control-flow**, **data-flow**, call graph, thông tin kiểu, mô hình framework, phân tích nội hàm hoặc liên hàm. Không nên giả định mọi công cụ xây đủ các mô hình đó cho mọi ngôn ngữ.

Một vài khái niệm giúp đọc giới hạn báo cáo:

| Khái niệm | Ý nghĩa thực tế |
| --- | --- |
| **Intraprocedural** | Phân tích trong phạm vi một hàm; có thể bỏ sót đường đi qua hàm khác |
| **Interprocedural** | Theo dõi dữ liệu giữa các hàm/lời gọi; phụ thuộc độ chính xác của call graph và mô hình thư viện |
| **Context-sensitive** | Phân biệt các ngữ cảnh gọi hàm, giảm trường hợp gộp nhầm luồng |
| **Flow-sensitive** | Phân biệt trạng thái biến trước và sau các phép gán |
| **Path-sensitive** | Có xét các điều kiện nhánh khi xác định một đường đi có khả thi không |
| **Field-sensitive** | Phân biệt các trường của object/record thay vì đánh dấu mọi trường như nhau |
| **Taint summary / model** | Mô tả cách một API thư viện truyền dữ liệu, trả giá trị hoặc xử lý an toàn |
| **Over-tainting** | Lan truyền taint quá rộng, có thể sinh false positive |
| **Under-tainting** | Không theo dõi đủ nguồn/bước truyền, có thể tạo false negative |

**Đường đi được báo có thể là đường đi mô hình hóa**, chưa chắc là một chuỗi lời gọi thực thi được với mọi điều kiện runtime. Khi đọc CodeQL path hoặc dấu vết Semgrep, cần so với code thật và cấu hình ứng dụng.

## 9. Thực hành với Semgrep: rule dạng taint

Semgrep có thể sử dụng **taint mode** với các thành phần mô hình như `pattern-sources`, `pattern-sinks`, `pattern-sanitizers` và, khi cần, quy tắc propagation. Ví dụ cấu hình **chỉ để học** cho mã Flask/SQLite ở trên:

~~~yaml
rules:
  - id: training.flask.request-to-sql-query
    languages: [python]
    mode: taint
    severity: ERROR
    message: "Request input reaches the SQL query argument"
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - patterns:
          - pattern: $CONN.execute($QUERY, ...)
          - focus-metavariable: $QUERY
~~~

Rule mô tả source là kết quả `request.args.get(...)` và sink là **đối số câu truy vấn** được gửi tới `execute`. Nó có phạm vi hẹp và **không phải bộ rule SQL injection đầy đủ**: mã dùng `request.form`, JSON body, alias import, wrapper database khác hoặc ORM có thể không được nhận diện. Một số đường đi liên hàm cần tính năng phân tích hoặc cấu hình phù hợp với phiên bản engine.

Nếu đã cài Semgrep CLI trong máy/lab, lưu rule ví dụ ở một file của bài thực hành rồi chạy trong repository kiểm thử:

~~~bash
semgrep scan --config semgrep-taint.yml .
semgrep scan --config semgrep-taint.yml --json --output semgrep-results.json .
~~~

Tên `semgrep-taint.yml` trong lệnh là **file rule bạn tự tạo trong lab**, không phải file YAML metadata bài học này. Khi vận hành, cần kiểm tra rule với các mẫu mã **có lỗi** và **đã sửa** để xác nhận đúng điều kiện, đồng thời chốt phiên bản CLI/rule set dùng trong CI. Tùy phiên bản và gói tính năng, độ sâu phân tích qua file hoặc module có thể khác nhau.

### 9.1. Đọc kết quả theo đúng thứ tự

1. **Rule ID:** quy tắc nào báo, nó định nghĩa source/sink/sanitizer ra sao?
2. **Source:** giá trị bị đánh dấu do đến từ input nào, ai kiểm soát?
3. **Propagation:** qua biến, phép toán hay hàm nào? Có đường đi bị bỏ sót?
4. **Sink:** tham số cụ thể nào của API nguy hiểm bị tainted?
5. **Sanitizer:** có biện pháp giảm nguy cơ phù hợp với **sink này** chưa? Rule có nhận diện được không?
6. **Reachability:** route và nhánh code có thể chạy trong build/config đang xét không?
7. **Fix:** có cách sửa nguyên nhân không? Có test hồi quy và kết quả quét lại không?

**Bẫy thường gặp:** nếu mọi dữ liệu user đều đi qua `validateNonEmpty`, không thể mặc nhiên thêm hàm đó vào `pattern-sanitizers` cho SQL, HTML, shell và SSRF. Cần xác minh **hợp đồng hàm** và sink liên quan.

## 10. Thực hành với CodeQL: lần theo data-flow path

CodeQL cung cấp cơ chế phân tích mã thành cơ sở dữ liệu và query về cấu trúc/luồng dữ liệu. Nhiều truy vấn bảo mật có thể tạo **path-problem**: kết quả có vị trí source, sink và các bước trung gian. Người học nên bắt đầu bằng cách **đọc và xác minh path** trước khi tự xây query tùy chỉnh.

Quy trình khái niệm:

1. Tạo database CodeQL phù hợp ngôn ngữ, build và source root của project.
2. Chạy bộ query bảo mật phù hợp với ngôn ngữ/framework.
3. Xem phát hiện trên công cụ hiển thị SARIF hoặc nền tảng code scanning.
4. Mở trace source → intermediate steps → sink và kiểm tra từng bước trong code.
5. Kiểm tra các wrapper/library có làm thay đổi ý nghĩa source, sink hoặc sanitizer hay không.
6. Sau khi sửa, tạo lại database từ bản mã mới (nếu quy trình yêu cầu) và quét lại.

Ví dụ CLI khái quát cho project Python, khi đã có CodeQL CLI và query pack tương ứng:

~~~bash
codeql database create codeql-db --language=python --source-root=.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Chạy trong môi trường lab với phiên bản CodeQL/query pack tương thích; cú pháp cấu hình hoặc cơ chế đóng gói truy vấn có thể thay đổi giữa các phiên bản. Đọc output SARIF không thay thế bước kiểm tra code và các điều kiện runtime.

**Điểm khác biệt về cách làm việc:** một rule Semgrep có thể mô tả source/sink bằng pattern theo mã; CodeQL thường dùng query và thư viện data flow, taint tracking cùng mô hình các API được hỗ trợ. Cả hai có thể hữu ích nhưng kết quả chịu ảnh hưởng của **mô hình framework và rule**, không nên so “công cụ nào có nhiều cảnh báo hơn” để kết luận công cụ đó luôn tốt hơn.

## 11. Xác minh true positive, false positive và false negative

### 11.1. Ma trận phân loại khi đọc một trace

| Quan sát | Kết luận tạm thời | Bước xác minh |
| --- | --- | --- |
| Input vào SQL bằng phép nối chuỗi, route truy cập được | Có khả năng **true positive** | Đối chiếu mã, driver, đường gọi thực, xác minh an toàn trên lab |
| Input chỉ đi vào đối số dữ liệu của prepared statement | Có khả năng **false positive** nếu rule gắn cờ sai đối số | Xem API driver và vị trí placeholder/bind |
| Trace đi qua hàm `sanitize` chưa rõ hành vi | **Cần điều tra** | Đọc implementation, test điều kiện biên, xác định ngữ cảnh sink |
| Nhánh chứa sink không chạy ở cấu hình hiện hành | **Cần xét reachability** | Kiểm tra feature flag, route, deployment, các môi trường khác |
| Không có alert trong khi code nối user input vào SQL | Có thể là **false negative** | Xem source có nằm trong rule, file có được scan, engine có theo được flow không |
| Engine báo dữ liệu “tainted” nhưng không có đường đi khả thi | Có khả năng **false positive** | Xác minh điều kiện nhánh và thông tin kiểu |

**True positive** nghĩa là phát hiện đã được xác minh là vấn đề có thật trong ngữ cảnh đang xét. **False positive** cần bằng chứng cho thấy mô hình đã báo sai. **False negative** là vấn đề thật nhưng phép kiểm tra bỏ sót; điều này có thể do chưa nhận diện source, sink, propagator hoặc chọn nhầm sanitizer.

Không kết luận false positive chỉ vì không tái hiện được lỗi trong một lần thử. Cần phân biệt **không đủ quyền, không đủ dữ liệu, thiếu trạng thái** với việc đường đi không thể tồn tại hoặc không nguy hiểm.

### 11.2. Ví dụ hai kiểu mô hình sanitizer sai

**Quá rộng:** rule coi `strip()` hoặc `validateNonEmpty()` là sanitizer đối với mọi sink → bỏ sót SQL injection hoặc XSS thực tế (**false negative**).

**Quá hẹp:** rule không biết rằng query dùng placeholder với bound parameters → vẫn báo giá trị request là một phần câu SQL dù nó chỉ xuất hiện ở danh sách tham số (**false positive**).

Điều chỉnh rule nên dựa trên **test rule** gồm tối thiểu một mẫu có lỗi và một mẫu an toàn. Việc thêm suppression phải có lý do kỹ thuật cụ thể, phạm vi hẹp, người chịu trách nhiệm và thời hạn rà soát; không tắt cả nhóm rule chỉ để pipeline qua.

### 11.3. Vì sao phải đối chiếu với DAST?

SAST nhìn đường đi dữ liệu trong source nhưng có thể thiếu cấu hình/runtime; DAST tương tác với ứng dụng chạy thật nhưng phụ thuộc endpoint đã được khám phá, trạng thái phiên, tài khoản và payload kiểm thử. Với một finding SQL injection:

- **SAST:** xác định source query string, phép ghép chuỗi, `execute` và đoạn mã cần sửa.
- **DAST trong lab/staging được cấp quyền:** kiểm tra route có chạy và phản ứng của endpoint đối với **dữ liệu test được phép**, quan sát log và kết quả thực tế.
- **Sau sửa:** kiểm tra regression test, kết quả SAST mới và hành vi ứng dụng để xác nhận nguyên nhân đã được loại bỏ.

**OWASP ZAP** có thể giúp quan sát HTTP request/response hoặc chạy kiểm tra phù hợp. Không dùng active scan hay payload gây tác động trên production ngoài phạm vi được cấp phép. Một lần quét DAST không tìm thấy lỗi **không phủ định** một source-to-sink path đáng ngờ nếu scanner không đi tới endpoint hoặc không có quyền/điều kiện cần thiết.

## 12. Cách ưu tiên và quản lý finding trong CI/CD

Một quy trình SAST hữu ích cần biến cảnh báo thành công việc có thể xác minh, không chỉ xuất file report.

~~~mermaid
flowchart LR
    A["Commit / Pull request"] --> B["Semgrep / CodeQL"]
    B --> C["Tổng hợp rule, source, sink, trace"]
    C --> D{"Alert mới và cần xử lý?"}
    D -->|Có| E["Triage + xác minh"]
    E --> F["Sửa nguyên nhân + regression test"]
    F --> A
    D -->|Không / đã xử lý| G["Ghi nhận baseline + evidence"]
    G --> H["Build, test và kiểm tra staging"]
~~~

### 12.1. Thông tin tối thiểu cho một finding

| Trường | Nội dung cần ghi |
| --- | --- |
| Công cụ + rule ID | Semgrep/CodeQL, tên rule/query và phiên bản |
| Phạm vi mã | Repository, commit, file, dòng, build |
| Source | Tên input, tài khoản hoặc ranh giới tin cậy |
| Propagation | Các bước biến đổi/hàm trung gian quan trọng |
| Sink | API và đối số nhạy cảm, loại rủi ro |
| Sanitizer / guard | Biện pháp có sẵn, vì sao đủ hoặc chưa đủ |
| Reachability | Điều kiện để route/hàm chạy trong môi trường xét |
| Severity / priority | Mức độ công cụ báo và ưu tiên sau đánh giá ngữ cảnh |
| Kết luận | Confirmed, false positive, cần xác minh, risk accepted theo quy trình |
| Bằng chứng đóng | Commit sửa, test hồi quy, kết quả scan và người xác minh |

### 12.2. Chính sách gate theo từng giai đoạn

| Giai đoạn | Chính sách đề xuất | Mục tiêu |
| --- | --- | --- |
| **Quan sát** | Quét, thu kết quả, xác minh rule với project | Hiểu độ nhiễu và độ bao phủ |
| **Triage có người phụ trách** | Phân loại alert mới, ghi lý do và ưu tiên | Tránh alert vô chủ |
| **Chặn có chọn lọc** | Chặn finding mới theo rule/risk đã thống nhất, có ngoại lệ hợp lệ | Ngăn lỗ hổng lặp lại |
| **Theo dõi định kỳ** | Rà soát baseline, suppression, thay đổi rule/version và coverage | Tránh suy giảm chất lượng phát hiện |

Không dùng **tổng số alert** như một chỉ số an toàn độc lập: số này có thể giảm vì công cụ không quét được file, mất source model hoặc quá nhiều rule bị vô hiệu hóa. Theo dõi thêm tỷ lệ mã được bao phủ, số finding xác minh được, thời gian sửa và số ngoại lệ sắp hết hạn.

Ví dụ lệnh dành cho bài lab có Semgrep rule đã được kiểm thử:

~~~bash
semgrep scan --config semgrep-taint.yml --json --output sast.json .
~~~

Trong CI thật, phải pin công cụ và rule set, kiểm tra scanner failure riêng với finding, giới hạn quyền runner, làm sạch log, và lưu báo cáo theo chính sách. Nếu quét bị lỗi và không sinh đủ kết quả, **không đánh dấu là “không có lỗ hổng”**. CodeQL/SARIF hoặc định dạng báo cáo khác có thể được tích hợp với nền tảng code scanning khi đã cấu hình phù hợp.

## 13. Bài thực hành: dựng một trace và chứng minh bản sửa

Chọn một repository Flask/Python **lab do bạn kiểm soát**, có endpoint **GET /users?name=...** và database dữ liệu giả. Không cần gửi payload phá hủy hay thử quét trên hệ thống thật.

1. **Xác định source:** viết rõ `request.args.get("name")` và ai có quyền kiểm soát đầu vào.
2. **Vẽ luồng:** theo dõi `name` qua `strip()`, nối chuỗi và `cursor.execute`.
3. **Định danh sink:** giải thích vì sao **đối số câu SQL**, chứ không phải mọi lời gọi `execute`, mới là vị trí cần xét.
4. **Chạy SAST:** dùng rule Semgrep taint trong mục 9 hoặc một query CodeQL phù hợp; ghi rule ID, file, line, source, sink, trace.
5. **Sửa lỗi:** thay SQL ghép chuỗi bằng bound parameters; thêm validation độ dài phù hợp nghiệp vụ.
6. **Tạo kiểm thử hồi quy:** với dữ liệu giả, xác minh đầu vào chứa dấu nháy vẫn được xử lý như dữ liệu tìm kiếm, không làm thay đổi cú pháp truy vấn.
7. **Quét lại:** kiểm tra rule không còn báo cùng đường đi nguy hiểm; nếu vẫn báo, xác minh rule đang mô hình hóa sink/sanitizer chính xác chưa.
8. **Đối chiếu runtime:** nếu có DAST, dùng môi trường staging/lab và tài khoản test để xác minh hành vi endpoint theo phạm vi được cho phép.

Mẫu biên bản:

| Câu hỏi | Cần điền |
| --- | --- |
| Source? | `request.args.get("name")` |
| Dữ liệu đi qua đâu? | `name` → `statement` → `execute` |
| Sink? | Đối số câu SQL trong `execute` |
| Nguyên nhân? | Nối chuỗi đầu vào vào cú pháp SQL |
| Sanitizer có phù hợp? | `strip()` không phù hợp; parameterization xử lý vấn đề |
| Bản sửa? | Placeholder `?` và tuple `(name,)` |
| Bằng chứng đóng? | Code diff, regression test và quét lại |

**Tiêu chí hoàn thành:** người học giải thích được **từng cạnh trong source-to-sink path**, lý do một phép biến đổi có hoặc không phải sanitizer đúng ngữ cảnh, và bằng chứng bản sửa thay đổi cấu trúc thực thi của sink. Chỉ chụp lại một cảnh báo công cụ là chưa đủ.

## 14. Các ngộ nhận và câu hỏi tự kiểm tra

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Tainted đồng nghĩa với payload độc hại.” | Tainted chỉ thể hiện chưa có bảo đảm tin cậy theo mô hình; có thể là một chuỗi bình thường. |
| “Đã validate định dạng UUID thì chắc chắn an toàn.” | UUID hợp lệ vẫn có thể tham chiếu tài nguyên ngoài quyền; cần authorization. |
| “Hàm tên sanitize luôn làm sạch mọi nguy cơ.” | Cần kiểm tra implementation và ngữ cảnh sink; không có sanitizer dùng chung cho mọi lỗi. |
| “Prepared statement có thể thay tên cột SQL bằng placeholder.” | Thông thường bind parameters dành cho giá trị dữ liệu; tên cột/bảng cần lựa chọn từ allowlist đáng tin. |
| “Có trace là chắc chắn khai thác được.” | Trace là quan hệ mô hình hóa; còn reachability, runtime và ngữ cảnh cần xác minh. |
| “Không có finding là mã không có lỗ hổng.” | Có thể thiếu rule, source/sink model, đường đi hoặc test case. |
| “DAST không xác minh được nên SAST chắc chắn false positive.” | DAST có thể không tới được endpoint/nhánh code; cần đọc trace và điều kiện chạy. |

**Câu hỏi 1.** Dữ liệu từ `request.args` đi qua `strip()` rồi vào chuỗi SQL. Tại sao `strip()` không tự động là sanitizer cho SQL injection?

**Câu hỏi 2.** Vì sao dùng bound parameters thường an toàn cho **giá trị** so sánh trong SQL nhưng không áp dụng trực tiếp cho **tên cột** do user chọn?

**Câu hỏi 3.** API nhận `orderId` và truy vấn bằng parameterized SQL. Có thể bỏ qua kiểm tra quyền đối tượng không?

**Câu hỏi 4.** Khi công cụ báo đường taint từ source đến sink qua một thư viện không có source code trong repository, cần kiểm tra điều gì trước khi gọi đó là true positive?

**Câu hỏi 5.** Nếu pipeline SAST không quét được do thiếu dependencies, cần ghi nhận kết quả là pass hay scan failure?

**Gợi ý trả lời:**

1. `strip()` chỉ bỏ khoảng trắng; dữ liệu vẫn được nối thành cú pháp SQL. Cần tách dữ liệu khỏi câu truy vấn bằng parameterization.
2. Placeholder được driver dùng để bind dữ liệu, không thay thành phần cấu trúc SQL như identifier; nên map tên cột từ tập hằng đáng tin.
3. Không. Parameterization ngăn SQL injection nhưng không bảo đảm user có quyền truy cập `orderId`.
4. Kiểm tra hợp đồng API, mô hình propagation của công cụ, code wrapper, đường chạy và biện pháp xử lý có thể nằm trong thư viện.
5. Ghi **scan failure**, xử lý nguyên nhân và quét lại; không coi một lượt quét không hoàn thành là không có lỗi.

**Ghi nhớ:** phân tích taint đặt câu hỏi **“Dữ liệu từ đâu → truyền qua đâu → chạm thao tác nào → đã được xử lý đúng ngữ cảnh chưa?”**. Source, sink và sanitizer chỉ có ý nghĩa khi gắn với mô hình đe dọa, thư viện thực tế và đường đi dữ liệu. Sử dụng Semgrep/CodeQL để nêu giả thuyết có bằng chứng trong mã, kết hợp kiểm thử runtime phù hợp để xác minh, rồi đưa các ca đã hiểu rõ vào CI/CD.
