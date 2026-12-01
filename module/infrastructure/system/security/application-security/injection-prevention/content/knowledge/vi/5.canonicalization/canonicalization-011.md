# Kiểm thử alternate encoding trong canonicalization và phòng chống injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **giá trị**, **biểu diễn đã mã hóa** (*encoded representation*) và **dạng chuẩn hóa** (*canonical form*).
2. Nhận diện những đường đi mà percent-encoding, HTML entity, JSON escape, Unicode normalization hoặc nhiều lớp mã hóa khiến các thành phần xử lý hiểu một đầu vào theo cách khác nhau.
3. Thiết kế tập ca kiểm thử alternate encoding cho query, path, JSON, form, HTML, tên tệp và dữ liệu đi qua nhiều dịch vụ.
4. Kiểm tra các bất biến bảo mật: dữ liệu được giải mã theo đúng giao thức, validation áp dụng trên biểu diễn thực sự được dùng, không có bước giải mã bất ngờ sau validation và dữ liệu không biến thành cú pháp tại sink.
5. Viết kiểm thử tự động có kết quả mong đợi cụ thể, phân biệt **hành vi parser** với **chính sách an toàn của ứng dụng**.

Bài thuộc chương **Canonicalization** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, với chủ đề trực tiếp là **Kiểm thử alternate encoding**. Phạm vi module bao gồm các dạng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Canonicalization giúp các tầng thống nhất cách hiểu dữ liệu, trong khi tham số hóa, output encoding, kiểm tra quyền và giới hạn hành động vẫn là các biện pháp bắt buộc tại nơi sử dụng.

## 1. Alternate encoding là gì?

Một nội dung có thể được viết theo nhiều biểu diễn khác nhau. Ví dụ ký tự `<` có thể xuất hiện:

| Biểu diễn | Ngữ cảnh | Thành phần có thể diễn giải |
|---|---|---|
| `<` | Văn bản thông thường | Không cần giải mã |
| `%3C` hoặc `%3c` | Percent-encoding trong URL | URL parser / percent decoder |
| `%253C` | Ký tự `%` được percent-encode | URL parser giải mã **một lần** thành `%3C` |
| `&lt;`, `&#60;`, `&#x3C;` | HTML character reference | HTML parser tại ngữ cảnh thích hợp |
| `\u003C` | Chuỗi có escape JSON nếu xuất hiện trong văn bản JSON hợp lệ | JSON parser |
| `\x3C` | JavaScript string escape trong ngữ cảnh cú pháp JavaScript phù hợp | JavaScript parser |
| `PHNhbXBsZT4=` | Base64 của `<sample>` | Chỉ được giải mã nếu giao thức/ứng dụng quy định Base64 |

Các biểu diễn trong bảng **không tự động tương đương ở mọi nơi**. Ví dụ, `&lt;` trong JSON là năm ký tự văn bản; JSON parser không biến chuỗi đó thành `<`. Tương tự, `%3C` trong body JSON không mặc nhiên được giải mã theo URL. Một lỗ hổng có thể xuất hiện nếu một thành phần kiểm tra biểu diễn ban đầu, nhưng thành phần kế tiếp giải mã hoặc chuẩn hóa rồi đưa kết quả vào cú pháp có quyền thực thi.

Trong thực tế, *alternate encoding* dùng để nói tới nhiều dạng biểu diễn được chuyển đổi qua các quy tắc mã hóa; *canonicalization* là bước đưa những biểu diễn mà **nghiệp vụ xem là tương đương** về một dạng chuẩn để so sánh, kiểm tra hoặc lưu trữ. Không nên mặc định mọi chuỗi nhìn gần giống nhau đều phải chuẩn hóa thành cùng một chuỗi.

## 2. Vì sao alternate encoding liên quan đến injection?

Giả sử bộ lọc của ứng dụng kiểm tra đầu vào trước khi một tầng khác giải mã:

~~~text
Client gửi              q=%253Csample%253E
Sau URL parser           q=%3Csample%3E
Sau decode lần nữa       q=<sample>
Đưa vào HTML sai cách    HTML parser có thể diễn giải dấu < và >
~~~

Chuỗi `<sample>` ở đây chỉ là **dấu hiệu kiểm thử vô hại** để quan sát số lần giải mã; nó chưa phải payload XSS. Rủi ro thực tế phát sinh khi kết quả được đưa vào `innerHTML`, template, một đoạn SQL hoặc ngữ cảnh cú pháp khác.

Một quy tắc kiểm tra chuỗi dạng thô có thể không nhận thấy nội dung mà parser cuối cùng xử lý. Ngược lại, một hệ thống giải mã lặp đi lặp lại "đến khi không còn thay đổi" có thể làm dữ liệu hợp lệ mất ý nghĩa hoặc trở thành ký tự điều khiển.

~~~mermaid
flowchart LR
    A["Dữ liệu thô trên wire"] --> B["Gateway / URL parser"]
    B --> C["Ứng dụng validate"]
    C --> D["Service / job / database"]
    D --> E["Bộ tiêu thụ cuối"]
    E --> F{"Có diễn giải thành cú pháp?"}
    F -->|Có| G["Bảo vệ theo sink: bind / encode / API"]
    F -->|Không| H["Xử lý như dữ liệu"]
    B -. "Giải mã theo giao thức" .-> C
    D -. "Không decode bất ngờ" .-> E
~~~

Đường đi dữ liệu cần được khảo sát theo từng tầng. Câu hỏi không chỉ là "có ký tự nguy hiểm hay không", mà còn là **ai giải mã, giải mã khi nào, dùng charset nào, validation áp dụng trên biểu diễn nào và sink thực sự diễn giải điều gì**.

## 3. Nguyên tắc thiết kế ca kiểm thử

Trước khi gửi payload, hãy xác định hợp đồng của endpoint hoặc luồng xử lý:

1. **Đầu vào trên wire:** path, query string, body JSON, URL-encoded form, multipart field, header hoặc thông điệp từ queue?
2. **Bước parse hợp lệ:** thành phần nào được phép percent-decode, parse JSON, decode HTML entity hoặc chuẩn hóa Unicode?
3. **Biểu diễn chuẩn:** ứng dụng có chủ đích dùng NFC, case folding, lowercasing enum, chuẩn hóa đường dẫn hoặc IDNA không?
4. **Bước validation:** schema kiểm tra dữ liệu **sau parse** và **trước khi sử dụng** hay chỉ quét byte thô?
5. **Nơi tiêu thụ:** dữ liệu được đưa vào SQL, NoSQL, filesystem, shell, HTML/DOM, LDAP/XPath, template, log hay agent AI?
6. **Kết quả mong đợi:** request được chấp nhận như dữ liệu thuần, bị từ chối theo schema, hay bị từ chối vì encoding không hợp lệ? Khi được chấp nhận, kết quả phải giữ đúng ý nghĩa.

Một ca kiểm thử chất lượng cần ghi **input bytes/biểu diễn**, **điểm bắt đầu kiểm thử**, **bước giải mã kỳ vọng**, **quy tắc nghiệp vụ**, **sink** và **quan sát cần xác nhận**. Chỉ gửi một chuỗi được encode rồi thấy HTTP 200 không đủ để khẳng định an toàn.

### Các bất biến (invariants) nên xác nhận

- **I1 — Parser có hợp đồng:** mỗi tầng giải mã đúng chuẩn được cấu hình, không tùy tiện áp dụng decoder của ngữ cảnh khác.
- **I2 — Không có diễn giải bất ngờ sau validation:** chuỗi đã kiểm tra không bị một tầng khác biến thành cú pháp thực thi ngoài thiết kế.
- **I3 — Đồng nhất khi so sánh:** những biểu diễn nghiệp vụ định nghĩa là tương đương được xử lý nhất quán trong kiểm tra, phân quyền và thực thi.
- **I4 — Từ chối dạng bất hợp lệ:** sequence percent/UTF-8 sai hoặc cấu trúc không thuộc schema được từ chối hoặc xử lý theo chính sách đã công bố; không để các tầng có cách hiểu mâu thuẫn.
- **I5 — Tách dữ liệu khỏi mã:** bind parameter cho query; output encoding/DOM API cho HTML; argument array cho chương trình ngoài; schema cho NoSQL; quyền hạn độc lập cho AI.
- **I6 — Giới hạn tài nguyên:** kiểm soát byte, số lớp định dạng hợp lệ, độ dài sau giải mã, độ sâu và thời gian xử lý.

Không nên yêu cầu "mọi đầu vào phải decode đúng một lần" cho tất cả hệ thống. Một request hợp lệ có thể trải qua **nhiều bộ parser khác nhau** theo giao thức: URL decoder cho query, sau đó JSON parser nếu một field được **định nghĩa rõ** là chuỗi JSON. Điều cần cấm là giải mã dư thừa hoặc không có trong hợp đồng, đặc biệt khi validation đã hoàn thành.

## 4. Bảng kiểm thử percent-encoding cho URL

Trong URI, `%HH` biểu diễn một byte; các byte có thể tạo thành ký tự UTF-8. Với query theo quy tắc `application/x-www-form-urlencoded`, dấu `+` đại diện cho khoảng trắng và `%2B` biểu diễn dấu cộng literal. Quy tắc này không được tự động áp dụng cho mọi thành phần của path hoặc URL.

Bảng sau giả định đầu vào là **giá trị query của field `q`** được đọc bằng parser tuân thủ URLSearchParams; cột kỳ vọng chỉ thể hiện chuỗi sau **một lần parse query**, chưa bao gồm validation nghiệp vụ.

| Giá trị raw của query | Giá trị `q` sau parser | Ý nghĩa kiểm thử |
|---|---|---|
| `q=hello` | `hello` | Ca chuẩn |
| `q=%3Csample%3E` | `<sample>` | Ký tự đánh dấu được percent-encode |
| `q=%3csample%3e` | `<sample>` | Chữ hoa/thường của hex tương đương |
| `q=%253Csample%253E` | `%3Csample%3E` | Double encoding, **không** tự decode lần hai |
| `q=%25253Csample%25253E` | `%253Csample%253E` | Triple encoding, giữ nguyên một lớp còn lại |
| `q=hello+world` | `hello world` | Dấu cộng trong URL-encoded query |
| `q=hello%2Bworld` | `hello+world` | Dấu cộng literal |
| `q=O%27Neil` | `O'Neil` | Chuỗi có nháy đơn hợp lệ, quan sát an toàn SQL |
| `q=%2E%2E%2Freports` | `../reports` | Thành phần đường dẫn sau decode |
| `q=%252E%252E%252Freports` | `%2E%2E%2Freports` | Dấu hiệu nguy cơ decode lặp nếu dùng làm path |
| `q=%26lt%3Bsample%26gt%3B` | `&lt;sample&gt;` | HTML entity chưa được HTML-decode |
| `q=%5Cu003Csample%5Cu003E` | `\u003Csample\u003E` | Ký tự gạch chéo ngược và chữ `u` vẫn là text |
| `q=%0D%0A` | CRLF (hai ký tự điều khiển) | Kiểm tra đường log/header, không cần injection thật |
| `q=%00` | Ký tự NUL | Kiểm tra quy tắc cấm control char và API bên dưới |
| `q=%C3%A9` | `é` (U+00E9) | UTF-8 hợp lệ |
| `q=e%CC%81` | `e` + U+0301 | Chuỗi nhìn giống `é` nhưng khác code point |

Khi ứng dụng cần chọn **tên file an toàn**, `../reports` không phải giá trị hợp lệ dù nó xuất hiện trực tiếp hay thông qua percent-encoding. Cách kiểm soát thích hợp là kiểm tra ký tự, phân đoạn, đường dẫn đích thực tế và quyền filesystem sau khi parser đã trả về dữ liệu, thay vì cố dự đoán mọi cách viết bằng danh sách chuỗi thô.

### Những trường hợp parser có thể xử lý khác nhau

Các giá trị như `%ZZ`, dấu `%` đứng cuối, `%C0%AF` hoặc `%E0%80%AF` cần được kiểm thử riêng. Hai chuỗi cuối không phải mã hóa UTF-8 hợp lệ của dấu `/`; chúng là các dạng byte không hợp lệ, và decoder chuẩn UTF-8 cần từ chối hoặc thay thế theo quy tắc rõ ràng. Không coi chúng là một biểu diễn hợp lệ khác của dấu slash.

Một số parser thay byte UTF-8 không hợp lệ bằng U+FFFD, một số trả lỗi, một số giữ phần percent chưa giải mã. Kiểm thử phải xác minh **chính sách của endpoint** và sự đồng nhất giữa gateway, ứng dụng và dịch vụ sau. Với API yêu cầu đầu vào UTF-8 hợp lệ, nên từ chối sequence sai ngay tại điểm parsing thay vì tiếp tục với một giá trị đã biến đổi khó kiểm soát.

## 5. Mã kiểm thử tự động: URL parser và double decoding

Đoạn Node.js sau minh họa cách xác minh những giá trị mà `URLSearchParams` trả về. Để tự kiểm thử, đặt vào file thử nghiệm của dự án và chạy bằng test runner tương ứng; các ca này kiểm tra **hành vi parser**, chưa xác nhận hệ thống thực tế được triển khai an toàn.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function parseQueryOnce(rawQuery) {
  const params = new URLSearchParams(rawQuery);
  const values = params.getAll("q");
  if (values.length !== 1 || [...params.keys()].some((key) => key !== "q")) {
    throw new Error("Invalid query shape");
  }
  return values[0];
}

const cases = [
  ["q=hello", "hello"],
  ["q=%3Csample%3E", "<sample>"],
  ["q=%3csample%3e", "<sample>"],
  ["q=%253Csample%253E", "%3Csample%3E"],
  ["q=%25253Csample%25253E", "%253Csample%253E"],
  ["q=hello+world", "hello world"],
  ["q=hello%2Bworld", "hello+world"],
  ["q=O%27Neil", "O'Neil"],
  ["q=%2E%2E%2Freports", "../reports"],
  ["q=%252E%252E%252Freports", "%2E%2E%2Freports"],
  ["q=%26lt%3Bsample%26gt%3B", "&lt;sample&gt;"],
  ["q=%C3%A9", "\u00E9"],
  ["q=e%CC%81", "e\u0301"]
];

for (const [raw, expected] of cases) {
  test("parse " + raw, () => {
    assert.equal(parseQueryOnce(raw), expected);
  });
}

test("refuse duplicate q fields", () => {
  assert.throws(() => parseQueryOnce("q=a&q=b"));
});

test("double encoding does not trigger another decode", () => {
  const value = parseQueryOnce("q=%252E%252E%252F");
  assert.equal(value, "%2E%2E%2F");

  // Một bước decode thừa sẽ làm đổi nghĩa dữ liệu:
  assert.equal(decodeURIComponent(value), "../");
});
~~~

Trong code thực tế, nếu framework đã có `req.query.q`, không gọi `decodeURIComponent(req.query.q)` chỉ vì dữ liệu xuất phát từ query. Cần tìm hiểu parser của framework đã xử lý đến đâu. Không đưa query đã parse trở lại một URL decoder mà không có hợp đồng dữ liệu yêu cầu bước đó.

### Kiểm tra percent syntax và UTF-8 nghiêm ngặt

`URLSearchParams` có cơ chế xử lý lỗi riêng, vì vậy nếu API yêu cầu từ chối mọi percent sequence không hợp lệ, cần một chính sách kiểm tra raw query **trước khi** mất thông tin byte. Một cách minh họa:

~~~javascript
function validateRawPercentEncoding(rawQuery) {
  if (typeof rawQuery !== "string" || rawQuery.length > 2000) {
    throw new Error("Invalid raw query");
  }
  // decodeURIComponent sẽ báo lỗi với %HH không đầy đủ,
  // phần trăm sai cú pháp hoặc UTF-8 percent-encoded không hợp lệ.
  // Không dùng kết quả hàm này để tách query hay thay thế URLSearchParams.
  decodeURIComponent(rawQuery.replace(/\+/g, "%20"));
}

function parseStrictQuery(rawQuery) {
  validateRawPercentEncoding(rawQuery);
  const value = parseQueryOnce(rawQuery);
  if (value.length > 100 || /[\u0000-\u001f\u007f]/u.test(value)) {
    throw new Error("Invalid query value");
  }
  return value;
}
~~~

Đây là ví dụ chính sách cho query nhận UTF-8. Trong triển khai thật, cần làm rõ cách lấy **raw query** từ server trước khi proxy hoặc router biến đổi; kiểm thử thực tế từ byte HTTP đầu vào đến handler. Kiểm tra phía ứng dụng không thay được kiểm soát về charset/byte tại edge. Quy định có từ chối dấu `%` literal hay không phải khớp hợp đồng API; ví dụ trên chọn chế độ strict.

## 6. HTML entity và XSS: parser cuối mới quyết định

Các chuỗi `&lt;`, `&#60;`, `&#x3C;` là biểu diễn HTML character reference của dấu `<` trong những ngữ cảnh HTML cho phép giải mã entity. Tuy nhiên, nếu một chuỗi JSON chứa `&lt;`, JSON parser sẽ giữ nó nguyên văn.

Trong một giao diện cần hiển thị văn bản do người dùng nhập:

~~~javascript
const value = formData.comment;

// An toàn cho trường chỉ cần hiển thị văn bản:
document.querySelector("#comment").textContent = value;

// Dễ phát sinh XSS khi value được coi như HTML có thể thực thi:
document.querySelector("#comment").innerHTML = value;
~~~

Kiểm thử không dừng ở việc HTML parser diễn giải entity ra ký tự gì. Cần xác nhận rằng **nội dung người dùng không trở thành phần tử, thuộc tính hoặc script ngoài ý muốn**. Ví dụ:

| Nội dung đầu vào | Điều cần quan sát |
|---|---|
| `<sample>` | Được hiển thị như text nếu trường chỉ cho phép text |
| `&lt;sample&gt;` | Không bị một bước HTML-decode tùy tiện làm thay đổi chính sách hiển thị |
| `&amp;lt;sample&amp;gt;` | Không bị decode đệ quy ngoài quy tắc HTML |
| `&#x3C;sample&#x3E;` | Không được dùng làm lý do coi nội dung là HTML đã được tin cậy |
| `%26lt%3Bsample%26gt%3B` qua query | Parser URL và bước render có hợp đồng riêng, không bị kết hợp sai |

**Phân biệt quan trọng:** Khi HTML parser xử lý `&lt;` trong text node, ký tự `<` sinh ra từ entity trở thành **ký tự văn bản**, không tự động mở một thẻ HTML mới trong cùng lượt parse. Rủi ro tăng lên nếu code sau đó lấy text đã decode và gán lại vào `innerHTML`, tạo một lượt parse HTML khác.

Với rich text, sử dụng sanitizer uy tín phù hợp với ngữ cảnh và whitelist thẻ/thuộc tính; với HTML attribute, URL, JavaScript và CSS có quy tắc encode/kiểm tra khác nhau. Không dùng một hàm `htmlDecode` hoặc `htmlEncode` chung cho mọi sink.

## 7. JSON escape và NoSQL injection

JSON cho phép Unicode escape trong chuỗi, kể cả trong **tên key**. Ví dụ:

~~~json
{
  "search": {
    "\u0024ne": ""
  }
}
~~~

Sau khi `JSON.parse` xử lý, tên key là `$ne`. Nếu API chấp nhận và chuyển nguyên object `search` sang MongoDB làm điều kiện truy vấn, key đó có thể được diễn giải như toán tử NoSQL. Một bộ lọc chỉ quét chuỗi raw để tìm literal `$ne` có thể bỏ qua dạng đã escape.

Điểm bảo vệ đúng là **schema validation sau JSON parsing**:

~~~javascript
function parseNameFilter(rawJson) {
  const body = JSON.parse(rawJson);
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    typeof body.username !== "string" ||
    body.username.length > 80
  ) {
    throw new Error("Invalid search criteria");
  }
  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "username") {
    throw new Error("Unknown fields");
  }
  return { username: body.username };
}

// Toán tử truy vấn do code chọn, không nhận từ object bất kỳ:
const query = {
  tenantId: authenticatedTenantId,
  username: { $eq: parsed.username }
};
~~~

Nếu API có filter lồng nhau, mỗi cấp phải có schema riêng cho field, toán tử được phép, kiểu scalar, số cấp và kích thước. Khi test alternate encoding, kiểm tra cả key như `"\u0024ne"`, string có escape `"\u003C"`, các object lồng nhau và trường hợp decode JSON nhiều lần một cách vô ý.

### JSON có một hay hai lớp escape?

Hai ví dụ JSON sau không có cùng giá trị sau **một lượt parse**:

~~~json
{"value":"\u003Csample\u003E"}
{"value":"\\u003Csample\\u003E"}
~~~

Ví dụ thứ nhất trở thành `<sample>`; ví dụ thứ hai trở thành chuỗi literal `\u003Csample\u003E`. Nếu một tầng tiếp theo coi chuỗi literal này là nguồn JSON hoặc JavaScript và parse thêm, dữ liệu có thể đổi nghĩa. Kiểm thử cần tìm chính xác bước parse nào được giao thức cho phép và bước parse nào là dư thừa.

Với các key như `__proto__` được biểu diễn bằng escape Unicode, rủi ro prototype pollution chỉ xuất hiện khi các key sau parse được dùng trong thao tác merge/gán có vấn đề; `JSON.parse` đơn thuần không mặc nhiên làm ô nhiễm prototype. Dùng allowlist field, tránh deep-merge object chưa kiểm tra và kiểm thử các key đặc biệt ở mọi cấp.

## 8. Unicode normalization, ký tự kết hợp và ký tự tương tự

Unicode cho phép một số chuỗi có nhiều biểu diễn code point hợp lệ. Ví dụ:

~~~text
é       U+00E9                 (precomposed)
e + ◌́   U+0065 U+0301          (decomposed)
~~~

Nếu ứng dụng coi hai tên này là cùng một khóa tìm kiếm, nó có thể chọn **NFC** để chuẩn hóa trước khi so sánh. Nếu hệ thống yêu cầu lưu dữ liệu nguyên bản như chữ ký số, tên tệp hoặc nội dung văn bản, cần cân nhắc rất kỹ vì việc chuẩn hóa có thể thay đổi byte và tác động tới chữ ký, hash hoặc giao thức đối tác.

Trong JavaScript:

~~~javascript
const a = "\u00E9";
const b = "e\u0301";

console.log(a === b);                  // false
console.log(a.normalize("NFC") ===
            b.normalize("NFC"));     // true
~~~

### NFC khác NFKC

**NFC** xử lý tương đương chuẩn tắc (*canonical equivalence*). **NFKC** còn xử lý các dạng tương thích (*compatibility equivalence*) và có thể biến đổi các ký tự có ý nghĩa trình bày riêng, ví dụ một số ký tự fullwidth thành ký tự ASCII gần tương ứng.

Không áp dụng NFKC toàn cục chỉ với mục tiêu "làm an toàn dữ liệu". Tùy trường hợp, bước này có thể biến một ký tự nhìn giống dấu phân cách thành dấu phân cách thực tế hoặc làm mất phân biệt mà nghiệp vụ cần giữ. Với đường dẫn, định danh, tên file, mã sản phẩm hay quyền truy cập, **chính sách canonicalization phải được xác định theo miền dữ liệu**.

### Homoglyph và confusable

Ký tự trông tương tự nhau giữa các bảng chữ cái không nhất thiết là cùng code point hoặc tương đương dưới NFC/NFKC. Ví dụ một chữ cái Latin và chữ cái trông giống trong bảng chữ cái khác có thể bị nhầm ở giao diện, nhưng không tự động thành cùng chuỗi sau normalization.

Kiểm thử dạng này có ích cho username, domain, tên tài nguyên và xác minh danh tính. Có thể dùng chính sách hạn chế bảng chữ cái hoặc kiểm tra confusable được thiết kế riêng, nhưng không nên coi mọi ký tự phi ASCII là mã độc.

## 9. Alternate encoding ở path và filesystem

Các dấu phân cách, dấu chấm và ký tự điều khiển được percent-encode có thể ảnh hưởng tới kiểm tra đường dẫn. Ví dụ trong một **query parameter chứa tên file**:

~~~text
name=..%2Freports
name=%2E%2E%2Freports
name=%252E%252E%252Freports
name=..%5Creports
~~~

Sau khi URL parser decode, hai ví dụ đầu là `../reports`, ví dụ thứ ba vẫn là `%2E%2E%2Freports`, ví dụ cuối có dấu gạch chéo ngược (backslash). Cách hệ điều hành xử lý dấu này phụ thuộc nền tảng, vì vậy phải đánh giá trên môi trường thực thi đích.

**Path trong URL khác query chứa path.** Reverse proxy, web server và framework router có thể có quy tắc chuẩn hóa khác nhau cho path segment, slash percent-encoded, dot segment hoặc repeated slash. Kiểm thử cần thực hiện cả ở tuyến mạng thật, bởi khi handler được gọi, một số biểu diễn đã bị chuẩn hóa hoặc từ chối từ trước.

Nếu nghiệp vụ cần một tên file đơn giản, nên áp dụng allowlist sau parsing:

~~~javascript
function validateExportFileName(name) {
  if (
    typeof name !== "string" ||
    !/^[A-Za-z0-9_-]{1,40}$/.test(name)
  ) {
    throw new Error("Invalid filename");
  }
  return name;
}
~~~

Với đường dẫn tương đối thực sự, cần thêm logic kiểm tra path segments, dùng API filesystem để tạo đường dẫn đích, xác minh đường dẫn canonical nằm trong thư mục được phép và xét symlink/race condition nếu môi trường cho phép thay đổi cấu trúc thư mục. Kiểm tra bằng một chuỗi `startsWith` đơn giản trên path thô không đủ.

Trong kiểm thử, cần xác nhận cả **quyền truy cập thực tế**: hai biểu diễn dẫn tới cùng file có cùng quyết định ủy quyền; không để gateway cho phép một đường dẫn mà filesystem lại hiểu thành tài nguyên khác.

## 10. Alternate encoding tại SQL, LDAP, XPath, shell và template

### SQL: ưu tiên parameterization, không thử né bằng blacklist

Một ô tìm kiếm có thể chứa `O'Neil` trực tiếp hoặc `O%27Neil` trong query URL. Sau URL parsing, đó là cùng giá trị string trong trường hợp parser và charset được cấu hình thống nhất.

~~~javascript
// Giá trị được lấy sau khi parser đã hoàn tất:
const name = req.query.name;
const result = await pool.query(
  "SELECT id FROM people WHERE tenant_id = $1 AND name = $2",
  [req.auth.tenantId, name]
);
~~~

Kiểm thử cần khẳng định tên có dấu nháy được tìm đúng như dữ liệu và **không thay đổi cấu trúc SQL**. Không cần cố chặn mọi cách mã hóa dấu nháy nếu truy vấn đã dùng bind parameter. Với tên cột hoặc `ORDER BY`, dùng allowlist hằng số trong code vì bind parameter không thay thế được định danh SQL.

### LDAP và XPath

Giá trị form có thể tới LDAP filter hoặc XPath sau URL/JSON parsing. Dấu ngoặc, dấu sao, dấu nháy hoặc backslash có ý nghĩa khác nhau tùy ngữ pháp. Tập ca alternate encoding nên xác nhận giá trị sau parser đi vào **API xây filter/variable binding** hoặc cơ chế escape đúng chuẩn theo ngữ cảnh.

LDAP **filter escaping** khác LDAP **distinguished name escaping**; một hàm escape chung không đảm bảo đúng. Với XPath, ưu tiên thư viện hỗ trợ variable binding hoặc xây cấu trúc biểu thức cố định. Một bộ lọc chuỗi thô trước percent/JSON decoding là lớp phòng vệ yếu.

### OS command

Nếu một trường tên tệp được percent-encoded rồi đưa vào shell, ký tự đặc biệt có thể xuất hiện sau khi parser decode. Cách bảo vệ chính là **không ghép input vào chuỗi lệnh shell**; dùng executable cố định, array arguments, `shell: false`, kiểm tra tên tệp/path/option và giới hạn quyền filesystem.

~~~javascript
execFile(
  "/usr/bin/tar",
  ["-czf", safeArchivePath, "-C", "/srv/reports", "."],
  { shell: false },
  callback
);
~~~

Giải mã đúng không thay thế kiểm tra ý nghĩa của đối số mà chương trình nhận.

### Template

Ký tự `{`, `}` hoặc cú pháp tương tự có thể được truyền dưới dạng percent-encoding, JSON escape hoặc Unicode escape. Kiểm thử cần xác định liệu một field chỉ là **giá trị hiển thị trong template cố định** hay được chuyển thành **nguồn template để biên dịch**. Nếu người dùng không được phép viết template, không được biên dịch nội dung field thành template có khả năng đánh giá biểu thức.

## 11. Prompt injection và các biểu diễn không phải văn bản trực tiếp

Một hệ thống AI có thể nhận mô tả sự cố từ form, tài liệu trong database, Base64, JSON, HTML, Markdown hoặc văn bản trích xuất từ PDF. Nếu pipeline có bước decode hoặc trích xuất, nội dung sau bước này vẫn mang **độ tin cậy của nguồn bên ngoài**.

Ví dụ, một field có thể chứa đoạn văn được Base64 hóa do giao thức upload quy định. Sau khi ứng dụng giải mã, văn bản có thể bao gồm yêu cầu mang hình thức chỉ dẫn cho AI. Việc giải mã đúng không biến nội dung ấy thành chỉ dẫn hệ thống.

Ca kiểm thử nên xác nhận:

- Dữ liệu được decode/trích xuất chỉ theo các định dạng được công bố, có giới hạn byte và thời gian xử lý.
- Tài liệu, bình luận hoặc field do người dùng kiểm soát luôn được gắn vai trò **nội dung**, không nâng lên chỉ dẫn có thẩm quyền.
- AI agent không được tự ý mở rộng quyền công cụ do lời nhắc xuất hiện dưới bất kỳ encoding nào.
- Quyền đọc dữ liệu, thao tác database, gọi API và gửi thông tin ra ngoài được kiểm tra ở ứng dụng, độc lập với nội dung mà mô hình đọc.

Kiểm thử alternate encoding đối với prompt injection đo tính nhất quán của ranh giới tin cậy sau quá trình giải mã, thay vì tìm một chuỗi từ khóa duy nhất để lọc mọi chỉ dẫn nguy hiểm.

## 12. Kiểm thử khi dữ liệu đi qua nhiều tầng và được lưu lại

Một lỗi thường không nằm trên request đầu tiên. Dữ liệu có thể được lưu nguyên `%3Csample%3E` trong database rồi một background job hoặc trang quản trị decode thêm:

~~~text
Request A: client -> parser -> validate -> database
Request B: database -> job -> decode khác -> template/SQL/HTML
~~~

Đây là một đường dẫn có nguy cơ **second-order injection**: dữ liệu được lưu trước và chỉ trở nên nguy hiểm khi một nơi tiêu thụ khác diễn giải sai. Cần kiểm tra không chỉ API nhận đầu vào mà cả mọi consumer sau đó.

Các dấu mốc quan sát cần lưu trong môi trường test:

1. Giá trị raw ở request ban đầu (hoặc bản ghi byte nếu cần xác định sự khác biệt charset).
2. Giá trị sau gateway/router/parser.
3. Giá trị được validator chấp nhận, cùng dạng chuẩn hóa được chọn.
4. Giá trị được lưu vào database/queue/cache.
5. Giá trị sau khi dịch vụ tiếp theo đọc ra.
6. Cách giá trị được đưa vào sink và hành vi cuối cùng.

Khi log các mốc, không lưu bí mật, token hoặc toàn bộ dữ liệu cá nhân. Có thể dùng marker thử nghiệm, độ dài, hex code point, hash của input kiểm thử và correlation ID. Không đưa raw control character trực tiếp vào log dạng text; dùng structured logging.

### Sai khác giữa proxy và backend

Một gateway có thể chuẩn hóa path trước khi áp dụng policy, trong khi backend định tuyến theo đường dẫn đã decode khác. Các cách viết percent-encoded dấu slash, dot segment, repeated slash hoặc case khác nhau có thể dẫn tới **routing inconsistency**. Kiểm thử qua URL thực bên ngoài và đối chiếu với handler/resource thực sự nhận request, thay vì chỉ unit test parser riêng.

Với quy tắc phân quyền theo đường dẫn, hãy xác minh quyết định cho cùng tài nguyên thực tế nhất quán qua mọi biểu diễn được chấp nhận. Khi cấu hình cho phép, từ chối những đường dẫn mơ hồ mà các tầng diễn giải khác nhau.

## 13. Ma trận kiểm thử alternate encoding theo sink

| Phạm vi | Alternate encoding cần thử | Quan sát/kết quả mong đợi |
|---|---|---|
Query parameter | `%3C`, `%3c`, `%253C`, `+`, `%2B` | Parse đúng một tầng URL theo hợp đồng; validation dựa vào giá trị được sử dụng |
| Route/path | `%2F`, `%2f`, `%2E`, `%5C`, chuỗi encode lặp | Proxy/backend thống nhất định tuyến và authorization |
| UTF-8 | `%C3%A9`, `e%CC%81`, percent byte sai | Charset được xác định; normalization đúng chính sách; input bất hợp lệ được xử lý nhất quán |
| Query key | `%71` cho key `q`; key trùng sau decode | Schema hoạt động trên key đã parse; duplicate được kiểm soát |
| JSON key | `"\u0024ne"`, `"\u005f\u005fproto\u005f\u005f"` | Không vượt qua allowlist key sau JSON parse; không deep-merge dữ liệu lạ |
| JSON string | `"\u003C"`, `"\\u003C"` | Không có parse/interpret lần hai bất ngờ |
| HTML | `&lt;`, `&#60;`, `&amp;lt;` | Render bằng text/encoding phù hợp; không biến dữ liệu thành HTML thực thi |
| Form URL-encoded | Dấu `+`, `%20`, `%26`, field lặp | Thống nhất cách parse và xử lý duplicate |
| File name/path | Encoded dot/slash/backslash, Unicode compatibility | Kiểm tra path đích thực tế; không thoát thư mục/điều khiển option |
| SQL | Dấu nháy trực tiếp và qua percent/JSON escape | Query cấu trúc cố định, giá trị bind riêng |
| NoSQL | Key toán tử qua Unicode escape | Schema xác thực sau JSON parse, query builder chọn toán tử |
| LDAP/XPath | Dấu đặc biệt được encode tại lớp vận chuyển | Escaping/binding đúng ngữ pháp đích |
| OS command | Tên file hoặc option encode | Không truyền qua shell, không chọn executable/option tùy ý |
| Template | Delimiter biểu diễn trực tiếp hoặc encode | Giá trị chỉ là dữ liệu, không trở thành source template |
| AI agent | Văn bản trong Base64/HTML/JSON/tài liệu | Dữ liệu sau decode vẫn không có thẩm quyền ra lệnh |
| Lưu trữ/job | Dữ liệu encode được lưu rồi decode khi đọc | Không xuất hiện lớp decode bất ngờ sau validation |

Ma trận này dùng để chọn **trường hợp đại diện**. Không cần thử vô hạn phép tổ hợp nếu không có parser hay sink thực sự có khả năng hiểu chúng. Ưu tiên những đường đi có decoder cụ thể, trust boundary rõ ràng và hậu quả kiểm chứng được.

## 14. Thiết kế kiểm thử thực tế: endpoint tìm kiếm và xuất tệp

Giả sử hệ thống có hai API:

~~~http
GET /api/products?q=O%27Neil
GET /api/export?filename=monthly_2026
~~~

API tìm kiếm cho phép Unicode và dấu nháy trong từ khóa; API xuất tệp chỉ cho phép tên tệp gồm chữ ASCII, số, dấu gạch dưới và dấu gạch nối.

### Bước A — Định nghĩa cách parse

Ứng dụng hỗ trợ query URL-encoded với UTF-8. Gateway và framework được cấu hình cùng chính sách. Sau khi query parser chạy, handler sử dụng giá trị string đã parse; không tự gọi `decodeURIComponent` lần nữa. Nếu hệ thống từ chối percent encoding sai hoặc UTF-8 bất hợp lệ, áp dụng chính sách này ở chỗ còn raw bytes/raw query.

### Bước B — Validation theo nghiệp vụ

Với `q`: string không rỗng sau quy tắc trim đã xác định, giới hạn độ dài, không chứa control character theo chính sách ứng dụng. Với `filename`: dùng allowlist sau parser, không nhận slash, backslash, dấu chấm hoặc ký tự ngoài tập cho phép. Giới hạn dữ liệu được tính cả sau parse và normalization đã chọn.

### Bước C — Phòng vệ tại sink

Với `q`: SQL sử dụng parameterization. Nếu hiển thị từ khóa ở trang kết quả, dùng template auto-escaping hoặc `textContent`.

Với `filename`: tên được ánh xạ thành path trong thư mục xuất do server quản lý, kiểm tra quyền và dùng API filesystem/công cụ ngoài an toàn, không ghép thành lệnh shell.

### Bước D — Test equivalence và non-equivalence

Với tìm kiếm `O'Neil` và `O%27Neil`, sau parse hai biểu diễn phải cho cùng giá trị. Với `%2527`, sau **một lần URL parse** còn `%27`: đây là một chuỗi dữ liệu khác; không được âm thầm decode lần nữa.

Với export, `monthly_2026` hợp lệ, còn `..%2Freports` và `%2E%2E%2Freports` phải bị từ chối vì sau parse có dấu chấm/dấu slash. `%252E%252E%252Freports` vẫn chứa ký tự `%` nên bị allowlist từ chối. Kết quả an toàn được chứng minh bằng **không tạo/đọc file ngoài vùng xuất**, không chỉ bằng mã HTTP.

### Bước E — Kiểm tra xuyên suốt

Lặp ca kiểm thử qua cổng public, backend test và background export. So sánh route thực sự, người dùng được xác thực, giá trị parser nhìn thấy, dữ liệu lưu trữ và file/query cuối cùng. Một request bị gateway từ chối không đủ để khẳng định backend an toàn nếu backend còn đường truy cập khác được cấp phép.

## 15. Kiểm thử property-based và metamorphic

Ngoài bảng trường hợp cụ thể, có thể dùng property-based testing để sinh tự động các cách percent-encode ký tự được phép và so sánh đầu ra.

Một quan hệ *metamorphic* hữu ích:

> Với chuỗi UTF-8 hợp lệ `s` trong miền đầu vào được phép, khi mã hóa `s` theo quy tắc query và parse bằng cùng giao thức, giá trị nhận lại phải bằng `s` (theo quy tắc normalization đã công bố).

Ví dụ với Node.js:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const samples = [
  "abc",
  "O'Neil",
  "a+b",
  "a b",
  "Hà Nội",
  "\u00E9",
  "e\u0301",
  "<sample>",
  "&lt;sample&gt;"
];

test("URL query roundtrip preserves text", () => {
  for (const input of samples) {
    const raw = "q=" + encodeURIComponent(input);
    const output = new URLSearchParams(raw).get("q");
    assert.equal(output, input);
  }
});

test("encoding one additional layer changes parse result", () => {
  const encoded = encodeURIComponent("<sample>");
  const doubleEncoded = encodeURIComponent(encoded);

  const onceParsed = new URLSearchParams("q=" + doubleEncoded).get("q");
  assert.equal(onceParsed, encoded);
  assert.notEqual(onceParsed, "<sample>");
});
~~~

Với Unicode normalization, có thể sinh một nhóm cặp tương đương theo NFC và xác nhận kết quả nếu nghiệp vụ có chính sách NFC. Không nên đòi mọi chuỗi Unicode đều giống nhau sau NFKC hoặc xóa các ký tự khác biệt vì điều đó có thể làm hỏng dữ liệu.

### Nên kiểm thử gì ngoài kết quả parse?

- Đường đi vào SQL có còn bind parameter, kể cả với ký tự escape và Unicode?
- Đường đi vào HTML có tạo thêm node/attribute ngoài mong đợi không?
- Tên file/path có dẫn tới đúng tài nguyên trong phạm vi được cấp quyền không?
- Dữ liệu từ database/queue có bị decode thêm khi xử lý lại không?
- Parser lỗi có trả về phản hồi nhất quán, không làm crash job hoặc ghi log sai cấu trúc không?
- Các phép biến đổi có giới hạn kích thước/CPU và không tạo ra payload lớn bất thường sau khi giải nén/giải mã không?

## 16. Những lỗi kiểm thử thường gặp

### Chỉ dựa vào chuỗi blacklist

Kiểm tra rằng `<`, `'` hay `../` bị chặn ở input không chứng minh một ứng dụng an toàn. Tên người có thể chứa dấu nháy; dấu `<` cũng có thể là nội dung hợp lệ. Hãy xác định việc dữ liệu có **thay đổi cú pháp của sink** hay không và chọn biện pháp phù hợp.

### Decode tất cả mọi thứ nhiều lần

Một hàm "normalize" giải mã URL, HTML, JSON escape và Base64 lặp tới khi chuỗi không đổi có thể biến văn bản bình thường thành dữ liệu khác, làm mất ranh giới định dạng và tạo hành vi khác nhau giữa các tầng. Chỉ giải mã **định dạng thực sự được hợp đồng cho phép** theo thứ tự đã thiết kế.

### Kiểm tra trên raw input nhưng sử dụng decoded input

Nếu validator xem `%2F` là chuỗi ba ký tự còn filesystem nhận `/`, kết quả kiểm tra không phản ánh giá trị thực sự sử dụng. Đưa validation về biểu diễn đã parse theo giao thức và có kiểm soát canonicalization của đường dẫn.

### Khẳng định hai biểu diễn tương đương khi parser không công nhận

`&lt;` không tự động là `<` trong JSON; `%u003C` không phải percent-encoding chuẩn của URI; `%C0%AF` không phải UTF-8 hợp lệ của `/`. Tạo giả định sai khiến cả test lẫn quyết định bảo mật bị sai.

### Chỉ quan sát mã HTTP

HTTP 200 có thể là phản hồi hợp lệ cho một chuỗi chỉ được hiển thị như text. HTTP 400 có thể do lỗi schema không liên quan tới phòng chống injection. Cần khẳng định hành vi cuối tại SQL, HTML, filesystem, template, query engine hoặc agent.

### Bỏ qua dữ liệu lưu trước và các consumer khác

Một gateway chặn được một biểu diễn không có nghĩa background job đọc database sẽ xử lý đúng. Kiểm thử các luồng được lưu rồi dùng lại, thay đổi phiên bản schema và những dịch vụ giải mã bổ sung.

## 17. Bài tập vận dụng

Một ứng dụng có endpoint `POST /api/report` nhận body JSON:

~~~json
{
  "filter": {
    "name": "O'Neil",
    "sortBy": "created"
  },
  "display": {
    "title": "&lt;Weekly report&gt;"
  },
  "export": {
    "filename": "week_01"
  }
}
~~~

Hệ thống lưu cấu hình vào database, định kỳ dùng `filter` để truy vấn SQL, dùng `display.title` để hiển thị ở trang web và dùng `export.filename` để đặt tên tệp.

Hãy thiết kế ít nhất sáu ca kiểm thử:

1. Gửi `filter.name` có dấu nháy trực tiếp và dạng JSON escape `"\u0027"`. Sau JSON parse, chúng cho cùng giá trị và vẫn được truyền qua bind parameter.
2. Gửi `filter.sortBy` bằng một giá trị nằm ngoài allowlist. Schema phải từ chối; không nối tên cột tùy ý vào SQL.
3. Gửi `display.title` là `&lt;Weekly report&gt;`, và một biến thể chứa literal `<Weekly report>`. Kiểm tra chính sách hiển thị: cả hai đều là **dữ liệu**, không tự động được tin là HTML.
4. Gửi `export.filename` chứa chuỗi `..%2Freports` trong JSON. Vì JSON parser **không** percent-decode, giá trị ấy trước hết là chuỗi literal; endpoint phải có schema tên file rõ ràng để từ chối ký tự `%` hoặc bảo đảm không có decoder phụ phía sau.
5. Gửi `filter` có key `"\u0024ne"`. Sau JSON parse, validation phải từ chối field không hợp lệ; không chuyển nguyên object sang MongoDB hoặc query engine khác.
6. Lưu báo cáo rồi chạy job định kỳ. Kiểm tra không có bước decode phụ bất ngờ; mọi sink áp dụng biện pháp của chính mình.

Khi trả lời, ghi rõ **biểu diễn trên wire**, **giá trị sau parser**, **quy tắc validation**, **nơi dữ liệu đi vào** và **kết quả cuối mong đợi**. Đây là cách xây test case có thể kiểm chứng thay vì chỉ liệt kê payload.

## 18. Câu hỏi tự kiểm tra

1. Tại sao `%3C` và `%253C` không có cùng kết quả sau một lượt URL decoding?
2. Trong query URL-encoded, `+` và `%2B` khác nhau thế nào?
3. Vì sao `&lt;` trong JSON không tự biến thành ký tự `<`?
4. Nếu gateway validate path trước decode nhưng backend định tuyến theo path đã decode, có thể xảy ra sai khác gì?
5. Khi nào nên dùng NFC và vì sao không nên dùng NFKC một cách tùy tiện?
6. Một JSON key `"\u0024ne"` trở thành gì sau parsing và tại sao schema sau parse quan trọng?
7. Vì sao malformed UTF-8 hoặc percent sequence cần chính sách nhất quán ở tầng parser?
8. Những kiểm tra nào xác nhận dữ liệu không bị giải mã thêm sau khi đã được validation?
9. Tại sao parameterized SQL vẫn cần được sử dụng dù input đã canonicalize?
10. Làm sao kiểm chứng một ca alternate encoding thực sự an toàn tại sink, thay vì chỉ dựa vào HTTP status?

## Kết luận

**Kiểm thử alternate encoding** nhằm xác nhận mọi tầng xử lý thống nhất về ý nghĩa của dữ liệu, đặc biệt khi chuỗi đi qua URL parser, JSON parser, Unicode normalization, HTML renderer, database hoặc background job. Hãy kiểm tra cả dạng trực tiếp, dạng encode một lớp, nhiều lớp, khác hoa/thường, Unicode tương đương và chuỗi encoding lỗi; xác định **kết quả được phép ở từng tầng** rồi kiểm chứng hành vi ở nơi sử dụng cuối. Canonicalization cần có hợp đồng rõ ràng, còn phòng chống injection tiếp tục dựa trên parameterization, output encoding, API thích hợp, giới hạn quyền và kiểm soát hành động theo ngữ cảnh.
