# XML entity limit — giới hạn mở rộng thực thể XML để phòng chống DoS và injection

> **Chương:** Performance và DoS  
> **Bài học:** XML entity limit  
> **Mô-đun:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Phạm vi:** Tấn công làm cạn tài nguyên khi XML parser xử lý entity và DTD; phòng ngừa XML Entity Expansion (XEE), các rủi ro liên quan XXE, parser configuration, giới hạn bytes/ký tự/độ sâu/thời gian, kiểm thử và vận hành an toàn. Nội dung nằm trong bảo mật ứng dụng phòng chống injection: dữ liệu đầu vào không được tự quyết định cú pháp, tài nguyên và hành vi có quyền của interpreter.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **XML entity**, **entity declaration**, **entity reference**, **DTD** và các nhóm general, parameter, internal, external entity.
2. Mô tả cơ chế **entity expansion**, tại sao một XML nhỏ có thể tạo kết quả trung gian lớn và gây **CPU/memory exhaustion**.
3. Phân biệt XML Entity Expansion DoS với **XML External Entity (XXE)**, SSRF, đọc tệp, quadratic expansion, input-size DoS và depth DoS.
4. Xác định những **giới hạn theo từng tầng**: raw request bytes, decompressed bytes, entity count, số ký tự được mở rộng, maximum entity size, document chars, tree depth, node count, thời gian và concurrency.
5. Ưu tiên **không cho xử lý DTD/custom entities** khi nghiệp vụ không cần; áp dụng resolver policy và safe parsing APIs.
6. Nhận biết khác biệt giữa **entity expansion limit** và **document-size limit**, hiểu vì sao chỉ một giới hạn không đủ.
7. Review cấu hình Java/JAXP, .NET XmlReader, Python/defusedxml, lxml, Go encoding/xml, Node XML libraries và libxml2/PHP theo đúng phiên bản.
8. Thiết kế tests không gây DoS thật, gồm valid predefined entities, rejected DTD, boundary inputs, nested XML, compressed payloads và parser concurrency.
9. Đo performance/DoS effects an toàn, tích hợp telemetry, cảnh báo và regression vào CI/CD.
10. Chuẩn bị playbook xử lý sự cố khi XML parser bị khai thác hoặc cấu hình bảo vệ bị thay đổi.

## 1. XML entity là gì?

XML cho phép dùng **entity references** để biểu diễn ký tự hoặc đoạn nội dung trong tài liệu. Năm **predefined entities** quen thuộc:

| Reference | Giá trị khi giải mã | Ví dụ |
| --- | --- | --- |
| `&amp;` | `&` | `A &amp; B` |
| `&lt;` | `<` | `&lt;tag&gt;` |
| `&gt;` | `>` | Text chứa dấu đóng |
| `&quot;` | Dấu nháy kép | Quoted XML attribute |
| `&apos;` | Dấu nháy đơn | Quoted XML attribute |

Ngoài các entity định nghĩa sẵn, một XML document có thể có **DTD** khai báo entity riêng. Chẳng hạn:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE greeting [
  <!ENTITY team "Nhóm kỹ thuật">
]>
<greeting>Xin chào, &team;!</greeting>
```

Trong parser hỗ trợ DTD/entity expansion, `&team;` có thể được thay bằng `Nhóm kỹ thuật`. Đó là một khả năng có chủ đích của XML, không tự là tấn công.

**Vấn đề bảo mật** xuất hiện khi nguồn chưa tin cậy được quyền định nghĩa hoặc tham chiếu các entity làm tăng công việc của parser hoặc hướng parser ra tài nguyên bên ngoài.

## 2. XML DTD giữ vai trò gì?

**Document Type Definition (DTD)** có thể định nghĩa cấu trúc, tên phần tử/thuộc tính và entities. DTD có thể nằm:

- **Internal subset:** ngay trong `<!DOCTYPE ... [ ... ]>`.
- **External subset:** tài liệu tham chiếu một nguồn DTD ngoài.
- **Kết hợp:** internal subset và external subset.
- **Parameter entities:** được dùng trong quá trình xử lý DTD, khác general entities dùng trong document content.

Một hệ thống chỉ nhận XML để lưu trữ hóa đơn, webhook, cấu hình hoặc SOAP payload **thường không cần cho người gọi tự khai báo DTD**. Nếu không có yêu cầu nghiệp vụ rõ ràng, **từ chối DTD là điểm xuất phát mạnh**: giảm cả nguy cơ entity expansion và nhiều đường XXE.

**Không phải mọi XML parser đều hỗ trợ DTD như nhau.** Có parser bỏ qua DTD, parser xử lý một phần, parser load external DTD theo cấu hình. Review tài liệu chính thức của **phiên bản và API cụ thể**, không chỉ ngôn ngữ lập trình.

## 3. General, parameter, internal và external entities

| Phân loại | Mô tả | Rủi ro nếu parser cho phép không kiểm soát |
| --- | --- | --- |
| General entity | Tham chiếu trong document content | Tăng text/nodes sau expansion |
| Parameter entity | Tham chiếu trong DTD | Có thể tăng công việc khi parse DTD |
| Internal entity | Giá trị khai báo trong tài liệu/DTD | Expansion lồng nhau, CPU/memory |
| External entity | Giá trị tham chiếu URI/tài nguyên ngoài | XXE, SSRF, đọc file, network chậm |
| Predefined entity | Năm reference XML thông dụng | Cần hỗ trợ cơ bản, nhưng document chars vẫn phải có limit |
| Numeric character reference | `&#65;`, `&#x41;` | Mỗi reference giải mã thành ký tự, ảnh hưởng kích thước decoded text |

Các nhóm trên **không loại trừ nhau**: một general entity có thể internal hoặc external. Parameter entities có thể nằm trong internal/external DTD.

Phòng vệ **“chặn external entities” chưa đủ** nếu internal entities vẫn được phép mở rộng quá mức. Ngược lại, cấm expansion nhưng cho external DTD resolve cũng có thể tạo rủi ro network/file access khác.

## 4. XML entity expansion hoạt động thế nào?

Từ một entity đơn:

```xml
<!DOCTYPE note [
  <!ENTITY topic "Bảo mật">
]>
<note>Chủ đề: &topic;</note>
```

Parser có thể chuyển document text thành:

```text
Chủ đề: Bảo mật
```

Một entity có thể tham chiếu entity khác:

```xml
<!DOCTYPE sample [
  <!ENTITY a "x">
  <!ENTITY b "&a;&a;">
]>
<sample>&b;</sample>
```

Đây chỉ là ví dụ **kích thước rất nhỏ** để giải thích cơ chế. Khi nested references tăng theo nhiều tầng, lượng ký tự sinh ra có thể lớn **hơn rất nhiều** so với bytes đầu vào.

### Hệ quả về tài nguyên

- Parser phải xử lý references/declarations.
- Nội dung sau mở rộng có thể rất lớn.
- DOM/tree builders có thể cấp phát objects/buffers.
- Validators, XPath, transformers và serializers có thể xử lý lại expanded text.
- Ứng dụng còn có thể ghi logs/cache/database với output phình to.

**Một giới hạn 64 KiB trên HTTP request không bảo đảm chỉ có 64 KiB dữ liệu sau XML expansion.**

## 5. Tấn công XML Entity Expansion (XEE)

**XML Entity Expansion (XEE)** là việc lợi dụng xử lý entity để làm tăng số operations hoặc lượng text vượt xa kích thước payload đầu vào. Khi vượt budget CPU/memory, ứng dụng có thể chậm, bị hủy request, mất khả dụng hoặc ảnh hưởng tới những người dùng khác.

Một nhóm ví dụ kinh điển được gọi bằng tên **“Billion Laughs”** để mô tả expansion lồng nhau có thể tạo kích thước tăng rất nhanh. Bài học này **không cung cấp payload phình nở quy mô lớn**; điều cần hiểu là cơ chế tăng theo cấp số nhân và cách chặn tại parser boundary.

Điều kiện tấn công thường cần:

1. Hệ thống nhận XML từ caller có mức tin cậy thấp.
2. Parser xử lý DTD/khai báo internal entities.
3. Entity references được giải mã/expand mà không có giới hạn phù hợp.
4. Người gửi có thể yêu cầu parse đủ lâu hoặc đủ đồng thời để vượt budget.

**Không phải cứ xuất hiện `<!DOCTYPE` là đã khai thác thành công**: parser có thể từ chối DTD trước khi expansion, hoặc có giới hạn hữu hiệu.

## 6. Cấp số nhân: tại sao XML ngắn thành dữ liệu dài?

Giả sử một entity ở cấp \(k\) tham chiếu **\(r\)** lần tới entity cấp \(k-1\). Với độ dài cơ sở \(L_0\):

\[
L_k=r \times L_{k-1}=r^k L_0
\]

Nếu \(r=4\) và \(k=5\), một entity có thể tạo \(4^5=1.024\) bản sao của nội dung cơ sở, chưa kể overhead. Tăng thêm vài cấp khiến output lớn nhanh hơn số dòng DTD.

### Hai điều cần phân biệt

- **Kích thước file gốc** tăng tương đối ít khi thêm một tầng declarations.
- **Công việc/memory sau expansion** có thể tăng theo số lượng references được giải nghĩa.

Trong thực tế, giới hạn của parser, lazy expansion, cơ chế caching hoặc không hỗ trợ entities có thể làm ứng dụng **reject sớm**. Vì thế công thức là mô hình hiểu nguy cơ, không phải dự đoán chính xác mức sử dụng memory của một parser cụ thể.

```mermaid
flowchart TD
  A[Entity gốc: L0 ký tự] --> B[Mỗi cấp tham chiếu lặp r lần]
  B --> C[Tầng k: r^k x L0 ký tự]
  C --> D[CPU, heap và downstream output tăng]
  E[DTD disabled] --> F[Reject trước expansion]
  G[Entity count/total character quota] --> H[Reject trong parser trước resource exhaustion]
  F -. ngăn .-> D
  H -. giới hạn .-> D
```

## 7. Quadratic blowup khác expansion lồng nhau thế nào?

Một biến thể không cần nhiều tầng nested: khai báo **một entity chứa text tương đối dài**, rồi tham chiếu nó nhiều lần.

Mô hình:

\[
\text{expanded chars} \approx \text{entity size} \times \text{reference count}
\]

Khi có cả entity lớn và số lần tham chiếu lớn, chi phí có thể tăng mạnh dù **entity nesting depth thấp**. Do đó chỉ giới hạn **độ sâu entity** chưa bảo vệ đầy đủ.

Các knobs hữu ích:

- Maximum individual entity size.
- Maximum number of entity expansions/references.
- Maximum total expanded characters.
- Maximum document characters.
- CPU/time/resource limits.
- DTD disabled nếu không cần.

**Không nên chỉ chặn một mẫu nested entity đã biết**. Cần kiểm soát lượng công việc tối đa, bất kể payload chọn cấu trúc expansion nào.

## 8. XML Entity Expansion khác XML External Entity (XXE)

| Chủ đề | XEE/entity expansion DoS | XXE/external entity |
| --- | --- | --- |
| Điểm nguy hiểm | Khuếch đại lượng text/công việc | Parser tải hoặc đưa nội dung tài nguyên ngoài vào |
| Nguồn có thể chỉ internal DTD? | Có | External resource là yếu tố cốt lõi |
| Nguy cơ chính | CPU/memory/availability | Đọc tệp, SSRF, dữ liệu nội bộ, đôi khi DoS |
| Phòng vệ đầu tiên | Không cho DTD/entity expansion khi không cần | Không cho external DTD/entities/resolvers |
| Giới hạn bổ sung | Total expansions/chars/size/depth/time | Network/file resolver policy, egress controls |
| Một giải pháp chung? | Từ chối DTD thường chặn nhiều paths | Từ chối DTD thường chặn nhiều paths |

XXE đôi khi **cũng** gây DoS, ví dụ truy cập network chậm hoặc tài nguyên lớn. Nhưng **chặn network access** không ngăn nội bộ DTD tạo entity expansion bomb.

**Bảo vệ phải bao trùm cả internal entity limits lẫn external resource resolution**.

## 9. Ranh giới tin cậy điển hình

```mermaid
flowchart TD
  A[Untrusted XML request / file / message] --> B[Ingress raw byte limit]
  B --> C[Decompression byte + ratio limits]
  C --> D{DTD needed?}
  D -->|No| E[DTD disabled + external resolution denied]
  D -->|Yes, approved profile| F[Strict DTD/entity budgets + resolver allowlist]
  E --> G[XML parser with resource constraints]
  F --> G
  G --> H[Schema / semantic validation]
  H --> I[Business logic]
  I --> J[DB / DOM / transform / log / response]
  K[CPU, memory, time, concurrency quotas] --> G
  L[AuthN/AuthZ + monitoring] --> I
```

**Source:** XML có thể đến từ HTTP, SOAP, file upload, message queue, webhook, database đã lưu hoặc kết quả tool.

**Sink:** XML parser chỉ là một interpreter. Kết quả sau parse còn có thể đi vào XPath/XSLT/HTML/SQL/process/AI tool; các ranh giới sau vẫn cần binding, encoding và authorization tương ứng.

## 10. Chọn chính sách: có thật sự cần DTD không?

Trước khi cấu hình limit, hỏi:

1. Protocol/schema hiện tại có yêu cầu `DOCTYPE` không?
2. Bên gửi cần **custom entities** hay chỉ dùng `&amp;`/`&lt;` và numeric references?
3. Ứng dụng có đang dựa vào external DTD để validate không?
4. Có thể dùng XML Schema/XSD local, đóng gói cùng application thay external fetch không?
5. Có trusted supplier và document profile/version cố định không?
6. Có thể normalize/convert tài liệu sang format không cần DTD trước khi đưa vào parser khác không?
7. Có phần nào của pipeline tự bật XInclude/XSLT external documents không?
8. Điều gì xảy ra khi parser **từ chối** tài liệu từng được chấp nhận?

**Khuyến nghị mặc định:** Nếu nghiệp vụ không yêu cầu, **reject DTD**, vô hiệu hóa external entities/resolvers và áp input/runtime quotas. Việc cấm DTD không cấm năm predefined entities hoặc numeric character references của XML.

Nếu business yêu cầu DTD, phải thiết kế **exception có giới hạn** và test chính xác runtime.

## 11. Parser an toàn không thể dựa vào một flag

Một số flags có vẻ tương đương nhưng thực chất kiểm soát điều khác:

- `resolve_entities`: entity references có được thay bằng nội dung không?
- `load_dtd`: có tải/đọc DTD không?
- `no_network`: có chặn network access không?
- `external_general_entities`: có xử lý external general entities không?
- `external_parameter_entities`: có xử lý external parameter entities không?
- `secure_processing`: có áp những giới hạn implementation-specific nào?
- `huge_tree` hoặc tương tự: có nới các giới hạn parser không?
- `expandEntityReferences`: cách DOM đại diện entity references, **không tự là bảo vệ đủ**.

Mỗi parser/phiên bản có semantics riêng. **Một cấu hình an toàn cần policy mục tiêu, APIs cụ thể và regression tests**, không copy một danh sách flags rồi mặc định mọi thư viện đều hỗ trợ.

## 12. Các đơn vị đo limit phải xác định rõ

| Limit | Đơn vị thường dùng | Vấn đề nếu nhầm |
| --- | --- | --- |
| Raw request limit | Bytes | Không đo output expansion |
| Decompressed body limit | Bytes sau giải nén | HTTP compression bomb |
| Entity expansion count | Số lần mở rộng/tham chiếu | Một entity đơn vẫn có thể rất lớn |
| Individual entity limit | Characters/bytes theo parser | Một declaration khổng lồ |
| Total entity size | Tổng characters/bytes expanded | Cần biết giới hạn đếm gì |
| Document character limit | Characters đã parser đọc/sinh | Không đồng nghĩa UTF-8 bytes |
| XML element depth | Số tầng nested elements | Khác entity reference depth |
| Nodes/attributes count | Số phần tử/thuộc tính | DOM memory |
| Parse timeout | Thời gian | Synchronous parser có thể khó cancel ngay |
| CPU/memory quota | CPU time, memory bytes | Hạn chế ảnh hưởng process/tenant |
| Concurrency | Requests/parsers đồng thời | Aggregate DoS |
| Downstream output | Bytes/nodes của XML transform | Phình sau parsing |

**Giới hạn do thư viện đặt có thể đếm UTF-16 code units, codepoints, bytes hoặc “replacement nodes”**. Phải xác minh tài liệu và test ở biên.

## 13. Size cap trên file XML chưa đủ

Ví dụ một hệ thống giới hạn request body là 1 MiB:

```text
Raw XML request bytes   <= 1 MiB
XML entity-expanded text >> 1 MiB (nếu không bị giới hạn)
DOM / XPath / serializer  có thể còn tốn nhiều memory hơn
```

Do đó cần ít nhất:

- **Tầng ingress:** reject body quá lớn trước buffer không giới hạn.
- **Tầng decompression:** giới hạn bytes sau inflate và ratio nếu có.
- **Tầng XML parser:** DTD/entity policy và expanded document limits.
- **Tầng application:** schema, node/depth limits, timeouts.
- **Tầng worker/process:** memory/CPU/concurrency budgets.
- **Tầng output:** giới hạn result size, logs và cached representations.

**Các tầng bổ sung nhau**, không làm giới hạn tầng khác trở nên thừa.

## 14. Expansion ratio không phải chỉ số đủ để chặn

Một rule chỉ kiểm:

```text
expanded_size / raw_size < threshold
```

có hai vấn đề:

1. **Input lớn hợp lệ** có thể tiêu thụ nhiều memory dù ratio thấp.
2. Để biết expanded size, parser có thể đã phải làm công việc lớn hoặc đã bị cạn tài nguyên.

Nên ưu tiên **absolute budgets áp trước/trong parsing**, kèm tỷ lệ như một tín hiệu telemetry khi đo được an toàn. Đừng bắt parser mở rộng toàn bộ entity rồi mới quyết định reject.

## 15. Entity depth và element depth là hai chỉ số khác nhau

Một tài liệu có thể:

- **Entity graph sâu** nhưng document element tree nông.
- **Element tree sâu** mà không dùng DTD/entity.
- Số lượng siblings rất lớn nhưng depth nhỏ.
- Một element có quá nhiều attributes hoặc namespaces.
- Các text nodes có kích thước cực lớn.

Kiểm soát entity expansion giúp chống XEE nhưng **không thay** các giới hạn tài nguyên XML tổng quát. Một parser từ chối DTD vẫn có thể gặp XML document với hàng triệu phần tử nếu body/stream không được giới hạn.

**Thiết kế performance budget theo nhiều chiều** thay vì một tham số “maxDepth” mơ hồ.

## 16. Chuỗi ký tự sau expansion mới là tài nguyên quan trọng

XML có nhiều biểu diễn của text:

```xml
<message>A &amp; B &#65; &#x41;</message>
```

Các reference sẽ được parser giải mã thành text ứng dụng sử dụng. Độ dài theo:

- **UTF-8 bytes** của payload.
- **Unicode code points** sau decoding.
- **UTF-16 code units** của một số runtime.
- **Characters counted by XML parser**.
- **String/DOM memory** của implementation.

có thể khác nhau. Nếu quy tắc là “giới hạn tối đa 4.096 ký tự”, phải xác định **ký tự theo định nghĩa nào và kiểm ở đâu**.

### Tình huống dễ sai

Một validator chỉ kiểm `rawXml.length` trước parse, nhưng XML có character references hoặc custom entities. Sau parse, một text node có thể vượt business field limit. Ngược lại, validate sau parse không thay parser expansion budget: **quá muộn để chặn parser DoS**.

## 17. Attribute values cũng có thể chịu entity expansion

Không chỉ text giữa các thẻ:

```xml
<!DOCTYPE item [
  <!ENTITY note "Nội dung mẫu">
]>
<item description="&note;" />
```

Tùy XML rules/parser, **general entity references trong attribute values** có thể được giải nghĩa. Vì vậy quota không thể chỉ đo `textContent` của các elements.

Cần kiểm:

- Total expanded chars trong **document**, bao gồm attribute values.
- Attribute count per element.
- Maximum attribute value length.
- Attribute name/value normalization.
- Parser rules đối với external entity references trong attribute (XML có hạn chế khác document content).
- Business schema constraints sau parse.

**Chỉ giới hạn số element không đủ** nếu một attribute có thể chứa text phình to.

## 18. Entity count khác declaration count

Một DTD có rất ít `<!ENTITY ...>` nhưng document có thể tham chiếu entity đó rất nhiều lần. Ngược lại, một DTD chứa rất nhiều declarations cũng tạo parser overhead dù ít references được thực thi.

Do đó có các giới hạn độc lập:

- Maximum declarations.
- Maximum references/expansions.
- Maximum replacement text per entity.
- Maximum total replaced characters.
- Maximum entity nesting/recursion.
- Maximum internal/external DTD bytes.
- Maximum overall parse complexity/time.

Những tên cấu hình này là khái niệm; **không phải parser nào cũng cung cấp từng knob**. Nếu API không cho đặt quota, giảm attack surface bằng reject DTD hoặc chọn parser có resource guarantees phù hợp.

## 19. Fail closed khi cấu hình parser không được hỗ trợ

Một lỗi vận hành thường gặp:

```text
Try set secure parser option
  → parser reports unsupported feature
  → application logs warning and continues
  → XML processed with unsafe defaults
```

Đối với tính năng bắt buộc như **disallow DTD/external entities**, không được bỏ qua exception rồi tiếp tục parse. Hãy:

1. Áp cấu hình khi khởi tạo parser.
2. Nếu không hỗ trợ, **không khởi chạy XML feature** hoặc chọn parser khác.
3. Chạy known-negative fixture tại startup/CI.
4. Ghi sanitized error về unsupported configuration.
5. Gắn parser/library/runtime version vào release evidence.
6. Không auto-fallback sang parser “permissive” để tăng compatibility.

**Bảo mật cấu hình chỉ có ý nghĩa khi parser thực sự áp dụng nó.**

## 20. Java JAXP DOM: từ chối DTD và external entities

Ví dụ với các Java runtime/JAXP implementations **hỗ trợ những feature names bên dưới**:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SafeXmlDom {
    private static final int MAX_RAW_BYTES = 64 * 1024;

    public static Document parse(byte[] xmlBytes) throws Exception {
        if (xmlBytes == null || xmlBytes.length > MAX_RAW_BYTES) {
            throw new IllegalArgumentException("XML_TOO_LARGE");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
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
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("EXTERNAL_ENTITY_DENIED");
        });

        return builder.parse(new ByteArrayInputStream(xmlBytes));
    }
}
```

### Giải thích

- `disallow-doctype-decl` là **hành động chính** nếu tài liệu không cần DTD.
- Các flags external-entity và resolver rỗng là defense-in-depth.
- `setXIncludeAware(false)` không để XInclude tự trở thành đường lấy external resource.
- `FEATURE_SECURE_PROCESSING` có thể áp các giới hạn phụ thuộc implementation; **không dùng nó làm chứng minh duy nhất**.
- `ACCESS_EXTERNAL_DTD/SCHEMA` giới hạn truy cập bên ngoài theo JAXP.
- `setExpandEntityReferences(false)` chủ yếu tác động đến cách DOM representation; **không phải bảo đảm chặn mọi DTD-based attack nếu dùng một mình**.
- Bước kiểm raw bytes là một cap phụ, không thay entity restrictions.

**Không bắt rồi bỏ qua** `ParserConfigurationException`, `SAXNotRecognizedException` hoặc exception khi set feature: nếu parser không support cấu hình bắt buộc, phải fail closed. Một số features có thể được hỗ trợ khác nhau giữa JDK và XML providers; test trên **đúng build/runtime**.

## 21. Java: các giới hạn JAXP khi thực sự cần internal DTD

Một số ứng dụng legacy dùng internal DTD hoặc XML profile có entity expansion hợp lệ. Lúc đó không thể chỉ đặt “no network” rồi để expansion vô hạn.

JAXP implementations thường có những **XML processing limits** với tên tương tự:

| Nhóm | Ví dụ tên thuộc hệ sinh thái JAXP | Ý nghĩa |
| --- | --- | --- |
| Entity count | `jdk.xml.entityExpansionLimit` | Giới hạn số entity expansions |
| Total size | `jdk.xml.totalEntitySizeLimit` | Giới hạn tổng replacement text |
| General entity size | `jdk.xml.maxGeneralEntitySizeLimit` | Giới hạn entity riêng lẻ |
| Parameter entity size | `jdk.xml.maxParameterEntitySizeLimit` | Giới hạn parameter entities |
| Replacement node budget | `jdk.xml.entityReplacementLimit` | Giới hạn replacement nodes theo implementation |
| Element nesting | `jdk.xml.maxElementDepth` | Bảo vệ nesting sâu |
| Attribute count | `jdk.xml.elementAttributeLimit` | Giới hạn attributes |
| XML name length | `jdk.xml.maxXMLNameLimit` | Giới hạn tên XML |

**Những tên trên là ví dụ về họ cấu hình JAXP; version, support, default, đơn vị, scope và API set có thể khác giữa JDK/XML providers.** Không tự assume mỗi property được mọi parser công nhận hoặc được set bằng một cách giống nhau. Cần:

1. Ghi rõ JDK version/vendor, parser provider.
2. Xác định tài liệu framework cho **property names và default values** thực.
3. Đặt **positive numeric limits** theo workload/baseline; tránh giá trị mang ý nghĩa unlimited.
4. Chặn external DTD/entities bằng resolver/policy ngay cả khi internal DTD được dùng.
5. Test known-small internal DTD accepted và nested/multi-reference inputs bị từ chối có kiểm soát.
6. Xác minh memory/CPU budgets độc lập.

**Nếu business không cần DTD, không cần cố tuning tất cả knobs này: hãy từ chối DTD.**

## 22. Java SAX: streaming không tự ngăn entity bombs

SAX phát ra events thay vì xây toàn bộ DOM tree, nên có thể tiết kiệm memory. Nhưng một SAX parser vẫn phải **đọc, phân tích và có thể expand entities** trước khi gọi callbacks.

Policy tối thiểu:

- `SAXParserFactory` hoặc `XMLReader` được cấu hình không cho DTD nếu không cần.
- External general/parameter entities disabled.
- External DTD loading disabled.
- Entity resolver deny-by-default.
- XML processing limits theo implementation.
- Handler giữ bounded text/attributes/element depth.
- Parse duration/CPU/concurrency budgets.
- Không gom toàn bộ `characters()` events vào một `StringBuilder` vô hạn.

**“Dùng SAX” không phải fix cho XEE** nếu entity expansion vẫn được bật hoặc consumer tích lũy text không giới hạn.

## 23. Java StAX: kiểm entity-replacement behavior theo provider

Với StAX (`XMLInputFactory`), các thuộc tính thường gặp gồm:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();

// Những thuộc tính này cần được provider thực tế hỗ trợ.
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    "javax.xml.stream.isSupportingExternalEntities",
    false
);
factory.setProperty(
    XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES,
    false
);

factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("EXTERNAL_RESOURCE_DENIED");
});
```

Chưa có phần tạo `XMLStreamReader`/loop vì snippet chỉ minh họa **điểm cấu hình**. Khi tích hợp:

- Không nuốt `IllegalArgumentException`/unsupported property rồi parse tiếp.
- Với parser support khác nhau, test DTD rejection ở runtime.
- Đặt raw/decompressed byte limits trước khi reader.
- Đặt caps cho loop events, depth, text buffers.
- Kiểm XML namespace và attribute counts.
- Kiểm code ở JAXB/Jakarta XML Binding hoặc thư viện wrapper có **dùng reader đã hardened** không.

**Không suy StAX “không xây DOM” nên CPU expansion tự an toàn.**

## 24. Java: XSLT, SchemaFactory và external imports là các interpreter khác

Một chương trình có thể parse XML an toàn, sau đó:

- Validate XSD bằng `SchemaFactory`.
- Thực hiện XSLT bằng `TransformerFactory`.
- Dùng XPath expression.
- Thực thi XInclude.
- Load imported/included schemas/stylesheets.

Các thành phần này có **external resource rules riêng**, ví dụ JAXP `ACCESS_EXTERNAL_SCHEMA`/`ACCESS_EXTERNAL_STYLESHEET` và resolver configuration.

Cần kiểm:

- Không cho user cung cấp arbitrary stylesheet/expression source nếu không được phép.
- XSLT `document()` hoặc import/include không tự truy cập network/file tùy ý.
- External schema access theo trusted catalog/allowlist.
- XPath expression dùng variables/binding cho data, không nối raw user text.
- Limits về output nodes, recursion, transformation time và memory.
- Exceptions không expose file paths, URI tokens hoặc raw XML.

**XML entity limits chỉ bảo vệ một giai đoạn.** Tài liệu hợp lệ về entity vẫn có thể gây DoS qua transformation/recursion nếu giai đoạn tiếp theo không có quota.

## 25. .NET XmlReader: DTD mặc định phải được quyết định rõ

Trong .NET, `XmlReaderSettings` cho phép thiết lập chính sách:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXmlReader
{
    private const int MaxInputBytes = 64 * 1024;

    public static int CountElements(byte[] xmlBytes)
    {
        if (xmlBytes == null || xmlBytes.Length > MaxInputBytes)
        {
            throw new InvalidDataException("XML_TOO_LARGE");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 10_000
        };

        using var stream = new MemoryStream(xmlBytes, writable: false);
        using var reader = XmlReader.Create(stream, settings);

        int depthLimit = 64;
        int maxElements = 10_000;
        int elements = 0;

        while (reader.Read())
        {
            if (reader.NodeType == XmlNodeType.Element)
            {
                if (reader.Depth > depthLimit)
                    throw new XmlException("XML_TOO_DEEP");
                if (++elements > maxElements)
                    throw new XmlException("TOO_MANY_ELEMENTS");
            }
        }
        return elements;
    }
}
```

### Giải thích và caveats

- `DtdProcessing.Prohibit` là control chủ đạo khi không cần DTD.
- `XmlResolver = null` ngăn resolution ngoài theo API này.
- `MaxCharactersInDocument` là **document character limit**.
- `MaxCharactersFromEntities` ràng buộc entity expansion **nếu parser xử lý entities**.
- **Giá trị `0` của một số giới hạn `XmlReaderSettings` thường mang nghĩa “không giới hạn”, không phải “cấm tất cả”**. Khi cho phép DTD, hãy dùng một **positive, tested limit**, đừng đặt 0 theo suy đoán.
- `reader.Depth` khác nested entity depth; `elements` là application quota.
- `using` bảo đảm dispose reader/stream.

Snippet chỉ đọc stream đã bounded. Một API thực cần AuthN/AuthZ, cancellation/timeout chiến lược, CORS/errors, collection limits và xác minh .NET runtime version.

## 26. .NET khi có DTD hợp lệ: Parse không đồng nghĩa tự an toàn

Nếu business yêu cầu internal DTD, có thể cân nhắc:

```csharp
var settings = new XmlReaderSettings
{
    DtdProcessing = DtdProcessing.Parse,
    XmlResolver = null,                  // Không fetch external resources
    MaxCharactersFromEntities = 4_096,  // Positive expansion quota
    MaxCharactersInDocument = 65_536
};
```

Nhưng **đây là một profile nới quyền** so với `Prohibit`, không phải khuyến nghị chung. Cần test:

1. Internal DTD/entity references được phép đúng mức.
2. External DTD/entities không load được.
3. Entity amplification vượt quota bị từ chối.
4. Kết hợp predefined/numeric references vẫn đúng nghiệp vụ.
5. Parser limits hoạt động trên đúng .NET version.
6. Source XML có độ sâu/nodes/text fields vẫn trong budget.
7. Downstream XML processing không tạo expansion lần hai.

Trong ứng dụng mới, thường đơn giản và an toàn hơn nếu **đổi data contract để không yêu cầu DTD**.

## 27. .NET XmlDocument, LINQ to XML và XML serializer

Lưu ý: Nếu wrapper tải XML **trước** khi kiểm quota, cấu hình đúng ở lớp gọi sau có thể đã quá muộn.

- Với `XmlDocument`, dùng `Load(XmlReader)` đã được hardened, không dựa vào default resolver.
- Với `XDocument`/LINQ to XML, cân nhắc `XDocument.Load(XmlReader)` khi cần áp reader settings.
- Với `XmlSerializer`, cung cấp reader/stream đã được giới hạn theo semantics phiên bản.
- Với `XPathDocument`, `XslCompiledTransform` và resolver, cấu hình external access và transformation budget riêng.
- Với ASP.NET Core, request size limit nên nằm **trước parser**; reverse proxy cũng có cap.
- Đo memory allocation của DOM builders, không chỉ `MaxCharactersFromEntities`.

**Một hardened reader là boundary hữu ích nếu tất cả code paths đều sử dụng đúng reader đó.**

## 28. Python: defusedxml cho dữ liệu XML chưa tin cậy

Với Python, `defusedxml` cung cấp các wrappers nhằm chặn những rủi ro XML entity/DTD/external references. Ví dụ:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import (
    DTDForbidden,
    EntitiesForbidden,
    ExternalReferenceForbidden,
)
from xml.etree.ElementTree import ParseError

MAX_RAW_XML_BYTES = 64 * 1024

def parse_untrusted_xml(raw: bytes):
    if not isinstance(raw, bytes):
        raise ValueError("INVALID_XML_TYPE")
    if len(raw) > MAX_RAW_XML_BYTES:
        raise ValueError("XML_TOO_LARGE")

    try:
        return SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (
        DTDForbidden, EntitiesForbidden,
        ExternalReferenceForbidden, ParseError
    ) as exc:
        # Giữ message client trung tính; log class/route ID.
        raise ValueError("INVALID_XML") from exc
```

### Ý nghĩa

- `forbid_dtd=True`: policy không chấp nhận DOCTYPE/DTD.
- `forbid_entities=True`: không chấp nhận custom entity declarations.
- `forbid_external=True`: không cho external references.
- Raw size cap: budget riêng trước parsing.
- Exception handling: không trả raw parser error details cho client.

**Không nhầm `defusedxml` với giới hạn mọi loại XML DoS**. Vẫn cần depth/nodes, upstream decompression budgets, timeout/concurrency và memory isolation; bảo vệ tùy module/API/version cụ thể.

## 29. Python standard library: không suy mọi XML API tương đương

Các module như `xml.etree.ElementTree`, `xml.dom.minidom`, `xml.sax`, `xml.parsers.expat` và các thư viện ngoài có cách xử lý DTD/entity khác nhau theo phiên bản Python, Expat và cấu hình.

Những nguyên tắc cần giữ:

- Chọn parser **explicitly phù hợp untrusted input**; không dựa vào một phát biểu chung “Python XML an toàn”.
- Không bật external entity callbacks/resolvers tùy tiện.
- Không nhận custom entities hoặc arbitrary DTD nếu nghiệp vụ không cần.
- Giới hạn bytes trước parse.
- Giới hạn document depth/nodes/text và concurrency.
- Không parse lại cùng raw XML qua parser khác thiếu protection.
- Không gọi `eval`/dynamic template/SQL code trên giá trị trích từ XML.
- Re-test khi nâng Python, Expat, XML libraries.

**Sử dụng wrapper an toàn được kiểm chứng cho các API cần thiết**, không thêm một regex chặn từ khóa rồi coi là đủ.

## 30. Python lxml/libxml2: kiểm options theo đúng ngữ nghĩa

Ví dụ cấu hình lxml ở một đường xử lý **không có nhu cầu DTD/entity resolution**:

```python
from io import BytesIO
from lxml import etree

def parse_lxml_limited(raw: bytes):
    if len(raw) > 64 * 1024:
        raise ValueError("XML_TOO_LARGE")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    root = etree.parse(BytesIO(raw), parser)

    # Reject tài liệu khai báo DOCTYPE theo policy ứng dụng.
    if root.docinfo.doctype:
        raise ValueError("DTD_NOT_ALLOWED")

    return root
```

**Giới hạn quan trọng:** `root.docinfo.doctype` chỉ được kiểm **sau khi parser đã đọc XML**. Vì thế đoạn này **không phải chứng minh rằng mọi DTD/parameter entity được từ chối trước processing**. Với untrusted XML cần policy tuyệt đối “no DTD before parse”, nên dùng một API/implementation có khả năng **forbid DTD trong parsing** (ví dụ defusedxml) hoặc một pre-validator/streaming parser đã được kiểm và bounded. Không xem `no_network=True` là đủ chống internal entity amplification.

### Các options cần chú ý

- `resolve_entities=False` ngăn thay thế entity references theo cấu hình đó, nhưng không phải mọi xử lý DTD đều biến mất.
- `load_dtd=False` không chủ động load DTD bên ngoài; cần test external resolution behavior theo version.
- `no_network=True` chặn network loading theo libxml2 path, **không đồng nghĩa cấm local files ở mọi trường hợp**.
- `huge_tree=False` giữ các parser safety limits mà large-tree mode có thể nới.
- `recover=False` không biến malformed XML thành cây “đã sửa” không được kiểm.

**Đối chiếu với bài test gồm internal/external entity cases và môi trường lxml/libxml2 đúng phiên bản.**

## 31. Go `encoding/xml`: không tự triển khai DTD-based entities

Trong Go standard library, `encoding/xml` không hoạt động như XML DTD-capable general-entity processor đầy đủ. `xml.Decoder` có một bảng predefined entities và có thể được cấu hình thêm entity mappings bằng `Decoder.Entity`. Vì thế:

- Không tự đưa entity declarations từ untrusted document vào `Decoder.Entity`.
- Giữ `Strict` phù hợp với XML input yêu cầu.
- Xem entity declarations/DTD là unsupported hoặc explicitly rejected theo application policy.
- Giới hạn raw bytes, element depth, node count, attribute count và total character data.
- Không dựa vào việc thư viện mặc định không expand custom DTD để bỏ qua DoS từ XML rất lớn.
- Kiểm parser khác được gọi sau `encoding/xml`, như SOAP adapters, libxml wrappers hoặc XSLT processors.

**Nói “Go không bị XML entity expansion” là quá rộng** nếu hệ thống còn dùng thư viện khác, tự xây entity resolver hoặc xử lý XML qua tool ngoài.

## 32. Go: một parser loop có raw bytes/depth/node budgets

Ví dụ dưới đây không xử lý business schema; nó minh họa các hạn mức áp **trong lúc đọc tokens**.

```go
package xmlsafe

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const (
    MaxXMLBytes   = 64 * 1024
    MaxDepth      = 64
    MaxElements   = 10_000
    MaxAttributes = 32
    MaxTextBytes  = 64 * 1024
)

var ErrXMLLimit = errors.New("XML_LIMIT_EXCEEDED")
var ErrDTD = errors.New("DTD_NOT_ALLOWED")

func ValidateXML(r io.Reader) error {
    raw, err := io.ReadAll(io.LimitReader(r, MaxXMLBytes+1))
    if err != nil {
        return err
    }
    if len(raw) > MaxXMLBytes {
        return ErrXMLLimit
    }

    decoder := xml.NewDecoder(bytes.NewReader(raw))
    decoder.Strict = true
    // Không định nghĩa decoder.Entity từ untrusted input.

    depth, elements, textBytes := 0, 0, 0
    for {
        token, err := decoder.Token()
        if err == io.EOF {
            break
        }
        if err != nil {
            return err
        }

        switch x := token.(type) {
        case xml.Directive:
            // Không chấp nhận DOCTYPE/DTD; ở policy này
            // cũng từ chối mọi Directive khác.
            return ErrDTD
        case xml.StartElement:
            depth++
            elements++
            if depth > MaxDepth || elements > MaxElements {
                return ErrXMLLimit
            }
            if len(x.Attr) > MaxAttributes {
                return ErrXMLLimit
            }
        case xml.EndElement:
            depth--
        case xml.CharData:
            textBytes += len(x)
            if textBytes > MaxTextBytes {
                return ErrXMLLimit
            }
        }
    }

    if depth != 0 {
        return errors.New("MALFORMED_XML")
    }
    return nil
}
```

### Ý nghĩa và giới hạn

- `LimitReader` + `ReadAll` giới hạn số bytes được đưa vào parser; đây là ví dụ input nhỏ, không dành cho huge documents.
- Reject `xml.Directive` khi xuất hiện, kể cả DOCTYPE; policy có thể nghiêm hơn yêu cầu nghiệp vụ.
- Counts elements, attributes và text chunks trong token stream.
- `MaxTextBytes` ở đây đếm **UTF-8 byte representation của decoded character data** được `encoding/xml` trả trong `xml.CharData`, không phải quota entity của một DTD-enabled parser.
- Chuỗi tên/attribute values và memory allocation vẫn có thể cần budgets riêng; đặc biệt nếu nguồn XML lớn hoặc schema phức tạp.
- Runtime memory/CPU/concurrency limits là lớp phòng vệ tiếp theo.

**Không gọi đây là bộ lọc XML tổng quát hoàn chỉnh**. Chọn streaming decoder, strict business schema và review mọi XML consumer downstream.

## 33. Go XML streaming không có nghĩa memory usage bằng không

Một chương trình dùng `xml.Decoder.Token()` có thể vẫn:

- `io.ReadAll` toàn bộ request.
- Tích lũy `CharData` vào `strings.Builder` vô hạn.
- Xây map/slice mọi element.
- Cấp phát object/struct cho mỗi record mà không bound.
- Gửi dữ liệu đã parse vào parser khác hỗ trợ DTD.
- Serialize kết quả đầu ra lớn.
- Chạy hàng nghìn decoders đồng thời.

Nếu tài liệu nghiệp vụ lớn, dùng **bounded streaming source**, kiểm message size ở HTTP server/proxy và xây giới hạn ngay trong event consumer. Không mở stream với "unlimited body" chỉ vì không dùng DOM.

## 34. Node.js: không có một cài đặt XML entity chung cho mọi package

Một ứng dụng Node có thể dùng các XML libraries/serializers rất khác nhau: SAX-style parsers, DOM parsers, JSON-to-XML converters, SOAP clients và native libxml bindings.

Không thể nói “Node.js mặc định chặn entity expansion” cho tất cả.

Quy trình lựa chọn parser:

1. Ghi package name, version, dependency tree và native library nếu có.
2. Xem package **có hỗ trợ DTD/custom entities/external resolver** không.
3. Nếu có, tìm cách **forbid DTD before expansion**.
4. Nếu package không có knob đó, cân nhắc parser khác thay vì regex-only defense.
5. Có request raw/decompressed byte cap tại web server.
6. Có business schema/element/attribute/depth limits.
7. Test small internal DTD, external reference và malformed XML trên cùng version.
8. Đảm bảo parser không tự load network/file từ code path khác.
9. Kiểm lỗi/parser exception không echo raw XML vào response/log.
10. Theo dõi upstream parser/library security updates.

Các tùy chọn mang tên `processEntities` hoặc `resolveEntities` ở một thư viện **không bảo đảm semantics giống thư viện khác**. Phải test thực tế.

## 35. Node/Express: body limits phải xảy ra trước parser

Một route XML chỉ nên nhận bytes đã bounded, không auto-parse XML bằng middleware không rõ cấu hình.

Ví dụ architectural skeleton:

```javascript
import express from "express";

export function makeXmlApp(secureXmlParser) {
  const app = express();

  app.post(
    "/api/xml",
    express.raw({
      type: "application/xml",
      limit: "64kb",
      inflate: false
    }),
    (req, res, next) => {
      const raw = req.body;
      if (!Buffer.isBuffer(raw)) {
        return res.status(415).json({
          code: "UNSUPPORTED_MEDIA_TYPE"
        });
      }

      try {
        // secureXmlParser phải có policy no-DTD/XXE và
        // XML complexity limits được chứng minh riêng.
        const record = secureXmlParser(raw);
        return res.json({ code: "OK", recordId: record.id });
      } catch (error) {
        // Parser thật phải cung cấp typed, server-owned error codes.
        // Không phân loại lỗi lập trình/IO bất ngờ thành input 400.
        const clientErrors = new Set([
          "INVALID_XML", "DTD_NOT_ALLOWED", "XML_LIMIT_EXCEEDED"
        ]);
        const code = error?.code;
        if (!clientErrors.has(code)) return next(error);
        const tooComplex = code === "XML_LIMIT_EXCEEDED";
        return res.status(tooComplex ? 413 : 400).json({
          code: tooComplex ? "XML_TOO_COMPLEX" : "INVALID_XML"
        });
      }
    }
  );

  app.use((error, _req, res, _next) => {
    const tooLarge = error?.type === "entity.too.large";
    const encodingRejected = error?.type === "encoding.unsupported";
    res.status(tooLarge ? 413 : encodingRejected ? 415 : 500)
      .json({
        code: tooLarge ? "BODY_TOO_LARGE"
          : encodingRejected ? "UNSUPPORTED_ENCODING"
          : "INTERNAL_ERROR"
      });
  });

  return app;
}
```

### Mẫu này cố tình không gán tên parser package

Điểm quan trọng là **interface** `secureXmlParser`:

- Nhận only bounded bytes.
- Từ chối DOCTYPE/DTD theo policy.
- Không resolve external resources.
- Từ chối XML quá depth/nodes/text budgets.
- Trả object có schema đã validate.
- Không trả/ghi raw parser error details.
- Không gọi arbitrary network/filesystem/tool theo nội dung XML.

**Express raw parser không có trách nhiệm phòng chống entity expansion**; ứng dụng phải kiểm parser riêng. `inflate:false` làm từ chối compressed request theo middleware semantics, nhưng edge/proxy vẫn có thể decompress trước; cấu hình nhiều tầng phải được test.

## 36. Node: có nên tự tìm `<!DOCTYPE` bằng regex?

Một pattern thường thấy:

```javascript
if (xmlText.includes("<!DOCTYPE")) {
  throw new Error("DOCTYPE_NOT_ALLOWED");
}
```

Nó có thể hữu ích như **tín hiệu sớm trong một profile xác định**, nhưng không nên là **kiểm soát duy nhất** vì:

- Parser có thể áp encoding khác.
- Case/whitespace/byte representation có thể gây sai lệch.
- Comment/CDATA có thể chứa text giống DOCTYPE nhưng không có DTD.
- XML declaration và XML parsing rules có ngữ nghĩa riêng.
- Có thể có dữ liệu bị decode/normalize lại sau check.
- Chính công đoạn chuyển bytes sang string có thể tăng memory.
- Parser downstream vẫn có thể bật external resolution.

**Chính XML parser phải enforce DTD policy**; nếu chưa thể chứng minh, chọn parser cho phép kiểm soát hoặc từ chối XML feature.

## 37. libxml2: tránh các tùy chọn mở rộng quyền xử lý entity

Trong hệ sinh thái libxml2, có các options ảnh hưởng đến resource usage và entity behavior:

- `XML_PARSE_NOENT`: yêu cầu **thay thế entity references**, có thể mở rộng attack surface với untrusted XML.
- `XML_PARSE_DTDLOAD`: yêu cầu load external DTD.
- `XML_PARSE_DTDVALID`: liên quan validation DTD và có thể load resources.
- `XML_PARSE_NONET`: chặn network fetching ở những đường hỗ trợ; **không phải policy chống mọi local file access**.
- `XML_PARSE_HUGE`: nới các safety limits dành cho văn bản/cấu trúc rất lớn.

**Không bật `NOENT`, `DTDLOAD` hoặc `HUGE` chỉ để parse được tệp chưa tin cậy**, và không coi `NONET` là một giải pháp độc lập cho internal entity bombs.

Parser defaults, network callbacks, catalogs và options có thể đổi theo phiên bản libxml2. Nếu business cần DTD, phải tạo resource policy nghiêm, hạn source URI, budgets và test.

## 38. PHP DOMDocument/XMLReader: không dùng mẹo deprecated làm lá chắn

Trong PHP, DOM/XMLReader thường dựa vào libxml. Các điểm cần review:

- `DOMDocument::loadXML`/`load` options.
- `DOMDocument::resolveExternals` và `substituteEntities`.
- `XMLReader` parser properties cho DTD loading/entity substitution/validation.
- `LIBXML_NONET`, `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_PARSEHUGE` và version-specific behavior.
- External resource load qua XSLT/XInclude/other library.
- HTTP upload/decompressed byte cap.
- Parser error handling, memory/time limits.
- Output serialization và document node budgets.

**Không xây giải pháp mới dựa trên `libxml_disable_entity_loader` như một “magic switch”**; API này đã bị deprecate trong PHP 8+ và behavior khác nhau giữa phiên bản. Dùng parser-level configuration/secure library được kiểm trên runtime thật.

Một XML parser chỉ có `LIBXML_NONET` **không được mặc định xem là chặn DTD/internal expansion**.

## 39. SOAP và XML web services: kiểm cả transport lẫn XML stack

SOAP/WS-* có thể cần XML nhiều layers:

```text
HTTP/SOAP request
  → proxy/body decoder
  → SOAP envelope parser
  → XML deserializer
  → schema validation
  → business method
  → SOAP response serializer
```

Có thể có nhiều parser/deserializers, không chỉ một.

Tối thiểu:

- Giới hạn HTTP bytes/decompressed bytes.
- Chặn custom DTD/external entities nếu protocol không yêu cầu.
- Strict SOAP schema và envelope size.
- Bound header count, body depth, attachment size, MIME parts.
- Không auto-resolve external schemas/imports.
- Timeouts và concurrency quotas cho endpoint.
- Không log raw envelope có credentials/PII.
- Kiểm parser ở **cả inbound/outbound transformations**.
- Đánh giá XML signature/canonicalization cost nếu dịch vụ dùng WS-Security.

**Một SOAP library “thường an toàn” vẫn cần xác minh defaults và các tùy chọn triển khai theo version**.

## 40. SAML và XML signatures: giữ an toàn mà không phá giao thức

SAML hoặc các giao thức ký XML có yêu cầu canonicalization/signature verification phức tạp. Đừng sửa tài liệu đã ký tùy tiện trước khi verify:

- DTD có cần trong profile thực không?
- Signature verification đang diễn ra ở đâu?
- Có dùng canonicalization transforms hoặc external references không?
- Signed assertion có bị attacker wrap/đổi object được dùng sau verify không?
- Parser và signature library có kiểm cùng một cây/document scope không?
- Giới hạn signature transforms, references, nodes và processing time?
- Có object-level validation của audience/issuer/recipient/time?
- Metadata fetch/cert trust có policy và caching bounded?

**XML entity limit là cần thiết nhưng không đủ** cho authentication protocols có XML signatures. Việc chặn DTD phải kết hợp thử nghiệm tương thích với giao thức; không tự nới toàn bộ entity budget để “sửa” lỗi integration.

## 41. XInclude và XSLT không phải XML entity, nhưng dễ bị bỏ sót

Ngay cả khi custom entities bị cấm:

- XInclude có thể đưa nội dung từ tài nguyên khác vào XML document.
- XSLT có thể import/include stylesheet và trong một số engines gọi đến external documents.
- XPath selectors có thể gây tốn CPU trên tree lớn.
- XML Schema imports có thể đòi resolve external URIs.
- Application custom code có thể đọc `href` rồi fetch URL.

**Đừng gọi những rủi ro này đều là XEE**. Chúng là **related interpreter/resource-boundary risks** cần guardrails riêng.

Bộ kiểm tổng hợp:

```text
XML input:
  entity / DTD controls
  size / depth / node budgets

XML transformations:
  external resolution disabled/allowlisted
  stylesheet/expression source trusted
  CPU/memory/output budgets

Application sinks:
  SQL/LDAP/XPath parameterization
  URL/filename policy
  HTML contextual encoding
```

## 42. XML Schema validation cũng có thể tốn tài nguyên

Một sai lầm là “sau parser tôi sẽ validate XSD nên XML xấu không nguy hiểm”. XML parser thường phải xử lý nhiều nội dung **trước khi schema validation**.

Ngoài ra:

- XSD imports/includes có external resolution rules.
- Schema compilation có cost lớn và nên dùng trusted/cached schema khi thích hợp.
- Validation trên DOM lớn có thể tăng memory.
- Repeated invalid requests có thể gây CPU amplification.
- Detailed validation errors có thể tạo logs lớn hoặc echo PII.
- Recursive schema/content models cần parser/validator limits riêng.

**Giới hạn input và parser phải áp trước hoặc trong quá trình xử lý**, không đợi XSD quyết định nội dung hợp lệ.

## 43. DTD catalog/allowlist trong hệ thống legacy

Một số legacy systems không thể bỏ DTD ngay. Có thể dùng **trusted local catalog** để ánh xạ known public/system identifiers sang tài nguyên đã đóng gói, thay vì cho fetch arbitrary URL.

Cần ràng buộc:

1. Danh sách DTD IDs cố định do server sở hữu.
2. Không nhận tùy ý `SYSTEM "file://..."` hoặc network URIs.
3. External resolver chỉ cấp resources trong allowlist.
4. DTD files có version/hash và review.
5. Entity expansion count/size budgets vẫn áp.
6. Cả parameter và general entity handling được test.
7. Tối đa số lần include/import, độ sâu và thời gian.
8. Không cấp quyền filesystem rộng cho parser.
9. Có regression tests và migration plan để giảm DTD dependence.

**Local catalog hạn chế external resolution, không tự bảo đảm nội dung DTD an toàn hay entity expansion bounded**.

## 44. Kết quả XML đã parse vẫn phải được validate nghiệp vụ

Một XML document hoàn toàn hợp lệ và không có DTD vẫn có thể chứa:

- Quá nhiều invoice lines.
- Tên file/path không hợp lệ.
- URL tới private network.
- Query filter hoặc XPath fragments.
- HTML-rich text sẽ được render trên web.
- Tên người dùng/tenant ID ngoài quyền.
- Giá trị quá dài cho database field.
- Metadata ảnh hưởng logging/CSV.
- Text chứa prompt injection hướng agent.

Do đó **XML entity limit** là một kiểm soát **availability của parser**, không thay input validation, AuthZ, output encoding và safe interpreter APIs ở downstream.

## 45. Kết hợp parser và service-level resource budgets

Một request có thể chỉ dùng 50 MiB peak memory, nhưng 100 requests đồng thời có thể tiêu tốn nhiều GiB.

Tư duy budget:

\[
\text{aggregate peak memory}
\approx \text{per-request peak}\times\text{concurrent parses}
+\text{baseline service memory}
\]

Mô hình chỉ để ước lượng; memory có thể dùng chung/cached hoặc tăng khác nhau, cần đo bằng profiling thực.

Cơ chế:

- Per-user/per-tenant rate limits.
- Request size limit và reject sớm.
- Bounded XML parser pool/concurrency.
- Timeout/deadline từ gateway tới worker.
- Memory/CPU quotas ở container/process.
- Queue length/age limits và backpressure.
- Cost-based admission nếu XML workload nặng.
- Fail fast dưới overload thay vì queue vô hạn.
- Mức ưu tiên cho critical internal traffic theo policy.

**Một parser có entity limit đúng vẫn có thể bị DoS tổng hợp** khi đối tượng tấn công gửi nhiều tài liệu hợp lệ nhưng đắt.

## 46. Timeout của HTTP không nhất thiết dừng parser đang chạy

Một HTTP client hoặc reverse proxy trả 504 không bảo đảm backend đã **dừng parse XML**. Nếu parser là synchronous CPU-bound operation:

- Deadline ở caller có thể hết, nhưng worker vẫn xử lý.
- Request connection bị đóng không nhất thiết cancel parser.
- Worker thread bị chiếm lâu, queue requests mới tăng.
- Retry tự động có thể tạo nhiều bản xử lý cùng nội dung.
- Timer callback không chạy khi event loop bị block.
- Thread interruption/cancellation support phụ thuộc parser/runtime.

Phòng vệ:

1. **Reject DTD/unsafe entities** trước tiên.
2. Đặt parser complexity budget có khả năng fail sớm.
3. Dùng dedicated bounded worker/process pool nếu workload có rủi ro.
4. Có CPU/memory/process limits và terminate worker khi quá hạn theo runbook.
5. Truyền cancellation token/deadline nơi parser API hỗ trợ thực sự.
6. Ngăn retries vô hạn và duplicate work bằng idempotency.
7. Monitor “active parses after client disconnect”.

**Timeout chỉ giới hạn thời gian chờ quan sát của caller nếu không có cơ chế cancel workload thật.**

## 47. Memory isolation, OOM và blast radius

Khi XML expansion làm cạn heap, những phản ứng có thể xảy ra:

- GC pressure và latency tăng mạnh.
- Parser throw allocation/limit exception.
- Worker OOM hoặc process crash.
- Pod bị OOMKilled/restarted.
- Requests khác chung instance bị ảnh hưởng.
- Background tasks mất state tạm thời.

Một triển khai cần xem:

| Lớp | Cơ chế | Mục tiêu |
| --- | --- | --- |
| Parser | Entity/depth/char limits | Chặn amplification trước OOM |
| Worker | Bounded queue/concurrency | Tránh cộng dồn requests |
| Process/container | Memory/CPU limits | Giới hạn blast radius |
| Gateway | Rate/body caps | Giảm lưu lượng độc hại |
| Service | Graceful overload shedding | Bảo vệ người dùng khác |
| Orchestrator | Autoscale/restart safeguards | Không tạo restart storm |
| Monitoring | Memory/GC/CPU/queue alerts | Phát hiện trước sự cố diện rộng |

**Tăng RAM hoặc autoscale không sửa root cause parser.** Nếu per-request work không bounded, autoscale có thể chỉ làm tăng chi phí và bề mặt chịu tải.

## 48. HTTP compression và double-decode: hai tầng khuếch đại

Một request có thể được nén qua `Content-Encoding: gzip` hoặc được nhận từ một file archive. Có thể xảy ra:

```text
Compressed transfer bytes
  → HTTP decompression produces larger XML bytes
  → XML parser expands entities again
  → downstream DOM / transform builds more objects
```

Do đó kiểm ba điều:

1. **Compressed bytes:** mạng/gateway phải có cap.
2. **Inflated bytes:** body sau decompression phải có cap tuyệt đối.
3. **Expanded XML:** parser cần entity/document budgets.

Nếu một proxy đã decompress trước app, app-level raw-body cap đang đo **representation sau proxy**. Ghi rõ limit ở tầng nào.

Không kiểm entity safety bằng cách **tự inflate không giới hạn rồi mới đo size**; decompression cũng có thể bị khai thác.

## 49. Content-Encoding, Content-Type và parser selection

Một API nhận XML cần contract rõ:

- `application/xml` và `text/xml` có được hỗ trợ không?
- `application/soap+xml` hoặc `+xml` suffix formats có được phép?
- `Content-Encoding` nào được hỗ trợ?
- Parser nào được chọn cho từng route/media type?
- Có fallback sniff XML từ `text/plain` hoặc attachment không?
- Response status/media type khi reject thế nào?
- Có nhiều parser theo Accept/feature flag/client version không?

Một lỗi:

```text
JSON-only endpoint → unsupported XML body
  → fallback parser tries XML with permissive defaults
```

Đây là một đường bất ngờ. **Không auto-parse XML ở các routes không cần XML**. Format negotiation cũng cần giới hạn quyền tải external resources.

## 50. Đường lỗi của parser phải ít tốn tài nguyên

Nếu parser reject XML:

- Không cố pretty-print toàn bộ XML đã bị từ chối.
- Không echo raw DTD/entity declarations ra HTML error page.
- Không capture nguyên request body trong mọi warning log.
- Không serialize huge exception cause chains.
- Không retry parsing với một thư viện permissive khác.
- Không tải tài nguyên ngoài để “giải thích lỗi”.
- Không tự tạo incident ticket chứa raw payload lớn.
- Dùng server-owned error code và bounded request ID.

Một API response:

```json
{
  "code": "INVALID_XML",
  "message": "Tài liệu XML không đáp ứng định dạng hoặc giới hạn cho phép.",
  "requestId": "req-test-017"
}
```

### Status

- `400` có thể hợp với malformed XML/forbidden DTD.
- `413` có thể hợp với body quá lớn ở HTTP boundary.
- `415` có thể hợp với Content-Type/Content-Encoding không hỗ trợ.
- `422` có thể hợp với XML hợp lệ nhưng không đạt business schema.
- `429` nếu vượt rate/quota.
- `500` chỉ cho unexpected internal faults.

**Ánh xạ cụ thể theo API contract**, không ép parser libraries tự quyết public body bằng `exception.message`.

## 51. Logging và privacy khi phát hiện XML entity abuse

Dữ liệu log nên hữu ích mà không bị khuếch đại:

```json
{
  "event_type": "xml.parse_rejected",
  "reason_code": "DTD_NOT_ALLOWED",
  "service_id": "document-importer",
  "route_id": "POST /api/import",
  "request_id": "req-test-017",
  "raw_body_bytes_bucket": "32-64KiB",
  "parser_profile": "no-dtd-v2",
  "outcome": "rejected"
}
```

Tránh log:

- Raw XML có token/PII.
- Full entity declarations.
- External URIs có credentials.
- Internal path từ parser exceptions.
- Serialized DOM hoặc expanded text.
- Unlimited stack/error payloads.
- Per-request raw text làm metrics label.

**Structured log giúp tách fields, nhưng viewer/export vẫn phải coi text chưa tin cậy là dữ liệu**, không compile thành HTML/CSV formula/AI instruction.

## 52. Metrics an toàn để phát hiện DoS

Một số chỉ số:

| Metric | Ý nghĩa | Cardinality policy |
| --- | --- | --- |
| `xml_parse_requests_total` | Số requests XML | Bounded route/status |
| `xml_parse_rejected_total` | Số reject theo reason | Reason enum |
| `xml_parse_duration_seconds` | Latency parser | Histogram |
| `xml_raw_bytes` | Bytes XML vào parser | Histogram |
| `xml_inflated_bytes` | Bytes sau decompress | Histogram |
| `xml_active_parses` | Concurrency hiện tại | Gauge |
| `xml_parser_queue_depth` | Backpressure | Gauge |
| `xml_parser_worker_restarts_total` | Availability signal | Bounded reason |
| `xml_entity_budget_exceeded_total` | Reject do entity policy | Label theo profile/rule |
| `xml_cpu_seconds` | CPU tiêu thụ nếu đo được | Aggregate |
| `xml_dom_nodes` | Nodes tạo trong bounded parse | Histogram |
| `xml_parsed_text_chars` | Text size sau parse khi an toàn | Histogram |

**Không thêm raw XML, arbitrary URL hay request ID làm metric labels** vì high cardinality và privacy. Request ID có thể nằm trong restricted trace/log events với retention phù hợp.

## 53. Cảnh báo và tín hiệu cần kết hợp

Một alert “INVALID_XML tăng” chưa chắc có tấn công:

- Client deploy sai schema cũng gây 400 spike.
- DTD legitimate cũ bị từ chối sau upgrade.
- Bot gửi malformed XML.
- Parser library thay default behavior.
- Gateway/body limit vừa giảm.
- Một integration mới gửi gzip không hỗ trợ.

Kết hợp signals:

1. Rejection ratio tăng và phân bố routes/tenants.
2. P95/P99 parse time, CPU và heap.
3. Worker pool saturation/queue depth.
4. Gateway 413/415/429 và parser 400.
5. Tỷ lệ inbound compressed/inflated bytes.
6. Agent/parser version thay đổi gần đây.
7. Người dùng hợp lệ bị ảnh hưởng.
8. Số lượng requests từ một principal hoặc network (theo privacy policy).
9. Memory/OOM/restart events.
10. Tình trạng canary/known-safe XML tests.

**Giữ phân biệt “suspicious inputs” với “confirmed resource exhaustion”** trong incident report.

## 54. XML input profile theo từng endpoint

Thay vì một global XML cap mơ hồ, định nghĩa profile:

| Profile | Ví dụ nhiệm vụ | DTD | Hạn chế chính |
| --- | --- | --- | --- |
| Minimal notification | Webhook thông báo nhỏ | Cấm | Raw bytes nhỏ, depth/node thấp |
| Order payload | SOAP/XML nghiệp vụ | Cấm nếu không cần | Schema, fields/arrays, body cap |
| Document metadata | XML metadata | Cấm | Attributes, text lengths, no external |
| Legacy internal DTD | Trusted profile có kiểm soát | Hạn chế | Explicit entities, positive quotas, resolver deny |
| Bulk import | File XML lớn được phép | Cấm/explicit | Streaming, quotas, worker isolation |
| SAML assertion | XML authentication protocol | Theo profile | Trusted parser/signature verification, limits |
| XSLT workflow | Transform đã duyệt | XML input DTD policy | Stylesheet trusted, external resolver off, output cap |

**Bảng không đưa số cap cố định** vì mỗi app có workload và resources khác nhau. Các giá trị phải xuất phát từ contract, profiling, worst-case legitimate inputs và risk appetite.

## 55. Chọn limit: từ baseline tới ngưỡng có kiểm chứng

Quy trình:

1. Thống kê **legitimate XML shapes** (sizes, depth, node count, attributes), không lưu raw PII ngoài policy.
2. Xác định “mức lớn hợp lệ” theo schema/business.
3. Tính headroom được phê duyệt, không mặc định gấp 100 lần.
4. Chọn cap để parser reject trước khi chạm SLO/memory budget.
5. Thử max−1/max/max+1 trên từng đơn vị mà parser dùng.
6. Test concurrency ở mức kiểm soát với synthetic inputs.
7. Test compressed content/decompression nếu được hỗ trợ.
8. Test XML DTD nhỏ hợp lệ hoặc explicitly reject nếu policy cấm.
9. Ghi version/profiles cho từng service và route.
10. Theo dõi legitimate rejection rate sau rollout, điều chỉnh có review.

**Đừng coi “default limit” là con số chuẩn cho mọi ứng dụng.** Nếu tăng limit sau khi thấy lỗi, phải xác minh vì sao input đó cần được chấp nhận và tác động tài nguyên.

## 56. Security budgets theo ba thời điểm

Một tài liệu có thể tiêu tốn tài nguyên tại:

### Trước parser

- HTTP body buffering.
- TLS termination, decompression.
- Multipart/form upload parsing.
- MIME/content-type sniffing.
- Queue/materialization.

### Trong parser

- DTD/entity declarations và expansions.
- Charset decoding, Unicode normalization.
- Namespace/attribute processing.
- DOM allocation hoặc SAX/stream callbacks.

### Sau parser

- XSD validation, XPath/XSLT.
- Schema-to-object deserialization.
- DB writes, HTML rendering.
- JSON/XML output serialization.
- Search indexing, caching, logging.

**Một entity limit đúng chỉ kiểm một phần giai đoạn giữa**. Khi đánh giá DoS, profiler phải cho thấy chi phí ở cả ba.

## 57. Backpressure: hạn chế số parser chạy cùng lúc

Một ví dụ policy conceptual:

```text
Per-process:
  active XML parses <= bounded worker count
  queue depth <= bounded capacity
  parse deadline <= service-approved budget
  max input bytes <= endpoint contract

Per tenant/user:
  rate budget and concurrency budget

Overload response:
  429 or 503 according to API contract
  no unbounded queue or body buffering
```

Không nên bọc request trong semaphore sau khi **đã đọc/decompress nguyên body không giới hạn**. Hãy áp caps càng sớm càng tốt và chống tích lũy chờ slot.

Nếu app chạy nhiều replicas, global/tenant quotas có thể cần lớp shared gateway; local semaphore không tự giới hạn toàn cluster.

## 58. Retry amplification: lỗi XML không nên được thử mãi

Một client có thể retry khi nhận 400/413 mà không sửa payload. Một job queue có thể retry parser exception nhiều lần.

Phân biệt:

- **Permanent input error:** DTD forbidden, XML malformed, schema reject → không retry vô hạn.
- **Transient infrastructure error:** Worker unavailable, temporary storage issue → retry có backoff/idempotency.
- **Resource budget exceeded:** Không tăng cap tự động cho cùng payload; cần policy quyết định có xử lý qua profile khác không.
- **Timeout after side effects:** Kiểm commit outcome trước retry.

Thiết kế dead-letter queue giữ **minimal metadata và restricted evidence link**, không copy raw XML lớn sang mọi alert/ticket.

**Retry policy là một phần của DoS defense** vì có thể biến một input từ chối thành nhiều lần parse tốn tài nguyên.

## 59. Kiểm soát ngay ở file upload và XML archives

Không phải XML nào cũng đến từ HTTP body trực tiếp:

- `.xml` file upload.
- ZIP chứa nhiều XML records.
- Office file formats dựa trên XML trong ZIP.
- SAML/document attachments.
- Batch import từ object storage.
- Worker nhận URL rồi tải XML.

Cần các giới hạn độc lập:

1. Upload/remote download bytes.
2. Compression ratio và total extracted bytes.
3. Archive entry count/depth và path traversal.
4. Per-entry XML bytes.
5. DTD/entity parser policy.
6. Nodes, text fields, arrays và document depth.
7. Aggregate batch cost/concurrency.
8. Storage/IO quotas và cleanup.
9. Output/transformation budgets.
10. Access control cho file IDs/tenants.

**Chặn XML DTD không giải quyết ZIP bomb**, và giới hạn ZIP không ngăn XML entity expansion trong file XML nhỏ được giải nén.

## 60. DOM hay streaming? Quyết định theo nhu cầu và giới hạn

| Cách xử lý | Ưu điểm | Rủi ro/caveat |
| --- | --- | --- |
| DOM/tree | Dễ truy cập ngẫu nhiên, XPath | Memory thường tăng theo document tree |
| SAX/event | Không cần materialize toàn tree | Handler có thể tự buffer vô hạn |
| Pull streaming | Kiểm soát loop/cancellation dễ hơn | Business logic phức tạp, vẫn cần quotas |
| Model binding | API thuận tiện cho schema/object | Có thể materialize large graphs |
| Full XML-to-JSON conversion | Dễ tích hợp JS/data pipeline | Có thể tạo objects/arrays cực lớn |
| XSLT transform | Powerful document transformation | Recursion/output/external references có cost riêng |

**Không có parser style nào tự chống XEE/DoS**. Chọn cách phù hợp nghiệp vụ và implement DTD/entity/resource policies ở đúng chỗ.

## 61. Test matrix cho XML entity limits

| Case | Input dạng nào | Kỳ vọng |
| --- | --- | --- |
| Basic XML | Một element + text ngắn | Parse thành công |
| Predefined entities | `&amp;`, `&lt;` trong text | Được hiểu như ký tự |
| Numeric references | `&#65;`, `&#x41;` | Trả ký tự theo XML |
| Internal DTD nhỏ | Entity khai báo một lần | **Reject** với no-DTD profile |
| External DTD | `DOCTYPE` có system ID | Reject, không fetch |
| Parameter entity nhỏ | Trong DTD | Reject với no-DTD profile |
| Unknown entity | `&notdeclared;` | Parse error |
| Invalid XML | Thiếu closing tag | 400/contract |
| Raw byte cap | Size vượt 1 byte so với limit | Reject trước parser |
| Max depth | XML nested max+1 | Reject theo depth budget |
| Attribute count | Một element có quá nhiều attrs | Reject theo schema/parser |
| Many sibling nodes | Tổng nodes vượt cap | Reject bounded |
| Very long text | Text length vượt field cap | Reject |
| Compressed body | Encoding unsupported hoặc inflated >cap | Reject an toàn |
| Concurrency | Nhiều XML hợp lệ nhỏ | Resource quota/rate đúng |
| Unsupported feature | Parser không hỗ trợ no-DTD option | Fail closed |
| Transformation | XML hợp lệ nhưng XSLT/Schema đắt | Downstream budgets |
| Logging path | Parser error chứa test canary | Không echo/raw log payload |

**Dùng fixtures nhỏ và giới hạn tài nguyên của test process.** Một “Billion Laughs” payload đầy đủ không cần thiết để kiểm việc reject DTD; nó có thể làm hỏng CI hoặc máy người phát triển.

## 62. Python/Pytest: kiểm parser từ chối DTD nhỏ

Giả sử `parse_untrusted_xml` là hàm ở mục 28:

```python
import pytest

from xml_secure import parse_untrusted_xml

def test_basic_xml_is_accepted():
    root = parse_untrusted_xml(b"<note>Hello</note>")
    assert root.tag == "note"
    assert root.text == "Hello"

def test_predefined_and_numeric_entities_work():
    root = parse_untrusted_xml(
        b"<note>A &amp; B &#65;</note>"
    )
    assert root.text == "A & B A"

def test_internal_dtd_is_rejected():
    small_dtd = (
        b'<!DOCTYPE note [<!ENTITY word "ok">]>'
        b"<note>&word;</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_untrusted_xml(small_dtd)

def test_external_dtd_is_rejected():
    xml_bytes = (
        b'<!DOCTYPE note SYSTEM "https://example.invalid/test.dtd">'
        b"<note>demo</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_untrusted_xml(xml_bytes)

def test_input_above_raw_limit_is_rejected():
    with pytest.raises(ValueError, match="XML_TOO_LARGE"):
        parse_untrusted_xml(b"x" * (64 * 1024 + 1))
```

### Vì sao test này có giá trị?

- XML bình thường không bị chặn quá tay.
- XML predefined/numeric references vẫn hợp lệ.
- Chỉ **DTD nhỏ** cũng bị reject: đủ kiểm chính sách no-DTD.
- Không cần sinh dữ liệu phình nở hoặc gọi HTTP destination thật.
- Raw bytes cap được kiểm độc lập với parser.

**Test này không tự chứng minh memory/depth/concurrency limits**; cần bổ sung kiểm riêng và chạy với version `defusedxml`/Python/Expat mục tiêu.

## 63. Java JUnit: test chính sách no-DTD

Với `SafeXmlDom.parse` ở mục 20:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;

class SafeXmlDomTest {
    @Test
    void ordinaryXmlWorks() throws Exception {
        byte[] input = "<root>A &amp; B</root>"
            .getBytes(StandardCharsets.UTF_8);
        Document doc = SafeXmlDom.parse(input);
        assertEquals("A & B",
            doc.getDocumentElement().getTextContent());
    }

    @Test
    void evenSmallDtdIsRejected() {
        String xml = "<!DOCTYPE root [<!ENTITY a 'ok'>]>"
            + "<root>&a;</root>";
        assertThrows(Exception.class,
            () -> SafeXmlDom.parse(
                xml.getBytes(StandardCharsets.UTF_8)
            )
        );
    }

    @Test
    void rawByteCapIsEnforced() {
        byte[] bytes = new byte[64 * 1024 + 1];
        assertThrows(IllegalArgumentException.class,
            () -> SafeXmlDom.parse(bytes));
    }
}
```

### Lưu ý

- `assertThrows(Exception.class)` rộng ở test DTD để minh họa policy rejection; trong production tests nên assert **exception class/code cụ thể** của parser/provider đang dùng và chắc chắn không phải lỗi startup ngoài ý muốn.
- Nếu JAXP feature không được hỗ trợ trên runtime, parse phải fail closed; đó là **configuration failure cần sửa**, không nên coi là rejection security test đã pass.
- Chạy suite trên cùng JDK/parser provider của deployment.
- Không cung cấp external system ID trỏ tới endpoint có secret khi test.

## 64. .NET xUnit: XML có DTD phải bị từ chối

Với `SecureXmlReader.CountElements` mục 25:

```csharp
using System;
using System.IO;
using System.Text;
using System.Xml;
using Xunit;

public class SecureXmlReaderTests
{
    [Fact]
    public void SimpleXmlWorks()
    {
        byte[] raw = Encoding.UTF8.GetBytes(
            "<root><item>one</item></root>"
        );
        Assert.Equal(2, SecureXmlReader.CountElements(raw));
    }

    [Fact]
    public void SmallDtdIsRejected()
    {
        byte[] raw = Encoding.UTF8.GetBytes(
            "<!DOCTYPE root [<!ENTITY a 'ok'>]>" +
            "<root>&a;</root>"
        );
        Assert.ThrowsAny<XmlException>(
            () => SecureXmlReader.CountElements(raw)
        );
    }

    [Fact]
    public void RawBodyTooLargeIsRejected()
    {
        byte[] raw = new byte[64 * 1024 + 1];
        Assert.Throws<InvalidDataException>(
            () => SecureXmlReader.CountElements(raw)
        );
    }
}
```

Test này thể hiện một app không có nhu cầu DTD. Nếu business dùng `DtdProcessing.Parse`, cần test positive entity limits theo **số ký tự thực** và kiểm external entity resolution vẫn bị cấm.

**Đừng đặt `MaxCharactersFromEntities=0` với ý tưởng rằng 0 nghĩa “không cho entity nào”.** Trong ngữ cảnh reader settings, 0 có thể đồng nghĩa **không có hạn mức**, nên hãy dùng no-DTD policy hoặc positive quota đã test.

## 65. Go tests: DTD, bytes và độ sâu đều phải bị kiểm

Dựa trên `ValidateXML` ở mục 32:

```go
package xmlsafe

import (
    "errors"
    "strings"
    "testing"
)

func TestOrdinaryXML(t *testing.T) {
    err := ValidateXML(strings.NewReader(
        "<root><item>A &amp; B</item></root>",
    ))
    if err != nil {
        t.Fatalf("valid XML rejected: %v", err)
    }
}

func TestSmallDTDIsRejected(t *testing.T) {
    value := "<!DOCTYPE root [<!ENTITY a 'ok'>]>" +
        "<root>&a;</root>"
    if err := ValidateXML(strings.NewReader(value)); err != ErrDTD {
        t.Fatalf("expected DTD rejection, got %v", err)
    }
}

func TestRawBytesLimit(t *testing.T) {
    raw := strings.Repeat("x", MaxXMLBytes+1)
    err := ValidateXML(strings.NewReader(raw))
    if !errors.Is(err, ErrXMLLimit) {
        t.Fatalf("expected byte limit, got %v", err)
    }
}

func TestElementDepthLimit(t *testing.T) {
    value := strings.Repeat("<a>", MaxDepth+1) +
        strings.Repeat("</a>", MaxDepth+1)
    err := ValidateXML(strings.NewReader(value))
    if !errors.Is(err, ErrXMLLimit) {
        t.Fatalf("expected depth limit, got %v", err)
    }
}
```

Tests này không sử dụng entity amplification lớn; kiểm policy bằng DTD nhỏ và structural bounds.

**Test process có thể bị treo nếu parser implementation hoặc ứng dụng được thay đổi sai**; chạy trong CI sandbox với timeout/resource limits theo quy trình.

## 66. Node/Supertest: kiểm HTTP boundary riêng khỏi XML parser

Với `makeXmlApp(secureXmlParser)` mục 35, tạo một test double chỉ để kiểm **Express route và raw body limit**:

```javascript
import request from "supertest";
import { describe, expect, it } from "vitest";
import { makeXmlApp } from "./xml-app.js";

const mockParser = raw => {
  if (raw.includes(Buffer.from("<!DOCTYPE"))) {
    // Đây là mock để kiểm route, KHÔNG phải XML security parser.
    const error = new Error("DTD_NOT_ALLOWED");
    error.code = "DTD_NOT_ALLOWED";
    throw error;
  }
  return { id: "test-record" };
};

describe("XML HTTP contract", () => {
  it("cho phép XML nhỏ ở content type đúng", async () => {
    const app = makeXmlApp(mockParser);
    const response = await request(app)
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from("<root>ok</root>"));

    expect(response.status).toBe(200);
    expect(response.body.code).toBe("OK");
  });

  it("rejected DTD không echo raw input", async () => {
    const app = makeXmlApp(mockParser);
    const body = '<!DOCTYPE r [<!ENTITY a "ok">]><r>&a;</r>';
    const response = await request(app)
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from(body));

    expect(response.status).toBe(400);
    expect(response.body).toEqual({ code: "INVALID_XML" });
    expect(response.text).not.toContain("<!ENTITY");
  });

  it("chặn raw payload vượt cap", async () => {
    const app = makeXmlApp(mockParser);
    const response = await request(app)
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.alloc(128 * 1024, 120));

    expect(response.status).toBe(413);
    expect(response.body.code).toBe("BODY_TOO_LARGE");
  });
});
```

### Giới hạn test

`mockParser` chỉ tìm một substring và **không an toàn để dùng thật**. Test trên chứng minh route contract và error handling. Để chứng minh XML parser, phải dùng **implementation thực đã harden** và test DTD rejection, external resolution, entity/resource budgets ở cùng dependency version.

## 67. Boundary tests: max−1, max, max+1

Giả sử profile có:

```text
Max raw XML bytes: B
Max depth: D
Max elements: N
Max character data: T
Max allowed concurrent parses: C
```

Cần test tối thiểu:

| Dimension | Bên dưới limit | Tại limit | Vượt limit |
| --- | --- | --- | --- |
| Bytes | B−1 | B | B+1 |
| Element depth | D−1 | D | D+1 |
| Node count | N−1 | N | N+1 |
| Text characters | T−1 | T | T+1 |
| Concurrency | C−1 | C | C+1 |

Nhưng phải xác minh XML fixtures **vẫn hợp lệ** ở mỗi điểm: Ví dụ một payload toàn ký tự `x` dài B+1 sẽ bị body cap chặn, nhưng không kiểm parser depth. Với body-limit test, điều đó là chủ đích.

**Không nhầm test limit với test syntax**. Muốn kiểm depth, sử dụng XML well-formed có số tầng định trước và vẫn trong raw byte cap.

## 68. Test đối chiếu khi DTD bị cấm

Một test suite tốt cần cả positive lẫn negative cases:

### Positive

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice id="42">
  <note>A &amp; B</note>
</invoice>
```

### Negative: DTD nhỏ, không gây khuếch đại

```xml
<!DOCTYPE invoice [
  <!ENTITY marker "test">
]>
<invoice id="42">
  <note>&marker;</note>
</invoice>
```

Nếu policy là no-DTD:

- Positive XML phải parse thành công.
- Negative XML phải reject **ở parser policy**, không vì test runner network down.
- Không có external resolver invocation.
- Public response không chứa raw DTD.
- Logger không chứa raw test body.
- Parser resource metrics trong budget.

Nếu business có legacy DTD hợp lệ, thay negative policy bằng **positive tiny-DTD acceptance + safely bounded reject tests**, vẫn không cần một actual expansion bomb.

## 69. Test external references không cần một HTTP server thật

Một test có thể dùng **dummy system identifier**:

```xml
<!DOCTYPE invoice SYSTEM "https://example.invalid/not-used.dtd">
<invoice id="42"/>
```

Đối với no-DTD profile, parser phải reject **trước khi external resolution**.

Để chứng minh không có network/file access:

- Fake resolver đếm số invocation.
- Instrumented HTTP client/network sandbox không cho egress.
- Assert parser reject trước fetch.
- Không dùng metadata endpoints, cloud internal addresses hoặc secrets thật trong fixtures.
- Không có outbound attempt được dispatch qua resolver trong test case.
- Nếu test cho phép internal DTD, ensure external DTD still denied.

**Một URL `example.invalid` trong fixture chỉ là placeholder**; kết quả bảo mật đến từ cấu hình parser/resolver và event evidence, không dựa vào domain không resolve được.

## 70. Fuzzing XML: tăng tính đa dạng, không tăng sức phá hoại

Các nhóm fuzzing thích hợp trong isolated test:

- XML well-formed nhỏ với tên/attributes khác nhau.
- Unicode và character references.
- Whitespace, comments, CDATA.
- XML declaration/encoding variants.
- Namespace prefixes và attribute counts.
- Nested elements vừa đủ để test limits.
- DTD nhỏ có entity đơn và parameter entity.
- Unknown entity references.
- Malformed closing tags/quotes.
- Boundary byte sizes.
- MIME types và compressed input variants.
- Interleaved requests với bounded concurrency.

**Không tạo payload thực sự khuếch đại theo cấp số nhân tới hàng GiB** hoặc chạy fuzzing không giới hạn thời gian trên hệ thống thật. Có timeout, memory cap, per-case budget và cleanup.

### Oracle cần rõ

Một phép thử không chỉ hỏi “parser có crash không?”, mà phải kiểm:

```text
Expected:
  accepted XML produces correct data
  disallowed DTD rejects deterministically
  oversized/deep inputs reject within budget
  external resolver never executes
  no secret/stack/raw body leaks
  process remains healthy after rejection
```

## 71. Measuring resource usage mà không gây DoS

Một benchmark hợp lệ sử dụng **các documents nhỏ và vừa**, tăng kích thước có kiểm soát:

- Đo cold/warm parser startup.
- Record peak RSS/heap allocation trong process sandbox.
- Ghi P50/P95/P99 parse latency ở load thấp.
- Theo dõi CPU per parse khi có instrumentation.
- Đo parsed node/text counts.
- Theo dõi GC frequency và collection pause.
- Cân bằng concurrency đủ để tìm queue threshold, không vượt test SLO.
- So cùng build/cấu hình khi đổi parser options.
- Không gửi raw payloads/PII vào telemetry.
- Ghi parser/runtime versions và container limits.

**Không cần chạy một entity bomb cỡ lớn để biết reject DTD hay entity budget đã được áp**. Test tiny DTD rejection và quan sát tài nguyên trong các profile hợp lệ.

```mermaid
flowchart LR
  A[Input nhỏ/giả lập hợp lệ] --> B[Sandbox test runner]
  B --> C[Parser và quotas]
  C --> D[Assert status/DTD rejection]
  C --> E[Observe CPU/memory/latency]
  D --> F[Regression evidence]
  E --> F
  G[No production traffic or real secrets] --> B
```

## 72. Property-based testing cho parser contract

Một invariant:

> Với mọi XML có body bytes trong cap, không khai báo DTD, schema hợp lệ và element depth/number trong budget, parser phải xử lý thành công hoặc báo lỗi cú pháp/semantic có giới hạn; không tạo dữ liệu ngoài policy hay thao tác network.

Một số properties:

1. Dữ liệu không chứa `DOCTYPE`/unsupported feature được parse nhất quán.
2. Custom entity declarations bị reject.
3. Predefined XML entities giữ đúng text value.
4. Input vượt raw cap bị reject **trước parser**.
5. Nested elements vượt depth bị reject an toàn.
6. XML document không gây outbound requests.
7. Unknown fields không được chuyển tiếp thành SQL/XPath source.
8. Error response không phản chiếu raw XML.
9. Parser recover không tiếp tục bằng unsafe fallback.
10. Mọi test hoàn tất trong time/memory budget.

**Property generator cần phát sinh dữ liệu bounded**, không để generator tự tăng độ sâu/size ngoài memory của CI.

## 73. Test parser sau upgrade và cấu hình thay đổi

Khi nâng JDK/.NET/Python/Expat/libxml2/Node package/Go runtime:

- Re-run known-small DTD rejection.
- Re-run external resolver deny tests.
- Verify no-DTD configuration still supported.
- Check positive numeric limit semantics, kể cả giá trị `0`.
- Re-run body/decompression caps.
- Re-run element/attribute/text limits.
- Re-run parser error mapping và log redaction.
- Re-run streaming/XSLT/XSD code paths.
- Compare performance baseline và memory.
- Check security advisories/known incompatibilities for actual versions.
- Review code paths dùng parser mặc định ở library mới.

**Một parser “đã an toàn ở bản trước” không tự chứng minh cấu hình bản mới giữ nguyên**, đặc biệt khi app thay providers/adapters hoặc bật tùy chọn tương thích dữ liệu cũ.

## 74. Incident response khi XML parsing gây DoS

Nếu có spike CPU/heap hoặc lỗi parsing liên quan XML:

1. **Triage:** Phân biệt parser CPU amplification, OOM, queue backlog, network timeout hay client gửi file lớn hợp lệ.
2. **Xác định ingress:** Route, media type, source/tenant và time window dựa trên logs đáng tin.
3. **Preserve evidence:** App build, parser/runtime version, route config, reject reasons, request IDs, metrics, truncated/safe samples theo policy.
4. **Đánh giá containment:** Giảm XML concurrency/rate, tắt feature/DTD support hoặc cô lập worker theo runbook.
5. **Không re-run payload trên production:** Dùng fixtures nhỏ/lab nếu cần xác minh.
6. **Kiểm hệ thống liên quan:** Proxy decompression, XML validator, XSLT, DB/queue, file import.
7. **Fix root cause:** Disable DTD hoặc enforce parser-level positive quotas/external-resolution deny.
8. **Kiểm negative/positive tests:** No-DTD rejection và legitimate XML vẫn hoạt động.
9. **Rollout có đo SLO:** Monitoring CPU/memory/rejections, rollback policy nếu false rejects quá lớn.
10. **Postmortem:** Ghi detection gap, phiên bản, limits, affected users và hành động cải thiện.

**Cảnh báo có payload trông giống XEE không tự chứng minh nó đã gây DoS**; cần hiệu ứng thực trên parser/process và bằng chứng tương quan.

## 75. Case study 1 — body nhỏ nhưng DOM memory tăng bất thường

### Bối cảnh

Một endpoint import XML chấp nhận DTD. Raw body vài chục KiB nhưng heap usage tăng mạnh và latency cao ở nhánh DOM builder.

### Giả thuyết

Internal general entities được mở rộng lặp lại, tạo nhiều text hơn nhiều so với raw bytes.

### Cần xác minh

- DTD/entity policy ở parser thực tế.
- Parser framework/library version.
- Trace CPU/heap trong môi trường đo hợp pháp.
- Request size vs expanded text limits.
- DOM builder có allocate toàn bộ nodes không.
- Có simultaneous requests làm aggregate memory tăng thêm không.
- Stack/log có chứa customer content và secret không.

### Remediation

- Nếu không cần DTD: `DOCTYPE` phải được reject.
- Enforce body/decompressed bytes và parser quotas.
- Bounded XML worker pool và memory cap.
- Bổ sung test DTD nhỏ + no-DTD positive.
- Không chỉ tăng heap memory và giữ parser permissive.

**Bài học:** Body size limit không kiểm soát lượng dữ liệu sinh từ entity expansion.

## 76. Case study 2 — chặn external entities nhưng internal XEE vẫn còn

### Bối cảnh

Một nhóm bật `no_network` và vô hiệu external resolver; security check XXE gửi external URL không thấy outbound request, nên đánh dấu “XML safe”. Tuy nhiên parser vẫn expand internal entities.

### Root cause

Hai nhóm bảo vệ bị đánh đồng:

- **External resource access** đã chặn.
- **Internal entity expansion budget** chưa được kiểm.

### Xác minh và sửa

1. Đọc chính xác parser option/version.
2. Kiểm no-DTD policy có thực thi hay không.
3. Dùng DTD nhỏ để chứng minh reject, không cần bomb payload.
4. Nếu phải cho internal DTD, kiểm positive count/size limits.
5. Kiểm parser error trên public API không lộ DTD.
6. Ghi cả XXE test và XEE test trong regression.

**Bài học:** `no_network` không tự thay `disallow DTD` hoặc entity expansion limits.

## 77. Case study 3 — legacy DTD cần thiết nhưng quota đặt 0

### Bối cảnh

Một hệ thống XML legacy thật sự cần internal entity ngắn. Team đặt `MaxCharactersFromEntities=0` với ý nghĩa mong muốn là “không được mở rộng”, nhưng trong API/config cụ thể giá trị 0 lại thể hiện **unlimited**.

### Root cause

- Không đọc semantics của config property.
- Không có boundary tests cho positive quota.
- Chỉ test valid XML bình thường.
- Không test entity expansion counter và resource usage.

### Fix

- Xác định runtime/parser version và định nghĩa units/defaults.
- Chọn positive limit phù hợp cùng document character cap.
- External resolver vẫn phải deny.
- Test tiny valid DTD và over-limit fixture bounded.
- Theo dõi rejection ratio/latency sau rollout.
- Có kế hoạch loại bỏ DTD khi dữ liệu legacy được migrate.

**Bài học:** **Tên setting và số 0 không có ý nghĩa thống nhất giữa thư viện**; test hành vi thực tế là bắt buộc.

## 78. Case study 4 — Node XML library upgrade đổi cách xử lý entity

### Bối cảnh

Ứng dụng Node dùng một XML package được nâng phiên bản. Một option trước đây xử lý entities theo một cách, phiên bản mới thay semantics hoặc XML adapter.

### Dấu hiệu

- Input từng reject nay được parse.
- DOM/output text khác sau decode.
- Parser health tests không có.
- HTTP route vẫn pass happy-path tests.
- Một fallback parser mới bị bật khi parse lỗi.

### Cách làm

1. Pin package + transitive/native dependencies.
2. Chạy no-DTD and external resolver regression trên actual package.
3. Kiểm generated objects/arrays budget.
4. So runtime/resource metrics trước/sau.
5. Không tự revert sang parser cũ có vulnerabilities khác mà thiếu đánh giá.
6. Có test ở API route thật qua gateway/Express middleware.
7. Đưa XML parsing policy thành contract trong security tests.

**Bài học:** Một upgrade không chỉ là thay API syntax; nó có thể thay security behavior của interpreter.

## 79. Case study 5 — import ZIP chứa XML tạo khuếch đại hai tầng

### Bối cảnh

Worker tải ZIP từ object storage. Archive nén rất tốt, trong đó có nhiều XML documents. Worker kiểm compressed file size nhưng không giới hạn extracted bytes hoặc entity budget.

### Hai tầng khuếch đại

```text
ZIP compressed bytes
  → many / large extracted XML documents
  → XML entity expansion or huge DOM
  → object materialization / indexing
```

### Fix

- Giới hạn archive entry count, extracted size, directory depth/path.
- Reject zip-slip/path traversal, symlinks theo policy.
- Giới hạn per-XML raw size.
- Cấm DTD/custom entities nếu không cần.
- Đặt aggregate batch CPU/memory/time budget.
- Quota theo tenant và bounded queue.
- Theo dõi output/indexing size và cleanup.
- Dùng synthetic ZIP fixtures nhỏ để kiểm từng cap.

**Bài học:** Một “file size” không đủ vì dữ liệu có thể phình nhiều lần ở các tầng độc lập.

## 80. Case study 6 — SOAP service có nhiều parser với chính sách khác nhau

### Bối cảnh

API gateway kiểm SOAP payload và từ chối DTD. Nhưng một downstream worker lấy XML string từ message queue rồi parse lại bằng thư viện khác có DTD enabled.

### Sai lầm

- Chỉ test parser đầu vào gateway.
- Tin rằng message từ queue là trusted.
- Dữ liệu vẫn có thể do client kiểm soát sau serialization.
- Không giữ source provenance qua queue.
- Worker account có quyền và tài nguyên khác.

### Remediation

1. Chính sách XML an toàn áp cho **mọi parser boundary**.
2. Không cho DTD trong API contract và worker contract.
3. Bảo toàn source/tenant/request ID cho audit.
4. Áp queue payload size/dead-letter retry limits.
5. Test worker parser trên dữ liệu synthetic riêng.
6. Kiểm XSD/XSLT/XInclude stages.
7. Enforce resource quotas theo worker pool.

**Bài học:** Việc dữ liệu đi qua gateway/queue không tự nâng nó thành dữ liệu đáng tin cho parser khác.

## 81. Case study 7 — SAX stream parser nhưng handler tích lũy text vô hạn

### Bối cảnh

Team chuyển từ DOM sang SAX để giảm memory nhưng handler gom mọi `characters()` events vào một chuỗi lớn để tạo báo cáo.

### Nguyên nhân

- Streaming parser không xây tree, nhưng consumer tự buffer.
- Input có thể chứa nhiều text/nodes hợp lệ.
- Không có total decoded text limit.
- Concurrent requests làm memory tăng.
- Chỉ test documents nhỏ.

### Fix

- Đặt quota tại consumer handler cho tổng text/nodes.
- Flush/batch output bounded hoặc reject khi vượt business cap.
- Nếu không cần DTD, reject ngay trong SAX parser.
- Kiểm resource usage với synthetic documents có nhiều nodes/text.
- Thêm deadline/worker pool và metrics.

**Bài học:** Streaming là kỹ thuật quản lý memory, không thay resource policy cho dữ liệu sau parse.

## 82. Case study 8 — browser/XML khác server parser

### Bối cảnh

Frontend nhận XML response và hiển thị bằng browser DOM, còn backend kiểm input bằng một XML parser riêng.

### Rủi ro

- Browser `DOMParser`, XSLT hoặc XML serializer có behavior khác server.
- Client có thể nhận XML ngoài ý định qua API/media type.
- XML text có thể được chuyển sang HTML bằng unsafe sink.
- Content-Type sniffing hoặc MIME conversion có thể dẫn tới behavior khác.
- Raw XML có thể chứa text/URL sẽ được xử lý ở bước khác.

### Phòng vệ

- Chỉ parse XML ở client khi nghiệp vụ yêu cầu.
- Giới hạn response/input bytes, document depth và UI rendering cost.
- Không convert XML text thành raw `innerHTML`.
- Nếu dùng XSLT client, đánh giá stylesheet/source và output.
- Server không tin rằng một client guard sẽ bảo vệ endpoints.
- Test chính xác browser phiên bản mục tiêu với fixtures nhỏ.

**Bài học:** XML entity limits ở server không đồng nghĩa mọi XML parsing/output context ở browser an toàn.

## 83. Case study 9 — 413 tại proxy nhưng backend vẫn tiêu tốn CPU

### Bối cảnh

Gateway có body cap nhưng một integration nội bộ gửi trực tiếp XML tới backend trên port không đi qua gateway. Backend không có input/parser quotas tương đương.

### Root cause

- Có alternative ingress route.
- Không có app-level byte cap.
- Assumption “gateway luôn ở trước tất cả requests” sai.
- Liveness/restart không phân biệt parser resource abuse.
- Logging gây flood khi request lỗi.

### Fix

1. Khóa network exposure chỉ qua ingress được phép.
2. Enforce app-level byte/DTD/resource limits độc lập.
3. Scope mTLS/service identity cho internal callers nếu cần.
4. Test public và direct internal paths trong môi trường được phép.
5. Align 413/415/error mapping.
6. Ghi service-level overload metrics, không chỉ gateway 4xx.
7. Có network policy/ingress topology evidence.

**Bài học:** Không dựa một tầng edge duy nhất để bảo vệ một interpreter backend có thể được gọi qua đường khác.

## 84. Case study 10 — timeout không hủy đồng bộ XML parser

### Bối cảnh

Một server dùng parser đồng bộ; client timeout sau vài giây, nhưng worker tiếp tục parse, chiếm CPU. Nhiều retries làm tình hình nặng hơn.

### Root cause

- Timeout chỉ áp tới HTTP response/caller.
- Không có parser-level entity limit.
- Worker không có CPU deadline isolation.
- Retry coi lỗi client timeout là transient.
- Queue không bounded.

### Fix

- Chặn DTD hoặc giới hạn entity expansions tại parser.
- Bounded worker pool/process và memory/CPU quotas.
- Cancellation hỗ trợ thật tại parser hoặc process isolation có cơ chế kill.
- Không retry malformed/forbidden DTD như lỗi transient.
- Alert active parses after client disconnect.
- Test bằng synthetic documents nhỏ với controlled time budgets, không chạy bomb.

**Bài học:** Một timeout đẹp trên dashboard không chứng minh workload đã kết thúc.

## 85. Case study 11 — WAF cảnh báo “Billion Laughs” nhưng parser đã từ chối DTD

### Bối cảnh

Một WAF rule phát hiện chữ `<!ENTITY` trong request và đánh dấu mức độ cao. Application log ghi `DTD_NOT_ALLOWED`, không có tăng CPU/memory đáng kể.

### Phân biệt evidence

- WAF event: **suspicious input observed**, có thể đúng hoặc false positive.
- App parser event: **DTD rejected**, nếu test chứng minh config thật.
- Entity expansion: **không quan sát thấy**, khi parser từ chối trước xử lý và instrumentation đầy đủ.
- DoS impact: **không chứng minh được** nếu latency/resources không bị ảnh hưởng.
- Bảo vệ đang hoạt động: Có bằng chứng từ parser policy và tests.

### Hành động

1. Giữ relevant request metadata và app build/parser version.
2. Kiểm sự trùng khớp request ID/time windows.
3. Đánh giá false-positive signature nếu request chỉ đang **trích dẫn** XML DTD như tài liệu học.
4. Không tự giảm cảnh giác nếu traffic/rejections tăng tới mức log flood.
5. Thêm rate limits/low-cardinality telemetry.
6. Báo cáo rõ “attempt rejected” thay vì “DoS exploited”.

**Bài học:** Mức độ nghiêm trọng của input pattern khác với mức độ ảnh hưởng thực tế.

## 86. Case study 12 — nâng giới hạn để “chữa” lỗi document legacy

### Bối cảnh

Một đối tác gửi XML lớn, parser trả lỗi quota. Team tăng entityExpansionLimit hoặc bật large-tree mode để giao dịch thành công.

### Rủi ro

- Có thể nới cả attack surface cho mọi client.
- Không rõ dữ liệu legitimate thực sự cần DTD.
- Không biết đơn vị quota là expansions/characters/nodes.
- Không có test concurrency hay memory headroom.
- Có thể vô tình bật external entity resolution.
- Không có rollback hoặc profile-specific quota.

### Quy trình an toàn hơn

1. Thu metadata thống kê input trong data-privacy policy.
2. Xác định input chứa DTD thực hay chỉ một XML document lớn.
3. Thử parser không DTD với positive user flow.
4. Nếu DTD legacy là bắt buộc, tạo profile riêng theo caller/format.
5. Đặt positive quotas đúng đơn vị, external resolver deny.
6. Đo memory/CPU ở staging với synthetic data.
7. Scope by route/tenant/resource budget, không global unlimited.
8. Rollout theo canary và monitor reject/latency.
9. Ghi owner/expiry của exception DTD.
10. Lên kế hoạch migration khỏi format không cần thiết.

**Bài học:** Không sửa lỗi tương thích bằng cách nới vô hạn các bảo vệ parser mà chưa hiểu root cause.

## 87. Quy trình review code: truy từ XML input đến mọi parser

Một reviewer có thể dùng mô hình:

```text
HTTP/queue/file input
  → body decompression/normalization
  → XML parser A
  → XML object/DOM/text
  → optional XSD/XSLT/XPath
  → parser B / SOAP adapter / worker
  → business sinks and output
```

Tại **mỗi parse boundary**, kiểm:

- Ai kiểm soát input?
- Có DTD/custom entity support không?
- External entities/schema/stylesheet resolution có bị cấm?
- Entity count/size/document limits nào đang áp?
- Raw/decompressed bytes đã bounded chưa?
- Parser có materialize DOM/object graph quá lớn không?
- Code có chuyển sang fallback parser khi gặp lỗi không?
- Async/queue retry có khuếch đại cost không?
- Có instrumentation/metrics về parse workload không?
- Error handling có leak raw XML hoặc tạo log flood không?

**Một API wrapper tên `SafeXmlParser` không đủ chứng minh an toàn**; cần đọc implementation/config và quan sát regression tests.

## 88. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Bình thường XML chỉ có vài KB nên không DoS được.” | Entity expansion có thể khuếch đại dữ liệu rất mạnh |
| “Có 64 KiB body cap là xong.” | Expanded text và DOM memory còn lớn hơn |
| “Giới hạn entity depth là đủ.” | Quadratic blowup còn phụ thuộc số refs và entity size |
| “Chỉ có external entity mới nguy hiểm.” | Internal entities có thể gây XEE |
| “Chặn XXE là đã chặn XEE.” | Phải kiểm DTD/internal expansion budgets |
| “Chặn network là đã an toàn.” | `no_network` không chặn internal XEE |
| “Cấm DTD sẽ chặn luôn `&amp;`.” | Predefined entities và numeric refs vẫn có thể hợp lệ |
| “Entity reference nào cũng là injection.” | Reference hợp lệ không tự là tấn công |
| “SAX streaming không thể OOM.” | Application handler có thể tự buffer vô hạn |
| “Node/Go/Python XML default như nhau.” | Phụ thuộc parser/library/version và options |
| “`huge_tree=True` cải thiện an toàn.” | Có thể nới safety limits |
| “`XML_PARSE_NOENT` vô hại vì XML hợp lệ.” | Đây là option thay entity references, cần hạn chế |
| “`NONET` cấm mọi local file access.” | Chỉ là network-related control ở những đường nhất định |
| “`MaxCharactersFromEntities=0` cấm entity.” | Giá trị 0 có thể mang nghĩa unlimited |
| “Một sanitizer chung bảo vệ mọi interpreter.” | Cần context-specific controls |
| “Parser reject sau expansion cũng tốt.” | Có thể đã bị cạn tài nguyên trước khi reject |
| “XSD validation sẽ chặn parser DoS.” | Parser làm việc trước/during schema validation |
| “XML hợp lệ về cú pháp luôn an toàn.” | Vẫn có thể quá depth/nodes, XSLT hoặc business sinks |
| “Tăng RAM/autoscale sửa entity bombs.” | Không thay parser-level budget |
| “HTTP timeout dừng luôn parser CPU-bound.” | Backend có thể tiếp tục thực thi |
| “Có no-DTD ở gateway là đủ.” | Worker/alternate ingress có thể dùng parser khác |
| “Không có WAF alert là không có XEE.” | Detection signature có blind spots |
| “Có WAF alert nghĩa DoS thành công.” | Cần chứng cứ CPU/memory/availability |
| “Làm test phải gửi bomb XML cỡ lớn.” | Tiny DTD và boundary fixtures thường đủ |
| “Một parser test pass thì mọi route đã an toàn.” | Các paths khác có thể dùng parser khác |
| “Một JDK update không ảnh hưởng XML security.” | Provider/default/config có thể thay |
| “Không có DTD thì không có XML DoS.” | Còn huge documents, depth, attributes, concurrency |
| “XML parser an toàn là downstream luôn an toàn.” | XPath/XSLT/SQL/HTML/tool sinks vẫn cần controls |
| “Log toàn bộ XML giúp security hơn.” | Có nguy cơ PII/secret leakage và log amplification |
| “0 parser errors là metric hoàn hảo.” | Có thể logging/agent không hoạt động |
| “Parser limit đạt là có thể bỏ AuthZ.” | Parser availability khác business authorization |

## 89. Checklist XML entity limit trước release

### Chính sách dữ liệu và DTD

- [ ] Endpoint nào chấp nhận XML được liệt kê rõ?
- [ ] Business contract có thực sự cần DTD/custom entities?
- [ ] Nếu không: DOCTYPE/DTD được từ chối **tại parser**?
- [ ] External general và parameter entities được disable/deny?
- [ ] External DTD/schema/stylesheet resolution bị chặn hoặc allowlist nghiêm?
- [ ] XInclude/XSLT/XPath xử lý external resources theo policy riêng?
- [ ] Predefined entities và numeric character references được xử lý đúng?
- [ ] Có tránh fallback parser permissive khi parser an toàn reject?
- [ ] Legacy DTD exceptions có scope/owner/expiry và positive quotas?
- [ ] App không tự tạo entity map từ untrusted document?

### Giới hạn tài nguyên

- [ ] Raw HTTP bytes có cap tại edge và app?
- [ ] Compressed body/inflated bytes có cap riêng?
- [ ] Parser có quota entity expansion count/size/total chars nếu DTD được phép?
- [ ] Các giới hạn không bị đặt 0/unlimited do hiểu sai semantics?
- [ ] XML document characters, depth, nodes và attributes có giới hạn?
- [ ] Long text/attribute fields có business limits?
- [ ] DOM/object conversion/XSD/XSLT có output/memory/time budgets?
- [ ] CPU/heap quotas được đo cho parser workload thực?
- [ ] Bounded concurrency/queue và per-tenant quotas?
- [ ] Cơ chế cancel/terminate parser CPU-bound đã được kiểm thử?
- [ ] Retry policy không tự thử lại malformed/forbidden DTD vô hạn?
- [ ] XML trong ZIP, SOAP, queue, file upload hoặc tool output có cap đồng bộ?
- [ ] Không có direct internal route né toàn bộ edge protection?

### Framework và implementation

- [ ] Parser/library/JDK/.NET/Python/Expat/libxml2/Node/Go versions đã ghi?
- [ ] Feature flags no-DTD/external-disabled áp dụng thành công, unsupported = fail closed?
- [ ] `FEATURE_SECURE_PROCESSING` không được dùng làm bằng chứng duy nhất?
- [ ] Java DOM/SAX/StAX và downstream JAXB/XSLT sử dụng hardened config?
- [ ] .NET `XmlReaderSettings` có DTD policy, null resolver, positive budgets khi cần?
- [ ] Python dùng API phù hợp untrusted XML, không assume stdlib uniformly safe?
- [ ] lxml/libxml2 không bật `NOENT`/`DTDLOAD`/`HUGE` vô cớ?
- [ ] Node XML package đã được review theo actual version/semantics?
- [ ] Go `encoding/xml` không bị kết hợp custom unsafe entity mapping?
- [ ] SOAP/SAML/XML-signature parsers đã có security regression?
- [ ] File/XML reader không tự tải URL/file ngoài policy?
- [ ] XML parser không trả raw exception/stack cho client?

### Kiểm thử

- [ ] XML bình thường và predefined entities vẫn pass?
- [ ] DTD nội bộ nhỏ bị reject trong no-DTD profile?
- [ ] External DTD bị reject mà không có resolver/network request?
- [ ] Parameter entity nhỏ và unknown entities được test đúng contract?
- [ ] Max−1/max/max+1 cho bytes, depth, nodes, chars?
- [ ] XML malformed và invalid encoding bị reject có giới hạn?
- [ ] Compressed payloads và multipart/archive XML có tests?
- [ ] Parser configuration unsupported tạo failure, không silently ignore?
- [ ] Safe tests không tạo actual exponential blowup cỡ lớn?
- [ ] Concurrency tests có resource sandbox, timeout và cleanup?
- [ ] Regression chạy trên actual framework/parser versions?
- [ ] Client error response đúng status/code/content type?
- [ ] Logs/APM/alert không chứa raw XML với secret canary?
- [ ] Parser vẫn khỏe sau nhiều rejected requests?
- [ ] Downstream XSD/XSLT/XPath/DOM/DB paths được kiểm riêng?

### Observability và vận hành

- [ ] Metric parse duration/CPU/memory/queue/reject reason có cardinality hữu hạn?
- [ ] Không lấy raw XML làm metric label?
- [ ] Collector/logging failure được theo dõi?
- [ ] Có phân biệt WAF attempt với parser reject và confirmed DoS?
- [ ] Có owner cho parser/library security updates?
- [ ] Có SLO/rollback threshold khi đổi parser budgets?
- [ ] Có playbook cô lập XML endpoint/worker khi bị DoS?
- [ ] Incident evidence có version/config/time/resource metrics?
- [ ] Có giới hạn dữ liệu nhạy cảm trong telemetry/forensics?
- [ ] Không trì hoãn containment cấp bách chỉ để tái hiện payload?
- [ ] Có quy trình nâng quota được review, không auto-increase?

## 90. Từ điển thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **XML** | Extensible Markup Language, định dạng dữ liệu phân cấp |
| **DTD** | Document Type Definition, mô tả cấu trúc và khai báo entity |
| **Entity** | Thực thể đại diện ký tự hoặc đoạn nội dung |
| **Entity declaration** | Khai báo giá trị và loại entity |
| **Entity reference** | Cú pháp tham chiếu entity, ví dụ `&name;` |
| **General entity** | Entity được dùng trong nội dung XML |
| **Parameter entity** | Entity dùng trong quá trình xử lý DTD |
| **Internal entity** | Entity có giá trị nội bộ trong DTD |
| **External entity** | Entity tham chiếu tài nguyên ngoài |
| **Predefined entity** | Năm entity XML thông dụng như `&amp;` và `&lt;` |
| **Numeric character reference** | Cách biểu diễn ký tự bằng mã số |
| **XEE** | XML Entity Expansion, mở rộng entity có thể gây DoS |
| **XXE** | XML External Entity, xử lý external entity trái ý định |
| **Billion Laughs** | Tên phổ biến của họ XML entity expansion bomb |
| **Quadratic blowup** | Khuếch đại do entity lớn được tham chiếu nhiều lần |
| **Parser** | Bộ đọc/diễn giải cú pháp XML |
| **Resolver** | Thành phần tìm và mở tài nguyên tham chiếu |
| **DOM** | Document Object Model, cây dữ liệu XML/HTML |
| **SAX** | Event-driven XML parsing |
| **StAX** | Streaming API for XML trong Java |
| **JAXP** | Java API for XML Processing |
| **libxml2** | Thư viện xử lý XML phổ biến |
| **XmlReader** | XML reader API trong .NET |
| **defusedxml** | Gói Python giúp harden một số XML parsers |
| **XInclude** | Cơ chế đưa tài liệu khác vào XML |
| **XSLT** | XML Stylesheet Language Transformations |
| **XPath/XQuery** | Ngôn ngữ truy vấn/đường dẫn XML |
| **XSD** | XML Schema Definition |
| **Expansion count** | Số lần tham chiếu/mở rộng entity theo parser |
| **Expanded characters** | Số ký tự tạo ra sau xử lý entity |
| **Byte cap** | Giới hạn raw/decompressed input bytes |
| **Depth limit** | Giới hạn độ sâu elements hoặc entity nesting |
| **Concurrency budget** | Số parses đồng thời tối đa |
| **Backpressure** | Cơ chế ngăn hàng đợi tăng vô hạn |
| **Fail closed** | Không cho phép xử lý khi không áp được control bắt buộc |
| **Resource exhaustion** | Cạn CPU/RAM/IO hoặc năng lực phục vụ |
| **DoS** | Denial of Service, làm gián đoạn khả năng phục vụ |
| **SSRF** | Server-Side Request Forgery, yêu cầu server gọi URL trái ý định |
| **Taint source/sink** | Nguồn dữ liệu chưa tin cậy và điểm diễn giải nhạy cảm |
| **Synthetic fixture** | Dữ liệu giả để test không gây tác động thật |

## 91. Ghi nhớ

**XML entity limit** là một tập hợp các kiểm soát nhằm ngăn XML parser biến tài liệu đầu vào nhỏ thành lượng text/công việc lớn, gây cạn CPU, RAM hoặc làm gián đoạn dịch vụ. Nó là một phần của phòng chống injection và DoS, nhưng **không thay** bảo vệ các interpreter hoặc nghiệp vụ tiếp theo.

Mười nguyên tắc cần nhớ:

1. **Không cần DTD thì cấm DTD.** Đây thường là lựa chọn đơn giản nhất để loại nhiều đường entity expansion và XXE.
2. **Phân biệt XEE và XXE.** Internal entity amplification vẫn nguy hiểm dù đã chặn network/external entities.
3. **Đặt nhiều hạn mức.** Raw/inflated bytes, entity count/total size, document chars, nodes, depth, CPU/time và concurrency bổ sung nhau.
4. **Hiểu semantics của từng parser.** Flags, mặc định, đơn vị và giá trị “0” thay đổi theo implementation/version.
5. **Chặn sớm.** Đừng parse/expand hết rồi mới kiểm kích thước.
6. **Không trông chờ streaming hay timeout đơn lẻ.** SAX/Go/token readers vẫn có thể buffer, backend parser có thể tiếp tục sau client timeout.
7. **Phòng vệ mọi parse boundary.** Gateway, app, worker, SOAP, XSD/XSLT, archive/XML-to-JSON pipelines đều cần review.
8. **Test an toàn và có oracle rõ.** DTD nhỏ, boundary fixtures, positive/negative tests và sandbox đủ cho nhiều security invariants.
9. **Vận hành bằng metrics và budgets.** Theo dõi parser CPU/memory/queue/rejection, không log raw payload hay tự nới limit vô hạn.
10. **Giữ ranh giới dữ liệu sau parse.** XML text có thể đi tiếp tới SQL/NoSQL, command, LDAP/XPath, template, HTML/DOM, URL hay LLM tool; các sink vẫn cần safe APIs/encoding/AuthZ.

**Bất biến quan trọng nhất:** **Một tài liệu XML từ nguồn chưa tin cậy không được tự quyết định mức tài nguyên mà parser sẽ tiêu thụ hoặc tài nguyên bên ngoài mà parser sẽ truy cập. Nếu nghiệp vụ không cần DTD, từ chối nó; nếu có, áp giới hạn dương đã được kiểm chứng cho entity expansion và cô lập mọi external resource access. Mỗi tầng xử lý còn phải có ngân sách CPU, bộ nhớ, thời gian, độ sâu và concurrency phù hợp để tránh DoS ngay cả với XML hợp lệ.**











