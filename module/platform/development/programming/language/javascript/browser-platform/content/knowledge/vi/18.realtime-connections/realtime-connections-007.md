# Kết nối lại có backoff và đồng bộ dữ liệu sau gián đoạn

> **Trọng tâm bài học:** Phục hồi kênh đọc và đồng bộ lại dữ liệu bằng một chủ sở hữu, lịch chờ có giới hạn và điểm công bố nhất quán. **Nguyên tắc cốt lõi:** Mở lại kênh không đồng nghĩa đã theo kịp; chỉ gắn nhãn đồng bộ khi ảnh chụp và phần cập nhật nối tiếp đã được kiểm tra, còn callback của lượt cũ đã mất quyền ghi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt trạng thái kết nối với mức độ đồng bộ của dữ liệu đang hiển thị.
- Tính lịch chờ có backoff, jitter, số lần thử và giới hạn thời gian rõ ràng.
- Chọn một nơi sở hữu việc kết nối lại, thay vì chồng hai vòng phục hồi độc lập.
- Ghép ảnh chụp và cập nhật theo một hợp đồng phiên bản mà không làm mất khoảng chuyển giao.
- Ngăn callback cũ, timer cũ và kết quả sau khi dừng thay đổi mô hình hiện tại.
- Viết kiểm thử điều khiển được thời gian và thứ tự giao, đồng thời nói rõ điều chưa được kiểm chứng trên trình duyệt thật.

Một bảng thông tin lớp học đang hiển thị 11 chỗ còn lại thì kênh cập nhật bị ngắt. Vài giây sau, nguồn kết nối lại và báo đã mở. Có thể bỏ nhãn “dữ liệu cũ” ngay lúc đó không?

Không. Kênh truyền đã mở và dữ liệu ứng dụng đã theo kịp là hai kết luận khác nhau. Trong khoảng gián đoạn, lớp có thể đã chuyển qua nhiều phiên bản. Một kết nối mới không tự đưa những thay đổi ấy vào mô hình đang hiển thị. Ngược lại, cố kết nối lại liên tục cũng không làm dữ liệu đúng hơn nếu lịch sử không còn, phiên bị từ chối hoặc mã xử lý vẫn cho callback của kết nối cũ ghi lên kết quả mới.

Bài này tổ chức việc phục hồi thành một quy trình có giới hạn: dừng nguồn cũ, chờ theo chính sách, mở một lượt mới, lấy ảnh chụp nhất quán, ghép các cập nhật đã đệm và chỉ sau đó công bố trạng thái đồng bộ. Phòng thực hành là một tệp HTML hoàn toàn ngoại tuyến, có đồng hồ tiến bằng nút bấm và tập dữ kiện nhỏ cố định. Không có máy chủ, tài khoản hay kết nối mạng để cấu hình.

## 1. Bối cảnh và kiến thức cần có

Bạn nên biết object, mảng, closure, callback và thao tác DOM cơ bản. Kiến thức về `EventSource` hoặc `WebSocket` giúp liên hệ với nền tảng, nhưng không cần một kết nối thực để chạy ví dụ. Các tên `open`, `snapshot`, `message` trong fixture là callback của mô hình học tập, không phải một lớp bọc tương thích hoàn toàn với API nào.

Phạm vi bài chỉ là **nhận dữ liệu danh mục lớp học**. Không có lệnh ghi cần gửi lại. Việc gửi lại một tác vụ có tác dụng phụ đòi hỏi hợp đồng riêng, không thể suy ra từ bài phục hồi kênh đọc này.

## 2. Chốt bốn hợp đồng trước khi viết vòng kết nối lại

### 2.1. Hợp đồng của kênh truyền

Kênh mở cho biết có thể bắt đầu một cuộc trao đổi theo giao thức đang dùng. Nó chưa xác nhận rằng mọi sự kiện trong khoảng gián đoạn đã tới nơi, rằng ảnh chụp hợp lệ, hay rằng giao diện đã áp dụng thành công bản cập nhật cuối.

API `WebSocket` mô tả các trạng thái và sự kiện vòng đời, nhưng không cung cấp sẵn một phương thức tự phục hồi dữ liệu ứng dụng. Các quy tắc như “đọc lại danh mục”, “khôi phục từ cursor” và “bỏ qua phiên bản cũ” thuộc về hợp đồng sản phẩm. [WHATWG WebSockets](https://websockets.spec.whatwg.org/)

Không đổi `error` thành một chẩn đoán chắc chắn như mất mạng hoặc hết phiên chỉ vì trang nhận được sự kiện đó. Trong mô hình dưới đây, `unauthorized` là một **kết quả giả định đã được adapter phân loại rõ**, không phải điều suy đoán từ một sự kiện WebSocket hay EventSource gốc.

### 2.2. Hợp đồng của việc thử lại

Ít nhất phải trả lời:

| Câu hỏi | Quyết định cụ thể của phòng thực hành |
| --- | --- |
| Ai lập lịch? | Một controller duy nhất |
| Bao nhiêu lượt mở? | Tối đa 4, tính cả lượt đầu |
| Một lượt chờ mở và đồng bộ bao lâu? | 900 ms mô phỏng, gộp cả hai bước |
| Cửa sổ quan sát của một lần Bắt đầu? | Tối đa 6.000 ms mô phỏng, kể cả lúc đang live |
| Chờ giữa hai lần? | Backoff có trần, jitter tiêm vào và sàn chờ của fixture |
| Được tự thử lại khi nào? | Lỗi tạm thời, quá hạn đồng bộ hoặc phát hiện khoảng trống phiên bản |
| Khi nào dừng ngay? | Bị từ chối, dữ liệu sai hợp đồng, bộ đệm đầy hoặc adapter lỗi lập trình |
| Hết ngân sách rồi sao? | Dừng, giữ nhãn cũ/chưa có dữ liệu; chỉ người học mới khởi động một lượt mới |

Các con số là chính sách sư phạm, không phải thông số mạng được đo hoặc khuyến nghị dùng chung cho mọi ứng dụng. Cửa sổ 6.000 ms cố ý làm toàn bộ lượt mô phỏng hữu hạn. Một sản phẩm có thể dùng ngân sách theo từng đợt gián đoạn, nhưng phải định nghĩa rõ thời điểm bắt đầu và đặt lại ngân sách ấy.

### 2.3. Hợp đồng của dữ liệu

Lớp học duy nhất có một số `seats` và một `version` tăng liên tiếp. Mỗi phiên bản mang toàn bộ số chỗ của lớp, không phải phép cộng/trừ rời rạc. Mỗi bản cập nhật cũng mang `cursor`, một chuỗi để nguồn nhận biết vị trí đã công bố.

```json
{"version":3,"seats":9,"cursor":"leaf"}
```

Trong phòng thử:

- `version` là số nguyên từ 1 tới 6 và chỉ mô tả luồng của đúng lớp này.
- `seats` là số nguyên 0–30.
- `cursor` là một trong sáu chuỗi cố định của fixture.
- Nguồn cam kết sự kiện mới theo thứ tự phiên bản liên tiếp.
- Client không sắp xếp hoặc cộng số học lên `cursor`.
- Một ảnh chụp chứa `seats`, `version`, `cursor` thuộc **cùng một thời điểm logic**.
- Khi có ảnh chụp ở phiên bản V, client có thể bỏ các sự kiện đệm có phiên bản không lớn hơn V; các sự kiện tiếp theo phải nối liên tiếp.

Việc phiên bản tăng đúng 1 là hợp đồng riêng của nguồn giả. Không áp dụng phép kiểm `version + 1` cho một API chỉ hứa số phiên bản tăng, cho dữ liệu đã lọc mất một số sự kiện, hoặc cho nhiều phân vùng độc lập. Khi ấy phải đổi hợp đồng và phép kiểm khoảng trống, không vá bằng cách bỏ qua cảnh báo.

### 2.4. Hợp đồng công bố lên giao diện

Mỗi lần bắt đầu có một generation. Trong đó, mỗi lần mở có một đối tượng job riêng. Callback chỉ có quyền ghi khi cả generation lẫn job còn là hiện tại.

Khi dừng hoặc thay job:

1. Thu hồi quyền công bố trước.
2. Dọn watchdog và gọi hàm đóng fixture.
3. Hủy lịch chờ do controller sở hữu.
4. Không để callback được giao trễ mở lại trạng thái live.

Đây là một hàng rào logic. Nó không chứng minh rằng một dịch vụ thật đã ngừng mọi công việc. Kịch bản `late-old` cố ý giữ lại đúng một callback của nguồn đã đóng để kiểm tra sự khác biệt đó.

## 3. Backoff, jitter và ngân sách phải phối hợp với nhau

### 3.1. Tính độ chờ từ số lượt đã dùng

Sau lượt mở thứ `attempt`, trần backoff trong bài là:

```javascript
const capMs = Math.min(1600, 200 * 2 ** (attempt - 1));
const jitterMs = Math.floor(capMs * random()); // 0 <= random() < 1
const delayMs = Math.max(1, jitterMs, minWaitMs);
```

Với hàm ngẫu nhiên được tiêm luôn trả 0,5 và không có sàn chờ, các lần chờ sau lượt 1, 2, 3 lần lượt là 100, 200, 400 ms. Lượt 4 đã hết quyền mở thêm, nên không có lần chờ thứ tư.

Số 1 ở `Math.max` là sàn nhỏ riêng của mô hình để lịch không có chuỗi tác vụ cùng một mốc. Nó không biến jitter thành nguồn bảo đảm công bằng. Trong chạy thật, cần nguồn ngẫu nhiên và chính sách tải phù hợp; dùng 0,5 chỉ để kết quả bài có thể đối chiếu.

RFC 6455 bàn về chờ trước khi phục hồi sau đóng bất thường để tránh nhiều client cùng kết nối lại ngay. Backoff và jitter giúp giãn các lần thử, không biến lỗi không thể phục hồi thành lỗi tạm thời. [RFC 6455, mục 7.2.3](https://www.rfc-editor.org/rfc/rfc6455.html#section-7.2.3)

### 3.2. Không rút ngắn sàn chờ để nhét vào deadline

`minWaitMs` trong demo là dữ kiện của adapter giả. Nếu nguồn yêu cầu chờ ít nhất 7.000 ms trong khi cửa sổ chỉ còn 5.980 ms, controller dừng. Nó không thay 7.000 thành 5.000 rồi thử sớm.

Đừng biến trần backoff của client thành trần cho lời yêu cầu chờ của nguồn. Trong công thức, trần chỉ áp dụng lên phần jitter, còn sàn nguồn đi vào phép `max` sau đó. Quy tắc nào được phép retry vẫn phải được xác định trước; bị từ chối không được đưa vào công thức chờ.

### 3.3. Không đặt lại bộ đếm ngay khi nhận open

Nếu nguồn mở rồi đứt ngay, cứ reset ở `open` sẽ khiến “tối đa bốn lần” không còn giới hạn thực tế. Bài giữ bộ đếm suốt một lần Bắt đầu. Sự kiện mở không cấp thêm ngân sách.

Một thiết kế khác có thể reset sau khoảng hoạt động ổn định, nhưng cần tiêu chí riêng, chẳng hạn đã đồng bộ và hoạt động đủ lâu. Không đưa con số ấy vào bài rồi nhận là đã đo độ ổn định của hạ tầng.

Thử lại có thể khuếch đại tải của hệ thống đang lỗi; vì vậy cần giới hạn và tránh nhiều tầng cùng retry. Đây là lý do thiết kế một chủ sở hữu thay vì chỉ thêm thời gian chờ. [Amazon Builders’ Library: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

### 3.4. EventSource có chủ sở hữu phục hồi khác với mô hình này

`EventSource` có cơ chế kết nối lại của user agent, thời gian kết nối lại và last event ID. Trường `retry` của stream có quy tắc định dạng riêng; `close()` dừng nguồn đó. HTTP 204 là cách nguồn báo không tiếp tục kết nối lại theo cơ chế SSE. [WHATWG HTML: Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)

Vì vậy không đặt một vòng tạo `EventSource` mới ở mọi `error` trong khi đối tượng cũ vẫn tự phục hồi. Nếu muốn điều phối riêng, phải kết thúc rõ nguồn cũ và hiểu điều gì xảy ra với cursor, ngân sách và vòng đời. Demo không triển khai hay thay thế thuật toán SSE gốc; nó dùng adapter thuần để phơi bày chính sách ứng dụng.

## 4. Đồng bộ lại dữ liệu: mở trước, đệm, lấy ảnh chụp, ghép rồi công bố

### 4.1. Khoảng trống nếu chỉ đọc ảnh chụp rồi mới đăng ký

Giả sử một ảnh chụp được lấy ở V2. Trước khi đăng ký kênh, nguồn đã phát V3. Nếu nguồn không hứa replay sau cursor của ảnh chụp, client có thể ở V2 dù kênh đang mở và không có lỗi nào.

Điều cần là một hợp đồng chuyển giao, không phải một lời gọi API được đặt sát nhau. Bài chọn phương án sau cho fixture:

1. Mở lượt nhận cập nhật trước; những thông điệp tới sớm vào bộ đệm nhỏ.
2. Nhận một ảnh chụp nhất quán trong cùng phạm vi dữ liệu.
3. Tạo mô hình ứng viên từ ảnh chụp.
4. Bỏ sự kiện đệm đã nằm trong ảnh chụp.
5. Áp dụng liên tiếp phần còn lại; gặp khoảng trống thì không công bố ứng viên.
6. Khi ghép thành công, thay mô hình hiện tại và chuyển sang live.

Hợp đồng nguồn phải bảo đảm việc mở luồng và lấy ảnh chụp bao phủ khoảng chuyển giao ấy. Một client tự viết bộ đệm không thể tạo lại sự kiện mà nguồn chưa từng giữ hoặc chưa hứa giao.

### 4.2. Vì sao không tự sắp xếp đệm theo version?

Nguồn của bài hứa thứ tự. Nếu nhận V4 trước V3 thì giả định ấy đã bị phá; tự sắp xếp có thể làm bài kiểm tra nhìn đẹp trong khi giấu vấn đề. Mô hình kết thúc lượt hiện tại và phục hồi trong ngân sách. Với nguồn cho phép đảo thứ tự, phải có cửa sổ chờ hữu hạn, quy tắc hoàn tất và điều kiện xác định mất dữ liệu riêng.

### 4.3. Cursor đã nhận không nhất thiết là cursor đã áp dụng

`cursor` chỉ được cập nhật cùng dữ liệu đã kiểm tra và được công bố. Nếu V3 đang đệm trong lúc chờ ảnh chụp, việc đã nhận chuỗi cursor của V3 không có nghĩa ứng dụng đã ở V3.

Điểm kiểm tra trong demo nằm trong bộ nhớ. Nếu trang bị đóng sau khi công bố, mọi trạng thái bị mất. Bài không hứa xử lý đúng một lần qua crash, nhiều tab hay nhiều thiết bị. Cursor resume cũng chỉ có ích khi nguồn định nghĩa ý nghĩa, thời hạn lưu và cách báo lịch sử không còn.

### 4.4. Lịch sử hết hạn không có nghĩa được phép nối tiếp đoán

Kịch bản `history-expired` cho ảnh chụp V4 dù checkpoint cũ là V1. Ảnh chụp thay thế toàn bộ trạng thái của một lớp nên có thể nhảy tới V4; sự kiện nối sau đó bắt đầu ở V5. Đây không phải bỏ mất một phép tăng cần cộng lại.

Nếu nghiệp vụ cần từng sự kiện, ví dụ nhật ký phải đối soát đủ, một ảnh chụp hiện tại không thay thế bằng chứng về các sự kiện đã mất. Bài chỉ hiển thị số chỗ hiện tại của một lớp, không làm sổ sự kiện bắt buộc giữ đủ.

### 4.5. Sơ đồ phục hồi của mô hình đóng

Sơ đồ đọc theo quyền công bố và ngân sách, không mô tả thuật toán kết nối lại gốc của SSE hay một giao thức replay. Mỗi lần quay lại mở vẫn tiêu thụ cùng ngân sách của lượt hiện tại.

```mermaid
flowchart TD
    A["Bắt đầu lượt mới, thu hồi generation cũ"] --> B["Đặt giới hạn lượt và deadline"]
    B --> C["Mở đúng một job, truyền checkpoint đã công bố"]
    C --> D{"Kết quả của job hiện tại?"}
    D -->|Bị từ chối| E["Dừng, yêu cầu người dùng quyết định"]
    D -->|Tạm thời hoặc quá hạn| F["Thu hồi job và dọn công việc"]
    D -->|Open| G["Syncing: đệm hữu hạn và chờ snapshot"]
    G --> H{"Snapshot và từng record hợp lệ?"}
    H -->|Không| I["Dừng vì sai hợp đồng"]
    H -->|Có| J{"Đệm nối tiếp được snapshot?"}
    J -->|Không, GAP| F
    J -->|Có| K["Công bố view và cursor cùng lúc"]
    K --> L["Live: chỉ nhận phiên bản nối tiếp"]
    L -->|Gián đoạn hoặc GAP| F
    F --> M{"Còn lượt và lịch hợp lệ trước deadline?"}
    M -->|Không| N["Dừng, dữ liệu cũ không còn nhãn synced"]
    M -->|Có| O["Chờ max của jitter và sàn nguồn"]
    O --> C
    G -->|Đệm đầy| P["Dừng RESYNC_REQUIRED, không công bố nửa chừng"]
    G -->|Watchdog| F
    L -->|Deadline hoặc Dừng| N
    C --> Q["Mọi callback kiểm generation và job"]
    Q -->|Hết quyền| R["Bỏ callback, không đổi view hay lịch"]
```

## 5. Ví dụ hoàn chỉnh: bàn phục hồi lớp học ngoại tuyến

### 5.1. Đầu vào, đầu ra và những gì không có

**Hành trình đầu-cuối để nghiệm thu bản sao:** chọn `recover`, Bắt đầu rồi tiến tới 200 ms để nhận V2/11 chỗ/cursor `twig` nhưng chưa đồng bộ. Tới 540 ms, V3 đã đệm mà checkpoint vẫn `twig`; tới 570 ms mới công bố V3/9 chỗ/cursor `leaf`; tới 680 ms đạt V4/8 chỗ. Tiếp tục tới 6.000 ms phải dừng BUDGET và mất nhãn synced. Chạy độc lập `denied` để kiểm chứng chỉ một lượt mở, hoặc `buffer-full` để thấy view vẫn null khi không thể ghép; không cộng dồn các kịch bản.

Tạo tệp HTML cục bộ, chép toàn bộ mã sau rồi mở. Không cần thư viện, máy chủ hoặc truy cập Internet. Các nút tiến đồng hồ không gọi `setTimeout`; chúng chạy các callback đã xếp theo mốc mô phỏng trong bộ nhớ.

Một lần Bắt đầu luôn có tối đa 4 lượt mở, bộ đệm tối đa 4 cập nhật và cửa sổ 6.000 ms mô phỏng. Nhật ký chỉ giữ 35 dòng. Dữ liệu có một lớp và tối đa phiên bản 6; không có endpoint nhập tùy ý, token, cookie, lưu trữ bền vững hoặc tác vụ ghi.

Đầu ra cần quan sát là `phase`, `reason`, phiên bản đã công bố, cursor đã công bố, số lượt mở và mốc chờ tiếp. `live` chỉ xuất hiện sau bước ghép ảnh chụp. Kết nối đang mở nhưng chưa có ảnh chụp ở `syncing` và không được gắn nhãn đã đồng bộ.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
<title>Phòng phục hồi lớp học ngoại tuyến</title>
<style>
body{font:17px/1.55 system-ui,sans-serif;max-width:64rem;margin:2rem auto;padding:0 1rem;color:#172033;background:#fafbfe}
button,select{font:inherit;margin:.3rem;padding:.45rem .65rem}button:focus-visible,select:focus-visible{outline:3px solid #795000;outline-offset:3px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:1rem;background:#eef2f8;border:1px solid #b8c1d0}
.notice{padding:.8rem;border-left:5px solid #815900;background:#fff6dc}
</style>
</head>
<body>
<h1>Phục hồi kênh và dữ liệu</h1>
<p class="notice">Mô hình hoàn toàn ngoại tuyến. Thời gian dưới đây do bạn tiến bằng nút, không phải số đo mạng.</p>
<label for="scenario">Kịch bản cố định</label>
<select id="scenario">
<option value="recover">Phục hồi và ghép đệm</option>
<option value="gap">Khoảng trống phiên bản</option>
<option value="history-expired">Lịch sử cũ không còn</option>
<option value="denied">Bị từ chối, không thử lại</option>
<option value="always-down">Nguồn luôn gián đoạn</option>
<option value="never-opens">Không mở được trong hạn</option>
<option value="slow-snapshot">Mở nhưng không có ảnh chụp</option>
<option value="server-wait">Sàn chờ vượt ngân sách</option>
<option value="buffer-full">Bộ đệm hữu hạn đã đầy</option>
<option value="late-old">Callback cũ được giao muộn</option>
</select>
<div>
<button id="start" type="button">Bắt đầu lượt mới</button>
<button id="tick100" type="button">Tiến 100 ms</button>
<button id="tick500" type="button">Tiến 500 ms</button>
<button id="tick1000" type="button">Tiến 1.000 ms</button>
<button id="stop" type="button">Dừng</button>
<button id="checks" type="button">Chạy tự kiểm logic</button>
</div>
<p id="status" role="status" aria-live="polite"></p>
<pre id="report"></pre>
<h2>Nhật ký mô phỏng</h2>
<pre id="log"></pre>
<p id="checkResult"></p>
<script>
"use strict";

const PROFILES = Object.freeze([
  "recover", "gap", "history-expired", "denied", "always-down",
  "never-opens", "slow-snapshot", "server-wait", "buffer-full", "late-old"
]);
const CURSORS = Object.freeze(["seed", "twig", "leaf", "branch", "crown", "shade"]);
const SEATS = Object.freeze([12, 11, 9, 8, 7, 6]);

function record(version) {
  return {version, seats: SEATS[version - 1], cursor: CURSORS[version - 1]};
}
function parseRecord(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      !Number.isInteger(value.version) || value.version < 1 || value.version > 6 ||
      !Number.isInteger(value.seats) || value.seats < 0 || value.seats > 30 ||
      !CURSORS.includes(value.cursor)) throw new Error("SCHEMA");
  return {version: value.version, seats: value.seats, cursor: value.cursor};
}

function makeClock() {
  let now = 0, serial = 0;
  const tasks = new Map();
  return Object.freeze({
    now: () => now,
    set(delay, fn) {
      if (!Number.isFinite(delay) || delay < 0 || typeof fn !== "function") {
        throw new Error("CLOCK_ARGUMENT");
      }
      const id = ++serial;
      tasks.set(id, {at: now + delay, fn});
      return id;
    },
    clear(id) { tasks.delete(id); },
    pending: () => tasks.size,
    advance(ms) {
      if (!Number.isInteger(ms) || ms < 0 || ms > 10000) throw new Error("CLOCK_STEP");
      const target = now + ms;
      let executed = 0;
      while (true) {
        const due = [...tasks.entries()]
          .filter(([, task]) => task.at <= target)
          .sort((a, b) => a[1].at - b[1].at || a[0] - b[0])[0];
        if (!due) break;
        if (++executed > 500) throw new Error("CLOCK_RUNAWAY");
        const [id, task] = due;
        tasks.delete(id);
        now = task.at;
        task.fn();
      }
      now = target;
      return executed;
    }
  });
}

function makeFixture(clock, profile) {
  if (!PROFILES.includes(profile)) throw new Error("PROFILE");
  const calls = [];
  function plan(attempt) {
    const open = [20, "open"];
    const snap = (at, v) => [at, "snapshot", record(v)];
    const msg = (at, v, late = false) => [at, "message", record(v), late];
    const down = (at, kind = "transient", minWaitMs = 0) =>
      [at, "close", {kind, minWaitMs}];
    if (profile === "denied") return [down(20, "unauthorized")];
    if (profile === "always-down") return [down(20)];
    if (profile === "never-opens") return [];
    if (profile === "slow-snapshot") return [open];
    if (profile === "server-wait") return [down(20, "transient", 7000)];
    if (profile === "buffer-full") {
      return [open, msg(30, 2), msg(40, 3), msg(50, 4), msg(60, 5),
        msg(70, 6), snap(200, 1)];
    }
    if (profile === "gap") {
      return attempt === 1
        ? [open, snap(60, 1), msg(100, 3)]
        : [open, msg(40, 4), snap(70, 3)];
    }
    if (profile === "history-expired") {
      return attempt === 1
        ? [open, snap(60, 1), down(100)]
        : [open, snap(60, 4), msg(100, 5)];
    }
    if (profile === "late-old") {
      return attempt === 1
        ? [open, snap(60, 1), down(100), msg(250, 6, true)]
        : [open, snap(60, 2), msg(100, 3)];
    }
    return attempt === 1
      ? [open, snap(60, 1), msg(120, 2), down(200, "transient", 300)]
      : [open, msg(40, 3), snap(70, 2), msg(100, 3), msg(180, 4)];
  }
  return Object.freeze({
    history: () => calls.map(item => ({...item})),
    open(attempt, cursor, handlers) {
      calls.push({attempt, after: cursor, at: clock.now()});
      let closed = false;
      const cancellable = new Set();
      // Không callback đồng bộ trong open; mọi giao được xếp qua clock.
      for (const [after, type, data, keepAfterClose = false] of plan(attempt)) {
        const id = clock.set(after, () => {
          cancellable.delete(id);
          if (!closed || keepAfterClose) handlers[type](data && {...data});
        });
        if (!keepAfterClose) cancellable.add(id);
      }
      return () => {
        if (closed) return;
        closed = true;
        for (const id of cancellable) clock.clear(id);
        cancellable.clear();
      };
    }
  });
}

function makeController(clock, source, random = () => 0.5) {
  const MAX_ATTEMPTS = 4, RUN_MS = 6000, SYNC_MS = 900, BUFFER_MAX = 4;
  let generation = 0, active = false, current = null;
  let retryTimer = null, deadlineTimer = null, until = 0;
  let phase = "idle", reason = "", attempts = 0, nextAt = null;
  let view = null, duplicates = 0, published = 0;
  const logs = [];
  function note(text) {
    logs.push(`${clock.now()} ms: ${text}`);
    if (logs.length > 35) logs.shift();
  }
  function dropCurrent() {
    const old = current;
    current = null; // Thu hồi quyền trước khi đóng nguồn.
    if (!old) return;
    clock.clear(old.watch);
    old.close();
  }
  function stop(why = "USER") {
    active = false;
    generation++;
    clock.clear(retryTimer);
    clock.clear(deadlineTimer);
    retryTimer = deadlineTimer = null;
    nextAt = null;
    dropCurrent();
    phase = "stopped";
    reason = why;
    note(`Dừng: ${why}`);
  }
  function own(run, job) {
    if (!active || run !== generation || current !== job) return false;
    if (clock.now() >= until) { stop("BUDGET"); return false; }
    return true;
  }
  function retry(why, minWaitMs = 0) {
    dropCurrent();
    if (!active) return;
    if (attempts >= MAX_ATTEMPTS) { stop("ATTEMPTS"); return; }
    const r = random();
    if (!Number.isFinite(r) || r < 0 || r >= 1 ||
        !Number.isInteger(minWaitMs) || minWaitMs < 0) {
      stop("POLICY"); return;
    }
    const cap = Math.min(1600, 200 * 2 ** (attempts - 1));
    const delay = Math.max(1, Math.floor(cap * r), minWaitMs);
    if (delay >= until - clock.now()) { stop("BUDGET"); return; }
    phase = "waiting";
    reason = why;
    nextAt = clock.now() + delay;
    const run = generation;
    note(`Chờ ${delay} ms sau ${why}; không reset số lượt tại open`);
    retryTimer = clock.set(delay, () => {
      retryTimer = null;
      if (!active || generation !== run) return;
      nextAt = null;
      dial();
    });
  }
  function dial() {
    if (!active) return;
    if (clock.now() >= until) { stop("BUDGET"); return; }
    if (attempts >= MAX_ATTEMPTS) { stop("ATTEMPTS"); return; }
    attempts++;
    const run = generation;
    const job = {close: () => {}, watch: null, buffer: []};
    current = job;
    phase = "connecting";
    reason = "";
    note(`Mở lượt ${attempts}, checkpoint ${view ? view.cursor : "chưa có"}`);
    job.watch = clock.set(SYNC_MS, () => {
      if (own(run, job)) retry("SYNC_TIMEOUT");
    });
    const handlers = {
      open() {
        if (!own(run, job) || phase !== "connecting") return;
        phase = "syncing";
        note("Kênh giả mở; chưa công bố đồng bộ");
      },
      snapshot(raw) {
        if (!own(run, job) || phase !== "syncing") return;
        let candidate;
        try { candidate = parseRecord(raw); }
        catch { stop("SCHEMA"); return; }
        if (view && candidate.version < view.version) {
          stop("SNAPSHOT_REGRESSION"); return;
        }
        let applied = 1, skipped = 0;
        for (const event of job.buffer) {
          if (event.version <= candidate.version) { skipped++; continue; }
          if (event.version !== candidate.version + 1) { retry("GAP"); return; }
          candidate = {...event};
          applied++;
        }
        // Công bố một lần sau khi ghép toàn bộ đệm thành công.
        view = {...candidate};
        published += applied;
        duplicates += skipped;
        job.buffer.length = 0;
        clock.clear(job.watch);
        phase = "live";
        reason = "";
        note(`Đồng bộ tới V${view.version}; cursor ${view.cursor}`);
      },
      message(raw) {
        if (!own(run, job)) return;
        if (phase !== "syncing" && phase !== "live") return;
        let event;
        try { event = parseRecord(raw); }
        catch { stop("SCHEMA"); return; }
        if (phase === "syncing") {
          if (job.buffer.length >= BUFFER_MAX) { stop("RESYNC_REQUIRED"); return; }
          job.buffer.push(event);
          note(`Đệm V${event.version}, chưa đổi checkpoint`);
          return;
        }
        if (event.version <= view.version) {
          duplicates++;
          note(`Bỏ bản không mới hơn: V${event.version}`);
          return;
        }
        if (event.version !== view.version + 1) { retry("GAP"); return; }
        view = {...event};
        published++;
        note(`Áp dụng V${view.version}`);
      },
      close(result) {
        if (!own(run, job)) return;
        if (!result) { stop("PERMANENT"); return; }
        if (result.kind === "unauthorized") { stop("SIGN_IN_REQUIRED"); return; }
        if (result.kind !== "transient") { stop("PERMANENT"); return; }
        retry("TRANSIENT", result.minWaitMs);
      }
    };
    try { job.close = source.open(attempts, view ? view.cursor : null, handlers); }
    catch { stop("ADAPTER"); }
  }
  return Object.freeze({
    start() {
      stop("RESTART");
      view = null;
      attempts = duplicates = published = 0;
      logs.length = 0;
      active = true;
      const run = ++generation;
      until = clock.now() + RUN_MS;
      deadlineTimer = clock.set(RUN_MS, () => {
        if (active && generation === run) stop("BUDGET");
      });
      dial();
    },
    stop,
    snapshot() {
      return {
        active, phase, reason, attempts, nextAt, until,
        synced: active && phase === "live",
        view: view && {...view}, duplicates, published,
        logs: [...logs]
      };
    }
  });
}

function makeWorld(profile, random) {
  const clock = makeClock();
  const source = makeFixture(clock, profile);
  const controller = makeController(clock, source, random);
  return {clock, source, controller};
}

function runChecks() {
  let passed = 0;
  const check = (ok, label) => {
    if (!ok) throw new Error(`CHECK: ${label}`);
    passed++;
  };
  const run = name => {
    const world = makeWorld(name);
    world.controller.start();
    return world;
  };
  let w = run("recover");
  check(w.controller.snapshot().phase === "connecting", "chưa open");
  w.clock.advance(20);
  check(w.controller.snapshot().phase === "syncing" && !w.controller.snapshot().synced, "open chưa sync");
  w.clock.advance(180);
  check(w.controller.snapshot().phase === "waiting" && w.controller.snapshot().view.version === 2, "mất kênh giữ V2 cũ");
  check(w.controller.snapshot().nextAt === 500, "sàn chờ 300");
  w.clock.advance(340);
  check(w.controller.snapshot().view.version === 2 && !w.controller.snapshot().synced, "V3 đệm chưa checkpoint");
  w.clock.advance(30);
  check(w.controller.snapshot().view.version === 3 && w.controller.snapshot().synced, "snapshot V2 cộng V3");
  check(w.source.history()[1].after === "twig", "resume bằng checkpoint đã áp dụng");
  w.clock.advance(110);
  check(w.controller.snapshot().view.version === 4 && w.controller.snapshot().duplicates === 1, "bỏ lặp V3");
  w.clock.advance(5320);
  check(w.controller.snapshot().reason === "BUDGET" && !w.controller.snapshot().synced, "hết cửa sổ hữu hạn");
  check(w.clock.pending() === 0, "dọn lượt recover");
  w = run("gap");
  w.clock.advance(100);
  check(w.controller.snapshot().reason === "GAP" && w.controller.snapshot().view.version === 1, "không nhảy qua V2 bằng message");
  w.clock.advance(170);
  check(w.controller.snapshot().synced && w.controller.snapshot().view.version === 4, "snapshot mới lấp khoảng trống");
  w.controller.stop();
  check(w.clock.pending() === 0, "stop xóa timers");
  w = run("history-expired");
  w.clock.advance(300);
  check(w.controller.snapshot().view.version === 5, "snapshot thay thế có thể nhảy V1 tới V4");
  w = run("denied");
  w.clock.advance(6000);
  check(w.controller.snapshot().reason === "SIGN_IN_REQUIRED" && w.source.history().length === 1, "không retry bị từ chối");
  w = run("always-down");
  w.clock.advance(1000);
  check(w.controller.snapshot().attempts === 4 && w.controller.snapshot().reason === "ATTEMPTS", "tối đa bốn lượt");
  check(w.source.history().map(x => x.at).join(",") === "0,120,340,760", "lịch backoff cố định");
  check(w.clock.pending() === 0, "không có lần chờ thứ tư");
  w = run("never-opens");
  w.clock.advance(5000);
  check(w.controller.snapshot().reason === "ATTEMPTS" && w.controller.snapshot().attempts === 4, "watchdog mở");
  w = run("slow-snapshot");
  w.clock.advance(900);
  check(w.controller.snapshot().reason === "SYNC_TIMEOUT" && !w.controller.snapshot().synced, "watchdog gồm snapshot");
  w = run("server-wait");
  w.clock.advance(20);
  check(w.controller.snapshot().reason === "BUDGET" && w.source.history().length === 1, "không rút ngắn sàn nguồn");
  w = run("buffer-full");
  w.clock.advance(70);
  check(w.controller.snapshot().reason === "RESYNC_REQUIRED" && w.controller.snapshot().view === null, "đệm có giới hạn");
  w = run("late-old");
  w.clock.advance(250);
  check(w.controller.snapshot().view.version === 1 && w.controller.snapshot().phase === "syncing", "callback cũ V6 không ghi đệm mới");
  w.clock.advance(50);
  check(w.controller.snapshot().view.version === 3, "nguồn mới tiếp tục V3");
  w.controller.stop();
  const before = JSON.stringify(w.controller.snapshot().view);
  w.clock.advance(6000);
  check(JSON.stringify(w.controller.snapshot().view) === before && w.clock.pending() === 0, "sau stop không sống lại");
  w = run("recover");
  w.clock.advance(200);
  w.controller.stop();
  w.clock.advance(1000);
  check(w.source.history().length === 1, "stop hủy lịch chờ");
  const copy = w.controller.snapshot();
  copy.view.seats = 999;
  check(w.controller.snapshot().view.seats === 11, "snapshot công khai là bản sao");
  check(!w.controller.snapshot().synced, "có dữ liệu không bằng đã đồng bộ");
  return passed;
}

function mount() {
  const get = id => document.getElementById(id);
  let world = makeWorld(get("scenario").value);
  function paint() {
    const state = world.controller.snapshot();
    get("status").textContent = state.synced
      ? `Đã ghép dữ liệu tới V${state.view.version} trong mô hình.`
      : state.view ? "Đang giữ dữ liệu cũ, chưa đồng bộ." : "Chưa có dữ liệu đã đồng bộ.";
    const {logs, ...summary} = state;
    get("report").textContent = JSON.stringify({nowMs: world.clock.now(), ...summary,
      scheduledCallbacks: world.clock.pending(), sourceCalls: world.source.history()}, null, 2);
    get("log").textContent = logs.join("\n");
  }
  get("scenario").addEventListener("change", () => {
    world.controller.stop("CHANGED");
    world = makeWorld(get("scenario").value);
    get("checkResult").textContent = "";
    paint();
  });
  get("start").addEventListener("click", () => { world.controller.start(); paint(); });
  for (const [id, ms] of [["tick100", 100], ["tick500", 500], ["tick1000", 1000]]) {
    get(id).addEventListener("click", () => { world.clock.advance(ms); paint(); });
  }
  get("stop").addEventListener("click", () => { world.controller.stop(); paint(); });
  get("checks").addEventListener("click", () => {
    try { get("checkResult").textContent = `${runChecks()} điều kiện logic PASS; không phải kiểm thử mạng/trình duyệt.`; }
    catch (error) { get("checkResult").textContent = `Chưa đạt: ${error.message}`; }
  });
  paint();
}
mount();
</script>
</body>
</html>
```

### 5.2. Đọc mô hình theo nơi sở hữu công việc

`makeClock` chỉ xếp các tác vụ theo thời điểm và thứ tự tạo. Nó xóa tác vụ trước khi gọi callback. Vì vậy một callback có thể xếp tiếp một việc khác mà không bị gọi lại từ cùng mục hàng chờ. Giới hạn 500 tác vụ mỗi lần tiến là hàng rào kiểm tra mô hình, không phải kỹ thuật xử lý mạng.

`makeFixture` chỉ chọn dữ kiện đã viết sẵn. Hàm `open` nhận checkpoint làm đầu vào cho nhật ký; các nhánh mô phỏng thể hiện cách nguồn có thể phục hồi hoặc không còn lịch sử. Nó không đọc stream SSE, không thực hiện handshake WebSocket và không xác thực một tài khoản.

`makeController` sở hữu đúng một job hiện tại, một lịch retry và một hạn toàn lượt. Watchdog sống cùng job cho tới lúc ghép ảnh chụp thành công. Hàm `own` là cửa kiểm tra chung cho mọi callback của nguồn. Trong khi đã dừng, callback vẫn có thể được gọi nhưng không còn quyền thay mô hình.

`mount` không được quyền quyết định retry từ dòng chữ hiển thị. Nó đọc ảnh chụp trạng thái sau một thao tác và gán `textContent`. Không có một vòng phục hồi thứ hai ẩn trong UI.

### 5.3. Vì sao ghép ứng viên trước khi thay view?

Giả sử ảnh chụp là V2 nhưng bộ đệm chỉ có V4. Nếu thay `view` sang V2 và bật live trước khi xét đệm, UI sẽ tạm khẳng định đã đồng bộ rồi ngay sau đó mới báo khoảng trống. Mã tạo `candidate`, xét toàn bộ chuỗi, rồi chỉ công bố khi đạt hợp đồng.

Nếu ghép thất bại, `view` trước đó vẫn là bản đã công bố cuối. Nó được gắn nhãn cũ bởi `phase = waiting`. Không có cập nhật nửa chừng bị coi là điểm khôi phục mới.

Sự kiện live không lớn hơn phiên bản hiện tại bị bỏ. Việc này dựa vào cam kết nguồn rằng một phiên bản đã công bố không đổi ý nghĩa. Nếu cùng phiên bản nhưng giá trị có thể thay đổi, cần một cơ chế nhận diện/đối chiếu khác; chỉ so số phiên bản không đủ.

### 5.4. Vì sao watchdog không bị reset bởi mọi message?

Trong giai đoạn đồng bộ, có thể nhận nhiều cập nhật mà vẫn thiếu ảnh chụp. Reset watchdog theo mọi message sẽ cho phép đệm mãi. Bài tính 900 ms từ đầu một lượt mở cho tới lúc ghép xong. Hết hạn thì đóng lượt đó và chỉ thử lại nếu ngân sách cho phép.

Sau khi live, watchdog đồng bộ được dọn. Bài không dùng heartbeat để chứng minh dữ liệu còn mới. Cửa sổ toàn lượt vẫn kết thúc tại 6.000 ms để mô phỏng hữu hạn. Khi dừng vì ngân sách, dữ liệu cũ vẫn hiển thị nhưng không mang nhãn đang đồng bộ.

### 5.5. Bản sao công khai và dữ liệu nhúng

Mỗi lần `snapshot()` trả một object mới; `view` và `logs` cũng được sao chép. Người đọc báo cáo không thể gán `copy.view.seats` rồi làm thay mô hình nội bộ. Dữ liệu chỉ có số và chuỗi nên bản sao nông ở ranh giới này là đủ cho cấu trúc cụ thể; không suy ra rằng mọi object lồng nhau đều đã bất biến.

`parseRecord` tạo object mới sau kiểm tra kiểu và miền. Nó không chứng minh dữ liệu đến từ một bên có quyền. Fixture đã được đóng theo tập đầu vào, không phải một mô hình phân quyền sản xuất.

### 5.6. Mã đóng nguồn và mã chặn callback có nhiệm vụ khác nhau

Hầu hết callback fixture được hủy khi đóng. Riêng `late-old` để một cập nhật V6 được giao sau đóng. Đây là bài kiểm tra chủ sở hữu: nếu callback chỉ nhìn `active`, nó có thể thấy một lượt mới đang active và ghi nhầm. So sánh cả generation và job ngăn lỗi ấy.

Dọn công việc giúp giảm lượng việc còn chạy; thu hồi quyền công bố bảo vệ kết quả. Một trong hai không thay thế điều còn lại. Nếu hệ thống thật không thể ngắt một việc, nó vẫn cần kết thúc hoặc báo trạng thái còn chờ theo hợp đồng của chính nó.

## 6. Chạy theo hành trình có mốc đối chiếu

### 6.1. Phục hồi bình thường nhưng không đánh đồng open với live

Chọn `recover`, bấm Bắt đầu rồi tiến 100 ms hai lần. Tại 200 ms, báo cáo có `phase: waiting`, view V2/11 chỗ/cursor `twig`, `nextAt: 500`. Dữ liệu vẫn nhìn thấy nhưng status nói chưa đồng bộ.

Tiến 100 ms ba lần để tới 500 ms: lượt mở thứ hai bắt đầu với checkpoint `twig`. Tiến thêm 100 ms: tại 600 ms, ảnh chụp V2 đã ghép V3 đệm; view ở V3/9 chỗ/cursor `leaf`, đã đồng bộ. Tiến 100 ms nữa để tới 700 ms, view ở V4/8 chỗ. Bản V3 giao lặp ở 600 ms không làm giảm view; bộ đếm duplicates bằng 1.

Hàm tự kiểm còn đi tới 540 ms và 570 ms bằng clock trực tiếp. Ở 540 ms, V3 đã vào đệm nhưng checkpoint công bố vẫn là `twig`. Ở 570 ms, ứng viên đã ghép xong nên checkpoint mới thành `leaf`.

### 6.2. Khoảng trống phải dẫn tới khôi phục có điều kiện

Ở `gap`, tại 100 ms nhận message V3 khi view đang V1. Controller không công bố V3, không tự gán V2, và không giữ nhãn live. Nó chuyển sang waiting vì GAP.

Lượt thứ hai bắt đầu tại 200 ms. Ở 240 ms, V4 đến trước ảnh chụp. Ảnh chụp V3 ở 270 ms cùng V4 đệm tạo kết quả V4. Việc nhảy từ view cũ V1 tới ảnh chụp V3 là hợp lệ vì ảnh chụp thay thế toàn bộ một lớp theo hợp đồng; một message đơn lẻ thì không được quyền làm điều đó.

### 6.3. Bị từ chối không đi qua công thức retry

Chọn `denied`, bắt đầu và tiến 100 ms. Báo cáo dừng với `SIGN_IN_REQUIRED`, số lượt mở là 1. Tiến thêm nhiều lần cũng không xuất hiện lượt thứ hai.

Tên trạng thái là lời mô tả hướng xử lý của fixture. Trang không có nút đăng nhập, không giữ thông tin phiên và không làm bất kỳ thao tác xác thực nào. Tín hiệu không rõ nguyên nhân ngoài đời không được gắn nhãn này chỉ để tiếp tục tự động thử.

### 6.4. Một lượt mở thành công không cấp ngân sách vô hạn

Ở `always-down`, các lượt mở xảy ra tại 0, 120, 340, 760 ms. Lỗi sau lượt thứ tư tại 780 ms dẫn tới ATTEMPTS, không có retry timer thứ tư. Tự kiểm đối chiếu cả số lượt lẫn mảng thời điểm; đếm thông báo trên UI không đủ.

Ở `never-opens`, watchdog chờ đủ 900 ms mỗi lần. Ở `slow-snapshot`, kênh đã mở nhưng vẫn quá hạn nếu ảnh chụp không tới. Hai ca có cùng nhu cầu giới hạn chờ nhưng khác giai đoạn, giúp tránh chỉ bảo vệ bước `open`.

### 6.5. Đệm đầy và dữ liệu cũ được giao trễ

Ở `buffer-full`, năm message tới trước ảnh chụp trong khi giới hạn là bốn. Controller dừng RESYNC_REQUIRED và view còn null. Nó không mở rộng mảng vô hạn để cố giữ nhãn đang phục hồi.

Ở `late-old`, callback V6 từ job cũ chạy tại 250 ms. Lượt mới đang ở syncing nhưng không nhận V6 đó vào đệm. Ở 300 ms, nguồn mới đưa view tới V3. Mốc này kiểm tra tính đúng của quyền công bố, không đo độ trễ của một trình duyệt.

## 7. Kiểm thử đúng lớp, không coi mô phỏng là giao thức thật

Nút tự kiểm chạy `runChecks()` trên các world mới, không chạm world đang hiển thị. Các điều kiện bao gồm mốc mở, sàn chờ, checkpoint trước/sau ghép, dữ liệu lặp, khoảng trống, từ chối, watchdog, bộ đệm đầy và callback cũ.

Có thể kiểm tra riêng controller bằng một adapter tối thiểu chỉ giữ callback. Đoạn sau dùng các khai báo trong script HTML, đặt trong cùng scope để chạy; không phải một tệp độc lập và không tạo kết nối:

```javascript
const clock = makeClock();
let oldHandlers;
const source = {
  open(attempt, cursor, handlers) {
    oldHandlers = handlers;
    return () => {};
  }
};
const controller = makeController(clock, source);
controller.start();
oldHandlers.open();
oldHandlers.snapshot(record(1));
controller.stop();
oldHandlers.message(record(2));
if (controller.snapshot().view.version !== 1 || controller.snapshot().synced) {
  throw new Error("Callback sau stop không được công bố");
}
```

Bảng bằng chứng cần giữ đúng ý nghĩa:

| Lớp kiểm tra | Có thể kết luận | Không được kết luận |
| --- | --- | --- |
| Phân tích cú pháp script | Đoạn JS được parser chấp nhận | DOM, mạng hoặc giao thức chạy đúng |
| Đồng hồ tay và fixture | Chính sách mở/chờ/giới hạn khớp lịch đã viết | Timer nền của trình duyệt đạt đúng mốc |
| Controller với callback điều khiển | Job cũ không ghi và ghép dữ kiện khớp hợp đồng | Nguồn thật giữ/replay đủ sự kiện |
| DOM shim | Handler gán text/trạng thái theo dữ kiện | Layout, focus và đọc màn hình đạt yêu cầu |
| Trình duyệt thật, nếu đã thực hiện | Chỉ thao tác và môi trường thực sự được ghi lại | Mọi engine, mọi điều kiện mạng hoặc mọi AT đều đạt |

Bản bài này dùng fixture ngoại tuyến. Chưa có bằng chứng về native SSE/WebSocket, HTTP, reconnect của user agent, CORS, timer khi tab nền, thao tác bàn phím, focus, công nghệ hỗ trợ hoặc hiệu năng. Các nguồn chuẩn giải thích ngữ nghĩa nền tảng, không thay cho những phép thử còn thiếu đó.

Khi tiếp tục kiểm chứng một sản phẩm được phép thử, hãy xác định trước hành trình và môi trường, không thay fixture bằng một URL bất kỳ rồi coi kết quả là bài kiểm tra tương đương. Hợp đồng nguồn thật, quyền truy cập và quy tắc phục hồi phải được xác định riêng.

## Lỗi thường gặp và cách sửa

### Tạo nguồn mới ở mỗi error nhưng không đóng nguồn cũ

**Biểu hiện:** dữ liệu lặp hoặc số callback tăng sau mỗi gián đoạn. **Nguyên nhân:** có nhiều chủ sở hữu việc phục hồi, đặc biệt khi API đã tự reconnect. **Hướng sửa:** chọn một tầng lập lịch; trước khi thay nguồn, thu hồi quyền và kết thúc nguồn cũ đúng API. Trong bài, chỉ `dial()` tạo job.

### Reset attempts tại open

**Biểu hiện:** báo tối đa bốn lần nhưng nguồn flapping vẫn mở mãi. **Nguyên nhân:** thành công ở kênh truyền bị coi là hoàn tất đợt phục hồi. **Hướng sửa:** giữ ngân sách theo phạm vi đã định nghĩa; nếu muốn reset theo ổn định, phải có tiêu chí và kiểm thử riêng. Không thêm reset vào handler open của demo.

### Rút sàn chờ xuống phần thời gian còn lại

**Biểu hiện:** controller thử lại trước mốc mà nguồn cho phép. **Nguyên nhân:** dùng `Math.min(minWait, remaining)` để “cứu” lượt tiếp theo. **Hướng sửa:** nếu lịch hợp lệ không nằm trong ngân sách, dừng. `server-wait` là ca đối chiếu cụ thể.

### Đổi nhãn live ngay khi nhận open

**Biểu hiện:** UI nói đã cập nhật dù view vẫn V1 sau thời gian mất kênh. **Nguyên nhân:** chỉ có trạng thái transport, không có trạng thái đồng bộ. **Hướng sửa:** dùng syncing riêng, chỉ bật live sau khi kiểm tra và ghép ứng viên.

### Ghi cursor ngay khi nhận message

**Biểu hiện:** lần mở sau yêu cầu tiếp từ một điểm mà mô hình chưa hề áp dụng. **Nguyên nhân:** gộp tiến độ transport với checkpoint ứng dụng. **Hướng sửa:** công bố cursor cùng view đã kiểm tra. Ở 540 ms của recover, cursor phải còn `twig`.

### Chỉ bỏ qua khoảng trống rồi dùng message cuối

**Biểu hiện:** số hiện tại trông hợp lý nhưng không chứng minh được tính liên tục. **Nguyên nhân:** bỏ bất biến phiên bản vì muốn tránh lỗi hiển thị. **Hướng sửa:** phân biệt ảnh chụp thay thế với message nối tiếp; gap kích hoạt phục hồi trong ngân sách hoặc kết thúc rõ.

### Chụp rồi đăng ký nhưng không có hợp đồng bao phủ

**Biểu hiện:** mất đúng sự kiện giữa hai bước, không có ngoại lệ. **Nguyên nhân:** thứ tự gọi trên client bị nhầm thành bảo đảm của nguồn. **Hướng sửa:** thiết kế resume hoặc snapshot/stream handoff từ phía nguồn; bộ đệm chỉ giúp nếu nguồn thật sự hứa bao phủ khoảng ấy.

### Cho bộ đệm tăng vô hạn vì đang chờ snapshot

**Biểu hiện:** trang giữ ngày càng nhiều dữ liệu trong lúc “sắp xong”. **Nguyên nhân:** thiếu giới hạn và watchdog chung. **Hướng sửa:** đặt cả số lượng bộ đệm và hạn đồng bộ; đầy thì chuyển trạng thái rõ, không cố tiếp tục với dữ liệu thiếu.

### Chỉ kiểm tra active trong callback cũ

**Biểu hiện:** restart xong vẫn thấy dữ liệu của lần trước. **Nguyên nhân:** active mô tả toàn controller, không nhận diện job. **Hướng sửa:** so sánh cả generation và đối tượng job. Kịch bản late-old phải dừng V6 cũ dù lượt mới đang active.

### Gọi close trước khi thu hồi quyền

**Biểu hiện:** adapter thông báo đóng ngay trong `close` rồi lập thêm retry ngoài ý muốn. **Nguyên nhân:** callback tái nhập còn thấy mình là current. **Hướng sửa:** gán `current = null` trước khi gọi `old.close()`, và đặt active false trước khi dừng toàn lượt.

### Dùng cursor như số thứ tự mà nguồn chưa hứa

**Biểu hiện:** so sánh chuỗi hoặc cộng 1 tạo một vị trí không tồn tại. **Nguyên nhân:** suy ngữ nghĩa từ hình dạng chuỗi. **Hướng sửa:** chỉ dùng version theo hợp đồng nguồn; chuyển cursor nguyên vẹn trở lại adapter. Không dựa vào tên `seed`, `twig` để sắp thứ tự.

### Báo đã kiểm thử browser vì tự kiểm logic PASS

**Biểu hiện:** báo cáo khẳng định timer, reconnect và khả năng tiếp cận đều đạt dù chỉ chạy shim. **Nguyên nhân:** trộn các lớp bằng chứng. **Hướng sửa:** ghi tên công cụ, dữ kiện, điều kiện đã chạy và các mục NOT_TESTED riêng. Không dùng số lượng assertions để thay mô tả phạm vi.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc hoặc world mới, không cộng dồn thay đổi. Giữ mọi dữ kiện ngoại tuyến, không thêm endpoint, cơ chế gửi hoặc thông tin tài khoản. Viết dự đoán trước rồi dùng trạng thái/public history để đối chiếu.

### Bài 1. Viết bảng backoff từ lịch đã cho

Giữ `always-down`, `random = () => 0.5`, MAX_ATTEMPTS bằng 4. Mỗi lượt đóng sau 20 ms. Tính thời điểm của bốn lượt mở và thời điểm dừng. Ghi riêng số lượt mở, số lần chờ và lý do không có lần chờ cuối.

Đổi riêng nguồn ngẫu nhiên thành hàm trả 0. Đối chiếu bốn thời điểm mở mới. Không đổi sàn 1 ms của mô hình và không suy rằng đây là full jitter lý tưởng dùng cho mọi client.

### Bài 2. Dừng trong lúc chờ và khởi động lại

Dùng `recover`. Tiến tới 200 ms rồi gọi Dừng. Tiến thêm 500 ms: số lượt source open của lần đó phải còn 1.

Sau đó bấm Bắt đầu lượt mới ngay trong cùng world, không đặt lại đồng hồ. Dự đoán mốc hết cửa sổ mới và state trước khi open. Chứng minh bộ đếm lần mới bắt đầu ở 1, không được cộng tiếp từ lượt trước; view bắt đầu null và không giữ nhãn synced cũ.

### Bài 3. Thử callback cũ khi lượt mới còn active

Dùng một adapter điều khiển bằng tay, lưu các handlers theo lần gọi. Bắt đầu lần A, mở và giao ảnh chụp V1. Bắt đầu lần B trước khi giao message tiếp theo của A. Mở B và giao snapshot V2. Sau đó gọi message V6 trên handlers của A.

Yêu cầu: view vẫn V2, số phiên bản không nhảy tới V6 và synced vẫn đúng cho job B. Viết thêm bước Dừng rồi gọi snapshot/message của B; view không được đổi nữa.

### Bài 4. Kiểm tra tính nguyên khối của snapshot cộng đệm

Dùng adapter tay. Giao open, message V3 rồi snapshot V1 cho lượt đầu. Đệm không nối được vì thiếu V2. Lúc ấy view phải còn null, không phải V1 hoặc V3; controller chờ do GAP.

Tiến tới lượt mở thứ hai, giao open, message V3 và snapshot V2. Lần này ghép được và công bố V3. Xác nhận cursor công bố chỉ đổi sau ghép thành công, không ngay khi message tới.

### Bài 5. Giảm giới hạn bộ đệm và nói đúng kết quả

Tạo bản sao mã, chỉ đổi `BUFFER_MAX` từ 4 thành 1. Dùng adapter tay: open, giao message V2 rồi message V3 trước bất kỳ snapshot nào. Controller phải dừng RESYNC_REQUIRED, view null và không tự retry. Sau khi dừng, giao snapshot V1 cũng không làm sống lại.

Giải thích vì sao không được sửa lời giải bằng cách “lấy message cuối cùng thay cho ảnh chụp”. Nêu một hợp đồng nguồn cần có nếu sản phẩm muốn khôi phục sau khi bộ đệm đầy; không triển khai thêm giao thức hoặc thử trên dịch vụ thật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải cho 5 bài thực hành</summary>


### Bài 1: tách thời gian làm việc khỏi khoảng chờ

Với 0,5: mở ở 0; đóng ở 20; chờ 100 nên mở ở 120. Đóng ở 140; chờ 200 nên mở ở 340. Đóng ở 360; chờ 400 nên mở ở 760. Đóng lượt thứ tư ở 780 rồi dừng ATTEMPTS. Có 4 lượt mở nhưng chỉ 3 khoảng chờ.

Với 0: phần jitter luôn 0 nhưng sàn mô hình là 1. Các lượt mở là 0, 21, 42, 63 ms; dừng tại 83 ms. Có thể kiểm bằng:

```javascript
const zero = makeWorld("always-down", () => 0);
zero.controller.start();
zero.clock.advance(100);
if (zero.source.history().map(x => x.at).join(",") !== "0,21,42,63" ||
    zero.controller.snapshot().reason !== "ATTEMPTS" || zero.clock.pending() !== 0) {
  throw new Error("Lịch chờ không khớp");
}
```

Một phần thời gian nằm trong mỗi lần mở, nên cộng riêng các khoảng backoff không cho ra thời điểm mở cuối. `random()` ngoài miền được dừng POLICY, không tự sửa thành một giá trị có vẻ hợp lệ.

### Bài 2: restart tạo một generation mới chứ không tua lại thời gian

Nếu đã ở 700 ms khi bấm bắt đầu lại, hạn mới là 6.700 ms. Controller ngay lập tức ở connecting, attempts bằng 1 và view null. Mọi công việc cũ đã mất quyền trước khi công việc mới được tạo. Mã đối chiếu dùng world mới như sau:

```javascript
const w = makeWorld("recover");
w.controller.start();
w.clock.advance(200);
w.controller.stop();
w.clock.advance(500);
if (w.source.history().length !== 1) throw new Error("Retry cũ còn chạy");
w.controller.start();
const s = w.controller.snapshot();
if (s.until !== 6700 || s.attempts !== 1 || s.phase !== "connecting" ||
    s.view !== null || s.synced) throw new Error("Restart chưa độc lập");
w.controller.stop();
```

Source history là nhật ký của fixture trong world, nên có thể gồm cả lần Bắt đầu cũ và mới. Không dùng độ dài history toàn world thay cho `attempts` của lượt hiện tại sau restart.

### Bài 3: active thôi không đủ

Đặt đoạn sau cùng scope các hàm của HTML. Adapter này không đặt timer và không callback trong open. Các bản record đều nhỏ, lấy từ fixture cố định.

```javascript
const clock = makeClock();
const jobs = [];
const source = {open(attempt, cursor, h) { jobs.push(h); return () => {}; }};
const c = makeController(clock, source);
c.start();
jobs[0].open();
jobs[0].snapshot(record(1));
c.start();
jobs[1].open();
jobs[1].snapshot(record(2));
jobs[0].message(record(6));
if (c.snapshot().view.version !== 2 || !c.snapshot().synced) throw new Error("Job A ghi nhầm");
c.stop();
jobs[1].message(record(3));
jobs[1].snapshot(record(4));
if (c.snapshot().view.version !== 2 || c.snapshot().synced) throw new Error("Dừng không thu hồi quyền");
```

Kết quả có ý nghĩa vì callback cũ được gọi khi active của lần B là true. Một test chỉ gọi callback sau stop chưa phân biệt được kiểm tra active với kiểm tra đầy đủ job/generation.

### Bài 4: không công bố ứng viên ghép thất bại

Mốc chờ từ lượt đầu là 100 ms khi random bằng 0,5 và clock vẫn ở 0. Đưa clock tới đó để dial lần hai, sau đó tự giao kết quả:

```javascript
const clock = makeClock();
const jobs = [];
const c = makeController(clock, {open(a, cursor, h) { jobs.push(h); return () => {}; }});
c.start();
jobs[0].open();
jobs[0].message(record(3));
jobs[0].snapshot(record(1));
if (c.snapshot().view !== null || c.snapshot().reason !== "GAP") throw new Error("Công bố nửa chừng");
clock.advance(100);
jobs[1].open();
jobs[1].message(record(3));
if (c.snapshot().view !== null) throw new Error("Đệm đã sửa checkpoint");
jobs[1].snapshot(record(2));
if (c.snapshot().view.version !== 3 || c.snapshot().view.cursor !== "leaf" ||
    !c.snapshot().synced) throw new Error("Ghép V2 và V3 chưa đúng");
c.stop();
```

Đáp án không sắp xếp mảng và không tự tạo V2. V2 chỉ đến từ ảnh chụp của lượt thứ hai. Giữ lại view cũ trong khi chờ là một lựa chọn UI, nhưng nó phải mang nhãn chưa đồng bộ.

### Bài 5: giới hạn là một nhánh trạng thái, không chỉ một con số

Trong bản đã đổi `BUFFER_MAX = 1`, dùng adapter của bài 4. Sau open, message V2 chiếm một chỗ; message V3 tới khi đã đầy khiến stop. Đối chiếu bằng:

```javascript
const clock = makeClock();
let h;
const c = makeController(clock, {open(a, cursor, handlers) { h = handlers; return () => {}; }});
c.start();
h.open();
h.message(record(2));
h.message(record(3));
if (c.snapshot().reason !== "RESYNC_REQUIRED" || c.snapshot().view !== null ||
    c.snapshot().active) throw new Error("Bản một chỗ đệm chưa dừng tại biên");
h.snapshot(record(1));
clock.advance(6000);
if (c.snapshot().view !== null || c.snapshot().attempts !== 1 || clock.pending() !== 0) {
  throw new Error("Kết quả sau dừng còn được công bố");
}
```

Ở đây giới hạn là **một cập nhật đệm**, không phải một ID đã áp dụng. Nếu chạy nguyên bản bốn chỗ, assertion RESYNC_REQUIRED trên sẽ không đạt; đó là dấu hiệu bài kiểm tra thực sự phân biệt biến thể.

Để phục hồi tự động sau tràn, nguồn và client cần thỏa thuận một ảnh chụp mới cùng điểm nối tiếp được giữ đủ trong thời gian chuyển giao, hoặc có phản hồi resync rõ ràng và một ngân sách riêng. Không thể suy ra hợp đồng ấy từ giá trị message cuối; bài dừng có chủ ý để tránh hứa thêm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sự kiện open không đủ để bật nhãn synced, ngay cả khi lần trước đã có một view hợp lệ?
2. Cursor transport vừa nhận và checkpoint của ứng dụng khác nhau ở điểm nào? Khi nào được cập nhật checkpoint trong mô hình?
3. Vì sao trần backoff 1.600 ms không cho phép rút một sàn chờ 7.000 ms xuống 1.600 ms?
4. Nếu một callback vẫn tới sau khi đã gọi close, cần kiểm tra gì ngoài active để nó không sửa một lần Bắt đầu mới?
5. Ảnh chụp thay thế có thể đi từ V1 tới V4, nhưng message V3 sau view V1 lại gây GAP. Hai quy tắc có mâu thuẫn không?
6. Bộ tự kiểm dùng đồng hồ tay PASS có chứng minh native EventSource giữ đủ sự kiện qua gián đoạn hoặc timer tab nền đúng mốc không? Vì sao?

<details>
<summary>Mở đáp án 6 câu tự kiểm tra</summary>

1. Open chỉ xác nhận giai đoạn kênh của job mới. View cũ có thể thiếu nhiều phiên bản; phải vào syncing, nhận ảnh chụp hợp lệ và ghép phần đệm liên tiếp trước khi công bố live. Giữ view cũ để đọc không cấp lại bằng chứng freshness cho nó.
2. Transport có thể đã giao một record đang đệm, trong khi ứng dụng chưa kiểm tra hoặc chưa ghép thành công. Checkpoint chỉ đổi cùng view đã công bố nguyên khối; trong recover tại 540 ms vẫn là twig, không lấy leaf từ message vừa tới.
3. Trần ấy chỉ giới hạn phần jitter do client chọn. Sàn nguồn là ràng buộc độc lập đi vào phép max sau đó; nếu lịch hợp lệ không nằm trước deadline, kết quả đúng là dừng BUDGET, không thử sớm.
4. Cần đối chiếu generation của lần Bắt đầu và đối tượng job với current, rồi kiểm deadline. Active có thể đã true cho lần mới; close chỉ dọn công việc mà adapter hợp tác, không tự thu hồi quyền của callback đã được giữ lại.
5. Không mâu thuẫn: ảnh chụp chứa toàn bộ trạng thái cùng một thời điểm nên có thể thay thế; message nối tiếp lại phụ thuộc cam kết không bỏ phiên bản trung gian. Mô hình không tự bịa V2 hoặc sắp lại đệm để che mất cam kết bị phá.
6. Không. Đồng hồ tay và kế hoạch fixture do mã bài quyết định, không thực thi mạng, parser SSE hay bộ lập lịch của engine. Test chỉ xác nhận bất biến của mô hình theo dữ kiện đã nạp; các lớp browser, giao thức, bàn phím và AT vẫn cần bằng chứng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Nêu rõ màn hình cần trạng thái hiện tại của một lớp, không hứa giữ đầy đủ một nhật ký sự kiện.
- [ ] Phân biệt connecting, syncing, live, waiting và stopped; open không tự bật synced.
- [ ] Giữ một controller sở hữu reconnect và kết thúc nguồn cũ trước khi mở lượt tiếp; không chồng vòng tự phục hồi EventSource.
- [ ] Đếm tối đa bốn lượt gồm lượt đầu, không reset attempts tại open và không xếp khoảng chờ sau lượt cuối.
- [ ] Tính delay bằng max của jitter, sàn mô hình và sàn nguồn; lịch ngoài ngân sách dẫn tới dừng chứ không rút ngắn sàn.
- [ ] Watchdog 900 ms bao trùm cả mở lẫn ghép snapshot, còn cửa sổ 6.000 ms vẫn kết thúc ngay cả sau live.
- [ ] Chỉ nhận version/seats/cursor đúng miền; không suy phân quyền hoặc danh tính từ một record hợp lệ.
- [ ] Ghép toàn bộ candidate rồi công bố view và cursor cùng lúc; GAP không làm lộ ứng viên nửa chừng.
- [ ] Đặt giới hạn bốn cập nhật đệm; đầy thì RESYNC_REQUIRED, không âm thầm dùng message cuối làm snapshot.
- [ ] Thu hồi current/generation trước đóng; kiểm callback late-old trong khi lượt mới vẫn active và kiểm kết quả sau stop.
- [ ] Đối chiếu cả state, lịch open và số callback còn lại trong các ca độc lập; mọi kết quả cũ còn hiển thị đều mang nhãn chưa đồng bộ.
- [ ] Giữ fixture offline hữu hạn, không endpoint hay thông tin tài khoản; báo riêng native browser/HTTP/SSE/WebSocket/timer/bàn phím/AT/performance là chưa thử.

## 8. Chốt lại quy trình có thể giải thích được

Một vòng phục hồi đáng tin không chỉ gọi lại hàm mở kênh. Nó có một chủ sở hữu, một lý do được phép thử lại, lịch chờ không đi ngược yêu cầu nguồn, giới hạn số lượt/thời gian và một điểm dừng mà UI nói rõ.

Phần dữ liệu cần một lập luận riêng: ảnh chụp thuộc phiên bản nào, cập nhật nào được bao phủ, phần đệm nào nối tiếp được và checkpoint nào thực sự đã công bố. Khi callback cũ vẫn có thể tới, quyền ghi phải được thu hồi theo generation/job, không chỉ dựa vào việc đã gọi close.

Các phương án nguồn thật khác nhau ở chi tiết giao thức. Điều cần giữ lại từ phòng thử là cách đặt hợp đồng, kiểm tra những ranh giới có thể sai và không nâng kết quả mô phỏng thành bằng chứng native. Bài chưa thực hiện kiểm thử mạng, timer thật, trình duyệt hoặc khả năng tiếp cận.

## Tài liệu tham khảo

- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): API EventSource, cơ chế kết nối lại, last event ID, định dạng stream và việc dừng; không định nghĩa quy trình snapshot của bài.
- [WHATWG WebSockets](https://websockets.spec.whatwg.org/): trạng thái và sự kiện của WebSocket phía web; đối chiếu ranh giới API thay vì suy tính năng phục hồi dữ liệu.
- [RFC 6455, mục 7.2.3 — Recovering from Abnormal Closure](https://www.rfc-editor.org/rfc/rfc6455.html#section-7.2.3): cơ sở giao thức cho việc tránh reconnect đồng loạt sau gián đoạn.
- [Amazon Builders’ Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): phân tích tải do retry, backoff/jitter và việc không chồng nhiều tầng thử lại; các thông số trong demo là thiết kế riêng.

- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): đối chiếu bộ lập lịch và giới hạn lời hứa về thời điểm callback; đồng hồ tay trong bài không mô phỏng đầy đủ engine hoặc tab nền.
