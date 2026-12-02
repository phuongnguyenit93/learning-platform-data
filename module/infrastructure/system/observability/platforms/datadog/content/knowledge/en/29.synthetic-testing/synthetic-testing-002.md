# Thiết kế assertion về trạng thái, nội dung và thời gian phản hồi

Một phép kiểm thử tổng hợp chỉ có ý nghĩa khi điều kiện thành công phản ánh điều người dùng cần làm được. Máy chủ trả lời nhanh với mã `200` nhưng gửi trang đăng nhập thay cho dữ liệu sản phẩm vẫn là một kết quả sai. Máy chủ trả đúng sản phẩm sau tám giây cũng có thể vi phạm cam kết phục vụ dù không có lỗi HTTP.

Trong Datadog, assertion là điều kiện dùng để đánh giá kết quả của một lần thực thi. Bài học này xây dựng assertion cho HTTP API rồi mở rộng cách suy nghĩ sang kiểm thử trình duyệt. Mục tiêu là thiết kế được một phép kiểm tra phát hiện đúng lỗi cần quan tâm, có bằng chứng để điều tra và không quá nhạy với những thay đổi vô hại.

Các tên dịch vụ, URL, sản phẩm, thời gian và kết quả trong bài đều là ví dụ học tập. Ngưỡng `1500 ms` không phải khuyến nghị chung của Datadog. Khi áp dụng, đội sở hữu phải xác định hợp đồng API, dữ liệu mẫu và ngân sách thời gian của hệ thống thực tế.

## 1. Ba câu hỏi cần trả lời cho mỗi lần chạy

Một kiểm tra HTTP hữu ích thường cần trả lời ba câu hỏi độc lập:

| Nhóm assertion | Câu hỏi | Ví dụ mong đợi | Lỗi có thể bị bỏ sót nếu thiếu |
| --- | --- | --- | --- |
| Trạng thái | Yêu cầu nhận được loại phản hồi nào? | HTTP `200` | Dịch vụ trả `503` nhưng body vẫn có tên sản phẩm |
| Nội dung | Phản hồi có đúng dữ liệu hoặc trạng thái nghiệp vụ? | Đúng SKU, đang bán, đúng tiền tệ | HTTP `200` chứa sản phẩm khác |
| Thời gian | Kết quả có đến trong ngân sách đã chọn? | Nhỏ hơn `1500 ms` | Nội dung đúng nhưng quá chậm để sử dụng |

Trong mô hình của ví dụ:

```text
Lần chạy đạt
    = yêu cầu thực thi được
    AND mã HTTP đúng
    AND nội dung đúng hợp đồng
    AND thời gian phản hồi < 1500 ms
```

Ba nhóm không thay thế nhau. Không thể lấy độ trễ thấp để bù cho sai tiền tệ; cũng không thể lấy HTTP thành công để suy ra trang đã hiển thị đúng.

Cần phân biệt thêm hai kết quả: **lần thực thi đạt assertion** và **monitor đang ở trạng thái OK**. Monitor còn đánh giá kết quả qua lịch chạy, retry, vị trí và điều kiện cảnh báo. Vì vậy, khi điều tra hãy mở chi tiết lần chạy trước khi kết luận một assertion có tác dụng hay không.

## 2. Bắt đầu từ hợp đồng có thể kiểm chứng

Giả sử đội Catalog cần kiểm tra sản phẩm mẫu `obs-synthetic-item` qua endpoint:

```http
GET /api/catalog/items/obs-synthetic-item HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Đội tạo riêng sản phẩm này cho quan sát vận hành. Sản phẩm có dữ liệu ổn định, không đưa vào chương trình giảm giá và không phụ thuộc tồn kho thực của khách hàng. Endpoint chỉ đọc; một lần chạy không tạo đơn, gửi thư hay thực hiện thanh toán.

Một phản hồi hợp lệ được thiết kế như sau:

```json
{
  "item": {
    "sku": "obs-synthetic-item",
    "status": "active",
    "available": true,
    "price": {
      "amount": 159000,
      "currency": "VND"
    }
  },
  "meta": {
    "request_id": "example-request-71",
    "generated_at": "2026-11-29T02:00:00Z"
  }
}
```

Hợp đồng giám sát được viết trước khi chọn comparator trong giao diện:

| Thành phần | Điều kiện trong ví dụ | Lý do |
| --- | --- | --- |
| Phương thức | `GET` | Theo dõi đường đọc sản phẩm |
| URL | Đúng host, đúng đường dẫn SKU | Tránh kiểm tra một trang hoặc môi trường khác |
| HTTP status | Chính xác `200` | Đường đọc này phải trả representation của sản phẩm |
| Content type | Phù hợp JSON | Phát hiện trang HTML hoặc representation sai |
| SKU | Chính xác `obs-synthetic-item` | Xác nhận đối tượng được hỏi |
| Trạng thái | `active` và `available: true` | Xác nhận sản phẩm mẫu có thể được sử dụng |
| Giá | Số nguyên `159000`, tiền tệ `VND` | Xác nhận dữ liệu mẫu và kiểu dữ liệu |
| Thời gian phản hồi | Nhỏ hơn `1500 ms` | Ngân sách đường đọc đã thống nhất |
| Request timeout | `5 s` | Giới hạn chờ kỹ thuật của yêu cầu trong ví dụ |
| Trường biến động | Không so khớp toàn bộ request ID, thời điểm | Tránh báo lỗi chỉ vì dữ liệu theo từng lần chạy |

Nếu sản phẩm mẫu không được quản lý ổn định, assertion giá cố định sẽ nhanh chóng trở thành nguồn nhiễu. Khi đó phải sửa cách quản lý fixture hoặc thay mục tiêu kiểm tra theo hợp đồng thật. Không nên tự ý bỏ kiểm tra giá chỉ vì chưa biết ai thay đổi dữ liệu.

Hãy đặt thêm câu hỏi về góc nhìn: phép kiểm tra công khai cần đi qua CDN và gateway giống người dùng hay chỉ kiểm tra origin? Một phép đo từ mạng nội bộ đến origin có thể hữu ích cho chẩn đoán, nhưng không chứng minh đường công khai hoạt động đúng. URL, DNS, vị trí chạy, tài khoản và header là một phần của hợp đồng đo.

## 3. Assertion trạng thái: chọn mã đúng cho từng tình huống

### 3.1. Kiểm tra điều được chấp nhận

Đối với endpoint mẫu, điều kiện `status code is 200` mô tả chính xác hợp đồng. Điều kiện “không phải `500`” quá rộng: `401`, `404`, `429` và một trang chuyển hướng vẫn có thể vượt qua nó.

Cũng không nên mặc định chấp nhận mọi mã `2xx`. Một endpoint được yêu cầu trả dữ liệu sản phẩm mà trả `204` đã mất phần representation cần sử dụng. Một endpoint đặt tác vụ nền trả `202` lại có thể hoàn toàn đúng tại bước tiếp nhận.

Theo HTTP Semantics, `202` biểu thị đã nhận để xử lý, chưa bảo đảm xử lý hoàn tất; `204` không mang nội dung phản hồi. Vì vậy, assertion phải theo ý nghĩa endpoint. Các phản hồi cho `HEAD` và mã `304` cũng không phù hợp để kiểm tra JSON body như một phản hồi `GET 200`. [RFC 9110 về nội dung phản hồi và status code](https://httpwg.org/specs/rfc9110.html#status.202).

Ví dụ với tác vụ xuất báo cáo:

```text
Bước 1: Gửi yêu cầu tạo báo cáo
        Mong đợi: HTTP 202 và có mã tác vụ hợp lệ

Bước 2: Đọc trạng thái đúng mã tác vụ
        Mong đợi cuối cùng: state = completed

Bước 3: Đọc kết quả
        Mong đợi: đúng loại báo cáo và dữ liệu cần thiết
```

Nếu chỉ kiểm tra bước 1, tên bài kiểm thử nên thể hiện “tiếp nhận yêu cầu xuất báo cáo”. Đặt tên “xuất báo cáo thành công” sẽ làm người trực vận hành hiểu quá phạm vi đã chứng minh.

### 3.2. Khi có nhiều trạng thái hợp lệ

Có trường hợp hợp đồng thật chấp nhận nhiều mã. Chẳng hạn, một kiểm tra chuyên theo dõi chuyển hướng có thể chấp nhận một tập mã được xác định rõ. Khi cần biểu diễn một tập bằng regex, hãy giới hạn toàn bộ giá trị, ví dụ `^(200|302)$`, thay vì một mẫu rộng như `2`.

Tuy nhiên, không được thêm `302` chỉ để một kiểm tra API đang trả về trang đăng nhập trở lại màu xanh. Trước hết phải xác định bài kiểm tra muốn theo dõi:

- Endpoint dữ liệu sau khi xác thực.
- Cơ chế chuyển hướng chưa đăng nhập.
- Hay hành trình đăng nhập hoàn chỉnh.

Ba mục tiêu cần ba hợp đồng khác nhau. Gộp chúng vào một tập mã chấp nhận có thể làm mất khả năng phát hiện lỗi xác thực.

### 3.3. Quyết định theo chuyển hướng phải có chủ đích

Với ví dụ Catalog, đội chọn kiểm tra trực tiếp URL JSON và không theo chuyển hướng. Nếu gateway chuyển yêu cầu sang một trang HTML, kiểm tra cần thất bại.

Nếu muốn kiểm tra hành trình có chuyển hướng, hãy xác định cả điểm đến và kết quả cuối. Đừng dừng ở việc nhận được một `200` sau chuyển hướng, bởi trang cuối có thể là đăng nhập, thông báo bảo trì hoặc một trang mặc định. Khi bật theo chuyển hướng, cách đọc độ trễ cũng phải tính tới đường đi đã thay đổi.

## 4. Assertion nội dung: kiểm tra ý nghĩa cần dùng

### 4.1. Một chuỗi có mặt chưa chứng minh dữ liệu đúng

Giả sử dùng `body contains obs-synthetic-item`. Phản hồi sau vẫn có chuỗi đó:

```json
{
  "error": {
    "code": "ITEM_NOT_AVAILABLE",
    "message": "obs-synthetic-item is unavailable"
  }
}
```

Nếu hệ thống mắc lỗi trả body này với HTTP `200`, cả status và phép tìm chuỗi đơn giản đều có thể đạt. Cần xác định vị trí dữ liệu và trạng thái tích cực mong đợi.

Tương tự, `body does not contain error` có thể vượt qua một body rỗng, một tài liệu HTML hoặc JSON có trường lỗi tên khác. Assertion phủ định có ích khi bổ sung cho kết quả tích cực, chẳng hạn xác nhận không hiện thông báo thất bại sau khi đã xác nhận đúng đơn hàng. Nó không nên là bằng chứng thành công duy nhất.

### 4.2. Chọn phần ổn định và quan trọng

So khớp nguyên body chỉ thích hợp khi toàn bộ payload thực sự là hợp đồng ổn định. Đối với JSON mẫu, thay đổi `request_id`, thời điểm tạo hoặc thứ tự các key không làm sản phẩm sai.

Có thể chia trường dữ liệu thành ba nhóm:

| Nhóm | Cách kiểm tra phù hợp với ví dụ |
| --- | --- |
| Định danh hoặc kết quả bắt buộc | Kiểm tra giá trị cụ thể: SKU, trạng thái, tiền tệ |
| Giá trị có quy tắc nhưng thay đổi | Kiểm tra kiểu, định dạng hoặc quan hệ phù hợp |
| Metadata không quyết định thành công | Không cố định giá trị mỗi lần chạy |

Điều này không có nghĩa metadata luôn không quan trọng. Nếu bài kiểm tra nhắm tới tương quan request, có thể cần một request ID không rỗng. Nếu nhắm tới độ mới dữ liệu, cần một quy tắc riêng cho thời gian. Hãy thêm điều kiện vì mục tiêu kiểm tra, không chỉ vì trường đó đang có trong preview.

Với dữ liệu tiền, phải biết đơn vị. `159000` trong ví dụ là số nguyên VND theo hợp đồng ứng dụng. Một hệ thống dùng đơn vị nhỏ nhất của tiền tệ hoặc lưu dưới dạng chuỗi cần assertion tương ứng. Chuyển mọi thứ sang chuỗi rồi so sánh có thể che mất thay đổi kiểu khiến ứng dụng tiêu thụ dữ liệu bị lỗi.

### 4.3. JSONPath, JSON Schema hay JavaScript?

Datadog HTTP tests có assertion cho status, header, body và response time; body hỗ trợ JSONPath, XPath và JSON Schema. JavaScript assertion đọc body qua `JSON.parse(dd.response.body)` rồi dùng `dd.expect()` hoặc các kiểu assertion Chai được hỗ trợ. Ngưỡng response time nhập theo mili giây. [Tài liệu HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Trong bài này, chọn công cụ theo độ phức tạp của điều kiện:

| Nhu cầu | Lựa chọn gợi ý | Điều cần chú ý |
| --- | --- | --- |
| Một trường JSON có giá trị cố định | JSONPath tới trường đó | Kiểm tra kết quả chọn được và cách comparator xử lý kiểu |
| Cấu trúc và kiểu của nhiều trường | JSON Schema | Khai báo rõ trường bắt buộc |
| Quan hệ giữa nhiều giá trị hoặc tập phần tử | JavaScript assertion | Tách điều kiện để đọc được nguyên nhân thất bại |
| Văn bản ngắn có định dạng ổn định | Chuỗi hoặc regex | Tránh tìm từ quá chung |
| Nội dung bất biến từng byte | So khớp toàn bộ hoặc hash | Không dùng cho payload có timestamp biến động |

Các đường dẫn dưới đây mô tả dữ liệu muốn chọn, không phải payload dùng để import một test qua API:

```text
$.item.sku              -> đúng SKU sản phẩm mẫu
$.item.status           -> active
$.item.available        -> boolean true
$.item.price.amount     -> số nguyên 159000
$.item.price.currency   -> VND
```

Khi dùng JSONPath trong giao diện, hãy thử cả phản hồi đúng và phản hồi thiếu trường. Không mặc định rằng một kết quả rỗng, một danh sách một phần tử và một scalar sẽ được comparator đối xử giống nhau. Với điều kiện khó đọc hoặc phụ thuộc vào kiểu, một assertion JavaScript tường minh thường dễ giải thích hơn.

### 4.4. Schema phải thể hiện điều bắt buộc

Trong JSON Schema, khai báo một trường trong `properties` chưa làm trường đó bắt buộc xuất hiện. Cần dùng `required`. Việc cho phép trường bổ sung cũng cần có chủ đích; cấm mọi trường mới có thể gây thất bại khi API thêm metadata tương thích ngược. [JSON Schema: object, properties và required](https://json-schema.org/understanding-json-schema/reference/object).

Ví dụ dưới đây mô tả một phần hợp đồng dữ liệu mẫu. Đây là schema học tập; khi dùng trong Datadog phải xác nhận dialect và các keyword được bộ kiểm tra của tính năng hiện tại hỗ trợ.

```json
{
  "type": "object",
  "required": ["item"],
  "properties": {
    "item": {
      "type": "object",
      "required": ["sku", "status", "available", "price"],
      "properties": {
        "sku": {
          "type": "string",
          "enum": ["obs-synthetic-item"]
        },
        "status": {
          "type": "string",
          "enum": ["active"]
        },
        "available": {
          "type": "boolean",
          "enum": [true]
        },
        "price": {
          "type": "object",
          "required": ["amount", "currency"],
          "properties": {
            "amount": {
              "type": "integer",
              "enum": [159000]
            },
            "currency": {
              "type": "string",
              "enum": ["VND"]
            }
          }
        }
      }
    }
  }
}
```

Schema này chủ ý không cấm các trường bổ sung. Nếu API thêm `meta.cache_age`, phép kiểm tra vẫn tập trung vào điều kiện nghiệp vụ đã chọn. Ngược lại, thay `available` từ boolean thành chuỗi `"true"` phải thất bại vì đã thay đổi kiểu dữ liệu.

Một schema tổng quát chỉ yêu cầu `sku` là string có thể phát hiện lỗi cấu trúc nhưng chưa phát hiện trả nhầm sản phẩm. Cần phân biệt **hợp lệ về hình dạng** với **đúng đối tượng và kết quả**.

## 5. Ví dụ JavaScript assertion cho phản hồi Catalog

Đặt đoạn sau vào khu vực **JavaScript assertion sau phản hồi** của HTTP test. Giữ assertion status, content type và response time riêng để người đọc kết quả nhận ra lớp nào thất bại.

```javascript
const payload = JSON.parse(dd.response.body);

dd.expect(payload, "root must be a JSON object").to.be.an("object");
dd.expect(payload, "item is required").to.have.own.property("item");

const item = payload.item;

dd.expect(item, "item must be an object").to.be.an("object");
dd.expect(item, "sku is required").to.have.own.property("sku");
dd.expect(item.sku, "unexpected catalog fixture").to.equal("obs-synthetic-item");

dd.expect(item, "status is required").to.have.own.property("status");
dd.expect(item.status, "fixture must be active").to.equal("active");

dd.expect(item, "available is required").to.have.own.property("available");
dd.expect(item.available, "fixture must be available").to.equal(true);

dd.expect(item, "price is required").to.have.own.property("price");
dd.expect(item.price, "price must be an object").to.be.an("object");

dd.expect(item.price, "amount is required").to.have.own.property("amount");
dd.expect(
  Number.isInteger(item.price.amount),
  "amount must be an integer"
).to.equal(true);
dd.expect(item.price.amount, "unexpected fixture price").to.equal(159000);

dd.expect(item.price, "currency is required").to.have.own.property("currency");
dd.expect(item.price.currency, "unexpected currency").to.equal("VND");
```

Đoạn mã không cố định `meta.request_id` hoặc `meta.generated_at`. Nó chủ ý kiểm tra phần dữ liệu mà người dùng cần nhận được từ fixture.

Chai dùng `.equal()` cho so sánh nghiêm ngặt; chuỗi `"159000"` không bằng số `159000`. Các assertion kiểu và property giúp lỗi được phát hiện gần điều kiện vi phạm. [Chai: Expect/Should API](https://www.chaijs.com/api/bdd/).

Trong ví dụ này, một body HTML sẽ không parse được thành JSON. Một JSON thiếu `item` sẽ không vượt qua kiểm tra trường bắt buộc. Một sản phẩm khác nhưng đúng giá sẽ không vượt qua kiểm tra SKU. Đây là các thất bại có chủ đích.

Không bọc toàn bộ đoạn mã trong một `try/catch` rồi bỏ qua lỗi. Cũng không thay assertion bằng một câu lệnh chỉ tính biểu thức mà không yêu cầu kết quả đúng:

```javascript
// Biểu thức này chỉ tạo ra một boolean rồi bỏ đi:
payload.item.available === true;
```

Trong HTTP JavaScript assertion, hãy dùng assertion được hỗ trợ để phát sinh lỗi khi điều kiện sai. Đừng sao chép cơ chế `return` của browser JavaScript assertion sang HTTP test rồi mặc định hai nơi có cùng hợp đồng thực thi.

### 5.1. Khi phản hồi là danh sách

Nếu API trả một danh sách, kiểm tra `items[0]` có thể thất bại chỉ vì thứ tự thay đổi, hoặc vượt qua trong khi phần tử cần tìm không đúng. Hãy xác định phần tử bằng khóa nghiệp vụ.

Một biến thể minh họa, dùng cho API trả `items` thay vì `item`:

```javascript
const payload = JSON.parse(dd.response.body);

dd.expect(payload.items, "items must be an array").to.be.an("array");

const matches = payload.items.filter(
  (entry) => entry !== null
    && typeof entry === "object"
    && entry.sku === "obs-synthetic-item"
);

dd.expect(matches.length, "fixture must appear exactly once").to.equal(1);

const item = matches[0];
dd.expect(item.status, "fixture must be active").to.equal("active");
dd.expect(item.available, "fixture must be available").to.equal(true);
```

Đây là ví dụ thay thế cho cấu trúc danh sách, không phải phần nối thêm vào test dùng body `item` ở trên.

Điều kiện “đúng một phần tử” phát hiện cả mất dữ liệu lẫn trùng định danh. Nếu hợp đồng cho phép nhiều phiên bản cùng SKU, phải dùng khóa đầy đủ, chẳng hạn SKU cộng vùng hoặc phiên bản.

Cẩn thận với `every()`: một mảng rỗng có thể thỏa điều kiện mọi phần tử đều hợp lệ. Khi người dùng cần ít nhất một kết quả, hãy kiểm tra độ dài trước. Tương tự, “có bất kỳ sản phẩm nào đang active” không chứng minh sản phẩm được hỏi đang active.

## 6. Assertion thời gian: xác định đúng đồng hồ và ngân sách

### 6.1. Response time không chỉ là thời gian chạy mã ứng dụng

Một phép kiểm tra từ bên ngoài quan sát cả đường truyền tới dịch vụ. Với HTTP qua HTTPS không có chuyển hướng, có thể đọc độ trễ tổng theo các thành phần DNS, kết nối TCP, TLS, chờ byte đầu và tải body. Khi có chuyển hướng, Datadog tách thời gian chuyển hướng; các thành phần mạng khác phản ánh yêu cầu cuối. [Hướng dẫn timing của Synthetic API tests](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

Ví dụ đo giả định, đã quy đổi mọi thành phần sang mili giây:

```text
DNS                       25 ms
TCP                       45 ms
TLS                       75 ms
Chờ byte đầu             420 ms
Tải body                  35 ms
--------------------------------
Tổng phản hồi            600 ms
```

Một lần chạy khác có thể như sau:

```text
DNS                      900 ms
TCP                       45 ms
TLS                       75 ms
Chờ byte đầu             420 ms
Tải body                  35 ms
--------------------------------
Tổng phản hồi           1475 ms
```

Ở lần thứ hai, đường xử lý trong ứng dụng có thể chưa thay đổi nhưng thời gian nhìn từ probe đã tăng rõ. Nếu lần tiếp theo vượt `1500 ms`, assertion thời gian phải báo đúng việc vi phạm ngân sách quan sát được. Việc quy trách nhiệm cho DNS hay ứng dụng là bước điều tra tiếp theo.

Không so trực tiếp một duration APM phía server với tổng response time rồi kết luận phần chênh lệch là “Datadog đo sai”. Hai đồng hồ có điểm bắt đầu, kết thúc và phạm vi khác nhau. Cũng không gọi toàn bộ time to first byte là thời gian CPU của ứng dụng.

Khi dùng metric để lập dashboard, hãy xem đơn vị của metric và phép chuyển đổi trong widget. Việc nhập ngưỡng assertion theo ms không có nghĩa mọi chuỗi metric liên quan đều được hiển thị với cùng đơn vị.

### 6.2. Ngưỡng nên có căn cứ vận hành

Để chọn `1500 ms` cho ví dụ, đội cần một quyết định nghiệp vụ: người dùng phải nhận dữ liệu sản phẩm trong khoảng thời gian nào, từ vùng nào và với đường đi nào?

Một quy trình chọn ngưỡng có thể là:

1. Xác định trải nghiệm cần bảo vệ và phần thời gian dành cho API.
2. Đo đường hiện tại ở các vị trí cần phục vụ trong nhiều thời điểm.
3. Xem phân bố, các đợt biến động và điều kiện lạnh/nóng của hệ thống.
4. Chọn ngưỡng có thể hành động, thống nhất người sở hữu.
5. Kiểm tra rằng lỗi chậm cần phát hiện thực sự làm assertion thất bại.

Không lấy lần preview nhanh nhất rồi nhân một hệ số tùy ý. Cũng không lấy lần tệ nhất từng quan sát làm mức luôn chấp nhận được. Dữ liệu quá khứ giúp hiểu đường cơ sở; nó không tự tạo ra cam kết chất lượng.

Nếu một vị trí xa chậm hơn do khoảng cách địa lý, hãy xác định dịch vụ có cam kết phục vụ vùng đó hay không. Có thể cần nhóm kiểm tra và ngân sách theo vùng, nhưng thay đổi phải phản ánh cam kết thực tế. Không nên xóa vị trí duy nhất đang phát hiện vấn đề chỉ để trạng thái chung đẹp hơn.

### 6.3. Assertion độ trễ khác request timeout

Trong ví dụ:

```text
Ngân sách chất lượng: response time < 1500 ms
Giới hạn chờ yêu cầu: timeout = 5 s
```

Hai con số trả lời hai câu hỏi:

- `1500 ms`: kết quả còn đạt chất lượng yêu cầu hay không?
- `5 s`: probe chờ tối đa bao lâu trước khi dừng yêu cầu?

Với giới hạn trên, một phản hồi hợp lệ tới sau `2100 ms` đã có thể được dùng để đánh giá nội dung, nhưng assertion thời gian sẽ thất bại. Nếu không hoàn tất trong giới hạn chờ, lần chạy có thể báo timeout và chưa đủ dữ liệu để đánh giá các assertion body.

Đặt timeout bằng đúng ngân sách chất lượng có thể làm nhiều lần chậm chỉ còn bằng chứng “đã hết thời gian”, khó biết liệu cuối cùng dịch vụ trả nội dung đúng hay sai. Đặt timeout lớn hơn ngân sách một khoảng hợp lý giúp giữ thêm bằng chứng, nhưng vẫn phải phù hợp giới hạn thực thi của loại test và chi phí chờ.

Các lỗi `DNS`, `SSL`, `TIMEOUT` hoặc kết nối có thể xảy ra trước khi đánh giá body. Datadog phân biệt chúng với `INCORRECT_ASSERTION`, là trường hợp giá trị thực tế không thỏa điều kiện đã cấu hình. [API Testing Errors](https://docs.datadoghq.com/synthetics/api_tests/errors/).

### 6.4. Kiểm tra cả biên của comparator

Với comparator “nhỏ hơn `1500`”:

| Thời gian dùng để đánh giá | Kết quả mong đợi |
| --- | --- |
| `1499 ms` | Đạt |
| `1500 ms` | Không đạt |
| `1501 ms` | Không đạt |
| Không có phản hồi hoàn chỉnh | Lỗi thực thi hoặc timeout; không xem là đáp ứng ngân sách |

Bảng này mô tả toán tử trên giá trị thực tế dùng để đánh giá. Giá trị được giao diện làm tròn không nhất thiết đủ để tự tính lại kết quả ở sát biên.

Nếu yêu cầu nghiệp vụ dùng “không quá” thay cho “nhỏ hơn”, cần thống nhất cách diễn đạt và comparator được tính năng hỗ trợ. Không để tài liệu nói `<=` trong khi giao diện đang dùng `<`.

Một lần chạy dưới ngưỡng chỉ chứng minh lần chạy đó. Nó không chứng minh p95 hoặc p99 của toàn bộ lưu lượng người dùng đều tốt. Một dãy probe theo lịch cũng không có cùng phân bố thiết bị, kết nối và hành vi với RUM.

## 7. Đưa hợp đồng vào HTTP test trong Datadog

Phần này là hướng dẫn cấu hình bài mẫu, không phải lệnh tự động tạo test.

### 7.1. Khai báo request và ngữ cảnh

Tạo một HTTP API test cho URL của môi trường học tập được phép sử dụng. Chọn `GET`, gửi `Accept: application/json`, đặt tên thể hiện rõ đường kiểm tra, ví dụ:

```text
Catalog - đọc fixture obs-synthetic-item - HTTP
```

Các tag gợi ý:

```text
env:staging
service:catalog-api
team:catalog
journey:catalog-read
purpose:synthetic-fixture
```

Chọn vị trí phù hợp với mục tiêu. Nếu đang kiểm tra đường công khai, cần một đường truy cập công khai có ý nghĩa. Nếu endpoint chỉ tồn tại trong mạng riêng, cần probe có khả năng truy cập mạng đó.

Đặt request timeout thành `5 s` cho bài mẫu. Quyết định rõ việc theo chuyển hướng. Nếu API yêu cầu xác thực, dùng cơ chế quản lý biến và credential phù hợp với môi trường, không đưa secret vào tên test, URL mẫu hoặc thông báo lỗi.

### 7.2. Thêm các điều kiện đã chốt

Một cấu hình đọc được có thể gồm:

| Assertion | Thiết lập cho bài mẫu |
| --- | --- |
| Status code | `is 200` |
| Header `content-type` | `contains application/json` |
| Response time | `is less than 1500` |
| JavaScript | Đoạn xác nhận nội dung ở mục 5 |

Điều kiện header `contains application/json` trong bài là một kiểm tra thực dụng cho representation mẫu, đồng thời chấp nhận tham số như charset. Nếu hợp đồng cần kiểm tra media type chặt hơn, hãy bổ sung cách phân tích hoặc biểu thức thích hợp. Điều kiện header này không thay thế việc parse và kiểm tra body.

Datadog có thể tạo assertion cơ bản từ phản hồi preview. Hãy đối chiếu với hợp đồng trước khi lưu; phản hồi quan sát được tại thời điểm cấu hình chưa chắc là phản hồi đúng. JavaScript trước request cũng khác khu vực assertion sau phản hồi. [HTTP test configuration và assertions](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Ví dụ, nếu preview đang trả `503`, không giữ một assertion mới sinh có nghĩa “mong đợi `503`” cho bài kiểm tra khả năng đọc sản phẩm. Preview là bằng chứng về trạng thái hiện tại, không phải người quyết định tiêu chí thành công.

### 7.3. Chạy thử có đối chứng

Trước khi chọn lịch chạy và cảnh báo, cần chứng minh hai phía:

- Dữ liệu đúng với độ trễ phù hợp làm kiểm tra đạt.
- Dữ liệu hoặc độ trễ sai theo mục tiêu làm kiểm tra thất bại.

Thực hiện đối chứng trên môi trường học tập, mock hoặc fixture có thể điều khiển. Không cần làm hệ thống sản xuất chậm hoặc phá dữ liệu thật để xác nhận một comparator.

Lưu cùng bản thiết kế: mục tiêu, fixture, các lớp assertion, ngân sách thời gian và người sửa test khi hợp đồng thay đổi. Một bài kiểm tra không có người sở hữu sẽ dễ trở thành một cảnh báo bị tắt lâu dài.

## 8. Mở rộng sang kiểm thử trình duyệt

Một HTTP test đúng chưa chứng minh giao diện hiển thị đúng dữ liệu đó. Trang có thể tải thành công nhưng đang hiện skeleton, hiển thị giá cũ hoặc render sản phẩm khác.

Browser tests của Datadog có assertion về nội dung phần tử, thuộc tính, sự hiện diện, URL và JavaScript. Hành trình cần kết thúc bằng assertion xác nhận trạng thái cuối. JavaScript assertion trên trình duyệt yêu cầu `return`; giá trị trả về được chuyển thành boolean. [Browser Testing Steps](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/).

Một hành trình Catalog có thể được thiết kế:

```text
Mở trang Catalog
  -> tương tác với trường tìm kiếm
  -> nhập SKU sản phẩm mẫu
  -> chọn tìm kiếm
  -> xác nhận vùng kết quả chứa đúng sản phẩm
  -> xác nhận trạng thái có thể mua và giá mong đợi
```

Không kết thúc ở “đã nhấn nút tìm kiếm”. Hành động đã thực hiện được chưa đồng nghĩa hiệu ứng mong đợi đã xảy ra.

### 8.1. Chọn đúng phạm vi của assertion

Giả sử tên sản phẩm có cả trong danh sách gợi ý, lịch sử tìm kiếm và thẻ kết quả. Kiểm tra toàn trang có tên đó có thể đạt dù vùng kết quả chính bị hỏng.

Đội frontend có thể cung cấp một vùng nhận diện ổn định cho thẻ sản phẩm:

```html
<article
  data-testid="catalog-result"
  data-sku="obs-synthetic-item"
  data-state="ready"
>
  <h2>Sản phẩm quan sát mẫu</h2>
  <span data-testid="price">159.000 ₫</span>
  <button type="button">Thêm vào giỏ</button>
</article>
```

Với giao diện học tập này, các assertion nên nhắm tới:

| Điều kiện | Ý nghĩa |
| --- | --- |
| Đúng vùng kết quả của lần tìm kiếm | Không nhận nhầm nội dung lịch sử hoặc gợi ý |
| Thuộc tính SKU đúng | Xác nhận đúng đối tượng |
| Trạng thái kết quả sẵn sàng | Không dừng ở khung tải |
| Nội dung giá đúng theo locale bài kiểm tra | Xác nhận dữ liệu đã hiển thị |
| Hành vi cần dùng thực hiện được | Nếu mục tiêu bao gồm thao tác tiếp theo |

Một thuộc tính do frontend tự đặt có thể hỗ trợ nhận diện trạng thái, nhưng không được dùng riêng nó để suy ra người dùng đã nhìn thấy đúng nội dung. Cần kiểm tra thêm điều kiện người dùng thực sự cần.

Cũng cần phân biệt “phần tử có trong DOM” với “người dùng nhìn thấy và sử dụng được”. Tùy mục tiêu, một assertion có thể cần xác nhận nội dung hiển thị, trạng thái điều khiển hoặc hành động tiếp theo. Đừng tự suy ra mọi thuộc tính này từ một điều kiện `present`.

### 8.2. Tránh trả về giá trị truthy ngoài ý muốn

Trong browser JavaScript assertion, `return "false"` vẫn trả về một chuỗi không rỗng. Khi chuyển sang boolean, nó là true. Vì vậy, hãy trả về một biểu thức boolean rõ ràng.

Một minh họa cho DOM ở trên:

```javascript
const result = document.querySelector(
  '[data-testid="catalog-result"][data-sku="obs-synthetic-item"]'
);

if (!result) {
  return false;
}

const price = result.querySelector('[data-testid="price"]');
const normalizedPrice = price
  ? price.textContent.replace(/\s+/g, " ").trim()
  : "";

return result.getAttribute("data-state") === "ready"
  && normalizedPrice === "159.000 ₫";
```

Ví dụ chỉ kiểm tra đối tượng, trạng thái do ứng dụng công bố và văn bản trong DOM. Nó chưa kiểm tra đầy đủ khả năng nhìn thấy, che phủ hay khả năng bấm nút. Khi cần những bằng chứng đó, hãy thiết kế thêm bước tương ứng.

Quy tắc định dạng giá ở đây gắn với locale đã chọn. Nếu trình duyệt chạy locale khác, thay đổi cách chuẩn hóa phải theo hợp đồng hiển thị. Không nên xóa mọi ký tự không phải số rồi mặc định `159.000 ₫` và `159.000 USD` tương đương.

### 8.3. Chờ đúng điều kiện, không che mất lỗi

Một khoảng chờ cố định dài có thể làm test chậm mà vẫn không giải quyết được trạng thái sai. Hãy chờ điều kiện kết quả cần xuất hiện và đặt giới hạn chờ phù hợp.

Datadog có cơ chế định vị nhiều dấu hiệu và có thể cập nhật locator khi giao diện thay đổi nhỏ. Assertion vẫn cần để phát hiện việc tìm được một phần tử nhưng kết quả không đúng. Các tùy chọn bước còn cho phép tiếp tục sau lỗi; cần kiểm tra tác động của chúng tới kết quả cuối. [Advanced Options for Browser Testing Steps](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/).

Nếu bước xác nhận sản phẩm là điều kiện bắt buộc, đừng cấu hình để nó thất bại mà toàn bộ bài kiểm tra vẫn đạt. Những thao tác phụ như đóng một popup không luôn xuất hiện có thể có chính sách khác, nhưng điều kiện nghiệp vụ cuối phải được giữ rõ.

Một lỗi locator là tín hiệu cần kiểm tra thiết kế test hoặc thay đổi giao diện. Một locator hoạt động nhưng giá hiển thị sai là tín hiệu khác. Phân biệt hai trường hợp giúp gửi đúng bằng chứng cho đúng người xử lý.

### 8.4. Thời gian bước trình duyệt không đồng nhất thời gian API

Datadog xác định step duration theo việc thực hiện hành động và chờ trang, network hoàn tất theo cơ chế của browser worker. Một số overhead như tìm phần tử hoặc chụp ảnh không nằm trong duration từng bước; tổng thời gian thực thi có thể khác tổng các duration đó. [Cách xác định Browser Test step duration](https://docs.datadoghq.com/synthetics/guide/step-duration/).

Do đó, ngưỡng `1500 ms` của HTTP test không tự chuyển thành ngưỡng đúng cho toàn bộ bước tìm kiếm trên trình duyệt. Bước trình duyệt còn phụ thuộc JavaScript, render và các tài nguyên khác.

Khi yêu cầu là “sau tìm kiếm phải hiển thị đúng sản phẩm trong hai giây”, cần xác định rõ mốc bắt đầu, mốc đạt trạng thái và phép đo dùng để đánh giá. Không dùng timeout tìm phần tử như bằng chứng trực tiếp rằng trải nghiệm đạt một ngưỡng hiệu năng khác.

## 9. Ma trận đối chứng cho bộ assertion

Ma trận sau dùng để kiểm tra thiết kế trong môi trường học tập. Các điều kiện được đánh giá theo hợp đồng Catalog, không theo mong muốn giữ test màu xanh.

| Trường hợp giả lập | Status | Body | Thời gian | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| A. Phản hồi chuẩn | `200` | Đúng toàn bộ trường bắt buộc | `600 ms` | Đạt |
| B. Không sẵn sàng | `503` | Có nhắc SKU trong lỗi | `200 ms` | Không đạt status |
| C. Trang đăng nhập | `200` | HTML | `400 ms` | Không đạt representation/body |
| D. Trả nhầm sản phẩm | `200` | JSON đúng cấu trúc, SKU khác | `550 ms` | Không đạt nội dung |
| E. Sai kiểu available | `200` | `"available": "true"` | `550 ms` | Không đạt nội dung |
| F. Sai tiền tệ | `200` | Giá `159000`, currency `USD` | `550 ms` | Không đạt nội dung |
| G. Đúng nhưng chậm | `200` | Đúng toàn bộ | `2100 ms` | Không đạt thời gian |
| H. Metadata thay đổi | `200` | Chỉ request ID, timestamp thay đổi | `650 ms` | Đạt |
| I. Mất trường price | `200` | Không có `item.price` | `550 ms` | Không đạt nội dung |
| J. Không hoàn tất | Không nhận đủ | Không có body hoàn chỉnh | Quá timeout | Không đạt thực thi |
| K. Chỉ có lỗi nghiệp vụ | `200` | Có `error`, không có `item` | `250 ms` | Không đạt nội dung |
| L. Cùng dữ liệu, khác thứ tự key | `200` | Ý nghĩa JSON không đổi | `650 ms` | Đạt |

Ở trường hợp B hoặc C, nhiều điều kiện có thể đồng thời sai. Không yêu cầu giao diện phải trình bày mọi lỗi theo đúng một thứ tự cố định mới xem thiết kế là đúng. Điều quan trọng là lần chạy không được chấp nhận và thông tin chi tiết đủ để hiểu nguyên nhân.

Hãy lưu kết quả đối chứng theo phiên bản cấu hình. Nếu thay đổi assertion sau này, cần biết đã làm mất khả năng phát hiện trường hợp nào. Một lần chạy bình thường đạt chưa đủ chứng minh bộ kiểm tra bắt được lỗi.

### Đối chứng riêng cho trình duyệt

Ngoài ma trận HTTP, có thể chuẩn bị ba trạng thái giao diện:

1. JSON đúng nhưng component vẫn hiển thị giá cũ.
2. Tên sản phẩm có trong lịch sử nhưng vùng kết quả đang báo lỗi.
3. Thẻ sản phẩm đúng xuất hiện với thông tin tiền tệ sai.

Nếu test chỉ kiểm tra “trang có tên sản phẩm”, cả ba trạng thái có thể bị bỏ sót. Chỉnh phạm vi assertion và điều kiện nghiệp vụ để từng trạng thái sai đều có thể được phân biệt.

Đối chứng nên thay đổi từng yếu tố một khi có thể. Nếu đồng thời đổi status, body và độ trễ, kết quả thất bại chỉ chứng minh có một lỗi được bắt, chưa chứng minh đủ ba lớp đều hoạt động.

## 10. Giữ assertion và chính sách cảnh báo thành hai quyết định rõ ràng

Assertion xác định một kết quả có chấp nhận được không. Chính sách cảnh báo xác định khi nào các kết quả đó đủ điều kiện chuyển trạng thái monitor và thông báo.

Datadog đánh giá retry, tập vị trí và thời gian thất bại theo cấu hình. Khi có fast retry, bộ đếm thời gian tối thiểu bắt đầu sau lần retry cuối thất bại. CI/CD runs không tham gia đánh giá cảnh báo theo cùng cách scheduled runs; manual runs còn phụ thuộc trạng thái test. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Đối với bài mẫu, trước hết giữ các tiêu chí nội dung và độ trễ đúng hợp đồng. Sau đó mới chọn mức nhạy cảnh báo theo khả năng phản ứng và mức độ quan trọng của đường Catalog.

Một tình huống minh họa:

```text
10:00:00  Lần chạy đầu: body sai SKU
10:00:20  Retry: body sai SKU
10:00:40  Retry: body đúng
```

Kết quả này không làm hai body đầu trở nên đúng. Nó cho thấy vấn đề có thể chập chờn và chính sách retry có thể ảnh hưởng quyết định cảnh báo. Nếu đây là triệu chứng cache trả nhầm dữ liệu, vẫn cần điều tra dù monitor chưa gửi thông báo.

Nếu chỉ một vùng thất bại, đừng tự kết luận cảnh báo là giả. So sánh đường mạng, DNS, CDN, xác thực và dữ liệu theo vùng. Một sự cố ảnh hưởng riêng một nhóm người dùng vẫn có thể là sự cố thật.

Cũng không hạ assertion từ “đúng SKU” xuống “có bất kỳ SKU nào” để xử lý alert noise. Nếu nhiễu đến từ fixture không ổn định, hãy sửa fixture. Nếu nhiễu đến từ đường truyền chập chờn, xem lại dữ liệu và chính sách cảnh báo. Mỗi thay đổi cần giải quyết đúng nguyên nhân.

## 11. Đọc bằng chứng thất bại theo lớp

Khi bài kiểm tra báo lỗi, hãy đọc theo thứ tự giúp thu hẹp vấn đề:

| Bằng chứng | Câu hỏi tiếp theo | Hướng kiểm tra |
| --- | --- | --- |
| DNS hoặc không kết nối được | Có tới được endpoint không? | Tên miền, mạng, firewall, vị trí probe |
| TLS thất bại | Kết nối có đáp ứng yêu cầu tin cậy không? | Chứng chỉ, chuỗi chứng chỉ, tên host |
| Status khác dự kiến | Thành phần nào sinh phản hồi? | Gateway, xác thực, rate limit, dịch vụ |
| Status đúng, body sai | Sai đối tượng, schema hay nghiệp vụ? | Cache, routing, dữ liệu, phiên bản |
| Body đúng, thời gian cao | Độ trễ tăng ở phần nào? | Waterfall, DNS, kết nối, TTFB, tải body |
| API đúng, UI sai | Dữ liệu đã được sử dụng đúng chưa? | Render, state frontend, request bất đồng bộ |
| Test chỉ lỗi sau đổi giao diện | Hợp đồng hay locator đã đổi? | So sánh phiên bản test và giao diện |

Bảng là hướng điều tra, không phải kết luận tự động. Chẳng hạn `401` có thể do credential của bài kiểm tra hết hiệu lực hoặc do lỗi triển khai xác thực. Cần xác minh bằng request và bối cảnh phù hợp.

Bằng chứng tối thiểu nên ghi nhận:

- Thời điểm, môi trường, vị trí chạy và tên test.
- Điều kiện mong đợi, giá trị thực tế và loại lỗi.
- Phiên bản cấu hình test hoặc thay đổi gần nhất.
- Timing breakdown nếu yêu cầu đã thực thi đủ để thu thập.
- Request ID hoặc trace liên quan nếu có và được phép sử dụng.
- Người sở hữu endpoint, fixture và test.

Nếu có APM trace tương ứng, dùng nó để đi sâu vào xử lý phía server. Nếu có log, lọc theo request ID và thời điểm. Không mặc định mọi lần chạy đều có trace được giữ lại, hoặc tự ghép một trace chỉ vì gần thời điểm.

Thông báo lỗi nên nêu điều kiện bị vi phạm, chẳng hạn “Catalog fixture trả sai currency”, kèm link đến kết quả. Tránh nhúng nguyên body hoặc token vào thông báo. Dữ liệu tổng hợp nên được thiết kế đủ đơn giản để giải thích lỗi mà không cần mang dữ liệu khách hàng vào test.

## 12. Quản lý thay đổi, fixture và chi phí chạy

### 12.1. Hợp đồng thay đổi phải được xem xét

Một thay đổi giao diện hoặc API có thể hợp lệ, nhưng assertion cũ vẫn cần được cập nhật có lý do.

Ví dụ, API chuyển `price.amount` sang `pricing.list.amount`. Trước khi sửa đường dẫn assertion, cần xác nhận:

1. Đây là hợp đồng mới được triển khai có chủ đích.
2. Consumer cần bảo vệ đã chuyển sang hợp đồng mới.
3. Bộ đối chứng vẫn phát hiện dữ liệu thiếu hoặc sai.
4. Tên test và hướng dẫn xử lý còn phản ánh phạm vi thật.

Không sửa test theo bất kỳ phản hồi hiện tại nào mà không biết đó là thay đổi mong muốn hay sự cố.

Nếu giá fixture phải đổi, cập nhật dữ liệu và hợp đồng kiểm tra theo quy trình có người chịu trách nhiệm. Không để mỗi người trực tự chọn một giá mới sau khi nhận cảnh báo.

### 12.2. Giữ dữ liệu mẫu có ý nghĩa

Một endpoint giả luôn trả `{"ok": true}` có thể dùng kiểm tra khả năng truy cập cơ bản. Nó không thay thế kiểm tra đường đọc sản phẩm nếu không đi qua các phụ thuộc cần được bảo vệ.

Ngược lại, dùng một sản phẩm thật thường xuyên hết hàng để yêu cầu `available: true` sẽ biến biến động kinh doanh hợp lệ thành lỗi giám sát. Fixture cần đủ gần đường xử lý thực và đủ ổn định để có thể giải thích.

Ghi rõ fixture đi qua tầng nào: gateway, xác thực, cache, catalog service và kho dữ liệu. Những tầng bị bỏ qua là giới hạn của bằng chứng, cần thể hiện trong tên hoặc mô tả test.

### 12.3. Lịch chạy và retry tạo thêm công việc thực thi

Có thể ước lượng số lần thực thi cơ bản:

```text
số lần theo lịch
    ≈ số test
      × số vị trí
      × số lịch chạy mỗi ngày
```

Nếu có `r` retry cho mỗi lần thất bại, số attempt có thể tăng tới `r + 1` cho lịch chạy đó. Đây là ước lượng kỹ thuật để hiểu tải; không phải công thức hóa đơn cho mọi sản phẩm hay gói sử dụng.

Với các journey trình duyệt dài, mỗi bước thêm vào còn làm tăng thời gian chạy và điểm có thể thất bại. Chỉ thêm assertion khi nó bảo vệ điều kiện có ý nghĩa hoặc tạo bằng chứng hữu ích. Không cần nhân bản một hành trình dài cho mọi trường dữ liệu nếu một HTTP test ngắn đã kiểm tra đúng phần đó.

Tối ưu chi phí nên giữ được khả năng phát hiện lỗi quan trọng. Chẳng hạn, có thể tách kiểm tra API thường xuyên khỏi hành trình trình duyệt ít thường xuyên hơn, rồi chọn lịch theo rủi ro của từng đường. Quyết định phải dựa trên nhu cầu quan sát của hệ thống thực tế.

## 13. Bài thực hành thiết kế và giải thích kết quả

### Bước 1: Viết tiêu chí trước khi thao tác giao diện

Dùng fixture Catalog của bài hoặc một endpoint học tập tương đương. Ghi một đoạn mô tả:

```text
Từ vị trí đã chọn, người dùng cần đọc đúng sản phẩm mẫu đang hoạt động,
có giá 159000 VND, trong thời gian nhỏ hơn 1500 ms.
Một request được phép chờ tối đa 5 s để thu thập kết quả.
```

Nêu rõ dữ liệu nào cố định, dữ liệu nào biến động và ai quản lý fixture.

### Bước 2: Cấu hình ba lớp assertion

Thêm status, representation/body và response time. Nếu dùng JavaScript, chỉ dùng schema phản hồi đúng của endpoint; không ghép cả hai biến thể `item` và `items` vào cùng bài một cách tùy tiện.

Kết quả cần có: cấu hình có thể giải thích từng điều kiện bằng một câu nghiệp vụ.

### Bước 3: Kiểm tra bốn đối chứng tối thiểu

Chuẩn bị các kết quả:

1. Đúng status, body và thời gian.
2. HTTP `200` nhưng sai SKU.
3. HTTP `200`, body đúng nhưng chậm hơn ngân sách.
4. Body tương đương về ý nghĩa, chỉ đổi metadata và thứ tự key.

Kết quả mong đợi lần lượt là đạt, không đạt nội dung, không đạt thời gian, đạt. Ghi điều kiện thực tế làm mỗi trường hợp thất bại.

### Bước 4: Phân biệt assertion với cảnh báo

Xem một lần chạy thất bại và trạng thái monitor. Giải thích vai trò của lịch, retry, vị trí và thời gian tối thiểu theo cấu hình đang dùng. Không dự đoán cảnh báo chỉ bằng số lượng ô đỏ trong danh sách kết quả.

### Bước 5: Thiết kế bổ sung một assertion trình duyệt

Chọn vùng kết quả cụ thể sau khi tìm sản phẩm. Xác nhận đúng sản phẩm và dữ liệu hiển thị. Giải thích vì sao kiểm tra toàn trang có từ khóa hoặc chỉ kiểm tra nút đã được bấm chưa đủ.

### Câu hỏi tự kiểm tra

- Vì sao `status is not 500` yếu hơn `status is 200` trong ví dụ Catalog?
- Phản hồi có tên SKU trong thông báo lỗi sẽ vượt qua những assertion nào nếu thiết kế quá rộng?
- Vì sao `properties` trong JSON Schema chưa đủ để bắt lỗi mất trường?
- Khi nào một phản hồi `202` là thành công ở bước hiện tại nhưng chưa chứng minh giao dịch hoàn tất?
- Một body đúng sau `2100 ms` có thể vi phạm assertion nào dù chưa chạm timeout?
- Tại sao kiểm tra mọi phần tử hợp lệ cần xét riêng trường hợp mảng rỗng?
- Vì sao request ID thay đổi không nên làm bài kiểm tra Catalog thất bại?
- Một browser test tìm được phần tử có đủ chứng minh nội dung nghiệp vụ đúng không?
- Nếu retry cuối đạt nhưng hai lần đầu sai SKU, điều gì vẫn cần được điều tra?
- Khi sửa ngưỡng độ trễ, bằng chứng nào giúp phân biệt thay đổi cam kết với việc che mất một sự cố?

Một thiết kế tốt cho bài học này có thể được đọc lại như một hợp đồng ngắn: **đúng phản hồi, đúng đối tượng và trạng thái, đúng ngân sách thời gian, từ đúng góc nhìn**. Mỗi assertion cần góp phần chứng minh hợp đồng đó và tạo ra một thất bại có thể giải thích khi điều kiện bị vi phạm.
