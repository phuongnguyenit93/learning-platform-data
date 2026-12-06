# Giới hạn tài nguyên khi xử lý XML không tin cậy

## 1. Vì sao XML không tin cậy cần giới hạn tài nguyên?

XML là định dạng có cấu trúc, nhưng việc phân tích một tài liệu XML có thể tiêu tốn bộ nhớ, CPU, thời gian và tài nguyên I/O. Một tài liệu không lớn về số byte vẫn có thể chứa cấu trúc lồng rất sâu, nhiều phần tử, thuộc tính dài hoặc entity được tham chiếu lặp lại.

Các rủi ro cần kiểm soát gồm:

- **Entity expansion:** parser mở rộng entity làm kích thước nội dung tăng mạnh.
- **External entity và DTD:** parser có thể đọc file cục bộ hoặc truy cập mạng nếu cho phép tài nguyên ngoài.
- **Deep nesting:** cấu trúc lồng sâu gây tốn stack, bộ nhớ hoặc thời gian xử lý.
- **Oversized text/attributes:** một node chứa văn bản hoặc thuộc tính rất lớn.
- **Document amplification:** DOM tạo nhiều object cho một lượng byte đầu vào nhỏ.
- **Compressed input expansion:** dữ liệu nén nhỏ nhưng giải nén thành nội dung rất lớn.
- **XPath workload:** biểu thức hoặc tài liệu được chọn có thể làm truy vấn tốn CPU và tạo kết quả lớn.

Bài thuộc chương **XPath** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào giới hạn tài nguyên khi parse XML và đánh giá XPath trong Java hiện đại: giới hạn byte trước khi parse, cấu hình JAXP an toàn, chặn tài nguyên ngoài, giới hạn cấu trúc và văn bản, chọn DOM/SAX/StAX, kiểm soát XPath, timeout và kiểm thử dữ liệu bất thường. Các API được giới thiệu từ Java 5 vẫn được dùng; các tính năng bổ sung ở Java 6, 7, 8 và các JDK hiện đại được ghi rõ phiên bản.

## 2. Xác định những tài nguyên cần giới hạn

Không có một giới hạn duy nhất bảo vệ được mọi tầng. Một ứng dụng xử lý XML không tin cậy nên xác định ngân sách cho từng loại tài nguyên:

| Tài nguyên | Rủi ro | Biện pháp kiểm soát |
|---|---|---|
| Số byte đầu vào | Tài liệu quá lớn | Giới hạn ở HTTP/upload và bounded stream |
| Số byte sau giải nén | Compression bomb | Giới hạn cả compressed và decompressed bytes |
| Độ sâu element | Cấu trúc lồng sâu | JAXP parser limit hoặc bộ đếm trong SAX/StAX |
| Số element/node | DOM phình lớn | Giới hạn khi streaming và giới hạn byte cho DOM |
| Số thuộc tính | Nhiều attribute trên một element | Parser limit và kiểm tra trong event handler |
| Độ dài text/attribute | Một giá trị đơn quá lớn | Giới hạn ký tự và byte |
| Entity expansion | Khuếch đại nội dung | Tắt DTD/external entities và đặt entity limits |
| Truy cập file/mạng | Đọc tài nguyên ngoài | Chặn external access, resolver allowlist |
| CPU và thời gian | Parse/query kéo dài | Giới hạn cấu trúc, deadline và cô lập tác vụ |
| Bộ nhớ kết quả | DOM/NodeList lớn | Streaming, giới hạn đầu vào và kết quả |

Các con số cụ thể phải dựa trên kích thước XML hợp lệ, heap, concurrency và thời gian phản hồi của hệ thống. Không lấy một ngưỡng tùy ý làm mặc định cho mọi dịch vụ.

Giới hạn ở tầng ứng dụng cần phối hợp với giới hạn ở reverse proxy, API gateway, message broker hoặc nơi nhận file. Nếu chỉ giới hạn sau khi toàn bộ request đã được nạp vào byte array, bộ nhớ đã có thể bị tiêu tốn trước khi parser bắt đầu.

## 3. Giới hạn kích thước đầu vào trước khi parse

Đây là lớp bảo vệ đầu tiên. Không nên đọc toàn bộ request thành String hoặc byte array không giới hạn rồi mới kiểm tra độ dài.

Luồng xử lý nên là:

~~~text
HTTP request / file / message
          |
          v
Kiểm tra Content-Length nếu có
          |
          v
Bounded InputStream
          |
          v
XML parser
          |
          v
DOM / SAX / StAX
          |
          v
XPath và nghiệp vụ
~~~

Content-Length có thể không có hoặc không đáng tin trong mọi giao thức. Vì vậy, vẫn cần giới hạn số byte thực tế được đọc từ stream.

Một bounded stream đơn giản có thể viết bằng Java 5:

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class LimitedInputStream extends FilterInputStream {

    private final long limit;
    private long count;

    public LimitedInputStream(InputStream input, long limit) {
        super(input);

        if (limit < 0L) {
            throw new IllegalArgumentException("limit phải không âm");
        }

        this.limit = limit;
        this.count = 0L;
    }

    public int read() throws IOException {
        if (count >= limit) {
            int extra = in.read();

            if (extra == -1) {
                return -1;
            }

            throw new IOException("XML vượt giới hạn byte");
        }

        int value = in.read();

        if (value != -1) {
            count++;
        }

        return value;
    }

    public int read(byte[] buffer, int offset, int length)
            throws IOException {

        if (buffer == null) {
            throw new NullPointerException("buffer");
        }

        if (offset < 0 || length < 0 || length > buffer.length - offset) {
            throw new IndexOutOfBoundsException();
        }

        if (length == 0) {
            return 0;
        }

        if (count >= limit) {
            int extra = in.read();

            if (extra == -1) {
                return -1;
            }

            throw new IOException("XML vượt giới hạn byte");
        }

        long remaining = limit - count;
        int allowed = (int) Math.min((long) length, remaining);

        int read = in.read(buffer, offset, allowed);

        if (read > 0) {
            count += read;
        }

        return read;
    }

    public long getCount() {
        return count;
    }

    public long skip(long amount) throws IOException {
        if (amount <= 0L) {
            return 0L;
        }

        byte[] buffer = new byte[8192];
        long skipped = 0L;

        while (skipped < amount) {
            int requested = (int) Math.min(
                (long) buffer.length,
                amount - skipped
            );

            int read = read(buffer, 0, requested);

            if (read == -1) {
                break;
            }

            skipped += read;
        }

        return skipped;
    }

    public int available() throws IOException {
        if (count >= limit) {
            return 0;
        }

        return (int) Math.min(
            (long) in.available(),
            limit - count
        );
    }

    public boolean markSupported() {
        return false;
    }

    public synchronized void mark(int readLimit) {
        // Không hỗ trợ mark/reset vì reset có thể làm sai bộ đếm byte.
    }

    public synchronized void reset() throws IOException {
        throw new IOException("mark/reset không được hỗ trợ");
    }
}
~~~

Khi parser đọc đến giới hạn và yêu cầu thêm dữ liệu, stream báo lỗi thay vì cho phép đọc tiếp. Dù vậy, giới hạn ở tầng nhận request vẫn cần thiết vì parser có thể dừng sau document element mà không đọc hết phần dữ liệu phía sau. Tầng giao thức nên từ chối body vượt ngưỡng độc lập với parser.

Trong triển khai thực tế, lớp giới hạn cần tuân thủ hợp đồng InputStream, xử lý trường hợp length bằng 0, offset và length hợp lệ, cũng như đóng stream đúng ownership. Nếu dùng thư viện bounded stream đã được kiểm chứng, hãy cấu hình ngưỡng rõ ràng và kiểm thử trường hợp dữ liệu dài đúng bằng giới hạn.

## 4. Giới hạn cả dữ liệu sau giải nén

Một file XML có thể được gửi trong gzip hoặc một định dạng nén khác. Giới hạn kích thước file nén không đủ vì nội dung sau giải nén có thể lớn hơn nhiều.

Cần áp dụng hai giới hạn:

1. Giới hạn số byte compressed đọc từ mạng hoặc file.
2. Giới hạn số byte decompressed đưa vào XML parser.

Ví dụ về thứ tự stream:

~~~java
InputStream compressed = openUploadStream();

InputStream limitedCompressed =
    new LimitedInputStream(compressed, MAX_COMPRESSED_BYTES);

InputStream decompressed =
    new GZIPInputStream(limitedCompressed);

InputStream limitedXml =
    new LimitedInputStream(decompressed, MAX_XML_BYTES);

Document document = builder.parse(limitedXml);
~~~

MAX_COMPRESSED_BYTES và MAX_XML_BYTES là các hằng số do ứng dụng xác định theo chính sách. Không dùng cùng một ngưỡng nếu hai tầng có đặc tính khác nhau.

Cần đóng toàn bộ stream trong finally hoặc try-with-resources trên Java 7+. Nếu dữ liệu được giải nén bởi middleware, hãy đặt giới hạn tại middleware đó và xác minh parser chỉ nhận stream đã được giới hạn.

Không tin vào metadata kích thước do client khai báo. Đếm byte thực tế sau giải nén là cách kiểm soát quan trọng.

## 5. Tắt DTD và external entity khi không cần

XML có thể khai báo DTD và entity. Khi parser cho phép external entity, một tài liệu có thể yêu cầu đọc tài nguyên bên ngoài, ví dụ file cục bộ hoặc URL mạng. Đây là nhóm rủi ro thường được gọi là XXE (XML External Entity).

Nếu nghiệp vụ không cần DTD, lựa chọn an toàn là từ chối hoặc vô hiệu hóa xử lý DTD và external entity.

Các feature SAX thường dùng:

| Feature URI | Thiết lập | Mục đích |
|---|---|---|
| http://xml.org/sax/features/external-general-entities | false | Không mở rộng external general entity |
| http://xml.org/sax/features/external-parameter-entities | false | Không xử lý external parameter entity |
| http://apache.org/xml/features/nonvalidating/load-external-dtd | false | Không tải external DTD trong parser Xerces |
| XMLConstants.FEATURE_SECURE_PROCESSING | true | Bật chế độ xử lý an toàn của JAXP |

Feature load-external-dtd thuộc họ feature của Xerces và có thể phụ thuộc provider. Hai feature external entity là các URI SAX phổ biến. Hãy kiểm tra khả năng hỗ trợ của parser đang dùng và fail closed nếu một thiết lập bảo mật bắt buộc không được chấp nhận.

setExpandEntityReferences(false) của DOM factory không thay thế việc tắt external entity hoặc DTD. Nó điều khiển cách entity reference được thể hiện trong DOM, không phải một hàng rào đầy đủ chống XXE.

Tắt external entities không nhất thiết đồng nghĩa từ chối mọi khai báo DOCTYPE hoặc mọi internal entity. Nếu định dạng nghiệp vụ không cho phép DTD, có thể bật feature từ chối DOCTYPE của provider đang dùng, chẳng hạn feature Xerces có URI http://apache.org/xml/features/disallow-doctype-decl. Đây không phải feature portable của mọi provider; phải kiểm tra hỗ trợ và fail closed nếu chính sách yêu cầu từ chối DOCTYPE nhưng parser không thực hiện được.

## 6. Cấu hình DocumentBuilderFactory an toàn

Các API JAXP cơ bản có từ Java 5:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

public final class SecureXmlFactory {

    public static DocumentBuilderFactory create()
            throws ParserConfigurationException {

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setExpandEntityReferences(false);
        factory.setXIncludeAware(false);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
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

        return factory;
    }
}
~~~

Nếu provider không hỗ trợ một feature bắt buộc, lời gọi có thể ném ParserConfigurationException hoặc UnsupportedOperationException. Không nên bắt exception rồi bỏ qua và tiếp tục parse như thể parser đã được bảo vệ.

Ví dụ trên là cấu hình nền tảng. Trong hệ thống production, cần bổ sung giới hạn byte, chính sách external access của JAXP trên runtime hỗ trợ, parser limits và resolver từ chối tài nguyên ngoài.

Không tái sử dụng factory hoặc builder đã cấu hình không rõ nguồn gốc từ một thư viện khác. Hãy tạo parser từ cấu hình do ứng dụng kiểm soát.

## 7. Dùng EntityResolver để từ chối tài nguyên ngoài

Ngay cả khi đã tắt external entities, có thể đặt thêm EntityResolver để từ chối việc phân giải tài nguyên ngoài:

~~~java
import java.io.IOException;
import org.xml.sax.EntityResolver;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

builder.setEntityResolver(new EntityResolver() {
    public InputSource resolveEntity(
            String publicId,
            String systemId) throws SAXException, IOException {

        throw new SAXException(
            "External XML entity is not allowed"
        );
    }
});
~~~

Resolver này từ chối mọi yêu cầu external entity. Nếu hệ thống cần một số DTD/schema nội bộ, không nên cho phép URL tùy ý; hãy ánh xạ identifier đã được allowlist sang tài nguyên local được đóng gói hoặc quản lý.

Không trả null từ resolver với ý định từ chối. Theo hợp đồng SAX, trả null thường cho phép parser xử lý entity theo cơ chế mặc định. Nếu muốn chặn, hãy ném exception hoặc trả nội dung rỗng đã được kiểm soát theo chính sách cụ thể.

Resolver là lớp bảo vệ bổ sung, không thay thế feature tắt external entity và giới hạn tài nguyên.

## 8. Chặn external DTD và schema trên Java 7+

Java 7 bổ sung các thuộc tính JAXP để kiểm soát giao thức được phép truy cập tài nguyên ngoài:

- XMLConstants.ACCESS_EXTERNAL_DTD
- XMLConstants.ACCESS_EXTERNAL_SCHEMA
- XMLConstants.ACCESS_EXTERNAL_STYLESHEET cho các API xử lý stylesheet tương ứng.

Với DocumentBuilderFactory, có thể cấm truy cập external DTD và schema:

~~~java
factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_DTD,
    ""
);

factory.setAttribute(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA,
    ""
);
~~~

Chuỗi rỗng có nghĩa không cho phép giao thức external nào. Nếu ứng dụng cần truy cập tài nguyên cụ thể, hãy dùng resolver và allowlist có kiểm soát thay vì mở rộng thành mọi giao thức.

Các thuộc tính này không có trong Java 5. Khi target Java 5 hoặc runtime cũ hơn, cần dùng feature SAX, EntityResolver và cấu hình parser phù hợp với provider. Trên Java 7+, nếu thuộc tính bắt buộc không được hỗ trợ, hãy xem đó là lỗi cấu hình và không tiếp tục xử lý XML không tin cậy.

Không nhầm ACCESS_EXTERNAL_SCHEMA với việc tắt hoàn toàn validation. Ứng dụng vẫn có thể validate bằng schema đã được cung cấp cục bộ và được tin cậy.

## 9. Giới hạn entity expansion và cấu trúc parser trên JDK hiện đại

Các JDK hiện đại có các thuộc tính JAXP để giới hạn một số hoạt động tốn tài nguyên. Tên property thường gặp:

| Property | Mục đích |
|---|---|
| jdk.xml.entityExpansionLimit | Giới hạn số lần mở rộng entity |
| jdk.xml.totalEntitySizeLimit | Giới hạn tổng kích thước entity |
| jdk.xml.maxGeneralEntitySizeLimit | Giới hạn kích thước một general entity |
| jdk.xml.maxParameterEntitySizeLimit | Giới hạn kích thước parameter entity |
| jdk.xml.maxElementDepth | Giới hạn độ sâu element |
| jdk.xml.elementAttributeLimit | Giới hạn số thuộc tính trên element |
| jdk.xml.maxXMLNameLimit | Giới hạn độ dài tên XML |
| jdk.xml.entityReplacementLimit | Giới hạn số node được tạo do thay thế entity |

Các property này thuộc cơ chế bảo vệ JAXP của các JDK hiện đại; không giả định mọi phiên bản Java 5 hoặc mọi provider bên thứ ba đều hỗ trợ cùng tên và cùng mặc định. Hãy đối chiếu tài liệu của JDK/provider được triển khai.

Có thể cấu hình ở thời điểm khởi động JVM bằng system properties hoặc tệp cấu hình JAXP mà runtime hỗ trợ. Ví dụ minh họa:

~~~text
-Djdk.xml.entityExpansionLimit=1000
-Djdk.xml.totalEntitySizeLimit=1000000
-Djdk.xml.maxElementDepth=64
-Djdk.xml.elementAttributeLimit=100
~~~

Các giá trị trong ví dụ chỉ minh họa cách cấu hình. Hãy chọn ngưỡng phù hợp với dữ liệu hợp lệ và kiểm thử trước khi triển khai. Không đặt ngưỡng quá thấp đến mức từ chối tài liệu hợp lệ hoặc quá cao đến mức không còn tác dụng bảo vệ.

Cấu hình toàn JVM có thể ảnh hưởng nhiều thư viện trong cùng process. Nếu ứng dụng có nhiều workload XML khác nhau, cần thống nhất ngân sách hoặc cô lập workload có yêu cầu khác biệt.

## 10. Giới hạn độ sâu, số element và kích thước text

Entity limits không thay thế giới hạn cấu trúc. XML có thể không dùng DTD nhưng vẫn chứa hàng triệu element hoặc một element lồng rất sâu.

Những giới hạn ứng dụng nên cân nhắc:

- Maximum element depth.
- Maximum số element.
- Maximum số attribute trên một element và tổng attribute.
- Maximum text characters cho một node và toàn tài liệu.
- Maximum số namespace declaration.
- Maximum số node kết quả mà nghiệp vụ chấp nhận.

DOM thường tạo object cho từng element, attribute, text node và quan hệ cha/con. Vì vậy, số object thực tế có thể lớn hơn nhiều so với kích thước byte đầu vào.

Nếu chỉ cần đọc và xử lý từng record, hãy dùng parser streaming và dừng ngay khi vượt giới hạn. Nếu dùng DOM, giới hạn byte đầu vào phải được chọn đủ thấp so với heap và số request chạy đồng thời.

Không đợi parse xong DOM rồi mới đếm số node để quyết định tài liệu có quá lớn hay không. Lúc đó chi phí bộ nhớ đã phát sinh.

## 11. DOM, SAX và StAX: chọn mô hình phù hợp

| Mô hình | Cách xử lý | Đặc điểm tài nguyên |
|---|---|---|
| DOM | Nạp toàn bộ tài liệu thành cây object | Dễ truy vấn và dùng XPath, nhưng tiêu thụ bộ nhớ lớn |
| SAX | Parser phát event tuần tự | Không cần giữ toàn bộ cây; ứng dụng tự quản lý trạng thái |
| StAX | Ứng dụng đọc event theo kiểu pull | Streaming, ứng dụng chủ động điều khiển tiến trình đọc |

DOM phù hợp khi tài liệu nhỏ, cần truy vấn nhiều lần hoặc thao tác trên cây. SAX/StAX phù hợp khi dữ liệu lớn, cần xử lý tuần tự và muốn kiểm soát số record hoặc độ sâu ngay trong lúc parse.

SAX có trong Java SE và vẫn là API chuẩn. StAX được đưa vào Java SE từ Java 6, không phải Java 5. Nếu yêu cầu runtime Java 5, có thể dùng SAX để streaming; nếu runtime hiện đại, StAX là một lựa chọn pull-based phổ biến.

Không chọn DOM chỉ vì muốn dùng XPath. Có thể giới hạn XML ở mức nhỏ, hoặc dùng SAX/StAX để kiểm tra/tiền xử lý dữ liệu trước khi xây DOM cho phần tài liệu đã được chấp nhận.

## 12. Giới hạn cấu trúc trong SAX handler

SAX cho phép đếm độ sâu, số element và lượng text ngay khi parser phát event:

~~~java
import org.xml.sax.Attributes;
import org.xml.sax.SAXException;
import org.xml.sax.helpers.DefaultHandler;

public final class XmlLimitHandler extends DefaultHandler {

    private final int maxDepth;
    private final long maxElements;
    private final long maxTextCharacters;
    private final long maxAttributeCharacters;

    private int depth;
    private long elements;
    private long textCharacters;
    private long attributeCharacters;

    public XmlLimitHandler(
            int maxDepth,
            long maxElements,
            long maxTextCharacters,
            long maxAttributeCharacters) {

        this.maxDepth = maxDepth;
        this.maxElements = maxElements;
        this.maxTextCharacters = maxTextCharacters;
        this.maxAttributeCharacters = maxAttributeCharacters;
    }

    public void startElement(
            String uri,
            String localName,
            String qName,
            Attributes attributes) throws SAXException {

        depth++;
        elements++;

        if (depth > maxDepth) {
            throw new SAXException("XML vượt giới hạn depth");
        }

        if (elements > maxElements) {
            throw new SAXException("XML có quá nhiều element");
        }

        if (attributes.getLength() > 100) {
            throw new SAXException("Element có quá nhiều attribute");
        }

        for (int i = 0; i < attributes.getLength(); i++) {
            attributeCharacters += attributes.getValue(i).length();

            if (attributeCharacters > maxAttributeCharacters) {
                throw new SAXException(
                    "XML vượt giới hạn ký tự attribute"
                );
            }
        }
    }

    public void endElement(
            String uri,
            String localName,
            String qName) {

        depth--;
    }

    public void characters(char[] ch, int start, int length)
            throws SAXException {

        textCharacters += length;

        if (textCharacters > maxTextCharacters) {
            throw new SAXException("XML vượt giới hạn text");
        }
    }

    public void ignorableWhitespace(char[] ch, int start, int length)
            throws SAXException {

        characters(ch, start, length);
    }
}
~~~

Handler này đếm element và text trong quá trình parse. Ngưỡng 100 attribute chỉ là ví dụ; nên đưa thành cấu hình nếu nhiều loại tài liệu có quy mô khác nhau.

characters() có thể được gọi nhiều lần cho cùng một text node. Vì vậy, hãy cộng dồn length, không giả định một callback tương ứng một node hoàn chỉnh.

Ví dụ này chưa đếm comment hoặc processing instruction. Nếu các thành phần đó cũng cần giới hạn, dùng các callback/extension phù hợp như LexicalHandler và tính chúng vào ngân sách. Parser-level byte/entity/depth limits vẫn cần được cấu hình riêng.

## 13. Cấu hình SAX parser an toàn

Có thể tạo SAX parser với secure processing và external entities bị tắt:

~~~java
SAXParserFactory factory = SAXParserFactory.newInstance();

factory.setNamespaceAware(true);
factory.setXIncludeAware(false);

factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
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

XMLReader reader = factory.newSAXParser().getXMLReader();

reader.setEntityResolver(new EntityResolver() {
    public InputSource resolveEntity(
            String publicId,
            String systemId) throws SAXException, IOException {

        throw new SAXException("External entity is disabled");
    }
});

reader.setContentHandler(new XmlLimitHandler(
    64,
    100000,
    2000000L,
    500000L
));

reader.parse(new InputSource(limitedInput));
~~~

Ví dụ dùng các import chuẩn tương ứng như SAXParserFactory, XMLReader, EntityResolver, InputSource và XMLConstants.

Nếu setFeature() hoặc setXIncludeAware() không được provider hỗ trợ, cần xử lý như lỗi cấu hình. Không được bỏ qua rồi tiếp tục parse như thể các giới hạn đã hoạt động.

Các con số depth, element và text ở ví dụ chỉ là ngưỡng minh họa. Hãy chọn theo định dạng dữ liệu thực tế và ngân sách tài nguyên của dịch vụ.

## 14. StAX và giới hạn streaming trong Java 6+

StAX cho phép ứng dụng đọc XML theo event pull. Có thể tắt DTD và external entities trên XMLInputFactory:

~~~java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLResolver;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

XMLInputFactory factory = XMLInputFactory.newInstance();

factory.setProperty(
    XMLInputFactory.SUPPORT_DTD,
    Boolean.FALSE
);

factory.setProperty(
    XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
    Boolean.FALSE
);

factory.setXMLResolver(new XMLResolver() {
    public Object resolveEntity(
            String publicID,
            String systemID,
            String baseURI,
            String namespace) throws XMLStreamException {

        throw new XMLStreamException("External entity is disabled");
    }
});

XMLStreamReader reader = factory.createXMLStreamReader(limitedInput);
~~~

Các hằng số này thuộc StAX, có từ Java 6. Không dùng đoạn code này khi phải biên dịch và chạy trên Java 5.

Khi duyệt event, ứng dụng có thể đếm độ sâu và số element:

~~~java
int depth = 0;
long elementCount = 0L;
long textCharacters = 0L;
long attributeCharacters = 0L;

try {
    while (reader.hasNext()) {
        int event = reader.next();

        if (event == XMLStreamConstants.START_ELEMENT) {
            depth++;
            elementCount++;

            if (depth > MAX_DEPTH || elementCount > MAX_ELEMENTS) {
                throw new XMLStreamException("XML vượt giới hạn cấu trúc");
            }

            if (reader.getAttributeCount() > MAX_ATTRIBUTES_PER_ELEMENT) {
                throw new XMLStreamException("Quá nhiều attribute");
            }

            for (int i = 0; i < reader.getAttributeCount(); i++) {
                attributeCharacters += reader.getAttributeValue(i).length();
            }

            if (attributeCharacters > MAX_ATTRIBUTE_CHARACTERS) {
                throw new XMLStreamException(
                    "XML vượt giới hạn ký tự attribute"
                );
            }

            if (reader.getNamespaceCount() > MAX_NAMESPACES_PER_ELEMENT) {
                throw new XMLStreamException(
                    "Quá nhiều namespace declaration"
                );
            }
        } else if (event == XMLStreamConstants.END_ELEMENT) {
            depth--;
        } else if (event == XMLStreamConstants.CHARACTERS
                || event == XMLStreamConstants.CDATA
                || event == XMLStreamConstants.SPACE) {
            textCharacters += reader.getTextLength();

            if (textCharacters > MAX_TEXT_CHARACTERS) {
                throw new XMLStreamException("XML vượt giới hạn text");
            }
        }
    }
} finally {
    reader.close();
}
~~~

StAX provider có thể khác nhau về khả năng hỗ trợ property. Hãy kiểm tra property bắt buộc và fail closed nếu không thể tắt DTD/external entity. Vẫn cần giới hạn byte đầu vào và kiểm soát thời gian xử lý.

## 15. Giới hạn XPath expression và kết quả truy vấn

XPath có thể tạo thêm chi phí sau khi XML đã được parse. Một biểu thức truy vấn phức tạp trên tài liệu lớn có thể tốn CPU hoặc trả về một NodeList rất lớn.

Các nguyên tắc:

- Chỉ cho phép expression do ứng dụng định nghĩa hoặc allowlist.
- Không nhận nguyên văn XPath expression từ người dùng không tin cậy nếu không có sandbox/giới hạn chuyên biệt.
- Giới hạn kích thước tài liệu trước khi đánh giá XPath.
- Chọn context node hẹp nhất phù hợp với nghiệp vụ.
- Dùng count() hoặc BOOLEAN nếu chỉ cần số lượng hoặc kiểm tra tồn tại, thay vì materialize NodeList khi không cần node.
- Nếu dùng NODESET, kiểm tra số phần tử trước khi chuyển thành collection hoặc xử lý hàng loạt.
- Compile biểu thức cố định để tránh parse expression lặp lại, nhưng không coi compile là giới hạn CPU.

Ví dụ chỉ cần kiểm tra có bản ghi hay không:

~~~java
Boolean hasRecords = (Boolean) xpath.evaluate(
    "boolean(/catalog/book)",
    document,
    XPathConstants.BOOLEAN
);
~~~

Nếu cần số lượng:

~~~java
Double count = (Double) xpath.evaluate(
    "count(/catalog/book)",
    document,
    XPathConstants.NUMBER
);
~~~

count() tránh tạo một NodeList làm kết quả trả về cho caller, nhưng nếu context là DOM thì toàn bộ cây đã được nạp vào bộ nhớ trước đó và engine vẫn phải duyệt các node phù hợp. Nếu cần tất cả node, hãy xác định ngưỡng nghiệp vụ và dừng xử lý khi vượt quá ngưỡng. XPathConstants.NODESET không tự giới hạn số node trả về.

Không dùng XPathConstants như một cơ chế bảo vệ parser. Nó chỉ chọn kiểu kết quả; giới hạn tài nguyên phải được áp dụng ở tầng đọc, parse và đánh giá.

## 16. Không để người dùng điều khiển XPath expression tùy ý

Nếu người dùng có thể gửi expression tùy ý, họ có thể yêu cầu truy vấn rộng hoặc phức tạp ngoài mục tiêu nghiệp vụ. XPath 1.0 không cung cấp cơ chế timeout portable cho một lần evaluate().

Thay vì nhận expression trực tiếp, hãy cung cấp các bộ lọc nghiệp vụ có cấu trúc như mã tài liệu, trạng thái, khoảng ngày hoặc loại record. Ứng dụng ánh xạ các trường đó sang expression đã định nghĩa sẵn và truyền giá trị qua XPathVariableResolver.

Ví dụ:

~~~java
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("recordId".equals(name.getLocalPart())) {
            return requestedRecordId;
        }

        return null;
    }
});

Node record = (Node) xpath.evaluate(
    "/records/record[@id = $recordId]",
    document,
    XPathConstants.NODE
);
~~~

Resolver tách dữ liệu khỏi cú pháp expression. Nó không làm cho một XPath expression do người dùng cung cấp trở nên an toàn; expression vẫn phải do ứng dụng kiểm soát.

Nếu sản phẩm thực sự cần truy vấn tùy ý, phải thiết kế giới hạn riêng cho độ dài expression, chức năng được phép, kích thước dữ liệu, thời gian CPU và cách cô lập. Không dựa vào việc interrupt thread là một timeout chắc chắn cho parser hoặc XPath provider.

## 17. Timeout và hủy tác vụ parse

Các API parse DOM/SAX/StAX đồng bộ không cung cấp một timeout tổng quát portable cho toàn bộ lần parse. Thread.interrupt() cũng không bảo đảm mọi parser/provider dừng ngay khi nhận interrupt.

Vì vậy, cần nhiều lớp kiểm soát:

1. Giới hạn byte và cấu trúc để giới hạn lượng công việc tối đa.
2. Đặt timeout ở tầng nhận request và điều phối task.
3. Dùng executor có giới hạn số thread và queue; tránh tạo thread vô hạn cho mỗi tài liệu.
4. Nếu parser hoặc XPath có thể xử lý dữ liệu không tin cậy với độ phức tạp cao, cân nhắc cô lập trong process/container riêng có quota CPU và memory.
5. Khi timeout, dừng task theo chính sách, đóng stream và giải phóng tài nguyên.
6. Không giả định hủy Future đồng nghĩa parser đã ngừng tiêu thụ CPU.

Một timeout ở HTTP server chỉ giới hạn thời gian chờ của client; nó không tự động dừng công việc parse đang chạy ở background. Cần nối cancellation của request với vòng đời task và có giới hạn ở tầng thực thi.

## 18. Schema validation và tài nguyên ngoài

Nếu ứng dụng validate XML bằng XSD, parser có thể cần tải schema hoặc import/include schema khác. Không cho tài liệu không tin cậy tự quyết định URL schema được truy cập.

Nguyên tắc:

- Dùng schema được đóng gói hoặc quản lý bởi ứng dụng.
- Chặn external DTD và schema theo chính sách.
- Cấu hình SchemaFactory với secure processing.
- Trên Java 7+, cấu hình ACCESS_EXTERNAL_DTD và ACCESS_EXTERNAL_SCHEMA phù hợp.
- Nếu dùng LSResourceResolver, chỉ trả về tài nguyên từ allowlist.
- Giới hạn số lượng, kích thước và độ phức tạp schema được tải.
- Không bật validation chỉ vì tài liệu có khai báo schemaLocation.

SchemaFactory và JAXP validation có thể tạo thêm chi phí CPU/bộ nhớ. Schema lớn, nhiều import/include hoặc cấu trúc phức tạp cũng cần được kiểm soát. Một schema đáng tin cậy vẫn có thể khiến workload tốn tài nguyên nếu quá lớn hoặc được áp dụng trên dữ liệu khổng lồ.

Không tải schema qua mạng cho mỗi request. Compile/cache schema tin cậy theo vòng đời ứng dụng, đồng thời xác định rõ chính sách cập nhật và thread safety của đối tượng được chia sẻ.

## 19. Fail closed khi cấu hình bảo mật không được hỗ trợ

Một lỗi triển khai nguy hiểm là cố gắng cấu hình parser an toàn, gặp exception rồi bỏ qua:

~~~java
try {
    factory.setFeature(EXTERNAL_ENTITY_FEATURE, false);
} catch (ParserConfigurationException ignored) {
    // tiếp tục parse
}
~~~

Nếu feature bắt buộc không được hỗ trợ, ứng dụng không biết parser còn cho phép hành vi nào. Tiếp tục parse sẽ biến cấu hình bảo mật thành best-effort không được kiểm chứng.

Cách xử lý phù hợp:

- Liệt kê rõ feature/property bắt buộc.
- Kiểm tra provider hỗ trợ các feature đó khi khởi tạo.
- Dừng khởi tạo component nếu cấu hình bảo mật bắt buộc thất bại.
- Ghi log tên provider và feature không được hỗ trợ, không log nội dung XML nhạy cảm.
- Kiểm thử trên đúng JDK/provider của môi trường triển khai.

Có thể có cấu hình khác nhau theo Java version hoặc provider. Hãy dùng adapter theo runtime, nhưng mọi nhánh phải có tiêu chí bảo mật rõ ràng. Không âm thầm hạ cấp sang parser cho phép external access.

## 20. Ví dụ thực hành: parse DOM với giới hạn byte và chặn external entity

Ví dụ sau minh họa cấu hình Java 5 API và giới hạn byte đầu vào:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.EntityResolver;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

public final class LimitedXmlParser {

    private static final long MAX_XML_BYTES = 2L * 1024L * 1024L;

    public static Document parse(InputStream input) throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setExpandEntityReferences(false);
        factory.setXIncludeAware(false);

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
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

        DocumentBuilder builder = factory.newDocumentBuilder();

        builder.setEntityResolver(new EntityResolver() {
            public InputSource resolveEntity(
                    String publicId,
                    String systemId) throws SAXException {

                throw new SAXException("External entity is disabled");
            }
        });

        InputStream limited =
            new LimitedInputStream(input, MAX_XML_BYTES);

        return builder.parse(limited);
    }
}
~~~

Ví dụ thể hiện các lớp bảo vệ:

- Giới hạn byte đầu vào bằng LimitedInputStream.
- Bật FEATURE_SECURE_PROCESSING.
- Tắt external general và parameter entities.
- Tắt XInclude.
- Đặt EntityResolver từ chối external entity.

Trong code production, cần bổ sung giới hạn parser/provider phù hợp, xử lý lỗi cấu hình feature, timeout và chính sách đóng stream rõ ràng. Ví dụ không phải một cấu hình phổ quát cho mọi provider; hãy kiểm tra các feature bắt buộc trên runtime mục tiêu và fail closed khi chúng không được hỗ trợ.

## 21. Kiểm thử khả năng chống quá tải

Kiểm thử bảo mật nên xác minh cả tài liệu hợp lệ và tài liệu vượt ngân sách. Không chỉ kiểm tra parser có ném exception hay không; cần quan sát thời gian, bộ nhớ, số byte đọc và khả năng giải phóng tài nguyên.

| Trường hợp kiểm thử | Kỳ vọng |
|---|---|
| XML hợp lệ trong giới hạn | Parse thành công |
| Body vượt byte limit | Bị từ chối trước hoặc trong khi đọc |
| XML nén có output vượt limit | Bị dừng ở decompressed stream |
| DTD/external entity | Bị từ chối hoặc không được phân giải |
| Entity expansion lớn | Bị chặn bởi cấu hình parser |
| Element lồng sâu | Vượt depth limit thì dừng |
| Rất nhiều element | Vượt element limit thì dừng |
| Một text node quá lớn | Vượt text limit thì dừng |
| Một element có quá nhiều attribute | Vượt attribute limit thì dừng |
| Namespace hoặc schema ngoài allowlist | Không được tải |
| XPath expression không thuộc allowlist | Bị từ chối trước evaluate |
| XPath trả NodeList quá lớn | Bị giới hạn theo chính sách kết quả |
| Parse bị timeout/cancel | Task và stream được cleanup; không để công việc mồ côi |

Các bộ test có thể dùng tài liệu synthetic được tạo trong môi trường kiểm thử với kích thước và độ sâu có kiểm soát. Không dùng dữ liệu production hoặc endpoint bên ngoài để thử tải.

Đo thời gian parse và memory với nhiều request đồng thời. Một giới hạn hợp lý cho một request riêng lẻ có thể vẫn gây quá tải nếu hệ thống cho phép quá nhiều request cùng lúc.

## 22. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra Content-Length | Bỏ qua body không có hoặc khai báo sai Content-Length | Đếm byte thực tế |
| Giới hạn file nén nhưng không giới hạn sau giải nén | Nội dung mở rộng rất lớn | Giới hạn compressed và decompressed bytes |
| Chỉ bật secure processing | Còn phụ thuộc provider và các external access settings | Tắt entity/DTD và cấu hình access policy tường minh |
| Chỉ gọi setExpandEntityReferences(false) | Không chặn đầy đủ external entity | Cấu hình feature và resolver |
| Bắt lỗi setFeature rồi bỏ qua | Parser có thể chạy với cấu hình không an toàn | Fail closed |
| Dùng DOM cho dữ liệu không giới hạn | Heap tăng mạnh | Giới hạn byte hoặc chuyển sang SAX/StAX |
| Đếm node sau khi DOM đã tạo xong | Phát hiện quá muộn | Giới hạn trước parse hoặc streaming |
| Chỉ đặt timeout HTTP | Parser vẫn chạy nền | Nối cancellation và giới hạn thực thi |
| Tin Thread.interrupt dừng parser | Công việc có thể tiếp tục | Giới hạn dữ liệu và cô lập tác vụ khi cần |
| Cho phép schemaLocation tùy ý | Truy cập mạng hoặc file ngoài | Schema local và resolver allowlist |
| Cho người dùng gửi XPath tùy ý | Query rộng hoặc tốn CPU | Expression allowlist và biến XPath |
| Dùng NODESET mà không giới hạn kết quả | Xử lý quá nhiều node | Dùng BOOLEAN/NUMBER nếu phù hợp hoặc áp giới hạn |
| Cấu hình property JDK không kiểm tra version | Không có tác dụng trên provider khác | Kiểm tra hỗ trợ trên runtime triển khai |
| Chia sẻ parser mutable giữa các request | Race và cấu hình chéo | Tạo builder theo tác vụ hoặc quản lý thread rõ ràng |

## 23. Bài tập tự kiểm tra

### Bài 1 — Giới hạn đầu vào

Vì sao nên giới hạn byte trước khi đưa XML vào DOM parser?

**Đáp án:** DOM tạo nhiều object từ dữ liệu XML nên bộ nhớ có thể lớn hơn đáng kể kích thước đầu vào. Giới hạn trước parse ngăn tài liệu quá lớn tiêu thụ heap.

### Bài 2 — XXE

Khi ứng dụng không cần DTD, nên xử lý external general và parameter entities thế nào?

**Đáp án:** Tắt cả hai feature, từ chối external resolution bằng EntityResolver và kiểm soát external DTD access theo JAXP/provider.

### Bài 3 — Entity reference

setExpandEntityReferences(false) có đủ để chống XXE không?

**Đáp án:** Không. Đây là thiết lập cách biểu diễn entity trong DOM, không thay thế việc tắt external entities/DTD và resolver.

### Bài 4 — Compressed XML

Vì sao phải giới hạn dữ liệu sau giải nén?

**Đáp án:** Dữ liệu nén có thể nhỏ nhưng tạo ra lượng XML rất lớn sau giải nén. Cần giới hạn ở cả hai tầng.

### Bài 5 — DOM và SAX

Nếu cần xử lý file XML lớn theo từng record, mô hình nào thường tiết kiệm bộ nhớ hơn DOM?

**Đáp án:** SAX hoặc StAX vì xử lý streaming, không cần giữ toàn bộ cây DOM.

### Bài 6 — Parser limits

jdk.xml.maxElementDepth có phải property portable cho mọi parser Java 5 không?

**Đáp án:** Không. Đây là property của JDK XML processing hiện đại; cần kiểm tra phiên bản và provider.

### Bài 7 — XPath

Nếu chỉ cần kiểm tra có node phù hợp, kiểu kết quả XPath nào tránh phải lấy toàn bộ NodeList?

**Đáp án:** BOOLEAN, thường kết hợp biểu thức boolean(path).

### Bài 8 — Timeout

Vì sao không thể chỉ gọi Thread.interrupt() để bảo đảm dừng một lần parse XML?

**Đáp án:** Parser/provider không bắt buộc phải dừng ngay khi thread bị interrupt. Cần giới hạn dữ liệu, deadline, cleanup và có thể cô lập tác vụ.

## 24. Ghi nhớ khi áp dụng trong Java hiện đại

**Xử lý XML không tin cậy phải có ngân sách tài nguyên trước khi parse và trong lúc parse.** Giới hạn byte thực tế, giới hạn cả dữ liệu sau giải nén, tắt DTD/external entities khi không cần, từ chối external resolution, bật secure processing và cấu hình parser limits phù hợp provider.

DOM tiện cho XPath nhưng giữ toàn bộ cây trong bộ nhớ. Với tài liệu lớn hoặc cần xử lý tuần tự, chọn SAX hoặc StAX và đếm depth, element, attribute, text ngay trong quá trình đọc. Nếu vẫn dùng DOM, giới hạn đầu vào đủ thấp so với heap và concurrency.

XPathConstants chỉ chọn kiểu kết quả, không giới hạn chi phí truy vấn. Dùng expression được ứng dụng kiểm soát, truyền dữ liệu qua XPathVariableResolver, giới hạn số kết quả và không cho người dùng điều khiển expression tùy ý. Timeout ở tầng request không tự dừng parser; cần quản lý task và tài nguyên rõ ràng.

Các API JAXP cơ bản có từ Java 5; StAX có từ Java 6; thuộc tính external access có từ Java 7; các jdk.xml parser limits áp dụng theo JDK/provider hiện đại. Kiểm tra feature bắt buộc trên runtime thực tế và fail closed nếu cấu hình bảo mật không được hỗ trợ.
