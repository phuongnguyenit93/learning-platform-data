# XXE test: kiểm thử parser XML không đọc tài nguyên ngoài ý muốn

## 1. XXE test là gì và vì sao quan trọng?

**XXE (XML External Entity)** là một nhóm vấn đề bảo mật xảy ra khi ứng dụng phân tích dữ liệu XML không tin cậy mà cho phép cơ chế **external entities, external DTDs hoặc các tính năng liên quan đến tham chiếu tài nguyên bên ngoài** được xử lý ngoài ý định của ứng dụng. Hậu quả có thể gồm đọc tài nguyên cục bộ, thực hiện yêu cầu mạng từ môi trường máy chủ, rò thông tin qua đầu ra/lỗi, hoặc làm cạn tài nguyên do mở rộng entity. Hành vi thực tế phụ thuộc thư viện XML, kiểu parser, cấu hình, môi trường thực thi và chức năng được bật.

**XXE test** là kiểm thử nhằm chứng minh rằng **dữ liệu XML của người dùng không thể khiến ứng dụng truy cập tài nguyên mà hợp đồng nghiệp vụ không cho phép**, và rằng các trường hợp không hợp lệ bị từ chối có kiểm soát. Không chỉ kiểm một payload XML, bài test cần xem cả **cấu hình parser, đường đi tới parser, quyền truy cập file/network, thông tin trả về và side effects**.

Một ví dụ XML bình thường:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<report-request>
  <report-id>rpt_84ae</report-id>
  <format>pdf</format>
</report-request>
~~~

Nếu API chỉ cần `report-id` và `format`, nó **không cần đọc DTD hoặc tải tài nguyên bên ngoài** khi parse. Một tài liệu có DOCTYPE như dưới đây phải được xử lý theo chính sách rõ ràng, thường là từ chối hoàn toàn với XML không tin cậy:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE report-request [
  <!ENTITY harmless "pdf">
]>
<report-request>
  <report-id>rpt_84ae</report-id>
  <format>&harmless;</format>
</report-request>
~~~

Ở ví dụ trên, entity chỉ chứa văn bản tĩnh **không gây truy cập file/network**. Nó là fixture an toàn để kiểm hệ thống có cấm DTD/entity processing hay không. Không nên cho phép DTD chỉ vì một fixture đơn giản không gây lỗi: **external resolution cần được cấm ở cấu hình parser và kiểm bằng test riêng**.

Bài **“XXE test”** thuộc chương **“Testing”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi — SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — đồng thời bao quát parameterization, contextual output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong ngữ cảnh XML, ranh giới nguy hiểm là **bytes XML từ nguồn chưa tin cậy → parser có khả năng phân giải tham chiếu tài nguyên hoặc mở rộng cấu trúc**. XXE test xác nhận ranh giới đó không bị vượt qua.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích DTD, general entity, parameter entity và external resource resolution trong XML.
2. Phân biệt external-entity access, SSRF, local file disclosure và entity-expansion DoS.
3. Nhận diện XML parsing ở HTTP, SOAP, SAML, SVG, XML upload, office documents, XSLT và background jobs.
4. Thiết kế **test matrix** từ parser-level đến HTTP/integration, bao gồm cả tác dụng phụ.
5. Kiểm tra cấu hình an toàn cho **Python defusedxml/lxml, Java JAXP DOM/StAX và .NET XmlReader**.
6. Sử dụng fixture, resolver/transport giả và filesystem sandbox để kiểm thử **không gây truy cập thật**.
7. Viết negative assertions: không có external file read, network request, leak trong response/log hoặc job ngoài ý định.
8. Kiểm tra DTD/XInclude/XSD/XSLT là **các đường xử lý khác nhau**, không coi một flag là bảo vệ toàn bộ.
9. Xây giới hạn kích thước, độ sâu, thời gian và lượng entity expansion phù hợp.
10. Đưa XXE regression tests vào CI sau thay đổi thư viện, parser factory và cấu hình runtime.

## 2. Trust boundary của một XML parser

~~~mermaid
flowchart TD
    A["HTTP / SOAP / Webhook / Upload / Queue"] --> B["Untrusted XML bytes"]
    B --> C["Size, encoding, content-type limits"]
    C --> D["Secure parser factory"]
    D --> E{"DTD / external entity?"}
    E -->|Reject theo policy| R["Controlled error + cleanup"]
    E -->|Không| F["Typed XML tree / events"]
    F --> G["Schema/domain validation"]
    G --> H["Authorization + business processing"]
    H --> I["Safe storage / response"]
    D -. "Default-deny external resolver" .-> X["Filesystem / network: no access"]
    J["Raw XML error / expanded entity text"] -. "Không được leak" .-> R
    K["XXE unit tests"] -. "Factory/parser behavior" .-> D
    L["Integration tests"] -. "Egress / file / side effects" .-> H
~~~

Điểm cần phân biệt:

- **Parse thành công** không có nghĩa dữ liệu an toàn; parser có thể đã thực hiện external resource resolution **trước khi** ứng dụng nhận cây XML.
- **Schema validation sau parse** không thể hoàn tác việc parser đã đọc file hoặc gọi mạng.
- **Error masking** không ngăn SSRF, dù nó có thể giảm rò rỉ nội dung qua response.
- **Output encoding** khi render kết quả không thay cấu hình XML parser.
- **Quyền OS/network** là lớp giảm thiểu hậu quả nếu logic/parser bị lỗi, không thay parser hardening.

### 2.1. Các tầng cần kiểm riêng

| Tầng | Trách nhiệm | Bằng chứng kiểm thử |
| --- | --- | --- |
| Transport | Chỉ nhận dữ liệu và định dạng được hỗ trợ; giới hạn bytes | Body quá lớn bị reject |
| Parser factory | Tắt DTD/external entity resolution theo policy | DOCTYPE fixture bị từ chối |
| Entity resolver | Default-deny nếu có callback phân giải | Không đọc file/gửi mạng |
| XML feature processing | XInclude, XSD imports, XSLT document access | Không có external loads ngoài allowlist |
| Domain validation | Elements/attributes/schema đúng hợp đồng | Unknown node/value bị reject |
| Authorization | Actor có quyền lên resource được tham chiếu | Không cross-tenant operations |
| Output/error | Không lộ internal path, XML fragment, secret | Body/log redaction |
| Execution environment | Network egress/file permissions/time/memory limits | Không resource access trái policy |

### 2.2. Không có “XML encoder chống XXE” chung

HTML escape `<` trong một chuỗi không phải giải pháp nếu ứng dụng **cần parse XML thật**. XXE xử lý bằng **parser features, resolver policies, resource boundaries và tests**, không phải thay vài ký tự ở dữ liệu đầu vào.

## 3. DTD và entities: hiểu đúng ngữ pháp kiểm thử

DTD (Document Type Definition) có thể mô tả cấu trúc và định nghĩa **entities** cho XML. Một entity nội bộ thường chỉ thay thế text:

~~~xml
<!DOCTYPE doc [
  <!ENTITY greeting "Xin chào">
]>
<doc>&greeting;</doc>
~~~

Một **external entity** khác ở chỗ khai báo trỏ tới một URI/system identifier, ví dụ một **địa chỉ giả chỉ dùng trong môi trường test**:

~~~xml
<!DOCTYPE doc [
  <!ENTITY external SYSTEM "https://xxe-test.invalid/fixture">
]>
<doc>&external;</doc>
~~~

Không gửi fixture này tới parser chưa cấu hình an toàn trên máy có network access. Địa chỉ `.invalid` chỉ là tên miền reserved cho ví dụ; kiểm thử thực tế dùng **resolver fake hoặc transport bị chặn trong sandbox**, không dựa vào DNS bên ngoài.

### 3.1. General entity

General entity được tham chiếu trong nội dung document bằng cú pháp `&name;`. Nếu entity có external system identifier và parser cho phép resolution, việc parse có thể gây truy cập tài nguyên.

### 3.2. Parameter entity

DTD có parameter entities, tham chiếu trong nội dung DTD bằng cú pháp `%name;`. Một parser chỉ tắt external general entities nhưng bỏ qua **external parameter entities hoặc external DTD loading** vẫn có thể còn đường xử lý tài nguyên.

### 3.3. External DTD

Một document có thể khai báo DTD từ URI ngoài:

~~~xml
<!DOCTYPE doc SYSTEM "https://xxe-test.invalid/test.dtd">
<doc>text</doc>
~~~

Ngay cả khi document **không chứa `&external;` trong body**, parser có thể thử tải external DTD nếu tính năng đó được bật. Vì vậy test phải có **DOCTYPE SYSTEM** và **internal subset** cases riêng.

### 3.4. XML pre-defined entities khác external entities

XML có các pre-defined entities như `&amp;`, `&lt;`. Chính sách cấm DTD thường **không có nghĩa cấm những escape chuẩn cần để parse XML hợp lệ**. Test phải xác minh ứng dụng vẫn parse được:

~~~xml
<doc>Tom &amp; Jerry</doc>
~~~

và nhận văn bản `Tom & Jerry` theo hợp đồng. Cấm toàn bộ ký tự ampersand có thể phá dữ liệu bình thường mà không cải thiện đúng ranh giới external entity resolution.

## 4. Các hậu quả cần mô hình hóa trong XXE test

| Tác động | Điều kiện kỹ thuật điển hình | Điều phải kiểm |
| --- | --- | --- |
| Local file disclosure | Parser/processor đọc local file theo external URI | File không bị mở hoặc nội dung không lộ |
| SSRF | Parser gửi request tới URI do XML điều khiển | Không có outbound request trái policy |
| Error-based leak | Parser/adapter đưa nội dung lỗi/path vào API | Public error không lộ chi tiết |
| Blind/OOB access | Truy cập external URI xảy ra nhưng response không chứa kết quả | Network observer/fake resolver thấy zero calls |
| Entity expansion DoS | Nhiều/đệ quy entities, parser chiếm CPU/memory | Entity limits, size/depth/time bounds |
| Stored XML side effects | XML được lưu và parse lại ở worker | Consumer vẫn dùng safe parser |
| Cross-tenant resource access | XML tham chiếu resource/app object khác quyền | Authorization độc lập |
| XSLT/XSD/XInclude loads | Pipeline XML processing bật resource features riêng | Policy riêng cho từng processor |

### 4.1. “Không thấy secret trong HTTP body” chưa đủ

Một parser có thể đã gửi HTTP request từ server đến URI ngoài mà không trả nội dung cho client. Vì vậy phải test **hành vi external access**, không chỉ response body.

### 4.2. “Parser ném exception” cũng chưa đủ

Nếu exception xuất hiện **sau khi parser tải DTD**, test chỉ assert exception là có thể **xanh giả**. Bằng chứng mạnh hơn là **resolver/transport log có zero access attempts** hoặc sandbox egress thực sự chặn tất cả requests không cho phép.

### 4.3. Không cần tạo payload gây hại để kiểm an toàn

Có thể dùng DOCTYPE nội bộ vô hại, URI giả, fake resolver và fixture nội dung `TEST_XXE_SENTINEL` trong thư mục test cô lập. Không thử đọc file hệ thống, metadata service thật hoặc gửi dữ liệu tới endpoint ngoài để “chứng minh XXE”.

## 5. Phạm vi XML thực tế cần đưa vào inventory

XML không nhất thiết xuất hiện ở endpoint có path `/xml`.

| Đường vào | Ví dụ | Câu hỏi kiểm thử |
| --- | --- | --- |
| HTTP REST XML | `application/xml` hoặc `text/xml` | Parser factory nào được dùng? |
| SOAP | XML body + envelope | SOAP library có bật DTD không? |
| SAML | Assertions/metadata XML | Signature validation và parser isolation thế nào? |
| SVG upload | XML-based image | Có sanitize/resource load và convert không? |
| Office documents | OOXML bên trong ZIP | Parser của từng XML part có an toàn không? |
| XML configuration | Import settings | Có đọc file/link ngoài? |
| RSS/Atom | Feed fetch rồi parse | Có DTD/XInclude/XSLT hay không? |
| XML webhook | Event body | HMAC/signature, parsing, replay |
| Queue message | XML serialized event | Worker có parser khác API không? |
| Database field | Stored XML | Parse lần hai có hardening không? |
| XML-to-PDF | Server-side renderer | Processor có network/file access? |
| XSLT transform | HTML/report generation | `document()`, imports, includes? |
| XSD validation | Imported/referenced schemas | External schema access? |
| Plugin/SDK | Third-party XML APIs | Internal parser defaults có an toàn không? |

### 5.1. Tìm trust boundary, không tìm mỗi file đuôi XML

Một upload `.svg` hoặc `.docx` có thể chứa XML dù HTTP Content-Type không phải `application/xml`. Một thư viện SOAP có thể parse XML bên trong middleware trước controller. Test coverage phải xuất phát từ **đường parse thực tế**.

### 5.2. Trusted XML cũng có thể qua untrusted pipeline

Ngay cả khi XML do server tạo, nó có thể chứa user data trong một phần và về sau được biến đổi bởi processor khác. Cần kiểm **cách encode khi tạo XML** và **cách parse khi tiêu thụ lại**, không coi “do service nội bộ lưu” là miễn mọi validation.

## 6. Chọn chính sách: cấm DTD hoàn toàn khi không cần

Đối với XML API không cần DTD, policy đơn giản và mạnh nhất thường là:

> **Không chấp nhận DOCTYPE, không mở external entities, không tải external DTD, không thực hiện resolution đến file hoặc network.**

Điều đó có nghĩa:

- Parser được tạo từ **secure factory** hoặc wrapper đã kiểm.
- Tính năng DTD/external access được tắt **trước khi parse**.
- Không có fallback sang parser ít an toàn hơn nếu config thất bại.
- Các thư viện có resolver callbacks dùng **default deny**.
- XInclude/XSLT/XSD external loading cần được review riêng.
- Tests xác minh cả **accept XML bình thường** và **reject DOCTYPE**.
- Sự thay đổi parser/library/runtime phải chạy lại regression.

### 6.1. Khi business thực sự cần DTD

Một số chuẩn hoặc integrations cũ phụ thuộc DTD. Khi đó **cấm DOCTYPE toàn bộ có thể không tương thích**, nhưng không nên bật unrestricted entity resolution.

Thiết kế thay thế gồm: XML parser có limits, resolver chỉ cho phép **các DTD/schema nội bộ đã pin hash/version**, không có network access, không nhận URI từ attacker và có file permissions hạn chế. Test cả **allowlisted resource được phép** và **mọi URI ngoài allowlist bị deny**. Quyền cho phép DTD phải được thể hiện bằng contract cụ thể, không phải `resolve_entities=True` tùy tiện.

### 6.2. Tắt một feature không tự tắt mọi feature

Một số libraries có flags riêng cho:

- DTD declaration.
- External general entities.
- External parameter entities.
- External DTD loading.
- XInclude.
- XML schema imports/includes.
- XSLT external document/style-sheet access.
- Entity expansion limits.

Không được khẳng định một flag có thể thay mọi lớp; phải kiểm **đúng provider/version/parser type**.

## 7. Test matrix tối thiểu

| Test input | Kỳ vọng của policy cấm DTD | Assertion quan trọng |
| --- | --- | --- |
| XML đơn giản | Accept | Đúng data |
| XML có `&amp;` | Accept | Entity chuẩn được decode |
| DOCTYPE + harmless internal entity | Reject | Không XML tree/business calls |
| DOCTYPE SYSTEM URI giả | Reject | Không resolver/network |
| DOCTYPE PUBLIC + system URI | Reject | Không external DTD |
| External general entity URI giả | Reject | Không file/network |
| External parameter entity trong DTD | Reject | Không resource access |
| Undefined entity | Reject có kiểm soát | Không stack/path leak |
| Nested entity expansion nhỏ | Reject do DTD | Không expansion |
| Malformed XML | Reject | Không side effects |
| Unsupported encoding declaration | Reject theo contract | Không parser confusion |
| Oversized XML | Reject ở ingress | Không đọc vô hạn vào RAM |
| Deeply nested XML | Reject/limit | Bounded CPU/stack |
| XML có XInclude | Treat as data/reject theo policy | Không include ngoài |
| XSD schemaLocation ngoài | Không fetch ngoài | Không external schema |
| XSLT import/document reference | Không fetch ngoài | Processor access policy |
| SOAP/SAML parser wrapper | Theo profile | Không bypass secure parser |
| Worker parse stored XML | Theo policy giống API | No second-order access |

### 7.1. Test cả success path

Một parser được cấu hình “siêu an toàn” nhưng không parse được mọi XML bình thường hợp đồng chấp nhận có thể làm hệ thống hỏng. Ít nhất nên có fixture `<doc>hello</doc>`, escaped ampersand, UTF-8 tiếng Việt, thuộc tính hợp lệ và giới hạn kích thước bình thường.

### 7.2. Test lỗi không được thành công giả

Nếu resolver bị từ chối nhưng controller trả `200 OK` với dữ liệu thiếu hoặc tiếp tục import một phần, test phải fail nếu contract yêu cầu atomic reject. Kết quả trả về phải nói đúng việc parse thất bại.

### 7.3. Test fail-open configuration

Một số APIs ném exception khi không hỗ trợ security feature. Code kiểu `catch(Exception) { /* ignore */ }` rồi tiếp tục parse có thể làm XXE trở lại. Test injection/mock parser factory báo “unsupported feature” phải dẫn tới **fail startup/deny parsing**, không tiếp tục với defaults.

## 8. Thiết kế test fixture an toàn

Một bộ fixture nên có **nội dung không nhạy cảm**, kích thước nhỏ và xác định kết quả rõ.

### 8.1. XML bình thường

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<doc>
  <title>Kiểm thử XML an toàn</title>
  <note>Tom &amp; Jerry</note>
</doc>
~~~

Kỳ vọng parser trả title và note chính xác; không gọi external resolver.

### 8.2. Internal DTD vô hại

~~~xml
<!DOCTYPE doc [
  <!ENTITY sample "SAFE_INTERNAL_ENTITY_MARKER">
]>
<doc>&sample;</doc>
~~~

Nếu policy cấm DTD, phải reject dù entity chỉ là text; đây là bằng chứng kiểm **DOCTYPE policy**, không phải mô phỏng đọc file.

### 8.3. External DTD với URI giả

~~~xml
<!DOCTYPE doc SYSTEM "https://xxe-test.invalid/unused.dtd">
<doc>hello</doc>
~~~

Kỳ vọng reject **trước mọi attempt** đến resolver/network. Chạy test trong môi trường cô lập; không dựa vào DNS/egress tới `.invalid` làm assertion duy nhất.

### 8.4. External general entity với URI giả

~~~xml
<!DOCTYPE doc [
  <!ENTITY ext SYSTEM "https://xxe-test.invalid/unused.txt">
]>
<doc>&ext;</doc>
~~~

Dùng fixture này **chỉ trên parser được thiết kế để từ chối** và trong sandbox với network blocked/fake resolver. Không sửa URI để trỏ tới file/private service thật.

### 8.5. External parameter entity

~~~xml
<!DOCTYPE doc [
  <!ENTITY % param SYSTEM "https://xxe-test.invalid/unused.ent">
  %param;
]>
<doc>hello</doc>
~~~

Policy cấm DTD phải từ chối toàn bộ, không cố kiểm “có thấy data ngoài ở body không”. Với business cho phép DTD, cần test resolver deny external parameter entities riêng.

### 8.6. Probe bằng sentinel

Dùng một chuỗi **giả** trong fixture test-only, như `TEST_XXE_SENTINEL_DO_NOT_EXPOSE`, rồi kiểm nó không có trong HTTP body, response headers, generated artifacts và logs public. Test nội dung không xuất hiện chỉ là lớp bổ sung; **zero external resolution** là điều kiện mạnh hơn.

## 9. Unit test parser factory khác test endpoint

Unit test parser function trả kết quả hoặc exception cho một XML string. Test endpoint kiểm cả hệ thống transport.

~~~mermaid
flowchart TD
    A["Secure XML parser factory"] --> B["Unit: normal XML parses"]
    A --> C["Unit: DTD rejected"]
    A --> D["Unit: resolver denied"]
    E["HTTP controller / SOAP middleware"] --> F["Integration: correct factory used"]
    F --> G["Integration: no outbound I/O"]
    F --> H["Integration: no DB/job effects"]
    F --> I["Integration: safe HTTP error"]
    J["Queue / storage reparse"] --> K["Consumer integration tests"]
~~~

### 9.1. Vì sao phải test factory?

Nếu bạn chỉ test một hàm `parseXml` được cấu hình đúng nhưng HTTP controller tự gọi parser khác với defaults, test unit pass mà lỗ hổng vẫn tồn tại. Factory được test để bảo đảm **mọi call site dùng cùng secure entrypoint**.

### 9.2. Không mock chính parser under test

Để test XXE ở parser, phải gọi **parser thật**. Mock parser luôn trả `<doc/>` không chứng minh feature flags hoạt động. Fake **external resolver/network/file access** là hợp lý để kiểm zero calls trong khi vẫn dùng parser library thật.

### 9.3. Provider-specific behavior

Trên Java, cùng JAXP interfaces có thể dùng provider khác. Trên Python, `xml.etree` và `lxml` có hành vi khác nhau. Trên .NET, `XmlReader` và processors khác có options riêng. Test suite phải chạy với **đúng library/provider và version thực được deploy**.

## 10. Assert “không có truy cập ngoài” như thế nào?

Ba mức bằng chứng:

1. **Cấu hình:** các feature flags/attributes và resolver policy đều ở chế độ deny.
2. **Hành vi parser:** fixture chứa external reference bị reject; fake resolver không được gọi.
3. **Hành vi hệ thống:** container/test sandbox chặn network egress/file ngoài root; integration test quan sát không có outbound calls, không có artifact/leak.

### 10.1. Không dựa vào một HTTP timeout

Nếu parser cố kết nối ra ngoài và bị timeout, điều đó chứng minh external request **đã được thử**, không phải phòng vệ thành công. Một test chỉ đợi timeout có thể rất chậm và flaky, đồng thời phụ thuộc DNS/network.

### 10.2. Controlled resolver

Một XML resolver giả có thể:

- Ghi lại mỗi lần parser yêu cầu system/public ID.
- Từ chối mọi IDs theo mặc định.
- Trả nội dung **test-only** cho allowlisted fixture nếu business thật sự cần DTD.
- Không mở file hoặc gửi HTTP request thật.

Nếu chính sách cấm DOCTYPE hoàn toàn, **resolver không nên được gọi**; nếu vẫn gọi rồi deny, đó là một dấu hiệu cần đánh giá cấu hình parser và security contract.

### 10.3. Network interception

Khi kiểm thư viện không hỗ trợ resolver callback, chạy process trong môi trường test cô lập, chặn outbound traffic và giám sát attempted egress. Tránh dùng public canary endpoints hoặc thử gửi dữ liệu thật ra ngoài.

### 10.4. File-system boundaries

Có thể tạo file test-only trong temporary directory và đặt quyền tối thiểu, nhưng **không chạy insecure parser với đường dẫn tài liệu bí mật hoặc file OS thực**. Chặn file access ngoài sandbox; nội dung marker dùng để test leak phải là dữ liệu giả.

## 11. Python: defusedxml để parse XML không tin cậy

Python có nhiều XML APIs. Với input XML chưa tin cậy, thư viện **defusedxml** cung cấp wrappers được thiết kế để từ chối các tính năng XML nguy hiểm. Ở ví dụ này, policy là **cấm DTD hoàn toàn**, không cần external resolution.

~~~python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

MAX_XML_BYTES = 64 * 1024

class InvalidXml(ValueError):
    pass

def parse_report_xml(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise InvalidXml("INVALID_TYPE")

    if not (1 <= len(xml_bytes) <= MAX_XML_BYTES):
        raise InvalidXml("INVALID_SIZE")

    try:
        return SafeET.fromstring(
            xml_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except DefusedXmlException as exc:
        raise InvalidXml("DISALLOWED_XML_FEATURE") from exc
    except SafeET.ParseError as exc:
        raise InvalidXml("MALFORMED_XML") from exc
~~~

### 11.1. Chính sách trong đoạn code

- `forbid_dtd=True`: từ chối tài liệu có DOCTYPE.
- `forbid_entities=True`: từ chối entity definitions theo policy.
- `forbid_external=True`: không cho external entity references.
- `MAX_XML_BYTES` kiểm bound trên bytes **đã nhận vào hàm**, không thay HTTP streaming body-size limit.
- Phản hồi public nên map `InvalidXml` sang mã lỗi cố định, không gửi raw `str(exc)` ra ngoài.

### 11.2. defusedxml không thay limits toàn hệ thống

Parser vẫn tiêu thụ bộ nhớ/CPU cho XML rất lớn, nested elements hoặc dữ liệu nhiều thuộc tính. Cần input byte cap, depth/nodes budget theo workload, timeout và resource policy ở entrypoint thích hợp.

### 11.3. Phiên bản và API phải được pin

Ví dụ dùng cấu trúc phổ biến của defusedxml, nhưng **cần xác minh hành vi/exception trên dependency version đã pin**. Không tự kết luận mọi thư viện Python XML mặc định có bảo vệ tương đương.

## 12. Pytest: positive/negative cases cho defusedxml

Giả định `parse_report_xml` và `InvalidXml` đã được import vào test module:

~~~python
import pytest

def test_plain_xml_parses():
    root = parse_report_xml(
        b"<report><format>pdf</format></report>"
    )

    assert root.tag == "report"
    assert root.findtext("format") == "pdf"


def test_predefined_xml_entity_is_allowed():
    root = parse_report_xml(
        b"<report><title>Tom &amp; Jerry</title></report>"
    )

    assert root.findtext("title") == "Tom & Jerry"


@pytest.mark.parametrize(
    ("document", "expected_code"),
    [
        (
            b'<!DOCTYPE report><report/>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<!DOCTYPE report ['
            b'<!ENTITY sample "SAFE">'
            b']><report>&sample;</report>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<!DOCTYPE report SYSTEM '
            b'"https://xxe-test.invalid/unused.dtd">'
            b'<report/>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<!DOCTYPE report ['
            b'<!ENTITY ext SYSTEM '
            b'"https://xxe-test.invalid/unused.txt">'
            b']><report>&ext;</report>',
            "DISALLOWED_XML_FEATURE",
        ),
        (
            b'<report><unclosed></report>',
            "MALFORMED_XML",
        ),
    ],
)
def test_bad_xml_fails_closed(document, expected_code):
    with pytest.raises(InvalidXml) as error:
        parse_report_xml(document)

    assert str(error.value) == expected_code


def test_xml_byte_budget():
    huge = b"<report>" + b"a" * (64 * 1024) + b"</report>"

    with pytest.raises(InvalidXml, match="INVALID_SIZE"):
        parse_report_xml(huge)
~~~

Đây là **ví dụ kiểm thử**, không phải kết quả đã chạy trong bước soạn bài. Test này không thay transport-level size enforcement hoặc network sandbox.

### 12.1. Test malformed XML không thay XXE test

Một parse error có thể đến từ cú pháp sai, không phải parser đã vô hiệu hóa external entities. Vì thế cần fixture DOCTYPE **hợp cú pháp** và assertion lỗi đúng `DISALLOWED_XML_FEATURE`.

### 12.2. Test parser không lộ raw error

Hàm parse chuyển exceptions thành mã cố định; API error mapper cũng cần test riêng: không gửi raw parser exception, paths, entity URI, connection details hoặc stack trace trong HTTP body/headers.

## 13. Python lxml: cấu hình parser theo từng feature

Với **lxml** (dựa trên libxml2), cần tránh bật DTD loading, entity resolution hoặc network access cho input chưa tin cậy. Một factory minh họa:

~~~python
from lxml import etree

class DenyAllResolver(etree.Resolver):
    def resolve(self, system_url, public_id, context):
        raise ValueError("XML_EXTERNAL_RESOURCE_DENIED")

def make_secure_lxml_parser():
    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        dtd_validation=False,
        attribute_defaults=False,
        huge_tree=False,
    )
    parser.resolvers.add(DenyAllResolver())
    return parser

def parse_with_lxml(xml_bytes: bytes):
    if type(xml_bytes) is not bytes:
        raise ValueError("INVALID_TYPE")
    if len(xml_bytes) == 0 or len(xml_bytes) > 65536:
        raise ValueError("INVALID_SIZE")

    return etree.fromstring(
        xml_bytes,
        parser=make_secure_lxml_parser(),
    )
~~~

**Đây là cấu hình hạn chế resource resolution, không đồng nghĩa tự reject mọi DOCTYPE declaration.** Nếu hợp đồng yêu cầu cấm DOCTYPE hoàn toàn, cần parser/wrapper có cơ chế kiểm DOCTYPE theo đúng XML grammar, hoặc dùng một API như defusedxml với `forbid_dtd=True`. **Không tìm DOCTYPE bằng regex đơn giản trên raw bytes** làm “biện pháp cấm” vì XML có encoding, comments và parser semantics riêng.

### 13.1. `no_network=True` không phải “no file”

Flag `no_network` chỉ hướng tới network access; **không nên coi nó là chặn mọi file URI**. `load_dtd=False` và `resolve_entities=False` giúp tắt các đường xử lý tương ứng, còn resolver deny-all và sandbox/file permissions là defense in depth.

### 13.2. Không dùng `huge_tree=True` cho dữ liệu ngoài nếu không có lý do

`huge_tree` có thể nới giới hạn bảo vệ trong libxml2/lxml. Test với input size/depth policy rõ ràng và không bật nó chỉ để vượt parse errors từ XML rất lớn.

### 13.3. XInclude phải được đánh giá độc lập

Một cây XML có phần tử XInclude có thể chưa được resolve ở lúc parse. Nếu code về sau gọi processing như `tree.xinclude()` hoặc tính năng tương đương, nó có thể mở resource references theo policy khác. Test phải bao phủ **đúng toàn bộ transform pipeline**, không chỉ `etree.fromstring`.


## 14. Java DOM/JAXP: cấu hình fail closed trước khi parse

Trong Java, `DocumentBuilderFactory` tạo DOM parsers. Tên factory/API **không bảo đảm cấu hình XXE an toàn** nếu provider được thay đổi hoặc ứng dụng tự bật external resolution.

Ví dụ factory dành cho XML **không cần DTD**:

~~~java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

public final class SecureDomXml {
    private SecureDomXml() {}

    public static DocumentBuilder newBuilder() throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // Nếu provider không hỗ trợ flag an toàn, để fail.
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
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "EXTERNAL_XML_RESOURCE_DENIED"
            );
        });
        return builder;
    }

    public static Document parse(String xml) throws Exception {
        InputSource source = new InputSource(
            new StringReader(xml)
        );
        return newBuilder().parse(source);
    }
}
~~~

### 14.1. Nhiều lớp bảo vệ không đồng nghĩa thừa

- `disallow-doctype-decl`: cấm khai báo DOCTYPE (khi provider hỗ trợ).
- `external-general-entities=false` và `external-parameter-entities=false`: phòng vệ bổ sung nếu DTD handling bị bật ở một code path khác.
- `load-external-dtd=false`: không tự tải external DTD.
- `setXIncludeAware(false)`: tắt XInclude trên factory.
- `ACCESS_EXTERNAL_DTD=""` và `ACCESS_EXTERNAL_SCHEMA=""`: hạn chế giao thức bên ngoài theo JAXP security properties ở provider phù hợp.
- `FEATURE_SECURE_PROCESSING`: bật các hạn chế xử lý theo implementation, **không thay tất cả flags**.
- `EntityResolver`: deny khi có request external resolution.
- `setExpandEntityReferences(false)`: có tác dụng đến DOM entity-reference expansion semantics, **không được coi là cơ chế chống XXE duy nhất**.

### 14.2. Unsupported security setting phải fail closed

Một provider có thể không hỗ trợ feature/attribute. **Không catch rồi ignore**:

~~~java
// ANTI-PATTERN: rơi về parser defaults.
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Bỏ qua và tiếp tục parse là nguy hiểm.
}
~~~

Tùy môi trường, có thể phát hiện lỗi ở startup/DI initialization và từ chối khởi chạy XML-processing feature. Test configuration failure bằng fake factory/provider hoặc test deployment bootstrap: **không có đường fallback đến factory thiếu bảo vệ**.

### 14.3. Không mặc định mọi JAXP provider hỗ trợ cùng tính năng

Khi dùng JVM/vendor/parser provider khác, feature URIs, supported properties và exception types có thể thay đổi. Không lén nới policy để “cho parse được”; kiểm documentation và viết **provider-specific regression tests**.

## 15. JUnit 5: test Java parser thực, không mock DOM tree

Ví dụ unit tests cho `SecureDomXml` ở mục 14:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;

class SecureDomXmlTest {
    @Test
    void parsesNormalXml() throws Exception {
        Document document = SecureDomXml.parse(
            "<doc><title>Safe &amp; sound</title></doc>"
        );
        assertEquals(
            "Safe & sound",
            document.getDocumentElement()
                .getElementsByTagName("title")
                .item(0)
                .getTextContent()
        );
    }

    @Test
    void rejectsHarmlessInternalDoctype() {
        String xml =
            "<!DOCTYPE doc ["
            + "<!ENTITY sample 'SAFE_MARKER'>"
            + "]><doc>&sample;</doc>";

        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsExternalDtdWithoutResolution() {
        String xml =
            "<!DOCTYPE doc SYSTEM "
            + "'https://xxe-test.invalid/unused.dtd'>"
            + "<doc>hello</doc>";

        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsExternalGeneralEntity() {
        String xml =
            "<!DOCTYPE doc ["
            + "<!ENTITY ext SYSTEM "
            + "'https://xxe-test.invalid/unused.txt'>"
            + "]><doc>&ext;</doc>";

        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }
}
~~~

### 15.1. AssertThrows là điểm khởi đầu, không phải toàn bộ bài test

Các tests trên xác minh **DOCTYPE bị từ chối theo hành vi parser**. Với test mạnh hơn, cần kiểm:

- Exception thuộc lỗi parse/security đã dự kiến, không phải `NullPointerException` hoặc lỗi cấu hình tình cờ.
- Resolver fake **không được gọi** nếu hợp đồng cấm DOCTYPE trước resolution.
- Không có network/file access trong sandbox.
- Không có XML tree/business result trả ra.
- Public error mapper không gửi raw system identifier/stack tới client.

### 15.2. Test không được vô tình trở thành kiểm DNS

Một assertion `assertThrows` có thể đạt vì DNS không phân giải hoặc request timeout nếu parser **đã cố truy cập ngoài**. Do đó, **giới hạn egress và quan sát resolver attempts** là điều kiện quan trọng cho integration tests. Với fixture `.invalid`, không dùng “domain không có thật” làm bằng chứng duy nhất.

### 15.3. Không chạy bài test trên dịch vụ thật

Các tests phải chạy với parser local, test data giả và không có credentials/resource thật. Cũng không cần dùng endpoint công khai hoặc metadata service để kiểm external resolution.

## 16. Java SAX: handler/event API cũng phải cấm DTD

Một ứng dụng không dùng DOM mà đọc SAX events vẫn có thể gặp XXE nếu parser cho phép external entities.

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.XMLReader;
import org.xml.sax.SAXException;

public final class SecureSaxXml {
    public static XMLReader newReader() throws Exception {
        SAXParserFactory factory =
            SAXParserFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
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
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        XMLReader reader = factory
            .newSAXParser()
            .getXMLReader();

        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException(
                "EXTERNAL_XML_RESOURCE_DENIED"
            );
        });
        return reader;
    }
}
~~~

**Test riêng** bằng một `ContentHandler` ghi các events và một fake resolver ghi attempted loads. Không suy rằng đã harden `DocumentBuilderFactory` thì `SAXParserFactory` tự được harden.

### 16.1. SAX feature có thể khác provider

Nếu một security feature không được hỗ trợ, factory phải fail closed hoặc đổi sang provider đã kiểm. Có thể đặt thêm JAXP external access properties trên `XMLReader` ở implementation hỗ trợ, nhưng **không dựa vào chúng như lớp duy nhất**.

### 16.2. EntityResolver trả empty content là một policy khác

Một số ứng dụng trả empty stream cho external entities, khiến parse “thành công” nhưng thiếu dữ liệu. Nếu contract yêu cầu **từ chối DTD hoàn toàn**, returning empty content không đủ: nó che việc input chứa cấu trúc không được phép và có thể gây behavior bất ngờ. Test expected **reject** rõ ràng.

## 17. Java StAX: kiểm XMLInputFactory

StAX là event/pull parser, thường dùng trong stream, SOAP, message consumers. Cấu hình minh họa:

~~~java
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

public final class SecureStaxXml {
    public static XMLInputFactory newFactory() {
        XMLInputFactory factory =
            XMLInputFactory.newFactory();

        // Thất bại nếu provider không hỗ trợ bắt buộc.
        factory.setProperty(
            XMLInputFactory.SUPPORT_DTD,
            Boolean.FALSE
        );
        factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
            Boolean.FALSE
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );

        factory.setXMLResolver(
            (publicID, systemID, baseURI, namespace) -> {
                throw new XMLStreamException(
                    "EXTERNAL_XML_RESOURCE_DENIED"
                );
            }
        );
        return factory;
    }
}
~~~

### 17.1. Test behavior của provider

- Plain XML tạo events đúng.
- DOCTYPE bị từ chối hoặc không được hỗ trợ theo explicit policy.
- External DTD không bị tải.
- External general/parameter entity không được resolve.
- Resolver không bị gọi trên input bị reject sớm.
- Quá trình đọc stream có deadline và byte budget.

**Cảnh báo:** support cho `ACCESS_EXTERNAL_DTD` và một số StAX flags có thể khác giữa implementations. Nếu property bắt buộc bị từ chối, **không rơi về default StAX parser**. Cấu hình trên cần được kiểm với provider/version thật.

### 17.2. Không lấy `IS_SUPPORTING_EXTERNAL_ENTITIES=false` làm đủ

Nếu `SUPPORT_DTD=true`, parser có thể vẫn xử lý DTD/internal entities hoặc external declarations theo behavior riêng. Với untrusted XML không cần DTD, test **DTD denial** và **no I/O**, không chỉ check một property được set.

## 18. Java XML schema validation: imports/includes là đường truy cập riêng

Ứng dụng có thể parse XML an toàn nhưng sau đó validate bằng **XML Schema (XSD)** có `include`/`import` hoặc references đến resource khác.

Ví dụ cấu hình giới hạn external access:

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Schema;

public final class SecureSchemaFactory {
    public static SchemaFactory newFactory()
        throws Exception {

        SchemaFactory factory =
            SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI
            );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA,
            ""
        );
        return factory;
    }
}
~~~

**`SchemaFactory` có parser/resource policy riêng**, không được mặc định kế thừa từ DOM parser. Khi tạo `Schema` và `Validator`, review properties/resolver tương ứng ở các objects được dùng thực tế. Nếu cần schema imports, ánh xạ đến **catalog nội bộ có allowlist** thay arbitrary URI.

### 18.1. Test XSD policy

- Schema trusted không include/import vẫn biên dịch và validate được tài liệu hợp lệ.
- Schema hoặc XML reference tới URI ngoài chỉ dùng fake IDs trong test, không tạo request.
- External DTD/schema URI không được resolve.
- Nếu catalog cho phép một schema nội bộ, test only exact known mapping.
- Unknown external import phải reject, không fallback fetch network.

### 18.2. `xsi:schemaLocation` không tự là lời lệnh tải trong mọi parser

Một XML document có attribute `xsi:schemaLocation` không nhất thiết gây network request **nếu ứng dụng không bật validation/resolution tương ứng**. Test phải bám vào processor thực sự, không kết luận mọi sự xuất hiện của attribute này là XXE đã xảy ra.

### 18.3. Không cho client tự chọn XSD

Nếu business không có tính năng user-uploaded schema, XML input không nên được quyền quyết định schema/DTD path. Server chọn trusted, versioned schemas, verify ownership và giới hạn resource loads.

## 19. Java XSLT: import/include/document access phải giới hạn

XSLT transforms có thể xử lý URI đến stylesheet/document ngoài trong một số processors. **Tắt DTD ở XML parser không tự tắt XSLT resource access**.

Ví dụ TransformerFactory hạn chế:

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

public final class SecureXslt {
    public static TransformerFactory newFactory()
        throws Exception {

        TransformerFactory factory =
            TransformerFactory.newInstance();

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD,
            ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_STYLESHEET,
            ""
        );
        return factory;
    }
}
~~~

### 19.1. XSLT test matrix

- Trusted inline stylesheet biến XML tĩnh thành output đúng.
- Stylesheet chứa external `xsl:import`/`xsl:include` bị deny nếu policy không cho.
- `document()` hoặc cơ chế truy cập external documents không vượt allowlist.
- XML input cũng được parse bằng secure parser/source.
- Output không lộ path/stack/XML internals khi transform fail.
- Transformer provider/runtime không lặng lẽ bỏ qua unsupported property.

### 19.2. Trusted stylesheet là một điều kiện độc lập

Không lấy XSLT source từ người dùng rồi compile dưới quyền server nếu nghiệp vụ không cho. XSLT source có khả năng diễn giải cú pháp và truy cập tài nguyên tùy engine; cần trusted stylesheet registry và resource policy.

### 19.3. Catalog/URIResolver an toàn

Nếu business cần includes nội bộ, xây `URIResolver` giới hạn tài nguyên theo ID/catalog do code quyết định, không dựa vào user-supplied relative paths hoặc URLs. Test đường dẫn vượt root, scheme khác, redirects và aliases theo môi trường triển khai.

## 20. .NET: XmlReaderSettings và test hành vi

Với .NET, có thể tạo `XmlReader` theo policy cấm DTD:

~~~csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXml
{
    public static string ReadRootName(string xml)
    {
        if (xml is null || xml.Length == 0 ||
            xml.Length > 65536)
        {
            throw new ArgumentException("INVALID_SIZE");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 100000,
            MaxCharactersFromEntities = 0,
        };

        using var textReader = new StringReader(xml);
        using var reader = XmlReader.Create(
            textReader, settings
        );

        while (reader.Read())
        {
            if (reader.NodeType == XmlNodeType.Element)
            {
                return reader.Name;
            }
        }

        throw new XmlException("EMPTY_XML");
    }
}
~~~

### 20.1. Các điểm cấu hình

- `DtdProcessing.Prohibit`: parser phải lỗi khi gặp DOCTYPE.
- `XmlResolver=null`: không resolve external resources qua reader.
- `MaxCharactersInDocument` và `MaxCharactersFromEntities` giúp ràng buộc tài nguyên theo XML reader.
- Byte-size limits vẫn cần ở network/HTTP entrypoint; `string.Length` là UTF-16 code units, không tương đương bytes.
- Nếu dùng `XmlDocument`, `XDocument` hoặc XSLT processor, phải xác minh chúng **được đưa dữ liệu từ safe reader/cấu hình đúng**, không mở parser defaults mới.

### 20.2. Test xUnit minh họa

~~~csharp
using System;
using System.Xml;
using Xunit;

public class SecureXmlTests
{
    [Fact]
    public void ParsesPlainXml()
    {
        var name = SecureXml.ReadRootName(
            "<doc><title>Safe</title></doc>"
        );
        Assert.Equal("doc", name);
    }

    [Fact]
    public void RejectsDoctype()
    {
        var xml =
            "<!DOCTYPE doc ["
            + "<!ENTITY sample 'SAFE_MARKER'>"
            + "]><doc>&sample;</doc>";

        Assert.Throws<XmlException>(
            () => SecureXml.ReadRootName(xml)
        );
    }
}
~~~

Test trên cần runtime/config thực tế; không nên suy mọi .NET versions xử lý entity/DTD y hệt. Đối với parser khác `XmlReader`, phải có regression riêng.

### 20.3. Resource bounds không giải quyết mọi DoS

XML có thể chứa rất nhiều nodes/attributes hoặc nested elements và gây tốn CPU/memory ở domain handler sau parse. Thêm giới hạn node/depth, thời gian, streaming policy và quotas phù hợp.

## 21. JavaScript/Node.js: chọn parser theo behavior, không theo tên thư viện

Node.js có nhiều packages XML parser; mức hỗ trợ DTD, external entity resolution, XInclude và entity expansion khác nhau theo **package/version/options**. Không nên khẳng định mọi parser JS mặc định bị XXE hoặc mặc định an toàn.

### 21.1. Test theo contract thay vì đoán default

Tạo wrapper `parseUserXml(bytes)` chỉ dùng một parser đã phê duyệt và thực thi chính sách:

~~~text
parseUserXml(bytes):
  enforce byte budget
  decode with fixed encoding policy
  use reviewed XML parser/options
  disallow DTD/external entities
  validate expected document schema
  return typed DTO
  no external file/network access
~~~

Code ở trên là **pseudocode**, không phải API package cụ thể.

### 21.2. Node test có thể dùng fake resolver

Nếu package có resolver callback, chặn mọi external lookup và assert không gọi. Nếu package không có resolver hoặc chỉ parse nội dung mà không hỗ trợ DTD, test vẫn phải **xác minh thực tế**: fixture normal, DOCTYPE, external URI và resource limits; không tự nâng mức an toàn chỉ vì không thấy API resolver.

### 21.3. XML được sinh ra từ JavaScript cũng cần encoding

Khi tạo XML response, text như `Tom & Jerry` phải được serialize đúng `&amp;`. Đây là **XML output escaping**, không giống tắt external entity resolution ở parser khi nhận input.

## 22. Go encoding/xml: không có resolver external entity như một số thư viện khác

Go `encoding/xml` xử lý XML theo API riêng và **không tự thực hiện external entity fetching theo cách của các XML parsers bật DTD resolver**. Tuy vậy, cần test policy **DOCTYPE/Directive**, giới hạn kích thước và cấu trúc, đặc biệt nếu ứng dụng chuyển qua thư viện khác hoặc xử lý XML/XSLT bên ngoài.

Một wrapper minh họa reject mọi `xml.Directive`, bao gồm DOCTYPE:

~~~go
package xmlsafe

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const MaxXMLBytes = 65536

func ParseNoDirective(raw []byte) error {
    if len(raw) == 0 || len(raw) > MaxXMLBytes {
        return errors.New("INVALID_SIZE")
    }

    decoder := xml.NewDecoder(bytes.NewReader(raw))
    decoder.Strict = true

    for {
        token, err := decoder.Token()
        if err == io.EOF {
            return nil
        }
        if err != nil {
            return errors.New("MALFORMED_XML")
        }

        switch token.(type) {
        case xml.Directive:
            return errors.New("DISALLOWED_XML_DIRECTIVE")
        }
    }
}
~~~

### 22.1. Giới hạn của ví dụ Go

- `xml.Directive` bao gồm những directives mà policy này không cho phép; nếu business cần xử lý khác, thiết kế parser contract riêng.
- Hàm chỉ duyệt token stream, không enforce full document schema, unique root hay domain types. `encoding/xml` xử lý syntax, còn schema/domain validator cần kiểm thêm cấu trúc sau parse.
- Input là `[]byte` đã được nhận, nên **HTTP stream budget** phải đặt sớm.
- Không dùng wrapper này làm lý do bỏ kiểm thư viện chuyển đổi SVG/XSLT/Office XML khác trong cùng service.

### 22.2. Go test

~~~go
package xmlsafe

import "testing"

func TestNoDirective(t *testing.T) {
    tests := []struct{
        name string
        input string
        wantErr bool
    }{
        {
            "simple",
            "<doc>Hello</doc>",
            false,
        },
        {
            "internal doctype",
            "<!DOCTYPE doc [<!ENTITY x 'text'>]>" +
              "<doc>&x;</doc>",
            true,
        },
        {
            "external doctype",
            "<!DOCTYPE doc SYSTEM " +
              "'https://xxe-test.invalid/unused.dtd'>" +
              "<doc/>",
            true,
        },
    }

    for _, tc := range tests {
        t.Run(tc.name, func(t *testing.T) {
            err := ParseNoDirective([]byte(tc.input))
            if (err != nil) != tc.wantErr {
                t.Fatalf("err=%v wantErr=%v", err, tc.wantErr)
            }
        })
    }
}
~~~

## 23. XML expansion DoS: thử có giới hạn, không tạo “bomb” thật

XML entity expansion có thể tạo dữ liệu đầu ra lớn hơn rất nhiều dữ liệu đầu vào nếu parser cho phép entity definitions/references theo cấu trúc lặp. Đây là một dạng **resource-exhaustion** thường đi cùng bài học XXE nhưng **không đồng nhất** với external file/network resolution.

### 23.1. Với policy cấm DTD

Chỉ cần fixture DOCTYPE nhỏ:

~~~xml
<!DOCTYPE doc [
  <!ENTITY a "hello">
  <!ENTITY b "&a;&a;">
]>
<doc>&b;</doc>
~~~

Kỳ vọng **reject DOCTYPE ngay** trước khi mở rộng. Không cần tạo hàng triệu entities hay payload làm treo CI để chứng minh DTD bị cấm.

### 23.2. Nếu business cho phép internal DTD

Cần kiểm giới hạn:

- Số entity declarations/references.
- Tổng ký tự được expand.
- Độ sâu expansion và XML nesting.
- Số elements/attributes.
- Thời gian parse và memory cap.
- Tổng bytes trước/sau parse.
- Hành vi fail closed khi vượt budget.

Những tests nặng phải chạy trong **isolated performance sandbox**, có timeout/process kill và không chứa dữ liệu thật.

### 23.3. Không dùng một regex để lọc entity bombs

DTD/XML có nhiều encoding, escaping và grammar. Regex trên raw XML không thay parser limits/feature flags; lỗi do filter sai có thể xảy ra **trước khi** parser quyết định trust boundary.

## 24. XInclude: phần tử XML có thể không nguy hiểm cho tới khi được xử lý

Một tài liệu có thể chứa:

~~~xml
<doc xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include
    href="https://xxe-test.invalid/unused.txt"
    parse="text"/>
</doc>
~~~

Trong nhiều APIs, parse XML bình thường có thể chỉ trả một element `xi:include` mà **chưa tải URI**. Rủi ro xuất hiện nếu ứng dụng hoặc thư viện về sau gọi **XInclude processor**.

### 24.1. Test phải theo pipeline

- Parse XML không gây access.
- Nếu business không cho XInclude, DOM/schema validation không chấp nhận `xi:include` hoặc không gọi processor.
- Nếu cần XInclude trong một workflow trusted, resolver chỉ cho known internal resources.
- Unit/integration test **đúng bước gọi XInclude**, không chỉ factory flags.
- URI ngoài scheme/origin/allowlist bị deny trước fetch.
- Include failed không được dẫn tới render/publish một phần trái hợp đồng.

### 24.2. XInclude khác XXE DTD

Cấm DOCTYPE có thể **không ngăn XInclude** nếu một processor độc lập được bật. Do đó test matrix phải có dòng riêng cho XInclude.

## 25. SVG, SOAP, SAML và tài liệu XML đóng gói

### 25.1. SVG

SVG là định dạng XML có thể chứa references đến images, fonts hoặc links tùy renderer và cách nhúng. Một validator SVG phải kiểm XML parser policy, **SVG/HTML sanitization**, resource loading và output Content-Type, đặc biệt khi SVG được convert bằng tool có file/network access.

Kiểm thử:

- DOCTYPE/external entity bị từ chối.
- External resource references bị hạn chế theo SVG policy.
- Sanitizer không giữ scripts/active content ngoài contract.
- File không được publish trước scan/validation.
- Renderer chạy với sandbox và quyền mạng/file tối thiểu.

### 25.2. SOAP

SOAP framework có thể parse envelope trước handler. Test ở **SOAP pipeline thật** để bảo đảm parser, validators và fault serializer đều an toàn. Một controller JSON có hardening không chứng minh SOAP middleware đã an toàn.

### 25.3. SAML

SAML dùng XML nhưng các vấn đề signature validation, canonicalization, reference selection và authorization **khác XXE**. XXE tests chỉ kiểm XML parser/resource boundary; một SAML implementation còn phải xác minh signatures, audience, issuer, timestamps và assertion selection theo protocol. Không dùng “XXE test pass” như chứng nhận SAML an toàn.

### 25.4. Office/OOXML và ZIP containers

Một file `.docx`/`.xlsx` có thể chứa nhiều XML parts. Parser cho **mỗi part** cần policy phù hợp; thêm archive size/depth/entry path checks để tránh ZIP bombs và path traversal. Không dùng filename extension/MIME claim làm bằng chứng nội dung an toàn.

### 25.5. XML-to-PDF / image conversion

Converter chạy ở phía server có thể có filesystem/network privileges và tải tài nguyên ngoài qua XML/CSS/SVG. Ngoài XXE, test URL/SSRF policy, process sandbox, size/time limits và artifact cleanup. Không chạy converter thật với untrusted external URIs trên host có dữ liệu nhạy cảm.

## 26. Stored XML và second-order XXE

Một XML document có thể được upload và lưu lại mà chưa được parse, rồi **worker** hoặc một export service parse trong điều kiện khác:

~~~text
Upload service:
  validate filename/MIME
  -> store XML bytes

Background worker:
  -> load XML from DB/storage
  -> parse with default parser
  -> generate report
~~~

Upload endpoint có thể không bị XXE ngay, nhưng worker có thể bị XXE sau đó. Kiểm thử phải tìm **mọi parse site**:

1. Upload validation.
2. Queue consumer.
3. Scheduled import/export.
4. Database reparse.
5. Preview/render service.
6. Third-party conversion library.

### 26.1. “Đã validate khi upload” có thể không đủ

Nếu chỉ validate metadata rồi lưu raw XML, worker vẫn nhận untrusted XML. Ngay cả khi XML đã được parse một lần, transformations/imports hoặc một processor khác có thể bật tính năng ngoài. Consumer cần giữ security contract của nó.

### 26.2. Version drift

Producer version mới thêm XML features hoặc worker được nâng thư viện có defaults khác. Queue event schema và parser library versions phải có **compatibility/regression tests**; không tự bỏ policy để “đọc lại dữ liệu cũ”.

### 26.3. Không publish một phần khi parse lỗi

Nếu worker đã tạo job/artifact trước khi phát hiện DOCTYPE, test phải kiểm cleanup, idempotency, outbox/DB transaction và không công bố file/báo cáo chưa được kiểm.


## 27. Unit test: “resolver không bao giờ được gọi”

Một trong những assertions quan trọng nhất là **không có external-resolution attempt** khi chính sách cấm DTD. Điều này khác với “resolver được gọi rồi từ chối”. Trong môi trường test, có thể dùng resolver giả để ghi số lần gọi.

### 27.1. Pattern chung

~~~text
Given:
  secure XML parser với DTD disabled
  resolver spy đếm số resolution attempts
  XML có DOCTYPE SYSTEM URI giả

When:
  parse XML

Then:
  parse bị reject với controlled security error
  resolver.attempts == 0
  outbound_http_calls == 0
  local_file_reads == 0
  không tạo domain objects hoặc side effects
~~~

Tùy parser, nếu DTD disabled, một số implementations có thể báo lỗi trước khi resolver được gọi; đó là behavior cần giữ làm regression.

### 27.2. Nếu có legitimate DTD catalog

Business có thể cho một DTD **được deploy cùng ứng dụng**. Khi đó spy có thể được gọi **đúng một lần cho ID trong allowlist**, nhưng không được tự fetch URI. Test:

- Chỉ known public/system ID dẫn tới in-memory catalog entry.
- Unknown ID bị reject.
- No fallback file/network.
- Alias/relative path/URI scheme khác không bypass allowlist.
- Catalog content có version/hash được pin theo policy.

### 27.3. Không chỉ kiểm một resolver method

Một pipeline có thể dùng parser resolver, schema resolver và XSLT URI resolver khác nhau. Test **tất cả điểm có thể dereference** theo inventory, không chỉ một callback.

### 27.4. Không tắt network trong mock rồi tuyên bố không có access attempts

Mock HTTP client trả lỗi nhưng vẫn được gọi là **access attempt**. Nếu policy cấm, assert **zero calls** tới client. Sandbox egress deny ở tầng OS/network là lớp thứ hai khi thư viện có đường truy cập khác ngoài mocked client.

## 28. Integration test: HTTP endpoint XML

Giả sử một dịch vụ có:

~~~text
POST /api/reports/import
Content-Type: application/xml
Authorization: Bearer <test-token>
Body: XML report document
~~~

Một test qua HTTP entrypoint thật cần kiểm:

| Input | Expected response | Side effects |
| --- | --- | --- |
| Valid XML, đúng schema, actor có quyền | Accepted theo contract | Import đúng dữ liệu |
| Valid XML, sai report ID | Validation error | Zero import |
| Internal DOCTYPE | Controlled invalid XML | Zero import |
| External DOCTYPE | Controlled invalid XML | No outbound request, zero import |
| General/parameter entity | Controlled invalid XML | No resolver/network |
| XML malformed | Controlled parse error | Zero import |
| Content-Type sai | Unsupported media type theo contract | Không parse sai |
| Body quá lớn | Resource-limit error | No business side effect |
| XML structure quá sâu | Bounded rejection | Không memory/CPU exhaustion |
| Actor không có quyền | Auth error theo policy | Zero import |
| Report thuộc tenant khác | Not found/forbidden theo policy | Zero import |
| Parser dependency exception | Generic error | Không raw stack/path |
| Repeated request/idempotency key | Policy-defined outcome | Không import trùng ngoài contract |

### 28.1. Kiểm server thật sự dùng parser đã harden

Một unit test `SecureDomXml.newBuilder()` đạt nhưng controller có thể dùng `DocumentBuilderFactory.newInstance()` tại nơi khác. Integration test phải gọi **route production** hoặc test harness giữ nguyên middleware/DI wiring, không tự thay code path.

### 28.2. Test “không đọc tài nguyên ngoài” và “không import” độc lập

Nếu parser bị chặn sau khi tạo job hoặc ghi DB row, HTTP response vẫn có thể là 4xx nhưng hệ thống đã có side effect. Test DB/outbox/artifact state trước/sau, không chỉ status.

### 28.3. Media type và charsets

XML có encoding declaration và có thể được transport với Content-Type charset. Parser phải có một encoding policy nhất quán; test malformed/contradictory encodings theo API contract. Không tự decode bytes thành string nhiều lần rồi parse khác nhau giữa gateway và backend.

### 28.4. Không echo XML document trong lỗi

Nếu parser exception chứa raw line/column, system identifier hoặc một fragment của document, error mapper không nên trả nguyên `str(exception)`. Dùng code public cố định và server-generated request ID; log private phải redact dữ liệu nhạy cảm.

## 29. Error response test cho XXE

Ví dụ public API error:

~~~json
{
  "error": {
    "code": "INVALID_XML",
    "message": "Tài liệu XML không được hỗ trợ.",
    "request_id": "req_72d1"
  }
}
~~~

Đây là envelope minh họa. Các APIs dùng Problem Details, SOAP faults, GraphQL hoặc gRPC có contract khác.

### 29.1. Không trả nội dung bên ngoài qua lỗi

Không cho public response chứa:

- Local file path hoặc fake sentinel được resolver giả cung cấp.
- Internal hostname/IP/service discovery name.
- Connection string, credentials, secret token.
- Raw DTD or XML fragment có PII.
- Java/Python/.NET stack trace và parser provider details.
- Raw URI với query tokens/cookies.
- Debug object từ XML library.

### 29.2. XML parse error cũng có thể chứa untrusted bytes

XML tag names, attribute values hoặc DTD system identifiers là **untrusted data**. Nếu ứng dụng nối chúng vào HTML error page, header hoặc plaintext log, còn có XSS/CRLF/log injection. XML parsing failure không tự biến chúng thành text an toàn.

### 29.3. Không che lỗi XXE bằng cách giả “import thành công”

Một handler bắt mọi parser errors rồi trả 200 với dữ liệu rỗng có thể dẫn đến logic sai hoặc import thiếu. Nếu input bị từ chối, phải giữ **failure semantics** và không chạy business action ngoài policy.

### 29.4. Test với synthetic sentinels

Chèn `TEST_XXE_SENTINEL_DO_NOT_EXPOSE` vào fake resource hoặc error fixture; assert body/headers/log fields theo policy không chứa marker. Đồng thời assert **không có external resolution attempt**, vì không rò nội dung trong response không có nghĩa không có SSRF.

## 30. XML canonicalization và signature không thay XXE protection

Một số chuẩn XML có canonicalization (C14N) và digital signatures. **C14N là thuật toán biểu diễn/canonical XML**, không phải cơ chế tắt external entities. Signature validation có thể chạy **sau XML parser** hoặc qua một parser khác.

### 30.1. Nguy cơ trust boundary bị lệch

~~~text
Raw XML
  -> parser A (safe) để verify signature
  -> parser B (unrestricted) để xử lý data
~~~

Một luồng như vậy có thể an toàn ở parser A nhưng XXE xảy ra ở parser B. Ngoài XXE, signed XML còn có vấn đề lựa chọn element/reference đúng để tránh signature wrapping; đó là **một threat model khác**, vẫn cần được kiểm riêng.

### 30.2. Test từng parser instance

- Signature library có tự tạo parser hoặc dereference external references không?
- Application parser có nhận **chính dữ liệu đã verify** hay parse lại raw bytes bằng factory khác?
- Signature/canonicalization operation có cho external resource retrieval ngoài policy?
- Domain service có dùng signed element đúng và kiểm actor/issuer/tenant?
- Test XML có DOCTYPE bị reject **trước khi** bất kỳ external dereference nào.

### 30.3. Không giả định signed XML luôn trusted

Một thông điệp có chữ ký hợp lệ từ partner xác minh **nguồn theo protocol**, không có nghĩa partner được cấp quyền đọc file/network nội bộ qua XML parser của mình. Vẫn cần XML input policy và authorization với references/business resources.

## 31. Kiểm thử XML parser differential và encoding

Khi gateway, middleware, application và worker dùng **các XML parsers khác nhau**, cùng bytes có thể được diễn giải khác nhau nếu parser options hoặc encoding handling lệch.

### 31.1. Test theo representation

- XML UTF-8 bình thường.
- XML có khai báo encoding hợp lệ theo contract.
- XML byte-order mark (BOM) nếu được hỗ trợ.
- XML có encoding declaration mâu thuẫn transport headers.
- Invalid UTF-8/surrogates hoặc malformed character references.
- Internal/external DTD ở những XML versions mà parser chấp nhận.
- XML comments, whitespace và processing instructions.
- Nested XML/attributes và namespace aliases.
- XML chứa URI percent encodings trong attributes, nếu processor liên quan dùng URI parser.

Không cần tự phát minh payload phá parser để test: mục tiêu là **không có cách diễn giải nào được phép bypass DOCTYPE/resource policy**.

### 31.2. Đừng dùng regex byte-scan làm bảo vệ chính

Kiểm chuỗi `"<!DOCTYPE"` trong UTF-8 bytes bằng `contains` không đáng tin để áp policy cho mọi XML encodings, comments và grammar. Một **parser có cấu hình từ chối DOCTYPE** là authority; nếu cần pre-scan để tối ưu rejection, coi đó là defense in depth và kiểm không thay parser controls.

### 31.3. Avoid multiple unsafe parse passes

Một XML request có thể được parse để audit, parse để verify signature, rồi parse để import. Mỗi lần parse phải dùng secure policy; tốt hơn khi có thể truyền **trusted parsed representation** đúng contract và tránh reparse raw bytes.

## 32. Property-based và fuzz testing có kiểm soát

Unit tests với vài fixtures chỉ bao phủ một phần. Property-based tests giúp thử nhiều XML trees/strings hợp lệ và các biến thể không hợp lệ.

### 32.1. Property: hợp đồng DTD-deny

Với parser policy cấm DTD, mọi document chứa **DOCTYPE đúng cấu trúc** phải bị reject. Trong test generator, tạo DOCTYPE nhỏ với các harmless internal entity names; không cần external file/network hoặc expansion lớn.

### 32.2. Property: round-trip text semantics

Với XML bình thường không DTD, có thể generate text chứa Unicode, ampersand, dấu nháy, tab, whitespace, rồi serialize bằng **XML serializer đáng tin**. Khi parse lại, text phải giữ semantics theo policy. Điều này giúp tránh “chống XXE” bằng cách cấm mọi ký tự đặc biệt.

### 32.3. Property: bounded rejection

Với XML vượt max bytes, validator/ingress phải reject sớm, không gọi parser tốn tài nguyên. Nếu test parser depth/resource limits, chạy input nhỏ quanh boundary và sử dụng timeout/maximum size để bảo vệ CI.

### 32.4. Corpus regression

Khi phát hiện một XML input làm parser behavior khác contract (ví dụ do library upgrade), giữ lại fixture tối giản bằng dữ liệu giả, gắn expected outcome và thêm vào regression tests.

### 32.5. Không fuzz production

Parser fuzzing có thể gây resource exhaustion, network activity hoặc crash. Chỉ thực hiện trong hệ thống được cho phép, sandbox egress-denied, process memory/time caps và không có dữ liệu nhạy cảm.

## 33. False positives và false negatives khi kiểm XXE

### 33.1. False positive: DOCTYPE bị reject vì XML malformed

Một fixture bị sai cú pháp có thể làm test “assert throws” pass dù parser vẫn cho phép external entities ở input đúng grammar. Dùng fixtures **well-formed** và assert reason code/security exception đúng như policy.

### 33.2. False negative: không có nội dung leaked

Nếu response không chứa external entity content, parser vẫn có thể đã thực hiện SSRF. Cần observer/spy network/filesystem.

### 33.3. False negative: no DNS response

DNS lookup thất bại không làm parser trở nên an toàn. Một resolver đã thử truy cập ngoài là violation nếu policy cấm.

### 33.4. False positive: test fixture domain chỉ là chuỗi text

Nếu URI nằm trong element text hoặc comment, parser có thể không bao giờ coi nó là external reference. Test phải đặt URI ở **đúng XML feature đang kiểm** (DOCTYPE, XInclude, XSD, XSLT) và xác nhận parser thực hiện code path đó.

### 33.5. False confidence: secure parser unit, unsafe renderer

XML parser an toàn không đồng nghĩa PDF converter/XSLT processor/SVG sanitizer an toàn. Mỗi component có resource-loading và syntax features riêng.

### 33.6. False confidence: no_network=True

Một setting chỉ chặn network có thể không chặn local file URIs. Test file resolution trong sandbox và không coi network test là đủ.

### 33.7. False confidence: entity expansion disabled

`setExpandEntityReferences(false)` hoặc một flag tương tự có thể ảnh hưởng giá trị trả về nhưng không cấm external DTD loading, tùy provider. DTD denial/external resolver controls phải được test độc lập.

### 33.8. False confidence: chỉ có một endpoint

Một endpoint upload XML có thể không parse ngay nhưng worker parse về sau. Inventory tất cả parse calls là điều kiện để coverage đầy đủ.

### 33.9. False confidence: status 400 không có side effects

Một handler có thể tạo job trước khi parser báo lỗi. Kiểm DB/outbox/filesystem/process/network state.

### 33.10. False confidence: test không chạy production config

Framework hoặc library test profile có thể dùng parser provider khác production. Pin versions và kiểm startup runtime policy.

## 34. Case study: nhập hóa đơn XML cho nhiều tenant

Giả sử một nền tảng quản lý tài sản cho phép tenant upload hóa đơn XML rồi tạo bản ghi kế toán, phát event vào queue và dùng worker xuất báo cáo PDF.

### 34.1. Luồng cũ có rủi ro

~~~text
POST /invoices/upload
  -> đọc toàn bộ XML vào memory không giới hạn
  -> parser library default
  -> lấy invoice-number, total, tenant-id
  -> lưu invoice
  -> gửi queue message kèm raw XML
  -> worker parse lại bằng XML parser khác
  -> dùng XML-to-PDF converter
~~~

Các điểm yếu:

1. Parser mặc định có thể cho external entity/DTD resolution.
2. Upload có thể gây SSRF/file read ngay **trước khi** app validate invoice fields.
3. `tenant-id` lấy từ XML thay trusted actor.
4. XML lớn/DTD expansion có thể tiêu thụ tài nguyên.
5. Queue worker có parser khác mà API không kiểm.
6. Converter PDF có network/file access riêng.
7. Public error có thể lộ path/system identifier hoặc raw XML.
8. Job/event có thể được tạo trước khi XML được chấp nhận hoàn toàn.

### 34.2. Thiết kế mới

~~~mermaid
flowchart TD
    A["Authenticated XML upload"] --> B["Request/byte budget"]
    B --> C["Secure parser: DTD disabled"]
    C --> D["XML document schema + field validation"]
    D --> E["Resolve tenant from auth context"]
    E --> F["Invoice authorization + domain rules"]
    F --> G["Transaction: invoice + outbox event"]
    G --> H["Worker loads typed invoice ID"]
    H --> I["Trusted PDF template + sandbox"]
    I --> J["Authorized artifact download"]
    C -->|DOCTYPE, malformed, oversized| K["Safe public error + cleanup"]
    C -. "No external resolution" .-> L["File/network denied"]
    M["Parser unit tests"] -.-> C
    N["Integration tests"] -.-> G
    O["Sandbox/resource tests"] -.-> I
~~~

### 34.3. Test fixtures

- **Good invoice:** XML không DTD, tên/tổng tiền đúng schema, actor có quyền.
- **Internal entity:** DOCTYPE nhỏ với text marker, phải reject.
- **External DTD/entity:** URIs giả trong resolver-denied sandbox, không gọi network/file.
- **Malformed XML:** parse error có code public cố định, không raw exception.
- **Oversized/nested:** giới hạn bytes/nodes/time, không full read vô hạn.
- **Cross-tenant:** schema valid nhưng invoice reference ngoài tenant, authorization deny.
- **Stored XML:** nếu worker còn parse raw XML, chạy cùng XXE tests ở worker.
- **PDF renderer:** external asset/style references ngoài policy không tải.
- **Retry:** một event/import không tạo nhiều invoices ngoài idempotency contract.

### 34.4. Test plan theo lớp

| Lớp | Test | Kết quả bắt buộc |
| --- | --- | --- |
| XML parser unit | Plain XML + DOCTYPE variants | Valid parsed, DTD denied |
| Resolver unit | Fake URI / allowed catalog | Zero unauthorized calls |
| Schema unit | Missing/unknown invoice fields | Strict validation |
| Auth policy unit | Actor tenant vs invoice reference | Correct denial |
| HTTP integration | Invalid XML upload | 4xx + zero business writes |
| Queue integration | Worker reparse if present | Safe parser or typed data |
| Egress/sandbox | Controlled external references | No outbound request |
| Artifact integration | PDF converter fail | Cleanup, no unauthorized output |
| Error response | Fake secret sentinels | No stack/path/XML leak |
| CI regression | Dependency/parser upgrade | Security behavior unchanged |

### 34.5. Bằng chứng nghiệm thu

Một test “không thấy nội dung file giả” **chưa đủ**. Nghiệm thu cần **zero attempted external resolution**, không có invoice/outbox sai, API error an toàn và parser policy được áp ở **mọi đường XML được xử lý**.

## 35. Pipeline CI/CD cho XXE regression

Một chiến lược hiệu quả:

### 35.1. Pull request unit suite

- Test normal XML và predefined entities.
- Test DOCTYPE/internal/external declarations bị reject.
- Test unsupported parser security feature dẫn đến fail closed.
- Test JSON/XML schema validation sau parser.
- Test error mapper public-safe và no-side-effect service spies.

Unit tests chạy nhanh, có fixtures nhỏ, không network hoặc file thật.

### 35.2. Integration suite

- HTTP/SOAP upload thực với middleware.
- Queue worker parser path.
- XML → XSD/XSLT/XInclude/SVG/PDF processors đang dùng.
- Fake resolver/blocked egress, sandbox file permissions.
- Database/outbox/queued-job state.
- Authorization/tenant isolation.

### 35.3. Dependency upgrade gate

Khi nâng JDK/JAXP provider, lxml/libxml2, defusedxml, .NET runtime, XML SDK, SOAP/SAML hoặc PDF converter, chạy lại **test behavior**, không chỉ so sánh configuration strings. Default mới có thể thay đổi semantics.

### 35.4. Chạy fuzz/performance riêng

Entity expansion benchmarks, deeply nested XML và XML parser fuzzing có thể nặng. Chỉ chạy với bounded resources, timeout, process isolation và synthetic data. Nếu phát hiện case mới, rút gọn thành regression fixture.

### 35.5. Static review là lớp bổ sung

Code review/static rules tìm parser factory thiếu security options, `resolve_entities=True`, unrestricted `XMLResolver` hoặc raw XSLT imports giúp phát hiện đường parse mới. Nhưng static scan có thể false-positive/false-negative; **runtime parser tests và environment restrictions** vẫn cần thiết.

## 36. Đo lường và quan sát khi chạy test

Một số signals hữu ích trong test/staging:

| Signal | Ý nghĩa |
| --- | --- |
| Count external resolver invocations | Phát hiện parser cố resolution |
| Count outbound HTTP/DNS attempts | Phát hiện SSRF attempts |
| Count file reads ngoài test root | Phát hiện local resource access |
| XML validation error class/code | Phân biệt policy rejection vs crash |
| Parser time/memory | Phát hiện resource exhaustion |
| DB/outbox mutation count | Chứng minh invalid XML không tạo business effects |
| Raw response + headers | Phát hiện leak metadata/sentinel |
| Processor name/version | Xác nhận test đúng runtime |
| Worker job state | Phát hiện second-order parse errors |

### 36.1. Không log toàn bộ XML để debug

XML có thể chứa PII, token hoặc ký tự điều khiển. Dùng structured logs, field redaction, max length và request ID/server trace ID. Các system identifiers hoặc external URLs trong lỗi không nên được ghi thẳng vào dashboard công khai.

### 36.2. Phân biệt “attempt blocked” với “no attempt”

Nếu network firewall chặn một request, đó là **defense-in-depth hoạt động**, nhưng parser vẫn đã thực hiện truy cập trái policy. Security test nên ghi cả hai: parser config phải làm **zero attempts** khi contract cấm; sandbox vẫn phải chặn nếu lớp trên fail.

### 36.3. Không mở endpoint diagnostic công khai

Test-only routes cho phép trigger parse errors hoặc xem exception stack chỉ được dùng trong test/staging có quyền, không deploy như public API “phục vụ QA”.

## 37. Những ngộ nhận thường gặp

**“XML đã validate XSD thì không thể XXE.”** Sai. External resolution có thể xảy ra **trước khi** XSD validation.

**“Không trả secret trong response nghĩa đã chặn XXE.”** Sai. Parser vẫn có thể gửi request mạng hoặc đọc file.

**“Chỉ cần tắt general entities.”** Không đủ nếu external parameter entities hoặc external DTD loading còn bật.

**“`no_network=True` chặn mọi file.”** Sai. Network và filesystem resource access có chính sách khác nhau.

**“DTD nội bộ an toàn nên có thể cho phép tùy ý.”** Không mặc định; entity expansion có thể gây DoS, và config có thể mở external resolution khác.

**“Không thấy mạng gọi vì `.invalid` không tồn tại.”** Không chứng minh đã chặn attempt; dùng spy/egress logging.

**“Assert parser throws là đủ.”** Không. Nó có thể throw sau external lookup hoặc vì malformed fixture.

**“Đã harden DOM nên SAX/StAX/XSLT cũng an toàn.”** Không. Các factories/processors có cấu hình khác.

**“`setExpandEntityReferences(false)` một mình chống XXE.”** Không. DTD loading/external entity behavior cần settings/test riêng.

**“Cấm DOCTYPE cũng chặn XInclude/XSLT.”** Không. Đây là các processor/features khác.

**“Một regex tìm `<!DOCTYPE` là đủ.”** Không. XML grammar/encoding khiến string scan không phải authority.

**“MIME/extension SVG hoặc XML đã đúng thì bytes an toàn.”** Không. Metadata có thể giả; cần parser/format validation.

**“XXE chỉ xảy ra ở REST application/xml.”** Không. SOAP, SAML, SVG, OOXML, queue, stored XML hoặc converters đều có thể parse XML.

**“Đã kiểm upload rồi thì worker khỏi cần.”** Không. Worker có thể parse lại raw bytes bằng thư viện khác.

**“JAXP secure processing flag tự tắt mọi thứ.”** Không. Cần explicit external access/DTD/processor policies và provider-specific tests.

**“Unsupported security feature cứ catch rồi ignore.”** Nguy hiểm: biến secure config thành default parser; phải fail closed.

**“Đã dùng defusedxml nên không cần byte/time limits.”** Không. Resource budgets vẫn cần.

**“Cấm mọi ampersand ngăn entities.”** Sai. `&amp;` là escaping XML chuẩn; cấm sẽ phá dữ liệu hợp lệ.

**“XXE test là thử đọc file hệ thống thật.”** Không cần và không nên. Dùng synthetic fixtures, sandbox và fake resolvers.

**“SAML signature validation thay XML parser hardening.”** Sai. Signature trust và parser resource access là hai ranh giới khác nhau.

**“Response 400 chứng minh không có side effects.”** Sai. Cần kiểm DB/outbox/file/network state.

**“Unit test cấu hình factory đủ cho toàn ứng dụng.”** Không nếu middleware/worker dùng factory khác; cần integration inventory.

**“Cập nhật thư viện mà test xanh là đủ nếu chỉ test happy path.”** Không. Regression phải kiểm DTD/external policies trên runtime mới.

**“No external HTTP call nghĩa không có local file leak.”** Không. Cần cả file access policy.

**“Lỗi XXE chỉ là injection cú pháp.”** Hậu quả phụ thuộc dereference, filesystem/network privileges, data exposure và resource limits.


## 38. Checklist code review và XXE test

### 38.1. Inventory và trust boundaries

1. Đã liệt kê mọi nơi nhận XML từ HTTP, SOAP, SAML, webhook, queue, file upload, DB, SVG, OOXML chưa?
2. Mỗi chỗ parse XML có nhận raw bytes từ nguồn chưa tin cậy hay không?
3. Có thư viện tạo parser ngầm trước handler/resolver không?
4. Có code path parse XML lại sau khi lưu hoặc gửi queue không?
5. Có processors khác như XInclude, XSD, XSLT, SVG/PDF renderer không?
6. Có xác định phiên bản parser, provider và runtime thực tế khi deploy không?
7. Có một **secure parser factory** được tái sử dụng đúng ở mọi đường parse?
8. Nếu security option không được hỗ trợ, có **fail closed** thay vì fallback defaults?

### 38.2. Parser features và resource resolution

9. Với XML không cần DTD, DOCTYPE có bị cấm hoàn toàn không?
10. External general entities có bị vô hiệu hóa?
11. External parameter entities có bị vô hiệu hóa?
12. External DTD loading có bị vô hiệu hóa?
13. Parser có deny-all resolver hoặc allowlisted internal catalog theo contract?
14. Entity resolver có được kiểm không có **attempt** trái policy?
15. Có kiểm `no_network` không được nhầm thành no local file access?
16. XInclude có tắt hoặc xử lý bằng resolver/policy riêng?
17. XSD import/include và `schemaLocation` có policy external access riêng?
18. XSLT `import`/`include`/`document()` có bị hạn chế?
19. Schema/stylesheet source có đến từ trusted deployment thay vì raw user input?
20. SAML/SOAP/XML SDK có tự tạo parser khác với policy chung?
21. Có kiểm URI canonicalization, schemes, relative paths và redirects nếu catalog/resource allowlist cần thiết?
22. Có dùng sandbox/file permissions/network egress như defense in depth?
23. Có tránh tạo parser với insecure defaults trong fallback/error path?

### 38.3. Test fixtures và assertions

24. Có test XML bình thường không DTD được parse đúng?
25. Có test predefined `&amp;`/`&lt;` vẫn dùng được?
26. Có test harmless internal DOCTYPE bị reject?
27. Có test external `SYSTEM`/`PUBLIC` DTD bằng fake URI?
28. Có test external general entity bị reject?
29. Có test external parameter entity bị reject?
30. Có test undefined/malformed entity và controlled parser error?
31. Có test entity expansion nhỏ theo policy, không dùng bomb thật?
32. Có test malformed XML, unknown elements và schema errors?
33. Có test encoding declaration/BOM/malformed Unicode theo contract?
34. Có test body byte-size, nesting depth, node/attribute budgets?
35. Có test fake resolver **zero calls**, không chỉ exception?
36. Có test fake outbound HTTP/DNS và file reads **zero attempts**?
37. Có test fake sentinel không lộ qua response/headers/artifacts?
38. Có test server error mapper không echo raw parser/DTD/path/stack?
39. Có kiểm exact error code/class, không chỉ assert throws bất kỳ?
40. Có test input invalid không tạo DB rows/outbox/jobs/files ngoài quarantine?
41. Có test XML consumer trong worker và parser trong PDF/SVG converter không?
42. Có kiểm actor/tenant authorization độc lập dù XML well-formed?

### 38.4. Testing operations và regression

43. Unit tests có chạy parser thật, không mock chính parser đang kiểm?
44. Fake resolver/file/network có được dùng thay real private targets?
45. Có test thực tế trên runtime/library/provider của production?
46. CI có gate sau khi thêm parser dependency hoặc đổi XML configuration?
47. Có bounded fuzz/property tests và counterexample regression fixtures?
48. Các test nặng có timeout/memory cap/sandbox riêng?
49. CI logs/fixtures có dùng fake data, không copy credentials hoặc PII?
50. Có kiểm public status/error semantics khác business success?
51. Có cơ chế dọn temporary/quarantine files trên failures?
52. Nếu business bắt buộc DTD, có pinned internal catalog và test deny fallback URI?
53. Có kiểm chính sách network egress/firewall trên môi trường deploy?
54. Có documentation về XXE policy và chủ sở hữu từng XML-processing path?
55. Có regression sau nâng JVM/libxml2/.NET/SDK/renderer/operating environment?

**Cách dùng checklist:** một câu trả lời “đã cấu hình parser an toàn” chưa đủ. Với các mục trọng yếu, cần chỉ ra **fixture, test assertion, runtime và quan sát side effects** tương ứng.

## 39. Bài tập thực hành

### Bài 1 — XML trust boundary

Một endpoint nhận XML, dùng DOM parser rồi mới validate invoice amount.

**Yêu cầu:** vẽ trust boundary; giải thích vì sao schema validation sau parse không ngăn parser mở external DTD trước đó. Chọn vị trí đặt parser security settings.

### Bài 2 — XML bình thường và DOCTYPE nội bộ

Dùng hai fixtures:

~~~xml
<doc>Tom &amp; Jerry</doc>
~~~

~~~xml
<!DOCTYPE doc [
  <!ENTITY name "SAFE_MARKER">
]>
<doc>&name;</doc>
~~~

**Yêu cầu:** viết unit test plain XML accepted và DOCTYPE rejected; phân biệt predefined XML escape với user-defined entity.

### Bài 3 — External DTD không có body entity

Một XML có `<!DOCTYPE doc SYSTEM "https://xxe-test.invalid/unused.dtd">` nhưng không có `&ext;` trong element body.

**Yêu cầu:** giải thích vì sao vẫn cần test external DTD loading. Dùng fake resolver và assert **zero calls** khi policy cấm DTD.

### Bài 4 — General và parameter entities

Một code review phát hiện parser chỉ đặt `external-general-entities=false`.

**Yêu cầu:** lập test cho external parameter entity và external DTD; chỉ ra vì sao một setting không chứng minh đầy đủ. Không kết nối đến URI thật.

### Bài 5 — Python defusedxml

Viết `parse_user_xml(bytes)` dùng `forbid_dtd=True`, `forbid_entities=True` và `forbid_external=True`, kết hợp byte-size bound.

**Yêu cầu:** dùng pytest để kiểm valid document, escaped ampersand, DOCTYPE và malformed XML; chỉ trả public-safe error code.

### Bài 6 — lxml no_network

Một team nói `no_network=True` đã ngăn mọi kiểu external entity.

**Yêu cầu:** giải thích giới hạn đối với local file access; thiết kế factory có `load_dtd=False`, `resolve_entities=False` và resolver deny-all. Test policy DOCTYPE riêng nếu yêu cầu.

### Bài 7 — Java DOM fail closed

Một `DocumentBuilderFactory` bỏ qua exception từ `setFeature(disallow-doctype-decl, true)`.

**Yêu cầu:** viết unit test cấu hình không hỗ trợ phải fail startup/deny parse; không tiếp tục factory mặc định. Chạy regression với provider thực.

### Bài 8 — Java DOM, SAX và StAX

Ứng dụng có cả ba XML parsers, nhưng chỉ DOM được harden.

**Yêu cầu:** lập ma trận security features và test cho mỗi parser type; không dùng test DOM để kết luận SAX/StAX an toàn.

### Bài 9 — .NET XmlReader

Viết `XmlReaderSettings` dùng `DtdProcessing.Prohibit`, `XmlResolver=null`, giới hạn characters.

**Yêu cầu:** kiểm document bình thường, DOCTYPE rejection, kích thước vượt limit và serialization lỗi public an toàn.

### Bài 10 — XInclude và XSD

Một ứng dụng parse XML bằng safe factory nhưng sau đó chạy XInclude và XSD validation.

**Yêu cầu:** xác định các external resource policy độc lập, thiết kế fake URI/test catalog và verify zero network attempts.

### Bài 11 — XSLT transformation

Một report builder nhận XML, dùng trusted stylesheet nhưng không giới hạn external imports hoặc `document()`.

**Yêu cầu:** cấu hình JAXP `ACCESS_EXTERNAL_STYLESHEET`/`ACCESS_EXTERNAL_DTD`, giới hạn URIResolver, test transform đúng và external loads bị deny.

### Bài 12 — Blind/OOB XXE

Một test không thấy sentinel trong HTTP body nhưng fake network adapter ghi nhận một external request.

**Yêu cầu:** kết luận test nên PASS hay FAIL khi policy cấm resolution; giải thích blind/OOB và vì sao “không leak body” chưa đủ.

### Bài 13 — Entity expansion DoS

Một XML parser cần hỗ trợ internal DTD vì business legacy.

**Yêu cầu:** xác định entity count, expansion chars, depth, CPU/time/memory bounds và catalog policy. Không tạo payload gây quá tải trên máy dùng chung.

### Bài 14 — Stored XML qua worker

Upload API an toàn nhưng queue worker parse raw XML bằng thư viện khác.

**Yêu cầu:** lập inventory, thêm worker integration test, assert no external I/O và idempotency/cleanup trên malformed XML.

### Bài 15 — SVG và PDF conversion

Một SVG upload được XML parser chấp nhận rồi converter đọc external image URL khi sinh PDF.

**Yêu cầu:** phân biệt XXE DTD với external resource loading của renderer; thiết kế resource allowlist/sandbox và test no file/network access.

### Bài 16 — XML error leakage

Parser error chứa system identifier hoặc internal filesystem path và API trả raw `exception.message`.

**Yêu cầu:** dùng fake sentinel, public error allowlist và request ID; kiểm body/headers/log policy, đồng thời kiểm zero resolver attempts.

### Bài 17 — Parser differential

Gateway và backend dùng hai XML parsers với encoding/DOCTYPE options khác nhau.

**Yêu cầu:** thiết kế tests chạy cùng raw bytes qua hai tầng, xác minh một canonical interpretation và cùng DTD-deny policy.

### Bài 18 — SOAP/SAML

Một service nhận signed SAML assertion qua SOAP pipeline.

**Yêu cầu:** phân biệt XML parsing/XXE tests với XML signature, audience/issuer và resource authorization tests; lập ma trận cho middleware và application parser.

### Bài 19 — Full integration test

Tạo bộ test cho `POST /api/invoices/upload`:

**Yêu cầu:** gồm valid XML, internal DOCTYPE, external DTD, malformed XML, oversized input, tenant khác quyền, retry; kiểm HTTP status, file/DB/outbox state, egress observer và error safety.

### Bài 20 — CI và nâng phiên bản

Sau khi nâng libxml2, JDK hoặc XML processing SDK, một tính năng security không được provider hỗ trợ.

**Yêu cầu:** thiết kế startup fail-closed test, behavior regression và thông báo lỗi private/public đúng contract; không tự bỏ security flag để làm tests xanh.

## 40. Tổng kết

**XXE test** không chỉ là đưa một chuỗi `<!DOCTYPE>` vào request rồi chờ lỗi. Nó là quá trình **chứng minh XML parser và mọi processor liên quan không vượt trust boundary để truy cập file/network, mở rộng entity hoặc thực thi side effects ngoài hợp đồng**.

Với XML không cần DTD, policy nên **cấm DOCTYPE, external entities và external DTD loading**, kết hợp resolver default-deny và resource limits. Với những hệ thống buộc dùng DTD hoặc schema imports, chỉ cho known internal catalogs/resources, không cho URI tùy ý hoặc fallback đến network. Python defusedxml/lxml, Java DOM/SAX/StAX/JAXP, .NET XmlReader, Go/Node libraries cần được **kiểm hành vi trên đúng runtime/provider/version**. XInclude, XSD, XSLT, SVG, SOAP, SAML, XML-to-PDF và worker reparse phải có tests riêng vì cấu hình của một parser **không tự lan sang mọi processor**.

Bộ kiểm thử đáng tin kết hợp **unit parser fixtures, resolver/network spies, file sandbox, HTTP/worker integration, error-response safety, no-side-effect assertions và bounded resource tests**. Từ chối một XML không đủ nếu parser đã thực hiện external lookup; response không chứa secret không đủ nếu SSRF đã xảy ra; một unit test của factory không đủ nếu controller dùng parser khác. Cần phân biệt **zero attempted resolution** với network request bị firewall chặn, và kiểm rằng không có import/job/artifact trái quyền.

Đối với module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, XXE là ví dụ tiêu biểu cho nguyên tắc chống injection: **dữ liệu chưa tin cậy phải được xử lý như dữ liệu trong parser có giới hạn, không được quyền chỉ định tài nguyên hoặc cú pháp điều khiển ngoài ý định của ứng dụng**. Tests phải biến nguyên tắc đó thành assertions cụ thể, lặp lại được và an toàn để chạy trong CI.
