# Hủy công việc với AbortSignal và kết hợp tín hiệu hủy

> **Trọng tâm bài học:** Phối hợp yêu cầu dừng từ người dùng, thời hạn và vòng đời bằng cùng một signal, nhưng vẫn chỉ ra ai dọn từng tài nguyên. **Nguyên tắc cốt lõi:** Hủy là hợp tác và giữ lý do đầu đã ghi nhận; quyền cập nhật giao diện phải được kiểm tra riêng trước khi công bố tiến độ, lỗi hoặc kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân chia quyền phát lệnh của controller với quyền quan sát của signal.
- Thiết kế hàm trả Promise nhận signal đã hủy hoặc hủy trong khi chờ mà không bỏ quên timer/listener.
- Giữ nguyên lý do hủy và không phân loại lỗi chỉ bằng tên `AbortError`.
- Kết hợp các nguồn dừng bằng `AbortSignal.any()`; hiểu nguồn nào thắng khi signal đầu vào đã hủy.
- Chọn thời hạn tích hợp hoặc timer do ứng dụng sở hữu tùy yêu cầu dọn dẹp.
- Tách việc dừng tài nguyên khỏi việc thu hồi quyền cập nhật giao diện của một lượt cũ.

Một nút Hủy chỉ thật sự hữu ích khi các phần đang làm việc hiểu cùng một hợp đồng: ngừng phần có thể ngừng, kết thúc lời hứa đang chờ, dọn tài nguyên và không để kết quả cũ quay lại thay màn hình mới. Đổi chữ trên nút thành “Đã hủy” chưa thực hiện những việc đó.

Bài này dùng JavaScript trong trình duyệt để phối hợp ba nguồn dừng: người dùng, thời hạn của một lượt và vòng đời vùng giao diện. Phòng thực hành chỉ xử lý sáu bản ghi hư cấu trong bộ nhớ. Không có yêu cầu mạng, ghi lưu trữ, tác vụ nền vô hạn hay vòng lặp bận để tạo tải. Khoảng chờ bằng timer giúp quan sát đường dừng, không mô phỏng tốc độ dịch vụ thực.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần đọc được `async`/`await`, `try`/`catch`/`finally`, callback timer và listener sự kiện. Quan trọng hơn, hãy phân biệt “đã yêu cầu hủy” với “công việc đã chịu dừng”.

Đích đến không phải viết một “Promise có thể hủy” mới. Promise vẫn giữ quy tắc hoàn tất một lần của nó; ứng dụng bổ sung một kênh yêu cầu ngừng hoạt động tạo ra kết quả.

## 2. Controller phát lệnh; signal truyền ý định

`AbortController` thường nằm ở nơi sở hữu một lượt công việc. Hàm thực hiện chỉ nhận `signal`, không cần biết nút Hủy, màn hình hay controller nào đang điều khiển nó. Cách phân chia này giúp cùng một hàm nhận yêu cầu dừng từ nhiều ngữ cảnh mà không tham chiếu trực tiếp tới giao diện.

Một signal chuyển sang trạng thái đã hủy một lần. Không có thao tác đưa nó về trạng thái ban đầu; lượt mới dùng controller mới. Lần gọi `abort()` sau không thay thế lý do đã ghi nhận. Nếu muốn giữ lịch sử mọi thao tác nhấn nút, đó là một dữ liệu khác, không phải `signal.reason`. Cơ chế controller/signal được định nghĩa trong [WHATWG DOM: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

```js
const controller = new AbortController();
const firstReason = Object.freeze({ kind: "user-cancel" });

controller.abort(firstReason);
controller.abort(Object.freeze({ kind: "too-late" }));

console.assert(controller.signal.aborted === true);
console.assert(controller.signal.reason === firstReason);
```

Trong ví dụ trên, đối tượng lý do được tạo bởi chính ứng dụng và giữ nguyên danh tính. Không nên dùng một đối tượng có dữ liệu nhạy cảm làm reason rồi vô tình in toàn bộ nó vào giao diện hoặc hệ thống ghi log.

Một số hoạt động của nền tảng hiểu signal trực tiếp. Hàm tự viết thì phải quyết định cách hợp tác. Truyền một signal vào một đối tượng tùy ý không làm timer, phép tính, thư viện hay callback cũ tự ngừng. Với phần xử lý đồng bộ đang giữ luồng chính, signal cũng không phải một ngắt cưỡng bức; cần các đơn vị ngắn và điểm kiểm tra hợp lý. Bài này không tạo phép tính dài để minh họa sự bất tiện đó.

### Trạng thái có thể đổi trước khi catch chạy

Yêu cầu hủy và phần `catch` sau `await` không phải cùng một điểm trong chương trình. Signal có thể đã ghi nhận lý do trong khi continuation của Promise vẫn còn phải chờ lượt chạy. Một lần Bắt đầu mới có thể xuất hiện giữa các quan sát của bạn.

Vì vậy, thiết kế đúng không chỉ dựa vào câu “hàm sẽ reject”. Trước khi `catch` của lượt A ghi một thông báo, nó cần biết A còn là lượt hiện hành không. Nếu B đã thay A, thông báo dừng của A cũng là một dạng kết quả cũ cần bị bỏ qua.

## 3. Viết hợp đồng hủy cho từng lớp

Trước code, viết một bảng quyền sở hữu. Mỗi tài nguyên phải có một nơi dọn cuối cùng; mỗi trạng thái công khai phải có một nơi được phép đổi.

| Thành phần | Nó sở hữu gì? | Khi dừng hoặc hoàn tất |
| --- | --- | --- |
| `waitWithSignal` | Một timer chờ và một listener hủy | Xóa timer, gỡ listener, settle Promise một lần |
| `buildSummary` | Biến đếm/tổng cục bộ của lượt | Không công bố tổng chưa xong; thoát qua lỗi hủy |
| Thời hạn ứng dụng | Một controller và timer hạn | Được dọn sớm sau thành công, lỗi hoặc hủy |
| Bộ phối hợp dự phòng | Listener trên các signal nguồn | Tháo listener khi có nguồn thắng hoặc khi dispose |
| Bộ điều khiển giao diện | Lượt `active`, số lượt, vùng hiển thị | Thu hồi `active` trước khi bỏ lượt cũ; chỉ lượt hiện hành được ghi |
| Vùng giao diện | Controller vòng đời dùng chung cho các lượt trong vùng | Hủy khi đóng; khi mở lại tạo controller vòng đời mới |

Ba công việc thường bị gộp vào chữ “hủy” là:

1. **Thu hồi ý định:** nguồn sở hữu gọi `abort(reason)`.
2. **Dừng tài nguyên:** nơi chờ timer gỡ lịch của mình, hàm đang xử lý không nhận thêm bản ghi.
3. **Bảo vệ màn hình:** lượt không còn quyền sở hữu không ghi tiến độ, lỗi, kết quả hoặc trạng thái nút.

Chỉ làm bước 3 vẫn có thể để công việc thừa chạy. Chỉ làm bước 2 vẫn có thể để continuation đã được đánh thức ghi vào giao diện mới. Hai lớp hỗ trợ nhau nhưng không thay thế nhau.

### Sơ đồ quyết định của một lượt

```mermaid
flowchart TD
  A["Bắt đầu hoặc thay lượt"] --> B["Thu hồi lượt cũ rồi tạo controller và hạn mới"]
  B --> C["Ghép signal người dùng, vòng đời và hạn"]
  C --> D{"Signal đã hủy?"}
  D -->|"Có"| E["Reject đúng reason, không lập phép chờ mới"]
  D -->|"Chưa"| F["Chờ một bản ghi bằng timer có cleanup"]
  F --> G{"Checkpoint sau await còn cho đi tiếp?"}
  G -->|"Không"| E
  G -->|"Có"| H["Cộng vào bản nháp cục bộ"]
  H --> I{"Còn bản ghi?"}
  I -->|"Có"| D
  I -->|"Không"| J{"Lượt còn active và vùng còn mở?"}
  J -->|"Có"| K["Công bố một tổng hoàn chỉnh"]
  J -->|"Không"| L["Bỏ kết quả hoặc lỗi cũ"]
  M["Nguồn hủy phát reason đầu"] --> N["Signal ghép nhận hủy và phép chờ dọn timer"]
  N --> E
  E --> O{"Lượt còn quyền báo trạng thái?"}
  O -->|"Có"| P["Phân biệt hủy dự kiến với lỗi ứng dụng"]
  O -->|"Không"| L
  K --> Q["Finally dọn hạn và listener thuộc lượt"]
  P --> Q
  L --> Q
  Q --> R{"Active vẫn chính là lượt này?"}
  R -->|"Có"| S["Xóa active và khóa nút Hủy"]
  R -->|"Không"| T["Giữ nguyên trạng thái của lượt mới"]
```

Sơ đồ không mô tả thứ tự task/microtask tuyệt đối của trình duyệt. Nó biểu diễn các điều kiện ứng dụng phải giữ khi callback được chọn chạy: nguồn dừng quyết định reason, còn phép kiểm tra owner quyết định có được ghi lên trang hay không.

## 4. Hủy trước khi bắt đầu và hủy trong khi chờ

Một API nhận signal không nên chỉ đăng ký listener rồi hy vọng sự kiện cũ được phát lại. Nếu signal đã hủy, phải xử lý trạng thái đó ngay tại đầu vào. Listener mới không nhận lại một lần hủy đã xảy ra.

Hàm chờ trong lab có các đường kết thúc: signal đã hủy, hết timer, hủy khi đang chờ hoặc lỗi khi thiết lập. Đầu vào đã hủy được reject trước khi tạo tài nguyên; các đường sau khi bắt đầu thiết lập đi qua hàm `finish` có cờ chống settle lại và dọn listener. Dù Promise bản thân đã chống resolve/reject nhiều lần, cờ này vẫn cần để không làm tác dụng phụ cleanup nhiều lần.

Mẫu checkpoint dùng trong lab là `if (signal.aborted) throw signal.reason`. Có thể dùng `signal.throwIfAborted()` khi API đó thuộc mức hỗ trợ đã chọn; ý nghĩa là giữ nguyên lý do, không tự bọc thành một lỗi mới. [WHATWG DOM: throwIfAborted](https://dom.spec.whatwg.org/#dom-abortsignal-throwifaborted) mô tả điểm kiểm tra này.

Hàm cục bộ không tiếp cận được các abort steps nội bộ của nền tảng. Nó dùng listener thông thường với hợp đồng hẹp: signal thật do ứng dụng tạo, không có listener khác cố ý ngăn sự kiện hoặc thay đổi API. Đây không phải lý do để quảng bá một helper ngắn thành lớp thay thế mọi API hủy của trình duyệt.

### Khi timer vừa resolve rồi mới có yêu cầu hủy

Giả sử timer chờ đã resolve, listener đã được gỡ nhưng phần sau `await` chưa chạy. Yêu cầu hủy đến thời điểm này không thể đưa Promise chờ trở lại pending hoặc đổi kết quả đã resolve. Tuy nhiên, `buildSummary` còn có thể thấy signal đã hủy ở checkpoint ngay sau `await`, trước khi cộng bản ghi và trước khi công bố tổng cuối.

Đó là lý do lab kiểm tra ở cả đầu lượt lặp và sau chờ. Đây là thiết kế về điểm commit dữ liệu, không phải nỗ lực “thắng” mọi cuộc đua bằng cách gọi `abort()` thêm lần nữa.

## 5. Lý do hủy là dữ liệu, không chỉ một tên lỗi

`signal.reason` không bắt buộc là một đối tượng `Error`. Nó có thể là giá trị được caller chọn, kể cả `null`. Code kiểu `throw signal.reason || new Error(...)` làm mất những giá trị hợp lệ nhưng falsy. Cũng không nên quyết định mọi lỗi có `name === "AbortError"` đều thuộc nút Hủy của lượt này.

Trong lab, mỗi nguồn có một đối tượng lý do riêng, được giữ lại trong lượt. Phần xử lý phân loại bằng danh tính lý do đã lưu và trạng thái signal. Lỗi không trùng lý do hủy được đưa sang đường lỗi ứng dụng, thay vì bị nuốt im lặng.

| Câu hỏi | Quan sát phù hợp | Kết luận không nên nhảy tới |
| --- | --- | --- |
| Signal đã nhận hủy chưa? | `signal.aborted` | Mọi tài nguyên đều đã được dọn |
| Lời hứa hỏng vì hủy theo hợp đồng này? | Signal đã hủy và giá trị reject bằng reason được truyền | Chỉ cần tên lỗi giống một chuỗi |
| Do người dùng hay hết hạn? | So reason với các đối tượng nguồn do lượt giữ | Mọi `TimeoutError` trong ứng dụng đều từ thời hạn này |
| Kết quả còn được dùng không? | Lượt vẫn là `active` và vùng vẫn mở | Không có lỗi thì được phép ghi bất cứ lúc nào |
| Có được thử lại không? | Tạo controller/lượt mới theo chính sách UI | Tái sử dụng signal đã hủy |

Việc so sánh danh tính có hiệu lực trong cùng luồng dữ liệu lý do mà lab kiểm soát. Nếu một lớp thư viện chủ động chuyển đổi lỗi, hãy đọc hợp đồng của lớp đó, không ép phép so sánh của bài vào mọi thư viện.

## 6. Ghép nguồn dừng: thắng trước không có nghĩa hủy mọi thứ

`AbortSignal.any([a, b, c])` tạo một signal phụ thuộc. Hủy một nguồn làm signal phối hợp nhận hủy; chiều ngược lại không tự hủy các nguồn còn lại. Ví dụ một người dùng bấm Hủy không có nghĩa controller vòng đời của cả vùng phải chết, cũng không có nghĩa thời hạn ở nguồn khác bị xóa.

Nếu các đầu vào đã hủy trước khi gọi `any`, phần tử đã hủy đầu tiên theo thứ tự đầu vào quyết định lý do. Đây là một quy tắc chọn trong trạng thái có sẵn, không phải công cụ truy ngược chính xác nguồn nào đã hủy sớm nhất trong lịch sử. Nếu chưa nguồn nào hủy, nguồn kích hoạt trước sau khi phối hợp được tạo sẽ quyết định. Danh sách rỗng không tạo một tác vụ tự hết hạn. Xem [WHATWG DOM: creating a dependent abort signal](https://dom.spec.whatwg.org/#create-a-dependent-abort-signal).

```js
const a = new AbortController();
const b = new AbortController();
const reasonA = Object.freeze({ source: "A" });
const reasonB = Object.freeze({ source: "B" });

b.abort(reasonB);
a.abort(reasonA);
const combined = AbortSignal.any([a.signal, b.signal]);
console.assert(combined.reason === reasonA);
// Thứ tự mảng đầu vào quyết định vì cả hai đã hủy trước lời gọi any.
```

Signal phối hợp không phải một controller mới được giao cho caller. Đừng thiết kế API bắt caller gọi `combined.abort()`. Nếu cần quyền dừng tại một lớp, lớp đó tạo controller riêng và thêm signal của nó vào danh sách nguồn.

### Kiểm tra khả năng hỗ trợ theo từng API

Có `AbortController` không đồng nghĩa có đủ `reason`, `throwIfAborted`, `any` và `timeout`. Dữ liệu MDN BCD được kiểm tra ngày 17-12-2026 ghi `any` từ Chrome 116, Firefox 124, Safari 17.4; `timeout` từ Firefox 100, Safari 16 và Chrome 124 với lý do `TimeoutError` đúng, trong khi Chrome 103–123 được ghi hỗ trợ một phần về tên lý do. Đây là mốc đối chiếu, không thay kiểm thử trên phiên bản sản phẩm. [MDN Browser Compatibility Data: AbortSignal](https://github.com/mdn/browser-compat-data/blob/main/api/AbortSignal.json).

Lab kiểm tra base API và `reason`; nếu thiếu sẽ khóa nút bắt đầu thay vì làm như Hủy vẫn đáng tin. Nó ưu tiên `any` khi có và cho phép ép đường phối hợp tương thích để tự đối chiếu. Đường tương thích chỉ nhận mảng hữu hạn các signal cùng realm của ứng dụng, có `dispose`, không sửa global, không phải polyfill đầy đủ của chuẩn. Nó không tái hiện cơ chế weak dependency, abort steps, garbage collection hay mọi thứ tự quan sát nội bộ của native `any`.

## 7. Thời hạn tích hợp và thời hạn tự sở hữu

Khi môi trường đáp ứng, `AbortSignal.timeout(ms)` là cách gọn để tạo nguồn dừng vì hết hạn. Với một hàm chờ đã có tên `waitWithSignal` như lab, có thể viết:

```js
async function waitWithNativeDeadline(waitWithSignal) {
  if (typeof AbortSignal.timeout !== "function") {
    throw new Error("Môi trường chưa có AbortSignal.timeout");
  }
  const deadline = AbortSignal.timeout(800);
  return waitWithSignal(200, deadline);
}
```

Đây chỉ là ví dụ ghép API, không gửi dữ liệu ra ngoài. Dù phép chờ hoàn tất sớm, bạn không có handle để `clearTimeout` thời hạn nội bộ của `AbortSignal.timeout`. Nó cũng không phải đồng hồ thời gian thực tuyệt đối: thời gian hoạt động và việc tài liệu bị đình chỉ/bfcache cần được hiểu đúng. [MDN: AbortSignal.timeout](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static) giải thích các giới hạn này.

Lab chọn một controller kèm `setTimeout` do lượt sở hữu, để chắc chắn có đường dọn timer hạn sau thành công hoặc hủy sớm. Helper đó được gọi là **thời hạn của ứng dụng**, không gắn tên “polyfill timeout” và không hứa tương đương mọi ngữ nghĩa của static API. Timer cũng không bảo đảm callback chạy đúng mili giây yêu cầu. Tham khảo [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers).

Nếu yêu cầu nghiệp vụ là “kết quả sau mốc tuyệt đối không được chấp nhận”, cần thêm kiểm tra mốc vào quyết định commit, thay vì chỉ trông chờ callback timer được chọn kịp. Lab không có hạn hợp đồng thương mại hoặc thao tác không thể đảo ngược; nó minh họa một nguồn yêu cầu ngừng mang tính hợp tác.

## 8. Ví dụ hoàn chỉnh: tổng hợp ngoại tuyến với ba nguồn dừng

### Đầu ra nghiệm thu và lựa chọn thiết kế

Đây là một công cụ tổng hợp hữu hạn: đầu vào cố định là các count 2, 4, 3, 5, 1 và 6; đầu ra thành công phải có sáu dòng theo thứ tự dữ liệu và dòng `Tổng số mục: 21`. Không nhận tổng dở dang làm đầu ra. Với nhánh hủy hoặc lỗi, vùng kết quả vẫn không chứa tổng hoàn chỉnh của lượt đó.

Ba lựa chọn cần đọc cùng sản phẩm, không chỉ sao chép helper:

1. **Phân cấp controller:** lượt giữ nguồn người dùng và hạn riêng, vùng giữ nguồn vòng đời. Cách này cho phép Hủy A rồi Bắt đầu B trong cùng vùng mà không giết cả vùng.
2. **Một điểm commit sau kiểm tra:** tổng nằm trong `buildSummary`; `execute` chỉ công bố sau checkpoint và `isCurrent`. Vì vậy kết quả của một lượt bị thay thế không trở thành kết quả của màn hình mới.
3. **Dọn theo nguồn sở hữu:** hạn ứng dụng có handle, bộ ghép tương thích có `dispose`, phép chờ có cleanup riêng. Thành công sớm không cần đợi hạn 4.000 ms mới giải phóng các tài nguyên này.

| Đầu vào / hành động | Đầu ra cần quan sát | Biên cần giữ |
| --- | --- | --- |
| Hạn rộng và chạy hết | Sáu dòng, tổng 21, nút Hủy bị khóa khi xong | Không hứa thời gian hoàn tất chính xác |
| Hủy giữa lượt | Status giải thích hủy; không có tổng cuối | Không tự rollback dữ liệu đã commit từ thao tác khác |
| A đã resolve một phép chờ rồi B thay A | Chỉ B được cập nhật status/kết quả/nút | Cả catch lẫn finally của A đều có guard |
| Đóng rồi mở vùng | Không tiến độ cũ; chưa tự chạy; nguồn vòng đời mới | Không tái sử dụng signal đã hủy |
| Ép bộ ghép tương thích | Cùng hợp đồng đầu ra của ứng dụng | Không coi listener helper là native dependency graph |

### Dữ kiện, cách chạy và phạm vi

Lưu toàn bộ khối dưới thành một tệp HTML UTF-8 và mở trong trình duyệt. Trang có sáu bản ghi, tổng số mục là 21. Mỗi bản ghi đi qua một lần chờ yêu cầu 250 ms. Thời hạn “Rộng” yêu cầu 4.000 ms; “Ngắn” yêu cầu 600 ms. Không kết luận số bản ghi chính xác đã qua từ đồng hồ, vì lịch timer thật có thể bị trễ.

Nút Bắt đầu khi đang chạy sẽ thay lượt cũ. Hủy dừng riêng lượt hiện tại. Đóng vùng hủy vòng đời hiện tại và ẩn phần kết quả; Mở vùng tạo một vòng đời mới. Đặt lại giữ vùng mở, thu hồi lượt đang chạy và xóa kết quả. Bảng trạng thái ở ngoài vùng bị ẩn để vẫn giải thích được việc đóng.

Chỉ tổng hoàn chỉnh được công bố vào kết quả. Tiến độ từng bản ghi là thông tin đang xử lý, không phải kết quả cuối có thể dùng tiếp. Các cấu hình được chụp ở lúc bắt đầu; sửa select hay checkbox trong khi chạy chỉ ảnh hưởng lượt sau.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tổng hợp có hủy theo nguồn</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }
    button, select, input { font: inherit; }
    button, select { padding: .4rem .65rem; margin: .2rem; }
    button:focus-visible, select:focus-visible, input:focus-visible { outline: 3px solid #1836ae; outline-offset: 3px; }
    section { border: 2px solid #47616e; padding: 1rem; margin-top: 1rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f5f6; padding: .75rem; }
    [hidden] { display: none !important; }
  </style>
</head>
<body>
  <h1>Tổng hợp sáu bản ghi hư cấu</h1>
  <p id="help">Hoạt động hoàn toàn ngoại tuyến. Bắt đầu lần nữa sẽ thay lượt đang chạy.</p>
  <button id="open" type="button" disabled>Mở vùng</button>
  <p id="status" role="status">Sẵn sàng. Chưa có lượt nào chạy.</p>
  <section id="panel" aria-label="Vùng tổng hợp" aria-describedby="help">
    <div>
      <label for="budget">Thời hạn ứng dụng:</label>
      <select id="budget">
        <option value="4000">Rộng: yêu cầu 4.000 ms</option>
        <option value="600">Ngắn: yêu cầu 600 ms</option>
      </select>
    </div>
    <div>
      <label><input id="compatible" type="checkbox">Ép phối hợp tương thích của lab</label>
    </div>
    <p>
      <button id="start" type="button">Bắt đầu / thay lượt</button>
      <button id="cancel" type="button" disabled>Hủy lượt</button>
      <button id="reset" type="button">Đặt lại</button>
      <button id="close" type="button">Đóng vùng</button>
    </p>
    <p id="progress">Chưa xử lý bản ghi nào.</p>
    <pre id="result">Chưa có kết quả hoàn chỉnh.</pre>
  </section>
  <script>
    "use strict";
    (() => {
      const $ = (id) => document.getElementById(id);
      const ui = Object.fromEntries(
        ["open", "status", "panel", "budget", "compatible", "start", "cancel", "reset", "close", "progress", "result"]
          .map((id) => [id, $(id)])
      );
      const records = Object.freeze([
        Object.freeze({ title: "DOM", count: 2 }),
        Object.freeze({ title: "Sự kiện", count: 4 }),
        Object.freeze({ title: "Biểu mẫu", count: 3 }),
        Object.freeze({ title: "Lưu cục bộ", count: 5 }),
        Object.freeze({ title: "Thành phần", count: 1 }),
        Object.freeze({ title: "Đo tương tác", count: 6 })
      ]);
      const supported = typeof AbortController === "function"
        && typeof AbortSignal === "function"
        && "reason" in AbortSignal.prototype
        && typeof DOMException === "function";
      let life = supported ? new AbortController() : null;
      let active = null;
      let sequence = 0;
      let regionOpen = true;

      function checkpoint(signal) {
        if (signal.aborted) throw signal.reason;
      }

      // Hợp đồng nội bộ: signal thật cùng realm; delay nguyên từ 0 đến 5000.
      function waitWithSignal(delay, signal) {
        return new Promise((resolve, reject) => {
          if (!Number.isInteger(delay) || delay < 0 || delay > 5000) {
            reject(new RangeError("Khoảng chờ ngoài miền lab"));
            return;
          }
          if (signal.aborted) {
            reject(signal.reason);
            return;
          }
          let done = false;
          let timer = null;
          function cleanup() {
            if (timer !== null) clearTimeout(timer);
            timer = null;
            signal.removeEventListener("abort", onAbort);
          }
          function finish(error, failed) {
            if (done) return;
            done = true;
            cleanup();
            if (failed) reject(error);
            else resolve();
          }
          function onAbort() {
            if (signal.aborted) finish(signal.reason, true);
          }
          try {
            signal.addEventListener("abort", onAbort, { once: true });
            if (signal.aborted) {
              onAbort();
              return;
            }
            timer = setTimeout(() => {
              if (signal.aborted) finish(signal.reason, true);
              else finish(undefined, false);
            }, delay);
          } catch (error) {
            finish(error, true);
          }
        });
      }

      function makeDeadline(delay, reason) {
        if (![600, 4000].includes(delay)) throw new RangeError("Thời hạn không hợp lệ");
        const controller = new AbortController();
        let timer = setTimeout(() => {
          timer = null;
          controller.abort(reason);
        }, delay);
        return {
          signal: controller.signal,
          dispose() {
            if (timer !== null) clearTimeout(timer);
            timer = null;
          }
        };
      }

      function combineSignals(sources, forceCompatible) {
        // Không nhận tùy ý iterable, signal giả hoặc signal từ iframe khác.
        if (!Array.isArray(sources) || sources.length < 1 || sources.length > 3
            || !sources.every((signal) => signal instanceof AbortSignal)) {
          throw new TypeError("Lab cần từ một đến ba signal cùng realm");
        }
        if (!forceCompatible && typeof AbortSignal.any === "function") {
          return { signal: AbortSignal.any(sources), mode: "any gốc", dispose() {} };
        }
        const controller = new AbortController();
        const removers = [];
        let disposed = false;
        function dispose() {
          if (disposed) return;
          disposed = true;
          for (const remove of removers.splice(0)) remove();
        }
        function forward(source) {
          if (disposed || controller.signal.aborted || !source.aborted) return;
          dispose();
          controller.abort(source.reason);
        }
        const already = sources.find((source) => source.aborted);
        if (already) {
          controller.abort(already.reason);
          disposed = true;
        } else {
          try {
            for (const source of new Set(sources)) {
              const listener = () => forward(source);
              source.addEventListener("abort", listener, { once: true });
              removers.push(() => source.removeEventListener("abort", listener));
            }
          } catch (error) {
            dispose();
            throw error;
          }
        }
        return { signal: controller.signal, mode: "phối hợp tương thích", dispose };
      }

      async function buildSummary(signal, onProgress) {
        const rows = [];
        let total = 0;
        for (const record of records) {
          checkpoint(signal);
          await waitWithSignal(250, signal);
          checkpoint(signal);
          total += record.count;
          rows.push(record.title + ": " + record.count);
          onProgress(rows.length);
        }
        checkpoint(signal);
        return { total, rows };
      }

      function isCurrent(run) {
        return regionOpen && active === run && life === run.life;
      }

      function revoke(reason, message) {
        const old = active;
        active = null; // Thu hồi quyền ghi trước khi phát abort.
        ui.cancel.disabled = true;
        if (old) {
          old.user.abort(reason);
          old.dispose();
        }
        if (message) ui.status.textContent = message;
      }

      function start() {
        if (!supported || !regionOpen || life.signal.aborted) return;
        const delay = Number(ui.budget.value);
        const forceCompatible = ui.compatible.checked;
        if (![600, 4000].includes(delay)) {
          ui.status.textContent = "Chọn lại thời hạn hợp lệ rồi bắt đầu.";
          return;
        }
        revoke(new DOMException("Lượt khác thay thế", "AbortError"));
        const user = new AbortController();
        const reasons = {
          user: new DOMException("Người dùng hủy lượt", "AbortError"),
          timeout: new DOMException("Hết thời hạn ứng dụng", "TimeoutError")
        };
        let deadline = null;
        let combined = null;
        try {
          deadline = makeDeadline(delay, reasons.timeout);
          combined = combineSignals([user.signal, life.signal, deadline.signal], forceCompatible);
        } catch (error) {
          if (deadline) deadline.dispose();
          ui.status.textContent = "Không thiết lập được lượt. Chưa có kết quả mới.";
          return;
        }
        let disposed = false;
        const run = {
          id: ++sequence,
          user, reasons, signal: combined.signal, life,
          dispose() {
            if (disposed) return;
            disposed = true;
            deadline.dispose();
            combined.dispose();
          }
        };
        active = run;
        ui.cancel.disabled = false;
        ui.progress.textContent = "Đã xử lý 0/6 bản ghi; chưa có tổng cuối.";
        ui.result.textContent = "Chưa có kết quả hoàn chỉnh.";
        ui.status.textContent = "Lượt " + run.id + " đang chạy bằng " + combined.mode + ".";
        void execute(run);
      }

      async function execute(run) {
        try {
          const summary = await buildSummary(run.signal, (count) => {
            if (!isCurrent(run) || run.signal.aborted) return;
            ui.progress.textContent = "Đã xử lý " + count + "/6 bản ghi; chưa có tổng cuối.";
          });
          checkpoint(run.signal);
          if (!isCurrent(run)) return;
          ui.result.textContent = summary.rows.join("\n") + "\nTổng số mục: " + summary.total;
          ui.status.textContent = "Lượt " + run.id + " hoàn tất: 6 bản ghi, tổng 21 mục.";
        } catch (error) {
          if (!isCurrent(run)) return;
          if (run.signal.aborted && error === run.signal.reason) {
            const label = error === run.reasons.user ? "người dùng hủy"
              : error === run.reasons.timeout ? "hết thời hạn ứng dụng" : "nguồn vòng đời dừng";
            ui.status.textContent = "Lượt " + run.id + " dừng: " + label + ". Không có tổng cuối.";
          } else {
            ui.status.textContent = "Lượt " + run.id + " gặp lỗi xử lý. Không có tổng cuối.";
          }
        } finally {
          run.dispose();
          if (active === run) {
            active = null;
            ui.cancel.disabled = true;
          }
        }
      }

      function closeRegion(moveFocus) {
        if (!supported || !regionOpen) return;
        const old = active;
        active = null;
        regionOpen = false;
        // Vòng đời hủy trước; không đổi reason của lượt thành user-cancel.
        life.abort(new DOMException("Vùng giao diện đã đóng", "AbortError"));
        if (old) old.dispose();
        ui.cancel.disabled = true;
        ui.open.disabled = false;
        if (moveFocus) ui.open.focus();
        ui.panel.hidden = true;
        ui.status.textContent = "Vùng đã đóng; công việc cũ không còn quyền ghi. Có thể mở vùng mới.";
      }

      ui.start.addEventListener("click", start);
      ui.cancel.addEventListener("click", () => {
        if (active) active.user.abort(active.reasons.user);
      });
      ui.reset.addEventListener("click", () => {
        if (!supported || !regionOpen) return;
        revoke(new DOMException("Đặt lại", "AbortError"), "Đã đặt lại; không có lượt đang chạy.");
        ui.progress.textContent = "Chưa xử lý bản ghi nào.";
        ui.result.textContent = "Chưa có kết quả hoàn chỉnh.";
      });
      ui.close.addEventListener("click", () => closeRegion(true));
      ui.open.addEventListener("click", () => {
        if (!supported || regionOpen) return;
        life = new AbortController();
        regionOpen = true;
        ui.panel.hidden = false;
        ui.open.disabled = true;
        ui.progress.textContent = "Chưa xử lý bản ghi nào.";
        ui.result.textContent = "Chưa có kết quả hoàn chỉnh.";
        ui.status.textContent = "Đã mở một vòng đời mới. Bấm Bắt đầu khi sẵn sàng.";
        ui.start.focus();
      });
      window.addEventListener("pagehide", () => closeRegion(false));
      if (!supported) {
        ui.start.disabled = true;
        ui.cancel.disabled = true;
        ui.reset.disabled = true;
        ui.close.disabled = true;
        ui.status.textContent = "Thiếu AbortController/AbortSignal.reason hoặc DOMException. Lab không khởi chạy.";
      }
    })();
  </script>
</body>
</html>
```

## 9. Đọc ví dụ theo các điểm sở hữu

### Vì sao dùng ba nguồn nhưng chỉ một trạng thái lượt?

`user` là quyền dừng của một lần chạy. `life` là quyền dừng của vùng đang mở và được dùng lại qua nhiều lần chạy trong vùng. `deadline` là quyền dừng do chính lượt tạo. `combined.signal` thống nhất ba yêu cầu này cho `buildSummary`; nó không phải nơi lưu toàn bộ trạng thái giao diện.

Một lượt thành công không hủy `life`, vì vùng vẫn còn sử dụng được. Một lượt hết hạn cũng không hủy controller người dùng của lượt mới. Đóng vùng là quyết định rộng hơn: vòng đời đó kết thúc và không được tái sử dụng lúc mở lại.

### Vì sao revoke đặt active thành null trước abort?

Đây là trình tự thu hồi quyền. Sau khi `active = null`, bất kỳ continuation nào đã sẵn sàng cũng không còn được coi mình là lượt hiện hành. Việc hủy tiếp theo giúp dừng timer chờ; nó không được dùng làm bằng chứng duy nhất để cấm ghi.

`finally` vẫn chạy cho lượt cũ và gọi `run.dispose()`, nhưng chỉ được đổi nút Hủy nếu `active === run`. Không có câu `active = null` vô điều kiện ở cuối, vì A kết thúc muộn không được xóa chủ sở hữu B.

### Vì sao dispose không abort tất cả nguồn?

Cleanup sau thành công chỉ dọn những thứ lượt sở hữu: thời hạn ứng dụng và listener phối hợp dự phòng. Không có lý do biến một kết quả thành công thành thông điệp hủy cho các quan sát khác của `life`.

`dispose` của bộ phối hợp tương thích là thao tác ngừng theo dõi nguồn. Nó không chuyển signal kết quả sang đã hủy. Vì vậy chỉ được dispose khi caller đã xong hoặc đã chủ động thu hồi lượt; không dùng nó thay Hủy trong lúc `buildSummary` vẫn đang chờ.

### Vì sao onProgress không phải nơi công bố tổng?

Một bản ghi có thể đã được cộng vào biến cục bộ rồi nguồn khác yêu cầu hủy. Bài học giữ tổng đó ở phạm vi lượt; giao diện chỉ biết “đã xử lý mấy bản ghi”. Khi một lượt chết, không có tổng dở dang bị hiểu thành bản tổng kết hoàn tất.

Việc công bố kết quả duy nhất nằm sau `await buildSummary`, checkpoint và kiểm tra `isCurrent`. Không có khoảng chờ thêm giữa kiểm tra quyền và ghi kết quả trong luồng JavaScript bình thường của lab. Nếu sau này chèn một `await` vào giữa, cần kiểm tra lại quyền sau điểm chờ mới.

### Vì sao dữ liệu và thời hạn đều hữu hạn?

Lab có tối đa sáu lần chờ ngắn, không tự chạy lại, không polling và không phụ thuộc mạng. Trọng tâm là quan hệ hủy/dọn/commit, không phải cố làm máy chậm để nút Hủy có dịp xuất hiện. Bản ứng dụng thực cũng nên đặt giới hạn đầu vào và lượng công việc mỗi đoạn trước khi nói đến trải nghiệm hủy.

## 10. Các nhánh biên cần tự đối chiếu

| Tình huống | Hành vi phải kiểm tra | Không được suy diễn |
| --- | --- | --- |
| Hủy trước khi hàm chờ nhận signal | Promise reject với đúng reason, không lập timer | Listener sẽ nhận lại sự kiện cũ |
| Bấm Hủy khi đang chờ | Timer chờ được dọn, lượt không công bố tổng | Tất cả callback bất kỳ trong trang đã ngừng |
| Hủy sau khi chờ resolve, trước continuation | Checkpoint sau await không cộng tiếp | Promise chờ phải đổi từ fulfilled sang rejected |
| Bắt đầu B ngay sau A | A bị thu hồi, A không sửa trạng thái của B | Chỉ clear timer là đủ |
| Chọn hạn ngắn | Có thể dừng vì hạn; không có tổng cuối nếu bị hủy | Phải luôn dừng chính xác ở bản ghi thứ hai |
| Sửa hạn khi đang chạy | Lượt cũ dùng snapshot ban đầu | Cấu hình mới phải đổi timer đang chạy |
| Đóng rồi mở | Vùng mới dùng controller mới | Signal đã hủy có thể “reset” |
| Hủy người dùng rồi hết hạn | Reason đầu của signal kết hợp không đổi | Lý do thứ hai phải ghi đè để “chính xác hơn” |
| Thành công rồi bấm Hủy | Nút Hủy đã vô hiệu hóa; tổng đã công bố vẫn là kết quả hoàn tất | Abort sẽ tự rollback kết quả |
| Dùng phối hợp tương thích | Hành vi ứng dụng giữ hợp đồng và listener được gỡ | Đã chứng minh bằng native any ở mọi chi tiết |
| Môi trường thiếu base API | Không khởi chạy; trạng thái giải thích được | Chạy như bình thường rồi ẩn nút Hủy |
| Trang đi vào bfcache rồi trở lại | Vùng vẫn đóng; người dùng mở vòng đời mới | pagehide luôn là tháo vĩnh viễn khỏi bộ nhớ |

Trong bài, “lý do đầu” là kết quả signal ghi nhận, không phải bảng thống kê nguồn theo thời gian thực. Nếu muốn chẩn đoán nhiều nguồn, lưu dấu riêng tại nơi phát nguồn; đừng sửa reason đã ổn định.

## 11. Từ phòng thực hành tới ứng dụng lớn hơn

### Chuyển màn hình, tìm kiếm và kết quả đến muộn

Trong giao diện tìm kiếm hoặc xem trước, tín hiệu vòng đời có thể đến từ component bị tháo, truy vấn thay đổi hoặc người dùng chuyển màn hình. Chuyển một controller vào service nhận controller thay vì signal dễ làm service có quyền hủy cả một phạm vi nó không sở hữu. Hãy truyền đúng quyền tối thiểu: service nhận signal và trả kết quả; nơi điều phối giữ controller và quyền commit.

Một client ngừng chờ không chứng minh phía khác đã rollback. Nếu một thao tác ngoài trình duyệt đã hoàn tất, AbortSignal không phải giao thức đảo ngược. Cần cơ chế nghiệp vụ riêng cho việc thử lại, chống lặp hoặc bù trừ. Bài này không triển khai thao tác bên ngoài nên không có cam kết rollback nào để dựa vào.

### Tài nguyên không hỗ trợ signal

Nếu thư viện không nhận signal, có hai câu hỏi tách biệt: có API dừng thật không, và có còn được dùng kết quả không? Gọi API dừng của thư viện khi có; luôn kiểm tra ownership tại nơi nhận kết quả. Nếu không thể dừng thật, nói rõ giới hạn và không quảng bá “đã hủy toàn bộ” khi mới chỉ bỏ kết quả.

Không nên dùng `Promise.race` với một Promise hủy rồi coi công việc còn lại đã biến mất. Race chỉ chọn kết quả quan sát trước; phần tạo dữ liệu có thể vẫn tiếp tục nếu không được dừng riêng. Khi đã tách được tài nguyên và điểm commit như bảng đầu bài, vấn đề này trở nên nhìn thấy được.

### Nhiều con chung một cha

Có thể cấp signal vòng đời chung cho nhiều tác vụ con và controller riêng cho từng con. Hủy một con chỉ tác động đến signal riêng của nó; hủy cha tác động tới mọi con đang nhận cha. Tránh ghi đè một biến `controller` toàn cục cho cả việc nạp ảnh, tổng hợp và lưu biểu mẫu không liên quan.

Khi cha kết thúc thành công, không tự suy rằng mọi con đã xong chỉ vì signal cha chưa hủy. Signal diễn đạt yêu cầu dừng, không phải bộ đếm tiến độ hoặc Promise hoàn tất. Gộp kết quả và hủy là hai hợp đồng khác nhau.

### Quan sát lỗi mà không giấu lỗi thật

Một lần hủy dự kiến thường không cần hiện thông báo đỏ dài. Nhưng lỗi thiết lập listener, lỗi dữ liệu hoặc ngoại lệ trong `onProgress` không nên bị nuốt cùng mọi thứ. Giữ đường báo lỗi ứng dụng riêng và dùng dữ kiện có kiểm soát khi ghi chẩn đoán. Không in tùy ý toàn bộ `reason` hoặc `error` từ thư viện vào HTML.

Lab dùng `textContent`, không diễn giải chuỗi dữ liệu thành markup. Đây cũng là cách giữ việc trình bày lỗi độc lập với cấu trúc trang. Người dùng luôn có thông báo ngắn, còn việc ghi chẩn đoán chi tiết cần chính sách riêng của sản phẩm.

## 12. Kiểm thử theo từng lớp bằng chứng

Các kiểm tra dưới đây là kế hoạch để chạy trên môi trường mục tiêu. Không coi mô phỏng timer hoặc signal trong test harness là đã thử native event loop, timer thật, bfcache, thao tác bàn phím hay trình đọc màn hình.

**Lớp logic hàm:** Cấp signal đã hủy với một đối tượng reason riêng; xác minh giá trị reject giữ danh tính và không tạo timer. Cho timer hoàn tất rồi hủy trước bước sau await; xác minh checkpoint. Với bộ phối hợp tương thích, kiểm tra nguồn đầu vào đã hủy theo thứ tự mảng, signal trùng lặp, dispose nhiều lần và nguồn khác hủy sau khi đã có nguồn thắng.

**Lớp điều khiển giao diện:** Dùng timer điều khiển được để bấm Start A, Start B, rồi giải phóng continuation của A. Xác minh kết quả/status/nút thuộc B không đổi. Cho nhánh lỗi và finally của A chạy sau khi B đang hoạt động. Đóng vùng, giải phóng callback cũ rồi mở lại; không được thấy dòng tiến độ cũ quay lại.

**Lớp trình duyệt thật:** Mở trang trong các phiên bản cần hỗ trợ, ghi đường native hay tương thích và từng bước bấm. Chạy hạn ngắn, hạn rộng, Hủy, thay lượt, Đặt lại, đóng/mở. Kiểm tra Console không có unhandled rejection; không yêu cầu timer chạy đúng từng mili giây. Dùng lịch sử quay lại để quan sát chính sách vùng đóng sau pagehide, thay vì phỏng đoán vòng đời.

**Lớp bàn phím và công nghệ hỗ trợ:** Đi Tab tới các nút/select/checkbox, kích hoạt bằng bàn phím và theo dõi vị trí focus khi đóng/mở vùng. Vùng status phải truyền được ý nghĩa thay đổi, không chỉ đổi màu. Tiến độ 0/6 không được đọc như tổng kết 21. Kiểm thử thông báo thực tế với tổ hợp trình duyệt/công nghệ hỗ trợ cần hỗ trợ; kiểm tra có `role="status"` trong DOM chưa phải bằng chứng âm thanh đã được phát.

Một bảng ghi kết quả nên có: phiên bản trang, trình duyệt/hệ điều hành, đường phối hợp, trạng thái ban đầu, hành động, đầu ra mong đợi, quan sát thật và phần chưa chạy. Không dùng một chữ PASS chung cho cả cấu trúc code lẫn trải nghiệm người dùng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Dùng lại controller đã hủy cho lần thử mới | Lượt mới hủy ngay từ đầu | Tạo controller theo từng lượt hoặc vòng đời mới |
| Chỉ thêm listener, không kiểm tra aborted | Bỏ lỡ nguồn đã hủy trước lời gọi | Kiểm tra trạng thái đầu vào trước khi lập tài nguyên |
| Dùng phép OR để đặt lý do mặc định | Làm mất null/false/0 hợp lệ | Giữ reason nguyên vẹn; hợp đồng hóa kiểu lý do nếu cần |
| Chỉ so tên AbortError | Nuốt nhầm lỗi không thuộc yêu cầu hủy này | Kết hợp trạng thái signal và giá trị reason đã biết |
| Promise reject nhưng timer không dọn | Công việc thừa và callback khó theo dõi | Có cleanup chung cho success/abort/error |
| Listener once nhưng không tháo khi thành công | Listener còn sống tới một lần hủy sau | Gỡ listener ngay khi hoạt động đã hoàn tất |
| Dùng any rồi hứa các nguồn khác bị hủy | Vòng đời/thời hạn khác vẫn còn | Dọn tài nguyên do lượt sở hữu; không hủy cha tùy tiện |
| finally cũ luôn đặt active thành null | Xóa lượt mới đang chạy | Chỉ sửa trạng thái chung nếu còn sở hữu lượt |
| Race với timeout mà không dừng nguồn tạo dữ liệu | Chỉ ngừng chờ, không ngừng việc | Kết nối nguồn với signal hoặc API dừng thật |
| Dispose bộ phối hợp khi tác vụ vẫn chờ | Nguồn hủy sau không còn được nghe | Chỉ dispose khi hoàn tất hoặc đã thu hồi/dừng tác vụ |
| Hiển thị tổng đang cộng như tổng cuối | Người dùng dùng dữ liệu dở dang | Giữ bản nháp cục bộ, commit một kết quả hoàn chỉnh |
| Ghi “đã test trên trình duyệt” từ mock | Bỏ sót lịch thật, focus, bfcache và AT | Tách báo cáo mô phỏng và quan sát native |

Điểm đáng lưu ý: mẫu listener trong bài không phải hệ thống chịu được việc một thành phần khác cố ý phá sự kiện trên signal. Mục tiêu của nó là mã ứng dụng hợp tác với nhau; khi tích hợp API nền tảng hoặc thư viện, hợp đồng của API đó vẫn là nguồn quyết định.

## Bài thực hành

Làm từng nhiệm vụ trên bản sao độc lập của lab, chỉ dùng dữ liệu hư cấu. Đầu ra của bài 1–3 có thể kiểm tra trong harness với timer kiểm soát được; kết quả đó phải ghi là kiểm tra logic, không phải bằng chứng lịch, focus hoặc bfcache của trình duyệt.

### Bài 1: Nhận signal đã hủy

Tách đúng helper `waitWithSignal` của lab. Tạo controller, hủy bằng `null`, rồi gọi helper với delay 250. Đầu ra yêu cầu: reject đúng `null`, số timer mới bằng 0, số listener còn giữ bằng 0. Lặp với `false`, `0` và một đối tượng có danh tính riêng; không chuyển reason thành Error chỉ để in đẹp.

### Bài 2: Hai nguồn đã hủy

Tạo A/B và hai reason khác đối tượng, hủy B trước rồi A, sau đó ghép `[A, B]` và `[B, A]`. Đầu ra gồm bảng kết quả cho cả đường native nếu có và đường tương thích. Bổ sung một ca ghép hai nguồn chưa hủy, sau đó hủy B rồi A; ghi rõ mỗi kết quả đến từ trạng thái đầu vào hay từ sự kiện sau ghép.

### Bài 3: Dừng muộn mà không ghi muộn

Trong harness của lab, bấm Start A, cho timer 250 của A resolve nhưng chưa thoát lượt JavaScript hiện tại, rồi gọi Start B. Sau khi nhường cho continuation, giữ B chưa hoàn tất. Đầu ra cần chụp: progress/status/result/nút Hủy của B không đổi vì A, và B vẫn có thể hoàn tất tổng 21. Kiểm tra cả nhánh lỗi và finally cũ, không chỉ đầu ra success.

### Bài 4: Thêm nguồn dừng thuộc lượt

Thêm nút `Dừng bởi quy tắc cục bộ` cho một lượt, không kết thúc vòng đời vùng. Đầu ra là bản mở rộng có reason riêng, controller mới theo từng lượt, nút khóa khi chưa chạy/đã xong và status phân biệt quy tắc với người dùng. Cần cập nhật có chủ đích giới hạn ba nguồn của bộ ghép tương thích thành bốn. Thử trước chạy, trong chạy, sau thành công, thay A bằng B và đóng/mở vùng.

### Bài 5: Chọn loại thời hạn

Lập hai bảng hợp đồng cho phép chờ 200 ms: một dùng `AbortSignal.timeout(800)`, một dùng controller + timer thuộc lượt. Mỗi bảng phải trả lời: ai sở hữu nguồn hạn, có dọn nguồn hạn sớm được không, ai gỡ listener của phép chờ, reason nào thắng khi người dùng hủy trước và liệu có bảo đảm mốc tuyệt đối không. Kết thúc bằng lựa chọn cho yêu cầu “giải phóng timer hạn ngay khi hoàn tất”.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Helper kiểm tra `aborted` trước `addEventListener` và `setTimeout`, nên cả hai số đếm đăng ký đều là 0. Khi bắt giá trị reject, so bằng `Object.is(error, reason)` trong test để không bỏ sót các giá trị đặc biệt; với các đầu vào đã cho, kết quả phải là true. Nếu không đi vào catch thì bài kiểm tra phải thất bại, không được để một assert chỉ nằm trong catch rồi mặc nhiên coi là đạt.

Đoạn kiểm tra logic sau nhận helper đã tách và môi trường timer của harness; nó không dùng một khoảng ngủ ngoài thật để đoán:

```js
async function checkPreaborted(waitWithSignal) {
  for (const reason of [null, false, 0, Object.freeze({ kind: "fixture" })]) {
    const controller = new AbortController();
    controller.abort(reason);
    let rejected = false;
    try {
      await waitWithSignal(250, controller.signal);
    } catch (error) {
      rejected = true;
      if (!Object.is(error, reason)) throw new Error("Đổi mất reason");
    }
    if (!rejected) throw new Error("Phải reject đầu vào đã hủy");
  }
}
```

Số timer/listener phải được kiểm tra bằng bộ đếm của harness quanh helper, không suy từ việc catch đã chạy. Lý do `null` hay `false` vẫn là dữ liệu hợp lệ; thêm phép OR sẽ phá hợp đồng đó.

### Đáp án bài 2

| Ca | Native any nếu có | Bộ ghép tương thích | Vì sao |
| --- | --- | --- | --- |
| B hủy rồi A; ghép [A, B] | reasonA | reasonA | A là nguồn đã hủy đầu tiên trong danh sách đầu vào |
| B hủy rồi A; ghép [B, A] | reasonB | reasonB | B đứng trước trong lần ghép này |
| Ghép khi cả hai chưa hủy, rồi B hủy | reasonB | reasonB | B là nguồn được nhận hủy trước sau khi ghép |
| Sau ca trên, A hủy tiếp | Vẫn reasonB | Vẫn reasonB | Signal kết quả không ghi đè reason đã chốt |

Không gộp hai đường vào một tên chế độ nếu môi trường thiếu native `any`: đánh dấu native chưa chạy. Sau mỗi ca gọi `dispose` của bộ ghép tương thích; với nguồn đã hủy từ đầu không có listener mới, còn với nguồn thắng sau ghép thì listener trên các nguồn đã được tháo. Chỉ signal kết quả hủy, không có phép hủy ngược controller A/B.

### Đáp án bài 3

Trình tự harness có chủ đích là: callback timer A chạy và resolve → vẫn ở cùng lượt gọi, Start B thu hồi `active` của A và abort A → sau đó mới cho continuation Promise chạy. Checkpoint ngay sau await của A ném reason trước khi A cộng bản ghi kế tiếp. Catch A thấy `isCurrent(A)` false nên không báo lỗi; finally A vẫn dọn tài nguyên riêng nhưng không khóa nút của B vì `active !== A`.

Cần chụp các giá trị của B ngay sau Start B rồi so sau khi xả continuation A. Đừng dùng `setTimeout(..., 1)` bên ngoài để giả định một thứ tự đủ chính xác. Kiểm tra tương tự với một lỗi xử lý cũ đã được đưa vào hàng continuation để chứng minh guard trong catch, không chỉ việc abort làm phép chờ reject. Khi kết thúc sáu timer của B theo harness, chỉ B được công bố tổng 21 và khóa nút Hủy. Đây là thử chính sách owner trong lịch kiểm soát, không phải đo lịch browser.

### Đáp án bài 4

Một cách mở rộng không thay đổi demo gốc là sửa bản sao theo các điểm có vị trí xác định:

- Trong hàng nút của panel, thêm `<button id="rule" type="button" disabled>Dừng bởi quy tắc cục bộ</button>`; thêm `"rule"` vào danh sách tạo `ui`.
- Ở đầu `combineSignals`, đổi cả giới hạn 3, chú thích và câu lỗi thành tối đa 4 nguồn cùng realm; không bỏ kiểm tra array/instanceof.
- Trong `start`, sau `const user = new AbortController()`, tạo `const rule = new AbortController()`; thêm `rule: new DOMException("Quy tắc cục bộ dừng lượt", "AbortError")` vào `reasons`. Ghép đúng `[user.signal, rule.signal, life.signal, deadline.signal]` và thêm controller `rule` vào object `run`.
- Ngay sau `active = run`, mở `ui.rule.disabled = false`. Ở `revoke`, `closeRegion`, nhánh môi trường không hỗ trợ và bên trong `if (active === run)` của finally, đặt `ui.rule.disabled = true`. Không khóa vô điều kiện từ finally cũ.
- Chèn nhánh so `error === run.reasons.rule` vào biểu thức label trước nhánh vòng đời, để hiện `"quy tắc cục bộ"`.
- Đăng ký handler một lần ở phần wiring, không đăng ký lại mỗi Start:

```js
ui.rule.addEventListener("click", () => {
  const run = active;
  if (run && isCurrent(run) && !run.signal.aborted) {
    run.rule.abort(run.reasons.rule);
  }
});
```

Nút chỉ phát lệnh lên controller của lượt đang sở hữu, không gọi `life.abort`. Đường execute hiện có nhận signal ghép, dọn hạn/listener và không công bố tổng; không cần một đường cleanup song song. Một click bổ sung sau khi đã có nguồn thắng không đổi reason. Nếu B thay A, controller rule của B là đối tượng mới; finally A không được khóa nút của B. Đóng vùng vẫn dùng nguồn life; mở vùng chưa có lượt nên nút rule tiếp tục khóa cho đến Start mới.

Đây là tập thay đổi đầy đủ cho bản sao với cấu trúc đã nêu, không phải snippet có thể dán vào trang ngoài IIFE rồi trông chờ truy cập được các biến private. Cần chạy cả đường native và ép tương thích, đồng thời kiểm tra giới hạn 4 thật sự được áp dụng.

### Đáp án bài 5

| Quyết định | Static timeout | Hạn ứng dụng |
| --- | --- | --- |
| Tạo nguồn | `AbortSignal.timeout(800)` | Controller và timer do lượt tạo |
| Dọn nguồn hạn khi chờ xong sớm | Không có public handle để hủy timeout nội bộ | `dispose` gọi clearTimeout với handle còn giữ |
| Listener của phép chờ 200 | Helper gỡ khi success/abort/error | Cũng helper đó gỡ; khác nguồn không đổi chủ cleanup |
| Người dùng hủy trước | Signal ghép giữ reason người dùng; timeout nguồn không vì thế bị hủy | Reason người dùng thắng; finally dọn timer hạn |
| Trễ hoặc đình chỉ tài liệu | Không đồng nhất active time với mốc tuyệt đối | Timer cũng không là deadline thời gian thực tuyệt đối |
| Mốc cuối không chấp nhận kết quả muộn | Thêm kiểm tra tại commit nếu hợp đồng cần | Cũng cần chính sách commit theo mốc, không chỉ timer |

Chọn hạn ứng dụng cho yêu cầu giải phóng timer hạn ngay khi hoàn tất. Hãy kiểm tra điều kiện `timer !== null`, không lấy signal làm handle. Dù timer hạn đã dọn, phép chờ vẫn phải dọn listener riêng và lượt vẫn cần owner guard; “dọn thời hạn” không thay hai hợp đồng còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hàm thực hiện chỉ nên nhận signal, không nhận controller của vùng?
2. Signal đã hủy có phát lại sự kiện abort cho listener vừa đăng ký không? Helper phải làm gì?
3. Promise chờ đã fulfilled rồi signal mới hủy thì điều gì còn có thể bị ngăn?
4. Vì sao `combined.dispose()` và gọi abort không phải cùng một hành động?
5. Lượt A bị thay bằng B; tại sao dọn A vẫn cần chạy nhưng finally A không được đổi nút của B?
6. Một lần chạy được sáu bản ghi trong test với timer giả có chứng minh lịch timer, bfcache và thông báo AT trên trình duyệt không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Signal truyền quyền quan sát yêu cầu dừng; controller giữ quyền phát lệnh. Giao controller cha cho hàm con làm nó có thể hủy cả vùng ngoài phạm vi sở hữu. Hàm trả kết quả và tuân signal; bộ điều phối quyết định có commit hay không.
2. Không. Trước khi lập timer/listener, helper phải kiểm tra `aborted` và reject đúng reason nếu đã hủy. Listener chỉ dành cho chuyển trạng thái sau đó; trạng thái đầu vào không thể thay bằng chờ một sự kiện cũ.
3. Không đổi được trạng thái Promise đã fulfilled. Checkpoint sau await vẫn có thể ngăn cộng dữ liệu hoặc công bố kết quả chưa commit; ownership guard có thể bỏ toàn bộ continuation đã cũ. Kết quả đã commit không tự rollback.
4. Trong đường tương thích, dispose tháo listener và ngừng theo dõi nguồn; nó không phát reason và không reject phép chờ. Gọi dispose quá sớm có thể làm tác vụ mất đường nghe hủy. Native any cũng không có public dispose tương đương; no-op của wrapper không phải API chuẩn mới.
5. A vẫn sở hữu hạn/listener của nó, nên phải dọn để không giữ tài nguyên thừa. Nhưng trạng thái chung đã thuộc B; điều kiện `active === run` tách cleanup riêng khỏi thay đổi shared UI. Dọn tài nguyên không cấp lại quyền ghi.
6. Không. Test chứng minh những nhánh controller và các bất biến của harness đã được đối chiếu. Lịch native, focus, bfcache và AT cần những lượt thử riêng có môi trường và quan sát thực; để trống hoặc ghi chưa chạy thay vì gộp vào một chữ PASS.

</details>

## Checklist trước khi xuất bản

- [ ] Controller của lượt và controller vòng đời có chủ sở hữu khác nhau, hàm xử lý chỉ nhận signal.
- [ ] Mỗi lượt mới nhận controller mới; đóng/mở vùng không tái sử dụng signal đã hủy.
- [ ] Signal đã hủy được kiểm tra trước khi tạo tài nguyên; reject giữ nguyên reason, kể cả null/false/0.
- [ ] Phép chờ dọn timer và listener trên cả success, abort và lỗi thiết lập; cleanup không làm hai lần.
- [ ] Đầu vào đã hủy của bộ ghép được chọn theo thứ tự danh sách; nguồn thắng sau ghép không bị ghi đè.
- [ ] Hủy kết quả ghép không bị mô tả thành hủy ngược tất cả nguồn hoặc rollback kết quả đã commit.
- [ ] Hạn ứng dụng có handle riêng và dispose ở mọi đường kết thúc; không clearTimeout một signal.
- [ ] Sau mỗi await trước tác dụng phụ có checkpoint/owner guard phù hợp; catch và finally cũ không ghi UI mới.
- [ ] Bộ phối hợp tương thích công bố phạm vi cùng realm/giới hạn nguồn; không nhận danh là polyfill đầy đủ.
- [ ] Các ca success/hủy/thay lượt/hạn/đóng-mở/thiếu API có đầu vào và đầu ra đối chiếu được.
- [ ] Kết quả giả lập, Node, lịch trình duyệt, bàn phím và AT được ghi riêng; chưa chạy không ghi PASS.
- [ ] Nội dung tổng hợp và lỗi dùng textContent, không có mạng/lưu trữ, và focus đóng/mở được thử trên môi trường mục tiêu.

## 13. Điều cần giữ lại

Một thiết kế hủy tốt có giới hạn rõ: nguồn nào được phát ý định, nơi nào thật sự dừng tài nguyên, lý do nào được giữ và ai còn quyền dùng kết quả. Controller mới biểu diễn một lượt mới; signal đã hủy không phải đồ vật cần “reset”.

Kết hợp signal giúp tái sử dụng cùng một đường dừng, nhưng không tự dọn timer ở nguồn khác, không thu hồi kết quả đã commit và không thay thế guard cho callback cũ. Khi bạn có thể chỉ ra các đường success, abort, error và supersede trong cùng một bảng sở hữu, nút Hủy mới trở thành một phần đáng tin của giao diện.

## Tài liệu tham khảo

- [WHATWG DOM — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): định nghĩa controller, signal, reason và trạng thái hủy.
- [WHATWG DOM — Creating a dependent abort signal](https://dom.spec.whatwg.org/#create-a-dependent-abort-signal): quy tắc ghép nguồn, đặc biệt đầu vào đã hủy.
- [WHATWG DOM — Using AbortController and AbortSignal objects in APIs](https://dom.spec.whatwg.org/#abortcontroller-api-integration): hợp đồng nhận signal và reject lý do hủy cho hoạt động trả Promise.
- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): thiết lập, dọn và giới hạn lịch timer, không bảo đảm đúng thời điểm tuyệt đối.
- [MDN — AbortSignal.any](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/any_static), [AbortSignal.timeout](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static) và [Browser Compatibility Data](https://github.com/mdn/browser-compat-data/blob/main/api/AbortSignal.json): tra API và kiểm tra mức hỗ trợ của môi trường mục tiêu, không thay quan sát thực tế.
