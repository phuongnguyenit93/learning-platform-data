# requestIdleCallback và giới hạn của công việc lúc rảnh

> **Trọng tâm bài học:** Thiết kế hàng đợi phụ hữu hạn biết dùng ngân sách idle, đi một bước nhỏ khi hết thời gian và dừng đúng quyền sở hữu. **Nguyên tắc cốt lõi:** timeout không biến luồng chính thành rảnh, còn timer dự phòng phải được gọi đúng tên thay vì mang lời hứa của idle.

## Mục tiêu học tập

- Phân loại công việc có thể bỏ hoặc hoãn mà không phá cam kết của tác vụ chính.
- Phân biệt ngân sách ước lượng, cờ timeout và thời điểm callback thật sự được chạy.
- Thiết kế hạn số đơn vị, ngân sách mềm và đường tiến bộ khi nhiều lượt không xử lý được dữ liệu.
- Giữ tối đa một vé chờ, hủy đúng loại handle và loại callback không còn quyền.
- Đối chiếu kết quả đủ 48 bản ghi với số tạm tính mà không áp đặt số callback native.
- Lập kế hoạch kiểm thử riêng cho logic có kiểm soát, trình duyệt thật và công nghệ hỗ trợ.

## 1. Bối cảnh và phạm vi

Một trang học JavaScript có thể cần chuẩn bị bảng tổng hợp từ những bản ghi đã nằm trong bộ nhớ. Kết quả này hữu ích, nhưng người dùng không cần nó để bấm nút, nhập một câu trả lời hoặc tiếp tục đọc. Đặt toàn bộ phép tổng hợp vào handler của nút sẽ buộc tác vụ tương tác và việc chuẩn bị dữ liệu dùng chung một khoảng thực thi. Đổi sang một callback khác chỉ thay đổi nơi bắt đầu; nếu callback mới vẫn ôm toàn bộ công việc, vấn đề chưa được giải quyết.

Bài này thiết kế một hàng đợi **hữu hạn, chia được thành đơn vị nhỏ**. Trang có thể đề nghị trình duyệt giao những khoảng xử lý ưu tiên thấp, nhưng vẫn phải tự giữ tiến độ, giới hạn mỗi lượt và quyền cập nhật kết quả. Chúng ta không tạo tải nặng để “chứng minh trang bị đơ”, không đoán thời điểm màn hình được vẽ và không chuyển việc có hạn chót nghiệp vụ sang một lịch không phù hợp.

Kiến thức đầu vào là hàm callback, mảng, đối tượng, xử lý lỗi và DOM cơ bản. Sau bài học, bạn cần tự giải thích được ba câu hỏi: việc nào có thể hoãn, một callback được phép làm bao nhiêu, và tại sao callback cũ không còn quyền thay đổi giao diện.

Toàn bộ phòng thực hành là dữ liệu hư cấu ngoại tuyến. Không Fetch, không tài khoản, không lưu trữ, không gửi biểu mẫu và không có công việc chạy mãi. Trong module JavaScript Browser Platform, đây là cầu nối giữa lập lịch và thiết kế một tác vụ giao diện có vòng đời rõ ràng, không phải bài về xử lý nền bằng Web Workers.

## 2. Đọc đúng hợp đồng nền tảng

`requestIdleCallback(callback, options)` đăng ký một callback dùng chung luồng chính khi trình duyệt chọn khoảng rảnh. Nó chạy một lần; phần còn lại phải được đăng ký tiếp. `IdleDeadline.timeRemaining()` cho một ước lượng thời gian còn lại, có thể bằng không. `didTimeout` cho biết callback được gọi theo đường hết thời gian chờ, không chứng nhận đang rảnh. `timeout` làm cho callback quá hạn được đưa vào hàng tác vụ; không bảo đảm nó bắt đầu hay hoàn tất đúng một hạn chót. `cancelIdleCallback(handle)` hủy đăng ký còn chờ, không hoàn tác phần đã chạy. API được mô tả trên `Window`, không phải một cách tạo worker. [W3C: các phần mở rộng Window và IdleDeadline](https://www.w3.org/TR/requestidlecallback/#window-interface-extensions)

Dự thảo W3C tra cứu cho bài này mang trạng thái Working Draft ngày 11-12-2026. Không gọi nó là một Recommendation đã hoàn tất. [Trạng thái tài liệu](https://www.w3.org/TR/requestidlecallback/#sotd)

Hãy dùng những giới hạn đó để lập **hợp đồng ứng dụng riêng**:

| Câu hỏi của trang | Quyết định trong bài | Điều không được suy ra |
| --- | --- | --- |
| Người dùng có cần kết quả để tiếp tục thao tác? | Không; bảng tổng hợp là phần bổ sung | Mọi xử lý dữ liệu đều nên là idle work |
| Một đơn vị là gì? | Đọc một bản ghi nhỏ, cộng vài con số | Một đơn vị được phép là một phép phân tích lớn |
| Có được công bố kết quả dở dang không? | Có, nhưng phải ghi rõ tạm tính | “Đã xử lý 12” nghĩa là đã hoàn tất |
| Bao giờ dừng? | Đủ 48 bản ghi, người dùng dừng/đặt lại, lỗi hoặc rời trang | Hết một callback nghĩa là xong toàn bộ hàng đợi |
| Khi không có API? | Timer có giới hạn một bản ghi/lượt | Timer đã mô phỏng được lúc rảnh |
| Khi ngân sách idle liên tục quá ít? | Chuyển **một** lượt sang timer để đi một bước | Được quyền dùng hết hàng đợi trên luồng chính |

Bảng trên là chính sách của lab, không phải các điều khoản bổ sung của trình duyệt. Đổi chính sách cần đổi bài kiểm tra tương ứng.

### 2.1. Rảnh không đồng nghĩa với song song

Một phép cộng, vòng lặp hoặc thao tác DOM bên trong callback vẫn là mã đang thực thi trên luồng chính. Từ “background” trong tên tài liệu nói về mức ưu tiên và cơ hội thực hiện, không tự cấp thêm luồng. Nếu đơn vị công việc không thể giữ nhỏ, hãy thiết kế lại thuật toán hoặc cân nhắc một worker có giao thức dữ liệu phù hợp; thay tên API lập lịch không chia nhỏ được một đơn vị nguyên khối.

HTML mô hình hóa hàng tác vụ và cơ hội xử lý của event loop. Vì vậy đừng ghép một dòng log vào một mốc paint mà công cụ của bạn chưa đo. Bài chỉ báo đã xử lý dữ liệu và đã gán thuộc tính DOM, không báo người dùng chắc chắn đã nhìn thấy điểm ảnh mới. [WHATWG HTML: Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops)

### 2.2. Đừng biến ước lượng thành lời hứa

Ngay cả khi đầu callback đọc được một giá trị tương đối lớn, không có lý do để dùng con số đó làm kích thước lô cố định. Chi phí bản ghi có thể khác nhau; thao tác hiển thị cũng tốn công; môi trường có thể thay đổi. Lab dùng hai rào độc lập: số đơn vị tối đa và ngân sách thời gian mềm. Trước mỗi đơn vị, nó kiểm tra lại điều kiện thay vì nhớ một lần ở đầu.

Ngân sách mềm có nghĩa là chỉ kiểm tra được **giữa các đơn vị**. Nếu một đơn vị tốn lâu hơn dự kiến, mốc kiểm tra tiếp theo sẽ đến sau khi nó đã xong. Không nên viết “3 ms là giới hạn cứng cho mọi callback” chỉ vì có phép so sánh với 3 trong mã. Việc cập nhật vài node chẩn đoán diễn ra sau phần vòng lặp và cũng phải được tính khi đánh giá tích hợp.

## 3. Chọn công việc bằng tính chất, không bằng tên API

Các ứng viên tốt trong phạm vi bài là một phép tổng hợp phụ từ mảng nhỏ, chuẩn bị vài mục gợi ý cục bộ hoặc cập nhật một chỉ mục trong bộ nhớ mà thiếu nó trang vẫn dùng được. Hãy bắt đầu bằng đầu ra có thể bỏ, thử lại hoặc thay thế an toàn.

Không đưa các việc sau vào cùng một quyết định chỉ vì chúng “không đồng bộ”:

- Phản hồi người dùng cần ngay để biết thao tác có được nhận không. Nút phải báo đã nhận trước; không chờ một khoảng idle mới đổi nhãn.
- Một bước bắt buộc để lưu thay đổi thật. Mất phiên, đóng trang hay chưa được cấp lượt không được làm mất cam kết của sản phẩm.
- Một phép tính nguyên khối chưa biết biên chi phí. Đó chưa phải hàng đợi có thể nhường.
- Một animation cần phối hợp theo khung hình. Bài này không dùng idle callback làm nhịp cho hiệu ứng.
- Một cập nhật nhạy cảm với thứ tự của nguồn dữ liệu đang đổi. Cần chụp đầu vào hoặc kiểm phiên bản, không đọc nửa dữ liệu cũ và nửa dữ liệu mới.

Hàng đợi của lab dùng mảng cố định, không tiêu thụ dữ liệu người dùng. Với ứng dụng thực, hãy ghi rõ thời điểm chụp snapshot, quyền sở hữu snapshot và điều kiện hủy khi bộ lọc hoặc dữ liệu nguồn thay đổi. Không cần sao chép cả ứng dụng; chỉ cần đủ dữ kiện để công việc đang chạy có ý nghĩa nhất quán.

### 3.1. Ba nghĩa khác nhau của “xong”

1. **Xong một đơn vị:** bản ghi đã được cộng vào bộ tích lũy.
2. **Xong một lát xử lý:** callback trả quyền điều khiển, nhưng hàng đợi có thể còn.
3. **Xong tác vụ của người dùng:** đủ mọi bản ghi của snapshot và kết quả được công bố là hoàn tất.

Giữ ba mốc này riêng giúp tránh lỗi đánh dấu hoàn tất ngay sau khi đăng ký callback đầu tiên. Trong lab, tiến độ số có thể tăng từng lát; chỉ thông báo cuối cùng mới dùng từ “Hoàn tất”.

## 4. Thiết kế đường tiến bộ khi ít thời gian

Nếu chỉ viết điều kiện “còn thời gian thì làm”, bạn còn thiếu câu trả lời cho trường hợp chưa làm được đơn vị nào. Một callback không tiến bộ rồi lại đăng ký một callback khác không tự tạo thành bằng chứng rằng hàng đợi sẽ xong trong một khoảng thời gian cụ thể.

Lab công bố chính sách sau, với các hằng số có tên và phạm vi nhỏ:

| Đường chạy | Hạn số bản ghi cho một lượt | Điều kiện thời gian | Ý nghĩa |
| --- | --- | --- | --- |
| Idle thường | Tối đa 4 | Trước mỗi bản ghi cần ước lượng lớn hơn 1 ms và phần tính toán chưa đạt 3 ms | Ưu tiên nhường sớm |
| Idle được gọi do timeout | Tối đa 1 | Không đòi ước lượng idle dương | Đi một bước rất nhỏ, không hiểu timeout là rảnh |
| Timer dự phòng | Tối đa 1 | Timer lùi 32 ms theo yêu cầu của ứng dụng | Đường tương thích, không phải idle |
| Timer chống đứng tiến độ | Tối đa 1 | Sau 3 callback idle thường liên tiếp không làm được bản ghi nào | Đánh đổi có tên, có log; sau đó thử idle lại |

Các giá trị 4, 1, 3 và 32 không phải khuyến nghị tối ưu chung cho mọi thiết bị. Chúng giúp thí nghiệm hữu hạn, dễ đọc, không cần tải lớn. Một ứng dụng có bản ghi phức tạp hơn phải đo lại chi phí và có thể chọn không chạy việc đó trên luồng chính.

Timer cũng chỉ hẹn callback. Độ trễ thực tế còn phụ thuộc điều kiện của tài liệu và lịch thực thi; không dùng 32 ms để suy ra tần số, độ trễ tối đa hoặc thời gian hoàn tất của 48 bản ghi. [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers)

### 4.1. Timeout không phải lối thoát vô hạn

Một mẫu nguy hiểm về thiết kế là cho điều kiện timeout nối bằng “hoặc” vào vòng lặp mà không có hạn số đơn vị. Khi cờ timeout đúng, vế thời gian không còn giúp dừng vòng lặp. Lab không dùng cấu trúc ấy: đường timeout có `cap = 1` trước khi xét bất kỳ bản ghi nào. Đó là giới hạn độc lập với `timeRemaining()`.

Không cần làm callback dài để kiểm tra điểm này. Chỉ cần truyền một deadline giả `didTimeout: true`, đặt ước lượng bằng không và xác nhận tiến độ tăng đúng một. Đó là kiểm tra chính sách ứng dụng, không phải giả lập thuật toán idle của trình duyệt.

### 4.2. Ngăn đứng tiến độ nhưng không hứa hạn chót

Biến `emptyTurns` đếm các callback đã được giao mà không xử lý được bản ghi. Sau ba lần, ứng dụng hẹn một timer một bản ghi. Nó không ép trình duyệt giao callback đúng thời gian; nó chỉ tránh việc ứng dụng **tự từ chối làm việc mãi** trong chuỗi callback ít ngân sách.

Tiến độ cuối cùng vẫn có điều kiện: trang còn sống và được phép chạy; các callback tương lai thực sự được giao; một đơn vị xử lý kết thúc không lỗi. Một tab bị treo, đóng hoặc không còn được chạy không thể được cứu bằng một biến đếm trong trang. Đối với công việc bắt buộc, hãy chọn cơ chế và cam kết khác thay vì thêm lời hứa vào lịch idle.

## 5. Vòng đời: một lượt đang chờ và một chủ sở hữu

Mỗi phiên chạy là một đối tượng `run`. Nó chứa vị trí tiếp theo, bộ tích lũy, số callback và một ô `pending`. Ô này hoặc rỗng, hoặc giữ một vé gồm loại lịch và handle. Không dùng chung một handle cho idle và timer rồi đoán API hủy từ giá trị số.

Các bất biến để tự đọc mã:

- Chỉ `current` được quyền nhận thêm công việc hoặc sửa giao diện của phiên đang chạy.
- Một phiên có tối đa một vé đang chờ.
- Callback kiểm tra cả phiên và danh tính vé **trước** khi xóa ô đang chờ.
- Khi callback bắt đầu hợp lệ, ô được làm rỗng; chỉ sau lát xử lý mới hẹn tiếp.
- Dừng thu hồi quyền phiên trước, rồi mới cố gắng hủy handle còn chờ.
- Không coi handle bằng 0 là “không có”; trạng thái rỗng dùng `null`.
- Dữ liệu đầu vào có 48 mục; không tự thêm mục vào hàng đợi trong callback.
- Vòng đời cũng có chặn 240 callback để phát hiện chính sách bị sửa sai, không biến lab thành công việc vô hạn.

Kiểm tra danh tính vé bảo vệ cả trường hợp một callback cũ được giao sau khi ứng dụng đã đặt lại và tạo phiên mới. Callback cũ không được xóa vé của phiên mới. Hủy đăng ký và kiểm quyền là hai lớp có mục đích khác nhau, không phải hai cách viết dư thừa.

Các handler của trang chạy đồng bộ; nút Dừng không thể chen giữa hai câu lệnh đang thực thi trong một đơn vị. Vì vậy đơn vị phải nhỏ. Không hứa việc dừng có hiệu lực ngay ở giữa một phép tính; nó có hiệu lực khi handler dừng được chạy và thu hồi phiên.

### 5.1. Sơ đồ quyền sở hữu và đường tiến bộ

Sơ đồ mô tả **chính sách ứng dụng**, không mô phỏng cách trình duyệt chọn khoảng rảnh. Callback cũ phải kết thúc trước khi chạm ô pending; lệnh dừng thu hồi phiên trước khi gọi API hủy.

```mermaid
flowchart TD
  A["Bắt đầu phiên với 48 bản ghi"] --> B["Giữ một vé idle hoặc timer"]
  B --> C{"Phiên và danh tính vé còn đúng?"}
  C -->|"Không"| D["Bỏ callback cũ, không sửa đầu ra"]
  C -->|"Có"| E["Xóa vé chờ và tăng số callback"]
  E --> F{"Idle thường?"}
  F -->|"Có"| G["Tối đa 4 mục, kiểm ngân sách trước mỗi mục"]
  F -->|"Timeout hoặc timer"| H["Tối đa 1 mục, không dựng ngân sách idle"]
  G --> I["Ghi số liệu và log hữu hạn"]
  H --> I
  I --> J{"Đủ 48 mục?"}
  J -->|"Có"| K["Kết thúc phiên và báo hoàn tất"]
  J -->|"Chưa"| L{"Đạt giới hạn 240 callback?"}
  L -->|"Có"| M["Dừng và giữ nhãn tạm tính"]
  L -->|"Chưa"| N{"Ba lượt liên tiếp không tiến bộ?"}
  N -->|"Có"| O["Xóa bộ đếm rỗng và hẹn một timer tiến bộ"]
  N -->|"Chưa"| P["Thử idle tiếp, hoặc timer dự phòng"]
  O --> B
  P --> B
  Q["Dừng, đặt lại hoặc rời trang"] --> R["Thu hồi phiên rồi hủy vé đúng loại"]
  R --> S["Giữ số tạm tính hoặc xóa đầu ra theo hành động"]
```

Nếu xử lý hoặc đăng ký ném lỗi, lab kết thúc với thông báo chưa hoàn tất. Sơ đồ không cấp thêm quyền cho callback sau khi phiên bị thu hồi.

## 6. Ví dụ hoàn chỉnh: tổng hợp phụ 48 bản ghi ngoại tuyến

Lưu toàn bộ khối dưới đây vào một tệp HTML rồi mở bằng trình duyệt. Đây là một trang tự chứa; không cần máy chủ hay gói cài thêm. Chế độ “Ưu tiên idle nếu có” kiểm tra cả API đăng ký lẫn API hủy; chế độ “Chỉ timer dự phòng” cho bạn quan sát đường tương thích ngay trên trình duyệt có idle API.

**Dữ kiện:** 48 bản ghi được tạo xác định. Mỗi bản ghi có số phút lần lượt 5, 10, 15, 20, 25 rồi lặp lại. Mỗi mục thứ ba tính từ chỉ số 0 thuộc nhóm DOM. Kết quả đủ dữ liệu là **48 mục, 705 phút, 16 mục DOM**. Số callback và thời gian quan sát không nằm trong kết quả nghiệp vụ đó.

**Đầu ra:** một thanh tiến độ không tự giành focus, các số tạm tính, trạng thái bắt đầu/kết thúc và nhật ký tối đa 20 dòng. Không phát thông báo live cho từng bản ghi; trạng thái sống chỉ nói những mốc có ích. Kiểm thử bàn phím và công nghệ hỗ trợ vẫn phải được thực hiện trên trình duyệt thật trước khi kết luận về trải nghiệm.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hàng đợi idle hữu hạn</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 56rem;
      margin: 2rem auto; padding: 0 1rem; color: #172b37; background: #fff; }
    label, progress { display: block; }
    select, button { font: inherit; margin: .3rem .4rem .3rem 0; }
    button { padding: .35rem .7rem; }
    :focus-visible { outline: 3px solid #7040bd; outline-offset: 3px; }
    progress { width: min(100%, 32rem); height: 1.5rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem;
      background: #eff4f7; border: 1px solid #b7c9d5; }
  </style>
</head>
<body>
  <h1>Chuẩn bị bảng tổng hợp phụ</h1>
  <p id="help">48 bản ghi giả, xử lý hữu hạn trong trang.
    Có thể dừng mà vẫn tiếp tục dùng các nút. Các số chưa hoàn tất là tạm tính.</p>
  <label for="mode">Chính sách lập lịch</label>
  <select id="mode" aria-describedby="help">
    <option value="auto">Ưu tiên idle nếu có</option>
    <option value="timer">Chỉ timer dự phòng</option>
  </select>
  <button id="start" type="button">Bắt đầu lượt mới</button>
  <button id="stop" type="button" disabled>Dừng</button>
  <button id="reset" type="button">Đặt lại</button>
  <label for="progress">Bản ghi đã xử lý</label>
  <progress id="progress" max="48" value="0"></progress>
  <p id="totals">Tạm tính: 0/48 mục; 0 phút; 0 mục DOM.</p>
  <p id="status" role="status">Chưa chạy.</p>
  <h2>Nhật ký gần nhất</h2>
  <pre id="trace">Chưa có callback.</pre>
  <script>
    "use strict";
    (() => {
      const byId = (id) => document.getElementById(id);
      const ui = {
        mode: byId("mode"), start: byId("start"), stop: byId("stop"),
        reset: byId("reset"), progress: byId("progress"),
        totals: byId("totals"), status: byId("status"), trace: byId("trace")
      };
      const records = Object.freeze(Array.from({ length: 48 }, (_, i) =>
        Object.freeze({ id: `bai-${i + 1}`, minutes: (i % 5 + 1) * 5,
          group: i % 3 === 0 ? "dom" : "events" })
      ));
      const MAX_IDLE_ITEMS = 4;
      const SOFT_MS = 3;
      const RESERVE_MS = 1;
      const IDLE_TIMEOUT_MS = 300;
      const FALLBACK_DELAY_MS = 32;
      const EMPTY_LIMIT = 3;
      const CALLBACK_LIMIT = 240;
      let current = null;
      let serial = 0;

      function owns(run) {
        return current === run && !run.stopped;
      }
      function controls(running) {
        ui.start.disabled = running;
        ui.mode.disabled = running;
        ui.stop.disabled = !running;
      }
      function paint(run) {
        ui.progress.value = run.index;
        const prefix = run.index === records.length ? "Đủ dữ liệu" : "Tạm tính";
        ui.totals.textContent = `${prefix}: ${run.index}/48 mục; ` +
          `${run.minutes} phút; ${run.dom} mục DOM.`;
        ui.trace.textContent = run.log.length ? run.log.join("\n") : "Chưa có callback.";
      }
      function note(run, text) {
        run.log.push(text);
        if (run.log.length > 20) run.log.shift();
      }
      function cancelPending(run) {
        const ticket = run.pending;
        run.pending = null;
        if (ticket === null) return;
        try {
          if (ticket.kind === "idle") window.cancelIdleCallback(ticket.id);
          else window.clearTimeout(ticket.id);
        } catch {
          // Quyền phiên đã bị thu hồi; callback cũ vẫn phải qua owns().
          note(run, "Không hủy được handle; quyền callback đã bị thu hồi.");
        }
      }
      function end(run, text) {
        if (!owns(run)) return;
        current = null;
        run.stopped = true;
        cancelPending(run);
        controls(false);
        paint(run);
        ui.status.textContent = text;
      }
      function consume(run) {
        const row = records[run.index];
        run.minutes += row.minutes;
        if (row.group === "dom") run.dom += 1;
        run.index += 1;
      }
      function deliver(run, ticket, deadline) {
        if (!owns(run) || run.pending !== ticket) return;
        run.pending = null;
        try {
          run.callbacks += 1;
          const idleNormal = ticket.kind === "idle" && !deadline.didTimeout;
          const cap = idleNormal ? MAX_IDLE_ITEMS : 1;
          const started = performance.now();
          let count = 0;
          while (run.index < records.length && count < cap) {
            if (idleNormal && (deadline.timeRemaining() <= RESERVE_MS ||
                performance.now() - started >= SOFT_MS)) break;
            consume(run);
            count += 1;
          }
          run.emptyTurns = count === 0 ? run.emptyTurns + 1 : 0;
          const kind = ticket.kind === "idle"
            ? (deadline.didTimeout ? "idle-timeout" : "idle-thường")
            : ticket.kind;
          note(run, `#${run.callbacks} ${kind}: +${count}; tổng ${run.index}/48`);
          paint(run);
          if (run.index === records.length) {
            end(run, `Hoàn tất lượt ${run.number}: 48 mục, 705 phút, 16 mục DOM.`);
          } else if (run.callbacks >= CALLBACK_LIMIT) {
            end(run, "Đã dừng ở giới hạn callback. Kết quả còn tạm tính; kiểm tra chính sách.");
          } else if (run.emptyTurns >= EMPTY_LIMIT) {
            run.emptyTurns = 0;
            schedule(run, true);
          } else {
            schedule(run, false);
          }
        } catch {
          end(run, "Lượt đã dừng do lỗi. Các số đang thấy chỉ là tạm tính; có thể bắt đầu lại.");
        }
      }
      function schedule(run, forceProgress) {
        if (!owns(run) || run.pending !== null) return;
        const ticket = { kind: "idle", id: null };
        run.pending = ticket;
        if (run.useIdle && !forceProgress) {
          try {
            ticket.id = window.requestIdleCallback(
              (deadline) => deliver(run, ticket, deadline),
              { timeout: IDLE_TIMEOUT_MS }
            );
            return;
          } catch {
            run.useIdle = false;
            note(run, "Đăng ký idle lỗi; chuyển sang timer dự phòng, không coi là idle.");
          }
        }
        ticket.kind = forceProgress ? "timer-tiến-bộ" : "timer-dự-phòng";
        try {
          ticket.id = window.setTimeout(
            () => deliver(run, ticket, null), FALLBACK_DELAY_MS
          );
        } catch {
          run.pending = null;
          end(run, "Không đăng ký được callback. Lượt đã dừng; chưa có kết quả hoàn tất.");
        }
      }
      function start() {
        if (current !== null) return;
        const nativePair = typeof window.requestIdleCallback === "function" &&
          typeof window.cancelIdleCallback === "function";
        const run = {
          number: ++serial, index: 0, minutes: 0, dom: 0,
          callbacks: 0, emptyTurns: 0, pending: null, stopped: false,
          useIdle: ui.mode.value === "auto" && nativePair, log: []
        };
        current = run;
        controls(true);
        paint(run);
        ui.status.textContent = run.useIdle
          ? `Lượt ${run.number}: đã nhận việc; ưu tiên idle nếu được giao.`
          : `Lượt ${run.number}: đã nhận việc; dùng timer dự phòng, không phải idle.`;
        schedule(run, false);
      }
      function stop() {
        if (current !== null) {
          end(current, "Đã dừng. Các số còn tạm tính, không phải kết quả hoàn tất.");
        }
      }
      function reset() {
        if (current !== null) end(current, "Đã dừng lượt cũ.");
        ui.progress.value = 0;
        ui.totals.textContent = "Tạm tính: 0/48 mục; 0 phút; 0 mục DOM.";
        ui.trace.textContent = "Chưa có callback.";
        ui.status.textContent = "Đã đặt lại. Bấm Bắt đầu lượt mới khi cần.";
        controls(false);
      }
      ui.start.addEventListener("click", start);
      ui.stop.addEventListener("click", stop);
      ui.reset.addEventListener("click", reset);
      window.addEventListener("pagehide", () => {
        if (current !== null) end(current, "Đã dừng khi rời trang. Không tự chạy lại.");
      });
    })();
  </script>
</body>
</html>
```

### 6.1. Vì sao `deadline` có thể là null mà không lỗi?

Đường timer không giả tạo `IdleDeadline`. Trong `deliver`, biểu thức kiểm tra `ticket.kind === "idle"` trước khi đọc `deadline.didTimeout`. Phép kiểm tra thời gian cũng chỉ chạy khi `idleNormal` đúng. Như vậy một đối tượng null không bị dùng như deadline, và nhật ký vẫn phân biệt rõ hai loại nguồn.

Một “polyfill” đặt `didTimeout = false` rồi trả tùy ý 50 từ `timeRemaining()` sẽ khiến thuật toán tin có ngân sách mà timer chưa từng được cấp. Lab tránh che thông tin này bằng cách mô hình hóa loại lịch thành dữ liệu của vé. Tên `timer-dự-phòng` là một phần của quan sát, không phải chi tiết nên giấu.

### 6.2. Vì sao có cả giới hạn số và thời gian?

Giới hạn bốn đơn vị làm ca kiểm tra dễ đoán ngay khi đồng hồ bị làm thô hoặc ước lượng luôn dương. Ngân sách mềm ba mili giây cho một cơ hội dừng sớm giữa hai bản ghi khi chi phí tăng. Đường timeout/timer dùng một đơn vị để tránh suy diễn rằng đã chờ lâu thì được phép chiếm luồng lâu.

Tuy nhiên phép cộng 48 bản ghi ở đây quá nhỏ để đo lợi ích hiệu năng có ý nghĩa. Sự nhỏ đó là cố ý: mục tiêu là kiểm tra hợp đồng và các nhánh, không tạo một màn trình diễn tải nặng. Đừng tăng dữ liệu đến mức gây bất tiện cho người thử chỉ để thanh tiến độ chạy chậm hơn.

### 6.3. Vì sao kết quả có thể tạm tính mà vẫn an toàn?

Mỗi bản ghi chỉ được nhận sau khi qua kiểm quyền, và chỉ số tăng ở một nơi. Nút Dừng giữ các số đã tính nhưng thông báo rõ chúng không phải kết quả hoàn tất. Nút Đặt lại xóa đầu ra và thu hồi phiên trước. Lượt mới tạo bộ tích lũy mới, không tiếp tục sử dụng đối tượng đã dừng.

Một thiết kế khác có thể giữ mọi thứ riêng đến lúc xong rồi mới công bố một lần. Nếu chọn cách đó, đừng gắn nhãn số bản ghi đã xem là kết quả cuối. Điều cốt lõi là hợp đồng hiển thị nhất quán, không phải mọi ứng dụng đều phải cho thấy tạm tính.

### 6.4. Vì sao không disable toàn bộ trang?

Đây là công việc bổ sung; nó không được độc chiếm điều hướng. Lab chỉ khóa lựa chọn chế độ và nút bắt đầu của chính phiên để người thử không hiểu nhầm chế độ hiện tại bị thay giữa chừng. Nút Dừng và Đặt lại vẫn dùng được. Không có lệnh focus tự động, không chặn Tab và không viết bàn phím tùy biến cho các nút HTML gốc.

Khi kết hợp vào trang thật, giữ những phần người dùng đang làm không bị thay node liên tục. Việc một mock thấy `.disabled` đổi đúng chưa chứng minh thứ tự Tab, dấu chỉ focus hay câu thông báo của trình đọc màn hình. [WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

## 7. Đọc các nhánh biên trước khi tối ưu

| Ca | Diễn biến trong chính sách lab | Kết luận được phép |
| --- | --- | --- |
| Native idle, luôn có dư thời gian trong fixture | Mỗi lượt tối đa 4, đủ sau 12 lượt nếu không lỗi | Giới hạn số được thực thi trong fixture ấy |
| Native idle, mọi callback báo timeout | Mỗi lượt đúng 1 khi còn dữ liệu | Timeout không mở khóa toàn bộ hàng đợi |
| Idle thường liên tiếp có 0 ms | Ba lượt không làm; một timer làm 1; lặp lại nếu cần | Chính sách không tự đứng mãi vì từ chối đơn vị nhỏ |
| Ép chế độ timer | 48 lượt xử lý, mỗi lượt 1 | Timer không cần đối tượng deadline |
| Thiếu một API trong cặp idle | Dùng timer ngay từ đầu | Không thử hủy idle bằng API không có |
| Đăng ký idle ném lỗi | Ghi log và tắt ưu tiên idle của phiên này | Có đường lui rõ ràng, không báo đã thử nghiệm API native |
| Dừng trước callback đầu | Thu hồi phiên, hủy vé chờ | Đầu ra còn 0, không phải hoàn tất |
| Callback cũ được fixture giao sau reset | Bị loại trước khi sửa ô pending hoặc đầu ra | Guard bảo vệ quyền ứng dụng |
| Hoàn tất rồi bấm bắt đầu | Tạo phiên và bộ tích lũy mới | Không cộng kết quả lần trước vào lần sau |
| Rời trang giữa lượt | Dừng, không tự nối lại | Công việc này được phép bỏ và chạy lại thủ công |

Số callback 12 và 48 trong bảng có điều kiện, không phải dự đoán cho mọi trình duyệt. Chẳng hạn native idle có thể kết hợp các lượt bốn mục, ít hơn bốn mục, không mục và timeout. Không viết một bài kiểm thử tích hợp đòi đúng 12 callback rồi kết luận API sai khi số khác.

### 7.1. Tính kết quả đối chiếu không cần chạy lịch

Với 45 bản ghi đầu, chu kỳ năm giá trị phút lặp 9 lần: `9 × (5 + 10 + 15 + 20 + 25) = 675`. Ba bản ghi còn lại đóng góp `5 + 10 + 15 = 30`, tổng là 705. Các chỉ số chia hết cho 3 trong khoảng 0 đến 47 là 0, 3, …, 45, có 16 mục.

Đây là oracle dữ liệu của lab. Nó không cần biết idle callback chạy lúc nào. Tách oracle nghiệp vụ khỏi lịch thực thi giúp bạn thử nhiều thứ tự giao callback mà vẫn có cùng kết quả cuối.

### 7.2. Điều gì xảy ra nếu người dùng đổi lựa chọn rất nhanh?

Chế độ bị khóa trong một phiên nhưng vẫn phải có kiểm quyền ở tầng logic: HTML disabled không thay cho invariant. `start` từ chối khi đang có phiên. `reset` thu hồi phiên cũ trước khi trả điều khiển về trạng thái sẵn sàng. Nếu callback cũ đến sau đó, `current === run` không còn đúng. Mỗi lớp đóng một đường lỗi riêng.

Nếu sau này cho phép thay cấu hình giữa phiên, phải chọn rõ “áp dụng lượt sau” hay “hủy và tạo snapshot mới”. Đừng để một callback đã nhận dữ liệu cũ đọc cấu hình mới mà người dùng tưởng đã áp dụng cho toàn bộ kết quả.

## 8. Tương thích: phát hiện khả năng và gọi đúng tên đường lui

Dữ liệu MDN Browser Compatibility Data tra cứu ngày 17-12-2026 ghi nhận `requestIdleCallback` và `cancelIdleCallback` ở Chrome từ 47 và Firefox từ 55. Mục Safari đang ghi `preview` kèm tùy chọn bật, không phải một phiên bản Safari ổn định được bật mặc định. Vì vậy bài không coi cặp API này là có ở mọi trình duyệt phổ biến. [BCD của Window](https://github.com/mdn/browser-compat-data/blob/main/api/Window.json)

Đừng dùng chuỗi user-agent để chọn nhánh. Lab kiểm cả hai hàm lúc bấm bắt đầu và cho phép ép đường timer bằng một lựa chọn bình thường của trang. Kiểm khả năng không chứng minh chất lượng lịch; nó chỉ trả lời bạn có thể thử dùng bề mặt API nào trong phiên đó.

Ba cách nói cần tách:

- **Có API:** hai thuộc tính có kiểu hàm trong môi trường đang dùng.
- **Đã dùng API:** đăng ký native không ném lỗi và vé chọn nguồn idle.
- **Đã quan sát hành vi native phù hợp:** chạy ca kiểm thử trong trình duyệt thật và ghi kết quả.

Một fixture tự đặt hai hàm lên đối tượng `window` chỉ giúp chạy đường mã tương ứng. Nó không biến Node thành một trình duyệt có heuristic idle hoặc một bộ kiểm tra hỗ trợ WebKit.

### 8.1. Nếu môi trường không chạy được timer?

Lab báo không đăng ký được callback và kết thúc phiên. Nó không quay sang đệ quy đồng bộ hoặc nối microtask vô hạn để “cố hoàn tất”. Đường lui chỉ có ích khi giữ nguyên các giới hạn an toàn của công việc; bỏ giới hạn để tránh thông báo lỗi không phải phục hồi.

Nếu tích hợp có hạ tầng lập lịch riêng, có thể tiêm một adapter có `schedule` và `cancel`. Adapter phải khai báo ý nghĩa của nguồn, cách báo lỗi và quyền sở hữu handle. Không nên trộn các adapter trong cùng một phép đo rồi so sánh như cùng điều kiện.

## 9. Kiểm thử theo lớp bằng chứng

### 9.1. Tính đúng của chính sách, không cần engine idle

Có thể tạo một bộ lập lịch kiểm soát được để giữ callback và chỉ giao khi bài kiểm tra yêu cầu. Trước hết thử deadline dư thời gian, deadline bằng không và cờ timeout. Đọc số bản ghi trước/sau để kiểm giới hạn lát xử lý. Kế tiếp giữ lại callback cũ, hủy/đặt lại, tạo phiên mới, rồi giao callback cũ để xác nhận nó không sửa đầu ra.

Đặc biệt kiểm handle có giá trị 0, lỗi đăng ký, lỗi hủy và cả trường hợp thiếu một nửa cặp API. Nếu mock tự gọi callback ngay trong hàm đăng ký, bạn đang kiểm một adapter đồng bộ khác với hợp đồng API native; hãy ghi rõ hoặc sửa fixture. Lab dựa vào đăng ký bất đồng bộ, không hứa hỗ trợ adapter tự gọi callback trước khi trả handle.

Những kiểm tra này chứng minh các nhánh trong mã ứng dụng dưới điều kiện đã cấp. Chúng không chứng minh thuật toán native của `requestIdleCallback`, việc nhường cho input hay thời điểm render.

### 9.2. Kế hoạch chạy trình duyệt thật

Bảng sau là **kế hoạch**, không phải bảng kết quả đã PASS:

| Mã ca | Chuẩn bị / hành động | Quan sát cần ghi |
| --- | --- | --- |
| N1 | Mở trang, chọn auto, bấm Bắt đầu | Thông báo nhận việc xuất hiện; ghi API có sẵn và nguồn log thực tế |
| N2 | Chờ hoàn tất ở tab đang hiển thị | 48/48, 705 phút, 16 DOM; ghi số callback thay vì áp đặt số |
| N3 | Chọn chỉ timer, chạy lại | Log timer-dự-phòng; kết quả nghiệp vụ không đổi |
| N4 | Dừng trước khi đủ mục | Không có thông báo hoàn tất; tạm tính dừng tăng sau khi handler đã xử lý |
| N5 | Đặt lại rồi bắt đầu | Các số cũ bị xóa, lượt mới không cộng dồn |
| N6 | Dùng Tab và Shift+Tab, kích hoạt nút bằng bàn phím | Nút và lựa chọn có nhãn, dấu focus nhìn thấy, không có bẫy |
| N7 | Quan sát bằng trình đọc màn hình phù hợp | Các mốc nhận việc/dừng/xong có ích; không bị đọc một dòng mỗi mục |
| N8 | Rời trang rồi quay lại theo đường trình duyệt hỗ trợ | Không tự tiếp tục phiên cũ; có thể bấm chạy lại |
| N9 | Thử viewport hẹp và tăng cỡ chữ | Văn bản/log không che nút, số liệu vẫn đọc được |
| N10 | So sánh trên một môi trường có và một môi trường không có cặp idle | Ghi đúng phiên bản/OS/khả năng; không suy từ tên trình duyệt |
| N11 | Quan sát timeline khi thao tác bình thường, dữ liệu vẫn nhỏ | Phân biệt thời gian JS, layout và render; không kết luận từ log đơn lẻ |
| N12 | Mở tab nền rồi trở lại nếu cần đánh giá chính sách sản phẩm | Ghi điều kiện hiển thị và độ chậm; không đòi callback đúng hạn tuyệt đối |

Ca deadline bằng không liên tục có thể không xuất hiện tự nhiên trong một lượt native. Đừng chờ nó rồi đánh dấu nhánh đã bao phủ chỉ vì trang chạy xong. Dùng kiểm tra chính sách có kiểm soát cho nhánh đó và giữ kết quả native riêng.

### 9.3. Báo cáo ngắn mà đủ tái hiện

Một ghi nhận hữu ích có môi trường, chế độ, đầu vào, thao tác, đầu ra số, thông báo và phần chưa thử. Ví dụ mẫu điền: “Chrome phiên bản …, OS …, auto, 48 bản ghi; dừng sau … callback; số giữ ở …; chưa chạy trình đọc màn hình.” Không điền một quan sát mà người thử chưa thực sự thực hiện.

Không dùng toàn bộ test logic đều xanh để gộp thành “tương thích mọi browser” hoặc “đạt WCAG”. Chất lượng ứng dụng còn cần kiểm trải nghiệm với công cụ và phạm vi phù hợp.

## Lỗi thường gặp và cách sửa

| Cách làm có vấn đề | Dấu hiệu / nguyên nhân | Cách điều chỉnh trong phạm vi bài |
| --- | --- | --- |
| Gọi idle nhưng callback vẫn xử lý toàn bộ mảng | Chỉ đổi nơi bắt đầu, không có điểm nhường | Tách đơn vị nhỏ, giữ chỉ số và hạn mỗi lát |
| Mặc định “background” là worker | Hiểu sai quyền thực thi | Ghi rõ code vẫn ở luồng chính |
| Dùng `didTimeout` để bỏ mọi rào vòng lặp | Timeout thành giấy phép làm hết | Đặt hạn số riêng cho đường timeout |
| Luôn đòi `timeRemaining()` dương | Các callback ít ngân sách không tạo tiến độ | Công bố đường tiến bộ nhỏ, có loại nguồn rõ ràng |
| Đăng ký lại vô hạn không có dữ liệu hữu hạn | Không có điều kiện thành công/thoát | Chốt hàng đợi, giới hạn callback và trạng thái kết thúc |
| Gọi timer nhưng báo là idle | Người thử suy sai khả năng nền tảng | Dán nhãn timer/fallback, không dựng deadline giả |
| Hủy theo kiểu `if (id)` | Bỏ sót handle giá trị 0 trong kiểm tra | Dùng ô rỗng riêng, kiểm bằng null |
| Một handle không kèm loại lịch | Không biết hủy bằng API nào | Vé chứa kind và id |
| Callback cũ xóa pending trước khi kiểm quyền | Phiên mới mất vé hoặc bị ghi đè | Kiểm cả phiên lẫn danh tính vé đầu callback |
| Báo xong ngay sau khi đăng ký | Nhầm đăng ký với hoàn tất | Chỉ báo xong khi đủ dữ liệu |
| Đọc layout/ghi rất nhiều DOM trong từng bản ghi | Phần hiển thị phá giả định đơn vị nhỏ | Tích lũy dữ liệu, công bố đầu ra gọn theo lát |
| Coi timeout/timer là hạn chót | Test dựa vào số mili giây cứng | Kiểm đúng kết quả và ghi thời gian quan sát riêng |

Khi sửa lỗi, hãy giữ một ca tái hiện nhỏ. Không cần thêm tác vụ nặng, tạo hàng nghìn callback hay cố làm trang thiếu phản hồi. Điều cần chứng minh là invariant nào bị phá, không phải mức độ gây khó chịu cho người dùng.

## Bài thực hành

Mỗi bài là nhiệm vụ độc lập trên bản sao lab và dữ liệu hư cấu. Viết kết quả dự kiến trước khi mở đáp án; fixture chỉ xác nhận chính sách ứng dụng trong điều kiện được cấp.

### Bài 1: Lập bảng cho đường ít ngân sách

Đầu vào là phiên mới, ưu tiên idle, đủ 48 bản ghi. Fixture giao ba callback idle thường liên tiếp, mỗi lần `timeRemaining()` trả 0; sau đó giao đúng vé timer được ứng dụng tạo.

Ghi bốn dòng gồm loại callback vừa giao, chỉ số sau callback, `emptyTurns` sau callback và loại vé kế tiếp. Không tăng ngân sách hay thay dữ liệu để tránh nhánh không tiến bộ.

### Bài 2: Thay hạn số, giữ hợp đồng kết quả

Trên bản sao mới, đổi `MAX_IDLE_ITEMS` từ 4 thành 2. Trong fixture, mọi callback là idle thường, ước lượng luôn lớn hơn 1 ms, đồng hồ chưa chạm 3 ms và không có lỗi.

Nêu số callback cần để đủ dữ liệu, số của ba bộ đếm cuối và một điều kiện PASS khi chạy trình duyệt thật. Giải thích vì sao không áp số callback fixture cho mọi trình duyệt.

### Bài 3: Kiểm quyền trước khi xóa vé

Fixture giữ callback của phiên A. Tiếp theo gọi Đặt lại, bắt đầu phiên B và giữ vé B chưa giao. Giao callback A, rồi mới giao callback B.

Viết bốn điều kiện chấp nhận cho đầu ra và vé B. Cung cấp phép thử JavaScript nhỏ xác nhận thứ tự kiểm quyền, không tự nhận rằng nó đã kiểm native idle.

### Bài 4: Thêm bộ đếm events có vòng đời đầy đủ

Bản sao mới dùng đúng mảng 48 mục. Thêm bộ đếm nhóm `events` vào phiên và đầu ra, không tạo lịch mới, không thêm thao tác DOM cho từng bản ghi.

Liệt kê vị trí cần sửa và cung cấp phần mã thay đổi. Đầu ra phải có kết quả đủ dữ liệu, bất biến giữa hai nhóm và chỉ số; Dừng còn nhãn tạm tính, Đặt lại đưa mọi số về 0, lượt sau không cộng dồn.

### Bài 5: Quyết định phạm vi sản phẩm

Xét hai yêu cầu độc lập: chuẩn bị gợi ý lọc từ snapshot nhỏ có thể bỏ; xác nhận một thay đổi quan trọng mà người dùng vừa yêu cầu lưu.

Viết bảng quyết định gồm khả năng dùng hàng đợi của bài, điều kiện nhận việc và ý nghĩa thông báo hoàn tất. Nêu ít nhất một dữ kiện còn thiếu cho mỗi yêu cầu, thay vì chỉ thêm timeout rồi nhận cả hai.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Lượt được giao | Chỉ số sau lượt | emptyTurns sau lượt | Vé kế tiếp |
| --- | --- | --- | --- |
| Idle thường thứ nhất, ngân sách 0 | 0 | 1 | idle |
| Idle thường thứ hai, ngân sách 0 | 0 | 2 | idle |
| Idle thường thứ ba, ngân sách 0 | 0 | 0 | timer-tiến-bộ |
| Timer tiến bộ | 1 | 0 | idle nếu API của phiên vẫn dùng được |

Lượt thứ ba đã đạt bộ đếm 3 nhưng đưa nó về 0 **trước khi** đăng ký timer tiến bộ. Timer nhận một đơn vị, không cần deadline giả; sau đó chính sách lại ưu tiên idle. Bảng không cho biết số mili giây thực tế đã trôi qua.

### Đáp án bài 2

Fixture đã cho nhận đúng hai bản ghi mỗi lượt nên cần `48 / 2 = 24` callback. Kết quả vẫn là 48 mục, 705 phút và 16 DOM: thay hạn mỗi lát không thay mảng hoặc phép cộng.

Điều kiện chấp nhận native: nếu phiên hoàn tất hợp lệ thì ba số cuối khớp oracle, không có thông báo hoàn tất khi còn dữ liệu và Dừng/Đặt lại vẫn có đường thao tác rõ. Ghi số callback đã quan sát cùng môi trường, không bắt nó bằng 24. Native có thể giao ít ngân sách, hết timeout hoặc chậm; fixture thuận lợi không đoán thay lịch trình duyệt.

### Đáp án bài 3

Bốn điều kiện chấp nhận:

1. Callback A không đổi số hoặc trạng thái B.
2. Callback A không xóa/thay vé B.
3. Callback A không làm tăng bộ đếm xử lý của B.
4. Khi giao đúng callback B, B vẫn tiến bộ đúng một đơn vị của phép thử.

Đoạn độc lập sau chỉ kiểm **cổng phiên/vé** và thứ tự xóa pending, không triển khai idle deadline, DOM hoặc điều phối native:

```js
(() => {
  const requireThat = (condition, message) => {
    if (!condition) throw new Error(message);
  };
  let current = null;
  let displayed = 0;
  function makeRun() {
    const run = { stopped: false, pending: null, processed: 0 };
    const ticket = {};
    run.pending = ticket;
    return {
      run, ticket,
      deliver() {
        if (current !== run || run.stopped || run.pending !== ticket) return;
        run.pending = null;
        run.processed += 1;
        displayed = run.processed;
      }
    };
  }
  const a = makeRun();
  current = a.run;
  current = null;
  a.run.stopped = true;
  a.run.pending = null;
  displayed = 0;
  const b = makeRun();
  current = b.run;
  a.deliver();
  requireThat(displayed === 0, "Callback A đã sửa đầu ra B");
  requireThat(b.run.pending === b.ticket, "Callback A đã xóa vé B");
  requireThat(b.run.processed === 0, "Callback A đã làm B tiến bộ");
  b.deliver();
  requireThat(displayed === 1 && b.run.pending === null,
    "Callback B không còn tiến bộ đúng");
  return "Bốn điều kiện cổng phiên/vé đạt trong phép thử nhỏ";
})();
```

Để kiểm toàn lab, vẫn phải giữ callback của fixture, kích hoạt các handler và chụp đầu ra trước/sau. Kiểm cổng nhỏ không thay đường reset, đăng ký hoặc cập nhật DOM của ứng dụng.

### Đáp án bài 4

Sửa sáu vị trí: khởi tạo `run`, `consume`, `paint`, thông báo hoàn tất, chuỗi Đặt lại và chuỗi ban đầu trong HTML. Đổi initializer thành `number: ++serial, index: 0, minutes: 0, dom: 0, events: 0,` rồi thay **toàn bộ** hai hàm:

```js
function consume(run) {
  const row = records[run.index];
  run.minutes += row.minutes;
  if (row.group === "dom") run.dom += 1;
  else run.events += 1; // Mảng cố định của lab chỉ có hai nhóm.
  run.index += 1;
}
function paint(run) {
  ui.progress.value = run.index;
  const prefix = run.index === records.length ? "Đủ dữ liệu" : "Tạm tính";
  ui.totals.textContent = prefix + ": " + run.index + "/48 mục; " +
    run.minutes + " phút; " + run.dom + " mục DOM; " +
    run.events + " mục events.";
  ui.trace.textContent = run.log.length ? run.log.join("\n") : "Chưa có callback.";
}
```

Thay câu trong nhánh đủ dữ liệu bằng `Hoàn tất lượt ${run.number}: 48 mục, 705 phút, 16 mục DOM, 32 mục events.`, giữ nó trong template literal của lời gọi hiện có. Chuỗi ban đầu trong HTML và chuỗi `reset` cùng dùng `Tạm tính: 0/48 mục; 0 phút; 0 mục DOM; 0 mục events.`.

Bất biến là `run.dom + run.events === run.index` vì mỗi bản ghi đi đúng một nhánh. Tổng events đủ dữ liệu là `48 - 16 = 32`. Dừng giữa lượt vẫn qua `end` với nhãn tạm tính; reset xóa số hiển thị và thu hồi run cũ; lần bắt đầu sau tạo `events: 0` mới. Khi có nhóm thứ ba, phải đổi điều kiện và oracle thay vì coi mọi thứ không phải DOM là events.

### Đáp án bài 5

| Yêu cầu | Dùng hàng đợi này? | Điều kiện / dữ kiện cần biết | Ý nghĩa hoàn tất |
| --- | --- | --- | --- |
| Gợi ý lọc bổ sung | Có thể, không mặc định | Snapshot nào, đơn vị có nhỏ không, bỏ kết quả có hại gì, hủy lúc nào? | Đã xử lý đủ snapshot còn hiệu lực, không hứa hạn chót |
| Lưu thay đổi quan trọng | Không dùng đăng ký idle làm xác nhận lưu | Độ bền cần ở đâu, ai xác nhận, đóng trang xử lý thế nào, thử lại ra sao? | Do quy trình lưu riêng xác nhận, không do idle handle chứng nhận |

Điểm phân biệt là cam kết người dùng đang dựa vào. Việc phụ được phép bỏ/làm lại phù hợp hơn với lab; thao tác lưu cần cơ chế bảo toàn và ghi nhận mà bài không có. Không tự bổ sung hạ tầng lưu hoặc lời hứa hoàn tất bằng cách đổi một hằng số.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao gọi callback “background” không có nghĩa là chạy trên luồng khác?
2. `didTimeout === true` có cho phép xử lý hết mảng và chứng minh đang rảnh không?
3. Vì sao kiểm ngân sách một lần ở đầu không đủ, và kiểm trước mỗi đơn vị vẫn là giới hạn mềm?
4. `cancelIdleCallback` và guard danh tính phiên/vé giải quyết hai vấn đề nào khác nhau?
5. Khi có `requestIdleCallback` nhưng thiếu hàm hủy, vì sao lab chọn timer? Timer có giữ ý nghĩa idle không?
6. Kết quả 48 mục/705 phút/16 DOM đạt trong mock có đủ để tuyên bố tương thích trình duyệt và khả năng tiếp cận không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Callback dùng event loop của Window và cùng luồng chính với công việc trang. Ứng dụng chỉ đề nghị cơ hội xử lý phù hợp, không tạo worker hoặc làm phép tính nguyên khối thành song song.
2. Không: không được làm hết mảng và cũng không chứng minh đang rảnh. Cờ mô tả đường gọi vì quá thời gian chờ; lab vẫn áp hạn một đơn vị, không lấy chậm trễ làm lý do kéo dài callback.
3. Các đơn vị trước đã tiêu thời gian nên ước lượng ban đầu không đủ cho toàn lô. Kiểm giữa đơn vị giúp dừng sớm nhưng không ngắt được đơn vị đang chạy; còn chi phí công bố DOM sau vòng lặp.
4. API hủy gỡ đăng ký còn chờ theo handle. Guard quyết định callback được fixture giao muộn còn quyền sửa phiên không; kiểm trước khi xóa pending bảo vệ cả vé hiện tại.
5. Lab cần một cặp có thể đăng ký và dọn dẹp nhất quán, không chỉ đường bắt đầu. Timer là nhánh thay thế có hạn nhỏ và loại nguồn riêng, không phải cách phát hiện hay mô phỏng khoảng idle.
6. Chưa đủ. Nó đối chiếu dữ liệu và logic dưới điều kiện fixture; ghi riêng ca trình duyệt, OS/phiên bản, bàn phím, công nghệ hỗ trợ và phần chưa chạy. Không suy paint hoặc WCAG từ bộ đếm.

</details>

## Checklist trước khi xuất bản

- [ ] Công việc được phép hoãn/bỏ, không chặn cam kết lưu hoặc tác vụ chính.
- [ ] Snapshot hữu hạn có oracle dữ liệu độc lập với số callback và thời gian chạy.
- [ ] Đơn vị có chi phí nhỏ được giải thích; không gọi ngân sách mềm là giới hạn ngắt cứng.
- [ ] Idle thường kiểm lại thời gian trước mỗi đơn vị và có hạn số riêng.
- [ ] Timeout/timer chỉ nhận một đơn vị; không có nhánh mở khóa toàn hàng đợi.
- [ ] Nhiều lượt không tiến bộ có đường timer có tên và chỉ một vé chờ.
- [ ] Vé chứa loại và handle; 0 không bị nhầm với ô rỗng, API hủy khớp loại.
- [ ] Guard phiên/vé chạy trước khi xóa pending, ghi DOM hoặc hẹn tiếp.
- [ ] Dừng/reset/lỗi/pagehide thu hồi quyền cũ; thử callback cũ và lượt mới sau đó.
- [ ] Kiểm cả cặp API và thử đường timer; báo fallback đúng tên, không chế deadline.
- [ ] Phân biệt tạm tính/hoàn tất, log hữu hạn, không tự chuyển focus; có kế hoạch bàn phím/AT.
- [ ] Báo cáo tách mock/native/phần chưa chạy; không hứa số callback, hạn chót hay paint ngoài bằng chứng.

## 10. Điều cần giữ lại

Sự đúng đắn của hàng đợi không đến từ việc chọn một API có chữ “idle”. Nó đến từ việc công bố công việc được phép hoãn, định nghĩa đơn vị nhỏ, giữ đúng quyền sở hữu và báo đầu ra đúng mức hoàn tất.

Trong lab, deadline giúp quyết định lát thường; timeout không mở khóa vòng lặp; timer không giả làm idle; ít ngân sách liên tiếp có một đường tiến bộ hữu hạn. Cùng một dữ liệu có thể đi qua nhiều lịch quan sát khác nhau nhưng phải dẫn đến cùng kết quả nghiệp vụ khi hoàn tất hợp lệ.

Trước khi đưa vào sản phẩm, hãy hỏi lại: nếu việc này không được chạy trong phiên hiện tại, người dùng có mất một cam kết quan trọng không? Nếu có, đó là dấu hiệu cần thay thiết kế, không chỉ giảm một hằng số timeout.

## Tài liệu tham khảo

- [W3C — Cooperative Scheduling of Background Tasks](https://www.w3.org/TR/requestidlecallback/): hợp đồng idle callback, deadline và các đường xử lý; đọc trạng thái Working Draft khi trích dẫn.
- [WHATWG HTML — Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops): phân biệt hàng tác vụ, điều kiện được chạy và những quan sát không đồng nghĩa với paint.
- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): đường timer dùng cho tương thích; độ trễ yêu cầu không phải lịch thời gian thực.
- [MDN — Window.requestIdleCallback()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestIdleCallback): tra cách gọi, timeout và tương thích; đối chiếu đặc tả khi suy luận thuật toán.
- [MDN Browser Compatibility Data — Window](https://github.com/mdn/browser-compat-data/blob/main/api/Window.json): dữ liệu hỗ trợ cho cả hai phương thức; kiểm mục stable/preview/flags, không chỉ tìm tên browser.
- [WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): đánh giá thông báo trạng thái mà không tự chuyển focus; không thay cho kiểm thử công nghệ hỗ trợ thật.
