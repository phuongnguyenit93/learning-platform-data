# Phối hợp nhiều công tắc để mở lối đi mà không ghép cứng từng Actor

> **Trọng tâm bài học:** Công tắc chỉ công bố trạng thái của chính nó; coordinator duy nhất sở hữu roster và tính luật mở màn ảo. **Nguyên tắc cốt lõi:** chỉ tính một slot khi đúng instance giữ đúng ID và snapshot/revision còn hợp lệ, không suy số nguồn bật bằng số lần nhận event. Màn chỉ áp dụng kết quả có owner/serial, còn mất bất kỳ vai trò bắt buộc nào phải làm Healthy=false dù Active đã đạt K.

## Mục tiêu học tập

1. Phân tách trách nhiệm của nguồn, coordinator, driver và màn bằng hướng tham chiếu cụ thể.
2. Thiết kế roster cố định theo ID và đăng ký instance động mà không nhân đôi vai trò.
3. Kết hợp bind dispatcher với snapshot sau bind để nhận đúng trạng thái có trước đăng ký.
4. Phân loại duplicate, stale và payload sai bằng object identity, ID, revision và snapshot.
5. Thực hiện tháo/thay nguồn và cleanup đúng delegate mà vẫn giữ listener độc lập.
6. Kiểm chứng AllOf/Threshold và ngoại lệ bằng oracle từng bước, tách kết quả kỳ vọng khỏi bằng chứng thực chạy.

## 1. Bối cảnh và phạm vi của bài

Bối cảnh là **phòng triển lãm ảo trong Unreal Engine**. A/B/C điều khiển hình ảnh tấm màn ở lối đi: đủ điều kiện thì nâng, thiếu thì hạ. Đây không phải kiểm soát ra vào, cửa thoát hiểm, thiết bị cơ điện hay giải pháp an toàn ngoài đời.

Bài dùng Blueprint đơn máy, một phiên, không replication. Màn không collision, không quyết định quyền truy cập hay di chuyển. Cửa gameplay có collision, mạng và Timeline là phần mở rộng riêng.

**Chưa chạy Unreal Editor:** Blueprint/log là thiết kế và oracle (kết quả mong đợi), không phải kết quả PIE, đóng gói hay đo hiệu năng đã xác nhận. Đối chiếu node/pin với engine cài đặt. Tài liệu khái niệm theo UE 5.6; trang node API không khóa phiên bản có thể hiển thị bản mới hơn.

## 2. Vấn đề không nằm ở phép đếm

Nếu mỗi công tắc giữ reference tới mọi công tắc khác và tới màn, thêm nguồn hoặc tạo phòng thứ hai sẽ dễ nối nhầm. A và B có thể áp dụng hai luật khác nhau. Notification trùng làm bộ đếm sai. Xóa C rồi giảm mẫu số có thể khiến phần còn lại bị coi là đã hoàn thành.

Cần xác định **ai sở hữu luật, nguồn nào được chấp nhận, trạng thái nào được tính đúng một lần**.

Epic phân biệt giao tiếp trực tiếp tới đối tượng đã biết, dispatcher để lắng nghe và interface để thống nhất khả năng. Bài kết hợp tham chiếu rõ tại điểm lắp ráp với dispatcher tại nguồn. [Blueprint Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6)

## 3. Hợp đồng trước khi nối node

### 3.1. Cấu hình cố định, nguồn đăng ký động

Map `L_RosterGallery` có ExpectedIds=[A,B,C], Mode=AllOf hoặc Threshold, K=2 cho Threshold. A=false, B=true, C=false lúc đầu. Fixture giới hạn tối đa tám vai trò.

ExpectedIds được chụp khi ConfigureOnce thành công và không đổi giữa phiên. **Đăng ký động** là gắn/tháo Actor đảm nhiệm một vai trò đã cấu hình, không phải cho Actor xuất hiện tự thêm luật. A mới chỉ thay A cũ sau khi tháo A cũ. Muốn đổi danh sách hoặc luật, bắt đầu PIE mới.

### 3.2. Công thức duy nhất

N là số vai trò cấu hình; P là số vai trò có đúng một nguồn hợp lệ; A là số nguồn hợp lệ đang bật. Mỗi vai trò được tính tối đa một lần.

```text
Healthy = ConfigValid AND (P == N) AND AllRegisteredSourcesValid

AllOf:     Open = Healthy AND (A == N)
Threshold: Open = Healthy AND (A >= K)
```

Threshold không bỏ qua thành viên cấu hình đang thiếu hoặc hỏng. A/B bật, C chưa đăng ký, K=2: vẫn Closed. Đây là chính sách fail-closed của bài, không bắt buộc cho mọi puzzle.

Cấu hình rỗng, ID None/lặp, hoặc Threshold K ngoài [1,N] đều bị từ chối và giữ đóng. Không áp dụng phép All cho mảng rỗng rồi coi thành công.

### 3.3. ID khác object identity

`RuntimeId=A` là vai trò; reference `Source_A_01` là instance được nhận. Giữ đồng thời:

1. Mỗi vai trò có tối đa một source.
2. Một source chỉ giữ một vai trò trong coordinator này.
3. Notification chỉ hợp lệ khi Emitter đúng object đang giữ slot.

Actor mới tự đặt ID=A không chiếm chỗ A cũ. Đây là tính nhất quán gameplay, không phải xác thực bảo mật.

Dùng Name ngắn, ổn định, không dùng nhãn Outliner/UI hay chuỗi đã dịch. Không phân vai bằng những giá trị chỉ khác hoa/thường. ConfiguredId được chụp thành RuntimeId một lần; sửa cấu hình sau đó không đổi danh tính runtime.

## 4. Kiến trúc và hướng phụ thuộc

```mermaid
flowchart TD
    D[Driver lắp ráp trong map] --> I[Khởi tạo rõ ràng các nguồn]
    D --> V[Khởi tạo màn hiển thị đóng]
    D --> C[Cấu hình coordinator một lần]
    I --> A[Nguồn A: ID và snapshot]
    I --> B[Nguồn B: ID và snapshot]
    I --> S[Nguồn C: ID và snapshot]
    A --> R[RegisterSource kiểm tra tham chiếu và ID]
    B --> R
    S --> R
    C --> R
    R --> L[Bind đúng hai dispatcher của từng instance]
    L --> Q[Đọc snapshot sau bind]
    Q --> T[Slot theo ExpectedId]
    A -. StateChanged hoặc Unavailable .-> H[Handler dùng chung]
    B -. StateChanged hoặc Unavailable .-> H
    S -. StateChanged hoặc Unavailable .-> H
    H --> X[Kiểm tra membership, ID, revision]
    X --> T
    T --> E[Audit nguồn đã biết và tính luật]
    E --> F{Đủ mọi vai trò hợp lệ?}
    F -- Không --> Z[Closed và lý do]
    F -- Có --> K[AllOf hoặc Threshold]
    K --> O[ApplyView với số thứ tự mới]
    Z --> O
    O --> V
```

Các mũi tên chấm là thông báo, không phải nguồn tự tìm coordinator. Driver biết các đối tượng để lắp ráp. Coordinator biết các nguồn đã đăng ký và một màn đích. Màn không giữ danh sách công tắc. Nguồn không biết màn, các nguồn khác hay luật K.

Trong phạm vi bài, các nguồn đều là cùng lớp `BP_RosterSwitch`, nên tham chiếu có kiểu là lựa chọn đủ đơn giản. Có thể thay bằng một interface khi thêm nhiều loại nguồn khác nhau, nhưng không bắt buộc tạo interface chỉ để tránh một tham chiếu hợp lệ.

Giữ logic trong Blueprint Class giúp tái sử dụng fixture cho map khác; Level Blueprint chỉ làm phần lắp ráp gắn với map. Epic mô tả Level Blueprint là nơi làm việc với các đối tượng và sự kiện của level, còn hướng dẫn thực hành Blueprint khuyến khích chọn phạm vi và cách tổ chức phù hợp. [Level Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6), [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6)

## 5. Dữ liệu và Blueprint cần tạo

### 5.1. Enum và struct

`E_GalleryRule`: AllOf, Threshold.

`ST_SwitchSnapshot`:

| Field | Kiểu | Hợp đồng |
| --- | --- | --- |
| RuntimeId | Name | ID chụp một lần |
| IsOn | Boolean | Trạng thái tuyệt đối |
| Revision | Integer | Bắt đầu 1, tăng khi thật sự đổi |
| Ready | Boolean | Snapshot còn dùng được |

`ST_RosterSlot`:

| Field | Kiểu | Hợp đồng |
| --- | --- | --- |
| ExpectedId | Name | Nghĩa vụ cấu hình, không theo payload |
| Source | BP_RosterSwitch reference | Instance hoặc None |
| Registered | Boolean | Đăng ký đã được nhận |
| CachedOn | Boolean | Trạng thái cuối được nhận/audit |
| CachedRevision | Integer | Revision cùng snapshot |

Mảng slot theo đúng ExpectedIds. Chỉ duyệt danh sách nhỏ đã biết, không quét thế giới; event không tự Add slot.

Dùng Make/Break hoặc Set Members cho struct. Khi sửa struct lấy ra từ mảng, ghi trở lại đúng index bằng Set Array Elem; đừng mặc định bản sao local làm đổi phần tử gốc. [Struct Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6)

### 5.2. BP_RosterSwitch

Thành phần: Scene Root, mesh công tắc, Text Render ID. Fixture gọi hàm để kiểm thử, không cần collision.

Biến Instance Editable: `ConfiguredId: Name`, `InitialOn: Boolean`. Biến nội bộ: `RuntimeId: Name=None`, `IsOn=false`, `Revision=0`, `Initialized=false`, `Available=false`, `Dispatching=false`, `ChangedCount=0`.

Không để bên ngoài ghi trực tiếp IsOn/RuntimeId/Revision. Instance Editable phục vụ cấu hình từng instance, không thay validation runtime. [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6)

Hai dispatcher:

```text
StateChanged(
    Emitter: BP_RosterSwitch Object Reference,
    ClaimedId: Name,
    NewOn: Boolean,
    NewRevision: Integer)

Unavailable(
    Emitter: BP_RosterSwitch Object Reference,
    ClaimedId: Name)
```

Nguồn luôn truyền Self làm Emitter. NewOn là trạng thái, không phải lệnh tăng đếm. Dispatcher hỗ trợ các input payload như trên. [Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6)

### 5.3. BP_GalleryCoordinator

Biến: `Slots: Array<ST_RosterSlot>`; `Rule: E_GalleryRule`; các Integer `RequiredK, ExpectedCount, EvaluationSerial, AcceptedUpdates, DroppedNotifications, RejectedRegistrations, VisualTransitions`; các Boolean `Configured, Stopped, LastOpen`; `View: BP_PathDisplay reference`.

Mặc định số=0, boolean=false. AcceptedUpdates không phải ActiveCount. VisualTransitions chỉ đếm lúc Open đổi, không phải mỗi lệnh gọi màn.

### 5.4. BP_PathDisplay

Thành phần: Scene Root, mesh `CurtainVisual` không collision, Text Render. Biến: OwnerCoordinator, LastSerial, IsOpenVisual và hai Vector vị trí đích cố định ClosedRelativeLocation/OpenRelativeLocation.

Ví dụ đóng (0,0,100), mở (0,0,300), trong không gian parent. Đặt đích tuyệt đối, không cộng 200 vào vị trí hiện tại. Set Relative Location làm việc trên Scene Component theo parent; fixture không khẳng định chuyển động này tạo lối đi collision an toàn. [Set Relative Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeLocation)

## 6. Xây nguồn phát trước

### 6.1. InitializeSource

Tạo hàm impure `InitializeSource` trả `Success`, `Reason`.

```text
Nếu Initialized:
    Success=false; Reason=AlreadyInitialized; return
Nếu ConfiguredId là None:
    Success=false; Reason=MissingId; return

RuntimeId = ConfiguredId
IsOn = InitialOn
Revision = 1
Available = true
Initialized = true
Cập nhật mesh và nhãn của chính nguồn
Success=true; Reason=Ready
```

Không phát `StateChanged` trong khởi tạo. Coordinator sẽ đọc snapshot khi đăng ký, nên trạng thái ban đầu không phụ thuộc vào một broadcast có thể chưa có listener.

### 6.2. ReadState

Tạo hàm impure `ReadState` trả `Success`, `Snapshot` kiểu ST_SwitchSnapshot. Chọn impure để bước đọc được nhìn thấy rõ trên luồng thực thi của bài; hàm này vẫn phải không sửa trạng thái, không gọi dispatcher, không gọi ngược coordinator.

```text
Snapshot = { RuntimeId, IsOn, Revision, Ready = Initialized AND Available }
Success = Initialized AND Available AND RuntimeId != None AND Revision >= 1
```

Trả đủ giá trị đầu ra ở mọi nhánh. Không để snapshot cũ trên một đường lỗi. Nếu Success=false, bên gọi không được dùng `IsOn` để tính mở.

Epic phân biệt hàm pure và impure, các đầu vào/đầu ra và đường thực thi của hàm. Các hàm thay đổi roster hoặc trạng thái trong bài phải có đường exec, không đánh dấu pure chỉ để graph bớt dây. [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6)

### 6.3. TrySetOn thay vì AddCount hoặc Toggle từ listener

Đầu vào `DesiredOn`, đầu ra `Result` gồm Applied, Unchanged, NotReady, Busy.

```text
Nếu chưa Initialized hoặc không Available: return NotReady
Nếu Dispatching: return Busy
Nếu DesiredOn == IsOn: return Unchanged

Dispatching = true
IsOn = DesiredOn
Revision = Revision + 1
ChangedCount = ChangedCount + 1
Cập nhật hình ảnh nội bộ của nguồn
Call StateChanged(Self, RuntimeId, IsOn, Revision)
Dispatching = false
return Applied
```

Commit các trường trước khi broadcast để listener đọc snapshot thấy cùng một trạng thái. Lệnh đặt true lần thứ hai là `Unchanged`: không tăng revision, không phát thêm sự kiện, không mở màn thêm một nấc.

`Dispatching` ngăn một listener gọi lặp `TrySetOn` ngay trong lúc nguồn đang broadcast. Nó không phải khóa đa luồng hay công cụ xử lý replication. Fixture không sử dụng tác vụ latent trong các hàm này; nếu thêm chuyển động hoặc thao tác bất đồng bộ, cần hợp đồng riêng chứ không giữ nguyên suy luận đồng bộ.

### 6.4. CloseSource và Event EndPlay

`CloseSource` là thao tác idempotent:

```text
Nếu không Available: return AlreadyClosed
Available = false
Call Unavailable(Self, RuntimeId)
return Closed
```

Đặt Available=false **trước** khi phát Unavailable. Không phát một StateChanged(false) thay cho việc nguồn mất hiệu lực: “nguồn hợp lệ đang tắt” khác “không còn nguồn cho vai trò này”.

Trong `Event EndPlay`, gọi `CloseSource` nếu còn Available. `EndPlay` có thể xảy ra vì nhiều lý do như kết thúc PIE, đổi level, streaming unload hoặc hủy Actor; không chỉ vì một lệnh Destroy do driver gọi. Không dựa vào thời điểm garbage collection để mới dọn đăng ký. [Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

Trong các ca có số thứ tự log cố định, driver gọi `CloseSource` chủ động trước khi thử hủy Actor. Ca EndPlay do engine là một ca riêng cần quan sát thực tế, không gán trước khung hình hay thời điểm callback.

## 7. Cấu hình coordinator: chưa hợp lệ thì không nhận nguồn

`ConfigureOnce(ExpectedIds, Mode, ThresholdK, Display)` trả `Success`, `Reason`.

Trước hết xác nhận coordinator chưa từng cấu hình thành công và chưa Stopped. `ConfigureOnce` thất bại không được gắn listener nào. Kiểm tra:

1. Display là một instance hợp lệ và đã được khởi tạo với owner là coordinator này.
2. Số ID từ 1 đến 8.
3. Không có ID None và không có ID trùng theo phép so sánh Name.
4. Mode được hỗ trợ.
5. Khi Mode=Threshold, `1 <= ThresholdK <= N`.

Nếu bất kỳ bước nào thất bại, giữ Configured=false, không tạo roster nửa vời, màn giữ đóng. Ghi `ConfigRejected` kèm lý do, không gọi nó là một puzzle đã giải.

Nếu thành công:

```text
Rule = Mode
ExpectedCount = số ExpectedIds
RequiredK = ExpectedCount nếu AllOf; ngược lại ThresholdK
View = Display
Tạo một slot rỗng cho mỗi ExpectedId
Configured = true
EvaluateAndPublish("Configured")
```

Lần đánh giá này có `P=0`, `A=0`, Healthy=false và `EvaluationSerial=1`. Nó bảo đảm trạng thái hiển thị khớp với roster rỗng có cấu hình, thay vì giữ lại một biến Open đã được chỉnh thử trong editor.

Không sửa mảng Slots theo thông báo. Cấu hình tạo ra **nghĩa vụ phải có đủ vai trò**, còn đăng ký chỉ lấp đầy nghĩa vụ đó. Việc xóa một nguồn không được tự giảm ExpectedCount.

## 8. Đăng ký động có kiểm tra

### 8.1. RegisterSource: hợp đồng đầu ra

`RegisterSource(Candidate)` trả một trong các kết quả:

| Kết quả | Roster thay đổi? | Đánh giá lại? |
| --- | --- | --- |
| Registered | Có, lấp một slot hợp lệ | Có, đúng một lần |
| AlreadyRegistered | Không, cùng instance đã giữ đúng vai trò | Không |
| NotConfigured / Stopped | Không | Không |
| InvalidObject / NotReady | Không | Không |
| UnexpectedId | Không | Không |
| RoleOccupied | Không | Không |
| SourceAlreadyUsed | Không | Không |
| RegistrationRolledBack | Slot tạm được xóa; không công bố mở | Có, giữ đóng nếu thiếu vai trò |

Các lần đăng ký bị từ chối không được đuổi một thành viên hợp lệ đang giữ vai trò chỉ vì một ứng viên khác muốn vào. Ngược lại, nếu một **thành viên cấu hình hiện tại** bị phát hiện hỏng, nó phải bị loại và điều kiện Healthy trở thành false.

### 8.2. Thứ tự nối graph

Thực hiện theo các nhánh exec, không gom kiểm tra tham chiếu và gọi getter vào một biểu thức Boolean rồi hy vọng nó bảo vệ dereference.

1. Kiểm tra Configured và Stopped.
2. Dùng `Is Valid` cho Candidate. Chỉ trên nhánh hợp lệ mới gọi `ReadState`.
3. Yêu cầu Success=true, Ready=true, ID thuộc ExpectedIds và Revision>=1.
4. Tìm slot theo ID và đồng thời tìm Candidate trong toàn bộ các slot đã đăng ký.
5. Nếu Candidate đã ở đúng slot đó: trả AlreadyRegistered. Nếu nó đã ở slot khác: từ chối SourceAlreadyUsed.
6. Nếu slot mục tiêu có nguồn khác: từ chối RoleOccupied.
7. Lưu tham chiếu Candidate vào slot tạm, đánh Registered=true, chưa công bố đầu ra.
8. Bind hai handler của coordinator vào hai dispatcher **của Candidate instance này**.
9. Đọc lại snapshot sau bind. Kiểm tra lại availability, ID và revision. Nếu lỗi, xóa slot tạm, unbind đúng hai handler nếu còn thao tác được trên nguồn, rồi EvaluateAndPublish một lần với lý do RegistrationRolledBack.
10. Nếu tốt, chụp CachedOn và CachedRevision, ghi lại slot vào mảng, gọi EvaluateAndPublish một lần với lý do Registered.

`Is Valid` ở đây là kiểm tra đối tượng có thể dùng, không tự chứng minh rằng nó đúng vai trò, sẵn sàng hay thuộc puzzle này. Các điều kiện còn lại vẫn cần kiểm tra riêng. Trang API hiện hành của Epic mô tả node này; đối chiếu pin với bản engine đang dùng. [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid)

Đọc trước bind giúp từ chối ứng viên không phù hợp mà chưa thêm listener. Đọc sau bind giúp coordinator lấy trạng thái hiện tại khi bắt đầu theo dõi, kể cả nguồn đã bật trước khi được đăng ký. Trong fixture, hàm đăng ký và ReadState đồng bộ, không latent, không tự broadcast; cách nối này không phải bằng chứng giải quyết mọi race condition bất đồng bộ.

### 8.3. Handler dùng chung nhưng binding theo instance

Tạo Custom Event `HandleSourceChanged` có đúng chữ ký StateChanged; tạo `HandleSourceUnavailable` khớp Unavailable. Từ tham chiếu Candidate, kéo node Bind Event to dispatcher tương ứng, nối event/delegate đúng chữ ký vào pin đỏ.

Lưu đường tạo cùng delegate ở graph bind và graph unbind, hoặc dùng một hàm khớp chữ ký qua `Create Event` chọn đúng Self và đúng tên hàm. Không tạo một event có thân giống nhưng danh tính callback khác rồi mong Unbind sẽ tháo binding cũ. Khi dùng Custom Event, đặt tên rõ ràng và nối lại đúng event tương ứng trong graph tháo.

Epic mô tả cách tạo event từ pin Event và yêu cầu chữ ký phù hợp với dispatcher. Đối tượng target của node vẫn phải là đúng source instance, không phải một source bất kỳ cùng lớp. [Creating Dispatcher Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6)

Không dựa vào việc bind lặp để quản lý membership. Dù cơ chế binding có quy tắc tránh thêm lại cùng event, API của puzzle vẫn chủ động trả AlreadyRegistered, không tăng đếm, không đánh giá lại. Điều đó giúp log và hợp đồng đăng ký rõ ràng. [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6)

## 9. Xử lý thông báo mà không cộng trùng

### 9.1. StateChanged phải qua cửa kiểm tra membership

`HandleSourceChanged(Emitter, ClaimedId, NewOn, NewRevision)` không trực tiếp gọi màn.

Quy trình:

```text
Nếu chưa Configured hoặc đã Stopped:
    ghi Dropped(ClosedCoordinator); return

Tìm slot đã đăng ký có Source == Emitter
Nếu không có:
    ghi Dropped(UnknownEmitter); return

Nếu ClaimedId khác ExpectedId của slot:
    FaultAndRemove(slot, IdentityMismatch); return

Kiểm tra Emitter hợp lệ bằng nhánh exec
ReadState trên Emitter
Nếu không đọc được, không Ready, ID sai, Revision lùi so với cache:
    FaultAndRemove(slot, InvalidMember); return

Nếu NewRevision < Snapshot.Revision:
    ghi Dropped(Stale); return
Nếu NewRevision > Snapshot.Revision hoặc NewOn khác Snapshot.IsOn:
    FaultAndRemove(slot, PayloadMismatch); return

Nếu NewRevision == CachedRevision và NewOn == CachedOn:
    ghi Dropped(Duplicate); return
Nếu NewRevision <= CachedRevision:
    FaultAndRemove(slot, ConflictingRevision); return

CachedOn = Snapshot.IsOn
CachedRevision = Snapshot.Revision
Ghi slot trở lại mảng
AcceptedUpdates += 1
EvaluateAndPublish("SourceChanged")
```

`FaultAndRemove` tính là một notification bị loại, tháo membership của slot và xuất một đánh giá đóng do thiếu vai trò. Nó không tự đăng ký lại nguồn dù snapshot lần sau có vẻ tốt; driver phải gọi RegisterSource rõ ràng nếu muốn phục hồi.

Với notification trùng, coordinator không tăng ActiveCount và không tạo EvaluationSerial mới. Với notification cũ, nó không làm trạng thái quay về quá khứ. Nếu payload đi trước trạng thái mà nguồn đọc ra được, hoặc tự nhận boolean trái snapshot cùng revision, hợp đồng đã hỏng: loại nguồn thay vì đoán.

Revision chỉ có nghĩa trong vòng đời một source. A mới có thể bắt đầu lại từ 1 khi thay A cũ; vì coordinator lưu cả tham chiếu source, revision=1 của A mới không bị so với revision=9 của A cũ. Không dùng duy nhất cặp ID+Revision mà bỏ tham chiếu Emitter.

Trong fixture, Revision dùng Integer và không được quay vòng. Nếu kiểm thử kéo dài tới giới hạn biểu diễn, đóng nguồn và bắt đầu phiên mới; không dùng quy tắc so sánh số nguyên này cho chuỗi sự kiện vô hạn.

### 9.2. Vì sao không dùng OnCount++ và OffCount--

Giả sử B đã bật và coordinator đang có A=1. Nếu notification B=true tới hai lần, cách cộng sự kiện sẽ cho A=3 sau hai lần tăng dù chỉ có một công tắc bật. Thay vào đó, slot B lưu đúng một boolean; đếm từ tập slot cho kết quả 1 bất kể đã nhận bao nhiêu bản sao của cùng snapshot.

Thông báo là tín hiệu cần xem xét lại dữ liệu, không phải bằng chứng một đơn vị thành viên mới xuất hiện. Cũng không dùng `Toggle` ở listener vì hai bản sao Toggle sẽ đưa nguồn quay lại giá trị cũ.

### 9.3. Không biến guard thành cách nuốt sự kiện

Các đường ReadState và ApplyView của fixture không phát sự kiện ngược, không gọi đăng ký, không Destroy nguồn và không chứa Delay/Timeline. Chỉ driver mới yêu cầu thay đổi nguồn; coordinator chỉ đọc snapshot và điều khiển hiển thị.

Với hợp đồng đó, không có luồng hợp lệ gọi lồng lại thay đổi roster giữa một phép đánh giá. Nếu sau này cho listener gọi ngược nguồn hoặc thay roster trong callback, phải thiết kế hàng đợi thay đổi và chiến lược drain riêng. Chỉ thêm `bBusy -> return` vào coordinator rồi bỏ mất thông báo là chưa đủ để duy trì snapshot nhất quán.

## 10. Đánh giá lại từ dữ liệu đã biết

`EvaluateAndPublish(Reason)` là nơi duy nhất quyết định Open. Hàm chạy sau cấu hình thành công, đăng ký mới thành công, thay đổi trạng thái được chấp nhận, tháo thành viên và lệnh `RefreshAll` của driver.

### 10.1. Audit từng slot thay vì tìm Actor toàn thế giới

Bắt đầu với `PresentCount=0`, `ActiveCount=0`, `AllSourcesValid=true`.

Với từng slot theo ExpectedIds:

1. Nếu Registered=false hoặc Source không có: đánh AllSourcesValid=false, không tính PresentCount.
2. Nếu Source không hợp lệ: xóa membership slot, đặt cache false/0, ghi cần cleanup nếu nguồn còn dùng được; AllSourcesValid=false.
3. Nếu có thể đọc: gọi ReadState, yêu cầu Success, Ready, ID đúng ExpectedId và revision không lùi.
4. Nếu không đạt: loại membership như bước 2, không dùng cache cũ để mở.
5. Nếu đạt: cập nhật cache từ snapshot mới nhất, tăng PresentCount một; tăng ActiveCount một nếu IsOn=true.

Audit chỉ đọc những nguồn đã được đăng ký. Nó không thêm D vào roster, không tự lấp slot A bằng Actor cùng tên, không thay ExpectedCount theo số Actor còn sống.

Sau audit, kiểm tra View còn hợp lệ trước khi gọi nó. Nếu View mất, ghi lỗi `ViewUnavailable`, giữ LastOpen=false về mặt logic và không gọi hàm trên tham chiếu lỗi. Một màn đã bị hủy không còn là bằng chứng trực quan cho bất kỳ trạng thái nào; test đó phải báo mất đầu ra, không báo puzzle hiển thị đạt.

Tính Healthy và Open theo công thức mục 3. Tăng EvaluationSerial đúng một lần cho đánh giá; cập nhật VisualTransitions nếu `Open != LastOpen`; ghi LastOpen rồi gọi ApplyView nếu target hợp lệ.

```text
Healthy = Configured AND NOT Stopped
          AND AllSourcesValid AND PresentCount == ExpectedCount

Nếu Rule == AllOf:
    ComputedOpen = Healthy AND ActiveCount == ExpectedCount
Ngược lại nếu Rule == Threshold:
    ComputedOpen = Healthy AND ActiveCount >= RequiredK
Ngược lại:
    ComputedOpen = false

Nếu View không hợp lệ: ComputedOpen = false
EvaluationSerial += 1
Nếu ComputedOpen != LastOpen: VisualTransitions += 1
LastOpen = ComputedOpen
Xuất một dòng log và gọi View khi có thể
```

Lưu lại từng slot đã đổi. Nếu audit cần tháo listener cho một nguồn còn hợp lệ, thực hiện đúng handler thuộc coordinator, không xóa listener của người khác. Việc xóa membership phải diễn ra trước khi gọi thao tác bên ngoài, để một callback cũ đã được xếp chạy không còn được chấp nhận.

### 10.2. RefreshAll không phải Tick trá hình

`RefreshAll` gọi một lần EvaluateAndPublish khi driver yêu cầu đối chiếu toàn bộ các nguồn hiện có. Nó hữu ích khi thử một nguồn vừa thay đổi nội bộ sai hợp đồng hoặc muốn xác nhận cache trước khi xem kết quả.

Không bật Tick để gọi Get All Actors of Class và đếm mọi nguồn mỗi khung hình. Kiến trúc này dựa vào đăng ký rõ ràng và thông báo, audit giới hạn trên danh sách đã biết. Đó là lựa chọn giảm ghép nối và làm hành vi dễ giải thích, chưa phải số liệu tối ưu hiệu năng đã đo.

Fail-closed được thực hiện tại các điểm xử lý sự kiện và đánh giá của fixture. Không khẳng định cơ chế hiển thị này phát hiện tức thời mọi lỗi im lặng giữa hai lần đánh giá. Muốn dùng cho gameplay khác, phải xác định riêng khi nào trạng thái được tái kiểm tra và ai có thẩm quyền.

## 11. Tháo nguồn và dọn listener

### 11.1. RemoveSource là thao tác theo tham chiếu chính xác

`RemoveSource(Source, Reason)` tìm **đúng object** trong các slot đã đăng ký. Nếu không có, trả NotRegistered và không thay đầu ra. Nếu có:

1. Chụp tham chiếu cũ và ID của slot vào local.
2. Xóa Source, Registered và cache trong slot; ghi ngược slot vào mảng ngay.
3. Nếu tham chiếu cũ còn IsValid, Unbind Event đúng HandleSourceChanged và HandleSourceUnavailable của coordinator khỏi hai dispatcher của instance đó.
4. EvaluateAndPublish một lần với lý do tháo nguồn.

Tháo membership trước, unbind sau giúp callback trễ từ nguồn cũ không được coi là hợp lệ. Không dựa vào Unbind để hủy một callback đã bắt đầu chạy.

### 11.2. HandleSourceUnavailable không đọc trạng thái của Actor đang kết thúc

Tìm slot bằng tham chiếu Emitter; nếu không còn membership thì bỏ qua. Dùng ExpectedId đang lưu trong slot để ghi log. Nếu ClaimedId không khớp, ghi lỗi danh tính nhưng vẫn tháo đúng nguồn đã đăng ký để giữ đóng.

Không gọi ReadState hay truy cập mesh của Emitter trong đường Unavailable. Nguồn có thể đang EndPlay và không còn dùng được. Thao tác chính là xóa membership trong dữ liệu coordinator. Chỉ gọi Unbind trên nguồn nếu nhánh IsValid cho phép; nếu không, bỏ tham chiếu lưu và để vòng đời đối tượng được engine xử lý.

### 11.3. StopCoordinator và EndPlay

`StopCoordinator` đánh Stopped=true trước, xóa membership của tất cả slot, unbind các handler của chính nó khỏi từng nguồn còn hợp lệ và xuất một kết quả Closed. Không gọi Evaluate nhiều lần khi xóa từng slot: dọn cả nhóm rồi xuất một lần để log ổn định.

Trong Event EndPlay của coordinator, thực hiện cleanup này. Nếu màn đã hết hiệu lực vì level cũng đang kết thúc, không gọi màn. Khi gọi StopCoordinator chủ động trong PIE lúc màn vẫn tồn tại, phải thấy màn đóng và nguồn đổi trạng thái sau đó không làm coordinator hoạt động lại.

`Unbind Event` tháo một binding xác định. `Unbind All Events` có phạm vi rộng hơn và có thể ảnh hưởng listener khác; không dùng nó như công cụ cleanup mặc định của coordinator này. [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6)

Trong một test mở rộng, gắn thêm listener chỉ ghi log tên `BP_SourceObserver` vào A. Sau StopCoordinator, thay đổi A: observer vẫn nhận, coordinator không nhận. Nếu cả hai đều im, hãy kiểm tra có unbind toàn bộ dispatcher hay không.

## 12. Màn hiển thị chỉ áp dụng kết quả

`InitializeView(Coordinator)` chỉ nhận một owner hợp lệ một lần trong fixture, đặt màn đóng, LastSerial=0. Không cho hai coordinator cùng sở hữu một màn.

`ApplyView(Sender, Serial, Open, ActiveCount, PresentCount, ExpectedCount, RequiredK, Reason)`:

```text
Nếu Sender khác OwnerCoordinator: return WrongOwner
Nếu Serial <= LastSerial: return StaleView

LastSerial = Serial
IsOpenVisual = Open
TargetLocation = OpenRelativeLocation nếu Open, ngược lại ClosedRelativeLocation
Set Relative Location trên CurtainVisual tới TargetLocation
Set Text = trạng thái + ActiveCount + PresentCount + ExpectedCount + Reason
return Applied
```

Không để màn tự diễn giải lại Mode hoặc đọc công tắc. Nó có thể hiển thị `Active=2, Present=2/3, Required=2, Closed: MissingMember` mà không tự quyết định rằng Active>=Required nghĩa là mở.

Serial chống áp dụng lùi một kết quả hiển thị trong fixture; nó không thay thế kiểm tra membership ở coordinator, không phải timestamp toàn cục và không phải cơ chế đồng bộ mạng. Coordinator tăng serial trong toàn bộ vòng đời của mình, không reset về 0 giữa các lệnh khi màn còn giữ serial cũ.

Vị trí đích cố định khiến việc áp dụng lại một kết quả không tích lũy chuyển động. Cùng Open=true thì mesh ở cùng OpenRelativeLocation. Đây là tính idempotent ở phần trình bày, tách biệt với xử lý notification trùng ở phần nguồn.

## 13. Sản phẩm mẫu: lắp ráp RosterGallery hoàn chỉnh

### 13.1. Chuẩn bị map

Đặt các instance:

| Actor trong map | ConfiguredId | InitialOn | Vai trò |
| --- | --- | --- | --- |
| Switch_A | A | false | Nguồn ban đầu cho A |
| Switch_B | B | true | Nguồn ban đầu cho B |
| Switch_C | C | false | Nguồn ban đầu cho C |
| Replacement_B | B | false | Ứng viên thay B, chưa đăng ký |
| Outsider_D | D | true | Nguồn ngoài cấu hình |
| GalleryCoordinator | không áp dụng | không áp dụng | Tổng hợp luật |
| PathDisplay | không áp dụng | đóng | Trình bày kết quả |

Tạo `BP_RosterDriver` có tham chiếu instance editable tới các Actor trên, `RuleToRun`, `ThresholdToRun`, `CaseId`. Driver là điểm lắp ráp duy nhất. Có thể dùng Level Blueprint làm driver tương đương, nhưng không chép luật all-of vào đó.

Driver `BeginPlay` gọi tuần tự:

```text
Kiểm tra các tham chiếu bắt buộc bằng nhánh exec
InitializeSource trên A, B, C, Replacement_B, D
InitializeView(GalleryCoordinator)
ConfigureOnce([A, B, C], RuleToRun, ThresholdToRun, PathDisplay)
Nếu Configure không Success: log lỗi và dừng ca
RegisterSource(Switch_A)
RegisterSource(Switch_B)
RegisterSource(Switch_C)
Chạy các bước của CaseId đã chọn
```

Trong `[A, B, C]` truyền vào cấu hình là **Name**, không phải Actor; trong RegisterSource mới là tham chiếu instance. Nên đặt tên biến `ExpectedRoleIds` và `InitialSourceRefs` để tránh nối nhầm.

Các Actor không tự đăng ký trong BeginPlay của riêng chúng. Mọi thao tác phụ thuộc đối tượng khác đi qua thứ tự driver ở trên; không đoán nguồn B BeginPlay trước coordinator hay dùng Delay tùy ý để che lỗi khởi tạo.

### 13.2. Quy tắc thực thi

Mỗi ca bắt đầu PIE mới, không cộng dồn số đếm. Driver dừng nếu kết quả bước trước sai. Không Delay trong hàm nguồn/coordinator. Nếu điều khiển bằng phím, chụp log sau từng bước.

`DeliverTestNotification` là hàm chẩn đoán gọi cùng đường handler, không sửa cache/Slots và không expose thành API gameplay. Nguồn chưa đăng ký có thể đổi nội bộ nhưng không tự trở thành thành viên.

### 13.3. Tiêu chí nghiệm thu

Map, driver, ba lớp chức năng, enum và hai struct phải tái lập được các ca mục 15. AllOf và Threshold đúng hợp đồng; duplicate không cộng đếm; nguồn mới cùng ID không chiếm chỗ; mất nguồn làm đóng; thay thế chỉ sau tháo; cleanup không ảnh hưởng observer; màn không tích lũy vị trí.

Output Log phải không có Accessed None trong các ca thực sự chạy. Đây là tiêu chí để thu bằng chứng, không phải khẳng định fixture đã đạt.

### 13.4. Hồ sơ sản phẩm đầu-cuối và bằng chứng phải thu

Sản phẩm ở đây là **fixture Blueprint hoàn chỉnh theo hợp đồng**, không phải một clip màn nâng lên. Người dựng phải tạo đủ các thành phần dưới đây rồi kiểm từng cổng nghiệm thu; các đoạn `text` trong bài là đặc tả luồng node cần triển khai, không phải mã có thể dán vào Blueprint Editor để chạy ngay.

| Thành phần bàn giao trong project UE | Trách nhiệm và điều kiện hoàn tất |
| --- | --- |
| `L_RosterGallery` và `BP_RosterDriver` | Lưu đúng reference từng instance; chọn CaseId; mỗi ca khởi tạo mới theo mục 13.1, dừng khi một precondition sai |
| `E_GalleryRule`, `ST_SwitchSnapshot`, `ST_RosterSlot` | Có đúng kiểu và field ở mục 5; slot được ghi trở lại mảng sau mọi sửa đổi |
| `BP_RosterSwitch` | Đủ InitializeSource, ReadState, TrySetOn, CloseSource và EndPlay; giữ ID bất biến, commit snapshot trước broadcast, không latent |
| `BP_GalleryCoordinator` | Đủ ConfigureOnce, RegisterSource, hai handler, RemoveSource, EvaluateAndPublish, RefreshAll, StopCoordinator; một nguồn chỉ lấp một slot |
| `BP_PathDisplay` | Đủ InitializeView/ApplyView; mesh không collision; chỉ nhận owner và serial mới, đặt vị trí đích cố định |
| Hồ sơ kiểm thử của người dựng | Tên engine/build, CaseId, log theo bước, ảnh trạng thái/graph khi cần và kết luận từng ca; chưa có chứng cứ thì không ghi PASS |

Ba quyết định thiết kế cần được giữ trong sản phẩm, không chỉ trong phần giải thích:

1. **ExpectedIds bất biến, registry thay đổi:** tách nghĩa vụ cấu hình khỏi các Actor đang tồn tại. Vì vậy việc mất C không giảm N và không vô tình giải puzzle.
2. **Bind theo instance rồi chụp snapshot:** event không lưu lại trạng thái trước khi có listener. Snapshot sau bind khởi tạo cache đúng, còn identity ngăn A cũ ghi lên slot của A mới dù ID giống nhau.
3. **Đếm từ slot và kiểm Healthy trước ngưỡng:** boolean tuyệt đối không tích lũy duplicate; đủ K vẫn chưa đủ nếu thiếu một vai trò cấu hình.
4. **Cleanup theo đúng target/delegate, trình bày theo owner/serial:** coordinator ngừng mà observer còn hoạt động; màn không tự diễn giải lại luật hoặc cộng offset sau mỗi lần nhận.

Bảng nghiệm thu sau nối đầu vào, thao tác và đầu ra quan sát được. Các số chi tiết vẫn lấy từ từng bảng R1–R9 ở mục 15, không tạo oracle thứ hai khác chúng. **Toàn bộ cột quan sát bên dưới là NOT_RUN: người biên soạn chưa thu được bằng chứng chạy fixture trong Unreal Editor.**

| Ca và Given | When | Then: kết quả kỳ vọng cần đối chiếu | Quan sát / kết luận hiện tại |
| --- | --- | --- | --- |
| R1: AllOf; A/B/C đầy đủ, false/true/false | Bật A, C; đặt C=true lại; gửi duplicate; tắt rồi bật B | Eval cuối=8, Accepted=4, Dropped=1, Active=3, Present=3, Open=true, T=3; no-op không sinh Eval | NOT_RUN; chưa có log/ảnh UE |
| R2: Threshold K=2; đủ roster | Chạy A=true, C=true, B=false, A=false, C=false | Eval cuối=9, Active=0, Open=false, T=2; không latch, không nâng tích lũy | NOT_RUN; chưa có log/ảnh UE |
| R3: Threshold K=2; mới đăng ký A/B | Bật A, đăng ký C=false rồi CloseSource(C) | Lần lượt thiếu C vẫn đóng; đủ roster mới mở; mất C lại đóng dù Active=2; Eval cuối=6, T=2 | NOT_RUN; chưa có log/ảnh UE |
| R4: AllOf đã mở; B cũ đang giữ slot | Thử B mới, tháo B cũ, đăng ký B mới, bật B mới, gửi từ B cũ | RoleOccupied trước tháo; identity mới/revision mới hợp lệ; B cũ UnknownEmitter; Eval cuối=9, T=3 | NOT_RUN; chưa có log/ảnh UE |
| R5: mỗi đầu vào lỗi là một phiên riêng | Thử từng dòng cấu hình/ứng viên lỗi trong mục 15 | Từ chối đúng lý do, không bind ứng viên lỗi; cấu hình lỗi giữ đóng; ứng viên bị từ chối không đuổi roster khỏe | NOT_RUN cho toàn bộ các hàng độc lập |
| R6: AllOf baseline; handler dùng snapshot thật | Gửi stale, unknown, duplicate, payload trái snapshot rồi phục hồi rõ ràng | Chỉ payload hỏng của thành viên làm mất A; Eval cuối=10, Accepted=4, Dropped=4, T=1 | NOT_RUN; chưa có log/ảnh UE |
| R7: AllOf đã mở, A có thêm observer độc lập | StopCoordinator rồi đổi A; thử đăng ký và Stop lại | Eval dừng ở 7, màn đóng; observer còn nhận, coordinator không tạo đánh giá mới | NOT_RUN; chưa có hai log listener đối chiếu |
| R8: A/B/C InitialOn=true, không TrySetOn | Đăng ký C,A,B; sau đó thử thứ tự B,C,A trong phiên mới | Cả hai phiên kết thúc Eval=4, Active=3, Present=3, Open=true, Accepted=0 | NOT_RUN cho cả hai thứ tự |
| R9: từng setup vòng đời/đầu ra là ca riêng | Hủy/unload nguồn, kết thúc PIE, hoặc hủy màn rồi RefreshAll | Sau xử lý mất nguồn thì thiếu slot/đóng; teardown không Accessed None; mất màn báo ViewUnavailable, không gọi reference lỗi | NOT_RUN; nếu thiếu setup streaming thì ghi BLOCKED nhánh đó |

Cách điền hồ sơ sau này: giữ nguyên cột Then, bổ sung snapshot/log thật theo đúng từng bước của bảng gốc, rồi ghi PASS chỉ khi **tất cả** bước và guard liên quan khớp. Nếu sai một trường hoặc observer mất callback, ghi FAIL và điểm lệch đầu tiên; không sửa oracle để khớp log. Với R9, ghi điều kiện và callback thực sự đã quan sát, không suy thời điểm EndPlay từ ca CloseSource chủ động. Đây chỉ là cơ chế nhất quán của triển lãm ảo, không tạo quyền truy cập thực hay bảo đảm an toàn vật lý.

## 14. Log và quy ước số đếm

```text
[Gallery] Case=R1 Eval=6 Reason=SourceChanged Rule=AllOf
Active=3 Present=3/3 Required=3 Healthy=true Open=true
Accepted=2 Dropped=0 VisualTransitions=1

[Gallery] Case=R4 Register=RoleOccupied Candidate=Replacement_B Role=B
[Gallery] Case=R6 Drop=Stale Emitter=Switch_A Revision=2 Current=3
```

Các bảng sau dùng quy ước:

- Configure thành công xuất Eval=1.
- Mỗi đăng ký mới xuất một Eval; baseline A/B/C kết thúc Eval=4, Active=1, Present=3, Closed.
- Thay đổi nguồn được chấp nhận tăng Accepted một và xuất một Eval.
- Unchanged, AlreadyRegistered, registration bị từ chối không xuất Eval.
- Duplicate, stale, unknown chỉ tăng Dropped, không xuất Eval.
- Notification hỏng của thành viên tăng Dropped và xuất một Eval do loại nguồn.
- Remove thành công và Stop chủ động mỗi thao tác xuất một Eval.
- VisualTransitions chỉ tăng khi boolean Open đổi, không phải mỗi lần gọi màn.

Nhãn Actor trong log giúp tìm instance nhưng không dùng làm ID logic. Mọi bảng ghi snapshot sau thao tác.

## 15. Ma trận kiểm thử có oracle cụ thể

**Các bảng sau đều là kết quả kỳ vọng, chưa chạy trên UE.** Ký hiệu T là VisualTransitions. Mỗi ca độc lập dùng đúng trạng thái đầu của mục 13, trừ khi bảng nói khác.

### R1. AllOf, đặt trạng thái lặp và notification trùng

```text
Rule=AllOf; Expected=[A,B,C]; Required=3
Baseline: A=false rev1; B=true rev1; C=false rev1
```

| Bước | Thao tác | Eval | Active | Present | Open | T | Điểm phải kiểm tra |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| 0 | Baseline đã đăng ký A/B/C | 4 | 1 | 3 | false | 0 | Chưa đủ ba nguồn bật |
| 1 | A.TrySetOn(true) | 5 | 2 | 3 | false | 0 | A revision=2 |
| 2 | C.TrySetOn(true) | 6 | 3 | 3 | true | 1 | C revision=2 |
| 3 | C.TrySetOn(true) lần nữa | 6 | 3 | 3 | true | 1 | Unchanged, không broadcast |
| 4 | DeliverTestNotification(C,C,true,2) | 6 | 3 | 3 | true | 1 | Duplicate, Dropped=1 |
| 5 | B.TrySetOn(false) | 7 | 2 | 3 | false | 2 | B revision=2 |
| 6 | B.TrySetOn(true) | 8 | 3 | 3 | true | 3 | B revision=3 |

Kết thúc R1: AcceptedUpdates=4, DroppedNotifications=1. C có hai lệnh đặt true nhưng chỉ một lần thay đổi. Không cộng thêm Active do bước 3 hoặc 4.

### R2. Threshold không có latch ngầm

Rule=Threshold, K=2; đủ A/B/C đã đăng ký.

| Bước | Thao tác | Eval | Active | Open | T |
| --- | --- | ---: | ---: | --- | ---: |
| 0 | Baseline | 4 | 1 | false | 0 |
| 1 | A=true | 5 | 2 | true | 1 |
| 2 | C=true | 6 | 3 | true | 1 |
| 3 | B=false | 7 | 2 | true | 1 |
| 4 | A=false | 8 | 1 | false | 2 |
| 5 | C=false | 9 | 0 | false | 2 |

Active từ 2 lên 3 không làm màn được nâng thêm một lần. Khi xuống dưới K, màn đóng lại. Nếu thiết kế muốn mở vĩnh viễn sau lần giải đầu tiên, cần một biến latch có hợp đồng riêng; đó không phải hành vi của ca này.

### R3. Đủ K nguồn bật nhưng thiếu vai trò vẫn đóng

Rule=Threshold, K=2. Driver chỉ đăng ký A và B ở baseline của ca này; chưa đăng ký C.

| Bước | Thao tác | Eval | Active | Present | Healthy | Open | T |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: |
| 0 | Configure, đăng ký A và B | 3 | 1 | 2 | false | false | 0 |
| 1 | A=true | 4 | 2 | 2 | false | false | 0 |
| 2 | RegisterSource(C), C đang false | 5 | 2 | 3 | true | true | 1 |
| 3 | C.CloseSource() | 6 | 2 | 2 | false | false | 2 |

Bước 2 mở không phải vì C vừa bật; C vẫn false. Nó mở vì roster vừa đủ và hai nguồn khác đã đạt ngưỡng. Bước 3 đóng dù Active vẫn bằng 2, chứng minh membership là một điều kiện riêng.

### R4. Thay thành viên đúng quy trình

Rule=AllOf. Sau baseline, đặt A=true rồi C=true để đạt Eval=6, Active=3, Open=true, T=1.

| Bước | Thao tác | Eval | Active | Present | Open | T | Kết quả riêng |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| 1 | RegisterSource(Replacement_B) | 6 | 3 | 3 | true | 1 | RoleOccupied, B cũ giữ chỗ |
| 2 | RemoveSource(Switch_B) | 7 | 2 | 2 | false | 2 | Slot B rỗng, listener của coordinator đã tháo |
| 3 | Switch_B.TrySetOn(false) | 7 | 2 | 2 | false | 2 | Không ảnh hưởng coordinator |
| 4 | RegisterSource(Replacement_B) | 8 | 2 | 3 | false | 2 | Nguồn mới false, revision=1 |
| 5 | Replacement_B.TrySetOn(true) | 9 | 3 | 3 | true | 3 | Nguồn mới revision=2 |
| 6 | DeliverTestNotification(B cũ,B,false,2) | 9 | 3 | 3 | true | 3 | UnknownEmitter, Dropped=1 |
| 7 | RegisterSource(Replacement_B) lần nữa | 9 | 3 | 3 | true | 3 | AlreadyRegistered |

Bước 6 có ID đúng và revision có vẻ hợp lý nhưng tham chiếu sai. Nó không được ghi đè trạng thái của nguồn B mới.

### R5. Cấu hình sai và ứng viên không hợp lệ

Mỗi hàng là một phiên PIE độc lập. Không dùng trạng thái của hàng trước.

| Đầu vào hoặc thao tác | Kết quả kỳ vọng | Đầu ra |
| --- | --- | --- |
| ExpectedIds=[] | ConfigRejected: EmptyRoster | Closed, không listener |
| ExpectedIds=[A,A,C] | ConfigRejected: DuplicateId | Closed, không listener |
| ExpectedIds=[A,None,C] | ConfigRejected: MissingId | Closed, không listener |
| Threshold K=0 với N=3 | ConfigRejected: InvalidThreshold | Closed |
| Threshold K=4 với N=3 | ConfigRejected: InvalidThreshold | Closed |
| Candidate=None sau cấu hình tốt | Register InvalidObject | Slot liên quan vẫn thiếu, Closed |
| Nguồn chưa InitializeSource | Register NotReady | Không bind, không tính thành viên |
| Register Outsider_D cho Expected=[A,B,C] | UnexpectedId | Không thêm vai trò D |
| Đăng ký trước ConfigureOnce | NotConfigured | Không truy cập nguồn, không bind |

Nếu roster A/B/C đang khỏe và mở, một lần Outsider_D đăng ký bị từ chối không làm nó trở thành lỗi của A/B/C. Phải phân biệt **ứng viên không được nhận** với **thành viên bắt buộc đang hỏng**.

### R6. Stale, duplicate và payload trái snapshot

Rule=AllOf; baseline ở Eval=4. Các lệnh DeliverTestNotification không đổi biến của nguồn.

| Bước | Thao tác | Eval | Active | Present | Open | Dropped |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| 0 | Baseline | 4 | 1 | 3 | false | 0 |
| 1 | A=true, A lên revision=2 | 5 | 2 | 3 | false | 0 |
| 2 | A=false, A lên revision=3 | 6 | 1 | 3 | false | 0 |
| 3 | Deliver(A,A,true,2) | 6 | 1 | 3 | false | 1 |
| 4 | Deliver(D,D,true,1) | 6 | 1 | 3 | false | 2 |
| 5 | Deliver(A,A,false,3) | 6 | 1 | 3 | false | 3 |
| 6 | Deliver(A,A,true,3) | 7 | 1 | 2 | false | 4 |
| 7 | RegisterSource(A) lại, snapshot false revision=3 | 8 | 1 | 3 | false | 4 |
| 8 | A=true, revision=4 | 9 | 2 | 3 | false | 4 |
| 9 | C=true, revision=2 | 10 | 3 | 3 | true | 4 |

Bước 3 là stale vì snapshot thật của A đã ở revision=3. Bước 5 là duplicate đúng snapshot. Bước 6 tự nhận true ở revision=3 trong khi nguồn thật false, nên coordinator loại membership A. Register lại ở bước 7 là thao tác phục hồi rõ ràng, không phải notification tự hồi sinh nguồn.

Kết thúc R6: AcceptedUpdates=4, Dropped=4, VisualTransitions=1. Việc audit trong đánh giá không tăng AcceptedUpdates; chỉ nhánh chấp nhận StateChanged mới tăng số này.

### R7. Dừng coordinator và giữ nguyên listener khác

Rule=AllOf; mở màn như R4, dừng ở Eval=6, Active=3, Open=true, T=1. Gắn observer độc lập vào A trước khi thử.

1. Gọi StopCoordinator. Kỳ vọng Eval=7, Present=0, Active=0, Open=false, T=2.
2. Gọi A.TrySetOn(false). Kỳ vọng A thay trạng thái và observer nhận; coordinator không tạo Eval=8.
3. Gọi RegisterSource(A). Kỳ vọng Stopped, không bind lại.
4. Gửi notification thử trực tiếp. Kỳ vọng bị loại vì coordinator đã đóng, không đổi màn.
5. Gọi StopCoordinator lần hai. Kỳ vọng AlreadyStopped, không đánh giá thêm.

Nếu observer mất sự kiện sau bước 1, kiểm tra UnbindAll. Nếu coordinator vẫn phản ứng sau bước 2, kiểm tra target instance và delegate thực sự được unbind.

### R8. Nguồn đã bật trước khi đăng ký

Trong một phiên mới, đặt InitialOn=true cho cả A/B/C. Không gọi TrySetOn trước hoặc sau đăng ký. Cấu hình AllOf rồi đăng ký theo thứ tự C, A, B.

| Thao tác | Eval | Active | Present | Open |
| --- | ---: | ---: | ---: | --- |
| Configure | 1 | 0 | 0 | false |
| Register C | 2 | 1 | 1 | false |
| Register A | 3 | 2 | 2 | false |
| Register B | 4 | 3 | 3 | true |

AcceptedUpdates vẫn bằng 0 vì không có StateChanged được chấp nhận; trạng thái đến từ snapshot lúc đăng ký. Thử lại thứ tự B, C, A: kết quả cuối phải tương đương. Không viết test dựa vào thứ tự callback giữa các listener.

### R9. Vòng đời do engine và mất đối tượng đầu ra

Đây là ca kiểm tra thủ công, không gán trước thời điểm callback:

- Khi đang mở, hủy C hoặc unload phần level chứa C. Sau khi EndPlay/Unavailable được xử lý, coordinator phải thiếu C và đóng; không có Accessed None.
- Kết thúc PIE khi các nguồn và coordinator cùng tồn tại. Kiểm tra cleanup không giả định màn hay nguồn nào kết thúc trước.
- Trong một ca riêng, hủy PathDisplay rồi yêu cầu RefreshAll. Kỳ vọng lỗi ViewUnavailable, logic giữ Closed và không gọi hàm trên màn đã mất; không thể đánh giá hiển thị của một màn đã bị hủy.
- Nếu một ca không quan sát được callback hoặc map chưa được dựng để streaming, ghi NOT RUN hoặc BLOCKED kèm điều kiện thiếu. Không chuyển thành PASS bằng cách suy từ sơ đồ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa và dấu hiệu kiểm chứng |
| --- | --- | --- |
| Active vượt N sau khi gửi lại true | Cộng số event thay vì trạng thái tuyệt đối; duplicate làm mở sai | Lưu CachedOn mỗi slot, đếm lại từ roster. R1 bước 3–4 không tăng Active hay Eval |
| C mất mà Threshold vẫn mở | Giảm ExpectedCount hoặc bỏ Healthy khiến nghĩa vụ C biến mất | Giữ ExpectedIds/N cố định; thiếu slot làm Healthy=false. R3 cuối vẫn Active=2 nhưng Closed |
| B cũ điều khiển slot B mới | Chỉ so ID/revision, không so Emitter; trạng thái vòng đời cũ ghi đè instance mới | Tìm membership bằng reference trước ID/revision. R4 bước 6 phải UnknownEmitter |
| Các nguồn InitialOn=true nhưng màn không mở | Chỉ chờ StateChanged nên bỏ lỡ trạng thái trước khi bind | Đọc snapshot sau bind và validate lại. R8 mở ở đăng ký cuối, AcceptedUpdates vẫn 0 |
| Log local đã đổi cache nhưng roster vẫn giữ cũ | Struct lấy từ mảng được sửa như bản sao; lần đánh giá sau dùng dữ liệu cũ | Dùng Set Array Elem ghi đúng index sau sửa. Kiểm slot trong mảng, không chỉ biến local |
| Observer cũng ngừng nhận sau StopCoordinator | Unbind All xóa cả listener ngoài phạm vi sở hữu | Unbind đúng hai handler của coordinator trên từng instance. R7 phải chứng minh observer còn nhận một thay đổi mới |
| Output Log có Accessed None khi nguồn/màn mất | Gọi hàm trên reference trước nhánh IsValid; teardown không theo thứ tự mình đoán | Tách exec kiểm validity; xóa membership trước cleanup; bỏ gọi source/view không còn dùng được. Chạy riêng từng setup R9 |
| Màn nâng thêm sau mỗi đánh giá | Cộng offset vào vị trí hiện tại; cùng kết quả tạo vị trí khác nhau | Set Relative Location tới hai đích cố định. R2 từ Active=2 lên 3 không làm tăng độ nâng |
| Fixture chỉ chạy đúng sau khi chèn Delay | Phụ thuộc BeginPlay ngẫu nhiên giữa Actor; thời gian chờ che trạng thái chưa sẵn sàng | Driver thực hiện Initialize → Configure → Register rõ ràng, dừng ca khi đầu ra lỗi; không dùng Delay làm validation |
| Đổi công tắc phòng này lại đổi màn phòng khác | Bind vào nhầm source instance hoặc cấu hình nhầm owner/view; hai fixture bị ghép chéo | Kiểm từng reference driver và target bind/unbind; ApplyView từ owner khác phải trả WrongOwner, không đổi màn |

Cast không chứng minh nguồn thuộc roster; Delay không chứng minh nguồn sẵn sàng. Tìm hợp đồng thiếu thay vì thêm hai node này ở mọi nơi.

## 16. Các quyết định cần giữ khi mở rộng

Coordinator tập trung luật, không xử lý input hay hiệu ứng nguồn. Reference trực tiếp tại driver là điểm lắp ráp hợp lệ; điều cần bỏ là mỗi nguồn biết mọi nguồn khác.

Snapshot trả lời trạng thái hiện tại; event báo có thay đổi. Thiếu snapshot dễ bỏ lỡ InitialOn; thiếu event dễ dẫn tới polling.

Fail-closed khiến Threshold đóng khi thiếu nguồn dù đủ K. Puzzle khác được phép chọn luật khác nhưng phải đổi hợp đồng và test, không âm thầm sửa phép so sánh.

Khi thêm nhiều lớp nguồn, có thể dùng interface cho ReadState. Interface không tạo registry hay bảo đảm ID duy nhất. Interface Message tới object không thực thi interface không chứng minh thao tác đã thành công. [Implementing Blueprint Interfaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6)

## Bài thực hành

Sáu bài dưới đây độc lập: mỗi bài bắt đầu từ đúng dữ kiện riêng, không tiếp tục trạng thái hoặc log của bài trước. Giữ phần đáp án đóng cho đến khi đã ghi kết quả của mình.

### Bài 1. Dự đoán từng trạng thái trong Threshold

Cấu hình Expected=[A,B,C], K=2, mọi nguồn đã đăng ký hợp lệ, ban đầu đều false. Các thao tác: A=true; B=true; B=true lần nữa; RemoveSource(C); RegisterSource(C) với C vẫn false; A=false. Ghi Active, Present và Open sau **từng thao tác**, đồng thời chỉ ra thao tác nào không phát StateChanged.

### Bài 2. Hai Actor nhận cùng ID

Trong một phiên riêng, coordinator AllOf có Expected=[A,B,C], cả ba nguồn hợp lệ và đang bật. A1 giữ vai trò A với revision=7; B/C ở revision=1. Actor A2 đã InitializeSource, có ID=A, revision=1, IsOn=false và chưa đăng ký. Hãy nêu kết quả khi đăng ký A2 trước khi tháo A1, rồi viết chuỗi thao tác tối thiểu để thay thành viên mà không có thời điểm coi cả hai là hai vai trò; ghi Open sau từng bước.

### Bài 3. Notification cũ sau thay thành viên

Trong một fixture riêng, Expected=[A,B,C], AllOf, ba slot hợp lệ. Slot A hiện giữ A2 với CachedOn=false, CachedRevision=1; B/C đang bật. A1 không còn membership nhưng vẫn là object còn dùng được. Hệ thống thử nhận `Emitter=A1, ClaimedId=A, NewOn=true, NewRevision=8`. Nếu chỉ so revision, bạn có thể chấp nhận nhầm thế nào? Với thiết kế bài, bước nào phải dừng notification và slot A có được đổi không?

### Bài 4. Tìm lỗi trong graph giả

```text
OnStateChanged(Id, IsOn):
    If IsOn: ActiveCount += 1
    Else: ActiveCount -= 1
    If ActiveCount >= Length(RegisteredSources): OpenVisual()

OnSourceRemoved(Source):
    RegisteredSources.Remove(Source)
```

Chỉ ra ít nhất năm lỗi hoặc trường hợp thiếu. Viết lại quy tắc quyết định bằng ExpectedIds, Healthy và cache theo slot, không cần vẽ đầy đủ graph.

### Bài 5. Thiết kế bằng chứng cleanup

Trong một phiên mới, AllOf Expected=[A,B,C], ba nguồn đã đăng ký và đang bật. A có hai listener: coordinator và BP_SourceObserver chỉ ghi log, không gọi ngược nguồn. Bạn cần chứng minh StopCoordinator chỉ tháo listener của nó, không làm mất listener độc lập. Mô tả cách kiểm tra setup trước Stop, bước thực hiện, hai kết quả phải quan sát và một kết quả không đủ để kết luận PASS.

### Bài 6. Mở rộng bốn nguồn mà không sửa từng nguồn

Trong một phiên độc lập, cấu hình [A,B,C,D], Threshold K=3. A/B/C đã đăng ký hợp lệ: A và B bật, C tắt; D cùng BP_RosterSwitch đã InitializeSource với InitialOn=true nhưng chưa đăng ký. Hãy ghi Active, Present, Healthy và Open trước khi đăng ký D, sau khi đăng ký D, sau khi C.CloseSource(); nêu những phần cần sửa cấu hình/reference và những lớp không cần thêm nhánh graph riêng.

## Câu hỏi tự kiểm tra

1. Vì sao `Is Valid` thành công chưa đủ để nhận một source vào puzzle?
2. Vì sao event cần mang Emitter dù đã có ClaimedId?
3. Đăng ký cùng source hai lần có nên tạo hai lần đánh giá không?
4. Điều gì phân biệt một nguồn tắt với một nguồn không còn hợp lệ?
5. Nguồn mới bắt đầu revision=1 có bị từ chối vì nguồn cũ từng lên revision=7 không?
6. Tại sao màn không nên tự đếm lại nguồn?
7. Tại sao K=2 vẫn có thể Closed khi Active=2?
8. Vì sao một sơ đồ hợp lý chưa đủ để ghi PASS cho test EndPlay?

## 17. Đáp án gợi ý

<details>
<summary>Đáp án bài 1: Threshold theo từng thao tác</summary>

| Thao tác | Active | Present | Open | Giải thích |
| --- | ---: | ---: | --- | --- |
| A=true | 1 | 3 | false | Chưa đạt K |
| B=true | 2 | 3 | true | Đủ roster và đủ ngưỡng |
| B=true lần nữa | 2 | 3 | true | Unchanged, không phát StateChanged |
| RemoveSource(C) | 2 | 2 | false | Thiếu một vai trò cấu hình |
| RegisterSource(C=false) | 2 | 3 | true | Đủ roster trở lại, C không cần bật |
| A=false | 1 | 3 | false | Không còn đủ ngưỡng |

Remove và Register là thay đổi membership do coordinator xử lý, không phải StateChanged của C.

</details>

<details>
<summary>Đáp án bài 2: Thay Actor, không nhân vai trò</summary>

Đăng ký A2 khi A1 còn giữ chỗ trả RoleOccupied, roster không đổi và Open vẫn true. Sau đó RemoveSource(A1): xóa membership trước, tháo handler, đánh giá Open=false do thiếu A. RegisterSource(A2) đọc snapshot false revision=1 và lấp đúng slot A; đủ roster nhưng AllOf vẫn Open=false vì A2 tắt. Không so revision của A2 với A1 vì đó là hai vòng đời nguồn khác nhau. Các nguồn khác không cần biết việc thay thế này.

</details>

<details>
<summary>Đáp án bài 3: Danh tính nguồn đi trước revision</summary>

Revision=8 lớn hơn cache của A2 không làm A1 trở thành nguồn được phép phát cho vai trò A. Handler phải tìm slot có Source đúng bằng Emitter; không tìm thấy A1 thì UnknownEmitter và dừng. CachedOn=false và CachedRevision=1 của A2 giữ nguyên; không tạo đánh giá mới. Chỉ kiểm tra ID+revision sẽ có thể ghi trạng thái true của đối tượng cũ lên slot mới và mở sai khi B/C đang bật.

</details>

<details>
<summary>Đáp án bài 4: Các lỗi của bộ đếm event</summary>

Các lỗi gồm: cộng trùng true; trừ lặp false có thể âm; không lưu trạng thái từng vai trò; không kiểm tra Emitter; không kiểm tra ID thuộc cấu hình; không kiểm tra nguồn còn hợp lệ; bỏ qua snapshot ban đầu; mẫu số giảm khi mất nguồn; mảng rỗng có thể thỏa điều kiện; không đóng lại khi điều kiện sai; không có cleanup hoặc quy tắc thay thế.

Thay bằng một slot duy nhất cho mỗi ExpectedId. Chỉ nhận notification từ đúng source đang giữ slot; cập nhật boolean tuyệt đối sau khi kiểm tra snapshot/revision. Healthy đòi đủ mọi slot có nguồn hợp lệ. AllOf dùng Healthy AND Active==N; Threshold dùng Healthy AND Active>=K, với K đã được validate. Mất nguồn xóa membership, không xóa nghĩa vụ cấu hình.

</details>

<details>
<summary>Đáp án bài 5: Hai listener cần được quan sát riêng</summary>

Bind coordinator và observer độc lập vào A. Kiểm tra ban đầu cả hai nhận một thay đổi hợp lệ. StopCoordinator, rồi đổi A sang trạng thái khác. Coordinator không tạo đánh giá mới, trong khi observer vẫn ghi sự kiện mới. Chỉ thấy màn đóng chưa đủ: màn có thể đóng nhưng callback vẫn còn bind; chỉ thấy không còn log nào cũng chưa đủ vì có thể đã UnbindAll làm mất cả observer.

</details>

<details>
<summary>Đáp án bài 6: Bốn nguồn và ngưỡng ba</summary>

Trước D, Present=3/4, Active=2, Healthy=false, Closed. Sau đăng ký D đang bật, snapshot làm Present=4/4, Active=3, Healthy=true, Open. Khi C mất, Present=3/4, Active=3 nhưng Healthy=false nên Closed. Cấu hình và driver cần thêm D; graph chung của nguồn, coordinator và màn không cần thêm nhánh riêng cho D nếu đã dùng slot và vòng lặp giới hạn như bài.

</details>

<details>
<summary>Đáp án phần tự kiểm tra</summary>

1. Validity chỉ là một điều kiện dùng đối tượng; còn readiness, ID, membership, vai trò trống và revision phải được kiểm tra.
2. ID cho biết vai trò tự nhận; Emitter cho biết instance thực sự đang thông báo và phải khớp source đã đăng ký.
3. Không. AlreadyRegistered là no-op đối với roster và số đánh giá.
4. Nguồn tắt vẫn hợp lệ, vẫn tính Present; nguồn mất hiệu lực không được tính Present và làm Healthy=false.
5. Không, nếu nguồn mới được đăng ký đúng sau tháo nguồn cũ. Cache revision được khởi tạo theo instance mới.
6. Nếu màn tự đếm, luật bị nhân đôi và có thể mâu thuẫn; màn chỉ áp dụng kết quả có serial của owner.
7. Vì thiếu hoặc hỏng một vai trò bắt buộc, hoặc cấu hình/view không hợp lệ; đạt ngưỡng không bỏ qua Healthy.
8. Chưa quan sát được vòng đời thực tế, thứ tự teardown và lỗi tham chiếu; chỉ có oracle, không có bằng chứng chạy.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Từ chối roster rỗng, ID None/lặp và K ngoài [1,N]; không thêm listener khi Configure thất bại.
- [ ] RuntimeId chụp một lần, nguồn không giữ reference tới các nguồn khác hoặc màn; driver truyền đúng Name và instance.
- [ ] Register kiểm tra object/ID/readiness và uniqueness; cùng instance trả AlreadyRegistered, instance cùng ID trả RoleOccupied khi chưa tháo.
- [ ] Đọc và validate snapshot sau bind; case InitialOn=true đạt trạng thái cuối mà AcceptedUpdates vẫn 0.
- [ ] Mọi slot struct đã sửa được ghi lại đúng index; số Active/Present không vượt ExpectedCount.
- [ ] Duplicate/stale không làm tăng Active hay Eval; payload trái snapshot loại đúng membership rồi giữ đóng.
- [ ] Thiếu hoặc hỏng một thành viên làm Healthy=false ở cả AllOf/Threshold; N không giảm theo số source còn sống.
- [ ] Remove/Stop xóa membership trước, unbind đúng instance và delegate; observer độc lập vẫn nhận sau Stop.
- [ ] Màn không collision, chỉ nhận owner/serial mới và đặt đích tương đối cố định; reference màn mất không bị gọi.
- [ ] R1–R8 được chạy từ phiên riêng, lưu log từng bước so với oracle; từng setup R9 có bằng chứng riêng, không suy thời điểm callback.
- [ ] Hồ sơ ghi rõ phiên bản engine, expected/observed và PASS/FAIL/NOT_RUN/BLOCKED từng ca; chưa có chứng cứ không ghi PASS, không tuyên bố đóng gói/hiệu năng/an toàn ngoài đời.

## 18. Tổng kết

**Cấu hình xác định vai trò phải có; registry xác định instance giữ vai trò; snapshot xác định trạng thái hiện tại; dispatcher báo cần xem xét lại; coordinator là nơi duy nhất tính luật.** Tách bốn trách nhiệm này giúp thêm hoặc thay Actor mà không sửa từng nguồn và vẫn giải thích được vì sao màn đang mở hay đóng.

## Tài liệu tham khảo

Các liên kết trong từng mục hỗ trợ cơ chế engine. RosterGallery, giới hạn tám vai trò, chính sách fail-closed và oracle số học là thiết kế học tập của bài, không phải mẫu Epic chứng nhận. Các trang dưới đây đã đối chiếu ở nhánh tài liệu UE 5.6; project cần kiểm tra lại node/pin theo engine thực tế.

- [Epic Games — Event Dispatchers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6)  
  Tra cách khai báo dispatcher, thêm payload và gọi các event đã bind; dùng để đối chiếu chữ ký StateChanged/Unavailable.
- [Epic Games — Binding and Unbinding Events, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6)  
  Tra Bind Event, Unbind Event và phạm vi Unbind All; dùng để rà cleanup không xóa listener độc lập.
- [Epic Games — Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)  
  Tra các đường BeginPlay/EndPlay, streaming unload và phân biệt kết thúc hoạt động với garbage collection; dùng để thiết kế R9 mà không giả định thứ tự teardown.

