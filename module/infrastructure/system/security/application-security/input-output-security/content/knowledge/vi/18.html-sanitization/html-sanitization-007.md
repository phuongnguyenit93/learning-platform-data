# Kiểm thử payload theo browser và parser thực tế

HTML sanitizer thường nhận một chuỗi không tin cậy, phân tích nó thành cấu trúc, loại bỏ phần tử hoặc thuộc tính ngoài policy rồi serialize thành HTML. Kết quả chỉ đáng tin khi cấu trúc được tạo ra sau bước parse cuối cùng vẫn đáp ứng policy. Một chuỗi nhìn có vẻ đã sạch khi kiểm tra bằng regex hoặc parser phía server vẫn có thể được browser diễn giải theo cách khác do quy tắc HTML5, context chèn, namespace, character reference hoặc quá trình sửa markup sai cấu trúc.

Vì vậy, kiểm thử sanitizer cần đi qua cả parser mà sanitizer sử dụng và HTML parser của browser mục tiêu. Cần kiểm tra DOM cuối cùng sau khi browser parse kết quả sanitizer, kiểm tra URL/attribute thực tế, và thử lại sau các thao tác serialize, chèn hoặc cập nhật DOM mà ứng dụng sẽ thực hiện. Không chỉ so sánh chuỗi output hoặc tìm một vài tag bị cấm.

Bài học này hướng dẫn xây dựng bộ payload, kiểm thử parser phía server và browser thực tế, kiểm tra context fragment, phát hiện khác biệt parser và mutation XSS, chạy cross-browser regression, đồng thời giữ môi trường test cô lập để payload không thực thi hoặc tạo kết nối ngoài ý muốn.

## 1. Mục tiêu và mô hình kiểm thử

Một phép kiểm thử đầy đủ cần trả lời các câu hỏi:

1. Sanitizer đã parse input theo đúng HTML grammar và policy chưa?
2. Sau khi sanitizer serialize output, browser tạo ra DOM nào?
3. DOM cuối cùng có chỉ chứa phần tử, thuộc tính và URL được policy cho phép không?
4. DOM có thay đổi theo cách làm xuất hiện nội dung chủ động sau khi được chèn, di chuyển hoặc serialize/reparse không?
5. Các parser và browser engine mà sản phẩm hỗ trợ có tạo ra cấu trúc tương đương về mặt bảo mật không?
6. Khi nâng phiên bản sanitizer, parser hoặc browser, bộ test có phát hiện regression không?

Luồng cần kiểm tra:

~~~text
Input không tin cậy
       |
       v
Server-side sanitizer parser
       |
       v
Áp dụng allowlist và URL policy
       |
       v
Serialize sanitized HTML
       |
       v
HTML response / API / stored representation
       |
       v
Browser HTML parser theo đúng insertion context
       |
       v
DOM cuối cùng
       |
       v
Kiểm tra node, attribute, URL và hành vi sau mutation
~~~

Cần kiểm thử ít nhất hai điểm:

- **Sanitizer output:** kết quả trực tiếp sau khi thư viện sanitizer xử lý input.
- **Browser DOM:** cấu trúc được browser tạo ra từ output đó tại đúng sink và context của ứng dụng.

Nếu ứng dụng lưu sanitized HTML rồi hiển thị ở nhiều nơi, mỗi sink cần được kiểm tra theo context thực tế. Một fragment được tạo trong phần tử div có thể được parse khác khi đặt trong table, select, template hoặc context SVG.

## 2. Parser phía server và browser parser có vai trò khác nhau

HTML không phải XML. Browser dùng HTML parsing algorithm với các trạng thái tokenizer, tree construction và cơ chế sửa markup không hợp lệ. Parser phía server của sanitizer có thể là parser HTML5, parser của framework hoặc parser có hành vi khác.

Khác biệt có thể xuất hiện ở:

- Tag lồng sai hoặc thiếu tag đóng.
- Attribute trùng tên.
- Character reference thiếu dấu chấm phẩy hoặc có cách viết khác nhau.
- Ký tự null, control character và whitespace.
- Nội dung trong table, select, textarea, title hoặc template.
- Namespace HTML, SVG và MathML.
- Comment, doctype và các phần tử đặc biệt.
- URL được chuẩn hóa hoặc giải mã ở các lớp khác nhau.

Không giả định parser phía server và browser sẽ tạo cùng một cây DOM chỉ vì cùng nhận một chuỗi. Sanitizer phải dùng parser phù hợp cho HTML, và test phải quan sát browser parser thực tế.

| Thành phần | Nhiệm vụ | Điều cần kiểm thử |
|---|---|---|
| Input parser của sanitizer | Chuyển input thành cây cấu trúc | Cách xử lý markup lỗi, entity, namespace và attribute |
| Sanitizer policy | Loại bỏ hoặc chuẩn hóa node/attribute/URL | Allowlist thực tế, không chỉ danh sách tag |
| HTML serializer | Tạo chuỗi HTML từ cây đã lọc | Output có thể parse lại mà vẫn giữ policy |
| Browser parser | Tạo DOM từ chuỗi trong một context cụ thể | Node/attribute thực tế sau parse |
| Client-side code | Chèn, di chuyển hoặc sửa DOM | Không làm mất hiệu lực của sanitization |
| Browser engine/version | Triển khai HTML parsing và DOM | Regression giữa các engine được hỗ trợ |

Parser phía server nên được kiểm thử riêng bằng unit/integration tests. Browser test là lớp kiểm chứng bổ sung cho hành vi cuối cùng mà người dùng thực sự nhận được.

## 3. Xác định policy trước khi viết payload

Không thể đánh giá sanitizer nếu không có policy rõ ràng. Hãy ghi lại những gì được phép:

- Các phần tử HTML được phép, ví dụ p, br, strong, em, ul, ol, li và a.
- Thuộc tính được phép trên từng phần tử, ví dụ href và title trên a.
- Scheme URL được phép, ví dụ https, http và mailto nếu sản phẩm cần.
- Cách xử lý URL tương đối và base URL.
- Có cho phép class, id hoặc data-* không; nếu có, giới hạn giá trị ra sao.
- Có cho phép style, SVG, MathML, iframe hoặc custom element không.
- Quy tắc cho comment, doctype, template và nội dung lồng nhau.
- Cách xử lý node hoặc attribute ngoài policy: bỏ, unwrap hay từ chối toàn bộ nội dung.

Ví dụ policy minh họa:

| Loại | Cho phép | Từ chối |
|---|---|---|
| Text formatting | p, br, strong, em | script và tag không cần thiết |
| Lists | ul, ol, li | phần tử nhúng ngoài yêu cầu |
| Links | a với href đã kiểm tra, title | URL scheme không được phép, event handler |
| Attributes | tập thuộc tính cụ thể theo tag | on*, srcdoc và attribute không được duyệt |
| CSS | không cho phép trong policy đơn giản | style attribute, style element |
| Namespace | HTML thông thường | SVG/MathML nếu sản phẩm không cần |

Policy phải cụ thể theo sản phẩm. Không dùng một danh sách cho phép rộng chỉ để giữ nguyên mọi định dạng đầu vào. Nếu thêm một tag hoặc attribute, cần có lý do, đánh giá bề mặt tấn công và test riêng.

## 4. Thiết kế bộ payload theo lớp

Một corpus tốt không chỉ chứa một vài chuỗi XSS quen thuộc. Nó cần bao phủ cách HTML parser diễn giải cấu trúc và cách sanitizer áp dụng policy.

| Nhóm payload | Ví dụ thử nghiệm vô hại | Mục tiêu |
|---|---|---|
| Tag cơ bản | <p>hello</p> | Giữ phần tử hợp lệ |
| Tag không được phép | <section data-probe="x">text</section> | Xác nhận unwrap hoặc loại bỏ theo policy |
| Tag lồng sai | <p><strong>one<p>two</strong> | Kiểm tra HTML tree repair |
| Thiếu tag đóng | <ul><li>one<li>two | Kiểm tra parser tự đóng node |
| Attribute trùng | <a href="/one" href="/two">link</a> | Xác định chính sách duplicate attribute |
| Quote và ampersand | A "quote" & B | Round-trip text và attribute |
| Entity literal | &lt;tag&gt;, &#x3C;name&#x3E; | Không decode nhầm nội dung người dùng |
| Attribute ngoài policy | <p data-probe="x">text</p> | Loại bỏ attribute không được phép |
| Event handler marker | <p onclick="probe">text</p> | Xác nhận attribute event bị loại |
| URL scheme | href với scheme không được phép | Kiểm tra URL parser và allowlist scheme |
| URL encoding | Scheme có whitespace/control hoặc character reference | Kiểm tra canonicalization và parsing |
| Comment/doctype | Comment và doctype trong fragment | Kiểm tra node không mong muốn |
| Namespace | Node SVG/MathML không được hỗ trợ | Xác nhận namespace ngoài policy bị loại |
| Context fragment | Row/cell trong table, option trong select | Kiểm tra parser theo context |
| Ký tự bất thường | Null, control, whitespace và Unicode | Kiểm tra chuẩn hóa và round-trip |

Payload trong bảng dùng marker vô hại. Đối với test event handler, không cần gắn mã thực thi; chỉ cần xác nhận thuộc tính bị loại khỏi DOM. Với URL scheme bị cấm, dùng giá trị marker không điều hướng và chặn network trong browser harness. Không cần mở liên kết hoặc kích hoạt sự kiện để chứng minh policy.

Mỗi payload nên có mã định danh ổn định, mô tả context, policy kỳ vọng và assertion cụ thể. Giữ corpus trong test fixture của dự án để có thể chạy lại sau khi nâng sanitizer hoặc parser.

## 5. Kiểm thử parser và sanitizer phía server

Trước tiên, kiểm thử trực tiếp API sanitizer với input corpus:

~~~javascript
const result = sanitizer.sanitize(input, policy);
~~~

Đối với mỗi test case, kiểm tra:

1. Hàm không ném lỗi ngoài dự kiến hoặc treo khi gặp markup bất thường.
2. Kết quả có kiểu và định dạng đúng theo API.
3. Tag ngoài allowlist bị loại hoặc unwrap đúng policy.
4. Attribute ngoài allowlist bị loại.
5. URL được parse và kiểm tra theo scheme/host policy.
6. Text được giữ nguyên theo hợp đồng, kể cả entity literal.
7. Không có node thuộc namespace ngoài policy.
8. Output có thể được serialize và parse lại mà vẫn thỏa các invariant bảo mật.

Nếu thư viện cung cấp DOM tree hoặc fragment sau sanitize, nên kiểm tra cây đó trực tiếp. Nếu chỉ trả chuỗi, parse chuỗi bằng parser HTML tương thích để kiểm tra cấu trúc. Tuy nhiên, parser thứ hai ở phía server vẫn không thay thế browser test.

Ví dụ assertion khái quát trên DOM-like API:

~~~javascript
for (const element of fragment.querySelectorAll("*")) {
  assert(allowedTags.has(element.localName));
  assert.equal(element.namespaceURI, HTML_NAMESPACE);

  for (const attribute of element.attributes) {
    assert(allowedAttributesFor(element.localName).has(attribute.name));
  }
}
~~~

Đây là pseudocode: cần điều chỉnh API theo parser và sanitizer thực tế. Một policy có thể cho phép SVG hoặc namespace khác, nhưng phải khai báo rõ và kiểm tra riêng.

### Kiểm tra URL sau khi parse

Không kiểm tra URL chỉ bằng cách so sánh prefix. Parser URL có thể chuẩn hóa scheme, host, percent-encoding và whitespace. Với mỗi href được giữ lại:

- Đọc giá trị attribute thực tế từ DOM.
- Resolve URL tương đối bằng base URL được kiểm soát.
- Parse thành URL object.
- Kiểm tra protocol theo allowlist.
- Kiểm tra host nếu policy yêu cầu chỉ liên kết nội bộ hoặc miền đã duyệt.
- Xác nhận không còn control character hoặc cách biểu diễn mơ hồ mà policy không chấp nhận.

Ví dụ:

~~~javascript
const parsedUrl = new URL(anchor.getAttribute("href"), trustedBaseUrl);

assert(allowedProtocols.has(parsedUrl.protocol));
assert(!parsedUrl.username && !parsedUrl.password);
~~~

Nếu sản phẩm cho phép URL tương đối, cần kiểm tra URL đã resolve và quy định rõ base URL. Nếu chỉ cho phép URL tuyệt đối, từ chối giá trị không parse được hoặc thiếu scheme theo policy.

## 6. Kiểm thử bằng HTML parser thực tế của browser

Browser test phải kiểm tra DOM sau khi parse output sanitizer. Đừng chỉ kiểm tra chuỗi có chứa &lt; hoặc không còn chữ script.

Có thể dùng DOMParser để parse một HTML document:

~~~javascript
const documentUnderTest = new DOMParser().parseFromString(
  sanitizedHtml,
  "text/html"
);

assert.equal(documentUnderTest.querySelector("script"), null);
assert.equal(
  documentUnderTest.querySelector("[onclick], [onerror], [onload]"),
  null
);
assertAllowedDom(documentUnderTest.body, policy);
~~~

Sau đó duyệt toàn bộ node để xác minh:

- Mỗi element có localName nằm trong allowlist.
- Namespace đúng với policy.
- Mỗi attribute được phép trên đúng loại element.
- Không có event handler hoặc attribute đặc biệt ngoài policy.
- Mỗi URL được giữ lại thỏa URL policy sau khi parse.
- Không có phần tử nhúng hoặc node chủ động ngoài yêu cầu.
- Text node giữ đúng nội dung dự kiến.

DOMParser tạo một document riêng và hữu ích cho việc kiểm tra cấu trúc. Nhưng ứng dụng có thể chèn HTML bằng innerHTML, framework directive hoặc API fragment trong một context khác. Vì vậy, phải kiểm tra thêm đúng sink và context mà sản phẩm sử dụng.

### Không chỉ tìm tag bị cấm

Một assertion như querySelector("script") === null là chưa đủ. Sanitizer có thể loại script nhưng để lại event attribute, URL scheme không an toàn, SVG node, namespace lạ hoặc markup có thể thay đổi khi browser parse lại.

Hãy viết assertion dựa trên policy tổng quát:

~~~javascript
function assertAllowedDom(root, policy) {
  for (const element of root.querySelectorAll("*")) {
    assert(policy.tags.has(element.localName));
    assert(policy.namespaces.has(element.namespaceURI));

    for (const attribute of element.attributes) {
      assert(policy.attributesFor(element.localName).has(attribute.name));
      assert(!/^on/i.test(attribute.name));
    }

    if (element.hasAttribute("href")) {
      assertAllowedUrl(element.getAttribute("href"));
    }
  }
}
~~~

Pseudocode trên cần bổ sung xử lý attribute có namespace, URL trong các attribute khác nếu policy cho phép, và node đặc biệt. Không dùng một kiểm tra prefix chung thay cho URL parser.

## 7. Parse trong đúng insertion context

HTML fragment có thể được parse khác tùy phần tử chứa. Một chuỗi fragment không thể được kiểm tra chỉ trong một div rồi mặc định an toàn khi đặt ở mọi nơi.

Các context đáng chú ý:

| Context chèn | Ví dụ nội dung hợp lệ | Điều cần xác minh |
|---|---|---|
| div/body | p, ul, a | Cấu trúc HTML thông thường |
| table | tr, td, tbody | Browser có thể tự tạo hoặc di chuyển node như tbody |
| select | option, optgroup | Parser chỉ chấp nhận cấu trúc phù hợp |
| textarea/title | Nội dung text | Quy tắc raw/RCDATA khác HTML text bình thường |
| template | Fragment bên trong template.content | Node nằm trong template fragment |
| SVG | Element thuộc SVG namespace | Quy tắc namespace và attribute khác HTML |
| MathML | Element thuộc MathML namespace | Cấu trúc và chuyển namespace |

Ví dụ kiểm thử fragment trong table:

~~~javascript
const table = document.createElement("table");
const range = document.createRange();

range.selectNodeContents(table);
const fragment = range.createContextualFragment(sanitizedTableHtml);

table.append(fragment);
assertAllowedDom(table, tablePolicy);
~~~

API và hành vi fragment phụ thuộc browser. Mục tiêu là mô phỏng context mà ứng dụng thực sự dùng. Nếu ứng dụng luôn chèn vào div, test div là bắt buộc; nếu component chèn vào table hoặc SVG, cần test thêm context đó.

Không dùng cùng một policy cho mọi context nếu browser xử lý chúng khác nhau. Nếu sản phẩm không cần chèn rich HTML vào table, select, SVG hoặc MathML, nên giới hạn sink vào một container HTML thông thường.

## 8. Kiểm tra mutation sau khi browser parse

Một số lỗi chỉ xuất hiện sau khi chuỗi đã qua nhiều bước parse, serialize và chèn DOM. Đây là lý do cần kiểm tra cấu trúc cuối cùng, không chỉ kết quả sanitizer đầu tiên.

Các giai đoạn có thể làm thay đổi cây:

1. Parser phía server sửa markup không hợp lệ.
2. Sanitizer loại bỏ node và serialize.
3. Browser parse chuỗi output.
4. Framework hydrate hoặc cập nhật component.
5. Client code di chuyển node hoặc nối thêm markup.
6. Ứng dụng đọc innerHTML rồi parse lại ở một sink khác.

Mutation XSS (mXSS) là nhóm lỗi mà quá trình browser parsing hoặc mutation làm cấu trúc DOM khác với cấu trúc mà sanitizer đã kiểm tra. Một output có thể trông vô hại như chuỗi nhưng tạo ra DOM không an toàn sau khi browser diễn giải hoặc parse lại trong context khác.

Bộ test nên kiểm tra:

- DOM ngay sau lần chèn đầu tiên.
- DOM sau khi framework hydrate hoặc render lại.
- DOM sau khi component di chuyển hoặc clone node.
- Chuỗi innerHTML được serialize lại và parse lần nữa, nếu ứng dụng thực sự thực hiện bước đó.
- DOM sau khi các helper hoặc plugin chỉnh sửa rich content.
- Không có node hoặc attribute ngoài policy ở bất kỳ giai đoạn nào.

Không cần giả định mọi lần serialize/reparse đều phải cho byte output giống hệt. Browser có thể chuẩn hóa tag case, attribute order, optional tags và entity. Hãy so sánh invariant bảo mật của DOM: tag, namespace, attribute, URL, node type và text content.

## 9. Cô lập browser test để payload không thực thi

Payload test có thể chứa markup hoặc attribute được thiết kế để phát hiện parser behavior. Browser harness phải ngăn chúng gây side effect.

Các biện pháp nên có:

- Chạy trong browser context/profile dùng riêng cho test.
- Chặn toàn bộ network request hoặc chỉ cho phép endpoint fixture cục bộ.
- Không mở URL bên ngoài và không kích hoạt link trong test sanitizer.
- Dùng marker inert thay cho mã thực thi trong event handler.
- Không bật thao tác click, submit hoặc dispatch event trừ khi test cụ thể cần và đã cô lập.
- Dùng trang test không có thông tin đăng nhập hoặc session production.
- Không nạp script bên thứ ba.
- Thu thập console, page error và request log để phát hiện side effect bất ngờ.
- Hủy context sau mỗi nhóm test và không tái sử dụng profile có dữ liệu nhạy cảm.

DOMParser và một số cơ chế parse tạo document inert, nhưng không nên dựa vào giả định rằng mọi node hoặc API trong mọi browser đều không thể tạo side effect. Chặn network và dùng môi trường cô lập là biện pháp an toàn bổ sung.

Nếu dùng Playwright hoặc công cụ browser automation khác, cấu hình route handler để abort request không nằm trong allowlist fixture. Chạy các bài test với dữ liệu thử vô hại, không dùng tài khoản production và không gửi payload đến website bên ngoài.

## 10. Kiểm thử cross-browser và khác biệt engine

Nếu sản phẩm hỗ trợ nhiều browser engine, chạy corpus trên các engine được hỗ trợ. Ví dụ có thể dùng Chromium, Firefox và WebKit trong CI. Ghi lại phiên bản browser, hệ điều hành, phiên bản sanitizer và parser phía server để kết quả có thể tái lập.

So sánh những thuộc tính quan trọng:

- Số lượng và thứ tự node theo cấu trúc mong đợi.
- localName và namespace của element.
- Attribute tồn tại và giá trị sau parse.
- URL property sau khi resolve.
- Text content và character reference.
- Cấu trúc fragment trong context chèn thực tế.
- Kết quả sau serialize/reparse hoặc hydration.

Không yêu cầu source HTML byte-for-byte giống nhau giữa các browser. Browser có thể chuẩn hóa markup khác nhau nhưng tạo DOM tương đương về mặt bảo mật. So sánh canonical DOM representation hoặc tập invariant đã định nghĩa.

Khi có khác biệt:

1. Lưu input, sanitizer output, browser version và DOM snapshot đã loại dữ liệu nhạy cảm.
2. Xác định khác biệt xuất hiện ở parser phía server, serializer hay browser.
3. Kiểm tra xem khác biệt có làm vượt policy hay chỉ là chuẩn hóa hợp lệ.
4. Nếu một browser tạo node hoặc attribute ngoài policy, coi đó là lỗi cần xử lý.
5. Tạo regression fixture tái hiện lỗi trước khi nâng dependency hoặc thay policy.

## 11. Differential và property-based testing

Ngoài corpus cố định, có thể tạo biến thể input có kiểm soát để tìm trường hợp parser khác nhau:

- Thay đổi chữ hoa/chữ thường của tên tag và attribute.
- Thay đổi thứ tự attribute hoặc thêm attribute trùng.
- Thêm khoảng trắng ở vị trí cú pháp cho phép.
- Dùng named và numeric character references.
- Biến đổi dạng tag đóng, tag lồng và tag thiếu.
- Trộn HTML với namespace được hỗ trợ hoặc bị cấm.
- Tạo chuỗi URL với percent-encoding và Unicode.
- Kết hợp các đoạn text/markup hợp lệ và không hợp lệ.

Property-based test nên xác minh invariant thay vì chỉ mong đợi một output string cụ thể. Ví dụ:

- Sau sanitize và browser parse, không có element ngoài allowlist.
- Không có attribute event handler.
- Mọi URL giữ lại đều thỏa scheme/host policy.
- Không có namespace ngoài policy.
- Nội dung text được giữ theo hợp đồng.
- Chạy sanitizer lại hoặc parse output không làm xuất hiện node/attribute bị cấm.
- Kết quả luôn hoàn tất trong giới hạn thời gian và bộ nhớ test.

Fuzzing cần có timeout, giới hạn kích thước và giới hạn số vòng lặp. Khi phát hiện crash hoặc treo, lưu seed và input tối thiểu để tạo regression test. Không đưa fuzz corpus không giới hạn vào pipeline chạy mỗi commit nếu thời gian và tài nguyên không phù hợp; có thể tách smoke tests và nightly tests.

## 12. Ví dụ bộ kiểm thử browser bằng Playwright

Pseudocode dưới đây mô tả cách lấy output sanitizer, parse trong browser và kiểm tra DOM. Các helper allowlist cần được triển khai theo policy thực tế:

~~~javascript
test("sanitized fragment respects browser DOM policy", async ({ page }) => {
  await page.route("**/*", route => route.abort());

  const sanitizedHtml = sanitizeOnServer(testPayload);

  await page.setContent(
    '<main id="fixture"></main>',
    { waitUntil: "domcontentloaded" }
  );

  const result = await page.evaluate((html) => {
    const host = document.querySelector("#fixture");
    host.innerHTML = html;

    return {
      html: host.innerHTML,
      elements: Array.from(host.querySelectorAll("*")).map(element => ({
        tag: element.localName,
        namespace: element.namespaceURI,
        attributes: Array.from(element.attributes).map(attribute => ({
          name: attribute.name,
          value: attribute.value
        }))
      })),
      text: host.textContent
    };
  }, sanitizedHtml);

  assertBrowserDomPolicy(result);
});
~~~

Ví dụ này là khung minh họa. Trong môi trường bật Trusted Types enforcement, cách gán innerHTML phải dùng policy được ứng dụng cấu hình; không tắt enforcement chỉ để test chạy qua. Có thể kiểm tra thêm DOMParser và fragment API để mô phỏng context cụ thể.

Nên bổ sung test cho:

- Server sanitizer output và browser DOM.
- Context div và các context đặc biệt mà ứng dụng hỗ trợ.
- Client hydration hoặc component update.
- URL được giữ lại và URL bị loại.
- Console error, page error và network request.
- Chromium, Firefox và WebKit theo ma trận browser của sản phẩm.

## 13. Đọc kết quả và phân loại lỗi

Khi test thất bại, phân loại để xác định đúng lớp cần sửa:

| Kết quả | Khả năng nguyên nhân | Hướng điều tra |
|---|---|---|
| Sanitizer output còn tag ngoài allowlist | Policy hoặc parser sanitizer sai | Kiểm tra cấu hình và cây sau sanitize |
| Server DOM đạt nhưng browser DOM vi phạm | Parser divergence hoặc context chèn khác | Kiểm tra browser engine và insertion context |
| DOM ban đầu đạt nhưng sau hydration vi phạm | Client code tạo lại sink không an toàn | Trace component, directive và DOM mutation |
| URL string có vẻ hợp lệ nhưng URL property sai | URL normalization/decoding không được kiểm tra | Parse URL sau khi browser xử lý attribute |
| Một browser engine khác kết quả | Khác biệt parser hoặc phiên bản | Tái hiện trên phiên bản cố định, thêm regression |
| Test chỉ sai source snapshot | Chuẩn hóa HTML hợp lệ khác nhau | So sánh DOM invariant thay vì byte string |
| Sanitizer treo hoặc dùng nhiều tài nguyên | Parser/fuzzer gặp input pathological | Giới hạn size/time, cập nhật thư viện và lưu seed |

Không bỏ qua test thất bại chỉ vì không thấy script chạy. Một DOM có thể vi phạm policy mà không thực thi mã trong test. Hãy xem việc xuất hiện element, attribute, namespace hoặc URL ngoài allowlist là vấn đề cần xử lý theo mức độ rủi ro.

## 14. Regression khi nâng sanitizer hoặc parser

Mỗi lần thay đổi phiên bản sanitizer, parser, framework template hoặc browser engine cần chạy lại corpus đã lưu. Một bản nâng cấp có thể sửa bypass cũ nhưng cũng thay đổi cách chuẩn hóa markup hợp lệ.

Quy trình regression:

1. Ghi phiên bản thư viện, cấu hình policy và browser engine.
2. Chạy unit tests của sanitizer với toàn bộ corpus.
3. Chạy browser tests với output thực tế từ sanitizer.
4. So sánh DOM invariant và URL policy.
5. Kiểm tra các case malformed HTML, entity, namespace và insertion context.
6. Đánh giá thay đổi nội dung hợp lệ bị unwrap hoặc loại bỏ.
7. Lưu input mới phát hiện lỗi thành fixture có mã test.
8. Chỉ cập nhật baseline sau khi reviewer hiểu rõ thay đổi và xác nhận policy vẫn đạt.

Không tự động chấp nhận snapshot mới khi hàng loạt test thay đổi. Snapshot có thể che giấu việc một element hoặc attribute nguy hiểm vừa xuất hiện. Mỗi thay đổi liên quan security invariant cần được review.

## 15. Checklist triển khai

- [ ] Policy liệt kê tag, attribute, namespace, URL scheme và CSS được phép.
- [ ] Sanitizer dùng parser HTML phù hợp, được duy trì và cấu hình rõ.
- [ ] Corpus có malformed nesting, duplicate attributes, entity, quote, URL và namespace.
- [ ] Payload dùng marker inert; không cần thực thi mã để xác nhận lỗi.
- [ ] Test trực tiếp sanitizer output và cây sau parse phía server.
- [ ] Browser test parse output bằng engine thực tế được hỗ trợ.
- [ ] Kiểm tra đúng insertion context của ứng dụng, không chỉ parse trong div.
- [ ] DOM assertions duyệt toàn bộ element, attribute, namespace và URL.
- [ ] Kiểm tra DOM sau hydration, mutation và serialize/reparse nếu luồng ứng dụng có các bước đó.
- [ ] Browser test chạy trong context cô lập, network bị chặn và không dùng session production.
- [ ] Cross-browser tests ghi nhận engine/version và so sánh invariant bảo mật.
- [ ] Differential/property tests có giới hạn thời gian, bộ nhớ và kích thước.
- [ ] Mỗi lỗi mới được lưu thành regression fixture.
- [ ] Nâng sanitizer/parser phải chạy lại corpus và review thay đổi DOM.
- [ ] Không dùng source snapshot hoặc việc không thấy alert làm bằng chứng duy nhất.

Kiểm thử payload theo browser và parser thực tế phải xác nhận cấu trúc DOM cuối cùng tuân thủ policy sau tất cả bước parse và mutation mà ứng dụng thực hiện. Hãy kiểm thử cả sanitizer phía server lẫn browser HTML parser, dùng context chèn đúng với sản phẩm, xác minh node/attribute/namespace/URL bằng assertion và chạy trong môi trường cô lập. Corpus cố định, cross-browser regression và property-based tests giúp phát hiện khác biệt parser và lỗi mutation trước khi chúng đi vào production.
