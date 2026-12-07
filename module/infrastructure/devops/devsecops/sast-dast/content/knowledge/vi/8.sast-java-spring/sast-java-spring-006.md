# Phát hiện giải tuần tự hóa không an toàn và bộ phân tích XML có rủi ro

Một API Spring có thể nhận JSON, XML, một tệp cấu hình hoặc dữ liệu nhị phân từ bên ngoài. Khi ứng dụng **chuyển bytes/text thành object hoặc cấu trúc XML**, bước xử lý đó trở thành **ranh giới tin cậy**: dữ liệu do client, đối tác hoặc hàng đợi cung cấp được chuyển thành lời gọi hàm, object và tài nguyên mà chương trình sử dụng. Hai nhóm rủi ro đáng quan tâm là **giải tuần tự hóa không an toàn** (*unsafe deserialization*) và **phân tích XML không an toàn**, đặc biệt là **XML External Entity (XXE)**.

Trong chương **SAST Java và Spring** của module **DEVSECOPS_SAST_DAST**, bài học này hướng dẫn tìm các điểm nguy hiểm bằng **Semgrep và CodeQL**, đọc và xác minh cảnh báo, phân biệt nguyên nhân thật với cảnh báo sai, áp dụng cấu hình an toàn rồi kiểm tra lại trong CI/CD. Việc kiểm thử động bằng **OWASP ZAP** hoặc các bài kiểm thử API bổ sung chỉ đánh giá những đường đi có thể tiếp cận trên ứng dụng đang chạy; kết quả không thay thế việc review source và cấu hình parser.

**Sau bài này, bạn có thể:**

- Phân biệt rủi ro giải tuần tự hóa object với rủi ro XML external entity, dù cả hai đều nhận dữ liệu từ phía không tin cậy.
- Nhận diện các Java/Spring API cần rà soát: `ObjectInputStream`, `XMLDecoder`, thư viện deserialization, Jackson polymorphism, JAXP DOM/SAX/StAX, JAXB và các XML converter.
- Lần theo luồng **nguồn dữ liệu → chuyển đổi/giải mã → API nhạy cảm → tác động**, có tính đến wrapper, filter và cấu hình runtime.
- Đề xuất sửa lỗi bằng cách bỏ định dạng không an toàn khi có thể, giới hạn kiểu dữ liệu, tắt DTD/external entity, hạn chế tài nguyên và kiểm thử lại.
- Tạo ca kiểm thử hồi quy và đặt quality gate trong CI/CD dựa trên bằng chứng thay vì chỉ đếm cảnh báo.

> **Giả định:** Các ví dụ sử dụng Java hiện đại và Spring Boot theo hướng minh họa. Thuộc tính và tính năng bảo vệ XML phụ thuộc phiên bản JDK, thư viện parser và provider thực tế. Khi provider không hỗ trợ thiết lập bảo vệ bắt buộc, việc xử lý phải **thất bại an toàn (fail closed)** chứ không tiếp tục parse với cấu hình yếu.

## 1. Nhận diện hai lớp rủi ro

| Khía cạnh | Giải tuần tự hóa không an toàn | XML parser không an toàn / XXE |
|---|---|---|
| Đầu vào | Dữ liệu nhị phân của Java, object graph, payload có kiểu động, XML đối tượng | XML chứa DTD/entity, external schema, stylesheet, XInclude hoặc tham chiếu tài nguyên ngoài |
| Điểm nhạy cảm | API dựng object, class resolution, callback/hook trong quá trình deserialize | Parser hoặc transformer cho phép truy cập tài nguyên ngoài và mở rộng entity |
| Tác động có thể xảy ra | Thực thi hành vi ngoài dự kiến qua gadget có trong classpath, DoS, thay đổi trạng thái object, vượt qua giả định về kiểu | Đọc tệp nội bộ, SSRF, rò rỉ dữ liệu hoặc DoS do entity expansion, tùy môi trường |
| Điều kiện quan trọng | Attacker có điều khiển bytes/type metadata không? Classpath và bộ lọc cho phép những loại object nào? | DTD/external entity có được phép không? Parser có truy cập filesystem/network không? |
| Dấu hiệu SAST | `ObjectInputStream.readObject()`, `XMLDecoder.readObject()`, API deserialize khác, polymorphic typing thiếu giới hạn | `DocumentBuilderFactory`, `SAXParserFactory`, `XMLInputFactory`, `SchemaFactory`, `TransformerFactory` thiếu thiết lập an toàn hoặc bật external entities |
| Cách giảm rủi ro | Không nhận Java native serialization từ bên ngoài; dùng DTO/schema rõ ràng; giới hạn kiểu, validate dữ liệu | Vô hiệu hóa DTD/entity và truy cập ngoài khi không cần; chỉ allowlist resource đáng tin nếu thật sự cần |
| CWE tham khảo | **CWE-502** | **CWE-611**; với một số dạng mở rộng entity còn liên quan **CWE-776** |

**Không được đánh đồng:** XML là một định dạng dữ liệu có thể được xử lý an toàn nếu parser được cấu hình phù hợp. JSON cũng không tự động an toàn khi ứng dụng cho phép client tự chọn class để khởi tạo. Rủi ro phụ thuộc vào **cơ chế tạo object, quyền của parser và nguồn dữ liệu**.

### Mô hình luồng dữ liệu

```mermaid
flowchart TD
    A["Client / file upload / queue / webhook"] --> B{"Định dạng nhận?"}
    B -->|Java serialized bytes / type metadata| C["ObjectInputStream / XMLDecoder / polymorphic mapper"]
    B -->|XML| D["DOM / SAX / StAX / JAXB / transform"]
    C --> E{"Giới hạn kiểu + ranh giới tin cậy?"}
    D --> F{"DTD, entity, external access bị chặn?"}
    E -->|Không| G["Nguy cơ khởi tạo object / gadget / DoS"]
    F -->|Không| H["Nguy cơ XXE / SSRF / entity expansion"]
    E -->|Có kiểm chứng| I["Validate DTO + kiểm thử hồi quy"]
    F -->|Có kiểm chứng| I
```

## 2. Xác định nguồn dữ liệu và đường đi trong Spring

Một scanner có thể chỉ báo tại lệnh `readObject()` hoặc `parse()`. Người đánh giá phải nối được lệnh đó với nơi dữ liệu **đến từ**, cách nó được **biến đổi**, và các **kiểm soát** đang áp dụng.

| Source thường gặp | Ví dụ Spring/Java | Câu hỏi kiểm chứng |
|---|---|---|
| HTTP body | `@RequestBody`, `HttpServletRequest.getInputStream()` | Content type nào được nhận? Ai xác thực? Body có thể do client bất kỳ điều khiển không? |
| Tệp upload | `MultipartFile.getInputStream()` | Có giới hạn kích thước, định dạng và người upload không? Có parse trực tiếp tệp hay không? |
| Event/message | Kafka/RabbitMQ consumer, webhook handler | Producer có đáng tin? Có khả năng giả mạo/sửa dữ liệu hay không? |
| Dữ liệu lưu trữ | Blob trong DB, object storage, cache | Dữ liệu do ai từng ghi? Nơi lưu trữ có trở thành nguồn không tin cậy khi đọc lại không? |
| Tệp cấu hình | XML import, batch file, tài liệu đối tác | Có người ngoài hoặc hệ thống khác thay nội dung được không? |
| API nội bộ | Service gọi `XmlHelper.parse` hoặc `BinaryDecoder.decode` | Wrapper đang ẩn parser gì? Có cơ chế bảo vệ bên trong hay không? |

**Lưu ý về trust boundary:** Dữ liệu từ queue nội bộ hoặc database không đương nhiên an toàn. Nếu client có thể ghi dữ liệu vào một nguồn rồi chờ worker đọc lại, đây vẫn là đường đi từ nguồn không tin cậy đến API nhạy cảm (*second-order*). Ngược lại, một API deserialize chỉ đọc bytes do chính server tạo và bảo vệ tính toàn vẹn có thể có mức rủi ro khác. Cần ghi lại bằng chứng, không tự đóng cảnh báo chỉ dựa vào tên hệ thống là “internal”.

Ở Spring Boot, serialization/deserialization còn có thể xảy ra trong **HTTP message converter**, framework mapping, thư viện SDK, cache hoặc session storage. Chỉ tìm `new ObjectInputStream` trong controller có thể bỏ sót đường đi nằm trong tầng phụ thuộc hay wrapper.

## 3. Giải tuần tự hóa native Java: nhận diện và xác minh

### Mã cần cảnh báo

Một endpoint chấp nhận bytes từ HTTP rồi dựng Java object:

```java
@RestController
class ImportController {
    @PostMapping(
        path = "/api/import/object",
        consumes = "application/octet-stream"
    )
    public ResponseEntity<String> importObject(HttpServletRequest request)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream in =
                     new ObjectInputStream(request.getInputStream())) {
            Object value = in.readObject();  // ĐIỂM CẦN RÀ SOÁT
            return ResponseEntity.ok(value.getClass().getSimpleName());
        }
    }
}
```

Đây là **ví dụ không an toàn**, không dùng để triển khai. Dữ liệu từ `request.getInputStream()` đến trực tiếp `ObjectInputStream.readObject()`. Java native deserialization có thể khôi phục một object graph chứa nhiều lớp; quá trình này không tương đương với “chỉ tạo một DTO”. Một số class có hành vi được kích hoạt trong quá trình khôi phục; việc có bị khai thác hay không còn phụ thuộc vào **classpath, bộ lọc và cấu hình thực tế**.

Các API/thao tác cần tìm trong mã:

- `new ObjectInputStream(...)`, `readObject()`, `readUnshared()` và nơi cung cấp input stream.
- `java.beans.XMLDecoder.readObject()`, vốn giải mã object từ XML theo cơ chế riêng và có thể gây hành vi nguy hiểm khi dữ liệu bị điều khiển.
- Helper như `org.springframework.util.SerializationUtils.deserialize(...)` hoặc `org.apache.commons.lang3.SerializationUtils.deserialize(...)`; xác nhận tên thư viện và phiên bản đang dùng.
- API tự viết như `CacheCodec.restore(bytes)` hoặc `ImportService.fromBinary(...)` gọi một trong các hàm nhạy cảm bên trong.
- Một số thư viện cung cấp **type metadata** từ payload để chọn class; cần đánh giá như phần tiếp theo, không mặc định mọi JSON đều dẫn đến native Java deserialization.

**Điểm đáng chú ý:** Bản thân lời gọi `readObject()` là **điểm rà soát**, không đủ một mình để kết luận CWE-502. Muốn xác minh cần xem nguồn bytes, class cho phép, bộ lọc object, độ sâu/size, quyền của tiến trình và khả năng reachability.

### Cách xử lý ưu tiên: dùng dữ liệu có schema và kiểu cố định

Đối với API bên ngoài, nên tránh Java native serialization; dùng JSON với DTO cụ thể, giới hạn dữ liệu và xác thực ở server:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record ImportRequest(
    @NotBlank String name,
    @Size(max = 30) String description
) {}

@RestController
class SafeImportController {
    @PostMapping(
        path = "/api/import",
        consumes = "application/json"
    )
    public ResponseEntity<Void> importData(
            @Valid @RequestBody ImportRequest input) {
        // Chuyển DTO đã được validate sang logic nghiệp vụ có kiểm soát.
        // Kiểm tra thêm quyền thực hiện import trước khi lưu.
        return ResponseEntity.noContent().build();
    }
}
```

Đây là ví dụ cho Spring 6+/Boot 3+ sử dụng namespace `jakarta.validation`; dự án cũ có thể dùng namespace khác. Bean Validation không thay thế **authorization**, giới hạn toàn bộ request size hoặc việc kiểm soát sink ở bước tiếp theo. DTO dạng record giúp giới hạn schema, nhưng cần tránh cấu hình mapper tùy ý chọn class từ payload.

**Nếu buộc phải duy trì native serialization** trong một hệ thống legacy, xem xét `ObjectInputFilter` với allowlist kiểu rất hẹp, giới hạn độ sâu/số tham chiếu/kích thước, kiểm soát nguồn bytes và giảm quyền của tiến trình. Bộ lọc chỉ là **lớp giảm thiểu**, không phải lý do để cho phép dữ liệu không tin cậy tùy ý tạo object. Kiểm tra filter được áp dụng **trước khi** gọi `readObject()`, và thử bằng các object hợp lệ/bất hợp lệ; không để exception filter bị bỏ qua hoặc tự khôi phục luồng deserialize không có filter.

### Jackson: khi JSON chuyển thành rủi ro chọn class tùy ý

Spring MVC thường dùng Jackson để map JSON sang DTO. Cấu hình mặc định khi map sang **kiểu cụ thể** không đồng nghĩa với Java native serialization. Điểm cần chú ý là **polymorphic type handling** khi class được chọn dựa trên metadata từ phía client, đặc biệt khi cho phép phân giải nhiều class ngoài ý muốn.

Ví dụ cần review kỹ:

```java
// MÃ CẦN RÀ SOÁT: không dùng với JSON không tin cậy.
ObjectMapper mapper = new ObjectMapper();
mapper.activateDefaultTyping(
    permissiveTypeValidator, // Giả định validator cho phép class quá rộng.
    ObjectMapper.DefaultTyping.NON_FINAL
);
Object data = mapper.readValue(untrustedJson, Object.class);
```

Ví dụ thể hiện một **cấu hình quá rộng**: rủi ro thực tế còn tùy validator, base type, classpath, chính sách type và phiên bản Jackson. Không suy luận rằng cứ có `@JsonTypeInfo` hoặc polymorphism là luôn có khai thác.

Biện pháp phù hợp là **map vào DTO cụ thể**, chỉ cho phép các subtype thật sự cần thiết, tránh `Id.CLASS`/`Id.MINIMAL_CLASS` từ client không tin cậy nếu làm phát sinh khả năng chọn class tùy ý; nếu phải dùng polymorphism, ưu tiên định danh logic có allowlist subtype rõ ràng và kiểm chứng cấu hình mapper. Việc khai báo `PolymorphicTypeValidator` chỉ có ích khi policy thực sự chặt chẽ.

## 4. XML: XXE xuất hiện ở những API nào?

XML có cơ chế **Document Type Definition (DTD)** và **entity**; tùy cấu hình, parser có thể mở tài nguyên ngoài trên filesystem hoặc network. Nếu XML do bên ngoài điều khiển, điều đó có thể tạo điều kiện cho XXE. Một số parser cũng có nguy cơ tiêu thụ tài nguyên lớn do mở rộng entity hoặc cấu trúc XML phức tạp.

Ví dụ Spring nhận XML qua endpoint:

```java
@PostMapping(
    path = "/api/import/xml",
    consumes = "application/xml"
)
public ResponseEntity<String> importXml(HttpServletRequest request)
        throws Exception {
    DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
    DocumentBuilder builder = factory.newDocumentBuilder();
    Document document = builder.parse(request.getInputStream());
    return ResponseEntity.ok(document.getDocumentElement().getTagName());
}
```

Đây là **mã phải được kiểm tra** vì không thiết lập chính sách DTD/external access. Không thể kết luận trạng thái an toàn chỉ từ tên API: behavior mặc định khác nhau theo parser provider, version và cấu hình hệ thống. Tuy nhiên, từ quan điểm thiết kế bảo mật, endpoint nhận XML không tin cậy phải chủ động xác định **DTD và truy cập bên ngoài có bị vô hiệu hóa hay chưa**.

### Danh mục Java XML API cần rà soát

| API/nhóm | Cách XML đi vào | Phần cần kiểm tra |
|---|---|---|
| `DocumentBuilderFactory` / `DocumentBuilder` | `parse(InputStream/File/...)` | DOCTYPE, external general/parameter entities, external DTD, XInclude, access controls |
| `SAXParserFactory` / `SAXParser` / `XMLReader` | `parse(...)`, `parse(InputSource)` | Tính năng DTD/entity trên parser/reader; EntityResolver nếu cần |
| `XMLInputFactory` / `XMLStreamReader` (StAX) | `createXMLStreamReader(...)` | `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES` và external access theo provider |
| `Unmarshaller` (JAXB/Jakarta XML Binding) | `unmarshal(InputStream, Source, ...)` | XML parser/Source **thực tế** cung cấp cho unmarshaller; không giả định JAXB tự chặn XXE |
| `SAXTransformerFactory` / `TransformerFactory` | XSLT/transform | External stylesheet, document() và cơ chế import/include |
| `SchemaFactory` / `Validator` | XSD validation | Schema import/include, external schema/DTD |
| `XMLDecoder` | XML thành Java object | Nguy cơ giải tuần tự hóa object; không giải quyết chỉ bằng việc khóa DTD |
| Spring XML converter/OXM | HTTP body vào object | Parser mà converter hoặc thư viện mapping sử dụng, cấu hình nguồn XML |

**Không chỉ tìm chữ `parse`.** `Unmarshaller.unmarshal` hoặc `Transformer.transform` có thể gọi parser ở tầng dưới. Một thư viện chuyển đổi XML thành DTO có thể tạo XML parser nội bộ; review source/config và version thư viện để xác định. Với `SchemaFactory` hoặc XSLT, tắt external general entities ở một DOM parser khác không tự bảo vệ toàn bộ pipeline xử lý schema/stylesheet.

## 5. Cấu hình DOM parser an toàn cho XML không cần DTD

Nếu nghiệp vụ **không cần DTD**, cách đơn giản nhất là **từ chối DOCTYPE**, hạn chế external access và tắt XInclude. Ví dụ:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

final class SecureXml {
    private SecureXml() {}

    static Document parse(InputStream xml) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();

        // Từ chối mọi DOCTYPE, kể cả DTD nội bộ.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);

        // Các cờ bổ trợ, hữu ích khi provider hỗ trợ JAXP/Xerces features.
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd", false);

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(xml);
    }
}
```

**Cách đọc các biện pháp:**

- `disallow-doctype-decl` trực tiếp từ chối DOCTYPE; nếu không cần DTD thì đây là chính sách rõ nhất.
- Hai cờ `external-general-entities` và `external-parameter-entities` cùng `load-external-dtd` nhằm ngăn nạp entity/DTD bên ngoài khi provider hỗ trợ.
- `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` với chuỗi rỗng giới hạn giao thức truy cập tài nguyên bên ngoài đối với các API JAXP áp dụng.
- `FEATURE_SECURE_PROCESSING` hỗ trợ giới hạn tài nguyên và hành vi bảo mật nhất định, nhưng **không thay thế** việc vô hiệu hóa DTD và external access.
- `setXIncludeAware(false)`, `setExpandEntityReferences(false)` là các biện pháp bổ trợ; chỉ đặt `setExpandEntityReferences(false)` **không đủ để chặn XXE**.

**Fail closed:** Tùy JAXP provider, thao tác `setFeature`/`setAttribute` có thể ném exception nếu không hỗ trợ. Ví dụ cố ý không nuốt exception. Nếu ứng dụng bắt lỗi rồi âm thầm tiếp tục với factory mặc định, chính sách bảo mật bị vô hiệu. Cần chọn parser/provider tương thích và có ca kiểm thử xác nhận các cờ thực sự có hiệu lực.

Giới hạn kích thước request, số lượng node, độ sâu XML và thời gian xử lý vẫn cần được tính riêng để giảm DoS. Không nạp tài liệu XML không tin cậy từ production data vào tool test mà không có phạm vi cho phép.

### Khi XML **cần** một phần DTD hoặc schema

Không thể tắt mọi chức năng nếu có yêu cầu nghiệp vụ dựa trên DTD/schema. Khi đó cần thiết kế **allowlist tài nguyên tin cậy**, sử dụng catalog/resolver được kiểm soát, khóa truy cập mạng tùy ý và giới hạn tài nguyên. Phải kiểm chứng từng parser, schema validator và transformer riêng; một EntityResolver trả dữ liệu an toàn chỉ giúp nếu tất cả đường truy cập tài nguyên liên quan đều đi qua resolver đó.

Để tránh SSRF, không nên chỉ lọc URL bằng chuỗi ký tự đơn giản. Quyền truy cập mạng/file của tiến trình và các chính sách egress là lớp bảo vệ bổ sung cho việc cấu hình parser.

## 6. StAX, JAXB và converter: bảo vệ đúng tầng

Nếu ứng dụng sử dụng **StAX**, các thuộc tính để tắt DTD và external entities không giống DOM:

```java
import java.io.InputStream;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamReader;

public static XMLStreamReader openXml(InputStream input) throws Exception {
    XMLInputFactory factory = XMLInputFactory.newFactory();
    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
    return factory.createXMLStreamReader(input);
}
```

Đây là ví dụ tối thiểu cho **JAXP StAX**: tính năng/thuộc tính và behavior khác nhau giữa các provider. Cần bổ sung chính sách external access của provider/JDK khi hỗ trợ, kiểm tra cấu hình bằng các fixture và quản lý vòng đời/đóng `XMLStreamReader`, `InputStream`. Nếu đặt thuộc tính không được hỗ trợ và code bỏ qua lỗi, không được xem parser đã được bảo vệ.

Với **JAXB**, cung cấp một `XMLStreamReader` hoặc `SAXSource` đã được tạo từ parser an toàn cho `Unmarshaller` khi API hỗ trợ, thay vì mặc nhiên tin rằng `unmarshal(InputStream)` tự áp dụng các cờ bạn vừa đặt ở **một factory khác**. Ví dụ luồng hợp lý:

```java
// Ý tưởng sử dụng: tạo JAXBContext/Unmarshaller cho DTO cố định,
// dùng XMLStreamReader đã cấu hình an toàn rồi truyền reader vào unmarshal.
try (InputStream input = upload.getInputStream()) {
    XMLStreamReader reader = openXml(input);
    try {
        // Với JAXB phù hợp, có thể dùng overload unmarshal(XMLStreamReader).
        Object result = unmarshaller.unmarshal(reader);
        // Kiểm tra kiểu DTO mong đợi và validate dữ liệu nghiệp vụ.
    } finally {
        reader.close();
    }
}
```

Các biến `upload` và `unmarshaller` trong ví dụ giả định đã được khai báo đúng kiểu ở ứng dụng. Không dùng overload trên cho mọi provider mà chưa thử nghiệm. Nếu JAXB xử lý một `Source` có parser mặc định riêng hoặc converter của Spring tự tạo parser, phải kiểm tra **đường parser thực tế** chứ không chỉ một đoạn code cấu hình bên ngoài.

**XSLT và XSD:** `TransformerFactory`, `SchemaFactory` và `Validator` cần được cấu hình các giới hạn tài nguyên bên ngoài tương ứng (ví dụ các thuộc tính `XMLConstants.ACCESS_EXTERNAL_DTD`, `XMLConstants.ACCESS_EXTERNAL_STYLESHEET`, `XMLConstants.ACCESS_EXTERNAL_SCHEMA` ở những factory hỗ trợ). Chúng xử lý các cơ chế nhập tài nguyên khác với entity thông thường. Đừng suy diễn rằng khóa `DocumentBuilderFactory` sẽ khóa luôn schema import hay XSLT document() của một factory khác.

## 7. Nhận diện bằng SAST: Semgrep và CodeQL

### Tạo inventory trước khi kết luận

Gợi ý tên API để tìm theo mã nguồn và phân tích thủ công:

| Nhóm | Dấu hiệu tìm | Phải xác minh |
|---|---|---|
| Native deserialization | `ObjectInputStream`, `readObject`, `readUnshared` | Bytes đến từ đâu? Có filter, allowlist class, giới hạn tài nguyên không? |
| Deserialization helper | `SerializationUtils.deserialize`, `XMLDecoder` | Helper dùng implementation gì? Có thể nhận payload không tin cậy không? |
| Jackson polymorphism | `activateDefaultTyping`, `@JsonTypeInfo`, `PolymorphicTypeValidator` | Client có chọn type quá rộng không? Base type, validator và subtype nào được phép? |
| DOM/SAX | `DocumentBuilderFactory`, `SAXParserFactory`, `XMLReader` | Parser có cho DTD/entity ngoài không? Cờ nào được đặt trước parse? |
| StAX | `XMLInputFactory`, `createXMLStreamReader` | DTD và external entity properties, provider, XML từ nguồn nào? |
| XML mapping/transform | `Unmarshaller`, `TransformerFactory`, `SchemaFactory` | Mỗi tầng có cấu hình external access riêng không? |

Đừng xem kết quả tìm kiếm tên API là bằng chứng đã có lỗ hổng. SAST có thể đưa ra **ứng viên cần kiểm tra**, còn việc xác minh phụ thuộc vào luồng dữ liệu, cấu hình, classpath, parser provider và đường gọi thực tế.

### Ví dụ Semgrep: rule đơn giản để rà soát lời gọi nhạy cảm

Quy tắc sau minh họa cách tìm **nơi tạo ObjectInputStream** và **nơi bật rõ ràng external general entities**:

```yaml
rules:
  - id: java-native-deserialization-entrypoint-review
    languages: [java]
    severity: WARNING
    message: Rà soát nguồn dữ liệu và ObjectInputFilter trước khi deserializing.
    pattern: new ObjectInputStream(...)

  - id: java-xml-external-general-entities-enabled
    languages: [java]
    severity: ERROR
    message: External general entities đang được bật; xác minh XXE.
    pattern: $FACTORY.setFeature("http://xml.org/sax/features/external-general-entities", true)
```

Nếu lưu cấu hình vào `rules/java-serialization-xml.yml` trong repo bài thực hành, lệnh thử có thể là:

```bash
semgrep scan --config rules/java-serialization-xml.yml --json --output sast-java.json .
```

**Giới hạn có chủ ý của rule:**

- Rule đầu tiên phát hiện **kết cấu API**, không chứng minh bytes không tin cậy đến `readObject`. Nó có thể báo các trường hợp native serialization nội bộ được giới hạn hợp lý; cần triage.
- Rule thứ hai tìm trường hợp **bật external general entities bằng literal true**. Nó không tìm tất cả parser thiếu cấu hình, XML reader khác, giá trị true được tính động, hay code tạo factory qua wrapper. Sự vắng mặt của alert **không chứng minh XXE đã bị chặn**.
- Để tăng độ chính xác, mở rộng thành rule taint/source-to-sink phù hợp engine: xác định HTTP/queue input là source, `readObject` hoặc XML parser nhạy cảm là sink, cùng các wrapper và điều kiện cấu hình. Không tự tuyên bố một rule mẫu có thể truy vết tất cả đường liên file.
- Mỗi lần thêm pattern loại trừ parser an toàn phải có **test âm tính**; không tạo pattern suppression chung cho mọi phương thức `setFeature`.

### CodeQL giúp phân tích sâu hơn ở đâu?

CodeQL có thể khai thác thông tin kiểu dữ liệu, call graph và luồng dữ liệu trong database Java/Kotlin để tìm các đường đi đáng ngờ mà tìm chuỗi ký tự bỏ sót, **nếu query và model của thư viện hỗ trợ**. Khi đọc báo cáo:

1. Xem query ID/CWE, file/dòng, loại API được chỉ ra và **code flow** nếu query cung cấp.
2. Xác định input có thực sự đến từ HTTP, queue, storage hay nguồn client điều khiển.
3. Kiểm tra wrapper như `XmlImportService.parse` hoặc `LegacyBinaryCodec.decode` có được model không.
4. Đọc cấu hình filter/parser trước điểm deserialize/parse, cùng provider và version triển khai.
5. Nếu flow thiếu, xem source scope/database extraction, generated code, build profile và mô hình framework; **không coi 0 finding là an toàn**.

Sử dụng query suite về bảo mật phù hợp với CodeQL version/ngôn ngữ của dự án. Tên query ID, query pack và mức hỗ trợ có thể thay đổi theo phiên bản; không nên gắn chặt chính sách vào một ID chưa xác minh. Với Java/Spring có build nhiều module, cần bảo đảm database thực sự chứa lớp controller, XML helper và thư viện nội bộ đang đánh giá.

**Khi nguồn cảnh báo mâu thuẫn:** Semgrep tìm `ObjectInputStream` nhưng CodeQL không cảnh báo có thể do thiếu source-to-sink trong rule/query; cũng có thể vì bytes chỉ đến từ nguồn an toàn. Phải đọc implementation và kiểm thử. Ngược lại, CodeQL có thể thấy flow đi qua helper mà rule Semgrep theo pattern đơn giản bỏ qua; đây là lý do kết hợp nhiều loại phân tích.

## 8. Quy trình xác minh cảnh báo và phân biệt false positive

Một kết quả SAST nên được chuyển thành bản ghi có các thông tin:

| Trường | Ví dụ |
|---|---|
| Định danh | Rule/query ID, CWE-502 hoặc CWE-611 |
| Vị trí | `XmlImportService.java:84`, `LegacyCodec.java:51` |
| Nguồn dữ liệu | HTTP body upload của user, file được tạo từ ứng dụng, message queue |
| Điểm nhạy cảm | `ObjectInputStream.readObject`, `DocumentBuilder.parse` |
| Kiểm soát | ObjectInputFilter, DTO allowlist, disallow DOCTYPE, external access settings |
| Runtime | JDK, Spring, Jackson/JAXB/parser provider và phiên bản liên quan |
| Bằng chứng | Code flow, log parser, kiểm thử hồi quy, kết quả runtime staging |
| Phân loại | Confirmed / Needs verification / False positive / Accepted risk |
| Hành động | Sửa code, cập nhật rule/model, regression test, người phụ trách |

### Tình huống 1: cảnh báo Java native serialization

- **Đáng ngờ:** request body vào `ObjectInputStream.readObject()` không filter; cần ưu tiên đánh giá ảnh hưởng.
- **Chưa thể kết luận:** `readObject` chỉ đọc từ cache nội bộ; phải kiểm tra người có thể ghi cache và có cơ chế bảo vệ tính toàn vẹn không.
- **Có biện pháp giảm thiểu:** filter chặn mọi class ngoài allowlist, nhưng vẫn cần xem class được cho phép, graph limit, nguồn bytes và lỗ hổng trong dependency.
- **Sửa tận gốc:** khi có thể, thay bằng DTO cố định và tắt endpoint nhận Java serialized bytes; viết test khẳng định content type cũ không được chấp nhận.

### Tình huống 2: cảnh báo XXE ở DOM parser

- **Đáng ngờ:** XML upload đến `builder.parse`, DOCTYPE được phép và có khả năng mở external entity.
- **False positive có thể xảy ra:** factory được cấu hình đúng trước khi tạo parser trong một helper mà rule không hiểu; phải xác minh thiết lập đúng instance, provider và path thực.
- **Vẫn rủi ro:** code bắt lỗi `setFeature` rồi chạy tiếp; parser chỉ tắt general entities nhưng còn external parameter entities hoặc schema fetch; cần xem toàn bộ pipeline.
- **Sửa:** cấu hình đầy đủ cho đúng parser hoặc dùng thư viện/API không yêu cầu DTD; test từ chối DOCTYPE và kiểm soát external access.

### Khi nào không được đóng cảnh báo?

**DAST không báo lỗi** có thể vì ZAP không chạm endpoint, thiếu quyền đăng nhập, không gửi đúng content type hoặc không kiểm tra định dạng có rủi ro. **SAST không có finding** có thể vì rule chưa biết wrapper, generated code bị bỏ qua, parser được cấu hình qua thư viện ngoài hoặc CodeQL database không chứa target. Hai sự im lặng không cộng lại thành bằng chứng an toàn.

Với cảnh báo chưa đủ thông tin, dùng nhãn **Needs verification** và ghi rõ điều kiện cần kiểm tra; **không** đổi thành false positive chỉ để bỏ quality gate. Rủi ro được chấp nhận phải có người phê duyệt, lý do và thời hạn riêng.

## 9. Viết kiểm thử hồi quy cho cấu hình XML và đường deserialize

### Kiểm thử từ chối DOCTYPE cho DOM

Một tài liệu XML có DTD nội bộ nhỏ, hoàn toàn nằm trong test, đủ để xác nhận chính sách “không nhận DOCTYPE”:

```xml
<?xml version="1.0"?>
<!DOCTYPE root [
  <!ENTITY greeting "hello">
]>
<root>&greeting;</root>
```

JUnit 5 test dưới đây không truy cập file hoặc mạng ngoài:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.xml.sax.SAXException;

class SecureXmlTest {
    @Test
    void rejectsDoctype() {
        String xml = """
            <?xml version="1.0"?>
            <!DOCTYPE root [<!ENTITY greeting "hello">]>
            <root>&greeting;</root>
            """;

        assertThrows(SAXException.class, () -> {
            try (var input = new ByteArrayInputStream(
                    xml.getBytes(StandardCharsets.UTF_8))) {
                SecureXml.parse(input);
            }
        });
    }
}
```

Khi provider từ chối DOCTYPE, `SecureXml.parse` phải thất bại thay vì mở rộng entity. Test này xác nhận **một chính sách cụ thể**; không thay thế kiểm thử riêng cho StAX, JAXB, schema, XSLT hoặc resource limits nếu ứng dụng dùng những API đó. Với tài liệu XML thông thường không có DTD, nên có test **cho phép parse** để tránh việc sửa bảo mật làm hỏng chức năng hợp lệ.

### Kiểm thử không nhận native Java serialization từ client

Nếu endpoint legacy đã được thay bằng JSON DTO, nên viết integration test HTTP:

| Tình huống | Input | Kết quả kỳ vọng |
|---|---|---|
| API JSON hợp lệ | Body JSON đúng schema, user có quyền | 2xx theo hợp đồng API; chỉ trường cho phép được xử lý |
| Sai schema | JSON thiếu trường bắt buộc / giá trị quá dài | 4xx; không tạo dữ liệu |
| Định dạng native Java cũ | Content type nhị phân/tệp serialized ở endpoint mới | 415 nếu không hỗ trợ media type; không gọi deserialize |
| Không đủ quyền | JSON hợp lệ nhưng user không có quyền import | 403/404 theo chính sách; không có side effect |
| Quá kích thước | Body vượt giới hạn đã cấu hình | 413 hoặc mã lỗi phù hợp; không xử lý thêm |

Không cần tạo gadget hoặc payload khai thác để chứng minh endpoint mới đã chặn định dạng không được hỗ trợ. Nếu hệ thống legacy buộc nhận Java serialization, tạo test riêng cho **filter allowlist**, kích thước và object graph; chỉ chạy trên môi trường cô lập, với fixture do nhóm kiểm soát và không sử dụng object thực thi hành vi nguy hiểm.

### DAST / ZAP nên làm gì?

Trong môi trường staging có quyền kiểm thử, ZAP có thể:

- Ghi lại HTTP request/response, xác nhận endpoint XML có thực sự được gọi và chỉ nhận content type dự kiến.
- Kiểm tra xử lý payload XML **vô hại** có DOCTYPE để đánh giá ứng dụng từ chối đúng cách.
- Quan sát phản hồi của API khi gửi định dạng không được hỗ trợ, dữ liệu quá dài hoặc quyền truy cập không hợp lệ.
- Hỗ trợ active/passive scan trong phạm vi được cho phép, nhưng **không phụ thuộc chỉ vào alert của ZAP** để đánh giá Java native deserialization hoặc toàn bộ cơ chế XXE.

Không chạy kỹ thuật có khả năng truy cập file nội bộ hay mạng ngoài trên môi trường không được phép. Các phép kiểm thử có tác động cần diễn ra trên staging cô lập với dữ liệu giả, giới hạn request và khả năng quan sát log an toàn.

## 10. Đưa phép kiểm tra vào CI/CD

Một pipeline hợp lý kết hợp **SAST tĩnh sớm**, **kiểm thử parser và DTO** sau build, rồi **DAST trên ứng dụng chạy**:

```mermaid
flowchart LR
    A["PR thay mã Java/Spring"] --> B["Semgrep: rule API nhạy cảm"]
    B --> C["CodeQL: source-to-sink (nếu hỗ trợ)"]
    C --> D["Build + JUnit regression"]
    D --> E["Deploy staging cô lập"]
    E --> F["ZAP + API tests hợp lệ"]
    F --> G{"Đạt chính sách?"}
    G -->|Không| H["Sửa parser/DTO, test lại"]
    H --> B
    G -->|Có| I["Phê duyệt release"]
```

**Lượt SAST ở pull request:** quét Java controller, message consumers, XML helpers, serialization wrappers. Thu thập rule ID, path, line, commit SHA, version scanner và danh sách file đã được phân tích. Dùng rule dễ xác minh cho **cấu hình XML bật external entity**; dùng rule “review” cho các API có khả năng hợp lệ tùy ngữ cảnh. Với CodeQL, xác minh database không bỏ module chứa parser.

**Build và unit/integration tests:** chạy JUnit test khẳng định DOM/StAX/JAXB dùng trong dự án chặn DTD và không truy cập nguồn ngoài; test endpoint nhận đúng content type/DTO; test authorization và kích thước request. Đảm bảo parser provider trên runner không khác quá xa môi trường chạy thực tế, và có kiểm tra trên chính cấu hình production nếu môi trường khác nhau.

**DAST sau khi deploy staging:** dùng ZAP/quy trình API để quan sát hành vi thực tế và kiểm tra những endpoint có thể tiếp cận. Phải có tài khoản/route inventory, dữ liệu giả, phạm vi an toàn. Scanner không tự chứng minh mọi gadget, provider hay đường đi deserialize đã được kiểm tra.

### Chính sách quality gate gợi ý

| Tình huống | Hành động |
|---|---|
| Rule xác nhận bật external entities trên parser nhận input bên ngoài | Ưu tiên sửa; chặn promote theo chính sách rủi ro |
| Java native deserialization từ request do client điều khiển, chưa có filter/chính sách | Triage khẩn, tạo bản sửa chuyển sang DTO hoặc cơ chế giảm thiểu đã kiểm chứng |
| Chỉ phát hiện `ObjectInputStream` trong mã nội bộ | Review nguồn bytes/filter; chưa kết luận lỗ hổng khi chưa có bằng chứng |
| Unit test parser fail hoặc provider không hỗ trợ cờ bảo mật cần thiết | Fail kiểm tra; không tiếp tục parse với default yếu |
| Semgrep/CodeQL không chạy thành công, database thiếu target hoặc report không hợp lệ | Ghi trạng thái quét lỗi/thiếu coverage; không coi là 0 finding |
| Kết quả đã xác minh nhưng cần ngoại lệ ngắn hạn | Ghi người chịu trách nhiệm, biện pháp bù, điều kiện phê duyệt và ngày hết hạn |

Các cảnh báo sai nên được xử lý bằng **tinh chỉnh rule, model wrapper hoặc suppression hẹp có giải thích**. Không nên bỏ qua toàn bộ loại cảnh báo “XML parser” chỉ vì có một vài false positive. Đo **tỷ lệ phát hiện đã xác minh, độ bao phủ source-to-sink, số parser có test bảo mật, tuổi tồn đọng và lỗi tái phát** thay vì chỉ đếm alert.

## 11. Bài thực hành: kiểm tra dịch vụ nhập cấu hình

**Bối cảnh:** Một dịch vụ Spring cho phép người dùng nhập hồ sơ bằng XML; dự án cũ còn có API nhận bản cấu hình nhị phân. Source có controller, helper `XmlProfileParser`, `BinaryProfileCodec` và thư viện JSON. Bạn được cấp repository và staging thử nghiệm; chỉ sử dụng dữ liệu giả.

1. **Lập inventory:** liệt kê mọi endpoint/consumer chấp nhận XML, binary object, JSON polymorphic và các wrapper liên quan. Ghi source, content type, quyền thực thi và dữ liệu có thể do client điều khiển.
2. **Chạy SAST:** quét với Semgrep rule mẫu và CodeQL configuration phù hợp (nếu có); ghi rule ID, file/dòng, code flow và trạng thái scan. Một cảnh báo `new ObjectInputStream` cần được đọc đến chỗ `readObject` và nguồn bytes.
3. **Rà soát XML:** tìm parser thật bên trong `XmlProfileParser`. Xác định có bật DTD, external entity, XInclude, schema import hoặc XSLT; provider/version nào áp dụng cờ. Nếu thiếu, sửa tại đúng factory/parser thực tế.
4. **Rà soát object:** nếu nhận native serialization từ client, thiết kế chuyển đổi sang DTO JSON schema cố định. Nếu chưa thể bỏ, đề xuất giới hạn class graph và input để giảm thiểu, có kế hoạch loại bỏ endpoint.
5. **Viết test:** DOM từ chối DOCTYPE nhỏ; XML thường vẫn parse đúng; endpoint mới từ chối content type nhị phân; input sai schema không tạo dữ liệu. Nếu ứng dụng dùng JAXB/StAX khác DOM, bổ sung test trên parser tương ứng.
6. **Xác minh staging:** gọi các endpoint hợp lệ với role thử nghiệm qua ZAP proxy; dùng tài liệu XML vô hại có DTD và xác nhận ứng dụng từ chối; quan sát trạng thái và log không tiết lộ dữ liệu.
7. **Báo cáo:** tổng hợp finding theo CWE, source, sink, kiểm soát, bản sửa, test regression, phạm vi chưa quét và người xử lý. Gắn kết quả vào pipeline trước release.

### Mẫu ghi nhận một phát hiện

| Trường | Giá trị mẫu |
|---|---|
| Vấn đề | XML parser có thể nạp external entities |
| Nguồn | HTTP file upload `/api/import/xml` |
| Sink | `DocumentBuilder.parse(InputStream)` |
| Nguyên nhân | Factory không cấm DOCTYPE/external access trong đường gọi này |
| Bằng chứng cần xác minh | Cấu hình factory, parser provider, test DOCTYPE, đường request staging |
| Khắc phục | Tắt DTD/external resources, fail closed khi provider không hỗ trợ |
| Hồi quy | JUnit reject DOCTYPE; XML thường parse được |
| Trạng thái | Confirmed sau khi có bằng chứng, hoặc Needs verification nếu thiếu |

### Câu hỏi tự kiểm tra

1. **Spring tự map JSON sang một DTO cụ thể có đồng nghĩa Java native deserialization không?** Không. Cần phân biệt cơ chế object serialization gốc của Java với JSON mapping; vẫn phải đánh giá cấu hình polymorphic nếu client có thể quyết định kiểu.
2. **`ObjectInputStream.readObject()` luôn là lỗ hổng exploitable?** Không. Cần xem nguồn bytes, classpath, allowlist/filter và ngữ cảnh. Nhưng nhận bytes không tin cậy qua HTTP là một dấu hiệu rủi ro nghiêm trọng.
3. **Đặt `setExpandEntityReferences(false)` là đủ chống XXE?** Không. Cần tắt DTD/external entity và giới hạn truy cập ngoài cho đúng parser, kiểm tra bằng test.
4. **Ứng dụng dùng JAXB thay vì DOM. Cấu hình DOM factory ở nơi khác có tự bảo vệ JAXB không?** Không. Phải xác định parser thực tế JAXB sử dụng hoặc cung cấp nguồn XML đã được cấu hình an toàn theo API hỗ trợ.
5. **CodeQL không báo XXE, Semgrep phát hiện `new DocumentBuilderFactory`. Có thể bỏ qua không?** Không. Cần kiểm tra cấu hình parser và source XML; kết quả của một scanner khác không đủ để đóng cảnh báo.
6. **Parser từ chối DOCTYPE nhưng vẫn nhận XML hợp lệ và không dùng schema/stylesheet ngoài. Còn cần test gì?** Kiểm tra giới hạn kích thước/độ sâu, dữ liệu sai định dạng, quyền truy cập và các API XML khác được sử dụng.
7. **Có nên dùng active scan ZAP trên production để chứng minh XXE?** Không tự ý. Dùng môi trường được phép, dữ liệu giả, kịch bản an toàn và kiểm soát tác động.

## 12. Checklist trước khi chốt bài kiểm tra SAST Java/Spring

- [ ] Đã phân biệt native Java deserialization, Jackson polymorphic mapping và XML parsing theo cơ chế thực tế.
- [ ] Đã liệt kê input từ HTTP, upload, queue, cache, DB, webhook và các wrapper có khả năng nhận dữ liệu ngoài.
- [ ] Đã xác định `ObjectInputStream`, `XMLDecoder`, helper deserialize, parser DOM/SAX/StAX, JAXB, XSD/XSLT trong phạm vi.
- [ ] Với Java deserialization, đã xem nguồn bytes, loại object cho phép, bộ lọc, giới hạn graph và phương án thay bằng DTO.
- [ ] Với XML, đã kiểm tra DTD/external entities/external access/XInclude và mọi parser/factory xử lý tài liệu.
- [ ] Cấu hình parser bảo vệ được áp dụng **trước khi** parse và **fail closed** nếu provider không hỗ trợ.
- [ ] Các rule Semgrep/CodeQL có ca test dương tính/âm tính, không coi tìm thấy tên API là lỗ hổng đã xác minh.
- [ ] Có JUnit/API regression tests xác nhận XML hợp lệ hoạt động và DOCTYPE bị từ chối theo chính sách, native binary không đi qua endpoint mới.
- [ ] Có bằng chứng staging/DAST trong phạm vi cho phép, không để công cụ thực hiện tác động ngoài ý muốn.
- [ ] CI phân biệt scanner thất bại, thiếu coverage, finding cần xác minh và lỗi đã được xác nhận; exception có owner và ngày hết hạn.

**Kết luận:** Với Java/Spring, phát hiện giải tuần tự hóa không an toàn và XML parser có rủi ro đòi hỏi hiểu **ranh giới tin cậy, API thực tế và cấu hình bảo vệ**. Semgrep giúp tìm nhanh các điểm đáng rà soát và cấu hình nguy hiểm; CodeQL có thể hỗ trợ truy vết luồng dữ liệu sâu hơn khi query/model phù hợp. Các phát hiện phải được xác minh bằng code, parser provider và kiểm thử hồi quy. Khi kết hợp với DAST trên staging, nhóm có thể giảm cả cảnh báo sai lẫn điểm mù, đồng thời đưa các biện pháp kiểm tra vào CI/CD để ngăn lỗi tái phát.
