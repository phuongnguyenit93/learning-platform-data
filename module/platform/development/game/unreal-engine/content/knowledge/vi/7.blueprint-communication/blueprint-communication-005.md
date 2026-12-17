# Chọn gọi trực tiếp, interface hoặc dispatcher theo quan hệ giữa các đối tượng

> **Trọng tâm bài học:** Chọn đường giao tiếp bằng trách nhiệm, đối tác và loại kết quả caller cần, rồi kiểm chứng trên đúng instance. **Nguyên tắc cốt lõi:** Tách command/query bắt buộc khỏi fact sau commit; reply, bản ghi và trạng thái người xem là ba mốc bằng chứng khác nhau, không tự ghép thành transaction.

## Mục tiêu học tập

Sau khi tự dựng và kiểm tra bàn thử, bạn có thể:

1. Chọn cơ chế giao tiếp bằng câu hỏi của caller, số bên nhận và mức phụ thuộc cần thiết, thay vì chọn theo màu node.
2. Dùng một Object Reference có kiểu để gọi đúng một dịch vụ cụ thể và đọc kết quả của chính lần gọi đó.
3. Dùng Blueprint Interface để yêu cầu cùng một khả năng từ hai class không chung lớp gameplay, đồng thời xử lý đối tượng không hỗ trợ.
4. Phát thông báo sau khi commit trạng thái, cho nhiều người quan sát phản ứng độc lập mà không tham gia quyết định nghiệp vụ.
5. Kết nối người quan sát vào đúng publisher instance, đọc snapshot khi vào muộn và tháo đúng binding khi rời đi.
6. Chứng minh khác biệt giữa “đối tượng đã đổi”, “bản ghi đã được lưu trong phiên” và “màn hình đã nhận thông báo” bằng các bộ đếm riêng.

Một bảng điều khiển trong bảo tàng ảo cần bật trạm, ghi thay đổi vào đúng kho và cập nhật hai người quan sát. Ba đường liên lạc có ý nghĩa khác nhau: yêu cầu hành động, nhận kết quả và thông báo fact sau commit.

Bài dùng fixture tự thiết kế RelationDesk. Mọi bảng số liệu là **kỳ vọng suy ra từ graph**, không phải báo cáo đã chạy Unreal Engine. Không có mạng, SaveGame hay kiểm thử bản đóng gói trong kết quả này.

## 1. Chốt ý định trước khi chọn cơ chế

| Ý định | Điều caller cần biết | Cơ chế phù hợp để bắt đầu |
|---|---|---|
| Yêu cầu đúng dịch vụ chịu trách nhiệm | Reference cụ thể, input và output của lời gọi | Gọi trực tiếp qua API hẹp |
| Yêu cầu khả năng chung ở nhiều loại khác nhau | Nghĩa hành vi, capability và reply | Blueprint Interface |
| Báo một sự việc đã commit | Publisher và payload; listener tùy chọn | Event Dispatcher |
| Hiển thị hiện tại khi vừa kết nối | Trạng thái tại mốc đọc | Snapshot từ đúng nguồn |
| Chờ công việc hoàn tất sau đó | Identity và giao thức hoàn tất | Không suy từ exec tiếp hay notification bất kỳ |

Epic mô tả direct communication cần reference tới đối tác, Interface dành cho khả năng chung và dispatcher dành cho các bên nghe một sự việc. Đây là căn cứ chọn thiết kế, không phải lệnh dùng một cơ chế cho toàn project. [Blueprint Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6)

“Một tới nhiều” chưa đủ để chọn dispatcher. Ra lệnh cho đúng ba trạm và cần từng kết quả có thể là ba lời gọi Interface. Ngược lại, publisher mới có một màn hình nghe vẫn có thể dùng dispatcher nếu màn hình không nên là phụ thuộc bắt buộc của publisher.

Cũng phải tách **kiểu** khỏi **instance**. `BP_RDArchive Object Reference` mô tả API có thể gọi; giá trị reference mới quyết định Archive_A hay Archive_B. Hai kho cùng class vẫn có hai state khác nhau.

## 2. Gọi trực tiếp khi phụ thuộc cụ thể là điều có thật

Trong bài, mọi bản ghi của bàn thử phải vào đúng Archive_A được cấp cho phiên. Caller cần API `TryRecord` và kết quả ngay, không cần một người nghe tình cờ nhận việc. Giữ typed reference tới dịch vụ kho là quyết định có chủ đích.

Cấp reference như sau:

1. Tạo `ArchiveRef` kiểu `BP_RDArchive Object Reference` trong Driver.
2. Bật Instance Editable cho cấu hình, đặt Archive_A và Archive_B vào Level.
3. Gán đúng Archive_A trên Driver instance.
4. Kiểm Is Valid trước call; chụp snapshot đúng thời điểm.
5. Ghi output cùng identity nguồn, không chọn kết quả đầu tiên của một cuộc tìm Actor.

Với Actor spawn, giữ Return Value sau khi kiểm hợp lệ thay vì đi tìm lại theo tên. Cách cấp reference cho Actor đặt sẵn và spawned Actor được minh họa trong [How To Use Blueprint Communications](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communications-in-unreal-engine?application_version=5.6).

Biết class không có nghĩa được ghi mọi field. Caller chỉ dùng API; Records và Revision do kho giữ. Direct call không phải lý do mở setter tùy ý cho trạng thái nội bộ.

Trong fixture, `Stored` chỉ nghĩa thêm bản ghi vào bộ nhớ phiên. `Duplicate` và `Conflict` là hai nhánh khác nhau của key đã có. Những kết quả ấy không chứng minh SaveGame, mạng, mọi UI đã cập nhật hay packaged build đã chạy.

Dùng function có output khi implementation hoàn tất đồng bộ theo hợp đồng. Với tải/mạng kéo dài, phải tách “đã nhận” khỏi “đã xong”; Custom Event không tự tạo return value. [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6)

Xem xét Interface khi caller đang Cast qua nhiều class chỉ để tìm cùng một khả năng. Xem xét dispatcher khi publisher đang gọi từng màn hình tùy chọn. Không thêm gián tiếp chỉ để mọi mũi tên trông giống nhau.

## 3. Interface chốt chữ ký và ý nghĩa chung

Hai trạm cùng hiểu `TrySetExhibitActive(DesiredActive)` nhưng triển khai phần nhìn khác nhau: một bên đổi Visibility của đèn, bên kia đổi Text. Caller không cần biết tên Component, chỉ cần nghĩa chung và reply.

Interface không phải Component giữ state, không tự tìm receiver và không cung cấp thuật toán dùng chung. Từng class triển khai chữ ký đã khai báo. [Blueprint Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-interface-in-unreal-engine?application_version=5.6)

Các cổng caller phải giữ riêng:

- **Tính hợp lệ:** object còn dùng được không?
- **Identity:** reference có phải instance caller định gửi yêu cầu tới không?
- **Capability:** có triển khai Interface không?
- **Reply:** ID, kết quả và state trả về có đáp ứng hợp đồng không?

Message tới object không hỗ trợ có thể im lặng không thực hiện công việc. Exec đi tiếp không bằng thành công. Epic phân biệt Object, Interface và Message call; bài dùng Message sau kiểm capability. [Implement Interface in Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6)

Hợp đồng ở đây đặt state tuyệt đối, không Toggle, không Delay và không đợi một animation. Gửi true lần hai phải trả Unchanged nếu state đã true. Nếu một implementation muốn chờ người dùng hoặc tải asset, cần đổi hợp đồng “đã nhận/hoàn tất” cho rõ, không giữ cùng tên Applied nhưng hiểu khác nhau.

Class khai báo Interface vẫn có thể trả reply sai. Caller không ghi thành công khi bReplyValid=false hay EndpointId=None. Đây là kiểm nhất quán fixture, không phải xác thực server hoặc chống gian lận.

## 4. Dispatcher công bố fact, không phân công command

`OnReceiptStored` mang nghĩa kho **đã thêm** một bản ghi. Nó không có nghĩa “ai đó lưu giúp” và không bảo đảm mọi tác động của listener đã hoàn tất.

```text
kiểm input → commit Map/Revision → phát fact → trả Stored
```

Publisher không giữ reference riêng tới Screen/Badge. Listener tự phản ứng, nên thêm một màn hình không đòi sửa kho. [Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6)

Không có listener vẫn phải Stored. Nếu một callback của UI quyết định Success, đóng UI sẽ làm hỏng trách nhiệm nghiệp vụ. Call dispatcher chỉ gọi các event đang bound, không tự tạo một người nhận bắt buộc. [Calling Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/calling-event-dispatchers-in-unreal-engine?application_version=5.6)

Ba mốc cần tách:

- Bind nhận những sự kiện sau kết nối.
- Snapshot cung cấp hiện tại lúc vào muộn hoặc nối lại.
- Unbind thu hồi đúng subscription của listener trên nguồn cũ.

Listener vào lúc kho có ba bản ghi cần snapshot count3, không cần bịa ba callback lịch sử. Stop một listener chỉ unbind handler của nó, không Unbind All để “dọn cho chắc”. [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6)

Không đặt phụ thuộc giữa các listener bằng thứ tự callback. Nếu một bên cần phê duyệt trước commit, nó là bước command/query bắt buộc, không còn là observer tùy chọn.

## 5. Bản đồ quyết định

```mermaid
flowchart TD
    A["Viết ý định của mũi tên"] --> B{"Cần một bên trả kết quả?"}
    B -- Có --> C{"Cần đúng dịch vụ cụ thể?"}
    C -- Có --> D["Cấp typed reference và kiểm instance"]
    C -- Không --> E{"Có nghĩa hành vi chung?"}
    E -- Có --> F["Interface và reply rõ ràng"]
    E -- Không --> G["Tách lại hợp đồng"]
    B -- Không --> H{"Báo fact đã commit?"}
    H -- Có --> I["Dispatcher trên đúng publisher"]
    H -- Không --> G
    I --> J["Bind và snapshot khi vào"]
    J --> K["Unbind khi rời"]
    D --> L["Ghi kết quả và nhánh lỗi"]
    F --> L
    K --> L
```

| Mũi tên của RelationDesk | Lựa chọn | Đánh đổi |
|---|---|---|
| Driver → Archive_A | Direct typed API | Biết class và cần cấp đúng instance |
| Driver → trạm đèn/bảng | Interface | Không biết cách render nhưng phải kiểm reply |
| Archive → người quan sát | Dispatcher | Thêm/bớt người xem, listener tự quản vòng đời |
| Người xem mới → nguồn | GetSnapshot | Có hiện tại, không có lịch sử mọi sự kiện |

Nếu kho thật sự có nhiều implementation, Interface cho kho có thể hợp lý. Nếu màn hình là phần bắt buộc của một quy trình duyệt, đừng giả nó là listener tùy chọn. Cơ chế gọi và transaction dữ liệu vẫn là hai lớp riêng.

## 6. Sản phẩm mẫu: đặc tả RelationDesk

### 6.1. Giới hạn và chuẩn bị

Dùng một project Blueprint trên UE 5.6 hoặc phiên bản bạn đang học, một Level thử riêng và nguồn asset cơ bản có sẵn. Không cần C++, mạng, input từ nhân vật, SaveGame hoặc asset tải bên ngoài.

Tạo vùng `/Game/RelationDesk`. Tất cả thay đổi thử chỉ ở các asset do bạn tạo cho fixture. Không sửa Level đang làm thật để tập nhánh lỗi.

Sản phẩm gồm:

- Một Driver điều phối có reference cấu hình rõ.
- Hai kho cùng class để chứng minh class đúng chưa đủ.
- Hai trạm khác class nhưng cùng Interface.
- Hai observer khác class nghe cùng một nguồn.
- Một Actor thường làm đối chứng không có capability.
- Một Probe tùy chọn chỉ dùng trong ca tái nhập.

### 6.2. Danh mục asset và instance

| Asset | Vai trò | Instance ở `L_RelationDesk` |
|---|---|---|
| `BPI_RDExhibit` | Hợp đồng đặt trạng thái trưng bày | Không phải Actor |
| `BP_RDLight` | Endpoint đèn, cha Actor | `Light_A` |
| `BP_RDLabel` | Endpoint chữ, cha Actor, không kế thừa BP_RDLight | `Label_A` |
| `BP_RDArchive` | Dịch vụ lưu trong phiên và publisher | `Archive_A`, `Archive_B` |
| `BP_RDScreen` | Observer hiển thị bản ghi gần nhất | `Screen_A` |
| `BP_RDBadge` | Observer hiển thị số lượng | `Badge_A` |
| `BP_RDDriver` | Cấp input, gọi API, chụp kết quả | `Driver_A` |
| `BP_RDReentryProbe` | Observer cố gọi ngược để kiểm Busy | Chỉ thêm trong R8 |
| Actor thường | Không triển khai BPI_RDExhibit | `Decoy_A` |

Tạo các struct/enum ở cùng vùng folder, Compile chúng trước khi tạo biến dùng chúng:

- `E_RDApply`: `NotCalled`, `Applied`, `Unchanged`, `Rejected`, `Closed`.
- `E_RDStore`: `NotCalled`, `Stored`, `Duplicate`, `Conflict`, `Invalid`, `Closed`, `Busy`, `Limit`.
- `ST_RDReply`: `bReplyValid` Bool, `EndpointId` Name, `Result` E_RDApply, `bActive` Bool.
- `ST_RDReceipt`: `Revision` Integer, `ReceiptKey` Name, `EndpointId` Name, `bActive` Bool.
- `ST_RDArchiveSnapshot`: `Revision` Integer, `RecordCount` Integer, `bHasLast` Bool, `LastReceipt` ST_RDReceipt.
- `ST_RDSubmitReport`: `RouteStatus` Name, `EndpointReply` ST_RDReply, `bArchiveCalled` Bool, `StoreResult` E_RDStore, `StoredReceipt` ST_RDReceipt.

`RouteStatus` là Name cho mẫu chẩn đoán nhỏ: `InvalidTarget`, `Unsupported`, `ArchiveMissing`, `BadReply`, `EndpointOnly` hoặc `ArchiveReturned`. Khi mở rộng, có thể thay bằng enum; không parse một chuỗi text hiển thị để điều khiển luật.

### 6.3. Mốc ban đầu dùng cho mọi ca độc lập

| Đối tượng | Mốc cần có sau PrepareCase |
|---|---|
| Light_A | EndpointId=L-A, Active=false, Ready=true, Locked=false, Attempt=0, Change=0 |
| Label_A | EndpointId=T-A, Active=false, Ready=true, Locked=false, Attempt=0, Change=0 |
| Archive_A | Map rỗng, Revision=0, Attempts=0, Accepting=true, Publishing=false |
| Archive_B | Map rỗng, Revision=0, Attempts=0, Accepting=true, Publishing=false |
| Screen_A | Disconnected, Callback=0, SnapshotRead=0, SeenRevision=0, DisplayedCount=0 |
| Badge_A | Disconnected, Callback=0, SnapshotRead=0, SeenRevision=0, DisplayedCount=0 |
| Driver_A | Không giữ reply/report của ca cũ; ArchiveRef=Archive_A |

EndpointId là dữ kiện của fixture, không phải tên display của Actor. Thay nhãn Actor trong Outliner không được tự thay ID trong bản ghi.

Các ca R1 tới R8 không cộng dồn. Mỗi ca bắt đầu từ PrepareCase, trừ các bước được ghi rõ là nối tiếp bên trong ca đó.

## 7. Dựng endpoint và lời gọi Interface

### 7.1. Tạo chữ ký có output

Trong `BPI_RDExhibit`, tạo một hàm:

```text
TrySetExhibitActive
Input:
    DesiredActive : Boolean
Output:
    Reply : ST_RDReply
```

Không đánh dấu hàm này là pure. Nó là command có thể đổi state.

Mở `BP_RDLight` và `BP_RDLabel`, vào Class Settings, thêm Interface rồi Compile. Mỗi class tự triển khai function có output. Không đặt state runtime vào asset Interface.

### 7.2. Graph giống nhau về luật, khác nhau về biểu diễn

Mỗi endpoint có biến nội bộ:

| Biến | Kiểu | Ai được ghi? |
|---|---|---|
| EndpointId | Name | Class/instance config và DebugReset |
| bReady | Bool | DebugReset và nhánh đóng thử |
| bLocked | Bool | DebugSetLocked trong bàn thử |
| bActive | Bool | DebugReset hoặc TrySetExhibitActive |
| AttemptCount | Integer | DebugReset hoặc đầu hàm Interface |
| ChangeCount | Integer | DebugReset hoặc nhánh Applied |

Tạo `DebugReset` là function thử nghiệm có tham số `InId`. Nó đặt ID, clear counters, Locked=false, Active=false; kiểm Component biểu diễn của đúng class; đặt Ready theo Component hợp lệ và InId khác None; gọi `RefreshPresentation`. Không tự gửi yêu cầu nghiệp vụ từ RefreshPresentation.

Luật của function Interface được viết trước bằng giả mã:

```text
AttemptCount = AttemptCount + 1

Reply.bReplyValid = true
Reply.EndpointId = EndpointId
Reply.bActive = bActive
Reply.Result = Closed

if not bReady:
    return Reply

if bLocked:
    Reply.Result = Rejected
    return Reply

if DesiredActive == bActive:
    Reply.Result = Unchanged
    return Reply

bActive = DesiredActive
ChangeCount = ChangeCount + 1
RefreshPresentation()

Reply.Result = Applied
Reply.bActive = bActive
return Reply
```

Trong Blueprint Function, dùng Entry → tăng AttemptCount → các Branch theo đúng thứ tự → Return Node cho từng nhánh. Đừng nối các nhánh thất bại vào một Set Active chung phía dưới.

Ở `BP_RDLight`, thêm Point Light `Lamp`; RefreshPresentation gọi Set Visibility trên đúng Lamp với New Visibility=bActive và không cần truyền sang child.

Ở `BP_RDLabel`, thêm Text Render `LabelText`; RefreshPresentation chọn Text `Đang trưng bày` hoặc `Tạm tắt` rồi gọi Set Text trên đúng LabelText. Đặt vị trí/rotation/size text để thấy được từ camera thử. Không dùng nội dung text hiện tại làm state ngược lại.

Các API biểu diễn được đối chiếu với [SceneComponent](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5) và [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText). Trang API có thể mang phiên bản 5.5 hoặc bản hiện hành thay vì 5.6; hãy đối chiếu pin thật trong engine đang dùng. Logic bài chỉ yêu cầu đặt Visibility của Component và gán Text, không phụ thuộc số frame dựng lại phần nhìn.

### 7.3. Không dùng chữ ký chung để giấu một Delay

Function này trả kết quả trong cùng lời gọi và không chứa latent work. Nếu một trạm cần mở hoạt ảnh kéo dài:

- `Applied` chỉ nên được đổi nghĩa nếu mọi caller cùng chấp nhận nghĩa mới.
- Tốt hơn, tách `Accepted` khỏi `Completed` bằng hợp đồng khác và identity yêu cầu.
- Không giữ chữ `Applied` nhưng bên này hiểu đã nhận, bên kia hiểu đã xong.
- Không bảo caller chờ dispatcher bất kỳ để suy ra request nào của mình hoàn tất.

Đó là thay đổi sản phẩm, không phải một node bổ sung âm thầm vào implementation.

## 8. Dựng kho cụ thể và thông báo sau commit

### 8.1. Trạng thái và chữ ký của Archive

Trong `BP_RDArchive`, tạo:

| Thành phần | Nội dung |
|---|---|
| Records | Map từ Name tới ST_RDReceipt, chỉ kho ghi |
| Revision | Integer, mốc 0; mỗi bản ghi mới tăng 1 |
| StoreAttempts | Integer, đếm mọi lần vào TryRecord |
| bAccepting | Bool, true sau DebugReset |
| bPublishing | Bool, false khi không ở đoạn phát thông báo |
| LastReceipt | ST_RDReceipt và bHasLast |
| OnReceiptStored | Dispatcher inputs: Source=BP_RDArchive Object Reference, Receipt=ST_RDReceipt |

Các function public:

```text
TryRecord(ReceiptKey : Name, EndpointId : Name, Active : Bool)
    -> StoreResult : E_RDStore
    -> Receipt : ST_RDReceipt

GetSnapshot() -> ST_RDArchiveSnapshot
```

`TryRecord` không pure. `GetSnapshot` chỉ đọc, không tăng Revision, không ghi Map và không phát event. Khi cần so trước/sau, lưu snapshot tại thời điểm đã định, không kéo nhiều getter sống rồi gọi đó là một ảnh chụp quá khứ.

### 8.2. Thứ tự graph TryRecord

Tăng StoreAttempts ngay đầu function. Mọi nhánh không ghi mới trả Receipt mặc định, trừ Duplicate/Conflict trả bản ghi đã tìm thấy để caller thấy dữ liệu đang tồn tại.

```text
StoreAttempts += 1

if bPublishing:
    return Busy, EmptyReceipt

if not bAccepting:
    return Closed, EmptyReceipt

if ReceiptKey == None or EndpointId == None:
    return Invalid, EmptyReceipt

Find Records[ReceiptKey]
if Found:
    if Existing.EndpointId == EndpointId
       and Existing.bActive == Active:
        return Duplicate, Existing
    else:
        return Conflict, Existing

if Revision >= 1000000:
    return Limit, EmptyReceipt

NextRevision = Revision + 1
NewReceipt = {
    Revision = NextRevision,
    ReceiptKey = ReceiptKey,
    EndpointId = EndpointId,
    bActive = Active
}

Add Records[ReceiptKey] = NewReceipt
Revision = NextRevision
LastReceipt = NewReceipt
bHasLast = true

bPublishing = true
Call OnReceiptStored(Self, NewReceipt)
bPublishing = false

return Stored, NewReceipt
```

Ngưỡng 1.000.000 là giới hạn phòng vệ của fixture, không phải giới hạn bản ghi do Unreal quy định. Không sửa Revision hoặc Records từ listener để vượt qua ngưỡng.

Với Map, dùng output Found để phân biệt không có key với một struct mặc định. Ở nhánh Found, so scalar EndpointId và Active như trên; không suy rằng cùng ReceiptKey luôn là cùng dữ liệu.

### 8.3. GetSnapshot và DebugReset

GetSnapshot tạo struct mới chứa Revision, Length của Records, bHasLast và LastReceipt. Trong fixture không có xóa bản ghi nên bất biến là:

```text
Revision == Records.Length
và, khi bHasLast:
    LastReceipt.Revision == Revision
```

`DebugReset` chỉ phục vụ bắt đầu lại ca thử. Driver phải dừng observer trước khi reset kho; không dùng reset làm một lệnh gameplay trong lúc listener đang nghĩ revision chỉ tăng.

DebugReset clear Map, Revision=0, StoreAttempts=0, bAccepting=true, bPublishing=false, bHasLast=false và LastReceipt mặc định. Nó không phát OnReceiptStored vì không có bản ghi mới nào vừa được lưu.

### 8.4. Publisher không biết Screen hay Badge

Không tạo biến `ScreenRef` hoặc `BadgeRef` trong Archive. Archive vẫn hoạt động nếu cả hai observer không được đặt vào Level.

Nếu thêm một listener mới đòi Archive gọi riêng `UpdateFancyWidget`, hãy kiểm xem nó thật sự là phần bắt buộc của nghiệp vụ hay chỉ là người quan sát. Nếu bắt buộc, đưa nó thành một bước command rõ ràng với kết quả; nếu không, để listener tự kết nối.

Không kết luận publisher không có phụ thuộc chỉ vì không giữ listener. Nó vẫn biết kiểu payload, dispatcher và các quy tắc trạng thái của chính nó. Mục tiêu là phụ thuộc đúng nghĩa, không phải không có bất kỳ phụ thuộc nào.

## 9. Dựng observer có vòng đời độc lập

### 9.1. Hai class nghe cùng một nguồn

Tạo riêng `BP_RDScreen` và `BP_RDBadge`. Cả hai có cùng giao thức nghe để đối chiếu nhưng không cần chung lớp Blueprint gameplay.

Biến mỗi observer:

- `ConnectedArchive`: BP_RDArchive Object Reference.
- `bConnected`, `bDisplayLive`: Bool.
- `SeenRevision`, `DisplayedCount`, `CallbackCount`, `SnapshotReadCount`: Integer.
- `LastReceipt`: ST_RDReceipt.

Screen có Text Render hiển thị ReceiptKey/EndpointId gần nhất. Badge có Text Render hiển thị DisplayedCount. Cả hai còn có dữ kiện số đọc được trong snapshot chẩn đoán; hình ảnh là bằng chứng bổ sung, không thay thế số.

### 9.2. Tạo đúng event dùng cho Bind và Unbind

Từ pin Event của `Bind Event to OnReceiptStored`, tạo Custom Event đúng chữ ký rồi đặt tên `HandleReceiptStored`. Target của Bind lấy từ `ConnectedArchive`, không để vô tình là Self hay một kho khác.

Cùng event/function nhận đó phải được dùng khi Unbind. Bạn có thể nối delegate của event tương ứng vào Unbind trong EventGraph. Không tạo một Custom Event mới có tên gần giống rồi nghĩ nó đại diện cùng handler.

Epic hướng dẫn tạo event từ pin binding để chữ ký khớp. Chỉ có một event node giống tên dispatcher chưa tạo ra subscription. [Creating Dispatcher Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6)

### 9.3. StartListening và StopListening

Dùng Custom Event public `StartListening(NewArchive)` trong EventGraph. Trong fixture, toàn bộ đường này không latent.

1. Gọi StopListening để đóng kết nối cũ, kể cả khi NewArchive cùng instance.
2. Kiểm Is Valid NewArchive; nếu không hợp lệ, kết thúc nhánh, không Bind.
3. Gán ConnectedArchive=NewArchive.
4. Đặt bConnected=true trước khi có thể nhận callback.
5. Bind đúng HandleReceiptStored trên ConnectedArchive.
6. Gọi GetSnapshot trên cùng ConnectedArchive và lưu vào biến snapshot.
7. Tăng SnapshotReadCount một lần.
8. Áp snapshot vào SeenRevision, DisplayedCount, LastReceipt; đặt bDisplayLive=true.
9. RefreshView chỉ từ các dữ kiện đã lưu.

`StopListening` phải đóng cổng trước:

```text
bConnected = false
bDisplayLive = false

if IsValid(ConnectedArchive):
    Unbind HandleReceiptStored
    from ConnectedArchive.OnReceiptStored

ConnectedArchive = None
```

Không clear DisplayedCount ở StopListening trong fixture. Giá trị cũ vẫn có thể nhìn thấy nhưng phải đánh dấu không live. Khi nối lại, snapshot thay nó bằng trạng thái hiện tại. Quyết định giữ giá trị cũ này giúp phát hiện người học đang nhìn dữ liệu không còn cập nhật.

`DebugResetObserver` gọi StopListening rồi reset counters và fields về mốc 0. EndPlay cũng gọi StopListening; nếu nguồn đã không còn dùng được thì chỉ đóng cổng và clear reference, không cố gọi ngược vào nó. [AActor::EndPlay](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5)

### 9.4. Handler chỉ nhận thông báo, không áp dụng lại nghiệp vụ

Graph HandleReceiptStored:

```text
if not bConnected:
    stop this event path

if Source != ConnectedArchive:
    stop this event path

CallbackCount += 1

if Receipt.Revision <= SeenRevision:
    stop this event path

SeenRevision = Receipt.Revision
DisplayedCount = Receipt.Revision
LastReceipt = Receipt
bDisplayLive = true
RefreshView()
```

Dùng Revision làm DisplayedCount chỉ hợp lệ vì kho này giữ bất biến Revision=RecordCount, không xóa và không thay bản ghi. Khi thiết kế cho phép xóa hoặc chỉnh sửa, payload phải chứa count đúng hoặc observer phải lấy snapshot theo hợp đồng mới. Đừng mang phép gán này sang mọi event bus.

Không có logic tăng state endpoint hoặc gọi TryRecord trong handler của Screen/Badge. Nhờ vậy, thứ tự hai listener không làm thay đổi kho.

`CallbackCount` đếm callback đi qua cổng connection/source, không phải số bản ghi toàn thời gian. Listener vào muộn có thể DisplayedCount=3 trong khi CallbackCount=1. Hai số này không mâu thuẫn.

## 10. Driver điều phối ba quan hệ, không biến chúng thành transaction

### 10.1. Các reference và công cụ chụp bằng chứng

Trong `BP_RDDriver` tạo biến Instance Editable:

| Biến | Kiểu | Giá trị cấu hình |
|---|---|---|
| ArchiveRef | BP_RDArchive Object Reference | Archive_A |
| ArchiveControlRef | BP_RDArchive Object Reference | Archive_B |
| LightRef | BP_RDLight Object Reference | Light_A |
| LabelRef | BP_RDLabel Object Reference | Label_A |
| ScreenRef | BP_RDScreen Object Reference | Screen_A |
| BadgeRef | BP_RDBadge Object Reference | Badge_A |
| DecoyRef | Actor Object Reference | Decoy_A |
| CaseId | Name | R1 tới R8 |

Tạo enum CaseId nếu muốn tránh gõ nhầm. Không tìm một Actor khác để tự che việc quên gán biến.

Tạo các function chẩn đoán GetEndpointDebug, GetArchiveDebug, GetObserverDebug để trả scalar snapshot. GetArchiveDebug thêm StoreAttempts và bAccepting vào snapshot nghiệp vụ; GetObserverDebug thêm bConnected, bDisplayLive, source reference và counters.

Print String dùng cho output chẩn đoán có thể chép lại; không điều khiển luật bằng text log. Chụp report sau mỗi bước, không chỉ sau bước cuối.

### 10.2. PrepareCase theo thứ tự rõ ràng

Chỉ một điểm khởi động gọi `Driver_A.RunSelectedCase`, ví dụ reference chính xác từ Level Blueprint Event BeginPlay. Các Actor fixture không tự mở listener hoặc gửi command trong BeginPlay của chúng.

Đầu mỗi ca:

1. Is Valid toàn bộ reference bắt buộc; nếu thiếu thì ghi BLOCKED và dừng trước khi reset.
2. Screen và Badge gọi DebugResetObserver.
3. Nếu có Probe của R8, cho nó dừng nghe rồi reset.
4. Archive_A và Archive_B gọi DebugReset.
5. Light và Label gọi DebugReset với L-A/T-A; xác nhận cả hai Ready.
6. Driver clear report cũ, PendingReceipt và các counters của chính nó.
7. Gán ArchiveRef theo đúng mốc ca; sau đó mới mở các listener mà ca yêu cầu.
8. Chụp baseline: Map count, revision, endpoint state và observer source.

Không dựa vào thứ tự BeginPlay giữa các Actor. Readiness trong bài được tạo bằng lời gọi setup có chủ đích. Tất cả ca dùng logic đồng bộ, không cần Delay “để chắc đã khởi tạo”.

### 10.3. Submit phải giữ output của chính lời gọi

Function impure `Submit(TargetActor, DesiredActive, ReceiptKey) -> ST_RDSubmitReport`:

```text
Report = default
Report.RouteStatus = InvalidTarget
Report.StoreResult = NotCalled

if not IsValid(TargetActor):
    return Report

Report.RouteStatus = Unsupported
if not DoesImplementInterface(TargetActor, BPI_RDExhibit):
    return Report

Report.RouteStatus = ArchiveMissing
if not IsValid(ArchiveRef):
    return Report

ReplyLocal = TrySetExhibitActive(Message)
             Target = TargetActor
             DesiredActive = DesiredActive

Report.EndpointReply = ReplyLocal
Report.RouteStatus = BadReply

if not ReplyLocal.bReplyValid or ReplyLocal.EndpointId == None:
    return Report

if ReplyLocal.Result == NotCalled:
    return Report

if ReplyLocal.Result in [Applied, Unchanged]
   and ReplyLocal.bActive != DesiredActive:
    return Report

Report.RouteStatus = EndpointOnly
if ReplyLocal.Result != Applied:
    return Report

Report.bArchiveCalled = true
StoreResultLocal, StoredReceiptLocal =
    ArchiveRef.TryRecord(ReceiptKey,
                         ReplyLocal.EndpointId,
                         ReplyLocal.bActive)

Report.StoreResult = StoreResultLocal
Report.StoredReceipt = StoredReceiptLocal
Report.RouteStatus = ArchiveReturned
return Report
```

Dùng local struct để chụp Reply và StoreResult, không đọc lại một output cũ khi graph chưa thực hiện call mới. Pure getter có thể được đánh giá lúc dữ liệu cần dùng; nó không tự tạo snapshot lịch sử. Trong function, local là nơi giữ dữ liệu của lần gọi, còn các field member dùng khi cần tồn tại qua các bước của ca thử. [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6)

Kiểm ArchiveRef trước khi gọi endpoint giúp chặn trường hợp thiếu reference đã biết. Nó không bảo đảm kho sẽ Accepting lúc TryRecord thực sự chạy. R6 cố ý chứng minh điểm đó.

### 10.4. Không giấu lỗi nửa đường

Nếu endpoint trả Applied nhưng Archive trả Closed:

- Trạng thái endpoint đã thay đổi.
- Kho chưa có bản ghi.
- Không có thông báo OnReceiptStored.
- Màn hình không được tự tạo một bản ghi giả để “đồng bộ”.
- Không tự Toggle endpoint về vì thao tác đảo không phải rollback đúng trong mọi tình huống.
- Giữ report và dữ kiện của lần gọi để caller chọn retry hoặc luồng bù có thiết kế.

Trong fixture R6, Driver giữ bản sao scalar của kết quả Applied để thử lại đúng ReceiptKey. Đây là công cụ minh họa retry trong phiên, không phải một hàng đợi bền vững sau crash.

Không đồng nhất “gọi trực tiếp” với transaction và “dùng Interface” với không có lỗi. Cơ chế vận chuyển lời gọi và hợp đồng nhất quán dữ liệu là hai lớp khác nhau.

## 11. Các ca thử độc lập và kết quả mong đợi

Mỗi ca dưới đây bắt đầu từ baseline ở mục 6.3. Viết một nhánh riêng theo CaseId, hoặc tách từng RunR1/RunR2 thành Custom Event không latent. Chạy một ca trong một lượt, lưu output rồi bắt đầu lại, không đổi CaseId giữa một chuỗi chưa kết thúc.

### 11.1. R1: đường thông thường và lệnh không làm thay đổi

Connect Screen và Badge tới Archive_A. Mỗi observer SnapshotRead=1, display=0, callback=0.

| Bước | Lời gọi | Endpoint result | Archive result | Revision A | Callback mỗi observer |
|---|---|---|---|---:|---:|
| 1 | Submit Light_A,true,K1 | Applied | Stored | 1 | 1 |
| 2 | Submit Label_A,true,K2 | Applied | Stored | 2 | 2 |
| 3 | Submit Light_A,true,K3 | Unchanged | NotCalled | 2 | 2 |

Cuối ca:

- Light Attempt=2, Change=1, Active=true.
- Label Attempt=1, Change=1, Active=true.
- Archive_A StoreAttempts=2, RecordCount=2, Revision=2.
- Không có key K3; Unchanged không phải một thay đổi mới để ghi.
- Screen và Badge đều Callback=2, SnapshotRead=1, DisplayedCount=2.
- Archive_B vẫn count=0, revision=0.

Không đếm số lần bấm nút để kết luận kho có ba bản ghi.

### 11.2. R2: đọc kết quả trực tiếp của dịch vụ cụ thể

Connect cả hai observer tới Archive_A.

1. Submit Light_A,true,SAME: Applied rồi Stored, revision=1.
2. Gọi trực tiếp Archive_A.TryRecord(SAME,L-A,true): Duplicate.
3. Gọi Archive_A.TryRecord(SAME,L-A,false): Conflict.
4. Gọi Archive_A.TryRecord(None,L-A,true): Invalid.

Kết quả cuối: StoreAttempts=4, RecordCount=1, Revision=1; mỗi observer chỉ có Callback=1. Receipt trả từ Duplicate và Conflict trỏ về dữ kiện scalar đang tồn tại: SAME,L-A,true,revision=1.

Không sửa key để ép bước Conflict trở thành Stored. Conflict là kết quả cần quan sát được, không phải lỗi của test.

### 11.3. R3: Interface giữ nghĩa chung, không ép chung class

Chỉ Connect Screen tới Archive_A, Badge giữ disconnected.

| Bước | Target và input | Kết quả đường gọi | Kho A sau bước |
|---|---|---|---|
| 1 | Light_A,true,KL | Applied rồi Stored | Count=1 |
| 2 | Label_A,true,KT | Applied rồi Stored | Count=2 |
| 3 | Label_A,false,KTOFF | Applied rồi Stored | Count=3 |
| 4 | Decoy_A,true,KD | Unsupported; không gửi Interface Message | Count=3 |
| 5 | None,true,KN | InvalidTarget | Count=3 |

Cuối ca: Light Change=1 và Active=true; Label Change=2 và Active=false. Archive_A StoreAttempts=3, Revision=3. Screen Callback=3, DisplayedCount=3; Badge Callback=0 và vẫn disconnected.

Cả hai class nhận cùng chữ ký, nhưng Lamp visibility và Label text khác nhau. Không Cast TargetActor thành BP_RDLight rồi thử tiếp Cast BP_RDLabel.

### 11.4. R4: người nghe đến muộn, rời đi rồi nối lại

| Bước | Hành động | Archive Revision | Screen callback/display/snapshot | Badge callback/display/snapshot |
|---|---|---:|---|---|
| 1 | Connect Screen tới A | 0 | 0/0/1 | 0/0/0, chưa nối |
| 2 | Submit Light,true,K1 | 1 | 1/1/1 | 0/0/0 |
| 3 | Connect Badge tới A | 1 | 1/1/1 | 0/1/1 |
| 4 | Submit Label,true,K2 | 2 | 2/2/1 | 1/2/1 |
| 5 | StopListening Screen | 2 | 2/2/1, không live | 1/2/1 |
| 6 | Submit Light,false,K3 | 3 | 2/2/1, không live | 2/3/1 |
| 7 | StartListening Screen tới A | 3 | 2/3/2 | 2/3/1 |
| 8 | Submit Label,false,K4 | 4 | 3/4/2 | 3/4/1 |

Mỗi ô dùng thứ tự callback/display/snapshot, không phải “ký tự/dòng”.

Đây là ca quan trọng nhất để phân biệt notification với trạng thái hiện tại. Badge có DisplayedCount=1 ngay ở bước 3 nhưng Callback=0. Screen không cần nhận lại K3 khi nối lại; snapshot đã đưa nó về revision=3.

Cuối ca, cả hai endpoint Active=false, mỗi cái Attempt=2/Change=2; Archive count=4. Nếu Screen Callback=4 thay vì 3, hãy kiểm binding cũ hoặc logic giả lập replay, không tăng các kỳ vọng còn lại cho khớp lỗi.

### 11.5. R5: không listener và listener nối nhầm publisher

Không Connect observer ở đầu ca.

1. Submit Light_A,true,K1 vào Archive_A: Stored, revision A=1 dù không ai nghe.
2. StartListening Screen tới Archive_B: snapshot rỗng, display=0.
3. Submit Label_A,true,K2 vào A: revision A=2; Screen Callback vẫn 0 vì nó nghe B.
4. Nối lại Screen đúng Archive_A: SnapshotRead=2, display=2, callback vẫn 0.
5. Submit Light_A,false,K3 vào A: revision A=3, Screen Callback=1, display=3.

Archive_B vẫn count=0. Badge không connected. Một ảnh Screen hiện số 0 sau bước 3 không chứng minh Archive_A không lưu; nó có thể chứng minh Screen chọn sai nguồn.

### 11.6. R6: endpoint đã đổi nhưng kho tạm từ chối

Connect cả hai observer tới A rồi DebugSetAccepting(false) trên A.

1. Submit Light_A,true,K1. Endpoint Applied; kho Closed; lưu report này vào PendingReceipt của Driver.
2. DebugSetAccepting(true).
3. Submit Light_A,true,K2. Endpoint Unchanged nên không gọi kho.
4. Từ PendingReceipt của bước 1, gọi trực tiếp TryRecord(K1,L-A,true). Kho Stored, revision=1.
5. Gọi lại chính dữ kiện K1,L-A,true. Kho Duplicate, revision vẫn 1.

Kết quả cuối:

| Chỉ số | Kỳ vọng |
|---|---:|
| Light AttemptCount | 2 |
| Light ChangeCount | 1 |
| Light Active | true |
| Archive StoreAttempts | 3 |
| Archive RecordCount/Revision | 1/1 |
| Callback mỗi observer | 1 |
| SnapshotRead mỗi observer | 1 |
| Key tồn tại | K1, không có K2 |

Ba lần vào kho là Closed ở bước 1, Stored ở bước 4 và Duplicate ở bước 5. Bước 3 không vào kho.

Không tuyên bố retry `Submit(true)` tự khôi phục bản ghi bị thiếu. Không có chuyển đổi mới ở endpoint nên hợp đồng Submit hiện tại không ghi. Chính report PendingReceipt mới cho biết cần thử lại dữ kiện nào. Nếu sản phẩm yêu cầu bảo đảm bền vững, phải thiết kế thêm, không chỉ đổi cơ chế thành dispatcher.

### 11.7. R7: thiếu reference và từ chối nghiệp vụ

Từ baseline, không cần Connect listener.

- Đặt Driver.ArchiveRef=None; Submit Label_A,true,KM. RouteStatus=ArchiveMissing; Label Attempt=0/Change=0/Active=false.
- Khôi phục ArchiveRef=A; đặt Light.bReady=false qua công cụ thử; Submit Light_A,true,KC. Interface trả Closed, không vào kho.
- Đặt Label.bLocked=true; Submit Label_A,true,KL. Interface trả Rejected, không vào kho.
- Chụp snapshot A: StoreAttempts=0, Count=0, Revision=0.

Closed ở endpoint và Closed ở kho là hai vị trí khác nhau. Report phải ghi cả EndpointReply và StoreResult; đừng giữ một Bool Success chung cho mọi giai đoạn.

### 11.8. R8: thông báo không phải chỗ ra lệnh ghi tiếp

Ca mở rộng này dùng BP_RDReentryProbe. Nó bind một handler vào Archive_A; handler chỉ thử lại một lần trên cùng publisher:

```text
Probe callback:
    ProbeCallback += 1
    if bAlreadyTried:
        stop

    bAlreadyTried = true
    Result = Source.TryRecord(K-NEST, L-A, false)
    Remember Result
```

Probe đóng cổng trước lệnh thử để không phụ thuộc vào việc có bị gọi lại không. Source của callback phải là Archive_A đang nghe; không lấy kho từ tìm kiếm.

Sau khi Screen, Badge và Probe đã bind, Submit Light_A,true,K1 một lần:

- Lời ghi chính Stored, Revision=1, Count=1.
- Probe có một callback và nhận Busy.
- StoreAttempts của kho bằng 2, vì có cả lệnh chính và lệnh lồng bị chặn.
- K-NEST không tồn tại; mỗi Screen/Badge có Callback=1.
- Thứ tự Screen, Badge, Probe không làm thay đổi kết quả.

Busy là guard chống tái nhập của kho ví dụ, không phải thuộc tính tự có ở Event Dispatcher. Nếu bỏ guard, bạn đang thay hợp đồng và có thể tạo chuỗi ghi tiếp; đừng thực hiện thay đổi đó trên Level đang làm thật.

## 12. Nghiệm thu và lý do thiết kế

### 12.1. Bốn lựa chọn có chủ đích

1. **Kho cụ thể:** Driver cần đúng dịch vụ phiên và output Stored/Duplicate/Conflict, nên giữ typed reference. Nếu có nhiều implementation thật, có thể thêm contract cho kho.
2. **Interface cho endpoint:** hai class khác nhau có cùng nghĩa đặt state và reply. Caller không chỉnh trực tiếp Component; từng trạm tự biểu diễn.
3. **Fact sau commit:** đóng một UI không được làm kho ngừng lưu. Nếu một bên phải phê duyệt, đưa nó thành bước command trước commit, không làm observer ngầm.
4. **Snapshot riêng:** người vào muộn cần hiện tại, không cần callback giả. Nếu cần toàn lịch sử, thiết kế log/replay thay vì dùng CallbackCount làm sổ.

Ngoại lệ R6 phải được giải thích: endpoint đã đổi nhưng kho Closed là lỗi nửa đường có thật. Cơ chế direct/Interface không tạo transaction; report scalar chỉ hỗ trợ retry trong phiên, chưa bền vững qua crash.

### 12.2. Điều kiện chấp nhận

| Mã | Given — đầu vào/mốc | When — thao tác | Then — kỳ vọng và bằng chứng cần giữ |
|---|---|---|---|
| RD-01 | PrepareCase xác nhận ArchiveRef=A và control=B | Chụp refs trước Submit đầu tiên | Driver.ArchiveRef=Archive_A trên đúng Driver_A; ảnh Details và snapshot A/B phân biệt hai instance, không chỉ cùng class |
| RD-02 | R1, hai observer đã nối A ở count 0 | Chạy ba Submit theo thứ tự của ca | Chỉ K1/K2 được ghi; A Attempts 2/Count 2/Revision 2; mỗi observer Callback 2/Snapshot 1/Display 2; B vẫn 0 |
| RD-03 | R2, baseline rỗng và hai listener | Chạy Stored, Duplicate, Conflict, Invalid | Kết quả đúng từng bước; A Attempts 4/Count 1/Revision 1; callback mỗi observer chỉ 1 |
| RD-04 | R3, hai endpoint khác class cùng contract | Submit Light true rồi Label true/false | Light Change 1/Active=true, Label Change 2/Active=false; A ghi 3, caller không cast từng class |
| RD-05 | R3 sau ba lệnh hợp lệ | Gửi tới Decoy rồi None | Unsupported/InvalidTarget; không gửi Message tới Decoy, kho giữ Count 3/Revision 3 |
| RD-06 | R4, A đã có K1 và Badge chưa nối | Nối Badge tại bước 3 | Badge Snapshot 1/Display 1 nhưng Callback 0; lưu snapshot ngay sau connect, không bịa event lịch sử |
| RD-07 | R4 sau bước 4 | Stop Screen rồi ghi K3 | Screen giữ Callback 2/Display 2 và không live; Badge Callback 2/Display 3; đúng handler Screen đã được tháo |
| RD-08 | R4 sau K3 | Nối lại Screen rồi ghi K4 | Screen Callback 3/Snapshot 2/Display 4; Badge Callback 3/Snapshot 1/Display 4; không có callback replay |
| RD-09 | R5 không listener, rồi Screen nghe nhầm B | Ghi vào A, đổi Screen về A và ghi tiếp | A Count 3/Revision 3, B 0; Screen Callback 1/Snapshot 2/Display 3, Badge vẫn disconnected |
| RD-10 | R6 kho A từ chối nhưng endpoint sẵn sàng | Applied→Closed, mở kho rồi retry đúng PendingReceipt | Endpoint chỉ đổi 1 lần; K1 được Stored rồi Duplicate, không K2; Attempts 3/Count 1/Revision 1, callback mỗi observer 1 |
| RD-11 | R7 thiếu ref hoặc endpoint Closed/Rejected | Chạy ba nhánh theo thứ tự của ca | ArchiveMissing chặn mutation trước call; hai lời từ chối không gọi kho; A Attempts 0/Count 0/Revision 0 |
| RD-12 | R8 tùy chọn, Probe và hai observer đã nối A | Gửi lệnh chính gây một callback Probe | Lệnh chính Stored, lệnh lồng Busy; A Attempts 2/Count 1/Revision 1, không K-NEST; mỗi observer callback 1, không xét thứ tự listener |

**Cổng chốt bằng chứng:** đánh dấu từng RD-01 tới RD-12 bằng PASS, FAIL, BLOCKED hoặc NOT RUN và gắn report/snapshot của đúng run, đúng instance, đúng bước. Thiếu reference/baseline hợp lệ thì BLOCKED trước khi gửi lệnh; quan sát trái kỳ vọng là FAIL, giữ nguyên graph và dữ kiện để điều tra thay vì sửa bảng số. Ca chưa chạy, kể cả R8 tùy chọn, vẫn NOT RUN. Không lấy kết quả của R4 cộng sang R5 hoặc dùng hình UI để thay snapshot kho; nhánh R6 chỉ đạt khi báo riêng endpoint đã đổi, kho đã từ chối và retry đã được đối chiếu.

### 12.3. Hồ sơ bàn giao tham chiếu

Giữ map, version engine, refs, report từng bước và ảnh/log do bạn tạo. Mẫu dưới đây chưa có dữ liệu chạy thật:

```json
{
  "fixture": "RelationDesk",
  "map": "/Game/RelationDesk/L_RelationDesk",
  "driver": "Driver_A",
  "expectedArchive": "Archive_A",
  "controlArchive": "Archive_B",
  "interface": "/Game/RelationDesk/BPI_RDExhibit",
  "endpointClasses": ["/Game/RelationDesk/BP_RDLight", "/Game/RelationDesk/BP_RDLabel"],
  "observerClasses": ["/Game/RelationDesk/BP_RDScreen", "/Game/RelationDesk/BP_RDBadge"],
  "archiveClass": "/Game/RelationDesk/BP_RDArchive",
  "driverClass": "/Game/RelationDesk/BP_RDDriver",
  "optionalProbeClass": "/Game/RelationDesk/BP_RDReentryProbe",
  "dataTypes": ["E_RDApply", "E_RDStore", "ST_RDReply", "ST_RDReceipt", "ST_RDArchiveSnapshot", "ST_RDSubmitReport"],
  "instances": {"light": "Light_A", "label": "Label_A", "screen": "Screen_A", "badge": "Badge_A", "unsupported": "Decoy_A"},
  "runStatus": {
    "R1": "NOT RUN", "R2": "NOT RUN", "R3": "NOT RUN",
    "R4": "NOT RUN", "R5": "NOT RUN", "R6": "NOT RUN",
    "R7": "NOT RUN", "R8Optional": "NOT RUN"
  },
  "expectedR1": {"revision": 2, "count": 2, "attempts": 2, "screenCallbacks": 2, "badgeCallbacks": 2},
  "expectedR4": {"revision": 4, "screenCallbacks": 3, "screenSnapshots": 2, "badgeCallbacks": 3, "badgeSnapshots": 1, "bothDisplay": 4},
  "expectedR2": {"results": ["Stored", "Duplicate", "Conflict", "Invalid"], "attempts": 4, "count": 1, "revision": 1, "callbacksEach": 1},
  "expectedR3": {"lightChanges": 1, "lightActive": true, "labelChanges": 2, "labelActive": false, "archiveAttempts": 3, "count": 3, "revision": 3, "screenCallbacks": 3, "screenDisplay": 3, "badgeConnected": false},
  "expectedR5": {"archiveA": {"count": 3, "revision": 3}, "archiveB": {"count": 0, "revision": 0}, "screenCallbacks": 1, "screenSnapshots": 2, "screenDisplay": 3, "badgeConnected": false},
  "expectedR6": {"lightAttempts": 2, "lightChanges": 1, "lightActive": true, "archiveAttempts": 3, "count": 1, "revision": 1, "callbacksEach": 1, "snapshotsEach": 1, "storedKeys": ["K1"], "absentKeys": ["K2"]},
  "expectedR7": {"routeResults": ["ArchiveMissing", "EndpointOnly", "EndpointOnly"], "endpointResults": ["NotCalled", "Closed", "Rejected"], "archiveAttempts": 0, "count": 0, "revision": 0},
  "expectedR8Optional": {"mainResult": "Stored", "nestedResult": "Busy", "archiveAttempts": 2, "count": 1, "revision": 1, "probeCallbacks": 1, "callbacksEach": 1, "absentKeys": ["K-NEST"]},
  "observed": null,
  "acceptanceEvidence": null,
  "handoffStatus": "NOT RUN",
  "editorExecution": "NOT RUN",
  "packagedBuildExecution": "NOT RUN"
}
```

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân/hệ quả | Cách sửa và phép kiểm |
|---|---|---|
| Đúng class kho nhưng count không nằm ở kho muốn dùng | ArchiveRef trỏ B; caller đã sửa đúng một đối tượng sai | Ghi instance ref trước call, chạy R5 và đối chiếu A/B |
| Interface Message đi tiếp nên caller báo thành công | Đối tượng không hỗ trợ hoặc reply mặc định; báo thành công giả làm caller ghi nhận một thay đổi chưa xảy ra | Kiểm IsValid, capability và bReplyValid; R3 Decoy phải Unsupported |
| Caller Cast qua từng loại trạm rồi chỉnh Component | Caller phụ thuộc chi tiết phần nhìn, thêm trạm buộc sửa caller | Gọi TrySetExhibitActive và kiểm output; hai class tự RefreshPresentation |
| Dispatcher dùng để yêu cầu lưu và chờ một listener nhận | Không có chủ sở hữu bắt buộc; đóng UI làm mất thao tác | Gọi TryRecord cụ thể, dispatcher chỉ phát sau commit; R5 không listener vẫn Stored |
| Phát thông báo trước khi ghi Map | Listener đọc snapshot cũ hoặc tham gia nửa trạng thái | Commit Map/Revision trước Call; handler không sửa kho |
| Ghi mọi lần Submit dù endpoint trả Unchanged | Bộ đếm input bị nhầm với thay đổi thật; kho có thể lưu một fact mới dù endpoint không đổi | Chỉ ghi Applied theo contract hiện tại; R1 không có K3 |
| Retry chỉ bằng cách gửi DesiredActive=true lần nữa | Endpoint đã true nên không sinh thay đổi/bản ghi thiếu | Giữ report lần đầu và retry đúng receipt như R6; không tự nhận bảo đảm bền vững |
| Listener vào muộn hiện 0 tới sự kiện tiếp theo | Bind không cung cấp trạng thái quá khứ | Bind rồi snapshot; R4 Badge phải display1/callback0 |
| Stop một màn hình làm badge ngừng nhận | Unbind All vượt quá quyền của observer | Unbind đúng handler trên stored publisher; R4 Badge còn nhận bước 6 |
| Nối lại màn hình tạo callback kép | Binding cũ không được quản lý theo nguồn/handler | Stop trước Start và dùng đúng delegate; R4 callback cuối của Screen=3 |
| Screen nghe nguồn mới nhưng Unbind dùng nguồn mới thay vì nguồn cũ | Handler cũ vẫn treo ở publisher trước; đổi nguồn không thực sự thu hồi đăng ký cũ | Lưu ConnectedArchive cũ tới hết Stop, sau đó mới gán nguồn mới |
| Handler gửi lại lệnh ghi, tạo dây chuyền khó đọc | Fact bị biến thành command; có nguy cơ tái nhập | Giữ Screen/Badge chỉ đọc, thử Probe R8 riêng và kiểm Busy |
| Dùng pure getter sống như snapshot trước thay đổi | Dữ liệu được đọc ở thời điểm khác với suy nghĩ; so trước/sau có thể đang so hai lần đọc state mới | Lưu struct vào local/member tại mốc; chụp trước rồi mới gọi command |
| Còn reference nên cho rằng đối tượng còn sẵn sàng | Validity không nói được Ready/Accepting theo nghiệp vụ | Tách các cổng và thử R7 Closed/Rejected |

`Is Valid` kiểm object có dùng được theo nghĩa cơ bản của node, không xác nhận EndpointId, đúng phiên, contract hay readiness. Trang API hiện hành có thể hiển thị 5.9; dùng nó để đối chiếu ý nghĩa pin và đối chiếu lại với engine của bạn. [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid)

## 14. Bài thực hành

Mỗi bài có baseline riêng. Tự trả lời trước khi mở phần đối chiếu.

### Bài thực hành 1: chọn mũi tên

Một kiosk phải gọi đúng BP_TicketDesk đã cấp để xin mã vé ngay; ra lệnh “bật hướng dẫn” cho tượng và bảng khác class; báo vé đã chấp nhận cho hai hiệu ứng tùy chọn; hiện đúng số vé khi màn hình mới được tạo giữa phiên.

Chọn cơ chế từng mũi tên, reference cần có, output hoặc payload và một nhánh thất bại. Không dùng một dispatcher vô danh cho cả bốn việc.

### Bài thực hành 2: tính một chuỗi

Baseline RelationDesk, cả hai observer connected:

1. Submit Light_A,true,A.
2. Submit Light_A,true,B.
3. Submit Label_A,true,C.
4. Gọi trực tiếp Archive_A.TryRecord(A,L-A,true).
5. Submit Label_A,false,D.

Tính Attempt/Change từng endpoint; StoreAttempts/Count/Revision; callback/display mỗi observer và các key tồn tại.

### Bài thực hành 3: người vào muộn

Kho rỗng. Screen connect rồi kho thêm ba bản ghi. Badge mới connect; Screen dừng; kho thêm hai bản ghi; Screen nối lại; kho thêm một bản cuối. Không có lỗi hay binding kép.

Tính CallbackCount, SnapshotReadCount, DisplayedCount cuối của từng observer. Giải thích display khác callback.

### Bài thực hành 4: phân loại lỗi

Bốn report độc lập:

- A: InvalidTarget, reply chưa hợp lệ, không gọi kho.
- B: EndpointOnly, endpoint Rejected, không gọi kho.
- C: ArchiveReturned, endpoint Applied, kho Closed.
- D: ArchiveReturned, endpoint Applied, kho Stored; Screen không live, hiện số cũ.

Điều tra lớp nào trước? Nhánh nào có thể đã đổi endpoint? Vì sao D chưa chứng minh kho sai?

### Bài thực hành 5: sửa quản lý binding

StartListening đang gán CurrentSource=NewSource rồi Bind và đọc snapshot, không dừng nguồn cũ. Stop gọi Unbind All trên CurrentSource rồi clear. Hai màn hình cùng nghe.

Viết lại Start/Stop theo bước; nêu nguồn nào cần giữ tới hết unbind, cổng nào đóng trước và test chứng minh listener kia còn hoạt động.

### Bài thực hành 6: retry không có transaction

Light=false, kho Accepting=false. Submit Light,true,Q trả Applied rồi Closed. Sau đó kho Accepting=true. Chọn và giải thích:

1. Submit Light,true,Q lại và khẳng định sẽ lưu.
2. Toggle về rồi Submit lại với key khác.
3. Giữ reply scalar lần Applied và retry kho bằng Q,EndpointId,true.

Nêu giới hạn khi crash và yêu cầu bổ sung nếu cần bền vững.

## 15. Câu hỏi tự kiểm tra

1. Class Reference của kho đã chọn được Archive_A hay B chưa?
2. Exec của Interface Message đi tiếp có đủ chứng minh thành công không?
3. Hai endpoint cùng chữ ký có phải chung Component/state trong Interface không?
4. Kho nên đợi Screen phê duyệt rồi mới commit không?
5. Vì sao bind ở revision3 có thể callback0 nhưng display3?
6. Unbind All nguy hiểm thế nào khi chỉ một observer đóng?
7. Listener khởi động Delay: Stored có chứng minh phần sau Delay đã xong không?
8. Đổi direct call thành Interface có tạo transaction endpoint+archive không?

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Direct typed reference tới TicketDesk vì caller cần đúng dịch vụ và mã/kết quả của lần gọi. Interface cho hai loại hướng dẫn có cùng nghĩa và output kiểm chứng. Owner của quyết định phát dispatcher sau chấp nhận; hiệu ứng tự bind. Màn hình mới bind rồi GetSnapshot. Phân biệt missing ref, unsupported receiver và listener đã dừng; chúng không phải một Bool Success chung.

**Bài 2.** Light Attempt2/Change1/Active=true; Label Attempt2/Change2/Active=false. Kho được gọi bước1,3,4,5 nên Attempts4; ba bản ghi mới A,C,D làm Count=Revision3. B không có vì Unchanged; bước4 Duplicate không phát fact. Mỗi observer Callback3/SnapshotRead1/Display3.

**Bài 3.** Kho có6 bản ghi. Screen nhận3 đầu+1 cuối=4 callback, đọc2 snapshot, display6. Badge nhận2+1=3 callback, đọc1 snapshot, display6. Snapshot cung cấp hiện tại, không cộng lịch sử callback.

**Bài 4.** A kiểm reference/chọn target; chưa gọi endpoint. B kiểm điều kiện nghiệp vụ endpoint; theo contract Rejected không đổi. C endpoint đã đổi nhưng kho từ chối; giữ report, retry hoặc bù có thiết kế. D đã có Stored nhưng UI không live: kiểm connection/source/snapshot trước. C và D có thể đã đổi endpoint; một UI cũ không đủ kết luận kho sai.

**Bài 5.** Stop đóng connected/live, giữ OldSource tới hết kiểm validity và unbind đúng handler, rồi clear. Start gọi Stop trước khi gán NewSource, kiểm mới, gán, mở cổng, Bind, đọc/apply snapshot. Test hai listener: dừng một, phát fact, bên kia tăng1; nối lại bên vừa dừng, phát fact, nó chỉ tăng1. Không dùng nguồn mới tháo binding cũ, không Unbind All.

**Bài 6.** Cách3 đúng contract. Reply Applied chứa dữ kiện đã đổi; retry TryRecord cùng Q có thể Stored/Duplicate mà không đổi endpoint lần nữa. Cách1 có thể Unchanged nên không vào kho. Cách2 thêm tác động không chứng minh là rollback và đổi key làm mất dấu đối chiếu. PendingReceipt trong Driver không sống qua crash; cần lưu pending/identity, ack và quy trình phục hồi nếu đó là yêu cầu sản phẩm.

</details>

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. Chưa; class là loại, Object Reference mới chỉ instance đang gọi.
2. Không; kiểm validity, capability, bReplyValid, ID và Result/state nhất quán.
3. Không; từng implementation giữ state/Component, Interface chỉ chốt chữ ký.
4. Không trong thiết kế này; Screen là observer tùy chọn. Phê duyệt bắt buộc phải là bước command/query khác trước commit.
5. Snapshot vừa cung cấp hiện tại, chưa có event mới nào tới listener đó.
6. Có thể thu hồi binding của bên khác. Chỉ tháo subscription mình tạo trên đúng nguồn.
7. Không; Stored nói về bản ghi. Listener có thể chỉ bắt đầu việc kéo dài rồi trả điều khiển.
8. Không; cơ chế gọi không thay hợp đồng commit/compensation. R6 vẫn có thể xảy ra.

</details>

## 16. Checklist nghiệm thu

- [ ] Tôi viết được một câu mô tả ý định cho từng mũi tên: yêu cầu, truy vấn hay thông báo.
- [ ] Tôi chỉ ra được class và instance thật của dịch vụ kho, không thay bằng kết quả tìm kiếm đầu tiên.
- [ ] Caller không ghi trực tiếp Records, Revision hoặc state nội bộ của endpoint.
- [ ] Interface có cùng nghĩa ở cả hai class và có output kiểm chứng được.
- [ ] Unsupported, invalid reference và từ chối nghiệp vụ được ghi thành những nhánh khác nhau.
- [ ] Dispatcher chỉ phát sau khi dữ kiện mới được commit.
- [ ] Không listener vẫn không làm thay đổi kết quả lưu.
- [ ] Listener đến muộn đọc snapshot và không tự tăng callback giả.
- [ ] Start/Stop quản lý đúng nguồn và đúng handler; dừng một bên không tháo listener khác.
- [ ] Tôi không dựa vào thứ tự listener, thứ tự BeginPlay hay thời gian một Delay để làm cơ chế sẵn sàng.
- [ ] Tôi phân biệt endpoint đã đổi, kho đã ghi và UI đã hiển thị.
- [ ] Retry dùng identity và kết quả cũ thích hợp; không đổi key hay Toggle để che một lỗi nửa đường.
- [ ] Counters được chụp theo từng bước và có Archive_B làm đối chứng chọn instance.
- [ ] Mỗi ca có baseline riêng, chỉ những bước ghi rõ trong ca mới cộng dồn.
- [ ] Report ghi PASS, FAIL, BLOCKED hoặc NOT RUN theo bằng chứng thực tế và tách PIE khỏi packaged build.

Giao tiếp tốt không phải là tìm một node “đúng nhất” cho toàn bộ project. Đó là để mỗi đường liên lạc thể hiện đúng ai có trách nhiệm, dữ liệu nào được tin ở thời điểm nào và chuyện gì phải làm khi một bước không thành công.

## Tài liệu tham khảo

Nguồn khái niệm chính đối chiếu ở UE 5.6. API Component/EndPlay bổ trợ mang nhãn 5.5; Blueprint API Set Text/Is Valid hiện được trang mở hiển thị 5.9. Các link API đặt cạnh phần dùng; luôn kiểm pin trong engine.

- [Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): căn cứ chọn cơ chế.
- [How To Use Blueprint Communications](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communications-in-unreal-engine?application_version=5.6): reference và instance.
- [Implement Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6): implementation và Message.
- [Binding and Unbinding](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): scope subscription.
- [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): input/output và pure/impure.
- [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): class/local và tái sử dụng.
