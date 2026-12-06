# LSResourceResolver và việc phân giải tài nguyên

## 1. Vì sao cần kiểm soát tài nguyên khi validate XML Schema?

Một XML Schema có thể tham chiếu schema khác bằng xs:import hoặc xs:include. Schema đơn hàng có thể import kiểu dùng chung từ namespace khác, hoặc include file định nghĩa type cùng namespace. Khi biên dịch schema, processor cần tìm và đọc các tài nguyên được tham chiếu.

Nếu để processor tự truy cập mọi schemaLocation, ứng dụng có thể phụ thuộc mạng, tải nhầm phiên bản schema hoặc truy cập tài nguyên ngoài dự kiến. Schema không tin cậy cũng có thể yêu cầu đọc URL hoặc đường dẫn mà ứng dụng không định cho phép.

Java cung cấp LSResourceResolver trong package org.w3c.dom.ls. JAXP cho phép gắn resolver vào SchemaFactory và Validator để ứng dụng kiểm soát cách tài nguyên XML được tìm và cung cấp. API này có từ Java 5 và vẫn hữu ích trong Java hiện đại.

Bài học tập trung vào:

- Vai trò của LSResourceResolver khi xử lý import/include.
- Ý nghĩa của type, namespaceURI, publicId, systemId và baseURI.
- Cách trả về LSInput với byte stream hoặc character stream.
- Xây dựng catalog allowlist thay cho tải URL tùy ý.
- Phân biệt trả null với từ chối tài nguyên.
- Gắn resolver vào SchemaFactory và Validator.
- Kết hợp resolver với giới hạn truy cập tài nguyên bên ngoài.
- Quản lý stream, lỗi, thread safety và kiểm thử.

## 2. Import và include trong XML Schema

Một schema có thể chia nhỏ định nghĩa để tái sử dụng:

- xs:include đưa schema khác vào cùng target namespace, hoặc dùng schema không khai báo target namespace theo quy tắc chameleon include.
- xs:import tham chiếu thành phần schema thuộc namespace khác.
- Thuộc tính schemaLocation thường chỉ ra system identifier của schema cần tải.

Ví dụ schema đơn hàng import namespace dùng chung:

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:c="urn:example:common"
    targetNamespace="urn:example:orders"
    xmlns:o="urn:example:orders"
    elementFormDefault="qualified">

  <xs:import
      namespace="urn:example:common"
      schemaLocation="common.xsd"/>

  <xs:element name="order">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="customerId" type="c:CustomerId"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

Schema được import có thể khai báo type:

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:common"
    xmlns:c="urn:example:common">

  <xs:simpleType name="CustomerId">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
    </xs:restriction>
  </xs:simpleType>
</xs:schema>
~~~

Khi biên dịch schema đơn hàng, provider cần tìm common.xsd. Resolver cho phép ứng dụng ánh xạ tham chiếu đó đến tài nguyên được kiểm soát, chẳng hạn file trong classpath hoặc catalog nội bộ.

## 3. LSResourceResolver làm nhiệm vụ gì?

LSResourceResolver là callback mà XML processor gọi khi cần một tài nguyên ngoài tài liệu hiện tại. Interface có một method:

~~~java
public LSInput resolveResource(
        String type,
        String namespaceURI,
        String publicId,
        String systemId,
        String baseURI);
~~~

Các tham số cung cấp ngữ cảnh của tài nguyên đang được yêu cầu. Resolver có thể trả về một LSInput chứa nội dung tài nguyên. Nếu trả null, processor được phép tiếp tục cơ chế phân giải mặc định.

Resolver không tự validate schema và cũng không thay thế SchemaFactory. Nó chỉ quyết định nội dung nào được dùng khi processor cần đọc một tài nguyên tham chiếu.

## 4. Ý nghĩa của năm tham số

| Tham số | Ý nghĩa | Cách dùng thường gặp |
| --- | --- | --- |
| type | Loại tài nguyên cần phân giải | Nhận diện XML Schema resource |
| namespaceURI | Namespace URI của tài nguyên | Ánh xạ namespace sang schema nội bộ |
| publicId | Public identifier nếu có | Giữ metadata khi tạo LSInput |
| systemId | System identifier được tham chiếu | Tìm catalog entry theo định danh |
| baseURI | Base URI của tài nguyên chứa tham chiếu | Hiểu ngữ cảnh của systemId tương đối |

Với XML Schema, type thường là URI namespace của XML Schema: http://www.w3.org/2001/XMLSchema.

namespaceURI thường hữu ích khi xử lý import. Với include, giá trị namespace có thể phản ánh namespace của schema được tham chiếu hoặc không đủ để phân biệt mọi trường hợp; vì vậy không nên chỉ dựa vào namespace nếu catalog có nhiều schema.

systemId có thể là URI tương đối như common.xsd, hoặc URI tuyệt đối. baseURI cho biết tài nguyên nào đang chứa tham chiếu, giúp hiểu cách URI tương đối được diễn giải.

Không giả định mọi tham số luôn khác null. Resolver phải kiểm tra trước khi gọi equals(), parse URI hoặc tạo key catalog.

## 5. systemId và baseURI không phải cùng một giá trị

Giả sử schema gốc có system identifier:

https://schemas.example.test/orders/orders.xsd

và import:

common.xsd

Processor có thể gọi resolver với systemId là common.xsd và baseURI là URI của schema gốc. Cặp giá trị này cho biết tham chiếu tương đối xuất phát từ đâu.

Nếu resolver trả về schema dùng chung, hãy gán một system identifier ổn định cho LSInput, ví dụ:

https://schemas.example.test/orders/common.xsd

System identifier của tài nguyên trả về giúp các tham chiếu lồng nhau trong schema đó có base URI phù hợp. Nếu chỉ trả byte stream mà không đặt systemId, các import/include tiếp theo có thể không được phân giải như dự kiến.

Một catalog an toàn nên ánh xạ tham chiếu được cho phép sang định danh canonical đã biết. Không nối chuỗi baseURI + systemId rồi mở URL bất kỳ.

## 6. Trả về LSInput

LSInput mô tả nguồn dữ liệu mà XML processor sẽ đọc. Interface hỗ trợ nhiều cách cung cấp nội dung:

| Thuộc tính | Vai trò |
| --- | --- |
| byteStream | Cung cấp dữ liệu dạng byte qua InputStream |
| characterStream | Cung cấp ký tự qua Reader |
| stringData | Cung cấp nội dung XML dạng String |
| systemId | System identifier của tài nguyên |
| publicId | Public identifier |
| baseURI | Base URI dùng để phân giải systemId tương đối |
| encoding | Encoding của nguồn byte/character |
| certifiedText | Cờ thông tin theo hợp đồng DOM LS |

Trong ứng dụng, byteStream thường phù hợp khi schema nằm trong classpath hoặc kho tài nguyên. Hãy mở một stream mới cho mỗi lần callback; không giữ một InputStream đã đọc hoặc đóng rồi tái sử dụng.

Có thể trả characterStream nếu nội dung đã được giải mã thành ký tự. Nếu dùng byte stream, nên để XML parser đọc BOM/XML declaration hoặc đặt encoding đúng khi nguồn không có thông tin encoding đáng tin cậy.

## 7. Vì sao catalog allowlist an toàn hơn tải URL tùy ý?

Resolver có thể được viết theo hai cách:

- Ánh xạ một số namespace/systemId đã biết sang tài nguyên nội bộ.
- Mở bất kỳ systemId mà schema yêu cầu.

Cách thứ hai tạo bề mặt tấn công lớn. Schema không tin cậy có thể tham chiếu đến địa chỉ nội bộ, file cục bộ hoặc dịch vụ metadata mà tiến trình có quyền truy cập.

Catalog allowlist chỉ cho phép một tập tài nguyên được phê duyệt. Ví dụ, namespace urn:example:common chỉ được ánh xạ đến một schema đóng gói trong ứng dụng. Mọi systemId không nằm trong catalog đều bị từ chối.

Không dùng new URL(systemId).openStream() như hành vi mặc định. Nếu nghiệp vụ thật sự cần tải schema từ xa, phải có chính sách giao thức, host, đường dẫn, timeout, kích thước, redirect và xác thực nội dung riêng.

## 8. Phân biệt trả null với từ chối tài nguyên

Hợp đồng của LSResourceResolver quy định:

- Trả LSInput: resolver đã cung cấp tài nguyên.
- Trả null: để processor thử cơ chế phân giải mặc định.

Do đó, null không có nghĩa "từ chối". Nếu ứng dụng muốn allowlist nghiêm ngặt, trả null cho URI lạ có thể vô tình cho phép provider truy cập mạng hoặc file.

Với chính sách fail-closed, hãy ném LSException khi yêu cầu không nằm trong catalog. Provider có thể bọc lỗi callback trong exception khác, vì vậy test cần xác minh việc compile schema thực sự thất bại và không có truy cập ngoài catalog.

Chỉ trả null khi ứng dụng chủ động cho phép fallback cho một nhóm tài nguyên cụ thể và đã cấu hình giới hạn external access tương ứng.

## 9. Ví dụ resolver theo namespace và systemId

Resolver dưới đây chỉ cho phép schema common.xsd thuộc namespace urn:example:common. Tài nguyên được đọc từ classpath thay vì URL do tài liệu XML cung cấp.

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.URISyntaxException;
import org.w3c.dom.ls.LSException;
import org.w3c.dom.ls.LSInput;
import org.w3c.dom.ls.LSResourceResolver;

public class CatalogResourceResolver
        implements LSResourceResolver {

    private static final String XSD_TYPE =
            "http://www.w3.org/2001/XMLSchema";

    private static final String COMMON_NAMESPACE =
            "urn:example:common";

    private static final String COMMON_SYSTEM_ID =
            "https://schemas.example.test/orders/common.xsd";

    public LSInput resolveResource(
            String type,
            String namespaceURI,
            String publicId,
            String systemId,
            String baseURI) {

        boolean isSchema = XSD_TYPE.equals(type);
        boolean isCommonNamespace =
                COMMON_NAMESPACE.equals(namespaceURI);

        boolean isKnownLocation =
                isKnownLocation(systemId, baseURI);

        if (isSchema && isCommonNamespace && isKnownLocation) {
            InputStream stream =
                    getClass().getResourceAsStream(
                            "/schemas/common.xsd");

            if (stream == null) {
                throw new LSException(
                        LSException.PARSE_ERR,
                        "Catalog resource is missing");
            }

            CatalogLSInput input = new CatalogLSInput();
            input.setByteStream(stream);
            input.setPublicId(publicId);
            input.setSystemId(COMMON_SYSTEM_ID);
            return input;
        }

        throw new LSException(
                LSException.PARSE_ERR,
                "External schema resource is not in the catalog");
    }

    private boolean isKnownLocation(
            String systemId, String baseURI) {

        if (COMMON_SYSTEM_ID.equals(systemId)) {
            return true;
        }

        if (systemId == null || baseURI == null) {
            return false;
        }

        try {
            URI base = new URI(baseURI);
            URI reference = new URI(systemId);
            URI resolved = base.resolve(reference).normalize();
            return COMMON_SYSTEM_ID.equals(resolved.toString());
        } catch (URISyntaxException e) {
            return false;
        }
    }
}
~~~

Ví dụ kiểm tra cả loại tài nguyên, namespace và systemId. Nó không mở URL do XML cung cấp. Nếu catalog có nhiều entry, nên tách logic tra cứu thành cấu trúc dữ liệu bất biến và có key rõ ràng.

## 10. Cài đặt LSInput tối thiểu bằng byte stream

LSInput là interface, vì vậy ứng dụng cần cung cấp implementation hoặc lấy instance từ DOM Load and Save implementation. Một implementation nhỏ có thể giữ byte stream và metadata:

~~~java
import java.io.InputStream;
import java.io.Reader;
import org.w3c.dom.ls.LSInput;

public class CatalogLSInput implements LSInput {
    private Reader characterStream;
    private InputStream byteStream;
    private String stringData;
    private String systemId;
    private String publicId;
    private String baseURI;
    private String encoding;
    private boolean certifiedText;

    public Reader getCharacterStream() {
        return characterStream;
    }

    public void setCharacterStream(Reader value) {
        characterStream = value;
    }

    public InputStream getByteStream() {
        return byteStream;
    }

    public void setByteStream(InputStream value) {
        byteStream = value;
    }

    public String getStringData() {
        return stringData;
    }

    public void setStringData(String value) {
        stringData = value;
    }

    public String getSystemId() {
        return systemId;
    }

    public void setSystemId(String value) {
        systemId = value;
    }

    public String getPublicId() {
        return publicId;
    }

    public void setPublicId(String value) {
        publicId = value;
    }

    public String getBaseURI() {
        return baseURI;
    }

    public void setBaseURI(String value) {
        baseURI = value;
    }

    public String getEncoding() {
        return encoding;
    }

    public void setEncoding(String value) {
        encoding = value;
    }

    public boolean getCertifiedText() {
        return certifiedText;
    }

    public void setCertifiedText(boolean value) {
        certifiedText = value;
    }
}
~~~

Implementation chỉ giữ dữ liệu; nó không tự đóng stream. Vòng đời đọc/đóng stream do XML processor và ứng dụng/provider quản lý theo hợp đồng. Không tái sử dụng cùng CatalogLSInput hoặc cùng stream cho nhiều lần resolve.

## 11. Vì sao phải đặt systemId trên LSInput?

Giả sử common.xsd lại include address.xsd. Nếu resolver trả stream cho common.xsd nhưng không đặt systemId ổn định, processor có thể không biết URI gốc để phân giải tham chiếu tương đối tiếp theo.

Đặt systemId canonical:

~~~java
input.setSystemId(
        "https://schemas.example.test/orders/common.xsd");
~~~

Khi resolver được gọi cho address.xsd, baseURI có thể phản ánh system identifier của schema common. Resolver có thể dùng cặp baseURI/systemId để tra catalog entry tiếp theo.

SystemId canonical là metadata của tài nguyên, không có nghĩa processor phải tải URL đó từ mạng khi resolver đã cung cấp byte stream. Tuy nhiên, nếu resolver trả null cho tham chiếu tiếp theo, provider có thể thử cơ chế mặc định. Vì vậy catalog strict phải xử lý mọi import/include được phép và từ chối mọi entry không nhận diện.

## 12. Ánh xạ catalog bằng URI canonical

Với catalog lớn hơn, có thể xây dựng map bất biến từ định danh đã chuẩn hóa sang classpath resource:

~~~java
Map<String, String> catalog =
        new HashMap<String, String>();

catalog.put(
        "https://schemas.example.test/orders/common.xsd",
        "/schemas/common.xsd");

catalog.put(
        "https://schemas.example.test/address/address.xsd",
        "/schemas/address.xsd");

Map<String, String> fixedCatalog =
        Collections.unmodifiableMap(catalog);
~~~

Khi khởi tạo catalog, tạo đầy đủ entry rồi publish map không còn bị sửa. Resolver tra cứu systemId đã được kiểm tra; nếu tham chiếu là relative, cần xử lý nó theo URI semantics và allowlist base URI trước khi tra map.

Không chuẩn hóa URI bằng cách cắt chuỗi tùy tiện. Các khác biệt về percent-encoding, dot segment, scheme, host, port và case có thể làm hai URI được hiểu khác nhau. Nếu dùng java.net.URI, hãy parse và resolve theo quy tắc URI rồi so sánh với danh sách canonical đã cấu hình.

Đối với ví dụ catalog cố định ở phần trước, so sánh exact string là đủ vì tập tham chiếu được biết trước.

## 13. Xử lý systemId tương đối có kiểm soát

Khi systemId là relative URI, baseURI là ngữ cảnh để resolve:

~~~java
URI base = new URI(baseURI);
URI reference = new URI(systemId);
URI resolved = base.resolve(reference).normalize();

String canonical = resolved.toString();
~~~

Đây chỉ là bước tạo URI canonical; nó không tự làm URI an toàn. Sau khi resolve, vẫn phải kiểm tra scheme, host, port và path nằm trong catalog cho phép.

Không gọi openStream() trên URI vừa resolve nếu chưa có allowlist. normalize() xử lý dot segment theo URI syntax nhưng không thay thế kiểm tra quyền truy cập file, symlink hoặc chính sách mạng.

Nếu baseURI hoặc systemId là null hay sai cú pháp, hãy từ chối yêu cầu hoặc xử lý bằng một nhánh catalog riêng đã được thiết kế. Không tự suy đoán một base URI mặc định có thể mở rộng quyền truy cập.

## 14. Gắn resolver vào SchemaFactory

SchemaFactory biên dịch schema thành đối tượng Schema. Gắn resolver trước khi gọi newSchema() để các import/include được phân giải qua catalog:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);

CatalogResourceResolver resolver =
        new CatalogResourceResolver();

factory.setResourceResolver(resolver);
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);

InputStream rootStream =
        SchemaLoader.class.getResourceAsStream(
                "/schemas/orders.xsd");

if (rootStream == null) {
    throw new IllegalStateException(
            "Root schema is missing");
}

StreamSource rootSource = new StreamSource(rootStream);
rootSource.setSystemId(
        "https://schemas.example.test/orders/orders.xsd");

Schema schema = factory.newSchema(rootSource);
~~~

systemId của root schema tạo base URI cho các tham chiếu tương đối như common.xsd. Resolver được cài trước khi compile nên provider có thể gọi callback khi gặp import/include.

Ví dụ giả định classpath có /schemas/orders.xsd và /schemas/common.xsd. Trong ứng dụng thực tế, cần đóng stream root schema sau khi compile theo vòng đời thích hợp và xử lý các checked exception cụ thể.

## 15. Gắn resolver vào Validator khi cần phân giải trong lúc validate

Sau khi compile, Schema tạo Validator để kiểm tra XML instance. Có thể gắn resolver vào validator nếu quá trình validate cần phân giải tài nguyên tham chiếu từ instance hoặc provider:

~~~java
import java.io.InputStream;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.Validator;

Validator validator = schema.newValidator();
validator.setResourceResolver(resolver);

InputStream xmlStream =
        XmlValidation.class.getResourceAsStream(
                "/data/order.xml");

if (xmlStream == null) {
    throw new IllegalStateException("XML input is missing");
}

StreamSource xmlSource = new StreamSource(xmlStream);
validator.validate(xmlSource);
~~~

Việc import/include trong schema thường được xử lý khi SchemaFactory.newSchema() biên dịch schema. Validator.setResourceResolver() hữu ích cho tài nguyên mà validator cần phân giải trong giai đoạn validation, ví dụ schema location được tham chiếu từ XML instance tùy cách dùng và provider.

Không giả định chỉ gắn resolver lên một object sẽ tự động cấu hình mọi giai đoạn. Xác định tài nguyên được tham chiếu ở compile hay validate rồi đặt resolver ở đúng component.

## 16. Kết hợp resolver với giới hạn truy cập ngoài

Resolver allowlist cần đi cùng cấu hình chặn truy cập ngoài. FEATURE_SECURE_PROCESSING có trong JAXP từ các phiên bản Java cũ và có thể bật trên SchemaFactory:

~~~java
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
~~~

Trên JDK hiện đại có JAXP 1.5 (Java 7 trở lên), có thể giới hạn protocol ngoài cho schema và DTD:

~~~java
// JAXP 1.5+; không thuộc baseline compile Java 5:
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

Chuỗi rỗng có nghĩa không cho phép protocol ngoài theo cơ chế truy cập mặc định. Resolver vẫn có thể cung cấp nội dung từ catalog nếu provider tuân thủ cơ chế JAXP tương ứng. Hãy kiểm thử với provider triển khai thực tế.

Có thể cấu hình các thuộc tính tương ứng trên Validator nếu validator có thể xử lý tham chiếu ngoài ở giai đoạn validate. Nếu provider không hỗ trợ thuộc tính bắt buộc, không âm thầm bỏ qua; hãy coi đó là lỗi cấu hình bảo mật.

Các thuộc tính ACCESS_EXTERNAL_* được bổ sung sau Java 5. Giữ chúng trong cấu hình triển khai trên JDK hiện đại hoặc tách bằng kiểm tra capability nếu ứng dụng phải chạy trên runtime cũ. Không đưa các constant này vào source set cần biên dịch trực tiếp bằng Java 5.

## 17. Resolver không thay thế cấu hình bảo mật parser

LSResourceResolver chỉ điều khiển tài nguyên mà XML processor yêu cầu qua callback. Nó không tự động vô hiệu hóa mọi external entity trong XML instance, cũng không thay thế cấu hình parser DOM/SAX được dùng ở nơi khác.

Cần phân biệt:

- LSResourceResolver: cung cấp hoặc từ chối tài nguyên được JAXP yêu cầu.
- ACCESS_EXTERNAL_SCHEMA: giới hạn protocol ngoài khi xử lý schema.
- ACCESS_EXTERNAL_DTD: giới hạn protocol ngoài khi xử lý DTD.
- FEATURE_SECURE_PROCESSING: bật chế độ xử lý an toàn theo provider.
- Parser feature chống external general/parameter entities: kiểm soát hành vi parser cụ thể.

Nếu ứng dụng tự parse XML instance thành DOM trước khi validate, phải cấu hình DocumentBuilderFactory của bước parse đó riêng. Không giả định cấu hình SchemaFactory bảo vệ một parser DOM độc lập.

## 18. Chính sách từ chối tài nguyên không nằm trong catalog

Một resolver strict cần có hành vi rõ khi nhận tham chiếu lạ:

~~~java
if (knownResource) {
    return loadFromCatalog(resourcePath, canonicalSystemId);
}

throw new LSException(
        LSException.PARSE_ERR,
        "Resource is not approved");
~~~

Không ghi nguyên URL nhạy cảm hoặc dữ liệu query vào log nếu nó có thể chứa token. Có thể ghi namespace, mã catalog entry hoặc loại lỗi đã được làm sạch.

Tùy provider, LSException có thể được bọc trong SAXException hoặc exception khác ở tầng compile/validate. Điều quan trọng là quá trình phải thất bại rõ ràng và không rơi về network/file resolution ngoài ý muốn.

Nếu hệ thống có một số tài nguyên public được phép fallback, liệt kê rõ các trường hợp đó. Không dùng return null như nhánh mặc định cho mọi lỗi tra cứu.

## 19. Quản lý stream và tài nguyên

Mỗi lần resolver trả LSInput, cần cung cấp nguồn mới và hợp lệ:

- Mở stream mới cho mỗi callback.
- Nếu không tìm thấy resource trong classpath, từ chối rõ ràng.
- Đặt systemId canonical để tham chiếu lồng nhau có base URI ổn định.
- Không giữ một stream dùng chung trong field static.
- Không trả stream đã đọc hết hoặc đã đóng.
- Không đọc toàn bộ schema vào bộ nhớ nếu tài nguyên lớn mà không có lý do.
- Kiểm tra kích thước và nguồn tài nguyên khi catalog được nạp.

Nếu tự quản lý stream, xác định rõ component nào đóng stream sau khi parser đọc xong. Không đóng stream ngay sau khi trả LSInput, vì provider chưa chắc đã đọc nó tại thời điểm callback trả về.

## 20. Thread safety và vòng đời của resolver

SchemaFactory không thread-safe và không reentrant. Validator cũng không thread-safe và không reentrant. Tạo factory riêng khi compile schema và tạo validator riêng cho mỗi lần validate hoặc mỗi worker thread.

Schema sau khi tạo là immutable và thread-safe, nên có thể chia sẻ schema đã compile cho nhiều validator. Đây là cách tái sử dụng hợp lý: cache Schema, không chia sẻ một Validator đang hoạt động giữa nhiều request.

Resolver do ứng dụng viết cũng cần có hợp đồng thread-safety riêng. Một resolver chỉ đọc catalog bất biến và mở stream mới cho mỗi callback có thể dùng chung nếu không giữ trạng thái mutable theo request. Nếu resolver cập nhật cache hoặc giữ current systemId trong field, cần đồng bộ hóa hoặc tạo instance riêng.

Không dùng một field lastResolvedResource để lưu tạm dữ liệu callback nếu resolver có thể được gọi đồng thời.

## 21. Phân biệt lỗi catalog với lỗi schema

Các lỗi có thể xảy ra ở nhiều giai đoạn:

| Giai đoạn | Dấu hiệu | Nguyên nhân |
| --- | --- | --- |
| Tra catalog | Resolver từ chối | systemId/namespace không được cho phép |
| Mở resource | LSException hoặc lỗi nội bộ | Classpath resource thiếu hoặc không đọc được |
| Compile schema | SAXException | XSD sai cú pháp, import/include không giải quyết được |
| Validate instance | SAXException | XML không hợp lệ theo schema hoặc lỗi tài nguyên |
| Cấu hình JAXP | SAXNotRecognizedException / SAXNotSupportedException | Provider không hỗ trợ feature/property |

Không biến mọi lỗi thành "schema invalid". Phân loại lỗi giúp phân biệt cấu hình catalog thiếu, tài nguyên không được phép, schema sai và XML instance sai.

Không bắt exception rồi trả về null từ resolver để tiếp tục. Điều đó biến lỗi phân giải thành fallback không kiểm soát.

## 22. Kiểm thử resolver

Kiểm thử nên xác minh cả kết quả compile schema và hành vi truy cập tài nguyên:

1. Import một schema có trong catalog thành công.
2. Include schema hợp lệ có systemId canonical đúng.
3. Schema có import lồng nhau được phân giải theo baseURI của tài nguyên cha.
4. Namespace đúng nhưng systemId sai bị từ chối.
5. systemId đúng nhưng namespace sai bị từ chối nếu catalog yêu cầu cả hai.
6. systemId không nằm trong catalog không được tải từ mạng hoặc file.
7. Tài nguyên classpath không tồn tại làm compile thất bại rõ ràng.
8. Stream mới được mở cho mỗi lần resolve.
9. XML instance hợp lệ được validate thành công.
10. XML instance sai cấu trúc hoặc sai kiểu bị validator từ chối.
11. Tham chiếu DTD/schema ngoài tuân thủ access restriction.
12. Resolver stateless xử lý callback đồng thời không làm lẫn resource.
13. Provider thực tế hỗ trợ các feature/property bảo mật đã cấu hình.
14. Không có URL hoặc secret nhạy cảm xuất hiện trong log.

Dùng test server giả hoặc network bị chặn để chứng minh resolver không vô tình truy cập ngoài catalog. Chỉ kiểm tra rằng resolveResource() được gọi là chưa đủ; cần xác minh kết quả cuối cùng của compile/validate.

## 23. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Trả null khi không tìm thấy catalog entry | Provider có thể tự tải tài nguyên | Fail-closed bằng LSException nếu dùng allowlist |
| Chỉ kiểm tra namespaceURI | Chọn nhầm schema cùng namespace | Kiểm tra thêm systemId/canonical key |
| Ghép baseURI và systemId bằng chuỗi | URI sai hoặc vượt phạm vi | Dùng URI resolution rồi kiểm tra allowlist |
| Mở URL bất kỳ trong resolver | SSRF hoặc đọc file ngoài ý muốn | Chỉ nạp classpath/catalog được phê duyệt |
| Không đặt systemId cho LSInput | Import lồng nhau mất base URI | Đặt systemId canonical |
| Dùng lại InputStream | Lần resolve sau nhận stream đã đọc/đóng | Mở stream mới mỗi callback |
| Nghĩ resolver chống mọi XXE | DTD parser riêng vẫn có thể truy cập ngoài | Cấu hình parser và ACCESS_EXTERNAL_DTD |
| Chỉ gắn resolver vào SchemaFactory | Bỏ sót tài nguyên ở giai đoạn Validator | Gắn ở component xử lý đúng giai đoạn |
| Dùng chung Validator nhiều thread | Race condition và kết quả không ổn định | Validator riêng cho từng lần validate |
| Coi SchemaFactory thread-safe | Truy cập đồng thời không được bảo đảm | Factory riêng khi compile |
| Log toàn bộ systemId không lọc | Lộ query hoặc thông tin nhạy cảm | Log catalog key đã làm sạch |
| Bỏ qua lỗi property bảo mật | Runtime có thể chạy với chính sách yếu hơn | Fail khi provider không hỗ trợ cấu hình bắt buộc |

## 24. Bài tập thực hành

Một hệ thống nhận XML đơn hàng từ nhiều nguồn. Schema gốc import namespace urn:example:common bằng common.xsd. Ứng dụng chỉ cho phép dùng schema được đóng gói trong classpath và không được truy cập mạng trong lúc compile hoặc validate.

**Câu hỏi:**

1. LSResourceResolver có method nào và nhận những tham số nào?
2. namespaceURI và systemId giúp phân biệt tài nguyên ra sao?
3. baseURI có vai trò gì khi systemId là relative URI?
4. LSInput có thể cung cấp nội dung qua những loại stream nào?
5. Vì sao resolver nên đặt systemId canonical cho LSInput?
6. Trả null có nghĩa là từ chối tài nguyên không?
7. Cách nào fail-closed khi schema tham chiếu tài nguyên không nằm trong catalog?
8. Vì sao không nên mở URL tùy ý từ systemId?
9. Gắn resolver vào SchemaFactory ở thời điểm nào?
10. Khi nào cần gắn resolver vào Validator?
11. Vì sao cần cấu hình ACCESS_EXTERNAL_SCHEMA và ACCESS_EXTERNAL_DTD trên JDK hiện đại?
12. Các thuộc tính ACCESS_EXTERNAL_* có thuộc baseline Java 5 không?
13. Vì sao resolver không thay thế cấu hình parser chống XXE?
14. Đối tượng nào có thể chia sẻ giữa nhiều thread: SchemaFactory, Validator hay Schema?
15. Cần kiểm thử gì để chứng minh không có network fallback?

### Đáp án định hướng

1. resolveResource(type, namespaceURI, publicId, systemId, baseURI).
2. Namespace cho biết miền tên của schema; systemId nhận diện vị trí/tài nguyên được tham chiếu.
3. Base URI là ngữ cảnh để resolve systemId tương đối.
4. InputStream, Reader hoặc stringData.
5. Để tài nguyên có định danh ổn định và import/include lồng nhau có base URI đúng.
6. Không. null cho phép processor thử phân giải mặc định.
7. Ném LSException và xác minh compile/validate thất bại.
8. Có thể dẫn đến SSRF, truy cập file hoặc tải nội dung không được tin cậy.
9. Trước khi gọi SchemaFactory.newSchema().
10. Khi validator cần phân giải tài nguyên ở giai đoạn validate.
11. Để giới hạn protocol ngoài; resolver chỉ cung cấp tài nguyên allowlist.
12. Không. Đây là thuộc tính JAXP 1.5, có trên JDK 7+.
13. Resolver chỉ xử lý callback tài nguyên; parser độc lập vẫn có thể xử lý DTD/external entity.
14. Schema immutable/thread-safe; factory và validator không thread-safe.
15. Chặn network trong test, dùng URI ngoài catalog và xác minh resolver từ chối mà không có request mạng.

## 25. Checklist triển khai LSResourceResolver

Trước khi đưa resolver vào production, kiểm tra:

1. **Scope:** resolver đang phục vụ import/include schema nào?
2. **Identity:** có kiểm tra type, namespaceURI và systemId không?
3. **Base URI:** relative systemId được resolve theo đúng base URI chưa?
4. **Catalog:** chỉ tài nguyên được phê duyệt mới được trả về?
5. **Fallback:** trường hợp không biết có fail-closed hay không?
6. **LSInput:** byte/character stream, encoding và systemId có đúng không?
7. **Nested resources:** import/include lồng nhau có base URI ổn định không?
8. **Streams:** mỗi lần resolve có stream mới và vòng đời rõ ràng không?
9. **Factory:** resolver được gắn trước khi compile schema chưa?
10. **Validator:** có resolver ở giai đoạn validate nếu cần không?
11. **External access:** JDK hiện đại đã giới hạn ACCESS_EXTERNAL_SCHEMA/DTD chưa?
12. **Parser:** XML instance parse riêng có cấu hình chống external entity không?
13. **Concurrency:** resolver có stateless hoặc bảo vệ trạng thái mutable không?
14. **Lifecycle:** Schema được chia sẻ, Validator được tạo riêng theo task chưa?
15. **Tests:** có test unknown URI, nested imports, invalid XML và network fallback không?
16. **Logging:** log có tránh lộ URL nhạy cảm và secret không?

LSResourceResolver cho phép ứng dụng kiểm soát tài nguyên mà JAXP cần khi biên dịch hoặc validate XML Schema. Hãy ánh xạ namespace và systemId vào catalog allowlist, trả LSInput với stream mới cùng systemId canonical, và từ chối rõ tài nguyên ngoài danh sách. Kết hợp resolver với giới hạn external access, cấu hình parser phù hợp và vòng đời thread-safe của SchemaFactory/Validator. Đây là cách quản lý import/include XML Schema vẫn thiết thực trong Java hiện đại.

