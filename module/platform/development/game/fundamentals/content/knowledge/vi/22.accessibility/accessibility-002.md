# Tùy chọn giữ hoặc bật tắt thao tác lặp

> **Trọng tâm bài học:** Thiết kế nhấn từng lần, giữ và bật/tắt như ba cách biểu đạt ý định cho cùng một công việc, rồi kiểm chứng bằng lịch commit, tiến độ và chi phí thay vì số sự kiện thiết bị. **Nguyên tắc cốt lõi:** Gameplay sở hữu nhịp và kết quả; hủy hoặc đổi ngữ cảnh phải xóa ý định cũ, xác nhận trung tính rồi chờ cử chỉ mới, không tự bật lại sau nạp nước hay đóng menu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt trạng thái nút vật lý, cử chỉ được chấp nhận, ý định duy trì và kết quả gameplay xác nhận.
2. Thiết kế nhấn từng lần, giữ và bật/tắt mà không phụ thuộc tốc độ lặp phím của hệ điều hành.
3. Tách đồng hồ giao diện khỏi tick mô phỏng khi tạm dừng hoặc thay đổi tùy chọn.
4. Xử lý hủy, đổi mục tiêu, cạn tài nguyên và yêu cầu thả hết điều khiển trước khi nhận cử chỉ mới.
5. Viết phép thử so sánh nhịp xác nhận, tiến độ và chi phí giữa các chế độ.
6. Xây dựng phản hồi và kế hoạch thử thực tế, không nhầm kiểm thử logic với bằng chứng về trải nghiệm.

Một trò chơi làm vườn yêu cầu giữ nút để tưới hoặc nhấn nhiều lần để hoàn tất một công việc. Nếu chỉ đổi nút từ bàn phím sang tay cầm mà vẫn bắt giữ lâu hay nhấn nhanh, rào cản về sức bền và nhịp thao tác vẫn còn. Bài này xây dựng ba cách biểu đạt cùng một ý định: nhấn từng lần, giữ để lặp và bật/tắt việc lặp.

**Đích thiết kế:** thay đổi cách biểu đạt ý định, không vô tình thay đổi luật tiêu thụ tài nguyên, thời điểm hoàn tất hay quyền hủy. Tùy chọn phải có đường dừng dễ hiểu, không tự bật lại sau mất tiêu điểm và không mang ý định cũ sang đối tượng mới.

Ví dụ thuộc phạm vi phát triển trò chơi cơ bản: đầu vào, vòng lặp cập nhật, trạng thái gameplay và kiểm thử. Mã JavaScript chỉ mô hình hóa điều khiển. Nó không mô phỏng thiết bị trợ năng, không vẽ giao diện và không chứng nhận khả năng tiếp cận của một sản phẩm.

## 1. Bối cảnh và kiến thức đầu vào

Cần biết biến trạng thái, tập hợp, sự kiện nhấn/thả và tick cố định. Để chạy mã chỉ cần Node.js hỗ trợ `node:assert/strict`. Để tích hợp engine cần một nơi sở hữu hành động và một adapter đầu vào có thể xác nhận lúc mọi binding liên quan đã được thả.

## 2. Nhìn đúng rào cản thay vì áp đặt một kiểu nhập mới

### 2.1. Đổi phím chưa chắc giải quyết yêu cầu về sức bền

Xbox Accessibility Guideline 107 hiện hành phân biệt các rào cản do tốc độ, độ phức tạp và thời gian giữ đầu vào, đồng thời đề cập phương án thay thế cho giữ lâu hoặc nhấn lặp. Định hướng này khuyến khích cung cấp lựa chọn, không khẳng định một cấu hình phù hợp với mọi người. Xem [XAG 107: Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input).

Ta tự đặt bài toán kỹ thuật sau: tưới một lượng hợp lệ làm tiến độ tăng một và nước giảm một. Người chơi chọn cách gửi ý định, nhưng hệ thống công việc vẫn sở hữu việc xác nhận kết quả.

Một người thích giữ vì không phải nhớ chốt bật/tắt. Người khác thích bật/tắt để không phải duy trì lực. Một người chỉ gửi được các lần kích hoạt ngắt quãng cần phương án nhấn từng lần không có tốc độ tối thiểu. Không suy năng lực từ thiết bị hoặc gán lựa chọn cho một chẩn đoán.

### 2.2. Tách các chiều tùy chỉnh

| Tùy chọn | Câu hỏi nó trả lời | Không tự động kéo theo |
|---|---|---|
| Đổi ánh xạ | Điều khiển nào phát hành động? | Thay đổi lượng nước mỗi lần |
| Giữ hay bật/tắt | Duy trì ý định bằng cách nào? | Tăng tốc công việc |
| Tự lặp | Có cần gửi từng yêu cầu riêng không? | Bỏ qua điều kiện của chậu |
| Nhịp gameplay | Hai lần hợp lệ cách nhau bao lâu? | Lấy nhịp từ key-repeat |
| Hỗ trợ tiến độ | Có giảm lượng công việc không? | Giấu việc luật đã thay đổi |
| Cấu hình phản hồi | Thông tin được trình bày ra sao? | Tắt mọi thông tin trạng thái |

Nếu thiết kế cho phép bỏ qua chuỗi nhập khó hoặc giảm số bước công việc, hãy coi đó là tùy chọn riêng. Không đặt tên “bật/tắt” cho một chế độ thực chất hoàn tất ngay rồi tuyên bố mọi chế độ tương đương.

### 2.3. Đừng thay yêu cầu khó này bằng yêu cầu khó khác

“Nhấn nhanh năm lần” đổi thành “giữ đủ năm giây” vẫn có thể gây khó khăn. Bật/tắt nhưng phải nhấn hai nút đồng thời để dừng cũng chưa tạo đường thoát đơn giản. Một chế độ giữ tự chuyển sang chậu kế tiếp trước khi người chơi kịp thả có thể tiêu tài nguyên ngoài ý muốn.

Hợp đồng của Vườn Nắng trong bài:

- Nhấn từng lần không có hạn chót tích lũy giữa các lần.
- Giữ duy trì ý định khi ít nhất một nguồn hợp lệ còn giữ.
- Bật/tắt lưu ý định sau một cử chỉ hợp lệ; cử chỉ kế tiếp tắt.
- Hủy riêng luôn đưa ý định về tắt.
- Xong chậu, hết nước hoặc mất khả dụng đều tự dừng.
- Không tự chuyển sang chậu khác.

Đây là lựa chọn của ví dụ. Một trò chơi thu hoạch cả luống có thể cho tự chuyển nhưng cần phạm vi, ưu tiên và đường dừng khác được giải thích rõ.

## 3. Bốn tầng thường bị gộp thành một biến

### 3.1. Từ thiết bị đến kết quả

Đường đi nên rõ: **tín hiệu thiết bị → cử chỉ → ý định → lần thực hiện**.

- **Tín hiệu:** một nguồn vừa xuống, lên hoặc bị hủy; có thể trùng hoặc là echo.
- **Cử chỉ:** một chu kỳ nhấn/thả được bộ nhận biết chấp nhận.
- **Ý định:** muốn tiếp tục tưới, hoặc có một yêu cầu đơn đang chờ.
- **Lần thực hiện:** gameplay kiểm tra chậu, nước và nhịp rồi sửa trạng thái.

Giữ nút không chứng minh đã tưới. Chốt bật không hứa mọi tick đều thành công. Âm thanh nước và thanh tiến trình không có quyền tự quyết định chậu đã nhận nước.

### 3.2. Ba chế độ

| Chế độ | Đầu vào | Ý định | Dừng |
|---|---|---|---|
| `tap` | Nhấn/thả hợp lệ | Một yêu cầu đơn, tối đa một yêu cầu chờ | Khi tiêu thụ hoặc hủy |
| `hold` | Có nguồn hợp lệ đang giữ | Duy trì yêu cầu qua các tick | Thả hết, hủy hoặc gameplay chặn |
| `toggle` | Một cử chỉ đảo chốt | Duy trì khi chốt bật | Cử chỉ kế tiếp, hủy hoặc gameplay chặn |

Với `tap` và `toggle`, mô hình kích hoạt khi nguồn sở hữu cử chỉ được thả hợp lệ. Với `hold`, xuống nút khởi tạo một mức duy trì có thể hủy, không phải xác nhận một thao tác khó hoàn tác. Adapter con trỏ phải xử lý kéo ra ngoài hoặc hủy riêng; không chuyển mọi lần thả thành kích hoạt.

Nút xóa khu vườn không được nối vào bộ lặp này. Tác vụ quan trọng cần hợp đồng xác nhận, hủy hoặc hoàn tác riêng.

### 3.3. Ý nghĩa các biến

- `held`: mức giữ, không phải kết quả gameplay.
- `latched`: chốt trong chế độ bật/tắt.
- `pending`: một yêu cầu đơn chờ xử lý; không phải hàng đợi vô hạn.
- `blocked`: gate chưa được phép phát ý định, thường do chưa thấy trạng thái trung tính.
- `epoch`: thế hệ ngữ cảnh đầu vào, dùng loại callback cũ.
- `nextAllowed`: tick sớm nhất được xác nhận lần tiếp theo.
- `lastStop`: nguyên nhân dừng gần nhất, không phải phép tính khả dụng hiện tại.

Một biến `isWatering` không cho biết người chơi đang giữ, chốt đang bật, đang chờ nhịp, hết nước hay cần thả nút. Trộn các nghĩa đó thường dẫn đến việc UI hiện “đang tưới” dù không có kết quả nào được xác nhận.

## 4. Hai đồng hồ và một nơi quyết định nhịp

### 4.1. Đồng hồ cử chỉ

`ms` là mili giây giao diện không giảm, không bị co giãn theo tốc độ mô phỏng. Nó sắp thứ tự tín hiệu và có thể tiếp tục khi menu tạm dừng đang mở.

Bài này **không đặt thời gian giữ tối thiểu hoặc tối đa để được tính là một lần nhấn**. Xuống rồi thả hợp lệ vẫn là cử chỉ dù người chơi thả chậm. Nếu sản phẩm cần phân biệt nhấn ngắn/giữ dài cho chức năng khác, phải mô tả và thử riêng, không thêm ngưỡng bí mật vào tùy chọn hỗ trợ.

Không đưa `ms` thẳng vào `nextAllowed`. `ms=9000` không chứng minh mô phỏng đã chạy 90 tick.

### 4.2. Tick gameplay

Ví dụ dùng một tick mỗi 100 ms mô phỏng khi trò chơi đang chạy. Mỗi lần tưới tăng một tiến độ, trừ một nước, cách nhau ít nhất ba tick.

```text
Sau lần tưới tại tick t:
nextAllowed = t + 3

Lần tiếp theo chỉ được xét khi:
currentTick >= nextAllowed
```

Nhịp thuộc công việc, áp dụng cho cả ba cách nhập. Bàn phím echo nhanh không vượt được nó; tay cầm không phát echo vẫn giữ để lặp được.

Nước trong mô hình là số nguyên, không phải lít hay lưu lượng thật. Tiến độ 4/4 là bốn lượng tưới rời rạc. Hoạt ảnh có thể mượt giữa các tick nhưng không được tự tăng tiến độ.

### 4.3. Tạm dừng không tạo một khoản tưới bù

Khi tạm dừng: hủy ý định, ngừng tick công việc, giữ menu hoạt động và yêu cầu một cử chỉ mới khi tiếp tục. Không phục hồi chốt một cách vô hình.

Trong mã, `step(nextTick, {paused:true})` là lớp bảo vệ minh họa: nó hủy ý định nhưng **không tiêu thụ tick mô phỏng**. Khi tiếp tục, vẫn gọi chính `nextTick` đó. Adapter bình thường nên ngừng gọi `step` lúc paused và `invalidate` ngay khi chuyển quyền nhập.

Không lấy thời gian cửa sổ bị treo rồi tưới bù hàng trăm lần. Một engine có tích lũy thời gian vật lý cần chính sách bắt kịp riêng; nó không được biến thành tăng tốc công việc.

### 4.4. Không phụ thuộc frame hoặc echo

“Mỗi frame còn giữ thì tưới” làm người dùng 120 FPS nhanh hơn 60 FPS. “Mỗi keydown tưới” để cấu hình lặp phím hệ điều hành điều khiển luật chơi.

Trong thiết kế này, render trình bày, adapter chuẩn hóa cạnh và tick kiểm tra nhịp. Phép thử phải so cả lịch xác nhận, không chỉ tổng cuối, để bắt một đợt tăng tốc rồi bị dừng sớm.

## 5. Hủy, trạng thái trung tính và callback cũ

### 5.1. Hủy không phải là thả thành công

Một ngón tay chạm nút rồi chuyển thành cuộn giao diện có thể bị hủy. Nếu mã coi hủy như thả hợp lệ, chốt tưới có thể bật ngoài ý muốn.

[Pointer Events Level 3](https://www.w3.org/TR/pointerevents3/#the-pointercancel-event) mô tả sự kiện hủy luồng con trỏ. Adapter cần biến tình huống đó thành hủy cử chỉ, không suy thành một lần nhấp hoàn tất. Mã ở đây không làm hit-test hoặc quản lý pointer capture.

Các trường hợp sau gọi `invalidate`:

- Mất tiêu điểm hoặc mất thiết bị.
- Modal nhận quyền nhập.
- Đổi cảnh, profile, ánh xạ hay chế độ.
- Con trỏ bị hủy.
- Chậu hết khả dụng, hết nước hoặc xong việc.
- Người chơi dùng lệnh dừng.

### 5.2. Thả hết rồi mới nhận lại

Người chơi giữ nút, mở menu, đổi từ giữ sang bật/tắt, rồi đóng menu. Sự kiện thả của cử chỉ cũ không được bật tưới.

Quy trình:

1. Tăng epoch, xóa chốt, mức giữ và yêu cầu chờ.
2. Khóa gate.
3. Lấy mẫu đáng tin cho tất cả binding của hành động.
4. Nếu mọi nguồn đã thả, mở khóa nhưng không phát ý định.
5. Chờ cử chỉ mới trong epoch mới.

`allUp:true` không phải “frame này không thấy sự kiện”. Nó là kết quả kiểm tra mọi nguồn liên quan. Nếu adapter không biết chắc, giữ khóa và cho thông báo phục hồi. Không tự gọi trung tính để làm bài kiểm thử xanh.

### 5.3. Nhiều binding không tạo nhiều lần đảo chốt

Ví dụ có `key`, `pad`, `touch`. Bản thật cần ID phân biệt đúng thiết bị và điều khiển, đồng thời giới hạn số nguồn được theo dõi.

Quy tắc của mẫu:

- Nguồn đầu tiên đi từ cả nhóm trung tính sang xuống là chủ cử chỉ.
- Nguồn thêm vào khi chu kỳ đang diễn ra không tạo thêm lượt đảo.
- Thả nguồn chủ kết thúc cử chỉ; các nguồn còn giữ không tự thành cử chỉ mới.
- Chỉ sau khi cả nhóm về trung tính rồi nhấn lại mới có chu kỳ mới.
- Trong hold, còn nguồn hợp lệ giữ thì mức giữ vẫn còn.
- Một hủy do bất định dừng cả hành động; đây là lựa chọn bảo thủ.

Như vậy một thao tác bị nhận đồng thời qua hai đường không đảo chốt hai lần. Nếu mỗi thiết bị thuộc một người chơi khác nhau, phải tách bộ sở hữu thay vì gom như ví dụ.

### 5.4. Epoch không thay thế kiểm tra dữ liệu

Mỗi event mang epoch mà adapter đang dùng khi nhận nó. Event của epoch trước bị bỏ qua sau đổi ngữ cảnh, kể cả tới muộn.

Trong epoch hiện tại, timestamp không được lùi. `NaN`, số âm, nguồn lạ hoặc sai kiểu Boolean phải bị từ chối trước khi sửa trạng thái. Một sự kiện hợp lệ nhưng cũ không nên làm đồng hồ hiện tại lùi lại.

Mô hình một tiến trình không phải bảo mật mạng. Nếu client yêu cầu sửa thế giới nhiều người chơi, nơi có thẩm quyền vẫn kiểm tra tốc độ và điều kiện. Tùy chọn trợ năng không phải quyền bỏ qua luật.

## 6. Định nghĩa tương đương chức năng bằng dữ kiện

### 6.1. Không cần chuỗi nút giống nhau

Giữ có thể chỉ cần một lần xuống và một lần thả. Bật/tắt có thể duy trì sau một cử chỉ. Nhấn từng lần có nhiều cử chỉ. So event thô bằng nhau sẽ phủ nhận mục đích của tùy chọn.

Nên so cùng chậu/generation, nước ban đầu, khoảng tick ý định tồn tại, các tick commit, tiến độ, chi phí, tự dừng và quyền hủy. Nếu nhấn từng lần chậm hơn, công việc có thể lâu hơn nhưng không bị xóa tiến độ chỉ vì người chơi nghỉ giữa chừng.

Phép thử bên dưới đặt tap ở mốc nhanh nhất hợp lệ để kiểm tra không có chế độ nào được tăng tốc. Nó không yêu cầu người chơi phải tái hiện nhịp ấy.

### 6.2. Không giấu hàng đợi yêu cầu

`pending` là một bit:

- Nhiều cú nhấp trước một tick gộp thành tối đa một yêu cầu.
- Tap bị cooldown chặn được tiêu thụ, không nằm chờ.
- Hold hoặc toggle tiếp tục gửi nhu cầu; đến mốc hợp lệ sẽ thực hiện.
- Không tưới bù theo số lần nhấn bị từ chối.

Đó là chính sách giới hạn bộ đệm, không phải định lý tối ưu cho mọi game. Nếu muốn hàng đợi ngắn, phải nêu dung lượng, thời gian hết hạn, quyền hủy và cách trình bày; rồi viết lại phép thử tương ứng.

### 6.3. Dừng tương lai khác với hoàn tác

Một lần đã commit tăng tiến độ 0→1 và trừ nước 8→7. Hủy sau đó chỉ ngăn tương lai; không hoàn tác kết quả đó. Chưa commit thì không được báo “đã tưới”.

Với công việc có chuẩn bị rồi commit, cần quy tắc riêng cho hủy trước và sau mốc. Không đoán mốc bằng lúc hoạt ảnh kết thúc.

## 7. Sản phẩm mẫu: tưới định lượng trong Vườn Nắng

### 7.1. Đầu vào và đầu ra

Chậu `fern`, generation 1, bắt đầu 0/4. Có 8 nước. Mỗi commit tăng tiến độ 1, trừ nước 1. Nhịp tối thiểu 3 tick; mỗi tick 100 ms mô phỏng.

Ba ca độc lập, không cộng dồn:

| Chế độ | Chuỗi nhập trước các tick | Ý định |
|---|---|---|
| tap | Nhấn/thả trước tick 0, 3, 6, 9 | Bốn yêu cầu đơn |
| hold | Xuống trước tick 0, giữ qua tick 9 | Một mức duy trì |
| toggle | Một nhấn/thả trước tick 0 | Một chốt bật |

Kết quả cả ba phải có commit ở `[0,3,6,9]`. Sau tick 9: tiến độ 4, nước 4, số commit 4, `nextAllowed=12`, `stopped="complete"` và gate khóa.

**Sản phẩm bàn giao:** chương trình tự chứa ở mục 9, gồm bộ nhận cử chỉ, chủ sở hữu công việc, ba ca chạy độc lập và các assertion; chạy bằng Node.js phải in đúng đối tượng JSON được công bố ngay sau mã. Đầu ra này là bằng chứng cho hợp đồng logic của ca mẫu, không phải bản tích hợp engine hay kết quả thử thiết bị.

### 7.2. Sáu quyết định có lý do

**Gắn đối tượng theo ID và generation.** Chậu vừa được tạo lại không phải chậu cũ dù cùng nhãn. Đổi chậu hủy cử chỉ, không mang chốt sang đối tượng mới.

**Đặt nhịp trong công việc.** Cùng một `step` xử lý mọi chế độ; kiểm thử so lịch có thể phát hiện hold nhanh hơn tap.

**Không xóa cooldown khi đổi mục tiêu.** Nếu đổi chậu đặt nhịp về 0, đổi mục tiêu liên tục sẽ đi vòng giới hạn.

**Cạn nước tự dừng, nạp lại không tự chạy.** Tài nguyên mới không làm hồi sinh ý định đã hết hiệu lực.

**Một lần xét mỗi tick.** Từ chối gọi lại tick hoặc nhảy tick; không dùng vòng bù phát nhiều commit trong một frame.

**Chỉ giữ đuôi nhật ký giới hạn.** Mười sáu event cuối phục vụ chẩn đoán, không phải kho sự kiện bền vững hay bảo đảm xử lý đúng một lần sau khởi động lại.

### 7.3. Các nhánh ngoại lệ

Chậu khóa khi giữ: dừng, không tự chạy khi mở khóa. Đổi chậu khi bật: dừng, cần cử chỉ mới. Hết nước sau commit: giữ kết quả rồi dừng. Tạm dừng: không tiến tick. Event cũ sau đổi chế độ: bỏ qua. Dữ liệu hiện tại sai: báo lỗi trước mutation. Chậu xong: không tăng quá đích. Nhiều tap trước tick: gộp, không tích đợt bù.

Khoảng cách và tầm nhìn chỉ được biểu diễn bằng `canInteract` từ adapter; mã không có vật lý, server hay lưu đĩa. Không được đọc những giới hạn đó thành “đã hỗ trợ mọi engine”.

## 8. Sơ đồ luồng và quyền sửa trạng thái

```mermaid
flowchart TD
    A["Tín hiệu chuẩn hóa và epoch"] --> B{"Hợp lệ và đúng epoch?"}
    B -->|"Không"| C["Bỏ event cũ hoặc báo dữ liệu lỗi"]
    B -->|"Có"| D{"Hủy hoặc đổi ngữ cảnh?"}
    D -->|"Có"| E["Xóa ý định; tăng epoch; khóa gate"]
    E --> F{"Mọi nguồn đã thả?"}
    F -->|"Chưa"| E
    F -->|"Rồi"| G["Mở khóa, chờ cử chỉ mới"]
    G --> A
    D -->|"Không"| H["Lọc bản sao và nhận chủ cử chỉ"]
    H --> I["Tap: yêu cầu; Hold: mức giữ; Toggle: chốt"]
    I --> J{"Tick hợp lệ, công việc khả dụng?"}
    J -->|"Không khả dụng"| E
    J -->|"Có"| K{"Có ý định và tới nhịp?"}
    K -->|"Chưa"| L["Không commit; phản hồi trung thực"]
    K -->|"Rồi"| M["Tăng tiến độ; trừ nước; đặt nhịp"]
    M --> N{"Xong việc hoặc hết nước?"}
    N -->|"Có"| E
    N -->|"Chưa"| L
    L --> A
```

Sơ đồ là luồng logic, không phải lịch thread. Render không có quyền đi tắt tới nhánh commit.

## 9. Ví dụ JavaScript tự chứa

Lưu khối dưới thành `hold-toggle-demo.cjs` rồi chạy `node hold-toggle-demo.cjs` với Node.js hỗ trợ `node:assert/strict`. Không có dependency ngoài. Chương trình in ca tương đương và tổng assertion.

`allUp:true` trong hàm hỗ trợ là dữ liệu giả lập có chủ đích. Bản tích hợp phải lấy mẫu thật, không sao chép nó vô điều kiện.

```javascript
'use strict';
const assert = require('node:assert/strict');
let checks = 0;
function ok(value) { checks++; assert.ok(value); }
function eq(actual, expected) { checks++; assert.deepEqual(actual, expected); }
function fails(fn) { checks++; assert.throws(fn); }
const MODES = new Set(['tap', 'hold', 'toggle']);
const SOURCES = new Set(['key', 'pad', 'touch']);
function integer(n, name) {
  if (!Number.isSafeInteger(n) || n < 0) throw new Error(name);
}
function bool(v, name) {
  if (typeof v !== 'boolean') throw new Error(name);
}
function modeValue(m) {
  if (!MODES.has(m)) throw new Error('mode');
}

class Gesture {
  constructor(mode) {
    modeValue(mode);
    this.mode = mode;
    this.epoch = 1;
    this.ms = 0;              // unscaled UI milliseconds
    this.blocked = true;      // must observe neutral before first use
    this.down = new Set();
    this.owner = null;
    this.candidate = false;
    this.held = false;
    this.latched = false;
    this.pending = false;     // at most one manual request, not a queue
  }
  view() {
    return {
      mode: this.mode, epoch: this.epoch, ms: this.ms,
      blocked: this.blocked, down: [...this.down].sort(),
      owner: this.owner, candidate: this.candidate,
      held: this.held, latched: this.latched, pending: this.pending
    };
  }
  time(ms) {
    integer(ms, 'ui-ms');
    if (ms < this.ms) throw new Error('UI clock moved backwards');
  }
  neutral({epoch, ms, allUp}) {
    integer(epoch, 'epoch'); integer(ms, 'ui-ms'); bool(allUp, 'allUp');
    if (epoch !== this.epoch) return false;
    this.time(ms);
    this.ms = ms;
    if (!allUp) return false;
    // A trusted adapter sampled ALL bindings for this action as released.
    this.down.clear();
    this.owner = null;
    this.candidate = false;
    this.held = false;
    this.blocked = false;
    return true;
  }
  edge({epoch, ms, source, phase}) {
    integer(epoch, 'epoch'); integer(ms, 'ui-ms');
    if (!SOURCES.has(source)) throw new Error('source');
    if (!['down', 'up', 'cancel'].includes(phase)) throw new Error('phase');
    if (epoch !== this.epoch) return false;
    this.time(ms);
    this.ms = ms;

    if (phase === 'cancel') {
      // Treat uncertainty as cancellation of the whole action.
      this.invalidate(ms);
      return true;
    }
    if (phase === 'down') {
      if (this.down.has(source)) return false; // echo or duplicate
      const wasNeutral = this.down.size === 0;
      this.down.add(source);
      if (this.blocked) return false;
      if (wasNeutral) {
        this.owner = source;
        this.candidate = true;
      }
      if (this.mode === 'hold') this.held = true;
      return true;
    }

    if (!this.down.delete(source)) return false; // unmatched release
    if (!this.blocked && this.owner === source && this.candidate) {
      if (this.mode === 'tap') this.pending = true;
      if (this.mode === 'toggle') this.latched = !this.latched;
      this.candidate = false;
      this.owner = null;
    }
    if (this.mode === 'hold') {
      this.held = !this.blocked && this.down.size > 0;
    }
    if (this.down.size === 0) {
      this.owner = null;
      this.candidate = false;
    }
    return true;
  }
  invalidate(ms = this.ms, nextMode = this.mode) {
    this.time(ms); modeValue(nextMode);
    if (this.epoch === Number.MAX_SAFE_INTEGER) throw new Error('epoch exhausted');
    this.mode = nextMode;
    this.ms = ms;
    this.epoch++;
    this.down.clear();
    this.owner = null;
    this.candidate = false;
    this.held = false;
    this.latched = false;
    this.pending = false;
    this.blocked = true;
    return this.epoch;
  }
  request() {
    const pulse = this.pending;
    this.pending = false; // consume even when the task later rejects
    if (this.blocked) return false;
    return pulse || (this.mode === 'hold' && this.held) ||
      (this.mode === 'toggle' && this.latched);
  }
}

function validatePot(p) {
  if (!p || typeof p.id !== 'string' || !/^[a-z][a-z0-9-]{0,30}$/.test(p.id)) {
    throw new Error('pot-id');
  }
  integer(p.generation, 'pot-generation');
  integer(p.goal, 'pot-goal'); integer(p.progress, 'pot-progress');
  if (p.goal < 1 || p.goal > 1000 || p.progress > p.goal) throw new Error('pot-range');
  bool(p.enabled, 'pot-enabled');
  return {
    id: p.id, generation: p.generation, goal: p.goal,
    progress: p.progress, enabled: p.enabled
  };
}
class WaterTask {
  constructor(gate, pot, water = 8, everyTicks = 3) {
    if (!(gate instanceof Gesture)) throw new Error('gate');
    const copy = validatePot(pot);
    integer(water, 'water'); integer(everyTicks, 'everyTicks');
    if (water > 10000 || everyTicks < 1 || everyTicks > 1000) throw new Error('budget');
    this.gate = gate;
    this.pot = copy;
    this.water = water;
    this.everyTicks = everyTicks;
    this.tick = -1;
    this.nextAllowed = 0;
    this.lastStop = null;
    this.commits = 0;
    this.rejections = 0;
    this.lastEvents = [];  // bounded diagnostic tail, not persistent storage
  }
  record(kind, reason = null) {
    const e = {
      tick: this.tick, kind, reason,
      pot: this.pot.id, generation: this.pot.generation,
      progress: this.pot.progress, water: this.water
    };
    this.lastEvents.push(e);
    if (this.lastEvents.length > 16) this.lastEvents.shift();
    return e;
  }
  stop(reason) {
    this.lastStop = reason;
    this.gate.invalidate();
  }
  retarget(pot, uiMs) {
    const copy = validatePot(pot);
    this.gate.time(uiMs); // validate everything before mutation
    this.gate.invalidate(uiMs);
    this.pot = copy;
    this.lastStop = null;
    // nextAllowed is NOT reset: changing pots is not a speed boost.
  }
  refill(amount) {
    integer(amount, 'refill');
    if (amount < 1 || this.water + amount > 10000) throw new Error('refill-budget');
    this.water += amount;
    // Never restore latched/held intent automatically.
  }
  step(tick, {canInteract = true, paused = false} = {}) {
    integer(tick, 'tick'); bool(canInteract, 'canInteract'); bool(paused, 'paused');
    if (tick !== this.tick + 1) throw new Error('one sequential tick per step');
    if (tick > 1000000) throw new Error('demo tick budget');
    if (paused) {
      this.stop('paused');
      return this.record('blocked', 'paused');
    }
    this.tick = tick;
    if (!canInteract || !this.pot.enabled) {
      this.stop('unavailable');
      return this.record('blocked', 'unavailable');
    }
    if (this.pot.progress === this.pot.goal) {
      // Remains a terminal task even if a stray new intent arrives.
      if (!this.gate.blocked) this.stop('complete');
      return this.record('blocked', 'complete');
    }
    if (this.water === 0) {
      this.stop('empty');
      return this.record('blocked', 'empty');
    }

    const wanted = this.gate.request();
    if (!wanted) return this.record('idle');
    if (tick < this.nextAllowed) {
      this.rejections++;
      return this.record('cooldown');
    }
    // In this synchronous toy model validation and mutation are one step.
    this.pot.progress++;
    this.water--;
    this.commits++;
    this.nextAllowed = tick + this.everyTicks;
    this.lastStop = null;
    const e = this.record('commit');
    if (this.pot.progress === this.pot.goal) this.stop('complete');
    else if (this.water === 0) this.stop('empty');
    return e;
  }
  summary() {
    return {
      progress: this.pot.progress, water: this.water,
      commits: this.commits, nextAllowed: this.nextAllowed,
      stopped: this.lastStop, blocked: this.gate.blocked
    };
  }
}

const makePot = (id = 'fern', generation = 1, goal = 4) =>
  ({id, generation, goal, progress: 0, enabled: true});
function arm(g, ms = g.ms) {
  return g.neutral({epoch: g.epoch, ms, allUp: true});
}
function edge(g, phase, ms, source = 'key', epoch = g.epoch) {
  return g.edge({epoch, phase, ms, source});
}
function click(g, ms, source = 'key') {
  edge(g, 'down', ms, source);
  edge(g, 'up', ms + 1, source);
}
function runEquivalent(mode) {
  const g = new Gesture(mode), w = new WaterTask(g, makePot());
  arm(g);
  if (mode === 'hold') edge(g, 'down', 0);
  if (mode === 'toggle') click(g, 0);
  const at = [];
  for (let t = 0; t <= 9; t++) {
    if (mode === 'tap' && t % 3 === 0) click(g, 100 * t);
    if (w.step(t).kind === 'commit') at.push(t);
  }
  return {at, ...w.summary()};
}
const equivalent = ['tap', 'hold', 'toggle'].map(runEquivalent);
eq(equivalent[0], equivalent[1]);
eq(equivalent[1], equivalent[2]);
eq(equivalent[0], {
  at: [0, 3, 6, 9], progress: 4, water: 4, commits: 4,
  nextAllowed: 12, stopped: 'complete', blocked: true
});

// Raw-repeat frequency does not change toggle state or work cadence.
for (let count = 1; count <= 128; count++) {
  const g = new Gesture('toggle'), w = new WaterTask(g, makePot());
  arm(g);
  edge(g, 'down', 0);
  for (let i = 1; i <= count; i++) edge(g, 'down', i);
  eq(g.latched, false);
  edge(g, 'up', count + 1);
  eq(g.latched, true);
  eq(g.down.size, 0);
  for (let t = 0; t <= 9; t++) w.step(t);
  eq(w.summary().commits, 4);
}

// Simultaneous mapped sources count as one neutral-to-active gesture cycle.
{
  const g = new Gesture('toggle'); arm(g);
  edge(g, 'down', 1, 'key'); edge(g, 'down', 2, 'pad');
  edge(g, 'up', 3, 'key'); eq(g.latched, true);
  edge(g, 'up', 4, 'pad'); eq(g.latched, true);
  click(g, 5, 'pad'); eq(g.latched, false);
}
{
  const g = new Gesture('hold'); arm(g);
  edge(g, 'down', 1, 'key'); edge(g, 'down', 2, 'pad');
  edge(g, 'up', 3, 'key'); eq(g.request(), true);
  edge(g, 'up', 4, 'pad'); eq(g.request(), false);
}

// A cancelled gesture never becomes a successful tap.
for (const mode of MODES) {
  const g = new Gesture(mode); arm(g);
  edge(g, 'down', 1); const old = g.epoch;
  edge(g, 'cancel', 2);
  eq(g.blocked, true); eq(g.request(), false);
  eq(edge(g, 'up', 3, 'key', old), false);
  eq(arm(g, 4), true); eq(g.request(), false);
}

// Preference change, focus loss and scene change all cancel, then rearm.
for (const mode of MODES) {
  const g = new Gesture(mode); arm(g);
  edge(g, 'down', 1);
  const old = g.epoch; g.invalidate(2, 'toggle');
  eq(g.mode, 'toggle'); eq(g.blocked, true);
  eq(g.neutral({epoch: g.epoch, ms: 3, allUp: false}), false);
  eq(edge(g, 'up', 4, 'key', old), false);
  eq(g.request(), false);
  arm(g, 5); click(g, 6); eq(g.request(), true);
}

// Presses during cooldown are consumed, never saved as a burst.
{
  const g = new Gesture('tap'), w = new WaterTask(g, makePot());
  arm(g); click(g, 0); eq(w.step(0).kind, 'commit');
  click(g, 100); eq(w.step(1).kind, 'cooldown');
  eq(w.step(2).kind, 'idle'); eq(w.step(3).kind, 'idle');
  eq(w.pot.progress, 1);
}

// Resource recovery and target changes never revive old automatic intent.
{
  const g = new Gesture('toggle'), w = new WaterTask(g, makePot(), 1);
  arm(g); click(g, 0); eq(w.step(0).kind, 'commit');
  eq(w.lastStop, 'empty'); eq(g.blocked, true);
  w.refill(2); eq(w.step(1).kind, 'idle'); eq(w.step(2).kind, 'idle');
  arm(g, 2); click(g, 3); eq(w.step(3).kind, 'commit');
  w.retarget(makePot('mint', 2), 5);
  eq(w.step(4).kind, 'idle'); eq(w.pot.progress, 0);
  arm(g, 6); click(g, 7);
  eq(w.step(5).kind, 'cooldown'); eq(w.step(6).kind, 'commit');
}
{
  const g = new Gesture('hold'), w = new WaterTask(g, makePot());
  arm(g); edge(g, 'down', 0);
  eq(w.step(0).kind, 'commit');
  eq(w.step(1, {canInteract: false}).reason, 'unavailable');
  eq(w.step(2).kind, 'idle'); eq(w.pot.progress, 1);
  arm(g, 1); edge(g, 'down', 2);
  eq(w.step(3, {paused: true}).reason, 'paused');
  eq(g.blocked, true);
}

// Bounded manual request: many clicks before one simulation tick coalesce.
{
  const g = new Gesture('tap'), w = new WaterTask(g, makePot());
  arm(g);
  for (let i = 0; i < 100; i++) click(g, i * 2);
  eq(w.step(0).kind, 'commit'); eq(w.step(1).kind, 'idle');
  eq(w.commits, 1);
}

// Atomic validation: malformed/stale packets cannot alter the active state.
{
  const g = new Gesture('toggle'); arm(g); click(g, 1);
  const before = g.view();
  fails(() => edge(g, 'down', NaN));
  fails(() => edge(g, 'down', -1));
  fails(() => edge(g, 'down', 0));
  fails(() => edge(g, 'down', 3, 'unknown'));
  fails(() => g.neutral({epoch: g.epoch, ms: 3, allUp: 1}));
  eq(g.view(), before);
  eq(edge(g, 'up', 0, 'key', g.epoch - 1), false);
  eq(g.view(), before);
  fails(() => g.invalidate(3, 'wrong-mode'));
  eq(g.view(), before);
}
{
  const g = new Gesture('hold'), w = new WaterTask(g, makePot());
  arm(g); edge(g, 'down', 0); w.step(0);
  const before = JSON.stringify({gate: g.view(), task: w});
  fails(() => w.step(0)); fails(() => w.step(3));
  fails(() => w.retarget({...makePot(), goal: 0}, 2));
  fails(() => w.retarget(makePot('mint'), -1));
  fails(() => w.refill(0));
  eq(JSON.stringify({gate: g.view(), task: w}), before);
}

// Long run: each automatic cycle obeys budget, tick cadence and log bounds.
for (const mode of ['hold', 'toggle']) {
  const g = new Gesture(mode), w = new WaterTask(g, makePot('bed-0', 1, 10), 1000, 3);
  for (let t = 0; t < 2000; t++) {
    if (w.pot.progress === w.pot.goal) {
      w.retarget(makePot('bed-' + t, t + 1, 10), g.ms + 1);
    }
    if (g.blocked) {
      arm(g, g.ms + 1);
      if (mode === 'toggle') click(g, g.ms + 1);
      else edge(g, 'down', g.ms + 1);
    }
    w.step(t);
    ok(w.pot.progress >= 0 && w.pot.progress <= w.pot.goal);
    ok(w.water >= 0 && w.water <= 1000);
    ok(w.lastEvents.length <= 16);
    ok(g.down.size <= SOURCES.size);
    if (w.lastEvents.at(-1).kind === 'commit') {
      eq(w.nextAllowed, t + 3);
    }
  }
  eq(w.commits, 667);
  eq(w.water, 333);
}
console.log(JSON.stringify({equivalent: equivalent[0], checks}, null, 2));
```

Kết quả in ra từ chương trình:

```json
{
  "equivalent": {
    "at": [0, 3, 6, 9],
    "progress": 4,
    "water": 4,
    "commits": 4,
    "nextAllowed": 12,
    "stopped": "complete",
    "blocked": true
  },
  "checks": 17931
}
```

`checks` đếm các assertion của mô hình, không phải số người chơi, thiết bị hoặc frame được đo. Các phép chạy dài chỉ kiểm tra invariant trong miền số đã đặt. Chúng không phải benchmark hiệu năng.

### 9.1. Đọc chương trình theo quyền sở hữu

`Gesture` không biết chậu hay nước. Nó chỉ biết mode, nguồn, epoch, mức giữ, chốt và một yêu cầu đơn. `request` lấy nhu cầu một lần cho tick, đồng thời tiêu thụ yêu cầu tap dù công việc chấp nhận hay từ chối.

`WaterTask` sở hữu bản sao trạng thái chậu, nước, nhịp và kết quả. Nó không kiểm tra trực tiếp phím Space. Điều đó làm việc thay phương thức nhập không phải sửa luật công việc.

`stop` tăng epoch qua `invalidate`. Vì vậy hoàn tất chậu cũng làm sự kiện thả cũ không thể khởi động một chu kỳ mới. `retarget` xác thực toàn bộ chậu và thời gian trước khi đổi, nhưng cố ý giữ `nextAllowed`.

`lastStop` ghi lý do ngừng gần nhất. Sau khi chậu mở khóa hoặc nước được nạp, đừng dùng riêng biến này để vẽ lỗi “vẫn hết nước”. UI phải tổng hợp điều kiện hiện tại, trạng thái gate và ý định; hoặc đổi tên trường công khai thành “lý do lần dừng gần nhất” như ý nghĩa thật.

### 9.2. Các ràng buộc số học có chủ đích

Một chậu có đích 1–1000, kho không quá 10000, nhịp 1–1000 tick và ca chạy không quá một triệu tick. Timestamp và epoch dùng số nguyên an toàn không âm. Epoch hết miền làm thao tác thất bại thay vì quay vòng rồi chấp nhận callback cổ.

Đây là miền kiểm thử cho ví dụ, không phải giới hạn sản phẩm. Nếu chuyển sang số thực lưu lượng, cần kiểm tra hữu hạn, sai số tích phân và chính sách lượng lẻ. Nếu chạy phiên cực dài, cần số đếm phù hợp và kiểm thử trước khi vượt miền. Không xóa điều kiện kiểm tra chỉ vì chúng làm một ca thử không hợp lệ bị báo lỗi.

### 9.3. Những gì bộ kiểm thử đã và chưa chứng minh

Đã kiểm tra:

- Lịch commit và kết quả ba chế độ trùng nhau trong ca được định nghĩa.
- Thêm 1–128 lần down trùng trước một up không thay số lần đảo chốt.
- Hai nguồn cùng tham gia một chu kỳ không tạo hai toggle.
- Hold vẫn còn khi một nguồn thả mà nguồn khác còn giữ.
- Hủy không tạo tap thành công; event epoch cũ không thay trạng thái.
- Đổi mode phải trung tính và có cử chỉ mới.
- Tap lúc cooldown không được lưu để tưới bù.
- Nạp nước, đổi chậu, khả dụng trở lại không hồi sinh ý định cũ.
- Input sai bị từ chối không làm mutation một phần trong các ca đã thử.
- Chạy dài giữ tiến độ, nước, số nguồn và nhật ký trong giới hạn.

Chưa kiểm tra: thiết bị vật lý, touch hit-test, trình đọc màn hình, render, độ trễ đầu vào, vòng đời OS, engine, mạng hay sự thoải mái của người chơi. Mẫu đồng bộ một tiến trình không bảo đảm transaction phân tán. Nhật ký 16 dòng không dùng được làm lịch sử khôi phục. Kiểm thử trên ba ID nguồn không chứng minh mô hình mọi thiết bị trợ năng.

## 10. Tích hợp engine mà không nhận đầu vào hai lần

### 10.1. Chọn một đường chuẩn hóa

Ở Godot 4.5, tài liệu phân biệt xử lý từng `InputEvent` và truy vấn mức trạng thái qua `Input`; `InputEvent.is_action_pressed` có tham số liên quan echo. Điều này hữu ích để chọn đường xử lý cạnh khác với mức giữ. Xem [Input examples](https://docs.godotengine.org/en/4.5/tutorials/inputs/input_examples.html) và [InputEvent](https://docs.godotengine.org/en/4.5/classes/class_inputevent.html).

Không vừa đảo chốt trong callback event, vừa đảo chốt ở vòng polling “just pressed”. Một input được xử lý qua hai đường sẽ đảo hai lần và nhìn như không nhận. Chọn một adapter tạo cạnh chuẩn hóa; nếu polling được dùng để đối soát trung tính, nó không đồng thời tạo một cú tap thứ hai.

Adapter cần thực hiện theo thứ tự:

1. Xác nhận người chơi và context đang sở hữu binding.
2. Loại đường mô phỏng trùng, chẳng hạn touch phát thêm mouse tương thích.
3. Ánh xạ hành động và nguồn ổn định, không dùng tên hiển thị làm ID.
4. Phân biệt down/up/cancel; không biến repeat thành cử chỉ mới.
5. Gắn epoch hiện tại ngay khi xếp event vào hàng đợi của action.
6. Chuyển cạnh theo thứ tự vào gate.
7. Đọc intent đúng một lần tại tick công việc.
8. Cập nhật phản hồi từ kết quả sau commit.

Nếu engine xử lý event và tick trên hai luồng, không chia sẻ trực tiếp `Set` đang bị sửa. Chụp snapshot hoặc dùng hàng đợi hữu hạn có thứ tự và ranh giới tick rõ ràng. Phải nêu cách xử lý overflow và sự kiện hủy ưu tiên; “khóa bằng mutex” chưa tự định nghĩa ý nghĩa của callback tới muộn.

### 10.2. Repeat của hệ điều hành không phải bộ lập lịch gameplay

Đặc tả [UI Events](https://www.w3.org/TR/uievents/#dom-keyboardevent-repeat) có thuộc tính `KeyboardEvent.repeat`; nhịp lặp liên quan cấu hình môi trường. Trong ví dụ, down trùng cùng nguồn chỉ cập nhật việc nguồn đó vốn đang giữ, không đảo chốt và không tăng tiến độ.

Ở nền tảng không có cờ repeat, vẫn có thể bảo vệ chu kỳ bằng trạng thái nguồn đã down. Tuy nhiên adapter phải biết sự kiện nguồn nào, nếu không hai phím thật và hai bản sao có thể bị gộp sai. Hãy thử cả binding chính, thay thế và tổ hợp do hệ điều hành cung cấp.

Không chặn toàn bộ phím lặp trong trình soạn tên vườn. Nhập văn bản và hành động gameplay thuộc context khác, có hợp đồng khác. Lọc echo của action không có nghĩa tự viết lại hệ thống nhập văn bản.

### 10.3. Con trỏ và giao diện cài đặt

Nút chọn mode nên hoạt động với bàn phím, tay cầm và phương án trỏ được hỗ trợ. Người chơi phải bật được lựa chọn mà không cần thực hiện chính cử chỉ đang gây rào cản.

Đối với touch/mouse:

- Adapter xác định xuống trong mục tiêu, điều kiện thả hợp lệ và trường hợp kéo hủy.
- Sau hủy không phát activation từ sự kiện mouse tương thích tới muộn.
- Thay layout trong lúc giữ không tự chuyển cử chỉ sang nút khác.
- Nút dừng không biến mất chỉ vì thông báo công việc đang hiện.
- Không dùng hover làm cách duy nhất biết chốt đang bật.
- Nếu hỗ trợ pointer capture, mất capture phải được phân tích theo ngữ cảnh; không mặc định là “đã click”.

Mã mẫu đã chuẩn hóa nên cố ý không quyết định phần hình học này. Cần kiểm tra trên UI thực tế, không chỉ gọi `edge("up")` trong test.

### 10.4. Thay đổi cài đặt giữa hành động

Một policy đơn giản là áp dụng mode mới ở ranh giới rõ ràng:

- Hiện mô tả lựa chọn trước khi xác nhận.
- Khi áp dụng, dừng hành động và tăng epoch.
- Cập nhật glyph/hướng dẫn theo binding hiện tại.
- Đợi trung tính.
- Không tự bật lại dựa trên mode cũ.
- Cho phép khôi phục lựa chọn và có đường thoát dùng được.

Chỉ lưu `mode` trong sở thích người chơi; không lưu `latched=true`, nguồn đang down hoặc `pending=true`. Lần tải save tiếp theo không nên tự tưới khi chưa có ý định mới.

Lưu preference thất bại phải được mô tả trung thực: “Đã áp dụng cho phiên này, chưa lưu được” khác “Đã lưu”. Code mẫu không có lưu đĩa nên không được dùng để chứng minh độ bền dữ liệu.

## 11. Phản hồi dễ nhận biết và đường dừng dễ tìm

### 11.1. Cho biết đang ở trạng thái nào

Một nhãn phù hợp với hành động có thể là:

| Trạng thái thật | Ví dụ văn bản | Không nên hiện |
|---|---|---|
| Toggle tắt | “Tưới lặp: Tắt. Nhấn để bật.” | Chỉ một icon xám |
| Toggle bật và còn điều kiện | “Tưới lặp: Bật. Nhấn lại để dừng.” | “Đã tưới” khi chưa commit |
| Đang cooldown | “Đang tưới — lượng tiếp theo theo nhịp.” | Báo lỗi mỗi tick |
| Hết nước | “Đã dừng: hết nước.” | “Vẫn đang tưới” do chốt cũ |
| Chậu hoàn tất | “Chậu đã đủ nước. Tưới lặp đã dừng.” | Tự chọn chậu bên cạnh |
| Chờ trung tính | “Thả nút tưới để nhận thao tác mới.” | Im lặng như game bị treo |
| Không khả dụng | “Đã dừng: chậu không còn tương tác được.” | Giữ hướng dẫn cũ mãi |

Nhãn thực tế cần gọn, dịch được và kiểm tra theo ngôn ngữ mục tiêu. Không bắt thông báo đầy đủ mỗi 100 ms; trạng thái liên tục và sự kiện một lần cần kênh khác nhau.

### 11.2. Nhiều tín hiệu không phải nhiều lần báo cùng một câu

Có thể dùng icon có trạng thái, nhãn văn bản và một âm/cue tùy chọn khi đổi chốt. Chỉ màu xanh/đỏ không đủ truyền nghĩa bật/tắt. [XAG 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) là nguồn đối chiếu cho việc cung cấp kênh thông tin thay thế.

Một cue đổi chốt nên phát khi trạng thái đổi thật, không mỗi frame chốt còn bật. Nếu game có lời đọc, tránh đọc tiến độ từng lượng nước khi người chơi chỉ cần biết bật, dừng và hoàn tất. Người chơi cần có tùy chọn phù hợp, và kiểm thử âm thanh tắt hoặc giao diện không nhìn trực tiếp phải xem thông tin có còn dùng được không.

Không kết luận “đã tiếp cận được với người không nhìn thấy” chỉ vì có tiếng bíp. Cần tên hành động, nghĩa trạng thái, cách dừng và đường điều hướng được truyền bằng kênh họ dùng được, rồi thử trong môi trường thật.

### 11.3. Hủy không làm người chơi chịu hình phạt ẩn

Trong ca này, dừng không trừ thêm nước và không xóa tiến độ. Nếu một cơ chế đòi chi phí khi khởi động, phí khi hủy hay thời gian hồi sau hủy, hãy hiển thị và áp dụng nhất quán. Nếu thay chế độ khiến người dùng trả phí thêm dù chỉ đang tìm cách điều khiển phù hợp, đó là quyết định sản phẩm cần xem lại, không phải chi tiết của input adapter.

Nhịp tối đa bằng nhau không chứng minh công bằng tuyệt đối. Người chọn toggle có thể dành chú ý cho việc khác; người chọn tap có thể thích kiểm soát từng lượng. Mục tiêu là quyền thực hiện chức năng và thông tin rõ, không phải mô phỏng cùng sức ép cơ bắp.

## 12. Kiểm tra trải nghiệm có giới hạn và có bằng chứng

### 12.1. Tách kiểm thử thuật toán khỏi thử với con người

Ba lớp bằng chứng nên được ghi riêng:

1. **Mô hình:** các assertion như trong chương trình.
2. **Tích hợp:** thiết bị, engine, UI, vòng đời cửa sổ và build thực.
3. **Trải nghiệm:** người tham gia hiểu lựa chọn, khởi động/dừng được và hoàn thành công việc theo cách phù hợp.

Một báo cáo 17931 checks PASS chỉ thuộc lớp đầu. Không thay con số đó bằng “17931 ca tiếp cận” hoặc suy mọi người đều giảm mỏi. Những kết luận liên quan sự thoải mái cần người tham gia tự mô tả; không chẩn đoán y khoa hay ép họ tiếp tục để lấy đủ dữ liệu.

### 12.2. Một buổi thử nhỏ cho Vườn Nắng

Mời người tham gia tự chọn thiết bị và chế độ, giải thích quyền nghỉ hoặc dừng, không yêu cầu họ chứng minh một giới hạn cơ thể. Dùng tình huống an toàn trong trò chơi:

- Tìm cài đặt và nói họ hiểu nó làm gì.
- Tưới một chậu rồi chủ động dừng trước khi đủ.
- Tiếp tục và hoàn tất chậu.
- Mở menu trong lúc hành động còn bật.
- Trở lại và xác nhận hành động không tự khởi động.
- Đổi sang chậu khác, thử hết nước rồi nạp lại.
- Đổi phương thức nhập và kiểm tra hướng dẫn còn đúng.

Có thể ghi thời gian hoàn thành nhiệm vụ UI, số kích hoạt ngoài ý muốn, số lần cần trợ giúp và mô tả trạng thái bằng lời của họ. Không xem làm chậm là lỗi người chơi. Nếu họ không muốn thử hold, vẫn đánh giá phương án họ chọn; không bắt dùng chế độ gây khó chỉ để so trực tiếp.

### 12.3. Ma trận kiểm tra tích hợp

| Chiều | Ví dụ cần thử | Dấu hiệu phải điều tra |
|---|---|---|
| Thiết bị | Bàn phím, tay cầm, touch, thiết bị thay thế được hỗ trợ | Một thiết bị không thể dừng hoặc không mở được cài đặt |
| Chu kỳ event | Down trùng, up thiếu, cancel, hai binding | Toggle hai lần hoặc chốt kẹt |
| Vòng đời | Blur, disconnect, modal, đổi cảnh | Quay lại tự tưới |
| Thời gian | Render nhanh/chậm, pause dài | Tưới nhanh theo FPS hoặc có đợt bù |
| Gameplay | Xong chậu, hết nước, khóa chậu, đổi generation | Tiêu nước sai hoặc tưới đối tượng mới |
| Phản hồi | Tắt âm, không dùng màu, text lớn, bản dịch dài | Không biết đang bật hay dừng |
| Sở thích | Đổi mode khi giữ, tải profile, lưu thất bại | Event cũ kích hoạt mode mới |
| Ngữ cảnh nhiều người | Overlay chỉ tạm dừng input cục bộ | Tưởng toàn bộ thế giới đã dừng |

Nhịp input, tính dễ tìm của lựa chọn và thời gian giới hạn của công việc là các vấn đề riêng. [XAG 108: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) và [XAG 116: Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits) cung cấp hai phạm vi đối chiếu khác nhau: XAG 108 bàn về tùy chọn độ khó theo cơ chế, còn XAG 116 tập trung giới hạn thời gian của tương tác UI không phải cơ chế cốt lõi. Không diễn giải XAG 116 thành một yêu cầu chung phải bỏ mọi bộ đếm gameplay. Chỉ thêm toggle không tự giải quyết các rào cản còn lại.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
|---|---|---|
| Bấm một lần nhưng bật rồi tắt | Xử lý cả down và up, hoặc hai đường input | Ghi cạnh đã chuẩn hóa, chọn đúng một nơi đảo chốt |
| Giữ lâu làm toggle liên tục | Echo bị coi là cử chỉ mới | Thêm down trùng cùng nguồn vào test; giữ chủ chu kỳ tới lúc thả |
| Tay cầm giữ nhưng không lặp | Chờ key-repeat như bàn phím | Đọc mức ý định tại tick, không chờ event lặp |
| FPS cao tưới nhanh hơn | Commit ở render callback | Đặt nhịp trong gameplay và so lịch commit |
| Đóng menu là tưới ngay | Phục hồi chốt hoặc thả cũ kích hoạt | Invalidate epoch, chờ trung tính và cử chỉ mới |
| Kéo để cuộn rồi vẫn bật | Cancel được coi là up thành công | Hủy riêng cử chỉ, không phát activation |
| Chỉ thả phím đầu là dừng dù pad còn giữ | Chỉ lưu một Boolean cho mọi nguồn | Theo dõi tập nguồn có giới hạn |
| Hai binding làm đảo hai lần | Mỗi up đều được tính là tap | Một chủ cử chỉ cho mỗi chu kỳ trung tính |
| Nạp nước là tưới trở lại | Hết nước chỉ tạm ẩn hiệu ứng, không hủy ý định | Xóa chốt khi hết nước, nạp không khởi động |
| Đổi chậu làm tưới nhanh | Reset `nextAllowed` | Giữ nhịp của hành động qua retarget |
| Bấm nhanh rồi dừng nhưng game còn làm | Có hàng đợi tap vô hạn | Gộp hoặc giới hạn, hết hạn và có quyền hủy |
| Event cũ làm đồng hồ đi lùi | Xử lý timestamp trước hoặc không có epoch | Loại epoch cũ; kiểm tra thời gian trong epoch hiện tại |
| UI nói đang tưới nhưng không tiến | Trình bày chốt như kết quả commit | Tách ý định, khả dụng và tiến độ xác nhận |
| Thông báo âm thanh quá nhiều | Phát cue cho trạng thái mỗi tick | Báo chuyển trạng thái và kết quả quan trọng, không spam frame |
| Người chơi không bật được hỗ trợ | Menu đòi chính thao tác phức tạp đó | Kiểm tra đường vào lựa chọn bằng input đơn được hỗ trợ |
| “All-up” nhưng nút thật vẫn giữ | Adapter suy trung tính từ frame im lặng | Lấy mẫu mọi binding, không mở khóa bằng thiếu event |
| Dữ liệu lỗi làm đổi nửa trạng thái | Kiểm tra sau mutation | Xác thực toàn bộ packet trước khi sửa |
| Báo cáo khẳng định tiếp cận toàn diện | Chỉ có test số học | Ghi rõ lớp bằng chứng và việc chưa thử |

Khi điều tra, ghi mode, epoch, nguồn, phase, blocked, held, latched, pending, tick, nextAllowed và lý do từ chối. Không cần ghi dữ liệu cá nhân hoặc suy luận tình trạng sức khỏe. Giới hạn nhật ký và có chính sách xóa; ví dụ chỉ giữ 16 sự kiện cuối trong RAM.

## 14. Bài thực hành

Các bài độc lập, mỗi bài tạo gate và công việc mới. Không cộng dồn nước hay epoch từ bài trước. Dùng API trong khối mã; không bỏ điều kiện kiểm tra để làm kết quả khớp.

### Bài 1 — Tương đương khi đích công việc thay đổi

Tạo chậu `fern` generation 1, goal 5, progress 0, enabled true. Có 8 nước, nhịp 3 tick. Chạy tick 0–12.

- Tap: nhấn/thả ngay trước tick 0, 3, 6, 9, 12.
- Hold: giữ từ trước tick 0 qua tick 12.
- Toggle: bật trước tick 0.

Xuất lịch commit, tiến độ, nước, tổng commit, nhịp kế tiếp và trạng thái dừng. Viết kiểm thử so ba kết quả. Giải thích vì sao việc người chơi tap chậm hơn trong bản thật không phải một vi phạm tương đương chức năng.

### Bài 2 — Một chu kỳ có nhiều nguồn và echo

Dùng toggle, chậu mặc định 0/4, nước 8, nhịp 3. Đã xác nhận trung tính lúc ms 0. Lần lượt:

1. key down 10; down trùng 20; down trùng 30; key up 40.
2. Chạy tick 0.
3. touch down 50; pad down 60; touch up 70; pad up 80.
4. Chạy tick 1.
5. pad down 90; pad up 100.
6. Chạy tick 2 rồi tick 3.

Lập bảng chốt sau các bước 1, 3, 5 và kết quả bốn tick. Chỉ ra event nào không được tính thành lần đảo chốt. Các mốc ms là thứ tự giao diện; không tự đổi chúng thành tick.

### Bài 3 — Đổi mục tiêu mà không đi vòng cooldown

Dùng hold, chậu mặc định, nước 8, nhịp 3. Arm rồi down ms 0, chạy tick 0. Đổi sang chậu `mint` generation 2, goal 4, progress 0 ở ms 1. Người chơi đã thả mọi nguồn, adapter xác nhận trung tính ms 2 rồi nhận down ms 3.

Chạy tick 1, 2, 3. Xuất tiến độ của chậu mới, nước, tổng commit và `nextAllowed`. Event up từ epoch trước tới sau đổi chậu phải làm gì? Đề xuất một test chứng minh đổi chậu không tăng tốc.

### Bài 4 — Nạp lại không làm hồi sinh chốt cũ

Dùng toggle, chậu mặc định, nước ban đầu 1. Bật chốt trước tick 0 và chạy tick 0. Nạp thêm 2 nước, chạy tick 1 và 2 mà không có input mới.

Sau đó mọi nguồn đã thả; xác nhận trung tính ms 3, nhấn/thả ms 4–5, chạy tick 3–6. Tìm lịch commit, tiến độ cuối, nước cuối và nguyên nhân dừng. Vì sao không được tự nhận “giữ chốt” từ trước khi hết nước?

### Bài 5 — Tạm dừng và hai đồng hồ

Dùng hold, chậu mặc định, nước 8, nhịp 3. Arm, down ms 10, chạy tick 0. Gọi `step(1,{paused:true})`; thời gian giao diện sau đó tiến tới ms 20000.

Xác nhận trung tính ở ms 20000, nhận down ms 20001 rồi chạy các tick 1, 2, 3 sau tiếp tục. Xuất tick đang lưu ngay sau paused, ba kết quả sau tiếp tục và nước cuối. Thêm test rằng một cuộc gọi `step(3)` ngay sau paused bị từ chối trước mutation.

### Bài 6 — Gộp yêu cầu và không có đợt bù

Dùng tap, chậu mặc định, nước 8, nhịp 3. Arm, gửi 100 cặp down/up với ms tăng, nhưng chưa chạy tick nào. Sau đó chạy tick 0, 1, 2, 3 không có input mới.

Xuất số commit và lịch. Tiếp đó tạo **ca mới**, gửi một tap trước tick 0 và một tap trước tick 1, chạy tick 0–3. So lý do tick 1 và hành vi ở tick 3. Nếu muốn lưu tap tới mốc hợp lệ, cần thay hợp đồng nào và thêm những phép thử nào?

### Bài 7 — Đổi mode, event cũ và input sai

Tạo gate hold đã arm, nhận down ms 10; lưu epoch cũ. Gọi `invalidate(20,"toggle")`.

- Mẫu allUp=false tại ms 30 có mở khóa không?
- Event up ms 40 mang epoch cũ có đảo chốt không?
- Sau mẫu trung tính đúng epoch ms 50, trạng thái chốt là gì?
- Sau một click mới ms 60–61, trạng thái chốt là gì?

Chụp `view` rồi thử nguồn lạ, ms NaN, Boolean sai và đổi mode không hợp lệ. Chứng minh từng lời gọi lỗi không thay view. Không suy rằng tất cả lỗi engine đã được bao phủ chỉ từ bốn ca này.

<details>
<summary>Đáp án và giải thích để tự đối chiếu</summary>

### Đáp án 1

Cả ba commit ở `[0,3,6,9,12]`. Cuối ca: progress 5, water 3, commits 5, nextAllowed 15, stopped complete, gate blocked. Một lần commit chỉ diễn ra khi có nhu cầu và tới nhịp. Giữ/toggle không tự được nhịp ngắn hơn.

Tap chậm hơn có thể kéo dài thời gian nhưng vẫn giữ mọi kết quả đã hợp lệ và hoàn tất được. Tương đương chức năng không đòi cùng hoạt động cơ bắp hoặc cùng số event thô.

### Đáp án 2

Sau bước 1 chốt bật. Hai down trùng cùng key không tạo thêm cử chỉ. Tick 0 commit: progress 1, water 7, nextAllowed 3.

Trong bước 3, touch sở hữu chu kỳ mới; touch up đảo chốt về tắt. Pad tham gia khi touch đã down không có quyền tạo thêm lượt đảo, nên pad up giữ chốt tắt. Tick 1 idle.

Bước 5 là một chu kỳ mới từ trung tính; chốt bật. Tick 2 cooldown vì chưa tới 3. Tick 3 commit: progress 2, water 6, tổng commit 2, nextAllowed 6. Ý định vẫn bật sau tick 3 vì chậu chưa xong và còn nước.

### Đáp án 3

Tick 0 commit cho chậu cũ, nên nước 7 và nextAllowed 3. Retarget hủy input nhưng giữ nhịp. Với input mới, tick 1 và 2 cooldown; tick 3 commit cho mint. Cuối ca: mint progress 1, water 6, tổng commit 2, nextAllowed 6.

Up epoch cũ bị bỏ qua, không làm thả nguồn của cử chỉ mới hoặc đổi ý định. Test có thể khẳng định không có commit tại tick 1 dù target đã đổi và ý định mới đang giữ.

### Đáp án 4

Tick 0 commit rồi hết nước: gate khóa, chốt tắt. Nạp hai nước không thay việc đó, tick 1 và 2 idle.

Sau cử chỉ mới, tick 3 commit; tick 4 và 5 cooldown; tick 6 commit rồi hết nước. Lịch `[0,3,6]`, progress 3, water 0, tổng commit 3, nextAllowed 9, stopped empty. Chậu cần 4 nên chưa complete.

Chốt cũ thể hiện ý định trước khi công việc bị dừng. Nạp tài nguyên không phải hành động xác nhận người chơi muốn tiếp tục tiêu nó.

### Đáp án 5

Paused không tiêu thụ tick 1, nên tick được lưu vẫn là 0. nextAllowed vẫn 3. Một bước nhảy thẳng tới tick 3 khi đang chờ tick 1 bị từ chối.

Sau trung tính và down mới: tick 1 cooldown, tick 2 cooldown, tick 3 commit. Tổng hai commit, progress 2, water 6. Hai mươi giây giao diện không trở thành hai trăm tick tưới bù.

### Đáp án 6

Một trăm click trước tick đầu chỉ giữ `pending=true`. Tick 0 commit, tick 1–3 idle; lịch `[0]`, một commit.

Trong ca mới: tick 0 commit; tap trước tick 1 bị tiêu thụ ở tick 1 với cooldown. Tick 2 idle, tick 3 idle, vẫn chỉ một commit. Không có backlog.

Muốn đợi nhịp cần định nghĩa dung lượng yêu cầu, thời hạn, điều kiện hủy, quyền gắn mục tiêu và cách xử lý đổi scene. Cần test nhấn nhiều, stop trước mốc, đổi target, queue overflow, pause và sự kiện cũ. Không chỉ đổi Boolean thành mảng vô hạn.

### Đáp án 7

AllUp=false không mở khóa. Up epoch cũ bị bỏ qua. Trung tính đúng epoch chỉ mở khóa, chốt vẫn tắt. Click mới ms 60–61 mới bật chốt.

Dữ liệu sai được kiểm tra trước mutation. Với mỗi lời gọi, so đầy đủ view trước và sau; kỳ vọng có lỗi và view như cũ. Đây là thuộc tính trong miền API đồng bộ của mẫu, không thay kiểm thử adapter thật.

</details>

## 15. Câu hỏi tự kiểm tra

1. Tại sao một lần keydown không đồng nghĩa một lần tưới?
2. Vì sao toggle cần phân biệt chốt ý định với tiến độ đã commit?
3. Mẫu trung tính khác gì việc một frame không có event?
4. Khi đổi mode trong lúc giữ, vì sao không giữ nguyên chốt hoặc diễn giải up cũ?
5. Một lần tưới đã commit có bị hủy ngược bởi lệnh dừng không?
6. Tại sao nhịp của hold không nên lấy từ key-repeat hoặc FPS?
7. Nếu bỏ qua giới hạn hàng đợi, người chơi có thể gặp điều gì sau khi đã dừng?
8. Bộ test mô hình PASS còn thiếu bằng chứng nào để nói trải nghiệm phù hợp?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Keydown chỉ là tín hiệu, không phải kết quả.** Một down có thể là echo hoặc tới khi gate còn khóa; ngay cả ý định hợp lệ cũng phải qua kiểm tra chậu, nước và nhịp của `WaterTask`. Ví dụ down lúc chưa trung tính không có quyền tạo commit.
2. **Chốt thuộc ý định; tiến độ thuộc trạng thái đã xác nhận.** Toggle bật có thể đang chờ cooldown hoặc bị công việc dừng. UI phải đọc tiến độ sau commit và phản ánh rõ bật, chờ hoặc dừng, không suy “đã tưới” từ `latched=true`.
3. **Trung tính là một quan sát đầy đủ của adapter.** Không có event trong một frame vẫn có thể là phím đang giữ hoặc thiếu sự kiện up. Chỉ mở khóa khi mẫu đáng tin xác nhận mọi binding liên quan đã thả; mở khóa không tự tạo ý định.
4. **Đổi mode làm chu kỳ cử chỉ cũ mất hiệu lực.** Giữ nguyên chốt hoặc diễn giải up cũ theo mode mới có thể bật tưới ngoài ý muốn. Tăng epoch, xóa ý định, chờ trung tính rồi nhận cử chỉ mới ngăn việc chuyển nghĩa âm thầm đó.
5. **Không; dừng chỉ ngăn các commit tương lai trong hợp đồng này.** Lượng nước đã trừ và tiến độ đã tăng vẫn giữ nguyên. Nếu sản phẩm cần hoàn tác, phải thiết kế giao dịch ngược và phản hồi riêng, không giả vờ lần commit chưa xảy ra.
6. **Nhịp là luật gameplay, không phải thuộc tính thiết bị hay tần số render.** Key-repeat phụ thuộc môi trường, còn FPS thay đổi theo máy. Cùng `nextAllowed` cho ba mode làm lịch xác nhận không tăng tốc chỉ vì người chơi giữ nút hay dùng máy nhanh hơn.
7. **Backlog có thể tiếp tục tiêu nước sau khi người chơi tưởng đã dừng.** Mẫu chỉ giữ một yêu cầu tap và tiêu thụ nó ngay khi xét, kể cả bị cooldown chặn. Muốn buffer phải thêm dung lượng, hạn dùng, quyền hủy và gắn đúng đối tượng/ngữ cảnh, rồi thử overflow cùng sự kiện cũ.
8. **Còn thiếu bằng chứng tích hợp và trải nghiệm.** Cần kiểm tra adapter, thiết bị thật, UI/đường dừng, phản hồi và vòng đời build; thử tự nguyện với người chơi để biết họ có tìm, hiểu và dùng được lựa chọn không. Assertion số học không đo sự thoải mái hay chứng nhận tiếp cận toàn diện; luôn tôn trọng quyền nghỉ/dừng và không yêu cầu chẩn đoán.

</details>

Khi giải thích được cả ví dụ phản chứng, người học mới nên nối adapter vào engine.

## 16. Checklist nghiệm thu

Trước khi chuyển ví dụ vào dự án, ghi kết quả kiểm tra và bằng chứng tương ứng:

- [ ] Mô tả được tap, hold, toggle và thực hiện được đường dừng riêng trong từng mode; không cần tổ hợp khó hơn để hủy.
- [ ] Chạy ba ca độc lập cùng dữ kiện và so lịch commit, tiến độ, nước, nhịp kế tiếp và tự dừng; chỉ khác chuỗi cử chỉ.
- [ ] Thay số echo hoặc FPS ở adapter thử nghiệm mà không thay nhịp commit; không sửa gameplay trong render callback.
- [ ] Hủy con trỏ hoặc mất quyền nhập không phát tap thành công; event up cũ không đảo chốt mới.
- [ ] Đổi mode, binding hoặc scene tăng epoch và xóa held/latched/pending trước khi nhận ngữ cảnh mới.
- [ ] Sau invalidate, gate chỉ mở lại từ mẫu mọi binding đã thả; frame im lặng hoặc allUp=false không được dùng thay bằng chứng trung tính.
- [ ] Retarget buộc cử chỉ mới và giữ nextAllowed; test đổi chậu không tạo commit sớm hơn nhịp.
- [ ] Hoàn tất hoặc hết nước giữ commit cuối rồi xóa ý định; nạp nước hay mở khóa chậu không tự tiếp tục.
- [ ] Hướng dẫn theo đúng mode/binding; trạng thái bật, chờ và dừng có nghĩa rõ ngoài màu sắc, cùng phản hồi không spam mỗi tick.
- [ ] Preference chỉ lưu cấu hình, không lưu chốt đang bật; tải lại hoặc tiếp tục sau pause không tự tiêu tài nguyên.
- [ ] Yêu cầu tap chỉ có dung lượng đã công bố, nhật ký không vượt 16 dòng trong mô hình; không có đợt tưới bù sau ngừng nhập.
- [ ] Báo cáo tách rõ assertion mô hình, kiểm thử thiết bị/engine/UI và thử trải nghiệm tự nguyện; không suy chứng nhận tiếp cận từ bộ test.

## 17. Tài liệu tham khảo

Các nguồn dưới đây đã được đối chiếu khi soạn bài. Khóa phiên bản engine theo dự án; tài liệu trực tuyến có thể thay đổi. Dữ kiện Vườn Nắng, API, giới hạn số và các thuật toán ở đây là mô hình tự xây dựng, không phải một implementation chuẩn được các nguồn xác nhận.

1. [Xbox XAG 107 — Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input): đối chiếu rào cản đầu vào và phương án thay thế.
2. [Xbox XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): phân biệt cấu hình yêu cầu gameplay với kiểu nhập.
3. [Xbox XAG 116 — Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits): đối chiếu các rào cản thời gian còn lại.
4. [Xbox XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): đối chiếu kênh thông tin thay thế.
5. [Godot 4.5 — Input examples](https://docs.godotengine.org/en/4.5/tutorials/inputs/input_examples.html): phân biệt xử lý sự kiện và đọc mức đầu vào.
6. [Godot 4.5 — InputEvent](https://docs.godotengine.org/en/4.5/classes/class_inputevent.html): các thuộc tính/phương thức sự kiện cần kiểm tra khi viết adapter.
7. [W3C Pointer Events Level 3](https://www.w3.org/TR/pointerevents3/#the-pointercancel-event): sự kiện hủy luồng con trỏ; không phải hướng dẫn hit-test hoàn chỉnh cho game.
8. [W3C UI Events — KeyboardEvent.repeat](https://www.w3.org/TR/uievents/#dom-keyboardevent-repeat): phân biệt event lặp của môi trường khỏi lịch công việc; bản tài liệu được truy cập là Working Draft.
