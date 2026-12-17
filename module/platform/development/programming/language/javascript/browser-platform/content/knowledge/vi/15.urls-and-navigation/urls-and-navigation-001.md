# Phân tích và tạo URL bằng URL API

> **Trọng tâm bài học:** Phân tích và tạo URL bằng mô hình có cấu trúc, đồng thời giữ base, từng trường dữ liệu và thời điểm kết quả còn hiệu lực rõ ràng. **Nguyên tắc cốt lõi:** Tách phép phân tích, hợp đồng ứng dụng và hành động điều hướng; chỉ công bố một bản xem trước khi toàn bộ dữ liệu đã được chấp nhận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Dự đoán URL kết quả của tham chiếu tương đối với base tệp, base thư mục, query, fragment và chuỗi rỗng.
- Chọn đúng getter để đối chiếu scheme, host, cổng, origin, path, query và fragment.
- Thiết kế builder có miền dữ liệu rõ ràng, từ chối toàn bộ lần tạo khi một trường không hợp lệ.
- Kiểm chứng query đọc lại đúng tiếng Việt, dấu phân cách trong giá trị và quy tắc bỏ trường rỗng.
- Quản lý bản sao URL, snapshot lồng và trạng thái hết hiệu lực mà không sửa dữ liệu của bên gọi.
- Phân biệt kết quả kiểm tra hàm hoặc runtime với bằng chứng thao tác trình duyệt, mạng và công nghệ hỗ trợ.

Một ứng dụng học tập có thể cần tạo địa chỉ cho một bài, đọc bộ lọc từ một địa chỉ có sẵn, hoặc hiển thị bản xem trước trước khi người dùng quyết định mở trang. Ba việc đó đều liên quan đến URL, nhưng **phân tích một chuỗi**, **chấp nhận dữ liệu theo quy tắc ứng dụng** và **thực hiện điều hướng** là ba quyết định riêng.

Bài này dùng JavaScript để đọc và tạo URL có cấu trúc, thay vì nối chuỗi theo cảm giác. Phòng thực hành chỉ tính toán trong bộ nhớ và hiển thị văn bản. Mọi địa chỉ minh họa dùng miền hư cấu `example.invalid`; mã không gửi yêu cầu, không tạo liên kết để mở, không thay đổi thanh địa chỉ và không ghi dữ liệu vào bộ nhớ lưu trữ.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết biến, object, array, hàm, `try...catch`, sự kiện nút bấm và `textContent`. Phần query dùng một ít `URLSearchParams`; bài chỉ giới thiệu mức cần để tạo URL hoàn chỉnh, không thay thế bài chuyên sâu về tham số tìm kiếm.

URL API tách thao tác dữ liệu địa chỉ khỏi DOM và hành vi của trang. Ta có thể kiểm tra hàm xử lý địa chỉ độc lập trước khi ghép với giao diện.

## 2. Đặt đúng ranh giới trước khi gọi constructor

Hãy tưởng tượng bạn làm công cụ tạo địa chỉ bài học. Người dùng chọn chủ đề `dom`, gõ mã bài `dom-basics`, chọn ngôn ngữ `vi` và trang `2`. Công cụ cần trả về một chuỗi có thể xem xét, chưa cần mở địa chỉ đó.

| Lớp trách nhiệm | Câu hỏi | Kết quả trong bài |
| --- | --- | --- |
| Phân tích cú pháp | URL API diễn giải chuỗi thành những thành phần nào? | Một object URL hoặc lỗi phân tích |
| Hợp đồng ứng dụng | Dữ liệu có đúng miền chủ đề, mã bài, ngôn ngữ và trang không? | Chấp nhận hoặc mã lỗi ổn định |
| Hành động | Có mở, tải hay gửi tới địa chỉ đó không? | Không thực hiện trong lab |

Đừng đặt tên hàm là `isSafeUrl` nếu nó chỉ thử `new URL()`. Tên như `parseReference`, `buildLessonPreview` hay `snapshotUrl` mô tả đúng công việc hẹp hơn. Tên hàm chính xác giúp người tích hợp không sử dụng kết quả cho một cam kết mà hàm chưa kiểm tra.

Bài không xây một bộ kiểm tra URL cho mọi tình huống. Ta chỉ tạo địa chỉ từ miền cố định và các trường nhỏ do ứng dụng định nghĩa. Quyền truy cập tài nguyên vẫn thuộc hệ thống phục vụ tài nguyên; object URL không cấp quyền đó.

Một công cụ học tập cũng không cần tự “thử kết nối” để kiểm tra parser. Một URL có cấu trúc hợp lệ và một tài nguyên có thể tải là hai dữ kiện khác nhau. Giữ chúng riêng giúp bộ kiểm thử nhanh, lặp lại được và không phát sinh hành động ngoài ý định.

## 3. Một chuỗi, một base và một kết quả được tuần tự hóa

`new URL(reference, base)` tạo object từ tham chiếu và base nếu có. Khi phép phân tích thất bại, constructor ném `TypeError`. `href` là chuỗi tuần tự hóa của mô hình đã phân tích, không phải bản sao nguyên văn đầu vào. Xem [WHATWG URL Standard, lớp URL](https://url.spec.whatwg.org/#url-class) để tra hợp đồng chính thức.

```js
const base = "https://example.invalid/course/javascript/index.html";
const lesson = new URL("./dom.html?lang=vi#intro", base);

console.log(lesson.href);
// https://example.invalid/course/javascript/dom.html?lang=vi#intro
```

Không cần tự tìm dấu `?`, tự cắt dấu `#` hoặc gộp `../`. Nhưng vẫn cần biết ý nghĩa base để dự đoán đúng.

### 3.1. Base của tài nguyên và base của thư mục

Hai base sau cùng giải `./dom.html` tới thư mục `/course/javascript/`:

- `https://example.invalid/course/javascript/index.html`
- `https://example.invalid/course/javascript/`

Nhưng cặp sau khác nhau:

- `https://example.invalid/course/javascript`
- `https://example.invalid/course/javascript/`

Với tham chiếu `dom.html`, kết quả lần lượt có path `/course/dom.html` và `/course/javascript/dom.html`. Ở dòng đầu, đoạn cuối `javascript` không được tự hiểu là thư mục chỉ vì người viết nghĩ vậy.

Nếu cấu hình cung cấp một thư mục gốc, hãy lưu và truyền đúng dạng. Không thêm dấu `/` vào mọi URL đầu vào như một cách sửa chung, vì thao tác đó cũng có thể đổi ý nghĩa địa chỉ vốn là tài nguyên cụ thể.

### 3.2. Dự đoán trước khi chạy

Dùng base:

`https://example.invalid/course/javascript/index.html?view=compact#top`

| Tham chiếu | Phần sau origin trong kết quả | Cách đọc |
| --- | --- | --- |
| `./dom.html?lang=vi#intro` | `/course/javascript/dom.html?lang=vi#intro` | Thay tài nguyên trong thư mục hiện tại |
| `../browser/` | `/course/browser/` | Đi lên một đoạn rồi chọn thư mục mới |
| `/catalog?tag=dom&tag=events#lessons` | `/catalog?tag=dom&tag=events#lessons` | Bắt đầu đường dẫn từ gốc |
| `?page=2` | `/course/javascript/index.html?page=2` | Giữ path, thay query; không giữ fragment cũ |
| `#practice` | `/course/javascript/index.html?view=compact#practice` | Giữ path và query, thay fragment |
| Chuỗi rỗng | `/course/javascript/index.html?view=compact` | Tham chiếu rỗng vẫn có ý nghĩa |

Nếu công cụ không chấp nhận ô tham chiếu trống, đó là quy tắc công cụ và cần kiểm tra trước. Không giải thích rằng URL API luôn từ chối chuỗi rỗng.

Danh sách lab được cố định để đối chiếu từng ca. Thay nó bằng ô nhập tự do là thay đổi yêu cầu: cần quyết định thêm về chuỗi trống, độ dài và loại URL cần xử lý.

### 3.3. Base cấu hình và base tài liệu

Lab dùng base hằng để mở tệp từ ổ đĩa vẫn cho kết quả giống nhau.

Trong một trang thật, `document.baseURI` có thể phù hợp khi ý định là giải tham chiếu theo tài liệu. Nó không nhất thiết bằng chuỗi trên thanh địa chỉ; phần tử `base` có thể ảnh hưởng. Đừng đổi từ base cấu hình sang `document.baseURI` mà không xem lại hợp đồng. [WHATWG HTML, document base URLs](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#document-base-urls) là nguồn tra cứu cho trường hợp này.

Hàm xử lý dữ liệu nên nhận base qua tham số. Phần giao diện quyết định lấy base ở đâu. Như vậy, kiểm thử không phụ thuộc trang được mở bằng đường dẫn nào.

## 4. Đọc từng thành phần theo câu hỏi

```js
const address = new URL(
  "https://example.invalid:8443/learn/dom?lang=vi&page=2#practice"
);

console.log({
  href: address.href,
  protocol: address.protocol,
  host: address.host,
  hostname: address.hostname,
  port: address.port,
  origin: address.origin,
  pathname: address.pathname,
  search: address.search,
  hash: address.hash
});
```

| Thuộc tính | Giá trị dự kiến với ví dụ | Câu hỏi |
| --- | --- | --- |
| `href` | Toàn bộ địa chỉ đã tuần tự hóa | Biểu diễn đầy đủ là gì? |
| `protocol` | `https:` | Scheme nào? |
| `host` | `example.invalid:8443` | Hostname và cổng nào đang được biểu diễn? |
| `hostname` | `example.invalid` | Riêng tên host là gì? |
| `port` | `8443` | Chuỗi cổng là gì? |
| `origin` | `https://example.invalid:8443` | Origin của URL HTTPS này là gì? |
| `pathname` | `/learn/dom` | Path chưa gồm query và fragment là gì? |
| `search` | `?lang=vi&page=2` | Query là gì? |
| `hash` | `#practice` | Fragment là gì? |

Không lấy `hostname` thay cho `origin` khi quyết định thực sự cần cả scheme và cổng. Ngược lại, nếu chỉ in tên host trong bảng chẩn đoán, `origin` đưa thêm dữ liệu không cần thiết.

Bảng tập trung URL HTTP(S) có đường dẫn phân cấp. Không suy rằng mọi scheme đều có origin dạng `scheme://host`, đều có host hoặc đều giải đường dẫn tương đối như HTTPS.

### 4.1. Đầu vào và đầu ra là hai dữ liệu

Với `https://EXAMPLE.invalid:443/learn/dom`, mô hình trả host chữ thường và không giữ cổng HTTPS mặc định trong `href`. Khi trình bày kết quả, ghi rõ đâu là đầu vào và đâu là bản biểu diễn của API.

Nếu nghiệp vụ cần giữ cách viết ban đầu, lưu chuỗi gốc riêng. Đừng dùng `href` để hứa dựng lại chính xác chữ hoa, cách viết cổng hay phần mã hóa ban đầu. Cũng không ghi nguyên URL cá nhân vào log chỉ vì muốn kiểm tra một thành phần.

Lab không đọc URL hiện tại của người dùng. Điều này giữ phép thử đúng mục đích: so sánh cấu trúc địa chỉ bằng dữ kiện hư cấu, không khảo sát môi trường duyệt web.

### 4.2. Path không phải nhãn đã giải mã

`pathname` có thể chứa phần trăm mã hóa. Một nhãn tiếng Việt khi xuất thành chuỗi URL có thể dài hơn nhãn nhìn thấy; đó không tự động là lỗi nhân đôi dữ liệu.

Nếu cần hiển thị tên bài, giữ tên trong mô hình bài học. Không đoán nhãn bằng cách giải mã và cắt path. Trong lab, bảng URL là bảng kỹ thuật nên giữ nguyên getter; “DOM cơ bản” và mã `dom-basics` là hai trường khác nhau.

### 4.3. Các getter có quan hệ nhưng không thay thế nhau

Một bảng chẩn đoán nên nêu được người đọc đang kiểm tra thành phần nào. Nếu lỗi là query không giữ từ khóa, việc nhìn hostname không giúp xác định nguyên nhân. Nếu lỗi là mất thư mục, cần xem base và pathname trước khi nhìn fragment.

Thói quen này quan trọng khi viết bài kiểm thử: mỗi assertion nên phản ánh một điều kiện của tác vụ, không chỉ so sánh toàn bộ object rồi báo “không giống”.

## 5. Tạo địa chỉ bằng hợp đồng trường dữ liệu

Builder trong bài nhận các trường sau:

| Trường | Hợp đồng minh họa | Lý do |
| --- | --- | --- |
| Chủ đề | `dom` hoặc `events` | Tập đích đã được ứng dụng công bố |
| Mã bài | ASCII thường, số, dấu `-`; bắt đầu bằng chữ; tối đa 40 ký tự | Một mã đơn giản, không phải path tùy ý |
| Từ khóa | Chuỗi, trim hai đầu; tối đa 60 code point | Dữ liệu query có giới hạn rõ |
| Ngôn ngữ | `vi` hoặc `en` | Không suy từ nhãn hiển thị |
| Trang | Chuỗi thập phân `1` tới `20` | Không chấp nhận một phần chuỗi |
| Mục thực hành | Boolean | Chọn fragment cố định |

Đây là quy tắc do công cụ chọn, không phải giới hạn URL Standard. Ứng dụng khác có thể dùng mã Unicode hoặc nhiều ngôn ngữ hơn, nhưng cần thay hợp đồng và kiểm thử có chủ đích.

Luồng tạo gồm: kiểm tra tất cả trường, tạo object mới, gán query, gán fragment, rồi công bố snapshot. Một trường sai không được tạo ra “nửa kết quả”.

### 5.1. Query là dữ liệu tên/giá trị

```js
const preview = new URL("/learn/dom/dom-basics", "https://example.invalid/");
preview.searchParams.set("lang", "vi");
preview.searchParams.set("q", "DOM & sự kiện");
preview.searchParams.set("page", "2");
preview.hash = "practice";

console.log(preview.searchParams.get("q"));
// DOM & sự kiện
```

Truyền dữ liệu chưa mã hóa vào `set`. Query được tuần tự hóa theo hợp đồng `URLSearchParams`; khoảng trắng có thể thành `+`. Đừng mã hóa sẵn giá trị rồi giao API mã hóa thêm. Xem [WHATWG URL, URLSearchParams](https://url.spec.whatwg.org/#urlsearchparams).

Khi kiểm thử dữ liệu từ khóa, đọc lại `get("q")`. Khi kiểm thử định dạng xuất, so sánh `href` với một chuỗi dự kiến rõ ràng. Hai phép so sánh không thay thế nhau.

### 5.2. Path segment khác query value

Builder dùng bảng chữ cái nhỏ cho mã bài nên có thể ghép nó thành một đoạn path theo hợp đồng. Không coi quy tắc đó là đủ cho mọi tên tệp hay khóa nghiệp vụ.

Nếu sản phẩm cho phép một nhãn bất kỳ làm mã bài, cần quyết định nhãn là một segment hay cả path, cách mã hóa từng segment và ánh xạ ngược. Đó là thay đổi thiết kế, không phải chỉ thay dấu cách.

Không dùng `encodeURIComponent` cho toàn bộ URL hoàn chỉnh. Bộ mã hóa thành phần và parser cấu trúc làm hai công việc khác nhau. Bài tránh xây bộ mã hóa path tổng quát bằng cách công bố miền mã bài nhỏ.

### 5.3. Hai đường vào, một nguyên tắc công bố

Sơ đồ mô tả chính sách của lab, không phải thuật toán nội bộ của URL Standard. Mỗi nhánh xóa kết quả cũ của chính nó trước khi nhận kết quả mới; việc sửa dữ liệu không tự chuyển thành điều hướng.

```mermaid
flowchart TD
  A["Người học chọn thao tác"] --> B{"Phân tích hay tạo?"}
  B -->|"Phân tích"| C["Xóa kết quả Phân tích cũ"]
  C --> D{"Khóa base và tham chiếu thuộc bảng?"}
  D -->|"Không"| E["Báo lựa chọn không hợp lệ"]
  D -->|"Có"| F["Gọi parser với base tường minh"]
  F --> G{"Phân tích thành công?"}
  G -->|"Không"| H["Hiển thị lỗi ổn định, không có snapshot"]
  G -->|"Có"| I["Tạo snapshot mới"]
  B -->|"Tạo"| J["Xóa kết quả Tạo cũ và đọc draft"]
  J --> K{"Mọi trường đúng hợp đồng?"}
  K -->|"Không"| L["Báo lỗi trường và giữ đầu ra trống"]
  K -->|"Có"| M["Tạo URL mới, đặt query và fragment"]
  M --> I
  I --> N["Hiển thị bằng textContent, không mở địa chỉ"]
  N --> O{"Dữ liệu liên quan được sửa?"}
  O -->|"Có"| P["Bỏ hiệu lực kết quả của riêng phần đó"]
  O -->|"Chưa"| N
```

Có ba điểm để tự kiểm: lỗi không giữ kết quả cũ dưới nhãn hiện tại, snapshot không còn là object URL sống, và cả hai đường đều kết thúc ở văn bản chứ không ở một lời gọi mở trang.

## 6. Ví dụ hoàn chỉnh: bàn làm việc URL ngoại tuyến

### 6.1. Dữ kiện và kết quả mong đợi

Trang có hai phần độc lập:

- **Phân tích:** chọn một trong hai base và một tham chiếu cố định.
- **Tạo:** nhập dữ liệu theo hợp đồng và xem snapshot URL mới.

Dữ liệu tạo mặc định là `dom`, `dom-basics`, `DOM & sự kiện`, `vi`, `2` và có mục `practice`. Kết quả phải có path `/learn/dom/dom-basics`, đọc lại đủ từ khóa bằng `get("q")` và hash `#practice`.

### Tiêu chí đầu ra của ca hoàn chỉnh

| Đầu vào / hành động | Đầu ra cần nhận | Nhánh cần bảo toàn |
| --- | --- | --- |
| Tạo với dữ liệu mặc định | Path `/learn/dom/dom-basics`, các cặp `lang=vi`, `q=DOM & sự kiện`, `page=2`, hash `#practice` | Chỉ xuất snapshot văn bản |
| Base tệp, tham chiếu chỉ query | Path giữ `index.html`, query là `?page=2`, hash rỗng | Không giữ fragment của base |
| Tạo với trang `0` sau một lần thành công | Lỗi trường Trang; không còn bản xem trước cũ | Không công bố nửa kết quả |
| Sửa từ khóa sau khi tạo | Phần Tạo yêu cầu tạo lại | Phần Phân tích không bị xóa |
| Đặt lại | Hai đầu ra về trạng thái chưa có kết quả, dữ liệu mặc định phục hồi | Không gọi parser để tự mở lại địa chỉ |

Năm phân tích thiết kế ở mục 6.2–6.6 giải thích lựa chọn miền đầu vào, sở hữu snapshot, vô hiệu hóa đầu ra, cách hiển thị và chính sách lỗi. Chúng là quyết định của công cụ minh họa; không phải yêu cầu mọi ứng dụng URL đều phải có cùng giao diện.

Lưu toàn bộ HTML sau thành tệp cục bộ. Các hướng dẫn quan sát sau mã là kế hoạch kiểm thử, không phải tuyên bố đã thử với trình duyệt hoặc công nghệ hỗ trợ của bạn.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn làm việc URL ngoại tuyến</title>
  <style>
    body {
      max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
      color: #172337; background: #fff;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    fieldset { margin: 1rem 0; padding: 1rem; }
    label { display: block; margin-top: .8rem; }
    input:not([type="checkbox"]), select {
      box-sizing: border-box; width: 100%; max-width: 38rem;
      padding: .45rem; font: inherit;
    }
    button { margin: .8rem .4rem 0 0; padding: .45rem .8rem; font: inherit; }
    :focus-visible { outline: 3px solid #1458c0; outline-offset: 3px; }
    pre {
      white-space: pre-wrap; overflow-wrap: anywhere;
      padding: 1rem; border: 1px solid #8590a0; background: #f4f7fb;
    }
    .error { color: #9b1515; }
  </style>
</head>
<body>
  <h1>Bàn làm việc URL ngoại tuyến</h1>
  <p>Chỉ tính toán văn bản địa chỉ. Không mạng, điều hướng hay lưu trữ.</p>

  <fieldset id="inspect-panel" disabled>
    <legend>1. Phân tích tham chiếu</legend>
    <label for="base-choice">Base</label>
    <select id="base-choice">
      <option value="file">Tệp index.html có query và fragment</option>
      <option value="directory">Thư mục javascript/</option>
    </select>
    <label for="reference-choice">Tham chiếu minh họa</label>
    <select id="reference-choice">
      <option value="near">Bài cùng thư mục</option>
      <option value="parent">Thư mục cha</option>
      <option value="root">Danh mục từ gốc</option>
      <option value="query">Chỉ thay query</option>
      <option value="fragment">Chỉ thay fragment</option>
      <option value="empty">Tham chiếu rỗng</option>
      <option value="absolute">Địa chỉ đầy đủ có cổng HTTPS mặc định</option>
      <option value="incomplete">Địa chỉ chưa viết xong</option>
    </select>
    <button id="inspect-button" type="button">Phân tích</button>
    <pre id="inspection">Chưa phân tích.</pre>
  </fieldset>

  <fieldset id="build-panel" disabled>
    <legend>2. Tạo bản xem trước</legend>
    <p id="draft-help">
      Mã bài: ASCII thường, số, dấu gạch nối, bắt đầu bằng chữ;
      tối đa 40 ký tự. Từ khóa tối đa 60 code point. Trang từ 1 tới 20.
    </p>
    <label for="topic">Chủ đề</label>
    <select id="topic" aria-describedby="draft-help">
      <option value="dom">DOM</option>
      <option value="events">Sự kiện</option>
    </select>
    <label for="lesson-code">Mã bài</label>
    <input id="lesson-code" value="dom-basics" maxlength="40"
           aria-describedby="draft-help">
    <label for="keyword">Từ khóa</label>
    <input id="keyword" value="DOM &amp; sự kiện" aria-describedby="draft-help">
    <label for="language">Ngôn ngữ</label>
    <select id="language">
      <option value="vi">Tiếng Việt</option>
      <option value="en">Tiếng Anh</option>
    </select>
    <label for="page-number">Trang</label>
    <input id="page-number" value="2" inputmode="numeric"
           aria-describedby="draft-help">
    <label>
      <input id="with-practice" type="checkbox" checked>
      Thêm mục practice
    </label>
    <button id="build-button" type="button">Tạo bản xem trước</button>
    <p id="build-error" class="error"></p>
    <pre id="built-preview">Chưa tạo.</pre>
  </fieldset>

  <button id="reset-button" type="button" disabled>Đặt lại cả hai phần</button>
  <p id="status" role="status">Đang chuẩn bị công cụ.</p>
  <noscript>Cần JavaScript để chạy lab; điều khiển hiện đang bị khóa.</noscript>

  <script>
  (() => {
    "use strict";

    const BASES = Object.freeze({
      file: "https://example.invalid/course/javascript/index.html?view=compact#top",
      directory: "https://example.invalid/course/javascript/"
    });
    const REFERENCES = Object.freeze({
      near: "./dom.html?lang=vi#intro",
      parent: "../browser/",
      root: "/catalog?tag=dom&tag=events#lessons",
      query: "?page=2",
      fragment: "#practice",
      empty: "",
      absolute: "https://EXAMPLE.invalid:443/learn/dom",
      incomplete: "https://"
    });
    const TOPICS = new Set(["dom", "events"]);
    const LANGUAGES = new Set(["vi", "en"]);
    const PAGES = new Set(Array.from({ length: 20 }, (_, index) => String(index + 1)));

    function snapshotUrl(url) {
      const queryEntries = Array.from(
        url.searchParams,
        ([name, value]) => Object.freeze([name, value])
      );
      return Object.freeze({
        href: url.href,
        protocol: url.protocol,
        origin: url.origin,
        host: url.host,
        hostname: url.hostname,
        port: url.port,
        pathname: url.pathname,
        search: url.search,
        hash: url.hash,
        queryEntries: Object.freeze(queryEntries)
      });
    }

    function parseReference(reference, base) {
      if (typeof reference !== "string" || typeof base !== "string") {
        return { ok: false, code: "INPUT_TYPE" };
      }
      try {
        return { ok: true, snapshot: snapshotUrl(new URL(reference, base)) };
      } catch (error) {
        if (error instanceof TypeError) {
          return { ok: false, code: "URL_PARSE" };
        }
        throw error;
      }
    }

    function buildLessonPreview(draft) {
      if (draft === null || typeof draft !== "object") {
        return { ok: false, code: "DRAFT_TYPE" };
      }
      const { topic, slug, keyword, language, page, withPractice } = draft;
      if (!TOPICS.has(topic)) return { ok: false, code: "TOPIC" };
      if (typeof slug !== "string" || slug.length < 1 || slug.length > 40 ||
          !/^[a-z]/.test(slug) || /[^a-z0-9-]/.test(slug)) {
        return { ok: false, code: "SLUG" };
      }
      if (typeof keyword !== "string") {
        return { ok: false, code: "KEYWORD" };
      }
      const normalizedKeyword = keyword.trim();
      if (Array.from(normalizedKeyword).length > 60) {
        return { ok: false, code: "KEYWORD" };
      }
      if (!LANGUAGES.has(language)) return { ok: false, code: "LANGUAGE" };
      if (typeof page !== "string" || !PAGES.has(page)) {
        return { ok: false, code: "PAGE" };
      }
      if (typeof withPractice !== "boolean") {
        return { ok: false, code: "FRAGMENT_CHOICE" };
      }

      const url = new URL(
        "/learn/" + topic + "/" + slug,
        "https://example.invalid/"
      );
      url.searchParams.set("lang", language);
      if (normalizedKeyword !== "") {
        url.searchParams.set("q", normalizedKeyword);
      }
      url.searchParams.set("page", page);
      url.hash = withPractice ? "practice" : "";

      return { ok: true, snapshot: snapshotUrl(url) };
    }

    const ui = {
      inspectPanel: document.querySelector("#inspect-panel"),
      buildPanel: document.querySelector("#build-panel"),
      base: document.querySelector("#base-choice"),
      reference: document.querySelector("#reference-choice"),
      inspect: document.querySelector("#inspect-button"),
      inspection: document.querySelector("#inspection"),
      topic: document.querySelector("#topic"),
      slug: document.querySelector("#lesson-code"),
      keyword: document.querySelector("#keyword"),
      language: document.querySelector("#language"),
      page: document.querySelector("#page-number"),
      withPractice: document.querySelector("#with-practice"),
      build: document.querySelector("#build-button"),
      buildError: document.querySelector("#build-error"),
      built: document.querySelector("#built-preview"),
      reset: document.querySelector("#reset-button"),
      status: document.querySelector("#status")
    };
    if (Object.values(ui).some(node => node === null)) return;

    if (typeof URL !== "function" || typeof URLSearchParams !== "function") {
      ui.status.textContent = "Môi trường thiếu URL API cần cho lab.";
      return;
    }

    const messages = Object.freeze({
      DRAFT_TYPE: "Dữ liệu tạo URL phải là một object.",
      TOPIC: "Chọn chủ đề DOM hoặc Sự kiện.",
      SLUG: "Kiểm tra mã bài theo quy tắc ở đầu phần Tạo.",
      KEYWORD: "Từ khóa phải là chuỗi có tối đa 60 code point sau khi trim.",
      LANGUAGE: "Chọn ngôn ngữ vi hoặc en.",
      PAGE: "Trang phải được viết bằng chữ số từ 1 tới 20, không thêm ký tự khác.",
      FRAGMENT_CHOICE: "Lựa chọn mục thực hành phải là boolean."
    });
    let lastInspection = null;
    let lastBuilt = null;

    function invalidateInspection() {
      lastInspection = null;
      ui.inspection.textContent = "Lựa chọn đã thay đổi; bấm Phân tích.";
    }
    function invalidateBuild() {
      lastBuilt = null;
      ui.buildError.textContent = "";
      ui.built.textContent = "Dữ liệu đã thay đổi; bấm Tạo bản xem trước.";
    }

    function inspectSelected() {
      lastInspection = null;
      const baseKey = ui.base.value;
      const referenceKey = ui.reference.value;
      if (!Object.hasOwn(BASES, baseKey) ||
          !Object.hasOwn(REFERENCES, referenceKey)) {
        ui.inspection.textContent = "Lựa chọn minh họa không được nhận diện.";
        ui.status.textContent = "Không phân tích được lựa chọn hiện tại.";
        return;
      }
      const base = BASES[baseKey];
      const reference = REFERENCES[referenceKey];
      const result = parseReference(reference, base);
      if (!result.ok) {
        ui.inspection.textContent =
          "Đầu vào chưa tạo được URL. Chọn một tham chiếu khác để thử lại.";
        ui.status.textContent = "Phân tích thất bại; không có kết quả mới.";
        return;
      }
      lastInspection = result.snapshot;
      ui.inspection.textContent = JSON.stringify({
        input: reference, base, parsed: lastInspection
      }, null, 2);
      ui.status.textContent = "Đã phân tích một URL; chưa mở địa chỉ.";
    }

    function buildSelected() {
      lastBuilt = null;
      ui.buildError.textContent = "";
      ui.built.textContent = "Chưa có kết quả mới.";
      const result = buildLessonPreview({
        topic: ui.topic.value,
        slug: ui.slug.value,
        keyword: ui.keyword.value,
        language: ui.language.value,
        page: ui.page.value,
        withPractice: ui.withPractice.checked
      });
      if (!result.ok) {
        ui.buildError.textContent = messages[result.code] ?? "Không tạo được URL.";
        ui.status.textContent = "Dữ liệu chưa hợp lệ; chưa tạo bản xem trước.";
        return;
      }
      lastBuilt = result.snapshot;
      ui.built.textContent = JSON.stringify(lastBuilt, null, 2);
      ui.status.textContent = "Đã tạo bản xem trước; chưa mở hay gửi tới địa chỉ.";
    }

    function resetAll() {
      ui.base.value = "file";
      ui.reference.value = "near";
      ui.topic.value = "dom";
      ui.slug.value = "dom-basics";
      ui.keyword.value = "DOM & sự kiện";
      ui.language.value = "vi";
      ui.page.value = "2";
      ui.withPractice.checked = true;
      lastInspection = null;
      lastBuilt = null;
      ui.inspection.textContent = "Chưa phân tích.";
      ui.buildError.textContent = "";
      ui.built.textContent = "Chưa tạo.";
      ui.status.textContent = "Đã đặt lại dữ liệu minh họa.";
    }

    ui.inspect.addEventListener("click", inspectSelected);
    ui.build.addEventListener("click", buildSelected);
    ui.reset.addEventListener("click", resetAll);
    ui.base.addEventListener("change", invalidateInspection);
    ui.reference.addEventListener("change", invalidateInspection);
    ui.buildPanel.addEventListener("input", invalidateBuild);
    ui.buildPanel.addEventListener("change", invalidateBuild);

    ui.inspectPanel.disabled = false;
    ui.buildPanel.disabled = false;
    ui.reset.disabled = false;
    ui.status.textContent = "Sẵn sàng. Chỉ dùng dữ liệu hư cấu của lab.";
  })();
  </script>
</body>
</html>
```

### 6.2. Vì sao không nhận cả URL tùy ý?

Đề bài là tạo địa chỉ bài học, không làm thanh địa chỉ thứ hai. Origin thuộc cấu hình; người dùng chọn các phần mà tác vụ cho phép. Điều đó giúp thử lỗi trang `0` hoặc mã bài rỗng mà không trộn chính sách cho nhiều loại URL.

Khi mở rộng yêu cầu, thay bảng hợp đồng và kiểm thử trước khi sửa builder. Đừng thay một ô select thành ô nhập tự do rồi cho rằng hệ thống vẫn có cùng miền đầu vào.

### 6.3. Vì sao trả snapshot?

Object URL có thể sửa qua nhiều thuộc tính. Nếu giữ nó trong trạng thái rồi đưa chính object cho nơi khác, trạng thái có thể đổi mà không qua hành động rõ ràng.

Lab chuyển kết quả thành chuỗi và danh sách cặp query. Cả mảng ngoài lẫn từng cặp được đóng băng để không sót một mảng con có thể sửa. Đây là quyết định sở hữu dữ liệu của mã bài, không phải đặc tính bất biến tự nhiên của URL API.

Snapshot không còn liên kết sống với `searchParams`. Nó là ảnh tại thời điểm kết quả được chấp nhận. Một lần tạo mới cho snapshot mới.

### 6.4. Vì sao sửa ô nhập thì xóa bản xem trước?

Đã tạo trang `2` rồi sửa ô thành `3`: nếu vẫn hiển thị địa chỉ trang `2` không nhãn nào, người dùng dễ tưởng đó là kết quả hiện tại.

Lab chuyển phần Tạo về trạng thái cần tính lại. Không chạy builder liên tục, không chuyển focus và không cập nhật live region theo từng ký tự. `input` và `change` có thể cùng dẫn tới vô hiệu hóa, nhưng thao tác được viết sao cho lặp lại vẫn cho cùng trạng thái.

Giới hạn: JavaScript ngoài gán `.value` không tự phát sự kiện người dùng. Lab không công bố API cấu hình từ bên ngoài. Nếu tích hợp thành component, cần phương thức vừa đặt dữ liệu vừa vô hiệu hóa kết quả.

### 6.5. Vì sao không tạo thẻ liên kết?

Mục tiêu là URL như dữ liệu. Thẻ liên kết, ảnh có `src` hoặc gán `location` sẽ thêm hành vi ngoài mục tiêu. Kết quả chỉ được hiển thị bằng `textContent`.

Dấu `&` hay văn bản người dùng nhập được đưa vào một node văn bản, không diễn giải thành markup. Tuy nhiên, lựa chọn render này không thay cho mọi chính sách sử dụng URL khác; nó chỉ giữ đầu ra lab ở dạng văn bản.

### 6.6. Vì sao lỗi phải xóa kết quả cũ?

Trong `buildSelected`, kết quả cũ bị bỏ trước khi kiểm tra lần mới. Nếu lần mới sai, không có địa chỉ nửa hợp lệ để dùng nhầm.

Một sản phẩm khác có thể giữ “bản được chấp nhận gần nhất”, nhưng phải dán nhãn khác với “bản xem trước của dữ liệu hiện tại”. Cả hai thiết kế đều cần mô hình trạng thái nhất quán. Lab chọn cách đơn giản hơn để bài kiểm thử đọc rõ được.

## 7. Đọc mã bằng những bất biến

Bốn bất biến của công cụ:

1. Phân tích không thay kết quả Tạo; Tạo không thay Phân tích.
2. Một trường sai làm cả lần tạo bị từ chối.
3. Không hành động tới địa chỉ; chỉ xuất văn bản.
4. Sửa dữ liệu làm kết quả liên quan hết hiệu lực.

Nếu sửa từ khóa mà kết quả vẫn còn, xem đường vô hiệu hóa, không sửa parser. Nếu query mất dấu `&` của từ khóa, xem cách tạo query. Nếu mất thư mục, xem base trước.

### 7.1. So sánh biểu diễn khác so sánh dữ liệu

- So sánh biểu diễn: hai chuỗi `href` có giống hệt nhau không?
- So sánh dữ liệu ứng dụng: có cùng chủ đề, mã bài, ngôn ngữ và các giá trị query theo quy tắc của ứng dụng không?

Không tự coi hai phép so sánh là một. Query lặp không phải object đơn giá trị. Trong lab, `queryEntries` giữ hai cặp `tag`. Đổi ngay sang `Object.fromEntries` có thể mất các mục lặp.

Thứ tự tham số cũng cần được xử lý theo hợp đồng, không tự tiện sắp xếp chỉ để làm chuỗi “đẹp”. Một hệ thống nhận địa chỉ có thể có yêu cầu riêng về định dạng. Bộ tạo địa chỉ nên công bố rõ đầu ra nó sở hữu.

### 7.2. Sao chép trước khi sửa

```js
function withPage(inputUrl, page) {
  if (typeof page !== "string") {
    throw new TypeError("Trang phải được truyền bằng chuỗi.");
  }
  const numericPage = Number(page);
  if (!Number.isInteger(numericPage) || numericPage < 1 || numericPage > 20 ||
      String(numericPage) !== page) {
    throw new RangeError("Trang nằm ngoài hợp đồng 1..20.");
  }
  const copy = new URL(inputUrl.href);
  copy.searchParams.set("page", page);
  return copy.href;
}

const original = new URL("https://example.invalid/catalog?lang=vi");
const nextHref = withPage(original, "3");

console.log(original.search); // ?lang=vi
console.log(new URL(nextHref).searchParams.get("page")); // 3
```

Tiền điều kiện ở đây là `inputUrl` là object URL do mã ứng dụng quản lý, không phải object tùy ý. Hàm không hứa giữ nguyên cách viết query; thao tác `searchParams` có thể tuần tự hóa query lại.

Nếu đầu ra chuyển qua ranh giới thành phần, chuỗi là lựa chọn sở hữu đơn giản. Nếu trả object URL để sửa tiếp, ghi rõ bên gọi sở hữu object mới.

### 7.3. Giữ dữ liệu nhập và dữ liệu đã chấp nhận riêng

Builder không sửa `draft`. Nó đọc trường, tạo biến từ khóa đã trim, rồi tạo object mới. Nhờ vậy, giao diện có thể vẫn hiển thị đúng chữ người dùng vừa gõ trong khi kết quả theo hợp đồng đã bỏ khoảng trắng hai đầu.

Đừng âm thầm viết lại ô nhập trong quá trình kiểm tra nếu chưa có quyết định sản phẩm. Việc sửa ô có thể ảnh hưởng con trỏ nhập liệu, thao tác hoàn tác và sự hiểu biết của người dùng. Lab chỉ giải thích việc chuẩn hóa bằng quy tắc nhìn thấy.

## 8. Đường lỗi ổn định và khả năng hỗ trợ

Không dùng nguyên `error.message` làm hợp đồng giao diện. Nó phục vụ chẩn đoán và có thể khác giữa môi trường. Lab đổi lỗi phân tích sang mã cố định; lỗi trường có mã riêng như `SLUG`, `PAGE`.

Cũng không bắt mọi lỗi rồi giả vờ đó là nhập liệu sai. `parseReference` chỉ đổi `TypeError` trong khối thao tác URL dự kiến; lỗi khác được ném lại để lỗi lập trình không bị che.

Một ứng dụng lớn có thể thêm báo lỗi chung, nhưng vẫn phải phân biệt lỗi nhập liệu, lỗi cấu hình base và lỗi mã giao diện.

### 8.1. Các phương thức tĩnh là lựa chọn

Nền tảng có `URL.parse` và `URL.canParse` cho đường trả về `null` hoặc boolean theo phép phân tích. Nếu dùng, kiểm tra sự tồn tại theo tập trình duyệt mục tiêu. Lab không cần chúng để hoạt động.

Wrapper dựa trên constructor:

```js
function parseOrNull(reference, base) {
  if (typeof reference !== "string" || typeof base !== "string") return null;
  try {
    return new URL(reference, base);
  } catch (error) {
    if (error instanceof TypeError) return null;
    throw error;
  }
}
```

Đây là wrapper hợp đồng chuỗi, không phải polyfill cho mọi phép chuyển kiểu Web IDL. Nếu cần dùng kết quả, đừng kiểm tra boolean rồi phân tích lại mà không có lý do.

Mã lab còn dùng `Object.hasOwn` và cú pháp JavaScript hiện đại; `Object.fromEntries` chỉ được nhắc trong giải thích. Khi hỗ trợ môi trường cũ hơn, đánh giá cả cú pháp lẫn mọi API thực sự có trong mã. Một phép `typeof URL` không chứng minh toàn bộ trang tương thích. Nếu script không phân tích được, nhánh feature detection trong script đó cũng không chạy.

## 9. Kiểm thử bằng đúng lớp bằng chứng

### 9.1. Kiểm thử hàm dữ liệu

Các hàm xử lý URL không cần điều hướng. Đưa dữ kiện trực tiếp vào để kiểm tra:

- Path theo base, kể cả base tệp và thư mục.
- Query giữ từ khóa sau đọc lại.
- Cổng mặc định và host được biểu diễn đúng.
- Builder từ chối toàn bộ miền dữ liệu ngoài hợp đồng.
- Snapshot độc lập, mảng ngoài và cặp bên trong được đóng băng.
- Dữ liệu đầu vào không đổi khi tạo địa chỉ mới.
- Lần lỗi không vô tình công bố một snapshot từ lần trước.

Nếu chạy ca URL trong runtime ngoài trình duyệt, ghi đúng tên runtime. Điều đó có ích cho logic và API của runtime ấy, nhưng không chứng minh UI, bàn phím hay engine trình duyệt mục tiêu.

### 9.2. Ma trận chạy tay cho lab

| Ca | Dữ liệu/thao tác | Kết quả cần đối chiếu |
| --- | --- | --- |
| P1 | Base tệp, tham chiếu cùng thư mục | Path `/course/javascript/dom.html`, query `lang=vi`, hash `#intro` |
| P2 | Base tệp, chỉ query | Giữ path `index.html`, query `page=2`, hash rỗng |
| P3 | Base tệp, chỉ fragment | Giữ `view=compact`, hash `#practice` |
| P4 | Base tệp, tham chiếu rỗng | Giữ path/query, bỏ fragment |
| P5 | Địa chỉ đầy đủ có cổng HTTPS mặc định | Host chữ thường, port rỗng, href không có `:443` |
| P6 | Địa chỉ chưa viết xong | Báo thất bại; không còn snapshot trước |
| B1 | Tạo dữ liệu mặc định | Có path, ngôn ngữ, trang và fragment theo hợp đồng |
| B2 | Từ khóa `DOM & sự kiện` | `get("q")` giữ đủ dấu `&` và tiếng Việt |
| B3 | Từ khóa chỉ khoảng trắng | Không có tham số `q` |
| B4 | Trang `0` rồi `20` | Từ chối lần đầu, thành công lần sau |
| B5 | Mã bài rỗng | Không tạo URL và không giữ bản xem trước cũ |
| B6 | Thành công rồi sửa từ khóa | Phần Tạo cần tạo lại; Phân tích không đổi |
| R1 | Đặt lại cả hai phần | Phục hồi mặc định, xóa hai kết quả |
| K1 | Tab/Shift+Tab và kích hoạt nút bằng bàn phím | Điều khiển tới được, thứ tự hợp lý, focus nhìn thấy |
| A1 | Dùng tổ hợp browser/AT mục tiêu | Nhãn, lỗi, kết quả và status được hiểu, không lặp không cần thiết |

K1 và A1 cần quan sát thật. Thấy `label`, `role="status"` hoặc quy tắc focus trong mã chưa đủ để đánh dấu đã đạt.

### 9.3. Kiểm tra phạm vi tác dụng phụ

Trong lượt chạy trình duyệt:

1. Mở lab cục bộ; không thêm thao tác kiểm tra kết nối.
2. Ghi URL thanh địa chỉ trước và sau một lượt Phân tích/Tạo.
3. Xác minh kết quả chỉ là văn bản, không thêm link hoặc phần tử tải tài nguyên.
4. Nếu theo dõi Network, phân biệt hoạt động của môi trường với hành động của lab.
5. Chỉ dùng dữ liệu hư cấu; không đưa URL cá nhân vào bảng thử.

Không cần tài nguyên ở `example.invalid` phản hồi. Nó chỉ là ký hiệu trong phép tính. Đưa việc tải tài nguyên vào ca kiểm thử sẽ thay phạm vi bài.

### 9.4. Ghi lỗi đủ để tái hiện

Một báo cáo hữu ích cần base, tham chiếu hoặc draft, thao tác, giá trị getter quan sát và giá trị kỳ vọng. Tránh chỉ viết “URL sai”.

Ví dụ: “Base tệp, chọn tham chiếu chỉ query, bấm Phân tích; hash quan sát vẫn là `#top`, kỳ vọng hash rỗng.” Báo cáo đó chỉ đúng thành phần cần xem. Không cần thêm ảnh lịch sử hay thông tin tài khoản để mô tả lỗi dữ liệu này.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần xem | Hướng sửa |
| --- | --- | --- |
| Mất một đoạn thư mục | Base không có `/` cuối nhưng bị coi là thư mục | Công bố rõ base và thêm ca đối chiếu |
| Constructor từ chối tham chiếu tương đối | Không truyền base | Truyền base đúng ý định |
| Query có thêm tham số ngoài ý định | Nối dữ liệu bằng dấu phân cách | Dùng `searchParams` cho tên/giá trị |
| Giá trị đọc lại có mã hóa dư | Mã hóa trước rồi mã hóa tiếp | Chốt một ranh giới mã hóa |
| Chỉ còn một `tag` | Chuyển query lặp thành object sớm | Giữ danh sách cặp |
| URL gốc tự đổi trang | Sửa object nhận vào | Tạo bản sao làm việc |
| `12abc` bị nhận thành trang 12 | Đọc tiền tố số | Kiểm tra toàn chuỗi theo miền |
| Kết quả cũ vẫn hiện sau sửa | Thiếu vô hiệu hóa | Xóa hoặc gắn nhãn cần tính lại |
| Câu lỗi thay theo browser | Dùng nguyên exception message | Mã lỗi và thông báo do ứng dụng sở hữu |
| Parse được bị hiểu là tài nguyên tồn tại | Gộp parser với mạng | Ghi kết luận hẹp đúng bằng chứng |
| Hostname bị dùng như origin | Trộn thành phần | Chọn getter theo câu hỏi |
| Snapshot còn đổi theo nơi khác | Trả object sống hoặc mảng con chưa sao chép | Quản lý cả lớp dữ liệu lồng |

Đa số lỗi xuất hiện khi một lớp nhận loại dữ liệu khác hợp đồng, hoặc UI trình bày kết quả cũ như kết quả hiện tại. Sửa tận lớp chịu trách nhiệm thường đơn giản hơn thêm nhiều phép thay chuỗi.

## Bài thực hành

Làm từng bài trên một bản sao độc lập với dữ liệu hư cấu. Các hàm trong IIFE của lab không tự có mặt trong Console: khi đề yêu cầu kiểm tra hàm, đặt đoạn kiểm tra trong cùng IIFE sau khai báo hàm, hoặc sao chép đúng các hàm được nêu sang một script cục bộ riêng. Không thêm thao tác mạng hay điều hướng.

### Bài 1. Dự đoán base trước khi chạy

**Đầu vào:** Tham chiếu `lesson.html?lang=vi`; hai base `https://example.invalid/unit/topic` và `https://example.invalid/unit/topic/`.

**Yêu cầu:** Ghi hai href, hai pathname, và cấu hình base nên chọn nếu `topic` phải là thư mục. Giải thích nguyên nhân khác nhau trước khi kiểm tra bằng URL API.

### Bài 2. Kiểm tra round trip query

**Đầu vào:** Ba draft độc lập có `topic="dom"`, `slug="dom-basics"`, `language="vi"`, `page="2"`, `withPractice=true`. Từ khóa lần lượt là `DOM cơ bản`, `DOM & events` và chuỗi rỗng.

**Yêu cầu:** Với từng draft, ghi href, `get("q")`, `has("q")` và số cặp query. Thêm ca từ khóa chỉ có khoảng trắng để đối chiếu chính sách trim. Chỉ kiểm dữ liệu, không mở địa chỉ.

### Bài 3. Thêm ngôn ngữ có chủ đích

**Đầu vào:** Một bản lab nguyên gốc và yêu cầu hỗ trợ thêm `ja`, vẫn chỉ nhận ba ngôn ngữ đã công bố.

**Yêu cầu:** Liệt kê các vị trí phải cập nhật trong hợp đồng, mã và giao diện. Đưa ra thay đổi cụ thể cùng ca nhận `ja`, ca từ chối `fr` và ca ngôn ngữ thiếu. Giữ nguyên quy tắc các trường khác; không xóa kiểm tra ngôn ngữ.

### Bài 4. Chứng minh sở hữu snapshot

**Đầu vào:** URL `https://example.invalid/catalog?lang=vi&tag=dom&tag=events`; dùng `snapshotUrl` của lab và `withPage` ở mục 7.2.

**Yêu cầu:** Chụp snapshot, tạo chuỗi trang `3` qua bản sao, rồi đặt `page=7` và thêm `tag=forms` vào URL gốc. Ghi giá trị trước/sau, chứng minh chuỗi mới và snapshot cũ không đổi; kiểm tra cả mảng cặp lẫn từng cặp đã đóng băng. Không dùng `Object.fromEntries` để thay danh sách cặp lặp.

### Bài 5. Báo lỗi trạng thái UI

**Đầu vào:** Bản sao lab trong đó hai listener `input` và `change` trên `buildPanel` đã bị bỏ tạm. Dữ liệu khởi đầu là mặc định.

**Yêu cầu:** Phân tích một tham chiếu, tạo bản xem trước trang `2`, sửa ô Trang thành `3` rồi chưa bấm Tạo. Viết báo cáo gồm bước tái hiện, quan sát, kỳ vọng, trách nhiệm mã cần sửa và ca hồi quy sau sửa. Nêu riêng bằng chứng cần chạy bằng bàn phím hoặc công nghệ hỗ trợ, không gán PASS từ cấu trúc mã.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Hai href lần lượt là:

1. `https://example.invalid/unit/lesson.html?lang=vi`, pathname `/unit/lesson.html`.
2. `https://example.invalid/unit/topic/lesson.html?lang=vi`, pathname `/unit/topic/lesson.html`.

Nếu cấu hình chỉ một thư mục `topic`, chọn base thứ hai và ghi rõ dấu `/` cuối thuộc hợp đồng. Không cần thay tham chiếu hay tự nối thư mục; khác biệt xuất phát từ cách giải tham chiếu theo base.

### Đáp án bài 2

Kết quả theo đúng thứ tự thêm cặp của builder:

| keyword đầu vào | href dự kiến | get q | has q / số cặp |
| --- | --- | --- | --- |
| `DOM cơ bản` | `https://example.invalid/learn/dom/dom-basics?lang=vi&q=DOM+c%C6%A1+b%E1%BA%A3n&page=2#practice` | `DOM cơ bản` | true / 3 |
| `DOM & events` | `https://example.invalid/learn/dom/dom-basics?lang=vi&q=DOM+%26+events&page=2#practice` | `DOM & events` | true / 3 |
| Chuỗi rỗng | `https://example.invalid/learn/dom/dom-basics?lang=vi&page=2#practice` | null | false / 2 |
| Ba dấu cách | Cùng href với ca rỗng | null | false / 2 |

Giá trị `&` ở ca hai thuộc từ khóa, không thành cặp mới. Builder bỏ `q` khi từ khóa sau trim rỗng; không tự đổi sang `q=`.

Có thể đặt kiểm tra sau khai báo builder trong IIFE; `must` là assertion của bài, không phải API trình duyệt:

```js
function must(condition, label) {
  if (!condition) throw new Error(label);
}
const baseDraft = {
  topic: "dom", slug: "dom-basics", language: "vi",
  page: "2", withPractice: true
};
for (const keyword of ["DOM cơ bản", "DOM & events", "", "   "]) {
  const draft = { ...baseDraft, keyword };
  const before = JSON.stringify(draft);
  const result = buildLessonPreview(draft);
  must(result.ok, "Mỗi draft ở bài 2 phải được nhận");
  const parsed = new URL(result.snapshot.href);
  const empty = keyword.trim() === "";
  must(parsed.searchParams.get("q") === (empty ? null : keyword.trim()), "Giữ giá trị q");
  must(parsed.searchParams.has("q") === !empty, "Phân biệt thiếu q");
  must(Array.from(parsed.searchParams).length === (empty ? 2 : 3), "Đúng số cặp");
  must(JSON.stringify(draft) === before, "Không sửa draft");
}
```

### Đáp án bài 3

Có bốn nơi cần đồng bộ:

1. Đổi dòng tập chấp nhận thành `const LANGUAGES = new Set(["vi", "en", "ja"]);`.
2. Thêm `<option value="ja">Tiếng Nhật</option>` vào đúng select `language`.
3. Sửa thông báo `LANGUAGE` thành “Chọn ngôn ngữ vi, en hoặc ja.”.
4. Sửa hàng Ngôn ngữ trong hợp đồng và kế hoạch thử để cùng công bố ba lựa chọn.

Giữ `LANGUAGES.has(language)` trong builder. Với các trường khác mặc định, `ja` phải thành công và đọc lại `lang` là `ja`; `fr` và `undefined` phải trả `{ ok: false, code: "LANGUAGE" }`. Giới hạn mới thuộc ứng dụng, không phải URL Standard. Ca hồi quy `vi` và `en` vẫn cần thành công, trang `0` vẫn bị từ chối.

Việc thêm option cần quan sát lại nhãn và lựa chọn bàn phím trong trình duyệt mục tiêu. Kiểm thử builder đơn thuần chưa chứng minh thao tác đó.

### Đáp án bài 4

Sao chép đúng `snapshotUrl` và `withPage` sang một script cục bộ, rồi chạy phần kiểm tra sau. Nó chỉ thao tác object và chuỗi:

```js
const source = new URL(
  "https://example.invalid/catalog?lang=vi&tag=dom&tag=events"
);
const beforeHref = source.href;
const saved = snapshotUrl(source);
const page3 = withPage(source, "3");
if (source.href !== beforeHref) throw new Error("withPage đã sửa đầu vào");

source.searchParams.set("page", "7");
source.searchParams.append("tag", "forms");

if (saved.href !== beforeHref) throw new Error("Snapshot đã đổi");
if (new URL(page3).searchParams.get("page") !== "3") {
  throw new Error("Chuỗi trang 3 đã đổi");
}
if (source.searchParams.get("page") !== "7") throw new Error("Nguồn chưa đổi");
if (!Object.isFrozen(saved) || !Object.isFrozen(saved.queryEntries) ||
    !saved.queryEntries.every(pair => Object.isFrozen(pair))) {
  throw new Error("Chưa khóa đủ các lớp snapshot");
}
if (JSON.stringify(saved.queryEntries) !==
    JSON.stringify([["lang", "vi"], ["tag", "dom"], ["tag", "events"]])) {
  throw new Error("Snapshot không giữ đúng các cặp gốc");
}
```

Sau cùng, nguồn có `page=7` và ba cặp tag. Chuỗi `page3` có trang `3`, hai cặp tag; snapshot không có page và vẫn chỉ có hai cặp tag. Không cần thử sửa object đóng băng để chứng minh đã sao chép: so sánh dữ liệu và `Object.isFrozen` cho biết hai phần khác nhau của hợp đồng.

### Đáp án bài 5

Một báo cáo có thể viết:

- **Tái hiện:** Từ trang mới, bấm Phân tích; bấm Tạo với trang `2`; đổi ô Trang thành `3`, chưa bấm Tạo.
- **Quan sát ở bản lỗi:** Ô nhập là `3` nhưng phần Tạo vẫn trình bày snapshot có `page=2` như kết quả hiện hành.
- **Kỳ vọng:** Phần Tạo bỏ hiệu lực snapshot và nhắc tạo lại; phần Phân tích giữ nguyên kết quả của nó.
- **Trách nhiệm:** Đường chuyển trạng thái khi draft đổi, không phải quy tắc phân tích URL hay cách mã hóa query.
- **Sửa:** Khôi phục cả hai listener `input` và `change` trên `buildPanel` gọi `invalidateBuild`; hàm phải lặp lại được mà không phá phần Phân tích.

Hồi quy: tạo trang `2` → sửa thành `3` → thấy cần tính lại → bấm Tạo → đọc được `page=3`; thử thêm thay select/checkbox, lỗi trang `0`, phục hồi về `20` và Đặt lại. Không tự phát thông báo live theo mọi ký tự nếu chưa có yêu cầu. Thử thật Tab/Shift+Tab, kích hoạt nút, focus nhìn thấy và thông báo AT ở một lượt riêng, ghi môi trường cùng kết quả thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ cả chuỗi đầu vào và `href` có thể là hai yêu cầu khác nhau?
2. Parse thành công cho biết gì, và chưa cho biết gì về tài nguyên hay quyền truy cập?
3. Vì sao một snapshot đã `Object.freeze` ở lớp ngoài vẫn có thể chưa đạt hợp đồng bất biến?
4. Nếu một tham chiếu chỉ có fragment, phần nào của base được giữ trong các ca HTTPS của bài? Nó khác tham chiếu chỉ query ở đâu?
5. Vì sao kiểm tra `URL.canParse` tồn tại hoặc `typeof URL` chưa đủ để tuyên bố cả lab tương thích?
6. Khi một lần Tạo thất bại sau lần thành công, nên giữ hay bỏ đầu ra cũ? Điều gì phải được công bố nếu chọn giữ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chuỗi gốc cho biết cách người dùng viết; `href` biểu diễn mô hình đã phân tích và tuần tự hóa. Giữ cả hai khi cần đối chiếu, không dùng getter để hứa khôi phục từng ký tự đầu vào.
2. Nó cho biết parser tạo được một mô hình từ đầu vào/base. Nó không kiểm tra tài nguyên tồn tại, mạng hoạt động, quyền của người dùng hay việc tác vụ có được phép mở địa chỉ hay không.
3. Mảng con vẫn có thể được nơi khác sửa nếu còn chia sẻ. Lab sao chép danh sách và từng cặp query, rồi khóa từng lớp; việc khóa ngoài cùng không thay thế sao chép dữ liệu lồng.
4. Trong bảng của bài, `#practice` giữ path và query, thay fragment; `?page=2` giữ path, thay query và bỏ fragment cũ. Phải ghi đúng base để đối chiếu, không chỉ nhìn chuỗi tham chiếu.
5. Lab còn phụ thuộc cú pháp, DOM, `URLSearchParams`, `Object.hasOwn` và các thao tác UI. Một phép phát hiện không chứng minh mọi API, và script không parse được thì nhánh phát hiện trong script ấy không chạy.
6. Lab bỏ đầu ra cũ trước lần mới nên lỗi không bị nhầm với bản xem trước hiện tại. Giữ “kết quả được chấp nhận gần nhất” cũng là lựa chọn sản phẩm, nhưng cần nhãn riêng, thời điểm hợp lệ và quy tắc dùng lại rõ ràng.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt parser, kiểm tra trường dữ liệu và hành động; không đặt tên rộng hơn việc hàm thực hiện.
- [ ] Base được truyền tường minh; có ca đối chiếu base tệp và thư mục khác dấu `/` cuối.
- [ ] Có ca tham chiếu rỗng, chỉ query, chỉ fragment và lỗi phân tích có thể phục hồi.
- [ ] Mỗi assertion chọn đúng thành phần: pathname, origin, query đọc lại hoặc href đã tuần tự hóa.
- [ ] Miền mã bài, ngôn ngữ, trang, độ dài từ khóa và lựa chọn fragment được ghi cùng mã kiểm tra.
- [ ] Query dùng dữ liệu chưa mã hóa; ca tiếng Việt và ký tự `&` đọc lại đúng giá trị.
- [ ] URL đầu vào không bị sửa khi tạo biến thể; query lặp không bị biến mất do chuyển object sớm.
- [ ] Snapshot sao chép và khóa cả danh sách cặp lẫn từng cặp; ca sửa nguồn không đổi snapshot.
- [ ] Draft đổi làm đầu ra liên quan hết hiệu lực; lỗi và reset không giữ kết quả cũ dưới nhãn hiện tại.
- [ ] Kết quả được xuất bằng textContent; lab không thêm link, tải tài nguyên, điều hướng hay lưu URL riêng tư.
- [ ] Mọi phụ thuộc cú pháp/API đã được kiểm tra theo môi trường mục tiêu; đường thiếu API báo đúng phạm vi.
- [ ] Báo cáo ghi riêng hàm/runtime, trình duyệt, bàn phím và AT; kịch bản chưa chạy không được đánh dấu PASS.

## 10. Điều cần mang theo

Dùng URL API để phân tích cấu trúc, dùng hợp đồng ứng dụng để quyết định dữ liệu được nhận, và chỉ thêm điều hướng ở nơi thực sự sở hữu tác vụ đó.

Ba thói quen có ích: truyền base tường minh, coi object URL là dữ liệu có thể thay đổi, kiểm tra query theo tên/giá trị thay vì đếm dấu phân cách. Khi hiển thị bản xem trước, quản lý cả thời điểm kết quả hết hiệu lực.

Bộ kiểm thử không chỉ có địa chỉ đẹp. Nó cần tham chiếu rỗng, query lặp, base tệp/thư mục, dữ liệu builder sai, phục hồi sau lỗi và ranh giới giữa tính toán URL với mở tài nguyên.

## Tài liệu tham khảo

- [WHATWG URL — URL class](https://url.spec.whatwg.org/#url-class): hợp đồng constructor, getter/setter, phương thức tĩnh và tuần tự hóa.
- [WHATWG URL — URLSearchParams](https://url.spec.whatwg.org/#urlsearchparams): danh sách cặp query và liên hệ với object URL.
- [WHATWG URL — URL parsing](https://url.spec.whatwg.org/#url-parsing): tra sâu quy tắc giải tham chiếu khi cần, thay vì tự viết parser.
- [WHATWG HTML — Document base URLs](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#document-base-urls): base theo tài liệu khác base cấu hình của lab.
- [WHATWG DOM — Node textContent](https://dom.spec.whatwg.org/#dom-node-textcontent): cập nhật kết quả ở dạng văn bản.
- [WAI Forms Tutorial — Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/): liên kết nhãn nhìn thấy với điều khiển thực hành.
