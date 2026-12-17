# Vai trò của cookie, thuộc tính bảo vệ và giới hạn document.cookie

> **Trọng tâm bài học:** Hiểu cookie như một phần của cơ chế HTTP, không như một object JavaScript có thể đọc đủ thuộc tính. **Nguyên tắc cốt lõi:** Chỉ xử lý dữ liệu giao diện không nhạy cảm, phân biệt quan sát với bảo đảm, và để chính sách trình duyệt cũng như lựa chọn người dùng có quyền từ chối.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn cookie khi dữ liệu nhỏ thực sự cần đi cùng tương tác HTTP, thay vì dùng cookie cho mọi trạng thái giao diện.
2. Tách vai trò của `Secure`, `HttpOnly`, `SameSite`, host, path và thời hạn mà không gán cho chúng bảo đảm sai.
3. Giải thích vì sao getter `document.cookie` không phải danh sách toàn bộ cookie cùng metadata, còn setter không thay cả kho.
4. Đọc đúng một tên thuộc quyền quản lý, nhận diện thiếu, trùng tên, lỗi mã hóa và giá trị ngoài hợp đồng.
5. Thiết kế luồng chọn giá trị, xem trước, xác nhận và đọc lại với thông báo trung thực khi ghi bị bỏ qua hoặc ném lỗi.
6. Kiểm thử logic bằng cổng RAM nhỏ, đồng thời chỉ rõ những hành vi native chưa được kiểm chứng.

## 1. Cookie giải quyết việc gì, và bài này không giải quyết việc gì?

Giả sử một trang bài học có hai mật độ hiển thị: `comfortable` và `compact`. Trong thiết kế A, lựa chọn chỉ ảnh hưởng DOM hiện tại. Một biến trong bộ nhớ đã đủ. Trong thiết kế B, lựa chọn cần nhớ khi mở lại trang nhưng phía máy chủ không dùng nó. Một cơ chế lưu phía trình duyệt có thể phù hợp hơn. Trong thiết kế C, máy chủ cần lựa chọn đó để dựng lần phản hồi tiếp theo. Khi ấy cookie mới có lý do để được cân nhắc.

Sự khác nhau nằm ở bên nào cần dữ liệu, không nằm ở việc API nào ngắn nhất. Cookie có thể được trình duyệt kèm vào những yêu cầu phù hợp với chính sách của nó. Dữ liệu lưu bằng Web Storage không tự trở thành một phần của yêu cầu HTTP. Vì vậy, đưa một tùy chọn vào cookie cũng là một quyết định về luồng dữ liệu, không chỉ về nơi giữ chuỗi. [RFC 6265, mục 3](https://www.rfc-editor.org/rfc/rfc6265.html#section-3), [HTML: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html).

Trong bài, không có máy chủ và không gửi yêu cầu nào. Chúng ta chỉ dùng tên `lesson_density` cùng hai giá trị công khai ở trên. Không có danh tính, thông tin đăng nhập, token, số điện thoại, email hoặc mã định danh theo dõi. Không đọc cookie của trang đang mở và không chạy mã vào một tài khoản thật.

**Sản phẩm học tập** là một trang HTML tự chứa, dùng cổng RAM để trả về các chuỗi đã định sẵn. Nó cho thấy cách ứng dụng phân loại dữ liệu và cách một thông báo “đã lưu” có thể nói quá bằng chứng. Nó không phải trình giả lập cookie tiêu chuẩn, không kiểm tra khả năng gửi cookie và không phải mẫu triển khai xác thực.

### 1.1. Ba câu hỏi trước khi viết một dòng xử lý cookie

- **Cần giữ gì?** Nếu chỉ cần một enum công khai, đừng giữ cả cấu hình hay lịch sử hoạt động.
- **Ai cần biết?** Nếu máy chủ không cần, cân nhắc không dùng cookie cho dữ liệu đó.
- **Khi thiếu thì sao?** Trang vẫn phải dùng được với mật độ mặc định, thay vì coi thiếu cookie là lỗi không thể phục hồi.

Thiết kế mặc định của lab là `comfortable`. Mặc định là lựa chọn trình bày trong RAM, không phải bằng chứng rằng một cookie cùng giá trị đã tồn tại. Hai nhãn “đang dùng” và “đọc thấy” sẽ được hiển thị riêng.

### 1.2. Không đồng nhất các loại trạng thái

| Khái niệm | Ví dụ trong bài | Điều không được suy ra |
| --- | --- | --- |
| Giá trị người học đang chọn | `compact` trong select | Kho đã nhận lựa chọn đó |
| Chuỗi getter quan sát được | `lesson_density=compact; note=calm` | Biết host/path/thời hạn của mọi phần tử |
| Lệnh được chuẩn bị | Chuỗi tên–giá trị cùng thuộc tính cố định | Trình duyệt đã chấp nhận lệnh |
| Đọc lại thấy cùng giá trị | Kết quả `MATCHES` của lab | Ghi lần này đã được chấp nhận hoặc dữ liệu sẽ bền vững |
| Cơ chế HTTP thực | Trình duyệt áp chính sách cho từng ngữ cảnh | Logic RAM chứng minh hành vi gửi thật |

## 2. Đọc thuộc tính theo câu hỏi mà nó trả lời

Các ghi chú nền tảng sau được đối chiếu ngày **17/12/2026**. RFC 6265 là tài liệu đã xuất bản; tài liệu `rfc6265bis` của HTTP Working Group được dùng dưới đây là **Internet-Draft đang phát triển**, không được gọi là một RFC mới đã ban hành. Khi đưa vào sản phẩm, cần đối chiếu phiên bản tài liệu và trình duyệt đích, không suy hỗ trợ từ bài học.

### 2.1. Host, domain và path không phải origin của Web Storage

Trong lựa chọn phạm vi tối thiểu, ứng dụng thường tránh khai báo `Domain` nếu không cần chia sẻ cho các host con. `Path` hỗ trợ lựa chọn đường dẫn phù hợp, không tạo một vùng cách ly bảo mật giữa các phần của cùng site. Cookie cũng không được cách ly đơn giản theo port như khóa origin của nhiều API lưu trữ khác. [RFC 6265, mục 4.1.2 và 8.5](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2), [HTML: cookie](https://html.spec.whatwg.org/multipage/dom.html#dom-document-cookie).

Trong lab, `Path=/lesson` chỉ là **văn bản chính sách được xem trước**. Lab không thực hiện domain-match, path-match, public suffix hay phân vùng. Nó không nhận URL của người học và không đi dò ngữ cảnh nào có thể thấy cookie. Không có tính năng đổi domain/path để tìm cookie.

Đừng suy từ việc hai URL khác port rằng cookie phải riêng nhau. Cũng đừng suy từ hai thư mục khác đường dẫn rằng nội dung trong đó được bảo vệ bằng `Path`. Đó là lỗi chọn ranh giới. Cách đúng là xác định rõ phạm vi vận hành của ứng dụng và không dùng cookie do JavaScript quản lý làm nơi giữ dữ liệu cần che khỏi chính JavaScript của trang.

### 2.2. Secure không có nghĩa là “JavaScript không đọc được”

`Secure` liên quan đến điều kiện kênh truyền phù hợp theo mô hình cookie. `HttpOnly` là ràng buộc truy cập qua các API không phải HTTP; hai thuộc tính độc lập. Một cookie có `Secure` nhưng không `HttpOnly` không vì chữ “Secure” mà tự trở thành bí mật đối với JavaScript. [RFC 6265, mục 4.1.2.5–4.1.2.6](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2.5).

Frontend không thể tự tạo bảo vệ `HttpOnly` bằng cách thêm nhãn đó vào lệnh `document.cookie`; thuộc tính này thuộc cơ chế thiết lập cookie phía HTTP phù hợp. [RFC 6265: storage model](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.3).

Bài không trình bày cách xử lý bí mật. Khi dữ liệu phải do phía máy chủ kiểm soát, trách nhiệm thiết kế đó không được đẩy sang việc frontend tự gắn một nhãn. Trong lab, tùy chọn mật độ là dữ liệu công khai có thể thay đổi, nên không được dùng nó để cấp quyền hoặc đưa ra quyết định tin cậy.

### 2.3. SameSite không phải cùng origin và không phải cơ chế cấp quyền

`SameSite` phân loại việc kèm cookie trong ngữ cảnh yêu cầu. `Strict`, `Lax` và `None` khác nhau; `Lax` có nhánh cho một số điều hướng cấp cao nhất, vì vậy không thể mô tả nó bằng câu “chỉ cùng site trong mọi trường hợp”. Tài liệu hiện hành còn có các điều kiện xử lý chi tiết và yêu cầu liên quan đến `Secure` với `None`. Đây không phải công tắc cho phép JavaScript đọc phản hồi, và không thay thế kiểm tra quyền phía máy chủ. [HTTPWG: SameSite](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html#name-the-samesite-attribute), [Fetch: CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol).

Lab chỉ ghi cố định `SameSite=Lax` vào chuỗi xem trước. Không có bảng mô phỏng request cross-site, không có yêu cầu thật và không kết luận rằng một cấu hình được hiển thị sẽ được gửi trong mọi tình huống. Muốn triển khai một sản phẩm thật phải kiểm thử đúng ngữ cảnh đã được phép, không biến bài này thành công cụ dò chính sách.

### 2.4. Thời hạn không phải cam kết lưu đủ lâu

`Max-Age` biểu diễn một khoảng tính bằng giây; `Expires` dùng thời điểm. Khi cả hai có hiệu lực, quy tắc ưu tiên của `Max-Age` cần được hiểu đúng. Không khai báo `Max-Age` hoặc `Expires` không đồng nghĩa “mất ngay khi đóng một tab”. Trình duyệt quyết định phiên, chính sách và khả năng khôi phục; người dùng cũng có thể xóa dữ liệu sớm. [RFC 6265, mục 4.1.2.1–4.1.2.2](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2.1).

Lab dùng khoảng **600 giây** và đồng hồ do người học bấm để tiến đúng **600.000 mili giây**. Đây là phép kiểm biên xác định của fixture. Nó không chứng minh thời điểm thu hồi dữ liệu của trình duyệt thật. Sau khi hết hạn trong lab, UI trở về mặc định nhưng không được nói rằng mọi bản sao ở nơi khác đã bị xóa.

### 2.5. Bảng diễn giải ngắn để tránh nhớ theo khẩu hiệu

| Câu hỏi | Khái niệm liên quan | Không được thay bằng |
| --- | --- | --- |
| Phạm vi host dự kiến là gì? | Host-only và Domain | Tên folder dự án |
| Đường dẫn nào liên quan? | Path | Ranh giới bảo mật |
| Điều kiện kênh nào? | Secure | Quyền đọc của JavaScript |
| API không phải HTTP có được thấy không? | HttpOnly | Mã hóa nội dung |
| Ngữ cảnh yêu cầu thuộc loại nào? | SameSite | Same-origin hoặc CORS |
| Được giữ tối đa theo chính sách nào? | Max-Age, Expires, phiên, chính sách UA | Bản sao lưu hoặc lời hứa không mất |

Các câu trả lời không cộng lại thành một bằng chứng rằng dữ liệu luôn tồn tại, luôn được gửi hoặc luôn được bảo vệ. Cookie chỉ là một phần của thiết kế nền tảng và ứng dụng.

## 3. Giới hạn của document.cookie cần được phản ánh trong API ứng dụng

### 3.1. Getter là một chuỗi đã bị giới hạn thông tin

Getter cung cấp chuỗi các cặp áp dụng được cho document theo mô hình nền tảng. Nó không trả một object có `expires`, `sameSite`, `httpOnly` hay `path` cho từng phần tử. Có thể nhận chuỗi rỗng; một số ngữ cảnh không có quyền truy cập còn có thể ném `SecurityError`. Vì vậy, rỗng và lỗi truy cập phải là hai nhánh khác nhau. [HTML: cookie getter và setter](https://html.spec.whatwg.org/multipage/dom.html#dom-document-cookie).

Cookie có `HttpOnly` không xuất hiện qua getter này. Không thấy một tên không chứng minh phía HTTP không có cookie cùng tên. Bài chỉ phân loại dữ liệu mà cổng được tiêm trả về; không cố suy danh sách đầy đủ từ một quan sát hạn chế.

Nếu nhiều cặp cùng tên có thể được quan sát, chọn phần tử đầu tiên là một quyết định ứng dụng cần lý do rõ, không phải chân lý của nền tảng. Lab từ chối đoán với mã `AMBIGUOUS`. Nó không định danh phạm vi cookie thật từ một chuỗi thiếu metadata và không thử tự dọn nhiều phạm vi.

### 3.2. Setter là một thao tác, không phải gán cả object kho

Một lần gán cho thuộc tính cookie có ý nghĩa xử lý một chuỗi đặt cookie theo nền tảng; không phải thay toàn bộ danh sách bằng kết quả getter vừa sửa. Phép gán JavaScript cũng không trả một biên nhận bền vững từ trình duyệt. Lab vì thế chỉ có một hàm dựng **lệnh xem trước**, rồi cổng RAM nhận đúng lệnh đó. [HTML: cookie setter](https://html.spec.whatwg.org/multipage/dom.html#dom-document-cookie), [RFC 6265: API considerations](https://www.rfc-editor.org/rfc/rfc6265.html#section-6.2).

Đừng nối “mọi cookie đã đọc” thành một lệnh ghi. Đừng xem một chuỗi getter như định dạng `Set-Cookie` đủ thuộc tính. Và đừng coi việc không có exception là bằng chứng tồn tại vĩnh viễn.

### 3.3. Đọc lại là hữu ích nhưng phải đặt tên đúng

Nếu cổng không ném lỗi khi ghi và lần đọc tiếp theo khớp giá trị, ứng dụng có **một quan sát khớp**. Nó chưa biết dữ liệu có được gửi hay không, còn sau khi tải lại hay không, và nếu giá trị cũ vốn đã khớp thì chưa biết lần ghi mới có được tiếp nhận không. Trong UI của lab, mã đó là `MATCHES`, không phải `PERSISTED`.

Nếu ghi bị bỏ qua và giá trị cũ khác yêu cầu mới, đọc lại giúp thấy `MISMATCH`. Nếu ghi đã diễn ra nhưng đọc lại thất bại, câu trả lời là `UNVERIFIED`, không tự ghi ngược giá trị cũ. “Hoàn tác” lúc này có thể làm mất một thay đổi hợp lệ ở nơi khác.

### 3.4. Đồng bộ, dùng chung và hiệu năng

`document.cookie` là API đồng bộ với trạng thái dùng chung; nó không cung cấp giao dịch đọc–sửa–ghi. Đừng đọc nó trong từng frame render hoặc dùng một lần so sánh trước ghi như phép compare-and-swap. [HTML: synchronous shared state](https://html.spec.whatwg.org/multipage/dom.html#dom-document-cookie).

Cookie Store API là một API bất đồng bộ cho cookie trong những ngữ cảnh hỗ trợ. Đổi API không tự đổi chính sách quyền riêng tư hay biến dữ liệu không đáng tin thành đáng tin. Bài không gọi API đó và không khẳng định hỗ trợ đồng đều. [Cookie Store API Standard](https://cookiestore.spec.whatwg.org/).

## 4. Hợp đồng sản phẩm mẫu: quan sát một tùy chọn công khai

Mọi dữ kiện dưới đây là **chính sách riêng của fixture**, không phải giới hạn chuẩn của cookie:

- Chỉ một tên thuộc bài: `lesson_density`.
- Chỉ hai giá trị: `comfortable` và `compact`.
- Chuỗi cổng đọc không quá 512 ký tự và không quá tám phần phân cách bằng dấu chấm phẩy.
- Giá trị được percent-decode đúng một lần, sau khi đã tìm chính xác tên.
- Có hai lần trùng tên thì trả `AMBIGUOUS`, không chọn bản hợp lệ hơn.
- Cổng RAM chỉ nhận một trong hai lệnh dựng sẵn, không nhận câu lệnh tùy ý.
- Tùy chọn bị bỏ trống dùng `comfortable` trong RAM; không tự ghi mặc định vào cổng.
- Chỉ thao tác Lưu có xác nhận mới được phép gọi phương thức ghi.
- Nếu bản quan sát hỏng hoặc trùng, cần xác nhận thay thế riêng. Lỗi truy cập không được chữa bằng ghi mặc định.
- Không có thao tác xóa toàn bộ, không có địa chỉ mạng, không có adapter cookie native.

### 4.1. Luồng quyết định

```mermaid
flowchart TD
  A[Chọn fixture RAM] --> B[Đọc đúng cổng được tiêm]
  B --> C{Đọc được chuỗi?}
  C -->|Không| D[UNAVAILABLE: giữ mặc định trong RAM]
  C -->|Có| E[Kiểm giới hạn và tên chính xác]
  E --> F{Một giá trị hợp lệ?}
  F -->|Thiếu| G[MISSING: dùng mặc định, không ghi]
  F -->|Có| H[LOADED: dùng giá trị quan sát]
  F -->|Hỏng hoặc trùng| I[Fallback kèm mã chẩn đoán]
  G --> J[Người học chọn enum]
  H --> J
  I --> J
  J --> K[Xem trước lệnh cố định]
  K --> L{Đã xác nhận ghi?}
  L -->|Chưa| M[Không gọi writer]
  L -->|Rồi| N[Đọc lại trước khi thay đổi]
  N --> O{Cần xác nhận thay bản hỏng?}
  O -->|Có nhưng chưa đồng ý| M
  O -->|Không hoặc đã đồng ý| P[Gọi cổng ghi RAM]
  P --> Q[Quan sát lại]
  Q --> R[MATCHES, MISMATCH hoặc UNVERIFIED]
```

Sơ đồ chỉ mô tả ứng dụng mẫu. Không có nhánh gửi HTTP. Không dùng nhãn trên sơ đồ để suy diễn các thuật toán điều phối cookie của trình duyệt.

### 4.2. Tám fixture, từng ca độc lập

| Mã | Trạng thái ban đầu | Quan sát cần có |
| --- | --- | --- |
| `ready` | Có `comfortable` | Đọc được; đổi sang compact và ghi có xác nhận thì khớp |
| `missing` | Không có tên sở hữu | Mặc định trong RAM, số lần ghi bằng 0 |
| `invalid` | Giá trị `wide` ngoài enum | `INVALID_VALUE`; cần xác nhận thay thế |
| `duplicate` | Hai cặp cùng tên | `AMBIGUOUS`, không chọn phần tử đầu |
| `read-error` | Cổng đọc ném lỗi mô phỏng | `UNAVAILABLE`; ghi bị chặn trước khi gọi writer |
| `ignored` | Cổng ghi trả về bình thường nhưng bỏ qua | Đổi sang compact cho `MISMATCH` |
| `write-error` | Writer ném lỗi mô phỏng | `WRITE_ERROR`; bản cũ còn nguyên |
| `expired` | Tùy chọn đã quá hạn ở đồng hồ fixture | `MISSING`; không tự tái tạo |

Mỗi lần đổi fixture đều tạo lab mới, không mang dữ liệu từ ca trước. Nút Đặt lại cũng chỉ tạo lại trạng thái trong RAM của ca hiện tại. Nó không xóa cookie hoặc dữ liệu site.

## 5. Ví dụ hoàn chỉnh: trang HTML không chạm vào cookie thật

Lưu toàn bộ khối HTML sau thành một tài liệu học tập riêng nếu muốn quan sát UI. Không dán vào DevTools của trang tài khoản. Mã không có tài nguyên ngoài, không có `fetch`, XHR, Cookie Store hay truy cập thuộc tính cookie của document. Tên `cookieLesson` là namespace học tập, không phải một API web mới.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quan sát tùy chọn: chỉ RAM</title>
<style>
  body { font: 1rem/1.6 system-ui, sans-serif; max-width: 64rem; margin: 2rem auto; padding: 0 1rem; }
  button, select { font: inherit; margin: .3rem .5rem .3rem 0; padding: .35rem; }
  label { display: block; margin-block: .5rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #f1f3f6; color: #172032; }
  .notice { border: .15rem solid #465572; padding: 1rem; }
  :focus-visible { outline: .2rem solid #325bba; outline-offset: .15rem; }
</style>
<h1>Tùy chọn công khai, quan sát trung thực</h1>
<p class="notice">Mô phỏng thuần RAM. Không đọc hoặc ghi cookie, không gửi mạng, không dùng dữ liệu tài khoản.</p>
<label>Fixture độc lập
  <select id="mode">
    <option value="ready">Có giá trị hợp lệ</option>
    <option value="missing">Thiếu tùy chọn</option>
    <option value="invalid">Giá trị ngoài hợp đồng</option>
    <option value="duplicate">Trùng tên</option>
    <option value="read-error">Lỗi đọc</option>
    <option value="ignored">Lệnh ghi bị bỏ qua</option>
    <option value="write-error">Lỗi ghi</option>
    <option value="expired">Đã hết hạn</option>
  </select>
</label>
<label>Mật độ muốn dùng
  <select id="density">
    <option value="comfortable">comfortable</option>
    <option value="compact">compact</option>
  </select>
</label>
<label><input id="consent" type="checkbox"> Cho phép thử ghi lựa chọn này vào RAM của lab</label>
<label><input id="replace" type="checkbox"> Nếu bản quan sát hỏng hoặc trùng, tôi đồng ý thay bản mô phỏng đó</label>
<div>
  <button id="load" type="button">Đọc lại</button>
  <button id="preview" type="button">Xem trước</button>
  <button id="save" type="button">Lưu mô phỏng</button>
  <button id="advance" type="button">Tiến 600 giây</button>
  <button id="reset" type="button">Đặt lại fixture</button>
</div>
<p id="status" role="status" aria-live="polite"></p>
<h2>Snapshot của ứng dụng</h2>
<pre id="snapshot"></pre>
<h2>Lệnh xem trước, chỉ là văn bản</h2>
<pre id="command"></pre>
<h2>Kiểm thử lõi hữu hạn</h2>
<button id="test" type="button">Chạy kiểm thử RAM</button>
<pre id="tests"></pre>
<script id="core">
"use strict";
(() => {
  const NAME = "lesson_density";
  const DEFAULT = "comfortable";
  const VALUES = Object.freeze(["comfortable", "compact"]);
  const MODES = Object.freeze([
    "ready", "missing", "invalid", "duplicate",
    "read-error", "ignored", "write-error", "expired"
  ]);
  const TTL = 600_000;
  const SAFE = new Set(["LOADED", "MISSING"]);
  const REPLACEABLE = new Set([
    "INVALID_VALUE", "AMBIGUOUS", "BAD_ENCODING", "BAD_SHAPE", "LIMIT", "TYPE"
  ]);
  const valueOK = value => VALUES.includes(value);
  function result(code, value = DEFAULT) {
    return Object.freeze({ code, value });
  }
  function inspect(raw) {
    if (typeof raw !== "string") return result("TYPE");
    if (raw.length > 512) return result("LIMIT");
    if (raw.trim() === "") return result("MISSING");
    const parts = raw.split(";");
    if (parts.length > 8) return result("LIMIT");
    const found = [];
    for (const part of parts) {
      const text = part.trim();
      const at = text.indexOf("=");
      if (at <= 0) return result("BAD_SHAPE");
      const name = text.slice(0, at).trim();
      if (name === NAME) found.push(text.slice(at + 1).trim());
    }
    if (found.length === 0) return result("MISSING");
    if (found.length !== 1) return result("AMBIGUOUS");
    let decoded;
    try { decoded = decodeURIComponent(found[0]); }
    catch { return result("BAD_ENCODING"); }
    return valueOK(decoded) ? result("LOADED", decoded) : result("INVALID_VALUE");
  }
  function build(value) {
    if (!valueOK(value)) throw new TypeError("Chỉ nhận enum mật độ của bài");
    return NAME + "=" + encodeURIComponent(value) +
      "; Path=/lesson; Max-Age=600; SameSite=Lax; Secure";
  }
  function makeGateway(mode = "ready") {
    if (!MODES.includes(mode)) throw new TypeError("Fixture không tồn tại");
    let own = mode === "missing" ? null : mode === "invalid" ? "wide" : DEFAULT;
    let duplicate = mode === "duplicate";
    let now = 0;
    let deadline = mode === "expired" ? 0 : TTL;
    let reads = 0;
    let attempts = 0;
    let accepted = 0;
    return Object.freeze({
      read() {
        reads += 1;
        if (mode === "read-error") throw new Error("Lỗi đọc RAM được tiêm");
        if (now >= deadline) { own = null; duplicate = false; }
        const pairs = [];
        if (own !== null) pairs.push(NAME + "=" + own);
        if (duplicate) pairs.push(NAME + "=compact");
        pairs.push("note=calm");
        return pairs.join("; ");
      },
      write(command) {
        attempts += 1;
        const chosen = VALUES.find(value => build(value) === command);
        if (!chosen) throw new TypeError("Không nhận lệnh tùy ý");
        if (mode === "write-error") throw new Error("Lỗi ghi RAM được tiêm");
        if (mode === "ignored") return;
        own = encodeURIComponent(chosen);
        duplicate = false;
        deadline = now + TTL;
        accepted += 1;
      },
      advance() { now += TTL; },
      metrics() { return { reads, attempts, accepted, now }; }
    });
  }
  function create(gateway) {
    if (!gateway || typeof gateway.read !== "function" ||
        typeof gateway.write !== "function") throw new TypeError("Thiếu cổng RAM");
    let alive = true;
    let state = { code: "NEW", displayed: DEFAULT, observed: null, requested: null };
    function observe() {
      try { return inspect(gateway.read()); }
      catch { return result("UNAVAILABLE"); }
    }
    function snapshot() { return Object.freeze({ ...state, alive }); }
    function set(code, observed = null, requested = null) {
      state = {
        code,
        displayed: observed ? (observed.code === "LOADED" ? observed.value : DEFAULT) : state.displayed,
        observed: observed ? observed.code : state.observed,
        requested
      };
      return snapshot();
    }
    function stopped() {
      return Object.freeze({ ...snapshot(), code: "DISPOSED" });
    }
    return Object.freeze({
      load() {
        if (!alive) return stopped();
        const current = observe();
        return set(current.code, current);
      },
      preview(value) {
        if (!alive) return { code: "DISPOSED", command: null };
        if (!valueOK(value)) return { code: "INVALID_INPUT", command: null };
        return Object.freeze({ code: "PREVIEW", command: build(value) });
      },
      save({ value, consent, replace = false } = {}) {
        if (!alive) return stopped();
        if (!valueOK(value)) return set("INVALID_INPUT");
        if (consent !== true) return set("NO_CONSENT");
        const before = observe();
        if (before.code === "UNAVAILABLE") return set("UNAVAILABLE", before, value);
        if (!SAFE.has(before.code) &&
            !(REPLACEABLE.has(before.code) && replace === true)) {
          return set("NEED_REPLACE", before, value);
        }
        try { gateway.write(build(value)); }
        catch { return set("WRITE_ERROR", before, value); }
        const after = observe();
        if (after.code === "UNAVAILABLE") return set("UNVERIFIED", after, value);
        const matches = after.code === "LOADED" && after.value === value;
        return set(matches ? "MATCHES" : "MISMATCH", after, value);
      },
      snapshot,
      dispose() { alive = false; }
    });
  }
  function verify() {
    let count = 0;
    function ok(value, label) {
      if (!value) throw new Error("Assertion: " + label);
      count += 1;
    }
    const p = inspect;
    ok(p("").code === "MISSING", "chuỗi rỗng");
    ok(p(" \t ").code === "MISSING", "chỉ whitespace");
    ok(p(null).code === "TYPE", "sai kiểu");
    ok(p("x=" + "a".repeat(513)).code === "LIMIT", "giới hạn chuỗi lab");
    ok(p(Array(9).fill("x=y").join(";")).code === "LIMIT", "giới hạn số phần");
    ok(p("note=calm").code === "MISSING", "khác tên");
    ok(p("xlesson_density=compact").code === "MISSING", "không substring");
    ok(p(NAME + "=compact").value === "compact", "compact");
    ok(p(NAME + "=comfortable").value === DEFAULT, "comfortable");
    ok(p("note=a=b; " + NAME + "=compact").value === "compact", "dấu bằng trong cặp khác");
    ok(p(NAME + "=%63ompact").value === "compact", "decode một lần");
    ok(p(NAME + "=%2563ompact").code === "INVALID_VALUE", "không decode hai lần");
    ok(p(NAME + "=%").code === "BAD_ENCODING", "percent lỗi");
    ok(p(NAME + "=").code === "INVALID_VALUE", "rỗng không phải mặc định");
    ok(p(NAME + "=wide").code === "INVALID_VALUE", "ngoài enum");
    ok(p(NAME + "=compact; " + NAME + "=compact").code === "AMBIGUOUS", "trùng vẫn từ chối");
    ok(p(NAME + "=%; " + NAME + "=compact").code === "AMBIGUOUS", "trùng trước decode");
    ok(p("broken").code === "BAD_SHAPE", "fixture sai hình dạng");
    ok(build("compact").includes("Max-Age=600"), "thời hạn cố định");
    ok(!build("compact").includes("Domain="), "không mở rộng host");
    ok(!build("compact").includes("HttpOnly"), "không giả tạo HttpOnly");
    let invalidBuild = false;
    try { build("wide"); } catch { invalidBuild = true; }
    ok(invalidBuild, "builder từ chối sai enum");
    const g = makeGateway("ready");
    const c = create(g);
    ok(c.load().code === "LOADED", "đọc ban đầu");
    ok(g.metrics().attempts === 0, "đọc không ghi");
    ok(c.preview("compact").code === "PREVIEW", "xem trước");
    ok(g.metrics().attempts === 0, "xem trước không ghi");
    ok(c.save({ value: "compact", consent: false }).code === "NO_CONSENT", "thiếu đồng ý");
    ok(g.metrics().attempts === 0, "chặn trước writer");
    ok(c.save({ value: "wide", consent: true }).code === "INVALID_INPUT", "sai input");
    ok(c.save({ value: "compact", consent: true }).code === "MATCHES", "ghi và đọc khớp");
    ok(g.metrics().accepted === 1, "cổng nhận một lần");
    ok(c.snapshot().displayed === "compact", "UI theo quan sát");
    ok(c.save({ value: DEFAULT, consent: false }).displayed === "compact", "chặn ghi giữ quan sát cũ");
    ok(c.save({ value: "wide", consent: true }).displayed === "compact", "input sai không tự đổi UI");
    ok(g.read().includes("note=calm"), "không mất cặp khác");
    const missing = makeGateway("missing");
    const cm = create(missing);
    ok(cm.load().code === "MISSING", "thiếu dùng mặc định");
    ok(missing.metrics().attempts === 0, "không tự seed");
    ok(cm.save({ value: "compact", consent: true }).code === "MATCHES", "tạo sau đồng ý");
    const invalid = makeGateway("invalid");
    const ci = create(invalid);
    ok(ci.load().code === "INVALID_VALUE", "bản sai");
    ok(ci.save({ value: "compact", consent: true }).code === "NEED_REPLACE", "cần xác nhận riêng");
    ok(invalid.metrics().attempts === 0, "chưa thay bản sai");
    ok(ci.save({ value: "compact", consent: true, replace: true }).code === "MATCHES", "thay sau xác nhận");
    const duplicate = makeGateway("duplicate");
    const cd = create(duplicate);
    ok(cd.load().code === "AMBIGUOUS", "trùng tên");
    ok(cd.save({ value: "compact", consent: true }).code === "NEED_REPLACE", "không chọn bản đầu");
    ok(duplicate.metrics().attempts === 0, "không tự ghi đè trùng");
    const ignored = makeGateway("ignored");
    const cg = create(ignored);
    ok(cg.save({ value: "compact", consent: true }).code === "MISMATCH", "bỏ qua lệnh khác giá trị");
    ok(cg.snapshot().displayed === DEFAULT, "không tự tô UI như đã lưu");
    ok(cg.save({ value: DEFAULT, consent: true }).code === "MATCHES", "cũ đã khớp vẫn chỉ là quan sát");
    ok(ignored.metrics().accepted === 0, "MATCHES không chứng minh accepted");
    const failing = makeGateway("write-error");
    const cf = create(failing);
    ok(cf.save({ value: "compact", consent: true }).code === "WRITE_ERROR", "lỗi writer");
    ok(p(failing.read()).value === DEFAULT, "giá trị cũ còn");
    const unreadable = makeGateway("read-error");
    const cu = create(unreadable);
    ok(cu.load().code === "UNAVAILABLE", "lỗi đọc không phải missing");
    ok(cu.save({ value: "compact", consent: true }).code === "UNAVAILABLE", "không chữa bằng ghi");
    ok(unreadable.metrics().attempts === 0, "không gọi writer khi không đọc được");
    const expiry = makeGateway("ready");
    const ce = create(expiry);
    expiry.advance();
    ok(ce.load().code === "MISSING", "biên hết hạn");
    ok(expiry.metrics().attempts === 0, "hết hạn không tự tạo lại");
    const expired = create(makeGateway("expired"));
    ok(expired.load().code === "MISSING", "fixture hết hạn ngay đầu");
    const snap = c.snapshot();
    ok(Object.isFrozen(snap), "snapshot không sửa được");
    c.dispose();
    ok(c.load().code === "DISPOSED", "load sau tháo");
    const prior = g.metrics().attempts;
    ok(c.save({ value: DEFAULT, consent: true }).code === "DISPOSED", "save sau tháo");
    ok(g.metrics().attempts === prior, "không ghi sau tháo");
    let reads = 0;
    const uncertain = create({
      read() { if (++reads === 1) return NAME + "=comfortable"; throw new Error("sau ghi"); },
      write() {}
    });
    ok(uncertain.save({ value: "compact", consent: true }).code === "UNVERIFIED", "không đọc lại được");
    return count;
  }
  globalThis.cookieLesson = Object.freeze({ NAME, DEFAULT, VALUES, MODES, TTL, inspect, build, makeGateway, create, verify });
})();
</script>
<script id="ui">
"use strict";
(() => {
  const api = globalThis.cookieLesson;
  const ids = ["mode", "density", "consent", "replace", "load", "preview", "save", "advance", "reset", "status", "snapshot", "command", "test", "tests"];
  const el = Object.fromEntries(ids.map(id => [id, document.getElementById(id)]));
  if (!api || ids.some(id => !el[id])) throw new Error("Thiếu phần tử của lab");
  let gateway;
  let controller;
  const disposers = [];
  function on(node, event, handler) {
    node.addEventListener(event, handler);
    disposers.push(() => node.removeEventListener(event, handler));
  }
  const captions = {
    LOADED: "Đọc được tùy chọn trong RAM.",
    MISSING: "Không có tùy chọn: dùng mặc định trong RAM, không tự ghi.",
    INVALID_VALUE: "Giá trị ngoài hợp đồng: chưa thay thế.",
    AMBIGUOUS: "Trùng tên: không chọn một bản tùy ý.",
    UNAVAILABLE: "Không đọc được cổng: không coi là thiếu dữ liệu.",
    NO_CONSENT: "Chưa đồng ý thử ghi: writer không được gọi.",
    INVALID_INPUT: "Lựa chọn không hợp lệ.",
    NEED_REPLACE: "Cần xác nhận thay bản mô phỏng hỏng hoặc trùng.",
    WRITE_ERROR: "Lệnh ghi báo lỗi: không công bố giá trị mới như đã lưu.",
    MATCHES: "Đọc lại khớp lựa chọn. Chỉ là quan sát RAM, không chứng minh độ bền hoặc việc gửi HTTP.",
    MISMATCH: "Đọc lại không khớp: vẫn hiển thị theo dữ liệu quan sát.",
    UNVERIFIED: "Không xác minh được sau ghi. Không tự hoàn tác hoặc ghi lại.",
    DISPOSED: "Lab đã tháo."
  };
  function render(state) {
    el.status.textContent = captions[state.code] || "Mã quan sát: " + state.code;
    el.snapshot.textContent = JSON.stringify({ ...state, metrics: gateway.metrics() }, null, 2);
  }
  function reset() {
    if (controller) controller.dispose();
    gateway = api.makeGateway(el.mode.value);
    controller = api.create(gateway);
    el.consent.checked = false;
    el.replace.checked = false;
    el.command.textContent = "Chưa tạo lệnh xem trước.";
    const state = controller.load();
    el.density.value = state.displayed;
    render(state);
  }
  on(el.mode, "change", reset);
  on(el.reset, "click", reset);
  on(el.load, "click", () => render(controller.load()));
  on(el.preview, "click", () => {
    const preview = controller.preview(el.density.value);
    el.command.textContent = preview.command || preview.code;
  });
  on(el.save, "click", () => render(controller.save({
    value: el.density.value,
    consent: el.consent.checked,
    replace: el.replace.checked
  })));
  on(el.advance, "click", () => { gateway.advance(); render(controller.load()); });
  on(el.test, "click", () => {
    try { el.tests.textContent = "PASS " + api.verify() + " assertions của fixture RAM."; }
    catch (error) { el.tests.textContent = "FAIL: " + error.message; }
  });
  function dispose() {
    controller.dispose();
    for (const remove of disposers.splice(0)) remove();
  }
  on(globalThis, "pagehide", event => { if (!event.persisted) dispose(); });
  reset();
})();
</script>
</html>
```

### 5.1. Chạy theo ca có thể dự đoán

1. Chọn **Có giá trị hợp lệ**. Snapshot có `code: LOADED`, `displayed: comfortable`, `attempts: 0`.
2. Đổi select sang `compact`, bấm **Xem trước**. Chuỗi xuất hiện ở ô riêng; số lần ghi vẫn bằng 0.
3. Bấm **Lưu mô phỏng** khi chưa đánh dấu đồng ý. Kết quả là `NO_CONSENT`, không gọi writer.
4. Đánh dấu đồng ý rồi lưu. `MATCHES` cho biết lần quan sát sau ghi có `compact`. Cổng RAM đếm một lần accepted.
5. Bấm **Tiến 600 giây**. Tùy chọn của fixture hết hạn, kết quả là `MISSING`. Không có lần ghi tự động mới.
6. Chọn **Lệnh ghi bị bỏ qua**, đổi sang compact và lưu có xác nhận. Phải có `MISMATCH`, không được hiện mật độ compact như đã đọc thấy.
7. Trong cùng fixture bị bỏ qua, chọn comfortable rồi lưu. Có thể thấy `MATCHES` trong khi accepted bằng 0. Đây chính là lý do không đặt tên kết quả là “đã lưu bền vững”.
8. Bấm kiểm thử RAM. Con số assertion mô tả bộ kiểm thử lõi, không phải chứng chỉ tương thích trình duyệt.

Select “Mật độ muốn dùng” là bản nháp thao tác. Snapshot `displayed` phản ánh lựa chọn có thể dùng sau khi phân loại quan sát. Bài cố tình không đồng bộ select ngược lại sau mọi lần đọc để người học còn thấy yêu cầu mình vừa thử. Sự khác nhau giữa draft và observation cần được gọi tên, không phải bị che bằng một nhãn thành công.

### 5.2. Ba quyết định thiết kế cần giữ khi vận dụng

**Quyết định 1: cổng dữ liệu được tiêm, không đóng cứng vào môi trường.** `create` chỉ biết một object có `read` và `write`. Vì gateway của bài là RAM, bài có thể tái hiện lỗi đọc, lỗi ghi và lệnh bị bỏ qua mà không đụng một cookie thật. Đổi gateway sang native là một thay đổi phạm vi và cần thiết kế, đánh giá cùng kiểm thử mới; không kế thừa bằng chứng của fixture.

**Quyết định 2: phân loại trước khi dùng và trước khi thay.** `inspect` trả kết quả rõ; chuỗi thiếu dùng mặc định, chuỗi sai còn mã chẩn đoán, trùng tên không bị chọn tùy ý. Save quan sát lại trước ghi để tránh dùng kết quả load cũ. Nhưng đó vẫn không phải giao dịch: giữa read và write ở một hệ thống thực, trạng thái dùng chung có thể đổi. Bài không gọi bước này là kiểm soát đồng thời nguyên tử.

**Quyết định 3: thông báo theo dữ kiện mà ứng dụng quan sát được.** `MATCHES` không lấy từ giá trị trả về của writer mà từ một lần đọc. `UNVERIFIED` không tự biến thành thất bại hoàn toàn hoặc tự rollback. Thất bại của một quan sát sau thao tác không cho phép ứng dụng xóa kết quả ở nơi khác để làm UI có vẻ nhất quán.

Những quyết định này tạo ra sản phẩm đầu-cuối: lựa chọn được giới hạn, lệnh có thể xem, quyền ghi được xác nhận, kết quả có phân loại, và ngoại lệ không phá khả năng dùng mặc định. Sản phẩm không có nhánh giữ bí mật, suy danh tính, thay đổi chính sách trình duyệt hay gửi request.

## 6. Đọc sâu phần xử lý chuỗi: giới hạn nhỏ nhưng không tùy tiện

### 6.1. Tách ở dấu bằng đầu tiên

Một phần như `note=a=b` không được chia thành ba field rồi bỏ phần sau. Trong bài, `indexOf("=")` tìm dấu đầu; phía sau còn lại là toàn bộ value. Tên được so chính xác với `lesson_density`, nên `xlesson_density` hoặc `lesson_density_extra` không khớp.

Tuy nhiên, hàm này vẫn **không phải parser cookie phổ quát**. Nó áp một hợp đồng hẹp cho những chuỗi nhỏ đi qua cổng học tập. Nhánh `BAD_SHAPE` khi một phần không có dấu bằng là chính sách của lab; đừng tuyên bố đó là cách mọi trình duyệt xử lý mọi dữ liệu lịch sử.

### 6.2. Chỉ decode phần cần dùng, đúng một lần

Getter không tự biến mọi value thành object JavaScript. Nếu ứng dụng chọn percent-encoding cho giá trị của mình, ứng dụng phải có quy ước decode phù hợp. Ở đây chỉ tên chính xác mới được decode. `note=%` không làm hỏng tùy chọn của bài vì ứng dụng không nhận trách nhiệm diễn giải value của `note`.

Hai fixture sau khác nhau:

```js
const { inspect } = cookieLesson;
console.assert(inspect("lesson_density=%63ompact").value === "compact");
console.assert(inspect("lesson_density=%2563ompact").code === "INVALID_VALUE");
console.assert(inspect("lesson_density=%").code === "BAD_ENCODING");
console.assert(inspect("note=%; lesson_density=compact").code === "LOADED");
```

Lần decode thứ hai có thể biến một biểu diễn vốn không thuộc hợp đồng thành một giá trị được chấp nhận. Vì vậy, trong lab không lặp decode “cho đến khi hết dấu phần trăm”. Mã hóa cũng không phải mã hóa bảo mật: `encodeURIComponent` giúp biểu diễn chuỗi, không làm dữ liệu thành bí mật. [ECMAScript: URI handling](https://tc39.es/ecma262/multipage/global-object.html#sec-uri-handling-functions).

### 6.3. Đếm trùng trước khi chọn giá trị

Hai phần cùng tên đều bằng compact vẫn là `AMBIGUOUS`, vì chuỗi getter không cho ứng dụng biết chúng đại diện cho phạm vi nào. Hàm từ chối quyết định dựa trên thứ tự. Nếu một phần có mã hóa lỗi còn phần kia hợp lệ, ứng dụng cũng không bỏ phần lỗi để giả vờ chỉ có một cookie.

Đây là nguyên tắc tránh đoán trong hợp đồng dữ liệu nhỏ của bài. Nó không giải quyết cách quản trị mọi cookie cùng tên trong triển khai thật. Khi không định danh được phạm vi sở hữu, đừng viết tiện ích “xóa mọi bản” bằng cách thử nhiều đường dẫn hoặc domain. Bài không có chức năng đó.

### 6.4. Giới hạn của riêng ứng dụng phải mang tên riêng

512 ký tự và tám phần là giới hạn kiểm thử của lab, không phải tuyên bố quota cookie của trình duyệt. Chúng giúp tránh để một hàm học tập xử lý dữ liệu không có giới hạn. Cùng lý do, `build` nhận enum thay vì một chuỗi người dùng bất kỳ.

Không dùng lab để đo giới hạn thật bằng cách ghi lặp, mở rộng số bản ghi hay lấp đầy dung lượng. Khi triển khai cần đọc tài liệu nền tảng và thiết kế lỗi; không cần gây áp lực lên môi trường người dùng để chứng minh rằng lỗi có thể xảy ra.

## 7. Giới hạn quan sát và trách nhiệm của các tầng

### 7.1. JavaScript không nhận toàn bộ metadata từ một chuỗi

Một chuỗi tên–giá trị không cho biết mọi thuộc tính đã dùng khi tạo cookie. Kể cả đọc lại thấy compact, frontend không thể suy một mình rằng cookie có `HttpOnly`, vì dữ liệu có `HttpOnly` không thuộc view này. Không có thuật toán phân tích chuỗi nào có thể khôi phục những field không được cung cấp.

Do đó, khi cần xác minh chính sách phía máy chủ, phải có kiểm tra cấu hình và phản hồi trong môi trường được phép. Bài không đưa ra một công cụ truy vết cấu hình site bất kỳ và không lấy view từ JavaScript làm thay thế cho việc đó.

### 7.2. Không đọc được Set-Cookie qua Response.headers như một header thường

Trong mô hình Fetch của trình duyệt, `Set-Cookie` là tên response header bị hạn chế đối với JavaScript frontend. Đừng viết luồng ứng dụng dựa trên việc đọc nó như một header tùy ý, rồi khi không thấy thì kết luận không có cookie được xử lý. [Fetch: forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name).

Bài không có lời gọi Fetch. Giới hạn này được nhắc để người học không nối nhầm phần cookie với các bài tích hợp API: body JSON, trạng thái nghiệp vụ và cơ chế cookie là những bằng chứng khác nhau. Một JSON ghi “ok” không phải bản chụp kho cookie.

### 7.3. Quyền riêng tư và chính sách trình duyệt có quyền làm dữ liệu không sẵn có

Không được dùng lỗi, độ trễ hay dung lượng để đoán người dùng đang ở chế độ riêng tư. Không cố tái tạo tùy chọn sau khi người dùng đã xóa hoặc từ chối. Với tùy chọn giao diện không thiết yếu, fallback hợp lý thường tốt hơn ép một cơ chế lưu khác hoạt động bằng mọi giá.

Việc nhúng ở ngữ cảnh khác, chính sách bên thứ ba và phân vùng có thể ảnh hưởng tính sẵn có. Lab không mô phỏng các thuật toán đó. Một fixture `read-error` chỉ chứng minh ứng dụng có đường khi cổng báo lỗi, không chứng minh một nguyên nhân cụ thể ở trình duyệt.

### 7.4. Tách trách nhiệm sản phẩm và hạ tầng

| Tầng | Trách nhiệm trong bài | Không thuộc bằng chứng của bài |
| --- | --- | --- |
| Parser | Tìm đúng tên, kiểm định value của mình | Dựng lại cookie jar native |
| Controller | Xác nhận, phân loại, đọc lại, không nói quá | Giao dịch liên document |
| Gateway RAM | Lỗi và thời gian cố định cho kiểm thử | Điều phối cookie của UA |
| UI | Hiện draft/observation/chẩn đoán | Chứng minh đã gửi HTTP |
| Hệ thống thật | Cần đánh giá riêng khi triển khai | Không được coi là đã test bởi Node |

## 8. Kiểm thử có mục đích, không biến mô hình thành bằng chứng native

### 8.1. Chạy lại phần lõi đã công bố

Nút kiểm thử gọi `cookieLesson.verify()`. Lõi không cần DOM và có thể được đánh giá riêng trong một JavaScript runtime có các built-in cần dùng. Kết quả `PASS` chỉ có ý nghĩa nếu không assertion nào ném lỗi; đừng thay kiểm thử bằng việc nhìn một ảnh chụp UI.

Các nhóm cần đối chiếu là:

- Parse thiếu, sai kiểu, giới hạn và sai hình dạng.
- Khớp tên chính xác, tách dấu bằng đầu tiên và decode đúng một lần.
- Trùng tên ưu tiên hơn chọn một value có vẻ hợp lệ.
- Load và preview không ghi.
- Không consent thì không gọi writer.
- Bản sai/trùng không bị thay khi thiếu xác nhận riêng.
- Ghi bị bỏ qua, ghi lỗi và đọc sau ghi lỗi là những kết quả khác nhau.
- Hết hạn không tự tái tạo và dispose không còn tác động.
- `MATCHES` có thể cùng tồn tại với accepted bằng 0 trong fixture ignored.

### 8.2. Thử một cổng đọc sau ghi bị lỗi, không tự hoàn tác

Đoạn sau độc lập với fixture mặc định và không có I/O:

```js
const { create, NAME } = cookieLesson;
let reads = 0;
let writes = 0;
const app = create({
  read() {
    reads += 1;
    if (reads === 1) return NAME + "=comfortable";
    throw new Error("Cố định: quan sát sau ghi thất bại");
  },
  write() { writes += 1; }
});
const observed = app.save({ value: "compact", consent: true });
console.assert(observed.code === "UNVERIFIED");
console.assert(writes === 1);
console.assert(observed.requested === "compact");
console.assert(observed.displayed === "comfortable");
```

`displayed` trở về mặc định an toàn của bài vì chưa đọc được giá trị mới. Điều đó không có nghĩa write thất bại và không cho phép tăng `writes` lên hai để ghi ngược. UI của sản phẩm thật có thể giữ draft riêng và mời thử đọc lại; thông báo vẫn phải giữ chữ “chưa xác minh”.

### 8.3. Kiểm thử UI cần quan sát gì?

Một DOM shim có thể kiểm tra việc gắn handler, trạng thái checkbox và nội dung text. Nó không thể chứng minh focus ring thật, thứ tự tab, cách trình đọc màn hình thông báo live region hay hành vi cookie của trình duyệt. Những điều đó cần được kiểm tra riêng nếu đưa UI vào sản phẩm.

Trong lab, hai checkbox tách hai quyết định. Consent là cho phép thử ghi. Replace là chấp nhận thay bản mô phỏng đang hỏng hoặc trùng. Đánh dấu replace mà không consent vẫn không ghi. Đổi fixture xóa cả hai lựa chọn để một đồng ý ở ca trước không bị mang sang ca khác.

Không cần một mock hoàn hảo của mọi cookie để test điều này. Cần một cổng hẹp, một hợp đồng rõ và các assertion cho số lần gọi. Mục tiêu là bắt lời hứa sai của ứng dụng, không phải chứng nhận một cookie engine.

### 8.4. Ma trận bằng chứng khi báo cáo

| Hoạt động | Có thể chứng minh | Không thể chứng minh |
| --- | --- | --- |
| Parse JavaScript | Cú pháp được runtime chấp nhận | Logic đúng mọi input |
| Assertion lõi | Các trường hợp hữu hạn đã định | Cookie native, quota, privacy policy |
| Đồng hồ giả | Bất biến tại biên 600.000 ms của lab | Lịch thu hồi thật |
| DOM shim | Handler cập nhật text và gọi core đúng | Rendering, keyboard, AT |
| Nguồn chuẩn | Ý nghĩa mô hình API được đối chiếu | Tính tương thích đã chạy trên máy đích |

Không báo “đã kiểm thử trình duyệt” nếu chỉ chạy Node và shim. Cũng không báo “đã kiểm thử HTTP” vì có chữ `Secure` trong một chuỗi. Chữ đó chưa hề đi qua một request.

### 8.5. Bằng chứng chạy mã của bản bài học

Bản mã đã lưu được kiểm tra trên **Node v24.24.0**: **62 assertions công bố** trong `verify()` PASS; **88 assertions lõi bổ sung** PASS; **26 assertions DOM/event-shim** PASS. Cả **bảy khối JavaScript độc lập**, gồm năm lời giải, đã chạy với assertion không lỗi; hai script của HTML parse PASS. Có chín fenced blocks đóng đủ. Các bẫy gọi mạng và truy cập kho native trong harness ghi nhận **0 lần gọi**.

Kiểm tra bổ sung bao gồm bảo toàn quan sát cũ khi input sai hoặc thiếu consent, đọc mới trước ghi, số lần gọi cổng, reset hai checkbox, vòng đời handler và trường hợp giữ trang trong mô hình pagehide. Đây là bằng chứng hữu hạn cho phiên bản fixture, không phải chạy UI hoặc vòng đời trình duyệt thật. **Native browser, cookie engine, HTTP, privacy policy, quota, persistence, rendering, keyboard, AT và hiệu năng: NOT_TESTED.**

### 8.6. Kiểm chứng độc lập ở Phase 2

Đã chạy lại mã từ Markdown trên **Node v24.24.0**: **62 assertions công bố PASS**, **233 assertions kiểm tra lõi/biên độc lập PASS**, và **28 assertions DOM/event-shim PASS**. Cả bảy khối JavaScript, gồm đủ năm lời giải, thực thi không lỗi; 13 lệnh console.assert trong các snippet đều qua. Hai script HTML được biên dịch riêng. Toàn bộ chín fenced blocks gốc được giữ nguyên byte, nên bằng chứng độc lập áp dụng đúng mã người học nhận được.

Ma trận kiểm tra thêm phủ tên chính xác, thứ tự phát hiện trùng và decode, consent phải là boolean true, chặn thay bản hỏng khi chưa xác nhận, đọc mới trước ghi, lỗi trước/sau writer, hết hạn không tái tạo và dispose không còn chạm cổng. Shim kiểm tra hai checkbox được đặt lại, draft không bị ghi đè bởi observation, MATCHES khi accepted bằng 0, và tháo handler theo nhánh pagehide của mô hình. Bẫy truy cập ghi nhận **0 lần gọi mạng và 0 lần chạm cookie/storage native**; đây không phải đo hiệu năng hoặc kiểm chứng vòng đời trình duyệt.

Đối chiếu độc lập các nguồn sơ cấp ở cuối bài xác nhận ý nghĩa getter/setter, trạng thái dùng chung không khóa, giới hạn metadata, sự khác nhau giữa Secure và HttpOnly, phạm vi của SameSite và việc Set-Cookie bị lọc khỏi response frontend. Bản rfc6265bis đã mở vẫn ghi Internet-Draft/work in progress. **Native cookie engine, HTTP, privacy policy, persistence, rendering, keyboard và AT vẫn NOT_TESTED.**

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa theo hợp đồng bài này |
| --- | --- | --- |
| Ghi “đã lưu” ngay sau khi gọi writer | Nhầm không ném lỗi với một biên nhận | Đọc lại, dùng MATCHES/MISMATCH/UNVERIFIED |
| MATCHES được xem là lần ghi đã được nhận | Bản cũ có thể vốn đã khớp | Giữ tên quan sát, test accepted bằng 0 |
| Dùng includes để tìm tên | Khớp cả tên dài hơn | So chính xác phần tên trước dấu bằng đầu |
| Chọn cặp đầu khi trùng tên | Giả định chuỗi mang đủ metadata | Trả AMBIGUOUS, không đoán phạm vi |
| Decode nhiều lần | Cố “sửa” dữ liệu ngoài hợp đồng | Decode đúng một lần rồi validation enum |
| Thiếu dữ liệu tự ghi mặc định | Đồng nhất fallback với seed | Giữ mặc định trong RAM, attempts bằng 0 |
| Lỗi đọc bị gọi là MISSING | Catch mất nguyên nhân | UNAVAILABLE và chặn writer |
| Có Secure thì cho rằng JS không đọc được | Nhầm kênh truyền với API visibility | Tách Secure và HttpOnly trong giải thích |
| Path được xem như hàng rào bảo mật | Nhầm chọn đường dẫn với cách ly | Không đặt dữ liệu cần bảo vệ dựa trên Path |
| Thay thuộc tính cookie bằng chuỗi getter đã sửa | Nhầm setter với gán cả kho | Chuẩn bị đúng một lệnh cho dữ liệu sở hữu |
| Chuỗi xem trước được báo là cấu hình native đã áp dụng | Nối nhầm model với platform | Gắn nhãn RAM và NOT_TESTED rõ |
| Dò môi trường để cố lưu bằng mọi giá | Coi chính sách từ chối là lỗi cần vượt qua | Dùng fallback, tôn trọng xóa/từ chối, không theo dõi |

## Bài thực hành

Mỗi bài độc lập, chỉ dùng dữ liệu nhỏ trong RAM. Không thay cổng bằng `document.cookie`, không dùng dữ liệu tài khoản và không mở mạng. Làm phần đề trước rồi mở đáp án tương ứng.

### Bài 1. Một tên chính xác và một lần decode

Viết `checkNames()` trả một mảng bốn mã quan sát cho:

1. `lesson_density_extra=compact`.
2. `note=a=b; lesson_density=%63ompact`.
3. `lesson_density=%2563ompact`.
4. `lesson_density=compact; lesson_density=compact`.

Kết quả cần phân biệt thiếu, hợp lệ, ngoài hợp đồng và mơ hồ. Không sửa `inspect` cho dễ qua kiểm thử.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
function checkNames(api = cookieLesson) {
  const fixtures = [
    "lesson_density_extra=compact",
    "note=a=b; lesson_density=%63ompact",
    "lesson_density=%2563ompact",
    "lesson_density=compact; lesson_density=compact"
  ];
  const actual = fixtures.map(raw => api.inspect(raw).code);
  const expected = ["MISSING", "LOADED", "INVALID_VALUE", "AMBIGUOUS"];
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error("Sai phân loại tên/mã hóa/trùng");
  }
  return actual;
}
console.assert(checkNames().length === 4);
```

Trường hợp thứ hai không bị mất phần sau dấu bằng của `note`, và chỉ value của tên sở hữu được decode. Trường hợp thứ ba không được decode lần hai để trở thành compact. Trường hợp thứ tư vẫn mơ hồ dù hai value giống nhau.

</details>

### Bài 2. Tạo phản ví dụ cho nhãn “đã ghi thành công”

Dùng fixture ignored mới. Gửi comfortable với consent, chứng minh `MATCHES` nhưng accepted bằng 0. Sau đó gửi compact và chứng minh `MISMATCH`, displayed vẫn comfortable. Trả cả hai code để người khác tự đối chiếu.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
function proveObservation(api = cookieLesson) {
  const gate = api.makeGateway("ignored");
  const app = api.create(gate);
  const first = app.save({ value: "comfortable", consent: true });
  if (first.code !== "MATCHES" || gate.metrics().accepted !== 0) {
    throw new Error("Chưa tạo được phản ví dụ");
  }
  const second = app.save({ value: "compact", consent: true });
  if (second.code !== "MISMATCH" || second.displayed !== "comfortable") {
    throw new Error("Đã công bố nhầm yêu cầu thành quan sát");
  }
  if (gate.metrics().attempts !== 2 || gate.metrics().accepted !== 0) {
    throw new Error("Sai số lần gọi cổng");
  }
  return [first.code, second.code];
}
console.assert(proveObservation().join("/") === "MATCHES/MISMATCH");
```

Đây không phải tình huống cần tăng số lần retry. Cổng cố tình bỏ qua. Phản ví dụ chỉ chứng minh rằng nhãn thành công cần hẹp hơn điều ứng dụng mong muốn.

</details>

### Bài 3. Hai sự đồng ý khác nhau

Trên fixture invalid mới, chứng minh ba bước:

1. replace đúng nhưng consent sai: không gọi writer.
2. consent đúng nhưng replace sai: không gọi writer.
3. cả hai đúng: đúng một lần ghi và quan sát khớp.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
function proveConsent(api = cookieLesson) {
  const gate = api.makeGateway("invalid");
  const app = api.create(gate);
  const a = app.save({ value: "compact", consent: false, replace: true });
  if (a.code !== "NO_CONSENT" || gate.metrics().attempts !== 0) {
    throw new Error("Replace đã vượt consent");
  }
  const b = app.save({ value: "compact", consent: true, replace: false });
  if (b.code !== "NEED_REPLACE" || gate.metrics().attempts !== 0) {
    throw new Error("Đã thay bản sai khi chưa xác nhận");
  }
  const c = app.save({ value: "compact", consent: true, replace: true });
  if (c.code !== "MATCHES" || gate.metrics().attempts !== 1) {
    throw new Error("Sai lần thay thế được cho phép");
  }
  return [a.code, b.code, c.code];
}
console.assert(proveConsent().length === 3);
```

Replace ở bài chỉ áp dụng cho bản RAM mà gateway quản lý. Nó không là giấy phép dò hay thay cookie ở các phạm vi không được định danh trong một triển khai thật.

</details>

### Bài 4. Thời hạn và khả năng mất dữ liệu

Tạo gateway ready mới. Đọc lần đầu phải LOADED; tiến đúng 600.000 ms bằng phương thức có sẵn; đọc lại phải MISSING và attempts vẫn 0. Sau đó giải thích vì sao kết quả này không chứng minh thời điểm trình duyệt thật xóa cookie.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
function proveExpiry(api = cookieLesson) {
  const gate = api.makeGateway("ready");
  const app = api.create(gate);
  if (app.load().code !== "LOADED") throw new Error("Thiếu bản ban đầu");
  gate.advance();
  const later = app.load();
  if (later.code !== "MISSING" || gate.metrics().now !== 600_000) {
    throw new Error("Sai biên thời gian của fixture");
  }
  if (gate.metrics().attempts !== 0 || later.displayed !== api.DEFAULT) {
    throw new Error("Đã tự tái tạo hoặc dùng fallback sai");
  }
  return later.code;
}
console.assert(proveExpiry() === "MISSING");
```

Đồng hồ fixture là một số tăng đúng bước, không phải scheduler, chính sách lưu hoặc cơ chế khôi phục của UA. Điều test chứng minh là ứng dụng không tự ghi khi thấy thiếu sau biên đã định. Nó không phải phép đo môi trường.

</details>

### Bài 5. Không dùng kết quả load cũ để cho phép ghi

Tạo một gateway mới có lần read đầu trả compact, lần read tiếp ném lỗi, writer chỉ đếm số lần gọi. Load thành công rồi save với consent. Save phải quan sát lại, trả UNAVAILABLE và không gọi writer. Giữ input tổng hợp, không dùng cookie thật.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
function proveFreshRead(api = cookieLesson) {
  let reads = 0;
  let writes = 0;
  const app = api.create({
    read() {
      reads += 1;
      if (reads === 1) return api.NAME + "=compact";
      throw new Error("Cổng đổi sang không sẵn có");
    },
    write() { writes += 1; }
  });
  if (app.load().code !== "LOADED") throw new Error("Sai precondition");
  const saved = app.save({ value: "comfortable", consent: true });
  if (saved.code !== "UNAVAILABLE" || writes !== 0 || reads !== 2) {
    throw new Error("Đã dùng kết quả cũ hoặc chữa lỗi bằng ghi");
  }
  return saved.code;
}
console.assert(proveFreshRead() === "UNAVAILABLE");
```

Đọc lại trước ghi tránh một lớp stale decision trong ứng dụng này. Nó không tạo nguyên tử giữa hai thao tác. Đừng đổi câu giải thích thành “đã giải quyết race condition của cookie”.

</details>

## Câu hỏi tự kiểm tra

1. Nếu JavaScript đọc một chuỗi có `lesson_density=compact`, có thể suy nó có `Secure`, thời hạn 600 giây hoặc thuộc path nào không?
2. Vì sao cookie có `Secure` không đồng nghĩa dữ liệu được che khỏi JavaScript, còn `HttpOnly` không phải mã hóa giá trị?
3. Vì sao “không thấy tên” khác “cổng ném lỗi”, và cả hai vẫn không cho biết toàn bộ trạng thái phía HTTP?
4. Trong fixture ignored, vì sao cùng có MATCHES nhưng accepted bằng 0? UI nên viết thế nào?
5. Vì sao Path và port không thể được dùng như một ranh giới cách ly cookie tương đương origin của Web Storage?
6. Nếu quan sát sau ghi thất bại, vì sao không tự ghi ngược giá trị cũ? Một DOM shim có chứng minh thao tác cookie native đúng không?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Không. Chuỗi getter không mang đủ các thuộc tính đó. Lab biết chuỗi builder vì chính lab tạo nó, không phải vì parser khôi phục được metadata native.
2. Secure liên quan đến điều kiện kênh; HttpOnly hạn chế truy cập qua API không phải HTTP. Không thuộc tính nào biến enum giao diện thành một quyết định cấp quyền đáng tin của ứng dụng.
3. Không thấy tên là kết quả của một view; lỗi truy cập là không có được view. Cookie HttpOnly không nằm trong view JavaScript, nên không thể kết luận kho phía HTTP trống từ một getter hạn chế.
4. Giá trị cũ đã là comfortable; cổng bỏ qua lệnh nhưng đọc lại vẫn khớp. Nhãn phù hợp là “đọc lại khớp lựa chọn”, kèm giới hạn, không phải “đã lưu bền vững”.
5. Path hỗ trợ lựa chọn đường dẫn, còn mô hình cookie không cách ly đơn giản theo port. Thiết kế phạm vi phải theo cơ chế cookie, không sao chép giả định khóa origin của API khác.
6. Ghi có thể đã có tác động dù lần đọc sau lỗi; ghi ngược có thể phá một thay đổi hợp lệ. Shim chỉ kiểm hợp đồng DOM/logic được mô phỏng, không kiểm cookie engine, HTTP, rendering, keyboard hoặc AT.

</details>

## Checklist trước khi xuất bản

- [ ] Có lý do rõ ràng để dữ liệu nhỏ cần đi cùng tương tác HTTP; nếu không, cân nhắc cơ chế khác.
- [ ] Chỉ dữ liệu công khai không nhạy cảm nằm trong fixture; không có định danh theo dõi.
- [ ] Phân biệt draft, giá trị mặc định, dữ liệu đọc được và yêu cầu vừa gửi cho cổng.
- [ ] So tên chính xác, tách dấu bằng đầu tiên và decode đúng một lần theo hợp đồng.
- [ ] Có nhánh riêng cho thiếu, sai hình dạng, lỗi mã hóa, trùng và không đọc được.
- [ ] Load và preview không gọi writer; thiếu consent không bị lách bằng replace.
- [ ] Đọc lại trước thay bản sai/trùng; không tuyên bố thao tác đó là giao dịch nguyên tử.
- [ ] MATCHES không được diễn giải như accepted, bền vững hoặc đã gửi HTTP.
- [ ] Giải thích riêng Secure, HttpOnly, SameSite và thời hạn; không coi Path là ranh giới bảo mật.
- [ ] Không suy metadata native từ getter và không cố đọc Set-Cookie như header frontend thường.
- [ ] Không dò chế độ riêng tư, làm đầy quota, xóa rộng hoặc tái tạo dữ liệu người dùng đã từ chối.
- [ ] Báo rõ Node/shim/fixture đã kiểm gì và native browser/network/keyboard/AT còn NOT_TESTED.

## Tổng kết

Điểm khó của cookie trong một ứng dụng JavaScript thường không nằm ở ghép một chuỗi. Nó nằm ở việc chọn đúng vai trò, nhận ra phần thông tin mà API không cung cấp, và không biến mong muốn lưu thành lời khẳng định đã lưu.

Bài mẫu cố ý chỉ quản lý một enum công khai qua cổng RAM nhỏ. Các ca thiếu, trùng, hỏng, từ chối và lỗi đều giữ một đường dùng mặc định; thao tác thay đổi cần xác nhận; đọc lại chỉ được gọi là quan sát. Những giới hạn đó giúp code dễ kiểm chứng hơn và giúp UI tôn trọng quyền kiểm soát dữ liệu của người dùng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được đối chiếu ngày **17/12/2026**; nội dung bài dùng diễn giải và mô hình riêng, không sao chép thuật toán triển khai cookie. Internet-Draft và Living Standard có thể thay đổi.

1. [RFC 6265: HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): tài liệu đã xuất bản về cơ chế cookie, thuộc tính và giới hạn mô hình.
2. [HTTPWG: rfc6265bis, work in progress](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html): Internet-Draft hiện hành, dùng để đối chiếu các khái niệm cập nhật như SameSite; không gọi là RFC đã phát hành.
3. [WHATWG HTML: document.cookie](https://html.spec.whatwg.org/multipage/dom.html#dom-document-cookie): getter/setter, ngữ cảnh không áp dụng, lỗi opaque origin và trạng thái dùng chung đồng bộ.
4. [WHATWG Fetch: forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): giới hạn đối với Set-Cookie ở phía JavaScript frontend.
5. [WHATWG Cookie Store API](https://cookiestore.spec.whatwg.org/): mô hình API cookie bất đồng bộ, không phải bằng chứng hỗ trợ của mọi trình duyệt.
6. [WHATWG HTML: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html): đối chiếu vai trò lưu phía trình duyệt với cookie tham gia HTTP.
7. [ECMAScript: URI handling functions](https://tc39.es/ecma262/multipage/global-object.html#sec-uri-handling-functions): quy tắc encode/decode của JavaScript; không phải mã hóa bảo mật.
