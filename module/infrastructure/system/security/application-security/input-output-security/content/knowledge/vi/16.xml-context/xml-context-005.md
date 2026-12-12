# Encoding, DTD và schema validation

## Mục tiêu và phạm vi

XML thường được dùng trong tích hợp doanh nghiệp, SOAP, cấu hình, trao đổi tài liệu và import/export dữ liệu. Một XML document đi qua nhiều bước: byte được giải mã theo encoding, parser kiểm tra cú pháp và namespace, DTD hoặc schema có thể bổ sung quy tắc cấu trúc, rồi ứng dụng chuyển nội dung thành đối tượng nghiệp vụ. Nếu các bước này dùng encoding khác nhau, tải DTD từ nguồn không tin cậy hoặc xác thực schema do client chỉ định, một tài liệu tưởng như hợp lệ có thể gây đọc tệp nội bộ, truy cập mạng ngoài ý muốn, cạn tài nguyên hoặc làm sai lệch dữ liệu.

Bài học thuộc chương **XML context** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Với XML, cần hiểu cách encoding được chọn, vai trò của DTD và schema validation, cũng như cách cấu hình parser để không xử lý tài nguyên bên ngoài hoặc cấu trúc quá tốn tài nguyên.

Ba lớp kiểm soát cần tách biệt:

- **Encoding và decoding**: chuyển byte thành văn bản XML theo encoding hợp lệ, nhất quán với giao thức.
- **Well-formedness và DTD/schema validation**: kiểm tra tài liệu tuân theo cú pháp XML và hợp đồng cấu trúc được tin cậy.
- **Security policy của parser và ứng dụng**: giới hạn tài nguyên, tắt truy cập bên ngoài không cần thiết, validate nghiệp vụ và kiểm tra quyền.

XML parse thành công hoặc hợp lệ theo XSD không đồng nghĩa dữ liệu đáng tin cậy. Nội dung vẫn có thể chứa URL độc hại, đường dẫn không được phép, HTML không an toàn hoặc yêu cầu thao tác vượt quyền. Các lớp kiểm tra phải được thực hiện riêng.

## 1. Encoding của XML

XML được truyền và lưu dưới dạng byte. Trước khi parser hiểu các thẻ và thuộc tính, nó phải xác định encoding để giải mã byte thành ký tự. Một XML document có thể khai báo encoding trong XML declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <displayName>Nguyễn An</displayName>
</profile>
```

Khai báo `encoding="UTF-8"` mô tả cách byte của document được mã hóa. Nó không tự chuyển đổi byte đã được tạo sai encoding. Nếu nội dung thực tế là Windows-1252 nhưng declaration nói UTF-8, parser có thể từ chối hoặc nội dung bị diễn giải sai.

### 1.1. Byte encoding và XML declaration

Quy trình an toàn là để XML parser nhận byte stream và tự xác định encoding theo quy tắc XML cùng metadata của giao thức. Không nên đọc body thành string bằng charset mặc định của máy rồi mới đưa string đó cho XML parser; khi đó parser không còn cơ hội kiểm tra sự nhất quán giữa byte, BOM và XML declaration.

Khi xử lý XML qua HTTP hoặc file:

- Xác định encoding được giao thức/media type cho phép; với hệ thống mới, UTF-8 là lựa chọn đơn giản và tương thích rộng.
- Nếu endpoint chỉ hỗ trợ UTF-8, cấu hình parser/reader chỉ nhận UTF-8 và từ chối encoding khác theo hợp đồng.
- Nếu phải hỗ trợ nhiều encoding legacy, liệt kê rõ từng encoding được phép, kiểm tra metadata và kiểm thử từng đường đi; không thử lần lượt nhiều charset cho đến khi có chuỗi “đọc được”.
- Nếu transport metadata, BOM và XML declaration mâu thuẫn, từ chối tài liệu thay vì để các tầng tự chọn cách diễn giải khác nhau.
- Khi xuất XML, dùng serializer tạo byte theo encoding đã chọn và khai báo tương ứng trong XML declaration/HTTP metadata.

XML parser có quy tắc nhận diện encoding dựa trên byte đầu, BOM/signature và XML declaration; HTTP media type cũng có thể mang metadata liên quan. Ứng dụng phải định nghĩa rõ thứ tự ưu tiên theo giao thức đang dùng. Đừng tự viết heuristic riêng cho từng endpoint.

### 1.2. UTF-8 và byte sequence không hợp lệ

Với XML dùng UTF-8, byte sequence phải hợp lệ theo UTF-8 và các ký tự giải mã phải được phép trong phiên bản XML tương ứng. Byte sai, sequence bị cắt cụt, overlong encoding, surrogate encoding hoặc code point ngoài phạm vi Unicode phải bị từ chối.

XML 1.0 cũng giới hạn những ký tự được phép xuất hiện trong document. Một số control character không hợp lệ ngay cả khi chúng có biểu diễn byte UTF-8 hợp lệ. Vì vậy có hai lớp kiểm tra:

1. Decoder kiểm tra byte sequence có hợp lệ theo UTF-8 không.
2. XML parser kiểm tra các code point có được phép trong XML 1.0 và cú pháp document có hợp lệ không.

Không dùng replacement decoding để thay byte sai bằng `U+FFFD` rồi tiếp tục parse một tài liệu có ảnh hưởng tới nghiệp vụ hoặc bảo mật. Thay thế có thể làm thay đổi tên, ID, khóa tra cứu hoặc nội dung đã ký. Với dữ liệu không hợp lệ, trả lỗi parse có cấu trúc và không dùng chuỗi đã sửa cho quyết định bảo mật.

### 1.3. BOM và encoding nhất quán

UTF-8 BOM là ba byte `EF BB BF` ở đầu stream. XML có thể sử dụng BOM để hỗ trợ nhận diện encoding; cách xử lý cụ thể cần tuân theo XML parser và giao thức. Đừng tự cắt ba byte đầu một cách mù quáng: dữ liệu có thể không có BOM hoặc định dạng khác có quy tắc riêng.

Với hệ thống API, chọn một quy ước ổn định: producer phát UTF-8, serializer khai báo UTF-8, consumer parse byte bằng XML parser chuẩn và kiểm thử trường hợp BOM có/không có theo hợp đồng. Không để reverse proxy, middleware và ứng dụng decode cùng một body theo các charset khác nhau.

## 2. Well-formed XML và validation

### 2.1. Well-formedness

XML well-formed phải tuân thủ cú pháp cơ bản, ví dụ:

- Có đúng một document element ở cấp cao nhất.
- Thẻ được mở và đóng đúng, lồng nhau đúng thứ tự.
- Attribute nằm trong dấu nháy và không bị lặp tên trong cùng một element.
- Tên XML và namespace tuân theo quy tắc.
- Ký tự đặc biệt được escape hoặc đặt trong cấu trúc phù hợp.

Ví dụ XML không well-formed:

```xml
<user>
  <name>An</user>
</user>
```

Thẻ `name` không được đóng đúng trước `user`. XML parser phải báo lỗi thay vì tự sửa cấu trúc như một số HTML parser có thể làm.

### 2.2. DTD validation

Document Type Definition (DTD) mô tả cấu trúc XML thông qua khai báo element, attribute, entity và một số quy tắc nội dung. DTD có thể nằm trong document hoặc được tham chiếu bên ngoài:

```xml
<!DOCTYPE note SYSTEM "https://schemas.example/note.dtd">
<note>
  <to>Team</to>
  <body>Hello</body>
</note>
```

DTD có thể định nghĩa external entity hoặc parameter entity. Khi parser tải và xử lý DTD, nó có thể đọc file cục bộ, gọi URL từ server hoặc mở rộng entity. Điều đó tạo ra bề mặt tấn công lớn nếu document do client kiểm soát.

### 2.3. XML Schema (XSD)

XML Schema Definition (XSD) mô tả cấu trúc và kiểu dữ liệu XML chi tiết hơn DTD. XSD có thể quy định:

- Element/attribute được phép, bắt buộc hay tùy chọn.
- Kiểu dữ liệu như string, integer, decimal, date, boolean.
- Min/max, độ dài, pattern, enum và số lần xuất hiện.
- Namespace và quan hệ giữa các element.
- Cấu trúc lồng nhau và kiểu phức hợp.

Ví dụ schema đơn giản:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="profile">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="displayName" type="xs:string"/>
        <xs:element name="age" type="xs:positiveInteger"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

XSD hữu ích khi cần một hợp đồng dữ liệu có kiểu rõ ràng, nhưng bản thân schema cũng là một tài nguyên cần được tin cậy. Không tải XSD từ URL do client chỉ định hoặc tự động theo `xsi:schemaLocation` trong document.

### 2.4. Validation không thay thế kiểm tra nghiệp vụ

XSD có thể xác nhận `age` là số nguyên dương, nhưng không biết người gửi có quyền sửa hồ sơ đó hay tuổi có phù hợp quy định nghiệp vụ hay không. XSD cũng không tự xác nhận URL trong một element là an toàn để redirect hoặc gọi server-side.

Phân biệt:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| XML well-formedness | Cú pháp XML có hợp lệ không? | Thẻ đóng đúng, attribute quote đúng. |
| DTD/XSD validation | Document có đúng cấu trúc và kiểu theo hợp đồng không? | `age` là positive integer, element bắt buộc có mặt. |
| Input/business validation | Giá trị có phù hợp quy tắc ứng dụng không? | Tên không rỗng, số lượng trong hạn mức. |
| Authorization | Actor có quyền thao tác tài nguyên không? | Người dùng chỉ được sửa hồ sơ thuộc tenant của mình. |
| Output encoding | Dữ liệu có an toàn trong sink tiếp theo không? | Encode XML/HTML/URL đúng context khi xuất. |

## 3. DTD và rủi ro XXE

XML External Entity (XXE) xảy ra khi parser xử lý external entity được khai báo trong DTD. Một document không tin cậy có thể khiến server đọc tài nguyên cục bộ hoặc gửi request mạng tới địa chỉ mà client không thể truy cập trực tiếp.

Ví dụ minh họa một external entity:

```xml
<!DOCTYPE user [
  <!ENTITY external SYSTEM "file:///sensitive/path">
]>
<user>
  <name>&external;</name>
</user>
```

Nếu parser cho phép resolve entity này, nội dung tài nguyên cục bộ có thể được chèn vào cây XML hoặc thông báo lỗi. Một external entity trỏ tới URL mạng có thể khiến server phát request tới dịch vụ nội bộ. Đây là SSRF thông qua XML parser.

### 3.1. Tác động của XXE

XXE có thể dẫn tới:

- Đọc file cục bộ mà tiến trình ứng dụng có quyền truy cập, có thể bao gồm cấu hình, credential hoặc dữ liệu hệ thống.
- SSRF tới metadata service, admin endpoint hoặc dịch vụ nội bộ.
- Rò rỉ dữ liệu qua response, lỗi parser, log hoặc kênh ngoài.
- Cạn tài nguyên nếu entity được mở rộng đệ quy hoặc lặp lại với số lượng lớn.
- Bypass kiểm soát mạng ở tầng ứng dụng vì request được phát từ server có vị trí mạng khác client.

Không cần parser phải trả nội dung file trực tiếp mới có rủi ro. Blind XXE có thể tạo side effect mạng hoặc truyền dữ liệu qua các kênh gián tiếp. Vì vậy cần tắt chức năng nguy hiểm ở parser, không chỉ lọc chuỗi `DOCTYPE` trong input.

### 3.2. External general entity và parameter entity

DTD hỗ trợ nhiều loại entity. External general entity có thể được tham chiếu trong nội dung document; external parameter entity được dùng trong DTD để mở rộng khai báo. Chỉ tắt một loại entity có thể chưa đủ nếu parser vẫn tải external subset hoặc xử lý parameter entity.

Chính sách an toàn cho XML không tin cậy thường là:

- Tắt DTD hoàn toàn nếu ứng dụng không cần DTD.
- Tắt external general entities và external parameter entities.
- Tắt tải external DTD/subset.
- Tắt XInclude nếu không có yêu cầu nghiệp vụ.
- Cấm truy cập file/network của parser bằng các thuộc tính external access/resolver.
- Bật secure processing và giới hạn entity expansion/depth/size theo parser.

Nếu nghiệp vụ bắt buộc dùng một tập DTD, chỉ cho phép tài nguyên đã được đóng gói hoặc allowlist cục bộ; không resolve URL tùy ý. Cần review riêng và kiểm thử cấu hình ở đúng parser implementation.

### 3.3. Entity expansion và XML bomb

Ngay cả entity nội bộ trong DTD cũng có thể được lồng hoặc nhân bản để tạo lượng văn bản cực lớn từ một document nhỏ. Đây thường được gọi là entity expansion attack hoặc Billion Laughs. Parser có thể tiêu thụ CPU và bộ nhớ trước khi ứng dụng nhận được document.

Biện pháp:

- Tắt DTD/entity nếu không cần.
- Đặt giới hạn số entity, độ sâu lồng, tổng ký tự được mở rộng và thời gian parse.
- Giới hạn byte request trước khi parse; giới hạn kích thước document sau giải nén nếu có content coding.
- Ưu tiên parser hỗ trợ secure processing và giới hạn tài nguyên có tài liệu rõ ràng.
- Dùng timeout/cancellation và worker cô lập cho tài liệu lớn hoặc phức tạp.
- Theo dõi thời gian parse, memory peak, số entity và lỗi vượt giới hạn.

Không dựa vào một giới hạn đơn lẻ. Giới hạn body byte không ngăn entity expansion; giới hạn entity không ngăn một XML tree có hàng triệu node; memory limit của container không thay thế parser hardening.

## 4. Cấu hình XML parser an toàn

### 4.1. Mặc định từ chối DTD với input không tin cậy

Nếu chức năng chỉ cần XML thông thường, lựa chọn dễ kiểm soát nhất là cấm DOCTYPE/DTD. Parser phải từ chối document có DOCTYPE thay vì tải DTD hoặc âm thầm xử lý entity.

Ví dụ cấu hình Java minh họa với `DocumentBuilderFactory`:

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
factory.setFeature(
    "http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
```

Đây là ví dụ theo các API Java XML phổ biến; feature/attribute được hỗ trợ có thể khác theo parser implementation và phiên bản. Ứng dụng phải xác minh cấu hình thực sự được áp dụng. Nếu parser không hỗ trợ một thiết lập bảo mật bắt buộc, fail closed và chọn implementation/configuration được hỗ trợ; không bắt exception rồi tiếp tục với parser mặc định.

`setExpandEntityReferences(false)` không thay thế việc tắt DTD hoặc external access. `FEATURE_SECURE_PROCESSING` cũng không thay thế các giới hạn cụ thể về kích thước, entity và thời gian.

### 4.2. Giới hạn resolver và truy cập tài nguyên

Parser có thể dùng resolver để tải DTD, schema hoặc resource được tham chiếu. Với input không tin cậy:

- Không cho resolver truy cập `file://`, HTTP hoặc các scheme tùy ý.
- Không để document quyết định URL schema/DTD được tải.
- Nếu cần resource nội bộ, ánh xạ identifier sang một tập tài nguyên cố định đã được đóng gói hoặc allowlist.
- Từ chối mọi external identifier ngoài danh sách; không fallback sang resolver mặc định.
- Chạy parser với quyền hệ điều hành tối thiểu và hạn chế mạng outbound ở mức hạ tầng nếu có thể.

Không chỉ chặn một số hostname hoặc IP trong application code. DNS rebinding, redirect và nhiều cách biểu diễn địa chỉ có thể làm allowlist yếu. Tốt nhất là parser không có quyền truy cập mạng hoặc file bên ngoài khi không cần.

### 4.3. XML parser trong các nền tảng khác

Tên cấu hình khác nhau theo thư viện, nhưng các mục tiêu cần giữ nguyên:

| Kiểm soát | Hành vi mong muốn |
| --- | --- |
| DTD | Prohibit/disable với input không tin cậy |
| External entities | Tắt general và parameter entities |
| External DTD loading | Tắt |
| XInclude | Tắt nếu không dùng |
| External schema/resource resolver | Chỉ cho phép resource tin cậy, tốt nhất không có truy cập ngoài |
| Secure processing | Bật và kết hợp giới hạn cụ thể |
| Document limits | Giới hạn byte, depth, node, entity expansion và thời gian |

Ví dụ trong .NET, một `XmlReaderSettings` an toàn thường đặt `DtdProcessing = Prohibit`, `XmlResolver = null` và `MaxCharactersInDocument` theo ngân sách ứng dụng. Nếu phải hỗ trợ DTD hoặc schema import/include, cần resolver allowlist và giới hạn entity riêng. Đừng sao chép tên property từ ví dụ mà không xác minh phiên bản framework đang dùng.

## 5. Schema validation an toàn

### 5.1. Chọn schema từ phía server

Không tự động tải schema theo các thuộc tính `xsi:schemaLocation` hoặc `xsi:noNamespaceSchemaLocation` do client gửi. Các thuộc tính này chỉ là gợi ý location trong XML instance; chúng không phải nguồn đáng tin cậy.

Quy trình nên là:

1. Endpoint xác định schema theo loại tài liệu/chức năng đã cấu hình ở server.
2. Schema được đóng gói trong ứng dụng hoặc lấy từ kho tin cậy có kiểm soát phiên bản và integrity.
3. Schema compiler/validator được cấu hình cấm external DTD và external schema access.
4. Nếu XSD có `include` hoặc `import`, resolver chỉ ánh xạ tới schema đã allowlist; không truy cập URL do instance cung cấp.
5. Validate XML bằng schema đã chọn; từ chối lỗi và không tự chuyển sang schema khác.

Không cho client gửi một URL XSD để server tải và dùng làm quy tắc xác thực. Điều đó vừa tạo SSRF vừa cho người gửi quyền định nghĩa cấu trúc mà server định kiểm tra.

### 5.2. XSD import/include và resolver

XSD có thể dùng `xs:include` hoặc `xs:import` để tham chiếu schema khác. Nếu compiler cho phép tải tài nguyên tùy ý, ngay cả schema gốc đáng tin cậy cũng có thể dẫn tới resource bên ngoài nếu nội dung schema bị thay đổi hoặc nguồn bị xâm phạm.

Hãy kiểm soát cả lúc biên dịch schema lẫn lúc validate instance:

- Đặt `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` về giá trị cấm truy cập ngoài khi API hỗ trợ.
- Cung cấp resolver ánh xạ namespace/system ID tới file schema cục bộ đã kiểm soát nếu có import/include cần thiết.
- Không cho resolver fallback tới URL hoặc file path tùy ý.
- Kiểm tra hash/phiên bản schema khi nạp từ kho artifact; không tải schema từ request.
- Cache schema đã biên dịch từ nguồn tin cậy để tránh biên dịch lặp và giảm chi phí.

### 5.3. Validate nghiêm ngặt và xử lý namespace

XML namespace là một phần của tên element/attribute mở rộng. Hai prefix khác nhau có thể đại diện cùng namespace URI; cùng một local name trong hai namespace khác nhau là hai tên khác nhau. Vì vậy:

- Bật namespace-aware parsing.
- Kiểm tra namespace URI và local name, không chỉ so sánh prefix hoặc chuỗi tên thẻ hiển thị.
- Quy định namespace được phép trong schema và từ chối cấu trúc ngoài hợp đồng.
- Không bỏ qua namespace lạ ở trường ảnh hưởng tới quyền, định tuyến hoặc trạng thái nghiệp vụ.

Schema validation cần chạy trên đúng tài liệu và đúng schema. Tránh chế độ lax hoặc skip wildcard cho các phần tử quan trọng. Nếu cho phép extension namespace, quy định rõ nơi extension được phép và bảo đảm code nghiệp vụ không diễn giải nhầm extension như trường đặc quyền.

### 5.4. Schema không phải sanitizer

XSD xác nhận cấu trúc và kiểu dữ liệu, không làm nội dung trở nên an toàn cho mọi sink. Một element kiểu `xs:string` vẫn có thể chứa `</script>`, URL với scheme nguy hiểm, SQL metacharacter hoặc ký tự điều khiển hợp lệ theo XML.

Sau validation schema, ứng dụng vẫn cần:

- Kiểm tra quy tắc nghiệp vụ và miền giá trị.
- Kiểm tra quyền truy cập và tenant cho mọi ID/tài nguyên được tham chiếu.
- Allowlist scheme/host nếu một trường chứa URL.
- Dùng prepared statement khi đưa giá trị vào SQL.
- Dùng API process an toàn thay vì ghép dữ liệu vào shell.
- Encode khi xuất sang HTML, JavaScript, URL, JSON hoặc log theo sink đích.

## 6. Xử lý XML đầu vào theo pipeline

Một pipeline nhận XML không tin cậy có thể tổ chức như sau:

```text
HTTP/file/message bytes
        │
        ▼
Giới hạn byte, thời gian và content coding
        │
        ▼
Kiểm tra media type / encoding contract
        │
        ▼
XML parser hardened (DTD/entity/external access disabled)
        │
        ▼
Well-formedness + namespace checks
        │
        ▼
XSD validator dùng schema tin cậy (nếu cần)
        │
        ▼
Input/business validation
        │
        ▼
Authentication + authorization
        │
        ▼
DTO/domain operation và lưu trữ
```

Thứ tự cụ thể có thể khác nếu parser tích hợp schema validation trong lúc parse, nhưng các ràng buộc bảo mật vẫn phải được áp dụng trước khi tài liệu có thể kích hoạt truy cập bên ngoài hoặc tiêu tốn tài nguyên không giới hạn.

### 6.1. Giới hạn kích thước và độ phức tạp

Đặt giới hạn cho:

- Tổng byte request và kích thước sau giải nén.
- Độ sâu element lồng nhau và tổng số node.
- Độ dài text node và attribute value.
- Số attribute trên một element.
- Số entity và tổng ký tự entity expansion nếu entity được hỗ trợ.
- Thời gian parse/validate và bộ nhớ của worker.
- Số tài liệu xử lý đồng thời.

Không chỉ dùng regex để giới hạn độ sâu XML. XML có namespace, entity, comment, CDATA, processing instruction và cú pháp lồng nhau; dùng parser để đọc cấu trúc rồi áp dụng giới hạn. Regex không thay thế XML parser.

### 6.2. Xử lý lỗi parser

XML parser có thể trả thông tin vị trí lỗi, tên resource hoặc nội dung snippet. Phản hồi cho client nên là mã lỗi ổn định, ví dụ `invalid_xml`, `unsupported_encoding` hoặc `schema_validation_failed`; không trả stack trace, đường dẫn file, URL resolver hoặc byte payload.

Log nội bộ cần có request ID, loại lỗi, parser/schema version và vị trí lỗi nếu phù hợp. Không ghi toàn bộ XML thô nếu nó có thể chứa password, token, dữ liệu cá nhân hoặc nội dung độc hại. Nếu cần giữ mẫu phục vụ điều tra, lưu trong vùng cách ly có quyền truy cập và thời hạn rõ ràng.

## 7. Xuất XML an toàn

Khi tạo XML response hoặc file export, dùng XML serializer thay vì nối chuỗi thủ công. Serializer phải chịu trách nhiệm escape ký tự theo vị trí:

- Trong text node, `&` và `<` phải được escape; serializer xử lý thêm các ký tự cần thiết.
- Trong attribute, dấu nháy bao quanh giá trị phải được escape phù hợp.
- Không đưa dữ liệu không tin cậy vào tên element, tên attribute, namespace prefix hoặc markup cấu trúc.
- Không dùng CDATA như một cách tổng quát để tránh encoding; CDATA vẫn có cú pháp riêng và không thể chứa chuỗi kết thúc `]]>` nguyên dạng.
- Không nối raw XML từ người dùng vào document khác nếu chưa parse, validate và có chính sách riêng cho fragment.

Ví dụ khái niệm:

```ts
const xml = xmlBuilder
  .element("profile")
  .element("displayName", displayName)
  .end();

response
  .type("application/xml")
  .send(xml);
```

`xmlBuilder` là tên minh họa cho thư viện XML builder; hãy dùng thư viện được duy trì và kiểm tra serializer output. Khi xuất byte, cấu hình UTF-8 và bảo đảm XML declaration nếu có khớp với byte thực tế. Không HTML-escape dữ liệu trước khi đưa vào XML serializer; HTML và XML có quy tắc context khác nhau.

Response XML cũng cần DTO allowlist, authorization và cache policy. Không serialize toàn bộ object nội bộ hoặc thông tin bí mật.

## 8. Các lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Decode body bằng charset mặc định rồi mới parse XML | BOM/declaration có thể bị bỏ qua; các tầng diễn giải khác nhau. | Cho XML parser đọc byte stream và dùng encoding contract rõ. |
| Tin XML declaration có thể sửa byte sai | Declaration chỉ khai báo encoding, không chuyển đổi byte. | Producer phát đúng encoding; consumer từ chối mismatch. |
| Cho phép external entity mặc định | XXE có thể đọc file hoặc tạo SSRF. | Tắt DTD/external entities và external resource access. |
| Chỉ tắt external general entity | Parameter entity hoặc external DTD vẫn có thể được xử lý. | Tắt toàn bộ DTD/external subset nếu không cần. |
| Chặn chuỗi `DOCTYPE` bằng regex | Có thể bỏ sót cách biểu diễn và không kiểm soát parser resolver. | Cấu hình parser cấm DTD; không dùng regex làm biện pháp chính. |
| Bật DTD để validate mọi tài liệu | Entity expansion và tải tài nguyên bên ngoài có thể gây DoS/XXE. | Ưu tiên XSD tin cậy hoặc DTD local allowlist có kiểm soát. |
| Tin `xsi:schemaLocation` từ client | Có thể tải schema ngoài và tạo SSRF hoặc thay đổi hợp đồng validation. | Chọn schema từ cấu hình server và resolver allowlist. |
| Bật XSD validation nhưng bỏ giới hạn parser | Document vẫn có thể cạn CPU/RAM hoặc tạo nhiều node. | Giới hạn byte, depth, node, thời gian và concurrency. |
| Chỉ kiểm tra local name, bỏ qua namespace | Có thể nhận element từ namespace khác với ý định. | Bật namespace-aware và kiểm tra namespace URI. |
| Nghĩ XSD làm dữ liệu an toàn để dùng | String hợp lệ vẫn có thể chứa URL/script/SQL độc hại. | Validation nghiệp vụ, authorization và output encoding theo sink. |
| Tự ghép XML bằng chuỗi | Ký tự đặc biệt phá cú pháp hoặc tạo markup ngoài ý muốn. | Dùng XML serializer/builder. |
| Ghi XML thô vào log | Có thể lộ dữ liệu nhạy cảm và gây log injection. | Log có cấu trúc, redaction và giới hạn nội dung. |

## 9. Kiểm thử parser, DTD và schema

Kiểm thử cần dùng XML document và byte stream thực tế, không chỉ test object sau khi đã parse. Bộ test nên bao gồm:

- XML UTF-8 hợp lệ có tiếng Việt, emoji và ký tự nhiều byte.
- XML declaration không khớp encoding byte; charset transport không khớp declaration.
- UTF-8 byte sai, sequence bị cắt, BOM có/không có và ký tự không hợp lệ theo XML 1.0.
- XML không well-formed: thẻ đóng sai, attribute quote thiếu, duplicate attribute và nhiều root element.
- DOCTYPE, external general entity, external parameter entity và external DTD.
- Entity expansion lồng nhau, số lượng entity lớn, text node/attribute quá dài.
- XInclude nếu parser hỗ trợ; xác nhận bị tắt khi không cần.
- `xsi:schemaLocation` trỏ tới URL bên ngoài hoặc file path; xác nhận parser không truy cập.
- XSD import/include và resolver; xác nhận chỉ resource allowlist được dùng.
- Namespace prefix khác nhau nhưng URI giống nhau; local name giống nhau ở namespace khác.
- Document schema hợp lệ nhưng sai nghiệp vụ hoặc tham chiếu tài nguyên actor không có quyền.
- XML output chứa `&`, `<`, dấu nháy, `]]>` và Unicode; xác nhận serializer tạo document well-formed.

Với test XXE/SSRF, dùng endpoint thử nghiệm cô lập hoặc resolver giả để xác nhận không có truy cập file/network. Không dùng file bí mật thật hoặc metadata service production làm test. Quan sát cả log, DNS/network egress và lỗi parser để phát hiện side effect.

### 9.1. Kiểm thử fail closed

Nếu parser không hỗ trợ feature tắt DTD hoặc không thể áp dụng `ACCESS_EXTERNAL_DTD`, ứng dụng không nên tiếp tục với cấu hình mặc định. Tạo test khởi động xác nhận parser được tạo thành công với toàn bộ security feature bắt buộc; nếu thiếu feature, service phải fail startup hoặc từ chối chức năng XML theo chính sách.

Kiểm thử cần chạy trên đúng parser implementation và phiên bản được deploy. Một cấu hình có tên giống nhau nhưng bị bỏ qua hoặc không hỗ trợ sẽ không tạo ra bảo vệ thực tế.

## 10. Checklist review

- [ ] Encoding XML được xác định bởi hợp đồng; producer và consumer dùng cùng encoding, ưu tiên UTF-8.
- [ ] XML parser nhận byte stream hoặc một chuỗi đã decode theo quy tắc tường minh; không dựa vào charset mặc định.
- [ ] Mismatch giữa BOM, XML declaration và transport metadata được xử lý nhất quán.
- [ ] Byte sequence sai và ký tự không hợp lệ theo XML version bị từ chối.
- [ ] DTD bị cấm với input không tin cậy nếu nghiệp vụ không cần.
- [ ] External general/parameter entities, external DTD loading và XInclude bị tắt khi không cần.
- [ ] External resource access bị cấm; resolver không thể đọc file hoặc gọi URL tùy ý.
- [ ] Secure processing đi cùng giới hạn byte, depth, node, entity expansion, thời gian, memory và concurrency.
- [ ] Schema được chọn từ server; không tin `xsi:schemaLocation` hoặc URL do client gửi.
- [ ] XSD import/include dùng resolver allowlist và không có fallback ra mạng/file tùy ý.
- [ ] Namespace-aware parsing được bật; validation kiểm tra namespace URI và local name.
- [ ] Schema validation, business validation và authorization là các bước riêng.
- [ ] XML output dùng serializer; dữ liệu không được nối thẳng vào markup.
- [ ] Response dùng media type XML phù hợp, UTF-8 thực tế và DTO allowlist.
- [ ] Log không chứa XML thô hoặc secret không cần thiết; lỗi parser không lộ stack trace/path nội bộ.
- [ ] Có test byte encoding, malformed XML, XXE, entity expansion, schema resolution, namespace và output escaping.

## Kết luận

XML cần được xử lý như dữ liệu không tin cậy từ byte đầu tiên đến sink cuối cùng. Hãy để parser chuẩn giải mã theo encoding đã định nghĩa, ưu tiên UTF-8 và từ chối byte sequence hoặc XML không hợp lệ. Với input không tin cậy, cấm DTD và external entity nếu không có yêu cầu rõ; giới hạn entity expansion, kích thước, độ sâu, thời gian và bộ nhớ. Nếu cần schema validation, chọn XSD từ nguồn server tin cậy và khóa resolver vào allowlist, không tải schema theo chỉ dẫn của client. Well-formedness và XSD chỉ xác nhận cú pháp/cấu trúc; ứng dụng vẫn phải validate nghiệp vụ, kiểm tra quyền và serialize/encode đúng khi xuất XML hoặc chuyển dữ liệu sang HTML, URL, JSON, SQL, shell và log.
