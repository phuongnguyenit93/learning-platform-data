# Sink nguy hiểm như innerHTML, document.write và eval

JavaScript trong trình duyệt thường nhận dữ liệu từ URL, biểu mẫu, API, bộ nhớ trình duyệt, message hoặc nội dung do người dùng tạo. Dữ liệu đó có thể đi qua nhiều hàm trước khi được hiển thị hay xử lý. Một số API DOM và JavaScript diễn giải chuỗi như markup hoặc mã thực thi. Những API này được gọi là dangerous sinks vì đưa dữ liệu không tin cậy vào chúng có thể tạo ra DOM-based XSS hoặc code injection.

Ba sink tiêu biểu là innerHTML, document.write và eval. innerHTML yêu cầu trình duyệt parse chuỗi như HTML; document.write đưa chuỗi vào luồng parser của tài liệu; eval diễn giải chuỗi thành mã JavaScript. Chúng có ngữ nghĩa khác nhau, nhưng cùng đòi hỏi ứng dụng kiểm soát nghiêm ngặt dữ liệu đi vào.

Bài học này thuộc phạm vi DOM security trong kiểm soát dữ liệu đầu vào và đầu ra. Trọng tâm là lần theo dữ liệu từ source tới sink, thay các API nguy hiểm bằng API giữ dữ liệu ở dạng dữ liệu, và chỉ dùng HTML có định dạng sau khi đã xử lý bằng sanitizer phù hợp.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích vì sao innerHTML, document.write và eval là các sink nguy hiểm.
- Phân biệt DOM-based XSS với code injection qua thực thi chuỗi.
- Nhận diện nguồn dữ liệu không tin cậy và lần theo luồng source-to-sink.
- Thay innerHTML bằng textContent, createElement và DOM API an toàn.
- Thay document.write bằng thao tác DOM có cấu trúc.
- Thay eval bằng JSON.parse, allowlist handler hoặc parser biểu thức giới hạn.
- Dùng HTML sanitizer theo allowlist khi sản phẩm thực sự cần rich text.
- Áp dụng Trusted Types và Content Security Policy như lớp phòng thủ bổ sung.
- Kiểm thử DOM cuối cùng, không chỉ kiểm tra chuỗi đầu vào hoặc HTML trước khi browser parse.

## 1. Source, transform và sink trong DOM

Một lỗ hổng DOM XSS thường xuất hiện khi dữ liệu không tin cậy từ một source đi qua một số bước xử lý rồi đến một sink có thể diễn giải dữ liệu thành HTML hoặc mã.

Các source phổ biến:

- URL: location.search, location.hash, pathname và query parameter.
- Dữ liệu từ API, response JSON hoặc dịch vụ bên ngoài.
- Biểu mẫu, nội dung nhập trực tiếp và dữ liệu clipboard.
- localStorage, sessionStorage và IndexedDB.
- postMessage từ cửa sổ, iframe hoặc ứng dụng nhúng.
- Nội dung từ file, import hoặc dữ liệu được lưu trong database.
- Thuộc tính DOM hoặc nội dung do script khác tạo.

Các sink cần review:

- innerHTML, outerHTML, insertAdjacentHTML và document.write.
- eval, Function constructor và timer nhận chuỗi.
- Framework API cho phép chèn HTML thô.
- Thuộc tính event handler hoặc URL được gán từ dữ liệu không tin cậy.
- API tạo script, stylesheet hoặc tải module từ nguồn không kiểm soát.

~~~mermaid
flowchart LR
    A["Source không tin cậy<br/>URL, API, storage, message"] --> B["Biến đổi / parse"]
    B --> C{"Sink cuối cùng"}
    C -->|"textContent / text node"| D["Hiển thị như dữ liệu"]
    C -->|"innerHTML / document.write"| E["HTML parser"]
    C -->|"eval / Function"| F["JavaScript engine"]
    E --> G["DOM / hành vi trình duyệt"]
    F --> H["Mã chạy trong realm hiện tại"]
~~~

Không phải mọi source đều luôn độc hại và không phải mọi sink đều luôn có thể khai thác. Rủi ro phụ thuộc vào việc ai có thể kiểm soát dữ liệu, cách sink diễn giải nó, quyền của trang và các lớp bảo vệ hiện có. Tuy nhiên, dữ liệu đến từ browser, API hoặc database vẫn cần được xem là không tin cậy cho tới khi có hợp đồng và kiểm soát phù hợp.

### 1.1 Validation không thay thế output handling

Validation xác nhận dữ liệu có đáp ứng schema và quy tắc nghiệp vụ không. Nó không tự làm chuỗi an toàn để đưa vào HTML parser hay JavaScript engine.

Ví dụ, một tên hiển thị có thể hợp lệ về độ dài và Unicode nhưng vẫn chứa ký tự dấu ngoặc nhọn hoặc dấu nháy. Điều đó không có nghĩa phải từ chối tên. Hãy giữ tên như dữ liệu và hiển thị bằng textContent hoặc template binding có auto-escaping.

Không cố loại bỏ mọi ký tự đặc biệt để biến dữ liệu thành “an toàn”. Cách đó có thể làm hỏng nội dung hợp lệ và vẫn không xử lý được mọi cú pháp của sink.

## 2. innerHTML: trình duyệt parse chuỗi thành markup

innerHTML đọc hoặc thay thế nội dung bên trong một phần tử bằng cách parse chuỗi như HTML. Nếu chuỗi chứa dữ liệu không tin cậy, dữ liệu có thể tạo ra element, attribute hoặc cấu trúc DOM ngoài ý muốn.

Ví dụ không an toàn:

~~~js
const message = getMessageFromUrl();
document.querySelector("#message").innerHTML = message;
~~~

Nếu message chứa markup hoặc thuộc tính có hành vi, browser có thể tạo DOM không mong muốn. Một số trường hợp như phần tử script được chèn qua innerHTML không thực thi script theo cách người mới thường dự đoán; điều đó không làm sink an toàn. Event handler, URL nguy hiểm, SVG hoặc các cấu trúc HTML khác vẫn có thể tạo hành vi nguy hiểm. Không dựa vào một khác biệt parser cụ thể để bảo vệ ứng dụng.

### 2.1 Thay bằng textContent

Nếu mục tiêu là hiển thị văn bản, dùng textContent:

~~~js
const message = getMessageFromUrl();
const target = document.querySelector("#message");

target.textContent = message;
~~~

textContent tạo hoặc thay nội dung text node. Browser không parse chuỗi thành HTML. Ký tự như dấu nhỏ hơn hoặc dấu nháy được hiển thị như nội dung.

Các lựa chọn phù hợp khác:

- createTextNode để tạo text node rõ ràng.
- createElement để tạo phần tử có cấu trúc.
- append hoặc appendChild để thêm node.
- Thuộc tính text của framework hoặc template binding thông thường.

Ví dụ tạo markup cố định với dữ liệu không tin cậy ở vị trí text:

~~~js
const item = document.createElement("li");
item.className = "comment";
item.textContent = userComment;

document.querySelector("#comments").append(item);
~~~

Tên phần tử và class do ứng dụng kiểm soát; userComment chỉ trở thành text.

### 2.2 Không thay innerHTML bằng setAttribute một cách máy móc

DOM API có nhiều loại thuộc tính. Gán giá trị bằng setAttribute không có nghĩa mọi thuộc tính đều an toàn.

- alt, title và aria-label thường là giá trị văn bản.
- href và src cần URL validation.
- style cần kiểm tra CSS property/value theo allowlist.
- onclick và các thuộc tính on* không được nhận chuỗi từ dữ liệu.
- tên thuộc tính phải do ứng dụng kiểm soát, không lấy tùy ý từ payload.

Ưu tiên property hoặc attribute binding có tên cố định và kiểm tra riêng ý nghĩa của thuộc tính. Không xây một helper tổng quát nhận mọi attribute name và value từ client.

### 2.3 Các sink HTML tương tự innerHTML

Khi review code, tìm cả các API có ngữ nghĩa tương tự:

| API | Tác dụng | Hướng xử lý |
|---|---|---|
| innerHTML | Parse và thay nội dung bằng HTML | Dùng textContent hoặc sanitizer |
| outerHTML | Parse chuỗi để thay phần tử hiện tại | Dùng DOM API có cấu trúc |
| insertAdjacentHTML | Parse chuỗi và chèn markup | Dùng insertAdjacentElement hoặc text node |
| document.write | Ghi chuỗi vào luồng parser tài liệu | Tránh; tạo node và append |
| Range.createContextualFragment | Parse chuỗi theo context thành fragment | Chỉ dùng với HTML đã sanitize theo đúng context |
| DOMParser.parseFromString | Parse chuỗi thành document | Parse không đồng nghĩa sanitize; kiểm soát trước khi đưa node vào document thật |

Tên API khác nhau nhưng câu hỏi review giống nhau: browser có parse chuỗi này như markup không, và ai có thể kiểm soát chuỗi?

## 3. document.write: ghi vào luồng parser của tài liệu

document.write đưa chuỗi vào luồng parser HTML của tài liệu. Khi được gọi trong lúc tài liệu đang được parse, nội dung được chèn vào vị trí parser hiện tại. Gọi sau khi tài liệu đã tải xong có thể mở lại hoặc thay thế tài liệu tùy trạng thái và browser behavior.

Ví dụ không an toàn:

~~~js
const name = new URLSearchParams(location.search).get("name") ?? "";
document.write("<p>Xin chào " + name + "</p>");
~~~

Dữ liệu từ query string được ghép vào HTML source. Parser có thể diễn giải nó thành markup, thay đổi cấu trúc trang hoặc tạo nội dung ngoài dự kiến.

### 3.1 Thay bằng thao tác DOM

Tạo node có cấu trúc và gán text:

~~~js
const name = new URLSearchParams(location.search).get("name") ?? "";

const paragraph = document.createElement("p");
paragraph.textContent = "Xin chào " + name;

document.body.append(paragraph);
~~~

Cách này giữ name ở dạng văn bản và không đưa chuỗi ghép vào HTML parser.

### 3.2 Vì sao document.write khó kiểm soát

- Hành vi phụ thuộc thời điểm gọi và trạng thái parser.
- Có thể làm mất nội dung tài liệu nếu gọi sau khi tải xong.
- Dễ trộn dữ liệu không tin cậy vào HTML source.
- Làm luồng render khó dự đoán và khó kiểm thử.
- Có thể gây ảnh hưởng hiệu năng và làm trì hoãn parsing.
- Không phù hợp với mô hình component hiện đại và server/client rendering.

Không dùng document.write để chèn nội dung động. Với ứng dụng cũ, thay từng trường hợp bằng DOM API hoặc framework component, rồi xóa dần các đường gọi còn lại.

## 4. eval: diễn giải chuỗi thành JavaScript

eval nhận chuỗi và diễn giải nó như source code JavaScript. Nếu dữ liệu từ người dùng hoặc hệ thống ngoài được đưa vào, ứng dụng có nguy cơ code injection.

Ví dụ không an toàn:

~~~js
const expression = getExpressionFromRequest();
const result = eval(expression);
~~~

Chuỗi không còn là dữ liệu. Nó được JavaScript engine phân tích và chạy trong realm hiện tại theo quy tắc scope của eval. Mã có thể sử dụng các capability mà môi trường cung cấp.

### 4.1 Không dùng eval để parse JSON

JSON là định dạng dữ liệu. Dùng JSON.parse:

~~~js
const raw = getJsonFromApi();
const parsed = JSON.parse(raw);
~~~

Sau parse vẫn cần runtime validation:

- Kiểm tra root type.
- Kiểm tra field được phép.
- Kiểm tra kiểu từng field.
- Kiểm tra miền giá trị và giới hạn kích thước.
- Ánh xạ sang DTO mới, không merge object thô vào model hoặc cấu hình.

JSON.parse không thực thi function hay biểu thức JavaScript, nhưng nó cũng không xác nhận dữ liệu phù hợp với hợp đồng nghiệp vụ.

### 4.2 Thay eval bằng allowlist handler

Nếu client gửi một action name, ánh xạ tên đã biết tới hàm cố định:

~~~js
const actions = {
  refresh: () => refreshDashboard(),
  export: () => exportReport(),
  cancel: () => cancelJob()
};

function runAction(rawAction) {
  if (
    typeof rawAction !== "string" ||
    !Object.hasOwn(actions, rawAction)
  ) {
    throw new Error("Unsupported action");
  }

  return actions[rawAction]();
}
~~~

Handler cần kiểm tra quyền và trạng thái trước side effect. Không cho client chọn tên method tùy ý trên object hoặc truy cập prototype chain.

### 4.3 Thay eval bằng parser biểu thức giới hạn

Nếu sản phẩm cần cho người dùng nhập công thức, dùng parser có grammar nhỏ và rõ. Chỉ cho phép các phép toán, biến và hàm nằm trong allowlist. Parser tạo AST; interpreter của ứng dụng đánh giá AST với giới hạn độ sâu, số node, số phép tính và thời gian.

Không dùng regex để loại từ khóa nguy hiểm rồi đưa chuỗi còn lại vào eval. JavaScript có cú pháp phức tạp; lọc một số từ khóa không tạo ra sandbox.

## 5. Các API thực thi chuỗi liên quan

Không chỉ eval mới tạo mã động. Cần rà soát:

- Function constructor và các biến thể async/generator.
- setTimeout hoặc setInterval khi đối số đầu tiên là chuỗi.
- API tạo worker hoặc script từ source không tin cậy.
- Template engine hoặc expression engine biên dịch nội dung người dùng thành mã.
- Thư viện plugin dùng dynamic code generation.
- Event handler được tạo bằng chuỗi trong markup.

Dùng callback function thay cho string-based timer:

~~~js
setTimeout(() => {
  refreshDashboard();
}, 1000);
~~~

Callback không biên dịch chuỗi thành mã. Tuy vậy, handler vẫn phải kiểm tra quyền và trạng thái hiện tại trước khi thực hiện thao tác nhạy cảm.

## 6. Framework và thư viện có thể che giấu dangerous sink

Một số framework cung cấp API tiện lợi để chèn HTML thô:

- React: dangerouslySetInnerHTML.
- Vue: v-html.
- Angular: binding innerHTML và các API bypass trust.
- Template engine server-side: raw, safe, mark_safe hoặc Html.Raw.
- jQuery: html(), append() hoặc các API nhận HTML string.

Các API này không tự động là lỗ hổng trong mọi trường hợp. Rủi ro xuất hiện khi nội dung không tin cậy được đưa vào mà không có sanitizer phù hợp hoặc khi trust được cấp quá rộng.

Quy tắc review:

- Interpolation và text binding thông thường thường là lựa chọn ưu tiên cho văn bản.
- Chỉ dùng raw HTML khi sản phẩm thật sự cần rich text.
- Xác định chính xác dữ liệu nào được đưa vào API bypass.
- Kiểm tra sanitizer, allowlist, phiên bản và cấu hình.
- Không đánh dấu dữ liệu là trusted chỉ để tắt cảnh báo hoặc tránh double-encoding.
- Không để client điều khiển cờ trusted hoặc lựa chọn sanitizer policy.

## 7. Khi nào có thể dùng HTML sanitizer

Một số sản phẩm cần cho phép rich text như đoạn văn, danh sách, liên kết hoặc định dạng chữ. Trong trường hợp đó, textContent sẽ làm mất markup có chủ đích. Giải pháp là sanitizer HTML chuyên dụng dùng allowlist.

Một sanitizer tốt cần:

- Parse HTML bằng parser hiểu cấu trúc HTML, không dùng regex.
- Chỉ cho phép thẻ cần thiết.
- Chỉ cho phép thuộc tính cần thiết trên từng thẻ.
- Loại bỏ event handler và các thuộc tính thực thi mã.
- Kiểm tra URL scheme trên href và src.
- Hạn chế hoặc loại bỏ style tùy ý.
- Loại bỏ script, object, embed và nội dung không cần thiết.
- Được cập nhật khi có bản vá bảo mật.
- Được kiểm thử với payload HTML lỗi cấu trúc và browser parsing.

Ví dụ với DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

target.innerHTML = cleanHtml;
~~~

Ví dụ này minh họa policy giới hạn. Cấu hình thực tế cần xác định URL scheme được phép, xử lý liên kết ngoài và kiểm tra phiên bản thư viện. Nếu bật Trusted Types, dùng tích hợp tương thích của sanitizer để tạo TrustedHTML; không tạo policy identity trả nguyên input.

### 7.1 Không sửa HTML sau sanitization

Sanitizer tạo kết quả an toàn theo một policy và context cụ thể. Nếu ứng dụng nối thêm chuỗi, sửa attribute hoặc chuyển kết quả sang một sink khác sau đó, bảo đảm có thể mất.

- Sanitize gần sink sử dụng.
- Không nối thêm dữ liệu không tin cậy sau sanitize.
- Không dùng sanitized HTML làm JavaScript, CSS hoặc URL.
- Khi policy thay đổi, đánh giá và sanitize lại nội dung đã lưu.
- Giữ raw content chỉ khi cần thiết và bảo vệ nó như dữ liệu không tin cậy.

Sanitization không thay thế output encoding cho văn bản thường. Nếu chỉ cần hiển thị text, textContent đơn giản và an toàn hơn.

## 8. URL và attribute trong DOM

Ngay cả khi không dùng innerHTML, việc gán URL không kiểm tra vẫn có thể tạo điều hướng hoặc tải tài nguyên không mong muốn.

Ví dụ:

~~~js
const link = document.createElement("a");
link.textContent = "Mở hồ sơ";
link.href = parseAllowedExternalUrl(rawUrl);
link.rel = "noopener noreferrer";
container.append(link);
~~~

parseAllowedExternalUrl cần parse URL và kiểm tra scheme, hostname, port và chính sách đường dẫn. Việc gán href qua DOM property không thay thế URL validation.

Với thuộc tính tải tài nguyên như src, kiểm tra nguồn theo use case. Với thuộc tính event handler, không gán chuỗi từ người dùng. Với style, chỉ cho phép property và value theo allowlist.

## 9. Trusted Types và CSP

Trusted Types có thể giúp trình duyệt giới hạn chuỗi thường đi vào một số DOM XSS sink như innerHTML. Ứng dụng định nghĩa policy để tạo TrustedHTML từ nội dung đã được sanitizer xử lý.

Một policy an toàn phải thực hiện sanitizer thật. Policy identity trả nguyên chuỗi không tin cậy dưới dạng TrustedHTML chỉ chuyển điểm bypass vào policy đó.

CSP có thể hạn chế script được phép chạy và giảm tác động của một số lỗi XSS. Nên:

- Tránh unsafe-eval nếu ứng dụng không có nhu cầu đã đánh giá.
- Hạn chế script source.
- Dùng nonce hoặc hash theo thiết kế CSP khi cần.
- Cân nhắc require-trusted-types-for 'script' trên trình duyệt hỗ trợ.
- Triển khai report-only để phát hiện vi phạm trước khi enforce.
- Theo dõi violation report và kiểm thử các luồng hợp lệ.

Trusted Types và CSP là lớp phòng thủ bổ sung. Chúng không thay thế việc bỏ dangerous sink hoặc sanitize rich text.

## 10. DOM clobbering và các rủi ro quanh sink

HTML do người dùng kiểm soát có thể tạo phần tử hoặc thuộc tính trùng tên với biến/ID mà mã ứng dụng dựa vào. Trong một số môi trường, named properties trên DOM có thể làm thay đổi cách truy cập global hoặc phần tử, gây DOM clobbering.

Để giảm rủi ro:

- Không dựa vào biến global tự sinh từ id hoặc name của phần tử.
- Dùng getElementById hoặc querySelector với selector cố định.
- Không để HTML người dùng tạo các phần tử có id/name trùng với cấu trúc nội bộ quan trọng.
- Sanitizer rich text nên giới hạn id và name nếu không cần.
- Kiểm tra object và node thực tế trước khi dùng.
- Giữ markup do người dùng tạo trong vùng component riêng và tránh dùng nó làm cấu hình.

DOM clobbering là một lý do nữa để không coi HTML đã parse là dữ liệu vô hại. Cấu trúc DOM có thể ảnh hưởng tới logic ứng dụng, không chỉ giao diện.

## 11. Quy trình review source-to-sink

Khi review một luồng dữ liệu:

1. Xác định source: URL, API, storage, form, message hay nội dung import.
2. Theo dõi mọi bước decode, parse, normalize, sanitize và chuyển đổi.
3. Xác định sink cuối cùng: text node, HTML parser, URL property, event handler hay JavaScript engine.
4. Kiểm tra context tại sink, không chỉ tên biến hoặc helper trước đó.
5. Thay sink bằng API giữ dữ liệu ở dạng dữ liệu nếu có thể.
6. Nếu cần rich HTML, kiểm tra sanitizer và policy.
7. Kiểm tra URL scheme/host khi dữ liệu đi vào href hoặc src.
8. Kiểm tra quyền và dữ liệu nhạy cảm trước khi hiển thị.
9. Kiểm tra SSR, hydration và các thao tác DOM sau render.
10. Kiểm thử DOM cuối cùng và hành vi browser.

Một chuỗi đã qua validation không mặc nhiên safe cho innerHTML. Một chuỗi đã sanitize HTML không mặc nhiên safe cho eval. Mỗi sink cần cơ chế phù hợp.

## 12. Kiểm thử dangerous sink

### 12.1 Unit test

- Dữ liệu văn bản có dấu nháy, dấu nhỏ hơn, ampersand và Unicode được hiển thị nguyên dạng qua textContent.
- URL ngoài allowlist bị từ chối.
- Action name không nằm trong allowlist bị từ chối.
- JSON sai cú pháp hoặc sai schema bị từ chối.
- Sanitizer loại bỏ thẻ, thuộc tính và URL ngoài allowlist.
- Không có hàm helper trả raw HTML cho văn bản thông thường.

### 12.2 Integration test trong browser

- Dữ liệu từ query string đi vào giao diện như text.
- Không có node hoặc event handler ngoài dự kiến được tạo.
- document.write không còn được dùng cho nội dung động.
- Không có eval, Function hoặc string-based timer trong đường xử lý dữ liệu.
- Rich text chỉ tạo những node được allowlist.
- Trusted Types enforcement chặn sink không có TrustedHTML nếu chính sách bật.
- CSP report không xuất hiện vi phạm ngoài dự kiến.
- Sau hydration, DOM vẫn tuân theo cùng chính sách.

### 12.3 Static analysis

Dùng lint rule hoặc SAST để tìm:

- innerHTML, outerHTML và insertAdjacentHTML.
- document.write và document.writeln.
- eval, Function constructor và string-based timer.
- dangerouslySetInnerHTML, v-html, bypass trust và raw template filter.
- jQuery html() hoặc API nhận HTML string.
- Gán event handler hoặc URL từ dữ liệu động.

Mỗi kết quả cần được review theo source, sink và sanitizer. Không kết luận an toàn chỉ vì tên hàm có chữ sanitize hoặc safe.

## 13. Các lỗi triển khai thường gặp

- **Dùng innerHTML để hiển thị văn bản:** browser parse dữ liệu thành markup.
- **Cho rằng script element không chạy qua innerHTML nghĩa là an toàn:** event handler và các cấu trúc khác vẫn có thể nguy hiểm.
- **Dùng document.write để ghép nội dung từ URL:** dữ liệu đi thẳng vào parser.
- **Dùng eval để parse JSON hoặc tính công thức:** biến dữ liệu thành mã thực thi.
- **Lọc một số ký tự rồi gọi eval:** regex không tạo sandbox JavaScript.
- **Dùng setAttribute cho mọi loại thuộc tính:** href, src, style và event handler có chính sách riêng.
- **Sanitize bằng regex:** không hiểu đầy đủ HTML parsing và malformed markup.
- **Sanitize xong rồi nối chuỗi:** làm mất bảo đảm của sanitizer.
- **Dùng safe/trust API trên input tùy ý:** bỏ qua cơ chế bảo vệ mặc định.
- **Tin rằng CSP thay thế sửa code:** CSP chỉ giảm một phần tác động.
- **Chỉ kiểm tra chuỗi HTML trước parse:** bỏ sót cách browser tạo DOM cuối cùng.
- **Không kiểm tra dữ liệu từ storage hoặc API:** dữ liệu lưu trữ vẫn có thể bị sửa đổi hoặc đến từ nguồn ngoài.

## 14. Checklist trước khi phát hành

- [ ] Đã lập danh sách source dữ liệu không tin cậy và dangerous sink.
- [ ] Văn bản được render bằng textContent, text node hoặc framework binding.
- [ ] Không dùng innerHTML, outerHTML hay insertAdjacentHTML cho dữ liệu thô.
- [ ] document.write/document.writeln không được dùng để chèn nội dung động.
- [ ] Không dùng eval hoặc Function để diễn giải dữ liệu.
- [ ] Timer chỉ nhận callback function, không nhận chuỗi mã.
- [ ] URL trong href/src được parse và kiểm tra scheme/host.
- [ ] Tên attribute và event handler do ứng dụng kiểm soát.
- [ ] Rich text dùng sanitizer HTML cập nhật với allowlist rõ ràng.
- [ ] Không thay đổi nội dung sau sanitizer trước khi đưa vào sink.
- [ ] Không dùng identity Trusted Types policy.
- [ ] CSP được cấu hình như lớp phòng thủ bổ sung.
- [ ] Không dựa vào DOM named properties hoặc id/name do người dùng tạo.
- [ ] API và storage data được kiểm tra ở runtime trước khi sử dụng.
- [ ] Có static analysis cho các sink nguy hiểm.
- [ ] Có browser integration test kiểm tra DOM cuối cùng và hành vi thực tế.
- [ ] Không có side effect hoặc quyền truy cập nhạy cảm được thực hiện từ dữ liệu chưa kiểm tra.

## Kết luận

innerHTML và document.write đưa chuỗi vào HTML parser; eval đưa chuỗi vào JavaScript engine. Khi dữ liệu không tin cậy đi vào các sink này, ứng dụng có thể tạo DOM ngoài ý muốn hoặc thực thi mã với quyền của trang. Hãy ưu tiên textContent, createElement, callback function, JSON.parse và allowlist handler. Chỉ dùng HTML thô khi sản phẩm cần rich text và nội dung đã qua sanitizer chuyên dụng. Kết hợp kiểm tra URL, Trusted Types, CSP, source-to-sink review và browser testing để bảo vệ đúng ranh giới. Mục tiêu là giữ dữ liệu ở dạng dữ liệu và chỉ tạo markup hoặc mã từ logic do ứng dụng kiểm soát.
