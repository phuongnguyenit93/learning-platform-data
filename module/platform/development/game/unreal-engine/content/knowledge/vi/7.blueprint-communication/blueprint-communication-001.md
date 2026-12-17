# Lấy và truyền tham chiếu đối tượng tại thời điểm khởi tạo

> **Trọng tâm bài học:** Một biến đúng kiểu chỉ cho biết đối tượng nào có thể được nhận, chưa chứng minh đã nhận đúng instance hoặc đối tác đã sẵn sàng. **Nguyên tắc cốt lõi:** truyền phụ thuộc qua một điểm khởi tạo rõ ràng, xác nhận danh tính và readiness trước khi mở đường gửi, rồi kiểm lại điều kiện tại nơi sử dụng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Actor Object Reference, Actor Class Reference, asset Blueprint và Actor instance trong World.
2. Gán một đối tác đã đặt trong Level bằng Instance Editable mà không nhầm Class Defaults với cấu hình của instance.
3. Truyền đối tác vào Actor mới qua Expose on Spawn, giữ đúng Return Value và giải thích giới hạn của một lệnh Set thực hiện sau Spawn.
4. Thiết kế hàm Inject cho trường hợp đối tác chỉ có sau, với trạng thái chờ rõ ràng thay vì đoán thứ tự BeginPlay.
5. Tách kiểm tra tham chiếu hợp lệ, đúng danh tính, sẵn sàng và chấp nhận nghiệp vụ thành các cổng độc lập.
6. Dựng bàn thử hai receiver, một producer và driver để chứng minh yêu cầu không gửi nhầm instance, không tự chọn đối tượng đầu tiên và không tự chuyển sang fallback sau lỗi.

## 1. Bối cảnh: biết class chưa có nghĩa là đã biết đối tác

Một bảng bảo tàng cần gửi số vật phẩm tới một trạm tiếp nhận. Có hai trạm cùng Blueprint; gán nhầm trạm bên cạnh vẫn có thể Compile và gọi thành công. Đây là lỗi chọn instance, không phải lỗi kiểu.

Bài dùng Blueprint trong một World đơn người chơi, không replication, RPC, save/load, streaming hoặc công việc bất đồng bộ. Graph và số liệu là thiết kế **chưa chạy Unreal**. Giữ quan sát là NOT RUN tới khi tự thực hiện.

| Đang có | Nó nhận diện gì? | Còn thiếu gì? |
|---|---|---|
| Asset BP_RP_Receiver | Định nghĩa Blueprint class | Instance đích trong World |
| Receiver Class Reference | Loại dùng khi tạo Actor | Object sống để nhận lời gọi |
| Object Reference tới Receiver_A | Một instance cụ thể | Nó đúng vai trò và Ready không |
| Name RX-A | ID theo quy ước bài | Tham chiếu sống thực hiện vai trò đó |

[Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) phân biệt kiểu giá trị và tham chiếu. Các biến đối tác ở đây là **Object Reference**, không phải Class Reference. Name RX-A không phải ID toàn cục do engine cấp.

Gán reference không tạo bản sao Actor. Hai producer cùng trỏ A chia sẻ cùng receiver A. Cast cũng không tạo hoặc tự tìm đúng object; nó làm việc trên một object đã có.

## 2. Chọn người cấp phụ thuộc trước khi chọn node

| Hoàn cảnh | Người biết đối tác | Điểm cấp trong bài |
|---|---|---|
| Cả hai đã đặt trong Level | Người lắp Level | Instance Editable trên producer |
| Driver tạo producer và đã giữ receiver | Driver | Pin Expose on Spawn |
| Producer có trước lúc đối tác được chọn | Bộ phận ghép nối tính năng | InjectTarget và cổng NoRoute trước đó |
| Không chỉ định chính và cho phép dự phòng | Người cấu hình đã duyệt nhánh | Intent cùng fallback được khai báo trước |

Producer biết class receiver để gọi API cụ thể. Đây là phụ thuộc trực tiếp có chủ ý cho fixture nhỏ. Interface có thể mở rộng loại receiver, nhưng không tự chọn object hoặc làm nó Ready.

Tài liệu [Blueprint Communications](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communications-in-unreal-engine?application_version=5.6) minh họa cấp reference của Actor đã đặt và giữ Return Value của Actor mới tạo. Bài dùng dữ kiện riêng và thêm kiểm identity/readiness.

Không suy receiver từ attach parent, Actor Owner, Self hoặc vị trí Outliner. Bàn thử không dùng Get All Actors of Class rồi Get 0. Thiếu dữ kiện lựa chọn thì trả lỗi, không tìm đại một đối tác khác.

## 3. Tách validity, identity và readiness

Pin BP_RP_Receiver Object Reference nhận được cả A lẫn B cùng class. Vì vậy driver kiểm **object equality** và producer kiểm ReceiverId theo hợp đồng. Không sửa ID của B để che việc chọn nhầm B.

```text
Is Valid(Target)
Target.ReceiverId == ExpectedId
Target.EndpointState == Ready
Target.ReceiveParcel(Amount) == Applied
```

Đây là bốn câu hỏi khác nhau. API [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid) hiện hiển thị 5.9; đối chiếu tooltip ở engine đang dùng. Một object hợp lệ có thể Idle hoặc đã Close nghiệp vụ.

Producer tách AssignedTarget là **input** khỏi BoundTarget là **đích đã kiểm và chấp nhận**. Acquire lỗi không được để lại nửa route; config đổi sau commit không được tự đổi đích.

Không dựa vào “Actor nằm trên Outliner trước thì BeginPlay trước”. [Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6) mô tả nhiều đường load/PIE/spawn. Hook của producer không phải chứng nhận mọi đối tác đã Ready.

Trong fixture, bPlayEntered ghi nhận chính Actor đã vào BeginPlay; OpenReceiver mới công bố readiness. Driver kích hoạt thử tường minh, kiểm điều kiện ngay lúc gọi. Nếu quá sớm, báo BLOCKED và không chạy case; không thêm Delay cố định hoặc vòng lặp chờ vô hạn để đoán readiness.

## 4. Sản phẩm mẫu: đặc tả RefParcel

RefParcel chỉ chuyển số đơn vị vật phẩm ảo, không phải hệ thống giao dịch qua mạng. Tạo các asset trong `/Game/RefParcelLab`:

```text
Types: E_RP_InitMode, E_RP_PrimaryIntent, E_RP_RouteSource,
       E_RP_EndpointState, E_RP_Result, E_RP_Case,
       ST_RP_EndpointSnapshot, ST_RP_ProducerSnapshot
Blueprints: BP_RP_Receiver, BP_RP_Producer, BP_RP_Driver
Maps: L_RefParcelLab
```

Đặt các Actor sau; vị trí chỉ giúp nhìn, không dùng để chọn đích:

| Label | Class | Location cm | Vai trò |
|---|---|---|---|
| Receiver_A | BP_RP_Receiver | (-200,0,100) | ID RX-A |
| Receiver_B | BP_RP_Receiver | (200,0,100) | ID RX-B |
| Producer_Placed | BP_RP_Producer | (0,-200,100) | Lắp bằng Details |
| RefParcel_Driver | BP_RP_Driver | (0,-400,100) | Cấp ref và chạy case |

Tắt collision/physics phần nhìn. Producer có SceneRoot và Text Render tùy chọn; không cần tài nguyên ngoài.

### 4.1. Kiểu và hợp đồng kết quả

| Enum | Giá trị |
|---|---|
| InitMode | Configured, Injected |
| PrimaryIntent | Specified, Unspecified |
| RouteSource | None, Assigned, Fallback, Injected |
| EndpointState | NotBegun, Idle, Ready, Closed |
| Case | R1_Placed, R2_SpawnPin, R3_Inject, R4_WrongIdentity, R5A_NotReady, R5B_InvalidRequired, R6A_FallbackClose, R6B_TargetEnds |

Các enum đều dùng prefix `E_RP_`. E_RP_Result chứa:

```text
Routed, Opened, RouteAlreadySet, Applied,
ProducerClosed, ProducerNotBegun, WrongMode, NoRoute,
InvalidPrimary, MissingPrimary, InvalidFallback, AmbiguousConfig,
InvalidTarget, BadExpectedId, IdentityMismatch,
ReceiverNotBegun, ReceiverNotReady, ReceiverClosed,
BadAmount, CapacityExceeded
```

Mỗi đường return phải gán Result rõ ràng, không mặc định thành công.

Receiver Capacity=20, Total=0, AcceptedCalls=0. Amount chỉ là Integer 1..10. Không nhận một phần: vượt Capacity thì không ghi Total hoặc Calls. Hai lần Send mới là hai lệnh; bài không hứa chống duplicate mạng.

```text
Chưa route -> không gọi ReceiveParcel.
Route đã commit -> không tự đổi đích.
Không Applied -> không tăng bộ đếm thành công.
Chỉ receiver đã chốt chịu tác động.
```

### 4.2. Snapshot

ST_RP_EndpointSnapshot gồm ReceiverId:Name, State:E_RP_EndpointState, Total:Integer và AcceptedCalls:Integer.

ST_RP_ProducerSnapshot gồm Mode:E_RP_InitMode; bPlayEntered, bClosed, bRouteCommitted, bBeginSawAssignedTarget:Boolean; Source:E_RP_RouteSource; BoundReceiverId:Name; AcceptedSends và SentUnits:Integer.

Hàm đọc producer trả thêm BoundTarget ở output Object Reference riêng để driver so bằng identity. JSON chỉ ghi vai trò/ID, không coi object pointer là dữ liệu bền vững.

## 5. Dựng receiver: sẵn sàng phải được công bố rõ ràng

### 5.1. Component và biến của BP_RP_Receiver

Tạo Blueprint class kế thừa Actor:

```text
BP_RP_Receiver
  SceneRoot
    BodyMesh          chỉ phục vụ nhìn, không collision
    StatusText        Text Render, không chứa luật nhận
```

BodyMesh có thể dùng Cube mặc định của engine. Không chỉnh asset Cube nguồn. Scale của mesh chỉ là minh họa, không ảnh hưởng sức chứa.

Biến cấu hình `ReceiverId` có kiểu Name, Instance Editable, mặc định None. Tại Level, gán A là RX-A và B là RX-B. Các biến runtime dưới đây không Instance Editable:

| Biến | Mặc định | Nơi ghi |
|---|---:|---|
| bPlayEntered | false | BeginPlay |
| bReady | false | BeginPlay, OpenReceiver, CloseReceiver, EndPlay |
| bClosed | false | BeginPlay, CloseReceiver, EndPlay |
| Total | 0 | BeginPlay, ReceiveParcel |
| AcceptedCalls | 0 | BeginPlay, ReceiveParcel |

Ở bàn thử, không đặt tổng ban đầu qua Details. Nếu dữ liệu thực tế cần tổng từ một nguồn lưu trữ, phải thêm một giai đoạn nạp có kiểm tra riêng.

### 5.2. BeginPlay chỉ mở phiên của receiver

Nối Event BeginPlay theo thứ tự:

```text
Set bPlayEntered = true
Set bClosed = false
Set bReady = false
Set Total = 0
Set AcceptedCalls = 0
RefreshReceiverText
```

Không tìm producer. Không gửi thông báo rằng mọi thứ đã sẵn sàng. Chưa OpenReceiver thì receiver ở Idle, dù object đã sống và có Component.

Construction Script, nếu dùng, chỉ dựng phần nhìn từ cấu hình của chính receiver. Không đọc AssignedTarget của một Actor khác, không gửi gói, không tăng bộ đếm.

### 5.3. ReadEndpoint là một lần đọc có mốc

Tạo function public `ReadEndpoint`, bỏ Pure để caller có dây exec chụp kết quả tại một điểm cụ thể. Function có output Snapshot kiểu ST_RP_EndpointSnapshot.

Tính State theo thứ tự ưu tiên:

```text
if bClosed:
    State = Closed
else if not bPlayEntered:
    State = NotBegun
else if bReady:
    State = Ready
else:
    State = Idle

Snapshot = Make ST_RP_EndpointSnapshot(
    ReceiverId,
    State,
    Total,
    AcceptedCalls
)
Return Snapshot
```

Function không ghi trạng thái receiver. Chọn impure ở đây là quy ước của fixture để driver dễ ghi mốc đọc; không phải kết luận rằng mọi getter Blueprint đều nên có exec.

Caller phải kiểm Is Valid trước khi gọi. Không dùng chính ReadEndpoint làm phép kiểm một object đã hết sử dụng.

### 5.4. OpenReceiver có thể gọi lại mà không xóa dữ liệu

Tạo function public `OpenReceiver` trả Result:

1. Nếu bClosed, trả ReceiverClosed.
2. Nếu chưa bPlayEntered, trả ReceiverNotBegun.
3. Nếu ReceiverId bằng Name None, trả BadExpectedId; không mở.
4. Ghi bReady = true, RefreshReceiverText.
5. Trả Opened để báo endpoint đã mở; đây không phải kết quả chốt route của producer.

Log vẫn ghi phase `OpenReceiver` để phân biệt nơi đã xác nhận. Không dùng một giá trị thành công chung rồi bỏ qua function nào thực sự chạy.

Gọi Open lần hai giữ nguyên Total và AcceptedCalls. Tuyệt đối không đặt Total = 0 trong Open chỉ để case dễ chạy lại. Mỗi case độc lập bắt đầu bằng một phiên PIE mới.

### 5.5. ReceiveParcel kiểm lại tại nơi ghi

Tạo function public, impure:

```text
ReceiveParcel(
    ExpectedReceiverId: Name,
    Amount: Integer
) -> (
    Result: E_RP_Result,
    TotalAfter: Integer,
    AcceptedCallsAfter: Integer
)
```

Đặt hai output số theo Total và AcceptedCalls hiện tại trước khi đi vào Branch. Các nhánh từ chối vì vậy vẫn trả snapshot hiện hành, không trả số 0 giả.

Thứ tự graph:

```text
ReceiveParcel
  nếu bClosed -> ReceiverClosed
  nếu not bPlayEntered -> ReceiverNotBegun
  nếu not bReady -> ReceiverNotReady
  nếu ExpectedReceiverId == None -> BadExpectedId
  nếu ExpectedReceiverId != ReceiverId -> IdentityMismatch
  nếu Amount < 1 hoặc Amount > 10 -> BadAmount
  nếu Total > 20 - Amount -> CapacityExceeded

  Total = Total + Amount
  AcceptedCalls = AcceptedCalls + 1
  RefreshReceiverText
  Result = Applied
  TotalAfter = Total
  AcceptedCallsAfter = AcceptedCalls
  Return
```

Amount được kiểm trước biểu thức `20 - Amount`. Với miền Amount nhỏ, điều kiện sức chứa vừa rõ vừa tránh cộng một đầu vào tùy ý vào Total trước khi kiểm.

Bài không phát callback ra producer trong ReceiveParcel. Nó hoàn thành đồng bộ và không có latent node. Vì vậy, những bảng số liệu chính không phụ thuộc thứ tự một listener bên ngoài.

### 5.6. CloseReceiver và EndPlay

CloseReceiver không Destroy Actor. Nó:

```text
Set bClosed = true
Set bReady = false
RefreshReceiverText
```

Gọi lại vẫn cho cùng trạng thái đóng và không thay Total. EndPlay cũng đóng cổng như vậy. Đây là đóng nghiệp vụ, không phải bằng chứng bộ nhớ đã được giải phóng.

Sau Close, một object có thể vẫn Is Valid nhưng ReadEndpoint báo Closed. Sau Destroy hoặc kết thúc World, caller phải kiểm lại validity thay vì cố gọi ReadEndpoint để xem trạng thái cuối. Muốn ghi số liệu sau đó, dùng snapshot đã lấy khi receiver còn hợp lệ.

RefreshReceiverText chỉ Format Text từ ID, State, Total, AcceptedCalls rồi Set Text trên StatusText. Không dùng Refresh để gọi lại Open hoặc Receive. API [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) hiện tra được ở 5.9; nếu engine khác, xác nhận Target là Text Render Component và input là Text.

## 6. Dựng producer: cấu hình trước, chốt route sau

### 6.1. Input và trạng thái runtime

BP_RP_Producer kế thừa Actor, có SceneRoot, StatusText tùy chọn, không Tick. Các input sau đều Instance Editable và Expose on Spawn:

| Biến | Kiểu | Default |
|---|---|---|
| InitMode | E_RP_InitMode | Configured |
| PrimaryIntent | E_RP_PrimaryIntent | Specified |
| AssignedTarget | BP_RP_Receiver Object Reference | None |
| ExpectedPrimaryId | Name | RX-A |
| bAllowFallback | Boolean | false |
| FallbackTarget | BP_RP_Receiver Object Reference | None |
| ExpectedFallbackId | Name | None |

**Intent là ý định, không suy từ pointer lỗi.** Specified yêu cầu đối tác chính cụ thể; invalid thì dừng. Unspecified xác nhận cấu hình không có chính, mới được xét fallback đã duyệt. Điều này ngăn đối tác bị hủy biến thành quyền tự chuyển đích.

Biến runtime không Instance Editable:

```text
bPlayEntered=false; bClosed=false; bRouteCommitted=false
BoundTarget=None; BoundReceiverId=None; RouteSource=None
AcceptedSends=0; SentUnits=0; bBeginSawAssignedTarget=false
```

BeginPlay đặt lại runtime của phiên, bPlayEntered=true và chụp bBeginSawAssignedTarget=Is Valid(AssignedTarget). Sau đó chỉ RefreshProducerText; **không Acquire hoặc Send**. Construction Script không dùng đối tác để phát hành vi runtime.

### 6.2. TryCommitCandidate: nơi duy nhất ghi route

Function private impure nhận Candidate:Object Reference, ExpectedId:Name, ProposedSource:E_RP_RouteSource, trả Result. Chỉ được gọi sau cổng producer ở API công khai.

```text
Nếu not Is Valid(Candidate): Return InvalidTarget
Nếu ExpectedId == None: Return BadExpectedId
Nếu ProposedSource == None: Return AmbiguousConfig
Candidate.ReadEndpoint -> SnapshotLocal
Nếu SnapshotLocal.ReceiverId != ExpectedId: Return IdentityMismatch
Nếu State == NotBegun: Return ReceiverNotBegun
Nếu State == Closed: Return ReceiverClosed
Nếu State != Ready: Return ReceiverNotReady

BoundTarget = Candidate
BoundReceiverId = SnapshotLocal.ReceiverId
RouteSource = ProposedSource
bRouteCommitted = true
RefreshProducerText
Return Routed
```

Không ghi BoundTarget trước kiểm tra. Khối commit không gọi logic ngoài, không Delay/Broadcast. Fixture đồng bộ không có callback tái nhập tại đây.

### 6.3. AcquireConfiguredRoute

Function public impure không input, trả Result:

```text
Nếu bClosed: Return ProducerClosed
Nếu not bPlayEntered: Return ProducerNotBegun
Nếu bRouteCommitted: Return RouteAlreadySet
Nếu InitMode != Configured: Return WrongMode

Nếu PrimaryIntent == Specified:
    Nếu not Is Valid(AssignedTarget): Return InvalidPrimary
    Return TryCommitCandidate(AssignedTarget, ExpectedPrimaryId, Assigned)

Nếu PrimaryIntent == Unspecified:
    Nếu AssignedTarget != None: Return AmbiguousConfig
    Nếu not bAllowFallback: Return MissingPrimary
    Nếu not Is Valid(FallbackTarget): Return InvalidFallback
    Return TryCommitCandidate(FallbackTarget, ExpectedFallbackId, Fallback)
```

Specified nhưng invalid **không** đi xuống nhánh fallback. Lỗi readiness trước commit được phép thử lại tường minh sau Open; sau commit chỉ trả RouteAlreadySet, không reset hay đổi đích.

### 6.4. InjectTarget

Function public impure nhận Candidate và ExpectedId:

```text
Nếu bClosed: Return ProducerClosed
Nếu not bPlayEntered: Return ProducerNotBegun
Nếu bRouteCommitted: Return RouteAlreadySet
Nếu InitMode != Injected: Return WrongMode
Return TryCommitCandidate(Candidate, ExpectedId, Injected)
```

Inject không ghi AssignedTarget. Nó chốt BoundTarget từ cuộc gọi hiện tại. Inject lần hai sau thành công không phải lệnh rebind.

### 6.5. SendParcel

Function public impure nhận Amount:Integer, trả Result và ReceiverTotalAfter:Integer. Output số mặc định 0 khi cổng chặn trước lời gọi **không phải** dữ liệu sống của đối tác.

```text
Nếu bClosed: Return ProducerClosed
Nếu not bPlayEntered: Return ProducerNotBegun
Nếu not bRouteCommitted: Return NoRoute
Nếu Amount < 1 hoặc Amount > 10: Return BadAmount
Nếu not Is Valid(BoundTarget): Return InvalidTarget

BoundTarget.ReadEndpoint -> EndpointBeforeLocal
Nếu EndpointBeforeLocal.ReceiverId != BoundReceiverId: Return IdentityMismatch
Nếu State == Closed: Return ReceiverClosed
Nếu State == NotBegun: Return ReceiverNotBegun
Nếu State != Ready: Return ReceiverNotReady

BoundTarget.ReceiveParcel(BoundReceiverId, Amount)
    -> ResultLocal, TotalAfterLocal, CallsAfterLocal
Nếu ResultLocal != Applied:
    ReceiverTotalAfter = TotalAfterLocal
    Return ResultLocal

AcceptedSends = AcceptedSends + 1
SentUnits = SentUnits + Amount
ReceiverTotalAfter = TotalAfterLocal
RefreshProducerText
Return Applied
```

Cả ReadEndpoint và ReceiveParcel dùng **chính BoundTarget**, không quay sang AssignedTarget hoặc tìm lại Actor. Receiver vẫn kiểm ở chỗ ghi.

SentUnits là đóng góp của producer này, không phải Total toàn receiver nếu có nhiều producer. Không đặt tổng receiver theo SentUnits của một producer.

### 6.6. Đóng và đọc lại

CloseRoute đặt bClosed=true trước, rồi bRouteCommitted=false; xóa BoundTarget, BoundReceiverId và RouteSource về None, Refresh. Không reset AcceptedSends/SentUnits và không mở lại producer trong fixture. EndPlay dùng cùng đường đóng.

ReadProducerSnapshot là function impure trả struct đã định nghĩa cùng output BoundTarget, không đọc receiver hoặc mở route.

Nếu thêm listener sau này, tháo **đúng handler mình bind** trước khi mất source reference cần unbind. Không Unbind All để dọn hộ đối tượng khác. [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6) mô tả thao tác đó; fixture chính không cần dispatcher.

## 7. Ba lối cấp tham chiếu và thời điểm chúng có hiệu lực

### 7.1. Gán instance đã đặt trong Level

Chọn Producer_Placed ở World Outliner, không chọn asset producer trong Content Browser. Trong Details đặt:

```text
InitMode = Configured
PrimaryIntent = Specified
AssignedTarget = Receiver_A
ExpectedPrimaryId = RX-A
bAllowFallback = false
FallbackTarget = None
ExpectedFallbackId = None
```

Dùng picker hoặc eyedropper để chọn đúng A. Sau khi chọn, kiểm cả Actor label trong Outliner và ID trong Details của receiver. Không chỉ nhìn thumbnail hoặc tên class.

Compile Blueprint để các biến hiện đúng. Save Level lưu việc lắp ghép này. Không coi Save Blueprint là thao tác lưu mọi override của Actor đã đặt.

Đường gửi vẫn chưa mở cho tới khi driver gọi AcquireConfiguredRoute và nhận Routed.

### 7.2. Cấp qua Expose on Spawn

Driver đã giữ Receiver_B, vì vậy nó là nơi đúng để tạo producer cho B. Đặt Class của Spawn Actor from Class thành BP_RP_Producer để các pin cấu hình có kiểu cụ thể.

```text
Spawn Actor from Class:
    Class = BP_RP_Producer
    SpawnTransform = Location(0, 200, 100), Rotation(0,0,0), Scale(1,1,1)
    CollisionHandlingOverride = AlwaysSpawn
    InitMode = Configured
    PrimaryIntent = Specified
    AssignedTarget = Receiver_B
    ExpectedPrimaryId = RX-B
    bAllowFallback = false
    FallbackTarget = None
    ExpectedFallbackId = None

Return Value -> Is Valid -> Set SpawnedProducer
SpawnedProducer -> ReadProducerSnapshot
SpawnedProducer -> AcquireConfiguredRoute
```

Producer chỉ có SceneRoot và Text Render không collision, nên AlwaysSpawn trong fixture nhằm loại một nguyên nhân thất bại không thuộc mục tiêu liên kết. Không biến lựa chọn đó thành chính sách spawn chung cho trò chơi.

Trang [Spawn Actor from Class](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Game/SpawnActorfromClass) hiện hiển thị API 5.9; pin bổ sung và giao diện cần đối chiếu với bản đang dùng. Quy tắc của bài là giữ Return Value chính xác, kiểm validity rồi mới gọi hàm, không tìm lại bằng danh sách Actor.

Expose on Spawn là đường cấp property trong quy trình tạo của node Blueprint. Nó không đợi receiver Ready, không tạo receiver và không khiến caller được phép bỏ kiểm tra kết quả spawn.

### 7.3. Inject sau khi tạo

Tạo producer với InitMode=Injected, AssignedTarget=None. Giữ Return Value. Chưa Inject thì SendParcel trả NoRoute.

Sau khi driver đã xác nhận A Ready:

```text
SpawnedProducer.InjectTarget(
    Candidate = Receiver_A,
    ExpectedId = RX-A
) -> Result

Branch Result == Routed
    True: SendParcel(2)
    False: Ghi Result và dừng nhánh gửi
```

Đây là khởi tạo hai bước do ứng dụng thiết kế. Không gọi nó “deferred spawn” theo nghĩa API C++ chỉ vì Inject xảy ra sau Spawn. Actor có thể đã hoàn thành BeginPlay trước lời gọi Inject; bài đã chủ ý làm BeginPlay an toàn khi chưa có route.

### 7.4. Set sau Spawn không quay ngược thời gian

Giả sử driver Spawn producer mà không cấp AssignedTarget, rồi sau Return Value mới Set AssignedTarget=A. bBeginSawAssignedTarget vẫn false nếu snapshot ở BeginPlay đã được chụp khi đầu vào còn thiếu.

Điều đó không có nghĩa một setter sau Spawn luôn sai. Nếu producer chưa dùng phụ thuộc và có API mở route tường minh sau khi Set, nó vẫn có thể khởi tạo hợp lệ. Nhưng setter không sửa lại các công việc hoặc snapshot đã xảy ra trước đó.

Vì vậy, cần nói rõ nhu cầu:

- Nếu BeginPlay hoặc construction cần đầu vào, truyền bằng đúng đường tạo trước giai đoạn đó.
- Nếu đối tác chỉ có sau, làm trạng thái Unbound an toàn và Inject rõ ràng.
- Không vừa yêu cầu BeginPlay dùng đối tác, vừa trông chờ một Set chỉ thực hiện sau khi Spawn trả về.

## 8. Dựng driver và lấy bằng chứng đúng instance

BP_RP_Driver có SceneRoot; ReceiverA, ReceiverB và PlacedProducer là Object Reference đúng kiểu, Instance Editable, được gán trực tiếp trong Level. Case là E_RP_Case. SpawnedProducer chỉ ghi từ Return Value đã kiểm tra.

Driver BeginPlay chỉ ghi bDriverPlayEntered=true. Trong Level Blueprint, tạo reference tới RefParcel_Driver từ Actor đã chọn, nối phím I **Pressed** vào RunCase. Không dùng Repeat hoặc hai đường input đồng thời. Nếu dự án dùng Enhanced Input riêng, nối một action thử nghiệm đã có vào cùng RunCase.

[Level Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6) hướng dẫn lấy reference Actor; [Input Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/input-overview-in-unreal-engine?application_version=5.6) giải thích input priority. Focus/input lỗi không đồng nghĩa reference lỗi.

### 8.1. RunCase kiểm baseline trước khi gây hiệu ứng

1. Nếu bCaseStarted=true, ghi AlreadyRun và dừng.
2. Kiểm Is Valid ba ref; ReceiverA != ReceiverB bằng object equality.
3. ReadEndpoint A/B và ReadProducerSnapshot.
4. Nếu chưa vào phiên, báo BLOCKED: NotBegun, chưa khóa case.
5. Yêu cầu ID A=RX-A, B=RX-B, Total/Calls đều 0.
6. Yêu cầu placed producer chưa route, chưa đóng.
7. Chỉ khi đúng mới bCaseStarted=true và chạy case.
8. Open A/B, yêu cầu Opened; riêng R5A chỉ Open B ban đầu.

Baseline bẩn thì dừng PIE và dùng phiên mới. Không reset Total trong driver để giấu một lần chạy trước.

### 8.2. Trace và snapshot

```text
RunId | Step | ProducerRole | Phase | Result
BoundRole | BoundId | Source | AcceptedSends | SentUnits
A.State | A.Total | A.AcceptedCalls
B.State | B.Total | B.AcceptedCalls
```

BoundRole lấy từ so sánh BoundTarget với A/B. Không khớp thì UnknownTarget và FAIL; tên hiển thị không thay object equality.

Sau Destroy A ở R6B, chỉ ghi IsValid=false, LastValidSnapshot đã chụp và LiveSnapshot=unavailable. Không gọi getter trên A hoặc dùng snapshot cũ như dữ liệu sống.

### 8.3. Sơ đồ hợp đồng RefParcel

```mermaid
flowchart TD
    A["Caller biết đối tác"] --> B{"Producer vào phiên, chưa đóng?"}
    B -- "Không" --> X["Chặn, ghi lý do"]
    B -- "Có" --> C{"Đã commit?"}
    C -- "Có" --> Y["Giữ route, từ chối mở lại"]
    C -- "Chưa" --> D{"Configured hay Injected?"}
    D -- "Configured" --> E{"PrimaryIntent?"}
    E -- "Specified" --> F["AssignedTarget, không tự fallback"]
    E -- "Unspecified" --> G["Kiểm fallback được duyệt"]
    D -- "Injected" --> H["Candidate từ Inject"]
    F --> I{"Valid, ID đúng, Ready?"}
    G --> I
    H --> I
    I -- "Không" --> X
    I -- "Có" --> J["Commit ref và ID"]
    J --> K["Send kiểm lại đích"]
    K --> L["Receiver kiểm và ghi"]
    L --> M["Applied hoặc từ chối rõ"]
```

Đây không phải sơ đồ lifecycle engine: caller lựa chọn, producer ghép nối, receiver quyết định ghi.

## 9. Tám lượt độc lập từ cùng baseline

Mỗi mục là một phiên PIE mới; chỉ các bước trong cùng mục chạy nối tiếp. A/B ban đầu Total=0, AcceptedCalls=0. Các giá trị dưới đây là **mong đợi theo thiết kế**, không phải log Unreal đã chạy.

Trong bảng, A/B ghi Total/AcceptedCalls; P ghi AcceptedSends/SentUnits. Ghi cả snapshot thực và đúng instance, không sửa expected để khớp ảnh.

### 9.1. R1: instance đã đặt

Producer_Placed: Configured, Specified, AssignedTarget=A, ExpectedPrimaryId=RX-A, không fallback. Sau Open A/B:

| Bước | Lời gọi | Result / route | A | B | P |
|---|---|---|---|---|---|
| 0 | ReadProducerSnapshot | BeginSaw=true, chưa route | 0/0 | 0/0 | 0/0 |
| 1 | Acquire | Routed, Bound=A, Source=Assigned | 0/0 | 0/0 | 0/0 |
| 2 | Send 3 | Applied | 3/1 | 0/0 | 1/3 |
| 3 | Acquire lại | RouteAlreadySet, không reset | 3/1 | 0/0 | 1/3 |
| 4 | Send 2 | Applied | 5/2 | 0/0 | 2/5 |

Chỉ Total=5 trên một bảng không đủ. BoundTarget phải bằng object A; B phải giữ 0.

### 9.2. R2: pin spawn cấp B

Không dùng Producer_Placed. Driver Spawn producer như mục 7.2, giữ Return Value:

1. Is Valid Return Value phải true; false thì BLOCKED, không gọi tiếp.
2. Snapshot BeginSawAssignedTarget=true, chưa route.
3. Acquire trả Routed; BoundTarget=B, BoundId=RX-B, Source=Assigned.
4. Send 4 Applied: B=4/1, P=1/4; A=0/0.

Source vẫn Assigned vì producer nhận AssignedTarget. Driver báo Acquisition=SpawnPin để phân biệt cách lắp. Nếu gửi trên Producer_Placed thay Return Value thì không đạt R2; chọn đúng Debug Object để kiểm.

### 9.3. R3: Inject sau khi tạo

Spawn producer Mode=Injected, AssignedTarget=None, PrimaryIntent=Unspecified, bAllowFallback=false. A/B Ready.

| Bước | Lời gọi | Result | A | B | P |
|---|---|---|---|---|---|
| 0 | Read snapshot | BeginSaw=false, Unbound | 0/0 | 0/0 | 0/0 |
| 1 | Send 1 trước Inject | NoRoute | 0/0 | 0/0 | 0/0 |
| 2 | Inject(A,RX-A) | Routed, Source=Injected | 0/0 | 0/0 | 0/0 |
| 3 | Send 2 | Applied | 2/1 | 0/0 | 1/2 |
| 4 | Inject(B,RX-B) | RouteAlreadySet | 2/1 | 0/0 | 1/2 |
| 5 | Send 1 | Applied trên A | 3/2 | 0/0 | 2/3 |

BeginSaw vẫn false: dữ kiện quá khứ không được sửa sau Inject. R3 chứng minh Unbound an toàn và không tự rebind.

### 9.4. R4: đúng class, sai identity

Spawn producer Configured, Specified, AssignedTarget=B nhưng ExpectedPrimaryId=RX-A. A/B Ready.

Acquire trả IdentityMismatch; bRouteCommitted=false, BoundTarget=None, Source=None. Send 2 trả NoRoute. A/B/P đều 0.

Trên phiên mới, sửa đúng input: muốn B thì expected RX-B; muốn A thì truyền A. Không đổi ID trên B thành RX-A để vượt Branch. Typed pin chỉ đảm bảo class tương thích.

### 9.5. R5A: valid nhưng chưa Ready

Placed producer trỏ A/RX-A đúng; driver chỉ Open B ban đầu.

| Bước | Lời gọi | Result | A.State | A |
|---|---|---|---|---|
| 0 | Snapshot producer | BeginSaw=true | Idle | 0/0 |
| 1 | Acquire | ReceiverNotReady | Idle | 0/0 |
| 2 | Send 1 | NoRoute | Idle | 0/0 |
| 3 | Open A | Opened | Ready | 0/0 |
| 4 | Acquire lại | Routed, Bound=A | Ready | 0/0 |
| 5 | Send 5 | Applied | Ready | 5/1 |

P=1/5, B=0/0. Không cần Delay/Tick: driver tạo thứ tự rõ ràng. Lần thất bại chưa commit cho phép thử lại tường minh sau Open.

### 9.6. R5B: chính được yêu cầu nhưng thiếu

Đổi cấu hình placed producer trước PIE:

```text
InitMode=Configured; PrimaryIntent=Specified
AssignedTarget=None; ExpectedPrimaryId=RX-A
bAllowFallback=true; FallbackTarget=Receiver_B; ExpectedFallbackId=RX-B
```

A/B Ready. Acquire phải InvalidPrimary; Send 2 phải NoRoute; A/B/P đều 0. bAllowFallback không ghi đè ý định Specified. Đây là lỗi cấu hình, không phải quyền gửi thay trạm.

### 9.7. R6A: dự phòng được duyệt và đóng route

Cấu hình trước PIE:

```text
InitMode=Configured; PrimaryIntent=Unspecified
AssignedTarget=None; ExpectedPrimaryId=None
bAllowFallback=true; FallbackTarget=Receiver_B; ExpectedFallbackId=RX-B
```

1. Acquire Routed, Source=Fallback, Bound=B.
2. Send 2 Applied: B=2/1, A=0/0, P=1/2.
3. CloseRoute: bClosed=true; BoundTarget/ID/Source=None.
4. Send 1 và Acquire đều ProducerClosed; B/P không đổi.
5. CloseRoute lần nữa vẫn đóng, không reset bộ đếm.

Nhánh bổ sung: Unspecified nhưng AssignedTarget còn A phải AmbiguousConfig. Không vừa nói thiếu chính vừa giữ một object chính mà không giải thích.

### 9.8. R6B: đối tác đã chốt đóng hoặc hết sử dụng

Placed producer Specified, AssignedTarget=A, expected RX-A. Bật fallback B/RX-B để chứng minh không tự chuyển đích. Open A/B.

| Bước | Thao tác | Mong đợi |
|---|---|---|
| 1 | Acquire, Send 1 | Routed rồi Applied; A=1/1, P=1/1 |
| 2 | CloseReceiver A, chụp snapshot | A Closed, Total=1, Calls=1 |
| 3 | Send 2 | ReceiverClosed, B=0/0, P không đổi |
| 4 | Driver Destroy Actor A trong fixture | Ghi thao tác trên đúng instance |
| 5 | Kiểm Is Valid A | Khi false: LiveSnapshot=unavailable, không gọi getter |
| 6 | Send 2 khi BoundTarget invalid | InvalidTarget; B vẫn 0/0 |
| 7 | CloseRoute | Producer đóng, ref được xóa, số liệu thành công giữ |

Bước 6 phụ thuộc bằng chứng validity ở bước 5. Chưa quan sát được thì FAIL/BLOCKED, không tự điền InvalidTarget. Không hứa reference lập tức thành None hoặc bộ nhớ đã thu hồi. Dùng LastValidSnapshot cho dữ kiện trước Destroy, không giả vờ là dữ liệu sống.

B đóng góp 0 trong toàn nhánh: mất hoặc đóng đối tác chính là lý do dừng route đã chốt, không phải quyền failover.

## 10. Hồ sơ bàn giao và tiêu chí chấp nhận

Nộp các Blueprint, types và Level của RefParcel cùng cấu hình trước chạy, pin Spawn hoặc tham số Inject, snapshot Begin, BoundTarget/ID/Source, kết quả từng lời gọi và dữ liệu của cả hai receiver. Ảnh phần nhìn chỉ bổ sung; không chứng minh B chưa bị ghi rồi reset.

Các cổng dưới đây kiểm **đúng case và mốc**; mỗi ca chính bắt đầu bằng phiên mới như mục 9. Chỉ điền PASS sau khi có trace và snapshot thực của đúng instance.

| Mã | Given — mốc đầu | When — thao tác | Then — điều kiện chấp nhận |
|---|---|---|---|
| RP-01 | R1: A/B Ready, producer placed trỏ A/RX-A, tổng đều 0 | Acquire rồi Send 3 và Send 2 theo đúng thứ tự mục 9.1 | BoundTarget bằng A; A=5/2, B=0/0, producer=2/5; không dùng phần nhìn làm bằng chứng duy nhất |
| RP-02 | R1: route A đã commit sau Send 3 | Acquire lần nữa trước Send 2 | RouteAlreadySet; trước Send 2 vẫn A=3/1, producer=1/3, Bound/ID/Source không đổi |
| RP-03 | R2: driver giữ B/RX-B và Return Value của producer mới | Cấp pin spawn, kiểm ref rồi Acquire và Send 4 trên chính Return Value | BeginSaw=true, Source=Assigned, Bound=B; B=4/1, A=0/0, producer=1/4 |
| RP-04 | R3: producer Injected chưa route, A/B Ready | Send 1 trước Inject | NoRoute; Bound=None, A/B/producer đều 0; chưa gọi ReceiveParcel |
| RP-05 | R3: sau cổng RP-04 | Inject A, Send 2, thử Inject B rồi Send 1 | Inject B trả RouteAlreadySet; Bound vẫn A/RX-A, Source=Injected; A=3/2, B=0/0, producer=2/3; BeginSaw vẫn false |
| RP-06 | R4: AssignedTarget=B nhưng ExpectedPrimaryId=RX-A | Acquire rồi Send 2 | IdentityMismatch rồi NoRoute; Bound=None, không commit; A/B/producer đều 0 |
| RP-07 | R5A: A valid nhưng Idle, B Ready | Acquire, Send 1, Open A, Acquire lại và Send 5 | Lần đầu ReceiverNotReady/NoRoute; sau Open Routed/Applied; A=5/1, B=0/0, producer=1/5 |
| RP-08 | R5B: Specified nhưng AssignedTarget=None, fallback B được cấu hình | Acquire rồi Send 2 | InvalidPrimary/NoRoute; Bound=None; A/B/producer đều 0; không dùng fallback để chữa lỗi chọn chính |
| RP-09 | R6A: Unspecified, AssignedTarget=None, fallback B/RX-B hợp lệ | Acquire rồi Send 2 | Source=Fallback, Bound=B; B=2/1, A=0/0, producer=1/2 trước Close |
| RP-10 | R6A: sau RP-09 | CloseRoute, Send 1, Acquire rồi CloseRoute lần nữa | ProducerClosed cho Send/Acquire; ref/ID/Source=None, route không commit; B=2/1 và producer=1/2 được giữ |
| RP-11 | R6B: Specified A đã nhận Send 1, fallback B tồn tại | Close A, Send 2, driver Destroy A rồi kiểm validity trước lời gọi tiếp | Khi A còn valid nhưng Closed: ReceiverClosed; chỉ sau Is Valid=false mới Send để đối chiếu InvalidTarget, không gọi getter A; B=0/0 và producer=1/1 |
| RP-12 | Một ca đã chốt bCaseStarted và hoàn tất đường thử của nó | Nhấn I thêm lần nữa trong cùng phiên | AlreadyRun; không phát lại Acquire/Send và không thay counter vừa ghi |

**Điểm dừng:** baseline hoặc readiness chưa đạt thì BLOCKED và không chạy phần gây hiệu ứng. Nếu kết quả thực khác Then, đánh FAIL, giữ trace và khoanh đúng cổng; không đổi expected hoặc reset receiver để làm bảng đẹp. RP-11 chỉ PASS khi có bằng chứng Destroy trên đúng A và validity đã false; chưa quan sát được mốc đó thì nhánh Destroy vẫn BLOCKED, không suy từ CloseReceiver. Mục chưa chạy phải giữ NOT RUN, kể cả đã tự tính đúng số.

Manifest tham chiếu dưới đây là dữ kiện **mong đợi**, không phải log đã chạy. Giữ observed riêng khi thực hành:

```json
{
  "fixture": "RefParcelLab",
  "map": "/Game/RefParcelLab/Maps/L_RefParcelLab",
  "classes": ["/Game/RefParcelLab/Blueprints/BP_RP_Receiver","/Game/RefParcelLab/Blueprints/BP_RP_Producer","/Game/RefParcelLab/Blueprints/BP_RP_Driver"],
  "types": ["/Game/RefParcelLab/Types/E_RP_InitMode","/Game/RefParcelLab/Types/E_RP_PrimaryIntent","/Game/RefParcelLab/Types/E_RP_RouteSource","/Game/RefParcelLab/Types/E_RP_EndpointState","/Game/RefParcelLab/Types/E_RP_Result","/Game/RefParcelLab/Types/E_RP_Case","/Game/RefParcelLab/Types/ST_RP_EndpointSnapshot","/Game/RefParcelLab/Types/ST_RP_ProducerSnapshot"],
  "instanceRoles": {"A":"Receiver_A / RX-A","B":"Receiver_B / RX-B","placed":"Producer_Placed","driver":"RefParcel_Driver","spawned":"Return Value của từng ca; không tra bằng label"},
  "independentRuns": {
    "R1": {"bound":"A","boundId":"RX-A","source":"Assigned","beginSawAssigned":true,"A":[5,2],"B":[0,0],"producer":[2,5]},
    "R2": {"acquisition":"SpawnPin","bound":"B","boundId":"RX-B","source":"Assigned","beginSawAssigned":true,"A":[0,0],"B":[4,1],"producer":[1,4]},
    "R3": {"acquisition":"Inject","firstSend":"NoRoute","secondInject":"RouteAlreadySet","bound":"A","boundId":"RX-A","source":"Injected","beginSawAssigned":false,"A":[3,2],"B":[0,0],"producer":[2,3]},
    "R4": {"acquire":"IdentityMismatch","send":"NoRoute","bound":null,"routeCommitted":false,"A":[0,0],"B":[0,0],"producer":[0,0]},
    "R5A": {"firstAcquire":"ReceiverNotReady","firstSend":"NoRoute","afterOpen":"Routed","finalSend":"Applied","bound":"A","A":[5,1],"B":[0,0],"producer":[1,5]},
    "R5B": {"acquire":"InvalidPrimary","send":"NoRoute","fallbackUsed":false,"bound":null,"A":[0,0],"B":[0,0],"producer":[0,0]},
    "R6A": {"sourceBeforeClose":"Fallback","boundBeforeClose":"B","A":[0,0],"B":[2,1],"producer":[1,2],"boundAfterClose":null,"sourceAfterClose":"None","closed":true,"sendAfterClose":"ProducerClosed","acquireAfterClose":"ProducerClosed"},
    "R6B": {"lastValidA":[1,1],"lastValidAState":"Closed","B":[0,0],"producer":[1,1],"afterCloseResult":"ReceiverClosed","afterInvalidResult":"InvalidTarget only after Is Valid=false","liveSnapshotAfterInvalid":null,"closedAfterCleanup":true}
  },
  "legend": {"receiverPair":["Total","AcceptedCalls"],"producerPair":["AcceptedSends","SentUnits"],"identityRule":"compare object reference plus receiver ID","R6BLastValidState":"Closed; not a live snapshot after destruction"},
  "runStatus": {"R1":"NOT RUN","R2":"NOT RUN","R3":"NOT RUN","R4":"NOT RUN","R5A":"NOT RUN","R5B":"NOT RUN","R6A":"NOT RUN","R6B":"NOT RUN"},
  "acceptanceStatus": {"RP-01":"NOT RUN","RP-02":"NOT RUN","RP-03":"NOT RUN","RP-04":"NOT RUN","RP-05":"NOT RUN","RP-06":"NOT RUN","RP-07":"NOT RUN","RP-08":"NOT RUN","RP-09":"NOT RUN","RP-10":"NOT RUN","RP-11":"NOT RUN","RP-12":"NOT RUN"},
  "executionStatus": "NOT RUN",
  "observed": null,
  "handoffStatus": "NOT RUN",
  "limits": ["no networking","no save or streaming verification","no automatic failover"]
}
```

Khi chạy, thêm engine version, run ID và bằng chứng. Không thay expected bằng observed hoặc chép snapshot trước Destroy vào cột dữ liệu sống. Những tên A/B trong file là vai trò báo cáo, không phải object pointer có thể nạp lại.

## 11. Giải thích thiết kế và ranh giới mở rộng

**Driver biết cách lắp ghép.** Driver giữ A/B và giữ Return Value của producer mới. Producer không quét World để chọn trạm, nên đường truyền kiểm được bằng object equality.

**Input khác kết quả đã chấp nhận.** AssignedTarget giữ cấu hình; BoundTarget chỉ ghi trong khối commit sau kiểm tra. R4 phải thất bại mà không để lại nửa route. Sau commit, sửa input không được tự đổi đích.

**Readiness được công bố.** bPlayEntered ghi mốc vòng đời; OpenReceiver ghi quyết định nghiệp vụ. R5A cho thấy ref valid vẫn có thể Idle. Không dùng Delay cố định làm chứng cứ.

**Intent không suy từ pointer lỗi.** PrimaryIntent giữ ý định chọn đối tác. R5B/R6B bật fallback nhưng B vẫn không nhận thay, vì thiếu hoặc mất đối tác chính không tự cấp quyền đổi trạm.

**Mở không phải reset.** Open và Acquire gọi lại không xóa số liệu. Phiên mới cung cấp baseline mới; không giấu thao tác kiểm thử vào API sản phẩm.

**BeginPlay không tự gửi.** Nhờ vậy Inject sau spawn là một thiết kế hợp lệ. Nếu sản phẩm cần tự khởi động, phải có coordinator hoặc giao thức readiness riêng.

Các quyết định trên thuộc RefParcel, không phải luật bắt buộc Unreal.

### 11.1. Rebind, streaming và notification

Fixture cấm rebind. Muốn đổi đối tác trong lúc chạy, cần đóng cổng vào route cũ, xử lý công việc đang chờ và handler thuộc mình, kiểm candidate mới rồi mới công bố. Chỉ Set BoundTarget giữa Tick trong khi giữ BoundReceiverId cũ sẽ phá hợp đồng.

Reference không tạo object ở map khác. Soft reference tới nội dung cũng không tương đương một instance Ready. Streaming/travel cần lần nhận lại và thu hồi liên kết riêng; bài không xác nhận các nhánh đó đã được kiểm thử.

Dispatcher readiness có thể giảm polling nhưng không tự phát lại lịch sử cho người bind muộn. Mẫu mở rộng thường cần subscribe cùng snapshot hiện hành và quy tắc chống thông báo trùng. [Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) mô tả cơ chế; nó không thay nguồn cấp reference đúng instance để bạn có chỗ bind.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa và phép đối chiếu |
|---|---|---|
| Có BP_Receiver asset nhưng ô Target là None | Đang có class/content, chưa có instance đối tác; lời gọi không có nơi nhận | Chọn instance ở Level hoặc giữ Return Value; kiểm object equality với A/B |
| Pin không nối được vào AssignedTarget | Chọn Class Reference thay vì Object Reference, hoặc sai kiểu | Đọc type đầy đủ trong variable picker; không thêm cast ngẫu nhiên để che schema sai |
| Graph Compile nhưng B tăng thay A | Hai instance cùng class đều hợp lệ; typed pin không chọn thay nghiệp vụ | Đối chiếu ExpectedId và BoundTarget, giữ B làm control ở R1 |
| Chỉnh Class Defaults nhưng placed producer vẫn không đúng | Đang sửa cấp class trong khi liên kết cần cấu hình instance | Chọn Actor tại World Outliner; lưu Level chứa override |
| Bắt đầu Send trong BeginPlay bị lỗi ngẫu nhiên | Dựa vào thứ tự readiness không được giao; một phiên PIE chạy được không chứng minh mọi đường tạo | Tách Acquire/Inject và cổng Ready; thực hiện R5A |
| Thêm Delay cho tới khi “hết lỗi” | Thời gian chờ không chứng minh đối tác được tạo hoặc đúng identity | Chặn có lý do rồi mở theo tín hiệu/quy trình xác định; không lấy độ trễ làm điều kiện |
| Set Target sau Spawn nhưng snapshot Begin vẫn false | Đang đòi setter sửa mốc quá khứ | Truyền pin spawn nếu cần sớm, hoặc giữ thiết kế Inject; ghi đúng BeginSawAssigned |
| Tạo đúng producer nhưng gửi trên Producer_Placed | Nhầm Target của function call; kết quả spawn bị bỏ | Dây exec/data đi qua Return Value đã lưu; chọn đúng Debug Object ở R2 |
| Is Valid true nhưng receiver từ chối | Validity không bao gồm Ready, ID hoặc sức chứa | Đọc Result và Snapshot tại mốc hợp lệ; không bỏ cổng ReceiveParcel |
| Acquire thất bại nhưng BoundTarget vẫn chứa B | Commit quá sớm hoặc đường lỗi không có trạng thái rõ | Chỉ ghi bốn field route ở TryCommitCandidate sau toàn bộ kiểm tra |
| Inject lần hai âm thầm đổi đích | API khởi tạo bị dùng như setter tổng quát; gói sau có thể đi nhầm trạm | RouteAlreadySet sau commit; nếu cần rebind thì thiết kế API riêng |
| Target chính mất thì gửi sang fallback | Đồng nhất lỗi với ý định chưa cấu hình; caller không biết yêu cầu đổi đích | Giữ PrimaryIntent và route cố định; R5B/R6B phải cho B=0 |
| Mở lại route làm Total hoặc SentUnits về 0 | Reset kiểm thử bị giấu trong logic sản phẩm | Không reset ở Open/Acquire; phiên mới tạo baseline mới |
| Log ghi Total=0 sau lỗi InvalidTarget | Output mặc định bị mô tả như dữ liệu sống của object đã mất | Ghi LiveSnapshot unavailable và LastValidSnapshot riêng |
| Cleanup dùng Unbind All trên source chung | Có thể gỡ cả listener không thuộc producer | Chỉ unbind đúng event do mình bind; fixture chính không cần dispatcher |
| Nhấn I lần hai làm tổng tăng gấp đôi | Driver chưa chặn lặp case, không phải duplicate mạng | Khóa bCaseStarted sau baseline; lặp phải ghi AlreadyRun |
| Tưởng CloseRoute đã Destroy receiver | Đóng cổng nghiệp vụ không đồng nghĩa sở hữu vòng đời đối tác | Kiểm A/B vẫn sống; chỉ driver R6B được Destroy A trong dự án thử |
| Watch hiện dữ liệu từ instance khác hoặc mốc cũ | Chọn sai debug object hoặc node chưa thực thi lại | Đặt breakpoint ở cổng cần xem, chọn đúng instance và đọc mốc trước/sau |

Tài liệu [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6) hướng dẫn chọn Debug Object, breakpoint và watch. Trong RefParcel, hãy đặt breakpoint ở TryCommitCandidate trước khối ghi và ở ReceiveParcel trước Total; hai điểm này trả lời những câu hỏi khác nhau.

## 13. Bài thực hành

Không sửa kết quả quan sát của fixture chính để làm bài. Các đề dưới đây có dữ kiện riêng; tự giải rồi mới mở đáp án.

### Bài 1: chọn đường cấp tham chiếu

Một phòng có Screen_A và Screen_B cùng class BP_Screen. Panel đã đặt trong Level cần Screen_B. Một panel khác được driver tạo sau, cũng cần B. Panel thứ ba xuất hiện trước khi người dùng chọn màn hình, và không được gửi gì khi chưa chọn.

Với mỗi panel, chọn một trong ba đường Instance Editable, Expose on Spawn, Inject. Nêu ai giữ tham chiếu, thời điểm chốt và một cổng từ chối phải có. Không dùng tìm phần tử đầu của danh sách Actor.

### Bài 2: đọc đúng identity

A mang ID M-A, B mang ID M-B. Producer mới có Mode=Configured, Intent=Specified, AssignedTarget=B, ExpectedPrimaryId=M-A, bAllowFallback=true, FallbackTarget=A, ExpectedFallbackId=M-A. A/B đều Ready, các tổng bằng 0.

Sau Acquire rồi SendParcel(4), hãy ghi Result của từng lời gọi, BoundTarget, Total A/B và giải thích vì sao hệ thống không nên “thông minh” gửi sang A.

### Bài 3: readiness khác validity

Producer ở Injected, chưa route. Receiver C có ID M-C, Is Valid=true, State=Idle. Thực hiện:

```text
SendParcel(2)
InjectTarget(C, M-C)
OpenReceiver(C)
InjectTarget(C, M-C)
SendParcel(2)
InjectTarget(C, M-C)
```

C ban đầu Total=0, Calls=0. Tính kết quả từng bước, số liệu cuối của producer/C và chỉ rõ bước nào được phép thử lại.

### Bài 4: theo dõi hai nguồn cùng một đích

P và Q là hai producer mới, đều được chốt hợp lệ tới A ID M-A. A có Capacity=20, Total=0. Gọi lần lượt:

```text
P.SendParcel(8)
Q.SendParcel(7)
P.SendParcel(6)
Q.SendParcel(5)
```

Tất cả Amount đều trong miền 1..10. Tính Total/AcceptedCalls của A, AcceptedSends/SentUnits của P/Q. Một producer có nên gán Total của receiver bằng SentUnits của chính mình khi mở route không?

### Bài 5: Set muộn và snapshot đầu phiên

Hai producer mới đều Mode=Configured và chưa tự Acquire/Send trong BeginPlay.

- X được Spawn với AssignedTarget=A trên pin; snapshot BeginSawAssignedTarget=true.
- Y được Spawn với AssignedTarget=None; sau khi Spawn trả về, caller mới Set AssignedTarget=A. Snapshot BeginSawAssignedTarget=false.

Sau đó caller gọi Acquire khi A Ready, ExpectedId đúng, Intent=Specified. Cả hai có thể Routed không? Snapshot nào phải đổi? Nếu BeginPlay của Y trước đó đã cố gửi và thất bại, Set muộn có tự phát lại lệnh đó không?

### Bài 6: dừng an toàn khi đối tác đóng

Producer đã Bound=A và gửi thành công 3 đơn vị. A còn Is Valid nhưng đã CloseReceiver. B là fallback Ready, Total=0. Producer có bAllowFallback=true nhưng route đã commit.

Hãy viết đường xử lý cho SendParcel(2), CloseRoute, SendParcel(1). Ghi số liệu còn lại và dữ liệu nào không được suy ra. Sau đó nêu hai bằng chứng cần có để gọi nhánh Destroy đã được kiểm thực sự, thay vì chỉ kiểm Close.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Panel đã đặt nhận Screen_B qua Instance Editable trên instance; người lắp Level chọn B và lưu Level. Panel driver tạo nhận B qua pin Expose on Spawn, caller giữ Return Value. Panel chờ lựa chọn dùng Inject, giữ NoRoute trước khi chọn. Trong cả ba, producer vẫn kiểm validity, identity và readiness; không lựa chọn nào loại bỏ kiểm tra nghiệp vụ.

**Bài 2.** Acquire trả IdentityMismatch vì object B báo M-B nhưng expected M-A. Chưa commit nên BoundTarget=None; Send trả NoRoute; A/B vẫn 0. Fallback chỉ dành cho intent chưa chỉ định được duyệt, không dùng để sửa một đối tác chính bị gán nhầm. Gửi sang A sẽ che lỗi cấu hình và làm đường đi khác ý caller.

**Bài 3.** Lần lượt là NoRoute, ReceiverNotReady, Opened, Routed, Applied, RouteAlreadySet. Sau Inject thất bại, producer vẫn chưa route nên được thử lại sau Open. C kết thúc Total=2, Calls=1; producer AcceptedSends=1, SentUnits=2. Inject cuối không reset hoặc tạo route mới.

**Bài 4.** P gửi 8 thành công: A=8. Q gửi 7 thành công: A=15. P gửi 6 bị CapacityExceeded vì sẽ thành 21, dữ liệu giữ 15. Q gửi 5 thành công: A=20. A AcceptedCalls=3; P AcceptedSends=1, SentUnits=8; Q AcceptedSends=2, SentUnits=12. Không gán Total=A theo P hoặc Q, vì mỗi producer chỉ biết phần đóng góp riêng của mình.

**Bài 5.** Cả X và Y đều có thể Routed khi Acquire tường minh đọc cấu hình hiện tại đúng và receiver Ready. Snapshot BeginSaw của X vẫn true, của Y vẫn false; không đổi dữ kiện quá khứ. Set muộn không tự phát lại một lệnh thất bại trước đó. Nếu muốn retry, phải có caller và chính sách rõ ràng, không giả vờ nó đã xảy ra tại BeginPlay.

**Bài 6.** Send 2 trả ReceiverClosed và không tăng tổng; A vẫn 3 với số lần nhận thành công trước đó, B giữ 0. CloseRoute chốt producer đóng và xóa BoundTarget/ID/Source; Send 1 trả ProducerClosed. Không suy ra object A đã bị hủy hoặc bộ nhớ đã thu hồi. Nhánh Destroy cần có bằng chứng thao tác Destroy trên đúng instance và kết quả validity/đường Send sau đó; không gọi getter trên A khi Is Valid đã false.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao biến kiểu BP_RP_Receiver Object Reference có thể đúng kiểu nhưng vẫn sai đối tác?
2. Có thể dùng một Class Reference như Target của ReceiveParcel trên receiver cụ thể không?
3. Expose on Spawn có tự bảo đảm receiver Ready hoặc tự tạo receiver không?
4. Vì sao fixture không gửi gói trong Construction Script hoặc dựa vào thứ tự Outliner?
5. AssignedTarget và BoundTarget phục vụ hai trách nhiệm nào?
6. Vì sao intent Specified phải tiếp tục được coi là Specified khi đối tác chính không dùng được?
7. Is Valid=true, State=Closed có mâu thuẫn không? Caller nên làm gì?
8. Dữ liệu nào cho phép phân biệt “không có route”, “gửi đúng route nhưng receiver từ chối” và “gửi nhầm instance vẫn thành công”?

<details>
<summary>Đáp án gợi ý cho 8 câu tự kiểm tra</summary>

1. Kiểu giới hạn class tương thích, không chọn instance theo vai trò. A/B cùng class nên cần identity và cấu hình đúng.
2. Không. Class mô tả loại để tạo hoặc tham khảo class, còn function instance cần object nhận cụ thể. Lấy đúng object bằng lắp Level, Return Value hoặc Inject.
3. Không. Nó truyền property ở quy trình tạo producer; receiver phải có sẵn theo trách nhiệm caller và vẫn phải qua hợp đồng readiness.
4. Construction Script có trách nhiệm cấu hình và có thể thực hiện lại; nó không phải điểm phát giao dịch gameplay. Vị trí trên Outliner không phải giao thức readiness giữa các Actor.
5. AssignedTarget giữ đầu vào; BoundTarget giữ đích đã kiểm và commit. Tách hai thứ giúp lỗi Acquire không để lại route và config thay sau không âm thầm đổi đích.
6. Vì ý định chọn đối tác là dữ kiện ứng dụng. Nếu suy lại ý định từ một ref invalid, lỗi hoặc kết thúc vòng đời sẽ biến thành quyền tự failover mà caller chưa giao.
7. Không mâu thuẫn. Object còn dùng được nhưng endpoint đã đóng nghiệp vụ. Caller trả ReceiverClosed, không gọi nhận và không tự chọn fallback.
8. Cần Result theo từng phase, bRouteCommitted, BoundTarget so bằng object identity, BoundId/Source và snapshot của cả A lẫn B. Chỉ Total trên một phần nhìn không đủ phân biệt ba trường hợp.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi được đối tác là class, asset hay instance trong World, không dùng ba khái niệm thay nhau.
- [ ] Chọn đúng Object Reference cho AssignedTarget, Candidate và BoundTarget.
- [ ] Với Actor đã đặt, chọn và lưu override ở đúng Level instance.
- [ ] Với Actor spawn, giữ và kiểm Return Value trước khi gọi API của nó.
- [ ] Chỉ dùng Expose on Spawn cho đầu vào caller thật sự có tại lúc tạo.
- [ ] Giữ producer Unbound an toàn nếu cần Inject sau.
- [ ] Xác minh ref, identity và readiness trước commit, không ghi BoundTarget nửa chừng.
- [ ] Kiểm lại điều kiện tại receiver trước khi ghi dữ liệu.
- [ ] Không dựa vào thứ tự BeginPlay của các Actor tùy ý hoặc Delay cố định để suy readiness.
- [ ] Không chọn receiver bằng Get All Actors of Class rồi lấy phần tử đầu.
- [ ] Không tự fallback khi một đối tác chính Specified bị lỗi hoặc mất hiệu lực.
- [ ] Gọi lại Acquire sau commit không đổi đích, không reset dữ liệu.
- [ ] Đóng cổng trước cleanup; không nhận route hoặc gửi mới sau Close.
- [ ] Phân biệt LastValidSnapshot với dữ liệu sống sau khi object hết sử dụng.
- [ ] Chụp cả receiver đối chứng và đúng Debug Object để phát hiện gửi nhầm instance.
- [ ] Giữ NOT RUN, FAIL hoặc BLOCKED theo bằng chứng; chưa chạy Unreal thì không báo đã kiểm thử.

Thiết kế này hoàn thành mục tiêu nhỏ: biết ai cung cấp tham chiếu, nhận nó ở đâu, khi nào được dùng và cách dừng dùng. Các bước tiếp theo như Interface, dispatcher, rebind, streaming hoặc replication phải giữ những trách nhiệm đó nhìn thấy được, không dùng cơ chế mới để che câu hỏi chọn đúng object.

## Tài liệu tham khảo

Các trang khái niệm được đọc ở UE 5.6; một số API hiện hiển thị 5.9. Đối chiếu pin/tooltip của engine đang dùng, không coi URL khác phiên bản là bằng chứng đã chạy. Các fixture, số liệu và giao thức trong bài là thiết kế riêng.

- [Blueprint Communications](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communications-in-unreal-engine?application_version=5.6): direct reference và Actor mới tạo.
- [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu, Instance Editable, Expose on Spawn.
- [Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): load/PIE/spawn và EndPlay.
- [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): API input/output và pure/impure.
- [Level Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6): tham chiếu Actor cụ thể.
- [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): phạm vi và tổ chức graph.
- [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): kiểm object, API hiện 5.9.
- [Spawn Actor from Class](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Game/SpawnActorfromClass): Return Value, API hiện 5.9.
- [Binding and Unbinding](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): cleanup listener.
- [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): Debug Object và Watch.

Input Overview, Event Dispatchers và Set Text được dẫn tại phần sử dụng; API Set Text hiện là 5.9.
