# Hỗ trợ liên kết sâu, tải lại trang và phản hồi 404 từ máy chủ

> **Trọng tâm bài học:** kiểm chứng một liên kết sâu ở cả lớp lấy tài liệu lẫn lớp khôi phục giao diện, không chỉ khi bấm trong ứng dụng. **Nguyên tắc cốt lõi:** HTTP status thuộc từng phản hồi cụ thể; URL, danh mục nội dung và ranh giới tài liệu/asset/API phải nhất quán để mở trực tiếp và tải lại có kết quả dự đoán được.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt chuyển nội bộ, mở trực tiếp và tải lại bằng việc chỉ ra có hay không bước lấy tài liệu mới.
- Phân chia trách nhiệm phục vụ tài liệu, định tuyến phía trình duyệt và xác định bài học tồn tại trong một bảng hợp đồng.
- Đối chiếu mã phản hồi với màn hình để phân biệt HTTP `404`, UI not-found sau `200` và lỗi của API/asset.
- Thiết kế các nhánh độc lập cho tập tuyến, asset và API cố định, không fallback mọi URL vào HTML.
- Khôi phục bài, tab và phần nội dung từ URL, đồng thời xử lý tab lạ/lặp, fragment thiếu và dấu gạch cuối theo chính sách.
- Kiểm chứng mô hình ngoại tuyến bằng các ca xác định và ghi rõ phần HTTP, cache, trình duyệt thật chưa được kiểm tra.

Một trang học có thể chạy rất trơn tru khi người dùng bấm trong ứng dụng nhưng thất bại ngay khi họ gửi liên kết cho bạn bè. Người nhận mở `/learn/lessons/dom?tab=example#part-2`, máy chủ không biết đường dẫn đó, và JavaScript của ứng dụng chưa có cơ hội chạy.

Bài này nối hai phần thường bị kiểm thử tách rời: **điều hướng ở trình duyệt** và **phản hồi cho một yêu cầu tài liệu**. Trong ứng dụng JavaScript có DOM, sự kiện, biểu mẫu, Fetch, lưu trữ hay hỗ trợ ngoại tuyến, URL vẫn phải đủ rõ để khôi phục đúng màn hình khi bắt đầu từ một tài liệu mới. Chỉ sửa giao diện sau một lần bấm là chưa đủ.

## 1. Bối cảnh và phạm vi thực hành

**Yêu cầu nền tảng:** hiểu `URL`, `URLSearchParams`, hàm JavaScript, `Map`, `Set`, sự kiện DOM và ý nghĩa khái quát của yêu cầu/phản hồi HTTP.

**Giới hạn:** ví dụ hoàn chỉnh trong bài là mô hình quyết định thuần dữ liệu, chạy bằng một tệp HTML mở trực tiếp. Không dựng máy chủ, không gọi mạng, không triển khai, không ánh xạ URL thành đường dẫn hệ thống tệp. Các số `200` và `404` trong bảng kết quả là **giá trị mô phỏng**, không phải mã trạng thái HTTP của tệp HTML đang mở.

## 2. Một URL, hai điểm bắt đầu rất khác nhau

Xét ứng dụng học đặt dưới tiền tố `/learn/`, có bài DOM và bài sự kiện.

### 2.1. Chuyển nội bộ khi ứng dụng đã chạy

```text
Tài liệu ứng dụng đang có sẵn
  → người dùng chọn bài DOM
  → router cập nhật URL và giao diện
  → cùng tài liệu, trừ khi ứng dụng chủ động điều hướng tài liệu mới
```

Ứng dụng có thể dùng History API để thêm mục lịch sử, rồi tự render. `pushState()` thay đổi mục lịch sử/URL theo các điều kiện của API; nó không phải là thao tác công bố tuyến lên máy chủ. Đó là lý do một URL nhìn đúng trên thanh địa chỉ vẫn chưa chứng minh rằng mở trực tiếp URL đó sẽ thành công. Xem [WHATWG HTML: History API](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface).

Trong tình huống này:

- Khung HTML và JavaScript có thể đã được nạp.
- Dữ liệu có thể đã ở bộ nhớ.
- Một biểu mẫu chưa gửi có thể vẫn còn trong DOM.
- Router có thể biết cách chuyển sang bài mới mà không tạo yêu cầu tài liệu mới.

Ứng dụng vẫn có thể Fetch thêm dữ liệu hoặc tải một mô-đun JavaScript. “Không có yêu cầu tài liệu mới” không có nghĩa là “không có bất kỳ hoạt động mạng nào”.

### 2.2. Mở trực tiếp, mở trong thẻ mới hoặc tải lại

```text
Người dùng mở URL sâu
  → trình duyệt cần có tài liệu cho URL đó
  → máy chủ hoặc lớp phục vụ tài nguyên quyết định phản hồi
  → nếu có tài liệu ứng dụng: JavaScript khởi động
  → đọc URL hiện tại, khôi phục màn hình
```

Đây là điểm bắt đầu lạnh: không được giả định đã ghé trang chủ trước, đã có đối tượng router hay đã có dữ liệu trong RAM. Trình duyệt có thể dùng cache và các cơ chế điều hướng khác; không phải lần điều hướng nào cũng bắt buộc đi tới mạng. Điều quan trọng là **hợp đồng phục vụ URL** phải đúng khi cần lấy lại tài liệu. [WHATWG HTML: điều hướng](https://html.spec.whatwg.org/multipage/browsing-the-web.html#navigate) mô tả việc điều hướng và các trường hợp cùng tài liệu.

Bài kiểm tra có giá trị là:

> Nếu không mang theo bộ nhớ JavaScript của lần truy cập trước, URL này có mở được đúng tài nguyên và khôi phục được màn hình dự định không?

Đừng kiểm tra bằng cách chỉ bấm từ trang chủ rồi kết luận “deep link đã ổn”.

### 2.3. Bảng trách nhiệm

| Thành phần | Quyết định chính | Không tự bảo đảm được |
|---|---|---|
| Lớp phục vụ HTTP | URL yêu cầu nhận loại tài nguyên nào, mã trạng thái nào | Màn hình tương tác cuối cùng sau khi JavaScript chạy |
| Router phía trình duyệt | Chọn màn hình từ URL, xử lý chuyển nội bộ | Thay mã HTTP của tài liệu đã được nhận |
| Lớp dữ liệu | Bài học có tồn tại, còn công bố hay tải được không | Tuyến máy chủ và đường dẫn asset có đúng không |
| Mã khởi động | Đọc URL lúc đầu và dựng lại trạng thái | Khôi phục dữ liệu chỉ từng nằm trong RAM |
| Giao diện lỗi | Giải thích vấn đề và giúp người học đi tiếp | Biến một phản hồi `200` trước đó thành `404` |

## 3. Phân tích hợp đồng URL trước khi viết router

URL minh họa:

```text
https://learning.example/learn/lessons/dom?tab=example#part-2
                         └── pathname ──┘ └─ query ─┘ └fragment
```

`learning.example` chỉ dùng làm địa chỉ minh họa. Không cần truy cập tên miền này.

### 3.1. Pathname định danh tài nguyên chính

- `/learn/`: trang danh sách.
- `/learn/lessons/dom`: bài DOM.
- `/learn/lessons/events`: bài sự kiện.
- `/learn/assets/app.v1.js`: tài nguyên JavaScript công khai.
- `/api/catalog`: API minh họa, không phải màn hình ứng dụng.

Đây là các nhóm khác nhau. Không được áp dụng quy tắc “trả HTML của ứng dụng” cho mọi nhóm chỉ vì tất cả đều là URL cùng website.

Cũng cần quyết định `/learn/lessons/dom` và `/learn/lessons/dom/` có tương đương không. Bài thực hành chọn **không tương đương**, tuyến có dấu gạch cuối không có trong danh mục thì không tìm thấy. Một hệ thống khác có thể chuyển hướng về dạng chuẩn; đó phải là quyết định có chủ ý, không phụ thuộc tình cờ vào nơi triển khai.

### 3.2. Query mang trạng thái giao diện có thể chia sẻ

Trong bài, `tab=notes` và `tab=example` là hai giá trị hợp lệ. Khi không có `tab`, ứng dụng dùng `notes`.

Cần quy định cả giá trị lạ và tham số lặp. Ví dụ chính sách của bài:

| Query | Tab được chọn | Cách giải thích |
|---|---|---|
| Không có `tab` | `notes` | Giá trị mặc định |
| `?tab=example` | `example` | Giá trị hợp lệ |
| `?tab=other` | `notes` | Giá trị ngoài tập cho phép |
| `?tab=notes&tab=example` | `notes` | Tham số lặp, dùng mặc định |
| `?source=bookmark` | `notes` | Tham số khác không điều khiển tab |

Đây là chính sách sản phẩm, không phải quy tắc bắt buộc của HTTP. Bạn có thể chọn báo tham số không hợp lệ thay vì mặc định, miễn hành vi được mô tả và kiểm thử.

### 3.3. Fragment là trạng thái phía trình duyệt

Với `#part-2`, ứng dụng muốn chỉ đến phần thứ hai của bài. Fragment không nằm trong yêu cầu HTTP gửi đi. Vì vậy máy chủ không thể chọn giữa hai bài chỉ bằng `#part-1` và `#part-2`. Điều này được nêu trong [RFC 9110, mục 17.11](https://www.rfc-editor.org/rfc/rfc9110.html#section-17.11).

```js
const u = new URL(
  "/learn/lessons/dom?tab=example#part-2",
  "https://learning.example"
);

console.log(u.pathname);             // /learn/lessons/dom
console.log(u.search);               // ?tab=example
console.log(u.hash);                 // #part-2
console.log(u.pathname + u.search);  // Đích yêu cầu trong mô hình, không có #
```

Mã khởi động phải dựng nội dung trước khi xử lý mục tiêu fragment nếu phần đó chỉ xuất hiện sau render. Nếu mục tiêu không tồn tại, đừng cuộn tới một phần khác rồi giả vờ đã tìm đúng. Trong mô hình, ứng dụng ghi nhận “không có phần tương ứng”; nó không thật sự cuộn trang.

### 3.4. Trạng thái nào không thể khôi phục chỉ từ URL?

Một bản nháp nhập liệu chưa lưu, kết quả ngẫu nhiên đang giữ trong biến và đối tượng DOM không tự xuất hiện lại sau tải lại. Hãy phân loại:

- **URL:** bài đang xem, bộ lọc, tab, mục nội dung muốn chia sẻ.
- **Dữ liệu có nguồn bền vững:** bài học, quyền truy cập, trạng thái lưu đã xác nhận.
- **Trạng thái tạm:** hộp thoại đang mở, giá trị chưa lưu, con trỏ kéo thả.

URL là đầu vào để dựng lại màn hình, không phải bản chụp toàn bộ ứng dụng. Không đưa bí mật hay dữ liệu cá nhân vào URL chỉ để việc khôi phục dễ hơn.

## 4. Hai chiến lược phục vụ tài liệu hợp lệ

Không có một cấu hình fallback đúng cho mọi ứng dụng. Trước tiên phải biết máy chủ biết được những gì về tài nguyên.

### 4.1. Danh mục tuyến đã công bố

Máy chủ hoặc bước xuất bản có danh mục bài học:

```text
/learn/                  → 200, HTML
/learn/lessons/dom       → 200, HTML
/learn/lessons/events    → 200, HTML
/learn/lessons/missing   → 404, HTML giải thích không tìm thấy
```

HTML có thể được tạo sẵn, render phía máy chủ hoặc là khung ứng dụng gắn với tuyến đã xác thực. Bài này không phụ thuộc công nghệ tạo HTML.

Ưu điểm là phản hồi tài liệu có thể thể hiện việc bài có tồn tại ngay từ đầu. Đổi lại, danh mục tuyến và dữ liệu xuất bản phải được cập nhật nhất quán. Đừng duy trì thủ công hai danh sách lớn rồi bỏ quên một phía.

### 4.2. Khung ứng dụng cho một vùng tuyến đã xác định

Một SPA có thể phục vụ khung ứng dụng cho vùng tuyến của nó. Sau khi khởi động, router/lớp dữ liệu mới biết bản ghi cần tìm có tồn tại hay không.

```text
Mở /learn/lessons/missing
  → lớp phục vụ trả khung HTML: 200
  → router nhận dạng dạng tuyến bài học
  → không có bài tương ứng
  → giao diện “Không tìm thấy bài học”
```

Kết quả trên là **giao diện không tìm thấy sau một phản hồi tài liệu 200**, không phải HTTP404. Đó có thể là giới hạn được chấp nhận của kiến trúc SPA. Nếu yêu cầu sản phẩm là phản hồi tài liệu phải phản ánh đúng việc không có bài, cần đưa quyết định đó vào lớp có quyền tạo phản hồi: máy chủ, lớp render hoặc quy trình xuất bản.

Không sửa bằng cách đổi `document.title` thành “404”. JavaScript trong trang không thể sửa lại mã trạng thái của phản hồi tài liệu đã nhận.

### 4.3. Fallback phải có ranh giới

Trong ứng dụng minh họa, chính sách được chia thành các nhánh độc lập:

1. Asset công khai đã biết: trả asset đúng kiểu.
2. Asset công khai không có: trả lỗi tài nguyên, không trả khung HTML.
3. API đã biết: trả kiểu dữ liệu của API.
4. Tuyến tài liệu thuộc ứng dụng: xét chiến lược đã chọn.
5. URL còn lại: không tìm thấy, không tự đổi thành trang chủ.

Ví dụ ngoại tuyến bên dưới chỉ nhận **các ca cố định trong danh sách**. Nó không tạo bộ phục vụ tệp, không suy ra tên tệp từ URL và không phải mẫu cấu hình máy chủ để sao chép đưa lên production.

Một URL có đuôi `.js` chỉ là biểu hiện thường gặp, không phải cách phân loại tài nguyên đáng tin cậy duy nhất. Hãy dùng namespace và danh mục tài nguyên đã thiết kế. API cũng cần giữ hợp đồng riêng, kể cả khi nội dung lỗi của nó là JSON.

### 4.4. Sơ đồ quyết định của phòng thí nghiệm

Sơ đồ mô tả **hàm JavaScript của mô hình**, không phải thuật toán điều hướng đầy đủ của trình duyệt hay một cấu hình máy chủ. Mã `200`/`404` tại đây là metadata mô phỏng; nhánh chuyển nội bộ không sinh metadata phản hồi tài liệu.

```mermaid
flowchart TD
  A["Chọn một ca cố định và thao tác"] --> B{"Chuyển nội bộ?"}
  B -->|Có| C{"Ca tài liệu?"}
  C -->|Không| D["Thông báo lựa chọn không phù hợp; giữ kết quả cũ"]
  C -->|Có| E["Bỏ bước phục vụ; server = null"]
  B -->|Không| F["Tạo yêu cầu mô hình: pathname và query"]
  F --> G{"Asset hoặc API cố định?"}
  G -->|Có| H["Chọn metadata riêng; client = null"]
  G -->|Không| I{"Home hoặc bài đã công bố?"}
  I -->|Có| J["Khung ứng dụng mô hình 200"]
  I -->|Không| K{"Chính sách shell và tuyến trong tập cố định?"}
  K -->|Có| J
  K -->|Không| L["Tài liệu mô hình 404 và trang lỗi"]
  J --> M{"Có dữ liệu bài hoặc home?"}
  E --> M
  M -->|Có| N["Dựng màn hình từ URL, tab và fragment"]
  M -->|Không| O["UI not-found; không sửa status đã có"]
```

Nhánh asset/API kết thúc mà không khởi động router giao diện. Với bài thiếu nhưng thuộc `SHELL_PATHS`, đường đi qua J rồi O giải thích chính xác vì sao có thể thấy UI not-found sau metadata `200`.

## 5. HTTP404 và màn hình không tìm thấy là hai quan sát riêng

Theo [RFC 9110, mục 15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.5), `404` biểu thị không có biểu diễn hiện tại được tìm thấy cho tài nguyên đích, hoặc máy chủ không muốn tiết lộ sự tồn tại của nó. Mã này không tự khẳng định sự vắng mặt là vĩnh viễn.

Ở bài này, chúng ta chỉ xét dữ liệu học công khai bị thiếu. Không suy diễn trạng thái đăng nhập hay quyền truy cập từ ví dụ.

| Tình huống | Mã phản hồi tài liệu | Giao diện | Kết luận |
|---|---:|---|---|
| Bài DOM tồn tại | 200 | Bài DOM | Thành công theo hợp đồng |
| Bài thiếu, máy chủ biết danh mục | 404 | Trang lỗi hữu ích | HTTP404 và UI không tìm thấy cùng đúng |
| Bài thiếu, khung SPA được trả trước | 200 | Router báo không tìm thấy | UI không tìm thấy, không phải HTTP404 |
| Chuyển nội bộ tới bài thiếu | Không tạo phản hồi tài liệu mới | Router báo không tìm thấy | Không có mã HTTP mới để gọi là “404 của lần bấm” |
| Asset thiếu | 404 cho asset | Ứng dụng có thể không khởi động | Không được che bằng HTML200 |
| API tìm bài trả 404 | Có thể tài liệu vẫn là 200 | Ứng dụng báo thiếu bài | 404 của yêu cầu API không phải 404 của tài liệu |

Một trang lỗi HTML có thể đẹp và vẫn mang mã `404`. Ngược lại, giao diện đỏ với chữ lớn “404” vẫn có thể được gửi trong phản hồi `200`. Hãy kiểm tra cả **trạng thái phản hồi** lẫn **nội dung hiển thị**.

404 cũng có thể được cache theo cơ chế heuristic nếu không có chỉ dẫn khác; đừng mặc định “lỗi thì không bao giờ cache”. Quyết định cache phải phù hợp thời gian xuất bản và khả năng một URL sắp xuất hiện. Tham khảo cùng [RFC 9110, mục 15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.5). Trong mô hình, phản hồi HTML dùng nhãn `no-store` chỉ để loại bớt biến số; đây không phải khuyến nghị cache chung cho mọi website.

## 6. Asset tương đối: nguyên nhân khiến chỉ URL sâu bị hỏng

Giả sử tài liệu có URL:

```text
https://learning.example/learn/lessons/dom
```

Nếu HTML tham chiếu `assets/app.v1.js`, đường dẫn tương đối được giải theo base URL của tài liệu, không theo “thư mục mã nguồn mà lập trình viên đang nghĩ tới”.

```js
const deep = "https://learning.example/learn/lessons/dom";

console.log(new URL("assets/app.v1.js", deep).pathname);
// /learn/lessons/assets/app.v1.js

console.log(new URL("/learn/assets/app.v1.js", deep).pathname);
// /learn/assets/app.v1.js

console.log(new URL("/assets/app.v1.js", deep).pathname);
// /assets/app.v1.js
```

Dòng cuối neo ở gốc origin, **không tự thêm tiền tố triển khai `/learn/`**. Cả ba kết quả đều cần được đối chiếu với vị trí phục vụ thực tế.

WHATWG định nghĩa việc phân giải URL tương đối với base và cách xác định base URL của tài liệu. Xem [URL Standard: URL API](https://url.spec.whatwg.org/#api) và [HTML: document base URLs](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#document-base-urls).

Quy trình thiết kế nên là:

1. Chọn tiền tố triển khai, chẳng hạn `/learn/`.
2. Sinh tham chiếu asset theo tiền tố đó bằng cơ chế build/phục vụ được kiểm soát.
3. Mở một tuyến sâu ngay từ đầu để kiểm tra.
4. Quan sát yêu cầu cho JavaScript, CSS và ảnh.
5. Xác nhận asset thiếu không bị thay bằng HTML của ứng dụng.

`<base href="/learn/">` có thể đổi cách phân giải nhiều URL tương đối trong tài liệu. Nó không chỉ sửa một tệp script, không tự cấu hình tuyến máy chủ và không phải giải pháp mặc định cho mọi bản triển khai. Cần xét tác động đến liên kết, biểu mẫu và các tham chiếu khác trước khi dùng.

## 7. Ví dụ hoàn chỉnh: phòng thí nghiệm điều hướng ngoại tuyến

### 7.1. Điều cần quan sát

Ví dụ có hai lớp hàm thuần:

- `modelServer()`: chọn metadata phản hồi từ pathname/query và chính sách.
- `restoreClient()`: dựng trạng thái giao diện từ URL đầy đủ và danh mục bài.

Ba nút điều khiển biểu diễn ba cách bắt đầu:

- **Chuyển nội bộ:** giả định đã có khung ứng dụng, không gọi `modelServer()`.
- **Mở trực tiếp:** gọi lớp phục vụ mô hình, rồi khởi động client nếu nhận khung.
- **Tải lại địa chỉ mô hình:** dùng lại địa chỉ đã mở, không dùng lựa chọn mới chưa mở trong danh sách.

Để nhìn rõ trạng thái của từng lớp, ví dụ in riêng `server` và `client`. Mọi kết quả đều bằng văn bản; URL không được gắn thành liên kết tự điều hướng.

### 7.2. Cách chạy

Lưu đoạn dưới thành một tệp HTML do bạn tự chọn, rồi mở bằng trình duyệt. Không cần cài thư viện hay chạy lệnh triển khai. Thao tác chọn/nút chỉ thay đổi mô hình trong bộ nhớ. **Tải lại thật tệp HTML sẽ đặt lại toàn bộ phòng thí nghiệm**; nút tải lại trong ví dụ chỉ mô phỏng việc khởi động lại ứng dụng ở URL đã chọn.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Mô hình liên kết sâu và 404</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 0; color: #142235; }
    main { max-width: 64rem; margin: auto; padding: 1.25rem; }
    h1, h2 { line-height: 1.25; }
    label { display: block; margin-top: 1rem; font-weight: 650; }
    select, button { font: inherit; max-width: 100%; padding: .55rem; }
    select { width: 100%; }
    button { margin: .7rem .4rem .2rem 0; cursor: pointer; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef3f8;
          padding: 1rem; border: 1px solid #b9c9d8; }
    .note { border-left: .3rem solid #265d9b; padding-left: .8rem; }
    :focus-visible { outline: .2rem solid #9a5200; outline-offset: .2rem; }
  </style>
</head>
<body>
<main>
  <h1>Liên kết sâu, tải lại và 404</h1>
  <p class="note">Phòng thí nghiệm ngoại tuyến. Không phát sinh yêu cầu HTTP.
    Các mã trạng thái bên dưới chỉ là dữ liệu mô phỏng.</p>

  <label for="policy">Chính sách của lớp phục vụ mô hình</label>
  <select id="policy">
    <option value="registry">Danh mục bài đã công bố</option>
    <option value="shell">Khung SPA cho tập tuyến cố định</option>
  </select>

  <label for="scenario">Ca kiểm tra cố định</label>
  <select id="scenario"></select>
  <div>
    <button id="inside" type="button">Chuyển nội bộ</button>
    <button id="direct" type="button">Mở trực tiếp</button>
    <button id="reload" type="button">Tải lại địa chỉ mô hình</button>
  </div>

  <p id="notice" role="status"></p>
  <h2>Địa chỉ và kết quả hiện tại</h2>
  <pre id="result"></pre>
  <h2>Lịch sử quan sát gần nhất</h2>
  <pre id="trace"></pre>
  <h2>Tự đối chiếu logic</h2>
  <p>Kiểm tra hàm mô hình, không kiểm tra một máy chủ HTTP thật.</p>
  <button id="check" type="button">Chạy tự kiểm tra mô hình</button>
  <pre id="checks"></pre>
</main>

<script>
"use strict";

// Chỉ phân tích URL; không truy cập tên miền này.
const ORIGIN = "https://learning.example";
const LESSONS = new Map([
  ["/learn/lessons/dom", { title: "DOM", sections: ["part-1", "part-2"] }],
  ["/learn/lessons/events", { title: "Sự kiện", sections: ["part-1"] }]
]);

const ASSETS = new Map([
  ["/learn/assets/app.v1.js", {
    type: "text/javascript", resource: "public-js-v1"
  }],
  ["/learn/assets/app.v1.css", {
    type: "text/css", resource: "public-css-v1"
  }]
]);

// Đây là tập hữu hạn minh họa một vùng tuyến, không phải wildcard.
const SHELL_PATHS = new Set([
  "/learn/",
  "/learn/lessons/dom",
  "/learn/lessons/events",
  "/learn/lessons/missing"
]);

const CASES = [
  { id: "home", label: "Danh sách bài", kind: "document", url: "/learn/" },
  { id: "dom", label: "Bài DOM + tab + fragment", kind: "document",
    url: "/learn/lessons/dom?tab=example#part-2" },
  { id: "events", label: "Bài sự kiện", kind: "document",
    url: "/learn/lessons/events?tab=notes#part-1" },
  { id: "missing", label: "Bài không có trong danh mục", kind: "document",
    url: "/learn/lessons/missing" },
  { id: "unknown", label: "Tuyến không thuộc vùng ứng dụng", kind: "document",
    url: "/learn/no-such-page" },
  { id: "invalid", label: "Tab lạ và fragment không có", kind: "document",
    url: "/learn/lessons/dom?tab=other#missing" },
  { id: "duplicate", label: "Tab bị lặp", kind: "document",
    url: "/learn/lessons/dom?tab=notes&tab=example" },
  { id: "slash", label: "Dấu gạch cuối chưa được công bố", kind: "document",
    url: "/learn/lessons/dom/" },
  { id: "js", label: "Asset JavaScript có trong danh mục", kind: "asset",
    url: "/learn/assets/app.v1.js" },
  { id: "css", label: "Asset CSS có trong danh mục", kind: "asset",
    url: "/learn/assets/app.v1.css" },
  { id: "asset-missing", label: "Asset không tồn tại", kind: "asset",
    url: "/learn/assets/missing.js" },
  { id: "api", label: "API có nhánh riêng", kind: "api",
    url: "/api/catalog" },
  { id: "api-missing", label: "API không có", kind: "api",
    url: "/api/missing" }
];

function getCase(id) {
  const item = CASES.find(function (entry) { return entry.id === id; });
  if (!item) throw new Error("Chỉ nhận mã ca đã định nghĩa.");
  return item;
}

function getURL(id) {
  return new URL(getCase(id).url, ORIGIN);
}

function requestFor(url) {
  // Không mang fragment sang lớp yêu cầu.
  return { pathname: url.pathname, search: url.search };
}

function reply(status, type, resource, cache) {
  // Object thường, KHÔNG phải đối tượng Response của Fetch.
  return { status: status, contentType: type, resource: resource,
    cacheControl: cache };
}

function modelServer(request, policy) {
  if (policy !== "registry" && policy !== "shell") {
    throw new Error("Chính sách mô hình không hợp lệ.");
  }
  const path = request.pathname;
  const asset = ASSETS.get(path);
  if (asset) {
    return reply(200, asset.type, asset.resource,
      "public, max-age=31536000, immutable");
  }
  // Nhánh thiếu asset cố định, không suy ra đường dẫn tệp.
  if (path === "/learn/assets/missing.js") {
    return reply(404, "text/plain", "asset-not-found", "no-store");
  }
  if (path === "/api/catalog") {
    return reply(200, "application/json", "catalog-data", "no-store");
  }
  if (path === "/api/missing") {
    return reply(404, "application/json", "api-not-found", "no-store");
  }
  const published = path === "/learn/" || LESSONS.has(path);
  const allowShell = policy === "shell" && SHELL_PATHS.has(path);
  if (published || allowShell) {
    return reply(200, "text/html", "application-shell", "no-store");
  }
  return reply(404, "text/html", "document-not-found", "no-store");
}

function restoreClient(url) {
  if (url.pathname === "/learn/") {
    return { screen: "catalog", title: "Danh sách bài", tab: null,
      section: null, note: "Dựng từ URL, không cần phiên trước." };
  }
  const lesson = LESSONS.get(url.pathname);
  if (!lesson) {
    return { screen: "not-found", title: "Không tìm thấy bài học",
      tab: null, section: null, note: "Đây là kết luận của client." };
  }

  const tabs = url.searchParams.getAll("tab");
  const valid = tabs.length === 1 &&
    (tabs[0] === "notes" || tabs[0] === "example");
  const tab = valid ? tabs[0] : "notes";
  const sectionName = url.hash.slice(1);
  const section = lesson.sections.includes(sectionName) ? sectionName : null;
  const notes = [];
  if (tabs.length === 0) notes.push("Tab mặc định.");
  else if (!valid) notes.push("Tab lạ hoặc lặp: dùng notes.");
  if (sectionName && !section) notes.push("Không có phần tương ứng với fragment.");
  return { screen: "lesson", title: lesson.title, tab: tab,
    section: section, note: notes.join(" ") || "Khôi phục đủ trạng thái URL." };
}

function openCold(id, policy) {
  const url = getURL(id);
  const request = requestFor(url);
  const server = modelServer(request, policy);
  let client = null;
  if (server.resource === "application-shell") {
    client = restoreClient(url);
  } else if (server.resource === "document-not-found") {
    client = { screen: "server-error-page", title: "Không tìm thấy tài liệu",
      note: "Trang lỗi được gửi cùng mã 404 trong mô hình." };
  }
  return { mode: "khởi động từ tài liệu", address: url.href,
    requestTarget: request.pathname + request.search,
    server: server, client: client };
}

function openInside(id) {
  const item = getCase(id);
  if (item.kind !== "document") {
    throw new Error("Ca asset/API không phải chuyển màn hình ứng dụng.");
  }
  const url = getURL(id);
  return { mode: "chuyển nội bộ trong khung ứng dụng đã có",
    address: url.href, requestTarget: null, server: null,
    client: restoreClient(url) };
}

function testModel() {
  const checks = [];
  function check(name, pass) { checks.push({ name: name, pass: Boolean(pass) }); }
  const dom = openCold("dom", "registry");
  check("Tuyến sâu có tài liệu", dom.server.status === 200);
  check("Query dựng đúng tab", dom.client.tab === "example");
  check("Fragment ở client", dom.client.section === "part-2");
  check("Fragment không vào yêu cầu", !dom.requestTarget.includes("#"));
  const strictMissing = openCold("missing", "registry");
  check("Danh mục phát hiện bài thiếu", strictMissing.server.status === 404 &&
    strictMissing.client.screen === "server-error-page");
  const shellMissing = openCold("missing", "shell");
  check("Shell200 khác UI not-found", shellMissing.server.status === 200 &&
    shellMissing.client.screen === "not-found");
  const internal = openInside("missing");
  check("Chuyển nội bộ không có phản hồi mới", internal.server === null &&
    internal.client.screen === "not-found");
  const asset = openCold("asset-missing", "shell");
  check("Asset thiếu không nhận HTML", asset.server.status === 404 &&
    asset.server.contentType === "text/plain" && asset.client === null);
  const api = openCold("api", "shell");
  check("API không bị biến thành HTML", api.server.contentType === "application/json" &&
    api.client === null);
  check("API thiếu có lỗi riêng", openCold("api-missing", "shell").server.status === 404);
  check("Tuyến ngoài tập shell vẫn 404", openCold("unknown", "shell").server.status === 404);
  check("Không tự đồng nhất dấu gạch cuối", openCold("slash", "registry").server.status === 404);
  const invalid = openCold("invalid", "registry").client;
  check("Tab lạ về mặc định, không đoán fragment", invalid.tab === "notes" &&
    invalid.section === null);
  check("Tham số tab lặp có chính sách", openCold("duplicate", "registry").client.tab === "notes");
  check("Khôi phục lặp lại có cùng kết quả",
    JSON.stringify(openCold("dom", "registry")) === JSON.stringify(dom));
  return checks;
}

// Gắn giao diện. Phần phía trên có thể kiểm tra độc lập với DOM.
const elements = {
  policy: document.getElementById("policy"),
  scenario: document.getElementById("scenario"),
  result: document.getElementById("result"),
  trace: document.getElementById("trace"),
  notice: document.getElementById("notice"),
  checks: document.getElementById("checks")
};

for (const item of CASES) {
  const option = document.createElement("option");
  option.value = item.id;
  option.textContent = item.label + " — " + item.url;
  elements.scenario.append(option);
}
elements.scenario.value = "dom";
let currentId = "dom";
const historyLines = [];

function show(mode) {
  const id = mode === "reload" ? currentId : elements.scenario.value;
  const item = getCase(id);
  if (mode === "inside" && item.kind !== "document") {
    elements.notice.textContent = "Chọn ca tài liệu để chuyển nội bộ; " +
      "asset và API có thể xem bằng Mở trực tiếp.";
    return;
  }
  const result = mode === "inside" ? openInside(id) :
    openCold(id, elements.policy.value);
  currentId = id;
  result.action = mode;
  elements.result.textContent = JSON.stringify(result, null, 2);
  const status = result.server ? String(result.server.status) : "không có HTTP mới";
  historyLines.unshift(mode + " | " + elements.policy.value + " | " +
    item.url + " | " + status);
  historyLines.length = Math.min(historyLines.length, 8);
  elements.trace.textContent = historyLines.join("\n");
  elements.notice.textContent = "Đã cập nhật mô hình; không có yêu cầu mạng. " +
    "Địa chỉ đang mở: " + item.url;
}

document.getElementById("inside").addEventListener("click", function () { show("inside"); });
document.getElementById("direct").addEventListener("click", function () { show("direct"); });
document.getElementById("reload").addEventListener("click", function () { show("reload"); });
document.getElementById("check").addEventListener("click", function () {
  const checks = testModel();
  elements.checks.textContent = checks.map(function (item) {
    return (item.pass ? "PASS " : "FAIL ") + item.name;
  }).join("\n");
});
show("direct");
</script>
</body>
</html>
```

### 7.3. Lần quan sát thứ nhất: bài có thật

Chọn chính sách **Danh mục bài đã công bố**, chọn **Bài DOM + tab + fragment**, bấm **Mở trực tiếp**.

Kết quả chính:

```json
{
  "requestTarget": "/learn/lessons/dom?tab=example",
  "server": {
    "status": 200,
    "contentType": "text/html",
    "resource": "application-shell",
    "cacheControl": "no-store"
  },
  "client": {
    "screen": "lesson",
    "title": "DOM",
    "tab": "example",
    "section": "part-2",
    "note": "Khôi phục đủ trạng thái URL."
  }
}
```

Đọc theo thứ tự:

1. Đích yêu cầu không có fragment.
2. Lớp phục vụ biết tuyến và chọn khung tài liệu.
3. Client dùng URL đầy đủ để dựng tab và phần nội dung.
4. Không dùng một biến “bài trước đó” để suy đoán URL hiện tại.

Bấm **Tải lại địa chỉ mô hình**. Trạng thái bài/tab/phần vẫn phải như cũ vì các hàm dựng nó từ URL và danh mục cố định. Lịch sử quan sát thay đổi là bình thường; nó là công cụ quan sát của phòng thí nghiệm, không phải dữ liệu bài học được khôi phục.

### 7.4. Lần quan sát thứ hai: cùng bài thiếu, khác lớp biết lỗi

Chọn **Bài không có trong danh mục**.

- Ở chính sách danh mục: `server.status` là `404`, `client.screen` là `server-error-page`. Đây là trang lỗi tài liệu được mô hình hóa.
- Ở chính sách khung SPA: `server.status` là `200`, `client.screen` là `not-found`. Client mới kết luận không có bài.
- Bấm **Chuyển nội bộ**: `server` là `null`. Mô hình không tạo phản hồi tài liệu, nên không có mã trạng thái mới.

`null` trong ca chuyển nội bộ không có nghĩa là lỗi mạng hay HTTP0. Nó chỉ biểu diễn “không thực hiện bước yêu cầu tài liệu” trong mô hình.

Đổi lựa chọn trong danh sách nhưng chưa bấm mở, rồi bấm **Tải lại địa chỉ mô hình**. Kết quả vẫn dùng địa chỉ đang mở trước đó. Đây là sự khác nhau giữa **đích đang cân nhắc** và **URL hiện tại**.

### 7.5. Lần quan sát thứ ba: asset và API không phải màn hình

Chọn **Asset không tồn tại**, bấm **Mở trực tiếp**, thử cả hai chính sách.

Kết quả luôn là `404`, `text/plain`, `client: null`. Bộ định tuyến ứng dụng không được dùng để render một tài nguyên JavaScript bị thiếu.

Tiếp tục với API:

- `/api/catalog` có nhánh JSON riêng.
- `/api/missing` có lỗi JSON riêng.
- Không ca nào khởi động giao diện ứng dụng.

Mô hình không thật sự tải/chạy JavaScript từ asset và không thật sự parse một phản hồi API. Nó chỉ kiểm tra quyết định chọn tài nguyên. Để kiểm tra MIME, thực thi script, header và mạng, phải dùng môi trường HTTP thật sau này.

### 7.6. Vì sao tách hàm thuần và DOM?

Nếu logic phục vụ, giải mã URL và cập nhật giao diện dính vào cùng một callback, rất khó biết lỗi nằm ở đâu. Việc tách lớp giúp viết các khẳng định nhỏ:

```js
const missing = openCold("missing", "shell");
console.assert(missing.server.status === 200);
console.assert(missing.client.screen === "not-found");

const asset = openCold("asset-missing", "shell");
console.assert(asset.server.status === 404);
console.assert(asset.server.contentType !== "text/html");

const internal = openInside("dom");
console.assert(internal.server === null);
console.assert(internal.client.tab === "example");
```

Các khẳng định này thuộc phạm vi hàm mô hình. Chúng không chứng minh máy chủ/CDN của bạn đang trả đúng status. Không đổi tên bài tự kiểm tra thành “HTTP integration test” khi nó chưa gửi yêu cầu HTTP.

### 7.7. Phân tích thiết kế và điều kiện nghiệm thu của sản phẩm

**Kịch bản đầu-cuối:** người học nhận URL `/learn/lessons/dom?tab=example#part-2` mà chưa từng mở danh sách. Đầu vào gồm hai bài công khai trong `LESSONS`, hai asset trong `ASSETS`, tập shell hữu hạn và chính sách do người thử chọn; đầu ra là JSON có địa chỉ, đích yêu cầu mô hình, metadata phục vụ và trạng thái client, cộng lịch sử tối đa tám dòng. Dùng lại URL bằng nút tải lại mô hình phải cho cùng bài/tab/phần, bất kể ô chọn đang trỏ tới ca nào chưa mở.

| Quyết định | Vì sao chọn | Cách đối chiếu và nhánh biên |
|---|---|---|
| Dùng danh mục cố định thay cho suy ra tệp từ URL | Giới hạn bài học vào hợp đồng tài nguyên và giữ phòng thí nghiệm hoàn toàn ngoại tuyến | `getCase()` từ chối mã ca không có; không có bước đọc tệp hoặc gửi yêu cầu từ chuỗi URL |
| Tách `modelServer()` khỏi `restoreClient()` | Quan sát được nơi phát hiện thiếu bài, không trộn metadata phản hồi với màn hình | `missing/registry` cho trang lỗi mô hình `404`; `missing/shell` cho `200` rồi UI not-found; chuyển nội bộ cho `server: null` |
| Giữ `currentId` riêng với lựa chọn đang cân nhắc | Tải lại phải dùng địa chỉ hiện hành chứ không lén mở địa chỉ mới | Mở DOM, chọn Events nhưng chưa mở, rồi tải lại mô hình: vẫn DOM; chính sách phục vụ hiện chọn vẫn là đầu vào lần tính lại |
| Lấy tab từ `getAll()` và fragment từ tập phần có thật | Có quyết định rõ khi URL cũ hoặc không đúng chính sách, không đoán trạng thái từ phiên trước | Tab lạ/lặp về notes; fragment thiếu cho `section: null` kèm giải thích, không giả vờ cuộn đúng |
| Chỉ ghi kết quả bằng `textContent` | Chuỗi địa chỉ được xem như dữ liệu quan sát, không trở thành HTML hay thao tác điều hướng | Asset/API không được chuyển nội bộ; thông báo giải thích và kết quả trước đó được giữ nguyên |

Như vậy sản phẩm hoàn chỉnh là **phòng thí nghiệm quyết định** chứ không phải router production. Kiểm tra bất biến đầu ra ở trên là nghiệm thu mô hình; status HTTP, phản hồi cache, quá trình tải script, tiêu điểm và cuộn thật vẫn cần một đợt xác minh riêng khi có ứng dụng/môi trường được phép.

## 8. Từ mô hình tới bản triển khai: cần giữ bất biến nào?

Bài không yêu cầu triển khai, nhưng thiết kế chỉ có ý nghĩa khi bạn biết phải kiểm chứng gì ở nơi phục vụ thật.

### 8.1. Bất biến tuyến và dữ liệu

Với cùng một URL hợp lệ:

```text
Mở trực tiếp
Tải lại
Mở trong thẻ mới
Đi tới từ danh sách
            ↓
Cùng bài, cùng tab đã chia sẻ, cùng mục nội dung nếu còn tồn tại
```

Trạng thái tạm không chia sẻ được không cần giống nhau. Ví dụ một hộp thoại trợ giúp đang mở không phải lúc nào cũng phải được mã hóa vào URL.

Nội dung cũng có thể thay đổi giữa hai lần truy cập. Nếu bài đã bị gỡ, việc nhận trạng thái không tìm thấy theo hợp đồng mới là đúng; không được yêu cầu cache cũ giả vờ rằng bài vẫn còn.

### 8.2. Bất biến tài nguyên

- Tài liệu nhận HTML đúng tuyến.
- JavaScript nhận JavaScript, không nhận khung HTML “thành công”.
- CSS nhận CSS.
- API giữ loại dữ liệu và trạng thái riêng.
- Tuyến ngoài vùng được phục vụ không bị tự động biến thành ứng dụng.
- Một deployment dưới `/learn/` không được giả định các asset nằm ở `/assets/`.

Không cần viết bộ suy đoán đường dẫn tệp từ URL để thỏa các điều này. Cấu hình hạ tầng nên dựa trên tuyến và tài nguyên được công bố, theo cơ chế chính thức của nơi triển khai.

### 8.3. Bất biến khởi động

Mã bắt đầu phải đọc URL hiện tại trước khi quyết định màn hình. Một lỗi phổ biến là luôn render trang chủ rồi chỉ xử lý URL sau lần bấm đầu tiên.

Phác thảo vòng đời:

```js
function startApplication(currentURL) {
  const state = readRouteAndState(currentURL);
  // Chọn màn hình từ state, không mặc định luôn là trang chủ.
  renderApplication(state);
  // Nếu nội dung có mục tương ứng: xử lý fragment sau render.
}

// readRouteAndState và renderApplication là điểm tích hợp của ứng dụng thật,
// không phải API tích hợp sẵn của trình duyệt.
```

Đây là phác thảo hợp đồng, không phải đoạn chương trình độc lập. Ví dụ hoàn chỉnh ở mục 7 dùng `restoreClient()` cho vai trò này.

### 8.4. Không để lớp cache che mất phép thử

Cache trình duyệt, lớp phục vụ trung gian và Service Worker nếu có có thể trả kết quả cũ. Khi xác minh bản triển khai:

1. Ghi lại URL, phương thức kiểm tra và thời điểm.
2. Phân biệt phản hồi tài liệu với phản hồi API/asset.
3. Ghi nguồn phản hồi mà công cụ phát triển báo được.
4. Thử điều kiện bắt đầu mới theo quy trình kiểm thử đã chọn.
5. Kiểm tra cả phiên có cache và tình huống chưa có dữ liệu ứng dụng.

Không tự xóa toàn bộ dữ liệu người dùng như một bước “sửa lỗi” mặc định. Bản thử nghiệm nên cô lập dữ liệu để thao tác kiểm thử không làm mất bản nháp hay dữ liệu thật.

Tên asset có phiên bản trong ví dụ giúp minh họa việc tài nguyên công khai và tài liệu có vòng đời khác nhau. Nó không thay thế quy trình phát hành: HTML mới trỏ tới asset chưa sẵn sàng vẫn có thể làm ứng dụng hỏng.

## 9. Ma trận kiểm thử có thể dùng khi bàn giao

Đánh dấu riêng **mô hình PASS** và **HTTP thật chưa kiểm tra/PASS/FAIL**. Không điền PASS cho cột thứ hai chỉ vì tự kiểm tra JavaScript đã xanh.

| Ca | Thao tác | Kỳ vọng cần ghi |
|---|---|---|
| Tuyến sâu có thật | Mở trực tiếp bài DOM | Đúng tài liệu, bài DOM, tab example, mục part-2 |
| Tuyến sâu có thật | Tải lại URL đang mở | Không rơi về trang chủ, không mất tab chia sẻ |
| Liên kết chia sẻ | Mở trong ngữ cảnh bắt đầu mới | Không cần từng ghé trang chủ |
| Bài thiếu với danh mục | Mở trực tiếp | Tài liệu404, trang lỗi hữu ích |
| Bài thiếu với shell | Mở trực tiếp | Shell200 và UI not-found được phân biệt |
| Bài thiếu khi chuyển nội bộ | Chuyển trong ứng dụng | UI not-found, không gán status cho phản hồi không có |
| Asset có thật | Yêu cầu asset công khai | Đúng loại tài nguyên, không phải HTML |
| Asset thiếu | Yêu cầu asset không có | 404 của asset, không fallback vào shell |
| API | Yêu cầu endpoint | Hợp đồng API không bị router tài liệu thay thế |
| Tuyến ngoài ứng dụng | Mở trực tiếp | Không bị bắt nhầm bởi fallback |
| Tab lạ/lặp | Khởi động từ URL | Kết quả đúng chính sách đã công bố |
| Fragment không còn | Mở URL cũ | Không lỗi khởi động, không giả vờ có mục tương ứng |
| Dấu gạch cuối | Thử cả hai dạng | Dạng chuẩn hoặc404 theo quyết định rõ ràng |
| Tiền tố triển khai | Mở URL sâu dưới /learn/ | Asset không trượt về thư mục tuyến hoặc gốc origin sai |
| Cache/phát hành | Thử bản tài liệu và asset phù hợp | Không kết luận nhầm từ tài nguyên cũ |

Khi có máy chủ thật, công cụ phát triển của trình duyệt có thể giúp xem yêu cầu thuộc loại tài liệu, JavaScript hay Fetch. Ghi cả URL yêu cầu, status, Content-Type và kết quả giao diện. Một ảnh chụp màn hình “không tìm thấy” không đủ làm bằng chứng cho HTTP404.

Các thao tác Back/Forward và việc khôi phục cuộn có giao thức riêng. Chúng nên có ca kiểm thử bổ sung trong ứng dụng thật, nhưng không được đánh đồng hoàn toàn với tải lại hoặc mở tài liệu mới.

## 10. Thiết kế một trang 404 giúp người dùng tiếp tục

Trang lỗi không cần làm người học “trả giá” vì một liên kết cũ.

Một trang lỗi tài liệu nên có:

- Tiêu đề rõ: “Không tìm thấy bài học”.
- Giải thích ngắn: liên kết có thể đã cũ hoặc bài chưa được công bố.
- Liên kết thật tới danh sách bài/trang bắt đầu.
- Lựa chọn tìm kiếm nếu website có chức năng đó.
- Đường dẫn đang xem ở dạng văn bản khi nó giúp báo lỗi.
- Nội dung vẫn đọc được nếu JavaScript ứng dụng không khởi động.

Không ép chuyển về trang chủ ngay lập tức. Người dùng sẽ mất ngữ cảnh, khó nhận ra liên kết nào sai và có thể không hiểu tại sao nội dung đã đổi. Không chặn Back để giữ họ trong trang lỗi.

Với UI not-found trong SPA, hãy cập nhật tiêu đề và nội dung chính nhất quán, xử lý tiêu điểm theo thiết kế điều hướng của ứng dụng, và giữ các điều khiển dùng được bằng bàn phím. Đừng dùng mỗi màu đỏ hoặc một toast thoáng qua để báo mất bài. Các yêu cầu tiếp cận này cần kiểm tra trên giao diện thật; phòng thí nghiệm văn bản chỉ minh họa cách tránh trộn kết luận của các lớp.

Nếu in URL vào DOM, dùng API văn bản như `textContent` thay vì ghép chuỗi vào HTML. Ví dụ thực hành làm như vậy và không tự biến chuỗi URL thành hành động điều hướng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ bấm từ danh sách rồi kết luận deep link tốt | Khung và dữ liệu đã có nên chưa thử nhánh lấy tài liệu; người nhận liên kết vẫn có thể thất bại | Tách ca mở trực tiếp, ngữ cảnh mới và tải lại đúng URL sâu; ghi phản hồi tài liệu và trạng thái UI riêng |
| Cho rằng `pushState()` đã công bố tuyến | History API chỉ thao tác phía trình duyệt, không thêm mục vào danh mục của lớp phục vụ | Ghi chính sách tài liệu cho từng tuyến; kiểm chứng điểm bắt đầu lạnh thay vì suy từ URL trên thanh địa chỉ |
| Trả khung HTML cho mọi URL | Tài liệu, asset và API bị nhập chung; JavaScript có thể nhận HTML200 thay vì mã hoặc lỗi đúng loại | Tách nhánh asset/API trước nhánh tài liệu; ca asset thiếu phải cho metadata lỗi không phải HTML shell |
| Gắn chữ “404” lên UI rồi gọi là HTTP404 | Render không thay status của phản hồi đã nhận; báo cáo giám sát bị sai | Ghi cặp status tài liệu và màn hình, chẳng hạn `200 / not-found`; muốn tài liệu404 phải quyết định trước khi chốt phản hồi |
| Gọi API404 là HTTP404 của cả trang | Nhầm hai yêu cầu độc lập, dễ sửa nhầm lớp | Đính tên loại yêu cầu vào mỗi mã; tài liệu200 và API404 được ghi ở hai dòng khác nhau |
| Dùng fragment để yêu cầu máy chủ chọn bài | Fragment không được gửi trong yêu cầu HTTP nên lớp phục vụ không có dữ kiện ấy | Dùng pathname cho tài nguyên chính; client xử lý fragment sau render và có nhánh khi mục không còn |
| Cho rằng thêm `/` đầu asset luôn sửa đúng | Dấu `/` neo ở gốc origin, không thêm tiền tố ứng dụng; dưới `/learn/` vẫn có thể sai | Đối chiếu `new URL()` với base tài liệu; dùng tham chiếu có tiền tố công bố như `/learn/assets/app.v1.js` trong ví dụ |
| Mong tải lại giữ cả bản nháp chỉ nằm trong RAM | URL không phải ảnh chụp ứng dụng; dữ liệu chưa có nguồn khôi phục có thể mất | Phân loại URL, dữ liệu bền vững và trạng thái tạm; công bố phần được khôi phục, không nhét bí mật vào URL |
| Mọi lỗi hiển thị đều bị kết luận thiếu tuyến | Có thể tài liệu đúng nhưng asset, dữ liệu hoặc khởi động hỏng; fallback rộng che thêm lỗi | Chẩn đoán lần lượt tài liệu → asset → dữ liệu → đầu vào URL lúc khởi động, lưu bằng chứng từng lớp |
| Coi404 là bằng chứng xóa vĩnh viễn | Ngữ nghĩa404 không kết luận tạm thời/vĩnh viễn; tự xóa dấu trang có thể làm mất ngữ cảnh người dùng | Giữ thông báo trung tính và đường quay lại danh sách; chỉ xử lý vòng đời nội dung theo hợp đồng xuất bản riêng |
| Gọi mô hình PASS là hạ tầng PASS | Hàm thuần chưa đo HTTP, cache trung gian, MIME hay trình duyệt thật; phạm vi bằng chứng bị phóng đại | Đánh dấu cột mô hình và HTTP thật riêng; phần chưa chạy ghi “chưa kiểm tra”, không suy từ 15 kiểm tra logic |

## Bài thực hành

Các bài dưới đây độc lập: mỗi bài dùng bản gốc ở mục 7 làm điểm xuất phát, không bắt buộc áp dụng thay đổi của bài trước. Chỉ thao tác dữ liệu/DOM trong bản sao phòng thí nghiệm; không dựng máy chủ, ánh xạ URL sang tệp, truy cập tên miền minh họa hay triển khai.

### Bài 1: phân loại một báo cáo lỗi

**Đầu vào:** “Từ danh sách bấm vào bài DOM thì được. Dán `/learn/lessons/dom?tab=example#part-2` vào thẻ mới lại không được.”

**Yêu cầu đầu ra:** bảng ba hàng, mỗi hàng gồm một giả thuyết thuộc lớp khác nhau, quan sát cần thu thập và dấu hiệu để loại giả thuyết đó. Kết luận có thể khẳng định nguyên nhân ngay từ báo cáo hay chưa. Không đề xuất fallback cho mọi URL như bước đầu tiên.

### Bài 2: bổ sung một bài công khai cố định

**Đầu vào:** danh mục `LESSONS`, `SHELL_PATHS` và `CASES` bản gốc. Bài mới có pathname `/learn/lessons/forms`, tiêu đề “Biểu mẫu”, phần duy nhất `part-1`; ca mới có id `forms`, loại `document` và URL `/learn/lessons/forms?tab=example#part-1`.

**Yêu cầu đầu ra:** đoạn bổ sung đặt trước phần gắn DOM, không sửa thuật toán phục vụ; bốn khẳng định cho mở trực tiếp theo hai chính sách, khôi phục UI và chuyển nội bộ. Nêu dạng dấu gạch cuối của bài này có được công bố hay không.

### Bài 3: xử lý tab không hợp lệ mà không đổi tài nguyên

**Đầu vào:** chỉ URL bài DOM trong sáu ca: không có query; `?tab=notes`; `?tab=example`; `?tab=other`; `?tab=notes&tab=example`; `?tab=`. Fragment giữ `#part-2`. Yêu cầu sản phẩm mới: tab lạ, rỗng hoặc lặp hiện chính xác “Tab không hợp lệ” nhưng vẫn mở notes; thiếu tab dùng mặc định không cảnh báo.

**Yêu cầu đầu ra:** helper quyết định tab/cảnh báo, phiên bản `restoreClient()` dùng helper đó, và bảng kết quả sáu ca. Không đổi `modelServer()` hay biến query sai thành tài liệu404. Giữ nguyên hành vi home, bài thiếu và fragment của bản gốc.

### Bài 4: viết hợp đồng phục vụ có thể nghiệm thu

**Đầu vào:** dự án chọn chiến lược danh mục bài đã công bố; DOM có thật, bài `missing` không có, asset JS có thật và asset `missing.js` không có, API catalog có thật, API missing không có. Các đường dẫn đúng như mục 7.

**Yêu cầu đầu ra:** bảng sáu hàng ghi tài nguyên/metadata status/content type/UI kỳ vọng và một đoạn hợp đồng trả lời: ai biết sự tồn tại, khi nào chốt mã tài liệu, API có qua router giao diện không, trang lỗi giúp đi tiếp bằng gì. Cuối cùng nêu kết quả nào đổi nếu chuyển riêng ca bài thiếu sang chính sách shell. Đây là thiết kế bằng dữ liệu, không phải yêu cầu tạo cấu hình triển khai.

### Bài 5: báo cáo bằng chứng không vượt phạm vi

**Đầu vào:** `testModel()` trả toàn bộ 15 kết quả PASS, nhưng chưa chạy trình duyệt thật hoặc môi trường HTTP. Người thử chọn Events sau khi đã mở DOM nhưng chưa bấm mở; nút tải lại mô hình vẫn in DOM.

**Yêu cầu đầu ra:** báo cáo ngắn với ba phần “đã chứng minh / chưa chứng minh / bước tiếp theo”; giải thích quan sát tải lại là lỗi hay đúng hợp đồng, nêu ít nhất bốn quan sát sẽ cần ghi khi có môi trường thử nghiệm được phép. Không gửi yêu cầu mạng để hoàn thành bài.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Giả thuyết | Bằng chứng cần thu thập | Dấu hiệu loại giả thuyết |
|---|---|---|
| Lớp tài liệu chưa phục vụ tuyến sâu | Loại yêu cầu tài liệu, status và nội dung nhận được khi bắt đầu mới | Đã nhận đúng tài liệu/khung cho URL sâu theo hợp đồng; tiếp tục kiểm tra lớp sau |
| Tham chiếu asset tương đối lệch tại URL sâu | URL asset sau phân giải, content type và kết quả nạp | Asset được yêu cầu đúng URL đã công bố và có đúng loại/nội dung |
| Mã khởi động chỉ biết trạng thái sau lần bấm | Đầu vào URL lúc khởi động và trạng thái router render lần đầu | Khởi động lạnh đã đọc đúng URL và chọn đúng bài/tab/phần |

Chưa thể khẳng định nguyên nhân chỉ từ lời mô tả. Ba giả thuyết phân loại ba lớp, không khẳng định cả ba đồng thời xảy ra; bắt đầu thu bằng chứng từ tài liệu trước để không thay sai lớp.

### Đáp án bài 2

Chèn sau các định nghĩa hàm và trước dòng `// Gắn giao diện.` để menu ca mới được tạo cùng các ca gốc:

```js
LESSONS.set("/learn/lessons/forms", {
  title: "Biểu mẫu",
  sections: ["part-1"]
});
SHELL_PATHS.add("/learn/lessons/forms");
CASES.push({
  id: "forms",
  label: "Bài biểu mẫu",
  kind: "document",
  url: "/learn/lessons/forms?tab=example#part-1"
});

const formsRegistry = openCold("forms", "registry");
const formsShell = openCold("forms", "shell");
const formsInside = openInside("forms");
console.assert(formsRegistry.server.status === 200,
  "Bài công khai có khung theo registry.");
console.assert(formsShell.server.status === 200,
  "Bài công khai có khung theo shell.");
console.assert(formsRegistry.client.title === "Biểu mẫu" &&
  formsRegistry.client.tab === "example" &&
  formsRegistry.client.section === "part-1",
  "UI được dựng từ URL và danh mục.");
console.assert(formsInside.server === null &&
  formsInside.client.title === "Biểu mẫu",
  "Chuyển nội bộ không tạo phản hồi tài liệu.");
```

Bài mới có trong `LESSONS` nên `published` đúng mà không cần thêm điều kiện riêng vào `modelServer()`. Mục trong `SHELL_PATHS` giữ danh sách vùng tuyến minh bạch; bản gốc cũng phục vụ bài đã công bố ngay cả khi dùng chính sách shell. Không thêm `/learn/lessons/forms/` nên dạng gạch cuối vẫn là tài liệu không tìm thấy trong mô hình, đúng chính sách không tự đồng nhất hai dạng.

### Đáp án bài 3

Thêm helper và **thay** `restoreClient()` bản gốc bằng phiên bản dưới; không chèn hai phiên bản cạnh nhau:

```js
function readTabState(url) {
  const values = url.searchParams.getAll("tab");
  if (values.length === 0) {
    return { tab: "notes", warning: null, defaulted: true };
  }
  const valid = values.length === 1 &&
    (values[0] === "notes" || values[0] === "example");
  return {
    tab: valid ? values[0] : "notes",
    warning: valid ? null : "Tab không hợp lệ",
    defaulted: false
  };
}

function restoreClient(url) {
  if (url.pathname === "/learn/") {
    return { screen: "catalog", title: "Danh sách bài", tab: null,
      section: null, note: "Dựng từ URL, không cần phiên trước." };
  }
  const lesson = LESSONS.get(url.pathname);
  if (!lesson) {
    return { screen: "not-found", title: "Không tìm thấy bài học",
      tab: null, section: null, note: "Đây là kết luận của client." };
  }

  const tabState = readTabState(url);
  const sectionName = url.hash.slice(1);
  const section = lesson.sections.includes(sectionName) ? sectionName : null;
  const notes = [];
  if (tabState.defaulted) notes.push("Tab mặc định.");
  if (tabState.warning) notes.push(tabState.warning);
  if (sectionName && !section) notes.push("Không có phần tương ứng với fragment.");
  return { screen: "lesson", title: lesson.title, tab: tabState.tab,
    section: section, note: notes.join(" ") || "Khôi phục đủ trạng thái URL." };
}
```

| Query đầu vào | Tab | Cảnh báo của helper | UI và section |
|---|---|---|---|
| Không có | notes | `null` | lesson, part-2 |
| `?tab=notes` | notes | `null` | lesson, part-2 |
| `?tab=example` | example | `null` | lesson, part-2 |
| `?tab=other` | notes | Tab không hợp lệ | lesson, part-2 |
| `?tab=notes&tab=example` | notes | Tab không hợp lệ | lesson, part-2 |
| `?tab=` | notes | Tab không hợp lệ | lesson, part-2 |

`getAll()` cho phép phát hiện lặp thay vì vô tình nhận giá trị đầu. Pathname vẫn định danh bài DOM có thật nên metadata tài liệu theo registry vẫn là `200`. Home và bài thiếu trả trước khi đọc tab; mục fragment thiếu vẫn trả `section: null` và ghi chú tương ứng. Trong phòng thí nghiệm, `note` hiển thị trong JSON kết quả bằng `textContent`; một ứng dụng thật có thể trình bày cảnh báo riêng, nhưng không cần triển khai giao diện đó để hoàn thành bài.

### Đáp án bài 4

| Ca cố định | Tài nguyên mô hình | Status | Content type | UI |
|---|---|---:|---|---|
| `/learn/lessons/dom` | application-shell | 200 | text/html | lesson DOM |
| `/learn/lessons/missing` | document-not-found | 404 | text/html | server-error-page |
| `/learn/assets/app.v1.js` | public-js-v1 | 200 | text/javascript | `null` |
| `/learn/assets/missing.js` | asset-not-found | 404 | text/plain | `null` |
| `/api/catalog` | catalog-data | 200 | application/json | `null` |
| `/api/missing` | api-not-found | 404 | application/json | `null` |

Danh mục công bố là nguồn xác định bài có thật; lớp có quyền tạo phản hồi tài liệu tra danh mục trước khi chốt status. Asset và API có nhánh riêng nên API không đi qua router giao diện, kể cả khi nó báo thiếu dữ liệu. Trang lỗi tài liệu cần giải thích ngắn, giữ ngữ cảnh và có đường trở lại danh sách; giao diện đọc được ngay cả khi mã ứng dụng không chạy. Đây là hợp đồng cho sản phẩm thật; object mô hình không tự tạo ra trang lỗi HTTP có các tính chất đó.

Nếu chuyển ca `missing` sang shell, nó thuộc `SHELL_PATHS` nên metadata thành `200 / text/html / application-shell`, rồi `client.screen` là `not-found`. Năm ca còn lại không đổi; không được gọi UI not-found này là tài liệu HTTP404.

### Đáp án bài 5

- **Đã chứng minh:** 15 khẳng định của tập ca cố định có kết quả mong đợi trong logic mô hình. Tải lại vẫn DOM là đúng vì `currentId` được cập nhật khi mở, không khi thay lựa chọn chưa mở; nút dùng địa chỉ hiện hành.
- **Chưa chứng minh:** status/header thực, cache trình duyệt hoặc trung gian, nạp/thực thi asset, cuộn, tiêu điểm và thao tác bàn phím trong trình duyệt thật. Kết quả logic không đủ để kết luận hạ tầng đang hoạt động.
- **Bước tiếp theo:** khi có môi trường thử nghiệm được phép, áp dụng ma trận mục 9 và ghi ít nhất URL tài liệu cùng status; URL asset cùng content type; nguồn phản hồi/cache và phiên bản; màn hình cùng tab/phần sau khởi động. Đánh dấu kết quả từng lớp, bổ sung kiểm tra điều khiển bàn phím/tiêu điểm cho trang lỗi, không tự xóa dữ liệu thật để làm sạch phép thử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao URL đổi sau `pushState()` chưa chứng minh rằng người nhận có thể mở trực tiếp URL đó?
2. Shell có metadata `200` và client hiển thị not-found: status của tài liệu có tự thành `404` không? Chuyển nội bộ tới bài thiếu có phản hồi tài liệu mới không?
3. Máy chủ có phân biệt `#part-1` với `#part-2` trong yêu cầu HTTP không? Điều đó có nghĩa fragment là bí mật đối với JavaScript không?
4. Với base `https://learning.example/learn/lessons/dom`, `assets/app.v1.js` và `/learn/assets/app.v1.js` được phân giải thành pathname nào? Vì sao `/assets/app.v1.js` chưa chắc đúng?
5. Có thể coi phản hồi404 là “không bao giờ được cache” hoặc “bài chắc chắn đã bị xóa vĩnh viễn” không?
6. Tại sao một URL chứa đúng bài, tab và fragment vẫn không hứa khôi phục bản nháp nhập liệu chưa lưu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `pushState()` cập nhật lịch sử/URL phía trình duyệt theo điều kiện API, không công bố tuyến ở lớp phục vụ. Mở trực tiếp bắt đầu mà không có RAM/khung của lần bấm trước nên cần hợp đồng lấy tài liệu và khởi động đúng.
2. Không. Giao diện không sửa ngược status đã nhận; đó là tài liệu200 kèm UI not-found. Trong nhánh chuyển nội bộ của mô hình `server` là `null` vì không thực hiện bước yêu cầu tài liệu, không phải status0 hay404.
3. Không; fragment không được gửi trong yêu cầu HTTP. Nhưng nó hiện diện trong user agent và có thể đọc bằng JavaScript, nên không dùng việc “không gửi HTTP” làm cam kết bí mật.
4. Lần lượt là `/learn/lessons/assets/app.v1.js` và `/learn/assets/app.v1.js`. `/assets/app.v1.js` neo ở gốc origin, thiếu tiền tố `/learn/` của danh mục ví dụ; phải đối chiếu vị trí tài nguyên được công bố thay vì đoán từ cây mã nguồn.
5. Không cho cả hai. RFC9110 cho phép404 được cache heuristic theo điều kiện liên quan và không khẳng định tình trạng vắng mặt là vĩnh viễn; cần chính sách cache/vòng đời xuất bản riêng.
6. URL chỉ chứa dữ kiện được mã hóa trong nó. Bản nháp chỉ nằm trong RAM/DOM không có nguồn khôi phục sau khi tài liệu bắt đầu lại; phải có cơ chế lưu phù hợp nếu sản phẩm muốn giữ nó.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ metadata `200`/`404` và nhãn cache trong phòng thí nghiệm là dữ liệu mô phỏng, không phải header của tệp đang mở.
- [ ] Xác nhận URL DOM khôi phục đúng bài, tab example và part-2 khi mở trực tiếp và khi tải lại địa chỉ mô hình.
- [ ] Kiểm tra thay lựa chọn chưa mở không làm đổi `currentId`; tải lại vẫn dùng ca đang mở.
- [ ] Đối chiếu bài thiếu theo registry với shell: `404 / server-error-page` khác `200 / not-found`.
- [ ] Đối chiếu chuyển nội bộ tới bài thiếu: `server: null`, không báo mã của một phản hồi không tồn tại.
- [ ] Kiểm tra asset có/thiếu giữ loại tài nguyên riêng; ca asset/API không được chuyển nội bộ và không nhận HTML shell.
- [ ] Kiểm tra API catalog và API missing lần lượt có metadata JSON200/JSON404, client không được khởi động.
- [ ] Kiểm tra tab thiếu, hợp lệ, lạ và lặp; ghi chính sách rỗng nếu làm bài mở rộng, không trộn query sai với bài không có.
- [ ] Kiểm tra fragment thiếu và dấu gạch cuối không công bố; không đoán mục nội dung hoặc tự coi hai pathname tương đương.
- [ ] Tính và đối chiếu URL asset với base của tuyến sâu, bao gồm tiền tố `/learn/` và tác động của `<base>` nếu dự án dùng.
- [ ] Giữ mọi ca trong tập hữu hạn, không thêm mạng/đọc tệp từ URL; kết quả được xuất bằng `textContent`, không biến chuỗi quan sát thành hành động.
- [ ] Tách cột bằng chứng mô hình với HTTP/trình duyệt thật; phần chưa chạy ghi rõ chưa kiểm tra, và để lịch xác minh status/content type/cache/khởi động cùng khả năng dùng trang lỗi bằng bàn phím.

## 11. Tóm tắt quyết định kỹ thuật

Một liên kết sâu tốt là một hợp đồng xuyên suốt:

```text
URL có ý nghĩa
  + lớp phục vụ nhận đúng trách nhiệm
  + khởi động đọc lại URL
  + dữ liệu có quy tắc tồn tại rõ ràng
  + asset/API không bị fallback nhầm
  + lỗi có status và giao diện được phân biệt
  = mở trực tiếp, tải lại và chia sẻ có thể dự đoán
```

Khi chẩn đoán, hỏi theo thứ tự:

1. Đang tạo tài liệu mới hay chỉ chuyển giao diện nội bộ?
2. Yêu cầu nào thực sự xảy ra?
3. Lớp phục vụ trả tài nguyên, loại nội dung và status gì?
4. Client khôi phục được gì từ URL?
5. “Không tìm thấy” đang là kết luận của máy chủ, API hay giao diện?

Đừng bắt đầu bằng một fallback rộng. Hãy bắt đầu bằng ranh giới trách nhiệm và các URL cụ thể cần được phục vụ.

## Tài liệu tham khảo

- [WHATWG HTML: điều hướng](https://html.spec.whatwg.org/multipage/browsing-the-web.html#navigate): ngữ cảnh điều hướng và việc tạo/giữ tài liệu.
- [WHATWG HTML: History API](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface): thao tác với lịch sử và URL.
- [WHATWG URL Standard](https://url.spec.whatwg.org/#api): phân tích URL, thành phần và API.
- [WHATWG HTML: document base URLs](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#document-base-urls): cơ sở phân giải URL tương đối trong tài liệu.
- [RFC 9110, mục 15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.5): tra ngữ nghĩa404, tính tạm thời/vĩnh viễn và điều kiện cache heuristic.
- [RFC 9110, mục 17.11](https://www.rfc-editor.org/rfc/rfc9110.html#section-17.11): tra việc fragment không nằm trong yêu cầu HTTP và vẫn có thể được user agent hoặc script nhìn thấy.
