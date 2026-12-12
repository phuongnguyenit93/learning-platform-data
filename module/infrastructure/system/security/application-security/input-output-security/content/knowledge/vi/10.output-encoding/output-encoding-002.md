# HTML text node và attribute context

## Mục tiêu

Khi ứng dụng đưa dữ liệu không tin cậy vào HTML, trình duyệt sẽ phân tích nội dung theo cấu trúc của tài liệu. Cùng một chuỗi có thể được hiểu là văn bản hiển thị, giá trị của thuộc tính, tên thuộc tính, URL, JavaScript hoặc một phần markup tùy vị trí chèn. Vì vậy, HTML output encoding phải phù hợp với đúng context tại điểm xuất dữ liệu.

Hai context cơ bản thường gặp là **HTML text node** và **HTML attribute value**. Text node chứa nội dung văn bản giữa các thẻ. Attribute value chứa giá trị của thuộc tính trong thẻ mở. Quy tắc escape của hai vị trí này khác nhau. Dùng encoder không đúng context có thể làm hỏng hiển thị hoặc khiến dữ liệu bị trình duyệt diễn giải thành cấu trúc HTML ngoài ý muốn.

Bài học này trình bày cách hiển thị văn bản an toàn, cách đưa dữ liệu vào thuộc tính HTML, giới hạn của HTML attribute encoding và các API DOM nên sử dụng. Nội dung thuộc phạm vi bảo vệ dữ liệu đầu vào và đầu ra của ứng dụng, nhằm giảm nguy cơ XSS, injection và rò rỉ dữ liệu qua giao diện.

Sau bài học, người học có thể:

1. Phân biệt HTML text node với HTML attribute value.
2. Chọn đúng cách encode cho nội dung văn bản và giá trị thuộc tính.
3. Sử dụng template engine và DOM API an toàn.
4. Nhận diện thuộc tính có ngữ nghĩa đặc biệt như URL, event handler, style và srcdoc.
5. Tránh double encoding, giải mã không cần thiết và các API chèn HTML nguy hiểm.
6. Kiểm thử mọi điểm xuất dữ liệu trong giao diện và các template được render phía máy chủ.

## 1. HTML parser diễn giải dữ liệu theo vị trí

HTML là một ngôn ngữ có cấu trúc. Trình duyệt không chỉ hiển thị mọi ký tự trong response như văn bản; nó phân tích markup, nhận diện thẻ, thuộc tính, entity và các nội dung đặc biệt. Khi dữ liệu động được ghép vào HTML, vị trí ghép quyết định cách parser hiểu các ký tự.

Ví dụ khái niệm:

    <p>Xin chào, [displayName]</p>
    <input value="[displayName]">

Ở ví dụ đầu, displayName nằm trong text node của phần tử p. Ở ví dụ thứ hai, displayName nằm trong giá trị thuộc tính value. Hai vị trí này có quy tắc xử lý ký tự khác nhau.

Cần phân biệt:

- **Text node:** nội dung văn bản giữa thẻ mở và thẻ đóng, ví dụ nội dung của p, span, label hoặc heading.
- **Attribute value:** giá trị của một thuộc tính trong thẻ mở, ví dụ value, title, alt, aria-label hoặc data-*.
- **Attribute name:** tên thuộc tính, ví dụ href, class, value. Đây là phần cấu trúc HTML và không nên lấy trực tiếp từ dữ liệu người dùng.
- **URL-valued attribute:** thuộc tính có giá trị được diễn giải tiếp như URL, ví dụ href, src, action hoặc formaction.
- **Executable hoặc parser-specific attribute:** thuộc tính có thể mang mã hoặc một ngôn ngữ con, ví dụ onclick, onerror, style hoặc srcdoc.

HTML text encoding và HTML attribute encoding chỉ giải quyết việc dữ liệu không trở thành cú pháp HTML trong context tương ứng. Chúng không tự xác minh URL có an toàn hay không, không làm sạch JavaScript và không thay thế sanitization khi sản phẩm cần cho phép rich HTML.

## 2. HTML text node context

### 2.1. Vì sao text node cần encoding?

Trong text node, các ký tự có ý nghĩa cấu trúc với HTML cần được biểu diễn dưới dạng character reference để trình duyệt hiển thị chúng như dữ liệu. Tối thiểu, encoder dành cho HTML text phải xử lý:

- Dấu ampersand (&), để tránh một chuỗi giống character reference bị parser hiểu thành entity.
- Dấu nhỏ hơn (<), vì ký tự này có thể mở đầu một thẻ.
- Dấu lớn hơn (>), thường được encode cùng để tạo đầu ra nhất quán và tránh một số trường hợp cú pháp đặc biệt.

Dấu nháy đơn và nháy kép không có vai trò phân cách thuộc tính khi chúng nằm trong text node, nhưng encoder HTML tổng quát thường encode cả hai. Việc dùng encoder HTML text chuẩn của framework giúp tránh phải tự quản lý từng ký tự.

Ví dụ: nếu tên hiển thị là một chuỗi có dấu nhỏ hơn, dấu ampersand hoặc dấu nháy, ứng dụng cần hiển thị đúng nguyên văn tên đó. Hãy để template engine có auto-escaping xử lý giá trị trong text node, hoặc dùng DOM API tạo text node.

### 2.2. Ưu tiên textContent và text node

Khi thao tác DOM trong trình duyệt, dùng textContent hoặc createTextNode để chèn dữ liệu như văn bản:

    const label = document.createElement("span");
    label.textContent = userProvidedName;
    container.appendChild(label);

Hoặc cập nhật nội dung văn bản của một phần tử hiện có:

    statusElement.textContent = statusMessage;

Các API này tạo hoặc thay đổi node văn bản. Trình duyệt không parse chuỗi đầu vào thành markup HTML. Các ký tự đặc biệt được hiển thị như nội dung văn bản.

Tránh dùng innerHTML để hiển thị một chuỗi chỉ cần được xem là văn bản:

    // Cách an toàn cho text node:
    messageElement.textContent = userComment;

    // Không an toàn với dữ liệu không tin cậy:
    messageElement.innerHTML = userComment;

innerHTML yêu cầu trình duyệt parse chuỗi như HTML. Nếu dữ liệu có markup hoặc nội dung có thể thực thi, việc gán trực tiếp có thể tạo ra XSS. Việc chỉ kiểm tra vài ký tự nguy hiểm trước khi gán không phải biện pháp thay thế cho textContent hoặc một sanitizer chuyên dụng.

### 2.3. Text node trong template phía máy chủ

Template engine hiện đại thường có cơ chế auto-escaping cho biểu thức được render vào HTML text context. Tuy nhiên, phải xác minh framework và cú pháp cụ thể:

- Cú pháp interpolation thông thường có tự động escape hay không?
- Có cú pháp raw HTML hoặc safe string tắt escape không?
- Một helper có trả về HTML đã đánh dấu là an toàn hay không?
- Giá trị được đưa vào text node hay bị lồng vào một context khác?
- Template có được dùng lại trong email HTML, trang web hoặc một loại tài liệu khác không?

Ví dụ khái niệm:

    <!-- Dùng interpolation có auto-escaping của template engine -->
    <p>{{ userComment }}</p>

Cú pháp trên chỉ an toàn nếu framework thực sự áp dụng HTML text escaping tại vị trí đó. Không suy luận chỉ từ hình thức dấu ngoặc. Hãy đọc tài liệu framework, kiểm tra cấu hình và viết test cho template.

Nếu sản phẩm cần hiển thị HTML giàu định dạng do người dùng tạo, text encoding sẽ hiển thị markup như văn bản. Khi đó, phải dùng sanitizer HTML với allowlist thẻ, thuộc tính và URL được phép. Chỉ sau khi sanitizer đã tạo ra HTML theo chính sách mới được dùng cơ chế render raw HTML tương ứng. Sanitizer cần được duy trì và cấu hình theo đúng context; không tự viết bằng regex.

## 3. HTML attribute value context

### 3.1. Giá trị thuộc tính có quy tắc khác text node

Trong thẻ HTML, giá trị thuộc tính thường được đặt trong dấu nháy kép hoặc nháy đơn:

    <input value="[displayName]">
    <button title="[helpText]">Thông tin</button>

Trong context này, dấu nháy dùng để kết thúc giá trị thuộc tính. Dấu ampersand cũng có thể mở đầu character reference, còn dấu nhỏ hơn và các ký tự cấu trúc khác có thể gây ra cách parse ngoài dự kiến. Encoder dành cho HTML attribute phải escape tối thiểu các ký tự có thể làm thay đổi cú pháp thuộc tính, đặc biệt là ampersand, dấu nháy phân cách và dấu nhỏ hơn. Thực tế nên dùng encoder attribute chuẩn của framework, thường encode cả dấu nháy đơn và kép, dấu lớn hơn cùng các ký tự cần thiết khác.

Luôn đặt giá trị thuộc tính trong dấu nháy. Không tạo thuộc tính không có dấu nháy bằng cách nối chuỗi. Dấu cách, dấu bằng hoặc ký tự điều khiển trong một giá trị không được quote có thể làm parser hiểu phần còn lại thành thuộc tính khác hoặc cấu trúc khác.

Ví dụ khái niệm:

    <!-- Giá trị động nằm trong attribute value đã quote -->
    <input value="{{ displayName }}">
    <span title="{{ tooltipText }}">Di chuột để xem</span>

Đây chỉ là mẫu an toàn khi template engine hỗ trợ context-aware auto-escaping cho attribute value. Không thay thế cơ chế escape bằng cách tự nối chuỗi vào HTML.

### 3.2. Dùng đúng dấu nháy và encoder

Nếu phải serialize HTML thủ công ở phía máy chủ, encoder phải khớp với cách đặt dấu nháy:

- Với thuộc tính đặt trong dấu nháy kép, ký tự nháy kép trong dữ liệu phải được encode.
- Với thuộc tính đặt trong dấu nháy đơn, ký tự nháy đơn trong dữ liệu phải được encode.
- Dấu ampersand cần được encode để tránh parser diễn giải entity ngoài dự kiến.
- Dấu nhỏ hơn nên được encode trong attribute context.
- Nên dùng encoder chuẩn có chính sách nhất quán, thay vì tự chọn một vài phép thay thế.

Không dùng encoder text node như một giả định thay thế cho encoder attribute. Một encoder tổng quát có thể encode nhiều ký tự hơn mức tối thiểu, nhưng điều quan trọng là thư viện phải được thiết kế và kiểm thử cho context đích.

Không encode dữ liệu nhiều lần. Nếu một template engine đã auto-escape giá trị, không gọi thêm HTML encoder trước khi truyền vào template. Double encoding có thể làm người dùng nhìn thấy chuỗi entity thay vì ký tự ban đầu, đồng thời làm cho các lớp xử lý khó xác định dữ liệu đang ở dạng nào.

### 3.3. Attribute name phải là cấu trúc cố định

Không cho dữ liệu người dùng quyết định tên thuộc tính. Ví dụ, không tạo một chuỗi HTML bằng cách ghép tên thuộc tính tùy ý từ request:

    // Không xây dựng tên thuộc tính từ dữ liệu người dùng.
    const attributeName = requestValue;
    element.setAttribute(attributeName, value);

Một tên thuộc tính động có thể thay đổi cách trình duyệt xử lý phần tử. Nếu nghiệp vụ cần chọn một trong vài thuộc tính, ánh xạ giá trị đầu vào sang allowlist tên thuộc tính cố định ở phía máy chủ hoặc mã ứng dụng. Không chấp nhận tên thuộc tính tùy ý.

Tương tự, không cho người dùng tự cung cấp tên thẻ hoặc một đoạn markup rồi chèn trực tiếp. Nếu cần một bộ dựng giao diện linh hoạt, dùng schema dữ liệu đã định nghĩa, component được phép và thuộc tính được allowlist.

## 4. Dùng DOM API an toàn cho attribute

### 4.1. setAttribute với tên thuộc tính cố định

Khi cần gán một thuộc tính dữ liệu thông thường bằng JavaScript, có thể dùng setAttribute với tên thuộc tính cố định:

    const link = document.createElement("a");
    link.setAttribute("title", userProvidedTitle);
    link.textContent = userProvidedLabel;

Trình duyệt tiếp nhận giá trị dưới dạng thuộc tính qua DOM API; ứng dụng không cần tự HTML-encode chuỗi trước khi gọi setAttribute. Khi serialize DOM thành HTML, trình duyệt sẽ xử lý biểu diễn phù hợp.

Tuy nhiên, setAttribute không làm mọi thuộc tính trở nên an toàn. Tên thuộc tính và ngữ nghĩa của thuộc tính vẫn quan trọng. Không đặt dữ liệu không tin cậy vào thuộc tính event handler như onclick, onerror hoặc vào thuộc tính có thể thực thi nội dung. Không gán một chuỗi không kiểm soát vào style hoặc srcdoc.

### 4.2. Dùng property chuyên biệt khi phù hợp

Với một số thuộc tính, property của DOM rõ nghĩa và ít lỗi hơn:

    input.value = userProvidedValue;
    image.alt = userProvidedDescription;
    element.title = helpText;

Với nội dung hiển thị, textContent vẫn là lựa chọn phù hợp. Dùng API chuyên biệt giúp thể hiện rõ dữ liệu được dùng làm giá trị form, mô tả ảnh hay nội dung văn bản.

Không nên gán dữ liệu không tin cậy vào innerHTML, outerHTML, insertAdjacentHTML hoặc document.write. Nếu cần tạo cấu trúc, hãy tạo element bằng createElement, gán thuộc tính cố định qua property hoặc setAttribute phù hợp, rồi thêm text node bằng textContent.

### 4.3. setAttribute không thay thế kiểm tra ngữ nghĩa

Ví dụ, setAttribute("href", value) sẽ đặt giá trị cho href, nhưng không tự xác minh URL có dùng scheme được phép hay trỏ tới miền đáng tin cậy. Nếu giá trị là URL do người dùng kiểm soát, cần:

1. Parse bằng URL parser chuẩn.
2. Kiểm tra scheme được phép, thường chỉ HTTPS hoặc một tập scheme nghiệp vụ đã định nghĩa.
3. Kiểm tra hostname hoặc đích theo chính sách nếu liên kết phải thuộc miền cho phép.
4. Tạo URL bằng URL builder khi cần ghép query hoặc path.
5. Gán giá trị đã được xác minh vào href.
6. Vẫn để framework hoặc DOM API xử lý việc đặt giá trị attribute.

Không dùng HTML attribute encoding để thay cho URL validation. Hai lớp bảo vệ có mục tiêu khác nhau.

## 5. Những thuộc tính cần xử lý riêng

HTML attribute context là một nhóm lớn, nhưng không phải tất cả thuộc tính đều chỉ chứa văn bản thuần. Một số thuộc tính có parser hoặc ngữ nghĩa riêng. HTML attribute encoding không đủ để bảo vệ những context lồng này.

| Nhóm thuộc tính | Ví dụ | Kiểm soát cần có |
|---|---|---|
| Văn bản thông thường | title, alt, aria-label, value, data-* | Attribute encoding đúng context hoặc DOM property/API an toàn |
| URL | href, src, action, formaction | Parse URL, allowlist scheme/host, encode từng URL component khi tạo, sau đó xử lý HTML attribute context |
| Event handler | onclick, onerror, onload | Không đưa dữ liệu không tin cậy vào; gắn event bằng addEventListener với hàm cố định |
| CSS | style | Không ghép CSS từ dữ liệu không tin cậy; dùng property cụ thể và allowlist giá trị |
| HTML lồng nhau | srcdoc | Tránh nhận HTML không tin cậy; nếu cần rich content, sanitize theo chính sách và cô lập phù hợp |
| Nguồn dữ liệu nhiều URL | srcset | Dùng parser hoặc builder đúng cú pháp srcset, kiểm tra từng URL và từng descriptor |

### 5.1. URL-valued attributes

Các thuộc tính href, src, action và formaction có thể khiến trình duyệt điều hướng hoặc tải tài nguyên. HTML attribute encoding chỉ bảo vệ cú pháp của giá trị trong thẻ. Nó không ngăn một URL có scheme không được phép.

Ví dụ, một chuỗi có thể được encode đúng để nằm trong thuộc tính href nhưng vẫn là một URL không an toàn. Do đó, cần kiểm tra URL sau khi parse và áp dụng allowlist scheme. Nếu chỉ chấp nhận liên kết HTTPS, từ chối các scheme khác theo chính sách. Nếu chỉ chấp nhận một số host, so sánh hostname đã parse thay vì dùng kiểm tra chuỗi con.

Khi URL có query parameter hoặc path segment động, encode từng thành phần bằng URL builder. Sau đó, khi đưa toàn bộ URL vào HTML attribute trong server-side template, template engine tiếp tục phải áp dụng attribute escaping. Đây là hai lớp khác nhau: URL component encoding giữ đúng cấu trúc URL; HTML attribute encoding giữ đúng cấu trúc tài liệu HTML.

Với liên kết mở tab mới bằng target="_blank", đặt rel="noopener noreferrer" theo chính sách để tránh trang đích kiểm soát ngữ cảnh cửa sổ mở ban đầu và hạn chế rò rỉ referrer nếu phù hợp.

### 5.2. Event handler attributes

Không đưa dữ liệu người dùng vào onclick, onerror hoặc các thuộc tính on* khác. Các thuộc tính này chứa JavaScript context. HTML attribute encoding không biến một đoạn JavaScript thành dữ liệu an toàn; nó chỉ xử lý cú pháp HTML của giá trị thuộc tính.

Thay vào đó, gắn event listener trong mã ứng dụng:

    button.addEventListener("click", handleButtonClick);

Hàm handleButtonClick nên là hàm đã được định nghĩa trong mã tin cậy. Dữ liệu đầu vào có thể được đọc như giá trị dữ liệu và xử lý qua API an toàn, không được chuyển thành mã thực thi bằng eval hoặc Function.

### 5.3. style và CSS context

Không nối dữ liệu không tin cậy vào thuộc tính style hoặc một đoạn CSS. CSS có cú pháp và các khả năng tải tài nguyên riêng. HTML attribute escaping không thay thế CSS encoding hoặc validation giá trị CSS.

Nếu cần cho người dùng chọn màu, kích thước hoặc một tùy chọn trình bày, ánh xạ lựa chọn sang tập giá trị được hỗ trợ, rồi gán bằng DOM style property phù hợp. Ví dụ, chọn một màu từ danh sách cố định thay vì nhận một chuỗi CSS tùy ý.

### 5.4. srcdoc và HTML lồng nhau

srcdoc nhận một tài liệu HTML để hiển thị trong iframe. Đây là HTML context lồng bên trong attribute context. Chỉ attribute-encode chuỗi không đủ để làm nội dung HTML bên trong an toàn.

Ưu tiên không nhận HTML tùy ý vào srcdoc. Nếu sản phẩm cần nội dung rich HTML, dùng sanitizer HTML được cấu hình chặt chẽ, cân nhắc iframe sandbox với quyền tối thiểu và kiểm soát nguồn nội dung. Không xem iframe sandbox là lý do để bỏ qua sanitization hoặc kiểm soát nguồn.

## 6. Template engine, auto-escaping và các lối tắt nguy hiểm

Auto-escaping là cơ chế quan trọng, nhưng chỉ có hiệu lực khi template engine biết context đích và không bị tắt. Cần review:

- Biểu thức thông thường trong text node và attribute value có được escape tự động không?
- Framework có context-aware escaping hay chỉ dùng một HTML encoder chung?
- Có helper đánh dấu nội dung là safe hoặc raw không?
- Có directive tương đương với raw HTML, unescaped interpolation hoặc dangerouslySetInnerHTML không?
- Template có ghép các mảnh HTML được tạo ở nhiều lớp không?
- Một component có nhận dữ liệu đã encode từ component khác rồi encode lần nữa không?
- SSR và client-side rendering có áp dụng cùng quy tắc không?

Một lối tắt như đánh dấu chuỗi là HTML an toàn thường làm mất bảo vệ auto-escaping. Chỉ dùng khi giá trị được tạo từ nội dung tin cậy hoặc đã qua sanitizer chuyên dụng với allowlist phù hợp. Phải hiểu rõ phạm vi của sanitizer và nơi kết quả được chèn.

Không giả định template an toàn chỉ vì framework hiện đại. Một số framework escape interpolation trong text node nhưng có quy tắc khác cho attribute, raw HTML hoặc binding đặc biệt. Hãy dùng cú pháp chính thức và kiểm tra phiên bản framework.

## 7. Tránh encode sai thời điểm và double encoding

Lưu dữ liệu nghiệp vụ ở dạng chuẩn, không HTML-encode ngay khi nhận hoặc trước khi lưu vào database. Cùng một giá trị có thể được dùng trong nhiều context:

- Hiển thị như text node.
- Hiển thị trong title hoặc aria-label.
- Trả về qua JSON API.
- Đưa vào email HTML.
- Ghi vào log có cấu trúc.

Mỗi đích cần cách xử lý riêng. Nếu lưu HTML-encoded rồi sau đó template engine tiếp tục auto-escape, người dùng có thể thấy entity như văn bản. Nếu ứng dụng HTML-decode dữ liệu để sửa hiển thị, có thể vô tình tái tạo ký tự cấu trúc và tạo lỗ hổng ở một điểm xuất khác.

Quy trình khuyến nghị:

    Nhận dữ liệu
        |
        v
    Parse và validate theo hợp đồng
        |
        v
    Lưu giá trị miền nghiệp vụ ở dạng chuẩn
        |
        +------> HTML text node: HTML text escaping
        |
        +------> HTML attribute: attribute escaping
        |
        +------> URL: validate URL + encode component + attribute escaping nếu nhúng HTML
        |
        +------> JSON: JSON serializer
        |
        +------> Log: structured logging + redaction

Không dùng một hàm escape chung cho mọi đích. Không decode một giá trị chỉ để hiển thị. Không truyền trạng thái mơ hồ kiểu “đã sạch” hoặc “đã encode” mà không ghi rõ nó đã được xử lý theo context nào.

## 8. Ví dụ tổng hợp: trang hồ sơ người dùng

Giả sử một trang hồ sơ hiển thị tên người dùng, email, ảnh đại diện và một liên kết website do người dùng cung cấp.

### 8.1. Tên và email trong text node

Tên và email được hiển thị như văn bản. Dùng template auto-escaping hoặc textContent:

    nameElement.textContent = profile.displayName;
    emailElement.textContent = profile.email;

Không cần HTML-decode hay sanitizer vì nghiệp vụ chỉ yêu cầu văn bản. Nếu một tên chứa ký tự có ý nghĩa trong HTML, nó vẫn được hiển thị như văn bản.

### 8.2. Giá trị trong thuộc tính

Nếu email được đặt trong thuộc tính value của input hoặc tên được đặt trong title, dùng template engine có attribute escaping hoặc DOM property:

    emailInput.value = profile.email;
    profileImage.alt = profile.displayName;

Không nối chuỗi để tạo thẻ HTML. Không đặt tên thuộc tính từ dữ liệu profile.

### 8.3. Liên kết website

Website là URL do người dùng cung cấp. Parse URL, chỉ chấp nhận scheme theo chính sách và kiểm tra host nếu cần. Sau khi xác minh, gán bằng thuộc tính href qua DOM API hoặc template engine. Khi render server-side, giá trị URL vẫn cần attribute escaping.

Không coi một chuỗi đã HTML-escaped là URL hợp lệ. Không dùng phép tìm chuỗi con để xác minh host; parse URL và so sánh hostname chính xác theo chính sách.

### 8.4. Ảnh đại diện

Ảnh có thể dùng URL từ kho lưu trữ do máy chủ quản lý. Ưu tiên dùng file ID hoặc URL được máy chủ sinh. Nếu nhận URL bên ngoài, áp dụng allowlist scheme/host và chính sách tải tài nguyên. Giá trị alt phải được xử lý như attribute value. Không đưa dữ liệu vào thuộc tính onerror để xử lý lỗi ảnh; dùng addEventListener với callback tin cậy.

## 9. Kiểm thử HTML text và attribute context

Kiểm thử cần xác nhận dữ liệu được hiển thị đúng như văn bản và không làm thay đổi cấu trúc DOM. Chỉ kiểm tra chuỗi response bằng mắt là chưa đủ; cần kiểm tra DOM sau khi trình duyệt parse.

### 9.1. Bộ dữ liệu kiểm thử

| Dữ liệu kiểm thử | Text node mong đợi | Attribute value mong đợi |
|---|---|---|
| Dấu ampersand | Hiển thị nguyên văn | Giữ nguyên giá trị thuộc tính |
| Dấu nhỏ hơn và lớn hơn | Hiển thị như ký tự | Không tạo thêm thẻ hoặc cấu trúc |
| Dấu nháy kép | Hiển thị nguyên văn | Không kết thúc thuộc tính được quote |
| Dấu nháy đơn | Hiển thị nguyên văn | Không kết thúc thuộc tính dùng nháy đơn |
| Chuỗi giống HTML entity | Hiển thị đúng nội dung gốc | Không bị parser thay đổi ngoài dự kiến |
| Unicode và dấu kết hợp | Hiển thị theo quy tắc của trường | Giá trị được giữ theo hợp đồng |
| Chuỗi rỗng hoặc rất dài | Không làm hỏng cấu trúc trang | Không làm vỡ layout hoặc vượt giới hạn |

Dữ liệu kiểm thử nên bao gồm các ký tự có ý nghĩa với HTML parser, dấu nháy, ampersand, Unicode và trường hợp biên về độ dài. Dùng giá trị thử nghiệm vô hại, không cần thực thi mã trong trình duyệt để chứng minh encoder đúng.

### 9.2. Kiểm thử text node

- Xác nhận nội dung được tạo thành text node, không sinh thêm element ngoài dự kiến.
- Kiểm tra textContent hoặc innerText có giá trị mong đợi.
- Xác nhận các ký tự cấu trúc hiển thị như văn bản.
- Kiểm tra mọi template, preview, email HTML và trang quản trị dùng chung dữ liệu.
- Xác minh không có đường render raw HTML ngoài chính sách.

### 9.3. Kiểm thử attribute value

- Xác nhận thuộc tính vẫn là một thuộc tính duy nhất và giá trị được giữ nguyên.
- Kiểm tra dấu nháy không tạo thêm thuộc tính hoặc thay đổi cấu trúc thẻ.
- Xác nhận tên thuộc tính luôn là giá trị cố định hoặc được chọn từ allowlist.
- Với href, src, action và formaction, kiểm tra scheme và host bằng URL parser.
- Với event handler, style và srcdoc, xác nhận dữ liệu không được gán trực tiếp.
- Kiểm tra cả SSR HTML và DOM sau hydration nếu ứng dụng dùng server-side rendering.

### 9.4. Kiểm thử regression và review

Mỗi lỗi XSS hoặc sai context đã được phát hiện cần có regression test tại đúng điểm xuất dữ liệu. Review mã nên tìm các sink như innerHTML, outerHTML, insertAdjacentHTML, document.write, raw template directive và setAttribute trên thuộc tính có ngữ nghĩa đặc biệt.

Kiểm thử phải chạy với framework và cấu hình gần production. Nếu nâng cấp template engine, sanitizer hoặc thư viện UI, cần kiểm tra lại chế độ auto-escaping và các helper đánh dấu nội dung an toàn.

## 10. Sai lầm thường gặp

- **Dùng text encoder cho mọi context:** text node và attribute value có quy tắc khác nhau; URL, JavaScript và CSS còn có ngữ nghĩa riêng.
- **Không quote attribute:** giá trị động không quote có thể làm thay đổi cấu trúc thẻ.
- **Cho người dùng kiểm soát tên thuộc tính:** attribute name là cấu trúc, cần cố định hoặc allowlist.
- **Nghĩ setAttribute luôn an toàn:** nó không xác minh URL scheme và không làm event handler, style hoặc srcdoc an toàn.
- **Dùng innerHTML để hiển thị văn bản:** trình duyệt sẽ parse dữ liệu như markup.
- **Dùng HTML attribute encoding cho href:** encoding không thay thế URL validation.
- **Đưa dữ liệu vào onclick:** đây là JavaScript context; dùng addEventListener với hàm tin cậy.
- **Nối dữ liệu vào style:** CSS có cú pháp riêng; dùng property và allowlist giá trị.
- **Tin tuyệt đối vào auto-escaping:** raw helper, safe marker hoặc cấu hình có thể tắt cơ chế bảo vệ.
- **Encode trước khi lưu:** gây double encoding và khó tái sử dụng cùng dữ liệu ở nhiều đích.
- **Decode entity để sửa hiển thị:** có thể tái tạo ký tự cấu trúc và tạo lỗi ở điểm xuất sau.
- **Chỉ kiểm tra response thô:** cần xác nhận DOM mà trình duyệt thực sự tạo ra.
- **Sanitize bằng regex:** HTML có cấu trúc phức tạp; dùng parser và sanitizer được duy trì.

## 11. Checklist review

Trước khi đưa một template hoặc thành phần giao diện vào vận hành, hãy xác nhận:

- [ ] Mọi dữ liệu động được phân loại theo vị trí xuất: text node, attribute value hay context lồng.
- [ ] Text node dùng auto-escaping đã xác minh hoặc textContent/createTextNode.
- [ ] Attribute value luôn được quote và dùng attribute escaping hoặc DOM API phù hợp.
- [ ] Attribute name và tên thẻ không lấy tùy ý từ dữ liệu người dùng.
- [ ] Không dùng innerHTML, outerHTML, insertAdjacentHTML hoặc document.write cho dữ liệu không tin cậy.
- [ ] Không đưa dữ liệu vào event handler attributes.
- [ ] Giá trị CSS được ánh xạ qua property và allowlist, không ghép CSS tùy ý.
- [ ] URL-valued attributes được parse và kiểm tra scheme/host trước khi gán.
- [ ] URL component encoding và HTML attribute encoding được áp dụng đúng thứ tự khi URL được nhúng trong HTML.
- [ ] srcdoc và rich HTML được xử lý theo chính sách riêng, có sanitizer phù hợp nếu cần.
- [ ] Dữ liệu được lưu ở dạng chuẩn, không HTML-encode trước khi lưu.
- [ ] Không double-encode hoặc HTML-decode tùy tiện.
- [ ] SSR và client-side rendering có hành vi nhất quán.
- [ ] Có test xác nhận DOM structure, textContent và attribute value với ký tự biên.
- [ ] Các helper raw/safe và điểm tắt auto-escaping được review rõ ràng.

HTML text node và attribute value là hai context riêng biệt, vì vậy dữ liệu phải được xử lý theo vị trí thực tế mà nó được đưa vào. Dùng textContent hoặc text node cho văn bản, dùng attribute escaping hoặc DOM API với tên thuộc tính cố định cho giá trị thuộc tính, và kiểm tra riêng những thuộc tính mang URL, JavaScript, CSS hoặc HTML lồng nhau. Khi ứng dụng encode đúng tại điểm xuất và kiểm thử DOM thực tế, dữ liệu hợp lệ vẫn được hiển thị đầy đủ mà không bị trình duyệt diễn giải thành cấu trúc ngoài ý muốn.
