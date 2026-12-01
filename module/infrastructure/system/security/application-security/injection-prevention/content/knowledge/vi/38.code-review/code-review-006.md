# Find XML parser: Tìm điểm phân tích XML khi code review bảo mật

## 1. “Find XML parser” là nhiệm vụ gì?

**Find XML parser** là một bước quan trọng trong code review ứng dụng có nhận, lưu, chuyển đổi hoặc đọc tài liệu XML. Reviewer phải xác định **thư viện/API nào thật sự phân tích XML**, cấu hình của parser đó có được thiết lập an toàn hay không, dữ liệu đi vào parser đến từ nguồn tin cậy nào, và kết quả được đưa tiếp sang những **interpreter** nào như XPath, XSLT, XML Schema, SQL hoặc HTML.

Một XML parser không nhất thiết xuất hiện bằng chữ `parseXml` trong controller. Parser có thể nằm sau framework binding, SOAP stack, SAML validation, RSS client, document converter, SVG processor, bộ xử lý metadata hoặc một dependency. Nếu chỉ tìm chuỗi `XMLParser` mà bỏ qua đường gọi gián tiếp, một review “không thấy parser nguy hiểm” có thể bỏ sót **XXE, SSRF, local file access, entity expansion, XML-based injection hoặc resource exhaustion**.

Bài thuộc chương **Code review** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tập trung vào injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; kỹ thuật phòng vệ gồm parameterization, output encoding, validation, kiểm thử và bảo vệ theo ngữ cảnh. Ở đây XML là một **dạng dữ liệu có ngôn ngữ cú pháp riêng**: điều cần review là sự chuyển đổi từ bytes chưa tin cậy thành **tài liệu, entity, external resource, query hoặc lệnh xử lý**.

**Mục tiêu code review không phải “tìm ra nhiều hàm XML nhất” mà là lập được một bản đồ hoàn chỉnh: source → XML parser/config → resolver/transform → business action → output.**

### 1.1. Sau bài học bạn có thể

1. Tìm **parser trực tiếp và parser ẩn bên trong framework/library** trên nhiều ngôn ngữ.
2. Phân loại **DOM, SAX, StAX, pull parser, tree API, serializer, XML Schema và XSLT** theo vai trò.
3. Truy vết XML từ **HTTP, file upload, queue, database, webhook, email và document containers**.
4. Kiểm việc cho phép **DOCTYPE, DTD, external general/parameter entities, entity resolution và network/file access**.
5. Phân biệt **“no network”, “không expand entity” và “không cho external resource”**.
6. Nhận diện những parser được tạo **ở code khác** với nơi parse, hoặc parser **mặc định** được framework tự sinh.
7. Review tác vụ tiếp theo: **XInclude, XSLT, schema imports/includes, XPath/SQL, output rendering**.
8. Đề xuất **test oracle** có thể chứng minh parser không truy cập tệp hoặc network ngoài ý định.
9. Sắp xếp ưu tiên phát hiện theo **data controllability, parser capabilities và execution privileges**.
10. Lập artifact review, regression tests và checklist có thể áp dụng trong pull request.

## 2. Ranh giới tin cậy của XML

XML được thiết kế để biểu diễn tài liệu có **element, attribute, namespace, entity, DTD** và những phần mở rộng như XInclude, XML Schema hoặc XSLT. Parser có thể được cấu hình để đọc thêm nội dung ngoài document hiện tại; vì vậy parsing không luôn là “đọc một string rồi tạo object”.

~~~mermaid
flowchart TD
    A["Untrusted XML: upload, HTTP, queue, partner"] --> B["Transport, size, media type"]
    B --> C["XML parser + security options"]
    C --> D{"Entity / DTD / resource resolution?"}
    D -->|"Không cho phép"| E["XML tree / stream events"]
    D -->|"Cho phép/không rõ"| F["File, network, entities, expansion"]
    E --> G["Schema / XInclude / XSLT / XPath"]
    G --> H["DTO mapping + authorization"]
    H --> I["DB, command, output rendering"]
    F --> J["XXE, SSRF, file disclosure, DoS"]
~~~

### 2.1. Những nguồn không được tự coi là trusted

- Body HTTP với `application/xml`, `text/xml`, multipart file hoặc nội dung có XML nhưng Content-Type khác.
- SOAP request/response, SAML assertions, XML-RPC và webhook.
- RSS/Atom feed, sitemap, SVG, KML, XMP metadata hoặc cấu hình XML.
- Tệp Office Open XML (DOCX/XLSX/PPTX), ODF và những archive chứa XML parts.
- File trên object storage, FTP, shared folder hoặc import từ đối tác.
- Records XML đã lưu trong database, cache, message queue hoặc audit pipeline.
- “Internal service” gửi XML do user gốc đã điều khiển một phần.
- Tài liệu được tạo bởi công cụ AI hoặc extension mà ứng dụng tiếp nhận như XML.

**“Lấy từ database” hoặc “từ service nội bộ” không làm XML trở nên an toàn** nếu nguồn gốc thực tế là upload/request hoặc có thể bị thay đổi bởi actor ít quyền.

### 2.2. Parser có nhiều năng lực cần đánh giá

| Khả năng | Mô tả | Câu hỏi review |
| --- | --- | --- |
| Tạo cây XML | DOM/tree object cho code truy cập. | Parser dùng cấu hình gì, giới hạn kích thước nào? |
| Streaming parse | SAX/StAX/pull tạo event. | Có external entities/DTD hoặc unchecked callbacks không? |
| Entity expansion | Thay entity reference bằng nội dung. | Có thể sinh lượng dữ liệu lớn hoặc đọc external resource? |
| External DTD | Tải DTD ở ngoài XML. | Có mở file/network, parameter entities? |
| Schema resolution | Tìm/import/include XSD/DTD. | Schema lấy từ trusted local registry hay user URL? |
| XInclude | Chèn nội dung từ tham chiếu khác. | Có xử lý include sau parse không? |
| XSLT | Chạy stylesheet trên XML. | Có document/import/script/extensions không? |
| XPath/XQuery | Truy vấn cấu trúc XML. | Có nối input vào query source thay vì bind/compile? |
| Serialization | Tạo XML từ object. | Có dữ liệu thành markup/attributes ngoài ý muốn? |

### 2.3. Những câu hỏi cần chứng minh

Từ mỗi parser, reviewer cần trả lời: **ai điều khiển bytes XML? ai tạo parser? options nào thực sự được áp dụng? resolver nào chạy? parser có được tái sử dụng? có network/file I/O không? đầu ra được xử lý bằng gì?** Không dừng ở việc nhìn thấy một flag có tên “secure”.

## 3. Cách tìm: bắt đầu từ luồng dữ liệu, không chỉ tên hàm

Một review hiệu quả kết hợp **hai hướng**:

- **Source-first:** bắt đầu ở nơi nhận XML, đi xuôi đến parser và các hoạt động sau parse.
- **Sink-first:** tìm những API có khả năng parse XML, đi ngược tới nguồn dữ liệu/cấu hình và người gọi.

Hai hướng phải gặp nhau ở một **parse call site** cụ thể. Nếu chỉ tìm tên parser rồi không biết nguồn dữ liệu, khó đánh giá mức độ ưu tiên; nếu chỉ đi từ HTTP route mà parser nằm trong một library, dễ bỏ sót điểm phân tích thực.

~~~mermaid
flowchart LR
    A["Input inventory"] --> C["Trace to parse call"]
    B["Parser API inventory"] --> C
    C --> D["Resolve factory/options/resolver"]
    D --> E["Trace post-parse operations"]
    E --> F["Review findings + tests"]
    F --> G["Fix + regression"]
~~~

### 3.1. Thu thập ba loại bằng chứng

1. **Entry point evidence:** route/handler/job/file watcher nào cung cấp XML.
2. **Parser evidence:** API/library, call site, version, factory options, resolver, cách truyền stream.
3. **Behavior evidence:** parser có làm I/O ngoài ý định, tiêu thụ tài nguyên quá mức hoặc chuyển data sang interpreter khác không.

### 3.2. “Không thấy dùng XML” cũng cần kiểm dependencies

Một controller chỉ gọi `samlService.verify(token)` hoặc `officePreview.convert(file)` vẫn có thể đưa tài liệu XML tới một parser. Reviewer phải kiểm code cấu hình hoặc tài liệu/security advisory của library **đang dùng đúng version**, không suy rằng API ở controller không chứa chữ “XML” thì an toàn.

### 3.3. Tránh ngược mục tiêu review

Mục đích không phải sửa toàn bộ project khi chưa có bằng chứng. Hãy **lập inventory, đánh giá rủi ro và chọn chỗ cần sửa**. Bài này mô tả phương pháp review tổng quát; không cần đọc thêm module hoặc file khác để suy metadata của một bài học.

## 4. Lập danh sách nơi XML đi vào ứng dụng

### 4.1. HTTP APIs

Tìm routes chấp nhận `application/xml`, `text/xml`, SOAP envelopes, XML uploads hoặc framework tự chọn content converter theo Content-Type. Ngay cả endpoint chủ yếu nhận JSON cũng có thể gọi helper parse một **field chứa XML string**.

### 4.2. Import và batch jobs

Tìm workers đọc XML invoices, manifests, feeds, metadata files, catalog imports và queue messages. Một batch worker có quyền file/network rộng hơn web server, nên hậu quả nếu parser đọc external resources có thể cao hơn.

### 4.3. Authentication và identity

SAML, WS-Security, XML signatures và XML encryption dùng XML parsing nhưng còn có **signature verification và canonicalization boundaries**. Một parser an toàn trước XXE chưa chứng minh XML signature wrapping hay authorization đã đúng.

### 4.4. Document/image processing

Office formats, SVG và XMP có thể ẩn XML trong ZIP container hoặc ảnh/tài liệu. Một số công cụ tạo preview, thumbnail và PDF có thể gọi XML libraries ở tầng native/library, dù code ứng dụng chỉ thấy `convert()`.

### 4.5. Data exchange và persistence

XML có thể được lưu như string trong DB rồi parse khi admin dashboard tải, hoặc đi từ partner API sang queue và worker. Đừng chỉ review request đầu tiên: **stored XML** có thể trở thành input nguy hiểm muộn hơn và chạy ở một trust boundary có nhiều quyền hơn.

### 4.6. User-authored XML có quyền riêng

Một editor cho phép user soạn XML hoặc XSLT cần policy khác với import invoice thông thường. Nó có thể cần diagnostics và preview, nhưng chỉ nên chạy trong **môi trường giới hạn**, với resource resolution/permissions đúng, không cho user điều khiển server-owned templates hoặc local paths.

## 5. Chiến lược tìm kiếm source code theo lớp

Sử dụng **search có phạm vi**, sau đó đọc call chain thay vì cho rằng mọi kết quả đều nguy hiểm. Các lệnh dưới đây **chỉ là ví dụ để reviewer áp dụng trong repository được phép**, không phải yêu cầu chạy trên một hệ thống cụ thể.

### 5.1. Tìm entry points và MIME types

~~~bash
rg -n -i 'application/xml|text/xml|soap|saml|svg|rss|atom|xml-rpc' src/
rg -n -i 'upload|import|parse|deserialize|unmarshal|readxml' src/
rg -n -i 'content-type|xmlFile|xmlPayload|xmlBody|xmlStream' src/
~~~

Ghi nhớ: có thể có **false positives** từ docs/tests; cũng có thể có **false negatives** do naming/abstraction. Với mono-repo, cần review deployment modules thật và call paths có thể chạy.

### 5.2. Tìm parser constructors/call sites

~~~bash
rg -n 'DocumentBuilderFactory|SAXParserFactory|XMLInputFactory' .
rg -n 'XmlReader\.Create|XmlDocument|XDocument\.Load|ReadXml' .
rg -n 'lxml\.etree|ElementTree|defusedxml|minidom' .
rg -n 'xml2js|fast-xml-parser|xmldom|saxes|libxmljs' .
rg -n 'simplexml_load_|DOMDocument|XMLReader|LIBXML_' .
rg -n 'xml\.Unmarshal|xml\.NewDecoder|Nokogiri|xmlReadMemory' .
~~~

Các tên ở đây gợi ý **API discovery**, chưa đủ để kết luận vulnerability. Một ứng dụng có thể import parser nhưng chưa từng parse untrusted data, hoặc parser gọi gián tiếp qua framework mà không chứa những identifiers này.

### 5.3. Tìm cấu hình bảo mật và resolver

~~~bash
rg -n 'DOCTYPE|DTD|external.entity|ExternalEntity|EntityResolver' .
rg -n 'resolve_entities|load_dtd|no_network|huge_tree' .
rg -n 'ACCESS_EXTERNAL_DTD|ACCESS_EXTERNAL_SCHEMA|FEATURE_SECURE_PROCESSING' .
rg -n 'DtdProcessing|XmlResolver|MaxCharactersInDocument' .
rg -n 'XML_PARSE_NOENT|XML_PARSE_DTDLOAD|LIBXML_NOENT|LIBXML_PARSEHUGE' .
rg -n 'XInclude|xinclude|SchemaFactory|TransformerFactory|XslCompiledTransform' .
~~~

**Một keyword “secure” xuất hiện ở file config không chứng minh nó áp vào parser đang chạy.** Phải đi tới code tạo parser, load document và xử lý kết quả.

### 5.4. Tìm thư viện và framework binding

~~~bash
rg -n -i 'jackson-dataformat-xml|JAXB|XStream|dom4j|JDOM|SAML' .
rg -n -i 'SOAP|WSDL|CXF|Spring.?OXM|XmlMapper|xmltodict' .
rg -n -i 'SVG|ImageMagick|librsvg|Apache.?POI|OpenXML' .
rg -n -i 'Sitemap|RSS|Atom|XSLT|XPath|XMLSchema' .
~~~

Nên đối chiếu với **dependency inventory/version** và đường code thực. Một package chỉ được kéo vào bởi test dependency có ưu tiên khác với parser xử lý upload ở production.

### 5.5. Dùng code search an toàn, không grep qua secrets vô hạn

Khi chạy trong repository thật, giới hạn thư mục và tránh in nội dung file upload/user data hay production secrets trong log CI. Search patterns là metadata; không cần copy raw XML khách hàng vào ticket để chứng minh một parser tồn tại.

### 5.6. Sau grep phải lập call graph

Với mỗi kết quả đáng chú ý: xác định **caller → factory → parse → downstream**. Với library wrapper, xem **cấu hình runtime/version** và nơi ứng dụng có thể override defaults.

## 6. “Parser” có thể được gọi bằng những tên khác nhau

| Nhóm | Ví dụ | Điểm review quan trọng |
| --- | --- | --- |
| **DOM/tree builder** | Java `DocumentBuilder`, Python `etree.fromstring`, .NET `XDocument.Load` | Có DTD/external entities? Có giới hạn kích thước/depth? |
| **SAX/event parser** | Java `SAXParser`/`XMLReader`, Python SAX | Resolver/DTD có bị chặn? Callback có tin dữ liệu? |
| **StAX/pull** | Java `XMLStreamReader`, .NET `XmlReader`, PHP `XMLReader` | Các properties áp lúc tạo reader? |
| **Object binder** | JAXB, Jackson XML, XML serialization | Parser nội bộ nào? Types/fields nào được bind? |
| **SOAP/SAML framework** | SOAP body, SAML assertions | Parser config, signature/schema/authz, nested wrapper. |
| **Schema validator** | XSD, Relax NG, Schematron | Schema source/import/include, external access. |
| **XSLT transformer** | Java `TransformerFactory`, .NET `XslCompiledTransform` | Stylesheet source, document functions, extensions, I/O. |
| **XML-based document parser** | SVG/Office feed handlers | Native/third-party parser, archive entrypoint. |
| **XPath/XQuery engine** | `XPathExpression`, `XPathDocument` | Dynamic expression building, namespace/context. |
| **DOMParser in browser** | `DOMParser.parseFromString` | HTML/XML parsing, insertion sink, network effects. |

### 6.1. Đừng chỉ tìm `parse`

Một API như `Unmarshaller.unmarshal`, `DataSet.ReadXml`, `XDocument.Load` hoặc `XmlMapper.readValue` **đều có thể dẫn đến XML parsing**. Ngược lại `XMLSerializer` chủ yếu tạo string từ document; nó không phải một parser đầu vào, nhưng dữ liệu serialized có thể lại được parse ở nơi khác.

### 6.2. Streaming không đồng nghĩa mặc định an toàn

Một SAX/StAX/pull parser có thể tiết kiệm memory so với DOM, nhưng vẫn có thể tải DTD/entities hoặc thực hiện callbacks. Cần kiểm **chính parser instance** và resolver chứ không dựa vào việc API “streaming”.

## 7. Bảng nhận diện nhanh theo ngôn ngữ

| Runtime | API/keyword nên tìm | Đường cấu hình nên review |
| --- | --- | --- |
| **Java/JAXP** | `DocumentBuilderFactory`, `SAXParserFactory`, `XMLInputFactory`, `SchemaFactory`, `TransformerFactory` | Features, `ACCESS_EXTERNAL_*`, entity resolver, XInclude, FSP. |
| **Java frameworks** | JAXB `Unmarshaller`, Jackson `XmlMapper`, Spring OXM, JDOM/dom4j, SOAP/SAML | Internal parser provider, secure factory injection, versions. |
| **.NET/C#** | `XmlReader.Create`, `XmlDocument.LoadXml`, `XDocument.Parse/Load`, `XmlSerializer.Deserialize`, `DataSet.ReadXml` | `XmlReaderSettings`, `DtdProcessing`, `XmlResolver`, quotas. |
| **Python** | `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax`, `lxml.etree`, `xmltodict`, `defusedxml` | Parser flags, external resolver, entity policy, parse limits. |
| **Node.js** | `fast-xml-parser`, `xml2js`, `saxes`, `@xmldom/xmldom`, `libxmljs2` | Library-specific options, entity expansion/external loading, input limits. |
| **PHP** | `simplexml_load_string`, `DOMDocument::loadXML`, `XMLReader` | libxml flags, entity substitution, DTD loading, stream/network limits. |
| **Go** | `encoding/xml.Unmarshal`, `xml.NewDecoder` | Decoder/entity mapping, Strict mode, reader limits, downstream use. |
| **Ruby** | `Nokogiri::XML`, `REXML::Document`, `Ox.parse` | Options như DTD/entity/NOENT/NONET, runtime version. |
| **C/C++** | libxml2 `xmlReadMemory`, `xmlCtxtReadMemory`, `xmlParseDoc` | Parse flags, custom loaders, memory/time limits. |
| **Browser/SSR** | `DOMParser`, `XMLSerializer`, XML/XSL document APIs | Parse MIME type, DOM insertion, resource loads, CSP. |

**Không gán nhãn một API là “vulnerable mặc định” nếu chưa biết phiên bản, parser backend và options.** Các giá trị mặc định đã thay đổi theo thời gian. Code review phải dựa trên **effective runtime configuration**.

## 8. Tìm XML parser ẩn trong abstraction, framework và native dependencies

### 8.1. Wrapper gây mất dấu call site

~~~text
Controller uploadInvoice(file)
  -> InvoiceService.import(file)
  -> DocumentConversion.parseInvoice(file)
  -> XML library inside dependency
  -> XML tree / object
~~~

Chỉ search ở `Controller` sẽ không thấy parser. Phải follow **data types/streams** và API boundary, hoặc xem source/config của dependency nếu nằm trong phạm vi review.

### 8.2. Automatic content converters

Framework có thể chọn converter dựa trên Content-Type hoặc route annotation; parser được khởi tạo bởi runtime, không phải application code. Cần kiểm framework XML converter có được bật, **có thực sự nhận untrusted XML** hay không, và cách khóa DTD/entity behavior qua version/config.

### 8.3. Document containers

ZIP archive chứa XML parts không tự là XML text. Luồng có thể là:

~~~text
.docx/.xlsx/.pptx upload
  -> ZIP unpacker
  -> XML part stream
  -> XML parser
  -> formula/chart/metadata/document renderer
~~~

Review cả **ZIP bombs/path traversal** và XML parser. Không giả định có biện pháp chống decompression bombs thì external entity/schema behavior cũng an toàn.

### 8.4. Native parser trong image/metadata processors

Một thư viện xử lý SVG, XMP hoặc fonts/graphics có thể gọi libxml2, Expat hoặc engine riêng qua native binding. Java/.NET wrapper có thể an toàn ở một tầng nhưng native dependency có hành vi khác. Đối chiếu package version, sandbox/network/file permissions và advisories phù hợp.

### 8.5. Serialized XML trong queue/storage

Một producer trusted có thể lấy một phần dữ liệu từ user và đóng thành XML để gửi service khác. Receiver vẫn phải coi phần đó là **untrusted input**; “chỉ đọc message từ queue nội bộ” không loại XXE nếu parser có quyền truy cập network/file.

### 8.6. XML-like formats không nhất thiết cùng parser

SVG, RSS, SOAP, XMPP, SAML, OOXML, XML config có grammars/phụ trợ khác nhau; đừng sửa một parser config rồi tuyên bố tất cả XML surfaces đã bảo vệ. Liệt kê **từng actual parsing path**.

## 9. Artifact tối thiểu của một XML parser inventory

Một bảng theo dõi có thể dùng:

| ID | Source | Parser/scope | Effective config | Downstream | Quyết định |
| --- | --- | --- | --- | --- | --- |
| XML-01 | Invoice HTTP upload | Java DOM tại `InvoiceService` | DOCTYPE deny, external access deny | DTO → DB | Review tests. |
| XML-02 | Partner RSS queue | Python lxml trong worker | Resolver chưa rõ | Feed renderer | Cần kiểm. |
| XML-03 | User SVG preview | Native SVG library | Version/loader cần xác minh | Preview/PDF | High-priority review. |
| XML-04 | Local config đã ký | Go `encoding/xml` | Reader bounded | Application settings | Kiểm data provenance. |

**Các dòng hoàn toàn minh họa**, không mô tả một repository hay sự cố có thật. Nên lưu thêm **đường call chain, tenant/user controllability, dependency version, test case và owner** ở artifact code review thực tế.

### 9.1. Không coi một “safe flag” là kết luận

Ghi rõ điều đã được chứng minh, ví dụ **“DOCTYPE bị từ chối bởi parser instance P dưới runtime R”**, không chỉ “XXE protected”. Có thể còn schema imports/XInclude/XSLT chạy qua parser khác.

### 9.2. Phân biệt unknown và safe

Nếu không truy cập được cấu hình của dependency, đánh dấu **UNKNOWN/NEEDS_VERIFICATION**, không chuyển thành PASS vì code không chứa `load_dtd=true`. Khi dữ liệu external và worker nhiều quyền, unknown có thể được ưu tiên cao.

### 9.3. Kết quả mong muốn của inventory

Reviewer có thể trả lời **XML từ đâu đi vào, thư viện nào parse, flags nào có hiệu lực, resources nào có thể được tải, làm gì sau parse, và test nào chứng minh từng assertion**.

## 10. XXE là gì và tại sao phải tìm đúng parser?

**XML External Entity (XXE)** xảy ra khi quá trình xử lý XML cho phép **external entities hoặc tài nguyên bên ngoài** được giải quyết theo cách tạo ra tác động không mong muốn. Tùy parser, resolver, runtime và các bước xử lý tiếp theo, rủi ro có thể gồm:

- Đọc tệp cục bộ mà worker có quyền đọc.
- Gửi request tới dịch vụ nội bộ hoặc endpoint ngoài (**SSRF**).
- Kết hợp nội dung được tải với response/log/output và gây rò rỉ.
- Làm cạn tài nguyên qua expansion hoặc resolver recursion.
- Tạo đường đi đến tài nguyên ngoài khi validator/XInclude/XSLT được bật.

Không nên khẳng định mọi XML có DTD đều là XXE, cũng không nên kết luận một parser là an toàn vì trong ví dụ thử đơn giản **không thấy network request**. Nhiều parser có defaults phụ thuộc version/provider, và XML-processing **pipeline** có thể gọi những engine khác sau lần parse đầu.

### 10.1. Một ví dụ chỉ để nhận diện cú pháp

~~~xml
<?xml version="1.0"?>
<!DOCTYPE note [
  <!ENTITY sample "Giá trị ví dụ">
]>
<note>&sample;</note>
~~~

Đây là **internal entity** dùng để minh họa cú pháp XML; nó không tự tải external resource. Nếu chính sách import yêu cầu **cấm DOCTYPE hoàn toàn**, input này phải bị từ chối dù chỉ khai báo internal entity.

### 10.2. Một external identifier có thể xuất hiện ở đâu?

DTD/entity definitions có thể tham chiếu một URI bên ngoài (file, URL hoặc resource scheme khác tùy resolver). External access không chỉ được quyết định bởi literal text trong XML; **custom resolver, XML catalog, parser factory và transport layer** mới quyết định tài nguyên nào thực sự được tải.

### 10.3. “XXE disabled” nên được kiểm bằng hành vi

Reviewer cần biết **parser instance đang chạy có chặn DOCTYPE/external entity hay không, resolver có deny ngoài allowlist không, schema/stylesheet loaders có I/O riêng không, và code xử lý fallback thế nào nếu một security property không được hỗ trợ**.

## 11. DTD, entity expansion và các lớp kiểm soát khác nhau

### 11.1. DOCTYPE

`DOCTYPE` là một khai báo ở mức XML document, có thể chứa **internal subset** hoặc tham chiếu external DTD. Nhiều ứng dụng business XML không cần DTD; **từ chối mọi DOCTYPE** thường là policy dễ kiểm chứng nhất nếu use case cho phép.

### 11.2. Internal general entities

Các entity được định nghĩa trong internal DTD có thể mở rộng text và gây **amplification** nếu nested/repeated. Không chỉ quan tâm network: một parser có thể không được phép tải file nhưng vẫn bị **CPU/RAM DoS do expansion trong bộ nhớ**.

### 11.3. External general entities

Loại này có thể đưa content ngoài document vào parsed content tùy parser/resolver. Nếu được dùng trong output, nguy cơ có thể chuyển từ SSRF/file access sang **confidentiality breach**.

### 11.4. External parameter entities

Parameter entities thường được dùng trong DTD processing, có thể là một đường resolution riêng so với general entities. Chặn `external-general-entities` mà quên `external-parameter-entities`/`load-external-dtd` có thể để lại bề mặt đáng lo.

### 11.5. Entity references và năm predefined entities

XML có các predefined entities như `&amp;`, `&lt;`, `&gt;`, `&quot;` và `&apos;`. Một chính sách **cấm DTD/external entities** không đồng nghĩa phải tự phá cơ chế xử lý ký tự chuẩn của XML. Tránh viết “validator” bằng regex cấm mọi ký tự `&`.

### 11.6. Quy tắc review

| Kiểm soát | Bảo vệ khỏi điều gì? | Điều chưa chứng minh |
| --- | --- | --- |
| Cấm DOCTYPE | Loại DTD do input khai báo nếu parser thực sự enforce. | XInclude/XSLT/schema imports ở bước sau. |
| Tắt external entities | Giảm đường giải quyết external general/parameter entities. | Internal entity DoS hoặc loaders khác. |
| Tắt external DTD load | Không tìm external DTD theo parser flag. | XSD, XSLT, XInclude có thể tải tài nguyên. |
| `no_network`/`NONET` | Hạn chế network I/O theo implementation. | Local file resolution hoặc custom resolver. |
| Deny-all resolver | Không cho loader ngoài pipeline truy cập resource. | Resource expansion nội bộ nếu DTD còn được phép. |
| Parser limits | Giới hạn size/depth/entities/time. | Authorization, injection downstream. |
| Schema validation | Kiểm structure/type theo XSD. | Không tự thay việc khóa DTD/entity. |

## 12. “No network” không đồng nghĩa “không đọc file”

Một lỗi code review điển hình là thấy cấu hình `no_network=True`, `XML_PARSE_NONET` hoặc policy network deny rồi đánh dấu **XXE resolved**.

### 12.1. Vì sao chưa đủ?

Một URI external có thể dùng **file-based scheme, XML catalog, resolver callback hoặc tài nguyên cached/local**. Tùy thư viện và môi trường, việc chặn network không ngăn đường local file.

### 12.2. Cần kiểm resolver tùy biến

~~~text
parse(xml, parser)
  -> parser encounters external reference
  -> resolver.resolve(publicId, systemId)
  -> local file, network fetch or catalog lookup
~~~

Tìm code override resolver: nó có thể **cho phép tài nguyên bên ngoài**, ghi log URL/tokens hoặc dùng một HTTP client khác không thuộc parser built-in network policy.

### 12.3. XML catalog là ngoại lệ cần thiết kế

Một số hệ thống legacy sử dụng **trusted local XML catalogs** để ánh xạ những public identifiers cố định sang schema/DTD nội bộ. Điều này có thể là thiết kế hợp lệ nếu **mapping cố định/được duyệt, tài nguyên immutable, file access hạn chế và không fallback sang arbitrary URL**. Không đánh dấu catalog “luôn an toàn” hoặc “luôn nguy hiểm” theo tên feature.

### 12.4. Test bằng tài nguyên giả, không lấy dữ liệu thật

Để chứng minh resolver deny, dùng **một URI canary độc lập trong test sandbox** hoặc resolver spy đếm requests, không dùng path bí mật thật, metadata endpoints hoặc internet không được phép. Test nên assert **zero external resolution attempts/side effects**.

## 13. Parser factory, options và thời điểm cấu hình

Đôi khi code có đủ các flags an toàn nhưng **chúng được đặt trên một factory khác parser đang dùng**.

### 13.1. Call chain phải được xác minh

~~~text
factory A -> setSecurityOptions(A) -> builder A
factory B --------------------------> builder B -> parse(userXml)
~~~

Nếu code thực sự dùng **builder B**, việc cấu hình **factory A** không có tác dụng. Tương tự, setting đặt sau khi builder/reader đã được tạo có thể không áp ngược.

### 13.2. Reuse parser instance

Một parser instance được giữ trong singleton/pool có thể chịu thay đổi state hoặc bị sử dụng đồng thời không an toàn. Không khẳng định mọi parser thread-safe. Với Java DOM và nhiều parsers khác, cần kiểm **tài liệu/provider về thread safety**; tạo parser theo request hoặc pool được quản lý rõ, tránh share mutable parser với per-request resolver.

### 13.3. “Unsupported secure feature” không được mặc nhiên bỏ qua

~~~java
// KHÔNG NÊN:
try {
    factory.setFeature(SECURITY_FEATURE, true);
} catch (Exception ignored) {
    // Continue using parser with unknown policy
}
~~~

Nếu API cần bảo vệ external entities, **không tiếp tục parse untrusted XML khi security property bắt buộc không được hỗ trợ**. Fail closed tại initialization/deployment hoặc thay parser/provider đã được kiểm chứng.

### 13.4. Tìm config theo môi trường

Development/test có thể dùng JDK khác, version libxml2 khác hoặc flags khác production. “Tests pass” trên parser A không chứng minh parser B trong production có behavior tương tự. Ghi **runtime version + provider + effective configuration + execution path**.

## 14. Java DOM: tìm DocumentBuilderFactory và DocumentBuilder

Trong Java, hai tên quan trọng là `DocumentBuilderFactory` (tạo/cấu hình parser) và `DocumentBuilder` (parse). XML thực tế có thể đi vào `parse(InputStream)`, `parse(InputSource)`, `parse(File)` hoặc URI.

### 14.1. Anti-pattern cần điều tra

~~~java
// KHÔNG NÊN khi data là untrusted XML:
DocumentBuilderFactory factory =
    DocumentBuilderFactory.newInstance();
DocumentBuilder builder = factory.newDocumentBuilder();
Document document = builder.parse(userSuppliedStream);
~~~

Đoạn code **không nêu explicit security policy**. Các defaults tùy provider/version; reviewer phải xác minh việc cấm DTD/external access thay vì tự khẳng định chắc chắn có XXE.

### 14.2. Ví dụ factory cấm DTD cho use case không cần DTD

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
import java.io.StringReader;

public final class SafeDocumentXml {
    private static DocumentBuilder createBuilder()
            throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // Không có DOCTYPE trong contract.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Lớp bảo vệ bổ sung cho providers hỗ trợ.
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
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            // Trường hợp resolver vẫn được gọi: không fetch.
            return new InputSource(new StringReader(""));
        });
        return builder;
    }

    public static Document parseDocument(String xml)
            throws Exception {
        if (xml == null || xml.length() > 100_000) {
            throw new IllegalArgumentException("Invalid XML size");
        }
        DocumentBuilder builder = createBuilder();
        return builder.parse(
            new InputSource(new StringReader(xml))
        );
    }
}
~~~

### 14.3. Cách đọc ví dụ

- `disallow-doctype-decl` **cố gắng cấm DOCTYPE**; nếu provider không hỗ trợ, hàm ném exception, không parse tiếp.
- Các flags external-general/parameter, external DTD, `ACCESS_EXTERNAL_*` và resolver giúp **defense in depth**, không phải lý do để cho input có DOCTYPE.
- `FEATURE_SECURE_PROCESSING` hỗ trợ hạn chế tài nguyên của JAXP nhưng **không thay việc chặn DOCTYPE/external access**, và mức giới hạn phụ thuộc implementation.
- `setXIncludeAware(false)` hạn chế một hướng processing, nhưng nếu code gọi **XInclude processor riêng**, phải cấu hình riêng.
- Length cap là **giới hạn số ký tự Java** trước parse, không nhất thiết tương đương HTTP bytes/decompressed bytes; đặt **ingress byte limits và parser resource budget** riêng.
- Một parser provider có thể ném `ParserConfigurationException` hoặc `IllegalArgumentException` khi security setting không hỗ trợ; caller **phải coi đó là lỗi cấu hình**, không lặng lẽ bỏ qua.

### 14.4. Những câu hỏi reviewer cần hỏi

1. Có đường code nào khác tạo `DocumentBuilderFactory.newInstance()` mà không gọi hàm an toàn?
2. Có factory override qua service loader/system property không?
3. Cấu hình được đặt **trước** `newDocumentBuilder()`?
4. `parse(InputSource)` có resolver khác hoặc systemId dẫn tới tài nguyên ngoài không?
5. Có code catch exception rồi tạo parser mặc định làm fallback không?
6. Có path dùng JAXB, DOM hoặc validator mà không đi qua builder trên?

## 15. Java SAX/StAX: XML parsers không tạo DOM vẫn cần kiểm

### 15.1. SAX

Tìm `SAXParserFactory.newInstance()`, `newSAXParser()`, `XMLReader`, `parse(...)` và `EntityResolver`. Không cho rằng streaming/SAX tự động cấm DTD.

~~~java
// Ý tưởng cấu hình SAX cho input không cho DOCTYPE:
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
// Bổ sung external DTD loader settings, entity resolver,
// quotas và fail-closed handling theo provider cụ thể.
~~~

**Đây là ví dụ cấu hình một phần**, không phải lớp SAX parser production hoàn chỉnh. Reviewer phải xác minh `XMLReader`/provider cuối cùng và cách API đặt `ACCESS_EXTERNAL_DTD` hoặc resolver; nếu features quan trọng không hỗ trợ, **không tiếp tục với parser mặc định**.

### 15.2. StAX

Tìm `XMLInputFactory`, `XMLStreamReader`, `XMLEventReader` và `createXMLStreamReader(...)`. Một mẫu cấu hình thường gặp:

~~~java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    false
);
// Trên provider hỗ trợ, cấu hình external-access restriction
// và resolver deny-all nếu contract yêu cầu.
~~~

`SUPPORT_DTD=false` và `IS_SUPPORTING_EXTERNAL_ENTITIES=false` là những mục quan trọng, nhưng provider có thể khác về support/behavior. Không swallow `IllegalArgumentException` khi bắt buộc chặn external access; test **effective parser behavior** trên JDK/provider được deploy.

### 15.3. Một lỗi phổ biến: DOM an toàn, StAX không an toàn

Một project có thể dùng DOM cho invoices và StAX trong một streaming feed importer. Nếu chỉ sửa helper DOM, **feed importer vẫn có config riêng**. Inventory cần mỗi parser construction path.

### 15.4. Sự khác nhau giữa code và version

JAXP providers có thể được thay qua classpath/service loader; các URI features (bao gồm Xerces-specific features) không phải đều portable. Một review tốt ghi **những flags áp dụng thành công và có test oracle**, không chỉ copy một bộ snippet lên tất cả runtimes.

## 16. Java XML Schema, Transformer và JAXB có parser riêng

### 16.1. SchemaFactory/Validator

XSD có thể có `xs:include`, `xs:import` hoặc những tham chiếu tài nguyên khác. Nếu XML schema location hoặc schema source được lấy từ client, **validation có thể phát sinh I/O ngoài ý định**.

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.SchemaFactory;

SchemaFactory sf = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
sf.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Sau đó chỉ dùng trusted, preapproved schema source.
// Cũng review resolver và Validator instance được tạo ra.
~~~

Cấu hình ở trên **chưa phải một pipeline hoàn chỉnh**: cần pinned schema dependencies, deny-all hoặc scoped `LSResourceResolver` nếu có imports/includes, giới hạn tài nguyên và xác minh `Validator`/parser đọc XML đầu vào được khóa phù hợp. Không coi XSD validation là XXE mitigation tự động.

### 16.2. TransformerFactory/XSLT

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory tf = TransformerFactory.newInstance();
tf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
~~~

Đoạn code chỉ minh họa **restriction properties**; còn phải kiểm stylesheet origin, `document()`/extensions, URI resolver và version/provider. Nếu TransformerFactory được dùng với arbitrary user XSLT, **đây là trust boundary riêng** có thể yêu cầu sandbox/isolation, không chỉ một cờ JAXP.

### 16.3. JAXB Unmarshaller

Một `Unmarshaller.unmarshal(...)` có thể tự tạo parser từ `File`, `InputStream`, `Source` hoặc DOM. Reviewer phải hỏi **Unmarshaller có dùng secure XMLReader/Source đã được kiểm soát không**; đừng cho rằng vì code không gọi `DocumentBuilderFactory` ở cùng function nên XXE không liên quan.

### 16.4. Jackson XML, XStream, dom4j/JDOM

Tìm `XmlMapper`, `XStream.fromXML`, `SAXReader`, `SAXBuilder` và các parser factories/custom readers. Cấu hình/behavior phụ thuộc **version, implementation và ways of constructing Source**. Một bản nâng thư viện có thể đổi defaults hoặc nội bộ parser provider; cần review regression và security advisories phù hợp.

### 16.5. SAML/XML Signature

SAML verification và XML Signature cần tránh **external resource resolution** nhưng còn phải kiểm đúng signed subtree, ID attribute handling, canonicalization và chống signature wrapping. Một parser “không XXE” **không chứng minh authentication assertion đã đúng hoặc chữ ký bảo vệ đúng element được dùng để cấp quyền**.

## 17. .NET/C#: tìm XmlReaderSettings và toàn bộ XML load paths

### 17.1. API nên tìm

`System.Xml.XmlReader.Create`, `XmlDocument.Load/LoadXml`, `XDocument.Load/Parse`, `XmlSerializer.Deserialize`, `DataSet.ReadXml`, `XPathDocument` và `XslCompiledTransform.Load`. Mỗi API có thể sử dụng parser/resolver khác nhau tùy cách overload, settings và framework version.

### 17.2. Ví dụ XmlReader deny DTD, resolver null, quota

~~~csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public static class SafeXmlRead
{
    public static XDocument Parse(string xml)
    {
        if (xml is null || xml.Length > 100_000)
            throw new ArgumentException("Invalid input size");

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            ValidationType = ValidationType.None,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 0
        };

        using var reader = XmlReader.Create(
            new StringReader(xml), settings
        );
        return XDocument.Load(
            reader, LoadOptions.None
        );
    }
}
~~~

**Phạm vi ví dụ:** XML contract không cho DTD hoặc schema validation, nên `DtdProcessing.Prohibit` và `XmlResolver=null` phù hợp. `MaxCharactersInDocument` giới hạn theo XML reader policy, nhưng **không thay HTTP bytes, parser memory và execution timeout controls**. `XDocument.Load(reader)` dùng reader được cấu hình, thay vì tự tải XML bằng overload khác.

### 17.3. Các lỗi thường gặp

~~~csharp
// CẦN REVIEW: dùng overload không truyền explicit settings.
var doc = XDocument.Parse(userSuppliedXml);
~~~

Không khẳng định overload đó chắc chắn cho XXE ở mọi .NET version; ý nghĩa là **reviewer chưa nhìn thấy policy DTD/resolver/quotas ở call site**. Kiểm framework version và actual behavior.

### 17.4. XmlDocument và XmlResolver

Nếu dùng `XmlDocument`, xem `XmlResolver`, `Load/LoadXml` và các settings của reader bên dưới. Một pattern an toàn thường là **tạo XmlReader với DTD bị cấm và resolver null**, rồi load document từ reader. Không dựa vào một câu nói chung về defaults vì **.NET Framework và .NET hiện đại có thể khác nhau**.

### 17.5. XSLT, XSD và DataSet

`XslCompiledTransform`, `XmlSchemaSet` hoặc `DataSet.ReadXml` có thể tạo tài nguyên/các bước xử lý khác. Nếu handler dùng một parser an toàn rồi đưa DOM vào một transformer có quyền tải resource, review vẫn chưa kết thúc. Cần kiểm resolvers, stylesheet/schema source và execution permissions riêng.

### 17.6. Quota theo use case

Một API nhận XML document 2 KB và một service import feed lớn không có cùng max-size. Quotas phải dựa trên **data contract và profiling**, không copy số trong ví dụ như mức khuyến nghị chung cho mọi hệ thống.

## 18. Python: tìm stdlib XML, lxml, defusedxml và wrapper libraries

### 18.1. Tìm parser calls

`xml.etree.ElementTree.parse/fromstring`, `xml.dom.minidom.parseString`, `xml.sax.make_parser`, `lxml.etree.parse/fromstring`, `xmltodict.parse` và thư viện XML thông qua SOAP/RSS/Office processing.

### 18.2. defusedxml cho untrusted XML không cần DTD

~~~python
from defusedxml import ElementTree as SafeET

MAX_BYTES = 64 * 1024

def parse_untrusted_xml(raw: bytes):
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise ValueError("XML bytes exceed contract")

    root = SafeET.fromstring(
        raw,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True
    )
    return root
~~~

`defusedxml` cung cấp wrappers/biện pháp phòng vệ cho nhiều XML attack surfaces trong Python; cần kiểm đúng API và library version đang dùng. **Code mẫu không phải bộ giới hạn CPU/depth/nodes đầy đủ**; nếu cần quotas nghiêm ngặt, bổ sung parser/worker isolation và test size/depth. Không nhận mọi XML hợp lệ vào hệ thống chỉ vì defusedxml chặn các bề mặt entity.

### 18.3. lxml có nhiều flags độc lập

~~~python
from lxml import etree

class DenyExternal(etree.Resolver):
    def resolve(self, url, pubid, context):
        raise ValueError("External XML resolution denied")

def parse_with_lxml(raw: bytes):
    if len(raw) > 64 * 1024:
        raise ValueError("XML input too large")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False
    )
    parser.resolvers.add(DenyExternal())
    return etree.fromstring(raw, parser=parser)
~~~

**Quan trọng:** Cấu hình này chủ đích **không expand entities, không load DTD, deny resolver**; `no_network=True` riêng lẻ **không phải chặn local file**, còn `huge_tree=False` không thay mọi quota. Ví dụ này **không tuyên bố từ chối mọi DOCTYPE** như `defusedxml(..., forbid_dtd=True)`. Nếu chính sách là cấm DOCTYPE, reviewer phải thêm **parser/ingress policy thực sự reject DTD** và test điều đó, không dùng regex thô trên raw XML làm bằng chứng.

### 18.4. xmltodict, minidom, SAX wrappers

`xmltodict.parse` có thể nhận parser/handler options tùy version; stdlib `minidom`/`sax` có semantics khác nhau. **Không đánh dấu an toàn chỉ vì tên thư viện không chứa libxml2**. Xác định underlying parser, default entity behavior, custom handlers và thực hiện tests với phiên bản thực tế.

### 18.5. Python stdlib behavior phụ thuộc Expat version

Python standard-library XML docs cảnh báo nhiều kiểu XML DoS và external resources tùy modules/libexpat. Không suy diễn rằng mọi XML parser trong Python đều có cùng defaults. Ghi **Python version, pyexpat/libexpat version và flags** khi đánh giá.

### 18.6. Không tự đặt trusted label sau parse

Một XML tree được parse bằng thư viện có defense tốt vẫn chứa **dữ liệu chưa tin cậy**. Nếu sau đó nối text vào XPath source hoặc `innerHTML`, đó là trust boundary **khác**, cần query/value handling và output encoding đúng ngữ cảnh.

## 19. Node.js: parser ở tầng package, helper và framework

Node.js không có một API XML parser chuẩn duy nhất tương đương `JSON.parse`. Hệ sinh thái sử dụng nhiều thư viện với các implementations và security options khác nhau: `fast-xml-parser`, `xml2js`, `saxes`, `@xmldom/xmldom`, `libxmljs2` và wrappers cho SOAP/SAML/RSS.

### 19.1. Từ package import đến call site

~~~javascript
// Dạng call site cần kiểm tra theo installed version.
import { XMLParser } from "fast-xml-parser";

function importPartnerDocument(xmlText) {
  const parser = new XMLParser({
    // Security options cần được review theo version cụ thể.
  });
  return parser.parse(xmlText);
}
~~~

Ví dụ trên **không phải parser an toàn hoàn chỉnh**. Nó cho thấy nơi cần kiểm: constructor options, actual library version, input byte budget, entity/DOCTYPE behavior, result mapping và downstream. Không tự suy đoán rằng một option trống cho phép XXE, hoặc an toàn, trên mọi version.

### 19.2. Nhận diện thư viện SAX/event-based

~~~javascript
import { SaxesParser } from "saxes";

const parser = new SaxesParser({ xmlns: true });
parser.on("opentag", (tag) => {
  // Review callback xử lý attribute/text, bounds và side effects.
});
~~~

`SaxesParser` có thể là một phần của pipeline XML streaming; cần kiểm **parser behavior và các handlers**, không chỉ việc nó trả event thay vì DOM. Khi callback đưa text vào HTML, SQL hoặc URL, review tiếp sink đó.

### 19.3. SAX/DOM wrappers

`xml2js.parseStringPromise`, `DOMParser.parseFromString` từ package DOM implementation hoặc SOAP wrappers có thể tự tạo parser. Ứng dụng cần xác định **cấu hình entities, external resource loading, size/depth/resource limits** ở library/provider thực tế. Không dựa vào API name `parseStringPromise` để suy nó không truy cập tài nguyên.

### 19.4. Prototype pollution sau parse

Một XML-to-JS mapper có thể biến element/attribute names thành object keys. Nếu data được merge sâu vào config, các names như `__proto__` hoặc `constructor` có thể quan trọng đối với một số implementation. **Parser không nhất thiết là nguồn lỗi**; phải theo dõi parse output → object mapper/merge. Tránh arbitrary deep merge; dùng DTO và field allowlist.

### 19.5. Lỗi và package supply chain

Một dependency upgrade có thể thay cách giữ attributes, entity parsing, duplicate elements hoặc namespace behavior. Review **lockfile version, changelog/security advisory và migration tests**, không chỉ grep nơi import package. Nếu third-party library không có cách khóa hành vi bắt buộc, cân nhắc adapter/isolation hoặc thư viện khác.

## 20. PHP/libxml: tìm SimpleXML, DOMDocument và XMLReader

### 20.1. Các call sites phổ biến

~~~php
<?php
// Đều là API cần kiểm khi nhận XML từ nguồn ít tin cậy.
$element = simplexml_load_string($xmlBody);

$doc = new DOMDocument();
$doc->loadXML($xmlBody);

$reader = new XMLReader();
$reader->XML($xmlBody);
~~~

**Không kết luận ba dòng đều chắc chắn khai thác XXE.** Behavior chịu ảnh hưởng PHP/libxml version, options, entity expansion settings, custom streams và code xử lý sau parse.

### 20.2. Những flags đáng chú ý

| Tên | Ý nghĩa cần review | Điểm cần tránh suy diễn |
| --- | --- | --- |
| `LIBXML_NOENT` | Thay thế entity references trong parse. | Không phải “no entity”: tên dễ gây hiểu nhầm; có thể mở rộng entity processing. |
| `LIBXML_DTDLOAD` | Yêu cầu load external DTD. | Không nên bật cho input không cần DTD. |
| `LIBXML_DTDVALID` | DTD validation; có thể cần DTD resolution. | Validation không chứng minh an toàn. |
| `LIBXML_NONET` | Cấm network access theo libxml behavior. | **Không tự chặn local file** hoặc mọi custom stream resolver. |
| `LIBXML_PARSEHUGE` | Nới một số parser safety limits. | Không bật cho untrusted input khi không có threat model/quotas. |

### 20.3. Không dựa vào libxml_disable_entity_loader như giải pháp duy nhất

`libxml_disable_entity_loader()` đã thay đổi/deprecated trong các phiên bản PHP mới; cách dùng global loader switch có thể ảnh hưởng code khác và không phải phương thức đáng tin cậy cho mọi runtime. Review **current PHP/libxml docs, flags, local stream wrappers và API-specific configuration**.

### 20.4. XMLReader và entity substitution

Nếu code dùng `XMLReader`, tìm các properties/`setParserProperty` liên quan entity substitution, DTD loading và validation; kiểm **parser resource resolution trên version đang chạy**. Một XMLReader đọc từng node không có nghĩa mặc định không được tải external resources.

### 20.5. Code review với XPath/SimpleXML

~~~php
<?php
$doc = simplexml_load_string($xmlBody);
// Cần review nếu userQuery được nối thẳng thành XPath source.
$result = $doc->xpath($expressionFromRequest);
~~~

Đây là một **XPath injection boundary** riêng với XML entity resolution. Giải pháp không phải HTML escaping input; cần query grammar được kiểm soát, data binding/typed selection hoặc allowlist path operations.

## 21. Go: encoding/xml và decoder options

Go standard library `encoding/xml` cung cấp `xml.Unmarshal` và `xml.Decoder`. API này không tương đương một libxml2 parser có external resource resolver tự động.

### 21.1. Tìm call sites

~~~go
import (
    "encoding/xml"
    "strings"
)

type Invoice struct {
    XMLName xml.Name `xml:"invoice"`
    ID      string   `xml:"id"`
}

func parseInvoice(raw string) (Invoice, error) {
    var invoice Invoice
    decoder := xml.NewDecoder(strings.NewReader(raw))
    err := decoder.Decode(&invoice)
    return invoice, err
}
~~~

**Ví dụ cần thêm size/reader limits, validation và authorization** khi đưa vào production. Syntax `xml:"..."` trong Go struct tags được dùng ở đây để minh họa binding, không phải injection.

### 21.2. Parser behavior và Entity map

Trong `encoding/xml`, `Decoder.Entity` có thể chứa custom entity translations; `Decoder.Strict` và các options khác ảnh hưởng cách xử lý input. **Standard library không tự fetch external DTD/entities như một HTTP client**, nhưng reviewer vẫn cần kiểm xem có custom resolver, wrapper hoặc native library khác hay không.

### 21.3. Bytes limit ở Reader boundary

~~~go
import (
    "encoding/xml"
    "io"
)

func parseBounded(reader io.Reader, maxBytes int64, out any) error {
    // Giới hạn raw bytes reader được cấp cho decoder.
    // Phải bảo đảm caller phát hiện tài liệu vượt giới hạn,
    // thay vì im lặng parse một prefix như document hoàn chỉnh.
    limited := io.LimitReader(reader, maxBytes+1)
    decoder := xml.NewDecoder(limited)
    return decoder.Decode(out)
}
~~~

**Đây chỉ là một skeleton**, chưa thực thi kiểm `maxBytes+1` và không chứng minh document không chứa trailing content. Với hệ production, cần **đọc/đo đúng byte cap, kiểm EOF/full document và bảo đảm không bỏ qua phần dư**. Không copy helper này nguyên làm bộ chặn request size.

### 21.4. Downstream nguy hiểm vẫn tồn tại

Một Go service parse XML thành DTO rồi ghép `invoice.ID` vào shell/SQL/URL/XPath sẽ vẫn có injection. `encoding/xml` không biến values thành trusted strings. Kiểm **typed fields, allowlists, query parameterization và output encoding** sau parse.

### 21.5. Resource controls

`encoding/xml` xử lý dữ liệu streaming nhưng memory vẫn có thể tăng theo object graph/tokens và caller có thể tích lũy toàn bộ content. Gắn ingress byte caps, per-document limits, context cancellation cho network/DB operations và fuzz depth/width trong test sandbox.

## 22. Ruby/Nokogiri, C/C++ libxml2 và những thư viện native

### 22.1. Ruby Nokogiri

~~~ruby
require "nokogiri"

# Cần kiểm options/version/resolver theo đường XML này.
doc = Nokogiri::XML(user_supplied_xml)
~~~

Không suy rằng mọi cấu hình mặc định đều an toàn hoặc dễ bị khai thác. Các options như `NONET`, `NOENT`, `DTDLOAD` và `HUGE` có ý nghĩa khác nhau theo parser backend/version. **NONET không bảo đảm local file access bị chặn**, còn **NOENT** gắn với entity substitution chứ không phải “không entity”.

### 22.2. REXML và Ox

`REXML::Document.new`, `Ox.parse` hoặc wrappers có thể xử lý XML với những giới hạn/defaults khác. Review **runtime gem versions, security advisories, entity/document size limits và callbacks**. Không giả định toàn bộ Ruby XML stack đều dùng libxml2.

### 22.3. libxml2 parse APIs

~~~c
// Những APIs cần tìm trong C/C++ code hoặc native dependency:
xmlReadMemory(...);
xmlCtxtReadMemory(...);
xmlParseDoc(...);
~~~

Code trên là **API signatures gợi ý**; chưa đủ tham số để biên dịch. Khi review libxml2, kiểm **parse options, per-context settings, external entity loader và version**. Những flags liên quan như `XML_PARSE_NOENT`, `XML_PARSE_DTDLOAD`, `XML_PARSE_DTDVALID`, `XML_PARSE_NONET` và `XML_PARSE_HUGE` cần được hiểu theo semantics thực, không dựa vào tên.

### 22.4. Global entity loader

Một số cách cấu hình libxml2 thay đổi **global external entity loader** hoặc process state. Cần xem tác động tới threads/consumers khác, khả năng race và lifecycle; ưu tiên API cấu hình **per-parser context** khi framework hỗ trợ và test concurrency.

### 22.5. Native parser bên dưới wrapper

Khi một binding được viết bằng Python/Node/Ruby nhưng dùng libxml2 native, review **hai lớp**: options mà wrapper expose và behavior của library native/version. Một update của native dependency cũng có thể thay limits/defaults dù application code không đổi.

## 23. Browser, SVG và XML DOMParser

### 23.1. Browser DOMParser có hai ngữ cảnh

~~~javascript
const parser = new DOMParser();

// XML document parsing.
const xmlDoc = parser.parseFromString(
  xmlString,
  "application/xml"
);

// HTML fragment/document parsing, semantics khác.
const htmlDoc = parser.parseFromString(
  htmlString,
  "text/html"
);
~~~

`DOMParser` trong browser không đồng nghĩa một server-side parser có quyền filesystem. Tuy vậy **HTML/XML document được tạo vẫn là dữ liệu chưa tin**; nếu code append/import elements hoặc xử lý URLs, có những security implications riêng. Phải phân biệt XML parsing khỏi **HTML insertion** và behavior của resource load ở actual browser.

### 23.2. Parser errors không phải validation

Browser XML parser có thể tạo tài liệu chứa `parsererror` node (tùy browser) thay vì ném exception, trong khi `text/html` thường có error recovery khác. Reviewer phải xác minh **đã kiểm lỗi parse theo runtime** trước khi dùng document, không coi một Document object tự chứng minh XML hợp lệ.

### 23.3. SVG xử lý qua nhiều chế độ

Một SVG được tải như image (`<img>`) có capability khác khi embedded document hoặc inline SVG. Không nói “SVG luôn có script” hoặc “SVG luôn an toàn”. Tìm **upload/preview/inline insertion/rendering path**, MIME handling, sanitization, CSP/sandbox và origin.

### 23.4. SSR/headless browser cũng khác backend XML parser

Một service chuyển SVG/HTML/XML thành PDF có thể dùng browser headless hoặc native graphics library. Parser có thể tải assets theo network policy của renderer; kiểm **network egress, filesystem mounts, sandboxing và template/resource origin**, không chỉ XML entity flags.

### 23.5. XSS sau XML-to-HTML conversion

~~~javascript
// KHÔNG NÊN nếu label đến từ XML ít tin cậy:
preview.innerHTML = xmlDoc.querySelector("label")?.textContent ?? "";

// An toàn hơn khi chỉ cần text:
preview.textContent =
  xmlDoc.querySelector("label")?.textContent ?? "";
~~~

Một XML parser không mở external resources vẫn có thể đưa **XML text** tới HTML insertion sink sai. Đây là **output encoding/context** boundary khác XXE.

## 24. XInclude, XSLT và XML Schema: parser đầu tiên an toàn vẫn có thể chưa đủ

### 24.1. XInclude

XInclude có thể chèn nội dung từ nguồn khác khi bước processing được bật. XML chỉ được parse không đồng nghĩa XInclude tự được thực thi; **phải tìm code gọi XInclude processor hoặc library option**.

~~~text
XML parse -> DOM
  -> XInclude processing enabled?
  -> document may include remote/local referenced content
~~~

Nếu nghiệp vụ không cần XInclude, disable và test không có resource fetch. Nếu cần, dùng allowlist tài nguyên, resolver scoped, quotas và trust model riêng.

### 24.2. XML Schema imports/includes

XSD không chỉ là rule validation: schema có thể tham chiếu một schema khác qua `xs:include`, `xs:import` hoặc các cơ chế resolution. Nếu application chấp nhận `xsi:schemaLocation` của client làm nguồn tin tưởng, việc validate có thể chuyển thành **client-controlled schema/resource selection**.

### 24.3. Schema được đóng gói sẵn

Ưu tiên **trusted local schema registry/version**. Khi một XSD được import/include, dùng explicit trusted catalog hoặc resolver deny arbitrary resources; không cho fallback sang host/path do input quyết định.

### 24.4. XSLT stylesheet

XSLT xử lý document theo stylesheet, có thể dùng import/include hoặc khả năng tải document tùy engine/config. Nguồn stylesheet phải từ **server-owned artifact hoặc user-authorized isolated environment**. Chặn external DTD ở XML parse đầu **không tự tắt external stylesheet/resource access** trong transformer.

### 24.5. XPath/XQuery

Một XPath expression được build từ input vẫn là một **query syntax boundary** ngay cả khi XML DOM đã parse an toàn. Không ghép raw field vào XPath source; lựa chọn API có variable binding hoặc enum/allowlist compiled expressions tùy implementation.

### 24.6. Một pipeline cần nhiều chính sách

| Bước | Chính sách riêng |
| --- | --- |
| XML parse | Cấm DTD/external entity, resource limits. |
| Schema compile | Trusted XSD, external import/include restrictions. |
| Validation | Đúng schema, không follow client-selected locations. |
| XInclude | Disable hoặc allowlisted resolver. |
| XSLT | Trusted stylesheet, restricted imports/document/extension APIs. |
| XPath/XQuery | Biến/typed values, không nối query source. |
| DTO mapping | Allowlisted fields, object-level authz. |
| Output | HTML/URL/JSON/SQL/shell encoding hoặc parameterization đúng sink. |

## 25. XPath injection: XML data biến thành query source

### 25.1. Anti-pattern nối input vào XPath

~~~java
// KHÔNG NÊN: nếu userName được chèn vào XPath expression.
String xpath =
    "//user[name/text()='" + userName + "']";
Node found = (Node) xpathObj.evaluate(
    xpath, document, XPathConstants.NODE
);
~~~

Giá trị `userName` được đặt giữa quotes của XPath expression. Nếu input không được xử lý đúng ngữ cảnh, nó có thể thay đổi query semantics. **HTML escaping không giải quyết XPath injection.**

### 25.2. Ưu tiên variable binding hoặc tìm bằng DOM traversal

Với API hỗ trợ, **compile XPath cố định và truyền user value qua XPath variable resolver**. Khi use case đơn giản, chọn nodes theo một XPath **do code sở hữu**, rồi so sánh text bằng language-level equality.

~~~java
// Ví dụ ý tưởng: tìm users bằng XPath cố định,
// rồi so user-controlled value như data.
NodeList users = (NodeList) xpathObj.evaluate(
    "//user",
    document,
    XPathConstants.NODESET
);

for (int i = 0; i < users.getLength(); i++) {
    Node userNode = users.item(i);
    // Đọc trực tiếp field/name từ DOM bằng API an toàn;
    // so sánh với userName bằng equals trong code.
}
~~~

Đây là một **khung giải thích**, không phải parser/query implementation hoàn chỉnh. Với dữ liệu lớn, chọn API/variable binding phù hợp hiệu năng và namespaces.

### 25.3. Dynamic XPath path/namespace

Nếu client chọn `nodeName`, `attributeName`, XPath axis hoặc namespace prefix, đó là **query structure**, không chỉ string literal. Chọn từ **allowlist paths/namespaces do code định nghĩa**, không tìm một hàm escape phổ quát rồi chấp nhận arbitrary query.

### 25.4. XPath injection và XXE là hai lỗi khác nhau

XXE liên quan **tài nguyên/entity resolution khi xử lý XML**; XPath injection liên quan **dữ liệu bị diễn giải thành query syntax** sau hoặc trong xử lý. Một cuộc review tốt tách **evidence, controls và tests** cho hai ranh giới.

## 26. XML parser resource exhaustion và entity bombs

### 26.1. Không chỉ network/file leak

XML parser có thể gặp **exponential expansion, quadratic blowup, deeply nested elements, huge attributes/text nodes** hoặc document với rất nhiều siblings. Ngay cả khi không tải external entity, hệ thống vẫn có thể bị **availability issue** nếu không có budget.

### 26.2. DOM và streaming có bề mặt khác nhau

DOM giữ tree trong memory nên có thể tiêu tốn RAM theo document size. SAX/StAX stream giảm một số memory pressure nhưng handler có thể **accumulate content, recursion, list results hoặc DB writes** theo số events; không mặc định streaming = bounded.

### 26.3. Những giới hạn nên kiểm

- Request bytes và decompressed bytes trước parser.
- Max XML depth, entity expansion count/characters và attribute length.
- Max total nodes và total text bytes được chấp nhận.
- Timeouts/cancellation và memory/cpu worker budgets.
- Limits cho XML schema validation/XSLT execution.
- Network/file access và egress restrictions.
- Max output size, DB calls/rows và queue retries.

### 26.4. Đừng mở “huge” mode vô điều kiện

`huge_tree=True` (lxml), `LIBXML_PARSEHUGE` (PHP/libxml) và `XML_PARSE_HUGE` (libxml2) có thể nới một số giới hạn bảo vệ. Nếu không có business requirement được định lượng, reviewer nên coi việc bật chúng cho user XML là **dấu hiệu cần giải trình và test riêng**.

### 26.5. Log cũng có thể gây amplification

Một XML exception có thể chứa raw input, system IDs hoặc nhiều nested details. Không ghi toàn bộ XML/DOM/stack vào public response hay centralized log mặc định; dùng **reason code, size, parser path, request ID và controlled evidence store**.

## 27. Chính sách “an toàn” phải gắn với use case

### 27.1. Chọn policy theo hợp đồng

| Use case | Policy hợp lý để xem xét | Cần review thêm |
| --- | --- | --- |
| Invoice XML từ khách | Không DOCTYPE/external resource, strict XSD/DTO. | Authorization, field mapping, output sinks. |
| RSS/Atom từ feeds công khai | Deny external resolution, URL allowlist ở fetcher, quotas. | SSRF, redirects, content to HTML. |
| SAML authentication | Harden parser, trusted schema/signature pipeline. | Signature wrapping, assertion selection, replay, authz. |
| User SVG upload | Không tự cho active document; sanitize/isolate. | MIME serving, CSP, network/file egress. |
| Server-owned static config | Pin file/version/permissions, controlled parser. | Dependency substitution, config tampering, secrets. |
| User-owned XML/XSLT editor | Parsing/preview cô lập, resource deny, quotas. | Editor authorization, diagnostics, template execution. |
| DOCX/XLSX conversion | Archive plus XML quotas, library sandbox. | ZIP bombs, macros/formulas, file/network effects. |
| SOAP client/server | Secure framework parser và binding config. | WSDL import, signatures, downstream calls. |

### 27.2. Không coi mọi DOCTYPE là nhu cầu xấu

Một số workflows legacy cần DTD nội bộ. Khi đó **“reject all DOCTYPE” có thể không khả thi**; thay bằng **strictly controlled local DTD allowlist/catalog, no arbitrary entity resolution, resource limits và sandbox**. Tuy nhiên exception phải được tài liệu hóa, có owner và test behavior, không chỉ bật external DTD “để chạy được”.

### 27.3. Đánh giá risk theo quyền của process

Một parser trong một container test đọc sample XML có tác động khác parser trong worker có secret volumes, internal network và credentials. Giảm **filesystem mounts, outbound egress, metadata access, service privileges** là defense in depth hữu ích nhưng không thay việc cấu hình parser đúng.

### 27.4. Không dùng một flag để chứng minh nhiều điều

`DTD disabled` không chứng minh XSLT stylesheet trusted; `Schema valid` không chứng minh authorization; `No network` không chứng minh không đọc local file; `Safe HTML escaping` không chứng minh XPath query safe. **Mỗi interpreter boundary cần một security assertion và một test oracle riêng.**

## 28. Quy trình code review từng bước: từ keyword đến bằng chứng

### Bước 1 — Xác định ranh giới thay đổi

Pull request có thêm XML upload/import, một SOAP/SAML dependency, XML-to-JSON converter, SVG renderer hoặc XSLT feature không? Chỉ kiểm file thay đổi là chưa đủ nếu đường data đi qua library/config ở nơi khác. Lập danh sách **affected paths** và những call site liên quan.

### Bước 2 — Liệt kê sources và consumers

Tìm request endpoints, file readers, queue consumers, URL fetchers, object-storage imports, cron jobs và XML-in-archive parts. Với mỗi source, ghi actor/tenant có thể tác động, kích thước tối đa, content type và khi nào data được xử lý.

### Bước 3 — Tìm parser/schemas/transformers

Search constructors, parse/unmarshal/read methods, XML framework bindings và dependency wrappers. Đừng chỉ tìm `DocumentBuilderFactory` rồi bỏ qua `JAXB Unmarshaller` hoặc file converter; cần **actual parser path**.

### Bước 4 — Truy vết cấu hình có hiệu lực

Ai tạo parser? Options được đặt trước parse hay không? Có fallback parser mặc định? Resolver được set ở đâu? Provider/version nào chạy ở production? Code path có bypass helper bảo mật không?

### Bước 5 — Phân biệt các lớp external resource

Xác định DTD/external general entities, external parameter entities, schema imports/includes, XInclude, XSLT stylesheet imports/`document()` và custom resolvers. Mỗi lớp có thể tạo I/O riêng; **đừng cho rằng một cờ khóa tất cả**.

### Bước 6 — Theo dõi dữ liệu sau parse

XML fields có được chuyển sang SQL/NoSQL, XPath/XQuery, shell commands, URLs, template source hoặc HTML sinks không? XML parsing là bước chuyển bytes → data structures; injection có thể xảy ra **ở interpreter kế tiếp**.

### Bước 7 — Đánh giá tài nguyên và privileges

Parser process có access tới secrets, local files hoặc internal networks? Có quotas về bytes/depth/entity expansion, thời gian, worker concurrency và output size không? Có rate limiting cho endpoint/tenant không?

### Bước 8 — Thiết kế test oracle

Tạo XML fixtures **không chứa dữ liệu thật**, kiểm parser reject DOCTYPE, không gọi external resolver/network, không tự expand entities ngoài budget và không có side effects. Với schema/XSLT, thêm tests riêng. Với XPath/SQL/HTML, test đúng downstream sink.

### Bước 9 — Ghi finding theo bằng chứng

Không kết luận “XXE vulnerable” chỉ vì thấy một `parse()`; không kết luận “safe” chỉ vì thư viện được cập nhật. Mô tả source controllability, parser/config, path, impact, missing control và test/reproduction trong môi trường cho phép.

### Bước 10 — Sửa và khóa hồi quy

Ưu tiên **cấu hình deny DTD/external resolution, trusted schema/stylesheet resources, quotas và typed downstream APIs**. Thêm regression tests, liên kết dependency version/provider và chạy trong CI; xác minh những code paths khác cũng dùng secure factory hoặc wrappers đã được kiểm.

## 29. Tìm parser qua call graph và data-flow tracing

### 29.1. Ví dụ call chain Java

~~~text
@PostMapping("/import/xml")
  -> ImportController.upload(file)
  -> ImportService.importInvoice(bytes)
  -> InvoiceXmlAdapter.read()
  -> DocumentBuilderFactory.newInstance()
  -> DocumentBuilder.parse(InputStream)
  -> mapInvoice(document)
  -> repository.save(...)
~~~

Những câu hỏi có thể đặt trực tiếp:

- `bytes` đến từ user hay trusted queue?
- Factory được tạo ở `InvoiceXmlAdapter` có gọi secure helper không?
- Trước `parse` có byte limit và khi parse có DOCTYPE denial không?
- `mapInvoice` có lấy nested fields làm tenant/role hoặc query source không?
- Khi parser error, controller trả generic message hay stack/source?

### 29.2. Ví dụ parser nằm trong dependency

~~~text
POST /saml/callback
  -> SAMLController.accept(assertion)
  -> SAMLService.verifyAndExtract()
  -> VendorLibrary.decode()
  -> internal XML parser (not visible in app code)
  -> signed assertion selection
~~~

Trong trường hợp này, reviewer phải xác định **version/secure configuration của SAML library** và test cả XXE/resource access lẫn signature/authorization, không tự dùng simple DOM parser tests thay cho toàn bộ SAML security.

### 29.3. Tìm bằng data types/streams

Một argument `InputStream`, `Reader`, `byte[]` hoặc `File` từ HTTP không tự nói nội dung XML. Theo dõi **callee** và các overloads: `InputStream` có thể được chuyển tới XPath/DOM, decoder hoặc third-party native image converter. Nếu static search không thấy parser, hãy khảo sát **application architecture/data flow** chứ không chỉ regex thêm tên.

### 29.4. Hạn chế của static analysis

Static taint tracking có thể không hiểu reflection, dependency internals, dynamic dispatch, native bindings hoặc runtime provider selection. Một tool báo “tainted XML to parser” là **candidate cần triage**, không phải bằng chứng external entity resolution đã thành công.

### 29.5. Hạn chế của dynamic tracing

Dynamic test có thể chỉ đi qua một feature flag/overload, dùng khác provider hoặc không kích hoạt validation/XInclude path. Vì vậy kết luận nên kết hợp **source review, effective config verification và test coverage** theo đường code thật.

## 30. Test oracle: làm sao biết parser thực sự không gọi external resolver?

Một unit test nên phân biệt: **parser từ chối tài liệu**; **parser nhận tài liệu nhưng không truy cập tài nguyên ngoài**; và **resource được yêu cầu nhưng bị chặn ở lớp network**. Trường hợp cuối chưa chứng minh parser policy đã đúng.

### 30.1. Dùng entity canary không chứa secret

~~~xml
<?xml version="1.0"?>
<!DOCTYPE message [
  <!ENTITY sample "TEST_ONLY_VALUE">
]>
<message>&sample;</message>
~~~

Đối với một contract **cấm DOCTYPE hoàn toàn**, test oracle là **từ chối ở parser**, không phải accept rồi chỉ thay content. Không cần cho XML trỏ đến file nhạy cảm thực.

### 30.2. Python/defusedxml test

~~~python
import pytest
from defusedxml.common import DefusedXmlException

def test_doctype_is_rejected():
    raw = (
        b'<?xml version="1.0"?>'
        b'<!DOCTYPE message ['
        b'<!ENTITY sample "TEST_ONLY_VALUE">'
        b']>'
        b'<message>&sample;</message>'
    )

    with pytest.raises(DefusedXmlException):
        parse_untrusted_xml(raw)
~~~

Đoạn test giả định `parse_untrusted_xml` là hàm ở mục 18 và `pytest` đã có trong test environment. Nó chứng minh policy **reject DTD** ở đường hàm đó; không tự chứng minh mọi parser khác hoặc XSLT/schema path đều bị khóa.

### 30.3. Test external resolver với spy

Đối với use case cho phép một số DTD, thay external resolver bằng **spy/deny resolver** trong test sandbox và assert:

- Resolver không được gọi với arbitrary system ID theo policy cấm hoàn toàn.
- Với allowed catalog, chỉ có những identifier → local immutable artifact được whitelist.
- Không có outbound HTTP/file access ngoài sandbox.
- Invalid resource reference gây **safe rejection**, không fallback thành permissive parser.
- Response/log không chứa source/path/secret.

Không dùng real metadata endpoints, file bí mật hoặc internet ngoài phạm vi cho phép trong tests. Tên URI canary phải **không dẫn tới bất kỳ hệ thống thực nào**, hoặc được xử lý hoàn toàn bởi test double.

### 30.4. Java/XMLUnit-style tests

Nếu test Java DOM ở mục 14, kiểm một XML có DOCTYPE bị reject, một XML thường được parse và namespace handling đúng. Test exception category theo **provider** thay vì assert raw message text, vì message có thể chứa path/source hoặc khác nhau theo JDK.

### 30.5. .NET tests

Với `DtdProcessing.Prohibit`, kiểm XML có DOCTYPE ném exception thích hợp; XML không có DTD được parse. Kèm test `MaxCharactersInDocument` và rejected XML không trigger business-side effects. Không giả định message của `XmlException` luôn giống nhau qua .NET versions.

### 30.6. Tách network isolation khỏi parser assertion

Test trong container **không có internet** là defense in depth. Nhưng nếu parser vẫn cố resolve external URI mà network trả lỗi, cấu hình parser có thể vẫn permissive. Dùng **resolver spy/trace** để phân biệt attempt và successful fetch; chỉ tuyên bố điều thực sự đo được.

## 31. Test matrix cho XML parser discovery và hardening

| Test surface | Fixture/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Simple XML | Một document với elements/attributes hợp lệ | Parse đúng theo schema/DTO. |
| Missing required field | Không có element bắt buộc | Reject theo contract, không side effect. |
| Malformed XML | Sai closing tag/quote | Safe parser error, không stack leak. |
| XML with DOCTYPE | Internal DTD nhỏ | Reject nếu contract cấm DTD. |
| External DTD reference | URI canary do test double kiểm soát | Không fetch ngoài allowlist; policy quyết định reject. |
| External general entity | Canary reference, không real file | Không resolve external content. |
| External parameter entity | Test sandbox, spy resolver | Không bypass external entity restrictions. |
| Internal entity expansion | Bounded fixture | Không mở rộng vô hạn; quota hoạt động. |
| Deep nesting | Trong và ngoài depth budget | Controlled reject/timeout, không crash. |
| Very wide XML | Nhiều siblings/nodes trong cap | Node/memory/CPU budget. |
| Long attribute | Vượt schema/size policy | Controlled rejection. |
| Huge text | Vượt allowed text length | Controlled rejection. |
| Namespace variants | Prefix đổi nhưng namespace URI hợp lệ | Business interpretation đúng. |
| Unknown namespace | URI không được phép | Reject hoặc xử lý theo schema. |
| Duplicate logical identifiers | Hai elements trùng ID | Auth/signature handling không nhầm target. |
| XSD import | Schema tham chiếu nguồn ngoài | Chỉ allowed trusted schema dependencies. |
| Client schemaLocation | XML gợi ý schema URL | Không tự tải arbitrary client URL. |
| XInclude | Include instruction trong test fixture | Không xử lý nếu không được phép. |
| XSLT stylesheet | Stylesheet controlled vs untrusted | Deny external includes/document as policy. |
| XPath source | User value có ký tự quote | Không thay XPath grammar. |
| SQL sink | XML value tới persistence | Bound parameters; no raw SQL. |
| HTML sink | XML text giống markup | Render như text hoặc sanitized rich HTML. |
| SVG upload | SVG như image/inline/preview | Origin/sandbox/MIME policy theo mode. |
| OOXML archive | ZIP chứa XML parts | ZIP + XML budgets cả hai hoạt động. |
| SOAP request | Envelope từ client ít quyền | Framework parser hardened; authz đúng. |
| SAML assertion | Kịch bản data/signature synthetic | Verify đúng signed subtree, deny external resources. |
| XML from queue | Stored XML được worker parse | Không giả định queue là trusted. |
| XML parser fallback | Security feature unsupported | Fail closed, không parser mặc định. |
| Different provider | JDK/library version khác | Effective security semantics vẫn đạt. |
| Parser reuse | Đồng thời/sequential requests | Không cross-request resolver/state leaks. |
| Error response | Parser/DTD/schema failure | Generic code, không path/stack/contents. |
| Logging | XML chứa fake secret marker | Không ghi nguyên payload/secret. |
| XML-to-JSON | Mapper nhận unknown nested fields | Strict DTO, không mass assignment. |
| Output size | Một tài liệu tạo output lớn | Budget and cancellation. |
| URL resolution | Network disabled in sandbox | Không có resolution attempt ngoài policy. |
| Content type | XML dưới media type sai | Contract reject; không parser confusion. |
| Valid business file | Hợp đồng đang hỗ trợ | Không false-positive do hardening. |

### 31.1. Những gì một test “pass” không thể khẳng định

Một test cấm external DTD qua DOM **không chứng minh** SAX/StAX/XSLT không có đường I/O. Một test không có HTTP request có thể chỉ vì **fixture không kích hoạt path** hoặc network đã bị chặn. Ghi rõ **scope, parser/provider, config và assertion**.

### 31.2. Positive tests quan trọng

Một lần hardening có thể làm hỏng XML namespaces, local catalogs được cấp phép hoặc hệ SOAP legacy. Test phải xác nhận **tài liệu hợp lệ vẫn parse và xử lý đúng**, không chỉ đảm bảo mọi XML đều bị reject.

### 31.3. Bằng chứng nên có trong PR

Nêu vị trí parser creation/call site, security settings, test IDs cho DTD/external resolution/limits, dependency version và những processing stages không thuộc scope. Không cần đính kèm raw secret hay external URL thực để làm bằng chứng.

## 32. Triage: phát hiện nào cần ưu tiên trước?

### 32.1. Các yếu tố xếp hạng

1. **Controllability:** external user có thể gửi XML trực tiếp không?
2. **Parser capability:** có external resolution/DTD/transformer features không?
3. **Privilege:** process có secret volumes, internal network, cloud credentials?
4. **Reachability:** route/job thực sự được gọi từ production?
5. **Consumer impact:** dữ liệu có được gửi lại, lưu log, dùng cho authz hoặc gọi API?
6. **Business sensitivity:** SAML/login, invoice/payment, admin dashboard, user docs.
7. **Coverage:** có test cho actual runtime/provider không?
8. **Mitigations:** network/file sandbox, quotas, authz, CSP/output encoding.
9. **Exploit prerequisites:** cần user identity, quyền upload, một job phụ trợ?
10. **Unknowns:** parser hidden ở native dependency hay factory config bị thiếu?

### 32.2. Ví dụ ưu tiên

| Trường hợp | Ưu tiên điều tra tham khảo | Lý do |
| --- | --- | --- |
| Untrusted XML upload vào worker có network/secret access, parser options không rõ | Rất cao | External resource permissions rộng, direct reachability. |
| SAML XML parser trong login flow không rõ cấu hình/signature checks | Rất cao | Authentication boundary. |
| Static trusted XML config build-time với parser đã bị khóa và test | Thấp hơn | Controllability ít, behavior được kiểm. |
| XML-only library import chưa hề được gọi ở production | Thấp hơn nhưng cần inventory | Chưa xác minh reachability, không mặc định high severity. |
| SVG preview qua native library có network/file access không rõ | Cao | Parser hidden + high capability converter. |
| Parser deny DTD nhưng XSLT nhận user stylesheet | Cao | Secondary interpreter boundary. |

**Đây là ví dụ đánh giá**, không phải severity scores tự động cho một tổ chức. Cần evidence và impact cụ thể trước khi khẳng định có vulnerability/exploitation.

### 32.3. Phân biệt “cần kiểm” với “lỗ hổng xác nhận”

Một parser call thiếu explicit flags có thể là finding **NEEDS_VERIFICATION**, không nhất thiết là XXE đã được khai thác. Lỗi được xác nhận khi code/runtime behavior cho thấy input ít tin cậy **có thể kích hoạt external resource access hoặc xử lý không an toàn ngoài contract**, và môi trường/đường gọi phù hợp.

## 33. Case study: invoice importer gọi Java DOM parser mặc định

### 33.1. Bối cảnh

Một API nhận invoice XML từ đối tác. Controller chuyển stream vào `InvoiceImporter`; lớp này tạo `DocumentBuilderFactory` và gọi `parse` mà không cấu hình chính sách.

~~~java
// Phiên bản cũ cần review (minh họa).
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
Document document = f.newDocumentBuilder().parse(stream);
~~~

### 33.2. Điều tra cần làm

- Partner có thể kiểm toàn bộ XML body hay chỉ fields đã được gateway ký/validate?
- Runtime/provider nào thực thi DOM parser?
- Parser có tải DTD/external resources không?
- Worker có mount secrets hoặc truy cập internal network?
- Có XSD/schemaLocation/XSLT/XPath nào chạy tiếp?
- Invoice mapping có tự lấy tenant/account từ XML thay vì actor context?
- Error path có trả stack, local path hay raw XML?

### 33.3. Sửa dự kiến

Tạo factory hardened **cấm DOCTYPE** nếu invoice contract không cần DTD; deny external general/parameter/Dtd access; fail closed nếu configuration unsupported; dùng explicit resolver policy, size/depth budget, schema từ trusted registry và DTO mapping đúng authz.

### 33.4. Test

Dùng XML thường, một XML có internal DTD và test resolver spy với canary URI thuộc lab. Kỳ vọng **XML thường parse thành công; DTD bị reject; không external resolution attempts**. Kiểm repository spy không có invoice writes khi parse/schema thất bại.

### 33.5. Kết luận

Tìm `DocumentBuilderFactory` là **bước bắt đầu**, không phải kết luận. Chỉ sau khi xác định caller/stream, effective options, downstream operations và tests mới có thể đánh giá rủi ro đầy đủ.

## 34. Case study: SAML library không xuất hiện chữ “XML” ở controller

### 34.1. Bối cảnh

Controller nhận SAML response rồi gọi:

~~~java
// API minh họa; không phải code của một thư viện cụ thể.
Principal principal = samlVerifier.verify(encodedResponse);
~~~

Controller không chứa `XMLParser`, nhưng SAML assertion được biểu diễn bằng XML. Parser có thể nằm trong security framework hoặc third-party dependency.

### 34.2. Hướng review

1. Xác định phiên bản SAML stack đang dùng và parser/provider.
2. Kiểm framework hardening chống external entities và resource fetching.
3. Kiểm signature validation, đúng element được ký, ID handling và canonicalization.
4. Kiểm tenant/issuer/audience, time window và replay controls.
5. Kiểm logs/exception không lộ assertion contents/PII.
6. Dùng **synthetic signed fixtures** được phép, không dùng assertion thật của khách hàng.

### 34.3. Vì sao XML parser settings chưa đủ?

Một SAML document không có XXE vẫn có thể chứa **hai assertions với cách chọn/kiểm chữ ký khác nhau** nếu implementation sai. Đây không phải cùng vulnerability với XXE; review cần bao gồm **authentication semantics** bên cạnh parse policy.

## 35. Case study: parser DOM an toàn nhưng XSLT tiếp tục tải tài nguyên

### 35.1. Bối cảnh

Ứng dụng parse một XML bằng factory chặn DTD, rồi chuyển Document đến `TransformerFactory` để tạo HTML/PDF:

~~~text
User XML
  -> Hardened DOM parser (DOCTYPE denied)
  -> TransformerFactory configured separately
  -> Stylesheet imports/external document access?
  -> HTML renderer / PDF
~~~

### 35.2. Lỗi review thường gặp

Reviewer nhìn thấy `disallow-doctype-decl=true` và dừng, trong khi stylesheet source hoặc `URIResolver` của transformer có thể tải tài nguyên khác. **Không khẳng định một transformer chắc chắn tải nguồn ngoài**; cần xác minh config, stylesheet và effective runtime.

### 35.3. Khắc phục

- Chỉ dùng trusted stylesheet IDs/assets.
- Restrict external DTD/stylesheet access và custom URI resolvers.
- Đặt network/file sandbox cho renderer.
- Bounded transform output/runtime.
- Review HTML output sink và URL/resource loading sau transform.

### 35.4. Test

Dùng test stylesheet không phụ thuộc external resource để xác nhận chức năng thường; dùng resolver spy với synthetic URI không tồn tại ngoài lab để chứng minh policy deny resource fetch. Kiểm endpoint không rò source/path/stack khi transformer gặp lỗi.

## 36. Case study: SVG upload qua native image converter

### 36.1. Bối cảnh

Ứng dụng nhận SVG và gọi:

~~~text
convertUserImage(uploadedFile)
  -> native graphics library
  -> XML parsing and resource resolution
  -> thumbnail/PDF output
~~~

Source code web không khởi tạo DOM/SAX parser, nhưng native converter có thể dùng XML parser hoặc các loaders khác.

### 36.2. Cách tìm

Tìm **image processing package/import**, call sites xử lý `image/svg+xml`, thumbnail/PDF conversion, renderer process permissions và native dependency versions. Đừng giả định vì upload đuôi `.svg` nên file được browser render trực tiếp; xác định actual pipeline.

### 36.3. Các biện pháp phù hợp

- Nếu sản phẩm không cần SVG, chỉ chấp nhận raster formats đã được xác định.
- Nếu cần, dùng sanitizer/converter được duy trì và có chính sách, isolate worker, hạn chế filesystem mounts và egress.
- Cấu hình entity/DTD external resolution ở parser thực nếu có.
- Giới hạn kích thước XML, rendered image dimensions, CPU/memory/time, output size.
- Serve/preview với MIME, sandbox/origin và caching policy phù hợp.

### 36.4. Test

Dùng SVG fixture an toàn và network canary từ test double. Xác minh không có local/network resource fetch ngoài policy, không crash, ảnh hợp lệ vẫn xử lý và không lưu raw SVG vào log/dashboard dưới dạng executable HTML.

## 37. Kết quả review nên được viết như thế nào?

Một finding có thể trình bày ngắn gọn nhưng đủ kiểm chứng:

~~~text
Finding: XML-PARSER-CONFIG-001
Title: Untrusted XML reaches parser without verified DTD policy

Source:
  Invoice upload API (partner-controlled body)
Parse call:
  InvoiceXmlAdapter.read(...) -> DocumentBuilder.parse(...)
Effective configuration:
  Parser provider/version not yet confirmed; no verified DTD deny
Secondary operations:
  XSD validator + XML to DTO mapping
Impact hypothesis:
  Potential external-resource/expansion risk, subject to runtime test
Required action:
  Inspect effective provider; enforce DTD/external deny; add resolver spy tests
Evidence:
  Call chain, source references, test plan
Status:
  NEEDS_VERIFICATION
~~~

Đây là **mẫu báo cáo giả định**. Đừng viết “XXE confirmed” khi mới có nghi vấn thiếu config; cũng đừng viết “not exploitable” chỉ vì network sandbox của một môi trường thử đã chặn request.

### 37.1. Điều gì làm finding có giá trị?

- **Chính xác source**, actor và khả năng điều khiển XML.
- **Đúng parser instance**, provider/version và config.
- **Ranh giới nguy hiểm**: DTD, resolver, XSLT/XSD hoặc downstream injection.
- **Bằng chứng có thể tái hiện** với fixture vô hại, không chứa credentials/real secrets.
- **Action cụ thể** và test oracle để chứng minh sửa lỗi.

### 37.2. Độ ưu tiên không thay chứng cứ

Một luồng SAML có thể ưu tiên review rất cao vì ảnh hưởng auth, nhưng finding vẫn phải phân biệt **đường parser chưa xác minh** với **lỗ hổng đã xác nhận**. Việc báo cáo đúng mức giúp đội xử lý vừa nhanh vừa không làm loãng tín hiệu.

## 38. Những ngộ nhận phổ biến khi tìm XML parser

**“Không có `parseXml` trong controller nghĩa là không nhận XML.”** Sai. Framework binders, SOAP/SAML libraries, SVG/Office converters và native dependencies có thể parse gián tiếp.

**“Chỉ cần tìm `DocumentBuilderFactory` là đủ.”** Sai. Java còn SAX/StAX, JAXB, SchemaFactory, TransformerFactory và nhiều XML libraries khác.

**“Dùng streaming parser thì không có XXE.”** Không thể kết luận chung. SAX/StAX/pull parsers vẫn có entity/DTD/configuration behavior và callbacks riêng.

**“XML Schema validation tự ngăn XXE.”** Sai. Parser và schema loader có thể tải DTD/import/include nếu không được kiểm; schema-valid không đồng nghĩa resource-safe.

**“`no_network` hoặc `LIBXML_NONET` chặn mọi XXE.”** Không. Local file loading, custom resolver và other processing stages cần kiểm riêng.

**“`setExpandEntityReferences(false)` trong Java là đủ.”** Không. Cần DOCTYPE/DTD/external general/parameter policies và effective resolver behavior.

**“Chỉ tắt external-general-entities là đủ.”** Không. External parameter entities và external DTD loading là những đường cần review độc lập.

**“Parser có cờ `secure_processing` thì tất cả I/O đều bị cấm.”** Không. Secure-processing features thường là defense in depth và có semantics/limits tùy provider; không thay explicit restrictions.

**“Cấu hình parser ở factory nào cũng áp vào mọi parser.”** Sai. Cần chứng minh builder/reader được tạo từ **đúng factory đã cấu hình**.

**“Security feature unsupported thì có thể bỏ qua để ứng dụng tiếp tục hoạt động.”** Không với untrusted XML nếu property bắt buộc. Phải fail closed hoặc thay provider.

**“XML được lấy từ database nên tin cậy.”** Không. Nó có thể là stored user upload hoặc imported feed chưa được kiểm theo parser hiện tại.

**“XML do service nội bộ gửi không thể độc hại.”** Không. Trust boundary có thể bắt đầu từ đối tác hoặc user trước khi dữ liệu tới internal queue.

**“XML có predefined entities phải bị cấm hết.”** Không. `&amp;` và `&lt;` là phần bình thường của XML text; điều cần kiểm là DTD/entities ngoại vi và expansion policy.

**“Cấm DOCTYPE chắc chắn ngăn mọi resource loading.”** Không. XInclude, XSLT imports/document hoặc XML Schema imports/includes có loaders riêng.

**“Không thấy network traffic nghĩa là parser đã deny external entities.”** Không. Test có thể chưa kích hoạt resolver; network sandbox có thể chặn attempt. Cần kiểm behavior và resolver spy.

**“Một URI canary ngoài internet là cách test tốt nhất.”** Không. Dùng synthetic fixtures và test doubles trong sandbox, không tạo I/O tới hệ thống ngoài phạm vi.

**“XSLT chỉ là formatting, không có quyền I/O.”** Không mặc định. Stylesheet/document import và extensions có thể cung cấp chức năng khác, tùy engine/version/config.

**“XPath chỉ đọc XML nên không thể injection.”** Sai. Nếu user value được nối thành XPath expression, nó được diễn giải như **query syntax**.

**“HTML escaping là cách chống XPath injection.”** Sai. HTML và XPath có grammars khác nhau; dùng variable binding hoặc compiled expressions/typed traversal.

**“SAML parser không XXE nghĩa là authentication an toàn.”** Không. Signature wrapping, ID selection, audience, issuer và replay controls vẫn phải review.

**“SVG luôn chỉ là ảnh tĩnh.”** Không có kết luận chung. Behavior phụ thuộc cách serve/embedding và renderer/library.

**“XML trong DOCX/XLSX không cần review vì file được nén.”** Không. Archive có XML parts và nhiều parsers/transformers có thể được kích hoạt sau decompression.

**“Python `ElementTree`, `lxml` và `defusedxml` có cùng security defaults.”** Không. API/runtime/backend/options khác nhau và thay đổi theo version.

**“JavaScript XML parser chắc chắn không truy cập file vì code là Node.”** Không thể khẳng định. Một số packages dùng native bindings hoặc resolver và có permissions của process.

**“Go `encoding/xml` tự fetch external DTD giống mọi libxml2 parser.”** Không đúng đối với standard library mặc định; cần review actual library/wrappers thay vì áp giả định từ runtime khác.

**“PHP `LIBXML_NOENT` nghĩa là không cho entity.”** Không. Nó là entity substitution flag; hiểu nhầm tên có thể tạo cấu hình không đúng mục tiêu.

**“Dùng `LIBXML_PARSEHUGE` là sửa lỗi parser quá chặt.”** Không nên với untrusted XML khi chưa có budget/authorization; nó có thể nới một số giới hạn bảo vệ.

**“Một success response chứng minh XML parser an toàn.”** Không. External I/O hoặc side effects có thể xảy ra trước khi response; cần spy/trace và state assertions.

**“Một 400 response chứng minh không có issue.”** Không. Application có thể reject sau khi đã gửi network request hoặc ghi DB.

**“Chỉ review parser là xong.”** Không. XML text có thể tiếp tục thành SQL, XPath, shell, HTML, URL hoặc prompt instructions.

**“Có XML parser trong dependency thì chắc chắn là vulnerability.”** Không. Cần biết reachability, input provenance, effective config và impact.

**“Không có test nào fail nghĩa là mọi XML surfaces đã được bảo vệ.”** Không. Coverage có thể chỉ chạm DOM, bỏ qua SAX, schema, native converter hoặc consumers khác.

**“Càng in nhiều raw XML vào logs càng giúp điều tra.”** Không. Raw XML có thể chứa PII/secrets, tạo log amplification hoặc stored XSS trong dashboard.

## 39. Checklist code review “Find XML parser” trước khi merge

1. **Scope:** PR thay đổi luồng XML, file upload, document preview hay dependency nào?
2. **Sources:** Có liệt kê HTTP, SOAP, SAML, queue, DB, feeds, archive/XML parts?
3. **Controllability:** Ai điều khiển XML bytes, schema/stylesheet và URI?
4. **Call chain:** Source đã được nối tới actual parse call site?
5. **Dependency internals:** Framework/native parser hidden được xác định?
6. **Parser family:** DOM/SAX/StAX/pull/mapper/schema/transformer được phân loại?
7. **Runtime/version:** Đã xác định provider và library version production?
8. **Factory:** Chính parser instance có dùng security-configured factory?
9. **Timing:** Flags được đặt trước builder/reader creation/parse?
10. **Fail closed:** Unsupported settings không bị ignore?
11. **DOCTYPE policy:** Cấm nếu business XML không cần DTD?
12. **External general entities:** Đã deny/verify?
13. **External parameter entities:** Đã deny/verify?
14. **External DTD:** Có cấm load và không fallback arbitrary URL?
15. **Internal expansion:** Entity expansion/node/character limits đã được kiểm?
16. **Resolver:** Có deny-all hoặc scoped trusted catalog; không arbitrary I/O?
17. **Network:** Parser và worker có egress controls phù hợp?
18. **Filesystem:** Parser/worker không có file/secret mounts không cần thiết?
19. **“No network”:** Không nhầm với local file deny?
20. **XML catalogs:** Mappings pinned/immutable, no fallback arbitrary access?
21. **XInclude:** Có bị disable hoặc quản lý riêng?
22. **XSD selection:** Schema từ trusted registry, không từ client location?
23. **XSD dependencies:** Imports/includes được restrict?
24. **XSLT source:** Stylesheets thuộc quyền code/editor có kiểm soát?
25. **XSLT I/O:** External stylesheet/document/extension capabilities bị giới hạn?
26. **XPath/XQuery:** Dynamic expressions không nối untrusted strings?
27. **SAML:** Signature/canonicalization/ID selection/authorization được review riêng?
28. **SVG:** Upload, inline/embedded preview và MIME/origin policy đúng?
29. **OOXML:** Có ZIP extraction/decompression controls và XML part restrictions?
30. **HTTP bytes:** Upload/body limits trước parse?
31. **Parser resources:** Depth, nodes, attributes, entities, time và memory quotas?
32. **Streaming:** Handler không tự accumulate unbounded events/side effects?
33. **Concurrency:** Parser pooling/reuse/thread safety được xác minh?
34. **DTO mapping:** Parsed XML không sửa privileged fields tùy ý?
35. **Authorization:** Tenant/actor context không lấy quyền trực tiếp từ XML?
36. **SQL/NoSQL:** Parameterization và server-owned query grammar?
37. **Output:** XML text tới HTML/URL/CSS/template sinks được xử lý đúng context?
38. **Error handling:** Không public path/source/stack/secret khi parse lỗi?
39. **Logging:** Không raw XML/URI/credentials trong logs/APM theo mặc định?
40. **Test fixtures:** Dùng synthetic XML và URI canary sandbox?
41. **DTD test:** Policy reject DOCTYPE được chứng minh trên parser thật?
42. **Resolver test:** Zero unauthorized resource resolution attempts?
43. **Schema/XSLT tests:** Secondary processor I/O có oracle riêng?
44. **Positive tests:** XML hợp lệ vẫn parse và map đúng?
45. **Side effects:** Reject không để lại DB/network/job side effects?
46. **Provider drift:** Tests chạy trên version/runtime deployment thực?
47. **Coverage:** Tất cả parser paths đều có owner và test?
48. **Finding status:** Unknown/needs verification khác confirmed vulnerability?
49. **Remediation:** Fix đúng parser/transformer instance, không chỉ sửa một code path?
50. **Regression:** Có test trong CI và theo dõi khi dependency upgrade?

### 39.1. Ghi cách chứng minh từng checklist item

Checklist không nên chỉ là một chuỗi checkbox. Với những item rủi ro cao, ghi **file/function, config/feature, test name và runtime/provider**. Nếu không có bằng chứng, để **NEEDS_VERIFICATION** thay vì đánh PASS.

### 39.2. Mẫu mini-review comment

~~~text
XML parsing path: HTTP upload -> ImportService -> DOM builder
Current evidence: secure factory exists, but parse call uses another builder
Risk: security flags may not apply to actual untrusted XML
Recommendation: use one secure factory path, deny DOCTYPE/external access,
                fail closed, add canary resolver and schema regression tests
Status: ACTION_REQUIRED
~~~

Comment mô tả **lỗi liên kết factory trong một ví dụ giả định**, không khẳng định có XXE đã được khai thác. Reviewer vẫn cần quan sát actual runtime behavior nếu muốn kết luận tác động.

## 40. Câu hỏi tự đánh giá

**Câu 1.** Tại sao nhiệm vụ “Find XML parser” không dừng ở grep `XMLParser`?

**Trả lời:** Nhiều XML parsers nằm sau framework binders, JAXB, SOAP/SAML, SVG/Office converters hoặc native dependencies. Phải kết nối source-first và sink-first đến actual parse call, provider và configuration.

**Câu 2.** Một XML parser sử dụng `no_network=True` có bảo đảm không đọc local file không?

**Trả lời:** Không. Network deny có thể không chặn file-based resolution hoặc custom resolver; cần explicit DTD/entity/resource policy và test behavior.

**Câu 3.** XML Schema validation có tự loại XXE không?

**Trả lời:** Không. XML parser và schema compilation/validation có thể load external resources qua DTD, imports/includes hoặc resolver; phải cấu hình từng tầng.

**Câu 4.** Trong Java, chỉ đặt flags ở một `DocumentBuilderFactory` đủ chưa?

**Trả lời:** Chưa nếu parse call dùng builder tạo từ factory khác, hoặc có SAX/StAX/JAXB/parser ẩn riêng. Phải chứng minh **effective parser instance** và test trên provider thật.

**Câu 5.** Điều gì xảy ra nếu security feature không được parser hỗ trợ?

**Trả lời:** Nếu feature bắt buộc để an toàn với untrusted XML, phải **fail closed** hoặc dùng provider được kiểm chứng; không catch rồi bỏ qua để parser chạy với policy không rõ.

**Câu 6.** Vì sao `setExpandEntityReferences(false)` chưa đủ để đánh dấu XXE-safe?

**Trả lời:** Nó không tự chặn mọi DOCTYPE, external parameter entities, DTD loading, custom resolver hoặc loaders ở XSLT/XSD. Cần defense in depth đúng từng stage.

**Câu 7.** Có nên coi mọi API `lxml.etree.fromstring` là vulnerable không?

**Trả lời:** Không. Phải xem parser options, resolver, library version, nguồn input và processing sau parse. Cấu hình có thể hardened hoặc permissive; kết luận phải dựa bằng chứng.

**Câu 8.** `LIBXML_NOENT` trong PHP/libxml có nghĩa gì?

**Trả lời:** Liên quan **entity substitution**, không có nghĩa “no entities”. Khi review phải đọc semantics thực, không suy từ tên flag.

**Câu 9.** Một app không cho DTD nhưng dùng XSLT với user stylesheet có còn rủi ro gì?

**Trả lời:** Có thể còn external stylesheet/document loading hoặc extension capabilities trong transformer. Phải khóa stylesheet source, resolver, I/O và quotas riêng.

**Câu 10.** Vì sao parser không có XXE vẫn có thể bị XPath injection?

**Trả lời:** Vì một bước sau parse có thể nối XML/user text vào XPath expression grammar. Đây là query injection boundary, cần variable binding/allowlisted expressions.

**Câu 11.** SVG upload nên được review như thế nào?

**Trả lời:** Tìm actual renderer/parser (có thể native), MIME/embedding mode, file/network privileges, sanitizer/isolation và quotas. Không giả định SVG luôn active hoặc luôn inert.

**Câu 12.** Khi test XXE có cần dùng file secret hoặc địa chỉ metadata service không?

**Trả lời:** Không. Dùng URI/tệp giả trong sandbox hoặc resolver spy; assert no unauthorized I/O. Không truy cập tài nguyên thật ngoài phạm vi được phê duyệt.

**Câu 13.** Một unit test không có network request có chứng minh parser external entities bị khóa không?

**Trả lời:** Chưa chắc. Có thể fixture không kích hoạt resolver hoặc network đã bị chặn. Kết hợp config inspection và test resolver invocation/attempts.

**Câu 14.** Vì sao phải ghi XML parser provider/version?

**Trả lời:** Defaults, features, limits và library internals thay theo runtime/provider. Cùng một đoạn code có thể có behavior khác ở production và CI.

**Câu 15.** Vì sao XML trong database/queue vẫn là untrusted?

**Trả lời:** Nó có thể bắt nguồn từ upload/user/partner, rồi được stored và parse muộn hơn trong worker có quyền khác. Trust boundary dựa trên provenance và permissions, không dựa nơi cất dữ liệu.

**Câu 16.** Test oracle nào có ý nghĩa hơn “không 500”?

**Trả lời:** Parser reject DTD đúng policy, không gọi resolver ngoài allowlist, bounded resources, không có side effects khi reject, DTO/authorization đúng và error response không lộ secret. Một 4xx sau khi file đã bị đọc vẫn có thể không an toàn.

**Câu 17.** Tại sao XML trong DOCX/XLSX có thể cần review?

**Trả lời:** File là archive chứa XML parts; quá trình unzip và parser nội bộ của document library vẫn có resource/DTD/size risks. Cần cả ZIP và XML controls.

**Câu 18.** Khi thấy một thư viện XML được import nhưng chưa rõ có dùng trong production không, nên báo gì?

**Trả lời:** Ghi **UNKNOWN/NEEDS_VERIFICATION** và xác minh reachability, input provenance, runtime config. Không tự kết luận vulnerability hoặc safe.

**Câu 19.** Một SAML parser được hardened chống XXE đã bảo đảm login an toàn chưa?

**Trả lời:** Chưa. Phải kiểm signature wrapping, assertion selection, ID/canonicalization, issuer/audience, replay và authorization semantics.

**Câu 20.** Khi sửa một parser path nên làm gì để tránh hồi quy?

**Trả lời:** Dùng secure factory/helper đúng instance, fail closed khi không hỗ trợ setting, thêm unit/integration tests cho DTD/resolver/limits và kiểm các API/framework consumers khác khi nâng dependency.

## 41. Ghi nhớ

**Find XML parser** trong code review là quá trình xác định **đúng nơi dữ liệu XML chưa tin cậy đi vào parser hoặc bộ xử lý XML**, chứ không chỉ tìm một tên class. Reviewer cần truy vết cả parser trực tiếp và gián tiếp, factory/reader/resolver, runtime/provider/version, resource limits và các bước xử lý tiếp theo như schema validation, XInclude, XSLT, XPath, DTO mapping và output.

**Quy trình đáng tin cậy:** kiểm sources và call chain → tìm actual parser/transformer/schema API → xác minh flags có hiệu lực trước parse → cấm DOCTYPE/external resource nếu nghiệp vụ không cần → deny arbitrary entity/schema/stylesheet resolver → giới hạn bytes/depth/nodes/time/network/file privileges → test bằng tài nguyên giả và resolver spy → kiểm downstream injection/authorization → ghi finding theo bằng chứng và thêm regression tests.

Bài học phản ánh nguyên tắc của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **không để XML từ nguồn ít tin cậy quyết định cú pháp truy vấn, quyền truy cập hay hoạt động đọc tài nguyên của hệ thống**. Review thành công khi chứng minh được **source → actual parser/configuration → resolver/transformer → consumer/output sink** và có test oracle cho từng ranh giới, thay vì chỉ có một danh sách APIs tìm thấy hoặc một cờ “secure” trên giấy.
