# Entity expansion: hiểu cơ chế mở rộng thực thể XML và phòng ngừa XXE, XML bomb

> **Chương:** XML và XXE  
> **Bài học:** Entity expansion  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **XML entity**, **entity reference** và **entity expansion** trong XML parser; phân biệt thực thể định nghĩa sẵn, numeric character reference, general entity và parameter entity.
2. Hiểu vai trò **DOCTYPE/DTD**, external subset và cách một XML parser có thể tải nội dung bên ngoài hoặc nhân rộng nội dung bên trong.
3. Phân biệt **XXE** (XML External Entity), **entity expansion denial of service (DoS)**, các biến thể khuếch đại dạng lũy thừa/tuyến tính, XInclude và các cơ chế XML liên quan.
4. Thiết kế chính sách **không nhận DTD/entity tùy biến khi không cần**, hoặc có parser/processing pipeline giới hạn chặt nếu giao thức bắt buộc cần DTD.
5. Cấu hình và kiểm thử an toàn với **Python defusedxml/lxml**, **Java JAXP** và **.NET XmlReader**, không nhầm "không gọi network" với "không có expansion DoS".
6. Xây các **test fixtures nhỏ, có kiểm soát** để kiểm tra parser settings, lỗi, resource limits và quyền network/filesystem mà không tạo payload làm cạn kiệt máy.
7. Kết nối entity expansion với việc phân quyền, XML schema validation, XPath/XQuery, file upload, SOAP/SAML, xử lý queue và các ranh giới injection khác.

## 1. Entity expansion là gì?

Trong XML, một **entity** đại diện cho một đơn vị nội dung có thể được tham chiếu tại vị trí mà XML grammar cho phép. Khi XML parser gặp một **entity reference**, nó có thể **thay thế tham chiếu đó bằng nội dung mà entity đại diện**, tùy loại entity, ngữ cảnh và cấu hình parser.

Ví dụ XML cơ bản với những entity có sẵn:

```xml
<note>
  <text>Tom &amp; Jerry</text>
</note>
```

Trong nội dung text, `&amp;` biểu diễn ký tự `&`. Đây là một ví dụ **entity reference thường xuyên và hợp lệ** trong XML.

XML cũng cho phép **general entity do document/DTD định nghĩa**:

```xml
<!DOCTYPE note [
  <!ENTITY greeting "Xin chào">
]>
<note>
  <text>&greeting;, bạn!</text>
</note>
```

Nếu parser **cho phép DTD và expansion** ở ngữ cảnh này, giá trị text có thể trở thành:

```text
Xin chào, bạn!
```

Điều đó giải thích cơ chế. Tuy nhiên, với ứng dụng nhận XML chưa đáng tin, một chính sách thường phù hợp hơn là **từ chối DOCTYPE và entity tùy biến ngay từ đầu**. Ví dụ trên không phải khuyến nghị bật DTD để xử lý dữ liệu người dùng.

**Entity expansion trở thành vấn đề bảo mật** khi một tài liệu có thể làm parser xử lý lượng nội dung/tài nguyên vượt xa dữ liệu đầu vào, hoặc tải/tham chiếu tới tài nguyên mà nguồn XML không được phép điều khiển.

## 2. XML parser là interpreter có cấu trúc riêng

Một XML document có cú pháp được quy định, ví dụ:

- **Elements:** `<invoice>...</invoice>`.
- **Attributes:** `<item code="A1">`.
- **Text content:** nội dung giữa các tags.
- **Character references:** `&#65;` hoặc `&#x41;` có thể biểu diễn một ký tự.
- **Predefined entities:** `&lt;`, `&gt;`, `&amp;`, `&quot;`, `&apos;`.
- **DOCTYPE/DTD:** có thể mô tả cấu trúc, entity declarations và external subsets.
- **General entities:** tham chiếu bởi dạng `&name;` trong những vị trí hợp lệ.
- **Parameter entities:** tham chiếu bởi dạng `%name;` trong **DTD**, không phải text content XML thông thường.

Trong một pipeline thực tế, tài liệu có thể được:

1. Nhận qua HTTP, queue, upload hoặc API bên thứ ba.
2. Giải mã bytes/charset theo XML declaration và parser.
3. Đọc XML declaration, DOCTYPE và DTD nếu được cho phép.
4. Thay thế entity references và xây SAX events/DOM tree hoặc một representation khác.
5. Validate schema, chạy XPath/XSLT, ánh xạ object và lưu dữ liệu.
6. Tạo phản hồi cho người dùng hoặc ghi log/artifact.

Nguy cơ entity expansion nằm **bên trong quá trình parse**, có thể phát sinh **trước khi ứng dụng lấy được DOM hoặc validate theo schema**. Vì thế, chỉ kiểm tra độ dài các trường sau khi parse có thể đã quá muộn.

## 3. Ranh giới tin cậy: từ XML bytes đến tài nguyên của process

```text
Untrusted XML
(upload / API / queue / partner document)
                 |
                 v
          XML parser configuration
                 |
         +-------+--------+
         |                |
         v                v
      DTD/entity        DTD/entity bị
      được phép         cấm/giới hạn
         |                |
         v                v
 Internal expansion    Parsing theo policy
   / external load          |
         |                  |
    +----+-----+            |
    |          |            |
    v          v            v
CPU/memory   File/network   XML object
 exhaustion  access         thuộc contract
    |          |            |
    +----+-----+------------+
         |
         v
  Application / schema / XPath /
  report / API response
```

**Ai quyết định entity definitions?** Nếu người gửi XML có thể chèn `DOCTYPE` hoặc tham chiếu external entities, họ có thể ảnh hưởng nhiều hơn dữ liệu của phần tử XML.

**Process parser có quyền gì?** Nếu parser chạy với quyền đọc file nhạy cảm, network nội bộ hoặc secret-bearing credentials, chính sách external entity quá rộng có thể vượt qua ranh giới quyền.

**Parser tốn bao nhiêu tài nguyên?** Nếu một XML document nhỏ làm mở rộng ra nội dung rất lớn, bộ nhớ/CPU có thể bị dùng quá giới hạn trước khi nghiệp vụ phát hiện.

Đây là lý do parser settings, resource quotas và authorization cần được đặt tại **đường vào XML**, không dựa vào hậu kiểm của controller.

## 4. Các loại entity cần phân biệt

| Loại | Ví dụ khái niệm | Đặc điểm bảo mật |
|---|---|---|
| **Predefined entity** | `&amp;`, `&lt;` | Một phần XML cơ bản, thường không cần custom DTD |
| **Numeric character reference** | `&#65;` / `&#x41;` | Biểu diễn ký tự; không phải cơ chế tự tạo DTD entity |
| **Internal general entity** | `<!ENTITY hello "Xin chào">` | Có thể tạo expansion và khuếch đại khi tham chiếu lồng |
| **External general entity** | `<!ENTITY x SYSTEM "URI">` | Có khả năng truy cập nội dung URI nếu parser cho phép |
| **Internal parameter entity** | `<!ENTITY % p "...">` | Dùng trong DTD, có thể góp phần mở rộng/định nghĩa cấu trúc DTD |
| **External parameter entity** | `<!ENTITY % p SYSTEM "URI">` | Có thể khiến parser tải external DTD content nếu được phép |
| **External DTD subset** | `<!DOCTYPE root SYSTEM "URI">` | Parser có thể tải schema/entity declarations từ ngoài |
| **Unparsed entity** | Entity có notation/NDATA | Không được expansion như parsed text thông thường; vẫn cần kiểm soát nguồn/ứng dụng xử lý |

Một số loại có ràng buộc theo XML specification và parser API. Ví dụ **external general entities không được dùng trực tiếp trong attribute values** theo grammar/XML well-formedness, nhưng internal entity hoặc character reference trong attribute vẫn có những quy tắc xử lý riêng.

**Đừng đánh đồng mọi dấu `&...;` với XXE.** XML sẽ luôn có những ký hiệu chuẩn như `&amp;`; chính sách phòng vệ thường tập trung vào **DOCTYPE, entity declarations tùy biến, external resource resolution và giới hạn amplification**.

## 5. DOCTYPE và DTD được dùng để làm gì?

DTD (Document Type Definition) là một cơ chế khai báo cấu trúc/kiểu nội dung XML lâu đời. XML có thể chứa:

- **Internal subset** nằm trong DOCTYPE của document.
- **External subset** được chỉ định bởi URI, có thể chứa declarations.
- **Entity declarations** cho phép tái sử dụng nội dung.
- Những ràng buộc về elements/attributes trong ngôn ngữ DTD.

Ví dụ DTD nội bộ nhỏ:

```xml
<!DOCTYPE catalog [
  <!ELEMENT catalog (item*)>
  <!ELEMENT item (#PCDATA)>
  <!ENTITY brand "Demo">
]>
<catalog>
  <item>&brand;</item>
</catalog>
```

Nếu hệ thống cần nhận tài liệu XML đơn giản theo contract như:

```xml
<catalog>
  <item>Demo</item>
</catalog>
```

thì **không có lý do để cho phép DOCTYPE** từ nguồn không tin cậy. Một quyết định thiết kế tốt là **bất cứ tài liệu nào có DOCTYPE đều bị từ chối**, thay vì cố phân tích rồi "lọc những entity trông nguy hiểm".

**DTD không đồng nghĩa XML Schema (XSD).** XSD có thể kiểm tra cấu trúc/kiểu dữ liệu nhưng việc **nạp XSD/import/include** cũng có chính sách tài nguyên riêng. Chuyển từ DTD sang XSD không tự làm mọi external resource access an toàn.

## 6. Internal entity expansion: cơ chế nhân rộng nội dung

Một internal entity có thể tham chiếu các entity khác, làm một đoạn XML nhỏ đại diện cho nội dung dài hơn.

Ví dụ **rất nhỏ**, chỉ để minh họa:

```xml
<!DOCTYPE data [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;">
  <!ENTITY c "&b;&b;">
]>
<data>&c;</data>
```

Nếu expansion được bật, `&c;` tương ứng bốn lần `ha`. Đây chưa phải payload phá hoại và không nên tăng nhiều tầng để thử trên hệ thống không được kiểm soát.

Mô hình khái niệm:

```text
a -> "ha"           (2 ký tự)
b -> a + a          (4 ký tự)
c -> b + b          (8 ký tự)
```

Mỗi tầng có thể nhân nội dung tầng trước. Với hệ số nhân `k` sau `n` tầng, độ dài khai triển lý thuyết có thể tỷ lệ với `k^n`, dù tổng kích thước DTD gốc tăng chậm hơn rất nhiều.

Cần phân biệt **kích thước XML input bytes** với **kích thước text/DOM/objects sau expansion**. Giới hạn upload 1 MB không đủ nếu parser vẫn cho phép expansion không bị kiểm soát.

## 7. Exponential entity expansion và "Billion Laughs"

Tên **Billion Laughs** thường dùng để mô tả một lớp **XML entity expansion bomb** trong đó nhiều entity nội bộ lồng nhau tạo **amplification rất lớn** khi được triển khai.

Cơ chế:

1. DTD định nghĩa một entity nhỏ.
2. Entity ở cấp sau tham chiếu entity trước nhiều lần.
3. Số lượng ký tự/đoạn text được sinh ra tăng lũy thừa theo độ sâu.
4. Parser hoặc downstream DOM builder tiêu thụ CPU và bộ nhớ rất lớn.
5. Hệ thống có thể chậm, hết tài nguyên, timeout hoặc ảnh hưởng request khác.

Điểm khác với một input XML rất dài thông thường: **payload gửi lên có thể nhỏ**, nhưng chi phí xử lý phát sinh có thể lớn hơn đáng kể.

Trong kiểm thử phòng vệ, **không cần tạo bom có độ khuếch đại cực đại**. Một DTD hai tầng như phần trước là đủ để xác nhận parser **có chấp nhận DOCTYPE và expansion hay không**. Các giới hạn tài nguyên có thể được kiểm thử bằng **fixture đã tính toán trước, nhỏ, trong sandbox có quota**, không phải dữ liệu có chủ đích làm treo server.

**Giải pháp ưu tiên là không cho phép DTD/entity declarations không cần thiết**, thay vì kỳ vọng giới hạn memory chung sẽ cứu parser khi bị buộc expansion.

## 8. Quadratic blowup: khuếch đại không nhất thiết cần nhiều tầng

Một biến thể khác là **khai báo một entity nội bộ dài** rồi tham chiếu entity đó **nhiều lần** trong document. Chi phí có thể tăng mạnh do lặp lại nội dung, ngay cả khi không có chuỗi entity lồng nhau sâu.

Khái niệm:

```text
Entity "block" = một chuỗi lớn
Document text  = &block; &block; &block; ... nhiều lần
Expanded text  = N lần kích thước block
```

Với một entity kích thước `L` ký tự và `N` tham chiếu, lượng text tạo ra có thể xấp xỉ `N × L`, chưa tính chi phí DOM objects, copying, normalization và downstream processing.

Tên "quadratic" gắn với cách chọn đồng thời kích thước khai báo và số lần lặp tăng theo input budget trong một số kiểu attack. Không phải mọi tài liệu lặp entity đều có độ phức tạp đúng `O(n²)` với mọi parser.

Biện pháp:

- Giới hạn **tổng ký tự sau expansion**.
- Giới hạn số reference/entity replacements.
- Giới hạn depth/nesting và DTD/entity declarations.
- Giới hạn tổng XML size, parse time, memory và concurrency.
- Ưu tiên **cấm DTD** nếu tài liệu không cần entity tùy biến.

## 9. XML bomb không đồng nghĩa XXE

**XXE** là rủi ro phát sinh khi parser xử lý **external entity/resource reference** từ XML không đáng tin, có thể dẫn đến đọc file, SSRF, rò rỉ dữ liệu hoặc DoS.

**Entity expansion DoS** có thể xảy ra chỉ với **internal entities**, không cần truy cập file hay network.

| Thuộc tính | Internal expansion DoS | XXE/external entity |
|---|---|---|
| Cần external URI? | Không | Thường có external entity/DTD reference |
| Nguy cơ chính | CPU, memory, request starvation | File/network access, SSRF, tiết lộ thông tin, DoS |
| Network disabled có đủ? | **Không** | Giảm external network, nhưng chưa chắc chặn local file |
| Cấm DOCTYPE có ích? | **Có** | **Có** với nhiều vector DTD-based XXE |
| Chỉ tắt external entity có đủ? | **Không** | Có thể ngăn một số hướng XXE nhưng không internal expansion |
| Quotas quan trọng? | **Rất quan trọng** | Cũng quan trọng |
| Hậu kiểm schema có đủ? | Không | Không |

Một ứng dụng có thể **chặn HTTP requests ra ngoài nhưng vẫn bị entity expansion DoS**. Ngược lại, một ứng dụng có giới hạn bộ nhớ vẫn có thể **lộ file** nếu external resolution được phép.

Phòng vệ cần đi từ **parser capabilities** và **process privileges**, không chỉ một network firewall.

## 10. External general entity: URI trở thành một khả năng truy cập

Ví dụ khái niệm, **không dùng để truy cập tài nguyên thật**:

```xml
<!DOCTYPE message [
  <!ENTITY externalInfo SYSTEM "https://example.invalid/demo.txt">
]>
<message>&externalInfo;</message>
```

Nếu một parser được cấu hình để **resolve external general entity**, nó có thể cố lấy nội dung URI rồi sử dụng kết quả ở vị trí reference, tùy XML processor, protocol handler và chế độ validation.

Những rủi ro cần đánh giá:

- Truy cập file nội bộ ngoài scope nếu resolver cho phép local file.
- Gửi network request từ server tới đích không được phép.
- Đưa nội dung resource nhạy cảm vào XML tree/output/log/error.
- Làm chậm parser bởi tài nguyên không phản hồi hoặc trả dữ liệu lớn.
- Khác biệt giữa môi trường local/staging/production và quyền network.
- Các redirect/protocol handlers của resolver có thể làm phạm vi đích thay đổi.

**Ví dụ URI dùng domain `example.invalid`** chỉ để giải thích ngữ nghĩa, không giả định parser nào cũng thực hiện network request; hành vi phụ thuộc cấu hình.

Biện pháp đơn giản khi external references không phải yêu cầu nghiệp vụ: **tắt DTD/external entity resolution và kiểm thử nó thực sự bị từ chối**.

## 11. External parameter entity và external DTD subset

DTD có cơ chế **parameter entity** được tham chiếu dạng `%name;` trong DTD, và một document có thể chỉ đến **external DTD subset**.

Ví dụ nhận diện cú pháp, không yêu cầu truy cập:

```xml
<!DOCTYPE message SYSTEM "https://example.invalid/message.dtd">
<message>Hello</message>
```

Một parser có thể tải external DTD vì:

- Validation yêu cầu DTD declarations.
- Parser được cấu hình load external subset.
- Một parameter entity trong DTD trỏ tới resource ngoài.
- Thư viện/template/framework có default features khác kỳ vọng.

Một lỗi bảo vệ thường gặp là chỉ tắt **external general entities** nhưng vẫn cho phép **external parameter entities hoặc external DTD loading**. Ngược lại, việc tắt các external references mà vẫn cho phép nội bộ có thể để lọt **expansion DoS**.

Khi thiết kế XML entrypoint, cần quyết định **cả ba**:

1. Có chấp nhận **DOCTYPE** không?
2. Có chấp nhận **internal/custom entity** không?
3. Có cho phép **external general, parameter entities và external DTD subset** không?

Với dữ liệu XML API thông thường, câu trả lời khuyến nghị là **không cần cả ba khả năng này**.

## 12. Parameter entity khác general entity

Phân biệt đúng ngữ cảnh giúp tránh những bài test hoặc config giả an toàn:

| Đặc điểm | General entity | Parameter entity |
|---|---|---|
| Cú pháp tham chiếu | `&name;` | `%name;` |
| Ngữ cảnh chính | Nội dung XML/DTD ở vị trí cho phép | DTD |
| Có loại internal/external? | Có | Có |
| Liên quan expansion? | Có | Có trong quá trình xử lý DTD |
| Liên quan XXE? | External general entities | External parameter entities |
| Cách xử lý chính | Policy parser về DTD/entities | Policy parser về DTD/parameter/external DTD |

Một số parser APIs phơi bày settings riêng cho `external-general-entities` và `external-parameter-entities`. **Chỉ tắt một setting** chưa đủ khi chính sách yêu cầu không có external resource resolution.

Tùy XML standard và vị trí declarations, parameter entity có những giới hạn grammar riêng. Không cố suy từ một ví dụ XML ngắn rằng parser sẽ xử lý mọi tham chiếu theo cùng một quy tắc.

## 13. XML predefined entities vẫn phải hoạt động trong tài liệu cơ bản

Ngay cả khi ứng dụng **cấm DOCTYPE**, XML thường cần nhận các entity chuẩn:

```xml
<person>
  <name>A &amp; B</name>
  <note>3 &lt; 5</note>
  <quote>&quot;Đã duyệt&quot;</quote>
</person>
```

Điều cần đạt:

- Input không có DOCTYPE và dùng `&amp;` hoặc numeric character references vẫn parse đúng.
- Custom entity declarations do người gửi chèn bị từ chối theo policy.
- Undeclared custom entity như `&unknown;` thường tạo lỗi XML well-formedness trong chế độ XML phù hợp, không được âm thầm coi như HTML entity tùy ý.
- Các ký tự không hợp lệ trong XML 1.0/1.1, encoding errors hoặc malformed references phải bị xử lý theo contract.

**Không dùng regex thay `&amp;` bằng `&` trước khi parse** để "tránh entity". Điều đó có thể làm hỏng XML và không kiểm soát entity expansion thực sự.

Thư viện XML parser đúng chuẩn sẽ xử lý những reference chuẩn; nhiệm vụ của ứng dụng là **kiểm soát DTD/custom entities và resource amplification**.

## 14. Numeric character references không phải DTD macro vô hạn

Các reference như:

```xml
<data>&#65; &#x42; &amp;</data>
```

thường tương ứng các ký tự `A`, `B` và `&` trong nội dung text.

Khác với custom entity lồng nhau, một numeric character reference trực tiếp chỉ biểu diễn một Unicode character hợp lệ theo XML. Nó không định nghĩa một macro có thể tham chiếu lặp **entity khác**.

Tuy nhiên:

- Input có thể chứa **rất nhiều** character references; giới hạn tổng XML length và parse resources vẫn cần.
- Một chuỗi sau khi parse có thể được đưa vào interpreter khác như HTML, XPath hoặc SQL; vẫn phải encode/bind theo sink mới.
- Không đưa text đã decode vào một XML parser **lần thứ hai** như raw source nếu không kiểm soát.
- XML character constraints và normalization cần được xử lý bằng parser được duy trì.

Entity expansion defense không đồng nghĩa cấm mọi ký tự `&`, vì như thế sẽ phá dữ liệu XML hợp lệ.

## 15. CDATA không tự cấp quyền mở rộng entity

CDATA cho phép chứa nhiều ký tự như text literal mà không được diễn giải như markup thường:

```xml
<message><![CDATA[&custom; <tag>literal</tag>]]></message>
```

Trong CDATA section, chuỗi `&custom;` được giữ như nội dung literal theo quy tắc XML, không được thay bằng một entity ở bước parse CDATA như content thường.

Nhưng:

1. CDATA **không ngăn DOCTYPE** ở phần khác của document.
2. CDATA không làm external entity resolution bị tắt khi parser vẫn cho phép DTD.
3. Một ứng dụng có thể lấy text từ CDATA rồi **đưa vào XML/HTML/template parser khác** về sau.
4. CDATA trong XML source cần xử lý delimiter `]]>` phù hợp nếu ứng dụng tự dựng XML.

Đừng dùng thủ thuật "bọc toàn bộ input trong CDATA" như cách vá một XML endpoint đang nhận DOCTYPE/external entity. Sửa **parser configuration và data flow** mới đúng điểm phát sinh.

## 16. Không phải mọi XML injection đều là entity expansion

XML có nhiều bề mặt khác nhau:

- **XXE:** external entity/DTD resource resolution.
- **Entity expansion DoS:** custom entity tạo nội dung khổng lồ.
- **XPath/XQuery injection:** user input bị ghép thành expression truy vấn XML.
- **XSLT injection/unsafe stylesheet loading:** nguồn stylesheet hoặc extension functions được trao quyền ngoài hợp đồng.
- **XInclude:** nạp nội dung XML/text qua include directives khi được bật và thực thi.
- **XML schema import/include resolution:** validator nạp tài liệu định nghĩa từ URL.
- **XML signature wrapping:** lỗi logic chọn node/đối tượng sau signature validation.
- **XML parser bugs:** các lỗi triển khai ngoài mô hình entity chuẩn.

**Tắt DTD/entities không tự ngăn XPath injection** nếu ứng dụng sau đó ghép XML text vào expression; tương tự XPath variable binding không tắt XXE.

Mỗi parser và processing stage có **capabilities và input contract riêng**. Thực hiện hardening ở tất cả nơi XML/URI/expression được diễn giải.

## 17. XInclude: cơ chế riêng, không đồng nghĩa entity

XInclude là cơ chế để kết hợp nội dung XML từ nguồn khác khi ứng dụng/parser **thực hiện XInclude processing**.

Dữ liệu có thể có một include element (cú pháp minh họa):

```xml
<document xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="https://example.invalid/chapter.xml" />
</document>
```

Điểm quan trọng:

- Một XML parser thông thường **không nhất thiết tự thực thi XInclude** chỉ vì thấy `xi:include`.
- Một chương trình có thể gọi **bước XInclude riêng sau parse**.
- Khi bước đó được bật, `href` có thể liên quan file/network access và tính toàn vẹn dữ liệu.
- Tắt DTD/external entities **không luôn tắt** XInclude.
- Trong Java DOM, `setXIncludeAware(false)` là một cài đặt defense-in-depth khi parser hỗ trợ; vẫn phải review các bước xử lý XInclude độc lập.

Nếu ứng dụng không cần XInclude, đừng kích hoạt nó. Nếu cần, cấp **resolver với allowlist và quyền tối thiểu** thay vì cho phép bất kỳ URI.

## 18. XSD validation và XML transformations có thể nạp tài nguyên ngoài

Một pipeline có thể tắt external entities ở parse đầu tiên nhưng vô tình tải nguồn ngoài trong bước tiếp theo:

```text
Parse XML với settings an toàn
            |
            v
Validate XSD
            |
        schemaLocation/import/include?
            |
            v
Load external schema nếu policy cho phép
            |
            v
XSLT transform
            |
         import/include/document()?
            |
            v
XPath/XQuery/business logic
```

Những bước này cần cấu hình **riêng theo API/library**:

- XSD validator chỉ nên sử dụng **trusted schema được cấu hình**; không lấy raw schemaLocation từ document để tự tải URI ngoài.
- XSLT stylesheet phải là nguồn đáng tin; xem external import/include, document functions và extensions.
- XML catalogs có thể ánh xạ URI sang tài nguyên đã pin/duyệt.
- Process chạy với filesystem/network permissions tối thiểu.
- Resource quotas và logging/redaction áp dụng cho cả pipeline.

Không đủ nếu chỉ thấy một `DocumentBuilderFactory` an toàn rồi kết luận **mọi bước parse/validate/transform XML** đều an toàn.

## 19. Vì sao "không có network" chưa đủ?

Tắt network egress giúp hạn chế một số đường external reference/SSRF, nhưng:

- **Internal entity expansion không cần network**.
- External resolver có thể hỗ trợ **local file paths**.
- Dữ liệu có thể bị đưa ra **logs, API responses hoặc artifacts** mà không cần kết nối trực tiếp từ parser.
- Parser có thể tốn CPU/memory chỉ từ cấu trúc tài liệu.
- Một thư viện có thể dùng cache/resource handlers khác hoặc được chạy trong môi trường khác.
- Việc network request bị block không nhất thiết xảy ra **trước khi parser đã tốn nhiều tài nguyên**.

Do đó cần **parser policy**, quyền filesystem/network, quotas và kiểm thử thực tế cùng nhau.

**Least privilege giảm blast radius, nhưng không thay việc từ chối DTD/entity khi chức năng không cần.**

## 20. Defense hierarchy: ưu tiên loại bỏ DTD ở boundary

Một thứ tự triển khai có ích:

1. **Không nhận XML nếu không cần**: JSON/protocol data có schema có thể phù hợp hơn cho một số API, nhưng cũng cần input limits/schema validation.
2. **Nếu cần XML nhưng không cần DTD**: cấu hình parser **cấm DOCTYPE**; không resolve external entities/DTD.
3. **Nếu cần một phần DTD từ nguồn tin cậy**: đừng cho user tự chỉ định DTD; cung cấp DTD/catalog được kiểm soát, chặn external network/file resolution ngoài policy.
4. **Giới hạn parser**: tổng bytes, entities, expansion chars, depth, node count, attributes, time, memory.
5. **Giới hạn process**: account ít quyền, network deny, CPU/memory quotas, concurrency/rate limiting.
6. **Bảo vệ downstream**: validate XML schema và authorization; output encoding, XPath bind, không tin data đã parse như code.
7. **Test và quan sát**: verify config thực, hành vi parser, các đường HTTP/queue/upload và khi nâng thư viện.

**Thứ tự này có ý nghĩa.** Cấm DTD tại parser có thể loại bỏ phần lớn bề mặt entity expansion ngay từ nguồn, còn chỉ giới hạn request size là một lớp phụ trợ yếu hơn.

## 21. Parser configuration: những cài đặt nào cần biết?

Không có **một flag chuẩn dùng chung cho mọi XML parser**. Những capability thường cần kiểm tra:

| Capability | Chính sách với XML không cần DTD |
|---|---|
| Accept DOCTYPE | **Disable / reject** |
| Process internal general entities | Không chấp nhận custom declarations |
| Resolve external general entities | **Disable** |
| Resolve external parameter entities | **Disable** |
| Load external DTD | **Disable** |
| XInclude processing | **Disable** nếu không cần |
| Load external XSD/schema | **Disable hoặc allowlist trusted schemas** |
| XSLT external imports/stylesheets | **Disable hoặc trusted resolver** |
| Entity expansion count/size | Giới hạn nếu parser cung cấp |
| Document depth/nodes/attributes | Giới hạn theo nghiệp vụ |
| Timeout, CPU, memory, output | Giới hạn ngoài parser |

Một số API có option tên `resolve_entities`, `load_dtd`, `no_network`, `DtdProcessing`, `XMLConstants.ACCESS_EXTERNAL_DTD` hoặc các SAX feature URIs. Mỗi option có **ngữ nghĩa và phạm vi áp dụng khác nhau**.

**Fail closed:** nếu runtime/parser không hỗ trợ cài đặt bảo vệ bắt buộc, ứng dụng không nên âm thầm bỏ qua exception rồi tiếp tục parse tài liệu không tin cậy.

## 22. Python: sử dụng defusedxml cho XML không tin cậy

Trong Python, những API XML tiêu chuẩn và thư viện mở rộng có behavior khác nhau theo phiên bản/parser backend. Với XML chưa tin cậy, thư viện `defusedxml` cung cấp các wrapper có chính sách chống DTD/entity/external resolution rõ ràng.

Ví dụ với ElementTree:

```python
from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

MAX_XML_BYTES = 128_000

class InvalidXml(ValueError):
    pass

def parse_product_xml(raw: bytes):
    if type(raw) is not bytes:
        raise InvalidXml("Expected XML bytes")
    if not (1 <= len(raw) <= MAX_XML_BYTES):
        raise InvalidXml("XML size is out of range")

    try:
        root = SafeET.fromstring(
            raw,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True
        )
    except (DefusedXmlException, ParseError) as exc:
        raise InvalidXml("Invalid or unsupported XML") from exc

    if root.tag != "product":
        raise InvalidXml("Unexpected root element")

    return root
```

**Các điểm cần hiểu:**

- `forbid_dtd=True` từ chối DOCTYPE nếu thư viện/API hiện hành hỗ trợ các flags này.
- `forbid_entities=True` từ chối entity declarations tùy biến.
- `forbid_external=True` từ chối external entity references.
- Giới hạn `MAX_XML_BYTES` giúp hạn chế kích thước input nhưng **không thay parser hardening**.
- `ParseError` và các lỗi bảo mật được map sang thông báo chung; không trả raw parser exception hoặc nội dung XML cho client.
- Sau parse vẫn cần **giới hạn số nodes, độ sâu và dữ liệu text**, schema/authorization theo use case.
- Code minh họa yêu cầu dependency `defusedxml` được cài đặt và pin/test version.

Không nên kết luận rằng mọi parser built-in Python đều bị XXE theo một cách giống nhau. Kiểm tra **thư viện, phiên bản và path XML cụ thể**. Dùng một API được thiết kế cho dữ liệu không tin cậy giúp tránh dựa vào default khó kiểm soát.

## 23. Python/lxml: resolve_entities=False chưa phải toàn bộ policy

Với lxml/libxml2, XML parser có nhiều option. Ví dụ **hạn chế external entity resolution**:

```python
from lxml import etree

parser = etree.XMLParser(
    resolve_entities=False,
    load_dtd=False,
    no_network=True,
    huge_tree=False
)

root = etree.fromstring(xml_bytes, parser=parser)
```

Cần hiểu kỹ:

- `resolve_entities=False` hạn chế việc thay thế entity references; **không nhất thiết có nghĩa mọi DOCTYPE đều bị từ chối**.
- `load_dtd=False` tránh tự tải external DTD trong ngữ cảnh parser tương ứng; không thay kiểm tra XSD/XInclude/XSLT.
- `no_network=True` hạn chế network resource fetching; **không phải một chính sách chặn mọi local file reference**.
- `huge_tree=False` không bật chế độ bỏ bớt giới hạn cho tài liệu rất lớn; **không tự đưa ra quota nghiệp vụ đầy đủ**.
- Parser có thể **giữ entity-reference nodes** hoặc trả lỗi tùy content/settings, nên tầng ứng dụng không được giả định output sẽ tương đương XML đã expansion.
- Nếu contract là không cho DTD, phải bảo đảm document có DOCTYPE bị **reject theo policy**, không chỉ hy vọng `resolve_entities=False` đã ngăn mọi thứ.

Với XML chưa tin cậy mà **không yêu cầu những khả năng lxml riêng**, ưu tiên parser chặn DTD/entity theo mô hình rõ như `defusedxml`. Nếu bắt buộc dùng lxml, cần test parser/DTD policy thực tế, cấm network/file resolution bằng resolver được kiểm soát và kiểm tra mọi bước xử lý sau parse.

**Không bật `huge_tree=True` chỉ để "cho file lớn parse được"** khi chưa có thiết kế quotas và threat model.

## 24. Java/JAXP: DocumentBuilderFactory chặn DOCTYPE

Java XML APIs có nhiều factories, mỗi factory phục vụ một stage. Ví dụ DOM parser theo chính sách **không nhận DOCTYPE**:

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class SafeXml {
    public static Document parse(byte[] xml) throws Exception {
        if (xml == null || xml.length == 0 ||
            xml.length > 128_000) {
            throw new IllegalArgumentException("Invalid XML size");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);

        // Feature cụ thể thường được hỗ trợ bởi Xerces/JAXP:
        // Không nhận bất kỳ DOCTYPE nào từ input.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );

        // Defense in depth; các API/implementation có thể khác.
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
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );

        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        // Không cung cấp EntityResolver mở file/network tùy ý.
        return builder.parse(new ByteArrayInputStream(xml));
    }
}
```

**Giải thích quan trọng:**

1. `disallow-doctype-decl` là biện pháp mạnh khi document **không cần DTD**; đây là feature URI thường dùng trong hệ parser tương thích, **không phải tên feature được mọi provider JAXP đảm bảo**.
2. `external-general-entities`, `external-parameter-entities` và `load-external-dtd` là các defense bổ sung, nhưng **cấm DOCTYPE** mới là chính sách chính của ví dụ.
3. `FEATURE_SECURE_PROCESSING` có thể kích hoạt các giới hạn của provider; không nên xem đây là cách duy nhất để chặn XXE/DoS.
4. `setExpandEntityReferences(false)` thay đổi hành vi DOM representation và **không được xem là biện pháp chặn XXE hoàn chỉnh** nếu thiếu các settings trước.
5. `setXIncludeAware(false)` ngăn XInclude processing khi provider hỗ trợ; phải xem các bước XInclude khác trong pipeline.
6. `ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` cấm truy cập external DTD/schema đối với những API/provider tuân theo các thuộc tính tương ứng.
7. Nếu `setFeature`/`setAttribute` cần thiết **ném exception vì không được hỗ trợ**, phải **dừng khởi tạo parser** thay vì catch rồi bỏ qua.
8. Một `DocumentBuilderFactory` an toàn không tự cấu hình `SAXParserFactory`, `XMLInputFactory`, `SchemaFactory`, `TransformerFactory` hay một thư viện XML riêng.

Snippet minh họa yêu cầu Java runtime/provider hỗ trợ những settings; deployment thật phải kiểm thử cùng phiên bản và XML processing stack.

## 25. Java/SAX: streaming không tự ngăn XXE

SAX phát events khi parse thay vì dựng toàn bộ DOM, nên có thể tiết kiệm bộ nhớ cho một số workload. Nhưng nếu parser SAX chấp nhận DTD/external entities, streaming **không tự loại bỏ rủi ro**.

Ví dụ cấu hình SAX parser khi không cần DTD:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;

SAXParserFactory factory = SAXParserFactory.newInstance();

factory.setNamespaceAware(true);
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
factory.setFeature(
    "http://apache.org/xml/features/nonvalidating/load-external-dtd",
    false
);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Tạo parser và parse nguồn XML đã được giới hạn kích thước.
// Không catch rồi bỏ qua lỗi thiết lập feature bảo vệ.
```

Một event handler cũng có thể tự tích lũy toàn bộ text vào memory, nên:

- Giới hạn số events/nodes.
- Giới hạn cumulative text length.
- Giới hạn depth/attributes.
- Có timeout/wall-clock budget và rate limit.
- Không chấp nhận DTD dù handler chỉ quan tâm vài element.

**Streaming là đặc điểm sử dụng bộ nhớ, không phải sự thay thế cho chính sách XML parser.**

## 26. Java/StAX: phải kiểm tra XMLInputFactory riêng

StAX cung cấp streaming API kiểu pull, thường dùng `XMLInputFactory`. Các property có thể khác theo provider/version.

Ví dụ ý tưởng:

```java
import javax.xml.stream.XMLInputFactory;

XMLInputFactory factory = XMLInputFactory.newFactory();

factory.setProperty(
    XMLInputFactory.SUPPORT_DTD,
    Boolean.FALSE
);
factory.setProperty(
    "javax.xml.stream.isSupportingExternalEntities",
    Boolean.FALSE
);

// Chỉ tạo XMLStreamReader khi những property bắt buộc
// đã được xác minh là được hỗ trợ ở runtime thực tế.
```

Trong deployment cần:

- Kiểm tra implementation có **thật sự chặn DTD/external entities** ở cả các lối parse.
- Xử lý `IllegalArgumentException` cho property không được hỗ trợ theo hướng fail closed.
- Dùng `XMLResolver` từ chối external resource access nếu policy yêu cầu và provider hỗ trợ.
- Không assume DOM/SAX settings tự "lan" sang StAX.
- Nếu cần validation/transform khác, cấu hình và test stage đó độc lập.

**Không dùng StAX thay DOM rồi coi XXE được giải quyết**, vì sink vẫn là XML parser có khả năng DTD/external resource nếu được bật.

## 27. .NET: XmlReaderSettings từ chối DTD

Trong .NET, có thể dùng `XmlReaderSettings` để kiểm soát behavior:

```csharp
using System;
using System.IO;
using System.Xml;

public static class SafeXmlReader
{
    public static XmlDocument Parse(byte[] raw)
    {
        if (raw == null || raw.Length == 0 ||
            raw.Length > 128_000)
        {
            throw new ArgumentException("Invalid XML size");
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersFromEntities = 1024,
            MaxCharactersInDocument = 200_000
        };

        using var input = new MemoryStream(raw);
        using var reader = XmlReader.Create(input, settings);

        var document = new XmlDocument
        {
            XmlResolver = null
        };

        document.Load(reader);
        return document;
    }
}
```

Điểm cần hiểu:

- `DtdProcessing.Prohibit` từ chối DTD/DOCTYPE trong ngữ cảnh `XmlReader` này.
- `XmlResolver = null` ngăn resolver mặc định tùy tiện nạp external resources qua reader/document ở đường ví dụ.
- `MaxCharactersFromEntities` giới hạn số characters phát sinh từ entity expansion theo semantics của API; khi DTD bị cấm đây là defense phụ.
- `MaxCharactersInDocument` giúp giới hạn số characters được xử lý, khác với chỉ giới hạn input bytes.
- Việc tạo `XmlDocument` từ `XmlReader` đã cấu hình được ưu tiên so với tải XML raw qua một API có default chưa xác minh.
- XML APIs khác trong .NET hoặc third-party serializers có thể có behavior riêng; cần review tất cả entrypoints.
- Runtime behavior có thể đổi theo .NET Framework/.NET phiên bản; integration test trên môi trường thực là điều bắt buộc.

Ví dụ dùng cú pháp C# hiện đại (`using var`). Với nền tảng cũ, cần điều chỉnh ngôn ngữ/API nhưng vẫn giữ nguyên chính sách **Prohibit DTD + no external resolver + limits**.

## 28. Parser defaults khác nhau theo thư viện và phiên bản

Một rủi ro lớn trong bảo mật XML là nghĩ: "**Dùng XML parser X nên mặc định không có XXE**".

Thực tế, các thông số còn phụ thuộc:

- XML parser implementation/DOM/SAX/StAX backend.
- Runtime version và thư viện XML được bundle.
- Options của API cụ thể, kể cả khi wrapper che chúng.
- Validation mode, namespace và schema loader.
- External entity resolver, XML catalog và proxy.
- Transformation pipeline sau parse.
- Cách xử lý errors và fallback.
- Thay đổi behavior khi nâng framework hoặc deployment platform.

**Nên cấu hình explicit và có regression tests**, thay vì chỉ đọc thông tin về "default an toàn" rồi suy rộng sang mọi entrypoint.

Nếu parser không hỗ trợ yêu cầu quan trọng như **reject DOCTYPE**, hãy lựa chọn parser khác hoặc từ chối xử lý, không âm thầm bỏ cài đặt.

## 29. Tải XML từ URL và truy cập tài nguyên: hai lớp khác nhau

Một ứng dụng có thể nhận URL rồi fetch XML document. Khi đó có **hai trust boundaries**:

```text
User-controlled URL
        |
        v
HTTP fetcher (SSRF risk)
        |
        v
XML bytes fetched
        |
        v
XML parser (XXE/entity expansion risk)
        |
        v
Business logic
```

Ngay cả khi fetcher chỉ tải từ một allowlist domain, XML response có thể chứa DOCTYPE/external entity độc lập. Ngược lại, parser chặn XXE không sửa SSRF nếu fetcher tự gọi URL ngoài policy.

Phòng vệ:

1. Không nhận arbitrary URL nếu có thể dùng resource ID.
2. Nếu phải fetch, kiểm soát scheme/host/IP/redirect/DNS/network egress.
3. Giới hạn response size, timeouts và content type.
4. **Parse XML với policy không nhận DTD/entities** phù hợp.
5. Kiểm soát CPU/memory/concurrency.
6. Không đưa dữ liệu/đường dẫn từ XML sang một sink khác mà không validate.

Một HTTP response code `200` hoặc `Content-Type: application/xml` không chứng minh tài liệu XML đã an toàn cho parser.

## 30. XML qua upload, SOAP và SAML

Entity expansion có thể xuất hiện trong nhiều tính năng hơn một endpoint `/parse-xml`:

- Upload hóa đơn XML, sơ đồ SVG hoặc metadata.
- SOAP message/legacy enterprise integration.
- SAML assertions hoặc metadata.
- Ký số XML và các công cụ xác minh chứng thư.
- RSS/Atom feeds.
- Office/document formats có thành phần XML khi giải nén.
- XML-based import/export hoặc cấu hình người dùng.
- Webhook payload từ đối tác.
- Hàng đợi có job chứa XML lâu ngày.

### 30.1. SOAP/SAML

Các framework SOAP/SAML có thể ẩn parser nội bộ. Chỉ cấu hình một parser trong controller **không bảo đảm** framework xử lý mọi XML bằng cùng policy.

Với SAML/XML Signature còn có các yêu cầu riêng:

- Xác minh **chữ ký và chính xác element được ký**.
- Chống signature wrapping bằng cách bind identity/data vào đúng node đã xác minh.
- Kiểm tra issuer, audience, destination, thời hạn và replay protection.
- Parser hardening phải xảy ra **trước khi** xử lý chữ ký.
- XSD validation và các external resources phải được kiểm soát.

**XXE defense không thay authentication/signature validation**, và một assertion có chữ ký hợp lệ không có nghĩa parser được phép mở external DTD.

## 31. SVG và XML trong browser khác server XML parsing

SVG là một ngôn ngữ dựa trên XML ở nhiều ngữ cảnh, nhưng cách một trình duyệt render SVG khác với cách backend xử lý XML bằng một parser có quyền filesystem/network.

Nếu hệ thống:

1. Nhận file SVG từ người dùng.
2. Server phân tích SVG bằng XML parser.
3. Lưu rồi trình duyệt hiển thị file/markup.

thì có **nhiều sink**:

- **Server XML parser:** DTD/entities/XXE/entity expansion.
- **File/resource handling:** kích thước, remote resources, embedded data.
- **Browser rendering:** active content, URLs, script/CSP, SVG sanitization và context.

Một parser XML không có XXE **không tự làm SVG an toàn để nhúng inline vào HTML**. Ngược lại, một HTML sanitizer không giải quyết internal entity expansion nếu backend đã parse SVG trước đó.

Thiết kế cần chọn đúng thư viện và policy **ở từng bước**, kể cả nếu hệ thống chỉ cần rasterize SVG thành ảnh.

## 32. XML input size và expanded size là hai ngân sách khác nhau

Ví dụ một endpoint chỉ chấp nhận tối đa **128 KB XML bytes**:

```python
if len(raw_xml) > 128_000:
    reject()
```

Đây là lớp bảo vệ đầu vào cần thiết, nhưng **không đủ khi entity expansion được phép**.

Phân biệt:

| Budget | Tài nguyên được giới hạn |
|---|---|
| Bytes của request | Network upload/HTTP body |
| Bytes của XML sau giải nén | Decompression trước XML parser |
| Entity declaration count | Số macro definitions trong DTD |
| Entity references | Số lần parser thay thế entity |
| Expanded characters | Tổng nội dung sinh ra sau expansion |
| Maximum nesting/depth | Độ sâu entities và XML tree |
| DOM node count | Số objects cấp phát |
| Attribute count/length | Kích thước metadata mỗi element |
| Parse wall-time | Thời gian CPU/blocking/I/O |
| Process memory/CPU/PID | Quota ở môi trường chạy |
| Concurrent jobs | Tác động lên toàn hệ thống |

Khi hệ thống nhận file nén chứa XML, cần tính **cả decompression expansion** và XML entity expansion. Đây là hai cơ chế riêng có thể chồng lên nhau.

**Một chỉ số duy nhất như Content-Length không thể thay toàn bộ bảng ngân sách.**

## 33. Streaming có thể giảm memory nhưng không là câu trả lời duy nhất

SAX/StAX/streaming parsers giúp ứng dụng không cần giữ toàn bộ DOM, đặc biệt với XML lớn. Tuy vậy:

- Parser vẫn có thể xử lý DTD/entity trước khi phát events.
- Handler có thể tích lũy mọi text/events vào một list.
- Một entity expansion có thể tạo chuỗi events/text rất lớn.
- Một external resolver có thể phát HTTP/file IO trước khi handler có quyền quyết định.
- Depth, attributes và number of nodes vẫn có thể gây quá tải.
- Streaming không tự áp schema/authorization.

Một pipeline streaming an toàn cần **từ chối DTD** nếu không cần, giới hạn total text/element count, timeout và tổ chức handler không tạo state vô hạn.

Nếu domain yêu cầu XML rất lớn, hãy tách **kích thước hợp lệ** khỏi **mức tài nguyên tối đa có thể chịu**, và test trên dataset đại diện, không nới mọi giới hạn parser theo cảm tính.

## 34. Entity expansion và canonicalization của XML data

Một XML value có thể được biểu diễn bằng entities/character references, khiến text sau parse khác raw bytes:

```xml
<name>A &amp; B</name>
```

Ở raw XML source, chuỗi có `&amp;`; sau parse, giá trị text là `A & B`. Điều này ảnh hưởng:

- Validation trước/sau parse.
- String length/character count.
- XML digital signature/canonicalization.
- Logging/auditing.
- So sánh tên định danh/URL.
- Các bước dùng XML text trong XPath, SQL hoặc HTML.

**Không nên so sánh raw XML source bằng regex** để quyết định business authorization. Hãy parse bằng policy an toàn rồi validate **giá trị đã được XML parser cung cấp**, sau khi bảo đảm parser không thể tạo expanded content không giới hạn.

Đồng thời, một nội dung đã parse thành string **không có quyền trở thành XML source** ở bước tiếp theo. Nếu app ghép nó vào template/XML query raw rồi parse lần nữa, sẽ tạo **second-order injection**.

## 35. Second-order entity expansion qua dữ liệu lưu trữ

Một document có thể được nhận, lưu và chỉ được parse khi job nền chạy:

```text
HTTP upload XML
       |
       v
Object storage / database
       |
       v
Scheduled import job
       |
       v
XML parser khác với parser kiểm tra ban đầu
       |
       v
Entity expansion / external load
       |
       v
Report, export hoặc API output
```

Một anti-pattern là endpoint upload chỉ kiểm tra `Content-Type`/file extension rồi lưu XML; worker về sau dùng một XML library với DTD/entities được bật.

Phòng vệ:

1. Xác định **mọi nơi XML được parse**, kể cả import, preview, report và migration.
2. Áp cùng security policy cho các entrypoints khác nhau.
3. Validate tại **lúc sử dụng**, kể cả dữ liệu từ DB/queue đã tồn tại từ trước.
4. Không chuyển raw XML đã lưu cho một renderer/validator khác có quyền rộng.
5. Tách worker bằng OS account ít quyền, network/FS scope hẹp.
6. Thêm integration tests cho luồng upload → queue → worker → output.
7. Ghi provenance và version parser/settings để phát hiện thay đổi không mong muốn.

Dữ liệu đã lưu bằng SQL parameterization **không tự trở thành đáng tin cho XML parser**.

## 36. Kiểm thử entity expansion: an toàn và có oracle rõ

Một bộ test có trách nhiệm nên dùng:

- Fixture XML nhỏ, không có DTD.
- Một fixture có **DOCTYPE rất nhỏ** và entity nội bộ đơn giản.
- Một fixture có **external reference trỏ tới tài nguyên test giả** và network/file resolution bị giám sát/chặn.
- Các loại XML malformed.
- Các cỡ tài liệu ở ranh giới input size/element count.
- Mock resolver ghi nhận nếu parser **cố** mở resource ngoài.
- Runtime/container có quotas và không có dữ liệu nhạy cảm.
- Test timeout/memory trên payload bounded, không dùng bomb thực sự.

**Oracle tốt cho API không cần DTD**:

1. XML cơ bản không DTD được parse thành data đúng.
2. XML có DOCTYPE/custom entity bị **reject trước business logic**.
3. Không có callback hay request nào tới external resolver.
4. Không có file ngoài workspace được đọc.
5. Không có output text khuếch đại bất thường.
6. Response lỗi không lộ XML source, secret, file path hoặc stack trace.
7. Concurrency/resource quotas ngăn một client chiếm toàn bộ dịch vụ.
8. Những parser phụ ở schema validation/transform không bật lại external loading.

Một test chỉ xác nhận "không thấy nội dung file test" có thể bỏ sót **blind external fetch** hoặc expansion DoS. Cần **đo behavior/capabilities**, không chỉ string output.

## 37. Ma trận kiểm thử theo nhóm dữ liệu

| Test case | Mục tiêu | Kỳ vọng với policy cấm DTD |
|---|---|---|
| XML bình thường | Positive control | Parse và validate đúng |
| `&amp;`, `&lt;` | Predefined entities | Parse thành text đúng |
| `&#65;` | Numeric character reference | Parse thành `A` |
| Empty XML | Input validation | Reject |
| XML sai đóng tag | Well-formedness | Reject có kiểm soát |
| DOCTYPE rỗng | DTD policy | Reject |
| Internal entity nhỏ | Custom entity policy | Reject |
| Internal entity 2 tầng nhỏ | Expansion policy | Reject |
| External general entity giả | XXE policy | Reject, không fetch |
| External parameter entity giả | DTD external access | Reject, không fetch |
| External DTD subset giả | DTD loader | Reject, không fetch |
| Undeclared entity | XML well-formedness | Reject |
| XML có CDATA chứa chuỗi entity | CDATA semantics | Parse literal nếu không có DOCTYPE |
| XML nhiều elements/depth | Structural limits | Reject khi vượt quota |
| XML lớn hơn max bytes | Upload limit | Reject trước parse |
| Sai charset/invalid XML chars | Encoding/well-formedness | Reject |
| XML nén kích thước sau giải nén lớn | Decompression budget | Reject trước parse hoặc trong pipeline |
| XML từ queue/DB đã lưu | Second-order path | Áp cùng parser policy |
| Schema import URL | Stage-specific resource policy | Không fetch ngoài allowlist |
| XInclude element | Independent processing | Không tự resolve nếu không bật |
| Output vào HTML/SQL/XPath | Secondary sink | Encode/bind theo context mới |

Các fixture external **không được dùng URI tới tài nguyên thật/nhạy cảm**. Có thể dùng resolver giả bị instrument hoặc test server cục bộ không có dữ liệu nhạy cảm trong môi trường được cấp phép.

## 38. Python pytest: thử parser reject DOCTYPE

Với `parse_product_xml` từ phần 22:

```python
import pytest

def test_regular_xml_parses():
    root = parse_product_xml(
        b"<product><name>A &amp; B</name></product>"
    )

    assert root.tag == "product"
    assert root.findtext("name") == "A & B"

def test_dtd_is_rejected():
    xml = b"""<!DOCTYPE product [
      <!ENTITY label "demo">
    ]>
    <product><name>&label;</name></product>"""

    with pytest.raises(InvalidXml):
        parse_product_xml(xml)

def test_empty_and_oversize_are_rejected():
    with pytest.raises(InvalidXml):
        parse_product_xml(b"")

    with pytest.raises(InvalidXml):
        parse_product_xml(b"x" * 128_001)

def test_wrong_root_is_rejected():
    with pytest.raises(InvalidXml):
        parse_product_xml(b"<other />")
```

Fixture DTD chỉ chứa một entity literal rất nhỏ; mục tiêu là xác nhận **policy từ chối DTD**, không thử tạo áp lực tài nguyên.

Trong unit test, việc `fromstring` throw đúng exception là một tín hiệu tốt. Nhưng **integration test** vẫn cần bảo đảm code thực tế không dùng một parser khác ở endpoint/worker.

## 39. Java JUnit: test chặn DTD bằng XML vô hại

Ví dụ JUnit 5 (giả định `SafeXml.parse` ở phần 24):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

class SafeXmlTest {
    private static byte[] utf8(String xml) {
        return xml.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsSimpleXml() throws Exception {
        var doc = SafeXml.parse(
            utf8("<product><name>Demo</name></product>")
        );
        assertEquals("product", doc.getDocumentElement().getTagName());
    }

    @Test
    void rejectsSmallDoctype() {
        String xml = "<!DOCTYPE product [" +
                     "<!ENTITY label 'Demo'>" +
                     "]><product>&label;</product>";

        assertThrows(Exception.class, () -> SafeXml.parse(utf8(xml)));
    }

    @Test
    void rejectsOversizedBytes() {
        byte[] bytes = new byte[128_001];

        assertThrows(
            IllegalArgumentException.class,
            () -> SafeXml.parse(bytes)
        );
    }
}
```

Bài test minh họa tập trung vào **DOCTYPE rejection**. Trong dự án thực, nên assert loại exception cụ thể theo contract của wrapper và kiểm tra không có resource resolution, để tránh một test "PASS" vì một lỗi khác không liên quan.

Nếu provider không hỗ trợ các feature URI bắt buộc, test khởi tạo/parse phải fail rõ, không tự đổi sang một parser kém an toàn hơn.

## 40. Integration test: không chỉ xem kết quả text

Đối với endpoint nhận XML:

```text
POST /imports/xml
Content-Type: application/xml
Body: untrusted XML
```

Một integration test cần xác nhận:

1. Body limit ở reverse proxy và server thực sự được áp dụng.
2. Service dùng parser đã harden, **không có nhánh fallback parse không an toàn**.
3. DOCTYPE/custom entity bị reject dù XML schema còn hợp lệ về mặt business.
4. Không có network/file resolver callback khi input chỉ tới test target giả.
5. Lỗi được map thành response chung theo API contract (thường `400`/`422` cho malformed/unsupported input), không lộ stack trace.
6. Không lưu record/artifact **một phần** sau parse thất bại.
7. Thao tác validation/XSLT/XPath sau parse không phát sinh resource fetch riêng.
8. Multiple concurrent malformed requests không làm tắc worker hoặc hết memory.
9. Request ID, metrics, error classes được ghi log an toàn.
10. File upload/queue/background import xử lý đồng nhất với endpoint.

Nếu muốn kiểm tra resolver bất thường, dùng **mock/stub resolver** hoặc local test harness có egress deny; không lấy hệ thống production làm điểm thử tải tài nguyên nhạy cảm.

## 41. Test property-based và malformed XML

Property-based/fuzz tests giúp tìm parser path mà test fixture thủ công bỏ sót:

- DOCTYPE với internal subset nhỏ.
- Named entity chưa khai báo.
- Character references hợp lệ/không hợp lệ.
- Attribute values chứa predefined entity.
- XML declaration/encoding variants.
- Namespace prefixes khác nhau.
- Deeply nested elements nhưng **giới hạn thấp** trong test.
- Rất nhiều attributes nhỏ trong quota.
- Comments, CDATA, processing instructions.
- Whitespace/newline/control chars theo XML spec.
- XML 1.0/1.1 declarations nếu API hỗ trợ.
- Input sai kiểu, empty bytes, không đúng UTF-8 khi khai báo UTF-8.

Một property cho parser **không cho phép DTD**:

```text
For every accepted document:
  no DOCTYPE / custom entity declarations are present
  no external resource is fetched by the parser
  output respects schema and resource budgets
  data remains data at downstream sinks

For every disallowed document:
  parsing fails safely before business side effects
```

Fuzzer cần **seed**, giới hạn test cases/time, timeout và quotas. Khi có failing case, lưu bản thu nhỏ làm regression fixture.

**Không fuzz bằng cách cố tạo entity bomb khổng lồ** trên host chung; test chính sách reject DTD bằng mẫu nhỏ hiệu quả hơn và an toàn hơn.

## 42. Response errors, logging và observability

Một XML parser exception có thể chứa:

- Chi tiết DTD/entity/URI.
- Absolute file paths, hostnames hoặc scheme.
- Một phần XML document (có thể gồm dữ liệu riêng tư).
- Parser/library versions và stack trace.
- Dòng/cột lỗi hoặc chi tiết implementation.

Ví dụ không nên trả ra public API:

```python
try:
    return parse_product_xml(body)
except Exception as exc:
    return {"error": str(exc), "xml": body.decode()}, 400
```

Thay vào đó:

```json
{
  "error": {
    "code": "INVALID_XML",
    "message": "Tài liệu XML không hợp lệ hoặc không được hỗ trợ.",
    "requestId": "opaque-request-id"
  }
}
```

Log nội bộ nên ghi **loại lỗi, parser policy ID, endpoint, request ID, input size, elapsed time** và metrics về quota. Tránh ghi raw XML, external URI có token, secret hoặc stack traces vào kênh log có quyền truy cập rộng.

**Logs cũng là output sink.** Nếu dashboard hiển thị raw parser messages dưới dạng HTML hoặc input được truyền tới LLM/agent, vẫn cần output encoding và giới hạn quyền theo ngữ cảnh.

## 43. Resource limits, timeout và multi-tenant isolation

Một parser bị quá tải có thể làm cả node API không phục vụ được user khác. Bên cạnh parser controls, nên có:

- Per-request body/attachment size limit.
- Time budget của XML parse/validation/transform pipeline.
- Memory/CPU quota của worker/container.
- Per-tenant rate limit và concurrency limit.
- Queue capacity, max retries và dead-letter handling.
- Giới hạn số tài liệu XML trong một batch import.
- Trần đối với decompressed bytes nếu nhận ZIP/gzip.
- Cancellation/cleanup khi timeout.
- Monitoring error rate, CPU/memory và bất thường về XML size/parse duration.

**Timeout ở tầng HTTP không chắc dừng CPU của parser** nếu worker tiếp tục chạy. Cần thiết kế cancellation hoặc process/container isolation nếu dữ liệu có mức độ đối kháng cao.

Một job parse thất bại sau khi đã ghi một phần cần rollback/đối soát. Entity expansion defense không thay transaction semantics.

## 44. Quyền đọc file, mạng và cơ chế giảm blast radius

Một XML parser không cần quyền đọc secret file hay gọi arbitrary network chỉ để xử lý hóa đơn XML. Thiết kế least privilege:

| Capability | Mặc định mong muốn |
|---|---|
| Read XML input | Chỉ dữ liệu đã được broker cấp theo job |
| Read local files | Chỉ schema/fixture/asset nội bộ được duyệt |
| Outbound network | Deny nếu không cần; allowlist khi buộc phải fetch |
| Cloud/DB credentials | Không đưa vào parser worker nếu không cần |
| Workspace | Isolated temp path, read/write quota |
| Process identity | Non-root, account riêng |
| XML external resolver | Deny; hoặc trusted catalog có scope hẹp |
| XML output | Schema/size validation, không lộ raw internals |
| Logs | Redaction, giới hạn độ dài và quyền xem |

Nếu một parser bug hoặc một XXE bypass còn tồn tại, quyền hẹp giúp giảm tác động. Nhưng **chỉ sandbox mà không sửa parser policy** vẫn có thể cho phép internal expansion DoS trong quota, gây mất dịch vụ của worker.

Một hệ thống có thể cần tách **XML parsing service** khỏi web API process để tránh một request tiêu tốn toàn bộ thread/memory của ứng dụng chính.

## 45. Case study: nhập hóa đơn XML từ đối tác

### Bối cảnh

Một dịch vụ nhận hóa đơn XML qua HTTP từ đối tác và nhập vào database. Luồng cũ:

```text
Partner upload XML
      |
      v
Reverse proxy nhận body
      |
      v
Controller gọi XML parser mặc định
      |
      v
Schema validation
      |
      v
Database insert
```

Team phát hiện rằng request nhỏ vẫn có thể khiến CPU/memory của worker tăng bất thường khi parser xử lý custom DTD. Đồng thời, việc validation đôi khi tải thêm schema bằng URI lấy từ tài liệu.

### Nguyên nhân

1. Parser không có chính sách rõ về DOCTYPE.
2. Internal entity expansion không được giới hạn.
3. External DTD/entity settings chưa được review đầy đủ.
4. Kiểm soát network không nhất quán giữa môi trường.
5. Upload size được giới hạn nhưng không xét expanded size.
6. Schema resolver có quyền tải nguồn ngoài.
7. Parser và validation chạy chung web process, không có budget riêng.
8. Test chỉ dùng hóa đơn XML hợp lệ, thiếu DTD/negative cases.

### Thiết kế cải thiện

- Hợp đồng hóa đơn **không cần DTD**, nên reject mọi DOCTYPE.
- Parser wrapper dùng cấu hình hardening được kiểm thử; không cho application code tùy ý tạo XML parser mới.
- Schemas được pin trong deployment/registry đáng tin và không nạp URI do document yêu cầu.
- Giới hạn body bytes, XML structure/field lengths, parse time và worker resources.
- Tách parse/import worker khỏi process xử lý request nếu cần isolation.
- Database insert chỉ diễn ra **sau parse + schema/authorization success**, có transaction/rollback.
- Kiểm tra tenant/partner identity trước khi nhận hóa đơn; parser không tự đọc file/network ngoài scope.
- Lỗi trả `INVALID_XML`; chi tiết vào log cấu trúc có quyền và redaction.
- Thêm unit/integration tests và regression fixtures theo runtime parser.

### Bộ test chốt

| Test | Kỳ vọng |
|---|---|
| Hóa đơn XML chuẩn không DTD | Parse, validate, import |
| `&amp;` trong tên khách hàng | Text được giữ đúng |
| DOCTYPE rỗng | Reject |
| Internal entity literal nhỏ | Reject |
| External entity/DTD test URI | Reject, không có resource fetch |
| XML vượt body limit | Reject trước parse |
| XSD import ngoài allowlist | Không fetch |
| File từ queue lưu trước | Áp policy parser giống upload |
| Nhiều request lỗi song song | Worker/tenant khác vẫn được phục vụ theo quota |
| XML sai schema | Không ghi dữ liệu một phần |
| Parser exception | Không lộ source/paths/secrets |
| Runtime/parser library update | Regression tests vẫn đạt |

**Kết luận case study:** bản sửa không phải "tăng memory cho parser" mà là **thay đổi quyền của parser, giảm capabilities và đo chi phí xử lý theo nhiều lớp**.

## 46. Hiểu nhầm thường gặp

### "XML có `&amp;` là có entity expansion nguy hiểm"

Không. Predefined entities là một phần XML cơ bản. Điều nguy hiểm nằm ở **entity declarations/custom expansion/external resource** không được phép.

### "Cấm network là chặn mọi XML bomb"

Không. Internal entity expansion có thể gây DoS mà không gọi network.

### "Tắt external general entities là đủ"

Không. Internal expansions, external parameter entities và external DTD loads vẫn phải được kiểm soát riêng theo policy/parser.

### "Bật secure processing flag là xong"

Không chắc. `FEATURE_SECURE_PROCESSING` và những flag tương tự có semantics/provider limits khác nhau. Khi không cần DTD, **reject DOCTYPE** là một quyết định đơn giản, mạnh; vẫn cần resource budgets.

### "SAX/StAX streaming thì không cần chặn DTD"

Sai. Streaming không loại bỏ cú pháp DTD/entity hoặc external resolver. Parser/handler vẫn có thể tốn tài nguyên.

### "XML dưới 100 KB thì không thể gây DoS"

Sai nếu cho custom expansion hoặc các cấu trúc parser tốn tài nguyên. Input size và expanded size khác nhau.

### "XSD validation sẽ phát hiện XXE"

Không. Entity resolution có thể xảy ra trước schema validation; schema loader cũng có external resource policy riêng.

### "Chỉ cần escape dấu `&` trong input"

Không. XML entities có semantics chuẩn; thay ký tự thô bừa bãi có thể phá XML. Cần parser settings và data contract.

### "XInclude là một loại entity"

Không. XInclude là cơ chế processing riêng. Tắt DTD không bảo đảm mọi bước XInclude/XSLT/schema resource loading bị tắt.

### "Parser không trả dữ liệu nhạy cảm trong output thì chắc chắn không có XXE"

Không. Parser có thể thử gọi network hoặc local files mà output không hiển thị. Kiểm tra external resolver behavior và quyền thực tế.

### "File XML từ DB là trusted"

Không. Second-order XXE/entity expansion có thể xảy ra ở worker khi data trước đó được lưu mà không parse với policy đúng.

### "Một parser an toàn ở controller là đủ cho toàn hệ thống"

Không. Cần inventory các parsers ở upload, queue, import, XSLT, schema validation, SAML/SOAP frameworks và downstream tools.

## 47. Checklist triển khai Entity expansion defense

- [ ] Đã xác định mọi đường nhận XML: HTTP, upload, queue, SOAP/SAML, SVG, import/export, background jobs.
- [ ] Hợp đồng nghiệp vụ có thật sự cần DTD/custom entity không?
- [ ] Với XML không cần DTD, parser **reject DOCTYPE**.
- [ ] Tắt external general entities, external parameter entities và external DTD loading nơi API hỗ trợ.
- [ ] Tắt XInclude nếu không cần; kiểm tra các bước XInclude sau parse.
- [ ] Parser config được thiết lập **trước khi parse**, không đặt sau khi đã tạo DOM/stream.
- [ ] Không bỏ qua exception khi một setting bảo mật quan trọng không được hỗ trợ.
- [ ] Đã test parser/provider version thực tế; không dựa vào default hoặc tài liệu engine khác.
- [ ] Kiểm soát external XSD/schema import/include, XSLT stylesheet/documents và resolvers.
- [ ] Không dùng `setExpandEntityReferences(false)` như bảo vệ XXE duy nhất.
- [ ] Có giới hạn XML bytes, decompressed bytes và kích thước text sau parse.
- [ ] Có giới hạn entity count/expanded characters/depth nếu protocol bắt buộc cho DTD.
- [ ] Có giới hạn element depth/node/attribute counts và field lengths.
- [ ] Có timeout, CPU/memory budget, worker concurrency và rate limits.
- [ ] Không cấp filesystem/network/DB secrets không cần thiết cho parser worker.
- [ ] External resolver không được mở tài nguyên bất kỳ từ URI do XML cung cấp.
- [ ] Test positive control: XML không DTD, `&amp;`, numeric character references vẫn parse đúng.
- [ ] Test negative control: DOCTYPE, small internal entities, external general/parameter DTD đều bị chặn.
- [ ] Test external resources bằng mock/local fixture bị giới hạn, không đọc file thật/không gây request ngoài phép.
- [ ] Test malformed XML, encoding, empty/oversize input và error responses.
- [ ] Test không có partial DB writes hoặc artifact publish khi parser thất bại.
- [ ] Test XML từ queue/DB cũ, import worker và schema/XSLT stages.
- [ ] Lỗi parser không lộ file path, stack trace, DTD source, secret hoặc raw XML.
- [ ] XML text sau parse vào SQL/XPath/HTML/template phải được bind/encode theo sink mới.
- [ ] Với SOAP/SAML, tiếp tục kiểm tra signature, identity, issuer/audience và replay riêng.
- [ ] Regression tests chạy khi nâng JDK/.NET/Python/lxml/defusedxml/framework/library.
- [ ] Nếu nguồn XML đối kháng cao, xem xét parser worker cô lập và giới hạn hệ điều hành.

## 48. Liên hệ với các nhóm injection khác

Entity expansion là một ví dụ của **dữ liệu điều khiển khả năng của interpreter**. Cơ chế giống những trust boundary khác, nhưng biện pháp phòng vệ phải đúng parser:

| Nhóm | Parser/sink | Rủi ro chính | Phòng vệ trọng tâm |
|---|---|---|---|
| **XML entity expansion** | XML DTD/entity processor | Khuếch đại CPU/memory, DoS | Reject DTD, hạn chế expansion và quotas |
| **XXE** | XML external entity/DTD resolver | File/network access, SSRF, leak | Disable external resolution, deny resolver |
| **XPath/XQuery injection** | XML query evaluator | Dữ liệu thành expression | Variable binding, query templates |
| **XSLT/schema resource loading** | XML transform/validation pipeline | Tải tài nguyên ngoài policy | Trusted resolver/catalog, restrict imports |
| **SQL injection** | SQL query parser | Thay query structure | Parameterized queries, allowlist identifiers |
| **NoSQL injection** | NoSQL operator/aggregation DSL | Operator tree ngoài contract | Schema/DSL allowlist |
| **OS command injection** | Shell interpreter | Chuỗi thành command | Executable/argv riêng, không ghép shell |
| **Argument injection** | CLI option parser | Data thành options/subcommands | Fixed option grammar, operand validation |
| **LDAP injection** | LDAP filter/DN grammar | Đổi filter/entry path | Filter arguments/escape, DN builder |
| **Template injection/SSTI** | Server template engine | Data thành template code | Template source tin cậy, context data |
| **XSS/HTML injection** | Browser HTML/JS/DOM | Text thành active markup/script | Output encoding, safe DOM APIs |
| **Prompt injection** | LLM/agent/tool orchestration | Untrusted content thành chỉ thị | Source separation, tool schemas, authorization |

Có thể xảy ra chuỗi nhiều bước: XML entity được parse thành một string, string đó được ghép vào XPath expression rồi đưa vào HTML response. **Chặn entity expansion không tự chặn XPath injection hay XSS**; mỗi downstream sink cần parameterization/output encoding riêng.

## 49. Tổng kết

**Entity expansion** là cơ chế XML parser thay entity reference bằng nội dung tương ứng. Bản thân nó là tính năng của XML, nhưng **custom internal entities có thể làm nội dung tăng mạnh**, còn **external entities/DTDs có thể mở khả năng truy cập file/network ngoài ý định** nếu parser được cấu hình không an toàn.

Với đa số XML API không cần DTD, chính sách rõ và mạnh là **không chấp nhận DOCTYPE**, không resolve external entities/DTDs và áp **giới hạn kích thước, cấu trúc, thời gian, CPU, bộ nhớ và concurrency**. Nếu giao thức bắt buộc dùng DTD, cần resolver tin cậy, capability hạn chế và limits/test kỹ hơn — không chỉ một flag "secure processing".

Khi kiểm thử, ưu tiên **fixtures nhỏ, oracle rõ và môi trường cô lập**: XML cơ bản có predefined entity phải hoạt động; DOCTYPE/custom expansion/external resolution ngoài contract phải bị từ chối; lỗi không làm lộ dữ liệu và không tạo side effects. Thiết kế an toàn phải bảo vệ **cả parse ban đầu, schema/XSLT/XInclude stages, dữ liệu đã lưu và các sink phía sau**. Đó là cách kiểm soát entity expansion như một phần của phòng ngừa injection theo ngữ cảnh.
