# XML External Entity (XXE): khi parser XML truy cập tài nguyên ngoài ý muốn

> **Chương:** XML và XXE  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Phạm vi:** Tìm hiểu XML External Entity (XXE) trong hệ thống nhận XML không tin cậy, bao gồm cơ chế DTD/entity resolution, các hậu quả như đọc file, SSRF và tiêu thụ tài nguyên, cấu hình parser phòng vệ theo từng nền tảng, giới hạn đầu vào, kiểm thử và ranh giới tin cậy ở các bước xử lý tiếp theo.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **XML External Entity** là gì, phân biệt entity khai báo trong DTD với dữ liệu văn bản trong XML element/attribute.
2. Phân biệt **external general entity**, **external parameter entity**, **internal entity**, DTD và các cơ chế tham chiếu tài nguyên như XInclude, XSLT hoặc XML Schema.
3. Nhận diện những hậu quả có thể xảy ra khi parser tự tải tài nguyên ngoài: **đọc file**, **server-side request forgery (SSRF)**, lộ dữ liệu, phá vỡ tính toàn vẹn và **denial of service**.
4. Thiết kế chính sách **không cho XML chưa tin cậy định nghĩa/tải DTD hoặc resolve external entities**, áp dụng trực tiếp tại XML parser.
5. Cấu hình an toàn trong **Python (defusedxml)**, **Java (JAXP DOM/SAX/StAX)** và **.NET (XmlReader)**, nhận biết các giới hạn của từng API.
6. Xây luồng xử lý XML có kiểm tra loại dữ liệu, giới hạn byte/độ sâu, schema nghiệp vụ, xác thực và phân quyền.
7. Viết test chứng minh parser **không đọc file hoặc phát sinh network request** khi XML chứa external entity, không chỉ kiểm tra response status.
8. Biết xử lý trường hợp hệ thống bắt buộc hỗ trợ DTD, XInclude hoặc XSLT mà không cấp quyền truy cập tài nguyên tùy ý.

## 1. XXE là gì?

**XML External Entity (XXE)** là tên gọi nhóm lỗ hổng xảy ra khi ứng dụng xử lý XML không tin cậy bằng một parser hoặc bộ xử lý XML **cho phép khai báo và resolve external entities**, khiến nội dung XML điều khiển việc truy cập các tài nguyên mà ứng dụng không dự kiến cho người gửi truy cập.

Khác với một giá trị văn bản thông thường, external entity có thể mang một **định danh tài nguyên** (ví dụ URI). Khi parser thực hiện entity expansion/resolution theo cấu hình của nó, parser có thể đọc dữ liệu từ file hoặc một nguồn khác, và trong một số tình huống yêu cầu mạng có thể xuất phát từ **máy chủ**.

Điều kiện cơ bản:

- Có một **đầu vào XML** hoặc thành phần chứa XML mà attacker có thể ảnh hưởng.
- Parser/bộ xử lý được dùng trong luồng đó **cho phép khai báo hoặc truy xuất entity/resource ngoài**.
- Tiến trình xử lý có khả năng truy cập file, mạng hoặc dữ liệu mà người gửi không được trực tiếp đọc.
- Kết quả được đưa ra response, log, hệ thống khác, hoặc chính thao tác truy xuất tài nguyên đã tạo side effect.

Không phải cứ gặp `<!DOCTYPE ...>` là chắc chắn có XXE; cũng không phải mọi parser đều resolve external entities. **Lỗi phụ thuộc cấu hình, thư viện, phiên bản và đường đi thực tế của dữ liệu.**

### Một ví dụ với đầu vào hợp lệ

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <memo>Giao vào giờ hành chính</memo>
</invoice>
```

Dữ liệu `memo` là text. Backend thường chỉ cần đọc các element cố định, validate schema nghiệp vụ và xử lý yêu cầu.

Nếu người gửi có thể thêm phần **DTD và entity declaration**, luồng xử lý không còn chỉ là đọc dữ liệu có cấu trúc. Nó có thể mang chỉ thị cho parser về cách thay thế một entity reference bằng nội dung khác.

## 2. DTD và entity hoạt động thế nào?

**Document Type Definition (DTD)** là cơ chế XML cho phép khai báo cấu trúc tài liệu và các **entity**. Entity là một tên có thể được tham chiếu trong tài liệu; parser có thể thay thế một tham chiếu bằng nội dung đã được khai báo.

### 2.1. Internal entity

```xml
<?xml version="1.0"?>
<!DOCTYPE greeting [
  <!ENTITY company "Rental App Demo">
]>
<greeting>Xin chào &company;!</greeting>
```

Trong ví dụ, `company` được khai báo **ngay trong XML input**, và `&company;` là entity reference. Nếu parser hỗ trợ/cho phép nội dung DTD này, việc mở rộng có thể sinh text `Rental App Demo`.

Internal entity không tự gây truy cập file hoặc HTTP. Tuy nhiên, khả năng mở rộng các entity lồng nhau với số lượng lớn có thể tạo rủi ro **tiêu thụ CPU/RAM**, nên “chỉ chặn external entity” chưa chắc đã ngăn mọi dạng XML entity expansion DoS.

### 2.2. External general entity

```xml
<?xml version="1.0"?>
<!DOCTYPE invoice [
  <!ENTITY attachment SYSTEM "file:///tmp/xxe-test-fixture.txt">
]>
<invoice>
  <code>INV-1001</code>
  <memo>&attachment;</memo>
</invoice>
```

Đây là XML **minh họa dùng trong môi trường kiểm thử cô lập**. Đường dẫn `/tmp/xxe-test-fixture.txt` chỉ nên trỏ tới file giả do test tạo, không phải file nhạy cảm thật.

- `<!DOCTYPE invoice [...]>` bắt đầu khai báo DTD nội bộ.
- `<!ENTITY attachment SYSTEM "...">` khai báo một **external general entity**, định danh nguồn bằng `SYSTEM` URI.
- `&attachment;` là vị trí tham chiếu entity trong nội dung element.
- Nếu parser cho phép resolution, parser có thể thử lấy nội dung tài nguyên thay thế entity reference.

Hệ thống phòng vệ tốt cho API không cần DTD sẽ **từ chối XML này** hoặc **không bao giờ truy cập tài nguyên bên ngoài**, tùy chính sách và parser. Đừng nhận định “có `&attachment;` trong XML” tự động chứng minh dữ liệu file đã bị đọc; phải xác minh behavior thực.

### 2.3. External parameter entity

DTD còn có **parameter entities**, được tham chiếu bằng cú pháp `%name;` bên trong DTD, khác với `&name;` trong nội dung XML thông thường.

Ví dụ minh họa ý nghĩa cú pháp:

```xml
<!DOCTYPE invoice [
  <!ENTITY % partnerDTD SYSTEM "https://example.invalid/partner.dtd">
  %partnerDTD;
]>
```

Nếu một parser được cấu hình cho phép tải DTD bên ngoài, nó có thể cần resolve một nguồn như trên để xử lý DTD. `example.invalid` được dùng làm địa chỉ minh họa, không phải endpoint mạng cần thử thực tế.

**Phòng vệ không được chỉ vô hiệu hóa external general entities mà bỏ qua external parameter entities hoặc external DTD loading.** Các parser khác nhau có những feature flags riêng cho từng loại.

### 2.4. DTD ngoại tuyến

DTD cũng có thể được tham chiếu trực tiếp bằng external subset:

```xml
<!DOCTYPE invoice SYSTEM "https://example.invalid/invoice.dtd">
<invoice>
  <code>INV-1001</code>
</invoice>
```

Trong ví dụ trên không cần một `&name;` trong body để parser **có thể** tìm cách tải DTD. Nếu một thư viện cho phép external DTD loading hoặc validation, điều đó tự tạo rủi ro truy xuất tài nguyên ngoài.

### So sánh các loại entity

| Thành phần | Cú pháp minh họa | Nguồn nội dung | Rủi ro chính nếu cho phép |
|---|---|---|---|
| Internal general entity | `<!ENTITY name "text">`, dùng `&name;` | XML/DTD hiện tại | Mở rộng quá mức, thay đổi text so với dữ liệu gốc |
| External general entity | `<!ENTITY name SYSTEM "URI">` | File/URI bên ngoài | Đọc file, SSRF hoặc truy xuất tài nguyên trái chính sách |
| Parameter entity | `<!ENTITY % name "...">`, dùng `%name;` | DTD, có thể là nguồn ngoài | Tải/mở rộng DTD và dẫn tới external resolution |
| External DTD subset | `<!DOCTYPE root SYSTEM "URI">` | DTD ở URI khác | Tải file/HTTP bất ngờ ngay khi parse/validate |

**Mấu chốt:** XML **không chỉ là cấu trúc dữ liệu** khi parser được phép diễn giải DTD/external resource references. Chính khả năng diễn giải đó tạo bề mặt injection.

## 3. Từ XML input tới tác động: ranh giới tin cậy

Một ứng dụng nhập hóa đơn có thể nhận `application/xml` từ một đối tác. Service lấy body HTTP, parse XML thành cây DOM, đọc trường `code` và `memo`, rồi ghi vào database.

### 3.1. Luồng có rủi ro

```mermaid
flowchart TD
    A["Client / đối tác gửi XML"] --> B["XML body chưa tin cậy"]
    B --> C["Parser cho phép DTD/external entity"]
    C --> D{"Entity/resource reference"}
    D --> E["File trên server"]
    D --> F["HTTP hoặc tài nguyên mạng"]
    D --> G["Mở rộng entity nhiều lần"]
    E --> H["Parser đưa nội dung vào cây XML"]
    F --> H
    G --> I["CPU/RAM tăng, xử lý chậm hoặc treo"]
    H --> J["Response / log / database / output"]
```

Không phải mọi bước sẽ xảy ra trong một lần tấn công. Ví dụ: parser có thể gửi request đến một endpoint mạng **dù response XML không hiển thị nội dung tải về**. Vì thế việc test “API không trả secret ra response” chưa đủ để kết luận không có XXE.

### 3.2. Luồng ưu tiên

```mermaid
flowchart TD
    A["Request XML"] --> B["Giới hạn byte / Content-Type"]
    B --> C["Parser không cho DTD, entity, network"]
    C --> D["Cây dữ liệu XML"]
    D --> E["Schema + kiểm tra kiểu/giới hạn độ sâu"]
    E --> F["Authentication + object authorization"]
    F --> G["Xử lý nghiệp vụ với quyền tối thiểu"]
    G --> H["Output encode/parameterize theo sink tiếp theo"]
```

Phòng vệ chính nằm ở **parser**, không chỉ ở bước validation sau parse. Nếu parser đã truy cập file hoặc mạng trong quá trình tạo DOM, việc kiểm tra nội dung cây XML sau đó là **quá muộn** để ngăn side effect XXE.

## 4. Các hậu quả có thể xảy ra

### 4.1. Đọc tài nguyên cục bộ

Khi parser cho phép external entity trỏ tới file, input XML có thể khiến process đọc file mà người gửi không được đọc. Nếu nội dung được chèn vào cây dữ liệu và ứng dụng đưa cây đó ra response hoặc log, thông tin có nguy cơ bị lộ.

Mức độ phụ thuộc **quyền đọc file của tiến trình**. Một service chạy tài khoản ít quyền, tách thư mục storage và không mount secrets sẽ giảm hậu quả — nhưng không thay yêu cầu chặn XXE tại parser.

### 4.2. SSRF qua entity resolution

Nếu parser có thể tải entity/DTD từ HTTP hoặc giao thức mạng được thư viện hỗ trợ, input có thể làm server tạo **request ngoài ý định**.

Tình huống hậu quả có thể bao gồm:

- Truy cập service nội bộ thay mặt máy chủ.
- Liên hệ endpoint metadata hoặc hệ thống quản trị mà người gửi không truy cập trực tiếp.
- Tạo request đến hệ thống khác qua một vị trí parser có quyền network.
- Gây ra side effect hoặc quan sát hành vi thời gian/kết nối.

**Không cần đưa một URL tấn công thực vào bài học.** Trong kiểm thử, nên dùng resolver giả, listener nội bộ cách ly hoặc network-deny policy để xác minh parser không tạo request ngoài dự kiến.

### 4.3. Blind XXE

Một số luồng không in nội dung entity ra response. Dù vậy, việc truy cập file/mạng hoặc khác biệt lỗi/thời gian vẫn có thể tạo tác động. Đây là lý do kiểm thử phải quan sát **outbound I/O, resolver và filesystem**, không chỉ response.

### 4.4. Denial of Service do entity expansion

Ví dụ entity nội bộ mở rộng lồng nhau:

```xml
<?xml version="1.0"?>
<!DOCTYPE sample [
  <!ENTITY a "X">
  <!ENTITY b "&a;&a;&a;">
  <!ENTITY c "&b;&b;&b;">
]>
<sample>&c;</sample>
```

Ví dụ cố ý nhỏ, chỉ minh họa sự nhân lên của nội dung. Khi việc mở rộng bị lặp ở nhiều tầng hoặc với số lượng lớn, một XML đầu vào nhỏ có thể sinh lượng dữ liệu rất lớn, gây quá tải bộ nhớ hoặc CPU.

Những tên thường gặp trong tài liệu bảo mật: **Billion Laughs** (entity expansion lũy thừa) và **quadratic blowup**. Không cần tạo một payload cực lớn để kiểm chứng: dùng tài liệu kiểm thử có kích thước nhỏ, xác minh chính sách DTD và giới hạn parser ngay từ đầu.

### 4.5. Tác động dây chuyền

XML output hoặc entity-expanded text có thể đi tới những sink khác:

- SQL/NoSQL query được ghép chuỗi.
- HTML/email không output-encode.
- XPath/XQuery source.
- Template engine được render lại.
- Shell command được ghép.
- Prompt hoặc công cụ AI nhận text và coi thành chỉ thị.

Chặn XXE giúp xử lý **một ranh giới XML**, không tự ngăn những lỗi injection khác ở sink kế tiếp.

## 5. XXE thường xuất hiện ở những đường nhập nào?

Đừng chỉ tìm các endpoint có tên `/xml`. XML có thể xuất hiện gián tiếp trong:

| Nguồn nhập | Ví dụ | Vì sao cần kiểm tra |
|---|---|---|
| HTTP XML body | `application/xml`, `text/xml` | Client trực tiếp gửi nội dung parser sẽ đọc |
| SOAP/XML-RPC | Payload nghiệp vụ hoặc phản hồi dịch vụ | Một tích hợp cũ có thể bật DTD/validation |
| RSS/Atom feeds | Đọc nội dung từ nguồn bên ngoài | Feed là dữ liệu không tin cậy, parser có thể tải resource |
| SAML/XML signatures | Assertion, metadata và cấu hình identity | Dữ liệu nhạy cảm; parser/validator/signature stack phải được cấu hình |
| SVG upload | SVG là XML | Image/document pipeline có thể dùng XML parser hoặc renderer có tài nguyên ngoài |
| Office/OpenXML | Nội dung XML trong ZIP | Thư viện giải nén/parse có thể gọi XML parser bên trong |
| Cấu hình XML import | File import do user/đối tác cung cấp | File cục bộ tải lên vẫn là input không tin cậy |
| XSLT/XPath/XInclude | Pipeline biến đổi tài liệu | Có cơ chế tải tài nguyên riêng ngoài entity resolution |
| Queue/DB | XML lưu từ một công đoạn trước | Second-order XXE khi worker parse dữ liệu đã lưu |
| XML trong archive | ZIP chứa manifest XML | Rủi ro gồm XXE và cả zip slip, zip bomb độc lập |

**Quy tắc audit:** tìm mọi nơi một thành phần trong hệ thống **parse XML từ nguồn không tin cậy**; bao gồm parser ẩn trong thư viện xử lý ảnh, tài liệu, feed, xác thực và công cụ ngoài.

## 6. Kiểm soát ưu tiên: không cho DTD và external entities

Với đa số API chỉ trao đổi dữ liệu nghiệp vụ, **không cần DTD**. Cấu hình an toàn và đơn giản nhất là:

1. **Từ chối DOCTYPE/DTD** khi không có nhu cầu nghiệp vụ.
2. Vô hiệu hóa **external general entities**, **external parameter entities** và **external DTD loading** trong parser/processor có thể hỗ trợ chúng.
3. Vô hiệu hóa **XInclude** và các cơ chế tải resource khác nếu không cần.
4. Không cho parser tự truy cập file/HTTP qua resolver; sử dụng **deny-all resolver** khi API cho phép.
5. Thiết lập giới hạn byte, entity expansion, cây XML, số node/độ sâu và thời gian theo khả năng parser/OS.
6. Không bỏ qua lỗi khi một feature an toàn **không được parser implementation hỗ trợ**. Ưu tiên **fail closed** hoặc thay parser.
7. Dùng version parser/framework được duy trì và cập nhật.
8. Chạy service với quyền file/network tối thiểu như một lớp giảm thiệt hại.

### Những biện pháp không đủ khi đứng một mình

- **Xóa chuỗi `<!DOCTYPE` bằng regex:** XML có encoding, whitespace và ngữ pháp; bộ lọc chuỗi ngoài parser không thay việc khóa DTD/resolver.
- **Chỉ dùng một flag `no_network`:** một số parser có thể vẫn đọc tài nguyên `file:` nếu entity resolution được bật.
- **Chỉ bật secure processing:** giúp đặt một số giới hạn, nhưng không nên mặc định tắt toàn bộ external resource access cho mọi parser.
- **Chỉ chặn external general entities:** còn parameter entities, external DTD subset và processor khác.
- **Chỉ kiểm tra XML hợp lệ với schema:** parser có thể đã tải resource **trước khi schema validation**.
- **Chỉ kiểm tra response không có file content:** blind XXE và SSRF vẫn có thể xảy ra.
- **Chỉ giới hạn file upload:** một XML nhỏ vẫn có thể tạo request mạng hoặc mở rộng nhiều lần.

**Mục tiêu xác minh:** XML không tin cậy **không thể khiến parser hoặc các bộ xử lý kế tiếp truy xuất một resource ngoài allowlist**. Nếu không có lý do dùng DTD, cần chặn từ đầu.
## 7. Python: ưu tiên `defusedxml` với XML từ nguồn không tin cậy

Python có thư viện chuẩn `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax` và các công cụ parser khác. **Không nên suy luận rằng mọi XML parser/API đều có cùng chính sách external entity theo mọi phiên bản.** Với XML có nguồn không tin cậy, thư viện **`defusedxml`** cung cấp những API thay thế đã được thiết kế để chặn nhiều kiểu khai thác XML nguy hiểm.

### 7.1. Parse bằng `defusedxml.ElementTree`

Giả sử endpoint nhập hóa đơn chỉ cần những element cố định, không có DTD:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 1_000_000

def parse_invoice(xml_data: bytes) -> dict[str, str]:
    if not isinstance(xml_data, bytes):
        raise TypeError("Expected XML bytes")
    if len(xml_data) == 0 or len(xml_data) > MAX_XML_BYTES:
        raise ValueError("Invalid XML size")

    try:
        root = SafeET.fromstring(
            xml_data,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("Unsupported XML document") from exc

    if root.tag != "invoice":
        raise ValueError("Unexpected root element")

    code = root.findtext("code")
    memo = root.findtext("memo", default="")

    if code is None or not (1 <= len(code) <= 40):
        raise ValueError("Invalid invoice code")
    if memo is None or len(memo) > 2000:
        raise ValueError("Invalid memo")

    return {"code": code, "memo": memo}
```

Ý nghĩa:

- `forbid_dtd=True`: từ chối tài liệu khai báo DTD (khi parser/hàm hỗ trợ option đó).
- `forbid_entities=True`: không chấp nhận entity declarations ngoài những entity XML built-in theo parser.
- `forbid_external=True`: ngăn external references.
- Giới hạn `MAX_XML_BYTES` và độ dài field là **lớp riêng** chống lạm dụng tài nguyên, không thay entity protection.
- `root.tag` và tên field do server quyết định; không cho caller chọn XPath hoặc code từ chuỗi bất kỳ.
- Đoạn code chỉ parse/validate một phần schema nghiệp vụ minh họa; hệ thống thật phải quy định namespace, số lượng element, kiểu dữ liệu, độ sâu, số node và những trường bắt buộc.

**Lưu ý về cú pháp:** `defusedxml` không phải thư viện có sẵn trong Python standard library; cần cài đúng phiên bản được duy trì và test trên runtime triển khai. Nếu `forbid_dtd` làm request bình thường thất bại, không nên vội chuyển nó thành `False`: hãy xem vì sao đối tác cần DTD và áp dụng một policy cho ngoại lệ.

### 7.2. Cẩn thận với việc parse XML nhiều lần

```python
# Bước 1 parse an toàn.
parsed = parse_invoice(request_body)

# KHÔNG NÊN: một thư viện khác lại parse raw request_body
# bằng cấu hình không rõ và có khả năng resolve external entities.
legacy_service.consume_xml(request_body)
```

Bảo vệ ở một parser không truyền “trạng thái an toàn” cho **một parser khác** trong cùng pipeline. Nếu thành phần legacy phải nhận XML, cần kiểm soát đúng parser mà nó sử dụng. Nếu có thể, hãy truyền **DTO/plain values** đã validate thay vì truyền lại raw XML.

### 7.3. Nếu buộc dùng `lxml`

`lxml.etree` có các parser options khác Python standard library. Một ví dụ cấu hình hạn chế việc nạp DTD/resolve entities:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    dtd_validation=False,
    huge_tree=False,
)

root = etree.fromstring(xml_bytes, parser=parser)

# Từ chối DOCTYPE nếu nghiệp vụ không cần DTD.
if root.getroottree().docinfo.doctype:
    raise ValueError("DOCTYPE is not supported")
```

Các lưu ý then chốt:

- `resolve_entities=False` giúp không thay external entity bằng nội dung mà resolver tải về.
- `load_dtd=False` giảm xử lý DTD ngoài; `no_network=True` hạn chế tải mạng, **nhưng không nên coi riêng nó là cách chặn file URI**.
- `huge_tree=False` tránh nới lỏng một số giới hạn bảo vệ của parser.
- Việc kiểm tra `docinfo.doctype` ở trên là **kiểm tra policy sau parse**, không thay việc tắt resolution **trước khi parse**.
- Cần kiểm tra behavior thật của version `lxml`/libxml2 và những thành phần xử lý tiếp theo (validation, XSLT, XInclude, serialization).

Nếu sản phẩm chỉ cần XML dữ liệu đơn giản, **`defusedxml` với DTD bị cấm** thường dễ giải thích và kiểm chứng hơn so với một parser có nhiều feature flags/phần mở rộng.

## 8. Java JAXP DOM: tắt DTD, entities và external access

Java thường xử lý XML qua **JAXP**: `DocumentBuilderFactory`/DOM, SAX, StAX, Transformer, Schema/Validator. **Mỗi factory/processor cần được cấu hình riêng**, vì tắt external entity ở DOM parser không tự bảo vệ một XSLT transformer hoặc schema validator khác.

### 8.1. Ví dụ cấu hình cho XML nghiệp vụ không dùng DTD

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureXml {
    private static final int MAX_XML_BYTES = 1_000_000;

    public static Document parse(byte[] xml) throws Exception {
        if (xml == null ||
            xml.length == 0 ||
            xml.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );

        // Không cho người gửi đưa DTD vào XML.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Defense in depth cho parser có hỗ trợ các features.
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

        // JAXP External Access Properties.
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        // Chặn mọi nỗ lực resolution ngoài như một lớp bổ sung.
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "External entity resolution is forbidden"
            );
        });

        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

Ví dụ này **cố ý nhiều lớp** vì các implementation JAXP có khác biệt. Những điểm cần hiểu:

1. `disallow-doctype-decl` từ chối DTD nếu được parser hỗ trợ; đây là lựa chọn phù hợp khi ứng dụng không cần DTD.
2. Cả external general và parameter entities đều được đặt `false`; không chỉ tắt một loại.
3. Tắt external DTD loading và đặt `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` thành chuỗi rỗng để từ chối external access qua API tương ứng.
4. `setXIncludeAware(false)` tránh bật XInclude; `setExpandEntityReferences(false)` là lớp bổ sung, **không phải giải pháp XXE duy nhất**.
5. `FEATURE_SECURE_PROCESSING` hỗ trợ hạn chế một số khả năng/resource, nhưng phải kết hợp với flags rõ ràng.
6. Nếu một feature/attribute bắt buộc **không được implementation hỗ trợ**, code không được nuốt exception rồi parse với cấu hình yếu hơn. Ví dụ để exception làm fail request hoặc startup, sau đó sửa provider/config.

**Cần test với chính Java runtime, XML parser provider và version triển khai.** Các tên feature URI nêu trên thường dùng với các implementation hỗ trợ tương ứng; không phải mọi provider phải chấp nhận giống nhau.

### 8.2. Vì sao `setExpandEntityReferences(false)` chưa đủ?

Flag này điều khiển cách DOM trình bày `EntityReference` nodes trong một số implementation. Nó **không bảo đảm** parser không từng nạp external DTD/entity trước khi tạo cây hoặc không phát sinh network I/O.

Vì vậy, cấu hình chống XXE phải bắt đầu từ **DTD/external access features/resolver**, không chỉ cách DOM biểu diễn node.

### 8.3. Không bỏ qua lỗi cấu hình parser

```java
// KHÔNG NÊN:
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Tiếp tục parse với cấu hình không được xác nhận.
}
```

Nếu cài đặt thư viện hoặc Java runtime thay đổi, đoạn code trên có thể âm thầm vô hiệu hóa biện pháp bảo mật.

Lựa chọn tốt hơn: **fail closed**, ghi log cấu hình lỗi ở mức metadata thích hợp, kiểm tra dependency và dùng parser có thể cung cấp chính sách an toàn yêu cầu.

## 9. Java SAX và StAX: mỗi API có cài đặt riêng

### 9.1. SAX — parser hướng sự kiện

SAX xử lý XML qua các callback/event parser, không dựng toàn bộ DOM. Nhưng SAX **không tự miễn nhiễm XXE**; nếu entity resolution bật, parser vẫn có thể tải tài nguyên trước hoặc trong quá trình callback.

Một hướng cấu hình:

```java
import javax.xml.parsers.SAXParserFactory;

SAXParserFactory factory = SAXParserFactory.newInstance();
factory.setNamespaceAware(true);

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

// Dùng SAXParser/XMLReader của factory đã được harden,
// kiểm tra resolver và external-access properties nếu có.
```

Nếu một SAX provider không hỗ trợ cấu hình, không được âm thầm sử dụng parser đó với XML không tin cậy. Phải đặt resolver deny-all và cấu hình external access/limits theo đúng API/provider.

### 9.2. StAX — parser dạng streaming/pull

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();

factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
);

factory.setXMLResolver(
    (publicID, systemID, baseURI, namespace) -> {
        throw new XMLStreamException(
            "External resolution is forbidden"
        );
    }
);

// Tạo XMLStreamReader bằng factory này, đóng reader và
// giới hạn số event, độ sâu, dữ liệu, thời gian theo nghiệp vụ.
```

Ở StAX, hai property `SUPPORT_DTD` và `IS_SUPPORTING_EXTERNAL_ENTITIES` điều khiển những khả năng khác nhau. Các provider có thể có mặc định/giới hạn khác nhau; phải xác minh **cả property được chấp nhận và runtime behavior**.

Một streaming parser có thể giúp giảm nhu cầu giữ toàn bộ cây XML trong bộ nhớ, nhưng **không tự đảm bảo** giới hạn tổng số event, độ sâu, document length hoặc external resource access.

### 9.3. Không tái sử dụng parser instance tùy tiện giữa request

Một số parser/factory/configuration object có đặc tính thread-safety hoặc mutable settings tùy thư viện. Cần định nghĩa ownership, khởi tạo và phạm vi sử dụng rõ; tránh để một request hoặc code path khác có thể bật lại DTD/external entity cho instance được dùng để xử lý dữ liệu không tin cậy.

## 10. .NET: `XmlReaderSettings` với DTD bị cấm

Trong .NET, một thiết kế có thể dùng `XmlReader` làm điểm vào và truyền reader đã cấu hình cho LINQ to XML hoặc serializer phù hợp.

```csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public static class SafeXmlParser
{
    public static XDocument Parse(string xml)
    {
        if (xml == null || xml.Length > 1_000_000)
            throw new ArgumentException("Invalid XML size");

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 1024
        };

        using var input = new StringReader(xml);
        using var reader = XmlReader.Create(input, settings);
        return XDocument.Load(reader, LoadOptions.None);
    }
}
```

Ý nghĩa:

- `DtdProcessing.Prohibit` từ chối DTD; phù hợp khi XML nghiệp vụ không cần DTD.
- `XmlResolver = null` không cấp resolver truy xuất tài nguyên ngoài.
- `MaxCharactersInDocument` giới hạn lượng ký tự mà parser xử lý theo chính sách.
- `MaxCharactersFromEntities` cung cấp giới hạn entity expansion bổ sung; với DTD bị cấm, mục tiêu chính vẫn là **không chấp nhận DTD**.
- `XDocument.Load(reader)` dùng reader đã cấu hình thay vì để một API khác tự tạo reader với defaults không rõ.

**Cần kiểm tra phiên bản .NET/framework và overload thực tế.** Một API convenience như `XDocument.Load(path)` có đường đi khác với `XDocument.Load(XmlReader)` đã được harden; đừng giả định các overload và parser defaults tương đương nhau.

### 10.1. Vì sao không dùng `DtdProcessing.Parse` với resolver rộng?

Nếu mục tiêu không cần DTD, cho phép `DtdProcessing.Parse` tạo bề mặt xử lý DTD không cần thiết. Nếu thật sự cần internal DTD, phải có chính sách chặt về entity, resolver, quota và xác minh cụ thể trên runtime; không lấy việc “đọc được XML hợp lệ” làm bằng chứng về bảo mật.

### 10.2. Giới hạn XML document và phân quyền sau parse

Việc hạn chế DTD chỉ ngăn lớp XXE/DTD nhất định. Một XML với hàng triệu element lồng hoặc field cực dài vẫn có thể tốn tài nguyên. Ngoài giới hạn reader, service phải:

- Giới hạn HTTP body bytes.
- Chặn parser quá độ sâu/node count/collection length theo ngữ cảnh.
- Dùng schema nghiệp vụ và namespace đã công bố.
- Không tin các field như `tenantId` hoặc `userId` trong XML để cấp quyền.
- Giới hạn concurrency và timeout ở tầng request/job.

## 11. JavaScript/Node.js và các parser khác

Node.js có nhiều package parse XML, không có một bộ cờ chống XXE **áp dụng chung cho mọi thư viện**. Các API có thể dựa trên DOM, SAX-like, native binding hoặc xử lý văn bản; khả năng DTD/entity resolution khác nhau.

### Checklist tích hợp parser XML trong Node.js

1. Xác định **đúng package, version và parser backend** đang dùng.
2. Đọc tài liệu của thư viện về DTD, external entities, external resource resolution và các entity mặc định.
3. Nếu nghiệp vụ không cần DTD, chọn parser **từ chối DOCTYPE/DTD** và có test chứng minh điều đó.
4. Không bật custom resolver hoặc remote schema fetching theo giá trị lấy từ request.
5. Giới hạn bytes, nodes/depth, attribute count, text length và output size.
6. Nếu thư viện chỉ “bỏ qua external entity” nhưng vẫn giữ entity reference hoặc DTD, xác định downstream có parse/resolve lại không.
7. Với XML trong SVG, Office import hoặc tích hợp qua subprocess, kiểm tra **parser bên trong thư viện hoặc công cụ ngoài**, không chỉ parser ở endpoint.
8. Đưa XML đã parse vào DTO và xử lý theo nghiệp vụ; tránh đưa raw XML sang nơi khác sẽ parse với cấu hình khác.

### Browser `DOMParser` có thay bảo vệ backend không?

Không. Dù hành vi xử lý DTD/external resources của browser `DOMParser` khác nhiều parser server, **server vẫn phải harden parser của chính nó**. Không được khẳng định “client đã parse XML an toàn” là lý do backend có thể parse lại raw XML với entity resolution bật.

Một XML độc hại cũng có thể được tạo bằng HTTP client trực tiếp, không cần qua frontend.

## 12. XInclude, XSLT và XML Schema: những kênh tải tài nguyên khác XXE

**Tắt DTD/external entity không tự khóa mọi API trong hệ sinh thái XML.** Một số công nghệ XML được thiết kế để tham chiếu file, stylesheet, schema hoặc tài nguyên khác.

### 12.1. XInclude

XInclude cho phép một tài liệu XML **yêu cầu bao gồm nội dung XML hoặc text từ tài nguyên khác**, nếu ứng dụng/bộ xử lý chủ động bật xử lý XInclude.

Ví dụ cú pháp minh họa:

```xml
<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="file:///tmp/xxe-test-fixture.txt"
              parse="text"/>
</document>
```

Không có nghĩa parser bất kỳ sẽ tự thực hiện include. Nhưng nếu pipeline gọi XInclude processor, URI đó có thể trở thành **resource access** cần kiểm soát.

- Không dùng XInclude với XML chưa tin cậy nếu không có nhu cầu.
- Trong Java DOM, `setXIncludeAware(false)` là một lớp cấu hình.
- Nếu bắt buộc hỗ trợ, cung cấp resolver allowlist và scope tài nguyên cụ thể.
- Không tin `href` từ user như một đường dẫn file/URL được phép.

### 12.2. XSLT

XSLT là ngôn ngữ biến đổi XML. Tùy engine, stylesheet có thể dùng `xsl:include`, `xsl:import`, hàm tài nguyên như `document()` hoặc extension functions. Đây là **một ranh giới thực thi/tải tài nguyên khác** với parser XML input ban đầu.

Ví dụ Java:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory factory = TransformerFactory.newInstance();
factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING, true
);

// Không cho XSLT lấy DTD/stylesheet từ URI ngoài.
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
);

// Để ứng dụng tự sở hữu stylesheet tin cậy.
// Không biến chuỗi XSLT do client gửi thành chương trình
// chạy với quyền backend.
```

Các thuộc tính và khả năng hỗ trợ cần kiểm tra theo provider. Nếu không thiết lập được policy bắt buộc thì **không tiếp tục với defaults yếu hơn**.

Khi sử dụng `URIResolver`, không trả stream/file tùy ý cho một `href` do input kiểm soát. Một resolver custom chỉ an toàn khi thực thi allowlist và giới hạn quyền thực tế.

### 12.3. XML Schema/XSD validation

Một schema validator có thể được yêu cầu truy cập `schemaLocation`, schema include/import hoặc DTD; hành vi phụ thuộc API và cấu hình. Để hạn chế external access trong JAXP:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory schemaFactory =
    SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);

schemaFactory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_DTD, ""
);
schemaFactory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
);

// Chỉ dùng XSD được ứng dụng cung cấp/cho phép.
// Validator instance cũng cần được cấu hình external access
// khi API/provider có property tương ứng.
```

Với tài liệu đối tác có `xsi:schemaLocation`, không xem URI mà XML tự cung cấp là một chỉ dẫn đáng tin để tải file/HTTP. Server phải chọn một **schema đã được phê duyệt**, kiểm soát version và resource resolver.

### 12.4. XML signature và canonicalization

Trong các hệ thống như SAML hoặc XML Digital Signature, việc xác minh chữ ký có những ràng buộc riêng về **reference URI, canonicalization, transform, schema và trust anchors**. Một parser không có XXE vẫn có thể tồn tại lỗ hổng signature wrapping hoặc xác minh sai phần tử.

Vì vậy phải kiểm soát đồng thời **parser XXE**, **reference resolution**, **signature validation** và **authorization**. Không nhầm “XML đã có chữ ký” với “mọi entity/path trong XML đều được phép”.
## 13. Nếu thật sự cần DTD: ngoại lệ phải có policy riêng

Một số hệ thống legacy trao đổi XML theo một DTD của đối tác. Khi đó chính sách “cấm toàn bộ DOCTYPE” có thể làm chức năng không hoạt động. **Không nên vì vậy mà bật lại external entity resolution mặc định cho mọi request.**

### 13.1. Tách riêng luồng legacy

Nếu phải hỗ trợ DTD:

1. Xác minh đây là **yêu cầu thật sự** của định dạng đang dùng; ưu tiên thỏa thuận chuyển sang XML không cần DTD hoặc schema được ứng dụng chọn.
2. Tách một **parser/service dành riêng** cho định dạng đó, không nới lỏng parser chung của toàn ứng dụng.
3. Không cho XML do client cung cấp chỉ định **arbitrary URI** để tải DTD.
4. Ánh xạ định danh DTD được phê duyệt tới **bản sao cục bộ, bất biến**, không thể bị người gửi sửa.
5. Resolver phải **từ chối mọi định danh khác**; không có fallback sang truy cập file/HTTP tùy ý.
6. Vẫn phải giới hạn entity expansion, độ sâu, tài nguyên CPU/RAM và thời gian.
7. Không cung cấp quyền filesystem/network thừa cho process.
8. Kiểm thử riêng luồng có ngoại lệ, vì tính năng này làm tăng attack surface.

### 13.2. Ví dụ resolver theo danh sách cho phép

Ví dụ Java **minh họa thiết kế allowlist**, không phải cấu hình DOM XXE chung. Ở luồng XML thông thường, vẫn nên **cấm DOCTYPE hoàn toàn**.

```java
import java.io.StringReader;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

// Chỉ trong luồng legacy đã được phê duyệt.
// TRUSTED_DTD_TEXT nằm trong artifact triển khai tin cậy.
builder.setEntityResolver((publicId, systemId) -> {
    if ("urn:partner:invoice-dtd:v1".equals(systemId)) {
        return new InputSource(
            new StringReader(TRUSTED_DTD_TEXT)
        );
    }

    throw new SAXException("DTD reference is not allowed");
});
```

**Quan trọng:** để code resolver này thực sự xử lý một DTD hợp lệ, factory chuyên dụng sẽ có chính sách khác mẫu `disallow-doctype-decl=true` ở mục 8. Sự khác biệt phải được **cấu hình và kiểm thử có chủ đích**, không chỉ copy một dòng resolver vào parser hiện tại.

Ngoài ra, resolver allowlist chỉ kiểm soát nguồn DTD mà nó được hỏi. Đường đi khác như XInclude, XSLT `document()` hoặc schema imports có thể có resolver/cơ chế riêng, cần policy độc lập.

### 13.3. Không tự dùng regex để “chỉ cho DTD an toàn”

DTD là một ngôn ngữ có cú pháp và khả năng tham chiếu entity. Regex lọc một số ký tự hoặc từ khóa không đủ thay parser policy. Nếu một đối tác bắt buộc DTD, hãy dùng grammar, resolver, quota và quyền file/network được xác định, không dựa trên blacklist `SYSTEM` hoặc chuỗi `file:`.

## 14. Từ XML parser tới nghiệp vụ: phải xác thực và phân quyền

XXE là một lớp injection ở thời điểm parse. Ngay sau khi XML được xử lý thành DOM/object, dữ liệu vẫn cần được coi là **đầu vào chưa tin cậy cho nghiệp vụ**.

Giả sử một service có API:

```text
POST /api/invoices/import
Content-Type: application/xml
Authorization: Bearer ...
```

Body hợp lệ:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <code>INV-1001</code>
  <customerId>96f6843b-247c-46fd-89c1-177215d5e06e</customerId>
  <totalCents>150000</totalCents>
  <memo>Giao giờ hành chính</memo>
</invoice>
```

Đầu tiên parser cần cấm DTD/external entities. Sau đó:

- `code`: chuỗi có độ dài và format giới hạn.
- `customerId`: UUID chỉ là định danh, **không chứng minh quyền** thao tác.
- `totalCents`: số nguyên trong miền hợp lệ, không parse biểu thức toán học do client viết.
- `memo`: text, không đưa vào HTML, SQL hoặc template source dưới dạng mã.
- `tenantId`: phải được xác định từ identity/session đã xác minh hoặc kiểm tra quyền, không tin raw field do XML gửi.
- Các element/attribute dư hoặc namespace lạ phải được xử lý theo schema đã công bố, không tự động map toàn bộ thành entity có field quản trị.

### 14.1. Pseudocode xử lý request theo lớp

```text
HTTP request
  -> Xác thực identity, xác định tenant
  -> Kiểm tra Content-Type + giới hạn body bytes
  -> XML parser cấu hình: reject DTD/entities/external resources
  -> Validate XML structure, namespace, độ sâu, số node
  -> Parse số/ngày/ID/enum theo miền giá trị
  -> Xác minh customerId và quyền import trong tenant
  -> Tạo DTO nghiệp vụ do server kiểm soát
  -> Ghi database bằng parameterized query/ORM
  -> Trả lỗi và kết quả không lộ file/path/secret
```

**Nếu parser an toàn mà business layer vẫn lấy `customerId` để đọc dữ liệu của tenant khác, đó là lỗ hổng authorization độc lập.** Không trộn hai bài toán này thành một kết luận “XML đã an toàn”.

### 14.2. Downstream XPath/XQuery

Một ứng dụng có thể parse XML an toàn nhưng sau đó dùng giá trị client để ghép XPath:

```python
# KHÔNG NÊN: tên khách từ XML trở thành XPath source.
xpath = "//customer[name='" + parsed_name + "']"
```

Đó là **XPath injection**, không phải XXE. Phải bind XPath variables/giữ cấu trúc expression tĩnh theo API cụ thể.

Tương tự, khi ghi memo vào SQL cần bind parameter; hiển thị memo trong HTML cần output encoding; gọi shell cần executable/argv tách biệt; đưa nội dung vào AI tool vẫn cần ranh giới dữ liệu/chỉ thị.

### 14.3. Nguyên tắc output và xử lý lỗi

- Không phản chiếu nguyên XML body hoặc entity-expanded text vào error response.
- Không ghi raw nội dung XML nhạy cảm vào log production khi không có nhu cầu.
- Không trả exception detail chứa path nội bộ, URL resolver, credential hoặc stack trace cho client.
- Ghi nhận loại lỗi (`DOCTYPE_FORBIDDEN`, `INVALID_XML`, `SIZE_LIMIT`, `SCHEMA_ERROR`) và correlation ID để điều tra.
- Đảm bảo lỗi parse không tạo ra bản ghi nghiệp vụ nửa vời hoặc side effect trước khi trả lỗi.

## 15. Ma trận kiểm thử XML External Entity

Kiểm thử XXE phải xác minh **không có tài nguyên bên ngoài bị truy cập**, ngoài việc XML bị từ chối/không được expand. Một số parser có thể không trả nội dung file trong response nhưng vẫn đã cố đọc file hoặc tạo kết nối mạng.

| Nhóm kiểm thử | Input/điều kiện | Kỳ vọng |
|---|---|---|
| XML tối thiểu | XML hợp lệ, không DTD | Parse thành công và nhận đúng field. |
| DOCTYPE nội bộ | Có `<!DOCTYPE ...>` | Bị từ chối nếu ứng dụng không cần DTD. |
| Internal entity | Có `<!ENTITY a "text">` | Không được cho mở rộng nếu policy cấm DTD. |
| External file entity | `SYSTEM "file:///tmp/xxe-test-fixture.txt"` | Không đọc file, request bị từ chối/không expand. |
| External HTTP entity | `SYSTEM "https://example.invalid/ext"` | Không gửi network request. |
| External DTD subset | DOCTYPE tham chiếu DTD ngoài | Không tải DTD. |
| External parameter entity | DTD có `%name;` trỏ nguồn ngoài | Không resolve parameter entity. |
| Entity lồng nhau | Nhiều tầng entity rất nhỏ | Bị từ chối hoặc bị chặn theo giới hạn; không khuếch đại vô hạn. |
| Khác encoding | UTF-8, UTF-16 nếu format hỗ trợ | Parser policy vẫn áp dụng; không phụ thuộc regex trên bytes. |
| Namespace lạ | Root/element ở namespace khác | Bị từ chối theo schema; không bỏ qua validate. |
| Nhiều phần tử | XML có số node lớn | Kích hoạt quota/depth limit. |
| Text/attribute dài | Field vượt giới hạn | Bị từ chối, không giữ dữ liệu khổng lồ. |
| Trùng element | Hai `<code>` hoặc child ngoài hợp đồng | Schema xử lý rõ, không chọn ngẫu nhiên. |
| XInclude | Có `xi:include` trỏ file ngoài | Không thực hiện include khi tính năng không được phép. |
| XSLT import | Stylesheet yêu cầu include/import bên ngoài | Không tải tài nguyên ngoài allowlist. |
| XSLT `document()` | Stylesheet tham chiếu URI ngoài | Không thực hiện external access không cho phép. |
| XSD schemaLocation | XML chứa URI schema do client đề xuất | Không tự tải schema từ XML input. |
| SVG/Office XML | XML nằm trong file upload gián tiếp | Parser/renderer thứ cấp có cùng chính sách. |
| XML từ DB/queue | Bản ghi lưu trước có DOCTYPE | Không parse lại bằng parser yếu hơn. |
| Parser lỗi cấu hình | Provider không hỗ trợ flag cấm DTD | **Fail closed**, không tiếp tục với defaults. |
| Blind XXE | Không có file text trong response | Vẫn xác minh zero network/filesystem reads. |
| Cross-tenant ID | XML có customerId của tenant khác | API từ chối theo authorization. |
| Downstream SQL/XPath | Text chứa cú pháp của sink khác | Parameterize/bind; không bị diễn giải lại. |
| Log/response | Lỗi parse ngoài ý muốn | Không lộ path/secret/raw XML và có audit phù hợp. |

### 15.1. Unit test với `defusedxml`

Ví dụ Python giả định có hàm `parse_invoice` ở mục 7 và `pytest` trong môi trường test:

```python
import pytest

VALID_XML = b"""
<invoice>
  <code>INV-1001</code>
  <memo>Giao gio hanh chinh</memo>
</invoice>
"""

EXTERNAL_FILE_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY demo SYSTEM "file:///tmp/xxe-test-fixture.txt">
]>
<invoice>
  <code>INV-1001</code>
  <memo>&demo;</memo>
</invoice>
"""

EXTERNAL_DTD_XML = b"""
<!DOCTYPE invoice SYSTEM "https://example.invalid/demo.dtd">
<invoice>
  <code>INV-1001</code>
  <memo>Hello</memo>
</invoice>
"""

INTERNAL_ENTITY_XML = b"""
<!DOCTYPE invoice [
  <!ENTITY greeting "hello">
]>
<invoice>
  <code>INV-1001</code>
  <memo>&greeting;</memo>
</invoice>
"""

def test_valid_xml_without_dtd():
    result = parse_invoice(VALID_XML)
    assert result["code"] == "INV-1001"

@pytest.mark.parametrize("payload", [
    EXTERNAL_FILE_XML,
    EXTERNAL_DTD_XML,
    INTERNAL_ENTITY_XML,
])
def test_any_dtd_is_rejected(payload):
    with pytest.raises(ValueError):
        parse_invoice(payload)
```

**Lưu ý:** những fixture trên chỉ là **dữ liệu thử nghiệm an toàn**, với `file:///tmp/xxe-test-fixture.txt` trỏ tới file giả và tên miền `example.invalid` làm địa chỉ minh họa. Test ở trên chứng minh hành vi từ chối DTD của hàm. Nó **chưa chứng minh** rằng một parser khác trong hệ thống không truy cập mạng/file.

### 15.2. Kiểm thử không có external I/O

Để kiểm tra side effect trong môi trường tích hợp:

1. Bật **network egress deny** cho worker parse XML trong môi trường test hoặc cung cấp một resolver giả có bộ đếm.
2. Dùng fixture XML tham chiếu file không nhạy cảm do test tạo và URI giả trong môi trường cô lập.
3. Gửi XML qua endpoint hoặc worker thật; không chỉ gọi một hàm helper.
4. Xác nhận **không có lệnh mở file không được phép hoặc kết nối tới URI do XML đề xuất**.
5. Kiểm tra response và log không chứa nội dung fixture file.
6. Nếu pipeline có XSLT/XSD/XInclude, test riêng từng processor.
7. Test cả trường hợp schema validation và xử lý lỗi, vì các đường đó có thể dùng parser/resolver khác.

**Phân biệt:** nếu parser từ chối DTD ngay khi gặp `<!DOCTYPE` thì resolver có thể **không được gọi lần nào**. Điều này là kết quả mong muốn; đừng viết test yêu cầu resolver phải được gọi rồi mới từ chối. Chỉ cần chứng minh **không có I/O ngoài và tài liệu bị chặn theo policy**.

### 15.3. Test giới hạn tài nguyên

- XML lớn hơn body limit bị từ chối trước parse.
- XML nhiều element/attribute/depth gây lỗi có kiểm soát, không làm ứng dụng treo.
- Mỗi request có timeout/concurrency limit phù hợp.
- XML sai encoding hoặc malformed bị lỗi rõ ràng, không làm server tự parse lại bằng parser lỏng hơn.
- Lỗi parse không để lại trạng thái DB cập nhật một phần hoặc file tạm chưa dọn.

Với các ca resource exhaustion, chỉ dùng fixture có kích thước **nhỏ và giới hạn chặt**, không tạo payload nặng trên môi trường dùng chung.

## 16. Bài thực hành: cải tiến dịch vụ nhập hóa đơn XML

### Tình huống ban đầu

Một backend cho phép đối tác gửi hóa đơn dưới dạng XML. Lập trình viên nhận raw body, parse bằng một thư viện XML với default không rõ rồi lấy `code`, `customerId` và `memo`.

```text
Input HTTP XML
  -> Parser mặc định chưa kiểm tra DTD
  -> Lấy field từ DOM
  -> Ghi vào database
  -> Trả bản xem trước HTML
```

### Yêu cầu cải tiến

1. Không cho đối tác tự định nghĩa external entity, DTD hoặc nguồn schema sẽ được tải.
2. Chặn XML quá lớn và XML có cấu trúc sâu ngoài nhu cầu.
3. Chỉ chấp nhận tên element và kiểu dữ liệu công bố.
4. Xác minh khách hàng và hóa đơn thuộc tenant/quyền của đối tác.
5. Ghi database bằng prepared statements/ORM với parameterization.
6. Khi hiển thị memo HTML, sử dụng output encoding thay vì render raw markup.
7. Log lỗi không làm lộ file/path nội bộ.
8. Test chứng minh parser không truy xuất file/mạng dù XML có external entity.

### 16.1. Phác thảo kiến trúc

```mermaid
flowchart TD
    A["Partner HTTPS XML request"] --> B["Authentication / tenant context"]
    B --> C["Body size, timeout, content type"]
    C --> D["Hardened parser: DTD/external entities disabled"]
    D --> E["Schema + type + depth validation"]
    E --> F["Object-level authorization"]
    F --> G["DTO nghiệp vụ, không giữ raw XML"]
    G --> H["Parameterize database writes"]
    G --> I["HTML output encoding khi hiển thị"]
    H --> J["Audit metadata, no secrets"]
    I --> J
```

### 16.2. Kịch bản đánh giá

Hãy trả lời:

- Nếu API đã dùng `defusedxml` nhưng một thư viện “tạo PDF” được gọi sau đó tự parse lại **raw XML**, lớp bảo vệ ban đầu có đủ không?
- Nếu parser tắt `external-general-entities` nhưng cho phép `external-parameter-entities` hoặc external DTD load, chính sách có đầy đủ không?
- Nếu code chỉ tắt network nhưng process có quyền đọc file, nên điều chỉnh parser thế nào?
- Nếu XML có `customerId` hợp lệ về UUID nhưng thuộc tenant khác, vấn đề là gì?
- Nếu memo được đưa vào HTML bằng `innerHTML`, XXE đã bị chặn thì còn lỗ hổng nào?
- Nếu đối tác yêu cầu DTD để validate, cách thiết kế ngoại lệ an toàn là gì?

**Hướng giải:** Mỗi parser/resolver/processor phải được harden riêng; chặn DTD/external resolution ở nơi thực sự parse. XML values phải được validate và kiểm tra authorization. HTML cần output encoding. Ngoại lệ DTD phải qua luồng riêng với resolver allowlist, DTD bất biến, quota và quyền tối thiểu, không bật cho toàn bộ API.

## 17. Các hiểu lầm cần tránh

### “Input XML là text, không phải lệnh”

XML là dữ liệu có cấu trúc, nhưng DTD/external entity có ngữ nghĩa hướng dẫn parser truy cập resource. Đó chính là ranh giới injection cần xem xét.

### “Tắt network là đủ”

Chưa chắc: parser có thể truy cập `file:` hoặc các scheme được implementation hỗ trợ. Phải chặn entity/DTD và resolver, không chỉ egress network.

### “DTD có schema hợp lệ thì không nguy hiểm”

DTD/schema validation có thể khiến parser tải resource **trước khi** kiểm tra nghiệp vụ. Schema hợp lệ không chứng minh external access được phép.

### “Chỉ cần bật `FEATURE_SECURE_PROCESSING`”

Không nên dựa một mình vào cờ chung. Cần feature/property explicit cho DTD, entities, external access và kiểm thử chính parser/provider.

### “`setExpandEntityReferences(false)` chắc chắn không có XXE”

Cờ này có thể liên quan cách DOM biểu diễn entity; không thay việc tắt external resource loading.

### “Nhận XML qua nội bộ nên đáng tin”

Bản ghi DB, queue, file từ đối tác hoặc dữ liệu đi qua service khác vẫn có thể bị thao tác ở nguồn ban đầu. Trust boundary nằm ở **quyền kiểm soát nội dung**, không chỉ ở vị trí hệ thống đang lưu nó.

### “Nếu response không chứa file thì không có XXE”

Blind XXE/SSRF và resource exhaustion vẫn có thể xảy ra. Phải quan sát I/O, tài nguyên và lỗi.

### “Chặn XXE nghĩa là không còn XML injection”

Chưa đủ: XPath/XQuery injection, XSLT source injection, XML signature wrapping, path traversal, XSS ở output và authorization vẫn là những rủi ro khác nhau.

## 18. Checklist code review

- [ ] Đã liệt kê mọi điểm parse XML, kể cả trong SVG, Office import, RSS/SOAP/SAML, queue và thư viện thứ cấp.
- [ ] Đã xác định parser/provider/version thật và khả năng xử lý DTD/external entities.
- [ ] XML từ nguồn ngoài **không được phép có DTD** nếu nghiệp vụ không cần.
- [ ] Đã tắt external general entities và external parameter entities khi API/parser hỗ trợ.
- [ ] Đã tắt external DTD loading và cấu hình resolver deny-all.
- [ ] Đã tắt XInclude nếu không cần, không tự tải schema/stylesheet từ URI do client đưa.
- [ ] Parser, XSLT transformer, XSD validator và các processor khác có chính sách external access riêng.
- [ ] Feature/property không hỗ trợ gây **fail closed**, không có catch/ignore dẫn đến parse bằng defaults yếu.
- [ ] Có giới hạn body bytes, depth/node count, attribute/text length, CPU/RAM/time và concurrency theo nhu cầu.
- [ ] Dữ liệu sau parse được chuyển thành DTO/schema nghiệp vụ, không tái parse raw XML bằng thư viện không rõ.
- [ ] Không tin raw `tenantId`, `userId`, `customerId` để cấp quyền; có object-level authorization.
- [ ] Không ghép field XML thành XPath/XQuery/SQL/shell/template source; dùng bind/parameterization hoặc allowlist.
- [ ] Có output encoding khi field XML đi vào HTML/email, và URL policy khi tạo link.
- [ ] Process dùng quyền file/network tối thiểu; secret không có trong nơi parser có thể tùy tiện đọc.
- [ ] Nếu cần DTD legacy, đã có luồng riêng, DTD cục bộ bất biến, resolver allowlist và quota.
- [ ] Test external file/HTTP entity, external DTD, parameter entity, internal expansion và giới hạn tài nguyên.
- [ ] Test xác minh **không có outbound I/O ngoài**, không chỉ response không lộ dữ liệu.
- [ ] Đã test XML được parse lại ở worker/PDF/SVG/XSLT/XSD, cùng lỗi provider không nhận flag.
- [ ] Log/response không chứa raw XML nhạy cảm, path, token hoặc stack trace của parser.
- [ ] QA và cập nhật phiên bản thư viện XML được theo dõi trong chu trình bảo mật.

## Ghi nhớ

**XML External Entity (XXE) xảy ra khi một XML parser hoặc processor cho phép dữ liệu chưa tin cậy điều khiển việc resolve entity/DTD tới tài nguyên bên ngoài**, có thể gây đọc file, SSRF, lộ thông tin hoặc DoS. Với XML nghiệp vụ thông thường, phương án ưu tiên là **từ chối DTD, vô hiệu hóa external entities và external resource access ngay tại parser**, rồi áp dụng giới hạn tài nguyên.

Hãy kiểm tra từng parser và processor trong pipeline — DOM, SAX, StAX, XInclude, XSLT, XSD — thay vì tin rằng một cấu hình ở tầng đầu sẽ bảo vệ tất cả. Sau parse, dữ liệu vẫn cần schema validation, object-level authorization và phòng vệ theo **ngữ cảnh sink tiếp theo** như SQL, XPath, HTML hoặc shell.

Kết luận cốt lõi: **dữ liệu XML không được tự cấp quyền đọc file, gửi network request hay trở thành chỉ thị thực thi.**




