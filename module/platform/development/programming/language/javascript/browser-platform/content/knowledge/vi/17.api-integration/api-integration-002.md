# Chuẩn hóa cấu hình base URL, header và chuyển đổi dữ liệu

> **Trọng tâm bài học:** Chuẩn hóa base URL và header theo một hợp đồng nhỏ, rồi tách dữ liệu trao đổi, dữ liệu miền và nhãn giao diện. **Nguyên tắc cốt lõi:** Mỗi lượt đọc dùng một snapshot cấu hình nhất quán; chỉ ánh xạ dữ liệu đã kiểm tra và không biến nhãn trình bày thành giá trị nghiệp vụ.

## Mục tiêu học tập

- Phân tích được vì sao base có và không có dấu gạch chéo cuối tạo hai pathname khác nhau.
- Thiết kế snapshot cấu hình gồm primitive và các cặp header độc lập, kiểm chứng caller không làm đổi client cũ.
- Dựng Request GET với ba query đúng hợp đồng, header tối thiểu và không có body.
- Phân biệt bước đọc JSON, kiểm tra DTO, ánh xạ miền và tạo nhãn trình bày.
- Giữ nguyên số 0 và boolean false, đồng thời từ chối giá trị sai kiểu trước khi dựng danh mục.
- Khoanh vùng lỗi CONFIG, INPUT, TRANSPORT, HTTP, MEDIA và SCHEMA bằng fixture ngoại tuyến có kết quả đối chiếu.

Một màn hình danh mục có thể chạy đúng với dữ liệu mẫu nhưng trở nên khó sửa khi địa chỉ dịch vụ, header và phép đổi dữ liệu nằm rải rác trong từng handler. Vấn đề không chỉ là lặp vài dòng. Mỗi nơi có thể hiểu khác về đường dẫn gốc, tên trường, đơn vị tiền hoặc ý nghĩa của một giá trị rỗng.

Bài này xây dựng một hợp đồng nhỏ nhưng hoàn chỉnh: đọc danh mục khóa học, chuẩn hóa cấu hình một lần, tạo yêu cầu nhất quán, xác nhận dữ liệu rồi mới đưa sang giao diện. Mọi dữ liệu và phản hồi trong phần thực hành đều được tạo ngoại tuyến. Địa chỉ hư cấu chỉ là dữ kiện cho `URL` và `Request`, không phải nơi để gửi thử.

## 1. Xác định những thứ cần ổn định

Bạn cần biết object, array, hàm, Promise/`async`, `URL`, `Headers` và cách dựng phần tử DOM bằng `textContent`. Không cần thư viện, tài khoản, máy chủ hay khóa truy cập.

Sau bài này, điều quan trọng không phải là nhớ tên một hàm tiện ích. Bạn cần tự trả lời được:

- Cấu hình nào thuộc ứng dụng, lựa chọn nào thuộc một lần đọc?
- Một đường dẫn tương đối sẽ được giải quyết từ thư mục nào?
- Header nào thực sự cần cho thao tác này?
- Dữ liệu đang là JSON đã parse, dữ liệu miền đã kiểm tra hay chuỗi để trình bày?
- Khi sai, cần sửa cấu hình, hợp đồng API, phép ánh xạ hay handler giao diện?

### 1.1. Hợp đồng hư cấu của bài

Ứng dụng học tập giả định có một API chỉ đọc:

| Thành phần | Quyết định của bài |
| --- | --- |
| Base URL | `https://catalog.example.test/learning-api/v1/` |
| Tài nguyên | `courses`, cố định trong mã |
| Phương thức | GET, không body |
| Query | `page`, `limit`, `lang` |
| Ngôn ngữ nhãn | `vi` hoặc `en` |
| Kích thước trang | 1 đến 3; giao diện mẫu dùng 2 |
| Trang | 1 hoặc 2 |
| Header ứng dụng | Chỉ `Accept: application/json` |
| Credentials | `omit` |
| Chính sách redirect | `error` trong mô tả yêu cầu |
| HTTP được hợp đồng này chấp nhận | 200 |
| Dữ liệu danh mục | Không quá 3 khóa học |
| Thay đổi dữ liệu phía ngoài | Không có |

Các giới hạn trên là thiết kế của phòng thực hành, không phải giới hạn chung của Fetch hay API danh mục. Ta cố ý đóng phạm vi để quan sát rõ từng quyết định.

`Request` chỉ mô tả một yêu cầu. Trong bài, adapter gọi một hàm phản hồi giả lập đã truyền vào; không có lời gọi vận chuyển mạng. Việc constructor chạy được không kiểm chứng kết nối, CORS, HTTP cache hoặc cấu hình dịch vụ thật. Ngữ nghĩa constructor và các tùy chọn được định nghĩa trong [WHATWG Fetch: Request](https://fetch.spec.whatwg.org/#request-class).

### 1.2. Ba biểu diễn dữ liệu khác nhau

Một khóa học đi qua ba hình dạng:

| Lớp | Ví dụ trường | Ai sử dụng |
| --- | --- | --- |
| DTO, hình dạng trao đổi | `course_id`, `fee_vnd`, `is_open` | Adapter và bộ kiểm tra hợp đồng |
| Dữ liệu miền | `id`, `feeVnd`, `enrollmentOpen` | Logic ứng dụng |
| Dữ liệu trình bày | `feeLabel`, `stateLabel` | Hàm dựng giao diện |

DTO là object dữ liệu nhận theo hợp đồng trao đổi. Nó chưa tự đáng tin chỉ vì tên trường giống tài liệu. Dữ liệu miền chỉ chứa các giá trị đã được ứng dụng chấp nhận. Dữ liệu trình bày chứa nhãn, không nên được đưa ngược vào tính toán tiền hay lọc theo số.

Ta không tạo ba lớp chỉ để có thêm tên. Sự tách biệt cho phép sửa tên trường của API tại một chỗ mà không sửa mọi handler, hoặc đổi ngôn ngữ hiển thị mà không thay giá trị nghiệp vụ.

## 2. Base URL là một giá trị có nghĩa, không phải tiền tố tùy ý

Đừng coi base URL là chuỗi luôn có thể cộng với một chuỗi đường dẫn. Trước khi dùng, hãy quyết định nó biểu diễn một thư mục API hay một tài nguyên cụ thể.

Trong bài này, base URL là **thư mục API** và bắt buộc kết thúc bằng dấu gạch chéo. Tài nguyên `courses` là tên tương đối trong thư mục đó:

```javascript
const directoryBase = "https://catalog.example.test/learning-api/v1/";
const resourceBase = "https://catalog.example.test/learning-api/v1";

console.log(new URL("courses", directoryBase).pathname);
// /learning-api/v1/courses

console.log(new URL("courses", resourceBase).pathname);
// /learning-api/courses
```

Đây là hai đầu vào minh họa cố định, không phải cách nhận đường dẫn do người dùng nhập. Kết quả thứ hai không phải lỗi ngẫu nhiên. Segment cuối của base không có dấu gạch chéo được xử lý khác một thư mục kết thúc bằng dấu gạch chéo. [MDN: URL constructor](https://developer.mozilla.org/en-US/docs/Web/API/URL/URL) giải thích quy tắc giải quyết đường dẫn tương đối.

### 2.1. Phân tích trước, kiểm tra theo hợp đồng sau

`new URL(...)` trả đối tượng có các thành phần đã phân tích. Nhưng “phân tích được” chưa có nghĩa là “đúng cấu hình ứng dụng này”.

Ta cần hai bước riêng:

1. Đọc cấu hình và chuyển địa chỉ thành `URL`.
2. So sánh với hợp đồng mà ứng dụng chấp nhận.

Ví dụ hoàn chỉnh ở dưới chỉ chấp nhận đúng base hư cấu đã định nghĩa. Không có ô nhập base URL, hàm client không nhận địa chỉ đích cho từng lần gọi, và không có danh sách header tùy ý từ giao diện.

Khi base bị thiếu dấu gạch chéo, bài chọn báo lỗi cấu hình. Ta không tự nối thêm một ký tự vào mọi chuỗi mà chưa biết người viết cấu hình muốn biểu diễn gì. Sự “tiện tay sửa hộ” có thể che lỗi giữa hai môi trường triển khai.

### 2.2. Query là dữ liệu của thao tác

Trong mô hình bài, `page` thay đổi theo lần đọc còn `lang` và kích thước trang thuộc snapshot cấu hình của client.

```javascript
const url = new URL("courses", "https://catalog.example.test/learning-api/v1/");
url.searchParams.set("page", "1");
url.searchParams.set("limit", "2");
url.searchParams.set("lang", "vi");

console.log(url.pathname);                 // /learning-api/v1/courses
console.log(url.searchParams.get("page"));  // "1"
```

Hãy đưa giá trị chưa mã hóa vào `searchParams`. Không cần tự ghép `?`, `&` hay mã hóa trước một lần nữa. Khi đối chiếu hợp đồng, so sánh các trường query đã parse thay vì suy luận chỉ từ cách một khoảng trắng được hiển thị. API và quy tắc tuần tự hóa query nằm trong [WHATWG URL: API](https://url.spec.whatwg.org/#api).

Một client dùng chung cho nhiều màn hình vẫn có thể chỉ công khai các thao tác nghiệp vụ như `listCourses({page})`. “Dùng chung” không bắt buộc phải là `request(url, options)` nhận mọi thứ rồi hy vọng caller dùng đúng.

## 3. Header có chủ sở hữu và thứ tự ưu tiên rõ ràng

Bài chỉ cần `Accept`. Đây là mong muốn về kiểu phản hồi, không phải chứng nhận rằng phản hồi sắp tới chắc chắn là JSON.

GET của bài không có body, nên ta không gắn `Content-Type: application/json` theo thói quen. Khi một thao tác khác thật sự gửi JSON, lựa chọn body và header mô tả body phải được thiết kế cùng nhau. Không nên để header JSON toàn cục rò sang mọi loại thao tác.

### 3.1. Tạo mới Headers cho mỗi yêu cầu

Đừng dùng một object `Headers` có thể sửa làm kho toàn cục rồi thay trực tiếp trong từng handler. Hai caller có thể làm thay đổi kỳ vọng của nhau.

Trong ví dụ, cấu hình giữ danh sách cặp tên–giá trị đơn giản đã đóng băng. Mỗi lần tạo `Request` lại tạo `Headers` mới:

```javascript
const defaults = Object.freeze([
  Object.freeze(["Accept", "application/json"])
]);

function makeReadHeaders() {
  const headers = new Headers(defaults);
  headers.set("Accept", "application/json");
  return headers;
}

const first = makeReadHeaders();
const second = makeReadHeaders();
first.set("Accept", "text/plain");

console.log(second.get("accept")); // application/json
```

Đối với trường đơn trị mà ứng dụng này muốn quyết định, `set` thể hiện ý định thay giá trị. `append` thể hiện thêm một giá trị; không nên dùng nó như cách ghi đè mặc định. Việc tra tên header không phụ thuộc cách viết hoa. Đừng dùng cách viết hoa hay thứ tự header làm hợp đồng nghiệp vụ. [WHATWG Fetch: Headers](https://fetch.spec.whatwg.org/#headers-class)

### 3.2. Tránh một API cấu hình “nhận tất cả”

Một lựa chọn nhỏ tốt hơn một object cấu hình không có ranh giới:

| Tùy chọn | Bài cho phép ở đâu | Lý do |
| --- | --- | --- |
| `baseURL` | Cấu hình khởi tạo, đối chiếu đúng hằng đã biết | Không thay đích theo thao tác giao diện |
| `language` | Một trong hai giá trị cố định | Kiểm tra được và có quy tắc nhãn |
| `pageSize` | Cấu hình khởi tạo, số nguyên 1–3 | Giới hạn dữ liệu của lab |
| `page` | Mỗi lần gọi `list`, số nguyên 1–2 | Là lựa chọn đọc |
| `headers` tùy ý | Không có trong API công khai | Không cần cho ca học |
| `credentials` tùy ý | Không có trong API công khai | Bài dùng danh mục công khai giả, luôn `omit` |

Quy tắc này không thay việc phân quyền ở dịch vụ thật. Nó chỉ làm phạm vi client dễ hiểu và tránh các caller tự ý thay hợp đồng. Cấu hình xuất hiện trong JavaScript phía trình duyệt cũng không phải nơi giữ bí mật. Bài không có khóa, token, cookie hay dữ liệu tài khoản.

### 3.3. Freeze không phải phép biến mọi object thành bất biến

`Object.freeze` tác động lên các property trực tiếp của object. Nó không tự đóng băng sâu mọi giá trị bên trong và không biến API mutable như `Headers` hoặc `URL` thành một giá trị dữ liệu bất biến.

Vì thế, bài dùng chuỗi cho base đã chuẩn hóa, primitive cho language/pageSize, và đóng băng cả mảng cặp header lẫn từng cặp. Sau đó dựng `URL` và `Headers` mới cho từng yêu cầu. [MDN: Object.freeze](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze)

Đây là lựa chọn biểu diễn của bài. Nó giúp giảm chia sẻ trạng thái chứ không thay thế kiểm tra đầu vào.

## 4. Parse JSON, kiểm tra hợp đồng và ánh xạ là ba việc

`response.json()` đọc body và trả Promise cho giá trị JavaScript sau khi phân tích JSON. Nó không xác nhận danh sách khóa học, đơn vị tiền hoặc kiểu boolean mà ứng dụng cần. [MDN: Response.json](https://developer.mozilla.org/en-US/docs/Web/API/Response/json)

Giá trị sau đây là JSON hợp lệ nhưng không đúng hợp đồng bài:

```json
{
  "course_id": "dom-01",
  "course_title": "DOM căn bản",
  "duration_minutes": 90,
  "fee_vnd": "120000",
  "is_open": false
}
```

Hợp đồng yêu cầu `fee_vnd` là số nguyên theo đồng Việt Nam, không phải chuỗi có vẻ giống số. Adapter sẽ từ chối thay vì tự gọi `Number` rồi âm thầm nhận cả những dạng chưa được thống nhất.

### 4.1. Quy tắc DTO trong bài

Mỗi dòng bắt buộc có:

| Trường | Quy tắc | Chuyển sang miền |
| --- | --- | --- |
| `course_id` | Chuỗi mã ngắn, đúng mẫu của lab | `id` |
| `course_title` | Chuỗi sau trim dài 1–80 code unit | `title` đã trim |
| `duration_minutes` | Số nguyên 1–600 | `durationMinutes` |
| `fee_vnd` | Safe integer từ 0 đến 10.000.000 | `feeVnd`, vẫn là số |
| `is_open` | Boolean thật | `enrollmentOpen` |

Giới hạn độ dài dùng độ dài chuỗi JavaScript, không phải số ký tự người đọc nhìn thấy. Điều đó đủ cho dữ liệu mẫu; không nhận nó là một quy tắc biên tập Unicode hoàn chỉnh.

Dòng không hợp lệ làm hỏng cả snapshot trang. Bài không tự bỏ qua một dòng rồi báo thành công với số lượng ít hơn. Nếu sản phẩm muốn cho phép dữ liệu một phần, cần một kiểu kết quả và nhãn giao diện riêng.

Trường DTO ngoài danh sách được bỏ qua khi ánh xạ. Chúng không được sao chép bằng spread sang dữ liệu miền. Điều này cho phép API thêm metadata không cần thiết mà không làm giao diện phụ thuộc ngầm vào metadata ấy.

### 4.2. Những giá trị hợp lệ dễ bị làm sai

`0` và `false` là hai giá trị quan trọng:

- Phí bằng `0` nghĩa là miễn phí, không phải thiếu giá.
- `is_open: false` nghĩa là ngừng nhận đăng ký, không phải thiếu trạng thái.

Đừng dùng `value || defaultValue` nếu giá trị falsy vẫn có nghĩa. Cũng đừng dùng `Boolean("false")` để xác nhận trường boolean: chuỗi không rỗng ấy cho kết quả `true`, trái ý nghĩa người đọc mong đợi.

Tên khóa học có thể được trim theo hợp đồng, nhưng không tự bỏ dấu, đổi chữ hoa/thường hoặc dịch tên. Một phép “chuẩn hóa” không được làm thay đổi ý nghĩa chỉ để dữ liệu có vẻ đồng nhất.

### 4.3. Giữ số cho logic, tạo nhãn ở ranh giới hiển thị

Dữ liệu miền giữ `feeVnd: 120000`. Hàm trình bày tạo nhãn “120000 đồng” hoặc “120000 VND”.

Ví dụ cố ý không dùng định dạng phụ thuộc locale của môi trường để kết quả văn bản dễ đối chiếu. Sản phẩm thật có thể dùng bộ định dạng bản địa hóa, nhưng không nên parse nhãn tiền trở lại thành số để tính tổng.

Một component khác có thể dùng cùng dữ liệu miền để sắp xếp theo phí mà không phải biết nhãn đang là tiếng Việt hay tiếng Anh.

### 4.4. Sơ đồ đường đi và ranh giới dừng

Sơ đồ này mô tả client ngoại tuyến của bài, không phải toàn bộ thuật toán Fetch. Những nhánh thất bại không trả snapshot thành công cho render.

```mermaid
flowchart TD
  A["Cấu hình khởi tạo"] --> B{"Đúng base, language và pageSize?"}
  B -->|Không| X["Dừng: CONFIG, chưa gọi transport"]
  B -->|Có| C["Giữ snapshot primitive và cặp header"]
  C --> D["Nhận page cho một lần đọc"]
  D --> E{"Options đúng hợp đồng?"}
  E -->|Không| Y["Dừng: INPUT, chưa gọi transport"]
  E -->|Có| F["Dựng URL, query và Headers mới"]
  F --> G["Gọi fixture transport được truyền vào"]
  G --> H{"Có Response đúng lớp của lab?"}
  H -->|Từ chối| Z["Dừng: TRANSPORT"]
  H -->|Sai lớp| V["Dừng: ADAPTER"]
  H -->|Có| I{"HTTP 200 và media type được nhận?"}
  I -->|Không| W["Dừng: HTTP hoặc MEDIA"]
  I -->|Có| J["Đọc và parse body một lần"]
  J --> K{"Đọc được JSON?"}
  K -->|Không| U["Dừng: BODY_OR_JSON"]
  K -->|Có| L{"Envelope và từng DTO đúng contract?"}
  L -->|Không| T["Dừng: SCHEMA"]
  L -->|Có| M["Ánh xạ snapshot miền, giữ 0 và false"]
  M --> N["Tạo nhãn theo language rồi dựng DOM"]
```

## 5. Ví dụ hoàn chỉnh: cấu hình một lần, đọc qua adapter ngoại tuyến

**Kịch bản đầu-cuối cần đối chiếu:** chọn Hợp lệ, trang 1, Tiếng Việt rồi Đọc danh mục. Request preview phải có GET, ba query page=1/limit=2/lang=vi, Accept application/json và credentials omit; dữ liệu miền có dom-01 và events-02. Tên đầu là “DOM căn bản”, phí khóa thứ hai vẫn là số 0 và trạng thái nhận đăng ký là false; giao diện tạo nhãn “Miễn phí” và “Tạm đóng đăng ký”.

**Biên và phục hồi:** chuyển sang Giá sai kiểu: mã SCHEMA xuất hiện, danh sách cũ bị xóa, không có snapshot thành công giả. Chuyển về Hợp lệ phải đọc được lại; chọn Danh mục rỗng phải là thành công rỗng chứ không phải lỗi. Năm phân tích thiết kế sau HTML giải thích snapshot, quyền sở hữu dữ liệu, hợp đồng phân trang, thứ tự MEDIA và mã HTTP.

Lưu toàn bộ khối dưới thành một tệp HTML rồi mở trong trình duyệt có `Request`, `Response`, `Headers`. Không đổi địa chỉ hư cấu thành một dịch vụ thật.

Ví dụ có một select ngôn ngữ, một select trang và một select tình huống cố định. Không có ô URL, header hay credential. Đổi ngôn ngữ sẽ tạo một client mới từ cấu hình mới cho lượt đọc đó, không sửa cấu hình client cũ.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'">
<title>Bàn cấu hình và ánh xạ danh mục ngoại tuyến</title>
<style>
  body { font: 16px/1.5 system-ui; max-width: 860px; margin: 2rem auto; padding: 0 1rem; }
  form { display: flex; flex-wrap: wrap; gap: 1rem; align-items: end; }
  label { display: grid; gap: .3rem; }
  button, select { font: inherit; padding: .45rem; }
  :focus-visible { outline: 3px solid #175cd3; outline-offset: 3px; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f3f4f6; padding: 1rem; }
  li { margin-block: .7rem; }
</style>
<h1>Bàn cấu hình và ánh xạ danh mục</h1>
<p>Chỉ tính trên dữ liệu nhúng. Không gửi yêu cầu mạng hoặc lưu dữ liệu.</p>
<form id="controls">
  <label>Ngôn ngữ nhãn
    <select id="language">
      <option value="vi">Tiếng Việt</option>
      <option value="en">English labels</option>
    </select>
  </label>
  <label>Trang
    <select id="page"><option value="1">1</option><option value="2">2</option></select>
  </label>
  <label>Tình huống
    <select id="scenario">
      <option value="ok">Hợp lệ</option>
      <option value="empty">Danh mục rỗng</option>
      <option value="bad-price">Giá sai kiểu</option>
      <option value="bad-boolean">Trạng thái sai kiểu</option>
      <option value="duplicate-id">Mã dòng trùng</option>
      <option value="missing-field">Thiếu tên khóa học</option>
      <option value="wrong-type">Content-Type không đúng</option>
      <option value="bad-json">JSON không hoàn chỉnh</option>
      <option value="http503">HTTP 503</option>
      <option value="transport">Adapter từ chối trước Response</option>
    </select>
  </label>
  <button id="load" type="submit">Đọc danh mục</button>
  <button id="checks" type="button">Chạy tự kiểm hợp đồng</button>
</form>
<p id="status" role="status">Chưa chạy.</p>
<ul id="courses"></ul>
<h2>Quan sát có chọn lọc</h2>
<pre id="report">Chỉ hiển thị metadata đã chọn và dữ liệu mẫu.</pre>
<script>
"use strict";

(() => {
  const BASE_HREF = "https://catalog.example.test/learning-api/v1/";
  const COURSE_HREF = BASE_HREF + "courses";
  const RAW_CONFIG = Object.freeze({
    baseURL: BASE_HREF, language: "vi", pageSize: 2
  });
  const SCENARIOS = Object.freeze([
    "ok", "empty", "bad-price", "bad-boolean", "duplicate-id",
    "missing-field", "wrong-type", "bad-json", "http503", "transport"
  ]);
  const FIELD_NAMES = Object.freeze([
    "course_id", "course_title", "duration_minutes", "fee_vnd", "is_open"
  ]);
  const WIRE_ROWS = Object.freeze([
    Object.freeze({
      course_id: "dom-01", course_title: " DOM căn bản ",
      duration_minutes: 90, fee_vnd: 120000, is_open: true
    }),
    Object.freeze({
      course_id: "events-02", course_title: "Sự kiện",
      duration_minutes: 60, fee_vnd: 0, is_open: false
    }),
    Object.freeze({
      course_id: "forms-03", course_title: "Biểu mẫu",
      duration_minutes: 75, fee_vnd: 80000, is_open: true
    })
  ]);

  class CatalogError extends Error {
    constructor(code, message) {
      super(message);
      this.name = "CatalogError";
      this.code = code;
    }
  }
  function fail(code, message) { throw new CatalogError(code, message); }
  function isRecord(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }
  function own(value, key) {
    return Object.prototype.hasOwnProperty.call(value, key);
  }
  function requireKeysOnly(value, allowed, code) {
    if (!isRecord(value) || Object.keys(value).some(key => !allowed.includes(key))) {
      fail(code, "Có trường cấu hình hoặc lựa chọn ngoài hợp đồng.");
    }
  }

  function normalizeConfig(raw) {
    requireKeysOnly(raw, ["baseURL", "language", "pageSize"], "CONFIG");
    if (typeof raw.baseURL !== "string" || raw.baseURL !== raw.baseURL.trim()) {
      fail("CONFIG", "baseURL phải là chuỗi cấu hình đã bỏ khoảng trắng ngoài.");
    }
    let base;
    try { base = new URL(raw.baseURL); }
    catch { fail("CONFIG", "Không phân tích được baseURL."); }
    if (base.href !== BASE_HREF) {
      fail("CONFIG", "Lab chỉ nhận base thư mục cố định có dấu gạch chéo cuối.");
    }
    if (!["vi", "en"].includes(raw.language)) {
      fail("CONFIG", "language phải là vi hoặc en.");
    }
    if (!Number.isInteger(raw.pageSize) || raw.pageSize < 1 || raw.pageSize > 3) {
      fail("CONFIG", "pageSize phải là số nguyên từ 1 đến 3.");
    }
    const headerPairs = Object.freeze([
      Object.freeze(["Accept", "application/json"])
    ]);
    return Object.freeze({
      baseURL: base.href,
      language: raw.language,
      pageSize: raw.pageSize,
      headerPairs
    });
  }

  function normalizeOptions(raw) {
    requireKeysOnly(raw, ["page"], "INPUT");
    const page = own(raw, "page") ? raw.page : 1;
    if (!Number.isInteger(page) || page < 1 || page > 2) {
      fail("INPUT", "page phải là số nguyên 1 hoặc 2.");
    }
    return Object.freeze({ page });
  }

  function buildCatalogRequest(config, options) {
    const url = new URL("courses", config.baseURL);
    url.searchParams.set("page", String(options.page));
    url.searchParams.set("limit", String(config.pageSize));
    url.searchParams.set("lang", config.language);
    const headers = new Headers(config.headerPairs);
    headers.set("Accept", "application/json");
    return new Request(url, {
      method: "GET", headers, credentials: "omit", redirect: "error"
    });
  }

  function validateCourseDTO(row) {
    if (!isRecord(row) || FIELD_NAMES.some(key => !own(row, key))) {
      fail("SCHEMA", "Dòng danh mục thiếu trường bắt buộc.");
    }
    if (typeof row.course_id !== "string" ||
        !/^[a-z][a-z0-9-]{1,19}$/.test(row.course_id)) {
      fail("SCHEMA", "Mã khóa học không đúng hợp đồng.");
    }
    if (typeof row.course_title !== "string" ||
        row.course_title.trim().length < 1 ||
        row.course_title.trim().length > 80) {
      fail("SCHEMA", "Tên khóa học không hợp lệ.");
    }
    if (!Number.isInteger(row.duration_minutes) ||
        row.duration_minutes < 1 || row.duration_minutes > 600) {
      fail("SCHEMA", "Thời lượng phải là số phút nguyên hợp lệ.");
    }
    if (!Number.isSafeInteger(row.fee_vnd) ||
        row.fee_vnd < 0 || row.fee_vnd > 10000000) {
      fail("SCHEMA", "Phí phải là số nguyên đồng Việt Nam trong giới hạn.");
    }
    if (typeof row.is_open !== "boolean") {
      fail("SCHEMA", "Trạng thái nhận đăng ký phải là boolean.");
    }
  }

  function mapCourseDTO(row) {
    validateCourseDTO(row);
    return Object.freeze({
      id: row.course_id,
      title: row.course_title.trim(),
      durationMinutes: row.duration_minutes,
      feeVnd: row.fee_vnd,
      enrollmentOpen: row.is_open
    });
  }

  function parseCatalogDTO(raw, context) {
    if (!isRecord(raw) || !Array.isArray(raw.items)) {
      fail("SCHEMA", "Phản hồi phải có mảng items.");
    }
    if (!Number.isInteger(raw.total) || raw.total < 0 || raw.total > 3) {
      fail("SCHEMA", "total ngoài hợp đồng danh mục nhỏ.");
    }
    if (raw.page !== context.page || raw.page_size !== context.pageSize ||
        raw.language !== context.language) {
      fail("SCHEMA", "Metadata trang không khớp yêu cầu.");
    }
    const expectedLength = Math.min(
      context.pageSize, Math.max(0, raw.total - (context.page - 1) * context.pageSize)
    );
    if (raw.items.length !== expectedLength) {
      fail("SCHEMA", "Số dòng không khớp hợp đồng trang cố định.");
    }
    const seen = new Set();
    const items = raw.items.map(row => {
      const item = mapCourseDTO(row);
      if (seen.has(item.id)) fail("SCHEMA", "Mã khóa học bị trùng trong trang.");
      seen.add(item.id);
      return item;
    });
    return Object.freeze({
      items: Object.freeze(items),
      total: raw.total,
      page: context.page,
      pageSize: context.pageSize,
      language: context.language
    });
  }

  function toCourseCard(course, language) {
    if (!["vi", "en"].includes(language)) fail("VIEW", "Ngôn ngữ nhãn không hợp lệ.");
    const vi = language === "vi";
    return Object.freeze({
      id: course.id,
      title: course.title,
      durationLabel: String(course.durationMinutes) + (vi ? " phút" : " minutes"),
      feeLabel: course.feeVnd === 0
        ? (vi ? "Miễn phí" : "Free")
        : String(course.feeVnd) + (vi ? " đồng" : " VND"),
      stateLabel: course.enrollmentOpen
        ? (vi ? "Đang nhận đăng ký" : "Enrollment open")
        : (vi ? "Tạm đóng đăng ký" : "Enrollment closed")
    });
  }

  function previewRequest(request) {
    return Object.freeze({
      method: request.method,
      url: request.url,
      headers: Object.freeze(Array.from(request.headers.entries(),
        pair => Object.freeze(pair.slice()))),
      credentials: request.credentials
    });
  }

  function createCatalogClient(rawConfig, transport) {
    const config = normalizeConfig(rawConfig);
    if (typeof transport !== "function") fail("CONFIG", "Thiếu transport của lab.");
    return Object.freeze({
      async list(rawOptions = {}) {
        const options = normalizeOptions(rawOptions);
        const request = buildCatalogRequest(config, options);
        const requestPreview = previewRequest(request);
        let response;
        try { response = await transport(request); }
        catch { fail("TRANSPORT", "Adapter từ chối trước khi có Response."); }
        if (!(response instanceof Response)) {
          fail("ADAPTER", "Transport phải trả Response cùng môi trường của lab.");
        }
        if (response.status !== 200) {
          fail("HTTP", "HTTP " + response.status + " không thuộc kết quả thành công của bài.");
        }
        const mediaType = (response.headers.get("content-type") || "")
          .split(";", 1)[0].trim().toLowerCase();
        if (mediaType !== "application/json") {
          fail("MEDIA", "Phản hồi không khai báo kiểu JSON mà bài nhận.");
        }
        let dto;
        try { dto = await response.json(); }
        catch { fail("BODY_OR_JSON", "Không đọc được JSON theo hợp đồng."); }
        const data = parseCatalogDTO(dto, {
          page: options.page, pageSize: config.pageSize, language: config.language
        });
        return Object.freeze({ data, requestPreview });
      }
    });
  }

  function createFixtureTransport(scenario) {
    if (!SCENARIOS.includes(scenario)) fail("FIXTURE", "Mã tình huống không có trong lab.");
    return async function fixtureTransport(request) {
      const url = new URL(request.url);
      if (url.origin + url.pathname !== COURSE_HREF || url.hash ||
          request.method !== "GET" || request.body !== null ||
          request.credentials !== "omit" || request.redirect !== "error" ||
          request.headers.get("accept") !== "application/json" ||
          request.headers.has("content-type") ||
          Array.from(request.headers.keys()).some(name => name !== "accept")) {
        fail("FIXTURE", "Mô tả yêu cầu khác hợp đồng fixture.");
      }
      const names = Array.from(url.searchParams.keys());
      if (names.length !== 3 || new Set(names).size !== 3 ||
          names.some(name => !["page", "limit", "lang"].includes(name))) {
        fail("FIXTURE", "Query không đúng ba trường đã định nghĩa.");
      }
      const pageText = url.searchParams.get("page");
      const sizeText = url.searchParams.get("limit");
      const language = url.searchParams.get("lang");
      if (!["1", "2"].includes(pageText) || !["1", "2", "3"].includes(sizeText) ||
          !["vi", "en"].includes(language)) {
        fail("FIXTURE", "Query ngoài giá trị cố định của lab.");
      }
      if (scenario === "transport") throw new TypeError("Từ chối mô phỏng.");
      if (scenario === "http503") {
        return new Response('{"message":"catalog unavailable"}', {
          status: 503, headers: { "Content-Type": "application/json" }
        });
      }
      const page = Number(pageText);
      const pageSize = Number(sizeText);
      const source = scenario === "empty" ? [] : WIRE_ROWS;
      const items = source.slice((page - 1) * pageSize, page * pageSize)
        .map(row => ({ ...row }));
      if (items.length > 0) {
        if (scenario === "bad-price") items[0].fee_vnd = "120000";
        if (scenario === "bad-boolean") items[0].is_open = "false";
        if (scenario === "missing-field") delete items[0].course_title;
        if (scenario === "duplicate-id") {
          if (items.length > 1) items[1].course_id = items[0].course_id;
          else items.push({ ...items[0] });
        }
      }
      const payload = {
        items, total: source.length, page, page_size: pageSize, language
      };
      return new Response(
        scenario === "bad-json" ? "{" : JSON.stringify(payload),
        { status: 200, headers: {
          "Content-Type": scenario === "wrong-type"
            ? "text/plain" : "application/json; charset=utf-8"
        }}
      );
    };
  }

  async function runContractChecks() {
    let passed = 0;
    const check = (condition, label) => {
      if (!condition) throw new Error("Tự kiểm thất bại: " + label);
      passed++;
    };
    const rejects = async (operation, code) => {
      let caught;
      try { await operation(); } catch (error) { caught = error; }
      check(caught instanceof CatalogError && caught.code === code, "nhánh " + code);
    };
    const config = normalizeConfig(RAW_CONFIG);
    check(config.baseURL === BASE_HREF, "base chuẩn");
    check(Object.isFrozen(config) && Object.isFrozen(config.headerPairs[0]), "snapshot");
    check(new URL("courses", BASE_HREF).pathname === "/learning-api/v1/courses", "base thư mục");
    check(new URL("courses", BASE_HREF.slice(0, -1)).pathname === "/learning-api/courses", "base tài nguyên");
    const request1 = buildCatalogRequest(config, normalizeOptions({}));
    const request2 = buildCatalogRequest(config, normalizeOptions({ page: 2 }));
    check(request1.method === "GET" && request1.body === null, "GET không body");
    check(request1.credentials === "omit", "không credential");
    check(request1.headers.get("accept") === "application/json", "Accept");
    check(!request1.headers.has("content-type"), "không Content-Type mặc định");
    check(new URL(request2.url).searchParams.get("page") === "2", "trang độc lập");
    request1.headers.set("Accept", "text/plain");
    check(request2.headers.get("accept") === "application/json", "header không chia sẻ");
    const configInput = { ...RAW_CONFIG };
    const stableClient = createCatalogClient(configInput, createFixtureTransport("ok"));
    configInput.language = "en";
    const result = await stableClient.list();
    check(result.data.language === "vi", "không giữ object cấu hình mutable");
    check(result.data.items.length === 2 && result.data.total === 3, "trang đầu");
    check(result.data.items[0].title === "DOM căn bản", "trim có chủ đích");
    check(result.data.items[1].feeVnd === 0, "không mất số 0");
    check(result.data.items[1].enrollmentOpen === false, "không mất false");
    check(!own(result.data.items[0], "course_id"), "không rò DTO");
    check(Object.isFrozen(result.data.items) && Object.isFrozen(result.data.items[0]), "miền đóng băng");
    const cardVi = toCourseCard(result.data.items[1], "vi");
    const cardEn = toCourseCard(result.data.items[1], "en");
    check(cardVi.feeLabel === "Miễn phí", "nhãn phí vi");
    check(cardEn.stateLabel === "Enrollment closed", "nhãn trạng thái en");
    check(result.data.items[1].feeVnd === 0, "trình bày không đổi miền");
    const page2 = await stableClient.list({ page: 2 });
    check(page2.data.items.length === 1 && page2.data.items[0].id === "forms-03", "trang hai");
    const emptyClient = createCatalogClient(RAW_CONFIG, createFixtureTransport("empty"));
    const empty = await emptyClient.list();
    check(empty.data.total === 0 && empty.data.items.length === 0, "rỗng hợp lệ");
    await rejects(() => normalizeConfig({ ...RAW_CONFIG, baseURL: BASE_HREF.slice(0, -1) }), "CONFIG");
    await rejects(() => normalizeConfig({ ...RAW_CONFIG, pageSize: 0 }), "CONFIG");
    await rejects(() => normalizeConfig({ ...RAW_CONFIG, pageSzie: 2 }), "CONFIG");
    await rejects(() => stableClient.list({ page: "1" }), "INPUT");
    await rejects(() => stableClient.list({ page: null }), "INPUT");
    await rejects(() => stableClient.list({ other: 1 }), "INPUT");
    for (const [scenario, code] of [
      ["bad-price", "SCHEMA"], ["bad-boolean", "SCHEMA"],
      ["duplicate-id", "SCHEMA"], ["missing-field", "SCHEMA"],
      ["wrong-type", "MEDIA"], ["bad-json", "BODY_OR_JSON"],
      ["http503", "HTTP"], ["transport", "TRANSPORT"]
    ]) {
      const client = createCatalogClient(RAW_CONFIG, createFixtureTransport(scenario));
      await rejects(() => client.list(), code);
    }
    return Object.freeze({ passed, fixtureOnly: true });
  }

  const controls = document.querySelector("#controls");
  const language = document.querySelector("#language");
  const page = document.querySelector("#page");
  const scenario = document.querySelector("#scenario");
  const status = document.querySelector("#status");
  const courses = document.querySelector("#courses");
  const report = document.querySelector("#report");
  const loadButton = document.querySelector("#load");
  const checksButton = document.querySelector("#checks");
  let busy = false;

  function setBusy(value) {
    busy = value;
    for (const element of [language, page, scenario, loadButton, checksButton]) {
      element.disabled = value;
    }
  }
  function render(data) {
    for (const course of data.items) {
      const card = toCourseCard(course, data.language);
      const li = document.createElement("li");
      li.textContent = card.title + " — " + card.durationLabel + " — " +
        card.feeLabel + " — " + card.stateLabel;
      courses.append(li);
    }
  }
  controls.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    courses.replaceChildren();
    report.textContent = "";
    status.textContent = "Đang xử lý fixture ngoại tuyến...";
    try {
      const rawConfig = { ...RAW_CONFIG, language: language.value };
      const client = createCatalogClient(rawConfig, createFixtureTransport(scenario.value));
      const result = await client.list({ page: Number(page.value) });
      render(result.data);
      status.textContent = result.data.items.length === 0
        ? "Thành công: trang không có khóa học."
        : "Thành công: " + result.data.items.length + " khóa học trong trang.";
      report.textContent = JSON.stringify({
        request: result.requestPreview, domain: result.data
      }, null, 2);
    } catch (error) {
      const known = error instanceof CatalogError;
      status.textContent = known
        ? error.code + ": " + error.message
        : "Lỗi nội bộ của trang; cần kiểm tra riêng.";
      report.textContent = known ? "Giai đoạn được nhận diện: " + error.code : "Không phân loại.";
    } finally {
      setBusy(false);
    }
  });
  checksButton.addEventListener("click", async () => {
    if (busy) return;
    setBusy(true);
    courses.replaceChildren();
    status.textContent = "Đang chạy tự kiểm hợp đồng...";
    report.textContent = "";
    try {
      const result = await runContractChecks();
      status.textContent = "Tự kiểm mô hình: " + result.passed + " điều kiện đạt.";
      report.textContent = "Chỉ kiểm tra hàm, constructor và fixture; không kiểm tra mạng hoặc CORS.";
    } catch (error) {
      status.textContent = "Tự kiểm thất bại: " + error.message;
    } finally {
      setBusy(false);
    }
  });

  globalThis.catalogConfigLab = Object.freeze({
    normalizeConfig, normalizeOptions, buildCatalogRequest, mapCourseDTO,
    parseCatalogDTO, toCourseCard, createCatalogClient, createFixtureTransport,
    runContractChecks
  });
})();
</script>
</html>
```

### 5.1. Vì sao snapshot cấu hình giữ chuỗi, không giữ URL mutable?

`normalizeConfig` lấy giá trị primitive từ object đầu vào. Client không giữ lại object cấu hình của caller. Thay `rawConfig.language` sau khi tạo client không đổi client cũ.

Mặt khác, `new URL(...)` được gọi lại trong từng `buildCatalogRequest`. Query của trang 2 không bám vào URL của trang 1. Tương tự, sửa header của một `Request` không sửa header của yêu cầu tiếp theo.

Trong bài này, chức năng `buildCatalogRequest` nhận cấu hình đã được chuẩn hóa và options đã được kiểm tra. API công khai cho giao diện là `createCatalogClient(...).list(...)`, không phải việc caller tự tạo một object có vẻ giống cấu hình rồi bỏ qua factory.

### 5.2. Vì sao adapter không trả Response cho giao diện?

Nếu trả `Response` thẳng ra, mỗi màn hình lại phải quyết định đọc JSON, đổi tên trường và kiểm tra đơn vị. Tính nhất quán lại phụ thuộc trí nhớ của từng caller.

Client trả:

- `data`: snapshot miền có kiểu dữ liệu được hợp đồng chấp nhận.
- `requestPreview`: bản quan sát thu gọn dành riêng cho lab.

Không có raw body, stack trace, cookie hoặc header tùy ý được đưa vào phần báo cáo. URL trong preview chỉ chứa ba trường giả định ít nhạy cảm. Trong sản phẩm thật, cách quan sát này cần một danh sách dữ kiện được phép ghi riêng; không suy từ lab rằng mọi query đều an toàn để log.

### 5.3. Vì sao kiểm tra số dòng cùng metadata trang?

Hợp đồng ngoại tuyến có ba dòng cố định, không có dữ liệu thay đổi đồng thời. Do đó, `total`, `page`, `page_size` và số dòng có thể đối chiếu chính xác.

Đây không phải quy tắc áp dụng máy móc cho mọi API phân trang. Một API thật có cursor, dữ liệu thay đổi hoặc tổng ước lượng sẽ cần hợp đồng khác. Điều phải giữ là **kiểm tra theo hợp đồng đã nêu**, không phải giữ nguyên công thức của bài.

Bài kiểm tra mã dòng trùng trong trang đang đọc. Nó không chứng minh tính duy nhất trên các trang chưa tải.

### 5.4. Vì sao MEDIA đứng trước BODY_OR_JSON?

Ta cần biết phản hồi có được bài nhận là JSON hay không rồi mới đọc theo đường đó. `Content-Type` có phần tham số được tách đơn giản để lấy loại chính cho fixture cố định.

Đoạn `split(";")` không phải bộ phân tích MIME tổng quát và không xác thực mọi tham số. Lab chỉ sinh `text/plain` hoặc `application/json; charset=utf-8`. Nếu hợp đồng thật mở rộng loại nội dung, hãy định nghĩa rõ parser và các loại được nhận thay vì thay điều kiện bằng “chuỗi có chứa json”.

`BODY_OR_JSON` cố ý không khẳng định mọi rejection từ `json()` đều là lỗi cú pháp. Trong fixture này, ca đã biết là JSON không hoàn chỉnh; một môi trường khác còn có thể gặp lỗi đọc body. Bài không đoán nguyên nhân hạ tầng từ một tên ngoại lệ.

### 5.5. Vì sao giữ HTTP 200 thay vì chỉ dùng ok?

Hợp đồng thành công của danh mục mẫu là HTTP 200 với một envelope JSON. Một 204 không có body hoặc 201 thuộc nghiệp vụ khác không được âm thầm coi là cùng kiểu kết quả.

Với API khác, `response.ok` có thể là phép phân loại ban đầu hữu ích. Sau đó vẫn cần kiểm tra mã và body theo hợp đồng thao tác. Ở đây, phép kiểm tra chính xác 200 làm quyết định rõ ràng hơn cho ca học.

## 6. Chạy theo hành trình có đầu vào và đầu ra cụ thể

Dùng trang 1 và tiếng Việt trước khi thử các biến thể:

| Tình huống | Dữ kiện nổi bật | Kết quả đối chiếu |
| --- | --- | --- |
| Hợp lệ | Hai dòng đầu, total 3 | Hai khóa học; tên đầu bỏ khoảng trắng ngoài |
| Hợp lệ, trang 2 | Dòng `forms-03` | Một khóa học “Biểu mẫu” |
| Danh mục rỗng | total 0, items rỗng | Thành công rỗng, không phải lỗi |
| Giá sai kiểu | `fee_vnd` là chuỗi | SCHEMA, không có danh mục thành công |
| Trạng thái sai kiểu | `is_open` là chuỗi | SCHEMA, không tự đổi thành boolean |
| Mã dòng trùng, trang 1 | Hai dòng cùng id | SCHEMA |
| Thiếu tên | Không có `course_title` | SCHEMA |
| Content-Type không đúng | HTTP 200, body JSON nhưng khai báo text | MEDIA |
| JSON không hoàn chỉnh | HTTP 200, khai báo JSON | BODY_OR_JSON |
| HTTP 503 | Có Response, mã ngoài hợp đồng | HTTP |
| Adapter từ chối | Chưa có Response | TRANSPORT, không khẳng định mất Internet |

Tình huống trùng mã ở trang 2 cố tình tạo thêm dòng, nên bị từ chối ở phép kiểm tra số dòng trước khi đến kiểm tra trùng mã. Hai cách phát hiện đều cho SCHEMA; để quan sát riêng quy tắc trùng mã, dùng trang 1.

### 6.1. Kiểm tra việc đổi ngôn ngữ không làm đổi dữ liệu miền

1. Chạy Hợp lệ, trang 1, tiếng Việt.
2. Ghi `feeVnd` và `enrollmentOpen` của khóa “Sự kiện” trong phần báo cáo.
3. Chọn English labels, chạy lại.
4. Đối chiếu: phí vẫn là số `0`, trạng thái miền vẫn là `false`; nhãn đổi thành “Free” và “Enrollment closed”.
5. Tên khóa học không tự dịch vì bài chỉ đổi nhãn trình bày.

Nếu giá trị miền biến thành “Free”, lỗi nằm ở phép ánh xạ hoặc nơi xây snapshot. Nếu giá trị miền đúng nhưng nhãn sai, bắt đầu kiểm tra `toCourseCard` thay vì sửa bộ đọc HTTP.

### 6.2. Kiểm tra phục hồi sau một lần sai dữ liệu

Chạy Hợp lệ → Giá sai kiểu → Hợp lệ. Sau ca lỗi, danh sách phải rỗng và điều khiển phải dùng lại được. Lượt thành công sau đó phải dựng lại danh mục.

Bài chọn xóa dữ liệu cũ khi bắt đầu mỗi lượt. Sản phẩm khác có thể giữ snapshot trước nhưng phải ghi rõ đó là dữ liệu cũ. Đừng để thông báo lỗi mới đứng cạnh danh mục cũ mà không giải thích.

Cờ `busy` tuần tự hóa thao tác giao diện. Nó không phải cơ chế hủy, không làm “kết quả mới nhất thắng”, cũng không phối hợp nhiều tab. Fixture hữu hạn, không dùng timer hay mạng; không cần tự mở rộng ca học thành bộ quản lý đồng thời.

## 7. Tổ chức mã khi đưa tư duy này vào dự án

Ví dụ một tệp giúp sao chép và quan sát toàn bộ. Khi chia thành module, chia theo trách nhiệm thay vì chia mỗi hàm ra một tệp một cách máy móc:

| Nhóm | Sở hữu | Không nên sở hữu |
| --- | --- | --- |
| Cấu hình | Đọc và kiểm tra snapshot cấu hình | DOM, dữ liệu người dùng của mỗi lần đọc |
| Dựng yêu cầu | URL, query, header theo thao tác | Nhãn tiền và nội dung thông báo giao diện |
| Adapter | Kiểm tra HTTP/body/envelope, ánh xạ miền | Chọn phần tử đang focus |
| Trình bày | Tạo nhãn từ dữ liệu miền | Parse nhãn trở lại thành giá trị nghiệp vụ |
| Controller | Chọn trạng thái loading/success/error | Biết tên trường DTO ở mọi handler |
| Fixture kiểm thử | Dữ kiện và kết quả được kiểm soát | Tự nhận là mạng/trình duyệt thật |

Tùy cấu trúc dự án, có thể gộp hai nhóm gần nhau. Điều cần tránh là một handler vừa sửa header chung vừa đọc DTO rồi định dạng tiền và ghi DOM.

### 7.1. Một lần đổi hợp đồng nên có một nơi sửa chính

Giả sử tài liệu API đổi `course_title` thành `title_text`. Nếu giao diện chỉ nhận `title`, phần lớn thay đổi nằm ở bộ kiểm tra DTO và hàm ánh xạ. Hàm render không cần biết tên trường cũ.

Không đổi bằng cách cho mọi caller đọc `row.course_title || row.title_text`. Cách ấy làm thời gian chuyển tiếp mơ hồ và khiến các màn hình nhận dữ liệu không giống nhau. Nếu phải hỗ trợ hai phiên bản, đặt một quy tắc chuyển tiếp có kiểm thử, điều kiện loại bỏ và phạm vi rõ tại adapter.

Cũng không tự thêm một hằng `API_VERSION` rồi tin rằng mọi cấu trúc payload tự tương thích. URL có version và schema của dữ liệu là hai bằng chứng cần đối chiếu riêng.

### 7.2. Một thay đổi cấu hình không nên biến thành đột biến toàn cục

Khi người dùng đổi ngôn ngữ, trang mẫu tạo client mới bằng giá trị mới. Client cũ vẫn giữ ngôn ngữ của nó. Điều này làm các lần kiểm thử dễ dự đoán.

Trong dự án có cơ chế thay cấu hình khi đang chạy, hãy định nghĩa snapshot nào gắn với tác vụ nào. Việc đưa một object mutable vào một singleton rồi đổi bất kỳ lúc nào có thể khiến metadata của yêu cầu và nhãn kết quả không cùng phiên bản.

## Lỗi thường gặp và cách sửa

### 1. Nối base và path mà không có hợp đồng dấu gạch chéo

**Biểu hiện:** một môi trường có `/v1/courses`, môi trường khác ra `/courses` hoặc thiếu segment.

**Nguyên nhân / hệ quả:** base bị coi là tiền tố chuỗi hoặc bị bỏ dấu gạch chéo cuối, nên tài nguyên được giải quyết từ thư mục khác. Kiểm tra base có biểu diễn thư mục không, hằng tài nguyên và `pathname` thực tế.

**Hướng sửa:** định nghĩa base thư mục và kiểm tra tại khởi tạo. Dùng `URL` theo hợp đồng, không sửa ngẫu nhiên tại từng caller.

### 2. Dùng một Headers chung rồi sửa giữa các lần đọc

**Biểu hiện:** đổi một thao tác làm header của thao tác kế tiếp khác đi.

**Nguyên nhân / hệ quả:** nhiều caller cùng giữ một instance mutable; thao tác sau nhận trạng thái do thao tác trước để lại. Kiểm tra instance `Headers` nào bị dùng chung và điểm ghi vào mặc định.

**Hướng sửa:** lưu mặc định như dữ liệu đơn giản và tạo `Headers` mới cho mỗi yêu cầu. Chỉ công khai những thay đổi mà thao tác thật sự cần.

### 3. Spread một instance Headers như plain object

**Biểu hiện:** tưởng đã hợp nhất header nhưng danh sách gửi mô tả không chứa trường cần có.

**Nguyên nhân / hệ quả:** spread property của object không tương đương duyệt danh sách header nội bộ. Phải phân biệt object thường, iterable cặp và instance `Headers` trước khi hợp nhất.

**Hướng sửa:** dùng constructor `Headers` và API của nó. Khi cần ghi đè một trường có chủ đích, thể hiện thứ tự và dùng `set`. Các dạng đầu vào của constructor được mô tả tại [MDN: Headers constructor](https://developer.mozilla.org/en-US/docs/Web/API/Headers/Headers).

### 4. Tự sửa kiểu dữ liệu trước khi thống nhất ý nghĩa

**Biểu hiện:** chuỗi giá, boolean chuỗi và giá trị thiếu vẫn được render thành công.

**Nguyên nhân / hệ quả:** ép kiểu trước validation che mất sai hợp đồng; ví dụ `Boolean("false")` thành true. Rà các phép `Number`, `Boolean` và fallback trước khi chấp nhận DTO.

**Hướng sửa:** xác nhận kiểu và miền giá trị trước. Chỉ chuyển đổi khi hợp đồng nêu rõ quy tắc, ví dụ trim khoảng trắng ngoài của tên trong bài này.

### 5. Đưa chuỗi trình bày ngược vào dữ liệu miền

**Biểu hiện:** sắp xếp theo giá dựa trên chuỗi “120000 đồng” hoặc không xử lý đúng miễn phí.

**Nguyên nhân / hệ quả:** giá trị miền bị thay bằng chuỗi trình bày, nên tính tổng/lọc phụ thuộc ngôn ngữ và cách ghi đơn vị. Tìm đúng lớp đã biến số thành nhãn.

**Hướng sửa:** giữ `feeVnd` dạng số; tạo `feeLabel` ở ranh giới trình bày và không dùng nó để tính toán.

### 6. Bắt mọi lỗi thành lỗi mạng

**Biểu hiện:** thiếu `course_title` cũng báo “Mất kết nối”.

**Nguyên nhân / hệ quả:** một catch ôm nhiều giai đoạn nhưng gán chung một nguyên nhân. Xác định lỗi trước hay sau Response và các lớp HTTP, media type, schema đã qua chưa.

**Hướng sửa:** giữ một số mã giai đoạn ổn định. Lab dùng thông báo đã biết, không in tùy ý thông tin lỗi của nguồn ngoài vào DOM.

### 7. Sửa cho chạy bằng cách cho phép mọi cấu hình

**Biểu hiện:** một lỗi typo ở `pageSize` làm ứng dụng dùng giá trị ngầm định, khó phát hiện sai môi trường.

**Nguyên nhân / hệ quả:** default vô điều kiện che lỗi chính tả hoặc giá trị ngoài miền; ứng dụng chạy bằng cấu hình khác ý định. Kiểm tra trường lạ và validation của trường bắt buộc.

**Hướng sửa:** báo sớm với trường không biết và giá trị ngoài phạm vi. Một trường optional có thể có default, nhưng default phải là quyết định của hợp đồng chứ không phải cách che typo.

## Bài thực hành

Bốn bài độc lập, tăng từ quan sát snapshot và tính toán miền đến đo nhánh lỗi rồi mở rộng hợp đồng. Mỗi bài bắt đầu từ bản HTML gốc; chỉ dùng dữ liệu nhúng, không thêm địa chỉ, header, tài khoản hay vận chuyển mạng. Các đoạn mã dùng catalogConfigLab đặt sau script gốc; phần sửa hàm bên trong IIFE phải đặt đúng scope của demo.

### Bài 1. Chứng minh snapshot cấu hình độc lập

Tạo `raw` từ ba field mặc định của bài. Tạo client với fixture Hợp lệ, sau đó đổi `raw.language` thành `en` trước khi gọi `list`.

Viết ra:

1. Ngôn ngữ trong dữ liệu miền.
2. Query `lang` trong preview.
3. Nơi cần sửa nếu muốn client mới dùng tiếng Anh mà không làm đổi client cũ.

Đối chiếu bằng giá trị thật, không chỉ nhìn nhãn một dòng.

### Bài 2. Giữ quy tắc 0 và false khi thêm thống kê

Trên kết quả hợp lệ trang 1, tính:

- Tổng phí số của hai khóa học.
- Số khóa còn nhận đăng ký.
- Danh sách id có phí bằng 0.

Không đọc lại DTO trong controller và không parse từ `feeLabel`. Đầu ra phải là một số, một số nguyên và một mảng id.

### Bài 3. Tách lỗi cấu hình khỏi lỗi sau khi đọc

Tạo ba ca độc lập:

1. `pageSize: 0`.
2. Trang 1 với fixture `wrong-type`.
3. Trang 1 với fixture `bad-price`.

Bọc transport để đếm số lần được gọi. Nêu mã lỗi kỳ vọng và số lần adapter được gọi cho từng ca. Không dùng kết nối Internet làm cách gây lỗi.

### Bài 4. Mở rộng dữ liệu miền mà không truyền mọi field

Thêm một field hư cấu `level_code` vào cả ba dòng: `basic`, `basic`, `intermediate`. Yêu cầu:

- DTO chỉ nhận hai mã đã nêu.
- Dữ liệu miền nhận `level`.
- Giao diện nhận `levelLabel`, với tiếng Việt “Cơ bản”/“Trung cấp” và tiếng Anh “Basic”/“Intermediate”.
- Một giá trị `advanced` trong fixture biến thể phải bị từ chối, không được hiện nguyên mã.
- Không thay tên trường ở handler submit.

Ghi đủ các điểm sửa, gồm dữ kiện, validation, mapping và trình bày.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

Client cũ vẫn trả `language: "vi"` và query `lang=vi`. `normalizeConfig` sao chép các giá trị primitive vào snapshot, không giữ object `raw`.

Để có client tiếng Anh, tạo một client khác từ cấu hình mới. Không sửa snapshot cũ:

```javascript
const raw = {
  baseURL: "https://catalog.example.test/learning-api/v1/",
  language: "vi",
  pageSize: 2
};
const oldClient = catalogConfigLab.createCatalogClient(
  raw, catalogConfigLab.createFixtureTransport("ok")
);
raw.language = "en";
const newerClient = catalogConfigLab.createCatalogClient(
  raw, catalogConfigLab.createFixtureTransport("ok")
);

Promise.all([oldClient.list(), newerClient.list()]).then(([a, b]) => {
  console.log(a.data.language, b.data.language); // vi en
});
```

Đây là hai kết quả fixture độc lập, không phải kiểm thử đồng thời giao diện. Giao diện mẫu vẫn tuần tự hóa thao tác.

### Đáp án bài 2

Hai dòng đầu có phí 120000 và 0, trạng thái mở lần lượt true và false:

```javascript
catalogConfigLab.createCatalogClient(
  {
    baseURL: "https://catalog.example.test/learning-api/v1/",
    language: "vi",
    pageSize: 2
  },
  catalogConfigLab.createFixtureTransport("ok")
).list({ page: 1 }).then(({ data }) => {
  const totalFee = data.items.reduce((sum, item) => sum + item.feeVnd, 0);
  const openCount = data.items.filter(item => item.enrollmentOpen).length;
  const freeIds = data.items.filter(item => item.feeVnd === 0).map(item => item.id);
  console.log(totalFee, openCount, freeIds); // 120000, 1, ["events-02"]
});
```

Kết quả không phụ thuộc nhãn tiếng Việt hay tiếng Anh. Không có chuyển đổi chuỗi tiền trở lại thành số.

### Đáp án bài 3

| Ca | Mã lỗi | Số lần gọi transport |
| --- | --- | --- |
| pageSize 0 | CONFIG | 0 |
| wrong-type | MEDIA | 1 |
| bad-price | SCHEMA | 1 |

Lỗi cấu hình xảy ra khi tạo client. Hai lỗi còn lại cần một Response fixture để quan sát metadata hoặc DTO.

Đo cả trường hợp không gọi `list` được vì factory đã lỗi. Nếu chỉ bắt lỗi trong `await client.list()` nhưng tạo client ở ngoài `try`, ca đầu có thể thoát khỏi phần đo mà bạn định viết.

Đo bằng một hàm khép kín để cả lỗi factory cũng nằm trong try. Bọc transport không làm thay đổi fixture:

```javascript
async function measureStage(scenario, pageSize) {
  let calls = 0;
  const fixture = catalogConfigLab.createFixtureTransport(scenario);
  try {
    const client = catalogConfigLab.createCatalogClient({
      baseURL: "https://catalog.example.test/learning-api/v1/",
      language: "vi", pageSize
    }, request => { calls++; return fixture(request); });
    await client.list({ page: 1 });
    return { code: "SUCCESS", calls };
  } catch (error) {
    return { code: error.code, calls };
  }
}

Promise.all([
  measureStage("ok", 0),
  measureStage("wrong-type", 2),
  measureStage("bad-price", 2)
]).then(results => console.log(results));
// CONFIG/0, MEDIA/1, SCHEMA/1 theo đúng thứ tự.
```

### Đáp án bài 4

Cần sửa đủ bốn ranh giới:

1. Thêm `level_code` vào ba DTO cố định và vào danh sách field bắt buộc.
2. Trong `validateCourseDTO`, chỉ chấp nhận chuỗi `basic` hoặc `intermediate`.
3. Trong object trả về của `mapCourseDTO`, thêm `level: row.level_code`.
4. Trong `toCourseCard`, chọn nhãn từ bảng đóng theo `language`; render chỉ đọc `card.levelLabel`.

Phần kiểm tra và bảng nhãn có thể viết như sau trong scope tương ứng:

```javascript
function requireLevel(value) {
  if (!["basic", "intermediate"].includes(value)) {
    throw new Error("level_code ngoài hợp đồng bài tập.");
  }
  return value;
}

function levelLabel(level, language) {
  const labels = {
    vi: { basic: "Cơ bản", intermediate: "Trung cấp" },
    en: { basic: "Basic", intermediate: "Intermediate" }
  };
  if (!Object.prototype.hasOwnProperty.call(labels, language) ||
      !Object.prototype.hasOwnProperty.call(labels[language], level)) {
    throw new Error("Không có nhãn level tương ứng.");
  }
  return labels[language][level];
}
```

Trong bản tích hợp với lab, dùng cùng `CatalogError`/`fail("SCHEMA", ...)` để mã giai đoạn thống nhất. Hai hàm trên minh họa quy tắc miền và nhãn, không phải một bản thay thế toàn bộ HTML.

Trường hợp `advanced` phải thất bại trước khi tạo dữ liệu miền. Đáp án không chỉ thêm một lựa chọn vào select; đề yêu cầu kiểm tra giá trị dữ liệu trả về.

### Bản tích hợp cụ thể cho đáp án bài 4

Giữ nguyên HTML gốc ở mục 5 và sửa một bản sao. Hai hàm ngắn ở trên giải thích quy tắc; bản tích hợp dưới dùng fail của lab để giữ mã SCHEMA. Không sửa handler submit:

1. Thêm property level_code vào ba object trong WIRE_ROWS theo thứ tự basic, basic, intermediate. Giữ các field còn lại nguyên vẹn. Thêm chuỗi level_code vào FIELD_NAMES để nó là field bắt buộc.
2. Giữ mọi phép kiểm tra đã có trong validateCourseDTO. Chèn đúng khối sau ở cuối hàm, sau kiểm tra is_open; row khi đó đã qua kiểm tra object và field bắt buộc:

```javascript
if (!["basic", "intermediate"].includes(row.level_code)) {
  fail("SCHEMA", "level_code phải là basic hoặc intermediate.");
}
```

3. Thay trọn hàm mapCourseDTO bằng hàm này. Nó vẫn gọi validator trước khi tạo giá trị miền; không spread toàn DTO:

```javascript
function mapCourseDTO(row) {
  validateCourseDTO(row);
  return Object.freeze({
    id: row.course_id,
    title: row.course_title.trim(),
    durationMinutes: row.duration_minutes,
    feeVnd: row.fee_vnd,
    enrollmentOpen: row.is_open,
    level: row.level_code
  });
}
```

4. Đặt levelLabel từ đáp án trên trong cùng IIFE, rồi thay trọn toCourseCard và render như dưới. Nhãn dùng level miền, không đọc level_code; handler submit không cần biết field mới của DTO:

```javascript
function toCourseCard(course, language) {
  if (!["vi", "en"].includes(language)) fail("VIEW", "Ngôn ngữ nhãn không hợp lệ.");
  const vi = language === "vi";
  return Object.freeze({
    id: course.id,
    title: course.title,
    durationLabel: String(course.durationMinutes) + (vi ? " phút" : " minutes"),
    feeLabel: course.feeVnd === 0
      ? (vi ? "Miễn phí" : "Free")
      : String(course.feeVnd) + (vi ? " đồng" : " VND"),
    stateLabel: course.enrollmentOpen
      ? (vi ? "Đang nhận đăng ký" : "Enrollment open")
      : (vi ? "Tạm đóng đăng ký" : "Enrollment closed"),
    levelLabel: levelLabel(course.level, language)
  });
}

function render(data) {
  for (const course of data.items) {
    const card = toCourseCard(course, data.language);
    const li = document.createElement("li");
    li.textContent = card.title + " — " + card.durationLabel + " — " +
      card.feeLabel + " — " + card.stateLabel + " — " + card.levelLabel;
    courses.append(li);
  }
}
```

Với fixture Hợp lệ, trang 1 hiện hai nhãn Cơ bản; trang 2 hiện Trung cấp. Chuyển nhãn sang en cho Basic và Intermediate, trong khi level miền vẫn basic/intermediate. Trong một bản sao độc lập, thay duy nhất level_code của dòng đầu từ basic sang advanced: validator phải tạo SCHEMA trước khi trả snapshot; không render nhãn của dòng đó. Có thể dùng bản sai trường hiện có làm mẫu kiểm thử, nhưng không thêm lựa chọn vào client thật hoặc bỏ validation để ca sai đi qua.

Đáp án giữ nguyên miền kiểu của phí/trạng thái: feeVnd=0 và enrollmentOpen=false vẫn phải qua các kiểm tra cũ. Chạy lại runContractChecks để tránh sửa field mới làm hỏng các ranh giới đã có.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao new URL tạo được một địa chỉ chưa đủ kết luận địa chỉ đó đúng cấu hình ứng dụng?
2. Object.freeze trên một object chứa Headers có ngăn headers.set thay đổi danh sách header nội bộ không? Bài tránh chia sẻ bằng cách nào?
3. Accept application/json có cho phép bỏ qua Content-Type và schema của phản hồi không?
4. Vì sao adapter nên trả dữ liệu miền thay vì để mọi màn hình nhận Response rồi tự đổi tên field?
5. Một nhãn giá đã đổi sang tiếng Anh có được làm thay đổi kết quả cộng phí hoặc lọc khóa miễn phí không? Vì sao?
6. Nếu kiểm thử bằng URL/Request/Response của Node và một DOM shim đều đạt, có thể đánh dấu CORS, Tab và trình đọc màn hình là đã kiểm thử không?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Constructor giải quyết cú pháp và quy tắc URL; hợp đồng ứng dụng còn giới hạn đúng base thư mục, ngôn ngữ và kích thước trang. Phải đối chiếu cả hai lớp, không dùng việc parse thành công thay validation cấu hình.
2. Không. Freeze tác động property trực tiếp, không làm API mutable của Headers bất biến. Bài lưu primitive và các cặp đã đóng băng, rồi tạo URL/Headers mới cho từng Request nên không dùng cùng danh sách mutable.
3. Không. Accept mô tả mong muốn của phía yêu cầu; nguồn vẫn có thể trả kiểu khác, body hỏng hoặc JSON đúng cú pháp nhưng sai schema. Adapter kiểm tra lần lượt HTTP, media type, đọc body và DTO.
4. Nếu trả Response cho mọi màn hình, mỗi caller lại sở hữu đường đọc body và mapping riêng, dễ khác quy tắc. Một adapter trả snapshot miền làm ranh giới đồng nhất; requestPreview trong bài là quan sát có chọn lọc, không phải quyền log tùy ý.
5. Không. feeVnd vẫn là số và enrollmentOpen vẫn là boolean, còn feeLabel chỉ để hiển thị. Logic chạy trên miền đã kiểm tra, không parse chuỗi Free hay 120000 VND ngược thành dữ liệu.
6. Không. Những phép thử đó chỉ chứng minh nhánh hàm/controller và constructor trong môi trường đã chạy. Native transport/CORS, bố cục, bàn phím, focus và công nghệ hỗ trợ cần kiểm thử riêng; nếu chưa thực hiện thì ghi NOT_TESTED.

</details>

## Giới hạn kiểm chứng và ghi nhớ

Nút tự kiểm của trang chạy các hàm với constructor và dữ liệu nhúng. Nó kiểm tra snapshot cấu hình, URL/query, header độc lập, mapping giữ 0/false và một số nhánh lỗi. Nó không gửi yêu cầu ra ngoài.

Phân biệt các tầng khi ghi kết quả:

| Tầng | Có thể kiểm tra từ lab này | Không được suy ra |
| --- | --- | --- |
| Hàm cấu hình/mapping | Giá trị trả về, lỗi theo input cố định | Toàn bộ dữ liệu API thật đều phù hợp |
| Constructor URL/Request/Response | Metadata và phép đọc body trong môi trường chạy | Hành vi transport của trình duyệt |
| Fixture | Ma trận trạng thái đã thiết kế | Server, CORS, cookie hay cache thật |
| DOM mô phỏng nếu dùng test | Nhánh controller được điều khiển | Layout, Tab, focus và công nghệ hỗ trợ thật |
| Trang mở trong trình duyệt | Những thao tác thực sự đã thử và ghi lại | Chứng nhận khả năng tiếp cận hoặc tương thích mọi engine |

Ngay cả meta CSP trong HTML cũng chỉ là một lớp giới hạn bổ sung theo ý định trang mẫu. Lý do mô hình không kết nối là nó không gọi API gửi mạng; không dùng sự hiện diện của CSP để hứa về mọi tài nguyên trong một môi trường khác.

Bài chưa xử lý body lớn, timeout, hủy, retry, phân trang vô hạn, dữ liệu thay đổi đồng thời hay contract nhiều version. Phản hồi lỗi chưa đọc body để lấy thông báo chi tiết; lab chỉ cần mã HTTP đã kiểm soát. Không nhận adapter này là SDK sản xuất.

Điểm cần mang sang dự án là cách đặt ranh giới:

- Cấu hình được phân tích và xác nhận trước khi có thao tác.
- URL, query và header được dựng mới theo một hợp đồng nhỏ.
- DTO không đi thẳng tới component.
- Mapping giữ đúng kiểu, đơn vị và giá trị có nghĩa.
- Nhãn là nhãn, số vẫn là số.
- Kết luận kiểm thử không vượt khỏi điều đã quan sát.

## Checklist trước khi xuất bản

- [ ] Base biểu diễn đúng thư mục cố định có dấu gạch chéo cuối; ca thiếu dấu gạch chéo bị CONFIG trước transport.
- [ ] Cấu hình chỉ nhận baseURL, language, pageSize; trường lạ hoặc giá trị ngoài miền bị từ chối rõ ràng.
- [ ] Sửa object cấu hình đầu vào sau khi tạo client không làm đổi language/query của client cũ.
- [ ] Mỗi lượt tạo URL và Headers mới; sửa header của Request này không làm đổi Request kế tiếp.
- [ ] Request mô tả GET không body, đúng ba query, chỉ Accept và credentials omit; fixture không được thay bằng mạng.
- [ ] HTTP 200 và application/json theo contract được kiểm tra trước bước đọc body một lần.
- [ ] DTO đi qua validation và mapping tường minh; field ngoài hợp đồng không lan bằng spread vào miền.
- [ ] Số 0, false và chuỗi tên được trim đúng quy tắc; không ép chuỗi giá/boolean để hợp thức hóa sai kiểu.
- [ ] Metadata trang, độ dài items và id trùng được đối chiếu trong giới hạn danh mục ba dòng của bài.
- [ ] Nhãn vi/en không tham gia tính phí/lọc; renderer không đọc tên field DTO.
- [ ] Hợp lệ → lỗi schema → Hợp lệ và ca rỗng có kết quả riêng; danh mục cũ không đứng cạnh lỗi mới mà thiếu nhãn.
- [ ] Báo cáo chỉ nêu bằng chứng đã chạy; mock/Node không được gắn nhãn native browser, network, CORS hay AT.

## Tài liệu tham khảo

- [WHATWG URL — API](https://url.spec.whatwg.org/#api): chuẩn đối chiếu cho phân tích URL và query.
- [MDN — URL constructor](https://developer.mozilla.org/en-US/docs/Web/API/URL/URL): ví dụ giải quyết đường dẫn tương đối và base.
- [WHATWG Fetch — Headers](https://fetch.spec.whatwg.org/#headers-class): API header và các giới hạn theo ngữ cảnh.
- [WHATWG Fetch — Request](https://fetch.spec.whatwg.org/#request-class): mô tả yêu cầu; không đồng nhất constructor với vận chuyển.
- [MDN — Headers constructor](https://developer.mozilla.org/en-US/docs/Web/API/Headers/Headers): các dạng đầu vào cho danh sách header.
- [MDN — Response.json](https://developer.mozilla.org/en-US/docs/Web/API/Response/json): đọc và parse body, không thay schema ứng dụng.
- [MDN — Object.freeze](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze): giới hạn đóng băng nông của object.
