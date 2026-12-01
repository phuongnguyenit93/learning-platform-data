# Anti-pattern: Bật external entity khi xử lý XML — vì sao nguy hiểm và cách loại bỏ

> **Chương:** Anti-pattern  
> **Bài học:** Bật external entity  
> **Mô-đun:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Phạm vi:** Nhận diện lỗi cấu hình cho phép XML parser tải và mở rộng thực thể bên ngoài (XML External Entity, XXE); hiểu ranh giới dữ liệu–tài nguyên, cơ chế đọc tệp/SSRF/rò dữ liệu/DoS, và thiết kế thay thế an toàn trong ứng dụng web, API, SOAP, import XML, SAML, schema validation, XSLT và workflow có tool.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **external entity** là gì, khi nào XML parser có thể tự truy cập một URI ngoài nội dung XML.
2. Phân biệt **internal DTD/entity**, **external general/parameter entity**, **external DTD subset**, **XInclude**, **XML Schema import/include** và **XSLT document/import**.
3. Nhận diện anti-pattern **bật external entity để tiện tương thích** khi XML đến từ nguồn không tin cậy.
4. Mô tả chuỗi **attacker-controlled XML → parser resolver → file/network resource → output/side effect**, và các điều kiện cần để rủi ro trở thành sự cố.
5. Phân biệt tác động **file disclosure**, **SSRF**, **blind interaction**, **resource exhaustion** và **entity expansion DoS**, không đánh đồng phát hiện attempt với exploit thành công.
6. Chọn chính sách mặc định **forbid DTD và external resolution**, cùng lựa chọn thay thế khi nghiệp vụ buộc phải dùng XML DTD/schema từ nguồn đã duyệt.
7. Nhận diện những tùy chọn dễ cấu hình nhầm trong Java/JAXP, .NET, Python, lxml/libxml2, PHP, Node.js và Go.
8. Dùng giới hạn bytes, entity expansion, depth, time, network egress và quyền tối thiểu như những lớp bảo vệ bổ sung.
9. Thiết kế kiểm thử **an toàn, không truy cập tệp/URL nhạy cảm**, nhằm chứng minh parser không gọi resolver với tài liệu chưa tin cậy.
10. Chuẩn bị checklist code review, kiểm thử hồi quy, quan sát vận hành và ứng phó sự cố XXE.

## 1. Anti-pattern “Bật external entity” là gì?

**Anti-pattern** ở đây là việc cho phép parser XML **đọc nội dung từ một tài nguyên do XML document chỉ định**, trong khi tài liệu XML đến từ nguồn mà ứng dụng không được tin tưởng để quyết định truy cập tệp hoặc mạng.

Ví dụ, tài liệu người dùng gửi chứa khai báo thực thể tham chiếu tới URI. Nếu parser được cấu hình **resolve external entities**, nó có thể cố mở URI đó bằng quyền của process/service, không phải quyền của người gửi.

Bất biến bị vi phạm:

> **Người dùng được phép cung cấp dữ liệu XML không đồng nghĩa được phép chỉ định máy chủ đọc tệp, gọi network endpoint hay tải tài nguyên bất kỳ.**

Một parser có thể làm đúng cú pháp XML nhưng **sai chính sách ứng dụng**: dữ liệu về sản phẩm, hóa đơn hoặc webhook đã vô tình trở thành chỉ dẫn truy cập tài nguyên.

## 2. External entity là gì?

Trong XML, một entity declaration có thể định nghĩa replacement text nội bộ hoặc tham chiếu nội dung ngoài qua **system identifier** hoặc public identifier.

Ví dụ **nội bộ**, an toàn về mặt tài nguyên ngoài khi dùng trong phạm vi nhỏ, dù vẫn phải kiểm expansion:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY team "Nhóm vận hành">
]>
<message>Xin chào &team;.</message>
```

Ví dụ **tham chiếu ngoài tới URI vô hại dùng cho minh họa**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE message [
  <!ENTITY remote SYSTEM "https://example.invalid/example.txt">
]>
<message>&remote;</message>
```

Đoạn thứ hai chỉ cho thấy **vị trí quyết định tài nguyên** (`SYSTEM "...URI..."`). Không dùng ví dụ này trên hệ thống thật để kiểm network và không suy URL `example.invalid` là cơ chế bảo vệ. Một parser an toàn cho untrusted XML cần **từ chối DTD hoặc external entity trước khi gọi resolver**.

**Nhắc lại:** Khai báo entity trong XML có thể là cú pháp hợp lệ; trở thành lỗ hổng khi ứng dụng **cho nguồn chưa tin cậy kích hoạt truy cập tài nguyên ngoài**.

## 3. DTD là cánh cửa thường gặp

**Document Type Definition (DTD)** có thể xuất hiện:

- Trong `<!DOCTYPE ... [ ... ]>` dưới dạng *internal subset*.
- Qua external DTD ở `<!DOCTYPE ... SYSTEM "...">`.
- Trong tài liệu hoặc template được một thư viện khác tải thay ứng dụng.
- Qua cấu hình validation hoặc parser tự tải declarations ngoài.

DTD có thể định nghĩa general/parameter entities và các cấu trúc phục vụ XML validation. **Nhiều API XML nghiệp vụ không hề cần DTD**: một webhook, yêu cầu SOAP đã chuẩn hóa hoặc file metadata có thể được kiểm bằng schema và cấu hình không cho DOCTYPE.

Điểm bắt đầu an toàn:

```text
XML payload chưa tin cậy
  → reject DOCTYPE / DTD khi không cần
  → không resolve external general/parameter entities
  → không tải external DTD/schema theo URI từ payload
  → parse XML đã giới hạn kích thước và độ phức tạp
```

Chỉ bật từng khả năng khi có **yêu cầu nghiệp vụ cụ thể**, nguồn được kiểm, giới hạn và bằng chứng kiểm thử.

## 4. General, parameter và external DTD: các đường khác nhau

| Khái niệm | Được dùng ở đâu? | Sai lầm cấu hình |
| --- | --- | --- |
| General entity | Nội dung/attribute context phù hợp XML | Cho external reference được resolve từ body |
| Parameter entity | DTD | Chặn general entity nhưng vẫn cho parameter entity truy cập ngoài |
| External DTD subset | Khai báo DOCTYPE | Cho parser tải tài nguyên ngoài để đọc/validate DTD |
| Public identifier/catalog | DTD resolver | Dùng một resolver cho phép arbitrary fallback URLs |
| Internal entity | Internal DTD declaration | Nghĩ “không có network là an toàn”, bỏ qua entity expansion DoS |
| Predefined entity | `&amp;`, `&lt;`, `&gt;`, `&quot;`, `&apos;` | Chặn toàn bộ `&...;` khiến XML hợp lệ hỏng |

**Các nhóm trên không đồng nghĩa nhau.** Tắt external general entities mà vẫn bật external parameter entities hoặc load external DTD có thể để sót đường truy cập khác. Ngược lại, chặn network không ngăn entity expansion nằm hoàn toàn trong DTD nội bộ.

## 5. Trust boundary của external entity

```mermaid
flowchart TD
  A[Untrusted XML: upload / API / webhook / queue] --> B[XML parser]
  B --> C{DTD/entity policy?}
  C -->|Reject DTD, no resolver| D[Parse bounded data only]
  C -->|Permissive| E[External entity / DTD URI]
  E --> F[Resolver uses service credentials]
  F --> G[Local filesystem]
  F --> H[Network / internal services]
  G --> I[Response / log / result / transform]
  H --> I
  J[AuthN/AuthZ + resource policies] --> D
  K[Resource budgets + outbound restrictions] --> D
```

**Source** là XML do caller/đối tác/uploaded file kiểm soát. **Sink** là resolver, filesystem/network API hoặc downstream renderer dùng kết quả mà parser lấy về.

Điểm nguy hiểm nhất không phải chuỗi `SYSTEM`; là **ứng dụng đưa một định danh tài nguyên của bên ngoài vào API truy cập tài nguyên có quyền**.

## 6. Tại sao đây là lỗi thiết kế hơn là lỗi định dạng?

XML document **không thể tự cấp quyền** cho server. Caller có thể chỉ được phép cung cấp *nội dung hóa đơn*. Nếu parser chọn tải tài nguyên ngoài, XML đã được cấp quyền quyết định:

- Tài nguyên nào sẽ được mở.
- Bằng identity/process nào.
- Có dùng network hoặc filesystem hay không.
- Nội dung từ nguồn ngoài có được ghép vào document không.
- Thời gian/memory chờ resolver.
- Có truyền nội dung đó sang response hoặc log không.

Một file hợp lệ về cú pháp vẫn có thể sai về **quyền truy cập và mức tiêu thụ tài nguyên**. Đây là cùng bản chất **data-to-command promotion** của SQL/OS/template injection: đầu vào dữ liệu ảnh hưởng đến một cơ chế thực thi có quyền.

## 7. File disclosure: parser không phải file server

Nếu resolver được phép đọc local filesystem, một external entity có thể yêu cầu parser mở một URI dạng file. **Đọc thành công phụ thuộc parser, cấu hình, quyền process, loại entity và đường đi của kết quả**.

Rủi ro gồm:

- File cấu hình nội bộ không nên chia sẻ.
- Secrets được mount trong container.
- Log hoặc báo cáo của tenant khác.
- Local metadata hay template files.
- Tệp được API cho phép đọc nhưng không theo quyền người gửi.

Một bản ghi “XML hợp lệ” không xác nhận có file disclosure. Để kết luận, cần **bằng chứng tài nguyên đã được truy cập và nội dung được tiết lộ qua response, log, file hoặc công cụ**.

**Phòng vệ chính:** Chặn DTD/external entity resolution; thêm OS/process least privilege và không để secrets không cần thiết trong phạm vi parser.

## 8. SSRF: XML parser có thể trở thành HTTP client ngoài ý định

Nếu resolver tải URL từ tài liệu, ứng dụng có thể phát sinh **Server-Side Request Forgery (SSRF)** — request mạng do dữ liệu chưa tin cậy dẫn dắt.

Tác động khả dĩ:

- Kết nối tới endpoint nội bộ ngoài dự kiến.
- Đi qua mạng private mà người gửi không trực tiếp truy cập.
- Gây request tới API có side effects nếu backend/service bị cấu hình yếu.
- Trigger latency/timeout khi URL chậm.
- Lộ thông tin trong logs hoặc error messages.
- Tạo dấu vết DNS/proxy mà người dùng không được phép điều khiển.

Độ nghiêm trọng phụ thuộc resolver thực, DNS/redirect behavior, egress policy, network segment và quyền target endpoint.

**Không phải mọi external entity đều đi qua HTTP; “tắt HTTP client” không phải thay thế cho cấm external resolution**.

## 9. Blind XXE: không thấy response vẫn có thể có hành vi ngoài

Một số ứng dụng không phản chiếu nội dung entity vào response. Không có nội dung trong HTTP 200/400 **không chứng minh parser chưa gọi resource**.

Có thể quan sát qua:

- Resolver callback count.
- Filesystem access telemetry nếu đã có.
- DNS/proxy/egress logs.
- Error code/timeout của parser.
- Process-level network events.
- Resource access audit theo service account.

Tuy nhiên một **DNS lookup** không chứng minh đã tải/đọc HTTP body. Một **outbound connect** cũng không tự chứng minh dữ liệu đã bị exfiltrate. Phân biệt attempted access, resolution, connection, read và content disclosure.

Trong kiểm thử, dùng **fake resolver in-memory** hoặc network-denied sandbox để xác minh tính chất *không gọi resolver*, không chủ động truy cập endpoint nhạy cảm.

## 10. XXE và XML Entity Expansion DoS khác nhau

| Rủi ro | Cơ chế | Bảo vệ cốt lõi |
| --- | --- | --- |
| XXE | Entity/DTD chỉ định tài nguyên file/network | No DTD/external resolver; egress/FS isolation |
| Internal entity expansion (XEE) | Entity nội bộ tạo replacement text lớn | No DTD; positive expansion limits |
| Quadratic entity amplification | Entity text lớn được tham chiếu nhiều lần | Total expansion size + reference count |
| Document size/depth DoS | Rất nhiều elements/attrs/text, không cần DTD | Raw/inflated bytes, depth/nodes/time budgets |
| XSLT/XInclude access | Các cơ chế XML khác tải tài nguyên | Separate resolver/import policies |
| XML parser to SQL/HTML | Text sau parse tới interpreter khác | Parameterization, encoding, AuthZ |

**Tắt external entities chỉ giải quyết một nhóm đường truy cập tài nguyên**. Vẫn phải xử lý entity count/size, document depth, concurrency và tất cả downstream sinks.

## 11. XInclude không phải external entity

**XInclude** có thể yêu cầu đưa một tài liệu khác vào XML tree. Nó không phải cơ chế DTD entity declaration, nên có trường hợp parser đã tắt external entities nhưng **code phía sau vẫn chủ động xử lý XInclude**.

Những câu hỏi cần review:

- Ứng dụng có gọi XInclude processing không?
- `href` có thể do người gửi kiểm soát không?
- Resolver nào được sử dụng để tải URI?
- URL/file schemes, redirects, local file access có bị giới hạn?
- Depth/includes/total output bytes có quotas?
- Nếu XML tree lấy từ tài liệu chưa tin cậy, output có thể chứa nội dung không được phép?

**Không xem “XXE disabled” là bằng chứng XInclude disabled**. Cần test riêng nếu workflow xử lý XInclude.

## 12. XSLT và XSD cũng có đường truy cập external resources

Một XML pipeline có thể có nhiều interpreter:

```text
Untrusted XML
  → XML parser
  → XSD validator / schema importer
  → XSLT transformation
  → XPath query
  → serializer/output
```

Ngay cả khi parser đầu tiên từ chối external entities:

- Schema imports/includes có thể truy cập remote resources.
- XSLT imports/includes hoặc các chức năng đọc tài liệu ngoài có thể được hỗ trợ.
- XPath expression được ghép từ input có thể là XPath injection độc lập.
- XSLT source do người gửi kiểm soát có thể mở rộng quyền của transform engine.
- XML signature validation có thể liên quan external references và transforms.

**Mỗi transformer/validator/resolver cần policy riêng**, không chỉ dựa vào một flag của parser đầu vào.

## 13. “XML hợp lệ” không phải “XML an toàn”

Các phát biểu sau đều không đủ:

- “XML đã qua syntax validation.”
- “Client cung cấp `Content-Type: application/xml`.”
- “File có chữ ký/hashes.”
- “Đã kiểm XSD sau parsing.”
- “Đến từ queue nội bộ.”
- “Đã được lưu trong database.”
- “WAF không báo lỗi.”

Lý do: **quyền truy cập tài nguyên được kích hoạt trong quá trình parsing**, có thể xảy ra trước validation hoặc ở một lớp downstream khác. Hash chỉ kiểm byte integrity của tài liệu, không chứng minh nội dung đáng tin để làm chỉ thị truy cập file/network.

**Đánh giá trust dựa vào actor, nguồn, quyền và API được thực thi**, không từ hình thức XML.

## 14. Stored/second-order XXE: XML đã lưu vẫn chưa tin cậy

Một ứng dụng có thể chấp nhận XML qua upload và lưu như attachment. Nhiều giờ sau:

```text
Uploaded XML (untrusted)
  → stored in object storage
  → admin/reporting worker reads it
  → legacy XML parser resolves DTD
  → privileged file/network access
```

Nếu tuyến upload chỉ lưu bytes, không parse, việc kiểm DTD ở gateway có thể không diễn ra. Worker có quyền rộng hơn route đầu vào và tạo tác động gián tiếp.

Phòng vệ:

1. Chặn/hạn mức XML ở **mọi parse boundary**.
2. Gắn source provenance, tenant và file ID.
3. Không dùng parser permissive trong admin/background worker.
4. Phân quyền file/process/egress theo worker.
5. Test cả lúc lưu và lúc xử lý lại.
6. Có retention/quarantine/sanitized-viewer policy khi điều tra.

**Stored data không tự trở thành trusted data khi được đọc từ kho nội bộ**.

## 15. “Bật tạm để sửa tương thích” là anti-pattern vận hành

Một thay đổi thường gặp:

```text
Khách hàng có XML có DTD
  → parser từ chối
  → developer bật load external DTD / resolve entities
  → happy-path integration pass
  → security test và risk review không chạy
```

Đây là anti-pattern vì **một lỗi tương thích ở dữ liệu hiếm** bị “sửa” bằng **thay đổi quyền truy cập của mọi tài liệu không tin cậy**.

Cách xử lý tốt hơn:

- Xác định DTD có thực sự cần theo business contract.
- Phân biệt predefined entities với custom/external DTD.
- Nếu schema có sẵn, đóng gói local trusted copy.
- Dùng allowlisted catalog/resolver không fallback tùy ý.
- Chỉ bật ngoại lệ cho flow/caller/profile đã được phê duyệt.
- Chặn arbitrary external entity URI và đặt resource budgets.
- Có owner, thời hạn và tests hồi quy cho ngoại lệ.

## 16. Nguyên tắc phòng vệ mặc định

**Đối với XML không tin cậy không cần DTD**, một profile nên:

1. **Forbid DOCTYPE/DTD** trước khi xử lý entity.
2. **Disable external general entities**.
3. **Disable external parameter entities**.
4. **Disable external DTD loading**.
5. **Deny-by-default resolver** và bỏ mọi arbitrary network/file URI.
6. **Không bật entity substitution mode** không cần thiết.
7. Giới hạn raw/decompressed bytes và XML tree complexity.
8. Giới hạn time, memory và concurrency.
9. Không tự fallback sang XML parser “dễ tính” khi reject.
10. Test positive/negative fixtures trên đúng runtime version.

Nếu không áp được cấu hình bắt buộc vì parser không hỗ trợ, **fail closed**: không tiếp tục parse bằng default permissive.

## 17. Safe design: application không cần resolver

```mermaid
flowchart TD
  A[Untrusted XML bytes] --> B[HTTP/file size cap]
  B --> C[XML parser no-DTD profile]
  C --> D{DOCTYPE present?}
  D -->|Yes| E[Reject: DTD_NOT_ALLOWED]
  D -->|No| F[Parse with external resolution disabled]
  F --> G[Schema/semantic validation]
  G --> H[AuthZ and safe downstream APIs]
  I[CPU/memory/depth/time quotas] --> C
  J[Network egress default deny] --> F
```

Thiết kế này làm giảm các đường resolver độc hại, đồng thời còn phải kiểm output/context và permission ở những interpreter downstream như SQL, LDAP, template hoặc browser DOM.

## 18. Cấm DTD khác với cấm năm predefined entities

Một hiểu lầm thường dẫn đến bật external entity vô ích: “Nếu không bật DTD, parser sẽ không đọc được `&amp;`”.

Ví dụ XML hợp lệ không cần custom DTD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>
  <name>A &amp; B</name>
  <operator>&lt;=</operator>
  <quote>&quot;xin chào&quot;</quote>
</message>
```

Năm predefined entities là một phần cơ bản của XML. Numeric character references như `&#65;` và `&#x41;` cũng có ngữ nghĩa XML riêng. Một parser có cấu hình **DTD prohibited** vẫn phải hỗ trợ loại reference hợp lệ cho XML thông thường theo contract của nó.

**Đừng nới quyền external resource access chỉ vì thử nghiệm dùng sai ký tự XML**. Phân biệt lỗi escape dữ liệu, lỗi khai báo custom entity và nhu cầu thực sự với external DTD.

## 19. Tại sao `no_network` không phải câu trả lời duy nhất?

Một tùy chọn mang tên `no_network` hoặc `LIBXML_NONET` thường tập trung hạn chế **network loading** do thư viện hỗ trợ. Nó không tự khẳng định:

- Local file URI không được mở.
- Memory/custom resolver không được gọi.
- Internal entities bị cấm.
- External general và parameter entities đều bị vô hiệu.
- XInclude/XSLT/XSD imports không tải tài nguyên qua API khác.
- Plugin/native extension không có callback riêng.
- Redirect/DNS behavior được bảo vệ ở mọi lớp.

**Giới hạn network egress và parser policy là hai lớp độc lập.** Ở bài này, “an toàn” phải xuất phát từ việc **không để tài liệu chỉ định external resource**, không chỉ dựa vào một transport block.

## 20. Cấu hình fail closed: không bỏ qua lỗi unsupported feature

Một snippet nguy hiểm mang tính mẫu:

```text
Try disable external entities
  → parser throws unsupported-feature error
  → application logs warning
  → application continues parsing as before
```

Kết quả: developer tin rằng đã cấm XXE, nhưng production parser không áp setting. Cần:

1. Khởi tạo parser/security profile một lần với cấu hình explicit.
2. Bất kỳ **mandatory** security feature nào không được hỗ trợ thì stop XML functionality/startup.
3. Ghi parser provider/version vào build/diagnostic metadata.
4. Kiểm bằng test gửi **DTD nhỏ và giả resolver**, không chỉ đọc config.
5. Không âm thầm thay parser implementation khi có lỗi.
6. Nếu service phải tiếp tục hoạt động, trả lỗi “XML feature unavailable” có kiểm soát thay vì dùng unsafe fallback.
7. Không echo raw exception/provider details ra response công khai.

**Security setting được gọi không đồng nghĩa security setting đã có hiệu lực.**

## 21. Java JAXP DOM: ví dụ cấm external entity và DTD

Một cách triển khai khi nghiệp vụ không cần DTD:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class XmlReaderPolicy {
    private static final int MAX_XML_BYTES = 64 * 1024;

    public static Document parse(byte[] raw) throws Exception {
        if (raw == null || raw.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("XML_TOO_LARGE");
        }

        DocumentBuilderFactory f =
            DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        f.setXIncludeAware(false);

        // Feature names must be supported by the selected JAXP provider.
        f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        f.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        f.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        f.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = f.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("EXTERNAL_RESOURCE_DENIED");
        });

        return builder.parse(new ByteArrayInputStream(raw));
    }
}
```

Điểm chính:

- **`disallow-doctype-decl`** là biện pháp quan trọng nếu ứng dụng không cần DTD.
- Tắt cả external **general** và **parameter** entities, đồng thời không load external DTD.
- `ACCESS_EXTERNAL_DTD/SCHEMA` là giới hạn thêm của JAXP.
- Resolver từ chối thay vì mở URL/file do payload chọn.
- `FEATURE_SECURE_PROCESSING` có thể thiết lập resource restrictions tùy JDK/provider nhưng **không thay** việc cấm DTD.
- Raw byte cap giảm memory pressure nhưng không thay parser policy.

**Cần kiểm JDK, JAXP provider và phiên bản cụ thể.** Một số features có thể ném lỗi khi không hỗ trợ; đừng bắt lỗi đó rồi parse bằng cấu hình mặc định.

## 22. Java DOM: đừng dùng `setExpandEntityReferences(false)` như giải pháp duy nhất

Một anti-pattern phổ biến là chỉ thêm:

```java
factory.setExpandEntityReferences(false);
```

API này chủ yếu ảnh hưởng **cách DOM đại diện entity references**, không phải một cam kết độc lập rằng:

- DTD không được đọc.
- External DTD không được tải.
- External parameter entities bị chặn.
- Entity resolver không được gọi.
- Internal entity DoS bị ngăn.
- XInclude và XSLT đều đã bị disable.

Điểm đúng là **ngăn ở đầu vào**: cấm DOCTYPE/DTD, khóa resolver, khóa external access. Có thể giữ `setExpandEntityReferences(false)` như defense-in-depth/representation option nếu tương thích, nhưng không lấy nó làm luận cứ bảo mật duy nhất.

## 23. Java SAX: streaming không thay resolver policy

Trong Java SAX:

- `SAXParserFactory`/`XMLReader` có các feature flags cho external general/parameter entities.
- DTD loading có thể được điều khiển riêng.
- `EntityResolver` có thể cung cấp nội dung cho external identifiers.
- Handler của SAX chỉ nhận events; điều đó **không chứng minh không có DTD processing** trước event.
- Một handler có thể tự tích lũy rất nhiều text trong memory.

Cấu hình tham khảo (chỉ phần policy):

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;

SAXParserFactory sax = SAXParserFactory.newInstance();
sax.setNamespaceAware(true);
sax.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
sax.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
sax.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
sax.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
```

Sau khi tạo SAX parser/XMLReader, áp external DTD loading policy/resolver deny theo provider; **test runtime**. Không coi đây là mã đầy đủ cho một SAX service.

## 24. Java StAX: tách support DTD và external entities

Với StAX, một XML input factory có thể được cấu hình:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
);
factory.setProperty(
    XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES, false
);
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("EXTERNAL_RESOURCE_DENIED");
});
```

**Đừng chỉ đặt `IS_REPLACING_ENTITY_REFERENCES=false` rồi cho rằng external references đã bị cấm.** Cần cả `SUPPORT_DTD=false`, external entities off và resolver deny theo phiên bản.

Một provider có thể không hỗ trợ property hoặc đổi semantics; **fail closed**. Các thư viện JAXB/SOAP có thể tự tạo XML reader khác, vì vậy phải kiểm **reader thật** được dùng trong production.

## 25. Java JAXP: khi phải chấp nhận DTD trong hệ thống legacy

Một số tài liệu XML được ký/định dạng theo legacy profile cần DTD. Tình huống ngoại lệ nên có:

1. Business owner xác nhận nhu cầu và data contract.
2. Chỉ internal DTD hoặc một **trusted fixed catalog**.
3. External general/parameter entities bị chặn theo source policy.
4. Resolver không fallback sang arbitrary URI.
5. JAXP `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` bị giới hạn.
6. Positive entity expansion budgets theo JDK/parser thực.
7. Document bytes/depth/nodes/time và concurrency bounds.
8. Test nhỏ chứng minh accepted profile và rejected external identifier.
9. Mọi đường XSLT/XSD có external access policies riêng.
10. Rollback/expiry/migration plan để loại ngoại lệ.

Một số họ JAXP security limits có tên như `jdk.xml.entityExpansionLimit`, `jdk.xml.totalEntitySizeLimit` và `jdk.xml.maxGeneralEntitySizeLimit`. **Không có một giá trị hoặc cách cấu hình chung cho mọi JDK/provider**; kiểm tài liệu tương ứng phiên bản, units và defaults. Tránh giá trị “unlimited”.

## 26. .NET XmlReader: profile không cho DTD

Ví dụ một parser an toàn cho XML input nhỏ:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SafeXml
{
    private const int MaxInputBytes = 64 * 1024;

    public static int CountElements(byte[] raw)
    {
        if (raw == null || raw.Length > MaxInputBytes)
            throw new InvalidDataException("XML_TOO_LARGE");

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1_000_000,
            MaxCharactersFromEntities = 10_000
        };

        using var input = new MemoryStream(raw, writable: false);
        using var reader = XmlReader.Create(input, settings);

        int elements = 0;
        while (reader.Read())
        {
            if (reader.NodeType == XmlNodeType.Element)
            {
                if (reader.Depth > 64 || ++elements > 10_000)
                    throw new XmlException("XML_COMPLEXITY_LIMIT");
            }
        }
        return elements;
    }
}
```

- **`DtdProcessing.Prohibit`** từ chối DTD theo policy của reader.
- **`XmlResolver=null`** không cho reader tự lấy external resources.
- **`MaxCharactersInDocument`** hỗ trợ document char budget.
- **`MaxCharactersFromEntities`** hữu ích khi cần parse entities với một cấu hình khác.
- Depth/nodes giới hạn riêng; raw body bytes kiểm trước.
- Không trực tiếp trả raw `XmlException.Message` cho người gọi public.

**`0` không nhất thiết có nghĩa “không cho expansion”**; với các giới hạn của `XmlReaderSettings`, 0 có thể mang nghĩa không giới hạn. Cần positive quota đã test nếu cho phép DTD, không đặt 0 dựa vào trực giác.

## 27. .NET wrappers: cần truyền reader đã hardened

Một ứng dụng có thể dùng:

- `XmlDocument.Load(...)`.
- `XDocument.Load(...)`.
- `XmlSerializer.Deserialize(...)`.
- `XPathDocument`.
- `XslCompiledTransform`.
- SOAP/WCF hoặc XML framework wrappers.

Nếu mỗi wrapper tự tạo parser mặc định, **policy của `XmlReader` ở helper khác không tự lan sang**. Khi API cho phép, chuyển **`XmlReader` đã cấu hình** vào consumer; kiểm riêng external resolver của schema/transform.

Ghi rõ:

- XML runtime/.NET version.
- `DtdProcessing` thực tế ở từng callsite.
- Trusted schema/catalog và resolver.
- Quyền file/network của process.
- Raw/decompressed input và output limits.
- Kết quả test DTD nhỏ trên đường thực.

**Một phương thức import cũ dùng parser khác có thể phá ranh giới dù endpoint mới đã an toàn.**

## 28. Python: `defusedxml` thay cho xử lý tùy tiện external entities

Ví dụ cho đầu vào không cần DTD:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import (
    DTDForbidden,
    EntitiesForbidden,
    ExternalReferenceForbidden,
)
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 64 * 1024

def parse_xml_untrusted(raw: bytes):
    if not isinstance(raw, bytes):
        raise ValueError("INVALID_TYPE")
    if len(raw) > MAX_XML_BYTES:
        raise ValueError("XML_TOO_LARGE")

    try:
        return SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (
        DTDForbidden,
        EntitiesForbidden,
        ExternalReferenceForbidden,
        ParseError,
    ) as exc:
        raise ValueError("INVALID_XML") from exc
```

Điểm cần nhớ:

- Cấm DTD/custom entities và external references ngay ở parser wrapper.
- Raw cap không thay semantic/parser caps.
- Không đưa raw exception/XML vào public response.
- Vẫn cần budget độ sâu, node count, processing time, worker concurrency.
- Cần kiểm đúng module/API/version của `defusedxml` và XML parser underlying.

**Đừng suy mọi module XML trong Python có cùng mức bảo vệ**, đặc biệt khi dùng SAX/DOM, lxml, custom loaders hoặc wrappers trong thư viện của bên thứ ba.

## 29. Python lxml: ba option dễ gây cảm giác an toàn giả

Một profile thường được xem xét:

```python
from io import BytesIO
from lxml import etree

def parse_lxml_restricted(raw: bytes):
    if len(raw) > 64 * 1024:
        raise ValueError("XML_TOO_LARGE")

    parser = etree.XMLParser(
        load_dtd=False,
        resolve_entities=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    tree = etree.parse(BytesIO(raw), parser)
    if tree.docinfo.doctype:
        raise ValueError("DTD_NOT_ALLOWED")
    return tree
```

**Cảnh báo quan trọng:** `tree.docinfo.doctype` được kiểm **sau khi parser đã bắt đầu đọc tài liệu**. Đây không phải bằng chứng “DTD bị chặn trước processing”; các flags trên cũng không đồng nghĩa parser-level *no-DTD* tuyệt đối. Vì vậy đoạn code này **chỉ minh họa giới hạn của việc phòng vệ bằng options cộng hậu kiểm**, không nên dùng làm lời giải hoàn chỉnh cho untrusted XML yêu cầu cấm mọi DTD trước parse.

Để có strict no-DTD policy, chọn API/implementation có khả năng reject DOCTYPE trong parsing và test chứng minh. Cần biết lxml/libxml2 version, resolver hooks và downstream XPath/XSLT/XInclude paths. `no_network` không tự cấm local file access ở mọi resolver.

## 30. libxml2: anti-pattern bật `NOENT`, `DTDLOAD` hoặc `HUGE`

Trong libxml2 và wrappers, các options cần đặc biệt chú ý:

| Option | Ý nghĩa chính | Rủi ro khi dùng với XML chưa tin cậy |
| --- | --- | --- |
| `XML_PARSE_NOENT` | Thay entity references | Có thể kích hoạt expansion/external resolution tùy path |
| `XML_PARSE_DTDLOAD` | Yêu cầu load external DTD | Tăng truy cập tài nguyên ngoài |
| `XML_PARSE_DTDVALID` | DTD validation | Có thể kéo theo DTD loading |
| `XML_PARSE_NONET` | Hạn chế network accesses hỗ trợ | Không chặn internal XEE hoặc bảo đảm chặn local file |
| `XML_PARSE_HUGE` | Nới parser limits | Tăng nguy cơ memory/CPU amplification |

**Không tự thêm `NOENT` để “XML đọc đúng dấu &”, không thêm `DTDLOAD` chỉ để hợp thức hóa file legacy**.

Phiên bản libxml2 và callback/custom resolvers có thể thay behavior; cần test tại runtime thật. Nếu parser có API cấm DTD rõ ràng, ưu tiên nó cho untrusted input.

## 31. PHP DOMDocument và XMLReader: tránh lời khuyên lỗi thời

PHP có nhiều XML APIs xây trên libxml với defaults và options tùy version.

Khi review, tìm:

- `DOMDocument::loadXML` / `DOMDocument::load`.
- `DOMDocument::resolveExternals`.
- `DOMDocument::substituteEntities`.
- `XMLReader` properties cho DTD loading/entity substitution/validation.
- `LIBXML_NOENT`, `LIBXML_DTDLOAD`, `LIBXML_NONET`, `LIBXML_PARSEHUGE`.
- XSLTProcessor/XInclude and schema validation.
- Custom wrappers gọi XML parser lần nữa.

**Không xem `libxml_disable_entity_loader` là “magic switch”**: API này đã bị deprecate ở PHP 8+ và ngữ nghĩa/nhu cầu dùng khác nhau giữa các phiên bản. Đối với môi trường mới, chọn cấu hình parser-specific, chặn DTD khi không cần, cấm external access và kiểm các paths sau parse.

Nếu thư viện không cung cấp cách **forbid DTD trước khi xử lý**, cân nhắc thay library/profile thay vì dựa một regex string check.

## 32. Node.js: XML package nào mới là vấn đề?

Node không có một thiết lập bảo mật XML chung cho mọi packages. Một dự án có thể dùng SAX-style reader, DOM adapter, XML-to-JSON converter, SOAP client hoặc native libxml binding.

Bước kiểm:

1. Package name/version và dependency tree.
2. DTD support và external entity support thực tế.
3. API nào dùng resolver hoặc load external resource.
4. Các options như `processEntities`/`resolveEntities` **có nghĩa gì ở package đó**.
5. Có reject DOCTYPE ngay trong parser không?
6. Có code fallback sang parser thứ hai không?
7. SOAP/XML-to-JSON có materialize object lớn không?
8. Các routes nhận XML và body limits?
9. Parser error/logging có lộ raw source không?
10. Known negative fixtures có chạy trên đúng version không?

**Không sao chép flags của một Node XML package sang package khác**. Nếu không có bảo đảm DTD reject hoặc external resolution deny, chọn parser khác.

## 33. Node/Express: bảo vệ body trước khi gọi XML parser

Ví dụ endpoint dùng **secureXmlParser** như một dependency bắt buộc (implementation phải được kiểm riêng):

```javascript
import express from "express";

export function buildApp(secureXmlParser) {
  const app = express();

  app.post(
    "/api/xml",
    express.raw({
      type: "application/xml",
      limit: "64kb",
      inflate: false
    }),
    (req, res, next) => {
      if (!Buffer.isBuffer(req.body)) {
        return res.status(415).json({
          code: "UNSUPPORTED_MEDIA_TYPE"
        });
      }

      try {
        const parsed = secureXmlParser(req.body);
        return res.json({ recordId: parsed.id });
      } catch (err) {
        const inputCodes = new Set([
          "DTD_NOT_ALLOWED", "INVALID_XML",
          "EXTERNAL_ENTITY_DENIED", "XML_COMPLEXITY_LIMIT"
        ]);
        if (!inputCodes.has(err?.code)) return next(err);

        const tooComplex = err.code === "XML_COMPLEXITY_LIMIT";
        return res.status(tooComplex ? 413 : 400).json({
          code: tooComplex ? "XML_TOO_COMPLEX" : "INVALID_XML"
        });
      }
    }
  );

  app.use((err, _req, res, _next) => {
    const tooLarge = err?.type === "entity.too.large";
    const notEncoded = err?.type === "encoding.unsupported";
    const status = tooLarge ? 413 : notEncoded ? 415 : 500;
    const code = tooLarge ? "BODY_TOO_LARGE"
      : notEncoded ? "UNSUPPORTED_ENCODING"
      : "INTERNAL_ERROR";
    res.status(status).json({ code });
  });

  return app;
}
```

**Không có parser implementation ở đây vì không thể gọi một package bất kỳ là an toàn bằng tên.** Dependency `secureXmlParser` phải chứng minh no-DTD, external resolver deny, document complexity limits, schema validation và không fallback.

`inflate:false` từ chối compressed request theo raw-body parser policy; reverse proxy có thể đã giải nén, nên phải đặt caps cả trước/sau decompression.

## 34. Go `encoding/xml`: không phải DTD-aware resolver chung

Go standard library `encoding/xml` không tự hoạt động như một bộ xử lý đầy đủ external DTD/entities kiểu những thư viện DTD-capable. Điều đó **giảm một số bề mặt external entity** trong chính API, nhưng không chứng minh toàn bộ ứng dụng an toàn nếu có:

- Code tự fetch URI từ XML attribute.
- Custom entity mappings, parser extension.
- XML được chuyển cho external tool hoặc thư viện khác.
- XSLT/other native XML processing ở downstream.
- Bản tin SOAP qua adapter khác.
- File/URL injection sau XML decode.

Với `xml.Decoder`, một policy no-DTD có thể từ chối `xml.Directive` trong token stream, cùng các caps cho input bytes, depth, elements, text, attributes.

**Không thêm network/file resolver tự viết chỉ để “giống một XML parser chuẩn đầy đủ”** nếu nghiệp vụ không cần.

## 35. Go: parse bounded XML và từ chối DTD

```go
package xmlpolicy

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

const (
    MaxBytes    = 64 * 1024
    MaxDepth    = 64
    MaxElements = 10_000
)

var (
    ErrLimit = errors.New("XML_LIMIT_EXCEEDED")
    ErrDTD   = errors.New("DTD_NOT_ALLOWED")
)

func Validate(raw io.Reader) error {
    input, err := io.ReadAll(io.LimitReader(raw, MaxBytes+1))
    if err != nil {
        return err
    }
    if len(input) > MaxBytes {
        return ErrLimit
    }

    decoder := xml.NewDecoder(bytes.NewReader(input))
    decoder.Strict = true

    depth, elements := 0, 0
    for {
        t, err := decoder.Token()
        if err == io.EOF {
            break
        }
        if err != nil {
            return err
        }
        switch t.(type) {
        case xml.Directive:
            // Strict policy: reject all Directives, including DOCTYPE.
            return ErrDTD
        case xml.StartElement:
            depth++
            elements++
            if depth > MaxDepth || elements > MaxElements {
                return ErrLimit
            }
        case xml.EndElement:
            depth--
        }
    }
    if depth != 0 {
        return errors.New("MALFORMED_XML")
    }
    return nil
}
```

Snippet minh họa một profile reject DTD. **Cần thêm** caps số attributes, text bytes, name lengths, authentication/authorization, error mapping và deadline/concurrency. Không tự đặt `Decoder.Entity` từ declarations của input để triển khai external entity support.

## 36. “Tắt resolver ở parser đầu tiên” nhưng parse lại ở nơi khác

Một anti-pattern tinh vi:

```text
HTTP endpoint
  → Safe parser A (no-DTD)
  → serialize XML/string
  → worker or report service
  → Parser B (DTD/external resolution enabled)
```

Gateway/API đầu tiên đã dùng parser an toàn, nhưng XML hoặc nội dung tương đương có thể được lưu, chuyển qua queue, gửi tới SOAP client hoặc xử lý lại bằng thư viện khác.

Cần inventory: HTTP middleware, XSD validators, SOAP/SAML components, XML-to-object mappers, XSLT/XPath, report renderers, queue consumers, cron jobs, document converters và AI/tool pipelines.

**Cùng policy phải áp ở mọi điểm diễn giải XML chưa tin cậy.** Nếu một boundary mới tự tạo parser, nó phải có security tests độc lập.

## 37. “Đã ký XML” không tự cấp quyền external entity

Chữ ký số của XML có thể xác minh các bytes/cấu trúc theo quy tắc canonicalization, nhưng không có nghĩa:

- Entity references được cho phép tùy ý.
- Parser được quyền đọc filesystem/internal endpoints.
- Người ký được phép điều khiển server làm mọi thứ.
- Signature verification đã xảy ra trước mọi truy cập tài nguyên.
- External signature references/imports được cho phép.
- Resource limits không còn cần thiết.

Đặc biệt trong SAML/XML Signature, thứ tự parsing, verification và selection của node sau verify phải được review. **Không nới external resolution chỉ vì “tài liệu đã được ký”.**

## 38. SOAP service và default DTD behavior

SOAP endpoints thường do framework tự parse XML envelope, không phải controller trực tiếp tạo `DocumentBuilderFactory`.

Cần kiểm SOAP stack/parser version, envelope/body limits, DTD defaults, external general/parameter entities, external DTD loading, WS-Security/XML signature transforms, XSD imports, attachments/MTOM, fault serialization, background retry/queue parsing và AuthN/AuthZ.

**Một API yêu cầu SOAP không đồng nghĩa DTD phải được bật**. Nếu protocol không cần, giữ no-DTD profile ở tất cả parser layers.

## 39. SAML và metadata: hai luồng quyền khác nhau

Một identity service có thể nhận SAML messages hoặc tải IdP metadata:

- SAML assertion đã ký vẫn cần parser limits và audience/issuer/recipient/time checks.
- Metadata fetching là chức năng quản trị với trust anchor, URI policy và workflow approval riêng.
- Entity/system identifiers trong SAML document không tự trở thành metadata URL đáng tin.
- Signature reference/transforms cần kiểm độc lập với DTD.
- Parser có thể đọc XML trước signature validation nên entity policy phải áp ngay.
- Không log assertions chứa secrets/tokens trong lúc debug XXE.

**Chức năng quản trị tải metadata từ nguồn được duyệt không hợp thức hóa việc XML bất kỳ tự yêu cầu tải URL.**

## 40. Trusted XML catalog và giới hạn

Một legacy system cần DTD có thể dùng catalog để ánh xạ **known public/system identifiers** sang bản DTD do server đóng gói:

```text
Allowed profile: legacy-invoice-v1
DTD identifier: approved-id
Mapped resource: packaged and verified version
Arbitrary URL/file path: rejected
Network fallback: disabled
Expansion count/size: bounded
Parsing identity: least privilege
```

Catalog cần mapping cố định, không dùng wildcards do user điều khiển, không fallback network, resources có hash/version, hạn total entity expansions/depth/time, test cụ thể và kế hoạch migration.

**Catalog không biến DTD chưa tin cậy thành lệnh hợp pháp và không tự chặn entity amplification.**

## 41. Nếu business chỉ cần “một vài entity”, đừng bật resolver

Nếu đối tác muốn placeholder như `&company;`, có lựa chọn khác:

- Dùng XML element riêng `<company>...</company>`.
- Truyền field có type/scheme rõ thay custom DTD.
- Dùng allowlisted enum map sang server-owned constant.
- Thay thế giá trị **sau khi parse** bằng data binding có context an toàn.
- Dùng trusted template source, untrusted values chỉ là data.
- Thay đổi contract cùng đối tác thay vì mở quyền parser trên toàn service.

Không tự viết generic recursive entity expander nhận declarations do caller cung cấp; nó có thể tái tạo XEE/XXE dưới tên khác.

## 42. Bật DTD validation để “chặn XML xấu” có thể phản tác dụng

Validation hữu ích cho schema, nhưng bật DTD validation có thể khiến parser đọc external subset, xử lý parameter entities hoặc dùng resolver. Khi đó:

- XML từ caller có thể chỉ định URI ngoài.
- Parser tốn network/file resources.
- DTD validation diễn ra trong/đằng sau parsing, không giải quyết quyền.
- Schema hợp lệ chưa chắc hợp lệ về business authorization.
- Log/exception có thể chứa internal paths.

Nếu cần schema validation, chọn trusted XSD/schema đã có với external imports disabled và parser entity policy riêng.

## 43. Bật entity substitution chỉ để “lấy text” là sai ranh giới

Một anti-pattern:

```text
Enable entity replacement
  → expanded text appears convenient
  → developer assumes all output is only data
```

Vấn đề: **để sinh text, parser có thể đã mở local file/network resource**. Sau đó app có thể trả dữ liệu đó ra HTTP/log mà không biết nguồn.

Nếu chỉ cần text, hãy dùng predefined entities/numeric refs thông thường và cấm custom DTD/external resolution. Không bật `NOENT`/external entity substitution chỉ để xử lý dấu `&` trong XML.

## 44. Egress và filesystem sandbox là defense-in-depth

### Network

- Worker xử lý XML có network egress deny-by-default.
- Chỉ nối tới known dependencies.
- Kiểm scheme/host/IP/redirect trong chức năng HTTP được phép.
- Tách parser khỏi internal control plane.
- Có timeout và outbound byte quota.
- Ghi audit rejected egress không chứa secrets.

### Filesystem

- Chạy service với least privilege.
- Chỉ mount files cần cho chức năng.
- Không mount credential/secrets không dùng tới.
- Read-only root filesystem khi thích hợp.
- Hạn quyền host/container và object-storage scopes.
- Tách per-tenant files và AuthZ.

**Sandbox giảm blast radius nhưng không thay no-DTD policy**, và network deny không chặn mọi local file read.

## 45. Quyền của worker quan trọng hơn quyền user gửi XML

Một user chỉ được upload cho tenant A nhưng worker có thể có service account đọc nhiều tenants, local secret mounts hoặc network egress vào hệ thống nội bộ.

Nếu external resolver kế thừa quyền worker, dữ liệu XML đã chỉ định hành động có quyền vượt xa quyền người gửi.

Dùng **delegated/scoped worker credentials** khi phù hợp, ràng buộc file/tenant identifiers với principal đã xác minh, không đọc `tenantId` từ XML như authority. Parser chỉ nên có quyền cần cho việc đọc data nghiệp vụ.

## 46. Kết quả XML đã parse vẫn có các injection sinks khác

| XML data | Sink downstream | Control |
| --- | --- | --- |
| `username`, `name` | SQL/NoSQL | Parameterization/strict schema |
| `sort` | Dynamic SQL identifier | Trusted constant map |
| `fileId` | Filesystem/object storage | Server-owned key, AuthZ |
| `url` | HTTP client | Scheme/host/IP/egress policy |
| `filter` | LDAP/XPath | Context-specific binding/escaping |
| `templateText` | Template compiler | Trusted source/data binding |
| `description` | HTML/DOM | Output encoding/safe DOM APIs |
| `arg` | OS process | Fixed executable, typed argv |
| `message` | Logs/CSV | Structured logging/formula policy |
| `promptText` | LLM context | Treat as data, backend tool authorization |

**XXE là một ranh giới trong chuỗi input→interpreter**; chặn nó không tự bảo vệ SQL/XSS/OS/prompt injection phía sau.

## 47. Authentication của API không thay parser policy

Một user hợp lệ vẫn có thể:

- Upload tài liệu XML do bên thứ ba tạo.
- Có quyền upload nhưng không có quyền đọc file local trên host.
- Gửi file chứa external DTD/parameter entity ngoài ý định.
- Gây DoS bằng nhiều requests đồng thời.
- Sử dụng credential bị compromise.

AuthN/AuthZ kiểm nhiệm vụ và tài nguyên; XML parser policy kiểm **cú pháp/nguồn tài nguyên**; rate/resource quotas kiểm availability. Các lớp khác nhau.

## 48. MIME type và file extension không bảo vệ XXE

- Content-Type có thể do client tự khai.
- Đuôi `.xml` đổi được.
- ZIP/Office/SVG/SOAP có thể chứa XML bên trong.
- XML có thể nằm trong JSON/queue/file và chỉ parse sau đó.
- Một file hợp lệ về XML syntax vẫn có external entities.

**Chọn parser đúng media type là cần thiết nhưng không đủ**. Kiểm parser nơi thực sự xử lý dữ liệu, kể cả converter.

## 49. SVG, office và XML gián tiếp

```text
Uploaded document
  → archive/media parser
  → XML subset
  → converter/thumbnail/previewer
  → output
```

Review parser/engine nào xử lý XML, DTD/external policy, external images/fonts/stylesheets, archive extraction limits, quyền network/file của converter và HTML/output safety.

“Không nhận XML trực tiếp qua HTTP” không đồng nghĩa “không parse XML chưa tin cậy”.

## 50. Tài liệu do đối tác gửi vẫn là data

mTLS, API key hoặc chữ ký xác thực **ai gửi** một message; nó không tự cấp quyền cho content quyết định server được truy cập tài nguyên nào.

Một đối tác có thể dùng legacy exporter chèn DOCTYPE; phần nội dung có thể do khách hàng của họ kiểm soát. Hãy dùng **data contract + strict parser policy**, không thêm mọi URL tìm thấy vào trust list.

## 51. Resource limits vẫn cần khi đã chặn external entities

Không có DTD, một XML vẫn có thể chứa:

- Raw bytes rất lớn.
- Element nesting sâu.
- Quá nhiều nodes/attributes.
- Text field dài.
- ZIP/HTTP decompression amplification.
- XSD/XSLT tốn CPU.
- Rất nhiều requests đồng thời.
- Worker queue và retry amplification.

Cần limit raw/inflated bytes, depth/nodes/text, parse time, CPU/memory, concurrency/queue/retries, cùng output/log sizes. No-DTD là **bảo vệ resolver**, không thay DoS budgets.

## 52. Zero external resolver calls là invariant kiểm thử mạnh

Đối với no-DTD profile:

```text
Given XML containing an external DTD/entity:
  parser rejects document,
  external resolver callback count == 0,
  no XML-triggered file/network access,
  no raw XML/secret reflected in response,
  parser stays within resource budget.
```

Một parser lỗi có thể gọi resolver **trước khi** trả lỗi. Vì vậy chỉ assert HTTP 400 không đủ; cần fake resolver hoặc sandbox telemetry để xác minh không có resource access.

## 53. Ma trận kiểm thử external entity

| Case | Fixture | Kỳ vọng |
| --- | --- | --- |
| Basic XML | `<root>ok</root>` | Thành công |
| Predefined entities | `A &amp; B` | Giải mã đúng |
| Numeric refs | `&#65;` | Đúng text |
| Internal DTD nhỏ | Custom entity ngắn | Reject |
| External general entity | `SYSTEM` URI minh họa | Reject, zero resolver |
| External DTD subset | DOCTYPE SYSTEM | Reject, zero network |
| Parameter entity nhỏ | DTD parameter | Reject |
| Unknown entity | Ref không khai báo | Parse error |
| Oversized body | Cap + 1 byte | Reject trước parser |
| Deep/numerous elements | XML well-formed nhỏ | Reject ở complexity cap |
| XInclude marker | URI minh họa | Không tự xử lý include |
| External XSD import | Schema test fixture | Reject/allowlist theo validator |
| External XSLT document | Transform test | Không arbitrary fetch |
| Unsupported feature | Parser không hỗ trợ policy | Fail closed |
| Fallback parser | Parser A reject | Không gọi parser permissive |
| Stored XML | Queue/DB re-parse | Chính sách như ở ingress |
| Concurrent requests | Many bounded fixtures | Rate/concurrency quota |
| Public error | Invalid XML | Không lộ raw DTD/path |

**Dùng các DTD nhỏ; không cần gửi payload XXE nhắm vào file/host nhạy cảm để kiểm policy.**

## 54. Pytest: chấp nhận XML thường, từ chối DTD nhỏ

Dựa trên `parse_xml_untrusted` ở mục 28, đặt nó trong module ví dụ `xml_policy.py`:

```python
import pytest
from xml_policy import parse_xml_untrusted

def test_regular_xml_ok():
    root = parse_xml_untrusted(
        b"<invoice><id>42</id></invoice>"
    )
    assert root.tag == "invoice"
    assert root.findtext("id") == "42"

def test_predefined_entities_ok():
    root = parse_xml_untrusted(b"<note>A &amp; B</note>")
    assert root.text == "A & B"

def test_internal_dtd_rejected():
    data = (
        b'<!DOCTYPE note [<!ENTITY value "demo">]>'
        b"<note>&value;</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_xml_untrusted(data)

def test_external_dtd_rejected():
    data = (
        b'<!DOCTYPE note SYSTEM '
        b'"https://example.invalid/catalog.dtd">'
        b"<note>demo</note>"
    )
    with pytest.raises(ValueError, match="INVALID_XML"):
        parse_xml_untrusted(data)

def test_raw_size_cap():
    with pytest.raises(ValueError, match="XML_TOO_LARGE"):
        parse_xml_untrusted(b"x" * (64 * 1024 + 1))
```

Các trường hợp intentionally nhỏ, không cần tệp hệ thống/URL thật. Chúng xác minh API contract của wrapper, không kiểm hết external resolver paths của mọi library khác.

**Nếu test bắt lỗi `ValueError` do chính application phát ra, hãy kiểm test không pass vì một startup/config failure không liên quan.** Có thể ghi thêm expected server-owned reason codes và parser version.

## 55. Java JUnit: DTD phải bị từ chối

Với `XmlReaderPolicy.parse` ở mục 21:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

class XmlReaderPolicyTest {
    @Test
    void predefinedEntityWorks() throws Exception {
        byte[] xml = "<root>A &amp; B</root>"
            .getBytes(StandardCharsets.UTF_8);
        assertEquals("A & B",
            XmlReaderPolicy.parse(xml)
                .getDocumentElement().getTextContent()
        );
    }

    @Test
    void smallInternalDtdIsRejected() {
        String input = "<!DOCTYPE root [<!ENTITY x 'ok'>]>"
            + "<root>&x;</root>";

        assertThrows(SAXException.class, () -> {
            XmlReaderPolicy.parse(
                input.getBytes(StandardCharsets.UTF_8)
            );
        });
    }

    @Test
    void sizeCapIsEnforced() {
        byte[] oversized = new byte[64 * 1024 + 1];
        assertThrows(IllegalArgumentException.class,
            () -> XmlReaderPolicy.parse(oversized)
        );
    }
}
```

`SAXException` cho DTD rejection là expectation phù hợp với nhiều JAXP DOM implementations; kiểm error class trên **provider thật**. Nếu parser không hỗ trợ security feature, method có thể ném parser configuration exception thay vì `SAXException`; không coi đó là test thành công, vì app chưa có safe parser.

### Unit test chưa chứng minh toàn bộ egress

Thêm integration/instrumented test trong sandbox để quan sát resolver invocation/network attempts. Không dùng real cloud metadata service hoặc file chứa secret cho test.

## 56. .NET xUnit: reader phải reject DOCTYPE

Với `SafeXml.CountElements` ở mục 26:

```csharp
using System;
using System.IO;
using System.Text;
using System.Xml;
using Xunit;

public class SafeXmlTests
{
    [Fact]
    public void RegularXmlWorks()
    {
        byte[] xml = Encoding.UTF8.GetBytes(
            "<root><item>value</item></root>"
        );
        Assert.Equal(2, SafeXml.CountElements(xml));
    }

    [Fact]
    public void DoctypeIsRejected()
    {
        byte[] xml = Encoding.UTF8.GetBytes(
            "<!DOCTYPE root [<!ENTITY x 'demo'>]>" +
            "<root>&x;</root>"
        );
        Assert.ThrowsAny<XmlException>(
            () => SafeXml.CountElements(xml)
        );
    }

    [Fact]
    public void LargeBodyIsRejected()
    {
        Assert.Throws<InvalidDataException>(
            () => SafeXml.CountElements(
                new byte[64 * 1024 + 1]
            )
        );
    }
}
```

Nếu một implementation cần `DtdProcessing.Parse`, đó là một **profile khác**: phải có positive entity budget, external resolver denied và tests tương ứng, không dùng `MaxCharactersFromEntities=0` theo tưởng tượng là cấm entity.

## 57. Go unit tests cho no-DTD token loop

Với `xmlpolicy.Validate` ở mục 35:

```go
package xmlpolicy

import (
    "errors"
    "strings"
    "testing"
)

func TestPlainXMLAccepted(t *testing.T) {
    input := "<root><item>A &amp; B</item></root>"
    if err := Validate(strings.NewReader(input)); err != nil {
        t.Fatal(err)
    }
}

func TestSmallDTDRejected(t *testing.T) {
    input := "<!DOCTYPE root [<!ENTITY x 'demo'>]>" +
        "<root>&x;</root>"
    if err := Validate(strings.NewReader(input)); err != ErrDTD {
        t.Fatalf("expected ErrDTD, got %v", err)
    }
}

func TestSizeCap(t *testing.T) {
    input := strings.Repeat("x", MaxBytes+1)
    err := Validate(strings.NewReader(input))
    if !errors.Is(err, ErrLimit) {
        t.Fatalf("expected limit error, got %v", err)
    }
}

func TestDepthCap(t *testing.T) {
    input := strings.Repeat("<x>", MaxDepth+1) +
        strings.Repeat("</x>", MaxDepth+1)
    err := Validate(strings.NewReader(input))
    if !errors.Is(err, ErrLimit) {
        t.Fatalf("expected depth limit, got %v", err)
    }
}
```

Đây là test cho parser loop đơn giản đã viết; nó không kiểm tất cả loại XML complexity. Production phải kiểm attributes, decoded char data, namespace/text lengths, total resource cost và mọi downstream parser.

## 58. Node/Vitest + Supertest: phân biệt XML reject với server error

Với `buildApp(secureXmlParser)` ở mục 33:

```javascript
import request from "supertest";
import { describe, expect, it } from "vitest";
import { buildApp } from "./xml-app.js";

// Synthetic mock chỉ phục vụ route/error-contract test.
const mockParser = raw => {
  if (raw.includes(Buffer.from("<!DOCTYPE"))) {
    const err = new Error("Input rejected by mock");
    err.code = "DTD_NOT_ALLOWED";
    throw err;
  }
  return { id: "sample" };
};

describe("XML boundary contract", () => {
  it("parses small XML through injected parser", async () => {
    const response = await request(buildApp(mockParser))
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from("<root>ok</root>"));

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ recordId: "sample" });
  });

  it("does not echo DOCTYPE to client", async () => {
    const xml = '<!DOCTYPE root [<!ENTITY x "ok">]><root>&x;</root>';
    const response = await request(buildApp(mockParser))
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.from(xml));

    expect(response.status).toBe(400);
    expect(response.body).toEqual({ code: "INVALID_XML" });
    expect(response.text).not.toContain("<!ENTITY");
  });

  it("rejects raw body above limit", async () => {
    const response = await request(buildApp(mockParser))
      .post("/api/xml")
      .set("Content-Type", "application/xml")
      .send(Buffer.alloc(128 * 1024, 65));

    expect(response.status).toBe(413);
    expect(response.body).toEqual({ code: "BODY_TOO_LARGE" });
  });
});
```

**`mockParser` không phải security parser.** Nó nhận diện một substring đơn giản nên không được dùng trong production. Bài test này chỉ xác nhận **route/body limit/error mapping**. Thử no-DTD thật bằng parser được chọn và **tài liệu XML từ chối DTD trước khi resolver gọi**.

## 59. Fake resolver: đo lời gọi thay vì thử tải tài nguyên thật

Trong môi trường test, một resolver interface có thể được mô phỏng:

```text
TestResolver:
  callCount = 0

  resolve(publicId, systemId):
    callCount += 1
    raise ExternalResourceDenied

After parsing XML with external entity:
  assert parser rejects
  assert callCount == 0
```

Nếu parser thực hiện DTD rejection **trước khi gọi resolver**, counter luôn bằng 0. Đó là bất biến dễ hiểu.

Nếu parser library không cho gắn resolver, dùng sandbox network egress deny + telemetry và test DTD reject, nhưng **không kết luận “không có resolver calls” khi thực tế không đo được**. Ghi rõ mức coverage.

## 60. Test external file reference không dùng tệp có dữ liệu thật

Một fixture có thể dùng URI trỏ tới **đường dẫn giả** hoặc fake resolver:

```xml
<!DOCTYPE note [
  <!ENTITY test SYSTEM "file:///nonexistent/test-fixture.txt">
]>
<note>&test;</note>
```

Kỳ vọng no-DTD profile:

- Reject vì có DTD, không cần resolve URI.
- Không cố mở tệp nào, kể cả path giả.
- Không đưa URI hoặc parser stack vào response.
- Không tự fallback sang parser khác.

**Chú ý:** Không có file ở đường dẫn ví dụ **không tự chứng minh cấu hình an toàn**. Một parser unsafe vẫn có thể thử mở rồi nhận lỗi “not found”. Vì vậy dùng resolver instrumentation hoặc file-access telemetry trong isolated lab.

## 61. Test internal entity và external entity là hai test khác nhau

Một parser có thể:

- Không load network, nhưng vẫn chấp nhận internal DTD.
- Reject external general entity, nhưng cho external parameter entity.
- Reject external DTD nhưng vẫn expand custom internal entity.
- Không có DTD support nhưng chấp nhận predefined/numeric references.
- Bật XInclude qua downstream processor.

Vì vậy:

1. **No-DTD profile:** tất cả DOCTYPE nhỏ đều reject.
2. **External resource policy:** zero resolver calls cho external identifiers.
3. **Entity resource budget:** nếu internal DTD thực sự cần, có count/size/depth limits dương.
4. **Non-DTD XML:** positive tests vẫn pass.
5. **Downstream imports:** XInclude/XSD/XSLT paths test riêng.

Không chỉ chạy một payload XXE rồi kết luận an toàn tuyệt đối.

## 62. Test positive và negative khi DTD là yêu cầu nghiệp vụ

Một legacy profile có thể chấp nhận:

```xml
<!DOCTYPE note [
  <!ENTITY approved "Ví dụ ngắn">
]>
<note>&approved;</note>
```

nhưng không được chấp nhận arbitrary external URI. Bất biến:

- Custom internal DTD chỉ trong approved profile.
- External resolver deny hoặc local catalog strict.
- Positive count/total entity size limits.
- Text/document bytes/depth/nodes budgets.
- Reject unknown public/system identifiers.
- Error paths không dùng fallback parser.
- No network/file access ngoài approved catalog.
- Changes to catalog require version review.

**Không dùng một shared permissive parser cho cả untrusted public API và legacy trusted import**. Tách profile theo nhiệm vụ và quyền.

## 63. CI test phải chạy trên parser runtime thật

Một pipeline có thể có:

```mermaid
flowchart LR
  A[Build + pin dependencies] --> B[Unit parser policy tests]
  B --> C[Integration with actual XML library]
  C --> D[Fake resolver + no-egress sandbox]
  D --> E[Route/worker end-to-end tests]
  E --> F{Security invariants pass?}
  F -->|Yes| G[Release review]
  F -->|No| H[Block / fix]
  H --> A
```

Điểm kiểm:

- JDK/parser provider, .NET runtime, Python/Expat/lxml, Node XML package hoặc Go runtime đúng bản.
- Feature settings thực sự được hỗ trợ.
- Small DOCTYPE rejected mà **không gọi resolver**.
- Positive XML valid accepted.
- Raw/decompressed/DTD complexity caps.
- Error handling redaction.
- Alternative parse paths qua SOAP/queue/upload/worker.
- CI job không cần network/secret thật để test.

**Một unit test chỉ mock toàn bộ parser không chứng minh parser production đã tắt external entities.**

## 64. Test “không có network” không nên chỉ dựa vào URL thất bại

Một số sai lầm:

- Chỉ dùng domain không resolve nên parser thử DNS rồi fail, test vẫn pass.
- Chỉ assert HTTP status 400, không đo resolver callback.
- Không kiểm file: URI khi test network block.
- Không test external parameter entities.
- Không test XSD/XSLT imports ở downstream.
- Tắt internet trong CI rồi kết luận resolver disabled.
- Mock cả parser và resolver, không chạy thư viện thật.

Test đúng cần đo **attempted resolution** trước khi network access, hoặc có instrumentation/policy deny ghi được attempts. Nếu không đo được, kết luận ở mức có thể quan sát và nêu hạn chế.

## 65. Kiểm tra parser policy khi nâng thư viện

Sau khi nâng runtime/dependency:

1. Ghi version cũ/mới và provider.
2. Xem security notes/default config changes.
3. Chạy DTD rejection tests.
4. Kiểm external general/parameter entities và DTD loading.
5. Kiểm resolver callback count.
6. Kiểm xử lý external XSD/XSLT/XInclude.
7. Kiểm error handling và log redaction.
8. Kiểm memory/CPU với documents hợp lệ cỡ vừa.
9. Kiểm wrapper dùng hardened reader, không tạo parser mới.
10. Chỉ release sau khi các **mandatory controls** áp thành công.

**“Ứng dụng parse được XML sau nâng cấp” không đủ xác minh security invariants còn nguyên.**

## 66. Monitoring dấu hiệu external entity abuse

Những tín hiệu có ích:

| Signal | Ý nghĩa có thể | Cần phân biệt |
| --- | --- | --- |
| `DTD_NOT_ALLOWED` tăng | Nhiều tài liệu bị reject | Client misconfig hoặc attempt |
| `EXTERNAL_ENTITY_DENIED` | Resolver policy block | Attempt vs success |
| XML parser CPU/memory spike | Resource cost cao | XML size/shape vs entity abuse |
| Egress deny từ XML worker | Network access trái policy | Do parser, XSLT hay code khác? |
| File access anomaly | Worker đọc path lạ | Parser resolution hay nhiệm vụ hợp lệ? |
| XML validation error | Document sai schema | Không tự là XXE |
| SOAP fault tăng | Integration/parser failure | Có thể do rollout |
| Queue retry tăng | Poisoned input hoặc transient error | Không retry vô hạn |
| Log/trace raw XML lớn | Telemetry leakage risk | Không phát tán PII |
| Resolver callback >0 | Có external resolution attempt | Không đồng nghĩa file đã đọc xong |

Event schema nên chứa typed reason code, route/profile/build, request ID và outcome. Không cần thu raw XML hay secret trong mọi alert.

## 67. Mẫu sự kiện logging an toàn

```json
{
  "event_type": "xml.policy_rejected",
  "reason_code": "DTD_NOT_ALLOWED",
  "service_id": "document-import",
  "route_id": "POST /api/import",
  "request_id": "req-example-17",
  "parser_profile": "no-dtd-v2",
  "external_resolver_calls": 0,
  "outcome": "rejected"
}
```

`external_resolver_calls` chỉ nên ghi **khi thật sự có instrumentation**. Không tự điền 0 khi không đo được. Nếu monitoring không hỗ trợ, bỏ field hoặc ghi unknown với schema rõ.

Tránh raw user XML, URI có token, path nội bộ và full parser stack trong general-purpose logs. Evidence chi tiết khi incident phải nằm ở restricted store.

## 68. Phân biệt attempt, resolver call và side effect

Một trình tự bằng chứng:

```text
ATTEMPT: XML có external reference
RECEIVED: app/parser đã nhận XML
REJECTED: parser từ chối trước resolve
RESOLVER_CALLED: callback đã được gọi
RESOURCE_OPEN_ATTEMPT: file/network API được yêu cầu
RESOURCE_READ: nội dung tài nguyên được đọc
CONTENT_DISCLOSED: output/log/tool lộ dữ liệu
```

Không gộp tất cả thành “XXE successful”. Ví dụ WAF alert và `DTD_NOT_ALLOWED` chỉ có thể chứng minh **nỗ lực bị chặn** trong phạm vi quan sát.

Một outbound DNS lookup có thể là bằng chứng attempt, không tự chứng minh file disclosure. Một file access audit chưa chứng minh dữ liệu đã đến người nhận.

**Tính chính xác của kết luận giúp ưu tiên remediation và giữ đúng chain of custody.**

## 69. Case study 1 — Import XML bật DTDLOAD để qua bài kiểm thử đối tác

### Bối cảnh

Một endpoint nhận file XML từ đối tác. Khi tài liệu có DOCTYPE dẫn tới lỗi parse, nhóm phát triển bật DTD loading và external entity resolution để tránh thay đổi định dạng.

### Luồng dữ liệu

```text
Partner XML upload
  → server XML parser with external DTD enabled
  → resolver may open URI from document
  → local/network access under import worker identity
```

### Root cause

- Lỗi tương thích được xử lý bằng nới quyền parser.
- Không phân biệt predefined entities và external DTD.
- Test chỉ kiểm happy path.
- Không có resolver-deny assertions.
- Import worker có quyền file/network rộng.

### Sửa

1. Xác định tài liệu có cần DTD theo contract.
2. Nếu không, yêu cầu đối tác bỏ DOCTYPE hoặc đổi cách biểu diễn data.
3. Disable DTD/external entity resolution.
4. Nếu cần legacy catalog, chỉ mapping tài liệu đã duyệt.
5. Test DTD nhỏ bị reject và XML bình thường vẫn pass.
6. Kiểm egress/FS privileges và parser resource limits.

**Bài học:** Một tích hợp “chạy được” không phải lý do để cấp cho file XML quyền chọn tài nguyên server.

## 70. Case study 2 — Chặn HTTP nhưng local file vẫn có thể được mở

### Bối cảnh

Team bật một parser option chặn network. DAST không ghi nhận HTTP callback tới endpoint thử, nên đánh dấu “XXE fixed”.

### Vấn đề

- Network block không tự bao gồm local file schemes.
- External general/parameter entities chưa chắc bị cấm.
- Internal XEE có thể vẫn được xử lý.
- Một parser/resolver khác có thể làm việc sau đó.

### Sửa và xác minh

- Ưu tiên no-DTD khi không cần.
- External resolver deny-by-default.
- Chạy test fake resolver counter.
- Kiểm local-file access **trong isolated test** nếu kiểm quyền/telemetry theo quy trình.
- Có network egress/FS least privilege.
- Kiểm các callsites XSLT/XSD/XInclude độc lập.

**Bài học:** “Không thấy HTTP request” không có nghĩa “external resource resolution bị cấm”.

## 71. Case study 3 — XML parser an toàn ở gateway, worker permissive ở hàng đợi

### Bối cảnh

Gateway đã chuyển sang no-DTD parser. Một worker được thêm để làm batch conversion, đọc XML đã lưu bằng thư viện mặc định có external DTD support.

### Luồng

```text
HTTP upload
  → object storage / queue
  → privileged worker (different parser)
  → document conversion
```

### Root cause

- Dữ liệu được coi là trusted sau khi lưu.
- Không có inventory parser boundaries.
- Queue consumer không có negative DTD tests.
- Worker identity có quyền rộng.

### Sửa

1. Gắn source/tenant/provenance theo job.
2. Enforce no-DTD tại mọi parse boundary.
3. Không tự fallback với parser khác.
4. Test gateway và worker riêng.
5. Bounded file size, queue/retry/concurrency.
6. Giảm quyền worker/egress và lưu version/config evidence.

**Bài học:** **Second-order XXE** có thể xuất hiện nhiều thời gian sau khi một tệp được upload.

## 72. Case study 4 — XML parser chỉ là một tầng, XSLT còn được fetch URI

### Bối cảnh

Dữ liệu XML được parse bằng no-DTD reader. Sau đó application dùng stylesheet do một luồng khác cung cấp và cho phép import tài liệu ngoài.

### Phân tích

- Parser XML đầu vào có thể đã chống XXE đúng.
- XSLT engine là một **interpreter** riêng.
- Stylesheet source/imports có thể ảnh hưởng tài nguyên cần tải.
- Network/FS side effects không phải do external entity trực tiếp.
- Cần kiểm output expansion và transform time.

### Sửa

- Trusted stylesheet source/version.
- XSLT external document/import resolver off hoặc strict catalog.
- No arbitrary user-provided transform code.
- Time/output/node limits.
- Tests với fake stylesheet/external resource identifiers.
- Policy độc lập cho each stage.

**Bài học:** Không quy mọi external XML resource access về XXE; nhưng vẫn xử lý chúng theo nguyên lý authority boundary.

## 73. Case study 5 — SAML metadata cập nhật bằng URI trong message

### Bối cảnh

Một hệ thống xác thực có tính năng cập nhật IdP metadata. Developer tái sử dụng XML system identifier trong incoming message làm URL tải metadata.

### Sai lầm

Một value trong dữ liệu xác thực bị chuyển thành **cấu hình quản trị** cho network client.

### Thiết kế tốt

- Metadata endpoints chỉ cấu hình qua trusted admin workflow.
- URI schema, host và issuer mapping được duyệt.
- Chữ ký/trust anchors và cache/version được quản lý.
- Incoming messages không quyết định metadata source.
- Parser XML của assertion giữ no-DTD và resource limits.
- Audit update events và phân biệt admin action với user-provided content.
- Tests không cho arbitrary document text đổi metadata URL.

**Bài học:** Một URL đúng định dạng không phải quyết định hợp lệ về nguồn cấu hình bảo mật.

## 74. Case study 6 — Chỉ bật entity substitution để “sửa dấu &”

### Bối cảnh

Team thấy một XML document chứa ký tự `&` chưa escape, khiến parser báo malformed XML. Thay vì sửa producer, họ bật entity substitution/DTD support.

### Root cause

- Nhầm escape ký tự XML với external entity support.
- Không phân biệt `&amp;` với custom entity `&name;`.
- Thay đổi parser policy quá rộng.
- Không chạy negative tests.

### Sửa

- Producer encode ký tự `&` thành `&amp;` trong XML text/attribute đúng grammar.
- Consumer dùng parser đã cấm DTD.
- Predefined entities và numeric references vẫn được parser xử lý theo XML.
- Tách lỗi malformed XML khỏi lỗi external resource request.
- Không tự “fix” bằng regex mọi `&` trong XML source vì có thể phá markup hợp lệ.

**Bài học:** Không nới quyền file/network chỉ để sửa một lỗi serialization.

## 75. Case study 7 — File SVG khiến converter tải tài nguyên ngoài

### Bối cảnh

Một dịch vụ upload ảnh SVG được chuyển thành ảnh raster để hiển thị preview. XML input parser ở API không có external entity vulnerability rõ, nhưng converter hỗ trợ external images/URLs.

### Điều cần phân biệt

- DTD external entity path là một rủi ro.
- Converter external resource fetching là một đường khác.
- SVG/XML text có thể còn có XSS/content-type risks nếu được trả raw.
- Parser limits không tự hạn converter memory/CPU.

### Biện pháp

1. Chọn converter/rendering policy hạn network/file access.
2. Quarantine/sandbox conversion process.
3. Không mount secrets và internal network trong converter.
4. Limit file bytes, output dimensions/pixels/time.
5. Render SVG theo chính sách nội dung/browser phù hợp.
6. Test trong lab với fake resource identifier và no-egress policy.
7. Ghi parser/converter versions và tools permissions.

**Bài học:** Bề mặt “XML-based formats” lớn hơn DTD entity, cần phân tầng kiểm soát.

## 76. Case study 8 — Lỗi parser trả thông tin nội bộ qua HTTP

### Bối cảnh

Ứng dụng không phản chiếu expanded entity vào result nhưng trả raw parser error. Error có thể chứa local file URI, stack, parser provider, internal directory name hoặc raw XML.

### Tác động

- Lộ thông tin hệ thống ngay cả khi resolver không đọc thành công dữ liệu.
- Tạo điều kiện cho reconnaissance, nhưng không tự chứng minh file disclosure.
- Log viewer/ticket có thể tiếp tục phát tán raw payload.

### Sửa

- Public response dùng typed, stable error codes.
- Không echo raw XML/error cause/absolute paths.
- Restricted diagnostic logs có redaction và size caps.
- Ghi route/request/correlation ID được server xác nhận.
- Không retry input bị reject với parser dễ tính hơn.
- Kiểm error mapping bằng unit/integration tests.

**Bài học:** Phòng vệ XXE phải bao gồm **đường lỗi và telemetry**, không chỉ trường hợp parse thành công.

## 77. Case study 9 — WAF cảnh báo nhưng parser chặn trước resolver

### Bối cảnh

Một WAF phát hiện chuỗi external DTD trong request. App trả `DTD_NOT_ALLOWED` và fake resolver counter bằng 0 trong regression. CPU/memory không tăng đáng kể.

### Kết luận

- Có nỗ lực gửi XML chứa external reference.
- Parser policy đã reject ở phạm vi được quan sát.
- Không có chứng cứ parser đã mở resource.
- Không có cơ sở nói đã có rò rỉ dữ liệu.
- WAF detection hữu ích nhưng không thay parser safeguards.

### Theo dõi

- Nếu reject volume lớn, rate-limit và hạn log amplification.
- Kiểm request IDs/build/runtime tương ứng.
- Đánh giá có alternative routes không.
- Ghi claim theo evidence, tránh tăng severity chỉ từ attack signature.

**Bài học:** **Attack attempt khác impact**. Incident reporting cần mô tả chính xác.

## 78. Case study 10 — External DTD disabled nhưng legacy parser fail-open

### Bối cảnh

Một library update đổi provider; phương thức `setFeature` dùng để tắt external entities không được hỗ trợ. Code bắt exception, ghi warning và tiếp tục parse.

### Hậu quả

- Màn hình cài đặt cho thấy “security option configured” trong source, nhưng runtime không áp.
- Một test chỉ đọc config/source không phát hiện.
- Production fallback hoạt động permissive.
- Coverage thiếu test small DTD + resolver instrumentation.

### Sửa

1. Không swallow unsupported feature.
2. Fail startup/XML feature nếu mandatory policy thất bại.
3. Pin provider và kiểm supported flags.
4. Test DTD/parameter/external reference ở actual runtime.
5. Alert XML feature unhealthy thay vì “0 findings”.
6. Có migration/safe parser alternative khi provider không hỗ trợ.

**Bài học:** Config failure **phải là lỗi triển khai bảo mật**, không phải warning cho phép chạy tiếp.

## 79. Incident response khi nghi XXE

Một playbook có trách nhiệm:

1. **Phát hiện:** Từ WAF, parser deny, process egress/file access, SSRF alert, CPU/heap hoặc data leak signal.
2. **Scope:** Endpoint, XML parser/profile, runtime/library version, caller/tenant, time window.
3. **Preserve evidence:** Request metadata, normalized/redacted XML evidence nếu có quyền, resolver/egress events, process identity, app build/config, access audit.
4. **Containment:** Disable XML feature, enforce no-DTD, restrict egress/FS access hoặc queue processing theo runbook; ưu tiên chặn ảnh hưởng hiện tại.
5. **Không replay production:** Test/reproduction trong isolated lab với dummy URI và synthetic accounts.
6. **Determine evidence level:** Attempt, parser receive, resolver call, resource read, disclosed bytes, side effects.
7. **Check secrets:** Nếu có dấu hiệu local files/credentials bị đọc, phối hợp rotation/revocation trong quyền cho phép.
8. **Remediate:** Harden mọi parser boundaries, remove permissive fallback, update libraries, limit resources.
9. **Regression:** Positive XML + small DTD reject + fake resolver no-call + gateway/worker tests.
10. **Recover/monitor:** Kiểm service SLO/rejection, no unexpected egress, alert quality và privacy.
11. **Postmortem:** Root cause, feature-toggle history, missing tests, environment differences, owners.
12. **Document uncertainties:** Không kết luận file disclosure/SSRF thành công chỉ từ raw payload.

**Bảo quản chứng cứ nhưng không trì hoãn containment cấp bách**; mọi thay đổi runtime/config phải được ghi để phân biệt trạng thái trước và sau.

## 80. Checklist code review cho anti-pattern external entity

### Source và ranh giới quyền

- [ ] Đã liệt kê tất cả nguồn XML (HTTP, SOAP, SVG, ZIP, queue, DB, upload, tool)?
- [ ] Biết caller/tenant nào có thể kiểm soát nội dung?
- [ ] Đã liệt kê mọi parser/validator/transformer trong toàn pipeline?
- [ ] DTD thực sự cần cho data contract nào?
- [ ] XML có thể được parse lại bởi worker với quyền cao hơn không?
- [ ] User input không tự quyết định file URI, HTTP URL hoặc resolver source?
- [ ] AuthN/AuthZ và object-level resource checks độc lập với XML parsing?
- [ ] Service account/parser worker có least privilege?
- [ ] Không để secrets không cần thiết trong filesystem/process environment?

### Parser configuration

- [ ] DOCTYPE/DTD bị từ chối nếu nghiệp vụ không cần?
- [ ] External general entities disabled?
- [ ] External parameter entities disabled?
- [ ] External DTD loading disabled?
- [ ] External resolver deny-by-default?
- [ ] Unknown system/public IDs bị reject, không arbitrary fallback?
- [ ] Không bật `NOENT`/`DTDLOAD`/`DTDVALID`/`HUGE` vô cớ?
- [ ] `no_network` không được coi là bảo vệ duy nhất?
- [ ] Java JAXP features được provider thực sự hỗ trợ?
- [ ] .NET `DtdProcessing` và `XmlResolver` set đúng?
- [ ] Python parser/defusedxml/lxml options được review theo version?
- [ ] PHP/libxml2 và Node package versions, defaults được kiểm?
- [ ] Go XML parser không có custom untrusted entity resolver?
- [ ] Fail closed nếu mandatory security option unsupported?
- [ ] Không fallback sang parser permissive khi lỗi?
- [ ] Legacy DTD exception có allowlisted catalog, quotas và expiry?
- [ ] XSLT/XSD/XInclude/XML signature controls được review riêng?

### Resources và downstream

- [ ] Raw HTTP/upload/XML bytes có cap?
- [ ] Inflated/archive bytes có limit riêng?
- [ ] Entity expansion count/total chars có positive quota khi cần DTD?
- [ ] XML depth/nodes/attributes/text field limits?
- [ ] CPU/memory/time/concurrency/queue/retries bounded?
- [ ] Egress và filesystem privilege bị giới hạn?
- [ ] XML-derived SQL/LDAP/XPath/template/HTML/OS values đi qua safe APIs?
- [ ] SSRF URL policies/redirects không dựa vào XML content?
- [ ] XML errors/logs không echo raw payload, file path hay secrets?
- [ ] XML upload/response content-type và rendered HTML safety đã kiểm?

### Kiểm thử, CI và vận hành

- [ ] XML thường + predefined entities được chấp nhận?
- [ ] Internal DTD nhỏ bị reject trong no-DTD profile?
- [ ] External general, parameter entity và external DTD bị reject?
- [ ] Có chứng cứ fake resolver callback count bằng 0?
- [ ] Không dùng URL/file nhạy cảm trong fixtures?
- [ ] Parser config unsupported gây FAIL, không silent fallback?
- [ ] Positive/negative tests chạy trên runtime/parser version thật?
- [ ] Gateway, background worker và import pipeline đều được test?
- [ ] Raw/decompressed/depth/concurrency caps có boundary tests?
- [ ] Parser health và no-network policy được quan sát bằng telemetry?
- [ ] Log events dùng stable codes và không leak PII/secret?
- [ ] WAF attempt, resolver call, file/network access và disclosure được phân biệt?
- [ ] Khi nâng parser library, security regression suite chạy lại?
- [ ] Có owner, documentation và rollback plan cho XML profile thay đổi?
- [ ] Khi xảy ra XXE alert, có incident runbook và evidence handling?

## 81. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “External entity chỉ là một tính năng XML vô hại.” | Nó có thể tạo file/network access bằng quyền parser |
| “Có xác thực API nên XML đáng tin.” | Quyền upload khác quyền truy cập tài nguyên server |
| “Chặn network là chặn XXE hoàn toàn.” | Còn local files, custom resolver và downstream access |
| “`NONET` cấm cả internal entity bomb.” | Internal entity expansion là rủi ro riêng |
| “Tắt general entities là đủ.” | Còn parameter entities, external DTD và resolver |
| “Chặn DTD làm `&amp;` không parse được.” | Predefined XML entities vẫn hợp lệ |
| “DTD validation tự làm XML an toàn.” | Có thể kích hoạt load DTD và vẫn thiếu AuthZ |
| “File ký số tự được phép đọc external URI.” | Chữ ký không cấp quyền file/network |
| “Schema validation sẽ chặn XXE trước khi parse.” | Parser có thể resolve trước/during validation |
| “DOM/SAX/StAX mặc định giống nhau.” | API/provider/version và options khác nhau |
| “`setExpandEntityReferences(false)` giải quyết tất cả.” | Không tự chặn DTD/external loading |
| “`no_network=True` luôn chặn local files.” | Network policy và file policy khác nhau |
| “`LIBXML_NOENT` chỉ giúp XML đọc đúng text.” | Có thể mở rộng entity và tài nguyên ngoài |
| “Node XML parser nào cũng có flag giống nhau.” | Packages có semantics/coverage riêng |
| “Go XML parser không cần review.” | Custom fetch/library/consumer vẫn có thể mở URL |
| “Một parser hardened bảo vệ mọi worker.” | Dữ liệu có thể được parse lại ở service khác |
| “Không có nội dung trong response nghĩa không có XXE.” | Có thể có blind resolver interactions |
| “DNS lookup nghĩa dữ liệu đã bị tiết lộ.” | Cần xác minh read/transfer/receipt |
| “WAF alert chứng minh đã thành công.” | Có thể bị chặn trước app/parser |
| “Chỉ test status 400 là đủ.” | Resolver có thể đã được gọi trước lỗi |
| “Một regex `<!DOCTYPE` là security boundary.” | Phải enforce policy ở parser |
| “Tăng entity budget sẽ xử lý mọi XML khó.” | Có thể nới attack surface/DoS |
| “Phân quyền ở storage thay parser policy.” | Backend vẫn có thể có quyền cao ngoài ý định |
| “SSL/TLS ngăn SSRF từ XML.” | TLS bảo vệ kết nối, không xác minh mục đích request |
| “Không trực tiếp nhận .xml thì không có XXE.” | SVG/Office/SOAP/conversion có thể parse XML |
| “Document trong database đã trusted.” | Stored XML vẫn có thể từ user ngoài |
| “Không log XML thì không cần monitor.” | Có thể log typed reason/route/trace an toàn |
| “Parser API không hỗ trợ flag thì bỏ qua.” | Mandatory security config cần fail closed |
| “No-DTD giải quyết mọi injection.” | Downstream SQL/XSS/OS/LLM vẫn có ranh giới riêng |
| “XXE fix xong không cần test nữa.” | Nâng library/worker đổi parser có thể tái phát |

## 82. Từ điển thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **XML** | Ngôn ngữ đánh dấu dữ liệu có cấu trúc |
| **DTD** | Document Type Definition, định nghĩa cấu trúc/entities |
| **General entity** | Entity có thể được tham chiếu trong document content |
| **Parameter entity** | Entity phục vụ xử lý DTD |
| **External entity** | Entity tham chiếu nội dung ngoài qua identifier |
| **External DTD** | DTD subset ở tài nguyên ngoài |
| **DOCTYPE** | Khai báo DTD của một XML document |
| **System identifier** | URI/định danh nguồn được khai báo trong XML |
| **Public identifier** | Định danh công khai có thể được resolver ánh xạ |
| **Entity resolver** | Thành phần xử lý yêu cầu tải entity/DTD resource |
| **XXE** | XML External Entity vulnerability |
| **Blind XXE** | Resource interaction không thể hiện trực tiếp trong response |
| **XEE** | XML Entity Expansion, có thể gây CPU/memory DoS |
| **SSRF** | Server-Side Request Forgery |
| **DTD validation** | Validation dựa trên DTD |
| **XML catalog** | Bảng ánh xạ identifier sang resource có kiểm soát |
| **JAXP** | Java API for XML Processing |
| **SAX/StAX** | Streaming/event XML parser APIs |
| **XmlReader** | XML reader API trong .NET |
| **defusedxml** | Thư viện Python cung cấp XML parsing wrappers phòng vệ |
| **lxml/libxml2** | Thư viện/XML engine phổ biến |
| **XInclude** | Cơ chế ghép tài liệu từ nguồn ngoài vào XML |
| **XSLT** | XML stylesheet transformations |
| **XPath/XQuery** | Ngôn ngữ truy vấn dữ liệu XML |
| **XSD** | XML Schema Definition |
| **SAML** | XML-based federated identity assertions/protocol |
| **SOAP** | XML-based messaging protocol |
| **Resolver callback** | Hàm được gọi khi parser cần external resource |
| **No-DTD profile** | Cấu hình parser từ chối DTD |
| **Fail closed** | Không parse nếu không áp được bảo vệ bắt buộc |
| **Least privilege** | Chỉ cấp quyền file/network tối thiểu |
| **Trust boundary** | Ranh giới mức tin cậy/quyền dữ liệu |
| **Side effect** | Tác động bên ngoài parser như mở file, network |
| **Provenance** | Nguồn gốc/lịch sử xử lý dữ liệu |
| **Defense-in-depth** | Nhiều lớp kiểm soát bổ trợ |
| **Regression test** | Test chống tái xuất hiện lỗi |
| **Bounded fixture** | Dữ liệu thử giới hạn kích thước/tác động |

## 83. Ghi nhớ

**Bật external entity** khi xử lý XML từ nguồn chưa tin cậy là một anti-pattern vì nó cho phép **dữ liệu do caller kiểm soát quyết định tài nguyên file/network mà parser sẽ truy cập bằng quyền của server**. Hậu quả có thể là đọc file ngoài quyền, SSRF, rò thông tin qua response/log, network latency và DoS.

Mười nguyên tắc cốt lõi:

1. **Không cần DTD thì cấm DTD.** Không bật external entities để “XML đọc được”.
2. **Tắt cả external general/parameter entities và external DTD.** Đừng chỉ chặn một đường.
3. **Resolver deny-by-default.** Không tải arbitrary URI từ source chưa tin cậy.
4. **Đừng tin một flag hoặc một regex.** Kiểm trên đúng parser/framework/provider và fail closed khi unsupported.
5. **Phân biệt external resolution và internal expansion.** XXE, XEE và các cơ chế XInclude/XSLT/XSD cần controls phù hợp.
6. **Giới hạn quyền và tài nguyên.** Raw/inflated bytes, depth/nodes, CPU/memory/time/concurrency, egress và filesystem ACL giảm blast radius.
7. **Bảo vệ mọi parse boundary.** Worker, queue, SOAP, SAML, converter và stored XML không tự an toàn nhờ gateway.
8. **Chỉ cho legacy ngoại lệ có kiểm toán.** Fixed local catalog, positive quotas, source scope, owner và kế hoạch loại bỏ.
9. **Test bằng fixtures nhỏ có evidence.** Positive XML hợp lệ, DTD nhỏ bị reject và **zero external resolver calls**; không thử secret/host thật.
10. **Kết luận theo tác động thực.** External reference xuất hiện, resolver gọi, tài nguyên đọc và dữ liệu tiết lộ là các mức chứng cứ khác nhau.

**Bất biến quan trọng nhất:** **Một XML document được cung cấp để ứng dụng đọc dữ liệu không được tự trao quyền cho parser truy cập file, gọi HTTP endpoint hay mở rộng tài nguyên tùy ý. Chính sách truy cập tài nguyên phải do ứng dụng sở hữu, được enforce trước/trong quá trình parse, kiểm chứng bằng tests và hạn quyền tại OS/network; mọi dữ liệu sau XML parse vẫn phải được đối xử đúng như input chưa tin cậy ở các interpreter khác.**








