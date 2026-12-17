# JSON, form, multipart và tải lên tệp

> **Trọng tâm bài học:** Chọn bộ phân tích theo hợp đồng Content-Type, giữ đúng giá trị lặp và chuẩn hóa JSON/form về một schema chung trước khi chạy nghiệp vụ. **Nguyên tắc cốt lõi:** Tệp tải lên cùng metadata của nó là dữ liệu chưa được xác minh; chỉ công bố kết quả sau khi kiểm tra quyền, dung lượng thực, nội dung và trạng thái lưu trữ.

## Mục tiêu học tập

- Phân biệt JSON, form mã hóa URL và multipart để chọn định dạng cho từng endpoint.
- Chuyển đổi trường form sang kiểu Python rõ ràng, giữ danh sách giá trị lặp và từ chối trường đơn bị lặp.
- Áp dụng cùng một bộ kiểm tra schema cho metadata từ JSON và form.
- Thiết kế đường nhận tệp có giới hạn trước khi đọc body, lưu tạm riêng tư và dọn dữ liệu thất bại.
- Kiểm chứng kết quả chuẩn hóa, giới hạn byte và trạng thái tệp bằng fixture văn bản nhỏ, vô hại.
- Chọn mã lỗi và hành động bù phù hợp khi dữ liệu không hợp lệ hoặc một bước lưu trữ thất bại.

Một ứng dụng Python có thể nhận cùng dữ liệu nghiệp vụ từ nhiều nơi: ứng dụng di động gửi JSON, biểu mẫu HTML gửi các cặp tên–giá trị, còn màn hình đính kèm tài liệu gửi cả trường văn bản lẫn tệp. Chọn đúng cách biểu diễn giúp máy khách và máy chủ hiểu nhau; kiểm tra dữ liệu sau khi giải mã mới quyết định yêu cầu có hợp lệ hay không.

Bài này tập trung vào phần thân yêu cầu HTTP và ranh giới tiếp nhận dữ liệu của ứng dụng. Các ví dụ dùng một dịch vụ quản lý tài liệu: tạo thông tin tài liệu, sau đó đính kèm một tệp văn bản nhỏ. Không cần cơ sở dữ liệu hay máy chủ cụ thể để hiểu và thử riêng các hàm Python trong bài.

## 1. Phân biệt định dạng truyền và dữ liệu nghiệp vụ

Khi nhận một yêu cầu, ứng dụng phải trả lời hai câu hỏi khác nhau:

1. **Giải mã bằng cách nào?** Dựa vào `Content-Type` và quy ước của endpoint.
2. **Dữ liệu có được chấp nhận không?** Dựa vào schema, quyền truy cập và quy tắc nghiệp vụ.

`Content-Type` đúng không có nghĩa dữ liệu đúng. Một phần thân là JSON hợp lệ vẫn có thể thiếu `title`, chứa `copies` ngoài phạm vi hoặc yêu cầu sửa tài liệu mà người gọi không được phép sửa.

| Cách biểu diễn | Content-Type thường dùng | Hình dạng sau khi phân tích | Thích hợp cho |
|---|---|---|---|
| JSON | `application/json` | Object, array, string, number, boolean hoặc null | API có cấu trúc, dữ liệu lồng nhau |
| Biểu mẫu mã hóa URL | `application/x-www-form-urlencoded` | Các tên trường và danh sách giá trị văn bản | Biểu mẫu HTML chỉ có dữ liệu nhỏ |
| Biểu mẫu nhiều phần | `multipart/form-data; boundary=example-boundary` | Các phần văn bản và phần tệp | Tải lên tệp cùng thông tin bổ sung |
| Nội dung nhị phân trực tiếp | Kiểu cụ thể hoặc `application/octet-stream` | Luồng byte | Endpoint được thiết kế riêng để nhận một nội dung nhị phân |

`Content-Type` mô tả nội dung đang gửi. `Accept` mô tả loại phản hồi mà máy khách muốn nhận. Chẳng hạn, biểu mẫu có thể gửi `application/x-www-form-urlencoded` nhưng API vẫn trả `application/json`.

`Content-Length`, khi có, mô tả số byte của nội dung theo quy tắc truyền HTTP, không phải số ký tự Unicode. Máy chủ HTTP và framework xử lý việc phân khung thông điệp. Ứng dụng không nên tự tách thông điệp HTTP trên socket, cũng không được coi giá trị độ dài do máy khách khai báo là biện pháp giới hạn tải lên duy nhất.

### Một hợp đồng ví dụ

Endpoint `POST /documents` nhận metadata dưới dạng JSON hoặc form. Cả hai đều được chuẩn hóa về cùng mô hình:

| Trường | Kiểu nội bộ | Quy tắc |
|---|---|---|
| `title` | `str` | Bắt buộc; bỏ khoảng trắng hai đầu; dài 1–120 ký tự |
| `copies` | `int` | Tùy chọn, mặc định 1; từ 1 đến 20 |
| `notify` | `bool` | Tùy chọn, mặc định `False` |
| `tags` | `list[str]` | Tùy chọn, mặc định rỗng; tối đa 5 phần tử; mỗi phần tử dài 1–24 ký tự sau khi bỏ khoảng trắng hai đầu |

Hợp đồng này từ chối trường ngoài danh sách. Đây là lựa chọn của API ví dụ, không phải quy tắc bắt buộc cho mọi API. Quy tắc độ dài ở đây đếm bằng `len()` của chuỗi Python, không phải số byte hay số ký tự hiển thị mà người dùng cảm nhận.

## 2. JSON: giữ được cấu trúc và kiểu dữ liệu

Một yêu cầu tạo tài liệu có thể có hình dạng:

```http
POST /documents HTTP/1.1
Host: localhost:8000
Content-Type: application/json
Accept: application/json

{"title":"Ghi chú học Python","copies":2,"notify":false,"tags":["python","web"]}
```

Đoạn trên minh họa nội dung thông điệp, lược bỏ các chi tiết phân khung mà công cụ HTTP sẽ tự tạo.

Các ánh xạ thông dụng khi dùng thư viện `json` của Python:

| JSON | Python |
|---|---|
| object | `dict` |
| array | `list` |
| string | `str` |
| số nguyên | `int` |
| số có phần thập phân hoặc số mũ | Thường là `float` theo bộ giải mã mặc định |
| `true`, `false` | `True`, `False` |
| `null` | `None` |

JSON ở cấp cao nhất không nhất thiết phải là object. `[]` và `null` là JSON hợp lệ, nhưng endpoint trong bài chỉ chấp nhận object. Đó là khác biệt giữa **hợp lệ về cú pháp JSON** và **đúng schema của endpoint**.

### Những chi tiết dễ gây nhầm

- JSON dùng dấu nháy kép cho tên thuộc tính và chuỗi; không dùng cú pháp dictionary Python thay cho JSON.
- `true`, `false`, `null` không viết thành `True`, `False`, `None` trên đường truyền.
- `"2"` là chuỗi, không phải số nguyên `2`. API nên công bố rõ có ép kiểu hay không. Ví dụ trong bài không ép kiểu JSON một cách ngầm định.
- Chuỗi rỗng, `null` và trường không xuất hiện có thể mang ba ý nghĩa khác nhau. Với API cập nhật, không nên tự coi cả ba là “không thay đổi”.
- JSON không có kiểu ngày giờ, số thập phân tài chính chính xác hoặc dữ liệu nhị phân riêng. Các trường đó cần quy ước bổ sung. Chẳng hạn, tiền có thể dùng số nguyên theo đơn vị nhỏ nhất hoặc chuỗi thập phân rồi kiểm tra bằng `Decimal`.
- Dữ liệu JSON trao đổi giữa các hệ thống nên được mã hóa UTF-8. Khai báo header không thay thế việc thực sự mã hóa byte đúng.

Không nhét tệp lớn vào một chuỗi JSON chỉ vì có thể mã hóa Base64. Base64 thường cần khoảng 4 ký tự cho mỗi 3 byte đầu vào, chưa kể cấu trúc JSON; đồng thời dễ tạo thêm các bản sao lớn trong bộ nhớ. Multipart hoặc luồng nhị phân thường phù hợp hơn cho tệp.

### Giải mã khác với thực thi

Dùng bộ phân tích JSON để chuyển dữ liệu sang giá trị Python. Không dùng `eval()` để đọc JSON hay nội dung form. Nội dung người dùng gửi là dữ liệu, không phải mã Python, biểu thức hay cấu hình đáng tin cậy.

Ngoài ra, thư viện `json` mặc định có một số hành vi rộng hơn hợp đồng thường mong muốn: có thể nhận các hằng số số học ngoài JSON chuẩn, và khi gặp tên thuộc tính lặp thì giữ giá trị sau. Nếu API muốn nghiêm ngặt, hãy quy định và triển khai chính sách đó rõ ràng.

## 3. Form mã hóa URL: mọi giá trị bắt đầu là văn bản

Một biểu mẫu HTML thông thường:

```html
<form method="post" action="/documents" accept-charset="UTF-8">
  <label>Tiêu đề <input name="title" required maxlength="120"></label>
  <label>Số bản <input name="copies" type="number" min="1" max="20" value="1"></label>
  <label><input name="notify" type="checkbox" value="on"> Gửi thông báo</label>
  <input name="tags" value="python">
  <input name="tags" value="web">
  <button type="submit">Tạo tài liệu</button>
</form>
```

Khi gửi bằng `POST` với kiểu mã hóa mặc định, phần thân có thể là:

```text
title=Ghi+ch%C3%BA&copies=2&notify=on&tags=python&tags=web
```

Trong định dạng này, ký tự cần thiết được percent-encode, còn dấu `+` được dùng để biểu diễn dấu cách. Muốn truyền dấu cộng thật phải mã hóa nó, thường thành `%2B`. Không tự tách bằng `split("&")` rồi `split("=")`: thư viện phân tích xử lý các quy tắc mã hóa và trường lặp đáng tin cậy hơn.

Các hệ quả quan trọng:

- `copies=2` được phân tích thành chuỗi `"2"`, rồi lớp chuyển đổi của ứng dụng mới tạo `int`.
- Nhiều trường cùng tên là hợp lệ. `tags=python&tags=web` phải giữ được hai giá trị.
- Checkbox không được chọn thường không có mặt trong dữ liệu gửi. Không nên giả định trình duyệt sẽ gửi chuỗi `"false"`.
- Trường `disabled` không được gửi; `readonly` và `disabled` không có cùng hành vi.
- `required`, `min`, `max` và `maxlength` giúp giao diện phản hồi sớm nhưng không thay thế kiểm tra trên máy chủ.

Nếu biểu mẫu dùng `GET`, các trường được đưa vào query string của URL thay vì phần thân POST. Query string và body là hai nguồn dữ liệu riêng. Tránh tự hợp nhất chúng theo cách làm một giá trị âm thầm ghi đè giá trị kia.

Đừng chuyển một cấu trúc nhiều giá trị thành dictionary một giá trị quá sớm. Với trường chỉ được phép có một giá trị, hãy phát hiện việc lặp và trả lỗi thay vì tùy tiện lấy giá trị đầu hoặc cuối.

## 4. Multipart: nhiều phần trong cùng một phần thân

Khi biểu mẫu có tệp, dùng `enctype="multipart/form-data"`:

```html
<form method="post"
      action="/documents/d-001/attachment"
      enctype="multipart/form-data"
      accept-charset="UTF-8">
  <label>Mô tả <input name="description" maxlength="200"></label>
  <label>Tệp văn bản <input type="file" name="attachment" accept=".txt,text/plain" required></label>
  <button type="submit">Đính kèm</button>
</form>
```

`d-001` chỉ là mã minh họa; ứng dụng thật phải kiểm tra tài liệu tồn tại và người gọi có quyền đính kèm.

Phần thân multipart chứa nhiều phần, được ngăn cách bởi một chuỗi boundary. Mỗi phần có header riêng. Cấu trúc rút gọn:

```http
Content-Type: multipart/form-data; boundary=example-boundary

--example-boundary
Content-Disposition: form-data; name="description"

Ghi chú cho buổi học
--example-boundary
Content-Disposition: form-data; name="attachment"; filename="ghi-chu.txt"
Content-Type: text/plain

Xin chao Python!
--example-boundary--
```

Boundary trong header phải khớp với các dấu phân cách trong body. Thông điệp thực tế còn tuân theo quy tắc xuống dòng và đóng phần của MIME; ví dụ trên chỉ giúp đọc cấu trúc, không phải hướng dẫn tự xây bộ phân tích multipart.

Trong ứng dụng Python, nên dùng bộ phân tích multipart do framework hoặc thư viện chuyên dụng còn được duy trì cung cấp. Bộ phân tích đó phân biệt trường văn bản, tệp và các phần lặp; có thể ghi đệm tệp ra đĩa thay vì giữ toàn bộ trong RAM. Cần đọc cấu hình của stack đang dùng, vì cơ chế ghi đệm không đồng nghĩa đã có giới hạn dung lượng phù hợp.

### Trường JSON bên trong multipart không tự trở thành object

Một API có thể quy định một phần tên `metadata` chứa JSON, bên cạnh một phần tên `attachment` chứa tệp. Khi đó cần công bố rõ kiểu nội dung của từng phần, cách giải mã và schema của `metadata`. Không nên cho rằng một chuỗi có hình dạng JSON trong form sẽ tự được mọi framework chuyển thành object.

Tương tự, tên trường `tags[]` chỉ là một quy ước của một số hệ sinh thái. Không có quy tắc HTTP chung rằng dấu `[]` trong tên trường luôn được hiểu thành array.

## 5. Trình duyệt và công cụ HTTP nên tự tạo boundary

Với JavaScript trên trình duyệt:

```javascript
const data = new FormData();
data.append("description", "Ghi chú cho buổi học");
data.append("attachment", fileInput.files[0]);

const response = await fetch("/documents/d-001/attachment", {
  method: "POST",
  body: data,
});

if (!response.ok) {
  throw new Error(`Yêu cầu không thành công: ${response.status}`);
}
const result = await response.json();
```

Trong ví dụ này, `fileInput` là phần tử `<input type="file">` đã được lấy từ DOM và có tệp được chọn. **Không tự đặt `Content-Type: multipart/form-data`** khi gửi `FormData`. Trình duyệt cần tự thêm tham số boundary phù hợp với body nó tạo. Tự đặt header thiếu boundary là một nguyên nhân phổ biến khiến máy chủ không đọc được tệp.

Ngược lại, với JSON, cần tự tuần tự hóa dữ liệu và khai báo kiểu nội dung tương ứng:

```javascript
const response = await fetch("/documents", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ title: "Ghi chú", copies: 2, notify: false, tags: [] }),
});
```

Hai đoạn mã chỉ minh họa định dạng gửi. Ứng dụng dùng cookie đăng nhập còn phải áp dụng cơ chế chống CSRF phù hợp. CORS không thay thế kiểm tra quyền và không tự giải quyết CSRF.

## 6. Chuẩn hóa về một schema Python chung

Không để mỗi định dạng tự triển khai một bộ quy tắc nghiệp vụ khác nhau. Một thiết kế dễ kiểm thử là:

```mermaid
flowchart TD
    A["Yêu cầu HTTP"] --> B["Kiểm tra quyền và hạn mức"]
    B --> C{"Media type được hỗ trợ?"}
    C -->|JSON| D["Đọc có giới hạn và giải mã JSON"]
    C -->|Form| E["Đọc có giới hạn, giữ giá trị lặp và chuyển kiểu"]
    C -->|Không| F["Trả 415"]
    D --> G["Kiểm tra schema chung"]
    E --> G
    G -->|Hợp lệ| H["Thực hiện nghiệp vụ và lưu dữ liệu"]
    G -->|Không hợp lệ| I["Trả lỗi có cấu trúc"]
    H --> J["Trả 201 cùng mô tả tài nguyên"]
```

Ví dụ dưới đây dùng thư viện chuẩn Python để làm rõ logic. Nó không phải máy chủ HTTP hoàn chỉnh. Trong framework thực tế, adapter có thể nhận object JSON hoặc cấu trúc form đã được phân tích; giữ nguyên nguyên tắc chuẩn hóa và kiểm tra chung.

### Lớp lỗi và bộ kiểm tra schema

```python
class InputError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


ALLOWED_FIELDS = {"title", "copies", "notify", "tags"}
MAX_METADATA_BYTES = 16 * 1024


def validate_metadata(data: object) -> dict:
    if type(data) is not dict:
        raise InputError(422, "Nội dung phải là một object")
    if set(data) - ALLOWED_FIELDS:
        raise InputError(422, "Có trường không được hỗ trợ")

    title = data.get("title")
    if type(title) is not str or not 1 <= len(title.strip()) <= 120:
        raise InputError(422, "title phải dài 1–120 ký tự")

    copies = data.get("copies", 1)
    if type(copies) is not int or not 1 <= copies <= 20:
        raise InputError(422, "copies phải là số nguyên từ 1 đến 20")

    notify = data.get("notify", False)
    if type(notify) is not bool:
        raise InputError(422, "notify phải là boolean")

    tags = data.get("tags", [])
    if type(tags) is not list or len(tags) > 5:
        raise InputError(422, "tags phải là danh sách tối đa 5 phần tử")
    if any(type(tag) is not str or not 1 <= len(tag.strip()) <= 24
           for tag in tags):
        raise InputError(422, "Mỗi tag phải dài 1–24 ký tự")

    return {
        "title": title.strip(),
        "copies": copies,
        "notify": notify,
        "tags": [tag.strip() for tag in tags],
    }


def check_metadata_size(raw: bytes) -> None:
    if len(raw) > MAX_METADATA_BYTES:
        raise InputError(413, "Metadata vượt giới hạn 16 KiB")
```

Ở đây dùng `type(copies) is int` có chủ ý. Trong Python, `bool` là lớp con của `int`; chỉ kiểm tra `isinstance(True, int)` sẽ cho kết quả đúng, trong khi hợp đồng không chấp nhận boolean làm số bản.

Kiểm tra `len(raw)` có ích cho hàm thuần nhận bytes, nhưng **không ngăn được việc một adapter đọc toàn bộ body quá lớn vào bộ nhớ trước đó**. Tầng máy chủ/framework phải chặn hoặc đọc có giới hạn trước khi gọi hàm này.

### Nhánh JSON nghiêm ngặt

```python
import json


def reject_non_json_number(value: str):
    raise InputError(400, "Không chấp nhận hằng số số học ngoài JSON chuẩn")


def unique_object(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError(400, "Tên thuộc tính JSON bị lặp")
        result[key] = value
    return result


def decode_json_metadata(raw: bytes) -> dict:
    check_metadata_size(raw)
    try:
        text = raw.decode("utf-8")
        data = json.loads(
            text,
            parse_constant=reject_non_json_number,
            object_pairs_hook=unique_object,
        )
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise InputError(400, "JSON không hợp lệ hoặc quá phức tạp") from exc
    return validate_metadata(data)
```

Chính sách của ví dụ là nhận UTF-8 không BOM, từ chối tên thuộc tính trùng và không nhận các hằng số ngoài JSON chuẩn. Hàm không tự chuyển `"2"` thành `2`. `ValueError` bao gồm `JSONDecodeError` và lỗi giới hạn chuyển đổi số nguyên mà bộ giải mã có thể phát sinh trên các bản Python áp dụng giới hạn đó; `InputError` do chính sách riêng vẫn đi ra ngoài để giữ đúng mã lỗi. Giới hạn độ sâu, chi phí phân tích và thời gian xử lý vẫn cần được xem xét theo khả năng của parser và môi trường triển khai; giới hạn byte không thay thế mọi giới hạn tài nguyên.

### Nhánh form: giữ giá trị lặp rồi chuyển kiểu rõ ràng

```python
import re
from urllib.parse import parse_qs


def decode_form_metadata(raw: bytes) -> dict:
    check_metadata_size(raw)
    try:
        # Hợp đồng này nhận form UTF-8 được percent-encode thành byte ASCII.
        fields = parse_qs(
            raw.decode("ascii"),
            keep_blank_values=True,
            encoding="utf-8",
            errors="strict",
            max_num_fields=30,
        )
    except (UnicodeDecodeError, ValueError) as exc:
        raise InputError(400, "Không phân tích được form") from exc

    if set(fields) - ALLOWED_FIELDS:
        raise InputError(422, "Có trường không được hỗ trợ")

    def single(name: str, default: str) -> str:
        values = fields.get(name, [default])
        if len(values) != 1:
            raise InputError(422, f"{name} chỉ được xuất hiện một lần")
        return values[0]

    copies_text = single("copies", "1")
    if re.fullmatch(r"[0-9]{1,2}", copies_text) is None:
        raise InputError(422, "copies phải là số nguyên từ 1 đến 20")

    notify_text = single("notify", "off")
    if notify_text not in {"on", "off"}:
        raise InputError(422, "notify chỉ nhận on hoặc off")

    return validate_metadata({
        "title": single("title", ""),
        "copies": int(copies_text),
        "notify": notify_text == "on",
        "tags": fields.get("tags", []),
    })
```

`parse_qs()` trả một danh sách cho mỗi tên trường. `keep_blank_values=True` giữ được sự hiện diện của trường rỗng, thay vì làm mất thông tin ngay khi phân tích. Giới hạn 30 là giới hạn số cặp trường của ví dụ, không phải số tên trường duy nhất.

Lớp chuyển đổi form và bộ kiểm tra schema có nhiệm vụ khác nhau: lớp đầu hiểu quy ước văn bản của form, lớp sau bảo vệ mô hình dữ liệu chung. Nếu framework có parser sẵn, dùng khả năng lấy tất cả giá trị như `getlist()` hoặc API tương đương, không cần phân tích lại body bằng hàm trên.

### Adapter HTTP nên làm gì?

Với endpoint `/documents`, adapter thực hiện lần lượt:

1. Chuẩn hóa media type bằng tiện ích của framework. Không so sánh nguyên chuỗi header với `application/json`, vì header có thể có tham số hợp lệ.
2. Nếu là loại được hỗ trợ, đưa body qua bộ đọc có giới hạn và parser tương ứng. Không đoán loại chỉ bằng ký tự đầu của body.
3. Gọi hàm chuẩn hóa/kiểm tra chung.
4. Thực hiện nghiệp vụ bằng dữ liệu đã kiểm tra.
5. Trả `201 Created` khi tài nguyên đã được tạo, kèm JSON mô tả và `Location` nếu API cung cấp URI tài nguyên mới.

Endpoint chỉ nhận hai loại trên có thể trả `415 Unsupported Media Type` cho multipart hoặc kiểu khác. Endpoint đính kèm dùng hợp đồng multipart riêng. Không phải endpoint nào cũng cần hỗ trợ mọi định dạng.

## 7. Tải lên tệp là một vòng đời, không chỉ là lấy `filename`

Khi đọc một phần tệp, framework thường cung cấp tên trường, tên tệp gốc, kiểu nội dung do máy khách gửi và một đối tượng có thể đọc byte. Hãy coi toàn bộ metadata đó là **khai báo chưa được xác minh**.

Một vòng đời phù hợp:

```mermaid
flowchart TD
    A["Kiểm tra quyền và hạn mức"] --> B["Parser multipart giới hạn request và số phần"]
    B --> C["Đọc từng khối vào vùng tạm riêng tư"]
    C --> D{"Kích thước và nội dung đạt quy tắc?"}
    D -->|Không| E["Dọn tệp tạm và trả lỗi"]
    D -->|Có| F["Lưu nội dung và ghi metadata"]
    F --> G{"Cần kiểm tra nền?"}
    G -->|Có| H["pending_check: chưa cho tải xuống"]
    G -->|Không| I["ready: có thể xin tải xuống"]
    H -->|Kiểm tra đạt| I
    H -->|Không đạt| J["rejected: xử lý theo chính sách lưu giữ"]
    I --> K["Kiểm tra quyền ở mỗi lần tải xuống"]
```

### Những giới hạn cần tách riêng

- Dung lượng toàn bộ request, bao gồm các header phần và trường văn bản của multipart.
- Dung lượng của từng tệp và tổng dung lượng các tệp.
- Số lượng phần, số tệp, độ dài tên trường và độ dài trường văn bản.
- Thời gian nhận, số yêu cầu đồng thời và hạn mức của người dùng.
- Dung lượng đĩa tạm, chính sách dọn phần tải lên thất bại và đối tượng chưa hoàn tất.

Giới hạn toàn request không thể luôn đặt bằng đúng giới hạn tệp, vì multipart có phần bao gói. Nếu có tầng giải nén nội dung, còn cần giới hạn thích hợp đối với dữ liệu sau giải nén. Đồng bộ cấu hình giữa reverse proxy, máy chủ WSGI/ASGI, framework và lớp nghiệp vụ; một tầng cho phép không làm vô hiệu giới hạn thấp hơn ở tầng khác.

### Tên tệp, loại tệp và nơi lưu

- Không ghép trực tiếp tên tệp gốc vào đường dẫn lưu. Sinh mã lưu trữ ở máy chủ và chỉ giữ tên gốc như metadata nếu thực sự cần.
- `Content-Type` của phần tệp và phần mở rộng đều không phải bằng chứng đủ về nội dung. Một allowlist cần đi cùng kiểm tra phù hợp với định dạng thực tế.
- Không đặt tệp mới nhận vào thư mục được web server phục vụ công khai. Chưa kiểm tra xong thì chưa cung cấp tải xuống.
- Không tự mở, thực thi hay tự giải nén nội dung tải lên. Nếu nghiệp vụ cần chuyển đổi tài liệu hoặc xử lý định dạng phức tạp, hãy thiết kế tác vụ nền và giới hạn tài nguyên riêng.
- Khi trả lại tệp, đặt đúng kiểu nội dung, chính sách tải xuống và quyền truy cập. Với tài liệu không cần hiển thị trực tiếp, tải về dạng attachment thường là lựa chọn dễ kiểm soát hơn.

Quét nội dung, nếu có, là một lớp kiểm tra bổ sung chứ không phải giấy bảo đảm an toàn tuyệt đối. Tệp chưa có kết quả kiểm tra không nên mang trạng thái “sẵn sàng” chỉ vì đã ghi xong lên đĩa.

## 8. Sản phẩm mẫu: chuẩn hóa metadata và lưu tệp văn bản

Để tập trung vào nguyên tắc, ví dụ chỉ nhận **tệp văn bản UTF-8 không rỗng, không chứa ký tự NUL, tối đa 64 KiB**. Đây là quy tắc của bài tập, không phải bộ nhận diện mọi định dạng tệp an toàn. Nó không áp dụng cho PDF, ảnh, tệp nén hay nội dung đa phương tiện.

Hàm nhận luồng byte của **đúng một phần tệp**, không nhận toàn bộ body multipart. Trước khi gọi, adapter phải bảo đảm endpoint có đúng một phần tên `attachment`, kiểm tra quyền tài liệu, kiểm tra metadata khai báo theo allowlist `.txt`/`text/plain`, và áp dụng giới hạn request/phần. Kiểm tra khai báo chỉ giúp thực thi hợp đồng giao diện; việc giải mã nội dung bên dưới mới kiểm tra tiêu chí văn bản UTF-8 của ví dụ.

```python
import codecs
import os
import tempfile
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4


MAX_FILE_BYTES = 64 * 1024
CHUNK_BYTES = 8 * 1024


def save_text_upload(stream: BinaryIO, storage_dir: Path) -> dict:
    """storage_dir là thư mục riêng tư đã được ứng dụng cấu hình sẵn."""
    object_id = uuid4().hex
    final_path = storage_dir / f"{object_id}.txt"
    temp_path = None
    total = 0
    decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=storage_dir, prefix="upload-", suffix=".part",
            delete=False,
        ) as target:
            temp_path = Path(target.name)
            while True:
                chunk = stream.read(CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    raise InputError(413, "Tệp vượt giới hạn 64 KiB")
                text = decoder.decode(chunk, final=False)
                if "\x00" in text:
                    raise InputError(422, "Tệp không đúng quy ước văn bản")
                target.write(chunk)

            decoder.decode(b"", final=True)
            if total == 0:
                raise InputError(422, "Tệp không được rỗng")

        # Cùng thư mục/cùng filesystem; chỉ công bố sau khi kiểm tra thành công.
        os.replace(temp_path, final_path)
        temp_path = None
        return {"storage_key": final_path.name, "size": total}
    except UnicodeDecodeError as exc:
        raise InputError(422, "Tệp phải có mã hóa UTF-8 hợp lệ") from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
```

Điểm cần hiểu trong đoạn mã:

- Kích thước được đếm từ byte thực đã đọc; không chỉ tin kích thước trong metadata.
- Bộ giải mã tăng dần xử lý được một ký tự UTF-8 bị chia giữa hai khối. `final=True` phát hiện chuỗi byte còn dang dở ở cuối tệp.
- Tên lưu không đến từ tên gốc. Thư mục lưu do cấu hình đáng tin cậy của ứng dụng quyết định, không nhận từ form.
- Tệp tạm được đóng trước khi chuyển sang tên chính thức và được dọn nếu kiểm tra thất bại. Toàn bộ thư mục vẫn riêng tư; đổi tên không tự có nghĩa người dùng đã được phép tải xuống.
- `storage_key` là dữ liệu nội bộ để ghi vào kho metadata. Phản hồi công khai nên dùng mã attachment hoặc URL qua endpoint có kiểm tra quyền, không tiết lộ đường dẫn filesystem.
- Ví dụ dùng UUID ngẫu nhiên để giảm khả năng trùng tên. Hệ thống cần cam kết không ghi đè phải dùng cơ chế tạo/ghi có điều kiện phù hợp với kho lưu trữ; `os.replace()` có ngữ nghĩa thay thế nếu đích đã tồn tại.

Lỗi đĩa đầy hoặc lỗi quyền ghi là lỗi hạ tầng, không phải lỗi cú pháp của người dùng. Không bắt mọi ngoại lệ rồi đổi tất cả thành `400`. Hệ thống thật cũng cần cơ chế dọn tệp mồ côi sau sự cố, vì `finally` không chạy được nếu tiến trình bị dừng đột ngột.

Ở ứng dụng WSGI, đọc luồng đồng bộ nằm trong mô hình phục vụ đồng bộ của worker. Ở ứng dụng ASGI, không tùy tiện đưa các thao tác đĩa đồng bộ nặng vào event loop; dùng API/framework hỗ trợ hoặc chuyển công việc chặn sang cơ chế thực thi phù hợp. “Có `async def`” không tự làm cho thao tác đọc/ghi tệp thông thường trở thành bất đồng bộ.

### Kịch bản đầu-cuối và chương trình chạy thử

Một tài khoản thử nghiệm có quyền tạo tài liệu gửi tiêu đề `Ghi chú`, hai bản, không thông báo và hai tag `python`/`web`. Người đó đính kèm tệp `ghi-chu.txt` chứa chính xác 17 byte ASCII `Xin chao Python!\n`. Mục tiêu là nhận cùng một metadata dù gửi JSON hay form, ghi đúng byte tệp và không để lại tệp khi nhận nội dung rỗng.

Để chạy sản phẩm mẫu bằng Python 3.10 trở lên, lưu lần lượt **ba khối Python ở mục 6** (lớp lỗi/schema, decoder JSON, decoder form) **và khối lưu tệp ở mục 8**, rồi khối dưới đây vào cùng một tệp `upload_demo.py`. Bốn khối nền này phải đứng trước đoạn chạy thử. Không cần cài gói ngoài. Chạy `python upload_demo.py` trong thư mục của bạn. Đây là pipeline nghiệp vụ cục bộ sau khi adapter đã kiểm tra quyền và phân tích multipart, không phải máy chủ HTTP hay bộ phân tích multipart tự viết.

```python
from io import BytesIO


def demo() -> None:
    json_body = json.dumps({
        "title": "Ghi chú", "copies": 2, "notify": False,
        "tags": ["python", "web"],
    }, ensure_ascii=False).encode("utf-8")
    form_body = (
        b"title=Ghi+ch%C3%BA&copies=2&notify=off"
        b"&tags=python&tags=web"
    )
    metadata = decode_json_metadata(json_body)
    assert metadata == decode_form_metadata(form_body)
    print(json.dumps(metadata, ensure_ascii=False, sort_keys=True))

    fixture = b"Xin chao Python!\n"
    with tempfile.TemporaryDirectory() as directory:
        storage = Path(directory)
        saved = save_text_upload(BytesIO(fixture), storage)
        assert saved["size"] == len(fixture) == 17
        assert (storage / saved["storage_key"]).read_bytes() == fixture
        print(f"saved_bytes={saved['size']}")

        files_before = set(storage.iterdir())
        try:
            save_text_upload(BytesIO(b""), storage)
        except InputError as exc:
            assert exc.status_code == 422
            assert set(storage.iterdir()) == files_before
            print(f"empty_file_status={exc.status_code}; cleanup=ok")
        else:
            raise AssertionError("Tệp rỗng phải bị từ chối")


if __name__ == "__main__":
    demo()
```

Đầu ra mong đợi:

```text
{"copies": 2, "notify": false, "tags": ["python", "web"], "title": "Ghi chú"}
saved_bytes=17
empty_file_status=422; cleanup=ok
```

Chương trình kiểm tra byte đã lưu trước khi thư mục tạm được tự dọn. Trong ứng dụng thật, thư mục riêng tư phải tồn tại lâu dài, còn `storage_key` được ghi trong metadata attachment; không lấy thư mục tạm của demo làm kho dữ liệu thật.

**Ba quyết định thiết kế của sản phẩm mẫu:**

1. **Một schema, hai adapter:** so sánh hai kết quả chuẩn hóa để chứng minh JSON/form không tạo quy tắc nghiệp vụ khác nhau. Danh sách tag vẫn giữ hai giá trị; form chuyển `off` thành `False` một cách tường minh.
2. **Kiểm tra byte đã ghi, không chỉ thông báo thành công:** đọc lại tệp trong vùng riêng tư để so sánh fixture và số byte, trong khi tên lưu được sinh ở máy chủ. Kết quả không phụ thuộc tên tệp gốc hay mã UUID cụ thể.
3. **Nhánh biên có hậu điều kiện:** tệp rỗng gây lỗi `422`, đồng thời tập đường dẫn trước/sau không đổi. Như vậy ca bị từ chối không để lại tệp tạm mới và cũng không xóa mất tệp hợp lệ đã lưu.

### Phối hợp với cơ sở dữ liệu và tác vụ nền

Ghi một tệp và ghi một hàng cơ sở dữ liệu thường không nằm trong cùng một transaction. Nếu lưu tệp thành công nhưng ghi metadata thất bại, cần xóa bù hoặc đánh dấu để tiến trình dọn dẹp xử lý. Nếu cần kiểm tra nền, có thể dùng trạng thái:

```text
received → pending_check → ready
                       └→ rejected
```

Chỉ trả thành công theo đúng việc đã hoàn tất. `201` có thể biểu thị bản ghi attachment đã được tạo, nhưng phản hồi phải thể hiện trạng thái chờ nếu nội dung chưa sẵn sàng. `202 Accepted` phù hợp với hợp đồng tiếp nhận tác vụ xử lý chưa hoàn tất, kèm cách theo dõi. Không trả một thông điệp khiến người dùng hiểu “đã kiểm tra xong” trong khi mới đưa vào hàng đợi.

## 9. Lỗi HTTP và thông báo đủ để sửa yêu cầu

Một chính sách lỗi nhất quán giúp máy khách xử lý dễ hơn:

| Tình huống | Mã có thể dùng trong hợp đồng này |
|---|---|
| JSON sai cú pháp, multipart không phân tích được | `400 Bad Request` |
| Chưa xác thực hoặc không có quyền | `401 Unauthorized` hoặc `403 Forbidden`, theo cơ chế xác thực |
| Request hoặc tệp vượt giới hạn | `413 Content Too Large` |
| Kiểu nội dung không được endpoint hỗ trợ | `415 Unsupported Media Type` |
| Cú pháp đọc được nhưng giá trị không đúng schema | `422 Unprocessable Content` |
| Lỗi lưu trữ hoặc lỗi ngoài dự kiến của ứng dụng | Mã `5xx` thích hợp; không giả thành lỗi dữ liệu người dùng |

Không có yêu cầu rằng mọi API phải tách `400` và `422` theo cùng một cách. Quan trọng là chọn hợp đồng rõ ràng, dùng nhất quán và phân biệt lỗi để người gọi biết cần sửa dữ liệu, đăng nhập, giảm dung lượng hay thử lại sau.

Ví dụ phản hồi:

```json
{
  "error": {
    "code": "invalid_field",
    "message": "copies phải là số nguyên từ 1 đến 20",
    "field": "copies"
  }
}
```

Không đưa stack trace, đường dẫn lưu thực tế, nội dung tệp hay toàn bộ body vào phản hồi lỗi. Log vận hành nên ghi mã yêu cầu, loại lỗi, dung lượng quan sát được và thông tin cần thiết để chẩn đoán, tránh lưu dữ liệu nhạy cảm không cần thiết.

## 10. Gửi thử bằng dữ liệu vô hại

Các lệnh dưới đây giả định bạn đã có ứng dụng cục bộ ở `http://localhost:8000` triển khai hợp đồng tương ứng. Chúng minh họa giao tiếp, không tự khởi động server. Không gửi tới hệ thống không thuộc quyền kiểm soát của bạn.

### JSON

```bash
curl -i http://localhost:8000/documents \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"title":"Ghi chú Python","copies":2,"notify":false,"tags":["python","web"]}'
```

### Form mã hóa URL

```bash
curl -i http://localhost:8000/documents \
  -H 'Accept: application/json' \
  --data-urlencode 'title=Ghi chú Python' \
  --data-urlencode 'copies=2' \
  --data-urlencode 'notify=off' \
  --data-urlencode 'tags=python' \
  --data-urlencode 'tags=web'
```

`--data-urlencode` giúp công cụ mã hóa đúng các ký tự Unicode và ký tự đặc biệt. Đừng vừa mã hóa thủ công vừa yêu cầu công cụ mã hóa lại cùng dữ liệu.

### Multipart với tệp văn bản nhỏ

Tạo fixture cục bộ chỉ chứa một câu văn bản:

```bash
printf 'Xin chao Python!\n' > ghi-chu.txt

curl -i http://localhost:8000/documents/d-001/attachment \
  -H 'Accept: application/json' \
  -F 'description=Ghi chú cho buổi học' \
  -F 'attachment=@ghi-chu.txt;type=text/plain'
```

Dùng mã tài liệu thực mà tài khoản thử nghiệm của bạn có quyền truy cập thay cho `d-001`. Với `-F`, curl tự tạo header multipart và boundary; không tự thêm một header multipart thiếu boundary.

Các thuộc tính `accept` trên input và `type=text/plain` của curl chỉ là hướng dẫn/khai báo. Chúng không miễn cho máy chủ việc kiểm tra tệp.

## 11. Kiểm thử ở các ranh giới nhỏ

Bắt đầu bằng kiểm thử các hàm thuần trước khi kiểm thử toàn bộ HTTP. Dùng dữ liệu nhỏ, do mình tạo, không cần nội dung gây hại để kiểm tra cơ chế từ chối.

| Ca kiểm thử | Kết quả cần quan sát |
|---|---|
| JSON có `copies: 2`, form có `copies=2` | Hai nhánh tạo cùng mô hình nội bộ |
| JSON có `copies: "2"` | Không âm thầm ép kiểu; lỗi schema |
| JSON có `copies: true` | Không coi boolean là số bản |
| JSON là `[]` hoặc `null` | Đọc được JSON nhưng từ chối schema |
| JSON thiếu dấu đóng ở một object nhỏ | Lỗi cú pháp có kiểm soát |
| JSON có một thuộc tính lặp với hai giá trị văn bản bình thường | Từ chối theo chính sách tên thuộc tính duy nhất |
| Form có hai `tags` | Giữ đủ hai giá trị |
| Form có hai `title` | Từ chối trường đơn bị lặp |
| Form không có `notify` | Chuẩn hóa thành `False` |
| Tiêu đề chỉ có khoảng trắng | Từ chối sau chuẩn hóa |
| Tệp UTF-8 nhỏ, không rỗng | Lưu đúng số byte; không sử dụng tên gốc làm đường dẫn |
| Tệp rỗng | Từ chối và dọn tệp tạm |
| Tệp gồm ký tự ASCII lặp, đúng 64 KiB | Chấp nhận nếu các điều kiện khác đều đúng |
| Cùng fixture trên thêm một byte ASCII | Từ chối vì vượt giới hạn |
| Luồng chia một ký tự Unicode bình thường giữa hai lần đọc | Không báo lỗi UTF-8 giả |

Khi kiểm thử qua HTTP, bổ sung các trường hợp header sai loại, thiếu phần tệp bắt buộc và tệp bị từ chối. Xác minh cả status code, cấu trúc lỗi và trạng thái sau lỗi: không có bản ghi “ready” sai, không có tệp được công bố và không để lại dữ liệu tạm ngoài chủ ý.

Nếu framework đã đọc đệm tệp trước khi handler chạy, kiểm thử thêm giới hạn ở chính parser/server đó. Một kiểm thử thành công cho `save_text_upload()` không chứng minh rằng toàn bộ đường nhận multipart đã được giới hạn bộ nhớ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gửi FormData nhưng tự đặt `Content-Type: multipart/form-data` không có boundary | Parser không biết cách phân chia body nên không lấy được trường/tệp | Bỏ header tự đặt khi dùng FormData hoặc curl `-F`; để công cụ tạo cả body và boundary khớp nhau |
| Dùng `bool("off")` hoặc `bool("false")` làm giá trị checkbox | Chuỗi không rỗng đều thành `True`, gây gửi thông báo ngoài ý muốn | Dùng bảng giá trị công bố; ví dụ `"on" → True`, `"off"` hoặc vắng mặt → `False`; từ chối giá trị khác |
| Biến form thành dictionary một giá trị trước khi kiểm tra | Mất tag lặp và che mất trường đơn bị gửi nhiều lần | Giữ multimap/`getlist()`; chấp nhận danh sách cho `tags`, kiểm tra đúng một giá trị cho `title` |
| Chấp nhận JSON `copies: true` vì dùng `isinstance(value, int)` | `bool` là lớp con của `int`, sai hợp đồng số bản | Với hợp đồng này dùng `type(value) is int` rồi kiểm tra 1–20; không ép chuỗi số JSON ngầm định |
| Dùng tên tệp gốc hoặc chỉ tin đuôi `.txt`/MIME để lưu công khai | Nhầm khai báo của máy khách với định danh lưu trữ và bằng chứng nội dung đã kiểm tra | Sinh khóa lưu ở máy chủ, giữ vùng lưu riêng tư; kiểm tra byte thực và chỉ cho tải qua endpoint kiểm tra quyền |
| Gọi `read()` toàn body rồi mới kiểm tra `len(raw)` | Giới hạn nghiệp vụ không ngăn được bộ đệm request/phân tích quá lớn từ trước | Đặt giới hạn proxy/server/parser và bộ đọc có giới hạn; đo lại byte tệp theo từng khối |
| Giải mã từng khối bằng `chunk.decode("utf-8")` độc lập | Ký tự Unicode hợp lệ có thể bị chia đôi giữa hai lần đọc và bị báo lỗi giả | Dùng incremental decoder và gọi `decode(b"", final=True)` khi hết luồng |
| Đánh dấu `ready` ngay sau ghi đĩa hoặc đổi mọi ngoại lệ thành `400` | Người dùng tải được nội dung chưa kiểm tra; lỗi hạ tầng bị hiểu thành lỗi dữ liệu | Chỉ chuyển `ready` sau các kiểm tra bắt buộc; giữ `pending_check` khi chờ nền, trả lỗi `5xx` thích hợp và thực hiện hành động bù khi lưu metadata lỗi |

## Bài thực hành

Các bài độc lập; chỉ dùng dữ liệu tự tạo và môi trường cục bộ. Giữ nguyên hợp đồng metadata/tệp của bài, không thử nội dung thực thi hay nội dung có hại.

1. **Adapter JSON/form dùng chung schema, mức cơ bản.** Đầu vào JSON là `{"title":" Ghi chú ","copies":2,"notify":false,"tags":["python","web"]}`; form là `title=+Ghi+ch%C3%BA+&copies=2&notify=off&tags=python&tags=web`. Viết hàm chọn decoder theo media type đã được framework phân tích, hoặc route `POST /documents` trong framework bạn dùng. Đầu ra phải là hai dictionary chuẩn hóa bằng nhau, tiêu đề `Ghi chú`, giữ đủ hai tag. Với media type `text/plain`, trả lỗi `415`. Tách kiểm thử chuẩn hóa khỏi kiểm thử HTTP; nếu có route, chỉ trả `201` khi bước tạo tài nguyên thành công.
2. **Endpoint đính kèm và biên dung lượng.** Thiết kế adapter nhận đúng một phần tệp `attachment` và tối đa một trường `description` dài tối đa 200 ký tự. Giả định tài liệu tồn tại, người dùng có quyền, khai báo tệp là `.txt`/`text/plain`; giới hạn request là 80 KiB, riêng tệp là 64 KiB. Dùng luồng ASCII vô hại `b"A" * 65536`, `b"A" * 65537` và `b""`. Đầu ra gồm ma trận chấp nhận/mã lỗi, nơi đặt từng giới hạn, và hậu điều kiện tệp tạm/tệp đã công bố. Thiếu hoặc lặp phần `attachment` phải được từ chối trước khi gọi hàm lưu.
3. **Hợp đồng kiểm tra nền, mức thiết kế.** Đầu vào là tệp hợp lệ đã lưu riêng tư cho attachment `a-001`, nhưng quy trình kiểm tra bắt buộc chưa xong. Chọn hợp đồng tạo bản ghi trả `201`. Viết JSON phản hồi ban đầu gồm mã attachment, trạng thái và URL theo dõi; định nghĩa kết quả `GET /attachments/a-001` khi còn chờ, khi đạt và khi bị từ chối. Đầu ra phải nói rõ khi nào cho tải xuống và cách trả lời yêu cầu tải khi chưa sẵn sàng, không tiết lộ đường dẫn đĩa.
4. **Hành động bù khi lưu metadata lỗi, mức tổng hợp.** Trong một thao tác độc lập, tệp mới của attachment đã được ghi riêng tư, nhưng giao dịch thêm metadata thất bại; chưa trả thành công cho máy khách. Không có transaction chung giữa filesystem và cơ sở dữ liệu. Vẽ luồng bù, quy định phản hồi HTTP và cách dọn nếu xóa bù cũng thất bại. Đầu ra gồm một bảng ba tình huống: metadata thành công, metadata lỗi/xóa bù thành công, metadata lỗi/xóa bù thất bại; kèm quy tắc không xóa tệp của thao tác khác và cơ chế đối soát sau sự cố.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Hai adapter, một kết quả.** Bộ chọn chỉ phân nhánh sang `decode_json_metadata` hoặc `decode_form_metadata` dựa trên media type đã tách tham số, còn loại khác ném `InputError(415, "Kiểu nội dung không được hỗ trợ")`. Hai đầu vào tạo `{"title": "Ghi chú", "copies": 2, "notify": False, "tags": ["python", "web"]}`. Tiêu đề được strip trong schema chung; danh sách tag không bị ép thành một chuỗi. Với HTTP, adapter chuyển `InputError` thành lỗi JSON nhất quán và chỉ trả `201` sau khi dịch vụ tạo thành công. Kiểm thử hai decoder không cần khởi động server, còn kiểm thử route xác minh riêng Content-Type và status.
2. **Phân biệt giới hạn request và tệp.** Fixture 65.536 byte được chấp nhận nếu request vẫn trong 81.920 byte và điều kiện khác đúng; 65.537 byte trả `413`; tệp rỗng trả `422`. Thiếu/lặp phần tệp hoặc mô tả sai hợp đồng có thể trả `422` khi multipart vẫn phân tích được. Parser phải giới hạn số phần, độ dài trường và request trước/đang đọc; hàm lưu đếm byte từng tệp. Proxy/server đặt trần request và thời gian nhận phù hợp, parser cũng có trần tương ứng, không chỉ dựa vào Content-Length. Ca bị từ chối không tạo bản ghi ready, không công bố tệp, không để lại tệp tạm mới. Vùng lưu vẫn riêng tư ngay cả ca hợp lệ; adapter quyết định trạng thái tiếp theo theo chính sách kiểm tra.
3. **Tạo bản ghi không có nghĩa đã kiểm tra xong.** Phản hồi ban đầu có thể là `{"id":"a-001","status":"pending_check","status_url":"/attachments/a-001"}`, kèm `Location: /attachments/a-001`. GET có quyền trả trạng thái `pending_check` mà không có URL tải; khi đạt trả `ready` và `download_url: "/attachments/a-001/content"`; khi không đạt trả `rejected` với mã lý do an toàn. Endpoint tải vẫn kiểm tra quyền mỗi lần, trả lỗi hợp đồng như `409 attachment_not_ready` khi còn chờ, và không cấp nội dung cho trạng thái bị từ chối. Nếu kiểm tra gặp lỗi tạm thời thì giữ chờ/thử lại theo chính sách, không tự coi là đạt hoặc bị từ chối nghiệp vụ. Chọn `201` ở đây vì bản ghi đã được tạo; hợp đồng nhận tác vụ khác có thể dùng `202`.
4. **Bù theo quyền sở hữu của thao tác.** Bảng gợi ý:

   | Tình huống | Hành động và phản hồi |
   |---|---|
   | Metadata thành công | Giữ tệp, trả `201` với trạng thái thực, có thể vẫn chờ kiểm tra |
   | Metadata lỗi, xóa bù được | Xóa đúng khóa tệp vừa tạo của thao tác này; trả `5xx` thích hợp, không giả thành lỗi schema |
   | Metadata lỗi, xóa bù thất bại | Tệp vẫn riêng tư; ghi sự kiện dọn dẹp bền vững nếu có thể, cảnh báo vận hành và trả `5xx` |

   Luồng là `ghi tệp → ghi metadata → thành công`; nhánh lỗi metadata dẫn đến xóa bù, nhánh lỗi xóa dẫn đến đối soát/dọn nền. Khóa lưu được sinh ở máy chủ và gắn với thao tác tạo mới, không xóa theo tên tệp gốc do người dùng gửi. Job đối soát dùng tuổi tệp, mã thao tác và kiểm tra tham chiếu đang dùng trước khi xóa; cần khoảng chờ để không xóa tệp thuộc giao dịch đang tiến hành. Nếu cả kênh ghi sự kiện cũng lỗi, đối soát kho riêng tư theo lịch là lớp khôi phục sau cùng. Hành động dọn phải lặp lại an toàn, vì có thể phải thử nhiều lần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một body JSON hợp lệ như `[]` vẫn có thể nhận `422` ở endpoint metadata?
2. `Content-Type` và `Accept` mô tả hai điều gì khác nhau? Endpoint có cần nhận mọi định dạng để được coi là API tốt không?
3. Checkbox không được chọn và một trường có mặt nhưng chứa chuỗi rỗng có giống nhau trên đường truyền không? Vì sao giữ trường rỗng lại có ích?
4. Tại sao `tags[]` không tự trở thành array trong mọi framework, và trường JSON `metadata` trong multipart vẫn cần hợp đồng giải mã riêng?
5. Giới hạn tệp 64 KiB có cho phép đặt giới hạn request multipart cũng đúng 64 KiB mà vẫn luôn nhận được tệp sát trần không?
6. Khi có bộ giải mã UTF-8 đúng và bước quét nội dung, tại sao ứng dụng vẫn phải kiểm tra quyền khi tải xuống và dọn tệp sau lỗi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Parser JSON chỉ chứng minh đúng cú pháp; schema endpoint yêu cầu object có các trường đúng hợp đồng. Array là giá trị JSON hợp lệ nhưng không phải metadata được endpoint này chấp nhận, nên hợp đồng chọn `422`.
2. `Content-Type` mô tả body đang gửi; `Accept` nêu loại phản hồi mong muốn. Endpoint chỉ cần hỗ trợ các media type được công bố, ví dụ JSON/form cho metadata và multipart ở endpoint attachment riêng; loại khác nhận `415` theo hợp đồng thay vì đoán parser.
3. Checkbox không được chọn thường vắng mặt hẳn; trường rỗng vẫn có tên và giá trị rỗng. Giữ trường rỗng giúp schema phân biệt thiếu với giá trị không hợp lệ hoặc ý định xóa giá trị, thay vì mất thông tin trước kiểm tra; ý nghĩa cuối cùng do API quy định.
4. Tên trường form là chuỗi; dấu ngoặc vuông là quy ước thư viện chứ không phải một kiểu dữ liệu array chung của HTTP. Tương tự, một phần chứa ký tự JSON có thể vẫn được parser trả thành chuỗi hoặc phần tệp; endpoint phải xác định kiểu nội dung phần đó, cách đọc có giới hạn và schema sau giải mã.
5. Không. Multipart thêm boundary, header phần và trường văn bản vào ngoài byte tệp. Cần chừa dung lượng cho phần bao gói theo hợp đồng và giới hạn riêng request/tệp/số phần; vượt giới hạn tầng nào thì yêu cầu có thể bị từ chối ở tầng đó.
6. Kiểm tra định dạng không chứng minh người gọi có quyền xem tài liệu, còn quét nội dung không xử lý quyền truy cập hay tính nhất quán filesystem/cơ sở dữ liệu. Cần kiểm tra quyền ở luồng tải và dọn/bù sau lỗi để không lộ nội dung, không để bản ghi ready sai và không tích lũy tệp mồ côi.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi endpoint công bố media type được nhận và trả `415` cho loại ngoài hợp đồng, không đoán từ ký tự đầu body.
- [ ] JSON và form tạo cùng mô hình nội bộ cho dữ liệu tương đương; có kiểm thử số bản boolean/chuỗi sai kiểu.
- [ ] Parser giữ toàn bộ tag lặp; trường đơn bị lặp bị từ chối và trường rỗng không bị mất trước schema.
- [ ] FormData/curl tạo boundary tự động; form có tệp dùng đúng `multipart/form-data`.
- [ ] Giới hạn request, phần/tệp, trường văn bản và số phần được áp dụng trước/đang đọc ở stack triển khai; trần request tính cả bao gói.
- [ ] Byte thực của tệp được đếm theo khối; ca sát trần, quá một byte, rỗng và Unicode chia khối có kết quả đã xác định.
- [ ] Tên lưu được sinh ở máy chủ, không dùng tên gốc làm đường dẫn; vùng tạm và kho chính đều không được phục vụ công khai trực tiếp.
- [ ] Xác thực/quyền tài liệu được kiểm tra trước tiếp nhận và mỗi lần tải; ứng dụng dùng cookie có biện pháp chống CSRF phù hợp.
- [ ] Tệp không đạt kiểm tra được dọn; lỗi hạ tầng giữ đúng lớp lỗi `5xx`, không làm mất tệp hợp lệ của thao tác khác.
- [ ] Trạng thái `pending_check`, `ready`, `rejected` phản ánh thực tế; đang chờ hoặc bị từ chối thì không được tải nội dung.
- [ ] Có xử lý bù/đối soát khi ghi tệp và ghi metadata không cùng thành công; log không chứa body, nội dung tệp hay đường dẫn riêng tư không cần thiết.
- [ ] Phản hồi và log được kiểm tra để không lộ stack trace hay đường dẫn đĩa; kiểm thử route kiểm tra cả trạng thái lưu trữ sau lỗi.

## Kết luận

JSON phù hợp với dữ liệu có cấu trúc; form mã hóa URL phù hợp với các trường văn bản nhỏ; multipart phù hợp khi cần gửi tệp cùng dữ liệu bổ sung. Định dạng truyền chỉ là điểm bắt đầu. Một ứng dụng Python đáng tin cậy còn cần giữ đúng giá trị lặp, chuyển kiểu có chủ ý, kiểm tra schema tập trung và quản lý toàn bộ vòng đời tệp từ lúc tiếp nhận đến lúc được phép tải xuống.

## Tài liệu tham khảo

1. [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
   Tra cú pháp, kiểu giá trị JSON và quy tắc mã hóa khi trao đổi giữa các hệ thống.
2. [Python — json](https://docs.python.org/3/library/json.html)
   Tra `loads()`, `parse_constant`, `object_pairs_hook`, các ngoại lệ và hành vi bộ giải mã Python.
3. [Python — urllib.parse](https://docs.python.org/3/library/urllib.parse.html)
   Tra `parse_qs()`, giữ giá trị rỗng, danh sách giá trị theo tên và giới hạn số trường.
4. [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578)
   Tra boundary, Content-Disposition của từng phần, tên trường và quy tắc biểu diễn tệp trong multipart.
5. [MDN — Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects)
   Tra cách gửi tệp bằng FormData và lý do để trình duyệt tự tạo Content-Type cùng boundary.
