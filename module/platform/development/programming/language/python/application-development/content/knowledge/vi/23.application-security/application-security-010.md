# Ngăn giải tuần tự hóa dữ liệu không tin cậy bằng cơ chế nguy hiểm

> **Trọng tâm bài học:** Thiết kế bộ đọc JSON có giới hạn và ánh xạ tường minh sang mã tin cậy. **Nguyên tắc cốt lõi:** Chỉ chấp nhận dữ liệu theo hợp đồng đóng; đầu vào ngoài hợp đồng bị từ chối, không tự quay lại bộ đọc cũ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phân tích dữ liệu với phục hồi một đồ thị đối tượng có hành vi.
- Chỉ ra các ranh giới mà dữ liệu cần được coi là chưa tin cậy, kể cả khi nằm trong hạ tầng nội bộ.
- Thiết kế hợp đồng JSON đóng: đúng trường, đúng kiểu, đúng phiên bản và đúng miền giá trị.
- Đặt giới hạn trước khi phân tích, thay vì chỉ kiểm tra sau khi đã cấp phát toàn bộ dữ liệu.
- Chuyển dữ liệu hợp lệ sang mô hình nội bộ và chọn xử lý bằng một bảng ánh xạ cố định.
- Ngừng nhận định dạng cũ bằng chính sách từ chối rõ ràng, không duy trì nhánh tự động quay lại cơ chế cũ.
- Kiểm tra các quyết định trên bằng dữ liệu hợp lệ, dữ liệu sai kiểu hoặc thiếu trường thông thường.

## 1. Bối cảnh và phạm vi bài học

Một ứng dụng Python có thể nhận dữ liệu từ tệp nhập của công cụ dòng lệnh, phần thân HTTP, hàng đợi tác vụ, bộ nhớ đệm hoặc cơ sở dữ liệu. Điểm chung là ứng dụng phải chuyển các byte bên ngoài thành giá trị có thể xử lý. Quyết định quan trọng nằm ở chỗ bước chuyển đổi đó được phép làm gì: chỉ đọc dữ liệu, hay còn phục hồi đối tượng và kích hoạt hành vi của chương trình.

Trong phạm vi xây dựng và phát hành ứng dụng Python, thiết kế nên ưu tiên **định dạng chỉ chứa dữ liệu, hợp đồng rõ ràng, giới hạn tài nguyên và ánh xạ tường minh sang mã tin cậy**. Bài học sử dụng một yêu cầu tạo báo cáo làm ví dụ xuyên suốt. Mọi ví dụ chỉ xử lý JSON thông thường; các định dạng không được chấp nhận chỉ xuất hiện dưới dạng nhãn. Không cần tạo dữ liệu nguy hiểm để học cách thiết kế ranh giới này.

## 2. Hiểu đúng vấn đề: dữ liệu không nên mang quyền chọn mã

**Tuần tự hóa** là biểu diễn dữ liệu dưới dạng có thể lưu hoặc truyền. **Giải tuần tự hóa** là dựng lại biểu diễn trong bộ nhớ. Thuật ngữ thứ hai bao phủ nhiều cơ chế rất khác nhau.

| Cơ chế | Kết quả mong muốn | Quyền không nên trao cho đầu vào |
|---|---|---|
| Đọc hợp đồng dữ liệu | Chuỗi, số, danh sách, bảng khóa–giá trị | Chọn lớp, mô-đun hoặc hàm của ứng dụng |
| Xác thực hợp đồng | Kết luận chấp nhận hoặc từ chối | Tự thêm quyền, tự sửa phiên bản hoặc tự suy đoán định dạng |
| Ánh xạ nội bộ | Mô hình do mã nguồn ứng dụng định nghĩa | Chỉ định constructor tùy ý hoặc thay đổi bảng xử lý |
| Thực hiện nghiệp vụ | Một hành động đã được xác thực quyền | Dùng tính hợp lệ của dữ liệu để thay thế kiểm tra quyền |

Một định dạng phục hồi đối tượng có thể mang nhiều thông tin hơn giá trị nghiệp vụ cần thiết. Trong khi đó, yêu cầu báo cáo thường chỉ cần vài trường như loại báo cáo và số dòng tối đa. Truyền cả cấu trúc đối tượng Python làm tăng quyền của dữ liệu mà không tạo lợi ích tương ứng cho hợp đồng này.

Tài liệu Python cảnh báo rằng định dạng `pickle` không phù hợp với dữ liệu không tin cậy và khuyến nghị cân nhắc định dạng trao đổi dữ liệu như JSON cho trường hợp đó. Bài học vì vậy không tiếp nhận hay chuyển đổi đầu vào bằng cơ chế phục hồi đối tượng. [Tài liệu Python về an toàn của pickle](https://docs.python.org/3/library/pickle.html#module-pickle).

Hai nguyên tắc cần giữ riêng:

1. **An toàn của cơ chế đọc:** thao tác đọc không được khôi phục hành vi do đầu vào quyết định.
2. **Tính hợp lệ và quyền sử dụng:** giá trị đọc được vẫn phải qua hợp đồng và kiểm tra quyền nghiệp vụ.

JSON giúp thu hẹp cơ chế biểu diễn, nhưng không tự cung cấp giới hạn tài nguyên, quyền truy cập hoặc tính đúng đắn của yêu cầu.

## 3. Xác định ranh giới tin cậy trong ứng dụng Python

Không suy ra độ tin cậy chỉ từ nơi dữ liệu đang được lưu. Một bản ghi có thể đã đi qua nhiều bước trước khi tới bộ đọc hiện tại.

| Nguồn đầu vào | Câu hỏi cần trả lời | Chính sách cho ví dụ báo cáo |
|---|---|---|
| CLI nhận tệp nhập | Tệp do ai tạo và có thể bị sửa trước khi đọc không? | Chỉ nhận hợp đồng JSON phiên bản đã biết, đọc có giới hạn |
| API HTTP | Phần thân có được giới hạn trước khi vào tiến trình ứng dụng không? | Giới hạn ở lớp nhận và kiểm tra lại trong ứng dụng |
| Hàng đợi tác vụ | Producer nào được ghi, consumer nào được đọc? | Hợp đồng dữ liệu dùng chung, kiểm tra lại tại consumer |
| Cache | Ai có quyền ghi hoặc khôi phục snapshot? | Coi giá trị đọc ra là dữ liệu, xác thực trước khi dùng |
| Cơ sở dữ liệu | Trường này từng nhận dữ liệu từ bên ngoài hay hệ thống cũ không? | Không phục hồi đối tượng tùy ý từ cột dữ liệu |
| Tệp xuất nhập giữa dịch vụ | Nguồn gốc và phiên bản hợp đồng có được quản lý không? | Chỉ nhận định dạng và phiên bản đã công bố |

Mạng nội bộ, tài khoản đã đăng nhập hoặc một chữ ký hợp lệ không làm thay đổi năng lực của bộ đọc. Xác thực nguồn và toàn vẹn là các lớp bảo vệ cần thiết khi phù hợp, nhưng không phải lý do để mở lại cơ chế nguy hiểm. Nguồn được phép gửi dữ liệu vẫn có thể có lỗi, dùng sai phiên bản hoặc bị cấp quyền quá rộng.

Một đường đi dễ kiểm soát là:

```mermaid
flowchart TD
    A["Byte bên ngoài"] --> B{"Định dạng và kích thước hợp lệ?"}
    B -->|Không| R["Từ chối yêu cầu"]
    B -->|Có| C["Giải mã UTF-8 và chặn độ sâu"]
    C --> D["Phân tích JSON thành giá trị cơ bản"]
    D --> E{"Hợp đồng đóng hợp lệ?"}
    E -->|Không| R
    E -->|Có| F["Tạo yêu cầu nội bộ và tra bảng xử lý cố định"]
    F --> G["Tạo kế hoạch dữ liệu thuần"]
    G --> H{"Danh tính và quyền hợp lệ?"}
    H -->|Không| R
    H -->|Có| I["Thực hiện tác vụ được phép"]
    C -. "Lỗi dữ liệu" .-> R
    D -. "Lỗi cú pháp hoặc giới hạn" .-> R
```

Không gộp tất cả các bước thành một hàm vừa đọc dữ liệu, vừa tạo đối tượng, vừa truy cập cơ sở dữ liệu. Tách bước giúp xác định rõ lúc nào có thể phát sinh tác dụng phụ.

## 4. Chọn định dạng và công bố chính sách từ chối

Với ví dụ này, chính sách là **chỉ nhận JSON UTF-8, không nén, có hợp đồng phiên bản 1**.

| Nhãn định dạng | Quyết định của hợp đồng này | Lý do thiết kế |
|---|---|---|
| `json` | Chấp nhận để tiếp tục xác thực | Đáp ứng nhu cầu dữ liệu đơn giản của yêu cầu |
| `pickle` | Từ chối | Không dùng định dạng phục hồi đối tượng cho ranh giới này |
| `marshal` | Từ chối | Không thuộc hợp đồng trao đổi dữ liệu của ứng dụng |
| `yaml` | Từ chối | Không mở thêm họ bộ đọc và cơ chế kiểu dữ liệu tại ranh giới này |
| Nhãn khác hoặc thiếu nhãn bắt buộc của giao thức | Từ chối | Không tự đoán một hợp đồng chưa được hỗ trợ |

Bảng này là chính sách cho ứng dụng minh họa, không phải tuyên bố rằng mọi cách dùng mọi định dạng ngoài JSON đều giống nhau. Điểm thực hành là không giữ một bộ đọc đa định dạng khi nhu cầu nghiệp vụ chỉ cần một định dạng dữ liệu.

Đuôi tệp, nhãn định dạng và `Content-Type` là tín hiệu để chọn đường xử lý đã cấu hình, không phải bằng chứng rằng phần thân hợp lệ. Sau khi nhãn được chấp nhận, ứng dụng vẫn phải phân tích và xác thực. Nếu JSON không hợp lệ, kết quả là lỗi JSON; không thử lại bằng định dạng khác.

Tương tự, thay đổi cách mã hóa hoặc đóng gói dữ liệu không phải là biện pháp làm cho một cơ chế đọc trở nên an toàn. Chỉ mở các lớp truyền tải thực sự cần thiết; mỗi lớp được hỗ trợ phải có giới hạn riêng trước khi tạo ra dữ liệu đầu vào cho lớp kế tiếp.

## 5. Hợp đồng dữ liệu cho yêu cầu báo cáo

Giả sử ứng dụng có hai báo cáo được định nghĩa sẵn: `sales` và `stock`. Người gửi chỉ được chọn một mã báo cáo và số dòng tối đa. Danh tính người dùng, phạm vi cửa hàng, truy vấn và vị trí ghi kết quả do phía ứng dụng quản lý, không nằm trong tài liệu JSON này.

Một yêu cầu hợp lệ:

```json
{
  "version": 1,
  "report": "sales",
  "limit": 100
}
```

Các quy tắc của hợp đồng:

| Thành phần | Quy tắc |
|---|---|
| Giá trị gốc | Một object JSON |
| Tập trường | Chính xác `version`, `report`, `limit` |
| `version` | Số nguyên có giá trị `1` |
| `report` | Chuỗi thuộc tập `sales`, `stock` |
| `limit` | Số nguyên từ `1` đến `1000` |
| Trường lạ | Từ chối, không bỏ qua âm thầm |
| Giá trị thiếu | Từ chối, không suy đoán từ định dạng cũ |
| Khóa trùng | Từ chối trước khi dựng dictionary kết quả |
| Quy tắc số của đường truyền | Chỉ dùng token số nguyên; không ép kiểu chuỗi hoặc boolean |

Một bản mô tả JSON Schema có thể được dùng để trao đổi hợp đồng giữa các nhóm:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ReportRequestV1",
  "type": "object",
  "additionalProperties": false,
  "required": ["version", "report", "limit"],
  "properties": {
    "version": {"type": "integer", "const": 1},
    "report": {"type": "string", "enum": ["sales", "stock"]},
    "limit": {"type": "integer", "minimum": 1, "maximum": 1000}
  }
}
```

Trong JSON Schema, `properties` mô tả các trường nhưng không tự buộc chúng xuất hiện. Cần `required` để yêu cầu trường và `additionalProperties: false` để đóng tập trường. [Tham chiếu object của JSON Schema](https://json-schema.org/understanding-json-schema/reference/object).

Schema trên mô tả giá trị dữ liệu, không mô tả đầy đủ chính sách tiếp nhận byte. Một lưu ý khi so sánh công cụ: JSON Schema xem số có giá trị nguyên là `integer` kể cả khi biểu diễn có phần thập phân bằng không; bộ đọc minh họa bên dưới chủ động chỉ nhận token số nguyên. Đây là quy tắc đường truyền chặt hơn, cần được công bố cùng schema. [Tham chiếu kiểu số của JSON Schema](https://json-schema.org/understanding-json-schema/reference/numeric).

Không nhận một schema do người gửi cung cấp để quyết định cách xác thực chính yêu cầu của họ. Schema dùng trong production phải thuộc mã nguồn hoặc tài nguyên được quản lý của ứng dụng. Với thư viện xác thực có hỗ trợ tham chiếu, chỉ sử dụng tài nguyên cục bộ đã phê duyệt; việc xác thực yêu cầu không cần tự truy cập mạng.

## 6. Bộ đọc JSON có giới hạn và không phục hồi đối tượng tùy ý

Ví dụ sau dùng thư viện chuẩn Python và kiểu chú thích tương thích Python 3.11 trở lên. Có thể đặt mã trong mô-đun nội bộ `report_contract.py`. Mục tiêu của mã là trả về một yêu cầu đã kiểm tra cấu trúc, chưa tạo báo cáo và chưa chạm tới hệ thống bên ngoài.

Các con số `4096` byte, độ sâu `2` và tối đa `8` thành viên mỗi object là ngân sách minh họa cho hợp đồng rất nhỏ này. Chúng cần được lựa chọn theo dữ liệu hợp lệ thực tế, không sao chép thành chuẩn chung cho mọi API.

```python
import json
from dataclasses import dataclass


MAX_BODY_BYTES = 4096
MAX_DEPTH = 2
MAX_OBJECT_MEMBERS = 8
MAX_KEY_CHARS = 32
MAX_INTEGER_DIGITS = 6
REPORT_CODES = frozenset({"sales", "stock"})
REQUIRED_FIELDS = frozenset({"version", "report", "limit"})


class RequestError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def require_json_format(format_name: str) -> None:
    if format_name != "json":
        raise RequestError("unsupported_format")


def check_depth(text: str) -> None:
    # Bo chan do sau; json.loads van chiu trach nhiem kiem tra cu phap.
    depth = 0
    in_string = False
    escaped = False

    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char in "{[":
            depth += 1
            if depth > MAX_DEPTH:
                raise RequestError("too_deep")
        elif char in "}]":
            depth -= 1
            if depth < 0:
                raise RequestError("invalid_json")


def bounded_integer(token: str) -> int:
    digits = token[1:] if token.startswith("-") else token
    if len(digits) > MAX_INTEGER_DIGITS:
        raise RequestError("integer_too_long")
    return int(token)


def reject_non_integer_number(token: str) -> None:
    raise RequestError("unsupported_number")


def object_with_unique_keys(pairs: list[tuple[str, object]]) -> dict:
    if len(pairs) > MAX_OBJECT_MEMBERS:
        raise RequestError("too_many_fields")

    result = {}
    for key, value in pairs:
        if len(key) > MAX_KEY_CHARS:
            raise RequestError("field_name_too_long")
        if key in result:
            raise RequestError("duplicate_field")
        result[key] = value
    return result


@dataclass(frozen=True, slots=True)
class ReportRequest:
    version: int
    report: str
    limit: int


def validate_report(data: object) -> ReportRequest:
    if type(data) is not dict:
        raise RequestError("object_required")
    if set(data) != REQUIRED_FIELDS:
        raise RequestError("invalid_fields")

    if type(data["version"]) is not int or data["version"] != 1:
        raise RequestError("unsupported_version")
    if type(data["report"]) is not str:
        raise RequestError("invalid_report")
    if data["report"] not in REPORT_CODES:
        raise RequestError("invalid_report")
    if type(data["limit"]) is not int:
        raise RequestError("invalid_limit")
    if not 1 <= data["limit"] <= 1000:
        raise RequestError("invalid_limit")

    return ReportRequest(
        version=data["version"],
        report=data["report"],
        limit=data["limit"],
    )


def decode_report(raw: bytes, *, format_name: str) -> ReportRequest:
    require_json_format(format_name)
    if type(raw) is not bytes:
        raise RequestError("bytes_required")
    if not raw or len(raw) > MAX_BODY_BYTES:
        raise RequestError("invalid_body_size")

    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise RequestError("invalid_encoding") from exc

    check_depth(text)
    try:
        data = json.loads(
            text,
            parse_int=bounded_integer,
            parse_float=reject_non_integer_number,
            parse_constant=reject_non_integer_number,
            object_pairs_hook=object_with_unique_keys,
        )
    except json.JSONDecodeError as exc:
        raise RequestError("invalid_json") from exc

    return validate_report(data)
```

### Vì sao các bước phải theo thứ tự này?

**Giới hạn byte trước giải mã và phân tích.** Nếu đã nhận một phần thân không giới hạn vào RAM rồi mới kiểm tra `len`, ứng dụng đã trả một phần chi phí quá sớm. Kiểm tra trong `decode_report` là hàng rào thứ hai; lớp nhận dữ liệu vẫn phải đọc có giới hạn.

**Quét độ sâu trước bộ phân tích.** Bộ chặn chỉ đếm dấu mở và đóng container bên ngoài chuỗi. Nó theo dõi dấu thoát để không coi dấu ngoặc bên trong chuỗi là cấu trúc. Nó không xác nhận JSON hoàn chỉnh; bộ phân tích chuẩn tiếp tục chịu trách nhiệm về cú pháp. Độ sâu gốc được tính là `1`. Hợp đồng báo cáo là phẳng nên không cần cấu trúc lồng sâu.

**Chặn số ngoài hợp đồng ngay trong bộ đọc.** Hàm đọc số nguyên giới hạn chiều dài token trước khi chuyển đổi. Hợp đồng không dùng số thực, do đó từ chối nhóm số này thay vì chuyển đổi rồi mới làm tròn. Boolean được kiểm tra riêng bằng `type(...) is int`, vì phép kiểm tra rộng theo quan hệ kế thừa của Python không biểu đạt chính xác yêu cầu số nguyên của hợp đồng.

**Không để khóa trùng bị thu gọn âm thầm.** Hook nhận các cặp khóa–giá trị và chỉ tạo dictionary thông thường. Hook không chọn lớp hoặc chạy xử lý nghiệp vụ. Giới hạn số thành viên trong hook xảy ra sau khi bộ phân tích đã tạo danh sách cặp; nó bổ sung cho giới hạn byte, không thay thế giới hạn byte.

**Đóng hợp đồng trước constructor.** Chỉ ba giá trị đã kiểm tra mới được truyền qua các tham số được viết rõ. Không chuyển nguyên dictionary đầu vào thành tham số đối tượng. Dataclass ở đây là cấu trúc dữ liệu nội bộ đơn giản, không phải công cụ tự xác thực kiểu; chú thích kiểu không thay thế các điều kiện trong `validate_report`. [Tài liệu Python về dataclasses](https://docs.python.org/3/library/dataclasses.html#module-dataclasses).

Bộ giải mã JSON chuẩn có các điểm tùy biến để xử lý số và cặp thuộc tính; bản thân JSON vẫn có thể gây tốn CPU hoặc bộ nhớ nếu dữ liệu không được giới hạn. Vì vậy lựa chọn định dạng phải đi cùng ngân sách tài nguyên. [Tài liệu Python về JSON](https://docs.python.org/3.13/library/json.html#module-json).

Ví dụ này cố ý nhỏ và không phải một bộ phân tích tổng quát cho mọi hợp đồng. Nếu ứng dụng cần mảng lớn, số thập phân hoặc nhiều mô hình lồng nhau, cần thiết kế lại ngân sách, hợp đồng và bộ đọc phù hợp thay vì tăng toàn bộ ngưỡng một cách tùy tiện.

## 7. Sản phẩm mẫu: ánh xạ tường minh sang xử lý tin cậy

Sau khi đọc được `ReportRequest`, ứng dụng đã có một mã báo cáo hợp lệ. Mã đó chỉ nên tra cứu trong bảng do người phát triển định nghĩa, không quyết định tên mô-đun, lớp hay thuộc tính cần nạp.

Ví dụ dưới đây tiếp nối mô-đun trên và chỉ tạo **kế hoạch dữ liệu**. Hai hàm trong bảng không truy cập cơ sở dữ liệu và không ghi tệp.

Kịch bản đầu-cuối dùng yêu cầu JSON hợp lệ ở phần 5: ghép khối mã phần 6 và khối dưới vào `report_contract.py`, đưa byte của yêu cầu với nhãn `json` qua `decode_report`, rồi truyền kết quả vào `make_plan`. Sản phẩm trả về là `ReportPlan(source_code="sales_summary", row_limit=100)`, không phải báo cáo đã thực thi.

```python
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class ReportPlan:
    source_code: str
    row_limit: int


def sales_plan(request: ReportRequest) -> ReportPlan:
    return ReportPlan(source_code="sales_summary", row_limit=request.limit)


def stock_plan(request: ReportRequest) -> ReportPlan:
    return ReportPlan(source_code="stock_summary", row_limit=request.limit)


REPORT_BUILDERS = MappingProxyType({
    "sales": sales_plan,
    "stock": stock_plan,
})


def make_plan(request: ReportRequest) -> ReportPlan:
    builder = REPORT_BUILDERS[request.report]
    return builder(request)
```

Những thuộc tính quan trọng của bảng này:

- Khóa là mã nghiệp vụ ngắn, không phải chỉ dẫn về cấu trúc mã nguồn.
- Giá trị là tham chiếu tới hàm được viết và rà soát trong ứng dụng.
- Bảng không được ghép thêm từ JSON, bản ghi cơ sở dữ liệu hoặc metadata do người gửi cung cấp.
- Việc bổ sung báo cáo mới đi qua sửa mã, kiểm thử và phát hành, không qua một trường đặc biệt trong yêu cầu.
- `MappingProxyType` giúp tránh sửa bảng ngoài ý muốn qua giao diện này; nó không thay thế việc bảo vệ mã nguồn và môi trường chạy.

Nhánh ngoại lệ của cùng kịch bản: nếu thiếu `version`, `decode_report` trả lỗi `invalid_fields` trước constructor; không gọi `make_plan` và không thử định dạng khác. Đây là lỗi hợp đồng cần producer sửa, không phải một kế hoạch mặc định.

**Kiểm tra quyền vẫn phải đứng trước thao tác thực tế.** Một người có thể gửi đúng `report = "sales"` nhưng không được xem doanh thu của một cửa hàng cụ thể. Phạm vi dữ liệu phải lấy từ danh tính đã xác thực và chính sách phía máy chủ. Kết quả của `decode_report` chỉ có nghĩa là cấu trúc hợp lệ, không có nghĩa là đã được cấp quyền.

Các constructor, validator và builder ở ranh giới dữ liệu nên có tính chất thuần: không gửi mạng, không đọc bí mật, không mở tệp do đầu vào chỉ định. Nhờ đó, bước đọc và bước kiểm tra chưa tạo tác dụng phụ ngay cả khi yêu cầu bị từ chối ở bước sau.

## 8. Tích hợp vào CLI, HTTP và tác vụ nền

### 8.1. CLI: giới hạn ngay khi đọc tệp

Nếu cần đọc một tệp JSON bằng CLI, hãy đọc tối đa ngân sách cộng thêm một byte để nhận biết phần vượt ngưỡng. Ví dụ này được gọi với một luồng nhị phân đã mở theo lựa chọn của người vận hành:

```python
def read_report_stream(stream) -> ReportRequest:
    raw = stream.read(MAX_BODY_BYTES + 1)
    return decode_report(raw, format_name="json")
```

Hàm chỉ phù hợp với luồng có quy ước đọc tệp nhị phân thông thường. Nó không phải bộ đọc thông điệp mạng có chia khung. Với stdin hoặc luồng có thể chờ vô hạn, còn cần quy định kết thúc đầu vào và cơ chế timeout phù hợp môi trường chạy. Không ghi toàn bộ nội dung tệp vào thông báo lỗi khi việc xác thực thất bại.

### 8.2. HTTP qua WSGI hoặc ASGI

Bộ chuyển tiếp HTTP có trách nhiệm:

1. Chỉ chấp nhận media type đã công bố cho endpoint này; nhãn nội bộ truyền vào bộ đọc là `json` sau khi cổng định dạng chấp nhận.
2. Áp dụng trần phần thân tại proxy hoặc máy chủ nếu có, và giới hạn tổng byte thực sự đọc trong ứng dụng.
3. Khi đọc theo khối, kiểm tra tổng độ dài trước khi nối thêm khối. Không chỉ dựa vào giá trị độ dài do phía gửi khai báo.
4. Dừng và trả lỗi khi vượt giới hạn, tuân theo cơ chế đóng hoặc hủy đọc của máy chủ và framework đang dùng.
5. Đưa byte đã giới hạn vào `decode_report`, sau đó kiểm tra quyền trước khi chạy nghiệp vụ.

Vì hợp đồng minh họa không hỗ trợ nén, adapter từ chối lớp nội dung nén thay vì tự giải nén. Nếu một sản phẩm khác cần nén, ngân sách phải bao gồm cả byte truyền và byte sau giải nén; kiểm tra kích thước cuối cùng sau khi đã giải nén hết là quá muộn.

Có thể phân loại lỗi ở adapter theo một quy ước nhất quán: định dạng không hỗ trợ, phần thân quá lớn, dữ liệu không hợp lệ. Không trả traceback hay thông tin nội bộ của bộ đọc. Cần phân biệt lỗi do yêu cầu với lỗi lập trình; không bắt mọi ngoại lệ rồi tiếp tục với giá trị mặc định.

### 8.3. Hàng đợi tác vụ

Cấu hình producer và consumer cùng chỉ chấp nhận định dạng dữ liệu đã chọn. Một producer dùng JSON không đủ nếu consumer vẫn nhận thêm định dạng cũ. Consumer phải xác thực lại hợp đồng vì đây là một ranh giới tiếp nhận mới, không mặc định rằng mọi bản tin đều đến từ phiên bản producer hiện tại.

Với lỗi hợp đồng có tính chất cố định, không thử lại vô hạn: chuyển sang trạng thái bị từ chối hoặc khu vực cách ly theo chính sách vận hành, ghi mã lỗi và nguồn hợp lệ cần thiết. Không có lý do kỳ vọng bản tin thiếu trường tự trở nên hợp lệ sau lần thử thứ mười. Lỗi hạ tầng tạm thời và lỗi hợp đồng cần hai chính sách thử lại khác nhau.

Nếu tác vụ cần quyền theo thời điểm thực hiện, phải kiểm tra quyền tại worker. Không tin các trường tự khai về người dùng hoặc quyền hạn. Tránh truyền toàn bộ đối tượng phiên làm việc; dùng dữ liệu nghiệp vụ tối thiểu và tra cứu trạng thái được quản lý khi cần.

### 8.4. Đóng gói và phát hành

Giữ bộ đọc và mô hình hợp đồng trong một mô-đun nhỏ để CLI, API và worker dùng chung. Kiểm tra cấu hình thực tế của từng tiến trình: một bản phát hành có mã đọc mới nhưng worker cũ còn hoạt động vẫn để lại đường tiếp nhận không mong muốn.

Khi dùng thư viện xác thực ngoài, quản lý phiên bản phụ thuộc và cấu hình nghiêm ngặt một cách tường minh. Không giả định thư viện sẽ tự từ chối ép kiểu, trường lạ hay dữ liệu quá lớn. Các kiểm tra đó là điều khoản của ứng dụng và phải được kiểm chứng ở đúng lớp thực thi chúng.

## 9. Di chuyển khỏi định dạng cũ mà không mở nhánh quay lui

Mục tiêu di chuyển là loại bỏ đường đọc cũ khỏi ranh giới dữ liệu, không chỉ đổi định dạng của các yêu cầu mới.

Một quy trình phù hợp với ví dụ:

1. **Lập danh mục điểm đọc và điểm ghi.** Bao gồm API, CLI, producer, consumer, cache, cột dữ liệu, bản sao lưu và công cụ quản trị có liên quan. Ghi rõ chủ sở hữu và phiên bản hợp đồng.
2. **Công bố JSON phiên bản 1 và thời điểm ngừng nhận nhãn cũ.** Đưa schema và quy tắc tiếp nhận byte vào cùng tài liệu tích hợp.
3. **Cập nhật bên tạo dữ liệu.** Dữ liệu mới chỉ được ghi theo hợp đồng JSON. Dùng khóa cache, tên luồng hoặc phiên bản bản ghi mới để tách biệt với dữ liệu cũ.
4. **Từ chối định dạng ngoài hợp đồng tại bên đọc.** Không thử đọc theo định dạng cũ khi JSON thất bại, khi thiếu phiên bản hoặc khi gặp nhãn không hỗ trợ.
5. **Tái tạo dữ liệu cần giữ từ nguồn dữ liệu nghiệp vụ đã được quản lý.** Cache có thể xóa có kiểm soát và làm ấm lại; báo cáo có thể dựng lại từ bảng nghiệp vụ được cấp quyền. Không viết bộ chuyển đổi nhận tệp không tin cậy rồi phục hồi đối tượng để xuất JSON.
6. **Xử lý phần chưa tái tạo được như một ngoại lệ dữ liệu.** Cách ly hoặc lưu trữ theo chính sách; chưa xác định được nguồn và hợp đồng thì không nạp vào tiến trình phục vụ yêu cầu. Việc chấp nhận mất hay giữ dữ liệu phải do chủ sở hữu dữ liệu quyết định.
7. **Loại bỏ cấu hình và mã hỗ trợ cũ.** Kiểm tra cả ảnh triển khai, tiến trình nền và công cụ chạy theo lịch, không chỉ nhánh API chính.
8. **Theo dõi nhãn bị từ chối và hoàn tất việc chuyển đổi các bên còn lại.** Không phục hồi bộ đọc cũ chỉ để làm giảm số lỗi trên bảng theo dõi.

Đối với rollback, giữ nguyên nguyên tắc chỉ nhận định dạng dữ liệu đã duyệt. Có thể quay lui tính năng báo cáo hoặc tạm dừng một consumer trong khi sửa sự cố; không dùng rollback làm lý do để mở lại bộ đọc nguy hiểm. Nếu có nhiều phiên bản JSON đang được hỗ trợ, việc chuyển đổi giữa chúng phải dựa trên các giá trị cơ bản đã xác thực và một bảng phiên bản tường minh.

## 10. Kiểm thử hợp đồng bằng dữ liệu thông thường

Các kiểm thử sau dùng `unittest`, không gửi dữ liệu tới dịch vụ nào. Chúng giả định mã bộ đọc nằm trong `report_contract.py`. Các trường hợp bị từ chối chỉ là dữ liệu sai kiểu, thiếu trường và các nhãn định dạng; không cần nội dung của định dạng không được hỗ trợ.

```python
import unittest

from report_contract import (
    ReportRequest,
    RequestError,
    decode_report,
    require_json_format,
)


class ReportContractTests(unittest.TestCase):
    def test_valid_request(self):
        raw = b'{"version":1,"report":"sales","limit":100}'
        actual = decode_report(raw, format_name="json")
        self.assertEqual(actual, ReportRequest(1, "sales", 100))

    def test_limit_string_is_not_coerced(self):
        raw = b'{"version":1,"report":"sales","limit":"100"}'
        with self.assertRaises(RequestError) as error:
            decode_report(raw, format_name="json")
        self.assertEqual(error.exception.code, "invalid_limit")

    def test_boolean_is_not_a_row_limit(self):
        raw = b'{"version":1,"report":"sales","limit":true}'
        with self.assertRaises(RequestError) as error:
            decode_report(raw, format_name="json")
        self.assertEqual(error.exception.code, "invalid_limit")

    def test_report_must_be_a_string(self):
        raw = b'{"version":1,"report":2,"limit":100}'
        with self.assertRaises(RequestError) as error:
            decode_report(raw, format_name="json")
        self.assertEqual(error.exception.code, "invalid_report")

    def test_version_is_required(self):
        raw = b'{"report":"sales","limit":100}'
        with self.assertRaises(RequestError) as error:
            decode_report(raw, format_name="json")
        self.assertEqual(error.exception.code, "invalid_fields")

    def test_unsupported_format_labels(self):
        for label in ("pickle", "yaml", "marshal"):
            with self.subTest(label=label):
                with self.assertRaises(RequestError) as error:
                    require_json_format(label)
                self.assertEqual(error.exception.code, "unsupported_format")


if __name__ == "__main__":
    unittest.main()
```

Những kiểm thử này xác nhận một phần hợp đồng, không phải bằng chứng đầy đủ về an toàn của toàn bộ hệ thống. Các lớp triển khai còn cần được kiểm tra bằng cấu hình và quan sát vận hành:

| Hạng mục rà soát | Bằng chứng cần có |
|---|---|
| Đọc có giới hạn | Giới hạn ở lớp nhận, không chỉ ở hàm xử lý sau khi đọc hết |
| Phạm vi định dạng | Producer, consumer, API và CLI chỉ đi qua đường đọc đã duyệt |
| Ngân sách tài nguyên | Có giới hạn byte, độ sâu, số thành viên, độ dài token và số yêu cầu đồng thời phù hợp |
| Không có tác dụng phụ khi đọc | Parser, validator và constructor không truy cập dịch vụ hay thay đổi dữ liệu |
| Ánh xạ xử lý | Bảng xử lý cố định, không mở rộng từ đầu vào |
| Quyền nghiệp vụ | Kiểm tra danh tính và phạm vi dữ liệu trước thao tác thực tế |
| Di chuyển dữ liệu | Dữ liệu cũ được tái tạo hoặc cách ly, không tự quay lại định dạng cũ |

Không đánh giá cơ chế giới hạn bằng cách thử dữ liệu không giới hạn trên môi trường dùng chung. Ngưỡng, cấu hình và phạm vi trách nhiệm của từng lớp phải được xác nhận trong môi trường kiểm thử do đội ngũ quản lý.

## 11. Ghi nhận lỗi và vận hành

Mã lỗi ổn định giúp bên tích hợp sửa yêu cầu mà không cần biết chi tiết bên trong. Chẳng hạn, `invalid_fields` chỉ ra tập trường không đúng; `invalid_limit` chỉ ra giá trị giới hạn không hợp lệ. API có thể ánh xạ chúng sang mô tả công khai phù hợp, còn CLI hiển thị thông báo ngắn cùng mã thoát thất bại.

Nên ghi:

- Mã lỗi có tập giá trị giới hạn.
- Tên điểm tiếp nhận và phiên bản ứng dụng.
- Kích thước đầu vào thực tế đã quan sát trong giới hạn cho phép.
- Mã tương quan do hệ thống quản lý để nối các bước xử lý.

Không nên ghi toàn bộ phần thân, thông tin phiên, token hoặc dữ liệu cá nhân để chẩn đoán một lỗi hợp đồng. Nhãn do phía gửi cung cấp không nên được dùng trực tiếp làm nhãn metric không giới hạn; gom các giá trị không hỗ trợ vào một nhóm cố định.

Theo dõi tỷ lệ từ chối theo nhóm producer đã biết có ích khi di chuyển định dạng. Số lỗi tăng sau phát hành có thể là dấu hiệu một thành phần vẫn dùng hợp đồng cũ. Cách khắc phục là cập nhật thành phần đó hoặc tạm dừng luồng liên quan, không bật lại cơ chế đọc cũ một cách tự động.

Giới hạn mỗi bản tin cũng chưa đủ để bảo vệ cả tiến trình. Cần cân nhắc giới hạn đồng thời, thời gian xử lý, quyền của tài khoản chạy dịch vụ, tài nguyên của worker và chính sách thử lại. Đây là các lớp giảm ảnh hưởng bổ sung, không thay thế lựa chọn định dạng và hợp đồng an toàn.

## 12. Lỗi thường gặp và cách sửa

| Nhầm lẫn | Cách hiểu và xử lý đúng |
|---|---|
| “Có bắt ngoại lệ là đủ” | Từ chối sau lỗi không thay thế việc ngăn tác dụng phụ và chi phí trước lỗi |
| “Có JSON là không cần kiểm tra” | Vẫn cần giới hạn tiếp nhận, kiểm tra hợp đồng và quyền nghiệp vụ |
| “Có dataclass là đã kiểm tra kiểu” | Dataclass tổ chức dữ liệu; xác thực runtime phải có bước riêng |
| “Dữ liệu ở cache nội bộ là tin cậy” | Phải xét quyền ghi, nguồn dữ liệu trước đó và đường khôi phục |
| “Có chữ ký thì định dạng nào cũng được” | Toàn vẹn không làm thay đổi năng lực của cơ chế đọc |
| “Đuôi tệp đúng thì bỏ qua nội dung” | Nhãn chỉ chọn đường xử lý, phần thân vẫn phải hợp lệ |
| “Bỏ qua trường lạ giúp tương thích” | Với hợp đồng đóng, trường lạ phải được từ chối; thay đổi cần phiên bản rõ ràng |
| “Nếu đọc JSON lỗi thì thử định dạng trước đây” | Lỗi JSON phải kết thúc yêu cầu; không mở đường đọc thứ hai |
| “Constructor là nơi tiện nhất để làm mọi thứ” | Giữ constructor và validator không có tác dụng phụ, tách bước thực hiện |
| “Một ngưỡng lớn dùng chung cho mọi kênh sẽ đơn giản hơn” | Ngân sách phải theo nhu cầu hợp lệ và tài nguyên của từng điểm nhận |

Nguyên nhân và hệ quả của từng lỗi trong bảng, theo đúng thứ tự các hàng:

1. Bắt lỗi sau khi đọc không thu hồi được chi phí hoặc tác dụng phụ đã phát sinh. Sửa bằng giới hạn trước phân tích và giữ parser không có tác dụng phụ.
2. Nhầm định dạng với hợp đồng khiến giá trị sai kiểu hoặc không được phép đi tiếp.
3. Chú thích kiểu không kiểm tra runtime nên đối tượng có thể chứa giá trị sai. Gọi `validate_report` trước constructor.
4. Bỏ qua nguồn gốc cache khiến lỗi dữ liệu vượt qua ranh giới tiếp nhận mới. Xác thực lại theo hợp đồng khi đọc cache.
5. Nhầm toàn vẹn với an toàn cơ chế đọc khiến hợp đồng không được kiểm tra đầy đủ. Giữ cổng chỉ nhận `json` dù chữ ký hợp lệ.
6. Tin nhãn thay vì kiểm tra phần thân khiến dữ liệu thiếu trường vẫn có thể được dùng. Đưa byte đã giới hạn qua `decode_report`.
7. Bỏ qua trường lạ che lỗi producer và làm các kênh diễn giải khác nhau.
8. Thử định dạng cũ giữ lại đường đọc đã ngừng hỗ trợ và làm mất chính sách từ chối.
9. Trộn khởi tạo với nghiệp vụ có thể thay đổi dữ liệu trước khi kiểm tra quyền xong.
10. Ngưỡng không theo kênh có thể làm tiến trình cấp phát quá nhiều trước khi từ chối.

## 13. Bài thực hành

### Đề bài

Một công cụ CLI và một API cùng tạo báo cáo `sales` hoặc `stock`. API chuyển công việc sang hàng đợi. Hợp đồng duy nhất được công bố là JSON phiên bản 1 với ba trường như phần 5. Mỗi tài liệu tối đa `4096` byte; `limit` từ `1` đến `1000`. Thông tin người dùng và phạm vi dữ liệu không lấy từ tài liệu này.

Hãy hoàn thành các việc sau trên giấy hoặc trong môi trường học tập cục bộ:

1. Vẽ vị trí kiểm tra kích thước ở CLI, API và consumer. Phân biệt kiểm tra trong lúc nhận với kiểm tra sau khi đã có byte.

   Dữ kiện: ba kênh cùng nhận tài liệu tối đa `4096` byte. Đầu ra: ba đường nhận có nhãn kiểm tra và số byte CLI cần đọc để phát hiện vượt ngưỡng.

2. Giải thích vì sao yêu cầu có `limit` là chuỗi số phải bị từ chối, thay vì tự chuyển thành số.

   Dữ kiện: JSON `{"version":1,"report":"sales","limit":"100"}`, nhãn `json`. Đầu ra: kiểu thực tế, kiểu yêu cầu, mã lỗi và lý do không ép kiểu.

3. Nêu vị trí lấy phạm vi dữ liệu người dùng được phép xem trước khi thực hiện báo cáo.

   Dữ kiện: JSON hợp lệ `{"version":1,"report":"stock","limit":50}`, danh tính máy chủ chỉ cho phép cửa hàng `A`. Đầu ra: thứ tự lấy phạm vi, kiểm tra quyền, thực thi và quyết định khi quyền không đạt.

4. Đề xuất cách xử lý cache cũ mang nhãn định dạng không được hỗ trợ mà không đưa cache đó qua bộ đọc cũ.

   Dữ kiện: nhãn cache là `pickle`; một nhóm tái tạo được từ nguồn nghiệp vụ đã cấp quyền, nhóm khác chưa rõ nguồn. Đầu ra: bảng quyết định cho hai nhóm và cách rollback không mở bộ đọc cũ.

5. Liệt kê các quyết định cần sửa khi bổ sung một báo cáo mới, từ hợp đồng đến bảng xử lý và quyền truy cập.

   Dữ kiện: thêm mã `returns` bên cạnh `sales`, `stock`, vẫn giữ ba trường hiện tại. Đầu ra: danh sách thành phần cần sửa và điều kiện phải xem lại phiên bản hợp đồng.

6. Chọn hai trường hợp sai kiểu hoặc thiếu trường thông thường ở phần kiểm thử và giải thích bước nào từ chối từng trường hợp.

   Dữ kiện: dùng fixture `limit` là chuỗi và fixture thiếu `version` ở phần 10 qua ba kênh CLI, API, consumer. Đầu ra: ma trận fixture–kênh ghi mã lỗi và xác nhận chưa dựng `ReportRequest` hoặc thực thi nghiệp vụ.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. CLI đọc tối đa ngân sách cộng một byte (`4097`); API giới hạn ở lớp nhận và trong ứng dụng; consumer có giới hạn nhận bản tin cùng xác thực hợp đồng riêng. Không bước nào mặc định rằng bước trước đã làm thay.
2. Chuỗi số không phải số nguyên theo hợp đồng. Tự ép kiểu làm mờ trách nhiệm của producer và có thể khiến các kênh chấp nhận khác nhau. Kiểu thực tế là chuỗi, yêu cầu là số nguyên, mã lỗi `invalid_limit`.
3. Phạm vi dữ liệu đến từ danh tính và chính sách phía máy chủ: lấy phạm vi `A`, kiểm tra quyền, rồi mới thực thi trong phạm vi đó; quyền không đạt thì từ chối. Cấu trúc JSON hợp lệ không cấp quyền xem dữ liệu.
4. Cache có thể được vô hiệu hóa có kiểm soát và tái tạo từ nguồn nghiệp vụ được quản lý. Nếu không thể tái tạo, cách ly và quyết định giữ dữ liệu theo chủ sở hữu; không tự phục hồi đối tượng từ cache. Rollback có thể tạm dừng consumer hoặc tính năng nhưng vẫn giữ chính sách chỉ nhận JSON.
5. Báo cáo mới cần cập nhật tập mã được phép, mô tả schema, hàm xử lý cố định, bảng ánh xạ, kiểm thử và chính sách quyền. Nếu thay đổi phá vỡ hợp đồng hiện tại, phải có kế hoạch phiên bản và triển khai tương thích.
6. Trường `limit` mang kiểu chuỗi bị chặn tại kiểm tra kiểu của `validate_report` với `invalid_limit`; thiếu `version` bị chặn tại bước kiểm tra tập trường với `invalid_fields` trước khi dựng `ReportRequest`. Ma trận cả ba kênh phải cho cùng các mã này vì dùng chung hợp đồng; chưa dựng yêu cầu nên chưa thực thi nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Xác thực nguồn gửi và lựa chọn cơ chế đọc giải quyết hai vấn đề khác nhau như thế nào?
2. Vì sao schema chỉ có `properties` chưa bảo đảm đủ trường và không có trường lạ?
3. Boolean trong Python có quan hệ thế nào với `int`, và bộ đọc tránh nhầm lẫn ra sao?
4. JSON Schema và bộ đọc minh họa có nhất thiết cùng chấp nhận số nguyên được viết với phần thập phân bằng không không?
5. `MappingProxyType` bảo vệ điều gì, và vì sao không thay thế kiểm tra quyền nghiệp vụ?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Xác thực nguồn kiểm chứng bên gửi, còn cơ chế đọc quyết định dữ liệu có thể làm gì trong tiến trình. Nguồn hợp lệ vẫn có thể gửi sai hợp đồng, nên hai lớp không thay thế nhau.
2. `properties` chỉ ràng buộc trường khi có mặt. Cần `required` để buộc xuất hiện và `additionalProperties: false` để từ chối trường lạ vì đó là các điều kiện độc lập.
3. `bool` là lớp con của `int`, nên kiểm tra kế thừa rộng có thể nhận boolean. Ví dụ dùng `type(value) is int` để chỉ nhận đúng kiểu số nguyên theo hợp đồng.
4. Không. Schema xét giá trị nguyên, còn bộ đọc từ chối token số thực qua `parse_float`; quy tắc đường truyền chặt hơn này phải được công bố để các bên không hiểu khác nhau.
5. Proxy ngăn sửa bảng qua giao diện đó, không bảo vệ toàn bộ mã nguồn và không cấp quyền dữ liệu. Có builder phù hợp không có nghĩa người gọi được xem báo cáo, nên vẫn phải kiểm tra phạm vi trước thực thi.

</details>

## Checklist trước khi xuất bản

- [ ] Tất cả điểm nhận chỉ chấp nhận JSON UTF-8 không nén; nhãn ngoài hợp đồng không mở bộ đọc khác.
- [ ] CLI, HTTP và consumer có giới hạn ngay khi nhận; bộ đọc kiểm tra lại tối đa `4096` byte trước giải mã.
- [ ] Ngân sách độ sâu, thành viên, khóa và token số đã công bố; không dùng hook sau phân tích thay giới hạn byte.
- [ ] Ba trường, kiểu, phiên bản và miền giá trị được kiểm tra trước constructor, không ép kiểu hoặc bỏ qua trường lạ.
- [ ] Fixture hợp lệ, sai kiểu và thiếu trường thông thường cho đúng kết quả hoặc mã lỗi; lỗi hợp đồng không thử lại vô hạn.
- [ ] Bảng xử lý cố định không nhận phần mở rộng từ đầu vào; parser, validator và builder không có tác dụng phụ.
- [ ] Danh tính và phạm vi do máy chủ quản lý được kiểm tra trước thực thi; log không ghi toàn bộ phần thân hay thông tin phiên.
- [ ] Mọi tiến trình đã bỏ định dạng cũ; cache được tái tạo hoặc cách ly, rollback không mở lại bộ đọc cũ.

## 14. Tổng kết

Ngăn giải tuần tự hóa nguy hiểm bắt đầu từ việc giới hạn quyền của dữ liệu. Với yêu cầu báo cáo, dữ liệu chỉ cần mô tả một lựa chọn trong hợp đồng, không cần mô tả đối tượng Python hay mã cần nạp.

Thiết kế có thể duy trì qua phát hành gồm bốn phần đi cùng nhau: **chỉ nhận định dạng dữ liệu đã chọn; giới hạn trước khi phân tích; xác thực hợp đồng đóng; ánh xạ tường minh sang mã tin cậy rồi kiểm tra quyền trước khi thực hiện**. Khi loại bỏ định dạng cũ, giữ chính sách từ chối nhất quán ở mọi đường tiếp nhận và tái tạo dữ liệu từ nguồn được quản lý, thay vì để một nhánh tương thích âm thầm mở lại rủi ro.

## Tài liệu tham khảo

- [Python: json](https://docs.python.org/3.13/library/json.html#module-json): Tra cứu các hook xử lý số, cặp thuộc tính và lưu ý giới hạn tài nguyên khi đọc JSON.
- [Python: pickle](https://docs.python.org/3/library/pickle.html#module-pickle): Tra cứu cảnh báo an toàn để xác định vì sao không nhận dữ liệu không tin cậy qua cơ chế phục hồi đối tượng.
- [JSON Schema: Object](https://json-schema.org/understanding-json-schema/reference/object): Tra cứu `properties`, `required` và `additionalProperties` để xây dựng hợp đồng đóng.
