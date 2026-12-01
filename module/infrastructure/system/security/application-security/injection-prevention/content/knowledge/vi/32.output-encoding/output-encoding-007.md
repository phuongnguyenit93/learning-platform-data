# XML encoder: Mã hóa dữ liệu đúng ngữ cảnh khi tạo XML để ngăn injection

## 1. XML encoder giải quyết vấn đề gì?

XML (*Extensible Markup Language*) là một ngôn ngữ đánh dấu có cú pháp riêng. Một tài liệu XML dùng dấu `<` và `>` để phân biệt element tags, `&` để mở đầu entity/reference, dấu nháy để bao attribute values, cùng những quy tắc khác cho CDATA, comment, processing instruction và namespace.

Một ứng dụng có thể tạo XML từ:
- Tên khách hàng được gửi từ biểu mẫu.
- Mô tả sản phẩm hoặc nội dung ghi chú.
- Giá trị được xuất sang SOAP, RSS, Atom, SVG hoặc file cấu hình.
- Metadata của tài liệu, invoice, đơn hàng hay bản ghi từ queue.
- Dữ liệu truy vấn database rồi gửi cho một hệ thống đối tác.

Ví dụ **không an toàn** khi nối raw input vào XML:

```python
# KHÔNG NÊN: untrusted_name có thể chứa cú pháp XML.
xml_document = (
    "<customer><name>"
    + untrusted_name
    + "</name></customer>"
)
```

Nếu `untrusted_name` chứa các ký tự có ý nghĩa cấu trúc như `<` hoặc `&`, nội dung được tạo có thể không còn là **một node text thuần**. Parser phía nhận có thể hiểu dữ liệu thành element/entity syntax khác, hoặc từ chối tài liệu không hợp lệ.

**XML encoder** là cơ chế chuyển đổi ký tự dữ liệu thành một biểu diễn hợp lệ trong **vị trí cụ thể của tài liệu XML** để chúng không bị parser hiểu thành markup. Cách ưu tiên là **XML serializer / DOM / streaming writer**: đưa dữ liệu vào API cho **text content** hoặc **attribute value**, để thư viện viết cú pháp và escaping đúng.

Bài thuộc chương **Output encoding** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; các chủ đề bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây **sink** là **XML generator**, nơi dữ liệu có thể bị hiểu nhầm thành **cú pháp XML**.

> **Mục tiêu của XML encoding là giữ dữ liệu là dữ liệu trong XML context đã chọn.** Nó không tự biến mọi XML document thành an toàn, không cấp quyền truy cập và không thay cơ chế bảo vệ ở các parser hoặc hành động sau đó.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích sự khác biệt giữa **XML text escaping**, **attribute escaping** và **XML serialization**.
2. Nhận diện những ký tự `&`, `<`, `>`, `"`, `'` và tình huống `]]>`.
3. Biết vì sao XML 1.0 **không cho phép mọi Unicode code point**, ngay cả khi dùng numeric character reference.
4. Sử dụng đúng XML builder/serializer trong Python, Java, .NET, JavaScript và Go.
5. Phân biệt element text, attribute value, CDATA, comment, processing instruction, element/attribute names và namespace.
6. Tránh lỗi **double encoding**, decode lại sau encoding, và encoding sai vị trí.
7. Hiểu XML encoding **không sửa XPath/XQuery injection**, XXE, XSLT injection hay XML signature wrapping.
8. Thiết kế validation, schema enforcement, content-type, size/depth limits và authorization.
9. Kiểm thử bằng **parse round-trip** và negative cases cho các ký tự đặc biệt, invalid characters và malformed contexts.
10. Review luồng dữ liệu qua SOAP/XML, file export, RSS/SVG hoặc XML-based integration một cách có hệ thống.

## 2. XML là một parser context, không phải một kiểu string trung tính

XML có ít nhất hai lớp ý nghĩa:

**Cấu trúc tài liệu:**

```xml
<order>
  <customer id="C-42">
    <name>Lan</name>
  </customer>
</order>
```

**Giá trị dữ liệu:**
- Element `order`, `customer`, `name`.
- Attribute `id`.
- Text values `C-42` và `Lan`.

Nếu dữ liệu từ người dùng được đặt trực tiếp vào phần cú pháp, parser có thể bị đánh lừa về **ranh giới giữa markup và content**.

### 2.1. Ví dụ text từ người dùng

Người dùng nhập:

```text
Tea & Coffee <Premium>
```

Đặt vào node text XML bằng encoding phù hợp:

```xml
<product>
  <name>Tea &amp; Coffee &lt;Premium&gt;</name>
</product>
```

Khi XML parser đọc tài liệu, **giá trị text logic** trở lại:

```text
Tea & Coffee <Premium>
```

Đây là mục đích của escaping: **thay đổi representation trong XML source**, không thay đổi ý nghĩa dữ liệu mà ứng dụng muốn lưu/truyền.

### 2.2. Không nhầm XML encoding với URL encoding, HTML encoding hay SQL parameters

| Ranh giới | Dấu hiệu dữ liệu thành cú pháp | Phòng vệ đúng |
| --- | --- | --- |
| XML element text/attribute | `<`, `&`, quote/delimiter | XML writer hoặc escape theo XML context |
| HTML/DOM | HTML tags, attributes, JS/CSS contexts | DOM text APIs, HTML output encoding theo context |
| URL query/path | `?`, `&`, `#`, `/`, percent-encoding | URL parser/builder + component encoding |
| XPath/XQuery expression | Dấu nháy, predicate/operator | XPath/XQuery variables, fixed expressions |
| SQL query | Quotes, comments, SQL operators | Prepared statements/bind parameters |
| OS command | Shell metacharacters/options | Tránh shell, argument array + option policy |
| XML parser đọc input | DTD, entity, external resources | Secure parser configuration + resource limits |
| XSLT processor | Stylesheet/program syntax | Trusted stylesheet, secure processing, parameter binding |

**Một chuỗi XML-escaped không mặc nhiên an toàn cho XPath, SQL, HTML, shell, URL hay XSLT.** Mỗi parser có ngôn ngữ và ranh giới riêng.

## 3. Năm thực thể định nghĩa sẵn trong XML

XML có năm predefined entity references:

| Ký tự dữ liệu | Entity reference | Thường dùng trong |
| --- | --- | --- |
| `&` | `&amp;` | Text và attribute |
| `<` | `&lt;` | Text và attribute |
| `>` | `&gt;` | Text khi cần, đặc biệt tránh `]]>` |
| `"` | `&quot;` | Attribute bao bằng nháy kép |
| `'` | `&apos;` | Attribute bao bằng nháy đơn |

Ví dụ:

```xml
<message>Tom &amp; Jerry &lt;example&gt;</message>
```

XML parser tái tạo text logic:

```text
Tom & Jerry <example>
```

### 3.1. Khi nào phải escape `&`?

Trong element text, `&` bắt đầu một reference, do đó một ký tự ampersand dữ liệu thường phải biểu diễn thành `&amp;`.

Ví dụ sai:

```xml
<company>Research & Development</company>
```

Đó không phải XML well-formed vì `&` không tạo reference hợp lệ.

Ví dụ đúng:

```xml
<company>Research &amp; Development</company>
```

**Ngoại lệ về nguyên lý:** XML source có thể chứa entity/reference hợp lệ như `&lt;`, `&#38;` hoặc `&#x26;`. Tuy nhiên, khi nhận **untrusted input làm dữ liệu**, đừng cố nhận diện và giữ nguyên các chuỗi trông như entity. Đưa raw input vào writer để nó quyết định escaping. Nếu người dùng thực sự nhập text `&amp;`, giá trị logic phải vẫn là năm ký tự `&`, `a`, `m`, `p`, `;`.

### 3.2. Khi nào phải escape `<`?

`<` bắt đầu markup. Khi nó là dữ liệu trong text/attribute, phải được encode.

Ví dụ:

```text
5 < 10
```

Nguồn XML an toàn:

```xml
<comparison>5 &lt; 10</comparison>
```

### 3.3. `>` có thể xuất hiện trực tiếp nhưng cần chú ý `]]>`

XML 1.0 cho phép nhiều trường hợp `>` xuất hiện trực tiếp trong character data. Tuy nhiên, chuỗi `]]>` **không được phép xuất hiện nguyên văn trong character data** vì có ý nghĩa kết thúc CDATA.

Ví dụ input text:

```text
payload ends with ]]>
```

Nguồn XML an toàn có thể là:

```xml
<note>payload ends with ]]&gt;</note>
```

**Thực hành dễ review:** XML writer có thể encode `>` thành `&gt;` khi cần hoặc luôn encode nó nếu chính sách serializer chọn vậy. Không tự tuyên bố mọi ký tự `>` trong text đều bắt buộc escape; yêu cầu cốt lõi là nguồn XML phải hợp lệ và giữ nguyên logical text.

### 3.4. Quote trong element text và attribute khác nhau

Trong **element text**, dấu `"` và `'` thường được phép xuất hiện trực tiếp. Trong **attribute** bao bằng nháy kép, ký tự `"` bên trong phải được escape; với attribute bao nháy đơn, ký tự `'` phải được escape.

Ví dụ an toàn:

```xml
<note title="Lan &quot;VIP&quot; &amp; friends">
  She's ready.
</note>
```

Đừng dùng một hàm “escape XML” tự viết mà không xác định nó đang dùng cho **text** hay **attribute**.

## 4. Element text: để XML writer tạo content

Element text là nội dung giữa một start tag và end tag:

```xml
<description>Data here</description>
```

Một XML writer nên nhận:
- Element name do **mã ứng dụng cố định**.
- Data string do client/user cung cấp.
- Yêu cầu “ghi giá trị như **text node**”.

Writer sẽ encode những ký tự cấu trúc để dữ liệu không trở thành markup.

### 4.1. Dùng DOM/text node thay nối chuỗi

Mô hình tốt:

```text
Untrusted value
    -> validate domain/Unicode/XML character policy
    -> writer.writeCharacters(value)
    -> XML document
    -> trusted XML parser
    -> same logical value
```

Mô hình lỗi:

```text
Untrusted value
    -> string concatenation into "<name>" + value + "</name>"
    -> markup injection hoặc malformed XML
```

### 4.2. Encoding không phải lọc bỏ nội dung người dùng

Một chuỗi chứa chữ `<example>` có thể là tên sản phẩm hoặc đoạn mô tả **hợp lệ**. Không cần loại bỏ chữ `<` để ngăn XML injection; cần đảm bảo khi xuất XML, nó trở thành data.

Ngược lại, các domain rules khác vẫn có thể từ chối:
- Trường quá dài.
- Control characters không được phép.
- Một ID chứa dấu slash ngoài grammar.
- Text vi phạm chính sách sản phẩm.

**Validation quyết định giá trị hợp lệ về nghiệp vụ; XML encoding quyết định cách biểu diễn giá trị khi đi vào XML.**

## 5. Attribute values: phải biết ký tự bao quanh

Hai dạng attribute value hợp lệ:

```xml
<item name="A &amp; B"/>
<item name='Alice &apos;Example&apos;'/>
```

Nếu chọn attribute bao bằng `"`, encoder phải bảo vệ dấu `"`. Nếu bao bằng `'`, phải bảo vệ dấu `'`. Dùng **XML writer API** giúp không cần tự quản lý quote policy.

Một ví dụ raw concatenation nguy hiểm:

```python
# KHÔNG NÊN.
xml_document = '<item name="' + user_name + '"/>'
```

Nếu user_name có ký tự quote, cấu trúc attribute có thể bị thay đổi. XML serializer giải quyết bằng cách escape theo context.

### 5.1. Whitespace normalization của XML attribute

Attribute values có xử lý whitespace riêng theo XML parser và DTD type semantics. Đặc biệt, các ký tự **tab, carriage return và line feed** xuất hiện trực tiếp trong attribute source có thể được chuẩn hóa trong quá trình đọc.

Ví dụ một giá trị logic chứa line break không thể luôn được round-trip bằng cách chép nguyên line break vào attribute quoted string. Nếu cần bảo toàn chính xác ký tự whitespace:
- Ưu tiên **element text** khi dữ liệu có nhiều dòng.
- Hoặc dùng writer/serializer hiểu attribute rules và numeric character references cho các ký tự cần bảo toàn.
- Test **parse round-trip** thay vì chỉ nhìn XML source.

Một số writer có thể xuất `&#xA;`, `&#xD;` hoặc `&#x9;` trong attributes để giữ các ký tự này. Đừng tự viết XML source rồi giả định raw newline và reference được XML processor xử lý y hệt nhau.

### 5.2. Attribute không phải vị trí cho mọi cấu trúc dữ liệu

Nếu giá trị chứa nhiều dòng, nhiều paragraphs, blob lớn hoặc rich content, một text element/child elements có thể phù hợp hơn attribute. Không ép mọi thông tin vào attribute rồi cố sửa bằng một hàm escape phức tạp.

## 6. XML 1.0 không cho phép mọi Unicode character

Một điểm thường bị bỏ quên: **escape các dấu `<`/`&` chưa đủ để tạo XML well-formed**. XML 1.0 có **tập ký tự hợp lệ**. Một số code points như `U+0000` hoặc isolated surrogate code points không được dùng trong XML 1.0 document.

Theo `Char` production của XML 1.0 (phiên bản phổ biến, Fifth Edition), dải code point hợp lệ về cơ bản là:

```text
#x9 | #xA | #xD |
[#x20-#xD7FF] |
[#xE000-#xFFFD] |
[#x10000-#x10FFFF]
```

Điều này có nghĩa:
- `U+0009` (tab), `U+000A` (LF) và `U+000D` (CR) được phép.
- `U+0000` (NUL) không được phép.
- Nhiều control characters thấp hơn `U+0020` không hợp lệ.
- Surrogate code points `U+D800–U+DFFF` không được phép.
- `U+FFFE` và `U+FFFF` không thuộc dải được phép.
- Những noncharacters/controls khác có thể cần chính sách hạn chế hơn tùy nghiệp vụ/profiles, dù `Char` production rộng hơn.

**Không thể biến U+0000 thành XML 1.0 hợp lệ chỉ bằng ghi `&#x0;`.** Một numeric character reference đến ký tự bị cấm vẫn không phải lối thoát hợp lệ.

### 6.1. XML 1.1 khác XML 1.0

XML 1.1 có quy tắc về một số control characters và character references khác XML 1.0. Không dùng XML 1.1 như một cách “cho phép mọi binary bytes”; không phải mọi ký tự đều hợp lệ và phía nhận phải hỗ trợ XML 1.1.

Đối với API thông thường, **chọn XML 1.0 trừ khi có lý do tương thích rõ**, xác định encoding (thường UTF-8) và validate XML 1.0 characters.

### 6.2. Không tự thay ký tự invalid bằng cách im lặng

Có thể có những chính sách hợp lệ:
- Từ chối request hoặc record.
- Thông báo field nào không hợp lệ.
- Thay ký tự bằng `U+FFFD` theo hợp đồng dữ liệu.
- Chuyển binary content thành base64 ở một element chuyên biệt.

Nhưng **đừng âm thầm cắt bỏ invalid chars** trong mã định danh, chữ ký hoặc dữ liệu có tính toàn vẹn cao. Việc thay đổi nội dung có thể tạo collision hoặc làm mất chứng cứ.

## 7. Python: ưu tiên `xml.etree.ElementTree`

Thay vì ghép raw strings, tạo tree bằng API:

```python
from xml.etree import ElementTree as ET

def make_customer_xml(customer_id: str, name: str) -> bytes:
    root = ET.Element("customer", {"id": customer_id})
    ET.SubElement(root, "name").text = name
    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )

xml_bytes = make_customer_xml(
    'C-"42"&',
    'Lan & Friends <Premium>',
)
print(xml_bytes.decode("utf-8"))
```

`ElementTree` xử lý việc escape text và attribute theo XML grammar thay vì nối chuỗi thủ công. Thực tế XML source có thể khác các ví dụ do writer chọn cách quote/serialize; **điểm quan trọng là dữ liệu logic được giữ nguyên khi parser đọc lại**.

### 7.1. XML serializer chưa chắc tự từ chối mọi invalid char

Không nên suy rằng mọi serializer đều kiểm tra đầy đủ XML `Char` production trước khi xuất. Một số thư viện có thể tạo bytes chứa ký tự cấm và để lỗi xuất hiện khi parser phía nhận đọc lại.

Nên xác định rõ validation policy hoặc kiểm tra round-trip trong thử nghiệm; với untrusted input, có thể dùng một hàm kiểm tra XML 1.0 code points trước khi serialize.

Ví dụ validation không tự sửa dữ liệu:

```python
def xml10_char_allowed(char: str) -> bool:
    cp = ord(char)
    return (
        cp in (0x09, 0x0A, 0x0D)
        or 0x20 <= cp <= 0xD7FF
        or 0xE000 <= cp <= 0xFFFD
        or 0x10000 <= cp <= 0x10FFFF
    )

def require_xml10_text(value: object) -> str:
    if type(value) is not str:
        raise TypeError("Expected Unicode string")

    if len(value) > 20_000:
        raise ValueError("XML field is too long")

    if not all(xml10_char_allowed(char) for char in value):
        raise ValueError("Value contains invalid XML 1.0 character")

    return value
```

Hàm trên kiểm tra **char legality theo XML 1.0** và một giới hạn độ dài giả định, nhưng **không kiểm tra nghiệp vụ** như email, ID, quyền xem dữ liệu hay loại tài liệu. Các Unicode noncharacters khác có thể được hạn chế thêm theo profile/interoperability policy.

### 7.2. Kết hợp validator với writer

```python
from xml.etree import ElementTree as ET

def build_customer(customer_id: str, name: str) -> bytes:
    checked_id = require_xml10_text(customer_id)
    checked_name = require_xml10_text(name)

    # Schema/ID rule cụ thể cần được kiểm tra riêng.
    root = ET.Element("customer")
    root.set("id", checked_id)
    ET.SubElement(root, "name").text = checked_name

    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )
```

Tất cả **element names và attribute names** do server quyết định; user chỉ điều khiển **values**.

### 7.3. Không lưu giá trị đã escape làm dữ liệu gốc

Ví dụ bạn lưu text `Research &amp; Development` vào database với ý định nó đã “an toàn XML”. Khi hiển thị trong HTML hoặc xuất CSV, dữ liệu có thể bị double-encoding hoặc được hiểu sai.

**Lưu dữ liệu nguyên bản đã qua domain validation. Encode khi ghi vào từng output context.**

## 8. `xml.sax.saxutils.escape`: chỉ dùng khi đúng context

Python có các hàm hỗ trợ escape XML:

```python
from xml.sax.saxutils import escape, quoteattr

text_value = '5 < 10 & "quoted"'
print(escape(text_value))
# 5 &lt; 10 &amp; "quoted"

attribute_value = 'Lan "VIP" & friends'
print(quoteattr(attribute_value))
# Trả về chuỗi đã bao bởi kiểu quote phù hợp.
```

Phân biệt:
- `escape` mặc định escape một số ký tự cần cho **XML character data**, không tự bao giá trị bằng quote delimiter.
- `quoteattr` tạo XML attribute value **bao gồm dấu quote phù hợp**, xử lý escape/whitespace theo API của nó.
- Không dùng `escape` cho dynamic attribute rồi tự nối quote nếu chưa kiểm tra đúng context.
- Không dùng `quoteattr` như một encoder cho XPath expression hoặc HTML/JavaScript.
- Kiểm tra XML 1.0 valid characters và domain validation riêng.

**Nếu đang xây cả một document**, ưu tiên `ElementTree`/XML writer hơn việc lắp ráp start/end tags bằng nhiều đoạn text đã escaped.

## 9. Java: `XMLStreamWriter` (StAX) cho XML text và attribute

Java có streaming XML writers để tạo output mà không phải nối markup thô. Ví dụ:

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamWriter;

public final class CustomerXml {
    public static String encode(
            String customerId,
            String customerName
    ) throws Exception {
        ByteArrayOutputStream output =
            new ByteArrayOutputStream();

        XMLStreamWriter writer =
            XMLOutputFactory.newFactory()
                .createXMLStreamWriter(output, "UTF-8");

        try {
            writer.writeStartDocument("UTF-8", "1.0");
            writer.writeStartElement("customer");
            writer.writeAttribute("id", customerId);

            writer.writeStartElement("name");
            writer.writeCharacters(customerName);
            writer.writeEndElement();

            writer.writeEndElement();
            writer.writeEndDocument();
            writer.flush();
        } finally {
            writer.close();
        }

        return output.toString(StandardCharsets.UTF_8);
    }
}
```

Điểm cốt lõi:
- `writeStartElement("customer")` chọn tên element do server quyết định.
- `writeAttribute("id", customerId)` đặt untrusted string ở **attribute value**.
- `writeCharacters(customerName)` đặt untrusted string ở **text content**.
- Writer tự tạo markup và escaping theo context.

**Lưu ý API/implementation:** Writer implementations có thể khác về cách validate illegal XML chars, auto-escaping, DTD và namespaces. Kiểm tra XML 1.0 character rules, lỗi serialize và parse round-trip với implementation/runtime thực tế. Mã là minh họa cho StAX và chưa kiểm soát field lengths/schema/business authorization.

### 9.1. Đừng dùng `writeRaw` hoặc tự viết markup cho dữ liệu

Nhiều thư viện có helper cho phép raw XML hoặc unescaped output. Chỉ dùng chúng cho markup đã được developer kiểm soát và hiểu rõ parser context.

Ví dụ chống mẫu:

```java
// KHÔNG NÊN (minh họa một API ghi source thô):
// rawWriter.writeRaw("<name>" + userName + "</name>");
```

Nếu cần chèn **XML subtree**, parse một cấu trúc đã xác minh rồi thêm nodes qua DOM/streaming API có kiểm soát. Không coi text input là “trusted XML” chỉ vì nó có thể parse được.

## 10. .NET: `XmlWriter` và `XmlWriterSettings`

Trong .NET, `XmlWriter` cung cấp những phương thức tách cú pháp và dữ liệu:

```csharp
using System;
using System.IO;
using System.Text;
using System.Xml;

public static class CustomerXml
{
    public static byte[] Build(
        string customerId,
        string customerName
    )
    {
        using var output = new MemoryStream();

        var settings = new XmlWriterSettings
        {
            Encoding = new UTF8Encoding(false),
            ConformanceLevel = ConformanceLevel.Document,
            CheckCharacters = true,
            Indent = false
        };

        using (var writer = XmlWriter.Create(output, settings))
        {
            writer.WriteStartDocument();
            writer.WriteStartElement("customer");
            writer.WriteAttributeString("id", customerId);
            writer.WriteElementString("name", customerName);
            writer.WriteEndElement();
            writer.WriteEndDocument();
        }

        return output.ToArray();
    }
}
```

Các API như `WriteString`, `WriteElementString` và `WriteAttributeString` xử lý escaping đúng vị trí. `CheckCharacters = true` yêu cầu writer kiểm tra tính hợp lệ của XML characters trong phạm vi implementation.

Đây là **tạo XML**, không phải **parse XML từ nguồn chưa tin cậy**. Khi parse, phải cấu hình `XmlReaderSettings` riêng để giới hạn DTD/external entities/resource use.

### 10.1. Không dùng `WriteRaw` cho user input

`XmlWriter.WriteRaw` ghi raw markup, nên không được truyền chuỗi từ user nếu muốn nó là text/attribute value. Chỉ một đoạn `WriteRaw` có nguồn dữ liệu sai cũng có thể phá các bước dùng `WriteString` an toàn trước đó.

## 11. JavaScript: DOM và `XMLSerializer`

Trong môi trường có DOM APIs (ví dụ trình duyệt), có thể xây XML document bằng nodes:

```javascript
function buildCustomerXml(customerId, customerName) {
  const documentNode =
    document.implementation.createDocument(
      null,
      "customer",
      null
    );

  const root = documentNode.documentElement;
  root.setAttribute("id", customerId);

  const name = documentNode.createElement("name");
  name.textContent = customerName;
  root.appendChild(name);

  return new XMLSerializer().serializeToString(documentNode);
}
```

Ở đây:
- `createElement("name")` dùng tên element do developer chọn.
- `textContent` ghi logical text thay vì parse markup.
- `setAttribute` ghi value theo DOM semantics.
- `XMLSerializer` chuyển DOM tree thành XML source, xử lý escaping.

**Không nhầm:** Browser DOM APIs không sẵn có trong Node.js runtime mặc định; ở server-side JavaScript cần thư viện DOM/XML builder được review và biết rõ mode XML. Nên kiểm thử runtime thật.

### 11.1. XML trong DOM không phải HTML trong DOM

Một DOM `XMLDocument` và một HTML `Document` có parser/serialization semantics khác nhau. Một thao tác `innerHTML` trong HTML context không được coi như XML-safe writer. Dùng text node/attribute setter để tránh việc input trở thành markup.

### 11.2. Tên element động vẫn là vấn đề khác

Không dùng raw user input làm `createElement(userType)` hoặc namespace/attribute name tùy ý. Ngay cả khi API có validation về XML Names, ứng dụng vẫn có thể tạo một **structure không hợp business schema**.

Tốt hơn:
- Element/attribute names được code chọn.
- Nếu cần dynamic type, dùng **allowlist** map từ business enum sang node names đã duyệt.
- Dữ liệu của user chỉ đi vào text/attribute value.

## 12. Go: `encoding/xml` với struct tags cố định

Go có package `encoding/xml`:

```go
package main

import (
    "encoding/xml"
    "fmt"
)

type Customer struct {
    XMLName xml.Name `xml:"customer"`
    ID      string   `xml:"id,attr"`
    Name    string   `xml:"name"`
}

func main() {
    value := Customer{
        ID:   `C-"42"&`,
        Name: "Lan & Friends <Premium>",
    }

    output, err := xml.Marshal(value)
    if err != nil {
        panic(err)
    }

    fmt.Println(string(output))
}
```

Ở ví dụ này:
- Struct tags `xml:"customer"`, `xml:"id,attr"`, `xml:"name"` do developer kiểm soát.
- `encoding/xml` serialize values theo XML rules.
- `xml.Marshal` có thể trả lỗi với dữ liệu không được hỗ trợ.
- Không dùng raw string concatenation để ghép element tags.

Cần thêm domain validation, field limits và policy về XML name/namespaces nếu dữ liệu đầu vào có cấu trúc phức tạp.

## 13. Bảng so sánh API theo ngôn ngữ

| Ngôn ngữ/runtime | API ưu tiên | Dữ liệu text | Dữ liệu attribute |
| --- | --- | --- | --- |
| Python | `ElementTree` | `element.text = value` | `element.set("name", value)` |
| Python | `xml.sax.saxutils` | `escape(value)` khi cần | `quoteattr(value)` |
| Java | `XMLStreamWriter` | `writeCharacters(value)` | `writeAttribute(name, value)` |
| .NET | `XmlWriter` | `WriteString(value)` | `WriteAttributeString(name, value)` |
| Browser JS | DOM + `XMLSerializer` | `textContent = value` | `setAttribute(name, value)` |
| Go | `encoding/xml` | Struct field/tag | `xml:"field,attr"` |

**Chọn API hiểu context thay vì tự nhớ bảng ký tự.** Bảng entity ở mục 3 hữu ích để phân tích hoặc review, nhưng production XML generation nên do thư viện serializer/writer đảm nhiệm.

## 14. XML names, namespace và prefix không phải text value

Đây là một ranh giới riêng. Ví dụ:

```xml
<customer tier="gold"/>
```

`customer`, `tier` là **names**. Không thể bảo vệ tên element tùy ý bằng cách dùng text escaping `&lt;`/`&amp;`; chúng phải tuân quy tắc **XML Name/QName** và cấu trúc của schema.

Sai về thiết kế:

```python
# KHÔNG NÊN: user quyết định cú pháp XML tag.
markup = "<" + user_tag + ">" + data + "</" + user_tag + ">"
```

Với XML builder, một giá trị không phải XML Name có thể bị từ chối hoặc tạo document sai; nhưng ngay cả XML Name hợp lệ vẫn có thể chọn node **không được phép trong business protocol**.

### 14.1. Allowlist cho dynamic element names

```python
ALLOWED_FIELDS = {
    "displayName": "name",
    "department": "department",
}

def field_element_from_key(root, key: str, value: str):
    tag = ALLOWED_FIELDS.get(key)
    if tag is None:
        raise ValueError("Unsupported XML field name")

    from xml.etree import ElementTree as ET
    ET.SubElement(root, tag).text = value
```

Tên `name`/`department` do server xác định. User chọn **business key** trong allowlist, không chọn raw XML syntax.

### 14.2. Namespace URI và prefix

XML namespace có **URI identity** và prefix/qualified name mappings. Nếu untrusted input được dùng làm namespace URI, prefix hoặc QName, có thể tạo tài liệu hợp cú pháp nhưng sai schema/semantics, làm sai signature verification hoặc hệ thống routing downstream.

Nên:
- Namespace URI/prefix cố định theo protocol.
- Dùng namespace-aware XML APIs.
- Tách display data khỏi schema control fields.
- Test trường hợp default namespace, prefix rebinding và các attributes được khai báo ở namespace khác.

**XML escape không chứng minh namespace hoặc element identity an toàn.**

## 15. CDATA không phải biện pháp “khỏi cần encode”

CDATA cho phép chứa nhiều ký tự markup như text mà không cần entity escaping trong phạm vi CDATA section:

```xml
<note><![CDATA[5 < 10 & keep going]]></note>
```

Nhưng **CDATA vẫn có delimiter đặc biệt**: `]]>` kết thúc CDATA. Nếu raw input chứa chuỗi ấy, một phép nối:

```python
# KHÔNG NÊN: user value có thể đóng CDATA.
xml_document = "<note><![CDATA[" + value + "]]></note>"
```

có thể tạo XML không hợp lệ hoặc làm lệch structure.

### 15.1. Phòng vệ

- **Ưu tiên regular text nodes** và XML writer.
- Nếu protocol bắt buộc CDATA, dùng API CDATA của writer có xử lý/splitting an toàn theo implementation.
- Không tự “thay dấu ngoặc” bằng regex thiếu kiểm thử.
- Test input chứa `]]>` và các invalid XML characters.
- Không suy rằng CDATA bảo vệ các sink tiếp theo (HTML/SQL/XPath).

Giá trị đọc ra từ CDATA vẫn là dữ liệu logic, không có “nhãn trusted” đặc biệt.

## 16. Comments và processing instructions có delimiter riêng

XML comment:

```xml
<!-- Application note -->
```

Theo XML grammar, **comment content không được chứa chuỗi `--`** và không được kết thúc bằng `-` trước delimiter đóng. Do đó XML text escaping không phải công cụ chung để chèn user text vào comment.

Tương tự, processing instruction:

```xml
<?target instruction-data?>
```

có delimiter `?>` và quy tắc tên target. Không dùng raw input làm PI target/data.

**Phòng vệ thực tế:**
- Không đưa dữ liệu user vào XML comment hoặc PI nếu không cần.
- Nếu protocol yêu cầu, dùng XML writer API chuyên biệt và validate theo grammar comment/PI.
- Không đặt secrets/PII trong comments vì chúng vẫn hiện diện trong XML source và logs.
- Đừng nghĩ `&lt;`/`&amp;` sẽ xử lý được mọi delimiter ở mọi context.

## 17. XML entities và double encoding

Đầu vào user có thể chứa chuỗi ký tự:

```text
Already wrote &amp; in a text field
```

Nếu ứng dụng nhận đó là **data**, output XML text nên trông như:

```xml
<note>Already wrote &amp;amp; in a text field</note>
```

XML parser đọc lại thành **chính chuỗi gốc**:

```text
Already wrote &amp; in a text field
```

Đây **không phải lỗi double encoding** nếu user cố tình nhập literal `&amp;`. Lỗi xảy ra khi ứng dụng:
1. Pre-escape giá trị thành XML source fragment.
2. Lưu pre-escaped value như data.
3. Đưa nó vào writer khiến `&` được escape thêm.
4. Phía nhận thấy text `&amp;` khi nghiệp vụ muốn ký tự `&`.

### 17.1. Quy tắc tránh double encoding

**Lưu, truyền trong model và xử lý business dưới dạng dữ liệu logic; encode đúng một lần khi serialize sang XML source.**

Đừng:
- Dùng `html.escape` trước rồi truyền vào `ElementTree`.
- Tự thay `&` thành `&amp;` rồi gọi `WriteString`.
- Decode XML entity sau khi đã XML-escape theo cách làm thay meaning.
- Xây chuỗi XML rồi đưa qua một XML encoder thứ hai mà không xác định nó là text hay markup.

### 17.2. Có nên “bỏ qua entity đã tồn tại” khi escape không?

Một hàm cố giữ nguyên `&lt;` nhưng escape `&other;` phải phân biệt entity references thật với user text. Khi user dữ liệu có literal `&lt;`, giữ nguyên như syntax sẽ làm thay đổi logical value.

Tốt hơn: **không tự detect entity trong raw data**. Một writer có thể bảo vệ đúng data mà không cần đoán chuỗi nào “đã encoded”.

## 18. XML encoding và XML parsing là hai mối đe dọa khác nhau

Một service có thể vừa **xuất XML** vừa **nhận XML**. Hai đường này cần kiểm soát khác nhau:

- **Xuất XML:** bảo vệ text/attribute/context bằng writer.
- **Nhận XML:** cấu hình parser, DTD, entity expansion, external resource access, size/depth limits.

### 18.1. XXE không được ngăn bằng XML encoder

**XML External Entity (XXE)** xảy ra khi một parser chấp nhận các cơ chế entity/DTD hoặc external references theo cấu hình không an toàn và xử lý tài nguyên bên ngoài ngoài ý định.

Một XML writer an toàn **không sửa parser XXE** ở dịch vụ khác nếu dịch vụ đó nhận cả một XML document do người dùng cung cấp.

Khi parse untrusted XML:
- Disable hoặc giới hạn DTD nếu nghiệp vụ không cần.
- Disable external general/parameter entities và external DTD loading theo parser.
- Không cho resolver tự đọc file/network ngoài policy.
- Hạn entity expansion, document bytes, depth và processing time.
- Review XInclude/schema imports/references nếu có.
- Dùng parser APIs có secure defaults đã kiểm tra theo phiên bản.

**Không dùng XML escaping như một biện pháp “sanitize XML document trước khi parse”.** Escaping toàn bộ tài liệu sẽ biến markup thành text, còn giữ lại markup có chọn lọc là một bài toán parser/sanitizer/phân quyền hoàn toàn khác.

### 18.2. XML bombs và availability

Ngay cả khi không có external file access, các cơ chế entities, nesting, attributes hoặc documents rất lớn vẫn có thể tiêu tốn CPU/RAM. Thiết lập size/depth/resource limits và test các parser implementations trong môi trường được phép.

## 19. XML encoding không ngăn XPath injection

XPath là ngôn ngữ dùng để chọn nodes hoặc đánh giá biểu thức trên XML document. XPath có **ngữ pháp riêng** cho string literals, predicates, path expressions và functions.

Một lỗi thường gặp:

```python
# KHÔNG NÊN: user_id thành một phần của XPath expression.
expression = "//customer[@id='" + user_id + "']"
matches = document.xpath(expression)
```

Dù `user_id` được XML-escape, điều đó **không bảo đảm XPath expression vẫn giữ nguyên cấu trúc**. XML escaping giải quyết dấu `<`/`&` ở XML source; XPath string literal sử dụng quote/delimiter theo cú pháp XPath.

### 19.1. Dùng XPath variables

Trong Python `lxml`, một ví dụ dùng binding giá trị:

```python
from lxml import etree

def find_customer_by_id(root: etree._Element, user_id: str):
    if type(user_id) is not str or len(user_id) > 100:
        raise ValueError("Invalid customer ID")

    return root.xpath(
        ".//customer[@id = $wanted]",
        wanted=user_id,
    )
```

**Phân biệt hai trách nhiệm:**
- XPath expression `".//customer[@id = $wanted]"` do server viết cố định.
- Biến `wanted` nhận untrusted string như **giá trị**, không bị nối thành XPath syntax.

Còn phải:
- Parse XML an toàn nếu nguồn XML không tin cậy.
- Xác minh `root` là đúng document/scope.
- Kiểm tra quyền truy cập từng customer/tenant.
- Giới hạn số nodes và kết quả.
- Không cho input quyết định XPath expression tự do.

### 19.2. Dynamic XPath selectors

Nếu user được phép chọn trường để filter:

```text
"name" -> XPath field name
"id"   -> XPath field id
```

đừng tự ghép một arbitrary field selector từ raw input. Sử dụng **allowlist** ánh xạ business field name sang những XPath expressions đã duyệt.

**XML-escape tên field không làm nó thành XPath name hợp lệ hay được phép.**

## 20. XML encoding không ngăn XQuery hoặc XSLT injection

### 20.1. XQuery có ngôn ngữ riêng

Nếu ứng dụng ghép raw input vào XQuery source, input có thể thay đổi biểu thức. XML writer không tự biến giá trị đó thành XQuery data.

Hướng đúng:
- Giữ XQuery program cố định.
- Dùng external variables hoặc parameter APIs của processor.
- Giới hạn dynamic query templates.
- Không truyền raw field/path expression từ người dùng.
- Kiểm tra query cost và quyền dữ liệu.

### 20.2. XSLT là một chương trình xử lý XML

XSLT stylesheet có templates, expressions và tùy processor có thể truy cập external resources. Nếu ứng dụng cho client cung cấp một stylesheet tùy ý, **XML encoding data input không giải quyết quyền của stylesheet**.

Hướng phòng vệ:
- Stylesheet/template do server quản lý.
- Không chấp nhận raw XSLT của user trừ khi có sandbox policy rõ.
- Disable/giới hạn external document access và extension functions.
- Dùng XSLT parameter binding khi chèn dữ liệu.
- Hạn thời gian xử lý, bộ nhớ và output size.
- Không thực thi XSLT trong process có filesystem/network secrets quá rộng.
- Kiểm thử trên đúng processor/version.

Một stylesheet đúng cú pháp XML vẫn có thể **thực hiện hành vi mà ứng dụng không muốn**. Well-formed XML không đồng nghĩa an toàn khi thực thi.

## 21. XML được nhúng trong SVG, RSS và tài liệu active content

XML thường được dùng làm **container syntax** cho một định dạng có hành vi riêng.

Ví dụ:
- **SVG**: có URL attributes, external references và trong một số môi trường có script/event handlers.
- **RSS/Atom**: có descriptions, links, embedded HTML.
- **XHTML**: markup có thể được trình duyệt diễn giải thành DOM.
- **Office-like XML packages**: nhiều XML parts, relationships, metadata và references.
- **SOAP**: XML envelope với body/header mang ý nghĩa nghiệp vụ.
- **SAML/XML signatures**: tài liệu XML có claims, IDs và chữ ký số.

### 21.1. XML-encoded text không làm mọi URI attribute an toàn

Giả sử một ứng dụng tạo SVG:

```xml
<svg xmlns="http://www.w3.org/2000/svg">
  <a href="https://docs.example.com/help">
    <text>Help</text>
  </a>
</svg>
```

Nếu URL có thể do client cung cấp, XML writer chỉ bảo vệ dấu quote/ampersand **ở attribute syntax**. Nó **không tự kiểm tra protocol, origin, redirect hay behavior của SVG viewer**.

Với URL-bearing attributes:
1. Parse URL theo URL grammar.
2. Allowlist schemes/origins hoặc asset IDs theo nghiệp vụ.
3. Từ chối control characters/credentials/unsupported schemes.
4. Dùng XML writer để ghi attribute value.
5. Áp browser/CSP/sandbox policy khi file được hiển thị trong browser.
6. Không để untrusted SVG active content được phục vụ dưới quyền origin nhạy cảm nếu không có isolation.

**Mã hóa XML và kiểm tra URL phải là hai bước riêng.**

### 21.2. RSS/Atom có thể mang HTML dưới dạng text

Một feed description có thể cần chứa literal HTML markup dưới dạng text hoặc một loại rich content được protocol cho phép. Nếu user text không phải trusted markup:
- XML serializer đưa nó vào text node.
- Nếu client sẽ render text thành HTML, **client vẫn phải dùng safe DOM/text APIs**.
- Nếu nghiệp vụ thật sự cho rich HTML, cần HTML sanitization/allowlist riêng ở nơi đưa HTML vào DOM, không chỉ XML escaping.

Không hiểu nhầm việc feed trả `&lt;p&gt;` là “nội dung HTML đã an toàn trong mọi ngữ cảnh”.

## 22. XML trong HTTP: charset, headers và dữ liệu

Một HTTP response trả XML nên khai báo content type phù hợp:

```http
Content-Type: application/xml; charset=utf-8
```

Trong XML document, declaration có thể ghi:

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

### 22.1. Encoding characters khác output escaping

**UTF-8** là character encoding dùng để biến Unicode thành bytes. **XML escaping** biến những ký tự có ý nghĩa cấu trúc thành entity/character references trong XML source.

Hai việc độc lập:
- UTF-8 không làm `<` mất nghĩa markup.
- XML escaping không tự sửa charset mismatch.
- XML declaration và actual bytes nên thống nhất.

Dùng serializer xuất thẳng bytes đúng encoding, không tạo chuỗi với declaration UTF-8 rồi gửi bytes encoding khác.

### 22.2. HTTP header không được bảo vệ bằng XML escaping

Một filename trong `Content-Disposition` hoặc response header khác phải được xây bằng API HTTP phù hợp, chống CRLF/header injection theo ngữ cảnh header. XML-escaping filename rồi nội suy nó vào header **không phải cách phòng vệ chuẩn**.

### 22.3. XML response và browser sniffing

Khi xuất file/download từ input người dùng:
- Chọn content type theo nghiệp vụ.
- Áp `X-Content-Type-Options: nosniff` khi phù hợp.
- Không phục vụ raw XML/SVG active content dưới origin có credential nếu không cần.
- Dùng CSP/sandbox/attachment disposition theo mục tiêu hiển thị.
- Không cho user tự đặt header values.

Encoding chỉ xử lý **XML data grammar**, không thay chính sách **phân phối content**.

## 23. XML Digital Signature và canonicalization không phải XML encoding

Trong XML Digital Signature, canonicalization (*C14N*) giúp tạo một biểu diễn ổn định cho phần XML được ký/xác minh. Nó có thể xử lý namespace declarations, attribute order và những chi tiết cú pháp theo thuật toán được lựa chọn.

**C14N không phải sanitizer.** Nó không làm attacker-controlled data thành trusted, không xác nhận người gửi có quyền và không đảm bảo một ứng dụng chọn đúng signed node.

### 23.1. Tại sao `escape` và `canonicalize` khác nhau?

- **XML escape:** bảo vệ text/attribute values khỏi bị hiểu thành markup khi serialize.
- **XML canonicalization:** chuẩn hóa biểu diễn của một node-set/XML fragment theo canonicalization algorithm phục vụ so sánh/chữ ký.
- **Signature validation:** xác minh cryptographic signature và references theo policy.
- **Business authorization:** quyết định signed assertion/document có được phép thực hiện hành động nào.

### 23.2. XML signature wrapping

Trong một số luồng SAML/SOAP/XML security, ứng dụng có thể:
1. Xác minh chữ ký của một XML element hợp lệ.
2. Sau đó lấy **element khác** có cùng tên/chức năng để sử dụng claims/authorization.

Đây là kiểu rủi ro **signature wrapping / signed-node selection confusion**, không phải vấn đề chỉ cần `&lt;`/`&amp;` escaping.

Phòng vệ:
- Xác minh chính xác referenced/signed element.
- Liên kết node dùng để thực hiện hành động với node đã được signature-verified.
- Kiểm tra ID uniqueness và duplicate IDs.
- Hạn algorithms/references/transforms theo policy.
- Không cho external reference resolution ngoài nhu cầu.
- Không tự sửa hoặc reserialize signed content theo cách khiến verification và sử dụng nhìn vào representations khác nhau.
- Dùng thư viện chữ ký đã được review và test các trường hợp node selection ambiguity.

**Một XML document vừa well-formed vừa có chữ ký hợp lệ vẫn có thể không được phép về nghiệp vụ nếu issuer/audience/tenant/expiry không đúng.**

## 24. XML Schema (XSD) validation bổ trợ, không thay XML encoder

XSD/schema validation có thể xác định:
- Element/attribute names được phép.
- Thứ tự và cardinality của elements.
- Data types, required fields và enumerations.
- Min/max lengths, facets và cấu trúc document.

Ví dụ một protocol có element `<order>` với `<id>` và `<status>` cố định. Dùng XML writer giúp values không đổi markup; schema validation giúp xác nhận document đúng **business schema**.

### 24.1. XSD không tự chống XXE hoặc injection ở downstream

Một XML document hợp XSD vẫn có thể:
- Chứa resource ID của tenant khác.
- Chứa một URL không được phép backend fetch.
- Chứa text nguy hiểm nếu client render nó thành HTML.
- Được dùng trong XPath expression nối chuỗi.
- Vượt resource budget nếu schema/processor cho phép cấu trúc rất lớn.

Cần cấu hình XSD validator để không tự tải external schemas/resources từ `schemaLocation` do client đưa ngoài policy. Có thể dùng schema đã lưu/trusted catalog và giới hạn resolution.

### 24.2. Validate output theo schema khi nghiệp vụ cần

Quy trình:
1. Validate dữ liệu đầu vào theo contract.
2. Dựng XML bằng writer/DOM.
3. Kiểm tra well-formedness và XSD/schema khi cần.
4. Đảm bảo parser/validator có secure settings.
5. Gửi đúng bytes/headers.

**Không bao giờ dùng XML schema validation làm thay thế XML escaping ở quá trình serialize**; nếu raw input làm hỏng cấu trúc trước validation, hậu quả có thể xảy ra từ chính cách tài liệu được dựng.

## 25. Tính đúng đắn của whitespace và encoding

Những lỗi tinh vi không phải lúc nào cũng làm hỏng XML:
- Spaces bị `trim()` trước khi ghi.
- Text line breaks bị normalize theo document/attribute context.
- Unicode NFC/NFD bị thay đổi và gây sai ID.
- Ampersand bị encode hai lần.
- Attribute values được split qua template engine.
- Charset declaration không khớp bytes.
- Một hệ thống trung gian decode/re-encode làm mất biểu diễn ban đầu.

### 25.1. Đừng áp XML text policy cho mọi dữ liệu

**Identifier:** có thể cho phép ASCII hẹp, không trim ngầm, giữ leading zeros.

**Tên người:** thường cần Unicode và dấu câu; có thể cần normalization theo business contract, nhưng không loại mọi `<` chỉ vì đây là ký tự markup.

**Free text:** có thể cần newline và tab; element text thường phù hợp hơn attribute.

**Binary:** nên được mã hóa bằng base64 hoặc dùng attachment format phù hợp thay vì nhét raw bytes vào XML string.

**Cryptographic signed text:** thay đổi whitespace/canonicalization có thể phá chữ ký hoặc identity, cần protocol-specific handling.

### 25.2. XML 1.0 vs 1.1 trong trao đổi liên hệ thống

Nếu đối tác chỉ hỗ trợ XML 1.0:
- Không phát tài liệu XML 1.1.
- Không kỳ vọng numeric references cho ký tự XML 1.0 bị cấm được đối tác chấp nhận.
- Dùng explicit version trong contract.
- Test parser compatibility với UTF-8 và Unicode ngoài BMP.

Đừng dùng “serializer của tôi không báo lỗi” để kết luận protocol tương thích; cần kiểm tra **parser của bên nhận** trong integration environment.

## 26. Encoding đúng một lần tại điểm xuất

Một pipeline an toàn:

```mermaid
flowchart TD
    A["HTTP/DB/queue value chưa tin cậy"] --> B["Validate domain + XML Char legality"]
    B --> C["Typed model dữ liệu logic"]
    C --> D["XML builder / serializer"]
    D --> E["Element text / attribute writer"]
    E --> F["UTF-8 XML bytes"]
    F --> G["Parser hoặc HTTP integration"]
    G --> H["Schema + permission + consumer-specific policy"]
    I["Không pre-escape vào model"] --- C
    J["Không string-concat XML source"] --- D
```

Điểm cần phân biệt:

- Input validation: value có hợp đồng với field không?
- XML encoding: value được thể hiện trong XML source như data ra sao?
- Parsing: XML source có well-formed, bị XXE/resource abuse không?
- Business semantics: thông tin đó có được phép dùng không?
- Downstream injection: nếu value đi vào XPath/SQL/HTML/URL, có phòng vệ đúng sink chưa?

### 26.1. Khi nào một chuỗi encoded được coi là raw markup?

Hầu hết trường hợp **không nên**. Nếu người dùng thực sự cần gửi một XML fragment:
1. Xác định protocol cho phép subset markup nào.
2. Parse fragment bằng secure parser trong boundary kiểm soát.
3. Validate schema/allowlist nodes/attributes.
4. Loại bỏ features không được phép (DTD/PI/comments/URLs tùy policy).
5. Tạo một XML subtree từ nodes đã duyệt.
6. Gắn subtree vào document qua DOM/streaming API.
7. Kiểm tra authorization và limits.

Đó là một bài toán **structured XML input** chứ không phải “cho writer biết đừng escape”.

## 27. Unit tests Python: round-trip element text và attribute

Một cách kiểm tra thiết thực là **xuất XML, parse nó trở lại và so sánh logical values**. Đây là phép thử giá trị dữ liệu không làm thay cấu trúc XML.

Sử dụng hàm `build_customer` ở mục 7:

```python
import pytest
from xml.etree import ElementTree as ET

@pytest.mark.parametrize("value", [
    "Normal",
    "Tom & Jerry",
    "5 < 10",
    "A > B",
    "Alice 'VIP'",
    'Lan "VIP"',
    'ends with ]]>',
    "&amp;",
    "&lt;not-an-element&gt;",
    "dòng 1\ndòng 2",
    "tab\tinside",
    "CR\rinside",
    "Tiếng Việt có dấu",
    "emoji 😀",
])
def test_xml_round_trip_text_and_attribute(value):
    xml_bytes = build_customer(value, value)
    parsed = ET.fromstring(xml_bytes)

    assert parsed.tag == "customer"
    assert parsed.attrib["id"] == value
    assert parsed.findtext("name") == value
    assert len(list(parsed)) == 1
```

**Quan trọng:**
- Đầu vào `"&amp;"` là **literal text** do user nhập, nên sau round-trip vẫn là `"&amp;"`, không phải `"&"`.
- `"ends with ]]>"` không được tạo raw `]]>` trong character data làm parser lỗi.
- Quotes trong attribute không được làm xuất hiện attribute thứ hai.
- Newline/tab/CR round-trip qua attribute phụ thuộc serializer dùng character references đúng; test trên implementation thực tế.
- Unicode ngoài BMP phải đi qua UTF-8 mà không thành surrogate text bị lỗi.

Những tests này kiểm tra **serializer behavior**, không xác minh quyền user hoặc schema business.

### 27.1. Kiểm tra source và parsed structure

Có thể kiểm tra thêm:

```python
def test_xml_writer_does_not_create_extra_elements():
    payload = '<admin enabled="true"/> & text'

    xml_bytes = build_customer("C-42", payload)
    parsed = ET.fromstring(xml_bytes)

    assert parsed.tag == "customer"
    assert [child.tag for child in parsed] == ["name"]
    assert parsed.findtext("name") == payload
    assert parsed.find("admin") is None
```

Đây là payload minh họa vô hại để test **markup giữ nguyên là data**. Không cần payload đọc file, network hoặc thực thi lệnh.

## 28. Unit tests: invalid XML characters và kích thước

Một XML 1.0 writer có thể reject input chứa ký tự không được phép từ trước.

```python
import pytest

@pytest.mark.parametrize("value", [
    "\x00",
    "\x01",
    "\x08",
    "\x0b",
    "\x0c",
    "\x0e",
    "\ud800",
    "\udfff",
    "\ufffe",
    "\uffff",
])
def test_invalid_xml10_chars_are_rejected(value):
    with pytest.raises(ValueError):
        require_xml10_text(value)

def test_xml10_legal_controls():
    assert require_xml10_text("a\tb\nc\rd") == "a\tb\nc\rd"

def test_xml_field_size_limit():
    with pytest.raises(ValueError):
        require_xml10_text("x" * 20_001)

def test_xml_field_wrong_type():
    with pytest.raises(TypeError):
        require_xml10_text(42)
```

**Vì sao reject `\x00` thay vì encode thành `&#0;`?** Vì XML 1.0 không cho phép ký tự ấy trong document, kể cả dùng numeric reference. Encoding không thay đổi tính hợp pháp của code point theo XML `Char` rules.

### 28.1. Test XML 1.1 nếu thực sự dùng

Nếu hệ thống hỗ trợ XML 1.1, phải có test riêng về restricted characters và cách dùng character references theo XML 1.1, thay vì giả định test XML 1.0 áp nguyên.

### 28.2. Một test thất bại vì parser không hỗ trợ là tín hiệu quan trọng

Nếu serializer tạo output nhưng parser bên nhận từ chối, hệ thống vẫn không đạt integration contract. Đừng sửa test bằng cách bỏ qua parser round-trip rồi cho rằng output “hợp lệ” chỉ vì XML file nhìn đẹp.

## 29. Test XML attribute whitespace và entity literal

```python
from xml.etree import ElementTree as ET

def test_attribute_quotes_are_data():
    value = 'Alice "VIP" and Bob & Co'
    result = ET.fromstring(build_customer(value, value))

    assert result.get("id") == value
    assert result.findtext("name") == value

def test_entity_spelling_is_not_interpreted_as_markup():
    value = "&lt;discount&gt;"
    result = ET.fromstring(build_customer("ID42", value))

    assert result.findtext("name") == "&lt;discount&gt;"
    assert result.find("discount") is None

def test_multiline_attribute_is_preserved_by_writer():
    value = "line1\nline2\tCR\rdone"
    result = ET.fromstring(build_customer(value, "normal"))

    assert result.get("id") == value
```

**Lưu ý:** một writer hỗ trợ attribute preservation có thể encode line breaks/tabs qua numeric references. Nếu writer không giữ được các ký tự này, phải thay API/cách lưu hoặc chuyển dữ liệu sang **element text** theo protocol, không sửa bằng việc nối một attribute string thủ công.

## 30. Test cross-language và XML parser settings

Một service Python xuất XML để hệ thống Java/.NET đọc. Unit tests ở phía Python chỉ là bước đầu.

### 30.1. Integration test đầu cuối

1. Client gửi data có `&`, `<`, quote, Unicode và line breaks.
2. Server validate dữ liệu theo domain.
3. XML writer tạo UTF-8 XML 1.0 bytes.
4. Bên nhận parse bằng **secure XML parser settings**.
5. Data values giữ nguyên nghĩa.
6. Schema validation pass với đúng element/attribute names.
7. Không xuất hiện element/attribute ngoài schema vì user input.
8. Không tự fetch external resources khi parse.
9. Authorization và business action chỉ dùng đúng dữ liệu được phép.
10. Memory/time/size budgets được áp dụng.

### 30.2. Test parser behavior theo version

Không dựa vào một assertion “có `&amp;` trong source” rồi cho rằng mọi thứ đúng. Writer có thể chọn numeric character reference hoặc escaping tương đương. **Parse rồi so sánh logical values** thường mạnh hơn so sánh XML byte-for-byte.

Ngoại lệ: nếu protocol **ký số, canonicalize hoặc yêu cầu byte stability**, cần test về exact bytes/canonicalization theo profile đã chỉ định.

### 30.3. Test các kích thước bất thường

- Text vài kilobytes và tới max size.
- Attribute values dài theo giới hạn.
- Nhiều elements/lists.
- XML nesting sâu.
- Input Unicode nhiều code points.
- Tệp source hoặc compressed message lớn.
- Dữ liệu lặp lại nhiều lần.
- Errors/rollback khi writer bị ngắt giữa chừng.

Tránh xây toàn bộ output vào memory nếu business cần streaming và lượng dữ liệu có thể lớn.

## 31. Ma trận kiểm thử XML encoder

| Input/tình huống | XML context | Kỳ vọng |
| --- | --- | --- |
| `Tom & Jerry` | Text | XML well-formed, round-trip nguyên nghĩa |
| `5 < 10` | Text | `<` không trở thành markup |
| `A > B` | Text | Hợp lệ, giữ nguyên logic |
| `]]>` | Text | Không xuất raw delimiter bất hợp lệ |
| `Alice "VIP"` | Attribute double-quoted | Quote không đóng attribute |
| `Bob 'VIP'` | Attribute single-quoted | Quote được xử lý theo writer |
| `&lt;tag&gt;` (literal text) | Text | Parse lại vẫn là literal spelling |
| `&amp;` (literal text) | Text | Không bị hiểu thành entity dữ liệu |
| CR/LF/tab | Attribute | Giữ đúng data hoặc từ chối theo contract |
| `U+0000` | XML 1.0 | Từ chối |
| Isolated surrogate | XML 1.0 | Từ chối |
| `U+FFFE`/`U+FFFF` | XML 1.0 | Từ chối |
| Emoji ngoài BMP | UTF-8 XML | Parse round-trip nếu hợp lệ |
| Trên max length | Field limit | Từ chối trước serialize |
| Invalid attribute name | XML structure | Tên do server chọn, không cho raw user name |
| Dynamic element name | XML structure | Allowlist business-to-tag |
| User-controlled namespace | QName/namespace | Giới hạn theo protocol |
| Data chứa `--` | Comment | Không đặt raw vào comment |
| Data chứa `?>` | Processing instruction | Không đặt raw vào PI |
| Data chứa `]]>` | CDATA | Writer split hoặc dùng text nodes |
| User XML fragment | Structural markup | Không append raw; parse/validate nếu cần |
| URL attribute không hợp policy | SVG/XML URL sink | URL policy độc lập |
| XPath filter có quotes | XPath sink | Variable binding, không string concat |
| XQuery expression dynamic | XQuery sink | Fixed query + variables |
| XSLT stylesheet do user cung cấp | Transformation | Không tự chạy stylesheet ngoài policy |
| DTD/external entity từ input | XML parse | Secure parser chặn/giới hạn |
| XSD `schemaLocation` ngoài | Schema validation | Không tự tải resource ngoài |
| XML signed node duplication | Signature | Verify referenced node và dùng đúng node |
| XML response charset mismatch | HTTP/bytes | Đồng nhất declaration và bytes |
| Headers chứa newline | HTTP header | HTTP serializer/policy riêng |
| Feed content render sang HTML | HTML sink | DOM text/HTML encoding riêng |
| Dùng raw XML literal chứa untrusted text | Code review | Thay bằng XML writer |
| Writer được gọi sau pre-escape | Double encoding | Dùng raw data model |
| Large XML document | Availability | Streaming/size/depth quota |
| Two-tenant XML data | Authorization | Không lộ data tenant khác |
| Thay XML library version | Regression | Chạy lại unit + integration tests |

**Một kiểm thử tốt phải có positive và negative**: dữ liệu có ký tự `<` hoặc `&` được chấp nhận như text hợp lệ, còn những code points bất hợp lệ và cấu trúc không được phép phải bị từ chối.

## 32. Anti-pattern và thay thế

| Anti-pattern | Vì sao sai? | Cách làm phù hợp |
| --- | --- | --- |
| `"<name>" + user + "</name>"` | User thay đổi XML markup | Text node/writer |
| `"<item id=\"" + user + "\">"` | Quote phá attribute | Attribute writer |
| XML escape một lần rồi dùng cho mọi nơi | Contexts khác nhau | Encoder theo sink |
| Dùng HTML escape cho mọi XML values | HTML entities/semantics khác XML | XML writer/serializer |
| Lưu `&amp;` vào DB như data gốc | Dễ double encoding | Lưu logical text |
| Giữ nguyên entity-looking strings | Thay đổi meaning của user text | Writer escape literal ampersand |
| Chặn mọi `<` trong tên người | Làm mất data hợp lệ | XML text encoding |
| Đổi `U+0000` thành `&#0;` | XML 1.0 vẫn cấm | Reject hoặc business transform rõ |
| Đưa input vào CDATA bằng concat | `]]>` đóng section | Text node hoặc CDATA writer đã test |
| Đưa user text vào XML comment | `--` vi phạm grammar | Tránh, hoặc validate chuyên biệt |
| Dùng XML escape cho XPath filter | XPath syntax khác XML | XPath variables |
| Dùng XML escape để chống XXE | XXE là parser configuration | Secure XML parser |
| Dùng XML escape để chống XSLT injection | Stylesheet là chương trình | Trusted XSLT + sandbox |
| XML-encode URL nhưng không kiểm tra scheme | URL behavior vẫn nguy hiểm | URL validation + egress |
| Dynamic tag/namespace từ raw input | XML names không là text | Allowlist schema nodes |
| Tự tin XML parse được là dữ liệu đúng quyền | Well-formedness khác authz | Principal/resource checks |
| XML signature verify rồi lấy node khác | Signature wrapping confusion | Bind verified node to business action |
| Tắt tất cả escaping để giữ HTML | Markup injection | Structured allowlist hoặc text |
| Không giới hạn output size | Memory/CPU/network pressure | Streaming/quotas |
| So khớp từng byte XML source | Serializer có thể chọn encoding tương đương | Round-trip parsed values, trừ signed protocol |
| Log raw XML chứa PII | Lộ dữ liệu | Structured redacted logs |

## 33. Tình huống thực tế: xuất đơn hàng sang hệ thống đối tác

Một nền tảng xuất đơn hàng dưới dạng XML:

```xml
<order id="O-42">
  <customer>
    <name>Lan</name>
  </customer>
  <note>Deliver before noon</note>
</order>
```

Các trường `id`, `name`, `note` có thể đến từ database hoặc API. Một số trường có text chứa dấu câu, ký tự Unicode, quote, ampersand và line break.

### 33.1. Thiết kế ban đầu không an toàn

```python
# KHÔNG NÊN: raw values được nối vào XML source.
def export_order(order):
    return (
        '<order id="' + order["id"] + '">'
        '<name>' + order["name"] + '</name>'
        '<note>' + order["note"] + '</note>'
        '</order>'
    )
```

Các vấn đề:
1. Quote trong ID có thể phá attribute.
2. Ampersand làm XML malformed.
3. Dấu `<` trong tên hoặc note có thể trở thành markup.
4. `]]>` có thể tạo invalid character data.
5. NUL/invalid XML code points vẫn còn.
6. Không có XML schema/domain checks.
7. Không có authorization đối với order/tenant.
8. Mã truyền qua SOAP/RSS/HTTP có thể bị diễn giải sai charset.
9. Một phần dữ liệu có thể đã được XML-escaped từ trước rồi bị double-encoded.
10. Không giới hạn output bytes và batch size.

### 33.2. Thiết kế đề xuất

```python
from xml.etree import ElementTree as ET

def export_order_xml(order: dict) -> bytes:
    order_id = require_xml10_text(order["id"])
    customer_name = require_xml10_text(order["name"])
    note = require_xml10_text(order["note"])

    # Domain validation khác chạy ở business layer:
    # - order_id hợp lệ/đã được cấp quyền export
    # - đúng tenant và đối tác nhận
    # - giới hạn số orders và data fields

    root = ET.Element("order")
    root.set("id", order_id)

    customer = ET.SubElement(root, "customer")
    ET.SubElement(customer, "name").text = customer_name
    ET.SubElement(root, "note").text = note

    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )
```

**Dữ liệu chỉ được đặt vào values**; mọi element/attribute names do code xác định.

### 33.3. Security layers của export pipeline

```mermaid
flowchart TD
    A["Request export orderId"] --> B["Authn + quyền export của tenant"]
    B --> C["Load order bằng query tham số hóa"]
    C --> D["Select allowed fields + schema validation"]
    D --> E["Validate Unicode/XML 1.0 characters"]
    E --> F["XML serializer (text/attribute)"]
    F --> G["UTF-8 bytes + Content-Type"]
    G --> H["Partner integration / secure parser"]
    I["Batch/result/time limits"] --> C
    J["No raw XML concatenation"] --- F
    K["Logs redacted + correlation ID"] --- H
```

### 33.4. Những điểm vẫn phải bảo vệ dù XML encode đúng

- Request export không được lấy đơn hàng tenant khác.
- Bảng order được đọc qua query parameters.
- Các file/tài liệu đính kèm có ACL riêng.
- Partner endpoint không được user chọn arbitrary URL nếu service sẽ fetch.
- Nếu có XML signatures, ký đúng node và verify đúng reference.
- Nếu đối tác parse với DTD/external references, họ vẫn cần secure parser.
- Batch lớn phải stream/giới hạn bytes.
- Nếu XML chứa dữ liệu sau này hiển thị HTML, frontend phải encode đúng HTML context.

### 33.5. Bộ kiểm thử tối thiểu

1. Positive test với tên thường.
2. Tên có `&`, `<`, `>` và quote được giữ nguyên sau parse.
3. Note chứa `]]>` không làm tạo markup.
4. Invalid XML chars bị từ chối trước serialize.
5. Thuộc tính ID có newline được giữ đúng hoặc từ chối theo policy.
6. Output chỉ có các elements/attributes trong schema.
7. Order của tenant khác không được export.
8. Mã UTF-8 và declaration nhất quán.
9. Đối tác parse và schema-validate thành công trong staging.
10. File lớn/batch lớn bị giới hạn.
11. Không log raw PII và external URLs do user kiểm soát.
12. Regression sau khi thay XML writer/parser library.

## 34. Checklist code review: XML encoder

1. **Source:** input đến từ HTTP, DB, queue, file, SOAP, webhook hay XML fragment?
2. **Sink:** dữ liệu được đặt vào element text, attribute, CDATA, comment, PI, tag name hay XPath/XQuery?
3. **Writer:** có dùng DOM/serializer/streaming XML writer thay vì string concatenation?
4. **Element names:** được code cố định hoặc allowlist business names?
5. **Attributes:** dùng attribute writer, không tự nối quote?
6. **Escaping:** ampersand, less-than và `]]>` được xử lý đúng?
7. **XML character policy:** có reject invalid XML 1.0 code points?
8. **XML version:** XML 1.0 hay 1.1, bên nhận có hỗ trợ không?
9. **Charset:** UTF-8 bytes/declaration/HTTP charset nhất quán?
10. **Whitespace:** CR/LF/tab trong attribute có round-trip đúng yêu cầu?
11. **Data model:** có lưu logical value, không lưu pre-escaped fragments?
12. **Double encoding:** có tránh pre-escape trước khi gọi writer?
13. **Entities:** entity-looking text từ user có được coi là literal data?
14. **CDATA:** có tránh raw interpolation và test `]]>`?
15. **Comments/PI:** có tránh user-controlled delimiter data?
16. **Namespaces:** URIs/prefixes có theo protocol allowlist?
17. **XML fragments:** nếu cho phép, có secure parse và schema/sanitization riêng?
18. **XPath/XQuery:** có variable binding và fixed queries?
19. **XSLT:** stylesheet/extension functions/external resources được giới hạn?
20. **XXE:** parser đầu vào có DTD/entity/external access policy?
21. **XSD:** schemaLocation/imports có bị fetch ngoài chính sách?
22. **XML Signature:** có dùng đúng signed node/ID unique/reference?
23. **SVG/RSS:** có policy cho URL/HTML/active content ngoài XML encoding?
24. **Authorization:** principal/action/resource/tenant được kiểm tra?
25. **Downstream:** SQL/URL/path/HTML/shell có đúng encoder/builder riêng?
26. **Limits:** XML bytes/depth/element count/attribute length/time?
27. **Tests:** có parse round-trip cho text + attribute + Unicode?
28. **Negative tests:** invalid characters, malformed sources, CDATA/comment/PI?
29. **Cross-language:** parser đối tác có tương thích với serializer?
30. **Operations:** logging redaction, tracing, rate quotas và incident handling?

**Một XML output chỉ đúng về cú pháp chưa chắc đúng về bảo mật.** Reviewer cần biết ai kiểm soát node names, writer nào escape data, XML parser phía nhận xử lý features gì, và dữ liệu được dùng vào hành động nào.

## 35. Câu hỏi tự đánh giá

1. XML encoder khác UTF-8 character encoding như thế nào?
2. Vì sao `&` phải escape trong XML text?
3. Dấu `<` trong tên sản phẩm phải được xử lý thế nào?
4. Vì sao `>` có thể xuất hiện trực tiếp trong text nhưng `]]>` bị cấm nguyên văn?
5. XML có năm predefined entities nào?
6. Khi dùng attribute bao bằng `"`, ký tự nào cần escape riêng?
7. Attribute whitespace normalization có thể gây khác biệt gì?
8. Vì sao XML attribute chứa newline cần test round-trip?
9. `&#x0;` có làm U+0000 hợp lệ trong XML 1.0 không?
10. Những Unicode code point classes nào XML 1.0 không cho phép?
11. `ElementTree` giúp gì so với string concatenation?
12. `xml.sax.saxutils.escape` khác `quoteattr` ra sao?
13. `writeCharacters` trong StAX khác `writeRaw` thế nào?
14. `XmlWriter.WriteString` trong .NET dùng ở context nào?
15. `XMLSerializer` làm gì trong Browser DOM?
16. Struct tags của Go `encoding/xml` nên đến từ đâu?
17. Vì sao không cho user tự chọn element/attribute names?
18. CDATA có phải loại dữ liệu không bao giờ cần validation không?
19. Tại sao `]]>` quan trọng với CDATA?
20. Comment và processing instruction có delimiter riêng nào?
21. Khi user nhập literal `&amp;`, round-trip mong đợi là gì?
22. Vì sao pre-escape trước XML writer dễ gây double encoding?
23. XML encoding có sửa XPath injection không? Giải pháp đúng là gì?
24. XSLT có thể thực hiện logic ngoài việc “hiển thị dữ liệu” không?
25. XML writer có tự vô hiệu hóa XXE của parser khác không?
26. XSD validation và authorization giải quyết những câu hỏi khác nhau thế nào?
27. Vì sao C14N khác XML escaping?
28. XML signature wrapping liên quan chọn node nào?
29. Một URL đã XML-escape có an toàn cho backend fetch không?
30. Khi output SVG được hiển thị trong browser, còn cần chính sách nào?
31. Vì sao HTTP Content-Type/charset phải khớp với bytes thật?
32. Một XML document well-formed có thể vẫn làm lộ dữ liệu tenant khác không?
33. Khi kiểm thử, vì sao parse round-trip mạnh hơn so sánh chuỗi XML source?
34. Nếu service Python xuất XML cho Java đọc, test nào cần chạy?
35. Phương pháp nào giúp không phải viết XML escape logic cho từng trường?
36. Điểm nào cần kiểm tra khi thay XML writer/parsing library hoặc XML version?

## 36. Tổng kết

**XML encoder** giữ **dữ liệu chưa tin cậy là dữ liệu** khi tạo XML, thay vì để ký tự như `&`, `<`, dấu quote hoặc `]]>` đổi cấu trúc của tài liệu. Điều quan trọng nhất là **đúng ngữ cảnh**: element text, attribute, CDATA, comment, PI và XML names đều có quy tắc riêng. Thay vì ghép source strings, hãy dùng **XML serializer/DOM/streaming writer** như Python `ElementTree`, Java `XMLStreamWriter`, .NET `XmlWriter`, Browser DOM `XMLSerializer` hoặc Go `encoding/xml`.

XML encoding không sửa mọi vấn đề dữ liệu. Phải kiểm tra **XML 1.0 valid characters**, giới hạn độ dài/depth, giữ logical values trước khi serialize, và test parse round-trip, đặc biệt với ampersand, quote, CR/LF, Unicode và literal entity-looking strings. Nếu một giá trị đi tiếp vào XPath, XQuery, SQL, HTML, URL hoặc shell, **phải dùng variable binding, output encoding hay API phù hợp với parser tiếp theo**. XML parser nhận untrusted documents còn cần bảo vệ XXE, entity expansion, XInclude, schema import và các giới hạn tài nguyên.

Cuối cùng, **well-formed XML không tự chứng minh authorization, nguồn gốc dữ liệu hay chữ ký số**. Với SOAP, SAML, SVG, RSS và XML signatures, hãy bảo vệ cả schema, namespace, node identity, signed references, URL behaviors và principal/action/resource permissions.

**Câu hỏi code review cốt lõi:** “Giá trị người dùng được đưa qua **XML writer trong đúng context**, hay đang bị ghép thành **XML source**; XML parser và business consumer phía sau còn những ranh giới **quyền, syntax và tài nguyên** nào cần bảo vệ?”


