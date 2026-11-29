# Kiểm thử tương thích trước khi áp dụng cấu hình bảo mật

Áp dụng cấu hình bảo mật XML nghiêm ngặt có thể làm thay đổi hành vi của parser, schema validator, XSLT transformer và ứng dụng vốn dựa vào DTD hoặc tài nguyên bên ngoài. Cấu hình mới cũng có thể làm lộ khác biệt giữa các JDK, bản cập nhật JDK và provider XML. Vì vậy, trước khi triển khai, cần kiểm thử một ma trận tương thích có đầu vào đại diện, kết quả mong đợi, dấu hiệu bảo mật và tiêu chí rollout rõ ràng.

Mục tiêu là xác nhận đồng thời hai điều:

- Tài liệu hợp lệ mà nghiệp vụ cần vẫn được xử lý đúng với dữ liệu đầu ra tương đương.
- Payload nguy hiểm, tài nguyên ngoài allowlist và đầu vào vượt giới hạn bị từ chối theo dự kiến, không phát sinh truy cập mạng hoặc rò rỉ file.

Bài này sử dụng JAXP và tài liệu Oracle JDK 27 hiện hành. Các API JAXP chuẩn ổn định; một số thuộc tính giới hạn có tiền tố `jdk.xml` là đặc thù của JDK. Không dùng cơ chế cũ hoặc giảm bảo vệ toàn cục để xử lý lỗi tương thích.

## 1. Vì sao phải kiểm thử trước?

JAXP gồm nhiều API có đường xử lý và factory riêng:

| Chức năng | API/factory thường gặp | Rủi ro cần kiểm thử |
|---|---|---|
| Parse DOM | `DocumentBuilderFactory` | DTD, external entity, XInclude, độ sâu và số thuộc tính |
| Parse SAX | `SAXParserFactory` | External entity, DTD, resolver và giới hạn entity |
| Parse streaming | `XMLInputFactory` (StAX) | DTD, external entity, access properties và hành vi streaming |
| Validate XSD | `SchemaFactory`, `Validator` | `import`/`include`, schemaLocation, resolver và giới hạn schema |
| Transform XSLT | `TransformerFactory` | stylesheet import/include, `document()`, extension functions |
| XPath | `XPathFactory` | XPath expression limits và extension functions |
| Catalog | `CatalogResolver`, `CatalogFeatures` | Ánh xạ định danh cũ sang tài nguyên local, xử lý catalog miss |

Không thể kết luận toàn hệ thống an toàn chỉ vì một bài test DOM thành công. Một ứng dụng có thể parse đầu vào bằng StAX, validate bằng SchemaFactory và transform bằng TransformerFactory; từng processor phải được cấu hình và kiểm thử theo chức năng nó thực hiện.

Các thay đổi có thể đến từ:

- JDK mới áp dụng giới hạn xử lý chặt hơn.
- JDK update thay đổi implementation hoặc sửa lỗi parser.
- Provider bên thứ ba có mặc định, mức hỗ trợ property và thông báo lỗi khác JDK built-in.
- Classpath, module path hoặc thread context class loader làm factory chọn provider khác.
- Ứng dụng đang dựa vào DTD, XSD, stylesheet hoặc entity được tải từ URL/file bên ngoài.
- Resolver hoặc catalog cũ âm thầm cho phép tiếp tục khi không tìm thấy tài nguyên.

Kiểm thử phải ghi lại JDK, provider, cấu hình bảo mật và loại payload để có thể giải thích sự khác biệt.

## 2. Phân biệt FSP, external access và processing limits

### Feature for Secure Processing (FSP)

`XMLConstants.FEATURE_SECURE_PROCESSING` (FSP) là chỉ thị bảo mật chuẩn của JAXP. Khi bật tường minh qua factory, JDK áp dụng các hạn chế bảo mật liên quan, gồm processing limits, external access restrictions, hạn chế parser bên thứ ba trong một số processor và tắt extension functions theo chính sách của JDK.

Ví dụ với DOM:

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultNSInstance();
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true);

Không suy luận rằng external access đã bị khóa chỉ vì FSP đang bật mặc định. Trong JDK 27, một số factory bật FSP mặc định, nhưng external access properties mặc định vẫn cho phép mọi protocol nếu không có cấu hình hạn chế. Muốn chặn truy cập ngoài, cần đặt FSP tường minh hoặc cấu hình external access properties cụ thể.

StAX không hỗ trợ FSP. Với `XMLInputFactory`, phải kiểm soát DTD và external access bằng các thuộc tính tương ứng.

### External Access Properties (EAP)

Ba thuộc tính chuẩn được định nghĩa trong `XMLConstants`:

| Thuộc tính | Kiểm soát |
|---|---|
| `XMLConstants.ACCESS_EXTERNAL_DTD` | External DTD và external entity |
| `XMLConstants.ACCESS_EXTERNAL_SCHEMA` | Tài nguyên từ schemaLocation, XSD import và include |
| `XMLConstants.ACCESS_EXTERNAL_STYLESHEET` | Stylesheet processing instruction, XSLT import/include và `document()` |

Giá trị là danh sách protocol phân cách bằng dấu phẩy, ví dụ `file`, `http`, `https`, `jar:file` hoặc `all`. Chuỗi rỗng có nghĩa không cho phép protocol nào. Trên JDK, mặc định của ba EAP là `all`.

Với đầu vào không tin cậy, chính sách thường bắt đầu bằng:

    javax.xml.accessExternalDTD=
    javax.xml.accessExternalSchema=
    javax.xml.accessExternalStylesheet=

Không dùng `file` như một giá trị “an toàn” chung. Cho phép `file` có thể khiến XML đọc file local mà tiến trình có quyền truy cập. Chỉ cho phép protocol khi nghiệp vụ thật sự cần và đã giới hạn bằng resolver/catalog phù hợp.

### Processing limits

FSP và processing limits giúp hạn chế XML bomb, entity expansion, tài liệu quá sâu hoặc schema quá phức tạp. JDK 27 có các mặc định quan trọng sau:

| Property | Mục đích | Default JDK 27 |
|---|---|---:|
| `jdk.xml.entityExpansionLimit` | Số lần entity expansion | 2500 |
| `jdk.xml.elementAttributeLimit` | Số thuộc tính tối đa trên một element | 200 |
| `jdk.xml.entityReplacementLimit` | Tổng số node trong các entity reference | 100000 |
| `jdk.xml.maxElementDepth` | Độ sâu element tối đa | 100 |
| `jdk.xml.maxGeneralEntitySizeLimit` | Kích thước tối đa của một general entity | 100000 |
| `jdk.xml.maxParameterEntitySizeLimit` | Kích thước tối đa của parameter entity | 15000 |
| `jdk.xml.totalEntitySizeLimit` | Tổng kích thước các entity | 100000 |
| `jdk.xml.maxXMLNameLimit` | Độ dài tên XML, attribute, prefix và URI | 1000 |
| `jdk.xml.maxOccurLimit` | Số node content model khi xử lý XSD maxOccurs | 5000 |

Đây là giá trị mặc định của JDK 27, không phải ngưỡng phù hợp cho mọi hệ thống. Cần đo corpus hợp lệ của ứng dụng và chọn ngưỡng vừa đủ. Giá trị bằng hoặc nhỏ hơn 0 có nghĩa không giới hạn đối với các processing limit dạng số; không dùng cách này để làm mất giới hạn bảo vệ.

Các ngưỡng mặc định đã thay đổi giữa các JDK. Ví dụ, JDK 27 có giới hạn độ sâu mặc định 100, trong khi một số JDK cũ để giá trị 0 (không giới hạn) cho thuộc tính này. Vì vậy, một tài liệu từng parse thành công có thể bị từ chối sau nâng cấp.

## 3. Chính sách DTD và xử lý tài liệu legacy

JDK 27 có property `jdk.xml.dtd.support` với ba giá trị:

| Giá trị | Hành vi |
|---|---|
| `allow` | Tiếp tục xử lý DTD; đây là mặc định |
| `ignore` | Bỏ qua DTD |
| `deny` | Từ chối tài liệu có DTD như một lỗi |

Property này được hỗ trợ cho DOM, SAX, StAX, validation và transform, đồng thời có thể cấu hình bằng system property hoặc JAXP configuration file. Nếu ứng dụng không cần DTD, hãy kiểm thử với `deny`.

Nếu tài liệu legacy cần DTD để khai báo entity hoặc mô hình nội dung, đừng lập tức mở lại external DTD từ Internet. Trước tiên:

1. Thu thập danh sách public ID/system ID mà tài liệu thực tế tham chiếu.
2. Xác minh DTD nào là dependency nghiệp vụ cần giữ.
3. Đưa DTD tin cậy vào kho tài nguyên nội bộ có version và checksum.
4. Tạo XML Catalog hoặc resolver chỉ ánh xạ các identifier đã duyệt.
5. Giữ external access bị khóa; kiểm thử cả catalog hit và catalog miss.

Nếu dùng `jdk.xml.dtd.support=deny`, mọi tài liệu có DOCTYPE sẽ bị từ chối. Nếu cần internal DTD hoặc catalog mapping, profile tương thích có thể dùng `allow` nhưng vẫn khóa EAP và chỉ giải quyết tài nguyên qua catalog/resolver allowlist. Đây là quyết định theo loại dữ liệu, không phải lý do để bật mọi external protocol.

Lưu ý: `jdk.xml.dtd.support` bổ sung cho các cờ parser-specific như `disallow-doctype-decl` của DOM/SAX và `XMLInputFactory.SUPPORT_DTD` của StAX. Nếu đã đặt các cờ parser-specific này, chúng có thể làm property tổng quát `jdk.xml.dtd.support` không còn hiệu lực. Chọn một cơ chế rõ ràng và xác minh trạng thái thực tế.

## 4. Cấu hình nghiêm ngặt dùng để kiểm thử

Oracle JDK 27 cung cấp template:

    <java.home>/conf/jaxp-strict.properties.template

Template này có các thiết lập XML chặt hơn để phát hiện parser đang tải DTD qua mạng, phụ thuộc extension function hoặc dựa vào tài nguyên ngoài. Dùng nó như một profile kiểm thử trước khi chọn làm cấu hình triển khai.

Quy trình:

1. Copy `<java.home>/conf/jaxp-strict.properties.template` thành một file `.properties` riêng trong thư mục cấu hình của ứng dụng.
2. Lưu file dưới dạng artifact có version và checksum; không sửa trực tiếp file trong JDK.
3. Chạy ứng dụng với system property trỏ tới file đó:

    java -Djava.xml.config.file=/opt/app/config/jaxp-strict.properties -jar app.jar

Trên Windows, dùng đường dẫn tuyệt đối phù hợp, ví dụ:

    java -Djava.xml.config.file=D:\app\config\jaxp-strict.properties -jar app.jar

JAXP đọc file cấu hình khi khởi tạo lần đầu. Nếu factory đã được tạo trước khi property được đặt, việc thay đổi property hoặc file sau đó không bảo đảm có hiệu lực. Cần khởi động tiến trình mới cho mỗi biến thể kiểm thử.

### Thứ tự ưu tiên cấu hình

Từ cao xuống thấp:

1. Property được đặt trực tiếp trên factory hoặc processor.
2. System property.
3. File do `java.xml.config.file` chỉ định.
4. `<java.home>/conf/jaxp.properties`.
5. Giá trị mặc định; FSP có thể áp dụng giá trị bảo vệ chặt hơn.

Điều này có nghĩa một lệnh khởi chạy đặt EAP rỗng vẫn có thể bị code ứng dụng ghi đè bằng `factory.setAttribute(...)`. Ngược lại, cấu hình toàn JVM không tự bảo đảm mọi factory của thư viện đều dùng cùng policy nếu code hoặc provider có cách thiết lập riêng.

System properties nên được đặt trước khi tạo JAXP factory đầu tiên. File `jaxp.properties` được đọc một lần và cache. Vì vậy, kiểm thử cấu hình phải dùng process mới, ghi lại nguồn cấu hình và xác minh giá trị trên từng factory quan trọng.

### Cấu hình theo phạm vi factory

Nếu có thể sửa code, thiết lập policy ngay tại factory giúp phạm vi rõ ràng:

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultNSInstance();
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    factory.setAttribute("jdk.xml.entityExpansionLimit", "2500");
    factory.setAttribute("jdk.xml.maxElementDepth", "100");

    DocumentBuilder builder = factory.newDocumentBuilder();

Đây là ví dụ cho DOM với JDK built-in provider. Nếu một thuộc tính bảo mật bắt buộc không được provider nhận diện hoặc không hỗ trợ, hãy coi đó là lỗi cấu hình và dừng xử lý. Không bắt exception rồi tiếp tục parse bằng factory chưa được bảo vệ.

Với StAX, FSP không được hỗ trợ. Cần kiểm thử riêng EAP và chính sách DTD trên `XMLInputFactory`; không giả định cấu hình DOM tự lan sang StAX.

## 5. Provider lookup và khác biệt giữa JDK

Các factory JAXP có thể chọn implementation khác nhau tùy môi trường chạy. Với những factory dùng JAXP lookup, thứ tự tìm provider trong JDK 27 là:

1. System property dành cho factory, ví dụ `javax.xml.parsers.DocumentBuilderFactory`.
2. JAXP configuration file.
3. ServiceLoader, sử dụng thread context class loader hiện tại (hoặc system class loader nếu context loader là null).
4. Implementation mặc định của JDK.

Do đó, thêm một JAR XML parser vào classpath, thay context class loader hoặc cấu hình module có thể làm ứng dụng chọn provider khác. Không giả định `DocumentBuilderFactory.newInstance()` luôn trả về implementation giống nhau trên mọi máy.

Các cách tạo factory cần phân biệt:

| API | Hành vi |
|---|---|
| `DocumentBuilderFactory.newInstance()` | Thực hiện JAXP provider lookup |
| `DocumentBuilderFactory.newDefaultInstance()` | Chọn implementation built-in mặc định của JDK |
| `DocumentBuilderFactory.newInstance(className, classLoader)` | Chọn implementation theo class name và class loader được chỉ định |

Các factory tương ứng của SAX, StAX, Schema, Transformer và XPath cũng có cơ chế lookup được mô tả trong module `java.xml`.

JDK 27 còn có property `jdk.xml.overrideDefaultParser`, mặc định `false`. Nó kiểm soát việc parser bên thứ ba có được dùng để thay parser mặc định trong các hoạt động Transformer, Validation và XPath hay không. Nếu ứng dụng bật property này hoặc dựa vào behavior của provider bên thứ ba, phải có bộ test riêng cho provider đó.

### Thông tin cần ghi lại cho mỗi lần chạy

- `Runtime.version()` và output đầy đủ của `java -version`.
- Tên class của từng factory thực tế.
- Tên module và package implementation nếu có.
- Version artifact của provider bên thứ ba.
- Classpath, module path và thread context class loader có liên quan.
- Giá trị hash của JAXP configuration file.
- Các JAXP properties/feature đã được thiết lập trong code.

Không chỉ ghi “đang dùng JDK 27”. Hai process cùng JDK có thể chạy provider khác nhau hoặc nhận cấu hình khác nhau.

## 6. Xây dựng corpus kiểm thử

Corpus cần đại diện cho dữ liệu thật và các kiểu tấn công có thể gặp. Mỗi file test nên có mã định danh, nguồn gốc, kích thước, đặc tính XML, kết quả mong đợi và mức độ nhạy cảm.

Nên chia corpus thành các nhóm:

| Nhóm | Ví dụ | Mục tiêu |
|---|---|---|
| XML hợp lệ cơ bản | XML không DTD, namespace, attribute, CDATA | Xác nhận hành vi thông thường không đổi |
| XML nghiệp vụ legacy | DOCTYPE, entity nội bộ, DTD cũ | Xác định dependency cần migrate |
| External resource | External DTD, entity, XSD import/include, XSL include | Xác nhận allowlist và catalog |
| Payload độc hại | XXE, billion laughs, external parameter entity | Xác nhận từ chối và không có side effect |
| Payload quá giới hạn | XML sâu, nhiều attribute, entity lớn, schema phức tạp | Xác nhận processing limits |
| Payload không hợp lệ | XML malformed, encoding sai, schema invalid | Xác nhận lỗi parse/validation ổn định |
| Payload sát biên | Kích thước/độ sâu ngay dưới, đúng bằng và vượt giới hạn | Xác nhận boundary behavior |
| Provider-specific | Cùng corpus trên JDK built-in và provider được hỗ trợ | Phát hiện sai khác implementation |

Không chỉ lưu một vài file mẫu “đại diện”. Hãy lấy dữ liệu đã được làm sạch từ production hoặc staging, đồng thời bổ sung payload tổng hợp để kiểm tra các trường hợp nguy hiểm mà production có thể chưa gặp.

## 7. Ma trận kiểm thử tương thích XML/JAXP

Ma trận dưới đây là baseline cho hệ thống xử lý XML không cần truy cập tài nguyên tùy ý. Điều chỉnh expected behavior theo hợp đồng nghiệp vụ đã được duyệt.

| ID | Payload/đường xử lý | Kỳ vọng trong strict profile | Bằng chứng bảo mật |
|---|---|---|---|
| XML-01 | XML hợp lệ, không DOCTYPE, không external reference | Accept; nội dung nghiệp vụ giữ nguyên | Không có external resource request |
| XML-02 | XML có namespace, CDATA, comment, encoding hợp lệ | Accept; dữ liệu parse tương đương baseline | Không phát sinh truy cập ngoài |
| DTD-01 | DOCTYPE nội bộ khi policy là `deny` | Reject như lỗi DTD | Không xử lý DTD |
| DTD-02 | DOCTYPE khi policy là `ignore` | Bỏ qua DTD; accept chỉ khi nội dung còn hợp lệ sau khi bỏ qua | Không resolve tài nguyên ngoài |
| DTD-03 | DTD nội bộ được nghiệp vụ cho phép | Accept chỉ trong profile DTD đã duyệt | Không truy cập external DTD |
| XXE-01 | External DTD qua HTTP/HTTPS | Reject hoặc không resolve theo policy | HTTP server test không nhận request |
| XXE-02 | External entity trỏ tới file sentinel local | Không đọc hoặc trả nội dung file | Marker bí mật không xuất hiện trong kết quả/log |
| XXE-03 | External general/parameter entity | Reject theo DTD/EAP/resolver policy | Không có network/file access |
| XMLBOMB-01 | Billion laughs/entity expansion lớn | Reject khi vượt limit | Lỗi limit; CPU và memory nằm trong ngân sách |
| XSD-01 | XSD import/include nằm trong catalog allowlist | Accept nếu schema và tài liệu hợp lệ | Chỉ đọc tài nguyên local được ánh xạ |
| XSD-02 | XSD import/include tới URL không nằm trong catalog | Reject | Không có outbound request |
| XSL-01 | XSL import/include được catalog ánh xạ | Accept nếu stylesheet hợp lệ | Không truy cập URL ngoài allowlist |
| XSL-02 | XSLT document() tới URL ngoài | Reject hoặc resolver trả lỗi | Không có outbound request |
| XSL-03 | XSLT extension function | Reject trong profile không cho phép extension | Không thực thi extension code |
| STAX-01 | XML StAX không DTD | Accept | EAP và DTD policy đã được áp dụng |
| STAX-02 | StAX có DTD/external entity | Reject hoặc xử lý theo profile DTD đã duyệt | Không có external access |
| LIMIT-01 | Element depth bằng ngưỡng và vượt ngưỡng | Đạt ngưỡng: theo policy; vượt ngưỡng: reject | Có phân loại lỗi limit |
| LIMIT-02 | Số attribute bằng ngưỡng và vượt ngưỡng | Vượt ngưỡng: reject | Không tăng memory bất thường |
| LIMIT-03 | Entity size/total entity size vượt ngưỡng | Reject | Có mã lỗi limit phù hợp |
| LIMIT-04 | Tên XML vượt maxXMLNameLimit | Reject | Có phân loại lỗi limit |
| LIMIT-05 | XSD maxOccurs tạo content model quá lớn | Reject khi vượt ngưỡng | Schema validation dừng có kiểm soát |
| INVALID-01 | XML malformed hoặc encoding không hợp lệ | Reject | Không có fallback parse lỏng hơn |
| PROVIDER-01 | Cùng payload trên JDK built-in và provider được hỗ trợ | Cùng security outcome đã định nghĩa | Ghi provider và config fingerprint |

Với test DTD, cần phân biệt rõ ba kết quả: từ chối DOCTYPE, bỏ qua DTD và cho phép DTD nội bộ. Chúng không tương đương nhau. Đặc biệt, ignore có thể khiến entity không còn được khai báo và tài liệu sau đó vẫn lỗi vì tham chiếu entity không được giải quyết.

## 8. Kiểm thử giới hạn ở sát biên

Với mỗi processing limit quan trọng, tạo ít nhất ba payload:

1. Dưới giới hạn một khoảng nhỏ.
2. Đúng bằng giới hạn.
3. Vượt giới hạn một đơn vị hoặc một lượng nhỏ.

Ví dụ nếu giới hạn độ sâu là 100:

| Payload | Kết quả mong đợi |
|---|---|
| Độ sâu 99 | Accept nếu nội dung còn hợp lệ |
| Độ sâu 100 | Theo semantics của provider và limit: xác minh có accept ở ngưỡng |
| Độ sâu 101 | Reject vì vượt limit |

Không mặc định mọi property đều đo cùng một đại lượng. Entity expansion count, total entity size, entity replacement node count và kích thước của một entity là các giới hạn khác nhau. Cần tạo payload độc lập để xác định đúng giới hạn gây từ chối.

JDK 27 định nghĩa mã lỗi cho một số processing limit:

| Mã | Nhóm giới hạn |
|---|---|
| JAXP00010001 | EntityExpansionLimit |
| JAXP00010002 | ElementAttributeLimit |
| JAXP00010003 | MaxEntitySizeLimit |
| JAXP00010004 | TotalEntitySizeLimit |
| JAXP00010005 | MaxXMLNameLimit |
| JAXP00010006 | maxElementDepth |
| JAXP00010007 | EntityReplacementLimit |

Hãy phân loại theo exception và mã lỗi nếu provider cung cấp. Không phụ thuộc tuyệt đối vào toàn bộ chuỗi thông báo, vì nội dung message có thể khác theo provider hoặc JDK update.

## 9. Kiểm thử external access, resolver và XML Catalog

EAP chặn protocol không được phép. Tuy nhiên, khi một resolver trả về nguồn tài nguyên khác null, EAP không có tác dụng với tài nguyên mà resolver đó trả về. Điều này có nghĩa resolver/catalog là một ranh giới tin cậy.

Một resolver an toàn cần:

- Chỉ ánh xạ public ID/system ID đã được duyệt.
- Trả về tài nguyên local, bất biến và có version/checksum.
- Từ chối identifier lạ thay vì tự tải URL do payload cung cấp.
- Không tự fallback sang HTTP khi local mapping không tồn tại.
- Ghi nhận catalog hit/miss nhưng không log nội dung nhạy cảm.

JDK có XML Catalog API và built-in catalog. Có thể dùng catalog để hỗ trợ DTD/XSD legacy mà không mở truy cập mạng tùy ý.

Hai thuộc tính resolve cần phân biệt:

| Property | Vai trò |
|---|---|
| javax.xml.catalog.resolve | Chính sách resolve của Catalog API, ví dụ strict |
| jdk.xml.jdkcatalog.resolve | Chính sách built-in catalog của JDK khi không tìm thấy external reference |

Với dữ liệu không được phép fallback, chọn strict để catalog miss phát sinh lỗi thay vì tiếp tục. Kiểm thử cả trường hợp catalog hit, catalog miss, identifier giả mạo và URI có scheme/host khác.

### Kiểm tra side effect thay vì chỉ kiểm tra exception

Tạo HTTP server test ghi lại request và một file sentinel local chứa chuỗi nhận biết. Sau khi chạy payload:

- HTTP server phải không nhận request khi external HTTP bị cấm.
- Parser không được đưa nội dung file sentinel vào DOM, output, exception hoặc log.
- DNS/network telemetry không được cho thấy kết nối ngoài ngoài dự kiến.
- Catalog chỉ được đọc resource local đã ánh xạ.

Một test chỉ xác nhận “parse ném exception” là chưa đủ nếu parser đã đọc resource trước khi thất bại.

## 10. Ma trận JDK và provider

Chạy cùng một corpus, cùng cấu hình policy trên các tổ hợp sau:

| Trục | Các biến thể cần kiểm tra |
|---|---|
| JDK | JDK production hiện tại, JDK update mới nhất của nhánh production, JDK 27 mục tiêu |
| Provider | JDK built-in; từng provider bên thứ ba còn được ứng dụng hỗ trợ |
| Factory lookup | newInstance() với provider lookup; newDefaultInstance()/newDefaultFactory() cho built-in nếu API hỗ trợ |
| Deployment | Classpath; module path; context class loader thực tế của ứng dụng/plugin |
| Processor | DOM, SAX, StAX, Schema/Validator, Transformer, XPath theo các đường code thực tế |
| Policy | Cấu hình production hiện tại; strict template JDK 27; cấu hình đích sau khi đã xử lý legacy |

Không cần kiểm thử mọi tổ hợp nếu một tổ hợp không tồn tại trong deployment. Nhưng mọi provider có thể được chọn trong production phải được kiểm tra.

### Những khác biệt cần so sánh

- Factory class thực tế và provider version.
- Factory có nhận FSP/EAP/processing limit hay không.
- Cách provider xử lý DTD và external entity.
- Cách provider resolve schema import/include và stylesheet import/include.
- Exception class, error code và thời điểm phát sinh lỗi.
- Kết quả parse/transform/validation đối với payload hợp lệ.
- CPU, memory, thời gian xử lý và số lần truy cập resource.

Nếu provider không hỗ trợ một property bảo mật bắt buộc, không bỏ qua lỗi để tiếp tục. Chọn provider khác đã được kiểm thử hoặc thiết kế lại đường xử lý.

## 11. Kiểm tra cấu hình có thực sự được áp dụng

Property có thể bị đặt ở nhiều cấp. Code ứng dụng, system property, file cấu hình và default của JDK có thể tạo kết quả khác nhau.

Để quan sát:

1. Log JDK version/build và tên factory implementation khi khởi động.
2. Ghi hash và đường dẫn logic của JAXP configuration file.
3. Ghi policy profile đang được bật.
4. Ghi các security property quan trọng sau khi tạo factory nếu provider hỗ trợ getter tương ứng.
5. Kiểm thử hành vi thực tế bằng payload probe, không chỉ dựa vào log cấu hình.

Không phải mọi factory đều có getter cho mọi property; cũng không phải provider nào cũng expose giá trị giống JDK built-in. Hành vi kiểm thử là bằng chứng cuối cùng rằng policy có hiệu lực.

Ví dụ DOM:

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultInstance();
    factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    System.out.println(factory.getClass().getName());
    System.out.println(factory.getFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING));

Nếu cần xác minh provider lookup của production, hãy dùng chính API lookup mà production sử dụng và ghi class name. Đừng chỉ test newDefaultInstance() rồi kết luận ứng dụng dùng built-in provider khi production gọi newInstance().

## 12. Xử lý lỗi cấu hình theo nguyên tắc fail closed

Khi cấu hình security property, có thể gặp:

- ParserConfigurationException.
- SAXNotRecognizedException.
- SAXNotSupportedException.
- IllegalArgumentException từ factory/provider.
- FactoryConfigurationError hoặc lỗi khởi tạo provider.

Nếu property bắt buộc không được nhận diện, dừng khởi tạo XML pipeline và báo lỗi cấu hình. Không log warning rồi tạo parser mặc định.

Không làm các việc sau:

- Bắt exception khi set FSP/EAP rồi bỏ qua.
- Nếu strict profile parse thất bại thì tự retry bằng factory khác có external access mở.
- Khi gặp catalog miss thì tải URL gốc.
- Khi payload vượt limit thì đặt limit bằng 0 để parse lại.
- Khi provider không hỗ trợ thuộc tính thì âm thầm chuyển sang provider chưa kiểm thử.

Một payload bị từ chối là kết quả bảo mật có thể mong đợi. Hãy phân loại lỗi rõ ràng để hệ thống không biến nó thành fallback không an toàn.

## 13. Observability trong kiểm thử và production

Để hiểu tác động của policy, cần đo cả kết quả nghiệp vụ và hành vi bảo mật.

| Metric/log | Mục đích |
|---|---|
| Số XML accepted/rejected theo pipeline | Phát hiện tăng tỷ lệ reject |
| Reject reason: malformed, DTD denied, external access denied, processing limit, schema invalid | Phân biệt lỗi dữ liệu và lỗi cấu hình |
| JDK build, provider class/version, policy hash | So sánh môi trường chính xác |
| Parse/validate/transform duration | Phát hiện tăng latency |
| CPU, heap allocation, peak memory | Phát hiện payload làm parser tốn tài nguyên |
| Catalog hit/miss và resolver outcome | Phát hiện dependency legacy chưa được ánh xạ |
| Outbound network attempt và file access test | Xác nhận không có side effect ngoài dự kiến |
| Processing limit error code | Nhận biết giới hạn cụ thể gây reject |

Không ghi toàn bộ XML, secret trong entity hoặc nội dung file external vào log. Với external URI, chỉ ghi loại resource hoặc thông tin đã được làm sạch theo chính sách dữ liệu. Dùng request ID và payload hash nếu cần đối chiếu.

Theo dõi cả số lượng lẫn tỷ lệ. Một tỷ lệ reject thấp vẫn có thể ảnh hưởng một khách hàng hoặc một loại payload quan trọng; phân nhóm theo nguồn dữ liệu, phiên bản schema và luồng nghiệp vụ.

## 14. Quy trình rollout theo giai đoạn

### Giai đoạn 1: Inventory và baseline

- Liệt kê mọi đường parse, validation, transform và XPath.
- Xác định factory/provider thực tế.
- Thu thập corpus payload hợp lệ và legacy.
- Ghi lại JDK, dependency parser, cấu hình và kết quả hiện tại.
- Xác định luồng nào nhận XML từ nguồn không tin cậy.

### Giai đoạn 2: Kiểm thử offline với strict template

- Copy jaxp-strict.properties.template của JDK 27 sang file cấu hình kiểm thử riêng.
- Chạy toàn bộ corpus trên process mới với -Djava.xml.config.file.
- Chạy trong môi trường không có outbound network.
- Ghi lại payload hợp lệ bị reject và payload nguy hiểm bị accept.
- Kiểm tra CPU, memory, latency và error code.

Nếu strict template làm một payload legacy bị reject, xác định chính xác dependency: DTD, schema import, XSL include, extension function hay processing limit.

### Giai đoạn 3: Sửa tương thích

- Ưu tiên bỏ DTD nếu nghiệp vụ không cần.
- Nếu cần DTD/XSD cũ, đưa tài nguyên đã duyệt vào local catalog.
- Thay URL runtime bằng catalog mapping hoặc resolver allowlist.
- Thay extension function bằng logic Java rõ ràng nếu có thể.
- Điều chỉnh một processing limit cụ thể chỉ sau khi đo payload hợp lệ lớn nhất và đánh giá tài nguyên.
- Giữ nguyên các EAP đang chặn tài nguyên không được phép.

Không nới tất cả giới hạn cùng lúc. Mỗi thay đổi cần gắn với một nhóm payload, một giá trị đo được và một người chịu trách nhiệm.

### Giai đoạn 4: Canary trên staging

- Dùng cùng JDK/provider/configuration artifact dự kiến cho production.
- Chạy traffic đã được làm sạch hoặc replay từ corpus.
- Giám sát reject rate, catalog miss, latency, memory và network attempt.
- Kiểm tra business output bằng so sánh kết quả chuẩn hóa.
- Không cho strict failure tự động retry bằng parser yếu hơn.

### Giai đoạn 5: Canary production và mở rộng

- Triển khai trên một nhóm instance hoặc một phần traffic đã chọn.
- Giữ chính sách từ chối nhất quán; quan sát metric theo nguồn payload.
- Tăng dần phạm vi khi tỷ lệ lỗi nghiệp vụ và hiệu năng nằm trong ngưỡng đã thống nhất.
- Giữ bộ corpus và cấu hình làm regression suite cho các lần nâng JDK tiếp theo.

### Giai đoạn 6: Enforce và kiểm tra định kỳ

- Bật profile đã được phê duyệt cho toàn bộ luồng XML.
- Xóa các workaround tạm thời không còn cần.
- Kiểm tra provider và config hash trong startup diagnostics.
- Chạy lại ma trận khi đổi JDK, parser provider, framework XML hoặc cấu hình module/class loader.

## 15. Xử lý sai khác mà không làm yếu bảo vệ

Khi một payload hợp lệ bị từ chối sau nâng cấp, xử lý theo trình tự:

1. Lưu mã payload, JDK build, provider và policy hash.
2. Xác định chính xác property hoặc resolver gây reject.
3. Xác minh payload có thực sự thuộc hợp đồng nghiệp vụ hiện hành không.
4. Nếu payload phụ thuộc tài nguyên ngoài, chuyển tài nguyên đã duyệt vào catalog local.
5. Nếu payload vượt limit, đo giới hạn cần thiết bằng corpus hợp lệ và tải dự kiến.
6. Thay đổi một property cụ thể, chạy lại toàn bộ test bảo mật và regression.
7. Ghi rõ lý do, phạm vi và thời hạn của ngoại lệ nếu có.

Nếu payload độc hại bị từ chối, giữ nguyên hành vi từ chối. Nếu payload không rõ nguồn gốc cần DTD hoặc external entity, đưa vào quy trình quarantine/review thay vì parse bằng cấu hình mở.

### Rollback

Rollback có thể đưa application code về phiên bản tương thích trước đó, nhưng không nên tự động rollback JAXP security profile về cấu hình cho phép external access rộng. Nếu phiên bản ứng dụng cũ không tương thích với policy mới, cô lập luồng XML bị ảnh hưởng, chuyển payload sang queue hoặc tạm ngừng chức năng đó cho tới khi có bản sửa.

Không dùng các thay đổi sau làm rollback mặc định:

- FEATURE_SECURE_PROCESSING=false.
- EAP bằng all.
- Processing limit bằng 0.
- Cho phép mọi HTTP/file external resource.
- Bật extension functions toàn JVM.
- Tắt kiểm tra provider hoặc bỏ qua lỗi cấu hình.

Nếu có ngoại lệ được phê duyệt, chỉ mở protocol hoặc resource cụ thể, ưu tiên resolver/catalog allowlist, ghi audit, giới hạn thời gian và có test chứng minh không thể truy cập tài nguyên ngoài phạm vi.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chỉ bật FSP và nghĩ mọi external access đã bị khóa | EAP mặc định có thể vẫn cho phép mọi protocol nếu FSP chỉ bật mặc định | Bật FSP tường minh và đặt EAP rõ ràng |
| Dùng cùng cấu hình DOM cho StAX | StAX không hỗ trợ FSP | Kiểm thử EAP và DTD policy riêng cho StAX |
| Test một provider rồi triển khai provider khác | Feature/property có thể khác | Ghi provider và chạy matrix cho từng provider |
| Chỉ kiểm tra exception | Parser có thể đã đọc file hoặc gọi mạng trước khi lỗi | Dùng HTTP server/file sentinel và quan sát side effect |
| Dùng ignore như tương đương deny | DTD bị bỏ qua, tài liệu có thể vẫn được xử lý theo semantics khác | Định nghĩa expected behavior riêng cho allow/ignore/deny |
| Cho phép file để hỗ trợ DTD legacy | XML có thể đọc file local khác | Dùng catalog/resolver ánh xạ định danh đã duyệt |
| Tăng tất cả processing limits khi một payload lỗi | Tăng bề mặt DoS | Điều chỉnh đúng property sau khi đo |
| Bắt lỗi set property rồi tiếp tục | Parser có thể chạy với cấu hình mặc định yếu hơn | Fail closed khi security control bắt buộc không hỗ trợ |
| Retry payload lỗi bằng parser khác | Tạo đường bypass policy | Giữ nguyên từ chối và xử lý tương thích riêng |
| Dùng URI-style JAXP limit property cũ | Tên legacy deprecated từ JDK 17 và có thể bị loại bỏ | Dùng jdk.xml.* property names |

## 17. Checklist trước khi bật cấu hình bảo mật

### Tính đúng đắn

- [ ] Đã kiểm kê DOM, SAX, StAX, validation, transformation và XPath.
- [ ] Đã xác định JDK/provider thực tế trên từng môi trường.
- [ ] Đã chọn rõ policy DTD: allow, ignore hay deny.
- [ ] Đã đặt EAP theo protocol allowlist hoặc deny all.
- [ ] Đã xác định processing limits theo corpus hợp lệ và ngân sách tài nguyên.
- [ ] Resolver/catalog chỉ trả về tài nguyên đã duyệt.

### Tương thích

- [ ] Corpus có XML hợp lệ, legacy, malformed và malicious payload.
- [ ] Có test boundary dưới, tại và trên processing limit.
- [ ] Có test schema import/include và stylesheet import/include.
- [ ] Có test StAX riêng.
- [ ] Có test JDK production và JDK 27 mục tiêu.
- [ ] Có test từng provider có thể được chọn trong production.
- [ ] Kết quả nghiệp vụ của payload hợp lệ đã được so sánh.

### Bảo mật và vận hành

- [ ] External HTTP server test không nhận request khi bị cấm.
- [ ] File sentinel không bị đọc hoặc lộ nội dung.
- [ ] Catalog miss bị từ chối theo policy.
- [ ] Security property không hỗ trợ khiến startup thất bại.
- [ ] Log/metric ghi nhận provider, JDK, config hash và reject reason.
- [ ] Không log raw XML hoặc dữ liệu nhạy cảm.
- [ ] Strict profile đã chạy qua staging/canary.
- [ ] Không có fallback parser hoặc rollback tự động làm yếu policy.

## 18. Trạng thái API và cơ chế cần tránh

| Thành phần | Trạng thái |
|---|---|
| JAXP DOM/SAX/StAX/Validation/Transform/XPath | API công khai, ổn định |
| XMLConstants.FEATURE_SECURE_PROCESSING | API chuẩn; cần bật tường minh để có chính sách external access chặt |
| ACCESS_EXTERNAL_DTD, ACCESS_EXTERNAL_SCHEMA, ACCESS_EXTERNAL_STYLESHEET | API chuẩn |
| jdk.xml.* processing limits | Thuộc tính triển khai JDK; kiểm tra JDK/provider thực tế |
| jdk.xml.dtd.support | Có từ JDK 22; allow/ignore/deny |
| java.xml.config.file và strict JAXP template | Cơ chế JDK hiện hành để kiểm thử/cấu hình tập trung |
| URI-style names http://www.oracle.com/xml/jaxp/properties/... cho processing limits | Legacy, deprecated từ JDK 17; chuyển sang jdk.xml.* |
| Dựa vào Security Manager để chặn XML external access | Không dùng làm cơ chế bảo vệ JAXP; cấu hình JAXP trực tiếp |

Không giả định mọi property đặc thù của JDK được provider bên thứ ba hỗ trợ. Nếu ứng dụng cần provider khác built-in, yêu cầu nhà cung cấp chứng minh hỗ trợ các security controls cần thiết và giữ bộ kiểm thử tương thích cho từng phiên bản.

## 19. Tài liệu tham khảo

1. [Oracle JDK 27 — Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/27/security/java-api-xml-processing-jaxp-security-guide.html) — FSP, EAP, processing limits, strict configuration template, DTD policy, resolvers/catalogs và error codes.
2. [Oracle Java SE 27 — java.xml module summary](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/module-summary.html) — property precedence, JAXP lookup, provider selection, built-in catalog và implementation-specific properties.
3. [Oracle Java SE 27 — XMLConstants](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/XMLConstants.html) — external access properties và FEATURE_SECURE_PROCESSING.
4. [Oracle Java SE 27 — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html) — newInstance/newDefaultInstance và cấu hình DOM factory.
5. [Oracle Java SE 27 — XMLInputFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html) — StAX factory và các property DTD/external entity.
6. [Oracle Java SE 27 — Catalog API](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/catalog/package-summary.html) — XML Catalog, resolver và chính sách resolve.
7. [Oracle Java SE 27 — TransformerFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.xml/javax/xml/transform/TransformerFactory.html) — factory lookup và cấu hình XSLT.
8. [JEP 185: Restrict Fetching of External XML Resources](https://openjdk.org/jeps/185) — bối cảnh chuẩn hóa external access properties.
