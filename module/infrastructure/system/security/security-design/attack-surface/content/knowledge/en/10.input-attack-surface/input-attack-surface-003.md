# XML input

XML input là mọi dữ liệu XML mà ứng dụng tiếp nhận, phân tích, xác thực, biến đổi hoặc sử dụng để kích hoạt hành động. XML xuất hiện trong SOAP service, SAML assertion, RSS/Atom feed, SVG image, tài liệu Office, cấu hình ứng dụng, file import/export và API tích hợp. Dù XML thường được xem là định dạng dữ liệu có cấu trúc, quá trình xử lý có thể kích hoạt parser đọc tài nguyên bên ngoài, mở rộng entity, tải schema, chạy XSLT hoặc chuyển dữ liệu đến các thành phần khác.

Trong quản lý input attack surface, cần kiểm kê cả nơi nhận XML và toàn bộ thành phần xử lý nó: parser, thư viện, schema validator, XSLT engine, gateway, queue, file storage và dịch vụ phía sau. Một endpoint có thể không tự phân tích XML nhưng chuyển file XML sang worker khác; một ứng dụng có thể không công khai SOAP nhưng vẫn nhận XML qua webhook hoặc chức năng import. Nếu không biết XML đi qua những parser nào và parser được cấu hình ra sao, tổ chức khó đánh giá các rủi ro như XML External Entity (XXE), truy cập tài nguyên ngoài ý muốn, XPath injection và từ chối dịch vụ do xử lý XML quá phức tạp.

Mục tiêu là xác định nguồn XML, giới hạn cấu trúc và kích thước, vô hiệu hóa chức năng parser không cần thiết, xác thực dữ liệu theo schema đáng tin cậy, kiểm soát mọi truy cập tài nguyên bên ngoài và bảo đảm dữ liệu XML không vượt qua ranh giới tin cậy mà thiếu kiểm tra. Inventory cần gắn endpoint với owner, loại dữ liệu, parser/version, cấu hình bảo mật, dependency và bằng chứng xác minh.

## 1. XML input là gì?

XML (Extensible Markup Language) là định dạng văn bản biểu diễn dữ liệu có cấu trúc bằng phần tử, thuộc tính và nội dung. Một tài liệu XML có thể chứa namespace, comment, processing instruction, DTD, entity reference và liên kết đến schema hoặc stylesheet. Parser chuyển văn bản XML thành cây hoặc luồng sự kiện để ứng dụng đọc và xử lý.

Ví dụ XML đơn giản:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:commerce">
  <orderId>ORD-10025</orderId>
  <customerId>CUST-204</customerId>
  <items>
    <item sku="BOOK-01" quantity="2" />
  </items>
</order>
```

Đây là dữ liệu có cấu trúc, nhưng ứng dụng vẫn phải quyết định:

- Chấp nhận phiên bản XML và encoding nào?
- Có cho phép DTD hoặc entity declaration không?
- Namespace và schema nào được tin cậy?
- Có tải external schema, DTD, stylesheet hoặc entity không?
- Kích thước, độ sâu và số lượng phần tử tối đa là bao nhiêu?
- Parser có cho phép XInclude hoặc xử lý XSLT không?
- Dữ liệu sau parse có được kiểm tra quyền và quy tắc nghiệp vụ không?

Không nên coi XML là an toàn chỉ vì nó không chứa script hoặc được gửi với `Content-Type: application/xml`. XML là một ngôn ngữ dữ liệu có cơ chế tham chiếu và xử lý phức tạp; hành vi của parser và thư viện mới quyết định nhiều rủi ro thực tế.

## 2. Những nơi XML xuất hiện trong attack surface

XML có thể đi vào ứng dụng từ người dùng, đối tác, hệ thống nội bộ hoặc file được tải lên. Khi lập inventory, hãy tìm các luồng đồng bộ lẫn bất đồng bộ.

| Nguồn | Ví dụ | Thành phần có thể xử lý XML |
|---|---|---|
| SOAP API | Web service nghiệp vụ, dịch vụ kế toán, tích hợp doanh nghiệp | SOAP stack, XML parser, WS-* middleware |
| SAML | SAML Response, Assertion, metadata của Identity Provider | SAML library, XML signature verifier, parser |
| REST/API upload | Endpoint nhận `application/xml` hoặc file XML | API framework, parser, schema validator |
| Webhook/partner integration | Sự kiện hoặc payload XML từ đối tác | Gateway, webhook handler, queue worker |
| RSS/Atom | Feed tin tức, lịch, nội dung tích hợp | Feed parser, background fetcher |
| SVG | Avatar, hình minh họa, sơ đồ hoặc tài liệu | Image library, browser renderer, thumbnail worker |
| Office/OpenDocument | DOCX, XLSX, PPTX, ODT và các định dạng dựa trên ZIP/XML | Archive extractor, XML parser, document converter |
| Configuration | File cấu hình, policy, deployment metadata | Framework config loader, custom parser |
| Import/export | Danh sách người dùng, đơn hàng, dữ liệu kế toán | Batch job, ETL, migration worker |
| Message queue | Message XML được gửi giữa các dịch vụ | Consumer, deserializer, integration middleware |
| XSLT transformation | Chuyển XML sang HTML, text hoặc XML khác | XSLT processor và extension functions |

Một hệ thống có thể tiếp nhận XML ở nhiều lớp. Ví dụ, người dùng upload SVG; gateway lưu file; worker tạo thumbnail; dịch vụ tìm kiếm trích xuất metadata. Mỗi bước có thể dùng parser hoặc thư viện khác nhau. Việc chỉ kiểm tra parser ở API đầu vào sẽ bỏ sót những điểm xử lý tiếp theo.

## 3. XML processing pipeline và ranh giới tin cậy

Một luồng xử lý XML thường có các bước: nhận byte, giải nén nếu cần, xác định encoding, parse, resolve namespace/entity, validate schema, transform, ánh xạ thành object và thực thi nghiệp vụ.

```mermaid
flowchart TD
    A[Client / Partner / File] --> B[API Gateway / Upload Handler]
    B --> C[Size and type limits]
    C --> D[Archive extraction if applicable]
    D --> E[XML Parser]
    E --> F[Schema Validation]
    F --> G[Application Mapping]
    G --> H[Business Authorization and Rules]
    H --> I[Database / Queue / External Service]
    E -.-> X[DTD / Entity / External Resource Resolver]
    F -.-> Y[Schema / Import Resolver]
    G -.-> Z[XSLT / Transformation Engine]
```

Các ranh giới quan trọng:

- **Client đến gateway:** dữ liệu chưa tin cậy; cần giới hạn kích thước, loại nội dung và tốc độ.
- **Gateway đến parser:** cần xác định chính xác parser nào xử lý dữ liệu và cấu hình có được kế thừa không.
- **Parser đến resolver:** DTD, entity hoặc schema có thể tạo yêu cầu đọc file hay truy cập mạng nếu được phép.
- **Parser đến validator:** schema có thể chứa import/include hoặc external reference.
- **Validator đến ứng dụng:** XML hợp lệ về cấu trúc không đồng nghĩa với dữ liệu hợp lệ về nghiệp vụ hoặc quyền.
- **Ứng dụng đến downstream:** dữ liệu được ánh xạ có thể tác động database, queue, file system hoặc API khác.

Không để parser tự do truy cập mạng hoặc filesystem chỉ vì tài liệu chứa một URI. Nếu ứng dụng cần schema hoặc stylesheet, nên quản lý tài nguyên đó như dependency được phê duyệt và cung cấp qua catalog cục bộ có kiểm soát.

## 4. Các thành phần XML cần hiểu

Một số tính năng XML có ảnh hưởng trực tiếp đến bảo mật:

- **Element và attribute:** cấu trúc dữ liệu chính được ứng dụng ánh xạ thành object hoặc record.
- **Namespace:** phân biệt tên phần tử/thuộc tính giữa các vocabulary; ứng dụng phải kiểm tra namespace đúng thay vì chỉ so sánh local name.
- **DTD (Document Type Definition):** khai báo cấu trúc và entity; external DTD có thể tham chiếu tài nguyên bên ngoài.
- **Entity:** tên đại diện cho một đoạn nội dung; entity có thể được định nghĩa nội bộ hoặc tham chiếu bên ngoài tùy parser.
- **External entity:** entity có URI nguồn bên ngoài, có thể khiến parser truy cập file hoặc network nếu được bật.
- **Parameter entity:** entity dùng trong DTD, có thể mở rộng cấu trúc DTD và tạo thêm đường tham chiếu.
- **XInclude:** cơ chế đưa nội dung từ tài nguyên khác vào tài liệu XML nếu parser hỗ trợ và được cấu hình bật.
- **XSD:** XML Schema mô tả kiểu dữ liệu và cấu trúc; schema có thể import/include tài nguyên khác.
- **XSLT:** ngôn ngữ biến đổi XML; một số processor hỗ trợ truy cập tài nguyên hoặc extension function.
- **XML Signature:** cơ chế ký số nội dung XML; ứng dụng cần xác minh đúng phần dữ liệu được ký và được sử dụng.

Không phải parser nào cũng bật tất cả tính năng này. Hành vi phụ thuộc thư viện, phiên bản, API và cấu hình. Vì vậy, cần xác minh bằng tài liệu phiên bản đang triển khai và kiểm thử trong môi trường được phê duyệt.

## 5. XML External Entity (XXE)

XXE là nhóm lỗ hổng xảy ra khi parser xử lý external entity do tài liệu XML cung cấp và cho phép tham chiếu đến tài nguyên bên ngoài. Tùy môi trường, tác động có thể bao gồm đọc file cục bộ mà tiến trình có quyền truy cập, gửi request mạng từ server, làm lộ dữ liệu qua phản hồi hoặc kênh ngoài, và gây ảnh hưởng đến dịch vụ nội bộ.

Một cấu trúc DTD có thể khai báo entity với nguồn bên ngoài. Nếu parser cho phép resolve entity đó, parser có thể cố tải tài nguyên được chỉ định. Trong bài học này, chỉ cần nhận diện cấu trúc `DOCTYPE` và khai báo `SYSTEM` là dấu hiệu cần kiểm tra; không nên thử với file thật hoặc endpoint nội bộ ngoài một môi trường lab được thiết kế riêng.

### Các dạng tác động

- **Local file disclosure:** parser có thể đọc tài nguyên filesystem mà tiến trình có quyền đọc và đưa nội dung vào kết quả parse hoặc log.
- **Server-side request forgery (SSRF):** parser có thể tạo request từ server đến địa chỉ mạng được tham chiếu, làm lộ khả năng tiếp cận của hạ tầng.
- **Out-of-band XXE:** phản hồi không chứa dữ liệu trực tiếp nhưng parser có thể tạo kết nối ngoài, khiến kênh quan sát khác ghi nhận hoạt động.
- **Blind XXE:** ứng dụng không hiển thị kết quả parse nhưng hành vi truy cập tài nguyên vẫn có thể xảy ra.
- **Denial of service:** entity expansion hoặc xử lý DTD phức tạp có thể tiêu thụ CPU, bộ nhớ hoặc network.

Khả năng khai thác phụ thuộc quyền của tiến trình, mạng được phép, parser behavior và cách ứng dụng xử lý lỗi. Một parser chạy trong container hạn chế quyền và không có egress vẫn cần được cấu hình an toàn; phân đoạn mạng và least privilege là lớp giảm tác động bổ sung, không thay thế việc tắt external entity khi không cần.

## 6. DTD và external entity

DTD có thể khai báo cấu trúc tài liệu và entity. Trong nhiều ứng dụng hiện đại, DTD không cần thiết để xử lý nghiệp vụ. Nếu không có yêu cầu tương thích cụ thể, lựa chọn an toàn là từ chối `DOCTYPE` và không cho phép external entity.

Các câu hỏi cần rà soát:

- Parser có chấp nhận `DOCTYPE` không?
- External general entity có được bật không?
- External parameter entity có được bật không?
- Parser có tải external DTD không?
- Có cho phép entity expansion hoặc recursive entity không?
- Có resolver tùy chỉnh nào có thể truy cập file hoặc network không?
- Lỗi resolve có bị trả lại cho client hoặc ghi vào log chứa đường dẫn nội bộ không?

Nếu hệ thống bắt buộc hỗ trợ DTD do yêu cầu nghiệp vụ cũ, cần xác định rõ tập DTD được chấp nhận, cung cấp từ nguồn cục bộ đã kiểm duyệt và chặn resolver truy cập tùy ý. Không cho phép tài liệu đầu vào tự chọn URI để parser tải DTD.

## 7. Entity expansion và XML denial of service

XML có thể định nghĩa entity lồng nhau hoặc lặp lại. Nếu parser mở rộng chúng không giới hạn, một tài liệu nhỏ có thể tạo ra lượng dữ liệu lớn trong bộ nhớ hoặc tiêu tốn nhiều CPU. Nhóm tình huống này thường được gọi bằng tên như Billion Laughs hoặc entity expansion attack.

Một dạng khác là quadratic blowup: parser lặp lại việc xử lý một đoạn nội dung lớn nhiều lần, khiến chi phí tính toán tăng mạnh. Tấn công có thể xảy ra ngay cả khi không truy cập file hay mạng.

Các biện pháp:

- Tắt DTD và entity expansion nếu không cần.
- Dùng parser có giới hạn số entity, độ sâu và tổng kích thước sau mở rộng.
- Giới hạn số node, attribute, namespace và độ dài text.
- Đặt giới hạn thời gian xử lý và hủy tác vụ khi vượt ngưỡng.
- Giới hạn request body và kích thước file sau giải nén.
- Giới hạn số XML được xử lý đồng thời và độ dài queue.
- Chạy parser trong worker có CPU, memory và quyền filesystem/network giới hạn.
- Theo dõi tỷ lệ parse failure, thời gian xử lý và mức tiêu thụ tài nguyên.

Chỉ giới hạn kích thước file đầu vào là chưa đủ. Một tài liệu nhỏ có thể tạo cấu trúc hoặc nội dung lớn trong quá trình parse; cần giới hạn cả chi phí xử lý sau giải nén và sau mở rộng.

## 8. SSRF và truy cập tài nguyên từ parser

Khi parser hoặc thành phần xử lý XML được phép tải external entity, schema, stylesheet hoặc XInclude, nó có thể tạo request từ máy chủ. Đây là ranh giới quan trọng vì server thường có quyền truy cập mạng khác với người dùng bên ngoài.

Rủi ro cần xem xét:

- Truy cập địa chỉ private hoặc dịch vụ nội bộ mà client không thể truy cập trực tiếp.
- Gửi request đến endpoint metadata của hạ tầng cloud nếu mạng và policy cho phép.
- Truy cập dịch vụ nội bộ không có authentication vì được giả định chỉ nằm trong mạng riêng.
- Gửi dữ liệu qua URL hoặc request đến hệ thống ngoài tổ chức.
- Bị lạm dụng làm nguồn phát request, tăng tải hoặc tạo kết nối không mong muốn.

Kiểm soát ưu tiên là không cho parser tự resolve URI bên ngoài. Nếu cần truy cập schema hoặc resource, dùng resolver allowlist trỏ đến bản sao cục bộ đã kiểm duyệt. Ở tầng mạng, hạn chế egress của parser/worker, chặn dải địa chỉ không cần thiết và không dựa vào URL validation đơn lẻ để thay thế network policy.

## 9. XPath injection

XPath là ngôn ngữ truy vấn để chọn node trong tài liệu XML. Nếu ứng dụng ghép trực tiếp dữ liệu người dùng vào biểu thức XPath, input có thể làm thay đổi ý nghĩa truy vấn. Tùy cách ứng dụng sử dụng kết quả, điều này có thể làm lộ dữ liệu, bỏ qua điều kiện xác thực hoặc truy cập node ngoài phạm vi dự kiến.

Ví dụ về thiết kế không an toàn ở mức khái niệm:

```text
expression = "//user[name='" + userInput + "']"
```

Khi `userInput` được nối trực tiếp vào biểu thức, dữ liệu có thể bị diễn giải như một phần cú pháp XPath. Cách xử lý tốt hơn là dùng API hỗ trợ variable binding hoặc parameterized XPath nếu thư viện cung cấp; nếu không, xây dựng biểu thức từ cấu trúc cố định và kiểm tra input theo allowlist phù hợp.

Các biện pháp:

- Không nối chuỗi input trực tiếp vào XPath expression.
- Dùng variable resolver/binding được thư viện hỗ trợ.
- Giới hạn quyền truy cập node theo dữ liệu và principal.
- Tránh dùng một truy vấn chung để kiểm tra cả xác thực lẫn phân quyền.
- Kiểm tra kết quả theo object/tenant ở tầng nghiệp vụ.
- Giới hạn độ phức tạp truy vấn và thời gian thực thi.
- Không trả lỗi XPath chi tiết hoặc cấu trúc XML nội bộ cho client.

## 10. XSLT và các chức năng mở rộng

XSLT chuyển đổi XML sang XML, HTML hoặc văn bản khác. Một số processor hỗ trợ hàm đọc tài liệu, import/include stylesheet, extension function hoặc truy cập tài nguyên bên ngoài. Nếu stylesheet hoặc dữ liệu điều khiển transformation đến từ nguồn không tin cậy, processor có thể thực hiện hành vi ngoài mục đích chuyển đổi dữ liệu.

Rà soát:

- Stylesheet đến từ nguồn nào và ai có quyền thay đổi?
- Có cho phép `document()` hoặc truy cập URI bên ngoài không?
- `xsl:include` và `xsl:import` có bị giới hạn vào tài nguyên cục bộ được duyệt không?
- Extension function có thể truy cập filesystem, network hoặc gọi code không?
- Processor có secure processing mode và access restriction không?
- Có giới hạn thời gian, bộ nhớ, đệ quy và số node được xử lý không?
- Kết quả transformation có được encode đúng khi hiển thị trong HTML không?

Không chạy stylesheet do người dùng tải lên với quyền của tiến trình ứng dụng nếu không có sandbox và kiểm soát rõ ràng. Khi chỉ cần chuyển đổi một định dạng cố định, dùng stylesheet do tổ chức quản lý và tắt chức năng truy cập ngoài không cần thiết.

## 11. Schema validation và external resource

XSD giúp xác định cấu trúc, kiểu và ràng buộc dữ liệu XML. Tuy nhiên, schema có thể sử dụng `include` hoặc `import` để tham chiếu tài nguyên khác. Nếu validator tự tải schema từ URI trong tài liệu hoặc từ một nguồn không đáng tin, quá trình validation có thể tạo SSRF, tải dependency ngoài dự kiến hoặc sử dụng schema bị thay đổi.

Nguyên tắc:

- Dùng schema do tổ chức quản lý, version hóa và kiểm duyệt.
- Lưu schema ở vị trí cục bộ hoặc registry đáng tin cậy.
- Tắt external schema access nếu không cần.
- Dùng resolver allowlist và ánh xạ namespace sang schema đã duyệt.
- Không cho tài liệu đầu vào quyết định schema từ Internet.
- Kiểm tra schema update qua quy trình code review và change management.
- Giới hạn số lượng import/include và độ sâu dependency.
- Xác minh cả parser lẫn validator đều có cấu hình bảo mật; một lớp an toàn không bù được lớp kia.

Validation thành công chỉ cho biết tài liệu phù hợp với schema được dùng. Nó không chứng minh người gửi có quyền thực hiện hành động, dữ liệu đúng về nghiệp vụ hoặc nội dung không gây hại khi được hiển thị hay chuyển tiếp.

## 12. XML Signature và SAML

XML Signature được dùng để bảo đảm tính toàn vẹn và xác thực nguồn của một phần dữ liệu XML. SAML sử dụng XML để trao đổi assertion và có thể dùng chữ ký số để chứng minh assertion đến từ Identity Provider tin cậy.

Các rủi ro thường gặp:

- Xác minh chữ ký trên một node nhưng ứng dụng lại sử dụng node khác.
- Không kiểm tra đúng issuer, audience, recipient, destination, thời hạn hoặc request correlation.
- Chấp nhận thuật toán chữ ký yếu hoặc cấu hình không phù hợp.
- Xử lý XML namespace không nhất quán giữa signature verifier và application mapper.
- Chấp nhận nhiều assertion hoặc nhiều node có ID trùng lặp.
- Dùng parser không an toàn trước khi bước xác minh chữ ký diễn ra.

Đối với SAML, cần dùng thư viện đã được duy trì và tuân thủ quy trình xác minh của nhà cung cấp/chuẩn. Xác minh chữ ký phải gắn với chính assertion mà ứng dụng sử dụng; không tự viết logic XML Signature nếu không có chuyên môn và kiểm thử phù hợp. Tắt external entity ở parser vẫn cần thiết ngay cả khi tài liệu được ký, vì chữ ký hợp lệ không tự ngăn parser truy cập tài nguyên ngoài.

## 13. Namespace và logic xử lý XML

Namespace giúp phân biệt các vocabulary XML. Ứng dụng cần xác minh namespace URI, local name và cấu trúc đúng với schema/contract. Chỉ kiểm tra tên phần tử mà bỏ qua namespace có thể khiến ứng dụng chấp nhận node không mong muốn hoặc diễn giải sai tài liệu.

Các điểm cần kiểm tra:

- Namespace được xác định theo URI chính xác, không theo prefix tùy ý.
- Không giả định prefix luôn cố định; cùng namespace có thể dùng prefix khác.
- Xử lý namespace mặc định đúng trong XPath và mapping.
- Từ chối hoặc xử lý rõ ràng các element/attribute không được hỗ trợ.
- Không chọn node bằng `local-name()` quá rộng khi cần kiểm tra vocabulary cụ thể.
- Xác minh ID và ID reference duy nhất khi dùng XML Signature hoặc liên kết node.
- Tránh ánh xạ dữ liệu không rõ namespace thành trường nghiệp vụ nhạy cảm.

## 14. Parser an toàn theo nguyên tắc mặc định từ chối

Một cấu hình parser an toàn nên chỉ bật các tính năng thật sự cần thiết. Với dữ liệu từ người dùng hoặc đối tác, mặc định nên từ chối DTD, external general entity, external parameter entity, external DTD loading, XInclude và truy cập external schema/stylesheet nếu không có yêu cầu nghiệp vụ rõ ràng.

Các nguyên tắc tổng quát:

1. Chọn parser được duy trì, có bản vá bảo mật và phiên bản được hỗ trợ.
2. Xác định rõ parser API nào đang được dùng trong từng luồng.
3. Bật secure processing hoặc chế độ tương đương.
4. Tắt DTD và external entity khi không cần.
5. Tắt XInclude và external resource resolution nếu không cần.
6. Chỉ dùng schema/stylesheet từ nguồn đã kiểm duyệt.
7. Đặt giới hạn kích thước, độ sâu, số node, entity và thời gian.
8. Khi thư viện không hỗ trợ cấu hình cần thiết, không âm thầm tiếp tục với cấu hình mặc định không rõ; thay parser hoặc từ chối xử lý.
9. Kiểm thử cấu hình ở runtime, bao gồm cả đường xử lý bất đồng bộ.

### Ví dụ cấu hình Java DOM

Ví dụ dưới đây minh họa việc cấu hình `DocumentBuilderFactory` theo hướng hạn chế DTD và external access. Tên feature có thể phụ thuộc parser implementation; ứng dụng cần kiểm tra parser thực tế hỗ trợ các thiết lập và fail closed nếu không thể áp dụng yêu cầu bảo mật.

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

var builder = factory.newDocumentBuilder();
var document = builder.parse(inputStream);
```

Đây là ví dụ cấu hình, không phải đoạn code có thể dùng nguyên trạng cho mọi parser hoặc mọi phiên bản Java. Cần xử lý exception khi feature/attribute không được hỗ trợ; không bỏ qua lỗi cấu hình rồi tiếp tục parse. Với XSD validation, cần cấu hình riêng `SchemaFactory`/`Validator` để giới hạn external DTD và schema access.

### Ví dụ cấu hình Java StAX

Với `XMLInputFactory`, có thể tắt DTD và external entity theo API của StAX:

```java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty("javax.xml.stream.isSupportingExternalEntities", false);
```

Kiểm tra implementation hỗ trợ thuộc tính và thiết lập resolver từ chối external resource. Nếu cấu hình bắt buộc không áp dụng được, dừng xử lý thay vì dùng parser với trạng thái không xác định.

### Ví dụ Python

Với XML không tin cậy trong Python, có thể dùng thư viện `defusedxml` thay cho việc tự giả định parser mặc định đã an toàn:

```python
from defusedxml import ElementTree

root = ElementTree.fromstring(xml_bytes)
```

Vẫn cần giới hạn kích thước đầu vào, thời gian xử lý và cấu trúc dữ liệu. Kiểm tra phiên bản thư viện và cách ứng dụng dùng parser; một ứng dụng có thể vô tình gọi parser khác ở bước xử lý tiếp theo.

## 15. Giới hạn kích thước và độ phức tạp

XML có thể có cấu trúc sâu, nhiều node, nhiều attribute, text rất dài hoặc namespace phức tạp. Parser có thể tiêu thụ bộ nhớ lớn ngay cả khi không có entity expansion.

Các giới hạn nên xác định theo nhu cầu nghiệp vụ:

- Kích thước request body và file upload tối đa.
- Kích thước sau giải nén đối với ZIP, Office hoặc archive.
- Độ sâu lồng nhau tối đa.
- Tổng số element, attribute, namespace và text node.
- Độ dài tối đa của text, attribute và tên node.
- Số lượng entity và tổng kích thước sau expansion nếu entity được phép.
- Thời gian parse, validate và transform.
- Số XML xử lý đồng thời, queue depth và worker resource.
- Kích thước output sau transformation.

Giới hạn cần được áp dụng ở nhiều lớp: gateway, upload handler, archive extractor, parser, validator và worker. Chỉ giới hạn tại gateway có thể không bảo vệ worker nhận message từ queue hoặc file được tạo nội bộ.

## 16. Encoding, MIME type và nội dung đa định dạng

XML thường khai báo encoding trong XML declaration và có thể đi kèm byte-order mark. Ứng dụng cần dùng parser tuân thủ quy tắc encoding, từ chối chuỗi byte không hợp lệ và tránh tự chuyển đổi dữ liệu bằng cách cắt hoặc thay ký tự không rõ ràng.

Không tin `Content-Type` hoặc phần mở rộng file do client cung cấp như bằng chứng duy nhất. Một file `.xml` có thể không phải XML hợp lệ; một file SVG là XML nhưng được trình duyệt hoặc image library xử lý theo cách khác; một file Office là archive chứa nhiều XML part. Cần xác định định dạng thực tế bằng parser/validator phù hợp, đồng thời giới hạn giải nén và kiểm tra các thành phần nhúng.

Với SVG, cần xem xét cả XML parser lẫn hành vi browser renderer. SVG có thể chứa script, external reference, event handler hoặc nội dung nhúng tùy ngữ cảnh. Nếu mục đích chỉ là ảnh, hãy rasterize trong môi trường cách ly bằng thư viện được cập nhật, loại bỏ nội dung không cần thiết và phục vụ dưới kiểu nội dung an toàn. Không coi việc parser XML đã tắt XXE là đủ để bảo đảm SVG an toàn khi hiển thị trong browser.

## 17. Error handling và logging

Lỗi parse có thể chứa đường dẫn file, tên parser, stack trace, schema location hoặc thông tin nội bộ. Trả chi tiết đó cho client có thể tiết lộ cấu trúc hệ thống và hỗ trợ dò tìm.

Nguyên tắc:

- Trả thông báo lỗi chung, có mã tham chiếu để hỗ trợ tra cứu.
- Ghi log kỹ thuật ở nơi có kiểm soát quyền, nhưng không ghi toàn bộ payload nhạy cảm.
- Redact token, dữ liệu cá nhân và nội dung có thể chứa bí mật.
- Không ghi raw external URI hoặc file path nếu có thể làm lộ thông tin nội bộ; chuẩn hóa hoặc che phần nhạy cảm.
- Ghi parser name/version, request ID, endpoint, kích thước, thời gian xử lý và loại lỗi.
- Phân biệt lỗi input không hợp lệ, policy violation, resource limit và lỗi hạ tầng.
- Rate limit các lỗi parse lặp lại để tránh log flooding.
- Bảo vệ log khỏi sửa đổi và đặt retention theo chính sách.

Không nên bỏ qua mọi parse error rồi tiếp tục xử lý một phần cây XML. Với dữ liệu nghiệp vụ, xử lý dở dang có thể tạo trạng thái không nhất quán hoặc bỏ qua kiểm tra. Hãy từ chối toàn bộ tài liệu nếu parser/validator không hoàn tất theo hợp đồng.

## 18. Thiết kế XML input inventory

Inventory cần ghi nhận từng điểm tiếp nhận và từng parser/processor quan trọng. Một endpoint có thể gọi nhiều thư viện hoặc đẩy dữ liệu sang worker; vì vậy nên liên kết nguồn đầu vào với các bước xử lý phía sau.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | XML flow ID, application ID, endpoint ID | Liên kết với tài sản và điểm vào |
| Nguồn | User, partner, IdP, file upload, queue, internal service | Xác định trust level |
| Giao diện | Host, path, method, content type, file type | Xác định nơi XML đi vào |
| Parser | Library, version, API, runtime, worker | Xác định thành phần xử lý |
| Features | DTD, external entity, XInclude, schema, XSLT | Ghi nhận chức năng parser được phép |
| Resource policy | Size, depth, entity, timeout, concurrency | Giới hạn tài nguyên |
| Validation | Schema ID/version, resolver policy, business validation | Xác định cách xác minh dữ liệu |
| Network/filesystem | Egress policy, file access, sandbox, resolver | Đánh giá khả năng truy cập tài nguyên |
| Data | Classification, retention, downstream destination | Đánh giá tác động dữ liệu |
| Ownership | Business owner, technical owner, platform owner | Giao trách nhiệm |
| Evidence | Config source, test date, observed_at, review date | Truy vết và độ mới |
| Lifecycle | Active, deprecated, retired, exception | Quản lý thay đổi |

Ví dụ bản ghi:

```yaml
xml_flow_id: partner-order-import-prod
application: commerce-integration
entry_point:
  type: api_upload
  path: /integrations/orders/import
  content_type: application/xml
source_trust: authenticated_partner
processor:
  library: approved-xml-parser
  version: managed-version
  runtime: integration-worker
parser_policy:
  doctype: disabled
  external_general_entities: disabled
  external_parameter_entities: disabled
  xinclude: disabled
  external_schema_access: disabled
  xslt_external_access: disabled
limits:
  max_input_bytes: 1048576
  max_depth: 32
  processing_timeout_seconds: 5
validation:
  schema_source: local-approved-registry
  business_validation: required
network:
  outbound_access: restricted
downstream:
  - orders-service
  - order-import-queue
owner: commerce-integration
lifecycle_status: active
```

Các giá trị chỉ minh họa, cần điều chỉnh theo định dạng và tải thực tế. Không ghi payload XML đầy đủ, credential, secret hoặc dữ liệu cá nhân vào inventory.

## 19. Kiểm thử XML input có phạm vi

Kiểm thử cần xác định endpoint, parser, loại tài liệu, môi trường và giới hạn tác động. Ưu tiên kiểm tra cấu hình parser và test case an toàn trong môi trường thử nghiệm.

Kế hoạch nên ghi:

- Ứng dụng, endpoint, worker và parser nằm trong phạm vi.
- Loại XML được hỗ trợ và schema version.
- Tài khoản thử nghiệm, nguồn gửi và dữ liệu giả lập.
- Các tính năng cần xác minh: DTD, external entity, XInclude, schema resolution, XSLT.
- Kích thước, độ sâu, thời gian, số request và concurrency tối đa.
- Mạng egress và filesystem được phép của worker.
- Tài sản loại trừ, hệ thống bên thứ ba và điều kiện dừng.
- Người liên hệ, ticket phê duyệt và cách lưu bằng chứng.

Các bước kiểm tra an toàn:

1. Xác định parser/version thực tế ở mọi bước xử lý.
2. Kiểm tra cấu hình có từ chối DTD và external entity theo policy không.
3. Dùng fixture XML hợp lệ để xác minh chức năng nghiệp vụ bình thường.
4. Dùng fixture có DTD/entity không truy cập tài nguyên thật để xác minh parser từ chối hoặc xử lý đúng policy.
5. Xác minh external schema và XInclude không tạo truy cập ngoài allowlist.
6. Dùng test case giới hạn kích thước/độ sâu ở mức an toàn để kiểm tra resource cap.
7. Kiểm tra lỗi không tiết lộ stack trace, file path, secret hoặc payload nhạy cảm.
8. Đối chiếu egress log và filesystem access của worker để xác nhận parser không truy cập tài nguyên ngoài dự kiến.
9. Kiểm tra downstream authorization và dữ liệu được ánh xạ đúng tenant/object.
10. Sau khắc phục, lặp lại test và cập nhật inventory.

Không dùng payload gây cạn tài nguyên, không thử đọc file hệ thống thật hoặc gọi endpoint metadata/private network ngoài lab được phê duyệt. Đối với kiểm tra XXE/SSRF, dùng canary resource và endpoint mô phỏng do nhóm kiểm thử kiểm soát; không đưa bí mật hoặc tài nguyên production vào phép thử.

## 20. Khắc phục và ứng phó khi phát hiện XML risk

Khi phát hiện parser cho phép external entity hoặc endpoint có dấu hiệu truy cập tài nguyên ngoài dự kiến, cần xác định luồng, parser, account chạy worker, quyền filesystem và network egress.

Các bước xử lý:

1. Xác định endpoint, tài liệu, parser/version, worker và thời điểm có liên quan.
2. Bảo toàn log và metadata cần thiết; tránh sao chép payload chứa bí mật ra nơi không kiểm soát.
3. Xác định parser có thể truy cập filesystem, network hoặc dịch vụ nội bộ nào.
4. Tạm thời tắt external entity/DTD hoặc giới hạn resolver theo quy trình thay đổi khẩn cấp.
5. Hạn chế egress và quyền filesystem của worker để giảm tác động.
6. Cập nhật parser/thư viện nếu có bản vá hoặc cấu hình an toàn hơn.
7. Kiểm tra log truy cập file, DNS, proxy, firewall và cloud network để xác định hành vi bất thường.
8. Đánh giá dữ liệu có thể bị đọc, gửi đi hoặc xử lý sai; phối hợp quy trình incident response nếu có dấu hiệu compromise.
9. Kiểm thử lại parser và downstream flow, sau đó cập nhật inventory, owner và ngoại lệ.

Không chỉ sửa một endpoint nếu cùng parser được dùng bởi nhiều ứng dụng hoặc worker. Cần tìm các luồng dùng chung thư viện/configuration và kiểm tra phạm vi ảnh hưởng trước khi đóng finding.

## 21. Tích hợp kiểm soát vào SDLC và supply chain

XML parser và transformer thường đến từ framework hoặc thư viện bên thứ ba. Quản lý an toàn cần bao gồm dependency, cấu hình và quy trình phát hành.

Các biện pháp:

- Duy trì danh mục XML parser, schema validator, XSLT engine và version.
- Dùng phiên bản còn được hỗ trợ, theo dõi advisory và bản vá bảo mật.
- Đưa cấu hình parser an toàn vào thư viện dùng chung hoặc secure baseline.
- Review mọi thay đổi bật DTD, external resource, XInclude hoặc XSLT extension.
- Quản lý schema/stylesheet như code: version control, owner, review và nguồn tin cậy.
- Thêm test tự động cho parser configuration và các fixture bảo mật.
- Kiểm tra cả ứng dụng chính lẫn background worker, batch job và file conversion service.
- Chạy dependency scanning và theo dõi thư viện XML transitive.
- Đưa giới hạn input/resource vào API contract và deployment configuration.
- Bảo đảm môi trường production có egress policy và quyền filesystem phù hợp.

Không giả định rằng nâng cấp framework tự động áp dụng cấu hình an toàn cho mọi parser. Một ứng dụng có thể sử dụng nhiều XML implementation thông qua thư viện khác nhau; cần inventory dependency và kiểm thử runtime thực tế.

## 22. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên theo khả năng truy cập tài nguyên, mức tin cậy của nguồn XML, quyền của tiến trình, dữ liệu được xử lý và mức kiểm soát parser.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Source exposure | XML đến từ Internet, đối tác, người dùng nội bộ hay hệ thống tin cậy? |
| Parser behavior | DTD, external entity, XInclude hoặc external schema có được bật không? |
| Network reachability | Parser/worker có egress đến private network hoặc dịch vụ nhạy cảm không? |
| Filesystem privilege | Tiến trình có thể đọc file nào và có chạy với quyền quá rộng không? |
| Resource limits | Có giới hạn kích thước, độ sâu, entity expansion, timeout và concurrency không? |
| Transformation | XSLT hoặc extension function có thể truy cập tài nguyên hoặc thực thi chức năng không? |
| Data sensitivity | XML chứa dữ liệu cá nhân, định danh, giao dịch hoặc secret không? |
| Downstream impact | Dữ liệu sau parse có thể thay đổi quyền, tạo giao dịch hoặc kích hoạt service khác không? |
| Monitoring | Có log parser version, lỗi, egress và thời gian xử lý không? |
| Confidence | Cấu hình đã được xác minh runtime hay chỉ dựa trên source/config declaration? |

Các trường hợp thường cần ưu tiên cao:

- Parser xử lý XML từ Internet/đối tác và cho phép external entity.
- Worker có quyền đọc file nhạy cảm hoặc truy cập mạng nội bộ rộng.
- Schema/stylesheet được tải theo URI do người gửi kiểm soát.
- XML import có thể kích hoạt thao tác đặc quyền hoặc cập nhật dữ liệu hàng loạt.
- Parser không có giới hạn kích thước, độ sâu hoặc thời gian.
- SAML/XML Signature được xác minh không đúng node mà ứng dụng sử dụng.
- Thư viện parser hết hỗ trợ hoặc cấu hình không thể xác minh.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ XML input flow có parser/version được kiểm kê | Đo độ bao phủ inventory |
| Tỷ lệ parser từ chối DTD/external entity theo policy | Đo mức áp dụng kiểm soát XXE |
| Số luồng có external resource access chưa được phê duyệt | Theo dõi SSRF/file access exposure |
| Tỷ lệ schema/stylesheet đến từ registry tin cậy | Đo quản trị dependency XML |
| Tỷ lệ XML worker có egress và filesystem restriction | Đo giới hạn tác động |
| Tỷ lệ luồng có size/depth/time limit | Đo khả năng chống resource exhaustion |
| Số parser/library hết hỗ trợ | Theo dõi rủi ro dependency |
| Thời gian xử lý finding XML nghiêm trọng | Đo hiệu quả khắc phục |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không chỉ đo việc đặt cấu hình trong code; cần xác minh parser runtime thực sự áp dụng policy và mọi đường xử lý đều dùng cấu hình đó.

## 23. Ví dụ thực hành: rà soát chức năng import đơn hàng XML

Một ứng dụng thương mại cho phép đối tác gửi file XML chứa đơn hàng qua API upload. Gateway giới hạn kích thước file, nhưng worker xử lý bằng một XML parser dùng chung với chức năng chuyển đổi tài liệu. Nhóm bảo mật rà soát source code, runtime configuration và network policy.

Nhóm phát hiện:

| Quan sát | Ý nghĩa/rủi ro | Hướng xử lý |
|---|---|---|
| Parser cho phép DTD | Có thể mở đường cho external entity tùy resolver | Tắt DTD và external entity theo nhu cầu nghiệp vụ |
| Schema được tham chiếu từ URI trong tài liệu | Parser/validator có thể tạo truy cập mạng ngoài dự kiến | Dùng schema cục bộ đã duyệt và resolver allowlist |
| Worker có egress rộng | Parser hoặc transformer có thể tiếp cận dịch vụ không cần thiết | Giới hạn outbound network theo dependency |
| Không có giới hạn độ sâu XML | Cấu trúc lồng sâu có thể tiêu thụ tài nguyên | Đặt depth, node, timeout và concurrency limits |
| Log lưu payload khi parse lỗi | Có nguy cơ lộ dữ liệu đối tác | Log metadata và evidence reference, không lưu raw payload |

Owner xác nhận import không cần DTD, external entity hoặc schema từ Internet. Nhóm cập nhật parser configuration, chuyển schema vào registry cục bộ, giới hạn egress của worker, đặt resource cap và loại bỏ raw XML khỏi error log. Kiểm thử dùng fixture hợp lệ và fixture DTD không truy cập tài nguyên thật để xác minh parser từ chối theo policy. Inventory được cập nhật với parser/version, schema, endpoint, owner và ngày rà soát.

Ví dụ cho thấy giới hạn file ở gateway không đủ nếu worker phía sau vẫn dùng parser không an toàn hoặc có quyền mạng rộng. Cần kiểm soát xuyên suốt từ điểm nhận đến mọi thành phần xử lý XML.

## 24. Sai lầm thường gặp

- **Coi XML là dữ liệu thụ động:** bỏ qua DTD, entity, schema, XInclude và XSLT.
- **Chỉ kiểm tra parser ở API:** bỏ sót worker, queue consumer, file converter và batch job.
- **Cho phép external entity mặc định:** tạo khả năng truy cập file hoặc mạng ngoài ý muốn.
- **Chỉ tắt external general entity:** quên parameter entity, external DTD hoặc resolver tùy chỉnh.
- **Tắt XXE nhưng không giới hạn resource:** vẫn có thể bị DoS do cấu trúc XML quá lớn hoặc sâu.
- **Tin schemaLocation từ tài liệu:** để dữ liệu đầu vào điều khiển nguồn schema.
- **Cho phép XSLT không kiểm soát:** có thể mở quyền truy cập tài nguyên hoặc extension không cần thiết.
- **Dùng XPath bằng nối chuỗi:** cho phép input thay đổi ý nghĩa truy vấn.
- **Chỉ kiểm tra MIME type hoặc file extension:** không xác minh định dạng thực tế và hành vi renderer.
- **Coi SVG an toàn khi XXE đã tắt:** bỏ qua script và external reference trong browser context.
- **Bỏ qua lỗi cấu hình parser:** ứng dụng tiếp tục chạy với mặc định không rõ.
- **Ghi toàn bộ XML vào log:** làm lộ dữ liệu nhạy cảm và tạo log flooding.
- **Coi validation thành authorization:** XML hợp lệ về schema vẫn có thể yêu cầu hành động trái quyền.

## 25. Checklist quản lý XML input

- [ ] Đã kiểm kê mọi endpoint, file upload, queue, feed, SOAP/SAML và worker nhận XML.
- [ ] Đã xác định parser, validator, XSLT engine, version và runtime thực tế.
- [ ] DTD bị từ chối nếu không có yêu cầu được phê duyệt.
- [ ] External general entity, parameter entity và external DTD loading bị tắt theo policy.
- [ ] XInclude và external schema/stylesheet access bị tắt hoặc giới hạn bằng allowlist.
- [ ] Parser có secure processing và giới hạn entity, node, depth, size và thời gian.
- [ ] XML được validate bằng schema cục bộ hoặc registry tin cậy.
- [ ] XPath sử dụng parameter binding hoặc cấu trúc truy vấn cố định.
- [ ] XSLT và extension function chỉ được dùng từ nguồn tin cậy, với quyền giới hạn.
- [ ] SAML/XML Signature được xác minh đúng assertion/node mà ứng dụng sử dụng.
- [ ] Worker có quyền filesystem tối thiểu và egress network bị giới hạn.
- [ ] SVG/Office/archive được xử lý trong pipeline riêng với giới hạn giải nén và nội dung.
- [ ] Dữ liệu sau parse được kiểm tra authorization và business rule.
- [ ] Error response không lộ stack trace, file path, schema location hoặc secret.
- [ ] Log không lưu raw XML nhạy cảm, token hoặc credential.
- [ ] Kiểm thử có scope, fixture, canary và điều kiện dừng rõ ràng.
- [ ] Dependency XML được cập nhật và theo dõi advisory.
- [ ] Inventory có owner, evidence, ngày rà soát và trạng thái vòng đời.

XML input là một bề mặt xử lý dữ liệu có thể kéo theo truy cập tài nguyên, biến đổi nội dung và tiêu thụ tài nguyên đáng kể. Khi tổ chức kiểm kê đầy đủ các parser cùng luồng dữ liệu, tắt chức năng không cần thiết, giới hạn schema/stylesheet và egress, áp dụng resource cap, rồi xác minh ở runtime, nguy cơ XXE, SSRF, XPath injection và XML denial of service sẽ được kiểm soát tốt hơn trên toàn bộ đường đi của dữ liệu.
