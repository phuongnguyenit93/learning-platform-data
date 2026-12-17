# Lựa chọn bộ nhớ trong, Web Storage, IndexedDB và Cache API

> **Trọng tâm bài học:** Chọn nơi giữ dữ liệu theo vòng đời, hình dạng và bất biến cần bảo vệ, thay vì theo tên API quen thuộc. **Nguyên tắc cốt lõi:** Tách trạng thái đang dùng khỏi bản ghi đã hoàn tất, luôn có kết quả rõ khi thiếu hoặc lỗi, và chỉ lưu phần dữ liệu thực sự cần.

## Mục tiêu học tập

1. Tách trạng thái giao diện tạm thời khỏi dữ liệu cần khôi phục ở lần mở sau.
2. Chọn giữa bộ nhớ trong, Web Storage, IndexedDB và Cache API theo yêu cầu cụ thể.
3. Giải thích vì sao JSON hợp lệ, thao tác ghi thành công và dữ liệu bền vững là ba điều khác nhau.
4. Thiết kế đường lui khi kho không dùng được hoặc bản lưu biến mất.
5. Phân biệt phản hồi lưu trong Cache API với bản ghi miền nghiệp vụ.
6. Kiểm chứng quyết định bằng fixture ngoại tuyến mà không đụng dữ liệu thật.

## 1. Bối cảnh và phạm vi học tập

Một trang học JavaScript có thể giữ trạng thái ở nhiều nơi: biến đang chạy, một kho chuỗi nhỏ, cơ sở dữ liệu bản ghi hoặc kho phản hồi. Không có nơi nào thắng trong mọi tình huống. Quyết định đúng bắt đầu bằng câu hỏi **dữ liệu này cần sống bao lâu, được phép mất đến mức nào và sẽ được dùng theo hình dạng nào**, không bắt đầu bằng tên API.

Bài này thuộc chương **Lưu trữ cục bộ** của JavaScript Browser Platform. Ta thiết kế quyết định lưu trữ cho giao diện DOM và dữ liệu học tập giả lập, làm rõ phần nào thuộc chính sách ứng dụng, phần nào do nền tảng đảm nhiệm. Ta không triển khai một cơ sở dữ liệu trình duyệt hoàn chỉnh.

> **Ranh giới thực hành:** mọi bản ghi đều là fixture bình thường, cố định và rất nhỏ. Demo chỉ tạo `Map` trong bộ nhớ của chính trang mẫu. Nó không mở `localStorage`, `sessionStorage`, IndexedDB hay Cache API thật; không dò dữ liệu đã lưu, không gửi mạng, không đăng ký service worker và không yêu cầu quyền lưu bền. Nút mô phỏng tải lại không phải thao tác tải lại trang thật.

Kiến thức nên có: object, array, `Map`, `try/catch`, `JSON.parse`, sự kiện DOM và khái niệm Promise. Không cần tài khoản, máy chủ API hay cơ sở dữ liệu có sẵn.

## 2. Viết hợp đồng dữ liệu trước khi chọn kho

Giả sử ta làm một **góc ôn tập về DOM**. Không có người dùng thật hay thông tin định danh. Có sáu nhu cầu độc lập:

| Mã tình huống | Dữ liệu giả lập | Yêu cầu | Điểm có thể chấp nhận |
| --- | --- | --- | --- |
| `panel` | Thẻ giao diện đang mở | Chỉ cần trong lượt hiển thị hiện tại | Mở lại bằng mặc định |
| `wizard` | Bước 2 của hướng dẫn mẫu | Qua tải lại trong cùng phiên tab | Tab độc lập bắt đầu mới |
| `theme` | Bố cục `compact` | Mong nhớ ở lần mở sau | Mất thì trở lại mặc định |
| `cards` | Hai thẻ ôn tập công khai | Đọc theo ID, thay nhiều bản ghi cùng nhóm | Có fixture tái tạo |
| `guide` | Một phản hồi hướng dẫn công khai | Dùng lại theo định danh tài nguyên | Hết hạn thì báo chưa có bản dùng được |
| `private` | Mô tả nhu cầu có dữ liệu nhạy cảm | Không có lý do lưu cục bộ | Không ghi fixture nhạy cảm |

Dòng cuối là **quyết định từ chối lưu**, không phải một mẫu dữ liệu để nhập vào demo. Một bài toán không cần dữ liệu nhạy cảm thì cách giảm rủi ro tốt nhất là không thu thập nó.

Một hợp đồng tối thiểu có thể viết bằng lời:

- **Chủ sở hữu:** thành phần giao diện hay phần quản lý bản ghi?
- **Vòng đời:** một lượt hiển thị, một phiên tab hay nhiều lần mở?
- **Hình dạng:** một chuỗi nhỏ, bản ghi có khóa hay cặp yêu cầu/phản hồi?
- **Nguồn chuẩn:** có thể dựng lại từ fixture hay đây là bản duy nhất?
- **Khi lỗi:** trả mặc định, tiếp tục trong RAM hay dừng chức năng?
- **Dọn dẹp:** ai xóa, xóa phần nào và khi nào?

Ở đây “nguồn chuẩn” nghĩa là nơi ứng dụng dùng làm căn cứ chính. Một bản phản hồi có thể xóa để tái tạo không nên được đối xử như kết quả công việc duy nhất của người dùng.

### 2.1. Phân biệt yêu cầu bắt buộc và sở thích kỹ thuật

“Muốn dùng IndexedDB” là sở thích triển khai. “Cần thay cả hai thẻ ôn tập hoặc không thay thẻ nào” là yêu cầu về tính nhất quán. Nếu đảo thứ tự hai câu này, ta dễ chọn công nghệ trước rồi ép yêu cầu theo công nghệ.

Tương tự, “muốn lưu mãi” chưa đủ rõ. Hãy hỏi lại bằng ngôn ngữ sản phẩm: sau khi ứng dụng báo đã lưu, người dùng có được phép đóng tab không? Sau khi người dùng chủ động xóa dữ liệu trang, ứng dụng có giải thích được trạng thái trống không? Trong bài mẫu, dữ liệu đều tái tạo được nên ta không đưa ra lời hứa về bản lưu duy nhất.

## 3. Bốn lựa chọn, bốn đơn vị tư duy

Bảng sau là **gợi ý thiết kế cho tình huống của bài**, không phải bảng bảo đảm dung lượng hoặc tốc độ của mọi trình duyệt.

| Lựa chọn | Đơn vị tư duy phù hợp | Ta chọn khi | Ta không dùng để |
| --- | --- | --- | --- |
| Bộ nhớ trong | Giá trị đang được chương trình sở hữu | Có thể mất khi môi trường chạy bị tạo lại | Hứa khôi phục sau khởi động |
| Web Storage | Khóa và chuỗi nhỏ | Một tùy chọn đơn giản, dễ kiểm tra | Làm kho bản ghi lớn hoặc giao dịch nhiều khóa |
| IndexedDB | Bản ghi, khóa, chỉ mục, giao dịch | Cần quản lý dữ liệu có cấu trúc | Né việc thiết kế schema và xử lý lỗi |
| Cache API | Yêu cầu và phản hồi | Cần dùng lại tài nguyên/phản hồi phù hợp | Thay thế mọi truy vấn dữ liệu miền |

Có thể phối hợp nhiều lựa chọn, nhưng không nên nhân bản mọi dữ liệu vào cả bốn. Mỗi bản sao thêm một câu hỏi: khi chúng khác nhau, bản nào đúng?

### 3.1. Bộ nhớ trong: lựa chọn mặc định đáng cân nhắc

Một biến hoặc `Map` đủ cho thẻ đang chọn, kết quả tính toán tạm và trạng thái đang hiển thị. `Map` giữ cặp khóa/giá trị; nếu giá trị là object thì việc lấy nó ra không tự tạo bản sao độc lập. [ECMAScript, Map Objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects).

Ví dụ dưới đây không ghi ra bất kỳ kho trình duyệt nào:

```js
function demonstrateReferenceOwnership() {
  const model = new Map();
  const source = { id: "card-1", topic: "DOM" };
  model.set(source.id, source);
  source.topic = "Events";
  return model.get("card-1").topic; // "Events": vẫn là cùng object
}
```

Trong ứng dụng thật, việc giữ tham chiếu có thể là chủ ý hoặc là lỗi. Với fixture nhỏ của bài, ta chiếu dữ liệu sang object mới trước khi giữ để tránh người gọi sửa ngược trạng thái. Đừng gọi cách chiếu vài field này là bộ sao chép tổng quát cho mọi giá trị JavaScript.

Một đối tượng trong RAM cũng không tự thành “bộ nhớ dùng chung giữa các tab”. Muốn chia sẻ cần thiết kế giao tiếp riêng; không thể suy ra khả năng ấy chỉ vì hai tab cùng chạy một file JavaScript.

### 3.2. Web Storage: dễ gọi, nhưng hợp đồng hẹp

Web Storage cung cấp `localStorage` và `sessionStorage` với khóa/giá trị chuỗi. Các lệnh là đồng bộ. Local storage gắn với origin; session storage thêm phạm vi phiên của ngữ cảnh cấp cao. Phiên tab có thể qua reload; ngữ cảnh mở từ ngữ cảnh khác có trường hợp sao chép ban đầu. Không nên hiểu “tab mới” luôn là kho trống.

Getter có thể ném `SecurityError`; ghi có thể thất bại với `QuotaExceededError`. Chuỗi đọc được cần kiểm tra lại. Chuỗi thao tác đọc–sửa–ghi không có khóa liên-tab để biến nó thành giao dịch. [HTML, Web storage](https://html.spec.whatwg.org/multipage/webstorage.html).

Với `theme`, ta chọn lưu một cấu hình nhỏ, có phiên bản và giá trị mặc định. Ta không chọn “lưu toàn bộ giao diện thành JSON” vì nhu cầu thực chỉ là một lựa chọn bố cục. Ít dữ liệu hơn cũng làm việc kiểm tra và dọn dẹp dễ hơn.

### 3.3. IndexedDB: chọn vì mô hình bản ghi

IndexedDB hỗ trợ bản ghi có khóa, object store, chỉ mục và giao dịch bất đồng bộ. Dữ liệu dùng cơ chế tuần tự hóa có cấu trúc, không buộc mọi giá trị thành JSON. Kết quả `success` của một request chưa xác nhận cả giao dịch thành công; cần theo dõi `complete` và đường `abort`. Nâng phiên bản cũng cần xử lý kết nối khác còn mở và sự kiện `blocked`. [Indexed Database API 3.0, Constructs và API](https://w3c.github.io/IndexedDB/).

Trong `cards`, điều ta cần là nhóm cập nhật rõ ràng và định danh bản ghi, không phải một phép đo “API nào nhanh hơn”. Việc demo dùng hai bản ghi không có nghĩa chỉ hai bản ghi cũng bắt buộc dùng IndexedDB. Mục đích là luyện quyết định theo **hình dạng và bất biến**, không theo một ngưỡng số lượng tùy ý.

Cơ chế tuần tự hóa có cấu trúc có tập kiểu hỗ trợ và có thể thất bại; nó không phải lời hứa sao chép mọi thứ như hàm, toàn bộ môi trường chạy hay phần tử DOM. [HTML, Safe passing of structured data](https://html.spec.whatwg.org/multipage/structured-data.html#safe-passing-of-structured-data).

### 3.4. Cache API: lưu phản hồi, không phải “database theo URL”

Cache API là kho yêu cầu/phản hồi bất đồng bộ, tách biệt HTTP cache. API được cung cấp cho Window và Worker trong secure context, không bắt buộc phải có service worker chỉ để dùng kho. Ứng dụng phải quản lý cập nhật và hết hạn; đừng coi header HTTP là đồng hồ tự xóa bản ghi Cache API. Ghép yêu cầu còn có quy tắc method, URL và `Vary`, không chỉ phép tra chuỗi tùy tiện. [Service Workers, Caches](https://w3c.github.io/ServiceWorker/#cache-objects).

Với `guide`, ta muốn một bản hướng dẫn công khai có thể dùng lại, không muốn lọc các thẻ theo chủ đề bên trong body phản hồi. Khi yêu cầu chuyển sang “tìm bản ghi theo field”, hãy xem lại mô hình miền thay vì cố biến mọi truy vấn thành tên URL.

**Lưu phản hồi không đồng nghĩa trang sẽ tự mở ngoại tuyến.** Phần tải tài liệu trang, chiến lược phục vụ khi mạng lỗi và vòng đời service worker là các trách nhiệm khác; bài này không triển khai chúng.

## 4. Vòng đời, khả năng mất dữ liệu và quyền riêng tư

### 4.1. “Lưu trên máy” không đồng nghĩa “không thể mất”

Storage Standard mô tả chế độ best-effort và persistent, cùng ước lượng usage/quota. Ước lượng không đặt chỗ cho lần ghi kế tiếp. Chính sách lưu trữ có thể từ chối quyền truy cập; người dùng vẫn kiểm soát việc xóa. Phạm vi phụ thuộc storage key và môi trường, không phải tên thư mục JavaScript. Không áp một dung lượng cố định cho mọi máy hoặc suy từ tên API ra bảo đảm bền vững.

Yêu cầu persistent storage phải gắn với nhu cầu và sự đồng ý phù hợp, không phải mẹo vượt chính sách hoặc bản sao lưu chống mất thiết bị. Demo không gọi yêu cầu này. [Storage Standard](https://storage.spec.whatwg.org/).

Hệ quả thiết kế cho góc ôn tập:

1. Không có cấu hình hợp lệ thì dùng `compact`.
2. Không có thẻ mẫu thì hiển thị trạng thái trống và nút tạo lại fixture.
3. Không có phản hồi dùng được thì nói rõ chưa có bản ngoại tuyến.
4. Ghi lỗi thì phân biệt “đang dùng trong bộ nhớ” với “đã lưu cho lần sau”.
5. Khi người dùng yêu cầu xóa, không tự âm thầm dựng lại bản sao cũ để chống lại lựa chọn đó.

Không dùng bài này để dự đoán chính xác chế độ riêng tư, phục hồi phiên hoặc phân vùng lưu trữ của một sản phẩm trình duyệt cụ thể. Hành vi triển khai cần kiểm tra trên mục tiêu hỗ trợ, trong môi trường thử nghiệm được phép.

### 4.2. Tối thiểu hóa trước, bảo vệ sau

Trong thiết kế của bài, ta chỉ cần `layout` và hai thẻ công khai. Không có lý do thêm tên người học, lịch sử hành vi, định danh theo dõi, thông tin đăng nhập hay nội dung riêng tư.

Bốn nguyên tắc thực dụng:

- **Cho phép theo danh sách:** chỉ giữ field đã định nghĩa, không chép nguyên object không rõ nguồn.
- **Kiểm tra sau đọc:** dữ liệu cũ có thể không còn đúng schema hiện tại.
- **Trạng thái trống là bình thường:** thiếu dữ liệu không phải lý do dò kho khác.
- **Xóa có phạm vi:** ứng dụng chỉ dọn namespace do nó sở hữu, không xóa toàn bộ dữ liệu cùng origin.

Đổi tên kho không biến dữ liệu nhạy cảm thành dữ liệu an toàn. Bài mẫu chủ động không lưu loại dữ liệu này; nó không đưa ra thiết kế xác thực hay quản lý bí mật.

### 4.3. Không có giao dịch chung giữa mọi lựa chọn

Nếu ghi cấu hình vào một kho, thẻ vào kho khác và phản hồi vào kho thứ ba, một nút “Tạo mẫu” không tự biến ba lần ghi thành một giao dịch. Đừng thông báo “toàn bộ đã lưu” khi mới có một phần hoàn tất.

Trong demo, nút này chỉ dựng nhiều mô hình trong RAM để quan sát. Hàm cập nhật thẻ có bước chuẩn bị riêng, nhưng không đại diện giao dịch liên-kho của nền tảng. Trong sản phẩm, hãy xác định bất biến nào thật sự phải nằm trong một giao dịch, tránh tạo yêu cầu liên-kho không cần thiết.

## 5. Một cây quyết định đủ nhỏ để giải thích

Đây là **chính sách sư phạm tự thiết kế**. Mốc 1.024 ký tự bên dưới chỉ là giới hạn bảo thủ của ví dụ, không phải quota chuẩn hay lời khuyên hiệu năng phổ quát.

```mermaid
flowchart TD
  A[Dữ liệu nào thực sự cần giữ?] --> B{Nhạy cảm hoặc không cần thu thập?}
  B -->|Có| C[Không lưu trong bài mẫu]
  B -->|Không| D{Chỉ sống trong lượt hiển thị?}
  D -->|Có| E[Bộ nhớ trong]
  D -->|Không| F{Đơn vị là phản hồi tài nguyên?}
  F -->|Có| G[Cân nhắc Cache API và chính sách hết hạn]
  F -->|Không| H{Bản ghi hoặc cập nhật theo nhóm?}
  H -->|Có| I[Cân nhắc IndexedDB]
  H -->|Không| J{Chuỗi nhỏ và đơn giản?}
  J -->|Không| I
  J -->|Có| K{Chỉ cần phiên tab?}
  K -->|Có| L[Cân nhắc sessionStorage]
  K -->|Không| M[Cân nhắc localStorage]
  G --> N[Luôn có đường khi thiếu hoặc lỗi]
  I --> N
  L --> N
  M --> N
```

Một cây quyết định không thay thế đánh giá sản phẩm. Chẳng hạn, nếu chọn IndexedDB cho bản ghi chỉ thuộc một phiên tab, ứng dụng vẫn phải thiết kế dọn theo phiên; tên cơ sở dữ liệu không cung cấp sẵn vòng đời tab.

Ta cũng không dựa vào cây này để tự động kiểm tra trình duyệt hay chọn API thật. Hàm trong demo chỉ phân loại sáu yêu cầu cố định.

## 6. Ví dụ hoàn chỉnh: phòng thí nghiệm quyết định ngoại tuyến

### 6.1. Cách chạy và cách hiểu đúng

Lưu đoạn HTML hoàn chỉnh sau vào một file riêng do bạn tạo cho bài tập rồi mở nó bằng trình duyệt. Không dán vào DevTools của một trang đang có dữ liệu thật. Demo không cần cài thư viện hay chạy máy chủ.

- Chọn một nhu cầu để xem đề xuất.
- Nhấn **Tạo fixture** rồi xem số phần tử của năm mô hình.
- Nhấn **Reload mô phỏng** để xóa mô hình RAM tạm.
- Nhấn **Tab độc lập mô phỏng** để thêm việc xóa mô hình phiên.
- Thử lỗi quota, chặn truy cập, mở lại truy cập và lưu lại.
- Thử đồng hồ, đọc phản hồi, nhóm bản ghi không hợp lệ và mất bản lưu.
- **Đặt lại mô hình** xóa mọi fixture trong RAM của demo và trả đồng hồ về 0.

**Tải lại trang thật sẽ xóa tất cả mô hình**, vì tất cả đều nằm trong RAM. Các nút mô phỏng chỉ cho thấy giả định vòng đời được ghi trong code. Chúng không chứng minh việc lưu bền, phục hồi tab, quota hay hành vi API thật.

### 6.2. HTML tự chứa

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chọn nơi lưu: mô hình ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 64rem;
      margin: 2rem auto; padding: 0 1rem; color: #142b3b; }
    button, select { font: inherit; padding: .5rem; margin: .25rem; }
    button:focus-visible, select:focus-visible {
      outline: 3px solid #1256a0; outline-offset: 3px;
    }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #edf3f7; padding: 1rem; border-radius: .5rem; }
    .notice { border-inline-start: .3rem solid #1256a0; padding: .8rem; }
  </style>
</head>
<body>
  <main>
    <h1>Chọn nơi lưu</h1>
    <p class="notice">Chỉ có Map trong RAM. Không dùng kho trình duyệt thật,
      không mạng. Reload thật làm mất tất cả mô hình.</p>
    <label for="scenario">Nhu cầu giả lập</label>
    <select id="scenario">
      <option value="panel">Thẻ giao diện đang mở</option>
      <option value="wizard">Bước hướng dẫn trong phiên tab</option>
      <option value="theme">Bố cục cho lần mở sau</option>
      <option value="cards">Nhóm thẻ ôn tập công khai</option>
      <option value="guide">Phản hồi hướng dẫn công khai</option>
      <option value="private">Nhu cầu không được lưu trong bài</option>
    </select>
    <p id="choice"></p>
    <section aria-labelledby="actions">
      <h2 id="actions">Thao tác trên mô hình</h2>
      <button type="button" data-action="seed">Tạo fixture</button>
      <button type="button" data-action="reload">Reload mô phỏng</button>
      <button type="button" data-action="tab">Tab độc lập mô phỏng</button>
      <button type="button" data-action="quota">Lỗi quota mô phỏng</button>
      <button type="button" data-action="block">Chặn truy cập mô phỏng</button>
      <button type="button" data-action="allow">Mở lại truy cập mô phỏng</button>
      <button type="button" data-action="retry">Lưu lại bố cục mẫu</button>
      <button type="button" data-action="abort">Thử nhóm thẻ sai</button>
      <button type="button" data-action="advance">Đồng hồ +5 nhịp</button>
      <button type="button" data-action="read">Đọc phản hồi mẫu</button>
      <button type="button" data-action="loss">Mất bản lưu mô phỏng</button>
      <button type="button" data-action="reset">Đặt lại mô hình</button>
    </section>
    <p id="status" role="status" aria-live="polite"></p>
    <h2>Ảnh chụp mô hình</h2>
    <pre id="snapshot"></pre>
    <h2>Tự kiểm tra logic</h2>
    <button id="checks" type="button">Chạy hợp đồng mô hình</button>
    <p id="check-result" role="status"></p>
  </main>
  <script>
"use strict";

const SCENARIOS = Object.freeze({
  panel: Object.freeze({
    privacy: "ordinary", scope: "view", shape: "scalar",
    consistency: "single", size: 100
  }),
  wizard: Object.freeze({
    privacy: "ordinary", scope: "tab", shape: "scalar",
    consistency: "single", size: 300
  }),
  theme: Object.freeze({
    privacy: "ordinary", scope: "later", shape: "scalar",
    consistency: "single", size: 100
  }),
  cards: Object.freeze({
    privacy: "ordinary", scope: "later", shape: "records",
    consistency: "batch", size: 400
  }),
  guide: Object.freeze({
    privacy: "ordinary", scope: "later", shape: "response",
    consistency: "single", size: 800
  }),
  private: Object.freeze({
    privacy: "sensitive", scope: "later", shape: "scalar",
    consistency: "single", size: 400
  })
});

function chooseStorage(profile) {
  if (!profile || typeof profile !== "object" ||
      !["ordinary", "sensitive"].includes(profile.privacy) ||
      !["view", "tab", "later"].includes(profile.scope) ||
      !["scalar", "records", "response"].includes(profile.shape) ||
      !["single", "batch"].includes(profile.consistency) ||
      !Number.isSafeInteger(profile.size) ||
      profile.size < 0 || profile.size > 2000000) {
    throw new TypeError("Yêu cầu ngoài miền của mô hình.");
  }
  if (profile.privacy === "sensitive") {
    return { kind: "none", reason: "Bài mẫu không thu thập hoặc lưu loại này." };
  }
  if (profile.scope === "view") {
    return { kind: "memory", reason: "Mất được khi lượt hiển thị kết thúc." };
  }
  if (profile.shape === "response") {
    return { kind: "cache", reason: "Đơn vị là phản hồi; cần chính sách hết hạn." };
  }
  if (profile.shape === "records" || profile.consistency === "batch" ||
      profile.size > 1024) {
    return {
      kind: "indexeddb",
      reason: profile.scope === "tab"
        ? "Bản ghi cần mô hình DB; vòng đời tab phải tự thiết kế."
        : "Cần bản ghi hoặc nhóm cập nhật; không chọn theo tốc độ giả định."
    };
  }
  return profile.scope === "tab"
    ? { kind: "session", reason: "Chuỗi nhỏ trong phiên tab, có đường mặc định." }
    : { kind: "local", reason: "Tùy chọn nhỏ cho lần mở sau, cho phép bị mất." };
}

// Đây chỉ là tập con tự viết cho fixture chuỗi.
// limit đếm UTF-16 code units của khóa + giá trị, KHÔNG phải quota trình duyệt.
function createStringMock(limit = 180) {
  if (!Number.isSafeInteger(limit) || limit < 1) {
    throw new TypeError("Giới hạn mock không hợp lệ.");
  }
  const entries = new Map();
  let mode = "ok";
  function mockError(name) {
    const error = new Error("Lỗi cố định của mock.");
    error.name = name;
    return error;
  }
  function requireAccess() {
    if (mode === "blocked") throw mockError("SecurityError");
  }
  return Object.freeze({
    setMode(next) {
      if (!["ok", "quota", "blocked"].includes(next)) {
        throw new TypeError("Chế độ mock không hợp lệ.");
      }
      mode = next;
    },
    getItem(key) {
      requireAccess();
      if (typeof key !== "string") throw new TypeError("Mock chỉ nhận chuỗi.");
      return entries.has(key) ? entries.get(key) : null;
    },
    setItem(key, value) {
      requireAccess();
      if (typeof key !== "string" || typeof value !== "string") {
        throw new TypeError("Mock không tự ép kiểu.");
      }
      const next = new Map(entries);
      next.set(key, value);
      let units = 0;
      for (const [k, v] of next) units += k.length + v.length;
      if (mode === "quota" || units > limit) {
        throw mockError("QuotaExceededError");
      }
      entries.set(key, value); // Chỉ đổi sau khi toàn bộ kiểm tra thành công.
    },
    wipeModel() { entries.clear(); },
    modelSize() { return entries.size; }
  });
}

function readPreference(store) {
  let raw;
  try {
    raw = store.getItem("demo:theme");
  } catch {
    return { state: "unavailable" };
  }
  if (raw === null) return { state: "missing" };
  try {
    const data = JSON.parse(raw);
    if (!data || typeof data !== "object" || Array.isArray(data) ||
        data.version !== 1 ||
        !["compact", "spacious"].includes(data.layout)) {
      return { state: "invalid" };
    }
    return { state: "valid", layout: data.layout };
  } catch {
    return { state: "invalid" };
  }
}

// Chuẩn bị cả nhóm trước khi thay Map. Không phải polyfill giao dịch IndexedDB.
function prepareCards(previous, rows) {
  if (!Array.isArray(rows) || rows.length < 1 || rows.length > 4) {
    throw new TypeError("Nhóm fixture phải có 1–4 thẻ.");
  }
  const next = new Map(previous);
  const seen = new Set();
  for (const row of rows) {
    if (!row || !["card-1", "card-2"].includes(row.id) ||
        !["DOM", "Events"].includes(row.topic) ||
        !Number.isInteger(row.level) || row.level < 0 || row.level > 3 ||
        seen.has(row.id)) {
      throw new TypeError("Thẻ fixture không hợp lệ.");
    }
    seen.add(row.id);
    next.set(row.id, { id: row.id, topic: row.topic, level: row.level });
  }
  return next;
}

function createDecisionLab() {
  let memory;
  let session;
  let local;
  let records;
  let responses;
  let now;
  const responseKey = "public-guide-v1"; // Nhãn mock, không phải URL thật.
  function reset() {
    memory = new Map();
    session = new Map();
    local = createStringMock();
    records = new Map();
    responses = new Map();
    now = 0;
  }
  reset();

  function savePreference(layout) {
    // RAM là trạng thái đang dùng; nó không được gọi là bản lưu bền.
    memory.set("theme", layout);
    try {
      local.setItem("demo:theme", JSON.stringify({ version: 1, layout }));
      return "saved-model";
    } catch (error) {
      return error.name === "QuotaExceededError"
        ? "memory-only:quota" : "memory-only:unavailable";
    }
  }
  function responseState() {
    const entry = responses.get(responseKey);
    if (!entry) return "missing";
    return now >= entry.expiresAt ? "expired" : "fresh";
  }
  function snapshot() {
    const saved = readPreference(local);
    return {
      fakeTime: now,
      counts: {
        memory: memory.size, session: session.size,
        local: local.modelSize(), records: records.size,
        responses: responses.size
      },
      memoryKeys: Array.from(memory.keys()).sort(),
      savedPreference: saved,
      effectiveLayout: memory.get("theme") ??
        (saved.state === "valid" ? saved.layout : "compact"),
      cards: Array.from(records.values(), (row) => ({ ...row })),
      response: responseState()
    };
  }
  function run(action) {
    switch (action) {
      case "seed": {
        memory.set("panel", "overview");
        session.set("demo:step", "2");
        const saved = savePreference("compact");
        records = prepareCards(records, [
          { id: "card-1", topic: "DOM", level: 1 },
          { id: "card-2", topic: "Events", level: 2 }
        ]);
        responses.set(responseKey, {
          body: "Hướng dẫn DOM công khai giả lập.", expiresAt: now + 5
        });
        return "Đã tạo fixture trong RAM; cấu hình: " + saved + ".";
      }
      case "reload":
        memory.clear();
        return "Chỉ xóa RAM tạm theo giả định reload của mô hình.";
      case "tab":
        memory.clear();
        session.clear();
        return "Mô phỏng tab độc lập, không có bước sao chép từ opener.";
      case "quota":
        local.setMode("quota");
        return "Đổi bố cục: " + savePreference("spacious") + ".";
      case "block":
        local.setMode("blocked");
        return "Đổi bố cục: " + savePreference("spacious") + ".";
      case "allow":
        local.setMode("ok");
        return "Mock cho truy cập lại; chưa tự ghi lại bố cục.";
      case "retry":
        return "Thử ghi mẫu: " +
          savePreference(memory.get("theme") ?? "compact") + ".";
      case "abort": {
        try {
          records = prepareCards(records, [
            { id: "card-1", topic: "DOM", level: 3 },
            { id: "card-2", topic: "Events", level: -1 }
          ]);
          return "Không mong đợi: nhóm sai đã được nhận.";
        } catch {
          return "Đã từ chối cả nhóm fixture sai; Map cũ được giữ.";
        }
      }
      case "advance":
        now += 5;
        return "Đã tăng đồng hồ giả 5 nhịp; chưa tự xóa phản hồi.";
      case "read": {
        const state = responseState();
        if (state === "expired") responses.delete(responseKey);
        return state === "fresh" ? responses.get(responseKey).body
          : "Không có phản hồi mẫu còn hiệu lực: " + state + ".";
      }
      case "loss":
        local.wipeModel();
        records.clear();
        responses.clear();
        return "Xóa ba bản lưu dài hạn mô phỏng; không phải eviction thật.";
      case "reset":
        reset();
        return "Đã xóa mọi mô hình, lỗi giả và đồng hồ của demo.";
      default:
        throw new TypeError("Không có thao tác mô phỏng này.");
    }
  }
  return Object.freeze({ run, snapshot });
}

function runContract() {
  let checks = 0;
  function expect(condition, label) {
    if (!condition) throw new Error("FAIL: " + label);
    checks += 1;
  }
  function rejects(fn, label) {
    let failed = false;
    try { fn(); } catch { failed = true; }
    expect(failed, label);
  }
  const expected = {
    panel: "memory", wizard: "session", theme: "local",
    cards: "indexeddb", guide: "cache", private: "none"
  };
  for (const [id, kind] of Object.entries(expected)) {
    expect(chooseStorage(SCENARIOS[id]).kind === kind, "choice:" + id);
  }
  rejects(() => chooseStorage(null), "invalid profile");
  rejects(() => chooseStorage({ ...SCENARIOS.theme, size: -1 }), "size");
  expect(chooseStorage({ ...SCENARIOS.theme, size: 1025 }).kind ===
    "indexeddb", "large policy");
  expect(chooseStorage({ ...SCENARIOS.cards, scope: "tab" }).reason
    .includes("vòng đời tab"), "tab records caveat");

  const mock = createStringMock(10);
  expect(mock.getItem("a") === null, "missing string");
  mock.setItem("a", "one");
  expect(mock.getItem("a") === "one", "stored string");
  rejects(() => mock.setItem("b", "1234567890"), "mock quota");
  expect(mock.getItem("a") === "one", "failed write keeps previous");
  rejects(() => mock.setItem("a", {}), "no coercion in mock");
  mock.setMode("blocked");
  rejects(() => mock.getItem("a"), "blocked read");
  mock.setMode("ok");
  expect(mock.getItem("a") === "one", "allow not wipe");

  const fixtureReader = (raw) => ({ getItem() { return raw; } });
  expect(readPreference(fixtureReader(null)).state === "missing", "no JSON");
  expect(readPreference(fixtureReader("{")).state === "invalid", "bad JSON");
  expect(readPreference(fixtureReader("[]")).state === "invalid", "array");
  expect(readPreference(fixtureReader('{"version":2,"layout":"compact"}'))
    .state === "invalid", "schema version");
  expect(readPreference(fixtureReader('{"version":1,"layout":"compact"}'))
    .layout === "compact", "valid preference");

  const lab = createDecisionLab();
  expect(lab.snapshot().counts.records === 0, "empty lab");
  lab.run("seed");
  let snap = lab.snapshot();
  expect(snap.counts.memory === 2, "two RAM entries");
  expect(snap.counts.session === 1 && snap.counts.local === 1, "small stores");
  expect(snap.counts.records === 2 && snap.response === "fresh", "fixtures");
  lab.run("quota");
  expect(lab.snapshot().effectiveLayout === "spacious", "RAM fallback");
  expect(lab.snapshot().savedPreference.layout === "compact", "not persisted");
  lab.run("reload");
  expect(lab.snapshot().counts.memory === 0, "reload clears RAM");
  expect(lab.snapshot().effectiveLayout === "compact", "old saved value");
  expect(lab.snapshot().counts.session === 1, "reload keeps model session");
  lab.run("tab");
  expect(lab.snapshot().counts.session === 0, "independent tab");
  expect(lab.snapshot().counts.local === 1, "tab keeps model local");
  lab.run("allow");
  lab.run("seed");
  const before = JSON.stringify(lab.snapshot().cards);
  lab.run("abort");
  expect(JSON.stringify(lab.snapshot().cards) === before, "whole batch refused");
  lab.run("advance");
  expect(lab.snapshot().response === "expired", "TTL boundary");
  expect(lab.snapshot().counts.responses === 1, "no automatic deletion");
  lab.run("read");
  expect(lab.snapshot().counts.responses === 0, "application removes expired");
  lab.run("block");
  expect(lab.snapshot().savedPreference.state === "unavailable", "read fallback");
  lab.run("allow");
  expect(lab.snapshot().savedPreference.layout === "compact", "allow no autosave");
  lab.run("retry");
  expect(lab.snapshot().savedPreference.layout === "spacious", "explicit retry");
  lab.run("loss");
  expect(lab.snapshot().counts.records === 0 &&
    lab.snapshot().savedPreference.state === "missing", "modeled loss");
  expect(lab.snapshot().effectiveLayout === "spacious", "RAM still available");
  const detached = lab.snapshot();
  detached.counts.memory = 900;
  expect(lab.snapshot().counts.memory !== 900, "snapshot is detached");
  lab.run("reset");
  snap = lab.snapshot();
  expect(Object.values(snap.counts).every((n) => n === 0), "reset all models");
  expect(snap.fakeTime === 0 && snap.effectiveLayout === "compact", "reset default");
  lab.run("seed");
  expect(lab.snapshot().savedPreference.state === "valid", "reset error modes");
  expect(createDecisionLab().snapshot().counts.records === 0, "isolated lab");
  rejects(() => lab.run("unknown"), "reject unknown action");
  return { result: "PASS", assertions: checks };
}

if (typeof document !== "undefined") {
  const lab = createDecisionLab();
  const scenario = document.getElementById("scenario");
  const choice = document.getElementById("choice");
  const status = document.getElementById("status");
  const output = document.getElementById("snapshot");
  function showChoice() {
    const result = chooseStorage(SCENARIOS[scenario.value]);
    choice.textContent = result.kind + ": " + result.reason;
  }
  function render() {
    output.textContent = JSON.stringify(lab.snapshot(), null, 2);
  }
  scenario.addEventListener("change", showChoice);
  for (const button of document.querySelectorAll("button[data-action]")) {
    button.addEventListener("click", () => {
      try {
        status.textContent = lab.run(button.dataset.action);
      } catch {
        status.textContent = "Thao tác mô hình không hợp lệ.";
      }
      render();
    });
  }
  document.getElementById("checks").addEventListener("click", () => {
    const target = document.getElementById("check-result");
    try {
      const report = runContract();
      target.textContent = report.result + ": " + report.assertions +
        " assertions mô hình; không phải kiểm thử kho trình duyệt.";
    } catch (error) {
      target.textContent = error.message;
    }
  });
  showChoice();
  render();
}
  </script>
</body>
</html>
```

### 6.3. Những gì các hàm chịu trách nhiệm

`chooseStorage` không có tác dụng phụ. Nó chỉ đọc một mô tả nhu cầu đã kiểm tra và trả một đề xuất. Nhờ vậy, lỗi phân loại không bị trộn với lỗi môi trường lưu trữ.

`createStringMock` chỉ nhận chuỗi, có giới hạn tự đặt và ba chế độ giả. Nó **cố ý không phải polyfill**: không ép kiểu như API thật, không phát `storage` event, không có phân vùng origin, không có I/O hay cạnh tranh nhiều tiến trình.

`readPreference` phân biệt bốn kết quả: thiếu, không truy cập được, sai cấu trúc và hợp lệ. Nó không dò khóa khác khi đọc lỗi. Nó cũng không trả nguyên object đã parse, chỉ trả field được cho phép.

`prepareCards` chuẩn bị một Map mới rồi mới thay tham chiếu. Nếu hàng thứ hai sai, bản cũ không bị đổi dở dang. Đây là cách biểu diễn bất biến “cả nhóm hoặc không có gì” trong mô hình thuần JavaScript, không phải cách triển khai giao dịch IndexedDB bằng cách chép toàn bộ database vào RAM.

`createDecisionLab` sở hữu toàn bộ fixture, đồng hồ và các nút mô phỏng. Lần gọi mới tạo trạng thái độc lập. `snapshot` trả object mới để giao diện không sửa ngược dữ liệu qua ảnh chụp.

`runContract` tự tạo lab riêng. Chạy kiểm tra không được làm mất fixture đang quan sát trên giao diện. Đường hiển thị dùng `textContent`, không dựng HTML từ body mô phỏng.

### 6.4. Kết quả quan sát cần mong đợi

Thực hiện từng chuỗi từ **Đặt lại mô hình**:

| Chuỗi thao tác | Kết quả trong mô hình | Ý nghĩa |
| --- | --- | --- |
| Tạo fixture | RAM 2, phiên 1, cấu hình 1, thẻ 2, phản hồi 1 | Phân loại theo nhu cầu |
| Tạo fixture → Reload | RAM 0, các nhóm còn lại giữ | Chỉ là giả định vòng đời đã lập trình |
| Tạo fixture → Tab độc lập | RAM và phiên về 0 | Không mô phỏng sao chép opener |
| Tạo fixture → Quota | Bố cục đang dùng `spacious`, bản lưu vẫn `compact` | Đang dùng không đồng nghĩa đã lưu |
| Quota → Mở lại → Lưu lại | Bản lưu thành `spacious` | Cần thử ghi rõ ràng |
| Tạo fixture → Thử nhóm thẻ sai | Cả hai thẻ giữ giá trị cũ | Không nhận nửa nhóm |
| Tạo fixture → Đồng hồ +5 | Phản hồi `expired` nhưng vẫn đếm 1 | Chính sách hết hạn chưa tự xóa |
| Chuỗi trên → Đọc phản hồi | Phản hồi bị loại, số lượng về 0 | Ứng dụng chủ động thực thi chính sách |
| Tạo fixture → Mất bản lưu | Cấu hình, thẻ, phản hồi rỗng; RAM còn | Mất bản lưu không đồng nghĩa mất mọi trạng thái |
| Đặt lại | Mọi số lượng 0, thời gian 0, mặc định `compact` | Xóa hoàn toàn mô hình riêng của demo |

Chuỗi “Quota → Mở lại → Lưu lại” giả định bạn vừa tạo fixture theo dòng trước. Không nên lấy một hàng độc lập rồi suy ra lịch sử của một hàng khác.

### 6.5. Ba quyết định thiết kế và đầu ra nghiệm thu

1. **Chọn chính sách trước, adapter sau.** Sáu mô tả cố định đi qua hàm thuần, nên có thể kiểm tra quyết định “không lưu” mà không phải tạo một bản ghi nhạy cảm. Cái giá là bộ phân loại này không tự khám phá mọi yêu cầu sản phẩm; đầu vào ngoài hợp đồng bị từ chối thay vì đoán.
2. **Phân biệt trạng thái theo quyền sở hữu.** RAM giữ bố cục đang dùng; mock chuỗi giữ bố cục đã ghi. Ca quota cố ý để hai giá trị khác nhau, vì chép ngược kết quả mới vào nhãn “đã lưu” sẽ che mất lỗi. Snapshot tách khỏi các Map để view không vô tình sửa dữ liệu lõi.
3. **Thử ngoại lệ bằng fixture xác định.** Đồng hồ giả tới đúng biên 5 nhịp, nhóm thẻ có đúng một hàng sai và cờ truy cập tạo ba đường độc lập. Không cần gây áp lực dung lượng hay gọi API thật để chứng minh các bất biến của mô hình. Đổi sang adapter native sẽ cần bộ kiểm thử khác, không kế thừa bằng chứng này.

Đầu ra đầy đủ cần đạt là: sau seed có số lượng 2/1/1/2/1, quota không sửa bản ghi cũ, nhóm sai không cập nhật dở và phản hồi hết hạn không được phục vụ như còn mới. Nhánh ngoại lệ không làm chức năng quan sát mất khả năng chạy; reset chỉ tác động trạng thái riêng của lab trong RAM.

## 7. Hợp đồng lỗi: đừng biến thất bại thành thành công giả

### 7.1. Đang dùng, đã ghi và đã khôi phục

Ba thông báo khác nhau:

- **Đang dùng bố cục rộng:** UI đã đổi.
- **Đã ghi bố cục vào mô hình:** thao tác ghi trong mock đã xong.
- **Đã khôi phục từ mô hình:** sau nút reload mô phỏng, giá trị đọc lại hợp lệ.

Trong sản phẩm, không được thay cụm “mô hình” bằng “lưu bền vĩnh viễn”. Ngay cả một lần ghi API thật thành công cũng không chứng minh dữ liệu sẽ tồn tại trước mọi lần xóa, hỏng thiết bị hoặc thay đổi môi trường.

Demo cho thấy một trường hợp dễ gây hiểu lầm: ghi `spacious` thất bại nhưng RAM vẫn giữ nó; sau reload mô phỏng, ứng dụng quay lại `compact` đã lưu trước đó. Đó không phải lỗi của nút reload. Đó là hệ quả của việc **hai tầng trạng thái đang khác nhau**.

### 7.2. Vì sao phải kiểm tra dữ liệu sau đọc?

Fixture dưới đây là JSON hợp lệ nhưng không thuộc schema hiện tại:

```json
{"version": 2, "layout": "compact"}
```

Hàm `readPreference` từ chối nó vì bài chỉ hiểu version 1. Đây là lựa chọn an toàn cho dữ liệu tái tạo được: dùng mặc định và giải thích rõ. Không âm thầm coi version 2 là version 1.

Một chuỗi bị cắt, một array rỗng hoặc object có `layout` không thuộc danh sách cũng phải có kết quả xác định. Đừng để `JSON.parse` thành “giấy chứng nhận đúng nghiệp vụ”.

### 7.3. Lỗi và cách phản ứng trong bài mẫu

| Dấu hiệu | Nguyên nhân trong mô hình | Cách xử lý phù hợp |
| --- | --- | --- |
| `missing` | Chưa tạo hoặc đã xóa fixture | Dùng mặc định, cho tạo lại |
| `invalid` | Chuỗi không đúng schema | Không dùng field chưa kiểm tra |
| `unavailable` | Mock đang chặn đọc | Tiếp tục chức năng không cần lưu |
| `memory-only:quota` | Mock từ chối ghi | Thông báo chỉ dùng tạm |
| Nhóm thẻ bị từ chối | Một hàng không hợp lệ | Giữ cả nhóm cũ |
| `expired` | Đồng hồ giả tới hạn ứng dụng đặt | Không phục vụ như bản còn mới |
| Bản lưu trống sau “mất” | Tình huống mất giả lập | Không khẳng định đã phục hồi từ kho khác |

Lỗi quota trong demo là cờ cố định. Không cần và không nên tạo dữ liệu lớn để lấp đầy kho trình duyệt nhằm chạy bài học này.

## 8. Phản hồi có body: một thí nghiệm độc lập, không mạng

Mô hình `responses` ở trên giữ chuỗi và metadata, không giữ đối tượng `Response` thật. Để thấy một khác biệt quan trọng, ta có thể tạo một Response tổng hợp trong RAM:

```js
async function inspectSyntheticBody() {
  const original = new Response(
    JSON.stringify({ title: "DOM", revision: 1 }),
    {
      status: 200,
      headers: { "Content-Type": "application/json" }
    }
  );
  const copy = original.clone(); // Tạo nhánh trước khi đọc body.
  const text = await original.text();
  const value = await copy.json();
  let secondReadRejected = false;
  try {
    await original.text();
  } catch (error) {
    secondReadRejected = error && error.name === "TypeError";
  }
  return {
    title: value.title,
    samePayload: JSON.parse(text).revision === value.revision,
    originalUsed: original.bodyUsed,
    copyUsed: copy.bodyUsed,
    secondReadRejected
  };
}
```

Gọi `inspectSyntheticBody()` trong một môi trường thử nghiệm có `Response`. Kết quả mong đợi: `title` là `"DOM"` và bốn field boolean đều `true`.

Body phản hồi có trạng thái sử dụng; việc đọc nó không giống đọc lại một thuộc tính chuỗi bất biến. Cần quyết định nơi nào sở hữu quyền tiêu thụ body và tạo bản sao trước khi tiêu thụ nếu thực sự cần hai nhánh. Với dữ liệu lớn, không nhân bản vô hạn các nhánh đọc chỉ để tiện lập trình. [Fetch Standard, Body và Response](https://fetch.spec.whatwg.org/#body-mixin).

Đoạn này không gọi `fetch`, không mở cache thật và không chứng minh các quy tắc `Cache.put`, matching, HTTP cache hay CORS. Nó chỉ kiểm tra đối tượng phản hồi tổng hợp và việc tiêu thụ body.

## 9. Đưa quyết định vào kiến trúc giao diện

Đừng để một event handler vừa quyết định kho, vừa parse dữ liệu, vừa thay DOM ở mọi nơi. Có thể chia trách nhiệm như sau:

```text
Nhu cầu đã định nghĩa
        |
        v
Chính sách chọn nơi giữ
        |
        v
Adapter có hợp đồng đọc / ghi / xóa
        |
        v
Kết quả có trạng thái rõ ràng
        |
        v
View model -> DOM qua textContent
```

Trong bài mẫu, adapter là mock hữu hạn. Khi triển khai thực, bạn cần adapter riêng cho API đã chọn, với kiểm tra môi trường và vòng đời tương ứng. Không chỉ thay một tên hàm rồi tuyên bố mock trở thành IndexedDB.

### 9.1. Hợp đồng adapter không nên xóa mất ý nghĩa lỗi

Có thể dùng các kiểu kết quả ở mức ý tưởng:

```text
readPreference -> missing | invalid | unavailable | valid(value)
savePreference -> saved | memory-only(reason)
readPublicCopy -> missing | expired | fresh(value)
saveCardGroup  -> completed | aborted(reason)
```

Các nhóm này cố ý không dùng chung một boolean `true/false`. UI cần biết nên dùng mặc định, giải thích chưa lưu hay báo bản phản hồi hết hạn. Nhưng UI không cần biết toàn bộ chi tiết triển khai của kho.

Không nên trả `saved` trong nhánh bắt lỗi chỉ để giữ giao diện “màu xanh”. Cũng không nên để một lỗi lưu tùy chọn vô hiệu hóa toàn bộ phần đọc nội dung vốn không cần lưu.

### 9.2. Version dữ liệu khác version tài nguyên

`version: 1` trong cấu hình mô tả cách diễn giải dữ liệu cấu hình. `public-guide-v1` là nhãn fixture phản hồi của bài. Hai số này không buộc phải tăng cùng lúc.

Nếu thay cấu trúc thẻ, ta cần quy tắc dữ liệu bản ghi. Nếu thay body hướng dẫn, ta cần quy tắc cập nhật bản phản hồi. Tách tên và quyền sở hữu giúp tránh thao tác dọn một kho vô tình làm mất dữ liệu không liên quan.

Trong demo, `reset` được phép tạo lại toàn bộ các Map vì chúng thuộc duy nhất một phiên lab. Điều đó không cho phép đổi sang lời gọi xóa toàn bộ storage của một origin trong sản phẩm.

### 9.3. Một bản quyết định ngắn có thể lưu cùng mã nguồn

Với tình huống `theme`:

> Giữ lựa chọn bố cục không nhạy cảm, chỉ hai giá trị được chấp nhận. Mong nhớ ở lần mở sau nhưng chấp nhận mất. Thiếu hoặc sai thì dùng compact. Ghi lỗi vẫn cho đổi UI nhưng báo dùng tạm. Không lưu danh tính. Chỉ xóa khóa cấu hình của tính năng.

Với tình huống `cards`:

> Bản ghi công khai, có ID, cần thay một nhóm nhất quán. Dữ liệu mẫu dựng lại được. Không dùng body cache làm nguồn chuẩn để sửa thẻ. Khi thao tác nhóm thất bại, giữ nhóm cũ và báo chưa cập nhật.

Hai bản quyết định này thường hữu ích hơn câu “dùng công nghệ hiện đại nhất”.

## 10. Kiểm chứng và giới hạn bằng chứng

### 10.1. Những gì có thể kiểm tra tự động ngay

Nút hợp đồng chạy các khẳng định về:

- Sáu kết quả phân loại, dữ liệu đầu vào sai và ngưỡng chính sách riêng của bài.
- Mock chuỗi: thiếu, ghi, giới hạn, chặn và giữ giá trị cũ sau lỗi.
- Kiểm tra JSON/schema bằng fixture cố định.
- Vòng đời đã lập trình của các nút reload, tab, mất bản lưu và reset.
- Nhóm thẻ bị từ chối toàn bộ, không thay dở một hàng.
- Biên hết hạn đúng tại nhịp thứ 5, chưa xóa trước khi đọc.
- Sự khác nhau giữa bố cục đang dùng và bản lưu mô phỏng.
- Lab độc lập và ảnh chụp không sửa ngược trạng thái.

Nếu một khẳng định sai, hàm ném lỗi với nhãn `FAIL`. Đó là dấu hiệu cần sửa logic mô hình hoặc sửa kỳ vọng không đúng, không phải lý do bỏ kiểm tra.

### 10.2. Những gì mô hình không chứng minh

| Hạng mục | Bằng chứng từ demo |
| --- | --- |
| Hàm chọn kho, schema, đường lui | Có thể kiểm bằng hợp đồng |
| Cập nhật Map theo nhóm trong bài | Có thể kiểm bằng fixture |
| Sự kiện DOM và hiển thị | Cần chạy thử giao diện riêng |
| Storage API thật, quota, phân vùng, eviction | Không có |
| Giao dịch IndexedDB, nâng schema, blocked | Không có |
| Cache API thật, matching, offline navigation | Không có |
| Hiệu năng, dung lượng, độ bền dữ liệu | Không có |
| Trải nghiệm bàn phím và công nghệ hỗ trợ | Cần đánh giá trực tiếp |

Khi soạn bài, logic JavaScript được kiểm tra trong môi trường Node với fixture và shim DOM có kiểm soát; đoạn Response dùng API tổng hợp sẵn có của Node. Đây không phải thử nghiệm storage của trình duyệt, không đo I/O và không xác nhận giao diện đã được dùng bằng bàn phím hoặc trình đọc màn hình thật.

Trong Phase 2, bài được đối chiếu độc lập với các nguồn sơ cấp ở cuối bài. Trên Node v24.24.0, 48 assertions công bố, 85 assertions logic/Response/lời giải bổ sung và 38 assertions DOM/event-shim đều PASS; 5 đơn vị JS/script/JSON parse được. Các guard của harness ghi nhận 0 lần truy cập native storage và 0 lời gọi mạng. Shim không có layout, activation, quota, persistence hay công nghệ hỗ trợ native, nên không bổ sung bằng chứng cho những hạng mục đó.

Trong một dự án thực, hãy lập bộ kiểm thử tích hợp riêng trên dữ liệu thử nghiệm được phép. Không dùng kho có dữ liệu của người dùng để “xem thử”. Việc lựa chọn một API và việc xác nhận adapter của nó hoạt động là hai đầu việc khác nhau.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa trong tình huống bài |
| --- | --- | --- |
| Chọn Web Storage vì “chỉ cần một lời gọi” cho cả nhóm thẻ | Đánh đồng cú pháp ngắn với bất biến cập nhật; chuỗi đọc–sửa–ghi nhiều khóa không tự thành giao dịch | Ghi rõ yêu cầu cả nhóm; dùng mô hình bản ghi/giao dịch phù hợp, kiểm tra complete và abort ở adapter IndexedDB thật |
| Báo “đã lưu” khi UI đổi sang spacious dù mock ném lỗi | Trộn trạng thái RAM với kết quả ghi, khiến người dùng kỳ vọng khôi phục được | Giữ hai tầng riêng; nhãn memory-only phải nói chỉ dùng tạm, kiểm lại sau reload mô phỏng |
| Dùng object sau JSON.parse mà bỏ qua version | Parse chỉ xác nhận cú pháp, không xác nhận schema hiện tại | Kiểm tra object, version và danh sách layout; chỉ trả field được cho phép, sai thì dùng đường mặc định |
| Coi phản hồi trong Cache API sẽ tự hết hạn theo header | Nhầm kho phản hồi do ứng dụng quản lý với HTTP cache | Đặt chính sách cập nhật/hết hạn riêng; với fixture kiểm tra tại now bằng expiresAt và loại bản không còn hiệu lực |
| Coi request success là cả giao dịch IndexedDB đã xong | Một request có kết quả nhưng giao dịch còn có thể abort | UI theo dõi hoàn tất của giao dịch, không chốt chỉ vì một request thành công |
| Reset tính năng bằng cách xóa toàn origin | Nhầm quyền sở hữu lab riêng với kho dùng chung, có thể làm mất dữ liệu tính năng khác | Chỉ dọn khóa/store/cache do tính năng sở hữu; reset toàn Map chỉ hợp lệ trong mock riêng của bài |
| Suy ra persistence thật từ nút Reload mô phỏng | Nút chỉ xóa một số Map theo code, không có I/O hoặc phục hồi phiên native | Gắn nhãn mô phỏng trên UI; ghi native storage/quota/eviction là chưa kiểm thử và xác nhận adapter riêng |
| Sao lưu tùy chọn vào mọi kho rồi tự khôi phục sau khi bị xóa | Tăng bản sao và chống lại lựa chọn xóa của người dùng | Chỉ giữ dữ liệu tối thiểu có lý do; thiếu hoặc bị xóa thì về mặc định, không tìm bản sao cũ |

Bảng này mô tả lỗi quyết định và quyền sở hữu. Nó không yêu cầu kích hoạt lỗi trên kho thật hay thay fixture nhỏ bằng dữ liệu người dùng.

## Bài thực hành

Các bài đều dùng fixture thường trong RAM. Không thêm trường nhạy cảm, truy cập kho thật hoặc bật mạng để hoàn thành.

### Bài 1. Biện hộ cho lựa chọn, không chỉ nêu tên

Một bộ lọc chủ đề chỉ cần trong lượt hiển thị. Một tùy chọn cỡ chữ mong nhớ lần sau. Một nhóm thẻ cần tra theo ID và cập nhật cùng nhau.

Với mỗi trường hợp, ghi: nơi giữ, lý do, hậu quả nếu mất và đường lui. Không dùng câu “vì nhanh nhất” nếu không có yêu cầu hay đo đạc tương ứng.

<details>
<summary>Tự đối chiếu bài 1</summary>

- Bộ lọc: RAM; chỉ phục vụ lượt hiện tại; mất thì trở về tất cả chủ đề.
- Cỡ chữ: một tùy chọn nhỏ, có thể cân nhắc Web Storage; mất thì dùng mặc định dễ đọc; ghi lỗi vẫn cho đổi trong RAM và báo dùng tạm.
- Nhóm thẻ: cân nhắc IndexedDB vì định danh và giao dịch; fixture mất thì tạo lại; cập nhật lỗi thì giữ nhóm cũ.

Có thể chọn RAM cho cả ba nếu sản phẩm không cần khôi phục. Điều quan trọng là không hứa một vòng đời mà giải pháp không đáp ứng.

</details>

### Bài 2. Dự đoán trạng thái trước khi bấm

Từ mô hình mới, chạy: Tạo fixture → Quota → Reload. Dự đoán:

1. Bố cục sau quota.
2. Bố cục sau reload mô phỏng.
3. Số phần tử mô hình phiên.
4. Vì sao hai bố cục khác nhau.

<details>
<summary>Tự đối chiếu bài 2</summary>

Sau quota, bố cục đang dùng là `spacious` trong RAM, còn cấu hình đã ghi vẫn `compact`. Reload mô phỏng xóa RAM tạm, nên bố cục thành `compact`. Mô hình phiên vẫn có một mục.

Nhánh lỗi không ghi đè giá trị cũ. Thông báo “dùng tạm” phản ánh đúng tình trạng; thông báo “đã lưu bố cục rộng” sẽ sai.

</details>

### Bài 3. Chứng minh không nhận nửa nhóm

Trong một hàm thử riêng, tạo Map chứa hai thẻ hợp lệ. Gọi `prepareCards` với hàng đầu hợp lệ nhưng khác trước, hàng thứ hai có `level: -1`. Chứng minh Map gốc vẫn nguyên.

<details>
<summary>Một lời giải bài 3</summary>

```js
function proveNoPartialBatch() {
  const initial = new Map([
    ["card-1", { id: "card-1", topic: "DOM", level: 1 }],
    ["card-2", { id: "card-2", topic: "Events", level: 2 }]
  ]);
  const before = JSON.stringify(Array.from(initial));
  let refused = false;
  try {
    prepareCards(initial, [
      { id: "card-1", topic: "DOM", level: 3 },
      { id: "card-2", topic: "Events", level: -1 }
    ]);
  } catch {
    refused = true;
  }
  return refused && JSON.stringify(Array.from(initial)) === before;
}
```

Kết quả phải là `true`. Điểm quyết định là `prepareCards` không sửa trực tiếp object cũ và không thay Map bên ngoài trước khi kiểm tra toàn nhóm.

Đây là bằng chứng của hàm thuần trong bài. Không được đổi tên bài kiểm này thành “đã test transaction IndexedDB”.

</details>

### Bài 4. Kiểm tra đúng biên hết hạn

Không sửa đồng hồ hệ thống. Dùng lab mới, tạo fixture, tăng đúng 5 nhịp, xem snapshot rồi đọc phản hồi. Vì sao có lúc `expired` đi cùng số lượng 1?

<details>
<summary>Tự đối chiếu bài 4</summary>

`responseState` chỉ tính trạng thái, không xóa. Sau 5 nhịp, điều kiện `now >= expiresAt` đúng nhưng Map còn mục đó. Lệnh `read` mới thực thi chính sách loại phản hồi hết hạn.

Đây là TTL do ứng dụng tự đặt cho mô hình. Không có TTL tự động nào được cài vào Cache API thật, vì demo không dùng API ấy.

</details>

### Bài 5. Đánh giá một đề xuất quá tay

Một đồng đội muốn làm ba việc cho tùy chọn bố cục: lưu toàn bộ object hồ sơ, chép thêm bản dự phòng vào mọi kho và tự khôi phục lại sau khi người dùng xóa.

Viết đề xuất thay thế trong tối đa sáu câu. Phải giải quyết đủ: dữ liệu tối thiểu, quyền xóa, thông báo ghi lỗi và mức hứa về độ bền.

<details>
<summary>Một lời giải bài 5</summary>

Chỉ giữ một lựa chọn bố cục được cho phép và phiên bản schema. Không cần hồ sơ hoặc bản sao ở nhiều kho cho tính năng này. Nếu thiếu, sai hoặc bị xóa, dùng bố cục mặc định. Nếu ghi thất bại, vẫn cho dùng bố cục mới trong RAM nhưng nói rõ chưa lưu cho lần sau. Việc xóa phải được tôn trọng, không tự dựng lại bản sao cũ. Tính năng không hứa giữ dữ liệu vĩnh viễn.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một biến `Map` không đủ để hứa khôi phục ở lần mở sau?
2. Khi JSON parse thành công, ta còn cần kiểm tra điều gì?
3. Tại sao nhóm bản ghi có thể phù hợp IndexedDB hơn một chuỗi JSON lớn?
4. Vì sao Cache API không thay thế mọi loại database?
5. Một thông báo UI nên nói gì khi RAM đã đổi nhưng ghi thất bại?
6. Nút “Tab độc lập mô phỏng” bỏ qua chi tiết nền tảng nào?

<details>
<summary>Đáp án ngắn</summary>

1. Nó thuộc trạng thái môi trường chạy; tạo lại môi trường không khôi phục Map cũ. Muốn hứa khôi phục cần một cơ chế lưu và đường đọc đã được kiểm chứng, không chỉ một biến còn sống.
2. Cần kiểm tra schema, version, tập giá trị và field được phép. JSON hợp lệ vẫn có thể là array hoặc version ứng dụng không hiểu; parse thành công chưa cho phép đưa dữ liệu lên UI.
3. Vì khóa, chỉ mục và phạm vi giao dịch khớp yêu cầu tra/cập nhật bản ghi. Một chuỗi lớn không tự cho bất biến cả nhóm, nhưng kích thước nhỏ cũng không tự bắt buộc dùng IndexedDB.
4. Đơn vị của Cache API là yêu cầu/phản hồi với quy tắc matching; điều đó không thay thế mọi truy vấn bản ghi theo field. Kho cũng không tự viết chính sách cập nhật và hết hạn của ứng dụng.
5. Nói “Đang dùng tạm, chưa lưu cho lần sau”, vì chỉ trạng thái RAM đã đổi. Nếu UI khẳng định đã lưu, reload có thể làm người dùng bất ngờ khi quay về giá trị cũ.
6. Nó chủ ý bỏ qua sao chép session từ opener, phục hồi phiên và phân vùng cụ thể của trình duyệt. Vì chỉ có một Map bị clear theo lệnh, không được suy ra mọi tab thật đều bắt đầu trống.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi được vòng đời và đường khi mất cho từng nhu cầu, không chỉ tên API.
- [ ] Sáu fixture chỉ có dữ liệu tổng hợp; nhánh private trả none mà không ghi dữ liệu nhạy cảm.
- [ ] Phân biệt kết quả memory/session/local/indexeddb/cache với hành động gọi API native.
- [ ] Mô tả được record theo ID khác request/response và vì sao không sao chép mọi dữ liệu vào mọi kho.
- [ ] Chạy seed, đối chiếu đúng số lượng 2/1/1/2/1 trong snapshot.
- [ ] Sau quota, UI dùng spacious nhưng bản lưu mô phỏng vẫn compact; không báo lưu thành công.
- [ ] Sau reload mô phỏng, RAM trống và bố cục khôi phục compact; không gọi đây là bằng chứng persistence thật.
- [ ] JSON version lạ hoặc layout ngoài danh sách trả invalid, không dùng field chưa kiểm tra.
- [ ] Nhóm thẻ có hàng thứ hai sai không sửa Map gốc; kiểm tra này không được gắn nhãn transaction IndexedDB.
- [ ] Tại nhịp 5 phản hồi expired nhưng còn một mục; sau read mục đó bị loại theo chính sách ứng dụng.
- [ ] Reset chỉ xóa mô hình RAM riêng; lựa chọn xóa của người dùng không bị bản sao khác âm thầm đảo ngược.
- [ ] Ghi rõ native browser/storage/quota/eviction/keyboard/AT chưa được kiểm thử; kế hoạch adapter không dùng kho có dữ liệu thật.

## Tổng kết

**Điểm chốt:** chọn nơi giữ theo hợp đồng dữ liệu, không theo độ quen tên API. Một thiết kế tốt biết cả lúc nên lưu, lúc không nên lưu, lúc phải dùng mặc định và lúc không được nói “đã lưu”.

## Tài liệu tham khảo

Các liên kết chính thức được đối chiếu khi soạn ngày **17/12/2026**. Living Standard và Editor’s Draft có thể thay đổi; đặc tả không phải bảng xác nhận tính năng cho mọi phiên bản trình duyệt.

1. [HTML Standard — Web storage](https://html.spec.whatwg.org/multipage/webstorage.html): hợp đồng Web Storage và phạm vi của nó.
2. [Storage Standard](https://storage.spec.whatwg.org/): mô hình lưu trữ, quota và persistence.
3. [Indexed Database API 3.0](https://w3c.github.io/IndexedDB/): bản ghi, giao dịch và vòng đời kết nối.
4. [Service Workers — Caches](https://w3c.github.io/ServiceWorker/#cache-objects): Cache API và vòng đời bản lưu phản hồi.
5. [Fetch Standard — Body](https://fetch.spec.whatwg.org/#body-mixin): tiêu thụ body và đối tượng phản hồi.
6. [HTML — Safe passing of structured data](https://html.spec.whatwg.org/multipage/structured-data.html#safe-passing-of-structured-data): tuần tự hóa dữ liệu có cấu trúc.
7. [ECMAScript — Map Objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects): Map và các thao tác trên cặp khóa/giá trị.

