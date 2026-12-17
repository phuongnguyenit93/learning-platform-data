# Header, query parameter, path parameter và nội dung yêu cầu

> **Trọng tâm bài học:** Phân biệt bốn nguồn dữ liệu của yêu cầu HTTP và biến chúng thành đầu vào có kiểu, có giới hạn cho ứng dụng Python. **Nguyên tắc cốt lõi:** Mỗi quyết định nghiệp vụ cần một nguồn dữ liệu rõ ràng; dữ liệu từ path, query, header và body đều phải được kiểm tra trước khi thao tác tài nguyên.

## Mục tiêu học tập

- Phân loại đúng path parameter, query parameter, header và body trong một yêu cầu cụ thể.
- Thiết kế hợp đồng đầu vào có nguồn duy nhất, giá trị mặc định, miền giá trị và chính sách tham số lặp.
- Phân tích query và JSON bằng thư viện chuẩn Python, đồng thời phân biệt lỗi cú pháp với lỗi cấu trúc dữ liệu.
- Xây dựng luồng tạo công việc có kiểm tra đầu vào, quyền theo tài nguyên và phản hồi lỗi nhất quán.
- Kiểm chứng trường hợp rỗng, lặp, sai kiểu và vượt giới hạn mà không làm lộ thông tin nhạy cảm qua log.

Một hàm xử lý yêu cầu web không chỉ nhận “một URL”. Nó nhận nhiều nhóm dữ liệu có vai trò khác nhau: đường dẫn xác định tài nguyên, query điều chỉnh yêu cầu, header mô tả cách giao tiếp, còn body mang nội dung cần xử lý. Nếu nhập nhằng các nhóm này, ứng dụng dễ đọc nhầm tham số, làm lộ dữ liệu trong nhật ký hoặc chấp nhận một yêu cầu có nhiều cách hiểu.

Trong ứng dụng Python, framework thường giúp tách và giải mã dữ liệu HTTP. Lập trình viên vẫn phải quyết định dữ liệu thuộc vị trí nào, nhận những kiểu và giá trị nào, và từ chối trường hợp không hợp lệ ra sao. Những quyết định đó là một phần của hợp đồng API, không phải chi tiết có thể giao hoàn toàn cho bộ phân tích HTTP.

## 1. Bốn vị trí dữ liệu trong một yêu cầu

Giả sử ứng dụng quản lý công việc cung cấp thao tác tạo công việc trong một dự án. Lệnh sau minh họa một yêu cầu gửi đến máy chủ phát triển:

```bash
curl --request POST \
  'http://localhost:8000/projects/42/tasks?notify=true' \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --header 'X-Request-ID: demo-001' \
  --data-binary '{"title":"Rà soát bản phát hành","priority":"high"}'
```

Lệnh này cần một endpoint tương ứng đang chạy; nó không tự tạo máy chủ. `curl` đảm nhiệm việc gửi và đóng khung nội dung yêu cầu, bao gồm độ dài khi cần.

| Thành phần | Giá trị trong ví dụ | Vai trò |
|---|---|---|
| HTTP method | `POST` | Thao tác được yêu cầu |
| Path | `/projects/42/tasks` | Vị trí tài nguyên hoặc tập tài nguyên |
| Path parameter | `project_id = 42` | Dự án đích, được lấy từ một phần của path |
| Query parameter | `notify = true` | Tùy chọn gửi thông báo khi thực hiện thao tác |
| Header | `Content-Type: application/json` | Khai báo định dạng body gửi lên |
| Header | `Accept: application/json` | Nêu kiểu biểu diễn mong muốn ở phản hồi |
| Header | `X-Request-ID: demo-001` | Mã tương quan để hỗ trợ theo dõi yêu cầu |
| Body | Đối tượng JSON chứa `title`, `priority` | Dữ liệu của công việc cần tạo |

Trong route `/projects/{project_id}/tasks`, `{project_id}` là ký hiệu của bộ định tuyến. Client gửi giá trị thật như `42`, không gửi dấu ngoặc nhọn đó.

Không nên tạo hai nguồn cho cùng một quyết định. Chẳng hạn, nếu dự án đích đã được xác định bởi path thì body không cần lặp lại `project_id`. Nếu vẫn cho phép lặp, hợp đồng phải quy định và kiểm tra tính nhất quán, thay vì âm thầm lấy một bên ghi đè bên kia.

## 2. Path parameter: xác định tài nguyên nào

### 2.1. Path có cấu trúc do ứng dụng định nghĩa

Với route:

```text
/projects/{project_id}/tasks/{task_id}
```

Yêu cầu đến `/projects/42/tasks/105` có thể được bộ định tuyến tách thành:

```text
project_id = "42"
task_id = "105"
```

Ở ranh giới HTTP, đây là dữ liệu bên ngoài. Framework có thể chuyển chúng thành số nguyên trước khi gọi hàm xử lý, nhưng chỉ khi khai báo route hoặc cơ chế kiểm tra của framework yêu cầu như vậy.

Đối với một mã dự án kiểu số nguyên dương, cần phân biệt ba câu hỏi:

1. Giá trị có đúng dạng được phép không? Ví dụ chỉ chứa chữ số ASCII, không có dấu âm.
2. Giá trị có nằm trong miền cho phép không? Ví dụ lớn hơn hoặc bằng 1.
3. Dự án đó có tồn tại và người gọi có quyền thao tác không?

Chuyển chuỗi thành `int` chỉ giải quyết một phần của câu đầu tiên. Một ID hợp lệ về kiểu không chứng minh được tài nguyên tồn tại, cũng không cấp quyền truy cập tài nguyên đó.

### 2.2. Không dùng path cho mọi thứ

Path phù hợp cho định danh hoặc cấu trúc phân cấp của tài nguyên:

```text
/users/17
/projects/42/tasks/105
```

Query phù hợp hơn cho bộ lọc hoặc cách lấy một tập kết quả:

```text
/projects/42/tasks?status=open&limit=20
```

Đây là lựa chọn thiết kế, không phải một luật HTTP bắt buộc mọi API phải theo. Quan trọng là hợp đồng nhất quán và người gọi không phải đoán trường nào quyết định tài nguyên đích.

### 2.3. Mã hóa đường dẫn không phải kiểm tra nghiệp vụ

Một segment của path có thể được percent-encode. Ví dụ `%20` biểu diễn dấu cách. Hãy để bộ định tuyến xử lý việc giải mã theo cấu hình của nó; không tự gọi giải mã nhiều lần trên một giá trị framework đã giải mã.

Dấu `/` phân tách các segment. Việc xử lý một dấu `/` được mã hóa có thể khác nhau giữa proxy, máy chủ và framework. Vì vậy, không thiết kế một ID tùy ý chứa dấu `/` rồi giả định rằng mọi tầng sẽ giữ nguyên nó trong một segment.

Path cũng không tự động là đường dẫn tệp trên máy chủ. Không nối trực tiếp một path parameter vào tên tệp cần đọc. Nếu ứng dụng cần phục vụ tệp, nên ánh xạ một ID nghiệp vụ sang vị trí đã được kiểm soát, hoặc dùng cơ chế phục vụ tệp an toàn của framework.

## 3. Query parameter: lọc, phân trang và tùy chọn

### 3.1. Query là phần sau dấu hỏi

Với URL:

```text
https://api.example.test/projects/42/tasks?status=open&limit=20
```

Query là:

```text
status=open&limit=20
```

Quy ước phổ biến là ghép các cặp tên và giá trị bằng `&`, dùng `=` để phân tách tên với giá trị. Query không mặc nhiên có kiểu số, boolean hoặc danh sách. Các kiểu đó do hợp đồng ứng dụng và bộ phân tích quy định.

Ví dụ:

| Chuỗi đầu vào | Câu hỏi ứng dụng phải trả lời |
|---|---|
| Không có `limit` | Dùng mặc định nào? |
| `limit=` | Rỗng có hợp lệ không, hay phải báo lỗi? |
| `limit=0` | Có cho phép trả về không phần tử không? |
| `limit=abc` | Báo lỗi chuyển kiểu như thế nào? |
| `limit=20&limit=50` | Từ chối, lấy một giá trị hay xem là danh sách? |
| `notify=false` | Chuyển từ chuỗi sang boolean theo tập giá trị nào? |

Một lỗi Python thường gặp là:

```python
bool("false")  # True, vì đây là một chuỗi không rỗng
```

Phải phân tích giá trị boolean theo hợp đồng, chẳng hạn chỉ nhận chính xác `true` hoặc `false`, thay vì dùng tính đúng/sai của chuỗi.

### 3.2. Tham số lặp có thể là chủ ý

Đối với tìm kiếm theo nhiều nhãn, một hợp đồng hợp lý là:

```text
/tasks?tag=python&tag=release&limit=20
```

Ở đây, `tag` là một danh sách; `limit` là giá trị đơn. Không nên đổi toàn bộ query sang một dictionary chứa duy nhất một chuỗi cho mỗi khóa nếu làm như vậy sẽ mất các giá trị lặp cần thiết.

Quy tắc cho tham số lặp cần được áp dụng nhất quán. Nếu một tầng lấy giá trị đầu và tầng khác lấy giá trị cuối của `limit`, cùng một yêu cầu có thể mang hai ý nghĩa khác nhau. Với trường chỉ nhận một giá trị, từ chối trường hợp lặp là một chính sách dễ kiểm tra.

### 3.3. Phân tích query bằng thư viện chuẩn Python

Các ví dụ Python trong bài dùng cú pháp type hint của Python 3.10 trở lên và không cần thư viện bên ngoài.

Ví dụ dưới đây chỉ nhận `limit` và `tag`. Hợp đồng của nó là:

- `limit` mặc định bằng 20, chỉ nhận số nguyên từ 1 đến 100 và chỉ xuất hiện một lần.
- `tag` được phép lặp, tối đa 5 giá trị; mỗi giá trị sau khi bỏ khoảng trắng hai đầu dài từ 1 đến 30 ký tự.
- Tham số không được công bố bị từ chối để tránh che giấu lỗi gõ tên.

```python
import re
from urllib.parse import parse_qs


def parse_list_query(query_string: str) -> tuple[int, list[str]]:
    # Đầu vào là riêng phần query, không phải toàn bộ URL.
    params = parse_qs(
        query_string,
        keep_blank_values=True,
        strict_parsing=True,
        encoding="utf-8",
        errors="strict",
        max_num_fields=16,
    )

    if set(params) - {"limit", "tag"}:
        raise ValueError("Query chứa tham số không được hỗ trợ")

    limits = params.get("limit", ["20"])
    if len(limits) != 1:
        raise ValueError("limit chỉ được xuất hiện một lần")
    if re.fullmatch(r"[0-9]{1,3}", limits[0]) is None:
        raise ValueError("limit phải là số nguyên từ 1 đến 100")

    limit = int(limits[0])
    if not 1 <= limit <= 100:
        raise ValueError("limit phải nằm trong khoảng 1 đến 100")

    tags = [value.strip() for value in params.get("tag", [])]
    if len(tags) > 5 or any(not 1 <= len(tag) <= 30 for tag in tags):
        raise ValueError("Chỉ nhận tối đa 5 tag, mỗi tag dài 1 đến 30 ký tự")

    return limit, tags


print(parse_list_query("tag=python&tag=release&limit=20"))
# (20, ['python', 'release'])

print(parse_list_query(""))
# (20, [])
```

`keep_blank_values=True` giữ lại `tag=` để ứng dụng phát hiện và từ chối nhãn rỗng. Nếu bỏ mất giá trị rỗng ngay từ đầu, ứng dụng có thể hiểu sai rằng người gọi không truyền tham số đó.

`strict_parsing=True` từ chối một số dạng cặp query không đúng cú pháp mà bộ phân tích này mong đợi; nó không thay thế toàn bộ việc kiểm tra URL và quy tắc nghiệp vụ. `max_num_fields` giới hạn số trường được phân tích, không giới hạn tổng số byte của URL. Giới hạn độ dài request target vẫn cần đặt ở tầng máy chủ hoặc proxy phù hợp.

Trong framework, nên dùng kiểu multimap hoặc phương thức lấy danh sách tham số của framework nếu nó đã thực hiện bước phân tích này. Không phân tích lại một cấu trúc đã được giải mã mà không biết rõ định dạng của nó.

### 3.4. Tạo query bằng encoder

Không nên nối trực tiếp dữ liệu người dùng vào URL. Dùng encoder để các dấu đặc biệt không biến thành dấu phân cách:

```python
from urllib.parse import urlencode

query = urlencode({"q": "Python & API", "tag": ["web", "cơ bản"]}, doseq=True)
print(query)
# q=Python+%26+API&tag=web&tag=c%C6%A1+b%E1%BA%A3n
```

Trong quy ước query kiểu form mà `urlencode` và `parse_qs` sử dụng, dấu `+` biểu diễn dấu cách; dấu cộng thật được mã hóa thành `%2B`. Không áp dụng quy tắc đổi `+` thành dấu cách cho mọi vị trí trong URL, đặc biệt là path.

Phần sau dấu `#` là fragment và không được client gửi làm thành phần của request target HTTP. Ví dụ `?q=python#examples` không có nghĩa là máy chủ nhận giá trị query `python#examples`. Nếu dấu `#` thuộc dữ liệu cần gửi, encoder phải mã hóa nó.

## 4. Header: metadata của thông điệp

### 4.1. Phân biệt tên header và giá trị header

Tên field HTTP không phân biệt hoa thường. `Content-Type`, `content-type` và `CONTENT-TYPE` cùng chỉ một tên field. Framework thường cung cấp đối tượng header có cách tra cứu phù hợp; một dictionary Python thông thường thì không tự có tính chất này.

Không được suy từ quy tắc đó rằng mọi giá trị header cũng không phân biệt hoa thường. Cách so sánh và diễn giải giá trị phụ thuộc từng field. Ví dụ một mã định danh ứng dụng tự đặt có thể phân biệt hoa thường.

Một số header có thể xuất hiện nhiều lần hoặc biểu diễn một danh sách. Không tự ghép hoặc tách tất cả bằng dấu phẩy. Quy tắc kết hợp thuộc về định nghĩa của từng header và nên để thư viện HTTP xử lý.

### 4.2. Những header cần phân biệt

| Header | Ý nghĩa trong yêu cầu | Lưu ý |
|---|---|---|
| `Content-Type` | Kiểu nội dung của body gửi lên | Không chứng minh rằng body thật sự đúng định dạng |
| `Accept` | Kiểu biểu diễn client mong muốn nhận | Không chỉ định định dạng body đang gửi |
| `Authorization` | Thông tin phục vụ xác thực theo một cơ chế | Không ghi nguyên giá trị vào log |
| `Cookie` | Dữ liệu cookie client gửi theo phạm vi cookie | Thường do framework quản lý; vẫn là dữ liệu không đáng tin |
| `Content-Length` | Độ dài body theo byte khi dùng cơ chế này | Không phải số ký tự; không tự tính thủ công khi client đã hỗ trợ |
| `Content-Encoding` | Cách mã hóa nội dung, chẳng hạn nén | Khác với media type trong `Content-Type` |
| `X-Request-ID` | Ví dụ mã tương quan do ứng dụng quy ước | Không phải bằng chứng về danh tính người gọi |

`Content-Type: application/json` không tương đương với “body là một đối tượng JSON có đúng trường ứng dụng cần”. Body vẫn có thể là JSON lỗi cú pháp, một mảng JSON, hoặc một đối tượng thiếu trường bắt buộc.

Tương tự, `Accept: application/json` không tự đảm bảo ứng dụng sẽ trả JSON. Máy chủ cần có chính sách thương lượng nội dung và triển khai phản hồi phù hợp. Khi không có kiểu biểu diễn đáp ứng được yêu cầu `Accept`, một thiết kế có thể trả `406 Not Acceptable`.

### 4.3. Header không phải một vùng dữ liệu đáng tin hơn

Header do client gửi cũng cần kiểm tra. Ví dụ, mã tương quan có thể được giới hạn độ dài và tập ký tự để thuận tiện cho việc theo dõi. Không dùng giá trị `User-Agent`, `Origin` hoặc một header tự đặt để thay thế xác thực.

Trong hệ thống có proxy, các header chuyển tiếp có thể giúp ứng dụng biết địa chỉ hoặc giao thức ban đầu. Chỉ tin chúng qua cấu hình proxy tin cậy, không tin tùy ý giá trị do một client trực tiếp cung cấp. Đây là một phần cấu hình triển khai, không phải quyền mặc định của bất kỳ header nào mang tên có vẻ nội bộ.

Thông tin xác thực nên đi theo cơ chế được thiết kế cho nó, thường qua header hoặc cookie phù hợp và luôn trên HTTPS. Đưa token vào query dễ khiến nó xuất hiện trong lịch sử trình duyệt, access log hoặc các công cụ quan sát URL. Body cũng không phải nơi an toàn nếu ứng dụng ghi toàn bộ body vào log.

## 5. Body: dữ liệu có cấu trúc của thao tác

### 5.1. Chọn bộ phân tích theo media type

Body là một dãy byte. Cần biết cách diễn giải dãy byte đó trước khi đọc các trường nghiệp vụ.

| Content-Type thường gặp | Dữ liệu phù hợp | Cách xử lý ở ứng dụng Python |
|---|---|---|
| `application/json` | Đối tượng, mảng và dữ liệu JSON | JSON decoder rồi kiểm tra cấu trúc và kiểu |
| `application/x-www-form-urlencoded` | Biểu mẫu đơn giản | Form parser, chú ý các trường có thể lặp |
| `multipart/form-data` | Biểu mẫu có tệp hoặc nhiều phần | Multipart parser của framework, kèm giới hạn tệp và số phần |
| `text/plain` | Văn bản thuần theo hợp đồng | Giải mã byte thành chuỗi với encoding đã thống nhất |
| `application/octet-stream` | Dữ liệu nhị phân tổng quát | Đọc byte hoặc luồng, không tự coi là JSON |

Với `multipart/form-data`, client cần gửi tham số boundary đúng với body. Khi dùng một HTTP client có hỗ trợ upload, hãy để client tạo cả body và header multipart tương ứng; đừng tự đặt `Content-Type: multipart/form-data` mà thiếu boundary.

JSON truyền giữa các hệ thống dùng UTF-8. Trong Python, một chuỗi JSON và một đối tượng Python không phải cùng kiểu dữ liệu. `json.loads(...)` chuyển văn bản JSON thành dữ liệu Python; `json.dumps(...)` thực hiện chiều ngược lại. Đừng tuần tự hóa một chuỗi JSON lần nữa khi HTTP client đã cung cấp chế độ gửi đối tượng JSON.

### 5.2. Body rỗng khác với JSON null và đối tượng rỗng

Ba trường hợp sau không tương đương:

```text
Body không có byte nào
Body có nội dung: null
Body có nội dung: {}
```

- Body rỗng có thể là hợp lệ với một endpoint không nhận nội dung, nhưng không phải một tài liệu JSON hoàn chỉnh.
- `null` là JSON hợp lệ; sau khi giải mã trong Python nó thành `None`.
- `{}` là một đối tượng JSON rỗng; nó có thể vẫn thiếu trường nghiệp vụ bắt buộc.

Trong một đối tượng JSON, trường không xuất hiện cũng khác với trường được đặt bằng `null`. Ví dụ, ở API cập nhật từng phần, bỏ qua `description` có thể mang nghĩa “không thay đổi”, còn `"description": null` có thể mang nghĩa “xóa mô tả”. Chỉ chấp nhận nghĩa đó nếu hợp đồng đã quy định rõ.

### 5.3. JSON hợp lệ vẫn phải kiểm tra schema

Đoạn mã sau minh họa ranh giới đọc body của thao tác tạo công việc. Nó dùng thư viện chuẩn, không dựng HTTP server. Adapter của framework sẽ truyền vào giá trị `Content-Type` đã đọc từ header và body dạng byte.

Chính sách của ví dụ là chỉ nhận một đối tượng JSON UTF-8 với `title` bắt buộc, `priority` tùy chọn. Không nhận trường lạ hoặc khóa JSON lặp.

```python
import json


class RequestInputError(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Khóa JSON không được lặp")
        result[key] = value
    return result


def reject_non_json_constant(value):
    # json.loads mặc định còn nhận NaN/Infinity; hợp đồng này không nhận.
    raise ValueError("Hằng số không thuộc định dạng JSON được chấp nhận")


def parse_create_body(content_type: str | None, body: bytes) -> dict[str, str]:
    # Giới hạn minh họa: 16 KiB. Tầng HTTP phải giới hạn khi đọc nữa.
    if len(body) > 16 * 1024:
        raise RequestInputError(413, "Body vượt giới hạn cho phép")

    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise RequestInputError(415, "Endpoint chỉ nhận application/json")

    try:
        data = json.loads(
            body.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_non_json_constant,
        )
    except ValueError as exc:
        # Bao gồm lỗi UTF-8, lỗi JSON và các chính sách decoder ở trên.
        raise RequestInputError(400, "Body không phải tài liệu JSON hợp lệ") from exc

    if not isinstance(data, dict):
        raise RequestInputError(400, "Body phải là một đối tượng JSON")
    if set(data) - {"title", "priority"}:
        raise RequestInputError(400, "Body có trường không được hỗ trợ")

    title = data.get("title")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
        raise RequestInputError(400, "title phải là chuỗi dài 1 đến 200 ký tự")

    priority = data.get("priority", "normal")
    if not isinstance(priority, str) or priority not in {"low", "normal", "high"}:
        raise RequestInputError(400, "priority phải là low, normal hoặc high")

    return {"title": title.strip(), "priority": priority}


if __name__ == "__main__":
    payload = '{"title":"Rà soát bản phát hành","priority":"high"}'.encode("utf-8")
    print(parse_create_body("application/json", payload))
    # {'title': 'Rà soát bản phát hành', 'priority': 'high'}
```

Ở đây, giới hạn 200 ký tự áp dụng sau khi bỏ khoảng trắng hai đầu; nó không phải giới hạn 200 byte. Giới hạn body lại tính theo byte. Hai giới hạn phục vụ hai mục đích khác nhau.

Việc tách media type khỏi tham số bằng `;` trong ví dụ đủ cho việc kiểm tra loại JSON đã chọn; đây không phải một bộ phân tích tổng quát cho mọi tham số của `Content-Type`. Những định dạng như multipart cần parser chuyên dụng, không mở rộng bằng cách tự chia chuỗi tùy ý.

Trong một ứng dụng thật, nên dùng tính năng khai báo schema và kiểm tra dữ liệu của framework nếu đã có. Mục tiêu của ví dụ là làm rõ các lớp kiểm tra, không khuyến khích viết lại toàn bộ hạ tầng HTTP. Bộ phân tích JSON cũng không thay cho giới hạn độ sâu, thời gian xử lý và tài nguyên của dịch vụ.

### 5.4. Không gắn cứng vị trí dữ liệu với method

`POST` vẫn có thể có query parameter, như `notify=true` trong ví dụ đầu bài. Không có quy tắc “GET đọc query, POST chỉ đọc body”. Mỗi nguồn dữ liệu phải được đọc theo hợp đồng của endpoint.

Ngược lại, đừng thiết kế API công khai phụ thuộc vào body của `GET`. Nội dung trong một yêu cầu `GET` không có ngữ nghĩa được xác định chung cho mọi hệ thống; các client và thành phần trung gian có thể không hỗ trợ theo cách ứng dụng mong đợi. Với truy vấn thông thường, dùng query; với điều kiện tìm kiếm phức tạp cần body, thiết kế một endpoint và method thích hợp rồi công bố rõ.

## 6. Từ dữ liệu HTTP đến dữ liệu nghiệp vụ

Một luồng xử lý dễ kiểm soát có thể được mô tả như sau:

```mermaid
flowchart TD
    R["Yêu cầu HTTP qua máy chủ và giới hạn nhận"] --> P["Router: path thành project_id"]
    R --> Q["Query parser: query thành notify"]
    R --> H["Header accessor: metadata và thông tin xác thực"]
    R --> B["Body parser: byte thành đối tượng JSON"]
    P --> V["Kiểm tra kiểu, miền giá trị và tính nhất quán"]
    Q --> V
    H --> V
    B --> V
    V --> A["Xác thực và kiểm tra quyền theo tài nguyên"]
    A --> D["Gọi nghiệp vụ bằng dữ liệu đã kiểm tra"]
    V --> E["Phản hồi lỗi an toàn khi đầu vào bị từ chối"]
    A --> E
```

Sơ đồ mô tả các trách nhiệm, không bắt buộc mọi framework chạy chúng theo một thứ tự cứng. Giới hạn kích thước cần áp dụng sớm; xác thực và kiểm tra quyền phải hoàn thành trước khi thao tác dữ liệu được bảo vệ. Cần tránh để một yêu cầu chưa được phép gây ra công việc tốn tài nguyên không cần thiết.

Với thao tác tạo công việc, hợp đồng đầu vào có thể được ghi rõ như sau:

| Trường | Nguồn duy nhất | Quy tắc |
|---|---|---|
| `project_id` | Path | Số nguyên dương, dự án tồn tại, người gọi có quyền tạo công việc |
| `notify` | Query | Tùy chọn, mặc định `false`, chỉ một giá trị `true` hoặc `false` |
| `Content-Type` | Header | `application/json` theo chính sách endpoint |
| `X-Request-ID` | Header | Tùy chọn; giới hạn độ dài và ký tự nếu nhận từ client |
| `title` | Body | Chuỗi không rỗng sau khi bỏ khoảng trắng, tối đa 200 ký tự |
| `priority` | Body | `low`, `normal` hoặc `high`; mặc định `normal` |

Hai hàm minh họa ở trên là các ví dụ độc lập: `parse_list_query` dùng cho thao tác liệt kê có `limit` và `tag`; `parse_create_body` dùng cho body của thao tác tạo. Không dùng nguyên hợp đồng query của thao tác liệt kê để xử lý `notify` của thao tác tạo.

Sau ranh giới này, hàm nghiệp vụ nên nhận giá trị đã có kiểu rõ ràng, chẳng hạn `project_id: int`, `notify: bool`, `title: str`. Không bắt lớp truy cập cơ sở dữ liệu tự đọc request HTTP hoặc tự suy đoán nguồn tham số. Giá trị hợp lệ vẫn phải được đưa vào truy vấn cơ sở dữ liệu bằng cơ chế tham số hóa, không ghép trực tiếp vào câu lệnh.

## 7. Lỗi đầu vào và vận hành an toàn

### 7.1. Phản hồi lỗi phải giúp client sửa đúng chỗ

Một lỗi có ích nên nêu được vị trí và trường bị sai, không trả lại toàn bộ dữ liệu nhạy cảm. Ví dụ cho API liệt kê:

```json
{
  "error": "invalid_parameter",
  "location": "query",
  "field": "limit",
  "message": "limit phải là số nguyên từ 1 đến 100"
}
```

`location` là quan trọng: một trường `id` nằm ở path không phải cùng đầu vào với một trường `id` trong body. Đừng gộp mọi nguồn vào cùng một dictionary rồi mất dấu nguồn gốc.

Những mã trạng thái thường liên quan:

| Mã | Trường hợp phù hợp |
|---|---|
| `400 Bad Request` | Đầu vào sai cú pháp hoặc không đáp ứng quy tắc đầu vào mà API đã chọn |
| `413 Content Too Large` | Body vượt giới hạn cho phép |
| `415 Unsupported Media Type` | Endpoint không hỗ trợ loại nội dung gửi lên |
| `422 Unprocessable Content` | Một lựa chọn cho nội dung hiểu được nhưng không xử lý được theo ràng buộc; một số framework dùng cho lỗi validation |
| `404 Not Found` | Không có route hoặc không tìm thấy tài nguyên theo chính sách API |

Không có quy tắc rằng mọi framework đều báo cùng một mã cho mọi lỗi. Ví dụ ID không phù hợp khai báo route có thể không khớp route, hoặc được router nhận rồi bị lớp validation từ chối. Hãy chọn hành vi có chủ đích, ghi vào hợp đồng và kiểm thử theo framework đang dùng.

Lỗi xác thực và quyền truy cập là nhóm khác với lỗi chuyển kiểu: thường dùng `401` khi thiếu hoặc không có thông tin xác thực hợp lệ, `403` khi bị từ chối quyền theo chính sách. Một số API dùng `404` để không tiết lộ sự tồn tại của tài nguyên. Đừng trả lỗi cơ sở dữ liệu hoặc traceback nội bộ để giải thích những trường hợp này.

### 7.2. Các giới hạn không thể chỉ đặt sau khi đọc xong

Hàm kiểm tra `len(body)` chỉ bảo vệ phần xử lý phía sau hàm. Nếu ứng dụng đã đọc một body rất lớn vào bộ nhớ trước đó, chi phí đọc và cấp phát đã xảy ra. Trong triển khai cần phối hợp:

- Giới hạn độ dài URL và kích thước header ở máy chủ hoặc proxy.
- Giới hạn số lượng tham số và độ dài giá trị ở lớp đầu vào.
- Giới hạn body trong khi nhận; với tệp lớn, dùng cơ chế đọc luồng hoặc lưu tạm có kiểm soát.
- Nếu hỗ trợ nội dung nén, kiểm soát cả kích thước sau giải nén.
- Dùng parser HTTP của máy chủ; không tự xử lý quan hệ giữa các header đóng khung thông điệp trong mã nghiệp vụ.

Không chỉ dựa vào một giá trị `Content-Length` do client khai báo để kết luận body thực tế an toàn. Hạ tầng HTTP chịu trách nhiệm phân tích thông điệp; ứng dụng vẫn cần chính sách giới hạn phù hợp với thao tác.

### 7.3. Nhật ký cần đủ dấu vết, không cần toàn bộ yêu cầu

Nhật ký thường chỉ cần method, mẫu route, mã trạng thái, thời gian xử lý, mã tương quan và các trường đã được phép ghi. Có thể dùng `/projects/{project_id}/tasks` làm nhãn metric thay vì tạo một nhãn khác nhau cho từng ID.

Không mặc định ghi đầy đủ URL, header xác thực, cookie hoặc body. Việc chuyển bí mật từ query sang header không giúp ích nếu hệ thống lại ghi toàn bộ header vào log. Thiết kế che thông tin và giới hạn quyền xem log cùng với hợp đồng API.

## 8. Sản phẩm mẫu: tạo công việc từ bốn nguồn dữ liệu

### 8.1. Bối cảnh, đầu vào và cách chạy

Nhóm phát triển cần tạo công việc trong dự án 42 cho người dùng `an`. Kho quyền minh họa chỉ cho `an` tạo công việc ở dự án này. Đầu vào là path segment `42`, query `notify=true`, header JSON và mã tương quan `demo-001`, body chứa tiêu đề “Rà soát bản phát hành” cùng mức ưu tiên `high`. Đầu ra thành công phải gồm công việc mới và trạng thái đã ghi ý định thông báo, không chỉ là kết quả giải mã body.

Đây là sản phẩm chạy tại ranh giới ứng dụng, **không phải HTTP server**: router cung cấp path segment, framework cung cấp riêng query chưa giải mã và danh sách header đã phân tích, còn tầng xác thực cung cấp `actor_id` đáng tin cậy. Body được truyền dưới dạng byte sau giới hạn nhận của máy chủ. Ví dụ không tự phân tích thông điệp HTTP, không triển khai đăng nhập và không gửi thông báo ra ngoài.

1. Lưu nguyên khối Python ở mục 5.3 thành `request_inputs.py`. Phần chạy thử ở đó đã được bảo vệ bằng `if __name__ == "__main__"`, nên import không in dữ liệu.
2. Lưu khối dưới đây thành `demo_create.py` trong cùng thư mục. Hai file hợp thành sản phẩm hoàn chỉnh, chỉ dùng thư viện chuẩn Python 3.10 trở lên.
3. Chạy `python demo_create.py`. Kho công việc và hàng đợi ý định thông báo chỉ tồn tại trong bộ nhớ của lần chạy đó.

```python
import json
import re
from urllib.parse import parse_qs

from request_inputs import RequestInputError, parse_create_body


PROJECT_MEMBERS = {42: {"an"}}
TASKS: list[dict] = []
PENDING_NOTIFICATIONS: list[dict] = []


def single_header(headers: list[tuple[str, str]], name: str) -> str | None:
    # Chỉ dùng chính sách một giá trị cho hai field của hợp đồng này.
    values = [value for key, value in headers if key.lower() == name.lower()]
    if len(values) > 1:
        raise RequestInputError(400, f"Header {name} chỉ được xuất hiện một lần")
    return values[0] if values else None


def parse_notify(query_string: str) -> bool:
    try:
        params = parse_qs(
            query_string,
            keep_blank_values=True,
            strict_parsing=True,
            encoding="utf-8",
            errors="strict",
            max_num_fields=4,
        )
    except ValueError as exc:
        raise RequestInputError(400, "Query không hợp lệ") from exc

    if set(params) - {"notify"}:
        raise RequestInputError(400, "Query có tham số không được hỗ trợ")
    values = params.get("notify", ["false"])
    if len(values) != 1 or values[0] not in {"true", "false"}:
        raise RequestInputError(400, "notify chỉ nhận một giá trị true hoặc false")
    return values[0] == "true"


def handle_create(
    project_segment: str,
    query_string: str,
    headers: list[tuple[str, str]],
    body: bytes,
    actor_id: str | None,
) -> tuple[int, dict]:
    try:
        if actor_id is None:
            raise RequestInputError(401, "Cần xác thực người gọi")
        # Giới hạn riêng của demo: ID dương, tối đa 9 chữ số ASCII.
        if re.fullmatch(r"[1-9][0-9]{0,8}", project_segment) is None:
            raise RequestInputError(400, "project_id không hợp lệ")
        project_id = int(project_segment)
        if project_id not in PROJECT_MEMBERS:
            raise RequestInputError(404, "Không tìm thấy dự án")
        if actor_id not in PROJECT_MEMBERS[project_id]:
            raise RequestInputError(403, "Không có quyền tạo công việc")

        notify = parse_notify(query_string)
        content_type = single_header(headers, "Content-Type")
        request_id = single_header(headers, "X-Request-ID")
        if request_id is not None and re.fullmatch(
            r"[A-Za-z0-9._-]{1,64}", request_id
        ) is None:
            raise RequestInputError(400, "X-Request-ID không hợp lệ")
        payload = parse_create_body(content_type, body)

        # Chỉ đến đây mới có thay đổi dữ liệu nghiệp vụ.
        task = {"id": len(TASKS) + 1, "project_id": project_id, **payload}
        TASKS.append(task)
        if notify:
            PENDING_NOTIFICATIONS.append({"task_id": task["id"]})
        return 201, {
            **task,
            "notification_queued": notify,
            "request_id": request_id,
        }
    except RequestInputError as exc:
        # Thông báo cố định, không phản chiếu body hay thông tin xác thực.
        return exc.status, {"error": str(exc)}


if __name__ == "__main__":
    headers = [
        ("content-type", "application/json"),
        ("X-Request-ID", "demo-001"),
    ]
    body = '{"title":"Rà soát bản phát hành","priority":"high"}'.encode("utf-8")
    for label, query in [
        ("Hợp lệ", "notify=true"),
        ("Tham số lặp", "notify=true&notify=false"),
    ]:
        status, result = handle_create("42", query, headers, body, "an")
        print(label, status, json.dumps(result, ensure_ascii=False))
    print("Số công việc:", len(TASKS))
    print("Số ý định thông báo:", len(PENDING_NOTIFICATIONS))
```

Kết quả dự kiến khi chạy mới:

```text
Hợp lệ 201 {"id": 1, "project_id": 42, "title": "Rà soát bản phát hành", "priority": "high", "notification_queued": true, "request_id": "demo-001"}
Tham số lặp 400 {"error": "notify chỉ nhận một giá trị true hoặc false"}
Số công việc: 1
Số ý định thông báo: 1
```

Adapter HTTP thật sẽ chuyển tuple thành phản hồi JSON với status tương ứng và `Content-Type: application/json`; `Accept` và chính sách thương lượng nội dung phải được xử lý ở lớp đó nếu API hỗ trợ. Kho quyền ở đây chỉ minh họa kiểm tra theo tài nguyên, không thay cho hệ thống xác thực. `notification_queued` nghĩa là đã ghi ý định vào danh sách minh họa, không phải email đã gửi thành công.

### 8.2. Phân tích thiết kế và nhánh ngoại lệ

- **Nguồn duy nhất cho định danh:** `project_id` chỉ được lấy từ path; parser body từ chối trường lạ nên JSON không thể ghi đè dự án. Quyền cũng được kiểm tra trên chính ID sẽ dùng để tạo công việc.
- **Không biến query thành boolean bằng tính đúng/sai của chuỗi:** `parse_notify` phân biệt thiếu tham số, chuỗi `false`, giá trị rỗng và tham số lặp. Nhờ vậy mặc định `false` không che lỗi gửi `notify=`.
- **Tận dụng parser đúng tầng:** header đã được framework phân tích, query được `parse_qs` xử lý, body dùng hàm ở mục 5.3. `single_header` chỉ từ chối lặp cho hai field đơn trị của demo, không áp đặt quy tắc đó lên mọi header HTTP.
- **Tách kiểm tra khỏi thay đổi dữ liệu:** mọi lỗi đầu vào và quyền dự kiến đều được phát hiện trước `TASKS.append`. Ở hệ thống có cơ sở dữ liệu và hàng đợi thật, cần transaction hoặc mẫu outbox để tránh tạo công việc thành công nhưng mất ý định thông báo; danh sách trong bộ nhớ không phải triển khai chịu tải hay lưu trữ bền vững.

Nhánh biên trong lần chạy thứ hai có hai giá trị `notify`; ứng dụng trả `400`, không tự chọn giá trị đầu hay cuối, và số công việc vẫn là 1. Nếu query rỗng thì tạo công việc với `notify=False`; nếu media type là `text/plain` thì trả `415`; nếu body đúng JSON nhưng có `project_id` thì trả `400` do trường không được hỗ trợ. Hai nhánh lỗi sau cùng không thêm công việc hoặc ý định thông báo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gộp mọi nguồn vào một `dict`, để body ghi đè ID trong path | Mất nguồn gốc dữ liệu; có thể kiểm tra quyền trên dự án khác với dự án được ghi | Giữ riêng path, query, header, body; chỉ nhận `project_id` từ path và từ chối trường đó trong schema body |
| Dùng `bool("false")` để đọc tùy chọn | Chuỗi không rỗng thành `True`, dẫn đến bật thông báo ngoài ý muốn | Chỉ nhận tập `{"true", "false"}` rồi so sánh `value == "true"`; từ chối rỗng và giá trị lạ |
| Lấy một giá trị `limit` rồi bỏ qua lần xuất hiện khác | Các tầng có thể chọn giá trị khác nhau; lỗi client bị che khuất | Lấy danh sách giá trị; bắt buộc đúng một phần tử cho `limit`, còn `tag` được lặp theo hợp đồng |
| Dùng `Accept` để chọn decoder cho body | `Accept` nói về phản hồi; body có thể bị giải mã bằng parser sai | Dựa vào `Content-Type`; trả `415` nếu không hỗ trợ thay vì đoán từ nội dung |
| Coi `{}` hoặc `null` là yêu cầu tạo hợp lệ vì JSON decoder không lỗi | Cú pháp JSON không bảo đảm đúng kiểu hoặc có trường bắt buộc | Kiểm tra đối tượng, trường cho phép và `title`; trả lỗi đầu vào trước khi gọi nghiệp vụ |
| Tính `Content-Length` bằng `len(text)` hoặc chỉ giới hạn sau khi đọc hết | UTF-8 có ký tự nhiều byte; kiểm tra muộn không ngăn chi phí đọc vào bộ nhớ | Để HTTP client đóng khung body; giới hạn khi nhận ở server/proxy và kiểm tra byte tại ranh giới ứng dụng |
| Ghi toàn bộ URL, header và body để dễ gỡ lỗi | Token, cookie và nội dung riêng tư có thể vào log | Dùng danh sách trường được phép ghi, che thông tin xác thực, chỉ ghi mẫu route và mã tương quan đã kiểm tra |

## Bài thực hành

Các bài độc lập; bài dùng kho dữ liệu mẫu bắt đầu từ `TASKS` và `PENDING_NOTIFICATIONS` rỗng. Không cần dựng máy chủ hay gọi dịch vụ ngoài.

1. **Phân loại hợp đồng.** Với yêu cầu `POST /projects/42/tasks?notify=true`, hai header `Content-Type: application/json`, `Accept: application/json`, và body `{"title":"Chốt bản phát hành","priority":"high"}`, lập bảng nguồn và giá trị cho `project_id`, `notify`, `title`, media type của body. Ghi thêm chính sách khi body chứa `"project_id":99`; đầu ra là bảng bốn dòng và một quy tắc chống xung đột.
2. **Phân tích query.** Dùng hợp đồng `parse_list_query` để tính kết quả của từng đầu vào độc lập: `limit=20&limit=50`, `tag=`, `tag=python&tag=web`. Đầu ra phải nêu tuple hoặc lỗi cùng quy tắc bị vi phạm, không chỉ ghi “hợp lệ/không hợp lệ”.
3. **Chọn parser.** Cho cùng body UTF-8 `{"title":"X"}`, lần lượt truyền `content_type=None`, `content_type="text/plain"`, `content_type="application/json"` vào `parse_create_body`. Giả sử client đều gửi `Accept: application/json`. Lập bảng kết quả hoặc mã lỗi và giải thích vì sao `Accept` không thay đổi kết quả.
4. **Phân biệt rỗng và thiếu trường.** Với `content_type="application/json"`, xét riêng `b""`, `b"null"`, `b"{}"`, `b'{"title":"X"}'`. Đầu ra là bảng bốn dòng ghi bước từ chối hoặc đối tượng trả về, kèm mã lỗi nếu có.
5. **Kiểm thử ngoại lệ.** Viết kiểm thử `unittest` cho bốn body: `b'{"title":"   "}'`, `b'{"title":"X","priority":"urgent"}'`, `b" " * (16 * 1024 + 1)`, `b'{"title":"A","title":"B"}'`. Cả bốn dùng `application/json`; mỗi ca phải xác nhận `RequestInputError` và đúng thuộc tính `status`, không chỉ bắt ngoại lệ bất kỳ.
6. **Rà soát tổng hợp và quyền.** Mỗi ca gọi `handle_create` với path `"42"`, query rỗng và header JSON. Ca A dùng người gọi `"an"`, body `b'{"title":"X","project_id":99}'`; ca B dùng `"binh"`, body `b'{"title":"X"}'`; ca C dùng `"an"`, body `b'{"title":"X"}'`. Mỗi ca bắt đầu với hai kho rỗng. Nêu status, số công việc, số ý định thông báo và giá trị mặc định nếu tạo thành công. Giải thích lỗi gì có thể xảy ra nếu thay thiết kế này bằng cách gộp body ghi đè path.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Bảng nguồn:

   | Trường | Nguồn | Giá trị |
   |---|---|---|
   | `project_id` | Path | `42`, chuyển thành số nguyên sau kiểm tra |
   | `notify` | Query | `true`, chuyển thành `True` theo hợp đồng |
   | `title` | Body JSON | `Chốt bản phát hành` |
   | Media type của body | Header `Content-Type` | `application/json` |

   Hợp đồng demo không nhận `project_id` trong body, nên body có trường này bị từ chối. Nếu API khác cần cả hai vị trí, phải kiểm tra khớp, không âm thầm ghi đè; như vậy chỉ một dự án quyết định cả kiểm tra quyền lẫn thao tác ghi.

2. `limit=20&limit=50` gây `ValueError` vì trường đơn trị bị lặp; `tag=` gây `ValueError` vì độ dài nhãn sau trim bằng 0. `tag=python&tag=web` trả `(20, ['python', 'web'])` vì hai nhãn hợp lệ và `limit` dùng mặc định 20.

3. `None` và `text/plain` đều gây `RequestInputError` mang status `415`, do không đáp ứng media type mà endpoint công bố. `application/json` trả `{'title': 'X', 'priority': 'normal'}`; `priority` được bổ sung theo mặc định. `Accept` chỉ mô tả phản hồi mong muốn, không khai báo kiểu của body gửi lên.

4. `b""` bị từ chối ở bước JSON decoder; `b"null"` giải mã thành `None` rồi bị từ chối vì không phải đối tượng; `b"{}"` là đối tượng nhưng thiếu `title`. Cả ba lỗi mang status `400`. `b'{"title":"X"}'` trả `{'title': 'X', 'priority': 'normal'}` vì có trường bắt buộc và nhận giá trị mặc định cho trường tùy chọn.

5. Lưu kiểm thử sau thành `test_request_inputs.py` cạnh file parser, chạy bằng `python -m unittest test_request_inputs`. Các ca xác nhận status vì loại lỗi quyết định cách client sửa yêu cầu.

   ```python
   import unittest

   from request_inputs import RequestInputError, parse_create_body


   class CreateBodyTests(unittest.TestCase):
       def test_rejected_bodies(self):
           cases = [
               (b'{"title":"   "}', 400),
               (b'{"title":"X","priority":"urgent"}', 400),
               (b" " * (16 * 1024 + 1), 413),
               (b'{"title":"A","title":"B"}', 400),
           ]
           for body, status in cases:
               with self.subTest(expected_status=status, body_size=len(body)):
                   with self.assertRaises(RequestInputError) as caught:
                       parse_create_body("application/json", body)
                   self.assertEqual(caught.exception.status, status)


   if __name__ == "__main__":
       unittest.main()
   ```

   Tiêu đề trắng và mức ưu tiên lạ sai ở bước kiểm tra trường; body quá lớn bị chặn trước giải mã với `413`; khóa lặp bị decoder hook từ chối với `400`. Kiểm thử này không chứng minh giới hạn nhận của HTTP server đã được cấu hình; cần kiểm thử tích hợp riêng ở tầng đó.

6. Kết quả khi mỗi ca bắt đầu với kho rỗng:

   | Ca | Status | Số công việc | Số ý định thông báo | Lý do / mặc định |
   |---|---|---|---|---|
   | A | `400` | 0 | 0 | Body có trường lạ `project_id` |
   | B | `403` | 0 | 0 | `binh` không có quyền trên dự án 42; kiểm tra quyền trước thao tác ghi |
   | C | `201` | 1 | 0 | `priority='normal'`, `notify=False`, `request_id=None` |

   Nếu path chọn dự án 42 nhưng body ghi đè thành 99, chương trình có thể kiểm tra quyền trên một dự án rồi ghi vào dự án khác. Tách nguồn và kiểm tra trên cùng ID dùng cho nghiệp vụ loại bỏ sự nhập nhằng này.

</details>

## Câu hỏi tự kiểm tra

1. Tên header không phân biệt hoa thường có đồng nghĩa giá trị mọi header cũng như vậy không?
2. Trong query kiểu form, `+` và `%2B` được đọc khác nhau thế nào? Có áp dụng quy tắc này cho mọi path không?
3. Máy chủ nhận fragment trong URL như `#examples` không? Nếu dấu `#` là dữ liệu tìm kiếm thì phải làm gì?
4. Vì sao độ dài 200 ký tự của `title` không thay thế được giới hạn body theo byte?
5. Path parameter đã chuyển thành `int` có chứng minh người gọi được truy cập dự án không?
6. Khác biệt giữa lỗi `415` và lỗi `400` do body JSON trong chính sách của bài là gì?
7. Vì sao một API công khai không nên phụ thuộc vào body của yêu cầu `GET`, dù method khác vẫn có thể kết hợp query và body?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không. Quy tắc không phân biệt hoa thường áp dụng cho tên field; giá trị phải theo định nghĩa của từng field. Ví dụ mã tương quan tự đặt có thể phân biệt hoa thường, nên không tùy tiện chuyển mọi giá trị thành chữ thường.
2. Với parser query kiểu form, `+` thành dấu cách còn `%2B` thành dấu cộng thật. Path có quy tắc riêng, nên đổi `+` thành khoảng trắng một cách đồng loạt có thể làm sai ID.
3. Fragment không được gửi trong request target HTTP. Muốn đưa dấu `#` vào giá trị query thì dùng encoder để nó thành `%23`, nhờ đó client không hiểu nhầm phần sau là fragment.
4. Ký tự UTF-8 có thể chiếm nhiều byte; ngoài `title`, body còn có cấu trúc và trường khác. Giới hạn trường phục vụ nghiệp vụ còn giới hạn byte bảo vệ tài nguyên đọc và giải mã, nên cần cả hai.
5. Không. Đúng kiểu chỉ xác nhận một phần tính hợp lệ đầu vào; vẫn phải kiểm tra dự án tồn tại và người gọi có quyền với dự án đó trước khi thao tác dữ liệu.
6. `415` là media type thiếu hoặc không được endpoint hỗ trợ theo chính sách đã chọn. `400` trong bài là loại nội dung đã được chọn nhưng JSON sai cú pháp, sai cấu trúc hoặc sai quy tắc trường; thông tin này giúp client biết sửa header hay sửa nội dung.
7. Body của `GET` không có ngữ nghĩa dùng chung bảo đảm tương tác qua client và trung gian. Dùng query cho truy vấn thông thường, hoặc thiết kế method/endpoint thích hợp cho điều kiện phức tạp có body; nguồn dữ liệu không bị quyết định chỉ bởi tên method.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng chỉ rõ mỗi trường đến từ path, query, header hay body; không có ghi đè nguồn ngầm định.
- [ ] Path ID có kiểm tra cú pháp, miền giá trị, tồn tại và quyền trên đúng tài nguyên sẽ thao tác.
- [ ] Query đơn trị bị từ chối khi lặp; query danh sách giữ đủ giá trị và có giới hạn số phần tử.
- [ ] Trường hợp query vắng mặt, rỗng và boolean `false` có kết quả phân biệt, được kiểm thử.
- [ ] Header được truy cập không phân biệt hoa thường theo tên; quy tắc lặp theo từng field đã được công bố.
- [ ] Decoder body được chọn theo `Content-Type`, không theo `Accept` hay suy đoán nội dung.
- [ ] Kiểm thử body rỗng, `null`, `{}`, JSON sai cú pháp, khóa lặp và trường lạ đều có kết quả dự kiến.
- [ ] Giới hạn URL/header/body được áp dụng ở tầng nhận; giới hạn số trường, độ dài và byte được kiểm tra ở lớp thích hợp.
- [ ] Mọi lỗi đầu vào hoặc quyền dự kiến dừng trước thao tác ghi; status và thông báo lỗi không lộ dữ liệu nhạy cảm.
- [ ] Log chỉ chứa các trường được phép ghi; token, cookie và body riêng tư được loại hoặc che.
- [ ] Đầu ra hợp lệ và nhánh bị từ chối được kiểm thử ở parser, adapter và khi tích hợp với HTTP server thật.

## Tổng kết

Điểm cốt lõi là giữ rõ ranh giới: **path chọn tài nguyên, query điều chỉnh yêu cầu, header mô tả giao tiếp, body mang nội dung**. Framework giúp lấy dữ liệu ra; hợp đồng và các bước kiểm tra mới quyết định dữ liệu đó có được phép đi tiếp vào ứng dụng hay không.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra cứu ngữ nghĩa method, HTTP field, thương lượng nội dung và các status như `400`, `413`, `415`.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): Tra cứu cấu trúc path, query, fragment và percent-encoding; phân biệt cú pháp URI với quy ước phân tích query kiểu form.
- [Python — urllib.parse](https://docs.python.org/3/library/urllib.parse.html): Tra cứu `parse_qs`, `keep_blank_values`, `max_num_fields` và `urlencode` với `doseq` khi xử lý tham số lặp.
- [Python — json](https://docs.python.org/3/library/json.html): Tra cứu `loads`, `dumps`, `object_pairs_hook`, `parse_constant` và các điểm cần giới hạn khi xử lý dữ liệu bên ngoài.
- [RFC 8259 — The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): Tra cứu các kiểu JSON, mã hóa UTF-8 và vấn đề tương tác khi đối tượng có tên thành viên lặp.
