# Style attribute và dynamic stylesheet

## Mục tiêu

CSS là một ngôn ngữ có cú pháp và khả năng riêng. Khi ứng dụng đưa dữ liệu không tin cậy vào thuộc tính style, thẻ style hoặc stylesheet được tạo động, trình duyệt sẽ phân tích dữ liệu đó như CSS. Vì vậy, việc HTML-escape chuỗi không đủ để bảo vệ CSS context. Một chuỗi có thể không phá vỡ cấu trúc HTML nhưng vẫn làm thay đổi khai báo CSS, selector hoặc quy tắc tải tài nguyên.

Hai vị trí thường gặp là:

- **Style attribute:** danh sách khai báo CSS gắn trực tiếp vào một phần tử HTML, ví dụ thuộc tính style.
- **Dynamic stylesheet:** quy tắc CSS được tạo hoặc cập nhật trong thẻ style, stylesheet ngoài, CSSOM hoặc constructable stylesheet.

Cả hai đều cần kiểm soát theo ngữ nghĩa CSS. Style attribute thường chứa một danh sách khai báo; stylesheet còn có selector, rule, at-rule và các khối lồng nhau. Cách xây dựng và kiểm soát vì vậy có khác biệt.

Bài học này thuộc phạm vi bảo vệ dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Nội dung giải thích cách tránh CSS injection, cách sử dụng DOM/CSSOM API an toàn, cách xây dựng dynamic stylesheet theo mẫu tin cậy, cách kiểm soát giá trị CSS và URL tải tài nguyên, cùng các biện pháp kiểm thử và phòng vệ bổ sung.

Sau bài học, người học có thể:

1. Phân biệt HTML attribute context với CSS declaration context.
2. Nhận diện rủi ro khi dữ liệu người dùng được đưa vào style attribute hoặc stylesheet.
3. Dùng CSS property và CSSOM API với tên thuộc tính, selector và giá trị đã được kiểm soát.
4. Thiết kế allowlist theo property và kiểu giá trị thay vì nhận CSS tùy ý.
5. Xử lý URL trong CSS và ngăn tải tài nguyên ngoài chính sách.
6. Dùng design token, class cố định và stylesheet động có cấu trúc.
7. Kiểm thử CSSOM, computed style, network request và các đường render liên quan.

## 1. CSS là context riêng

### 1.1. Trình duyệt phân tích CSS theo ngữ pháp

CSS không phải một chuỗi văn bản thuần. Parser nhận diện selector, tên property, dấu hai chấm, giá trị, dấu chấm phẩy, dấu ngoặc nhọn, function, at-rule và các thành phần khác. Các phần này quyết định phần tử nào được chọn, kiểu hiển thị nào được áp dụng và tài nguyên nào có thể được tải.

Ví dụ:

    <div class="profile-card" style="color: navy; margin-top: 8px">
      Nội dung hồ sơ
    </div>

Trong ví dụ:

- HTML parser tạo phần tử div và đọc class, style là các attribute name.
- Giá trị của class là dữ liệu được dùng để ghép selector.
- Giá trị của style được chuyển cho CSS parser như một danh sách khai báo.
- Các property color và margin-top quyết định cách trình bày.

Khi dữ liệu động được đặt trong style, ứng dụng đang đưa dữ liệu vào CSS grammar. Khi dữ liệu được đặt trong thẻ style hoặc stylesheet, nó có thể ảnh hưởng tới selector và cấu trúc rule. Việc encode theo HTML attribute context chỉ bảo vệ ranh giới của attribute trong HTML; nó không đảm bảo phần CSS bên trong chỉ mang ý nghĩa được phép.

### 1.2. Phân biệt các lớp context

| Vị trí | Parser hoặc ngữ nghĩa tiếp nhận | Kiểm soát cần xem xét |
|---|---|---|
| Nội dung text node | HTML parser ở text context | HTML text encoding hoặc textContent |
| Giá trị thuộc tính thông thường | HTML parser ở attribute context | Attribute encoding hoặc DOM property |
| Giá trị style attribute | CSS declaration parser bên trong HTML attribute | Kiểm soát CSS property và value; thêm HTML attribute handling khi render HTML |
| Nội dung thẻ style | HTML raw-text handling rồi CSS stylesheet parser | Không nội suy CSS không tin cậy; tạo rule qua CSSOM hoặc policy rõ ràng |
| Stylesheet ngoài | CSS parser của tài nguyên stylesheet | Kiểm soát nguồn file, nội dung, quyền ghi và cache |
| Selector động | CSS selector parser | Dùng selector cố định hoặc escape đúng identifier và allowlist |
| Giá trị URL trong CSS | CSS parser và URL/resource loader | URL policy, kiểm soát nguồn tải và egress |

Không có một hàm escape chung cho tất cả các hàng này. Phải biết dữ liệu đi vào parser nào và vị trí chính xác trong grammar.

### 1.3. CSS injection có thể gây ra điều gì?

CSS injection không đồng nghĩa với JavaScript injection, nhưng vẫn có thể tạo hậu quả bảo mật và nghiệp vụ:

- Thay đổi giao diện để giả mạo nút, cảnh báo, trạng thái hoặc nội dung quan trọng.
- Che giấu thông tin, làm sai lệch thứ tự hoặc cách trình bày khiến người dùng thao tác nhầm.
- Tạo request tải ảnh, font hoặc tài nguyên từ host ngoài dự kiến.
- Làm lộ một phần thông tin qua hành vi tải tài nguyên phụ thuộc vào trạng thái trang, nếu ứng dụng có dữ liệu và selector phù hợp.
- Gây tiêu tốn tài nguyên trình duyệt bằng stylesheet lớn, selector phức tạp hoặc quy tắc lặp.
- Làm hỏng giao diện của người dùng khác nếu CSS được lưu và dùng lại trong trang quản trị hoặc nội dung chia sẻ.

Mức độ ảnh hưởng phụ thuộc vào nơi CSS được áp dụng, quyền của người có thể gửi nội dung, trang nào hiển thị nó và chính sách tài nguyên của trình duyệt. Không nên đánh giá rủi ro chỉ bằng câu hỏi CSS có thực thi JavaScript hay không.

## 2. Style attribute và CSS declaration context

### 2.1. Style attribute chứa danh sách khai báo CSS

Style attribute có dạng một danh sách khai báo gồm property và value, ngăn cách bằng dấu hai chấm và dấu chấm phẩy. Nó không phải một thuộc tính văn bản tùy ý. Giá trị được trình duyệt phân tích theo CSS syntax.

Ví dụ:

    <div style="color: navy; padding: 12px">
      Thông tin
    </div>

Nếu ứng dụng nối một chuỗi do người dùng gửi vào style attribute, dữ liệu có thể làm thay đổi khai báo hoặc tạo thêm khai báo. HTML attribute encoding có thể ngăn dấu nháy kết thúc attribute, nhưng không ngăn dữ liệu trở thành một property hoặc CSS function ngoài chính sách.

Không nhận nguyên một chuỗi style tùy ý từ API, form hoặc database rồi gán vào phần tử. Hãy nhận dữ liệu có cấu trúc, chẳng hạn một mã màu, một mức cỡ chữ hoặc một lựa chọn căn lề; sau đó ánh xạ từng trường sang property cố định và tập giá trị cho phép.

### 2.2. Không dùng cssText cho dữ liệu không tin cậy

CSSStyleDeclaration có property cssText đại diện cho toàn bộ danh sách khai báo. Gán một chuỗi không tin cậy vào cssText khiến trình duyệt parse chuỗi đó như CSS declarations.

    // Không gán nguyên chuỗi CSS do người dùng cung cấp:
    element.style.cssText = userSuppliedStyle;

Tương tự, tránh xây dựng một style attribute bằng nối chuỗi:

    // Không tạo CSS từ chuỗi ghép tùy ý:
    element.setAttribute("style", "color: " + userColor);

Các mẫu này trao quyền kiểm soát grammar CSS cho dữ liệu đầu vào. Dù trình duyệt loại bỏ một số khai báo không hợp lệ, parser vẫn có thể chấp nhận các khai báo hợp lệ nhưng vượt quá chính sách của sản phẩm.

### 2.3. Dùng property cụ thể với giá trị đã kiểm tra

Khi cần thay đổi kiểu động, ưu tiên DOM style property có tên cố định:

    element.style.color = approvedColor;
    element.style.marginTop = approvedSpacing;

Hoặc dùng setProperty với tên property cố định:

    element.style.setProperty("color", approvedColor);
    element.style.setProperty("--card-gap", approvedGap);

API này giúp ứng dụng chỉ cập nhật property đã chọn. Tuy nhiên, nó không thay thế validation giá trị. Một giá trị hợp lệ theo CSS grammar vẫn có thể không phù hợp với chính sách, ví dụ property có thể tải URL hoặc làm giao diện bị che khuất.

Không lấy tên property trực tiếp từ client. Nếu người dùng chọn một tùy chọn, ánh xạ khóa lựa chọn sang tên property cố định trong mã ứng dụng. Không cho phép người dùng gửi một object tùy ý rồi lặp qua các key để gọi setProperty cho mọi trường.

### 2.4. Kiểm tra giá trị theo kiểu property

Mỗi property có ngữ pháp và phạm vi giá trị riêng. Cách kiểm tra nên theo loại dữ liệu:

| Loại giá trị | Ví dụ nghiệp vụ | Kiểm soát phù hợp |
|---|---|---|
| Màu | Màu nền, màu chữ | Ánh xạ tên token hoặc mã màu theo parser và allowlist |
| Kích thước | Khoảng cách, chiều rộng | Parse số hữu hạn, giới hạn min/max, đơn vị do ứng dụng chọn |
| Số lượng | Opacity, z-index | Parse đúng kiểu số, giới hạn miền hợp lệ |
| Căn chỉnh | text-align, display | Enum allowlist như start, center, end |
| Font | font-family, font-weight | Chọn từ bộ font và weight được hỗ trợ |
| URL/tài nguyên | background-image, cursor | Không nhận URL tùy ý; dùng tài nguyên quản lý hoặc URL policy riêng |
| Custom property | --theme-color, --card-gap | Chỉ cho phép tên biến đã định nghĩa và kiểu giá trị tương ứng |

Đối với số, từ chối NaN, Infinity, giá trị quá lớn, đơn vị ngoài chính sách và chuỗi có phần dư không được parse. Đối với màu, ưu tiên design token như primary, muted hoặc warning rồi ánh xạ sang giá trị CSS cố định. Đối với enum, dùng allowlist thay vì kiểm tra chuỗi theo blacklist.

CSS parser có thể xác nhận một giá trị hợp lệ về cú pháp nhưng không hiểu quy tắc nghiệp vụ của ứng dụng. Validation phải quyết định giá trị nào được phép cho từng property.

## 3. Thiết kế dữ liệu giao diện bằng design token và class

### 3.1. Ưu tiên lựa chọn token thay cho CSS tự do

Nếu người dùng cần tùy chỉnh giao diện, API nên nhận lựa chọn có cấu trúc:

    {
      "theme": "ocean",
      "density": "compact",
      "alignment": "center"
    }

Máy chủ kiểm tra các enum rồi ánh xạ sang class hoặc token cố định:

    const themes = {
      ocean: "theme-ocean",
      forest: "theme-forest",
      neutral: "theme-neutral"
    };

    const className = themes[requestedTheme] || themes.neutral;
    element.classList.add(className);

CSS được định nghĩa trong stylesheet tin cậy:

    .theme-ocean {
      --accent-color: #145a7a;
    }

    .theme-forest {
      --accent-color: #245c42;
    }

Cách này giữ cấu trúc và property trong mã được review. Người dùng chọn một trạng thái đã được sản phẩm hỗ trợ, không gửi cú pháp CSS tùy ý.

### 3.2. Dùng classList thay cho ghép class string

Khi dữ liệu quyết định trạng thái trình bày, ánh xạ nó sang class cố định rồi dùng classList:

    element.classList.add("is-highlighted");
    element.classList.toggle("is-compact", compactMode);

Không nối dữ liệu tùy ý vào chuỗi class nếu chuỗi đó được dùng trong selector hoặc có thể tác động tới component khác. Tên class không phải CSS value, nhưng vẫn là một phần của cấu trúc được stylesheet sử dụng.

Nếu cần tạo identifier động, hãy cân nhắc dùng mã định danh nội bộ và ánh xạ sang class đã đăng ký. CSS.escape chỉ có vai trò escape identifier khi xây dựng selector; nó không xác minh class đó được phép hay không.

### 3.3. Phân tách dữ liệu nghiệp vụ và biểu diễn CSS

Không lưu một chuỗi CSS đã được encode như dữ liệu nghiệp vụ. Lưu giá trị miền như mã màu đã xác minh, số lượng có đơn vị, hoặc lựa chọn enum. Khi render, chuyển giá trị đó sang class hoặc property thích hợp.

Ví dụ, lưu spacing dưới dạng số nguyên theo đơn vị thiết kế. Ứng dụng có thể kiểm tra khoảng cho phép rồi tạo giá trị pixel hoặc rem theo quy tắc cố định. Điều này tránh việc mỗi client tự diễn giải chuỗi CSS và giúp thay đổi design system mà không cần sửa dữ liệu đã lưu.

## 4. Dynamic stylesheet và CSS rule context

### 4.1. Stylesheet có nhiều cấu trúc hơn style attribute

Một stylesheet có thể chứa:

- Selector xác định phần tử được áp dụng.
- Rule với một hoặc nhiều declaration.
- At-rule như media, supports, font-face, keyframes hoặc import.
- Selector lồng nhau trong cú pháp CSS hiện đại.
- Function và URL có thể kích hoạt tải tài nguyên.
- Custom properties và giá trị được thay thế tại thời điểm tính toán style.

Do đó, dynamic stylesheet có bề mặt grammar lớn hơn một style attribute. Nếu dữ liệu không tin cậy được nội suy vào toàn bộ rule, nó có thể ảnh hưởng selector, property, value hoặc cấu trúc rule.

Không xây dựng stylesheet bằng cách nối dữ liệu người dùng vào một template CSS tự do. Không cho client gửi raw CSS rồi thêm trực tiếp vào thẻ style hoặc file CSS dùng chung.

### 4.2. Giữ selector và rule structure cố định

Nếu cần tạo rule động, selector và cấu trúc rule nên đến từ mã tin cậy. Dữ liệu đầu vào chỉ được dùng để điền những giá trị đã được kiểm tra.

Một mẫu tốt hơn là tạo rule tĩnh bằng CSSOM rồi gán declaration qua CSSStyleDeclaration:

    const sheet = document.styleSheets[0];
    const index = sheet.insertRule(".profile-theme { }", sheet.cssRules.length);
    const rule = sheet.cssRules[index];

    rule.style.setProperty("color", approvedColor);
    rule.style.setProperty("padding", approvedPadding);

Chuỗi truyền vào insertRule ở ví dụ này là selector và rule rỗng cố định do ứng dụng định nghĩa. Giá trị động được gán qua API property sau khi validation. Không thay selector hoặc toàn bộ rule bằng chuỗi do người dùng gửi.

Nếu dùng constructable stylesheet, CSSStyleSheet.replaceSync hoặc replace, nội dung đầu vào vẫn được CSS parser phân tích như stylesheet. Chỉ dùng nội dung được tạo từ template tin cậy và dữ liệu đã được kiểm soát; không xem API CSSOM là sanitizer.

### 4.3. Tránh nội suy dữ liệu vào selector

Selector quyết định phần tử nào nhận rule. Không cho người dùng cung cấp selector tùy ý nếu họ không cần khả năng đó. Selector rộng có thể ảnh hưởng toàn bộ trang, thay đổi giao diện component khác hoặc làm phát sinh truy vấn style tốn tài nguyên.

Nếu cần chọn một phần tử, dùng ID hoặc class được ứng dụng quản lý. Nếu một identifier bắt buộc đến từ dữ liệu, CSS.escape có thể giúp biểu diễn identifier hợp lệ trong selector:

    const selector = "." + CSS.escape(approvedClassToken);
    const element = document.querySelector(selector);

CSS.escape chỉ escape một CSS identifier. Nó không escape một selector hoàn chỉnh, không xử lý declaration value, không kiểm tra URL và không thay thế allowlist. Vẫn phải xác nhận giá trị đó thuộc tập identifier mà ứng dụng cho phép.

### 4.4. Không nhận at-rule hoặc toàn bộ stylesheet tùy ý

At-rule có thể thay đổi cách tải tài nguyên, font, animation, media condition hoặc phạm vi áp dụng style. Không cho dữ liệu người dùng tự tạo @import, @font-face, @keyframes, @namespace hoặc rule khác nếu sản phẩm không có thiết kế và kiểm soát cụ thể.

Nếu cần cấu hình animation, cung cấp lựa chọn tên animation đã định nghĩa và tham số có giới hạn. Nếu cần chọn font, dùng font đã được đóng gói hoặc host trong nguồn đáng tin cậy. Không cho phép người dùng tạo rule có thể tải tài nguyên tùy ý.

## 5. URL và resource loading trong CSS

### 5.1. CSS có thể tải tài nguyên

Một số CSS value có thể tham chiếu tài nguyên bên ngoài, ví dụ background-image, cursor, font-face source và các function như url() hoặc image-set(). Khi browser áp dụng style, nó có thể gửi request để tải tài nguyên đó.

Điều này tạo ra rủi ro riêng:

- Trình duyệt có thể liên hệ tới host ngoài chính sách.
- Request có thể tiết lộ địa chỉ IP, thời điểm truy cập hoặc một số metadata của người xem.
- Tài nguyên bên ngoài có thể theo dõi người dùng hoặc thay đổi nội dung được tải.
- Nếu server xử lý CSS hoặc tải tài nguyên thay client, có thể phát sinh rủi ro truy cập mạng nội bộ.
- URL trong stylesheet có thể tạo thêm request ngay cả khi người dùng không chủ động nhấp vào liên kết.

Không nhận chuỗi CSS tùy ý chứa URL. Với ảnh nền hoặc font, ưu tiên dùng asset ID do máy chủ quản lý rồi ánh xạ sang URL nội bộ đã kiểm soát.

### 5.2. Nếu nghiệp vụ cần URL trong CSS

Nếu có nhu cầu thật sự cho phép URL tài nguyên, hãy xử lý nó như một trường URL riêng:

1. Parse URL bằng thư viện chuẩn.
2. Xác định absolute hoặc relative URL theo hợp đồng.
3. Allowlist scheme, hostname, port và nguồn được phép.
4. Với tài nguyên nội bộ, ánh xạ ID tài sản sang URL do máy chủ tạo.
5. Với tài nguyên bên ngoài, áp dụng chính sách host và kiểm soát redirect phù hợp.
6. Đưa URL vào CSS qua builder hoặc API có cấu trúc; tránh nối chuỗi vào CSS grammar.
7. Giới hạn loại tài nguyên, kích thước và thời gian tải khi hệ thống có quyền kiểm soát.

URL validation không thay thế CSS value validation. Ngược lại, một CSS parser chấp nhận giá trị url() không chứng minh đích tải là an toàn.

### 5.3. Phân biệt CSS URL với URL trong HTML

Một URL có thể được đặt trong href, src hoặc CSS url(). Mỗi vị trí có parser và policy riêng:

- Trong href hoặc src, giá trị đi qua HTML attribute context rồi được diễn giải như URL.
- Trong CSS url(), giá trị đi qua CSS grammar rồi được resource loader xử lý.
- Khi URL được tạo từ path hoặc query động, cần encode từng URL component.
- Khi CSS được nhúng trong HTML, còn phải xem ranh giới HTML của thẻ style hoặc style attribute.

Không dùng HTML attribute encoder để encode CSS url(). Không dùng CSS.escape để encode URL. Không dùng URL component encoder để tạo một declaration CSS hoàn chỉnh.

## 6. Style attribute trong HTML và thẻ style

### 6.1. HTML attribute encoding chỉ bảo vệ lớp ngoài

Khi server render:

    <div style="color: [dynamicValue]">Nội dung</div>

Có hai lớp cần xét:

1. HTML attribute context: dấu nháy hoặc ký tự cấu trúc không được phép kết thúc attribute.
2. CSS declaration context: giá trị color phải là một màu được chấp nhận theo chính sách.

Attribute encoding bảo vệ cú pháp HTML bên ngoài nhưng không giới hạn ý nghĩa CSS bên trong. Nếu dynamicValue là một chuỗi CSS không được kiểm soát, trình duyệt vẫn có thể parse nó như một declaration list hoặc giá trị có chức năng khác.

Không nên nhận nguyên chuỗi style từ người dùng chỉ vì template engine có auto-escaping. Hãy validate kiểu giá trị, gán qua DOM property hoặc render một giá trị CSS đã được tạo từ dữ liệu có cấu trúc và allowlist.

### 6.2. Nội dung thẻ style là raw text trong HTML

Nội dung của thẻ style được HTML parser xử lý theo quy tắc raw-text element rồi CSS parser xử lý tiếp. Vì vậy, việc HTML-escape nội dung như text node không tạo ra một stylesheet đúng và an toàn. Một chuỗi có thể ảnh hưởng cách HTML parser nhận diện điểm kết thúc của phần tử style trước khi CSS parser nhận nội dung còn lại.

Không nội suy CSS không tin cậy trực tiếp vào:

    <style>
      /* CSS do ứng dụng kiểm soát */
    </style>

Nếu cần style động, hãy tạo rule qua CSSOM với selector cố định và declaration value đã kiểm tra, hoặc phục vụ stylesheet được tạo từ dữ liệu đã được kiểm soát qua một pipeline riêng. Không dùng HTML entity encoding như biện pháp làm sạch CSS.

### 6.3. CSS file được tạo phía server

Một số hệ thống tạo stylesheet riêng cho tenant, theme hoặc báo cáo. Khi đó cần:

- Chỉ tạo từ schema dữ liệu có cấu trúc và allowlist property.
- Không nhận raw CSS từ client trừ khi sản phẩm có bộ biên tập CSS chuyên biệt với sandbox và sanitizer được đánh giá kỹ.
- Đặt Content-Type là text/css và charset phù hợp.
- Không cho nội dung tenant này được ghi vào stylesheet dùng chung cho tenant khác.
- Tách quyền ghi và đọc; không để người dùng thay đổi file CSS ứng dụng hoặc file tĩnh có đặc quyền.
- Đặt cache key theo tenant, phiên bản theme và quyền truy cập phù hợp.
- Giới hạn kích thước stylesheet, số rule và độ phức tạp.
- Có kiểm thử parser và review thay đổi trước khi phát hành nếu stylesheet có ảnh hưởng rộng.

CSS file được host trên cùng origin có thể có quyền truy cập và tác động khác với tài nguyên bên ngoài. Cần phân loại stylesheet theo nguồn, quyền và nơi được nhúng.

## 7. CSS custom properties và biến động

Custom properties như --accent-color hoặc --panel-gap giúp xây dựng theme có cấu trúc. Tuy nhiên, chúng vẫn chứa token stream CSS và có thể được dùng trong nhiều property thông qua var(). Không nên coi mọi custom property là một trường văn bản an toàn.

Thiết kế an toàn:

- Định nghĩa tên custom property trong stylesheet tin cậy.
- Chỉ cho phép một tập tên biến cần thiết.
- Xác định kiểu giá trị mong đợi cho từng biến, ví dụ màu, số hoặc khoảng cách.
- Validate giá trị trước khi gọi style.setProperty.
- Không cho phép người dùng tạo biến tùy ý rồi tham chiếu nó trong các property nhạy cảm.
- Tránh đưa URL không tin cậy vào custom property được dùng trong url() hoặc property tải tài nguyên.

Ví dụ:

    const themeColors = {
      ocean: "#145a7a",
      forest: "#245c42",
      neutral: "#4b5563"
    };

    const color = themeColors[requestedTheme] || themeColors.neutral;
    root.style.setProperty("--accent-color", color);

Tên biến cố định và giá trị đến từ allowlist giúp giữ grammar và ngữ nghĩa trong phạm vi ứng dụng.

## 8. CSS parser, sanitizer và giới hạn của regex

CSS có grammar phức tạp với function, escape sequence, comment, string, nested rule và at-rule. Regex tự viết khó mô phỏng cách browser parse CSS và dễ bỏ sót các dạng biểu diễn tương đương.

Nếu sản phẩm cần chấp nhận CSS do người dùng tạo, cần một thiết kế riêng:

- Dùng CSS parser hoặc sanitizer chuyên dụng, được duy trì và cấu hình rõ ràng.
- Parse thành cấu trúc rule và declaration thay vì sửa chuỗi bằng regex.
- Allowlist selector, property và loại rule.
- Xác định kiểu giá trị hợp lệ cho từng property.
- Loại bỏ hoặc kiểm soát url(), @import, font source và các nguồn tải tài nguyên.
- Giới hạn số rule, độ sâu, độ dài, số selector và kích thước đầu ra.
- Không cho phép rule ảnh hưởng tới vùng giao diện ngoài phạm vi người dùng được phép tùy chỉnh.
- Kiểm thử đầu ra bằng trình duyệt hoặc CSS parser tương thích với môi trường triển khai.

Sanitizer HTML không mặc nhiên sanitize CSS. Sanitizer CSS cũng không thay thế URL validation, authorization hoặc kiểm soát nguồn tài nguyên. Nếu một thư viện cho phép CSS declarations, phải hiểu chính xác nó xử lý style attribute, thẻ style, selector và URL ra sao.

## 9. Content Security Policy và các lớp phòng vệ bổ sung

Content Security Policy (CSP) có thể hạn chế nguồn stylesheet và cách style được áp dụng. Các chỉ thị như style-src, style-src-elem và style-src-attr có thể được dùng tùy mức hỗ trợ của trình duyệt và chính sách ứng dụng.

Cần lưu ý:

- CSP là lớp phòng vệ bổ sung; không thay thế allowlist property và validation value.
- Chính sách style-src có thể có hành vi fallback giữa các chỉ thị; cần kiểm tra cấu hình thực tế.
- Nonce và hash phù hợp với một số style element inline được kiểm soát; chúng không làm một chuỗi CSS tùy ý trở nên an toàn.
- Việc cho phép inline style có thể làm giảm hiệu lực của chính sách; chỉ mở ngoại lệ khi có lý do rõ ràng.
- CSP report có thể giúp nhận diện vi phạm nhưng không chứng minh mọi CSS injection đã bị ngăn.
- Cần kiểm tra CSP trên các trang có theme, component động, email preview và trang quản trị.

Một số ứng dụng có thể dùng iframe sandbox hoặc tách origin cho nội dung người dùng tùy chỉnh. Đây là lựa chọn kiến trúc cần xem xét quyền truy cập, giao tiếp giữa frame và nguồn tài nguyên. Không nên coi sandbox là lý do để bỏ qua kiểm soát CSS.

## 10. Kiểm soát quyền và phạm vi ảnh hưởng

CSS động thường được lưu theo người dùng, nhóm, tenant hoặc toàn ứng dụng. Phạm vi lưu trữ và render quyết định ai có thể bị ảnh hưởng.

Cần xác định:

- Ai có quyền thay đổi theme hoặc style setting?
- Một người dùng có thể thay đổi style của người dùng khác không?
- CSS được render ở trang công khai, trang quản trị hay cả hai?
- Một stylesheet có được dùng chung giữa nhiều tenant không?
- Người xem có quyền tải các tài nguyên mà CSS tham chiếu không?
- Có thể sửa class hoặc selector khiến CSS tác động tới thành phần ngoài phạm vi không?
- Theme có được cache hoặc chia sẻ qua CDN không?

Áp dụng authorization phía máy chủ khi tạo, cập nhật hoặc đọc cấu hình theme. Không dựa vào việc UI chỉ hiển thị một số lựa chọn. Nếu CSS được chia sẻ, phải kiểm tra quyền trên đối tượng theme và tách namespace theo tenant hoặc ứng dụng.

Một lỗi CSS ở trang quản trị có thể có impact cao hơn cùng lỗi trên trang cá nhân, vì trang quản trị có thể hiển thị dữ liệu nhạy cảm hoặc chứa thao tác đặc quyền. Đánh giá theo nơi stylesheet được áp dụng và đối tượng có thể xem.

## 11. Kiểm thử style attribute và dynamic stylesheet

Kiểm thử cần xác nhận cả cú pháp, giá trị computed style và tác động phụ như tải tài nguyên. Một chuỗi được CSS parser chấp nhận chưa chắc đã đáp ứng chính sách ứng dụng.

### 11.1. Kiểm thử style attribute

- Chỉ property đã được allowlist mới được cập nhật.
- Tên property không đến trực tiếp từ request.
- Giá trị số bị từ chối nếu không hữu hạn hoặc ngoài miền.
- Đơn vị chỉ được tạo từ mã tin cậy.
- Giá trị enum ngoài danh sách bị từ chối hoặc ánh xạ về mặc định an toàn.
- Không có CSS string tùy ý đi vào cssText hoặc style attribute.
- Các giá trị có function hoặc URL không được phép bị từ chối.
- HTML attribute encoding và CSS value validation được kiểm tra như hai lớp riêng.

Kiểm tra computed style để xác nhận trình duyệt áp dụng giá trị mong muốn. Đồng thời kiểm tra DOM để bảo đảm dữ liệu không tạo thêm attribute hoặc thay đổi cấu trúc phần tử.

### 11.2. Kiểm thử dynamic stylesheet

- Selector và rule structure đến từ template tin cậy.
- Không có dữ liệu đầu vào được nội suy vào selector hoặc at-rule tùy ý.
- insertRule chỉ nhận rule tĩnh đã định nghĩa.
- Declaration value được gán qua CSSOM sau validation.
- Không có @import hoặc resource URL ngoài chính sách.
- Số rule, độ dài stylesheet và độ phức tạp selector nằm trong giới hạn.
- CSS được tạo cho tenant hoặc người dùng không ảnh hưởng phạm vi khác.
- Caching không trả stylesheet của tenant này cho tenant khác.

### 11.3. Kiểm thử network và resource loading

Dùng môi trường kiểm thử để quan sát request mạng do CSS tạo ra:

- Tài nguyên nào được tải khi áp dụng style?
- Có request tới host ngoài allowlist không?
- Có redirect hoặc DNS resolution ngoài chính sách không?
- Tài nguyên có được tải trước khi người dùng tương tác không?
- Cache có làm lộ hoặc chia sẻ tài nguyên giữa các tenant không?
- CSP có ghi nhận vi phạm như dự kiến không?

Không cần tải tài nguyên nhạy cảm hoặc thực hiện truy cập trái phép để kiểm tra. Có thể dùng endpoint thử nghiệm do tổ chức kiểm soát và xác nhận request, header cùng log.

### 11.4. Regression test

Mỗi lỗi CSS injection hoặc tải tài nguyên ngoài chính sách cần có test hồi quy tại đúng đường xử lý. Khi nâng cấp browser support, CSS framework, sanitizer hoặc component library, kiểm tra lại CSS parser behavior, CSSOM API và CSP. Kiểm tra cả server-side rendering, client-side hydration và stylesheet được tải trễ.

## 12. Sai lầm thường gặp

- **HTML-escape rồi coi CSS đã an toàn:** HTML encoding chỉ bảo vệ lớp HTML, không giới hạn CSS grammar hoặc ý nghĩa property.
- **Nhận nguyên style string từ client:** trao quyền tạo declaration tùy ý cho dữ liệu không tin cậy.
- **Dùng cssText cho dữ liệu động:** toàn bộ chuỗi được parse như danh sách khai báo CSS.
- **Nối chuỗi tạo CSS:** dữ liệu có thể thay đổi property, value hoặc cấu trúc rule.
- **Cho phép property name tùy ý:** property có thể có ngữ nghĩa hoặc tác động tải tài nguyên ngoài dự kiến.
- **Chỉ kiểm tra CSS parser chấp nhận:** cú pháp hợp lệ không đồng nghĩa với giá trị được nghiệp vụ cho phép.
- **Cho người dùng tạo selector tùy ý:** rule có thể ảnh hưởng nhiều phần tử hoặc vùng giao diện khác.
- **Dùng CSS.escape như sanitizer:** hàm này chỉ escape identifier trong selector, không xử lý CSS value hoặc URL.
- **Nội suy dữ liệu vào thẻ style:** có thể phá vỡ ranh giới HTML raw-text và CSS grammar.
- **Cho phép url() hoặc @import tự do:** có thể tạo request ngoài chính sách và rò rỉ metadata.
- **Dùng regex để làm sạch CSS:** regex không thay thế CSS parser.
- **Cho phép custom property tùy ý:** biến có thể được dùng lại trong property nhạy cảm hoặc URL context.
- **Dùng CSP thay kiểm soát đầu vào:** CSP là lớp bổ sung, không phải biện pháp xác nhận dữ liệu.
- **Bỏ qua quyền và tenant isolation:** stylesheet được lưu chung có thể ảnh hưởng người dùng hoặc khách hàng khác.
- **Không kiểm tra network request:** CSS có thể tải tài nguyên mà chỉ nhìn computed style không phát hiện.

## 13. Checklist review

Trước khi phát hành tính năng style attribute hoặc dynamic stylesheet, hãy xác nhận:

- [ ] Dữ liệu đầu vào là schema có cấu trúc, không phải raw CSS tùy ý.
- [ ] Property name đến từ mã tin cậy hoặc allowlist rõ ràng.
- [ ] Giá trị được kiểm tra theo kiểu và miền riêng của property.
- [ ] Số, đơn vị, màu, enum và font được giới hạn theo design system.
- [ ] Không gán dữ liệu không tin cậy vào cssText.
- [ ] Không ghép chuỗi người dùng vào style attribute hoặc thẻ style.
- [ ] Selector và at-rule của stylesheet đến từ template tin cậy.
- [ ] insertRule và CSSOM chỉ được dùng với cấu trúc rule cố định.
- [ ] CSS.escape chỉ được dùng cho identifier khi cần, không bị coi là sanitizer.
- [ ] URL trong CSS được parse và kiểm tra theo resource policy.
- [ ] @import, font source và các tài nguyên ngoài được kiểm soát.
- [ ] Custom property có tên và kiểu giá trị được định nghĩa.
- [ ] CSS sanitizer chuyên dụng được dùng nếu sản phẩm cần chấp nhận CSS do người dùng tạo.
- [ ] CSP style-src, style-src-elem và style-src-attr được xem xét theo môi trường.
- [ ] Quyền chỉnh sửa theme và phạm vi áp dụng stylesheet được kiểm tra phía máy chủ.
- [ ] Có kiểm thử computed style, CSSOM, DOM, network request và tenant isolation.
- [ ] Log không lưu CSS payload hoặc dữ liệu nhạy cảm không cần thiết.

Style attribute và dynamic stylesheet đều đưa dữ liệu vào CSS parser, vì vậy cần kiểm soát property, selector, rule và URL theo đúng ngữ nghĩa của chúng. Ưu tiên class và design token cố định; khi cần style động, dùng property cụ thể hoặc CSSOM với cấu trúc rule tin cậy và giá trị đã xác minh. Kết hợp kiểm soát nguồn tài nguyên, quyền chỉnh sửa, CSP và kiểm thử trình duyệt giúp hạn chế CSS injection, thay đổi giao diện trái phép và request ngoài chính sách.
