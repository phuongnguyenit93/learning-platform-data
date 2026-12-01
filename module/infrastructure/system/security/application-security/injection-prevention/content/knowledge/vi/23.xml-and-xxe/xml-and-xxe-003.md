# Disable DTD: Vô hiệu hóa DOCTYPE để phòng chống XXE và entity expansion

## 1. Vì sao cần tắt DTD khi xử lý XML không tin cậy?

**XML (Extensible Markup Language)** được dùng trong SOAP, cấu hình, trao đổi dữ liệu doanh nghiệp, tài liệu, feed, ứng dụng tích hợp và nhiều định dạng dựa trên XML. Khi server nhận XML từ HTTP request, upload hoặc hệ thống bên ngoài, nội dung đó có thể chứa không chỉ các phần tử và thuộc tính, mà còn **DOCTYPE** cùng **DTD (Document Type Definition)**.

DTD là cơ chế khai báo cấu trúc và **entities** của tài liệu XML. Ở một số XML parser, việc xử lý DTD có thể dẫn tới đọc tài nguyên từ **filesystem hoặc network** theo địa chỉ do tài liệu khai báo, hoặc mở rộng một lượng lớn entities. Nếu input đến từ nguồn không đáng tin, đây là một ranh giới nguy hiểm: **dữ liệu XML được trao quyền tác động lên bộ phân giải tài nguyên của tiến trình**.

Ví dụ một tài liệu XML bình thường:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ticket>
  <id>T-42</id>
  <status>open</status>
</ticket>
```

Ứng dụng chỉ cần đọc `id` và `status` để xử lý yêu cầu. Nó **không cần DTD** để hoàn thành nghiệp vụ. Vì vậy, nếu parser được cấu hình chấp nhận DTD, ứng dụng đã mở thêm một tập tính năng không cần thiết cho attacker.

**Disable DTD** là cách cấu hình parser để **không cho tài liệu khai báo và/hoặc sử dụng DTD**, ưu tiên **từ chối tài liệu có DOCTYPE** khi hệ thống không có nhu cầu thực tế về DTD. Đây là lớp phòng vệ mạnh trước nhiều biến thể **XML External Entity (XXE)** và **entity expansion denial of service**.

Bài thuộc chương **XML và XXE** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module giới thiệu injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection cùng phương pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong bài này, **sink** là XML parser và những bộ xử lý XML liên quan. Trọng tâm không phải “lọc vài ký tự XML”, mà là **không cấp quyền cho DOCTYPE/DTD khi ứng dụng không cần tính năng đó**.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Giải thích DTD, DOCTYPE, general entities, parameter entities, internal/external subsets.
2. Phân biệt **từ chối DTD** với **chỉ tắt external entity resolution** và với **tắt network**.
3. Nhận diện XXE, truy cập file, SSRF, entity expansion DoS và những bề mặt XML parser thứ hai.
4. Cấu hình parser an toàn trong **Java DOM/SAX/StAX**, **Python defusedxml** và **.NET XmlReader**.
5. Hiểu giới hạn của `resolve_entities=False`, `no_network=True`, `XmlResolver=null` và các cờ bảo mật khác khi sử dụng đơn lẻ.
6. Thiết kế XML API theo **fail-closed**, giới hạn kích thước/tài nguyên, và không cấp network/filesystem không cần thiết cho process.
7. Viết test với DOCTYPE, external/internal entities và các bước Schema/XSLT để chứng minh chính sách thực sự được cưỡng chế.

## 2. DTD và DOCTYPE là gì?

Một tài liệu XML có thể khai báo **Document Type Definition** thông qua `<!DOCTYPE ...>`:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ELEMENT ticket (id, status)>
  <!ELEMENT id (#PCDATA)>
  <!ELEMENT status (#PCDATA)>
]>
<ticket>
  <id>T-42</id>
  <status>open</status>
</ticket>
```

DTD có thể mô tả tên phần tử, nội dung hợp lệ, attributes và entities. Phần trong cặp dấu ngoặc vuông là **internal subset** nằm ngay trong tài liệu. Một DOCTYPE cũng có thể tham chiếu **external subset** ở một tài nguyên riêng.

Những khái niệm cần tách biệt:

| Thuật ngữ | Vai trò | Liên quan bảo mật |
| --- | --- | --- |
| **DOCTYPE** | Khai báo loại tài liệu và vị trí DTD | Dấu hiệu ứng dụng nên từ chối nếu không cần DTD |
| **DTD internal subset** | Các khai báo nằm trong XML | Có thể chứa entity declarations và gây mở rộng quá mức |
| **DTD external subset** | Khai báo được lấy từ URI bên ngoài | Có thể dẫn tới truy cập file/network nếu resolver cho phép |
| **General entity** | Entity được tham chiếu trong nội dung XML | Có thể nội suy text, hoặc dữ liệu ngoài nếu là external entity |
| **Parameter entity** | Entity dùng trong phạm vi DTD | Có thể tham gia xử lý DTD và các chuỗi khai báo phức tạp |
| **Predefined entities** | Các entity XML dựng sẵn như `&amp;`, `&lt;` | Không cần DTD tự khai báo để hoạt động |
| **Numeric character reference** | Ví dụ `&#65;` hoặc `&#x41;` | Cơ chế ký tự XML, khác custom DTD entity |
| **Entity resolver** | Thành phần ánh xạ external identifier tới tài nguyên | Nếu có quyền quá rộng có thể chạm network/filesystem |

**Tắt DTD không đồng nghĩa cấm mọi XML entity cú pháp.** XML cơ bản vẫn cần những ký tự escape hợp lệ như `&amp;`, `&lt;` và character references. Mục tiêu là **không cho tài liệu input định nghĩa các entities mới hoặc yêu cầu parser đọc DTD** khi nghiệp vụ không cần.

### 2.1. Internal DTD có thể chứa entity

Ví dụ vô hại minh họa khái niệm:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY display "High priority">
]>
<ticket>
  <summary>&display;</summary>
</ticket>
```

Nếu parser hỗ trợ xử lý internal DTD và entity expansion, `&display;` có thể trở thành text `High priority`. Với các khai báo tham chiếu lẫn nhau hoặc lặp lại nhiều lần, entity expansion có thể tiêu tốn CPU/bộ nhớ. Điều này **không cần external URL**.

Vì vậy, chỉ cấu hình “không truy cập Internet” **không chặn được mọi DoS từ DTD nội bộ**.

### 2.2. External subset và external entity

DOCTYPE có thể trỏ đến một tài nguyên được khai báo qua `SYSTEM` hoặc `PUBLIC`:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket SYSTEM "file:///tmp/xxe-test.dtd">
<ticket>
  <id>T-42</id>
</ticket>
```

Đây chỉ là **mẫu thử trong môi trường cô lập**, dùng đường dẫn file giả định ở thư mục test. Nếu parser được phép đọc external DTD, nó có thể truy xuất tệp được khai báo. Tài liệu XML từ client không nên được quyền quyết định tài nguyên đó có được đọc hay không.

External general entity có thể được khai báo trong internal subset:

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY demo SYSTEM "file:///tmp/xxe-canary.txt">
]>
<ticket>
  <summary>&demo;</summary>
</ticket>
```

Nếu parser xử lý khai báo và resolve external entity, một giá trị trong XML có thể được lấy từ một file thay vì đến từ request. Trong hệ thống thật, rủi ro là **đọc file ngoài ý định, gửi request tới endpoint nội bộ hoặc để lộ dữ liệu qua kết quả/exception/log**.

Không cần thử đọc tài nguyên nhạy cảm thật: test bảo mật có thể tạo một file canary trong thư mục tạm thuộc quyền bộ test để xem parser có từ chối tài liệu ngay từ DOCTYPE hay không.

## 3. Những rủi ro mà Disable DTD nhằm giảm

### 3.1. XXE và truy cập file không mong muốn

Một XML parser có external entity resolver có thể truy xuất tài nguyên file theo một URI được khai báo trong XML. Nếu tài liệu do client kiểm soát và parser chạy bằng service account có quyền đọc nhiều file hơn client, ranh giới **ủy quyền đối với file** bị phá vỡ.

Kết quả không nhất thiết xuất trực tiếp: dữ liệu có thể xuất hiện ở response, báo cáo, exception, output của bước chuyển đổi hoặc log.

### 3.2. XXE và Server-Side Request Forgery (SSRF)

External DTD/entity references có thể dùng URI có scheme mạng. Nếu parser được cấp network egress, một tài liệu không đáng tin có thể khiến backend tạo request ngoài luồng nghiệp vụ.

Một yêu cầu parse XML **không phải ủy quyền** để quét hoặc truy cập các dịch vụ nội bộ. Chặn DTD giúp loại bỏ một đường tạo request, còn **network isolation/egress policy** vẫn cần để giảm tác động của các lỗ hổng khác.

### 3.3. Entity expansion DoS

DTD nội bộ có thể định nghĩa entities theo chuỗi tham chiếu và khiến quá trình expansion tạo text lớn hơn nhiều so với input. Một số kiểu lạm dụng entity expansion thường được gọi là **Billion Laughs** hoặc **quadratic blowup**.

Ở đây không cần thực thi lệnh hệ điều hành và không cần external file. Nếu parser nhận DTD, giải quyết những entity đó có thể tiêu tốn tài nguyên đáng kể. **Disable DOCTYPE** giảm bề mặt nguy cơ này; giới hạn bytes, độ sâu XML và CPU/RAM vẫn cần vì không phải mọi XML DoS đều dựa vào DTD.

### 3.4. Lỗi logic và dữ liệu không được phép

Nếu tài liệu XML được phép khai báo entities mới, nội dung một field có thể được quyết định bởi nguồn ngoài hoặc biến đổi trong quá trình parse. Điều đó có thể làm validation ở tầng ứng dụng không đồng nhất với dữ liệu thực tế mà parser chuyển lên.

Một tài liệu XML có giá trị `<tenantId>...` hợp lệ về mặt cú pháp **không tự có quyền** thực hiện hành động với tenant đó. Disable DTD là kiểm soát parser, không thay thế authorization.

### Ma trận tác động

| Rủi ro | Vai trò của DTD | Phòng vệ chính |
| --- | --- | --- |
| Đọc file qua external entity | DTD khai báo external reference | Từ chối DOCTYPE/DTD; cấm external resolution |
| SSRF qua XML parser | DTD khai báo URI tài nguyên ngoài | Từ chối DTD; deny network egress |
| Entity expansion DoS | Internal entity definitions | Từ chối DTD, đặt parser/resource limits |
| Lộ dữ liệu qua lỗi/log | Parser hoặc pipeline có quyền đọc dữ liệu | Giảm quyền parser, không log nội dung nhạy cảm |
| XML parser khác đọc lại dữ liệu | Chính sách parser không đồng nhất | Áp dụng an toàn ở **mọi** parser/sink |
| Path/file ngoài quyền | Parser hoặc nghiệp vụ truy cập sai tài nguyên | Authorization và filesystem isolation |
| XPath injection | Input bị ghép thành XPath source | Parameterization/allowlist XPath, độc lập với DTD |
| XSLT injection | Template transform hoặc external document lookup | Trusted stylesheets và chính sách external access riêng |

## 4. Disable DTD khác gì với chỉ tắt external entities?

Đây là phần quan trọng nhất của bài.

**Cấp độ A — Từ chối mọi DOCTYPE (ưu tiên nếu không cần DTD).**

Nếu XML payload có `<!DOCTYPE ...>`, parser báo lỗi và ứng dụng không tiếp tục xử lý tài liệu. Nhờ vậy internal và external DTD đều không được sử dụng trong luồng nghiệp vụ.

**Cấp độ B — Không resolve external entities nhưng vẫn chấp nhận DOCTYPE.**

Parser có thể không đọc file hoặc mạng từ `SYSTEM` references, nhưng vẫn có thể phân tích internal subset hoặc entity declarations. Tùy parser/configuration, các rủi ro như entity expansion hoặc nội dung biến đổi vẫn cần kiểm soát.

**Cấp độ C — Chỉ tắt network hoặc thiết lập resolver từ chối URL ngoài.**

Có thể chặn truy cập HTTP nhưng còn khả năng file access hoặc internal entity expansion. Đây không phải thay thế cho cấm DTD.

**Cấp độ D — Chỉ giới hạn entity expansion.**

Một parser có budget để tránh DoS vẫn có thể tải tài nguyên không được phép nếu external resolution được bật. Giới hạn độ dài/kích thước không phải chính sách truy cập file/network.

| Chính sách | Internal DTD | External DTD/entity | Ý nghĩa |
| --- | --- | --- | --- |
| **Reject DOCTYPE** | Bị từ chối | Bị từ chối cùng tài liệu | Phù hợp khi ứng dụng không cần DTD |
| **Disable external entities** | Có thể còn | External references bị chặn theo cấu hình | Không đủ nếu muốn cấm mọi DTD |
| **No network** | Có thể còn | Network bị chặn, file chưa chắc | Lớp giảm tác động, không phải parser policy |
| **Entity expansion limit** | Có thể còn với ngân sách | Chưa chắc bị chặn | Chủ yếu giới hạn tài nguyên |
| **Parser default** | Phụ thuộc runtime | Phụ thuộc parser/phiên bản | Không dựa vào mặc định khi nhận XML ngoài |

**Quy tắc:** nếu nghiệp vụ không cần DTD, chọn **reject DOCTYPE** làm ràng buộc cụ thể và kiểm thử bằng XML có cả internal lẫn external subset. Không chỉ tìm xem “có thực hiện request mạng không”.

## 5. Mô hình dữ liệu và điểm tin cậy trong XML pipeline

```mermaid
flowchart TD
    A["Request/upload/XML từ đối tác"] --> B["Kiểm tra auth, size, content type"]
    B --> C["XML parser có policy từ chối DOCTYPE"]
    C --> D{"Có DTD hoặc XML sai policy?"}
    D -->|"Có"| E["Từ chối và ghi log tối thiểu"]
    D -->|"Không"| F["DOM/SAX/stream events"]
    F --> G["Schema/semantic validation có giới hạn"]
    G --> H["Kiểm tra tenant/owner/action"]
    H --> I["Xử lý nghiệp vụ"]
    I --> J["Output encode/serialize theo sink"]
    K["Network/FS isolation và parser limits"] --> C
    K --> G
```

Bất biến nên kiểm chứng:

1. **Trước khi parse:** giới hạn input và xác thực người gửi/tính hợp lệ loại request.
2. **Khi parse:** parser không chấp nhận DOCTYPE; không có resolver được cấp quyền đọc file/network tự do.
3. **Khi validate:** schema hoặc stylesheet đáng tin không tải tài nguyên ngoài ngoài chính sách.
4. **Khi xử lý:** giá trị trong XML chỉ là dữ liệu, không tự cấp quyền truy cập hoặc lệnh.
5. **Khi phát output:** không trả secret hoặc raw parser diagnostics ra ngoài; encode theo HTML/SQL/shell/JSON sink.
6. **Khi vận hành:** timeout, RAM/CPU quota, log size và concurrency được quản lý.

Cấm DTD là một phần của **defense in depth**, không phải lời hứa rằng mọi bước xử lý XML khác đều vô hại.

## 6. Java DOM: chặn DOCTYPE tại `DocumentBuilderFactory`

Java dùng JAXP để cung cấp nhiều API XML. Với **DOM**, `DocumentBuilderFactory` chịu trách nhiệm cấu hình parser. Một mẫu bảo vệ mạnh khi sử dụng JAXP provider hỗ trợ tính năng Xerces:

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

public final class SecureDomXml {
    private SecureDomXml() {}

    public static Document parse(String xml) throws Exception {
        if (xml == null || xml.length() > 200_000) {
            throw new IllegalArgumentException("XML size outside policy");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);

        // Quy tắc chính: từ chối mọi khai báo DOCTYPE.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Defense in depth cho các provider hỗ trợ features này.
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

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // JAXP external access restrictions, nếu provider hỗ trợ.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(new InputSource(new StringReader(xml)));
    }
}
```

**Giải thích và phạm vi:**

- `disallow-doctype-decl=true` là **yêu cầu từ chối DOCTYPE** trên các parser hỗ trợ feature URI đó. Đây là tính năng thường gặp ở Xerces, **không phải mọi JAXP provider đều hỗ trợ**.
- `external-general-entities=false` và `external-parameter-entities=false` là lớp giảm rủi ro external entity nếu cấu hình engine thay đổi.
- `load-external-dtd=false` ngăn một đường nạp DTD ngoài trong những parser hỗ trợ.
- `FEATURE_SECURE_PROCESSING` yêu cầu các giới hạn xử lý bảo mật theo khả năng implementation; **không thay thế từ chối DOCTYPE**.
- `setXIncludeAware(false)` giảm một bề mặt include khác nếu ứng dụng không cần XInclude.
- `setExpandEntityReferences(false)` **không phải phương án chống XXE độc lập**; nó không chứng minh parser không đọc DTD hoặc resource ngoài.
- `ACCESS_EXTERNAL_DTD=""` và `ACCESS_EXTERNAL_SCHEMA=""` yêu cầu hạn chế protocol truy cập DTD/schema ngoài ở các JAXP providers tương thích.

Mẫu này cố tình **không nuốt exception khi cài đặt feature/attribute**. Nếu provider không hỗ trợ một cờ bắt buộc, việc cấu hình thất bại và request không được parse là lựa chọn **fail-closed**. Trong sản phẩm thật, hãy chọn/kiểm thử provider hỗ trợ policy mong muốn, thay vì âm thầm bỏ qua lỗi rồi chạy parser với mặc định.

### 6.1. Vì sao không chỉ làm `setExpandEntityReferences(false)`?

Một số người đọc tên API rồi cho rằng “không expand entities” nghĩa là đã chống mọi XXE. Nhưng ở các implementation khác nhau, parser vẫn có thể **xử lý DTD hoặc truy cập tài nguyên ngoài** trong quá trình parse dù cách DOM biểu diễn entity references thay đổi.

Vì vậy, mục tiêu chính là **không cho DTD tồn tại trong input** nếu nghiệp vụ không cần. Các cờ giảm external entity là lớp bổ sung, không phải bằng chứng thay thế.

### 6.2. Kiểm tra provider và phiên bản

JAXP là một API, còn engine cụ thể có thể do JDK, dependency hoặc framework quyết định. Khi dùng nhiều runtime, cần:

1. Xác minh provider thật sự được chọn.
2. Đọc tài liệu cấu hình đúng provider/phiên bản.
3. Đảm bảo tất cả cờ cần thiết được nhận; **lỗi cấu hình phải làm hệ thống không xử lý XML**.
4. Chạy test DOM có DOCTYPE nội bộ và bên ngoài.
5. Kiểm tra dependency overrides có thể thay provider không.
6. Kiểm tra lại khi nâng JDK, thư viện XML hoặc framework.
7. Không dùng cùng một global factory rồi thay đổi policy theo từng request không tin cậy.

Một secure factory được khởi tạo nhất quán giúp tránh tình huống một code path giữ lại parser không an toàn.

## 7. Java SAX: cấu hình riêng cho `SAXParserFactory`

SAX xử lý XML theo luồng sự kiện thay vì dựng toàn bộ cây DOM. **Việc dùng SAX không tự tắt DTD**.

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SecureSaxXml {
    private SecureSaxXml() {}

    public static void parse(String xml) throws Exception {
        if (xml == null || xml.length() > 200_000) {
            throw new IllegalArgumentException("XML size outside policy");
        }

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
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setXIncludeAware(false);

        XMLReader reader = factory.newSAXParser().getXMLReader();

        // Lớp từ chối external resource nếu parser hỏi tới resolver.
        reader.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External entity is prohibited");
        });

        reader.setContentHandler(new DefaultHandler());
        reader.parse(new InputSource(new StringReader(xml)));
    }
}
```

Ở ví dụ trên, `disallow-doctype-decl` mới là cơ chế chính để từ chối DOCTYPE. `EntityResolver` từ chối external lookup là lớp phụ, không ngăn **internal DTD declarations** nếu parser cho chúng vào. Nếu ứng dụng có resolver tùy biến, không được dùng một hàm **fetch URL tùy ý** làm resolver cho XML bên ngoài.

Những cờ URI kiểu Apache/Xerces cũng có thể không được nhận bởi provider khác; **không catch rồi tiếp tục parse** nếu không bảo đảm chính sách.

### 7.1. SAX có thể giảm nhu cầu RAM nhưng không tự hết DoS

SAX hỗ trợ stream events, giúp ứng dụng không phải giữ toàn bộ DOM. Tuy nhiên, handler có thể:
- Tích lũy string rất dài.
- Tạo object/DB writes quá nhiều.
- Chấp nhận XML quá sâu hoặc quá nhiều phần tử.
- Gọi dịch vụ phụ cho từng event.
- Xử lý quá chậm trước một input lớn.

Cần giới hạn bytes, depth, number of elements, text length và thời gian xử lý. **Parser stream không thay thế resource budgeting**.

## 8. Java StAX: `SUPPORT_DTD=false` và điểm cần kiểm thử

StAX dùng `XMLInputFactory` để tạo stream reader:

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class SecureStaxXml {
    private SecureStaxXml() {}

    public static void parse(String xml) throws Exception {
        if (xml == null || xml.length() > 200_000) {
            throw new IllegalArgumentException("XML size outside policy");
        }

        XMLInputFactory factory = XMLInputFactory.newFactory();

        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
        );
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

        XMLStreamReader reader =
            factory.createXMLStreamReader(new StringReader(xml));

        try {
            while (reader.hasNext()) {
                int event = reader.next();
                if (event == XMLStreamConstants.DTD) {
                    throw new XMLStreamException("DOCTYPE is forbidden");
                }
                // Chỉ xử lý các event cần thiết theo schema.
            }
        } finally {
            reader.close();
        }
    }
}
```

**Khác biệt quan trọng:** tùy StAX provider, `SUPPORT_DTD=false` có thể làm parser **không xử lý DTD**, nhưng một tài liệu có DOCTYPE có thể được **từ chối**, **bỏ qua** hoặc được thể hiện bằng event khác theo implementation. Kiểm tra sự kiện `DTD` là defense in depth, **không chứng minh** mọi provider sẽ phát event nếu DOCTYPE đã bị bỏ qua.

Nếu hợp đồng ứng dụng yêu cầu **“mọi XML có DOCTYPE phải bị từ chối”**, hãy sử dụng parser/provider thực sự có cơ chế từ chối DOCTYPE và **negative tests chứng minh hành vi**. Không khẳng định “đã set `SUPPORT_DTD=false` nên chắc chắn parse sẽ throw” trên mọi StAX implementation.

Một số provider không hỗ trợ property `ACCESS_EXTERNAL_DTD` hoặc có giới hạn khác nhau. Lỗi set property phải làm cấu hình thất bại; hoặc chọn provider khác đã được kiểm chứng. Không tự xóa `<!DOCTYPE` bằng regex trước khi đưa dữ liệu vào StAX.

### 8.1. Tắt feature và từ chối syntax là hai chính sách khác nhau

Trong tài liệu kỹ thuật, từ “disable DTD” đôi khi được dùng cho hai kết quả:
- Parser **không xử lý DTD** nhưng vẫn chấp nhận tài liệu có DOCTYPE.
- Parser **reject tài liệu có DOCTYPE**.

Đối với endpoint không có lý do nhận DTD, lựa chọn thứ hai **dễ xác minh và ít nhập nhằng** hơn. Unit/integration tests nên yêu cầu trả lỗi rõ ràng khi có DOCTYPE, không chỉ xác nhận external file không bị đọc.

## 9. Python: dùng `defusedxml` để từ chối DTD

Python có một số XML parser khác nhau. **Không nên coi tất cả thư viện đều có cùng default**, hoặc cho rằng parser không mở network thì tự an toàn trước mọi entity expansion.

Với XML chưa tin cậy và nhu cầu xử lý đơn giản, gói **`defusedxml`** có API phù hợp để chủ động cấm DTD/entities:

```python
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 200_000

def parse_untrusted_ticket(raw: object) -> tuple[str, str]:
    if type(raw) is not bytes or len(raw) > MAX_XML_BYTES:
        raise ValueError("Invalid XML input size")

    try:
        root = fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("XML document rejected") from exc

    if root.tag != "ticket":
        raise ValueError("Unexpected root element")

    identifier = root.findtext("id")
    status = root.findtext("status")

    if identifier is None or status is None:
        raise ValueError("Missing required field")
    if not identifier.startswith("T-") or len(identifier) > 40:
        raise ValueError("Invalid ticket ID")
    if status not in {"open", "closed"}:
        raise ValueError("Invalid ticket status")

    return identifier, status
```

Điểm đáng chú ý:

- `forbid_dtd=True` yêu cầu từ chối tài liệu khai báo DTD, thay vì chỉ không mở entity ngoài.
- `forbid_entities=True` và `forbid_external=True` thể hiện chính sách cấm entity declarations và external references.
- Kiểm tra input byte size **trước** parse.
- Sau parse, ứng dụng tiếp tục kiểm tra root, trường, kiểu dữ liệu và giá trị; parser có cấu hình đúng **không thay thế schema/semantic validation**.
- Ví dụ chỉ nhận root và hai field; production còn cần kiểm tra namespace, thuộc tính thừa, số lượng phần tử, cấu trúc lặp và khoảng trắng theo hợp đồng XML API.

**Lưu ý:** `defusedxml` là dependency cần được quản lý phiên bản và test. Ví dụ tập trung vào chống DTD/XXE và input size, chưa thực thi đầy đủ giới hạn CPU, RAM, depth hoặc quyền xử lý ticket.

### 9.1. Vì sao không chỉ dùng `xml.etree.ElementTree` mặc định?

Các API Python có **khác biệt về external entities, khai báo entities và giới hạn tài nguyên** giữa thư viện/phiên bản. `ElementTree` trong thư viện chuẩn không có cùng giao diện chính sách `forbid_dtd=True` như `defusedxml`. Không nên kết luận “thư viện tôi test không đọc `file://` nên chắc chắn từ chối DTD”.

Nếu ứng dụng yêu cầu **không chấp nhận DOCTYPE**, dùng API có khả năng cưỡng chế và test điều kiện đó. Cũng không nên tự làm:

```python
# KHÔNG NÊN: lọc một chuỗi để giả vờ tắt DTD.
if b"<!DOCTYPE" in raw_xml:
    raise ValueError("Forbidden")
```

Một phép tìm bytes có thể bị ảnh hưởng bởi encoding, cấu trúc XML và ranh giới parser; nó không thay thế một XML parser được cấu hình đúng. **Quyền giải thích XML phải nằm trong bộ phân tích XML an toàn**, không dựa vào prefilter thủ công.

## 10. Python lxml/libxml2: không nhầm “không resolve” với “cấm DTD”

`lxml` dựa trên `libxml2` và hỗ trợ nhiều lựa chọn parser. Một cấu hình giới hạn external resolution thường thấy:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(xml_bytes, parser=parser)
```

Nhưng cần phân biệt:

- `resolve_entities=False` yêu cầu không thay entity references bằng nội dung đã mở rộng theo cơ chế parser, **không có nghĩa DOCTYPE luôn bị từ chối**.
- `load_dtd=False` không chủ động tải external DTD theo cách thông thường, nhưng không phải một policy “mọi DOCTYPE đều báo lỗi”.
- `no_network=True` giới hạn network access của parser, **không phải lời bảo đảm không có mọi truy cập local file trong mọi cấu hình**.
- `huge_tree=False` không mở chế độ bỏ các giới hạn bảo vệ của libxml2, nhưng không thay thế quota CPU/RAM/bytes.
- Hành vi và default của `lxml` có thể đổi theo version, XML parsing flags và API khác như XSLT/schema.

Nếu API phải **cấm DOCTYPE**, không nên lấy cấu hình ở trên rồi tuyên bố đã đạt yêu cầu chỉ vì test external entity không được expand. Hãy sử dụng một parser/API có cơ chế từ chối DTD được hỗ trợ và test, hoặc chuyển sang một thư viện từ chối DTD cho đầu vào này. Không dùng parse một lần với DTD rồi mới kiểm tra `root.getroottree().docinfo.doctype` để tuyên bố không có side effect: **parser có thể đã xử lý một phần DTD trước khi kiểm tra**.

### 10.1. Lưu ý khi dùng XSLT hoặc XPath sau parse

Cấm DTD ở đầu vào giúp chặn một đường XXE. Nhưng nếu ứng dụng tiếp tục:
- Biên dịch một **XSLT stylesheet từ người dùng**.
- Cho phép XSLT gọi `document()` hoặc mở tài nguyên ngoài.
- Dựng XPath bằng string concatenation từ input.
- Nạp XML thứ hai trong một helper.

thì đó là **những sink khác cần chính sách riêng**. XPath injection cần selector allowlist/variable binding, còn XSLT resource access cần hạn chế stylesheet và quyền đọc file/network.

## 11. .NET: `XmlReaderSettings.DtdProcessing = Prohibit`

Trong .NET, `XmlReader` cung cấp cấu hình rõ ràng để xử lý DTD. Nếu ứng dụng không cần DTD, chọn **`DtdProcessing.Prohibit`**:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SecureXml
{
    public static XmlDocument ParseTicket(string xml)
    {
        if (xml is null || xml.Length > 200_000)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 200_000,
            IgnoreComments = true,
            IgnoreProcessingInstructions = true
        };

        using var textReader = new StringReader(xml);
        using var reader = XmlReader.Create(textReader, settings);

        var document = new XmlDocument
        {
            XmlResolver = null
        };
        document.Load(reader);
        return document;
    }
}
```

Các điểm bảo vệ:

1. `DtdProcessing.Prohibit`: **từ chối DOCTYPE** thay vì âm thầm bỏ qua.
2. `XmlResolver = null`: ngăn parser sử dụng resolver mặc định cho nguồn XML ngoài trong ngữ cảnh này.
3. `MaxCharactersInDocument`: đặt một giới hạn tổng số ký tự tài liệu để giảm rủi ro tài nguyên.
4. `XmlDocument.Load(reader)`: DOM được dựng qua **XmlReader đã cấu hình an toàn**.
5. Không nhận đường dẫn file trực tiếp từ request để truyền vào `Load(...)` hoặc API tương đương.

**Phân biệt các enum:**
- `DtdProcessing.Prohibit`: không chấp nhận DTD; phù hợp khi nghiệp vụ không cần.
- `DtdProcessing.Ignore`: không xử lý DTD nhưng **có thể chấp nhận tài liệu chứa DOCTYPE** theo hành vi parser.
- `DtdProcessing.Parse`: cho phép xử lý DTD, cần chính sách và giới hạn bổ sung rất chặt nếu được dùng.

Không giả định mọi API XML cũ, `XmlTextReader` hoặc thư viện dùng `XmlDocument` trực tiếp có cùng defaults như đoạn `XmlReaderSettings` trên. Chính sách phải được áp dụng tại **điểm parse thực tế**, kèm test.

### 11.1. `XmlResolver=null` không thay thế `Prohibit`

`XmlResolver=null` hữu ích để ngăn truy cập tài nguyên ngoài, nhưng **DTD nội bộ** vẫn có thể được xử lý nếu `DtdProcessing.Parse` được chọn. DoS qua expansion nội bộ có thể còn tồn tại. Vì thế khi không cần DTD, đặt **Prohibit** làm ranh giới chính.

### 11.2. ASP.NET upload XML

Một endpoint ASP.NET nhận XML file cần thêm:
- Content length/stream size limit trước parse.
- Authentication và quyền upload.
- Validate schema, root/namespace và field hợp lệ.
- Không cho path/URI trong XML tự quyết định file/network access.
- Không log toàn bộ XML hay exception có dữ liệu riêng.
- Quota số lượng request và CPU/RAM xử lý.

**Disable DTD là parser policy, không phải toàn bộ upload policy.**

## 12. Go `encoding/xml` và các parser khác: đừng suy ra cùng API

Go có package `encoding/xml` cho XML. Nó **không cung cấp cơ chế DTD expansion giống các XML parsers đầy đủ**, và các declaration như `<!DOCTYPE ...>` có thể được biểu diễn qua token directive. Nếu hợp đồng cần **từ chối sự xuất hiện của DOCTYPE**, không nên chỉ suy từ việc parser không giải quyết external entities.

Một thiết kế nghiêm có thể đọc token, chủ động từ chối **directive không nằm trong grammar được phép**, rồi chỉ xử lý những XML tokens cần thiết. Ví dụ định hướng:

```go
package securexml

import (
    "bytes"
    "encoding/xml"
    "errors"
    "io"
)

func ParseStrict(input []byte) error {
    if len(input) == 0 || len(input) > 200_000 {
        return errors.New("XML size outside policy")
    }

    decoder := xml.NewDecoder(bytes.NewReader(input))
    decoder.Strict = true

    for {
        tok, err := decoder.Token()
        if errors.Is(err, io.EOF) {
            return nil
        }
        if err != nil {
            return errors.New("Invalid XML")
        }
        switch tok.(type) {
        case xml.Directive:
            // Policy rất hẹp: từ chối mọi directive,
            // trong đó có DOCTYPE.
            return errors.New("XML directive forbidden")
        }
        // Giới hạn depth/element count/text và validate schema ở đây.
    }
}
```

Đoạn trên chỉ minh họa **một chính sách từ chối directives theo token**, không phải toàn bộ XML schema validator. Nó cần được test với parser thực tế, XML có DOCTYPE, comments và XML declaration. Việc từ chối **mọi directive** có thể nghiêm hơn “cấm DTD” và cần được ghi vào hợp đồng API. Một số ứng dụng cần processing instructions, namespace, attributes; quy tắc phải được định nghĩa rõ.

**Không copy cờ của Java sang Go** hoặc giả định mọi parser JavaScript/Node.js/PHP giống JAXP. Hãy dùng API bảo mật thực sự được thư viện/phiên bản hỗ trợ và test.

## 13. Những lớp XML khác: Schema, XSLT, XInclude và parser thứ hai

Một hệ thống không chỉ “parse XML một lần”. XML có thể tiếp tục đi qua:
- Schema validation (XSD).
- XSLT transformation.
- XML Signature/SAML processing.
- SOAP envelope/deserialization.
- XPath extraction.
- XML include và template engines.
- Parser của một thư viện import/export hoặc trình xử lý tài liệu.

Nếu mỗi bước tạo **một parser mới với default khác nhau**, một tài liệu có thể vượt qua kiểm tra ban đầu rồi được xử lý với quyền rộng hơn ở bước sau.

### 13.1. XML Schema (XSD) không phải DTD, nhưng có truy cập ngoài

XML Schema thường có các tham chiếu `xs:include` hoặc `xs:import`. Đây **không phải DOCTYPE**, nên việc tắt DTD ở XML input **không tự hạn chế mọi external schema lookup**.

Nếu schema do server quản lý, nên dùng một bản XSD **đáng tin, đã kiểm tra dependencies**, không tải schema từ `xsi:schemaLocation` do XML ngoài chỉ định.

Ví dụ Java JAXP:

```java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.transform.stream.StreamSource;
import java.io.File;

SchemaFactory schemaFactory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);
schemaFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Schema phải nằm tại đường dẫn cố định, do deployment đáng tin quản lý.
// Nếu schema cần include/import, phải thiết kế resolver allowlist rõ ràng.
Schema schema = schemaFactory.newSchema(
    new StreamSource(new File("/srv/app/schemas/ticket.xsd"))
);
```

Khi dùng `Validator` hoặc API validation ở bước khác, cần kiểm tra các property và resource resolver liên quan. Cấu hình này có thể chặn includes/imports hợp lệ của XSD nếu chúng cần external resources; hãy giải quyết bằng **schema packaging/resolver đáng tin có allowlist**, không mở toàn bộ network.

### 13.2. XSLT: stylesheet là một chương trình xử lý tài liệu

Một stylesheet XSLT có thể có khả năng nạp tài liệu, import/include stylesheet hoặc dùng extensions, tùy engine. Không cho user tự cung cấp XSLT source rồi mặc định an toàn vì XML input đã bị cấm DTD.

Ví dụ một phần cấu hình Java:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.TransformerFactory;

TransformerFactory transformerFactory =
    TransformerFactory.newInstance();
transformerFactory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
    true
);
transformerFactory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_DTD, ""
);
transformerFactory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
);
```

Phải kết hợp với **stylesheet do server kiểm soát**, extension restrictions, quyền filesystem/network và test. Provider có thể không hỗ trợ một property; không bỏ qua lỗi rồi tiếp tục xử lý input không tin cậy.

### 13.3. XInclude

**XInclude** là cơ chế XML include khác DTD. Nếu một parser/processing pipeline bật XInclude, tài liệu có thể chỉ định tài nguyên cần kết hợp theo cơ chế đó. Vì vậy trong những ứng dụng không cần include, hãy **tắt XInclude** và kiểm tra các thư viện phía sau không xử lý lại theo cấu hình khác.

### 13.4. XPath injection là vấn đề riêng

Một XML document không có DTD vẫn có thể được tìm kiếm bằng XPath expression do ứng dụng tạo sai:

```java
// KHÔNG NÊN: tạo XPath source từ giá trị người dùng bằng nối chuỗi.
String xpath = "//ticket[id='" + userInput + "']";
```

Nếu input được nội suy vào XPath syntax, vẫn có thể xảy ra **XPath injection**. Disable DTD chỉ bảo vệ **XML parser**, không thay thế XPath variable binding/selector allowlist và authorization.

### 13.5. XML Signature và nội dung đã ký

Một tài liệu XML có chữ ký số không mặc nhiên an toàn để parse tùy ý. Hệ thống còn phải kiểm tra trust chain, đúng thành phần được ký, thuật toán/chính sách và tránh các nhầm lẫn về node selection. DTD disable không thay thế **signature validation** hoặc kiểm soát dữ liệu được ủy quyền.

## 14. Cấm DTD có thể làm hỏng tài liệu hợp lệ: thiết kế migration

Một số định dạng XML đời cũ thực sự dùng DTD để:
- Khai báo entity tùy chỉnh.
- Cung cấp default attributes.
- Ràng buộc cấu trúc phần tử.
- Phục vụ mục đích tương thích với quy trình cũ.

Nếu một API đã chấp nhận chúng từ trước, bật chế độ **reject DOCTYPE** có thể khiến tài liệu cũ bị từ chối. Đây là **thay đổi giao thức có chủ đích**, không phải lý do để âm thầm tắt chính sách.

Cách xử lý phù hợp:

1. **Kiểm kê nguồn XML:** đối tác nào gửi DOCTYPE, cần khai báo nào, có phụ thuộc external DTD không?
2. **Đánh giá nhu cầu:** nhiều hệ thống hiện đại có thể bỏ DTD mà vẫn giữ các trường dữ liệu cần thiết.
3. **Chuyển schema:** dùng XSD do server quản lý hoặc hợp đồng JSON/schema phù hợp.
4. **Chuẩn hóa đầu vào:** yêu cầu đối tác gửi XML không chứa DTD.
5. **Kiểm thử tương thích:** xem liệu việc bỏ DTD làm đổi default values hoặc entity content không.
6. **Phân biệt client lỗi và security policy:** trả thông báo ngắn gọn “DOCTYPE is not allowed”.
7. **Đặt giới hạn:** có migration deadline, telemetry về tỷ lệ tài liệu bị từ chối.
8. **Không tạo bypass:** không để một endpoint/worker “legacy” bí mật parse cùng input bằng cấu hình mặc định.
9. **Chỉ khi không thể bỏ DTD:** cô lập pipeline riêng, allowlist DTD cục bộ, resolver không network/file tùy ý, limits và quyền tối thiểu; ghi nhận exception security.

**Không dùng validate XML “DTD-free” rồi đưa original XML có DTD cho một consumer khác**. Bước tiêu thụ cuối vẫn phải nhận chính dữ liệu đã được xét policy.

### Nếu buộc phải hỗ trợ DTD

Trường hợp ngoại lệ phải nêu rõ:
- Ai được gửi tài liệu và nguồn nào đã xác thực?
- DTD cụ thể nào được phép, nằm ở đâu?
- Resolver có chỉ đọc một số DTD đã đóng gói và có integrity không?
- Có cấm user khai báo external entity tùy ý không?
- Giới hạn entity expansion/CPU/RAM đã được cưỡng chế chưa?
- Có một parser với mức quyền OS/FS/network riêng không?
- Ai chịu trách nhiệm test, audit và loại bỏ ngoại lệ?

**“Tôi cần DTD” không có nghĩa “tôi phải cho phép tải mọi URI trong DTD”.** Nhưng nếu không có yêu cầu rõ ràng, **cấm toàn bộ DOCTYPE** đơn giản và mạnh hơn nhiều.

## 15. Fail-closed: lỗi cấu hình parser không được bị bỏ qua

Một anti-pattern trong Java:

```java
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // KHÔNG AN TOÀN: vẫn parse với provider chưa được cấu hình.
}
```

Nếu runtime thay provider hoặc URI tính năng không được hỗ trợ, đoạn catch khiến parser **tiếp tục chạy với chính sách không xác định**. Đây là một kiểu fail-open.

Mẫu đúng về nguyên tắc:

```java
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (javax.xml.parsers.ParserConfigurationException ex) {
    throw new IllegalStateException(
        "XML parser cannot enforce DTD policy",
        ex
    );
}
```

Nếu provider ném exception loại khác khi cấu hình, ứng dụng cũng phải xử lý bằng **không bắt đầu parse**, ghi lỗi cấu hình và alert/khắc phục; không “thử lại với defaults”.

### 15.1. Đừng fallback giữa parser an toàn và parser mặc định

Ví dụ sai về logic:

```text
Try SecureParser
  -> nếu parse lỗi hoặc unsupported feature
  -> retry bằng DefaultParser
```

Khi parser an toàn từ chối một tài liệu có DOCTYPE, fallback có thể vô tình **chấp nhận chính input không hợp lệ đó**. Lỗi cấu hình hoặc dữ liệu bị từ chối phải được trả về một cách rõ ràng.

### 15.2. Không chỉ kiểm tra một cờ ở một nơi

Một ứng dụng có thể dùng DOM ở endpoint A, SAX ở import job, StAX ở SOAP adapter và lxml ở worker Python. Mỗi điểm đọc XML là một **security boundary riêng**. Cần tập trung policy vào helper/factory chung theo từng runtime, và test đường đi thực tế.

## 16. Giới hạn tài nguyên ngay cả khi đã cấm DTD

Từ chối DOCTYPE giúp loại bỏ cơ chế entity expansion dựa trên DTD, nhưng XML **không có DTD** vẫn có thể là input rất lớn hoặc phức tạp:

- Hàng triệu phần tử nhỏ.
- Cấu trúc lồng sâu bất thường.
- Text/attribute có độ dài rất lớn.
- Namespace hoặc số lượng attributes quá nhiều.
- Upload được nén cực mạnh trước khi giải nén.
- Trường không hợp lệ gây xử lý tốn kém ở business logic.
- Handler tạo log hoặc DB writes cho từng phần tử.
- Nhiều request parse đồng thời làm cạn worker.

### Ngân sách cần có

| Tài nguyên | Ví dụ giới hạn | Vì sao cần |
| --- | --- | --- |
| Request body | Số bytes tối đa trước parse | Không để input khổng lồ chiếm RAM/network |
| Decompressed size | Trần bytes sau giải nén | Giảm decompression bomb |
| Document characters | Parser setting nếu hỗ trợ | Giới hạn lượng ký tự xử lý |
| Element depth | Trần độ sâu | Tránh recursion/stack exhaustion |
| Element count | Trần số node/event | Hạn chế DOM growth và handler work |
| Attributes/element | Trần theo schema | Không xử lý map vô hạn |
| Text per field | Max length theo nghiệp vụ | Không giữ string cực lớn |
| CPU/wall time | Timeout/worker quota | Ngăn job kéo dài |
| RAM | Memory limit/worker isolation | Không ảnh hưởng toàn bộ service |
| Concurrency | Số jobs/requests theo tenant | Chống flood |
| Output/log | Giới hạn bytes và redaction | Giảm leakage và log amplification |

**Chỉ đặt `MAX_XML_BYTES=200_000` trong code ví dụ không đủ** cho mọi tình huống. Với input stream, cần giới hạn **trong lúc đọc**, không chỉ sau khi đã buffer toàn bộ body. Với compressed uploads, giới hạn cả compressed và decompressed sizes.

### 16.1. Không trao các đường dẫn từ XML cho OS/HTTP client

Ngay cả sau khi parse an toàn, XML có thể chứa:

```xml
<report>
  <sourceUrl>https://example.com/file</sourceUrl>
  <filePath>report.txt</filePath>
</report>
```

Những giá trị này vẫn **chưa tin cậy**. Nếu backend sử dụng `sourceUrl` để fetch, phải có SSRF policy; nếu dùng `filePath` để mở file, phải có path validation và authorization. Cấm DTD chỉ ngăn **parser tự đọc thêm tài nguyên từ DTD**; không thay thế kiểm soát thao tác mà **application code** quyết định thực hiện.

## 17. Tách DTD protection khỏi input validation và output encoding

Một XML parser an toàn có thể trả về:

```xml
<ticket>
  <id>T-42</id>
  <description>&lt;b&gt;not markup&lt;/b&gt;</description>
</ticket>
```

Phần description trở thành chuỗi chứa ký tự `<` và `>` khi được đọc dưới dạng text. Nếu ứng dụng sau đó đưa chuỗi này vào HTML bằng `innerHTML`, có thể tạo ra **HTML injection**. Parser XML không có DTD **không tự HTML-escape output**.

Tương tự:
- Đưa text từ XML vào SQL cần **parameterized queries**, không nối string query.
- Dùng giá trị XML trong XPath source cần **variable binding/allowlist**, không ghép biểu thức.
- Đưa text vào shell command cần **argument list**, không shell string.
- Dùng giá trị XML làm template source cần chính sách chống template injection.
- Dùng URL trong XML để điều hướng/fetch cần URL scheme/host policy và authorization.
- Dùng nội dung XML trong LLM prompt không biến nó thành chỉ thị đáng tin.

**Phòng vệ phải áp dụng tại đúng sink tiếp theo.** Disable DTD bảo vệ biên giới XML parsing, không biến mọi giá trị đã parse thành dữ liệu an toàn cho mọi bộ diễn giải.

## 18. Kiểm thử: “DTD phải bị từ chối”, không chỉ “không thấy request ra mạng”

Một test chỉ xác nhận external entity không đọc được file vẫn có thể bỏ sót việc parser **chấp nhận internal DTD**. Với endpoint quy định không có DTD, acceptance criterion nên là:

> **Mọi tài liệu có khai báo DOCTYPE bị từ chối trước khi được xử lý nghiệp vụ**, bất kể DOCTYPE chỉ có internal subset, có external subset hoặc không khai báo entity nào.

### 18.1. Bộ dữ liệu thử nghiệm không cần tài nguyên nhạy cảm

**Tài liệu A — XML thông thường, phải nhận:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ticket><id>T-42</id><status>open</status></ticket>
```

**Tài liệu B — internal DTD đơn giản, phải từ chối:**

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY marker "CANARY_ONLY">
]>
<ticket><id>T-42</id><status>open</status></ticket>
```

**Tài liệu C — external DTD trỏ tới file giả định, phải từ chối:**

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket SYSTEM "file:///tmp/xxe-canary.dtd">
<ticket><id>T-42</id><status>open</status></ticket>
```

**Tài liệu D — external entity nhưng không cần file thật, phải từ chối:**

```xml
<?xml version="1.0"?>
<!DOCTYPE ticket [
  <!ENTITY sample SYSTEM "file:///tmp/xxe-canary.txt">
]>
<ticket><id>T-42</id><status>open</status></ticket>
```

**Tài liệu E — DOCTYPE không có subset, cũng phải từ chối:**

```xml
<!DOCTYPE ticket>
<ticket><id>T-42</id><status>open</status></ticket>
```

Các ví dụ này chỉ nên chạy trong **môi trường test có quyền**. Không cần cấu hình parser để truy cập file nhạy cảm hay thực hiện network fetch thật. Với policy từ chối DOCTYPE, tất cả các tài liệu từ B đến E đều phải bị từ chối **dù file trong `SYSTEM` không tồn tại**.

### 18.2. Unit tests Python `defusedxml`

```python
import pytest
from defusedxml.ElementTree import fromstring
from defusedxml.common import DTDForbidden

def secure_parse(xml: bytes):
    return fromstring(
        xml,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )

def test_normal_xml_parses():
    root = secure_parse(
        b"<ticket><id>T-42</id><status>open</status></ticket>"
    )
    assert root.tag == "ticket"

@pytest.mark.parametrize("xml", [
    b'<!DOCTYPE ticket><ticket/>',
    (
        b'<!DOCTYPE ticket [<!ENTITY marker "CANARY">]>'
        b'<ticket/>'
    ),
    (
        b'<!DOCTYPE ticket SYSTEM "file:///tmp/xxe-canary.dtd">'
        b'<ticket/>'
    ),
])
def test_doctype_is_rejected(xml):
    with pytest.raises(DTDForbidden):
        secure_parse(xml)

def test_predefined_xml_entities_still_work():
    root = secure_parse(b"<ticket>A &amp; B</ticket>")
    assert root.text == "A & B"
```

**Ý nghĩa:**
- Test nhận XML bình thường.
- Test **DOCTYPE không entity**, internal DTD và external DTD đều bị từ chối.
- Test predefined `&amp;` vẫn hoạt động; không đánh đồng cấm DTD với cấm XML escaping.
- Không cần tạo file thật để chứng minh parser từ chối DOCTYPE.

Ở production, nếu một parser báo lỗi parse khác subtype `DTDForbidden` theo phiên bản hoặc adapter, cần test **đúng hợp đồng reject** và log lỗi nội bộ, không phụ thuộc duy nhất vào thông điệp lỗi.

### 18.3. JUnit test Java DOM

Với `SecureDomXml.parse` ở mục 6:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SecureDomXmlTest {
    @Test
    void acceptsOrdinaryXml() throws Exception {
        String xml =
            "<ticket><id>T-42</id><status>open</status></ticket>";
        assertEquals(
            "ticket",
            SecureDomXml.parse(xml).getDocumentElement().getTagName()
        );
    }

    @Test
    void rejectsDoctypeWithoutExternalEntity() {
        String xml = "<!DOCTYPE ticket><ticket/>";
        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsInternalEntityDeclaration() {
        String xml =
            "<!DOCTYPE ticket [<!ENTITY m 'CANARY'>]><ticket>&m;</ticket>";
        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }

    @Test
    void rejectsExternalDtdReference() {
        String xml =
            "<!DOCTYPE ticket SYSTEM 'file:///tmp/xxe-canary.dtd'>"
            + "<ticket/>";
        assertThrows(
            Exception.class,
            () -> SecureDomXml.parse(xml)
        );
    }
}
```

Trong bài học, `assertThrows(Exception.class, ...)` minh họa acceptance criterion rộng. Bộ test sản phẩm nên kiểm tra **loại lỗi rõ ràng phù hợp parser** và bảo đảm không nhầm một lỗi cấu hình chung với “DTD đã được chặn”. Đặc biệt, cần có **positive test** hoạt động trên provider thực tế để chắc chắn parser không “chết hoàn toàn” vì cấu hình sai.

### 18.4. Negative test tài nguyên ngoài bằng file canary

Nếu cần chứng minh không có external resource access:
1. Tạo file canary tạm chứa dữ liệu giả.
2. Tạo một XML test có external DTD/entity trỏ đến file đó.
3. Gọi parser trong môi trường test bị cô lập, không trao credential thật.
4. Xác nhận input bị từ chối và không có data canary xuất hiện trong output/log.
5. Dọn file và artifact test sau khi kết thúc.

Với policy **reject DOCTYPE**, thực tế không cần file tồn tại để test điều kiện đầu vào. Test canary chỉ hữu ích khi đang đánh giá một parser có nhiều đường nạp resource hoặc muốn kiểm tra lớp defense in depth.

## 19. Ma trận kiểm thử tổng hợp

| Tình huống | Ranh giới cần kiểm tra | Kỳ vọng |
| --- | --- | --- |
| XML không DOCTYPE | XML parser | Parse thành công nếu schema hợp lệ |
| `<!DOCTYPE ticket>` | Reject DTD | Từ chối |
| DTD nội bộ với entity đơn | Reject DTD | Từ chối, không expand |
| DOCTYPE external subset | Reject DTD | Từ chối |
| External general entity | XXE file/network | Từ chối trước khi resolve |
| External parameter entity | XXE trong DTD | Từ chối |
| XML chứa `&amp;` | Predefined XML entity | Hoạt động bình thường |
| XML chứa numeric reference | Character reference | Hoạt động theo XML chuẩn |
| XML rất sâu nhưng không DTD | Resource quota | Bị giới hạn |
| XML nhiều attributes/nodes | Parser/business budget | Bị giới hạn |
| Upload nén có decompression lớn | Decode boundary | Từ chối theo quota |
| Parser không hỗ trợ feature | Secure configuration | Fail-closed, không fallback |
| DOM an toàn, worker dùng parser khác | Consistency | Worker cũng từ chối DTD |
| XSD từ `schemaLocation` ngoài | Schema resolution | Không tải tùy ý |
| XSLT có external document lookup | Transform boundary | Không truy xuất ngoài policy |
| XInclude trong pipeline | Include mechanism | Tắt nếu không cần |
| Value từ XML đi vào HTML | Output XSS | Encode theo HTML context |
| Value từ XML đi vào SQL | SQL injection | Prepared statement |
| Value từ XML đi vào XPath | XPath injection | Variable binding/selector allowlist |
| XML từ DB/queue được parse lại | Second-order XML handling | Cùng parser policy |
| User A gửi XML chứa ID của B | Authorization | Không xử lý tài nguyên B |
| Lỗi parse xuất thông tin file nội bộ | Information leakage | Trả lỗi chung, log tối thiểu |
| Tăng JDK/parser version | Regression | Chạy lại tests chính sách |
| Parser bật debug/tracing | Logging hygiene | Không ghi XML/secret không cần |
| Network bị cắt | Defense in depth | Không tạo request ngoài ngay cả khi cấu hình sai |

### 19.1. Fuzz/property-based tests

Bên cạnh test cụ thể, sinh những tài liệu XML có:
- Phần prolog và XML declaration hợp lệ/không hợp lệ.
- Namespace, comments, processing instructions.
- Các biến thể DOCTYPE với internal/external subset.
- Nhiều attributes và phần tử lồng nhau.
- Dữ liệu UTF-8 và các encoding XML được API hỗ trợ.
- Character references và text chứa ký tự XML đặc biệt.
- Cấu trúc độ sâu/độ dài sát giới hạn.
- Field trùng lặp, thiếu field hoặc sai thứ tự theo schema.
- XML bị cắt giữa chừng, sai tag hoặc namespace lạ.

Bất biến cần chứng minh: **tài liệu có DOCTYPE luôn bị từ chối; tài liệu bình thường chỉ được xử lý khi thỏa schema, quyền và ngân sách tài nguyên**. Fuzz trong môi trường riêng, không chạy trên dữ liệu thật hoặc hạ tầng quan trọng.

## 20. Logging và xử lý lỗi: không tạo lỗ rò mới

Một XML parser có thể tạo exception chứa:
- URI external DTD đã khai báo.
- Tên file hoặc system identifier.
- Đoạn nội dung gần vị trí lỗi.
- Vị trí dòng/cột và thông tin parser.
- Stack trace của ứng dụng.

Nếu ứng dụng trả nguyên exception cho client hoặc ghi nguyên XML vào log, có thể lộ dữ liệu nội bộ hoặc tạo log amplification. Hướng phù hợp:

```python
try:
    ticket_id, status = parse_untrusted_ticket(raw_xml)
except ValueError:
    logger.warning(
        "Rejected XML payload: request_id=%s, bytes=%d",
        safe_request_id,
        len(raw_xml),
    )
    raise InvalidRequest("XML document is not accepted")
```

Đoạn `InvalidRequest` là exception nghiệp vụ minh họa. Thực tế nên:
- Không log toàn XML, DOCTYPE payload hoặc dữ liệu riêng.
- Log event code, request ID giả/đã validate, tổng bytes và parser policy reason.
- Không phản hồi đường dẫn filesystem hoặc chi tiết service nội bộ.
- Phân biệt user input sai, thiếu quyền và lỗi cấu hình parser ở tầng giám sát.
- Không để hành vi log tạo thêm một sink template/HTML/SQL injection.

## 21. Tình huống thực tế: import XML đơn hàng từ đối tác

Một ứng dụng nhận XML đơn hàng:

```xml
<?xml version="1.0"?>
<order>
  <orderId>O-420</orderId>
  <tenantId>tenant-17</tenantId>
  <total>120000</total>
</order>
```

Đối tác gửi file qua HTTPS hoặc message queue. Backend phân tích XML rồi cập nhật đơn hàng.

### 21.1. Thiết kế dễ mắc lỗi

```java
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
DocumentBuilder parser = f.newDocumentBuilder();

// RỦI RO: không có cấu hình DOCTYPE/DTD rõ ràng.
Document doc = parser.parse(inputStream);
```

Vấn đề:
- Parser policy phụ thuộc vào provider/default.
- Dữ liệu ngoài có thể chứa DOCTYPE/DTD mà nghiệp vụ không cần.
- Process chạy với quyền DB/FS/network có thể cấp bề mặt tác động lớn nếu XXE tồn tại.
- Một đường import khác có thể dùng SAX/StAX với cấu hình không giống nhau.
- `tenantId` trong XML có thể bị sử dụng như bằng chứng quyền, trong khi đó chỉ là dữ liệu đối tác gửi.

### 21.2. Thiết kế đề xuất

1. **Xác thực đối tác:** mTLS, chữ ký request hoặc cơ chế xác thực được triển khai đúng, kèm giới hạn số request.
2. **Kiểm tra quyền:** đối tác nào được import cho tenant nào; không tin `tenantId` tự khai báo.
3. **Giới hạn input:** bytes trước parse, số file, kích thước sau giải nén.
4. **Parser policy:** dùng secure factory bắt buộc từ chối DOCTYPE; không fallback.
5. **Schema validation:** XSD local đáng tin, không tải resource từ `schemaLocation` ngoài.
6. **Semantic validation:** `orderId`, `total`, currency, field cardinality và tính toàn vẹn dữ liệu theo hợp đồng.
7. **Data authorization:** mapping tenant/đối tác và quyền tạo/cập nhật order.
8. **Persistence:** prepared statements hoặc ORM parameterization, không nối SQL từ giá trị XML.
9. **Output:** trả mã lỗi chung; log metadata tối thiểu, không chứa toàn XML.
10. **Deployment:** process ít quyền, network egress tối thiểu, timeout/CPU/RAM quota.
11. **Consistency:** mọi worker/retry/batch imports dùng cùng parser security policy.
12. **Testing:** DTD nội bộ, external entity, XSD includes, malformed XML, dữ liệu vượt quyền và quá size.

### 21.3. Những câu hỏi cần trả lời khi review

- Vì sao đơn hàng không cần DTD? Nếu đối tác vẫn gửi DTD, ta nên xử lý thay đổi giao thức thế nào?
- Tại sao tắt external entities nhưng cho internal DTD chưa đủ cho trường hợp này?
- Nếu một provider không hỗ trợ `disallow-doctype-decl`, hệ thống nên làm gì?
- Vì sao `setExpandEntityReferences(false)` không phải bằng chứng chống XXE?
- Nếu XSD validator tự tải import từ mạng, việc DOM parser đã tắt DTD có bảo vệ không?
- Nếu XML chứa `tenantId=tenant-b`, đâu là nơi xác định quyền import?
- Tại sao log raw parser exception hoặc toàn XML có thể tạo lộ thông tin?
- Nếu XML đã parse an toàn nhưng `notes` được đưa vào HTML, cần lớp phòng vệ nào?
- Nếu ứng dụng chuyển DOM qua một thư viện XSLT, còn phải review những resource access nào?
- Test nào chứng minh **từ chối DOCTYPE**, thay vì chỉ không đọc được một file canary?

## 22. Checklist code review: Disable DTD

Khi gặp một đường xử lý XML chưa tin cậy:

1. **Nguồn XML là gì?** HTTP, SOAP, upload, queue, file, DB, webhook, tài liệu đối tác?
2. **Nghiệp vụ có thực sự cần DOCTYPE/DTD không?** Nếu không, hợp đồng phải cấm nó.
3. **Parser cụ thể và version/provider nào?** DOM/SAX/StAX/lxml/XmlReader/khác?
4. **Có cơ chế từ chối DOCTYPE thật không?** Đã test với internal DTD không chứa external URI?
5. **External general/parameter entities và external DTD loading** có bị tắt phù hợp không?
6. **Resolver** có thể mở file, network, catalog hoặc URI ngoài allowlist không?
7. **Nếu không hỗ trợ security flag**, ứng dụng có fail-closed hay âm thầm bỏ qua?
8. **Có fallback parser hoặc retry** bằng cấu hình mặc định không?
9. **Có XInclude, XSD import/include, XSLT document()/stylesheet load** cần policy riêng không?
10. **XML từ một parser có bị parse lại** ở worker, transformation, schema validation hay framework adapter không?
11. **Input size/decompression, depth, nodes, attributes, text, CPU/RAM/time** có giới hạn không?
12. **Process/worker** có quyền file/network/secret tối thiểu không?
13. **Những giá trị XML** có được schema/semantic validate trước business action không?
14. **Authorization** có kiểm tra principal/tenant/action/resource thay vì tin field XML không?
15. **Lỗi/log/tracing** có tránh raw XML, file path và secret không?
16. **Kết quả XML** có đi vào HTML/SQL/XPath/shell/template/LLM sink khác không?
17. **Có test tích cực** rằng XML hợp lệ không DTD parse được không?
18. **Có test tiêu cực** với DOCTYPE trống, internal DTD, external subset, external entity không?
19. **Có audit phụ thuộc và kiểm thử regression** khi nâng cấp XML engine không?
20. **Có tài liệu migration/exception** khi đối tác cũ buộc dùng DTD không?

**Không nên đánh dấu “XXE fixed” chỉ vì một request thử không đọc được file ngoài.** Điều cần chứng minh ở endpoint không dùng DTD là **bất kỳ DOCTYPE nào cũng bị từ chối**, và mọi đường xử lý XML sau đó tuân cùng chính sách.

## 23. Tổng kết

**Disable DTD** là một phòng vệ ưu tiên khi ứng dụng xử lý XML từ nguồn chưa tin cậy nhưng **không cần Document Type Definition**. Từ chối `<!DOCTYPE ...>` loại bỏ khả năng tài liệu sử dụng internal/external DTD trong luồng parse, qua đó giảm nhiều đường XXE và entity expansion DoS.

Cần phân biệt **reject DOCTYPE** với **disable external entities**, **no-network** và **entity expansion limits**. Những lựa chọn sau có giá trị phòng vệ bổ sung nhưng không đồng nghĩa cấm toàn bộ DTD. Trên từng hệ sinh thái, cần chọn API thật sự hỗ trợ ranh giới đó: chẳng hạn **Java DOM/SAX `disallow-doctype-decl`**, **Python `defusedxml` với `forbid_dtd=True`**, **.NET `DtdProcessing.Prohibit`**; với StAX và parser khác, kiểm tra chính sách theo provider và **test hành vi từ chối**.

Cuối cùng, **một XML parser an toàn không tự biến dữ liệu XML thành đáng tin**. Vẫn cần authorization, schema/semantic validation, giới hạn CPU/RAM/bytes, chính sách XSD/XSLT/XInclude và output encoding ở những sink tiếp theo.

Câu hỏi quan trọng nhất khi review: **“Nếu client gửi bất kỳ XML nào có DOCTYPE, liệu toàn bộ pipeline sẽ từ chối tài liệu đó trước khi mở tài nguyên hoặc xử lý nghiệp vụ — và chúng ta đã kiểm chứng điều đó trên đúng parser/phiên bản đang triển khai chưa?”**
