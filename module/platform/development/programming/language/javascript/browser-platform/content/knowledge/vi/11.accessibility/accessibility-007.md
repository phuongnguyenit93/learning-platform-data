# Thông báo cập nhật động bằng live region

> **Trọng tâm bài học:** Thiết kế câu thông báo ngắn, có ngữ cảnh và một live region ổn định để người dùng nhận biết cập nhật mà không bị lấy tiêu điểm. **Nguyên tắc cốt lõi:** Tách dữ liệu hiển thị khỏi thông báo, chỉ cho lượt xử lý hiện hành công bố kết quả và kiểm chứng lời thông báo bằng công nghệ hỗ trợ thật thay vì suy từ DOM.

Một trang có thể thay đổi đúng dữ liệu nhưng vẫn làm người dùng mất dấu. Người nhìn màn hình nhận thấy dòng “Có 3 bài phù hợp” vừa xuất hiện; người đang nghe trình đọc màn hình có thể tiếp tục nghe ở ô tìm kiếm và không biết hành động đã hoàn tất. Chuyển tiêu điểm đến mọi thay đổi không phải cách giải quyết tốt: việc đó làm đứt mạch nhập liệu, điều hướng và đọc.

Live region là một vùng nội dung có thông tin ngữ nghĩa để công nghệ hỗ trợ có thể nhận biết các cập nhật. Bài học này tập trung vào thông báo kết quả, trạng thái chờ và cập nhật nền trong ứng dụng JavaScript ở trình duyệt. Ta xây dựng một bộ lọc bài học chạy hoàn toàn ngoại tuyến, phân biệt phần dữ liệu cần xem lại với câu thông báo ngắn, và xử lý cả trường hợp nhiều lượt cập nhật chồng nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện cập nhật nào cần thông báo mà không lấy tiêu điểm.
- Chọn giữa `role="status"`, `role="alert"`, `role="log"` và `aria-live` phù hợp.
- Giải thích vai trò riêng của `aria-atomic`, `aria-relevant` và `aria-busy`.
- Giữ vùng thông báo ổn định trong DOM và viết thông điệp có đủ ngữ cảnh.
- Ngăn kết quả cũ ghi đè trạng thái mới trong một luồng xử lý bất đồng bộ.
- Lập ca kiểm tra riêng cho DOM, bàn phím và thông báo thực tế của trình đọc màn hình.

## 1. Tách ba việc: xử lý, hiển thị và thông báo

Giả sử người học chọn chủ đề “Biểu mẫu”, rồi bấm **Lọc bài**. Ứng dụng có ba trách nhiệm khác nhau:

1. Tính danh sách phù hợp với điều kiện tại thời điểm bấm.
2. Hiển thị danh sách để người dùng có thể đọc và tương tác sau đó.
3. Cho biết lượt lọc đã xong và trả về bao nhiêu bài, ngay cả khi tiêu điểm không đi vào danh sách.

Danh sách gồm nhiều tiêu đề không nhất thiết là một thông báo. Dòng “Đã tìm thấy 2 bài thuộc chủ đề Biểu mẫu” mới là phần tóm tắt trạng thái thích hợp trong tình huống này. WCAG 2.2 SC 4.1.3 quan tâm đến các thông điệp trạng thái có thể được công nghệ hỗ trợ xác định mà không cần nhận tiêu điểm; tiêu chí không yêu cầu biến mọi nội dung mới thành một lời đọc tự động. Xem [WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Điều này dẫn đến một cách tổ chức rõ ràng:

| Phần giao diện | Nhiệm vụ | Có tự động nhận focus không? |
| --- | --- | --- |
| Biểu mẫu lọc | Nhận điều kiện của người dùng | Chỉ theo thao tác điều hướng bình thường |
| Danh sách kết quả | Chứa nội dung để đọc lại | Không trong ví dụ này |
| Vùng thông báo | Tóm tắt chờ, kết quả, hủy hoặc lỗi xử lý | Không |
| Hướng dẫn tĩnh | Giải thích dữ liệu minh họa và cách dùng | Không |

Không được dùng việc có một dòng trạng thái để thay thế nhãn của ô nhập, cấu trúc tiêu đề, danh sách có ngữ nghĩa hoặc thông báo lỗi gắn với trường. Live region bổ sung một kênh nhận biết thay đổi; nó không tự sửa những thành phần còn thiếu đó.

### 1.1 DOM đổi không đồng nghĩa người dùng đã nghe

Có thể hình dung luồng như sau:

- JavaScript cập nhật DOM.
- Trình duyệt cập nhật phần biểu diễn khả năng tiếp cận và các sự kiện liên quan.
- Công nghệ hỗ trợ xử lý chúng theo môi trường, cài đặt và hoạt động hiện tại.
- Người dùng có thể nghe, đọc bằng thiết bị chữ nổi hoặc nhận cách trình bày khác.

Ứng dụng web thông thường không nhận một biên nhận “câu này đã được người dùng nghe xong”. Vì vậy, đừng viết logic nghiệp vụ kiểu chờ trình đọc màn hình đọc xong mới cho phép tiếp tục. Đừng dùng khoảng chờ cố định để tuyên bố âm thanh chắc chắn đã được phát.

Trong kiểm thử, `element.textContent` đúng chỉ xác nhận dữ liệu trong DOM. Một đối tượng giả lập DOM cũng không có hàng đợi lời đọc của trình đọc màn hình. Phần sau sẽ tách rõ các lớp bằng chứng.

## 2. Quyết định điều gì đáng được thông báo

Trước khi thêm thuộc tính, hãy viết câu người dùng cần biết sau thay đổi. Nếu không viết được một câu hữu ích, có thể bạn đang đánh dấu cả một vùng quá rộng.

Ví dụ các quyết định trong một trang học tập:

| Sự kiện | Câu có ích | Cách tiếp cận trong bài |
| --- | --- | --- |
| Bấm lọc và nhận kết quả | “Đã tìm thấy 2 bài thuộc chủ đề DOM.” | `status` |
| Lượt xử lý còn chờ | “Đang lọc bài thuộc chủ đề DOM.” | `status`, nếu thời gian chờ đủ đáng chú ý |
| Lượt lọc không thành công | “Không thể hoàn tất lượt lọc. Kết quả trước vẫn được giữ.” | `status` cho lỗi có thể thử lại, không khẩn cấp trong demo |
| Mỗi ký tự vừa nhập | Thường không cần nhắc lại ký tự | Để ô nhập và công nghệ hỗ trợ thực hiện chức năng sẵn có |
| Danh sách dài được vẽ lại | Không cần đọc toàn bộ tất cả tiêu đề | Tóm tắt số lượng, giữ danh sách để điều hướng |
| Lịch sử sự kiện mới ở cuối | Một sự kiện mới có ý nghĩa trong chuỗi | Cân nhắc `log` trong một thiết kế riêng |
| Cảnh báo thật sự cần chú ý ngay | Câu ngắn chỉ rõ vấn đề và việc cần làm | Cân nhắc `alert`; không dùng chỉ vì muốn “chắc chắn đọc” |
| Mở hộp thoại yêu cầu quyết định | Cần tương tác, không chỉ nghe thông tin | Dùng mẫu hộp thoại và quản lý focus, không giải quyết bằng live region đơn thuần |

Mức ưu tiên là quyết định theo hậu quả và hoàn cảnh, không theo màu sắc. Chữ đỏ không tự động biến nội dung thành một `alert`. Một lỗi tải dữ liệu phụ có thể không cần ngắt người đang đọc; một thông tin ảnh hưởng ngay đến thao tác hiện tại có thể cần mức ưu tiên cao hơn.

Cũng cần xét tần suất. Nếu trang phát ra một câu sau mỗi phím gõ, người dùng có thể phải nghe hàng loạt kết quả đã lỗi thời. Hãy thông báo tại ranh giới có ý nghĩa: sau thao tác chủ động, sau một khoảng ngừng nhập đã được thiết kế cẩn thận, hoặc khi có kết quả cuối cùng. Demo dùng nút **Lọc bài** để ranh giới đó dễ quan sát.

## 3. Bắt đầu bằng một vùng status ổn định

Đây là mẫu nền tảng cho một thông báo thông thường:

```html
<p id="lesson-status" role="status" aria-atomic="true"></p>
```

Khi một hành động hoàn tất, cập nhật nội dung của chính phần tử đó:

```javascript
const lessonStatus = document.querySelector("#lesson-status");

function showLessonStatus(message) {
  if (lessonStatus.textContent === message) return;
  lessonStatus.textContent = message;
}
```

Phần tử đã có trong tài liệu trước khi hành động tạo thông báo diễn ra. Ta không dựng một phần tử mới chứa sẵn câu trạng thái rồi kỳ vọng mọi môi trường đều đọc nó giống nhau.

Theo kỹ thuật [WAI ARIA22](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22), `status` có mức live ngầm định là `polite` và tính atomic ngầm định là `true`. Bài viết vẫn ghi rõ `aria-atomic="true"` để thể hiện ý định đọc cả câu và theo lưu ý tương thích của kỹ thuật này. Không cần thêm `tabindex` hoặc gọi `focus()` chỉ để phát thông báo.

### 3.1 Giữ phần tử, thay nội dung

Một nguyên tắc hữu ích là để “địa chỉ” vùng thông báo ổn định trong suốt vòng đời màn hình:

```javascript
// Giữ container đã khai báo trong HTML.
lessonStatus.textContent = "Đã cập nhật danh sách bài.";
```

Đừng dùng vùng đó làm đầu ra của một hàm dựng lại toàn bộ ứng dụng bằng `innerHTML`. Với thành phần có vòng đời, hãy đặt nó ở lớp không bị tháo rồi lắp lại sau mỗi lần lọc. Khi cần có một màn hình mới thật sự, quản lý việc khởi tạo vùng thông báo theo vòng đời màn hình, không tạo vô hạn các announcer ẩn.

### 3.2 Không dựa vào nội dung ban đầu để thông báo sự kiện

Đoạn HTML có sẵn “Đã lưu xong” ngay khi trang tải không chứng minh có một lần lưu vừa thành công. Đặt trạng thái ban đầu trung thực dưới dạng hướng dẫn tĩnh, rồi chỉ viết thông báo động khi sự kiện tương ứng xảy ra.

Có những xử lý đặc biệt và khác biệt triển khai đối với cảnh báo. Đừng lấy quan sát một `alert` đọc được khi chèn động làm quy tắc cho mọi vai trò. [MDN: ARIA live regions](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions) khuyến nghị thiết lập vùng trước rồi mới thay nội dung. Nếu bắt buộc tạo vùng bằng JavaScript, cần tách việc tạo và việc cập nhật thành các thời điểm thích hợp, sau đó kiểm tra trên tổ hợp trình duyệt/công nghệ hỗ trợ mục tiêu. `setTimeout` không phải chứng nhận tương thích.

## 4. Chọn mức live và vai trò theo ý nghĩa

### 4.1 Polite, assertive và off

- `polite`: dành cho cập nhật có ích nhưng không cần chen ngay vào hoạt động hiện tại.
- `assertive`: mức ưu tiên cao, có thể gây gián đoạn lời đọc. Chỉ chọn khi có lý do thực sự về mức khẩn cấp.
- `off`: không phải công tắc “ẩn khỏi mọi công nghệ hỗ trợ”. Các thay đổi khi tiêu điểm ở trong vùng vẫn có thể được trình bày.

Các giá trị thể hiện ý định cho công nghệ hỗ trợ, không cho phép ứng dụng điều khiển chính xác giây nào người dùng nghe được câu nào. Xem [WAI-ARIA 1.2: aria-live](https://www.w3.org/TR/wai-aria-1.2/#aria-live).

Một trang có thể cần nhiều vùng với trách nhiệm khác nhau, nhưng không nên để chúng cùng công bố một sự kiện. Nếu bộ lọc có một status riêng, đừng đồng thời đánh dấu cả `main` là `aria-live="polite"`; khi đó danh sách, tiêu đề và thông báo có thể trở thành nhiều nguồn cập nhật chồng nhau.

### 4.2 Status không phải alert

`status` thích hợp với những câu tư vấn hoặc thông báo thông thường. `alert` dùng cho thông điệp quan trọng hơn; nó không phải một hộp thoại, không tự có nút xác nhận, và không tự quản lý tiêu điểm.

Nếu chọn cảnh báo, một mẫu tối thiểu là:

```html
<div id="important-message" role="alert"></div>
```

Cập nhật khi có sự kiện đáng cảnh báo, không dùng làm phần trang trí để mong mọi thứ đều được đọc:

```javascript
const importantMessage = document.querySelector("#important-message");

function presentImportantMessage(message) {
  importantMessage.textContent = message;
}
```

Đoạn này chỉ minh họa cơ chế, không đặt ra một sự kiện cảnh báo giả trong demo bộ lọc. Trước khi áp dụng vào sản phẩm, phải xác định đúng điều kiện và tần suất. Không đồng thời gắn cùng một thông điệp vào cả status và alert.

[WAI APG: Alert Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/alert/) phân biệt cảnh báo không làm đổi focus với mẫu alert dialog cần tương tác, đồng thời lưu ý tác hại của cảnh báo xuất hiện quá thường xuyên hoặc biến mất quá nhanh. Vì thế, việc “thêm role alert cho tất cả lỗi” không phải một chính sách tốt.

### 4.3 Log dành cho chuỗi, không phải câu trạng thái cuối

Một lịch sử bổ sung mục mới ở cuối theo trình tự có ý nghĩa có thể phù hợp với `role="log"`. Một dòng duy nhất bị thay từ “Đang lọc” sang “Có 4 bài” không phải lịch sử như vậy.

Trong bài, ta dùng status cho bộ lọc. Phần mở rộng về log phía dưới là một thiết kế thay thế cho màn hình nhật ký; không gắn thêm log vào cùng một sự kiện nếu chỉ tạo ra lời đọc trùng lặp.

## 5. Ba thuộc tính dễ bị nhầm lẫn

Các thuộc tính này giải quyết ba câu hỏi khác nhau. Không thuộc tính nào thay thế kiểm soát bất đồng bộ trong JavaScript.

| Thuộc tính | Câu hỏi thiết kế | Cách áp dụng |
| --- | --- | --- |
| `aria-atomic` | Khi có thay đổi, cần trình bày cả vùng hay phần thay đổi? | Với một câu kết quả ngắn, dùng `true` để giữ ngữ cảnh |
| `aria-relevant` | Loại thay đổi nào có ý nghĩa để thông báo? | Mặc định liên quan đến nội dung thêm và văn bản; chỉ mở rộng khi có lý do |
| `aria-busy` | Vùng này đang trong một đợt cập nhật chưa hoàn chỉnh? | Đặt đúng thời điểm, trả về `false` khi đợt hiện tại kết thúc |

Định nghĩa chuẩn nằm ở [WAI-ARIA 1.2: aria-atomic](https://www.w3.org/TR/wai-aria-1.2/#aria-atomic), [aria-relevant](https://www.w3.org/TR/wai-aria-1.2/#aria-relevant) và [aria-busy](https://www.w3.org/TR/wai-aria-1.2/#aria-busy).

### 5.1 Atomic: giữ câu đủ nghĩa

Giả sử HTML hiển thị “Kết quả phù hợp: 4 bài”, nhưng JavaScript chỉ thay nút văn bản chứa số. Nếu người dùng chỉ nhận được “4”, họ phải tự nhớ con số nói về điều gì. Đặt atomic cho một vùng ngắn giúp thể hiện ý định trình bày cả thông điệp.

Không đặt atomic cho cả màn hình có nhiều đoạn văn, bảng và danh sách rồi mong người dùng chỉ nghe một câu. Hãy thu nhỏ vùng phát thông báo trước khi điều chỉnh thuộc tính.

### 5.2 Relevant: đừng thông báo việc dọn rác như một sự kiện

Trong nhật ký có giới hạn số mục, việc bỏ các dòng cũ để giảm kích thước DOM thường chỉ là công việc bảo trì. Người dùng không nhất thiết cần nghe tên từng dòng bị bỏ. Ngược lại, trong một danh sách thành viên trực tuyến, việc một thành viên rời đi có thể mang ý nghĩa thực.

Vì thế, đừng đặt `aria-relevant="all"` như một thiết lập “đầy đủ nhất”. Hãy xác định nội dung thêm, văn bản thay đổi hoặc mục bị xóa có ý nghĩa gì với công việc của người dùng. Thiết kế một câu mới như “Danh sách thành viên vừa được cập nhật” cũng có thể dễ hiểu hơn việc dựa vào lời đọc của các nút bị xóa.

### 5.3 Busy: không phải khóa và không phải thanh tiến độ

`aria-busy="true"` mô tả trạng thái cập nhật của vùng. Nó không:

- Khóa nút bấm.
- Hủy timer hoặc yêu cầu dữ liệu.
- Ngăn phản hồi cũ ghi đè phản hồi mới.
- Tự sinh dòng “Đang xử lý”.
- Tự biến phần tử thành một thanh tiến độ.

Công nghệ hỗ trợ có thể trì hoãn việc trình bày các thay đổi trong vùng busy. Nếu dòng “Đang xử lý” nằm ngay trong một tổ tiên bị đánh dấu busy, thiết kế đó có thể không đạt ý định thông báo sớm. Demo đặt vùng status **ngoài** khu vực kết quả được đánh dấu busy để hai trách nhiệm không vướng nhau.

Nếu cập nhật nhiều phần của một vùng live, có thể đánh dấu busy trước đợt thay đổi và bỏ busy sau cùng. Tuy nhiên, ứng dụng vẫn cần xử lý ngoại lệ và sở hữu đúng đợt cập nhật. Một nhánh `finally` của lượt cũ không được xóa busy của lượt mới.

## 6. Ví dụ hoàn chỉnh: lọc bài học ngoại tuyến

### 6.1 Yêu cầu và giới hạn

Trang sau có sáu bài giả lập. Người dùng nhập một cụm từ, chọn chủ đề, rồi bấm **Lọc bài**. Tìm kiếm phân biệt dấu tiếng Việt nhưng không phân biệt chữ hoa/thường; gõ “bieu mau” không được quảng cáo là tương đương “biểu mẫu”.

Dữ liệu chỉ có trong mã của trang. Độ trễ và lỗi đều được mô phỏng bằng timer cục bộ, không có Fetch, không đăng nhập, không lưu trữ và không gửi dữ liệu đi đâu.

Yêu cầu của luồng:

1. Khi bắt đầu, danh sách ban đầu hiện đủ sáu bài nhưng không phát lời báo thành công giả.
2. Khi lọc, trạng thái chờ có câu ngắn và khu vực kết quả được đánh dấu busy.
3. Khi hoàn tất, chỉ lượt đang hiện hành được thay danh sách và thông báo kết quả.
4. Khi thất bại, danh sách cũ còn nguyên và có thông báo có thể thử lại.
5. Khi hủy hoặc đặt lại, kết quả từ timer cũ không quay lại ghi đè.
6. Không gọi `focus()`; người dùng tự điều hướng bằng các điều khiển gốc của HTML.

Chép toàn bộ khối dưới vào một tệp HTML rồi mở bằng trình duyệt. Đây là mẫu để tự kiểm tra; sự có mặt của mã không có nghĩa lời đọc đã được kiểm chứng trên trình đọc màn hình cụ thể.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lọc bài học: minh họa live region</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.6;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #18202a;
      background: #fff;
    }
    label { display: block; margin-top: 1rem; font-weight: 600; }
    input[type="search"], select {
      box-sizing: border-box;
      width: 100%;
      max-width: 32rem;
      padding: .55rem;
      font: inherit;
    }
    button { padding: .55rem .8rem; font: inherit; }
    .actions { display: flex; flex-wrap: wrap; gap: .6rem; margin: 1rem 0; }
    .check-label { font-weight: 400; }
    :focus-visible { outline: 3px solid #174b9a; outline-offset: 3px; }
    #filter-status {
      min-height: 1.8em;
      padding: .5rem;
      border-left: .3rem solid #174b9a;
    }
    #results { border: 1px solid #707986; padding: 1rem; }
    #results[aria-busy="true"] { border-style: dashed; }
    small { display: block; }
  </style>
</head>
<body>
  <main>
    <h1>Lọc bài học minh họa</h1>
    <p>
      Dữ liệu cố định, xử lý ngoại tuyến.
      Không có hành động ghi danh hay cập nhật khóa học thật.
    </p>

    <form id="filter-form" aria-labelledby="filter-heading">
      <h2 id="filter-heading">Điều kiện lọc</h2>

      <label for="query">Cụm từ trong tiêu đề</label>
      <input id="query" name="query" type="search"
             aria-describedby="query-help">
      <small id="query-help">
        Có phân biệt dấu tiếng Việt. Để trống để không lọc theo tiêu đề.
      </small>

      <label for="topic">Chủ đề</label>
      <select id="topic" name="topic">
        <option value="all">Tất cả chủ đề</option>
        <option value="dom">DOM</option>
        <option value="forms">Biểu mẫu</option>
        <option value="accessibility">Khả năng tiếp cận</option>
      </select>

      <label class="check-label">
        <input id="simulate-error" type="checkbox">
        Mô phỏng lỗi xử lý cục bộ khi ô này được chọn
      </label>

      <div class="actions">
        <button type="submit">Lọc bài</button>
        <button id="cancel" type="button">Hủy lượt lọc</button>
        <button id="reset" type="button">Đặt lại bộ lọc</button>
      </div>
    </form>

    <p id="filter-status" role="status" aria-atomic="true"></p>

    <section id="results" aria-labelledby="results-heading"
             aria-busy="false">
      <h2 id="results-heading">Kết quả bài học</h2>
      <p id="result-context"></p>
      <ul id="result-list"></ul>
    </section>

    <noscript>
      <p>Ví dụ này cần JavaScript để tạo danh sách và thực hiện bộ lọc.</p>
    </noscript>
  </main>

  <script>
    "use strict";

    const lessons = Object.freeze([
      { title: "Tìm phần tử trong DOM", topic: "dom" },
      { title: "Tạo nút văn bản trong DOM", topic: "dom" },
      { title: "Đọc dữ liệu biểu mẫu", topic: "forms" },
      { title: "Thông báo lỗi biểu mẫu", topic: "forms" },
      { title: "Quản lý tiêu điểm", topic: "accessibility" },
      { title: "Thông báo cập nhật động", topic: "accessibility" }
    ]);

    const topicNames = Object.freeze({
      all: "tất cả chủ đề",
      dom: "chủ đề DOM",
      forms: "chủ đề Biểu mẫu",
      accessibility: "chủ đề Khả năng tiếp cận"
    });

    const form = document.querySelector("#filter-form");
    const queryInput = document.querySelector("#query");
    const topicSelect = document.querySelector("#topic");
    const errorCheckbox = document.querySelector("#simulate-error");
    const statusNode = document.querySelector("#filter-status");
    const results = document.querySelector("#results");
    const resultContext = document.querySelector("#result-context");
    const resultList = document.querySelector("#result-list");
    const cancelButton = document.querySelector("#cancel");
    const resetButton = document.querySelector("#reset");

    let revision = 0;
    let pending = false;

    function setMessage(message) {
      if (statusNode.textContent === message) return;
      statusNode.textContent = message;
    }

    function readCriteria() {
      return {
        query: queryInput.value.trim().replace(/\s+/gu, " "),
        topic: topicSelect.value,
        fail: errorCheckbox.checked
      };
    }

    function describeCriteria(criteria) {
      const topicText = topicNames[criteria.topic];
      if (!criteria.query) return topicText;
      return 'cụm “' + criteria.query + '”, ' + topicText;
    }

    function renderRows(rows, description) {
      const fragment = document.createDocumentFragment();

      if (rows.length === 0) {
        const item = document.createElement("li");
        item.textContent = "Không có bài phù hợp với điều kiện này.";
        fragment.append(item);
      } else {
        for (const lesson of rows) {
          const item = document.createElement("li");
          item.textContent = lesson.title;
          fragment.append(item);
        }
      }

      resultList.replaceChildren(fragment);
      resultContext.textContent =
        "Điều kiện của danh sách đang hiển thị: " + description + ".";
    }

    function filterLocally(criteria) {
      // Chỉ là timer cục bộ. Không có yêu cầu mạng ở đây.
      const delay = criteria.query.length % 2 === 0 ? 900 : 1500;

      return new Promise((resolve, reject) => {
        window.setTimeout(() => {
          if (criteria.fail) {
            reject(new Error("DEMO_FILTER_FAILURE"));
            return;
          }

          const query = criteria.query.toLocaleLowerCase("vi");
          const rows = lessons.filter((lesson) => {
            const matchesTopic =
              criteria.topic === "all" || lesson.topic === criteria.topic;
            const matchesTitle =
              lesson.title.toLocaleLowerCase("vi").includes(query);
            return matchesTopic && matchesTitle;
          });

          resolve(rows);
        }, delay);
      });
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();

      const criteria = readCriteria();
      const description = describeCriteria(criteria);
      const myRevision = ++revision;

      pending = true;
      results.setAttribute("aria-busy", "true");
      setMessage("Đang lọc bài cho " + description + ".");

      try {
        const rows = await filterLocally(criteria);

        if (myRevision !== revision) return;

        renderRows(rows, description);
        setMessage(
          "Đã tìm thấy " + rows.length + " bài phù hợp với " +
          description + ". Danh sách kết quả ở bên dưới."
        );
      } catch {
        if (myRevision !== revision) return;

        setMessage(
          "Không thể hoàn tất lượt lọc cho " + description +
          ". Danh sách trước vẫn được giữ. Bạn có thể thử lại."
        );
      } finally {
        // Lượt cũ không được kết thúc trạng thái chờ của lượt mới.
        if (myRevision === revision) {
          pending = false;
          results.setAttribute("aria-busy", "false");
        }
      }
    });

    cancelButton.addEventListener("click", () => {
      if (!pending) {
        setMessage("Không có lượt lọc đang chạy.");
        return;
      }

      revision += 1;
      pending = false;
      results.setAttribute("aria-busy", "false");
      setMessage(
        "Đã hủy lượt lọc minh họa. Danh sách trước vẫn được giữ."
      );
    });

    resetButton.addEventListener("click", () => {
      revision += 1;
      pending = false;
      queryInput.value = "";
      topicSelect.value = "all";
      errorCheckbox.checked = false;

      renderRows(lessons, "tất cả chủ đề");
      results.setAttribute("aria-busy", "false");
      setMessage("Đã đặt lại bộ lọc. Đang hiển thị đủ 6 bài minh họa.");
    });

    // Nội dung ban đầu là dữ liệu để đọc, không phải sự kiện vừa hoàn tất.
    renderRows(lessons, "tất cả chủ đề");
  </script>
</body>
</html>
```

### 6.2 Vì sao không đánh dấu danh sách là live?

Danh sách là nội dung để người dùng khám phá theo nhu cầu. Câu trạng thái đã đưa ra số lượng và điều kiện. Nếu cả danh sách cũng là live, cùng một lượt lọc có thể tạo ra nhiều đoạn thông tin và lặp lại điều đã biết.

Điều này không cấm mọi danh sách cập nhật dùng live region. Nó chỉ là quyết định cho màn hình cụ thể: một danh sách kết quả có thể được thay toàn bộ và một câu tóm tắt đủ để báo việc hoàn tất. Người dùng vẫn điều hướng đến tiêu đề “Kết quả bài học” và đọc các mục theo ngữ nghĩa HTML.

Mục “Không có bài phù hợp” là phần giải thích nhìn thấy trong danh sách, không được tính thành một kết quả. Thông điệp dùng `rows.length`, nên trường hợp không có bài vẫn báo số 0.

### 6.3 Vì sao thông báo chứa điều kiện?

Hai lượt tìm khác nhau có thể cùng trả về hai bài. Nếu cả hai chỉ ghi “2 bài”, người dùng khó biết câu đó thuộc điều kiện nào. Demo chụp giá trị đầu vào lúc submit và đưa mô tả đó vào cả ngữ cảnh danh sách lẫn thông báo.

Ví dụ, người dùng chọn DOM và bấm lọc, sau đó đổi select sang Biểu mẫu nhưng chưa bấm lần nữa. Kết quả hoàn tất vẫn thuộc chủ đề DOM, vì đó là điều kiện của hành động đã được yêu cầu. Dòng ngữ cảnh không giả vờ rằng danh sách đã áp dụng lựa chọn chưa gửi.

Đây là một quyết định giao diện có chủ ý. Một sản phẩm có thể chọn hủy lượt đang chờ ngay khi đầu vào đổi, nhưng phải thiết kế điều đó nhất quán. Không được âm thầm dùng giá trị mới cho câu thông báo trong khi dữ liệu được tính bằng giá trị cũ.

### 6.4 Vì sao không disable các nút trong lúc chờ?

Ví dụ cho phép gửi một lượt mới, hủy hoặc đặt lại để người học quan sát quyền sở hữu lượt xử lý. Vì không disable điều khiển đang có focus và không thay thế form, thao tác không chủ động đẩy người dùng sang vị trí khác.

Không có nghĩa mọi ứng dụng phải cho submit song song. Nếu hành động thực có chi phí hoặc tác dụng phụ, chính sách phải khác. Bộ lọc ở đây chỉ đọc dữ liệu giả lập, nên cho phép nhiều lượt là an toàn và có ích cho việc học.

Bản thân `aria-busy` không làm thay quyết định đó. Muốn vô hiệu hóa điều khiển gốc, dùng khả năng HTML thích hợp và xem xét ảnh hưởng đến focus; muốn giữ điều khiển có thể focus nhưng không hoạt động, cần xử lý cả ngữ nghĩa lẫn sự kiện. Đó là một thiết kế khác, không được giả định chỉ từ thuộc tính busy.

## 7. Đọc luồng bất đồng bộ bằng bất biến

Một bất biến là điều phải luôn đúng qua các nhánh, không chỉ khi chạy theo thứ tự thuận lợi.

Sơ đồ sau mô tả quyền cập nhật của ứng dụng, không mô phỏng hàng đợi lời đọc của công nghệ hỗ trợ:

```mermaid
flowchart TD
  A["Submit và chụp điều kiện"] --> B["Tăng revision, đánh dấu busy và báo đang lọc"]
  B --> C["Chờ xử lý cục bộ"]
  C --> D{"Lượt này còn hiện hành?"}
  D -->|Không| E["Bỏ mọi cập nhật từ lượt cũ"]
  D -->|Có| F{"Xử lý thành công?"}
  F -->|Có| G["Hiển thị danh sách và câu số lượng có ngữ cảnh"]
  F -->|Không| H["Giữ danh sách cũ và báo lỗi có thể thử lại"]
  G --> I["Chỉ lượt hiện hành được bỏ busy"]
  H --> I
  J["Hủy hoặc đặt lại"] --> K["Tăng revision để thu hồi quyền lượt cũ"]
  K --> L["Bỏ busy và cập nhật trạng thái đúng hành động"]
  K --> D
```

### 7.1 Chỉ lượt hiện hành được công bố kết quả

Mỗi submit tăng `revision` và chụp nó vào `myRevision`. Sau `await`, mã kiểm tra:

```javascript
if (myRevision !== revision) return;
```

Nếu người dùng đã gửi lượt khác, hủy hoặc đặt lại, số phiên bản chung đã đổi. Kết quả cũ không còn quyền cập nhật danh sách hay thông báo.

Ví dụ diễn tiến:

| Mốc | Sự kiện | Phiên bản | Hệ quả |
| --- | --- | --- | --- |
| A | Gửi lượt lọc thứ nhất | `revision = 1` | Lượt A giữ số 1 |
| B | Gửi lượt lọc thứ hai trước khi A xong | `revision = 2` | Lượt B giữ số 2 |
| C | A hoàn tất | 1 khác 2 | A bỏ qua kết quả |
| D | B hoàn tất | 2 bằng 2 | B được công bố |
| E | `finally` của B chạy | 2 bằng 2 | B bỏ trạng thái busy |

Thứ tự hoàn tất có thể đảo: nếu B về trước A, B vẫn thắng; khi A về sau, nó vẫn bị bỏ qua. Thuộc tính ARIA không làm được việc kiểm soát này; đó là trách nhiệm của mã ứng dụng.

### 7.2 Nhánh kết thúc cũng phải kiểm tra quyền sở hữu

Một lỗi phổ biến là chỉ bảo vệ `renderRows`, nhưng viết vô điều kiện:

```text
// Trích nhánh kết thúc sai; không phải một chương trình độc lập.
finally {
  results.setAttribute("aria-busy", "false");
}
```

Khi đó, lượt A cũ kết thúc có thể làm vùng kết quả báo “không bận” trong khi lượt B hiện hành còn đang xử lý. Demo kiểm tra phiên bản trong `finally` để tránh sự bất nhất này.

Tương tự, một thông báo lỗi của lượt đã bị thay thế không được chen vào sau thông báo thành công của lượt mới. Nhánh `catch` cũng có kiểm tra, không chỉ nhánh thành công.

### 7.3 Hủy trong demo là bỏ quyền công bố

Nút hủy tăng phiên bản để mọi callback cũ không còn được áp dụng. Timer đã đặt vẫn có thể chạy đến cuối; ta không khẳng định nó đã bị dừng ở cấp tài nguyên.

Phân biệt hai ý nghĩa:

- **Hủy ở lớp giao diện:** không áp dụng kết quả cũ.
- **Dừng công việc nền:** thực sự hủy timer, yêu cầu mạng hoặc công việc của worker khi API và kiến trúc cho phép.

Ví dụ chỉ bảo đảm ý nghĩa thứ nhất. Khi tích hợp Fetch hay Web Workers, cơ chế hủy tài nguyên cần được thiết kế thêm, nhưng kiểm tra kết quả còn hợp lệ thường vẫn hữu ích. Một thông báo không nên khẳng định đã hủy tác dụng trên máy chủ chỉ vì giao diện bỏ qua phản hồi.

### 7.4 Lỗi phải để lại trạng thái có thể hiểu

Nếu chọn ô mô phỏng lỗi, lượt hiện hành sẽ đi vào `catch`. Danh sách cũ chưa bị xóa ở đầu lượt, nên vẫn có nội dung để đọc; dòng ngữ cảnh cho biết nó thuộc điều kiện nào. Thông báo giải thích rằng lượt mới không hoàn tất và người dùng có thể thử lại.

Dòng trạng thái không ghi “0 bài” khi xử lý bị lỗi. Không có kết quả vì thao tác thất bại khác với một lần lọc thành công trả về tập rỗng.

## 8. Giảm ồn mà không giấu thông tin

### 8.1 Thông báo tại ranh giới có ý nghĩa

Demo không cập nhật status trên sự kiện `input`. Người dùng có thể gõ một cụm từ hoặc dùng bộ gõ tiếng Việt mà không phải nghe số kết quả thay đổi liên tục từ chính ứng dụng này. Nút submit là điểm chụp đầu vào.

Nếu chuyển sang tìm kiếm khi nhập, cần thêm các quyết định mới:

- Có đợi người dùng ngừng nhập hay không?
- Khi đang ghép ký tự bằng bộ gõ, có trì hoãn việc tìm không?
- Khi phản hồi cũ về, nó có được quyền ghi vào giao diện không?
- Khi kết quả không đổi, có cần thông báo lần nữa không?
- Người dùng có cách chủ động yêu cầu hoặc tạm dừng cập nhật không?

Chỉ thêm debounce chưa giải quyết hết. Debounce quyết định khi nào bắt đầu hành động; kiểm tra phiên bản quyết định kết quả nào còn được phép áp dụng. Cả hai đều không chứng minh trình đọc màn hình phát đúng một câu.

### 8.2 Không cố ép đọc lại bằng ký tự vô hình

Hàm `setMessage` không ghi nếu chuỗi không đổi. Nếu bấm hủy khi không có lượt nào chạy nhiều lần, thông điệp có thể không được đọc lại; đó là hệ quả có thể chấp nhận trong thiết kế này, không phải lỗi dữ liệu.

Đừng tự động thêm dấu cách vô nghĩa, ký tự zero-width hoặc số đếm kỹ thuật vào mọi câu để tạo ra một thay đổi khác nhau. Cách đó làm nội dung khó theo dõi và có thể tạo lời đọc không dự đoán được. Nếu cần phân biệt các sự kiện thật, hãy thêm ngữ cảnh có nghĩa, chẳng hạn tên tác vụ hoặc kết quả của hành động, thay vì một mánh thay đổi chuỗi.

Nếu sản phẩm thực sự cần nút “Đọc lại trạng thái”, đó là một yêu cầu riêng phải được kiểm tra với công nghệ hỗ trợ, không được hứa rằng một thủ thuật DOM sẽ hoạt động ở mọi nơi.

### 8.3 Đừng biến phần trăm thành một dòng lời đọc dồn dập

Một tác vụ có thể cập nhật tiến độ hình ảnh nhiều lần mỗi giây. Điều đó không có nghĩa phải phát ra thông báo sau mỗi phần trăm. Có thể tách:

- Điều khiển tiến độ có ngữ nghĩa để người dùng kiểm tra giá trị.
- Một câu báo tại các mốc phù hợp hoặc khi hoàn tất.
- Một cách xem trạng thái hiện tại khi cần.

Tần suất phải dựa vào thời lượng và tính chất tác vụ. Không có quy tắc “cứ mỗi 10% là đạt khả năng tiếp cận” cho mọi tình huống. Cần tránh để hàng đợi thông báo vẫn đọc mốc cũ sau khi tác vụ đã xong.

### 8.4 Thông báo không phải nơi chứa toàn bộ nội dung

Thông báo thường được tiếp nhận như văn bản. Nếu vừa chèn một nút “Thử lại” vào vùng live, đừng giả định lời thông báo đã truyền đạt đầy đủ rằng có một điều khiển mới có thể tương tác. Hãy đặt nút ở một vị trí dễ tìm, có nhãn rõ và thứ tự focus hợp lý.

Một câu tốt có thể là “Không thể tải danh sách. Nút Thử lại ở ngay sau thông báo.” Tuy nhiên, câu hướng dẫn vị trí chỉ đúng khi bố cục và thứ tự DOM thực sự đúng như vậy. Trong demo, nút **Lọc bài** sẵn có cho việc thử lại nên không sinh điều khiển mới.

## 9. Khi nhu cầu là một nhật ký

Đây là một phương án riêng cho màn hình ghi nhận các sự kiện theo trình tự, không phải phần bắt buộc thêm vào ví dụ bộ lọc:

```html
<h2 id="activity-heading">Nhật ký luyện tập minh họa</h2>
<div role="log" aria-labelledby="activity-heading"
     aria-atomic="false" aria-relevant="additions">
  <ol id="activity-items"></ol>
</div>
```

```javascript
const activityItems = document.querySelector("#activity-items");

function appendPracticeEvent(text) {
  const item = document.createElement("li");
  item.textContent = text;
  activityItems.append(item);

  // Bỏ mục cũ chỉ để giới hạn DOM; không phải một sự kiện luyện tập mới.
  while (activityItems.children.length > 20) {
    activityItems.firstElementChild.remove();
  }
}
```

Mỗi sự kiện mới được thêm ở cuối. Không thay toàn bộ nội dung nhật ký sau mỗi lần thêm một mục. `aria-relevant="additions"` thể hiện rằng việc thêm là thay đổi được quan tâm; việc loại bớt mục cũ không được thiết kế thành một chuỗi thông báo xóa.

Vai trò log yêu cầu tên truy cập được; ở đây tên lấy từ tiêu đề bằng `aria-labelledby`. Định nghĩa và đặc tính vai trò ở [WAI-ARIA 1.2: log](https://www.w3.org/TR/wai-aria-1.2/#log).

Nếu người dùng cần lịch sử lâu dài, giới hạn 20 mục của ví dụ không phải một thiết kế lưu trữ phù hợp. Hãy cung cấp cách xem lịch sử đầy đủ khi nghiệp vụ cần. Live region không bảo đảm người dùng nhớ mọi mục đã từng xuất hiện hoặc đã nghe.

Không dùng log chỉ để lưu các thông điệp gỡ lỗi kỹ thuật của ứng dụng. Những thông tin như mã request nội bộ, stack trace hay dữ liệu nhạy cảm không nên trở thành lời đọc vô tình cho người sử dụng.

## 10. Nội dung nhìn thấy, nội dung nghe và dữ liệu nhạy cảm

Ưu tiên dùng cùng một câu trạng thái ngắn mà cả người nhìn màn hình lẫn người dùng công nghệ hỗ trợ đều có thể tiếp cận. Cách đó làm việc kiểm tra, hỗ trợ người dùng và giữ tính nhất quán dễ hơn.

Có tình huống cần một vùng chỉ ẩn về thị giác, nhưng “ẩn về thị giác” không đồng nghĩa với `hidden`, `display: none`, `visibility: hidden` hoặc `aria-hidden="true"`. Các cách loại phần tử khỏi khả năng tiếp cận không phù hợp với mục đích tạo lời thông báo. Nếu dùng một lớp CSS dành cho nội dung chỉ dành cho trình đọc màn hình, hãy kiểm tra nó trong bố cục, phóng to và các chế độ hiển thị mục tiêu; đừng giấu cả điều khiển tương tác đi cùng.

Demo dùng dòng trạng thái nhìn thấy, nên không cần thủ thuật CSS ẩn. Viền và khoảng trống tối thiểu giúp nhận biết vị trí, nhưng bản thân màu viền không phải nguồn thông tin duy nhất.

Nội dung được gán bằng `textContent`, không được phân tích thành HTML. Giá trị ô tìm kiếm chỉ là chuỗi dùng để mô tả bộ lọc; nó không trở thành một phần tử, đường dẫn hoặc mã thực thi.

Với ứng dụng thật, cân nhắc thêm việc câu trạng thái có thể được phát ra loa hoặc hiển thị trên thiết bị hỗ trợ. Đừng đọc lại thông tin cá nhân dài dòng khi một câu tổng quát đã đủ, chẳng hạn “Đã lưu thay đổi” thay vì nhắc lại toàn bộ nội dung một trường nhạy cảm. Quyết định cần bám yêu cầu riêng của sản phẩm và quyền riêng tư của người dùng, không lấy ví dụ dữ liệu giả làm sự chấp thuận cho dữ liệu thật.

## 11. Kiểm tra theo ba lớp bằng chứng

### 11.1 Lớp logic và DOM

Có thể kiểm tra bằng công cụ phát triển hoặc bài kiểm tra tự động các điểm sau:

- Vùng status tồn tại trước lúc bấm lọc.
- Vai trò và thuộc tính của nó không biến mất sau lần render.
- Status không nằm trong vùng kết quả đang busy.
- Chuỗi trạng thái có số lượng và điều kiện đúng.
- Danh sách không có thuộc tính live khác làm trùng trách nhiệm.
- Kết quả cũ không thay nội dung sau hủy, đặt lại hoặc submit mới.
- Chỉ lượt hiện hành được bỏ busy.
- Lỗi xử lý và không có kết quả tạo hai thông điệp khác nhau.

Một đoạn quan sát DOM có thể dùng trong Console của chính trang demo:

```javascript
({
  statusRole: document.querySelector("#filter-status").getAttribute("role"),
  atomic: document.querySelector("#filter-status").getAttribute("aria-atomic"),
  busy: document.querySelector("#results").getAttribute("aria-busy"),
  message: document.querySelector("#filter-status").textContent,
  displayedContext: document.querySelector("#result-context").textContent,
  activeElementId: document.activeElement?.id ?? ""
});
```

Kết quả đối tượng này không có trường “người dùng đã nghe”. Nó không chứng minh một trình đọc màn hình đã phát thông báo hay không phát lặp.

### 11.2 Lớp bàn phím trong trình duyệt thật

Thử dùng Tab, Shift+Tab, Enter và Space theo chức năng gốc của từng điều khiển. Quan sát vị trí focus trước và sau các hành động, đặc biệt khi một kết quả bất đồng bộ hoàn tất trong lúc người dùng đã chuyển sang điều khiển khác.

Demo không gọi `focus()` và không thay thế form, nhưng kiểm tra trình duyệt thật vẫn cần thiết để xác nhận toàn bộ hành trình. Đừng lấy việc một trình giả lập DOM có thuộc tính `activeElement` làm bằng chứng đầy đủ về điều hướng bàn phím.

Hãy thử phóng to trang và xem dòng thông báo có bị cắt, bị chồng lên hoặc phải dựa vào cuộn ngang không cần thiết hay không. Phần nội dung nhìn thấy cũng là một phần trải nghiệm, không chỉ phần được công nghệ hỗ trợ đọc.

### 11.3 Lớp trình đọc màn hình và công nghệ hỗ trợ

Trên tổ hợp được sản phẩm hỗ trợ, thực hiện các thao tác rồi ghi lại lời thông báo thực tế và vị trí focus. Ghi rõ ít nhất:

- Hệ điều hành.
- Trình duyệt và phiên bản.
- Trình đọc màn hình và phiên bản.
- Cách thao tác và chế độ đọc liên quan.
- Điều kiện thử, câu hiển thị, câu đã được nghe hoặc cách được trình bày.
- Có lời đọc trùng, bỏ sót, gián đoạn hoặc độ trễ đáng chú ý hay không.

Không yêu cầu âm thanh phải khớp từng ký tự với DOM nếu công nghệ hỗ trợ có thêm ngữ cảnh hoặc cách phát âm riêng. Hãy đánh giá người dùng có nhận đúng ý nghĩa, không bị mất vị trí làm việc và không bị quấy rầy quá mức.

Nếu chỉ kiểm tra được DOM trong môi trường hiện tại, báo rõ “đã kiểm tra DOM, chưa kiểm tra thông báo thực tế với trình đọc màn hình”. Đây là giới hạn bằng chứng, không phải lý do bỏ việc kiểm tra ở môi trường đích.

### 11.4 Ma trận tình huống cho demo

Bảng sau là **kế hoạch kiểm tra**, không phải biên bản khẳng định đã chạy trên một tổ hợp trình duyệt/công nghệ hỗ trợ:

| Ca | Thao tác | Kết quả DOM cần thấy | Điều cần xác minh bằng công nghệ hỗ trợ |
| --- | --- | --- | --- |
| Ban đầu | Mở trang | Sáu bài; status rỗng; busy false | Không xuất hiện lời báo thành công của một thao tác chưa làm |
| Lọc theo chủ đề | Chọn DOM, bấm Lọc bài | Đang lọc rồi hai bài; ngữ cảnh DOM | Nhận biết kết quả mà không tự chuyển focus |
| Không có kết quả | Nhập cụm không có trong dữ liệu, bấm lọc | Số 0 và lời giải thích | Câu có nghĩa, không chỉ đọc một con số |
| Hai lượt nhanh | Gửi một lượt rồi gửi lượt mới trước khi xong | Chỉ kết quả lượt mới được áp dụng | Không nhận thông báo cuối thuộc lượt đã bị thay thế |
| Hủy | Bấm hủy khi đang lọc | Giữ danh sách cũ; busy false | Nhận biết đã hủy ở giao diện; không bị kéo focus |
| Đặt lại khi chờ | Bấm đặt lại trong lúc timer còn chạy | Đủ sáu bài, timer cũ không ghi đè | Thông báo đặt lại không bị thay bằng kết quả cũ |
| Lỗi giả lập | Chọn ô lỗi, bấm lọc | Giữ danh sách cũ; lỗi riêng; busy false | Biết có thể thử lại, không bị coi là 0 kết quả |
| Đổi điều kiện chưa gửi | Submit DOM rồi đổi select nhưng không submit nữa | Danh sách/nhãn vẫn thuộc DOM | Thông điệp không mô tả nhầm điều kiện chưa áp dụng |
| Thao tác khi chờ | Sau submit, Tab sang điều khiển khác | Không có lệnh focus của ứng dụng | Kết quả về không phá vị trí đang dùng |
| Hủy khi rảnh | Bấm hủy lúc không pending | Thông báo không có lượt đang chạy | Không sinh nhiều lời đọc vô ích khi lặp thao tác |

Với ca hai lượt nhanh, có thể tận dụng độ trễ mô phỏng khác nhau theo độ dài cụm từ. Mục đích là tạo thứ tự hoàn tất bất lợi để quan sát quyền sở hữu, không phải dự đoán chính xác thời gian phát lời đọc.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây vấn đề | Hướng sửa |
| --- | --- | --- |
| Gắn live cho toàn bộ `body` hoặc `main` | Quá nhiều thay đổi không liên quan cùng thành nguồn thông báo | Dùng vùng ngắn có một trách nhiệm |
| Chỉ thêm role cùng lúc chèn sẵn nội dung | Không có bước thiết lập vùng ổn định trước cập nhật | Chuẩn bị container trong markup trước hành động |
| Dùng alert cho mọi kết quả | Có thể ngắt việc đọc liên tục | Đánh giá mức khẩn cấp, ưu tiên status cho cập nhật thường |
| Gọi focus vào câu trạng thái | Cướp vị trí làm việc chỉ để báo tin | Giữ focus cho hành trình tương tác thích hợp |
| Đưa câu chờ vào bên trong tổ tiên busy | Có thể làm chậm chính thông tin muốn công bố | Tách status khỏi vùng đang được cập nhật |
| Chỉ thông báo con số | Thiếu chủ thể và điều kiện | Viết một câu ngắn đủ nghĩa |
| Cả danh sách lẫn status cùng báo một lượt lọc | Có thể gây trùng và quá tải | Phân vai nội dung với tóm tắt trạng thái |
| Không bảo vệ nhánh catch/finally của lượt cũ | Lỗi cũ chen vào, busy bị bỏ quá sớm | Kiểm tra phiên bản ở mọi nhánh có tác động giao diện |
| Thất bại thì hiển thị “0 bài” | Lẫn thất bại với tập kết quả rỗng | Tách thông điệp lỗi khỏi kết quả thành công |
| Dùng thuộc tính busy như cơ chế hủy | Công việc nền vẫn chạy và còn có thể ghi dữ liệu | Điều phối công việc bằng JavaScript và API thích hợp |
| Xóa thông báo quá sớm bằng timer | Người đọc chậm khó xem lại | Giữ kết quả đủ lâu; cập nhật khi trạng thái thật thay đổi |
| Báo kiểm thử thành công chỉ vì DOM đúng | Không có bằng chứng về lời đọc và thao tác thật | Tách biên bản DOM, bàn phím và công nghệ hỗ trợ |

## Bài thực hành

Các bài dùng dữ liệu hư cấu và chạy ngoại tuyến. Tự viết câu trả lời trước khi mở phần đáp án; không cần có tài khoản, máy chủ hay gửi dữ liệu đi đâu.

### Bài 1: Thiết kế thông điệp trước khi viết mã

Một bộ lọc hiển thị hai bài cho chủ đề DOM và cũng hiển thị hai bài cho chủ đề Biểu mẫu. Viết hai câu trạng thái sao cho người dùng phân biệt được chúng khi không nhìn select. Đầu ra là hai chuỗi hoàn chỉnh, không đọc lại toàn bộ tiêu đề trong danh sách.

### Bài 2: Chỉ ra lỗi quyền sở hữu

Xét một bản sửa bỏ kiểm tra phiên bản trong `finally`, nhưng vẫn giữ kiểm tra trước `renderRows`. Cho A bắt đầu trước B, rồi A hoàn tất trong lúc B còn chạy. Viết bảng bốn mốc nêu `revision`, lượt được phép cập nhật và trạng thái busy; sau đó viết nhánh kết thúc đúng.

### Bài 3: Phân biệt thông báo lỗi với cảnh báo khẩn

So sánh hai tình huống: (a) bộ lọc ngoại tuyến không hoàn tất, dữ liệu cũ còn nguyên và người dùng có thể bấm Lọc bài để thử lại; (b) ứng dụng thật có thông điệp ảnh hưởng trực tiếp đến công việc hiện tại nhưng chưa xác định hậu quả khi trì hoãn. Với mỗi tình huống, đề xuất cách chọn status hay alert, nêu dữ kiện cần biết thêm và chỉ ra khi nào live region không đủ. Đầu ra là hai quyết định có lý do, không chọn theo màu đỏ hoặc chữ “lỗi”.

### Bài 4: Mở rộng nhật ký có giới hạn

Dùng markup log ở phần 9 với `#activity-items`. Thêm nút “Thêm sự kiện minh họa” nằm ngoài log; mỗi lần bấm thêm câu “Đã ghi sự kiện minh họa N.” với N tăng từ 1. Chỉ giữ 20 mục mới nhất, thêm ở cuối, không biến việc dọn mục cũ thành thông báo xóa. Đầu ra gồm markup nút, handler và kết quả DOM sau 21 lần bấm; giải thích điểm khác nhau giữa nhật ký này và status của bộ lọc.

### Bài 5: Viết biên bản không vượt bằng chứng

Giả sử bạn chỉ có thể quan sát DOM và chạy kiểm tra logic, chưa có trình đọc màn hình. Dữ kiện đã kiểm tra: status tồn tại trước submit, lọc DOM trả hai bài, A cũ không ghi đè B và hủy giữ danh sách cũ. Viết một báo cáo ngắn gồm phần đã xác minh, phần chưa xác minh và bước còn lại; nêu môi trường cần ghi trong lượt thử tiếp theo.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

- “Đã tìm thấy 2 bài thuộc chủ đề DOM. Danh sách kết quả ở bên dưới.”
- “Đã tìm thấy 2 bài thuộc chủ đề Biểu mẫu. Danh sách kết quả ở bên dưới.”

Câu có số lượng và điều kiện đã áp dụng nên hai lần có cùng số 2 vẫn phân biệt được. Dùng tên chủ đề chụp tại submit, không đọc select hiện tại nếu nó đã thay đổi; danh sách chi tiết vẫn ở nơi người dùng có thể điều hướng đến.

### Đáp án bài 2

| Mốc | revision chung | Lượt hiện hành | Busy đúng |
| --- | --- | --- | --- |
| A bắt đầu | 1 | A | true |
| B bắt đầu | 2 | B | true |
| A hoàn tất | 2 | B, không phải A | true |
| B hoàn tất | 2 | B | false |

Bản sửa sai cho phép `finally` của A đặt false ở mốc ba dù B còn chờ. Bảo vệ cả nhánh cuối, không chỉ nhánh render:

```javascript
// Nhánh cuối của handler submit, dùng myRevision đã chụp khi bắt đầu.
finally {
  if (myRevision === revision) {
    pending = false;
    results.setAttribute("aria-busy", "false");
  }
}
```

Nhánh catch cũng cần cùng điều kiện để lỗi cũ không trở thành thông báo mới. Quyền công bố thuộc lượt hiện hành, không thuộc lời hứa hoàn tất sớm nhất.

### Đáp án bài 3

(a) Chọn status trong demo: thất bại có thể thử lại, danh sách cũ còn dùng được và không có hậu quả khẩn được nêu. Câu nên nói lượt lọc thất bại, dữ liệu trước còn giữ và cách thử lại, thay vì giả thành “0 bài”.

(b) Chưa đủ dữ kiện để mặc định alert. Hỏi rõ hậu quả khi biết tin chậm, thời hạn phản ứng, tần suất và hành động tiếp theo. Nếu thật sự cần chú ý ngay, alert có thể thích hợp; nếu là cập nhật tư vấn thông thường thì status ít gây gián đoạn hơn. Nếu buộc người dùng đưa ra quyết định trong hộp thoại, phải thiết kế dialog/alertdialog và luồng focus phù hợp; live region không tự cung cấp hành vi đó. Cả hai không được công bố cùng một thông điệp qua nhiều nguồn chỉ để cố ép nghe.

### Đáp án bài 4

Đặt nút sau hoặc trước khối log ở phần 9, không đặt trong vùng tự thông báo:

```html
<button id="add-practice-event" type="button">Thêm sự kiện minh họa</button>
```

Dùng lại hàm `appendPracticeEvent` ở phần 9 và chạy sau khi các phần tử đã có trong DOM:

```javascript
let practiceEventNumber = 0;
const addPracticeEventButton = document.querySelector("#add-practice-event");

addPracticeEventButton.addEventListener("click", () => {
  practiceEventNumber += 1;
  appendPracticeEvent("Đã ghi sự kiện minh họa " + practiceEventNumber + ".");
});
```

Sau 21 lần bấm, DOM có 20 li, từ sự kiện 2 đến 21 theo thứ tự. Log có tên lấy từ tiêu đề, atomic false và relevant additions; không đưa cùng sự kiện vào status khác. Nhật ký lưu một chuỗi để đọc lại, còn status bộ lọc chỉ tóm tắt trạng thái hiện tại. Giới hạn 20 không phải cơ chế lưu lịch sử lâu dài. DOM đúng chưa chứng minh công nghệ hỗ trợ đã đọc từng mục hoặc bỏ qua mọi lời thông báo khi dọn mục cũ; còn phải thử thực tế.

### Đáp án bài 5

Một biên bản phù hợp: “Đã kiểm tra cấu trúc DOM và logic của bản demo: vùng status tồn tại trước submit, chủ đề DOM trả hai bài, kết quả A lỗi thời không ghi đè B và hủy giữ danh sách cũ. Chưa kiểm tra điều hướng bàn phím trong trình duyệt thật, lời thông báo, độ trễ hoặc hiện tượng đọc lặp bằng công nghệ hỗ trợ. Bước tiếp theo là thực hiện ma trận ở phần 11 trên tổ hợp đích, ghi hệ điều hành, trình duyệt/phiên bản, công nghệ hỗ trợ/phiên bản, cách thao tác, câu hiển thị và kết quả quan sát.”

Không viết “đã đọc đúng, không lặp trên mọi thiết bị”, vì dữ kiện không có bằng chứng âm thanh hoặc thiết bị hỗ trợ. Trong biên bản thật, chỉ ghi các kiểm tra đã thực sự chạy, không biến giả định của đề thành tuyên bố nghiệm thu sản phẩm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao danh sách kết quả mới và thông báo “2 bài phù hợp” không nhất thiết nằm trong cùng một live region?
2. `aria-live="off"` có đồng nghĩa nội dung bị loại khỏi khả năng tiếp cận không?
3. Vì sao `aria-busy="true"` không ngăn phản hồi cũ ghi đè phản hồi mới?
4. Khi người dùng thay select nhưng chưa gửi lượt mới, câu kết quả nên mô tả điều kiện nào trong demo?
5. Một kiểm tra đọc `textContent` có thể xác minh được điều gì và không thể xác minh được điều gì?
6. Vì sao không nên thay đổi chuỗi bằng ký tự vô hình chỉ để cố ép đọc lại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Danh sách phục vụ việc đọc lại chi tiết, còn status tóm tắt sự kiện ngắn. Đánh dấu cả hai là live có thể phát nhiều thông tin hoặc lặp thông báo; một câu có số lượng, điều kiện và nơi xem kết quả đã đủ cho thiết kế này.
2. Không. Off không loại nội dung khỏi cây khả năng tiếp cận và không thay thế hidden hoặc aria-hidden. Nó điều chỉnh việc thông báo cập nhật; khi người dùng đang focus trong vùng, thay đổi vẫn có thể được trình bày.
3. Busy mô tả trạng thái cập nhật, không khóa callback và không hủy công việc. JavaScript phải kiểm tra revision ở nhánh thành công, lỗi và kết thúc, hoặc dùng cơ chế sở hữu tương đương để chặn kết quả cũ.
4. Điều kiện đã chụp lúc submit. Nếu câu mô tả select mới nhưng dữ liệu được tính theo giá trị cũ, thông báo sẽ gán sai ngữ cảnh cho danh sách đang hiển thị. Sản phẩm muốn đổi chính sách phải thiết kế việc hủy/tìm lại một cách nhất quán.
5. Nó xác minh chuỗi hiện có trong DOM tại thời điểm đọc, và có thể kết hợp kiểm tra thuộc tính/cấu trúc. Nó không xác minh câu đã được nghe, được trình bày qua chữ nổi, thời điểm phát, số lần lặp hoặc hành trình bàn phím trong môi trường thật.
6. Ký tự vô hình không thêm ý nghĩa cho người dùng và có thể tạo nhiễu hoặc hành vi không dự đoán được. Chỉ thêm ngữ cảnh có nghĩa cho sự kiện thực sự khác; nếu cần chức năng đọc lại, phải thiết kế và thử với công nghệ hỗ trợ đích thay vì hứa một mẹo đổi chuỗi luôn hoạt động.

</details>

## Checklist trước khi xuất bản

- [ ] Vùng status đã tồn tại với role phù hợp trước khi hành động tạo thông điệp xảy ra; không bị tháo/lắp sau mỗi lần render.
- [ ] Câu kết quả có số lượng và điều kiện đã áp dụng; không chỉ có con số thiếu ngữ cảnh.
- [ ] Mỗi sự kiện chỉ có một nguồn thông báo chính; danh sách và main không cùng phát lại thông điệp đó.
- [ ] Vùng status không nằm trong tổ tiên busy nếu cần báo chờ ngay; nội dung vẫn nhìn thấy và có thể đọc lại.
- [ ] Không gọi focus hoặc thêm tabindex chỉ để phát thông báo trạng thái.
- [ ] Chỉ lượt hiện hành được cập nhật ở cả success, catch và finally; thử thứ tự hoàn tất ngược.
- [ ] Hủy và đặt lại thu hồi quyền lượt cũ; ghi rõ có thực sự dừng tài nguyên hay chỉ bỏ kết quả.
- [ ] Tập kết quả rỗng và xử lý thất bại có thông điệp khác nhau; lỗi giữ ngữ cảnh của danh sách cũ.
- [ ] Status/alert/log được chọn theo mục đích và mức khẩn cấp; không dùng alert cho mọi cập nhật thường.
- [ ] Kiểm tra thông điệp lặp và tần suất; không chèn ký tự vô hình để cố ép đọc lại hoặc xóa câu quá sớm.
- [ ] Kiểm tra bàn phím, hiển thị khi phóng to và lời thông báo trên tổ hợp trình duyệt/công nghệ hỗ trợ đích; ghi rõ phần chưa thử.
- [ ] Thông điệp không đọc lại dữ liệu nhạy cảm không cần thiết; chuỗi dữ liệu được đưa vào dưới dạng văn bản.

## 12. Điều cần ghi nhớ

Một live region tốt bắt đầu bằng câu hỏi “người dùng cần biết điều gì, vào thời điểm nào?” chứ không bắt đầu bằng việc gắn ARIA lên mọi phần tử thay đổi.

Với cập nhật thông thường, hãy chuẩn bị một vùng status ngắn, ổn định, có ngữ cảnh; giữ dữ liệu chi tiết ở nơi người dùng có thể điều hướng đến; không tự chuyển tiêu điểm chỉ để phát tin. Với xử lý bất đồng bộ, bảo vệ quyền công bố của lượt hiện hành ở cả thành công, thất bại và kết thúc. Cuối cùng, báo cáo trung thực sự khác biệt giữa mã đúng cấu trúc và trải nghiệm đã được kiểm tra bằng công nghệ hỗ trợ thật.

## Tài liệu tham khảo

- [WAI: Understanding SC 4.1.3 — Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): phạm vi của thông điệp trạng thái và việc nhận biết mà không lấy tiêu điểm.
- [WAI Technique ARIA22 — Using role=status](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22): thiết lập status, ngữ cảnh của thông điệp và lưu ý atomic.
- [WAI-ARIA 1.2 — Live region properties](https://www.w3.org/TR/wai-aria-1.2/#aria-live): định nghĩa chuẩn; đọc kèm [aria-atomic](https://www.w3.org/TR/wai-aria-1.2/#aria-atomic), [aria-relevant](https://www.w3.org/TR/wai-aria-1.2/#aria-relevant) và [aria-busy](https://www.w3.org/TR/wai-aria-1.2/#aria-busy).
- [WAI-ARIA 1.2 — log role](https://www.w3.org/TR/wai-aria-1.2/#log): nhật ký có thứ tự, tên truy cập được và đặc tính của vai trò.
- [WAI APG — Alert Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/alert/): phân biệt cảnh báo không lấy focus với hộp thoại cảnh báo, lưu ý tần suất và thời gian tồn tại.
- [MDN — ARIA live regions](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions): hướng dẫn triển khai vùng trước khi cập nhật và các điểm cần kiểm tra về hành vi thực tế.
