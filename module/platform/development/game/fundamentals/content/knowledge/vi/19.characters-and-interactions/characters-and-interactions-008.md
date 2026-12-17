# Thiết kế tương tác với cửa, công tắc, bẫy và vật thể

> **Trọng tâm bài học:** Thiết kế cửa ảo, cần gạt, bàn đạp và ô sự kiện bằng một hợp đồng tách quan sát, yêu cầu, trạng thái và kết quả theo tick. **Nguyên tắc cốt lõi:** chỉ một owner được chốt luật; tiếp xúc và gợi ý không tự cấp quyền tương tác, còn hình ảnh/âm thanh chỉ trình bày kết quả đã được chấp nhận.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại dữ liệu thành quan sát tiếp xúc, yêu cầu tương tác, trạng thái lâu dài và sự kiện đã xảy ra; không trộn bốn thứ vào một callback.
- Thiết kế khác biệt giữa công tắc giữ trạng thái, bàn đạp giữ theo điều kiện, vật thể di chuyển và ô kích hoạt theo cạnh vào.
- Chuẩn hóa nhiều collider của một thực thể thành một thành viên tiếp xúc để tránh đếm tải trọng hoặc hiệu ứng nhiều lần.
- Định nghĩa thứ tự xử lý theo tick và kiểm tra lại điều kiện tại thời điểm chấp nhận yêu cầu.
- Tách ý định mở cửa khỏi trạng thái cửa ảo thực tế, xử lý việc vùng cửa còn có thực thể mà không tạo chuyển trạng thái mâu thuẫn.
- Xây dựng kiểm thử lặp lại được cho kích hoạt trùng, input cũ, tải checkpoint, đổi scene và dữ liệu không hợp lệ.

Một câu đố có thể chỉ gồm một cần gạt, một thùng và một cánh cửa ảo nhưng vẫn gặp nhiều lỗi khó tái hiện: cửa đổi trạng thái hai lần vì một nút bấm, thùng đã rời bàn đạp mà cửa không đóng, tải lại màn khiến ô sự kiện kích hoạt ngay, hoặc tiếng mở cửa phát dù yêu cầu tương tác đã bị từ chối.

Vấn đề chung không phải là thiếu một callback va chạm. Đó là chưa định nghĩa rõ **ai quan sát, ai quyết định, ai giữ trạng thái và ai chỉ trình bày kết quả**. Bài này xây dựng những ranh giới đó bằng một mô hình câu đố tự chứa.

Phạm vi ví dụ là trò chơi giải đố không bạo lực: robot làm vườn, thùng hàng, cần gạt, cửa ảo và ô màu đặt bộ đếm điểm về 0. Từ “bẫy” trong tiêu đề được dùng theo nghĩa **ô có hiệu ứng bất lợi hư cấu trong luật chơi**, không mô tả thiết bị, cơ cấu hay tình huống ngoài đời. Mã không điều khiển cửa hoặc thiết bị vật lý.

## 1. Bối cảnh và kiến thức chuẩn bị

Kiến thức đầu vào: biến và hàm JavaScript, mảng/tập hợp, điều kiện Boolean, vòng lặp cập nhật, khác biệt cơ bản giữa trigger và collider phản hồi vật lý. Mã sử dụng Node.js có hỗ trợ JavaScript hiện đại như object spread và `Object.hasOwn`; không cần thư viện bên ngoài. Không cần cài engine để chạy phần mô hình.

Đây là kiến thức nền tảng của phát triển trò chơi. Các thao tác dựng hình, phát âm thanh, mô phỏng vật lý và đọc thiết bị đầu vào được đặt sau adapter. Chạy kiểm thử mô hình không chứng minh các adapter đó đúng trong một engine cụ thể.

## 2. Bốn loại dữ liệu không nên gọi chung là “event”

### 2.1 Quan sát: thế giới đang có gì?

Ví dụ: “tại ranh giới vật lý của tick 41, thùng nằm trong vùng bàn đạp”. Đây là một **sự thật quan sát tại thời điểm lấy mẫu**, chưa tự quyết định cửa phải mở hay người chơi được cộng điểm.

Một tập quan sát tối thiểu cần trả lời:

- Thuộc scene/phiên nào?
- Được lấy sau bước vật lý nào?
- Các ID là collider, shape hay thực thể gameplay?
- Tập hợp là ảnh đầy đủ hay chỉ một phần cập nhật?
- Nếu cảm biến không cập nhật được thì đó là lỗi, dữ liệu cũ hay tập rỗng?

Tập rỗng hợp lệ nghĩa là không có ai trong vùng. Thiếu cảm biến không có nghĩa tương tự. Mô hình trong bài từ chối toàn bộ tick nếu thiếu một trường cảm biến, thay vì âm thầm đóng cửa.

### 2.2 Yêu cầu: người chơi muốn thử làm gì?

Ví dụ: “robot dùng cần gạt, số thứ tự input 7”. Yêu cầu có thể bị từ chối vì robot đã đi xa, giao diện đang chặn input, scene đã thay hoặc yêu cầu đã được xử lý.

Không gọi `ToggleDoor()` ngay khi hiển thị gợi ý. Gợi ý chỉ phản ánh điều kiện ở lần tính trước; yêu cầu phải được kiểm tra lại trên trạng thái hiện tại.

Một thao tác “đổi trạng thái” cũng không giống “đặt trạng thái”. Hai yêu cầu toggle hợp lệ liên tiếp có thể đưa cần gạt về giá trị ban đầu; hai yêu cầu set-on hợp lệ liên tiếp thì vẫn on. Chọn nghĩa trước khi chọn hàm.

### 2.3 Trạng thái: hiện giờ luật chơi ghi nhận gì?

Ví dụ:

- Cần gạt đang bật.
- Bàn đạp đang đủ tải trọng.
- Điều kiện mở cửa đang đúng.
- Cửa ảo đang hiển thị mở vì vùng đi qua chưa trống.
- Điểm câu đố hiện là 9.

Đây là nguồn để dựng lại hình ảnh sau khi tải màn. Không bắt UI phải “nghe đủ lịch sử sự kiện” mới biết cửa mở hay đóng.

### 2.4 Sự kiện kết quả: điều gì vừa được chấp nhận?

Ví dụ: `leverChanged`, `doorChanged`, `scoreReset`, `useRejected`. Chúng mô tả kết quả sau khi luật đã chạy. Chúng hữu ích cho âm thanh, caption ngắn, nhật ký hoặc hiệu ứng hình ảnh.

Một bên nghe `doorChanged` có thể phát âm thanh, nhưng **không được tự toggle trạng thái cửa lần nữa**. Nếu vừa cập nhật trạng thái rồi vừa để listener sửa lại cùng trạng thái, một hành động sẽ có nhiều tác giả.

| Loại | Ví dụ | Có thể bị từ chối? | Nên lưu như nguồn trạng thái? |
|---|---|---|---|
| Quan sát | `plate` chứa `box` | Có thể không hợp lệ về dữ liệu | Thường là runtime; tái lấy từ thế giới |
| Yêu cầu | Bot thử dùng cần gạt | Có | Không lưu như giá trị cửa |
| Trạng thái | `lever = true` | Đã qua bước xác nhận | Có, nếu là phần tiến độ cần giữ |
| Sự kiện kết quả | Cần gạt vừa đổi sang bật | Đã xảy ra trong mô hình | Không thay cho snapshot hiện tại |

“Gửi một event” không tự giải quyết vấn đề quyền sở hữu. Cần ghi rõ đó là yêu cầu hay kết quả, ai được phát và listener nào được phép làm gì.

## 3. Hợp đồng của căn phòng giải đố

### 3.1 Các đối tượng và quy tắc

Căn phòng có:

| ID | Vai trò | Tải trọng quy ước | Có làm vùng cửa ảo bị chiếm? |
|---|---|---:|---|
| `bot` | Robot do người chơi điều khiển | 1 đơn vị | Có |
| `box` | Thùng có thể được hệ thống di chuyển đưa đi | 3 đơn vị | Có |
| `flower` | Vật trang trí được đưa vào dữ liệu thử | 0 đơn vị | Không |

Bốn cảm biến logic:

- `plate`: vùng cân tải trọng của bàn đạp.
- `threshold`: vùng đi qua của cửa ảo.
- `reset`: ô màu đặt điểm về 0 khi bot **mới đi vào**.
- `lever`: vùng đủ gần và đủ điều kiện hình học để bot thử dùng cần gạt.

Tải trọng chỉ là số game-design, không phải khối lượng kilogram. Hình học được adapter cung cấp; chương trình không tự tính khoảng cách, tia nhìn hoặc va chạm liên tục.

Luật chính:

1. Bàn đạp hoạt động khi tổng tải trọng thực thể duy nhất đạt ít nhất 3.
2. Cần gạt lưu một Boolean; mỗi input mới hợp lệ làm nó đổi giá trị.
3. Cửa được yêu cầu mở khi **cần gạt bật VÀ bàn đạp hoạt động**.
4. Khi không còn yêu cầu mở nhưng vùng cửa ảo có bot hoặc thùng, mô hình giữ cửa ở trạng thái mở và đánh dấu đang chờ vùng trống.
5. Bot đi từ ngoài vào ô `reset` làm điểm thành 0 một lần cho đợt vào đó.
6. Hoa trang trí không bật bàn đạp và không giữ vùng cửa.

Luật thứ tư chỉ là lựa chọn trải nghiệm của câu đố ảo để tránh hình ảnh cửa xuất hiện xuyên avatar. Đây không phải logic điều khiển hoặc bảo đảm an toàn cho cơ cấu thật.

### 3.2 Thời gian và định danh

Mô hình dùng tick nguyên tăng liên tiếp. Gói xử lý tick kế tiếp phải có:

- `epoch`: token của lần chạy căn phòng hiện tại.
- `tick`: đúng bằng tick trước cộng 1.
- Ảnh đầy đủ của bốn tập tiếp xúc.
- Danh sách yêu cầu `uses`.
- `inputBlocked`: giao diện hoặc trạng thái chơi đang chặn tương tác hay không.

`epoch` phân biệt hai lần tải cùng một phòng. Nó không phải mật khẩu và không xác thực một client từ xa. Ứng dụng phải sinh token mới khi tái tạo phiên; không dùng lại token cũ chỉ vì đường dẫn scene giống nhau.

Một input có `actor`, `seq`, `target`. `seq` là số nguyên dương tăng từ một nguồn input cục bộ có thứ tự. Dấu mốc `lastSeq` ngăn việc xử lý lại input đã qua. Mô hình **không** là giao thức mạng, không có bộ đệm nhận gói đảo thứ tự và không hứa xử lý các yêu cầu đến muộn.

### 3.3 Invariant cần giữ

Các bất biến giúp tìm lỗi sớm:

- Một thực thể đóng góp tải trọng tối đa một lần trong cùng tập tiếp xúc.
- `plateActive` đúng khi và chỉ khi tải trọng đạt ngưỡng.
- `requestedOpen = leverOn && plateActive`.
- Cửa mở khi có yêu cầu mở hoặc đang trì hoãn đóng trong vùng còn bị chiếm.
- Điểm thuộc đoạn nguyên 0–999.
- Input sai schema không thay đổi tick, watermark hoặc trạng thái.
- Một input mới hợp lệ về cấu trúc được tiêu thụ ngay cả khi luật từ chối hành động.
- Danh sách sự kiện chỉ được công bố sau khi trạng thái tick đã hình thành đầy đủ.

Invariant không thay thế kiểm thử gameplay. Một hệ thống có thể giữ mọi Boolean nhất quán nhưng vẫn chọn luật gây khó hiểu, chẳng hạn làm cửa đóng ngay trong nhịp người chơi tưởng còn hiệu lực.

## 4. Thiết kế riêng từng loại tương tác

### 4.1 Cần gạt giữ trạng thái

Cần gạt là ví dụ latch: sau khi bot đi xa, nó vẫn bật cho tới lần dùng hợp lệ tiếp theo hoặc khi tiến độ bị đặt lại.

Nguồn thay đổi là **cạnh nhấn hành động đã ánh xạ**, không phải “phím đang giữ” ở mỗi frame. Nếu hệ thống muốn cho giữ để lặp, phải định nghĩa độ trễ đầu, nhịp lặp và cách dừng; không để frame rate tự quyết định số lần toggle.

Các bước khi nhận input:

1. Xác nhận input thuộc phiên hiện tại.
2. Xác nhận đây là số thứ tự mới.
3. Kiểm tra input không bị UI chặn.
4. Tìm đúng đối tượng còn tồn tại và còn cho phép dùng.
5. Kiểm tra lại điều kiện tiếp cận hiện tại.
6. Đổi trạng thái rồi phát kết quả.

Ở mô hình cố định, chỉ có một đối tượng cần gạt. Trong scene động, handle cần thêm generation/version cho từng đối tượng; một cái mới tái dùng tên `lever` không được nhận input dành cho cái đã bị hủy.

### 4.2 Bàn đạp giữ theo điều kiện

Bàn đạp không toggle khi nhận `enter`. Nó được **suy ra từ tập đang chồng lấn**. Điều này xử lý được hai thùng cùng đứng trên bàn: một thùng rời đi không tắt bàn nếu thùng còn lại vẫn đủ tải.

Không dùng một Boolean “có vật vào” rồi đặt false với mọi `exit`. Cũng không tăng số đếm cho mỗi collider mà không ánh xạ về thực thể. Một thùng có collider thân và collider trang trí có thể tạo hai callback.

Giữ tập thực thể hoặc giữ bộ đếm shape theo từng thực thể, tùy backend. Nếu dùng bộ đếm shape, chỉ xóa thực thể khỏi tập khi toàn bộ shape liên quan đã rời. Nếu dùng ảnh đầy đủ như ví dụ, chỉ cần chuẩn hóa bằng ID rồi tính lại.

### 4.3 Cửa ảo có ý định và phản hồi riêng

Đừng dùng một field `isOpen` cho cả ba ý nghĩa:

- Luật câu đố có cho mở không?
- Hệ thống cửa đã đạt trạng thái có thể đi qua chưa?
- Animation đang ở đâu?

Mô hình số học chỉ giữ `requested`, `open`, `blocked`. Trong engine, có thể cần máy trạng thái `Closed → Opening → Open → Closing`, kèm hủy/chuyển chiều khi ý định thay đổi. Collider của cửa phải theo hợp đồng rõ: bắt đầu cho đi qua ở ngưỡng tiến độ nào, sau bước vật lý nào, và có trì hoãn hiệu lực một tick không?

Không suy rằng sprite đã dịch sang một bên thì body vật lý cũng đã đi theo. Cũng không suy animation kết thúc là luật cho phép tiếp tục mở. Luật và trình bày cần được đồng bộ bởi một owner, không cùng sửa field tùy hứng.

### 4.4 Thùng và vật thể di chuyển

Câu đố chỉ đọc vị trí thùng sau khi hệ thống di chuyển của thùng đã giải quyết xong tick đó. Nó không tự `teleport` thùng để làm cho bàn đạp đúng.

Việc đẩy, kéo hoặc cầm thùng thuộc một hệ riêng:

- Ai giữ quyền điều khiển khi bot cầm thùng?
- Đặt xuống có phải tìm vị trí hợp lệ không?
- Thùng bị hủy hoặc cất vào kho có được gỡ khỏi tập tiếp xúc?
- Tải checkpoint khôi phục vị trí trước hay sau khi dựng lại các vùng cảm biến?

Bài này không triển khai solver đẩy thùng. Nó chỉ cho thấy câu đố cần một ảnh tiếp xúc hợp lệ từ solver đó. Nếu thùng bị di chuyển trong khi đang duyệt listener của bàn đạp, kết quả phụ thuộc thứ tự callback có thể xuất hiện.

### 4.5 Ô đặt lại điểm theo cạnh vào

Ô `reset` phân biệt:

- **Enter**: trước không chứa bot, hiện có bot.
- **Stay**: trước và hiện đều có bot.
- **Exit**: trước có bot, hiện không có.
- **Baseline**: vừa tải scene và đang thiết lập tập ban đầu, chưa xem là bot mới bước vào.

Luật trong bài kích hoạt trên enter. Stay không phát thêm sự kiện. Sau khi bot rời rồi quay lại, nó được kích hoạt lần nữa, kể cả điểm đã là 0. Sự kiện khi đó mô tả bot đi vào vùng, không hứa rằng giá trị điểm chắc chắn giảm.

Một ô kích hoạt có thời gian chờ sẽ cần thêm `readyAtTick`; một ô chỉ dùng một lần sẽ cần field bền vững `consumed`. Không lấy cơ chế chống trùng input của cần gạt làm cơ chế hồi ô, vì chúng biểu diễn hai loại vòng đời khác nhau.

## 5. Từ callback đến ảnh tiếp xúc nhất quán

Trong một engine, callback thường chỉ đưa một phần thay đổi. Mô hình nghiệp vụ trong bài lại nhận ảnh đầy đủ. **Adapter phải chịu trách nhiệm chuyển đổi**, không được truyền riêng các `enter` của tick rồi gọi chúng là “danh sách đang ở trong”.

Hai cách triển khai:

| Cách | Điểm mạnh | Điều phải kiểm soát |
|---|---|---|
| Duy trì tập bằng enter/exit | Ít truy vấn lại khi cảnh lớn | Hủy đối tượng, nhiều shape, callback bỏ lỡ, enable/disable |
| Truy vấn lại tập ở ranh giới vật lý | Dễ đối chiếu và khôi phục baseline | Chi phí, giới hạn buffer, thời điểm kết quả có hiệu lực |

Có thể dùng cách thứ nhất cho runtime và đối chiếu định kỳ bằng cách thứ hai. Nhưng đối chiếu không được phát lại các hiệu ứng enter một cách mù quáng. Đó là sửa trạng thái quan sát, không phải người chơi thực hiện thêm một hành động.

Theo tài liệu `Area2D`, danh sách overlap của Godot được cập nhật theo bước vật lý chứ không tức thời ngay sau lệnh dịch chuyển. Vì vậy adapter phải chọn ranh giới lấy mẫu phù hợp và kiểm thử trên phiên bản engine đang dùng; không gọi một truy vấn ngay sau teleport rồi mặc định đó là kết quả mới. [Tài liệu Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html).

### 5.1 Mất đối tượng không nên biến thành lỗi thoát vô hạn

Nếu một thùng biến mất mà không có `exit` theo cách hệ thống mong đợi, tập cache có thể giữ ID mãi. Cần một đường cleanup theo lifecycle hoặc một ảnh đối chiếu hợp lệ.

Không nên “chữa” bằng cách cho mọi entry tự hết hạn sau vài frame. Một thùng đứng yên thật sự cũng có thể không phát callback mới. Hết hạn quan sát chỉ hợp lý nếu hợp đồng adapter định nghĩa heartbeat hoặc tuổi dữ liệu tối đa và biết xử lý khi dữ liệu quá cũ.

### 5.2 Nhiều shape và identity

Một shape ID mô tả phần hình học; một entity ID mô tả vật thể theo luật game. Vùng cửa có thể cần kiểm tra mọi body có thể chắn đường, trong khi bàn đạp chỉ cần mỗi thực thể có trọng lượng.

Phép khử trùng `new Set(ids)` ở ví dụ chỉ đúng vì adapter đã ánh xạ shape sang ID thực thể. Không đưa thẳng hai số shape khác nhau vào tập rồi tưởng đã hết trùng.

Mô hình cũng giới hạn dữ liệu thô 16 ID cho mỗi cảm biến. Nếu backend trả nhiều hơn, đó là lỗi/cảnh quá tải cần xử lý, không được cắt ngẫu nhiên rồi coi tập còn lại là đầy đủ.

## 6. Thứ tự tick và đường truyền sự kiện

Mỗi tick của ví dụ có một lịch cố định:

1. Kiểm tra schema, phiên, tick và giới hạn.
2. Chuẩn hóa ảnh tiếp xúc; không sửa snapshot đầu vào.
3. Tính lại trạng thái bàn đạp.
4. Sắp yêu cầu theo actor rồi số thứ tự, xử lý yêu cầu mới và kiểm tra lại điều kiện.
5. Xử lý cạnh bot đi vào ô đặt lại điểm.
6. Tính cửa **một lần** từ kết quả cuối cùng của cần gạt, bàn đạp và vùng cửa.
7. Chốt state mới rồi công bố danh sách sự kiện kết quả.

```mermaid
flowchart TD
    A["Ảnh tiếp xúc và input của tick"] --> B{"Schema, epoch, tick hợp lệ?"}
    B -- "Không" --> X["Giữ nguyên state; không phát sự kiện"]
    B -- "Có" --> C["Khử trùng ID và chuẩn hóa thứ tự"]
    C --> D["Tính bàn đạp theo tổng tải trọng"]
    D --> E["Xử lý input mới theo thứ tự"]
    E --> F{"Còn gần, đúng đích, không bị UI chặn?"}
    F -- "Không" --> G["Ghi kết quả từ chối; tiêu thụ seq mới"]
    F -- "Có" --> H["Đổi cần gạt trong state nháp"]
    G --> I["Xét cạnh vào ô reset"]
    H --> I
    I --> J["Suy ra ý định cửa và trì hoãn đóng ảo"]
    J --> K["Chốt state và gắn ID sự kiện"]
    K --> L["UI, âm thanh, hiệu ứng chỉ đọc kết quả"]
```

Sơ đồ mô tả thuật toán, không phải thứ tự callback mặc định của một engine. Nếu dùng Unity, cần xem vòng đời và thứ tự hàm của đúng phiên bản; một tick vật lý, render frame và callback của nhiều object không mặc nhiên là cùng một giao dịch nghiệp vụ. [Thứ tự hàm sự kiện Unity](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order).

### 6.1 Vì sao giải cửa ở cuối?

Giả sử hai input mới hợp lệ cùng tick làm cần gạt bật rồi tắt. Nếu callback của mỗi input lập tức mở/đóng cửa, có thể phát hai tiếng và gửi hai lệnh collider trong một bước. Nếu luật muốn phản ứng theo trạng thái cuối tick, giải cửa một lần sẽ không phát thay đổi cửa trung gian.

Điều này không có nghĩa luôn phải gộp mọi sự kiện. Hai thao tác cần gạt đã được chấp nhận vẫn là hai kết quả input. Phần trình bày có thể gộp âm thanh, nhưng không được sửa lại việc hai thao tác đã xảy ra.

### 6.2 Không để event bus tạo đệ quy vô hạn

Đường truyền nên có hướng:

**Quan sát + yêu cầu → bộ luật → trạng thái/kết quả → trình bày.**

Nếu listener âm thanh lại phát lệnh toggle, và listener toggle lại phát âm thanh, vòng lặp không còn ranh giới tick. Với câu đố nhiều cổng logic, chọn một trong các chính sách:

- Đồ thị phụ thuộc không chu kỳ, đánh giá theo thứ tự đã kiểm tra.
- Mạch có nhớ, mỗi liên kết phản ánh trạng thái tick trước.
- Solver lặp có giới hạn và tiêu chí hội tụ rõ.

Không mở rộng vòng `while(queue.length)` vô hạn và hy vọng mạch tự dừng. Ví dụ này chỉ có một phương trình cửa, không có mạng cổng logic tổng quát.

## 7. Ví dụ hoàn chỉnh: mở cửa nhà kính ảo

### 7.1 Dữ kiện đầu vào

Trạng thái ban đầu:

- Phiên `garden-A`, tick 0, cần gạt tắt, bàn đạp không hoạt động.
- Điểm 9, cửa đóng, mọi tập tiếp xúc rỗng.
- Dữ liệu tick được cung cấp theo đúng ranh giới vật lý của mô hình.
- Chỉ bot có thể gửi yêu cầu dùng cần gạt; thùng và hoa không phát input.

Chuỗi thao tác:

| Tick | `plate` | `threshold` | `reset` | `lever` | Yêu cầu |
|---:|---|---|---|---|---|
| 1 | `box, box` | Rỗng | Rỗng | `bot` | Bot dùng cần gạt, seq 1 |
| 2 | Rỗng | `bot` | Rỗng | `bot` | Không |
| 3 | Rỗng | Rỗng | `bot` | Rỗng | Không |
| 4 | Rỗng | Rỗng | `bot` | Rỗng | Không |

Hai ID `box` ở tick 1 mô phỏng nhiều shape của cùng thùng. Chúng không phải hai thùng.

### 7.2 Kết quả cần quan sát

- Tick 1: bàn đạp đủ 3 đơn vị, cần gạt bật, cửa yêu cầu mở và đang mở.
- Tick 2: bàn đạp không hoạt động; yêu cầu mở mất. Cửa vẫn mở trong mô hình vì bot còn ở vùng cửa; `blocked = true`.
- Tick 3: vùng cửa trống nên cửa đóng. Bot mới vào ô reset nên điểm thành 0.
- Tick 4: bot vẫn ở ô reset; không phát thêm `scoreReset`.

Thứ tự kết quả:

| Tick | Danh sách loại sự kiện |
|---:|---|
| 1 | `plateChanged`, `leverChanged`, `doorChanged` |
| 2 | `plateChanged`, `doorChanged` |
| 3 | `scoreReset`, `doorChanged` |
| 4 | Không |

Checkpoint tiến độ sau tick 4 chỉ chứa schema 1, cần gạt bật và điểm 0. Trạng thái overlap phải được thiết lập lại sau khi khôi phục thế giới, không sao chép như thể các body hiện vẫn ở vị trí cũ.

### 7.3 Những quyết định thiết kế đáng chú ý

**Dùng ảnh đầy đủ thay vì callback sửa trực tiếp state:** bài tách thuật toán câu đố khỏi engine, khiến kiểm thử lặp lại được. Đổi lại, adapter phải bảo đảm ảnh đầy đủ và đúng thời điểm; nếu không bảo đảm được thì không được gọi `step` như đã có dữ liệu chắc chắn.

**Dùng seq và epoch thay vì giữ mọi ID đã gặp mãi mãi:** một actor có một watermark hữu hạn. Đổi lại, thuật toán chỉ phù hợp nguồn input cục bộ có thứ tự; không áp dụng nguyên xi cho nguồn mạng đến đảo thứ tự.

**Tính cửa từ cuối tick:** loại các chuyển đổi cửa trung gian không có ý nghĩa với luật đã chọn. Đổi lại, nếu muốn câu đố phản ứng trong các substep vật lý, cần mô hình substep riêng chứ không dựa vào snapshot cuối tick.

**Giữ điểm và cần gạt, tái suy ra cửa:** tránh lưu hai field có thể mâu thuẫn. Đổi lại, khôi phục checkpoint phải có giai đoạn đồng bộ hình học trước khi cho người chơi tiếp tục input.

**Chỉ reset trên cạnh vào:** không phát hiệu ứng mỗi tick đang đứng trên ô. Đổi lại, loading baseline phải được phân biệt với một lần bước vào thật.

**Không để mô hình điều khiển vật lý:** các thử nghiệm số học nhanh và xác định, nhưng không chứng minh collider trong engine không xuyên, animation đúng hoặc âm thanh không trùng ở backend.

## 8. Chương trình JavaScript tự chứa

Sao chép toàn bộ khối sau vào một tệp thử nghiệm, chẳng hạn `puzzle.mjs`, rồi chạy `node puzzle.mjs`. Chương trình không truy cập mạng, không đọc tài nguyên ngoài và không cần asset.

`contacts` là dữ liệu giả lập đã được quan sát; không phải thuật toán truy vấn collision. `step` là hàm thuần theo hợp đồng: nhận state cũ và một gói tick, trả state/kết quả mới hoặc từ chối toàn gói. Trạng thái trả về được đóng băng sâu để phát hiện việc sửa nhầm trong chế độ strict.

Các ID thực thể/cảm biến được cố định có chủ đích để bài tập trung vào thứ tự và quyền sở hữu. Scene động cần registry và generation bổ sung.

```javascript
"use strict";

// Run with: node puzzle.mjs (no engine or packages needed).
const SENSOR_IDS = Object.freeze(["plate", "threshold", "reset", "lever"]);
const ENTITY = Object.freeze({
  bot: Object.freeze({ kind: "actor", weight: 1, solid: true }),
  box: Object.freeze({ kind: "crate", weight: 3, solid: true }),
  flower: Object.freeze({ kind: "decoration", weight: 0, solid: false })
});
const MAX_USES = 8;
const MAX_CONTACTS = 16;
const PLATE_WEIGHT = 3;
const clone = value => JSON.parse(JSON.stringify(value));
function freeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    Object.values(value).forEach(freeze);
    Object.freeze(value);
  }
  return value;
}
function demand(condition, message) {
  if (!condition) throw new Error(message);
}
function plain(value) {
  return value !== null && typeof value === "object"
    && Object.getPrototypeOf(value) === Object.prototype;
}
function exactKeys(value, keys) {
  return plain(value)
    && Object.keys(value).sort().join(",") === [...keys].sort().join(",");
}
function validEpoch(epoch) {
  return typeof epoch === "string" && epoch.length > 0 && epoch.length <= 64;
}
function emptyContacts() {
  return { plate: [], threshold: [], reset: [], lever: [] };
}
function contactsOf(input) {
  demand(exactKeys(input, SENSOR_IDS), "contacts_schema");
  const output = {};
  for (const sensor of SENSOR_IDS) {
    const ids = input[sensor];
    demand(Array.isArray(ids) && ids.length <= MAX_CONTACTS, "contacts_limit");
    for (const id of ids) {
      demand(typeof id === "string" && Object.hasOwn(ENTITY, id),
        "unknown_entity");
    }
    output[sensor] = [...new Set(ids)].sort();
  }
  return output;
}
function pressure(contacts) {
  return contacts.plate.reduce((sum, id) => sum + ENTITY[id].weight, 0);
}
function doorFor(lever, plate, contacts) {
  const requested = lever && plate;
  const occupied = contacts.threshold.some(id => ENTITY[id].solid);
  // This policy is for a VIRTUAL puzzle gate only.
  const blocked = !requested && occupied;
  return { requested, open: requested || blocked, blocked };
}
function initial(epoch = "garden-A") {
  demand(validEpoch(epoch), "epoch_schema");
  const contacts = emptyContacts();
  return freeze({
    epoch, tick: 0, revision: 0, lever: false, plate: false,
    door: doorFor(false, false, contacts),
    points: 9, contacts, lastSeq: { bot: 0 }
  });
}
function packet(state, patch = {}) {
  return {
    epoch: state.epoch, tick: state.tick + 1,
    contacts: emptyContacts(), uses: [], inputBlocked: false, ...patch
  };
}
function request(seq, target = "lever") {
  return { actor: "bot", seq, target };
}
function validatePacket(state, input) {
  demand(exactKeys(input,
    ["epoch", "tick", "contacts", "uses", "inputBlocked"]), "packet_schema");
  demand(input.epoch === state.epoch, "wrong_epoch");
  demand(Number.isSafeInteger(input.tick)
    && input.tick === state.tick + 1, "wrong_tick");
  demand(typeof input.inputBlocked === "boolean", "input_schema");
  const contacts = contactsOf(input.contacts);
  demand(Array.isArray(input.uses) && input.uses.length <= MAX_USES,
    "uses_limit");
  const identities = new Map();
  for (const use of input.uses) {
    demand(exactKeys(use, ["actor", "seq", "target"]), "use_schema");
    demand(Object.hasOwn(ENTITY, use.actor)
      && ENTITY[use.actor].kind === "actor", "unknown_actor");
    demand(Number.isSafeInteger(use.seq) && use.seq > 0, "seq_schema");
    demand(typeof use.target === "string" && use.target.length > 0
      && use.target.length <= 32, "target_schema");
    const key = use.actor + ":" + use.seq;
    demand(!identities.has(key) || identities.get(key) === use.target,
      "conflicting_seq");
    identities.set(key, use.target);
  }
  // Local ordered source only; not a network reorder buffer.
  const uses = input.uses.map(use => ({ ...use })).sort((a, b) =>
    (a.actor < b.actor ? -1 : a.actor > b.actor ? 1 : 0) || a.seq - b.seq);
  return { contacts, uses };
}
function step(state, input) {
  let accepted;
  try {
    demand(Number.isSafeInteger(state.tick + 1), "tick_exhausted");
    demand(Number.isSafeInteger(state.revision + 1), "revision_exhausted");
    accepted = validatePacket(state, input);
  } catch (error) {
    return freeze({ ok: false, error: error.message, state, events: [] });
  }
  const next = clone(state);
  const events = [];
  next.tick = input.tick;
  next.revision += 1;
  next.contacts = accepted.contacts;
  next.plate = pressure(next.contacts) >= PLATE_WEIGHT;
  if (next.plate !== state.plate) {
    events.push({ type: "plateChanged", active: next.plate });
  }
  for (const use of accepted.uses) {
    const reject = reason => events.push({
      type: "useRejected", actor: use.actor, seq: use.seq, reason
    });
    if (use.seq <= next.lastSeq[use.actor]) {
      reject("stale_seq");
      continue;
    }
    // Consume a structurally valid new input even if game rules reject it.
    next.lastSeq[use.actor] = use.seq;
    if (input.inputBlocked) { reject("input_blocked"); continue; }
    if (use.target !== "lever") { reject("unavailable"); continue; }
    if (!next.contacts.lever.includes(use.actor)) {
      reject("out_of_range"); continue;
    }
    next.lever = !next.lever;
    events.push({
      type: "leverChanged", active: next.lever,
      actor: use.actor, seq: use.seq
    });
  }
  const enteredReset = next.contacts.reset.includes("bot")
    && !state.contacts.reset.includes("bot");
  if (enteredReset) {
    const before = next.points;
    next.points = 0;
    events.push({ type: "scoreReset", actor: "bot", before });
  }
  next.door = doorFor(next.lever, next.plate, next.contacts);
  if (JSON.stringify(next.door) !== JSON.stringify(state.door)) {
    events.push({ type: "doorChanged", ...next.door });
  }
  const tagged = events.map((event, index) => ({
    id: state.epoch + ":" + input.tick + ":" + index, ...event
  }));
  return freeze({ ok: true, error: null, state: next, events: tagged });
}
function save(state) {
  // Crate transforms belong to the external world/physics checkpoint.
  return freeze({ schema: 1, lever: state.lever, points: state.points });
}
function restore(epoch, saved, baseline) {
  demand(exactKeys(saved, ["schema", "lever", "points"]), "save_schema");
  demand(saved.schema === 1 && typeof saved.lever === "boolean", "save_schema");
  demand(Number.isSafeInteger(saved.points)
    && saved.points >= 0 && saved.points <= 999, "points_schema");
  const next = clone(initial(epoch));
  next.contacts = contactsOf(baseline);
  next.lever = saved.lever;
  next.points = saved.points;
  next.plate = pressure(next.contacts) >= PLATE_WEIGHT;
  next.door = doorFor(next.lever, next.plate, next.contacts);
  // Establish a baseline; do not replay "enter" or presentation events.
  return freeze(next);
}

// The tests use synthetic contact snapshots, not actual collision queries.
let checks = 0;
function check(condition, label = "check") {
  checks += 1;
  if (!condition) throw new Error("FAIL: " + label);
}
function equal(actual, expected, label) {
  check(JSON.stringify(actual) === JSON.stringify(expected), label);
}
function mustThrow(operation, expected) {
  let observed = "";
  try { operation(); } catch (error) { observed = error.message; }
  equal(observed, expected, "expected rejection");
}
function run(state, patch = {}) {
  const result = step(state, packet(state, patch));
  check(result.ok, result.error);
  return result;
}
function verifyInvariants(state) {
  equal(state.plate, pressure(state.contacts) >= 3, "plate invariant");
  equal(state.door.requested, state.lever && state.plate, "request invariant");
  equal(state.door.open, state.door.requested || state.door.blocked,
    "open invariant");
  if (state.door.blocked) {
    check(!state.door.requested
      && state.contacts.threshold.some(id => ENTITY[id].solid),
      "blocked invariant");
  }
  check(state.points >= 0 && state.points <= 999, "bounded points");
  for (const sensor of SENSOR_IDS) {
    equal(state.contacts[sensor], [...new Set(state.contacts[sensor])].sort(),
      "canonical contacts");
  }
}
const trace = [];
let state = initial();
let result = run(state, {
  contacts: { plate: ["box", "box"], threshold: [], reset: [], lever: ["bot"] },
  uses: [request(1)]
});
trace.push(result.events.map(event => event.type));
equal(result.state.door, { requested: true, open: true, blocked: false },
  "plate plus lever opens gate");
equal(pressure(result.state.contacts), 3, "two shapes are one crate");
state = result.state;
result = run(state, {
  contacts: { plate: [], threshold: ["bot"], reset: [], lever: ["bot"] }
});
trace.push(result.events.map(event => event.type));
equal(result.state.door, { requested: false, open: true, blocked: true },
  "virtual gate defers closing while occupied");
state = result.state;
result = run(state, {
  contacts: { plate: [], threshold: [], reset: ["bot"], lever: [] }
});
trace.push(result.events.map(event => event.type));
equal(result.state.points, 0, "reset tile entry");
equal(result.state.door, { requested: false, open: false, blocked: false },
  "gate closes after clearance");
state = result.state;
result = run(state, { contacts: clone(state.contacts) });
equal(result.events, [], "stay is not a new entry");
check(result.state !== state && state.tick === 3, "pure state update");
verifyInvariants(result.state);
const checkpoint = save(result.state);
equal(checkpoint, { schema: 1, lever: true, points: 0 }, "save projection");

const baseline = {
  plate: ["box"], threshold: [], reset: ["bot"], lever: ["bot"]
};
let restored = restore("garden-B", checkpoint, baseline);
equal(restored.points, 0, "restore points");
equal(restored.door.open, true, "derive gate after restore");
result = run(restored, { contacts: baseline });
equal(result.events, [], "baseline avoids phantom reset");
restored = result.state;
const oldEpoch = step(restored, { ...packet(restored), epoch: "garden-A" });
check(!oldEpoch.ok && oldEpoch.error === "wrong_epoch", "old scene input");
equal(oldEpoch.state, restored, "old epoch leaves state unchanged");

let local = initial("local");
result = run(local, {
  contacts: { ...emptyContacts(), lever: ["bot"], plate: ["box"] },
  uses: [request(2), request(1), request(2)]
});
equal(result.events.map(event => event.type),
  ["plateChanged", "leverChanged", "leverChanged", "useRejected"],
  "ordered toggles and duplicate; no gate flicker");
equal(result.state.lever, false, "two accepted toggles cancel logically");
equal(result.state.lastSeq.bot, 2, "sequence watermark");
local = result.state;
result = run(local, {
  contacts: { ...emptyContacts(), lever: ["bot"] },
  uses: [request(1), request(3, "gone")]
});
equal(result.events.filter(e => e.type === "useRejected").map(e => e.reason),
  ["stale_seq", "unavailable"], "stale and unknown target");
equal(result.state.lastSeq.bot, 3, "rejected new input consumed");
local = result.state;
result = run(local, { uses: [request(4)] });
check(result.events.some(e => e.reason === "out_of_range"), "revalidate range");
local = result.state;
result = run(local, {
  contacts: { ...emptyContacts(), lever: ["bot"] },
  uses: [request(5)], inputBlocked: true
});
check(result.events.some(e => e.reason === "input_blocked"), "UI block");
equal(result.state.lever, false, "UI blocked no toggle");

const unchanged = result.state;
const badPackets = [
  { ...packet(unchanged), tick: unchanged.tick },
  { ...packet(unchanged), contacts: { plate: [] } },
  { ...packet(unchanged), contacts: {
      ...emptyContacts(), plate: ["ghost"] } },
  { ...packet(unchanged), uses: Array.from({ length: 9 }, () => request(6)) },
  { ...packet(unchanged), uses: [{ actor: "box", seq: 6, target: "lever" }] },
  { ...packet(unchanged), uses: [request(NaN)] },
  { ...packet(unchanged), inputBlocked: 1 },
  { ...packet(unchanged), extra: true },
  { ...packet(unchanged), uses: [request(6), request(6, "gone")] }
];
for (const bad of badPackets) {
  const failure = step(unchanged, bad);
  check(!failure.ok, "bad packet rejected");
  check(failure.state === unchanged, "same state on reject");
  equal(failure.events, [], "no side effects on reject");
}
mustThrow(() => restore("x",
  { schema: 1, lever: true, points: -1 }, emptyContacts()), "points_schema");
mustThrow(() => restore("x",
  { schema: 2, lever: true, points: 9 }, emptyContacts()), "save_schema");

const subsets = [];
for (let bits = 0; bits < 8; bits += 1) {
  subsets.push(["bot", "box", "flower"].filter((_, index) =>
    (bits & (1 << index)) !== 0));
}
for (const plate of subsets) {
  for (const threshold of subsets) {
    for (const lever of [false, true]) {
      const seed = restore("matrix", { schema: 1, lever, points: 9 },
        emptyContacts());
      const contacts = { ...emptyContacts(), plate, threshold };
      const a = run(seed, { contacts });
      const weight = plate.includes("box") ? 3 : plate.includes("bot") ? 1 : 0;
      equal(a.state.plate, weight >= 3, "independent plate oracle");
      const desired = lever && weight >= 3;
      const occupied = threshold.includes("bot") || threshold.includes("box");
      equal(a.state.door.open, desired || occupied, "independent gate oracle");
      verifyInvariants(a.state);
      const shuffled = Object.fromEntries(SENSOR_IDS.map(id =>
        [id, [...contacts[id]].reverse().flatMap(entity => [entity, entity])]));
      const b = run(seed, { contacts: shuffled });
      equal(a, b, "shape duplicate/order does not change outcome");
    }
  }
}
let repeat = initial("repeat");
for (let tick = 1; tick <= 240; tick += 1) {
  const inside = tick % 4 < 2;
  const contacts = {
    plate: tick % 3 ? ["box"] : ["flower"],
    threshold: tick % 5 ? [] : ["bot"],
    reset: inside ? ["bot"] : [], lever: ["bot"]
  };
  const input = packet(repeat, {
    contacts, uses: tick % 7 ? [] : [request(tick)]
  });
  const before = JSON.stringify(repeat);
  const a = step(repeat, input);
  const b = step(repeat, input);
  check(a.ok, "replay accepted from same old state");
  equal(a, b, "same input yields same facts and IDs");
  equal(JSON.stringify(repeat), before, "input state untouched");
  verifyInvariants(a.state);
  check(a.events.length <= MAX_USES + 3, "bounded per-tick facts");
  const ids = a.events.map(e => e.id);
  equal(ids.length, new Set(ids).size, "unique IDs within tick");
  repeat = a.state;
}
console.log(JSON.stringify({
  checks, trace, checkpoint,
  final: {
    tick: repeat.tick, lever: repeat.lever,
    plate: repeat.plate, door: repeat.door, points: repeat.points
  }
}, null, 2));

```

## 9. Đọc kết quả và hiểu phạm vi kiểm thử

Kết quả chuẩn của chương trình:

```json
{
  "checks": 4955,
  "trace": [
    ["plateChanged", "leverChanged", "doorChanged"],
    ["plateChanged", "doorChanged"],
    ["scoreReset", "doorChanged"]
  ],
  "checkpoint": {
    "schema": 1,
    "lever": true,
    "points": 0
  },
  "final": {
    "tick": 240,
    "lever": false,
    "plate": false,
    "door": {
      "requested": false,
      "open": true,
      "blocked": true
    },
    "points": 0
  }
}
```

`final` thuộc chuỗi kiểm thử 240 tick độc lập ở cuối, không phải tiếp tục bảng bốn tick của ca nhà kính. Hai kịch bản dùng state riêng; không cộng dồn điểm hay tick giữa chúng. Ở cuối chuỗi dài, cửa ảo vẫn mở dù không có yêu cầu mở vì tick 240 đặt bot trong vùng cửa.

### 9.1 Các lớp bằng chứng

Chương trình kiểm tra:

- Ví dụ mở cửa, thùng nhiều shape, trì hoãn đóng và reset theo cạnh vào.
- Khôi phục baseline mà không phát lại hiệu ứng.
- Input trùng, input mới bị từ chối nhưng được tiêu thụ, input từ phiên cũ.
- Schema thiếu trường, actor không đúng loại, danh sách quá giới hạn, tick sai và input có cùng seq nhưng payload xung đột trong một gói.
- Ma trận các tập tiếp xúc, nhiều trạng thái cần gạt và thứ tự shape khác nhau.
- Tính lặp lại của cùng state/input, bất biến và giới hạn số sự kiện.

Con số 4.955 là số lần gọi hàm kiểm tra trong mô hình, không phải số tình huống người chơi độc lập. Kiểm tra lại cùng invariant qua nhiều tick là hữu ích nhưng không thay cho độ bao phủ tình huống. Không gọi đây là kết quả benchmark, chứng nhận engine hoặc chứng nhận chất lượng trải nghiệm.

Các phần **chưa** được chương trình kiểm chứng:

- Engine có thật sự trả đúng snapshot ở tick mong muốn không.
- Collider/thùng/cửa ảo có chuyển động như dự kiến không.
- Camera, animation, caption và âm thanh có đồng bộ hay không.
- Một vật thể đi xuyên vùng rất nhanh giữa hai mẫu có được phát hiện không.
- Mạch logic có nhiều vòng phụ thuộc, nhiều actor hoặc nhiều scene chạy đồng thời.
- Độ dễ hiểu, khả năng tiếp cận và cảm giác điều khiển với người chơi thật.

### 9.2 Phân biệt lỗi cấu trúc và từ chối gameplay

Một gói thiếu `threshold` trả `ok: false`, không tăng tick, không tiêu thụ seq và không phát sự kiện. Đó là lỗi đầu vào của adapter. Điều phối viên phải sửa hoặc tái lấy dữ liệu, rồi thử lại **tick đó**. Không tự bỏ qua tick mà vẫn gửi số tiếp theo.

Một yêu cầu seq mới nhưng bot không ở vùng cần gạt vẫn nằm trong gói hợp lệ. Tick được chốt; `lastSeq` tiến lên và có `useRejected` với lý do `out_of_range`. Bot đi gần lại không làm yêu cầu cũ tự hồi sinh. Người chơi cần một hành động mới.

Sự khác biệt này ngăn hai lỗi trái ngược:

- Giữ input bị từ chối mãi trong queue, khiến bot tự dùng cần gạt khi vừa bước lại gần.
- Tiêu thụ seq của cả gói lỗi cấu trúc trước khi bất kỳ tick nào được chốt, khiến input hợp lệ bị mất khi adapter gửi lại.

Không phải dự án nào cũng cần từ chối toàn gói. Có thể chọn loại riêng phần tử sai, nhưng cần hợp đồng, log và kiểm thử khác. Bài chọn toàn gói để minh họa tính nguyên tử ở ranh giới mô hình, không khẳng định đây là chính sách duy nhất.

### 9.3 Tính nguyên tử ở đây đến đâu?

`step` xây state nháp và danh sách kết quả trong bộ nhớ, không gọi âm thanh hoặc physics backend. Nếu gói sai ngay bước đầu, không có gì được công bố.

Điều đó **không** tạo giao dịch nguyên tử xuyên engine, ổ đĩa và thiết bị âm thanh. Khi đưa vào ứng dụng, owner cần chốt state trước rồi phân phối kết quả bằng một chính sách lỗi rõ ràng. Listener âm thanh lỗi không được làm rollback riêng cần gạt trong khi UI đã hiển thị kết quả khác.

Các ID như `garden-A:1:2` là định danh ổn định trong luồng mô hình này. Nếu thực thi lại cùng tick từ cùng state cũ, danh sách ID sẽ giống nhau. Nếu phát lại danh sách đó hai lần tới backend, backend vẫn có thể phát âm thanh hai lần. Muốn chống trùng ở lớp trình bày cần một cursor hoặc bộ nhớ khử trùng có vòng đời/giới hạn, không tự nhận “exactly once” chỉ vì đã thêm `id`.

## 10. Nối mô hình vào engine

### 10.1 Các thành phần nên tách

Một cấu trúc gọn có thể gồm:

1. **Input collector**: chuyển hành động đã ánh xạ thành cạnh nhấn, gắn seq và epoch.
2. **Contact adapter**: ánh xạ body/shape sang entity, duy trì hoặc truy vấn overlap tại ranh giới đã chọn.
3. **Puzzle authority**: gọi bộ luật một lần mỗi tick và nắm state chuẩn.
4. **World adapter**: áp dụng trạng thái cửa ảo theo chính sách collider/animation của engine.
5. **Presentation adapter**: đọc snapshot và kết quả để cập nhật biểu tượng, caption, âm thanh.
6. **Lifecycle owner**: tải, dừng, bỏ đăng ký, dựng baseline và bắt đầu phiên mới.

Một scene nhỏ có thể triển khai các vai trò trong vài script, không cần mỗi vai trò là một class. Điều quan trọng là ai được ghi dữ liệu và thứ tự giao nhau, không phải số lớp.

### 10.2 Godot

`Area2D` phù hợp để phát hiện vùng chồng lấn; tín hiệu kiểu body và kiểu shape cung cấp mức định danh khác nhau. Cần chọn một mức rồi ánh xạ nhất quán, không cộng cả hai đường như hai vật độc lập. Khả năng phát hiện còn phụ thuộc cấu hình theo loại đối tượng và layer/mask. [Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html).

Signals có thể chuyển kết quả từ owner sang bên trình bày mà không bắt hai node gọi trực tiếp lẫn nhau. Tuy nhiên signal không tự quy định quyền sửa state hoặc chống đăng ký hai lần; các ranh giới đó vẫn do ứng dụng đặt. [Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html).

Khi hủy một nhánh scene, phải tính cả object con và dữ liệu ngoài node tree. Một tập ID trong service độc lập không tự biến mất chỉ vì node đã bị xóa. Ghép cleanup vào vòng đời owner và loại callback thuộc phiên cũ trước khi dùng lại dữ liệu. [Node lifecycle](https://docs.godotengine.org/en/stable/classes/class_node.html).

Các đoạn trên là hướng dẫn kiến trúc, không phải đoạn GDScript đã chạy thử trong dự án Godot. Khóa phiên bản tài liệu và dùng scene tối thiểu để xác minh thứ tự thực tế.

### 10.3 Unity

`OnTriggerEnter` là tín hiệu quan sát tương tác collider của backend, không phải hàm quyết định toàn bộ câu đố. Cần kiểm tra điều kiện cấu hình collider/body trong tài liệu đúng phiên bản, rồi đưa dữ liệu quan sát sang adapter trước khi bộ luật xử lý. [Collider.OnTriggerEnter](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/collider/ontriggerenter).

Tách các cập nhật phụ thuộc vật lý khỏi trình bày theo render frame, và đặt một điểm gọi bộ luật có chủ đích. Không giả định tất cả script trên các GameObject sẽ tự chạy theo thứ tự phụ thuộc mong muốn chỉ vì được đặt gần nhau trong hierarchy. [Event function execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order).

Bài không cung cấp hay xác nhận một prefab Unity đã hoạt động. Cần kiểm tra trên engine: tiếp xúc nhiều collider, disable/destroy giữa chừng, tải scene, nhịp vật lý khác render và thay collider của cửa vào đúng giai đoạn.

### 10.4 Đặt lệnh hiệu lực ở tick nào?

Giả sử sau khi đọc vật lý tick N, puzzle đổi `door.open`. Backend có thể chỉ áp dụng collider cho bước vật lý N+1. Khi đó:

- Mô hình đã yêu cầu cửa mở ở N.
- Quan sát vật lý đi qua cửa có thể chỉ đúng từ N+1.
- Presentation có thể bắt đầu ở render frame sau N.

Hãy ghi hợp đồng này thay vì cố làm mọi thứ “tức thời” bằng nhiều lệnh giữa callback. Nếu cần field `passableConfirmed`, nó phải do world adapter trả về khi đủ điều kiện, không lấy `requested` làm bằng chứng.

Trong ví dụ số học không có độ trễ backend: `open` là kết quả tức thời trong mô hình hai trạng thái. Khi tích hợp chuyển động cửa nhiều tick, cần mở rộng model và kiểm thử lại những đoạn dùng `open`.

## 11. Lưu tiến độ, khôi phục và dọn vòng đời

### 11.1 Dữ liệu bền vững và dữ liệu suy ra

`save` chỉ giữ schema, cần gạt và điểm. Bàn đạp và cửa được suy ra từ hình học hiện tại cùng tiến độ. Điều này tránh checkpoint chứa “cần gạt tắt, bàn đạp trống, cửa mở theo luật” mà không rõ lý do.

Trong một game thật, checkpoint thế giới có thể còn giữ vị trí/thế đứng của thùng, lần dùng ô một lần và trạng thái nhiệm vụ. Không được hiểu tệp save nhỏ trong ví dụ là đủ để khôi phục toàn bộ màn.

### 11.2 Trình tự khôi phục đề xuất

1. Tạm chặn input tương tác và dừng phân phối kết quả từ phiên cũ.
2. Kiểm tra schema và dữ liệu save; không áp dụng một nửa rồi mới phát hiện lỗi.
3. Dựng scene và các đối tượng thế giới của checkpoint.
4. Khôi phục các transform/body theo quy định của engine.
5. Đợi hoặc chủ động chọn điểm đồng bộ vật lý hợp lệ.
6. Lấy ảnh đầy đủ overlap ban đầu.
7. Tạo epoch mới, khôi phục giá trị bền vững và đặt baseline tiếp xúc.
8. Tính lại trạng thái câu đố, dựng UI từ snapshot hiện tại.
9. Bật lại input, dùng bộ đếm seq mới của epoch mới.

Nếu không lấy được baseline đáng tin, nên ở trạng thái loading hoặc báo lỗi; đừng coi tập rỗng giả là ảnh thật. Mô hình không tự đặt thời gian chờ, vì backend và dự án quyết định khi nào ảnh vật lý đã hợp lệ.

### 11.3 Vì sao baseline không kích hoạt reset?

Giả sử người chơi lưu khi bot đang đứng trên ô reset nhưng điểm do luật riêng sau đó đang là 6. Khi tải checkpoint, bot không vừa bước vào ô theo hành vi người chơi mới. Chính sách của bài giữ 6 khi dựng baseline, không phát `scoreReset`.

Một trò chơi khác có thể chủ đích áp dụng lại các vùng điều kiện khi load. Điều đó hợp lệ nếu được định nghĩa là luật khác và có kiểm thử; không nên là hệ quả tình cờ của việc đăng ký signal muộn.

### 11.4 Scene cũ và đối tượng tái sử dụng

Đóng scene cần:

- Hủy collector hoặc ngừng chấp nhận input của epoch cũ.
- Bỏ đăng ký listener có owner đã hết vòng đời.
- Hủy/đánh dấu kết quả async còn treo.
- Gỡ ID động khỏi registry/contact cache theo hợp đồng.
- Không mang seq cũ sang epoch mới một cách mơ hồ.
- Không cho callback trì hoãn tìm một đối tượng mới chỉ bằng tên cũ rồi tác động lên nó.

Trong mô hình, registry cố định nên epoch đủ cho vòng đời toàn phòng. Với pooling hoặc spawn lại từng thùng/cần gạt trong cùng phòng, thêm generation ở handle thực thể và kiểm tra tại commit. Đây là yêu cầu mở rộng, chưa được code hiện tại triển khai.

## 12. Phản hồi dễ hiểu và có lựa chọn thay thế

Một phản hồi tốt cho biết **đã nhận thao tác, đã chấp nhận hay từ chối, và trạng thái đang là gì**.

Ví dụ cần gạt:

- Gợi ý trước thao tác: biểu tượng hành động đã ánh xạ kèm “Đổi cần gạt”.
- Kết quả chấp nhận: vị trí tay gạt thay đổi, biểu tượng on/off và caption nếu người chơi bật.
- Từ chối vì ngoài vùng: không phát tiếng thành công; nếu cần, thông báo nhẹ và không lặp mỗi frame.
- Cửa đang chờ vùng trống: trạng thái “Đang chờ lối trống”, khác “Đã thỏa điều kiện mở”.

Bàn đạp nên truyền đạt đủ tải bằng hình dạng/biểu tượng hoặc thanh mức tải, không chỉ đổi xanh/đỏ. Với ô reset, mô tả hiệu ứng bằng ký hiệu và văn bản từ trước để người chơi hiểu luật, không chỉ bằng hiệu ứng sau khi đã bước vào.

Nguyên tắc không dùng màu như dấu hiệu duy nhất phù hợp hướng dẫn W3C về sử dụng màu. Áp dụng nguyên tắc này cho UI trò chơi vẫn cần kiểm tra độ dễ nhận, bố cục và người dùng thực tế; bản thân ví dụ không chứng minh đạt chuẩn tiếp cận. [W3C: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html).

Các điểm cần thiết kế thêm:

- Hiển thị nút theo ánh xạ thực tế, không hardcode “E” khi game cho đổi phím.
- Tách âm thanh gợi ý với thông tin bắt buộc; không bắt buộc nghe để biết cửa nào đang mở.
- Caption cho âm thanh môi trường nên có ý nghĩa, không ghi mọi callback thành một dòng văn bản.
- Có thể giảm chuyển động/phát sáng không thiết yếu mà vẫn hiểu trạng thái.
- Không để cả vùng tương tác tự phát gợi ý chồng lên nhau; một owner chọn focus và mức ưu tiên.
- Không để tiếng từ chối hoặc caption spam do cùng input cũ bị thử lại.
- Trong pause/menu, chỉ chặn các lớp input cần chặn; không giả định mọi hệ của thế giới đều dừng.
- Có đường tự khôi phục câu đố khi thùng mắc ở vị trí không thể tiếp cận, theo luật game đã định.

## 13. Giới hạn tải và cách điều tra lỗi

### 13.1 Ngân sách của mô hình

Giới hạn ở chương trình:

| Tài nguyên | Giới hạn | Khi vượt |
|---|---:|---|
| ID thô mỗi cảm biến | 16 | Từ chối gói |
| Yêu cầu mỗi tick | 8 | Từ chối gói |
| Cảm biến | 4 cố định | Thiếu/thừa trường đều sai schema |
| Actor input | Chỉ `bot` | Actor khác bị từ chối cấu trúc |
| Điểm | 0–999 ở save | Từ chối restore |
| Số sự kiện một tick hợp lệ | Tối đa 11 | Giới hạn suy từ thuật toán |

Tối đa 11 gồm tám kết quả use, một đổi bàn đạp, một reset và một đổi cửa. Không có queue sự kiện tăng dần vô hạn trong `step`; caller phải xử lý hoặc bỏ danh sách theo chính sách của tick.

Không dùng các con số 16, 8, 11 như khuyến nghị cho mọi game. Chúng là ngân sách rõ ràng cho ví dụ. Trước khi tăng quy mô, đo số đối tượng, chi phí query physics, clone state, cấp phát mảng và listener thực tế.

Code sao chép state bằng JSON để dễ đọc trong mô hình nhỏ, không phải mẫu tối ưu cho hàng nghìn đối tượng mỗi tick. Với quy mô lớn có thể dùng cấu trúc trạng thái gọn hơn, buffer dùng lại hoặc cập nhật theo thành phần; nhưng thay tối ưu phải giữ hợp đồng và kiểm thử quan trọng.

### 13.2 Queue đầy không được trở thành input “từ tương lai”

Bài từ chối cả gói nếu có chín use. Lớp collector nên quyết định từ sớm:

- Game có thực sự cho nhiều hơn một thao tác tương tác của một bot trong một tick không?
- Input dư có được gộp theo hành động, từ chối có báo, hay giữ sang tick sau với hạn dùng?
- Input bị UI chặn có bị hủy không?
- Gợi ý cũ có thể còn tồn tại bao lâu?

Không giữ mọi input sang tick sau mà thiếu TTL/scene ownership; người chơi có thể rời cần gạt rồi thao tác cũ lại chạy. Mô hình đã từ chối gói thì caller phải biết và xử lý, không được vừa bỏ dữ liệu vừa báo thao tác thành công.

### 13.3 Trace tối thiểu hữu ích

Khi cửa sai, log có giới hạn nên giữ:

- Epoch, tick, revision.
- Tập entity ở từng cảm biến hoặc hash/số lượng kèm khả năng xem chi tiết.
- Tải trọng và trạng thái bàn đạp.
- Seq mới/trùng/từ chối cùng reason.
- Cần gạt trước/sau.
- `requested`, `open`, `blocked` trước/sau.
- ID và loại các sự kiện đã công bố.
- Ranh giới vật lý mà adapter dùng để tạo ảnh.

Đừng chỉ log “cửa không mở”. Cần phân biệt: ảnh tiếp xúc sai, input bị từ chối, luật chưa đủ, world adapter chưa xác nhận hay trình bày bị lỗi.

Trace vòng đệm có giới hạn thường hữu ích hơn log console vô hạn. Trong sản phẩm, tránh ghi thông tin cá nhân không cần thiết; các ID ví dụ là ID gameplay cố định, không phải tài khoản người dùng.

## 14. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
|---|---|---|
| Giữ nút làm cửa chớp liên tục | Toggle từ trạng thái đang giữ mỗi frame | Chuyển sang cạnh hành động hoặc định nghĩa repeat rõ |
| Một thùng kích hoạt hai lần | Đếm shape như entity | Ghi shape và entity ID; khử trùng sau ánh xạ |
| Một vật rời làm bàn đạp tắt dù còn vật khác | Dùng Boolean enter/exit chung | Duy trì tập thành viên hoặc truy vấn ảnh đầy đủ |
| Thùng đã bị hủy nhưng cửa vẫn mở | ID còn trong cache overlap | Cleanup theo lifecycle và đối chiếu ảnh hợp lệ |
| Dịch thùng rồi query thấy dữ liệu cũ | Lấy mẫu không đúng ranh giới backend | Xác minh tick physics và thời điểm query có hiệu lực |
| Gợi ý hiện nhưng dùng không được | Gợi ý là dữ liệu cũ hoặc điều kiện đã đổi | Tách hint khỏi commit; hiển thị reason phù hợp |
| Đi gần lại thì bot tự toggle | Input bị từ chối chưa được tiêu thụ | Chốt watermark cho input mới đúng cấu trúc |
| Load màn làm điểm tự về 0 | Xem baseline như enter | Khởi tạo tập cũ bằng overlap ban đầu, không phát hiệu ứng |
| Tiếng mở cửa phát hai lần | Đăng ký listener trùng hoặc gửi lại event | Kiểm tra ownership đăng ký, cursor/ID và vòng đời |
| Cửa hình ảnh mở nhưng body vẫn chặn | Trộn state luật, animation và collision | Ghi hợp đồng `requested`/passable/animation và áp dụng có thứ tự |
| Cửa đổi hai lần trong một tick | Giải ngay trong từng callback | Nếu luật theo cuối tick, gom yêu cầu rồi giải một lần |
| Màn mới nhận input của màn cũ | Chỉ dựa tên scene/đối tượng | Epoch mới, generation cho object động, kiểm tra trước commit |
| Chạy lại trace cho kết quả khác | Phụ thuộc thứ tự callback hoặc nguồn thời gian ngoài | Chuẩn hóa, cố định ranh giới, loại truy cập giờ thật khỏi luật |
| Gói thiếu cảm biến làm cửa đóng | Dùng mặc định rỗng cho dữ liệu chưa biết | Phân biệt absent/error với tập rỗng hợp lệ |
| Luồng sự kiện không bao giờ kết thúc | Listener tạo vòng phát yêu cầu lại | Đồ thị có hướng hoặc lịch đánh giá hữu hạn |
| Người chơi không biết cửa nào đang có điều kiện | Chỉ thay màu hoặc chỉ phát tiếng | Thêm nhãn, biểu tượng, liên kết hiển thị và phản hồi thay thế |

Sửa đúng lớp lỗi. Nếu mô hình cho kết quả đúng nhưng adapter dùng hình học của tick trước ngoài hợp đồng, thêm một Boolean vào luật cửa sẽ chỉ che triệu chứng.

## 15. Bài thực hành

Mỗi bài dưới đây độc lập. Không mang state của bài trước sang bài sau trừ khi đề nói rõ. Các bài dùng đúng tải trọng bot 1, box 3, flower 0, ngưỡng bàn đạp 3 và luật AND của chương trình. Trừ khi đề ghi khác, `inputBlocked = false`, `uses = []`, mọi cảm biến không nêu là mảng rỗng; vẫn gửi đủ bốn trường cảm biến. Các hàm `initial`, `packet`, `request` và `restore` có đúng hợp đồng của chương trình ở mục 8.

### Bài 1 — Đếm đúng thực thể

Xét bốn trường hợp độc lập. Cần gạt đều bật, vùng cửa trống, không có use, không có reset. Ảnh `plate` lần lượt:

1. `["bot", "flower"]`
2. `["box", "box"]`
3. `["box", "bot", "flower"]`
4. `["bot", "bot"]`

Lập bảng gồm tập sau chuẩn hóa, tải trọng, bàn đạp và cửa. Giải thích vì sao “hai ID trong mảng” không phải bằng chứng có hai vật.

### Bài 2 — Theo trace năm tick

Bắt đầu bằng `initial("exercise-B")`. Các cảm biến không nêu trong từng dòng đều là mảng rỗng; collector vẫn phải gửi đủ bốn trường.

| Tick | Thay đổi/ảnh tiếp xúc | Uses |
|---:|---|---|
| 1 | `plate = ["box"]`, `lever = ["bot"]` | `request(1)` |
| 2 | `threshold = ["bot"]`, `lever = ["bot"]` | `request(1)` |
| 3 | `lever = ["bot"]` | `request(2)` |
| 4 | `reset = ["bot"]` | `request(3, "gone")` |
| 5 | `reset = ["bot"]` | Không |

Với từng tick, tính cần gạt, bàn đạp, ba field cửa, điểm, watermark và loại sự kiện theo thứ tự. Ghi hai ID sự kiện của tick 4.

### Bài 3 — Thử lại input hay hành động mới?

Bắt đầu bằng `initial("exercise-C")`.

- Tick 1: mọi cảm biến rỗng, gửi `request(7)`.
- Tick 2: bot ở vùng `lever`, gửi lại `request(7)`.
- Tick 3: bot vẫn ở vùng `lever`, gửi `request(8)`.

Tính reason, `lastSeq` và giá trị cần gạt sau mỗi tick. Sau đó xét một kịch bản riêng: ở state ban đầu, gửi gói tick 1 có `uses = [request(7)]` nhưng thiếu hẳn trường `threshold` trong `contacts`. Gói có tiêu thụ seq không? Collector phải gửi tick bao nhiêu khi đã sửa schema?

### Bài 4 — Baseline không phải bước chân mới

Khôi phục phiên `exercise-D` với:

- Save `{ schema: 1, lever: true, points: 6 }`.
- Baseline `plate = ["box"]`, `threshold = ["bot"]`, `reset = ["bot"]`, `lever = []`.

Tick 1 gửi đúng baseline đó, không use. Tick 2 giữ các vùng khác nhưng `reset = []`. Tick 3 lại cho `reset = ["bot"]`.

Tính điểm, cửa và loại sự kiện từng bước từ ngay sau restore. Giải thích vì sao sau restore, `blocked` là false dù có bot ở vùng cửa.

### Bài 5 — Ngân sách kết quả và rollback đầu vào

Khởi tạo bằng `restore("exercise-E", { schema: 1, lever: true, points: 9 }, emptyContacts())`.

Ở tick 1, `plate = ["box"]`, `reset = ["bot"]`, `lever = ["bot"]`, `threshold = []`. Gửi tám use có seq từ 1 đến 8, đều đích `lever`, input không bị chặn.

Tính cần gạt cuối tick, cửa, điểm và số sự kiện. Đếm từng nhóm để chứng minh giới hạn 11 có thể đạt.

Sau đó xét lại **từ state ban đầu của bài**, gửi chín use seq 1 đến 9 với cùng contacts. Tick, cần gạt, điểm và watermark có thay đổi không? Đề xuất một chính sách collector rõ ràng thay vì âm thầm bỏ input.

### Bài 6 — Điều tra qua từng ranh giới

Một scene thử nghiệm cho trace:

- Tick 20: model đã có `lever = true`, `plate = true`, `door.requested = true`.
- Model công bố đúng một `doorChanged`.
- Hai listener âm thanh cùng đăng ký cho một owner nên nghe được hai lần.
- World adapter chỉ dự kiến áp dụng collider ở bước vật lý 21.
- UI đọc snapshot trước tick 20 và vẫn ghi “cần thêm tải trọng”.
- Sau đó owner scene bị hủy nhưng một callback audio trì hoãn vẫn giữ epoch cũ.

Không sửa hàm `doorFor`. Viết một biên bản ngắn gồm: lỗi thuộc lớp nào, bằng chứng cần bổ sung, bản sửa có phạm vi hẹp và ít nhất năm kiểm thử nghiệm thu. Nêu rõ điều gì **chưa** thể kết luận từ trace, nhất là việc collider thật đã cập nhật hay chưa.

<details>
<summary>Tự đối chiếu sáu bài tập</summary>

**Bài 1**

| Trường hợp | Tập duy nhất | Tải trọng | Bàn đạp | Cửa |
|---:|---|---:|---|---|
| 1 | `bot, flower` | 1 | Không hoạt động | Đóng |
| 2 | `box` | 3 | Hoạt động | Mở |
| 3 | `bot, box, flower` theo thứ tự chuẩn hóa | 4 | Hoạt động | Mở |
| 4 | `bot` | 1 | Không hoạt động | Đóng |

Hai lần `box` là hai quan sát shape đã cùng ánh xạ về một entity trong giả định đề. Nếu thật sự có hai thùng khác nhau, phải có hai entity ID khác nhau và registry phù hợp, không dùng trùng tên.

**Bài 2**

Viết cửa dưới dạng `(requested, open, blocked)`.

| Tick | Lever | Plate | Cửa | Điểm | `lastSeq.bot` | Sự kiện theo thứ tự |
|---:|---|---|---|---:|---:|---|
| 1 | true | true | `(true, true, false)` | 9 | 1 | `plateChanged`, `leverChanged`, `doorChanged` |
| 2 | true | false | `(false, true, true)` | 9 | 1 | `plateChanged`, `useRejected`, `doorChanged` |
| 3 | false | false | `(false, false, false)` | 9 | 2 | `leverChanged`, `doorChanged` |
| 4 | false | false | `(false, false, false)` | 0 | 3 | `useRejected`, `scoreReset` |
| 5 | false | false | `(false, false, false)` | 0 | 3 | Không |

Tick 2 từ chối `stale_seq`; tick 4 từ chối `unavailable` nhưng vẫn tiêu thụ seq 3. ID tick 4 lần lượt là `exercise-B:4:0` và `exercise-B:4:1`.

**Bài 3**

- Tick 1: `out_of_range`, watermark 7, cần gạt false.
- Tick 2: `stale_seq`, watermark vẫn 7, cần gạt false.
- Tick 3: yêu cầu mới hợp lệ; watermark 8, cần gạt true.

Kịch bản thiếu trường cảm biến: `ok = false`, lỗi `contacts_schema`, state vẫn tick 0 và watermark 0. Sửa đủ dữ liệu rồi gửi lại **tick 1**. Không gửi tick 2 vì mô hình chưa chốt tick 1.

Watermark không đòi seq phải tăng liên tiếp; nó chỉ yêu cầu mới lớn hơn mốc cũ. Điều này là lựa chọn input cục bộ, không phải thuật toán khôi phục gói mạng thất lạc.

**Bài 4**

Ngay sau restore: cần gạt true, bàn đạp true, cửa `(true, true, false)`, điểm 6. `blocked` chỉ biểu diễn trì hoãn đóng khi **không có** yêu cầu mở; ở đây yêu cầu mở đang đúng nên nó false.

- Tick 1: điểm 6, cửa không đổi, không có sự kiện.
- Tick 2: điểm 6, cửa không đổi, không có sự kiện.
- Tick 3: điểm 0, cửa không đổi, một `scoreReset` với `before = 6`.

Đứng trong ô lúc dựng baseline không tạo cạnh vào mới. Rời rồi quay lại mới tạo cạnh.

**Bài 5**

Tám lần toggle đưa cần gạt true về true. Bàn đạp đủ tải, cửa mở theo yêu cầu, điểm 0, watermark 8.

Sự kiện: một `plateChanged`, tám `leverChanged`, một `scoreReset`, một `doorChanged`: tổng **11**. Việc giải cửa ở cuối loại các trạng thái cửa trung gian, không loại kết quả của từng input cần gạt hợp lệ.

Với chín use từ state khởi tạo riêng, `uses_limit` làm gói bị từ chối. State vẫn tick 0, cần gạt true, điểm 9, watermark 0; không có sự kiện. Collector có thể chọn chỉ cho một cạnh use mỗi bot mỗi tick và thông báo/bỏ có chủ đích những cạnh dư theo thiết kế. Nếu chọn queue sang tick sau, phải có hạn dùng, epoch và kiểm tra lại điều kiện; không giả vờ đó vẫn là thao tác tức thời của tick 1.

**Bài 6**

- Hai tiếng từ một kết quả model: lỗi ownership/đăng ký listener hoặc dispatch, không phải phương trình cửa. Đếm số subscription và gắn owner token; đảm bảo đăng ký/hủy có cặp.
- UI cũ: lỗi nguồn hoặc thời điểm đọc snapshot. Gắn revision, cập nhật từ state đã chốt; không sửa luật plate để che lỗi.
- Collider dự kiến hiệu lực 21: một hợp đồng độ trễ, chưa đủ bằng chứng là lỗi. Cần log/quan sát backend ở tick 21 trước khi kết luận đã áp dụng.
- Callback sau scene hủy: lỗi lifecycle. Trước khi thực hiện side effect, kiểm tra owner và epoch còn hiệu lực; hủy công việc treo nếu API cho phép.
- Kiểm thử nghiệm thu nên gồm: đăng ký lại không tạo listener thứ hai; hủy owner không phát âm thanh; UI phản ánh revision mới; collider có xác nhận ở ranh giới đã định; input/side effect epoch cũ bị loại; lỗi audio không làm state cần gạt đảo ngược.

Không thể suy từ một `doorChanged` rằng người chơi đã đi xuyên cửa được ở tick 20, hoặc hệ thống âm thanh thực sự đã phát qua thiết bị. Trace chỉ chứng minh những gì từng lớp đã ghi nhận.

</details>

## 16. Câu hỏi tự kiểm tra

Trả lời bằng hợp đồng cụ thể của hệ thống, không chỉ tên pattern:

1. Vì sao `enter` không phải nguồn duy nhất đủ để xác định trạng thái một bàn đạp?
2. Khi nào được dùng seq watermark và khi nào nó sẽ loại mất một yêu cầu đến muộn mà hệ thống thực ra muốn giữ?
3. Vì sao input đúng cấu trúc bị từ chối do ngoài vùng vẫn được tiêu thụ?
4. `requested`, `open` và tiến độ animation khác nhau ở đâu?
5. Tại sao không lưu cả snapshot overlap rồi phát lại mọi `enter` khi load?
6. Hai lần chạy hàm thuần cho cùng event ID có bảo đảm backend chỉ phát âm thanh một lần không?
7. Ngân sách tám use mỗi tick khác với cắt danh sách còn tám phần tử sau khi backend đã trả dữ liệu như thế nào?
8. Những bằng chứng nào còn thiếu trước khi gọi scene tích hợp là hoạt động tốt?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Một callback enter không mô tả đầy đủ tập đang ở trong.** Cần biết cả exit, việc hủy/disable đối tượng, nhiều shape của một entity và baseline khi load. Bàn đạp suy ra từ tập thành viên hiện tại; dùng một Boolean chung sẽ tắt sai khi một vật rời nhưng vật khác còn đủ tải.
2. **Watermark phù hợp một nguồn input cục bộ có thứ tự.** Khi seq mới lớn hơn mốc đã chốt, nó được xử lý một lần; seq thấp hơn hoặc bằng bị xem là cũ. Nếu hệ thống muốn giữ một lệnh seq 7 đến sau seq 8, watermark này sẽ loại nó; khi đó cần hợp đồng nhận/lập lịch khác, không gọi đây là bộ đệm sắp xếp gói mạng.
3. **Từ chối hành động không đồng nghĩa gói tick sai.** Input mới đúng cấu trúc nhưng ngoài vùng đã được xét trên trạng thái hiện tại, nên phải được tiêu thụ để nó không tự kích hoạt khi bot đi gần ở tick sau. Trái lại, gói thiếu cảm biến không chốt tick và không tiêu thụ seq; collector sửa dữ liệu rồi gửi lại cùng tick.
4. **Ba đại lượng có nguồn và thời điểm riêng.** requested là ý định suy ra từ cần gạt và bàn đạp; open là trạng thái cửa hai giá trị trong mô hình, có thể vẫn true khi không có yêu cầu vì vùng cửa còn bị chiếm; tiến độ animation thuộc adapter trình bày. Không field nào tự chứng minh collider backend đã áp dụng, nhất là khi hiệu lực chỉ bắt đầu ở bước vật lý kế tiếp.
5. **Overlap cũ có thể không còn đúng sau khi dựng lại thế giới.** Khôi phục transform theo hợp đồng engine rồi lấy baseline mới và suy lại trạng thái. Phát mọi enter khi load sẽ nhầm việc tái tạo scene với một hành động mới, khiến ô reset hoặc hiệu ứng chạy ngoài ý muốn; bài chủ đích không phát hiệu ứng từ baseline.
6. **Không.** Tính thuần chỉ cho cùng kết quả và ID khi chạy từ cùng state/input; hai lần dispatch vẫn có thể tạo hai lần phát backend. Presentation cần cursor hoặc bộ nhớ khử trùng hữu hạn theo owner/epoch, cộng quản lý subscription và callback treo; việc thêm ID không tạo giao dịch exactly-once xuyên engine và thiết bị âm thanh.
7. **Giới hạn đầu vào là một phần schema và quyết định nhận/từ chối.** Trong bài, chín use làm toàn gói thất bại mà không đổi state. Cắt âm thầm còn tám có thể bỏ một hành động có ý nghĩa, đổi parity của các toggle hoặc làm caller tưởng mọi thao tác đã thành công. Collector phải định nghĩa gộp/bỏ có báo hoặc queue có TTL/epoch; cùng nguyên tắc áp dụng cho ảnh tiếp xúc bị tràn buffer.
8. **Cần bằng chứng ở từng adapter, không chỉ kết quả Node.js.** Xác minh ranh giới physics, ánh xạ shape→entity, hiệu lực collider, baseline khi load, listener/scene cleanup, UI theo revision và phản hồi thay thế với người dùng thật. Các assertion hiện tại chưa đo render, audio, khả năng đi qua cửa hoặc tính dễ tiếp cận; biên bản nghiệm thu phải ghi riêng điều đã chạy và chưa chạy.

</details>

## 17. Checklist nghiệm thu

- [ ] Xác nhận chỉ một owner gọi bộ luật và chốt một state chuẩn cho mỗi tick; listener trình bày không toggle ngược lại trạng thái.
- [ ] Gửi đủ bốn tập cảm biến với epoch/tick đúng; chứng minh trường bị thiếu bị từ chối, không được xem như tập rỗng.
- [ ] Kiểm tra nhiều shape cùng entity chỉ đóng góp tải trọng một lần và việc hủy/disable object không để lại ID cũ.
- [ ] Chạy ca cần gạt bật nhưng bàn đạp thiếu tải, ca đủ tải nhưng cần gạt tắt và ca cả hai đúng để kiểm phương trình AND.
- [ ] Chốt hợp đồng ý định, cửa ảo, animation và collider backend; thử cả lúc vùng cửa có bot/thùng lẫn lúc đã trống.
- [ ] Xác nhận input mới ngoài vùng bị tiêu thụ, input cũ không toggle lại và gói sai schema không đổi tick/watermark.
- [ ] Kiểm tra enter/stay/exit của ô reset và restore baseline: stay/load không giả thành cạnh vào mới, rời rồi vào lại tạo đúng một kết quả.
- [ ] Lưu và validate schema tiến độ trước khi restore; dựng lại hình học/baseline rồi mới mở input của epoch mới.
- [ ] Thử dữ liệu vượt 16 ID hoặc 8 use, tick sai và epoch cũ; ghi chính sách từ chối/khôi phục, không cắt im lặng.
- [ ] Kiểm tra đăng ký/hủy listener và callback trì hoãn theo owner/epoch, bảo đảm scene cũ không tác động lên scene mới.
- [ ] Đọc UI từ revision đã chốt, dùng phím đã ánh xạ, dấu hiệu ngoài màu/âm thanh và reason từ chối thay vì thông báo thành công sớm.
- [ ] Chạy lại trace mô hình cùng kiểm thử tích hợp physics/render/audio riêng; ghi rõ giới hạn đo đạc và phần kiểm thử người dùng/khả năng tiếp cận chưa thực hiện.

## 18. Tài liệu tham khảo

Các nguồn sau đã được đối chiếu khi soạn bài. Chúng hỗ trợ các API và nguyên tắc được nhắc tới; không xác nhận luật nhà kính, con số ngân sách hoặc các kiểm thử tự xây dựng. Khóa phiên bản engine của dự án; đường dẫn `stable` có thể thay đổi nội dung về sau.

1. [Godot: Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html) — tín hiệu theo body/shape, overlap và thời điểm cập nhật danh sách.
2. [Godot: Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html) — cơ chế truyền thông báo giữa node, dùng để đặt adapter và ownership cho listener.
3. [Godot: Node](https://docs.godotengine.org/en/stable/classes/class_node.html) — vòng đời node, xử lý theo frame/physics và hủy nhánh scene.
4. [Unity 6.0: Collider.OnTriggerEnter](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/collider/ontriggerenter) — đối chiếu quan sát trigger và điều kiện backend trước khi nối vào bộ luật.
5. [Unity 6.0: Event function execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order) — chọn lịch cập nhật có chủ đích, không phụ thuộc thứ tự script ngẫu nhiên.
6. [W3C WAI: Understanding Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html) — nguyên tắc không chỉ dùng màu để truyền trạng thái; không phải chứng nhận tuân thủ cho nguyên mẫu.
