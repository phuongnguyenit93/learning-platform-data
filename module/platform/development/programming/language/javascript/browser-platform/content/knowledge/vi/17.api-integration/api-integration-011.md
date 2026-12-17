# Bộ nhớ đệm dữ liệu, thời hạn dữ liệu và yêu cầu đồng thời trùng nhau

> **Trọng tâm bài học:** Tái sử dụng dữ liệu còn hạn và gộp công việc đang chạy theo đúng định danh mà không để dữ liệu cũ quay lại sau vô hiệu hóa. **Nguyên tắc cốt lõi:** Tách cache kết quả, bảng in-flight, generation và quyền render; chỉ chia sẻ mô hình đã kiểm tra, rồi dọn đúng bản ghi sau mọi kết quả.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt cache dữ liệu ứng dụng, HTTP cache, Cache API và bảng công việc đang chạy bằng giá trị mỗi lớp đang giữ.
- Tính đúng biên TTL cố định và đối chiếu thứ tự LRU mà không làm mới thời hạn khi cache hit.
- Thiết kế định danh và vòng đời instance cho ba bộ lọc công khai, không trộn dữ liệu khác ngữ cảnh.
- Kiểm chứng single-flight bằng số lần gọi nguồn, mô hình nhận được và nhãn load/join/cache, thay vì so sánh hai Promise ngoài API.
- Xử lý rejection, lỗi schema và lỗi đồng bộ để công việc được dọn, slot được trả và lần đọc sau có thể phục hồi.
- Chứng minh generation cũ không điền lại cache và cleanup cũ không xóa record mới ở cả hai thứ tự hoàn tất.

Hai khối giao diện cùng đọc một danh mục khi trang vừa mở. Nếu mỗi khối tự tải, trang thực hiện hai lần cùng một công việc. Nếu chỉ lưu kết quả cuối, hai lượt bắt đầu trước khi kết quả tồn tại vẫn trùng nhau. Nếu lưu Promise thất bại mãi mãi, nút thử lại chỉ nhận lại lỗi cũ.

Bài này xây dựng một lớp dữ liệu nhỏ cho JavaScript trong trình duyệt: tái sử dụng kết quả còn hạn, gộp công việc đang chạy và không để công việc cũ điền lại cache sau khi dữ liệu đã bị vô hiệu hóa. Giao diện chỉ nhận mô hình đã kiểm tra, không nhận một body phản hồi dùng chung.

Phòng thực hành hoàn toàn ngoại tuyến. “Nguồn” là một hàm JavaScript trả danh mục hư cấu sau một timer, không phải API thật. Không có `fetch()`, tài khoản, cookie, lưu trữ bền vững hay địa chỉ đích có thể nhập.

## 1. Ba thứ dễ bị gọi chung là cache

| Lớp | Đang giữ gì? | Ai quyết định dùng lại? | Trong bài |
| --- | --- | --- | --- |
| HTTP cache | Biểu diễn HTTP cùng metadata | Thuật toán nền tảng và hợp đồng HTTP | Không mô phỏng |
| Cache API | Các cặp Request/Response do ứng dụng quản lý | Mã sử dụng Cache API | Không sử dụng |
| Cache dữ liệu ứng dụng | Mô hình JavaScript đã parse và kiểm tra | Hợp đồng của lớp dữ liệu | Có |
| Bảng công việc đang chạy | Promise của một lần đọc chưa hoàn tất | Quy tắc gộp theo khóa | Có, tách khỏi cache kết quả |

`Request.cache` không tự đặt TTL cho một `Map` của ứng dụng. Ngược lại, xóa `Map` không xóa HTTP cache. Khi nối một adapter thật vào một sản phẩm, hai lớp có thể cùng hoạt động; cần đo và giải thích riêng. Đặc tả [WHATWG Fetch: cache mode](https://fetch.spec.whatwg.org/#concept-request-cache-mode) là nguồn tra lớp HTTP, không phải đặc tả cho bộ nhớ đệm dữ liệu tự viết.

Ta đặt tên rõ:

- `cache` giữ kết quả thành công đã kiểm tra.
- `inflight` giữ công việc đang chạy của generation hiện tại.
- `generation` đánh dấu lần vô hiệu hóa của mỗi khóa.
- `active` đếm mọi công việc chưa kết thúc, kể cả công việc cũ không còn nằm trong `inflight`.

Một lỗi có thể được chia sẻ cho hai người đang chờ cùng một công việc, nhưng không được lưu làm kết quả thành công cho lần đọc sau.

### Kiến thức cần có

Bạn cần đọc được `Promise`, `async/await`, `Map`, object, mảng và thao tác DOM cơ bản. Bài không yêu cầu máy chủ hoặc package bên ngoài. Các con số dung lượng, TTL và tập khóa dưới đây là lựa chọn học tập, không phải giá trị mặc định của trình duyệt.

## 2. Định danh dữ liệu trước khi đặt thời hạn

### 2.1. Khóa đại diện cho kết quả, không chỉ cho một đường dẫn

Danh mục công khai của bài có ba bộ lọc cố định:

| Khóa | Dữ liệu |
| --- | --- |
| `all` | Tất cả khóa học |
| `dom` | Khóa học DOM |
| `events` | Khóa học sự kiện |

Hai lời gọi `read("dom")` có cùng ý nghĩa. `read("dom")` và `read("events")` không được gộp. Giá trị khác ba khóa trên bị từ chối; không chuẩn hóa tùy tiện một giá trị không hiểu thành `all`.

Trong sản phẩm, những yếu tố có thể làm thay đổi biểu diễn như ngôn ngữ, bộ lọc, phiên bản schema hoặc phạm vi dữ liệu phải có chủ sở hữu rõ trong khóa hoặc trong instance cache. Không lấy toàn bộ header, token hay dữ liệu cá nhân làm chuỗi khóa để “cho chắc”.

Bài dùng một instance chỉ giữ dữ liệu công khai. Nếu một sản phẩm có dữ liệu theo tài khoản, không tái sử dụng instance này giữa những ngữ cảnh khác nhau rồi kỳ vọng TTL tự tạo sự cô lập. Thiết kế vòng đời instance và chính sách xóa dữ liệu riêng, với đúng yêu cầu riêng tư của sản phẩm.

### 2.2. Một instance là một ranh giới

Mỗi lần gọi `createDataCache()` tạo các Map độc lập. Hai instance không chia sẻ kết quả hoặc Promise, dù cùng đọc khóa `dom`.

Điều đó giúp kiểm thử, nhưng không tự bảo đảm cô lập giữa mọi tab hoặc worker. Map trong một trang không phải kho dữ liệu phân tán. Tải lại trang sẽ mất toàn bộ cache của demo.

Không lưu `Response` làm giá trị chung cho nhiều consumer rồi để mỗi bên tự gọi `json()`. Body có quyền đọc riêng; bài chia sẻ **mảng mô hình bất biến đã kiểm tra**. Với dữ liệu có object lồng sâu hơn, cần xác định cách sao chép hoặc bất biến ở độ sâu tương ứng, không suy `Object.freeze` là “đóng băng sâu” mọi cấu trúc.

## 3. TTL trả lời câu hỏi nào?

TTL là thời lượng mà ứng dụng **cho phép tái sử dụng** một kết quả, không phải chứng nhận nguồn không thay đổi.

Giả sử thời điểm chấp nhận dữ liệu là 1.200 ms và TTL là 3.000 ms:

```text
storedAt = 1200
expiresAt = 4200

now = 4199  -> còn hạn
now = 4200  -> hết hạn
now = 4201  -> hết hạn
```

Bài dùng điều kiện chặt `now < expiresAt`. TTL bắt đầu sau khi nguồn trả xong và mô hình qua kiểm tra, không bắt đầu lúc bấm nút. Một công việc mất 700 ms không làm mất trước 700 ms trong khoảng tái sử dụng đã công bố.

### 3.1. Không cần timer cho từng mục cache

Mỗi lần đọc hoặc xem chẩn đoán, cache quét tối đa hai mục để loại những mục hết hạn. Đây là hết hạn lười: mục có thể còn chiếm chỗ tới lần truy cập kế tiếp nhưng **không được trả như kết quả còn hạn** sau mốc hết hạn.

Nếu không còn thao tác nào, bài không chạy tác vụ nền chỉ để xóa một object nhỏ. Chính sách này phù hợp vì:

- Tối đa hai mục cache.
- Mỗi mục tối đa bốn hàng nhỏ.
- Toàn bộ instance nằm trong bộ nhớ của trang.
- Không giữ dữ liệu nhạy cảm.

TTL và giới hạn dung lượng là hai chính sách khác nhau. TTL 3 giây không ngăn một hệ thống nhận vô hạn khóa trong một giây. Vì vậy bài vừa giới hạn tập khóa, vừa giới hạn số mục.

### 3.2. Đồng hồ đo khoảng thời gian

Demo dùng `performance.now()` trong cùng vòng đời trang. Đồng hồ này dành cho khoảng thời gian, không phải ngày giờ lịch. Không lưu `expiresAt` của nó xuống ổ đĩa hoặc chuyển sang một trang khác rồi so sánh như Unix timestamp.

Trong test, ta tiêm hàm `now` để kiểm tra đúng biên mà không phải chờ 3 giây thật. Hàm này phải trả số hữu hạn không âm và không lùi. Cách dùng đồng hồ đơn điệu được đối chiếu với [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/#dom-performance-now); hành vi khi hệ điều hành ngủ và lịch timer thực vẫn cần kiểm thử riêng nếu sản phẩm phụ thuộc.

## 4. Gộp công việc đang chạy không giống lưu kết quả

Đường đọc cơ bản:

1. Kiểm tra khóa và bỏ mục hết hạn.
2. Nếu có kết quả còn hạn, trả nó.
3. Nếu chưa có kết quả nhưng khóa đang có một công việc hiện hành, chờ công việc ấy.
4. Nếu chưa có cả hai, khởi tạo một công việc.
5. Khi thành công và generation còn đúng, lưu mô hình.
6. Khi kết thúc, dù thành công hay thất bại, dọn bản ghi công việc tương ứng.

Bản ghi phải được đưa vào `inflight` **trước** khi gọi hàm nguồn. Demo xếp việc gọi nguồn trong một microtask. Hai lời gọi `read("dom")` liên tiếp trong cùng lượt JavaScript nhìn thấy một bản ghi và chỉ gọi nguồn một lần.

Không đánh giá coalescing bằng `promiseA === promiseB` ở bề mặt API. Mỗi consumer có một lớp kết quả riêng ghi nhãn `load` hoặc `join`. Điều cần chứng minh là **một lần gọi nguồn**, cùng kết quả miền và đúng vòng đời cleanup.

| Nhãn trong demo | Ý nghĩa |
| --- | --- |
| `load` | Lời gọi tạo công việc mới |
| `join` | Lời gọi tham gia công việc hiện hành |
| `cache` | Lời gọi dùng kết quả còn hạn |

Đây là nhãn do ứng dụng tạo. `load` không có nghĩa đã đi Internet; `cache` không chứng minh HTTP cache hit.

### Sơ đồ quyền đọc và vòng đời công việc

Sơ đồ mô tả lớp cache dữ liệu trong bài, không phải thuật toán HTTP cache. Nhánh `finally` của công việc nguồn hoàn tất trước khi lớp kết quả riêng của mỗi caller đánh giá `current`.

```mermaid
flowchart TD
  A["read với khóa công khai"] --> B{"Khóa và đồng hồ hợp lệ?"}
  B -->|Không| C["Trả Promise rejected; không gọi nguồn"]
  B -->|Có| D["Loại các mục hết hạn"]
  D --> E{"Có kết quả còn hạn?"}
  E -->|Có| F["Đưa mục về cuối LRU; giữ TTL; nhãn cache"]
  E -->|Không| G{"Có record in-flight hiện hành?"}
  G -->|Có| H["Tham gia record; nhãn join"]
  G -->|Không| I{"Còn slot active?"}
  I -->|Không| C
  I -->|Có| J["Tạo record theo generation; đặt vào Map; nhãn load"]
  J --> K["Gọi load trong microtask"]
  K --> L{"Nguồn fulfilled và schema hợp lệ?"}
  L -->|Không| M["Giữ lỗi cho những caller đang chờ"]
  L -->|Có| N["Tạo mô hình bất biến và packet có TTL"]
  N --> O{"Generation vẫn hiện hành?"}
  O -->|Có| P["Lưu packet; đẩy mục LRU nếu đầy"]
  O -->|Không| Q["Không ghi cache; giữ packet cho caller cũ"]
  P --> R["finally trả slot; chỉ xóa đúng record của mình"]
  Q --> R
  M --> R
  R --> S{"Công việc thành công?"}
  S -->|Không| T["Caller nhận lỗi; lần đọc sau được tạo việc mới"]
  S -->|Có| U["Mỗi caller đánh giá current và nhận packet"]
  H --> S
  F --> U
  U --> V["Panel chỉ render nếu ticket đúng và current"]
```

Mục hết TTL là cache miss, không tự khởi động một lần đọc nền. Vô hiệu hóa cũng không tự tải lại hoặc hủy nguồn; caller mới quyết định có đọc tiếp hay không.

### 4.1. Không giữ một Promise rejected làm cache kết quả

Nếu công việc thất bại, tất cả consumer đang chờ nhận lỗi. `finally` phải bỏ bản ghi đó. Lần đọc tiếp theo được phép tạo một công việc mới, không phải tự retry vô hạn.

Demo không lưu lỗi vào cache và không thực hiện negative caching. Nếu một sản phẩm muốn lưu một kết quả “không tồn tại” có chủ ý, đó phải là một kiểu dữ liệu và thời hạn riêng, không phải vô tình giữ mọi ngoại lệ.

### 4.2. Dọn đúng bản ghi, không dọn theo tên khóa một cách mù quáng

Sau khi vô hiệu hóa, một công việc mới cùng khóa có thể đã bắt đầu. `finally` của công việc cũ chỉ được xóa `inflight` khi giá trị hiện tại vẫn chính là record của nó:

```js
if (inflight.get(key) === record) {
  inflight.delete(key);
}
```

Nếu bỏ so sánh identity này, công việc cũ kết thúc có thể xóa record của công việc mới. Lời gọi thứ ba sau đó lại tạo việc trùng không cần thiết.

Cách dùng thứ tự chèn Map để quản lý LRU và phép so sánh object theo identity dựa trên JavaScript; [ECMAScript: Map Objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects) là nguồn tra hành vi Map. LRU trong bài là thuật toán ứng dụng, không phải chức năng tự có của Map.

## 5. Vô hiệu hóa trong lúc đang đọc

### 5.1. Xóa cache thôi chưa đủ

Một công việc v1 đang chạy. Người dùng đổi nguồn giả sang v2 rồi vô hiệu hóa khóa. Nếu chỉ `cache.delete(key)`, khi v1 trả về nó có thể điền lại cache.

Ta gắn một generation nguyên cho mỗi khóa:

```text
Bắt đầu v1:  generation = 0
invalidate:  generation = 1
Bắt đầu v2:  generation = 1

v1 hoàn tất: không được lưu vì 0 khác 1
v2 hoàn tất: được lưu nếu generation vẫn là 1
```

`invalidate` làm ba việc đồng bộ: tăng generation, xóa kết quả và bỏ record hiện hành ra khỏi `inflight`. Nó **không** làm Promise cũ ngừng tồn tại.

Consumer cũ vẫn nhận packet của công việc mà mình đã chờ, nhưng `current: false` cho biết kết quả không thuộc generation hiện hành ở lúc giao cho consumer. Giao diện của demo không render packet đó. Người dùng cần đọc lại nếu muốn kết quả mới.

### 5.2. Không hứa vô hiệu hóa tương đương hủy nguồn

Nguồn offline chụp phiên bản tại lúc bắt đầu và kết thúc sau một timer hữu hạn. Vô hiệu hóa không hủy timer. Vì vậy `active` đếm cả công việc cũ và mới, còn `inflight.size` chỉ đếm record có thể được consumer mới tham gia.

Ta giới hạn tối đa bốn công việc đang chạy. Khi đã đầy, một khóa chưa có công việc hiện hành bị từ chối bằng `BUSY`, không xếp hàng ngầm. Một lời gọi tham gia record hiện hành vẫn được nhận vì không tạo thêm công việc nguồn.

Chính sách này làm giới hạn rõ ràng trong phòng học, không phải bộ lập lịch đầy đủ cho sản phẩm.

### 5.3. Hủy một người chờ và hủy công việc dùng chung

Bài không truyền signal của panel A xuống công việc mà panel B cùng chờ. Nếu A rời giao diện, nó có thể bỏ quyền render; không nên dùng signal riêng của A để làm B thất bại.

Một API có thể thiết kế hủy theo từng subscriber và chỉ hủy nguồn khi không còn ai quan tâm. Nhưng khi đó phải quản lý thêm subscriber, listener và các tình huống đến/rời đồng thời. Demo không triển khai mô hình đó. Không suy việc gọi `AbortController.abort()` tự tìm và hủy mọi Promise dùng chung; [WHATWG DOM: aborting activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities) yêu cầu API tham gia cơ chế signal.

Hai panel của demo mỗi panel chỉ cho một lượt chờ, không có nút hủy. Đổi bộ lọc làm lượt đang chờ mất quyền render, nhưng nút panel chỉ mở lại khi lượt ấy đã kết thúc. Đây là giới hạn có chủ ý để không tạo vô hạn subscriber.

## 6. Ví dụ hoàn chỉnh: hai panel dùng một lớp dữ liệu

**Hành trình nghiệm thu đầu-cuối:** mở bản HTML mới, chọn DOM và bấm Đọc cả hai panel. Sau nguồn giả hoàn tất, A phải có nhãn `load`, B có nhãn `join`, cả hai hiện đúng hai khóa học DOM v1; `source.calls` và `cache.starts` đều bằng 1. Đọc A lần nữa trước TTL phải cho nhãn `cache`, không tăng calls. Sau đó vô hiệu hóa DOM, đặt Lỗi lần nguồn kế rồi Đọc cả hai: cả hai báo lỗi cố định, không còn danh mục thành công cũ và không lưu lỗi. Đọc lại sau khi lượt lỗi kết thúc phải tạo đúng một nguồn mới và phục hồi cả hai panel.

**Cách đọc phân tích thiết kế:** các mục 6.1–6.5 lần lượt giải thích ranh giới schema trước lưu, LRU không đổi TTL, active khác in-flight, thông báo không lộ dữ liệu và tuổi trên màn hình. Nhánh generation cũ, lỗi nguồn và biên hết TTL phải được đối chiếu riêng; một hành trình thành công không thay thế các ca đó.

### Hợp đồng của phòng thực hành

- Danh mục có bốn khóa học hư cấu, ba bộ lọc cố định.
- Nguồn có phiên bản 1 và 2; v2 chỉ đổi nhãn tiêu đề để dễ nhận ra.
- Mỗi lần nguồn được gọi chụp phiên bản và tùy chọn lỗi trước khi chờ 700 ms.
- “Lỗi lần nguồn kế” chỉ tác động lần gọi nguồn mới, không tác động một cache hit hay lượt join.
- Cache giữ tối đa hai mục, TTL 3.000 ms, LRU theo lần dùng kết quả thành công.
- Tối đa bốn công việc nguồn đồng thời, kể cả generation cũ.
- Danh mục được kiểm tra rồi sao chép và đóng băng tới từng hàng.
- Toàn bộ dữ liệu ở bộ nhớ; không tải xuống, gửi mạng hay ghi storage.

Tạo một tệp HTML cục bộ, chép **toàn bộ** mã dưới rồi mở. Trang dùng JavaScript cổ điển, không import. Các test nhúng dùng instance riêng và nguồn điều khiển thủ công, không thay số liệu hoặc trạng thái của hai panel.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
  <title>Cache dữ liệu ngoại tuyến</title>
  <style>
    body { font: 1rem/1.5 system-ui; max-width: 68rem; margin: 2rem auto; padding: 0 1rem; }
    button, select { font: inherit; margin: .3rem; padding: .4rem; }
    button:focus-visible, select:focus-visible { outline: 3px solid #1768ac; outline-offset: 2px; }
    .panels { display: flex; flex-wrap: wrap; gap: 1rem; }
    section { border: 1px solid #777; border-radius: .4rem; padding: 1rem; flex: 1; min-width: 15rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f4f6; padding: 1rem; }
    .hint { max-width: 65ch; }
  </style>
</head>
<body>
  <h1>Hai panel, một lớp dữ liệu</h1>
  <p class="hint">Mọi dữ kiện đều nằm trong trang. Load/join/cache là nhãn ứng dụng,
    không phải bằng chứng mạng hay HTTP cache. TTL 3 giây; tối đa 2 mục kết quả.</p>
  <label>Bộ lọc chung
    <select id="key">
      <option value="all">Tất cả</option>
      <option value="dom">DOM</option>
      <option value="events">Sự kiện</option>
    </select>
  </label>
  <label>Phiên bản nguồn giả
    <select id="version">
      <option value="1">v1</option>
      <option value="2">v2</option>
    </select>
  </label>
  <div>
    <button id="both" type="button">Đọc cả hai panel</button>
    <button id="invalidate" type="button">Vô hiệu hóa bộ lọc đang chọn</button>
    <button id="fail" type="button">Lỗi lần nguồn kế</button>
    <button id="inspect" type="button">Xem số liệu</button>
    <button id="test" type="button">Chạy tự kiểm logic</button>
  </div>
  <p id="notice" role="status" aria-live="polite">Sẵn sàng.</p>
  <div class="panels">
    <section id="panelA" aria-labelledby="titleA">
      <h2 id="titleA">Panel A</h2>
      <button id="readA" type="button">Đọc A</button>
      <p id="statusA" role="status" aria-live="polite">Chưa đọc.</p>
      <ul id="rowsA"></ul>
    </section>
    <section id="panelB" aria-labelledby="titleB">
      <h2 id="titleB">Panel B</h2>
      <button id="readB" type="button">Đọc B</button>
      <p id="statusB" role="status" aria-live="polite">Chưa đọc.</p>
      <ul id="rowsB"></ul>
    </section>
  </div>
  <h2>Số liệu tại lần xem gần nhất</h2>
  <pre id="stats"></pre>
  <h2>Kết quả tự kiểm</h2>
  <pre id="testResult">Chưa chạy. Đây là kiểm thử logic, không phải kiểm thử trình duyệt đầy đủ.</pre>
<script>
"use strict";

const KEYS = Object.freeze(["all", "dom", "events"]);

class LessonError extends Error {
  constructor(code) {
    super(code);
    this.name = "LessonError";
    this.code = code;
  }
}

function checkKey(key) {
  if (!KEYS.includes(key)) throw new LessonError("KEY");
  return key;
}

function validateRows(value) {
  if (!Array.isArray(value) || value.length > 4) {
    throw new LessonError("SCHEMA");
  }
  const ids = new Set();
  const rows = value.map(row => {
    if (!row || typeof row !== "object" || Array.isArray(row) ||
        typeof row.id !== "string" || !/^[a-z][a-z0-9-]{0,19}$/.test(row.id) ||
        ids.has(row.id) || typeof row.title !== "string" ||
        row.title.length < 1 || row.title.length > 80 ||
        !["dom", "events"].includes(row.topic)) {
      throw new LessonError("SCHEMA");
    }
    ids.add(row.id);
    return Object.freeze({ id: row.id, title: row.title, topic: row.topic });
  });
  return Object.freeze(rows);
}

function createDataCache({ load, now, ttlMs = 3000, maxEntries = 2,
                           maxActive = 4 }) {
  if (typeof load !== "function" || typeof now !== "function" ||
      !Number.isFinite(ttlMs) || ttlMs < 0 || ttlMs > 60000 ||
      !Number.isInteger(maxEntries) || maxEntries < 1 || maxEntries > 3 ||
      !Number.isInteger(maxActive) || maxActive < 1 || maxActive > 4) {
    throw new LessonError("CONFIG");
  }
  const cache = new Map();
  const inflight = new Map();
  const generation = new Map(KEYS.map(key => [key, 0]));
  let active = 0;
  let lastTime = 0;
  const counts = { starts: 0, joins: 0, hits: 0, failures: 0 };

  function time() {
    const t = now();
    if (!Number.isFinite(t) || t < lastTime) throw new LessonError("CLOCK");
    lastTime = t;
    return t;
  }

  function prune(t) {
    for (const [key, packet] of cache) {
      if (t >= packet.expiresAt) cache.delete(key);
    }
  }

  function forCaller(promise, origin, key) {
    return promise.then(packet => Object.freeze({
      ...packet,
      origin,
      current: generation.get(key) === packet.generation
    }));
  }

  function read(rawKey) {
    let key, t;
    try {
      key = checkKey(rawKey);
      t = time();
    } catch (error) {
      return Promise.reject(error);
    }
    prune(t);
    if (cache.has(key)) {
      const packet = cache.get(key);
      cache.delete(key);
      cache.set(key, packet);
      counts.hits += 1;
      return forCaller(Promise.resolve(packet), "cache", key);
    }
    if (inflight.has(key)) {
      counts.joins += 1;
      return forCaller(inflight.get(key).promise, "join", key);
    }
    if (active >= maxActive) {
      return Promise.reject(new LessonError("BUSY"));
    }

    const record = { generation: generation.get(key), promise: null };
    active += 1;
    counts.starts += 1;
    record.promise = Promise.resolve()
      .then(() => load(key))
      .then(rawRows => {
        const data = validateRows(rawRows);
        const storedAt = time();
        const packet = Object.freeze({
          key, data, storedAt,
          expiresAt: storedAt + ttlMs,
          generation: record.generation
        });
        if (generation.get(key) === record.generation) {
          prune(storedAt);
          cache.delete(key);
          cache.set(key, packet);
          while (cache.size > maxEntries) {
            cache.delete(cache.keys().next().value);
          }
        }
        return packet;
      })
      .catch(error => {
        counts.failures += 1;
        throw error;
      })
      .finally(() => {
        active -= 1;
        if (inflight.get(key) === record) inflight.delete(key);
      });
    inflight.set(key, record);
    return forCaller(record.promise, "load", key);
  }

  function invalidate(rawKey) {
    const key = checkKey(rawKey);
    generation.set(key, generation.get(key) + 1);
    cache.delete(key);
    inflight.delete(key);
  }

  function inspect() {
    const t = time();
    prune(t);
    return {
      now: Math.round(t),
      cacheKeysLeastRecentFirst: [...cache.keys()],
      remainingMs: [...cache].map(([key, p]) =>
        [key, Math.max(0, Math.ceil(p.expiresAt - t))]),
      inflightKeys: [...inflight.keys()],
      active,
      ...counts
    };
  }

  return Object.freeze({ read, invalidate, inspect });
}

function createOfflineSource() {
  let version = 1;
  let nextFails = false;
  let calls = 0;
  const sourceRows = [
    { id: "dom-01", title: "Cây DOM", topic: "dom" },
    { id: "dom-02", title: "Truy vấn phần tử", topic: "dom" },
    { id: "event-01", title: "Sự kiện chuột", topic: "events" },
    { id: "event-02", title: "Sự kiện bàn phím", topic: "events" }
  ];
  async function load(key) {
    checkKey(key);
    const snapshot = version;
    const fail = nextFails;
    nextFails = false;
    calls += 1;
    await new Promise(resolve => setTimeout(resolve, 700));
    if (fail) throw new LessonError("SOURCE");
    return sourceRows
      .filter(row => key === "all" || row.topic === key)
      .map(row => ({ ...row, title: row.title + " — v" + snapshot }));
  }
  return Object.freeze({
    load,
    setVersion(value) {
      if (![1, 2].includes(value)) throw new LessonError("CONFIG");
      version = value;
    },
    failNext() { nextFails = true; },
    inspect() { return { version, nextFails, calls }; }
  });
}

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
}

async function runCacheChecks() {
  let passed = 0;
  const assert = (condition, label) => {
    if (!condition) throw new Error("FAIL: " + label);
    passed += 1;
  };
  const sample = title => [{ id: "dom-01", title, topic: "dom" }];
  let tick = 100;
  const calls = [];
  const cache = createDataCache({
    now: () => tick,
    ttlMs: 10,
    load(key) {
      const d = deferred();
      calls.push({ key, ...d });
      return d.promise;
    }
  });

  const a = cache.read("dom");
  const b = cache.read("dom");
  await Promise.resolve();
  assert(calls.length === 1, "hai consumer, mot nguon");
  assert(cache.inspect().joins === 1, "dem join");
  tick = 105;
  const raw = sample("DOM v1");
  calls[0].resolve(raw);
  const [ra, rb] = await Promise.all([a, b]);
  assert(ra.origin === "load" && rb.origin === "join", "nhan origin");
  assert(ra.data === rb.data, "chia se mo hinh bat bien");
  assert(ra.storedAt === 105 && ra.expiresAt === 115, "TTL bat dau khi xong");
  raw[0].title = "Da sua ngoai cache";
  assert(ra.data[0].title === "DOM v1", "sao chep truoc khi chia se");
  assert(Object.isFrozen(ra.data) && Object.isFrozen(ra.data[0]), "freeze hai cap");
  tick = 114;
  assert((await cache.read("dom")).origin === "cache", "con han");
  assert(calls.length === 1, "hit khong goi nguon");
  tick = 115;
  const expired = cache.read("dom");
  await Promise.resolve();
  assert(calls.length === 2, "dung bien TTL het han");
  calls[1].resolve([]);
  assert((await expired).data.length === 0, "empty la thanh cong");
  assert((await cache.read("dom")).origin === "cache", "empty duoc cache");
  cache.invalidate("dom");
  const failed = cache.read("dom").then(
    () => "WRONG", error => error.code
  );
  const failedJoin = cache.read("dom").then(
    () => "WRONG", error => error.code
  );
  await Promise.resolve();
  calls[2].reject(new LessonError("SOURCE"));
  assert(await failed === "SOURCE", "loi den caller dau");
  assert(await failedJoin === "SOURCE", "loi den caller join");
  assert(cache.inspect().active === 0, "cleanup active khi loi");
  const retry = cache.read("dom");
  await Promise.resolve();
  assert(calls.length === 4, "lan doc sau tao viec moi");
  calls[3].resolve(sample("Thu lai"));
  await retry;

  cache.invalidate("dom");
  const old = cache.read("dom");
  await Promise.resolve();
  cache.invalidate("dom");
  const newer = cache.read("dom");
  await Promise.resolve();
  calls[4].resolve(sample("Cu"));
  assert((await old).current === false, "generation cu khong con current");
  assert(cache.inspect().inflightKeys.includes("dom"), "finally cu giu record moi");
  const joined = cache.read("dom");
  await Promise.resolve();
  assert(calls.length === 6, "doc thu ba join record moi");
  calls[5].resolve(sample("Moi"));
  const [rn, rj] = await Promise.all([newer, joined]);
  assert(rn.current && rj.origin === "join", "generation moi duoc dung");
  assert((await cache.read("dom")).data[0].title === "Moi", "cu khong lap lai cache");
  assert(cache.inspect().active === 0, "khong con viec nguon");

  let lruCalls = 0;
  const lru = createDataCache({
    now: () => 0, load: async key => {
      lruCalls += 1;
      return key === "events" ? [] : sample(key);
    }
  });
  await lru.read("dom");
  await lru.read("events");
  await lru.read("dom");
  await lru.read("all");
  assert(lru.inspect().cacheKeysLeastRecentFirst.join() === "dom,all", "LRU giu dom");
  assert(lruCalls === 3, "LRU khong tao viec khi hit");

  const limitedCalls = [];
  const limited = createDataCache({
    now: () => 0, maxActive: 1,
    load() { const d = deferred(); limitedCalls.push(d); return d.promise; }
  });
  const one = limited.read("all");
  const oneJoin = limited.read("all");
  await Promise.resolve();
  const busy = await limited.read("events").then(() => "WRONG", e => e.code);
  assert(busy === "BUSY", "gioi han active, khong xep hang");
  assert(limitedCalls.length === 1, "join khong chiem slot moi");
  limitedCalls[0].resolve([]);
  await Promise.all([one, oneJoin]);
  assert(limited.inspect().active === 0, "slot duoc tra");

  let schemaCalls = 0;
  const schema = createDataCache({
    now: () => 0,
    load: async () => { schemaCalls += 1; return [{ id: "dom-01" }]; }
  });
  const schemaError = await schema.read("all").then(() => "WRONG", e => e.code);
  assert(schemaError === "SCHEMA", "chan sai schema");
  await schema.read("all").catch(() => {});
  assert(schemaCalls === 2, "khong cache schema error");
  const keyError = await schema.read("other").then(() => "WRONG", e => e.code);
  assert(keyError === "KEY" && schemaCalls === 2, "chan key truoc nguon");

  const separate = createDataCache({ now: () => 0, load: async () => [] });
  assert(separate.inspect().cacheKeysLeastRecentFirst.length === 0, "instance doc lap");
  const zero = createDataCache({ now: () => 0, ttlMs: 0, load: async () => [] });
  await zero.read("all");
  assert((await zero.read("all")).origin === "load", "TTL0 khong tai su dung");

  return { passed, scope: "logic voi dong ho va nguon dieu khien, khong phai browser HTTP" };
}

const el = id => document.getElementById(id);
const source = createOfflineSource();
const dataCache = createDataCache({ load: source.load, now: () => performance.now() });
const panels = ["A", "B"].map(name => ({
  name, busy: false, ticket: 0,
  section: el("panel" + name),
  button: el("read" + name),
  status: el("status" + name),
  rows: el("rows" + name)
}));

function showStats() {
  el("stats").textContent = JSON.stringify({
    source: source.inspect(), cache: dataCache.inspect()
  }, null, 2);
}

function updateBothButton() {
  el("both").disabled = panels.some(panel => panel.busy);
}

function stalePanels(message) {
  for (const panel of panels) {
    panel.ticket += 1;
    panel.rows.replaceChildren();
    panel.status.textContent = panel.busy
      ? message + " Lượt đang chờ sẽ không được render."
      : message;
  }
}

async function readPanel(panel) {
  if (panel.busy) return;
  panel.busy = true;
  panel.button.disabled = true;
  panel.section.setAttribute("aria-busy", "true");
  updateBothButton();
  const mine = ++panel.ticket;
  const key = el("key").value;
  panel.rows.replaceChildren();
  panel.status.textContent = "Đang đọc " + key + "…";
  try {
    const result = await dataCache.read(key);
    if (mine !== panel.ticket) return;
    if (!result.current) {
      panel.status.textContent = "Kết quả thuộc generation cũ. Hãy đọc lại.";
      return;
    }
    const nodes = result.data.map(row => {
      const li = document.createElement("li");
      li.textContent = row.title;
      return li;
    });
    panel.rows.replaceChildren(...nodes);
    panel.status.textContent = key + ": " + result.origin +
      ", " + result.data.length + " khóa học. Còn hạn được đánh giá ở lúc đọc.";
  } catch (error) {
    if (mine !== panel.ticket) return;
    panel.status.textContent = error instanceof LessonError && error.code === "BUSY"
      ? "Đang đủ số công việc. Chờ lượt cũ kết thúc rồi bấm đọc lại."
      : "Không có dữ liệu mới. Cache không giữ lỗi này; bạn có thể đọc lại.";
  } finally {
    panel.busy = false;
    panel.button.disabled = false;
    panel.section.setAttribute("aria-busy", "false");
    updateBothButton();
    showStats();
  }
}

for (const panel of panels) {
  panel.button.addEventListener("click", () => { void readPanel(panel); });
}
el("both").addEventListener("click", () => {
  if (panels.some(panel => panel.busy)) return;
  for (const panel of panels) void readPanel(panel);
});
el("key").addEventListener("change", () => {
  stalePanels("Bộ lọc đã đổi, chưa đọc dữ liệu cho lựa chọn mới.");
  showStats();
});
el("version").addEventListener("change", () => {
  source.setVersion(Number(el("version").value));
  el("notice").textContent =
    "Nguồn giả đã đổi. Cache hiện có vẫn hợp lệ theo TTL; muốn đọc mới hãy vô hiệu hóa đúng khóa.";
  showStats();
});
el("invalidate").addEventListener("click", () => {
  const key = el("key").value;
  dataCache.invalidate(key);
  stalePanels("Đã vô hiệu hóa " + key + ".");
  showStats();
});
el("fail").addEventListener("click", () => {
  source.failNext();
  el("notice").textContent = "Đã đặt lỗi cho lần gọi nguồn mới kế tiếp, không phải cache hit.";
  showStats();
});
el("inspect").addEventListener("click", showStats);
el("test").addEventListener("click", async () => {
  el("test").disabled = true;
  try {
    el("testResult").textContent = JSON.stringify(await runCacheChecks(), null, 2);
  } catch (error) {
    el("testResult").textContent = "Tự kiểm thất bại: " + error.message;
  } finally {
    el("test").disabled = false;
  }
});
showStats();
</script>
</body>
</html>
```

### 6.1. Vì sao mô hình được kiểm tra trước khi lưu?

Nguồn luôn được xem là ranh giới dữ liệu. Một Promise fulfilled với `[{ id: "dom-01" }]` không đủ thành công theo hợp đồng. `validateRows` kiểm tra số hàng, kiểu trường, miền topic và ID trùng; chỉ sau đó mới tạo packet cache.

Mảng rỗng `[]` là kết quả hợp lệ. Một schema error không được biến thành mảng rỗng rồi lưu, vì người đọc sẽ tưởng nguồn đã xác nhận “không có khóa học”.

Validator bỏ trường không dùng và tạo các hàng mới. Do đó nguồn sửa object cũ sau khi trả không làm thay đổi mô hình đã chia sẻ. Các giá trị còn lại đều là primitive nên đóng băng mảng cùng từng hàng đủ cho cấu trúc cụ thể này.

### 6.2. Vì sao không cập nhật TTL khi hit?

`cache.delete` rồi `cache.set` đưa mục ra cuối thứ tự LRU, nhưng packet vẫn giữ `storedAt` và `expiresAt` ban đầu. Đọc liên tục không kéo dài độ tươi vô hạn.

LRU trả lời “giữ mục nào khi hết chỗ”; TTL trả lời “mục này còn được tái sử dụng không”. Đừng dùng một thao tác cập nhật độ gần đây để âm thầm biến TTL cố định thành sliding expiration.

### 6.3. Vì sao số active có thể lớn hơn inflight?

Vô hiệu hóa bỏ record để người đọc mới không join việc cũ. Công việc cũ vẫn đang giữ Promise/timer; `active` chỉ giảm trong `finally` của chính nó.

Chỉ đếm `inflight.size` sẽ bỏ sót những việc cũ đó. Demo không đặt hàng đợi; đạt giới hạn bốn việc thì trả `BUSY`. Dùng tên `BUSY` giúp giao diện hướng dẫn chờ mà không nhận định “mất mạng”.

### 6.4. Vì sao không ghi lỗi thô lên trang?

Các thông báo UI có nội dung cố định và không in toàn bộ object lỗi. Không có phản hồi máy chủ thật trong bài. Dù vậy, thói quen tách mã lỗi phục vụ điều khiển khỏi thông báo người dùng vẫn giúp tránh việc log hoặc render quá nhiều dữ liệu khi mở rộng hệ thống.

Tên khóa chẩn đoán chỉ có ba giá trị công khai. Không dùng token, dữ liệu cá nhân hoặc body làm nhãn chẩn đoán.

### 6.5. Còn hạn lúc đọc không có nghĩa còn hạn mãi trên màn hình

Panel không tự biến mất sau 3 giây. TTL được kiểm tra khi có một lần đọc, không phải lời hứa tự động làm mới giao diện. Số “remainingMs” cũng chỉ là snapshot ở lần bấm xem gần nhất.

Nếu sản phẩm cần cập nhật theo thời gian hoặc nhãn tuổi dữ liệu, hãy thiết kế thêm hành vi và lịch cập nhật rõ ràng. Đừng nói “dữ liệu luôn mới” chỉ vì có TTL.

## 7. Chạy theo các hành trình có thể đối chiếu

Các ca độc lập dưới đây nên bắt đầu bằng tải lại bản HTML, trừ khi ca nêu chuỗi thao tác tiếp nối.

| Ca | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Gộp cùng khóa | Chọn DOM, bấm Đọc cả hai panel | Một panel load, một panel join; calls tăng một, starts tăng một |
| Tái sử dụng | Khi hai panel đã xong, bấm Đọc A trước hết TTL | A báo cache; calls không tăng |
| Hết hạn | Chờ hơn 3 giây kể từ lúc kết quả hoàn tất, bấm Đọc A | A báo load; calls tăng một |
| TTL không biết nguồn đổi | Đọc DOM v1, đổi nguồn v2 rồi đọc trong TTL | Có thể vẫn nhận v1 từ cache, đúng chính sách |
| Buộc bỏ kết quả | Sau ca trên, vô hiệu hóa DOM rồi đọc | Lần mới lấy snapshot v2 |
| Chia sẻ lỗi | Vô hiệu hóa khóa, đặt Lỗi lần nguồn kế, bấm Đọc cả hai | Hai panel báo không có dữ liệu mới, chỉ một lần nguồn |
| Đọc lại sau lỗi | Bấm Đọc cả hai lần nữa khi ca lỗi đã kết thúc | Một load và một join thành công, không giữ lỗi cũ |
| Khác khóa | Đọc DOM; đổi sang Sự kiện và đọc khi panel sẵn sàng | Không dùng mảng DOM cho Sự kiện |
| LRU | Đọc DOM, Sự kiện, DOM, Tất cả, mỗi lượt chờ xong trong TTL | Cache còn DOM và all; Sự kiện bị đẩy |
| Lượt cũ | Đọc A v1, đổi nguồn v2, vô hiệu hóa, đọc B cùng khóa trước A kết thúc | A không render kết quả cũ; B có thể lấy v2 và lưu generation mới |

Thao tác thủ công chịu lịch trình của máy. Nếu chậm quá TTL ở ca LRU, một mục có thể hết hạn trước khi bị đẩy. Đó là lý do test logic dùng đồng hồ tiêm để chứng minh biên và thứ tự, thay vì dựa vào tốc độ bấm.

Đổi nguồn v2 **không** tự tăng generation của mọi khóa. Nó giả lập nguồn thay đổi ngoài tầm biết của cache. Nút vô hiệu hóa tác động đúng bộ lọc đang chọn; DOM bị vô hiệu hóa không có nghĩa all và events đều bị xóa.

Để thiết kế sản phẩm sau một thay đổi nghiệp vụ, cần xác định các khóa chịu ảnh hưởng. “Xóa một khóa” và “mọi biểu diễn liên quan đã được cập nhật” là hai cam kết khác nhau.

## 8. Kiểm thử theo ranh giới, không chỉ đếm số lần gọi

### 8.1. Bộ tự kiểm nhúng chứng minh điều gì?

`runCacheChecks()` tạo instance riêng, nguồn deferred và đồng hồ số. Nó kiểm tra:

- Hai consumer cùng khóa dùng một công việc nguồn.
- Phân biệt nhãn load/join/cache và chia sẻ mô hình bất biến.
- TTL bắt đầu ở lúc chấp nhận dữ liệu; đúng mốc hết hạn phải tải lại.
- Empty hợp lệ có thể cache; schema error thì không.
- Rejection tới tất cả consumer đang chờ và được dọn trước lần thử tiếp.
- Generation cũ không điền lại cache.
- `finally` cũ không xóa record mới.
- LRU, active limit, TTL bằng 0 và instance độc lập.

Đây không phải bộ kiểm tra HTTP. Không có một byte nào được gửi qua native transport, không có engine cache HTTP và không có phản hồi dịch vụ thật.

### 8.2. Vì sao dùng deferred?

Nếu dùng `await new Promise(r => setTimeout(r, 100))` trong mọi test, kết quả có thể phụ thuộc lịch máy. Deferred cho phép test giữ công việc cũ, bắt đầu công việc mới rồi quyết định chính xác thứ tự hoàn tất.

Thứ tự test quan trọng:

```text
start old -> invalidate -> start new
resolve old -> assert record new vẫn còn
read third -> assert join new
resolve new -> assert cache chứa new
```

Nếu chỉ test trường hợp new hoàn tất trước old, có thể bỏ sót lỗi cleanup xóa record mới lúc nó vẫn đang chạy. Cần thử cả hai thứ tự khi mở rộng kiểm thử.

### 8.3. Những phép thử còn thiếu nếu dùng thật

Bài không khẳng định đã kiểm thử native browser, HTTP cache, CORS, tải trang, bàn phím hoặc công nghệ hỗ trợ. Timer và DOM shim trong một harness chỉ chứng minh phần logic được điều khiển trong harness.

Một sản phẩm còn cần kiểm tra hành vi khi trang bị ẩn/ngủ, nguồn không bao giờ kết thúc, lỗi render, thay đổi ngữ cảnh dữ liệu, vòng đời component và giới hạn bộ nhớ phù hợp dữ liệu thực.

Nguồn demo luôn hữu hạn. `maxActive` giới hạn số công việc, không tạo timeout. Nếu thay bằng adapter khác không kết thúc, bốn slot có thể bị giữ mãi; phải thiết kế ngân sách và quyền hủy ở lớp nguồn trước khi dùng.

Không thay fixture bằng endpoint thật để “thử nhanh” bài này. Nếu cần tích hợp thật, đó là một công việc khác với quyền truy cập và hợp đồng riêng.

## Lỗi thường gặp và cách sửa

### Chỉ cache kết quả, không gộp in-flight

**Biểu hiện:** hai khối giao diện mở cùng lúc tạo hai lần đọc nguồn, dù cache sau đó hoạt động.

**Nguyên nhân:** cả hai đều nhìn cache rỗng trước khi có kết quả.

**Cách sửa:** đặt record Promise trong bảng công việc trước khi gọi nguồn; kiểm tra bảng đó sau cache miss.

### Dùng chung khóa cho hai biểu diễn khác nhau

**Biểu hiện:** panel chọn Sự kiện nhưng hiển thị hàng DOM.

**Nguyên nhân:** khóa không bao gồm bộ lọc hoặc ranh giới instance không đúng.

**Cách sửa:** định nghĩa identity từ hợp đồng dữ liệu; test khác khóa bên cạnh test cùng khóa.

### Mỗi cache hit đặt lại expiresAt

**Biểu hiện:** một mục được đọc liên tục không bao giờ hết hạn.

**Nguyên nhân:** nhầm LRU với sliding expiration.

**Cách sửa:** chỉ cập nhật thứ tự sử dụng; giữ mốc hết hạn nếu hợp đồng là TTL cố định.

### Giữ Promise rejected trong Map

**Biểu hiện:** bấm đọc lại không gọi nguồn, nhận cùng lỗi ngay.

**Nguyên nhân:** bản ghi công việc không được xóa ở nhánh thất bại.

**Cách sửa:** cleanup ở `finally` và test một lỗi theo sau bởi một lần thành công.

### Cache một Response để nhiều bên cùng đọc body

**Biểu hiện:** một consumer đọc được, consumer khác gặp body đã tiêu thụ.

**Nguyên nhân:** nhầm mô tả HTTP với mô hình dữ liệu có thể chia sẻ.

**Cách sửa:** adapter sở hữu body; parse và kiểm tra một lần rồi chia sẻ mô hình bất biến hoặc bản sao phù hợp.

### Vô hiệu hóa rồi dữ liệu cũ lại xuất hiện

**Biểu hiện:** vừa bỏ cache xong, công việc cũ điền lại kết quả.

**Nguyên nhân:** completion không kiểm generation.

**Cách sửa:** tăng generation đồng bộ và chỉ lưu packet cùng generation hiện hành.

### finally cũ xóa công việc mới

**Biểu hiện:** sau một lần vô hiệu hóa, có thêm công việc trùng dù lần mới chưa xong.

**Nguyên nhân:** `inflight.delete(key)` chạy vô điều kiện.

**Cách sửa:** so sánh identity record; test old hoàn tất khi new vẫn pending.

### Hủy panel A làm panel B thất bại

**Biểu hiện:** một khu vực rời trang, khu vực khác đang chờ cùng dữ liệu nhận lỗi hủy.

**Nguyên nhân:** signal riêng của consumer bị dùng làm quyền sở hữu nguồn chung.

**Cách sửa:** tách quyền bỏ chờ/render khỏi quyền hủy nguồn; không thêm signal tùy tiện vào API gộp việc.

### Chỉ TTL mà không giới hạn dung lượng

**Biểu hiện:** hệ thống giữ nhiều mục hoặc nhiều công việc hơn dự kiến.

**Nguyên nhân:** thời hạn không phải giới hạn số lượng; các việc generation cũ bị bỏ khỏi phép đếm.

**Cách sửa:** giới hạn tập khóa/số mục/số việc; đếm công việc thật tới lúc nó kết thúc.

### Đếm calls rồi kết luận “ứng dụng đúng”

**Biểu hiện:** test báo một call nhưng UI vẫn hiện dữ liệu cũ hoặc dữ liệu sai bộ lọc.

**Nguyên nhân:** chỉ kiểm hiệu quả mà không kiểm tính đúng.

**Cách sửa:** kiểm nội dung, nhãn khóa, generation, khả năng phục hồi sau lỗi và quyền render.

## Bài thực hành

Mỗi bài bắt đầu từ một bản sao HTML gốc. Không cộng dồn thay đổi giữa các bài, không thêm gọi mạng, dữ liệu cá nhân hoặc nguồn động.

Thứ tự đi từ tính toán và dung lượng, qua cô lập instance và đường lỗi, tới kiểm thử đan xen generation. Tên hàm test được giữ theo mục đích, không theo số bài.

### Bài 1. Dự đoán TTL chính xác

Một kết quả được chấp nhận ở `storedAt = 250` với `ttlMs = 1000`.

1. Tính expiresAt.
2. Phân loại lần đọc ở 1.249 và 1.250.
3. Một hit ở 900 có đổi kết quả ở 1.250 không?
4. Tách tuổi của kết quả ứng dụng khỏi tuổi của dữ liệu ở nguồn.

### Bài 2. LRU khác TTL

Dùng test riêng với `now: () => 0`, nguồn thành công tức thì và `maxEntries: 2`. Đọc lần lượt DOM, Sự kiện, DOM, Tất cả.

1. Viết thứ tự cache từ ít gần đây tới gần đây sau mỗi lần.
2. Đọc Sự kiện lần tiếp theo cần nguồn hay hit?
3. Đặt maxEntries thành 3 rồi đối chiếu.
4. Không dùng timer thật cho bài này.

### Bài 3. Tách biệt hai cache instance

Dùng một hàm nguồn chung chỉ tăng biến đếm và trả một hàng DOM mới. Tạo hai instance X và Y cùng `now: () => 0`.

Đọc X, đọc lại X, rồi đọc Y. Viết một test có ba kiểm tra: X lần hai là cache, Y là load và tổng nguồn bằng 2. Giải thích vì sao điều đó không đồng nghĩa hai tab đã có cơ chế đồng bộ.

### Bài 4. Lỗi đồng bộ cũng phải cleanup

Tạo nguồn `load` ném `new LessonError("SOURCE")` ngay ở lần đầu, không trả một Promise. Lần thứ hai trả `[]`.

Viết `checkSynchronousFailure()` xác nhận:

- Lời gọi đầu rejected, không làm `read` ném đồng bộ ra ngoài.
- active trở về 0.
- Lần đọc tiếp thành công và lần sau nữa hit cache.
- Tổng số lần nguồn là 2.

Giữ `Promise.resolve().then(() => load(key))` trong implementation.

### Bài 5. Chứng minh cả hai thứ tự completion

Viết hàm test riêng `checkNewBeforeOld()` bằng `deferred` và `createDataCache`:

- Bắt đầu old cho DOM.
- Vô hiệu hóa DOM.
- Bắt đầu new cho DOM.
- Cho new hoàn tất trước old.
- Cuối cùng đọc DOM từ cache.

Hàm phải xác nhận new được lưu, old có `current: false` và không thay kết quả new. Nguồn trả đúng schema; không thêm transport.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho cả năm bài thực hành</summary>

Đặt các hàm test bổ sung trong cùng script/scope với `createDataCache`, `LessonError` và `deferred`; gọi từng hàm từ harness cho phép `await` hoặc dùng `.then(console.log)`. Mỗi bài tạo cache riêng, không dùng instance hai panel để kiểm thử.

### Bài 1

ExpiresAt bằng 1.250. Ở 1.249 còn hạn, ở 1.250 hết hạn. Hit ở 900 chỉ thay thứ tự LRU, không đổi expiresAt.

TTL chỉ nói lần chấp nhận trong instance; nó không biết danh mục nguồn đã đổi từ lúc nào. Một kết quả vừa nhận có thể đã là snapshot cũ ở nguồn.

### Bài 2

Với dung lượng hai:

```text
read dom     -> [dom]
read events  -> [dom, events]
read dom     -> [events, dom]
read all     -> [dom, all]
read events  -> tạo nguồn, sau đó [all, events]
```

Với dung lượng ba, sau bốn lần đầu là `[events, dom, all]` và đọc events sẽ hit. Đồng hồ luôn 0, TTL mặc định 3.000 nên không có mục nào hết hạn trong test này.

### Bài 3

```js
async function checkInstanceIsolation() {
  let calls = 0;
  const load = async () => {
    calls += 1;
    return [{ id: "dom-01", title: "DOM", topic: "dom" }];
  };
  const x = createDataCache({ now: () => 0, load });
  const y = createDataCache({ now: () => 0, load });
  await x.read("dom");
  const x2 = await x.read("dom");
  const y1 = await y.read("dom");
  if (x2.origin !== "cache" || y1.origin !== "load" || calls !== 2) {
    throw new Error("instance isolation");
  }
  return { passed: true, calls };
}
```

Đó là hai nhóm Map trong một môi trường JavaScript. Bài không có kênh thông báo liên tab, storage hay xử lý đồng thời phân tán.

### Bài 4

```js
async function checkSynchronousFailure() {
  let calls = 0;
  const cache = createDataCache({
    now: () => 0,
    load() {
      calls += 1;
      if (calls === 1) throw new LessonError("SOURCE");
      return [];
    }
  });
  let promise;
  try {
    promise = cache.read("all");
  } catch {
    throw new Error("read nem dong bo");
  }
  const code = await promise.then(() => "WRONG", error => error.code);
  if (code !== "SOURCE" || cache.inspect().active !== 0) {
    throw new Error("cleanup sau loi");
  }
  const second = await cache.read("all");
  const third = await cache.read("all");
  if (second.origin !== "load" || third.origin !== "cache" || calls !== 2) {
    throw new Error("khong phuc hoi duoc");
  }
  return { passed: true, calls };
}
```

Lỗi từ load đi qua chuỗi Promise rồi cleanup. Không cần bắt lỗi đồng bộ ở mọi chỗ gọi vì API read có hợp đồng trả Promise; kiểm tra cấu hình constructor vẫn có thể ném đồng bộ trước khi instance tồn tại.

### Bài 5

Đặt hàm trong cùng script/scope với các khai báo, rồi chạy `await checkNewBeforeOld()` từ một harness cho phép await hoặc gọi `checkNewBeforeOld().then(console.log)`.

```js
async function checkNewBeforeOld() {
  const waits = [];
  const cache = createDataCache({
    now: () => 0,
    load() {
      const d = deferred();
      waits.push(d);
      return d.promise;
    }
  });
  const row = title => [{ id: "dom-01", title, topic: "dom" }];
  const old = cache.read("dom");
  await Promise.resolve();
  cache.invalidate("dom");
  const newer = cache.read("dom");
  await Promise.resolve();
  waits[1].resolve(row("Moi"));
  const fresh = await newer;
  waits[0].resolve(row("Cu"));
  const stale = await old;
  const hit = await cache.read("dom");
  if (!fresh.current || stale.current ||
      hit.origin !== "cache" || hit.data[0].title !== "Moi" ||
      cache.inspect().active !== 0) {
    throw new Error("generation completion order");
  }
  return { passed: true, sourceCalls: waits.length };
}
```

Kết quả phải là passed true, sourceCalls 2. Việc old hoàn tất không có quyền ghi lại cache của generation mới.

</details>

## Câu hỏi tự kiểm tra

1. Hai caller nhận hai Promise khác nhau có đủ để kết luận single-flight đã hỏng không? Cần quan sát thêm gì?
2. Vì sao một mảng rỗng đã xác thực có thể được cache, còn lỗi schema không nên bị đổi thành mảng rỗng?
3. `invalidate("dom")` có làm timer nguồn cũ dừng hoặc bảo đảm các khóa `all` và `events` cũng mới lên không?
4. Tại sao kiểm generation khi ghi cache chưa thay được phép so sánh identity record trong `finally`?
5. Panel A không còn cần kết quả. Vì sao không nên truyền signal riêng của A xuống nguồn mà B vẫn đang chờ?
6. Đổi `Request.cache` hoặc gọi `dataCache.inspect()` có tự làm nội dung hai panel được cập nhật liên tục theo TTL không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Không. API bọc kết quả riêng cho từng caller để gắn nhãn `load` hoặc `join`. Cần chứng minh một lần gọi nguồn cho cùng khóa/generation, dữ liệu đúng và cleanup đúng; so identity Promise bề mặt không đo điều đó.
2. Mảng rỗng hợp lệ là dữ kiện nguồn đã trả đúng hợp đồng và xác nhận không có hàng. Lỗi schema là chưa có mô hình tin cậy; đổi thành empty rồi cache sẽ tạo một kết luận nghiệp vụ không có bằng chứng.
3. Không cho cả hai. Vô hiệu hóa tăng generation, xóa kết quả và bỏ record hiện hành của đúng khóa; Promise/timer cũ vẫn chạy tới khi xong. Nguồn thay đổi có thể ảnh hưởng nhiều biểu diễn nhưng chính sách khóa liên quan phải được thiết kế riêng.
4. Generation ngăn packet cũ ghi lại dữ liệu. Identity ngăn `finally` cũ xóa record của công việc mới vẫn pending; nếu thiếu phép kiểm thứ hai, caller tiếp theo có thể tạo thêm nguồn trùng dù không có lần ghi cache sai.
5. Quyền bỏ chờ/render của A và quyền hủy nguồn chung là hai trách nhiệm khác nhau. Nguồn phải có hợp đồng hủy theo subscriber nếu muốn làm vậy; demo chỉ thu hồi ticket panel và không có cơ chế hủy nguồn chung.
6. Không. `Request.cache` nói về lớp HTTP; `inspect()` chỉ quét hết hạn và lấy snapshot chẩn đoán của lớp dữ liệu. Panel không có lịch làm mới; nội dung cũ có thể vẫn được hiển thị cho tới hành động tiếp theo, nên không được hứa dữ liệu luôn mới.

</details>

## Checklist trước khi xuất bản

- [ ] Nêu đúng lớp đang giữ mô hình; không gọi nhãn `cache` của demo là HTTP cache hit.
- [ ] Chỉ nhận ba khóa công khai; hai bộ lọc khác nhau không dùng chung kết quả hoặc in-flight.
- [ ] Không lưu token, dữ liệu cá nhân, header hay body thô vào khóa hoặc chẩn đoán.
- [ ] TTL bắt đầu ở lúc dữ liệu qua xác thực; đúng `now === expiresAt` là hết hạn.
- [ ] Cache hit cập nhật thứ tự LRU nhưng không thay `storedAt` hoặc `expiresAt`.
- [ ] Số mục tối đa, số công việc active và tập dữ liệu mỗi mục đều có giới hạn độc lập.
- [ ] Record có mặt trước khi nguồn chạy; hai caller cùng khóa/generation chỉ tạo một lần nguồn.
- [ ] Lỗi nguồn, lỗi schema và lỗi đồng bộ đều đi tới caller, dọn record và cho phép lần đọc sau phục hồi.
- [ ] Cả old-before-new lẫn new-before-old được kiểm chứng; generation cũ không điền lại cache.
- [ ] `finally` chỉ xóa đúng record của mình; công việc bị bỏ khỏi in-flight vẫn được tính active tới khi kết thúc.
- [ ] Chỉ render packet còn `current` và ticket đúng; không hứa TTL tự thay nội dung đang hiện hoặc hủy một subscriber là hủy nguồn.
- [ ] Báo riêng kết quả logic/DOM shim với native browser, HTTP cache, keyboard và AT; không đổi fixture sang dịch vụ thật để kiểm thử bài này.

## Giới hạn kiểm chứng và kết luận

Phòng thực hành chứng minh một hợp đồng nhỏ: cùng identity và generation thì gộp công việc, chỉ lưu mô hình thành công còn được phép lưu, tái sử dụng trong TTL và dọn đúng record sau mọi kết quả. Những bảo đảm này không tự thay thế phân quyền, tính nhất quán dữ liệu ở dịch vụ hoặc chính sách riêng tư.

Các nguồn chuẩn giúp tra cơ chế nền; TTL 3.000 ms, LRU hai mục, ba khóa, bốn công việc và chính sách bỏ kết quả generation cũ là thiết kế của bài. Chúng cần được chọn lại theo dữ liệu và mục tiêu sản phẩm, không sao chép như “cấu hình tối ưu”.

Khi muốn làm nhanh một giao diện, hãy bắt đầu bằng câu hỏi về tính đúng:

- Hai nơi có đang hỏi cùng một dữ liệu không?
- Dữ liệu còn được tái sử dụng tới mốc nào?
- Ai có quyền chia sẻ, vô hiệu hóa và render kết quả?
- Nếu lỗi hoặc dữ liệu đổi trong lúc chờ, công việc nào phải được dọn?
- Có giới hạn rõ cho số mục, số việc và vòng đời instance không?

Giảm số lần đọc là kết quả tốt chỉ khi người dùng vẫn nhìn thấy đúng dữ liệu với đúng mức chắc chắn.

## Tài liệu tham khảo

Các nguồn sau giải thích cơ chế nền. TTL 3.000 ms, LRU hai mục, giới hạn bốn việc, ba khóa và generation là hợp đồng ứng dụng của bài, không phải cấu hình do những đặc tả này áp đặt.

- [ECMAScript — Map Objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects): tra danh sách phần tử, thứ tự chèn và thao tác xóa/thêm được dùng để xây LRU; Map không tự có chính sách TTL.
- [WHATWG Fetch — Body mixin và cache mode](https://fetch.spec.whatwg.org/): đối chiếu quyền tiêu thụ body và lớp HTTP cache, để phân biệt Response với mô hình có thể chia sẻ và `Request.cache` với Map dữ liệu.
- [WHATWG DOM — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): tra việc API tham gia AbortSignal; không suy một signal riêng tự quản lý mọi consumer của Promise chung.
- [W3C High Resolution Time — now()](https://www.w3.org/TR/hr-time-3/#dom-performance-now): tra đồng hồ đơn điệu và time origin. Bản đang phát triển cần được đọc cùng kiểm thử môi trường, không coi timer giả là bằng chứng hành vi khi trang ngủ.
- [W3C Service Workers — Cache lifetimes](https://w3c.github.io/ServiceWorker/#cache-lifetimes): tra trách nhiệm quản lý và vòng đời các cache tường minh, đối chiếu với HTTP cache và cache dữ liệu trong bộ nhớ; bài không đăng ký Service Worker hay dùng Cache API.
