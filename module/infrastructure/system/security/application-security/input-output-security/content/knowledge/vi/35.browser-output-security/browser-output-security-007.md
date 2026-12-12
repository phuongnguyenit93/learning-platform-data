# Kiểm tra browser parser thay vì chỉ unit test server

Kiểm soát output chỉ thực sự có hiệu lực khi trình duyệt diễn giải dữ liệu theo đúng cách ứng dụng dự định. Unit test phía server có thể xác nhận hàm encode đã trả về một chuỗi mong đợi, nhưng không chứng minh rằng HTML parser, DOM API, URL parser hoặc JavaScript engine sẽ xử lý chuỗi đó an toàn trong trang thật. Trình duyệt có thể giải mã entity, chuẩn hóa URL, tự sửa HTML sai cấu trúc và tạo DOM khác với cách người viết tưởng tượng.

Vì vậy, kiểm thử bảo mật output cần có cả kiểm thử đơn vị phía server và kiểm thử trong browser thật. Kiểm thử server giúp xác nhận validation, canonicalization, sanitization và serialization. Kiểm thử browser xác nhận kết quả cuối cùng: nội dung không tin cậy xuất hiện ở đúng vị trí, không tạo phần tử hoặc thuộc tính ngoài dự kiến, không kích hoạt hành vi script và không điều hướng tới đích nguy hiểm.

## 1. Server trả về chuỗi; browser tạo ra cấu trúc và hành vi

Một response HTML không được hiển thị nguyên trạng như một đoạn văn bản. Browser thực hiện nhiều bước: giải mã byte theo charset, phân tích cú pháp HTML, tạo cây DOM, xử lý URL trong các thuộc tính, áp dụng CSS và có thể thực thi JavaScript. Các API phía client như `innerHTML`, `insertAdjacentHTML`, `document.write` hoặc thao tác tạo URL tiếp tục đưa dữ liệu vào những bộ phân tích khác.

Do đó, hai chuỗi nhìn gần giống nhau có thể tạo ra DOM khác nhau. Browser cũng có quy tắc phục hồi khi HTML sai cấu trúc: nó có thể tự đóng phần tử, di chuyển node hoặc diễn giải nội dung theo ngữ cảnh hiện tại. Kiểm tra chuỗi response bằng regex hoặc snapshot văn bản không thể thay thế việc quan sát DOM đã được browser tạo.

Một số khác biệt cần kiểm tra trực tiếp:

- **Giải mã entity:** chuỗi như `&lt;` có thể trở thành ký tự `<` trong DOM text. Nếu giá trị sau đó được đưa qua một API HTML khác, nó có thể được phân tích lại thành markup.
- **Ngữ cảnh HTML:** nội dung trong text node, quoted attribute, `textarea`, `title`, `script`, `style`, SVG và MathML chịu các quy tắc phân tích khác nhau. Một cách encode dùng cho text node không mặc nhiên an toàn trong mọi ngữ cảnh.
- **Sửa cấu trúc HTML:** markup lồng sai hoặc thẻ chưa đóng có thể được browser tự sửa. DOM kết quả có thể khác chuỗi template hoặc chuỗi đã sanitize.
- **Thuộc tính URL:** browser phân tích và chuẩn hóa URL; ký tự khoảng trắng, cách viết hoa, encoding và URL tương đối có thể ảnh hưởng tới đích cuối cùng.
- **DOM mutation:** dữ liệu ban đầu có thể được đưa vào DOM an toàn, sau đó một script khác đọc lại và gắn vào `innerHTML` hoặc thuộc tính nhạy cảm, tạo ra lỗ hổng ở bước sau.
- **Khác biệt engine:** Chromium, Firefox và WebKit có thể khác nhau ở một số API, timing, hành vi tích hợp hoặc lỗi tương thích. Một lần chạy trên một engine không đại diện cho mọi browser được hỗ trợ.

## 2. Kiểm tra kết quả theo đúng ngữ cảnh đầu ra

Trước khi viết test, xác định dữ liệu không tin cậy được đưa vào đâu và browser phải nhìn thấy kết quả gì. Mỗi ngữ cảnh cần assertion riêng.

| Ngữ cảnh | Điều cần xác nhận trong browser | Lỗi thường bị bỏ sót nếu chỉ kiểm tra chuỗi |
|---|---|---|
| HTML text node | Nội dung hiển thị như văn bản; các ký tự markup không tạo node mới. | Entity được giải mã rồi bị parse lại qua DOM API khác. |
| HTML attribute | Giá trị nằm trong đúng attribute, không tạo attribute mới hoặc thoát khỏi dấu nháy. | Dấu nháy, khoảng trắng hoặc markup làm thay đổi cấu trúc node. |
| Rich HTML đã sanitize | Chỉ tag, attribute và protocol trong allowlist còn tồn tại trong DOM. | Browser sửa markup hoặc tạo thuộc tính nguy hiểm sau khi parse. |
| URL trong `href`, `src`, `action` | URL cuối cùng có scheme và origin được phép; không chứa credential ngoài dự kiến. | URL tương đối, scheme viết hoa, ký tự được chuẩn hóa hoặc base URL làm thay đổi đích. |
| JavaScript và JSON | Dữ liệu được truyền như dữ liệu; không thể kết thúc phần tử script hay biến thành mã chạy. | Serializer tạo JSON hợp lệ nhưng chuỗi vẫn có thể kết thúc thẻ `script` trong HTML. |
| DOM được cập nhật sau tải trang | Mọi đường cập nhật vẫn dùng API an toàn và giữ invariant của DOM. | Client-side code đưa dữ liệu đã decode vào sink nguy hiểm. |

Đừng chỉ assert rằng response không chứa một chuỗi cụ thể. Một chuỗi có thể được encode hợp lệ nhưng sau khi browser parse vẫn tạo ra phần tử hoặc URL không mong muốn. Hãy kiểm tra cả nội dung text, node, attribute, property URL và hành vi quan sát được.

## 3. Dùng API DOM an toàn và kiểm tra invariant

Với nội dung văn bản thông thường, ưu tiên API đặt text như `textContent` hoặc các template framework tự escape. Tránh gán dữ liệu không tin cậy vào `innerHTML`, `outerHTML`, `insertAdjacentHTML` hay `document.write`. Nếu sản phẩm cần hiển thị rich text, phải dùng sanitizer được cấu hình theo allowlist, sau đó kiểm tra kết quả trong browser.

Ví dụ một hàm hiển thị văn bản:

```javascript
function showComment(container, untrustedComment) {
  container.textContent = untrustedComment;
}
```

Kiểm thử cần xác nhận dữ liệu là text node:

```javascript
const comment = '<b>hello</b>';
showComment(container, comment);

console.assert(container.textContent === comment);
console.assert(container.querySelector('b') === null);
```

Nếu yêu cầu nghiệp vụ cho phép một tập HTML giới hạn, kiểm tra DOM sau sanitization thay vì chỉ so sánh chuỗi output. Ví dụ, nếu allowlist cho phép `p`, `strong` và `a`, test cần xác nhận các node này vẫn hoạt động đúng, đồng thời không còn `script`, event handler như `onerror`, hoặc URL scheme không được cho phép. Không mặc định rằng mọi sanitizer đều có cùng cấu hình hoặc hỗ trợ mọi ngữ cảnh; cấu hình phải phù hợp với loại nội dung và cách browser sẽ parse nó.

## 4. Kiểm thử bằng browser thật

Các công cụ mô phỏng DOM có ích cho test logic nhỏ, nhưng chúng không thay thế browser engine khi kiểm tra HTML parsing, navigation, event, CSP hoặc hành vi tích hợp. Dùng công cụ tự động hóa như Playwright hoặc WebDriver để mở trang ứng dụng thật, nhập dữ liệu kiểm thử và quan sát DOM sau khi ứng dụng xử lý.

Một test Playwright có thể xác nhận nội dung người dùng được hiển thị dưới dạng text, không tạo ảnh và không kích hoạt event handler:

```javascript
import { test, expect } from '@playwright/test';

test('comment is rendered as text, not active markup', async ({ page }) => {
  const input = '<img src="/missing-image" onerror="window.__xssCanary = true">';

  await page.goto('/comments/new');
  await page.getByLabel('Comment').fill(input);
  await page.getByRole('button', { name: 'Preview' }).click();

  const preview = page.getByTestId('comment-preview');
  await expect(preview).toHaveText(input);
  await expect(preview.locator('img')).toHaveCount(0);
  await expect(preview.locator('[onerror]')).toHaveCount(0);

  const canary = await page.evaluate(() => window.__xssCanary ?? false);
  expect(canary).toBe(false);
});
```

Đường dẫn, label và test ID ở ví dụ là placeholder cần thay bằng giao diện thực tế. Test này kiểm tra cả kết quả hiển thị lẫn cấu trúc DOM. Canary là một dấu hiệu kiểm thử trong trang, không phải cơ chế bảo vệ; điều kiện chính vẫn là dữ liệu không tạo node hoặc handler ngoài dự kiến.

Với rich text, viết test theo chính sách allowlist của sản phẩm:

```javascript
test('rich text keeps only approved markup', async ({ page }) => {
  await page.goto('/messages/preview-fixture');

  const content = page.getByTestId('rich-text-content');
  await expect(content.locator('script')).toHaveCount(0);
  await expect(content.locator('[onload], [onerror], [onclick]')).toHaveCount(0);

  const links = content.locator('a');
  for (const link of await links.all()) {
    const resolvedHref = await link.evaluate(anchor => anchor.href);
    if (resolvedHref) {
      const parsed = new URL(resolvedHref);
      expect(parsed.protocol).toBe('https:');
      expect(parsed.origin).toBe('https://docs.example.test');
      expect(parsed.username).toBe('');
      expect(parsed.password).toBe('');
    }
  }
});
```

Test thực tế nên bổ sung các tag và attribute bị cấm theo allowlist cụ thể, cũng như các URL scheme hợp lệ của sản phẩm. Nếu sanitizer loại bỏ cả node nguy hiểm, hãy assert node đó không tồn tại; nếu sanitizer giữ node nhưng xóa attribute nguy hiểm, hãy assert attribute không còn. Không viết assertion quá rộng khiến test vẫn xanh khi cấu hình sanitizer vô tình thay đổi.

## 5. Kiểm tra URL sau khi browser phân tích

Kiểm tra URL chỉ bằng prefix của chuỗi đầu vào là không đủ. Browser có thể chuẩn hóa URL tương đối dựa trên `document.baseURI`, giải mã hoặc chuẩn hóa một số thành phần và diễn giải scheme theo quy tắc của URL parser. Chính sách nên xác định rõ scheme và destination được phép, sau đó kiểm tra URL đã parse.

Trong ứng dụng, có thể dùng `URL` để phân tích và so sánh scheme, origin:

```javascript
function isAllowedLink(rawValue, baseUrl) {
  try {
    const parsed = new URL(rawValue, baseUrl);
    return parsed.protocol === 'https:' &&
      parsed.origin === 'https://docs.example.test' &&
      parsed.username === '' &&
      parsed.password === '';
  } catch {
    return false;
  }
}
```

Đây là ví dụ allowlist hẹp cho một đích cố định. Sản phẩm có thể cần danh sách origin hoặc scheme khác, nhưng phải định nghĩa rõ ràng. Không tự động cho phép `javascript:`, `data:` hoặc protocol bất kỳ chỉ vì chuỗi URL parse thành công. Nếu cho phép liên kết nội bộ tương đối, hãy xác định base URL tin cậy và kiểm tra origin cuối cùng.

Browser test nên đọc property URL đã được phân tích và thử các trường hợp:

- URL HTTPS thuộc origin được phép và URL HTTPS thuộc origin ngoài danh sách.
- URL tương đối, protocol-relative và URL có username/password.
- Scheme viết hoa/thường khác nhau, khoảng trắng ở đầu/cuối và ký tự đã percent-encode.
- URL có redirect hoặc đích điều hướng thay đổi sau khi ứng dụng áp dụng base URL.
- Giá trị rỗng, URL sai cú pháp và URL chứa fragment hoặc query không mong đợi.

Đối với link, có thể assert `new URL(anchor.href).origin` và `.protocol` thay vì chỉ kiểm tra attribute `href` dạng chuỗi. Với form action hoặc resource URL, kiểm tra property tương ứng và quan sát request thực tế trong test nếu việc tải tài nguyên là một phần của yêu cầu.

## 6. Kiểm tra JavaScript và JSON trong trang

Không nối dữ liệu không tin cậy trực tiếp vào source JavaScript. Cách an toàn hơn là truyền dữ liệu qua JSON endpoint hoặc cơ chế dữ liệu của framework, rồi đưa giá trị vào DOM bằng API phù hợp. JSON serialization bảo vệ cú pháp JSON, nhưng nếu JSON được nhúng trong một phần tử `script` của HTML thì HTML parser vẫn có quy tắc riêng. Ví dụ, chuỗi chứa `</script>` có thể kết thúc phần tử script trong quá trình parse HTML, dù chuỗi đó nằm trong dấu nháy của JSON.

Ưu tiên tải JSON qua endpoint có content type phù hợp và parse bằng `response.json()`. Nếu kiến trúc bắt buộc nhúng JSON vào HTML, dùng cơ chế serialize dành riêng cho HTML script context, bảo đảm các ký tự có thể mở đầu markup được encode phù hợp, và kiểm thử trong browser với dữ liệu chứa `</script>`, dấu nháy, backslash, ký tự xuống dòng và Unicode. Không tự tạo JSON bằng nối chuỗi.

Ví dụ kiểm thử dữ liệu lấy từ JSON endpoint:

```javascript
test('JSON data remains data when rendered', async ({ page }) => {
  await page.route('**/api/profile', async route => {
    await route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({ displayName: '</script><b>sample</b>' }),
    });
  });

  await page.goto('/profile');

  const name = page.getByTestId('display-name');
  await expect(name).toHaveText('</script><b>sample</b>');
  await expect(name.locator('b')).toHaveCount(0);
});
```

Test này xác nhận chuỗi JSON cuối cùng được hiển thị như text. Nếu ứng dụng chủ ý cho phép rich text, dùng test allowlist riêng thay vì kỳ vọng mọi markup đều bị hiển thị nguyên dạng.

## 7. Kiểm tra luồng DOM sau khi trang tải

Nhiều lỗi chỉ xuất hiện sau hydration, khi người dùng nhập dữ liệu, khi component render lại hoặc khi một tác vụ bất đồng bộ hoàn tất. Một trang có thể render SSR an toàn nhưng client script lại đọc giá trị từ thuộc tính hoặc API rồi gắn vào sink nguy hiểm.

Hãy kiểm tra các điểm thay đổi DOM quan trọng:

- Nội dung được tải sau khi mở trang hoặc sau khi gọi API.
- Preview, tìm kiếm, thông báo lỗi, tooltip, tên tệp và nội dung rich text.
- Component render lại sau thao tác người dùng hoặc sau khi đổi route.
- Nội dung được đưa qua clipboard, import, drag-and-drop hoặc dữ liệu từ URL query string.
- Thông báo lỗi từ server và dữ liệu trong trạng thái khôi phục phiên làm việc.

Trong test, chờ giao diện đạt trạng thái cuối theo điều kiện rõ ràng, rồi kiểm tra DOM. Tránh chỉ dùng thời gian chờ cố định vì có thể tạo test chập chờn hoặc bỏ sót event xảy ra muộn. Có thể quan sát request, navigation, dialog và console error để phát hiện hành vi ngoài dự kiến, nhưng không coi việc không có console error là bằng chứng duy nhất của an toàn.

## 8. Chạy trên các browser engine được hỗ trợ

Nếu sản phẩm hỗ trợ Chromium, Firefox và WebKit, cấu hình CI chạy các test bảo mật quan trọng trên cả ba engine. Bắt đầu với luồng có rủi ro cao như rich text, preview, URL, nội dung SSR/hydration và các component có cập nhật DOM. Khi một engine có khác biệt, xác định đó là khác biệt chuẩn, khác biệt triển khai hay lỗi ứng dụng; không nới lỏng assertion bảo mật chỉ để làm test xanh.

Không dựa vào jsdom hoặc DOM giả lập để kết luận về parser, CSP, navigation hay thực thi script. Các môi trường giả lập vẫn hữu ích cho kiểm thử logic thuần, nhưng browser engine mới xác nhận được kết quả trong môi trường mà người dùng thực sự chạy ứng dụng.

## 9. Kết hợp browser test với kiểm thử server

Mỗi lớp test trả lời một câu hỏi khác nhau:

| Lớp kiểm thử | Câu hỏi chính | Ví dụ |
|---|---|---|
| Unit test server | Hàm validation, canonicalization, sanitizer và serializer có tuân thủ hợp đồng không? | Scheme ngoài allowlist bị từ chối; trường không hợp lệ không được lưu. |
| Integration test | Dữ liệu đi qua API, template và middleware có giữ đúng chính sách không? | Response có content type, charset và header bảo mật như dự kiến. |
| Browser test | Browser tạo DOM, URL và hành vi nào từ response và thao tác client? | Nội dung hiển thị là text; không có node/handler lạ; URL cuối cùng thuộc allowlist. |
| Cross-browser test | Hành vi có ổn định trên các engine được hỗ trợ không? | Cùng assertion chạy trên Chromium, Firefox và WebKit. |

Giữ lại unit test vì chúng nhanh, dễ cô lập và giúp tìm lỗi ở tầng xử lý dữ liệu. Browser test bổ sung bằng chứng về kết quả cuối cùng. Khi một browser test thất bại, kiểm tra response, DOM sau parse, thuộc tính và property đã chuẩn hóa, cùng các thay đổi DOM sau hydration để xác định tầng gây lỗi.

## 10. Checklist cho bộ kiểm thử browser output

- [ ] Đã liệt kê mọi vị trí dữ liệu không tin cậy được đưa vào HTML, attribute, URL, JavaScript, JSON hoặc DOM API.
- [ ] Có test xác nhận nội dung văn bản tạo text node, không tạo markup ngoài dự kiến.
- [ ] Rich text được kiểm tra theo allowlist tag, attribute và URL scheme sau khi browser parse.
- [ ] URL được kiểm tra theo protocol và origin cuối cùng sau canonicalization và phân tích của browser.
- [ ] JSON hoặc dữ liệu JavaScript không thể kết thúc phần tử script hay biến thành mã thực thi.
- [ ] Có test cho dữ liệu được thêm sau tải trang, hydration, API response và thao tác người dùng.
- [ ] Assertion kiểm tra DOM, attribute, property và hành vi; không chỉ tìm chuỗi trong response.
- [ ] Các luồng rủi ro cao chạy trên browser engine mà sản phẩm hỗ trợ.
- [ ] Unit test server và integration test vẫn xác nhận validation, canonicalization, sanitization và serialization ở các tầng tương ứng.
- [ ] Test thất bại có đủ thông tin để xem response, DOM và request liên quan mà không ghi dữ liệu nhạy cảm vào log CI.

Browser parser là nơi output trở thành cấu trúc và hành vi mà người dùng tương tác. Kiểm thử server xác nhận dữ liệu được xử lý đúng ở phía ứng dụng; kiểm thử trên browser thật xác nhận kết quả đó vẫn an toàn sau khi HTML, URL và JavaScript được diễn giải. Hai lớp bằng chứng này cần đi cùng nhau trong quy trình bảo vệ output.
