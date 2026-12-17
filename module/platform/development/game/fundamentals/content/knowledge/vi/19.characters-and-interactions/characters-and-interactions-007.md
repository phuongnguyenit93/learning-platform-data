# Xử lý chết, hồi sinh và đặt lại trạng thái

> **Trọng tâm bài học:** Thiết kế vòng đời ngừng hoạt động, khôi phục checkpoint và mở lại lượt chơi như một hợp đồng trạng thái có thể kiểm chứng. **Nguyên tắc cốt lõi:** Chỉ bộ điều phối có thẩm quyền kết thúc hoặc khôi phục lượt; dữ liệu, danh tính tác vụ, input và trình bày phải cùng tuân theo ranh giới đó để không mang trạng thái cũ sang đời mới.

## Mục tiêu học tập

- Phân biệt ngừng hoạt động, tái tạo thực thể, tải lại checkpoint và bắt đầu màn mới.
- Thiết kế máy trạng thái vòng đời có lối thoát khi dữ liệu hoặc vị trí khởi động không hợp lệ.
- Chỉ ra hệ thống nào giữ, khôi phục hoặc xóa từng nhóm trạng thái.
- Chấp nhận một yêu cầu ngừng hoạt động đúng một lần trong một đời thực thể.
- Vô hiệu hóa callback cũ bằng danh tính phiên cảnh, đời thực thể và lần thao tác.
- Viết kiểm thử tái lập cho lỗi biên, không chỉ kiểm tra robot đã xuất hiện lại.

## 1. Bối cảnh và phạm vi vòng đời

Trong trò chơi, “chết” và “hồi sinh” thường là tên quy ước của hai thay đổi trạng thái: một thực thể ngừng tham gia lượt hiện tại, rồi được đưa về một trạng thái chơi hợp lệ. Bài này chỉ dùng các nhãn đó theo nghĩa dữ liệu trò chơi. Ví dụ xuyên suốt là robot chăm vườn hết pin, tạm ngừng hoạt động rồi khởi động lại ở trạm sạc. Không mô phỏng thương tích hay bất kỳ tình huống ngoài đời nào.

Điều khó không nằm ở câu lệnh `battery = 100`. Điều khó là bảo đảm vận tốc cũ không kéo robot khỏi trạm, âm thanh cũ không phát tiếp, nút đang giữ không tự kích hoạt thao tác mới, túi hạt và hạt trên bản đồ không bị nhân đôi, và một kết quả tải đến muộn không sửa nhầm lượt chơi tiếp theo.

Kiến thức đầu vào gồm biến, hàm, đối tượng, tập hợp, vòng cập nhật và hiểu biết cơ bản về transform. Ví dụ thực thi dùng JavaScript thuần, không phụ thuộc engine. Có thể chạy bằng Node.js hiện đại có `Object.hasOwn`. “Tick” trong bài là số nguyên bước mô phỏng; nó không đồng nghĩa với khung hình dựng hay mili giây.

Một nguyên tắc nền tảng: **khôi phục trạng thái là thay đổi có điều phối giữa nhiều hệ thống, không phải tập hợp các lệnh reset do từng hiệu ứng tự gọi**. Bộ điều phối vòng đời quyết định khi nào lượt cũ kết thúc và khi nào lượt mới được phép nhận điều khiển. Hình ảnh và âm thanh phản ánh quyết định đó.

## 2. Bốn thao tác thường bị gọi chung là hồi sinh

### 2.1. Ngừng hoạt động không phải là xóa đối tượng

Khi robot hết pin, bộ điều phối có thể khóa điều khiển và chuyển sang `OFFLINE` trong cùng tick. Mô hình robot vẫn tồn tại để hiển thị thông báo hoặc hiệu ứng tắt máy. Xóa node ngay trong callback va chạm không phải điều kiện bắt buộc, cũng không thay thế việc vô hiệu hóa hành vi.

Ngược lại, chỉ ẩn sprite không đủ để kết thúc lượt. Collider, tác vụ đang chờ, bộ phát âm thanh, mục tiêu camera và trình xử lý input có thể tiếp tục chạy. Trong một dự án dùng pooling, đối tượng còn được giữ lại cố ý, nên đặt lại trạng thái phải là một hợp đồng tường minh.

### 2.2. Tái tạo thực thể không đồng nghĩa khôi phục thế giới

Tạo một robot mới ở vị trí cũ có thể sửa một số biến cục bộ nhưng không sửa được:

- Hạt đã nhặt bị xóa khỏi thế giới nhưng túi đồ lại về trước lúc nhặt.
- Cổng vườn có trạng thái khác snapshot mà checkpoint yêu cầu.
- Đối tượng tương tác vẫn giữ tham chiếu đến robot cũ.
- Một tác vụ tải cảnh cũ trả về rồi thay thế cảnh vừa tạo.

Tái tạo thực thể là một lựa chọn triển khai. Checkpoint là một lựa chọn về dữ liệu. Hai việc có thể đi cùng nhau, nhưng không được coi là một.

### 2.3. Khôi phục checkpoint là một chính sách tiến độ

Checkpoint xác định điểm xuất hiện lại và tập dữ liệu nào quay về trạng thái đã ghi nhận. Có trò chơi giữ nguyên thế giới và chỉ đặt lại nhân vật; có trò chơi quay toàn bộ lượt về checkpoint. Cả hai đều có thể hợp lý nếu người chơi được giải thích rõ và dữ liệu được xử lý nhất quán.

Bài này chọn chính sách thứ hai cho tài nguyên trong lượt: **túi hạt và hạt rời trong khu vườn được khôi phục cùng snapshot**. Huy hiệu hướng dẫn đã hoàn thành là tiến độ lâu dài và không quay lui. Đây là quy tắc của ví dụ, không phải chuẩn bắt buộc của mọi trò chơi.

### 2.4. Bắt đầu màn mới có phạm vi lớn hơn

Bắt đầu màn mới có thể thay mã nội dung, seed sinh cảnh, hệ thống nhiệm vụ và chủ sở hữu tài nguyên. Nó cần danh tính phiên cảnh mới, không chỉ đặt lại số đời robot về 1. Callback của phiên cảnh trước không được hợp lệ trở lại vì các con số vô tình trùng nhau.

| Thao tác | Điều giữ lại điển hình | Điều phải xác định riêng |
|---|---|---|
| Ngừng hoạt động | Cảnh và giao diện phục hồi | Quyền điều khiển, hành động và tín hiệu cũ |
| Khởi động lại robot | Tiến độ theo chính sách của màn | Vị trí, pin, vận tốc, trạng thái tạm |
| Khôi phục checkpoint | Dữ liệu lâu dài không thuộc lượt | Snapshot thế giới và kho trong lượt |
| Bắt đầu màn mới | Hồ sơ người chơi đã xác nhận | Phiên cảnh, tải tài nguyên, chủ sở hữu mới |

Đừng để tên nút quyết định ngầm chính sách. Một nút ghi “Thử lại” nên tương ứng với một hành động đã được mô tả rõ trong thiết kế và dữ liệu.

## 3. Máy trạng thái và điểm chấp nhận đúng một lần

### 3.1. Trạng thái chơi và trạng thái trình bày là hai lớp

Máy vòng đời của ví dụ có sáu trạng thái:

| Trạng thái | Có nhận lệnh chơi? | Ý nghĩa |
|---|---|---|
| `ACTIVE` | Chỉ sau khi input được nạp lại đúng quy tắc | Robot đang tham gia lượt |
| `OFFLINE` | Không | Lượt cũ đã khóa, đang chờ điều kiện thử lại |
| `RESTORING` | Không | Có đúng một kế hoạch phục hồi đang chờ xác nhận |
| `BOOTING` | Không | Dữ liệu đã áp dụng, chờ ranh giới mở lại lượt |
| `BLOCKED` | Không | Không có điểm khởi động hợp lệ hoặc cần xử lý lỗi |
| `CLOSED` | Không | Phiên cảnh đã đóng, không tự quay lại hoạt động |

Một animation có thể đang chạy ở `OFFLINE` hoặc `BOOTING`, nhưng tên clip không được là trạng thái có thẩm quyền. Không đợi vô thời hạn một tín hiệu “animation kết thúc” để mở nút Thử lại. Animation có thể bị bỏ qua, bị tắt bởi tùy chọn giảm chuyển động, hoặc không tồn tại trong một bản tài nguyên dự phòng.

```mermaid
flowchart TD
    A["ACTIVE: nhận mô phỏng hợp lệ"] --> B{"Yêu cầu đúng đời và còn ACTIVE?"}
    B -->|"Không"| C["Bỏ qua trùng hoặc callback cũ"]
    B -->|"Có"| D["Đổi đời trước; khóa input; dọn trạng thái tạm"]
    D --> E["OFFLINE: chờ tick tối thiểu"]
    E --> F{"Có snapshot và điểm đặt hợp lệ?"}
    F -->|"Không"| G["BLOCKED: hiện lỗi và lựa chọn khôi phục"]
    G -->|"Điều kiện đổi; thử lại tường minh"| E
    F -->|"Có"| H["RESTORING: một ticket đang chờ"]
    H --> I{"Ticket, phiên bản và backend còn hợp lệ?"}
    I -->|"Không"| J["Cách ly điểm thất bại; không mở input"]
    J --> E
    I -->|"Có"| K["Áp dụng snapshot; đặt transform và pin"]
    K --> L["BOOTING: chờ ranh giới bước tiếp theo"]
    L --> A
    E --> M["CLOSED: đóng phiên cảnh"]
    H --> M
    L --> M
    A --> M
```

Lối thất bại quay về `OFFLINE` không có nghĩa tự gọi lại liên tục. Mỗi lần thử phải có nguyên nhân: backend mới sẵn sàng, vật cản đã rời đi, hoặc người chơi chủ động thử lại. Khi hết lựa chọn, giao diện giữ ở `BLOCKED` và cung cấp hành động có giới hạn.

### 3.2. Danh tính phải đi cùng sự kiện

Ví dụ sử dụng ba tầng danh tính:

1. `sceneEpoch`: định danh một lần tồn tại của bộ điều phối cảnh trong tiến trình.
2. `life`: định danh một đời robot; tăng ngay khi chấp nhận ngừng hoạt động.
3. `op`: định danh một lần yêu cầu phục hồi trong cùng đời.

Một sự kiện chơi cũ mang `lease = { epoch, life }`. Một xác nhận phục hồi mang thêm `op`. So sánh chỉ mã đối tượng là thiếu: robot trong pool có thể vẫn mang cùng mã đối tượng sau khi được tái sử dụng.

Đổi `life` **trước khi** dọn hiệu ứng. Nếu thao tác dừng một hiệu ứng đồng bộ phát sinh callback khác, callback đó đã mang danh tính cũ và bị từ chối. Nếu chỉ đổi đời sau cùng, callback có thể chen vào trong khoảng dọn dẹp và phát sinh thêm hành động.

### 3.3. Idempotency có phạm vi cụ thể

Trong bài, “đúng một lần” nghĩa là một lần thay đổi trạng thái mô hình trong cùng tiến trình và cùng ticket hợp lệ:

- Hai sự kiện hết pin của cùng đời không tạo hai lần ngừng hoạt động.
- Hai lần xác nhận cùng `op` không áp dụng snapshot hai lần.
- Xác nhận của `op=1` không hoàn thành thay `op=2`.
- Đóng cảnh làm mọi ticket đang chờ mất hiệu lực.

Đây không phải bảo đảm “exactly once” cho ổ đĩa, mạng hay nhiều máy. Nếu trò chơi có máy chủ hoặc lưu trữ bền vững, cần giao thức giao dịch và kiểm soát đồng thời riêng. Không mở rộng lời hứa của một cờ trạng thái trong RAM sang các hệ thống mà nó không quản lý.

## 4. Bản đồ trạng thái cần giữ, đặt lại và hủy

Trước khi viết mã, lập một bảng có chủ sở hữu. Mỗi dòng cần một đáp án rõ: lấy từ snapshot, về mặc định, giữ nguyên, hay hủy.

| Dữ liệu | Chủ sở hữu | Chính sách trong ví dụ | Lý do |
|---|---|---|---|
| Vị trí robot | Bộ điều phối và motor | Đặt từ anchor đã xác minh | Không dùng tọa độ cũ đang gây lỗi |
| Vận tốc tuyến tính | Motor | Về 0 | Không mang đà cũ sang trạm sạc |
| Pin | Mô hình robot | Về 100 sau commit | Là tài nguyên tạm của đời mới |
| Túi hạt trong lượt | Kho trong lượt | Khôi phục cùng snapshot thế giới | Tránh trộn hai thời điểm |
| Hạt rời trên bản đồ | Thế giới trong lượt | Khôi phục cùng snapshot kho | Tránh nhân đôi hoặc mất tài nguyên |
| Trạng thái cổng | Thế giới trong lượt | Khôi phục snapshot | Giữ logic tiến độ của checkpoint |
| Huy hiệu hướng dẫn | Hồ sơ tiến độ lâu dài | Giữ nguyên | Không thuộc phạm vi thử lại |
| Input đang giữ | Bộ đọc input | Đợi thả nút trước khi nạp lại | Không kích hoạt lặp ngay khi xuất hiện |
| Hành động đang chờ commit | Hệ thống tương tác | Hủy nếu chưa commit | Không thực hiện tưới ở vị trí cũ |
| Cooldown tạm | Mô hình robot | Về 0 theo chính sách bài | Không vô tình giữ bộ đếm cũ |
| Hiệu ứng chậm tạm | Mô hình robot | Xóa | Không mang điều kiện cũ sang đời mới |
| Âm thanh, hạt hình ảnh | Bộ trình bày theo owner | Dừng và giải phóng handle | Không để hiệu ứng mồ côi |
| Camera | Trình điều khiển camera | Đổi mục tiêu và reset lịch sử cần thiết | Không nội suy qua cả bản đồ |
| Mục tiêu tương tác | Hệ thống focus | Xóa và truy vấn lại | Tham chiếu cũ có thể đã mất hiệu lực |
| Kết quả bất đồng bộ | Bộ điều phối tác vụ | Hủy nếu có thể, kiểm danh tính khi về | Hủy không thay thế việc kiểm tra |
| Âm lượng, phụ đề, ánh xạ phím | Cài đặt người chơi | Giữ nguyên | Thử lại không phải reset tùy chọn |
| Lịch sử truy vết | Công cụ chẩn đoán | Giữ giới hạn vòng | Đủ tìm lỗi mà không tăng vô hạn |

Bảng trên là một hợp đồng thiết kế, không phải danh sách biến cố định cho mọi engine. Nếu dự án quyết định giữ cooldown sau thử lại, thay chính sách và kiểm thử tương ứng. Không để một lệnh khởi tạo rộng làm mất thiết lập âm thanh hoặc tùy chọn hỗ trợ tiếp cận.

### 4.1. Ví dụ bảo toàn tài nguyên

Giả sử tại checkpoint robot có 5 hạt, khu vườn còn 2 hạt rời. Robot nhặt cả 2 nên hiện tại có 7 hạt và bản đồ không còn hạt rời.

Nếu thử lại khôi phục bản đồ thành 2 hạt nhưng giữ túi 7 hạt, tổng tài nguyên thành 9. Lặp chu kỳ đó tạo lỗi nhân đôi. Với chính sách của bài:

- Khôi phục túi thành 5.
- Khôi phục hạt rời thành 2.
- Tổng sau khôi phục là 7, giống snapshot.
- Không gọi lại sự kiện “nhặt 2 hạt” chỉ để dựng giao diện.

Giá trị hiện tại có thể thay đổi hợp lệ do tiêu dùng, nhiệm vụ hoặc luật khác. Vì vậy “bảo toàn” ở đây là giữ quan hệ nhất quán của **cặp snapshot** trong ca đã xác định, không phải tuyên bố mọi trò chơi có tổng tài nguyên bất biến.

### 4.2. Mốc đã commit khác hành động đang chuẩn bị

Nếu thao tác tưới đã commit vào thế giới trước khi robot ngừng hoạt động, quyết định giữ hay quay lui nó thuộc chính sách checkpoint. Nếu mới có animation chuẩn bị, không được cho callback tới muộn hoàn tất thao tác trong đời mới.

Tốt nhất, các hiệu ứng trình bày chỉ nhận kết quả đã được mô hình xác nhận. Không dùng tín hiệu kết thúc tiếng tưới làm nguồn có thẩm quyền cập nhật cây. Khi thử lại khôi phục trạng thái cây, dựng lại trình bày từ trạng thái mới thay vì phát lại toàn bộ lịch sử giao dịch.

## 5. Checkpoint hợp lệ cần nhiều hơn một tọa độ

### 5.1. Dữ liệu nhỏ, có phiên bản và có đơn vị

Checkpoint của ví dụ có các trường:

```json
{
  "schema": 1,
  "scene": "garden",
  "mapVersion": 3,
  "checkpointId": "checkpoint-A",
  "anchorId": "pad",
  "world": { "gateOpen": true, "looseSeeds": 2 },
  "inventory": { "seeds": 5 }
}
```

`schema` là phiên bản cấu trúc lưu; `mapVersion` là phiên bản nội dung mà dữ liệu tham chiếu. Hai phiên bản giải quyết hai câu hỏi khác nhau. Một bản lưu đúng cấu trúc vẫn có thể trỏ tới anchor đã bị xóa trong bản đồ mới.

`anchorId` được tra trong registry của cảnh, không dùng chuỗi từ bản lưu để tự tạo node hay đọc tài nguyên tùy ý. Registry của ví dụ có `pad=(2,1)` và `entry=(0,0)`, đơn vị thế giới. Điểm vào mặc định có snapshot độc lập, không lấy số hạt từ phần còn đọc được của một checkpoint hỏng.

### 5.2. Ba lớp xác minh

1. **Hình dạng dữ liệu:** đúng kiểu, trường cần thiết, lượng hạt là số nguyên trong miền 0–999.
2. **Tương thích nội dung:** đúng cảnh, phiên bản bản đồ và anchor còn tồn tại.
3. **Khả năng đặt thực thể hiện tại:** có đủ chỗ cho hình dạng robot và thế giới sau reset cho phép xuất hiện.

Mã minh họa mô phỏng lớp thứ ba bằng tập anchor bị chặn. Nó không chứa engine hình học. Trong engine thật, kiểm tra phải dựa trên toàn bộ thể tích cần đặt, tầng va chạm và tư thế thích hợp; việc tâm điểm không nằm trong tường chưa chứng minh robot đặt vừa.

Nếu khôi phục thế giới làm cổng thay đổi, kiểm tra cần tính trên trạng thái thế giới **sẽ được áp dụng**, không chỉ ảnh thế giới hiện tại. Ví dụ giữ vật cản ngoài snapshot để minh họa cuộc đua giữa prepare và commit mà không phải viết một engine vật lý.

### 5.3. Chọn dự phòng có giới hạn

Thứ tự ví dụ là checkpoint, rồi điểm vào mặc định. Nếu checkpoint không hợp lệ hoặc đang bị chặn, dùng toàn bộ snapshot điểm vào. Nếu cả hai thất bại, chuyển `BLOCKED`. Không liên tục sinh tọa độ ngẫu nhiên cho đến khi “có vẻ trống”, cũng không bật điều khiển tại tọa độ chưa được xác nhận.

Nếu một điểm đã được chọn nhưng backend từ chối khi commit, cách ly điểm đó trong chu kỳ hiện tại để lần thử tiếp theo đi tới ứng viên còn lại. Khi điều kiện thực sự thay đổi, `allowRetry` xóa danh sách cách ly theo một hành động tường minh. Cần giới hạn tần suất lời gọi này ở bộ điều phối giao diện.

Khi dữ liệu lưu không đọc được, giữ bản gốc để điều tra hoặc khôi phục. Một cơ chế dự phòng trong RAM không tự cho phép ghi đè bản lưu hợp lệ trước đó. Thiết kế sản phẩm nên phân biệt “thử vào điểm mặc định lần này” với “xóa tiến độ đã lưu”.

## 6. Thứ tự phục hồi và ranh giới xác nhận

Một chuỗi triển khai có thể chia thành ba giai đoạn.

### 6.1. Kết thúc lượt cũ

- Chấp nhận chuyển trạng thái nếu yêu cầu mang đúng `epoch/life` và thực thể còn `ACTIVE`.
- Đổi đời ngay để chặn sự kiện cũ.
- Khóa quyền cập nhật hành động, xóa input cạnh và focus.
- Dừng vận tốc, hành động chưa commit, trạng thái tạm và hiệu ứng theo owner.
- Thông báo giao diện trạng thái phục hồi bằng dữ liệu, không chỉ hiệu ứng hình ảnh.

Bộ điều phối vòng đời vẫn phải được cập nhật. Nếu tắt toàn bộ node chứa cả robot lẫn bộ điều phối, mã đợi tick phục hồi sẽ không được chạy.

### 6.2. Chuẩn bị và áp dụng

- Chọn snapshot tương thích; sao chép dữ liệu cần dùng.
- Kiểm tra vị trí dự kiến và tạo một ticket thao tác.
- Chuẩn bị tài nguyên/backend theo đúng phiên cảnh; chỉ có một yêu cầu đang chờ.
- Khi nhận kết quả, kiểm lại ticket, phiên bản dữ liệu và khả năng đặt.
- Áp dụng thế giới và robot theo hợp đồng; chỉ sau đó xác nhận commit.

Kế hoạch được đóng băng trong mã để người gọi không sửa lượng hạt sau khi đã chuẩn bị. Đóng băng không thay thế kiểm tra dữ liệu vào. Bộ đọc bản lưu thực tế cần giới hạn dung lượng, xử lý lỗi parse và chỉ đưa dữ liệu thuần vào mô hình; ví dụ không cố xử lý đối tượng JavaScript có getter gây tác dụng phụ.

Giao dịch thuần trong ví dụ không có `await` giữa các lệnh ghi. Nó không chứng minh thao tác đổi cảnh, tạo collider và phát tài nguyên trong engine là nguyên tử. Adapter thật phải giữ quyền điều khiển bị khóa trong suốt phần có thể thất bại, báo rõ đã áp dụng đến đâu và có đường sửa hoặc bỏ cảnh lỗi. Không trả `backendReady=true` chỉ vì yêu cầu tải đã được gửi.

### 6.3. Mở lượt mới

Sau commit, chờ ranh giới bước mô phỏng được quy định, làm mới trạng thái trình bày và xác nhận motor/đối tượng đã sẵn sàng. Khi chuyển `ACTIVE`, vẫn chưa tự nạp input hành động. Đọc trạng thái thiết bị hiện tại và chờ các nút liên quan được thả.

Cần phân biệt:

- **Đã tồn tại:** đối tượng đã được tạo.
- **Đã đặt đúng:** transform và collider đã áp dụng theo backend.
- **Đã sẵn sàng chơi:** các hệ thống cần thiết cùng nhìn thấy trạng thái đó.
- **Đã nạp input:** thao tác giữ từ trước không bị coi là một lần nhấn mới.

Khoảng bảo vệ ngắn trong ví dụ chỉ bỏ qua nguồn hao pin môi trường trong ba tick đầu. Nó không sửa được điểm đặt nằm trong vật cản và không chặn lệnh thử lại thủ công. Một game có thể không cần khoảng này; không dùng nó che lỗi kiểm tra điểm đặt.

## 7. Đồng hồ, tạm dừng và callback tới muộn

Mọi hàm có `tick` nhận **tick tiếp nhận hiện tại** từ bộ điều phối, không nhận lại timestamp cũ trong payload của một tác vụ bất đồng bộ. Timestamp gốc có thể được lưu để chẩn đoán, nhưng không được làm thời gian mô phỏng đi lùi.

Trong ví dụ:

| Sự kiện | Tick | Kết quả |
|---|---:|---|
| Robot hết pin | 10 | Chuyển `OFFLINE`; sớm nhất thử lại ở 12 |
| Người chơi bấm sớm | 11 | Chưa tạo ticket |
| Chuẩn bị và backend xác nhận | 12 | Áp dụng dữ liệu; vào `BOOTING` |
| Bước sau commit | 13 | Vào `ACTIVE`; bảo vệ trong [13,16) |
| Hao pin môi trường | 15 | Bỏ qua do còn bảo vệ |
| Hao pin môi trường | 16 | Áp dụng bình thường |

Hai tick chờ không có nghĩa hai giây. Nếu mô phỏng là 60 tick/giây thì hai tick tương ứng khoảng 1/30 giây thời gian mô phỏng khi game tiến đều. Những con số ngắn ở đây phục vụ kiểm thử, không phải thời lượng hiệu ứng được khuyến nghị.

Nếu game tạm dừng và đồng hồ mô phỏng không tăng, các deadline trên cũng không tiến. Giao diện có thể vẫn hoạt động bằng đồng hồ riêng, nhưng muốn “Thử lại trong khi pause” phải quy định cách bộ điều phối rời pause hoặc cách dùng một đồng hồ điều phối khác. Không trộn thời gian thực vào bộ đếm mô phỏng chỉ để chữa một trường hợp treo.

Hủy tác vụ và bỏ qua kết quả cũ là hai việc bổ sung. `AbortController` có thể yêu cầu hủy một số thao tác Web hỗ trợ nó; việc hủy không phải cơ chế quay lui mọi tác dụng phụ đã xảy ra. Dù có hủy, kết quả trả về vẫn cần kiểm ticket trước khi chạm vào trạng thái. [Tài liệu AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController).

Trong dự án đa luồng, khóa/truyền thông điệp giữa luồng phải được thiết kế riêng. Ví dụ dưới đây giả định một luồng cập nhật có thứ tự; các phương thức không phải primitive đồng bộ hóa.

## 8. Sản phẩm mẫu: robot chăm vườn chọn điểm vào dự phòng

### 8.1. Dữ kiện và đầu ra cần quan sát

Trước khi hết pin:

- Robot ở `(7,1)`, vận tốc `(3,-2)`, pin 100, túi có 8 hạt.
- Có hành động tưới, hiệu ứng âm/hình tưới và trạng thái chậm tạm.
- Checkpoint A chứa túi 5 hạt, 2 hạt rời, cổng mở, anchor `pad`.
- Điểm vào mặc định chứa túi 2 hạt, 3 hạt rời, cổng đóng, anchor `entry`.
- Huy hiệu `garden-intro` đã có và thuộc tiến độ lâu dài.
- Anchor `pad` bị chặn trước lúc lập kế hoạch; `entry` dùng được.

Tại tick 10, yêu cầu hao 100 pin được xử lý. Một yêu cầu reset nữa cùng tick phải không tạo thêm lượt ngừng hoạt động. Callback hiệu ứng mang đời cũ phải bị bỏ qua. Tick 11 chưa được lập kế hoạch. Tick 12 phải chọn `entry`; xác nhận lặp cùng ticket không được cộng thêm lần phục hồi.

Sau tick 13 robot được kích hoạt lại, nhưng giữ nút từ trước chưa đủ để nạp điều khiển. Sau khi quan sát đã thả, input mới được nạp. Hao 10 pin ở tick 15 bị bỏ qua; hao 10 ở tick 16 được áp dụng.

Đầu ra mong muốn là robot hoạt động tại `(0,0)`, pin 90, túi 2, hạt rời 3, một lần ngừng hoạt động và một lần phục hồi. Huy hiệu vẫn còn, vận tốc về 0, trạng thái tạm và hành động cũ đã hết.

**Sản phẩm đầu ra hoàn chỉnh** là chương trình tự chứa ở mục 9, gồm mô hình, backend giả, kịch bản đầu-cuối và assertions. Chạy nguyên khối phải in đúng đối tượng `example` cùng `checks=3284` như phần kết quả; các nhánh chặn điểm, receipt cũ và cả hai điểm thất bại không được mở input hoặc áp dụng snapshot một phần.

### 8.2. Vì sao chọn cách này?

**Tách dữ liệu và hiệu ứng:** tiếng tắt máy không xác nhận luật chơi. Bỏ qua tiếng vẫn cho kết quả mô phỏng giống nhau.

**Khôi phục trọn snapshot dự phòng:** dùng vị trí entry nhưng túi từ checkpoint A là một chính sách lai chưa được thiết kế. Ví dụ tránh nó bằng cách chọn cả gói dữ liệu.

**Kiểm lại ở commit:** một chậu cây có thể được đặt vào pad sau lúc chuẩn bị. Nếu chỉ kiểm một lần, điều kiện đã thay đổi trước khi robot xuất hiện.

**Giữ khóa qua một ranh giới bước:** callback tải không bật điều khiển ngay giữa cập nhật. Engine thật cần định nghĩa ranh giới sẵn sàng cụ thể thay vì coi một tick là phép màu.

**Danh tính thay vì cờ dùng chung:** cờ `isAlive` có thể lại thành `true` trong đời mới. Callback cũ thấy `true` vẫn không có quyền thực hiện công việc cho đời mới.

**Thất bại có thể giải thích:** nếu cả hai anchor bị chặn, giao diện có thể thông báo “Chưa thể đặt robot”, cho thử lại sau thay đổi hoặc về menu. Không tự dịch robot tới vị trí bất kỳ mà người chơi không hiểu.

## 9. Ví dụ JavaScript tự chứa

Sao chép toàn bộ khối sau vào một tệp `lifecycle.js` trên môi trường học tập của bạn rồi chạy `node lifecycle.js`. Chương trình chỉ thao tác dữ liệu RAM, dùng backend giả và in kết quả kiểm thử; không phát âm thanh, không tải cảnh và không chạy engine vật lý.

Trong code, `lease()` là danh tính đời hiện tại cấp cho một công việc mới. Callback phải giữ nguyên lease đã nhận lúc bắt đầu. **Không lấy lease mới khi callback cũ trả về**, vì làm vậy sẽ vô tình cấp quyền mới cho công việc cũ.

```javascript
"use strict";

let nextSceneEpoch = 1;
function allocateEpoch() {
  if (!Number.isSafeInteger(nextSceneEpoch + 1)) throw new Error("epoch exhausted");
  return nextSceneEpoch++;
}
let checks = 0;
function check(ok, message) {
  checks += 1;
  if (!ok) throw new Error(message);
}
function same(a, b, message) {
  check(JSON.stringify(a) === JSON.stringify(b), message);
}
function throws(fn, message) {
  let caught = false;
  try { fn(); } catch (_) { caught = true; }
  check(caught, message);
}
function isRecord(x) {
  return x !== null && typeof x === "object" && !Array.isArray(x);
}
function count(x) { return Number.isSafeInteger(x) && x >= 0 && x <= 999; }
function freezeSnapshot(s) {
  return Object.freeze({
    schema: 1, scene: s.scene, mapVersion: s.mapVersion,
    checkpointId: s.checkpointId, anchorId: s.anchorId,
    world: Object.freeze({ gateOpen: s.world.gateOpen, looseSeeds: s.world.looseSeeds }),
    inventory: Object.freeze({ seeds: s.inventory.seeds })
  });
}
function snapshot(anchorId = "pad", seeds = 5, looseSeeds = 2) {
  return {
    schema: 1, scene: "garden", mapVersion: 3,
    checkpointId: anchorId === "pad" ? "checkpoint-A" : "entry-default",
    anchorId, world: { gateOpen: anchorId === "pad", looseSeeds },
    inventory: { seeds }
  };
}
class Garden {
  constructor() {
    this.scene = "garden";
    this.mapVersion = 3;
    this.anchors = Object.freeze({
      pad: Object.freeze({ x: 2, y: 1 }),
      entry: Object.freeze({ x: 0, y: 0 })
    });
    this.blocked = new Set();
    this.state = { gateOpen: false, looseSeeds: 9 };
  }
  knownAnchor(id) { return Object.hasOwn(this.anchors, id); }
  canPlace(id) { return this.knownAnchor(id) && !this.blocked.has(id); }
  apply(s) {
    this.state = { gateOpen: s.world.gateOpen, looseSeeds: s.world.looseSeeds };
  }
}
class RobotLifecycle {
  constructor(world, checkpoint = snapshot()) {
    this.world = world;
    this.checkpoint = checkpoint;
    this.entry = freezeSnapshot(snapshot("entry", 2, 3));
    this.state = "ACTIVE";
    this.sceneEpoch = allocateEpoch();
    this.life = 1;
    this.operation = 0;
    this.tick = 0;
    this.pending = null;
    this.failedAnchors = new Set();
    this.log = [];
    this.shutdowns = 0;
    this.restores = 0;
    this.nextRestartTick = 0;
    this.bootAt = 0;
    this.protectedUntil = 0;
    this.badges = new Set(["garden-intro"]);
    this.actor = {
      x: 7, y: 1, vx: 3, vy: -2, battery: 100,
      seeds: 8, inputArmed: true, action: null,
      cooldownTicks: 0, statuses: new Set(), effects: new Set()
    };
  }
  touch(tick) {
    if (!Number.isSafeInteger(tick) || tick < this.tick || tick > 1e9) {
      throw new Error("tick must be monotonic integer in [0, 1e9]");
    }
    this.tick = tick;
  }
  note(type, extra = {}) {
    this.log.push({ type, tick: this.tick, life: this.life, ...extra });
    if (this.log.length > 64) this.log.shift();
  }
  lease() { return Object.freeze({ epoch: this.sceneEpoch, life: this.life }); }
  leaseMatches(x) {
    return isRecord(x) && x.epoch === this.sceneEpoch && x.life === this.life;
  }
  validSnapshot(s) {
    return isRecord(s) && s.schema === 1 &&
      s.scene === this.world.scene && s.mapVersion === this.world.mapVersion &&
      typeof s.checkpointId === "string" && s.checkpointId.length > 0 &&
      s.checkpointId.length <= 64 && typeof s.anchorId === "string" &&
      this.world.knownAnchor(s.anchorId) &&
      isRecord(s.world) && typeof s.world.gateOpen === "boolean" &&
      count(s.world.looseSeeds) && isRecord(s.inventory) && count(s.inventory.seeds);
  }
  cleanup() {
    this.actor.vx = 0;
    this.actor.vy = 0;
    this.actor.inputArmed = false;
    this.actor.action = null;
    this.actor.cooldownTicks = 0;
    this.actor.statuses.clear();
    this.actor.effects.clear();
  }
  shutdown(reason, tick, lease) {
    this.touch(tick);
    if (!["empty-battery", "manual-reset", "invalid-position"].includes(reason)) {
      throw new Error("unknown shutdown reason");
    }
    if (!this.leaseMatches(lease)) return "stale";
    if (this.state !== "ACTIVE") return "ignored";
    this.life += 1; // Invalidate callbacks from the old active life first.
    this.pending = null;
    this.state = "OFFLINE";
    this.failedAnchors.clear();
    this.cleanup();
    this.nextRestartTick = tick + 2;
    this.shutdowns += 1;
    this.note("shutdown", { reason });
    return "accepted";
  }
  drain(amount, tick, lease) {
    this.touch(tick);
    if (!Number.isFinite(amount) || amount < 0) throw new Error("invalid drain");
    if (!this.leaseMatches(lease)) return "stale";
    if (this.state !== "ACTIVE") return "inactive";
    if (tick < this.protectedUntil) return "protected";
    this.actor.battery = Math.max(0, this.actor.battery - amount);
    if (this.actor.battery === 0) return this.shutdown("empty-battery", tick, lease);
    return "drained";
  }
  beginRestart(tick) {
    this.touch(tick);
    if (!["OFFLINE", "BLOCKED"].includes(this.state)) return null;
    if (tick < this.nextRestartTick) return null;
    let selected = null;
    for (const candidate of [this.checkpoint, this.entry]) {
      if (this.validSnapshot(candidate) &&
          !this.failedAnchors.has(candidate.anchorId) &&
          this.world.canPlace(candidate.anchorId)) {
        selected = freezeSnapshot(candidate);
        break;
      }
    }
    if (!selected) {
      this.state = "BLOCKED";
      this.note("blocked");
      return null;
    }
    this.operation += 1;
    const ticket = Object.freeze({
      epoch: this.sceneEpoch, life: this.life, op: this.operation
    });
    const position = this.world.anchors[selected.anchorId];
    this.pending = Object.freeze({ ticket, snapshot: selected, position });
    this.state = "RESTORING";
    this.note("prepare", { op: ticket.op, anchor: selected.anchorId });
    return this.pending;
  }
  ticketMatches(ticket) {
    const current = this.pending && this.pending.ticket;
    return isRecord(ticket) && current !== null &&
      ticket.epoch === current.epoch && ticket.life === current.life &&
      ticket.op === current.op && ticket.epoch === this.sceneEpoch;
  }
  completeRestart(ticket, tick, backendReady = true) {
    this.touch(tick);
    if (this.state !== "RESTORING" || !this.ticketMatches(ticket)) return "stale";
    const plan = this.pending;
    // Recheck occupancy at commit, not only when the request was prepared.
    if (typeof backendReady !== "boolean") throw new Error("backendReady must be boolean");
    if (!backendReady || !this.validSnapshot(plan.snapshot) ||
        !this.world.canPlace(plan.snapshot.anchorId)) {
      this.failedAnchors.add(plan.snapshot.anchorId);
      this.pending = null;
      this.state = "OFFLINE";
      this.note("restore-refused", { anchor: plan.snapshot.anchorId });
      return "retry";
    }
    this.world.apply(plan.snapshot);
    this.cleanup();
    this.actor.x = plan.position.x;
    this.actor.y = plan.position.y;
    this.actor.battery = 100;
    this.actor.seeds = plan.snapshot.inventory.seeds;
    this.pending = null;
    this.restores += 1;
    this.state = "BOOTING";
    this.bootAt = tick + 1;
    this.note("restore-committed", { anchor: plan.snapshot.anchorId });
    return "committed";
  }
  advance(tick) {
    this.touch(tick);
    if (this.state === "BOOTING" && tick >= this.bootAt) {
      this.state = "ACTIVE";
      this.protectedUntil = tick + 3; // [activationTick, activationTick + 3)
      this.note("active");
      return true;
    }
    return false;
  }
  armInput(allReleased, tick) {
    this.touch(tick);
    if (typeof allReleased !== "boolean") throw new Error("expected boolean");
    if (this.state !== "ACTIVE") return false;
    if (allReleased) this.actor.inputArmed = true;
    return this.actor.inputArmed;
  }
  present(lease, effectId) {
    if (this.state !== "ACTIVE" || !this.leaseMatches(lease)) return false;
    if (typeof effectId !== "string" || effectId.length === 0 ||
        effectId.length > 48 || this.actor.effects.size >= 16) return false;
    this.actor.effects.add(effectId);
    return true;
  }
  allowRetry(tick) {
    this.touch(tick);
    if (!["OFFLINE", "BLOCKED"].includes(this.state)) return false;
    this.failedAnchors.clear();
    this.state = "OFFLINE";
    this.note("retry-authorized");
    return true;
  }
  close(tick) {
    this.touch(tick);
    if (this.state === "CLOSED") return false;
    this.sceneEpoch = allocateEpoch();
    this.pending = null;
    this.cleanup();
    this.state = "CLOSED";
    this.note("closed");
    return true;
  }
}

// Independent deterministic example; times are simulation ticks, not milliseconds.
const w = new Garden();
const robot = new RobotLifecycle(w);
const oldLease = robot.lease();
robot.actor.action = "watering";
robot.actor.statuses.add("mud-slow");
robot.actor.effects.add("water-loop");
check(robot.drain(100, 10, robot.lease()) === "accepted", "one shutdown accepted");
check(robot.shutdown("manual-reset", 10, robot.lease()) === "ignored", "duplicate ignored");
check(robot.beginRestart(11) === null, "wait is respected");
check(robot.present(oldLease, "late-water") === false, "old callback rejected");
w.blocked.add("pad");
const first = robot.beginRestart(12);
check(first.snapshot.anchorId === "entry", "blocked checkpoint falls back");
check(robot.beginRestart(12) === null, "one in-flight operation");
check(robot.completeRestart(first.ticket, 12) === "committed", "restore once");
check(robot.completeRestart(first.ticket, 12) === "stale", "duplicate ack ignored");
check(robot.state === "BOOTING", "do not enable input in commit callback");
check(robot.advance(13), "become active next tick");
check(!robot.armInput(false, 13), "held button must be released");
check(robot.armInput(true, 13), "release arms input");
check(robot.drain(10, 15, robot.lease()) === "protected", "grace before exclusive endpoint");
check(robot.drain(10, 16, robot.lease()) === "drained", "grace ends exactly at endpoint");
same([robot.actor.x, robot.actor.y, robot.actor.battery, robot.actor.seeds],
     [0, 0, 90, 2], "entry restores consistent state");
same(w.state, { gateOpen: false, looseSeeds: 3 }, "world/inventory reset together");
check(robot.badges.has("garden-intro"), "permanent badge retained");
const example = {
  state: robot.state, position: [robot.actor.x, robot.actor.y],
  battery: robot.actor.battery, seeds: robot.actor.seeds,
  looseSeeds: w.state.looseSeeds, shutdowns: robot.shutdowns,
  restores: robot.restores, inputArmed: robot.actor.inputArmed,
  oldCallbackAccepted: robot.present(oldLease, "too-late")
};
console.log("example=" + JSON.stringify(example));

check(robot.drain(999, 16, oldLease) === "stale", "old drain cannot affect new life");
check(robot.shutdown("manual-reset", 16, oldLease) === "stale", "old request rejected");

// Restore refusal after preparation must use a fresh operation ticket.
const a = new RobotLifecycle(new Garden());
a.shutdown("manual-reset", 0, a.lease());
const a1 = a.beginRestart(2);
a.world.blocked.add("pad");
check(a.completeRestart(a1.ticket, 2) === "retry", "dynamic blockage caught");
const a2 = a.beginRestart(2);
check(a2.snapshot.anchorId === "entry", "failed anchor quarantined");
check(a2.ticket.op === 2, "operation increases");
check(a.completeRestart(a1.ticket, 2) === "stale", "old op cannot finish new op");
check(a.completeRestart(a2.ticket, 2, false) === "retry", "backend refusal");
check(a.beginRestart(2) === null && a.state === "BLOCKED", "no blind retry loop");
a.world.blocked.clear();
check(a.allowRetry(3), "explicit retry after condition changes");
const a3 = a.beginRestart(3);
check(a3.snapshot.anchorId === "pad", "quarantine reset only when authorized");
check(a.completeRestart(a3.ticket, 3) === "committed", "retry succeeds");
check(a.close(3), "close during boot");
check(!a.close(3), "double close harmless");
check(a.completeRestart(a3.ticket, 3) === "stale", "closed scene rejects callback");
check(!a.advance(4), "closed scene never reactivates");

// Corrupt, obsolete, missing and non-finite checkpoint data all use entry policy.
for (const bad of [
  null, [], {}, { ...snapshot(), schema: 2 },
  { ...snapshot(), scene: "other" }, { ...snapshot(), mapVersion: 2 },
  { ...snapshot(), anchorId: "removed-pad" },
  { ...snapshot(), inventory: { seeds: -1 } },
  { ...snapshot(), inventory: { seeds: 1.5 } },
  { ...snapshot(), inventory: { seeds: Infinity } },
  { ...snapshot(), world: { gateOpen: "yes", looseSeeds: 2 } },
  { ...snapshot(), world: { gateOpen: true, looseSeeds: NaN } }
]) {
  const x = new RobotLifecycle(new Garden(), bad);
  x.shutdown("manual-reset", 0, x.lease());
  const plan = x.beginRestart(2);
  check(plan.snapshot.anchorId === "entry", "invalid checkpoint falls back");
  check(x.completeRestart(plan.ticket, 2) === "committed", "entry can commit");
  check(x.actor.seeds === 2, "do not partly reuse corrupt checkpoint");
}
const noPlace = new RobotLifecycle(new Garden());
noPlace.world.blocked.add("pad");
noPlace.world.blocked.add("entry");
noPlace.shutdown("manual-reset", 0, noPlace.lease());
check(noPlace.beginRestart(2) === null, "both anchors blocked");
check(noPlace.state === "BLOCKED", "visible recoverable blocked state");
check(noPlace.restores === 0 && noPlace.actor.inputArmed === false,
      "no partial reset or input unlock on failure");

// Snapshot copied at prepare; external later changes cannot mutate the plan.
const mutable = snapshot();
const copied = new RobotLifecycle(new Garden(), mutable);
copied.shutdown("manual-reset", 0, copied.lease());
const copiedPlan = copied.beginRestart(2);
mutable.inventory.seeds = 999;
mutable.world.looseSeeds = 999;
check(copiedPlan.snapshot.inventory.seeds === 5, "snapshot copied at boundary");
check(copied.completeRestart(copiedPlan.ticket, 2) === "committed", "copy commits");
check(copied.actor.seeds + copied.world.state.looseSeeds === 7,
      "checkpoint pair restored, not mixed with current or later data");
check(!copied.armInput(true, 2), "cannot arm while booting");
throws(() => copied.drain(-1, 2, copied.lease()), "negative drain rejected");
throws(() => copied.advance(1), "time cannot reverse");
throws(() => copied.advance(NaN), "NaN tick rejected");

const versioned = new RobotLifecycle(new Garden());
versioned.shutdown("manual-reset", 0, versioned.lease());
const versionPlan = versioned.beginRestart(2);
throws(() => versioned.completeRestart(versionPlan.ticket, 2, "yes"),
       "backend receipt type is explicit");
versioned.world.mapVersion = 4;
check(versioned.completeRestart(versionPlan.ticket, 2) === "retry",
      "map replacement invalidates prepared snapshot");
check(versioned.restores === 0, "obsolete map cannot partially commit");
check(versioned.beginRestart(2) === null && versioned.state === "BLOCKED",
      "old fallback also invalid after map replacement");

const firstScene = new RobotLifecycle(new Garden());
const nextScene = new RobotLifecycle(new Garden());
check(!nextScene.leaseMatches(firstScene.lease()), "new scene has a distinct epoch");

// Repeated cycles prove bounded cleanup, unique lives and one commit per cycle.
const soak = new RobotLifecycle(new Garden());
for (let i = 0; i < 200; i += 1) {
  const t = i * 10;
  const previous = soak.lease();
  soak.actor.action = "watering";
  soak.actor.statuses.add("mud-slow");
  soak.actor.effects.add("sparkle");
  check(soak.shutdown("manual-reset", t, soak.lease()) === "accepted", "new cycle accepted");
  check(soak.shutdown("manual-reset", t, soak.lease()) === "ignored", "repeat suppressed");
  check(soak.actor.action === null, "action reset");
  check(soak.actor.effects.size === 0, "effects reset");
  check(soak.actor.statuses.size === 0, "statuses reset");
  const p = soak.beginRestart(t + 2);
  check(p.ticket.life === i + 2, "life increments per shutdown");
  check(soak.completeRestart(p.ticket, t + 2) === "committed", "one commit");
  check(soak.completeRestart(p.ticket, t + 2) === "stale", "ack deduplicated");
  check(soak.advance(t + 3), "next tick active");
  check(!soak.present(previous, "old-sparkle"), "prior life rejected");
  check(soak.actor.vx === 0 && soak.actor.vy === 0, "velocity cleared");
  check(!soak.actor.inputArmed, "input awaits release");
  check(soak.armInput(true, t + 3), "input can arm");
  check(soak.log.length <= 64, "log bounded");
  check(soak.actor.seeds === 5 && soak.world.state.looseSeeds === 2,
        "no seed duplication across attempts");
  check(soak.badges.size === 1, "permanent metadata unchanged");
}
check(soak.shutdowns === 200 && soak.restores === 200, "counts match cycles");
console.log("checks=" + checks);

```

Khi chạy nguyên khối, kết quả chính là:

```text
example={"state":"ACTIVE","position":[0,0],"battery":90,"seeds":2,"looseSeeds":3,"shutdowns":1,"restores":1,"inputArmed":true,"oldCallbackAccepted":false}
checks=3284
```

Số kiểm tra là số lần hàm `check` được gọi khi chạy bộ dữ kiện này. Nó không phải số lỗi có thể tồn tại, không phải chứng nhận engine và không phải kết quả đo hiệu năng.

## 10. Đọc chương trình theo quyền sở hữu

### 10.1. Lease chỉ có giá trị cho công việc được tạo trong đời đó

`lease()` tạo một gói dữ liệu bất biến chứa danh tính hiện tại. `drain` và `shutdown` kiểm gói đó trước khi nhận tác dụng lên trạng thái. `present` chỉ chấp nhận hiệu ứng cho robot đang hoạt động trong đúng đời.

Khi một tác vụ cũ hoàn thành, truyền lại lease cũ sẽ cho kết quả `stale` hoặc `false`. Nếu callback tự gọi `robot.lease()` tại thời điểm trả về rồi truyền danh tính mới vào, kiểm tra trở nên vô nghĩa. Bộ điều phối không thể đoán ý định của người gọi đã tự gán sai danh tính.

`allocateEpoch` cấp số khác nhau cho những lần tạo bộ điều phối trong cùng module đang chạy. Nó ngăn một cảnh mới có `life=1` trùng với cảnh cũ cũng từng có `life=1`. Trong kiến trúc hot reload hoặc nhiều tiến trình, thay nó bằng danh tính phiên do chủ sở hữu cấp với phạm vi tương ứng; không lưu epoch này vào checkpoint như một mã tiến độ lâu dài.

### 10.2. Cleanup mô hình chưa phải cleanup engine

`cleanup` đặt vận tốc về 0 và xóa các tập biểu diễn hiệu ứng, trạng thái tạm. Nó không gọi `stop` trên thiết bị âm thanh, không xóa collider và không ngắt một kết nối signal thực. Đây là mô hình của việc gì phải được dọn, không phải adapter hoàn chỉnh.

Trong dự án thật, mỗi tài nguyên trình bày nên có owner hoặc handle theo đời. Cleanup có thể gọi `stop(handle)`, hủy tween, trả phần tử về pool và gỡ đăng ký. Một handle đã giải phóng phải được đánh dấu để lần cleanup thứ hai không giải phóng lại nhầm phần tử đã được tái sử dụng.

Nguyên tắc quan trọng là **dọn theo owner của lượt cũ**, không dừng toàn bộ âm thanh của game. Tiếng nhạc giao diện hoặc tính năng trợ giúp có thể thuộc owner khác và cần tiếp tục hoạt động.

### 10.3. Chuẩn bị là chọn dữ liệu; commit là thay đổi trạng thái

`beginRestart` không đổi vị trí hay túi hạt. Nó chọn một snapshot, sao chép những trường hợp lệ và sinh ticket. Nếu không chọn được, dữ liệu lượt chưa bị trộn với dữ liệu dự phòng.

`completeRestart` chỉ dùng snapshot nội bộ đã sao chép, không tin một phiên bản snapshot do caller sửa trong receipt. Nó kiểm lại tương thích nội dung và khả năng đặt. Nếu bị từ chối, trạng thái vẫn bị khóa và lần sau có thể dùng anchor khác.

Giữa prepare và commit, bản checkpoint nguồn có thể bị thay đổi bởi một hệ thống khác. Bản sao trong kế hoạch giữ nguyên quyết định đã chuẩn bị. Nếu sản phẩm muốn luôn dùng checkpoint mới nhất thay vì snapshot đã chọn, phải hủy op cũ rồi chuẩn bị op mới; không âm thầm sửa kế hoạch đang chờ.

### 10.4. Booting và input-armed không phải một biến

Sau commit, `BOOTING` kéo dài ít nhất đến tick tiếp theo trong mô hình. `advance` chuyển thành `ACTIVE`, nhưng `actor.inputArmed` vẫn là `false`. `armInput` chỉ nạp lại sau quan sát nút đã thả.

Quan sát đó phải đến từ bộ đọc input hiện tại sau ranh giới phục hồi. Không phát lại hàng đợi sự kiện thả nút thuộc đời cũ. Nếu game hỗ trợ tay cầm, bàn phím và cảm ứng đồng thời, định nghĩa “tất cả đã thả” trên tập hành động liên quan, không dựa trên một phím cứng được giả định.

Input di chuyển liên tục có thể có chính sách khác input hành động một lần. Ví dụ dùng một cổng đơn giản để làm rõ ý tưởng; dự án có thể cho phép hướng di chuyển ngay nhưng vẫn yêu cầu thả nút tương tác. Cần tách hai hợp đồng khi lựa chọn đó ảnh hưởng trải nghiệm.

### 10.5. Những giới hạn cố ý của mô hình

- `Garden.canPlace` chỉ tra registry và tập bị chặn; không phải bài toán va chạm.
- `world.apply` không thất bại trong mã này; backend thực có thể thất bại từng phần.
- Snapshot chỉ chứa hai trường thế giới và một trường kho; không bao phủ cây đối tượng tùy ý.
- Trình bày được biểu diễn bằng tập chuỗi, không đo bộ nhớ GPU/âm thanh.
- Mọi lời gọi cùng nằm trong một luồng có thứ tự; không có khóa đa luồng.
- `allowRetry` cần bộ gọi điều tiết, không được gọi tự động không giới hạn mỗi khung hình.
- `shutdown` không thu phí hay trừ vật phẩm; nếu sản phẩm có chi phí thử lại, cần giao dịch và chính sách rõ ràng trước khi bổ sung.
- Không có lưu ổ đĩa, xử lý mất điện, máy chủ hay đồng bộ nhiều người.

Các con số hạn chế như 64 mục log, 16 hiệu ứng mô hình và 0–999 hạt là lựa chọn dễ kiểm thử. Chúng không phải ngưỡng tối ưu chung. Với dữ liệu thực, đo tần suất sự kiện và ngân sách để chọn giới hạn, rồi kiểm tra cách từ chối khi đầy.

## 11. Đưa hợp đồng vào engine và lớp lưu trữ

### 11.1. Một adapter mỏng thay vì để mọi component tự reset

Phân lớp triển khai thành:

1. Mô hình vòng đời quyết định trạng thái và kế hoạch.
2. Adapter cảnh/motor áp dụng vị trí, cấu hình collider và dữ liệu thế giới.
3. Adapter trình bày dọn hoặc dựng lại animation, âm thanh, camera và giao diện.
4. Bộ điều phối nhận xác nhận sẵn sàng, kiểm ticket rồi mở lượt.

Adapter không tự tăng pin vì “đã phát xong animation”. Component kho không tự sinh lại hạt vì “đã nhận sự kiện robot mới”. Mô hình dữ liệu quyết định số lượng; adapter dựng biểu hiện tương ứng và cần có khả năng gọi lặp không cộng dồn tài nguyên.

Một điểm tích hợp tốt là một lệnh có đầu vào và kết quả rõ: `applyRestore(plan)` trả thành công hoặc lỗi với ticket gốc. Tác vụ cũ phải bị vô hiệu hóa khi đóng cảnh, ngay cả khi không hủy được việc tải vật lý bên dưới.

### 11.2. Những điểm cụ thể khi dùng Godot

Với Godot 4.5, `position` của `Node2D` là tọa độ theo node cha, còn `global_position` dùng không gian toàn cục. Một anchor toàn cục phải được chuyển đúng không gian nếu đưa vào thuộc tính cục bộ. [Node2D](https://docs.godotengine.org/en/4.5/classes/class_node2d.html).

`CharacterBody2D.velocity` thuộc motor; đặt vị trí không thay cho chính sách đặt lại vận tốc. Những trạng thái tiếp xúc của motor phải được xác minh lại bằng quy trình vật lý của dự án sau khi đặt. [CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html).

`queue_free` thực hiện xóa trì hoãn; gọi nó không có nghĩa đối tượng biến mất ngay tại dòng sau. Khi bật physics interpolation, teleport có thể cần `reset_physics_interpolation()` sau thay transform để tránh vệt nội suy cũ. [Node](https://docs.godotengine.org/en/4.5/classes/class_node.html).

Nếu tạm dừng cây cảnh, cần chọn process mode phù hợp cho bộ điều phối và UI. Tài liệu Godot cũng lưu ý signal vẫn có thể chạy khi node không xử lý cập nhật, nên pause không thay cho kiểm danh tính và trạng thái. [Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html).

Các điểm API trên không quy định kiến trúc checkpoint cụ thể. Thứ tự phục hồi trong bài là một thiết kế mô hình; phải kiểm thử việc đổi collider, cập nhật contact và thứ tự camera trong phiên bản engine dự án dùng. Không chép một API từ tài liệu khác phiên bản rồi coi mọi backend tương đương.

### 11.3. Nếu dùng pool thay vì tạo mới

Một object trong pool đã từng thuộc đời khác. Phải xóa owner hiệu ứng, callback, input, trạng thái tương tác và cấu hình tạm trước khi dùng lại. Đặt object active trở lại không chứng minh dữ liệu sạch.

Unity `ObjectPool<T>` cung cấp các callback khi tạo, lấy, trả và hủy phần tử; có thể đặt hợp đồng reset vào các ranh giới đó. Cơ chế collection checks hỗ trợ phát hiện trả trùng, nhưng không tự xác nhận danh tính nghiệp vụ của callback đã đến muộn. [Unity ObjectPool<T>](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/pool/objectpool1).

Một lỗi điển hình: tween của đời cũ giữ tham chiếu tới object trong pool; object được dùng cho đời mới; tween hoàn thành rồi trả nó về pool lần nữa. Kiểm tra lease trước khi thực hiện callback và gỡ owner khi trả đối tượng giúp chặn nhầm lẫn đó. Pool là tối ưu quản lý tài nguyên, không tự cung cấp mô hình vòng đời trò chơi.

### 11.4. Lưu checkpoint không được trở thành một điểm làm mất tiến độ

Nếu dùng Web Storage cho nguyên mẫu trình duyệt, `localStorage` cung cấp lưu theo origin và có thể bị hạn chế bởi chính sách trình duyệt. Thao tác lưu có thể lỗi; dữ liệu lưu thành công cũng chưa tự chứng minh nó tương thích phiên bản nội dung hiện tại. [Window.localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage).

Tách ba trạng thái giao diện:

- Checkpoint đang dùng trong RAM.
- Yêu cầu ghi đang chờ hoặc đã thất bại.
- Bản lưu bền vững đã được xác nhận theo cơ chế lưu của dự án.

Không hiển thị “Đã lưu” chỉ vì robot vừa chạm marker. Không tự xóa checkpoint nguồn khi xác minh thất bại. Nếu cần thay cấu trúc, viết bộ chuyển đổi phiên bản có kiểm thử và giữ phương án phục hồi bản cũ theo chính sách sản phẩm.

Trong dự án có nhiều tab hoặc nhiều thiết bị, mẫu mô hình một luồng không giải quyết xung đột ghi. Đừng thêm một số `version` rồi mặc nhiên tuyên bố đã có giao dịch phân tán. Phạm vi bài này dừng ở vòng đời nguyên mẫu chơi đơn.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có khả năng | Cách sửa cụ thể | Ca cần chạy lại |
|---|---|---|---|
| Một lần hết pin tạo hai màn hình thử lại | Nhiều nguồn tự xử lý kết thúc | Một bộ điều phối chấp nhận từ ACTIVE một lần | Gửi hai yêu cầu cùng tick |
| Robot vừa xuất hiện đã tự tưới | Giữ nguyên cạnh input hoặc nút đang giữ | Xóa queue cũ; đợi thả trước nạp lại | Giữ nút qua toàn bộ quá trình |
| Robot trượt khỏi trạm | Chỉ đổi vị trí, không reset motor | Dọn vận tốc và dữ liệu chuyển động theo hợp đồng | Hết pin khi còn vận tốc lớn |
| Hạt tăng sau mỗi lần thử lại | Khôi phục map nhưng giữ kho từ hiện tại | Khôi phục hai phần cùng snapshot | Nhặt, thử lại, nhặt lại 200 lần |
| Callback cũ đổi đời mới | Kiểm cờ ACTIVE thay vì danh tính | Giữ lease từ lúc tạo tác vụ; kiểm trước ghi | Delay kết quả qua hai đời |
| Op trước hoàn tất thay op sau | Chỉ kiểm epoch và life | Thêm op; chỉ chấp nhận pending ticket hiện tại | Từ chối op1 rồi trả op1 muộn |
| Có snapshot nhưng robot đặt vào vật cản | Chỉ kiểm schema hoặc kiểm tâm điểm | Kiểm toàn thể tích ở trạng thái dự kiến | Chặn anchor trước commit |
| Đã chọn điểm nhưng khi commit điểm không còn trống | Không kiểm lại điều kiện động | Xác minh lại và cách ly ứng viên thất bại | Chèn vật cản giữa prepare/commit |
| Không thể bấm Thử lại khi pause | Bộ điều phối bị tắt cùng mô phỏng | Tách owner và chọn đồng hồ/process mode có chủ đích | Pause ở OFFLINE |
| Thử lại lặp vô tận | Vòng fallback tự chạy không giới hạn | Hữu hạn ứng viên; BLOCKED có UI xử lý | Cả checkpoint và entry đều hỏng |
| Vệt hình ảnh kéo dài khi teleport | Lịch sử nội suy vẫn thuộc vị trí cũ | Reset lịch sử phù hợp backend sau đặt | Teleport qua khoảng cách lớn |
| Âm thanh tưới cũ vẫn phát | Không có owner/handle theo đời | Dừng đúng nhóm tài nguyên của lượt cũ | Thử lại khi loop đang phát |
| Huy hiệu hoặc phụ đề bị mất | Reset toàn bộ hồ sơ thay vì phần lượt | Tách transient, checkpoint và settings | Đổi cài đặt trước khi thử lại |
| Xác nhận tải cảnh cũ mở lại cảnh đã đóng | Chưa vô hiệu hóa phiên cảnh | Đổi epoch, xóa pending và bỏ receipt cũ | Đóng trong RESTORING |
| Hai lần cleanup trả trùng phần tử pool | Gỡ owner không idempotent | Đánh dấu đã release và kiểm lease | Cleanup từ callback và close |
| Giao diện báo đã lưu nhưng lần sau mất checkpoint | Đồng nhất RAM với lưu bền vững | Báo trạng thái ghi thực, xử lý lỗi riêng | Mô phỏng lưu bị từ chối |

Để tìm nguyên nhân, ghi các trường `tick, epoch, life, op, state, reason, anchor` tại ranh giới chuyển trạng thái. Không cần ghi toàn bộ lịch sử input cá nhân hay nội dung không phục vụ lỗi. Log vòng có giới hạn đủ cho nguyên mẫu; nếu cần xuất báo cáo, chỉ xuất phần được người dùng đồng ý.

Một log “hồi sinh thành công” chỉ có giá trị khi nó nằm sau điểm xác nhận đúng hợp đồng. Thêm timestamp vào lời báo quá sớm không làm lời báo đó đúng.

## 13. Chiến lược kiểm thử theo bất biến

Bắt đầu từ câu hỏi “điều gì không được xảy ra?” rồi biến thành assertion.

### 13.1. Bất biến trạng thái

- Ngoài `ACTIVE`, đường vào hành động chơi phải bị khóa.
- Trong `RESTORING` có tối đa một ticket đang chờ.
- `CLOSED` không quay lại `ACTIVE` do callback cũ.
- Một xác nhận đã xử lý không còn là pending hợp lệ.
- Snapshot không hợp lệ không được áp dụng một phần để “cứu” lượt.

`ACTIVE` trong mô hình là điều kiện cần, chưa đủ cho mọi hành động. Các hệ thống gameplay vẫn phải kiểm `inputArmed`, điều kiện tài nguyên và điều kiện tương tác riêng.

### 13.2. Bất biến dữ liệu

- Trạng thái tạm không tồn tại sau cleanup.
- Trạng thái lâu dài không đổi ngoài chính sách đã chọn.
- Kho và thế giới có cùng mốc snapshot.
- Vị trí và trường số luôn hữu hạn, đúng miền.
- Kế hoạch đã chuẩn bị không bị sửa qua tham chiếu bên ngoài.
- Log và bộ hiệu ứng có giới hạn; thử lại nhiều lần không làm chúng tăng theo số lượt.

Bộ kiểm thử 200 chu kỳ không đo rò rỉ bộ nhớ engine. Nó chứng minh các tập và bộ đếm được kiểm tra của mô hình giữ bất biến trong chuỗi đầu vào đó. Muốn kiểm rò rỉ âm thanh, đối tượng engine hay tài nguyên GPU phải đo các lớp tương ứng.

### 13.3. Ma trận thử tối thiểu

| Nhóm | Dữ kiện | Kết quả cần chứng minh |
|---|---|---|
| Thông thường | Checkpoint trống chỗ, receipt đúng | Một commit, một đời mới hợp lệ |
| Biên thời gian | Trước, đúng và sau deadline | Không lệch một tick |
| Sự kiện trùng | Hai shutdown, hai receipt | Không cộng tài nguyên hoặc UI trùng |
| Cũ đến muộn | Callback qua đời/op/cảnh khác | Không đổi trạng thái hiện tại |
| Dữ liệu xấu | Phiên bản sai, số lẻ, NaN, anchor mất | Dự phòng toàn gói hoặc BLOCKED |
| Thay đổi động | Chặn pad sau prepare | Không xuất hiện vào điểm thất bại |
| Backend từ chối | Lần 1 và lần 2 đều lỗi | Hữu hạn thử, có đường thoát |
| Input | Giữ nút qua khởi động | Không tự thực hiện hành động |
| Tái sử dụng | Nhiều chu kỳ cùng object | Không giữ trạng thái tạm |
| Đóng cảnh | Close lúc đang chờ/boot | Không phục hồi ngược |

Sau khi kiểm logic thuần, chạy trên engine: bật/tắt pause, đổi tốc độ dựng hình, thử chuyển cảnh trong lúc tải, dùng camera smoothing và kiểm thiết bị input thật. Hình ảnh không nhấp nháy, đọc màn hình đúng và trải nghiệm điều khiển dễ hiểu là các kiểm tra khác với assertion mô hình.

## 14. Bài thực hành

Mỗi bài dưới đây là một ca **độc lập**. Khởi tạo `new RobotLifecycle(new Garden())` cho từng bài, trừ khi đề chỉ rõ checkpoint khác. Không nối trạng thái cuối của bài trước vào bài sau. Khi gọi yêu cầu mới từ bộ điều phối, dùng lease hiện tại; callback đến muộn phải giữ lease/ticket đã nhận từ trước.

### Bài 1. Kiểm tra biên chờ và khoảng bảo vệ

Khởi tạo mặc định; pad và entry đều không bị chặn. Tại tick 40, lấy lease rồi gửi `shutdown("manual-reset", 40, lease)`. Thử `beginRestart(41)`, sau đó `beginRestart(42)` và xác nhận ticket ở tick 42. Gọi `advance(43)`. Gửi hao 20 pin ở tick 45 và tick 46 bằng lease hiện tại.

Yêu cầu: ghi kết quả từng lời gọi, pin cuối, vị trí cuối, túi hạt, thời điểm kết thúc bảo vệ và số lần phục hồi. Gửi thêm một hiệu ứng bằng lease đã giữ trước shutdown; nêu có được nhận không.

### Bài 2. Checkpoint không tương thích, điểm vào bị chặn

Checkpoint đầu vào là `{ ...snapshot(), mapVersion: 9 }` trong khi thế giới dùng phiên bản 3. Entry bị chặn, pad không bị chặn. Shutdown tại tick 0; thử chuẩn bị ở tick 2.

Tại tick 3, gỡ chặn entry và gọi `allowRetry(3)`, rồi chuẩn bị, xác nhận và `advance(4)`.

Yêu cầu: xác định trạng thái trước/sau gỡ chặn; snapshot nào được dùng; số hạt, hạt rời và cổng cuối. Có được lấy kho từ checkpoint phiên bản 9 rồi chỉ đổi vị trí sang pad không? Có được tự sửa bản checkpoint nguồn thành phiên bản 3 không?

### Bài 3. Hai ticket trong cùng một đời

Shutdown tại tick 0. Ở tick 2, chuẩn bị `p1` khi pad còn trống. Sau đó chặn pad và xác nhận `p1`. Vẫn ở tick 2, chuẩn bị `p2`. Gửi lại receipt `p1` trước, rồi receipt `p2` hợp lệ. Gọi `advance(3)`. Đóng cảnh ở tick 4, sau đó gửi lại receipt `p2` ở tick 4.

Yêu cầu: ghi `op` của mỗi ticket, kết quả các receipt, anchor cuối, số lần restore và trạng thái sau khi đóng. Giải thích vì sao chỉ dùng `life` chưa đủ.

### Bài 4. Bảo toàn cặp snapshot, không phát lại sự kiện nhặt

Checkpoint mặc định có 5 hạt trong túi và 2 hạt rời. Trước shutdown, giả sử robot đã nhặt hết nên gán `actor.seeds=7` và `world.state.looseSeeds=0`. Shutdown ở tick 0, phục hồi checkpoint pad ở tick 2.

Yêu cầu: tính tổng tài nguyên trước và sau; cho biết huy hiệu `garden-intro` có còn không. Nếu receipt cùng ticket được gửi lại, có cộng thêm hạt không? Đưa ra một cách khôi phục sai tạo tổng 9 và cách kiểm thử phát hiện nó.

### Bài 5. Danh tính đời mới và thao tác giữ nút

Giữ lease ban đầu. Shutdown tick 0, chuẩn bị/xác nhận tick 2, kích hoạt tick 3. Gửi hiệu ứng `"late"` bằng lease cũ; gửi `"ready"` bằng lease hiện tại. Gọi `armInput(false, 3)` rồi `armInput(true, 3)`.

Yêu cầu: số hiệu ứng cuối và hai kết quả nạp input. Khởi tạo thêm một bộ điều phối cảnh mới trong cùng chương trình; lease của robot vừa phục hồi có được coi là lease của bộ mới không? Giải thích vì sao callback cũ không được tự xin lease mới.

### Bài 6. Thất bại hữu hạn và reset thủ công

Shutdown tick 0. Tick 2: chuẩn bị pad, xác nhận với `backendReady=false`; chuẩn bị entry, cũng từ chối. Thử chuẩn bị thêm một lần ở tick 2. Đến tick 5 điều kiện backend đã sửa, gọi `allowRetry(5)`, chuẩn bị `p3` rồi xác nhận thành công. Gọi `advance(6)`.

Ngay tick 6 gửi reset thủ công bằng lease hiện tại, sau đó gửi lại receipt `p3`.

Yêu cầu: trạng thái khi hết hai ứng viên, số op của `p3`, điểm được chọn, khoảng bảo vệ sau kích hoạt, kết quả reset thủ công và receipt muộn. Ghi số shutdown, restore và tick sớm nhất thử lại ở cuối ca.

<details>
<summary>Đáp án và cách đối chiếu sáu bài tập</summary>

**Bài 1.** Shutdown được chấp nhận một lần. Tick 41 trả `null`; tick 42 chọn pad và commit. Tick 43 vào ACTIVE, `protectedUntil=46`. Hao pin ở 45 trả `protected`; ở 46 trả `drained`. Pin cuối 80, vị trí (2,1), túi 5, hạt rời 2, một restore. Lease trước shutdown bị từ chối. Khoảng bảo vệ là [43,46), không bao gồm tick 46.

**Bài 2.** Tick 2 không có ứng viên hợp lệ: checkpoint sai phiên bản dù pad trống, entry thì bị chặn. Kết quả BLOCKED, chưa có restore. Sau gỡ chặn và thử lại ở 3, chọn toàn gói entry; tick 4 hoạt động với túi 2, hạt rời 3, cổng đóng. Không lấy một phần dữ liệu phiên bản 9, không tự sửa nguồn. Fallback tạm trong RAM không phải một migration hoặc quyền ghi đè bản lưu.

**Bài 3.** p1 có op1; xác nhận sau chặn pad trả `retry` và cách ly pad. p2 có op2, chọn entry. Receipt op1 trả `stale` dù epoch/life vẫn cùng chu kỳ. Receipt op2 commit một lần. Sau advance, vị trí (0,0), túi 2, một restore. Close làm state CLOSED; receipt op2 tiếp theo stale. Chỉ so life sẽ không phân biệt hai lần thử phục hồi trong một đời.

**Bài 4.** Trước shutdown 7+0=7. Sau restore 5+2=7. Huy hiệu còn nguyên vì không thuộc snapshot lượt. Receipt lặp không cộng hạt vì pending đã được tiêu thụ. Cách sai là giữ túi 7 và dựng lại 2 hạt rời, tổng 9. Kiểm tra cả kho lẫn bản đồ sau mỗi chu kỳ, không chỉ nhìn số hạt trong UI. Nếu dùng entry dự phòng thay checkpoint, tổng 2+3=5 là một chính sách snapshot khác; không dùng phép so tổng giữa hai gói khác nhau để kết luận nhân đôi.

**Bài 5.** Hiệu ứng late bị từ chối; ready được nhận, tập hiệu ứng có 1 phần tử. `armInput(false,3)` là false; sau quan sát thả, `armInput(true,3)` là true. Bộ cảnh mới được epoch riêng nên không nhận lease của bộ trước. Xin lease lúc callback cũ hoàn tất là giả danh đời hiện tại từ góc nhìn hợp đồng, khiến kiểm danh tính mất tác dụng.

**Bài 6.** Hai lần từ chối cách ly lần lượt pad và entry; lần chuẩn bị tiếp theo chuyển BLOCKED và trả null. Sau allowRetry, p3 có op3 và chọn pad. Commit ở 5, active ở 6, bảo vệ [6,9). Reset thủ công ở 6 vẫn được chấp nhận; bảo vệ chỉ áp dụng cho drain. Receipt p3 muộn là stale. Cuối ca OFFLINE, shutdowns=2, restores=1, sớm nhất thử lại ở tick 8.

Sáu ca có thể được chuyển thành kiểm thử tự động; các kết quả số và nhánh chính trong đáp án đã được đối chiếu với cùng mô hình độc lập, không cộng dồn giữa các bài.

</details>

## 15. Câu hỏi tự kiểm tra

1. Nếu pin đã về 0 nhưng animation chưa kết thúc, hệ thống nào có quyền khóa điều khiển?
2. Tại sao tăng life trước cleanup hữu ích khi thao tác dừng hiệu ứng có thể phát sinh callback?
3. Vì sao epoch/life đúng vẫn chưa đủ để nhận một receipt phục hồi?
4. Checkpoint đúng schema nhưng sai mapVersion cần được xử lý như thế nào?
5. Giữ inventory hiện tại và dựng lại thế giới tại checkpoint có thể tạo lỗi gì?
6. Tại sao vào ACTIVE chưa có nghĩa phải nạp lại mọi nút đang giữ?
7. Có thể dùng khoảng bảo vệ sau xuất hiện để bỏ qua kiểm tra chỗ đặt không?
8. Assertion của backend giả chứng minh điều gì, và chưa chứng minh điều gì về engine thật?


<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Bộ điều phối vòng đời khóa điều khiển khi nhận yêu cầu hợp lệ.** Pin về 0 khiến mô hình rời ACTIVE ngay trong tick xử lý; animation chỉ phản ánh kết quả. Chờ animation có thể làm lượt vẫn nhận hành động khi hiệu ứng bị tắt hoặc thiếu tài nguyên.
2. **Tăng life trước cleanup làm callback phát sinh khi dọn trở thành callback cũ.** Dừng âm thanh hoặc trả hiệu ứng về pool có thể gọi ngược vào mã. Callback giữ lease ban đầu nên không còn khớp, thay vì chen tác dụng vào khoảng reset chưa hoàn tất.
3. **Một đời có thể có nhiều lần chuẩn bị phục hồi.** Op1 thất bại và op2 dùng điểm khác vẫn cùng epoch/life; receipt op1 không được hoàn tất op2. Cần đối chiếu cả op với đúng pending ticket, rồi tiêu thụ ticket khi commit.
4. **Coi checkpoint đó không tương thích và thử cả gói entry đã được xác minh.** Đúng schema chỉ chứng minh hình dạng dữ liệu, không chứng minh anchor hoặc trạng thái phù hợp bản đồ hiện tại. Nếu entry cũng không hợp lệ thì giữ BLOCKED; không tự sửa mapVersion hoặc trộn phần dữ liệu còn đọc được.
5. **Có thể nhân đôi hoặc làm mất tài nguyên giữa hai mốc tiến độ.** Ví dụ giữ túi 7 hạt rồi khôi phục 2 hạt rời cho tổng 9 thay vì snapshot 5+2=7. Khôi phục kho và thế giới cùng gói; kiểm cả hai, không phát lại giao dịch nhặt chỉ để dựng UI.
6. **ACTIVE xác nhận vòng đời, còn inputArmed xác nhận ranh giới thao tác mới.** Nút còn giữ qua thử lại không phải lần nhấn mới. Bộ đọc input hiện tại cần quan sát thả theo chính sách từng hành động; không dùng sự kiện thả cũ trong queue để nạp điều khiển.
7. **Không.** Khoảng [activationTick, activationTick+3) chỉ lọc hao pin môi trường trong mô hình. Nó không chứng minh robot đặt vừa, không dọn vận tốc hoặc sửa collider; điểm đặt phải được xác minh trước commit và kiểm lại khi điều kiện động thay đổi.
8. **Assertion chứng minh các bất biến của dữ liệu và chuỗi lời gọi đã chạy.** Nó kiểm ticket, deadline, fallback, tài nguyên và cleanup của mô hình RAM. Nó chưa chứng minh collider engine, rò rỉ tài nguyên thật, camera, audio, input thiết bị, pause hay trải nghiệm dễ tiếp cận; phải kiểm adapter và nguyên mẫu thật riêng.

</details>

Gợi ý tự đối chiếu: câu trả lời tốt nêu được quyền sở hữu, mốc thời gian, phạm vi danh tính và một phép kiểm chứng cụ thể. Nếu chỉ trả lời “thêm cờ boolean” hoặc “đợi animation”, hãy thử áp dụng nó vào một callback từ hai đời trước hoặc trường hợp người chơi đã tắt hiệu ứng.

Trước khi ghép vào nguyên mẫu, tự chạy ít nhất ca bình thường, ca cả hai anchor bị chặn, ca đóng cảnh khi tải, ca giữ nút và ca nhặt tài nguyên rồi thử lại nhiều lần. Sau đó xác minh trên engine rằng vận tốc, collider, camera, âm thanh và UI cùng về đúng trạng thái. Không gọi quá trình hoàn chỉnh chỉ vì tọa độ robot nhìn có vẻ đúng trong một khung hình.


## 16. Checklist nghiệm thu

- [ ] Yêu cầu ngừng hoạt động chỉ được nhận khi đúng lease và đang ACTIVE; hai yêu cầu cùng đời chỉ tạo một shutdown.
- [ ] Life được đổi trước cleanup; callback giữ lease cũ không thể tạo hiệu ứng hoặc hao pin của đời mới.
- [ ] Mỗi lần phục hồi có ticket epoch/life/op; receipt trùng, op cũ và cảnh đã đóng đều bị từ chối.
- [ ] Bảng reset ghi owner và chính sách cho vị trí, vận tốc, hành động, cooldown, hiệu ứng, input, camera, kho và thế giới.
- [ ] Túi hạt và hạt trên bản đồ khôi phục cùng snapshot; ca 7+0 trở lại 5+2, không tạo tổng 9.
- [ ] Snapshot kiểm schema, scene, mapVersion, miền số và anchor; dữ liệu sai không được áp dụng một phần hoặc ghi đè nguồn.
- [ ] Vị trí được kiểm ở prepare và commit; pad thất bại được cách ly và entry dự phòng dùng toàn bộ gói riêng.
- [ ] Khi cả hai ứng viên không dùng được, hệ thống giữ BLOCKED, không tự vòng lặp vô hạn hoặc mở input tại điểm chưa xác minh.
- [ ] BOOTING chỉ mở ACTIVE tại ranh giới đã định; các nút hành động đang giữ phải qua quy tắc thả trước khi nạp lại.
- [ ] Kiểm thử đúng biên thời gian: thử lại sớm bị chặn, bảo vệ kết thúc ở đầu mút loại trừ và reset thủ công không bị bảo vệ chặn.
- [ ] Đóng cảnh vô hiệu hóa pending ticket, dọn theo owner và giữ nguyên hồ sơ/cài đặt ngoài phạm vi reset; log và tập hiệu ứng có giới hạn.
- [ ] Sau kiểm thử mô hình, đã kiểm adapter thật về motor/collider, pause, input, camera, audio và giao diện; chưa có bằng chứng thì ghi rõ phần chưa xác minh.

## 17. Tài liệu tham khảo

Các tài liệu sau đã được đối chiếu khi soạn bài. Chúng giải thích API hoặc cơ chế nền, không xác nhận thời lượng, con số hạt, snapshot hay kiến trúc mẫu của bài. Khóa phiên bản engine phù hợp dự án trước khi áp dụng.

1. [Godot 4.5 — Node](https://docs.godotengine.org/en/4.5/classes/class_node.html): vòng đời node, xóa trì hoãn và reset physics interpolation.
2. [Godot 4.5 — Node2D](https://docs.godotengine.org/en/4.5/classes/class_node2d.html): phân biệt transform cục bộ/toàn cục khi đặt lại nhân vật.
3. [Godot 4.5 — CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html): motor nhân vật và thuộc tính vận tốc.
4. [Godot 4.5 — Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html): tác động của pause, process mode và signal.
5. [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): yêu cầu hủy các thao tác bất đồng bộ có hỗ trợ.
6. [MDN — Window.localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage): phạm vi lưu theo origin và giới hạn truy cập.
7. [Unity 6000.0 — ObjectPool<T>](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/pool/objectpool1): các ranh giới lấy/trả/hủy đối tượng, hữu ích khi gắn hợp đồng reset theo owner.

Bài này không yêu cầu dùng đồng thời Godot và Unity. Chọn engine của dự án, giữ hợp đồng dữ liệu và quyền sở hữu, rồi triển khai adapter và kiểm thử đặc thù của engine đó.
