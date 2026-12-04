# Xử lý JSON hoặc dữ liệu có cấu trúc bằng công cụ phù hợp

Khi làm việc với shell, bạn có thể gặp một API trả JSON, một CLI in danh sách tài nguyên, một tệp cấu hình có đối tượng lồng nhau hoặc một luồng sự kiện dạng JSON Lines. Một cách làm dễ mắc lỗi là dùng `grep`, `cut` hoặc `sed` để tìm những từ như `"name"` trong dữ liệu:

~~~bash
# Không nên coi đây là parser JSON đáng tin cậy:
grep '"name"' response.json | cut -d '"' -f 4
~~~

Lệnh này có thể hoạt động với một ví dụ đơn giản, nhưng dễ sai ngay khi JSON đổi thứ tự thuộc tính, có nhiều đối tượng lồng nhau, chuỗi chứa dấu nháy escape, dữ liệu nằm trên một dòng hoặc có ký tự Unicode. **JSON có cấu trúc và kiểu dữ liệu; không phải bảng text có cột cố định.**

Trên Bash/Unix-like, **`jq`** là một công cụ phổ biến để đọc, lọc, biến đổi và sinh JSON. Trong **PowerShell**, có `ConvertFrom-Json`, `ConvertTo-Json` và pipeline đối tượng. Trong **Python**, thư viện chuẩn `json` phù hợp với script cần validation, logic phức tạp và kiểm soát lỗi. Chọn đúng công cụ giúp bạn giữ dữ liệu nguyên vẹn, tránh lỗi quoting, xử lý được mã thoát và xây pipeline tự động hóa dễ kiểm tra.

Bài này thuộc chương **Xử lý dữ liệu** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nó kết nối kiến thức shell, đường dẫn, quoting, biến môi trường, luồng stdin/stdout/stderr, pipeline và exit status để xử lý JSON an toàn trên nhiều nền tảng.

> **Phạm vi:** Các ví dụ `jq` dành cho phiên bản phổ biến 1.6+ và tương thích trong phần lớn trường hợp với jq 1.7+. PowerShell có khác biệt giữa Windows PowerShell 5.1 và PowerShell 7+ ở một số tham số/encoding. Các lệnh chỉ xử lý dữ liệu thử nghiệm; không tự gửi yêu cầu mạng, cài thêm công cụ hoặc thay đổi cấu hình hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dữ liệu **text thuần**, **JSON**, **JSON Lines/NDJSON**, **CSV**, **XML** và **YAML** để chọn parser phù hợp.
- Hiểu kiểu JSON: object, array, string, number, Boolean và `null`; phân biệt **thuộc tính thiếu** với **thuộc tính có giá trị null**.
- Kiểm tra cú pháp JSON, trích giá trị, lọc mảng và dựng đối tượng mới bằng `jq`.
- Dùng đúng các tùy chọn `jq -r`, `-c`, `-e`, `-s`, `-n`, `--arg` và `--argjson`.
- Giữ đúng kiểu dữ liệu và ranh giới đối số khi truyền giá trị từ biến Bash vào biểu thức jq.
- Xử lý JSON trong PowerShell bằng đối tượng .NET/PowerShell thay vì tách chuỗi trên terminal.
- Dùng Python `json` để xác thực, xử lý lỗi, làm việc với file và JSON Lines.
- Kiểm soát stdin/stdout/stderr, encoding UTF-8, exit status, dữ liệu lớn và các rủi ro khi chuyển đổi định dạng.
- Viết pipeline xử lý cấu hình/API có thể kiểm tra, không che lỗi và không thực thi nội dung dữ liệu như mã shell.

## 2. Trước tiên hãy xác định định dạng dữ liệu

| Định dạng | Ví dụ điển hình | Công cụ phù hợp |
| --- | --- | --- |
| Văn bản dòng đơn giản | Một tên tài nguyên trên mỗi dòng | `grep`, `sort`, `awk`, `wc` nếu hợp đồng dữ liệu rõ |
| **JSON** | `{"name":"api","enabled":true}` | `jq`, PowerShell `ConvertFrom-Json`, Python `json` |
| **JSON Lines / NDJSON** | Mỗi dòng là **một JSON value** độc lập | `jq -c`, parser JSON theo từng dòng |
| **CSV** | Header và các dòng có trường được quote | PowerShell `Import-Csv`, Python `csv`, công cụ CSV |
| **XML** | Thẻ, thuộc tính, namespace | XML parser, XPath, `xmlstarlet` nếu có |
| **YAML** | Cấu hình có indentation, list, mapping | Parser YAML hoặc `yq` có triển khai/phiên bản đã xác nhận |
| Log text tự do | Dòng message với format ứng dụng riêng | Công cụ regex/parser log phù hợp với hợp đồng |

**Không nên dùng parser của định dạng khác chỉ vì văn bản trông tương tự.** CSV có thể chứa dấu phẩy và xuống dòng trong trường có quote; JSON có thể có object nhiều tầng và chuỗi escape; XML có namespace và entity; YAML có ngữ nghĩa kiểu dữ liệu riêng.

### Câu hỏi cần trả lời trước khi viết lệnh

1. Đầu vào là **một JSON document**, nhiều JSON value nối tiếp, hay một JSON value trên mỗi dòng?
2. Dữ liệu có **schema** đã được thỏa thuận không?
3. Cần xuất **JSON hợp lệ** cho máy đọc, hay chỉ một chuỗi để người xem?
4. Có trường nào là **bí mật** hoặc có giá trị có thể chứa newline/tab/ký tự đặc biệt không?
5. Tập dữ liệu có vừa bộ nhớ không?
6. Dữ liệu đến từ file, stdin, HTTP hay output CLI?
7. Điều gì được coi là thành công: JSON hợp lệ, có kết quả, hay một điều kiện Boolean phải là true?

Các câu hỏi này quyết định cách chọn tool, quoting và xử lý exit status.

## 3. JSON là dữ liệu có cấu trúc và có kiểu

JSON chuẩn có các kiểu dữ liệu:

| Kiểu | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Object | `{"service":"api"}` | Tập cặp khóa–giá trị, khóa là chuỗi |
| Array | `["viewer","operator"]` | Danh sách có thứ tự |
| String | `"Lan Nguyen"` | Chuỗi Unicode với escape theo cú pháp JSON |
| Number | `3`, `-2.5` | Giá trị số; không có kiểu integer/float tách biệt trong đặc tả JSON |
| Boolean | `true`, `false` | Giá trị logic, không phải chuỗi |
| Null | `null` | Giá trị null tường minh |

Đừng nhầm:

~~~json
{
  "retries": 3,
  "retriesText": "3",
  "enabled": false,
  "enabledText": "false",
  "owner": null,
  "ownerText": "null",
  "empty": "",
  "zero": 0
}
~~~

`3` khác `"3"`; `false` khác `"false"`; `null` khác `"null"`. Nếu một script đọc mọi thứ bằng `grep` rồi xuất thành text, thông tin kiểu dữ liệu có thể bị mất mà không dễ nhận ra.

### JSON hợp lệ khác đối tượng JavaScript literal

JSON chuẩn không cho phép comment, dấu phẩy thừa ở cuối array/object, khóa không có dấu nháy kép hoặc các giá trị đặc biệt như `NaN` và `Infinity`. Ví dụ không hợp lệ:

~~~javascript
{
  service: 'api',
  retries: 3, // comment
}
~~~

Một số thư viện chấp nhận phần mở rộng không chuẩn khi đọc/ghi; với giao tiếp giữa hệ thống, nên tạo **JSON chuẩn** và kiểm tra đầu vào bằng parser có hành vi được xác nhận.

## 4. Bộ dữ liệu mẫu dùng xuyên suốt bài

Tạo một tệp `service.json` trong thư mục thử nghiệm do bạn kiểm soát:

~~~bash
cat > service.json <<'JSON'
{
  "service": "billing-api",
  "enabled": true,
  "maxRetries": 3,
  "owner": null,
  "tags": {
    "region": "ap-southeast-1",
    "tier": "staging"
  },
  "users": [
    {
      "id": 101,
      "name": "Lan Nguyen",
      "active": true,
      "roles": ["viewer", "operator"]
    },
    {
      "id": 102,
      "name": "Minh",
      "active": false,
      "roles": []
    },
    {
      "id": 103,
      "name": "Mai",
      "active": true,
      "roles": ["viewer"]
    }
  ]
}
JSON
~~~

Dấu `<<'JSON'` là **here-document có delimiter được quote**: Bash ghi dữ liệu literal vào file, không mở rộng `$HOME` hay `$(...)` trong nội dung.

**Lưu ý an toàn:** `> service.json` có thể ghi đè file cùng tên nếu đã tồn tại. Hãy làm trong thư mục thực hành riêng, dùng dữ liệu không nhạy cảm và chọn tên file không trùng tài liệu cần giữ. Những ví dụ tiếp theo giả định đã có `service.json` với nội dung trên.

Sơ đồ dữ liệu:

~~~mermaid
flowchart TD
    A["service.json: object"] --> B["service: string"]
    A --> C["enabled: boolean"]
    A --> D["maxRetries: number"]
    A --> E["owner: null"]
    A --> F["tags: object"]
    A --> G["users: array"]
    F --> H["region, tier: string"]
    G --> I["user: object"]
    I --> J["id, name, active, roles"]
~~~

## 5. Chọn `jq` trên Bash/Unix-like

`jq` là công cụ dòng lệnh chuyên xử lý JSON. Trong một pipeline, nó có thể đọc JSON từ stdin hoặc file, chạy một **filter** và ghi kết quả ra stdout.

Kiểm tra xem công cụ đã có chưa:

~~~bash
command -v jq
jq --version
~~~

Nếu `command -v jq` không tìm được lệnh, cần cài theo quy trình/phần mềm được cho phép trên môi trường của bạn; đừng giả định jq là builtin của Bash. Python có mô-đun `json` trong thư viện chuẩn nếu Python đã được cài.

### `jq .`: kiểm tra và in lại JSON

~~~bash
jq '.' service.json
~~~

Dấu `.` là **identity filter**: trả về giá trị JSON đầu vào. Ở chế độ thông thường, jq có thể trình bày output theo dạng dễ đọc và chuẩn hóa khoảng trắng.

Đọc từ pipeline:

~~~bash
cat service.json | jq '.'
~~~

Cách này hoạt động nhưng có thể đơn giản hóa thành:

~~~bash
jq '.' service.json
~~~

vì jq tự mở file. Khi producer thực sự tạo dữ liệu qua stdout thì pipeline mới có ích:

~~~bash
printf '%s\n' '{"ok":true,"count":2}' | jq '.'
~~~

Nếu input không phải JSON hợp lệ, jq báo parse error qua stderr và thường trả mã thoát khác 0. **Mã thoát cần được kiểm tra**, nhất là khi jq là một bước của pipeline.

## 6. Truy cập thuộc tính và phần tử mảng

Các filter thường gặp:

~~~bash
jq '.service' service.json
jq '.enabled' service.json
jq '.maxRetries' service.json
jq '.tags.region' service.json
jq '.users[0]' service.json
jq '.users[0].name' service.json
~~~

Ví dụ:

| Filter | Dạng kết quả JSON |
| --- | --- |
| `.service` | `"billing-api"` |
| `.enabled` | `true` |
| `.maxRetries` | `3` |
| `.tags.region` | `"ap-southeast-1"` |
| `.users[0].name` | `"Lan Nguyen"` |
| `.users[1].roles` | `[]` |

### Thuộc tính có dấu cách hoặc dấu gạch ngang

Không phải khóa JSON nào cũng là identifier đơn giản. Dùng truy cập bằng chuỗi:

~~~bash
printf '%s\n' '{"trace-id":"abc-123","display name":"Billing"}' |
  jq '.["trace-id"], .["display name"]'
~~~

Cú pháp `.["trace-id"]` và `.["display name"]` an toàn về mặt cú pháp truy cập tên thuộc tính. Không ép mọi khóa JSON thành cú pháp `.key` khi tên khóa có dấu trừ, dấu cách hoặc ký tự đặc biệt.

### Mảng dùng chỉ số bắt đầu từ 0

~~~bash
jq '.users[0].id' service.json
jq '.users[2].name' service.json
~~~

Với dữ liệu mẫu, các giá trị là `101` và `"Mai"`. Tuy nhiên **không giả định array luôn có phần tử**; truy cập ngoài phạm vi có thể cho `null`, và một số phép toán trên kiểu dữ liệu sai có thể báo lỗi.

## 7. Lấy chuỗi để dùng trong Bash: `jq -r`

Theo mặc định, jq in kết quả là **JSON**. Một string xuất hiện kèm dấu nháy kép:

~~~bash
jq '.service' service.json
# "billing-api"
~~~

Để lấy nội dung string **không bao gồm dấu nháy JSON**, dùng `--raw-output` hoặc `-r`:

~~~bash
jq -r '.service' service.json
# billing-api
~~~

Khi gán vào biến Bash:

~~~bash
service=$(jq -r '.service' service.json) || exit 1
printf 'Service: <%s>\n' "$service"
~~~

Dấu `"$service"` giữ nguyên toàn bộ giá trị thành **một đối số** khi in hoặc dùng trong lệnh khác.

### `-r` không đảm bảo output là một chuỗi duy nhất

Nếu filter trả array, number, Boolean hoặc null, `-r` có thể in dạng text tương ứng. Chẳng hạn:

~~~bash
jq -r '.owner' service.json
# null
~~~

Kết quả hiển thị là chữ `null` dù dữ liệu gốc mang giá trị JSON null. Vì vậy đừng dùng `jq -r` rồi **đoán kiểu từ nội dung hiển thị**.

Nếu một trường **phải là string**, hãy kiểm tra kiểu bằng jq trước:

~~~bash
if service=$(
  jq -er '.service | select(type == "string" and length > 0)' service.json
); then
  printf 'Service hợp lệ: %s\n' "$service"
else
  printf 'Thiếu service hoặc service không hợp lệ\n' >&2
  exit 2
fi
~~~

`-e` giúp phản ánh kết quả filter theo exit status. Trong ví dụ, filter chỉ phát ra giá trị khi nó là một string **khác rỗng**. Nếu không có giá trị phù hợp, jq `-e` trả trạng thái thất bại theo quy tắc của jq.

**Giới hạn:** Chuỗi JSON có thể chứa ký tự newline; đưa qua `-r` rồi dùng từng dòng như từng bản ghi có thể làm mất ranh giới. Khi trao đổi đối tượng có cấu trúc, ưu tiên giữ **định dạng JSON/JSONL** thay vì chuỗi raw không có delimiter.

## 8. Duyệt mảng và lọc đối tượng bằng `.[]` và `select`

Để lấy từng user:

~~~bash
jq '.users[]' service.json
~~~

`.users[]` phát lần lượt từng phần tử của mảng `users` thành các **giá trị JSON riêng**. Đây là cách làm việc điển hình của jq: filter có thể cho **0, 1 hoặc nhiều kết quả**.

Lấy tên:

~~~bash
jq -r '.users[] | .name' service.json
~~~

Kết quả:

~~~text
Lan Nguyen
Minh
Mai
~~~

Lọc user đang active:

~~~bash
jq -r '.users[] | select(.active == true) | .name' service.json
~~~

Kết quả:

~~~text
Lan Nguyen
Mai
~~~

Giải thích:

1. `.users[]` đưa từng object user vào luồng filter.
2. `select(.active == true)` chỉ giữ những object có thuộc tính `active` bằng Boolean `true`.
3. `.name` lấy tên từ mỗi object đã lọc.
4. `-r` in nội dung string để người đọc dễ xem.

### Chú ý tính đúng kiểu của `true`

Đây là Boolean:

~~~json
{"active": true}
~~~

Không giống chuỗi:

~~~json
{"active": "true"}
~~~

Filter `.active == true` chỉ khớp giá trị Boolean true, không tự coi mọi chuỗi khác rỗng là true. Điều này có lợi khi API quy định schema rõ ràng.

## 9. Tạo JSON mới bằng `map`, object construction và `length`

Nếu muốn nhận một **array JSON** chứa người dùng active thay vì các đối tượng riêng lẻ:

~~~bash
jq '.users | map(select(.active == true))' service.json
~~~

Nếu chỉ cần hai thuộc tính `id` và `name`:

~~~bash
jq '.users | map(select(.active == true) | {id, name})' service.json
~~~

Kết quả:

~~~json
[
  {
    "id": 101,
    "name": "Lan Nguyen"
  },
  {
    "id": 103,
    "name": "Mai"
  }
]
~~~

`map(filter)` chạy filter cho từng phần tử rồi thu các kết quả vào một array. Cú pháp `{id, name}` dựng một object mới bằng những trường cùng tên trong object đầu vào.

### Đếm số phần tử

~~~bash
jq '.users | length' service.json
# 3

jq '[.users[] | select(.active == true)] | length' service.json
# 2
~~~

Cách thứ hai gom những user active vào array rồi đếm. Với tài liệu lớn, cách filter trực tiếp cho phép viết nhiều biến thể tối ưu hơn, nhưng trước tiên hãy chọn cách **đúng với schema và dễ hiểu**.

### Dựng object báo cáo tổng hợp

~~~bash
jq '{
  service: .service,
  region: .tags.region,
  activeUsers: [.users[] | select(.active == true) | {id, name}]
}' service.json
~~~

Kết quả là một JSON object mới, không phải một chuỗi được ghép bằng `echo`. Dùng parser/generator giữ được escaping cho dấu nháy, Unicode và các giá trị đặc biệt.

## 10. Phân biệt khóa thiếu, `null`, `false` và chuỗi rỗng

Các trạng thái cấu hình có thể có ý nghĩa khác nhau:

~~~json
{
  "owner": null,
  "enabled": false,
  "label": ""
}
~~~

Khóa `owner` **có tồn tại** nhưng giá trị là null. Khóa `enabled` chứa Boolean false. Khóa `label` chứa string rỗng. Còn khóa `description` **không tồn tại** trong object.

Với jq:

~~~bash
jq 'has("owner")' service.json
# true

jq 'has("description")' service.json
# false

jq '.owner' service.json
# null

jq '.description' service.json
# null
~~~

Vì cả truy cập khóa vắng mặt và truy cập khóa có giá trị null đều có thể trả `null`, **chỉ nhìn output của `.field` không đủ để phân biệt**. Dùng `has("field")` khi hợp đồng cần kiểm tra sự hiện diện của khóa.

### Toán tử `//`: giá trị mặc định khi null hoặc false

~~~bash
jq '.owner // "unassigned"' service.json
# "unassigned"

jq '.enabled // true' service.json
# true
~~~

Ở dòng thứ hai, `.enabled` là Boolean **false**, nhưng `// true` vẫn trả true. Đó có thể là một **lỗi nghiệp vụ nghiêm trọng** nếu false mang nghĩa “tắt tính năng”.

Khi muốn **chỉ fallback nếu khóa không hiện diện**, hãy kiểm tra sự tồn tại:

~~~bash
jq 'if has("enabled") then .enabled else true end' service.json
# true (vì enabled đang là true)
~~~

Nếu đầu vào là `{"enabled":false}` thì biểu thức này giữ lại false. Khi muốn fallback cho null nhưng **giữ false**, viết điều kiện null rõ ràng thay vì dùng `//` một cách máy móc.

### Bảng hành vi

| Trạng thái trường `x` | `.x` | `has("x")` | `.x // "default"` |
| --- | --- | --- | --- |
| Khóa không có | `null` | `false` | `"default"` |
| Khóa có giá trị `null` | `null` | `true` | `"default"` |
| Khóa có giá trị `false` | `false` | `true` | `"default"` |
| Khóa có chuỗi `""` | `""` | `true` | `""` |
| Khóa có số `0` | `0` | `true` | `0` |

**Nguyên tắc:** Giá trị mặc định phải tuân thủ **hợp đồng dữ liệu**, không chỉ thỏa mãn điều kiện “có gì đó để in”.

## 11. Truyền biến Bash vào filter jq: `--arg`

Bạn muốn tìm user theo tên do người dùng nhập, chẳng hạn `Lan Nguyen`.

**Không nên ghép trực tiếp chuỗi vào mã filter**:

~~~bash
target='Lan Nguyen'

# Tránh dùng dữ liệu động để dựng code jq:
# jq ".users[] | select(.name == \"$target\")" service.json
~~~

Nếu `target` chứa dấu nháy, backslash, newline hoặc nội dung giống cú pháp jq, filter có thể bị hỏng hoặc mang ý nghĩa khác.

Dùng `--arg`:

~~~bash
target='Lan Nguyen'

jq -r --arg target "$target" '
  .users[]
  | select(.name == $target)
  | .id
' service.json
~~~

Kết quả:

~~~text
101
~~~

`--arg target "$target"` tạo **một biến jq** tên `$target` có kiểu **string**. Giá trị được truyền như dữ liệu; jq không phân tích nội dung chuỗi ấy thành mã filter mới.

### Vì sao dấu nháy quan trọng?

Trong Bash:

- `"$target"` giữ toàn bộ tên làm **một đối số**.
- Filter jq nên đặt trong **nháy đơn Bash** nếu nội dung không cần shell expansion.
- `$target` **bên trong filter nháy đơn** là **biến của jq**, không phải biến Bash được mở rộng trước khi gọi jq.

Hai ngôn ngữ cùng dùng ký hiệu `$` nhưng có **phạm vi và quy tắc phân tích khác nhau**.

### Không dùng `eval` để truyền JSON

~~~bash
# Không bao giờ cần eval để biến text JSON thành code shell:
# eval "$untrusted_json"
~~~

JSON là **dữ liệu**, không phải một script Bash. Khi cần biến giá trị JSON thành đối số CLI, hãy trích bằng parser, kiểm tra kiểu rồi truyền bằng quoting phù hợp.

## 12. `--argjson`: giữ kiểu số, Boolean, array và object

`--arg` luôn cung cấp một jq string. Với một **giá trị JSON đã hợp lệ**, dùng `--argjson`:

~~~bash
jq -n \
  --arg service 'billing-api' \
  --argjson retries 3 \
  --argjson enabled false \
  '{
    service: $service,
    maxRetries: $retries,
    enabled: $enabled
  }'
~~~

Kết quả:

~~~json
{
  "service": "billing-api",
  "maxRetries": 3,
  "enabled": false
}
~~~

Ở đây:

- `$service` là string vì đến từ `--arg`.
- `$retries` là number vì `--argjson retries 3`.
- `$enabled` là Boolean false vì `--argjson enabled false`.
- `-n` cho jq tạo output **không cần đọc JSON đầu vào**.

Có thể dùng `--argjson` cho array/object:

~~~bash
jq -n --argjson roles '["viewer","operator"]' '{roles: $roles}'
~~~

**Cảnh báo:** Đối số của `--argjson` phải là JSON hợp lệ. Không biến một chuỗi số chưa được kiểm tra như `08` thành JSON number; JSON chuẩn không cho phép số nguyên có số 0 đứng đầu theo dạng này. Khi lấy input từ môi trường hoặc CLI, hãy validate rõ định dạng và phạm vi trước khi chuyển sang kiểu số.

### Cách dựng JSON an toàn

Sai hướng:

~~~bash
name='Lan "Ops"'

# Dễ sinh JSON sai do dấu nháy/escape:
# echo "{\"name\":\"$name\"}"
~~~

Đúng:

~~~bash
name='Lan "Ops"'

jq -n --arg name "$name" '{name: $name}'
~~~

Kết quả là JSON hợp lệ với dấu nháy trong tên được escape đúng. Đây là ưu điểm quan trọng của **JSON generator** so với nối text bằng tay.

## 13. Ba kiểu output jq: dễ đọc, raw, compact

| Tùy chọn | Ý nghĩa chính | Khi nên dùng |
| --- | --- | --- |
| Không tùy chọn định dạng | JSON được trình bày dễ đọc | Quan sát/debug file |
| `-r` / `--raw-output` | In nội dung string không có dấu nháy JSON | Dùng string đã xác thực kiểu ở terminal hoặc trong script |
| `-c` / `--compact-output` | In mỗi giá trị JSON ở dạng compact | JSON Lines, stream qua pipeline, ghi log có cấu trúc |
| `-j` / `--join-output` | Output không tự thêm newline theo cách raw/compact thông thường | Chỉ dùng nếu hợp đồng delimiter được kiểm soát |

Ví dụ:

~~~bash
jq -r '.service' service.json
jq -c '.users[]' service.json
~~~

Lệnh đầu cho một string để đọc:

~~~text
billing-api
~~~

Lệnh thứ hai cho **mỗi user một JSON object trên một dòng**:

~~~text
{"id":101,"name":"Lan Nguyen","active":true,"roles":["viewer","operator"]}
{"id":102,"name":"Minh","active":false,"roles":[]}
{"id":103,"name":"Mai","active":true,"roles":["viewer"]}
~~~

Dạng thứ hai hữu ích cho pipeline xử lý từng bản ghi mà vẫn giữ schema.

### Không nhầm compact JSON với “text đã bỏ quotes”

`-c` vẫn xuất **JSON hợp lệ**. Nó không giống `-r`:

~~~bash
printf '%s\n' '"hello world"' | jq -c '.'
# "hello world"

printf '%s\n' '"hello world"' | jq -r '.'
# hello world
~~~

Nếu một string chứa newline thật trong giá trị, compact JSON sẽ **escape newline** trong output JSON, còn raw output có thể tạo newline ở stdout. Điều đó ảnh hưởng cách đọc dữ liệu theo từng dòng ở downstream.

## 14. JSON Lines / NDJSON: mỗi dòng là một bản ghi

JSON Lines (thường gọi NDJSON) là một định dạng trao đổi phổ biến: **mỗi dòng chứa một JSON value độc lập**. Nó rất hữu ích cho log, event stream hoặc dữ liệu quá lớn để đưa thành một array duy nhất.

Tạo thử từ `service.json`:

~~~bash
jq -c '.users[]' service.json > users.jsonl
~~~

Tệp `users.jsonl` có ba dòng JSON object. Mỗi dòng có thể được parse độc lập.

Đọc các bản ghi:

~~~bash
jq -r '.name' users.jsonl
~~~

`jq` có thể đọc **nhiều JSON value liên tiếp** từ input, nên sẽ chạy filter cho từng object trong tệp JSONL trên.

### Gộp nhiều bản ghi thành một array

`--slurp` hoặc `-s` đọc **tất cả input JSON values** rồi đưa chúng thành một array:

~~~bash
jq -s '.' users.jsonl
~~~

Kết quả là một JSON array chứa ba user. Điều này phù hợp khi dữ liệu nhỏ và bạn muốn xử lý toàn tập hợp.

**Giới hạn bộ nhớ:** `jq -s` gom toàn bộ input, nên không phù hợp nếu file JSONL rất lớn. Với stream lớn, xử lý từng object và xuất `-c` thường tiết kiệm bộ nhớ hơn.

### Không nhầm JSON Lines với một JSON array

Hai dạng khác nhau:

~~~json
[
  {"id": 1},
  {"id": 2}
]
~~~

và:

~~~text
{"id":1}
{"id":2}
~~~

Dạng đầu là **một JSON document chứa array**. Dạng sau là **hai JSON values**, mỗi value một dòng. Không thể tự thêm dấu phẩy giữa các dòng JSONL hay dùng mỗi dòng JSONL như một phần của array nếu chưa tạo cú pháp array hợp lệ.

## 15. `jq -e` và exit status: “parse được” chưa đủ

Với script Bash, cần phân biệt ba câu hỏi:

1. **JSON có cú pháp hợp lệ không?**
2. **Filter có chạy được với kiểu dữ liệu thực tế không?**
3. **Điều kiện nghiệp vụ có đúng không?**

### Kiểm tra cú pháp và kiểu đầu vào

~~~bash
if jq -e 'type == "object"' service.json > /dev/null; then
  printf 'Đầu vào là JSON object\n'
else
  printf 'Không phải JSON object hợp lệ\n' >&2
  exit 2
fi
~~~

Dấu `-e` thay đổi exit status theo **giá trị kết quả cuối**: jq thường trả `0` khi kết quả cuối khác `false` và `null`; trả `1` khi kết quả cuối là `false` hoặc `null`; trả trạng thái khác khi không có kết quả hợp lệ hoặc gặp lỗi, theo quy tắc của phiên bản jq.

Trong ví dụ, filter trả Boolean true chỉ khi JSON đầu vào là object. Output bị đưa tới `/dev/null` vì script chỉ cần **trạng thái**.

### Kiểm tra điều kiện business

~~~bash
if jq -e '.enabled == true' service.json > /dev/null; then
  printf 'Service được bật\n'
else
  printf 'Service không bật hoặc kiểm tra thất bại\n' >&2
fi
~~~

Nhưng **đừng gộp “false hợp lệ” và “parse lỗi” vào cùng một kết luận** nếu quy trình cần phân biệt chúng. Với workflow yêu cầu kiểm soát rõ, hãy tách bước kiểm tra JSON/schema khỏi bước đánh giá Boolean và xử lý mã lỗi thích hợp.

### Bẫy: không có kết quả không giống kết quả `null`

~~~bash
jq '.users[] | select(.id == 999)' service.json
~~~

Filter trên **không phát ra giá trị nào**, vì không có user có `id=999`. Tình trạng này không giống một filter phát ra JSON null. `jq -e` có hành vi status riêng khi không có kết quả; ứng dụng cần xác định “không tìm thấy” là điều kiện bình thường hay lỗi nghiệp vụ.

### Với pipeline, bật `pipefail` nếu cần

~~~bash
set -o pipefail

cat service.json | jq -c '.users[]' | wc -l
status=$?
~~~

Không có `pipefail`, một producer trước jq có thể thất bại trong khi lệnh cuối vẫn trả 0. `pipefail` giúp phản ánh lỗi thành phần theo quy tắc Bash, nhưng không thay thế kiểm tra schema hoặc kết quả nghiệp vụ.

## 16. Schema validation: kiểm tra cấu trúc trước khi sử dụng

**Parse JSON hợp lệ chưa đồng nghĩa dữ liệu đúng hợp đồng.** Một JSON object có thể thiếu thuộc tính `users` hoặc đặt `users` thành string thay vì array.

Nếu ứng dụng yêu cầu:

- Root là object.
- `service` là string khác rỗng.
- `users` là array.
- Mỗi user là object có `id` kiểu number, `name` kiểu string và `active` kiểu Boolean.

Bạn có thể viết một phép kiểm tra jq cơ bản:

~~~bash
jq -e '
  if type != "object" then
    false
  elif (.service | type) != "string" then
    false
  elif (.service | length) == 0 then
    false
  elif (.users | type) != "array" then
    false
  else
    all(.users[];
      if type != "object" then
        false
      else
        ((.id | type) == "number")
        and ((.name | type) == "string")
        and ((.active | type) == "boolean")
      end
    )
  end
' service.json > /dev/null
~~~

Khi kết quả cuối là true, jq `-e` thường trả 0; khi false hoặc lỗi, script phải xử lý trạng thái khác 0.

**Phạm vi kiểm tra:** Đây chỉ là một **schema check minh họa**, chưa kiểm tra `id` là số nguyên không âm, số trong phạm vi an toàn, tên không rỗng, số lượng user, khóa trùng nhau hay mọi quy tắc nghiệp vụ. Với API hoặc tệp cấu hình phức tạp, cân nhắc **JSON Schema validator** hoặc code validation chuyên dụng.

### Nếu cần phân biệt những loại lỗi

Hãy đưa bước parse/schema và bước xử lý dữ liệu thành các giai đoạn rõ ràng, hoặc dùng một script Python có exception/diagnostic riêng. Chỉ một pipeline `jq ... | command` thường không đủ để mô tả mọi loại lỗi theo ý nghĩa nghiệp vụ.

## 17. Xử lý JSON bằng PowerShell

PowerShell có các cmdlet giúp chuyển JSON thành **đối tượng**, không cần bóc tách chuỗi hiển thị trên terminal.

Đọc tệp JSON thành đối tượng:

~~~powershell
$jsonText = Get-Content -LiteralPath './service.json' -Raw -Encoding UTF8
$data = $jsonText | ConvertFrom-Json

$data.service
$data.enabled
$data.tags.region
$data.users[0].name
~~~

Ở đây:

- `Get-Content -Raw` đọc toàn bộ tệp thành **một chuỗi** thay vì phát từng dòng thành đối tượng pipeline.
- `-LiteralPath` giữ tên đường dẫn nguyên văn, tránh wildcard expansion của provider.
- `ConvertFrom-Json` parse chuỗi JSON thành đối tượng PowerShell.
- Các thuộc tính được đọc bằng `$data.service` hoặc `$data.tags.region`.

### Lọc array theo thuộc tính

~~~powershell
$data.users |
    Where-Object { $_.active -eq $true } |
    Select-Object id, name
~~~

`Where-Object` nhận **đối tượng user**, xem thuộc tính `active` dạng Boolean. Đây khác với dùng `grep "true"` trên output hiển thị.

Có thể đếm:

~~~powershell
$activeUsers = @(
    $data.users | Where-Object { $_.active -eq $true }
)
$activeUsers.Count
~~~

Kết quả dự kiến là `2`.

### Dựng JSON mới bằng `ConvertTo-Json`

~~~powershell
$report = [pscustomobject]@{
    service = $data.service
    region = $data.tags.region
    activeUsers = @(
        $data.users |
            Where-Object { $_.active -eq $true } |
            Select-Object id, name
    )
}

$report | ConvertTo-Json -Depth 10
~~~

`ConvertTo-Json` xử lý escaping của chuỗi và cấu trúc của đối tượng. **Không dựng JSON bằng cách nối chuỗi PowerShell chứa những giá trị không tin cậy.**

## 18. PowerShell: độ sâu, array, khóa và khác biệt phiên bản

### `ConvertTo-Json -Depth`

Độ sâu mặc định của `ConvertTo-Json` là **2** trong những phiên bản PowerShell thông dụng. Nếu object có nhiều tầng, dữ liệu lồng nhau có thể không được serialize theo cấu trúc bạn dự kiến khi không tăng `-Depth`.

~~~powershell
$report | ConvertTo-Json -Depth 10
~~~

Hãy chọn độ sâu có kiểm soát dựa trên schema thực tế; không tăng vô hạn như một giải pháp chung.

### `-AsHashtable` và phiên bản PowerShell

PowerShell 6+ hỗ trợ `ConvertFrom-Json -AsHashtable`; **Windows PowerShell 5.1 không có tham số này**. Khi cần tra cứu key cụ thể hoặc phân biệt những khóa gần giống nhau về hoa/thường, hãy kiểm tra phiên bản và hành vi của đối tượng được tạo.

~~~powershell
$PSVersionTable.PSVersion

# PowerShell 6+:
$dataMap = Get-Content -LiteralPath './service.json' -Raw -Encoding UTF8 |
    ConvertFrom-Json -AsHashtable

$dataMap['service']
~~~

Từ PowerShell 7.3, `-AsHashtable` dùng một kiểu hashtable có thứ tự phù hợp cho nhiều tình huống bảo toàn thứ tự khóa. Dù vậy **JSON object không mang cam kết ngữ nghĩa về thứ tự khóa**; không nên đặt logic nghiệp vụ phụ thuộc vào việc key được xuất theo một thứ tự cố định.

### Array và pipeline enumeration

PowerShell có thể **enumerate** collection khi đưa kết quả qua pipeline. Nếu bạn cần giữ rõ một array kể cả khi chỉ có một phần tử, hãy tạo/bao bằng array theo cách phù hợp:

~~~powershell
$users = @($data.users)
$users.Count
~~~

Khi truyền vào một cmdlet, hãy kiểm tra tham số nhận **một array** hay từng phần tử qua pipeline. Đừng suy luận chỉ dựa trên một dòng output hiển thị.

### Encoding khi ghi file

~~~powershell
$report |
    ConvertTo-Json -Depth 10 |
    Set-Content -LiteralPath './report.json' -Encoding utf8
~~~

Windows PowerShell 5.1 và PowerShell 7+ có sự khác biệt về **UTF-8 BOM** khi ghi file bằng một số cmdlet. Nếu file được một công cụ khác parse theo chính sách encoding chặt chẽ, hãy xác nhận phiên bản PowerShell và định dạng thực tế trên đĩa. Không giả định mọi phiên bản đều ghi cùng byte chỉ vì cùng tùy chọn `-Encoding utf8`.

## 19. Python: parse, kiểm tra và ghi JSON bằng thư viện chuẩn

Python có mô-đun `json` trong thư viện chuẩn, phù hợp khi logic xử lý vượt quá một biểu thức jq ngắn.

### Kiểm tra cú pháp và trình bày đẹp

~~~bash
python3 -m json.tool service.json
~~~

Nếu Python 3 có sẵn, lệnh này thử parse JSON và trình bày output; lỗi cú pháp thường khiến lệnh trả trạng thái khác 0 và in thông báo trên stderr. Nó không thay thế kiểm tra schema.

### Parse từ file

~~~python
import json
from pathlib import Path

path = Path("service.json")

with path.open("r", encoding="utf-8") as stream:
    data = json.load(stream)

print(data["service"])
print(data["tags"]["region"])

active_names = [
    user["name"]
    for user in data["users"]
    if user["active"] is True
]

print(active_names)
~~~

Trong Python:

- JSON object thường thành `dict`.
- JSON array thành `list`.
- JSON string thành `str`.
- JSON Boolean thành `True`/`False`.
- JSON null thành `None`.
- JSON number thành `int` hoặc `float` tùy biểu diễn và parser.

**Dùng `user["active"] is True` khi dữ liệu phải là Boolean true**, tránh coi các giá trị kiểu khác nhưng truthy là tương đương.

### Xử lý lỗi

~~~python
import json
from pathlib import Path

path = Path("service.json")

try:
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
except FileNotFoundError:
    raise SystemExit("Không tìm thấy service.json")
except UnicodeDecodeError as exc:
    raise SystemExit(f"Lỗi encoding: {exc}")
except json.JSONDecodeError as exc:
    raise SystemExit(
        f"JSON sai ở dòng {exc.lineno}, cột {exc.colno}: {exc.msg}"
    )

if not isinstance(data, dict):
    raise SystemExit("Root phải là JSON object")

if not isinstance(data.get("users"), list):
    raise SystemExit("users phải là array")

print("JSON và cấu trúc cơ bản hợp lệ")
~~~

Cách này giúp phân biệt lỗi file, lỗi encoding, lỗi cú pháp và lỗi schema ở những bước cơ bản. Chương trình sản xuất có thể cần nhiều kiểm tra hơn.

### Ghi ra JSON an toàn

~~~python
import json

report = {
    "service": "billing-api",
    "enabled": True,
    "users": ["Lan Nguyen", "Mai"],
}

with open("report.json", "w", encoding="utf-8") as stream:
    json.dump(
        report,
        stream,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )
    stream.write("\n")
~~~

`ensure_ascii=False` giữ ký tự Unicode ở dạng dễ đọc trong tệp UTF-8. `allow_nan=False` ngăn serialize những số không hữu hạn (`NaN`, `Infinity`) theo dạng không thuộc JSON chuẩn.

## 20. Python: đọc JSON Lines mà không gom cả file vào bộ nhớ

JSON Lines phù hợp với một vòng đọc theo từng dòng:

~~~python
import json
from pathlib import Path

path = Path("users.jsonl")

with path.open("r", encoding="utf-8") as stream:
    for line_number, line in enumerate(stream, start=1):
        if not line.strip():
            continue

        try:
            user = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(
                f"JSONL lỗi tại dòng {line_number}: {exc.msg}"
            )

        if not isinstance(user, dict):
            raise SystemExit(
                f"Dòng {line_number} phải là một JSON object"
            )

        if user.get("active") is True:
            print(user.get("name", ""))
~~~

Với bộ dữ liệu mẫu, chương trình in:

~~~text
Lan Nguyen
Mai
~~~

Ưu điểm: không cần tạo một array rất lớn từ mọi record trước khi xử lý. Tuy nhiên mỗi **record JSON của một dòng** vẫn được parse thành cấu trúc trong bộ nhớ; nếu một dòng riêng lẻ cực lớn, vẫn cần cân nhắc streaming parser.

### Parser JSON trong Python cũng có chính sách riêng

Thư viện `json` của Python mặc định có thể chấp nhận một số token như `NaN`/`Infinity` và xử lý key trùng bằng cách giữ một giá trị theo quy tắc parser, dù chúng có thể không đáp ứng hợp đồng JSON nghiêm ngặt của bạn. Nếu yêu cầu đầu vào chuẩn hoặc chống dữ liệu không đáng tin cậy, hãy xác định chính sách về **số không hữu hạn, khóa trùng, độ sâu lồng nhau và kích thước dữ liệu**; không cho rằng “parse không lỗi” luôn đồng nghĩa dữ liệu hoàn toàn phù hợp schema.

## 21. JSON, CSV và dữ liệu bảng: đừng nhầm delimiter

CSV có thể chứa dấu phẩy, dấu nháy và newline **bên trong trường đã quote**:

~~~csv
id,name,note
101,"Lan Nguyen","works in ops, daytime"
102,Minh,"line one
line two"
~~~

Một lệnh như `cut -d, -f2` không phải CSV parser đầy đủ: dấu phẩy trong quoted field và xuống dòng bên trong field có thể làm hỏng kết quả.

Trong PowerShell:

~~~powershell
$rows = Import-Csv -LiteralPath './users.csv'
$rows | Where-Object { $_.id -eq '101' } | Select-Object name, note
~~~

Trong Python:

~~~python
import csv

with open("users.csv", "r", encoding="utf-8", newline="") as stream:
    for row in csv.DictReader(stream):
        print(row["id"], row["name"])
~~~

**Phân biệt kiểu:** `Import-Csv` và `csv.DictReader` thường trả nội dung trường CSV dưới dạng **chuỗi**; nếu cần number hoặc Boolean, phải parse/validate theo schema.

### Khi nào đổi CSV sang JSON?

Hữu ích khi:

- Một API chỉ nhận JSON object/array.
- Bạn cần thêm metadata, field lồng nhau hoặc kiểu Boolean/number.
- Các bước xử lý tiếp theo đã dùng JSON tooling.

Nhưng chuyển đổi không tự biến CSV thành dữ liệu có schema đúng. Ví dụ chuỗi `"false"` phải được parse rõ thành Boolean `false` nếu hợp đồng yêu cầu.

## 22. XML, YAML và tài liệu cấu trúc khác

Không phải mọi dữ liệu có cấu trúc đều cần chuyển thành JSON để xử lý.

### XML

XML có **namespace**, attribute, entity và mixed content; dùng parser XML hoặc XPath phù hợp. Trong PowerShell có thể dùng:

~~~powershell
[xml]$document = Get-Content -LiteralPath './config.xml' -Raw
$document.DocumentElement.Name
~~~

Trong Python có `xml.etree.ElementTree` cho nhiều tác vụ XML thông thường. Với XML đầu vào **không tin cậy**, cần cân nhắc khuyến nghị an toàn về entity expansion, resource exhaustion và parser thích hợp cho môi trường.

### YAML

YAML cho phép cú pháp và kiểu dữ liệu khác JSON. Các công cụ tên `yq` có **nhiều triển khai khác nhau**, và cú pháp lệnh có thể không giống nhau. Trước khi viết script:

~~~bash
command -v yq
yq --version
~~~

Nếu dùng Python và thư viện YAML bên ngoài, ưu tiên API **safe-load** theo tài liệu thư viện; không tải YAML không tin cậy bằng một loader có thể dựng đối tượng tùy ý.

### Dữ liệu từ cơ sở dữ liệu và API

Nếu dữ liệu đến từ database, dùng client/query API phù hợp và **parameterized query** thay vì ghép chuỗi truy vấn bằng shell. Nếu từ REST API, nên tận dụng công cụ nhận JSON trực tiếp, kiểm tra HTTP status và schema; việc chuyển response qua jq chỉ là **bước xử lý nội dung**, không tự xác minh server hay request đã thành công.

## 23. Encoding, Unicode và newline

JSON được dùng phổ biến với **UTF-8**. Một số rủi ro thường gặp:

- File được ghi bằng encoding khác mà parser giả định UTF-8.
- Công cụ ghi **BOM** ở đầu file, trong khi parser hoặc giao thức không chấp nhận BOM.
- Chuỗi chứa dấu nháy `"`, backslash `\`, tab hoặc newline cần escaping trong JSON.
- Dữ liệu Unicode có dấu tiếng Việt: các byte có thể dài hơn số ký tự.
- Một string JSON có newline hợp lệ sau khi parse, nhưng in qua `jq -r` có thể tạo **nhiều dòng stdout**.
- Script tự động hóa trộn stdout và stderr làm hỏng kênh JSON máy đọc.

### Ví dụ JSON chứa dấu nháy và newline

~~~bash
jq -n --arg message $'Dòng 1\nDòng "2"' '{message: $message}'
~~~

Kết quả là JSON hợp lệ, trong đó newline và dấu nháy được escape đúng:

~~~json
{
  "message": "Dòng 1\nDòng \"2\""
}
~~~

Không viết raw JSON bằng `echo` + string interpolation nếu dữ liệu có ký tự đặc biệt.

### Tách luồng data và luồng error

Một CLI làm việc tốt với pipeline nên:

- Ghi **JSON kết quả** ở stdout.
- Ghi chẩn đoán/lỗi ở stderr.
- Dùng **exit status** để báo thành công/thất bại.
- Không in dòng “Processing...” vào stdout nếu stdout được định nghĩa là dữ liệu JSON.

Nếu chương trình ngoài không tuân thủ, hãy đọc tài liệu để tìm chế độ machine-readable hoặc cờ quiet/progress phù hợp.

## 24. Đường dẫn, quoting, secrets và command injection

### Bảo vệ đường dẫn

~~~bash
file='/tmp/my reports/service.json'

jq '.service' "$file"
~~~

`"$file"` giữ đường dẫn chứa khoảng trắng thành **một đối số**. Không dùng `jq '.service' $file` với dữ liệu đường dẫn tùy ý.

Nếu chương trình có hỗ trợ quy ước `--` để kết thúc tùy chọn, dùng nó khi phù hợp với tham số tên file có thể bắt đầu bằng dấu `-`. Không giả định mọi phiên bản/tool đều hỗ trợ `--` theo cùng cách.

### Không lưu JSON trong lệnh shell rồi parse lại bằng `eval`

~~~bash
json='{"name":"Lan; whoami"}'

printf '%s\n' "$json" | jq -r '.name'
~~~

Nội dung `; whoami` trong JSON là **dữ liệu string**. Nó không tự trở thành hai câu lệnh Bash khi bạn truyền qua stdin và parser.

Không dùng:

~~~bash
# Nguy hiểm với dữ liệu không tin cậy:
# eval "$json"
# bash -c "$json"
~~~

Chúng yêu cầu shell **phân tích dữ liệu như mã**, khác hoàn toàn với parse JSON.

### Dữ liệu nhạy cảm

API response có thể chứa token, password hoặc thông tin cá nhân. Đừng tùy tiện:

- In toàn bộ response bằng `jq '.'` vào log công khai.
- Chèn secret vào tham số CLI mà các công cụ giám sát tiến trình có thể ghi nhận.
- Bật `set -x` trong Bash hoặc tracing trong PowerShell khi xử lý secrets.
- Lưu JSON chứa secret vào tệp tạm có quyền quá rộng.
- Xuất nhiều khóa JSON ra log chỉ để gỡ lỗi một trường.

**Cách tốt hơn:** chỉ lấy đúng trường cần dùng, giữ stderr phục vụ chẩn đoán nhưng tránh in secrets, và sử dụng secret manager của môi trường triển khai khi phù hợp.

## 25. Pipeline thực tế: parse, lọc, kiểm tra trạng thái

Giả sử một công cụ `fetch-service-json` (tên minh họa) in một JSON document ra stdout và dùng exit status khác 0 khi lấy dữ liệu thất bại.

Mẫu Bash:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v jq > /dev/null 2>&1; then
  printf 'Cần jq trong PATH\n' >&2
  exit 127
fi

if fetch-service-json | jq -c '
  .users
  | if type == "array" then
      map(select(.active == true) | {id, name})
    else
      error("users phải là array")
    end
'; then
  printf 'Xử lý JSON thành công\n' >&2
else
  status=$?
  printf 'Producer hoặc jq thất bại: %s\n' "$status" >&2
  exit "$status"
fi
~~~

Giải thích:

1. `set -o pipefail` giúp pipeline thất bại nếu producer hoặc jq báo lỗi theo cách Bash tổng hợp trạng thái.
2. `jq -c` giữ stdout của script là **JSON compact**, không trộn thông báo chẩn đoán.
3. Thông báo “Xử lý thành công” được in vào **stderr** để máy đọc JSON trên stdout không bị nhiễu.
4. Filter kiểm tra `users` là array trước khi dùng `map`.
5. `if ...; then ... else ...` xử lý mã thoát rõ ràng thay vì bỏ lỗi.
6. Đây là mẫu kiến trúc: `fetch-service-json` chỉ là tên đại diện; cần thay bằng CLI thật có hợp đồng stdout/stderr/exit code đã biết.

### Quan sát mã lỗi đúng chỗ

~~~bash
jq -r '.service' service.json
status=$?
printf 'jq status=%s\n' "$status"
~~~

Cần lưu `$?` **ngay sau lệnh jq**, trước khi thực thi `printf` hoặc một lệnh khác. Nếu `jq` nằm giữa pipeline và script cần trạng thái từng bước, Bash có `PIPESTATUS` hoặc `pipefail`; không chỉ xem mã thoát mặc định của bước cuối.

### Không vô tình biến lỗi thành dữ liệu JSON

~~~bash
# Có thể đưa thông báo lỗi vào stdin của jq: cần rất thận trọng.
# producer 2>&1 | jq '.'
~~~

Nếu producer in chẩn đoán text vào stderr, gộp `2>&1` sẽ làm đầu vào jq không còn thuần JSON. **Để stderr riêng** và dùng exit status kiểm soát lỗi.

## 26. Tệp output: ghi an toàn hơn bằng tệp tạm

Chuyển đổi JSON trực tiếp vào chính tệp đầu vào là lỗi dễ xảy ra:

~~~bash
# Không làm:
# jq '.enabled = false' service.json > service.json
~~~

Shell có thể **truncate tệp output trước khi jq kịp đọc input**, dẫn đến mất dữ liệu.

Một mẫu Bash an toàn hơn:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

src='service.json'
tmp=$(mktemp) || exit 1

cleanup() {
  rm -f -- "$tmp"
}
trap cleanup EXIT

if jq '.enabled = false' "$src" > "$tmp"; then
  # Đây là ví dụ thay file trong thư mục thử nghiệm.
  mv -- "$tmp" "$src"
else
  printf 'JSON conversion thất bại, giữ tệp gốc\n' >&2
  exit 1
fi
~~~

**Giới hạn quan trọng của mẫu:** `mktemp` có thể tạo tệp trên filesystem **khác** với tệp nguồn; `mv` khi đó không nhất thiết là thao tác rename atomic. Metadata, permission và ownership của tệp nguồn cũng có thể thay đổi khi thay bằng tệp tạm. Trong hệ thống sản xuất, nên tạo tệp tạm trong **cùng thư mục/filesystem với đích**, thiết lập quyền phù hợp, kiểm tra/sync nếu cần và có chính sách backup/rollback.

Nếu file chứa secrets, cần giới hạn quyền truy cập tệp tạm, ví dụ chọn `umask 077` và cơ chế tạo file an toàn. Không dùng tên tạm cố định như `/tmp/data.$$` rồi mặc định an toàn trước các cạnh tranh/symlink.

### Đừng vừa parse vừa làm hỏng bản gốc

Một công việc xử lý dữ liệu đáng tin cậy thường có các bước:

1. Đọc nguồn.
2. Parse và kiểm tra schema.
3. Biến đổi thành kết quả.
4. Ghi đến đích tạm an toàn.
5. Xác minh output và quyền tệp.
6. Chỉ sau đó mới thay đích cuối cùng.

Điều này dài hơn một dòng `jq ... > file` nhưng giảm nguy cơ mất dữ liệu khi đầu vào sai hoặc ổ đĩa đầy.

## 27. Dữ liệu lớn: slurp, streaming và giới hạn bộ nhớ

Dữ liệu có thể là:

- Một JSON document lớn chứa hàng triệu phần tử.
- Nhiều JSON documents nối tiếp.
- JSON Lines, mỗi dòng là một record.
- Response nén hoặc dữ liệu nhị phân có metadata.

### Khi nào `-s` gây tốn bộ nhớ?

~~~bash
jq -s '.' users.jsonl
~~~

`-s` đưa **tất cả các giá trị đầu vào** thành một array. Với file lớn, memory usage tăng và có thể gây thất bại. Nếu chỉ cần lọc từng record, tránh gom:

~~~bash
jq -c 'select(.active == true)' users.jsonl
~~~

Mỗi JSON object độc lập có thể được xử lý và xuất theo dòng.

### JSON document lớn vẫn cần parser

Nếu cả đầu vào là **một array JSON rất lớn**, chỉ dùng `-c '.[]'` không có nghĩa jq luôn xử lý toàn bộ document theo từng byte mà không phải parse cấu trúc nguồn. `jq --stream` cung cấp chế độ dữ liệu dạng đường dẫn/giá trị để xử lý một số bài toán streaming, nhưng cú pháp phức tạp hơn filter thông thường. Hãy chọn khi đã hiểu format output và đã kiểm tra bằng dữ liệu nhỏ.

Với dữ liệu thật sự lớn, cân nhắc:

- Hạn chế số record từ nguồn nếu API hỗ trợ pagination.
- Chọn JSONL/NDJSON nếu hợp đồng dịch vụ cho phép.
- Xử lý theo từng record bằng Python hoặc chương trình chuyên dụng.
- Kiểm tra memory limit và kích thước input.
- Xem xử lý lỗi giữa các bước, thứ tự output và khả năng chạy lại.

### Pipeline có thể gây backpressure

Khi producer sinh nhanh hơn consumer, pipe có bộ đệm hữu hạn; producer có thể phải chờ. Nếu downstream thoát sớm, upstream có thể nhận SIGPIPE/broken pipe. Đừng nghĩ “dữ liệu qua `|`” luôn có nghĩa tất cả bước đã hoàn tất thành công chỉ vì thấy vài dòng đầu ra.

## 28. Công thức quyết định công cụ theo yêu cầu

| Mục tiêu | Hướng phù hợp | Vì sao |
| --- | --- | --- |
| Lấy một trường từ JSON qua Bash | `jq -r` với kiểm tra kiểu | Ngắn, biết cú pháp JSON |
| Lọc/biến đổi array JSON | `jq` + `map`, `select` | Giữ JSON object/array và kiểu |
| Dựng JSON từ giá trị Bash | `jq -n --arg` / `--argjson` | Escaping và kiểu đúng |
| Đọc/ghi JSON trong PowerShell | `ConvertFrom-Json` / `ConvertTo-Json` | Tận dụng pipeline đối tượng |
| JSON schema phức tạp | JSON Schema validator hoặc Python | Kiểm soát lỗi, schema và thông báo rõ |
| Xử lý JSONL nhiều bản ghi | jq theo từng value hoặc Python theo dòng | Tránh slurp nếu không cần |
| Dữ liệu CSV có quoted fields | `Import-Csv` / Python `csv` | Đúng delimiter/quoting của CSV |
| XML có namespace/XPath | XML parser chuyên dụng | Không phá cấu trúc XML |
| YAML cấu hình | `yq` đã xác nhận bản hoặc safe YAML parser | Không nhầm cú pháp/kiểu, chú ý an toàn |
| Dữ liệu text đơn giản, hợp đồng mỗi dòng | `grep`, `sort`, `awk` | Không cần parser JSON nếu không phải JSON |
| Yêu cầu đa hệ và không có jq | Python `json` hoặc PowerShell cmdlet | Thư viện/runtime phù hợp hệ |
| Cần log/CI đáng tin | Parser + kiểm tra mã thoát + stderr riêng | Không che lỗi hoặc làm bẩn stdout |

Không có một công cụ tốt nhất cho mọi dữ liệu. **Chọn parser của định dạng thật**, kiểm tra hợp đồng output và mức độ cần bảo toàn kiểu/encoding.

## 29. Bài tập có đáp án

Các bài jq sử dụng tệp `service.json` từ mục 4, trừ nơi có nói khác. Chúng không gửi dữ liệu lên mạng và không thay đổi môi trường hệ thống.

### Bài 1 — Trích một trường kiểu string

**Yêu cầu:** In tên service mà không có dấu nháy JSON.

~~~bash
jq -r '.service' service.json
~~~

**Đáp án:** `billing-api`. `-r` bỏ cách hiển thị JSON-string có dấu nháy khi kết quả là string.

### Bài 2 — Lấy tên user đang active

**Yêu cầu:** In từng tên user có `active == true`.

~~~bash
jq -r '.users[] | select(.active == true) | .name' service.json
~~~

**Đáp án:**

~~~text
Lan Nguyen
Mai
~~~

### Bài 3 — Dựng array object có chọn lọc

**Yêu cầu:** Trả một array JSON gồm `id` và `name` của user active.

~~~bash
jq '.users | map(select(.active == true) | {id, name})' service.json
~~~

**Đáp án:** Array gồm hai object có id `101` và `103`. Kết quả giữ kiểu JSON, không chỉ in các dòng text.

### Bài 4 — Trường null và khóa không tồn tại

**Câu hỏi:** Vì sao `jq '.owner'` và `jq '.description'` đều có thể in `null` trong khi trạng thái khác nhau?

**Đáp án:** `owner` có mặt với giá trị null; `description` không có khóa. Dùng `has("owner")` và `has("description")` để phân biệt sự tồn tại.

### Bài 5 — Bẫy fallback Boolean

Cho:

~~~json
{"enabled": false}
~~~

**Câu hỏi:** `.enabled // true` có giữ false không?

**Đáp án:** Không, nó trả true vì `//` của jq fallback khi giá trị bên trái là null hoặc false. Nếu chỉ muốn mặc định khi thiếu key, dùng:

~~~jq
if has("enabled") then .enabled else true end
~~~

### Bài 6 — Truyền chuỗi có dấu nháy

Trong Bash:

~~~bash
name='Lan "Ops"'
~~~

**Yêu cầu:** Sinh JSON object có trường `name` đúng nội dung.

~~~bash
jq -n --arg name "$name" '{name: $name}'
~~~

**Đáp án:** JSON hợp lệ với dấu nháy được escape: `{"name":"Lan \"Ops\""}` ở dạng compact.

### Bài 7 — Số và chuỗi số

**Câu hỏi:** Hai cách có giống nhau không?

~~~bash
jq -n --arg retry '3' '{retry: $retry}'
jq -n --argjson retry 3 '{retry: $retry}'
~~~

**Đáp án:** Không. Cách đầu cho `{"retry":"3"}`; cách sau cho `{"retry":3}`. Cần chọn kiểu theo hợp đồng.

### Bài 8 — JSON Lines

**Yêu cầu:** Tạo mỗi user thành một JSON object độc lập trên một dòng.

~~~bash
jq -c '.users[]' service.json > users.jsonl
~~~

**Đáp án:** Ba dòng, mỗi dòng là JSON object hợp lệ; có thể dùng `jq '.name' users.jsonl` để xử lý từng value.

### Bài 9 — Kiểm tra dữ liệu trong Bash

**Yêu cầu:** Chỉ coi là thành công khi `enabled` là Boolean true.

~~~bash
if jq -e '.enabled == true' service.json > /dev/null; then
  printf 'ENABLED\n'
else
  printf 'NOT ENABLED OR INVALID\n' >&2
fi
~~~

**Đáp án:** Với tệp mẫu, in `ENABLED`. Để phân biệt lỗi JSON khỏi Boolean false, cần thêm bước parse/schema và chính sách trạng thái.

### Bài 10 — Pipeline và mã thoát

**Câu hỏi:** Vì sao `producer | jq '.service' | wc -l` có thể in số dòng và trả 0 dù `producer` thất bại?

**Đáp án:** Trong Bash mặc định, mã thoát của pipeline thường là mã thoát **lệnh cuối**. Nếu `wc` thành công thì pipeline có thể trả 0. Dùng `set -o pipefail` và kiểm tra trạng thái, đồng thời không trộn stderr của producer vào dữ liệu JSON.

### Bài 11 — PowerShell lọc object

**Yêu cầu:** Lấy user active bằng PowerShell sau khi parse `service.json`.

~~~powershell
$data = Get-Content -LiteralPath './service.json' -Raw -Encoding UTF8 |
    ConvertFrom-Json

$data.users |
    Where-Object { $_.active -eq $true } |
    Select-Object id, name
~~~

**Đáp án:** Hai object có id `101` và `103`. Đây là lọc theo thuộc tính, không tìm chuỗi `true` trên text.

### Bài 12 — Python kiểm tra JSON

**Câu hỏi:** Khi muốn kiểm tra cú pháp JSON mà không tự viết parser, có thể chạy gì nếu Python 3 đã có?

~~~bash
python3 -m json.tool service.json
~~~

**Đáp án:** Mô-đun chuẩn `json.tool` parse và trình bày JSON; nếu file sai cú pháp, báo lỗi. Cần kiểm tra exit status, và nhớ rằng cú pháp hợp lệ **không chứng minh schema hợp lệ**.

### Bài 13 — CSV và dấu phẩy trong quoted field

**Câu hỏi:** Vì sao `cut -d, -f2 users.csv` không đáng tin với CSV tổng quát?

**Đáp án:** CSV cho phép dấu phẩy và newline trong trường có quote; `cut` chỉ chia theo byte delimiter. Dùng `Import-Csv` trong PowerShell, `csv.DictReader` trong Python hoặc parser CSV khác.

### Bài 14 — Cập nhật tệp JSON

**Câu hỏi:** Vì sao không chạy `jq '.enabled=false' service.json > service.json`?

**Đáp án:** Shell có thể truncate tệp đích trước khi jq đọc nội dung nguồn, gây mất dữ liệu. Hãy ghi vào tệp tạm an toàn, kiểm tra thành công, rồi thay đích có kiểm soát; cân nhắc quyền tệp và atomic rename.

## 30. Checklist trước khi dùng trong script hoặc CI

- [ ] Tôi đã xác định đúng **định dạng dữ liệu** và parser tương ứng.
- [ ] Tôi biết input là **một JSON document** hay **JSONL gồm nhiều value**.
- [ ] Tôi đã phân biệt string/number/Boolean/null và **khóa không tồn tại**.
- [ ] Tôi đã kiểm tra **schema tối thiểu**, không chỉ cú pháp JSON.
- [ ] Tôi dùng `--arg` hoặc API tương đương để truyền string động, không ghép mã filter.
- [ ] Tôi dùng `--argjson` hoặc parser số/Boolean có kiểm soát khi cần giữ kiểu.
- [ ] Tôi không dùng `-r` để mất cấu trúc nếu downstream cần JSON.
- [ ] Tôi giữ stdout là **data**, stderr là **diagnostic** khi pipeline cần machine-readable output.
- [ ] Tôi kiểm tra exit status và `pipefail` nếu pipeline có nhiều bước bắt buộc.
- [ ] Tôi không chuyển trực tiếp output của parser vào **chính file input**.
- [ ] Tôi cân nhắc encoding UTF-8, BOM, newline và dữ liệu Unicode.
- [ ] Tôi không slurp toàn bộ file khi kích thước có thể vượt bộ nhớ.
- [ ] Tôi không in secrets vào trace, log hoặc tệp tạm công khai.
- [ ] Tôi kiểm tra phiên bản PowerShell/jq/yq khi dùng các tính năng có khác biệt.
- [ ] Tôi đã thử với dữ liệu nhỏ gồm các ca **thiếu khóa, null, false, rỗng và lỗi cú pháp**.

## 31. Ghi nhớ

**Dữ liệu có cấu trúc cần công cụ hiểu cấu trúc.** Với JSON trong Bash, dùng `jq` để trích trường, lọc array, tạo object và duy trì kiểu dữ liệu. `jq -r` hữu ích khi lấy string cho CLI; `jq -c` giữ mỗi record thành JSON compact; `jq -s` gom nhiều value thành array nhưng có chi phí bộ nhớ; `jq -e` giúp kết hợp điều kiện filter với exit status; `--arg` và `--argjson` giúp đưa dữ liệu từ shell vào jq mà không ghép mã xử lý một cách nguy hiểm.

Trong **PowerShell**, `ConvertFrom-Json` và `ConvertTo-Json` phối hợp với pipeline đối tượng, `Where-Object` và `Select-Object`; lưu ý độ sâu serialize, array enumeration và khác biệt phiên bản/encoding. Trong **Python**, `json.load`, `json.loads`, `json.dump` và `json.tool` hỗ trợ xử lý từ script nhỏ đến những luồng JSONL cần kiểm soát lỗi. Với CSV, XML hoặc YAML, hãy chọn **parser của đúng định dạng** thay vì lạm dụng `grep` hay giả định mọi file text giống JSON.

Điều quan trọng trong automation không chỉ là “lấy ra được một giá trị”, mà là **giữ đúng kiểu, quoting, encoding, ranh giới bản ghi, mã thoát và dữ liệu nhạy cảm**. Khi những hợp đồng đó rõ ràng, pipeline Bash hoặc PowerShell sẽ trở thành công cụ xử lý dữ liệu đáng tin cậy và dễ kiểm tra.
