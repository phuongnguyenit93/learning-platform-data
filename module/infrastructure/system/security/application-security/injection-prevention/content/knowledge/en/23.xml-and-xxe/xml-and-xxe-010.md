# XML error handling: xử lý lỗi XML an toàn, nhất quán và không làm lộ dữ liệu

> **Chương:** XML và XXE  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Trọng tâm:** Cách ứng dụng phát hiện, phân loại, phản hồi, ghi log và phục hồi khi gặp XML không hợp lệ hoặc có cấu trúc nguy hiểm; đặc biệt là những lỗi liên quan DTD, XML External Entity (XXE), resource resolution, XML Schema, giới hạn tài nguyên và dữ liệu đi qua các sink khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lỗi cú pháp XML**, **lỗi chính sách bảo mật của parser**, **lỗi schema**, **lỗi dữ liệu nghiệp vụ**, **lỗi phân quyền** và **lỗi hệ thống**.
2. Giải thích vì sao lỗi ở giai đoạn parser không được kích hoạt việc **fallback sang cấu hình yếu hơn**, và vì sao kiểm tra sau parse thường quá muộn để chặn XXE.
3. Thiết kế response XML/API có **mã lỗi ổn định, thông điệp an toàn, request ID** và HTTP status phù hợp mà không phản chiếu raw input, parser trace, file path hay URI nhạy cảm.
4. Ghi log/telemetry XML errors đủ để điều tra nhưng không làm lộ **secret, PII, raw XML, URI nội bộ hoặc stack trace** cho client.
5. Thực hiện luồng **fail closed**, giới hạn kích thước và tài nguyên, validation theo thứ tự, không ghi dữ liệu nửa vời khi XML bị lỗi.
6. Triển khai những ví dụ xử lý ngoại lệ an toàn với **Python defusedxml**, **Java JAXP** và **.NET XmlReader**.
7. Hiểu những lỗi riêng ở XML Schema, XSLT, XInclude, chữ ký XML và parser lồng nhau.
8. Viết **unit/integration tests** kiểm chứng cả response, logging, zero unauthorized I/O, timeout và tính toàn vẹn nghiệp vụ.

## 1. Vì sao XML error handling là một phần của phòng vệ injection?

Một ứng dụng nhập XML thường có pipeline như sau:

```mermaid
flowchart TD
    A["HTTP XML / file upload / queue"] --> B["Kiểm tra quyền và giới hạn byte"]
    B --> C["XML parser cấu hình an toàn"]
    C --> D["XML structure / schema validation"]
    D --> E["Object-level authorization + business validation"]
    E --> F["Ghi dữ liệu / phát sự kiện / trả kết quả"]
    C --> G["Parser exception"]
    D --> H["Schema error"]
    E --> I["Business / permission error"]
    G --> J["Bản đồ lỗi có kiểm soát"]
    H --> J
    I --> J
    J --> K["Response an toàn + log/audit đã giảm dữ liệu"]
```

XML không chỉ là một string. Tùy parser và tùy cấu hình, quá trình đọc XML có thể diễn giải **DTD, entity declarations, external resources**, schema hoặc transformation. Khi đầu vào không tin cậy kích hoạt đường xử lý này, nó có thể tạo request HTTP hoặc đọc file **ngay trong quá trình parse**.

Hệ quả: **lỗi được phát hiện sau parse không bảo đảm side effect chưa xảy ra**. Nếu một parser đã tải external entity rồi báo “XML không hợp lệ”, việc ứng dụng trả HTTP 400 không xóa được request đã gửi hoặc file đã bị đọc.

**Nguyên tắc cốt lõi:** phòng vệ thực thi **trước và trong lúc parse**; error handling là lớp quyết định **từ chối an toàn, không thử lại yếu hơn, không lộ thông tin, không để trạng thái nửa vời**.

### 1.1. Ba mục tiêu đồng thời

- **Tính bảo mật (confidentiality):** không đưa nội dung entity, đường dẫn file, cấu hình server, token, dữ liệu cá nhân hoặc stack trace vào response.
- **Tính toàn vẹn (integrity):** XML lỗi không tạo bản ghi, thay quyền, phát event hoặc thực hiện cập nhật một phần.
- **Tính sẵn sàng (availability):** XML quá lớn, nhiều node, entity expansion hoặc processor treo phải được từ chối/giới hạn tài nguyên.

### 1.2. Những điều error handling không làm được một mình

Một `try/catch` quanh parser không tự ngăn XXE, SSRF hay DoS; nó chỉ bắt exception **nếu có**. Nếu cấu hình vẫn cho phép external entities, một XML có thể được parse thành công sau khi đọc file nhạy cảm mà **không ném lỗi nào**. Vì vậy không thể xem “đã bắt tất cả parser exception” là bằng chứng an toàn.

## 2. Phân loại lỗi XML theo từng ranh giới

Cách phân loại hữu ích nhất là dựa vào **giai đoạn nào phát hiện lỗi và hành động cần thực hiện**, không chỉ tên exception của thư viện.

| Nhóm | Ví dụ | Xử lý hợp lý |
|---|---|---|
| **Transport / request** | Content-Type không hỗ trợ, body vượt giới hạn, encoding không cho phép | Từ chối trước khi parser được tạo/chạy. |
| **XML syntax / well-formedness** | Tag không đóng, quote sai, entity reference không khai báo, XML malformed | Thông báo chung “Tài liệu XML không hợp lệ”; không gửi nguyên parser message. |
| **Security policy** | DOCTYPE bị cấm, entity declaration, external resource bị yêu cầu, giới hạn entity | Từ chối; không thử lại với parser cho phép DTD. |
| **XML structure / schema** | Root sai, field thiếu, namespace sai, XML không đúng XSD do server chọn | Trả lỗi nghiệp vụ có mã ổn định, chỉ công bố field được phép. |
| **Business value** | Số âm, ngày ngoài khoảng, trùng order ID | Không thay đổi dữ liệu; thông báo theo hợp đồng API. |
| **Authentication / authorization** | Thiếu token, không có quyền nhập invoice, object thuộc tenant khác | Trả 401/403 hoặc response che tồn tại theo policy; không để lộ XML nội bộ. |
| **Parser configuration / dependency** | Feature `disallow-doctype-decl` không hỗ trợ, external access flag thất bại | **Lỗi vận hành/bảo mật**, fail closed, không coi là “XML client sai”. |
| **Resource / infrastructure** | Out-of-memory pressure, timeout, disk/network nội bộ không sẵn sàng | Dừng job theo quota, cleanup, response không tiết lộ nội bộ. |
| **Downstream processor** | XSLT import thất bại, schema resolver lỗi, parse lại bởi một thư viện khác | Áp chính sách từng processor; không chuyển sang chế độ unrestricted. |

### 2.1. Một exception có thể đại diện nhiều nguyên nhân

Ví dụ `SAXParseException` trong Java có thể báo XML malformed, DTD bị cấm, lỗi validation hoặc giới hạn resource. `XmlException` trong .NET cũng bao phủ nhiều tình huống. **Không nên phân loại nguyên nhân bảo mật chỉ bằng cách search text trong `exception.getMessage()`.**

Thông điệp parser có thể thay đổi theo version/provider/ngôn ngữ và đôi khi chứa **XML snippet, URI, tên file hoặc thông tin vị trí**. Nó phù hợp cho điều tra ở môi trường kiểm soát hơn là khóa API công khai.

### 2.2. Policy violation khác lỗi hệ thống

- Nếu client gửi DOCTYPE trong endpoint **cấm DTD**, từ chối tài liệu là kết quả chính sách đúng.
- Nếu ứng dụng **không thiết lập được** cờ cấm DTD khi khởi động, đây là **lỗi cấu hình hệ thống**. Không đánh dấu XML input là thủ phạm, và không cho ứng dụng parse với mặc định yếu.
- Nếu một schema nội bộ do server quản lý bị thiếu, đó là lỗi dependency/deployment, không tự động là lỗi dữ liệu người dùng.

Thiết kế error taxonomy phải giúp người vận hành phát hiện **sự cố cấu hình bảo mật**, thay vì che nó bằng mã chung “bad XML”.

## 3. Xử lý lỗi phải bắt đầu trước khi parser nhận dữ liệu

Đường xử lý an toàn cho một endpoint XML:

1. **Authentication / trust boundary:** xác định ai gửi, ai chịu trách nhiệm job và chính sách tenant.
2. **Transport size limit:** giới hạn bytes tại reverse proxy/web framework/stream reader; không đọc hết một upload vô hạn rồi mới đo độ dài.
3. **Content-Type/encoding policy:** chỉ chấp nhận định dạng và encoding được hỗ trợ; không biến mọi body thành XML theo suy đoán.
4. **Parser cấu hình fail closed:** cấm DTD/entity/external resource nếu không cần; dùng resolver deny-all và giới hạn tài nguyên.
5. **Parse trong phạm vi được kiểm soát:** timeout, giới hạn memory/depth/node/event theo khả năng; cleanup stream/reader khi lỗi.
6. **Structure/schema validation:** root, namespace, element, attribute, số lượng và kiểu dữ liệu theo hợp đồng.
7. **Business authorization + validation:** object ID/tenant/role, quota, trạng thái giao dịch.
8. **Commit có kiểm soát:** chỉ ghi dữ liệu/phát event sau khi tất cả kiểm tra bắt buộc đã PASS.
9. **Response/log:** thông điệp an toàn cho caller; telemetry có correlation ID và không chứa secret/raw XML.

### 3.1. Không chỉ kiểm tra kích thước sau khi parse

```python
# KHÔNG NÊN: ứng dụng đã đọc toàn bộ body, có thể rất lớn.
xml_bytes = request.stream.read()
if len(xml_bytes) > MAX_XML_BYTES:
    return error(413)
```

Trong thực tế, đọc không giới hạn có thể đã tiêu tốn memory trước khi kiểm tra. Nên áp dụng giới hạn ngay ở proxy/ASGI/WSGI middleware và streaming đọc tối đa `MAX_XML_BYTES + 1` byte rồi từ chối nếu vượt.

### 3.2. Không dùng regex như XXE firewall

```python
# KHÔNG ĐỦ: một chuỗi tìm từ khóa không thay cấu hình parser.
if b"<!DOCTYPE" in xml_bytes:
    raise ValueError("Rejected")
```

Có nhiều encoding và biến thể lexical; với XML malformed, parser có thể có cách xử lý khác. Mục tiêu là **parser không được phép resolve external entities** dù tiền kiểm tra chuỗi có nhận ra hay không. Nếu muốn có bước phát hiện sớm để tối ưu, vẫn phải giữ cấu hình parser an toàn làm ranh giới bắt buộc.

### 3.3. Không “sửa dữ liệu” bằng fallback parser

```python
# KHÔNG AN TOÀN: parser chặt lỗi -> retry bằng parser lỏng.
try:
    document = strict_parse(xml_bytes)
except Exception:
    document = legacy_unsafe_parse(xml_bytes)
```

Đây là **security downgrade**: một XML bị từ chối vì DOCTYPE/DTD/encoding lại được đưa vào parser thứ hai có external resolution bật.

Hướng đúng là trả lỗi thuộc một taxonomy ổn định, ghi nhận metadata phục vụ sửa tương thích, hoặc yêu cầu đối tác gửi lại XML theo schema. Nếu bắt buộc có luồng legacy hỗ trợ DTD, luồng đó phải được **thiết kế riêng, xác thực/định tuyến có chủ đích và giới hạn resolver**, không được kích hoạt chỉ vì parser an toàn ném exception.

## 4. Định nghĩa response API an toàn và nhất quán

Một API thường cần cho caller biết **đã gửi dữ liệu sai ở đâu**, nhưng không cần tiết lộ nội bộ parser.

Ví dụ phản hồi khi XML malformed:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://docs.example.invalid/problems/xml-invalid",
  "title": "Tài liệu XML không hợp lệ",
  "status": 400,
  "code": "XML_INVALID",
  "requestId": "req-demo-001",
  "detail": "Không thể xử lý tài liệu XML theo định dạng được hỗ trợ."
}
```

`docs.example.invalid` là URL minh họa cho mã lỗi có tài liệu, không phải endpoint thực tế. Ứng dụng có thể dùng response schema hiện có thay vì Problem Details; quan trọng là hợp đồng **nhất quán, an toàn, có thể kiểm thử**.

### 4.1. Bảng ánh xạ HTTP status tham khảo

| Điều kiện | HTTP status thường phù hợp | Public code gợi ý |
|---|---|---|
| Content-Type không phải XML được hỗ trợ | `415 Unsupported Media Type` | `UNSUPPORTED_MEDIA_TYPE` |
| Payload lớn hơn quota | `413 Content Too Large` | `PAYLOAD_TOO_LARGE` |
| XML không well-formed | `400 Bad Request` | `XML_INVALID` |
| DOCTYPE/entity bị cấm | `400 Bad Request` | `XML_UNSUPPORTED_FEATURE` |
| XML hợp cú pháp nhưng không đúng cấu trúc/schema nghiệp vụ | `422 Unprocessable Content` hoặc `400` theo hợp đồng | `XML_SCHEMA_INVALID` |
| Field nghiệp vụ không hợp lệ | `422` hoặc `400` theo hợp đồng | `INVALID_BUSINESS_DATA` |
| Thiếu authentication | `401 Unauthorized` | `AUTH_REQUIRED` |
| Không có quyền | `403 Forbidden` hoặc `404` nếu chính sách che tồn tại | `FORBIDDEN` |
| Xung đột trạng thái nghiệp vụ | `409 Conflict` | `BUSINESS_CONFLICT` |
| Vượt rate/concurrency limit | `429 Too Many Requests` hoặc `503` theo loại quota | `RATE_LIMITED` |
| Parser/security feature không khởi tạo được | `500/503` tùy vận hành | `SERVICE_UNAVAILABLE` |
| Downstream dependency tạm thời lỗi | `503 Service Unavailable` khi phù hợp | `SERVICE_UNAVAILABLE` |

**Không máy móc dùng cùng một HTTP status cho mọi hệ thống.** Các mã status phải tuân theo hợp đồng API và cách framework biểu diễn lỗi; điều cốt lõi là không biến **security configuration failure** thành một request “khách hàng nhập sai XML” hoặc tiếp tục xử lý với parser yếu hơn.

### 4.2. Những dữ liệu không nên trả cho caller

Không trả trực tiếp:

- Raw `SAXParseException.getMessage()` / `XmlException.Message` / parser traceback.
- `systemId` hoặc URI của external DTD/entity do parser cố resolve.
- Đường dẫn như `C:\service\config\...` hay `/srv/app/...`.
- Nội dung file, entity-expanded text hoặc XML fragment có PII.
- Java stack trace, phiên bản thư viện nội bộ hoặc nội dung config file.
- Tên database table, secret, token, danh sách tài nguyên tenant khác.
- Những lỗi validator nội bộ chứa thông tin schema không công khai.

Một số API có thể công bố **field path** được kiểm soát (ví dụ `invoice.code`), một **mã lỗi schema** và vị trí tương đối trong tài liệu nếu điều đó phù hợp threat model. Chỉ phát hành giá trị **đã được chuẩn hóa từ một allowlist**, không phản chiếu raw exception để tạo thông báo “chi tiết”.

## 5. Ghi log XML errors: đủ điều tra nhưng không lộ dữ liệu

Một log hữu ích trả lời: *giai đoạn nào lỗi, request nào, tenant/service nào, loại lỗi gì, phiên bản policy nào, có external I/O ngoài ý muốn không?* Nó không cần chứa toàn bộ XML input.

### 5.1. Ví dụ log có cấu trúc

```json
{
  "event": "xml_import_rejected",
  "requestId": "req-demo-001",
  "component": "invoice-import",
  "phase": "xml_parse",
  "errorCode": "XML_INVALID",
  "parserPolicy": "deny-dtd-v2",
  "contentLength": 428,
  "durationMs": 12,
  "accepted": false
}
```

Dữ liệu `requestId` phải do server sinh/kiểm soát hoặc được chuẩn hóa; không dùng nguyên chuỗi chứa newline từ client làm ID log. Nếu log tenant/user, tuân thủ chính sách phân loại dữ liệu và quyền xem log.

### 5.2. Những cách log có nguy cơ

```python
# KHÔNG NÊN: log raw XML và parser exception không kiểm soát.
logger.error("parse failed: %s; body=%s", exc, raw_xml)
```

Log này có thể gây:

- Lộ PII, dữ liệu khách hàng, chữ ký XML, token hoặc secret trong body.
- Lộ đường dẫn file/URI nội bộ do parser/validator đưa vào exception.
- **Log injection / log forging** nếu XML chứa newline/control characters và log pipeline không escape đúng.
- Tăng chi phí log/đĩa nếu input quá lớn.
- Stored XSS trong trang quản trị log nếu viewer render log string thành HTML không an toàn.

### 5.3. Log metadata, không phải payload

Ưu tiên `errorCode` ổn định, `phase` và correlation ID. Nếu cần hash phục vụ đối chiếu, phải đánh giá rủi ro liên kết dữ liệu và các chính sách quyền riêng tư: hash một nội dung có không gian giá trị nhỏ không tự ẩn danh.

Stack trace và exception detail chỉ nên được lưu **trong kênh vận hành được phân quyền, có retention và redaction thích hợp** khi thật sự cần. Không copy toàn bộ error object có thể chứa URI/response body vào những sự kiện telemetry mà nhiều nhóm có quyền đọc.

### 5.4. Tránh biến log thành một parser hoặc sink mới

Khi phát log tới một công cụ index/search, web dashboard hoặc AI triage, **log text tiếp tục là dữ liệu không tin cậy**. Không render raw XML log bằng `innerHTML` hoặc biến lỗi parser thành prompt chỉ thị có quyền. Tại mỗi sink cần bảo vệ riêng.

## 6. Lỗi schema khác lỗi parser và khác lỗi quyền

XML có thể **well-formed** mà vẫn không đáp ứng contract:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <totalCents>không-phải-số</totalCents>
</invoice>
```

Parser có thể tạo DOM thành công. Lỗi nằm ở **business type validation** hoặc schema: `totalCents` phải là số nguyên thuộc miền giá trị được phép.

### 6.1. Tách lớp xử lý

- Parser: XML hợp cú pháp và không vi phạm chính sách DTD/entity/resolver.
- Schema: element, namespace, cardinality, attribute/type đúng định dạng.
- Business: giá, tiền tệ, ngày, trạng thái và logic miền.
- Authorization: người gửi có được import đơn hàng hoặc tác động customer ID đó không?

**Một XML hợp XSD không chứng minh người gửi có quyền thao tác mọi object** trong XML. Ngược lại, một request thiếu quyền có thể bị từ chối trước parse để tránh xử lý tốn tài nguyên không cần thiết.

### 6.2. Schema cũng có nguồn tài nguyên ngoài

Các cơ chế XSD như `schemaLocation`, include/import hoặc external DTD có thể kích hoạt resource resolution nếu validator được cấu hình cho phép. **Chọn schema ở server**, không để client quyết định arbitrary URI; cấu hình external access restrictions và resolver cho chính validator.

Nếu schema validator báo lỗi, không được “khắc phục” bằng cách tự tải mọi schema URL mà XML đề xuất. Đó là cách biến **error handling** thành **SSRF**.

### 6.3. Vị trí dòng/cột là thông tin cần phân loại

Một số parser hỗ trợ line/column cho lỗi well-formedness. Trả line/column có thể hữu ích với công cụ import dành cho nhà phát triển, nhưng:

- Không kèm raw line text trừ khi đã có chính sách kiểm soát nội dung.
- Không trả `systemId`/resource path nội bộ.
- Không coi dòng/cột là dữ liệu đáng tin để quyết định quyền.
- Không xây một logic security dựa vào text/position của exception, vì parser khác nhau có thể báo vị trí khác nhau.


## 7. Python: xử lý lỗi an toàn bằng `defusedxml`

Khi XML đến từ HTTP body, file upload hoặc partner integration, Python có thể dùng `defusedxml` để từ chối DTD, entity declaration và external references theo chính sách. Parser cần được cấu hình **trước khi nhận input**; error handling chỉ định cách phản hồi khi chính sách bị vi phạm.

### 7.1. Tách parser error khỏi business validation

```python
import re
from dataclasses import dataclass
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException


MAX_XML_BYTES = 100_000


class XmlClientError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class InvoiceInput:
    code: str
    customer_id: str
    total_cents: int
    memo: str


def parse_invoice_xml(body: bytes) -> InvoiceInput:
    if not isinstance(body, bytes) or len(body) == 0:
        raise XmlClientError("XML_INVALID")
    if len(body) > MAX_XML_BYTES:
        raise XmlClientError("PAYLOAD_TOO_LARGE")

    try:
        root = SafeET.fromstring(
            body,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except DefusedXmlException:
        # DOCTYPE/entity/external policy violation.
        raise XmlClientError("XML_UNSUPPORTED_FEATURE") from None
    except (ParseError, UnicodeError):
        raise XmlClientError("XML_INVALID") from None

    if root.tag != "invoice" or root.attrib:
        raise XmlClientError("XML_SCHEMA_INVALID")

    children = list(root)
    allowed = {"code", "customerId", "totalCents", "memo"}
    names = [child.tag for child in children]

    if (len(children) > 4 or
        len(names) != len(set(names)) or
        any(name not in allowed for name in names) or
        any(len(child) > 0 or child.attrib for child in children)):
        raise XmlClientError("XML_SCHEMA_INVALID")

    values = {child.tag: (child.text or "") for child in children}
    code = values.get("code", "")
    customer_id = values.get("customerId", "")
    amount_text = values.get("totalCents", "")
    memo = values.get("memo", "")

    if not re.fullmatch(r"[A-Z0-9-]{1,40}", code):
        raise XmlClientError("INVALID_BUSINESS_DATA")
    if not re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{12}",
        customer_id,
    ):
        raise XmlClientError("INVALID_BUSINESS_DATA")
    if not re.fullmatch(r"[0-9]{1,12}", amount_text):
        raise XmlClientError("INVALID_BUSINESS_DATA")

    amount = int(amount_text)
    if amount > 1_000_000_000 or len(memo) > 2000:
        raise XmlClientError("INVALID_BUSINESS_DATA")

    return InvoiceInput(
        code=code,
        customer_id=customer_id,
        total_cents=amount,
        memo=memo,
    )
```

**Các giới hạn của ví dụ:**

- Input được kiểm tra độ dài trước parse, nhưng trong ứng dụng web thật phải thêm **body limit ngay ở transport**, vì bytes đã được cấp phát trước khi hàm chạy.
- `forbid_dtd=True` chặn DTD; `forbid_entities` và `forbid_external` chặn thêm các khả năng entity/external resolution. `DefusedXmlException` được ánh xạ thành **public code ổn định**, không lấy text gốc.
- Các `ParseError` hoặc lỗi Unicode được chuyển thành `XML_INVALID`. Nếu dependency `defusedxml` không tồn tại hoặc khởi tạo sai, **không fallback** sang một XML parser khác.
- Parser không thực hiện side effect DB. Chỉ trả `InvoiceInput` sau khi tất cả kiểm tra trong hàm PASS.
- Ví dụ cố ý **không hỗ trợ namespace**; định dạng thực tế có namespace cần xác minh đầy đủ qualified name, không bỏ qua bằng cách chỉ so local name.
- UUID ở ví dụ mới kiểm tra hình dạng; còn phải xác thực **đúng tài nguyên khách hàng và tenant**. XML schema/format hợp lệ không cấp quyền.

### 7.2. Ánh xạ lỗi ra response không phản chiếu exception

```python
def public_xml_problem(err: XmlClientError, request_id: str) -> dict:
    codes = {
        "XML_INVALID": (400, "Tài liệu XML không hợp lệ"),
        "XML_UNSUPPORTED_FEATURE": (
            400, "XML chứa cấu trúc không được hỗ trợ"
        ),
        "XML_SCHEMA_INVALID": (
            422, "XML không đúng cấu trúc yêu cầu"
        ),
        "INVALID_BUSINESS_DATA": (
            422, "Dữ liệu nghiệp vụ không hợp lệ"
        ),
        "PAYLOAD_TOO_LARGE": (
            413, "Dữ liệu gửi vượt giới hạn"
        ),
    }

    status, title = codes.get(
        err.code, (400, "Không thể xử lý XML")
    )
    return {
        "status": status,
        "code": err.code,
        "title": title,
        "requestId": request_id,
    }
```

Đây là model response; framework phải thực sự đặt HTTP status và headers. `request_id` phải do ứng dụng sinh hoặc chuẩn hóa. Không thêm `str(err.__cause__)`, raw `ParseError`, file path, `systemId` hoặc XML fragment vào response.

### 7.3. Đừng catch `Exception` rồi coi là “client sai XML”

Nếu package không được cài, parser/provider báo lỗi cấu hình, resource quota bị vượt hoặc code bug, báo cáo lỗi **hệ thống** khác lỗi input. Một `except Exception: return 400` có thể che việc XML security config không hoạt động.

Nên tách:

- `XmlClientError`: 4xx theo API contract.
- Security configuration không áp dụng được: fail startup/endpoint unavailable và cảnh báo vận hành.
- Lỗi hệ thống không mong muốn: response 5xx tổng quát, cleanup, không tiết lộ nội bộ.

## 8. Java JAXP: cấm DTD trước, rồi mới xử lý `SAXException`

JAXP có các factory cho DOM, SAX, StAX, Transformer và Schema. Một luồng Java chỉ an toàn khi parser/provider **chấp nhận và thực thi** chính sách cấu hình. Bắt lỗi parser nhưng bỏ qua lỗi `setFeature` là cách tạo **downgrade**.

### 8.1. Ví dụ DOM parser deny DTD và external resolution

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class HardenedXmlParser {
    private static final int MAX_BYTES = 100_000;

    public static Document parse(byte[] xml)
            throws ParserConfigurationException,
                   SAXException, IOException {
        if (xml == null || xml.length == 0 ||
            xml.length > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External resolution is forbidden"
            );
        });
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(SAXParseException e)
                    throws SAXException {
                throw e;
            }

            @Override
            public void fatalError(SAXParseException e)
                    throws SAXException {
                throw e;
            }
        });

        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

Những lớp phòng vệ được thể hiện: cấm DOCTYPE; tắt external general/parameter entities và external DTD loading; đặt external access properties thành chuỗi rỗng; tắt XInclude; deny-all resolver. `FEATURE_SECURE_PROCESSING` bổ sung resource restrictions nhưng không thay các cờ cụ thể.

**Các parser provider không bắt buộc hỗ trợ giống nhau mọi URI feature/attribute.** `setFeature` có thể ném `ParserConfigurationException`; `setAttribute` có thể ném `IllegalArgumentException` khi không hỗ trợ. Khi không xác minh được policy bắt buộc, phải **fail closed**, không tiếp tục parse.

### 8.2. Phân biệt cấu hình lỗi và tài liệu lỗi

Đoạn khái niệm về service orchestration:

```java
// Pseudocode: parser configuration nên được kiểm tra tại startup.
try {
    Document doc = secureXmlService.parse(xmlBytes);
    return validateAndProcess(doc);
} catch (XmlInputException e) {
    // Lỗi document, schema hoặc policy: public 4xx code ổn định.
    audit.info("XML_REJECTED", requestId);
    return invalidXmlProblem(requestId);
} catch (XmlParserUnavailableException e) {
    // Feature/security config không áp dụng được: vận hành lỗi.
    securityAlert("XML_PARSER_UNAVAILABLE", requestId);
    return unavailableProblem(requestId);
}
```

`secureXmlService`/hai exception là abstraction giả định của ứng dụng, không phải lớp có sẵn trong JAXP. Adapter phải tạo các exception có nghĩa **theo giai đoạn**: lỗi khởi tạo/configuration provider không gộp với lỗi parse XML từ client.

### 8.3. `ErrorHandler` không thay việc khóa entity

Một `ErrorHandler` có thể báo validation warning/error/fatalError, nhưng **không bảo đảm** entity resolver không được gọi trước đó. Nếu policy là strict schema validation, lỗi không thể chấp nhận phải làm kết quả bị từ chối — không chỉ ghi warning rồi sử dụng DOM như hợp lệ.

Cấu hình `ErrorHandler` cụ thể giúp tránh việc một số parser tự ghi diagnostics vào stderr; tuy nhiên log handler vẫn không nên công bố toàn bộ `SAXParseException.getMessage()` cho user.

### 8.4. SAX/StAX là parser riêng

Một XML được chấp nhận qua DOM parser an toàn có thể bị parse lại bởi SAX/StAX trong worker. Ví dụ StAX:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    false
);
factory.setXMLResolver(
    (publicId, systemId, baseUri, namespace) -> {
        throw new XMLStreamException(
            "External resolution is forbidden"
        );
    }
);
```

Phải xác minh provider chấp nhận cấu hình và **giới hạn số event, độ sâu, text length, thời gian** khi đọc streaming. SAX có tập cờ entity/DTD riêng, không tự hưởng policy từ DOM. Một fallback dùng parser khác khi XML lỗi là đường downgrade cần loại bỏ.

## 9. .NET: `XmlReader`, `XmlException` và cleanup

Với XML nghiệp vụ không dùng DTD, một mẫu .NET phù hợp là tạo `XmlReaderSettings` an toàn, đưa reader này vào `XDocument.Load` và chỉ map `XmlException` thành lỗi client chung.

```csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public sealed class XmlClientException : Exception
{
    public XmlClientException() : base("XML_INVALID") { }
}

public static class SecureInvoiceXml
{
    private const int MaxBodyBytes = 100_000;

    public static XDocument Parse(byte[] xmlBytes)
    {
        if (xmlBytes == null ||
            xmlBytes.Length == 0 ||
            xmlBytes.Length > MaxBodyBytes)
        {
            throw new XmlClientException();
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 100_000,
            MaxCharactersFromEntities = 1024,
            ValidationType = ValidationType.None
        };

        try
        {
            using var stream = new MemoryStream(
                xmlBytes, writable: false
            );
            using var reader = XmlReader.Create(stream, settings);
            return XDocument.Load(reader, LoadOptions.None);
        }
        catch (XmlException)
        {
            // Không công khai XmlException.Message/SourceUri.
            throw new XmlClientException();
        }
    }
}
```

- `DtdProcessing.Prohibit` cấm DTD; `XmlResolver = null` tránh cấp resolver tải resource.
- `MaxCharactersInDocument` và `MaxCharactersFromEntities` hạn chế tài nguyên ở lớp parser; phải có body-byte cap ở HTTP layer.
- `using` đóng stream/reader khi parse lỗi.
- `XDocument.Load(reader)` dùng chính reader đã cấu hình; overload khác không được mặc nhiên coi tương đương.
- `XmlException` có thể chứa line/position/URI/fragment trong message, không nên phản chiếu.
- Lỗi hủy request, I/O hoặc timeout cần phân loại khác malformed XML, theo tầng.

**Điểm cần kiểm tra:** overload, behavior và defaults của XML APIs khác nhau theo .NET/runtime version. Những thành phần xử lý thứ cấp như XSD/XSLT cũng cần chính sách resource riêng.


## 10. Node.js: chuẩn hóa error contract ở adapter XML parser

Node.js có nhiều package parse XML với defaults, feature flags và exception khác nhau; **không có một option chống XXE phổ quát cho mọi npm library**. Khi chọn package, cần xác minh thư viện/version có thể từ chối DTD, external entities và resource loading theo yêu cầu. Nếu không chứng minh được, nên đổi thư viện hoặc cô lập luồng xử lý.

Một adapter phù hợp cần phân biệt rõ:

- XML bytes và kiểu media được phép.
- Cấu hình bảo mật đã khởi tạo và được kiểm thử.
- Kết quả parse dạng dữ liệu có schema, không chứa parser internal objects.
- Lỗi input có mã ổn định.
- Lỗi cấu hình/provider là lỗi hệ thống và phải fail closed.

### 10.1. TypeScript: tách lỗi client khỏi lỗi vận hành

```ts
type XmlInputCode =
  | "XML_INVALID"
  | "XML_UNSUPPORTED_FEATURE"
  | "XML_SCHEMA_INVALID"
  | "PAYLOAD_TOO_LARGE";

class XmlInputError extends Error {
  constructor(readonly code: XmlInputCode) {
    super(code);
    this.name = "XmlInputError";
  }
}

class XmlParserUnavailableError extends Error {
  constructor() {
    super("XML_PARSER_UNAVAILABLE");
    this.name = "XmlParserUnavailableError";
  }
}

function mapXmlError(error: unknown, requestId: string) {
  if (error instanceof XmlInputError) {
    const status = error.code === "PAYLOAD_TOO_LARGE"
      ? 413
      : error.code === "XML_SCHEMA_INVALID" ? 422 : 400;

    return {
      status,
      body: {
        status,
        code: error.code,
        title: "Không thể xử lý tài liệu XML",
        requestId
      }
    };
  }

  // Cấu hình/parser/internal error: không trả raw error.
  reportOperationalFailure({
    event: "xml_import_failed",
    requestId,
    category: "SERVICE_UNAVAILABLE",
  });

  return {
    status: 503,
    body: {
      status: 503,
      code: "SERVICE_UNAVAILABLE",
      title: "Dịch vụ tạm thời không sẵn sàng",
      requestId
    }
  };
}
```

`reportOperationalFailure` là hàm minh họa cần được triển khai với data minimization, quyền xem log và chính sách alert. `mapXmlError` **không chứng minh parser an toàn**: adapter ở tầng dưới bắt buộc dùng library được kiểm tra và parser policy đúng.

### 10.2. Middleware không được phản chiếu raw `Error`

```js
// KHÔNG NÊN: parser exception có thể chứa đường dẫn/URI/XML.
res.status(400).json({
  error: error.message,
  stack: error.stack,
  originalBody: req.body
});
```

Ngoài controller, phải review **global error handler** của framework. Nếu controller đã map lỗi an toàn nhưng middleware tiếp theo tự serialize stack trace thì hợp đồng bảo mật vẫn bị phá vỡ.

### 10.3. Cần kiểm tra đường parse lồng nhau

Một backend có thể dùng parser A để validate XML rồi gửi **raw XML body** sang thư viện B tạo PDF, render SVG, đọc SOAP hoặc xử lý XML Schema. Nếu B có parser mặc định khác, lỗi XXE có thể xuất hiện **ở B**. Nên truyền DTO/plain values đã xác thực khi có thể; nếu phải truyền XML, **mỗi processor** phải có policy và test riêng.

## 11. Lỗi từ XInclude, XSLT, XSD và chữ ký XML

Dừng external entity resolution tại XML parser là một lớp cần thiết, nhưng không tự khóa mọi khả năng **tải tài nguyên** trong hệ sinh thái XML.

### 11.1. XInclude

Khi ứng dụng chủ động bật XInclude, `xi:include` có thể được bộ xử lý giải thành file/URI. Nếu quá trình include thất bại, **không nên** khắc phục bằng cách mở quyền đọc filesystem hoặc network theo `href` trong tài liệu người gửi. Cần cấm XInclude nếu không cần, hoặc dùng resolver có allowlist và quota riêng.

### 11.2. XSLT

Một stylesheet XSLT có thể tham chiếu `xsl:include`, `xsl:import` hoặc tài nguyên ngoài, tùy engine. Nếu một transformer báo lỗi “không tìm thấy stylesheet”, **không được fallback** sang cơ chế tự tải mọi URI từ tài liệu hoặc stylesheet do người dùng chỉ định.

Với JAXP, policy external access cho transformer có thể được đặt qua `XMLConstants.ACCESS_EXTERNAL_DTD` và `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` khi provider hỗ trợ, nhưng phải kiểm tra implementation. Chỉ dùng stylesheet do ứng dụng sở hữu hoặc được review có chủ đích.

### 11.3. XML Schema/XSD

Validator có thể tìm cách resolve `schemaLocation`, schema include/import hoặc external DTD. Không lấy URI do client gửi làm “đường sửa schema lỗi”. Server phải chọn XSD đáng tin, hạn chế `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` và cung cấp resolver theo allowlist nếu có ngoại lệ.

### 11.4. XML Digital Signature/SAML

Lỗi signature validation, reference resolution hoặc canonicalization có cơ chế riêng. Một XML có chữ ký không tự an toàn với XXE, và lỗi xác minh chữ ký không được xử lý bằng cách **bỏ kiểm tra chữ ký**.

Phải phân biệt:

- Parser security: dữ liệu không làm parser tải file/URI ngoài.
- Signature validation: chỉ chấp nhận nội dung và reference được ký theo hợp đồng.
- Schema validation: cấu trúc/namespace/field đúng định dạng.
- Authorization: người gửi thực sự có quyền dùng thông tin đã xác minh.

Khi một bước thất bại, xử lý đúng lỗi của **bước đó**, không tự hạ thấp chính sách của bước khác.

## 12. XML lỗi giữa chừng: transaction, idempotency và cleanup

Một import XML có thể chứa nhiều record. Đối với endpoint yêu cầu **atomic import**, không nên viết database từng record trong lúc parser còn đang đọc body vì lỗi ở record cuối có thể đến **sau khi các record đầu đã được commit**.

### 12.1. Anti-pattern

```python
# KHÔNG NÊN với import yêu cầu atomic:
for element in xml_stream:
    database.insert(convert(element))
    # Nếu element cuối lỗi, các insert trước có thể đã commit.
```

Hệ quả: client nhận 400 rồi retry, hệ thống có thể tạo dữ liệu trùng hoặc phát event hai lần dù request đã được báo “thất bại”.

### 12.2. Thiết kế atomic

```mermaid
flowchart TD
    A["XML body"] --> B["Parse an toàn với quota"]
    B --> C["Validate toàn bộ structure/fields"]
    C --> D["Authorization mọi object"]
    D --> E["Bắt đầu DB transaction"]
    E --> F["Ghi DTO đã validate"]
    F --> G["Commit"]
    G --> H["Outbox/event job idempotent"]
    B --> X["Lỗi: từ chối/cleanup"]
    C --> X
    D --> X
    E --> Y["Lỗi: rollback transaction"]
    F --> Y
```

Nếu nghiệp vụ cho phép **partial import**, phải định nghĩa response per-record, audit, idempotency key, trạng thái retry và quyền của từng object. Đó là quyết định nghiệp vụ riêng, không phải fallback tự phát khi parser gặp lỗi.

### 12.3. Side effects không tự rollback cùng database

Một XML import có thể gửi email, gọi HTTP service hoặc tạo PDF. Nếu đã thực hiện những side effects này trước khi parse/validate hoàn tất, việc rollback DB không thu hồi chúng.

Thích hợp hơn: ghi dữ liệu đã validate bằng transaction, tạo **outbox event** trong cùng transaction khi cần, sau commit mới xử lý side effects qua job với idempotency.

### 12.4. Streaming XML và timeouts

Streaming SAX/StAX có thể giảm yêu cầu giữ toàn bộ DOM trong RAM, nhưng phải giới hạn:

- Tổng số byte và số event.
- Độ sâu element, text length, attribute count.
- Thời gian parse, số job chạy song song và bộ nhớ.
- DTD/entity resolution ngay từ parser.
- Cơ chế hủy reader/stream khi client disconnect hoặc job timeout.

**Timeout không đủ cho mọi resource exhaustion.** Một input nhỏ có thể kích hoạt entity expansion nếu parser cho phép DTD; do đó parser policy là phòng vệ chính, timeout/quota là lớp bổ sung.

## 13. XML error handling và downstream injection

Dữ liệu được parser trả về vẫn là **dữ liệu chưa tin cậy** đối với các ngữ cảnh tiếp theo. XXE là một ranh giới; SQL, XPath, HTML, shell và template là những ranh giới khác.

| Điểm dùng kết quả XML | Rủi ro nếu xử lý sai | Biện pháp |
|---|---|---|
| SQL query text | Field từ XML bị nối thành SQL | Bind parameter/prepared statement. |
| XPath/XQuery | Giá trị từ XML tạo expression source | Bind variable, giữ XPath structure cố định. |
| HTML/email | Memo/description được đưa vào HTML raw | Output encoding đúng context; sanitizer nếu rich HTML. |
| Shell | XML field tạo command string | Executable cố định + argv tách biệt, option allowlist. |
| Template | XML text được compile như template source | Bind named values vào template đáng tin. |
| File path/URL | XML quyết định tài nguyên đọc/ghi | Server-managed IDs, allowlist và quyền. |
| AI/tool pipeline | Nội dung XML bị hiểu là chỉ thị | Tách instruction/data, kiểm soát tool/action độc lập. |
| Logs/observability | XML/exception có markup, newline hoặc secret | Structured logs, redaction, viewer output encoding. |

### 13.1. XML đã parse thành công vẫn có thể sai quyền

```xml
<invoice>
  <customerId>5b0e6abe-f2ec-4ac7-93a0-cee2ea12ec5a</customerId>
  <memo>Giao giờ hành chính</memo>
</invoice>
```

`customerId` dù đúng UUID vẫn có thể thuộc tenant khác. Parser và schema không cấp quyền đọc/ghi object. Endpoint phải kiểm tra **authentication, tenant và object-level authorization** trước khi thực hiện side effect.

### 13.2. Không dùng lỗi parser làm kênh lộ thông tin

Một attacker có thể thử nhiều XML và quan sát lỗi khác nhau. Response càng mô tả chi tiết đường dẫn file, URI resolver, rule nội bộ hoặc cấu trúc XML nhạy cảm thì càng tạo điều kiện thăm dò.

Không nhất thiết trả cùng một mã cho **mọi lỗi**. Nên có taxonomy hữu ích cho client, nhưng chi tiết nhạy cảm phải giữ trong kênh vận hành có phân quyền.

### 13.3. Không xây chức năng sửa lỗi bằng cách “thử parser khác cho đến khi thành công”

Các hành động như:

- Parse thất bại vì DTD → bật external entities.
- XSD không tải được → mở mọi network URL.
- XML signature không hợp lệ → bỏ bước verify.
- SAX lỗi → thử DOM parser với defaults.
- Sanitized XML không parse được → dùng raw XML ban đầu.

…đều có thể biến **error recovery** thành một đường **bypass chính sách bảo mật**. Ngoại lệ tương thích phải được xác định trước bằng parser cấu hình riêng, quyền riêng và test cụ thể.


## 14. Case study: API nhập hóa đơn XML gặp DOCTYPE

Giả sử một API nhận hóa đơn của đối tác:

```http
POST /api/invoices/import
Content-Type: application/xml
Authorization: Bearer <access-token>
```

Tài liệu hợp lệ:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>Giao giờ hành chính</memo>
</invoice>
```

Một input khác khai báo entity:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE invoice [
  <!ENTITY memo SYSTEM "file:///tmp/xml-demo-fixture.txt">
]>
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>&memo;</memo>
</invoice>
```

`/tmp/xml-demo-fixture.txt` là đường dẫn **fixture kiểm thử giả**, không phải file hệ thống nhạy cảm. Endpoint **không cần DTD**, vì vậy parser phải từ chối tài liệu.

### 14.1. Luồng sai: trả 400 nhưng đã gây side effect

```text
Request -> parser mặc định cho DTD
        -> có thể thử resolve entity ngoài
        -> ném lỗi sau khi truy cập tài nguyên
        -> controller trả raw exception message
        -> log raw XML + stack trace
        -> DB đã được cập nhật một phần
```

Vấn đề: HTTP 400 không chứng minh file/network chưa bị truy cập, thông tin chưa rò qua log hoặc trạng thái nghiệp vụ chưa đổi.

### 14.2. Luồng đúng: từ chối sớm, fail closed

```text
Authentication + input byte limit
    -> parser deny DOCTYPE/external resources
    -> reject trước khi làm việc với entity ngoài
    -> XML_UNSUPPORTED_FEATURE
    -> không chạy schema/business/DB writes
    -> public response ổn định + requestId
    -> log metadata tối thiểu, không ghi XML/raw exception
```

Response minh họa:

```json
{
  "status": 400,
  "code": "XML_UNSUPPORTED_FEATURE",
  "title": "XML chứa cấu trúc không được hỗ trợ",
  "requestId": "req-demo-002"
}
```

Audit event có thể ghi:

```json
{
  "event": "xml_import_rejected",
  "requestId": "req-demo-002",
  "phase": "xml_parse",
  "errorCode": "XML_UNSUPPORTED_FEATURE",
  "parserPolicy": "deny-dtd-v2"
}
```

Nếu muốn thêm `externalIoAttempts: 0` hoặc `dbWrites: 0`, chỉ được ghi như metric/bằng chứng khi hệ thống **có instrumentation thật**. Không tự gán zero trong log rồi coi đó là một kiểm chứng.

### 14.3. Những trường hợp cần chính sách riêng

- **XML well-formed nhưng sai XSD:** public schema error, không lộ XSD/URI nội bộ.
- **Customer ID chéo tenant:** từ chối theo object-level authorization dù XML hợp lệ.
- **Security flag không hỗ trợ ở parser provider:** service unavailable và alert; tuyệt đối không retry parser không an toàn.
- **DB unavailable sau khi parse PASS:** rollback, response 5xx tổng quát, không leak connection string.
- **Client disconnect/timeout khi streaming:** hủy đọc, dọn reader/stream và không commit trái hợp đồng.
- **Đối tác legacy thực sự cần DTD:** endpoint/parser riêng với resolver cục bộ allowlist và quota, không mở quyền chung.

## 15. Ma trận kiểm thử XML error handling

Một bài test không chỉ xem response code: phải đo cả **I/O, log, transaction, exception fallback**.

| Ca thử | Public response kỳ vọng | Kiểm tra nội bộ cần có |
|---|---|---|
| XML hợp lệ | Thành công theo contract | Ghi đúng một transaction, dữ liệu đúng quyền. |
| Body rỗng | `XML_INVALID`/400 | Không side effects. |
| Body quá byte limit | `PAYLOAD_TOO_LARGE`/413 | Transport từ chối không buffer vô hạn. |
| Media type lạ | `UNSUPPORTED_MEDIA_TYPE`/415 | Không parse thử mọi định dạng. |
| Malformed tags | `XML_INVALID`/400 | Không lộ XML snippet/stack trace. |
| Encoding lỗi | `XML_INVALID`/400 | Không fallback parser yếu. |
| Root/namespace sai | `XML_SCHEMA_INVALID`/422 | Không map field tùy ý. |
| Field thiếu/sai kiểu | Schema/business error | Không ghi DB. |
| DOCTYPE nội bộ | `XML_UNSUPPORTED_FEATURE`/400 | Parser từ chối DTD. |
| Internal entity lồng | `XML_UNSUPPORTED_FEATURE`/400 | Không expansion gây quá tải. |
| External file entity | `XML_UNSUPPORTED_FEATURE`/400 | **Không đọc file fixture**. |
| External HTTP entity | `XML_UNSUPPORTED_FEATURE`/400 | **Không gửi request mạng**. |
| External parameter entity | `XML_UNSUPPORTED_FEATURE`/400 | Không resolve parameter entity/DTD. |
| External DTD subset | `XML_UNSUPPORTED_FEATURE`/400 | Không tải URI DTD. |
| Parser feature unsupported | 5xx/service unavailable | **Fail closed** và alert, không fallback. |
| XSD schemaLocation ngoài | Lỗi validation phù hợp | Không tự tải URI do XML đưa. |
| XSLT/XInclude bên ngoài | Lỗi processor phù hợp | Không tải stylesheet/file ngoài allowlist. |
| XML chữ ký sai | Validation/signature error | Không bỏ qua kiểm tra chữ ký. |
| Độ sâu/node quá lớn | Lỗi limit/422/413 theo hợp đồng | CPU/RAM/quota có hiệu lực. |
| Disconnect/timeout | Request/job bị hủy | Reader đóng, rollback, không job treo. |
| Lỗi DB sau parse | Lỗi 5xx không lộ nội bộ | Rollback, không duplicate event. |
| XML từ DB/queue | Theo cùng policy | Worker không reparse bằng parser khác. |
| SVG/Office XML | Error theo workflow | Parser thứ cấp cũng cấm tài nguyên ngoài. |
| Customer ID khác tenant | 403/404 theo policy | Không leak sự tồn tại/dữ liệu ngoài quyền. |
| Parser exception chứa file path | Public error chung | Không raw path/URI trong response. |
| XML có newline/markup trong log | Log có cấu trúc | Không log forging hoặc stored XSS. |
| Malformed XML được retry | 4xx | Queue không retry vô hạn. |

### 15.1. Unit test bằng `pytest`

Các fixture sau dùng hàm `parse_invoice_xml` ở mục 7:

```python
import pytest

VALID_XML = b"""
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>ok</memo>
</invoice>
"""

INTERNAL_ENTITY_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY greeting "hello">
]>
<invoice><code>INV-1001</code><memo>&greeting;</memo></invoice>
"""

EXTERNAL_FILE_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY memo SYSTEM "file:///tmp/xml-demo-fixture.txt">
]>
<invoice><code>INV-1001</code><memo>&memo;</memo></invoice>
"""

EXTERNAL_DTD_XML = b"""
<!DOCTYPE invoice SYSTEM "https://example.invalid/demo.dtd">
<invoice/>
"""

def test_valid_xml():
    data = parse_invoice_xml(VALID_XML)
    assert data.code == "INV-1001"
    assert data.total_cents == 150000

@pytest.mark.parametrize(
    "payload",
    [INTERNAL_ENTITY_XML, EXTERNAL_FILE_XML, EXTERNAL_DTD_XML],
)
def test_doctype_is_rejected(payload):
    with pytest.raises(XmlClientError) as err:
        parse_invoice_xml(payload)
    assert err.value.code == "XML_UNSUPPORTED_FEATURE"

def test_malformed_xml_is_rejected():
    with pytest.raises(XmlClientError) as err:
        parse_invoice_xml(b"<invoice><code>x</invoice>")
    assert err.value.code == "XML_INVALID"

def test_body_size_limit():
    with pytest.raises(XmlClientError) as err:
        parse_invoice_xml(b"X" * (MAX_XML_BYTES + 1))
    assert err.value.code == "PAYLOAD_TOO_LARGE"
```

Đây là **fixture nhỏ trong môi trường được cấp phép**; không dùng file nhạy cảm hoặc endpoint mạng thật. Unit test chứng minh behavior của một hàm, không chứng minh mọi parser/layer của hệ thống đều an toàn.

### 15.2. Kiểm tra public response schema

```python
def test_public_problem_does_not_leak_debug_data():
    err = XmlClientError("XML_INVALID")
    response = public_xml_problem(err, "req-demo-003")

    assert response["status"] == 400
    assert response["code"] == "XML_INVALID"

    # Đây chỉ là smoke test bổ sung; schema allowlist mới là
    # hàng rào chính để không xuất raw exception.
    public_text = str(response)
    assert "Traceback" not in public_text
    assert "file://" not in public_text
    assert "/srv/" not in public_text
```

Những assertion với vài chuỗi **không đủ làm chứng minh không rò dữ liệu**. Nên kiểm tra **danh sách field được phép** trong response và chạy integration test qua global error middleware.

### 15.3. Integration test zero unauthorized I/O

1. Dùng file fixture giả, network sandbox hoặc resolver giả có counter.
2. Gửi request qua **HTTP endpoint thật** và cả worker/processor thứ cấp.
3. Xác minh parser từ chối DTD **trước khi cố resolve tài nguyên**. Resolver không được gọi cũng là kết quả tốt.
4. Kiểm tra **không có file read không cho phép**, không có outbound HTTP/DNS ngoài dự kiến.
5. Kiểm tra response và log không chứa XML body, URI, file content hoặc stack trace.
6. Kiểm tra không có DB write/outbox event/file artifact cho request bị từ chối.
7. Thử provider không hỗ trợ security flag, xác minh unavailable/fail startup.
8. Với streaming, test timeout, disconnect, quá node/depth và rollback.

**Zero network requests không đủ nếu vẫn có thể đọc `file:`.** Đo cả filesystem behavior hoặc cấu hình deny external resources có test tương ứng.

### 15.4. Resource-exhaustion tests có giới hạn

Không chạy payload nặng trên hệ thống dùng chung. Sử dụng file rất nhỏ và quota test thấp để chứng minh:

- Cấm DTD/entity expansion từ đầu.
- Body limit áp dụng tại transport, không chỉ sau khi đã buffer.
- Giới hạn parser node/depth/attribute/text/time.
- Concurrency cap, cleanup/rollback và không retry vô hạn.
- Error response an toàn khi một job bị timeout/exception.

## 16. Telemetry và vận hành khi lỗi XML tăng

Một tỷ lệ lỗi XML tăng có thể đến từ thay đổi định dạng của đối tác hoặc hoạt động thăm dò XXE. Cần theo dõi đủ để điều tra nhưng không biến telemetry thành kênh lộ XML.

| Metric | Ý nghĩa |
|---|---|
| `xml_requests_total` | Tổng request XML theo endpoint. |
| `xml_rejected_total{code}` | Số request bị từ chối theo mã lỗi ổn định. |
| `xml_parser_config_failure_total` | Security feature/provider lỗi — cảnh báo ưu tiên cao. |
| `xml_parse_duration_ms` | Độ trễ parser, phát hiện khác thường. |
| `xml_input_bytes` | Kích thước input. |
| `xml_job_timeout_total` | Job vượt quota/time. |
| `xml_external_resolver_calls_total` | Số lần resolver được hỏi, nếu có instrumentation. |
| `xml_import_rollback_total` | Transaction bị rollback khi import lỗi. |

Không dùng raw XML, URI tùy ý, exception text hoặc input của client làm **metric labels**, dễ tạo high-cardinality và PII leak. Định nghĩa `code`/`phase` là enum ổn định.

### 16.1. Xử lý các nhóm cảnh báo

- **Malformed XML nhiều:** kiểm tra format/encoding đối tác, không tự bật DTD để “chấp nhận thêm”.
- **DOCTYPE/entity nhiều:** điều tra nguồn gửi, cân nhắc rate limit và thông báo hợp đồng; không log raw payload.
- **Security config failure:** fail closed, review runtime/provider update, alert ngay.
- **CPU/memory/time tăng:** xem depth/size/streaming quotas, concurrency và parser algorithm.
- **External I/O ngoài dự kiến:** áp dụng quy trình điều tra sự cố, hạn chế đường xử lý liên quan và đánh giá impact.

Việc thêm một độ trễ cố định vào lỗi parser không phải biện pháp ngăn **blind XXE**. Phòng vệ đúng là **không cho parser truy cập resource chưa được duyệt**.


## 17. Những hiểu lầm khiến error handling trở thành lỗ hổng

### “Catch tất cả exception là đủ chống XXE”

Không đúng. Parser có thể resolve external entity thành công mà **không ném lỗi**; `try/catch` không thay việc cấm DTD/external resources.

### “Trả HTTP 400 nghĩa là không có side effect”

Không đúng. Parser/validator có thể đã đọc file hoặc gửi request mạng; service cũng có thể đã ghi DB trước khi phát hiện một element lỗi.

### “SAX ErrorHandler tự ngăn entity resolution”

Không đúng. ErrorHandler xử lý diagnostics, còn **entity resolver và parser features** kiểm soát tài nguyên được tải. Entity resolution có thể xảy ra trước khi error handler được gọi.

### “Bỏ security flag không hỗ trợ sẽ giúp availability”

Nếu một flag bắt buộc không áp dụng được, parse với defaults yếu là **security downgrade**. Phải fail closed, thay provider hoặc sửa cấu hình, rồi kiểm thử trên runtime thực.

### “Không log XML body là đủ an toàn”

Chưa đủ. `exception.message`, `systemId`, URI, file path, stack trace, metric label hoặc dashboard log có thể tiếp tục làm lộ dữ liệu.

### “DTD, XSD là chuẩn nên có thể bật mặc định”

Tính chuẩn của XML feature không có nghĩa API nghiệp vụ cần cho client quyền chỉ định file/URI. Hãy cấm phần không cần; với ngoại lệ legacy phải có resolver allowlist/quota riêng.

### “XML từ queue hoặc database là trusted”

Nguồn gốc có thể vẫn là user/partner input. Worker phải harden **parser của chính nó**, không tin vì XML đã được lưu.

### “XML đã parse an toàn một lần nên không cần kiểm tra lại”

Một parser downstream trong XSLT, XInclude, SVG, Office, XML signature hoặc PDF pipeline có thể có defaults khác. Mỗi processor/resource resolver là một ranh giới riêng.

### “Có line/column nên nên công bố toàn bộ exception cho caller”

Vị trí có thể hữu ích nhưng không cần raw XML excerpt, URI, path nội bộ hoặc stack trace. Dùng response schema allowlist với thông điệp an toàn.

### “Malformed XML nên retry đến khi thành công”

Lỗi cú pháp, DTD bị cấm hoặc schema sai thường **không thể tự sửa bằng retry**. Với queue, phân biệt non-retryable 4xx với lỗi dependency tạm thời; khi retry, dùng backoff và idempotency.

## 18. Checklist code review và vận hành

- [ ] Đã kiểm kê mọi XML parser/processor ở endpoint, worker, SOAP/RSS/SVG/Office, XSLT/XInclude/XSD và thư viện thứ cấp.
- [ ] Parser/provider/version thực tế được kiểm thử, không dựa vào defaults chưa xác minh.
- [ ] XML không cần DTD được **từ chối DOCTYPE**, external entities và external resource loading.
- [ ] Cấu hình bắt buộc không được hỗ trợ thì **fail closed**; không catch/ignore hoặc retry parser yếu.
- [ ] Có body-byte limit ở transport, node/depth/text/time/CPU/RAM/concurrency quota phù hợp.
- [ ] Mã lỗi phân biệt malformed, security policy, schema, business, authorization và infrastructure.
- [ ] Response chỉ chứa field public allowlist, status/code/requestId ổn định; không chứa raw XML, exception, file path, URI hoặc stack trace.
- [ ] Global error middleware cũng tuân thủ response contract, không trả debug data khi controller bỏ sót exception.
- [ ] Log có cấu trúc, không đưa raw XML/user-provided URI/exception vào log/metrics/dashboard không kiểm soát.
- [ ] Có instrumentation/test xác minh **không có unauthorized file/network access**; không chỉ nhìn HTTP status.
- [ ] XSD/stylesheet được server chọn; không tự tải URL do XML gửi khi validation bị lỗi.
- [ ] Resolver cho legacy DTD có allowlist, không fallback unrestricted.
- [ ] Parser downstream không parse lại raw XML với cấu hình không rõ.
- [ ] Schema validation kiểm tra namespace, element/attribute, cardinality, format và giá trị miền.
- [ ] Object-level authorization/tenant/permission độc lập với XML validity.
- [ ] Atomic import không commit giữa lúc parse; có rollback/outbox/idempotency phù hợp.
- [ ] Reader/stream/job cleanup khi lỗi, client disconnect hoặc timeout.
- [ ] XML values đi vào XPath/SQL/HTML/shell/template/AI được bảo vệ theo **sink mới**.
- [ ] Unit tests bao phủ malformed, DTD, entity, external DTD, schema, body limit, lỗi public và cấu hình.
- [ ] Integration tests chạy trên provider/runtime thật và processor thứ cấp, có quan sát I/O/side effects.
- [ ] Telemetry alert cho parser configuration failure, violation tăng đột biến và external I/O ngoài dự kiến.
- [ ] Parser/framework version, security defaults và retry behavior được review trước khi triển khai.

## 19. Bài tập tự đánh giá

### Bài A — Fallback sang parser khác

```python
try:
    return secure_parse(xml_bytes)
except Exception:
    return legacy_parse(xml_bytes)
```

**Hỏi:** Vì sao đây là lỗi bảo mật?

**Đáp án:** Một XML bị từ chối do DTD/entity/quota có thể được gửi sang parser yếu hơn. Đây là **downgrade**. Cần phân loại lỗi, fail closed; nếu phải hỗ trợ định dạng legacy, hãy dùng luồng riêng được review với resolver allowlist và quota.

### Bài B — Công khai `SAXParseException`

```java
catch (SAXParseException e) {
    return response400(e.getMessage());
}
```

**Hỏi:** Có thể lộ gì?

**Đáp án:** Parser message có thể chứa XML fragment, URI, `systemId`/đường dẫn file hoặc thông tin runtime. Nên trả code ổn định như `XML_INVALID` và request ID; metadata chẩn đoán nội bộ phải có phân quyền/giảm dữ liệu.

### Bài C — XSD lỗi nên tải URL từ client

XML có `xsi:schemaLocation` chứa URI do client chọn. Validator báo schema lỗi, developer muốn tự tải URI đó để thử lại.

**Đáp án:** Đây là external resource access/SSRF qua error recovery. Chỉ dùng schema do server quản lý, cấu hình external access restrictions và resolver allowlist.

### Bài D — 99 bản ghi đã ghi, bản ghi cuối lỗi

Một batch XML 100 record, service commit 99 record đầu rồi record cuối lỗi schema và trả 400.

**Đáp án:** Trạng thái và response không nhất quán, retry có thể gây duplicate. Với atomic contract, validate toàn bộ rồi transaction commit; với partial import, phải khai báo per-record status và idempotency ngay từ đầu.

### Bài E — Không trả nội dung file nên chắc chắn không có XXE?

Parser có external DTD enabled nhưng API trả một lỗi chung, không chứa file content.

**Đáp án:** Chưa đủ. Có thể có **blind XXE/SSRF** qua file/network access đã xảy ra. Phải khóa external resolution và kiểm chứng zero unauthorized I/O.

### Bài F — SDK thứ cấp báo không tìm được DTD

Một SDK xử lý XML trong bước tạo báo cáo trả lỗi “không resolve được external DTD”. Developer đề xuất catch lỗi rồi cho SDK chạy với network access rộng hơn.

**Đáp án:** Phải xác minh SDK/parser và nhu cầu DTD, sau đó cấu hình deny-all hoặc allowlist DTD tin cậy. Không mở network toàn phần hoặc bỏ security validation chỉ để report được tạo.

## Ghi nhớ

**XML error handling an toàn không chỉ là `try/catch` quanh XML parser.** Trước parse phải có body limit và parser/processor **từ chối DTD, external entities và truy cập tài nguyên ngoài** nếu nghiệp vụ không cần. Khi một security feature bắt buộc lỗi, **fail closed**, không retry bằng parser yếu.

Khi lỗi phát sinh, tách **syntax/policy/schema/business/authorization** khỏi **infrastructure failure**. Response chỉ trả thông tin ổn định, không tiết lộ XML, URI, file path hoặc stack trace. Log metadata tối thiểu, giữ request ID và audit đúng quyền. Lỗi không được để **external I/O**, database writes hoặc side effects ngoài ý định.

Cuối cùng, XML đã parse vẫn là dữ liệu chưa tin cậy tại SQL, XPath, HTML, shell, template hoặc AI tool. **Một XML không hợp lệ hoặc bị chính sách từ chối không được làm suy yếu parser policy, lộ dữ liệu nội bộ hay tạo trạng thái nghiệp vụ nửa vời.**







