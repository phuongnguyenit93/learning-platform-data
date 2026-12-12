# Không serialize XML bằng nối chuỗi

## Mục tiêu

XML là một định dạng có cấu trúc. Dấu ngoặc nhọn, dấu ampersand, dấu nháy, tên phần tử, tên thuộc tính và namespace đều có ý nghĩa đối với XML parser. Khi ứng dụng tạo XML bằng cách nối chuỗi, dữ liệu không tin cậy có thể làm thay đổi cấu trúc tài liệu, tạo thêm phần tử hoặc thuộc tính, phá vỡ tính well-formed, hoặc đưa nội dung vào một ngữ cảnh mà hệ thống phía sau diễn giải sai.

Cách an toàn là xây dựng cây XML hoặc dùng XML writer/serializer chuyên dụng. Ứng dụng cung cấp tên phần tử, tên thuộc tính và giá trị theo các API có cấu trúc; thư viện chịu trách nhiệm escape và serialize đúng cú pháp. Dữ liệu nghiệp vụ vẫn được validate theo schema và quy tắc nghiệp vụ trước khi đưa vào tài liệu.

Bài học này thuộc phạm vi kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Nội dung tập trung vào lý do không nối chuỗi để tạo XML, cách dùng serializer, sự khác nhau giữa text node và attribute value, xử lý namespace và nội dung đặc biệt, cũng như kiểm thử XML đầu ra và bảo vệ parser khi nhận XML từ bên ngoài.

Sau bài học, người học có thể:

1. Giải thích vì sao nối chuỗi XML tạo nguy cơ XML injection và lỗi cấu trúc.
2. Phân biệt XML escaping với serialization và validation.
3. Dùng XML writer, DOM hoặc serializer theo schema thay cho ghép chuỗi.
4. Kiểm soát element name, attribute name, namespace và các vị trí chứa cú pháp.
5. Xử lý đúng text, attribute, CDATA, comment, encoding và ký tự XML không hợp lệ.
6. Tránh double-escaping và không chèn raw XML không tin cậy.
7. Kiểm thử well-formedness, schema, nội dung và hành vi parser ở các hệ thống nhận XML.

## 1. XML là cấu trúc, không phải mẫu văn bản thông thường

### 1.1. Parser phân biệt markup và dữ liệu

Một tài liệu XML gồm các phần tử lồng nhau, thuộc tính, namespace, text node và có thể có comment, processing instruction hoặc CDATA section. Parser đọc các dấu phân cách để xác định đâu là cấu trúc và đâu là dữ liệu.

Ví dụ:

    <customer id="C-1042">
      <displayName>Lan</displayName>
      <active>true</active>
    </customer>

Trong tài liệu này:

- customer, displayName và active là tên phần tử.
- id là tên thuộc tính.
- C-1042, Lan và true là giá trị dữ liệu.
- Dấu nhỏ hơn, dấu lớn hơn, dấu nháy và dấu phân cách đóng thẻ tạo nên cú pháp.

Nếu ứng dụng tạo tài liệu bằng cách nối chuỗi, một giá trị có chứa ký tự có ý nghĩa với XML parser có thể thoát khỏi vị trí dự kiến và trở thành markup. Một bình luận được dự định là text node có thể bị diễn giải thành phần tử mới hoặc làm tài liệu không còn well-formed.

### 1.2. Nối chuỗi làm trộn cú pháp với dữ liệu

Mẫu nguy hiểm:

    // Không tạo XML bằng nối chuỗi:
    const xml =
      "<customer><displayName>" +
      userDisplayName +
      "</displayName></customer>";

Ứng dụng đang giả định userDisplayName chỉ chứa văn bản đơn giản. Nhưng dữ liệu đến từ form, API, database hoặc dịch vụ bên ngoài có thể chứa dấu phân cách XML, ký tự điều khiển hoặc nội dung được tạo có chủ đích để thay đổi cấu trúc.

Các vấn đề thường gặp:

- Giá trị text node có thể đóng phần tử hiện tại và tạo phần tử mới.
- Giá trị thuộc tính có thể đóng dấu nháy và thêm thuộc tính.
- Dữ liệu có thể tạo thẻ lồng nhau, namespace hoặc cấu trúc khác với schema.
- Một ký tự không hợp lệ có thể làm parser từ chối toàn bộ tài liệu.
- Dữ liệu có thể được hiểu khác giữa serializer tự viết và parser của hệ thống nhận.
- Một thay đổi nhỏ trong template có thể làm hỏng cách escape đã được viết thủ công.

Không nên cố khắc phục bằng cách thay thế vài ký tự trước khi nối chuỗi. XML có nhiều context và quy tắc riêng; xử lý thủ công rất dễ bỏ sót.

### 1.3. Hậu quả bảo mật và nghiệp vụ

XML injection có thể dẫn đến:

- Thay đổi nội dung hoặc cấu trúc message gửi tới hệ thống khác.
- Sửa giá trị trường, mã định danh, trạng thái hoặc thông tin nghiệp vụ.
- Chèn phần tử hoặc thuộc tính ngoài schema mà bên nhận xử lý theo cách không mong muốn.
- Làm sai dữ liệu ký số hoặc dữ liệu dùng trong quy trình xác thực.
- Làm hỏng tài liệu khiến job xử lý hàng loạt thất bại.
- Tạo dữ liệu sai lệch giữa các thành phần có parser hoặc quy tắc namespace khác nhau.
- Đưa nội dung XML không tin cậy vào hệ thống nhận có cấu hình parser không an toàn.

Impact phụ thuộc vào loại XML và quyền của hệ thống nhận. XML có thể là file cấu hình, message tích hợp, hóa đơn, lệnh nghiệp vụ, metadata hoặc SOAP request. Không đánh giá rủi ro chỉ bằng việc tài liệu có được hiển thị trên trình duyệt hay không.

## 2. Phân biệt validation, escaping và serialization

Ba hoạt động này giải quyết các câu hỏi khác nhau.

| Hoạt động | Câu hỏi | Ví dụ |
|---|---|---|
| Validation | Dữ liệu có đúng hợp đồng và quy tắc nghiệp vụ không? | Mã khách hàng có đúng định dạng và độ dài? |
| XML escaping | Ký tự dữ liệu được biểu diễn thế nào trong một XML context? | Dấu ampersand trong text node được serialize thành entity |
| XML serialization | Làm thế nào tạo một tài liệu XML có cấu trúc hợp lệ? | Tạo element, attribute, namespace và text qua XML writer |

Escaping một chuỗi không đồng nghĩa với serialization một tài liệu. Một hàm escape text node không thể được dùng thay cho việc tạo tên phần tử, tên thuộc tính hoặc cấu trúc lồng nhau. Tương tự, serializer tạo XML well-formed không tự xác nhận dữ liệu đúng schema hoặc người gửi có quyền thực hiện nghiệp vụ.

Quy trình nên là:

1. Parse đầu vào theo định dạng nguồn.
2. Validate kiểu, độ dài, miền giá trị và quy tắc nghiệp vụ.
3. Kiểm tra quyền trên đối tượng hoặc hành động liên quan.
4. Xây dựng cấu trúc XML bằng API có kiểu.
5. Để serializer xử lý escape và encoding.
6. Validate tài liệu theo schema nếu hợp đồng yêu cầu.
7. Gửi hoặc lưu tài liệu cùng media type và encoding phù hợp.

## 3. Dùng XML writer hoặc serializer

### 3.1. Ưu tiên API có cấu trúc

Các thư viện XML cung cấp API để tạo phần tử, thuộc tính và text node. Ví dụ phổ biến:

- .NET: XmlWriter, XDocument, XElement hoặc XmlSerializer.
- Java: XMLStreamWriter, DOM API, JAXB hoặc thư viện binding tương đương.
- JavaScript trong môi trường có DOM: document.implementation.createDocument, createElementNS, createTextNode và XMLSerializer.
- Các ngôn ngữ khác: thư viện XML chuẩn hoặc serializer được duy trì của nền tảng.

Chọn API phù hợp với nhiệm vụ. XML writer phù hợp khi ghi tuần tự và kiểm soát bộ nhớ; DOM hoặc cây XML phù hợp khi cần xây dựng, truy vấn và biến đổi cấu trúc; serializer theo schema phù hợp khi ánh xạ object nghiệp vụ sang XML đã định nghĩa.

Không tự viết một serializer bằng nối chuỗi hoặc regex.

### 3.2. Ví dụ với XML writer

Ví dụ C# dùng XmlWriter:

    var settings = new XmlWriterSettings
    {
        Encoding = new UTF8Encoding(false),
        Indent = true,
        OmitXmlDeclaration = false
    };

    using var writer = XmlWriter.Create(outputStream, settings);

    writer.WriteStartDocument();
    writer.WriteStartElement("customer");
    writer.WriteAttributeString("id", customerId);

    writer.WriteStartElement("displayName");
    writer.WriteString(userDisplayName);
    writer.WriteEndElement();

    writer.WriteStartElement("active");
    writer.WriteString(isActive ? "true" : "false");
    writer.WriteEndElement();

    writer.WriteEndElement();
    writer.WriteEndDocument();

Các lời gọi có ý nghĩa riêng:

- WriteStartElement tạo tên phần tử từ mã tin cậy hoặc giá trị đã được allowlist.
- WriteAttributeString tạo thuộc tính và serialize giá trị theo attribute context.
- WriteString ghi dữ liệu như nội dung text, không coi nó là markup.
- WriteEndElement đóng cấu trúc mà writer đang quản lý.
- Writer quản lý escape và cú pháp tài liệu theo quy tắc XML.

Không gọi WriteRaw với dữ liệu không tin cậy. API raw thường bỏ qua một phần bảo vệ cấu trúc vì nó được thiết kế để ghi markup đã được kiểm soát.

### 3.3. Ví dụ với DOM

Trong môi trường JavaScript có XML DOM:

    const xmlDoc = document.implementation.createDocument(
      "",
      "customer",
      null
    );

    const root = xmlDoc.documentElement;
    root.setAttribute("id", customerId);

    const nameNode = xmlDoc.createElement("displayName");
    nameNode.textContent = userDisplayName;
    root.appendChild(nameNode);

    const serializer = new XMLSerializer();
    const xmlText = serializer.serializeToString(xmlDoc);

textContent đặt dữ liệu thành text node. setAttribute đặt giá trị thuộc tính qua DOM API. XMLSerializer chuyển cây XML thành chuỗi XML. Không tạo element bằng cách chèn raw string vào innerHTML hoặc một thuộc tính tương tự.

Tên phần tử và thuộc tính trong ví dụ là hằng số do ứng dụng định nghĩa. Nếu nghiệp vụ cần chọn một trong vài loại phần tử, hãy ánh xạ lựa chọn sang allowlist tên đã định nghĩa.

### 3.4. Serializer theo schema và object binding

Với XML tích hợp có schema ổn định, có thể dùng JAXB, XmlSerializer hoặc thư viện object-to-XML mapping. Hãy khai báo rõ:

- Element và attribute nào tương ứng với từng field.
- Namespace và prefix theo hợp đồng.
- Field bắt buộc, tùy chọn, nil và giá trị mặc định.
- Kiểu số, ngày giờ, boolean và định dạng culture-independent.
- Quy tắc xử lý field không được khai báo.
- Thứ tự phần tử nếu giao thức hoặc hệ thống nhận yêu cầu.

Không serialize trực tiếp toàn bộ object request nếu object chứa field nội bộ hoặc field client không được phép điều khiển. Tạo DTO hoặc view model chỉ gồm các trường được phép xuất. Validation và authorization vẫn phải chạy trước serialization.

## 4. Text node và attribute value trong XML

### 4.1. XML text node

Trong text node, ký tự ampersand và dấu nhỏ hơn cần được biểu diễn để parser không hiểu chúng là cú pháp. Dấu lớn hơn cũng có thể được serialize thành entity để tránh chuỗi kết thúc đặc biệt gồm hai dấu đóng ngoặc vuông và một dấu lớn hơn xuất hiện trong nội dung. Serializer chuẩn sẽ xử lý các trường hợp cần thiết.

Ví dụ dữ liệu:

    R&D < miền thử nghiệm >

Khi ghi bằng WriteString hoặc DOM text node, serializer sẽ tạo một biểu diễn XML hợp lệ để parser đọc lại đúng giá trị dữ liệu. Không cần tự thay thế ký tự trước khi gọi API.

### 4.2. XML attribute value

Giá trị thuộc tính thường được đặt trong dấu nháy đơn hoặc kép. Serializer phải xử lý dấu nháy phân cách, dấu ampersand và các ký tự có ý nghĩa theo XML grammar.

Ví dụ:

    <customer displayName="Lan &amp; Minh" />

Đây là biểu diễn XML; sau khi parse, giá trị thuộc tính là Lan & Minh. Không tự escape rồi truyền vào WriteAttributeString, vì serializer có thể escape lần nữa và tạo double-escaping.

Luôn dùng API attribute chuyên dụng. Không tạo một chuỗi attribute bằng nối tên, dấu bằng, dấu nháy và giá trị.

### 4.3. Element name và attribute name

Tên phần tử và tên thuộc tính là cú pháp XML. Không thể làm cho một tên tùy ý an toàn bằng cách XML-escape chuỗi đó.

Nếu ứng dụng cần lựa chọn tên phần tử hoặc thuộc tính động:

- Ánh xạ một enum hoặc khóa nghiệp vụ sang danh sách QName cố định.
- Kiểm tra namespace và local name theo schema.
- Từ chối tên không nằm trong allowlist.
- Không nhận raw QName hoặc prefix tùy ý từ request.
- Dùng API namespace-aware như createElementNS hoặc writer có hỗ trợ namespace.

Không cho dữ liệu người dùng quyết định tên node chỉ vì thư viện có API nhận chuỗi. API tạo cấu trúc không thay thế kiểm soát lựa chọn cấu trúc.

## 5. Namespace và QName

### 5.1. Namespace là một phần của ngữ nghĩa XML

Namespace phân biệt các tên phần tử và thuộc tính có cùng local name nhưng thuộc các vocabulary khác nhau. Prefix chỉ là bí danh trong phạm vi tài liệu; namespace URI mới là định danh namespace.

Ví dụ:

    <order xmlns="urn:example:orders"
           xmlns:meta="urn:example:metadata">
      <id>O-1042</id>
      <meta:source>portal</meta:source>
    </order>

Khi tạo XML, dùng API có namespace-aware thay vì ghép prefix và local name thành chuỗi. Không lấy namespace URI hoặc prefix tùy ý từ client. Một prefix được khai báo lại ở phạm vi lồng nhau có thể làm tên được hiểu khác với dự kiến.

### 5.2. Không nối chuỗi để tạo QName

QName có thể gồm prefix và local name. Không tạo nó bằng cách nối chuỗi từ dữ liệu người dùng:

    // Không ghép QName từ request:
    const qName = userPrefix + ":" + userLocalName;

Thay vào đó, ánh xạ lựa chọn sang namespace URI và local name đã định nghĩa, rồi dùng API namespace-aware. Với JavaScript DOM:

    const node = xmlDoc.createElementNS(
      "urn:example:orders",
      "order"
    );

Nếu cần tạo thuộc tính trong namespace, dùng setAttributeNS với namespace URI và qualified name đã được kiểm soát.

### 5.3. Namespace có thể ảnh hưởng tới hệ thống nhận

Một tài liệu có thể well-formed nhưng vẫn không tuân thủ vocabulary mà hệ thống nhận mong đợi. Ví dụ, cùng local name id nhưng thuộc namespace khác có thể được xem là một trường khác hoặc bị bỏ qua.

Vì vậy, kiểm tra schema và namespace sau serialization nếu hợp đồng yêu cầu. Không chỉ kiểm tra chuỗi XML có chứa một tên thẻ mong muốn.

## 6. CDATA, comment và processing instruction

### 6.1. CDATA không phải cách thay thế serializer

CDATA section cho phép biểu diễn một vùng ký tự mà parser không xử lý markup thông thường bên trong, nhưng nó có quy tắc riêng và không thể chứa chuỗi kết thúc CDATA như một phần nguyên vẹn. Nếu dữ liệu có chuỗi này, việc nối CDATA thủ công có thể phá cấu trúc tài liệu.

Không dùng CDATA để né escaping. Với dữ liệu văn bản thông thường, dùng text node và serializer. Nếu giao thức bắt buộc CDATA, dùng API có khả năng tạo CDATA node và xử lý trường hợp không biểu diễn được theo đúng quy tắc; nếu không có API phù hợp, chia nội dung theo cách được đặc tả và kiểm thử kỹ, không tự ghép tùy tiện.

### 6.2. Comment và processing instruction

XML comment có giới hạn cú pháp, ví dụ không được chứa hai dấu gạch nối liền nhau theo quy tắc XML. Processing instruction có target và delimiter riêng. Không đưa dữ liệu không tin cậy vào các vùng này bằng nối chuỗi.

Thông thường không cần đặt nội dung người dùng vào comment hoặc processing instruction. Nếu thật sự cần metadata, ưu tiên element hoặc attribute đã định nghĩa trong schema. Khi dùng comment hoặc PI, hãy dùng API chuyên dụng và kiểm tra giá trị theo quy tắc của loại node.

### 6.3. Không coi raw XML là text an toàn

Nếu một trường nghiệp vụ chứa chuỗi trông giống XML, hãy serialize nó như text node. Không dùng WriteRaw, innerHTML hoặc chèn chuỗi vào document với giả định nội dung đó là markup hợp lệ.

Nếu nghiệp vụ cần nhận một fragment XML do bên ngoài cung cấp, hãy parse nó bằng parser XML với cấu hình bảo mật, validate theo schema hoặc vocabulary cho phép, giới hạn tài nguyên và chỉ nhập những node được phép vào tài liệu đích. Không trộn fragment chưa kiểm tra vào tài liệu chỉ vì nó parse được.

## 7. Encoding, ký tự XML hợp lệ và declaration

### 7.1. Khai báo encoding phải khớp byte thực tế

XML declaration có thể mô tả phiên bản và encoding:

    <?xml version="1.0" encoding="UTF-8"?>

Nếu declaration ghi UTF-8, byte được ghi ra phải thực sự là UTF-8. Không tạo chuỗi theo một charset rồi ghi byte theo charset khác. Dùng writer cấu hình encoding rõ ràng và để writer quản lý declaration nhất quán.

Khi XML được truyền qua HTTP, Content-Type cần phản ánh loại nội dung XML phù hợp, thường là application/xml hoặc media type chuyên biệt theo giao thức. Nếu hệ thống dùng text/xml vì tương thích, phải thống nhất rõ trong hợp đồng. Header và byte thực tế phải khớp.

### 7.2. Không phải mọi ký tự Unicode đều hợp lệ trong XML

XML có quy tắc về các code point được phép. Một số ký tự điều khiển không hợp lệ dù có thể xuất hiện trong chuỗi của ngôn ngữ lập trình. Serializer chuẩn có thể từ chối dữ liệu có ký tự không hợp lệ.

Không xóa hoặc thay thế ký tự một cách âm thầm nếu nghiệp vụ cần bảo toàn dữ liệu. Xác định chính sách: từ chối với lỗi validation rõ ràng, chuẩn hóa theo hợp đồng, hoặc chuyển đổi sang biểu diễn được phép nếu giao thức quy định. Ghi nhận lỗi ở mức cần thiết mà không đưa payload nhạy cảm vào log.

### 7.3. Không tự escape trước khi serialize

Một lỗi phổ biến là thay ampersand thành entity trong dữ liệu rồi gọi serializer. Serializer lại escape dấu ampersand và kết quả có thể chứa entity lồng nhau. Khi parse, người nhận nhận được chuỗi entity thay vì giá trị gốc.

Giữ dữ liệu ở dạng nghiệp vụ. Đưa giá trị nguyên bản vào API text hoặc attribute của serializer; để serializer thực hiện escaping đúng một lần. Không gọi XML unescape để sửa dữ liệu đã serialize trước khi xuất sang context khác.

## 8. XML injection và hệ thống tích hợp

### 8.1. XML dùng trong message hoặc API

XML thường được dùng giữa các dịch vụ, trong SOAP, message queue, file import/export hoặc hệ thống doanh nghiệp. Một message sai cấu trúc có thể làm hỏng xử lý hoặc thay đổi cách hệ thống nhận hiểu dữ liệu.

Thiết kế message nên:

- Dùng schema hoặc contract version rõ ràng.
- Xây dựng XML bằng serializer.
- Chỉ xuất field được phép từ DTO chuyên biệt.
- Kiểm tra kiểu và quy tắc nghiệp vụ trước khi serialize.
- Dùng namespace URI và element name theo hợp đồng.
- Giới hạn kích thước message và độ sâu cấu trúc.
- Xác nhận response hoặc message nhận lại bằng parser và schema phù hợp.
- Ghi correlation ID và mã lỗi thay vì log toàn bộ payload nhạy cảm.

### 8.2. Không cho dữ liệu điều khiển cấu trúc message

Không cho người dùng điều khiển:

- Element name hoặc attribute name tùy ý.
- Namespace URI hoặc prefix không được định nghĩa.
- Thứ tự trường nếu nó có ý nghĩa trong giao thức.
- Tên operation hoặc SOAP action ngoài danh sách được phép.
- Nội dung raw XML được nhúng trực tiếp.
- Các trường quyền, trạng thái hoặc định danh mà server phải quyết định.

Nếu message cần một operation động, ánh xạ operation code sang tên operation cố định và kiểm tra quyền caller trên hành động đó. Không coi XML serializer là lớp authorization.

### 8.3. Kiểm soát schema và versioning

XSD validation có thể phát hiện cấu trúc không đúng contract, nhưng không thay thế authorization hay kiểm tra nghiệp vụ. Schema cũng cần được quản lý như một phần của giao thức:

- Chỉ dùng schema đã được tin cậy và quản lý phiên bản.
- Không tải schema tùy ý từ URL do client cung cấp.
- Xác định rõ xử lý field lạ, field thiếu, giá trị mặc định và extension point.
- Kiểm thử tương thích giữa phiên bản producer và consumer.
- Không cho phép một schema mới âm thầm mở rộng quyền hoặc ý nghĩa của message.

## 9. Bảo vệ XML parser khi nhận dữ liệu

Bài học tập trung vào tạo XML an toàn, nhưng hệ thống tạo message thường cũng nhận XML từ client hoặc dịch vụ khác. Output serializer tốt không bảo vệ parser ở chiều đầu vào.

### 9.1. XXE và external entity

XML parser có thể hỗ trợ DTD và external entity. Nếu parser cho phép resolve entity hoặc tải tài nguyên ngoài, một tài liệu không tin cậy có thể khiến ứng dụng đọc tài nguyên cục bộ hoặc thực hiện request mạng ngoài dự kiến.

Với XML không tin cậy:

- Tắt DTD processing nếu nghiệp vụ không cần.
- Tắt external general entities và external parameter entities.
- Tắt external schema hoặc stylesheet resolution tự động.
- Dùng resolver bị giới hạn hoặc resolver từ chối truy cập ngoài.
- Không tải schema hoặc DTD từ URL do người gửi chỉ định.
- Giới hạn kích thước, độ sâu, số node và thời gian parse.
- Dùng phiên bản parser được cập nhật và cấu hình được kiểm thử.

Tên cấu hình cụ thể phụ thuộc thư viện. Không giả định parser mặc định an toàn; xác minh cài đặt thực tế ở runtime.

### 9.2. Entity expansion và parser exhaustion

Một XML document có thể gây tiêu tốn CPU hoặc bộ nhớ nếu parser phải mở rộng entity, xử lý cấu trúc quá sâu hoặc xử lý số lượng node bất thường. Tắt DTD/external entity là quan trọng, đồng thời cần giới hạn tài nguyên parser.

Áp dụng giới hạn body trước parse, độ sâu nesting, số phần tử, độ dài text, số attribute và thời gian xử lý. Với file import lớn, dùng streaming parser nếu phù hợp và xử lý trong worker có quota. Không cho parser chạy với quyền truy cập filesystem hoặc mạng rộng hơn mức cần thiết.

### 9.3. Parse rồi validate trước khi sử dụng

Sau khi parser tạo cây XML:

1. Xác nhận root element và namespace đúng contract.
2. Validate schema nếu giao thức yêu cầu.
3. Kiểm tra kiểu, số lượng, độ dài và giá trị field.
4. Kiểm tra quyền caller trên tài nguyên và operation.
5. Ánh xạ vào DTO nội bộ chỉ gồm field được phép.
6. Không dùng raw node hoặc fragment trực tiếp làm câu lệnh, đường dẫn hay nội dung HTML.

XML well-formed chỉ có nghĩa cấu trúc cú pháp hợp lệ. Nó không có nghĩa dữ liệu đáng tin cậy hoặc hợp lệ về nghiệp vụ.

## 10. XML ký số và canonicalization

Một số giao thức dùng XML Signature hoặc hash trên XML. Khi đó, serialization và canonicalization cần tuân thủ chính xác đặc tả. Hai tài liệu có thể trông giống nhau nhưng byte khác nhau do khoảng trắng, namespace declaration, thứ tự attribute hoặc encoding.

Nguyên tắc:

- Dùng thư viện XML Signature được duy trì và hỗ trợ đúng profile giao thức.
- Không tự serialize lại tài liệu giữa bước ký và xác minh nếu thao tác đó thay đổi node set hoặc canonical form.
- Dùng đúng canonicalization algorithm được giao thức cho phép.
- Kiểm tra phạm vi node được ký, reference URI và transform; không mặc định toàn bộ tài liệu được bảo vệ.
- Xác minh chữ ký trước khi tin dữ liệu nghiệp vụ.
- Sau xác minh vẫn kiểm tra schema, authorization và quy tắc nghiệp vụ.
- Không ghi private key, secret hoặc toàn bộ tài liệu nhạy cảm vào log.

Nối chuỗi để tạo XML có chữ ký đặc biệt rủi ro vì một thay đổi serialization nhỏ có thể làm chữ ký không hợp lệ hoặc khiến thành phần khác xác minh một node khác với node ứng dụng sử dụng.

## 11. Kiểm thử XML serialization

Kiểm thử cần xác nhận cấu trúc tài liệu sau khi parse, không chỉ so sánh một chuỗi XML theo định dạng byte. Thứ tự attribute hoặc khoảng trắng có thể thay đổi mà tài liệu vẫn tương đương theo ngữ nghĩa; ngược lại, chuỗi nhìn có vẻ đúng có thể parse thành cấu trúc sai.

### 11.1. Bộ dữ liệu kiểm thử

| Nhóm | Trường hợp | Kết quả mong đợi |
|---|---|---|
| Text node | Ampersand, dấu nhỏ hơn/lớn hơn, dấu nháy | Parse lại cho đúng giá trị gốc |
| Attribute | Dấu nháy đơn/kép, ampersand, khoảng trắng | Giá trị thuộc tính được giữ nguyên |
| Ký tự XML | Ký tự điều khiển không hợp lệ | Validation hoặc serializer từ chối rõ ràng |
| Tên node | Tên element/attribute ngoài allowlist | Bị từ chối hoặc ánh xạ về tên cố định |
| Namespace | Prefix hoặc URI không được phép | Không tạo cấu trúc ngoài contract |
| CDATA | Nội dung có chuỗi kết thúc CDATA | Được biểu diễn an toàn bằng text node hoặc API phù hợp |
| Comment/PI | Dấu phân cách không hợp lệ | Bị từ chối hoặc xử lý theo API chuyên dụng |
| Encoding | UTF-8 declaration và byte output | Khớp nhau; parser đọc đúng Unicode |
| Schema | Field thiếu, thừa hoặc sai kiểu | Xử lý theo contract, không tự chấp nhận |
| Parser | DTD/external entity hoặc cấu trúc quá sâu | Bị vô hiệu hóa hoặc giới hạn theo chính sách |

### 11.2. Kiểm thử round-trip

Một kiểm thử hữu ích:

1. Tạo dữ liệu thử nghiệm có ký tự đặc biệt và Unicode.
2. Xây dựng XML bằng serializer.
3. Parse lại bằng parser chuẩn trong cấu hình kiểm thử.
4. So sánh giá trị text, attribute, namespace và cấu trúc với dữ liệu ban đầu.
5. Xác nhận không có node, attribute hoặc namespace ngoài dự kiến.
6. Validate schema nếu contract có XSD.
7. Kiểm tra byte encoding và Content-Type của response thực tế.

Round-trip test chứng minh serializer và parser đọc lại dữ liệu đúng, nhưng không thay thế kiểm thử độc lập với parser của hệ thống nhận. Với tích hợp quan trọng, dùng test contract giữa producer và consumer.

### 11.3. Kiểm thử tìm dấu nối chuỗi và raw XML

Review mã để tìm các điểm tạo XML bằng:

- Nối chuỗi hoặc interpolation.
- StringBuilder ghép dấu nhỏ hơn, dấu lớn hơn, thẻ đóng và dấu nháy.
- WriteRaw hoặc API tương đương nhận nội dung chưa kiểm soát.
- Template XML đánh dấu nội dung là raw.
- Chèn fragment XML từ database hoặc request mà không parse và validate.
- Serialize object chứa field nội bộ hoặc field không được phép xuất.

Không phải mọi StringBuilder đều nguy hiểm; vấn đề là dùng nó để tạo cú pháp XML từ dữ liệu động. Dùng nó để chuẩn bị một giá trị văn bản rồi đưa vào serializer vẫn cần validation theo hợp đồng nhưng không thay thế serializer.

## 12. Ví dụ tổng hợp: xuất thông tin đơn hàng

Giả sử API cần tạo XML gửi sang hệ thống đối tác:

    <order xmlns="urn:example:orders">
      <orderId>O-1042</orderId>
      <customerName>Lan</customerName>
      <note>Giao trong giờ hành chính</note>
    </order>

Quy trình phù hợp:

1. Xác thực caller và kiểm tra quyền xuất đơn hàng.
2. Lấy dữ liệu đơn hàng từ nguồn có thẩm quyền; không tin các trường trạng thái hoặc tenant ID client tự gửi.
3. Validate order ID, customer name và note theo schema nghiệp vụ, gồm giới hạn độ dài.
4. Tạo root element bằng namespace URI cố định urn:example:orders.
5. Tạo từng child element bằng API XML có cấu trúc.
6. Ghi customer name và note qua text node API; không nối chuỗi.
7. Serialize bằng writer cấu hình UTF-8.
8. Validate XML theo XSD của đối tác nếu hợp đồng yêu cầu.
9. Gửi với Content-Type và charset đúng, đồng thời bảo vệ dữ liệu truyền tải.
10. Ghi audit event với order ID, partner ID, correlation ID và kết quả; tránh log toàn bộ payload nếu có dữ liệu nhạy cảm.

Nếu note chứa dấu ampersand hoặc dấu nhỏ hơn, serializer xử lý biểu diễn XML để bên nhận parse lại đúng nội dung. Nếu note chứa ký tự XML không hợp lệ, validation hoặc serializer trả lỗi có kiểm soát; ứng dụng không âm thầm xóa ký tự rồi gửi một nội dung khác.

## 13. Sai lầm thường gặp

- **Nối chuỗi tạo element:** dữ liệu có thể thoát khỏi text node và thay đổi cấu trúc.
- **Nối chuỗi tạo attribute:** dấu nháy có thể kết thúc giá trị và thêm thuộc tính.
- **Tự escape một vài ký tự:** bỏ sót context, ký tự đặc biệt hoặc quy tắc XML.
- **Nhầm escaping với serialization:** escape một text value không tạo một tài liệu XML hoàn chỉnh.
- **Escape trước rồi serialize:** gây double-escaping và làm sai giá trị round-trip.
- **Dùng WriteRaw với dữ liệu không tin cậy:** bỏ qua cơ chế bảo vệ của writer.
- **Cho người dùng điều khiển element/attribute name:** tên node là cú pháp và cần allowlist.
- **Ghép prefix namespace:** có thể tạo QName hoặc namespace mapping không mong muốn.
- **Dùng CDATA để né escaping:** CDATA có delimiter riêng và không giải quyết mọi context.
- **Đưa raw XML fragment vào tài liệu:** parse được không đồng nghĩa với fragment được phép.
- **Chỉ kiểm tra well-formed:** tài liệu có thể sai schema hoặc quy tắc nghiệp vụ.
- **Tin serializer là authorization:** serializer không quyết định caller có quyền xuất dữ liệu.
- **Bỏ qua encoding và ký tự XML không hợp lệ:** declaration và byte output có thể không khớp.
- **Không bảo vệ parser đầu vào:** XML output an toàn không ngăn XXE hoặc parser exhaustion ở chiều nhận.
- **Serialize lại XML đã ký tùy tiện:** canonicalization và chữ ký có thể bị thay đổi.

## 14. Checklist review

Trước khi phát hành chức năng tạo hoặc xuất XML, hãy xác nhận:

- [ ] XML được tạo bằng XML writer, DOM hoặc serializer chuyên dụng.
- [ ] Không nối chuỗi hoặc interpolation để tạo markup XML.
- [ ] Không dùng WriteRaw hoặc raw fragment cho dữ liệu không tin cậy.
- [ ] Element name, attribute name, QName và namespace đến từ mã tin cậy hoặc allowlist.
- [ ] Giá trị text và attribute được truyền qua API chuyên dụng.
- [ ] Dữ liệu được validate theo schema và quy tắc nghiệp vụ trước serialization.
- [ ] Không escape trước rồi serialize lần nữa.
- [ ] CDATA, comment và processing instruction chỉ dùng khi cần và qua API phù hợp.
- [ ] XML declaration, byte encoding và Content-Type thống nhất.
- [ ] Ký tự XML không hợp lệ được xử lý theo chính sách rõ ràng.
- [ ] DTO xuất XML chỉ chứa field được phép và đã được kiểm tra quyền.
- [ ] Namespace URI và phiên bản schema khớp contract của consumer.
- [ ] XML parser đầu vào tắt DTD/external entity khi không cần và có giới hạn tài nguyên.
- [ ] XML Signature dùng thư viện và canonicalization theo đúng giao thức.
- [ ] Có round-trip, schema, integration và regression test.
- [ ] Log chỉ ghi metadata cần thiết, không ghi bí mật hoặc payload nhạy cảm không cần thiết.

XML cần được tạo như một cấu trúc dữ liệu. Dùng writer, DOM hoặc serializer để giữ ranh giới giữa cú pháp và giá trị; dùng allowlist cho tên node và namespace; validate dữ liệu theo contract; rồi kiểm thử tài liệu sau khi parse lại. Cách làm này ngăn XML injection, giảm lỗi tích hợp và bảo đảm nội dung nghiệp vụ được chuyển đi đúng nghĩa mà không phụ thuộc vào các phép nối chuỗi dễ sai.
