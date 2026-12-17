# Xây Component tương tác dùng chung cho cửa, bảng điều khiển và vật phẩm

> **Trọng tâm bài học:** Xây một Component tương tác dùng chung bằng hợp đồng giữa nguồn chọn mục tiêu, cổng chấp nhận và host thực hiện hành vi riêng. **Nguyên tắc cốt lõi:** khóa đúng instance và số yêu cầu, kiểm lại điều kiện tại cổng rồi đọc kết quả đồng bộ; trace trúng, offer khả dụng hoặc hình đã đổi không tự chứng minh một hành động được áp dụng đúng một lần.

## Mục tiêu học tập

Sau bài học, bạn cần:

1. Tách được ba trách nhiệm: tìm mục tiêu, quyết định có chấp nhận yêu cầu và thực hiện hành vi riêng của mục tiêu.
2. Gắn cùng một Actor Component lên cửa, bảng điều khiển và vật phẩm mà không phụ thuộc cứng vào ba lớp đó.
3. Thiết kế hợp đồng có đầu ra rõ ràng; phân biệt đã gửi thông điệp với hành động đã được áp dụng.
4. Ngăn cùng một yêu cầu làm thay đổi dữ liệu hai lần trong phạm vi phiên thử đã định nghĩa.
5. Kiểm tra từ chối, gọi lồng lại, mục tiêu không hỗ trợ và dữ liệu hiển thị sau thành công.
6. Bàn giao được graph, trạng thái và bản ghi kết quả đủ để người khác tái hiện.

## 1. Bối cảnh, phạm vi và điều kiện thực hành

Một cổng tương tác dùng lại cần chung quy tắc chấp nhận, nhưng không cần biết từng lớp cửa, bảng và vật phẩm. Bài này tách nơi chọn mục tiêu, Component giữ policy và host thực hiện hành vi qua interface.

Bàn thử là phòng triển lãm ảo một người chơi, hành động đồng bộ: cửa đổi góc minh họa, bảng đổi trạng thái, vật phẩm đánh dấu đã nhận nhưng chưa Destroy. Bảng kết quả là kỳ vọng, không phải kết quả đã chạy Unreal Engine. Chưa có mạng, lưu bền hoặc giao dịch kho đồ.

Chuẩn bị một dự án Blueprint thử riêng, một Level tên `L_InteractPortLab` và các hình khối cơ bản. Không cần asset bên ngoài, plugin, vật lý, Timeline hay mạng. Phần hướng dẫn dựa trên tài liệu Epic UE 5.6. Nếu menu khác trên phiên bản bạn dùng, tìm đúng loại Blueprint, chữ ký function và tên thuộc tính thay vì đoán theo vị trí nút.

Recipe mô tả graph Blueprint, không phải C++ biên dịch được; tên asset tự tạo không phải API có sẵn.

Phạm vi chỉ gồm một phiên cục bộ, đồng bộ trên game thread. Hai Probe trong cùng World không phải thử nhiều người chơi. Chống số lặp không thay xác nhận quyền mạng hoặc giao dịch nhận vật qua reconnect. Expected chưa phải observed; chưa có kết luận hiệu năng hoặc chất lượng build.

## 2. Tách chọn mục tiêu, cổng yêu cầu và hành vi của host

### 2.1. Ba câu hỏi khác nhau

Trace trả lời đường dò gặp Actor nào; offer mô tả khả năng hiện tại; reply xác nhận lệnh đã được xử lý thế nào. Một lời nhắc “Mở cửa” có thể cũ ngay lúc bấm, nên command phải kiểm lại. Góc cửa hoặc màu đèn không chứng minh một yêu cầu chỉ đổi dữ liệu một lần: cần requester, số yêu cầu và đúng instance.

### 2.2. Kiến trúc của InteractPortLab

Bàn thử có ba lớp trách nhiệm:

- `BPC_InteractionSource` nằm trên Actor phát yêu cầu. Nó nhận mục tiêu được chọn, kiểm danh tính và khoảng cách, phát một số yêu cầu mới rồi đọc kết quả.
- `BPC_InteractionPort` nằm trên từng host. Đây là Component tái sử dụng chính: sẵn sàng, bật/tắt, giới hạn một lần, chống lặp và chặn gọi lồng lại.
- `BPI_InteractionHost` là hợp đồng mỗi host triển khai. Nó trả đúng cổng của mình, mô tả trạng thái và thực hiện hành vi riêng.

Actor cửa không biết lớp bảng điều khiển. Component cổng cũng không biết cả hai lớp ấy. Nó chỉ biết Owner phải thực hiện đúng interface.

| Thành phần | Sở hữu dữ liệu | Không được tự làm |
|---|---|---|
| Source | Actor đang chọn; số yêu cầu kế tiếp của source | Sửa trạng thái cửa, đèn hay vật phẩm |
| Port | Trạng thái sẵn sàng; policy; bộ đếm thành công; số đã thấy theo requester | Dò camera; chuyển động cửa; ghi kho đồ |
| Host | Cửa đang mở, bảng đang hoạt động hoặc vật đã được nhận | Đổi số yêu cầu của source; tự tăng bộ đếm của Port |
| View của host | Góc mesh, text và hiển thị từ trạng thái host | Tự quyết định yêu cầu có hợp lệ |
| Harness thử | Danh sách bước; kết quả mong đợi; bản ghi | Sửa biến nội bộ để làm bảng trông đúng |

Một Actor Component không có transform riêng. Source lấy điểm đo từ Owner của nó; Port lấy Owner làm danh tính mục tiêu. Hình và collision nằm trong Scene/Primitive Component của host, không nằm trong Actor Component cổng.

### 2.3. Interface không tự chuyển vào Component

Thêm interface vào Actor không làm các Component tự nhận thông điệp. Actor triển khai resolver trả đúng biến component reference; không lấy “Component đầu tiên cùng lớp”. Source kiểm interface, Port hợp lệ và Owner khớp Actor được chọn. Interface Message có thể thất bại im lặng với object không hỗ trợ; đó không phải thành công.

## 3. Khóa hợp đồng dữ liệu trước khi nối graph

### 3.1. Enum kết quả dùng chung

Tạo Blueprint Enumeration `E_InteractionCode` với các giá trị:

| Code | Nghĩa trong bàn thử |
|---|---|
| `Applied` | Hành vi riêng được host xác nhận đã thay đổi |
| `NoTarget` | Source không còn Actor hợp lệ để chọn |
| `Unsupported` | Actor không có interface hoặc resolver không hợp lệ |
| `OutOfRange` | Vượt giới hạn khoảng cách của source |
| `NotReady` | Port chưa hoàn tất thiết lập hoặc đã đóng |
| `Busy` | Cổng đang thực hiện một yêu cầu khác |
| `InvalidRequest` | Requester không hợp lệ hoặc số yêu cầu không dương |
| `DuplicateOrStale` | Số yêu cầu không lớn hơn số đã thấy của requester này |
| `Disabled` | Policy bật/tắt của cổng đang chặn |
| `Consumed` | Cổng một lần đã có một thành công trước đó |
| `Rejected` | Host từ chối theo điều kiện riêng |
| `HostFailure` | Host không hoàn thành theo hợp đồng sau khi được gọi |

Không gộp mọi nhánh thành `false`. Nếu bảng điều khiển không đổi, người học phải phân biệt nó đang Disabled, nhận lại số cũ hay host không thể thực hiện.

Đây là mã kết quả của ứng dụng trong bài, không phải enum Unreal dựng sẵn. `Applied` không có nghĩa render, âm thanh, lưu game và mạng đều hoàn tất.

### 3.2. Ba struct nhỏ

Tạo `S_InteractionOffer`:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| `bAvailable` | Boolean | Gợi ý có thể yêu cầu tại thời điểm hỏi |
| `BlockCode` | `E_InteractionCode` | Lý do chặn, nếu có |
| `Prompt` | Text | Lời nhắc trình bày |
| `State` | Name | Trạng thái nghiệp vụ để đối chiếu |
| `AppliedCount` | Integer | Số lệnh thành công của cổng trong phiên |

Khi `bAvailable=true`, quy ước đặt `BlockCode=Applied` như một giá trị “không có lý do chặn” trong struct này; tuyệt đối không đọc riêng field ấy thành một thành công thực tế. Nếu muốn loại bỏ quy ước này, tạo enum lý do offer riêng. Bàn thử giữ một enum để số asset không tăng quá nhiều.

Tạo `S_InteractionReply`:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| `Code` | `E_InteractionCode` | Kết quả lệnh |
| `TargetId` | Name | Mã mục tiêu do cổng cấu hình |
| `RequestSerial` | Integer | Số yêu cầu đang được trả lời |
| `AppliedCount` | Integer | Bộ đếm sau xử lý |
| `State` | Name | Trạng thái host đọc được cho kết quả |
| `Detail` | Text | Giải thích ngắn |

Tạo `S_HostActionResult`:

- `bChanged`: Boolean.
- `StateAfter`: Name.
- `Detail`: Text.

`bChanged=true` có nghĩa hành động riêng đã thực sự đổi trạng thái theo hợp đồng đồng bộ. Đừng trả true chỉ vì đã bật một animation. Nếu một sản phẩm thật chờ hoàn tất hoạt ảnh hoặc yêu cầu mạng, cần giao thức bắt đầu/đang chờ/hoàn tất khác, không kéo dài giả tạo function này.

### 3.3. Ba function của interface

Tạo `BPI_InteractionHost`, thêm các function có chữ ký sau:

```text
ResolveInteractionPort()
    Output: Port : BPC_InteractionPort Object Reference

InspectHostAction(Requester : Actor Object Reference)
    Outputs:
        bAllowed : Boolean
        State : Name
        Detail : Text

ApplyHostAction(Requester : Actor Object Reference)
    Output: Result : S_HostActionResult
```

`InspectHostAction` không thay đổi dữ liệu và không đếm lần sử dụng. `ApplyHostAction` không chứa Delay, Timeline chờ hoàn tất hoặc tác vụ bất đồng bộ. Nó cũng không Destroy host trong phiên bản bài này.

Tạo Port trước với các function rỗng để kiểu reference tồn tại, tạo interface, rồi bổ sung graph Port gọi interface. Compile và Save theo từng bước khi thay chữ ký struct/interface. Nếu node cũ báo pin lệch, kiểm lại chữ ký trước khi nối dây lại; không chọn một node trùng tên nhưng khác Target.

Các interface function có output được triển khai thành function graph trên host. Nếu bạn chỉ thêm một Custom Event tên giống function mà không triển khai đúng interface, resolver vẫn không thực hiện hợp đồng đã định nghĩa.

### 3.4. Các bất biến cần giữ

1. Một Port thuộc đúng một host; resolver của host trả chính Port đó.
2. Chỉ host đổi trạng thái nghiệp vụ; chỉ Port tăng `AppliedCount`.
3. Mỗi yêu cầu được chấp nhận có đúng một kết quả trả về; thông báo dispatcher không thay kết quả.
4. `AppliedCount` chỉ tăng khi `bChanged=true`.
5. Cổng `bOneShot=true` không gọi host lần thành công thứ hai trong cùng phiên.
6. `InspectHostAction` và `QueryOffer` không mở cửa, không bật đèn và không nhận vật phẩm.
7. Source không chuyển sang mục tiêu mới giữa chừng để hoàn tất yêu cầu đang xử lý.
8. Tất cả số thứ tự và map chống lặp trong bài chỉ có giá trị trong phiên hiện tại.

## 4. Dựng BPC_InteractionPort với một đường quyết định

### 4.1. Biến và quyền ghi

Tạo Blueprint Class dựa trên Actor Component, đặt tên `BPC_InteractionPort`. Không bật Tick cho Component này.

Cấu hình ở Class Defaults hoặc trên instance:

| Biến | Kiểu | Mặc định | Cách dùng |
|---|---|---:|---|
| `TargetId` | Name | `None` | Host phải đặt mã không rỗng |
| `BasePrompt` | Text | “Tương tác” | Chỉ dữ liệu hiển thị |
| `bEnabled` | Boolean | true | Đổi bằng function có kiểm tra |
| `bOneShot` | Boolean | false | Policy cố định trong một phiên thử |

Dữ liệu runtime không cho Blueprint ngoài ghi trực tiếp:

- `bSessionReady=false`.
- `bClosed=false`.
- `bBusy=false`.
- `AppliedCount=0`.
- `HighestSerialByRequester`: Map từ Actor Object Reference sang Integer, ban đầu rỗng.
- `HostRef`: Actor Object Reference.

Cho phép getter trả snapshot; không mở setter cho `AppliedCount`, `bBusy` hoặc map. `bOneShot` không đổi khi đang chạy: thay policy giữa phiên khiến ý nghĩa bộ đếm và ca thử không còn cùng hợp đồng.

### 4.2. Thiết lập sau khi host sẵn sàng

Không suy thứ tự BeginPlay giữa nhiều Actor. Mỗi host có một Event BeginPlay của chính nó:

1. Khởi tạo trạng thái nghiệp vụ của host theo baseline.
2. Gọi function nội bộ refresh phần nhìn từ trạng thái.
3. Gọi `InteractionPort.SetupSession`.
4. Lưu kết quả sẵn sàng để harness đọc.

`SetupSession` kiểm tra:

```text
Nếu bSessionReady:
    trả true, không reset map hoặc AppliedCount
Nếu bClosed:
    trả false
Lấy Get Owner -> OwnerCandidate
Nếu OwnerCandidate không hợp lệ:
    trả false
Nếu TargetId == None:
    trả false
Nếu OwnerCandidate không thực hiện BPI_InteractionHost:
    trả false
Gọi ResolveInteractionPort trên OwnerCandidate
Nếu reference trả về không phải Self:
    trả false
HostRef = OwnerCandidate
bSessionReady = true
trả true
```

Function không tự sửa lỗi resolver hoặc lấy Port khác. Trả false là tín hiệu phải sửa cấu hình ở bản thử rồi chạy lại phiên mới.

Gọi `SetupSession` hai lần không làm vật phẩm đã tiêu thụ thành chưa tiêu thụ. Cách reset toàn bộ fixture là kết thúc PIE rồi chạy phiên mới, không gọi setup lại như một lệnh “xóa lịch sử”.

### 4.3. Quy tắc xem offer

Tạo function thông thường `QueryOffer(Requester) -> Offer`, để có exec pin rõ trong recipe. Không cần gọi mỗi frame để đếm khả năng.

Thứ tự:

1. Nếu chưa ready hoặc đã closed: `bAvailable=false, BlockCode=NotReady`.
2. Nếu requester không hợp lệ: `InvalidRequest`.
3. Nếu busy: `Busy`.
4. Nếu disabled: `Disabled`.
5. Nếu one-shot và `AppliedCount > 0`: `Consumed`.
6. Kiểm lại HostRef hợp lệ và có interface; lỗi cấu hình trả `NotReady`.
7. Gọi `InspectHostAction`.
8. Nếu host cho phép, trả available cùng prompt, state, count; nếu không, trả `Rejected` và lý do host.

Các nhánh chặn sớm có thể trả `State=None` nếu không đọc host. Đừng bịa một trạng thái nghiệp vụ khi không có nguồn hợp lệ. UI cần phân biệt “không có dữ liệu” với “cửa đóng”.

Đây là offer cho giao diện. Không gọi `ApplyHostAction` bên trong Query. Một lượt hiển thị lại lời nhắc không được tiêu thụ vật phẩm.

### 4.4. Số yêu cầu được xử lý trong phạm vi nào?

Source duy trì một số tăng dần theo từng Actor requester. Port giữ số lớn nhất đã thấy riêng cho từng requester. Một cặp `(Requester Actor, RequestSerial)` chỉ được nhận lần đầu tại cổng đó.

Ví dụ, source A gửi số 4 tới cửa rồi số 5 tới bảng. Port cửa biết A=4; Port bảng biết A=5. Source B gửi số 1 tới cửa vẫn là một yêu cầu khác. Không dùng chỉ số 1 toàn cục trên mọi source.

Với Map Find, chỉ so số nếu `Found=true`. Giá trị mặc định của output không được dùng thay cho sự tồn tại của key.

Bàn thử không cho reset bộ đếm của Source về 1 khi vẫn giữ cùng requester Actor và Port cũ. Nếu cần tạo một phiên nguồn mới, tạo requester mới hoặc thiết kế thêm session identity. Không nói map này chống lặp xuyên phiên hay xác nhận tài khoản.

### 4.5. Đường TryInteract

Tạo function thường `TryInteract(Requester, RequestSerial) -> Reply`. Lưu state trả về vào biến local trước khi gọi dispatcher; không lấy lại từ một field UI sau callback.

Sơ đồ quyết định chính:

```mermaid
flowchart TD
    A["TryInteract nhận requester và serial"] --> B{"Ready và chưa Closed?"}
    B -- Không --> R0["Trả NotReady"]
    B -- Có --> C{"Đang Busy?"}
    C -- Có --> R1["Trả Busy"]
    C -- Không --> D{"Requester hợp lệ và serial dương?"}
    D -- Không --> R2["Trả InvalidRequest"]
    D -- Có --> E{"Serial mới hơn số đã thấy?"}
    E -- Không --> R3["Trả DuplicateOrStale"]
    E -- Có --> F["Ghi serial mới và đặt Busy"]
    F --> G{"Enabled và chưa hết lượt?"}
    G -- Không --> H["Reply Disabled hoặc Consumed"]
    G -- Có --> I["Host Inspect kiểm điều kiện riêng"]
    I --> J{"Được phép?"}
    J -- Không --> K["Reply Rejected"]
    J -- Có --> L["Host Apply một lần"]
    L --> M{"Host xác nhận Changed?"}
    M -- Không --> N["Reply HostFailure"]
    M -- Có --> O["Tăng AppliedCount"]
    O --> P["Tạo Reply và phát OnApplied"]
    H --> Q["Kết thúc đường được khóa: nhả Busy"]
    K --> Q
    N --> Q
    P --> Q
    Q --> S["Trả Reply đã tạo"]
```

Đầu function dùng các Return riêng cho nhánh chưa khóa. Sau khi `bBusy=true`, mọi nhánh đi qua một function hoàn tất chung. Blueprint function có nhiều Return, nhưng nhánh nào bỏ qua nhả Busy sẽ làm cổng khóa vĩnh viễn.

Recipe chi tiết của đoạn sau khi vượt kiểm tra số:

```text
HighestSerialByRequester.Add(Requester, RequestSerial)
bBusy = true

Nếu bEnabled == false:
    tạo Reply Disabled
    đi FinishLocked
Nếu bOneShot và AppliedCount > 0:
    tạo Reply Consumed
    đi FinishLocked

Nếu HostRef không còn hợp lệ hoặc không có interface:
    tạo Reply NotReady
    đi FinishLocked

Gọi InspectHostAction trên HostRef
Nếu bAllowed == false:
    tạo Reply Rejected với State và Detail vừa đọc
    đi FinishLocked

Gọi ApplyHostAction trên đúng HostRef
Lưu Result vào local ActionResult
Nếu ActionResult.bChanged == false:
    tạo Reply HostFailure, không tăng AppliedCount
    đi FinishLocked

AppliedCount = AppliedCount + 1
Tạo local Reply Applied bằng state sau hành động
Call OnApplied(TargetId, RequestSerial, AppliedCount, StateAfter)
đi FinishLocked

FinishLocked:
    bBusy = false
    trả local Reply
```

`HighestSerialByRequester` được ghi trước nhánh Disabled, Consumed hoặc host từ chối. Vì vậy, không được gửi lại cùng số sau khi bật cổng để biến một lần đã từ chối thành một hành động mới. Ý định thử lại phải tạo số mới.

Nhánh Busy được kiểm trước khi ghi map. Nó từ chối lệnh gọi lồng ngay lúc lệnh gốc đang chạy; không âm thầm xếp hàng hay phát lại. Nếu người dùng muốn thử lại sau đó, Source tạo yêu cầu mới.

### 4.6. Giới hạn của bBusy và HostFailure

`bBusy` ở đây chặn gọi lồng trong một chuỗi function đồng bộ. Nó không phải mutex cho nhiều thread và không phải quyền truy cập máy chủ.

Callback `OnApplied` có thể gọi thử lại Port để xác nhận Busy. Trong bàn thử, callback này không được Destroy host, reset session hay thay policy. Nếu sản phẩm cần các tác vụ ấy, chốt lịch thực hiện sau khi lệnh đã kết thúc và thiết kế trạng thái đóng riêng.

`HostFailure` không tự rollback host. Hợp đồng của các host trong bài là: trước khi đổi dữ liệu, kiểm hết điều kiện; nếu trả `bChanged=false` thì chưa thay đổi. Một host vi phạm, chẳng hạn đổi biến rồi báo thất bại, phải được sửa và đối chiếu dữ liệu. Không tăng bộ đếm giả để “khớp”, cũng không tự gọi Apply thêm một lần.

### 4.7. Bật/tắt và kết thúc

Tạo `SetPortEnabled(NewValue) -> bAccepted`:

- Nếu closed, chưa ready hoặc busy: trả false, giữ nguyên.
- Ngược lại đặt `bEnabled=NewValue` và trả true.
- Không reset count, map hoặc trạng thái host.

Trong Event EndPlay của Port, đặt `bClosed=true`, `bSessionReady=false`, xóa tham chiếu/map mà cổng sở hữu khi thích hợp. Component không tạo timer nên không cần tạo một timer chỉ để làm cleanup.

Listener bên ngoài tự bỏ đúng binding của mình. Không dùng `Unbind All` để dọn một listener nếu còn listener khác. Cũng không giả định callback đã gửi trong phiên cũ là phản hồi hợp lệ cho một request mới.

## 5. Tạo ba host không cần chung lớp gameplay

### 5.1. Bộ asset và cây tối thiểu

Tạo các Actor Blueprint trực tiếp từ Actor, không kế thừa cửa sang bảng:

| Asset | Component chính | Trạng thái host |
|---|---|---|
| `BP_LabDoor` | SceneRoot, Hinge, DoorBody, QueryBox, InteractionPort | `bDoorOpen=false` |
| `BP_LabPanel` | SceneRoot, PanelBody, QueryBox, InteractionPort | `bPanelOn=false` |
| `BP_LabItem` | SceneRoot, ItemBody, QueryBox, InteractionPort | `bTaken=false` |

Thêm `BPI_InteractionHost` trong Class Settings của từng Blueprint. Resolver của từng host kéo reference `InteractionPort` từ Components tree và trả về. Không tìm bằng tên hiển thị ngoài Outliner.

Các shape Primitive dùng để query đều `Query Only` và Block Visibility; mesh hiển thị đặt No Collision trong bàn thử để không có hai kết quả nguồn khác nhau. Không Simulate Physics. Các biến thể collision thật cần bài test riêng.

Trong cả ba host, tạo function `RefreshPresentation`. Nó nhận hoặc đọc trạng thái hiện tại rồi đặt hình về giá trị xác định; không gọi TryInteract và không thay biến nghiệp vụ.

### 5.2. Cửa: đổi trạng thái, không chỉ đổi góc

Trên `BP_LabDoor`:

- Root là SceneComponent trung tính.
- Hinge gắn vào Root, relative location `(0,-50,0)` cm.
- DoorBody là Cube gắn vào Hinge, relative location `(0,50,0)` cm.
- Cube gốc cạnh 100 cm, Scale `(0.2,1,1.8)`.
- QueryBox gắn trực tiếp Root, Box Extent `(20,60,100)` cm.
- Tất cả Rotation ban đầu bằng 0; Scale Root và Hinge bằng 1.

`RefreshPresentation` đặt Hinge Relative Rotation bằng `(0,0,0)` khi đóng hoặc Yaw=90° khi mở. Dùng field Yaw trên node Make Rotator; không nhầm thứ tự tuple Rotation khi chép số. Chuyển tức thời để bàn thử tập trung vào hợp đồng, chưa kiểm tra kẹt cửa hay va chạm khi mở.

`InspectHostAction`:

- Kiểm requester hợp lệ.
- Nếu có `bDoorJammed=true` thì trả allowed=false, state vẫn Closed hoặc Open, detail “Cửa đang bị chặn trong bài thử”.
- Ngược lại allowed=true; state từ `bDoorOpen`.

`ApplyHostAction` kiểm lại requester và `bDoorJammed` trước khi đổi. Nếu hợp lệ: `bDoorOpen = NOT bDoorOpen`, refresh, trả changed=true và state tương ứng. Không dùng góc Hinge để suy ngược biến; mesh là đầu ra.

`bDoorJammed` là điều kiện host riêng cho nhánh Rejected, không thay cho `bEnabled` của Port. Hai điều kiện cho phép chỉ ra lỗi nằm ở policy chung hay nghiệp vụ riêng.

### 5.3. Bảng điều khiển: nguồn gọi giống, hành vi khác

`BP_LabPanel` dùng Cube làm bảng, Scale `(0.4,1,0.8)`. QueryBox extent `(30,60,50)`. Thêm một Cube nhỏ `StatusFlag` gắn Root, relative location `(0,0,70)`, Scale `(0.2,0.2,0.2)`.

`RefreshPresentation` đặt StatusFlag relative Z=70 khi Off và Z=100 khi On. Đầu ra khác nhau về vị trí nên có thể đọc bằng số, không phụ thuộc màu hoặc ánh sáng. Có thể thêm text “Bảng: bật/tắt”, nhưng text không phải nơi giữ trạng thái.

`InspectHostAction` trả allowed khi requester hợp lệ và `bPanelFault=false`. `ApplyHostAction` kiểm cùng điều kiện, đổi `bPanelOn`, refresh, trả changed=true. Không gọi cửa từ bảng; bàn thử cần biết một yêu cầu chỉ đổi một host.

Port của bảng đặt `TargetId=Panel_A`, `BasePrompt=Đổi trạng thái bảng`, `bOneShot=false`. Cùng một Port được dùng như ở cửa; không thêm một bool `IsPanel` bên trong Component.

### 5.4. Vật phẩm: một lần trong phiên, chưa phải kho đồ

`BP_LabItem` dùng Cube nhỏ, Scale `(0.5,0.5,0.5)`, QueryBox extent `(35,35,35)`. Port đặt `TargetId=Item_A`, `bOneShot=true`.

`InspectHostAction`:

- Nếu requester không hợp lệ: không cho phép.
- Nếu `bTaken=true`: không cho phép, state=Taken.
- Ngược lại allowed=true, state=Present.

`ApplyHostAction` kiểm lại điều kiện. Nếu hợp lệ: đặt `bTaken=true`, gọi refresh, trả changed=true, state=Taken. `RefreshPresentation` tắt Visibility của ItemBody và đặt QueryBox Collision Enabled thành No Collision khi taken; khi present thì khôi phục Query Only và đúng response của fixture.

Không Destroy Actor. Harness vẫn cần đọc Port và dữ liệu host sau lần nhận. Source giữ reference tới item có thể vẫn hợp lệ dù nó không còn hiện hoặc không còn được trace trúng.

`AppliedCount=1` là lịch sử thành công của cổng; `bTaken=true` là trạng thái nghiệp vụ của item. Hai biến không cùng quyền ghi. Trong phiên cơ bản chúng phải phù hợp: chưa nhận thì count=0; đã nhận thì count=1. Không dùng một timer tự đưa `bTaken=false` mà không thiết kế lại policy một lần và test reset.

## 6. Xây nguồn yêu cầu riêng với mục tiêu được khóa

### 6.1. BPC_InteractionSource

Tạo Actor Component `BPC_InteractionSource` với:

- `SelectedActor`: Actor reference, ban đầu None.
- `NextSerial=0`.
- `bDispatching=false`.
- `MaxDistanceCm=350`.
- `LastReply`: struct để kiểm tra.
- Không Tick trong phần test số liệu; chỉ trace khi được yêu cầu.

Gắn nó vào `BP_LabProbe`, một Actor chỉ có SceneRoot; vị trí của Owner là điểm đo. Hai Probe A và B là hai requester khác nhau, không dùng display name làm danh tính map.

Function `SetSelectedActor(Candidate)` chỉ đổi reference. Nó không thực hiện hành vi và không tự nhận item.

### 6.2. Một lần bấm không sinh hai lệnh

Tạo `TryUseSelected() -> Reply`:

1. Nếu `bDispatching=true`, trả Busy tại source, không tăng serial.
2. Đặt `bDispatching=true`.
3. Lưu `SelectedActor` vào biến local `TargetForThisCall`.
4. Tăng `NextSerial` một lần; lưu vào local `SerialForThisCall`.
5. Kiểm requester Owner hợp lệ; kiểm mục tiêu hợp lệ.
6. Kiểm Actor mục tiêu có interface; gọi resolver.
7. Kiểm Port hợp lệ và `Port.GetOwner == TargetForThisCall`.
8. Đo khoảng cách từ Owner Source đến Owner Port, so `<= MaxDistanceCm`.
9. Gọi `Port.TryInteract(OwnerSource, SerialForThisCall)` đúng một lần.
10. Lưu reply vào `LastReply`; nhả `bDispatching`; trả cùng reply.

Các nhánh lỗi đều đi qua nhả `bDispatching`. Không làm fallback “nếu bảng không trả lời thì thử cửa gần nhất” trong cùng lệnh. Chọn mục tiêu khác là một ý định mới.

Khoảng cách trong bài đo giữa hai Actor origin đã định nghĩa. Với đối tượng lớn có pivot xa hoặc nhiều điểm dùng, thay bằng điểm tương tác do hợp đồng cung cấp và viết lại ca đo. Không đổi công thức âm thầm rồi tiếp tục gọi nó là cùng test.

### 6.3. Cho phép harness phát lại để thử chống lặp

Thêm function dành riêng bàn thử `ReplayExact(Target, SavedSerial)`, gọi trực tiếp Port bằng requester hiện tại sau các kiểm danh tính, khoảng cách và guard như trên. Function này không tăng NextSerial và không được gắn vào input người dùng.

Lưu `SavedSerial` từ Reply của một lệnh thật. Replay vào đúng Port để kiểm cùng cặp identity. Đổi sang Port khác rồi thấy nó chấp nhận số ấy không chứng minh chống lặp sai: lịch sử của hai cổng là riêng.

Hết test, ngắt Replay khỏi controller; đây không phải cơ chế chống gian lận.

### 6.4. Kết nối trace mà không trộn với logic

Phần lõi dùng reference rõ ràng để kiểm hành vi trước. Sau đó thêm `SelectByTrace(Start, End)`:

- Gọi Line Trace By Channel một lần, Visibility.
- Đưa Actor của source vào Actors to Ignore; kiểm cấu hình Ignore Self của node trên phiên bản đang dùng.
- Nếu có blocking hit, dùng `Hit Actor` làm Candidate.
- Nếu không có hit, đặt SelectedActor=None, không giữ mục tiêu cũ.
- Lưu thêm Hit Component và Hit Location vào log lựa chọn nếu cần; không dùng chúng làm chấp nhận nghiệp vụ.
- Chạy resolver/offer để hiển thị, nhưng lần bấm vẫn phải đi lại đường TryUseSelected.

Một vật cản không hỗ trợ interface nằm trước cửa phải chặn lựa chọn. Không xuyên qua vật cản bằng cách tìm Actor tương tác ở phía sau rồi gọi đó là trace đầu tiên.

Vật phẩm đã nhận tắt query sẽ không được trace chọn nữa. Reference đang cache vẫn có thể trỏ tới Actor còn sống; đường TryInteract vẫn phải trả Consumed. Hai phép kiểm bổ sung nhau.

## 7. Sản phẩm mẫu InteractPortLab và baseline

### 7.1. Danh sách asset cần bàn giao

Dùng folder thử riêng `/Game/Labs/InteractPortLab`:

```text
Types/E_InteractionCode
Types/S_InteractionOffer
Types/S_InteractionReply
Types/S_HostActionResult
Contracts/BPI_InteractionHost
Components/BPC_InteractionPort
Components/BPC_InteractionSource
Actors/BP_LabDoor
Actors/BP_LabPanel
Actors/BP_LabItem
Actors/BP_LabProbe
Actors/BP_UnsupportedBlock
Actors/BP_InteractionHarness
Maps/L_InteractPortLab
```

Cây của ba host phải chỉ ra cùng asset `BPC_InteractionPort`; đây chỉ là folder thử riêng.

`BP_UnsupportedBlock` có Cube hiển thị No Collision và QueryBox extent (10,10,10) cm, Query Only/Block Visibility, không interface hay Port. Nó đối chứng “trace trúng” với “có khả năng tương tác”.

### 7.2. Vị trí và policy

Mọi Actor dưới đây Rotation=0, Scale Actor=1, không parent:

| Actor instance | Location cm | Mã cổng | Policy |
|---|---|---|---|
| `Probe_A` | (0,0,100) | Không áp dụng | Source MaxDistance=350 |
| `Probe_B` | (0,0,100) | Không áp dụng | Source riêng, serial riêng |
| `Door_A` | (200,-200,100) | Door_A | Enabled, không one-shot |
| `Panel_A` | (250,0,100) | Panel_A | Enabled, không one-shot |
| `Item_A` | (200,200,100) | Item_A | Enabled, one-shot |
| `Unsupported_A` | (150,100,100) | Không có | Không interface |

Khoảng cách Probe tới Door và Item là `sqrt(200²+200²)`, xấp xỉ 282,843 cm; tới Panel là 250 cm. Cả ba nhỏ hơn 350 cm. Đặt Unsupported lệch khỏi các đường trace chính để test reference trước; đưa nó vào đường dò chỉ ở lượt riêng.

Mỗi host BeginPlay khởi tạo dữ liệu, refresh rồi SetupSession. Harness không phát lệnh theo một Delay đoán đủ dài. Nó có function `CheckReady` được người thử gọi sau khi vào PIE; đọc ba Port ready và source hợp lệ, trả lỗi cụ thể nếu thiếu. Chỉ khi PASS mới gọi function chạy ca.

### 7.3. Đếm ở ba nơi để phát hiện nhầm

Harness giữ ba nhóm số, không làm một bộ đếm tổng duy nhất:

- `SourceIssued`: số lần TryUseSelected đã đi qua chốt tăng serial của Probe đang xét.
- `Port.AppliedCount`: số thành công tại từng mục tiêu.
- `OnAppliedObserved`: số thông báo harness nhận tại từng Port đã bind.

Host có thêm `ApplyCallCount` phục vụ diagnostic, tăng ở đầu `ApplyHostAction`. Nó không phải dữ liệu gameplay và không được Source dùng quyết định thành công. Nhánh Disabled, Consumed, Duplicate hoặc Rejected trước Apply không được tăng số này.

Bind handler cụ thể của Harness vào OnApplied của từng Port trước khi chạy ca. Ghi chính Port mà handler nhận thông tin, không tìm lại bằng TargetId. TargetId là nhãn log có thể cấu hình sai; reference mới cho biết nguồn phát trong phiên.

### 7.4. Lý do các lựa chọn

1. **Source riêng:** thay input bằng UI/test không phải sửa graph host, nhưng mọi nguồn vẫn đi qua chốt cuối.
2. **Interface có output đồng bộ:** Port không đoán thành công từ listener, không thêm Cast cho mỗi host.
3. **Requester cộng serial:** tách truyền lại một ý định khỏi một lần dùng mới, giữ hai Probe độc lập.
4. **Item chưa Destroy:** đọc được trạng thái sau nhận và kiểm reference cache; đời sống đối tượng được thử riêng.
5. **State quyết định view:** dựng lại UI không tạo lệnh mới; mỗi lượt thử bắt đầu từ baseline riêng.

## 8. Chạy sáu lượt độc lập và ghi kết quả

Mỗi R bắt đầu từ một phiên PIE mới: cửa Closed, bảng Off, item Present; mọi Port count=0; map rỗng; Source NextSerial=0; jam/fault false; harness binding đúng. Không chạy R2 nối tiếp trạng thái R1.

Bảng bên dưới là kết quả suy ra từ hợp đồng. Cột quan sát của người thực hành phải để NOT RUN cho tới khi chính họ đã kiểm tra.

### 8.1. R1: ba loại host, một đường yêu cầu

Chỉ dùng Probe_A. Mỗi dòng SetSelectedActor rồi gọi TryUseSelected, trừ dòng replay ghi rõ.

| Bước | Mục tiêu/lệnh | Serial | Code đích | Trạng thái sau | Count của cổng đích |
|---:|---|---:|---|---|---:|
| 1 | Door_A, dùng | 1 | Applied | Open | 1 |
| 2 | Panel_A, dùng | 2 | Applied | On | 1 |
| 3 | Item_A, dùng | 3 | Applied | Taken | 1 |
| 4 | Item_A, ReplayExact số 3 | 3 | DuplicateOrStale | Không đổi | 1 |
| 5 | Item_A, dùng mới | 4 | Consumed | Không đổi | 1 |
| 6 | Door_A, dùng mới | 5 | Applied | Closed | 2 |

Kết quả cuối: NextSerial của A=5, Door count=2, Panel count=1, Item count=1. Tổng thành công là 4 và tổng OnAppliedObserved là 4 nếu bindings đúng. ApplyCallCount của cửa/bảng/item lần lượt 2/1/1.

Dòng 4 bị chặn theo số trước khi kiểm one-shot. Dòng 5 có số mới nên vượt chống lặp rồi bị Consumed. Nếu cả hai trả cùng mã, kiểm lại thứ tự nhánh thay vì sửa bảng mong đợi cho hợp code sai.

### 8.2. R2: từ chối không được biến thành thành công bằng replay

Baseline mới, chỉ chọn Panel_A.

1. Gọi SetPortEnabled(false) bên ngoài lúc không busy; nó phải trả true.
2. Probe_A TryUseSelected tạo serial 1: Disabled.
3. Gọi SetPortEnabled(true): true.
4. ReplayExact serial 1: DuplicateOrStale.
5. TryUseSelected mới tạo serial 2: Applied, Panel On.
6. TryUseSelected mới tạo serial 3: Applied, Panel Off.

Cuối R2, Port count=2, ApplyCallCount=2, observed dispatcher=2, HighestSerial của A trên Panel=3. Việc tắt/bật không xóa lịch sử. Không replay để “thử lại khi đã được cho phép”; tạo ý định mới.

### 8.3. R3: điều kiện riêng và hai requester

Baseline mới. Đặt `Door_A.bDoorJammed=true` qua function diagnostic của host trước bước đầu; không sửa Port bEnabled.

| Bước | Người gửi | Lệnh | Code đích | Door state/count |
|---:|---|---|---|---|
| 1 | A | Dùng cửa, serial 1 | Rejected | Closed/0 |
| 2 | Người thử | Gỡ jam, không gửi lệnh | Không áp dụng | Closed/0 |
| 3 | A | Replay serial 1 | DuplicateOrStale | Closed/0 |
| 4 | A | Dùng cửa, serial 2 | Applied | Open/1 |
| 5 | B | Dùng cửa, serial 1 của B | Applied | Closed/2 |

Hai key trong map cuối R3 là A=2 và B=1. Không lấy max chung=2 rồi từ chối B=1. Door ApplyCallCount=2, không phải 3; Inspect từ chối ở bước 1 trước Apply.

### 8.4. R4: source không được dispatch vào đối tượng sai

Baseline mới, Probe_A. Chạy theo thứ tự:

| Bước | SelectedActor | Thay đổi bổ sung | Serial source | Code đích | Gọi Port? |
|---:|---|---|---:|---|---|
| 1 | None | Không | 1 | NoTarget | Không |
| 2 | Unsupported_A | Không | 2 | Unsupported | Không |
| 3 | Door_A | Đưa Probe_A tới (-1000,0,100) | 3 | OutOfRange | Không |
| 4 | Door_A | Đưa Probe_A về (0,0,100) | 4 | Applied | Có |

Ở bước 3, khoảng cách tới Door là `sqrt(1200²+200²)`, xấp xỉ 1216,553 cm, vượt 350. Tất cả cổng còn count=0 đến trước bước 4. Cuối lượt, Door Open/count1; NextSerial A=4. Chấp nhận số bị “nhảy” trên Port là đúng: số 1–3 chưa tới Port cửa.

Thử thêm biến thể resolver trả Port của Panel khi Actor đang chọn là Door. Source phải phát Unsupported do Owner không khớp và không gọi Apply của cả hai. Thực hiện biến thể trên bản sao Blueprint test rồi phục hồi resolver, không làm sai bản chính một cách âm thầm.

### 8.5. R5: callback quay vào cổng và gọi lại UI

Baseline mới, chọn Panel_A. Chỉ trong handler diagnostic OnApplied của Panel, thêm một lần gọi:

```text
Nếu bProbeReentry == true:
    PanelPort.TryInteract(Probe_A, 99)
    lưu Code vào NestedReplyCode
```

Không gọi qua Source trong phép kiểm này vì Source vẫn bDispatching và sẽ chặn trước Port. Mục tiêu là kiểm bBusy của cổng.

Lần TryUseSelected ngoài tạo serial 1, đổi Panel On, count=1. Handler gọi lồng phải nhận Busy; số 99 không được ghi map bởi nhánh Busy đi trước. Reply ngoài vẫn Applied với serial 1. Sau khi function kết thúc: bBusy=false, map A=1, ApplyCallCount=1, observed OnApplied=1.

Gọi `RefreshPresentation` của Panel hai lần sau đó. Panel vẫn On; count và ApplyCallCount không đổi. Việc dựng lại phần nhìn không phát lệnh gameplay.

Gỡ đường gọi lồng khỏi harness trước bàn giao tính năng; giữ bảng kết quả hoặc đoạn graph diagnostic trong mô tả test. Không gắn nó vào hệ thống sử dụng bình thường.

### 8.6. R6: chọn bằng trace và giữ chặn cuối

Baseline mới. Dùng Probe_A tại vị trí chuẩn, thực hiện các query cố định, không cần camera:

- Đường tới Panel: Start=(0,0,100), End=(300,0,100).
- Đường tới Item: Start=(0,0,100), End=(240,240,100).
- Không đặt Unsupported vào hai đường này ở lượt đầu.

Theo kích thước QueryBox, đường thứ nhất phải chọn Panel_A nếu không có vật khác chặn. Ghi Hit Actor, Hit Component, vị trí hit và mọi collision profile thực tế; nếu khác, dừng điều tra collision trước khi gửi command.

Dùng item một lần bằng Source. Sau đó trace lại đường Item: QueryBox đã No Collision, nên không được trúng Item_A theo collider đó. Để thử cổng, gán lại SelectedActor=Item_A bằng reference đã lưu, gửi số mới. Kết quả vẫn Consumed, dù Actor còn hợp lệ.

Ở nhánh riêng từ baseline mới, đặt Unsupported_A tại (125,0,100) giữa Probe và Panel. QueryBox của nó phải Block Visibility. Single trace chọn Unsupported, Source trả Unsupported và Panel vẫn Off/count0. Không tự bỏ qua vật cản chỉ vì nó không có interface.

## 9. Bằng chứng và điều kiện hoàn thành

### 9.1. Dữ liệu mỗi dòng

Ghi một hàng cho mỗi yêu cầu:

```text
RunId, Step, RequesterPath, TargetPath, TargetId,
RequestSerial, SelectedAtDispatch, DistanceCm,
Code, StateBefore, StateAfter, AppliedCount,
ApplyCallCount, OnAppliedObserved, ActualStatus
```

`RequesterPath` và `TargetPath` giúp phân biệt instance trong phiên. Chúng không phải mã người dùng hay khóa lưu bền. Nếu gửi log ra ngoài nhóm, bỏ tên máy, đường dẫn cá nhân hoặc thông tin không cần thiết.

Với nhánh không có mục tiêu, ghi target trống và lý do; đừng điền Door_A vì đó là đối tượng người thử dự định nhìn. Với HostFailure, lưu cả trạng thái trước/sau thực tế và dừng kết luận, vì cổng không chứng minh rollback.

### 9.2. Manifest tham chiếu đã điền

Mẫu dưới đây lưu kỳ vọng của R1, không làm giả kết quả chạy:

```json
{
  "fixture": "InteractPortLab",
  "scope": "single-player synchronous local session",
  "run": "R1",
  "assetRoot": "/Game/Labs/InteractPortLab",
  "mapPackage": "/Game/Labs/InteractPortLab/Maps/L_InteractPortLab",
  "start": {
    "door": "Closed",
    "panel": "Off",
    "item": "Present",
    "sourceSerial": 0,
    "portCounts": [0, 0, 0]
  },
  "expectedEnd": {
    "door": "Closed",
    "panel": "On",
    "item": "Taken",
    "sourceSerial": 5,
    "portCounts": [2, 1, 1],
    "applyCalls": [2, 1, 1],
    "observedAppliedEvents": [2, 1, 1]
  },
  "expectedIndependentRuns": {
    "R2": {"panel": "Off", "sourceSerialA": 3, "panelCount": 2, "panelApplyCalls": 2, "panelMapA": 3, "replayCode": "DuplicateOrStale"},
    "R3": {"door": "Closed", "doorCount": 2, "doorApplyCalls": 2, "doorMapA": 2, "doorMapB": 1},
    "R4": {"door": "Open", "doorCount": 1, "sourceSerialA": 4, "preDispatchCodes": ["NoTarget", "Unsupported", "OutOfRange"]},
    "R5": {"panel": "On", "panelCount": 1, "panelApplyCalls": 1, "panelMapA": 1, "nestedCode": "Busy", "busyAfterReturn": false},
    "R6Main": {"item": "Taken", "itemCount": 1, "cachedReferenceCode": "Consumed", "itemQueryAfterTake": "No Collision"},
    "R6BlockerFreshBaseline": {"candidate": "Unsupported_A", "code": "Unsupported", "panel": "Off", "panelCount": 0}
  },
  "observedEnd": null,
  "observedIndependentRuns": null,
  "runStatus": {"R1": "NOT RUN", "R2": "NOT RUN", "R3": "NOT RUN", "R4": "NOT RUN", "R5": "NOT RUN", "R6Main": "NOT RUN", "R6BlockerFreshBaseline": "NOT RUN"},
  "executionStatus": "NOT RUN",
  "limits": [
    "no persistent inventory",
    "no server authorization",
    "no asynchronous action completion",
    "no actual Unreal execution claimed by this document"
  ]
}
```

Các phần `expected` chỉ tổng hợp kết quả suy ra từ recipe. Điền `observed` bằng từng hàng log/ảnh graph thực tế, không sao chép kỳ vọng làm bằng chứng. R2–R6 và nhánh vật cản R6 phải có phiên baseline riêng như mục 8; giữ log thiếu ở trạng thái NOT RUN hoặc BLOCKED. Không dùng một JSON có tổng đúng để thay các bước từ chối, resolver và collision.

### 9.3. Mười hai điều kiện chấp nhận

| Mã | Given: đầu vào/điều kiện | When: thao tác kiểm | Then: bằng chứng bắt buộc |
|---|---|---|---|
| IP-01 | Ba host của mục 5 trong fixture | Kiểm asset Component của từng host và graph Port | Cùng `BPC_InteractionPort`; không Cast theo Door/Panel/Item trong phần dùng chung |
| IP-02 | Mục tiêu và Port đang được chọn | Gọi resolver, đọc reference và `Port.GetOwner` | Port hợp lệ, Owner đúng Actor; biến thể Door trả Port của Panel bị Unsupported trước Apply |
| IP-03 | Source có selection trước lệnh | Dispatch rồi đối chiếu path đã khóa | Chỉ `TargetForThisCall` nhận command; không thử host khác trong cùng lệnh |
| IP-04 | Baseline mới, ba host chưa đổi | Gọi QueryOffer nhiều lần rồi đọc lại | State, count và ApplyCallCount giữ nguyên; offer không thay lời xác nhận của command |
| IP-05 | R1 baseline mới và đủ binding | Chạy đúng sáu bước mục 8.1 | Closed/On/Taken; count, ApplyCallCount và OnAppliedObserved = 2/1/1; Source A=5 |
| IP-06 | Panel R2 đã nhận serial1 lúc Disabled | Bật lại, replay1 rồi phát số mới | Replay1 DuplicateOrStale; chỉ số2,3 được Apply; cuối Off/count2/mapA3 |
| IP-07 | Item đã Applied một lần | Replay số cũ và dùng số mới theo R1 | Cũ DuplicateOrStale, mới Consumed; item Taken/count1, Apply không tăng |
| IP-08 | R2 disabled hoặc R3 cửa jam | Gửi yêu cầu mới lúc chặn | Disabled hoặc Rejected đúng nhánh; không tăng ApplyCallCount; không tự retry hay đổi bảng kỳ vọng |
| IP-09 | Cửa R3 có A=2 trong map | B gửi serial1 của B sau khi gỡ jam | B được xử lý độc lập; cuối Closed/count2, mapA2/mapB1 |
| IP-10 | Panel R5 có callback diagnostic | Gửi lệnh ngoài và nested99; refresh hai lần | Nested Busy, ngoài Applied; mapA1/count1/Apply1, Busy=false sau Return; refresh không mutation |
| IP-11 | R4/R6 baseline và collision đã ghi | Kiểm None, Unsupported, xa; rồi hai tuyến trace và nhánh vật cản riêng | Lý do khớp mục 8; không mutation trước dispatch hợp lệ; item cache vẫn Consumed; blocker không bị bỏ qua |
| IP-12 | Từng R có kỳ vọng, danh tính và log riêng | Lưu, mở lại đúng graph/map rồi kiểm bộ bàn giao | Có expected/observed cùng PASS/FAIL/BLOCKED/NOT RUN theo bằng chứng; diagnostic input/binding được gỡ đúng phạm vi |

Nếu IP-02/IP-03 fail, dừng: chưa biết lệnh đi đâu. Ghi **FAIL** nếu chạy được nhưng số liệu lệch; ghi **BLOCKED** nếu chưa đủ readiness, binding, resolver hay collision để thực hiện phép thử. Giữ phần chưa chạy là **NOT RUN**, sửa một nguyên nhân trên bản thử rồi lặp đúng lượt từ baseline; không đổi collision và logic cùng lần. HostFailure kèm state đã đổi cũng là điểm dừng, không phải lý do gọi Apply bù. Chỉ chốt bàn giao khi mọi điều kiện bắt buộc có bằng chứng đạt; expected hoàn chỉnh không tự biến thành PASS.

## 10. Ranh giới ngoài bàn thử

Interface chỉ xác nhận hợp đồng object, không xác thực tài khoản, tạo RPC hoặc trao quyền máy chủ. Nếu thêm mạng, nơi có thẩm quyền phải kiểm lại mục tiêu, range, state và giao thức yêu cầu. Bài này không triển khai mạng.

Map requester/serial chỉ tồn tại trong phiên. Nhận vật qua reconnect hoặc lưu game cần identity và chủ sở hữu giao dịch phù hợp; đừng cộng kho ở OnApplied rồi coi event là chứng cứ lưu bền.

Nếu hành động cần animation hoặc kết quả bất đồng bộ, phải có trạng thái pending, identity và xử lý callback muộn. Không giữ guard đồng bộ qua Delay rồi giả vờ vẫn có reply cuối trong function này.

Source bỏ selection hết hiệu lực; listener unbind đúng handler của mình. Map có reference thường là quyết định về vòng đời, không bảo đảm thu hồi tự động theo ý ứng dụng. Reset source về 1 khi requester và Port vẫn cũ vi phạm hợp đồng; cần session mới rõ ràng.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa và phép kiểm |
|---|---|---|
| Message im lặng, cửa không mở | Target không hỗ trợ hoặc resolver sai; gọi bị nhầm với thành công | Kiểm interface, reference và Owner; đối chứng Unsupported |
| Thêm host phải sửa Port | Cast/type-specific branch nằm ở phần chung; mỗi host mới tạo thêm đường có thể sửa lệch policy | Chuyển hành vi sang host; thêm host thứ tư mà không đổi Port |
| Lệnh vào mục tiêu cũ | Không xóa selection khi không hit hoặc đọc lại selection giữa lệnh | Khóa TargetForThisCall, ghi path tại dispatch |
| Một lần dùng đổi hai host | Phát hai command hoặc host gọi dây chuyền | Đếm SourceIssued và ApplyCallCount từng host; tháo đường thừa |
| Query nhận luôn vật | Getter chứa mutation | Tách hỏi và lệnh; Query 10 lần phải giữ Present/count0 |
| Item ẩn nhưng vẫn nhận tiếp | Chỉ tắt view/query, thiếu policy cuối | Ref cache vẫn phải nhận Consumed |
| Replay cũ thực hiện sau bật lại | Map chỉ ghi thành công hoặc SetEnabled reset lịch sử | Ghi số trước policy; R2 phải DuplicateOrStale |
| B1 bị chặn vì A2 | Max serial dùng chung mọi source | Map theo requester; R3 có hai key |
| Mọi lệnh sau đều Busy | Return sau khóa bỏ qua FinishLocked | Nối đủ nhánh nhả; thử Rejected rồi yêu cầu hợp lệ |
| Callback đổi state lần hai | Nhả Busy trước dispatcher hoặc gọi thẳng Apply | Giữ guard qua thông báo; R5 count1 |
| UI tạo lệnh ngoài hợp đồng | Widget gọi trực tiếp host, bỏ qua serial, policy và bộ đếm của cổng | UI đi qua Source; so serial với command |
| Cửa không đóng lần hai | One-shot/DoOnce áp cho mọi host | Door/Panel không one-shot; R1 bước6 Closed/count2 |
| Host báo failure nhưng đã đổi | Mutation trước validation hoặc trả sai | Lưu trước/sau, dừng và sửa host; không tự gọi bù |
| Refresh text làm đổi state | Presentation chứa Toggle | Chỉ đặt view từ state; refresh hai lần count không đổi |
| Log thiếu listener khác | Unbind All dọn quá phạm vi, làm mất bằng chứng/thông báo của bên không thuộc listener đang đóng | Bỏ đúng handler trên đúng instance |
| Serial về1 sau tạo lại UI | Widget sở hữu số thay vì Source | Source giữ serial xuyên vòng đời UI |
| Range lệch sau đổi mesh | Origin không còn đại diện điểm dùng; cùng hình ảnh nhưng lệnh bị cho phép hoặc chặn ở khoảng cách sai | Chốt điểm đo hoặc mở rộng hợp đồng và test lại |

Không retry mù với Busy/HostFailure: một trường hợp là chặn điều phối, trường hợp kia cần bằng chứng state. Tạo số mới vô hạn có thể che sự cố.

## 12. Bài thực hành

Mỗi bài dưới đây cho đủ dữ kiện riêng. Đừng lấy trạng thái cuối R1 làm đầu vào nếu đề không nói.

### Bài 1. Theo dõi số yêu cầu và policy một lần

Một Port item mới có one-shot=true, enabled=true, count=0, map rỗng. Host Present và nhận một lần thành công; mọi lời gọi đều đồng bộ; hai requester A và B là Actor hợp lệ, khác instance.

Thực hiện trực tiếp trên cùng Port: A số 7; A số 7 lần nữa; A số 8; B số 1. Không reset giữa bước. Hãy ghi Code từng bước, count cuối, số lần gọi Apply và hai giá trị map cuối. Phân biệt vì sao hai nhánh chặn sau bước đầu không đều trả cùng một mã.

### Bài 2. Sửa ranh giới dùng lại

Một nhóm viết BPC_UseAnything với biến DoorRef, PanelRef và ItemRef. Function Use lấy type enum rồi Cast và đổi biến trên host. UI gọi thẳng function Use đó; một Character khác có bản sao ba nhánh Cast.

Hãy đề xuất đúng ba vai trò thay thế, ghi nơi đặt dữ liệu trạng thái của host, nơi chọn mục tiêu và nơi trả kết quả lệnh. Chỉ ra một phép kiểm cụ thể chứng minh thêm một host mới không đòi sửa cổng dùng chung.

### Bài 3. Tính range mà không đo bằng mắt

Source ở (20,30,100), host ở (260,210,100), MaxDistance=300 cm. Không parent, cùng đơn vị cm, đo origin như fixture. Tính khoảng cách và quyết định cho phép ở nhánh source. Sau đó đổi MaxDistance thành 299 cm, còn các dữ kiện giữ nguyên.

Nêu Code mà source phải trả khi vượt giới hạn, và cho biết Port map/count có thay đổi vì một lần bị source chặn hay không. Source luôn tăng serial trước range check theo recipe của bài.

### Bài 4. Chẩn đoán failure sau mutation

Port mới chưa one-shot, count=0, enabled. Host Panel Off. Một Apply lỗi đặt Panel On rồi trả bChanged=false. Port nhận A số 1.

Dự đoán Reply, count và state thực. Vì sao không được sửa Port thành “tăng count nếu Panel đang On” hoặc tự gọi Apply thêm một lần? Viết lại thứ tự kiểm tra và mutation mà host phải thực hiện.

### Bài 5. Chọn mục tiêu và chứng cứ collision

Một single trace Visibility từ (0,0,100) đến (300,0,100) có vật cản U không interface ở X=100 và bảng P có interface ở X=250. Cả hai query collider đều Block Visibility; Source không ignore U. Các origin, ray và collider bảo đảm đường dò giao cả hai.

Hãy nêu Candidate, Code nếu người dùng yêu cầu tương tác Candidate và state của P. Tiếp đó giải thích vì sao một hàm tự tìm “Actor gần nhất có Port” phía sau U đã thay đổi hợp đồng lựa chọn. Nêu hai dữ kiện log cần ghi để phân biệt lỗi trace với lỗi host.

### Bài 6. Kiểm callback và nguồn số

Trong một lượt mới, Source A NextSerial=0 chọn cửa. Lệnh đầu qua Source. OnApplied của Port gọi trực tiếp TryInteract(A,50) trong khi Busy còn true; handler không làm gì khác. Sau khi lệnh ngoài trả về, người dùng bấm lần hai qua Source.

Hãy tính serial hai lệnh ngoài, Code của callback, số lớn nhất Port ghi cho A sau cả lượt, count cuối và trạng thái cửa khi baseline Closed. Cuối cùng nêu một thay đổi làm kết quả khác đi nếu handler gọi vào Source thay vì Port, mà không phát sinh thêm hành động thành công.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án và lý do cho Bài 1–6</summary>

**Bài 1.** A7 Applied: host chuyển Taken và count=1. A7 lặp là DuplicateOrStale vì kiểm số trước policy một lần. A8 là Consumed; B1 cũng Consumed vì B là requester mới nhưng item đã được dùng. Apply chỉ gọi một lần. Map cuối chứa A=8, B=1: các yêu cầu mới bị policy chặn vẫn đã được ghi nhận. Không xóa key A hoặc count chỉ vì sau đó có requester B.

**Bài 2.** Source chọn mục tiêu; Port giữ policy/guard/count; host giữ state và triển khai interface. Thêm host chuông giả lập, resolver/inspect/apply và dùng nguyên asset Port; kiểm graph Port không đổi và host mới nhận reply/count đúng. Đổi enum nhưng vẫn thêm Cast chưa giải quyết phụ thuộc.

**Bài 3.** Delta=(240,180,0), khoảng cách=sqrt(57.600+32.400)=300 cm. Với giới hạn 300 và phép so <=, source cho đi tiếp; chưa đủ dữ kiện để khẳng định Port sẽ Applied. Với 299, OutOfRange và không gọi Port nên map/count của Port không đổi. Serial Source vẫn tăng do đã đi qua bước phát số; lỗ hổng trong chuỗi số tại một Port không phải lỗi.

**Bài 4.** HostFailure, count0 nhưng Panel On: host vi phạm thất bại không mutation. Không suy thành công từ On vì không biết nguồn đổi; gọi thêm có thể Toggle Off. Host phải kiểm điều kiện trước, rồi đổi state/refresh và trả true. Nếu chưa rõ đã đổi đến đâu, dừng và ghi bằng chứng, không suy rollback.

**Bài 5.** Candidate=U, Code Unsupported, P không đổi. Bỏ qua U để chọn P là chính sách mới. Ghi Hit Actor/Component và TargetForThisCall/PortOwner, thêm start/end và response thực để tách lỗi truy vấn khỏi lỗi host.

**Bài 6.** Hai lệnh ngoài serial1,2; callback50 Busy trước ghi map. Cuối map A=2, count2, cửa Closed. Nếu callback gọi Source, guard bDispatching chặn ngay tại Source, không tăng số và không tới Port. Cùng số thành công nhưng vị trí từ chối khác nhau.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao DoesImplementInterface và một reference Port hợp lệ vẫn chưa đủ để coi lệnh thành công?
2. QueryOffer có available=true, nhưng TryInteract sau đó trả Disabled. Hai kết quả có mâu thuẫn không?
3. Vì sao policy một lần không nên được triển khai bằng việc tắt mesh mà không chặn trong Port?
4. Map theo requester và serial của bài bảo đảm điều gì, và không bảo đảm điều gì sau reconnect?
5. Vì sao giữ Busy qua dispatcher mà không nhả ngay sau khi host đổi trạng thái?
6. Hai host cùng TargetId nhưng khác Actor instance có được tự xem là một lịch sử chống lặp không?
7. Vì sao Apply của host không dùng Event Dispatcher làm cơ chế “hỏi tất cả listener xem có thành công”?
8. Source và Port không Tick có đồng nghĩa toàn bộ hệ tương tác không còn chi phí chạy hay không?

<details>
<summary>Đáp án tự kiểm tra 1–8</summary>

1. Hai kiểm tra đó xác nhận đường gọi/cấu hình, không xác nhận điều kiện hiện tại hoặc hành động. Cần Reply từ TryInteract và dữ liệu sau xử lý, trong đó Applied là xác nhận của host theo hợp đồng.
2. Không. Offer chỉ mô tả thời điểm hỏi; policy có thể đổi trước command. TryInteract phải kiểm lại và trả lý do hiện tại, còn UI cập nhật từ kết quả mới.
3. Mesh/collision là đầu ra và khả năng tìm thấy. Actor còn reference vẫn có thể nhận lệnh; cổng phải kiểm count/policy và host kiểm trạng thái trước mutation. Ẩn hình không phải tiêu thụ quyền.
4. Nó chặn số không mới hơn số đã thấy của cùng requester trên cùng Port trong phiên. Nó không lưu quyền nhận theo tài khoản, không đồng bộ nhiều máy và không sống qua khởi động lại.
5. Listener có thể gọi lồng trước khi chuỗi function ngoài kết thúc. Giữ Busy khiến callback không tạo lần mutation thứ hai; reply ngoài vẫn là một kết quả đã chốt. Đây là guard đồng bộ, không phải khóa thread.
6. Không. TargetId trong bài là nhãn log; mỗi instance có Port/map riêng. Cần phát hiện mã trùng để log dễ đọc, nhưng không nhập hai lịch sử chỉ vì cùng text.
7. Dispatcher phù hợp thông báo cho listener, không có cơ chế tổng hợp output đồng bộ bảo đảm một chủ sở hữu hành động. Host function có output giúp quyết định rõ trước khi phát thông báo.
8. Không. Query, input, trace, function và rendering vẫn có chi phí khi được gọi. Bài chỉ tránh polling không cần thiết cho cổng; muốn kết luận hiệu năng phải đo đúng workload và thiết bị.

</details>

## 15. Checklist nghiệm thu Component tương tác

- [ ] Ba host dùng cùng asset Port, không ba bản sao graph.
- [ ] Resolver trả đúng reference và Owner của Actor đang chọn.
- [ ] State, policy, count và serial có một chủ sở hữu ghi.
- [ ] QueryOffer lặp không đổi host/count/ApplyCallCount.
- [ ] Mọi nhánh đã khóa đều nhả Busy và bDispatching.
- [ ] R1 đủ sáu bước, bốn thành công và count2/1/1.
- [ ] R2 giữ lịch sử sau bật lại, không áp dụng replay cũ.
- [ ] R3 dùng hai requester khác reference với hai key.
- [ ] R4 ghi candidate/range và không mutation khi source chặn.
- [ ] R5 kiểm guard và refresh view không tăng count.
- [ ] R6 ghi Hit Actor/Component và response thực.
- [ ] Ngắt ReplayExact/callback lồng khỏi input thường, unbind đúng handler.
- [ ] Expected, observed và PASS/FAIL/BLOCKED/NOT RUN tách riêng.
- [ ] Ghi giới hạn cục bộ/đồng bộ/một phiên, chưa có giao dịch kho.
- [ ] Lưu, mở lại và đối chiếu graph/map trước bàn giao.

Cổng dùng lại tốt có hợp đồng nhỏ và giải thích được từng lần từ chối, không phải biết càng nhiều loại host càng tốt.

## Tài liệu tham khảo

- [Components, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): phân loại Actor/Scene/Primitive Component và phạm vi dùng lại.
- [Blueprint Interface, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-interface-in-unreal-engine?application_version=5.6): hợp đồng function giữa các loại Blueprint; interface không tự chứa state hay Component.
- [Implementing Blueprint Interfaces, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6): thêm/triển khai interface và phân biệt kiểu lời gọi, gồm Message có thể thất bại im lặng.
- [Blueprint Communication Usage, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): chọn giao tiếp trực tiếp, interface và thông báo theo nhu cầu.
- [Binding and Unbinding Events, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): bind/unbind handler và phạm vi cần cân nhắc khi dùng Unbind All.
- [Using a Single Line Trace by Channel, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-a-single-line-trace-raycast-by-channel-in-unreal-engine?application_version=5.6): lấy hit và kiểm đường trace, không thay cho chấp nhận nghiệp vụ.
- [Collision Response Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): Query Only, No Collision và response liên quan tới trace.
- [Functions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): input/output, exec và khác biệt chức năng đọc với chức năng thay đổi dữ liệu.
- [Blueprint Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu biến, reference, giá trị mặc định và phạm vi chỉnh sửa.
- [Blueprint Best Practices, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): tổ chức hành vi dùng lại và cân nhắc hướng sự kiện.
