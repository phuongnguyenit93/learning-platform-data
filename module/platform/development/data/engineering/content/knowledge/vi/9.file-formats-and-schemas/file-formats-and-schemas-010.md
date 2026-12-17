# Kiểm thử trao đổi dữ liệu giữa các ngôn ngữ và công cụ

Một dịch vụ Java xuất đơn hàng, một tiến trình Python làm sạch dữ liệu, Spark ghi vào lakehouse và một ứng dụng JavaScript đọc kết quả. Tất cả đều báo đọc thành công, nhưng mã khách hàng `0012` đã thành `12`, mã đơn hàng lớn bị làm tròn và thời gian sự kiện lệch vài giờ. Đây là lỗi trao đổi dữ liệu: cú pháp vẫn hợp lệ, còn ý nghĩa đã thay đổi.

Trong kỹ thuật dữ liệu, khả năng trao đổi không chỉ là mở được một file. Nó là khả năng đưa dữ liệu qua ranh giới ngôn ngữ, thư viện, định dạng và hệ thống mà vẫn giữ những đặc tính hợp đồng yêu cầu. Bài học này hướng dẫn thiết kế fixture, kiểm thử hai chiều, đối chiếu kết quả và đưa các kiểm tra đó vào luồng DataOps cho xử lý theo lô hoặc thời gian thực.

Sau bài học, bạn có thể:

- Tách kiểu dữ liệu trên đường truyền khỏi kiểu trong chương trình và kiểu ở kho đích.
- Lập ma trận producer → consumer theo phiên bản, cấu hình và hướng trao đổi thực tế.
- Tạo bộ dữ liệu chuẩn có ca biên và kết quả kỳ vọng, gồm cả những ca phải bị từ chối.
- Phát hiện mất độ chính xác số, sai thời gian, mất trạng thái thiếu dữ liệu và lỗi encoding hoặc phân khung bản ghi.
- Đối soát theo giá trị có nghĩa, bảo toàn số lượng và bằng chứng nguồn gốc để phục vụ vận hành, phát lại và điều tra.

## 1. Xác định điều gì phải được bảo toàn

Một lần trao đổi thường có ba lớp biểu diễn:

```text
Giá trị trong ứng dụng A
        ↓ serializer + schema + cấu hình
Byte trên đường truyền hoặc trong file
        ↓ parser + schema + cấu hình
Giá trị trong ứng dụng B
```

Ví dụ, một khoản tiền có thể là `BigDecimal` trong Java, chuỗi `"123.45"` trong JSON và `DECIMAL(18,2)` trong bảng phân tích. Ba biểu diễn khác nhau vẫn đúng nếu chúng cùng biểu đạt chính xác 123 đơn vị và 45 phần trăm đơn vị tiền tệ. Ngược lại, cả hai bên cùng gọi một trường là `timestamp` chưa chứng minh được chúng thống nhất về đơn vị hay múi giờ.

Trước khi viết test, hãy trả lời ba câu hỏi:

1. **Điều gì không được thay đổi?** Mã định danh, giá trị tiền chính xác, thời điểm sự kiện, thứ tự phần tử trong mảng hoặc trạng thái trường vắng mặt.
2. **Điều gì được phép thay đổi?** Khoảng trắng trong JSON, thứ tự khóa object hoặc cách nén file, nếu hợp đồng không ràng buộc chúng.
3. **Mất mát nào được cho phép có chủ đích?** Chẳng hạn một sản phẩm chỉ cần thời gian đến mili giây. Phải mô tả phép cắt hoặc làm tròn và kiểm thử đúng phép đó; không tự chấp nhận mọi sai khác dưới một ngưỡng tùy ý.

Kiểm thử trao đổi dữ liệu khác kiểm thử tính toán nghiệp vụ, nhưng hai loại hỗ trợ nhau. Kiểm tra số tiền còn chính xác thuộc ranh giới trao đổi; kiểm tra công thức tính thuế thuộc nghiệp vụ. Một pipeline cần cả hai để chứng minh dữ liệu sử dụng được.

## 2. Lập ma trận có hướng cho các cặp thực sự sử dụng

Không thể suy từ “Python đọc được” sang “JavaScript cũng đọc được”. Khả năng tương thích cũng có thể không đối xứng: A đọc được dữ liệu do B ghi nhưng B không đọc được dữ liệu do A ghi.

Ma trận minh họa cho một hệ thống đơn hàng:

| Producer → consumer | Đường trao đổi | Điều cần chứng minh |
|---|---|---|
| Java → Python | JSON UTF-8 qua hàng đợi | Mã lớn, decimal dạng chuỗi, phân biệt thiếu với `null` |
| Python → Java | JSON UTF-8 của luồng phát lại | Hợp đồng vẫn đúng ở hướng ngược lại |
| Python → Spark | File JSON Lines của vùng landing | Phân khung bản ghi, schema tường minh, thời gian UTC |
| Spark → Python | File Parquet của vùng silver | Giá trị decimal, độ chính xác thời gian, cấu trúc lồng nhau |
| Spark → Pandas | `toPandas()` | Ảnh hưởng của timezone và bước chuyển kiểu |
| Spark → PyArrow | Đường xuất Arrow Table được chọn | Metadata thời gian và giá trị ở đường chuyển đổi này |
| Kho dữ liệu → JavaScript | API JSON | Không biến ID hoặc tiền chính xác thành `Number` ngoài ý muốn |

Mỗi dòng là một nhóm test có thông tin phiên bản runtime, thư viện ghi/đọc, schema, cấu hình locale/timezone và adapter. Cụm từ “Spark → Python” quá rộng nếu chưa xác định Python đọc qua Pandas, PyArrow hay một connector khác.

Không cần thử mọi cặp công cụ tưởng tượng được. Ưu tiên những cạnh đang chạy trong hệ thống, các cạnh sắp triển khai và các cạnh có rủi ro cao. Khi một thư viện được nâng phiên bản, chạy lại những cạnh chịu ảnh hưởng, cùng các bài kiểm tra hợp đồng dùng chung.

## 3. Viết hợp đồng nhỏ nhưng đủ chính xác

Tình huống xuyên suốt bài là dữ liệu đơn hàng của một hệ thống giả định. Đây là dữ kiện minh họa để xây dựng kiểm thử, không phải quy tắc chung cho mọi hệ thống đơn hàng.

Đặt tên hợp đồng là `order-exchange/v1`. Trên đường truyền, mỗi thông điệp là một JSON object UTF-8, không BOM. Với giao diện dạng file JSON document, một file chứa đúng một object; khoảng trắng ở đầu hoặc cuối được chấp nhận. Giao diện JSON Lines được định nghĩa riêng ở phần sau.

| Trường | Kiểu trên đường truyền | Ý nghĩa và ràng buộc của v1 |
|---|---|---|
| `order_id` | String | Mã định danh gồm 1–30 chữ số ASCII; giữ nguyên từng ký tự |
| `customer_code` | String | Đúng 4 chữ số ASCII; `0012` khác `12` |
| `amount` | String | Số tiền không âm, đúng hai chữ số thập phân, tối đa 16 chữ số phần nguyên, không dùng số mũ hoặc dấu phân cách hàng nghìn |
| `quantity` | JSON integer | Từ 0 đến 1.000.000; không nhận boolean hoặc chuỗi số |
| `event_time` | String | UTC, dạng `YYYY-MM-DDTHH:mm:ss.ffffffZ`, đúng sáu chữ số phần giây và ngày giờ hợp lệ |
| `note` | String | Bắt buộc; cho phép chuỗi rỗng, dấu tiếng Việt, dấu nháy và xuống dòng đã escape đúng |
| `optional_note` | String hoặc `null`, có thể vắng | Vắng mặt, `null` và chuỗi rỗng là ba trạng thái khác nhau |
| `tags` | Array của string | Bắt buộc, không nhận `null`; giữ thứ tự và phần tử lặp |

Bản v1 từ chối trường chưa khai báo và khóa object trùng tên. Đây là lựa chọn kiểm soát thay đổi của ví dụ. Một hệ thống cho phép bỏ qua trường mới cần định nghĩa chính sách khác và kiểm thử chính sách đó; không mặc nhiên lấy hành vi mặc định của parser làm hợp đồng.

Hợp đồng chọn chuỗi cho `amount` để các runtime chuyển sang kiểu thập phân chính xác mà không qua số thực nhị phân. Đây không phải quy định rằng JSON luôn phải biểu diễn decimal bằng chuỗi. Nếu hai bên dùng parser số chính xác và có hợp đồng rõ ràng, một thiết kế khác vẫn có thể phù hợp.

Với các triển khai dùng số thực nhị phân 64 bit, phạm vi số nguyên có thể trao đổi chính xác được RFC 8259 nêu là từ `-(2^53)+1` đến `(2^53)-1`. JSON không bắt buộc mọi parser chỉ hỗ trợ phạm vi đó. Trong ví dụ, ID là chuỗi vì cần bảo toàn định danh qua mọi bên, không chỉ vì một giới hạn số học. [RFC 8259, Numbers](https://www.rfc-editor.org/rfc/inline-errata/rfc8259.html#section-6)

## 4. Tạo fixture chuẩn và tập dữ liệu biên

Fixture là đầu vào ổn định dùng để kiểm thử. Golden fixture bổ sung kết quả kỳ vọng đã được mô tả độc lập với chương trình đang được kiểm tra. Không nên lấy đầu ra của serializer rồi tự coi đầu ra ấy là chân lý.

### 4.1. Bản ghi chuẩn

```json
{
  "order_id": "9007199254740993",
  "customer_code": "0012",
  "amount": "123.45",
  "quantity": 3,
  "event_time": "2026-12-01T00:30:00.123456Z",
  "note": "Cà phê\nGói \"A\"",
  "optional_note": null,
  "tags": []
}
```

Kỳ vọng có kiểu sau khi giải mã:

- `order_id` và `customer_code` giữ nguyên chuỗi; không chuyển qua kiểu số trung gian.
- `amount` trở thành decimal chính xác có giá trị 123,45 theo cách đọc tiếng Việt; biểu diễn trên đường truyền vẫn dùng dấu chấm.
- `quantity` là số nguyên 3, không phải chuỗi `"3"` hoặc boolean.
- `event_time` là thời điểm UTC với phần microsecond bằng `123456`.
- `note` chứa một ký tự xuống dòng thật sau khi giải mã và chứa dấu nháy quanh `A`.
- `optional_note` hiện diện và có giá trị null; `tags` là mảng rỗng, không phải null.

ID trên lớn hơn `2^53-1`, nên hữu ích để phát hiện một adapter vô tình đổi chuỗi thành số thực. Một fixture chỉ chứa ID nhỏ như `123` có thể bỏ sót lỗi này.

### 4.2. Thay đổi từng yếu tố để khoanh vùng lỗi

Từ bản ghi chuẩn, tạo các biến thể độc lập:

| Mã ca | Thay đổi | Kết quả kỳ vọng |
|---|---|---|
| V01 | Giữ nguyên bản ghi chuẩn | Chấp nhận, khớp toàn bộ giá trị có kiểu |
| V02 | Bỏ khóa `optional_note` | Chấp nhận; ghi nhận trạng thái vắng |
| V03 | Đặt `optional_note` thành `""` | Chấp nhận; giữ chuỗi rỗng |
| V04 | Đặt `quantity` thành `0`, `amount` thành `"0.00"` | Chấp nhận; không coi 0 là dữ liệu thiếu |
| V05 | Đặt `tags` thành `["web", "web", "ưu tiên"]` | Chấp nhận; giữ thứ tự và phần tử lặp |
| E01 | Đặt `order_id` thành JSON number | Từ chối sai kiểu, kể cả parser đọc số đó chính xác |
| E02 | Đặt `amount` thành `123.45` hoặc `"123,45"` | Từ chối sai biểu diễn của hợp đồng |
| E03 | Đặt `amount` thành `"123.456"` | Từ chối sai scale, không tự làm tròn |
| E04 | Đặt `quantity` thành `true` | Từ chối; boolean không phải số nguyên nghiệp vụ |
| E05 | Bỏ `tags` hoặc đặt `tags` thành `null` | Từ chối |
| E06 | Thời gian chỉ có ba chữ số phần giây | Từ chối theo v1, dù parser thời gian có thể đọc được |
| E07 | Có hai khóa `amount` trong cùng object | Từ chối khóa trùng, không lấy khóa đầu/cuối tùy parser |
| E08 | Thêm trường `discount_code` | Từ chối theo chính sách trường lạ của v1 |
| E09 | Chèn byte UTF-8 không hợp lệ hoặc cắt giữa ký tự nhiều byte | Từ chối lỗi giải mã |
| E10 | Đổi ngày thành `2026-02-30` | Từ chối ngày không tồn tại |

“Vắng” là không có khóa trong object; `null` là có khóa với giá trị null. Không tạo V02 bằng cách đặt `optional_note = None` trong Python vì serializer sẽ thường tạo `null`, không tự bỏ khóa.

Bổ sung ca có chuỗi `"false"`, boolean `false`, số `0` và chuỗi rỗng khi hợp đồng của một trường cho phép những kiểu đó. Mục tiêu là phát hiện các biểu thức như `value or default` làm mất giá trị hợp lệ. Trong v1, `false` ở `quantity` phải bị từ chối; không mở rộng miền giá trị chỉ để đưa mọi loại vào cùng một bản ghi.

### 4.3. Unicode và encoding là hai bài kiểm tra khác nhau

Kiểm tra encoding hỏi byte có giải mã đúng thành ký tự không. Kiểm tra Unicode hỏi chuỗi sau giải mã có giữ nội dung cần thiết không. Dấu tiếng Việt có thể được biểu diễn bằng chuỗi code point khác nhau nhưng hiển thị gần giống nhau. Nếu nghiệp vụ cần chuẩn hóa Unicode, phải quy định dạng chuẩn và vị trí chuẩn hóa; nếu cần bảo toàn chuỗi gốc, không tự chuẩn hóa trong hàm so sánh.

Với JSON trao đổi giữa các hệ thống mở, RFC 8259 yêu cầu UTF-8 và quy định bên tạo không thêm BOM. Parser có thể chấp nhận BOM, nhưng hợp đồng v1 của bài chủ động từ chối để phát hiện đầu vào lệch cấu hình. Cần có ca dấu nháy, dấu gạch chéo ngược và ký tự điều khiển được escape đúng. [RFC 8259, Strings và Character Encoding](https://www.rfc-editor.org/rfc/inline-errata/rfc8259.html#section-8.1)

## 5. Đối chiếu theo nghĩa và giữ lại những khác biệt quan trọng

So sánh byte phù hợp khi kiểm tra checksum của đúng một artifact hoặc khi giao thức bắt buộc biểu diễn chuẩn. Nó thường không phù hợp để quyết định hai file dữ liệu có cùng nội dung nghiệp vụ hay không.

Hai JSON object có thể khác thụt lề và thứ tự khóa nhưng mang cùng giá trị. Hai file nén có thể khác byte dù giải nén ra dữ liệu tương đương. Ngược lại, `"0012"` và `12` không tương đương chỉ vì ép kiểu số cho cùng kết quả.

Một bộ so sánh cần được viết theo hợp đồng:

| Thành phần | Quy tắc đối chiếu của ví dụ |
|---|---|
| Object JSON | Bỏ qua thứ tự khóa sau khi đã từ chối khóa trùng |
| Chuỗi định danh | So sánh chính xác từng ký tự |
| Decimal | Đọc từ chuỗi hợp lệ rồi so sánh bằng kiểu decimal chính xác |
| Timestamp | So sánh thời điểm UTC và độ chính xác được yêu cầu |
| Trường tùy chọn | So sánh cả trạng thái hiện diện lẫn giá trị |
| Array | So sánh thứ tự, độ dài và phần tử lặp |
| Tập bản ghi không có cam kết thứ tự | So sánh theo khóa duy nhất hoặc đa tập nếu cho phép bản ghi trùng |
| Float dùng cho phép đo | Chỉ áp dụng sai số tuyệt đối/tương đối khi hợp đồng đã quy định |

Không đưa mọi thứ về chuỗi để so sánh. Cách đó có thể che giấu sai kiểu và tạo khác biệt giả do cách in ngày giờ. Cũng không chuyển tiền sang `float` rồi dùng sai số để test: phép so sánh ấy bỏ qua chính yêu cầu chính xác của tiền.

Với dữ liệu phân tán, thứ tự hàng cần được xác định riêng. Nếu `order_id` được cam kết duy nhất, kiểm tra tính duy nhất trước rồi đối chiếu theo khóa. Nếu bản ghi trùng là hợp lệ, dùng đa tập để đếm số lần xuất hiện; chuyển sang tập hợp sẽ làm mất bằng chứng trùng lặp.

Phép chuẩn hóa dùng trong comparator phải hẹp và công khai. Việc tự trim mọi chuỗi, đổi mọi chuỗi số thành số hoặc thay null bằng giá trị mặc định có thể khiến một pipeline làm sai dữ liệu vẫn vượt qua test.

## 6. Ví dụ validator và comparator bằng Python

Đoạn mã sau minh họa một oracle nhỏ cho `order-exchange/v1` bằng thư viện chuẩn. Nó kiểm tra dữ liệu nhận được và trả về biểu diễn dùng cho so sánh. Đây không phải adapter tổng quát cho mọi loại JSON hoặc mọi hệ thống thời gian.

```python
import json
import re
from datetime import datetime, timezone
from decimal import Decimal


class ContractError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ContractError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"duplicate key: {key}")
        result[key] = value
    return result


def reject_non_json_number(token):
    # Chặn phần mở rộng NaN/Infinity của một số parser.
    raise ContractError(f"non-JSON number: {token}")


def decode_v1(raw):
    require(isinstance(raw, bytes), "input must be bytes")
    require(not raw.startswith(b"\xef\xbb\xbf"), "BOM is forbidden")
    text = raw.decode("utf-8", errors="strict")
    obj = json.loads(
        text,
        object_pairs_hook=unique_object,
        parse_constant=reject_non_json_number,
    )
    require(type(obj) is dict, "root must be an object")

    required = {
        "order_id", "customer_code", "amount", "quantity",
        "event_time", "note", "tags",
    }
    allowed = required | {"optional_note"}
    require(required <= obj.keys(), "missing required fields")
    require(obj.keys() <= allowed, "unknown fields")

    order_id = obj["order_id"]
    require(type(order_id) is str, "order_id must be a string")
    require(
        re.fullmatch(r"[0-9]{1,30}", order_id) is not None,
        "invalid order_id",
    )

    code = obj["customer_code"]
    require(type(code) is str, "customer_code must be a string")
    require(re.fullmatch(r"[0-9]{4}", code) is not None,
            "invalid customer_code")

    amount_text = obj["amount"]
    require(type(amount_text) is str, "amount must be a string")
    require(
        re.fullmatch(r"(?:0|[1-9][0-9]{0,15})\.[0-9]{2}",
                     amount_text) is not None,
        "amount must fit the nonnegative decimal(18,2) contract",
    )
    amount = Decimal(amount_text)

    quantity = obj["quantity"]
    # isinstance(True, int) là True trong Python; dùng kiểm tra kiểu chặt.
    require(type(quantity) is int, "quantity must be an integer")
    require(0 <= quantity <= 1_000_000, "quantity out of range")

    time_text = obj["event_time"]
    require(type(time_text) is str, "event_time must be a string")
    require(
        re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
            r"[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z",
            time_text,
        ) is not None,
        "event_time must be UTC with six fractional digits",
    )
    event_time = datetime.strptime(
        time_text, "%Y-%m-%dT%H:%M:%S.%fZ"
    ).replace(tzinfo=timezone.utc)

    require(type(obj["note"]) is str, "note must be a string")
    present = "optional_note" in obj
    optional_note = obj.get("optional_note")
    require(optional_note is None or type(optional_note) is str,
            "optional_note must be null or a string")

    tags = obj["tags"]
    require(type(tags) is list, "tags must be an array")
    require(all(type(tag) is str for tag in tags),
            "each tag must be a string")

    return {
        "order_id": order_id,
        "customer_code": code,
        "amount": amount,
        "quantity": quantity,
        "event_time": event_time,
        "note": obj["note"],
        "optional_note_present": present,
        "optional_note": optional_note,
        "tags": tuple(tags),
    }


def assert_same_order(expected_bytes, actual_bytes):
    expected = decode_v1(expected_bytes)
    actual = decode_v1(actual_bytes)
    if expected != actual:
        differing_fields = [
            key for key in expected if expected[key] != actual[key]
        ]
        raise AssertionError(f"different fields: {differing_fields}")
```

Hai trường `optional_note_present` và `optional_note` trong kết quả là biểu diễn nội bộ của comparator, không phải trường mới được thêm vào JSON đầu ra. Chúng giúp phát hiện việc consumer biến khóa vắng thành khóa có giá trị null.

Regex của `amount` kiểm tra định dạng và giới hạn số chữ số trước khi tạo `Decimal`. Regex thời gian kiểm tra hình thức, còn `strptime` kiểm tra ngày giờ thực sự tồn tại. Ví dụ không nhận giây nhuận dạng `:60`; nếu nguồn có dạng này, cần một hợp đồng và parser riêng thay vì tự sửa thành giây khác.

Trong bộ test, các ngoại lệ giải mã UTF-8, JSON hoặc ngày giờ cũng làm ca dữ liệu bị từ chối. Một harness sản xuất nên phân loại chúng thành nhóm lỗi rõ ràng. Không chỉ bắt `ContractError` rồi bỏ qua các ngoại lệ khác hoặc trả về bản ghi rỗng.

Oracle này kiểm tra dữ liệu trên đường truyền. Để kiểm tra bản ghi đã nằm trong Spark hoặc kho dữ liệu, cần đọc kết quả ra với kiểu tường minh và đối chiếu với cùng giá trị kỳ vọng. Nếu consumer đọc sai rồi ghi ngược lại bằng một phép sửa lỗi đối xứng, chỉ kiểm tra đầu ra cuối cùng có thể không phát hiện được bước trung gian sai.

## 7. Kiểm thử một chiều, chiều ngược và round-trip

Ba kiểu kiểm thử trả lời các câu hỏi khác nhau:

| Kiểu test | Quy trình | Giá trị chứng minh |
|---|---|---|
| Producer → oracle | A ghi fixture, oracle giải mã và đối chiếu | Serializer của A tạo đúng hợp đồng |
| Golden bytes → consumer | Consumer B đọc dữ liệu chuẩn và xuất trạng thái quan sát được | Parser và mapping kiểu của B hiểu đúng hợp đồng |
| A → B | A ghi, B đọc, đối chiếu ở B | Cặp phiên bản và cấu hình thực tế phối hợp đúng |
| B → A | B ghi, A đọc, đối chiếu ở A | Hướng trao đổi ngược đáp ứng yêu cầu |
| Round-trip A → B → A | Đi qua cả hai bên rồi trở về | Đường vòng giữ những đặc tính đã cam kết |

Round-trip rất hữu ích nhưng không thay thế oracle độc lập. Hai bên có thể cùng đổi `0012` thành `12`, hoặc cùng hiểu một số nguyên thời gian theo sai đơn vị. Khi ấy, “đọc lại được thứ mình đã ghi” chưa chứng minh tính đúng với hợp đồng.

Trong Java, một adapter có thể đọc chuỗi tiền bằng `new BigDecimal(amountText)` sau khi kiểm tra cú pháp của hợp đồng; không đi qua `double`. Khi xuất lại, cần tạo chuỗi có đúng hai chữ số phần thập phân và không dùng số mũ. Trong JavaScript, giữ `order_id`, `customer_code` và `amount` là chuỗi qua `JSON.parse`/`JSON.stringify`; không gọi `Number(...)` chỉ để thuận tiện thao tác.

Đoạn kiểm tra phía JavaScript có thể bắt ngay lỗi mapping đầu vào:

```javascript
const order = JSON.parse(receivedText);

if (typeof order.order_id !== "string") {
  throw new Error("order_id must remain a string");
}
if (typeof order.amount !== "string") {
  throw new Error("amount must use the agreed decimal string");
}
if (!Number.isInteger(order.quantity) ||
    order.quantity < 0 || order.quantity > 1_000_000) {
  throw new Error("invalid quantity");
}

const optionalNotePresent = Object.prototype.hasOwnProperty.call(
  order, "optional_note"
);
```

Đây chỉ là một phần kiểm tra kiểu, không phải validator v1 đầy đủ. Đặc biệt, kiểm tra object sau `JSON.parse` không đủ để phát hiện khóa JSON trùng tên đã bị parser xử lý. Nếu v1 yêu cầu từ chối khóa trùng, phải chọn hoặc bổ sung lớp kiểm tra token trước khi thông tin đó bị mất.

Đừng đổi `event_time` sang một đối tượng thời gian chỉ hỗ trợ độ chính xác thấp hơn rồi xuất ngược mà chưa kiểm thử. Trong giao diện này, giữ nguyên chuỗi thời gian hợp lệ là một cách bảo toàn biểu diễn khi consumer chỉ chuyển tiếp. Consumer cần tính toán thời gian phải dùng đường chuyển đổi đáp ứng microsecond hoặc tuyên bố một giao diện khác có quy tắc mất mát rõ ràng.

## 8. Kiểm tra thời gian theo đúng đường chuyển đổi

Có ít nhất ba khái niệm cần tách:

- **Instant:** một thời điểm xác định trên trục thời gian, chẳng hạn `2026-12-01T00:30:00.123456Z`.
- **Giờ địa phương:** ví dụ `2026-12-01 07:30:00.123456`; thiếu offset hoặc timezone thì chưa đủ để xác định instant.
- **Ngày lịch:** ví dụ ngày giao hàng `2026-12-01`; không tự biến thành một instant lúc nửa đêm UTC.

Một số nguyên timestamp cũng chưa tự mô tả được đơn vị. `1.000` giây, `1.000` mili giây và `1.000` microsecond chỉ ba khoảng thời gian khác nhau. Test cần cố ý chọn giá trị có phần lẻ khác 0; fixture luôn nằm đúng đầu giây có thể không lộ lỗi cắt độ chính xác.

Arrow timestamp mang giá trị số nguyên 64 bit cùng đơn vị thời gian và có thể có metadata timezone. Vì vậy, đối chiếu dữ liệu Arrow phải kiểm tra cả giá trị lẫn kiểu và metadata liên quan, không chỉ nhìn chuỗi hiển thị. [Apache Arrow: Timestamps](https://arrow.apache.org/docs/python/timestamps.html)

Không gom mọi đường Spark, Pandas và Arrow thành một hành vi. Tài liệu PySpark mô tả Spark → Pandas có bước chuyển theo session timezone rồi bỏ thông tin timezone, trong khi đường Spark → PyArrow Table mô tả timestamp microsecond với UTC. Cần ghim phiên bản và kiểm thử chính API dùng trong hệ thống. [PySpark: Arrow and Pandas, Timestamp with Time Zone Semantics](https://spark.apache.org/docs/4.2.1/api/python/tutorial/sql/arrow_pandas.html)

Một nhóm test thời gian nên có:

1. Thời điểm chuẩn có `123456` microsecond để phát hiện mất ba chữ số cuối.
2. Thời điểm sát ranh giới ngày để phát hiện phân vùng theo sai timezone.
3. Cùng một instant được biểu diễn bằng offset khác nhau, nếu giao diện đầu vào cho phép nhiều offset. V1 ở bài chỉ nhận `Z`, nên ca offset khác phải bị từ chối ở chính giao diện v1.
4. Thời gian địa phương rơi vào khoảng giờ lặp hoặc giờ không tồn tại ở vùng có DST, nếu sản phẩm có nhận giờ địa phương.
5. Chạy cùng đường chuyển đổi dưới các cấu hình timezone đã được hỗ trợ; kết quả instant phải theo hợp đồng.

Nếu một bước cần giảm từ microsecond xuống millisecond, kiểm thử cả giá trị trước và sau. Với phép cắt được khai báo, `123456` microsecond trở thành `123000`; với phép làm tròn, kết quả có thể khác ở những giá trị khác. Không sửa fixture kỳ vọng theo kết quả mà thư viện tình cờ tạo ra.

## 9. CSV cần hợp đồng kiểu và trạng thái dữ liệu đi kèm

CSV không cung cấp trực tiếp cùng mô hình kiểu như một schema có decimal, timestamp và nullable array. Cấu hình suy luận kiểu của từng công cụ có thể biến mã có số 0 đầu thành số, tự hiểu ngày theo locale hoặc coi chuỗi rỗng là null.

Một hợp đồng CSV nên chốt encoding, dấu phân cách, quote, escape, header, thứ tự hoặc cách ánh xạ cột, kiểu từng cột, newline, trạng thái thiếu dữ liệu và cách biểu diễn cấu trúc lồng nhau. RFC 4180 mô tả việc đặt trong dấu nháy kép đối với trường có dấu phẩy, dấu nháy hoặc xuống dòng, cùng cách nhân đôi dấu nháy bên trong. Các lựa chọn bổ sung của hệ thống vẫn cần được ghi rõ. [RFC 4180, CSV Format](https://www.rfc-editor.org/rfc/rfc4180)

Để truyền ba trạng thái của `optional_note` mà không dùng một chuỗi sentinel có thể trùng dữ liệu thật, có thể chọn hai cột:

| `optional_note_state` | Ô `optional_note` | Ý nghĩa |
|---|---|---|
| `missing` | Rỗng | Trường không có trong bản ghi nguồn |
| `null` | Rỗng | Trường hiện diện và bằng null |
| `value` | Nội dung, có thể rỗng | Trường hiện diện và là chuỗi |

Đây là một mapping CSV riêng của ví dụ. Các tổ hợp như `missing` nhưng ô giá trị không rỗng phải bị từ chối. Nhờ cột trạng thái, `value` cộng ô rỗng vẫn khác `null` cộng ô rỗng.

Một hàng minh họa, dùng cột `tags_json` để chứa mảng theo cú pháp JSON:

```csv
order_id,customer_code,amount,quantity,event_time,note,optional_note_state,optional_note,tags_json
9007199254740993,0012,123.45,3,2026-12-01T00:30:00.123456Z,"Cà phê, gói ""A""",null,,[]
```

Bản ghi CSV này dùng nội dung `note` khác fixture JSON chuẩn để minh họa dấu phẩy và dấu nháy; không lấy hai đoạn minh họa đó làm cặp byte kỳ vọng tương đương. Khi xây test chuyển đổi thật, sinh cả hai biểu diễn từ cùng một bản ghi có kiểu đã được định nghĩa.

Đọc các cột định danh và tiền dưới dạng chuỗi trước khi áp dụng validator. `tags_json` phải qua hai lớp: parser CSV lấy nội dung ô, sau đó parser JSON kiểm tra mảng string. Không tách CSV bằng `split(",")`, cũng không tách bản ghi bằng cách đọc từng dòng nếu hợp đồng cho phép xuống dòng trong ô có quote.

Bộ fixture CSV nên có dấu phân cách bên trong nội dung, dấu nháy, ô rỗng, xuống dòng trong ô, Unicode, header sai, thiếu/thừa cột và cả file chỉ có header. Đừng dùng việc mở file trong phần mềm bảng tính rồi nhìn vài ô làm bằng chứng duy nhất về tính đúng của kiểu.

## 10. Schema nhị phân không loại bỏ nhu cầu kiểm thử

Avro, Protobuf, Parquet hoặc Arrow cung cấp mô hình kiểu và cơ chế mã hóa khác nhau. Chọn định dạng có schema giúp giảm suy đoán, nhưng vẫn cần kiểm tra mapping vào kiểu của từng runtime, logical type, nullability và cấu trúc lồng nhau.

Với Avro, kiểm thử cần xác định cả writer schema và reader schema. Giá trị mặc định của trường được dùng trong quá trình đọc dữ liệu thiếu trường theo cơ chế tiến hóa schema; sự có mặt của default không có nghĩa writer được tùy ý bỏ trường lúc mã hóa. Một test thêm trường mới nên chứng minh giá trị consumer nhìn thấy theo đúng cặp schema. [Apache Avro Specification: Records và Schema Resolution](https://avro.apache.org/docs/1.12.0/specification/)

Với Protobuf, đừng lấy kết quả kiểm thử binary để kết luận đường ProtoJSON cũng an toàn. ProtoJSON có mapping riêng: các kiểu nguyên 64 bit liên quan được biểu diễn bằng chuỗi thập phân, `bytes` bằng base64 và timestamp theo biểu diễn chuỗi được quy định. Quy tắc trường không biết và tiến hóa schema của đường JSON khác đường binary. [Protocol Buffers: ProtoJSON Format](https://protobuf.dev/programming-guides/json/)

Các ca nên có khi dữ liệu chứa kiểu phức tạp:

| Đặc tính | Ca kiểm thử |
|---|---|
| Decimal | Giá trị 0, sát giới hạn precision, scale sai, giá trị vượt miền |
| Bytes | Chuỗi byte rỗng, byte không phải văn bản, mapping base64 đúng ở giao diện yêu cầu |
| Nested record | Object con đầy đủ, con null, trường con thiếu nếu schema cho phép |
| Array | Rỗng, null nếu hợp đồng cho phép, phần tử null, phần tử lặp |
| Map | Khóa có Unicode, các miền khóa được hỗ trợ, thứ tự khóa không cam kết |
| Enum | Giá trị đã biết, giá trị mới và hành vi khi consumer cũ gặp giá trị đó |
| Schema | Writer cũ/reader mới, writer mới/reader cũ, schema ID không tìm được |

Chỉ tạo ca “hợp lệ” trong miền kiểu thật sự được hợp đồng hỗ trợ. Ví dụ, nếu một định dạng không biểu diễn trực tiếp kiểu khóa map mà nguồn dùng, cần một mapping như danh sách cặp khóa–giá trị và test mapping đó; không âm thầm đổi khóa thành chuỗi rồi giả định mọi khóa vẫn phân biệt được.

Đối với file phân tích, kiểm tra reader đọc được toàn bộ artifact, không chỉ vài hàng đầu. Một file bị cắt ở cuối, schema metadata sai hoặc block hỏng có thể làm cách đọc giới hạn số hàng tạo cảm giác file hoàn chỉnh. Giữ kiểm tra artifact hoàn tất và đối soát nội dung thành hai bước riêng.

## 11. Kiểm thử phân khung, vận chuyển và xử lý theo luồng

Cùng là JSON nhưng một JSON document, JSON Lines và các JSON message trong một broker có cách phân ranh giới khác nhau.

Trong hợp đồng JSON Lines minh họa, mỗi dòng vật lý chứa một object hoàn chỉnh, nội dung xuống dòng trong string phải được escape. Hợp đồng quy định rõ nhận LF và CRLF, có cho phép dòng trống không, có yêu cầu newline cuối file không và kích thước bản ghi tối đa. Những lựa chọn đó thuộc giao diện JSON Lines, không được suy từ parser JSON document.

```text
JSON document: một object hoặc cấu trúc gốc đã quy định / một artifact
JSON Lines:    một object / một dòng vật lý theo hợp đồng
Broker:        một payload / một message theo framing của broker
```

Test cần mô phỏng ranh giới thật:

- Hai object đặt liền nhau nhưng không có framing hợp lệ phải bị từ chối.
- Một chuỗi có `\n` sau giải mã không được tạo thêm bản ghi ở lớp framing.
- File bị dừng giữa object hoặc giữa ký tự UTF-8 phải được phát hiện.
- File nhiều phần chưa hoàn tất không được công bố thành batch hoàn chỉnh.
- Message được giao lại phải đi qua chính sách chống trùng hoặc giữ trùng đã quy định.

Định dạng dữ liệu không tự tạo ra đảm bảo xử lý đúng một lần. Với pipeline cần chống trùng theo `order_id` và phiên bản sự kiện, hãy kiểm thử gửi lại cùng message, khởi động lại consumer và phát lại một batch. Kiểm tra cả số bản ghi nhận, số bản ghi chấp nhận, số bản ghi loại bỏ/cách ly và số bản ghi cuối cùng ở đích.

Một quy tắc đối soát có thể là:

```text
Số bản ghi đã phân khung được
  = số chấp nhận + số từ chối/cách ly

Số hàng công bố ở đích
  = số chấp nhận sau quy tắc chống trùng và biến đổi đã khai báo
```

Nếu có lỗi không thể xác định ranh giới, chẳng hạn file bị hỏng ở lớp nén, không bịa số bản ghi từ chối. Báo lỗi artifact ở cấp file và giữ batch chưa công bố. Phương trình đối soát theo bản ghi chỉ áp dụng khi có thể đếm bản ghi một cách đáng tin cậy.

## 12. Đặt kiểm tra ở nhiều lớp và ghi lỗi có ích

Một ca thất bại cần cho biết sai ở lớp nào để người vận hành không phải đoán từ thông báo “không tương thích”.

| Lớp | Ví dụ lỗi | Bằng chứng nên giữ |
|---|---|---|
| Vận chuyển/artifact | File chưa hoàn tất, payload bị cắt | Định danh artifact, kích thước, checksum nếu có, dấu hoàn tất |
| Giải mã/framing | UTF-8 lỗi, JSON không hợp lệ, CSV thiếu quote | Vị trí byte/dòng nếu xác định được, mã lỗi parser |
| Schema/kiểu | `quantity` là boolean, thiếu `tags` | Contract version, đường dẫn trường, kiểu mong đợi/thực nhận |
| Miền giá trị | Tiền vượt precision, ngày không tồn tại | Mã ca, trường lỗi, quy tắc bị vi phạm |
| Ngữ nghĩa | Mất số 0 đầu, thiếu khác null bị gộp | Khóa đối chiếu, giá trị có kiểu và trạng thái hiện diện |
| Tập dữ liệu | Thiếu hàng, nhân bản, tổng tiền sai | Đếm đầu vào/đầu ra, khóa trùng, thống kê theo partition |

Một báo cáo test tối thiểu nên có `test_case_id`, producer/consumer và phiên bản, contract version, định dạng, cấu hình có ảnh hưởng, kết quả kỳ vọng/thực tế và nơi lưu artifact tái hiện. Khi dữ liệu có thông tin nhạy cảm, ghi khóa tham chiếu hoặc giá trị đã che theo chính sách, thay vì đổ toàn bộ payload vào log.

Thông báo tốt có dạng: “E04, Java → Python, `quantity`: nhận boolean, cần integer, contract `order-exchange/v1`”. Với lỗi so sánh, chỉ ra trường khác nhau và kiểu ở hai bên. Với lỗi schema ID, báo đúng ID không phân giải được thay vì giả vờ dữ liệu là danh sách rỗng.

Chính sách xử lý cũng cần được test: dừng batch, cách ly bản ghi hoặc giữ message để điều tra. Một khối `try/except` biến mọi lỗi thành `[]` khiến công việc điều phối báo thành công trong khi dữ liệu đã mất.

## 13. Tích hợp vào dbt, Spark và DataOps

Một chiến lược thực tế chia kiểm tra theo thời điểm nhưng dùng cùng hợp đồng:

1. **Khi sửa adapter:** chạy golden fixtures và các ca từ chối cho runtime bị ảnh hưởng; so sánh đầu ra có kiểu.
2. **Khi tích hợp:** chạy producer → consumer thật với cấu hình gần môi trường triển khai, kiểm tra cả một chiều và đường phát lại.
3. **Khi ghi vùng dữ liệu:** kiểm tra schema tường minh, đầy đủ file, số hàng và các trường dễ sai như ID, decimal, timestamp.
4. **Khi xây mô hình phân tích:** dùng kiểm tra phù hợp trong dbt hoặc SQL để bảo vệ tính duy nhất, không null, miền giá trị và đối soát đã định nghĩa.
5. **Khi vận hành:** theo dõi thay đổi tỷ lệ null, bản ghi bị từ chối, khóa trùng, thời gian sự kiện và chênh lệch đối soát.

Một kiểm tra `not_null` trong mô hình dbt không chứng minh adapter JavaScript đã giữ nguyên mã đơn hàng. Vì vậy cần kiểm thử ranh giới trước khi dữ liệu được biến đổi đến mức không còn truy ra lỗi gốc. Ngược lại, fixture đơn lẻ không thay thế đối soát số lượng trên batch sản xuất.

Để điều tra và phát lại, lưu tham chiếu tới payload hoặc file gốc, schema/contract version, schema ID nếu dùng, phiên bản adapter, thông tin nguồn, batch/message ID và cấu hình có ảnh hưởng. Cách lưu tùy kiến trúc, nhưng phải liên kết được artifact kiểm thử với lần chạy và kết quả ở đích. Đây là phần nối kiểm thử hợp đồng với theo dõi nguồn gốc dữ liệu.

Khi thay đổi schema, thêm fixture cho phiên bản mới cùng các cặp writer/reader còn được hỗ trợ. Với v1 nghiêm ngặt của bài, thêm `discount_code` làm consumer v1 từ chối; muốn triển khai cần một kế hoạch chuyển phiên bản hoặc thay đổi chính sách được thống nhất, không chỉ thêm cột ở producer rồi hy vọng bên đọc bỏ qua.

Chỉ đo hiệu năng sau khi đã xác lập tính đúng. Benchmark phải đối chiếu cùng dữ liệu, cấu hình và kết quả kiểm tra để tránh kết luận một parser nhanh hơn trong khi nó đang bỏ trường, bỏ bản ghi lỗi hoặc giảm độ chính xác. Ghi cả thông lượng, độ trễ, bộ nhớ và lượng dữ liệu bị từ chối khi đó là đặc tính của thử nghiệm.

## 14. Quy trình xây bộ kiểm thử từ đầu

Có thể áp dụng trình tự sau cho một đường trao đổi mới:

1. Liệt kê producer, consumer, định dạng, phiên bản và API chuyển đổi thực tế.
2. Chốt kiểu trên đường truyền, miền giá trị, timezone, precision, nullability, trường vắng và trường lạ.
3. Tạo một bản ghi chuẩn có kỳ vọng có kiểu; thêm ca biên bằng cách đổi từng đặc tính.
4. Tạo ca phải từ chối, gồm dữ liệu sai cú pháp, sai kiểu và sai miền giá trị.
5. Kiểm tra serializer và parser riêng với oracle, rồi kiểm tra cặp producer → consumer.
6. Thử chiều ngược, round-trip và những cặp phiên bản schema được cam kết hỗ trợ.
7. Mở rộng sang nhiều bản ghi, framing, file hoàn tất, trùng lặp và phát lại.
8. Gắn kết quả với artifact nguồn, phiên bản adapter và các bước đối soát ở đích.

Tiêu chí đạt phải viết được trước khi chạy. “Không ném exception” là tiêu chí quá yếu. Một tiêu chí cụ thể là: mọi fixture hợp lệ giữ đúng giá trị và trạng thái; mọi fixture sai bị từ chối đúng nhóm lỗi; số hàng và quy tắc chống trùng khớp hợp đồng; không có mất độ chính xác chưa được khai báo.

## 15. Bài tập thực hành

### Bài 1 — Thiết kế tập kiểm thử tối thiểu

Một dịch vụ Java ghi `order-exchange/v1`, một job Python đọc và ghi lại JSON cho JavaScript. Bạn chỉ có thể chạy tám ca trong bước kiểm tra nhanh.

Hãy chọn tám ca, nêu thuộc tính mà từng ca kiểm tra và vị trí cần quan sát kết quả. Ít nhất ba ca phải là dữ liệu bị từ chối. Giải thích vì sao một round-trip duy nhất không đủ.

### Bài 2 — Điều tra kết quả tưởng như đúng

Bản ghi chuẩn được ghi vào Spark. Sau đó, một API trả dữ liệu sau:

```json
{
  "order_id": "9007199254740992",
  "customer_code": "12",
  "amount": "123.45",
  "quantity": 3,
  "event_time": "2026-12-01T00:30:00.123000Z",
  "note": "Cà phê\nGói \"A\"",
  "tags": []
}
```

API trả HTTP thành công và JSON parser không báo lỗi. Chỉ ra từng khác biệt so với fixture chuẩn, lớp lỗi tương ứng và cách bổ sung test để xác định bước làm sai. Không giả định chỉ có một thư viện gây ra mọi khác biệt.

### Bài 3 — Chuyển ba trạng thái sang CSV

Cho ba bản ghi chỉ khác `optional_note`: A không có khóa, B có giá trị null và C có giá trị chuỗi rỗng.

Thiết kế giá trị hai cột CSV theo mapping trong bài. Nêu một tổ hợp không hợp lệ và giải thích vì sao chỉ dùng ô rỗng cho cả ba trường hợp làm mất thông tin.

### Bài 4 — Thay đổi schema và hướng kiểm thử

Producer muốn thêm `discount_code`, consumer v1 hiện từ chối trường lạ. Nhóm phát triển đề nghị chỉ chạy producer mới → consumer mới vì consumer mới đã đọc thành công.

Hãy chỉ ra đường trao đổi còn thiếu, các fixture cần bổ sung và một phương án triển khai để dữ liệu không bị consumer cũ từ chối bất ngờ. Nếu còn nhu cầu phát lại dữ liệu cũ, nêu thêm hướng cần kiểm thử.

### Bài 5 — Batch rỗng hay batch lỗi?

Một batch có ba file JSON Lines. Hai file hoàn chỉnh, mỗi file phân khung được 100 bản ghi; trong 200 bản ghi đó có 195 bản ghi hợp lệ và 5 bản ghi bị từ chối theo schema. File thứ ba bị cắt giữa một ký tự UTF-8; không có manifest tin cậy cho số bản ghi dự kiến của file này.

Pipeline hiện bắt mọi ngoại lệ của file thứ ba rồi trả danh sách rỗng, đánh dấu cả batch thành công. Hãy đề xuất kết quả vận hành đúng hơn. Bạn được phép kết luận chính xác những số lượng nào và chưa được phép kết luận số lượng nào?

## 16. Gợi ý tự đối chiếu

### Bài 1

Một lựa chọn hợp lý gồm: bản ghi chuẩn với ID lớn; `optional_note` vắng; `optional_note` rỗng; tiền bằng 0 và quantity bằng 0; mảng có thứ tự và phần tử lặp; `quantity=true`; tiền sai scale; khóa JSON trùng. Ba ca cuối phải bị từ chối.

Quan sát byte do Java ghi, trạng thái có kiểu sau Python đọc và dữ liệu JavaScript thực nhận. Đối chiếu với oracle độc lập ở từng ranh giới. Nếu rủi ro lớn nhất là thời gian hoặc lỗi vận chuyển, có thể thay một ca hợp lệ bằng fixture sát ranh giới ngày hoặc một artifact bị cắt; điều quan trọng là giải thích được mức bao phủ.

Round-trip duy nhất có thể bỏ sót hai bên cùng sai hoặc một bước đọc sai rồi ghi ra theo phép biến đổi bù. Nó cũng không chứng minh consumer khác đọc đúng và không kiểm tra được ca cần từ chối.

### Bài 2

Có bốn sai khác cần điều tra:

- `order_id` đổi từ `9007199254740993` thành `9007199254740992`: mất định danh, có dấu hiệu đi qua một biểu diễn số không giữ được giá trị gốc. Đây là giả thuyết cần truy vết, chưa phải kết luận về thư viện.
- `customer_code` đổi từ `0012` thành `12`: mất số 0 đầu; chuỗi kết quả cũng vi phạm ràng buộc bốn chữ số của v1.
- `event_time` đổi microsecond từ `123456` thành `123000`: mất độ chính xác chưa được v1 cho phép.
- `optional_note` từ hiện diện với null thành vắng: mất trạng thái hiện diện, dù cả hai trạng thái riêng lẻ đều được v1 chấp nhận.

`amount`, `quantity`, `note` và `tags` trong ví dụ không cho thấy sai khác với fixture chuẩn. HTTP thành công chỉ cho biết giao diện đã trả phản hồi; parser đọc được chỉ chứng minh một phần tính hợp lệ cú pháp.

Thêm kiểm tra có kiểu ngay sau từng bước đọc/ghi, lưu schema và cấu hình thực tế; chạy riêng đường Spark → Pandas, Spark → Arrow hoặc đường connector mà API đang dùng. Khi tìm được bước làm sai mới điều chỉnh adapter hoặc hợp đồng, rồi giữ fixture làm kiểm tra hồi quy.

### Bài 3

A có `optional_note_state=missing` và ô giá trị rỗng. B có `optional_note_state=null` và ô giá trị rỗng. C có `optional_note_state=value` và ô giá trị rỗng. Tổ hợp `missing` với ô giá trị `abc` là không hợp lệ theo mapping đã chọn.

Nếu chỉ dùng ô rỗng, decoder không đủ thông tin để phục hồi trạng thái nguồn. Đặt cùng một giá trị mặc định sau khi đọc không khôi phục được thông tin đã mất.

### Bài 4

Cần kiểm tra producer mới → consumer cũ vì đó là đường dễ bị triển khai lệch phiên bản. Với nhu cầu phát lại, kiểm tra producer/dữ liệu cũ → consumer mới. Nếu có consumer mới ghi ngược về một hệ thống cũ, hướng đó cũng phải nằm trong ma trận.

Thêm fixture có và không có `discount_code`, các giá trị hợp lệ/sai của trường mới và kỳ vọng của từng phiên bản. Có thể triển khai consumer hỗ trợ hợp đồng mới trước, định tuyến bằng phiên bản hoặc dùng adapter tạo payload v1 cho consumer cũ. Với v1 đang nghiêm ngặt, không được gọi thêm trường là thay đổi an toàn cho consumer cũ.

### Bài 5

Trong hai file hoàn chỉnh, có thể kết luận phân khung được 200 bản ghi, chấp nhận 195 và từ chối 5. Chưa thể kết luận tổng số bản ghi nguồn của cả batch hoặc tổng số bản ghi bị mất/từ chối trong file thứ ba.

Báo file thứ ba là lỗi artifact/giải mã và giữ trạng thái batch chưa hoàn tất theo chính sách công bố. Lưu tham chiếu nguồn và bằng chứng để lấy lại hoặc phát lại file. Có thể lưu kết quả tạm của hai file đầu nếu kiến trúc hỗ trợ, nhưng không âm thầm công bố batch đầy đủ. Khi chạy lại, kiểm thử chính sách chống trùng hoặc commit để 195 bản ghi hợp lệ không bị nhân đôi.

Việc trả danh sách rỗng đã gộp hai trạng thái khác nhau: file rỗng hợp lệ và file không thể đọc đầy đủ. Tách hai trạng thái này là điều kiện để điều phối, cảnh báo và đối soát phản ánh đúng chất lượng dữ liệu.
