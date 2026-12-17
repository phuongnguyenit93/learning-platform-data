# Content-Type, Accept và thương lượng định dạng dữ liệu

> **Trọng tâm bài học:** Phân biệt định dạng của body hiện tại qua `Content-Type` với các biểu diễn đầu ra được client chấp nhận qua `Accept`. **Nguyên tắc cốt lõi:** Chỉ đọc những định dạng endpoint hỗ trợ, chọn biểu diễn theo hợp đồng đã công bố và khai báo trung thực các byte trả về; nhãn header không tự biến đổi hay xác thực dữ liệu.

## Mục tiêu học tập

- Phân biệt vai trò của `Content-Type`, `Accept`, `Content-Encoding` và `Vary` trong một trao đổi HTTP.
- Xác định biểu diễn được chọn khi có trọng số `q`, wildcard và mục khớp cụ thể hơn.
- Phân loại lỗi định dạng đầu vào, lỗi cú pháp và lỗi thương lượng thành các nhánh `415`, `400` và `406` phù hợp.
- Xây dựng endpoint Flask nhận JSON, trả JSON hoặc văn bản và mô tả đúng response bằng header.
- Thiết kế kiểm thử bao phủ lựa chọn mặc định, biểu diễn bị từ chối và cache có nhiều biến thể.

Một API Python có thể nhận JSON nhưng trả về văn bản, hoặc cùng một tài nguyên có thể được biểu diễn bằng JSON và HTML. HTTP cần mô tả rõ hai việc khác nhau: **body hiện tại có định dạng gì** và **client muốn nhận định dạng gì**. `Content-Type` giải quyết việc thứ nhất; `Accept` giải quyết việc thứ hai.

Hiểu đúng hai header này giúp ứng dụng chọn bộ phân tích dữ liệu phù hợp, trả đúng biểu diễn, báo lỗi dễ xử lý và tránh để bộ nhớ đệm phát nhầm nội dung. Đây là kiến thức dùng chung cho ứng dụng chạy qua WSGI hoặc ASGI, không phụ thuộc riêng Flask, Django hay FastAPI.

## 1. Phân biệt dữ liệu đang gửi và dữ liệu muốn nhận

Xét yêu cầu sau:

```http
POST /greet HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: text/plain

{"name":"Lan"}
```

Client đang nói hai điều:

- `Content-Type: application/json`: body của **request này** là JSON; server cần dùng bộ phân tích JSON nếu endpoint hỗ trợ nó.
- `Accept: text/plain`: client muốn **response** có dạng văn bản thuần.

Một response phù hợp có thể là:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Vary: Accept

Xin chào Lan!
```

Không có yêu cầu nào bắt buộc định dạng đầu vào và đầu ra phải giống nhau.

| Header | Thường xuất hiện ở đâu? | Câu hỏi nó trả lời |
| --- | --- | --- |
| `Content-Type` trong request | Khi client gửi body có định dạng | Tôi đang gửi dữ liệu gì? |
| `Accept` trong request | Khi client có yêu cầu về biểu diễn response | Tôi chấp nhận nhận dữ liệu gì? |
| `Content-Type` trong response | Khi server mô tả biểu diễn được trả về | Body trả về thực sự có định dạng gì? |
| `Vary: Accept` trong response | Khi việc chọn response phụ thuộc `Accept` | Cache cần xét thêm header request nào khi dùng lại response? |

`Content-Type` không chỉ dành cho request. `Accept` cũng không phải nhãn định dạng của body request. Đổi một trong hai header không tự chuyển đổi các byte đang gửi.

## 2. Media type: tên định dạng mà HTTP sử dụng

Giá trị của `Content-Type` là một **media type**, có dạng cơ bản:

```text
type/subtype; parameter=value
```

Ví dụ:

```http
Content-Type: application/json
Content-Type: text/html; charset=utf-8
Content-Type: text/plain; charset=utf-8
Content-Type: application/x-www-form-urlencoded
Content-Type: multipart/form-data; boundary=example-boundary
```

`type` là nhóm lớn; `subtype` mô tả định dạng cụ thể. Các tham số sau dấu chấm phẩy bổ sung thông tin cần thiết để diễn giải dữ liệu. Không được tùy tiện bỏ chúng.

### 2.1. Một số định dạng đầu vào thường gặp

| Media type | Body điển hình | Cách ứng dụng xử lý |
| --- | --- | --- |
| `application/json` | `{"name":"Lan"}` | Phân tích JSON, sau đó kiểm tra cấu trúc dữ liệu |
| `application/x-www-form-urlencoded` | `name=Lan&city=Hue` | Giải mã các cặp tên và giá trị của biểu mẫu |
| `multipart/form-data` | Nhiều phần, có thể chứa tệp | Dùng bộ phân tích multipart và kiểm tra từng phần |
| `text/plain` | Văn bản tự do | Đọc văn bản theo encoding được quy định |
| `application/octet-stream` | Các byte không mô tả định dạng cụ thể | Chỉ xử lý nếu endpoint có hợp đồng nhận dữ liệu nhị phân |

Một endpoint nhận JSON không mặc nhiên nhận cả biểu mẫu hay tệp tải lên. Đây là quyết định của hợp đồng API, không phải quyền lựa chọn vô hạn của client.

### 2.2. Charset và JSON

Với văn bản thuần hoặc HTML, `charset=utf-8` cho biết cách chuyển byte thành ký tự. Nếu server ghi nội dung tiếng Việt bằng UTF-8 nhưng khai báo charset khác, client có thể hiển thị sai dấu.

JSON trao đổi giữa các hệ thống nên được mã hóa UTF-8. Media type `application/json` không định nghĩa tham số `charset`; cách khai báo thông thường là:

```http
Content-Type: application/json
```

Không dùng `charset=...` để tùy ý chuyển JSON của API sang bảng mã khác. Nếu framework phát sinh `application/json; charset=utf-8`, cần hiểu đây không phải cơ chế thương lượng encoding cho JSON. Hợp đồng đầu vào vẫn nên ghi rõ UTF-8.

### 2.3. Boundary của multipart không phải phần trang trí

Header sau chưa đủ để phân tích body multipart:

```http
Content-Type: multipart/form-data
```

Bộ phân tích cần biết `boundary` phân cách các phần. Khi dùng `FormData` trong trình duyệt hoặc tham số `files=` của thư viện HTTP Python, nên để thư viện tạo cả body và `Content-Type` tương ứng. Tự gán header có thể làm boundary trong header lệch với body.

Nguyên tắc tương tự áp dụng cho JSON: hãy dùng công cụ tuần tự hóa JSON, thay vì ghép chuỗi rồi chỉ gắn nhãn `application/json`.

### 2.4. Hậu tố `+json` không làm mọi định dạng thành một

Các tên sau đều liên quan đến cú pháp JSON nhưng có ý nghĩa riêng:

```text
application/json
application/problem+json
application/vnd.example.invoice+json
```

`application/problem+json` mô tả chi tiết lỗi; media type dành riêng cho hóa đơn có thể quy định một cấu trúc nghiệp vụ khác. Hậu tố `+json` cho biết cú pháp nền, không bảo đảm các cấu trúc có thể thay thế cho nhau.

Một framework có thể nhận diện tất cả các type kết thúc bằng `+json` là có thể phân tích bằng bộ giải mã JSON. Tuy nhiên, ứng dụng vẫn phải quyết định có **hỗ trợ ngữ nghĩa** của từng type hay không. Đừng dùng khả năng phân tích JSON làm bằng chứng rằng endpoint đã hỗ trợ mọi media type `+json`.

## 3. Accept: danh sách biểu diễn client chấp nhận

Client có thể gửi nhiều lựa chọn, ngăn cách bằng dấu phẩy:

```http
Accept: application/json, text/plain
```

Ý nghĩa là client chấp nhận cả hai. Server chỉ được chọn trong những biểu diễn mà chính endpoint có thể tạo ra. `Accept` không khiến server có thêm bộ kết xuất PDF hay XML.

### 3.1. Trọng số q

Client dùng tham số `q` để diễn tả mức ưu tiên tương đối:

```http
Accept: application/json;q=1, text/plain;q=0.6, text/html;q=0.2
```

- `q` nằm trong khoảng từ `0` đến `1`, có tối đa ba chữ số sau dấu thập phân.
- Nếu không ghi `q`, giá trị mặc định là `1`.
- `q=0` có nghĩa là **không chấp nhận**, không phải “ưu tiên thấp nhưng vẫn được”.
- Đây là trọng số lựa chọn, không phải xác suất hay phần trăm chất lượng nội dung.

Ví dụ:

```http
Accept: application/json, text/plain;q=0
```

Nếu server có JSON và văn bản thuần, JSON là lựa chọn hợp lệ. Nếu server chỉ có văn bản thuần và áp dụng thương lượng nghiêm ngặt, nó không được chọn văn bản đó như thể `q=0` chỉ là ưu tiên cuối cùng.

### 3.2. Wildcard

Hai mẫu wildcard thông dụng của `Accept` là:

```http
Accept: text/*
Accept: */*
```

`text/*` chấp nhận các subtype trong nhóm `text`; `*/*` chấp nhận mọi media type mà server có thể cung cấp. `application/*` không khớp với `text/plain`.

Không suy diễn rằng `application/json` tự động khớp với `application/problem+json`. Cũng không coi `application/*+json` là wildcard chuẩn có thể dùng ở mọi bộ thương lượng HTTP. Nếu API muốn hỗ trợ cách khớp theo hậu tố như vậy, phải mô tả và triển khai nó như một chính sách riêng.

Nếu request **không có** `Accept`, xét riêng header này thì client không giới hạn media type trả về. Ứng dụng có thể chọn định dạng mặc định đã công bố, thường là JSON đối với API. Điều này khác với việc client đã yêu cầu rõ một định dạng mà server không có.

### 3.3. Độ cụ thể ảnh hưởng trước khi so sánh trọng số

Không thể chọn đơn giản bằng cách tìm mục có `q` lớn nhất trong toàn bộ header. Trước hết, với **từng biểu diễn ứng viên**, cần xác định media range khớp cụ thể nhất và lấy trọng số có hiệu lực từ mục đó.

Ví dụ, endpoint có thể trả `application/json` hoặc `text/plain`:

```http
Accept: text/*;q=0.8, text/plain;q=0.2, application/json;q=0.6
```

| Ứng viên server tạo được | Mục quyết định trọng số | q có hiệu lực |
| --- | --- | --- |
| `text/plain` | `text/plain;q=0.2`, cụ thể hơn `text/*` | `0.2` |
| `application/json` | `application/json;q=0.6` | `0.6` |

Server chọn JSON theo các trọng số này, không chọn `text/plain` với trọng số `0.8` của wildcard.

Một trường hợp dễ gây lỗi hơn:

```http
Accept: text/plain;q=0, */*;q=1
```

`text/plain` vẫn bị loại do có mục từ chối cụ thể hơn. Wildcard không xóa bỏ sự từ chối đó. Nếu endpoint còn JSON, JSON vẫn có thể được chọn.

Trong các trường hợp phức tạp, tham số media type cũng tham gia khớp và làm một mục cụ thể hơn. Vì vậy, không nên tự viết bộ phân tích `Accept` chỉ bằng `split(",")`, tìm chuỗi con `json`, rồi lấy giá trị `q` lớn nhất. Hãy dùng thành phần thương lượng của framework, đồng thời kiểm thử các tình huống biên mà API cam kết hỗ trợ.

## 4. Luồng xử lý của một endpoint

Có thể hình dung endpoint thực hiện hai nhánh kiểm tra độc lập:

```mermaid
flowchart TD
    A["Request có body"] --> B{"Content-Type được hỗ trợ?"}
    B -->|Không| C["415: định dạng đầu vào không hỗ trợ"]
    B -->|Có| D["Phân tích body và kiểm tra cấu trúc"]
    D --> E{"Dữ liệu hợp lệ?"}
    E -->|Không| F["400: cú pháp hoặc cấu trúc sai theo hợp đồng"]
    E -->|Có| G{"Có biểu diễn phù hợp Accept?"}
    G -->|Không| H["406: không có body trong ví dụ"]
    G -->|Có| I["Tạo body đúng định dạng đã chọn"]
    I --> J["Gắn Content-Type và bổ sung Vary: Accept"]
```

Sơ đồ thể hiện thứ tự của ví dụ trong bài: kiểm tra đầu vào trước rồi mới thương lượng biểu diễn thành công. Thứ tự cụ thể khi request có nhiều lỗi cùng lúc là chính sách của ứng dụng. Điều quan trọng là chọn một cách nhất quán, không nhầm lỗi dữ liệu đầu vào với lỗi chọn đầu ra.

### 4.1. Phân biệt 415, 400 và 406

| Tình huống | Mã phản hồi phù hợp trong API minh họa |
| --- | --- |
| Endpoint chỉ nhận JSON nhưng client gửi `Content-Type: text/plain` | `415 Unsupported Media Type` |
| Client khai báo JSON nhưng body là `{"name":` | `400 Bad Request` vì cú pháp body không hợp lệ |
| JSON phân tích được nhưng thiếu trường bắt buộc | Lỗi validation theo hợp đồng, thường `400` hoặc `422` |
| Endpoint chỉ trả JSON và văn bản, client chỉ chấp nhận `image/png` | `406 Not Acceptable` nếu không bỏ qua `Accept` |

`415` không đồng nghĩa với “JSON sai”; nó liên quan đến định dạng hoặc encoding đầu vào không được hỗ trợ. `406` không nói rằng body request hỏng; nó nói rằng server không có biểu diễn đầu ra phù hợp với ưu tiên đang áp dụng.

HTTP cho phép server chọn không tuân theo một số yêu cầu thương lượng thay vì luôn trả `406`. Với API máy gọi máy, áp dụng `Accept` nghiêm ngặt thường dễ dự đoán hơn. Dù chọn chính sách nào, hãy ghi rõ và kiểm thử. Đừng âm thầm trả HTML khi client đang phụ thuộc vào JSON.

### 4.2. Một quy trình chọn biểu diễn dễ kiểm soát

1. Liệt kê các media type endpoint **thực sự tạo được**, ví dụ JSON và văn bản thuần.
2. Nếu thiếu `Accept`, chọn định dạng mặc định của endpoint.
3. Nếu có `Accept`, xác định mức chấp nhận của từng ứng viên, có xét độ cụ thể và tham số.
4. Loại các ứng viên không khớp hoặc có `q=0`.
5. Chọn ứng viên còn lại theo trọng số và chính sách ưu tiên của server.
6. Nếu hòa điểm, dùng quy tắc cố định đã biết, chẳng hạn thứ tự các định dạng server cung cấp. Không mặc định coi thứ tự client liệt kê là quy tắc bắt buộc cho mọi trường hợp.
7. Tạo body đúng định dạng, ghi `Content-Type` tương ứng và thêm `Vary` khi cần.

Tên đường dẫn như `/report.json` hay tham số `?format=csv` cũng có thể được ứng dụng dùng để chọn biểu diễn. Đó là quy ước của ứng dụng; nếu dùng cùng `Accept`, phải quy định rõ cơ chế nào được ưu tiên. Tránh để các lựa chọn mâu thuẫn dẫn tới kết quả không đoán trước được.

## 5. Ví dụ hoàn chỉnh: nhận JSON, trả JSON hoặc văn bản

Ví dụ sau dùng Flask và thành phần phân tích `Accept` đi kèm Werkzeug. Chương trình có một endpoint `POST /greet` với hợp đồng:

- Đầu vào chỉ hỗ trợ `application/json` và JSON object có `name` là chuỗi không rỗng.
- Đầu ra thành công hỗ trợ `application/json` và `text/plain`.
- Nếu thiếu `Accept`, ưu tiên JSON.
- Nếu không có lựa chọn phù hợp, trả `406` không có body.
- Các lỗi đầu vào dùng `application/problem+json` theo một định dạng lỗi cố định, được công bố riêng với định dạng trả về thành công.

Cài Flask trong môi trường ảo của dự án:

```bash
python -m venv .venv
# Kích hoạt môi trường ảo theo hệ điều hành đang dùng.
python -m pip install Flask
```

Nội dung tệp `app.py`:

```python
from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import BadRequest

app = Flask(__name__)

# Thứ tự này cũng biểu diễn ưu tiên của server khi các lựa chọn ngang nhau.
OFFERS = ["application/json", "text/plain"]


def vary_accept(response):
    # Thêm, không ghi đè các giá trị Vary khác có thể đã tồn tại.
    response.vary.add("Accept")
    return response


def problem(status, title, detail):
    response = jsonify(
        type="about:blank",
        title=title,
        status=status,
        detail=detail,
    )
    response.status_code = status
    response.mimetype = "application/problem+json"
    return vary_accept(response)


@app.post("/greet")
def greet():
    # mimetype đã tách phần tham số, không so sánh nguyên chuỗi header.
    # Không dùng is_json để vô tình mở rộng hỗ trợ sang mọi loại +json.
    if request.mimetype != "application/json":
        return problem(
            415,
            "Unsupported Media Type",
            "Endpoint chỉ nhận Content-Type: application/json.",
        )

    try:
        payload = request.get_json()
    except BadRequest:
        return problem(400, "Bad Request", "Body phải là JSON hợp lệ.")

    if not isinstance(payload, dict):
        return problem(400, "Bad Request", "JSON phải là một object.")

    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        return problem(400, "Bad Request", "name phải là chuỗi không rỗng.")

    if "Accept" not in request.headers:
        selected = OFFERS[0]
    else:
        selected = request.accept_mimetypes.best_match(OFFERS)

    if selected is None:
        response = Response(status=406)
        # Không gán một media type tùy ý cho response không có body này.
        response.headers.pop("Content-Type", None)
        return vary_accept(response)

    message = f"Xin chào {name.strip()}!"
    if selected == "application/json":
        response = jsonify(message=message)
    else:
        response = Response(message + "\n", mimetype="text/plain")

    return vary_accept(response)
```

Chạy để thử cục bộ:

```bash
flask --app app run
```

Máy chủ này phục vụ việc học và phát triển cục bộ. Khi phát hành ứng dụng, cần cấu hình máy chủ WSGI hoặc ASGI thích hợp với framework thay vì dùng máy chủ phát triển như cấu hình production.

### 5.1. Điều cần nhận ra trong mã

Có ba quyết định thiết kế chính trong sản phẩm mẫu:

1. **Tách bộ đọc đầu vào và bộ chọn đầu ra:** endpoint cố định đầu vào JSON nhưng có hai bộ kết xuất. Nhờ vậy, gửi JSON với `Accept: text/plain` vẫn hợp lệ, và lỗi `415` không bị lẫn với `406`.
2. **Chọn mặc định và thứ tự hòa điểm ổn định:** `OFFERS` đặt JSON trước văn bản; nhánh thiếu `Accept` chọn JSON rõ ràng. Client có kết quả dự đoán được mà không phụ thuộc thứ tự ngẫu nhiên của cấu trúc dữ liệu.
3. **Lỗi và cache là một phần hợp đồng:** lỗi đầu vào có cấu trúc Problem Details riêng; `406` không có body và mọi nhánh đều thêm `Vary` thay vì ghi đè. Điều này tránh gắn sai nhãn dữ liệu và giữ điều kiện phân biệt biến thể cho cache.

`request.mimetype` dùng để xét media type đầu vào; `request.accept_mimetypes` dùng để xét yêu cầu đầu ra. Hai thuộc tính giải quyết hai bài toán khác nhau.

So sánh trực tiếp:

```python
request.headers.get("Content-Type") == "application/json"
```

là quá mong manh vì header có thể kèm tham số. Ngược lại, chỉ kiểm tra phần media type không thay thế việc kiểm soát encoding, tham số và schema theo hợp đồng. Ví dụ trên tập trung vào định dạng và thương lượng, không phải bộ validation hoàn chỉnh cho API công khai.

`jsonify()` thực hiện tuần tự hóa và tạo response JSON. `Response(..., mimetype="text/plain")` tạo response văn bản với thông tin charset do framework thiết lập. Không tạo chuỗi `str(dict)` rồi gọi nó là JSON.

Endpoint minh họa xử lý lỗi đầu vào trước khi chọn biểu diễn thành công. Vì thế một request vừa sai JSON vừa gửi `Accept: image/png` sẽ nhận lỗi đầu vào theo thứ tự đó. Định dạng lỗi cố định là lựa chọn thiết kế của ví dụ, không có nghĩa `application/problem+json` tự động khớp với mọi `Accept`. Client tích hợp cần biết hợp đồng lỗi này. Với `406`, ví dụ chủ động không gửi body để tránh chọn thêm một định dạng mà client đã từ chối.

Kịch bản đầu-cuối cụ thể là client gửi `{"name":"  Lan  "}` với `Content-Type: application/json` và `Accept: text/plain`. Server đọc object, kiểm tra `name`, bỏ khoảng trắng hai đầu và tạo body UTF-8 `Xin chào Lan!` kèm ký tự xuống dòng, status `200`, `Content-Type: text/plain; charset=utf-8` và `Vary: Accept`. Nếu đầu vào đổi thành `{"name":"   "}`, server dừng ở validation và trả `400` với `application/problem+json`; nó không trả một lời chào rỗng. Đây là nhánh biên của cùng một sản phẩm, không phải một endpoint khác.

### 5.2. Thử các trường hợp có kết quả khác nhau

Nhận văn bản dù gửi JSON:

```bash
curl -i http://127.0.0.1:5000/greet \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/plain' \
  --data '{"name":"Lan"}'
```

Kỳ vọng: `200`, `Content-Type: text/plain; charset=utf-8`, body có lời chào.

Ưu tiên JSON dù client cũng nhận văn bản:

```bash
curl -i http://127.0.0.1:5000/greet \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/plain;q=0.3, application/json;q=0.9' \
  --data '{"name":"Lan"}'
```

Kỳ vọng: `200`, `Content-Type: application/json`, body là JSON object có trường `message`.

Không có định dạng đầu ra phù hợp:

```bash
curl -i http://127.0.0.1:5000/greet \
  -H 'Content-Type: application/json' \
  -H 'Accept: image/png' \
  --data '{"name":"Lan"}'
```

Kỳ vọng: `406` và không có body.

Sai nhãn định dạng đầu vào:

```bash
curl -i http://127.0.0.1:5000/greet \
  -H 'Content-Type: text/plain' \
  -H 'Accept: application/json' \
  --data '{"name":"Lan"}'
```

Kỳ vọng: `415`, dù chuỗi body nhìn giống JSON. Hợp đồng của endpoint không cho phép client gửi JSON dưới bất kỳ nhãn nào.

Đúng nhãn nhưng sai cú pháp:

```bash
curl -i http://127.0.0.1:5000/greet \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"name":'
```

Kỳ vọng: `400`, không phải `415` hay `406`.

Lưu ý: `curl` thường tự gửi `Accept: */*`. Muốn kiểm tra đúng trường hợp **không có** header `Accept`, dùng `-H 'Accept:'` để yêu cầu curl bỏ header đó. Đừng nhầm một wildcard do công cụ gửi sẵn với việc ứng dụng đang xử lý header vắng mặt.

## 6. Client Python phải kiểm tra cả hai chiều

Khi gọi API bằng `requests`, tham số `json=` giúp tuần tự hóa dữ liệu và đặt `Content-Type` phù hợp. Nó không thay thế `Accept` nếu client cần ràng buộc kiểu response:

```python
import requests

response = requests.post(
    "http://127.0.0.1:5000/greet",
    json={"name": "Lan"},
    headers={"Accept": "application/json"},
    timeout=10,
)

response.raise_for_status()
media_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
if media_type != "application/json":
    raise ValueError(f"Định dạng response không như hợp đồng: {media_type!r}")

payload = response.json()
print(payload["message"])
```

Ví dụ chỉ tách phần media type của response đã biết hợp đồng; đây không phải bộ phân tích tổng quát cho mọi tham số HTTP.

`response.json()` cố phân tích body, không phải lời xác nhận server đã tuân thủ `Accept`. Một response HTML của proxy, một lỗi đăng nhập hay một body rỗng đều có thể khiến việc giải mã thất bại. Ngoài ra, `raise_for_status()` giúp phân biệt lỗi HTTP với lỗi giải mã dữ liệu. Trong client thực tế, hãy xử lý riêng các lỗi mạng, mã HTTP lỗi và response sai hợp đồng.

Nếu API cho phép lỗi dạng `application/problem+json`, client có thể đọc định dạng đó trong nhánh xử lý lỗi trước khi quyết định cách báo lỗi cho người dùng. Đừng coi mọi body lỗi là JSON thành công có cùng cấu trúc.

## 7. Vary và cache: cùng URL, khác biểu diễn

Giả sử `GET /products/42` trả JSON cho một ứng dụng di động và HTML cho trình duyệt. Nếu cache chỉ dùng URL để nhận diện response, nó có thể lưu HTML rồi trả HTML cho client đang cần JSON.

Khi response được chọn dựa trên `Accept`, server cần báo:

```http
Vary: Accept
```

Một cache tuân thủ HTTP sẽ xét giá trị `Accept` của request khi tìm response đã lưu phù hợp. Điều này không tự khiến response được phép cache: khả năng và thời hạn cache còn phụ thuộc phương thức, mã trạng thái và các header như `Cache-Control`.

Nếu một middleware khác đã thêm:

```http
Vary: Accept-Encoding
```

thì khi thêm thương lượng media type, kết quả cần giữ cả hai:

```http
Vary: Accept-Encoding, Accept
```

Gán đè toàn bộ header bằng `Vary: Accept` có thể làm mất điều kiện cache của lớp nén. Đó là lý do ví dụ dùng thao tác thêm giá trị vào `response.vary`.

Với nội dung cá nhân hóa, `Vary: Accept` không thay thế chính sách bảo vệ cache riêng tư. Khi dùng ETag cho nhiều biểu diễn, cũng phải bảo đảm cơ chế xác thực cache không coi hai chuỗi byte khác nhau là cùng một biểu diễn mạnh.

## 8. Những nhầm lẫn cần tránh khi xây dựng ứng dụng

### Content-Type không phải Content-Encoding

```http
Content-Type: application/json
Content-Encoding: gzip
```

Đây là JSON được nén bằng gzip, không phải “định dạng gzip thay cho JSON”. Tương ứng, `Accept-Encoding` thương lượng cách mã hóa nội dung như nén; `Accept` thương lượng media type. Charset lại là cách mã hóa ký tự thành byte. Ba khái niệm không thay thế nhau.

### Header không phải bằng chứng dữ liệu an toàn

`Content-Type` là thông tin do phía gửi cung cấp. Một tệp tự khai là ảnh không chắc là ảnh hợp lệ; JSON hợp lệ vẫn có thể chứa dữ liệu sai nghiệp vụ. Ứng dụng cần giới hạn kích thước, phân tích bằng công cụ phù hợp và xác thực cấu trúc sau khi giải mã.

Không tự động thử lần lượt JSON, biểu mẫu rồi văn bản cho đến khi có cách đọc được. Cách “đoán giúp” đó khiến hợp đồng khó kiểm thử và có thể làm các lớp trung gian hiểu request khác nhau.

### Không bọc lỗi bằng một Content-Type sai

Nếu server trả trang lỗi HTML nhưng vẫn gắn `application/json`, client sẽ gặp lỗi giải mã, che mất nguyên nhân gốc. Bộ xử lý lỗi của ứng dụng, proxy và cổng API cần có hành vi nhất quán với hợp đồng. Kiểm tra cả status, header và body khi gỡ lỗi; không chỉ nhìn dòng `200` hoặc chỉ nhìn payload.

Với tài nguyên phục vụ cho trình duyệt, khai báo đúng `Content-Type` và sử dụng `X-Content-Type-Options: nosniff` khi phù hợp giúp hạn chế một số kiểu suy đoán định dạng ngoài ý muốn. Header này không thay thế việc kiểm tra nội dung hay các biện pháp chống XSS.

### Không đồng nhất thương lượng với versioning

API có thể đặt thông tin phiên bản trong media type riêng hoặc tham số, nhưng chỉ đổi `Accept` không tự tạo ra một phiên bản API mới. Server vẫn phải có mã xử lý, schema, kiểm thử và quy tắc tương thích cho biểu diễn đó. Với một API nhỏ chỉ phục vụ JSON, một hợp đồng JSON rõ ràng thường tốt hơn cơ chế thương lượng nhiều kiểu nhưng không được triển khai đầy đủ.

## 9. Các ca kiểm tra giúp xác nhận hợp đồng

Khi tích hợp endpoint vào bộ kiểm thử, nên kiểm tra hành vi có thể quan sát thay vì chỉ xác nhận rằng hàm Python không phát sinh ngoại lệ:

| Content-Type request | Accept request | Body | Kết quả của ví dụ |
| --- | --- | --- | --- |
| `application/json` | Không có | JSON hợp lệ | `200`, JSON mặc định |
| `application/json` | `text/plain` | JSON hợp lệ | `200`, văn bản thuần |
| `application/json` | `*/*` | JSON hợp lệ | `200`, định dạng theo ưu tiên server |
| `application/json` | `text/plain;q=0, */*;q=1` | JSON hợp lệ | `200`, JSON, không phải văn bản |
| `application/json` | `application/json;q=0, text/plain;q=0` | JSON hợp lệ | `406`, không có body |
| `application/json` | `image/png` | JSON hợp lệ | `406`, không có body |
| `text/plain` | `application/json` | Chuỗi trông giống JSON | `415`, lỗi định dạng đầu vào |
| `application/json` | `application/json` | JSON bị cắt cụt | `400`, lỗi cú pháp |
| `application/json` | `application/json` | `null` hoặc một mảng | `400`, sai cấu trúc endpoint yêu cầu |

Trong các ca thành công, hãy xác nhận `Content-Type` tương ứng với body và `Vary` chứa `Accept`. So sánh media type theo thành phần đã phân tích thay vì buộc cả chuỗi header phải giống tuyệt đối về khoảng trắng hay thứ tự tham số.

Điểm cốt lõi là duy trì ba cam kết riêng: **đọc đúng định dạng đã chấp nhận, chọn đúng biểu diễn có thể cung cấp, và mô tả trung thực các byte được trả về**. Khi ba cam kết này rõ ràng, API Python dễ tích hợp, dễ kiểm thử và ít gây bất ngờ hơn khi đặt sau proxy hoặc cache.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Dựa vào `Accept: application/json` để gọi bộ đọc JSON cho body request. | Nhầm yêu cầu đầu ra với nhãn đầu vào; body biểu mẫu có thể bị đưa nhầm cho bộ giải mã JSON. | Chọn bộ đọc theo `Content-Type` được endpoint hỗ trợ; dùng `Accept` riêng để chọn response. Với endpoint mẫu, `text/plain` đầu vào phải đi vào nhánh `415`. |
| So sánh toàn chuỗi header bằng `Content-Type == "text/plain"`. | Tham số hợp lệ như `charset=utf-8` khiến phép so sánh sai, dù media type vẫn là văn bản thuần. | Dùng thuộc tính đã phân tích như `request.mimetype`, sau đó kiểm tra tham số theo hợp đồng. Không xóa tham số trước khi bộ đọc cần dùng chúng. |
| Chọn `text/plain` từ `Accept: text/plain;q=0, */*;q=1`. | Lấy wildcard có q cao nhất và bỏ qua mục cụ thể; server gửi đúng biểu diễn client đã từ chối. | Tính q có hiệu lực cho từng ứng viên bằng mục khớp cụ thể nhất; dùng bộ thương lượng của framework và thêm ca kiểm thử này. JSON được phép, văn bản thì không. |
| Gửi `str({"message": "ok"})` nhưng gắn `application/json`. | Biểu diễn Python có thể dùng dấu nháy đơn, không phải JSON; client báo lỗi giải mã dù status thành công. | Dùng `jsonify(message="ok")` hoặc bộ tuần tự hóa JSON chuẩn rồi kiểm tra body bằng bộ giải mã JSON. |
| Tự gắn `multipart/form-data` khi thư viện tạo body tải tệp. | Header có thể thiếu hoặc lệch boundary; server không phân tách được các phần. | Để `requests` với `files=` hoặc trình duyệt với `FormData` tự tạo header và body đồng bộ; không ghi đè header multipart thủ công. |
| Gán `response.headers["Vary"] = "Accept"` trong middleware cuối. | Làm mất `Accept-Encoding` đã có, khiến cache phân biệt thiếu biến thể nén. | Thêm bằng `response.vary.add("Accept")` và kiểm tra tập giá trị cuối cùng chứa cả hai tên header. |
| Luôn gọi `response.json()` mà không kiểm tra status và định dạng. | Trang HTML lỗi của proxy hoặc body `406` rỗng làm phát sinh lỗi giải mã, che mất lỗi HTTP ban đầu. | Kiểm tra status, xử lý định dạng lỗi đã công bố ở nhánh lỗi; chỉ giải mã body thành công sau khi xác nhận media type theo hợp đồng. |

## Bài thực hành

### Bài 1. Hai chiều định dạng của một request

Endpoint `POST /reverse` chỉ nhận `application/json` với object có trường `text` là chuỗi; response thành công chỉ có `text/plain` UTF-8. Client cần gửi chuỗi `Hanoi` và nhận `ionaH` kèm một ký tự xuống dòng.

Yêu cầu: viết request HTTP gồm method, đường dẫn, `Host`, hai header định dạng cần thiết và body. Viết status, `Content-Type` và body của response thành công; giải thích vì sao hai header request không bắt buộc giống nhau. Có thể bỏ qua các header truyền tải như `Content-Length` trong bản mô tả.

### Bài 2. Chọn biểu diễn khi có wildcard và từ chối rõ ràng

Endpoint `GET /status` tạo được hai biểu diễn theo thứ tự ưu tiên server: `application/json`, `text/plain`. Endpoint áp dụng `Accept` nghiêm ngặt; không có biểu diễn phù hợp thì trả `406` rỗng. Xét độc lập ba request, không có lỗi đầu vào:

1. `Accept: text/*;q=0.9, text/plain;q=0.2, application/json;q=0.6`
2. `Accept: application/json;q=0, */*;q=0.5`
3. `Accept: application/json;q=0, text/plain;q=0`

Yêu cầu: lập bảng q có hiệu lực của từng ứng viên, media type được chọn và status của mỗi request. Nêu mục header nào quyết định q, không chỉ đoán theo thứ tự xuất hiện.

### Bài 3. Ma trận lỗi cho endpoint tính tổng

Endpoint `POST /sum` chỉ nhận `application/json` UTF-8 và object gồm `left`, `right` là số nguyên, không nhận boolean thay cho số nguyên. Thành công trả JSON `{"total": giá_trị_tổng}`. Kiểm tra theo thứ tự: media type đầu vào, cú pháp JSON, cấu trúc dữ liệu, rồi `Accept` cho đầu ra thành công duy nhất là `application/json`. Lỗi đầu vào cố định dùng `application/problem+json` với `status` và `detail`; không thương lượng lỗi. Nếu chỉ đầu ra không phù hợp thì trả `406` rỗng, không có `Content-Type`.

| Ca | Content-Type | Accept | Body |
| --- | --- | --- | --- |
| A | `text/plain` | `image/png` | `{"left":2,"right":3}` |
| B | `application/json` | `image/png` | `{"left":2,` |
| C | `application/json` | `application/json` | `{"left":true,"right":3}` |
| D | `application/json` | `text/plain` | `{"left":2,"right":3}` |
| E | `application/json` | `application/json` | `{"left":2,"right":3}` |

Yêu cầu: tạo bảng kiểm thử cho đủ năm ca gồm status, media type response hoặc ghi rõ không có, và nội dung/assertion body cần kiểm tra. Giải thích cách loại boolean nếu kiểm tra số nguyên trong Python. Đây là hợp đồng độc lập, không mặc định lấy mọi quy tắc của `/greet`.

### Bài 4. Thiết kế biến thể có cache

Tài nguyên công khai `GET /items/7` có dữ liệu `id=7`, `name="Bút"`, không cá nhân hóa. Server hỗ trợ JSON `{"id":7,"name":"Bút"}` và HTML `<p>Bút</p>`, mặc định JSON khi thiếu `Accept`, áp dụng nghiêm ngặt khi có header. Các response `200` được cache công khai trong 60 giây. Middleware nén có thể thêm `Vary: Accept-Encoding`. ETag mạnh cho JSON là `"item-7-json-v1"`, cho HTML là `"item-7-html-v1"`; nếu nén làm đổi byte thì tầng nén phải tạo validator phù hợp hoặc chuyển sang ETag yếu theo chính sách đã chọn.

Yêu cầu: thiết kế bảng kết quả cho request có `Accept: application/json`, `Accept: text/html`, thiếu `Accept` và `Accept: image/png`. Với từng ca, nêu status, body, `Content-Type`, `Vary` và chính sách cache. Viết ba bước kiểm thử để chứng minh cache không trả HTML cho client yêu cầu JSON và validator không lẫn hai biểu diễn. Không cần triển khai một cache thật.

## Câu hỏi tự kiểm tra

1. Một request gửi JSON nhưng yêu cầu nhận văn bản thuần có mâu thuẫn không? Header nào mô tả từng chiều?
2. `Content-Type: application/json` cùng `Content-Encoding: gzip` mô tả một hay hai lớp? `Accept-Encoding` có thay thế được `Accept` không?
3. Tại sao không thể luôn lấy mục có q cao nhất trong toàn bộ `Accept` làm kết quả?
4. Không có `Accept` khác gì với `Accept: image/png` khi endpoint chỉ trả JSON và áp dụng thương lượng nghiêm ngặt?
5. Một endpoint gọi bộ giải mã JSON thành công cho `application/problem+json` có đủ để tuyên bố hỗ trợ mọi media type `+json` không? Vì sao?
6. `Vary: Accept` có tự cho phép cache lưu response riêng tư hay tự đặt thời hạn cache không? Cần kiểm tra thêm điều gì?

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

### Bài 1

Request mô tả đúng hai chiều:

```http
POST /reverse HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: text/plain

{"text":"Hanoi"}
```

Response thành công có status `200 OK`, `Content-Type: text/plain; charset=utf-8`; body là `ionaH` theo sau bởi ký tự xuống dòng. `Content-Type` của request mô tả JSON đầu vào, còn `Accept` chọn văn bản đầu ra, nên hai giá trị khác nhau vẫn đúng hợp đồng.

### Bài 2

| Request | q của JSON | q của văn bản | Lựa chọn / status |
| --- | --- | --- | --- |
| 1 | `0.6`, từ mục `application/json` | `0.2`, từ mục `text/plain` cụ thể hơn `text/*` | JSON, `200` |
| 2 | `0`, từ mục `application/json` cụ thể hơn `*/*` | `0.5`, từ `*/*` | Văn bản, `200` |
| 3 | `0`, từ `application/json` | `0`, từ `text/plain` | Không có lựa chọn, `406` rỗng |

Độ cụ thể xác định q cho từng ứng viên trước khi so sánh các ứng viên. Thứ tự ưu tiên của server không cứu được một ứng viên có q bằng 0 và chỉ cần dùng khi còn nhiều lựa chọn ngang điểm.

### Bài 3

| Ca | Status | Media type response | Body / assertion cần kiểm tra |
| --- | --- | --- | --- |
| A | `415` | `application/problem+json` | Object lỗi có `status=415`, `detail` nói đầu vào chỉ nhận JSON; không thực hiện tính tổng. |
| B | `400` | `application/problem+json` | Object lỗi có `status=400`, `detail` mô tả JSON sai cú pháp; không đổi thành `406`. |
| C | `400` | `application/problem+json` | Object lỗi có `status=400`, `detail` yêu cầu `left` và `right` là số nguyên không phải boolean. |
| D | `406` | Không có | Body rỗng; tuyệt đối không trả JSON tổng thành công dưới nhãn văn bản. |
| E | `200` | `application/json` | Giải mã thành object có `total == 5`, không chỉ so khớp khoảng trắng của chuỗi JSON. |

Trong Python, `bool` là lớp con của `int`, nên riêng `isinstance(value, int)` sẽ nhận cả `True`. Có thể dùng `type(value) is int` trong hợp đồng này, hoặc kết hợp kiểm tra `isinstance(value, int)` với `not isinstance(value, bool)`. A và B dừng trước bước chọn đầu ra theo đúng thứ tự đề bài; lỗi cố định có định dạng riêng là một quyết định hợp đồng, không phải bằng chứng client đã chấp nhận media type lỗi.

### Bài 4

| Accept | Status / body | Content-Type | Vary | Cache-Control |
| --- | --- | --- | --- | --- |
| `application/json` | `200`, object JSON đã cho | `application/json` | Chứa `Accept` và giữ `Accept-Encoding` nếu middleware thêm | `public, max-age=60` |
| `text/html` | `200`, `<p>Bút</p>` | `text/html; charset=utf-8` | Như trên | `public, max-age=60` |
| Không có | `200`, object JSON mặc định | `application/json` | Như trên, dù chọn mặc định vẫn phụ thuộc `Accept` | `public, max-age=60` |
| `image/png` | `406`, body rỗng | Không có | Chứa `Accept` và giữ giá trị do middleware thêm | Chọn `no-store` cho nhánh lỗi để không lưu lỗi thương lượng |

Chính sách `no-store` cho `406` là lựa chọn thiết kế của lời giải, không phải một yêu cầu chung cho mọi `406` của HTTP. Ba bước kiểm thử:

1. Gửi yêu cầu HTML để làm ấm cache, rồi gửi yêu cầu JSON cùng URL. Xác nhận hai response lần lượt có body và `Content-Type` tương ứng, không chỉ xác nhận status `200`.
2. Gửi lại từng loại trong thời gian còn fresh; kiểm tra cache chỉ dùng lại response có giá trị `Accept` phù hợp. Header `Vary` sau middleware phải còn cả điều kiện theo định dạng và theo nén khi có nén.
3. Với cùng chế độ truyền không nén, gửi `If-None-Match: "item-7-html-v1"` nhưng yêu cầu JSON. ETag HTML không được khiến biểu diễn JSON nhận `304`; ETag JSON phải khác, vì byte khác nhau. Sau đó kiểm tra `If-None-Match` đúng ETag JSON có thể nhận `304` theo điều kiện cache. Nếu bật nén, kiểm tra thêm chính sách validator đã công bố cho byte nén.

`Vary` giúp chọn biến thể; `Cache-Control` quy định khả năng và thời hạn lưu; ETag dùng cho xác thực có điều kiện. Ba cơ chế có vai trò khác nhau và phải phối hợp, không dùng một cơ chế để thay thế cả hai cơ chế còn lại.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Không mâu thuẫn. `Content-Type: application/json` mô tả body request, `Accept: text/plain` mô tả biểu diễn client muốn nhận; server cần có khả năng trả văn bản để đáp ứng.
2. Đây là hai lớp: dữ liệu có media type JSON, sau đó được mã hóa nội dung bằng gzip. `Accept-Encoding` chọn kiểu mã hóa nội dung như gzip, còn `Accept` chọn media type, nên không thay thế nhau.
3. Một mục cụ thể hơn có thể giảm q hoặc từ chối hẳn một ứng viên dù wildcard có q cao. Ví dụ `text/plain;q=0, */*;q=1` không cho phép chọn văn bản thuần; phải xác định q của từng ứng viên trước.
4. Thiếu `Accept` không đặt giới hạn từ header này nên server có thể chọn JSON mặc định. `image/png` là giới hạn rõ ràng mà server không đáp ứng được; theo chính sách nghiêm ngặt phải trả `406` thay vì lặng lẽ trả JSON.
5. Không. Bộ giải mã chỉ xác nhận cú pháp JSON đọc được; từng media type có thể quy định schema và ngữ nghĩa khác. Endpoint phải công bố và xác thực đúng hợp đồng mà nó nhận.
6. Không. `Vary` chỉ thêm điều kiện khớp request khi dùng lại biến thể đã lưu; cần xem `Cache-Control`, phương thức, status và các điều kiện cache khác. Nội dung riêng tư còn cần chính sách bảo vệ phù hợp, không chỉ phân biệt JSON và HTML.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng liệt kê riêng media type đầu vào, đầu ra thành công và đầu ra lỗi; không suy từ `Accept` ra kiểu body request.
- [ ] Request có media type không hỗ trợ được kiểm tra bằng một ca `415`; JSON hỏng với nhãn đúng được kiểm tra bằng một ca `400`.
- [ ] Validation phát hiện object sai cấu trúc, thiếu trường và chuỗi chỉ có khoảng trắng theo yêu cầu endpoint.
- [ ] Thiếu `Accept` và `Accept: */*` đều có kết quả được công bố, không nhầm với header bị công cụ tự thêm.
- [ ] Ca wildcard kết hợp mục cụ thể `q=0` không bao giờ chọn biểu diễn đã bị từ chối.
- [ ] Không có ứng viên phù hợp đi vào nhánh `406` đã định nghĩa; nếu body rỗng thì không gắn nhãn JSON tùy ý.
- [ ] Mỗi response thành công có `Content-Type` khớp body thực tế; văn bản tiếng Việt được giải mã UTF-8 đúng dấu.
- [ ] Response có thương lượng giữ `Vary: Accept` cùng các giá trị đã có như `Accept-Encoding`, kể cả ở nhánh mặc định cần phân biệt cache.
- [ ] Client có timeout, xử lý status lỗi và kiểm tra media type trước khi giải mã theo schema thành công.
- [ ] Cấu hình triển khai đặt giới hạn kích thước body, kiểm tra nội dung sau giải mã và không dựa vào nhãn `Content-Type` để kết luận dữ liệu an toàn.
- [ ] Kiểm thử qua proxy hoặc cache xác nhận không lẫn biến thể, không gắn `application/json` cho trang lỗi HTML và không dùng chung ETag mạnh cho byte khác nhau.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra cứu media type, `Content-Type`, `Accept`, `Vary` và ngữ nghĩa các mã `400`, `406`, `415`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Tra cứu cách cache chọn response theo `Vary`, điều kiện dùng lại và các chỉ thị `Cache-Control`.
- [RFC 8259 — The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): Tra cứu yêu cầu encoding của JSON và đăng ký media type `application/json`, bao gồm lưu ý về tham số charset.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): Tra cứu cấu trúc lỗi `type`, `title`, `status`, `detail` và media type `application/problem+json`.
- [Flask — API](https://flask.palletsprojects.com/en/stable/api/): Tra cứu `Request.get_json`, thuộc tính request, `jsonify` và cách tạo `Response` trong ví dụ.
- [Werkzeug — Data Structures](https://werkzeug.palletsprojects.com/en/stable/datastructures/): Tra cứu `MIMEAccept`, `best_match` và cấu trúc quản lý tập giá trị header như `Vary`.
