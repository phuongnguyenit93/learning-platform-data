# Gửi tham số, JSON, biểu mẫu, header và thông tin xác thực theo hợp đồng tích hợp

> **Trọng tâm bài học:** Chuyển hợp đồng tích hợp thành yêu cầu HTTP có đúng vị trí tham số, kiểu dữ liệu, định dạng body và cơ chế xác thực. **Nguyên tắc cốt lõi:** Kiểm chứng yêu cầu đã chuẩn bị và phản hồi theo từng endpoint; không dùng header để che một body sai hoặc để thông tin xác thực đi đến đích ngoài cấu hình được duyệt.

## Mục tiêu học tập

- Phân biệt path, query, JSON, biểu mẫu URL-encoded và multipart theo hợp đồng endpoint.
- Dựng yêu cầu bằng `params=`, `json=`, `data=` và `files=` mà không làm mất kiểu, đơn vị hoặc khóa lặp.
- Lựa chọn header định dạng và một nguồn xác thực rõ ràng cho từng lời gọi.
- Kiểm chứng yêu cầu và phản hồi bằng dữ liệu giả, `PreparedRequest` và mock không gửi mạng.
- Xử lý đầu vào sai kiểu, phản hồi sai hợp đồng và lỗi quyền truy cập mà không làm lộ bí mật hoặc tự tăng quyền.

Một lời gọi HTTP đúng không chỉ là ghép URL rồi gửi một đối tượng Python. Máy chủ đối tác phân biệt rõ tham số nằm ở đường dẫn hay query, nội dung là JSON hay biểu mẫu, giá trị là số hay chuỗi, và thông tin xác thực được đặt ở đâu. Hai yêu cầu nhìn gần giống nhau trong mã nguồn có thể mang ý nghĩa hoàn toàn khác trên đường truyền.

Trong ứng dụng Python, nên đóng gói các quy tắc này ở lớp tích hợp thay vì để lệnh gọi API rải rác trong CLI, hàm xử lý HTTP hoặc tác vụ nền. Lớp tích hợp chuyển dữ liệu nội bộ sang đúng hợp đồng của đối tác, gắn thông tin xác thực phù hợp, rồi mới giao yêu cầu cho thư viện HTTP.

Bài học dùng thư viện `requests` để minh họa. Các miền kết thúc bằng `.invalid` là địa chỉ minh họa, không phải dịch vụ để thử gọi. Mọi mã truy cập, mã tham chiếu và dữ liệu trong ví dụ đều là giả. Các đoạn dựng yêu cầu bằng `prepare()` không gửi mạng; các hàm chứa `post()` chỉ gửi khi được ứng dụng gọi. Chỉ thay địa chỉ và dùng thông tin xác thực sau khi đã được phép truy cập môi trường đích.

## Từ hợp đồng tích hợp đến yêu cầu HTTP

Một hợp đồng tích hợp thường gồm tài liệu endpoint, đặc tả OpenAPI, lược đồ dữ liệu, hướng dẫn xác thực và các quy ước riêng của nhà cung cấp. Trước khi viết mã, cần xác định ít nhất:

| Thành phần | Câu hỏi phải trả lời | Ví dụ minh họa |
|---|---|---|
| Máy chủ và phiên bản | Môi trường thử nghiệm nào? Có tiền tố phiên bản không? | `https://shipping.example.invalid/v1` |
| Phương thức và đường dẫn | Thao tác là đọc, tạo hay cập nhật? | `POST /shipping-quotes` |
| Path parameter | Giá trị nào xác định tài nguyên trên đường dẫn? | `/shipping-quotes/{quote_id}` |
| Query parameter | Tên, kiểu và cách mã hóa bộ lọc là gì? | `include_tax=true` |
| Body | Có body không? Kiểu nội dung nào được chấp nhận? | `application/json` |
| Header | Có header bắt buộc hoặc thương lượng phiên bản không? | `Accept: application/json` |
| Xác thực | Dùng Bearer, Basic, API key hay cơ chế khác? | `Authorization: Bearer …` |
| Phản hồi | Mã thành công và dữ liệu trả về được cam kết là gì? | `201`, JSON chứa `quote_id` |

Không suy luận hợp đồng chỉ từ tên trường. `postal_code` nhìn như số nhưng thường cần giữ số 0 đầu nên phải là chuỗi. `amount` có thể là số tiền theo đơn vị nhỏ nhất, chuỗi thập phân hoặc một đối tượng có tiền tệ. `false`, `"false"`, `0`, `null` và không gửi trường là những giá trị khác nhau.

Luồng chuyển đổi nên nhìn thấy được trong thiết kế:

```mermaid
flowchart TD
    A["Dữ liệu ứng dụng"] --> B["Kiểm tra theo nghiệp vụ và hợp đồng"]
    B --> C{"Đầu vào hợp lệ?"}
    C -->|Không| D["Trả lỗi cục bộ, không gửi yêu cầu"]
    C -->|Có| E["Ánh xạ tên trường, kiểu và đơn vị"]
    E --> F["Dựng path, query, header, body và xác thực"]
    F --> G["Gửi HTTPS đến máy chủ được duyệt"]
    G --> H["Kiểm tra mã trạng thái và hợp đồng phản hồi"]
    H --> I{"Phản hồi hợp lệ?"}
    I -->|Có| J["Trả kết quả chuẩn hóa cho ứng dụng"]
    I -->|Không| K["Trả lỗi tích hợp đã làm sạch"]
```

### Hợp đồng giả định xuyên suốt bài

Giả sử một nhà cung cấp vận chuyển công bố hai thao tác sau. Đây là dữ kiện học tập, không phải mô tả một API thương mại có thật.

**Tra danh mục dịch vụ:**

```text
GET /v1/shipping-services
Authorization: Bearer <access-token>
Accept: application/json

Query:
- country_code: chuỗi bắt buộc, ví dụ VN
- active: tùy chọn, chỉ nhận chuỗi true hoặc false
- service_code: tùy chọn, được lặp nhiều lần
```

**Tạo báo giá:**

```text
POST /v1/shipping-quotes?include_tax=true
Authorization: Bearer <access-token>
Accept: application/json
Content-Type: application/json

Body:
- client_reference: chuỗi không rỗng
- destination.country_code: chuỗi, ví dụ VN
- destination.postal_code: chuỗi không rỗng
- weight_grams: số nguyên dương, đơn vị gram
- service_codes: mảng không rỗng gồm standard và/hoặc express

Thành công:
- HTTP 201
- Content-Type: application/json, có thể kèm charset
- quote_id: chuỗi không rỗng
- total_minor: số nguyên không âm
- currency: chuỗi VND
```

`include_tax` của thao tác tạo báo giá là query, còn `service_codes` là mảng trong JSON. Không chuyển vị trí của chúng chỉ vì lập trình viên thấy thuận tiện hơn.

## Gửi tham số đường dẫn và query

### Đường dẫn định danh tài nguyên, query bổ sung điều kiện

Trong `/shipping-quotes/{quote_id}`, giá trị `quote_id` là một đoạn đường dẫn. Với `GET /shipping-services?active=false`, `active` là query. Chúng không thay thế cho nhau nếu nhà cung cấp không công bố cả hai cách.

Khi ghép một giá trị vào đường dẫn, trước hết kiểm tra nó theo định dạng ID được công bố. Nếu ID là chuỗi cần mã hóa, mã hóa riêng đoạn đó, không mã hóa toàn bộ URL:

```python
from urllib.parse import quote

quote_id = "quote-demo-001"  # ID giả, đã được kiểm tra theo hợp đồng.
url = (
    "https://shipping.example.invalid/v1/shipping-quotes/"
    + quote(quote_id, safe="")
)
```

Không nhận nguyên URL từ dữ liệu nghiệp vụ để thay thế URL máy chủ đã cấu hình. Việc để người dùng tùy ý chọn đích có thể khiến ứng dụng gửi token hoặc dữ liệu đến nơi không được phép. Nếu hỗ trợ nhiều nhà cung cấp, ánh xạ mã nhà cung cấp sang các máy chủ được duyệt.

### Để thư viện mã hóa query

Không dùng nối chuỗi để tạo query từ dữ liệu:

```python
# Dễ sai khi giá trị chứa &, +, ?, khoảng trắng hoặc ký tự Unicode.
# url = base_url + "?search=" + search_text
```

Dùng `params` để thư viện xử lý ký tự đặc biệt. Danh sách các cặp giữ được khóa lặp:

```python
import requests

request = requests.Request(
    method="GET",
    url="https://shipping.example.invalid/v1/shipping-services",
    params=[
        ("country_code", "VN"),
        ("active", "false"),
        ("service_code", "standard"),
        ("service_code", "express"),
    ],
    headers={"Accept": "application/json"},
)
prepared = request.prepare()  # Chỉ dựng yêu cầu, chưa gửi mạng.
```

Ở đây chưa gắn xác thực vì đoạn mã chỉ minh họa query. Khi gửi thật, yêu cầu vẫn phải có Bearer token theo hợp đồng.

Không giả định mọi API đều dùng khóa lặp. Cùng một danh sách dịch vụ có thể được quy định theo các cách khác nhau:

| Quy ước của nhà cung cấp | Ví dụ query | Cách chuẩn bị |
|---|---|---|
| Lặp khóa | `service_code=standard&service_code=express` | Danh sách các cặp cùng khóa |
| Phân tách bằng dấu phẩy | `service_codes=standard,express` | Một giá trị đã nối theo quy định |
| Ký hiệu dấu ngoặc | `service_codes[]=standard&service_codes[]=express` | Khóa thực tế là `service_codes[]` |

Các dạng này không tự động tương đương. Trong OpenAPI, đọc thêm quy tắc `style` và `explode` của tham số, không chỉ nhìn kiểu `array`.

### Phân biệt bỏ qua, rỗng, sai và bằng không

`requests` thường bỏ các query parameter có giá trị `None`. Đó là hành vi thư viện, không phải một quy ước chung để biểu diễn `null` trong HTTP. Nếu hợp đồng muốn chuỗi `null`, phải gửi chuỗi đó một cách chủ động. Nếu muốn không có tham số, hãy loại nó khỏi dữ liệu đầu vào.

Không dùng điều kiện kiểm tra tính đúng để loại giá trị tùy chọn:

```python
# Sai nếu 0, False hoặc "" có ý nghĩa hợp lệ theo hợp đồng:
# params = {key: value for key, value in source.items() if value}

source = {"offset": 0, "search": None}
params = {key: value for key, value in source.items() if value is not None}
```

Với boolean, không dựa vào biểu diễn mặc định của Python nếu API yêu cầu chữ thường:

```python
include_tax = False
params = {"include_tax": "true" if include_tax else "false"}
```

Python phân biệt `False` với chuỗi `"false"`. Dùng `bool("false")` cho kết quả `True` vì đây là chuỗi không rỗng; vì vậy phải phân tích dữ liệu từ CLI hoặc biểu mẫu trước khi dựng yêu cầu, không ép kiểu boolean một cách mù quáng.

Không mã hóa URL hai lần. Nếu đã truyền giá trị thô vào `params`, đừng chạy `quote()` hoặc `urlencode()` lên chính giá trị ấy trước. Một ký tự `%` trong dữ liệu đã mã hóa có thể bị mã hóa tiếp và làm máy chủ nhận sai nội dung. Ngoại lệ chỉ áp dụng khi hợp đồng thật sự yêu cầu giá trị đã mã hóa như một phần dữ liệu.

## Gửi JSON đúng kiểu và đúng cấu trúc

### `json=` không giống `data=`

Với `requests`, dùng `json=payload` cho một đối tượng cần được tuần tự hóa thành JSON:

```python
import requests

payload = {
    "client_reference": "demo-order-001",
    "destination": {
        "country_code": "VN",
        "postal_code": "01234",  # Dữ liệu giả; giữ kiểu chuỗi.
    },
    "weight_grams": 750,
    "service_codes": ["standard", "express"],
}

prepared = requests.Request(
    method="POST",
    url="https://shipping.example.invalid/v1/shipping-quotes",
    params={"include_tax": "true"},
    json=payload,
    headers={"Accept": "application/json"},
).prepare()
```

Thư viện tuần tự hóa đối tượng và đặt `Content-Type: application/json` nếu không bị cấu hình khác ghi đè. Đừng tự gắn một `Content-Type` mâu thuẫn với nội dung do `json=` tạo ra.

Các cách gửi sau không tương đương:

| Mã | Body được chuẩn bị | Khi nên dùng |
|---|---|---|
| `json={"weight_grams": 750}` | Đối tượng JSON | Endpoint nhận JSON |
| `data={"weight_grams": 750}` | Biểu mẫu URL-encoded | Endpoint nhận biểu mẫu |
| `data=json.dumps(payload)` | Chuỗi body do ứng dụng chuẩn bị | Cần chủ động quản lý tuần tự hóa và header |
| `json=json.dumps(payload)` | Chuỗi JSON chứa văn bản JSON bên trong | Thường là lỗi tuần tự hóa hai lần |

Không truyền đồng thời `json=`, `data=` và `files=` để mong thư viện tự chọn “định dạng tốt nhất”. Chọn một định dạng theo hợp đồng; khi gửi multipart, dùng `data=` cho các trường và `files=` cho các phần tệp.

### Kiểu Python phải phù hợp kiểu JSON

| Ý nghĩa | Kiểu dữ liệu chuẩn bị | Ví dụ |
|---|---|---|
| Chuỗi định danh | `str` | `"01234"` |
| Số nguyên | `int` | `750` |
| Boolean JSON | `bool` | `True` được tuần tự hóa thành `true` |
| Mảng JSON | `list` | `["standard", "express"]` |
| Đối tượng lồng nhau | `dict` | `{"country_code": "VN"}` |
| Giá trị null | `None` | `{"note": None}` tạo `"note": null` |

Trong JSON, boolean không cần đổi thành chuỗi `"true"`. Quy tắc chuỗi chữ thường của query không có nghĩa là mọi boolean trong body cũng phải trở thành chuỗi.

Một số dữ liệu cần ánh xạ trước khi gửi:

- **Ngày giờ:** `datetime` không được tuần tự hóa trực tiếp bằng JSON mặc định. Nếu hợp đồng yêu cầu RFC 3339, hãy thống nhất múi giờ và biểu diễn theo yêu cầu; không gửi chuỗi ngày giờ phụ thuộc thiết lập vùng của máy.
- **Tiền:** không tự đổi `Decimal` thành `float` nếu hợp đồng cần độ chính xác thập phân. Chọn chuỗi thập phân hoặc số nguyên theo đơn vị nhỏ nhất đúng như tài liệu. Trong ví dụ này, `total_minor` là số nguyên; không suy rộng quy ước đó sang API khác.
- **Đơn vị đo:** `weight_grams=750` không tương đương `weight_grams=0.75`. Chuyển đơn vị một lần ở ranh giới tích hợp.
- **Giá trị không hữu hạn:** `NaN` và vô cực không phải số JSON hợp lệ theo chuẩn. Kiểm tra đầu vào thay vì dựa vào một trình tuần tự hóa có thể chấp nhận phần mở rộng.
- **Enum:** chỉ gửi đúng mã máy đã công bố, ví dụ `standard`, không gửi nhãn giao diện như `Giao tiêu chuẩn`.

Python coi `bool` là một lớp con của `int`. Nếu trường phải là số nguyên thực sự, kiểm tra `type(value) is int` hoặc chủ động loại boolean; chỉ dùng `isinstance(value, int)` sẽ chấp nhận cả `True`.

### Không gửi trường không đồng nghĩa gửi null

Với một API cập nhật hồ sơ giả định, hợp đồng có thể quy định:

```json
{}
```

nghĩa là không thay đổi ghi chú, còn:

```json
{"note": null}
```

nghĩa là xóa ghi chú. Một API khác có thể từ chối `null` hoàn toàn. Vì vậy không dùng một quy tắc toàn cục “xóa mọi trường `None`” cho mọi endpoint. Đối chiếu yêu cầu về trường bắt buộc, trường tùy chọn, khả năng nhận `null` và ý nghĩa của chuỗi rỗng cho từng thao tác.

Đừng đưa nguyên đối tượng cơ sở dữ liệu vào JSON. Lập danh sách trường được phép gửi giúp tránh làm lộ cột nội bộ, thông tin cá nhân không cần thiết hoặc trạng thái nghiệp vụ mà nhà cung cấp không nhận.

## Gửi biểu mẫu URL-encoded và multipart

### Biểu mẫu không phải JSON có header khác

Giả sử một endpoint kế thừa được tài liệu hóa riêng là nhận `application/x-www-form-urlencoded`:

```python
import requests

prepared = requests.Request(
    method="POST",
    url="https://legacy.example.invalid/v1/quote",
    data={
        "postal_code": "01234",
        "weight_grams": "750",
        "include_tax": "true",
    },
    headers={"Accept": "application/json"},
).prepare()
```

Với một mapping đưa vào `data=`, thư viện mã hóa các trường thành biểu mẫu và đặt kiểu nội dung tương ứng. Các trường dạng văn bản cần được chuyển sang biểu diễn mà endpoint công bố. Biểu mẫu không có kiểu số, boolean, mảng hay đối tượng lồng nhau giống JSON.

Không gửi `data={"destination": {"postal_code": "01234"}}` rồi mong máy chủ tự nhận được đối tượng lồng nhau. Nếu API quy định tên trường là `destination[postal_code]`, hãy dùng đúng tên đó; nếu không có quy ước, cần làm rõ hợp đồng. Không tự sáng tạo cách flatten đối tượng.

Biểu mẫu cũng có thể dùng khóa lặp:

```python
form_fields = [
    ("service_code", "standard"),
    ("service_code", "express"),
]
prepared = requests.Request(
    "POST",
    "https://legacy.example.invalid/v1/select-services",
    data=form_fields,
).prepare()
```

Cấu trúc phải do tài liệu endpoint quyết định. Đừng dùng một mapping có hai khóa trùng nhau vì Python chỉ giữ một giá trị cuối cho khóa đó.

### Multipart dành cho các phần có ranh giới riêng

Khi hợp đồng yêu cầu `multipart/form-data` để gửi tệp và trường văn bản, dùng `files=` cùng các trường `data=`:

```python
import requests


def prepare_document_upload(binary_file):
    # binary_file là tệp giả lập hoặc luồng nhị phân đã được người gọi cho phép đọc.
    # Việc prepare multipart sẽ đọc dữ liệu từ luồng để tạo body.
    return requests.Request(
        method="POST",
        url="https://documents.example.invalid/v1/documents",
        data={"document_type": "delivery-note"},
        files={
            "document": (
                "demo-delivery-note.pdf",
                binary_file,
                "application/pdf",
            )
        },
        headers={"Accept": "application/json"},
    ).prepare()
```

Không tự đặt `Content-Type: multipart/form-data` ở đây. Thư viện phải sinh cả `boundary` và dùng cùng boundary để phân tách các phần trong body. Thiếu hoặc sai boundary khiến máy chủ không phân tích được dữ liệu.

Tên phần `document`, tên tệp và kiểu nội dung của phần cũng thuộc hợp đồng. Chỉ gửi tệp được phép chia sẻ; đặt tên tệp trung tính để không vô tình tiết lộ đường dẫn hoặc thông tin riêng tư. Người gọi phải quản lý việc đóng luồng. Với tệp lớn, đánh giá cơ chế truyền và giới hạn bộ nhớ riêng, không mặc định coi cách chuẩn bị multipart này là streaming.

## Header mô tả yêu cầu, không sửa được body sai

Hai header thường bị nhầm nhất là:

```text
Content-Type: application/json
Accept: application/json
```

- `Content-Type` mô tả định dạng **body đang gửi**.
- `Accept` thể hiện định dạng **phản hồi mong nhận**.

Đặt `Accept: application/json` không biến `data=` thành JSON. Đặt `Content-Type: application/json` lên một biểu mẫu URL-encoded cũng không biến body đó thành đối tượng JSON.

Tên header không phân biệt chữ hoa/thường theo HTTP, nhưng ứng dụng vẫn nên dùng tên nhất quán để dễ đọc. Giá trị header, tên trường JSON và giá trị enum có quy tắc riêng; đừng tự đổi chữ hoa/thường của chúng.

Một số nguyên tắc thực dụng:

- Để thư viện quản lý `Host`, `Content-Length` và boundary multipart. Giá trị tự tính có thể sai sau khi body được mã hóa.
- Không đưa dữ liệu người dùng chưa kiểm tra vào header. Không cho phép ký tự xuống dòng trong các giá trị do ứng dụng xây dựng.
- Chỉ gửi header phiên bản, ngôn ngữ, tenant hoặc mã tương quan nếu endpoint có quy ước tương ứng. Một tenant ID đúng định dạng nhưng sai tài khoản vẫn có thể định tuyến dữ liệu sai.
- Dùng header đặc thù như `Idempotency-Key` chỉ khi nhà cung cấp công bố cách hỗ trợ, phạm vi và thời hạn hiệu lực. Một chuỗi ngẫu nhiên không tự làm thao tác trở nên an toàn để gửi lại.
- Không coi header là nơi “an toàn tuyệt đối” để đặt bí mật. Proxy, công cụ theo dõi và mã ghi log vẫn có thể thu thập header nếu không cấu hình che dữ liệu.

Với `requests.Session`, header mặc định của session có thể được kết hợp với header từng yêu cầu. Không dùng chung một session chứa thông tin tài khoản A cho lời gọi của tài khoản B. Cookie và xác thực ở session cũng cần được xem xét, không chỉ riêng mapping `headers` nhìn thấy tại điểm gọi.

## Gắn thông tin xác thực theo đúng cơ chế

Xác thực trả lời “ai đang gọi”; phân quyền quyết định người gọi có được thực hiện thao tác trên tài nguyên này hay không. Token có mặt trong yêu cầu chưa đủ bảo đảm quyền truy cập đúng tenant, đúng môi trường hoặc đúng phạm vi.

### Bearer token

Nếu hợp đồng yêu cầu Bearer, cấu trúc thông thường là:

```python
headers = {
    "Accept": "application/json",
    "Authorization": f"Bearer {access_token}",
}
```

Biến `access_token` phải chứa riêng token, không chứa cả tiền tố `Bearer `. Đừng bọc token bằng dấu nháy trong giá trị header hoặc nối thêm token vào URL. Không tự giải mã hoặc sửa nội dung token để tạo quyền mới; dùng nguyên giá trị do hệ thống cấp theo luồng được nhà cung cấp hỗ trợ.

Token nên lấy từ kho bí mật hoặc cấu hình vận hành phù hợp. Với một CLI đơn giản, có thể nhận token từ biến môi trường và kiểm tra sự hiện diện trước khi thực hiện thao tác:

```python
import os


def read_access_token() -> str:
    token = os.environ.get("SHIPPING_API_ACCESS_TOKEN")
    if not token or any(character.isspace() for character in token):
        raise RuntimeError("Thiếu hoặc sai định dạng cấu hình token vận chuyển")
    return token
```

Ví dụ yêu cầu token không chứa khoảng trắng. Trong triển khai thực tế, quy tắc chính xác theo nhà cung cấp. Không đưa giá trị sai vào thông báo lỗi. Biến môi trường không phải kho bí mật hoàn hảo: vẫn cần hạn chế quyền truy cập tiến trình, cấu hình CI và log chẩn đoán.

### API key

API key có thể được yêu cầu trong một header cụ thể, chẳng hạn:

```python
headers = {"X-API-Key": api_key}
```

Tên `X-API-Key` chỉ là ví dụ. Không tự chuyển thành `Authorization: Bearer <access-token>` nếu tài liệu không nói vậy. Một số API cũ bắt buộc key ở query; trường hợp đó cần che URL trong log, lịch sử và thông tin theo dõi, đồng thời kiểm tra xem nhà cung cấp có hỗ trợ cách truyền ít lộ lọt hơn không. Đừng thay đổi cơ chế xác thực mà chưa xác nhận khả năng hỗ trợ.

### HTTP Basic

Với endpoint thật sự công bố HTTP Basic, dùng cơ chế `auth=` của thư viện:

```python
import requests
from requests.auth import HTTPBasicAuth

prepared = requests.Request(
    method="GET",
    url="https://partner.example.invalid/v1/account",
    auth=HTTPBasicAuth(username, password),
    headers={"Accept": "application/json"},
).prepare()
```

`username` và `password` phải đến từ nguồn cấu hình đã được cấp quyền, không phải chuỗi thật viết vào mã. Basic dùng mã hóa biểu diễn Base64, không mã hóa bảo mật nội dung; vì vậy phải dùng HTTPS và bảo vệ credential như bí mật. Không đặt credential trong URL dạng `https://demo-user:demo-password@partner.example.invalid/v1/account` (cả hai giá trị ở đây đều giả).

### OAuth không đồng nghĩa gửi client secret đến mọi endpoint

Với OAuth, token endpoint và resource endpoint có nhiệm vụ khác nhau. Tùy luồng đã đăng ký, ứng dụng lấy hoặc làm mới access token theo hợp đồng, rồi dùng access token để gọi tài nguyên. Client secret, nếu loại ứng dụng đó có sử dụng, không được tự động gửi kèm mọi lời gọi nghiệp vụ.

Cách xác thực client ở token endpoint, `grant_type`, `scope`, thời hạn token và quy tắc refresh phải theo nhà cung cấp. Đừng suy ra một ví dụ `data=` là mẫu đúng cho tất cả token endpoint. CLI phân phối cho người dùng và ứng dụng máy chủ cũng có khả năng giữ bí mật khác nhau.

Khi gặp `401`, kiểm tra token hết hạn, sai môi trường hoặc sai cách truyền. Khi gặp `403`, xem xét quyền, scope và chính sách của nhà cung cấp; đây chỉ là hướng điều tra, không thay thế tài liệu lỗi cụ thể. Không gửi lại vô hạn và không đổi sang credential có quyền cao hơn để “cho chạy được”.

### Chọn một nguồn xác thực rõ ràng

Tránh đặt đồng thời `auth=`, header `Authorization` tự dựng và thông tin xác thực mặc định của session. Thư viện có thể ghi đè header trong quá trình chuẩn bị yêu cầu. Với `requests`, tệp cấu hình xác thực và thiết lập môi trường cũng có thể ảnh hưởng nếu được cho phép. Lớp tích hợp phải chủ động chọn cách xác thực và kiểm soát cấu hình session thay vì trông chờ thứ tự ghi đè tình cờ.

Không tắt kiểm tra chứng chỉ TLS bằng `verify=False` để xử lý lỗi kết nối. Hãy sửa cấu hình chứng chỉ, máy chủ hoặc chuỗi tin cậy theo môi trường được phép. Khi có chuyển hướng, không tự chuyển tiếp bí mật sang host khác; với API không công bố chuyển hướng, có thể tắt tự đi theo redirect và xử lý như sai hợp đồng.

## Ví dụ hoàn chỉnh: đóng gói một thao tác tích hợp trong Python

Một CLI cần báo giá cho đơn giả `demo-order-001`, đích `VN`, mã bưu chính `01234`, khối lượng `750` gram, hai dịch vụ `standard` và `express`, có thuế. Ví dụ dưới đây áp dụng đúng hợp đồng tạo báo giá đã nêu, dùng một session riêng cho nhà cung cấp và xác thực Bearer tường minh. Hàm không tự chạy khi được định nghĩa; phần kiểm chứng tiếp theo chỉ gọi hàm bên trong mock chặn gửi mạng.

Trong ví dụ, `trust_env=False` ngăn session tự lấy proxy và xác thực từ môi trường của máy. Đây là lựa chọn minh họa để cấu hình không bị ngầm thay đổi. Nếu hạ tầng cần proxy hoặc CA nội bộ, hãy cấu hình tường minh theo chính sách triển khai thay vì sao chép lựa chọn này một cách máy móc.

```python
from typing import Any

import requests


class ShippingIntegrationError(RuntimeError):
    pass


def create_shipping_quote(
    *,
    access_token: str,
    client_reference: str,
    postal_code: str,
    weight_grams: int,
    service_codes: list[str],
    include_tax: bool = True,
) -> dict[str, Any]:
    if not isinstance(access_token, str) or not access_token:
        raise ValueError("Token không hợp lệ")
    if any(character.isspace() for character in access_token):
        raise ValueError("Token không hợp lệ")
    if not isinstance(client_reference, str) or not client_reference.strip():
        raise ValueError("client_reference phải là chuỗi không rỗng")
    if not isinstance(postal_code, str) or not postal_code.strip():
        raise ValueError("postal_code phải là chuỗi không rỗng")
    if type(weight_grams) is not int or weight_grams <= 0:
        raise ValueError("weight_grams phải là số nguyên dương")
    if type(include_tax) is not bool:
        raise ValueError("include_tax phải là boolean")
    if not isinstance(service_codes, list) or not service_codes:
        raise ValueError("service_codes phải là mảng không rỗng")
    if any(
        not isinstance(code, str) or code not in {"standard", "express"}
        for code in service_codes
    ):
        raise ValueError("service_codes chứa mã không được hỗ trợ")

    payload = {
        "client_reference": client_reference,
        "destination": {
            "country_code": "VN",
            "postal_code": postal_code,
        },
        "weight_grams": weight_grams,
        "service_codes": list(service_codes),
    }
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}",
    }
    params = {"include_tax": "true" if include_tax else "false"}

    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.post(
                "https://shipping.example.invalid/v1/shipping-quotes",
                params=params,
                json=payload,
                headers=headers,
                timeout=(3.05, 15),
                allow_redirects=False,
            ) as response:
                if response.status_code != 201:
                    raise ShippingIntegrationError(
                        f"API báo giá trả mã không mong đợi: {response.status_code}"
                    )

                media_type = response.headers.get("Content-Type", "")
                media_type = media_type.split(";", 1)[0].strip().lower()
                if media_type != "application/json":
                    raise ShippingIntegrationError(
                        "API báo giá không trả định dạng JSON đã cam kết"
                    )

                try:
                    result = response.json()
                except ValueError:
                    raise ShippingIntegrationError(
                        "API báo giá trả JSON không hợp lệ"
                    ) from None

                if not isinstance(result, dict):
                    raise ShippingIntegrationError("Sai cấu trúc phản hồi báo giá")
                quote_id = result.get("quote_id")
                total_minor = result.get("total_minor")
                if not isinstance(quote_id, str) or not quote_id.strip():
                    raise ShippingIntegrationError("Thiếu mã báo giá hợp lệ")
                if type(total_minor) is not int or total_minor < 0:
                    raise ShippingIntegrationError("Sai kiểu hoặc giá trị số tiền")
                if result.get("currency") != "VND":
                    raise ShippingIntegrationError("Sai tiền tệ theo hợp đồng")

                return {
                    "quote_id": quote_id,
                    "total_minor": total_minor,
                    "currency": "VND",
                }
    except requests.RequestException:
        # Không đưa URL, token hoặc response body vào thông báo trả cho người gọi.
        raise ShippingIntegrationError(
            "Không thể hoàn tất yêu cầu tới API báo giá"
        ) from None
```

Những quyết định quan trọng trong đoạn mã:

- URL cố định giúp không gửi Bearer token tới một đích do dữ liệu đầu vào tự chọn.
- Query, body và xác thực được xây dựng riêng, không trộn vào một mapping chung.
- `postal_code` giữ nguyên kiểu chuỗi; `weight_grams` không nhận boolean.
- `timeout=(3.05, 15)` lần lượt đặt timeout kết nối và timeout đọc. Đây không phải giới hạn tổng thời gian toàn bộ thao tác; cần chọn giá trị thực tế theo SLA của ứng dụng và đối tác.
- Phản hồi `201` được đối chiếu với hợp đồng. `response.json()` chỉ phân tích JSON, không chứng minh nghiệp vụ đã thành công hoặc schema đã đúng.
- Hàm chỉ trả các trường mà lớp ứng dụng cần, không chuyển tiếp toàn bộ phản hồi của đối tác.
- Hàm không tự thử lại yêu cầu tạo báo giá. Nếu kết nối lỗi sau khi gửi, chưa thể kết luận máy chủ chưa thực hiện thao tác. Chỉ thiết kế retry khi đã rõ tính lặp an toàn hoặc cơ chế idempotency được công bố.

Việc tạo session riêng cho từng lời gọi giúp ví dụ tự chứa nhưng không tối ưu tái sử dụng kết nối. Ứng dụng thực tế có thể quản lý vòng đời client ở lớp tích hợp, đồng thời bảo đảm không lẫn token, cookie và tenant giữa các người dùng. Trong một dịch vụ ASGI, lời gọi `requests` là đồng bộ; nếu đường xử lý cần HTTP bất đồng bộ, hãy chọn client bất đồng bộ phù hợp thay vì chặn event loop. Các quy tắc về hợp đồng dữ liệu vẫn giữ nguyên.

### Chạy kịch bản đầu-cuối bằng mock, không gọi API

Trong môi trường Python đã có `requests`, đặt khối dưới đây ngay sau định nghĩa hàm. Mock thay `Session.send`, nên phần chuẩn bị query, JSON và header của thư viện vẫn diễn ra nhưng không có kết nối ra ngoài. Credential `demo-token-not-valid` chỉ là chuỗi giả trong fixture; không thay bằng bí mật thật.

```python
import json
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


def fake_send(prepared, **send_options):
    target = urlsplit(prepared.url)
    assert prepared.method == "POST"
    assert target.scheme == "https"
    assert target.netloc == "shipping.example.invalid"
    assert target.path == "/v1/shipping-quotes"
    assert parse_qs(target.query) == {"include_tax": ["true"]}
    assert prepared.headers["Authorization"] == "Bearer demo-token-not-valid"
    assert prepared.headers["Accept"] == "application/json"
    assert prepared.headers["Content-Type"] == "application/json"
    assert send_options["allow_redirects"] is False
    assert json.loads(prepared.body) == {
        "client_reference": "demo-order-001",
        "destination": {"country_code": "VN", "postal_code": "01234"},
        "weight_grams": 750,
        "service_codes": ["standard", "express"],
    }
    response = requests.Response()
    response.status_code = 201
    response.headers["Content-Type"] = "application/json; charset=utf-8"
    response._content = (
        b'{"quote_id":"quote-demo-001","total_minor":30000,"currency":"VND"}'
    )
    response._content_consumed = True  # Fixture đã có toàn bộ body trong bộ nhớ.
    response.request = prepared
    response.url = prepared.url
    return response


demo_input = {
    "access_token": "demo-token-not-valid",
    "client_reference": "demo-order-001",
    "postal_code": "01234",
    "weight_grams": 750,
    "service_codes": ["standard", "express"],
    "include_tax": True,
}
with patch.object(requests.Session, "send", side_effect=fake_send) as send:
    result = create_shipping_quote(**demo_input)
    assert send.call_count == 1
    assert result == {
        "quote_id": "quote-demo-001",
        "total_minor": 30000,
        "currency": "VND",
    }
    print(result)  # Chỉ in kết quả giả đã chuẩn hóa, không in request.


def invalid_send(prepared, **send_options):
    response = fake_send(prepared, **send_options)
    response._content = (
        b'{"quote_id":"quote-demo-001","total_minor":true,"currency":"VND"}'
    )
    return response


with patch.object(requests.Session, "send", side_effect=invalid_send) as send:
    try:
        create_shipping_quote(**demo_input)
    except ShippingIntegrationError as error:
        assert str(error) == "Sai kiểu hoặc giá trị số tiền"
    else:
        raise AssertionError("Phải từ chối total_minor dạng boolean")
    assert send.call_count == 1
```

Sản phẩm đầu ra của nhánh thành công là `{'quote_id': 'quote-demo-001', 'total_minor': 30000, 'currency': 'VND'}`. Số tiền là fixture để kiểm tra hợp đồng, không phải bảng giá vận chuyển. Nhánh biên trả `201` và JSON hợp lệ nhưng `total_minor=true`; hàm vẫn từ chối vì boolean không phải số nguyên tiền tệ theo hợp đồng. Mock chỉ xác nhận logic cục bộ, chưa chứng minh khả năng tương thích với sandbox của nhà cung cấp.

## Kiểm tra yêu cầu trước khi gửi mà không lộ bí mật

Chuẩn bị được một `PreparedRequest` giúp phân biệt “ứng dụng nghĩ đã gửi gì” với “thư viện thực sự tạo body gì”. Tuy nhiên đối tượng này có thể chứa đầy đủ token, cookie và dữ liệu cá nhân. Không `print(prepared.headers)` hoặc dump toàn bộ yêu cầu vào log.

Một kiểm tra cục bộ có thể dùng dữ liệu giả, không xác thực và không mạng:

```python
import json
from urllib.parse import parse_qs, urlsplit

import requests

prepared = requests.Request(
    method="POST",
    url="https://shipping.example.invalid/v1/shipping-quotes",
    params={"include_tax": "false"},
    json={
        "client_reference": "demo-order-001",
        "destination": {"country_code": "VN", "postal_code": "01234"},
        "weight_grams": 750,
        "service_codes": ["standard"],
    },
    headers={"Accept": "application/json"},
).prepare()

assert prepared.method == "POST"
assert parse_qs(urlsplit(prepared.url).query) == {"include_tax": ["false"]}
assert prepared.headers["Content-Type"] == "application/json"
body = json.loads(prepared.body)
assert body["destination"]["postal_code"] == "01234"
assert type(body["weight_grams"]) is int
assert body["service_codes"] == ["standard"]
```

Các kiểm tra này chứng minh một số thuộc tính của yêu cầu, không chứng minh API đích sẽ chấp nhận nó. Sau đó mới kiểm thử ở sandbox được cấp phép, với dữ liệu và credential của sandbox. Không dùng credential sản xuất trong tệp fixture hoặc ghi lại request thật thành mẫu kiểm thử chưa được làm sạch.

Khi cần log vận hành, ưu tiên mã thao tác, tên nhà cung cấp, phương thức, mẫu đường dẫn, mã trạng thái và thời gian xử lý. Ví dụ ghi mẫu `/v1/shipping-quotes/{quote_id}` thay vì URL chứa dữ liệu thực. Che `Authorization`, `Cookie`, API key và các trường nhạy cảm trong cả request lẫn response. Mã tương quan do đối tác trả về cũng chỉ ghi khi định dạng và chính sách cho phép; không ghi tùy tiện mọi header.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `400` hoặc `422` khi gửi `weight=0.75` | Sai tên trường và đơn vị so với `weight_grams`; yêu cầu bị từ chối hoặc báo giá sai nếu máy chủ diễn giải khác | Ánh xạ thành `weight_grams=750` dạng số nguyên; đối chiếu toàn bộ schema bằng yêu cầu giả đã chuẩn bị |
| `401` với `Authorization: Bearer Bearer demo-token` | Cấu hình chứa cả tiền tố rồi mã lại thêm tiền tố; credential gửi đi không đúng | Cấu hình chỉ giữ token, gắn `Bearer ` đúng một lần; nếu vẫn lỗi, kiểm tra thời hạn và môi trường, không ghi giá trị token vào log |
| `403` dù token có mặt | Scope hoặc tenant không khớp thao tác; xác thực được không đồng nghĩa có quyền | So tenant và quyền đã được cấp với hợp đồng, báo lỗi đã làm sạch; chỉ quản trị viên được phép mới điều chỉnh quyền, không tự chọn credential mạnh hơn |
| `415` khi đặt header JSON nhưng dùng `data=payload` | Header nói JSON trong khi body là biểu mẫu; máy chủ không đọc được nội dung như đã công bố | Endpoint JSON: dùng `json=payload`, bỏ header mâu thuẫn; endpoint biểu mẫu: dùng `data=fields` và đúng kiểu nội dung |
| Chỉ nhận một phần danh sách dịch vụ | Mapping có khóa trùng bị ghi đè hoặc dùng sai quy ước mảng; lựa chọn dịch vụ bị mất | Với hợp đồng khóa lặp, dùng `[("service_code", "standard"), ("service_code", "express")]` trong `params`, không dùng hai khóa trùng trong dict |
| Mã bưu chính `01234` thành `1234` | Ép định danh sang số làm mất dữ liệu trước khi serialize | Giữ `"01234"` dạng chuỗi từ CLI đến JSON; kiểm tra giá trị sau `json.loads(prepared.body)` |
| Chuỗi `"false"` lại bật thuế | `bool("false")` là `True`; máy chủ nhận lựa chọn ngược ý định | Phân tích đúng tập giá trị CLI cho phép, từ chối giá trị khác; sau đó ánh xạ boolean sang `"true"`/`"false"` ở query |
| Máy chủ không đọc được tệp multipart | Tự gắn header thiếu boundary hoặc đặt sai tên phần; máy chủ không tách được phần tệp | Bỏ `Content-Type` tự đặt để `files=` sinh boundary; kiểm tra phần tên `document`, tên tệp và media type theo hợp đồng |

Các mã trạng thái chỉ gợi ý hướng điều tra. Nội dung lỗi và quy ước của nhà cung cấp mới xác định nguyên nhân cụ thể. Không đưa body lỗi thô lên giao diện người dùng: nó có thể chứa dữ liệu đầu vào, chi tiết nội bộ hoặc bí mật bị phản chiếu.

## Bài thực hành

Tất cả bài đều dùng dữ liệu giả và chỉ `prepare()` hoặc mock `Session.send`; không gọi mạng và không nạp credential thật.

### Bài 1. Từ CLI đến yêu cầu JSON

Dùng hợp đồng tạo báo giá trong bài. Đầu vào của một lệnh CLI là:

```text
client_reference = demo-order-002
postal_code = 01234
weight_grams = 1200
service_codes = standard, express
include_tax = false
```

Không gọi mạng. Hãy viết đoạn dựng yêu cầu tạo báo giá và xác định:

1. Phương thức, đường dẫn và query cuối cùng phải có gì?
2. Những trường nào nằm trong JSON? Kiểu của từng trường là gì?
3. Header nào liên quan đến định dạng, header nào liên quan đến xác thực?
4. Nếu CLI đưa `include_tax` vào dưới dạng chuỗi `"false"`, cần xử lý ở đâu?
5. Thông tin nào không được xuất hiện trong log khi kiểm tra yêu cầu?

### Bài 2. Giữ khóa query lặp và giá trị false

Theo hợp đồng tra danh mục dịch vụ, đầu vào nội bộ là `country_code="VN"`, `active=False`, danh sách mã `['standard', 'express']`. Dựng yêu cầu `GET` bằng dữ liệu thô và token giả `demo-token-not-valid`. Đầu ra cần có query lặp `service_code`, `active=false`, body rỗng và `Accept: application/json`. Dùng `parse_qs(urlsplit(prepared.url).query)` để kiểm chứng từng giá trị; không phụ thuộc thứ tự query.

### Bài 3. Phân biệt hai loại biểu mẫu

Hai endpoint giả độc lập có hợp đồng: `POST https://legacy.example.invalid/v1/quote` nhận URL-encoded với `postal_code="01234"`, `weight_grams="750"`, `include_tax="true"`; `POST https://documents.example.invalid/v1/documents` nhận multipart với trường `document_type="delivery-note"`, phần `document` tên `demo-note.txt`, media type `text/plain`. Dùng `BytesIO(b"demo delivery note\n")` cho phần tệp. Chỉ chuẩn bị hai yêu cầu, không gửi. Đầu ra cần có hai media type khác nhau, nội dung form giải mã đúng và boundary trong header multipart khớp dấu phân cách trong body. Không in toàn bộ body vào log.

### Bài 4. Nghiệm thu lớp tích hợp ở các ranh giới

Dùng hàm `create_shipping_quote` với bộ dữ liệu giả hợp lệ `demo_input` của sản phẩm mẫu. Thiết kế ba ca mock độc lập: (a) đổi `weight_grams` thành `True`; (b) phản hồi `201`, body JSON đúng nhưng `Content-Type: text/html`; (c) phản hồi `201`, media type JSON và `{"quote_id":"quote-demo-004","total_minor":45000,"currency":"VND","internal_debug":"fixture-only"}`. Đầu ra là bảng kết quả kỳ vọng và các assertion tương ứng: loại lỗi, số lần gửi và trường trả về. Không sửa hàm để chấp nhận dữ liệu hoặc phản hồi sai; không thêm retry.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Sau khi phân tích đầu vào CLI, yêu cầu được dựng như sau; token chỉ là fixture:

```python
import json
from urllib.parse import parse_qs, urlsplit

import requests

raw_include_tax = "false"
if raw_include_tax not in {"true", "false"}:
    raise ValueError("include_tax chỉ nhận true hoặc false")
include_tax = raw_include_tax == "true"
prepared = requests.Request(
    "POST",
    "https://shipping.example.invalid/v1/shipping-quotes",
    params={"include_tax": "true" if include_tax else "false"},
    json={
        "client_reference": "demo-order-002",
        "destination": {"country_code": "VN", "postal_code": "01234"},
        "weight_grams": 1200,
        "service_codes": ["standard", "express"],
    },
    headers={
        "Accept": "application/json",
        "Authorization": "Bearer demo-token-not-valid",
    },
).prepare()
assert parse_qs(urlsplit(prepared.url).query) == {"include_tax": ["false"]}
assert json.loads(prepared.body)["destination"]["postal_code"] == "01234"
```

- Phương thức là `POST`, đường dẫn `/v1/shipping-quotes`, query chứa `include_tax=false`; không đưa `include_tax` vào JSON thay cho query.
- JSON có `client_reference` dạng chuỗi, `destination` dạng đối tượng chứa `country_code="VN"` và `postal_code="01234"`, `weight_grams=1200` dạng số nguyên, `service_codes=["standard", "express"]` dạng mảng chuỗi. Không gửi chuỗi `"standard, express"` vào trường mảng.
- `Content-Type` là `application/json` và nên để `json=` tạo đúng header; `Accept` là `application/json`; `Authorization` có dạng `Bearer <token>`. Để bài tập không chứa bí mật, chỉ kiểm tra sự hiện diện hoặc dùng giá trị giả ở fixture riêng, không in token thật.
- Chuỗi `"false"` được phân tích thành boolean ở lớp nhận đầu vào. Khi dựng query, boolean được ánh xạ thành chuỗi `"false"` theo hợp đồng, không dùng `bool("false")`.
- Không ghi token, toàn bộ header xác thực, cookie, URL chứa bí mật, body thật có thông tin cá nhân hoặc response lỗi chưa được làm sạch vào log.

**Bài 2.** Dùng danh sách cặp vì hợp đồng yêu cầu khóa lặp, không phải một chuỗi nối bằng dấu phẩy:

```python
import requests
from urllib.parse import parse_qs, urlsplit

prepared = requests.Request(
    "GET",
    "https://shipping.example.invalid/v1/shipping-services",
    params=[
        ("country_code", "VN"),
        ("active", "false"),
        ("service_code", "standard"),
        ("service_code", "express"),
    ],
    headers={
        "Accept": "application/json",
        "Authorization": "Bearer demo-token-not-valid",
    },
).prepare()
assert parse_qs(urlsplit(prepared.url).query) == {
    "country_code": ["VN"],
    "active": ["false"],
    "service_code": ["standard", "express"],
}
assert prepared.body is None
assert prepared.headers["Accept"] == "application/json"
```

**Bài 3.** Form mang văn bản URL-encoded, còn multipart có từng phần cùng boundary. Thư viện phải tạo header của cả hai để tránh mâu thuẫn với body:

```python
from io import BytesIO
from urllib.parse import parse_qs

import requests

form = requests.Request(
    "POST",
    "https://legacy.example.invalid/v1/quote",
    data={"postal_code": "01234", "weight_grams": "750", "include_tax": "true"},
).prepare()
assert form.headers["Content-Type"] == "application/x-www-form-urlencoded"
assert parse_qs(form.body) == {
    "postal_code": ["01234"], "weight_grams": ["750"], "include_tax": ["true"],
}
with BytesIO(b"demo delivery note\n") as stream:
    multipart = requests.Request(
        "POST",
        "https://documents.example.invalid/v1/documents",
        data={"document_type": "delivery-note"},
        files={"document": ("demo-note.txt", stream, "text/plain")},
    ).prepare()
content_type = multipart.headers["Content-Type"]
assert content_type.startswith("multipart/form-data; boundary=")
boundary = content_type.split("boundary=", 1)[1].encode("ascii")
assert multipart.body.startswith(b"--" + boundary + b"\r\n")
assert multipart.body.endswith(b"--" + boundary + b"--\r\n")
assert b'name="document"; filename="demo-note.txt"' in multipart.body
assert b"Content-Type: text/plain" in multipart.body
assert b'name="document_type"\r\n\r\ndelivery-note' in multipart.body
```

Boundary thay đổi theo mỗi lần chuẩn bị nên không so với một chuỗi cố định. Luồng được đóng sau khi `prepare()` đã đọc xong dữ liệu; không suy ra cách này phù hợp tệp lớn.

**Bài 4.** Tạo `requests.Response()` giả cho mỗi ca phản hồi, đặt `status_code`, `headers["Content-Type"]`, `_content` là bytes JSON và `_content_consumed = True` để biểu diễn body đã được đọc xong; thay `Session.send` trong từng khối `patch.object` riêng như sản phẩm mẫu. Hai thuộc tính nội bộ này chỉ dùng để dựng fixture, không phải cách đọc phản hồi trong mã vận hành; đánh dấu đã đọc còn giúp đóng response an toàn khi nhánh sai media type chưa gọi `json()`.

| Ca | Assertion kết quả | Assertion số lần `send` | Giải thích |
|---|---|---|---|
| (a) `weight_grams=True` | Bắt `ValueError`, thông báo `weight_grams phải là số nguyên dương` | `send.assert_not_called()` | Loại boolean trước khi chuẩn bị/gửi; không dùng `isinstance(True, int)` để chấp nhận nó |
| (b) `201` nhưng `text/html` | Bắt `ShippingIntegrationError`, thông báo `API báo giá không trả định dạng JSON đã cam kết` | `assert send.call_count == 1` | JSON parse được không khắc phục media type sai hợp đồng |
| (c) `201`, JSON đúng có trường thừa | `assert result == {"quote_id": "quote-demo-004", "total_minor": 45000, "currency": "VND"}` và `assert "internal_debug" not in result` | `assert send.call_count == 1` | Chỉ trả danh sách trường đã chọn cho ứng dụng, không lan truyền trường nội bộ |

Mỗi ca dùng dữ liệu và mock mới để không chịu ảnh hưởng của ca trước; không ghi toàn bộ request hay response khi assertion thất bại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `Accept: application/json` không làm cho `data={"x": 1}` trở thành JSON?
2. Khi nào bỏ trường tùy chọn và gửi trường đó bằng `null` mang hai ý nghĩa khác nhau?
3. Vì sao cùng giá trị boolean có thể dùng `False` trong JSON nhưng cần chuỗi `"false"` ở query của bài này?
4. Điều gì xảy ra nếu `quote()` giá trị query rồi lại truyền nó vào `params`? Nên kiểm chứng ở lớp nào?
5. Bearer token và HTTP Basic khác nhau thế nào, và vì sao cả hai vẫn cần HTTPS?
6. Vì sao không thể kết luận thành công chỉ từ `response.json()` hoặc từ một bài kiểm tra mock đã đạt?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. `Accept` nói về định dạng phản hồi mong nhận. `data` dạng mapping vẫn tạo biểu mẫu; muốn body JSON phải dùng `json={"x": 1}` và không ghi đè media type sai.
2. Trong ví dụ cập nhật ghi chú, vắng trường là giữ nguyên, còn `null` là xóa. Đây là quy tắc từng endpoint, nên phải đọc cả tính bắt buộc và ngữ nghĩa cập nhật thay vì xóa mọi giá trị `None`.
3. JSON có kiểu boolean riêng nên `False` được serialize thành literal `false`. Query là dữ liệu URL có quy ước biểu diễn của hợp đồng; bài này yêu cầu chuỗi chữ thường, không dùng chuỗi biểu diễn Python `False`.
4. Dấu `%` của giá trị đã mã hóa có thể bị mã hóa tiếp, khiến máy chủ nhận sai dữ liệu. Truyền giá trị thô và kiểm chứng URL/query của `PreparedRequest` bằng dữ liệu giả thay vì sửa chuỗi URL thủ công.
5. Bearer mang access token; Basic mang biểu diễn Base64 của cặp tên/mật khẩu. Base64 không giữ bí mật, còn ai có Bearer hợp lệ có thể dùng nó trong phạm vi được cấp, vì vậy phải bảo vệ đường truyền và tránh lộ cả hai trong log.
6. JSON parse được vẫn có thể là body lỗi hoặc sai schema; phải kiểm tra status, media type và từng trường. Mock chỉ xác nhận giả định cục bộ do người viết đặt ra; kiểm thử sandbox được phép mới đối chiếu thêm hành vi thực tế của nhà cung cấp.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu method, máy chủ, phiên bản và path với hợp đồng; dữ liệu đầu vào không thay đổi được host nhận credential.
- [ ] Kiểm tra vị trí, tên và cách serialize từng query parameter, gồm khóa lặp và chuỗi boolean chữ thường.
- [ ] Có assertion giữ mã bưu chính dạng chuỗi và khối lượng dạng số nguyên dương, loại cả `True`/`False`.
- [ ] Kiểm tra riêng trường vắng, `None`, chuỗi rỗng, số 0 và boolean theo quy tắc endpoint, không lọc bằng `if value` chung.
- [ ] Mỗi yêu cầu chọn đúng JSON, URL-encoded hoặc multipart; `Content-Type` khớp body và `Accept` khớp phản hồi mong nhận.
- [ ] Với multipart, để thư viện sinh boundary; xác nhận tên phần, tên tệp trung tính, media type và vòng đời luồng.
- [ ] Chỉ có một nguồn xác thực hiệu lực; fixture không chứa token thật, session không lẫn tài khoản hoặc tenant.
- [ ] Giữ kiểm tra TLS, đặt timeout và xác định chính sách redirect; không tự chuyển bí mật sang host khác.
- [ ] Kiểm tra status, media type, JSON và schema phản hồi; chỉ trả các trường cần thiết và không tự retry thao tác tạo chưa rõ idempotency.
- [ ] Có kiểm thử không mạng cho nhánh thành công, đầu vào sai kiểu và phản hồi sai hợp đồng; log không chứa credential hoặc body chưa làm sạch.

## Ghi nhớ

Điểm cốt lõi của một tích hợp đáng tin cậy là tính tường minh: mỗi dữ liệu có đúng vị trí, đúng tên, đúng kiểu, đúng đơn vị và đúng cách xác thực. Thư viện HTTP giúp mã hóa yêu cầu, còn trách nhiệm tuân thủ hợp đồng và bảo vệ dữ liệu vẫn thuộc về lớp tích hợp của ứng dụng.

## Tài liệu tham khảo

- [Requests — Quickstart](https://requests.readthedocs.io/en/latest/user/quickstart/): Tra cách dùng `params`, JSON, biểu mẫu, upload tệp, header, xác thực và timeout của thư viện.
- [Requests — Advanced Usage](https://requests.readthedocs.io/en/latest/user/advanced/): Tra trạng thái của Session, PreparedRequest, cấu hình môi trường và kiểm tra chứng chỉ TLS.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): Tra Parameter Object với `style`/`explode`, Request Body Object, media type và khai báo cơ chế bảo mật theo hợp đồng API đang dùng.
- [RFC 8259 — The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): Tra các kiểu giá trị JSON và giới hạn số hợp lệ để phân biệt số, boolean, chuỗi và `null`.
