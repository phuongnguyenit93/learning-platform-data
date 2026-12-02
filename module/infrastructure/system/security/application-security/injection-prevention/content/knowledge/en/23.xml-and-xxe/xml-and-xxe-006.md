# Billion laughs: phòng chống XML entity expansion gây cạn tài nguyên

XML được sử dụng trong SOAP, SAML, RSS/Atom, SVG, các file cấu hình, tài liệu văn phòng và nhiều hệ thống tích hợp. Ngoài thẻ, thuộc tính và văn bản, XML còn có thể hỗ trợ **Document Type Definition (DTD)** và **entity**. Trong một số chế độ hoạt động, parser thay thế entity reference bằng nội dung mà entity định nghĩa, trước khi ứng dụng nhận được cây DOM hoặc sự kiện XML.

**Billion laughs** là tên gọi phổ biến của tấn công **XML entity expansion denial of service**: đầu vào XML tương đối nhỏ mô tả nhiều tầng entity tham chiếu lẫn nhau, khiến lượng dữ liệu cần mở rộng tăng nhanh theo cấp số nhân. Parser có thể tiêu thụ CPU, RAM, thời gian và khả năng phục vụ của worker, dù HTTP request ban đầu rất nhỏ và không có lệnh shell nào được thực thi.

Bài học thuộc chương **XML và XXE** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trong chủ đề phòng chống injection, Billion laughs cho thấy dữ liệu không tin cậy có thể điều khiển **công việc của bộ diễn giải cú pháp**. Nó có liên quan đến XML External Entity (XXE), song cần phân biệt **internal entity expansion** với **external entity resolution**: nhiều trường hợp Billion laughs không cần truy cập mạng hay file.

> **Nguyên tắc trung tâm:** Nếu nghiệp vụ không yêu cầu DTD, hãy **từ chối DOCTYPE/DTD ngay tại XML parser**. Đồng thời vô hiệu hóa external entity resolution, giới hạn kích thước và độ phức tạp XML, áp quota tài nguyên và kiểm thử bằng fixture nhỏ. Không cần tạo một “bom” thực sự để chứng minh cấu hình an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích DOCTYPE, DTD, internal general entity, external entity, parameter entity và entity expansion.
- Mô tả cách các tầng entity tạo tăng trưởng cấp số nhân, phân biệt kích thước đầu vào với kích thước sau mở rộng.
- Phân biệt Billion laughs, quadratic blowup, XXE file disclosure/SSRF, XML sâu, document quá lớn và archive bomb.
- Hiểu vì sao **chặn network, Content-Length nhỏ hoặc parse bằng streaming** chưa đủ để ngăn entity expansion DoS.
- Cấu hình parser an toàn cho Java/JAXP, Python/defusedxml và .NET; nhận biết giới hạn của các cấu hình lxml/SAX/StAX.
- Tách các chính sách **DTD prohibition**, **external resource denial** và **entity expansion/resource limits**.
- Thiết kế pipeline xử lý XML có source-to-parser trust boundary, quota và xử lý lỗi fail closed.
- Viết test oracle và regression tests với XML nhỏ, không gây cạn tài nguyên trên hệ thống thật.
- Review SOAP/SAML, SVG, XML trong ZIP/OOXML, XSLT và XPath để không bỏ sót parser gián tiếp.
- Lập ma trận kiểm thử, checklist triển khai và các metric giám sát cho XML parsing.

## 2. XML entity và DTD là gì?

XML có một số entity có sẵn, chẳng hạn:

~~~xml
<message>Minh &amp; Lan</message>
~~~

Parser giải mã **&amp;** thành ký tự **&**. Đây là cú pháp XML bình thường, không phải bằng chứng lỗ hổng.

XML cũng có thể khai báo entity do tài liệu định nghĩa trong DTD:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE greeting [
  <!ENTITY displayName "Minh">
]>
<greeting>Xin chào &displayName;!</greeting>
~~~

Nếu parser cho phép DTD và general entity expansion, giá trị text có thể trở thành **Xin chào Minh!**.

| Thành phần | Ý nghĩa |
| --- | --- |
| **DOCTYPE** | Khai báo document type, có thể chứa DTD |
| **DTD** | Tập khai báo cấu trúc, entity và quy tắc liên quan của XML |
| **Internal subset** | Khai báo DTD đặt ngay bên trong XML |
| **External subset** | Phần DTD được tham chiếu từ một tài nguyên bên ngoài |
| **General entity** | Entity tham chiếu trong nội dung XML qua cú pháp &name; |
| **Parameter entity** | Entity dùng trong DTD theo cú pháp %name; |
| **Entity expansion** | Thay reference bằng nội dung entity theo ngữ nghĩa parser |
| **External entity resolution** | Truy cập tài nguyên ngoài để lấy nội dung entity hoặc DTD |

### 2.1. Internal entity khác external entity

**Internal entity** có nội dung ngay trong document, ví dụ:

~~~xml
<!ENTITY statusLabel "Đã xử lý">
~~~

**External entity** có tham chiếu tới tài nguyên khác. Tùy cấu hình, parser có thể tìm đọc file hoặc URL; do đó việc bật resolver có thể dẫn đến file disclosure, SSRF hoặc chờ I/O.

Các đường rủi ro:

- **Internal entity expansion**: parser xử lý tham chiếu lồng nhau, tăng số ký tự hoặc bước xử lý.
- **External entity resolution**: parser truy cập file/network không cần thiết.
- **External DTD**: một nguồn bên ngoài có thể cung cấp khai báo entity và các quy tắc khác.
- **Parameter entity**: DTD parser có thể xử lý một lớp tham chiếu entity riêng ở ngữ cảnh DTD.

Điểm đặc biệt quan trọng: **không cần external entity để thực hiện một cuộc tấn công Billion laughs dựa trên internal entity**. Vì thế tắt network không thay thế việc từ chối DTD.

### 2.2. Entity predefined và entity tự khai báo

Các entity XML predefined gồm **&amp;**, **&lt;**, **&gt;**, **&quot;** và **&apos;**. Một parser có thể cho phép chúng mà vẫn từ chối **DOCTYPE**. Không cần phá vỡ chức năng giải mã văn bản XML cơ bản để ngăn Billion laughs.

Chính sách thông thường của API nhận XML nghiệp vụ là:

~~~text
Cho phép:
  Element và attribute theo schema
  Văn bản Unicode
  XML predefined entity escaping
  Namespace cần thiết cho contract

Từ chối:
  DOCTYPE/DTD từ input
  Khai báo custom entity từ input
  External DTD/entity resolution
  XInclude/remote resource loading không cần thiết
~~~

Nếu một nghiệp vụ đặc biệt buộc phải có DTD, cần một chính sách riêng (mục 13), không nới global parser mặc định cho mọi nguồn XML.

## 3. Mô hình khuếch đại của Billion laughs

Để hiểu cơ chế một cách an toàn, dùng XML **rất nhỏ** với hai tầng entity, không gây quá tải:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE greeting [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;&a;">
  <!ENTITY c "&b;&b;&b;">
]>
<greeting>&c;</greeting>
~~~

Nếu parser chấp nhận DTD:

- Entity **a** tương đương **ha**, dài 2 ký tự ASCII.
- Entity **b** chứa ba lần **a**, dài 6 ký tự.
- Entity **c** chứa ba lần **b**, dài 18 ký tự.
- Phần nội dung sẽ có chín lần **ha**.

Đây là **fixture giáo dục quy mô nhỏ**, không phải payload phá hoại.

### 3.1. Công thức tăng trưởng

Đặt:

- **L0**: số ký tự nội dung entity gốc;
- **b**: số reference đến entity tầng trước tại mỗi tầng;
- **k**: số tầng khuếch đại.

Trong mô hình đơn giản:

\[
L_k = L_0 \times b^k
\]

Với **L0 = 2**, **b = 3** và **k = 2**, ta có:

\[
L_2 = 2 \times 3^2 = 18
\]

Để thấy vì sao tên gọi **Billion laughs** xuất hiện, xét phép tính lý thuyết: chuỗi gốc hai ký tự và hệ số nhân mười qua chín tầng có thể mô tả **2 × 10^9 ký tự ASCII**. Không cần tạo XML khổng lồ để kiểm thử; các parser hiện đại có thể từ chối sớm theo entity limits, và con số tiêu thụ CPU/RAM thực tế phụ thuộc implementation.

### 3.2. Vì sao đầu vào ban đầu rất nhỏ?

Mỗi entity definition chứa **reference syntax** ngắn, không chép sẵn toàn bộ text của tầng bên dưới. Khi parser thực hiện thay thế nhiều tầng, số lượng tham chiếu đã được khai báo biểu diễn một khối lượng công việc rất lớn.

~~~text
XML gốc: vài dòng DTD
       |
       v
Parse và đọc entity definitions
       |
       v
Thay reference bằng entity content
       |
       v
Nội dung và số thao tác tăng nhiều tầng
       |
       v
CPU, RAM hoặc thời gian vượt ngân sách
~~~

**Content-Length hoặc kích thước file trước parse không biểu diễn số ký tự sau mở rộng.** Một request nhỏ vẫn có thể tạo công việc lớn.

### 3.3. Bộ nhớ có thể tăng hơn số ký tự sau expansion

Parser có thể tạo:

- Chuỗi trung gian và bản sao;
- DOM nodes;
- Buffers chuyển encoding;
- Entity table/cache;
- Validation structures;
- Kết quả downstream (JSON, index, report, database objects).

Vì vậy, không thể suy từ **1 MB expanded text** ra chính xác **1 MB RAM**. Đặc tính tài nguyên phụ thuộc DOM/SAX/StAX parser, runtime, encoding, allocator, garbage collector và ứng dụng.

Ngược lại, parser streaming có thể không giữ toàn bộ cây DOM nhưng vẫn tiêu hao CPU khi mở rộng hàng triệu reference hoặc gửi output khổng lồ cho callback.

## 4. So sánh các dạng XML DoS và XXE

| Dạng | Nguồn khuếch đại hoặc lạm dụng | Hậu quả |
| --- | --- | --- |
| **Billion laughs** | Internal entities lồng nhiều tầng | CPU/memory/time DoS |
| **Quadratic entity expansion** | Một entity dài được tham chiếu nhiều lần | Expanded text lớn |
| **XXE file disclosure** | External entity đọc local file | Lộ dữ liệu |
| **XXE SSRF** | External entity tải remote resource | Network request ngoài quyền |
| **Deeply nested XML** | Thẻ lồng sâu | Stack/CPU/memory exhaustion |
| **Oversized XML** | Raw document lớn | CPU/RAM/network DoS |
| **Large attributes/text** | Thuộc tính hoặc text node lớn | Memory pressure |
| **XML Schema/XSLT cost** | Validation/transformation phức tạp | CPU/I/O/memory exhaustion |
| **XPath/XQuery complexity** | Truy vấn XML phức tạp | Tốn CPU/memory |
| **ZIP/OOXML amplification** | Archive nhỏ giải nén lớn rồi parse XML | Nhiều tầng resource exhaustion |

### 4.1. Quadratic blowup không nhất thiết cần nhiều tầng

Giả sử một entity có độ dài **L**, được reference **N** lần. Một mô hình đơn giản của expanded text:

\[
L_{\mathrm{expanded}} \approx N \times L
\]

Một số parser có giới hạn độ sâu nhưng cho phép entity dài được lặp lại rất nhiều lần. Khi đó rủi ro vẫn còn. **Depth limit một mình không thay cho total expanded size và replacement count limits.**

### 4.2. XXE và Billion laughs vừa liên quan vừa khác nhau

Điểm chung là **DTD/entity surface của XML parser**.

Điểm khác nhau:

- Billion laughs điển hình không cần mạng hoặc file bên ngoài.
- XXE có thể đọc file, gọi nội mạng, lấy metadata hoặc tải tài nguyên.
- Cấm DTD khi không cần chặn một phạm vi lớn của cả hai.
- Nếu có DTD ngoại lệ, cần độc lập kiểm soát **external access** và **internal expansion resource budgets**.

Đừng chỉ tắt external-general-entities rồi tuyên bố an toàn trước Billion laughs.

## 5. Ranh giới tin cậy: XML đi vào parser

~~~mermaid
flowchart TD
    A["XML từ API, SOAP/SAML,<br/>partner, upload, queue, ZIP"] --> B["Kiểm tra quyền, kiểu,<br/>byte limit và rate"]
    B --> C{"Có cần DTD?"}
    C -->|"Không"| D["Parser từ chối DOCTYPE,<br/>external entity/DTD"]
    C -->|"Ngoại lệ được duyệt"| E["Trusted catalog +<br/>entity expansion quotas"]
    D --> F["XML parse có giới hạn<br/>CPU/RAM/time/depth"]
    E --> F
    F --> G["Schema validation và<br/>business authorization"]
    G --> H["Output / DB / downstream<br/>có quota và escaping"]
    F --> I{"Lỗi parse hoặc vượt quota?"}
    I -->|"Có"| J["Reject và fail closed;<br/>không fallback parser yếu"]
~~~

Một input XML có thể không đi vào application endpoint trực tiếp. Những nơi cần inventory:

- SOAP request/response và integration gateways;
- SAML assertions/metadata;
- SVG upload hoặc image conversion;
- RSS/Atom import;
- Document import (DOCX/XLSX/PPTX/EPUB, XML trong archive);
- XML configuration từ hệ thống đối tác;
- XSLT, XPath, schema validation;
- Background jobs, message queues, ETL;
- Dependency xử lý XML ẩn bên trong API khác.

**Thiết kế parser an toàn phải bao trùm mọi nơi XML được parse lại**. Nếu service chính sử dụng một safe parser nhưng thư viện thứ hai nhận raw bytes và tự parse, cấu hình đầu tiên không tự bảo vệ đường còn lại.

## 6. Ưu tiên cấm DOCTYPE/DTD khi không cần

Với phần lớn API nhận XML chỉ để truyền dữ liệu, không có yêu cầu khai báo custom entities. Lựa chọn thích hợp:

1. Chọn parser cho phép **disallow DOCTYPE declaration** hoặc **forbid DTD**.
2. Tắt external general và parameter entities.
3. Cấm external DTD/schema resolution nếu không cần.
4. Tắt XInclude hoặc tài nguyên ngoài liên quan.
5. Đặt input/expanded size, depth, CPU/memory/time quota.
6. Kiểm thử bằng XML có DTD nhỏ.
7. Fail closed nếu feature cấu hình không được hỗ trợ.

### 6.1. Không dựa vào regex chặn DOCTYPE

Một pre-check tìm literal text:

~~~text
<!DOCTYPE
~~~

không phải thay thế cho parser-level configuration. Dữ liệu XML có encoding, nhiều hình thức khai báo và pipeline decode khác nhau. Dùng regex tự viết không thể mô phỏng toàn bộ ngữ nghĩa DTD và XML parser.

Nếu policy là **cấm mọi DOCTYPE**, hãy cấu hình parser từ chối ngay khi nhận ra cú pháp này. Pre-check có thể là lớp tối ưu phụ, không là hàng rào chính.

### 6.2. Cấm DTD không đồng nghĩa cấm XML entities chuẩn

Một XML chứa:

~~~xml
<customer>Minh &amp; Lan</customer>
~~~

vẫn có thể được chấp nhận. **&amp;** là XML predefined entity; nó không cần DTD do client cung cấp.

Các test nên khẳng định cả hai điều: **XML thông thường hợp lệ vẫn hoạt động**, còn **DOCTYPE có custom entity nhỏ bị từ chối**.

### 6.3. Feature không được hỗ trợ phải gây lỗi cấu hình

Nếu code bật một parser security feature nhưng provider ném lỗi hoặc báo không hỗ trợ, không nên nuốt exception rồi parse với default.

~~~text
Parser hardening unsupported
    -> fail deployment/startup hoặc fail request
    -> ghi reason code ở server
    -> không parse untrusted XML bằng cấu hình yếu hơn
~~~

Mục tiêu là **fail closed**, không làm cho security setting trở thành một best-effort hint không được kiểm chứng.

## 7. Resource budgets bổ sung

| Hàng rào | Nguy cơ được giảm | Giới hạn của cơ chế |
| --- | --- | --- |
| **Input byte limit** | Raw XML quá lớn | Không đo expanded text |
| **Entity replacement count** | Nhiều lần thay entity | Không thay size limit |
| **Total expanded entity size** | Text sau expansion quá lớn | Phụ thuộc parser implementation |
| **Max entity depth** | Entity references lồng sâu | Không chặn quadratic expansion đơn lẻ |
| **Total document chars** | XML text quá lớn | Phụ thuộc API |
| **Element depth/node count** | XML nesting/DOM quá lớn | Khác với entity limits |
| **Attribute count/value size** | Attribute explosion | Không thay DTD prohibition |
| **Wall-clock timeout** | Worker parse lâu | Không chắc preempt parser |
| **CPU/memory quota** | Worker cạn tài nguyên | Giảm hậu quả, không sửa input trust |
| **Queue/concurrency limits** | Nhiều request dồn dập | Không thay per-request limit |
| **Decompressed bytes/file count** | Archive bomb trước XML | Không thay parser security |
| **Output size limit** | Downstream tạo kết quả khổng lồ | Không ngăn parser đã tốn chi phí |

### 7.1. Phân biệt ba lớp input/expanded/runtime

~~~text
Raw request bytes:      nằm dưới HTTP body limit
Expanded entity text:   có thể lớn hơn nhiều nếu DTD được bật
Runtime memory/CPU:     phụ thuộc representation và parser
~~~

Một request 12 KiB có thể dưới giới hạn 64 KiB và vẫn tạo expanded text rất lớn trong parser thiếu giới hạn. Ngược lại, nếu DTD đã bị cấm, XML với hàng trăm nghìn element vẫn có thể làm cạn DOM memory. Do đó cần **nhiều giới hạn đồng thời**.

### 7.2. Timeout không đồng nghĩa parser dừng

Một gateway HTTP trả timeout có thể chỉ ngừng **chờ kết quả**, còn backend worker vẫn xử lý XML. Một task CPU-bound có thể không kiểm tra cancellation hoặc không dừng khi caller hủy.

Hạ tầng xử lý XML untrusted có rủi ro cao nên:

- Áp parser limit trước;
- Chạy trong worker process/quota riêng;
- Giới hạn CPU/memory/process count;
- Có deadline tổng và cleanup;
- Giới hạn queue và concurrency;
- Theo dõi late jobs và worker liveness.

Không dùng timeout như lý do để bật DTD tự do.

## 8. Java/JAXP: parser DOM không chấp nhận DTD

Java có nhiều API XML: **DOM**, **SAX**, **StAX**, **SchemaFactory**, **TransformerFactory**, XPath và các wrapper của framework. Chúng không dùng chung toàn bộ cấu hình.

Ví dụ với DOM/JAXP cho API **không cần DTD**:

~~~java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SafeXmlDom {
    private static final int MAX_XML_BYTES = 128 * 1024;

    public static Document parse(byte[] xmlBytes) throws Exception {
        if (xmlBytes == null ||
            xmlBytes.length == 0 ||
            xmlBytes.length > MAX_XML_BYTES) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);

        // Chính sách quan trọng nhất khi DTD không cần thiết.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Phòng vệ bổ sung cho external entity resolution.
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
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

        // Không xem tùy chọn này là hàng rào chính.
        factory.setExpandEntityReferences(false);

        DocumentBuilder builder = factory.newDocumentBuilder();

        return builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );
    }
}
~~~

### 8.1. Từng cờ giải quyết điều gì?

**disallow-doctype-decl**: yêu cầu parser từ chối DOCTYPE. Nếu có hiệu lực, internal subset chứa entity definitions không được chấp nhận, chặn trực tiếp cơ chế DTD-based Billion laughs cho use case này.

**external-general-entities** và **external-parameter-entities**: kiểm soát một số đường đọc external entity. Chúng **không thay thế** disallow-doctype-decl đối với internal entities.

**ACCESS_EXTERNAL_DTD/SCHEMA**: hạn chế parser truy cập DTD/schema bên ngoài theo JAXP API.

**FEATURE_SECURE_PROCESSING**: yêu cầu chế độ xử lý an toàn theo parser provider, có thể giới hạn tài nguyên. Không nên giả định bật một cờ này luôn đủ cho mọi JDK/provider và mọi XML API.

**setExpandEntityReferences(false)**: liên quan cách DOM biểu diễn entity references; có khác biệt triển khai. Không lấy nó làm bằng chứng độc lập rằng parser chặn được expansion.

### 8.2. Xử lý provider khác nhau

Những tên feature có thể phụ thuộc parser implementation. Một provider có thể không hỗ trợ tính năng cần thiết hoặc có behavior khác ở những phiên bản cũ.

Security integration test phải xác minh **hành vi thực**, không chỉ việc gọi setFeature không ném lỗi:

- XML không có DOCTYPE: được chấp nhận;
- XML có DOCTYPE nhỏ: bị từ chối;
- External entity: không được resolve;
- Parser feature unsupported: fail closed;
- Nâng JDK/library: test lại.

Trong production, nên tách **configuration error** của parser khỏi **invalid XML input** để việc vận hành không vô tình fallback về cấu hình yếu hơn.

### 8.3. Java parser security không thay business validation

Một document parse thành công vẫn cần:

- XML schema/structure validation;
- Kiểu, range, size của field;
- Authentication và authorization;
- Kiểm tra tenant/owner;
- Contextual output encoding nếu nội dung được đưa sang HTML, SQL hay shell.

Ngăn Billion laughs không giải quyết mọi dạng injection khác.

## 9. Java SAX, StAX, XSLT và XML Schema

### 9.1. SAX parser

SAX phát event thay vì tạo toàn bộ DOM. Nó có thể dùng ít RAM hơn cho tài liệu lớn, nhưng vẫn cần cấm DOCTYPE và external entity resolution theo provider nếu nghiệp vụ không dùng DTD.

Không cấu hình DOM factory rồi giả định thư viện dùng SAX ở nơi khác được bảo vệ. Test cùng fixture nhỏ với **parser thật mà dependency đang dùng**.

### 9.2. StAX XMLInputFactory

Một ví dụ cấu hình nền cho StAX:

~~~java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();

factory.setProperty(
    XMLInputFactory.SUPPORT_DTD, false
);
factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
);
~~~

Các property có thể có hỗ trợ/behavior khác nhau theo implementation. Cần kiểm tra external access policy liên quan và xem parser có từ chối DTD theo đúng contract hay chỉ không sử dụng DTD. Không nuốt lỗi provider.

### 9.3. XSLT và schema validation

Khi dùng **TransformerFactory** hoặc **SchemaFactory**, parser/transformer có thể có những đường đọc stylesheet, schema hay DTD bên ngoài riêng.

Do đó:

- Cấu hình external DTD/stylesheet/schema access cho đúng factory;
- Không để URL từ user quyết định stylesheet hoặc schema source tùy ý;
- Không bật extension functions hoặc resource resolver vượt quyền;
- Giới hạn CPU, memory, output và recursion của transform;
- Test đường gián tiếp, không chỉ API parse đầu tiên.

**Một safe DOM parser không tự cấu hình bảo mật cho XSLT/XPath engine hoặc schema validator khác.**

## 10. Python: defusedxml cho XML không tin cậy

Python có nhiều XML APIs. Với nguồn XML chưa tin cậy và nghiệp vụ không cần DTD, **defusedxml** cung cấp những lựa chọn giảm rủi ro DTD/entity/external references.

Ví dụ:

~~~python
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 128 * 1024

def parse_untrusted_xml(data: bytes):
    if not isinstance(data, bytes):
        raise ValueError("XML must be bytes")
    if len(data) == 0 or len(data) > MAX_XML_BYTES:
        raise ValueError("Invalid XML size")

    try:
        return fromstring(
            data,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except (DefusedXmlException, ParseError) as exc:
        raise ValueError("XML rejected by parser policy") from exc
~~~

### 10.1. Ý nghĩa cấu hình

- **forbid_dtd=True**: từ chối DTD khi API không cần.
- **forbid_entities=True**: từ chối các entity declarations/references được API kiểm soát theo tùy chọn này.
- **forbid_external=True**: hạn chế external entity access.

Những cờ này có mức phủ chồng lấn một phần với mục đích **fail closed**, và cần được kiểm tra trên đúng phiên bản defusedxml đang dùng.

### 10.2. defusedxml không tự giải quyết XML quá lớn

Một tài liệu không có DTD nhưng chứa rất nhiều phần tử hoặc text dài vẫn có thể tốn CPU/RAM. Hệ thống cần input bytes, DOM size/depth, resource quota và concurrency limit.

Không đánh đồng “đã dùng defusedxml” với “có thể nhận XML không giới hạn”.

### 10.3. Nếu dùng lxml

Ví dụ về một số cấu hình giảm bề mặt:

~~~python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False,
)

root = etree.fromstring(xml_bytes, parser=parser)
~~~

**Cảnh báo:** Đoạn này không đồng nghĩa một chính sách **cấm mọi DOCTYPE**. **no_network=True** không phải cấm mọi truy cập file; **resolve_entities=False** và **load_dtd=False** có ngữ nghĩa cụ thể và cần test. Nếu hợp đồng bắt buộc từ chối DTD, hãy chọn API có chức năng forbid DTD được xác minh, hoặc cách kiểm soát có ngữ nghĩa parser rõ trước khi đưa XML sang các bước tiếp theo.

Khi dùng lxml với XSLT, XInclude hoặc external resolvers, cần review từng API. Không dựa vào một parser setting để bảo vệ tất cả thành phần.

## 11. .NET XmlReaderSettings: DtdProcessing.Prohibit

Trong .NET, có thể tạo reader với cấu hình từ chối DTD:

~~~csharp
using System;
using System.IO;
using System.Xml;
using System.Xml.Linq;

public static class SafeXml
{
    private const int MaxXmlBytes = 128 * 1024;

    public static XDocument Parse(byte[] xmlBytes)
    {
        if (xmlBytes == null ||
            xmlBytes.Length == 0 ||
            xmlBytes.Length > MaxXmlBytes)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = MaxXmlBytes,
            MaxCharactersFromEntities = 1024
        };

        using var stream = new MemoryStream(xmlBytes);
        using var reader = XmlReader.Create(stream, settings);

        return XDocument.Load(reader, LoadOptions.None);
    }
}
~~~

### 11.1. Cách đọc các giới hạn

- **DtdProcessing.Prohibit**: từ chối DTD.
- **XmlResolver = null**: không cung cấp resolver để đọc external resources theo cơ chế tương ứng.
- **MaxCharactersInDocument**: giới hạn số ký tự trong document theo XmlReader semantics.
- **MaxCharactersFromEntities**: giới hạn bổ sung nếu việc mở rộng entity được phép trong một ngữ cảnh khác.

Con số chỉ minh họa cho một endpoint nhỏ. Tránh đặt limit bằng **0** nếu thuộc tính trong version đang dùng coi 0 là **không giới hạn**. Cần kiểm tra đúng .NET version và API khi triển khai.

### 11.2. Một XmlReader an toàn không thay tất cả XML APIs

Nếu code có nhiều đường gọi **XmlDocument.Load**, **XDocument.Parse**, serializer, XML schema validator, XSLT hoặc library bên thứ ba, cần review những đường ấy. Không giả định mọi factory đều dùng chung XmlReaderSettings.

## 12. Vì sao streaming parser không miễn nhiễm?

**SAX** và **StAX** xử lý sự kiện hoặc dòng dữ liệu, thường có lợi thế khi XML lớn. Nhưng streaming không tự ngăn:

- Internal entity expansion;
- Số callbacks hoặc ký tự quá nhiều;
- Parser CPU usage lớn;
- Callback tạo objects vô hạn;
- External DTD/entity resource load;
- Output transformation không giới hạn.

Một streaming parser an toàn vẫn cần DTD policy, expansion limits, input budget, time/memory quotas và kiểm soát downstream consumer.

### 12.1. HTTP timeout khác parser cancellation

Khi client hoặc gateway hết thời gian chờ, worker chưa chắc dừng. Một XML parser đang thực thi native code hoặc CPU-bound có thể không hợp tác với cancellation signal.

Nếu cần giới hạn mạnh, tách parser worker process, áp CPU/memory/time quota và có supervisor dọn process/task group. Resource quotas **giảm hậu quả**, không thay việc cấm DTD.

### 12.2. Không dùng no_network làm bằng chứng chống Billion laughs

Internal DTD hoạt động không cần network. Một parser không có quyền egress vẫn có thể mở rộng internal entity nếu cấu hình cho phép.

| Kiểm soát | Mục đích chính |
| --- | --- |
| **Disallow DOCTYPE** | Chặn DTD-based internal entity definitions |
| **Disable external entity resolution** | Ngăn file/network resource resolution |
| **No network egress** | Hạn chế khả năng gọi network của process |
| **Entity count/size/depth limits** | Giới hạn chi phí nếu DTD được hỗ trợ |
| **Input byte limit** | Giới hạn tài liệu gốc |
| **CPU/memory/time quotas** | Giảm tác động lên worker/host |

## 13. Khi nào buộc phải hỗ trợ DTD?

Một số ứng dụng legacy hoặc chuẩn tài liệu đặc thù có thể dùng DTD để kiểm tra cấu trúc, xác định entity hoặc tương thích với dữ liệu cũ. Không phải mọi sản phẩm đều có thể tắt DTD mà không đánh giá tác động nghiệp vụ.

Khi cần ngoại lệ, không nên chuyển toàn service sang chế độ cho phép bất kỳ DTD nào từ client. Hãy xác định một **use case riêng với threat model riêng**.

### 13.1. Chính sách cho một DTD được tin cậy

Một thiết kế ngoại lệ có thể bao gồm:

1. **DTD pinning:** biết trước DTD nào thực sự cần và phiên bản nào được phép.
2. **Trusted local catalog:** ánh xạ identifier đã duyệt tới một resource được triển khai và kiểm soát.
3. **Không nhận arbitrary URI:** client không được chọn file path hoặc URL DTD tùy ý.
4. **External access control:** resolver chỉ lấy đúng resource nằm trong allowlist, không truy cập network tùy ý.
5. **Expansion budget:** entity count, expanded size và nesting depth có ngưỡng hữu hạn.
6. **Whole-document quota:** giới hạn input bytes, document characters, element depth và result size.
7. **Isolation:** worker ít quyền, có CPU/memory/time và concurrency limits.
8. **Versioning và test:** mọi nâng cấp parser/DTD phải qua bộ test an ninh.

**Một external resolver có allowlist vẫn cần kiểm soát kích thước và nội dung của tài nguyên được lấy.** Cho phép một identifier cố định không tự chứng minh DTD đó có chi phí parse luôn thấp sau khi bị thay đổi.

### 13.2. Không bật DTD theo tham số client

Anti-pattern:

~~~text
POST /parse?allowDtd=true
  -> parser bật tính năng DTD cho request đó
~~~

Một boolean do client chọn không phải chính sách bảo mật. Nếu hệ thống có use case đáng tin thực sự cần DTD, server phải lựa chọn parser policy theo **route/identity/contract đã được cấp quyền**, không theo tham số tùy ý.

Tránh thay đổi global mutable parser settings theo request; một request khác đang chạy đồng thời có thể nhận nhầm chính sách rộng hơn.

### 13.3. XML writer và entity không cần thiết

Nếu một ứng dụng dùng DTD chỉ để thay tên biến, có thể đơn giản hóa bằng dữ liệu XML trực tiếp:

~~~xml
<invoice>
  <customerName>Minh</customerName>
  <totalCents>125000</totalCents>
</invoice>
~~~

Khi xuất XML, dùng XML writer/serializer để tạo element và text value, không ghép user input thành phần **DOCTYPE** hoặc cú pháp XML. Nếu cần tái sử dụng business values, xử lý tại application layer; không cần tự bật một ngôn ngữ macro/entity trong tài liệu đầu vào.

### 13.4. Giữ danh sách ngoại lệ nhỏ

Mỗi ngoại lệ cần tài liệu:

| Thuộc tính | Ví dụ thông tin cần ghi |
| --- | --- |
| Use case | Import một loại tài liệu legacy |
| Data owner | Nhóm tích hợp |
| Allowed DTD | Catalog entry/version đã được phê duyệt |
| Parser | API/provider và phiên bản |
| Access | Không network, chỉ resource local allowlist |
| Expansion quota | Count/size/depth giới hạn |
| Runtime quota | CPU/memory/time |
| Validation | Schema và business checks |
| Tests | Fixture hợp lệ, DTD lạ, expansion vượt ngưỡng |
| Review date | Khi nâng library/DTD hoặc thay nguồn dữ liệu |

Một ngoại lệ thiếu tài liệu dễ trở thành cấu hình toàn cục khó kiểm soát và tạo lỗ hổng khi có nguồn XML mới.

## 14. XML đi qua nhiều công đoạn: không bỏ sót parser thứ hai

Tài liệu XML có thể được đọc nhiều lần:

~~~text
HTTP request
  -> gateway/validator
  -> service handler
  -> XML parser A
  -> raw XML được chuyển tiếp
  -> library B / XSLT / XPath
  -> XML parser B
  -> business data
~~~

Nếu parser A từ chối DTD nhưng parser B lại được gọi trên **raw bytes** trong một code path khác, chính sách đã bị bypass.

Một số câu hỏi review:

- Dependency có tự tạo parser không?
- XML data có bị serialize rồi parse lại không?
- XSLT/XPath engine có đọc file/URL qua API riêng không?
- Schema validator có external resource resolver không?
- Library import SVG/document có nhận DTD hoặc XInclude không?
- XML trong ZIP được parse qua nhiều package parts không?
- XML cache có được đánh dấu trusted chỉ vì đã qua một parser trước đó không?

**Đừng trao dấu “trusted XML” cho raw string chỉ vì một thành phần upstream đã kiểm tra một trường.** Nếu upstream chỉ kiểm tra kích thước, downstream vẫn phải áp parser policy.

### 14.1. SOAP

SOAP nhận XML thường xuyên qua network. XML parser của SOAP stack cần chặn DTD không dùng và external resource resolution, đồng thời áp input size/rate/concurrency limits.

Một gateway có thể chặn request body quá lớn nhưng parser của backend vẫn có thể gặp entity expansion. Test fixture DTD nhỏ **qua endpoint test hoặc SOAP stack thật**, không chỉ unit test trên một helper không được gọi ở production.

### 14.2. SAML

SAML dùng XML để mang assertion và metadata. Những kiểm soát khác ngoài parser security vẫn cần:

- Xác thực chữ ký theo đúng policy;
- Xác minh issuer, audience, recipient và validity;
- Chống XML signature wrapping;
- Kiểm tra replay, session binding và owner;
- DTD rejection và XML resource limits.

**Billion laughs không đồng nhất với signature wrapping.** Một hệ thống chặn entity expansion vẫn có thể sai quyền nếu xác minh SAML không đúng.

### 14.3. SVG và tài nguyên hình ảnh

SVG dựa trên XML và có thể đi qua nhiều renderer/converter. Để xử lý untrusted SVG cần:

- XML parser chặn DTD/entity ngoài chính sách;
- Input bytes và render resource budgets;
- Không cấp file/network access không cần cho converter;
- Review script, URL và active content khi SVG được phục vụ cho browser;
- Cân nhắc chuyển sang raster image khi chỉ cần hình ảnh tĩnh.

**Không suy từ “không có Billion laughs” ra “SVG an toàn trước XSS”.** Đó là hai threat boundaries khác nhau.

### 14.4. Office documents, EPUB và ZIP

Một số định dạng văn phòng và sách điện tử chứa XML parts trong ZIP-like archive. Có thể xảy ra:

~~~text
Archive gốc: nhỏ
   -> giải nén nhiều entry hoặc entry lớn
   -> parse XML có số element nhiều hoặc entity nguy hiểm
   -> xây model tài liệu / PDF / preview
~~~

Chặn archive bomb cần giới hạn **file count, compressed/uncompressed size, expansion ratio, path traversal và recursion** theo format. Chặn XML bomb cần **DTD policy và XML resource budgets**. Hai lớp bổ sung cho nhau.

### 14.5. File cấu hình và integration partners

Một file XML gửi từ partner qua TLS không tự bảo đảm an toàn. Dữ liệu upstream có thể bị lỗi, sai chuẩn hoặc bị thay đổi ở một mắt xích khác.

Ngay cả XML nằm trong một repository đáng tin cũng có thể được sinh tự động từ dữ liệu user trước đó. Cần phân loại theo **provenance và người có quyền sửa**, không chỉ vị trí lưu.

## 15. Chính sách giải nén, parse và mapping

Một pipeline an toàn nên định nghĩa rõ từng giai đoạn:

| Giai đoạn | Kiểm soát |
| --- | --- |
| Nhận request/upload | Authentication, permission, byte limit, rate limit |
| Giải nén nếu có | File-count, expanded-byte, path và depth limits |
| Chọn parser | Parser policy cố định theo use case |
| Parse XML | DTD rejection/external access/entity budgets |
| XML schema | Schema/namespace/element validation |
| Mapping dữ liệu | Kiểu, range, số lượng item |
| Business authorization | Tenant/owner và quyền hành động |
| Output | Giới hạn kích thước, escaping theo sink |
| Cleanup | Không giữ task/temp files/worker quá lâu |

### 15.1. Không parse trước khi kiểm tra kích thước

Nếu XML đến dưới dạng byte array, kiểm tra size trước khi gọi parser. Nếu stream input lớn, dùng bounded stream hoặc cơ chế nhận request giới hạn ở tầng gateway/framework.

**Không phải mọi size limit đều có cùng đơn vị.** Content-Length có thể nói kích thước truyền qua mạng, text sau giải mã encoding có kích thước khác, còn DOM tree có memory footprint khác nữa.

### 15.2. Chọn SAX/StAX hay DOM theo use case

- **DOM** thuận tiện khi cần truy cập toàn bộ document tree nhưng có thể giữ nhiều memory.
- **SAX/StAX** phù hợp khi cần đọc tuần tự, lọc hoặc xử lý từng phần.
- **Streaming** giúp giảm việc giữ toàn bộ DOM, nhưng không tự cấm DTD/entity.
- Với XML nhỏ và schema chặt, một DOM parser đã được harden có thể đủ.
- Với XML lớn, dùng streaming và application quotas để tránh tích lũy toàn bộ dữ liệu.

Tính đúng đắn của security policy quan trọng hơn tên parser model.

### 15.3. Output của XML parser vẫn có thể dẫn tới injection khác

Sau khi parse, dữ liệu XML có thể được chuyển sang:

- HTML: cần output encoding/sanitization theo ngữ cảnh;
- SQL/NoSQL: cần parameterization và kiểm soát query structure;
- Shell: cần tránh shell và dùng argument array;
- XPath/XQuery: dùng expression template và variable binding;
- Template engine: không compile user text thành template source.

**DTD rejection giải quyết một nhóm XML parser vulnerabilities, không tự bảo vệ tất cả downstream sinks.**

## 16. Timeout, worker isolation và tác động tài nguyên

Một XML parser được phép mở rộng nhiều entity có thể tốn tài nguyên trước khi ứng dụng nhìn thấy document. Vì vậy, thứ tự phòng vệ đúng là:

1. Cấm DTD/entity không cần ngay tại parser;
2. Đặt giới hạn input, expanded chars và complexity;
3. Áp CPU/memory/time limits;
4. Tách workload nặng ra worker ít quyền;
5. Giới hạn concurrency/rate/queue;
6. Giám sát và dừng job khi vượt ngân sách.

### 16.1. Vì sao request timeout chưa đủ?

Một HTTP server hoặc reverse proxy có thể trả lỗi timeout khi caller chờ quá lâu. Worker parse XML phía sau có thể vẫn thực thi, giữ CPU và memory cho đến khi tự kết thúc.

Nếu xử lý XML chưa tin cậy có nguy cơ cao, cần xác minh:

- Parser có thực sự bị dừng khi request bị hủy không?
- Có native library blocking không hợp tác với cancellation không?
- Worker process có thể bị terminate khi cần không?
- Có descendant processes hoặc temp files còn tồn tại không?
- Task có giải phóng queue slot và tài nguyên không?
- Có retry khiến XML bị parse lặp lại không?

Không hứa “hard timeout” chỉ vì API trả TimeoutException.

### 16.2. Worker không nên có quyền lớn

Nếu parser hoặc thư viện XML bị khai thác theo một cách khác, worker không nên mặc nhiên đọc được secret, gọi cloud API quản trị hoặc ghi code directory.

Phòng vệ theo chiều sâu:

- Dedicated low-privilege service account/UID;
- Filesystem read-only ngoại trừ scratch/output;
- Không gắn DB/cloud/admin tokens không cần;
- Network egress đóng hoặc allowlist;
- CPU/memory/process/file quotas;
- Xóa temp files an toàn;
- Kết quả trả về dưới dạng data model được validation.

Least privilege không ngăn trực tiếp entity expansion, nhưng giảm phạm vi ảnh hưởng khi lỗi khác cùng tồn tại.

### 16.3. Admission control và queue

Nếu mỗi request chiếm một worker cho đến khi parser timeout, một attacker có thể làm nghẽn toàn bộ pool với nhiều request vừa đủ nhỏ để qua body limit.

Nên:

~~~text
Authenticated ingress
  -> rate/concurrency limits
  -> bounded queue
  -> finite worker pool
  -> parser policy + resource limits
  -> result or controlled rejection
~~~

Khi quá tải, từ chối sớm thay vì tạo queue vô hạn.

## 17. Test oracle: không cần tạo bom thực sự

**Test oracle** là tiêu chí định trước để biết parser đúng hoặc sai.

Với endpoint **không hỗ trợ DTD**, oracle mạnh nhất là:

~~~text
Input: XML nhỏ có DOCTYPE khai báo một entity

Expected:
  Parser từ chối DOCTYPE
  Không trả document được chấp nhận cho business logic
  Không gọi external resolver
  Không fallback sang parser có quyền rộng
  Không có CPU/memory bất thường
~~~

Bạn không cần tạo một tài liệu mở rộng tới gigabyte để chứng minh **DTD rejection**. Test hành vi từ chối một DTD nhỏ đã đủ kiểm tra chính sách này.

### 17.1. Fixture hợp lệ

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<record>
  <id>42</id>
  <name>Minh &amp; Lan</name>
</record>
~~~

Kỳ vọng: parser thành công và application mapping đọc đúng id/name. Việc hỗ trợ XML predefined entities vẫn hoạt động.

### 17.2. Fixture bị từ chối

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE record [
  <!ENTITY label "sample">
]>
<record>&label;</record>
~~~

Kỳ vọng: parser có chính sách **cấm DTD** từ chối, dù entity chỉ dài vài ký tự.

### 17.3. Fixture lồng nhẹ để kiểm tra expansion policy

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE record [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;">
]>
<record>&b;</record>
~~~

Đây cũng là fixture nhỏ, không gây DoS. Với policy cấm DTD, kết quả là **reject**. Với use case ngoại lệ cho DTD, kiểm tra expanded size/count/depth policy theo giới hạn **rất thấp của test environment**.

### 17.4. Fixture XML malformed

~~~xml
<record><name>Minh</record>
~~~

Kỳ vọng: lỗi cú pháp có kiểm soát, không trả partial result cho business logic.

### 17.5. Không chạy payload quá tải trên production

Không dùng “test bằng cách ép parser OOM” trên server hoặc CI dùng chung. Thay vào đó:

- Hạ quota trong test environment;
- Dùng số node/chars chỉ nhỉnh hơn quota;
- Dùng mock worker để mô phỏng timeout;
- Dùng fake resolver ghi số lần được gọi;
- Đặt giới hạn CPU/RAM thật trên sandbox test;
- Test với document hợp lệ và bị từ chối;
- Đo metrics, không dựa vào việc máy bị treo.

Một bài kiểm thử tốt chứng minh **policy được thực thi**, không phá tài nguyên thật.

## 18. Ma trận kiểm thử Billion laughs và XML parser

| ID | Nhóm | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| BL-01 | Hợp lệ | XML cơ bản không có DTD | Parse thành công |
| BL-02 | Hợp lệ | XML chứa &amp; | Giải mã đúng |
| BL-03 | DTD | DOCTYPE + entity đơn giản | Reject khi policy cấm DTD |
| BL-04 | DTD | Internal DTD lồng hai mức nhỏ | Reject |
| BL-05 | DTD | DOCTYPE có entity không dùng | Vẫn reject |
| BL-06 | DTD | External DTD identifier | Reject, không resolve |
| BL-07 | External | External general entity | Không đọc file/URL |
| BL-08 | External | External parameter entity | Không đọc file/URL |
| BL-09 | Syntax | Malformed tags | Lỗi có kiểm soát |
| BL-10 | Encoding | UTF-8 Unicode hợp lệ | Parse đúng |
| BL-11 | Encoding | Bytes/encoding không hợp lệ | Từ chối |
| BL-12 | Input | XML vượt byte limit | Từ chối trước parse |
| BL-13 | Input | XML đúng byte limit | Theo boundary contract |
| BL-14 | Complexity | Element nesting vượt quota | Từ chối |
| BL-15 | Complexity | Nhiều element nhỏ | Count/resource limit |
| BL-16 | Complexity | Text node rất dài | Character limit |
| BL-17 | Complexity | Quá nhiều attributes | Limit hoặc schema reject |
| BL-18 | Entity | Expansion count vượt test quota nhỏ | Reject khi DTD ngoại lệ |
| BL-19 | Entity | Total expanded size vượt quota nhỏ | Reject |
| BL-20 | Entity | Entity nesting depth vượt quota nhỏ | Reject |
| BL-21 | Java DOM | Cấm DOCTYPE đúng provider | Reject DTD fixture |
| BL-22 | Java SAX | Cấu hình độc lập | Cùng policy |
| BL-23 | Java StAX | SUPPORT_DTD/external policy | Được kiểm chứng |
| BL-24 | Python | defusedxml forbid_dtd | Reject |
| BL-25 | .NET | DtdProcessing.Prohibit | Reject |
| BL-26 | lxml | Cấu hình parser riêng | Đúng contract đã xác minh |
| BL-27 | Config | Security feature unsupported | Fail closed |
| BL-28 | Dependency | Library parse lại raw XML | Không bypass |
| BL-29 | XSLT | External stylesheet/DTD access | Bị chặn/allowlist |
| BL-30 | Schema | External schema resolver | Bị chặn/allowlist |
| BL-31 | SOAP | Request chứa DOCTYPE | SOAP stack reject |
| BL-32 | SAML | Assertion chứa DOCTYPE | Parser reject, auth vẫn riêng |
| BL-33 | SVG | Uploaded SVG có DTD | Reject theo policy |
| BL-34 | Archive | ZIP giải nén vượt quota | Reject trước parse |
| BL-35 | OOXML | XML part có DTD | Reject |
| BL-36 | Queue | XML gửi từ partner | Vẫn dùng parser an toàn |
| BL-37 | Worker | Parse timeout | Không giữ job vô hạn |
| BL-38 | Worker | CPU/memory vượt quota | Worker được cách ly |
| BL-39 | Concurrency | Nhiều XML job cùng lúc | Queue/backpressure hoạt động |
| BL-40 | Error | Parser reject DTD | Không fallback permissive |
| BL-41 | Error | Lỗi parse | Không tiết lộ stack trace/secret |
| BL-42 | Tenant | XML chứa record tenant khác | Authorization từ chối |
| BL-43 | Output | XML-to-JSON tạo kết quả lớn | Output quota |
| BL-44 | Logging | XML chứa PII | Không log full payload |
| BL-45 | Upgrade | JDK/library/parser version đổi | Regression PASS |
| BL-46 | Legacy | Trusted DTD catalog hợp lệ | Parse đúng trong quota |
| BL-47 | Legacy | Unknown DTD identifier | Reject |
| BL-48 | Legacy | External URI ngoài catalog | Reject |
| BL-49 | Legacy | Entity expansion vượt quota | Reject bằng fixture nhỏ |
| BL-50 | Policy | XML hợp lệ bị từ chối vì quota | Lỗi rõ, không tự nới quyền |

### 18.1. Mỗi test phải nêu rõ policy

Không thể có một expected result chung cho mọi XML processor.

Ví dụ:

- Với endpoint **không cho phép DTD**, mọi DOCTYPE là invalid.
- Với endpoint legacy đã duyệt **một DTD cụ thể**, DOCTYPE được chấp nhận chỉ khi phù hợp allowlist và hạn mức.
- Với output XML, một ký tự **&** cần escape phù hợp, không liên quan DTD do client định nghĩa.

Ghi rõ parser version, môi trường, route/use case, kích thước input, identity và expected behavior cho mỗi case.

### 18.2. Kiểm tra resolver không được gọi

Có thể dùng **fake resolver** trong test để đếm số lần parser cố truy cập external DTD/entity. Với policy không cần external resolution, expected count là **0**. Đây là một bài kiểm tra quan trọng ngay cả khi XML cuối cùng parse thất bại.

Không cần thực hiện kết nối thật tới hệ thống nội bộ để chứng minh external access bị chặn.

### 18.3. Kiểm tra resource quotas

Trong staging/CI cô lập, có thể đặt:

- Input limit nhỏ;
- Max document chars thấp;
- Parser-specific entity limits thấp;
- Worker memory/CPU quota thấp có kiểm soát;
- Deadline ngắn nhưng đủ cho fixture hợp lệ.

Sau đó dùng XML chỉ **nhỉnh hơn ngưỡng** để xem ứng dụng reject đúng, không làm cạn tài nguyên. Tránh tăng payload dần tới khi host treo.

## 19. Giám sát và xử lý lỗi

Một parser có thể bị chặn đúng policy nhưng endpoint vẫn phát sinh lượng lỗi lớn hoặc queue bị nghẽn. Nên thu metrics:

| Metric | Ý nghĩa |
| --- | --- |
| **xml_input_bytes** | Kích thước raw input |
| **xml_parse_duration_ms** | Thời gian parse |
| **xml_rejected_doctype_total** | Tần suất DOCTYPE bị từ chối |
| **xml_rejected_entity_limit_total** | Vượt entity limits |
| **xml_rejected_size_total** | Vượt byte/document quota |
| **xml_parser_errors_total** | XML syntax/config errors |
| **xml_worker_cpu_ms** | CPU theo job |
| **xml_worker_peak_memory_bytes** | Memory peak |
| **xml_worker_timeout_total** | Worker timeout |
| **xml_queue_depth** | Job đang chờ |
| **xml_queue_wait_ms** | Thời gian chờ |
| **xml_archive_expanded_bytes** | Tổng bytes sau giải nén nếu có |
| **xml_output_bytes** | Kích thước output |

### 19.1. Không log payload XML nguyên vẹn

XML có thể mang dữ liệu cá nhân, bí mật, assertion hoặc thông tin khách hàng. Logging full payload khi parser lỗi có thể tạo rò rỉ hoặc log amplification.

Nên ghi:

~~~json
{
  "requestId": "req-example",
  "parserPolicy": "xml-no-dtd-v1",
  "inputBytes": 2048,
  "reason": "doctype_rejected",
  "durationMs": 2
}
~~~

Đây là ví dụ minh họa, không phải kết quả đo thật. Không trả stack trace parser, local filesystem paths hoặc nội dung sensitive entity trong response.

### 19.2. Phân biệt lỗi bảo mật và lỗi dữ liệu

- **Malformed XML**: không đúng cú pháp.
- **DTD rejected**: vi phạm chính sách nhận XML.
- **Expansion/resource limit**: vượt ngân sách.
- **Parser feature unsupported**: lỗi cấu hình/deployment.
- **Schema/business validation**: tài liệu parse được nhưng sai contract.
- **Authorization**: không có quyền với dữ liệu hoặc hành động.

Sự phân loại này giúp client sửa payload hợp lệ, đồng thời đội vận hành không vô tình tắt security settings chỉ để giảm lỗi 4xx.

### 19.3. Dấu hiệu bất thường

Cảnh báo có thể dựa trên:

- Tỷ lệ DOCTYPE rejection tăng;
- XML đầu vào nhỏ nhưng CPU sử dụng cao;
- Worker timeout/OOM thường xuyên;
- Queue depth tăng đột biến;
- Một partner gửi liên tục tài liệu sai policy;
- Sau nâng parser, các fixture DTD nhỏ bất ngờ được chấp nhận;
- File import SVG/OOXML phát sinh memory spike.

**HTTP response 400 không chứng minh parser đã được bảo vệ**, nếu lỗi chỉ trả sau một thời gian tiêu tốn tài nguyên lớn. Đo cả thời gian, CPU và worker liveness.

## 20. Những sai lầm thường gặp

### “Tắt external entities là đủ ngăn Billion laughs”

Không đúng. Internal general entity expansion có thể xảy ra mà không cần network/file. Cần cấm DTD khi không dùng hoặc áp expansion limits đầy đủ.

### “XML gốc chỉ vài KiB nên không thể gây DoS”

Sai. Raw bytes không phản ánh expanded text size hay parser work. Phải đặt các giới hạn ở nhiều tầng.

### “Streaming parser không bao giờ OOM”

Không chắc. Nó vẫn có thể mở rộng entity, gọi callbacks quá nhiều hoặc làm downstream tích lũy dữ liệu. Cần resource quotas.

### “Đã bật FEATURE_SECURE_PROCESSING thì toàn bộ parser đều an toàn”

Không có bảo đảm chung cho mọi provider/API/version. Cần feature cấm DOCTYPE hoặc chính sách phù hợp và kiểm thử hành vi thực.

### “setExpandEntityReferences(false) đồng nghĩa cấm DTD”

Không. Nó ảnh hưởng cách DOM biểu diễn entity references ở một số provider; không thay parser-level DTD rejection.

### “Chặn egress network là hết XML bomb”

Không. Internal entity expansion không dùng mạng. Đồng thời một parser được phép đọc file local vẫn có bề mặt XXE khác.

### “XML Schema validation xử lý hết vấn đề”

Không. Parser có thể xử lý DTD/entity trước khi tới schema validator. Cần bảo vệ ngay tại parser.

### “Khi XML có DOCTYPE lỗi, thử lại bằng parser permissive”

Đây là anti-pattern **fail open**. Nếu DTD bị cấm theo contract, hãy từ chối thay vì thay policy theo input.

### “defusedxml cho phép chấp nhận XML vô hạn”

Không. Cấm entity nguy hiểm không chặn mọi dạng XML quá lớn hoặc sâu. Cần quota độc lập.

### “Phải tạo payload hàng tỷ ký tự để test”

Không. Một fixture DTD nhỏ đủ kiểm tra parser cấm DOCTYPE. Test phá tài nguyên thật không cần thiết và gây gián đoạn.

### “Memory dùng luôn bằng expanded bytes”

Không. Parser có thể tạo objects, strings và buffers phụ. Cần đo tài nguyên thực nếu xác định quota.

### “XML chỉ tồn tại trong endpoint application/xml”

Không. SOAP, SAML, SVG, RSS, tài liệu văn phòng, XSLT, schema và integration libraries đều có thể đọc XML.

### “Đối tác gửi XML nên mặc định trusted”

Không. Dữ liệu từ partner vẫn có thể sai hoặc bị sửa. Trust relationship không thay security parser configuration.

### “Cấm DTD là đã chữa mọi injection qua XML”

Không. XPath/XQuery injection, XML signature wrapping, XSLT extensions, authorization và downstream HTML/SQL contexts cần phòng vệ riêng.

### “HTTP timeout bảo đảm parser đã dừng”

Không. Caller có thể ngừng chờ nhưng worker vẫn chạy. Cần cancellation có kiểm chứng và worker lifecycle/resource controls.

## 21. Checklist review pull request

- [ ] Đã inventory mọi điểm XML parser: API, SOAP/SAML, RSS, SVG, queue, file, archive và dependencies.
- [ ] Đã xác định nghiệp vụ có thật sự cần DTD hay không.
- [ ] Khi không cần, parser cấm DOCTYPE bằng feature/API có ngữ nghĩa rõ.
- [ ] External general/parameter entity resolution bị vô hiệu hóa nếu không cần.
- [ ] External DTD/schema/stylesheet access bị cấm hoặc allowlist theo từng API.
- [ ] Không dùng no_network, Content-Length hoặc regex pre-scan làm hàng rào chính.
- [ ] Không xem setExpandEntityReferences(false) hoặc một secure-processing flag là đủ.
- [ ] Parser feature không hỗ trợ gây **fail closed**.
- [ ] Byte limit áp trước parse.
- [ ] Expansion size/count/depth limits được kiểm chứng nếu buộc hỗ trợ DTD.
- [ ] Document chars, element count/depth, attribute và output limits được đặt theo workload.
- [ ] Worker có CPU/memory/time/process quotas và concurrency limit.
- [ ] Worker chỉ có filesystem/network/credentials cần thiết.
- [ ] Parse thành công vẫn phải qua schema/business validation và authorization.
- [ ] Không parse lại raw XML bằng parser yếu ở downstream.
- [ ] SAX/StAX/DOM/XSLT/SchemaFactory được review độc lập theo từng provider.
- [ ] ZIP/OOXML/EPUB extraction limits được áp trước XML parse.
- [ ] Không fallback sang parser permissive khi gặp lỗi XML bị cấm.
- [ ] XML writer/serializer được dùng khi xuất XML từ dữ liệu user.
- [ ] Test XML chuẩn với predefined entities được chấp nhận.
- [ ] Test DOCTYPE/entity nhỏ bị từ chối theo chính sách không DTD.
- [ ] Test external resolver không truy cập file/network ngoài policy.
- [ ] Test malformed, oversized và deeply nested XML theo quota nhỏ.
- [ ] Test đúng parser/version/provider trong môi trường mục tiêu.
- [ ] Sau upgrade JDK/Python/.NET/library, regression vẫn PASS.
- [ ] Có metrics parse time, rejects, worker CPU/RAM, timeouts và queue.
- [ ] Không log XML payload có PII/secret, không lộ stack trace nhạy cảm.
- [ ] QA học thuật và kiểm thử chuyên sâu các giai đoạn sau không bị nhầm với xác minh write/readback Step 4.

## 22. Câu hỏi tự đánh giá

**Câu 1.** Billion laughs khai thác tính năng nào của XML?

**Trả lời:** Entity definitions và references trong DTD được mở rộng nhiều tầng, có thể làm tăng mạnh số ký tự hoặc công việc parser so với kích thước đầu vào.

**Câu 2.** Vì sao vô hiệu hóa network access không tự ngăn Billion laughs?

**Trả lời:** Internal entity definitions nằm ngay trong XML và có thể được expand không cần file/URL bên ngoài.

**Câu 3.** Một parser đã tắt external entities nhưng vẫn chấp nhận internal DTD, có thể gặp entity-expansion DoS không?

**Trả lời:** Có. External entity controls và internal entity expansion limits là những chính sách khác nhau.

**Câu 4.** Entity gốc dài 2 ký tự, mỗi tầng lặp ba lần trong hai tầng thì kết quả dài bao nhiêu?

**Trả lời:** 2 × 3² = 18 ký tự theo mô hình đơn giản.

**Câu 5.** Tại sao Content-Length không thể thay total expanded entity size?

**Trả lời:** Content-Length đo bytes trước khi parse, không đo lượng text mà parser tạo ra do expansion.

**Câu 6.** Với API cấm DTD, fixture XML chỉ khai báo một entity dài vài ký tự có đủ để test policy không?

**Trả lời:** Đủ. Vì contract là từ chối mọi DOCTYPE, không cần tạo khối lượng mở rộng lớn để chứng minh parser chặn DTD.

**Câu 7.** setExpandEntityReferences(false) có thể thay parser-level DTD prohibition không?

**Trả lời:** Không. Nó có ngữ nghĩa liên quan DOM entity references và phụ thuộc implementation; cần kiểm soát DOCTYPE tại parser.

**Câu 8.** SAX hoặc StAX có tự động miễn nhiễm với Billion laughs không?

**Trả lời:** Không. Dù không giữ toàn bộ DOM, parser streaming vẫn có thể expand entities và tốn CPU/output nếu chưa hạn chế.

**Câu 9.** Vì sao defusedxml không thay thế input byte limit và memory quota?

**Trả lời:** DTD/entity restrictions không ngăn một XML lớn, sâu hoặc quá nhiều yêu cầu đồng thời gây cạn tài nguyên.

**Câu 10.** Nếu phải hỗ trợ DTD legacy, nên áp chính sách nào?

**Trả lời:** Trusted catalog/pinned DTD, external resource allowlist, entity count/size/depth limits, input/resource quotas, worker isolation và tests cho đúng parser version.

**Câu 11.** Tại sao XML schema validation không đủ?

**Trả lời:** Parser có thể xử lý DOCTYPE/entity trước khi schema validation bắt đầu. Security policy phải có hiệu lực ngay ở parser.

**Câu 12.** Một file DOCX/OOXML liên quan XML bomb như thế nào?

**Trả lời:** File có thể là archive chứa XML parts. Importer cần giới hạn giải nén và áp DTD/entity policy khi parse từng part.

**Câu 13.** Vì sao HTTP timeout không chứng minh XML parser đã ngừng chạy?

**Trả lời:** Gateway có thể chỉ ngừng chờ; worker vẫn xử lý và giữ CPU/memory. Cần kiểm tra cancellation và lifecycle thực tế.

**Câu 14.** Chặn Billion laughs đã đủ để bảo đảm mọi XML input an toàn chưa?

**Trả lời:** Chưa. Cần thêm kiểm soát XXE external access, XPath/XQuery, XSLT, schema, input/output quotas, authorization và downstream encoding.

**Câu 15.** Cách kiểm thử nào giúp an toàn hơn việc tạo một payload mở rộng hàng tỷ ký tự?

**Trả lời:** Dùng fixture DTD/entity nhỏ để test rejection; nếu kiểm tra quotas, hạ ngưỡng trong môi trường cô lập và tạo XML chỉ nhỉnh hơn giới hạn.

## Kết luận

**Billion laughs là XML entity-expansion DoS**, trong đó dữ liệu XML ban đầu nhỏ có thể chỉ ra một khối lượng công việc rất lớn khi parser mở rộng các entity DTD tham chiếu lồng nhau. Đừng nhầm lẫn **internal entity expansion** với **external entity resolution**, cũng đừng đồng nhất **raw XML bytes** với **expanded text và memory cost**.

Đối với XML không cần DTD, biện pháp ưu tiên là **từ chối DOCTYPE ở XML parser**, hạn chế external resources và xác minh bằng fixture DTD nhỏ. Với DTD ngoại lệ, phải có trusted catalog, giới hạn count/size/depth, worker resource quotas và policy rõ. Những đường parse XML trong SOAP, SAML, SVG, XSLT và tài liệu văn phòng đều cần review. **Không chờ đến khi tài nguyên cạn mới biết hệ thống có lỗ hổng**: cấu hình fail closed, kiểm thử từ chối ở mức nhỏ và giám sát thực tế là cách phòng vệ hiệu quả.

