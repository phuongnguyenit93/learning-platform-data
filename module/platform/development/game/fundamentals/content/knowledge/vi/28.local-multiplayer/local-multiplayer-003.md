# Quản lý tham gia, rời phiên và ngắt kết nối tay cầm

> **Trọng tâm bài học:** Quản lý Join, mất kết nối, Resume và Leave như các chuyển trạng thái khác nhau để giữ đúng suất, điểm và quyền điều khiển của từng người chơi. **Nguyên tắc cốt lõi:** Mất đường input không đồng nghĩa rời phiên; mọi mẫu đầu vào và yêu cầu xác nhận phải được kiểm tra theo vòng đời lúc chúng phát sinh, rồi chỉ nhận cử chỉ mới sau rào chắn trung tính phù hợp.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kết nối thiết bị, lượt gán thiết bị, suất tham gia và nhân vật trong thế giới.
2. Định nghĩa riêng chính sách tham gia mới, mất kết nối tạm thời, trở lại và rời phiên có chủ đích.
3. Trung hòa đầu vào đang giữ ngay khi mất thiết bị mà không xóa điểm hoặc làm thay đổi người chơi còn lại.
4. Đóng dấu đầu vào ở thời điểm tiếp nhận, từ chối gói thuộc kết nối, binding hoặc ngữ cảnh cũ.
5. Kiểm tra lại một yêu cầu nối lại ngay lúc xác nhận, kể cả khi ID thiết bị được dùng lại hoặc người dùng chọn tay cầm khác.
6. Lập bộ kiểm thử có đầu ra xác định, đồng thời chỉ rõ phần nào còn phải kiểm tra trên engine và phần cứng.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Một trò chơi hai người trên cùng máy thường chạy đúng trong buổi thử đầu tiên: cắm hai tay cầm, tạo hai nhân vật, mỗi người bấm nút của mình. Lỗi khó xuất hiện khi P2 rút tay cầm lúc đang giữ hướng, kết nối lại sau khi bảng xác nhận đã mở, hoặc rời phiên rồi nhường chỗ cho người mới. Nếu xem mọi sự kiện đó là “xóa player rồi tạo lại”, trò chơi có thể mất điểm, chuyển điều khiển sang P1, hoặc thực hiện một thao tác người chơi chưa chủ động bấm.

Bài học này xây dựng vòng đời cho một phiên **nhiều người cục bộ**. Thông tin thiết bị chỉ giúp ứng dụng định tuyến đầu vào, không xác minh con người hoặc tài khoản. Ví dụ sử dụng một vườn cây hư cấu: hai người điều khiển hai xe làm vườn, không có nội dung chiến đấu. Mọi thử nghiệm dưới đây là mô hình JavaScript trong bộ nhớ; chúng không thay thế việc rút/cắm tay cầm thật trong bản build.

Kiến thức cần có: vòng lặp cập nhật, sự kiện nhấn/thả, dữ liệu bất biến ở biên hàng đợi và máy trạng thái hữu hạn. Ví dụ dùng JavaScript với trường riêng của lớp và mô-đun tích hợp của Node.js, không cần gói bên ngoài. Không cần đọc bài khác hoặc có dự án engine để chạy mô hình.

## 2. Bốn định danh không được gộp làm một

### 2.1. Suất tham gia không phải cổng USB

Giả sử người ngồi bên phải đã chọn nhân vật Lá và có 4 điểm. “P2” trong bài là một **suất tham gia của phiên đang mở**. Khi tay cầm hết pin, P2 vẫn có thể là cùng suất đó, cùng nhân vật và cùng điểm; chỉ đường nhận đầu vào bị gián đoạn.

Một thiết bị cắm vào không mặc nhiên là một người chơi mới. Một người đổi tay cầm cũng không mặc nhiên phải đổi suất. Ngược lại, khi người chơi chủ động rời phiên và người khác tham gia, dù dùng đúng tay cầm cũ, đó có thể là một lượt sở hữu suất mới.

| Khái niệm | Ví dụ | Khi nào cần thay |
| --- | --- | --- |
| Suất hiển thị | P1, P2 | Giữ ổn định để UI và người chơi nhận ra vị trí |
| Lượt sở hữu suất, `life` | P2 ở lượt 12 | Thay khi suất được giải phóng rồi nhận người mới |
| Kết nối thiết bị | Tay cầm ID 8, connection 17 | Thay sau một vòng mất/kết nối lại theo hợp đồng adapter |
| Lượt gán, `binding` | Connection 17 điều khiển P2 bằng binding 21 | Thay mỗi khi gán lại hoặc vô hiệu hóa đầu vào đã đệm |

Nhân vật trong scene có thể là một đối tượng khác, được ánh xạ từ suất. Không lấy thứ tự trong mảng thiết bị làm chỉ số suất lâu dài. Nếu thiết bị thứ nhất rời danh sách, việc danh sách được thu gọn không cho phép P2 bỗng trở thành P1.

### 2.2. ID giống nhau chưa đủ chứng minh cùng vòng đời

Một adapter tổng quát nên có khái niệm “lần kết nối này”, thay vì truyền đi một số nguyên trần. Mô hình dùng một object handle bất biến chứa `id` và `connection`. So sánh handle dựa trên object còn sống do chính phiên tạo, không chỉ so sánh `id`.

Ca kiểm thử ID 8 được dùng lại là bài thử đối kháng với giả định của ứng dụng, **không phải khẳng định mọi backend tái sử dụng ID**. Chẳng hạn, SDL3 mô tả `SDL_JoystickID` là ID không được tái sử dụng trong vòng đời ứng dụng và cấp ID mới sau khi nối lại. Khi dùng backend đó, tôn trọng hợp đồng của SDL; vẫn giữ lượt gán của ứng dụng vì binding có thể đổi mà kết nối không đổi. [SDL3: SDL_JoystickID](https://wiki.libsdl.org/SDL3/SDL_JoystickID)

Không dùng tên tay cầm hoặc GUID kiểu thiết bị như một tài khoản. Hai tay cầm cùng mẫu có thể cần hai suất riêng. Một ID hệ điều hành, ngay cả khi ổn định trong một khoảng thời gian, cũng không chứng minh người đang cầm là người trước đó.

### 2.3. Ngữ cảnh phiên chặn callback thuộc màn cũ

Ngoài kết nối và binding, cần biết lệnh thuộc ngữ cảnh nào. Trở về lobby rồi bắt đầu lại có thể giữ nguyên tay cầm nhưng thay đổi ý nghĩa của các nút. Một gói “xác nhận” từ bảng kết quả không được trở thành lệnh làm vườn ở vòng kế tiếp.

Mô hình dùng `epoch` để đánh dấu ngữ cảnh đó. `epoch`, `life`, connection và binding giải quyết các ranh giới khác nhau; chúng không phải bốn tên gọi của cùng một bộ đếm.

## 3. Chốt chính sách trước khi viết callback

Không có một chính sách đúng cho mọi game. Điều quan trọng là người chơi biết mình được giữ lại gì và hệ thống có một nơi quyết định.

Chính sách của ví dụ:

| Tình huống | Chính sách Vườn Nhỏ | Điều không được tự suy |
| --- | --- | --- |
| Thiết bị chưa gán kết nối | Có thể đề nghị tham gia tại lobby | Kết nối không tự tạo nhân vật |
| Thiết bị đã gán bấm Join lần nữa | Bỏ qua yêu cầu trùng | Không tạo P3 hoặc reset P1 |
| Đang chơi, một thiết bị mới xuất hiện | Đóng tham gia mới; chờ lobby | Không dùng Join để chiếm suất LOST |
| P2 mất thiết bị | Giữ suất, điểm và vị trí; trung hòa input | Không coi là tự nguyện rời |
| P2 nối lại | Chọn đúng suất, xác nhận thiết bị, thả về trung tính rồi bấm mới | Không tiếp tục lệnh đang giữ |
| P2 chọn rời phiên | Có xác nhận; giải phóng suất và tách bản tóm tắt | Không ngầm chuyển điểm cho người đến sau |
| Quay về lobby | Đổi epoch, xóa input và bảng xác nhận cũ; giữ suất hiện còn | Đây không phải lưu xuống đĩa |
| Không còn ai điều khiển được | UI phục hồi hoặc chính sách chờ của sản phẩm | Không tự phỏng đoán ai là chủ tài khoản |

Ở đây P1 được tiếp tục khi P2 LOST. Một game co-op có thể cần dừng cả mô phỏng; game đối kháng có thể cần dừng vòng hoặc xử lý theo luật đã công bố. Không lấy “chạy cùng máy” làm lý do mặc định rằng mọi người đều nên bị pause, hoặc rằng người còn lại phải chịu mất tiến trình.

Nếu game cần thời gian chờ, mô tả rõ đồng hồ nào chạy khi cửa sổ mất focus, pause hoặc máy ngủ. Hết một bộ đếm thời gian không tự chứng minh người chơi đã đồng ý bỏ suất. Có thể đưa ra lựa chọn tiếp theo hoặc áp dụng quy tắc phiên đã thông báo; đừng lặng lẽ xóa dữ liệu bằng một callback timer không còn đúng ngữ cảnh.

## 4. Máy trạng thái nhỏ, chuyển trạng thái có điều kiện

Ví dụ dùng ba trạng thái suất:

- `EMPTY`: chưa có người tham gia; không có binding và điểm của lượt cũ.
- `ACTIVE`: có suất và một kết nối hiện tại được gán.
- `LOST`: còn suất nhưng không có đầu vào hợp lệ từ thiết bị đã mất.

`armed` là cờ riêng của bộ nhận đầu vào. ACTIVE nhưng chưa armed là trạng thái bình thường ngay sau Join, Start, Resume hoặc một lỗi hàng đợi. Không cần biến mọi nút nhấn thành một trạng thái của phiên.

```mermaid
flowchart TD
    A["Thiết bị chưa gán trong lobby"] --> B["Yêu cầu Join rõ ràng"]
    B --> C{"Còn suất và kết nối hợp lệ?"}
    C -- "Có" --> D["ACTIVE, input trung tính, chưa armed"]
    C -- "Không" --> E["Từ chối, không sửa suất khác"]
    D --> F["Nhận trung tính rồi nhấn mới"]
    F --> G["Điều khiển bình thường"]
    G --> H["Mất kết nối"]
    H --> I["LOST, giữ điểm và vị trí"]
    I --> J["Chọn suất và thiết bị để Resume"]
    J --> K{"Ticket còn đúng khi xác nhận?"}
    K -- "Có" --> D
    K -- "Không" --> I
    G --> L["Yêu cầu rời phiên"]
    I --> L
    L --> M{"Xác nhận còn hiệu lực?"}
    M -- "Có" --> N["Tóm tắt lượt cũ, EMPTY"]
    M -- "Hủy hoặc đã thay đổi" --> O["Giữ trạng thái hiện tại"]
```

Sơ đồ minh họa chính sách, không phải ảnh chụp engine. Trong mã, hộp thoại chỉ là ticket dữ liệu; bài chưa tạo UI thực.

Một chuyển trạng thái phải kiểm tra ít nhất:

1. Trạng thái nguồn hiện tại.
2. Suất và lượt sở hữu đang được nhắc tới.
3. Kết nối ứng viên còn hiện diện không.
4. Thiết bị đã được suất khác nhận chưa.
5. Ngữ cảnh bảng xác nhận còn đúng không.

Không dùng một boolean `connected` để thay tất cả các câu hỏi này.

## 5. Tham gia mới là một giao dịch của phiên

### 5.1. Từ ý định Join tới suất đã tồn tại

Luồng cơ bản: tiếp nhận ý định Join → kiểm tra cửa tham gia đang mở → tìm suất EMPTY → đặt định danh lượt mới → gán thiết bị → tạo/hiển thị nhân vật → xuất snapshot cho UI.

Trong mô hình, “tạo nhân vật” chỉ là khởi tạo vài trường `pos`, `score`, `actions`. Trong engine, spawn prefab/scene hoặc nạp tài nguyên có thể thất bại hay hoàn thành muộn. Khi đó nên có trạng thái chuẩn bị hoặc reservation riêng:

- Giữ chỗ có giới hạn trong lúc chuẩn bị.
- Lưu token của yêu cầu và ngữ cảnh.
- Không xuất người chơi đã vào thành công trước khi actor sẵn sàng.
- Nếu khâu chuẩn bị bị từ chối, trả reservation và pairing theo quy tắc rõ ràng.
- Nếu callback cũ đến sau khi người chơi đã hủy, giải phóng tài nguyên vừa tạo; không công bố nó.

Đoạn mã dưới **không triển khai spawn bất đồng bộ**. Không lấy thao tác gán object trong JavaScript làm bằng chứng rằng engine có giao dịch vật lý hoặc nguyên tử tương đương.

### 5.2. Nút Join không được tràn sang gameplay

Một nút có thể được gán vừa “tham gia” vừa “tương tác”. Nếu dùng cùng sự kiện cho cả hai tầng, xe làm vườn vừa xuất hiện đã tương tác ngay. Chính sách của bài: cử chỉ Join được tầng phiên tiêu thụ; gameplay nhận trạng thái trung tính, sau đó chờ người chơi thả và bấm mới.

Với bàn phím dùng chung, “thiết bị đã chiếm” không đủ mô tả phạm vi. Có thể cần nhóm phím độc lập hoặc scheme riêng. Ví dụ này cố ý chỉ nhận một handle cho mỗi suất và không chia sẻ handle. Muốn mở rộng, phải thay mô hình pairing và các kiểm thử chồng lấn thay vì bỏ kiểm tra trùng thiết bị.

### 5.3. Giới hạn số người là luật, không phải ngẫu nhiên của mảng

Tối đa hai suất. Nếu cả hai đã có chủ, kể cả một suất LOST, thiết bị mới không được đẩy người cũ ra. UI nên báo “Đủ hai người; P2 đang chờ kết nối lại”, thay vì chỉ “Không tham gia được”.

Mô hình cho tối đa tám kết nối hiện diện để giới hạn bộ nhớ; đây là giới hạn tự chọn cho bài, không phải thông số phần cứng hoặc giới hạn engine.

## 6. Mất kết nối: dừng lệnh, không xóa người

### 6.1. Thứ tự xử lý ảnh hưởng trực tiếp tới một frame tiếp theo

Khi nhận mất kết nối đã được adapter xác định đúng:

1. Làm handle cũ không còn là kết nối sống.
2. Vô hiệu hóa yêu cầu Resume đang chọn handle đó.
3. Tìm suất đang sở hữu handle.
4. Gỡ binding, đổi suất sang LOST.
5. Xóa hàng đợi riêng của suất và trung hòa `heldX`, `heldAction`.
6. Giữ điểm, vị trí, định danh lượt và dữ liệu gameplay cần giữ.
7. Xuất trạng thái mới cho UI và hệ thống mô phỏng liên quan.

Nếu chỉ đặt `connected = false` nhưng motor vẫn đọc vector cuối cùng, nhân vật có thể tiếp tục trôi. Nếu đợi tới khi UI “đóng hộp thoại”, logic mô phỏng có thể chạy thêm nhiều tick bằng lệnh cũ.

Trong ví dụ, tick của P2 LOST không di chuyển. Đây là một motor số học một chiều, không có quán tính, trọng lực hoặc collider. Game vật lý cần quyết định vận tốc thân, animation và cơ chế va chạm khi đầu vào mất. Trung hòa intent không có nghĩa mọi vật thể đang bay sẽ đứng lại hợp lý.

### 6.2. Điểm số thuộc gameplay, không thuộc dây cắm

P2 đang có 4 điểm thì sau mất tay cầm vẫn có 4 điểm. Mã chỉ thay binding và cờ đầu vào. Input edge được đếm trong trường `actions` để kiểm tra đúng người nhận; **nó không tự cấp điểm**. Hàm `award` là ranh giới giả định chỉ được gameplay xác nhận gọi tới.

Điểm đã đạt và ý định đang dở không phải một loại dữ liệu. Một tác vụ đang giữ nút có thể phải hủy hoặc trả reservation, tùy luật. Không tự cấp thành công vì nút vẫn đang giữ trước khi hết pin.

### 6.3. Đừng chữa P2 bằng cách phá P1

Không xóa toàn bộ Input Map hoặc hàng đợi toàn cục chỉ vì một tay cầm mất. Trong mô hình:

- Hàng đợi riêng từng suất.
- Held state riêng từng suất.
- Binding riêng từng suất.
- Loss của P2 không đổi binding, điểm, vị trí hay cờ input của P1.

Một chuyển màn chung như `backToLobby` có quyền làm mới ngữ cảnh mọi suất vì đó là ranh giới chung. Đừng đánh đồng nó với mất một thiết bị. Bộ kiểm thử so sánh snapshot P1 trước/sau để bắt khác biệt này.

## 7. Nối lại là một quyết định mới, không phải khôi phục sự kiện cũ

### 7.1. Đề nghị Resume và xác nhận phải tách nhau

P2 LOST; tay cầm ID 9 xuất hiện. UI cho phép chọn “Dùng tay cầm này cho P2”. Tại thời điểm mở UI, ứng viên hợp lệ. Trước lúc xác nhận, ứng viên có thể bị rút, được suất khác nhận hoặc bảng đã bị thay bằng bảng khác.

Ticket Resume trong ví dụ chứa suất, `life`, `epoch`, handle và nonce. Controller lưu đúng object ticket đang chờ. Xác nhận chỉ hợp lệ khi object đó vẫn là yêu cầu hiện tại và các điều kiện sống còn đúng.

Ticket không phải token đăng nhập. Object identity và `WeakSet` dùng ở đây để phát hiện nhầm vòng đời trong cùng một tiến trình; không phải cơ chế bảo vệ trước mã độc hay người gửi không đáng tin.

### 7.2. Vì sao không tự nhận thiết bị “gần giống”?

Game có thể tự đề xuất thiết bị hồi phục dựa trên API engine, nhưng việc đề xuất và quyền sở hữu suất của sản phẩm vẫn cần nhất quán. Với hai tay cầm giống nhau, một bảng hiển thị tên mẫu không đủ để người dùng biết đang chọn cái nào.

Có thể dùng biểu tượng nút được bấm, nhãn P1/P2 hoặc màn kiểm tra ngắn, không chỉ màu. Không bắt người đã mất tay cầm phải dùng chính thiết bị đang mất để mở đường phục hồi. Menu chung hoặc một phương án điều khiển thay thế cần dẫn tới cùng giao dịch, không tạo một đường lách bỏ qua kiểm tra slot.

Unity `PlayerInput` cung cấp các thông báo mất/lấy lại thiết bị theo chế độ notification được cấu hình. Bài ánh xạ chúng thành ý định vòng đời; API đó không tự thực thi chính sách giữ 4 điểm, xác nhận P2 hoặc chờ neutral của ví dụ. [Unity: PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html)

### 7.3. Lệnh removal tới muộn cũng phải bị chặn

Giả sử handle cũ H8a đã mất, H8b mới đang sống nhưng cùng có `id = 8`. Một notification cũ gắn H8a không được xóa H8b. Mô hình `disconnect` so handle đang lưu trong map, không gọi `delete(id)` vô điều kiện.

Điều này chỉ hữu ích nếu adapter đã gắn đúng vòng đời từ đầu. Nếu native API chỉ đưa một số ID và ứng dụng trì hoãn cả khâu phân loại sự kiện tới sau khi trạng thái đã đổi, controller không thể tự phục hồi thông tin bị mất. Cần giữ thứ tự sự kiện theo hợp đồng backend, đóng dấu sớm, hoặc tạm ngừng route để đối soát khi không chắc; không suy ra “chắc là thiết bị mới”.

## 8. Input cũ phải chết ở ranh giới binding

### 8.1. Đóng dấu trước hàng đợi, không tra cứu lại khi lấy ra

Một gói input của ví dụ gồm:

| Trường | Ranh giới được bảo vệ |
| --- | --- |
| `epoch` | Màn/ngữ cảnh đã đổi |
| `id`, `life` | Suất đã nhường cho lượt mới |
| `handle` | Thiết bị mất rồi trở lại, kể cả cùng ID số |
| `binding` | Cùng kết nối nhưng binding bị làm mới |
| `seq` | Trùng, thiếu hoặc đảo thứ tự trong một binding |
| `x`, `action` | Snapshot đầu vào được chuẩn hóa |

Hàm `capture` là cửa vào sớm của ứng dụng. Nó tạo object bất biến rồi mới có thể đưa object đó vào một hàng đợi trì hoãn của adapter. `enqueue` là hàng đợi trong controller, kiểm lại dấu trước khi nhận. `tick` kiểm lại lần nữa trước khi áp dụng.

Làm ngược lại rất nguy hiểm: chỉ đệm `{deviceId: 8, action: true}`, đến tick sau mới hỏi “ID 8 hiện thuộc ai?” và gắn thế hệ hiện tại vào. Khi đó một lệnh cũ có thể được hợp thức hóa thành lệnh mới. Thế hệ phải mô tả **lúc sự kiện được chụp**, không phải lúc nó được tiêu thụ.

### 8.2. Neutral-rearm không đồng nghĩa chỉ chờ một nút Up

Ví dụ có trục rời rạc `x ∈ {-1,0,1}` và một nút boolean. Neutral nghĩa là **cả** `x = 0` lẫn `action = false`. Sau Join/Resume/lỗi hàng đợi:

- `armed = false`.
- Mọi mẫu không trung tính được đọc nhưng không làm nhân vật di chuyển hoặc phát action.
- Mẫu trung tính hợp lệ bật armed.
- Chỉ một cạnh nhấn mới sau đó mới tăng `actions`.

Tay cầm thật có nhiều trục, deadzone và trigger. Adapter phải chuẩn hóa theo cấu hình người dùng, không áp điều kiện “mọi số float phải đúng bằng 0”. Nếu dùng nhiều nguồn điều khiển cho một intent, neutral cần xét toàn bộ các nguồn liên quan hoặc tách rào chắn theo thiết kế đã kiểm thử.

Không bắt người có tùy chọn bật/tắt phải vô hiệu hóa quyền truy cập. Hãy định nghĩa lại trạng thái intent khi nối lại và cung cấp thao tác hủy rõ ràng. Barrier ngăn lệnh ngoài ý muốn, không phải một bài kiểm tra khả năng vận động.

### 8.3. Hàng đợi đầy hoặc thiếu mẫu không được phát lại một nửa cử chỉ

Mỗi suất có tối đa tám mẫu chờ. Khi một mẫu thứ chín tới mà chưa tick, ví dụ xóa hàng đợi suất đó, trung hòa và đổi binding generation. Tất cả mẫu đã capture bằng binding cũ trở thành STALE, dù cùng handle vẫn còn cắm.

Nếu nhận số thứ tự bị nhảy, ví dụ cũng hủy input và chờ neutral. Nó không đoán rằng mẫu bị mất là “thả nút”, không tự hoàn thành một thao tác.

Đây là chính sách bảo toàn điều khiển có chủ đích. Nó có thể bỏ một hành động người dùng thực sự đã thử. Vì vậy production phải đo tình huống queue overflow và sửa lỗi event loop thay vì coi neutral-rearm là cách che một backend quá chậm.

Các mẫu được yêu cầu FIFO trong từng binding. Đây không phải giao thức mạng chống reorder và không cam kết giữ mọi cạnh bấm nếu adapter cố ý bỏ mẫu.

## 9. Sản phẩm mẫu: giữ P2, thay thiết bị, không chạm P1

### 9.1. Dữ kiện đầy đủ

- Hai suất P1 và P2; tối đa hai người.
- P1 dùng ID 7, có 2 điểm.
- P2 dùng ID 8, có 4 điểm.
- Cả hai đã Start và gửi neutral hợp lệ.
- Một tick ứng dụng `heldX` một lần: `x = 1` tăng vị trí thêm một đơn vị số học.
- `actions` đếm cạnh nhấn hợp lệ; `score` chỉ đổi bằng `award`.
- P2 gửi `x = 1, action = true`, tick một lần.
- Một mẫu khác của P2 được capture nhưng mắc ở hàng đợi adapter.
- P2 mất kết nối trước khi mẫu mắc được xử lý.
- P2 Resume lần lượt bằng ID 8 mới và ID 9, trong hai ca độc lập.

Kết quả cần bàn giao không chỉ là “P2 kết nối được”. Phải chứng minh từng ca đều từ chối mẫu cũ, giữ điểm và chỉ nhận cử chỉ mới sau neutral.

### 9.2. Dấu vết mong đợi cho mỗi ca

| Mốc | P2 state | P2 pos | P2 actions | P2 score | Ý nghĩa |
| --- | --- | ---: | ---: | ---: | --- |
| Sau khởi tạo và neutral | ACTIVE | 0 | 0 | 4 | Sẵn sàng nhận cử chỉ mới |
| Nhấn và tick lần đầu | ACTIVE | 1 | 1 | 4 | Chỉ đếm input, chưa cấp điểm gameplay |
| Mất tay cầm | LOST | 1 | 1 | 4 | Held state bị xóa |
| Resume, gửi lại mẫu cũ | ACTIVE | 1 | 1 | 4 | STALE |
| Vẫn giữ hướng và nút sau Resume | ACTIVE | 1 | 1 | 4 | Chưa neutral nên chưa armed |
| Gửi neutral | ACTIVE | 1 | 1 | 4 | Armed, không phát action |
| Nhấn mới và tick | ACTIVE | 2 | 2 | 4 | Điều khiển P2 hoạt động lại |

P1 trong ca này luôn neutral, nên snapshot của P1 không đổi. Nếu cho P1 giữ hướng, vị trí P1 sẽ tiếp tục thay đổi theo chính intent đó; “không ảnh hưởng” khi ấy phải được so với một lần chạy đối chứng của P1, không phải đòi thế giới đứng yên.

### 9.3. Bốn quyết định thiết kế có giá trị kiểm chứng

1. **Giữ suất khi LOST:** khôi phục đường điều khiển không trở thành thao tác phá tiến trình. Đổi lại cần UI rõ người mất đang chiếm chỗ.
2. **Hai giai đoạn request/confirm:** ứng viên có thể đổi trong lúc panel mở. Đổi lại cần xử lý bảng cũ và hủy chọn.
3. **Generation tại cửa vào:** cùng ID số không hợp thức hóa dữ liệu cũ. Đổi lại adapter phải biết vòng đời ngay khi nhận.
4. **Neutral rồi cạnh mới:** tránh cử chỉ tiếp tục ngoài ý muốn. Đổi lại người dùng phải được hướng dẫn và có phương án thay thế phù hợp.

Không có quyết định nào chứng minh người nối lại là người ngồi trước. Đó là quyền lựa chọn cục bộ theo chính sách game, không phải xác thực con người.

### 9.4. Sản phẩm bàn giao và nhánh ngoại lệ

Sản phẩm hoàn chỉnh là chương trình ở mục 10 cùng dấu vết JSON của hai ca độc lập: Resume bằng ID 8 mới và bằng ID 9. Cả hai phải in “oldRejected: true”, “actions: 2”, “score: 4”, “p1Score: 2”; bảng ở mục 9.2 bổ sung vị trí và ranh giới neutral. Bộ kiểm tự chứa phải chạy hết, không chỉ kiểm việc kết nối thành công.

Nhánh ngoại lệ cũng thuộc hợp đồng nghiệm thu: ticket bị thay, ứng viên đã rút hoặc epoch đã đổi đều bị từ chối mà không sửa suất khác; xác nhận Leave hợp lệ mới giải phóng suất và trả archive 4 điểm. Khi Join lại, lượt mới bắt đầu ở 0 điểm, còn queue overflow phải làm mới binding và chờ neutral chứ không phát lại input. Chưa có UI hoặc adapter phần cứng trong sản phẩm này; mục 13 là kế hoạch xác minh các tầng đó riêng.

## 10. Ví dụ JavaScript tự chứa

Lưu toàn bộ khối dưới vào một tệp JavaScript của riêng bạn và chạy bằng Node.js có hỗ trợ trường riêng của lớp. Chương trình chỉ tạo object trong bộ nhớ, không đọc tay cầm, tệp lưu hoặc tài khoản.

Các phương thức `join`, `start`, `requestResume`, `confirmResume`, `requestLeave` và `confirmLeave` là lệnh được tầng UI/phiên tin cậy gọi sau ý định rõ ràng. Chúng không tự nhận một key code là sự đồng ý. `capture` được gọi ở cửa vào input trước khi trì hoãn; `enqueue` nhận lại object đã đóng dấu đó.

`award` cố ý tách khỏi `tick`. Ở game thật, nó chỉ nên được một giao dịch gameplay đã xác nhận gọi. Mô hình không có cây, collider, animation, đối tượng UI hoặc điểm thưởng tự động từ nút nhấn.

```javascript
"use strict";
const assert = require("node:assert/strict");
const MAX_QUEUE = 8, MAX_SCORE = 1_000_000, MAX_POS = 1_000_000;
const copy = x => JSON.parse(JSON.stringify(x));
let checks = 0;
function ok(value, label) { checks++; assert.ok(value, label); }
function same(a, b, label) { checks++; assert.deepEqual(a, b, label); }

class LocalSession {
  #serial = 0;
  #devices = new Map();
  #issued = new WeakSet();
  #slots;
  #phase = "LOBBY";
  #epoch = 1;
  constructor() {
    this.#slots = ["P1", "P2"].map(id => ({
      id, life: 0, state: "EMPTY", binding: null, pending: null,
      score: 0, pos: 0, actions: 0, heldX: 0, heldAction: false,
      armed: false, captured: 0, queued: 0, applied: 0, queue: []
    }));
  }
  #next() {
    if (this.#serial === Number.MAX_SAFE_INTEGER) throw Error("GENERATION_EXHAUSTED");
    return ++this.#serial;
  }
  #slot(id) { return this.#slots.find(s => s.id === id); }
  #live(h) {
    return !!h && this.#devices.get(h.id) === h;
  }
  #owner(h) {
    return this.#slots.find(s => s.binding?.handle === h);
  }
  #clear(s, rotate = false) {
    s.queue = []; s.heldX = 0; s.heldAction = false; s.armed = false;
    s.captured = 0; s.queued = 0; s.applied = 0;
    if (rotate && s.binding) s.binding = {
      handle: s.binding.handle, generation: this.#next()
    };
  }
  #bind(s, h) {
    s.binding = { handle: h, generation: this.#next() };
    s.state = "ACTIVE"; s.pending = null; this.#clear(s);
    for (const other of this.#slots) {
      if (other !== s && other.pending?.handle === h) other.pending = null;
    }
  }
  connect(id) {
    if (!Number.isSafeInteger(id) || id < 0) throw Error("BAD_DEVICE_ID");
    const current = this.#devices.get(id);
    if (current) return current; // duplicated notification, not a new lifetime
    if (this.#devices.size >= 8) return null;
    const handle = Object.freeze({ id, connection: this.#next() });
    this.#devices.set(id, handle);
    return handle;
  }
  disconnect(h) {
    if (!this.#live(h)) return false; // an old removal must not remove a new device
    this.#devices.delete(h.id);
    for (const s of this.#slots) {
      if (s.pending?.handle === h) s.pending = null;
      if (s.binding?.handle === h) {
        s.binding = null; s.pending = null; s.state = "LOST"; this.#clear(s);
      }
    }
    return true;
  }
  join(h) {
    if (this.#phase !== "LOBBY" || !this.#live(h) || this.#owner(h)) return null;
    const s = this.#slots.find(s => s.state === "EMPTY");
    if (!s) return null;
    s.life = this.#next(); s.score = 0; s.pos = 0; s.actions = 0;
    this.#bind(s, h);
    return s.id;
  }
  award(id, amount) {
    const s = this.#slot(id);
    if (!s || s.state === "EMPTY" ||
        !Number.isSafeInteger(amount) || amount < 0 ||
        s.score + amount > MAX_SCORE) return false;
    s.score += amount;
    return true;
  }
  start() {
    if (this.#phase !== "LOBBY" ||
        !this.#slots.some(s => s.state === "ACTIVE") ||
        this.#slots.some(s => s.state === "LOST")) return false;
    this.#phase = "RUNNING";
    for (const s of this.#slots) this.#clear(s, true);
    return true;
  }
  requestResume(id, h) {
    const s = this.#slot(id);
    if (!s || s.state !== "LOST" || !this.#live(h) || this.#owner(h)) return null;
    const t = Object.freeze({
      type: "RESUME", id, life: s.life, epoch: this.#epoch,
      handle: h, nonce: this.#next()
    });
    s.pending = t;
    return t;
  }
  confirmResume(t) {
    if (!t || t.type !== "RESUME") return false;
    const s = this.#slot(t.id);
    if (!s || s.pending !== t || s.state !== "LOST" ||
        s.life !== t.life || this.#epoch !== t.epoch ||
        !this.#live(t.handle) || this.#owner(t.handle)) return false;
    this.#bind(s, t.handle);
    return true;
  }
  requestLeave(id) {
    const s = this.#slot(id);
    if (!s || s.state === "EMPTY") return null;
    const t = Object.freeze({
      type: "LEAVE", id, life: s.life, epoch: this.#epoch,
      expectedState: s.state, nonce: this.#next()
    });
    s.pending = t;
    return t;
  }
  cancel(t) {
    const s = t && this.#slot(t.id);
    if (!s || s.pending !== t) return false;
    s.pending = null;
    return true;
  }
  confirmLeave(t) {
    if (!t || t.type !== "LEAVE") return null;
    const s = this.#slot(t.id);
    if (!s || s.pending !== t || s.state !== t.expectedState ||
        s.life !== t.life || t.epoch !== this.#epoch) return null;
    const archive = Object.freeze({ id: s.id, life: s.life, score: s.score });
    s.binding = null; s.pending = null; s.state = "EMPTY"; s.life = this.#next();
    s.score = 0; s.pos = 0; s.actions = 0; this.#clear(s);
    return archive; // caller may present it; this model does not persist it
  }
  backToLobby() {
    this.#phase = "LOBBY"; this.#epoch = this.#next();
    for (const s of this.#slots) { s.pending = null; this.#clear(s, true); }
  }
  capture(h, sample) {
    if (!sample || ![-1, 0, 1].includes(sample.x) ||
        typeof sample.action !== "boolean") throw Error("BAD_SAMPLE");
    if (this.#phase !== "RUNNING" || !this.#live(h)) return null;
    const s = this.#owner(h);
    if (!s || s.state !== "ACTIVE") return null;
    const p = Object.freeze({
      epoch: this.#epoch, id: s.id, life: s.life,
      handle: h, binding: s.binding.generation, seq: ++s.captured,
      x: sample.x, action: sample.action
    });
    this.#issued.add(p);
    return p; // stamp NOW, before putting the object in any deferred queue
  }
  #current(p, s) {
    return !!p && this.#issued.has(p) && this.#phase === "RUNNING" &&
      !!s && s.state === "ACTIVE" && this.#epoch === p.epoch &&
      s.life === p.life && s.binding?.handle === p.handle &&
      s.binding.generation === p.binding && this.#live(p.handle);
  }
  enqueue(p) {
    const s = p && this.#slot(p.id);
    if (!this.#current(p, s)) return "STALE";
    if (p.seq <= s.queued) return "DUPLICATE";
    if (p.seq !== s.queued + 1) {
      this.#clear(s, true);
      return "GAP";
    }
    if (s.queue.length === MAX_QUEUE) {
      this.#clear(s, true);
      return "OVERFLOW";
    }
    s.queue.push(p); s.queued = p.seq;
    return "QUEUED";
  }
  tick() {
    if (this.#phase !== "RUNNING") return;
    for (const s of this.#slots) {
      const batch = s.queue; s.queue = [];
      for (const p of batch) {
        if (!this.#current(p, s)) continue;
        if (p.seq !== s.applied + 1) { this.#clear(s, true); break; }
        s.applied = p.seq;
        if (!s.armed) {
          if (p.x === 0 && !p.action) s.armed = true;
          continue;
        }
        if (p.action && !s.heldAction) s.actions++;
        s.heldX = p.x; s.heldAction = p.action;
      }
      if (s.state === "ACTIVE" && s.armed) {
        s.pos = Math.max(-MAX_POS, Math.min(MAX_POS, s.pos + s.heldX));
      }
    }
  }
  snapshot() {
    return {
      phase: this.#phase, epoch: this.#epoch, devices: this.#devices.size,
      slots: this.#slots.map(s => ({
        id: s.id, life: s.life, state: s.state, score: s.score, pos: s.pos,
        actions: s.actions, armed: s.armed, heldX: s.heldX,
        heldAction: s.heldAction, queued: s.queue.length,
        pending: s.pending?.type ?? null,
        binding: s.binding ? {
          device: s.binding.handle.id, connection: s.binding.handle.connection,
          generation: s.binding.generation
        } : null
      }))
    };
  }
}
const state = (r, id) => r.snapshot().slots.find(s => s.id === id);
function send(r, h, x = 0, action = false) {
  const p = r.capture(h, { x, action });
  return r.enqueue(p);
}
function arm(r, h) { same(send(r, h), "QUEUED"); r.tick(); }
function fixture() {
  const r = new LocalSession(), a = r.connect(7), b = r.connect(8);
  same(r.join(a), "P1"); same(r.join(b), "P2");
  ok(r.award("P1", 2)); ok(r.award("P2", 4)); ok(r.start());
  arm(r, a); arm(r, b);
  return { r, a, b };
}
function reconnectScenario(newId) {
  const { r, a, b } = fixture();
  same(send(r, b, 1, true), "QUEUED"); r.tick();
  same(state(r, "P2").actions, 1);
  const old = r.capture(b, { x: 1, action: true }); // remains in adapter queue
  const p1 = state(r, "P1");
  ok(r.disconnect(b));
  same(state(r, "P2").state, "LOST");
  same(state(r, "P2").heldX, 0);
  same(state(r, "P2").heldAction, false);
  same(state(r, "P2").score, 4);
  same(r.enqueue(old), "STALE");
  const c = r.connect(newId);
  ok(c !== b);
  const t = r.requestResume("P2", c);
  ok(t); ok(r.confirmResume(t));
  same(r.enqueue(old), "STALE"); // same ID is still a different lifetime/binding
  same(send(r, c, 1, true), "QUEUED"); r.tick();
  same(state(r, "P2").actions, 1); // held button cannot auto-fire after reconnect
  same(state(r, "P2").pos, 1);
  arm(r, c);
  same(send(r, c, 1, true), "QUEUED"); r.tick();
  same(state(r, "P2").actions, 2);
  same(state(r, "P2").pos, 2);
  same(state(r, "P2").score, 4); // input edges do not award gameplay score here
  same(state(r, "P1"), p1);
  same(r.confirmResume(t), false);
  same(r.disconnect(b), false); // late old removal cannot disconnect c
  same(state(r, "P2").state, "ACTIVE");
  return { newId, oldRejected: true, actions: 2, score: 4, p1Score: 2 };
}
const demo = [reconnectScenario(8), reconnectScenario(9)];

// Voluntary departure is explicit; slot lifetime and score reset for a newcomer.
{
  const { r, b } = fixture();
  const old = r.capture(b, { x: 0, action: true });
  const cancel = r.requestLeave("P2"); ok(r.cancel(cancel));
  same(r.confirmLeave(cancel), null); same(state(r, "P2").state, "ACTIVE");
  const t = r.requestLeave("P2"), life = state(r, "P2").life;
  same(r.confirmLeave(t), { id: "P2", life, score: 4 });
  same(state(r, "P2").state, "EMPTY");
  same(r.capture(b, { x: 0, action: false }), null);
  same(r.join(b), null); // mid-round joining closed
  r.backToLobby(); same(r.join(b), "P2"); ok(r.start());
  same(state(r, "P2").score, 0); ok(state(r, "P2").life !== life);
  same(r.enqueue(old), "STALE");
}

// Stale resume panels, connection changes and device ownership are checked at commit.
{
  const { r, a, b } = fixture();
  ok(r.disconnect(b));
  const c = r.connect(9), d = r.connect(10);
  same(r.requestResume("P2", a), null);
  const t1 = r.requestResume("P2", c), t2 = r.requestResume("P2", d);
  same(r.confirmResume(t1), false);
  ok(r.disconnect(d)); same(r.confirmResume(t2), false);
  same(state(r, "P2").state, "LOST");
  const t3 = r.requestResume("P2", c); r.backToLobby();
  same(r.confirmResume(t3), false); same(r.start(), false);
  const t4 = r.requestResume("P2", c); ok(r.confirmResume(t4)); ok(r.start());
  same(r.confirmResume(copy(t4)), false);
}

// Overflow/gaps neutralize only the affected player and rotate the binding generation.
{
  const { r, a, b } = fixture();
  const p1 = state(r, "P1");
  let tail;
  for (let i = 0; i < MAX_QUEUE; i++) {
    tail = r.capture(b, { x: 1, action: true });
    same(r.enqueue(tail), "QUEUED");
  }
  const excess = r.capture(b, { x: 1, action: true });
  same(r.enqueue(excess), "OVERFLOW"); same(r.enqueue(tail), "STALE");
  r.tick(); same(state(r, "P2").actions, 0);
  same(state(r, "P2").queued, 0); same(state(r, "P2").armed, false);
  same(state(r, "P1"), p1);
  arm(r, b);
  r.capture(b, { x: 0, action: true }); // intentionally lost sample
  const afterGap = r.capture(b, { x: 0, action: false });
  same(r.enqueue(afterGap), "GAP");
  same(r.enqueue(afterGap), "STALE");
  arm(r, b);
  const p = r.capture(b, { x: 0, action: true });
  same(r.enqueue(p), "QUEUED"); same(r.enqueue(p), "DUPLICATE"); r.tick();
  same(state(r, "P2").actions, 1);
}

// The Join gesture cannot become an immediate gameplay action.
{
  const r = new LocalSession(), h = r.connect(7);
  same(r.start(), false); same(r.connect(7), h);
  same(r.join(h), "P1"); same(r.join(h), null); ok(r.start());
  same(send(r, h, 1, true), "QUEUED"); r.tick();
  same(state(r, "P1").actions, 0); same(state(r, "P1").pos, 0);
  arm(r, h); same(send(r, h, 1, true), "QUEUED"); r.tick();
  same(state(r, "P1").actions, 1); same(state(r, "P1").pos, 1);
  const before = r.snapshot();
  checks++; assert.throws(() => r.capture(h, { x: NaN, action: true }), /BAD_SAMPLE/);
  same(r.snapshot(), before);
  same(r.award("P1", -1), false); same(r.award("P1", MAX_SCORE + 1), false);
}

// 300 loss/rebind cycles: bounded connected-device/slot queues, preserved score and P1.
{
  const { r, a, b } = fixture();
  let h = b;
  const base = state(r, "P1");
  for (let i = 0; i < 300; i++) {
    const old = r.capture(h, { x: 1, action: true });
    ok(r.disconnect(h)); same(state(r, "P2").score, 4);
    h = r.connect(i % 2 ? 8 : 9);
    const t = r.requestResume("P2", h); ok(t); ok(r.confirmResume(t));
    same(r.enqueue(old), "STALE");
    same(send(r, h, 0, true), "QUEUED"); r.tick();
    same(state(r, "P2").actions, i);
    arm(r, h); same(send(r, h, 0, true), "QUEUED"); r.tick();
    same(state(r, "P2").actions, i + 1);
    same(state(r, "P2").score, 4); same(state(r, "P1"), base);
    same(r.snapshot().devices, 2); ok(state(r, "P2").queued <= MAX_QUEUE);
  }
}
console.log(JSON.stringify({ checks, demo }, null, 2));
```

Kết quả mẫu của chương trình:

```json
{
  "checks": 4350,
  "demo": [
    {
      "newId": 8,
      "oldRejected": true,
      "actions": 2,
      "score": 4,
      "p1Score": 2
    },
    {
      "newId": 9,
      "oldRejected": true,
      "actions": 2,
      "score": 4,
      "p1Score": 2
    }
  ]
}
```

`checks` đếm số lần gọi các hàm kiểm tra trong đúng chương trình này. Nó không phải số thiết bị đã thử, số trường hợp người dùng thật hoặc chứng nhận chất lượng. Một vòng lặp 300 lần trong bộ nhớ bắt lỗi khác với một lần rút/cắm thật; không dùng số lượng assertion để đánh tráo hai loại bằng chứng.

## 11. Đọc mã theo những bất biến quan trọng

### 11.1. Một kết nối không điều khiển hai suất

`#owner` tìm suất đã gán handle. Cả `join` và `confirmResume` đều từ chối một handle đang có chủ. Chọn P1 để phục hồi P2 không phải một shortcut hợp lệ.

Ví dụ chỉ hỗ trợ một thiết bị độc quyền mỗi suất. `#owner` quét hai phần tử nên đủ đơn giản để giải thích. Với nhiều suất hoặc nhiều nguồn đầu vào, có thể dùng bảng tuyến riêng, nhưng phải giữ bất biến ánh xạ hai chiều. Không để actor giữ thiết bị A trong khi router cho rằng A đã thuộc actor khác.

### 11.2. Hai kiểm tra khác nhau bảo vệ bảng xác nhận

`s.pending === t` bắt bảng đã bị thay hoặc hủy. `#live(t.handle)` và `#owner(t.handle)` bắt thế giới thay đổi sau khi bảng được tạo. Chỉ dùng một trong hai là thiếu:

- Ticket đúng nhưng thiết bị đã rút: không được bind.
- Thiết bị sống nhưng ticket thuộc panel cũ: không được bind.
- Suất cùng nhãn P2 nhưng người cũ đã rời: `life` không còn đúng.
- Mọi thứ trông hợp lệ nhưng game đã về lobby mới: `epoch` không còn đúng.

Các ticket chỉ dùng trong tiến trình hiện tại. Sao chép qua JSON làm mất object identity và bị từ chối; đây là chủ ý. Một save file chỉ nên lưu dữ liệu ngữ nghĩa cần tiếp tục, không lưu ticket UI hoặc native handle để dùng lại sau khởi động.

### 11.3. Xóa hàng đợi và vô hiệu hóa bản sao là hai việc

`#clear` xóa hàng đợi do controller sở hữu. Nó không thể xóa một object đang ở callback bên ngoài. Generation mới khiến những object còn sót bị STALE khi quay lại.

Bởi vậy cần cả hai:

- Xóa dữ liệu đang giữ để không phát lại trong tick tới.
- Kiểm dấu ở biên nhận và biên áp dụng để vô hiệu hóa dữ liệu có thể còn ở nơi khác.

Trong ca overflow, handle và epoch không đổi nhưng binding generation đổi. Đây là phép thử phân biệt vai trò binding với vai trò ID kết nối. Đừng xóa trường binding chỉ vì hai ca reconnect đầu tiên cũng được chặn bằng handle.

### 11.4. Điểm, bộ đếm action và vị trí có phạm vi khác nhau

- Điểm của P2 được giữ khi LOST, không tự biến đổi khi input mới tới.
- `actions` là bộ đếm chẩn đoán cạnh nhấn; không phải điểm nhiệm vụ.
- `pos` là phép dịch một chiều đơn giản theo tick; không mô phỏng engine.
- Suất bị rời có chủ đích trả một `archive` nhỏ rồi reset điểm trong suất.

`archive` là object trả về cho caller, không được controller lưu bền. Nếu yêu cầu thật là ghi kết quả cuối vòng, phải có giao dịch kết quả, chính sách retry và acknowledgment riêng. Cắm lại tay cầm không chứng minh bất kỳ dữ liệu nào đã lên đĩa.

### 11.5. Các giới hạn cố ý và miền chạy của ví dụ

Mỗi suất có tối đa tám mẫu chờ; có hai suất và tối đa tám kết nối hiện diện. Map xóa kết nối đã rời; nó không giữ lịch sử từng lần cắm. `WeakSet` đánh dấu object gói đã phát hành nhưng không giữ sống object khi ứng dụng không còn tham chiếu. Nếu adapter ngoài giữ vô hạn packet hoặc log, ứng dụng vẫn có thể rò bộ nhớ; giới hạn trong controller không chữa được nơi khác.

`#serial` là số tăng an toàn trong tiến trình, không phải thời gian, hash hoặc ID tài khoản. Chương trình từ chối cấp generation khi chạm giới hạn số nguyên an toàn. Các bộ đếm sample/action cũng giả định một phiên hữu hạn, chưa gần miền số nguyên không an toàn. Sản phẩm lâu chạy cần chính sách kết thúc/làm mới phiên an toàn trước khi bộ đếm cạn, không cuộn về 0 và vô tình làm sống lại ticket cũ.

Kết nối trùng `connect(id)` trong khi handle hiện tại còn sống được xem là notification lặp. Đó là một giả định của adapter mẫu. Nếu backend đã tạo vòng đời mới nhưng ứng dụng bỏ lỡ removal, cần đối soát và vô hiệu hóa route trước; không gọi `connect` rồi khẳng định đã phân biệt đúng hai vòng đời.

Việc tick xử lý P1 trước P2 không phải luật phân xử tranh chấp gameplay. Ở đây hai suất chỉ cập nhật dữ liệu riêng. Một game có hai người cùng nhặt một hạt giống cần thu intent rồi giải quyết giao dịch chung theo luật, không trao vật phẩm cho callback đến trước chỉ vì code đang lặp từ P1.

## 12. Tích hợp với engine mà không gán quá mức bảo đảm cho API

### 12.1. Unity Input System: tách mất thiết bị khỏi rời người chơi

Ở Input System 1.14, `PlayerInputManager` có cơ chế tham gia và API bật/tắt việc tham gia. Có thể dùng chúng để thực thi “chỉ Join ở lobby”, nhưng UI xác nhận và luật giữ suất của game vẫn phải do sản phẩm định nghĩa. Đừng để tự động Join tạo thêm player khi cùng thiết bị đang được dùng để phục hồi một suất LOST. [Unity: PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInputManager.html)

Với `PlayerInput`, kiểm đúng `notificationBehavior` trước khi dựa vào `onDeviceLost`/`onDeviceRegained`. Không đăng ký lặp callback mỗi lần panel hiện lên mà quên hủy theo vòng đời component. Notification mất thiết bị nên đi vào state machine của phiên, không trực tiếp xóa actor hoặc coi là người chơi tự rời. [Unity: PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html)

`InputUser` phân biệt thiết bị ghép và thiết bị đã mất trong cơ chế pairing. Dùng dữ liệu đó như thông tin của backend để đối soát, không thay thế `life` hay `score` của suất. Một control scheme có nhiều thiết bị cũng đòi sản phẩm quyết định mất thành phần nào còn đủ khả năng chơi. [Unity: InputUser](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.Users.InputUser.html)

Các lớp này không được gọi từ chương trình Node. Bài không cung cấp một adapter C# đã compile; đây là các điểm cần kiểm tra khi chuyển mô hình sang dự án có phiên bản cụ thể.

### 12.2. Godot: sự kiện kết nối và input toàn cục giải quyết hai bài toán

Godot 4.5 có signal `joy_connection_changed` để báo thay đổi kết nối. Các phương thức của singleton `Input` phản ánh trạng thái input toàn cục; việc UI đánh dấu một event đã xử lý không tự biến các phép đọc đó thành trạng thái riêng của P1/P2. Vì vậy actor không nên cùng đọc một action tổng rồi mặc định nó thuộc mình. [Godot: Input](https://docs.godotengine.org/en/4.5/classes/class_input.html)

`InputEvent` có trường thiết bị và có trường hợp ID đặc biệt, kể cả giá trị âm cho một số input giả lập. Adapter phải phân loại loại event và backend trước khi chuyển thành handle chuẩn hóa. Miền ID không âm của mô hình là miền **sau chuẩn hóa**, không phải tuyên bố rằng mọi `InputEvent.device` của Godot không âm. [Godot: InputEvent](https://docs.godotengine.org/en/4.5/classes/class_inputevent.html)

Tách nhánh xử lý kết nối, nhánh xử lý input và nhánh xác nhận UI, nhưng cho chúng đi qua một chủ sở hữu dữ liệu phiên. Nếu ba nhánh tự ghi `playerIndex` riêng, bài toán đồng bộ vẫn chưa được giải quyết.

### 12.3. SDL: tuân thủ kiểu ID của backend, vẫn giữ binding của ứng dụng

Trong SDL3, instance ID của joystick có hợp đồng riêng về vòng đời. Không áp nguyên xi ca “ID 8 tái sử dụng” như mô tả SDL. Với SDL, một phép thử nối lại bình thường nên mong ID mới; phép thử ID cũ của mô hình giúp kiểm tra một adapter khác hoặc một lớp chuẩn hóa cố ý tái dùng chỉ số. Binding generation vẫn cần khi đổi context hoặc chặn packet cùng kết nối sau overflow. [SDL3: SDL_JoystickID](https://wiki.libsdl.org/SDL3/SDL_JoystickID)

Không cần nhận dạng tự động một con người để thực thi “mỗi suất có đúng một route còn hiệu lực”. Nếu cần lưu profile, tách tác vụ đó khỏi suy đoán dựa trên đường dẫn hay tên tay cầm.

## 13. Kế hoạch kiểm thử từ mô hình tới tay cầm thật

### 13.1. Bộ kiểm tra mô hình bắt được gì?

| Nhóm | Tác động tạo ra | Bất biến cần kiểm |
| --- | --- | --- |
| Join trùng | Gọi Join hai lần bằng cùng handle | Chỉ một suất có chủ; không reset điểm |
| Mất khi giữ | `x = 1`, action đang down, rồi disconnect | Held state trung tính; không bước tiếp ở P2 |
| Cùng ID số | ID 8 cũ mất, ID 8 mới xuất hiện | Mẫu cũ STALE; không tự nhận held press |
| ID thay thế | ID 8 mất, chọn ID 9 | Điểm và suất P2 giữ; P1 không đổi |
| Panel cũ | Mở Resume A rồi Resume B | Confirm A bị từ chối |
| Rút ứng viên | Rút thiết bị sau request, trước confirm | Suất vẫn LOST, không bind handle chết |
| Rời/hủy | Hủy Leave rồi thử confirm ticket cũ | Không giải phóng suất |
| Rời thật | Confirm Leave hiện tại | Archive lượt cũ; suất EMPTY; người mới điểm 0 |
| Overflow | Chín mẫu trước một tick | Chỉ suất gây overflow neutral/rearm |
| Gap | Bỏ qua một seq | Không đoán cử chỉ thiếu; binding được làm mới |
| Chuyển màn | Back-to-lobby khi còn panel/input | Epoch cũ bị từ chối |
| Lặp dài | 300 vòng loss/resume | Số kết nối hiện diện và queue không tăng vô hạn |

Hai thao tác tick có thể làm thay đổi vị trí dù không có event mới vì `heldX` được giữ. Đó là lý do test phải công bố rõ đã tick bao nhiêu lần. Với intent theo thời gian, đơn vị và vị trí tick luôn là một phần dữ kiện.

### 13.2. Kiểm thử adapter trong engine

Sau khi viết adapter, thêm ít nhất:

1. Cắm hai tay cầm cùng mẫu, gán riêng P1/P2.
2. Mở menu phục hồi chỉ bằng bàn phím hoặc một đường điều khiển thay thế phù hợp.
3. Rút P2 lúc giữ một nút và một hướng; kiểm tra input, motor, animation và UI riêng.
4. Nối lại bằng cùng thiết bị vật lý, rồi lặp lại bằng một thiết bị khác.
5. Rút ứng viên trong lúc hộp thoại xác nhận còn mở.
6. Chuyển scene hoặc về lobby trước khi một callback bị trì hoãn hoàn thành.
7. Mất focus, suspend/resume của nền tảng và tình huống backend báo lại nhiều thay đổi.
8. Kiểm tra ký hiệu thiết bị, nhãn suất và hướng dẫn neutral với cỡ chữ người dùng chọn.
9. Kiểm tra việc chặn gameplay input nhưng vẫn có cách điều hướng menu phục hồi.
10. Xác nhận không có callback bị đăng ký nhân đôi sau nhiều lần mở/đóng scene.

Ghi phiên bản engine, package input, hệ điều hành, loại kết nối và thứ tự thao tác quan sát được. Không cần thu thông tin nhận dạng phần cứng nhạy cảm khi một nhãn thử nghiệm nội bộ là đủ.

Các bước này là **kế hoạch chưa thực hiện trong bài**, không phải báo cáo thiết bị đã thử. Thử nghiệm tự động của Node chỉ xác nhận mô hình đã công bố.

### 13.3. Bằng chứng UI và khả năng dùng được

Một panel có state đúng chưa chắc dễ dùng. Nhãn “P2 đang chờ tay cầm” phải đi cùng mô tả còn giữ điểm hay không; nút “Rời phiên” phải nói rõ sẽ giải phóng suất. Không chỉ đổi màu nhân vật. Không yêu cầu giữ một nút nhiều giây nếu game đã hỗ trợ cách thao tác thay thế mà panel lại bỏ qua.

Cần thử thực tế để biết người chơi có chọn đúng suất, hiểu hướng dẫn thả nút, biết đường hủy và không vô tình xác nhận rời. Không suy ra khả năng tiếp cận hoặc sự đồng ý từ một số boolean của test harness.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa và phép thử |
| --- | --- | --- |
| Rút P2 làm xe tiếp tục chạy | Motor còn dùng vector cuối | Trung hòa intent và xử lý thân vật lý theo chính sách; tick thêm khi LOST |
| P2 trở lại có 0 điểm | Tạo người chơi mới cho mọi reconnect | Giữ suất/life khi LOST; so điểm 4 trước/sau |
| Thiết bị mới tự chiếm P2 | Lẫn Join với Resume | Đóng Join khi đang chơi; Resume phải chỉ rõ suất và xác nhận |
| Lệnh cũ hoạt động sau reconnect | Đóng dấu generation lúc dequeue | Capture trước hàng đợi; giữ packet cũ rồi thử lại sau rebind |
| Cùng ID mới qua kiểm tra | Chỉ so ID nguyên | Kiểm handle vòng đời và binding; test cùng số 8 |
| P1 bị dừng do P2 mất | Xóa input toàn cục | Queue/held state theo suất; so snapshot hoặc đối chứng P1 |
| Xác nhận panel cũ gán nhầm | Chỉ kiểm ứng viên lúc mở bảng | Ticket hiện hành + kiểm lại khi commit |
| Rút ứng viên rồi vẫn ACTIVE | Confirm không kiểm kết nối sống | Kiểm handle hiện tại; từ chối không sửa suất khi đã mất |
| Nhân vật mới nhận điểm người cũ | Slot label được dùng như lượt sở hữu | Tăng life sau Leave/rejoin, reset trường của lượt mới |
| Cắm lại tự phát một action | Held press được tính như cạnh mới | Neutral-rearm; gửi nonneutral trước neutral phải không có action |
| Queue đầy làm replay một chuỗi nửa vời | Chỉ bỏ mẫu cũ nhất | Chính sách hủy/rearm có generation; sửa nguyên nhân backend bị chậm |
| Callback cũ xóa thiết bị mới | `delete(id)` vô điều kiện | Removal mang handle cũ; chỉ xóa khi còn đúng vòng đời |
| Sự kiện UI vẫn điều khiển nhân vật | Trộn UI focus với global polling | Định tuyến input theo context; kiểm menu và gameplay riêng |
| Test Node được gọi là đã thử tay cầm | Lẫn mô hình với tích hợp | Tách báo cáo model/engine/device/UI/human bằng chứng |

Không “sửa” lỗi bằng cách bỏ mọi input sau reconnect trong một số frame tùy ý rồi tự armed. Thời gian trôi không chứng minh người chơi đã thả nút, và tốc độ frame khác nhau làm hành vi khó giải thích.

## Bài thực hành

Các bài độc lập. Khi dùng code, khởi tạo `fixture()` mới cho mỗi bài trừ khi đề nói tiếp tục cùng đối tượng. Không cộng điểm hoặc tick từ bài khác.

### Bài 1. Lập bảng mất tay cầm khi đang giữ

Dùng fixture: P1 ID 7, 2 điểm; P2 ID 8, 4 điểm; đã neutral. Gửi P2 `(x=1, action=true)` và tick một lần. Capture một mẫu giống vậy nhưng chưa enqueue. Disconnect ID 8. Tick thêm ba lần. Kết nối handle mới cũng có ID 8, request/confirm Resume. Gửi `(1,true)` và tick, sau đó neutral/tick, rồi `(1,true)`/tick.

Nộp bảng P2 ở năm mốc: trước mất, sau ba tick LOST, sau nonneutral đầu, sau neutral, sau nhấn mới. Có `pos`, `actions`, `score` và `armed`; kèm kết quả enqueue packet cũ sau Resume. Cho biết trường nào của P1 được phép thay đổi trong fixture này.

### Bài 2. Hủy và thay thế bảng Resume

Fixture mới. Disconnect P2. Kết nối C = ID 9 và D = ID 10. Tạo T1 cho C, sau đó T2 cho D. Xác nhận T1. Rút D rồi xác nhận T2. Tạo T3 cho C, gọi `backToLobby`, rồi xác nhận T3.

Nộp kết quả ba lần xác nhận, trạng thái/điểm của P2 và việc `start()` có thành công lúc này không. Sau đó mô tả chuỗi ngắn nhất để P2 nối lại bằng C, bắt đầu chơi và phát một action mới có chủ đích. C không bị rút trong cả bài.

### Bài 3. Rời có chủ đích rồi nhận người mới

Fixture mới. Capture packet P2 `(0,true)` nhưng chưa enqueue. Tạo Leave T1 rồi hủy. Thử confirm T1. Tạo Leave T2 rồi confirm. Ghi archive nhận được. Gọi `backToLobby`, Join lại bằng handle ID 8 vẫn còn cắm và Start.

Nộp so sánh `life`, `score`, `actions` của lượt P2 mới với lượt cũ; thử enqueue packet trước Leave. Giải thích vì sao đây không phải cùng chính sách với mất pin. `backToLobby` có buộc P1 quan sát neutral lại không?

### Bài 4. Queue overflow và mẫu bị thiếu

Fixture mới. Capture/enqueue tám mẫu P2 `(1,true)` liên tiếp nhưng chưa tick. Capture/enqueue mẫu thứ chín. Chụp snapshot, rồi tick. Sau đó gửi neutral/tick, capture một mẫu `(0,true)` nhưng cố ý bỏ, rồi capture/enqueue `(0,false)`.

Nộp kết quả mẫu thứ chín, số queue và `actions` sau tick; kết quả mẫu sau chỗ trống; generation có đổi không; P1 có bị neutral lại không? Nêu một kiểm thử phân biệt binding generation với connection handle.

### Bài 5. Xác nhận rời sau một thay đổi vòng đời

Fixture mới. Tạo Leave L cho P2 khi ACTIVE, nhưng rút tay cầm P2 trước khi xác nhận L. Thử confirm L. Sau đó tạo Leave M từ trạng thái hiện tại và confirm M.

Nộp trạng thái và điểm của P2 sau lần confirm L, archive sau M, số thiết bị hiện diện và trạng thái của P1. Đường UI nào cần tồn tại để người mất tay cầm vẫn có thể yêu cầu M? Đừng tự giả định nút trên tay cầm đã mất vẫn dùng được.

### Bài 6. Chuyển một phần mô hình thành kế hoạch engine

Không viết một adapter được quảng cáo là đã kiểm chứng. Chọn Unity Input System hoặc Godot và nộp:

- Ánh xạ ba loại sự kiện: thiết bị mất, yêu cầu người dùng rời, yêu cầu nối lại.
- Nơi duy nhất giữ suất/điểm và nơi đóng dấu input trước hàng đợi.
- Ít nhất sáu ca tích hợp, trong đó có hai tay cầm cùng mẫu, rút khi giữ, panel cũ và chuyển scene.
- Phân biệt ca ID reuse tổng quát với hợp đồng ID của backend được chọn.
- Tiêu chí nghiệm thu riêng cho logic, UI, thiết bị và người chơi thật.
- Cách xử lý nếu adapter không thể xác định chắc vòng đời của một notification muộn.

Không truy cập tài khoản thật, không lưu serial tay cầm để nhận dạng con người và không gọi số assertion trong bài là bằng chứng kiểm thử phần cứng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở sau khi đã lập kết quả và giải thích của mình</summary>

### Bài 1

| Mốc | pos | actions | score | armed |
| --- | ---: | ---: | ---: | --- |
| Sau nhấn trước mất | 1 | 1 | 4 | true |
| Sau ba tick LOST | 1 | 1 | 4 | false |
| Sau nonneutral đầu khi Resume | 1 | 1 | 4 | false |
| Sau neutral | 1 | 1 | 4 | true |
| Sau nhấn mới | 2 | 2 | 4 | true |

Packet trước mất trả `STALE`. Handle mới không phải handle cũ dù cùng số 8. P1 neutral nên không có trường nào trong snapshot suất của P1 đổi; riêng tổng số thiết bị và các trường toàn phiên không phải trường của suất P1. Điểm không đổi vì bài không gọi `award` thêm.

Ba tick LOST không phát bù khi Resume. Mô hình không có đồng hồ delta-time hoặc hàng đợi chuyển động để bù; mỗi tick chỉ áp intent hiện tại của ACTIVE đã armed.

### Bài 2

Cả ba lần xác nhận đều `false`:

- T1 đã bị T2 thay, nên không còn là `pending`.
- Rút D làm ứng viên không sống và xóa ticket liên quan.
- `backToLobby` đổi epoch và hủy panel T3.

P2 còn LOST, điểm 4; `start()` trả `false` vì vẫn có suất LOST. Tạo ticket Resume mới cho C, confirm ticket đó, rồi Start. Gửi neutral/tick rồi gửi `(0,true)`/tick để có một action. Start có rào chắn riêng nên neutral gửi trước Start không thay neutral cần sau Start.

### Bài 3

Confirm T1 đã hủy trả `null`, không rời. Confirm T2 trả `{id:"P2", life:<life cũ>, score:4}`. Suất chuyển EMPTY, các trường lượt được reset. Join tại lobby tạo life mới và điểm/actions bằng 0. Packet trước Leave trả `STALE`.

Mất pin giữ người tham gia và điểm; Leave đã xác nhận chấm dứt lượt tham gia. Dùng cùng thiết bị không làm điểm của người cũ thuộc người mới. P1 giữ điểm 2 nhưng `backToLobby` rồi Start là chuyển ngữ cảnh chung, do đó P1 cũng cần neutral lại. Đây không phải tác động phụ của loss P2.

### Bài 4

Mẫu thứ chín trả `OVERFLOW`; queue P2 thành 0, armed false, held trung tính, generation binding mới. Tick kế tiếp không phát tám action hoặc di chuyển theo chúng; `actions` vẫn 0. P1 không đổi.

Sau neutral mới, bỏ một mẫu rồi gửi mẫu kế tiếp tạo `GAP`; binding lại được làm mới và cần neutral. Không lấy mẫu thứ hai làm bằng chứng rằng mẫu đã mất là release.

Để phân biệt binding với handle, giữ một packet từ trước overflow, rồi gửi lại sau overflow trong cùng epoch và cùng handle còn cắm: phải `STALE`. Nếu chỉ kiểm connection, lỗi này không bị bắt.

### Bài 5

Sau disconnect, L bị vô hiệu hóa vì pending đã xóa và trạng thái nguồn đổi. Confirm L trả `null`; P2 LOST vẫn có 4 điểm. M là ticket mới từ LOST nên confirm M giải phóng suất và trả archive 4 điểm. Kết nối P2 đã bị xóa, nên chỉ còn một thiết bị hiện diện; P1 ACTIVE và giữ điểm 2.

Menu chung, bàn phím hoặc phương án điều khiển thay thế được thiết kế phải mở được cùng giao dịch Leave/Resume. Không dùng đường UI riêng ghi thẳng vào điểm hoặc bỏ qua lifetime check. Nếu sản phẩm cho phép P1 xử lý suất P2, phải làm quyền điều khiển menu đó rõ ràng thay vì âm thầm coi P1 là chủ tài khoản.

### Bài 6

Một đáp án đạt có thể dùng signal kết nối của Godot đưa vào router phiên; request Leave đến từ UI xác nhận riêng; Resume đến từ lựa chọn suất/thiết bị. Tầng phiên giữ state; adapter chuẩn hóa và capture dấu trước bất kỳ buffer ứng dụng nào. Không để actor tự đọc action tổng rồi cấp quyền theo số thứ tự mảng.

Một đáp án khác dùng Unity phải nêu rõ notification mode phù hợp và ngăn auto-Join xung đột với Resume. Cả hai đều cần kiểm thực thiết bị/scene/panel, không chỉ mô tả API.

Khi không chắc vòng đời notification, tạm vô hiệu hóa route bị ảnh hưởng, giữ tiến trình, đối soát các thiết bị sống theo backend và yêu cầu lựa chọn rõ ràng nếu cần. Không đóng dấu generation hiện tại lên dữ liệu chưa rõ nguồn rồi coi là đã an toàn.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng quan hệ nhân quả hoặc một phản ví dụ, không chỉ lặp lại tên trường.

1. Tại sao mất một thiết bị không nên tự biến thành người chơi rời phiên?
2. Một ID thiết bị không bị tái sử dụng trong tiến trình có làm binding generation thừa không?
3. Vì sao đóng dấu khi dequeue có thể làm mất tác dụng của một generation check?
4. ACTIVE nhưng chưa armed có hợp lệ không? Người chơi cần thấy hướng dẫn gì?
5. Ticket còn đúng object nhưng ứng viên đã rút phải được xử lý thế nào?
6. Tại sao điểm trong fixture không tăng khi `actions` tăng?
7. Một ca reconnect dùng ID mới có đủ bắt lỗi cùng ID số không?
8. Vì sao kiểm 300 vòng trong bộ nhớ không chứng minh panel dễ dùng hoặc backend không bỏ event?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Loss chỉ là thiếu đường input. Lựa chọn giữ suất, điểm, actor hoặc timeout thuộc luật sản phẩm; rời có chủ đích cần một quyết định riêng và hậu quả được thông báo.
2. Không. Cùng kết nối vẫn có thể qua đổi context, reassign hoặc neutral-rearm sau overflow. Binding chặn packet cũ trong những ranh giới ID kết nối không đổi.
3. Vì sự kiện cũ sẽ bị gắn dấu mới dựa trên route hiện tại. Kiểm tra khi đó xác nhận chính dấu vừa tạo, không kiểm nguồn của sự kiện lúc phát sinh.
4. Hợp lệ. Đó là bước tránh held press tiếp tục ngoài ý muốn. Cần nhãn đúng suất, chỉ dẫn trung tính/nhấn lại và cách thao tác thay thế phù hợp.
5. Từ chối không sửa người chơi khác, giữ suất LOST hoặc trạng thái hiện tại, cập nhật UI và cho phép chọn lại. Không bind một native handle đã chết.
6. `actions` chỉ đo cạnh input hợp lệ. Điểm do gameplay xác nhận qua `award`; tách hai tầng ngăn cử chỉ thuần túy trở thành phần thưởng.
7. Chưa đủ. So mỗi ID số có thể vượt qua ca ID mới nhưng thất bại khi một lớp tái sử dụng chỉ số cũ. Cũng cần ca cùng handle/epoch mà binding đổi.
8. Mô hình tự cung cấp thứ tự, dữ liệu chuẩn hóa và callback đã biết. Nó không đo driver, native queue, focus, font, tác vụ nạp scene hoặc sự hiểu của con người.

</details>

## Checklist nghiệm thu

- [ ] Join, Resume và Leave là ba ý định khác nhau, có cửa mở/đóng rõ ràng.
- [ ] LOST giữ đúng dữ liệu của suất nhưng trung hòa input ngay.
- [ ] Mỗi route input có chủ sở hữu duy nhất theo schema được hỗ trợ.
- [ ] Cùng ID số mới và một thiết bị thay thế đều có ca kiểm riêng.
- [ ] Binding generation được gắn trước hàng đợi trì hoãn đầu tiên.
- [ ] Ticket được kiểm lại cả lifetime lẫn trạng thái ứng viên khi xác nhận.
- [ ] Mẫu held sau Join/Resume không phát action trước neutral hợp lệ.
- [ ] Loss/overflow của P2 không xóa dữ liệu hoặc đổi binding P1.
- [ ] Leave đã xác nhận và người mới dùng cùng tay cầm không kế thừa điểm ngoài ý muốn.
- [ ] Chuyển scene/lobby, callback muộn và hủy panel có phép thử.
- [ ] UI có nhãn suất, đường hủy và phương án phục hồi không phụ thuộc thiết bị đã mất.
- [ ] Báo cáo tách model, engine, phần cứng, UI và người chơi thật; chưa thử không được ghi là đã đạt.

## Tài liệu tham khảo

Các liên kết dưới đây đã được đối chiếu khi biên soạn. Hành vi API phải khớp package/engine của dự án; không suy rằng mọi phiên bản có cùng hợp đồng. Thuật toán ticket, chính sách hai suất, queue tám mẫu, neutral barrier và toàn bộ số liệu vườn cây là ví dụ tự xây dựng của bài, không phải ví dụ hoặc bảo đảm từ nhà cung cấp.

1. [Unity Input System 1.14: PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html) — đối chiếu notification mất/lấy lại thiết bị và điều kiện notification mode.
2. [Unity Input System 1.14: PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInputManager.html) — đối chiếu cửa tham gia và quản lý player ở tầng package.
3. [Unity Input System 1.14: InputUser](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.Users.InputUser.html) — đối chiếu pairing và danh sách thiết bị mất, không xem đó là định danh con người.
4. [Godot 4.5: Input](https://docs.godotengine.org/en/4.5/classes/class_input.html) — đối chiếu signal kết nối và lưu ý về trạng thái input toàn cục.
5. [Godot 4.5: InputEvent](https://docs.godotengine.org/en/4.5/classes/class_inputevent.html) — đối chiếu trường thiết bị, các giá trị đặc biệt và phân loại event.
6. [SDL3: SDL_JoystickID](https://wiki.libsdl.org/SDL3/SDL_JoystickID) — đối chiếu vòng đời instance ID; không gán giả định tái sử dụng ID của adapter mẫu cho SDL3.
