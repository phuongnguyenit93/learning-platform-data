# Điều hướng bằng chuột, bàn phím, tay cầm và cảm ứng

> **Trọng tâm bài học:** Tổ chức chuột, bàn phím, tay cầm và cảm ứng thành những cách thao tác có thể dự đoán được, thay vì chỉ nối thêm callback cho từng thiết bị.
> **Nguyên tắc cốt lõi:** Một phạm vi UI có một nguồn focus đáng tin cậy; chỉ một thao tác còn hợp lệ được phép phát ý định, còn việc thực thi và phản hồi phải được ứng dụng kiểm tra riêng.

## Mục tiêu học tập

1. Phân biệt focus, hover, lựa chọn đã lưu, trạng thái nhấn và pointer capture bằng một tình huống cụ thể.
2. Thiết kế thứ tự Tab và cạnh điều hướng bốn hướng sao cho chức năng cần thiết đều tới được mà không cần chuột.
3. Đặt focus ban đầu, giữ nó ở modal hiện tại và khôi phục hợp lý khi modal đóng.
4. Chuẩn hóa đầu vào thành lệnh, dùng cạnh nhấn cho xác nhận và lịch lặp theo thời gian cho trục tay cầm.
5. Hủy một lần chạm khi người chơi kéo, pointer bị hủy, khả dụng thay đổi hoặc giao diện chuyển phạm vi.
6. Kiểm tra logic bằng chương trình tự chứa, sau đó xác định phần vẫn phải thử trong engine, trên thiết bị và với người dùng.

Một giao diện nhận bốn loại thiết bị đầu vào chưa chắc có bốn cách sử dụng được. Người chơi có thể chạm vào một nút nhưng không thể tới nút đó bằng tay cầm; mở hộp thoại rồi mất dấu focus; hoặc chỉ định đổi âm lượng nhưng phím xác nhận còn lọt xuống nhân vật phía sau. Vấn đề không nằm ở số callback. Nó nằm ở **hợp đồng về quyền nhận đầu vào**.

Bài học xây dựng bộ điều hướng cho trò chơi nhà kính hư cấu. Người chơi đi qua menu chính, mở tùy chọn, mở một xác nhận lồng bên trong, rồi quay về đúng vị trí. Chuột và cảm ứng dùng tọa độ; bàn phím và tay cầm dùng lệnh có ý nghĩa. Tất cả gặp nhau ở một mô hình focus duy nhất.

## 1. Bối cảnh và kiến thức đầu vào

Cần biết biến, mảng, hàm, lớp và sự kiện. Ví dụ dùng JavaScript, không cần thư viện. Nó không vẽ menu, không đọc thiết bị vật lý và không điều khiển con trỏ hệ điều hành. Một mô hình logic không xác nhận khả năng tiếp cận của sản phẩm thật.

## 2. Năm trạng thái nhìn gần giống nhau nhưng có chủ sở hữu khác nhau

Con trỏ đang trên “Về màn hình trước”, trong khi viền focus nằm ở “Vào vườn”. Người chơi nhấn phím xác nhận. Nếu giao diện kích hoạt nút dưới chuột, bàn phím đã bị chuột chiếm quyền dù chuột không tạo thao tác mới.

| Trạng thái | Câu hỏi nó trả lời | Ví dụ trong nhà kính | Không được dùng thay cho |
|---|---|---|---|
| Focus | Lệnh bàn phím/tay cầm sẽ tới đâu? | Viền quanh “Tùy chọn” | Vị trí con trỏ |
| Hover | Pointer có khả năng hover đang trỏ đâu? | Chuột trên “Hướng dẫn” | Một thao tác xác nhận |
| Pressed preview | Lần nhấn đang được giữ ở đâu? | Nút trông được ấn xuống | Kết quả đã chấp nhận |
| Pointer capture | Thành phần nào theo dõi pointer đang thao tác? | Theo dõi ngón tay dù rời nút | Quyền tự động kích hoạt khi thả |
| Selection/value | Giá trị nào đã được mô hình lưu? | Chú thích âm thanh đang bật | Focus hiện tại |

“Chú thích âm thanh” có thể vừa **đang bật** vừa **không có focus**. Di chuyển focus sang “Giảm chuyển động” không được tắt chú thích. Một mục danh sách có thể được chọn để hiển thị chi tiết trong khi focus nằm ở nút “Quay lại”. Dùng chung một biến selected cho các ý nghĩa này làm giao diện đổi giá trị khi người chơi chỉ muốn di chuyển.

Trong ví dụ:

- Hover không đổi focus.
- Down chỉ tạo pressed preview; up hợp lệ mới chuyển focus và phát ý định kích hoạt.
- Điều hướng số hủy lần chạm đang dở, tránh để nó xác nhận bất ngờ.
- Giá trị cài đặt và kết quả gameplay thuộc ứng dụng bên ngoài mô hình focus.
- Phạm vi đang hoạt động có một mục focus khả dụng, được trình bày rõ.

Đây là quyết định thiết kế của ví dụ, không phải mặc định của mọi toolkit. Widget HTML gốc hoặc engine có thể có hành vi khác. Điều quan trọng là không trộn hai hợp đồng mà không biết.

## 3. Từ thiết bị vật lý đến lệnh có ý nghĩa

Đừng để bộ điều hướng biết “phím số 13” hoặc “nút số 0”. Nó nên nhận “xác nhận”, “quay lại” hoặc “đi xuống”. Lớp ánh xạ thiết bị nằm ngoài, thay đổi theo nền tảng, bố cục tay cầm, thiết bị trợ năng và cấu hình người chơi.

| Lệnh ý nghĩa | Bàn phím, ví dụ | Tay cầm, ví dụ | Pointer |
|---|---|---|---|
| next / previous | Tab / Shift+Tab | Phím chuyển nhóm đã ánh xạ nếu có | Không suy từ chuyển động chuột |
| up/down/left/right | Phím hướng | D-pad hoặc stick chuẩn hóa | Không cần giả lập mũi tên |
| activate | Phím xác nhận đã ánh xạ | Nút xác nhận đã ánh xạ | Một lần nhả hợp lệ trên nút |
| back | Escape hoặc phím quay lại | Nút quay lại đã ánh xạ | Nút đóng/quay lại nhìn thấy rõ |
| Điều chỉnh giá trị | Theo hợp đồng slider/list | Theo hợp đồng slider/list | Kéo/chạm widget tương ứng |

Không giả định nhãn in ở cùng vị trí tay cầm luôn giống nhau. Gợi ý phải lấy từ bản ánh xạ hiện hành. Nếu cho đổi phím, nhãn hướng dẫn cần cập nhật từ cùng nguồn.

Gamepad API của web cung cấp trạng thái nút và trục, phân biệt layout/remapping và các miền giá trị. Không coi mọi thiết bị có cùng thứ tự trục hoặc khả năng. Bản web cần kiểm tra layout được nhận diện và có đường lui khi không có tay cầm. [W3C Gamepad](https://www.w3.org/TR/gamepad/)

### 3.1. Quyền sở hữu đầu vào theo ngữ cảnh

Khi modal mở, đầu vào UI không đồng thời điều khiển nhân vật:

1. Nền tảng nhận dữ liệu vật lý.
2. Adapter tạo lệnh UI hoặc gameplay theo ngữ cảnh.
3. Phạm vi UI trên cùng xử lý lệnh của nó.
4. Lệnh đã xử lý không rơi xuống gameplay.
5. Ứng dụng kiểm tra và thực thi ý định, rồi cập nhật giao diện.

Nút “Đóng tùy chọn” được kích hoạt không có nghĩa phím đó được phép thành một lần “nhảy” ngay phía sau. Khi trở lại gameplay, có thể cần yêu cầu thả nút trước cạnh nhấn mới.

Bài này không viết bộ định tuyến toàn trò chơi. Hàm command chỉ là ranh giới đầu vào của mô hình menu. Adapter phải thật sự tiêu thụ sự kiện ở engine; việc mô hình trả null không có tác dụng tự động với cơ chế lan truyền bên ngoài.

### 3.2. Đồng thời không có nghĩa tùy tiện

Nếu cùng lượt đọc có Back, Activate và stick đi xuống, cần chính sách. Dự án có thể ưu tiên Back, bỏ Activate ở lượt đó và không đi tiếp sau khi đóng modal; hoặc xử lý hàng đợi theo số thứ tự. Cả hai phải mô tả và kiểm tra được.

Không lấy thứ tự callback ngẫu nhiên làm thiết kế. Cũng không ghép lệnh tạo cho modal cũ vào modal mới. Mô hình dùng **ctx** để lệnh mang định danh phiên tương tác tại lúc tạo; lệnh cũ bị bỏ, không được “nâng cấp” sang phiên mới khi nhận.

## 4. Focus là một đồ thị trong một phạm vi

Thứ tự Tab thường tuyến tính; điều hướng bốn hướng phụ thuộc bố cục. Hai quan hệ có thể trùng ở menu dọc nhưng không nên đồng nhất trong dữ liệu.

Menu chính gồm start, settings, help, quit, tương ứng “Vào vườn”, “Tùy chọn”, “Hướng dẫn”, “Về màn hình trước”. Thứ tự Tab quay vòng. Cạnh down của start tới settings; up của start tới quit. Không có cạnh right vì các nút nằm một cột: nhấn phải giữ focus thay vì tự đoán.

### 4.1. Khả dụng không chỉ là tồn tại

Một ID có trong cây UI chưa chắc là đích focus:

- Nó phải thuộc phạm vi nhận đầu vào hiện tại.
- Nó được hiển thị, không nằm sau modal chặn tương tác.
- Nó được phép dùng vào thời điểm đó.
- Loại widget cho phép nhận focus.
- Nó nhìn thấy được, hoặc được cuộn tới trước khi người chơi tiếp tục.

Mô hình bên dưới chỉ biết enabled, visible và phạm vi. Nó không biết clipping, scroll container, thứ tự vẽ hoặc overlay thật. Adapter cần bổ sung điều kiện. Không tuyên bố đã kiểm tra focus ngoài màn hình chỉ vì visible=true.

Nếu nút focus bị ẩn, chọn đích dự phòng có nghĩa: vị trí hợp lý trong danh sách hoặc nút tiếp tục công việc. Mô hình chọn mục khả dụng đầu tiên để có kết quả xác định; đó không phải trải nghiệm tối ưu cho mọi màn hình.

### 4.2. Hai bẫy đồ thị

**Cạnh trỏ tới nút bị khóa.** Có thể đi tiếp cùng hướng để tìm mục khả dụng, nhưng cần tập đã thăm hoặc giới hạn bước. Một chu trình toàn nút không dùng được không bao giờ tự kết thúc.

**Bố cục đổi nhưng cạnh cũ.** Sau khi lọc danh sách, đổi cột thành hàng hoặc tăng font làm xuống dòng, phải kiểm tra lại đường đi. Đồ thị chủ ý thường dễ đoán ở bố cục phức tạp. Nếu sinh cạnh bằng khoảng cách, cần tie-break ổn định và thử các góc.

Một slider thường giữ trái/phải để chỉnh giá trị thay vì đổi focus. Cần quy định đường thoát chế độ chỉnh, không cướp toàn bộ phím mà không có đường ra. Tab, directional navigation và input bên trong widget là ba hợp đồng có liên quan, không phải một hàm duy nhất.

## 5. Mở modal, đóng modal và trở lại đúng chỗ

Modal không chỉ là hình chữ nhật phía trước; nó tạo **phạm vi đầu vào mới**. Khi mở tùy chọn từ settings, lưu đích trả về, đưa focus vào tùy chọn và chặn nền.

Mẫu dialog web của APG mô tả đưa focus vào dialog, giữ Tab bên trong, đóng bằng Escape và trả focus cho phần tử mở khi còn phù hợp. Những nguyên tắc ấy là nguồn đối chiếu ở đây; game cần gắn vào điều kiện nền tảng thật. [WAI-ARIA APG: Modal Dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)

### 5.1. Stack nhỏ, hợp đồng rõ

Mỗi lớp giữ panel, focus và returnId. Chỉ lớp trên cùng nhận lệnh. Khi đóng:

1. Hủy pointer/cử chỉ dở của modal.
2. Bỏ một lớp khỏi stack.
3. Kiểm tra returnId còn khả dụng trong cha.
4. Nếu không, chọn fallback.
5. Hiển thị focus mới.
6. Không dùng cùng cạnh nhấn kích hoạt tiếp nút ở cha.

Nếu tùy chọn mở xác nhận, Back đầu đóng xác nhận, Back sau đóng tùy chọn. Không đóng cả hai do sự kiện bị xử lý ở hai lớp.

Ở gốc, Back không nhất thiết thoát game. Mô hình phát requestBack để ứng dụng quyết định. ID quit ở bài này chỉ mang nhãn “Về màn hình trước”, không tự đóng ứng dụng hay xóa bản lưu.

### 5.2. Lỗi không được làm người chơi mắc kẹt

Mô hình chỉ cho phạm vi còn ít nhất một nút khả dụng. Màn tải thật có thể focus tiêu đề/trạng thái tĩnh và cơ chế hủy khác; đó là widget ngoài ví dụ. Không áp dụng quy tắc “phải có nút” máy móc cho mọi dialog đọc nội dung.

Nếu backend từ chối đóng, thông báo lý do và giữ focus hợp lệ. Nếu nút mở bị xóa, không phục hồi ID chết. Callback focus trễ cần kiểm tra scene/phiên và cây UI hiện tại, không chỉ tên nút.

## 6. Pointer: nhấn xuống chưa phải hoàn tất

Với nút thông thường, down → preview → up hợp lệ giúp hủy khi chạm nhầm. Tài liệu Pointer Cancellation phân biệt kích hoạt khi nhả và khả năng hủy trước hoàn tất; tương tác đặc biệt có ngoại lệ và hợp đồng riêng. [W3C: Pointer Cancellation](https://www.w3.org/WAI/WCAG22/Understanding/pointer-cancellation.html)

Chính sách mẫu:

- Down lưu pointer ID, nút, tọa độ đầu và ctx.
- Down không đổi giá trị ứng dụng.
- Đi quá ngưỡng kéo sẽ hủy tap.
- Up phải đúng pointer, đúng nút gốc, cùng phiên/phạm vi, chưa hủy và nút vẫn dùng được.
- Up lần hai không còn capture để kích hoạt lại.
- Pointer cancel, đổi modal hoặc mất hoạt động hủy lần nhấn.

Ngưỡng kéo là **10 đơn vị UI**, không phải 10 pixel vật lý ở mọi thiết bị. Adapter phải chuyển đổi nhất quán. Đây là số minh họa, chưa kiểm tra với bàn tay, độ phân giải hoặc thiết bị thật.

### 6.1. Capture không thay hit-test ở thời điểm thả

Toolkit có thể gửi up về widget đang capture dù pointer đã ở ngoài. Do đó, “widget nhận up” không chứng minh pointer còn trong widget. Adapter phải tính overId bằng hit-test hiện tại hoặc cách tương đương.

Mô hình nhận overId từ ngoài, không tự tính hình chữ nhật. Nó cũng chưa xử lý scroll, gesture arena hoặc hai ngón tay điều khiển hai widget đồng thời. Chính sách một capture là đơn giản hóa chủ ý cho menu, không phải hệ đa chạm tổng quát.

### 6.2. Một đường kích hoạt cho một thao tác vật lý

Nếu tự activate ở pointer up rồi còn xử lý click tương ứng, một tap có thể thành hai hành động. Pointer Events mô tả mô hình chung và cancel/capture; adapter còn cần hỗ trợ keyboard và công nghệ trợ giúp, không chỉ pointer. [W3C Pointer Events](https://www.w3.org/TR/pointerevents3/)

Với button HTML gốc, thường nên để widget gốc và sự kiện kích hoạt cấp cao làm phần việc của nó. Bài này minh họa UI tùy biến trong game, không khuyên chồng một hệ pointer thủ công lên mọi button web.

## 7. Tay cầm: thời gian, hysteresis và cạnh nhấn

Stick hơi lệch tâm không nên kéo focus liên tục. Ví dụ dùng:

- Vào hướng mới khi độ lớn đạt 0.60.
- Giữ hướng hiện tại tới khi thấp hơn 0.35.
- Hướng ngược cần đạt ngưỡng vào mới.
- Phát một bước ngay khi vào hướng.
- Chờ 300 ms rồi mới lặp.
- Các lần lặp sau cách ít nhất 120 ms.

Hysteresis là vùng trễ giữa ngưỡng vào/ra, giảm dao động. Các số trên là cấu hình bài học, không phải yêu cầu nền tảng hoặc tối ưu cho mọi người. Cần thử và cân nhắc tùy chọn tốc độ điều hướng.

Mỗi frame dịch một nút sẽ làm màn 144 Hz chạy khác 30 Hz. Bù mọi lần lặp bị lỡ sau một khựng dài lại làm focus nhảy qua nhiều mục khi hình ảnh vừa trở lại. Ví dụ chọn tối đa một bước/sample và bỏ backlog.

Chính sách đó không phát đủ mọi lần lặp lý tưởng khi sampling chậm. Lịch nhận được phụ thuộc thời điểm đọc; không được tuyên bố chuỗi focus giống tuyệt đối ở mọi frame rate. Nó ràng buộc bằng thời gian và không tạo chùm bước bù trong một sample.

### 7.1. Accept không lặp như stick

Giữ xác nhận không được mở/đóng modal liên tục. PressGate chỉ phát cạnh nhấn sau khi đã quan sát nút thả. Cổng khởi tạo chưa armed để không lấy một nút đang giữ từ gameplay làm xác nhận ngay khi menu xuất hiện.

Sau mất hoạt động hoặc đổi context input, disarm và yêu cầu thả. AxisRepeat.reset chỉ xóa lịch trục; nó **không** tự bắt stick về giữa. Adapter muốn tránh bước ngay khi resume phải có neutral gate riêng trước khi gọi sample lại.

Không cộng D-pad và stick thành hai lệnh nếu cùng biểu diễn đi xuống. Chọn nguồn ưu tiên hoặc hợp nhất trước khi gửi. Chương trình nhận một trục đã chọn, không phân xử nhiều tay cầm/người chơi.

## 8. Sản phẩm mẫu: bộ điều hướng nhà kính hoàn chỉnh

**Đầu vào của ca mẫu:** menu chính có bốn nút, tùy chọn có ba nút và xác nhận có hai nút; mỗi thao tác đã ánh xạ mang context hoặc pointer ID đúng hợp đồng. Khởi tạo focus ở start, thực hiện next → mở options → down → mở confirm → Back → Back.

**Đầu ra hoàn chỉnh:** chương trình dưới đây vừa chạy 4.067 phép kiểm tra, vừa xuất snapshot cuối main/settings, depth=1, ctx=5, focusVisible=true và actions=0. Chuỗi mở modal trong demo gọi API fixture; ở ứng dụng thật, handler chỉ gọi API sau khi kiểm tra ý định activate. Phần 8.3 cho toàn bộ JSON để đối chiếu, không cần giả định kết quả từ giao diện chưa được dựng.

**Nhánh ngoại lệ:** nếu nút mở modal bị ẩn trước lúc quay lại, phục hồi về nút khả dụng thay vì ID chết; nếu context cũ hoặc lần chạm đã bị hủy, không phát activate. Phần kiểm tra trong chương trình tái hiện cả hai nhánh này, cùng đường từ chối làm scope rỗng.

### 8.1. Phạm vi và dữ liệu

Chép toàn bộ block vào focus-demo.js, chạy bằng node focus-demo.js với Node.js hỗ trợ JavaScript hiện đại. Không cần package. Chương trình tạo ba panel cố định, không mở cửa sổ.

FocusModel nhận lệnh đã ánh xạ và thông tin hit-test từ adapter. ctx tăng khi stack, khả dụng hoặc trạng thái hoạt động đổi; không tăng chỉ vì di chuyển focus. Lệnh mang ctx cũ bị bỏ. Lệnh nào được xử lý trước vẫn thuộc router ngoài.

seq đếm ý định activate, không chứng minh thao tác ứng dụng thành công. Nếu event activate được hệ thống truyền hai lần, tầng ứng dụng vẫn cần hợp đồng chống thực hiện trùng. Không có giao dịch hay bền vững qua crash ở đây.

Panel cố định được xây với ID duy nhất. Khi nạp cấu hình động, cần kiểm tra ID trùng, cạnh sai, đường không tới nút thoát, giới hạn stack và miền bộ đếm. Constructor mẫu không phải bộ kiểm định schema UI tổng quát.

### 8.2. Mã chạy được

```javascript
"use strict";

let checks = 0;
function check(value, message) {
  checks++;
  if (!value) throw new Error(message);
}
function equal(actual, expected, message) {
  check(JSON.stringify(actual) === JSON.stringify(expected),
    message + ": " + JSON.stringify(actual));
}
function mustThrow(fn, message) {
  let threw = false;
  try { fn(); } catch (_) { threw = true; }
  check(threw, message);
}

function button(id, label, up, down) {
  return { id, label, enabled: true, visible: true,
    neighbor: { up, down } };
}
function makePanels() {
  return {
    main: {
      initial: "start",
      order: ["start", "settings", "help", "quit"],
      nodes: [
        button("start", "Vào vườn", "quit", "settings"),
        button("settings", "Tùy chọn", "start", "help"),
        button("help", "Hướng dẫn", "settings", "quit"),
        button("quit", "Về màn hình trước", "help", "start")
      ]
    },
    options: {
      initial: "captions",
      order: ["captions", "motion", "close"],
      nodes: [
        button("captions", "Chú thích âm thanh", "close", "motion"),
        button("motion", "Giảm chuyển động", "captions", "close"),
        button("close", "Đóng tùy chọn", "motion", "captions")
      ]
    },
    confirm: {
      initial: "cancel",
      order: ["cancel", "accept"],
      nodes: [
        button("cancel", "Quay lại", "accept", "accept"),
        button("accept", "Xác nhận", "cancel", "cancel")
      ]
    }
  };
}

class FocusModel {
  constructor() {
    this.panels = makePanels();
    this.stack = [{ panel: "main", focus: "start", returnId: null }];
    this.ctx = 1; // Định danh phiên tương tác; không phải số khung hình.
    this.seq = 0;
    this.active = true;
    this.hoverId = null;
    this.capture = null;
    this.trace = [];
  }
  top() { return this.stack[this.stack.length - 1]; }
  node(panel, id) {
    return this.panels[panel].nodes.find(n => n.id === id);
  }
  available(panel, id) {
    const n = this.node(panel, id);
    return Boolean(n && n.enabled && n.visible);
  }
  ids(panel) {
    return this.panels[panel].order.filter(id => this.available(panel, id));
  }
  note(type, extra = {}) {
    this.trace.push({ type, panel: this.top().panel,
      focus: this.top().focus, ctx: this.ctx, ...extra });
    if (this.trace.length > 32) this.trace.shift();
  }
  repair(preferred) {
    const s = this.top();
    s.focus = this.available(s.panel, preferred) ? preferred :
      this.available(s.panel, s.focus) ? s.focus :
      this.ids(s.panel)[0];
    if (!s.focus) throw new Error("Scope phải có một nút khả dụng");
  }
  invalidate() {
    this.ctx++;
    this.capture = null;
    this.hoverId = null;
  }
  snapshot() {
    const s = this.top();
    return { panel: s.panel, focus: s.focus,
      label: this.node(s.panel, s.focus).label,
      depth: this.stack.length, ctx: this.ctx,
      focusVisible: this.active, hover: this.hoverId,
      pressed: this.capture ? this.capture.id : null };
  }
  open(panel) {
    if (!this.active || !this.panels[panel] ||
        this.stack.length >= 4 ||
        this.stack.some(s => s.panel === panel)) return false;
    const returnId = this.top().focus;
    this.stack.push({ panel, focus: null, returnId });
    this.invalidate();
    this.repair(this.panels[panel].initial);
    this.note("open");
    return true;
  }
  back() {
    if (!this.active) return null;
    if (this.stack.length === 1) {
      this.note("back-request");
      return { type: "requestBack", panel: this.top().panel };
    }
    const old = this.stack.pop();
    this.invalidate();
    this.repair(old.returnId);
    this.note("close");
    return { type: "closed", panel: old.panel };
  }
  setAvailability(panel, id, patch) {
    if (!this.panels[panel]) throw new Error("Panel không tồn tại");
    const n = this.node(panel, id);
    if (!n) throw new Error("ID không tồn tại");
    const keys = Object.keys(patch);
    if (keys.some(k => !["enabled", "visible"].includes(k)) ||
        keys.some(k => typeof patch[k] !== "boolean")) {
      throw new Error("Patch phải có cờ boolean");
    }
    // Xác minh trước khi sửa: không để scope mất toàn bộ nút thoát.
    const replacement = { ...n, ...patch };
    const any = this.panels[panel].nodes.some(item => {
      const candidate = item.id === id ? replacement : item;
      return candidate.enabled && candidate.visible;
    });
    if (!any) throw new Error("Không được làm scope rỗng");
    Object.assign(n, patch);
    this.invalidate();
    this.repair();
    this.note("availability");
  }
  focus(id) {
    const s = this.top();
    if (!this.active || !this.available(s.panel, id)) return false;
    s.focus = id;
    this.note("focus");
    return true;
  }
  move(direction) {
    const s = this.top();
    const p = this.panels[s.panel];
    if (direction === "next" || direction === "previous") {
      const ids = this.ids(s.panel);
      const sign = direction === "next" ? 1 : -1;
      const index = ids.indexOf(s.focus);
      return this.focus(ids[(index + sign + ids.length) % ids.length]);
    }
    if (!["up", "down", "left", "right"].includes(direction)) return false;
    // Đi theo cạnh cấu hình; bỏ qua nút bị ẩn/khóa, chặn vòng lặp.
    let id = s.focus;
    const visited = new Set([id]);
    for (let i = 0; i < p.nodes.length; i++) {
      const n = this.node(s.panel, id);
      id = n && n.neighbor[direction];
      if (!id || visited.has(id)) return false;
      visited.add(id);
      if (this.available(s.panel, id)) return this.focus(id);
    }
    return false;
  }
  activate() {
    const s = this.top();
    if (!this.active || !this.available(s.panel, s.focus)) return null;
    const event = { type: "activate", panel: s.panel,
      target: s.focus, ctx: this.ctx, seq: ++this.seq };
    this.note("activate", { seq: event.seq });
    return event;
  }
  command(kind, context) {
    // Adapter phải chụp context khi tạo lệnh, không gắn lại lúc nhận.
    if (!this.active || context !== this.ctx) return null;
    this.capture = null; // Chuyển sang điều hướng số hủy lần chạm cũ.
    this.hoverId = null;
    if (kind === "activate") return this.activate();
    if (kind === "back") return this.back();
    this.move(kind);
    return null;
  }
  hover(id, pointerType) {
    const s = this.top();
    this.hoverId = this.active &&
      ["mouse", "pen"].includes(pointerType) &&
      this.available(s.panel, id) ? id : null;
    // Không gán s.focus. Hover không sở hữu phím xác nhận.
  }
  pointerDown(pointerId, id, pointerType, x, y) {
    if (!Number.isSafeInteger(pointerId) || pointerId < 0 ||
        !["mouse", "pen", "touch"].includes(pointerType) ||
        !Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Pointer không hợp lệ");
    }
    if (!this.active || this.capture ||
        !this.available(this.top().panel, id)) return false;
    this.capture = { pointerId, id, pointerType, x, y,
      panel: this.top().panel, ctx: this.ctx, cancelled: false };
    this.note("press-preview");
    return true;
  }
  pointerMove(pointerId, x, y) {
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Tọa độ không hữu hạn");
    }
    const c = this.capture;
    if (!c || c.pointerId !== pointerId) return;
    // Chính sách minh họa: quá 10 đơn vị UI sẽ thành cử chỉ kéo.
    // Một khi hủy, đi ngược lại cũng không tái kích hoạt lần chạm đó.
    if (Math.hypot(x - c.x, y - c.y) > 10) c.cancelled = true;
  }
  pointerCancel(pointerId) {
    if (this.capture && this.capture.pointerId === pointerId) {
      this.capture = null;
      this.note("pointer-cancel");
    }
  }
  pointerUp(pointerId, overId) {
    const c = this.capture;
    if (!c || c.pointerId !== pointerId) return null;
    this.capture = null;
    if (!this.active || c.cancelled || c.ctx !== this.ctx ||
        c.panel !== this.top().panel || c.id !== overId ||
        !this.available(c.panel, c.id)) return null;
    this.focus(c.id);
    return this.activate();
  }
  blur() {
    this.active = false;
    this.invalidate();
    this.note("blur");
  }
  resume() {
    this.active = true;
    this.invalidate();
    this.repair();
    this.note("resume");
  }
}

// Một cổng cho một nút vật lý. Khởi tạo chưa armed:
// người chơi phải thả nút trước khi nút đó được phép kích hoạt.
class PressGate {
  constructor() { this.armed = false; this.down = false; }
  sample(down, active) {
    if (typeof down !== "boolean" || typeof active !== "boolean") {
      throw new Error("Button phải là boolean");
    }
    if (!active) {
      this.armed = false;
      this.down = down;
      return false;
    }
    if (!down) {
      this.armed = true;
      this.down = false;
      return false;
    }
    const emit = this.armed && !this.down;
    this.down = true;
    return emit;
  }
}

// Một trục dọc giả lập: -1 lên, +1 xuống.
// Adapter chọn D-pad hoặc stick trước khi gọi, không cộng hai nguồn.
class AxisRepeat {
  constructor() {
    this.dir = 0;
    this.nextAt = 0;
    this.lastTime = -1;
  }
  reset(now) {
    if (!Number.isSafeInteger(now) || now < 0) throw new Error("Sai ms");
    this.dir = 0;
    this.nextAt = now;
    this.lastTime = now;
  }
  sample(value, now) {
    if (!Number.isFinite(value) || Math.abs(value) > 1 ||
        !Number.isSafeInteger(now) || now < 0 || now < this.lastTime) {
      throw new Error("Trục hoặc đồng hồ không hợp lệ");
    }
    this.lastTime = now;
    const sign = Math.sign(value);
    const magnitude = Math.abs(value);
    const threshold = this.dir !== 0 && sign === this.dir ? 0.35 : 0.60;
    const desired = magnitude >= threshold ? sign : 0;
    if (desired === 0) {
      this.dir = 0;
      return 0;
    }
    if (desired !== this.dir) {
      this.dir = desired;
      this.nextAt = now + 300;
      return desired; // Một bước ngay khi vượt ngưỡng mới.
    }
    if (now >= this.nextAt) {
      this.nextAt = now + 120;
      return desired; // Tối đa một bước/sample; bỏ backlog sau khựng.
    }
    return 0;
  }
}

function runTests() {
  const u = new FocusModel();
  equal(u.snapshot().focus, "start", "Focus ban đầu rõ ràng");
  check(u.snapshot().focusVisible, "Có chỉ báo khi UI hoạt động");
  u.hover("quit", "mouse");
  equal(u.snapshot().hover, "quit", "Hover có thể nằm nơi khác");
  equal(u.snapshot().focus, "start", "Hover không lấy focus");
  equal(u.command("activate", u.ctx).target, "start",
    "Bàn phím xác nhận đúng focus, không đúng hover");
  equal(u.snapshot().hover, null, "Lệnh số xóa hover cũ");
  u.command("next", u.ctx);
  equal(u.snapshot().focus, "settings", "Tab tới nút tiếp");
  const oldContext = u.ctx;
  check(u.open("options"), "Mở modal");
  equal(u.snapshot().focus, "captions", "Focus đầu modal");
  equal(u.command("activate", oldContext), null, "Bỏ lệnh scope cũ");
  check(!u.focus("start"), "Modal không nhận focus nền");
  check(!u.open("options"), "Không mở scope lặp");
  u.command("previous", u.ctx);
  equal(u.snapshot().focus, "close", "Tab lùi vòng trong modal");
  u.command("next", u.ctx);
  equal(u.snapshot().focus, "captions", "Tab tiến vòng trong modal");
  u.command("down", u.ctx);
  equal(u.snapshot().focus, "motion", "D-pad cạnh tường minh");
  check(u.open("confirm"), "Mở modal lồng");
  equal(u.snapshot().focus, "cancel", "Chọn mặc định ít rủi ro");
  u.command("back", u.ctx);
  equal(u.snapshot().focus, "motion", "Trả focus đúng nút modal cha");
  u.command("back", u.ctx);
  equal(u.snapshot().focus, "settings", "Trả focus nút mở tùy chọn");

  u.open("options");
  u.setAvailability("main", "settings", { visible: false });
  u.command("back", u.ctx);
  equal(u.snapshot().focus, "start", "Fallback nếu nút mở đã ẩn");
  u.setAvailability("main", "settings", { visible: true });
  u.setAvailability("main", "settings", { enabled: false });
  u.command("down", u.ctx);
  equal(u.snapshot().focus, "help", "Bỏ qua nút khóa theo cạnh");
  u.setAvailability("main", "help", { visible: false });
  equal(u.snapshot().focus, "start", "Sửa focus khi nó bị ẩn");
  u.command("right", u.ctx);
  equal(u.snapshot().focus, "start", "Không tự đoán cạnh phải");
  equal(u.command("back", u.ctx).type, "requestBack",
    "Back gốc chỉ yêu cầu ứng dụng, không tự thoát");
  u.setAvailability("main", "quit", { enabled: false });
  mustThrow(() => u.setAvailability("main", "start", { visible: false }),
    "Từ chối scope rỗng");
  check(u.available("main", "start"), "Patch lỗi không đổi dữ liệu");
  mustThrow(() => u.setAvailability("main", "start", { enabled: "false" }),
    "Không ép kiểu string thành boolean");

  const p = new FocusModel();
  p.pointerDown(1, "settings", "touch", 20, 20);
  equal(p.seq, 0, "Down chỉ preview");
  equal(p.snapshot().focus, "start", "Down không xác nhận focus mới");
  p.pointerMove(1, 26, 28); // Đúng 10 đơn vị vẫn là tap.
  equal(p.pointerUp(1, "settings").target, "settings", "Tap hợp lệ");
  equal(p.pointerUp(1, "settings"), null, "Up trùng không kích hoạt lại");
  p.pointerDown(2, "quit", "mouse", 0, 0);
  equal(p.pointerUp(2, "help"), null, "Thả ngoài nút gốc là hủy");
  p.pointerDown(3, "start", "touch", 0, 0);
  p.pointerMove(3, 11, 0);
  p.pointerMove(3, 0, 0);
  equal(p.pointerUp(3, "start"), null, "Kéo rồi về lại không phục hồi tap");
  p.pointerDown(4, "help", "pen", 0, 0);
  p.pointerCancel(4);
  equal(p.pointerUp(4, "help"), null, "Cancel trước up");
  p.pointerDown(5, "quit", "touch", 0, 0);
  check(!p.pointerDown(6, "start", "touch", 0, 0), "Chặn pointer thứ hai");
  equal(p.pointerUp(6, "start"), null, "Sai ID không giải phóng capture");
  equal(p.pointerUp(5, "quit").target, "quit", "Pointer gốc vẫn hoàn tất");
  p.pointerDown(7, "start", "mouse", 0, 0);
  p.open("options");
  equal(p.pointerUp(7, "start"), null, "Mở modal hủy capture nền");
  p.command("back", p.ctx);
  p.pointerDown(8, "help", "touch", 0, 0);
  p.setAvailability("main", "help", { enabled: false });
  equal(p.pointerUp(8, "help"), null, "Khả dụng đổi giữa down/up");
  p.hover("start", "touch");
  equal(p.snapshot().hover, null, "Touch không giả hover");
  p.pointerDown(9, "start", "touch", 0, 0);
  p.command("down", p.ctx);
  equal(p.pointerUp(9, "start"), null, "Điều hướng số hủy tap cũ");
  const beforeBlur = p.ctx;
  p.blur();
  check(!p.snapshot().focusVisible, "App mất hoạt động không nhận lệnh");
  equal(p.command("activate", beforeBlur), null, "Blur chặn xác nhận");
  p.resume();
  check(p.snapshot().focusVisible, "Resume hiện focus");
  equal(p.command("activate", beforeBlur), null, "Lệnh trước blur đã cũ");
  mustThrow(() => p.pointerDown(10, "start", "touch", NaN, 0),
    "Từ chối tọa độ NaN");

  const g = new PressGate();
  check(!g.sample(true, true), "Mở UI trong lúc đang giữ: chưa kích hoạt");
  check(!g.sample(false, true), "Thả để armed");
  check(g.sample(true, true), "Cạnh nhấn kích hoạt");
  for (let i = 0; i < 100; i++) check(!g.sample(true, true), "Không lặp Accept");
  check(!g.sample(true, false), "Mất focus disarm");
  check(!g.sample(true, true), "Giữ qua resume không kích hoạt");
  g.sample(false, true);
  check(g.sample(true, true), "Thả/nhấn mới có tác dụng");

  const axis = new AxisRepeat();
  equal(axis.sample(0.59, 0), 0, "Chưa tới ngưỡng vào");
  equal(axis.sample(0.60, 1), 1, "Ngưỡng vào tính cả biên");
  equal(axis.sample(0.36, 100), 0, "Giữ trạng thái, chưa tới repeat");
  equal(axis.sample(0.36, 300), 0, "Chưa tới nextAt=301");
  equal(axis.sample(0.35, 301), 1, "Biên ra vẫn giữ hướng");
  equal(axis.sample(0.34, 302), 0, "Dưới ngưỡng ra thì neutral");
  equal(axis.sample(0.50, 303), 0, "Neutral không tái vào từ vùng trễ");
  equal(axis.sample(-0.8, 304), -1, "Đảo hướng đủ ngưỡng là bước mới");
  equal(axis.sample(-0.8, 2000), -1, "Khựng chỉ một bước");
  equal(axis.sample(-0.8, 2000), 0, "Không có backlog cùng thời điểm");
  equal(axis.sample(-0.8, 2119), 0, "Chưa tới interval mới");
  equal(axis.sample(-0.8, 2120), -1, "Đủ 120 ms mới lặp");
  mustThrow(() => axis.sample(0, 2119), "Đồng hồ không được lùi");
  mustThrow(() => axis.sample(2, 2200), "Trục phải trong [-1,1]");
  axis.reset(3000);
  equal(axis.sample(0, 3000), 0, "Reset không phát lệnh");

  // Duyệt nhiều vòng để kiểm tra không thoát scope/không focus nút ẩn.
  const stress = new FocusModel();
  for (let i = 0; i < 300; i++) {
    stress.command(i % 2 ? "down" : "next", stress.ctx);
    check(stress.available(stress.top().panel, stress.top().focus),
      "Focus luôn khả dụng ở main");
    stress.open("options");
    for (let j = 0; j < 5; j++) {
      stress.command(j % 2 ? "previous" : "down", stress.ctx);
      equal(stress.top().panel, "options", "Điều hướng không thoát modal");
      check(stress.ids("options").includes(stress.top().focus),
        "Focus nằm trong modal");
    }
    stress.command("back", stress.ctx);
    equal(stress.stack.length, 1, "Đóng modal cân bằng stack");
    check(stress.trace.length <= 32, "Trace hữu hạn");
  }
}
runTests();

const demo = new FocusModel();
demo.command("next", demo.ctx);
demo.open("options");
demo.command("down", demo.ctx);
demo.open("confirm");
demo.command("back", demo.ctx);
demo.command("back", demo.ctx);
console.log(JSON.stringify({
  checks,
  final: demo.snapshot(),
  actions: demo.seq
}, null, 2));
```

### 8.3. Kết quả mong đợi và cách đọc

Khi chạy nguyên block, chương trình in:

```json
{
  "checks": 4067,
  "final": {
    "panel": "main",
    "focus": "settings",
    "label": "Tùy chọn",
    "depth": 1,
    "ctx": 5,
    "focusVisible": true,
    "hover": null,
    "pressed": null
  },
  "actions": 0
}
```

Đây là hai phần khác nhau:

- checks gồm kiểm tra nhánh, biên và 300 vòng mở/điều hướng/đóng modal.
- final là demo mới sau chuỗi riêng: tới Tùy chọn → mở tùy chọn → tới Giảm chuyển động → mở xác nhận → Back hai lần.
- actions bằng 0 vì demo chỉ điều hướng và mở/đóng bằng API fixture; không gọi activate.
- Trong ứng dụng thật, activate hợp lệ được handler ứng dụng kiểm tra rồi mới quyết định gọi open.

Số kiểm tra không phải số thiết bị được hỗ trợ. Kiểm tra lặp giúp tìm bất biến bị phá sau nhiều vòng, không chứng minh viền focus có tương phản đủ hoặc ngón tay thật chạm chính xác.

### 8.4. Luồng quyền sở hữu

```mermaid
flowchart TD
  A["Bàn phím hoặc tay cầm"] --> C["Ánh xạ và cổng cạnh nhấn"]
  B["Chuột, bút hoặc cảm ứng"] --> D["Chuẩn hóa tọa độ và hit-test"]
  C --> E["Lệnh mang context lúc tạo"]
  D --> F["Down, move, up hoặc cancel"]
  E --> G{"Context còn đúng?"}
  G -->|Không| H["Bỏ lệnh cũ, không đổi ứng dụng"]
  G -->|Có| I["Phạm vi UI trên cùng"]
  F --> J{"Lần nhả còn hợp lệ?"}
  J -->|Không| K["Hủy preview và capture"]
  J -->|Có| I
  I --> L["Cập nhật focus hoặc phát ý định"]
  L --> M["Ứng dụng kiểm tra và thực thi"]
  L --> N["Renderer trình bày focus thật"]
  M --> O["Cập nhật khả dụng hoặc mở đóng modal"]
  O --> I
```

Sơ đồ tách ý định khỏi việc thực thi. Một nút có focus không đồng nghĩa giao dịch đã thành công. Kích hoạt “Vào vườn” có thể bắt đầu kiểm tra hoặc tải; lỗi phải được phản hồi ở luồng ứng dụng riêng, không bị bộ điều hướng tự coi là thành công.

### 8.5. Những lựa chọn thiết kế đáng bảo vệ

**Một focus, nhiều adapter.** Không duy trì keyboardSelected, gamepadSelected và touchSelected rồi hòa giải mỗi frame. Focus duy nhất là đích lệnh số; pointer được thao tác trực tiếp khi nhả hợp lệ.

**Lưu đích trả về, không giữ tham chiếu mù.** returnId được kiểm tra lại. Nếu nút gốc bị ẩn, repair chọn fallback. Cây UI thật cần ID kèm scene/phiên nếu có tái sử dụng tên.

**Hủy hành vi dở khi điều kiện đổi.** Capture không sống qua modal mới, blur hay thay đổi khả dụng. Đây là cách bảo thủ: có thể cần chạm lại, nhưng tránh xác nhận một nút mà trạng thái nhìn thấy đã đổi.

**Tìm kiếm và lịch lặp hữu hạn.** Tìm hàng xóm có tập đã thăm; trace tối đa 32 mục; stack tối đa bốn lớp; repeat không bù backlog. Các giới hạn tránh vòng vô hạn và tăng log mãi. Chúng không thay thế đo chi phí hoặc thử UX thật.

**Đường thoát có chủ sở hữu.** Back chỉ đóng một modal; ở gốc trả requestBack. Mô hình không tự quyết định xóa, thoát hay giao dịch có hậu quả bên ngoài.

### 8.6. Các giới hạn không được bỏ qua

- Không có scene UI, CSS, safe-area hay scroll container.
- Không tự hit-test hoặc đổi tọa độ vật lý.
- Không đọc key/gamepad và không phân xử hai lệnh cùng sample.
- Không có slider, nhập văn bản, IME, drag-and-drop hoặc đa chạm đồng thời.
- Không nối accessibility tree, screen reader hoặc narration.
- seq không chống mọi lần truyền trùng ở tầng ứng dụng.
- Không chọn mapping nền tảng hoặc biểu tượng gợi ý.
- Không xác minh focus thật trong engine có khớp snapshot.

Những điều này là ranh giới tích hợp có chủ đích, không phải tính năng đã hoàn tất vì test logic pass.

## 9. Gắn vào engine mà không tạo hai bộ focus

Có hai cách hợp lý; không pha trộn nửa chừng.

### 9.1. Toolkit là nguồn focus chính

Dùng button/widget gốc, neighbors, tín hiệu focus và input sẵn có. Mô hình của bài trở thành hợp đồng/oracle cho kiểm tra, không cạnh tranh chọn focus với toolkit mỗi frame.

Godot 4.5 có action UI, focus neighbors và grab_focus. Tài liệu nhấn mạnh focus ban đầu và lưu ý node ẩn có thể mất focus; đoán neighbors tự động không luôn hợp bố cục phức tạp. Tách action UI khỏi gameplay khi dùng. [Godot: Keyboard/Controller Navigation and Focus](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_navigation.html)

Trong dự án:

1. Chọn nút ban đầu sau khi scene/layout sẵn sàng.
2. Đặt neighbors rõ cho bố cục không tuyến tính.
3. Chặn khả năng nhận input của nền khi modal mở.
4. Sửa focus nếu mục hiện tại bị ẩn/xóa.
5. Đóng modal thì kiểm tra đích trả về trước khi yêu cầu focus.
6. Đọc focus thật để cập nhật chỉ báo và gợi ý.

Callback animation hoàn thành trễ phải xác minh modal/scene còn đúng phiên trước khi giành focus. Nó không được kéo focus khỏi dialog mới.

### 9.2. Mô hình tùy biến là nguồn chính

Adapter đưa lệnh vào mô hình; renderer phản chiếu snapshot:

- Vẽ focus từ focus, hover từ hover, pressed preview từ pressed.
- Không để nút native đổi focus độc lập mà mô hình không biết.
- Không để handler widget và handler tập trung cùng phát activate.
- Đồng bộ khả dụng trước khi xử lý thao tác mới.
- Tiêu thụ sự kiện UI và chặn gameplay theo chính sách.

Control của Godot cung cấp GUI input, accept_event, mouse_filter và focus. Đây là công cụ tích hợp, không đảm bảo mọi handler gameplay tự động ngừng. Kiểm tra gameplay dùng input thô, unhandled input hay polling. [Godot: Control](https://docs.godotengine.org/en/4.5/classes/class_control.html)

Icon trang trí nằm trên button có thể che pointer tùy cấu hình. Kiểm tra hit-test thật, không chỉ Z-order nhìn thấy. Renderer và hit-test phải đồng ý nút nào trên, nút nào bị modal chặn.

### 9.3. Đừng phá widget chuyên dụng bằng phím tắt toàn cục

Ô nhập tên vườn cần chữ, caret và IME. Slider cần chỉnh giá trị. Danh sách cần cuộn. Handler cấp trên lấy mọi mũi tên có thể chặn chức năng của widget; widget nuốt Escape vô điều kiện có thể làm người chơi không thoát được.

Định nghĩa ưu tiên theo loại widget: chỉnh nội dung trước, đường thoát chế độ theo hợp đồng, rồi điều hướng phạm vi. Không tái sử dụng vòng focus ba panel như một trình soạn thảo văn bản. Gợi ý phím và narration phải mô tả đúng chế độ đang có hiệu lực.

## 10. Chỉ báo focus phải giúp người chơi quyết định

Đừng chỉ tô một màu khác rồi giả định ai cũng nhận ra. Có thể phối hợp viền ổn định, nền tương phản, dấu chỉ và nhãn. Không để focus mất sau vài giây khi người chơi dừng đọc. Animation co giãn mạnh có thể gây khó theo dõi; tôn trọng giảm chuyển động.

Xbox focus guidance đặt trọng tâm vào chỉ báo rõ, không mất vào thành phần ẩn hoặc ngoài màn hình. Ví dụ vì vậy giữ chỉ báo suốt khi UI hoạt động, không chỉ frame vừa có input. [Xbox Accessibility Guideline 113](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling)

Trên web, tài liệu Focus Visible giải thích nhận biết đích focus bàn phím và chỉ báo không bị giới hạn thời gian. Điều đó không chứng minh một viền cụ thể đã đạt mọi điều kiện tương phản, kích thước hoặc bố cục. [W3C: Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)

### 10.1. Hình ảnh và ý nghĩa phải cùng đúng

Mục tương tác cần nhãn, vai trò và trạng thái có nghĩa. “Bật” mà không nói bật gì là thiếu khi đọc tách khỏi bố cục. “Chú thích âm thanh: bật” rõ hơn. Chuyển focus tới nó không được tự đảo giá trị.

Âm thanh/haptic có thể bổ sung, không là kênh duy nhất biết focus đối với người không dùng được kênh đó. Ngược lại, một viền nhìn thấy chưa đủ cho người cần narration. Snapshot.label chỉ là dữ liệu có thể dùng, chưa phải hỗ trợ screen reader.

### 10.2. Đổi thiết bị không gây bất ngờ

Chuột rung nhẹ lúc dùng tay cầm không được làm focus nhảy tới mục dưới con trỏ. Có thể đổi gợi ý biểu tượng theo **tương tác có ý nghĩa** thay vì mọi mẫu chuyển động, trong khi vẫn giúp người dùng biết các cách điều khiển sẵn có.

Khi cắm/rút tay cầm:

- Giữ focus còn hợp lệ.
- Cập nhật thiết bị và đường điều khiển thay thế.
- Hủy lệnh giữ/repeat của nguồn đã mất.
- Không coi trạng thái đang nhấn sau kết nối lại là cạnh xác nhận.
- Giữ đường đóng phù hợp bằng bàn phím/pointer.

Ví dụ không quản lý kết nối vật lý; cần kiểm tra các việc trên ở adapter.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Giả thuyết có thể kiểm tra | Sửa và thử lại |
|---|---|---|
| Menu mở nhưng phím hướng không tác dụng | Chưa focus hoặc chưa sở hữu input | Log focus thật; đặt focus sau layout; kiểm tra context |
| Tay cầm đi nhanh ở màn tần số cao | Một bước mỗi frame | Lịch ms; thử sampling chậm/nhanh và khựng |
| Focus rung khi không chạm stick | Một ngưỡng gần tâm hoặc deadzone sai | Hysteresis; thử vùng giữa hai ngưỡng với thiết bị |
| Keyboard kích nút dưới chuột | Handler dùng hover thay focus | Tách trạng thái; test hover khác focus |
| Một tap thành hai lần | Pointer-up và click tương thích cùng xử lý | Chọn một đường; log nguồn/identity |
| Kéo danh sách lại bấm nút | Tap chưa bị hủy khi gesture cuộn bắt đầu | Chuyển quyền gesture; hủy tap, kể cả kéo rồi về |
| Phím đi xuống nền sau dialog | Modal chỉ là hình vẽ | Scope trên cùng và chặn nền |
| Đóng dialog trả ID chết | Không kiểm tra returnId | Kiểm tra lại và fallback hợp lý |
| Back đóng hai lớp | Sự kiện chạy ở modal và cha | Chỉ một scope xử lý, tiêu thụ sự kiện |
| Đóng menu làm nhân vật nhảy | Nút giữ lọt sang gameplay | Tách context, release-to-rearm |
| Không thấy nút focus | Ngoài scroll, bị che hoặc viền quá mờ | Thử hình ảnh/hit-test; cuộn/sửa trình bày |
| Resize làm focus/tap sai chỗ | Layout, đồ thị và hit-test khác phiên | Cập nhật có phiên; hủy capture cũ |
| Cắm lại tay cầm tự xác nhận | Trạng thái đang giữ bị coi là cạnh mới | Disarm tới release/neutral |
| Lệnh cũ kích nút mới xuất hiện | Adapter gắn lại context lúc nhận | Giữ token lúc tạo, bỏ stale |
| Mở/đóng lâu làm log tăng mãi | Trace/listener không giới hạn | Giới hạn trace, tháo subscription, đo qua nhiều vòng |
| Slider/ô tên không chỉnh được | Handler điều hướng cướp input | Chế độ chỉnh, đường thoát và ưu tiên handler |

Đừng chỉ ghi “focus lỗi”. Bản tái hiện có trạng thái đầu, thiết bị, sự kiện theo thứ tự, focus mong đợi/thực và panel. Ví dụ: mở options từ settings, ẩn settings ở nền rồi Back; focus về fallback, không về ID ẩn.

## Bài thực hành

Mỗi bài độc lập, bắt đầu mô hình mới nếu không nói khác. Không cộng trạng thái bài trước. Khi thêm assertion, số checks khác đầu ra nguyên bản.

### Bài 1. Tab và đường bỏ qua nút khóa

Với FocusModel mới:

1. setAvailability cho settings.enabled=false.
2. Gửi next bằng ctx hiện tại.
3. Mở options.
4. Gửi previous.
5. Gửi back.

Ghi panel/focus sau bước 2–5. Nếu bước 2 dùng down, kết quả có khác không? Vì sao không được kích settings dù node còn trong dữ liệu?

### Bài 2. Modal lồng và đích trả về biến mất

Với mô hình mới: next ở main → open options → down → open confirm → ẩn motion trong options bằng setAvailability → back → back.

Ghi panel, focus, depth, ctx ở hai bước Back. Chỗ nào returnId không dùng được? Nếu việc ẩn motion đến từ callback scene cũ, adapter phải kiểm tra thêm gì trước lời gọi quản trị?

### Bài 3. Chạm, kéo và up trùng

Mỗi ca dùng mô hình mới, tọa độ đơn vị UI:

- A: touch ID 1 down settings tại (0,0), move (6,8), up settings.
- B: down như A, move (6.1,8), move lại (0,0), up settings.
- C: down settings, open options bằng API, up settings.
- D: down settings, up help, rồi up settings lần nữa.

Ghi số activate và focus cuối. Nêu nguyên nhân ngoài mô hình có thể làm A chạy hai lần trong web.

### Bài 4. Lịch stick và vùng trễ

Một AxisRepeat mới được sample theo bảng:

| Lượt | Trục | Thời điểm ms |
|---|---:|---:|
| 1 | 0.59 | 0 |
| 2 | 0.60 | 10 |
| 3 | 0.40 | 309 |
| 4 | 0.40 | 310 |
| 5 | 0.34 | 311 |
| 6 | 0.50 | 312 |
| 7 | -0.70 | 313 |
| 8 | -0.70 | 1000 |
| 9 | -0.70 | 1000 |
| 10 | -0.70 | 1120 |

Dự đoán từng kết quả. Vì sao lượt 6 không phát bước dù lớn hơn ngưỡng ra? Sau lượt 8 có backlog cần bù không?

### Bài 5. Cạnh nhấn qua mất hoạt động

PressGate mới nhận lần lượt cặp (down, active):

1. (true, true).
2. (false, true).
3. (true, true).
4. (true, true).
5. (true, false).
6. (true, true).
7. (false, true).
8. (true, true).

Lượt nào phát cạnh? Mở menu khi đang giữ xác nhận cần điều gì trước lần xác nhận đầu? Cổng có ngăn hệ thống truyền trùng chính event đã phát không?

### Bài 6. Tọa độ và quy trình không dùng chuột

Viewport có gốc vật lý (100,50), scale đều 2 pixel/đơn vị UI. Nút settings có gốc UI (100,50), rộng 80, cao 40. Cạnh trái/trên tính trong, phải/dưới không tính trong.

Down vật lý (340,180); up vật lý (480,180). Không có move trung gian báo về mô hình. Tính tọa độ UI, hit-test hai thời điểm và kết quả activate.

Sau đó viết kịch bản thiết bị chỉ dùng keyboard/controller: mở tùy chọn, mở xác nhận, hủy, đóng tùy chọn và kiểm tra focus trả về. Chỉ rõ bằng chứng Node chưa cung cấp.

<details>
<summary>Gợi ý giải và kết quả để tự đối chiếu</summary>

**Bài 1.**

- Bước 2: main/help.
- Bước 3: options/captions.
- Bước 4: options/close.
- Bước 5: main/help.

Down từ start cũng đi qua settings bị khóa rồi tới help trong đồ thị mẫu. Next chọn danh sách khả dụng; down đi theo cạnh cấu hình. Việc trùng nhau ở đây không là bất biến mọi bố cục. enabled=false khiến node không đủ điều kiện nhận focus/activate dù vẫn tồn tại.

**Bài 2.**

ctx ban đầu là 1; mở options thành 2, mở confirm thành 3, thay đổi khả dụng thành 4. Back đầu cho options/captions, depth=2, ctx=5: motion đã ẩn nên fallback captions. Back sau cho main/settings, depth=1, ctx=6.

Adapter phải xác minh callback thuộc scene/phiên hiện tại và đích còn tồn tại. Token trong command không tự bảo vệ lời gọi quản trị setAvailability bị adapter dùng sai ngữ cảnh.

**Bài 3.**

- A: một activate, focus settings; độ dời đúng 10 chưa vượt ngưỡng.
- B: không activate, focus start; đã quá 10 thì hủy tới hết lần chạm.
- C: không activate, focus captions trong options; mở modal xóa capture nền.
- D: không activate, focus start; up đầu xóa capture, up sau không làm nó sống lại.

Adapter xử lý cả pointer-up và click tương thích thành hai thao tác độc lập có thể làm A chạy hai lần. Mô hình không biết hai thao tác mới được cấp vào thật ra cùng một thao tác vật lý.

**Bài 4.**

Dãy kết quả là 0, +1, 0, +1, 0, 0, -1, -1, 0, -1.

Lượt 5 về neutral vì dưới 0.35; muốn vào hướng dương lại phải đạt 0.60, nên 0.50 chưa đủ. Lượt 8 chỉ phát một bước và đặt nextAt=1120, không giữ backlog. Lượt 9 cùng thời điểm 1000 không phát.

**Bài 5.**

Chỉ lượt 3 và 8 phát cạnh. Lượt 1 đang giữ nên chưa armed. Lượt 5 disarm; lượt 6 còn giữ, không thành cạnh mới. Cần thấy thả rồi nhấn sau khi UI có quyền nhận input.

Cổng không phải bộ chống truyền trùng sự kiện ứng dụng. Nếu một activate đã phát được giao hai lần, handler/giao dịch cần quy tắc phù hợp. Không dùng “có PressGate” để bỏ kiểm tra thực hiện trùng.

**Bài 6.**

Quy đổi xUI=(xPhysical−100)/2, yUI=(yPhysical−50)/2:

- Down thành (120,65), trong [100,180) × [50,90).
- Up thành (190,65), ngoài cạnh phải.
- Adapter trả overId không phải settings; không activate. Không cần phải nhận move trung gian mới được hủy ở up.

Kịch bản thiết bị tối thiểu: vào menu, thấy focus start; đi tới settings; mở options bằng một cạnh; tới motion; mở confirm qua thao tác ứng dụng đã cấu hình; Back chỉ đóng confirm và trả motion; Back sau đóng options và trả settings. Giữ Back không tự đóng tiếp nhiều lớp.

Kiểm tra viền không clipping, gợi ý đúng mapping và gameplay không nhận cùng phím. Node không cung cấp hình ảnh, hit-test engine, cuộn, thiết bị, narration hoặc bằng chứng người chơi hiểu hướng dẫn. Các phần đó cần bản dựng thật và phương pháp thử thích hợp.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng ví dụ của chính bạn:

1. Vì sao hover và focus có thể khác nhau mà không mâu thuẫn?
2. Khi đóng modal, vì sao lưu một ID trả về vẫn chưa đủ?
3. Vì sao kiểm tra khả dụng lúc up, không chỉ lúc down?
4. Hysteresis giải quyết điều gì mà delay lặp không tự giải quyết?
5. ctx bảo vệ lệnh nào, và lời gọi quản trị nào vẫn phải được adapter kiểm tra?
6. Vì sao xác nhận đang giữ trước khi mở menu cần release-to-rearm?
7. Logic pass rồi còn cần gì để nói người chơi luôn biết focus ở đâu?
8. Khi slider dùng trái/phải chỉnh giá trị, bạn thiết kế đường ra và ưu tiên input thế nào?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. **Hover phản ánh vị trí pointer; focus chỉ đích lệnh số.** Chuột có thể dừng trên quit trong khi bàn phím đã chọn start. Activate bằng bàn phím phải tới start; không có mâu thuẫn vì hai trạng thái trả lời hai câu hỏi khác nhau.
2. **ID trả về có thể không còn khả dụng hoặc thuộc phiên hiện tại.** Khi modal đóng, xác minh nút còn hiển thị, được bật và thuộc cha; nếu không, chọn fallback có nghĩa. Khi ID tái sử dụng qua scene, adapter cần thêm định danh phiên, không chỉ so tên chuỗi.
3. **Điều kiện có thể đổi giữa down và up.** Một nút có thể bị khóa, ẩn hoặc nằm dưới modal mới. Kiểm tra lại ở up ngăn hoàn tất ý định theo dữ liệu cũ; capture chỉ giúp theo dõi pointer, không cấp quyền kích hoạt vô điều kiện.
4. **Hysteresis ổn định việc vào/ra hướng; delay điều khiển thời điểm phát lặp.** Hai ngưỡng 0.60/0.35 tránh dao động quanh một ngưỡng; lịch 300/120 ms không tự ngăn jitter. Cần thử cả tín hiệu gần tâm lẫn khựng sampling, không thay cái này bằng cái kia.
5. **ctx được command kiểm tra để bỏ lệnh tạo cho scope/phiên input cũ.** Nó không tự bảo vệ các lời gọi quản trị như setAvailability, open hoặc một callback gắn focus trực tiếp; adapter phải xác minh scene, đích và phiên trước khi gọi chúng. Không cấp ctx hiện tại cho một lệnh cũ lúc giao lại.
6. **Nút đang giữ không phải cạnh nhấn mới của menu.** Nếu mở UI từ gameplay rồi lấy ngay trạng thái giữ làm Activate, người chơi có thể xác nhận ngoài ý muốn. Disarm khi đổi quyền input, quan sát release rồi mới chấp nhận press; release-to-rearm không phải chống giao trùng event ứng dụng.
7. **Cần bản dựng và thử trình bày/thiết bị/ngữ nghĩa truy cập thực tế.** Kiểm tra viền còn thấy khi cuộn/resize, tương phản, mapping gợi ý, đường thoát bằng thiết bị và narration nếu hỗ trợ. Assert focusVisible=true chỉ chứng minh dữ liệu mô hình, không chứng minh người chơi nhận ra hoặc sản phẩm đạt chuẩn tiếp cận.
8. **Widget đang chỉnh nhận lệnh thay đổi giá trị trước, còn router giữ đường thoát rõ.** Chẳng hạn trái/phải chỉnh slider, Back thoát chế độ chỉnh rồi mới đóng modal ở thao tác tiếp theo; Tab/hướng rời widget theo hợp đồng đã chọn. Kiểm tra không nuốt vĩnh viễn lệnh thoát và không vừa chỉnh slider vừa kích nền.

</details>

Đối chiếu bài làm với các bất biến, không chỉ tên hàm:

- Focus đang khả dụng và thuộc scope nhận input.
- Modal không để lệnh kích hoạt chạy xuống nền.
- Lệnh cũ, pointer cũ, listener cũ không làm sống UI đã đóng.
- Một đường kích hoạt xử lý mỗi thao tác vật lý.
- Chuyển thiết bị hoặc resume không tự thực hiện hành động.
- Hình ảnh, ngữ nghĩa truy cập và mô hình cùng chỉ đúng đối tượng.
- Tính năng chưa kiểm tra được ghi rõ, không suy từ số assertions.

## Checklist nghiệm thu

- [ ] Xác định một nguồn focus chính: toolkit hoặc mô hình tùy biến; renderer và adapter không tranh quyền chọn focus.
- [ ] Đặt focus ban đầu sau khi UI sẵn sàng và kiểm tra Tab, Shift+Tab, bốn hướng đều có đường đi/đường thoát đúng thiết kế.
- [ ] Mở modal đưa focus vào scope mới, chặn nền; mỗi Back chỉ đóng một lớp và kiểm tra lại đích trả về/fallback.
- [ ] Đổi khả dụng, layout hoặc scene hủy capture/lệnh cũ đúng phiên; nút ẩn hoặc khóa không nhận Activate.
- [ ] Chuẩn hóa tọa độ pointer cùng hệ đơn vị với ngưỡng kéo và hit-test hiện tại, kể cả up không có move trung gian.
- [ ] Thử tap đúng ngưỡng, kéo rồi quay lại, up ngoài nút, pointer cancel, up trùng và mở modal giữa down/up.
- [ ] Chỉ một đường kích hoạt cho mỗi thao tác vật lý; thử đồng thời callback pointer-up và click tương thích để phát hiện nhân đôi.
- [ ] Accept/Back có cạnh nhấn riêng, release-to-rearm sau đổi context/resume và neutral gate của stick nếu chính sách cần.
- [ ] Thử ngưỡng stick vào/ra, delay lặp, đổi hướng, đồng hồ lùi và khựng dài; không bù backlog thành một chùm bước.
- [ ] Trong bản dựng thật, focus không mất dấu vì clipping, ngoài scroll hay timeout; chỉ báo không chỉ phụ thuộc một màu hoặc chuyển động.
- [ ] Kiểm tra mapping thiết bị, nhãn/ngữ nghĩa và narration nếu cung cấp; ghi rõ kiểm tra logic chưa thay cho thử thiết bị và người dùng.
- [ ] Sau nhiều vòng mở/đóng/blur, stack, trace và listener hữu hạn; gameplay không nhận cùng thao tác và callback cũ không giành lại focus.

## Tài liệu tham khảo

Các nguồn được tra cứu khi soạn bài. Ngưỡng stick, lịch lặp, ngưỡng kéo, dữ liệu nhà kính và chương trình là mô hình giảng dạy tự xây dựng. Tài liệu không chứng nhận chúng tối ưu, cũng không chứng nhận sản phẩm đạt đầy đủ khả năng tiếp cận.

1. [Godot 4.5: Keyboard/Controller Navigation and Focus](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_navigation.html): action UI, focus ban đầu và hàng xóm điều hướng.
2. [Godot 4.5: Control](https://docs.godotengine.org/en/4.5/classes/class_control.html): focus, GUI input, tiêu thụ sự kiện và mouse filter. Đối chiếu phiên bản engine.
3. [Xbox Accessibility Guideline 113: UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling): lý do và cách thể hiện focus rõ.
4. [WAI-ARIA APG: Dialog (Modal) Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): đối chiếu dialog web, initial focus, điều hướng trong modal và trả focus.
5. [W3C WCAG 2.2 Understanding: Pointer Cancellation](https://www.w3.org/WAI/WCAG22/Understanding/pointer-cancellation.html): giải thích giảm kích hoạt nhầm, không phải chứng nhận sản phẩm game.
6. [W3C WCAG 2.2 Understanding: Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html): nhận biết đích focus và tính liên tục của chỉ báo.
7. [W3C Pointer Events Level 3](https://www.w3.org/TR/pointerevents3/): pointer, cancel/capture và tương thích sự kiện; kiểm tra trình duyệt mục tiêu.
8. [W3C Gamepad](https://www.w3.org/TR/gamepad/): nút/trục và mapping. Bản tra cứu là Working Draft; kiểm tra hỗ trợ thực tế trước khi dựa vào chi tiết mới.
