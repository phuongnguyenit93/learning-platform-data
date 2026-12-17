# Phân biệt Cache API, HTTP cache và bộ nhớ đệm ứng dụng

> **Trọng tâm bài học:** Xác định ai giữ bản sao, ai quyết định còn dùng được và ai chịu trách nhiệm khi không lấy được dữ liệu. **Nguyên tắc cốt lõi:** Có bản sao không đồng nghĩa bản sao còn phù hợp, còn dữ liệu trả về thành công không chứng minh nó vừa được lấy qua mạng hay đã được lưu để dùng về sau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP cache, kho request–response của Cache API và cache do ứng dụng tự thiết kế.
2. Chỉ ra trách nhiệm về khóa, điều kiện dùng lại, cập nhật, khi thiếu và khi lỗi ở từng tầng.
3. Tách một cache hit khỏi quyết định chấp nhận dữ liệu và khỏi bằng chứng dữ liệu đã được lưu.
4. Thiết kế nhãn giao diện cho bản cũ được phép dùng tạm khi nguồn không sẵn sàng.
5. Đọc trace và bộ kiểm thử của một mô hình cache nhỏ, không suy diễn nó thành bằng chứng trình duyệt thật.
6. Viết hợp đồng cache đủ cụ thể để giải thích hành vi khi mất dữ liệu, lỗi ghi hoặc kết quả đến muộn.

## 1. Câu hỏi đầu tiên không phải “dùng cache nào?”

Một trang học tập hiển thị danh mục bài giới thiệu. Nhóm phát triển muốn trang phản hồi nhanh khi mở lại, dùng được trong một số tình huống nguồn không sẵn sàng, nhưng không được âm thầm gọi nội dung cũ là mới nhất. Ba mong muốn này liên quan, song không phải một công tắc.

Hãy tách chúng thành ba câu hỏi:

- **Lấy lại nhanh:** có thể tránh tính lại hoặc đọc lại một dữ kiện vừa dùng trong lượt hiện tại không?
- **Dùng lại một tài nguyên:** có một bản response phù hợp mà hạ tầng tải tài nguyên có thể tái sử dụng không?
- **Chấp nhận nội dung cũ:** sản phẩm có cho phép người học xem một bản trước đó khi không có nguồn mới không, và phải báo điều gì?

Bài này dùng danh mục công khai giả định, không dùng tiến độ cá nhân, trạng thái tài khoản hoặc dữ liệu xác thực. Một danh mục học tập có thể chấp nhận một khoảng cũ được báo rõ. Cùng chính sách đó có thể không phù hợp với dữ liệu mà tính đúng tại thời điểm hiện tại là điều kiện bắt buộc. Không nên lấy việc một demo chạy được để quyết định thay cho yêu cầu của sản phẩm.

Từ “cache” chỉ nói rằng ta giữ một bản sao nhằm dùng lại. Nó chưa trả lời bản sao có hình dạng nào, nằm ở đâu, được ghép với yêu cầu ra sao, khi nào hết quyền dùng và ai dọn nó. Tên API là một phần của câu trả lời, không thay thế bản hợp đồng đó.

### 1.1. Ba lời kể dễ gây hiểu lầm

**“Không thấy tải lâu, chắc là Cache API.”** Cảm nhận nhanh chỉ là quan sát về trải nghiệm. Bản đang hiện có thể nằm trong một biến của ứng dụng, được tầng HTTP dùng lại, hoặc được một đoạn mã đọc từ kho riêng. Tốc độ không định danh nơi dữ liệu đến.

**“Đã có service worker, chắc là ngoại tuyến.”** Một thành phần có mặt không chứng minh đường xử lý thiếu dữ liệu đã được thiết kế. Cần chỉ ra tài nguyên nào đã có, đường nào phục vụ nó, đường nào hiển thị tình trạng không có và điều kiện nào được kiểm trước khi sử dụng.

**“Lần trước ghi xong, lần sau chắc đọc được.”** Đây là lời hứa về tương lai rộng hơn kết quả một thao tác. Bài sẽ kiểm tình huống kho vắng như một nhánh bình thường. Có thể cung cấp trải nghiệm tốt mà vẫn nói thật về giới hạn đó.

### 1.2. Kết quả học tập cụ thể

Bạn sẽ tạo một trang HTML độc lập có ba vùng dữ liệu hoàn toàn trong RAM:

- cache DTO của ứng dụng;
- một kệ response do mã mẫu chủ động quản lý;
- một mô hình rất hẹp minh họa tái sử dụng hoặc xác nhận lại ở tầng HTTP.

Nguồn mới cũng là fixture trong RAM. Tất cả các nút chỉ thay đổi các object riêng của trang. Không có `fetch`, CacheStorage, service worker, cookie, IndexedDB hoặc Web Storage. Trang không chứng minh HTTP cache thật hay chế độ ngoại tuyến thật; nó giúp làm rõ **quyết định của ứng dụng** trước khi cần kiểm chứng tích hợp với nền tảng.

## 2. Đặt tên đúng cho ba tầng

### 2.1. Một bản đồ ngắn của nền tảng

HTTP cache thuộc cơ chế tái sử dụng response theo HTTP. Freshness, validation và các chỉ thị liên quan được định nghĩa trong RFC 9111. `no-cache` và `no-store` không đồng nghĩa: một bên yêu cầu xác nhận trước khi dùng lại theo điều kiện của nó, bên kia hạn chế lưu. Đây không phải lệnh xóa mọi bản sao do mã ứng dụng từng tạo. [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)

Cache API cung cấp kho request–response do script quản lý, tách với HTTP cache. Việc tìm được mục không tự áp dụng hạn dùng do ứng dụng mong muốn. Script phải quản lý cập nhật và vòng đời của các mục. Giao diện này được mô tả cho Window và Worker trong secure context; tên “Cache” không bắt buộc ứng dụng phải có service worker mới suy nghĩ được về nó. [W3C Service Workers: Caches](https://w3c.github.io/ServiceWorker/#caches)

Thuộc tính `Request.cache` liên quan đường Fetch tương tác với HTTP cache, không phải phép chọn một CacheStorage có tên. Một lời gọi Fetch cũng không chứng minh đã có trao đổi mạng mới. [WHATWG Fetch: request cache mode](https://fetch.spec.whatwg.org/#concept-request-cache-mode)

Cache ứng dụng là **vai trò thiết kế**, không phải tên một Web API duy nhất. Trong bài, đó là một DTO giữ ngắn trong RAM. Cụm từ này không chỉ công nghệ AppCache cũ. Khi nói “cache ứng dụng”, luôn nêu rõ cấu trúc và vòng đời đang bàn để người đọc không phải đoán.

### 2.2. Bảng phân công để đọc một thiết kế

| Câu hỏi của thiết kế | HTTP cache | Kho Cache API | Cache DTO của bài |
| --- | --- | --- | --- |
| Đơn vị suy nghĩ chính | Request và response trong HTTP | Cặp request–response do script quản lý | Giá trị đã qua validation |
| Ai chọn chính sách sản phẩm? | Không biết đầy đủ quy tắc màn hình của bạn | Script của bạn | Script của bạn |
| Bằng chứng cần thêm trước khi hiện UI | Hợp đồng dữ liệu ứng dụng | Hợp đồng dữ liệu và điều kiện dùng lại | Tuổi và quyền dùng của snapshot |
| Khi không có mục phù hợp | Một đường lấy tài nguyên khác hoặc thất bại | Chính mã gọi quyết định | Loader của bài đi xuống tầng tiếp |

Bảng không phải thuật toán ghép khóa hay sơ đồ mọi triển khai browser. Nó là một công cụ hỏi trách nhiệm. Với mỗi ô trong thiết kế thật, hãy chỉ ra nơi mã hoặc cấu hình thực hiện trách nhiệm đó.

Đặc biệt, một tầng có thể trả về response, nhưng chỉ ứng dụng mới biết dữ liệu đó có đúng schema màn hình đang chạy không. Ngược lại, một DTO đúng schema chưa nói gì về nguồn mới nhất. Hai phép kiểm này phải được gọi đúng tên.

### 2.3. Không vẽ ba cái hộp thành một chiếc tủ duy nhất

```mermaid
flowchart TD
  A[Người học yêu cầu xem danh mục] --> B{DTO RAM còn được dùng?}
  B -->|Có| C[Hiển thị snapshot RAM]
  B -->|Không| D[Đọc kệ response do app quản lý]
  D --> E{Hợp lệ và trong hạn app?}
  E -->|Có| F[Dựng DTO và hiển thị]
  E -->|Không| G[Đi qua cổng tải tài nguyên]
  G --> H{Mô hình HTTP có bản dùng lại?}
  H -->|Có| I[Nhận response của cổng]
  H -->|Không| J[Nguồn RAM trả bản mới hoặc báo lỗi]
  J --> I
  I --> K{Đúng hợp đồng dữ liệu?}
  K -->|Có| L[Công bố dữ liệu, báo riêng kết quả lưu]
  K -->|Không| M[Báo dữ liệu không chấp nhận]
  J -->|Không sẵn sàng| N{Có quyền dùng bản cũ trong giới hạn?}
  N -->|Có| O[Hiển thị bản cũ với nhãn rõ]
  N -->|Không| P[Không có dữ liệu được phép dùng]
```

Các mũi tên là **chính sách của lab**, không phải sơ đồ nội bộ của Fetch. Cổng tải trong ứng dụng thực tế có thể liên quan thêm service worker, HTTP cache và mạng. Lab không mô phỏng thứ tự tất cả các tầng đó.

Điều quan trọng là hình vẽ không có mũi tên “chỉ cần có byte thì chấp nhận”. Mọi đường dẫn tới UI đều mang một câu giải thích: dữ liệu có hợp đồng gì, đến từ lớp nào trong mô hình và có bị coi là cũ hay không.

## 3. Freshness là một điều kiện, không phải cảm giác

Trong phần còn lại, “mới theo hạn lab” chỉ có nghĩa là một số tuổi nhỏ hơn ngưỡng do bài đặt. Không được đổi cách gọi đó thành “mới nhất trên máy chủ”. Khi dùng dữ liệu trong thời hạn đã cho, ta chủ động chấp nhận một độ trễ phù hợp với bài toán.

### 3.1. Bốn trạng thái cần tách

1. **Không có:** chưa có mục tại nơi đang tra. Không có không phải lỗi parse và không phải lỗi quyền truy cập.
2. **Có nhưng không chấp nhận được:** object sai hợp đồng, timestamp không dùng được hoặc nội dung không thuộc phiên bản schema mà mã hiểu.
3. **Có và còn trong hạn:** đáp ứng điều kiện được dùng của chính sách hiện tại.
4. **Có nhưng đã qua hạn ưu tiên:** có thể là ứng viên dự phòng, nhưng chỉ nếu có một quy tắc riêng cho phép.

“Stale” trong lab thuộc mục 4. Một mục có thể vẫn nằm nguyên trong kệ, nhưng không còn được phục vụ bởi đường strict. **Ngừng dùng** và **xóa vật lý** là hai quyết định khác nhau. Bài không có nút xóa kho thật và không suy diễn việc không hiện dữ liệu thành bằng chứng dữ liệu đã bị loại khỏi thiết bị.

### 3.2. Các số do bài tự đặt

| Vùng | Điều kiện dùng trong lab | Ý nghĩa |
| --- | --- | --- |
| DTO RAM | Tuổi nhỏ hơn 5 nhịp | Tránh lặp lại việc dựng view trong lượt ngắn |
| Kệ response | Tuổi nhỏ hơn 20 nhịp | App cho dùng trực tiếp sau validation |
| Ứng viên cũ | Tuổi nhỏ hơn 40 nhịp và nguồn báo không sẵn sàng | Chỉ đường `offline-allowed` được dùng, có nhãn cũ |
| Mô hình HTTP | Tuổi nhỏ hơn 10 nhịp | Nhánh minh họa dùng lại ở cổng |

Một nhịp là đơn vị đồng hồ điều khiển bằng nút, không phải giây mạng hoặc thời gian wall-clock. Các mốc không rút ra từ header thật. Không có parser `Cache-Control`, tính `Age`, heuristic freshness, `Vary`, redirect hay phân vùng HTTP trong mô hình.

Tại đúng biên, dùng so sánh **nhỏ hơn**: tuổi 20 không còn là fresh của kệ; tuổi 40 không còn là ứng viên dự phòng. Quy tắc phải ghi ra trước khi chạy để test không trở thành “chỉnh số cho đến khi mọi thứ xanh”.

### 3.3. Bản cũ không được ngụy trang thành RAM mới

Sau một lần dự phòng thành công, lab không đưa DTO cũ vào vùng RAM mới. Nếu làm vậy rồi chỉ lưu thời điểm vừa đọc, lượt kế tiếp sẽ mất nhãn stale và người dùng có thể tưởng nội dung vừa được xác nhận. Đó là lỗi ngữ nghĩa, dù các byte không hề đổi.

Trong một sản phẩm khác, bạn có thể giữ bản cũ trong RAM kèm metadata nguồn gốc và tuổi thực. Nhưng khi đó shape của entry phải giữ được các thông tin này. Không được thay timestamp gốc bằng `now` chỉ để đơn giản hóa view.

### 3.4. Một response không hợp lệ không phải “nguồn ngoại tuyến”

Lab chỉ dùng dự phòng khi cổng nguồn ném lỗi `SourceUnavailable` của fixture. Nếu nguồn trả dữ liệu không đúng hợp đồng, kết quả là `BAD_RESPONSE`, không tự chuyển thành thành công với bản cũ.

Đây là lựa chọn sản phẩm hẹp nhằm giúp người học thấy hai đường khác nhau. Trong thiết kế khác, fallback cho lỗi hợp đồng có thể được cân nhắc riêng, nhưng phải có lý do, telemetry phù hợp và nhãn đúng. Đừng dùng một `catch` rộng để gom mọi điều khó chịu thành “ngoại tuyến”.

## 4. Hợp đồng của sản phẩm mẫu

### 4.1. Dữ liệu và giới hạn

Catalog trong bài chỉ có một id cố định là `intro`. Hai phiên bản chứa tối đa ba chủ đề công khai tổng hợp. DTO có bốn field: `id`, `version`, `title`, `items`. Version nội dung là 1 hoặc 2, không phải version database và cũng không phải version của trình duyệt.

Kệ chỉ có một slot. Nó giữ một envelope `{ at, response }`, trong đó response giả có `{ status, retain, body }`. Tên `retain` là **cờ hợp đồng của lab**, không phải header HTTP và không phải một cơ chế thay thế chỉ thị server.

Không nhận URL tùy ý, không nhập dữ liệu người dùng, không tăng tải để đo tốc độ, không chạm kho thật. Việc dùng một khóa cố định làm giảm nhiễu: bạn tập trung vào chính sách dùng lại, không vội triển khai bài toán ghép khóa phức tạp.

### 4.2. Ma trận ca cho lần đọc đầu

| Ca | Điều quan sát cần đạt | Kết quả đầu |
| --- | --- | --- |
| `memory` | DTO ngắn hạn được dùng trước | `memory`, version 1 |
| `manual` | Kệ có mục hợp lệ trong hạn | `manual-fresh`, version 1 |
| `strict-stale` | Kệ có bản cũ nhưng cổng có bản khác | `http-hit`, version 2 |
| `validated` | Cổng xác nhận lại bản nó đang giữ | `http-validated`, version 1 |
| `changed` | Cổng nhận body khác từ nguồn RAM | `source-body`, version 2 |
| `offline-allowed` | Chỉ dùng ứng viên cũ sau lỗi nguồn | `manual-fallback`, stale |
| `offline-strict` | Strict không chấp nhận cùng ứng viên cũ | `UNAVAILABLE`, không có DTO |
| `bad-payload` | Nguồn trả shape không hợp lệ | `BAD_RESPONSE`, không fallback |
| `read-fail` | Không đọc được kệ nhưng nguồn vẫn có | Thành công kèm cảnh báo đọc kệ |
| `write-fail` | Có dữ liệu để hiện nhưng ghi kệ thất bại | Thành công kèm cảnh báo, không nhận đã lưu |
| `empty` | Không được giả định dữ liệu luôn còn | Đi nguồn RAM, version 2 |
| `transient` | Kết quả hợp lệ nhưng không giữ vào cache app | Có DTO, không có ghi kệ hay DTO RAM |

`http-hit` và `http-validated` là tên trace trong mô hình. Trang không thể dùng tên đó để chứng minh browser vừa có hit HTTP thật. Cờ `offline` chỉ đổi nguồn giả thành không sẵn sàng; máy vẫn có thể đang kết nối Internet và không bị thay đổi cấu hình.

### 4.3. Ba quyết định thiết kế của case

1. **Giữ raw và DTO ở hai vai trò:** kệ chứa response giả; view chỉ nhận DTO đã kiểm. Dữ liệu hợp lệ của lớp dưới không tự trở thành nội dung được chấp nhận của lớp trên.
2. **Hiện dữ liệu và báo lưu là hai đầu ra:** lỗi ghi kệ không làm bản vừa đọc biến mất, nhưng nhãn không được nói nó sẽ có cho lần sau. `manualSaved` chỉ nói về thao tác ghi trong RAM vừa thử.
3. **Một world cho mỗi lần chọn ca:** chọn lại hoặc đổi ca tạo thế giới RAM mới. Kết quả đến muộn thuộc world cũ không được ghi vào view mới. Đây là cách giữ demo hữu hạn, không phải giải pháp điều phối nhiều tab hay nhiều writer native.

Đường đi đầu-cuối đáng xem nhất là `offline-allowed`: có một ứng viên cũ, vẫn thử cổng, nhận lỗi nguồn, kiểm chính sách và giới hạn, rồi trả DTO với `stale: true`. Bỏ bất kỳ bước nào cũng thay đổi ý nghĩa của sản phẩm.

## 5. Ví dụ hoàn chỉnh: phòng thí nghiệm ba vai trò cache

Sao chép **toàn bộ** HTML sau vào một trang thử riêng. Không dán vào console của website có dữ liệu thật. Trang không cần server ứng dụng, thư viện ngoài hay mạng. Những hạn chế bảo mật của việc mở file cục bộ không được dùng để suy ra khả năng Cache API; demo không gọi API đó.

Bấm **Đọc danh mục** để xem trace. Bấm **Tăng 5 nhịp** để làm thay đổi tuổi, không đợi thời gian thật. Checkbox giữ nguồn chỉ tác động những đường cần nguồn RAM; một memory hit sẽ kết thúc mà không chờ nút thả.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ba vai trò cache — lab RAM</title>
<style>
body{font:16px/1.55 system-ui,sans-serif;max-width:66rem;margin:auto;padding:1rem;color:#182433;background:#f6f8fb}
h1,h2{line-height:1.2}section{background:white;border:1px solid #ccd5df;border-radius:.6rem;padding:1rem;margin:1rem 0}
label,button,select{font:inherit}button,select{padding:.45rem;margin:.25rem}button:disabled{opacity:.55}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf2f7;padding:.8rem}li{margin:.3rem 0}
.notice{border-left:.35rem solid #315a83;padding:.6rem;background:#e7f1fa}
</style>
</head>
<body>
<h1>Ba vai trò cache</h1>
<p class="notice">Mô phỏng chỉ trong RAM. Không HTTP thật, không mạng,
không CacheStorage, không service worker, không đọc dữ liệu của website khác.</p>
<section aria-labelledby="controls-title">
<h2 id="controls-title">Thử một hợp đồng</h2>
<label>Ca <select id="case"></select></label>
<label><input type="checkbox" id="hold"> Giữ nguồn RAM khi cần nguồn</label>
<div>
<button id="read" type="button">Đọc danh mục</button>
<button id="release" type="button">Thả nguồn RAM</button>
<button id="tick" type="button">Tăng 5 nhịp</button>
<button id="reset" type="button">Tạo lại ca đang chọn</button>
</div>
<p id="state" role="status" aria-live="polite"></p>
</section>
<section aria-labelledby="result-title">
<h2 id="result-title">Kết quả của lần đọc</h2>
<p id="explanation">Chưa đọc.</p>
<ul id="items"></ul>
<pre id="result"></pre>
</section>
<section aria-labelledby="inspect-title">
<h2 id="inspect-title">Trạng thái mô hình và trace</h2>
<pre id="inspect"></pre>
</section>
<script>
"use strict";
(() => {
  const CASES = Object.freeze([
    ["memory", "DTO RAM trong hạn"],
    ["manual", "Kệ response trong hạn"],
    ["strict-stale", "Bản cũ ở kệ, bản mới ở cổng"],
    ["validated", "Xác nhận lại trong mô hình HTTP"],
    ["changed", "Nguồn RAM có body mới"],
    ["offline-allowed", "Cho phép dự phòng bản cũ"],
    ["offline-strict", "Strict khi nguồn không sẵn sàng"],
    ["bad-payload", "Nguồn trả dữ liệu không hợp đồng"],
    ["read-fail", "Kệ lỗi đọc"],
    ["write-fail", "Kệ lỗi ghi"],
    ["empty", "Không còn bản sao"],
    ["transient", "Có dữ liệu nhưng không giữ lại"]
  ]);
  const allowedItems = new Set(["DOM", "Events", "Forms"]);
  const copy = value => JSON.parse(JSON.stringify(value));
  function dto(version) {
    return {
      id: "intro",
      version,
      title: version === 1 ? "Danh mục A" : "Danh mục B",
      items: version === 1 ? ["DOM", "Events"] : ["DOM", "Events", "Forms"]
    };
  }
  function validDTO(value) {
    return value !== null && typeof value === "object" &&
      !Array.isArray(value) &&
      Object.keys(value).sort().join(",") === "id,items,title,version" &&
      value.id === "intro" && [1, 2].includes(value.version) &&
      typeof value.title === "string" && value.title.length > 0 &&
      value.title.length <= 60 && Array.isArray(value.items) &&
      value.items.length > 0 && value.items.length <= 3 &&
      value.items.every(item => allowedItems.has(item)) &&
      new Set(value.items).size === value.items.length;
  }
  function validResponse(value) {
    return value !== null && typeof value === "object" &&
      value.status === 200 && typeof value.retain === "boolean" &&
      validDTO(value.body);
  }
  function age(at, now) {
    return Number.isSafeInteger(at) && at >= 0 && at <= now ? now - at : null;
  }
  function response(version, retain = true) {
    return { status: 200, retain, body: dto(version) };
  }
  function failure(code, warnings = []) {
    return { ok: false, code, from: null, stale: false,
      data: null, manualSaved: null, warnings: [...warnings] };
  }
  function success(from, data, stale, warnings = [], manualSaved = null) {
    return { ok: true, code: "READY", from, stale,
      data: copy(data), manualSaved, warnings: [...warnings] };
  }
  function gate(held) {
    let waiting = null;
    let enabled = held;
    return {
      wait() {
        if (!enabled) return Promise.resolve();
        if (waiting) throw new Error("One pending source per world");
        return new Promise(resolve => { waiting = resolve; });
      },
      release() {
        enabled = false;
        const resolve = waiting;
        waiting = null;
        if (resolve) resolve();
      },
      get pending() { return waiting !== null; }
    };
  }
  class SourceUnavailable extends Error {}
  function createWorld(id, { hold = false } = {}) {
    if (!CASES.some(row => row[0] === id)) throw new TypeError("Unknown case");
    let now = ["strict-stale", "validated", "changed", "offline-allowed",
      "offline-strict", "bad-payload"].includes(id) ? 25 : 10;
    let memory = id === "memory" ? { at: 8, value: dto(1) } : null;
    let slot = id === "manual" ? { at: 5, response: response(1) } :
      ["strict-stale", "offline-allowed", "offline-strict", "bad-payload"]
        .includes(id) ? { at: 0, response: response(1) } : null;
    let httpSlot = id === "strict-stale" ? { at: 24, response: response(2) } :
      ["validated", "changed"].includes(id)
        ? { at: 0, response: response(1) } : null;
    const source = {
      version: id === "validated" ? 1 : 2,
      offline: ["offline-allowed", "offline-strict"].includes(id),
      malformed: id === "bad-payload",
      retain: id !== "transient"
    };
    const faults = { read: id === "read-fail", write: id === "write-fail" };
    const counts = { memoryHits: 0, shelfReads: 0, shelfWrites: 0,
      httpReads: 0, sourceReads: 0, validations: 0 };
    const trace = [];
    const sourceGate = gate(hold);
    function log(text) {
      trace.push(text);
      if (trace.length > 16) trace.shift();
    }
    const world = {
      id,
      policy: ["offline-allowed", "bad-payload"].includes(id)
        ? "offline-allowed" : "strict",
      gate: sourceGate,
      time: () => now,
      tick(amount = 5) {
        if (!Number.isSafeInteger(amount) || amount < 0 || amount > 50)
          throw new RangeError("Tick outside lab contract");
        now = Math.min(100, now + amount);
      },
      log,
      memoryRead() {
        const itemAge = memory && age(memory.at, now);
        if (memory && itemAge !== null && itemAge < 5 && validDTO(memory.value)) {
          counts.memoryHits += 1;
          log("DTO RAM: hit trong hạn lab");
          return copy(memory.value);
        }
        log("DTO RAM: không có bản được phép dùng");
        return null;
      },
      memoryWrite(value) {
        if (!validDTO(value)) throw new TypeError("Invalid DTO for memory");
        memory = { at: now, value: copy(value) };
      },
      shelf: {
        lookup() {
          counts.shelfReads += 1;
          if (faults.read) throw new Error("Fixed shelf read failure");
          return slot === null ? null : copy(slot);
        },
        store(value) {
          counts.shelfWrites += 1;
          if (faults.write) throw new Error("Fixed shelf write failure");
          slot = copy(value);
        }
      },
      async httpRead() {
        counts.httpReads += 1;
        const itemAge = httpSlot && age(httpSlot.at, now);
        if (httpSlot && itemAge !== null && itemAge < 10) {
          log("Cổng mô phỏng HTTP: dùng lại bản trong hạn");
          return { from: "http-hit", response: copy(httpSlot.response) };
        }
        counts.sourceReads += 1;
        log("Cổng mô phỏng HTTP: hỏi nguồn RAM");
        await sourceGate.wait();
        if (source.offline) {
          log("Nguồn RAM: không sẵn sàng");
          throw new SourceUnavailable("Fixed offline fixture");
        }
        if (httpSlot && !source.malformed &&
            httpSlot.response.body.version === source.version) {
          counts.validations += 1;
          httpSlot.at = now;
          log("Nguồn RAM: cùng revision, cổng xác nhận lại");
          return { from: "http-validated", response: copy(httpSlot.response) };
        }
        const candidate = response(source.version, source.retain);
        if (source.malformed) candidate.body.version = 99;
        if (candidate.retain && validResponse(candidate))
          httpSlot = { at: now, response: copy(candidate) };
        log("Nguồn RAM: trả body của fixture");
        return { from: "source-body", response: candidate };
      },
      inspect() {
        return copy({ id, now, policy: world.policy, memory, shelf: slot,
          http: httpSlot, counts, trace, sourcePending: sourceGate.pending });
      }
    };
    return world;
  }
  async function load(world, policy = world.policy) {
    if (!["strict", "offline-allowed"].includes(policy))
      throw new TypeError("Unknown policy");
    const warnings = [];
    const memory = world.memoryRead();
    if (memory) return success("memory", memory, false);
    let raw = null;
    try { raw = world.shelf.lookup(); }
    catch { warnings.push("SHELF_READ_FAILED"); world.log("Kệ: lỗi đọc"); }
    const candidateAge = raw && age(raw.at, world.time());
    const usable = raw !== null && candidateAge !== null &&
      validResponse(raw.response) && raw.response.retain;
    if (usable && candidateAge < 20) {
      world.log("Kệ: bản hợp lệ trong hạn app");
      world.memoryWrite(raw.response.body);
      return success("manual-fresh", raw.response.body, false, warnings);
    }
    world.log(usable ? "Kệ: giữ ứng viên cũ, chưa phục vụ" :
      "Kệ: không có ứng viên hợp lệ");
    let delivery;
    try { delivery = await world.httpRead(); }
    catch (error) {
      if (!(error instanceof SourceUnavailable)) throw error;
      const fallbackAge = raw && age(raw.at, world.time());
      if (policy === "offline-allowed" && usable &&
          fallbackAge !== null && fallbackAge < 40) {
        world.log("App: cho dùng bản cũ, giữ nhãn stale");
        return success("manual-fallback", raw.response.body, true, warnings);
      }
      world.log("App: không có dữ liệu được phép dùng");
      return failure("UNAVAILABLE", warnings);
    }
    if (!validResponse(delivery.response)) {
      world.log("App: từ chối hợp đồng response; không giả làm offline");
      return failure("BAD_RESPONSE", warnings);
    }
    let manualSaved = null;
    if (delivery.response.retain) {
      try {
        world.shelf.store({ at: world.time(), response: delivery.response });
        manualSaved = true;
        world.log("Kệ: ghi RAM hoàn tất");
      } catch {
        manualSaved = false;
        warnings.push("SHELF_WRITE_FAILED");
        world.log("Kệ: ghi thất bại; vẫn có DTO để hiển thị");
      }
      world.memoryWrite(delivery.response.body);
    } else {
      world.log("App: kết quả transient, không ghi kệ/DTO RAM");
    }
    return success(delivery.from, delivery.response.body, false, warnings, manualSaved);
  }
  function createController(onChange = () => {}) {
    let generation = 0;
    let world = null;
    let state = "idle";
    let result = null;
    let viewErrors = 0;
    let disposed = false;
    function snapshot() {
      return { state, result: result && copy(result),
        world: world && world.inspect(), viewErrors, disposed };
    }
    function emit() {
      if (disposed) return;
      try { onChange(snapshot()); }
      catch { viewErrors += 1; }
    }
    return {
      snapshot,
      choose(id, options) {
        if (disposed) return false;
        if (world) world.gate.release();
        generation += 1;
        world = createWorld(id, options);
        state = "idle";
        result = null;
        emit();
        return true;
      },
      async read() {
        if (disposed || !world || state === "loading") return { ignored: true };
        const owner = generation;
        const ownedWorld = world;
        state = "loading";
        result = null;
        emit();
        let next;
        try { next = await load(ownedWorld); }
        catch { next = failure("UNEXPECTED_LAB_ERROR"); }
        if (disposed || owner !== generation) return { abandoned: true };
        result = next;
        state = "settled";
        emit();
        return copy(next);
      },
      release() { if (world) world.gate.release(); },
      tick() {
        if (disposed || !world || state === "loading") return false;
        world.tick(5);
        result = null;
        state = "idle";
        emit();
        return true;
      },
      dispose() {
        if (world) world.gate.release();
        generation += 1;
        disposed = true;
        state = "disposed";
        result = null;
      }
    };
  }
  function mount(doc) {
    const get = id => doc.getElementById(id);
    const select = get("case");
    for (const [id, label] of CASES) {
      const option = doc.createElement("option");
      option.value = id;
      option.textContent = label;
      select.append(option);
    }
    const controller = createController(s => {
      get("state").textContent = s.state === "loading"
        ? "Đang chờ kết quả mô phỏng. Có thể thả nguồn hoặc chọn lại ca."
        : `Nhịp ${s.world.now}. Chính sách: ${s.world.policy}.`;
      get("read").disabled = s.state === "loading";
      get("tick").disabled = s.state === "loading";
      const r = s.result;
      get("explanation").textContent = !r ? "Chưa có kết quả của lượt này." :
        !r.ok ? `Không có DTO được chấp nhận: ${r.code}.` :
        r.stale ? "Đang dùng bản cũ theo quyền dự phòng của lab, không gọi là mới nhất." :
        "Có DTO trong điều kiện chấp nhận của lab; không suy ra vừa dùng mạng.";
      const rows = get("items");
      rows.replaceChildren();
      if (r && r.ok) {
        for (const item of r.data.items) {
          const li = doc.createElement("li");
          li.textContent = item;
          rows.append(li);
        }
      }
      get("result").textContent = r ? JSON.stringify(r, null, 2) : "";
      get("inspect").textContent = JSON.stringify(s.world, null, 2);
    });
    const listeners = [];
    function listen(id, type, fn) {
      const element = get(id);
      element.addEventListener(type, fn);
      listeners.push(() => element.removeEventListener(type, fn));
    }
    function choose() { controller.choose(select.value, { hold: get("hold").checked }); }
    listen("case", "change", choose);
    listen("hold", "change", choose);
    listen("read", "click", () => { void controller.read(); });
    listen("release", "click", () => controller.release());
    listen("tick", "click", () => controller.tick());
    listen("reset", "click", choose);
    choose();
    return { controller, dispose() {
      for (const remove of listeners) remove();
      controller.dispose();
    } };
  }
  globalThis.cacheLayerLesson = Object.freeze({ CASES, createWorld, load,
    validDTO, validResponse, age, createController, mount });
})();
</script>
<script>
"use strict";
const mountedCacheLab = cacheLayerLesson.mount(document);
</script>
</body>
</html>
```

### 5.1. Đọc các tên trong code đúng phạm vi

- `shelf` là kệ mô phỏng một slot, không phải object `Cache` native. `lookup` không ghép URL hay header.
- `httpRead` là mô hình nhỏ trả metadata về tuyến trong mô hình, không gửi HTTP. So version trong fixture không phải thuật toán so validator của server.
- `sourceReads` đếm lần hỏi fixture. Nó không đếm packet, request mạng hay số byte.
- `manualSaved: true` chỉ chứng nhận lệnh store trong RAM đã kết thúc ở lần đó. Nó không phải biên nhận persistence trên đĩa.
- `copy` chỉ dành cho shape tổng hợp đã giới hạn của lab. Nó không phải hàm deep clone cho response, Blob, graph có cycle hoặc dữ liệu JavaScript bất kỳ.

Các tên này cố ý dài hơn một vài ký tự để nhắc vai trò. Đừng đổi tên `httpRead` thành `fetch` rồi giữ nguyên kết luận kiểm thử. Khi thay một cổng giả bằng API thật, bạn thay cả phạm vi giả định và tập bằng chứng cần có.

### 5.2. Một bài chạy tay có đầu ra kiểm được

Chọn `strict-stale` rồi đọc:

1. `now` là 25. DTO RAM trống.
2. Kệ có version 1 tại nhịp 0, tuổi 25 nên không được dùng trực tiếp.
3. Mô hình HTTP có version 2 tại nhịp 24, tuổi 1.
4. Kết quả đến từ `http-hit`, version 2; `sourceReads` vẫn 0.
5. Lab ghi response vừa nhận vào kệ và DTO vào RAM.

Như vậy, “không hỏi nguồn RAM” vẫn có thể đồng thời với “không dùng bản ở kệ app”. Nếu chỉ log một boolean `cached: true`, thông tin quan trọng đã bị mất.

Bấm đọc thêm một lần mà chưa tăng nhịp. Lần này đường `memory` kết thúc trước khi tra kệ. Không được kể rằng mọi lần đọc đều đi qua đủ ba hộp trên sơ đồ; chính sách short-circuit chủ động bỏ qua các bước không cần thiết.

## 6. Đọc loader theo các điểm ra quyết định

### 6.1. Tra cứu không phải chấp nhận

`lookup` trả `null` hoặc envelope. Loader vẫn phải tính tuổi và gọi `validResponse`. Một kệ chỉ biết đang có một giá trị; ứng dụng biết shape nào được chấp nhận và điều kiện thời gian của nó.

Ở `manual-fresh`, dữ liệu đi vào view sau khi qua cả hai điều kiện. Ở `manual-fallback`, cùng dữ liệu phải đợi thêm bằng chứng rằng nguồn không sẵn sàng và chính sách hiện tại cho phép dùng bản cũ. Vì vậy hai route không chỉ là hai nhãn trang trí.

Thứ tự trong code còn bảo vệ một điều: không trả ngay bản cũ chỉ vì chính sách có chữ `offline`. Quyền dự phòng không phải yêu cầu ưu tiên bản cũ trong mọi trường hợp. Nếu cổng trả dữ liệu hợp lệ, lab vẫn dùng dữ liệu đó.

Tuổi của ứng viên được tính lại ở điểm quyết định dự phòng, sau khi chờ cổng. Snapshot đủ điều kiện khi bắt đầu chưa chắc còn dưới 40 nhịp khi nguồn báo lỗi. UI khóa nút tăng nhịp lúc loading, nhưng core public vẫn được kiểm bằng việc giữ nguồn rồi tăng đồng hồ RAM từ 25 tới 39 hoặc 40; đây là ca xác định, không phải phép đo thời gian hay test mạng.

### 6.2. Vì sao lỗi đọc kệ khác lỗi ghi kệ?

Ở `read-fail`, không thể biết nội dung kệ qua đường đang có. Loader không khẳng định “kệ trống”; nó giữ cảnh báo và đi qua cổng. Khi có DTO hợp lệ, UI vẫn hoạt động, nhưng chẩn đoán không bị xóa.

Ở `write-fail`, việc lấy dữ liệu đã thành công; thất bại nằm ở bước giữ bản sao. Loader trả DTO và `manualSaved: false`. Nếu dùng một Promise chung cho cả hai rồi chuyển hết thành `ok: false`, bạn có thể bỏ một dữ liệu đang đủ điều kiện hiển thị. Nếu làm ngược lại, luôn trả “đã lưu”, bạn tạo một lời hứa ngoại tuyến không có bằng chứng.

Trong lab, DTO RAM vẫn được cập nhật sau lỗi ghi kệ. Đây là quyết định rõ ràng: lượt đang xem được dùng bản hợp lệ ngắn hạn, còn việc giữ response để dùng lại chưa thành công. Một lần đọc sau trong hạn RAM không sửa được lỗi ghi trước đó.

### 6.3. Vì sao không tự xóa ứng viên cũ?

Đường strict chỉ không phục vụ ứng viên. Việc giữ nó giúp quan sát tình huống khi nguồn thất bại và chính sách khác cho phép dự phòng. Cũng có những sản phẩm muốn loại bản cũ ngay, nhưng phải có một trách nhiệm dọn riêng, không giấu trong phép đọc.

Thiết kế hiện tại không có API xóa thật. Nút tạo lại chỉ thay world RAM của chính demo. Không áp dụng cách tạo lại này cho một kho chứa dữ liệu người dùng rồi gọi đó là “reset an toàn”. Phạm vi an toàn ở đây đến từ dữ liệu tổng hợp và slot duy nhất do lab sở hữu.

### 6.4. Một cờ không giữ lại cần được hiểu thế nào?

Ca `transient` làm rõ phân biệt giữa dữ liệu hiện tại và dữ liệu nên giữ. Dữ liệu đúng DTO, nhưng `retain: false`, nên không được đưa vào kệ app hoặc DTO RAM. Không có lỗi ghi giả và cũng không có “đã lưu” giả.

Đây là quy tắc riêng trên cờ của fixture. Không dùng cờ này để giải thích lại toàn bộ `Cache-Control` hoặc thay trách nhiệm tôn trọng chính sách nguồn trong một sản phẩm thật. Đặc biệt, một hệ thống nhiều tầng phải xét mọi nơi nó tự giữ bản sao, không chỉ một API có tên cache.

### 6.5. Chọn lại ca khi nguồn đang bị giữ

Controller chụp `generation` và `ownedWorld` trước `await`. Khi chọn ca khác, controller:

1. thả cổng đang chờ của world cũ;
2. tăng generation;
3. tạo world mới;
4. xóa kết quả của view;
5. bỏ kết quả cũ khi Promise hoàn tất.

Cổng thả làm Promise cũ có đường kết thúc, thay vì giữ một tác vụ chờ mãi trong demo. Generation chặn nó cập nhật view mới. World cũ có thể hoàn tất thay đổi RAM của **nó**, nhưng không có tham chiếu đến slot của world mới.

Cách cô lập này không chứng minh có thể hủy một lần ghi native đã bắt đầu. Khi cần nhiều lượt chung một kho, phải thiết kế điểm commit và điều phối phù hợp; không thể bê nguyên nhận xét “thay world” sang một store dùng chung.

## 7. Kiểm thử công bố: kiểm route, dữ liệu và hệ quả

Khối dưới chạy với `cacheLayerLesson` từ script lõi. Có thể gọi trong bản sao trang lab hoặc nạp riêng script lõi trong môi trường kiểm thử JavaScript. Không nạp đoạn mount vào Node khi không có DOM.

Hàm `check` ném lỗi ngay khi sai, thay vì chỉ ghi cảnh báo console. Bộ test dùng những ca có quy mô cố định và không chạm API native về kho hay mạng.

```javascript
async function publishedCacheSuite(api) {
  let assertions = 0;
  function check(value, label) {
    assertions += 1;
    if (!value) throw new Error(`FAIL ${assertions}: ${label}`);
  }
  const matrix = [
    ["memory", true, "memory", false],
    ["manual", true, "manual-fresh", false],
    ["strict-stale", true, "http-hit", false],
    ["validated", true, "http-validated", false],
    ["changed", true, "source-body", false],
    ["offline-allowed", true, "manual-fallback", true],
    ["offline-strict", false, null, false],
    ["bad-payload", false, null, false],
    ["read-fail", true, "source-body", false],
    ["write-fail", true, "source-body", false],
    ["empty", true, "source-body", false],
    ["transient", true, "source-body", false]
  ];
  for (const [id, ok, from, stale] of matrix) {
    const world = api.createWorld(id);
    const r = await api.load(world);
    check(r.ok === ok, `${id}: ok`);
    check(r.from === from, `${id}: route`);
    check(r.stale === stale, `${id}: stale`);
  }
  const memory = api.createWorld("memory");
  await api.load(memory);
  check(memory.inspect().counts.shelfReads === 0, "RAM hit không tra kệ");
  check(memory.inspect().counts.sourceReads === 0, "RAM hit không hỏi nguồn");
  const manual = api.createWorld("manual");
  await api.load(manual);
  check(manual.inspect().counts.httpReads === 0, "Kệ fresh không qua cổng");
  const strict = api.createWorld("strict-stale");
  const strictResult = await api.load(strict);
  check(strictResult.data.version === 2, "Không dùng version cũ của kệ");
  check(strict.inspect().counts.sourceReads === 0, "Cổng hit chưa hỏi nguồn RAM");
  const fallback = api.createWorld("offline-allowed");
  const old = await api.load(fallback);
  check(old.data.version === 1, "Dự phòng dùng đúng ứng viên");
  check(fallback.inspect().memory === null, "Không trẻ hóa bản cũ trong RAM");
  const expired = api.createWorld("offline-allowed");
  expired.tick(15);
  check((await api.load(expired)).code === "UNAVAILABLE", "Tuổi 40 bị loại");
  const heldAllowed = api.createWorld("offline-allowed", { hold: true });
  const waitingAllowed = api.load(heldAllowed);
  heldAllowed.tick(14);
  heldAllowed.gate.release();
  check((await waitingAllowed).stale === true, "Sau chờ, tuổi 39 còn được dự phòng");
  const heldExpired = api.createWorld("offline-allowed", { hold: true });
  const waitingExpired = api.load(heldExpired);
  heldExpired.tick(15);
  heldExpired.gate.release();
  const expiredAfterWait = await waitingExpired;
  check(expiredAfterWait.code === "UNAVAILABLE", "Tính lại tuổi 40 sau khi chờ nguồn");
  check(expiredAfterWait.data === null && heldExpired.inspect().memory === null,
    "Không công bố hoặc trẻ hóa ứng viên quá hạn khi đang chờ");
  const bad = await api.load(api.createWorld("bad-payload"));
  check(bad.code === "BAD_RESPONSE", "Sai hợp đồng không phải offline");
  const readFail = await api.load(api.createWorld("read-fail"));
  check(readFail.warnings.includes("SHELF_READ_FAILED"), "Giữ lỗi đọc kệ");
  const failedWorld = api.createWorld("write-fail");
  const failedWrite = await api.load(failedWorld);
  check(failedWrite.ok && failedWrite.manualSaved === false, "Hiện được, chưa lưu kệ");
  check(failedWrite.warnings.includes("SHELF_WRITE_FAILED"), "Giữ lỗi ghi kệ");
  check(failedWorld.inspect().shelf === null, "Lỗi ghi không tạo slot giả");
  const transient = api.createWorld("transient");
  await api.load(transient);
  const t = transient.inspect();
  check(t.memory === null, "Transient không giữ DTO RAM");
  check(t.shelf === null && t.counts.shelfWrites === 0, "Transient không thử ghi kệ");
  const boundary = api.createWorld("manual");
  boundary.tick(15);
  check((await api.load(boundary)).from === "source-body", "Tuổi 20 không fresh");
  const controller = api.createController();
  controller.choose("empty", { hold: true });
  const pending = controller.read();
  check(controller.snapshot().state === "loading", "Có điểm chờ quan sát được");
  check((await controller.read()).ignored === true, "Single-flight trong một world");
  controller.choose("memory");
  check((await pending).abandoned === true, "Không công bố kết quả generation cũ");
  check(controller.snapshot().world.id === "memory", "World mới vẫn được giữ");
  const current = await controller.read();
  check(current.from === "memory", "World mới đọc độc lập");
  controller.dispose();
  check((await controller.read()).ignored === true, "Dispose chặn lượt mới");
  return { assertions, scenarios: matrix.length, status: "PASS" };
}
// Trong bản sao lab: await publishedCacheSuite(cacheLayerLesson)
```

### 7.1. Test nói được điều gì?

Các assertion kiểm các bất biến **của chương trình đã xuất bản**: short-circuit, biên thời gian, nhãn stale, tách lỗi ghi, không nhận sai shape và quyền cập nhật view. Test adapter hay shim không thể biến những bất biến đó thành xác nhận hỗ trợ Cache API trên browser nào đó.

Một test kết thúc ở `ok === true` sẽ bỏ lỡ ca `write-fail`. Một test chỉ kiểm title sẽ bỏ lỡ việc bản cũ bị trẻ hóa. Một test chỉ kiểm route sẽ bỏ lỡ sai version. Vì vậy, nhóm assertion nên xét cả đầu ra và hệ quả trên các vùng mà ứng dụng sở hữu.

### 7.2. Ma trận bằng chứng cần giữ riêng

| Điều muốn nói | Bằng chứng trong lab | Điều chưa được chứng minh |
| --- | --- | --- |
| Logic strict/dự phòng đúng hợp đồng | Route, nhãn stale và biên 20/40 | Hành vi mạng ngoại tuyến thật |
| UI không nhận kết quả cũ | Generation và world mới | Hủy I/O native đã bắt đầu |
| Có lỗi ghi nhưng vẫn có DTO | `manualSaved: false`, cảnh báo và dữ liệu | Giới hạn quota thực tế |
| Bản sao trả về không sửa slot ngoài ý muốn | Snapshot copy của fixture | Clone/stream của Response native |
| Cổng mô hình phân biệt hit/xác nhận/body mới | Trace và counter riêng | HTTP cache engine hoặc trao đổi 304 thật |
| Tháo trang không nhận view mới | Dispose và tháo listener của mount | Keyboard, screen reader và rendering thật |

Không đo thời gian chạy rồi đưa ra con số tiết kiệm mạng hoặc hiệu năng. Một catalog ba nhãn không đại diện cho tài nguyên thực tế. Những con số trong inspector chỉ giúp bạn kiểm đường điều khiển.

### 7.3. Bằng chứng Phase 1 trước hiệu chỉnh

Trước lượt hiệu chỉnh Phase 2, kiểm tra Phase 1 trích script lõi từ Markdown đã lưu và chạy trong Node v24.24.0 với bẫy truy cập các API mạng/kho native. Bộ công bố lúc đó đạt **58 assertions trên 12 ca**. Có thêm **141 assertions logic/biên** về shape, tuổi, route, snapshot copy, giới hạn trace, owner và dispose; **84 assertions DOM/event-shim** kiểm render, các nút, chọn lại ca, thả nguồn và gỡ listener. Cả năm lời giải thực thi qua; tám đơn vị JavaScript/script compile qua. Số lần chạm bẫy mạng/kho native là **0**.

Đây là kiểm tra JavaScript và shim có kiểm soát, không phải kiểm thử end-to-end trong browser. **CacheStorage, HTTP cache, service worker, mạng/CORS, quota/persistence, rendering/CSS engine, keyboard và assistive technology: NOT_TESTED.** Không có kết quả đo thời gian hay băng thông. Đối chiếu tài liệu chuẩn và kết quả của fixture được ghi thành hai loại bằng chứng riêng.

### 7.4. Kiểm duyệt độc lập Phase 2 và hồi quy sau chờ

Một kiểm tra độc lập giữ nguồn ở ca offline rồi tăng đồng hồ RAM từ 25 tới 40 trước khi thả cổng. Bản trước dùng tuổi chụp lúc bắt đầu nên vẫn trả dự phòng, dù ứng viên đã chạm ngưỡng loại. Bản cuối tính lại tuổi khi quyết định fallback; tuổi 39 còn được dùng, tuổi 40 trả UNAVAILABLE với data null. Đây là sửa hợp đồng core public, không phải lỗi HTTP cache hoặc kết quả kiểm thử trình duyệt. UI vốn khóa nút tăng nhịp trong lúc loading, nên ca hồi quy gọi trực tiếp core với cổng chờ có kiểm soát.

Từ chính Markdown cuối trong Node v24.24.0, bộ công bố đạt **61 assertions trên 12 ca**; kiểm tra độc lập có **185 assertions logic/biên** và **166 assertions DOM/event-shim**. Cả năm lời giải chạy qua; tám đơn vị JavaScript/script compile qua. Khi thay điều kiện mới bằng cách chụp tuổi cũ trong RAM, bộ công bố phát hiện sai ở ca sau chờ. Không sửa mã trên đĩa để chạy mutation này. Mọi bẫy mạng/kho native đều có số lần truy cập **0**.

Đối chiếu riêng RFC 9111 về freshness/validation và hai chỉ thị no-cache/no-store, W3C Service Workers về kho do script quản lý, WHATWG Fetch về cache mode và WHATWG Storage về phạm vi lưu trữ. Các đối chiếu đó không chứng nhận mô hình HTTP của lab tương đương engine. **Native CacheStorage/HTTP cache/service worker/network/CORS/quota/persistence/rendering/CSS/keyboard/AT vẫn NOT_TESTED.**

## 8. Áp dụng ý tưởng mà không bê nguyên mô hình

### 8.1. Viết bảng trách nhiệm trước khi thay cổng

Với một màn hình thật, hãy ghi ít nhất:

- Dữ liệu có được phép giữ không, ở mức chi tiết nào và cho mục đích nào?
- Khóa phải phân biệt những biến thể nội dung nào?
- Ai xác nhận schema và ai quyết định được dùng khi cũ?
- UI cần phân biệt dữ liệu hiện được với dữ liệu đã được giữ thành công thế nào?
- Khi kho mất, đường nào còn hoạt động và nhãn nào thay đổi?
- Lượt cũ mất quyền cập nhật ở đâu, còn thao tác đã gửi đi có giới hạn gì?

Các câu hỏi là bài tập thiết kế của chính bạn. Không có câu trả lời chung rằng “cứ cho vào Cache API là xong”. Một cache không phải nguồn dữ liệu gốc; nó là một bản sao có điều kiện sử dụng.

### 8.2. Khi hai tầng cùng giữ một nội dung

Giả sử ứng dụng giữ DTO, đồng thời một tầng dưới giữ response của cùng tài nguyên. Thay một bản không tự thay bản kia. Với lab, tạo lại ca xóa mọi vùng RAM do lab sở hữu nên rất dễ nhìn. Trong hệ thống thực, hai tầng có thể có thời điểm và quyền quản lý khác nhau.

Hãy dùng tên riêng trong chẩn đoán: “DTO RAM của lượt”, “response được app giữ”, “kết quả của cổng tải”. Nếu hệ thống không biết response đến từ HTTP cache hay mạng, hãy nói “cổng tải trả về” thay vì đoán. Không tạo trường `fromNetwork: true` chỉ vì vừa gọi một hàm tải.

Khi cần thông tin nguồn gốc chính xác, phải chọn cơ chế quan sát phù hợp rồi kiểm tra giới hạn của nó. Bài không đưa ra thủ thuật suy nguồn từ tốc độ, body hoặc một header tình cờ có mặt.

### 8.3. Cache miss phải là một đường được thiết kế

Chọn `empty` là cách lab hỏi: nếu mọi bản do app hy vọng đều vắng, còn gì xảy ra? Không có exception do `undefined.body`, không có nút tải vô hạn và không giả vờ đã lấy bản mới khi nguồn không sẵn sàng.

Trong UI thật, hãy để trạng thái không có nội dung có một thông điệp rõ và một hành động hợp lý trong quyền của người dùng. Không retry vô hạn, không tự xóa dữ liệu để “chữa” một lỗi đọc và không dùng failure của cache để thu thập thêm thông tin không cần thiết.

### 8.4. Cache không thay backup

Kệ RAM của demo biến mất khi trang không còn world đó. Đối với API lưu trữ trên nền tảng, việc có thể lưu cũng không biến một bản cache thành bản sao lưu độc lập. Kiến trúc storage còn có quota, trạng thái sẵn có và chính sách giữ dữ liệu. [WHATWG Storage Standard](https://storage.spec.whatwg.org/)

Trong case này, không có yêu cầu bảo toàn nội dung do người dùng tạo: tất cả là danh mục tổng hợp có nguồn tái tạo. Đó là một lý do cache hợp với vai trò minh họa. Nếu dữ liệu là công sức không thể tái tạo, câu hỏi nguồn gốc và đường phục hồi phải được giải quyết trước khi chọn cơ chế cache.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa theo hợp đồng bài |
| --- | --- | --- |
| Gọi Fetch xong là ghi “mới từ mạng” | Nhầm lời gọi với tuyến thực tế bên dưới | Ghi “cổng tải trả về” nếu không có bằng chứng khác |
| Có mục ở kệ là phục vụ ngay | Gộp tra cứu và điều kiện chấp nhận | Kiểm shape, tuổi và chính sách trước khi dựng DTO |
| Bản cũ thành RAM mới sau fallback | Thay timestamp gốc bằng thời điểm đọc | Không memo hóa fallback theo entry fresh; giữ nhãn stale |
| Lỗi ghi kệ làm mất DTO hợp lệ | Một kết quả chung che hai trách nhiệm | Tách dữ liệu hiển thị và `manualSaved` |
| Lỗi đọc kệ được kể là “kệ trống” | `catch` xóa khác biệt giữa missing và inaccessible | Giữ cảnh báo và chọn đường lấy khác có chủ đích |
| Sai schema được kể là offline | `catch` rộng nuốt lỗi hợp đồng | Trả `BAD_RESPONSE`; chỉ fallback theo loại lỗi được phép |
| Tuổi đúng 20 vẫn fresh | Không định nghĩa quy tắc biên | Dùng `< 20`, có test tại 19 và 20 |
| Offline đồng nghĩa dùng mọi bản cũ | Không có giới hạn hoặc nhãn | Thêm điều kiện `< 40`, policy và stale rõ |
| Một boolean `cached` cho mọi tầng | Đánh mất vai trò và nguồn gốc | Ghi route của mô hình; không khẳng định route browser |
| Chọn ca mới rồi nhận title cũ | Kết quả async không có owner | Generation guard và world riêng trong demo |
| Test model xanh được báo thành browser PASS | Đồng nhất công cụ giả với môi trường thật | Ghi đúng Node/shim; native để NOT_TESTED |
| Reset tính năng xóa cả kho không liên quan | Không xác định phạm vi sở hữu | Lab chỉ thay world riêng; thiết kế thật phải dọn đúng phạm vi |

## Bài thực hành

Các bài dưới đây độc lập, chỉ dùng fixture RAM của trang. Không thay cổng bằng API native, không dùng dữ liệu website thật, không thêm yêu cầu mạng hoặc tăng dữ liệu để đo quota. Làm đề trước khi mở lời giải.

### Bài 1. Viết hồ sơ đường đi, không chỉ kiểm title

Viết `routeReport(api)` chạy riêng ba ca `memory`, `strict-stale`, `changed`. Với mỗi ca, trả về `from`, version và số lần hỏi nguồn RAM. Dự đoán tại sao hai ca đầu cùng có số lần hỏi nguồn bằng 0 nhưng không có cùng route.

<details>
<summary>Mở lời giải Bài 1</summary>

```javascript
async function routeReport(api) {
  const rows = [];
  for (const id of ["memory", "strict-stale", "changed"]) {
    const world = api.createWorld(id);
    const r = await api.load(world);
    rows.push({ id, from: r.from, version: r.data.version,
      sourceReads: world.inspect().counts.sourceReads });
  }
  if (rows.map(r => r.from).join(",") !== "memory,http-hit,source-body")
    throw new Error("Sai route");
  if (rows.map(r => r.version).join(",") !== "1,2,2")
    throw new Error("Sai version");
  if (rows.map(r => r.sourceReads).join(",") !== "0,0,1")
    throw new Error("Sai số lần hỏi fixture");
  return rows;
}
```

Memory kết thúc trước kệ. `strict-stale` không chấp nhận version 1 của kệ, nhưng cổng mô hình đã có version 2. Không hỏi nguồn là một đặc điểm chung, không phải bằng chứng cùng nơi giữ bản sao.

</details>

### Bài 2. Kiểm đúng biên dự phòng

Viết `fallbackBoundary(api)` cho ba world mới `offline-allowed`: một ở tuổi 25, một tăng 14 nhịp và một tăng 15 nhịp. Trả về code và stale. Kiểm thêm DTO RAM vẫn trống sau hai thành công dự phòng.

<details>
<summary>Mở lời giải Bài 2</summary>

```javascript
async function fallbackBoundary(api) {
  const result = [];
  for (const extra of [0, 14, 15]) {
    const world = api.createWorld("offline-allowed");
    world.tick(extra);
    const r = await api.load(world);
    if (world.inspect().memory !== null) throw new Error("Đã trẻ hóa fallback");
    result.push({ code: r.code, stale: r.stale });
  }
  if (result.map(r => r.code).join(",") !== "READY,READY,UNAVAILABLE")
    throw new Error("Sai biên 40");
  if (result.map(r => r.stale).join(",") !== "true,true,false")
    throw new Error("Sai nhãn stale");
  return result;
}
```

Tuổi 39 còn thuộc quyền dự phòng, tuổi 40 không còn. `stale: false` ở kết quả thất bại không có nghĩa có dữ liệu fresh; phải đọc cùng `ok` và `data`. Shape kết quả đã tránh đưa DTO vào nhánh không có dữ liệu chấp nhận được.

</details>

### Bài 3. Có thể hiện nhưng chưa giữ được

Viết `writeFailureReport(api)` chạy `write-fail`. Chứng minh có DTO version 2, `manualSaved` là false, kệ vẫn trống, nhưng lần đọc thứ hai trong cùng nhịp có thể dùng RAM. Giải thích vì sao lần thứ hai không chứng nhận kệ đã được sửa.

<details>
<summary>Mở lời giải Bài 3</summary>

```javascript
async function writeFailureReport(api) {
  const world = api.createWorld("write-fail");
  const first = await api.load(world);
  if (!first.ok || first.data.version !== 2 || first.manualSaved !== false)
    throw new Error("Không tách dữ liệu với kết quả ghi");
  if (world.inspect().shelf !== null) throw new Error("Kệ không được có dữ liệu giả");
  const second = await api.load(world);
  if (second.from !== "memory") throw new Error("Không dùng DTO RAM hợp lệ");
  if (world.inspect().counts.shelfWrites !== 1) throw new Error("Đã thử ghi lại ngầm");
  return { first, second };
}
```

Lần hai có `manualSaved: null`: không thử thao tác ghi kệ trong lượt đó. Null không phải true và cũng không phải một lần ghi mới thất bại. Nếu UI cần giữ lịch sử lỗi, nó phải quản lý lịch sử riêng thay vì suy diễn từ kết quả mới nhất.

</details>

### Bài 4. Chọn lại khi nguồn chưa trả về

Viết `abandonedRun(api)` tạo controller, chọn `empty` với `hold: true`, bắt đầu đọc rồi chọn `manual`. Đợi lượt cũ và đọc lượt mới. Chứng minh lượt cũ bị bỏ, còn view mới có route `manual-fresh`, version 1.

<details>
<summary>Mở lời giải Bài 4</summary>

```javascript
async function abandonedRun(api) {
  const controller = api.createController();
  controller.choose("empty", { hold: true });
  const old = controller.read();
  if (controller.snapshot().state !== "loading") throw new Error("Thiếu điểm chờ");
  controller.choose("manual");
  if (!(await old).abandoned) throw new Error("Lượt cũ còn quyền công bố");
  const current = await controller.read();
  if (current.from !== "manual-fresh" || current.data.version !== 1)
    throw new Error("Lượt mới bị ảnh hưởng");
  if (controller.snapshot().world.id !== "manual") throw new Error("Sai world");
  controller.dispose();
  return current;
}
```

Không cần sleep hoặc đo tốc độ máy để tái hiện. Cổng thủ công cho một điểm dừng xác định. Kết luận chỉ là controller và world RAM thực hiện đúng hợp đồng; không có I/O native nào bị hủy trong phép thử.

</details>

### Bài 5. Tách missing, unavailable và bad response

Viết `threeOutcomes(api)` chạy mới `empty`, `offline-strict`, `bad-payload`. Trả `ok`, `code` và có hay không DTO. Không dùng một chuỗi “không có cache” cho cả ba. Chỉ ra ca nào thành công dù ban đầu không có bản sao.

<details>
<summary>Mở lời giải Bài 5</summary>

```javascript
async function threeOutcomes(api) {
  const rows = [];
  for (const id of ["empty", "offline-strict", "bad-payload"]) {
    const r = await api.load(api.createWorld(id));
    rows.push({ id, ok: r.ok, code: r.code, hasData: r.data !== null });
  }
  if (rows.map(r => r.code).join(",") !== "READY,UNAVAILABLE,BAD_RESPONSE")
    throw new Error("Đã gộp các đường khác nhau");
  if (rows.map(r => r.hasData).join(",") !== "true,false,false")
    throw new Error("Sai quyền dùng DTO");
  return rows;
}
```

Missing ở một tầng là tín hiệu để tiếp tục một đường đã thiết kế. Unavailable là kết quả không có nguồn và không có quyền dùng ứng viên. Bad response là từ chối hợp đồng của một giá trị đã nhận. Ba trường hợp cần cách giải thích khác nhau ngay cả khi hai trường hợp cuối cùng cùng không hiện danh mục.

</details>

## Câu hỏi tự kiểm tra

1. Một lời gọi `fetch` trả về nhanh đã đủ để kết luận response đến từ Cache API chưa?
2. Vì sao một mục còn nằm trên kệ vẫn có thể bị loader strict từ chối?
3. Tại sao `manualSaved: null` khác `manualSaved: false`?
4. Khi nguồn trả DTO sai, vì sao lab không dùng bản cũ dù policy là `offline-allowed`?
5. Điều gì sẽ sai nếu fallback được đưa vào RAM với timestamp hiện tại và không giữ nhãn stale?
6. Test Node với mô hình HTTP và 12 fixture đã chứng minh gì về CacheStorage hay HTTP cache của browser?

<details>
<summary>Mở đáp án tự kiểm tra và giải thích</summary>

1. **Chưa.** Tốc độ và tên hàm không cho biết tuyến bên dưới. Cần dùng cách gọi đúng mức quan sát, không đoán lớp lưu dữ liệu.
2. **Sự tồn tại khác quyền dùng.** Lab xét tuổi và hợp đồng dữ liệu; một mục tuổi 25 vẫn ở kệ nhưng đã qua ngưỡng dùng trực tiếp 20.
3. **Null là không có thao tác ghi kệ cần báo trong đường đó; false là đã thử và thất bại.** Hai giá trị giúp UI không biến “không thử” thành “đã lưu”.
4. **Chính sách dự phòng được định nghĩa cho một loại lỗi cụ thể.** `BAD_RESPONSE` không phải bằng chứng nguồn không sẵn sàng; lab không âm thầm nới hợp đồng.
5. **Nó trẻ hóa thông tin.** Lượt kế tiếp có thể trả đường RAM không stale dù chưa có xác nhận mới nào. Timestamp và nhãn không còn kể đúng nguồn gốc.
6. **Chỉ chứng minh các bất biến đã test của mã mô phỏng.** Không có native CacheStorage, HTTP engine, trao đổi mạng hoặc điều kiện ngoại tuyến thật trong phép thử.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi rõ ba vai trò, không dùng “cache” để che một trách nhiệm chưa có chủ.
- [ ] Phân biệt dữ liệu nguồn, response giữ lại và DTO mà view được phép dùng.
- [ ] Có lý do dữ liệu được phép giữ, không có thông tin cá nhân hoặc bí mật trong fixture.
- [ ] Ghi rõ ý nghĩa khóa, biến thể và vòng đời trong thiết kế, không mặc định mọi URL hoặc mọi view dùng chung.
- [ ] Tách cache miss, lỗi đọc kho, dữ liệu không hợp đồng và lỗi nguồn.
- [ ] Định nghĩa điều kiện thời gian bằng đơn vị, toán tử và test tại đúng biên.
- [ ] Không biến bản cũ dự phòng thành snapshot mới mà mất metadata nguồn gốc.
- [ ] Chỉ báo đã giữ thành công sau kết quả thao tác tương ứng; tách khỏi quyền hiện dữ liệu.
- [ ] Có đường hoạt động khi mọi bản cache vắng; không retry hoặc dọn rộng ngầm.
- [ ] Kết quả async phải còn owner trước khi công bố vào view hiện tại.
- [ ] Báo đúng giới hạn Node/mock/shim, không ghi browser, mạng, keyboard hoặc AT PASS khi chưa chạy.
- [ ] Không coi cache là backup và không coi có API là lời hứa dữ liệu sẽ luôn còn.

## Tổng kết

Câu hỏi hữu ích nhất không phải “có cache chưa?”, mà là **bản sao nào, ai quản lý, được dùng trong điều kiện nào và bằng chứng nào cho kết luận đang hiện**. HTTP cache, Cache API và DTO cache có thể cùng tồn tại, nhưng một kết quả của tầng này không tự hoàn thành trách nhiệm của tầng kia.

Lab giữ dữ liệu nhỏ để lộ các điểm quyết định: RAM có thể bỏ qua các tầng khác; kệ có thể còn dữ liệu mà app không dùng; nguồn có thể trả bản hợp lệ nhưng kệ không ghi được; bản cũ có thể hữu ích nếu được phép và được gọi đúng tên. Khi những câu chuyện đó đã rõ, việc tích hợp API thật mới có một hợp đồng để kiểm chứng.

## Tài liệu tham khảo

Các nguồn chính thức được đối chiếu ngày **17/12/2026**. Fixture, ngưỡng nhịp, DTO, cờ `retain`, controller và test là thiết kế giảng dạy của bài, không phải bản sao thuật toán tiêu chuẩn. Living Standard và Editor’s Draft có thể thay đổi.

1. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): thuật ngữ và trách nhiệm của HTTP cache; freshness, validation và chỉ thị cache.
2. [W3C Service Workers — Caches](https://w3c.github.io/ServiceWorker/#caches): phân biệt kho do script quản lý với HTTP cache và vòng đời mục.
3. [W3C Service Workers — Cache interface](https://w3c.github.io/ServiceWorker/#cache-interface): điểm bắt đầu để đọc hợp đồng `match`, `put` và các thao tác liên quan trước khi tích hợp native.
4. [WHATWG Fetch — Request cache mode](https://fetch.spec.whatwg.org/#concept-request-cache-mode): phạm vi của lựa chọn cache trong Fetch.
5. [WHATWG Fetch — HTTP-network-or-cache fetch](https://fetch.spec.whatwg.org/#http-network-or-cache-fetch): đối chiếu tại sao cổng tải tài nguyên không nên bị đánh đồng với trao đổi mạng mới.
6. [WHATWG Storage Standard](https://storage.spec.whatwg.org/): nền tảng sẵn có, quota và quản lý dữ liệu lưu trữ; không xem một cache như một backup độc lập.
