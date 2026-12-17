# Phân trang, tải thêm và cuộn vô hạn

> **Trọng tâm bài học:** Tách hợp đồng chia dữ liệu khỏi cách thay trang, nối thêm và kích hoạt tự động để người dùng luôn biết phần nào đã được nhận. **Nguyên tắc cốt lõi:** Kiểm tra và công bố nguyên một trang dưới quyền sở hữu hiện tại, dừng bằng token và ngân sách rõ ràng, đồng thời giữ đường đi thủ công độc lập với observer.

Một danh sách dài có hai vấn đề khác nhau: **lấy phần dữ liệu nào** và **cho người dùng đi tới phần đó bằng cách nào**. Phân trang đánh số, nút tải thêm và tự tải khi gần cuối trang là ba cách điều khiển giao diện. Chúng không tự quyết định hợp đồng phân trang của API, thứ tự dữ liệu hay thời điểm đã hết kết quả.

Bài này xây dựng một danh mục khóa học nhỏ, hoàn toàn ngoại tuyến. Cùng một bộ đọc và một bộ điều phối phục vụ ba chế độ: thay trang, nối thêm bằng nút và nối thêm với `IntersectionObserver`. Chế độ tự động chỉ hoạt động sau lựa chọn rõ ràng, tối đa hai trang bổ sung mỗi lần cho phép. Nút thủ công vẫn tồn tại.

## Mục tiêu học tập

Sau bài, bạn có thể:

- Tách cách chia dữ liệu của API khỏi cách trình bày danh sách.
- Giải thích khác biệt giữa offset, số trang và cursor trong một hợp đồng cụ thể.
- Chỉ nối một trang sau khi đã kiểm tra toàn bộ dữ liệu và dấu mốc tiếp theo.
- Giữ nguyên trang đã có khi tải thêm lỗi; thử lại đúng lần đọc vừa thất bại.
- Ngăn lượt cũ, lời gọi trùng và callback observer đã cũ sửa giao diện hiện tại.
- Bổ sung cuộn tự động có giới hạn mà không loại bỏ đường đi thủ công.

Bạn cần biết `async`/`await`, mảng, `Map`/`Set`, sự kiện DOM và cách đọc JSON từ `Response`.

## 1. Chọn trải nghiệm trước, rồi chốt hợp đồng dữ liệu

### 1.1. Ba cách di chuyển không phải ba API khác nhau

| Cách trình bày | Khi lấy phần tiếp theo | Nội dung đang thấy | Phù hợp khi | Đổi lại |
| --- | --- | --- | --- | --- |
| Thay trang | Người dùng chọn trước/sau hoặc số trang | Thay phần hiện tại | Cần định vị, so sánh và quay lại một phần cụ thể | Cần chính sách URL, focus và lịch sử nếu muốn khôi phục |
| Tải thêm | Người dùng bấm một nút | Giữ phần trước và nối sau | Cần duyệt dần nhưng vẫn kiểm soát nhịp tải | DOM và bộ nhớ tăng nếu không giới hạn |
| Cuộn tự động | Một phần tử mốc tiến vào vùng quan sát | Thường nối sau | Duyệt khám phá, có đường đi thủ công tương đương | Dễ tải quá nhiều, khó tới chân trang và khó nhận biết cập nhật |

Không có lựa chọn tốt nhất cho mọi danh sách. Với bảng quản trị cần chia sẻ “trang đang xem”, tôi chọn thay trang có URL. Với danh mục nhỏ để đọc nối tiếp, nút tải thêm là điểm bắt đầu dễ kiểm soát hơn. Chỉ thêm tự động khi đã giải quyết được lỗi, hết kết quả, hủy, trạng thái bận và đường đi bàn phím.

Demo không sửa URL hoặc lịch sử. Mỗi lần bấm Bắt đầu lại áp dụng chế độ và bộ tình huống đang chọn để mở một phiên danh mục mới. Vì vậy nó không hứa khôi phục trang sau tải lại hoặc Back. Đó là phạm vi cần thiết kế thêm, không phải lỗi có thể sửa bằng một `scrollTo()` cuối hàm.

### 1.2. Phân trang và ảo hóa giải quyết hai việc khác nhau

Phân trang giới hạn phần dữ liệu được yêu cầu trong một lượt. Ảo hóa giới hạn số phần tử DOM hiện diện khi tập dữ liệu đã có có thể lớn. Dùng nút tải thêm không tự làm DOM nhẹ, còn ảo hóa không tự làm API bớt trả dữ liệu.

Bài này giới hạn tổng số hàng có thể giữ ở 12 và số lần đọc ở 8 cho một phiên; dữ liệu bình thường chỉ có 10 hàng. Không có thư viện ảo hóa. Những con số này là ngân sách của phòng thực hành, không phải giới hạn trình duyệt hoặc khuyến nghị áp dụng nguyên xi cho sản phẩm.

## 2. Offset, số trang và cursor: đọc đúng lời hứa

### 2.1. Offset thuận tiện nhưng cần thứ tự ổn định

Giả sử phần thứ nhất lấy ba hàng đầu của dãy `A, B, C, D, E, F`. Trước lần đọc thứ hai, nguồn thêm `X` vào đầu. Offset 3 của dãy mới bắt đầu ở `C`, nên người đọc có thể gặp lại `C`. Nếu xóa phần tử đầu, có thể bỏ qua một hàng.

Đây là hệ quả của việc đếm vị trí trên tập thay đổi, không phải lỗi riêng của Fetch. Cần thỏa thuận thứ tự xác định, khóa phụ khi giá trị bằng nhau và chính sách snapshot hoặc thay đổi dữ liệu. Xóa hàng trùng ở giao diện có thể che một biểu hiện; nó không lấy lại được hàng đã bị bỏ sót.

Số trang thường là lớp biểu diễn dễ đọc của phép chia tương tự. Nếu API nhận trang 1 và kích thước 3 thì không được tự chuyển thành offset 1; phải đọc quy ước bắt đầu từ đâu. Không suy được `totalPages` chính xác từ một `total` cũ nếu hợp đồng cho phép dữ liệu thay đổi giữa các lượt.

### 2.2. Cursor là dữ liệu hợp đồng, không phải chỗ để đoán

Một phản hồi có thể trả:

```json
{
  "items": [
    { "id": "c01", "title": "DOM căn bản" },
    { "id": "c02", "title": "Sự kiện" },
    { "id": "c03", "title": "Biểu mẫu" }
  ],
  "nextCursor": "p3"
}
```

Trong **fixture của bài**, `p3` tương ứng với vị trí nội bộ 3. Consumer không dựa vào điều đó. Nó chuyển nguyên token nhận được vào lần đọc tiếp theo. Trong API khác, cursor có thể ràng buộc với thứ tự, bộ lọc, phiên dữ liệu hoặc thời hạn; không tự giải mã, tăng số hay ghép cursor của hai truy vấn.

Hợp đồng thường cần nêu ít nhất:

1. Thứ tự có ổn định trong một phiên đọc không?
2. Token dùng cho bộ lọc nào? Đổi bộ lọc có bắt buộc bỏ token không?
3. `null`, thiếu trường và chuỗi rỗng có cùng nghĩa không?
4. Trang rỗng có thể vẫn có token tiếp không?
5. Cursor hết hạn được trả dưới dạng lỗi nào?
6. Có thể đọc lại token cũ không, và kết quả có được giữ nguyên không?

Đừng mặc định cursor tạo snapshot hoặc cho phép nhảy thẳng đến trang 20. Đó là lời hứa mà dịch vụ phải cung cấp riêng. Demo chỉ cho trước/sau theo các token đã đi qua, không giả lập tổng số trang hoặc nhảy ngẫu nhiên.

### 2.3. Điều kiện kết thúc phải có một chủ sở hữu

Bài chọn **chỉ `nextCursor === null` là hết phần tiếp theo**. Một trang có ít hơn ba hàng hoặc không có hàng vẫn chưa đủ kết luận. Fixture `empty-middle` minh họa một trang rỗng nhưng có `nextCursor`.

Consumer cũng kiểm tra token tiến triển. Nếu token mới trùng token hiện tại hoặc một token đã đi qua trên đường đọc, nó báo lỗi hợp đồng và không commit trang. Đây là hàng rào tránh lặp vô ích trong ứng dụng; không phải chứng minh hợp đồng phân trang phía dịch vụ hoàn toàn đúng.

## 3. Một lần tải thêm là một giao dịch nhỏ của giao diện

Trước khi đọc, chụp lại trạng thái nền. Khi xong, chỉ nhận cả trang nếu:

- Phản hồi phù hợp với hợp đồng HTTP và kiểu nội dung.
- JSON có hình dạng hợp lệ; từng hàng có ID và tên đúng miền giá trị.
- Không lặp ID trong trang; khi nối thêm, không đụng ID của hàng đã có.
- Cursor tiếp theo không quay lại đường đã đi.
- Tổng hàng không vượt ngân sách.
- Lượt đọc vẫn sở hữu quyền cập nhật phiên hiện tại.

Nếu bước thứ tư thất bại, không nối ba hàng rồi mới phát hiện token hỏng. Giữ nguyên các hàng, index và token đã commit trước đó. Trạng thái lỗi có thể cho phép thử lại **đúng thao tác vừa thất bại**, kể cả khi thao tác đó là quay về trang trước.

### 3.1. Bận không có nghĩa phải xóa toàn bộ

Khi tải trang đầu, danh sách chưa có dữ liệu. Khi tải thêm, danh sách trước đó đã được kiểm tra và vẫn hữu ích. Bài giữ nó trong lúc bận và khi lỗi. Thông báo phân biệt rõ “đã có 3 hàng, chưa lấy được phần tiếp” với “danh mục trống”.

Khóa một lần đọc đang chạy là chưa đủ để xử lý đổi bộ tình huống. Một transport có thể không tuân thủ tín hiệu hủy hoặc đã đi quá thời điểm hủy có hiệu lực. Vì vậy mỗi phiên còn có số thế hệ và mỗi lượt có đối tượng sở hữu. Hủy giúp giảm công việc khi có thể; so quyền sở hữu quyết định ai được commit.

### 3.2. Trang lỗi không phải giấy phép tự thử lại mãi

Observer chỉ được kích hoạt ở trạng thái `ready`. Khi lỗi, quyền tự tải còn lại bị bỏ. Người dùng đọc thông báo rồi chủ động bấm Thử lại. Mỗi lần thử, kể cả lần lỗi, vẫn tính vào ngân sách 8 lượt. Bắt đầu lại mới mở phiên và ngân sách mới, đồng thời xóa dữ liệu đang hiển thị.

Chính sách này cố ý đơn giản. Bài không retry theo timer và không kết nối dịch vụ thật. Một sản phẩm muốn retry tự động cần quy tắc riêng cho phương thức, lỗi, thời gian chờ và giới hạn tải, chứ không đặt `next()` trong `catch`.

### Sơ đồ quyền đọc và công bố

Sơ đồ áp dụng cho danh mục hữu hạn của bài; nhánh tự động không có quyền bỏ qua cùng bộ điều phối mà nút thủ công sử dụng.

```mermaid
flowchart TD
  A["Thao tác nút hoặc batch observer"] --> B{"Observer còn đúng danh tính và còn quyền?"}
  B -->|"Batch cũ hoặc hết quyền"| C["Bỏ batch; không gọi reader"]
  B -->|"Nút hợp lệ hoặc batch hiện tại"| D{"Phiên sẵn sàng và chưa bận?"}
  D -->|"Không"| C
  D -->|"Có"| E{"Còn ngân sách và token cần đọc?"}
  E -->|"Không"| F["Báo hết phần hoặc hết ngân sách"]
  E -->|"Có"| G["Chụp thao tác; khóa job; đếm lượt"]
  G --> H["Đọc Response tổng hợp và kiểm tra cả trang"]
  H --> I{"Job còn sở hữu phiên?"}
  I -->|"Không"| J["Không công bố kết quả cũ"]
  I -->|"Có lỗi"| K["Giữ dữ liệu; nhớ thao tác lỗi; tắt tự đọc"]
  I -->|"Có trang hợp lệ"| L{"ID, cursor và tổng hàng đạt?"}
  L -->|"Không"| K
  L -->|"Có"| M["Thay trang hoặc nối nguyên trang"]
  M --> N{"Token tiếp là null?"}
  N -->|"Có"| O["Báo hết; bỏ quyền tự động"]
  N -->|"Không"| P["Mở điều khiển; chỉ quan sát lại nếu còn quyền"]
  K --> Q["Người dùng chọn thử lại đúng thao tác hoặc bắt đầu lại"]
```

Ở nhánh lỗi, bộ đếm lượt đã tăng nhưng dữ liệu, index và đường token đã commit không bị nhận một nửa. Hủy và đổi phiên thu hồi quyền công bố; sơ đồ không mô tả lịch giao callback hoặc hình học thật.

## 4. IntersectionObserver là tín hiệu hình học, không phải ý định người dùng

`IntersectionObserver` báo thay đổi giao nhau một cách bất đồng bộ giữa phần tử đích và vùng gốc. Với `root: null`, vùng gốc là viewport; `rootMargin` điều chỉnh vùng dùng để tính toán. Nó hữu ích cho mốc tải thêm, nhưng không chứng minh người dùng đã đọc hết hoặc đang muốn tải. Callback có thể mang nhiều entry, và việc đăng ký cũng có quan sát ban đầu. Xem [W3C: Intersection Observer](https://www.w3.org/TR/intersection-observer/).

Trong bài:

- Một mốc cuối danh sách được quan sát, không quan sát từng hàng.
- Dùng `some(entry => entry.isIntersecting)` để xét batch.
- Ngắt observer trước khi bắt đầu đọc.
- Callback phải còn thuộc observer hiện tại; batch cũ bị bỏ qua sau đổi chế độ.
- Sau commit có thể đăng ký lại; nếu mốc vẫn ở gần viewport, trang tiếp có thể được đọc ngay.
- Mỗi lần cho phép chỉ được tự đọc tối đa hai trang. Không có “lấp đầy viewport đến khi nào đủ”.

`rootMargin: "100px 0px"` trong demo chỉ là khoảng đệm của ví dụ. Không có lời hứa tối ưu tốc độ mạng. Không hỗ trợ API thì nút thủ công vẫn hoạt động, và ứng dụng thông báo không bật được phần tự động.

### 4.1. Tại sao giữ nút thủ công?

Người dùng có thể không cuộn bằng chuột, dùng chức năng tìm trong trang hoặc muốn dừng trước khi tải thêm. Chân trang cũng cần đến được. Tự tải không thay đường đi qua nút, thao tác hủy, thử lại và chỉ báo hết kết quả.

Demo dùng `button type="button"`; không đặt handler lên một `div` rồi giả làm nút. Nhãn bận và kết quả nằm trong vùng `role="status"`, không tự chiếm focus sau mọi commit. Đây là quyết định thiết kế để thử tiếp, chưa phải bằng chứng đã đạt trải nghiệm bàn phím hoặc trình đọc màn hình. [HTML: button](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element), [WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

## 5. Ví dụ hoàn chỉnh: bàn đọc danh mục hữu hạn, không gọi mạng

### 5.1. Hợp đồng và dữ kiện

**Kịch bản đầu-cuối để nghiệm thu bản sao:** chọn Nút tải thêm + Bình thường, Bắt đầu lại rồi bấm Tải thêm ba lần. Ảnh chụp phải đi qua 3/6/9/10 hàng, token p3/p6/p9/null và 1/2/3/4 lượt; cuối cùng không phát sinh lần đọc thứ năm. Chạy riêng Lỗi một lần ở trang hai: giữ 3 hàng ở lỗi HTTP rồi chủ động Thử lại để nhận 6 hàng. Không gộp hai bộ tình huống vào cùng kết luận.

Lưu nguyên khối HTML dưới thành một tệp cục bộ rồi mở trong trình duyệt có `Response`, `AbortController` và JavaScript hiện đại. Không cần máy chủ, package, tài khoản hoặc Internet. Toàn bộ tên khóa học, token và phản hồi đều nằm trong mã. Hàm `transport` trả `Response` được dựng tại chỗ; không gọi `fetch` hoặc API gửi mạng nào.

Bình thường có 10 khóa học, mỗi trang tối đa 3 hàng. Các token của fixture là `null`, `p3`, `p6`, `p9`. Dừng khi token trả về là `null`. Controller giới hạn 8 lần đọc và 12 hàng/phiên. Thời gian chờ 250 ms chỉ giúp nhìn thấy trạng thái bận, không mô phỏng đặc điểm hiệu năng mạng.

| Bộ tình huống | Hành vi khác bình thường | Kết quả cần đối chiếu |
| --- | --- | --- |
| Bình thường | Không có | Nối lần lượt 3 → 6 → 9 → 10 hàng rồi hết |
| Trống ngay | Trang đầu không có hàng, token null | Thành công với 0 hàng, không phải lỗi |
| Lỗi một lần ở trang hai | Trả 503 đúng lần đầu đọc p3 | Giữ 3 hàng; Thử lại nhận phần thứ hai |
| ID trùng ở trang hai | Trang p3 có c03 đã xuất hiện | Từ chối toàn trang; không âm thầm bỏ hàng |
| Token lặp ở trang hai | Trang p3 trả tiếp p3 | Từ chối toàn trang; không có vòng tải |
| Sai dữ liệu ở trang hai | Một title là số | Từ chối toàn trang, giữ 3 hàng |
| Trang giữa rỗng | Trang p3 rỗng nhưng trỏ p6 | Sau lần đó vẫn có thể tiếp tục; cuối cùng có 7 hàng |

Ở chế độ thay trang, ID đã thấy ở trang khác không bị coi là lỗi nối thêm. Cùng một trang có thể được đọc lại để đi trước/sau. Controller vẫn kiểm tra ID trùng trong chính phản hồi và kiểm tra đường token tiến triển.

### 5.2. Mã HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
  <title>Danh mục phân trang ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }
    label, button, select { margin: .3rem .3rem .3rem 0; }
    button, select { font: inherit; padding: .45rem; }
    button[aria-disabled="true"] { opacity: .65; }
    :focus-visible { outline: 3px solid #1257a5; outline-offset: 3px; }
    li { padding: .65rem; border-bottom: 1px solid #ccc; }
    #sentinel { min-height: 1px; }
    pre { overflow: auto; background: #f1f4f8; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Bàn đọc danh mục ngoại tuyến</h1>
  <p>Không kết nối mạng. Đổi chế độ hoặc bộ tình huống rồi Bắt đầu lại sẽ xóa phiên hiện tại.</p>
  <p><a href="#results-heading">Đến danh sách kết quả</a> · <a href="#end">Đến cuối trang</a></p>
  <div>
    <label for="mode">Cách hiển thị</label>
    <select id="mode">
      <option value="pages">Thay trang</option>
      <option value="more">Nút tải thêm</option>
      <option value="auto">Tải thêm và tùy chọn tự động</option>
    </select>
    <label for="scenario">Bộ tình huống</label>
    <select id="scenario">
      <option value="normal">Bình thường</option>
      <option value="empty">Trống ngay</option>
      <option value="once">Lỗi một lần ở trang hai</option>
      <option value="duplicate">ID trùng ở trang hai</option>
      <option value="loop">Token lặp ở trang hai</option>
      <option value="bad">Sai dữ liệu ở trang hai</option>
      <option value="empty-middle">Trang giữa rỗng</option>
    </select>
    <button id="start" type="button">Bắt đầu lại và đọc trang đầu</button>
    <button id="cancel" type="button" aria-disabled="true">Dừng lần đọc</button>
  </div>
  <p id="status" role="status" aria-atomic="true">Chưa đọc danh mục.</p>
  <section aria-labelledby="results-heading">
    <h2 id="results-heading" tabindex="-1">Khóa học</h2>
    <ol id="results"></ol>
    <div id="sentinel" aria-hidden="true"></div>
  </section>
  <div>
    <button id="previous" type="button" aria-disabled="true">Trang trước</button>
    <button id="next" type="button" aria-disabled="true">Đọc phần tiếp</button>
    <button id="retry" type="button" aria-disabled="true">Thử lại lần đọc lỗi</button>
    <button id="auto" type="button" aria-disabled="true">Cho phép tự đọc tối đa 2 trang</button>
    <button id="stop-auto" type="button" aria-disabled="true">Tắt tự đọc</button>
  </div>
  <p id="auto-note">Tự đọc đang tắt; luôn có thể dùng nút đọc phần tiếp.</p>
  <pre id="summary" aria-label="Ảnh chụp trạng thái"></pre>
  <button id="checks" type="button">Chạy tự kiểm logic ngoại tuyến</button>
  <p id="check-result" role="status"></p>
  <footer id="end"><p>Kết thúc trang. Tự tải có giới hạn, không phải danh sách vô hạn thật.</p></footer>
<script>
"use strict";
const DATA = Object.freeze([
  "DOM căn bản", "Sự kiện", "Biểu mẫu", "Web Components", "URL",
  "Fetch", "Lưu trữ", "Worker", "Hiệu năng", "Kiểm thử"
].map((title, i) => Object.freeze({ id: `c${String(i + 1).padStart(2, "0")}`, title })));
const MODES = Object.freeze(["pages", "more", "auto"]);
const SCENARIOS = Object.freeze(["normal", "empty", "once", "duplicate", "loop", "bad", "empty-middle"]);
const MAX_ITEMS = 12;
function problem(code) { return new Error(code); }
function wait(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) { reject(signal.reason); return; }
    const onAbort = () => { clearTimeout(timer); reject(signal.reason); };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    signal.addEventListener("abort", onAbort, { once: true });
  });
}
function createTransport(scenario, pause = wait) {
  if (!SCENARIOS.includes(scenario)) throw problem("CONFIG");
  let failed = false;
  const offsets = new Map([[null, 0], ["p3", 3], ["p6", 6], ["p9", 9]]);
  return async (cursor, { signal }) => {
    if (!offsets.has(cursor)) throw problem("CURSOR");
    await pause(250, signal);
    signal.throwIfAborted();
    if (scenario === "once" && cursor === "p3" && !failed) {
      failed = true;
      return new Response("Không sẵn sàng trong fixture", { status: 503 });
    }
    const offset = offsets.get(cursor);
    let items = DATA.slice(offset, offset + 3).map(row => ({ ...row }));
    let nextCursor = offset + 3 < DATA.length ? `p${offset + 3}` : null;
    if (scenario === "empty") { items = []; nextCursor = null; }
    if (scenario === "empty-middle" && cursor === "p3") items = [];
    if (scenario === "duplicate" && cursor === "p3") items[0] = { ...DATA[2] };
    if (scenario === "loop" && cursor === "p3") nextCursor = "p3";
    if (scenario === "bad" && cursor === "p3") items[0].title = 9;
    return new Response(JSON.stringify({ items, nextCursor }), {
      status: 200, headers: { "Content-Type": "application/json" }
    });
  };
}
function validatePage(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw) ||
      !Array.isArray(raw.items) || raw.items.length > 3 ||
      !(raw.nextCursor === null || (typeof raw.nextCursor === "string" &&
        raw.nextCursor.length > 0 && raw.nextCursor.length <= 40))) {
    throw problem("SCHEMA");
  }
  const ids = new Set();
  const items = raw.items.map(row => {
    if (!row || typeof row !== "object" || Array.isArray(row) ||
        typeof row.id !== "string" || !/^c\d{2}$/.test(row.id) ||
        typeof row.title !== "string" || row.title.trim().length === 0 ||
        row.title.length > 80 || ids.has(row.id)) throw problem("SCHEMA");
    ids.add(row.id);
    return { id: row.id, title: row.title };
  });
  return { items, nextCursor: raw.nextCursor };
}
function createReader(transport) {
  return async (cursor, options) => {
    const response = await transport(cursor, options);
    if (response.status !== 200) throw problem("HTTP");
    const type = response.headers.get("Content-Type")?.split(";", 1)[0].trim().toLowerCase();
    if (type !== "application/json") throw problem("MEDIA");
    let raw;
    try { raw = await response.json(); }
    catch { throw problem("BODY_OR_JSON"); }
    return validatePage(raw);
  };
}
function fresh(mode) {
  return { mode, phase: "idle", rows: [], history: [], index: -1,
    nextCursor: null, started: false, requests: 0, lastAdded: 0,
    error: "", note: "Chưa đọc danh mục." };
}
function createPager({ loadPage, onChange = () => {}, maxRequests = 8 }) {
  if (typeof loadPage !== "function" || typeof onChange !== "function" ||
      !Number.isInteger(maxRequests) || maxRequests < 1 || maxRequests > 8) throw problem("CONFIG");
  let state = fresh("pages");
  let generation = 0;
  let active = null;
  let failedAttempt = null;
  const snapshot = () => ({ ...state,
    rows: state.rows.map(row => ({ ...row })), history: [...state.history] });
  const emit = () => onChange(snapshot());
  async function execute(cursor, targetIndex, replace) {
    if (active) return false;
    if (state.requests >= maxRequests) {
      failedAttempt = null;
      state = { ...state, phase: "error", error: "BUDGET", note: "Đã hết ngân sách đọc của phiên." };
      emit();
      return false;
    }
    const before = snapshot();
    const mine = generation;
    const job = new AbortController();
    active = job;
    const owns = () => mine === generation && active === job;
    state = { ...state, phase: "loading", error: "", requests: state.requests + 1,
      note: "Đang đọc một phần dữ liệu; kết quả trước vẫn được giữ." };
    emit();
    try {
      const page = await loadPage(cursor, { signal: job.signal });
      if (!owns() || job.signal.aborted) return false;
      const history = before.mode === "pages"
        ? [...before.history.slice(0, targetIndex), cursor]
        : [...before.history, cursor];
      if (page.nextCursor !== null && history.includes(page.nextCursor)) throw problem("CURSOR_LOOP");
      const rows = replace ? page.items.map(row => ({ ...row }))
        : [...before.rows, ...page.items].map(row => ({ ...row }));
      if (new Set(rows.map(row => row.id)).size !== rows.length) throw problem("DUPLICATE");
      if (rows.length > MAX_ITEMS) throw problem("ITEM_BUDGET");
      failedAttempt = null;
      state = { ...state, phase: "ready", rows, history, index: targetIndex,
        nextCursor: page.nextCursor, started: true, lastAdded: page.items.length,
        error: "", note: `Đã nhận ${page.items.length} hàng trong phần vừa đọc.` };
      return true;
    } catch (error) {
      if (!owns() || job.signal.aborted) return false;
      failedAttempt = { cursor, targetIndex, replace };
      const known = ["HTTP", "MEDIA", "BODY_OR_JSON", "SCHEMA", "CURSOR_LOOP", "DUPLICATE", "ITEM_BUDGET"];
      const code = known.includes(error?.message) ? error.message : "READ";
      state = { ...state, phase: "error", error: code,
        note: "Chưa nhận phần vừa yêu cầu; giữ nguyên dữ liệu đã có." };
      return false;
    } finally {
      if (owns()) { active = null; emit(); }
    }
  }
  return {
    getState: snapshot,
    begin(mode) {
      if (!MODES.includes(mode)) throw problem("CONFIG");
      generation += 1;
      const old = active;
      active = null;
      old?.abort(problem("REPLACED"));
      failedAttempt = null;
      state = fresh(mode);
      emit();
      return execute(null, 0, true);
    },
    next() {
      if (active || state.phase !== "ready" || !state.started || state.nextCursor === null) return Promise.resolve(false);
      return execute(state.nextCursor, state.index + 1, state.mode === "pages");
    },
    previous() {
      if (active || state.phase !== "ready" || state.mode !== "pages" || state.index <= 0) return Promise.resolve(false);
      return execute(state.history[state.index - 1], state.index - 1, true);
    },
    retry() {
      if (active || state.phase !== "error" || !failedAttempt) return Promise.resolve(false);
      const { cursor, targetIndex, replace } = failedAttempt;
      return execute(cursor, targetIndex, replace);
    },
    cancel() {
      if (!active) return false;
      generation += 1;
      const old = active;
      active = null;
      old.abort(problem("CANCELLED"));
      failedAttempt = null;
      state = { ...state, phase: state.started ? "ready" : "idle", error: "", note: "Đã dừng lần đọc; dữ liệu trước không đổi." };
      emit();
      return true;
    }
  };
}
async function runChecks() {
  let passed = 0;
  const check = (yes, label) => { if (!yes) throw problem(`CHECK:${label}`); passed += 1; };
  const instant = async (_ms, signal) => { signal.throwIfAborted(); };
  const make = (scenario, extra = {}) => createPager({
    loadPage: createReader(createTransport(scenario, instant)), ...extra
  });
  const more = make("normal");
  check(more.getState().phase === "idle", "idle");
  check(await more.begin("more"), "first");
  check(more.getState().rows.length === 3 && more.getState().nextCursor === "p3", "first-shape");
  check(await more.next(), "second");
  check(more.getState().rows.length === 6, "six");
  check(await more.next(), "third");
  check(await more.next(), "fourth");
  check(more.getState().rows.length === 10 && more.getState().nextCursor === null, "end");
  check(await more.next() === false && more.getState().requests === 4, "no-extra");
  const copy = more.getState(); copy.rows[0].title = "Bản ngoài"; copy.history.push("khác");
  check(more.getState().rows[0].title === DATA[0].title && more.getState().history.length === 4, "snapshot");
  const pages = make("normal"); await pages.begin("pages"); await pages.next();
  check(pages.getState().rows[0].id === "c04" && pages.getState().index === 1, "replace");
  check(await pages.previous(), "previous");
  check(pages.getState().rows.length === 3 && pages.getState().rows[0].id === "c01", "previous-data");
  check(await pages.previous() === false, "before-start");
  const once = make("once"); await once.begin("more");
  check(await once.next() === false && once.getState().error === "HTTP", "failure");
  check(once.getState().rows.length === 3 && once.getState().nextCursor === "p3", "keep");
  check(await once.retry(), "retry");
  check(once.getState().rows.length === 6 && once.getState().requests === 3, "retry-same");
  for (const [scenario, code] of [["duplicate", "DUPLICATE"], ["loop", "CURSOR_LOOP"], ["bad", "SCHEMA"]]) {
    const p = make(scenario); await p.begin("more"); await p.next();
    check(p.getState().error === code && p.getState().rows.length === 3, scenario);
  }
  const empty = make("empty"); await empty.begin("more");
  check(empty.getState().phase === "ready" && empty.getState().rows.length === 0 && empty.getState().nextCursor === null, "empty");
  const middle = make("empty-middle"); await middle.begin("more"); await middle.next();
  check(middle.getState().rows.length === 3 && middle.getState().nextCursor === "p6", "empty-progress");
  await middle.next(); await middle.next();
  check(middle.getState().rows.length === 7 && middle.getState().nextCursor === null, "middle-end");
  const budget = make("normal", { maxRequests: 2 }); await budget.begin("more"); await budget.next();
  check(await budget.next() === false && budget.getState().error === "BUDGET", "budget");
  check(budget.getState().rows.length === 6 && budget.getState().requests === 2, "budget-keep");
  const waiting = [];
  const stale = createPager({ loadPage: () => new Promise(resolve => waiting.push(resolve)) });
  const a = stale.begin("more");
  check(await stale.next() === false && waiting.length === 1, "busy");
  const b = stale.begin("pages");
  waiting[1]({ items: [{ id: "c02", title: "Phiên mới" }], nextCursor: null }); await b;
  waiting[0]({ items: [{ id: "c01", title: "Phiên cũ" }], nextCursor: null });
  check(await a === false && stale.getState().rows[0].title === "Phiên mới", "stale");
  const c = stale.begin("more");
  check(stale.cancel(), "cancel");
  waiting[2]({ items: [{ id: "c03", title: "Không commit" }], nextCursor: null });
  check(await c === false && stale.getState().phase === "idle" && stale.getState().rows.length === 0, "cancel-keep");
  return passed;
}
const ui = Object.fromEntries([
  "mode", "scenario", "start", "cancel", "previous", "next", "retry", "auto", "stop-auto",
  "status", "results", "summary", "sentinel", "auto-note", "checks", "check-result"
].map(id => [id, document.getElementById(id)]));
let pager = null;
let watching = null;
let autoLeft = 0;
function disconnect() { watching?.disconnect(); watching = null; }
function available(button, yes) { button.setAttribute("aria-disabled", String(!yes)); }
function allowed(button) { return button.getAttribute("aria-disabled") === "false"; }
function syncObserver(state) {
  disconnect();
  const supported = typeof IntersectionObserver === "function";
  if (state.mode !== "auto" || state.phase !== "ready" || state.nextCursor === null || autoLeft < 1 || !supported) return;
  const observer = new IntersectionObserver(entries => {
    if (watching !== observer || !entries.some(entry => entry.isIntersecting)) return;
    const current = pager?.getState();
    if (!current || current.mode !== "auto" || current.phase !== "ready" || current.nextCursor === null || autoLeft < 1) return;
    disconnect();
    autoLeft -= 1;
    void pager.next();
  }, { root: null, rootMargin: "100px 0px", threshold: 0 });
  watching = observer;
  observer.observe(ui.sentinel);
}
function render(state) {
  if (state.phase === "error" || (state.started && state.nextCursor === null)) autoLeft = 0;
  const fragment = document.createDocumentFragment();
  for (const row of state.rows) {
    const li = document.createElement("li");
    li.textContent = `${row.id}: ${row.title}`;
    fragment.append(li);
  }
  ui.results.replaceChildren(fragment);
  const ready = state.phase === "ready";
  available(ui.previous, ready && state.mode === "pages" && state.index > 0);
  available(ui.next, ready && state.nextCursor !== null);
  available(ui.retry, state.phase === "error" && state.requests < 8);
  available(ui.cancel, state.phase === "loading");
  const supported = typeof IntersectionObserver === "function";
  available(ui.auto, ready && state.mode === "auto" && state.nextCursor !== null && supported);
  available(ui["stop-auto"], autoLeft > 0);
  ui.next.textContent = state.mode === "pages" ? "Đọc trang kế" : "Tải thêm";
  const end = state.started && state.nextCursor === null ? " Không còn phần tiếp theo." : "";
  const position = state.mode === "pages" && state.index >= 0 ? ` Trang theo đường đọc: ${state.index + 1}.` : "";
  ui.status.textContent = `${state.note} Hiện có ${state.rows.length} hàng.${position}${end}${state.error ? ` Mã: ${state.error}.` : ""}`;
  ui.summary.textContent = JSON.stringify({ mode: state.mode, phase: state.phase,
    rows: state.rows.length, index: state.index, nextCursor: state.nextCursor,
    requests: state.requests, error: state.error }, null, 2);
  ui["auto-note"].textContent = supported
    ? `Tự đọc còn ${autoLeft} trang cho lần cho phép này; có thể tắt hoặc dùng nút thủ công.`
    : "Không có IntersectionObserver; dùng nút Tải thêm. Không mất đường đi thủ công.";
  syncObserver(state);
}
function start() {
  autoLeft = 0; disconnect(); pager?.cancel();
  const reader = createReader(createTransport(ui.scenario.value));
  pager = createPager({ loadPage: reader, onChange: render });
  void pager.begin(ui.mode.value);
}
ui.start.addEventListener("click", start);
ui.cancel.addEventListener("click", () => {
  if (!allowed(ui.cancel)) return;
  autoLeft = 0; disconnect(); pager.cancel();
});
ui.previous.addEventListener("click", () => {
  if (!allowed(ui.previous)) return;
  autoLeft = 0; disconnect(); void pager.previous();
});
ui.next.addEventListener("click", () => {
  if (!allowed(ui.next)) return;
  autoLeft = 0; disconnect(); void pager.next();
});
ui.retry.addEventListener("click", () => {
  if (!allowed(ui.retry)) return;
  autoLeft = 0; disconnect(); void pager.retry();
});
ui.auto.addEventListener("click", () => {
  if (!allowed(ui.auto)) return;
  autoLeft = 2; render(pager.getState());
});
ui["stop-auto"].addEventListener("click", () => {
  if (!allowed(ui["stop-auto"])) return;
  autoLeft = 0; render(pager.getState());
});
ui.checks.addEventListener("click", async () => {
  ui.checks.disabled = true;
  try { ui["check-result"].textContent = `PASS: ${await runChecks()} điều kiện logic; không phải kiểm thử trình duyệt.`; }
  catch { ui["check-result"].textContent = "FAIL: kiểm tra lại bản chép và môi trường; chưa đạt tự kiểm logic."; }
  finally { ui.checks.disabled = false; }
});
window.addEventListener("pagehide", () => {
  autoLeft = 0; disconnect();
  if (pager && !pager.cancel()) render(pager.getState());
});
render(fresh("pages"));
</script>
</body>
</html>
```

### 5.3. Những chỗ cố ý không làm “thông minh” hơn

**Không gắn token vào URL nhập tự do.** Fixture chỉ nhận bốn token đã nêu. Controller coi token là giá trị cần chuyển lại, không tính offset bằng cách cắt chuỗi `p3`. Khi nối API thật, adapter mới chịu trách nhiệm tạo URL theo hợp đồng; không sửa fixture thành một transport mạng để chạy các ca lỗi của bài.

**Không xóa ID trùng rồi báo thành công.** Một trang lặp ID có thể khiến thông tin tiếp theo không còn đáng tin. Bài chọn từ chối trang và giữ snapshot cũ. Một hợp đồng khác có thể cập nhật theo ID, nhưng phải định nghĩa thứ tự, nội dung thắng và ảnh hưởng tới cursor. Không trộn hai chính sách ngầm.

**Không suy hết dữ liệu từ độ dài trang.** `empty-middle` cho phép 0 hàng nhưng token vẫn tiến. Người dùng có thể cần bấm thêm một lần dù số hàng chưa tăng. Ngân sách và phát hiện vòng token ngăn việc nối tiếp vô hạn; không có vòng `while` ẩn để tự tìm một trang không rỗng.

**Không dùng observer như đồng hồ retry.** Mỗi callback hữu hiệu tiêu thụ một quyền tự đọc trước khi gọi `next()`. Lỗi đặt quyền còn lại về 0. Đăng ký lại observer sau lỗi không tự đẩy ứng dụng vào lần đọc mới.

**Không thay nội dung status bằng dữ liệu lỗi thô.** Mã lỗi hữu hạn do consumer chọn; không hiện body 503 hoặc stack. Các hàng đều được gán bằng `textContent`. JSON preview chỉ chứa số lượng, token giả và trạng thái của fixture, không có thông tin phiên người dùng.

**Không dùng `aria-disabled` như một khóa thực thi.** Thuộc tính này mô tả khả năng thao tác; nó không tự ngăn handler. Hàm `allowed()` chặn hành vi ở lớp nút và `createPager` tiếp tục kiểm tra bận, trạng thái và token. Giữ nút trong thứ tự Tab là lựa chọn của demo để vị trí điều khiển không biến mất; cần thử sự rõ ràng của lựa chọn này với công nghệ hỗ trợ thật. Có thể đối chiếu ngữ nghĩa tại [WAI-ARIA: aria-disabled](https://www.w3.org/TR/wai-aria-1.2/#aria-disabled).

**Không tuyên bố ổn định scroll/focus.** `render()` dựng lại danh sách hữu hạn để mã dễ theo dõi, không tối ưu cập nhật theo khóa. Các hàng không chứa nút hoặc link tương tác. Nếu thêm chúng, không thể giữ nguyên cách thay toàn bộ DOM trong mọi trạng thái mà mặc định focus vẫn đúng. Nối thêm sản phẩm thật nên cân nhắc giữ node cũ; thay trang nên có chính sách focus rõ, nhưng không cướp focus chỉ vì observer chạy.

## 6. Chạy theo hành trình và ghi đúng kết quả

### 6.1. Đi trước/sau không phải nối thêm

1. Chọn Thay trang, Bình thường rồi Bắt đầu lại.
2. Sau khi xong, có c01–c03, index 0 và token p3.
3. Đọc trang kế: chỉ còn c04–c06, index 1, không phải 6 hàng.
4. Trang trước: trở về c01–c03, index 0; số lần đọc là 3.
5. Đi tiếp nhiều lần vẫn có thể chạm ngân sách 8 lượt. Dữ liệu đang thấy không bị xóa khi báo BUDGET.

Số trang hiển thị là vị trí trên đường token đã đi, không phải tổng số trang do dịch vụ công bố. Chọn lại mode trong select chỉ đổi lựa chọn cho lần Bắt đầu lại tiếp theo, không đổi phiên đang chạy ở nền.

### 6.2. Tải thêm lỗi rồi thử lại

1. Chọn Nút tải thêm, Lỗi một lần ở trang hai rồi Bắt đầu lại.
2. Trang đầu nhận 3 hàng.
3. Tải thêm: HTTP, vẫn 3 hàng và token p3; số lần đọc 2.
4. Bấm Thử lại: nhận c04–c06, có 6 hàng, token p6, số lần đọc 3.
5. Tiếp tục đến hết; không có vòng tự thử lại trong lúc bạn đọc thông báo lỗi.

Không đổi bộ tình huống trước bước 4. Bắt đầu lại tạo transport mới và làm cờ “đã lỗi một lần” trở về ban đầu, nên đó là một thí nghiệm khác.

### 6.3. Trang giữa rỗng nhưng chưa hết

Trong Nút tải thêm + Trang giữa rỗng, lần đầu có 3 hàng. Lần thứ hai vẫn 3 hàng nhưng token đã là p6 và thông báo nhận 0 hàng. Hai lần nữa có 6 rồi 7 hàng; token cuối là null.

Không so số lượng 7 với 10 của fixture bình thường rồi kết luận consumer đánh rơi hàng. Hai bộ dữ kiện độc lập có phản hồi khác nhau. Nếu hợp đồng nghiệp vụ cần bảo đảm đủ mọi bản ghi của một snapshot, phải có bất biến khác để kiểm tra; `nextCursor` đơn lẻ không đủ chứng minh điều đó.

### 6.4. Tự động là phần tăng cường có quyền dừng

1. Chọn Tải thêm và tùy chọn tự động, Bình thường rồi Bắt đầu lại.
2. Chưa cho phép thì cuộn tới mốc không được tự đọc phần tiếp.
3. Bấm Cho phép tự đọc tối đa 2 trang, rồi đưa mốc vào vùng quan sát nếu cần.
4. Tùy hình học viewport, có thể đọc một hoặc hai trang. Không hứa callback xảy ra ngay hoặc mỗi lần cuộn tương ứng một trang.
5. Sau tối đa hai lần tự đọc, quyền bằng 0. Có thể bấm Tải thêm để tới phần cuối hoặc cho phép một đợt khác.
6. Dùng Tắt tự đọc để bỏ quyền còn lại. Nút này không hủy lần đọc đã bắt đầu; muốn hủy phải dùng Dừng lần đọc.

Mốc có thể đã nằm trong vùng quan sát ngay lúc đăng ký. Nếu viewport cao, bạn có thể thấy hai trang tự xuất hiện mà không cần một lần cuộn mới. Đó là lý do phải có ngân sách trước khi đăng ký observer, không đếm số sự kiện `scroll`.

### 6.5. Kiểm thử thật riêng với tự kiểm logic

Nút Chạy tự kiểm logic ngoại tuyến kiểm tra mô hình, bộ đọc phản hồi tổng hợp và bộ điều phối. Hàm `runChecks()` có 30 điều kiện; transport dùng chờ tức thì, còn phép thử quyền sở hữu dùng Promise do bài chủ động giải phóng. Nó không gọi observer hoặc thao tác bàn phím.

Nếu tự kiểm không chạy, kiểm tra bản chép có nguyên `script` và constructor cần thiết có tồn tại không. Không đổi `loadPage` thành một URL thật để “chứng minh mạng”. `Response` ở đây là đối tượng tổng hợp theo Fetch API, không phải bằng chứng đã đi qua HTTP, CORS hoặc cache. [WHATWG Fetch: Response class](https://fetch.spec.whatwg.org/#response-class).

Phần cần thử riêng trong trình duyệt mục tiêu:

- Điều khiển bằng Tab/Shift+Tab và kích hoạt nút có rõ ràng không?
- Khi giữ focus ở nút Tải thêm, thông báo bận, thành công và hết kết quả được hiểu thế nào?
- Có thể đến chân trang và quay lại danh sách mà không bị tự tải vượt ý muốn không?
- Callback mốc trên viewport hẹp/rộng, phóng to và thay đổi chiều cao có theo giới hạn không?
- Trình đọc màn hình công bố status có vừa đủ, không lặp quá nhiều không?
- Khi rời trang giữa lần đọc, rồi quay lại từ cache lịch sử, giao diện và điều khiển có nhất quán không?

Không đánh dấu các mục này PASS chỉ vì đã đọc source hoặc chạy DOM shim.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng xử lý trong phạm vi bài |
| --- | --- | --- |
| Tải thêm xong chỉ còn trang mới | Dùng chính sách thay trang ở chế độ nối | Kiểm tra `replace` từ mode, đối chiếu số hàng 3 → 6 |
| Trang đầu trống bị báo lỗi mạng | Gộp dữ liệu rỗng hợp lệ và lần đọc thất bại | Kiểm tra phase ready, rows 0, nextCursor null riêng |
| Một ID xuất hiện hai lần | Không kiểm tra toàn bộ danh sách sau nối | Từ chối trang, giữ snapshot và báo DUPLICATE |
| Mốc đứng yên mà đọc liên tục | Đăng ký lại khi mốc vẫn giao vùng gốc | Có quyền tự đọc hữu hạn, khóa bận và điều kiện kết thúc |
| Lỗi 503 lặp không dừng | Observer tự retry ở phase error | Chỉ quan sát ở ready; lỗi xóa quyền tự động |
| Đổi bộ tình huống xong lại hiện kết quả cũ | Chỉ abort mà không kiểm tra quyền commit | So generation và đối tượng job sau await |
| Trang ngắn làm mất phần cuối | Suy hết dữ liệu bằng `items.length < pageSize` | Dùng điều kiện kết thúc do hợp đồng trả về |
| Nhấn Thử lại sau lỗi Trang trước lại đi tới trang sau | Không lưu thao tác vừa lỗi | Giữ cursor, targetIndex và chính sách replace của lần lỗi |
| Nút có vẻ khóa nhưng handler vẫn chạy | Tưởng aria-disabled tự vô hiệu hóa JavaScript | Chặn handler và giữ kiểm tra bất biến trong controller |
| Không đến được chân trang | Tải tự động không có giới hạn hoặc quyền tắt | Cho phép từng đợt nhỏ và giữ nút thủ công |
| Không hỗ trợ observer thì không dùng được danh mục | Gộp tải dữ liệu với cơ chế quan sát | Nút thủ công gọi chung next, observer chỉ là tín hiệu phụ |
| Quay trước/sau nhiều lần bị báo BUDGET | Đếm đúng ngân sách nhưng không giải thích cho người dùng | Ghi rõ 8 lượt/phiên; không giả làm lỗi HTTP |

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc. Chỉ dùng dữ kiện và transport tổng hợp tại chỗ. Không thêm endpoint, tài khoản hoặc thao tác gửi mạng.

### Bài 1. Viết ma trận thay trang và nối thêm

Với Bình thường, ghi các giá trị rows.length, index, nextCursor và requests sau chuỗi: Bắt đầu lại → Tiếp → Tiếp. Làm riêng cho Thay trang và Nút tải thêm. Sau đó dự đoán tác dụng của Trang trước trong mỗi chế độ. **Đầu ra:** hai hàng ma trận ba mốc theo đúng thứ tự bốn trường, rồi một kết quả riêng cho thao tác Trang trước.

### Bài 2. Xác định phần nào được commit

Dùng riêng ba tình huống ID trùng, Token lặp và Sai dữ liệu. Ở chế độ Nút tải thêm, chạy trang đầu rồi tải tiếp. Ghi ảnh chụp trước và sau lỗi. Nêu những trường có thể đổi và những trường bắt buộc phải giữ. **Đầu ra:** ba mã lỗi, nhóm trường dữ liệu được giữ, phase/bộ đếm thay đổi và khẳng định không nhận một phần trang hai.

### Bài 3. Thử lại đúng lần đọc trước

Tạo một kiểm thử không dùng DOM: reader trả lỗi đúng lần đầu nhận cursor null **sau khi đã đọc được trang hai**. Dùng createPager ở chế độ pages: begin → next → previous lỗi → retry thành công. Chứng minh retry không trở thành next và không nối thêm dữ liệu. **Đầu ra:** hàm kiểm tra trả PASS, trang cuối c01–c03/index 0/requests 4 và không gọi DOM.

### Bài 4. Đổi ngân sách tự động mà không đổi ngân sách đọc

Thay quyền tự tải tối đa mỗi lần cho phép từ 2 thành 1. Không đổi maxRequests, MAX_ITEMS, kích thước trang hoặc transport. Nêu hai chỗ cốt lõi cần sửa: giá trị cấp quyền và nhãn nút. Đồng bộ các mô tả “hai trang” trong bản sao nếu chúng vẫn còn, nhưng không sửa logic dữ liệu. Kiểm tra mỗi lần bấm cho phép chỉ khởi động nhiều nhất một lần next tự động, kể cả khi mốc vẫn còn giao viewport.

### Bài 5. Chặn thông báo từ observer đã cũ

Viết một mô hình observer giả có thể giữ callback cũ rồi gọi lại sau khi đã disconnect. Trình tự: bật tự động ở phiên A → bắt đầu lại ở phiên B → gọi callback cũ với isIntersecting true. Kết quả không được tạo thêm yêu cầu của phiên B. Nêu vì sao chỉ disconnect mà không kiểm tra danh tính callback vẫn thiếu một hàng rào dễ kiểm chứng.

<details>
<summary>Đáp án gợi ý 5 bài thực hành</summary>

### Bài 1

| Chế độ | Sau trang đầu | Sau tiếp lần 1 | Sau tiếp lần 2 |
| --- | --- | --- | --- |
| Thay trang | 3, 0, p3, 1 | 3, 1, p6, 2 | 3, 2, p9, 3 |
| Nút tải thêm | 3, 0, p3, 1 | 6, 1, p6, 2 | 9, 2, p9, 3 |

Mỗi ô ghi theo thứ tự rows.length, index, nextCursor, requests. Trang trước ở Thay trang sẽ đọc p3, thay danh sách bằng c04–c06, index 1 và requests 4. Ở Nút tải thêm, previous trả false, không đọc thêm và không thay trạng thái. Không tự coi đó là chức năng thu gọn danh sách.

### Bài 2

Lỗi tương ứng DUPLICATE, CURSOR_LOOP và SCHEMA. Sau lỗi rows vẫn c01–c03, index 0, history `[null]`, nextCursor p3 và started true. Phase chuyển error, error có mã phù hợp, requests tăng từ 1 lên 2 và note giải thích phần mới chưa được nhận. Không được để một vài hàng trang hai xuất hiện bên cạnh lỗi.

Trạng thái bận trung gian có phase loading và requests 2. Việc đã tăng bộ đếm không phải đã commit dữ liệu. Không nên so toàn bộ object trước/sau bằng JSON rồi mong chúng giống hệt; hãy chỉ rõ nhóm dữ liệu được giữ và nhóm quan sát của lần thử.

### Bài 3

Đặt đoạn sau trong cùng scope với createPager, createReader và createTransport; nó chỉ dùng các hàm cục bộ của bài:

```javascript
async function checkPreviousRetry() {
  const instant = async (_ms, signal) => signal.throwIfAborted();
  const base = createReader(createTransport("normal", instant));
  let seenSecond = false;
  let failedBack = false;
  const loadPage = async (cursor, options) => {
    if (cursor === "p3") seenSecond = true;
    if (cursor === null && seenSecond && !failedBack) {
      failedBack = true;
      throw new Error("READ");
    }
    return base(cursor, options);
  };
  const p = createPager({ loadPage });
  await p.begin("pages");
  await p.next();
  const failed = await p.previous();
  if (failed !== false || p.getState().rows[0].id !== "c04" || p.getState().index !== 1) {
    throw new Error("Không giữ trang hai khi quay lại lỗi");
  }
  await p.retry();
  const s = p.getState();
  if (s.rows.length !== 3 || s.rows[0].id !== "c01" || s.index !== 0 || s.requests !== 4) {
    throw new Error("Retry không lặp đúng lần đọc trước");
  }
  return "PASS previous → retry";
}
```

Controller lưu descriptor của thao tác lỗi, không tính lại từ nút “tiếp” ở thời điểm retry. Lỗi quay lại không được thay history trước khi đã có trang hợp lệ.

### Bài 4

Sửa `autoLeft = 2` trong handler của nút auto thành 1, đồng thời đổi nhãn “tối đa 2 trang” thành “tối đa 1 trang”. `syncObserver` trừ quyền trước next; render sau thành công thấy quyền 0 nên không đăng ký nữa. Đừng sửa điều kiện `autoLeft < 1` thành `< 0`: như vậy sẽ có thể khởi động thêm khi đã hết quyền.

Phép thử logic phải quan sát số lời gọi next, không đếm số callback. Browser có thể giao nhiều callback hoặc nhiều entry, còn controller có thể từ chối thao tác bận. Sau khi hoàn tất một trang tự động, gọi lại callback cũ nhiều lần cũng không được tăng số đọc. Nút Tải thêm vẫn còn và không tiêu thụ “quyền tự động” đã bằng 0.



Để kiểm chứng **mã trang thật của bản sao đã đổi quyền thành 1** mà không cần giao nhau hình học, đặt hàm sau trong cùng script với demo rồi gọi checkOneAutoPage(). Nó dùng reader/renderer/handler của bản sao, thay riêng nguồn callback bằng shim điều khiển được. Chạy trên bản thử độc lập: finally xóa phiên thử và trả giao diện về idle. Không dùng shim này làm bằng chứng native IntersectionObserver hoặc thao tác bàn phím đã đúng.

```javascript
async function checkOneAutoPage() {
  const hadOwn = Object.hasOwn(globalThis, "IntersectionObserver");
  const original = globalThis.IntersectionObserver;
  const observers = [];
  class ObserverShim {
    constructor(callback) { this.callback = callback; this.disconnected = false; observers.push(this); }
    observe(target) { this.target = target; }
    disconnect() { this.disconnected = true; }
    deliver(entries) { this.callback(entries, this); }
  }
  let checks = 0;
  const assert = (ok, name) => { if (!ok) throw new Error(name); checks += 1; };
  let notify = null;
  const finished = requests => new Promise(resolve => {
    const s = pager.getState();
    if (s.phase === "ready" && s.requests === requests) resolve();
    else notify = { requests, resolve };
  });
  try {
    autoLeft = 0; disconnect(); pager?.cancel();
    globalThis.IntersectionObserver = ObserverShim;
    const instant = async (_ms, signal) => signal.throwIfAborted();
    const reader = createReader(createTransport("normal", instant));
    let calls = 0;
    pager = createPager({
      loadPage: (cursor, options) => { calls += 1; return reader(cursor, options); },
      onChange(state) {
        render(state);
        if (notify && state.phase === "ready" && state.requests === notify.requests) {
          const pending = notify; notify = null; pending.resolve();
        }
      }
    });
    await pager.begin("auto");
    assert(calls === 1 && pager.getState().rows.length === 3, "Trang đầu");
    ui.auto.click();
    const first = observers.at(-1);
    assert(first && autoLeft === 1, "Bản sao phải cấp đúng một quyền");
    const autoDone = finished(2);
    first.deliver([{ isIntersecting: true }, { isIntersecting: true }]);
    await autoDone;
    assert(calls === 2 && pager.getState().rows.length === 6, "Chỉ một trang tự động");
    assert(autoLeft === 0 && watching === null && first.disconnected, "Hết quyền và đã ngắt");
    first.deliver([{ isIntersecting: true }]);
    first.deliver([{ isIntersecting: true }]);
    await Promise.resolve();
    assert(calls === 2, "Callback cũ không đọc tiếp");
    const manualDone = finished(3);
    ui.next.click();
    await manualDone;
    assert(calls === 3 && pager.getState().rows.length === 9, "Nút thủ công còn dùng được");
    return checks;
  } finally {
    autoLeft = 0; disconnect(); pager?.cancel(); pager = null;
    if (hadOwn) globalThis.IntersectionObserver = original;
    else delete globalThis.IntersectionObserver;
    render(fresh("pages"));
  }
}
```

Kết quả mong đợi trên bản đã sửa: 6 điều kiện. Trên bản gốc cấp hai quyền, kiểm tra thứ hai cố ý FAIL; đây là phép kiểm biến thể, không phải lý do sửa kết quả mong đợi xuống cho qua. Callback shim vẫn được gọi lại sau disconnect để kiểm tra hàng rào danh tính, không mô phỏng hàng đợi native.

### Bài 5

Mô hình tối giản sau kiểm tra hàng rào danh tính, không kiểm tra hình học hoặc lịch giao callback của trình duyệt:

```javascript
function checkOldObserverGate() {
  let current = null;
  let reads = 0;
  const install = () => {
    const observer = {
      disconnected: false,
      disconnect() { this.disconnected = true; },
      deliver(entries) {
        if (current !== observer) return;
        if (entries.some(entry => entry.isIntersecting)) {
          current = null;
          observer.disconnect();
          reads += 1;
        }
      }
    };
    current = observer;
    return observer;
  };
  const old = install();
  old.disconnect(); current = null;
  const next = install();
  old.deliver([{ isIntersecting: true }]);
  if (reads !== 0 || current !== next) throw new Error("Batch cũ đã vượt hàng rào");
  next.deliver([{ isIntersecting: true }, { isIntersecting: true }]);
  next.deliver([{ isIntersecting: true }]);
  if (reads !== 1) throw new Error("Batch hiện tại bị đếm trùng");
  return "PASS observer identity";
}
```

Đoạn này cố tình cho phép observer đã disconnect vẫn bị gọi lại bằng tay. Nó chứng minh phép so `current !== observer` chặn trường hợp đó trong mô hình. Không dùng kết quả để tuyên bố native observer có cùng hàng đợi, timing hay hành vi layout. Demo thật còn kiểm tra mode, phase, token và quyền còn lại trước khi next.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trang có 0 hàng vẫn có thể chưa phải trang cuối? Điều kiện nào được dùng trong hợp đồng bài?
2. Cursor giúp đi tiếp có đồng nghĩa với snapshot bất biến hoặc nhảy tới số trang tùy ý không?
3. Vì sao cả abort và kiểm tra quyền công bố đều cần khi bắt đầu lại giữa một lần đọc?
4. Callback có isIntersecting true có chứng minh người dùng muốn tải thêm hoặc đã đọc hết không?
5. aria-disabled có tự chặn handler và loại nút khỏi thứ tự Tab như disabled không? Cách demo giữ bất biến là gì?
6. Tại sao nút Tắt tự đọc không đồng nghĩa với Dừng lần đọc? Sau lỗi, observer có được tự retry không?

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Độ dài trang và tín hiệu kết thúc là hai dữ kiện khác nhau. Ca empty-middle trả 0 hàng nhưng p6 vẫn tiến; chỉ nextCursor null kết thúc đường đọc của fixture. Đổi quy tắc cần đổi hợp đồng, không suy từ kích thước trang.
2. Không. Consumer chuyển lại token nguyên vẹn; snapshot, thứ tự ổn định, thời hạn và khả năng nhảy là lời hứa riêng. Ví dụ offset trên dữ liệu đổi cho thấy xử lý hàng trùng cũng không khôi phục hàng bỏ sót.
3. Abort yêu cầu dừng công việc khi transport hợp tác. Generation và danh tính job thu hồi quyền commit ngay cả khi Promise cũ vẫn hoàn tất; nếu chỉ hủy thì kết quả cũ có thể còn cơ hội công bố.
4. Không. Observer chỉ cung cấp quan sát giao nhau bất đồng bộ; batch ban đầu và mốc vẫn giao sau đăng ký lại có thể kích hoạt mà không có cuộn mới. Vì thế bài yêu cầu lựa chọn rõ và ngân sách trước khi đọc.
5. Không. ARIA mô tả trạng thái, không tự cài hành vi JavaScript hoặc đổi thứ tự focus. Demo kiểm tra allowed ở handler và bận/phase/token trong controller; hành vi bàn phím và AT phải thử thật riêng.
6. Tắt tự đọc bỏ quyền còn lại và ngắt quan sát, không thu hồi job đã bắt đầu. Dừng lần đọc hủy job và quyền công bố. Lỗi xóa quyền tự động; chỉ thao tác Thử lại có chủ ý mới lặp descriptor vừa lỗi, trong ngân sách còn lại.

</details>

## Checklist trước khi xuất bản

- [ ] Nêu rõ thay trang thay rows còn tải thêm nối rows; kiểm chứng ma trận 3/3/3 so với 3/6/9.
- [ ] Không giải mã/tự tăng cursor; token gắn với đúng phiên, chỉ null là hết trong fixture.
- [ ] Kiểm tra HTTP 200, media JSON, schema và toàn bộ ID trước khi nhận trang.
- [ ] Trang trùng ID, token lặp hoặc title sai bị từ chối nguyên trang; dữ liệu cũ vẫn giữ.
- [ ] Ca trang rỗng giữa vẫn tiến tới p6 và cuối 7 hàng, không bị coi là hết sớm.
- [ ] Retry dùng lại cursor/targetIndex/replace của thao tác lỗi, kể cả Trang trước.
- [ ] Không quá 8 lượt đọc hoặc 12 hàng/phiên; mọi lần thử lỗi đều tính vào lượt.
- [ ] Hủy/đổi phiên chặn cả kết quả thành công lẫn lỗi cũ; không dựa riêng vào transport hợp tác.
- [ ] Batch observer phải đúng danh tính, phase ready, có token và có quyền; trừ quyền trước next.
- [ ] Tự đọc theo đợt hữu hạn, lỗi/end bỏ quyền; tắt tự đọc và hủy job được mô tả khác nhau.
- [ ] Nút thủ công vẫn dùng được khi không có observer; không tuyên bố focus/scroll/AT đạt chỉ từ shim.
- [ ] Tất cả fixture chỉ chạy tại chỗ; ghi riêng kết quả logic và các kiểm thử browser/geometry/keyboard/AT còn NOT_TESTED.

## Chốt phạm vi và tiếp tục thiết kế có chủ đích

Một danh sách đáng tin không chỉ có nút Next. Nó cần một hợp đồng phần dữ liệu, một nơi duy nhất được commit, một điều kiện hết kết quả và một đường đi không phụ thuộc cuộn tự động.

Bản mẫu có giới hạn rõ: dữ liệu nhỏ, nguồn bất biến, không URL phục hồi, không cache trang, không tổng số toàn bộ từ dịch vụ và không ảo hóa. Việc dùng Response tổng hợp không kiểm tra HTTP thật. Các phép tự kiểm chỉ chứng minh logic trên những đầu vào nêu tên; `IntersectionObserver`, Tab, focus, viewport, bfcache và công nghệ hỗ trợ cần kiểm thử thật riêng.

Khi chuyển ý tưởng vào ứng dụng, giữ các ranh giới: adapter kiểm tra dữ liệu, controller giữ trạng thái/token/quyền commit, renderer trình bày. Hãy chọn trải nghiệm thủ công hoạt động trước. Tự tải là phần tăng cường có thể bỏ đi mà người dùng vẫn đọc tiếp được, không phải nơi giữ độc quyền quyền truy cập dữ liệu.

## Tài liệu tham khảo

- [WHATWG Fetch — Response class](https://fetch.spec.whatwg.org/#response-class): API phản hồi tổng hợp và ranh giới với vận chuyển thực tế.
- [W3C — Intersection Observer](https://www.w3.org/TR/intersection-observer/): callback, vùng giao nhau, root/rootMargin, observe và disconnect; đọc đúng trạng thái dự thảo của đặc tả.
- [WHATWG HTML — button](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element): phần tử tương tác và ý nghĩa type của nút.
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): giải thích thông báo trạng thái không cần nhận focus; tài liệu hướng dẫn, không phải chứng nhận demo.
- [WAI-ARIA 1.2 — aria-disabled](https://www.w3.org/TR/wai-aria-1.2/#aria-disabled): ngữ nghĩa trạng thái điều khiển; không thay thế kiểm tra hành vi trong mã.
