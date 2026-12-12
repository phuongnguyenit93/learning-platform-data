# Namespace và canonicalization trong dữ liệu XML

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, XML là định dạng dữ liệu có cấu trúc và quy tắc diễn giải riêng. Kiểm soát XML an toàn cần phân biệt hai khái niệm: **namespace** xác định danh tính của tên phần tử/thuộc tính; **canonicalization (C14N)** chuyển một node-set XML thành dạng tuần tự hóa chuẩn theo một thuật toán cụ thể. Hai cơ chế này quan trọng trong validation, so sánh dữ liệu, ký số và xác minh chữ ký.

Một tài liệu XML có thể dùng nhiều prefix cho cùng namespace, khai báo default namespace hoặc khai báo lại prefix ở phạm vi con. Nếu ứng dụng chỉ so sánh tên tag theo chuỗi hoặc bỏ qua namespace URI, nó có thể chấp nhận nhầm phần tử có cùng local name nhưng thuộc namespace khác. Nếu hệ thống ký số XML nhưng canonicalize sai node-set hoặc sai thuật toán, bên ký và bên xác minh có thể tính digest trên dữ liệu khác nhau. Các lỗi này có thể dẫn đến xử lý sai dữ liệu, bypass kiểm tra schema, signature wrapping hoặc quyết định nghiệp vụ trên node không được ký.

Bài học tập trung vào cách đọc tên XML theo namespace URI và local name, chuẩn hóa XML đúng mục đích, cấu hình parser an toàn và bảo vệ luồng XML Signature. Canonicalization không phải sanitization, không thay validation và không tự làm XML trở nên đáng tin cậy.

## 1. Namespace xác định danh tính tên XML

Namespace cho phép XML kết hợp các bộ từ vựng khác nhau mà không nhầm lẫn các tên có cùng cách viết. Một tên phần tử có namespace được xác định bằng **expanded name** gồm namespace URI và local name. Prefix chỉ là bí danh được khai báo trong phạm vi tài liệu.

Ví dụ:

```xml
<inv:Invoice xmlns:inv="urn:example:billing:v1">
  <inv:InvoiceNumber>INV-1007</inv:InvoiceNumber>
</inv:Invoice>
```

Tên phần tử gốc có expanded name:

- Namespace URI: `urn:example:billing:v1`
- Local name: `Invoice`
- Prefix trong tài liệu: `inv`

Prefix `inv` không phải danh tính nghiệp vụ của phần tử. Một tài liệu khác có thể dùng prefix `bill` nhưng vẫn biểu diễn cùng expanded name:

```xml
<bill:Invoice xmlns:bill="urn:example:billing:v1">
  <bill:InvoiceNumber>INV-1007</bill:InvoiceNumber>
</bill:Invoice>
```

Hai tài liệu trên dùng prefix khác nhau nhưng các phần tử tương ứng thuộc cùng namespace URI và có cùng local name. Ứng dụng nên so sánh expanded name, không yêu cầu một prefix cố định trừ khi giao thức đặc thù có quy định lexical constraint.

Ngược lại, hai phần tử cùng local name nhưng namespace URI khác nhau là hai tên khác nhau:

```xml
<a:Invoice xmlns:a="urn:example:billing:v1"/>
<b:Invoice xmlns:b="urn:attacker:unexpected"/>
```

Cả hai đều có local name `Invoice`, nhưng chỉ phần tử thuộc namespace `urn:example:billing:v1` mới là tên được hợp đồng billing hỗ trợ. So sánh mỗi local name có thể khiến ứng dụng chấp nhận nhầm phần tử không thuộc vocabulary dự kiến.

## 2. Prefix, default namespace và thuộc tính không prefix

Namespace declaration có phạm vi ảnh hưởng đến phần tử nơi khai báo và các phần tử con, trừ khi bị khai báo lại. Prefix có thể được bind lại trong một phạm vi lồng nhau. Default namespace áp dụng cho tên phần tử không prefix, nhưng **không tự áp dụng cho thuộc tính không prefix**.

Ví dụ:

```xml
<Invoice xmlns="urn:example:billing:v1"
         xmlns:meta="urn:example:metadata">
  <InvoiceNumber>INV-1007</InvoiceNumber>
  <meta:source>partner-api</meta:source>
  <Invoice id="record-7" meta:reviewed="true"/>
</Invoice>
```

Trong ví dụ:

| Tên trong XML | Expanded name |
|---|---|
| `Invoice` | `{urn:example:billing:v1}Invoice` |
| `InvoiceNumber` | `{urn:example:billing:v1}InvoiceNumber` |
| `meta:source` | `{urn:example:metadata}source` |
| `id` | `{}id` — thuộc tính không namespace |
| `meta:reviewed` | `{urn:example:metadata}reviewed` |

Default namespace chỉ áp dụng cho element names không prefix. Thuộc tính `id` không tự thuộc `urn:example:billing:v1`; nếu muốn thuộc namespace đó, tài liệu cần dùng một prefix được khai báo. Đây là điểm dễ gây lỗi khi code giả định rằng mọi tên không prefix đều thuộc default namespace.

Một prefix có thể được khai báo lại bên trong tài liệu:

```xml
<root xmlns:x="urn:example:one">
  <x:item>one</x:item>
  <section xmlns:x="urn:example:two">
    <x:item>two</x:item>
  </section>
</root>
```

Hai phần tử `x:item` có cùng prefix và local name nhưng namespace URI khác nhau do binding thay đổi theo phạm vi. Không cache mapping prefix toàn cục hoặc suy ra namespace chỉ từ tên prefix.

Các quy tắc cần nhớ:

- Prefix là bí danh cục bộ; không dùng prefix làm danh tính bảo mật.
- Namespace URI và local name cùng xác định tên phần tử/thuộc tính.
- Default namespace áp dụng cho element không prefix, không áp dụng cho attribute không prefix.
- Prefix có thể được khai báo lại trong subtree.
- Namespace URI là định danh theo hợp đồng XML; không cần và không nên tự truy cập URI đó như một URL.
- Không lowercase, bỏ dấu slash cuối hoặc URL-normalize namespace URI trừ khi đặc tả vocabulary định nghĩa chính xác phép biến đổi đó.

## 3. Namespace URI là định danh, không phải URL để tải

Namespace name thường có hình dạng giống URL, nhưng giá trị đó chủ yếu đóng vai trò định danh. XML parser không cần truy cập mạng để xác định namespace. Hai URI khác nhau về chuỗi không mặc nhiên là cùng namespace chỉ vì chúng trỏ tới nội dung giống nhau hoặc máy chủ redirect về cùng nơi.

Ví dụ, các namespace sau phải được xem là identifier khác nhau nếu vocabulary không quy định ngược lại:

- `https://schemas.example.test/order`
- `https://schemas.example.test/order/`
- `http://schemas.example.test/order`
- `urn:example:order`

Không tự động chuẩn hóa scheme, host, case, percent-encoding hoặc trailing slash để “tìm” namespace tương đương. Hãy so sánh đúng namespace URI đã được công bố trong schema/hợp đồng. Nếu sản phẩm hỗ trợ nhiều version namespace, hãy liệt kê rõ các URI được chấp nhận và quy tắc chuyển đổi giữa version.

Đừng dereference namespace URI để quyết định có tin tài liệu hay không. Tải một tài nguyên từ URI không xác thực nguồn gốc của XML và có thể tạo thêm rủi ro SSRF hoặc truy cập mạng ngoài ý muốn. Namespace resolution là việc ánh xạ prefix sang namespace name trong tài liệu; nó khác với việc tải external entity hoặc schema.

## 4. Parse XML theo namespace-aware mode

Parser cần được cấu hình namespace-aware để cung cấp expanded name chính xác. Nếu parser không xử lý namespace đúng cách, code phía sau có thể phải tự phân tích tên dạng `prefix:localName`, dễ sai khi có prefix rebinding, default namespace hoặc namespace declaration lồng nhau.

Sau khi parse, kiểm tra tên phần tử theo namespace URI và local name. Ví dụ logic:

```text
expectedNamespace = "urn:example:billing:v1"
expectedLocalName = "Invoice"

root = parsedDocument.documentElement

accept only if:
    root.namespaceURI == expectedNamespace
    AND root.localName == expectedLocalName
```

Không chấp nhận root chỉ vì `nodeName` bằng `inv:Invoice`, bởi prefix có thể đổi. Cũng không chấp nhận chỉ vì `localName` bằng `Invoice`, bởi attacker có thể gửi phần tử cùng tên trong namespace lạ.

Với các trường quan trọng, xác định đầy đủ expanded name được phép. Ví dụ, `InvoiceNumber` phải nằm trong billing namespace; `source` chỉ được chấp nhận trong metadata namespace nếu schema cho phép. Từ chối trường trùng lặp hoặc cấu trúc không mong đợi theo hợp đồng; không để các tầng chọn phần tử đầu tiên hoặc cuối cùng theo cách khác nhau.

## 5. XPath và namespace mapping

XPath xử lý namespace thông qua prefix mapping của biểu thức XPath. Prefix dùng trong XPath không cần giống prefix trong tài liệu XML. Ứng dụng tự khai báo prefix trong XPath context để trỏ tới namespace URI mong đợi.

Ví dụ tài liệu dùng default namespace:

```xml
<Invoice xmlns="urn:example:billing:v1">
  <InvoiceNumber>INV-1007</InvoiceNumber>
</Invoice>
```

XPath expression `//Invoice` thường không chọn được phần tử đó trong XPath 1.0 vì `Invoice` không prefix trong XPath có nghĩa là tên không namespace. Hãy khai báo prefix cho namespace URI và dùng nó trong biểu thức:

```text
XPath namespace mapping:
  b -> urn:example:billing:v1

XPath:
  /b:Invoice/b:InvoiceNumber
```

Prefix `b` ở XPath là alias do ứng dụng định nghĩa, không cần trùng prefix trong XML source. Điều quan trọng là URI mapping chính xác.

Không dùng biểu thức như `//*[local-name()='Invoice']` làm cách xác thực tổng quát. Nó bỏ qua namespace URI và có thể chọn phần tử không thuộc vocabulary dự kiến. Nếu có lý do nghiệp vụ cần tìm theo local name xuyên nhiều namespace, hãy giới hạn rõ tập namespace được hỗ trợ và xác minh từng kết quả trước khi sử dụng.

Nếu XPath expression có thành phần do người dùng cung cấp, không nối trực tiếp input vào XPath source. Dùng API biến (variable binding) của XPath engine cho giá trị; tên node/namespace và cấu trúc biểu thức nên do ứng dụng kiểm soát. Kiểm tra namespace không thay thế kiểm soát XPath injection.

## 6. Namespace trong XML Schema và API contract

XML Schema xác định vocabulary, namespace, kiểu dữ liệu và cấu trúc được phép. Khi validate XML, phải dùng schema tin cậy do ứng dụng quản lý. Không tự động tải schema location hoặc external resource theo chỉ dẫn từ tài liệu không tin cậy.

Các điểm cần kiểm soát:

- Bật namespace-aware parsing và validate đúng schema version.
- Chỉ dùng schema đã được đóng gói hoặc lấy từ nguồn cấu hình tin cậy.
- Tắt external schema access và external DTD resolution nếu nghiệp vụ không cần.
- Xác định chính sách với `xsi:schemaLocation`; không mặc nhiên tải URL mà tài liệu đề xuất.
- Giới hạn kích thước tài liệu, số node, độ sâu và thời gian validation.
- Xử lý `minOccurs`, `maxOccurs`, `choice`, `sequence` và kiểu dữ liệu theo đúng schema.
- Từ chối namespace hoặc version không được hỗ trợ thay vì cố đoán cấu trúc.

Schema validation xác nhận tài liệu tuân theo cấu trúc và kiểu đã khai báo. Nó không chứng minh người gửi có quyền thực hiện thao tác, nội dung text an toàn khi xuất HTML hoặc tài liệu không chứa payload có thể gây tốn tài nguyên. Authorization, output encoding và resource limits vẫn là các lớp kiểm soát riêng.

## 7. Canonicalization XML (C14N) là gì

XML Canonicalization, thường viết là C14N, là quy trình chuyển một node-set XML thành biểu diễn tuần tự hóa chuẩn theo thuật toán được xác định. Mục đích phổ biến là để hai bên tính digest hoặc chữ ký trên cùng một biểu diễn dù XML source có một số khác biệt về cú pháp.

Một số khác biệt lexical mà canonicalization có thể chuẩn hóa theo thuật toán gồm:

- Quy tắc kết thúc dòng.
- Thứ tự thuộc tính trong start tag.
- Cách biểu diễn empty element (dạng self-closing được chuyển thành start tag/end tag).
- CDATA section được biểu diễn như text.
- Character reference và entity reference được xử lý theo nội dung đã parse.
- Namespace declaration và attribute được sắp xếp theo quy tắc của C14N.
- Output được mã hóa UTF-8 theo canonical XML rules.
- XML declaration và document type declaration không được xuất như một phần canonical form thông thường.
- Việc giữ hay loại comment phụ thuộc biến thể C14N có comments hay không.

Ví dụ, hai đoạn sau có thể biểu diễn cùng nội dung XML:

```xml
<item b="2" a="1"></item>
```

```xml
<item a="1" b="2"/>
```

Canonicalization áp dụng cùng thuật toán trên node-set tương ứng có thể tạo ra cùng dạng tuần tự hóa, vì thứ tự thuộc tính và empty-element syntax được chuẩn hóa. Tuy nhiên, không được suy luận rằng mọi tài liệu “có vẻ tương đương” đều tạo cùng canonical bytes.

C14N là thao tác trên cấu trúc XML đã parse, không phải phép replace trên raw string. Không tự viết canonicalizer bằng cách sort thuộc tính hoặc xóa whitespace bằng regex.

## 8. Canonicalization không đồng nghĩa semantic normalization

C14N chuẩn hóa một số khác biệt trong cách biểu diễn XML, nhưng không tự suy ra ý nghĩa nghiệp vụ và không biến mọi tài liệu tương đương về mặt ứng dụng thành cùng một chuỗi.

Các giới hạn quan trọng:

- Thứ tự child element được giữ nguyên; không sắp xếp lại danh sách phần tử theo ý ứng dụng.
- Whitespace trong text content có thể có ý nghĩa và không được xóa tùy tiện.
- Prefix namespace thường được giữ theo node-set/thuật toán; hai tài liệu dùng prefix khác nhau không mặc nhiên canonicalize thành cùng bytes.
- URI namespace không được URL-normalize để tạo một identifier mới.
- C14N không validate schema, quyền sở hữu, chữ ký hay quy tắc nghiệp vụ.
- C14N không sanitize markup, loại bỏ element nguy hiểm hoặc ngăn XXE.
- C14N không bảo vệ dữ liệu khi được đưa vào HTML, JavaScript, SQL, shell hoặc log.

Ví dụ, nội dung sau có khoảng trắng giữa các từ:

```xml
<message>Hello   team</message>
```

Nếu ứng dụng tùy tiện collapse nhiều dấu cách thành một trước khi ký hoặc xác minh, canonical bytes và/hoặc ý nghĩa nghiệp vụ có thể thay đổi. Không tự pretty-print, trim text node hoặc reserialize bằng thư viện khác giữa lúc tạo chữ ký và lúc xác minh.

Hãy phân biệt:

| Hoạt động | Mục tiêu | Có thay thế C14N không? |
|---|---|---|
| XML parsing | Chuyển bytes thành cây XML và resolve namespace | Không |
| Schema validation | Kiểm tra cấu trúc/kiểu theo XSD | Không |
| Unicode normalization | Chuẩn hóa một số cách biểu diễn Unicode theo chính sách trường | Không |
| XML C14N | Tuần tự hóa node-set theo thuật toán chuẩn | Không thể thay bằng các bước trên |
| Sanitization | Loại/bảo toàn một tập nội dung theo chính sách an toàn | Không |
| Output encoding | Bảo toàn vai trò dữ liệu trong sink HTML/URL/JSON... | Không |

## 9. Inclusive và Exclusive Canonicalization

Có nhiều thuật toán canonicalization XML, được nhận diện bằng URI thuật toán trong các chuẩn XML Signature và XML security. Hai nhóm thường gặp là inclusive C14N và Exclusive C14N.

**Inclusive canonicalization** xem xét namespace context rộng hơn của node-set theo quy tắc thuật toán. Khi chỉ ký một subtree, namespace declaration ở ancestor có thể ảnh hưởng canonical output vì context bên ngoài subtree có thể được đưa vào.

**Exclusive canonicalization** được thiết kế để canonicalize một subtree ít phụ thuộc hơn vào namespace context không được sử dụng trực tiếp. Nó chỉ đưa các namespace cần thiết theo quy tắc “visibly utilized” và có thể dùng InclusiveNamespaces PrefixList để chỉ định prefix cần giữ trong một số trường hợp.

Việc chọn thuật toán phụ thuộc giao thức và profile chữ ký. Không tự đổi từ inclusive sang exclusive hoặc ngược lại để “làm cho chữ ký chạy được”. Bên tạo và bên xác minh phải dùng đúng thuật toán, node-set và transform được khai báo/cho phép trong hợp đồng.

Cần đặc biệt chú ý khi subtree được di chuyển hoặc được ký trong một namespace context khác. Một prefix có thể được dùng trong giá trị QName của text/attribute theo vocabulary ứng dụng; nếu thuật toán không đưa namespace binding cần thiết vào canonical form, việc chuyển subtree có thể làm thay đổi cách diễn giải ở nơi nhận. Khi dữ liệu có QName-valued content, cần hiểu schema và profile canonicalization thay vì giả định parser chỉ quan tâm prefix xuất hiện trong tên element.

## 10. XML Signature: canonicalization gắn với dữ liệu được ký

XML Signature sử dụng canonicalization để tạo bytes ổn định cho các bước digest và chữ ký. Một luồng điển hình gồm:

1. Xác định node hoặc tài nguyên được tham chiếu bởi `Reference`.
2. Áp dụng các transform được khai báo và cho phép.
3. Canonicalize node-set theo thuật toán quy định nếu transform yêu cầu.
4. Tính digest trên bytes canonical.
5. Canonicalize `SignedInfo` theo thuật toán `CanonicalizationMethod`.
6. Xác minh `SignatureValue` bằng khóa/chứng thư và thuật toán được chính sách chấp nhận.
7. Xác nhận ứng dụng sử dụng chính node đã được xác minh và node đó thuộc đúng đối tượng nghiệp vụ mong đợi.

Không được xác minh chữ ký bằng cách lấy chuỗi XML raw, tự sort attribute rồi hash. Dùng thư viện XML Signature đã được duy trì, cấu hình danh sách thuật toán/transform được phép và kiểm tra kết quả tham chiếu theo đúng profile.

Chữ ký hợp lệ chỉ chứng minh dữ liệu được ký khớp với khóa và quy trình xác minh đã dùng. Nó không tự chứng minh người ký có quyền phê duyệt nghiệp vụ, tài liệu không quá cũ, dữ liệu không bị replay hoặc node được ứng dụng sử dụng là node đã ký.

## 11. Phòng chống XML Signature Wrapping

XML Signature Wrapping (XSW) xảy ra khi ứng dụng xác minh một node được ký nhưng sau đó đọc và xử lý một node khác do cấu trúc XML được sắp xếp hoặc lồng ghép theo cách gây nhầm lẫn. Chữ ký có thể hợp lệ đối với phần dữ liệu mà thư viện xác minh, trong khi business logic chọn phần tử khác có cùng tên/local name hoặc ID tương tự.

Các kiểm soát quan trọng:

- Xác định rõ node dự kiến được ký và node mà business logic sẽ tiêu thụ.
- Sau khi xác minh, lấy đối tượng node đã được thư viện xác minh và truyền chính node đó cho logic nghiệp vụ.
- Kiểm tra uniqueness của ID/reference target; từ chối tài liệu có ID trùng hoặc tham chiếu mơ hồ.
- Không tìm phần tử nghiệp vụ bằng cách lấy “phần tử đầu tiên có local name Invoice” trên toàn document.
- Kiểm tra expanded name, vị trí trong cấu trúc và quan hệ parent/child theo schema.
- Chỉ cho phép reference URI, transform và canonicalization algorithm nằm trong profile đã cấu hình.
- Không để tài liệu tự chọn một schema hoặc khóa xác minh không đáng tin.
- Kiểm tra timestamp, nonce, audience, issuer và chống replay theo giao thức nếu chữ ký dùng cho thông điệp xác thực.

Ví dụ về lỗi logic:

```text
1. XML có một Invoice đã ký nằm trong phần tử SignedData.
2. XML cũng có một Invoice khác ở vị trí mà ứng dụng tìm kiếm mặc định.
3. Thư viện xác minh chữ ký trên Invoice trong SignedData.
4. Ứng dụng lại dùng XPath/local-name để lấy Invoice còn lại.
5. Chữ ký hợp lệ nhưng dữ liệu nghiệp vụ được xử lý không phải dữ liệu đã ký.
```

Giải pháp không chỉ là kiểm tra chữ ký thành công. Phải ràng buộc kết quả xác minh với đúng node và đúng vị trí mà business logic sử dụng.

## 12. Cấu hình XML parser an toàn trước khi canonicalize

Canonicalization chỉ diễn ra sau khi XML đã được parse. Nếu parser cho phép DTD hoặc external entity không cần thiết, tài liệu có thể kích hoạt XXE, truy cập file/mạng hoặc tiêu tốn tài nguyên trước khi C14N chạy.

Đối với XML đến từ nguồn không tin cậy:

- Tắt DTD processing nếu ứng dụng không cần DTD.
- Tắt external general entities và external parameter entities.
- Tắt XInclude nếu không sử dụng.
- Cấu hình resolver để không tải external resource ngoài ý muốn.
- Chặn external schema/DTD access; schema validation dùng schema tin cậy được cung cấp sẵn.
- Giới hạn bytes đầu vào, độ sâu, số node, số attribute, độ dài text và thời gian parse.
- Cập nhật parser và thư viện XML security.
- Bật namespace-aware processing.
- Từ chối malformed XML và encoding không hợp lệ thay vì âm thầm sửa dữ liệu.

Ví dụ Java minh họa cấu hình DOM parser chặt chẽ (cần kiểm tra feature/property được runtime cụ thể hỗ trợ và fail closed nếu cấu hình bảo vệ bắt buộc không áp dụng được):

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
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

factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

DocumentBuilder builder = factory.newDocumentBuilder();
builder.setEntityResolver((publicId, systemId) -> {
    throw new SAXException("External entities are not allowed");
});
```

Đoạn code là ví dụ cấu hình, không phải một lớp wrapper dùng được nguyên trạng trong mọi JAXP implementation. Cần xác nhận các feature/property được hỗ trợ ở runtime; nếu parser không áp dụng được chính sách bắt buộc thì không tiếp tục parse bằng cấu hình yếu hơn. Giới hạn kích thước và độ sâu cần được thực hiện ở tầng đọc/parse phù hợp, vì secure processing không tự tạo ra mọi quota cần thiết.

## 13. Canonicalization trong pipeline ký và xác minh

Một pipeline chữ ký XML an toàn cần nhất quán từ đầu đến cuối:

```mermaid
flowchart TD
    A[Nhận XML bytes] --> B[Giới hạn bytes và parse an toàn]
    B --> C[Kiểm tra namespace và schema]
    C --> D[Chọn node theo hợp đồng và kiểm tra ID duy nhất]
    D --> E[XML Signature library áp dụng transforms/C14N]
    E --> F[Verify digest và SignatureValue]
    F --> G{Chữ ký hợp lệ và node đúng?}
    G -->|Không| H[Từ chối]
    G -->|Có| I[Authorization, freshness và replay checks]
    I --> J[Business logic dùng chính node đã xác minh]
    J --> K[Output serialize/encode theo sink]
```

Điểm quan trọng là namespace/schema validation, signature verification và business processing phải nói về cùng một cấu trúc. Nếu ứng dụng parse tài liệu hai lần bằng parser/cấu hình khác nhau, hoặc canonicalize một node-set nhưng xử lý node khác, có thể xuất hiện khác biệt diễn giải.

Không serialize tài liệu ra string rồi parse lại để “làm sạch” trước khi verify trừ khi profile quy định chính xác bước đó. Việc serialize/reparse có thể thay đổi namespace context, whitespace, ID typing hoặc node identity. Giữ một mô hình dữ liệu nhất quán và dùng XML security library cho transforms.

## 14. XML output và entity escaping

Khi tạo XML output từ dữ liệu không tin cậy, dùng XML serializer hoặc DOM API thay vì nối chuỗi source. Serializer xử lý escaping theo vị trí text node hoặc attribute và bảo toàn cấu trúc XML.

Ví dụ DOM-style:

```java
Element message = document.createElementNS(
    "urn:example:billing:v1",
    "b:Message"
);
message.appendChild(document.createTextNode(untrustedText));
root.appendChild(message);
```

Dữ liệu `untrustedText` được thêm như text node. Serializer sẽ escape các ký tự cần thiết trong XML text. Không tự HTML-encode nội dung XML; HTML entity rules và XML entity rules không hoàn toàn giống nhau. XML serializer cũng không làm nội dung an toàn khi sau đó được nhúng vào HTML, JavaScript hoặc URL; sink cuối cùng vẫn cần output handling tương ứng.

Nếu tạo XML bằng string builder, input có thể đóng text node, attribute hoặc cấu trúc document. Không dùng regex để thay `&`, `<`, `>` trong mọi context. Attribute cần được serialize bằng API attribute; text cần được thêm như text node. Với dữ liệu có cấu trúc, tạo DOM/object rồi serialize.

## 15. Canonicalization, chữ ký và encoding không thay thế validation

Các kiểm soát sau có mục tiêu khác nhau và cần phối hợp:

| Kiểm soát | Vai trò | Không giải quyết |
|---|---|---|
| Namespace validation | Xác định đúng vocabulary qua namespace URI + local name | Quyền của sender hoặc tính hợp lệ nghiệp vụ |
| XML Schema validation | Kiểm tra cấu trúc và kiểu theo schema tin cậy | XXE nếu parser vẫn cho external entity; authorization |
| Secure XML parsing | Hạn chế DTD/XXE và parser resource abuse | Tính đúng nghiệp vụ hoặc chữ ký hợp lệ |
| XML C14N | Tạo canonical bytes theo thuật toán | Sanitization, schema validation hoặc output encoding |
| XML Signature | Xác minh tính toàn vẹn và nguồn ký theo khóa | Quyền phê duyệt, freshness, replay hoặc node selection đúng |
| Domain validation | Kiểm tra quy tắc nghiệp vụ và miền giá trị | Safe serialization vào HTML/SQL/shell |
| Output serialization/encoding | Giữ dữ liệu ở đúng vai trò trong XML/HTML/JSON context | Authorization và tính hợp lệ nghiệp vụ |

Không đánh dấu một tài liệu là “safe” chỉ vì C14N thành công hoặc chữ ký hợp lệ. Cần kiểm tra namespace, schema, quyền, trạng thái và giới hạn tài nguyên trước khi thực hiện thao tác có tác động.

## 16. Ví dụ xuyên suốt: nhận hóa đơn XML có chữ ký

Giả sử một API nhận hóa đơn XML từ đối tác. Tài liệu có root `Invoice` trong namespace billing, chứa mã hóa đơn, tổng tiền và chữ ký XML.

**Tại network/API boundary:** giới hạn request bytes, timeout và Content-Type. Đọc bytes theo charset được hỗ trợ; từ chối encoding sai hoặc định dạng không phải XML theo hợp đồng.

**Tại XML parser:** dùng parser namespace-aware, tắt DTD/external entities và XInclude nếu không cần, chặn external schema access, áp dụng giới hạn depth/node/text. Không tải schemaLocation do đối tác gửi.

**Tại namespace/schema boundary:** kiểm tra root expanded name đúng namespace billing và version được hỗ trợ. Validate bằng XSD tin cậy; kiểm tra trường bắt buộc, kiểu tiền tệ, số tiền và cấu trúc chữ ký. Không dùng local-name-only XPath.

**Tại signature boundary:** dùng XML Signature library đã được duy trì; chỉ cho phép canonicalization/transform/algorithm nằm trong profile đối tác. Kiểm tra reference target, ID uniqueness và node được ký. Sau verify, giữ và sử dụng đúng node đã xác minh.

**Tại authorization/domain boundary:** xác minh đối tác được phép gửi hóa đơn cho tenant/tài khoản nào; kiểm tra mã hóa đơn chưa được xử lý, tổng tiền nằm trong giới hạn, currency được hỗ trợ và trạng thái workflow cho phép tiếp nhận. Chữ ký hợp lệ không tự cấp quyền phê duyệt.

**Tại persistence:** lưu các trường domain đã parse và metadata audit cần thiết. Không coi canonical XML string là bản ghi nghiệp vụ duy nhất; giữ bản gốc theo chính sách lưu trữ/bằng chứng nếu cần.

**Tại output boundary:** nếu trả hóa đơn dưới dạng XML, serialize bằng thư viện XML; nếu hiển thị trong HTML, dùng text API/template auto-escaping; nếu log, dùng structured logging và không ghi toàn bộ tài liệu nhạy cảm.

## 17. Kiểm thử namespace và canonicalization

Kiểm thử cần bao gồm các trường hợp hợp lệ, mơ hồ và khác biệt lexical:

- Cùng namespace URI/local name nhưng prefix khác nhau; ứng dụng phải xử lý tương đương theo hợp đồng.
- Cùng local name nhưng namespace URI khác; ứng dụng phải từ chối nếu namespace không được hỗ trợ.
- Default namespace trên element và attribute không prefix; xác nhận attribute vẫn không thuộc default namespace.
- Prefix rebinding trong subtree; xác nhận expanded name được đọc theo phạm vi khai báo.
- Namespace URI có khác biệt về case, scheme hoặc trailing slash; chỉ chấp nhận identifier được công bố.
- XPath sử dụng prefix mapping riêng; xác nhận không phụ thuộc prefix trong XML source.
- Tài liệu có `xsi:schemaLocation` trỏ tới nguồn ngoài; xác nhận parser/validator không tự tải ngoài chính sách.
- DTD, external entity, XInclude và entity expansion; xác nhận bị từ chối hoặc xử lý theo chính sách an toàn.
- Cùng node-set được canonicalize bằng đúng thuật toán; so sánh bytes/digest theo test vector của thư viện/chuẩn.
- C14N có/không comments, inclusive/exclusive và namespace context; xác nhận thuật toán đúng profile.
- Whitespace trong text node, thứ tự child element, CDATA và empty element; xác nhận không có bước trim/reorder tùy tiện.
- XML Signature reference ID trùng, reference ngoài dự kiến, transform không cho phép và signature wrapping; xác nhận verify và business logic cùng dùng một node.
- XML output chứa `&`, `<`, `>` và dấu nháy; xác nhận serializer tạo text/attribute đúng cấu trúc.

Đối với XML Signature, sử dụng test vector từ thư viện/chuẩn và kiểm thử integration bằng đúng parser, canonicalization algorithm, transform và profile production. Không chỉ so sánh chuỗi XML nhìn bằng mắt. Khi cập nhật parser hoặc thư viện signature, chạy lại regression suite cho namespace, canonical bytes, ID resolution và signature wrapping.

## 18. Lỗi thiết kế thường gặp

- So sánh `nodeName` hoặc prefix cố định thay vì namespace URI và local name.
- Chỉ so sánh `localName`, bỏ qua namespace URI.
- Giả định default namespace áp dụng cho thuộc tính không prefix.
- Giả định prefix luôn duy nhất hoặc không thể được khai báo lại trong subtree.
- URL-normalize namespace URI hoặc cố tải namespace URI để xác định vocabulary.
- Dùng XPath `local-name()` như cách bỏ qua mọi namespace.
- Tự viết C14N bằng string replacement, sort attribute hoặc xóa whitespace.
- Nghĩ C14N làm sạch XML, loại XXE hoặc xác nhận schema.
- Dùng sai inclusive/exclusive canonicalization hoặc tự đổi thuật toán khi verify lỗi.
- Pretty-print, trim text hoặc serialize/reparse giữa bước ký và xác minh.
- Xác minh chữ ký trên một node nhưng business logic đọc node khác.
- Cho phép ID trùng hoặc reference URI/transform không giới hạn.
- Bật DTD/external entity/schema retrieval cho XML không tin cậy.
- Dùng chữ ký hợp lệ làm bằng chứng duy nhất về quyền và trạng thái nghiệp vụ.
- Nối chuỗi để tạo XML output hoặc nhúng XML trực tiếp vào HTML mà không xử lý sink.

## 19. Checklist thiết kế

- [ ] Parser chạy ở namespace-aware mode và dùng parser được duy trì.
- [ ] Tên phần tử/thuộc tính được kiểm tra bằng namespace URI + local name.
- [ ] Default namespace và attribute không prefix được xử lý đúng.
- [ ] Prefix rebinding và QName-valued content được hiểu theo namespace context.
- [ ] Namespace URI được so khớp đúng hợp đồng; không tự URL-normalize hoặc dereference.
- [ ] XPath dùng namespace mapping do ứng dụng khai báo và bind biến cho giá trị động.
- [ ] Schema được cung cấp từ nguồn tin cậy; không tự tải external schema theo input.
- [ ] DTD, external entities, XInclude và external access bị tắt nếu không cần.
- [ ] Có giới hạn bytes, depth, node count, text size và thời gian parse/validation.
- [ ] C14N dùng thư viện và đúng algorithm URI/profile; không tự triển khai.
- [ ] Hiểu khác biệt inclusive/exclusive, comments và namespace context cho node-set được ký.
- [ ] XML Signature kiểm tra reference/ID uniqueness và business logic dùng đúng node đã verify.
- [ ] Signature verification đi kèm authorization, freshness và replay checks.
- [ ] XML output được tạo bằng DOM/serializer; output HTML/JSON/log xử lý theo sink riêng.
- [ ] Có regression/integration tests cho namespace, C14N, XXE, XSW và XML Signature.

Namespace và canonicalization là hai cơ chế nền tảng nhưng giải quyết hai bài toán khác nhau. Namespace xác định đúng tên trong vocabulary XML; C14N tạo byte representation chuẩn cho một node-set theo thuật toán được chọn. Hãy parse XML an toàn, kiểm tra expanded name, dùng schema và namespace mapping đáng tin cậy, rồi áp dụng C14N qua thư viện đúng profile khi ký/xác minh. Luôn ràng buộc node đã xác minh với node được xử lý và tiếp tục kiểm tra authorization, freshness, domain rules cùng output handling tại các boundary tiếp theo.
