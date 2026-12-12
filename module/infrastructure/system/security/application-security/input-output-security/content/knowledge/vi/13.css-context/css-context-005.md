# Dùng lớp hoặc giá trị đã chuẩn hóa thay vì ghép CSS

## Mục tiêu

CSS là một ngôn ngữ có cú pháp. Khi ứng dụng ghép dữ liệu không tin cậy vào chuỗi CSS, selector, tên thuộc tính hoặc giá trị style, dữ liệu có thể thay đổi cấu trúc mà trình duyệt diễn giải. Hậu quả có thể gồm thay đổi giao diện, che giấu cảnh báo, giả mạo nút hoặc liên kết, tải tài nguyên ngoài và làm lộ thông tin qua các hành vi tải tài nguyên. Cách an toàn thường là chọn một lớp CSS cố định hoặc chuyển đầu vào thành một giá trị có kiểu, đã chuẩn hóa và nằm trong miền được phép.

Sau bài học này, bạn có thể:

- Nhận diện các vị trí CSS có thể trở thành output sink.
- Dùng class tĩnh và `classList` để chọn kiểu hiển thị.
- Chuyển dữ liệu đầu vào thành enum, số hoặc màu đã kiểm tra trước khi áp dụng.
- Phân biệt CSS escaping với validation và sanitization.
- Xử lý trường hợp sản phẩm thực sự cần CSS do người dùng cung cấp.
- Kiểm thử style injection và các tác động lên giao diện, tài nguyên và quyền thao tác.

## 1. CSS context và style injection

Trình duyệt phân tích CSS trong nhiều vị trí:

- Thuộc tính HTML `style`.
- Nội dung của phần tử `<style>` hoặc stylesheet bên ngoài.
- Selector, tên property và value trong một rule.
- Hàm CSS như `url()`, `image-set()` hoặc các biểu thức được hỗ trợ bởi trình duyệt.
- Custom property bắt đầu bằng `--`, sau đó có thể được dùng trong các khai báo khác qua `var()`.

Nếu dữ liệu người dùng được nối trực tiếp vào một trong các vị trí này, ký tự có ý nghĩa cú pháp như `;`, `}`, `{`, `:`, `)`, dấu nháy hoặc dấu gạch chéo có thể làm thay đổi cách parser đọc CSS. Một giá trị được dự định là màu sắc có thể kết thúc khai báo hiện tại, thêm khai báo khác hoặc đưa vào hàm tải tài nguyên.

Ví dụ không an toàn:

```javascript
const styleText = "color: " + request.color + ";";
element.setAttribute("style", styleText);
```

Ở đây `request.color` được ghép vào cú pháp CSS. Nếu dữ liệu chứa dấu phân cách hoặc nội dung CSS khác, nó có thể ảnh hưởng tới các khai báo sau đó. Việc giá trị đến từ database hoặc đã qua biểu mẫu không làm nó trở nên đáng tin cậy.

CSS injection thường tác động tới cách trình duyệt trình bày và tải tài nguyên; không nên mặc định rằng mọi CSS injection đều trực tiếp thực thi JavaScript. Tuy vậy, nó có thể làm giao diện giả mạo, che nội dung quan trọng, thay đổi đích nhìn thấy của liên kết hoặc kích hoạt request tới tài nguyên bên ngoài. Trong ứng dụng có thông tin nhạy cảm, những hành vi này có thể hỗ trợ lừa người dùng hoặc làm rò rỉ dữ liệu qua các kênh tải tài nguyên.

## 2. Ưu tiên lớp CSS cố định

Nếu người dùng chỉ chọn một trạng thái hoặc kiểu hiển thị, hãy ánh xạ lựa chọn sang class được định nghĩa sẵn trong stylesheet. Không tạo rule CSS mới bằng cách nối chuỗi từ đầu vào.

CSS cố định:

```css
.status--success {
  color: #176b35;
  background-color: #e7f5eb;
}

.status--warning {
  color: #805400;
  background-color: #fff4d6;
}

.status--error {
  color: #9b1c1c;
  background-color: #fde8e8;
}
```

Ánh xạ giá trị đầu vào:

```javascript
const statusClasses = new Map([
  ["success", "status--success"],
  ["warning", "status--warning"],
  ["error", "status--error"]
]);

const className = statusClasses.get(request.status);
if (!className) {
  throw new Error("Unsupported status");
}

element.classList.remove(
  "status--success",
  "status--warning",
  "status--error"
);
element.classList.add(className);
```

Đầu vào chỉ chọn một trong các class cố định. Nó không thể định nghĩa property, selector hoặc hàm CSS mới. Trong framework giao diện, dùng cơ chế binding class hoặc variant có allowlist tương đương.

Không đưa trực tiếp chuỗi do người dùng gửi vào `className` hoặc `classList.add()` rồi cho rằng việc dùng class đã an toàn. Tên class cần được ánh xạ qua danh sách được ứng dụng kiểm soát; nếu cho phép tên tùy ý, người dùng có thể kích hoạt các class nội bộ có tác dụng không dự kiến hoặc làm sai trạng thái giao diện.

## 3. Dùng giá trị đã chuẩn hóa cho thuộc tính style

Một số giao diện cần giá trị động như màu sắc, chiều rộng hoặc khoảng cách. Trong trường hợp này, hãy xác định kiểu dữ liệu đầu vào, parse nghiêm ngặt, kiểm tra phạm vi và tạo ra một biểu diễn chuẩn trước khi gán vào thuộc tính CSS cụ thể.

### 3.1. Giá trị enum hoặc allowlist

Với các lựa chọn hữu hạn như màu trạng thái, cỡ chữ hoặc kiểu căn lề, dùng allowlist:

```javascript
const colors = new Map([
  ["blue", "#2457a7"],
  ["green", "#176b35"],
  ["gray", "#555555"]
]);

const normalizedColor = colors.get(request.colorName);
if (!normalizedColor) {
  throw new Error("Unsupported color");
}

element.style.color = normalizedColor;
```

Ứng dụng lấy giá trị CSS từ bảng cố định. Đầu vào chỉ là khóa lựa chọn; nó không được ghi trực tiếp vào stylesheet.

### 3.2. Giá trị số và đơn vị cố định

Nếu cần điều chỉnh chiều rộng theo phần trăm, hãy parse thành số, kiểm tra miền hợp lệ rồi tự tạo chuỗi với đơn vị cố định:

```javascript
const width = request.widthPercent;
if (typeof width !== "number" || !Number.isFinite(width) || width < 0 || width > 100) {
  throw new Error("Width is outside the allowed range");
}

element.style.width = `${width}%`;
```

Không chấp nhận nguyên chuỗi như `"80%; background-image: url(...)"`. Hợp đồng đầu vào chỉ nhận một số; ứng dụng tự thêm `%` sau khi kiểm tra. Nếu API cần số nguyên, hãy dùng parser số nguyên và từ chối phần thập phân thay vì âm thầm cắt bỏ.

Với giá trị đo lường, quy định rõ đơn vị và miền giá trị. Ví dụ, `gapPx` có thể là số nguyên từ 0 đến 48; sau khi parse, ứng dụng gán `${gapPx}px`. Không cho client tự chọn tùy ý đơn vị, hàm CSS hoặc property name nếu chức năng không cần các khả năng đó.

### 3.3. Màu do người dùng chọn

Nếu sản phẩm cần hỗ trợ màu tùy chỉnh, có thể nhận một định dạng hẹp, chẳng hạn mã hex đúng 6 chữ số, rồi chuẩn hóa về chữ hoa hoặc chữ thường theo một dạng duy nhất:

```javascript
function normalizeHexColor(input) {
  if (typeof input !== "string" || !/^#[0-9a-fA-F]{6}$/.test(input)) {
    throw new Error("Invalid color");
  }
  return input.toLowerCase();
}

element.style.color = normalizeHexColor(request.color);
```

Allowlist mã màu cụ thể vẫn phù hợp hơn nếu sản phẩm chỉ cần vài lựa chọn. Nếu cho phép các định dạng rộng như `rgb()`, `hsl()`, `var()` hoặc `url()`, cần parser CSS chuyên dụng và chính sách rõ ràng về hàm, property và tài nguyên được phép. Không mở rộng grammar chỉ vì trình duyệt có thể parse một chuỗi.

## 4. Chọn đúng API DOM

Ưu tiên API DOM thao tác trên property cụ thể thay vì tạo đoạn CSS tùy ý:

```javascript
element.classList.add("card--compact");
element.style.color = normalizedColor;
element.style.width = `${validatedWidth}%`;
```

`classList` phù hợp khi lựa chọn giữa các trạng thái CSS đã định nghĩa. `element.style.color` phù hợp khi giá trị màu đã được kiểm tra. `style.setProperty()` cũng chỉ là API gán giá trị CSS; nó không tự xác thực nội dung:

```javascript
// Vẫn cần kiểm tra normalizedColor trước khi gọi
element.style.setProperty("--accent-color", normalizedColor);
```

Không xem `setProperty()` như một bộ lọc injection. Property name nên là hằng số do ứng dụng chọn; value phải được parse/allowlist theo đúng loại property. Tránh để client quyết định tên property hoặc tên custom property tùy ý.

Nếu cần chọn selector dựa trên một ID động, dùng API DOM có tham số phù hợp hoặc escape đúng thành phần identifier. `CSS.escape()` có thể giúp escape một giá trị được dùng như identifier trong selector, nhưng không phải encoder cho toàn bộ CSS và không xác thực CSS value. Ví dụ:

```javascript
const selector = `#${CSS.escape(elementId)}`;
const target = document.querySelector(selector);
```

Không dùng `CSS.escape()` để làm sạch chuỗi sẽ được đặt vào `style`, `url()`, tên property hoặc một stylesheet hoàn chỉnh.

## 5. Những vị trí cần tránh ghép CSS

| Vị trí | Cách dùng rủi ro | Cách xử lý phù hợp |
| --- | --- | --- |
| `style` attribute | Nối chuỗi từ dữ liệu vào `style="..."` | Class cố định hoặc gán property cụ thể sau validation |
| `<style>` block | Ghép dữ liệu vào nội dung stylesheet | Giữ stylesheet tĩnh; nếu cần CSS người dùng, dùng parser/sanitizer chuyên dụng |
| Selector | Ghép dữ liệu thành selector hoặc tên class | Dùng selector cố định, ánh xạ allowlist hoặc `CSS.escape()` chỉ cho identifier |
| Property name | Nhận tên property từ client rồi ghép rule | Chọn property từ enum cố định |
| CSS value | Nhận chuỗi value tùy ý | Parse theo kiểu, allowlist và miền giá trị |
| `url()` / `@import` | Đưa URL người dùng vào CSS | Tránh URL động; nếu bắt buộc, parse URL và kiểm tra scheme/host theo policy |
| Custom property | Lưu chuỗi tùy ý vào `--token` | Chỉ gán giá trị đã chuẩn hóa và kiểm soát nơi dùng `var()` |

Đặc biệt tránh đưa dữ liệu không tin cậy vào `@import`, `url()`, selector phức tạp hoặc rule có thể tải tài nguyên. Nếu người dùng có thể sửa CSS của nội dung được chia sẻ, CSS đó có thể ảnh hưởng đến người xem khác; hãy xem đây là nội dung chủ động cần được giới hạn và cách ly.

## 6. Nếu sản phẩm thực sự cần CSS do người dùng cung cấp

Một số sản phẩm có tính năng theme editor, trang tùy chỉnh hoặc nội dung xuất bản cho phép người dùng viết CSS. Trong trường hợp này, allowlist một vài giá trị đơn lẻ có thể không đáp ứng yêu cầu. Cần xây dựng một ranh giới xử lý riêng:

1. Xác định tập cú pháp cần hỗ trợ và loại bỏ các tính năng không cần thiết.
2. Parse CSS bằng parser chuyên dụng, không dùng regex để lọc cú pháp lồng nhau.
3. Áp dụng allowlist cho selector, property, value, function và URL.
4. Loại bỏ hoặc từ chối `@import`, URL ngoài chính sách, các construct không hỗ trợ và property có khả năng tạo tải tài nguyên ngoài.
5. Giới hạn kích thước stylesheet, số rule, độ sâu lồng nhau và thời gian parse.
6. Hiển thị nội dung trong vùng cách ly phù hợp, chẳng hạn origin riêng hoặc iframe sandbox với quyền tối thiểu.
7. Kiểm thử kết quả đã sanitize trong trình duyệt và rà soát khi thư viện parser cập nhật.

CSS sanitizer cần hiểu cú pháp CSS thực tế. Regex đơn giản dễ bỏ sót escape, comment, hàm, chuỗi và các cách biểu diễn tương đương. Sanitizer cũng cần được cập nhật khi tiêu chuẩn và hành vi trình duyệt thay đổi.

Ngay cả khi CSS được sanitize, không nên dùng nó trong origin chứa ứng dụng nhạy cảm nếu có thể cách ly nội dung. Cấu hình Content Security Policy và quyền tải tài nguyên có thể giảm rủi ro, nhưng không thay thế parser, policy hoặc isolation.

## 7. Phân biệt CSS escaping, validation và sanitization

Ba kỹ thuật này giải quyết các vấn đề khác nhau:

| Kỹ thuật | Mục đích | Ví dụ |
| --- | --- | --- |
| Validation | Xác nhận đầu vào thuộc miền nghiệp vụ được phép | Chỉ nhận `widthPercent` từ 0 đến 100 |
| Canonicalization | Chuẩn hóa biểu diễn trước khi so sánh hoặc kiểm tra | Parse số rồi tạo lại chuỗi phần trăm theo một định dạng |
| CSS escaping | Biểu diễn ký tự để chúng không phá cú pháp ở một vị trí CSS cụ thể | `CSS.escape()` cho identifier trong selector |
| CSS sanitization | Giới hạn CSS có cấu trúc về tập cú pháp được phép | Parse stylesheet rồi bỏ rule/property/function ngoài allowlist |

CSS escaping không chứng minh giá trị hợp lệ về nghiệp vụ, không ngăn mọi tải tài nguyên và không biến một stylesheet tùy ý thành an toàn. Tương tự, validation độ dài hoặc regex kiểm tra sơ bộ không thay parser khi chấp nhận CSS đầy đủ.

Đối với các giá trị đơn giản, cách tốt nhất thường là không cần CSS escaping: nhận một enum hoặc số, kiểm tra và tạo ra giá trị CSS chuẩn. Đối với selector identifier động, escape đúng thành phần identifier. Đối với CSS tự do, dùng parser và sanitizer chuyên dụng.

## 8. CSS injection và tác động lên giao diện

CSS injection có thể được dùng để thay đổi cách nội dung xuất hiện với người dùng:

- Che hoặc làm mờ nút cảnh báo, thông báo lỗi hay thông tin xác nhận.
- Đặt một lớp giao diện giả lên trên nút thật để người dùng bấm nhầm.
- Thay đổi vị trí, màu sắc hoặc trạng thái hiển thị khiến nội dung bị hiểu sai.
- Tải tài nguyên từ hostname ngoài qua các hàm CSS có URL.
- Dùng các selector phụ thuộc trạng thái DOM để phát sinh request có điều kiện trong một số môi trường và cấu hình.

Khả năng khai thác cụ thể phụ thuộc trình duyệt, CSP, nguồn stylesheet và cấu trúc trang. Không nên khẳng định CSS luôn có thể đọc mọi nội dung DOM hoặc trực tiếp thực thi JavaScript. Tuy nhiên, thay đổi giao diện và tải tài nguyên đã đủ tạo rủi ro phishing, lừa thao tác hoặc rò rỉ tín hiệu thông tin.

Với nội dung do người dùng kiểm soát, hãy tránh để CSS của nội dung đó áp dụng lên giao diện chrome của ứng dụng, biểu mẫu đăng nhập, thanh điều hướng hoặc các vùng hiển thị dữ liệu nhạy cảm. Dùng shadow boundary, iframe sandbox hoặc origin riêng khi phù hợp, đồng thời thiết kế CSP và quyền tài nguyên chặt chẽ.

## 9. Ví dụ luồng xử lý theme an toàn

Giả sử người dùng được chọn màu nhấn và độ rộng thẻ. API chỉ nhận hai trường có kiểu rõ ràng:

```json
{
  "accent": "blue",
  "cardWidthPercent": 80
}
```

Máy chủ hoặc client kiểm tra theo hợp đồng:

```javascript
const accentMap = new Map([
  ["blue", "#2457a7"],
  ["green", "#176b35"],
  ["gray", "#555555"]
]);

const accent = accentMap.get(theme.accent);
const width = theme.cardWidthPercent;

if (!accent) {
  throw new Error("Unsupported accent");
}
if (!Number.isInteger(width) || width < 40 || width > 100) {
  throw new Error("Invalid card width");
}

card.classList.add("user-theme-card");
card.style.setProperty("--card-accent", accent);
card.style.width = `${width}%`;
```

CSS tĩnh:

```css
.user-theme-card {
  border-color: var(--card-accent);
}
```

Người dùng chọn một khóa màu và một số phần trăm. Ứng dụng ánh xạ màu sang mã cố định, kiểm tra miền số và tự tạo đơn vị `%`. Không có trường nào nhận stylesheet, property name hoặc chuỗi CSS tùy ý. Validation phía máy chủ vẫn cần thiết vì client có thể bị sửa hoặc bỏ qua.

## 10. Kiểm thử CSS context

Kiểm thử cần xác nhận dữ liệu không thể thay đổi cấu trúc CSS hoặc vượt qua miền giá trị đã định nghĩa:

| Nhóm | Dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| Class | Giá trị enum hợp lệ và tên class tùy ý | Chỉ class trong allowlist được áp dụng |
| Number | Min, max, ngoài phạm vi, số âm, `NaN`, vô cực | Chỉ số hợp lệ trong miền được chấp nhận |
| Numeric string | Chuỗi có đơn vị, dấu phân cách hoặc phần CSS nối thêm | Parser nghiêm ngặt từ chối dữ liệu ngoài định dạng |
| Color | Mã hex hợp lệ, sai độ dài, ký tự ngoài hex, chuỗi chứa hàm CSS | Chỉ định dạng đã công bố được chấp nhận |
| Property | Tên property do client gửi | Từ chối hoặc ánh xạ qua enum property cố định |
| Selector | ID có dấu cách, dấu chấm, ngoặc hoặc ký tự đặc biệt | Dùng identifier API/escaping đúng vị trí; không ghép selector thô |
| URL function | Value chứa `url()` hoặc `@import` | Không được chấp nhận trong trường không hỗ trợ URL |
| Custom property | Giá trị có dấu phân cách hoặc cú pháp lồng | Chỉ giá trị chuẩn hóa được gán |
| CSS editor | Rule lạ, function ngoài allowlist, stylesheet quá lớn | Parser/sanitizer từ chối hoặc loại bỏ theo policy |
| UI integrity | Thử che nút, giả mạo thông báo hoặc tải tài nguyên ngoài | Nội dung người dùng không ảnh hưởng vùng giao diện được bảo vệ |

Kiểm thử trên các trình duyệt được hỗ trợ và xác nhận CSS đã áp dụng trong DOM thực tế. Kiểm tra cả server-side validation, client-side code, stylesheet được lưu và nội dung được hiển thị cho người dùng khác. Không chỉ kiểm tra chuỗi đầu vào; hãy kiểm tra hiệu ứng cuối cùng và các request tài nguyên phát sinh.

## 11. Danh sách rà soát khi triển khai

- Có vị trí nào nối dữ liệu không tin cậy vào `style`, `<style>`, selector hoặc stylesheet không?
- Có thể thay việc ghép CSS bằng class tĩnh và allowlist variant không?
- Giá trị động đã được parse thành enum, số hoặc định dạng cụ thể chưa?
- Property name và đơn vị có do ứng dụng cố định không?
- `style.setProperty()` có nhận giá trị đã kiểm tra thay vì chuỗi tùy ý không?
- `CSS.escape()` có chỉ được dùng cho identifier trong selector không?
- Có tránh `url()`, `@import` và CSS resource loading không cần thiết không?
- Nếu hỗ trợ CSS tự do, có parser/sanitizer chuyên dụng, allowlist và giới hạn tài nguyên không?
- Nội dung CSS do người dùng tạo có được cách ly khỏi vùng giao diện nhạy cảm không?
- CSP có được dùng như lớp phòng vệ bổ sung, không thay thế validation và isolation không?
- Bộ kiểm thử có xác nhận hiệu ứng giao diện và request tài nguyên cuối cùng không?

Dùng class hoặc giá trị đã chuẩn hóa thay vì ghép CSS giúp dữ liệu người dùng chỉ lựa chọn trong một tập trạng thái và giá trị mà ứng dụng đã kiểm soát. Khi cần hỗ trợ CSS tự do, parser, sanitizer, giới hạn tài nguyên và cách ly nội dung phải được thiết kế thành một ranh giới bảo mật riêng.
