# So sánh JSON Merge Patch và JSON Patch ở mức hành vi

Khi một client chỉ muốn đổi địa chỉ giao hàng của đơn hàng, việc gửi lại toàn bộ biểu diễn có thể tốn băng thông và dễ ghi đè dữ liệu do người khác vừa sửa. HTTP cung cấp phương thức **`PATCH`** để yêu cầu áp dụng một tập thay đổi vào tài nguyên hiện có. Nhưng **PATCH chỉ là HTTP method**, không tự quy định body phải có cấu trúc gì hoặc “sửa một phần” được thực hiện như thế nào.

Hai định dạng patch phổ biến là **JSON Merge Patch** và **JSON Patch**. Chúng đều có thể đi trong HTTP PATCH, nhưng khác nhau sâu sắc: Merge Patch mô tả **giá trị/thuộc tính cuối mong muốn** dưới dạng tài liệu JSON giống resource, còn JSON Patch mô tả **chuỗi thao tác có thứ tự** trên các đường dẫn trong tài liệu JSON.

Bài học thuộc chương **Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu là nắm rõ hành vi cập nhật, phân biệt lỗi dữ liệu và lỗi phiên bản, chọn định dạng phù hợp với API như một hợp đồng giao tiếp giữa các hệ thống, đồng thời cân nhắc độ tin cậy, bảo mật, hiệu năng và khả năng tương thích.

Hai đặc tả nền tảng là **RFC 7396 — JSON Merge Patch** và **RFC 6902 — JSON Patch**. Bài tập trung vào kết quả quan sát được từ phía client/server, không yêu cầu tự viết đầy đủ thư viện áp dụng patch.

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa `application/merge-patch+json` và `application/json-patch+json`.
- Dự đoán kết quả khi **xóa thuộc tính bằng `null`**, cập nhật object lồng nhau hoặc chỉnh mảng.
- Phân biệt sáu phép `add`, `remove`, `replace`, `move`, `copy`, `test` trong JSON Patch.
- Kết hợp PATCH với `ETag`/`If-Match`, kiểm tra trạng thái, phân quyền và xử lý lỗi nguyên tử.
- Thiết kế retry, validation, contract và kiểm thử an toàn cho một API cập nhật.

## 1. Bắt đầu từ một tài nguyên chung

Giả sử API quản lý đơn hàng qua URI:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-7"

{
  "id": "ord_2048",
  "status": "draft",
  "customerNote": "Giao trước 17 giờ",
  "shippingAddress": {
    "city": "Hà Nội",
    "street": "12 Lê Lợi",
    "unit": "A3"
  },
  "tags": ["gift", "fragile"],
  "contacts": {
    "email": "buyer@example.test",
    "phone": "0900000000"
  }
}
```

Client muốn thực hiện đúng ba thay đổi:

1. Bỏ ghi chú khách hàng `customerNote`.
2. Chuyển căn hộ/tầng giao hàng từ `A3` sang `B2`, giữ nguyên `city` và `street`.
3. Đổi thứ tự tag thành `["fragile","gift"]`.

Đây là một bài toán **partial update** vì client không cần gửi lại mọi trường. Cả Merge Patch và JSON Patch có thể diễn tả ba thay đổi, nhưng **cách diễn đạt và xử lý lỗi không giống nhau**.

## 2. Bảng so sánh nhanh hai định dạng

| Tiêu chí | JSON Merge Patch — RFC 7396 | JSON Patch — RFC 6902 |
|---|---|---|
| Media type | `application/merge-patch+json` | `application/json-patch+json` |
| Hình dạng body | Một giá trị JSON; thường là object gần giống representation | **Mảng các object thao tác** có `op` và `path` |
| Tư duy chính | “Thuộc tính này phải có giá trị cuối nào?” | “Thực hiện các thao tác nào, theo thứ tự nào?” |
| Sửa field trong object | Gửi field mới; object được merge đệ quy | `replace` hoặc `add` tại JSON Pointer |
| Xóa thành viên object | Dùng `null` cho tên trường | `remove` tại đường dẫn |
| Gán JSON `null` thật vào một field | **Không biểu đạt trực tiếp** bằng object merge thông thường, vì null mang nghĩa xóa | Dùng `add`/`replace` với `"value": null` |
| Sửa một phần mảng | **Không**: mảng trong patch thay toàn bộ mảng đích | **Có**, qua index, `-` để append, hoặc thao tác trên cả mảng |
| Di chuyển/sao chép phần tử | Không có phép riêng | `move`, `copy` |
| Kiểm tra giá trị trước khi sửa | Không có phép `test` nội tại | Có `test`; vẫn nên dùng điều kiện HTTP phù hợp |
| Thứ tự hành động trong body | Không phải danh sách thao tác | **Có**: từng thao tác được xử lý theo thứ tự |
| Tác động khi path không có | `null` ở field vắng mặt thường không gây lỗi; field mới có thể được thêm | Tùy `op`; `remove`/`replace` thường yêu cầu path tồn tại |
| Tính idempotent của tài liệu | Thường đạt với cập nhật thuần trên cùng tài liệu, nhưng phải xét side effect | Phụ thuộc thao tác, nhất là insert vào array |
| Khi phù hợp | Sửa các thuộc tính object thông thường | Sửa mảng, kiểm tra điều kiện, thao tác đường dẫn chính xác |

Cả hai định dạng đều là **hợp đồng về nội dung request**, không phải hai HTTP method mới. Server có thể chỉ hỗ trợ một định dạng hoặc cả hai trên một endpoint; client phải gửi **`Content-Type` chính xác** theo hợp đồng.

## 3. Cùng một yêu cầu: hai cách viết

### 3.1. JSON Merge Patch

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "order-rev-7"

{
  "customerNote": null,
  "shippingAddress": {
    "unit": "B2"
  },
  "tags": ["fragile", "gift"]
}
```

Khi áp dụng trên trạng thái ban đầu:

- `customerNote: null` **xóa thành viên `customerNote`** khỏi object đích.
- Object `shippingAddress` được **merge đệ quy**; chỉ `unit` đổi, `city` và `street` giữ nguyên.
- Mảng `tags` được **thay toàn bộ** bằng mảng mới, không xử lý riêng từng phần tử.
- `id`, `status` và `contacts` không xuất hiện trong patch nên giữ nguyên ở mức thuật toán Merge Patch.

### 3.2. JSON Patch

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json
Accept: application/json
If-Match: "order-rev-7"

[
  {"op": "test", "path": "/status", "value": "draft"},
  {"op": "remove", "path": "/customerNote"},
  {"op": "replace", "path": "/shippingAddress/unit", "value": "B2"},
  {"op": "replace", "path": "/tags", "value": ["fragile", "gift"]}
]
```

Tác động cuối tương tự Merge Patch, nhưng:

- Tài liệu là một **mảng thao tác**.
- `test` kiểm tra `status` trước khi sửa.
- `remove` và `replace` nêu rõ **đường dẫn** cần thay đổi.
- Nếu `customerNote` không tồn tại, phép `remove` không được âm thầm xem như một “xóa không có gì”; tài liệu patch thất bại theo quy tắc JSON Patch.
- Nếu `status` không còn `draft`, `test` thất bại và **các thao tác sửa sau đó không được commit một phần**.

### Kết quả khi cả hai đều thành công

```json
{
  "id": "ord_2048",
  "status": "draft",
  "shippingAddress": {
    "city": "Hà Nội",
    "street": "12 Lê Lợi",
    "unit": "B2"
  },
  "tags": ["fragile", "gift"],
  "contacts": {
    "email": "buyer@example.test",
    "phone": "0900000000"
  }
}
```

Lưu ý: `customerNote` **không còn là thành viên của object**, khác với việc nó vẫn có mặt và nhận giá trị JSON `null`.

## 4. JSON Merge Patch: thuật toán merge object và thay giá trị

JSON Merge Patch sử dụng một giá trị JSON làm tài liệu patch. Khi patch là object, server xử lý từng thành viên theo quy tắc khái quát:

1. Nếu target hiện tại không phải object, coi nó như object rỗng để áp dụng patch object.
2. Với mỗi tên thuộc tính trong patch:
   - Nếu giá trị patch là **`null`**: loại thuộc tính tương ứng khỏi target nếu tồn tại.
   - Nếu khác `null`: merge đệ quy với thuộc tính cùng tên trong target.
3. Những thuộc tính **không được nhắc tới** giữ nguyên.
4. Nếu **toàn bộ tài liệu patch không phải object**, nó **thay thế toàn bộ target** bằng giá trị patch.

```mermaid
flowchart TD
    A["MergePatch(target, patch)"] --> B{"patch là JSON object?"}
    B -->|Không| C["Trả patch làm giá trị target mới<br/>(thay toàn bộ)"]
    B -->|Có| D["Nếu target không là object,<br/>coi target như object rỗng"]
    D --> E["Duyệt từng thuộc tính trong patch"]
    E --> F{"Giá trị patch là null?"}
    F -->|Có| G["Xóa thuộc tính khỏi target nếu có"]
    F -->|Không| H["Merge đệ quy vào thuộc tính target"]
    G --> I["Kết quả object sau merge"]
    H --> I
```

Đây là **mô tả ngữ nghĩa thuật toán**, không phải hướng dẫn client tự cài đặt thay thế cho thư viện chuẩn. Ngoài thuật toán merge, server vẫn phải kiểm tra schema, invariant, quyền và tính hợp lệ của việc cập nhật resource.

### 4.1. Object lồng nhau: giữ field không gửi

Target:

```json
{"shippingAddress":{"city":"Hà Nội","street":"12 Lê Lợi","unit":"A3"}}
```

Merge Patch:

```json
{"shippingAddress":{"unit":"B2"}}
```

Kết quả:

```json
{"shippingAddress":{"city":"Hà Nội","street":"12 Lê Lợi","unit":"B2"}}
```

Không nên hiểu `{"shippingAddress":{"unit":"B2"}}` là “thay toàn bộ shippingAddress chỉ còn unit” — đó là cách nghĩ gần với **PUT replacement** hoặc một **JSON Patch replace tại /shippingAddress**, không phải merge object theo RFC 7396.

### 4.2. `null` xóa field, không đồng nghĩa đặt field bằng null

Target:

```json
{"nickname":"Lan","middleName":"Thị"}
```

Merge Patch:

```json
{"middleName":null}
```

Kết quả:

```json
{"nickname":"Lan"}
```

Nếu hợp đồng cần phân biệt rõ:

- `"middleName": null` = “không biết tên đệm”,
- không có `middleName` = “không cung cấp trường”,

thì **Merge Patch object không phải lựa chọn tự nhiên để yêu cầu gán null thật**, vì `null` được dành cho thao tác xóa. Nên dùng JSON Patch `replace/add` với giá trị `null`, một action có ngữ nghĩa rõ hoặc thiết kế biểu diễn khác.

**Đặc biệt:** patch toàn tài liệu bằng JSON `null` (root patch không phải object) có thể mang nghĩa **thay giá trị tài liệu đích thành null** theo thuật toán Merge Patch, **không có nghĩa gửi HTTP DELETE**. API tài nguyên object có schema không cho root null thì server phải từ chối thay đổi này.

### 4.3. Mảng được thay toàn bộ

Target:

```json
{"tags":["gift","fragile","priority"]}
```

Merge Patch:

```json
{"tags":["fragile"]}
```

Kết quả:

```json
{"tags":["fragile"]}
```

Đây **không phải** phép “xóa duy nhất tag `gift`” và cũng không tự “trộn” các phần tử. Các tag khác không xuất hiện trong patch đều bị loại khỏi mảng cuối.

Điều này dễ gây xung đột nếu hai client cùng sửa membership của `tags`: một client thêm `sale`, client khác gửi mảng cũ với thứ tự mới; nếu không dùng concurrency control, cập nhật sau có thể ghi đè thay đổi trước.

### 4.4. Object rỗng, giá trị nguyên thủy và field không tồn tại

| Patch | Target trước | Ý nghĩa Merge Patch |
|---|---|---|
| `{}` | Object bất kỳ | Không đổi các thành viên hiện có |
| `{"a":5}` | `{"a":1,"b":2}` | `a` thành 5; `b` giữ nguyên |
| `{"a":null}` | `{"b":2}` | Không có `a` để xóa; `b` giữ nguyên |
| `{"a":{"x":1}}` | `{"a":{"y":2}}` | `a` thành `{"x":1,"y":2}` |
| `{"a":{"x":1}}` | `{"a":"old"}` | `a` thành object `{"x":1}` |
| `{"a":[1,2]}` | `{"a":[3]}` | Mảng `a` bị thay bằng `[1,2]` |
| `[1,2]` | Object bất kỳ | Root target bị thay thành array `[1,2]` |
| `null` | Object bất kỳ | Root target bị thay thành JSON `null` |

Bảng mô tả **thuật toán**, không có nghĩa một API đơn hàng sẽ chấp nhận mọi kiểu kết quả. Server có thể yêu cầu root luôn là object và từ chối patch tạo ra kiểu không hợp lệ.

## 5. JSON Patch: chuỗi thao tác có thứ tự trên JSON Pointer

JSON Patch là **mảng các operation object**, được xử lý tuần tự. Mỗi operation có `op` và `path`; một số cần `value` hoặc `from`.

```json
[
  {"op":"test","path":"/status","value":"draft"},
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"}
]
```

Một operation tác động lên **kết quả của các operation đứng trước** trong cùng tài liệu. Vì vậy vị trí trong mảng là một phần của ý nghĩa.

### Sáu operation được tiêu chuẩn hóa

| `op` | Tham số bắt buộc thêm | Hành vi chính | Đường dẫn không tồn tại |
|---|---|---|---|
| `add` | `value` | Thêm hoặc thay giá trị vào vị trí được chỉ định; với array là chèn | Có thể thêm tên field mới vào object, nhưng **parent phải tồn tại** |
| `remove` | Không | Xóa giá trị ở path | **Lỗi** nếu target path không tồn tại |
| `replace` | `value` | Thay giá trị đang tồn tại | **Lỗi** nếu target path không tồn tại |
| `move` | `from` | Chuyển giá trị từ path nguồn tới path đích | Nguồn phải tồn tại; không được chuyển vào hậu duệ của chính nó |
| `copy` | `from` | Sao chép giá trị từ nguồn tới đích | Nguồn phải tồn tại; đích theo quy tắc `add` |
| `test` | `value` | Kiểm tra giá trị tại path bằng giá trị dự kiến | **Lỗi** nếu path không tồn tại hoặc giá trị không khớp |

Bảng giản lược các trường hợp biên; đối với array, điều kiện chỉ số và thao tác `add` có quy tắc cụ thể. Một tài liệu JSON Patch hợp lệ phải tuân đúng cú pháp và quy tắc xử lý của RFC 6902.

### 5.1. `add` với object và array

Target:

```json
{
  "labels": {"priority":"normal"},
  "tags": ["gift","fragile"]
}
```

Thêm thuộc tính object chưa tồn tại:

```json
[{"op":"add","path":"/labels/channel","value":"web"}]
```

Kết quả `labels` có thêm `channel`; thuộc tính `priority` giữ nguyên.

Nếu `path` đã tồn tại trong object, **`add` thay giá trị thành viên đó**. Vậy `add` đối với object không có nghĩa “phải là key mới”, khác với tưởng tượng từ tên thao tác.

Chèn đầu mảng:

```json
[{"op":"add","path":"/tags/0","value":"urgent"}]
```

`tags` trở thành `["urgent","gift","fragile"]`; các phần tử cũ **dịch vị trí**.

Thêm cuối mảng:

```json
[{"op":"add","path":"/tags/-","value":"urgent"}]
```

`tags` trở thành `["gift","fragile","urgent"]`. Token `-` ở đây là **vị trí append trong thao tác add trên array**, không phải chỉ số để đọc một phần tử đang tồn tại.

Nếu viết `/tags/7` khi mảng chỉ có hai phần tử, `add` không được tự mở rộng mảng bằng các giá trị rỗng; chỉ số chèn phải hợp lệ.

### 5.2. `remove` và `replace` yêu cầu target tồn tại

```json
[
  {"op":"remove","path":"/customerNote"},
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"}
]
```

Nếu `customerNote` không còn tồn tại, `remove` thất bại; JSON Patch **không tự chuyển lỗi thành no-op**. Nếu `shippingAddress` tồn tại nhưng không có `unit`, `replace` cũng thất bại.

Khi cần “đặt giá trị dù thuộc tính object đã có hay chưa”, `add` tới một object field có thể thích hợp vì add vừa thêm vừa thay. Tuy nhiên parent path vẫn phải tồn tại, và server có thể cấm thêm field lạ theo schema.

### 5.3. `move` và `copy`

Đổi vị trí hai tag bằng `move` theo ngữ nghĩa thao tác:

Target:

```json
{"tags":["gift","fragile"]}
```

Patch:

```json
[
  {"op":"move","from":"/tags/0","path":"/tags/1"}
]
```

Kết quả:

```json
{"tags":["fragile","gift"]}
```

`move` lấy phần tử nguồn ra rồi thêm vào đích; đối với mảng, **chỉ số tính trên trạng thái tại thời điểm thực hiện**, và có thể bị ảnh hưởng bởi các thao tác trước. Vì vậy chuỗi thao tác không thể hiểu chỉ bằng cách đối chiếu mọi path với tài liệu gốc.

`copy` lấy giá trị từ nguồn rồi tạo bản sao ở đích. Ví dụ:

```json
[
  {"op":"copy","from":"/shippingAddress/city","path":"/billingCity"}
]
```

Kết quả sẽ có thêm `billingCity` bằng `"Hà Nội"` nếu parent và các đường dẫn hợp lệ. Điều này chỉ mô tả khả năng kỹ thuật, **không khuyến khích** sao chép dữ liệu nhạy cảm vào bất kỳ field nào mà không qua kiểm tra quyền/schema.

### 5.4. `test` là một guard trong tài liệu patch

Ví dụ:

```json
[
  {"op":"test","path":"/status","value":"draft"},
  {"op":"test","path":"/shippingAddress/unit","value":"A3"},
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"}
]
```

Khi state đã là `submitted` hoặc `unit` đã khác `A3`, một phép `test` thất bại, nên patch **không được commit các chỉnh sửa khác**. `test` là điều kiện cục bộ trên giá trị tại đường dẫn, không thay cho authorization hay mọi quy tắc nghiệp vụ.

## 6. JSON Pointer: cách đọc `path` và `from`

JSON Patch dùng **JSON Pointer (RFC 6901)** để định vị giá trị.

- `""` (chuỗi rỗng) trỏ tới **toàn bộ document**.
- `"/status"` trỏ field `status` của root object.
- `"/shippingAddress/unit"` trỏ field `unit` bên trong `shippingAddress`.
- `"/items/0/quantity"` trỏ trường `quantity` của phần tử array thứ 0.
- `"/tags/-"` có ngữ nghĩa append **trong `add` đối với array**, không dùng như một phần tử đã tồn tại để `test`.
- Ký tự `~` trong tên thuộc tính phải escape thành `~0`; dấu `/` phải escape thành `~1`.

Ví dụ:

```json
{
  "metadata": {
    "a/b": "east",
    "x~y": "alias"
  }
}
```

Hai path tương ứng:

```text
/metadata/a~1b     -> giá trị của key "a/b"
/metadata/x~0y     -> giá trị của key "x~y"
```

**JSON Pointer là đường dẫn bên trong tài liệu JSON**, không phải URL của resource. `/shippingAddress/unit` trong body patch không có nghĩa endpoint HTTP phải có URI `/orders/{id}/shippingAddress/unit`.

### Thao tác trên array có rủi ro về index

Giả sử client đọc:

```json
{"tags":["gift","fragile","sale"]}
```

Sau đó gửi:

```json
[{"op":"remove","path":"/tags/1"}]
```

Lệnh xóa **phần tử đang ở index 1 khi patch được áp dụng**, không có nghĩa “xóa tag fragile theo định danh”. Nếu ai đó chèn `urgent` vào đầu mảng trước khi request đến, index 1 có thể đã đổi. Với tập hợp không có thứ tự hoặc phần tử có định danh riêng, nên cân nhắc **update theo ID** hoặc điều kiện phiên bản trước khi dùng index.

## 7. So sánh kết quả ở các tình huống biên

Các cặp ví dụ dưới đây cho thấy khác biệt nằm ở **hành vi**, không chỉ là khác cú pháp.

### 7.1. Xóa một thuộc tính đang tồn tại

Target:

```json
{"name":"Lan","nickname":"Lani"}
```

Merge Patch:

```json
{"nickname":null}
```

JSON Patch:

```json
[{"op":"remove","path":"/nickname"}]
```

**Cả hai** có thể cho kết quả `{"name":"Lan"}`.

### 7.2. Xóa một thuộc tính không tồn tại

Target:

```json
{"name":"Lan"}
```

- Merge Patch `{"nickname":null}`: không có field để xóa, kết quả thường giữ nguyên.
- JSON Patch `[{"op":"remove","path":"/nickname"}]`: **thất bại** vì path không tồn tại.

Vì thế **retry** của cùng yêu cầu xóa có thể cho kết quả khác nhau: Merge Patch thuần vẫn cho trạng thái cuối tương tự; JSON Patch `remove` có thể thành công lần đầu rồi lỗi lần sau.

### 7.3. Muốn đặt null thật

Target:

```json
{"middleName":"Thị"}
```

- Merge Patch `{"middleName":null}`: xóa field.
- JSON Patch `[{"op":"replace","path":"/middleName","value":null}]`: field **vẫn có mặt** và giá trị là JSON `null`.

Nếu schema yêu cầu field không được null, server vẫn phải từ chối kết quả JSON Patch sau validation; công cụ patch không quyết định quy tắc miền nghiệp vụ.

### 7.4. Muốn sửa một phần mảng

Target:

```json
{"tags":["gift","fragile","sale"]}
```

- Merge Patch `{"tags":["gift","sale"]}`: thay toàn bộ mảng; client chịu trách nhiệm gửi đủ các phần tử muốn giữ.
- JSON Patch `[{"op":"remove","path":"/tags/1"}]`: xóa đúng phần tử tại index 1 của mảng hiện hành.

Hai cách có thể tạo cùng kết quả nhưng khác nguy cơ ghi đè, cách xác định phần tử và xử lý khi mảng thay đổi đồng thời.

### 7.5. Đặt lại toàn bộ một object lồng nhau

Target:

```json
{"profile":{"name":"Lan","phone":"0900"}}
```

- Merge Patch `{"profile":{"name":"Mai"}}`: **giữ `phone`**.
- JSON Patch `[{"op":"replace","path":"/profile","value":{"name":"Mai"}}]`: thay **toàn bộ object `profile`**, nên `phone` biến mất.
- Nếu muốn Merge Patch xóa `phone` đồng thời đổi `name`, gửi `{"profile":{"name":"Mai","phone":null}}`.

### 7.6. Thứ tự thao tác có ý nghĩa

Target:

```json
{"numbers":[1,2]}
```

JSON Patch:

```json
[
  {"op":"add","path":"/numbers/0","value":9},
  {"op":"remove","path":"/numbers/1"}
]
```

Sau `add`: `[9,1,2]`. Sau `remove` tại index 1: `[9,2]`.

Nếu **đảo thứ tự** hai operation:

- Remove index 1 trước: `[1]`.
- Add 9 ở index 0 sau: `[9,1]`.

Hai kết quả khác nhau; JSON Patch **không phải tập thao tác không có thứ tự**. Merge Patch object không có ngữ nghĩa “thao tác 1, rồi thao tác 2” tương tự.

## 8. Cập nhật phải nguyên tử: không commit nửa tài liệu

Với JSON Patch, RFC 6902 yêu cầu các thao tác trong tài liệu được áp dụng **tuần tự**, và nếu một thao tác thất bại thì **toàn bộ patch không được coi như đã thành công một phần**. Ví dụ:

```json
[
  {"op":"replace","path":"/shippingAddress/unit","value":"B2"},
  {"op":"test","path":"/status","value":"delivered"}
]
```

Nếu `status` thực tế là `draft`, phép `test` thất bại. Dù phép `replace` đứng trước, server không được commit `unit = B2` rồi trả lỗi như thể transaction đã hoàn chỉnh.

Điều này phù hợp với yêu cầu xử lý PATCH của HTTP: **tập thay đổi phải được áp dụng nguyên tử trên resource**, không để consumer quan sát trạng thái trung gian nửa vời.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant DB as Database
  C->>A: PATCH + If-Match + patch document
  A->>DB: Bắt đầu transaction / khóa hoặc CAS
  A->>DB: Đọc trạng thái và validator hiện hành
  DB-->>A: order rev-7
  A->>A: Kiểm tra If-Match, media type, quyền
  A->>A: Tạo bản dự kiến rồi áp dụng toàn bộ patch
  A->>A: Kiểm tra schema, invariant và state transition
  alt Tất cả hợp lệ
    A->>DB: Lưu bản mới + revision/outbox
    DB-->>A: Commit
    A-->>C: 200 hoặc 204 + ETag mới
  else Có lỗi
    A->>DB: Rollback, không commit nửa patch
    A-->>C: Lỗi phù hợp
  end
```

Sơ đồ là **mô hình xử lý**, không đại diện một thư viện cụ thể. Server cần bảo đảm precondition và thao tác ghi được phối hợp nguyên tử để không có request khác chèn vào sau lúc kiểm tra. Có thể dùng transaction lock, compare-and-swap hoặc cơ chế tương đương tùy database.

### Tác động ngoài database

Nếu patch kích hoạt gửi email, lưu sang dịch vụ khác hoặc phát event, transaction DB cục bộ **không tự làm các tác động đó nguyên tử**. Thiết kế có thể cần transactional outbox, idempotency, saga/compensation hoặc quy trình bất đồng bộ có trạng thái rõ. Không gọi các side effect không thể hoàn tác trước khi chắc chắn bản cập nhật đã được chấp nhận theo chính sách.

## 9. HTTP: Content-Type, Accept-Patch và phản hồi thành công

Cùng URI có thể cho phép cả hai media type:

```http
OPTIONS /v1/orders/ord_2048 HTTP/1.1
```

Một response minh họa:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
```

`Accept-Patch` là response header giúp **công bố các patch media type server chấp nhận** cho tài nguyên/endpoint trong ngữ cảnh đó. Không phải mọi server đều tự động hỗ trợ cả hai; một số framework cũng không phát header này dù có hỗ trợ PATCH, vì vậy **tài liệu hợp đồng và kiểm thử mới là nguồn xác nhận chính**.

Lưu ý **`Accept-Patch` khác request `Accept`**:

- `Content-Type` trong PATCH: body hiện tại **là loại patch nào**.
- `Accept` trong PATCH: client **muốn nhận representation phản hồi nào**.
- `Accept-Patch` trong response: server **cho biết các loại patch document có thể được chấp nhận**.
- `ETag` trong response: validator của biểu diễn tài nguyên, dùng cho cập nhật có điều kiện.

Một phản hồi sau PATCH thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-8"

{
  "id": "ord_2048",
  "status": "draft",
  "shippingAddress": {
    "city": "Hà Nội",
    "street": "12 Lê Lợi",
    "unit": "B2"
  },
  "tags": ["fragile", "gift"]
}
```

Hoặc nếu server không trả body:

```http
HTTP/1.1 204 No Content
ETag: "order-rev-8"
```

**`204 No Content` không được kèm response body.** Dùng `200` với representation mới khi client cần dữ liệu đã chuẩn hóa hoặc trường tính toán lại; dùng `204` khi không cần body. Chọn và tài liệu hóa nhất quán theo API.

### Khi gửi sai media type

Nếu server chỉ hỗ trợ Merge Patch:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json

[{"op":"replace","path":"/status","value":"submitted"}]
```

Server có thể phản hồi **`415 Unsupported Media Type`** vì không hỗ trợ format body này, dù cùng method PATCH. Không nên cố đoán: body `[{"op":...}]` không thể được hiểu như Merge Patch object chỉ vì đều là JSON.

Ngược lại, `Content-Type: application/json` **không tự định nghĩa** body là JSON Merge Patch hay JSON Patch. Cần gửi media type đúng hoặc server phải quy định một format riêng cụ thể trong hợp đồng.

## 10. Phân biệt lỗi cú pháp, path, nghiệp vụ và phiên bản

| Tình huống | HTTP status thường phù hợp | Ghi chú |
|---|---|---|
| PATCH method không được phép ở URI | `405 Method Not Allowed` | Trả `Allow` cho những method hỗ trợ |
| Patch media type không được hỗ trợ | `415 Unsupported Media Type` | Phân biệt với JSON sai cú pháp |
| JSON không parse được hoặc cấu trúc patch sai cơ bản | `400 Bad Request` | Ví dụ JSON Patch không phải mảng operation |
| JSON Patch `remove` path thiếu, `test` thất bại | `409 Conflict` hoặc `422 Unprocessable Content` tùy policy | Cần mã lỗi ổn định và không commit dở dang |
| Patch tạo ra tài nguyên sai schema | `422 Unprocessable Content` hoặc `400` theo hợp đồng | Đã parse đúng nhưng dữ liệu kết quả không hợp lệ |
| Chuyển `status` từ `shipped` sang `draft` trái luật | `409 Conflict` | Xung đột trạng thái nghiệp vụ |
| Không có quyền chỉnh trường/tài nguyên | `403 Forbidden` (hoặc `404` để hạn chế tiết lộ tồn tại) | Không lộ dữ liệu nhạy cảm |
| Resource không tồn tại | `404 Not Found` | Có thể áp dụng chính sách quyền riêng |
| `If-Match` không khớp | **`412 Precondition Failed`** | Client phải xem lại representation |
| Server yêu cầu precondition nhưng client bỏ qua | `428 Precondition Required` nếu server chọn chính sách này | Yêu cầu bổ sung `If-Match` |
| Payload vượt giới hạn | `413 Content Too Large` | Tránh patch quá lớn/phức tạp |
| Server phụ thuộc tạm thời không sẵn sàng | `503 Service Unavailable` | Retry có giới hạn và chỉ khi an toàn |

**Không có một status code duy nhất bắt buộc cho mọi lỗi operation JSON Patch.** Với phép `test` thất bại do dữ liệu đã đổi, một hợp đồng có thể chọn `409`; một hợp đồng khác chọn `422` cho tài liệu patch không áp dụng được. Quan trọng là hành vi nhất quán, mã lỗi máy đọc được và phân biệt với **`412` của điều kiện HTTP**.

Ví dụ lỗi dùng Problem Details:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/patch-conflict",
  "title": "Patch cannot be applied",
  "status": 409,
  "detail": "Expected status draft, but the order is submitted.",
  "code": "PATCH_TEST_FAILED",
  "path": "/status"
}
```

`code` và `path` ở đây là **trường mở rộng do API minh họa quy định**, không phải bắt buộc của Problem Details. `type` cũng là URI tài liệu giả định; server phải kiểm tra quyền trước khi trả giá trị hiện hành của một trường nhạy cảm.

## 11. ETag và If-Match: tránh lost update trong cả hai kiểu patch

Giả sử A và B đều GET một đơn với `ETag: "order-rev-7"`.

- A sửa `shippingAddress.unit` bằng Merge Patch, server cập nhật lên rev-8.
- B vẫn dùng bản cũ để sửa `tags` và gửi một patch không biết sự thay đổi của A.

Một patch B tác động đúng trường khác **có thể** không làm mất thay đổi của A, nhưng nếu B gửi lại cả object/mảng cũ hoặc có các guard liên quan, **lost update** vẫn xảy ra. Với mảng, nguy cơ đặc biệt rõ vì Merge Patch **thay nguyên mảng** và JSON Patch theo **index phụ thuộc vị trí**.

Cách bảo vệ phổ biến:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"tags":["gift","fragile","sale"]}
```

Nếu A đã cập nhật trước, server đánh giá `If-Match` và trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Resource version is stale",
  "status": 412,
  "code": "STALE_RESOURCE"
}
```

Client nên GET lại, so sánh tình trạng mới và quyết định có tạo patch mới không. **Không tự động phát lại tài liệu patch cũ** nếu có thể xóa hay ghi đè thay đổi vừa xuất hiện.

### `test` có thay thế `If-Match` được không?

Không hoàn toàn:

- JSON Patch `test` kiểm tra **giá trị ở một hoặc một số path**, ví dụ `status` còn `draft`.
- `If-Match` kiểm tra **validator của representation tại target URI** theo HTTP, thường dùng strong ETag để phòng ghi đè.
- `test` không bảo đảm những field không kiểm tra vẫn như client từng đọc; `If-Match` có thể phát hiện thay đổi representation rộng hơn.
- `If-Match` không biểu đạt mọi guard nghiệp vụ như “chỉ cho đổi địa chỉ khi đơn chưa bàn giao” nếu server cần kiểm tra thêm state.

Hai cơ chế **bổ sung** nhau. Server cần gắn việc kiểm tra với thao tác ghi atomically, không check một lần rồi cho phép request khác sửa dữ liệu trước lúc commit.

### ETag là chuỗi opaque

Dù ETag ở ví dụ có dạng `"order-rev-7"`, client không được tự tách số 7 rồi cộng 1 để dự đoán ETag mới. Khi API trả ETag mới, hãy lưu **nguyên giá trị** để dùng trong `If-Match`. Thực thi PATCH có điều kiện phải hiểu strong/weak validator đúng quy tắc HTTP; weak ETag không phù hợp cho `If-Match` cần so khớp mạnh.

## 12. Idempotency và retry: tính chất của thao tác, không chỉ method

**PATCH là phương thức không safe và không idempotent theo mặc định**. Nhưng **một tài liệu patch cụ thể có thể có hiệu ứng idempotent** khi lặp lại, tùy cấu trúc và điều kiện.

### Merge Patch thường đưa về cùng trạng thái cuối

Ví dụ:

```json
{"shippingAddress":{"unit":"B2"}}
```

Áp dụng lần đầu biến `unit` thành `B2`. Áp dụng lại trên trạng thái đó thường vẫn là `B2`. Với Merge Patch thuần, các field được gán cùng giá trị và việc xóa field không còn tồn tại cũng thường cho cùng kết quả cuối.

Nhưng **không nên suy ra mọi API dùng Merge Patch đều retry vô điều kiện được**:

- Server có thể phát event, gửi email hoặc cập nhật metadata trên mỗi request.
- Resource có thể đã được client khác sửa giữa hai lần.
- `If-Match` cũ có thể khiến retry sau commit trả `412`.
- Patch liên quan trạng thái nghiệp vụ có thể chỉ hợp lệ ở một giai đoạn.

### JSON Patch có thể không idempotent

Ví dụ thêm tag vào cuối mảng:

```json
[
  {"op":"add","path":"/tags/-","value":"urgent"}
]
```

Nếu gửi hai lần, mảng có thể thành:

```json
{"tags":["gift","urgent","urgent"]}
```

Điều này xảy ra vì `add` vào cuối mảng **thêm phần tử**, không bảo đảm uniqueness.

Ngược lại, phép `replace` một giá trị object bằng cùng giá trị thường có trạng thái cuối lặp lại giống nhau, nếu path vẫn tồn tại. `remove` có thể thành công lần đầu rồi lỗi ở lần sau vì path đã không còn; `move` và index-array operations cũng phải xét từng trường hợp.

### Khi response bị mất

```mermaid
sequenceDiagram
  participant C as Client
  participant S as API
  participant D as Database
  C->>S: PATCH với If-Match rev-7
  S->>D: Kiểm tra + cập nhật atomically
  D-->>S: Commit rev-8
  S--xC: 200 OK rev-8 (mất phản hồi)
  Note over C: Không biết request đã commit hay chưa
  C->>S: GET lại resource / tra operation
  S-->>C: 200 OK, ETag rev-8
  Note over C: Đối chiếu kết quả trước khi retry
```

Một client **không nên kết luận “timeout nghĩa là chưa sửa gì”**. Nếu API cho phép request key, có thể dùng `Idempotency-Key` theo chính sách riêng để nhận lại kết quả cùng thao tác mà không áp dụng side effect lần hai. Kết hợp với GET/ETag hoặc operation status để đối soát khi kết quả chưa rõ.

## 13. Validation, schema và kiểm tra quyền phải áp dụng sau patch

Một patch document có thể đúng cú pháp nhưng tạo ra trạng thái **không hợp lệ**.

Giả sử server cho phép sửa địa chỉ nhưng không cho sửa `id` và `totalAmount` từ phía client. Request:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/totalAmount","value":1},
  {"op":"replace","path":"/status","value":"delivered"}
]
```

Tài liệu có thể hợp lệ về cấu trúc JSON Patch; **server vẫn phải từ chối** vì hai thay đổi vi phạm quyền hoặc vòng đời. Validation thường gồm:

1. **Kiểm tra cú pháp/format patch:** media type, JSON parser, các operation hợp lệ và trường bắt buộc.
2. **Kiểm tra path/field allowlist:** chỉ cho sửa trường được công bố; chặn read-only field, metadata bảo mật hoặc đường dẫn ngoài scope.
3. **Kiểm tra quyền:** actor có quyền sửa resource này và trường/hành động này không?
4. **Áp dụng lên bản dự kiến:** không sửa trực tiếp bản đã commit khi chưa biết toàn bộ patch có hợp lệ.
5. **Validate schema kết quả:** kiểu dữ liệu, field bắt buộc, phạm vi, format, số lượng phần tử.
6. **Validate business invariant:** trạng thái, số tiền, số lượng, quyền sở hữu và các quy tắc giữa trường.
7. **Bảo vệ concurrency:** precondition/transaction; commit toàn bộ hoặc từ chối toàn bộ.

### Mass assignment và dữ liệu do server sở hữu

Nếu server tự động merge toàn bộ object từ request vào database model, client có thể thử sửa:

```json
{
  "id": "ord_other",
  "tenantId": "tenant_other",
  "isAdmin": true,
  "totalAmount": 0,
  "status": "delivered"
}
```

Đây là ví dụ **các trường không nên cho sửa chỉ vì client gửi vào**. Dù là Merge Patch hay JSON Patch, server phải có danh sách trường/đường dẫn được phép cập nhật, kiểm tra theo quyền và trạng thái. Không được tin token hợp lệ là đủ quyền cho mọi field.

### Những lỗi bảo mật đặc thù

- **JSON Pointer injection / path traversal trong cấu trúc:** parse và kiểm tra path đúng chuẩn; không nối path vào đường dẫn filesystem hay câu lệnh khác.
- **Prototype pollution:** ở môi trường JavaScript, xử lý tên thuộc tính đặc biệt như `__proto__`, `constructor`, `prototype` an toàn; không dùng deep-merge không tin cậy trực tiếp lên object quản lý cấu hình/quyền.
- **Quá tải parser/patch:** giới hạn byte body, độ sâu object, số operation, kích thước array và chi phí thao tác.
- **JSON có tên thuộc tính trùng:** parser/validator có thể xử lý khác nhau; server nên định nghĩa chính sách từ chối hoặc chuẩn hóa để tránh bất nhất.
- **Đua điều kiện quyền:** kiểm tra người có quyền với phiên bản và resource thực tế ngay lúc commit, không chỉ ở thời điểm request bắt đầu.
- **Thông tin lỗi:** không trả giá trị nhạy cảm hiện hành tại `path` cho user không có quyền xem.

## 14. Thiết kế API công bố cả hai định dạng

Một API có thể hỗ trợ cả Merge Patch và JSON Patch ở cùng `PATCH /v1/orders/{id}`, nhưng **không buộc phải làm vậy**.

### Ví dụ OpenAPI 3.1 rút gọn

```yaml
paths:
  /v1/orders/{orderId}:
    patch:
      summary: Update a draft order
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: If-Match
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              description: >
                Only documented editable fields are allowed.
                Null removes a member; arrays are replaced.
          application/json-patch+json:
            schema:
              type: array
              items:
                type: object
                required: [op, path]
                properties:
                  op:
                    type: string
                    enum: [add, remove, replace, move, copy, test]
                  path:
                    type: string
      responses:
        '200':
          description: Updated order representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '204':
          description: Updated with no response body
        '409':
          description: Patch conflicts with resource state
        '412':
          description: If-Match precondition failed
        '415':
          description: Patch media type not supported
```

Đây là **bản minh họa vị trí khai báo media type**, không phải schema đầy đủ để phân biệt tất cả yêu cầu `value` và `from` theo từng `op`. Một hợp đồng thực tế cần định nghĩa chi tiết các operation được phép, đường dẫn được phép, lỗi, ETag, tính nguyên tử và quyền.

### Khi nào chỉ nên hỗ trợ một định dạng?

| Nhu cầu | Gợi ý lựa chọn |
|---|---|
| Chỉ sửa một số field của object theo giá trị cuối | **Merge Patch** thường đơn giản |
| Không có thao tác thêm/xóa riêng phần tử array | Merge Patch có thể đủ |
| Cần đặt JSON `null` nhưng không xóa field | **JSON Patch** phù hợp hơn |
| Cần chèn/di chuyển/xóa theo index trong array | **JSON Patch** |
| Cần `test` một số field trước thao tác | **JSON Patch** với `test`; kết hợp ETag khi cần |
| Có nhiều phần tử có ID, cập nhật theo membership | Cân nhắc **subresource/action theo ID**, không nhất thiết chọn JSON Patch index |
| Client chủ yếu là đối tác ít thư viện xử lý JSON Pointer | Merge Patch có thể giảm độ phức tạp |
| Muốn tránh ghi đè do nhiều client sửa mảng | ETag/conditional update bắt buộc; format riêng không tự giải quyết |

**Không chọn JSON Patch chỉ vì “mạnh hơn”.** Khả năng thao tác theo path và thứ tự đem lại biểu đạt chính xác nhưng làm tăng yêu cầu validate, xử lý lỗi, bảo mật và hiểu index. Nếu nhu cầu chỉ là đổi số điện thoại hoặc ghi chú, Merge Patch thường dễ tiếp cận hơn.

## 15. Hiệu năng, payload và tương thích

### Kích thước payload

Với một object nhiều trường, Merge Patch thường gọn:

```json
{"shippingAddress":{"unit":"B2"}}
```

JSON Patch biểu diễn cùng thay đổi dài hơn nhưng tường minh:

```json
[{"op":"replace","path":"/shippingAddress/unit","value":"B2"}]
```

Tuy nhiên, với mảng lớn chỉ cần chèn một item, Merge Patch phải gửi **toàn bộ mảng mới**, còn JSON Patch có thể gửi một operation ngắn. Kích thước body phụ thuộc workload, không thể khẳng định một định dạng luôn nhẹ hơn.

### Chi phí xử lý

- Merge Patch có thể cần merge object đệ quy, validate kết quả và thay mảng lớn.
- JSON Patch cần parse JSON Pointer, áp dụng tuần tự, kiểm tra tồn tại của path, và rollback khi lỗi.
- Cả hai cần transaction/optimistic concurrency, schema/business validation và audit.
- Operation theo index trên mảng lớn có thể gây chi phí dịch phần tử; cần giới hạn và đo trên workload thực tế.
- Khi API cập nhật sâu trong database, server có thể vẫn phải đọc và ghi lại resource, bất kể patch body chỉ nhỏ vài byte.

Đo p95/p99 latency, số operation, kích thước payload, contention lock, CPU parse và số lần retry. Không mặc định dùng PATCH thay PUT sẽ luôn nhanh hơn hoặc an toàn hơn.

### Tương thích và thay đổi schema

Path trong JSON Patch như `/shippingAddress/unit` gắn chặt với **cấu trúc cụ thể của representation**. Nếu đổi tên field thành `apartment`, các JSON Patch document cũ có thể thất bại. Merge Patch cũng phụ thuộc tên field, nhưng ít bộc lộ thứ tự thao tác và path sâu khi sửa đơn giản.

Một số rủi ro thay đổi:

- Thêm field mới vào object có thể tương thích với Merge Patch cũ nếu server giữ các trường không gửi, nhưng **không đảm bảo** tương thích với validation nghiêm ngặt hoặc consumer khác.
- Đổi object thành array hoặc ngược lại thay đổi mạnh ngữ nghĩa Merge Patch.
- Đổi cấu trúc mảng, vị trí hay sort có thể làm JSON Patch theo index sai mục tiêu.
- Chuyển field từ optional sang required khiến phép xóa bằng Merge Patch `null` hay JSON Patch `remove` bị từ chối.
- Đổi ngữ nghĩa của `null` hoặc thêm default khác đi ảnh hưởng contract.
- Các public field được tính từ nhiều nguồn không nên tự nhiên trở thành editable chỉ vì xuất hiện trong response.

Khi đổi schema, nên kiểm thử compatibility của **cả các patch document mà consumer đang gửi**, không chỉ kiểm thử GET response.

## 16. Đề xuất quy trình triển khai an toàn

```mermaid
flowchart TD
  A["Nhận PATCH /resource"] --> B["Xác thực + kiểm tra quyền<br/>trên resource đích"]
  B --> C{"Content-Type được hỗ trợ?"}
  C -->|Không| D["415"]
  C -->|Có| E["Parse patch theo đúng media type"]
  E --> F{"Cấu trúc/path/op hợp lệ?"}
  F -->|Không| G["400 hoặc lỗi tài liệu phù hợp"]
  F -->|Có| H["Đọc bản hiện hành + ETag<br/>trong cơ chế kiểm soát concurrency"]
  H --> I{"If-Match còn đúng?"}
  I -->|Không| J["412"]
  I -->|Có| K["Áp dụng lên bản dự kiến<br/>theo RFC tương ứng"]
  K --> L{"Patch áp dụng thành công<br/>và kết quả hợp lệ?"}
  L -->|Không| M["409 / 422 / 403 tùy nguyên nhân"]
  L -->|Có| N["Commit atomically,<br/>ghi revision / audit / outbox"]
  N --> O["200 hoặc 204<br/>và ETag mới nếu có"]
```

Sơ đồ thể hiện **một cách tổ chức hợp lý**, không phải thứ tự bắt buộc trong mọi server; kiểm tra quyền và tình trạng tài nguyên có thể cần phối hợp với transaction và policy tiết lộ tồn tại. Không được đọc tài nguyên không có quyền chỉ để xuất lỗi chứa dữ liệu nhạy cảm.

Một pseudocode minh họa:

```typescript
async function patchOrder(
  actor: Actor,
  orderId: string,
  contentType: string,
  ifMatch: string,
  body: unknown
) {
  return database.transaction(async tx => {
    const current = await tx.orders.loadForUpdate(orderId);
    authorize(actor, "update", current);

    assertStrongEtagMatches(ifMatch, current); // Nếu sai -> 412
    const instructions = parsePatch(contentType, body);
    validatePatchPaths(instructions, actor, current);

    const candidate = applyAtomicallyToCopy(current, instructions);
    validateOrderSchema(candidate);
    validateBusinessInvariants(current, candidate);

    const saved = await tx.orders.replace(orderId, candidate);
    await tx.outbox.recordOrderChanges(current, saved);
    return saved;
  });
}
```

Đây là **pseudocode**, không phải thư viện JSON Patch hoàn chỉnh. Trong triển khai thực tế, cần bảo đảm ETag được đánh giá với **representation đích đúng chuẩn**, validation chống mass assignment và state race được thực thi nhất quán, và công việc phát event diễn ra an toàn sau commit.

## 17. Bài tập thực hành: dự đoán hành vi và lỗi

Giả sử tài nguyên ban đầu:

```json
{
  "status": "draft",
  "profile": {"name": "Lan", "phone": "0900"},
  "tags": ["gift", "fragile"],
  "optionalNote": "call first"
}
```

**Câu 1.** Merge Patch `{"profile":{"name":"Mai"}}` để lại giá trị `phone` là gì? Nếu dùng JSON Patch `replace` tại `/profile` bằng object chỉ chứa `name` thì sao?

**Câu 2.** Merge Patch `{"optionalNote":null}` tạo giá trị `null` hay xóa field? Nếu muốn field giữ nguyên với giá trị `null`, nên dùng cách nào?

**Câu 3.** Merge Patch `{"tags":["gift"]}` có nghĩa xóa phần tử thứ hai hay thay toàn bộ mảng?

**Câu 4.** JSON Patch `[{"op":"add","path":"/tags/-","value":"urgent"}]` được gửi hai lần. Kết quả có thể là gì? Có tự idempotent không?

**Câu 5.** JSON Patch `[{"op":"remove","path":"/optionalNote"}]` đã thành công. Nếu gửi lại y nguyên sau đó, thao tác sẽ ra sao khi không có client khác sửa?

**Câu 6.** JSON Patch có `test` status là `draft` nhưng thực tế status đã `submitted`. Một operation `replace` đứng **trước `test`** có được commit không?

**Câu 7.** Client PATCH với `Content-Type: application/json` trên endpoint chỉ hỗ trợ hai chuẩn `application/merge-patch+json` và `application/json-patch+json`. Server có phải tự đoán không?

**Câu 8.** Client GET ETag `"rev-7"`, rồi người khác cập nhật thành `"rev-8"`. Client gửi Merge Patch với `If-Match: "rev-7"`. Lỗi nào phù hợp? Có nên retry patch cũ ngay không?

**Câu 9.** Một API yêu cầu client thêm field `middleName` với giá trị JSON `null`. Vì sao Merge Patch không diễn đạt tự nhiên yêu cầu này?

**Câu 10.** Với JSON Patch `{"op":"replace","path":"/a~1b","value":5}`, field nào được nhắm tới ở root object?

**Câu 11.** API cho phép JSON Patch sửa mảng role bằng `/roles/0`. Nếu `roles` vốn là set không có thứ tự, rủi ro nào phát sinh khi client khác thêm role?

**Câu 12.** Vì sao server vẫn phải kiểm tra schema, quyền và nghiệp vụ sau khi JSON Patch/JSON Merge Patch đã được áp dụng thành công về mặt cú pháp?

### Đáp án gợi ý

1. Merge Patch **giữ `phone: "0900"`** vì merge đệ quy. JSON Patch thay `/profile` bằng object chỉ chứa `name` nên **mất `phone`**.
2. Merge Patch **xóa `optionalNote`**. Muốn field tồn tại với JSON `null`, cân nhắc JSON Patch `replace`/`add` với `"value": null`, nếu schema cho phép.
3. **Thay toàn bộ mảng tags** bằng `["gift"]`; Merge Patch không có phép xóa riêng phần tử thứ hai.
4. Có thể thành `["gift","fragile","urgent","urgent"]`; `add` cuối mảng **không idempotent**.
5. `remove` trên path đã không còn tồn tại sẽ **thất bại**. Hợp đồng lỗi có thể dùng `409` hoặc `422` theo policy, không commit tác động khác.
6. **Không.** Toàn bộ JSON Patch phải là một tập thay đổi nguyên tử; `test` thất bại thì không commit nửa patch, dù `replace` đứng trước.
7. **Không.** `application/json` không xác định một trong hai thuật toán; server nên trả **`415`** theo hợp đồng thay vì đoán.
8. **`412 Precondition Failed`**. Client nên GET lại, so sánh trạng thái hiện hành trước khi quyết định tạo patch mới.
9. Trong Merge Patch object, giá trị `null` là tín hiệu **xóa thành viên** chứ không phải gán JSON null; cần định dạng/action khác hoặc thiết kế field khác.
10. Field có tên **`a/b`**, vì `~1` biểu diễn dấu `/` trong JSON Pointer.
11. Index có thể thay đổi khi serialization/order của set thay đổi; có thể sửa/xóa **nhầm role**. Dùng ID, membership subresource hoặc precondition phù hợp.
12. Thuật toán patch chỉ quyết định cách sửa cấu trúc JSON; nó **không biết** quyền, field read-only, chuyển trạng thái, tenant, số tiền hoặc invariant miền nghiệp vụ.

## 18. Checklist khi công bố endpoint PATCH

- [ ] Đã xác định **Content-Type được hỗ trợ**: Merge Patch, JSON Patch hoặc format riêng có tài liệu.
- [ ] Consumer phân biệt rõ **HTTP PATCH method** với định dạng tài liệu patch.
- [ ] Với Merge Patch, hiểu **null là xóa field** và **array được thay nguyên mảng**.
- [ ] Với JSON Patch, kiểm tra đúng `op`, `path`, `from`, `value` và **thứ tự thao tác**.
- [ ] JSON Pointer được escape/giải mã đúng, không dùng index làm ID cho tập không có thứ tự.
- [ ] Server không cho patch sửa field read-only, tenant, định danh hoặc giá trị nhạy cảm.
- [ ] Mọi operation và validation thuộc **một đơn vị commit nguyên tử**; không lưu nửa patch.
- [ ] Dùng strong ETag/`If-Match` hoặc cơ chế revision nguyên tử khi có concurrent update.
- [ ] Lỗi `400`, `403`, `409`, `412`, `415`, `422`, `428` có hợp đồng nhất quán.
- [ ] Hành vi retry và idempotency được xác định cho mỗi loại patch, nhất là sửa mảng.
- [ ] Có cách đối soát khi client timeout sau commit thành công.
- [ ] Đã kiểm thử nested object, field thiếu, `null`, mảng rỗng, index sai và `test` thất bại.
- [ ] Có giới hạn độ sâu, số operation, kích thước body và ngăn mass assignment/prototype pollution.
- [ ] Schema/API versioning tính đến các patch document cũ đang được consumer sử dụng.
- [ ] Nếu công bố `Accept-Patch`, giá trị phản ánh chính xác những media type thực sự được server chấp nhận.

**Kết luận:** JSON Merge Patch và JSON Patch cùng phục vụ **cập nhật một phần tài nguyên**, nhưng mang hai ngữ nghĩa khác nhau. **Merge Patch** phù hợp khi client chủ yếu gửi các thuộc tính cần có giá trị mới, chấp nhận `null` nghĩa là xóa và mảng bị thay toàn bộ. **JSON Patch** phù hợp khi cần chuỗi thao tác rõ ràng trên đường dẫn, chỉnh từng phần tử mảng, di chuyển/sao chép hoặc kiểm tra giá trị trước khi sửa. Dù chọn định dạng nào, API vẫn cần hợp đồng media type, validation, phân quyền, atomicity, ETag/If-Match và retry đúng để bảo đảm an toàn, nhất quán và tương thích khi nhiều hệ thống cùng cập nhật dữ liệu.
