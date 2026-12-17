# Dùng XMLHttpRequest khi cần tiến độ tải lên

> **Trọng tâm bài học:** Tách tiến độ gửi request body, kết thúc yêu cầu và chấp nhận nghiệp vụ thành ba dữ kiện riêng. **Nguyên tắc cốt lõi:** Chỉ hiển thị tỷ lệ khi có mẫu số hợp lệ, chỉ chốt kết quả sau khi phân loại phản hồi hoặc lỗi, và luôn dọn listener của đúng lần gửi đang sở hữu.

## Mục tiêu học tập

1. Giải thích khi nào yêu cầu tiến độ tải lên là lý do thực tế để cân nhắc XHR thay cho một lời gọi `fetch()` thông thường.
2. Tách sự kiện trên `xhr.upload` khỏi sự kiện trên chính `xhr`, đặc biệt `load` và `loadend`.
3. Hiển thị phần trăm chỉ khi có mẫu số đáng tin cậy; biểu diễn đúng trường hợp `lengthComputable === false`.
4. Phân biệt lỗi truyền tải, HTTP, JSON, cấu trúc dữ liệu và từ chối nghiệp vụ.
5. Thiết kế thao tác hủy, kết thúc một lần, gỡ listener và ngăn kết quả cũ sửa giao diện mới.
6. Kiểm chứng những quyết định trên bằng ca kiểm thử offline có thể lặp lại, đồng thời nói rõ phần nào chưa được kiểm tra trong trình duyệt thật.

## 1. Bối cảnh và phạm vi thực hành

Một thanh tiến độ chạy đến 100% rồi hiện “Đã lưu” nghe có vẻ hợp lý. Nhưng hai thông báo ấy có thể nói về hai việc hoàn toàn khác nhau. Trình duyệt đã gửi xong phần thân yêu cầu chưa đồng nghĩa máy chủ đã chấp nhận tệp, kiểm tra nội dung, lưu dữ liệu hoặc hoàn tất tác vụ nghiệp vụ.

Trong mô-đun JavaScript Browser Platform, bài này tập trung vào ranh giới đó. Ta dùng mô hình sự kiện của `XMLHttpRequest` (XHR) để thiết kế bộ điều khiển tải lên: theo dõi riêng phần gửi, chờ phản hồi, phân loại kết quả và giải phóng tài nguyên. Toàn bộ thực hành chạy bằng đối tượng giả hữu hạn; không có yêu cầu mạng thật.

Bạn cần biết `EventTarget`, `addEventListener`, `File`, `FormData`, JSON và cách cập nhật DOM bằng `textContent`. Không cần máy chủ, tài khoản, thư viện ngoài hay tệp cá nhân.

**Hợp đồng an toàn của ví dụ:** chỉ tạo một tệp văn bản vài chục byte từ chuỗi cố định; chỉ dùng một nhãn đích giả cố định; không có bộ chọn tệp, ô nhập URL, `fetch`, constructor XHR thật, socket hay thao tác gửi tới dịch vụ bên ngoài. Phương thức tên `send()` trong bản demo là phương thức của fixture, chỉ kiểm tra hình dạng dữ liệu rồi phát sự kiện nội bộ. Không thay fixture bằng mạng thật trong bài thực hành này.

## 2. Chọn XHR vì yêu cầu cụ thể, không vì thói quen

Một giao diện chỉ cần “đang gửi / đã có phản hồi / thất bại” thường không đòi hỏi một thanh tiến độ theo byte. Khi sản phẩm thực sự cần biết phần thân tải lên đã được truyền tới đâu, đối tượng `xhr.upload` cung cấp điểm gắn listener chuyên biệt. Tài liệu của thuộc tính `upload` mô tả chính đối tượng quan sát này. [MDN: XMLHttpRequest.upload](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload).

Đừng đồng nhất việc tự đọc một `ReadableStream` với đo được tiến độ gửi thực tế. Bộ đếm ở chỗ ứng dụng tạo hoặc đọc chunk có thể chỉ phản ánh dữ liệu được cung cấp cho tầng tiếp theo. Trong bài này, so sánh là với cách dùng `fetch()` JavaScript thông thường cùng `FormData`, không phải lời khẳng định rằng mọi cơ chế stream hoặc mọi môi trường đều có cùng giới hạn. Fetch Standard còn định nghĩa các thuật toán nội bộ phục vụ những API khác; chúng không tự trở thành callback tiến độ tải lên của lời gọi JavaScript. [WHATWG Fetch: Fetching](https://fetch.spec.whatwg.org/#fetching).

Quyết định thiết kế cho ví dụ ghi chú của ta:

| Nhu cầu | Quyết định trong bài | Điều không suy ra |
| --- | --- | --- |
| Giải thích tiến độ phần gửi | Quan sát kênh `upload` của một XHR giả | Không đo băng thông mạng |
| Biết ghi chú được chấp nhận | Kiểm tra phản hồi giả theo hợp đồng JSON | Không chứng minh dữ liệu đã lưu bền vững |
| Cho phép dừng | Gọi `abort()` của fixture đang sở hữu | Không hoàn tác giao dịch máy chủ |
| Kiểm tra nhánh khó | Điều khiển từng bước bằng nút bấm | Không mô phỏng đầy đủ trình duyệt |
| Giữ ví dụ dễ kiểm toán | Danh sách ca hữu hạn, không nhận endpoint | Không phải tiện ích tải tệp đa dụng |

Sự đơn giản quan trọng ở đúng chỗ: ta không xây hàng đợi, chia tệp, tiếp tục tải hoặc retry tự động. Những chức năng ấy có giao thức và rủi ro riêng, không phải vài listener gắn thêm vào thanh tiến độ.

## 3. Hai kênh sự kiện, ba câu hỏi khác nhau

Hãy đặt ba câu hỏi độc lập:

- **Phần gửi:** trình duyệt đang truyền bao nhiêu dữ liệu của request body?
- **Yêu cầu:** yêu cầu đã có kết quả truyền tải cuối cùng chưa?
- **Nghiệp vụ:** kết quả đó có đáp ứng hợp đồng của ứng dụng không?

Trong thiết kế của bài, `uploadComplete` trả lời câu hỏi đầu; `busy` trả lời câu hỏi thứ hai; `outcome.kind` trả lời câu hỏi thứ ba. Không dùng một biến `done` chung cho cả ba.

### 3.1. Đọc đúng tên sự kiện theo đối tượng phát

| Đối tượng | Sự kiện | Cách bộ điều khiển hiểu trong bài |
| --- | --- | --- |
| `xhr.upload` | `loadstart` | Bắt đầu quan sát phần gửi |
| `xhr.upload` | `progress` | Cập nhật số liệu phần gửi, chưa kết luận nghiệp vụ |
| `xhr.upload` | `load` | Phần gửi kết thúc thành công; chuyển sang chờ phản hồi |
| `xhr.upload` | `error`, `abort`, `timeout` | Ghi nhận lý do phần gửi bị ngắt; đợi kênh yêu cầu chốt kết quả |
| `xhr.upload` | `loadend` | Kết thúc vòng đời phần gửi, không phải nhãn thành công |
| `xhr` | `load` | Đã tải xong phản hồi; cần xét HTTP và nội dung |
| `xhr` | `error`, `abort`, `timeout` | Chốt lần lượt lỗi truyền tải, hủy hoặc hết hạn |
| `xhr` | `loadend` | Dấu hiệu kết thúc, không đủ để xác nhận nghiệp vụ |

Đây là cách ánh xạ ứng dụng của ta từ mô hình sự kiện XHR. Thuật toán XHR tách kết thúc phần thân gửi khỏi việc xử lý phản hồi và các nhánh lỗi; khi phần gửi đã hoàn tất, lỗi xuất hiện sau đó không có nghĩa vòng đời upload phải được phát lại. [WHATWG XHR: send()](https://xhr.spec.whatwg.org/#the-send()-method).

### 3.2. Một diễn tiến thành công trong fixture

```text
Bắt đầu
  xhr.loadstart
  upload.loadstart
Bước 1
  upload.progress: 128 / 512
Bước 2
  upload.progress: 384 / 512
Bước 3
  upload.progress: 512 / 512
  upload.load
  upload.loadend
  -> vẫn busy; outcome vẫn null; giao diện chờ phản hồi
Bước 4
  xhr.load: status 201, JSON đúng hợp đồng
  -> mới chốt accepted; gỡ listener
  xhr.loadend vẫn được fixture phát nhưng không còn listener của controller
```

Các số 128, 384 và 512 là dữ liệu thử được chọn để dễ nhìn. Chúng không phải kết quả serialize `FormData`, phép đo tốc độ hoặc cam kết số lượng sự kiện của trình duyệt. Một thao tác thật có thể có số lượng và nhịp sự kiện khác.

### 3.3. Vì sao `load` chưa đủ?

Một phản hồi HTTP 413 hoặc 503 vẫn có thể đi qua nhánh `load`: việc đọc phản hồi đã hoàn tất, nhưng ứng dụng không chấp nhận mã đó. Sau lớp HTTP còn có thể gặp JSON không hợp lệ hoặc JSON hợp lệ nhưng sai hợp đồng. Vì vậy bộ điều khiển không đặt thông báo “Đã lưu” ngay tại tên sự kiện. [MDN: load event](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequestEventTarget/load_event).

Hợp đồng phản hồi tự đặt cho **fixture** này rất nhỏ:

```json
{"ok":true,"id":"memo-001"}
```

Ứng dụng chỉ coi là được chấp nhận nếu HTTP thuộc 200–299, body là JSON object không phải mảng, `ok` là boolean và khi `ok === true` thì `id` khớp mẫu `memo-` cộng ba chữ số. `{ "ok": false }` là từ chối nghiệp vụ. HTTP 204 không phù hợp hợp đồng có body này; không tự coi body trống là JSON thành công. Đây là quyết định của bài tập, không phải định nghĩa chung cho mọi API.

## 4. Phần trăm là một phép đo có điều kiện

Với một sự kiện tiến độ hợp lệ, công thức cơ bản là `loaded / total`. Nhưng chỉ thực hiện phép chia khi `lengthComputable` cho biết tổng có ý nghĩa và `total > 0`. Khi cờ này sai, đừng thay tổng bằng `File.size`, thời gian đã trôi hoặc một con số ước lượng không được ghi nhãn. [MDN: ProgressEvent.lengthComputable](https://developer.mozilla.org/en-US/docs/Web/API/ProgressEvent/lengthComputable).

Trong fixture, ta còn phòng vệ trước dữ liệu giả sai: số âm, `NaN`, vô hạn hoặc `loaded > total` làm trạng thái chuyển thành “không có tỷ lệ hợp lệ”. Đây là chính sách phòng vệ của ứng dụng, không hàm ý trình duyệt thường phát ra dữ liệu như vậy.

| Dữ kiện thử | Kết quả hiển thị mong muốn |
| --- | --- |
| computable, 128/512 | 25% phần gửi |
| computable, 512/512 nhưng chưa `upload.load` | 100% số byte được báo; chưa chốt upload hoặc nghiệp vụ |
| không computable, loaded 128 | Đã báo 128 byte; chưa biết tổng; không hiện % |
| computable nhưng total 0 | Không chia; không tạo `Infinity%` |
| loaded lớn hơn total | Không ép thành 100% rồi báo thành công |
| đã có `upload.load`, chưa có phản hồi | “Phần gửi đã xong; đang chờ phản hồi” |

### 4.1. Tổng byte của request không phải kích thước riêng của tệp

Ta tạo một `File` từ văn bản cố định. `file.size` là kích thước byte của đối tượng đó, không phải số ký tự JavaScript. `File` kế thừa dữ liệu dạng `Blob` và thêm metadata như tên tệp; byte của nó không thay đổi chỉ vì sửa một nhãn trên giao diện. [W3C File API: File interface](https://w3c.github.io/FileAPI/#file-section).

Nếu đóng gói bằng `FormData`, request body còn chứa các phần và thông tin phân cách. Do đó dùng `file.size` làm mẫu số thay thế cho `event.total` có thể tạo một thanh tiến độ sai. Trong ví dụ, tổng 512 hoàn toàn là fixture, không phải dự đoán overhead multipart. Khi ứng dụng thật gửi `FormData`, để trình duyệt tạo `Content-Type` kèm boundary; không tự đặt một chuỗi `multipart/form-data` thiếu boundary. [MDN: Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects).

### 4.2. Không bịa một thanh tiến độ “trông mượt”

Một thanh tăng mỗi 100 ms dù không có số liệu tạo cảm giác đang tiến nhưng che giấu sự thật. Trong thiết kế ở đây:

- Có tỷ lệ hợp lệ: đặt `value` của `<progress>` và ghi nhãn “phần gửi”.
- Không biết tổng: bỏ thuộc tính `value`, kèm câu giải thích bằng văn bản.
- Phần gửi đã xong: thay câu trạng thái sang chờ phản hồi, không nhảy sang màn hình thành công.
- Kết thúc lỗi: giữ số liệu cuối như lịch sử, nhưng trạng thái kết quả được ưu tiên đọc.

Một mẫu số mới không nên bị ghép âm thầm với số liệu của một lần gửi cũ. Khi bắt đầu lần mới, controller và số liệu đều mới. Demo không tính tốc độ hoặc ETA; bốn lần bấm nút không phải đồng hồ mạng.

## 5. Hủy, lỗi và thời hạn: viết thông báo đúng mức chắc chắn

### 5.1. `abort()` là dừng phía client

Hủy một yêu cầu đang chạy làm kết thúc việc client theo dõi/gửi yêu cầu đó. Nó không tự cung cấp giao dịch đảo ngược ở máy chủ. Vì vậy thông báo của bài là “Đã dừng theo dõi lần gửi này; chưa xác nhận trạng thái máy chủ”, thay vì “Tệp chắc chắn chưa được lưu”. Với XHR thật, `abort()` còn thay đổi trạng thái đối tượng; không dùng `status === 0` làm bằng chứng về một nguyên nhân duy nhất. [MDN: XMLHttpRequest.abort()](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/abort).

Trong fixture, hủy trước bước 3 và hủy sau bước 3 đều có thể kết thúc controller. Điểm khác nhau là `uploadComplete` ở lần thứ hai đã đúng. Dù thanh byte từng đạt 100%, người dùng vẫn được quyền dừng chờ phản hồi; ứng dụng không được sửa lịch sử để giả rằng phần gửi chưa xảy ra.

### 5.2. Timeout không phải bộ đếm im lặng giữa hai `progress`

`xhr.timeout` là giới hạn thời gian cho yêu cầu bất đồng bộ, tính bằng mili giây; giá trị 0 là không đặt giới hạn đó. Nó không có nghĩa “cứ có một progress thì cộng lại toàn bộ thời hạn”. [MDN: XMLHttpRequest.timeout](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/timeout).

Demo đặt trường `timeout = 8000` để đọc được ý định cấu hình nhưng **không chạy đồng hồ**. Ca `timeout` chỉ phát sự kiện khi bấm bước cuối. Vì vậy quan sát demo không chứng minh trình duyệt đã đợi đúng tám giây. Muốn phát triển một đồng hồ nghiệp vụ khác cần một đặc tả riêng, tên riêng và kiểm thử riêng; bài này không lẫn nó vào timeout XHR.

### 5.3. Không tự gửi lại chỉ vì chưa biết kết quả

Sau lỗi mạng hoặc timeout, kết quả phía máy chủ có thể chưa rõ. Gửi lại tự động có thể tạo hai bản ghi nếu server đã nhận lần đầu. Bài không thêm vòng retry; nút Bắt đầu chỉ tạo một lần thử mới do người học chủ động bấm. Trong sản phẩm, việc gửi lại cần hợp đồng chống trùng và cách đối soát kết quả, không chỉ một vòng lặp quanh `send()`.

### 5.4. CORS không phải một nhánh “sửa bằng JavaScript”

Việc gắn listener vào `xhr.upload` có thể làm một yêu cầu khác origin cần preflight. Các listener cần được đăng ký trước `send()`; MDN cũng lưu ý khác biệt triển khai liên quan thời điểm `open()`. Bài chọn gắn trước cả `open()` và `send()` trên fixture. [MDN: upload và CORS](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload).

Fixture không kiểm tra origin, quyền truy cập, cookie, xác thực hay preflight. Không có mã vô hiệu hóa chính sách trình duyệt, đổi sang dịch vụ chuyển tiếp hoặc đưa token vào URL. Một sự kiện `error` ở giao diện không đủ để kết luận chi tiết lỗi CORS; sản phẩm cần điều tra trong môi trường được phép cùng cấu hình máy chủ phù hợp.

## 6. Thiết kế controller trước khi vẽ thanh tiến độ

Ví dụ có bốn phần nhỏ:

1. `makePayload()` tạo dữ liệu vô hại, nhỏ, trong bộ nhớ.
2. `makeFixture()` tạo hai `EventTarget` giả và lịch hữu hạn tối đa bốn bước.
3. `createController()` đăng ký listener, duy trì trạng thái và chốt kết quả một lần.
4. `mount()` chuyển snapshot thành DOM bằng `textContent`, quản lý quyền sở hữu của lần chạy hiện tại.

Các bất biến cần giữ:

- Mỗi controller chỉ `start()` thành công một lần và chỉ gắn với một fixture.
- `uploadComplete === true` không kéo theo `outcome !== null`.
- Chỉ `finish()` đặt kết quả cuối; một khi đã chốt thì không nhận cập nhật nữa.
- Kết thúc hoặc tháo giao diện đều gỡ listener ở cả hai đối tượng.
- Tháo giao diện gỡ listener **trước** khi hủy fixture, để sự kiện hủy không cập nhật view đã bỏ.
- Mỗi lần bắt đầu mới có generation mới; callback của thế hệ cũ không được render.
- Log là vòng đệm tối đa 40 dòng, không tích lũy không giới hạn.
- Kết quả nghiệp vụ chỉ chứa nhãn cố định và ID đã kiểm tra, không chèn response thô thành HTML.

### 6.1. Luồng quyết định của ứng dụng

Sơ đồ sau mô tả chính sách của controller, không phải toàn bộ thuật toán XHR. Nhánh tỷ lệ chỉ thay đổi cách trình bày; nhánh kết quả cuối mới được phép chốt nghiệp vụ.

```mermaid
flowchart TD
  A["Bắt đầu một fixture mới"] --> B["Gắn listener vào xhr và upload"]
  B --> C["Bắt đầu lịch gửi hữu hạn"]
  C --> D["Nhận upload.progress"]
  D --> E{"Số liệu và tổng hợp lệ?"}
  E -->|Có| F["Hiển thị tỷ lệ phần gửi"]
  E -->|Không| G["Không hiển thị phần trăm"]
  F --> H["Tiếp tục chờ sự kiện"]
  G --> H
  H -->|Còn progress| D
  H -->|upload.load| I["Đánh dấu uploadComplete, vẫn busy"]
  I --> J["Chờ kết quả của yêu cầu"]
  J -->|xhr.load| K["Kiểm tra HTTP, JSON và hợp đồng"]
  C -->|error, abort hoặc timeout| L["Phân loại lỗi hoặc hủy"]
  H -->|error, abort hoặc timeout| L
  J -->|error, abort hoặc timeout| L
  K --> M{"Phản hồi được chấp nhận?"}
  M -->|Có| N["Chốt accepted"]
  M -->|Không| O["Chốt HTTP, JSON, schema hoặc business"]
  L --> P["finish một lần và gỡ listener hai kênh"]
  N --> P
  O --> P
```

Không cố tái tạo toàn bộ XHR. Fixture chỉ có những thuộc tính/phương thức cần cho bài và dùng `Event` với trường tiến độ gắn thêm; đó không phải `ProgressEvent` native. `readyState` trong fixture chỉ là ký hiệu tối giản, không phải mô hình đủ năm trạng thái.

## 7. Ví dụ hoàn chỉnh: phòng thí nghiệm tải lên offline

Lưu khối sau thành một trang HTML học tập. Không cần cài package hoặc mở dịch vụ. Nút **Bước kế** phát một frame sự kiện nội bộ; không đợi mạng, không dùng timer. Chọn ca **Thành công**, bấm Bắt đầu rồi Bước kế ba lần: phần gửi xong nhưng chưa được chấp nhận. Lần bấm thứ tư mới có kết quả.

Trang không cần và không yêu cầu quyền đọc tệp. Tuyệt đối không thay nội dung bằng hồ sơ hay tệp cá nhân. Nếu môi trường chưa có `File`, `FormData` hoặc `EventTarget`, trang báo thiếu API thay vì tự tải polyfill từ Internet.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tiến độ XHR giả, không có mạng</title>
<style>
  body { max-width: 54rem; margin: 2rem auto; padding: 0 1rem;
    font: 1rem/1.6 system-ui, sans-serif; color: #172533; background: #fff; }
  button, select { font: inherit; padding: .45rem .7rem; margin: .2rem; }
  button:focus-visible, select:focus-visible { outline: 3px solid #005fcc; }
  progress { display: block; width: 100%; height: 1.7rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem;
    background: #eff4f7; border: 1px solid #7b8e9b; }
  .notice { border-left: .3rem solid #005fcc; padding-left: 1rem; }
</style>
</head>
<body>
<h1>Phần gửi xong không có nghĩa đã lưu</h1>
<p class="notice">Chỉ mô phỏng trong bộ nhớ. Không gửi dữ liệu qua mạng.</p>
<label for="scenario">Ca thử:</label>
<select id="scenario">
  <option value="success">Thành công</option>
  <option value="unknown">Không biết tổng byte</option>
  <option value="http">HTTP 413</option>
  <option value="json">JSON hỏng</option>
  <option value="schema">ID sai hợp đồng</option>
  <option value="business">Nghiệp vụ từ chối</option>
  <option value="error">Lỗi truyền trước khi gửi xong</option>
  <option value="timeout">Timeout sau khi gửi xong</option>
  <option value="setup">Lỗi đồng bộ trong send giả</option>
</select>
<div>
  <button id="start" type="button">Bắt đầu</button>
  <button id="next" type="button" disabled>Bước kế</button>
  <button id="abort" type="button" disabled>Dừng lần gửi</button>
  <button id="reset" type="button">Đặt lại</button>
  <button id="checks" type="button">Kiểm thử offline</button>
</div>
<p id="status" role="status">Chưa bắt đầu.</p>
<label for="meter">Tiến độ phần gửi, không phải kết quả lưu</label>
<progress id="meter" max="1" value="0" aria-describedby="measure"></progress>
<p id="measure">Chưa có số liệu.</p>
<h2>Nhật ký hữu hạn</h2>
<pre id="log" aria-label="Nhật ký sự kiện"></pre>
<h2>Kết quả kiểm thử logic</h2>
<pre id="tests">Chưa chạy.</pre>
<script>
"use strict";
(() => {
  const supported = ["File", "FormData", "EventTarget", "Event"]
    .every(name => typeof globalThis[name] === "function");
  if (!supported) {
    if (typeof document !== "undefined") {
      document.getElementById("status").textContent =
        "Môi trường thiếu API cho fixture, không chạy demo.";
      for (const id of ["start", "next", "abort", "checks"]) {
        document.getElementById(id).disabled = true;
      }
    }
    return; // Trước cả khai báo lớp extends EventTarget.
  }
  const OFFLINE = Symbol("only-this-finite-fixture");
  const LABEL = "/__offline_fixture_only__";
  const CASES = Object.freeze([
    "success", "unknown", "http", "json", "schema",
    "business", "error", "timeout", "setup"
  ]);

  function makePayload() {
    const file = new File(["Ghi chu hoc tap offline.\n"], "ghi-chu.txt", {
      type: "text/plain", lastModified: 0
    });
    if (file.size > 128) throw new Error("Fixture chỉ cho tệp nhỏ.");
    const form = new FormData();
    form.append("note", "vi-du-co-dinh");
    form.append("attachment", file);
    return { file, form };
  }

  // Bộ đếm phục vụ kiểm thử của fixture, không thay EventTarget native.
  class CountedTarget extends EventTarget {
    constructor() { super(); this.records = new Map(); }
    addEventListener(type, callback) {
      super.addEventListener(type, callback);
      if (!this.records.has(type)) this.records.set(type, new Set());
      this.records.get(type).add(callback);
    }
    removeEventListener(type, callback) {
      super.removeEventListener(type, callback);
      this.records.get(type)?.delete(callback);
    }
    listenerCount() {
      let n = 0;
      for (const set of this.records.values()) n += set.size;
      return n;
    }
  }

  function progressEvent(type, loaded = 0, total = 0, computable = false) {
    const event = new Event(type);
    Object.defineProperties(event, {
      loaded: { value: loaded }, total: { value: total },
      lengthComputable: { value: computable }
    });
    return event; // Event giả có trường dữ liệu, không phải ProgressEvent native.
  }

  function makeFixture(name) {
    if (!CASES.includes(name)) throw new Error("Ca thử không được hỗ trợ.");
    const xhr = new CountedTarget();
    xhr.upload = new CountedTarget();
    xhr[OFFLINE] = true;
    xhr.status = 0;
    xhr.responseText = "";
    xhr.readyState = 0;
    xhr.timeout = 0;
    let opened = false, started = false, ended = false, sentBody = false;
    let cursor = 0, sendCalls = 0, abortCalls = 0;
    const computable = name !== "unknown";
    const total = computable ? 512 : 0;
    const emit = (target, type, loaded = 0) => {
      target.dispatchEvent(progressEvent(type, loaded, total, computable));
    };
    const failure = type => {
      if (!started || ended) return false;
      ended = true;
      xhr.status = 0;
      xhr.responseText = "";
      xhr.readyState = 4;
      if (!sentBody) {
        xhr.upload.dispatchEvent(progressEvent(type));
        xhr.upload.dispatchEvent(progressEvent("loadend"));
      }
      xhr.dispatchEvent(progressEvent(type));
      xhr.dispatchEvent(progressEvent("loadend"));
      return true;
    };
    const response = () => {
      if (name === "timeout") return failure("timeout");
      ended = true;
      xhr.readyState = 4;
      xhr.status = name === "http" ? 413 : 201;
      xhr.responseText = name === "json" ? "{bad-json" :
        name === "schema" ? '{"ok":true,"id":12}' :
        name === "business" ? '{"ok":false}' :
        '{"ok":true,"id":"memo-001"}';
      xhr.dispatchEvent(progressEvent("load"));
      xhr.dispatchEvent(progressEvent("loadend"));
      return true;
    };
    const frames = [
      () => emit(xhr.upload, "progress", 128),
      () => name === "error" ? failure("error") :
        emit(xhr.upload, "progress", 384),
      () => {
        emit(xhr.upload, "progress", 512);
        sentBody = true;
        emit(xhr.upload, "load", 512);
        emit(xhr.upload, "loadend", 512);
      },
      response
    ];
    xhr.open = (method, label, async) => {
      if (opened || method !== "POST" || label !== LABEL || async !== true) {
        throw new Error("Chỉ chấp nhận hợp đồng fixture cố định.");
      }
      opened = true;
      xhr.readyState = 1;
    };
    xhr.send = body => {
      sendCalls += 1;
      if (!opened || started) throw new Error("Sai vòng đời fixture.");
      if (name === "setup") throw new Error("Lỗi send giả đã định trước.");
      if (!(body instanceof FormData) ||
          body.get("note") !== "vi-du-co-dinh" ||
          !(body.get("attachment") instanceof File) ||
          body.get("attachment").size > 128) {
        throw new Error("Payload không đúng fixture nhỏ.");
      }
      started = true;
      xhr.dispatchEvent(progressEvent("loadstart"));
      emit(xhr.upload, "loadstart");
      // Không lưu body, không serialize, không thực hiện I/O.
    };
    xhr.abort = () => {
      abortCalls += 1;
      const changed = failure("abort");
      if (changed) xhr.readyState = 0;
      return changed;
    };
    xhr.step = () => {
      if (!started || ended || cursor >= frames.length) return false;
      frames[cursor++]();
      return true;
    };
    xhr.inspect = () => ({
      sendCalls, abortCalls, networkCalls: 0,
      remaining: ended ? 0 : frames.length - cursor,
      listeners: xhr.listenerCount() + xhr.upload.listenerCount()
    });
    return xhr;
  }

  function normalizeProgress(event) {
    const loaded = Number.isFinite(event.loaded) && event.loaded >= 0
      ? event.loaded : 0;
    const valid = event.lengthComputable === true &&
      Number.isFinite(event.loaded) && event.loaded >= 0 &&
      Number.isFinite(event.total) && event.total > 0 &&
      event.loaded <= event.total;
    return valid
      ? { kind: "known", loaded, total: event.total,
          fraction: loaded / event.total }
      : { kind: "unknown", loaded, total: null, fraction: null };
  }

  function readOutcome(xhr) {
    if (!(xhr.status >= 200 && xhr.status < 300)) {
      return { kind: "http", message: `HTTP ${xhr.status}; chưa được chấp nhận.` };
    }
    let data;
    try { data = JSON.parse(xhr.responseText); }
    catch { return { kind: "json", message: "Phản hồi không phải JSON hợp lệ." }; }
    if (!data || typeof data !== "object" || Array.isArray(data) ||
        typeof data.ok !== "boolean") {
      return { kind: "schema", message: "Phản hồi sai cấu trúc đã thỏa thuận." };
    }
    if (!data.ok) {
      return { kind: "business", message: "Phản hồi cho biết nghiệp vụ từ chối." };
    }
    if (typeof data.id !== "string" || !/^memo-[0-9]{3}$/.test(data.id)) {
      return { kind: "schema", message: "ID trong phản hồi không hợp lệ." };
    }
    return { kind: "accepted", message: `Được fixture chấp nhận: ${data.id}.` };
  }

  function createController({ fixture: xhr, onState = () => {} }) {
    if (!xhr || xhr[OFFLINE] !== true) {
      throw new Error("Bài học chỉ nhận fixture nội bộ, không nhận XHR thật.");
    }
    const state = {
      phase: "idle", busy: false, uploadComplete: false, outcome: null,
      progress: { kind: "unknown", loaded: 0, total: null, fraction: null },
      log: []
    };
    let started = false, terminal = false, disposed = false;
    const removers = [];
    const snapshot = () => ({
      ...state, progress: { ...state.progress },
      outcome: state.outcome ? { ...state.outcome } : null,
      log: [...state.log]
    });
    const publish = message => {
      if (message) state.log = [...state.log, message].slice(-40);
      if (!disposed) onState(snapshot());
    };
    const cleanup = () => {
      for (const remove of removers.splice(0)) remove();
    };
    const listen = (target, type, callback) => {
      const guarded = event => {
        if (!disposed && !terminal) callback(event);
      };
      target.addEventListener(type, guarded);
      removers.push(() => target.removeEventListener(type, guarded));
    };
    const finish = outcome => {
      if (terminal || disposed) return;
      terminal = true;
      state.busy = false;
      state.outcome = outcome;
      state.phase = outcome.kind === "accepted" ? "accepted" : "stopped";
      cleanup();
      publish(`Kết thúc: ${outcome.kind}`);
    };
    listen(xhr, "loadstart", () => publish("xhr.loadstart"));
    listen(xhr.upload, "loadstart", () => publish("upload.loadstart"));
    listen(xhr.upload, "progress", event => {
      state.progress = normalizeProgress(event);
      publish(`upload.progress: loaded=${state.progress.loaded}`);
    });
    listen(xhr.upload, "load", () => {
      state.uploadComplete = true;
      state.phase = "waiting";
      publish("upload.load: gửi xong, chưa chốt nghiệp vụ");
    });
    for (const type of ["error", "abort", "timeout", "loadend"]) {
      listen(xhr.upload, type, () => publish(`upload.${type}`));
    }
    listen(xhr, "load", () => finish(readOutcome(xhr)));
    const endings = {
      error: { kind: "transport", message: "Lỗi truyền tải; kết quả chưa rõ." },
      abort: { kind: "aborted", message:
        "Đã dừng theo dõi lần gửi này; chưa xác nhận trạng thái máy chủ." },
      timeout: { kind: "timeout", message: "Hết hạn yêu cầu; kết quả chưa rõ." }
    };
    for (const [type, outcome] of Object.entries(endings)) {
      listen(xhr, type, () => finish({ ...outcome }));
    }
    listen(xhr, "loadend", () => publish("xhr.loadend, không tự chốt thành công"));

    return {
      snapshot,
      start(payload) {
        if (started || disposed) return false;
        started = true;
        state.busy = true;
        state.phase = "sending";
        publish("Bắt đầu một lần gửi giả");
        try {
          // Listener đã được gắn trước open và send.
          xhr.open("POST", LABEL, true);
          xhr.timeout = 8000; // Chỉ là cấu hình; fixture không chạy đồng hồ.
          xhr.send(payload.form); // Phương thức giả, tuyệt đối không gửi mạng.
        } catch {
          finish({ kind: "setup", message: "Không khởi tạo được lần gửi giả." });
        }
        return true;
      },
      step() { return !disposed && !terminal ? xhr.step() : false; },
      abort() {
        if (disposed || terminal || !state.busy) return false;
        return xhr.abort();
      },
      dispose() {
        if (disposed) return;
        disposed = true;
        cleanup(); // Tháo trước khi abort phát các sự kiện đồng bộ trong fixture.
        if (state.busy && !terminal) xhr.abort();
        state.busy = false;
        state.phase = "disposed";
      }
    };
  }

  function runChecks() {
    let count = 0;
    const assert = (condition, label) => {
      count += 1;
      if (!condition) throw new Error(`FAIL ${count}: ${label}`);
    };
    const setup = (name, onState) => {
      const fixture = makeFixture(name);
      const c = createController({ fixture, onState });
      c.start(makePayload());
      return { fixture, c };
    };
    const drive = c => {
      for (let n = 0; n < 6 && c.snapshot().busy; n += 1) c.step();
      assert(!c.snapshot().busy, "lịch phải kết thúc hữu hạn");
    };
    const good = normalizeProgress({
      loaded: 128, total: 512, lengthComputable: true
    });
    assert(good.fraction === .25, "tỷ lệ hợp lệ");
    for (const e of [
      { loaded: 1, total: 0, lengthComputable: true },
      { loaded: 1, total: 2, lengthComputable: false },
      { loaded: -1, total: 2, lengthComputable: true },
      { loaded: 3, total: 2, lengthComputable: true },
      { loaded: NaN, total: 2, lengthComputable: true },
      { loaded: 1, total: Infinity, lengthComputable: true }
    ]) assert(normalizeProgress(e).fraction === null, "không bịa tỷ lệ");

    const a = setup("success");
    assert(a.c.snapshot().busy, "bắt đầu thì busy");
    a.c.step();
    assert(a.c.snapshot().progress.fraction === .25, "bước 1 có 25%");
    a.c.step(); a.c.step();
    let s = a.c.snapshot();
    assert(s.uploadComplete && s.busy, "upload.load chưa xong yêu cầu");
    assert(s.outcome === null && s.phase === "waiting", "phải đợi phản hồi");
    a.c.step(); s = a.c.snapshot();
    assert(s.outcome.kind === "accepted", "đúng hợp đồng mới accepted");
    assert(a.fixture.inspect().listeners === 0, "thành công gỡ listener");
    assert(a.fixture.inspect().sendCalls === 1, "một lần send giả");
    assert(!a.c.start(makePayload()), "không khởi động controller lần hai");
    const saved = JSON.stringify(a.c.snapshot());
    a.fixture.upload.dispatchEvent(progressEvent("progress", 9, 10, true));
    a.fixture.dispatchEvent(progressEvent("error"));
    assert(JSON.stringify(a.c.snapshot()) === saved, "bỏ sự kiện đến muộn");

    const u = setup("unknown");
    u.c.step();
    assert(u.c.snapshot().progress.fraction === null, "không biết tổng");
    u.c.step(); u.c.step();
    assert(u.c.snapshot().uploadComplete, "vẫn biết upload.load");
    assert(u.c.snapshot().progress.kind === "unknown", "không ép 100%");
    drive(u.c);
    assert(u.c.snapshot().outcome.kind === "accepted", "unknown không phải lỗi");

    const expected = {
      http: "http", json: "json", schema: "schema", business: "business",
      error: "transport", timeout: "timeout", setup: "setup"
    };
    for (const [name, kind] of Object.entries(expected)) {
      const t = setup(name);
      drive(t.c);
      assert(t.c.snapshot().outcome.kind === kind, `phân loại ${name}`);
      assert(t.fixture.inspect().listeners === 0, `dọn listener ${name}`);
      assert(t.fixture.inspect().networkCalls === 0, `không mạng ${name}`);
      if (name === "error") {
        assert(!t.c.snapshot().uploadComplete, "lỗi trước khi gửi xong");
      }
      if (name === "timeout") {
        assert(t.c.snapshot().uploadComplete, "timeout sau khi gửi xong");
      }
    }
    for (const steps of [1, 3]) {
      const t = setup("success");
      for (let n = 0; n < steps; n += 1) t.c.step();
      assert(t.c.abort(), "hủy khi còn busy");
      assert(t.c.snapshot().outcome.kind === "aborted", "nhãn hủy riêng");
      assert(t.c.snapshot().uploadComplete === (steps === 3), "giữ lịch sử upload");
      assert(t.fixture.inspect().listeners === 0, "hủy gỡ listener");
      assert(!t.c.step() && !t.c.abort(), "kết thúc chỉ một lần");
    }
    let calls = 0;
    const d = setup("success", () => { calls += 1; });
    const before = calls;
    d.c.dispose(); d.c.dispose();
    assert(calls === before, "dispose không render view đã bỏ");
    assert(d.fixture.inspect().listeners === 0, "dispose dọn hai kênh");
    assert(d.fixture.inspect().abortCalls === 1, "dispose idempotent");
    assert(!d.c.snapshot().busy, "dispose không còn busy");
    let blocked = false;
    try { createController({ fixture: {} }); } catch { blocked = true; }
    assert(blocked, "không nhận đối tượng XHR bên ngoài fixture");
    assert(makePayload().file.size <= 128, "chỉ tệp tự sinh nhỏ");
    return { passed: count, networkCalls: 0,
      scope: "logic + EventTarget fixture; không phải native XHR" };
  }

  function mount() {
    const get = id => document.getElementById(id);
    const ui = Object.fromEntries([
      "scenario", "start", "next", "abort", "reset", "checks",
      "status", "meter", "measure", "log", "tests"
    ].map(id => [id, get(id)]));
    let current = null, generation = 0;
    function render(s) {
      ui.start.disabled = s.busy;
      ui.scenario.disabled = s.busy;
      ui.next.disabled = !s.busy;
      ui.abort.disabled = !s.busy;
      ui.status.textContent = s.outcome ? s.outcome.message :
        s.phase === "waiting" ? "Phần gửi đã xong; đang chờ phản hồi giả." :
        s.phase === "sending" ? "Đang gửi giả; bấm Bước kế để phát sự kiện." :
        "Chưa bắt đầu.";
      if (s.phase === "idle") {
        ui.meter.value = 0;
        ui.measure.textContent = "Chưa có số liệu.";
      } else if (s.progress.kind === "known") {
        ui.meter.value = s.progress.fraction;
        ui.measure.textContent =
          `${Math.floor(s.progress.fraction * 100)}% phần gửi ` +
          `(${s.progress.loaded}/${s.progress.total} byte giả). ` +
          "Không phải xác nhận lưu.";
      } else {
        ui.meter.removeAttribute("value");
        ui.measure.textContent =
          `Đã báo ${s.progress.loaded} byte giả; chưa biết tổng, không có %. ` +
          (s.uploadComplete ? "Đã nhận upload.load." : "Chưa nhận upload.load.");
      }
      ui.log.textContent = s.log.join("\n");
    }
    function reset() {
      generation += 1;
      current?.dispose();
      current = null;
      render({ phase: "idle", busy: false, progress: {}, outcome: null, log: [] });
    }
    ui.start.addEventListener("click", () => {
      const mine = ++generation;
      current?.dispose();
      const fixture = makeFixture(ui.scenario.value);
      current = createController({ fixture, onState: s => {
        if (mine === generation) render(s);
      } });
      current.start(makePayload());
    });
    ui.next.addEventListener("click", () => current?.step());
    ui.abort.addEventListener("click", () => current?.abort());
    ui.reset.addEventListener("click", reset);
    ui.checks.addEventListener("click", () => {
      try { ui.tests.textContent = JSON.stringify(runChecks(), null, 2); }
      catch (error) { ui.tests.textContent = String(error.message); }
    });
    globalThis.addEventListener?.("pagehide", () => {
      generation += 1;
      current?.dispose();
    }, { once: true });
    reset();
  }

  globalThis.XHRUploadLesson = Object.freeze({
    makePayload, makeFixture, normalizeProgress, readOutcome,
    createController, runChecks
  });
  if (typeof document !== "undefined") mount();
})();
</script>
</body>
</html>
```

### 7.1. Thử có chủ đích, đừng chỉ xem ca thành công

| Thao tác | Điều phải quan sát |
| --- | --- |
| Thành công, bấm 3 bước | Busy còn đúng, chưa có accepted dù byte là 100% |
| Thành công, bấm bước 4 | Chấp nhận `memo-001`, nút Dừng và Bước kế bị khóa |
| Không biết tổng, bấm 1 bước | Không có phần trăm; vẫn có loaded |
| Không biết tổng, bấm 3 bước | Biết phần gửi đã xong qua sự kiện, không tự suy tổng |
| HTTP 413, đi hết lịch | Nhánh HTTP, không gắn nhãn lỗi mạng |
| JSON hỏng hoặc ID sai | Tách hai loại lỗi khác nhau |
| Nghiệp vụ từ chối | HTTP thuận lợi không làm mất nhánh business |
| Lỗi truyền trước khi gửi xong | Không ghi nhận uploadComplete |
| Timeout sau khi gửi xong | Giữ uploadComplete nhưng kết quả là timeout |
| Dừng sau bước 1 và sau bước 3 | Cùng nhãn hủy; khác lịch sử phần gửi |
| Đặt lại khi đang chạy | Listener cũ được tháo, view trở về ban đầu |
| Kiểm thử offline | Có số assertion đạt; không tạo lần gửi mạng |

Nếu log không chứa `xhr.loadend` sau một kết quả cuối, đó không có nghĩa fixture quên phát. `finish()` đã gỡ listener trước khi fixture phát tiếp sự kiện kết thúc. Bộ điều khiển không cần chờ `loadend` mới dọn nếu đã có kết quả cuối hợp lệ. Nếu xây công cụ ghi lại toàn bộ luồng sự kiện ở một lớp khác, lớp ghi đó có vòng đời riêng; không giữ listener giao diện chỉ để log đủ mọi thứ.

### 7.2. Vì sao không dùng Promise làm toàn bộ trạng thái?

Promise phù hợp cho một kết quả cuối, nhưng thanh tiến độ cần nhiều snapshot trước lúc kết thúc. Ví dụ cố ý giữ callback `onState` để nhìn rõ các mốc. Bạn có thể bọc kết quả cuối vào Promise trong một thiết kế khác, song vẫn cần quy định chủ sở hữu listener, cách hủy và cách bỏ cập nhật cũ. “Đã reject Promise” không tự gỡ các listener còn giữ DOM.

### 7.3. Vì sao controller từ chối XHR bên ngoài?

Dấu `OFFLINE` là một `Symbol` nằm trong closure. Chỉ fixture do bài tạo mới có dấu đó. Đây là khóa giữ ví dụ ở chế độ học tập, không phải biện pháp bảo mật để dùng với mã độc cùng trang. Nó ngăn người học vô tình truyền một XHR native vào rồi gọi một thao tác có side effect mạng. Bài không cung cấp adapter sản xuất hoặc hướng dẫn thay khóa này để gửi thật.

`networkCalls: 0` trong `inspect()` là metadata thiết kế của fixture, không phải thiết bị đo gói tin. Để kiểm chứng lời hứa offline, phải đọc đường thực thi: `send()` chỉ kiểm tra `FormData`, `step()` chỉ gọi closure, không có primitive mạng nào trong mã. Không dùng một bộ đếm tự khai báo để chứng minh hệ thống bên ngoài không có lưu lượng.

### 7.4. Ba quyết định thiết kế cần giữ khi đọc sản phẩm mẫu

1. **Tách số liệu khỏi kết luận:** snapshot có cả `progress`, `uploadComplete` và `outcome`, vì ba trường trả lời ba câu hỏi khác nhau. Sau bước 3, sản phẩm đầu ra đúng là một giao diện vẫn đang chờ phản hồi, dù phần gửi đã báo đủ byte; không được thay bằng thông báo đã lưu.
2. **Một lần chạy, một chủ sở hữu:** `mount()` giữ controller hiện tại và generation; `finish()` cùng `dispose()` có trách nhiệm dọn listener ở cả hai kênh. Khi đặt lại giữa chừng, thế hệ mới không nhận cập nhật của lần cũ, còn sự kiện abort đồng bộ không render lại view đã bỏ.
3. **Ngoại lệ là một đầu ra bình thường:** cùng tệp text nhỏ nhưng ca HTTP 413, JSON hỏng, ID sai và timeout dẫn tới nhãn khác nhau. Ca timeout sau bước 3 giữ lịch sử `uploadComplete` nhưng không tạo accepted; ca không biết tổng vẫn có thể được chấp nhận sau phản hồi mà chưa từng hiển thị phần trăm.

Những điểm trên có thể tự kiểm tra bằng lịch bốn bước và nút Đặt lại, không cần tăng kích thước dữ liệu hay chuyển sang yêu cầu mạng thật.

## 8. Kiểm thử logic và đọc kết quả trung thực

Nút **Kiểm thử offline** chạy `runChecks()`. Mỗi nhóm tạo fixture và controller mới, không dùng lại ca đã kết thúc. Vòng drive giới hạn sáu bước dù lịch tối đa bốn; nếu controller không kết thúc, assertion báo lỗi thay vì treo vô hạn.

Bạn cũng có thể gọi sau khi mở trang:

```js
const result = XHRUploadLesson.runChecks();
console.log(result.passed, result.scope);
```

Đầu ra chỉ nói những assertion được thực thi đã đúng trong môi trường đang chạy. Nó không tự chứng minh hoạt động trên mọi browser. Các ca quan trọng không chỉ kiểm tra nhãn cuối mà kiểm tra trạng thái ở giữa: sau `upload.load`, `busy` vẫn đúng và `outcome` vẫn rỗng.

### 8.1. Ma trận bằng chứng

| Lớp | Có thể kiểm tra bằng ví dụ | Không thể kết luận từ ví dụ |
| --- | --- | --- |
| Hàm tiến độ | Mẫu số 0, không biết tổng, số sai, tỷ lệ đúng | Browser thực tế phát số byte nào |
| Controller | Phân loại, một lần kết thúc, cleanup, hủy | Nhịp event loop và task native |
| Fixture | Lịch hữu hạn, không giữ payload, chỉ nhãn cố định | Đúng hoàn toàn thuật toán XHR |
| File/FormData | Tạo đối tượng nhỏ và kiểm tra entry trong bộ nhớ | Boundary hoặc byte HTTP thật |
| DOM renderer | Nhánh đặt/bỏ value, textContent, trạng thái nút | Bố cục, focus/AT và khả năng tiếp cận thực tế |
| Timeout giả | Nhánh timeout sau khi upload đã xong | Độ chính xác giới hạn 8000 ms |
| HTTP giả | Phân loại mã và hợp đồng body | Máy chủ trả header/body thế nào |

Ở bản thực hành này, **native XHR, mạng thật, CORS/preflight, cookie, TLS, native ProgressEvent, bàn phím, trình đọc màn hình và hiệu năng đều chưa được kiểm thử**. Kiểm thử Node với `EventTarget` hoặc DOM shim, nếu có, cũng không thay thế các lớp ấy.

### 8.2. Những phép thử bổ sung hữu ích mà vẫn offline

Đừng tăng kích thước tệp hoặc thêm endpoint để “thử cho thật”. Với cùng fixture, bạn có thể thử:

- Sau khi kết thúc, tự phát `error` và `progress` để xác nhận snapshot không đổi.
- Sửa bản sao snapshot trả về để xác nhận state nội bộ không bị sửa theo.
- Sau `dispose()`, phát sự kiện trên cả upload và xhr; số callback view không được tăng.
- Tạo liên tiếp nhiều controller độc lập; mỗi đối tượng kết thúc đều có listener count bằng 0.
- Đưa 204, 299, 300 vào `readOutcome` dưới dạng object tĩnh để kiểm tra biên hợp đồng.
- Gọi `start()` lần hai: không tạo thêm `send()`; không trộn lần gửi mới với log cũ.

Số lượng assertion lớn không tự bảo đảm chất lượng. Một assertion “cuối cùng có chuỗi thành công” sẽ bỏ sót lỗi quan trọng nhất của bài: hiển thị thành công quá sớm.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao gây hại | Cách sửa trong thiết kế này |
| --- | --- | --- |
| Đặt accepted khi phần trăm bằng 100 | Đồng nhất số byte với kết quả nghiệp vụ | Chỉ `readOutcome()` tạo accepted sau phản hồi |
| Gắn progress vào xhr rồi gọi đó là upload | Lẫn chiều dữ liệu cần quan sát | Listener byte phần gửi nằm trên `xhr.upload` |
| `loaded / total` không điều kiện | Mẫu số không có nghĩa hoặc bằng 0 | Chuẩn hóa, chuyển indeterminate |
| Lấy `File.size` thay total | Trộn một thành phần với toàn body | Dùng số liệu event khi hợp lệ; nếu không thì không hiện % |
| Chỉ bắt `error` | Mất nhánh HTTP, timeout, abort và JSON | Phân loại từng lớp, có kết quả riêng |
| Báo “đã hủy lưu trên server” | Client không có bằng chứng rollback | Nói đã dừng theo dõi, kết quả server chưa rõ |
| Cleanup chỉ ở nhánh thành công | Listener của nhánh lỗi còn giữ view | Mọi terminal đi qua `finish()`; unmount đi qua dispose |
| Giữ chung một XHR cho nhiều lần gửi | State, handler và quyền sở hữu khó phân biệt | Mỗi lần mới một fixture và controller |
| Render response bằng innerHTML | Biến dữ liệu trả về thành markup | Chỉ textContent và ID đã kiểm tra |
| Gửi lại sau mọi timeout | Có thể lặp side effect nghiệp vụ | Không retry trong bài; cần hợp đồng chống trùng |

Một vấn đề tinh tế khác: nếu observer `onState` tự ném lỗi, việc render có thể làm gián đoạn tầng điều khiển. Bài giả định renderer nhỏ, đồng bộ và không ném. Đó là giới hạn rõ ràng của demo. Trong một ứng dụng lớn cần chính sách báo lỗi observer riêng; đừng nuốt mọi lỗi rồi vẫn hiển thị thành công. Bộ đếm listener của fixture cũng chỉ hỗ trợ mẫu đăng ký đơn giản đang dùng, không mô phỏng đầy đủ options như `capture`, `once` hay `signal`.

## Bài thực hành

Các bài dưới đây độc lập, chỉ dùng dữ liệu tự sinh và fixture của bài. Không cộng gộp dữ liệu giữa các bài và không thay bằng tệp thật. Đọc đề trước; chỉ mở khối đáp án ở mục sau khi đã tự đối chiếu kết quả của mình.

### Bài 1. Một phần trăm nhưng hai kết luận

Với ca success, chạy đến hết bước 3. Viết bốn assertion chứng minh:

- fraction bằng 1;
- uploadComplete bằng true;
- busy vẫn true;
- outcome vẫn null.

Sau đó chạy bước 4 và kiểm tra accepted. Không chỉ kiểm tra chuỗi giao diện.

### Bài 2. Bảo vệ mẫu số

Dùng `normalizeProgress` với năm object tĩnh: 0/0 computable; 128/512 computable; 128/512 không computable; -1/512 computable; 513/512 computable. Trả về danh sách `kind` tương ứng và giải thích tại sao không lấy `File.size` chữa các ca unknown. Không sửa thuật toán để mọi ca đều có phần trăm.

### Bài 3. Hủy sau khi gửi xong

Bắt đầu fixture success, chạy ba bước rồi hủy. Kiểm tra `outcome.kind`, `uploadComplete`, `busy` và listener count. Viết một câu thông báo phù hợp cho người dùng, không hứa hoàn tác ở máy chủ. Phát thêm progress sau đó để chứng minh kết quả không đổi.

### Bài 4. Thay hợp đồng phản hồi, không thay mạng

Giả sử một API học tập khác quy định HTTP 204 là chấp nhận, không có JSON, còn mọi HTTP 2xx khác là sai hợp đồng. Viết hàm thuần `read204Outcome` nhận object `{status}` và phân loại thành accepted/http/contract. Kiểm tra 204, 201, 413 và 0. Đây là ca riêng, không âm thầm sửa hợp đồng JSON của demo chính.

### Bài 5. Tháo một view đang chạy

Tạo một controller có observer tăng biến đếm. Bắt đầu, chạy một bước, ghi lại số callback rồi gọi `dispose()` hai lần. Sau đó phát cả `upload.progress` lẫn `xhr.error`. Kiểm tra số callback không tăng, listener count bằng 0 và chỉ có một lần abort. Giải thích vì sao thứ tự cleanup trước abort quan trọng trong fixture có event đồng bộ.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–5 và giải thích</summary>

### Bài 1

```js
const { makeFixture, createController, makePayload } = XHRUploadLesson;
const fx = makeFixture("success");
const c = createController({ fixture: fx });
c.start(makePayload());
c.step(); c.step(); c.step();
let s = c.snapshot();
console.assert(s.progress.fraction === 1);
console.assert(s.uploadComplete === true);
console.assert(s.busy === true);
console.assert(s.outcome === null);
c.step();
s = c.snapshot();
console.assert(s.outcome.kind === "accepted");
```

Kết luận không mâu thuẫn: byte phần gửi đã đủ theo fixture, còn phản hồi chưa được xử lý ở bước 3. `fraction` và `outcome` không phải hai cách viết cùng một dữ kiện.

### Bài 2

```js
const samples = [
  { loaded: 0, total: 0, lengthComputable: true },
  { loaded: 128, total: 512, lengthComputable: true },
  { loaded: 128, total: 512, lengthComputable: false },
  { loaded: -1, total: 512, lengthComputable: true },
  { loaded: 513, total: 512, lengthComputable: true }
];
const kinds = samples.map(e => XHRUploadLesson.normalizeProgress(e).kind);
console.assert(JSON.stringify(kinds) ===
  JSON.stringify(["unknown", "known", "unknown", "unknown", "unknown"]));
```

Kích thước một file không xác nhận tổng body, không sửa được số âm hoặc dữ kiện mâu thuẫn và không biến một cờ false thành phép đo đáng tin. Hiển thị “chưa biết tổng” là một kết quả đúng, không phải lỗi cần che đi.

### Bài 3

```js
const fx = XHRUploadLesson.makeFixture("success");
const c = XHRUploadLesson.createController({ fixture: fx });
c.start(XHRUploadLesson.makePayload());
c.step(); c.step(); c.step();
c.abort();
console.assert(c.snapshot().outcome.kind === "aborted");
console.assert(c.snapshot().uploadComplete === true);
console.assert(c.snapshot().busy === false);
console.assert(fx.inspect().listeners === 0);
const before = JSON.stringify(c.snapshot());
const late = new Event("progress");
Object.defineProperties(late, {
  loaded: { value: 1 }, total: { value: 2 },
  lengthComputable: { value: true }
});
fx.upload.dispatchEvent(late);
console.assert(JSON.stringify(c.snapshot()) === before);
```

Thông báo phù hợp: “Đã dừng theo dõi lần gửi này; chưa xác nhận trạng thái máy chủ.” Không cần và không được xóa `uploadComplete` để làm thông báo hủy trông thuận mắt.

### Bài 4

```js
function read204Outcome({ status }) {
  if (status === 204) return { kind: "accepted" };
  if (status >= 200 && status < 300) return { kind: "contract" };
  return { kind: "http" };
}
const got = [204, 201, 413, 0].map(status => read204Outcome({ status }).kind);
console.assert(JSON.stringify(got) ===
  JSON.stringify(["accepted", "contract", "http", "http"]));
```

Đây là kiểm tra thuần về hợp đồng riêng. Hàm không biết request từng được gửi hay chưa; `status: 0` chỉ rơi vào nhánh không chấp nhận, không được diễn giải thành chẩn đoán “mất mạng”. Controller chính vẫn dùng sự kiện transport/abort/timeout để cung cấp ngữ cảnh.

### Bài 5

```js
let updates = 0;
const fx = XHRUploadLesson.makeFixture("success");
const c = XHRUploadLesson.createController({
  fixture: fx, onState: () => { updates += 1; }
});
c.start(XHRUploadLesson.makePayload());
c.step();
const before = updates;
c.dispose(); c.dispose();
fx.upload.dispatchEvent(new Event("progress"));
fx.dispatchEvent(new Event("error"));
console.assert(updates === before);
console.assert(fx.inspect().listeners === 0);
console.assert(fx.inspect().abortCalls === 1);
```

Gỡ listener trước giúp sự kiện abort đồng bộ không đi vào controller của view đã bỏ. Cờ disposed và guard ở listener là lớp bảo vệ nữa, không phải lý do giữ listener mãi. `dispose()` lần hai không tạo thêm thao tác hủy.

</details>

## Câu hỏi tự kiểm tra

Hãy trả lời mà chưa mở lại mã:

1. Sự kiện `progress` trên xhr và trên xhr.upload có cùng ý nghĩa hiển thị trong bài không?
2. Sau `upload.load`, tại sao không bật ngay thông báo “Đã lưu”?
3. Khi `lengthComputable` sai nhưng loaded tăng, giao diện nên nói gì?
4. HTTP 413, JSON sai và timeout thuộc những lớp kết quả nào?
5. Hủy sau khi byte đạt 100% có bảo đảm máy chủ chưa lưu không?
6. Assertion trên EventTarget giả chứng minh điều gì và không chứng minh điều gì?

<details>
<summary>Mở đáp án Câu 1–6 và giải thích</summary>

1. **Không cùng chiều dữ liệu.** Trong ngữ cảnh bài, `xhr.upload.progress` phục vụ phần gửi request body; `xhr.progress` thuộc quá trình nhận phản hồi. Đổi đối tượng gắn listener làm thay đổi ý nghĩa số liệu nên không được dùng nhãn upload chung cho cả hai.
2. **Vì kết thúc phần gửi chưa xác nhận nghiệp vụ.** Sau `upload.load`, controller tiếp tục busy và chờ kết quả yêu cầu; chỉ nhánh phản hồi đáp ứng HTTP, JSON và hợp đồng của fixture mới tạo accepted. Bước 3 và bước 4 của ca success chứng minh hai mốc khác nhau.
3. **Báo số byte đã quan sát và chưa biết tổng, không bịa phần trăm.** Cờ false làm tỷ lệ không đủ cơ sở; `File.size` cũng không thay thế tổng request body. Khi có `upload.load`, có thể chuyển thông báo sang chờ phản hồi dù thanh tiến độ chưa từng có tỷ lệ.
4. **Lần lượt là HTTP, giải mã JSON và hết hạn yêu cầu.** HTTP 413 có thể được đọc hoàn chỉnh qua `load` nhưng vẫn không đạt điều kiện chấp nhận; JSON sai thất bại sau bước HTTP; timeout được chốt theo sự kiện riêng. Không gom ba nhánh thành cùng thông báo mất mạng.
5. **Không bảo đảm.** Hủy phía client không đưa ra bằng chứng về rollback máy chủ; byte đã gửi và `uploadComplete` là lịch sử không nên xóa. Thông báo đúng mức là dừng theo dõi, trạng thái máy chủ chưa được xác nhận.
6. **Chỉ chứng minh các bất biến đã chạy với lịch sự kiện được tiêm.** Có thể kiểm tra phân loại, một lần kết thúc, bỏ sự kiện muộn và cleanup. Không suy ra byte HTTP, nhịp sự kiện XHR native, CORS, timeout thực, bàn phím hoặc trình đọc màn hình đã hoạt động đúng.

</details>

## Checklist nghiệm thu

- [ ] Listener tiến độ phần gửi gắn vào `upload`, không nhầm với kênh nhận phản hồi của `xhr`.
- [ ] Sau bước 3 của ca success, `uploadComplete` đúng nhưng `busy` vẫn đúng và `outcome` vẫn null.
- [ ] Tỷ lệ chỉ có khi computable, loaded hữu hạn không âm, total hữu hạn dương và loaded không vượt total.
- [ ] Ca không biết tổng bỏ thuộc tính value của progress, không mượn File.size để bịa mẫu số.
- [ ] HTTP, JSON, schema, business, transport, abort, timeout và setup có nhánh kết quả phân biệt.
- [ ] Hủy sau bước 3 giữ lịch sử upload và không hứa dữ liệu chưa được máy chủ lưu.
- [ ] Mỗi controller chỉ start một lần; mọi terminal gỡ listener của cả hai đối tượng.
- [ ] Đặt lại hoặc pagehide làm mất quyền render của thế hệ cũ trước khi hủy fixture đang sở hữu.
- [ ] Sau dispose hai lần, callback không tăng và chỉ một lần abort được ghi nhận.
- [ ] Dữ liệu phản hồi chỉ trở thành văn bản và ID đã kiểm tra, không được đưa vào innerHTML.
- [ ] Demo chỉ dùng tệp text tự sinh nhỏ, chín ca hữu hạn, log tối đa 40 dòng và không có primitive mạng.
- [ ] Báo cáo phân biệt rõ kiểm thử Node/fixture/DOM shim với các lớp native browser, XHR, mạng, CORS và AT chưa kiểm tra.

## Tổng kết

**Điểm nhớ:** dùng XHR khi khả năng quan sát phần gửi thực sự cần thiết, nhưng thiết kế giao diện quanh trạng thái có nghĩa chứ không quanh một con số. 100% là dữ kiện tiến độ của một giai đoạn; chấp nhận nghiệp vụ là một kết quả khác. Một bản demo đáng tin phải giữ rõ sự khác biệt này và nói thật về giới hạn kiểm thử của nó.

## Tài liệu tham khảo

- [WHATWG XMLHttpRequest Standard](https://xhr.spec.whatwg.org/) — mô hình XHR và thuật toán sự kiện.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/#fetching) — tầng fetch nền tảng và xử lý request body.
- [W3C File API](https://w3c.github.io/FileAPI/#file-section) — File, Blob và byte trong bộ nhớ.
- [MDN: XMLHttpRequest.upload](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload) — kênh upload và lưu ý đăng ký listener.
- [MDN: ProgressEvent.lengthComputable](https://developer.mozilla.org/en-US/docs/Web/API/ProgressEvent/lengthComputable) — điều kiện ý nghĩa của tổng.
- [MDN: XMLHttpRequest.timeout](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/timeout) — thời hạn yêu cầu.
- [MDN: XMLHttpRequest.abort()](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/abort) — hủy phía client.
- [MDN: Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects) — đóng gói biểu mẫu và boundary.
