# Hủy Actor và kiểm soát tham chiếu đến đối tượng đã kết thúc vòng đời

> **Trọng tâm bài học:** Gỡ một Actor đồng thời chấm dứt đúng quyền đọc, lịch công việc và quyền cập nhật giao diện liên quan đến phiên của nó. **Nguyên tắc cốt lõi:** Đóng quyền trước khi yêu cầu hủy, kiểm lại đối tượng tại chỗ dùng và đối chiếu mã phiên của dữ liệu đến muộn; reference còn giá trị hoặc mesh biến mất không thay cho bằng chứng cleanup.

Một bảng thông tin đang hiển thị một hiện vật. Người chơi đóng hiện vật đó, nhưng bảng vẫn giữ reference; một timer của bộ điều khiển tiếp tục đọc dữ liệu, hoặc phản hồi cũ đến sau khi người chơi đã chọn hiện vật mới. Lỗi không nằm ở việc gọi thiếu một node Destroy Actor. Vấn đề là quyền sử dụng đối tượng và quyền cập nhật giao diện chưa kết thúc cùng nhau.

Bài này xây dựng một bàn thử nhỏ bằng Blueprint, trong đó việc gỡ hiện vật, dừng công việc đang chờ, bỏ liên kết và từ chối dữ liệu cũ được kiểm tra riêng. Toàn bộ số liệu, trace và kết quả dưới đây là **dữ kiện thiết kế hoặc kết quả mong đợi**, không phải nhật ký đã chạy Unreal Engine.

## Mục tiêu học tập

Sau bài học, bạn cần làm được các việc sau:

1. Phân biệt yêu cầu hủy Actor, kết thúc phiên sử dụng trong gameplay và thu hồi bộ nhớ.
2. Xác định ai sở hữu reference, timer, binding và trạng thái hiển thị liên quan tới Actor.
3. Đóng quyền sử dụng trước khi gỡ Actor, thay vì chờ reference tự trở thành rỗng.
4. Chặn một callback cũ bằng mã phiên và danh tính đối tượng, kể cả khi đối tượng mới vẫn hợp lệ.
5. Kiểm chứng rằng đóng hai lần, đổi lựa chọn và kết thúc PIE không làm cập nhật giao diện vào đối tượng đã rời phiên.
6. Chọn weak reference trong C++ đúng mục đích, không coi weak pointer là cơ chế hủy công việc.

## 1. Bối cảnh và phạm vi

Điều kiện thực hành:

- Một dự án Blueprint thử nghiệm dùng Unreal Engine 5.6, một người chơi, chạy trên game thread.
- Một Level riêng, không dùng dữ liệu hay asset quan trọng của dự án thật.
- Biết tạo Actor Blueprint, function, custom event, struct và widget tối giản.
- Biết dùng Branch, Is Valid, Spawn Actor, Destroy Actor, timer handle và Event Dispatcher.
- Có thể xem Output Log; các chuỗi log do bài tự đặt, không phải mã lỗi chuẩn của engine.

Phạm vi không bao gồm replication, object pooling, luồng nền hoặc dịch vụ mạng thật. “Callback cũ” trong bài được tạo bằng một cấu trúc dữ liệu rồi phát lại chủ động, không cần dựng backend. Các nhánh streaming và C++ chỉ được giải thích với giới hạn rõ ràng, không thay toàn bộ fixture Blueprint.

## 2. Ba thời điểm phải tách riêng

### 2.1. Quyền sử dụng trong ứng dụng

Ứng dụng có thể quyết định “không còn hiển thị hiện vật A” trước khi Actor A biến mất. Ngay tại quyết định đó, bộ điều khiển phải ngừng chấp nhận công việc cho phiên A.

Đây là **hợp đồng do bài thiết kế**, không phải một property sẵn có của engine:

```text
Phiên A đang mở
    -> nhận lệnh đóng
    -> khóa quyền đọc và cập nhật giao diện cho phiên A
    -> dừng công việc do bộ điều khiển sở hữu
    -> bỏ binding của chính bộ điều khiển
    -> bỏ reference đang hoạt động
    -> yêu cầu hủy Actor A
```

Nếu đảo thứ tự thành “Destroy rồi đợi UI tự hiểu”, một dòng xử lý đã xếp hàng vẫn có thể mang danh tính phiên A. Đổi reference sang B cũng chưa đủ: dữ liệu A có thể là String hoặc số, hoàn toàn không còn cần dereference A để gây lỗi hiển thị.

### 2.2. Destroy và EndPlay

Destroy là yêu cầu gỡ Actor trong lúc trò chơi còn chạy. API C++ trả về trạng thái chấp nhận hủy hoặc đã được đánh dấu hủy, không phải chứng nhận vùng nhớ đã được giải phóng; trang API mô tả thao tác có tính trì hoãn. Blueprint Destroy Actor không cung cấp cùng một giao diện trả về Bool để dùng như bài C++. Không dựng một nhánh Bool giả cho node Blueprint này. [AActor::Destroy, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/Destroy?application_version=5.5)

EndPlay bao phủ nhiều đường kết thúc, như Destroy, kết thúc PIE và việc Level rời World. Vì vậy, cleanup gameplay không nên chỉ dựa vào sự kiện Destroyed. EndPlay cũng không đồng nghĩa với một lịch giải phóng bộ nhớ cố định; một số trường hợp streaming có thể giữ lại đối tượng. [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

Bài dùng EndPlay để rút quyền hoạt động và phát thông báo dữ liệu cuối. Không tiếp tục hỏi Actor đang kết thúc về widget, PlayerController hay một Actor khác cũng có thể đang teardown.

### 2.3. Thu hồi bộ nhớ

Không gọi `delete` trên Actor do engine quản lý và không ép garbage collection để sửa một lỗi ownership của UI. Việc GC diễn ra sau không cho phép gameplay tiếp tục coi đối tượng là đang hoạt động.

Một reference còn giá trị không có nghĩa phiên nghiệp vụ của đối tượng còn mở. Ngược lại, xóa reference khỏi UI không tự hủy Actor. Hai việc cần hai quyết định tường minh.

Đầu ra bài học phải chứng minh rằng **không có thao tác nghiệp vụ được chấp nhận sau khi phiên bị đóng**, thay vì chứng minh một địa chỉ bộ nhớ đã được trả về hệ điều hành.

## 3. “Không rỗng” chưa đủ để gọi đối tượng

Blueprint Is Valid kiểm tra đối tượng có thể sử dụng theo điều kiện không null và không pending kill. Node này không biết hiện vật thuộc phiên nào, UI đã đóng hay một payload còn đúng với lựa chọn hiện tại không. [Is Valid, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid?application_version=5.6)

Trong fixture, quyền đọc phải thỏa cả hai nhóm:

| Nhóm | Điều kiện do ai kiểm soát? | Câu hỏi |
|---|---|---|
| Tính hợp lệ engine | Is Valid trên reference ngay trước khi dùng | Có thể gọi đối tượng này lúc này không? |
| Tính hợp lệ phiên | Bộ điều khiển giữ ItemId, Epoch, bHasActiveItem, bEnding | Có còn được phép dùng nó cho công việc này không? |

Ví dụ:

- A vẫn tồn tại nhưng UI đã chuyển sang B: Is Valid(A) có thể đúng, payload A vẫn phải bị từ chối.
- UI nói đang mở B nhưng reference B không hợp lệ: đóng trạng thái hiển thị, không tiếp tục đọc.
- Đã đóng A nhưng một String “A: đang sẵn sàng” đến muộn: không có pointer nào để kiểm tra; phải kiểm mã phiên.
- Đã kết thúc phiên của bộ điều khiển: dù widget còn hợp lệ tạm thời, không nhận thêm payload.

**Thói quen quan trọng:** lấy reference cục bộ, kiểm tra rồi dùng trong cùng đoạn xử lý đồng bộ. Một lần Is Valid ở BeginPlay không bảo vệ mọi lần truy cập về sau. Nếu có Delay, async boundary hoặc hàng chờ giữa kiểm tra và sử dụng, phải xét lại điều kiện tại điểm tiếp tục.

Không dùng phép AND thuần Blueprint như một cách bảo đảm node getter nguy hiểm sẽ không được đánh giá. Dùng Is Valid dạng có execution flow hoặc Branch, rồi đặt lời gọi Actor trong nhánh hợp lệ. Việc nhìn thấy dây Bool nối đúng không thay cho kiểm tra đường thực thi.

## 4. Sở hữu công việc quan trọng hơn vị trí Actor

Trong bàn thử, Actor hiện vật **không có timer**. Timer cập nhật UI thuộc về một Actor bộ điều khiển vẫn sống sau khi hiện vật bị gỡ.

Tài liệu timer cho biết timer gọi vào một UObject có thể được engine hủy khi chính đối tượng nhận lời gọi bị hủy. Điều đó không có nghĩa hủy A sẽ tự dừng timer gọi vào Desk B, chỉ vì B đang giữ reference tới A. Fixture lưu handle để dừng đúng công việc mình tạo. [Gameplay Timers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6)

Lập bảng trước khi nối graph:

| Tài nguyên | Chủ sở hữu trong bài | Bắt đầu ở đâu? | Kết thúc ở đâu? |
|---|---|---|---|
| Actor hiện vật runtime | Desk quyết định vòng sử dụng | OpenItem | RetireActive hoặc kết thúc World |
| ActiveTarget reference | Desk | Spawn thành công | Đóng phiên |
| RefreshTimer handle | Desk | StartAutoRefresh | Đóng phiên hoặc Desk EndPlay |
| Binding Retiring -> HandleRetiring | Desk đăng ký trên target | OpenItem | Desk bỏ đúng handler khi chủ động đóng |
| Widget | Desk | InitializeDesk | Desk ngừng sử dụng ở EndPlay |
| Payload chờ | Desk, chỉ dữ liệu | CapturePending | Giữ để thử stale-data; quyền áp dụng phụ thuộc Epoch |
| ReadCalls | Mỗi target | Ban đầu bằng 0 | Chỉ để ghi nhận trước khi target bị gỡ |

Không “giải quyết” bằng Unbind All Events trên publisher dùng chung. Unbind đúng event mà mình đã Bind; nếu có nhiều người nghe, họ sở hữu các đăng ký khác. Đây là khác biệt có ý nghĩa thực tế khi mở rộng một bàn UI thành nhiều panel. [Binding and Unbinding Events, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6)

## 5. Quy trình đóng có thể gọi lại an toàn

### 5.1. Trạng thái của Desk

Desk giữ ba trạng thái logic:

- **Empty:** không có hiện vật hoạt động; payload không được áp dụng.
- **Active:** có đúng một target, ItemId và Epoch khớp.
- **Ending:** Desk đã bắt đầu EndPlay; không cập nhật UI hoặc mở target mới.

`Epoch` là số nguyên của phiên lựa chọn, không phải mã Actor do engine cấp. Bài tăng nó khi mở phiên mới và khi vô hiệu hóa một phiên đang mở. Không dùng tên Actor hay label trong Outliner thay cho Epoch.

Ví dụ:

```text
Khởi tạo                 Epoch = 0, Empty
Mở A                     Epoch = 1, Active A
Đóng A                   Epoch = 2, Empty
Đóng thêm lần nữa        Epoch = 2, Empty
Mở B                     Epoch = 3, Active B
Đóng B                   Epoch = 4, Empty
```

Đóng lần hai không phát sinh phiên đóng mới, không hủy thêm Actor và không tăng Epoch. Tuy nhiên, việc dừng timer handle còn sót vẫn được thực hiện như một thao tác phòng vệ có phạm vi nhỏ.

Trong ứng dụng dài hạn, chọn kiểu số và chiến lược tránh tràn phù hợp. Bàn thử vài phiên không chứng minh tính đúng đắn khi số nguyên quay vòng.

### 5.2. Luồng quyết định

```mermaid
flowchart TD
    A["Nhận thao tác hoặc payload"] --> B{"Desk đang Ending?"}
    B -- Có --> C["Từ chối, không dùng UI/target"]
    B -- Không --> D{"Đang đóng hiện vật?"}
    D -- Có --> E["Chốt bHasActiveItem=false"]
    E --> F["Tăng Epoch và dừng RefreshTimer"]
    F --> G["Giữ OldTarget cục bộ, xóa ActiveTarget"]
    G --> H{"OldTarget hợp lệ?"}
    H -- Có --> I["Bỏ đúng binding, yêu cầu Destroy"]
    H -- Không --> J["Không dereference"]
    I --> K["Hiển thị trạng thái trống"]
    J --> K
    D -- Không --> L{"Có phiên và tuple đúng?"}
    L -- Không --> M["Ghi DROP, không đổi UI"]
    L -- Có --> N{"Reference đang hoạt động hợp lệ?"}
    N -- Không --> O["Đóng view, không gọi target"]
    N -- Có --> P["Đọc hoặc áp dữ liệu đúng trách nhiệm"]
```

Sơ đồ không biểu diễn GC và không đặt giả định về frame mà bộ nhớ được thu hồi. Nó biểu diễn các cổng quyền của ứng dụng.

### 5.3. Không làm cleanup phụ thuộc vào một đối tượng đang chết

EndPlay của target gửi `ItemId` và `Ticket` đã có sẵn, không gửi yêu cầu “hãy hỏi lại tôi”. Handler của Desk so sánh các giá trị với trạng thái của mình rồi đóng view. Handler không gọi getter của target đang kết thúc.

Ở chiều ngược lại, EndPlay của Desk đặt `bEnding=true` **trước** khi xóa reference hoặc động vào binding. Bất kỳ thông báo tái nhập nào cũng gặp cổng đóng.

Không cần giả định Desk EndPlay trước target EndPlay hay ngược lại để thiết kế này an toàn:

- Desk kết thúc trước: không nhận payload, tự dừng công việc và bỏ đăng ký nếu publisher còn dùng được.
- Target kết thúc trước: thông báo dữ liệu đóng view; sau đó Desk EndPlay chỉ thực hiện cleanup đã có thể gọi lại.
- Publisher đã không hợp lệ: Desk không cố gọi Unbind lên publisher đó; vẫn xóa trạng thái của mình.

## 6. Sản phẩm mẫu: đặc tả DisplayDesk

### 6.1. Sản phẩm cần có

Tạo dưới một folder thử riêng:

| Asset | Vai trò |
|---|---|
| `ST_DisplayPayload` | Dữ liệu độc lập gồm ItemId, Epoch, Line |
| `WBP_DisplayPanel` | Chỉ hiển thị một String; không giữ Actor reference |
| `BP_RemovableDisplay` | Target có identity, trạng thái nhận đọc và thống kê ReadCalls |
| `BP_DisplayDesk` | Quản lý lựa chọn, timer, payload và UI |
| `L_DisplayDesk` | Level riêng chứa một Desk và chuỗi test |

Các tên này là quy ước của bài, không phải tên class có sẵn trong engine.

Không cần hiện vật đẹp. Một Cube trên target hoặc Text Render giúp nhận diện là đủ; không dùng thay đổi hiển thị để quyết định target có hợp lệ.

### 6.2. Dữ liệu và bất biến

```text
ST_DisplayPayload
  ItemId : String
  Epoch  : Integer
  Line   : String

BP_RemovableDisplay
  ItemId     : String, Instance Editable + Expose on Spawn
  Ticket     : Integer, Instance Editable + Expose on Spawn
  bAccepting : Boolean = true
  ReadCalls  : Integer = 0

BP_DisplayDesk
  ActiveTarget    : BP_RemovableDisplay Object Reference = None
  ActiveItemId    : String = ""
  Epoch           : Integer = 0
  bHasActiveItem  : Boolean = false
  bEnding        : Boolean = false
  Panel          : WBP_DisplayPanel Object Reference = None
  RefreshTimer   : TimerHandle
  Pending        : ST_DisplayPayload
  bPendingReady  : Boolean = false
  AppliedCount   : Integer = 0
  DroppedCount   : Integer = 0
```

Bất biến cần giữ:

1. Widget không biết target nào đang tồn tại; widget chỉ nhận chuỗi đã được Desk chấp nhận.
2. Khi `bHasActiveItem=false`, không gọi ReadSnapshot trên bất kỳ target nào.
3. Payload chỉ được áp dụng khi `ItemId` và `Epoch` đều khớp phiên hiện tại.
4. Đóng phiên phải làm payload cũ không còn được áp dụng ngay cả trước khi target được thu hồi.
5. Một function đọc snapshot thành công tăng ReadCalls đúng một lần.
6. Các đường cleanup không tạo target mới, không gửi lại yêu cầu đọc và không tăng AppliedCount.
7. Pending có thể giữ dữ liệu cũ để thử; sự tồn tại của dữ liệu không đồng nghĩa còn quyền sử dụng nó.

### 6.3. Tham số thử

- Target A dùng ItemId `A`; target B dùng `B`.
- Open không tự đọc dữ liệu.
- Luồng test xác định gọi ReadAndApply bằng execution chain, không chạy timer.
- Nhánh timer riêng dùng khoảng 0,25 giây; không giả định một số callback chính xác theo thời gian đồng hồ.
- Cả hai target được spawn ở chỗ trống, không kiểm thử collision trong bài này.
- Mỗi lượt độc lập bắt đầu bằng một phiên PIE mới, Epoch và các counter về 0.
- Không giữ Actor reference từ PIE cũ cho lượt mới.

## 7. Dựng từng phần theo trách nhiệm

Các khối sau là **đặc tả graph**, không phải cú pháp có thể dán trực tiếp vào Blueprint. Nối các execution pin theo thứ tự; ghi node và giá trị rõ ràng thay vì nhét toàn bộ vào một biểu thức pure.

### 7.1. Widget chỉ biết trình bày

Trong `WBP_DisplayPanel`:

1. Tạo một TextBlock và đặt biến `PanelText`.
2. Tạo function `SetLine(Line: String)`.
3. Chuyển String sang Text rồi gọi SetText trên đúng TextBlock.
4. Không đặt timer, Get All Actors, binding tới target hoặc logic Destroy trong widget.

Dòng ban đầu là `Không có hiện vật`. Dòng dữ liệu A là `Hiện vật A`. Dòng dữ liệu B là `Hiện vật B`.

Nếu widget bị gỡ khỏi viewport, đó không phải bằng chứng target đã bị hủy. Bài cố ý giữ hai quyết định riêng.

### 7.2. Target tạo snapshot và báo rời phiên

Tạo function `ReadSnapshot` với output `Accepted: Boolean` và `Payload: ST_DisplayPayload`:

```text
ReadSnapshot
  Nếu bAccepting == false:
    Accepted = false
    Return
  ReadCalls = ReadCalls + 1
  Payload.ItemId = ItemId
  Payload.Epoch = Ticket
  Payload.Line = "Hiện vật " + ItemId
  Accepted = true
  Return
```

Không tăng ReadCalls trong nhánh bị từ chối.

Tạo Event Dispatcher `Retiring`, có hai input:

- `RetiringItemId: String`
- `RetiringTicket: Integer`

Event Dispatcher là kênh gọi các event đã đăng ký, không phải hàng đợi bền vững hoặc cơ chế truyền dữ liệu qua phiên PIE. Trong bài, input là dữ liệu đủ để người nghe đối chiếu mà không gọi ngược publisher. [Event Dispatchers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6)

Trong Event EndPlay:

```text
bAccepting = false
Call Retiring(ItemId, Ticket)
Ghi dòng chẩn đoán bằng các biến cục bộ/sẵn có
Kết thúc, không gọi lại Desk hoặc widget qua reference khác
```

Việc phát dispatcher đã nối người nghe là đường thông báo; không đồng thời tạo thêm một lời gọi trực tiếp tới Desk. Hai đường thông báo riêng sẽ làm khó chứng minh số lần cleanup.

### 7.3. Khởi tạo Desk chủ động, không cược vào BeginPlay ordering

Tạo function `InitializeDesk`:

```text
Nếu bEnding: Return false
Nếu Panel Is Valid: Return true
Lấy PlayerController 0 trong phiên một người chơi
Nếu PlayerController không hợp lệ: Return false
Create Widget WBP_DisplayPanel, Owning Player = controller đó
Nếu widget không hợp lệ: Return false
Lưu Panel, Add to Viewport
Panel.SetLine("Không có hiện vật")
Return true
```

Không cho BeginPlay tự mở A rồi Level Blueprint cũng mở A một lần nữa. Level Blueprint gọi InitializeDesk và chỉ chạy test khi trả về true. Một function khởi tạo có thể gọi lại giúp tránh phụ thuộc vào việc Actor nào BeginPlay trước.

Nếu không tạo được widget, dừng lượt và ghi BLOCKED. Không spawn target rồi vẫn đánh dấu kiểm UI là đạt.

### 7.4. Mở một hiện vật

Tạo function `OpenItem(NewItemId: String) -> Success: Boolean`:

1. Nếu `bEnding`, trả false.
2. Nếu NewItemId rỗng, trả false và giữ nguyên lựa chọn hiện tại.
3. Gọi InitializeDesk; nếu false, trả false.
4. Gọi RetireActive với lý do `replace` để đóng phiên cũ nếu có.
5. Tăng Epoch một lần để cấp mã cho phiên mới.
6. Spawn Actor từ class BP_RemovableDisplay, truyền ItemId = NewItemId và Ticket = Epoch.
7. Dùng Is Valid dạng execution để kiểm Return Value.
8. Nếu spawn thất bại: giữ bHasActiveItem false, ActiveTarget None, ActiveItemId rỗng; Panel hiện `Không có hiện vật`; trả false.
9. Nếu thành công: lưu ActiveTarget, ActiveItemId, đặt bHasActiveItem true.
10. Bind đúng event `HandleRetiring` của Desk vào Retiring của instance vừa spawn.
11. Không tự đọc; trả true.

Epoch bị tiêu thụ trong một lần spawn thất bại là chấp nhận được. Nó là mã phiên chống nhầm lẫn, không phải số lượng hiện vật đã mở thành công.

Đặt Ticket qua pin Expose on Spawn giúp identity sẵn sàng cho logic của target. Bài không dựa vào Construction Script để tạo timer hoặc cập nhật widget.

### 7.5. Đóng view không gỡ một Actor khác

Tạo function `CloseViewOnly(Reason: String)`. Đây là cleanup dữ liệu của Desk:

```text
Clear and Invalidate Timer by Handle(RefreshTimer)
Nếu bHasActiveItem:
    bHasActiveItem = false
    Epoch = Epoch + 1
ActiveTarget = None
ActiveItemId = ""
Nếu !bEnding và Panel Is Valid:
    Panel.SetLine("Không có hiện vật")
Ghi Reason và Epoch
```

Function không Destroy Actor và không đọc thuộc tính target. Nó dùng trong nhánh target mất hợp lệ hoặc target đang EndPlay từ bên ngoài.

Không dùng CloseViewOnly làm chức năng thay thế RetireActive khi người chơi chủ động đóng một target do Desk tạo. Nếu chỉ xóa reference mà không gỡ đối tượng theo hợp đồng, Actor sẽ tiếp tục tồn tại ngoài quản lý.

### 7.6. Đóng chủ động trước khi Destroy

Tạo function `RetireActive(Reason: String)` với hai biến local `OldTarget` (target reference) và `WasActive` (Boolean):

```text
OldTarget = ActiveTarget
WasActive = bHasActiveItem

Gọi CloseViewOnly(Reason)

Nếu WasActive == false:
    Return

Nếu OldTarget không Is Valid:
    Return

Unbind Event HandleRetiring khỏi OldTarget.Retiring
Destroy Actor, Target = OldTarget
Return ngay, không gọi getter của OldTarget sau Destroy
```

Cần nối **cùng event** HandleRetiring ở Bind và Unbind, không tạo một event tương tự nhưng khác danh tính. OldTarget local chỉ giúp hoàn tất cleanup có kiểm soát; không lưu lại vào một mảng để “đợi UI dùng tiếp”.

Sau CloseViewOnly, bHasActiveItem false và Epoch đã tăng. Nếu một thông báo tái nhập xảy ra trong quá trình gỡ, cổng phiên đã đóng.

Blueprint node Destroy Actor không trả Bool theo cách dùng ở đoạn C++ API. Vì vậy, fixture kiểm hậu điều kiện ở checkpoint sau: target không còn là lựa chọn hợp lệ, không có thêm đọc, và theo dõi EndPlay khi cần. Nếu target không được gỡ như mong đợi, ghi FAIL; không mở lại quyền dùng reference cũ để che lỗi.

### 7.7. Nhận thông báo target kết thúc từ bên ngoài

Custom event `HandleRetiring(RetiringItemId, RetiringTicket)`:

```text
Nếu bEnding: Return
Nếu !bHasActiveItem: Return
Nếu RetiringItemId != ActiveItemId: Return
Nếu RetiringTicket != Epoch: Return

CloseViewOnly("target-end-play")
Return
```

Không kiểm Is Valid(target) rồi mới cho phép nhận thông báo này, vì mục đích của thông báo là **rút quyền khi target đang kết thúc**. Handler chỉ dùng scalars. Không gọi ReadSnapshot, GetActorLocation hoặc bất kỳ getter nào của publisher trong handler.

Nhánh này không cố Unbind trên Actor đang kết thúc và không gọi Destroy lại. Các reference của Desk được bỏ; target đang chịu trách nhiệm hoàn tất đường rời World của nó.

### 7.8. Đọc và áp dụng dữ liệu

Function `ReadAndApply`:

```text
Nếu bEnding hoặc !bHasActiveItem: Return
Current = ActiveTarget
Nếu Current không Is Valid:
    CloseViewOnly("invalid-target-before-read")
    Return
Call Current.ReadSnapshot
Nếu Accepted == false:
    CloseViewOnly("target-refused-read")
    Return
ReceivePayload(Payload)
```

Function `ReceivePayload(Payload)`:

```text
Nếu bEnding:
    DroppedCount += 1
    Return
Nếu !bHasActiveItem:
    DroppedCount += 1
    Return
Nếu Payload.ItemId != ActiveItemId hoặc Payload.Epoch != Epoch:
    DroppedCount += 1
    Return

Nếu ActiveTarget không Is Valid:
    CloseViewOnly("invalid-target-before-apply")
    DroppedCount += 1
    Return
Nếu Panel không Is Valid:
    CloseViewOnly("missing-panel")
    DroppedCount += 1
    Return

Panel.SetLine(Payload.Line)
AppliedCount += 1
```

ReceivePayload không đọc thêm target. Payload đã có nội dung hiển thị; kiểm reference chỉ là một cổng an toàn của phiên, không phải lý do gọi lại getter và tạo một lần đọc ngoài kế hoạch.

Nếu dữ liệu đến từ một dịch vụ thật, callback còn phải kiểm owner, lỗi dịch vụ và quyền nghiệp vụ tương ứng. Hai trường ItemId/Epoch của fixture không tự thay cho xác thực hoặc đồng bộ dữ liệu mạng.

### 7.9. Tạo phản hồi cũ một cách có kiểm soát

Function `CapturePending`:

1. Kiểm bEnding và bHasActiveItem.
2. Kiểm ActiveTarget bằng Is Valid.
3. Gọi ReadSnapshot đúng một lần.
4. Nếu Accepted, chép **Payload** sang Pending và đặt bPendingReady true.
5. Không áp UI và không lưu Actor reference trong Pending.

Function `ReplayPending`:

```text
Nếu !bPendingReady: Return
ReceivePayload(Pending)
```

Cố ý **không xóa** Pending sau phát lại trong lượt học để có thể gửi cùng dữ liệu qua các mốc. Đây là dụng cụ tạo lỗi có kiểm soát, không phải thiết kế queue production.

Không dùng Delay giữ pin reference rồi giả định đó là cách mô phỏng an toàn. Fixture cần tái hiện payload đến muộn, không cần giữ một Actor hết phiên để gọi vào nó.

### 7.10. Timer của Desk và EndPlay của Desk

Tạo custom event `AutoRefresh` chỉ gọi ReadAndApply. Tạo custom event `StartAutoRefresh` trong Event Graph để nối delegate cho timer.

StartAutoRefresh thực hiện:

1. Clear and Invalidate đúng RefreshTimer cũ.
2. Nếu bEnding hoặc không có phiên, kết thúc.
3. Set Timer by Event: event AutoRefresh, Time = 0,25, Looping = true.
4. Lưu Return Value handle vào RefreshTimer.

Nếu StartAutoRefresh được gọi hai lần, vẫn chỉ giữ một lịch cho công việc này. Không dựa vào việc một tên function giống nhau có thể xóa mọi timer ở nơi khác.

Trong Desk Event EndPlay:

```text
bEnding = true
OldTarget = ActiveTarget
Clear and Invalidate RefreshTimer
Nếu bHasActiveItem:
    bHasActiveItem = false
    Epoch += 1
ActiveTarget = None
ActiveItemId = ""

Nếu OldTarget Is Valid:
    Unbind đúng HandleRetiring của Desk

Không cập nhật Panel
Không mở hiện vật mới
Không yêu cầu Destroy Actor khác giữa teardown
```

Đường EndPlay khác RetireActive có chủ ý. Khi World đang kết thúc, Desk chỉ rút quyền và bỏ công việc của mình, không điều khiển thứ tự hủy các Actor khác.

## 8. Lượt thử xác định: dữ liệu cũ không thắng lựa chọn mới

### 8.1. Mốc R0

Trong L_DisplayDesk, đặt đúng một Desk. Level Blueprint lấy reference tới instance đó.

Bắt đầu PIE mới:

1. InitializeDesk trả true.
2. Không chạy StartAutoRefresh.
3. Panel hiện `Không có hiện vật`.
4. Epoch = 0, AppliedCount = 0, DroppedCount = 0.
5. Không có target hoạt động.

Nếu chưa đúng R0, không cộng kết quả vào một phiên trước. Dừng và khởi tạo lại lượt độc lập.

### 8.2. Chuỗi chính R1

Nối từng function bằng execution flow. Sau mỗi checkpoint, ghi tuple của Desk và counter; đọc ReadCalls của target **trước khi** gỡ nó.

| Mốc | Thao tác | Trạng thái mong đợi | Bằng chứng then chốt |
|---|---|---|---|
| R1.1 | OpenItem A | Epoch 1, Active A | Spawn thành công, Ticket A = 1 |
| R1.2 | ReadAndApply | Panel Hiện vật A, Applied 1 | ReadCalls A = 1 |
| R1.3 | CapturePending | Pending A/1, Applied vẫn 1 | ReadCalls A = 2 |
| R1.4 | RetireActive | Epoch 2, Empty | Timer dừng, ref None, panel trống |
| R1.5 | ReplayPending | Dropped 1, Applied 1 | Payload A/1 bị từ chối vì Empty |
| R1.6 | RetireActive lần hai | Epoch vẫn 2 | Không có thêm yêu cầu gỡ |
| R1.7 | OpenItem B | Epoch 3, Active B | Ticket B = 3, ReadCalls B = 0 |
| R1.8 | ReplayPending | Dropped 2, Applied vẫn 1 | Payload A/1 không được đổi panel |
| R1.9 | ReadAndApply | Panel Hiện vật B, Applied 2 | ReadCalls B = 1 |
| R1.10 | RetireActive B | Epoch 4, Empty | Ref None, panel trống, không đọc B thêm |

Kết luận R1 dựa vào dữ kiện:

- A được đọc 2 lần trước khi đóng.
- B được đọc 1 lần trước khi đóng.
- Chỉ 2 payload được áp UI.
- Cùng payload A/1 bị từ chối 2 lần ở hai hoàn cảnh khác nhau.
- Gọi đóng lần hai không tăng Epoch hoặc tạo hành động gỡ mới.
- Không cần quan sát một lần GC để kết luận quyền đọc đã kết thúc.

Đây là **bảng kỳ vọng của graph**. Không viết “PASS” vào report trước khi thực hiện và đối chiếu các checkpoint thật.

### 8.3. Phiếu đầu ra tham chiếu

```json
{
  "case": "DisplayDesk-R1",
  "baseline": "fresh PIE, auto refresh disabled",
  "expected": {
    "epoch": 4,
    "activeItem": null,
    "appliedPayloads": 2,
    "droppedPayloads": 2,
    "readsBeforeRetire": {
      "A": 2,
      "B": 1
    },
    "panelLine": "Không có hiện vật"
  },
  "observed": null,
  "status": "NOT RUN"
}
```

Phiếu không giữ object path của PIE để dùng lại. Nếu cần log đường dẫn phục vụ chẩn đoán, coi đó là chứng cứ của một lượt, không phải ID bền vững để tìm Actor ở lượt sau.

### 8.4. Vì sao thiết kế theo cách này?

1. **Widget nhận dữ liệu, không nhận Actor.** Việc hiển thị một String không tạo thêm một nơi có thể gọi vào target cũ. Mọi quyết định chấp nhận nằm trong Desk.
2. **Epoch được tăng lúc rút quyền, không chờ Destroy hoàn tất.** Payload cũ đã bị loại trước khi cần biết engine xử lý bộ nhớ ra sao.
3. **Timer thuộc Desk có handle riêng.** Bài chứng minh đúng công việc bị dừng, thay vì hy vọng hủy target sẽ dừng timer của người khác.
4. **Thông báo EndPlay chỉ mang scalars.** Người nghe đủ dữ kiện đóng view mà không hỏi một publisher đang rời phiên.
5. **Đóng chủ động và teardown khác đường.** RetireActive gỡ target do Desk quản lý trong gameplay; Desk EndPlay không tranh quyền điều khiển teardown của World.
6. **Pending cố ý giữ lại để phát lại.** Kiểm thử được cổng nhận dữ liệu, không chỉ chứng minh một queue tình cờ đã bị xóa.

Không cần chọn tất cả quyết định này cho mọi trò chơi. Nhưng nếu bỏ một quyết định, phải đưa ra một cơ chế khác bảo vệ cùng bất biến và viết lại phép kiểm tương ứng.

### 8.5. Bộ bàn giao và cổng nghiệm thu đầu-cuối

Bộ bàn giao gồm đặc tả graph ở mục 7, phiếu JSON 8.3, trace scalar của từng checkpoint R0/R1 và kết quả từng nhánh độc lập đã chọn ở mục 9. Trace ghi ít nhất lệnh, trạng thái trước/sau, ItemId, Epoch, AppliedCount, DroppedCount và bằng chứng timer/binding tương ứng. Chụp ReadCalls trước khi gỡ target; không thêm getter sau Destroy chỉ để điền report. Ảnh panel hỗ trợ kiểm nội dung hiển thị nhưng không thay bảng counter hay chứng cứ cleanup.

| Cổng | Given / Khi thực hiện | Then: kết quả cần đối chiếu | Bằng chứng và điều kiện dừng |
|---|---|---|---|
| DD-G0 | PIE mới, một Desk; gọi InitializeDesk | Thành công, Empty, Epoch 0, Applied 0, Dropped 0, panel trống | Ghi mốc R0 và phiên bản. Widget/controller không khởi tạo được thì BLOCKED, không bắt đầu R1 |
| DD-G1 | R0 hợp lệ; Open A, ReadAndApply rồi CapturePending | Active A/1, A ReadCalls 2, Applied 1, Pending A/1 chưa áp lần hai | Ghi scalars trước gỡ. Đọc thừa hoặc tự mở A từ đường khác thì FAIL và dựng lại đúng baseline |
| DD-G2 | Active A/1; RetireActive, sau đó đóng lần hai tại R1.6 | Sau đóng đầu là Empty/Epoch 2, timer đã dừng, ActiveTarget None; đóng lần hai vẫn Epoch 2 | Trace thứ tự khóa quyền trước Destroy; không suy từ việc Cube không thấy. Không đọc A để xác nhận sau gỡ |
| DD-G3 | Giữ cùng Pending A/1; phát lại ở Empty rồi ở Active B/3 | Dropped lần lượt 1 và 2, Applied vẫn 1, payload cũ không ghi đè panel | So hai cổng Empty và tuple mismatch riêng. Nếu một payload bị nhận nhầm, dừng nghiệm thu tại cổng lỗi, không xóa counter rồi báo đạt |
| DD-G4 | R1.7 mở B/3; đọc một lần rồi RetireActive B | B ReadCalls 1 trước gỡ; kết thúc Epoch 4, Empty, Applied 2, Dropped 2, panel trống | Đối chiếu đủ R1.1–R1.10 với phiếu JSON. Các giá trị khớp mới chứng minh chuỗi xác định, chưa chứng minh nhánh timer |
| DD-G5 | Một PIE mới cho nhánh timer hoặc target bị gỡ từ ngoài Desk | Cleanup đúng owner, không có lần đọc mới sau mốc đóng; payload cũ vẫn bị loại | Giữ trace riêng và trạng thái handle; không áp số callback chính xác theo đồng hồ. Không nhận được đường thông báo thực tế thì giữ FAIL/BLOCKED theo bằng chứng |
| DD-G6 | Stop PIE khi đang hoạt động; không giả định thứ tự EndPlay | Desk khóa bEnding, bỏ công việc của mình, không khởi tạo UI hay hỏi target trong teardown | Dùng log teardown của lượt đó, không lấy ảnh UI sau World kết thúc. Nhánh chưa thực hiện phải giữ NOT RUN |

Đây là bảng **expected**, không phải kết quả thực thi của bài viết. Phiếu ban đầu vẫn có observed = null và status = NOT RUN. Khi tự chạy, ghi quan sát vào report riêng, đánh giá từng cổng rồi mới kết luận trong phạm vi đã kiểm; thiếu nhánh độc lập thì nêu rõ nhánh chưa kiểm. Nếu controller/widget/spawn không đáp ứng điều kiện, dừng ở BLOCKED và giữ trace; nếu quan sát trái bất biến, ghi FAIL và sửa cổng quyền trước khi chạy lại từ PIE mới. Không ép GC, tự gọi HandleRetiring hay mở lại reference cũ để biến một thất bại thành kết quả đạt.

## 9. Các nhánh độc lập và điểm dừng

### 9.1. Target bị gỡ từ ngoài Desk

Dùng một lượt PIE mới, không cộng counter từ R1:

1. InitializeDesk, OpenItem A, ReadAndApply, CapturePending.
2. Trong một custom event thử riêng, lấy ActiveTarget vào local và gọi Destroy Actor trên local đó, **không** gọi RetireActive trước.
3. Không gọi getter target sau yêu cầu hủy.
4. Theo dõi HandleRetiring và checkpoint sau thông báo. Kỳ vọng Desk chuyển Empty, tăng Epoch từ 1 sang 2 và dừng RefreshTimer.
5. ReplayPending sau khi đã nhận dấu mốc đóng; payload A/1 phải bị từ chối.
6. Nếu thông báo không đến như thiết kế, ghi FAIL hoặc BLOCKED theo bằng chứng, không giả định đã cleanup chỉ vì mesh không còn thấy.

Không gọi handler bằng tay rồi đánh dấu đường EndPlay là đạt. Gọi tay chỉ kiểm function nhận scalars, không kiểm binding và đường teardown thực sự.

### 9.2. Timer thực sự đang chạy

Một lượt khác:

1. InitializeDesk, OpenItem A.
2. StartAutoRefresh.
3. Chờ có ít nhất một bằng chứng ReadAndApply thành công.
4. Ghi số lần đọc ngay trước đóng.
5. RetireActive.
6. Qua một khoảng quan sát dài hơn nhiều chu kỳ 0,25 giây, kiểm rằng không có lần đọc target mới và handle không còn active.
7. ReplayPending nếu đã capture trước đó; UI không được mở lại.

Không yêu cầu “đúng 4 lần đọc sau 1 giây”. Lịch frame, pause và tốc độ máy có thể ảnh hưởng số callback quan sát. Bài kiểm **không tiếp tục công việc sau đóng**, không đo đồng hồ chính xác.

Nếu một callback đã bắt đầu trước cổng đóng, log cần chỉ ra thứ tự execution. Không suy ra chạy đa luồng chỉ vì hai timestamp có cùng phần mili giây.

### 9.3. Đổi lựa chọn liên tục

Dùng ba ID A, B, C:

- Capture A/1.
- Mở B qua đúng OpenItem: A được retire trước, B có Epoch mới.
- Capture B ở phiên của nó.
- Mở C.
- Phát lại từng payload A và B.

Kỳ vọng không payload cũ nào thay dòng của C. Bài không đòi Epoch liên tiếp 1, 2, 3 cho ba lần mở, vì mỗi lần đóng cũng tiêu thụ một Epoch.

Nếu chỉ dùng ItemId và mở A lần nữa, payload A từ lần mở đầu có thể nhầm thành hợp lệ. Đó là lý do ID và Epoch là hai trường khác nhau.

### 9.4. Desk hoặc widget kết thúc

Thử Stop PIE trên một lượt timer đang chạy:

- Desk đặt bEnding trước cleanup.
- Không có graph EndPlay yêu cầu tạo widget mới.
- Không gọi Panel.SetLine từ Desk EndPlay.
- Không cố điều khiển thứ tự hủy target, Desk và PlayerController.
- Đầu ra cần kiểm lỗi teardown, không phải ảnh UI sau khi World đã ngừng.

Nếu widget bị gỡ riêng trong gameplay, quyết định sản phẩm phải rõ: tái tạo UI bằng một lệnh khởi tạo mới hay đóng view. Remove from Parent hoặc gỡ khỏi viewport không tự làm object widget mất hợp lệ, nên Is Valid không phải phép kiểm widget còn hiện hay không. Fixture đóng view khi gặp Panel không hợp lệ; nếu bổ sung nút đóng panel trong gameplay, lệnh đó phải đi qua RetireActive để gỡ target do Desk quản lý, không chỉ giấu widget rồi chờ callback. Không tự mở lại UI từ callback. [Remove from Parent, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Widget/RemovefromParent?application_version=5.6)

### 9.5. Streaming, pooling và đối tượng vẫn tồn tại

EndPlay có thể là ranh giới kết thúc phiên hoạt động mà không tương đương một lần xóa vĩnh viễn. Với streaming hoặc pooling, một reference có thể không biến mất theo suy đoán của người viết UI.

Vì vậy, `bSessionActive`, identity và generation vẫn có ích ngoài bài. Tuy nhiên, để tái kích hoạt cần một hợp đồng khởi tạo lại riêng. Không lấy cleanup ở đây rồi suy ra Actor tự trở về mặc định khi được dùng lại.

Pooling không phải là gọi Destroy rồi giữ reference để “tái sinh” theo ý muốn. Nếu lựa chọn pooling, phải thiết kế trạng thái inactive, reset tài nguyên và cấp phiên mới; đó là bước mở rộng, không thuộc kết quả R1.

## 10. Weak reference trong C++: không giữ sống, không cấp quyền

Đối với observer không sở hữu vòng đời target, `TWeakObjectPtr` phù hợp hơn một pointer mà người viết kỳ vọng sẽ giữ đối tượng tồn tại. Weak pointer cần được kiểm bằng IsValid hoặc Get rồi kiểm trước khi dùng; nó không tự hủy một công việc đang chờ và không hiểu phiên UI. Không nhầm `TWeakObjectPtr` của UObject với `TWeakPtr` dành cho cơ chế smart pointer khác. [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6), [Unreal Smart Pointer Library, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6)

Đoạn sau là helper C++ độc lập cho một observer trên game thread, không phải toàn bộ class Desk:

```cpp
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/WeakObjectPtrTemplates.h"

static bool TryReadObservedLocation(
    const TWeakObjectPtr<AActor>& Observed,
    const bool bSessionActive,
    const uint64 CallbackEpoch,
    const uint64 CurrentEpoch,
    FVector& OutLocation)
{
    if (!bSessionActive || CallbackEpoch != CurrentEpoch)
    {
        return false;
    }

    AActor* Current = Observed.Get();
    if (!IsValid(Current))
    {
        return false;
    }

    OutLocation = Current->GetActorLocation();
    return true;
}
```

Giới hạn sử dụng:

- Caller chỉ gọi trên game thread và không chèn một async boundary giữa Get và getter.
- Khi đóng phiên, caller đặt cờ phiên false, tăng generation, hủy lịch của mình và Reset weak reference đang lưu.
- Một lambda đã xếp hàng vẫn phải kiểm generation khi chạy; việc weak pointer hợp lệ không cho phép nó cập nhật lựa chọn mới.
- Helper trả false không tự xóa UI hoặc hủy Actor; caller quyết định theo hợp đồng.
- Không dùng đoạn này để truy cập UObject từ luồng nền hoặc giữ object alive trong một tác vụ dài.

Reference trong Blueprint fixture là Object Reference bình thường. Bài không gọi nó là weak reference. Điểm chung là **kiểm tại chỗ dùng và quản lý quyền phiên tường minh**; cách tham gia hệ thống GC khác nhau.

Tài liệu Unreal Object Handling cũng phân biệt raw pointer không được hệ thống theo dõi với reference được phản ánh. Không giả định mọi pointer C++ tự null hoặc mọi reference phản ánh có thể ngăn một Actor bị Destroy chủ động. [Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6)

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả cần xem | Cách sửa và phép kiểm |
|---|---|---|
| Destroy A rồi UI vẫn cập nhật | Timer gọi Desk còn sống, không phải A; lịch vẫn có thể đi vào đường đọc target cũ | Giữ handle ở Desk, clear khi đóng; kiểm không có đọc sau mốc đóng |
| Đã Is Valid ở BeginPlay nên bỏ kiểm về sau | Điều kiện cũ không bảo vệ lần dùng hiện tại; target có thể đã kết thúc trước getter tiếp theo | Kiểm lại ngay trước getter và sau mọi điểm tiếp tục bất đồng bộ |
| So reference khác None rồi gọi getter | Đối tượng có thể không còn dùng được theo engine hoặc phiên; getter vẫn bị gọi trên một quyền đã đóng | Dùng execution Is Valid cộng cổng bHasActiveItem/Epoch |
| Payload A làm UI B đổi text | Kiểm pointer không loại dữ liệu cũ đã tách khỏi Actor | Đối chiếu ItemId và Epoch trước SetLine |
| Mở A lần hai nhận nhầm payload A lần đầu | Chỉ kiểm ItemId, không có generation; dữ liệu cũ ghi đè phiên A mới dù ID giống nhau | Cấp Epoch mới và phát lại A/old để xác minh bị DROP |
| Unbind All làm panel khác không nghe nữa | Một listener dọn đăng ký của người khác | Unbind đúng handler mình sở hữu; kiểm listener đối chứng còn hoạt động |
| Getter vẫn chạy trong “nhánh không hợp lệ” | Đặt lời gọi pure trước Branch hoặc trong biểu thức đánh giá ngoài ý muốn | Tách execution flow, chỉ gọi target trong nhánh hợp lệ |
| EndPlay hỏi ngược target đang kết thúc | Cleanup tạo thêm truy cập vào đối tượng rời phiên | Gửi scalars đủ dùng; handler đóng view không dereference publisher |
| EndPlay Desk tạo lại UI | Cleanup kích hoạt đường refresh/initialize chung, tạo công việc mới giữa teardown | bEnding trước mọi thao tác, cấm khởi tạo mới trong teardown |
| CloseViewOnly làm mất dấu một Actor còn sống | Xóa reference bị nhầm với gỡ target do Desk quản lý | Dùng RetireActive cho đóng gameplay; giữ riêng đường external cleanup |
| Gọi đóng hai lần làm Epoch nhảy và log hủy lặp | Cleanup không kiểm trạng thái đã đóng | Idempotent theo bHasActiveItem; timer clear vẫn an toàn gọi lại |
| Chờ GC rồi mới bỏ UI | Trộn quyền nghiệp vụ với thời điểm giải phóng bộ nhớ; trong lúc chờ, dữ liệu cũ vẫn được nhận | Đóng quyền trước Destroy; nghiệm thu bất biến, không ép GC |
| Dùng weak pointer nhưng stale callback vẫn thắng | Weak pointer chỉ nói về target, không về phiên; một target còn hợp lệ vẫn có thể thuộc lựa chọn đã đóng | Kiểm owner và generation ngay trong callback, không capture raw target rồi dùng sau |
| Báo PASS vì mesh biến mất | Bằng chứng hình ảnh không chứng minh ref/timer/payload được xử lý | Ghi tuple, counter, binding và readback ở các checkpoint |
| Chép reference PIE cũ sang lượt mới | Trộn identity của hai World/phiên | Fresh baseline, không dùng object path hay reference runtime như ID bền |
| Dùng Destroy return Bool như đã free memory | Đọc sai API hoặc bịa output Blueprint | Kiểm giao diện node thực tế; tách chấp nhận gỡ và cleanup dữ liệu khỏi GC |

Bắt đầu khoanh vùng từ cổng sớm nhất bị phá. Nếu log cho thấy payload A/1 bị nhận vào phiên B/3, chưa cần thay GC hoặc tối ưu timer. Trước hết sửa điều kiện nhận dữ liệu.

## 12. Bài thực hành

Các bài độc lập; không cần có report từ R1 để hiểu dữ kiện.

### Bài 1: dự đoán trace đóng và mở lại cùng ID

Desk bắt đầu Empty với Epoch 0, Applied 0, Dropped 0.

1. OpenItem A.
2. ReadAndApply.
3. CapturePending.
4. RetireActive.
5. RetireActive.
6. OpenItem A.
7. ReplayPending.
8. ReadAndApply.

Không chạy timer. Mọi spawn, widget và đọc hợp lệ đều thành công.

Ghi Epoch cuối, Applied, Dropped, ReadCalls của từng instance A và dòng UI. Giải thích vì sao hai instance cùng ItemId không phải cùng phiên.

### Bài 2: sửa quyền sở hữu timer

Một Desk đặt timer 0,5 giây gọi `RefreshPanel` trên chính Desk. RefreshPanel đọc Target. Người viết hủy Target và nói timer sẽ được engine tự hủy vì Target đã hết vòng đời.

- Chỉ ra receiver thực của timer.
- Viết thứ tự đóng tối thiểu.
- Nêu một phép kiểm không phụ thuộc số callback chính xác sau 2 giây.

Không giả định timer nằm trên target và không đổi lỗi thành timer Tick.

### Bài 3: thiết kế callback không giữ Actor

Một tác vụ mô phỏng tạo kết quả `{ItemId:"B", Epoch:7, Line:"B: kết quả"}`. Khi kết quả về, Desk đang Active B ở Epoch 9.

Đề xuất ReceivePayload có các cổng đủ để từ chối kết quả mà không đọc Actor B. Sau đó nêu nơi vẫn cần Is Valid nếu một bước khác phải lấy dữ liệu trực tiếp từ Actor.

### Bài 4: cleanup có hai người nghe

Target T có hai listener: panel P và bộ đếm thống kê S. P mở rồi đóng, S vẫn cần nhận thông báo của T trong gameplay.

- P phải giữ dấu vết gì khi đăng ký?
- P được phép unbind gì?
- Cần một thử nghiệm đối chứng nào để phát hiện cleanup quá rộng?
- Nếu T đã không hợp lệ khi P cleanup, P nên làm gì với trạng thái của chính mình?

### Bài 5: chọn đường xử lý khi World kết thúc

Desk có widget W và ActiveTarget A. Người dùng Stop PIE. Không biết Desk hay A EndPlay trước.

Viết cleanup của Desk thỏa cả hai thứ tự, không tạo UI mới, không gọi getter của A trong EndPlay và không ép thứ tự Destroy Actor khác. Tách việc cần làm ngay khỏi việc không nên thực hiện.

### Bài 6: kiểm C++ weak reference

Một observer có weak reference hợp lệ tới A, nhưng `bSessionActive=false` và CallbackEpoch = CurrentEpoch.

- Helper TryReadObservedLocation nên trả gì?
- Có nên GetActorLocation chỉ để “xác nhận A còn sống” trước khi trả không?
- Nếu phiên còn active nhưng weak Get trả nullptr, caller có được giữ text “đã xác minh mới nhất” không?
- Weak reference đã thay thế việc hủy một callback đang chờ chưa?

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho sáu bài tập</summary>

**Bài 1.** Mở A đầu cấp Epoch 1; đóng tăng thành 2; đóng lần hai giữ 2; mở A mới cấp 3. ReadAndApply đầu áp một payload, CapturePending đọc instance A đầu lần hai nhưng chưa áp. Replay A/1 ở phiên A/3 bị DROP; ReadAndApply cuối áp dữ liệu A/3. Kết quả: Epoch 3, Applied 2, Dropped 1; A đầu ReadCalls 2 trước đóng, A mới ReadCalls 1; UI là Hiện vật A. ID giống nhau nhưng Epoch khác nên callback cũ không có quyền cập nhật phiên mới.

**Bài 2.** Receiver là Desk, nên việc Target bị gỡ không tự giải thích việc timer gọi Desk bị dừng. Đóng quyền đọc, tăng generation khi đang active, clear handle do Desk sở hữu, bỏ binding/reference và gỡ target theo hợp đồng. Ghi số đọc trước đóng rồi quan sát không tăng sau đóng; không cần khẳng định đúng bốn callback trong hai giây.

**Bài 3.** Kiểm Desk chưa Ending, còn phiên, ItemId khớp và Epoch khớp trước khi áp dữ liệu. B/7 bị từ chối tại so generation với B/9, không cần gọi getter. Khi một bước phải đọc Actor, lấy reference hiện tại và Is Valid ngay trước lời gọi, trong nhánh execution hợp lệ; payload hợp lệ về tuple không tự chứng minh pointer còn dùng được.

**Bài 4.** P cần biết đúng publisher instance và đúng event/handler nó đăng ký. P chỉ unbind handler của P, không Unbind All. Test đối chứng: sau khi P đóng, T phát một sự kiện mới và S vẫn tăng đúng một lần theo thiết kế. Nếu T không còn hợp lệ, P không gọi unbind lên T; vẫn khóa hoạt động, bỏ reference và dừng công việc của P.

**Bài 5.** Desk đặt bEnding true trước, clear timer handle, chốt bHasActiveItem false và tăng generation nếu có phiên, bỏ ref/ID. Nếu publisher còn dùng được thì bỏ đúng binding của Desk. Không gọi widget để dựng lại giao diện, không getter target, không ép Destroy các Actor khác giữa teardown. Nếu A kết thúc trước, thông báo scalar đã đóng view; cleanup sau đó vẫn không mở lại quyền. Nếu Desk kết thúc trước, cổng bEnding chặn mọi thông báo tới sau.

**Bài 6.** Helper trả false ngay ở cổng phiên; không cần đọc Actor để biết phiên đã đóng. Nếu weak Get null trong một phiên được cho là active, caller phải chuyển về trạng thái chưa có dữ liệu/đóng theo hợp đồng, không gắn nhãn dữ liệu cũ là mới xác minh. Weak pointer không hủy công việc; callback vẫn cần bị hủy khi có thể và tự kiểm quyền khi đến nơi.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Actor reference còn khác None không đủ để cập nhật UI?
2. Destroy Actor, EndPlay và GC khác nhau ở loại bằng chứng cần kiểm thế nào?
3. Tại sao payload chỉ gồm String vẫn có thể gây lỗi sau khi Actor nguồn bị hủy?
4. Timer receiver là Desk nhưng Target là A: ai phải clear handle khi đóng A?
5. Vì sao HandleRetiring chỉ nhận scalars, không cần hỏi lại target đang EndPlay?
6. Trong R1, vì sao mở B có Epoch 3 thay vì 2?
7. Vì sao cleanup idempotent không được đồng nghĩa với “bỏ qua mọi việc nếu reference rỗng”?
8. Weak reference bảo vệ điều gì và không bảo vệ điều gì trong quyền phiên?

<details>
<summary>Đáp án gợi ý cho tám câu tự kiểm tra</summary>

1. Reference không rỗng chưa xác nhận đối tượng usable theo engine, phiên còn mở hoặc payload khớp lựa chọn. Cần kiểm cả engine validity và hợp đồng phiên.
2. Destroy là yêu cầu gỡ; EndPlay là ranh giới cleanup gameplay ở nhiều tình huống; GC xử lý bộ nhớ về sau. Fixture chứng minh quyền đọc dừng và dữ liệu cũ bị loại, không đo thời điểm giải phóng địa chỉ.
3. String có thể tồn tại độc lập khỏi Actor. Nếu UI nhận nó vô điều kiện, dữ liệu cũ vẫn ghi đè lựa chọn mới mà không cần dereference pointer cũ.
4. Desk sở hữu timer gọi vào Desk, nên Desk clear đúng handle của mình. Không suy từ việc A bị gỡ sang việc mọi lịch ở nơi khác tự dừng.
5. Scalars đã đủ xác nhận thông báo có thuộc phiên hiện tại không. Hỏi lại publisher đang rời World tạo thêm phụ thuộc teardown không cần thiết.
6. Mở A dùng 1, đóng A dùng 2 để vô hiệu hóa, mở B dùng 3. Epoch không phải bộ đếm số target đang tồn tại.
7. Reference rỗng không chứng minh timer handle hoặc cờ phiên đã sạch. Cleanup phải chốt quyền và dừng công việc của owner; phần dereference publisher mới cần cổng hợp lệ.
8. Weak reference không giữ target sống và cho phép kiểm target còn dùng được. Nó không biết UI đã đóng, payload thuộc phiên nào hoặc tác vụ đã được hủy; generation và ownership vẫn cần thiết.

</details>

## 15. Checklist nghiệm thu

- [ ] Bắt đầu mỗi lượt bằng PIE mới; ghi phiên bản engine và map riêng.
- [ ] Widget không giữ hoặc tự tìm Actor target.
- [ ] Target nhận ItemId và Ticket theo lần spawn, không dùng label làm mã phiên.
- [ ] Mọi getter target có Is Valid tại execution point sử dụng.
- [ ] Mở một phiên không tự tạo thêm đường đọc ngoài kế hoạch.
- [ ] Đóng quyền và tăng Epoch trước khi gỡ target trong gameplay.
- [ ] Clear đúng RefreshTimer do Desk sở hữu; không dựa vào target để dừng timer của Desk.
- [ ] Unbind đúng handler, giữ được listener đối chứng khác.
- [ ] EndPlay notification chỉ mang dữ liệu đủ dùng; handler không gọi getter publisher.
- [ ] Desk EndPlay đặt bEnding trước cleanup, không tạo widget hay ép thứ tự hủy Actor khác.
- [ ] R1 khớp Applied 2, Dropped 2 và Epoch 4; A đọc 2 lần, B đọc 1 lần trước đóng.
- [ ] Đóng lần hai không tăng Epoch và không phát sinh thêm yêu cầu gỡ.
- [ ] Payload cùng ID từ phiên cũ bị từ chối khi mở lại cùng ID.
- [ ] Phân biệt expected, observed, PASS, FAIL, BLOCKED và NOT RUN trong report.
- [ ] Không tuyên bố đã kiểm GC, network, luồng nền, streaming hoặc packaged build bằng fixture PIE này.

Kết quả tốt không chỉ là một Actor biến mất. Kết quả tốt là một tập quyền, lịch công việc, liên kết và dữ liệu hiển thị được đóng đúng phạm vi, có bằng chứng và không làm ảnh hưởng người dùng khác của cùng hệ thống.

## Tài liệu tham khảo

Các trang khái niệm dùng bộ tài liệu UE 5.6. Trang API AActor::Destroy đọc được ở bản 5.5; hãy đối chiếu header và giao diện node của phiên bản đang dùng khi triển khai, không suy bản chữ ký C++ thành pin Blueprint.

- [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): ranh giới EndPlay và đường thu hồi.
- [AActor::Destroy, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/Destroy?application_version=5.5): ý nghĩa kết quả và thao tác gỡ có trì hoãn.
- [Is Valid, Blueprint API 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid?application_version=5.6): phạm vi kiểm usable của object.
- [Gameplay Timers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): receiver, timer handle và hủy lịch.
- [Binding and Unbinding Events, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): phạm vi bỏ đăng ký.
- [Event Dispatchers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): truyền dữ liệu tới người nghe.
- [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): reference không sở hữu và giới hạn dùng pointer.
- [Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): quản lý object và reference được theo dõi.
- [Remove from Parent, Blueprint API 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Widget/RemovefromParent?application_version=5.6): phân biệt gỡ widget khỏi container với tính hợp lệ của object.
- [Unreal Smart Pointer Library, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-pointers-in-unreal-engine?application_version=5.6): phân biệt smart pointer thường với hệ UObject.
