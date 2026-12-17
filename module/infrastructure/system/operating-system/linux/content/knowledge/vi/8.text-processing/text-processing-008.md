# Đọc và lọc dữ liệu JSON bằng jq

Nhiều công cụ quản trị Linux và API trả dữ liệu dạng JSON: một đối tượng chứa metadata, danh sách dịch vụ hoặc các kết quả kiểm tra lồng nhau. Lấy dữ liệu bằng cách tìm một dòng văn bản không luôn đúng vì JSON có thể được viết trên một dòng, trải qua nhiều dòng hoặc chứa cùng tên khóa ở nhiều vị trí.

`jq` đọc cấu trúc JSON rồi áp dụng một biểu thức lọc để tạo kết quả mới. Bạn có thể lấy một trường, duyệt từng phần tử mảng, giữ những đối tượng thỏa điều kiện hoặc tạo một bản tóm tắt. Trong công việc quản trị Ubuntu, cách này giúp chuyển dữ liệu có cấu trúc thành câu trả lời có thể kiểm chứng.

Bài học dùng Bash trên Ubuntu và tệp dữ liệu giả được tạo trong thư mục tạm. Không cần gọi API, truy cập máy chủ thật hoặc chạy lệnh thay đổi trạng thái dịch vụ. Các khối lệnh Bash không dành để nhập trực tiếp vào PowerShell vì quy tắc dấu nháy và chuyển đối số có thể khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận biết object, array, string, number, boolean và null trong JSON.
- Đọc một trường lồng nhau hoặc một phần tử mảng bằng đúng đường dẫn.
- Phân biệt kết quả là một mảng với một luồng gồm nhiều giá trị JSON.
- Dùng `select`, `map` và cấu trúc object để lọc, tóm tắt dữ liệu.
- Chọn đầu ra JSON, chuỗi thô hoặc bảng TSV theo nhu cầu.
- Truyền giá trị từ Bash bằng `--arg` hoặc `--argjson` mà không ghép dữ liệu vào mã lọc.
- Diễn giải `null`, khóa không có, kết quả rỗng và mã thoát có `-e`.

## 1. Đọc hình dạng dữ liệu trước khi viết bộ lọc

Một JSON value có thể là object, array hoặc một giá trị đơn như chuỗi, số, boolean hay null. Không mặc định gốc của mọi tệp JSON đều là một mảng.

Ví dụ nhỏ:

```json
{
  "host": "ubuntu-lab",
  "services": [
    {"name": "ssh", "state": "active", "port": 22},
    {"name": "cron", "state": "active", "port": null}
  ]
}
```

Trong ví dụ:

| Thành phần | Kiểu và vai trò |
|---|---|
| Toàn bộ giá trị gốc | Object |
| `"host"` | Tên khóa trong object |
| `"ubuntu-lab"` | Giá trị string |
| `"services"` | Khóa có giá trị là array |
| Mỗi mục trong `services` | Object của một dịch vụ |
| `22` | Number, khác chuỗi `"22"` |
| `null` | Một giá trị JSON riêng, không phải chuỗi `"null"` |

JSON chuẩn dùng dấu nháy kép cho chuỗi và tên khóa. Không đưa chú thích hoặc dấu phẩy thừa cuối danh sách vào dữ liệu chỉ vì chúng được chấp nhận trong một định dạng cấu hình khác.

### Kiểm tra công cụ và xem dữ liệu

```bash
command -v jq
jq --version
jq --help
```

Nếu ảnh Ubuntu đang dùng chưa có `jq`, cần cài theo quy trình quản lý gói của môi trường trước khi thực hành. Các bộ lọc cơ bản của bài được hỗ trợ rộng rãi ở những phiên bản jq thường gặp trên Ubuntu; đối chiếu tài liệu theo phiên bản khi dùng chức năng nâng cao.

Dạng gọi thông thường:

```text
jq [tuy_chon] 'BO_LOC' tep.json
```

Khi không chỉ định tệp, jq thường đọc stdin. Bộ lọc `.` giữ nguyên giá trị về mặt cấu trúc và cho jq trình bày lại đầu ra:

```text
jq '.' tep.json
```

Điều đó giúp đọc một JSON dày đặc nhưng không bảo toàn nguyên văn khoảng trắng và cách biểu diễn của nguồn. Quy trình đọc dữ liệu, áp dụng filter và ghi kết quả được giới thiệu trong [jq tutorial chính thức](https://jqlang.org/tutorial/).

Một cú pháp JSON hợp lệ chưa chứng minh đúng schema của ứng dụng. Chẳng hạn, `null` và một mảng rỗng đều có thể là JSON hợp lệ nhưng không phải object chứa `services` mà bộ lọc của bạn mong đợi.

## 2. Truy cập trường, phần tử và kiểu dữ liệu

Với object ví dụ ở phần trước, các bộ lọc có ý nghĩa:

| Bộ lọc | Kết quả hoặc đối tượng được chọn |
|---|---|
| `.` | Giá trị đầu vào hiện tại |
| `.host` | Chuỗi tên máy |
| `.services` | Cả mảng dịch vụ |
| `.services[0]` | Object đầu tiên của mảng |
| `.services[0].name` | Tên của dịch vụ đầu tiên |
| `.services[-1]` | Object cuối mảng |
| `type` | Tên kiểu của đầu vào hiện tại |
| `keys` | Mảng các khóa khi đầu vào hiện tại là object |

Chỉ số mảng bắt đầu từ `0`, không phải `1`. Một khóa object tên `"0"` và phần tử mảng số `0` là hai cách truy cập khác nhau.

Các ví dụ hỏi hình dạng:

```text
jq 'type' tep.json
jq 'keys' tep.json
jq '.services | type' tep.json
jq '.services | length' tep.json
```

`length` áp dụng cho nhiều kiểu dữ liệu với ý nghĩa khác nhau. Trong bài, khi đầu vào hiện tại là array, đó là số phần tử; khi là object, đó là số khóa. Không gọi `length` ở gốc rồi mặc định kết quả là số dịch vụ.

### Khóa có dấu chấm hoặc ký tự đặc biệt

Nếu dữ liệu có khóa `"service.name"`, cách viết sau lấy đúng khóa nguyên văn:

```text
.["service.name"]
```

Còn `.service.name` đi qua khóa `service` rồi khóa con `name`. Đây là hai đường dẫn khác nhau. Dạng ngoặc vuông cũng phù hợp với khóa có dấu gạch ngang hoặc khoảng trắng.

Trước một lỗi như không thể dùng một chuỗi để index array, kiểm tra `type`, một phần tử đại diện và đường dẫn vừa đi qua. Nhiều lỗi bộ lọc xuất phát từ việc tưởng gốc là object trong khi gốc là array, hoặc ngược lại. Các dạng index được mô tả trong [jq manual, Basic filters](https://jqlang.org/manual/v1.6/#basic-filters).

## 3. Mảng khác với luồng nhiều kết quả

Bộ lọc `.services` trả về một giá trị: chính array. Bộ lọc `.services[]` phát lần lượt các phần tử trong array thành nhiều giá trị đầu ra.

So sánh:

```text
jq '.services' tep.json
jq '.services[]' tep.json
jq '.services[].name' tep.json
```

Trong câu lệnh cuối, tên từng dịch vụ được phát thành từng giá trị string. Mặc định, jq vẫn biểu diễn mỗi chuỗi theo JSON, có dấu nháy kép.

### 3.1. Pipe bên trong jq thay đổi đầu vào hiện tại

```text
jq '.services[] | .name' tep.json
```

Dấu `|` bên trong dấu nháy là toán tử của jq. Sau `.services[]`, đầu vào hiện tại của phần `.name` là từng object dịch vụ, không còn là object gốc chứa `host`.

Ngược lại, dấu `|` ngoài bộ lọc thuộc Bash và nối các tiến trình. Ví dụ khái niệm:

```text
lenh-tao-json | jq '.services[] | .name'
```

Trong lệnh này có hai lớp pipe với hai vai trò riêng. Dấu nháy đơn quanh biểu thức jq giữ các ký hiệu như `|`, `[]` và `$` khỏi bị Bash diễn giải trước.

Một lỗi thường gặp là đi xuống mảng rồi hỏi `.host` ngay sau đó. Các object dịch vụ trong ví dụ không có `host`, nên bạn không còn ở vị trí đúng để đọc tên máy. Khi cần giữ ngữ cảnh gốc trong một bộ lọc phức tạp, jq có biến và toán tử `as`; ở mức nhập môn, hãy vẽ đường đi của dữ liệu và dựng phần tóm tắt ở đúng cấp.

### 3.2. Gom các kết quả thành một mảng mới

Dùng dấu ngoặc vuông để thu các kết quả:

```text
jq '[.services[] | .name]' tep.json
```

Kết quả là một array tên dịch vụ, thay vì nhiều JSON string độc lập. Một cách tương đương cho nhu cầu này:

```text
jq '.services | map(.name)' tep.json
```

`map` áp dụng bộ lọc cho các phần tử rồi thu kết quả vào một array. Chọn cách viết giúp bạn nhìn được kiểu đầu ra mong muốn. Nếu bước sau yêu cầu một tài liệu JSON gốc là array, đừng đưa vào một luồng nhiều object rồi gọi đó là cùng định dạng.

## 4. Lọc object bằng select

`select(dieu_kien)` giữ nguyên đầu vào hiện tại khi điều kiện đúng; nếu không đúng, nó không phát kết quả cho đầu vào đó. Nó không mặc định đổi một object thành boolean.

Ví dụ:

```text
jq '.services[] | select(.state == "active")' tep.json
```

Bộ lọc phát các object dịch vụ có trạng thái đúng bằng chuỗi `active`. Nếu chỉ cần tên:

```text
jq '.services[] | select(.state == "active") | .name' tep.json
```

Nếu cần một array object:

```text
jq '[.services[] | select(.state == "active")]' tep.json
```

Sau khi gom array, có thể dùng `length` để đếm số dịch vụ khớp. Nếu áp dụng `length` trực tiếp lên từng object đã lọc, bạn sẽ đếm khóa của từng object thay vì đếm các object.

### 4.1. Nhiều điều kiện và kiểu dữ liệu

```text
.services[] | select(.state == "active" and .enabled == true)
```

`true` ở đây là boolean, khác chuỗi `"true"`. jq không tự coi số `22` và chuỗi `"22"` là bằng nhau trong phép so sánh bằng.

Khi muốn lọc cổng theo số, hãy xác nhận trường `port` thực sự là number. Một bộ lọc có bước kiểm tra kiểu rõ ràng:

```text
.services[]
| select((.port | type) == "number")
| select(.port >= 80)
| {name, port}
```

Không dùng phép so sánh lớn/nhỏ trên dữ liệu trộn kiểu rồi mặc định đó là kiểm tra số học. jq có thứ tự so sánh giữa các kiểu JSON; một chuỗi không tự được đổi thành số theo ý định của bạn.

`tonumber` có thể chuyển một số chuỗi biểu diễn số nhưng cũng có thể lỗi với dữ liệu không hợp lệ. Chỉ chuyển kiểu khi schema hoặc yêu cầu cho phép, và phân biệt dữ liệu sai với dữ liệu được chủ động bỏ qua.

### 4.2. Không có kết quả không phải null

Nếu không có dịch vụ nào thỏa điều kiện, biểu thức duyệt rồi `select` có thể không phát giá trị nào. Nếu bọc trong `[...]`, bạn nhận `[]`: một array rỗng.

Hai kết quả này khác với việc phát một giá trị `null`. Chọn dạng array thường giúp biểu đạt rõ “tập kết quả có 0 phần tử” khi một chương trình khác cần nhận đúng một JSON document.

## 5. Tạo bản tóm tắt có cấu trúc

Có thể dựng object chỉ giữ các trường cần thiết:

```text
.services[] | {name: .name, state: .state}
```

Với trường có tên giữ nguyên, jq hỗ trợ cách viết gọn:

```text
.services[] | {name, state}
```

Các biểu thức trong object mới được tính từ đầu vào hiện tại. Nếu đang ở cấp gốc, có thể tạo một báo cáo như:

```text
{
  host: .host,
  total: (.services | length),
  active: ([.services[] | select(.state == "active")] | length)
}
```

Các dấu ngoặc tròn nhóm phần biểu thức riêng, giúp từng giá trị báo cáo có phạm vi rõ. Cách dựng object và thu mảng được mô tả trong [jq 1.8 manual](https://jqlang.org/manual/).

Khi muốn xem thứ tự có chủ đích, có thể dùng `sort_by` trên array:

```text
.services | sort_by(.name) | map({name, state})
```

Điều này đổi thứ tự kết quả báo cáo, không sửa tệp nguồn. Khi lấy tổng hoặc so sánh các số, phải giữ đơn vị. Ví dụ, tổng uptime của nhiều dịch vụ không có nghĩa là uptime của máy hoặc thời gian lịch đã trôi qua.

Object tóm tắt giữ trường rõ ràng phù hợp hơn việc nối tất cả bằng dấu cách rồi yêu cầu bước sau đoán lại vị trí cột. Chỉ chuyển sang văn bản khi đích sử dụng thực sự cần văn bản.

## 6. Chọn cách xuất: JSON, chuỗi thô và bảng

| Tùy chọn/cách lọc | Đầu ra phù hợp |
|---|---|
| Mặc định | JSON được trình bày dễ đọc |
| `-c` | Mỗi kết quả JSON được ghi ở dạng gọn trên một dòng |
| `-r` | Kết quả string được ghi trực tiếp thay vì một JSON string có dấu nháy |
| Tạo array rồi `@tsv` với `-r` | Các cột văn bản phân cách bằng Tab theo cơ chế escape của jq |
| Tạo array rồi `@csv` với `-r` | Một dòng CSV được mã hóa theo bộ lọc tương ứng |

Ví dụ lấy tên máy:

```text
jq '.host' tep.json
jq -r '.host' tep.json
```

Lệnh đầu in `"ubuntu-lab"`, lệnh sau in `ubuntu-lab` với dữ liệu ví dụ. `-r` không chuyển mọi kết quả thành văn bản không cấu trúc: nếu kết quả là object hoặc array, chúng vẫn được biểu diễn như JSON.

Ví dụ bảng tên dịch vụ và trạng thái:

```text
jq -r '.services[] | [.name, .state] | @tsv' tep.json
```

Mỗi phần tử array trở thành một cột. Dùng bộ lọc xuất phù hợp giúp xử lý các ký tự như Tab hoặc xuống hàng theo quy ước được hỗ trợ, thay vì tự nối chuỗi rồi mất ranh giới cột. Tuy nhiên, khi chuyển dữ liệu cho chương trình khác, cần bảo đảm chương trình ấy đọc đúng quy ước escape của định dạng được chọn.

Các tùy chọn nhập/xuất được liệt kê trong [jq 1.7 manual, Invoking jq](https://jqlang.org/manual/v1.7/#invoking-jq).

### Một luồng JSON gọn và một array vẫn khác nhau

```text
jq -c '.services[]' tep.json
```

tạo từng object dịch vụ trên một dòng. Đây là dạng thuận tiện để tạo dữ liệu một JSON value trên mỗi dòng, thường được gọi là JSON Lines hoặc NDJSON khi tuân thủ quy ước tương ứng.

Còn `jq -c '.services'` tạo một array gọn trên một dòng. Cả hai đều có thể trông ngắn, nhưng kiểu gốc và cách jq xử lý từng đầu vào lần sau không giống nhau.

## 7. null, trường không có và toán tử //

Với một object, truy cập một khóa không có thường cho `null`. Một khóa được khai báo rõ với giá trị `null` cũng cho `null` khi chỉ lấy giá trị. Nếu cần phân biệt, dùng `has` ở đúng object:

```text
has("note")
has("missing")
```

Một object có `"note": null` có thể cho câu trả lời `true` với `has("note")`, dù giá trị của `.note` vẫn là null. Object không có khóa `missing` cho `false` với phép kiểm tra tương ứng.

### 7.1. Giá trị thay thế bằng //

```text
.note // "Khong co ghi chu"
```

Với một giá trị đơn như trường này, `//` dùng nhánh bên phải khi phía trái cho `null` hoặc `false`. Nó không chỉ có nghĩa “thiếu khóa”.

Đặc biệt:

| Giá trị phía trái | Với `// "du-phong"` |
|---|---|
| `null` | Dùng `"du-phong"` |
| `false` | Dùng `"du-phong"` |
| `0` | Giữ `0` |
| `""` | Giữ chuỗi rỗng |
| `[]` | Giữ array rỗng |

Với trường boolean `enabled`, thay `false` bằng một giá trị mặc định khác có thể làm sai ý nghĩa dữ liệu. Nếu chỉ muốn thay null và giữ false, biểu đạt điều kiện riêng, chẳng hạn `if .enabled == null then ... else .enabled end` trong ngữ cảnh phù hợp.

Các giá trị false/null và alternative operator được định nghĩa trong [tài liệu jq của dự án](https://fuchsia.googlesource.com/third_party/github.com/jqlang/jq/%2B/83f375cc831039396167d4d2b5f901f4b33a8707/docs/content/manual/manual.yml).

### 7.2. Dấu ? không sửa schema

`.services[]?` có thể bỏ qua một số lỗi khi không thể duyệt đầu vào theo cách đó. Nó hữu ích với dữ liệu chủ động cho phép thiếu, nhưng cũng có thể biến lỗi cấu trúc thành không có kết quả.

Nếu nguồn đáng lẽ luôn có array `services`, việc nó đổi thành một chuỗi cần được báo hoặc điều tra. Đừng rải `?` ở mọi bước chỉ để làm bộ lọc không báo lỗi. Kiểm tra `type` và khóa bắt buộc trước khi quyết định phần nào có thể bỏ qua.

## 8. Truyền biến Bash như dữ liệu

Giả sử người dùng chọn trạng thái cần tìm:

```bash
trang_thai='active'
jq --arg state "$trang_thai" '.services[] | select(.state == $state) | .name' tep.json
```

`$trang_thai` là biến Bash, được Bash đưa thành giá trị của tùy chọn `--arg`. `$state` bên trong bộ lọc là biến jq. Dấu nháy đơn giữ nguyên mã lọc, còn dấu nháy kép bảo toàn giá trị biến Bash thành một đối số.

`--arg` luôn tạo giá trị string. Với một tham số cần là số JSON:

```bash
cong='80'
jq --argjson port "$cong" '.services[] | select(.port == $port) | .name' tep.json
```

`--argjson` phân tích đối số theo JSON: `80` trở thành number. Nếu dùng `--arg port 80`, biến jq nhận chuỗi `"80"`, không bằng số `80` của dữ liệu.

Chỉ dùng `--argjson` khi giá trị đầu vào phải là JSON hợp lệ theo yêu cầu. Đừng ghép trực tiếp nội dung do người dùng cung cấp vào chuỗi mã lọc hoặc dùng `eval` để nối câu lệnh. Hai cơ chế tham số đã tách dữ liệu khỏi biểu thức để bạn không phải tự chèn dấu nháy thủ công.

## 9. Mã thoát và điều kiện bằng -e

Một bộ lọc chạy bình thường mà không có kết quả phù hợp có thể vẫn trả mã `0` khi không dùng `-e`. Không dùng riêng mã mặc định để kết luận “đã tìm được dịch vụ”.

Với `-e`, trong trường hợp bộ lọc xử lý bình thường:

| Kết quả cuối của bộ lọc | Mã theo quy tắc -e |
|---|---|
| Không phải `false` và không phải `null` | `0` |
| Là `false` hoặc `null` | `1` |
| Không tạo được giá trị kết quả hợp lệ nào | `4` |

Lỗi cú pháp bộ lọc, lỗi đọc hoặc lỗi dữ liệu còn có trạng thái lỗi riêng. Luôn đọc stderr; không gán mọi mã khác `0` thành “không có dịch vụ”. Quy tắc `-e` được nêu trong [jq manual, exit status](https://jqlang.org/manual/dev/#invoking-jq).

### Đưa câu hỏi về đúng một boolean

Với một array dịch vụ đã có cấu trúc như bài, muốn biết có dịch vụ active hay không:

```text
jq -e '.services | any(.state == "active")' tep.json
```

Khi dùng trong Bash, có thể kiểm tra bằng `if` và giữ mã khi không thành công:

```bash
if jq -e '.services | any(.state == "active")' tep.json > /dev/null; then
    printf '%s\n' 'Co dich vu active trong du lieu'
else
    ma_jq=$?
    printf 'Dieu kien khong dat hoac co loi; ma jq = %d\n' "$ma_jq" >&2
fi
```

`any` trả một boolean cho câu hỏi tồn tại. Array rỗng không có phần tử thỏa, nên kết quả là false. Việc bộ lọc chỉ in `[]` với `-e` sẽ không tự làm điều kiện thất bại: array rỗng vẫn không phải false/null. Tương tự, số `0` cũng không tự là false trong jq.

Nếu cho bộ lọc phát nhiều kết quả, `-e` chịu ảnh hưởng kết quả cuối theo quy tắc của nó. Vì thế, khi điều khiển luồng script, dựng đúng một boolean diễn đạt câu hỏi thường dễ hiểu hơn dựa vào một luồng object được lọc.

## 10. Thực hành với bản chụp giả của năm dịch vụ

### 10.1. Dữ kiện

Tệp sau là dữ liệu học tập tự tạo, không lấy từ máy Ubuntu thật. Thời điểm chỉ gắn nhãn bản chụp giả; các giá trị trạng thái và uptime không mô tả môi trường của người học.

```bash
if thu_muc_lab=$(mktemp -d); then
    cat > "$thu_muc_lab/services.json" <<'EOF'
{
  "host": "ubuntu-lab",
  "collected_at": "2026-12-15T09:00:00+07:00",
  "services": [
    {"name": "ssh", "state": "active", "enabled": true, "port": 22, "uptime_seconds": 7200},
    {"name": "nginx", "state": "active", "enabled": true, "port": 80, "uptime_seconds": 3600},
    {"name": "cron", "state": "active", "enabled": true, "port": null, "uptime_seconds": 9000},
    {"name": "backup", "state": "inactive", "enabled": false, "port": null, "uptime_seconds": 0},
    {"name": "demo", "state": "inactive", "enabled": false, "port": 8080, "uptime_seconds": 0}
  ],
  "note": null
}
EOF
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu tạo tệp thành công. Giữ biến trong cùng phiên Bash. `enabled` và `state` là hai trường riêng trong dữ liệu; không suy ra một trường từ trường kia. `port: null` chỉ có nghĩa bài chưa gán một cổng trong bản ghi, không chứng minh dịch vụ thật không dùng mạng.

### 10.2. Đề bài A: đọc đúng cấp

```bash
jq 'type' "$thu_muc_lab/services.json"
jq 'keys' "$thu_muc_lab/services.json"
jq '.services | length' "$thu_muc_lab/services.json"
jq -r '.services[0].name' "$thu_muc_lab/services.json"
```

Xác định kiểu gốc, số dịch vụ và tên dịch vụ đầu tiên. Phân biệt số khóa gốc với số phần tử của `services`.

### 10.3. Đề bài B: lọc và thu kết quả

```bash
jq -r '.services[] | select(.state == "active") | .name' "$thu_muc_lab/services.json"

jq '[.services[] | select(.state == "active") | .name]' "$thu_muc_lab/services.json" > "$thu_muc_lab/active-names.json"

jq '{host: .host, total: (.services | length), active: ([.services[] | select(.state == "active")] | length)}' "$thu_muc_lab/services.json"
```

Dự đoán tên nào được chọn, kiểu gốc của `active-names.json` và ba giá trị trong bản tóm tắt. Các lệnh chỉ đọc `services.json`; tệp nguồn không được sửa.

### 10.4. Đề bài C: truyền tham số theo đúng kiểu

```bash
trang_thai='inactive'
jq -r --arg state "$trang_thai" '.services[] | select(.state == $state) | .name' "$thu_muc_lab/services.json"

cong='80'
jq -r --argjson port "$cong" '.services[] | select(.port == $port) | .name' "$thu_muc_lab/services.json"
```

Giải thích sự khác nhau giữa `$state`, `$port` trong jq và hai biến Bash. Nếu đổi `--argjson port` thành `--arg port` ở lệnh thứ hai nhưng giữ dữ liệu gốc, kết quả có còn giống nhau không?

### 10.5. Đề bài D: khóa null và khóa không có

```bash
jq '.note, .missing' "$thu_muc_lab/services.json"
jq 'has("note"), has("missing")' "$thu_muc_lab/services.json"
jq '.note // "Khong co ghi chu"' "$thu_muc_lab/services.json"
```

Dấu phẩy trong các bộ lọc này yêu cầu phát lần lượt hai kết quả từ cùng đầu vào. Giải thích vì sao hai lần truy cập giá trị đều cho null nhưng hai phép `has` không giống nhau.

### 10.6. Đề bài E: xuất từng object và đọc lại

```bash
jq -c '.services[]' "$thu_muc_lab/services.json" > "$thu_muc_lab/services.jsonl"
jq -r 'select(.state == "active") | .name' "$thu_muc_lab/services.jsonl"
jq -s 'map(select(.state == "active")) | length' "$thu_muc_lab/services.jsonl"
```

`services.jsonl` có một object dịch vụ trên mỗi dòng. Ở lần đọc không có `-s`, jq chạy bộ lọc riêng cho từng JSON value. `-s` thu các giá trị đầu vào thành một array trước khi chạy bộ lọc một lần. Không viết `.services[]` cho lần đọc JSONL này vì mỗi đầu vào hiện là một object dịch vụ, không còn là object gốc của tệp ban đầu.

### 10.7. Đề bài F: điều kiện không đạt khác lỗi cú pháp

```bash
jq -e '.services | any(.state == "failed")' "$thu_muc_lab/services.json"
ma_jq=$?
printf 'Ma dieu kien failed: %d\n' "$ma_jq"
```

Dự đoán cả dữ liệu được in và mã thoát. Sau đó hỏi điều kiện active để đối chiếu:

```bash
jq -e '.services | any(.state == "active")' "$thu_muc_lab/services.json"
ma_jq=$?
printf 'Ma dieu kien active: %d\n' "$ma_jq"
```

Bài không yêu cầu làm hỏng tệp nguồn để tạo lỗi parser. Phân biệt câu hỏi nghiệp vụ không đạt với cú pháp dữ liệu hoặc cú pháp bộ lọc không hợp lệ.

## 11. Phần tự đối chiếu

| Bài | Kết quả mong đợi theo đúng dữ liệu đã tạo |
|---|---|
| A | Gốc là object; có bốn khóa gốc; array services có 5 phần tử; phần tử đầu tên ssh |
| B | Ba tên active theo thứ tự nguồn: ssh, nginx, cron; tệp kết quả có gốc array |
| B, báo cáo | host là ubuntu-lab, total là 5, active là 3 |
| C, trạng thái | backup và demo |
| C, cổng số 80 | nginx; nếu truyền chuỗi bằng --arg thì không bằng số 80 trong dữ liệu |
| D | Hai giá trị đều null; has(note) là true, has(missing) là false; giá trị thay thế là chuỗi ghi chú |
| E | Có 5 object riêng; ba tên active như B; phép thu mảng và đếm trả 3 |
| F, failed | In false và trả 1 khi dùng -e |
| F, active | In true và trả 0 khi dùng -e |

Tệp JSONL có 5 dòng vì ở đây từng object được `-c` ghi gọn trên một dòng. Không lấy số dòng của bản JSON được trình bày đẹp làm số dịch vụ: một object có thể chiếm nhiều dòng hiển thị.

Nếu cần xuất bảng các dịch vụ có cổng được ghi bằng number:

```bash
jq -r '.services[] | select((.port | type) == "number") | [.name, .port] | @tsv' "$thu_muc_lab/services.json"
```

Ba cặp giá trị mong đợi là `ssh` với `22`, `nginx` với `80`, `demo` với `8080`. Tab ngăn giữa hai cột. Bộ lọc này không giữ `cron` và `backup` vì trường cổng của chúng là null trong dữ liệu bài.

### Dọn dữ liệu đã tạo

Khi biến còn trỏ đúng thư mục thực hành:

```bash
rm -- "$thu_muc_lab/services.json" "$thu_muc_lab/active-names.json" "$thu_muc_lab/services.jsonl"
rmdir -- "$thu_muc_lab"
```

Nếu chưa thực hiện một phần tạo đầu ra, tên tương ứng có thể chưa tồn tại. Kiểm tra thông báo và dữ liệu còn lại. Không cần xóa đệ quy; `rmdir` không bỏ một thư mục vẫn chứa thêm dữ liệu.

## 12. Áp dụng vào luồng dữ liệu quản trị

Khi dữ liệu đến từ một API hoặc lệnh hệ thống, trước hết kiểm tra nguồn đó đã hoàn tất thành công và đầu ra thực sự là JSON. Một trang HTML báo lỗi hoặc thông báo chẩn đoán trộn vào stdout không thể được biến thành dữ liệu đúng bằng cách thêm `?` vào bộ lọc.

Với pipeline Bash, mã của jq ở cuối không tự bảo đảm tiến trình thu thập ở phía trước thành công nếu không xử lý trạng thái cả pipeline. Cũng có tình huống nguồn bị cắt ngắn hoặc chỉ có một phần các trang kết quả. jq chỉ xử lý những dữ liệu đã được cung cấp; nó không tự lấy các trang còn lại hoặc xác nhận tính đầy đủ của API.

Một lệnh như `jq '.' tep.json > /dev/null` có thể giúp phát hiện lỗi parse khi đọc, nhưng đầu vào rỗng không tự được biến thành một object bắt buộc, và JSON hợp lệ không đồng nghĩa schema hợp lệ. Đặt tiêu chí rõ về kiểu gốc, khóa bắt buộc và số lượng đầu vào nếu tác vụ cần kiểm tra đầy đủ.

`-s` thuận tiện cho tập JSONL nhỏ nhưng thu toàn bộ đầu vào vào một array lớn. Một JSON gốc là array rất lớn cũng cần được phân tích với chi phí bộ nhớ tương ứng trong cách dùng thông thường. Khi dữ liệu vượt phạm vi đó, jq có chế độ xử lý streaming với mô hình đầu vào khác; không chỉ thêm `--stream` vào cùng bộ lọc rồi mong kết quả giữ nguyên.

Cuối cùng, giữ nguồn và đầu ra là hai tên khác nhau. Dạng `jq '...' tep.json > tep.json` có thể khiến shell làm rỗng nguồn trước khi jq đọc. Bài chỉ tạo đầu ra mới; nếu công việc thật cần thay tệp, phải có cách ghi, kiểm chứng và thay thế phù hợp với quyền, metadata và tính nhất quán cần giữ.

Một bộ lọc jq dễ kiểm chứng bắt đầu bằng hình dạng đầu vào, tiếp đến là điều kiện lựa chọn, sau cùng mới là hình dạng đầu ra. Khi biết từng bước đang nhận object, array hay một luồng giá trị, bạn có thể đọc dữ liệu quản trị Linux bằng cấu trúc thực của nó và giải thích được vì sao kết quả có những bản ghi ấy.
