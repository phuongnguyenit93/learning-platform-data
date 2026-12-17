# Hỗ trợ tạm dừng, tiếp tục và chơi khi không có mạng

> **Trọng tâm bài học:** Điều phối tạm dừng, tiếp tục và khả năng chơi cục bộ bằng trạng thái có chủ sở hữu, không để một callback đến muộn tự quyết định thay người chơi. **Nguyên tắc cốt lõi:** Chỉ chạy lại khi mọi lý do chặn đã được giải quyết, loại đầu vào của thế hệ cũ và chỉ khẳng định tiến trình hay nội dung đã sẵn sàng theo đúng bằng chứng được xác nhận.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

- Phân biệt tạm dừng trong phiên, trở lại ứng dụng còn sống, tải lại từ tiến trình đã lưu và khởi động khi không có mạng.
- Liệt kê hệ thống nào dừng, tiếp tục hoặc phải xác minh lại khi đổi trạng thái.
- Tổ chức quyền tạm dừng theo chủ sở hữu để một menu không tự ý xóa yêu cầu dừng của hệ điều hành.
- Ngăn đầu vào đang giữ và sự kiện đã xếp hàng từ trước kích hoạt thao tác sau khi tiếp tục.
- Đọc đúng quan hệ giữa revision đang chơi, revision đã chụp và revision được xác nhận trong quy trình lưu.
- Thiết kế kiểm tra khả năng ngoại tuyến dựa trên phạm vi nội dung, phiên bản và bằng chứng cục bộ, không chỉ dựa vào biểu tượng mạng.
- Kiểm tra callback đến muộn, mất focus, mở lại từ tiêu đề và việc thiếu tài nguyên bằng ví dụ có kết quả dự kiến.

## 1. Bối cảnh và giới hạn bài học

Một người đang tưới luống cây trong trò chơi chơi đơn mở menu rồi chuyển sang ứng dụng khác. Khi quay lại, họ mong thấy nguyên luống cây, không bị tiêu hao nước do nút còn giữ, không bị chạy bù hàng nghìn bước và không bị buộc chờ một bảng xếp hạng tải từ mạng. Nếu ứng dụng đã bị đóng trong lúc ở nền, họ lại cần một lời hứa khác: tiếp tục từ bản tiến trình nào đã thực sự được xác nhận?

Đây không chỉ là ba nút trên giao diện. Tạm dừng là quyền chặn một phần hệ thống; tiếp tục là một chuyển trạng thái có điều kiện; chơi ngoại tuyến là khả năng hoàn thành một phạm vi trò chơi mà không cần một phụ thuộc mạng bắt buộc. Ba việc liên quan nhau nhưng không thay thế cho nhau.

Bài học xây dựng hợp đồng cho một trò chơi khu vườn chơi đơn, sau đó hiện thực một mô hình JavaScript tự chứa. Mã chỉ kiểm tra quy tắc trong bộ nhớ. Nó không ghi tệp, không gọi dịch vụ, không cài bộ đệm ngoại tuyến và không mô phỏng giấy phép hay quyền truy cập của một sản phẩm thật.

Kiến thức đầu vào gồm vòng lặp cập nhật, state machine, snapshot dữ liệu và sự khác nhau giữa yêu cầu bất đồng bộ với kết quả đã xác nhận. Không cần một engine cụ thể để chạy ví dụ.

Phạm vi là trải nghiệm chơi đơn cục bộ, không có mô phỏng thế giới bên ngoài tiếp tục chạy thay người chơi. Những trò chơi cố ý có thời gian thực, phiên chia sẻ hoặc hành động do máy chủ quyết định cần hợp đồng khác. Không thể suy từ `paused = true` rằng mọi dịch vụ hoặc mọi người tham gia đã dừng.

Trong bài này, “đã xác nhận” trong mã luôn có hậu tố mô hình: một hàm kiểm thử đã chấp nhận snapshot trong RAM. Khi tích hợp sản phẩm, ứng dụng phải thay lớp này bằng bộ lưu có hợp đồng lỗi và độ bền rõ ràng.

## 2. Bốn trải nghiệm thường bị gom vào một chữ “tiếp tục”

### 2.1. Tạm dừng trong một tiến trình đang sống

Người chơi mở menu, đọc tùy chọn hoặc xem hướng dẫn. Thế giới vẫn tồn tại trong bộ nhớ. Với chính sách của khu vườn:

- Luống cây, số nước và đồng hồ mô phỏng không thay đổi.
- Giao diện menu vẫn nhận điều khiển.
- Các thao tác gameplay đã giữ hoặc đang chờ xử lý bị vô hiệu hóa.
- Việc lưu snapshot có thể hoàn tất, nhưng không được chạy một bước mô phỏng để “giúp lưu”.
- Thông báo lỗi lưu vẫn có thể được trình bày mà không buộc tiếp tục trò chơi.

Tạm dừng không nhất thiết tạo một bản lưu. Nếu tiến trình bị kết thúc trước khi lưu được xác nhận, dữ liệu chỉ còn trong RAM có thể mất.

### 2.2. Quay lại sau khi mất focus hoặc xuống nền

Có thể tiến trình còn sống nhưng thiết bị điều khiển, cửa sổ, trình kết xuất hay tài nguyên phải được kiểm tra lại. Thay vì cho nhân vật tự hành động ngay khi cửa sổ xuất hiện, trò chơi đưa ra lớp “Sẵn sàng tiếp tục”.

Lớp này không phải một thử thách tốc độ. Người chơi được đọc lại ngữ cảnh, kiểm tra thiết bị và chủ động xác nhận. Việc xác nhận không đồng thời được tính là nút tưới cây.

Focus và khả năng nhìn thấy cũng không đồng nhất. Một ứng dụng có thể đang nhìn thấy nhưng không nhận đầu vào; một sự kiện focus có thể đến trước sự kiện hiển thị. Thiết kế nên chịu được cả hai thứ tự thay vì dựa vào một chuỗi callback duy nhất.

### 2.3. Tiếp tục sau khi ứng dụng đã đóng

Đây là đường tải dữ liệu: đọc bản được chọn, kiểm tra schema và nội dung, dựng trạng thái tạm, rồi công bố thành thế giới hiện hành. Không có lý do gì để phục hồi handle của nút đang giữ hoặc một callback âm thanh từ phiên cũ.

Một màn hình “Tiếp tục” hữu ích phải cho biết điểm phục hồi thực tế, chẳng hạn “Ngày 2, luống phía đông, bản lưu cục bộ gần nhất”. Nếu không đọc được dữ liệu, hiển thị lựa chọn có kiểm soát, không âm thầm biến lỗi đọc thành “Bắt đầu mới”.

### 2.4. Bắt đầu hoặc tiếp tục khi không có mạng

Cần nói rõ “ngoại tuyến được việc gì”:

| Lời hứa | Điều kiện cần kiểm tra | Không tự suy ra |
|---|---|---|
| Chơi tiếp màn hiện tại | Logic và dữ liệu cần cho màn vẫn có thể dùng cục bộ | Mọi màn sau đều có sẵn |
| Khởi động lạnh ngoại tuyến | Bản thực thi, phụ thuộc khởi động, nội dung và dữ liệu cục bộ phù hợp | Tab đang mở được nghĩa là lần mở sau cũng được |
| Lưu tiến trình cục bộ | Bộ lưu hoạt động và đã trả kết quả theo hợp đồng | Snapshot còn trong RAM là đã ghi bền |
| Hoàn thành tuyến chơi đơn | Không có dịch vụ bắt buộc trong toàn bộ tuyến đã công bố | Chỉ cảnh đầu tiên chạy được là đủ |
| Xem thành tích cục bộ | Dữ liệu cục bộ đủ để dựng phần này | Điểm đã được gửi hoặc được công nhận trực tuyến |

Một phần nội dung thực sự cần dịch vụ thì phải ghi điều kiện đó. Không được giả kết quả xác thực, bỏ qua quyền truy cập hay sửa giấy phép để đổi một chức năng trực tuyến thành ngoại tuyến.

## 3. Viết hợp đồng sản phẩm trước khi chọn API

### 3.1. Đơn vị tạm dừng là hệ thống, không phải toàn ứng dụng

Bảng sau là chính sách của ví dụ, không phải mặc định của mọi engine:

| Hệ thống | Menu tạm dừng | Ứng dụng ở nền | Đã trở lại nhưng chưa xác nhận |
|---|---|---|---|
| Bước mô phỏng vườn | Dừng | Không chủ động chạy bù | Dừng |
| Gameplay input | Không nhận lệnh mới | Bỏ input cũ, yêu cầu trung tính lại | Chỉ UI nhận xác nhận |
| Menu và nhãn trạng thái | Tiếp tục khi ứng dụng còn được chạy | Có thể không được gọi | Tiếp tục |
| Hoạt ảnh trang trí của menu | Tùy chọn, tôn trọng giảm chuyển động | Không giả định còn chạy | Tùy chọn |
| Âm thanh gameplay | Tạm ngừng theo chính sách mixer | Theo khả năng nền tảng | Không dồn hiệu ứng cũ khi trở lại |
| Snapshot đã chụp | Bất biến | Có thể chờ ACK | Không bị thay bằng state mới khi ACK đến |
| Kiểm tra gói nội dung | Không tự tải màn mới | Có thể bị hoãn hoặc hủy | Xác minh trước khi bỏ chặn tài nguyên |
| Dịch vụ tùy chọn | Không phải điều kiện tiếp tục cục bộ | Có thể thất bại | Báo riêng, không khóa core loop |

Một nút “Tiếp tục” cần được đánh giá theo bảng này, không chỉ theo việc một biến boolean đã đổi.

### 3.2. Tách lời hứa giữ nguyên khỏi lời hứa khôi phục

Ví dụ có hai thông điệp khác nhau:

- **Trong phiên:** “Thế giới đang tạm dừng. Mọi thay đổi hiện tại vẫn ở trong phiên này.”
- **Bản lưu:** “Đã xác nhận bản tiến trình revision 7 theo bộ lưu cục bộ.” Nếu chưa có ACK phù hợp, thông điệp phải nói đang lưu, chưa xác nhận hoặc không rõ kết quả.

Không cần trình revision kỹ thuật cho người chơi. Có thể dùng thời điểm hoặc vị trí dễ hiểu, nhưng điều kiện chọn nhãn phải xuất phát từ dữ liệu xác nhận, không từ hiệu ứng dấu tích.

### 3.3. Xác định thao tác không tự xảy ra khi trở lại

Bốn điều không tự động trong khu vườn:

1. Không chạy bù mô phỏng cho thời gian ứng dụng không được chơi.
2. Không biến thao tác mở/đóng menu thành một hành động tưới.
3. Không đổi sang nội dung mới chỉ vì một tải nền cũ vừa hoàn tất.
4. Không ghi đè bản cục bộ bằng một bản khác chỉ vì kết nối mạng xuất hiện.

Một sản phẩm có thể chọn quy tắc khác, nhưng phải công bố và kiểm thử quy tắc đó. Đây không phải các chi tiết có thể để mặc cho lịch callback của nền tảng quyết định.

## 4. Quyền tạm dừng và máy trạng thái có nhiều nguyên nhân

### 4.1. Vì sao một biến boolean dễ bị xóa nhầm?

Giả sử menu đặt `paused = true`. Sau đó ứng dụng mất focus. Khi focus trở lại, callback đặt `paused = false`. Menu vẫn đang mở nhưng thế giới đã chạy.

Lỗi không nằm ở việc callback quá nhanh. Cả hai nơi đều đang nhận quyền điều khiển toàn bộ trạng thái. Cách sửa là mỗi nơi sở hữu một lý do dừng riêng.

Trong ví dụ, tập lý do có kích thước hữu hạn:

- `menu`: menu do người chơi mở.
- `focus`: ứng dụng không nhận focus.
- `hidden`: ứng dụng ở nền hoặc nội dung không hiển thị.
- `ready`: cần ý định tiếp tục rõ ràng.
- `assets`: chưa có bằng chứng gói nội dung phù hợp.
- `restore`: một snapshot đang được dựng tạm.

Mô phỏng chỉ chạy khi có thế giới hiện hành và tập lý do rỗng:

**running = có thế giới ∧ số lý do dừng bằng 0.**

Đây là điều kiện cần của mô hình. Engine adapter còn phải bảo đảm mỗi bước vật lý, AI và thao tác gameplay tôn trọng nó.

### 4.2. Dùng token sở hữu thay vì “xóa lý do theo tên”

`openPauseMenu()` trả một token. `closePauseMenu(token)` chỉ xóa đúng token hiện còn sở hữu `menu`. Tạo một object mới có cùng `id` không trao quyền đóng token thật trong mô hình.

Token ở đây là định danh tương quan nội bộ, không phải cơ chế bảo mật. Mã cùng tiến trình có quyền thay đổi chương trình không bị biến thành không tin cậy chỉ nhờ một token JavaScript.

Các callback hệ thống được gom vào adapter để lặp lại cùng tín hiệu không tạo thêm hàng trăm lý do. Chẳng hạn gọi `setHidden(true)` hai lần liên tiếp vẫn chỉ giữ một lý do `hidden`.

### 4.3. Lớp sẵn sàng không thay thế menu

Khi trở lại foreground, bỏ `hidden` và `focus` tương ứng nhưng giữ `ready`. Nếu menu vẫn mở, nó còn giữ `menu`.

Người chơi có thể đã xác nhận sẵn sàng nhưng một chủ sở hữu khác vẫn dừng. Giá trị trả về `false` từ `confirmContinue()` nghĩa là thế giới chưa chạy, không nhất thiết là ý định đã bị từ chối. Trong ví dụ, nó có thể đã bỏ `ready` trong khi `menu` còn tồn tại. Sau đó đóng menu bằng token thật là một ý định UI khác và có thể làm tập lý do rỗng.

Không dùng giá trị này để hiện “Bạn không thể tiếp tục” mà bỏ qua `reasons`. UI nên diễn đạt lý do còn chặn, ví dụ “Đóng bảng tùy chọn để quay lại”.

### 4.4. Luồng sự kiện tổng quát

```mermaid
flowchart TD
    A["Có phiên chơi đang chạy"] --> B["Menu, mất focus hoặc xuống nền"]
    B --> C["Giữ lý do tương ứng và vô hiệu input cũ"]
    C --> D["Dừng bước mô phỏng, giữ snapshot hiện hành"]
    D --> E{"Tiến trình còn sống?"}
    E -->|"Có"| F["Đối chiếu lại khả năng cục bộ cần thiết"]
    E -->|"Không"| G["Đọc và kiểm tra snapshot đã được chọn"]
    G --> H{"Schema, nội dung và trạng thái hợp lệ?"}
    H -->|"Không"| I["Giữ ở tiêu đề, báo lỗi và lựa chọn phục hồi"]
    H -->|"Có"| J["Dựng tạm rồi công bố, không mang input cũ"]
    J --> F
    F --> K{"Đủ tài nguyên cục bộ và foreground?"}
    K -->|"Chưa"| L["Giữ lý do chặn, không giả đã sẵn sàng"]
    L --> F
    K -->|"Đủ"| M["Hiện ngữ cảnh và chờ xác nhận"]
    M --> N["Bỏ đúng lý do UI được sở hữu"]
    N --> O{"Còn lý do dừng khác?"}
    O -->|"Có"| M
    O -->|"Không"| P["Nhận trung tính rồi nhận lần nhấn mới"]
    P --> A
```

Sơ đồ là hợp đồng thiết kế. Nó không chứng minh callback của hệ điều hành sẽ xuất hiện đầy đủ, đúng thứ tự hay cho ứng dụng đủ thời gian để ghi dữ liệu.

## 5. Đồng hồ và đầu vào khi qua ranh giới tạm dừng

### 5.1. Ba miền thời gian nên được gọi tên

**Thời gian mô phỏng** quyết định cây đã qua bao nhiêu bước chơi. **Thời gian giao diện** có thể dùng cho thông báo hoặc tiến trình chờ. **Thời gian lịch** đến từ đồng hồ hệ thống, có thể được dùng để ghi nhãn bản lưu nhưng không tự động là thời gian gameplay.

Ví dụ không có tăng trưởng theo lịch. Nếu người chơi tưới một luống rồi rời ứng dụng một giờ, mô phỏng không nhận thêm một giờ bước cập nhật khi trở lại.

Một trò chơi nông trại cố ý tăng trưởng theo thời gian thực phải xử lý sai lệch đồng hồ, giới hạn tăng trưởng, thay đổi phiên bản và cách giải thích cho người chơi. Không thêm hành vi đó chỉ bằng `elapsed = now - lastTime` vào ví dụ này.

### 5.2. Không chạy bù là một chính sách cần nằm trong adapter

Trong mã, `step(n)` chỉ tiến thế giới khi không bị chặn. `advanceUi(ms)` độc lập để cho thấy menu có thể cập nhật trong lúc mô phỏng đứng yên.

Khi dùng vòng lặp thực, adapter nên khởi tạo lại mốc đo frame hoặc accumulator đúng cách lúc tiếp tục. Không truyền nguyên khoảng thời gian ở nền vào bộ tích lũy vật lý rồi để nó “đuổi kịp”. Đồng thời đừng xóa phần dư hợp lệ trong lúc chơi bình thường một cách tùy tiện: đó là bài toán giữ bước cố định, khác với quyết định không mô phỏng khoảng thời gian tạm dừng.

### 5.3. Sự kiện đã xếp hàng phải mang thế hệ lúc xếp hàng

Một sự kiện tưới được đưa vào hàng chờ trước khi menu mở có thể đến bộ xử lý sau khi menu đóng. Kiểm tra `paused` ngay lúc xử lý chưa đủ: khi đó thế giới có thể đã chạy lại.

Sự kiện trong ví dụ có:

- `runEpoch`: lần sống của phiên gameplay.
- `generation`: thế hệ ranh giới input.
- `seq`: thứ tự sự kiện trong thế hệ.
- `down` và `bed`: ý định của một điều khiển logic và luống liên quan.

Dấu thế hệ được đóng **khi enqueue**, không lấy từ state hiện tại khi dequeue. Mỗi thay đổi quyền dừng quan trọng hủy thế hệ cũ. Bởi vậy, callback chậm không trở thành ý định mới chỉ vì nó được gọi muộn.

### 5.4. Trung tính rồi nhấn lại

Hủy sự kiện cũ không giải quyết được phím vật lý vẫn đang giữ. Sau ranh giới input, mô hình bắt đầu `armed = false`. Một quan sát nhả hợp lệ trong thế hệ hiện tại mới đặt `armed = true`; lần nhấn tiếp theo có thể tạo hành động.

Đây là một điều khiển logic đơn giản để dễ quan sát. Với nhiều nút, trục tay cầm hoặc cảm ứng, adapter phải xác định “trung tính” cho toàn bộ tập điều khiển có thể kích hoạt hành động tương ứng. Một sự kiện mouse-up không chứng minh mọi phím gameplay đều đã được nhả.

Nút xác nhận UI được consume ở tầng UI. Không chuyển cùng một sự kiện đó xuống gameplay sau khi đổi route. Với tùy chọn giữ/bật tắt cho khả năng tiếp cận, quy tắc trung tính cần được thiết kế theo action, không yêu cầu một thao tác vật lý không thể thực hiện bởi phương án điều khiển đã hỗ trợ.

## 6. Giữ tiến trình không có nghĩa là lưu mọi đối tượng trong RAM

### 6.1. Snapshot nói về sự thật cần phục hồi

Vườn nhỏ có bốn luống và bốn đơn vị nước. Một luống chỉ nhận nước một lần trong bài. Snapshot gồm:

| Field | Ý nghĩa trong mô hình |
|---|---|
| `schema` | Phiên bản cấu trúc, cố định bằng 1 |
| `build` | Hợp đồng nội dung `garden-local-v1` |
| `tick` | Tổng bước mô phỏng được chấp nhận |
| `mask` | Bốn bit, mỗi bit là một luống đã tưới |
| `water` | Nước còn lại, từ 0 đến 4 |
| `revision` | Phiên bản state sau mọi thay đổi hợp lệ |

Điểm không lưu độc lập; nó được chiếu từ số bit bật. Các bất biến là:

- `water + số luống đã tưới = 4`.
- `revision = tick + số luống đã tưới`.

Quan hệ revision thứ hai chỉ đúng vì ví dụ có đúng hai loại thay đổi: bước thời gian và một lần tưới mới. Khi thêm loại hành vi khác, phải sửa hợp đồng chứ không kéo công thức sang một trò chơi bất kỳ.

Không lưu token menu, thế hệ input, callback đang chờ, handle engine, trạng thái thiết bị hoặc network hint. Những dữ liệu đó phải được dựng lại cho phiên mới.

### 6.2. ACK của snapshot cũ không xác nhận state mới

Giả sử:

1. Revision 3 được chụp vào yêu cầu A.
2. Người chơi tiếp tục, state lên revision 6.
3. Kết quả A trả về thành công.

Thông tin đúng là snapshot revision 3 đã được xác nhận theo lớp lưu. Revision 6 còn bẩn. Không được đặt `dirty = false` vô điều kiện ở cuối callback A.

Mô hình giữ một yêu cầu lưu hoạt động tại một thời điểm. Gọi yêu cầu lưu khi A đang chờ trả lại cùng ticket A, không ngầm chụp một bản mới. Sau khi A giải quyết, một yêu cầu tiếp theo mới chụp revision hiện tại.

Đây là lựa chọn để bài tự chứa, không phải bộ điều phối autosave đầy đủ. Một sản phẩm cần debounce, max-wait, nhiều slot, hạn mức và lịch retry phải xây thêm những phần đó.

### 6.3. Phân biệt lỗi rõ ràng với không biết kết quả

`failed` nghĩa là bộ giả lập trả thất bại theo hợp đồng. `unknown` nghĩa là chưa thể kết luận. Với `unknown`, giữ ticket đang chờ để đối chiếu; không phát một ghi mới mù quáng rồi cho rằng thứ tự callback chính là thứ tự commit.

Mô hình chưa có hệ thống tệp. Nó minh họa cách giữ đúng nhãn và revision khi nhận ACK. Nó không giải quyết việc một ghi cũ ngoài tiến trình có thể hoàn tất sau một ghi mới. Bộ lưu thực cần cơ chế thứ tự, phiên bản hoặc hàng rào ghi phù hợp với backend của mình.

### 6.4. Lưu sớm hơn thời điểm thoát

Thông báo xuống nền là cơ hội bổ sung, không phải cam kết mọi tác vụ cuối sẽ chạy xong. Tài liệu Godot lưu ý ứng dụng di động có thể bị hệ điều hành kết thúc trong lúc bị treo ở nền. Vì vậy, đừng dồn toàn bộ trách nhiệm giữ tiến trình vào một callback thoát. [Godot: Handling quit requests](https://docs.godotengine.org/en/4.5/tutorials/inputs/handling_quit_requests.html)

Trong một triển khai thật, chụp hoặc lưu sau các mốc quan trọng bằng chính sách rõ ràng, theo dõi ACK và kiểm thử đứt quãng. Nếu lựa chọn trở về tiêu đề sẽ bỏ thay đổi chưa xác nhận, cần hiển thị việc đó và nhận ý định phù hợp; không dùng thất bại lưu như lý do tự ý xóa state.

## 7. Khả năng ngoại tuyến là độ khép kín của phạm vi nội dung

### 7.1. Bắt đầu bằng danh sách phụ thuộc

Với màn khu vườn đang học, gói cần:

- `rules-v1`: luật của mô phỏng.
- `garden-v1`: dữ liệu màn.
- `ui-vi-v1`: văn bản và bố cục có thể dựng cục bộ.
- `font-vi-v1`: tài nguyên cần để trình bày tiếng Việt.

Bảng xếp hạng trực tuyến không nằm trong core loop này. Nó có thể có nhãn “Không có dữ liệu trực tuyến lúc này” mà không chặn nút tưới.

Nếu một màn khác yêu cầu một tài nguyên chưa có, không được suy rằng màn đó ngoại tuyến chỉ vì cả hai màn dùng cùng một menu. Cần đánh giá tập phụ thuộc theo phạm vi đã quảng bá, gồm cả font, shader, âm thanh thiết yếu, cấu hình, dữ liệu màn và đường đọc tiến trình.

### 7.2. Biểu tượng mạng chỉ là gợi ý

`navigator.onLine` sử dụng heuristic của trình duyệt và hệ điều hành; nó có thể phản ánh kết nối LAN chứ không chứng minh một dịch vụ Internet cụ thể dùng được. Không khóa chức năng cục bộ chỉ từ cờ này. [MDN: Navigator.onLine](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/onLine)

Trong mô hình, `setNetworkHint()` chỉ đổi một field cho giao diện. Chuyển từ “online” sang “offline” không tạo lý do dừng, không tiêu nước và không làm mất tiến trình. Ngược lại, “online” cũng không làm gói thiếu font tự trở nên đầy đủ.

Khả năng của một dịch vụ tùy chọn, nếu có, phải dựa trên chính kết quả và chính sách của dịch vụ đó. Bài này không gọi kiểm tra mạng, không retry endpoint và không gửi telemetry.

### 7.3. “Đang chạy” khác “có thể mở lại”

Một ứng dụng web có thể còn tất cả tài nguyên đang dùng trong bộ nhớ của tab nhưng chưa chuẩn bị đường điều hướng khởi động khi mất mạng. Service worker có vòng đời cài đặt, kích hoạt và phục vụ tài nguyên; chỉ đăng ký thành công không thay thế việc xác minh đủ nội dung theo phiên bản. [MDN: Using Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers)

Bài không hiện thực service worker. Khi áp dụng trên web, cần kế hoạch build/cache nhất quán: tránh shell mới đọc dữ liệu cũ không tương thích, tránh xóa cache đang được phiên cũ cần, và có thông báo nếu chưa hoàn tất việc chuẩn bị ngoại tuyến. Các lựa chọn cập nhật phải được kiểm tra theo vòng đời thực, không dựa vào một sơ đồ gọi hàm giả.

Cũng không nên quảng bá bộ đệm trình duyệt là không bao giờ mất. Chính sách quota, chế độ lưu và eviction khác nhau theo môi trường. Phải xử lý trường hợp dữ liệu cục bộ không còn ở lần mở sau. [MDN: Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)

### 7.4. Bằng chứng kiểm tra có tuổi và phạm vi

Mỗi kiểm tra gói có ticket riêng và `packageEpoch`. Nếu nguồn nội dung bị vô hiệu hóa giữa lúc kiểm tra, kết quả cũ không thể gỡ chặn tài nguyên.

Trong mã, adapter giả đưa vào một mảng ID. Điều đó chỉ là dữ kiện của bài kiểm thử. Ở sản phẩm, adapter phải định nghĩa:

- ID được xác minh bằng cách nào và theo phiên bản nào?
- Chỉ kiểm tra tồn tại hay đã xác nhận có thể đọc và dựng được?
- Kết quả còn giá trị đến ranh giới nào?
- Khi tài nguyên mất hoặc không tương thích, điều gì bị chặn và tiến trình hiện tại được giữ ra sao?

Không biến `localPackageModelReady = true` trong ví dụ thành bằng chứng đã kiểm tra bộ nhớ thiết bị thật.

## 8. Sản phẩm mẫu: quay lại Vườn Nhỏ không mất ý định

### 8.1. Đầu vào và đầu ra mong muốn

Người chơi bắt đầu với bốn đơn vị nước, tưới luống 0 và chạy ba bước. Lúc này `tick = 3`, `score = 1`, `water = 3`, `revision = 4`. Một sự kiện tưới luống 1 đã xếp hàng nhưng chưa được xử lý.

Sau đó:

1. Menu mở.
2. Focus mất rồi trở lại.
3. Menu chờ 2.000 ms giao diện.
4. Người chơi đóng menu và xác nhận tiếp tục.
5. Phím còn giữ không được coi là một lần tưới mới.
6. Sau khi nhả rồi nhấn mới, luống 1 được tưới đúng một lần.

Kết quả ngay sau bước 6: `tick = 3`, `score = 2`, `water = 2`, `revision = 5`. Thời gian UI đã trôi không làm `tick` tăng. Sự kiện trước menu đã vô hiệu.

Ví dụ sau đó chụp lưu revision 5, tiến thêm hai bước, nhận kết quả chưa rõ rồi xác nhận bản đã chụp. State hiện hành revision 7 vẫn khác bản xác nhận revision 5. Chụp và xác nhận lần tiếp theo mới hết bẩn.

Cuối cùng, mất mạng chỉ đổi nhãn, chạy thêm một bước rồi xuống nền. Khi quay lại, không có bước bù. Một instance khác tải snapshot trong RAM để kiểm tra đường tiếp tục lạnh; đây không phải thử nghiệm mở lại tệp sau khi hệ điều hành kết thúc tiến trình.

**Sản phẩm cần bàn giao:** Một bộ điều phối cùng snapshot bất biến và bảng trạng thái quan sát được. Khối JavaScript ở mục 9 là hiện thực đầu-cuối có thể chạy độc lập; JSON ở mục 9.1 là kết quả phải đối chiếu, không phải dữ liệu đo trên thiết bị.

| Mốc nghiệm thu | Kết quả cần quan sát |
|---|---|
| Menu còn mở khi focus đã quay lại | Tick và nước giữ nguyên; lý do menu vẫn còn, input cũ bị loại |
| Đã xác nhận tiếp tục rồi nhả/nhấn mới | Luống 1 được tưới một lần; sau hai lần tưới tổng score=2, water=2 |
| ACK cho snapshot revision 5 khi world ở revision 7 | confirmedRevision=5, dirty=true; không báo revision 7 đã được xác nhận |
| Hết chuỗi demo, đã chơi thêm một bước khi network hint offline | tick=6, score=2, water=2, confirmedRevision=7, dirty=true, uiMs=2000 |
| Tải snapshot trong instance mới | tick=6, score=2, armed=false; đây vẫn chỉ là đường tải DTO trong RAM |

### 8.2. Năm quyết định thiết kế và lý do

**Một, tập lý do thay vì boolean.** Focus trở lại không sở hữu menu, nên không được gỡ dừng của menu.

**Hai, cổng `ready` sau ngắt quãng.** Người chơi lấy lại quyền quyết định thời điểm bắt đầu, không bị xử lý ngay hành động từ input vẫn còn giữ.

**Ba, snapshot dữ liệu tối thiểu.** Điểm suy ra từ luống đã tưới, còn callback và input không được phục hồi. Như vậy, tải lại không phát lại phần thưởng hoặc phím nhấn.

**Bốn, xác nhận revision đã chụp.** ACK muộn không được “rửa sạch” những thay đổi xuất hiện sau yêu cầu.

**Năm, gói cục bộ và network hint độc lập.** Một màn đã đủ dữ kiện có thể chơi khi cờ báo mất mạng; thiếu tài nguyên thì không thể được chứng nhận chỉ nhờ cờ báo có mạng.

### 8.3. Nhánh lỗi phải quan sát được

- Thiếu font trong báo cáo gói: giữ ở trạng thái chặn tài nguyên và nêu phần chưa sẵn sàng.
- Snapshot có phiên bản mới hoặc vi phạm số nước: từ chối tải, không xóa state hiện hành.
- Ứng dụng xuống nền trong lúc dựng snapshot: token dựng cũ hết hiệu lực, không tự công bố khi callback quay lại.
- Kết quả lưu của phiên đã rời: không tác động phiên mới hoặc hiển thị sai “Đã lưu”.
- Người chơi muốn về tiêu đề khi state bẩn: không rời bằng đường mặc định; chỉ đường có ý định bỏ thay đổi mới cho phép.
- Lỗi gói xuất hiện trong phiên đang chơi: giữ dữ liệu thế giới, đóng cổng tiếp tục và kiểm tra lại theo hợp đồng; không bắt đầu một vườn rỗng.

## 9. Ví dụ JavaScript tự chứa

Chạy toàn bộ khối bằng Node.js có hỗ trợ private class fields, chẳng hạn `node lesson.js` sau khi người học tự lưu mã vào tệp của mình. Chương trình không cần package ngoài, không có truy cập mạng hay hệ thống tệp. Các phép kiểm thử chạy đồng bộ; lời gọi finish giả lập thứ tự callback để ta chủ động tạo trường hợp đến muộn.

`dto` giả định đối số là dữ liệu JavaScript thông thường đã qua lớp parse thích hợp, không phải đối tượng độc hại có getter hay proxy. Nó không phải parser bảo mật hoặc validator schema tổng quát. Miền số được giới hạn để giữ bài kiểm thử dễ phân tích.

Mảng `REQUIRED` là hợp đồng của một màn duy nhất. Không có tải nội dung, xử lý giấy phép, backend lưu hoặc hệ thống thành tích trực tuyến trong mã.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(x) { checks++; assert.ok(x); }
function eq(a, b) { checks++; assert.deepEqual(a, b); }
function bad(f) { checks++; assert.throws(f); }
const BUILD = "garden-local-v1";
const REQUIRED = Object.freeze(["rules-v1", "garden-v1", "ui-vi-v1", "font-vi-v1"]);
const MAX = 1_000_000;
const count = m => [0, 1, 2, 3].filter(i => (m & (1 << i)) !== 0).length;
function nat(x, max = MAX) {
  if (!Number.isSafeInteger(x) || x < 0 || x > max) throw Error("integer domain");
  return x;
}
function dto(x) {
  const keys = ["schema", "build", "tick", "mask", "water", "revision"];
  if (!x || typeof x !== "object" || Array.isArray(x) ||
      Object.keys(x).sort().join(",") !== [...keys].sort().join(",")) {
    throw Error("snapshot shape");
  }
  if (x.schema !== 1 || x.build !== BUILD) throw Error("incompatible snapshot");
  nat(x.tick); nat(x.mask, 15); nat(x.water, 4); nat(x.revision);
  if (x.water + count(x.mask) !== 4 || x.revision !== x.tick + count(x.mask)) {
    throw Error("snapshot invariant");
  }
  return Object.freeze({
    schema: 1, build: BUILD, tick: x.tick, mask: x.mask,
    water: x.water, revision: x.revision
  });
}
const INITIAL = dto({schema: 1, build: BUILD, tick: 0, mask: 0, water: 4, revision: 0});
class LocalGame {
  #world = null;
  #reasons = new Map();
  #serial = 0;
  #inputGeneration = 1;
  #inputSequence = 0;
  #lastInputSequence = 0;
  #armed = false;
  #held = false;
  #focused = true;
  #hidden = false;
  #uiMs = 0;
  #networkHint = "unknown";
  #packageEpoch = 1;
  #packageReady = false;
  #missing = [...REQUIRED];
  #check = null;
  #restore = null;
  #save = null;
  #saveStatus = "none";
  #confirmed = null;
  #runEpoch = 1;
  constructor() {
    this.#hold("ready");
    this.#hold("assets");
  }
  #token(kind) {
    if (this.#serial === Number.MAX_SAFE_INTEGER) throw Error("token exhausted");
    return Object.freeze({kind, id: ++this.#serial});
  }
  #invalidateInput() {
    this.#inputGeneration++;
    this.#inputSequence = 0;
    this.#lastInputSequence = 0;
    this.#armed = false;
    this.#held = false;
  }
  #hold(owner) {
    if (this.#reasons.has(owner)) return this.#reasons.get(owner);
    const t = this.#token(owner);
    this.#reasons.set(owner, t);
    this.#invalidateInput();
    return t;
  }
  #drop(t) {
    if (!t || this.#reasons.get(t.kind) !== t) return false;
    this.#reasons.delete(t.kind);
    this.#invalidateInput();
    return true;
  }
  #dropOwner(owner) {
    const t = this.#reasons.get(owner);
    return t ? this.#drop(t) : false;
  }
  #cancelRestore() {
    this.#restore = null;
    this.#dropOwner("restore");
  }
  #running() {
    return this.#world !== null && this.#reasons.size === 0;
  }
  openPauseMenu() { return this.#hold("menu"); }
  closePauseMenu(t) {
    return t?.kind === "menu" ? this.#drop(t) : false;
  }
  setFocus(value) {
    if (typeof value !== "boolean") throw Error("focus must be boolean");
    if (value === this.#focused) return;
    this.#focused = value;
    if (!value) {
      this.#hold("ready");
      this.#hold("focus");
      this.#cancelRestore();
    } else {
      this.#dropOwner("focus");
    }
  }
  setHidden(value) {
    if (typeof value !== "boolean") throw Error("hidden must be boolean");
    if (value === this.#hidden) return;
    this.#hidden = value;
    if (value) {
      this.#hold("ready");
      this.#hold("hidden");
      this.#cancelRestore();
    } else {
      this.#dropOwner("hidden");
    }
  }
  setNetworkHint(value) {
    if (!["online", "offline", "unknown"].includes(value)) throw Error("hint");
    this.#networkHint = value;
  }
  invalidatePackage() {
    this.#packageEpoch++;
    this.#packageReady = false;
    this.#missing = [...REQUIRED];
    this.#check = null;
    this.#cancelRestore();
    this.#hold("ready");
    this.#hold("assets");
  }
  beginLocalCheck() {
    this.#packageReady = false;
    this.#missing = [...REQUIRED];
    this.#hold("assets");
    this.#hold("ready");
    this.#cancelRestore();
    const t = Object.freeze({
      ...this.#token("check"), packageEpoch: this.#packageEpoch
    });
    this.#check = t;
    return t;
  }
  finishLocalCheck(t, evidence) {
    if (t !== this.#check || t?.packageEpoch !== this.#packageEpoch) return false;
    if (!evidence || evidence.build !== BUILD || !Array.isArray(evidence.ids) ||
        evidence.ids.some(id => !REQUIRED.includes(id)) ||
        new Set(evidence.ids).size !== evidence.ids.length) throw Error("evidence");
    this.#missing = REQUIRED.filter(id => !evidence.ids.includes(id));
    this.#packageReady = this.#missing.length === 0;
    this.#check = null;
    if (this.#packageReady) this.#dropOwner("assets");
    return true;
  }
  newGame() {
    if (this.#world || this.#restore || !this.#packageReady ||
        !this.#focused || this.#hidden) return false;
    this.#runEpoch++;
    this.#world = INITIAL;
    this.#confirmed = null;
    this.#saveStatus = "none";
    this.#hold("ready");
    this.#invalidateInput();
    return true;
  }
  beginRestore(candidate) {
    const normalized = dto(candidate);
    if (this.#world || !this.#packageReady || !this.#focused || this.#hidden) {
      return null;
    }
    this.#hold("ready");
    this.#hold("restore");
    const t = Object.freeze({
      ...this.#token("restore-job"), packageEpoch: this.#packageEpoch
    });
    this.#restore = {ticket: t, candidate: normalized};
    return t;
  }
  finishRestore(t) {
    if (t !== this.#restore?.ticket || t?.packageEpoch !== this.#packageEpoch ||
        !this.#packageReady || !this.#focused || this.#hidden || this.#world) {
      return false;
    }
    const candidate = this.#restore.candidate;
    this.#restore = null;
    this.#runEpoch++;
    this.#world = candidate;
    this.#confirmed = candidate; // Loaded evidence in this memory-only model.
    this.#saveStatus = "loaded-model";
    this.#dropOwner("restore");
    this.#invalidateInput();
    return true;
  }
  confirmContinue() {
    if (!this.#world || !this.#packageReady || !this.#focused ||
        this.#hidden || this.#restore) return false;
    this.#dropOwner("ready");
    return this.#running();
  }
  enqueueInput(down, bed = 0) {
    if (typeof down !== "boolean") throw Error("down");
    nat(bed, 3);
    return Object.freeze({
      runEpoch: this.#runEpoch,
      generation: this.#inputGeneration,
      seq: ++this.#inputSequence, down, bed
    });
  }
  dispatchInput(e) {
    if (!e || e.runEpoch !== this.#runEpoch ||
        e.generation !== this.#inputGeneration ||
        !Number.isSafeInteger(e.seq) || e.seq <= this.#lastInputSequence ||
        typeof e.down !== "boolean" || !Number.isSafeInteger(e.bed) ||
        e.bed < 0 || e.bed > 3) return false;
    this.#lastInputSequence = e.seq;
    if (!this.#running()) return false;
    if (!e.down) {
      this.#held = false;
      this.#armed = true;
      return false;
    }
    if (!this.#armed || this.#held) return false;
    this.#held = true;
    const bit = 1 << e.bed;
    if ((this.#world.mask & bit) !== 0 || this.#world.water === 0) return false;
    if (this.#world.revision === MAX) throw Error("revision cap");
    this.#world = dto({
      ...this.#world, mask: this.#world.mask | bit,
      water: this.#world.water - 1, revision: this.#world.revision + 1
    });
    return true;
  }
  step(n = 1) {
    nat(n, 10_000);
    if (!this.#running()) return false;
    if (this.#world.tick + n > MAX || this.#world.revision + n > MAX) {
      throw Error("world cap");
    }
    this.#world = dto({
      ...this.#world, tick: this.#world.tick + n,
      revision: this.#world.revision + n
    });
    return true;
  }
  advanceUi(ms) {
    nat(ms, 60_000);
    if (this.#uiMs + ms > MAX) throw Error("ui cap");
    this.#uiMs += ms;
  }
  snapshot() {
    if (!this.#world) return null;
    return dto(this.#world);
  }
  requestSave() {
    if (!this.#world) return null;
    if (this.#save) return this.#save.ticket;
    const t = Object.freeze({...this.#token("save"), runEpoch: this.#runEpoch});
    this.#save = {ticket: t, candidate: dto(this.#world)};
    this.#saveStatus = "pending-model";
    return t;
  }
  finishSave(t, result) {
    if (t !== this.#save?.ticket || t?.runEpoch !== this.#runEpoch) return false;
    if (!["ok", "failed", "unknown"].includes(result)) throw Error("save result");
    if (result === "unknown") {
      this.#saveStatus = "unknown-model";
      return true; // Keep same job until reconciliation; no blind new save.
    }
    if (result === "ok") {
      this.#confirmed = this.#save.candidate;
      this.#saveStatus = "confirmed-model";
    } else {
      this.#saveStatus = "failed-model";
    }
    this.#save = null;
    return true;
  }
  lastConfirmed() {
    return this.#confirmed ? dto(this.#confirmed) : null;
  }
  leaveToTitle(allowDiscard = false) {
    if (typeof allowDiscard !== "boolean") throw Error("discard choice");
    if (!allowDiscard && this.view().dirty) return false;
    this.#world = null;
    this.#confirmed = null;
    this.#save = null;
    this.#saveStatus = "none";
    this.#restore = null;
    this.#dropOwner("restore");
    this.#dropOwner("menu");
    this.#runEpoch++;
    this.#hold("ready");
    this.#invalidateInput();
    return true;
  }
  view() {
    return Object.freeze({
      active: this.#world !== null,
      paused: !this.#running(),
      reasons: Object.freeze([...this.#reasons.keys()].sort()),
      tick: this.#world?.tick ?? null,
      water: this.#world?.water ?? null,
      score: this.#world ? count(this.#world.mask) : null,
      revision: this.#world?.revision ?? null,
      confirmedRevision: this.#confirmed?.revision ?? null,
      dirty: this.#world !== null &&
        this.#confirmed?.revision !== this.#world.revision,
      saveStatus: this.#saveStatus,
      uiMs: this.#uiMs,
      networkHint: this.#networkHint,
      localPackageModelReady: this.#packageReady,
      missing: Object.freeze([...this.#missing]),
      armed: this.#armed,
      held: this.#held
    });
  }
}
function readyGame() {
  const g = new LocalGame();
  const t = g.beginLocalCheck();
  eq(g.finishLocalCheck(t, {build: BUILD, ids: [...REQUIRED]}), true);
  eq(g.newGame(), true);
  eq(g.confirmContinue(), true);
  eq(g.dispatchInput(g.enqueueInput(false)), false);
  return g;
}
function click(g, bed) {
  g.dispatchInput(g.enqueueInput(false, bed));
  return g.dispatchInput(g.enqueueInput(true, bed));
}

// Pause is owned; focus return cannot remove a menu pause.
const g = readyGame();
eq(click(g, 0), true);
eq(g.step(3), true);
const beforePause = g.snapshot();
const queued = g.enqueueInput(true, 1);
const menu = g.openPauseMenu();
eq(g.openPauseMenu(), menu);
g.setFocus(false);
g.setFocus(true);
g.advanceUi(2000);
eq(g.step(10), false);
eq(g.snapshot(), beforePause);
eq(g.dispatchInput(queued), false);
eq(g.closePauseMenu({...menu}), false);
eq(g.closePauseMenu(menu), true);
eq(g.view().reasons, ["ready"]);
eq(g.confirmContinue(), true);
eq(g.dispatchInput(g.enqueueInput(true, 1)), false);
eq(g.dispatchInput(g.enqueueInput(false, 1)), false);
eq(g.dispatchInput(g.enqueueInput(true, 1)), true);
eq(g.dispatchInput(g.enqueueInput(true, 2)), false);
eq(g.view().score, 2);

// Captured revision, not current revision, is acknowledged.
const save = g.requestSave();
eq(save, g.requestSave());
eq(g.step(2), true);
eq(g.finishSave(save, "unknown"), true);
eq(g.requestSave(), save);
eq(g.view().saveStatus, "unknown-model");
eq(g.finishSave(save, "ok"), true);
eq(g.lastConfirmed().revision, 5);
eq(g.view().revision, 7);
eq(g.view().dirty, true);
eq(g.finishSave(save, "ok"), false);
const save2 = g.requestSave();
eq(g.finishSave(save2, "ok"), true);
eq(g.view().dirty, false);

// Offline hint does not control local simulation.
g.setNetworkHint("offline");
eq(g.step(1), true);
g.setHidden(true);
const suspended = g.snapshot();
eq(g.step(500), false);
g.setHidden(false);
eq(g.view().reasons, ["ready"]);
eq(g.snapshot(), suspended);
eq(g.confirmContinue(), true);
eq(g.view().armed, false);

// A new instance restores an in-memory DTO, not an actual disk file.
const cold = new LocalGame();
const ct = cold.beginLocalCheck();
eq(cold.finishLocalCheck(ct, {build: BUILD, ids: [...REQUIRED]}), true);
const rt = cold.beginRestore(suspended);
eq(cold.view().active, false);
eq(cold.finishRestore(rt), true);
eq(cold.view().paused, true);
eq(cold.confirmContinue(), true);
eq(cold.snapshot(), suspended);
eq(cold.view().armed, false);

// Old local-package checks and cold loads cannot publish late.
const x = new LocalGame();
const oldCheck = x.beginLocalCheck();
x.invalidatePackage();
eq(x.finishLocalCheck(oldCheck, {build: BUILD, ids: [...REQUIRED]}), false);
const missing = x.beginLocalCheck();
eq(x.finishLocalCheck(missing, {build: BUILD, ids: REQUIRED.slice(0, 3)}), true);
eq(x.view().localPackageModelReady, false);
eq(x.newGame(), false);
const full = x.beginLocalCheck();
eq(x.finishLocalCheck(full, {build: BUILD, ids: [...REQUIRED]}), true);
const oldRestore = x.beginRestore(suspended);
x.setHidden(true);
eq(x.finishRestore(oldRestore), false);
x.setHidden(false);
const replacement = x.beginRestore(suspended);
eq(x.finishRestore(oldRestore), false);
eq(x.finishRestore(replacement), true);
eq(x.confirmContinue(), true);
eq(x.snapshot(), suspended);

// Invalid payloads leave the snapshot and UI state unchanged.
const invalid = new LocalGame();
const pristine = invalid.view();
for (const sample of [
  {...INITIAL, schema: 2},
  {...INITIAL, build: "other"},
  {...INITIAL, mask: 16},
  {...INITIAL, water: 3},
  {...INITIAL, revision: 1},
  {...INITIAL, extra: true},
  {...INITIAL, tick: NaN}
]) {
  bad(() => invalid.beginRestore(sample));
  eq(invalid.view(), pristine);
}
const goodCheck = invalid.beginLocalCheck();
const pendingCheck = invalid.view();
bad(() => invalid.finishLocalCheck(goodCheck, {build: BUILD, ids: [REQUIRED[0], REQUIRED[0]]}));
eq(invalid.view(), pendingCheck);
eq(invalid.finishLocalCheck(goodCheck, {build: BUILD, ids: [...REQUIRED]}), true);

// Leaving invalidates input/save callbacks; no stale ACK starts a new run.
eq(x.step(1), true);
const oldInput = x.enqueueInput(false);
const oldSave = x.requestSave();
eq(x.leaveToTitle(false), false);

eq(x.leaveToTitle(true), true);
eq(x.view().active, false);
eq(x.newGame(), true);
eq(x.confirmContinue(), true);
eq(x.dispatchInput(oldInput), false);
eq(x.finishSave(oldSave, "ok"), false);
eq(x.view().score, 0);
eq(x.lastConfirmed(), null);

// Live cache invalidation keeps progress but forces a fresh local check and intent.
const live = readyGame();
eq(click(live, 2), true);
const liveDTO = live.snapshot();
live.invalidatePackage();
eq(live.confirmContinue(), false);
eq(live.snapshot(), liveDTO);
const fresh = live.beginLocalCheck();
eq(live.finishLocalCheck(fresh, {build: BUILD, ids: [...REQUIRED]}), true);
eq(live.view().paused, true);
eq(live.confirmContinue(), true);
eq(live.dispatchInput(live.enqueueInput(true, 3)), false);
eq(live.snapshot(), liveDTO);
eq(click(live, 3), true);

// Known failed save retains the last confirmed DTO.
const fail = readyGame();
const first = fail.requestSave();
eq(fail.finishSave(first, "ok"), true);
eq(click(fail, 0), true);
const rejected = fail.requestSave();
eq(fail.finishSave(rejected, "failed"), true);
eq(fail.lastConfirmed(), INITIAL);
eq(fail.view().dirty, true);

// Repeated lifecycle notifications are idempotent and have bounded owners.
const repeated = readyGame();
for (let i = 0; i < 200; i++) {
  const p = repeated.openPauseMenu();
  repeated.setHidden(true);
  repeated.setHidden(true);
  repeated.setFocus(false);
  repeated.setFocus(false);
  const frozen = repeated.snapshot();
  eq(repeated.view().reasons, ["focus", "hidden", "menu", "ready"]);
  eq(repeated.step(100), false);
  repeated.advanceUi(1);
  repeated.setFocus(true);
  repeated.setHidden(false);
  eq(repeated.view().reasons, ["menu", "ready"]);
  eq(repeated.confirmContinue(), false);
  eq(repeated.closePauseMenu(p), true);
  eq(repeated.closePauseMenu(p), false);
  eq(repeated.view().reasons.length, 0);
  eq(repeated.dispatchInput(repeated.enqueueInput(true)), false);
  repeated.dispatchInput(repeated.enqueueInput(false));
  eq(repeated.snapshot(), frozen);
}
eq(repeated.view().uiMs, 200);
eq(repeated.view().score, 0);

// The same number of active steps gives the same simulation state.
for (let n = 0; n <= 100; n++) {
  const a = readyGame();
  const b = readyGame();
  a.step(n);
  const left = Math.floor(n / 3);
  b.step(left);
  const p = b.openPauseMenu();
  b.step(10_000);
  b.advanceUi(60_000);
  b.closePauseMenu(p);
  b.step(n - left);
  eq(a.snapshot(), b.snapshot());
  const before = b.snapshot();
  bad(() => b.step(-1));
  eq(b.snapshot(), before);
}
const cap = new LocalGame();
const capCheck = cap.beginLocalCheck();
cap.finishLocalCheck(capCheck, {build: BUILD, ids: [...REQUIRED]});
const capDTO = dto({...INITIAL, tick: MAX, revision: MAX});
const capLoad = cap.beginRestore(capDTO);
cap.finishRestore(capLoad); cap.confirmContinue();
bad(() => cap.step(1));
eq(cap.snapshot(), capDTO);
eq(cap.beginRestore(INITIAL), null);
const empty = new LocalGame();
eq(empty.requestSave(), null);
eq(empty.snapshot(), null);
eq(empty.confirmContinue(), false);
eq(empty.finishRestore(Object.freeze({kind: "restore-job", id: 1})), false);
eq(empty.finishSave(Object.freeze({kind: "save", id: 1}), "ok"), false);
eq(empty.finishLocalCheck(null, null), false);

console.log(JSON.stringify({
  case: {tick: g.view().tick, score: g.view().score, water: g.view().water,
    confirmedRevision: g.view().confirmedRevision, dirty: g.view().dirty,
    networkHint: g.view().networkHint, uiMs: g.view().uiMs},
  restored: {tick: cold.view().tick, score: cold.view().score, armed: cold.view().armed},
  lifecycleCycles: 200,
  checks
}, null, 2));

```

### 9.1. Đọc kết quả chương trình

Đầu ra chính của chương trình:

```json
{
  "case": {
    "tick": 6,
    "score": 2,
    "water": 2,
    "confirmedRevision": 7,
    "dirty": true,
    "networkHint": "offline",
    "uiMs": 2000
  },
  "restored": {
    "tick": 6,
    "score": 2,
    "armed": false
  },
  "lifecycleCycles": 200,
  "checks": 3029
}
```

`confirmedRevision = 7` nhưng state đang chơi đã tiến tới revision 8 sau một bước lúc gợi ý mạng là offline. Vì vậy `dirty = true` là đúng. Không có mâu thuẫn giữa việc một lần lưu đã thành công trong mô hình với việc state hiện tại còn thay đổi chưa được xác nhận.

Instance `cold` phục hồi `tick = 6` và hai luống đã tưới nhưng vẫn `armed = false`. Nó không kế thừa trạng thái tay đang giữ từ instance cũ.

Vòng lặp 200 chu kỳ kiểm tra số chủ sở hữu không tích lũy theo số lần thông báo. Nó không chứng minh không có rò rỉ bộ nhớ của engine, thiết bị hay listener ngoài mô hình. Bộ kiểm thử cũng so hai cách chia cùng số bước mô phỏng: một đường chạy liền, một đường xen menu và UI time; snapshot cuối phải bằng nhau.

### 9.2. Những phần mã cố tình tách riêng

**Quyết định có được chạy** nằm ở `#running()`. Phần mô phỏng không tự đọc network hint hoặc suy diễn từ việc menu đã bị ẩn.

**Thu hồi input** nằm ở `#invalidateInput()`. Bất kỳ adapter nào xếp hàng input đều phải giữ `runEpoch` và `generation` từ lúc nhận sự kiện, thay vì tái gắn nhãn lúc xử lý.

**Kiểm tra tài nguyên** có ticket riêng với `packageEpoch`. Phiên gameplay không bị thay dữ liệu chỉ vì một kiểm tra cục bộ hoàn tất.

**Tải lại** tách thành `beginRestore()` và `finishRestore()`. Đầu tiên chụp bản chuẩn hóa; bước sau chỉ công bố khi ticket còn sở hữu tác vụ và điều kiện nền tảng vẫn hợp lệ. Bài chỉ cho đường tải lạnh khi chưa có world hiện hành. Nó không hỗ trợ dùng beginRestore để đè một phiên đang chơi.

**Lưu** tách candidate bất biến khỏi world. Kết quả không rõ giữ nguyên job hiện hành. Khi rời về tiêu đề, token job của phiên cũ bị hủy trong runtime; việc ngăn một ghi vật lý cũ ngoài runtime vẫn là trách nhiệm backend thực.

Không có “sleep vài giây rồi xem như đã lưu” trong mô hình. Chờ đủ lâu không phải bằng chứng một giao dịch đã hoàn tất.

### 9.3. Những gì bộ thử không chứng minh

Các assertion vừa chạy không chứng minh:

- Thiết bị đã cất dữ liệu bền qua mất điện, đóng ứng dụng hoặc thiếu dung lượng.
- Phông tiếng Việt có thể tải và hiển thị thật khi máy ngoại tuyến.
- Cảnh engine đã dừng tất cả vật lý, AI, animation và audio đúng cách.
- Menu, tiêu điểm bàn phím, tay cầm và trình đọc màn hình hoạt động trên phần cứng thật.
- Hệ điều hành sẽ gửi mọi notification hoặc cho callback thoát đủ thời gian.
- Gói trên web có thể mở lạnh sau khi cache bị xóa hay cập nhật.
- Một snapshot cục bộ sẽ được chấp nhận hoặc đồng bộ bởi dịch vụ trực tuyến.

Các giới hạn này không làm bộ thử vô dụng. Nó loại một nhóm lỗi điều phối trước khi đem bản build ra thiết bị. Sau đó phải kiểm tra các lớp mà nó chưa đại diện.

## 10. Từ mô hình sang engine và nền tảng

### 10.1. Một lớp điều phối sở hữu việc pause

Đừng để mỗi node tự đặt lại trạng thái chung. Xây một coordinator nhận sự kiện và xuất ra:

- `shouldSimulate` cho gameplay.
- `shouldAcceptGameplayInput` cho router đầu vào.
- Tập lý do và thông điệp cho UI.
- Hành động chụp snapshot, kiểm tra tài nguyên hoặc hủy tác vụ theo chính sách.

Coordinator không nên là nơi đọc mọi tài nguyên của cả trò chơi. Nó điều phối adapter có phạm vi, còn mỗi adapter phải báo thành công, thất bại và điều chưa biết bằng hợp đồng đã thống nhất.

Với Godot 4.5, `SceneTree.paused` cùng process mode quyết định những node nào còn xử lý khi pause. Tài liệu cũng lưu ý signal có thể vẫn gọi hàm đã kết nối dù script của node đang không được xử lý theo cách thông thường. Vì vậy vẫn cần kiểm tra quyền thay đổi world trong callback, không xem pause như một khóa mọi lối vào dữ liệu. [Godot: Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html)

Một dấu kiểm “đã dừng vật lý” cũng không thay thế việc kiểm tra AI đặt ở callback riêng, timer không theo thời gian mô phỏng hoặc một plugin có vòng lặp khác.

### 10.2. Chuyển notification thành trạng thái có thể lặp lại

Adapter nền tảng nên chuẩn hóa sự kiện focus, pause ứng dụng và resume ứng dụng thành các phương thức rõ nghĩa. Godot có các notification ứng dụng/focus với phạm vi nền tảng được mô tả trong MainLoop; cần đọc đúng mục cho nền tảng đích, không giả định một notification tồn tại giống nhau ở mọi bản xuất. [Godot: MainLoop](https://docs.godotengine.org/en/4.5/classes/class_mainloop.html)

Ví dụ hợp đồng tích hợp:

| Tín hiệu adapter | Thay đổi điều phối | Không làm trong cùng callback |
|---|---|---|
| Mở menu | Giữ token menu, đổi route UI, thu hồi input cũ | Tiếp tục gameplay bằng cùng nút mở menu |
| Mất focus | Giữ focus và ready | Xóa menu hoặc tự tạo gameplay action |
| Hiển thị lại | Bỏ hidden tương ứng, giữ ready | Chạy bù thời gian ở nền |
| Có focus lại | Bỏ focus tương ứng | Khẳng định tài nguyên hoặc bộ lưu đã sẵn sàng |
| Gói tài nguyên không còn đáng tin | Tăng package epoch, giữ assets và ready | Xóa world hay đổi về state mặc định |
| Người chơi xác nhận tiếp tục | Bỏ ready nếu điều kiện phù hợp | Bỏ token của một overlay khác |
| Rời về tiêu đề có xác nhận | Hủy token phiên, giữ dữ liệu cần thiết theo chính sách lưu | Để ACK cũ hiện lên trong phiên mới |

Tín hiệu có thể lặp. Bỏ qua một thông báo lặp phải cho kết quả giống như nhận một lần, trừ nơi API nền tảng yêu cầu xử lý bổ sung đã được chứng minh.

### 10.3. Trên web: khả năng hiển thị không phải đồng hồ bảo đảm

Page Visibility API cho biết tài liệu chuyển giữa trạng thái hiển thị và ẩn. Các trình duyệt còn có chính sách hạn chế timer hay callback nền; không nên giả định một vòng `setInterval` tiếp tục giữ nhịp gameplay ở tab ẩn. [MDN: Page Visibility API](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API)

Tại ranh giới hiển thị lại:

1. Đọc trạng thái hiện tại, không chỉ tin một sự kiện cũ.
2. Đóng hoặc giữ cổng mô phỏng theo chính sách.
3. Đồng bộ mốc frame để không đưa thời gian ẩn vào bước gameplay.
4. Xác minh phần tài nguyên cần thiết nếu bằng chứng đã vô hiệu.
5. Hiển thị ngữ cảnh và chờ ý định tiếp tục.
6. Nhận trung tính rồi mới nhận hành động gameplay mới.

Đừng buộc sản phẩm phải mô phỏng đầy đủ công việc nền chỉ để “không mất tiến trình”. Tiến trình đã xác nhận và mô phỏng tiếp tục trong nền là hai lời hứa khác nhau.

### 10.4. Lớp lưu phải trả bằng chứng đúng cấp

Khi dùng IndexedDB, sự kiện hoàn tất giao dịch là một mốc khác với việc một request riêng lẻ trả thành công. Cần nối UI vào mốc phù hợp với hợp đồng của giao dịch, rồi vẫn đọc tài liệu độ bền và lỗi của môi trường đích. [MDN: IDBTransaction complete event](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event)

Với hệ thống tệp native, các bước staging, thay thế, đồng bộ và phục hồi có ý nghĩa riêng tùy nền tảng. Bài không cung cấp một đoạn mã đa nền tảng giả vờ bảo đảm toàn bộ chuỗi này.

Một giao diện cho bộ lưu thực ít nhất nên trả:

- Định danh yêu cầu và phạm vi phiên/slot.
- Revision của snapshot đã chụp.
- Kết quả theo cấp được hỗ trợ.
- Lỗi có thể diễn đạt, không để “đang lưu” vô hạn mà không có đường xử lý.
- Cách đối chiếu nếu kết quả chưa xác định.
- Điều kiện phải đọc lại bản xác nhận thay vì suy từ callback.

### 10.5. Kết nối trở lại không tự giải quyết xung đột

Nếu sau này có đồng bộ trực tuyến, đừng thêm một nhánh “mạng có lại → tải bản mới nhất và ghi đè”. Có thể bản cục bộ tiến xa hơn, bản từ dịch vụ thuộc profile khác, hoặc một kết quả cũ đến sau khi người chơi đổi slot.

Đó là một giao thức khác cần danh tính, phiên bản, quyết định xung đột và quyền của người chơi. Trong bài hiện tại, không có sync. Sự trung thực của chế độ ngoại tuyến đến từ việc nói đúng phần đã làm, không phải từ việc giấu một lần ghi đè tự động.

## 11. Kế hoạch kiểm tra trên bản build thật

### 11.1. Tách kiểm tra quy tắc với kiểm tra bằng chứng nền tảng

Một bản ghi kiểm thử hữu ích có bốn cột: **thao tác**, **điều quan sát**, **kết quả mong đợi**, **phần chưa được chứng minh**.

“Nhấn menu, thấy cây đứng yên” chỉ quan sát một vật thể. Muốn kiểm tra pause toàn bộ gameplay, cần chỉ dấu thích hợp cho tick, cooldown, AI, âm thanh, timer và input. Những chỉ dấu debug đó phục vụ kiểm thử, không nhất thiết xuất hiện trong HUD sản phẩm.

Các kịch bản sau nên có mặt khi phạm vi build tương ứng tồn tại:

| Kịch bản | Kết quả mong đợi | Bằng chứng cần thu |
|---|---|---|
| Menu mở rồi mất focus | Menu vẫn giữ pause khi focus trở lại | Tick gameplay và route/focus UI |
| Giữ nút khi mở menu | Không có hành động mới lúc đóng menu | Log action đã commit, không chỉ ảnh |
| Có input xếp hàng trước pause | Sự kiện cũ bị bỏ | Token enqueue và quyết định dispatch |
| Xuống nền giữa thao tác tải | Callback cũ không công bố thế giới | Operation ID, epoch và root hiện hành |
| Lưu revision N rồi chơi tiếp | ACK N không xóa dirty của N+1 | Snapshot được chụp và revision ACK |
| Rời phiên khi lưu đang chờ | ACK cũ không sửa UI phiên mới | Phạm vi phiên/slot và nhãn UI |
| Ngoại tuyến sau khi cảnh đã mở | Core loop không phụ thuộc mạng ngoài phạm vi | Trace nội bộ và thao tác thật |
| Khởi động lạnh ngoại tuyến | Phạm vi đã công bố có thể khởi động và chơi | Build sạch, trạng thái nội dung, đường tải |
| Cache/tài nguyên thiếu | Báo đúng phần thiếu, không giả sẵn sàng | Manifest, lỗi đọc, thông báo dễ hiểu |
| Ứng dụng bị kết thúc ở nền | Phục hồi từ bản đã xác nhận hoặc báo giới hạn | Nội dung khôi phục và mốc xác nhận |
| Tùy chọn giảm chuyển động bật | Menu/ready không bắt buộc hiệu ứng chuyển động | Quan sát UI và đường thao tác |
| Trình lưu từ chối | Có thông báo và lựa chọn không phá dữ liệu | Mã lỗi, state trước/sau, lựa chọn |

Không kiểm thử phá tệp tiến trình thật của người chơi. Dùng profile kiểm thử, môi trường phù hợp và dữ liệu có thể tái tạo. Bộ thử logic ở trên không làm việc này vì nó chỉ giữ các object trong RAM.

### 11.2. Đừng chỉ thử cùng một thứ tự callback

Đối với một phiên còn sống, lập ít nhất hai đường:

- `hidden → focus-out → focus-in → visible`.
- `focus-out → hidden → visible → focus-in`.

Cho mỗi đường, thêm thông báo lặp, menu còn mở và một kết quả tài nguyên đến muộn. Kết quả sau cùng phải dựa trên trạng thái còn hiệu lực, không dựa vào thông báo nào đến cuối tình cờ.

Đối với tải lạnh, kiểm tra cả từ chối snapshot trước khi tạo object engine và lỗi adapter sau khi đã dựng một phần. Không công bố scene nửa cũ nửa mới chỉ vì một đối tượng tải thành công trước các đối tượng còn lại.

### 11.3. Nhãn “Tiếp tục” cần kiểm tra như một phần của gameplay

Trên màn nhỏ và chữ lớn, người chơi vẫn phải thấy:

- Đang tạm dừng vì điều gì.
- Tiến trình nào còn trong phiên và tiến trình nào đã được lưu theo bằng chứng.
- Điều gì cần mạng và điều gì không.
- Nút tiếp tục, trở về hoặc sửa vấn đề đang có focus ở đâu.
- Lựa chọn bỏ thay đổi có hệ quả gì.

Không chỉ dùng một chấm xanh cho “đã lưu” hay một biểu tượng Wi-Fi cho khả năng ngoại tuyến. Có văn bản ngắn và cue không phụ thuộc riêng màu sắc; cách đưa thông tin không bằng mắt phải được tích hợp và kiểm thử nếu sản phẩm cam kết hỗ trợ.

### 11.4. Tiêu chí dừng kiểm thử và tái kiểm thử

Không đánh dấu đạt chỉ vì không crash. Một đợt kiểm thử có thể phân loại:

- **Đạt theo phạm vi:** hành vi quan sát phù hợp hợp đồng, có bằng chứng.
- **Không đạt:** có thay đổi state/input hoặc thông báo sai.
- **Chưa xác định:** thiếu log, điều kiện không tái tạo được hoặc mất tín hiệu xác nhận.
- **Chưa được kiểm tra:** nền tảng, thiết bị hay tình huống chưa chạy.

Sửa một lỗi callback không tự động xác minh đường khởi động lạnh; sửa cache không tự động xác minh tập tin tiến trình. Tái kiểm thử vùng bị thay đổi và các bất biến xuyên suốt có liên quan.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa hoặc kiểm tra cụ thể |
|---|---|---|
| Menu còn mở nhưng cây chạy | Callback focus xóa boolean chung | Tập lý do theo chủ sở hữu; log ai giữ và ai bỏ lý do |
| Quay lại là tưới ngay | Input giữ hoặc sự kiện cũ sống qua ranh giới | Stamp thế hệ lúc enqueue; yêu cầu trung tính phù hợp trước lần nhấn mới |
| UI không nhận nút tiếp tục | Menu bị đặt vào cùng nhánh dừng với gameplay | Kiểm tra process mode/router và đường UI được phép hoạt động |
| Cây tiến nhanh khi quay lại | Khoảng thời gian ở nền lọt vào accumulator | Reset mốc frame tại chuyển tiếp theo chính sách, không chạy bù |
| Cờ có mạng nhưng không tải được nội dung | Heuristic mạng bị dùng như bằng chứng endpoint | Tách network hint khỏi khả năng tài nguyên/dịch vụ thực |
| Đã hiện “sẵn sàng ngoại tuyến” nhưng thiếu chữ | Chỉ kiểm tra map, bỏ font hoặc bảng dịch | Manifest phụ thuộc đủ và thử mở lạnh theo locale thực |
| Lưu thành công xóa dirty mới | Callback dùng world hiện tại thay snapshot đã chụp | ACK đúng captured revision; so với revision đang chơi |
| Hiện “Đã lưu” ở phiên mới | Callback thiếu phạm vi phiên/slot | Run epoch và ticket sở hữu; kiểm tra lại trước cập nhật UI |
| Bấm lưu liên tục sinh nhiều ghi rối | Không có hợp đồng job/coalescing | Giới hạn pending và xác định rõ snapshot nào được chụp |
| Sau UNKNOWN tự ghi đè bản tốt | Retry mù mà không biết trạng thái ghi cũ | Đối chiếu hoặc backend fencing; UI không khẳng định thất bại chắc chắn |
| Tải lại được số điểm nhưng sai nước | Lưu các projection độc lập hoặc không kiểm tra chéo | Chuẩn hóa snapshot và kiểm tra bất biến trước công bố |
| Trở lại từ nền mất phần vừa chơi | Chỉ lưu trong callback thoát hoặc không chờ mốc phù hợp | Lưu theo mốc hợp lý; báo trạng thái; kiểm tra ngắt quãng theo nền tảng |
| Tác vụ bị hủy vẫn đổi cảnh | Hủy yêu cầu nhưng callback không kiểm tra token | Kiểm tra operation identity tại điểm công bố |
| Lặp focus làm pause không hết | Mỗi notification lặp thêm một lease mới | Một chủ sở hữu có một token hiện hành; xử lý idempotent |
| Đổi gói xong tự chạy dù người chơi chưa sẵn sàng | Bỏ assets đồng thời xóa ready | Hai lý do độc lập; kết quả tài nguyên không thay ý định người chơi |
| Nhấn về tiêu đề làm mất state mà không báo | Chưa phân biệt in-session và confirmed progress | Kiểm tra dirty, lựa chọn có ý nghĩa và xác nhận theo hệ quả |

Bảng là bản đồ chẩn đoán, không phải bằng chứng mọi lỗi có một nguyên nhân duy nhất. Khi sửa, tạo một trace nhỏ với token và revision để chứng minh đường gây lỗi cũ không còn đổi state sai.

## Bài thực hành

Mỗi bài độc lập. Không kế thừa state từ bài trước trừ khi đề nói rõ. Có thể dùng `readyGame()`, `click()` và lớp `LocalGame` trong chương trình; bỏ phần test/demo cuối nếu muốn có một môi trường chạy gọn hơn. Số assertion của bản bài tập bổ sung không cần bằng 3.029 vì đó là số của chương trình gốc.

### Bài 1. Bảng quyền pause khi menu và nền tảng chồng nhau

Tạo `g = readyGame()`. Không tưới và không bước mô phỏng.

Thực hiện theo thứ tự:

1. `m = g.openPauseMenu()`.
2. `g.setHidden(true)` rồi gọi cùng lệnh thêm một lần.
3. `g.setFocus(false)`.
4. `g.setHidden(false)`.
5. `g.setFocus(true)`.
6. `g.confirmContinue()`.
7. `g.closePauseMenu(m)`.

Yêu cầu:

- Lập bảng tập `reasons` sau từng bước; tập được sắp theo thứ tự chữ như `view()`.
- Ghi giá trị trả về ở bước 6 và 7.
- Cho biết khi nào world có thể chạy và input đã được arm hay chưa.
- Giải thích tại sao bước 6 có thể đã thay state dù trả về `false`.

### Bài 2. Input xếp hàng và nút giữ

Tạo một game mới bằng `readyGame()`. Gán `old = g.enqueueInput(true, 0)` nhưng chưa dispatch. Mở menu lấy token m, rồi đóng menu đúng token.

Lần lượt tính kết quả của:

- A: `g.dispatchInput(old)`.
- B: dispatch một `enqueueInput(true, 0)` mới.
- C: dispatch một `enqueueInput(false, 0)` mới.
- D: tạo `press = g.enqueueInput(true, 0)` rồi dispatch nó.
- E: dispatch lại chính `press`.
- F: dispatch một release mới, rồi một press mới cũng vào luống 0.

Đầu ra cần có bảng boolean, điểm và nước sau F. Nêu hai cơ chế khác nhau ngăn tưới lặp: cơ chế sự kiện và bất biến nghiệp vụ.

### Bài 3. Snapshot được xác nhận có phải state mới nhất?

Tạo `g = readyGame()`, tưới luống 0 đúng một lần rồi `g.step(2)`.

1. Chụp job A bằng `requestSave()`.
2. Tiến thêm ba bước.
3. Hoàn tất A bằng `unknown`.
4. Gọi `requestSave()` lần nữa, so identity với A.
5. Hoàn tất A bằng `ok`.
6. Chụp job B và hoàn tất B bằng `ok`.
7. Gọi `finishSave(A, "ok")` một lần nữa.

Hãy ghi revision đang chơi, revision xác nhận và dirty tại bước 2, 5, 6. Ghi tick/điểm của snapshot A. Có được nói state bước 2 đã lưu chỉ vì callback A ở bước 5 thành công không?

### Bài 4. Gói thiếu tài nguyên và callback tải lạnh đến muộn

Dùng instance mới, chưa gọi `newGame()`. Có snapshot hợp lệ:

```json
{
  "schema": 1,
  "build": "garden-local-v1",
  "tick": 5,
  "mask": 3,
  "water": 2,
  "revision": 7
}
```

Chuỗi kiểm tra:

1. Chấp nhận một local-check chỉ có ba ID đầu của `REQUIRED`.
2. Thử `newGame()`.
3. Chạy một local-check mới đủ bốn ID.
4. Gọi `beginRestore(snapshot)`, giữ ticket R.
5. `setHidden(true)` rồi `setHidden(false)`.
6. Gọi `finishRestore(R)`.
7. Gọi lại `beginRestore(snapshot)` lấy R2, hoàn tất R2 và xác nhận tiếp tục.

Yêu cầu: ghi phần còn thiếu sau bước 1; kết quả bước 2, 6; và active/tick/score/paused/armed sau hoàn tất R2 nhưng trước xác nhận, rồi sau xác nhận. Không được diễn giải mảng ID giả thành kết quả tải font thật.

### Bài 5. Viết nhãn UI đúng bằng chứng

Với từng ca dưới đây, chọn thông điệp chính và quyết định core loop có phải chờ mạng không. Chỉ dùng dữ kiện đề cho:

- A: Chỉ biết `networkHint = online`; gói cục bộ chưa được kiểm tra.
- B: Đủ gói theo báo cáo cục bộ của mô hình, đang foreground, cờ mạng offline; màn không có phụ thuộc dịch vụ bắt buộc.
- C: Đang chơi được trong RAM nhưng chưa thử mở lạnh; người dùng hỏi “Đóng rồi mở lại không mạng được không?”.
- D: Snapshot revision 9 đã chụp, world revision 12; kết quả ghi revision 9 chưa xác định.
- E: Một phần chơi theo hợp đồng sản phẩm thật cần dịch vụ bắt buộc; dịch vụ không dùng được. Không có chế độ cục bộ thay thế đã hỗ trợ.

Mỗi ca viết một câu UI ngắn, thêm một dòng giải thích cho người phát triển. Tránh câu khẳng định “đã lưu”, “đã đồng bộ” hay “ngoại tuyến đầy đủ” khi bằng chứng chưa đủ.

### Bài 6. Bộ thử adapter tối thiểu

Thiết kế một bộ thử cho bản build tích hợp, không chạy tác vụ phá dữ liệu. Bộ thử cần ít nhất sáu dòng, mỗi dòng có: điều kiện đầu, sự kiện, bằng chứng cần thu, kết quả kỳ vọng và điều không được suy ra.

Bắt buộc có:

- Giữ điều khiển gameplay khi mở/đóng menu.
- Mất focus và ẩn theo hai thứ tự.
- Kết quả kiểm tra gói cũ sau thay đổi package epoch.
- ACK lưu của phiên đã rời.
- Khởi động lạnh mất mạng với locale tiếng Việt và một tài nguyên thiết yếu cố ý không có trong bản thử.
- Một lần bộ lưu báo lỗi hoặc chưa biết kết quả.

Phân biệt assertion mô hình, kiểm thử tích hợp và kiểm thử trải nghiệm với người chơi. Không ghi “đạt khả năng tiếp cận” chỉ vì kiểm thử số không có lỗi.

<details>
<summary>Gợi ý và đáp án để tự đối chiếu</summary>

### Bài 1

| Sau bước | reasons | Đang chạy? |
|---|---|---|
| 1 | `["menu"]` | Không |
| 2, kể cả lệnh lặp | `["hidden", "menu", "ready"]` | Không |
| 3 | `["focus", "hidden", "menu", "ready"]` | Không |
| 4 | `["focus", "menu", "ready"]` | Không |
| 5 | `["menu", "ready"]` | Không |
| 6 | `["menu"]` | Không |
| 7 | `[]` | Có |

Bước 6 trả false vì menu còn sở hữu quyền pause. Tuy nhiên nó đã bỏ ready hợp lệ. Bước 7 trả true khi bỏ đúng token menu; đó cũng là một thao tác UI chủ động. Input vẫn chưa armed vì thay đổi tập lý do đã hủy thế hệ. Cần quan sát trung tính ở thế hệ mới rồi mới nhận hành động gameplay.

Lặp hidden=true không làm tăng số chủ sở hữu. Nếu chương trình của bạn cần hai lần visible để khôi phục sau hai hidden giống nhau, nó đã biến trạng thái lặp thành bộ đếm sự kiện sai nghĩa.

### Bài 2

A=false vì thế hệ cũ. B=false vì sau ranh giới chưa có trung tính hợp lệ. C=false là đúng: release arm input nhưng không tưới. D=true; E=false vì sequence đã được xử lý. F cho release=false và press=false vì luống 0 đã được tưới. Điểm cuối bằng 1, nước còn 3.

Số thế hệ/sequence và cạnh nhấn mới kiểm soát đường ý định. Bất biến mask/nước ngăn một luống nhận thêm lần commit trong domain này. Không nên bỏ cơ chế input chỉ vì một thao tác nghiệp vụ hiện tại có tính idempotent: thao tác khác có thể tiêu hao tài nguyên mỗi lần.

### Bài 3

Sau tưới và hai bước: tick=2, điểm=1, revision=3. Job A chụp đúng dữ kiện đó.

| Mốc | Revision hiện hành | Revision xác nhận | Dirty |
|---|---:|---:|---|
| Bước 2 | 6 | Chưa có | true |
| Bước 5 | 6 | 3 | true |
| Bước 6 | 6 | 6 | false |

Ở bước 4, requestSave trả lại chính A vì UNKNOWN chưa được đối chiếu xong. Bước 7 trả false do A không còn là job sở hữu hiện hành.

ACK A chỉ xác nhận candidate revision 3 trong mô hình; nó không chứng minh revision 6 đã được xác nhận. Bản thật còn phải xét cấp độ bền mà backend cam kết.

### Bài 4

ID còn thiếu là `font-vi-v1`. Bước 2 trả false. Ở bước 5, hidden làm hủy tác vụ restore và giữ ready; callback R ở bước 6 trả false.

R2 hợp lệ có thể commit. Trước confirmContinue: active=true, tick=5, score=2, paused=true, armed=false. Sau confirmContinue: active=true, tick=5, score=2, paused=false, armed=false.

Những trường này chỉ kiểm tra quyết định của mô hình. Chưa có font, engine hay thiết bị nào được tải bằng mảng ID trong chương trình.

### Bài 5

- **A:** “Đang kiểm tra dữ liệu chơi cục bộ.” Người phát triển không có bằng chứng gói sẵn sàng chỉ nhờ cờ online; core phải chờ điều kiện thực sự cần, không “chờ mạng” như một mục tiêu thay thế.
- **B:** “Có thể tiếp tục màn này ở chế độ cục bộ.” Trong phạm vi mô hình đã nêu, không cần chờ mạng. Bản build thật cần kiểm tra tài nguyên và trải nghiệm tương ứng trước khi dùng lời hứa sản phẩm.
- **C:** “Phiên hiện tại vẫn chạy; khả năng mở lại không mạng chưa được xác minh.” Không được đổi warm-session evidence thành cold-start guarantee.
- **D:** “Chưa xác nhận được kết quả lưu gần nhất.” Revision 12 vẫn chưa có ACK; UNKNOWN của revision 9 cũng không đồng nghĩa chắc chắn không ghi được.
- **E:** “Phần chơi này hiện cần kết nối tới dịch vụ.” Chỉ cung cấp lựa chọn cục bộ khác nếu sản phẩm thực sự có hỗ trợ và đủ điều kiện; không giả xác thực hay sửa điều kiện truy cập.

Có thể rút ngắn từ ngữ theo UI, nhưng không được rút mất điều kiện làm thay đổi ý nghĩa.

### Bài 6

Một bộ thử chấp nhận được có thể dùng ma trận:

| Ca | Bằng chứng | Kết quả cần thấy | Không suy ra |
|---|---|---|---|
| Giữ nút qua menu | Queue token, state nút logic, log commit | Không commit sau đóng menu cho đến trung tính rồi nhấn mới | Mọi thiết bị khác đều có cùng callback |
| Hai thứ tự focus/hidden, có lặp | Tập reason và tick | Không bỏ menu, không chạy bù, chờ ready theo policy | Nền tảng luôn gửi đủ notification |
| Check gói cũ | Package epoch, ticket, missing IDs | Kết quả cũ bị bỏ, kiểm tra mới mới có thể gỡ assets | Tài nguyên đọc được ngoài đời |
| ACK phiên cũ | Run/slot ID và captured revision | Không sửa world hay nhãn phiên mới | Ghi vật lý ngoài runtime đã bị hủy |
| Cold start tiếng Việt thiếu font | Bản thử riêng, lỗi đọc, ảnh/UI route | Báo phần chưa sẵn sàng, không nhận sẵn sàng ngoại tuyến | Một bản có font đã được kiểm tra toàn bộ locale |
| Lưu failed/unknown | Trạng thái request và bản xác nhận cũ | Không báo “Đã lưu state mới”, có lựa chọn rõ ràng | Có bảo đảm mất điện/độ bền |
| Mở lại menu/ready bằng bàn phím | Focus thật và chuỗi thao tác | Truy cập được nút cần thiết, focus rõ, không lọt gameplay | Toàn bộ game đã đáp ứng mọi nhu cầu tiếp cận |

Các ca model không cần mạng hoặc thiết bị. Các ca bản build thật cần môi trường và dữ liệu thử. Nếu có nghiên cứu trải nghiệm, cần phạm vi, đồng thuận và kết quả riêng; không thay bằng nhãn “kiểm thử thủ công” chung chung.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao focus-in không nên đặt trực tiếp paused=false?
2. Một release đã được xếp hàng trước menu có đủ để arm input sau menu không?
3. Điểm khác nhau giữa warm resume và cold continue là gì?
4. Vì sao ACK revision 5 có thể để dirty=true khi state đang ở revision 7?
5. Cờ mạng online có chứng minh local content hoặc một endpoint đã dùng được không?
6. Vì sao thành công trong mô hình kiểm tra manifest chưa đủ để quảng bá khởi động lạnh ngoại tuyến?
7. Hủy token callback trong runtime có chứng minh một thao tác ghi vật lý đã bị hủy không?
8. Nếu bộ lưu trả UNKNOWN, câu “chắc chắn không lưu được” sai ở điểm nào?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Nó chỉ sở hữu trạng thái focus. Menu, tài nguyên, tác vụ restore hoặc ready có thể vẫn đang giữ quyền dừng. Phải bỏ đúng lý do và tính lại điều kiện chạy.
2. Không. Nó thuộc thế hệ cũ. Dùng nó làm bằng chứng trung tính mới sẽ cho callback chậm mạo danh quan sát hiện tại.
3. Warm resume giữ world đang sống và dựng lại quyền điều khiển; cold continue cần đọc/kiểm tra/dựng snapshot. Cả hai vẫn phải giữ input cũ ngoài phiên mới.
4. ACK nói về snapshot đã chụp, không nói mọi thay đổi sau đó. Revision 7 chưa được job tương ứng xác nhận.
5. Không. Đó chỉ là một gợi ý trạng thái kết nối. Tài nguyên cục bộ và khả năng của một dịch vụ cần bằng chứng theo hợp đồng riêng.
6. Mảng ID là dữ kiện kiểm thử trong RAM. Chưa kiểm tra loader, font, cache, update, storage, quyền nền tảng hoặc đường mở lại thực tế.
7. Không. Nó chặn tác động callback vào runtime, nhưng tác vụ backend có thể đã commit hoặc vẫn đang chạy. Backend cần giao thức thứ tự/cancel/fencing của riêng mình.
8. UNKNOWN không xác nhận thành công hay thất bại. Phải giữ mốc đã xác nhận trước đó, nói đúng sự không chắc và đối chiếu theo khả năng backend.

</details>

## Checklist nghiệm thu

- [ ] Tạm dừng có danh sách hệ thống và miền đồng hồ được xác định.
- [ ] Mỗi chủ sở hữu chỉ bỏ quyền dừng của chính mình.
- [ ] Thông báo nền tảng lặp hoặc đổi thứ tự không làm mất pause khác.
- [ ] Gameplay input cũ mang thế hệ lúc enqueue và bị loại sau ranh giới.
- [ ] Nút xác nhận UI không lọt xuống gameplay trong cùng sự kiện.
- [ ] Trung tính/rearm phù hợp với các phương án điều khiển đang hỗ trợ.
- [ ] Không chạy bù thời gian nền nếu hợp đồng gameplay không yêu cầu.
- [ ] Snapshot không chứa callback, handle hay trạng thái đầu vào của phiên cũ.
- [ ] ACK chỉ xác nhận revision đã chụp và đúng phạm vi phiên/slot.
- [ ] Gói nội dung ngoại tuyến có phạm vi, phiên bản và đường kiểm tra thực.
- [ ] Network hint không được dùng thay bằng chứng tài nguyên hoặc dịch vụ.
- [ ] Có kiểm tra mở lạnh, thiếu tài nguyên, lỗi lưu và callback đến muộn trên bản build.
- [ ] UI nói rõ khác nhau giữa state trong phiên, state đã xác nhận và state chưa biết kết quả.
- [ ] Mọi khẳng định độ bền, khả năng tiếp cận hoặc hỗ trợ nền tảng đều có bằng chứng ngoài bộ thử logic khi cần.

## Tài liệu tham khảo

Các liên kết được mở và đối chiếu khi biên soạn. Những luống cây, revision, token, manifest và số kiểm thử ở đây là mô hình học tập tự xây dựng, không phải bảo đảm từ các nguồn.

1. [Godot 4.5: Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html): pause của cây scene, process mode và giới hạn khi signal vẫn có thể gọi hàm.
2. [Godot 4.5: Handling quit requests](https://docs.godotengine.org/en/4.5/tutorials/inputs/handling_quit_requests.html): khác biệt giữa yêu cầu thoát, xuống nền và khả năng ứng dụng bị kết thúc.
3. [Godot 4.5: MainLoop](https://docs.godotengine.org/en/4.5/classes/class_mainloop.html): các notification ứng dụng/focus và phạm vi nền tảng; khóa phiên bản engine khi tích hợp.
4. [MDN: Page Visibility API](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API): trạng thái hiển thị cùng các giới hạn lịch chạy nền của trình duyệt.
5. [MDN: Navigator.onLine](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/onLine): vì sao tín hiệu kết nối chỉ nên hỗ trợ thông tin chứ không thay kiểm tra khả năng.
6. [MDN: Using Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers): vòng đời worker, chuẩn bị cache và phục vụ nội dung cho ứng dụng có phần ngoại tuyến.
7. [MDN: Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria): hạn mức, chế độ lưu và trường hợp dữ liệu trình duyệt không còn.
8. [MDN: IDBTransaction complete event](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event): mốc hoàn tất giao dịch; không nhầm với một callback request đơn lẻ.
