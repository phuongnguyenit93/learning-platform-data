# Phát sự kiện bằng Event Dispatcher và tháo đăng ký khi không còn sử dụng

> **Trọng tâm bài học:** Phát thông báo từ đúng publisher sau commit, để từng subscriber tự quản lý bắt đầu nghe, snapshot đầu và ngừng nghe. **Nguyên tắc cốt lõi:** Kiểm đúng source instance, subscriber object và handler rồi đối chiếu counter trước/sau; hình phản hồi đúng một lần không thay cho bằng chứng binding đã được tháo đúng phạm vi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tạo Event Dispatcher mang dữ liệu có nghĩa, phát sau khi trạng thái đã được chấp nhận.
- Nối hai subscriber độc lập với đúng instance publisher, không bắt publisher giữ danh sách lớp giao diện.
- Phân biệt Bind, Call, Unbind một handler, Unbind All và thao tác Assign tạo node trong Editor.
- Khởi tạo phần nhìn bằng snapshot, đổi publisher và mở lại một subscriber mà không phát lại nghiệp vụ.
- Chứng minh một subscriber đã ngừng nhận bằng đối chứng còn nghe, thay vì chỉ kiểm tra hình ảnh của nó.
- Tách kết quả dự đoán, bằng chứng chạy thực tế và những điều fixture chưa kiểm tra.

## 1. Bối cảnh: một nguồn dữ liệu, hai cách phản hồi

Một bảng điều khiển khu trưng bày giữ giá trị từ 0 đến 9. Khi giá trị đổi, bảng chữ cập nhật số và đèn đổi cường độ. Source chỉ công bố thay đổi đã được chấp nhận, không cần biết lớp hiển thị cụ thể.

Event Dispatcher phù hợp với quan hệ quan sát một-nhiều; nó không tự tìm tất cả Actor hay thay lệnh cần kết quả thành công/thất bại. Xem [Blueprint Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6).

Bài dùng Blueprint Actor trong một phiên cục bộ. Hàm/handler của lượt thử chính không có latent, timer hoặc tải bất đồng bộ. Chưa thiết kế replication, streaming, lưu tiến trình hay đa luồng.

Chuẩn bị Level thử riêng `L_SignalGallery`, biết tạo Actor, function, Struct và ref instance. Dùng UE 5.6 làm mốc khái niệm; trang node API hiện hành khác phiên bản được ghi ở cuối. Không cần plugin hay gói ngoài.

**Toàn bộ số liệu dưới đây là dự đoán từ graph, chưa chạy Unreal. Giữ observed là NOT RUN cho đến khi có bằng chứng thật.**

## 2. Đọc vòng đời một đăng ký

Một đăng ký cần xác định đủ:

```text
publisher instance + dispatcher + subscriber object/handler
```

Hai publisher cùng class vẫn khác object. Hai subscriber có hàm cùng tên vẫn là hai người nghe khác nhau.

`Bind Event` nối handler; `Call` phát; handler đứng một mình chưa bind không tự nghe. `OnStateChanged` nghĩa là việc đã xảy ra. Driver muốn sửa dữ liệu phải gọi `TrySetValue`, không gọi thẳng thông báo rồi giả sử biến nguồn đổi theo.

```text
Driver -> Panel_A.TrySetValue(8) -> đọc Result
Panel_A nếu chấp nhận:
    ghi Value/Revision -> chụp snapshot -> Call OnStateChanged(Self, Snapshot)
Subscriber -> xác minh payload -> đổi phần nhìn của mình
```

[Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) hướng dẫn khai báo và input. Fixture không dùng payload để nhờ listener điền một kết quả quyết định commit.

Không thiết kế bảng chữ đọc kết quả mà đèn vừa ghi: thứ tự multicast không được bảo đảm theo thứ tự Bind, theo [Multi-cast Delegates](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6). Mỗi bên đọc cùng dữ liệu đã commit và tự xử lý. Việc có quan hệ hoàn tất bắt buộc cần một luồng điều phối riêng, không thêm Bind để ép thứ tự.

## 3. Phân biệt tháo một handler với xóa cả danh sách

`Unbind Event` cần đúng Target và delegate của đăng ký. `Unbind All Events` rộng hơn: bảng chữ tự đóng không được xóa người nghe của đèn hoặc Level Blueprint. Tài liệu [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6) cũng nêu một event không được thêm lặp chỉ vì chạy lại Bind. Điều đó không sửa bind nhầm source, hai handler khác nhau hay nhiều subscriber bị tạo thừa.

Fixture vẫn dùng Start idempotent để kiểm soát snapshot/counter, không chỉ danh sách binding.

### 3.1. Assign không là chính sách vòng đời

Trong tài liệu UE 5.6, Assign tạo Bind node và event tương ứng đã nối. Không diễn giải chữ này thành cam kết thay tất cả listener, chỉ bind một lần hoặc tự tháo khi ẩn UI. [Creating Dispatcher Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6) mô tả thao tác Editor đó.

Bài dùng Bind và handler có tên. Nếu tạo bằng Assign, kiểm đúng delegate event tại Unbind, không tạo event khác cùng chữ ký để thay thế.

### 3.2. Self và Target phải được đọc trong ngữ cảnh

Self của subscriber là chính subscriber; Target của Bind/Unbind vẫn là ref publisher. Self tại Call trong source là publisher đang phát. Nối Target tường minh và dùng ca hai nguồn cùng class để kiểm, không suy rằng một Call sẽ phát trên mọi instance.

Bốn triệu chứng cần tách: chưa bind, bind nhầm nguồn, source từ chối thay đổi, hoặc handler nhận nhưng tự từ chối. Vì vậy, bộ bằng chứng ghi cả BroadcastCount, EventSeen và EventApplied.

## 4. Hợp đồng dữ liệu của SignalGallery

### 4.1. Asset cần tạo

Tạo folder `/Game/SignalGallery`, các asset sau:

| Asset | Loại | Vai trò |
|---|---|---|
| `ST_SignalState` | Blueprint Struct | Payload chỉ có giá trị đơn giản |
| `E_SignalSetResult` | Enum | Kết quả yêu cầu sửa nguồn |
| `E_ListenResult` | Enum | Kết quả bắt đầu/ngừng nghe |
| `BP_SignalPanel` | Actor | Publisher sở hữu Value và Revision |
| `BP_SignalPlaque` | Actor | Subscriber hiện chữ |
| `BP_SignalLamp` | Actor | Subscriber điều khiển đèn |
| `BP_SignalGalleryDriver` | Actor | Truyền ref và chạy một ca được chọn |
| `L_SignalGallery` | Level | Chứa hai nguồn, hai subscriber và Driver |

Đây là tên do bài quy ước, không phải API Unreal. Không thay toàn bộ đường dẫn dự án đang có để khớp tên.

`ST_SignalState` có ba field:

| Field | Kiểu | Điều kiện |
|---|---|---|
| `SourceId` | Name | Không là `None` khi nguồn được khởi tạo |
| `Revision` | Integer | Từ 0 đến 9.999 trong fixture |
| `Value` | Integer | Từ 0 đến 9 |

Dispatcher `OnStateChanged` có hai input:

```text
Emitter: BP_SignalPanel Object Reference
State: ST_SignalState, truyền giá trị, không bật Pass-by-Reference
```

SourceId phục vụ đối chiếu hồ sơ, Emitter xác nhận object nào đã phát. Một mã giống nhau không biến hai Actor thành cùng object. Driver phải cấp `A` và `B` khác nhau cho hai nguồn; ca thử chính không cho đổi SourceId giữa phiên.

### 4.2. Kết quả lệnh

`E_SignalSetResult` gồm:

```text
Applied
Unchanged
NotReady
Busy
InvalidValue
RevisionLimit
Closed
```

`E_ListenResult` gồm:

```text
Started
AlreadyListening
Stopped
AlreadyStopped
InvalidSource
SourceNotReady
InvalidSnapshot
Closed
Busy
```

Các enum không cần số gán tay. Không dùng `true` để gộp “đã nghe sẵn” với “vừa mở phiên mới” nếu bộ bàn giao cần phân biệt chúng.

### 4.3. Bất biến cần giữ

1. Chỉ `TrySetValue` sửa Value sau khởi tạo.
2. `Revision = CommitCount = BroadcastCount` trong các ca không có reset nguồn.
3. Một lệnh `Unchanged` không tăng ba số trên.
4. Source ghi trạng thái xong mới chụp payload và phát.
5. Subscriber không yêu cầu source phát thêm để lấy trạng thái ban đầu.
6. Đóng một subscriber không làm subscriber kia ngừng nghe.
7. Đổi nguồn phải tháo đúng binding cũ trước khi tạo binding mới.
8. `InitialApplied` không phải số thông báo đã nhận.
9. Trạng thái dữ liệu của publisher không phụ thuộc số lượng subscriber.
10. Không một ca nào được kết luận đã đạt chỉ từ một ảnh đèn hoặc text.

## 5. Dựng publisher có một đường phát

### 5.1. Biến và phạm vi ghi

Trong `BP_SignalPanel`, giữ các biến runtime không Instance Editable:

| Biến | Default | Nơi ghi |
|---|---:|---|
| `SourceId` | None | `InitializePanel` |
| `Value` | 0 | `InitializePanel`, `TrySetValue` |
| `Revision` | 0 | `InitializePanel`, `TrySetValue` |
| `bReady` | false | `InitializePanel`, `ClosePanel` |
| `bClosed` | false | `ClosePanel` |
| `bPublishing` | false | `TrySetValue` |
| `SetAttemptCount` | 0 | Mỗi lần vào `TrySetValue` |
| `CommitCount` | 0 | Chỉ nhánh Applied |
| `BroadcastCount` | 0 | Ngay trước Call trên nhánh Applied |

Không có Tick cập nhật Value. Construction Script chỉ phục vụ bố cục nếu cần, không bind, không phát hoặc tăng counter. BeginPlay của source không reset dữ liệu sau khi Driver đã gọi khởi tạo.

### 5.2. InitializePanel

Tạo hàm impure:

```text
InitializePanel(InId: Name, InitialValue: Integer)
  -> bInitialized: Boolean
```

Graph:

1. Nếu `bClosed` hoặc `bReady` đã true: trả false, không sửa gì.
2. Nếu `InId == None` hoặc InitialValue ngoài [0,9]: trả false.
3. Ghi SourceId, InitialValue, Revision=0; các counter bằng 0.
4. Ghi `bReady=true` sau khi dữ liệu đã đầy đủ.
5. Trả true, không Call Dispatcher.

Đây là khởi tạo một lần trong fixture, không phải reset bất kỳ lúc nào. Muốn chạy lại một ca, bắt đầu PIE mới. Đừng đưa reset vào getter để có con số “đẹp”.

### 5.3. TryReadState

Tạo hàm impure trả `bAvailable` và `State`. Nó không thay trạng thái source.

```text
State mặc định: SourceId=None, Revision=0, Value=0
bAvailable = false

Nếu bClosed hoặc không bReady:
    Return

State = Make ST_SignalState(SourceId, Revision, Value)
bAvailable = true
Return
```

Dùng output struct của đúng lần gọi để bind ban đầu. Không để caller đọc ba biến rời rạc rồi ghép chúng qua các luồng có latent. Tính impure ở đây làm điểm đọc hiện rõ trên exec; không có nghĩa getter được phép tăng Revision.

### 5.4. TrySetValue

Tạo hàm impure có input `NewValue: Integer`, output `Result` và `AfterState`. Khởi tạo AfterState từ trạng thái hiện có bằng một local snapshot ở đầu hàm; nếu source chưa sẵn sàng, output này chỉ là dữ liệu chẩn đoán, không được coi là snapshot có thể áp dụng.

Thứ tự kiểm tra là một phần hợp đồng:

```text
SetAttemptCount += 1

Nếu bClosed:       Result=Closed; Return
Nếu không bReady:  Result=NotReady; Return
Nếu bPublishing:   Result=Busy; Return
Nếu NewValue ngoài [0,9]: Result=InvalidValue; Return
Nếu NewValue == Value:    Result=Unchanged; Return
Nếu Revision >= 9999:     Result=RevisionLimit; Return

bPublishing = true
Value = NewValue
Revision += 1
CommitCount += 1
LocalState = Make ST_SignalState(SourceId, Revision, Value)
AfterState = LocalState
BroadcastCount += 1
Call OnStateChanged(Target=Self, Emitter=Self, State=LocalState)
bPublishing = false
Result = Applied
Return
```

Không có nhánh latent trong hàm này hoặc handler của bài. `bPublishing` là guard của bàn thử: một callback thử gọi ngược `TrySetValue` trong cùng lượt phát sẽ bị Busy, không tạo chuỗi phản hồi vô hạn. Nó không phải khóa đồng bộ đa luồng.

Ngay cả khi không có người nghe, nhánh Applied vẫn ghi đúng trạng thái và tăng BroadcastCount. Counter này đếm số lần source thực thi node Call, không là số listener và không là biên nhận thành công của phần nhìn. Cách tạo node Call được Epic mô tả ở [Calling Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/calling-event-dispatchers-in-unreal-engine?application_version=5.6).

### 5.5. ClosePanel và EndPlay

`ClosePanel` chỉ đặt `bClosed=true` và `bReady=false`, có thể gọi lặp. Nó không tự phát một thông báo giả như Value=0, không xóa binding của subscriber khác và không nhận lệnh mở lại. Trong Event EndPlay, gọi cùng `ClosePanel`.

Cấu hình vòng đời chính sẽ đóng subscriber trước khi đóng source. Nếu source bị hủy trước, bài dùng nhánh kiểm tra riêng ở mục 11, không giả vờ rằng một nguồn đã biến mất vẫn tự gửi được snapshot mới.

Không thêm `Unbind All` vào source chỉ để làm sạch counter. Các binding còn hợp lệ hay không và bộ nhớ được thu hồi lúc nào là chuyện khác với quyền nhận dữ liệu của subscriber.

## 6. Dựng hai subscriber độc lập

Tạo `BP_SignalPlaque` và `BP_SignalLamp` đều kế thừa Actor, không bắt chúng kế thừa cùng một Blueprint gameplay. Trong dự án lớn có thể dùng Component chung cho giao thức subscription; ở đây dựng hai graph tương ứng để người học nhìn rõ hai object tự sở hữu đăng ký.

### 6.1. Phần nhìn tối thiểu

`BP_SignalPlaque`:

- Default Scene Root.
- Text Render Component tên `ValueText`.
- Giá trị ban đầu hiển thị `OFFLINE`.
- Khi có snapshot hợp lệ, text theo mẫu `{SourceId}: {Value} / r{Revision}`.

`BP_SignalLamp`:

- Default Scene Root.
- Point Light Component tên `ValueLight`, Mobility phù hợp để đổi giá trị lúc chơi.
- Intensity ban đầu bằng 0.
- Khi có snapshot hợp lệ: `ExpectedIntensity = 200 + 100 * Value`.

Trong bài, Intensity chỉ là giá trị số cài cho component. Cảm giác sáng còn phụ thuộc exposure, khoảng cách và thiết lập ánh sáng; không nghiệm thu công thức bằng mắt. Nếu component hiển thị không hợp lệ, giữ lỗi riêng, không báo đã cập nhật thành công.

API [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) và [Set Intensity](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/Light/SetIntensity) hiện được tài liệu hóa ở UE 5.9. Dùng chúng để kiểm Target/input, rồi đối chiếu node tại engine mình dùng; không coi ảnh menu là giống tuyệt đối giữa các bản.

### 6.2. Biến giống nhau trong hai subscriber

| Biến | Default | Ý nghĩa |
|---|---:|---|
| `BoundSource` | None | Nguồn mà handler của object này đã nối |
| `BoundSourceId` | None | Mã source chấp nhận tại lúc bắt đầu |
| `bListening` | false | Cổng cho phép nhận của phiên nghe |
| `bTransition` | false | Chặn Start/Stop reentrant trong giao thức của bài |
| `bClosedSelf` | false | Subscriber đã kết thúc vòng đời |
| `bHasSnapshot` | false | Phần nhìn hiện có dữ liệu hợp lệ |
| `AppliedRevision` | -1 | Revision cuối được áp dụng trong phiên nghe |
| `AppliedValue` | 0 | Giá trị cuối được áp dụng trong phiên nghe |
| `StartCount` | 0 | Số lần thực sự bắt đầu phiên nghe mới |
| `StopCount` | 0 | Số phiên nghe được đóng cục bộ |
| `InitialApplied` | 0 | Số snapshot đầu phiên được áp dụng |
| `EventSeen` | 0 | Số lần handler Dispatcher thực sự được gọi |
| `EventApplied` | 0 | Số payload sự kiện được áp dụng |
| `IgnoredEvents` | 0 | Số lần handler được gọi nhưng payload không được áp dụng |
| `bProbeReentry` | false | Chỉ bật ở bảng chữ trong ca R8 |
| `ProbeAttemptCount` | 0 | Số thử gọi ngược trong probe |
| `LastProbeResult` | Unchanged | Result của lần thử probe gần nhất |

Counter tích lũy suốt một ca PIE, không đặt lại khi Stop hoặc đổi nguồn. `AppliedValue` và `AppliedRevision` chỉ có ý nghĩa hiện hành khi `bHasSnapshot=true`. Sau Stop, bài đặt chúng về 0 và -1 để không dùng nhầm dữ liệu lịch sử làm dữ liệu đang sống.

`StopCount` đo quyền nhận cục bộ bị đóng, **không** tự chứng minh engine đã chạy Unbind khi publisher không còn hợp lệ. Vì thế log cleanup còn ghi `UnbindAttempted=true/false`.

### 6.3. Tạo handler có danh tính ổn định

Trong mỗi subscriber:

1. Tạo hàm impure `HandleChanged`, input `Emitter: BP_SignalPanel Object Reference` và `State: ST_SignalState`, không có output.
2. Từ pin Event của Bind, tạo `Create Event` rồi chọn đúng hàm `HandleChanged` trên Object=Self.
3. Ở Unbind, dùng cùng Object=Self và cùng function `HandleChanged`, với cùng chữ ký.
4. Không chọn một hàm khác chỉ vì nó có cùng input; đó là handler khác.
5. Compile sau khi đổi chữ ký Dispatcher, rồi kiểm lại cả nơi Bind lẫn Unbind.

Để tạo chữ ký từ đầu có thể dùng Custom Event khớp signature theo tài liệu. Nếu dùng Custom Event thuần trong EventGraph, dây delegate của **chính event đó** phải tới cả Bind và Unbind. Không tạo một Custom Event mới tên gần giống cho bước tháo.

Ví dụ chính thức [Creating a Scriptable Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-a-scriptable-tool-in-unreal-engine?application_version=5.6) minh họa `Create Event` chọn hàm phù hợp chữ ký. Bài chỉ mượn thao tác nối delegate đó; **không bật Scriptable Tools hoặc Geometry Script** để làm SignalGallery.

### 6.4. Hàm ApplyState

Tạo hàm riêng trong mỗi subscriber:

```text
ApplyState(
    Emitter: BP_SignalPanel Object Reference,
    State: ST_SignalState,
    bFromInitialRead: Boolean
) -> bApplied: Boolean
```

Dựng lần lượt các nhánh Return false:

1. `bClosedSelf` hoặc không `bListening`.
2. `BoundSource` không hợp lệ hoặc `Emitter != BoundSource`.
3. `State.SourceId != BoundSourceId` hoặc SourceId=None.
4. State.Value ngoài [0,9] hoặc State.Revision ngoài [0,9999].
5. Đã có snapshot và `State.Revision <= AppliedRevision`.
6. Component hiển thị của subscriber này không hợp lệ.

Đây là xác thực dữ liệu của fixture, không phải ranh giới bảo mật mạng. `Is Valid` kiểm khả năng dùng object; nó không xác minh SourceId, quyền nghiệp vụ hay instance được chọn đúng. Xem [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid), trang API hiện hành UE 5.9.

Nhánh chấp nhận:

```text
AppliedRevision = State.Revision
AppliedValue = State.Value
bHasSnapshot = true

Nếu bFromInitialRead:
    InitialApplied += 1
Ngược lại:
    EventApplied += 1

Plaque:
    Format Text "{Id}: {Value} / r{Revision}"
    Set Text(Target=ValueText, Value=FormattedText)

Lamp:
    Intensity = 200.0 + 100.0 * ToFloat(State.Value)
    Set Intensity(Target=ValueLight, NewIntensity=Intensity)

bApplied = true
Return
```

Hàm không gọi lại source, không bind/unbind và không phát yêu cầu đổi Value. Đó là lý do việc cập nhật text hoặc đèn không biến thành cập nhật nghiệp vụ thứ hai.

Các phép đọc pure nếu có phải chỉ dùng để tính. Không cài tăng counter vào getter pure, vì số lần engine cần giá trị không nên quyết định số sự kiện đã nhận. Phân biệt này được mô tả tại [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6).

### 6.5. HandleChanged

Thân hàm:

```text
EventSeen += 1
LocalApplied = ApplyState(Emitter, State, false)
Nếu không LocalApplied:
    IgnoredEvents += 1
    Return

Nếu Self là Plaque và bProbeReentry:
    ProbeAttemptCount += 1
    LastProbeResult = Emitter.TrySetValue(State.Value + 1).Result
Return
```

`bProbeReentry` là nhánh kiểm tra riêng, tắt trong R1–R7. Nó không là cơ chế gameplay. Trong R8, source đang giữ `bPublishing=true` nên thử gọi ngược trả Busy. Không thêm callback tự đóng source, hủy Actor hoặc thay đổi danh sách subscription giữa một lượt multicast. Muốn điều phối chuyển phiên phức tạp, hãy đưa quyết định đó ra sau lời gọi phát của source.

Nếu handler bị gọi từ nguồn cũ sau khi đổi nguồn, guard có thể ngăn hỏng phần nhìn nhưng `EventSeen` và `IgnoredEvents` vẫn tăng. Đây là dấu vết để phát hiện binding sót, không phải lý do được phép bỏ Unbind.

## 7. StartListening, StopListening và snapshot đầu tiên

Chỉ nhận sự kiện tương lai không đủ để dựng UI. Source có thể đã đổi hai lần trước khi bảng chữ được mở. Bài chọn giao thức “bind rồi đọc snapshot hiện tại”, thay vì yêu cầu publisher phát lại lịch sử.

Ý tưởng khởi tạo phần nhìn sau khi nối thông báo cũng xuất hiện trong [Driving UI Updates with Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/driving-ui-updates-with-events-in-unreal-engine?application_version=5.6). Nó không chứng minh mọi UI phải có cùng kiến trúc hoặc tự bảo đảm mức tăng FPS nào.

### 7.1. DetachCurrent là thao tác nội bộ

Tạo hàm private `DetachCurrent`, không có latent:

1. Chụp local `OldSource=BoundSource` và `WasListening=bListening`.
2. Đặt `bListening=false` **trước** khi thử cleanup.
3. Nếu `WasListening` và OldSource hợp lệ:
   - `Unbind Event from OnStateChanged`.
   - Target=OldSource.
   - Event=Create Event(Object=Self, Function=HandleChanged).
   - Ghi `UnbindAttempted=true` vào log cleanup của lượt này.
4. Nếu source không hợp lệ, ghi `UnbindAttempted=false`; không gọi hàm lên object đó.
5. Nếu WasListening, tăng `StopCount` đúng một lần.
6. Xóa BoundSource, BoundSourceId; đặt bHasSnapshot=false, AppliedRevision=-1, AppliedValue=0.
7. Gọi `ShowOffline`: plaque hiện OFFLINE, lamp Intensity=0.

Không reset EventSeen hay counter tích lũy. Hai lần Detach liên tiếp không làm StopCount tăng hai lần cho cùng phiên.

### 7.2. StartListening

Hàm public impure:

```text
StartListening(NewSource: BP_SignalPanel Object Reference)
  -> Result: E_ListenResult
```

Thứ tự cần giữ:

```text
Nếu bClosedSelf: Result=Closed; Return
Nếu bTransition: Result=Busy; Return
Nếu NewSource không hợp lệ: Result=InvalidSource; Return

NewSource.TryReadState -> bAvailable, ProbeState
Nếu không bAvailable: Result=SourceNotReady; Return
Nếu ProbeState không đạt schema:
    Result=InvalidSnapshot; Return

Nếu bListening và BoundSource==NewSource
   và BoundSourceId==ProbeState.SourceId:
    Result=AlreadyListening; Return

bTransition = true
DetachCurrent()

BoundSource = NewSource
BoundSourceId = ProbeState.SourceId
bListening = true
bHasSnapshot = false
AppliedRevision = -1
AppliedValue = 0

Bind Event to OnStateChanged:
    Target = BoundSource
    Event = Create Event(Self, HandleChanged)

BoundSource.TryReadState -> bCurrentAvailable, CurrentState
Nếu không bCurrentAvailable:
    DetachCurrent()
    bTransition=false
    Result=SourceNotReady
    Return

LocalApplied = ApplyState(BoundSource, CurrentState, true)
Nếu không LocalApplied:
    DetachCurrent()
    bTransition=false
    Result=InvalidSnapshot
    Return

StartCount += 1
bTransition = false
Result = Started
Return
```

“Schema đạt” nghĩa là ID không None, Value/Revision trong miền đã định. Cùng một kiểm tra được dùng cho ProbeState và CurrentState. Đây là hàm nối với **một** nguồn, không tự tìm Actor dự phòng.

Hai điểm dễ nối sai:

- Kiểm NewSource trước khi tháo nguồn cũ: một yêu cầu đổi sang None không được âm thầm ngắt phiên A đang tốt.
- Đọc CurrentState **sau Bind**: snapshot làm phần nhìn bắt kịp source tại mốc đọc, không chờ thay đổi kế tiếp.

Trong fixture không có latent hoặc thay đổi nguồn xen giữa giao thức. Quy trình này là quyết định thiết kế trong môi trường đã giới hạn, không là giao dịch nguyên tử cho nguồn bất đồng bộ. Nếu source có thể thay đổi qua nhiều thread hoặc callback khác, cần quy định thêm ordering/version và cách hòa snapshot với event. Không tự thêm lời hứa “không thể mất event” cho mọi kiến trúc.

### 7.3. StopListening và EndPlay của subscriber

Tạo `StopListening -> Result`:

```text
Nếu bTransition: Result=Busy; Return
Nếu không bListening:
    Result=AlreadyStopped
    Return

bTransition=true
DetachCurrent()
bTransition=false
Result=Stopped
Return
```

Bài cho phép Stop gọi lại sau một lần đã dừng, không làm gì ngoài trả AlreadyStopped. Một yêu cầu Start hợp lệ về sau vẫn có thể mở phiên mới, miễn subscriber chưa kết thúc vòng đời.

Event EndPlay của mỗi subscriber:

```text
bClosedSelf = true
bTransition = true
DetachCurrent()
bTransition = false
```

EndPlay dùng hàm cleanup nội bộ, không gọi đường public có thể trả Busy vì chính cờ teardown. Không đặt bClosedSelf trở lại false bằng nút “mở UI”; Actor đã ra khỏi gameplay không phải một bảng đang tạm ngừng nghe.

Tài liệu [Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6) mô tả EndPlay trong nhiều đường rời World và việc thu hồi bộ nhớ là giai đoạn khác. Trong bài, cleanup phải được gọi khi ngừng sử dụng subscription, không chờ đoán lúc garbage collection xảy ra.

### 7.4. ValidateSource không thay thế Unbind

Hàm public impure `ValidateSource -> bAvailable`:

- Nếu không bListening, trả false.
- Nếu BoundSource không hợp lệ: gọi StopListening, trả false.
- Nếu TryReadState trả không khả dụng: gọi StopListening, trả false.
- Nếu mã nguồn không khớp BoundSourceId: gọi StopListening, trả false.
- Ngược lại, trả true; **không** tự Apply snapshot và không tăng InitialApplied.

Hàm này cho ca source biến mất trước khi subscriber được đóng. Nó chỉ có hiệu lực khi được gọi. Không có Tick tự giám sát trong fixture; UI có thể giữ ảnh cũ cho tới điểm kiểm tra lifecycle do host điều phối. Vì vậy, tính năng thật cần chọn một đường báo nguồn kết thúc hoặc lịch kiểm phù hợp, không dựa vào im lặng của Dispatcher để suy nguồn vẫn sẵn sàng.

## 8. Sản phẩm mẫu: SignalGallery với hai nguồn và hai subscriber

### 8.1. Bố trí và cấp ref

Đặt các instance vào `L_SignalGallery`:

| Nhãn instance | Class | Dữ liệu ban đầu do Driver cấp |
|---|---|---|
| `Panel_A` | BP_SignalPanel | Id=A, Value=2 |
| `Panel_B` | BP_SignalPanel | Id=B, Value=7 |
| `Plaque_One` | BP_SignalPlaque | Chưa nghe, OFFLINE |
| `Lamp_One` | BP_SignalLamp | Chưa nghe, Intensity=0 |
| `Driver_One` | BP_SignalGalleryDriver | Chọn đúng một ca R1–R8 |

Driver có bốn biến Object Reference đúng kiểu, Instance Editable, chọn từng Actor từ Level. Không dùng Get All Actors of Class rồi lấy phần tử 0. Không dùng soft reference hoặc một asset class để giả làm ref Actor đang chơi.

Trong Driver, tạo enum ca thử `E_SignalCase` với R1 đến R8. Biến `SelectedCase` chọn trong Details trước PIE. Event BeginPlay của Driver gọi hàm `RunSelectedCase`, hàm này:

1. Kiểm đủ bốn ref, không có hai source là cùng object.
2. Gọi Panel_A.InitializePanel(A,2), Panel_B.InitializePanel(B,7), cần cả hai trả true.
3. Kiểm hai subscriber đang offline, counter bằng 0.
4. Switch SelectedCase, thực hiện đúng dãy lệnh của một ca.
5. Ghi log/ảnh snapshot ở các mốc đã nêu.

Các hàm source/subscriber không tự reset trong BeginPlay. Vì thế Driver không dựa vào thứ tự BeginPlay của các Actor để dữ liệu “tình cờ đã được dựng”. Muốn chạy ca khác, dừng PIE và chọn ca mới, không tiếp tục trên trạng thái cuối của ca trước.

### 8.2. Hàm chụp bằng chứng

Tạo getter chẩn đoán chỉ đọc `ReadSourceAudit` và `ReadListenerAudit`, hoặc cho Driver đọc các biến debug sau exec. Không cho người dùng sửa trạng thái qua các getter này.

Source audit gồm:

```text
Object identity, SourceId
Value, Revision, bReady, bClosed
SetAttemptCount, CommitCount, BroadcastCount
```

Listener audit gồm:

```text
Object identity, BoundSource identity, BoundSourceId
bListening, bHasSnapshot, AppliedValue, AppliedRevision
StartCount, StopCount, InitialApplied
EventSeen, EventApplied, IgnoredEvents
DisplayedText hoặc actual component Intensity
ProbeAttemptCount, LastProbeResult khi chạy R8
```

Dùng object identity/ref và mã A/B riêng; nhãn Actor chỉ giúp người đọc tìm nhanh. Không ghi đường dẫn người dùng, thông tin máy hoặc dữ liệu dự án riêng không liên quan vào file bàn giao.

### 8.3. Luồng điều khiển chung

```mermaid
flowchart TD
    A["Driver kiểm ref và khởi tạo A/B"] --> B{"Chọn đúng một ca"}
    B --> C["StartListening kiểm nguồn mới"]
    C --> D{"Nguồn khả dụng và schema đạt?"}
    D -- "Không" --> E["Trả lý do; giữ phiên cũ nếu có"]
    D -- "Có" --> F["Đóng gate cũ; Unbind đúng handler"]
    F --> G["Lưu source mới và Bind handler"]
    G --> H["Đọc snapshot sau Bind"]
    H --> I["Áp snapshot đầu; không tăng EventSeen"]
    I --> J["TrySetValue kiểm lệnh"]
    J --> K{"Có thay đổi được chấp nhận?"}
    K -- "Không" --> L["Trả result; không phát"]
    K -- "Có" --> M["Commit rồi Call payload"]
    M --> N["Mỗi subscriber tự xác minh và áp dụng"]
    N --> O["Stop một subscriber hoặc đổi nguồn"]
    O --> P["Đối chứng subscriber còn nghe"]
    P --> Q["Ghi actual hoặc giữ NOT RUN"]
    E --> Q
    L --> Q
```

### 8.4. Vì sao chọn kiến trúc này?

1. **Source không giữ ref lớp hiển thị:** thêm cách phản hồi không tạo thêm đường ghi Value.
2. **Snapshot giá trị và Emitter riêng:** đọc dữ liệu tại mốc xác định, đồng thời biết object nào phát.
3. **Giữ BoundSource cũ tới lúc tháo:** đổi nguồn không làm mất Target cleanup quá sớm.
4. **I/E tách nhau:** late bind phân biệt bắt kịp trạng thái với phát lại lịch sử.
5. **Đèn đối chứng bảng chữ:** Stop một bên phải giữ bên kia nhận được, bắt lỗi cleanup quá rộng.
6. **Guard reentrant:** hiển thị không âm thầm tạo commit phụ qua thứ tự callback.

Subscriber vẫn biết kiểu source để gọi Read/Bind. Dispatcher không tự xóa mọi dependency; dự án lớn có thể dùng Component/giao thức hẹp hơn, nhưng fixture hiện tại đủ kiểm vòng đời một binding.

## 9. Các lượt thử độc lập R1–R4

Mỗi ca dùng PIE mới: A=(A,2,r0), B=(B,7,r0), subscriber offline/counter=0. `P` là Plaque_One, `L` là Lamp_One; `I/E` là InitialApplied/EventApplied. Lệnh `Set` trong các dãy dưới là hàm `TrySetValue`, **không phải Set biến trực tiếp**. Start/Stop là StartListening/StopListening. Tắt probe trừ R8.

Driver thực hiện từng dòng theo exec, chụp result và audit sau mỗi bước. Không yêu cầu thứ tự log P trước L.

### 9.1. R1: ngừng một bên và nghe lại

| Bước | Thao tác | Mong đợi |
|---:|---|---|
| 1 | P.Start(A), L.Start(A) | Started; mỗi bên I=1,E=0, hiện 2/r0 |
| 2 | A.Set(4) | Applied, A=4/r1; mỗi bên E=1 |
| 3 | A.Set(4) | Unchanged, không phát |
| 4 | A.Set(12) | InvalidValue, không phát |
| 5 | A.Set(1) | Applied, A=1/r2; mỗi bên E=2 |
| 6 | P.Stop | P offline; L vẫn nghe |
| 7 | A.Set(5) | Applied, A=5/r3; L E=3, P E=2 |
| 8 | P.Start(A) | Started; I của P=2, snapshot 5/r3; Seen chưa tăng |
| 9 | A.Set(6) | Applied, A=6/r4; P E=3, L E=4 |

Cuối ca:

```text
A: Value=6, Revision=4, SetAttempt=6, Commit=4, Broadcast=4
B: Value=7, Revision=0, SetAttempt=0, Commit=0, Broadcast=0
P: nghe A, text="A: 6 / r4", Start=2, Stop=1, I=2, Seen=3, E=3, Ignored=0
L: nghe A, Intensity=800, Start=1, Stop=0, I=1, Seen=4, E=4, Ignored=0
```

Bước 7 chứng minh Stop riêng không cắt người nghe khác. Bước 8 không tăng BroadcastCount: snapshot không là một thay đổi giả.

### 9.2. R2: Start/Stop lặp

1. P.Start(A), L.Start(A): Started.
2. Start(A) lần nữa trên cả hai: AlreadyListening.
3. A.Set(3): Applied.
4. P.Stop hai lần: Stopped rồi AlreadyStopped.
5. A.Set(8): Applied.

Cuối ca A=8/r2, SetAttempt=Commit=Broadcast=2. P offline, Start=1, Stop=1, I=1, Seen=E=1. L hiện 8/r2, Intensity=1000, Start=1, Stop=0, I=1, Seen=E=2. Ignored của cả hai bằng 0.

Ca này kiểm cả snapshot và phiên nghe không tăng thừa. Nó không chứng minh an toàn khi một đoạn mã khác bind thêm handler hoặc dựng nhiều subscriber.

### 9.3. R3: P sang B, L ở lại A

Dãy lệnh:

```text
P.Start(A), L.Start(A)
A.Set(4)
P.Start(B)
A.Set(5)
B.Set(9)
```

Sau Start(B), P phải đọc B:7/r0. Cuối ca:

| Đối tượng | Trạng thái | Counter |
|---|---|---|
| A | 5/r2 | SetAttempt=Commit=Broadcast=2 |
| B | 9/r1 | SetAttempt=Commit=Broadcast=1 |
| P | nghe B, 9/r1 | Start=2, Stop=1, I=2, Seen=E=2, Ignored=0 |
| L | nghe A, 5/r2, Intensity=700 | Start=1, Stop=0, I=1, Seen=E=2, Ignored=0 |

Revision thuộc phiên nguồn: revision thấp của B không bị so với mốc A cũ. Nếu P vẫn bị callback A rồi guard bỏ qua, có thể Seen=3/E=2/Ignored=1 dù text cuối đúng. Khi đó ca FAIL vì binding cũ còn sót.

### 9.4. R4: late bind không nhận lịch sử

1. Chưa có subscriber, A.Set(3), A.Set(8): source đã ở 8/r2, Broadcast=2.
2. L.Start(A), P.Start(A): mỗi bên I=1, Seen=E=0, hiện 8/r2.
3. A.Set(8): Unchanged.
4. A.Set(9): Applied.

Cuối ca A=9/r3, SetAttempt=4, Commit=Broadcast=3; mỗi subscriber I=1, Seen=E=1, Ignored=0. L Intensity=1100.

Ba lần source đã phát không đồng nghĩa người nghe mới nhận ba callback. Muốn đọc bù lịch sử, tính năng cần mô hình lưu/queue riêng.

## 10. Vòng đời và các nhánh R5–R8

### 10.1. R5: đóng theo quyền sở hữu

Dãy lệnh độc lập:

```text
P.Start(A), L.Start(A)
A.Set(4)             // cả hai E=1
P.Stop
A.Set(5)             // chỉ L tăng E=2
L.Stop
A.ClosePanel()
A.TrySetValue(6)     // Closed, không phát
P.StartListening(A)  // SourceNotReady
```

Cuối ca A còn là object nhưng Value=5/r2, bClosed=true, bReady=false, SetAttempt=3, Commit=Broadcast=2. P có I=1/E=1; L có I=1/E=2; cả hai offline, Start=1, Stop=1. Start thất bại cuối ca không tạo phiên mới.

IsValid có thể true nhưng source không còn khả dụng. Không sửa bClosed về false bằng một đường ngoài hợp đồng.

### 10.2. R6: source biến mất trước

1. P.Start(A), L.Start(A), A.Set(4). Chụp audit A=4/r1, SetAttempt=Commit=Broadcast=1.
2. Destroy Actor A của bàn thử; không gọi getter lên A khi nó không còn dùng được.
3. Gọi ValidateSource trên P và L. Cả hai trả false, đóng gate, bỏ ref, hiển thị offline.
4. Cleanup bỏ qua Unbind nếu OldSource không hợp lệ; ghi UnbindAttempted=false.
5. P.Start(B), B.Set(8); L vẫn offline.

Cuối ca P: nghe B:8/r1, Start=2, Stop=1, I=2, Seen=E=2. L: offline, Start=1, Stop=1, I=1, Seen=E=1. Cả hai Ignored=0; B Commit=Broadcast=1.

Audit A dùng ảnh chụp trước Destroy, không dereference lại để xác nhận số. Không ép GC hay suy bộ nhớ bị thu hồi ngay. Nếu A chỉ ClosePanel mà còn hợp lệ, ValidateSource cũng đóng phiên nhưng có thể thử Unbind; đó là nhánh cleanup khác cần ghi đúng.

### 10.3. R7: nguồn mới sai không cắt nguồn cũ

1. P.Start(A), L.Start(A).
2. P.StartListening(None): InvalidSource.
3. B.ClosePanel; P.StartListening(B): SourceNotReady.
4. A.Set(4).

Cả hai vẫn nghe A:4/r1, Start=1, Stop=0, I=1, Seen=E=1, Ignored=0. A SetAttempt=Commit=Broadcast=1. B đóng nhưng không có lần Set nào.

Đây là chính sách kiểm NewSource trước Detach. Nếu sản phẩm muốn lỗi đổi nguồn luôn làm UI offline, cần hợp đồng/test khác, không thay riêng một graph.

### 10.4. R8: thử ghi ngược trong callback

1. P.Start(A), L.Start(A).
2. Chỉ bật bProbeReentry trên P.
3. Driver gọi A.TrySetValue(4), chụp sau khi lời gọi trả về.

Mong đợi:

```text
Result ngoài cùng = Applied
P.LastProbeResult = Busy, P.ProbeAttemptCount = 1
A: Value=4, Revision=1, SetAttempt=2, Commit=1, Broadcast=1
P: I=1, Seen=1, E=1, Ignored=0
L: I=1, Seen=1, E=1, Ignored=0, Intensity=600
```

P áp payload rồi thử Set(5) khi source còn bPublishing; Busy không tạo commit mới. Kết quả không cần giả định P hay L chạy trước. Không thêm Delay để “chờ guard nhả”: khi đó là lệnh mới, không còn cùng ca kiểm reentrancy.

## 11. Bàn giao, chẩn đoán phá có kiểm soát và tiêu chí dừng

### 11.1. Hồ sơ phải chứa những gì?

Bàn giao Level thử cùng các asset đã liệt kê, ảnh node Target/delegate ở Bind và Unbind, danh sách source/subscriber instance, và một bảng cho mỗi ca.

Một dòng bằng chứng nên có dạng:

```text
Case=R3 Step=4
Emitter=Panel_A SourceId=A Value=5 Revision=2
Subscriber=Plaque_One
Before: BoundSource=Panel_B, I=2, Seen=1, Applied=1, Ignored=0
After:  BoundSource=Panel_B, I=2, Seen=1, Applied=1, Ignored=0
Expected: no callback from A after switch to B
Observed: NOT RUN
```

Đây là mẫu đã điền **kỳ vọng**, không là log engine. Khi chạy thật, bổ sung output có số liệu, không đổi chữ NOT RUN thành PASS bằng suy luận từ mã.

Manifest tham chiếu:

```json
{
  "fixture": "SignalGallery",
  "map": "/Game/SignalGallery/L_SignalGallery",
  "publisherClass": "/Game/SignalGallery/BP_SignalPanel",
  "subscriberClasses": [
    "/Game/SignalGallery/BP_SignalPlaque",
    "/Game/SignalGallery/BP_SignalLamp"
  ],
  "driverClass": "/Game/SignalGallery/BP_SignalGalleryDriver",
  "stateStruct": "/Game/SignalGallery/ST_SignalState",
  "enumAssets": ["/Game/SignalGallery/E_SignalSetResult", "/Game/SignalGallery/E_ListenResult", "/Game/SignalGallery/E_SignalCase"],
  "subscriberInstances": {
    "Plaque_One": {"class": "BP_SignalPlaque", "component": "ValueText", "handler": "HandleChanged on Plaque_One"},
    "Lamp_One": {"class": "BP_SignalLamp", "component": "ValueLight", "handler": "HandleChanged on Lamp_One"}
  },
  "delegateIdentity": "BoundSource instance + OnStateChanged + subscriber object + HandleChanged",
  "sourceInstances": {
    "Panel_A": {"sourceId": "A", "initialValue": 2, "initialRevision": 0},
    "Panel_B": {"sourceId": "B", "initialValue": 7, "initialRevision": 0}
  },
  "expectedR1": {
    "panelA": {"value": 6, "revision": 4, "setAttempts": 6, "commits": 4, "broadcasts": 4},
    "plaque": {"initialApplied": 2, "eventSeen": 3, "eventApplied": 3, "ignored": 0},
    "lamp": {"initialApplied": 1, "eventSeen": 4, "eventApplied": 4, "ignored": 0}
  },
  "expectedR3": {
    "plaqueSource": "Panel_B",
    "plaqueValue": 9,
    "plaqueRevision": 1,
    "lampSource": "Panel_A",
    "lampValue": 5,
    "lampRevision": 2
  },
  "expectedOtherIndependentRuns": {
    "R2": {"panelA": {"value": 8, "revision": 2, "setAttempts": 2, "commits": 2, "broadcasts": 2}, "plaque": {"online": false, "starts": 1, "stops": 1, "initialApplied": 1, "eventSeen": 1, "eventApplied": 1}, "lamp": {"source": "Panel_A", "value": 8, "revision": 2, "initialApplied": 1, "eventSeen": 2, "eventApplied": 2, "intensity": 1000}},
    "R4": {"panelA": {"value": 9, "revision": 3, "setAttempts": 4, "commits": 3, "broadcasts": 3}, "eachSubscriber": {"initialApplied": 1, "eventSeen": 1, "eventApplied": 1}, "lampIntensity": 1100},
    "R5": {"panelA": {"value": 5, "revision": 2, "setAttempts": 3, "commits": 2, "broadcasts": 2, "ready": false, "closed": true}, "plaque": {"online": false, "initialApplied": 1, "eventSeen": 1, "eventApplied": 1}, "lamp": {"online": false, "initialApplied": 1, "eventSeen": 2, "eventApplied": 2}, "lastSetResult": "Closed", "lastStartResult": "SourceNotReady"},
    "R6": {"panelABeforeDestroy": {"value": 4, "revision": 1, "setAttempts": 1, "commits": 1, "broadcasts": 1}, "plaque": {"source": "Panel_B", "value": 8, "revision": 1, "starts": 2, "stops": 1, "initialApplied": 2, "eventSeen": 2, "eventApplied": 2}, "lamp": {"online": false, "starts": 1, "stops": 1, "initialApplied": 1, "eventSeen": 1, "eventApplied": 1}, "invalidSourceCleanup": "No dereference; UnbindAttempted=false"},
    "R7": {"eachSubscriber": {"source": "Panel_A", "value": 4, "revision": 1, "starts": 1, "stops": 0, "initialApplied": 1, "eventSeen": 1, "eventApplied": 1}, "invalidStart": "InvalidSource", "closedStart": "SourceNotReady"},
    "R8": {"outerResult": "Applied", "probeResult": "Busy", "probeAttempts": 1, "panelA": {"value": 4, "revision": 1, "setAttempts": 2, "commits": 1, "broadcasts": 1}, "eachSubscriber": {"initialApplied": 1, "eventSeen": 1, "eventApplied": 1}, "lampIntensity": 600},
    "allRuns": {"plaqueIgnoredEvents": 0, "lampIgnoredEvents": 0}
  },
  "runStatus": {
    "R1": "NOT RUN", "R2": "NOT RUN", "R3": "NOT RUN", "R4": "NOT RUN",
    "R5": "NOT RUN", "R6": "NOT RUN", "R7": "NOT RUN", "R8": "NOT RUN"
  },
  "observed": null,
  "handoffStatus": "NOT RUN",
  "networkTest": "NOT RUN",
  "packagedBuildTest": "NOT RUN"
}
```

Object reference thật được kiểm trong audit của PIE, không được thay bằng chuỗi Panel_A trong logic. Manifest chỉ mô tả các instance dự kiến để người kiểm mở đúng fixture.

### 11.2. Chẩn đoán Unbind All chỉ trên bản sao

Sau khi có mốc đúng, tạo bản sao asset thử. Start P/L với A, thay Unbind riêng trong Stop của P bằng Unbind All, Stop P rồi A.Set(4). Source vẫn commit/Call nhưng L có thể giữ bListening=true và ảnh 2/r0, EventSeen không tăng.

Đây là lỗi xóa đăng ký vượt quyền. AlreadyListening không sửa việc mã khác đã xóa danh sách trái hợp đồng; phải sửa cleanup và tái lập phiên đúng. Không đưa mẹo “Start lại mọi người sau Unbind All” vào bản bàn giao. Giữ bản chẩn đoán được đặt tên riêng hoặc loại khỏi bộ chuẩn.

### 11.3. Các điều kiện chấp nhận

| Mã / Given | When | Then: đầu ra bắt buộc và bằng chứng |
|---|---|---|
| SG-01 — nguồn đã khởi tạo, counter đúng baseline | Gọi một lệnh Applied của R1 | Value/Revision đúng dòng; Commit và Broadcast cùng tăng đúng 1. Chụp audit sau exec, không đếm số listener làm số lần phát |
| SG-02 — R1 vừa áp 4/r1 | Đặt 4 rồi đặt 12 | Lần lượt Unchanged, InvalidValue; Revision/Commit/Broadcast và EventSeen của cả hai không tăng |
| SG-03 — P/L cùng nghe A | R1 đặt 4 rồi đặt 1 | Cả hai nhận cùng snapshot từng bước, E tăng 1 rồi 2, Ignored=0; không yêu cầu thứ tự log P/L |
| SG-04 — P đã Stop, L còn nghe | R1 bước 7 đặt 5 | P vẫn Seen=2/E=2 và offline; L Seen=3/E=3. Đối chứng này phải còn chạy, không chỉ ghi ảnh P tắt |
| SG-05 — cả hai đang nghe A | R2 Start(A) lặp, rồi Stop P hai lần | AlreadyListening không tăng I/Start; Stopped rồi AlreadyStopped chỉ tăng Stop của P một lần. A.Set(8) vẫn đến L, không đến P |
| SG-06 — P đã chuyển sang B, L giữ A | R3 A.Set(5), rồi B.Set(9) | P chỉ nhận một callback B sau chuyển, cuối Seen=E=2/Ignored=0 và B:9/r1; L là A:5/r2. Callback A bị guard bỏ vẫn là FAIL cleanup |
| SG-07 — A đã commit hai lần khi chưa có ai nghe | R4 Start hai subscriber, đặt 8 lặp rồi đặt 9 | Mỗi bên I=1, Seen=E=1 cuối ca; A Broadcast=3. Snapshot không bị tính thành hai sự kiện lịch sử |
| SG-08 — P/L đã Stop và A.ClosePanel | R5 Set(6), P.Start(A) | Closed rồi SourceNotReady; A vẫn 5/r2, SetAttempt=3 nhưng Commit=Broadcast=2; không tạo phiên nghe mới |
| SG-09 — audit A đã chụp trước Destroy | R6 ValidateSource sau khi A không còn dùng được, rồi P nghe B | Không dereference A; cleanup ghi UnbindAttempted=false, đóng/clear phiên cũ. P cuối B:8/r1, L offline; nếu chỉ Close còn hợp lệ phải báo nhánh khác |
| SG-10 — P/L đang nghe A | R7 đổi P sang None rồi B đã Close | InvalidSource, SourceNotReady không làm mất A. Sau A.Set(4), cả hai Start=1/Stop=0, Seen=E=1 |
| SG-11 — chỉ P bật probe | R8 A.Set(4) phát đồng bộ | Ngoài Applied, probe Busy; A Attempt=2/Commit=Broadcast=1. Mỗi bên Seen=E=1, Ignored=0 bất kể thứ tự multicast |
| SG-12 — đúng Level, source/subscriber/component và handler identity | Đối chiếu từng mốc của R1–R8 và thử đóng/mở độc lập | Text và Intensity khớp snapshot được chấp nhận; identity Bind/Unbind khớp audit. Bộ bàn giao đủ graph, result, counter và observed cho đúng ca |

Mỗi tiêu chí chỉ PASS sau thực thi có bằng chứng của đúng baseline, instance và bước; không suy PASS từ manifest expected. Khi chưa chạy, giữ cả runStatus và observed là NOT RUN/null. Nếu ref không đủ, node không compile đúng chữ ký hoặc phiên bản engine khác làm một giả định không còn đúng, đánh dấu BLOCKED, ghi điều kiện thiếu rồi dừng nhánh đó. Nếu số liệu khác kỳ vọng, đánh dấu FAIL và giữ log; không xóa counter để đạt. Chỉ chốt handoff khi SG-01 tới SG-12 đủ bằng chứng; nhánh kiểm source sau Destroy phải dừng trước getter khi nguồn không còn dùng được, không ép GC để làm vừa số liệu.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa và điểm kiểm |
|---|---|---|
| Source đổi nhưng không ai phản ứng | Call không có người nghe hoặc Bind sai Target | Chụp BoundSource identity, bước Start và EventSeen của từng subscriber |
| Có Custom Event đúng tên nhưng không chạy | Event chưa nối vào delegate của Bind; người đọc dễ tưởng publisher không commit dù counter nguồn đã tăng | Tạo event/handler khớp chữ ký và kiểm dây đỏ Event |
| Stop P làm L cũng im | Đã dùng Unbind All cho nguồn dùng chung | Unbind đúng object+handler của P; chạy lại R1 với L đối chứng |
| Đổi sang B mà P vẫn nhận A | Ghi đè BoundSource trước khi chụp và tháo OldSource | Dùng local OldSource, kiểm R3 Seen và Ignored, không chỉ hình cuối |
| Unbind không có hiệu lực | Target đúng nhưng chọn handler khác; callback cũ tiếp tục chạy sau lúc UI được coi là đã dừng | So Self/function của hai Create Event, không chỉ so loại input |
| Bind cùng nguồn lặp làm số initial render tăng | Giao thức Start không có AlreadyListening | Return trước Detach/Bind/snapshot khi phiên cùng nguồn đang hợp lệ |
| Late bind hiện giá trị mặc định đến lần sửa tới | Chỉ Bind, không đọc snapshot; phần nhìn bỏ lỡ trạng thái hiện tại dù nguồn không có lý do phát thêm | ReadState sau Bind rồi Apply bằng đường Initial, chạy R4 |
| InitialApplied bị tính như callback | Gộp đường snapshot và handler; báo cáo phóng đại số sự kiện được nhận, che lỗi late bind | Chỉ tăng EventSeen tại HandleChanged; giữ I/E tách biệt |
| Ảnh cuối đúng nhưng Ignored tăng ở nguồn cũ | Guard che được binding rò rỉ | Sửa cleanup; R3 chỉ đạt khi không có callback A sau đổi nguồn |
| Đèn và text lệch nhau khi đổi thứ tự bind | Listener đọc/ghi trạng thái của listener khác | Mỗi bên dùng payload riêng, không phụ thuộc thứ tự multicast |
| Một callback làm nguồn phát lặp liên tục | Listener sửa lại chính trạng thái đang được thông báo | Bỏ đường ghi ngược hoặc thiết kế lệnh sau riêng; guard Busy chỉ là giới hạn rõ của fixture |
| ClosePanel xong Start vẫn báo thành công | Chỉ dùng IsValid, không kiểm khả dụng nghiệp vụ | TryReadState phải thất bại khi bClosed, giữ đúng result SourceNotReady |
| Actor đã biến mất nhưng còn gọi getter qua ref cũ | Nhầm ref khác None với object dùng được | IsValid trước dereference, đóng gate và clear ref khi nguồn không hợp lệ |
| Ẩn phần nhìn nhưng callback vẫn tăng | Chỉ thay visibility, chưa ngừng nghe | Quyết định “ẩn có nghe hay không”, gọi Stop tại đúng ranh giới sử dụng |
| Khởi tạo lại reset giá trị giữa phiên | BeginPlay/getter hoặc Start tự ghi Value của source | Khởi tạo source một lần, subscriber chỉ đọc; chạy R4 để phát hiện reset |
| Báo mọi listener đã làm xong vì Call đã chạy | Multicast không trả biên nhận cho từng công việc tương lai | Không dùng Dispatcher để chờ async; cần hợp đồng hoàn tất riêng nếu tính năng đòi hỏi |
| Tưởng đổi engine sẽ giữ nguyên menu Assign/Create Event | Ảnh tài liệu và node picker có thể khác phiên bản | Kiểm chữ ký, Target, node thực tế; ghi phiên bản thay vì chọn node cùng tên khác hệ |
| Chọn ca khác ngay trong phiên đang dùng | Counter và revision của ca cũ bị cộng dồn | PIE mới cho từng R, Driver chỉ chạy một ca được chọn |

## 13. Bài thực hành

Mỗi đề có dữ kiện riêng, không dùng trạng thái cuối R1–R8.

### Bài 1: kiểm cleanup bằng đối chứng

X bắt đầu 1/r0; A và B cùng Start X, mỗi người I=1, Seen=0. Dãy lệnh: X.Set(3), A.Stop, X.Set(5), A.Start(X), X.Set(5), X.Set(8). Set là TrySetValue, source chưa đóng.

Tính Value/Revision/Commit/Broadcast cuối; I/Seen/EventApplied của A và B. Bước nào phát hiện A.Stop đã Unbind All sai?

### Bài 2: sửa đổi nguồn sai thứ tự

S đang bind X; NewSource=Y hợp lệ. Graph đổi nguồn:

```text
BoundSource = NewSource
Unbind(Target=BoundSource, Event=HandleChanged on Self)
Bind(Target=NewSource, Event=HandleChanged on Self)
```

Ref nào bị mất? Vì sao ảnh Y đúng chưa chứng minh cleanup đúng? Viết thứ tự sửa tối thiểu, gồm chỗ đọc snapshot.

### Bài 3: late bind

K đã commit bốn lần, hiện Value=6/r4/Broadcast=4. S.Start(K) áp snapshot đầu một lần. Sau đó K.Set(6), K.Set(2). Không Stop/đổi nguồn.

Tính callback, InitialApplied, EventApplied của S và revision cuối K. Vì sao không cộng thành “S nhận sáu thay đổi”?

### Bài 4: chọn đường giao tiếp

Chọn hợp đồng và dữ liệu trả về cho từng việc:

1. Nút đặt Value=7, cần biết đã áp dụng hay bị từ chối.
2. Ba bảng cần biết Value đã commit.
3. Bảng vừa mở cần trạng thái hiện tại dù nguồn chưa đổi.
4. Caller cần biết tác vụ tải ảnh sau đó thành công/thất bại.

Không chỉ ghi tên node: giải thích bằng thời điểm và kết quả caller cần.

### Bài 5: cùng chữ ký nhưng khác handler

S bind `ApplyNumber` lên X. Người khác tạo `ApplyNumber_Copy` cùng input rồi dùng nó tại Unbind. S sau đó bị ẩn bằng Set Visibility false; X đổi dữ liệu.

Nêu ba danh tính cần kiểm và bằng chứng callback còn chạy. Đề xuất trình tự tạm đóng/mở lại S khi object vẫn sống.

### Bài 6: source-first

X bị Destroy sau khi S nhận 4/r2. S chưa ValidateSource, còn ảnh cũ. Báo cáo nói: “Ảnh đúng nghĩa là nguồn còn sống; Dispatcher tự báo khi nguồn bị hủy; không cần cleanup”.

Sửa ba kết luận đó bằng một dãy kiểm an toàn. Nêu chỗ giữ NOT RUN nếu chưa chạy, không suy lúc garbage collection.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–6</summary>

**1.** Chỉ ba lệnh đổi: 1→3, 3→5, 5→8; lần đặt 5 lặp là Unchanged. X cuối 8/r3, Commit=Broadcast=3. A có I=2, Seen=EventApplied=2 vì bỏ qua sự kiện 5 lúc dừng nhưng bắt kịp bằng snapshot khi mở lại. B có I=1, Seen=EventApplied=3. Sau A.Stop, X.Set(5) phải làm B tăng còn A đứng yên; đó là đối chứng bắt cleanup quá rộng.

**2.** BoundSource của X bị ghi mất trước Unbind, nên thao tác tháo nhắm Y. Guard có thể bỏ callback X, khiến ảnh đúng nhưng Seen/Ignored tăng. Kiểm Y trước; chụp OldSource; đóng gate; Unbind đúng OldSource/Self/HandleChanged; clear phiên; lưu Y; Bind Y; đọc snapshot sau Bind và áp ban đầu. Không dùng Unbind All để che ref cũ đã mất.

**3.** InitialApplied=1; chỉ Set(2) commit sau Start nên Seen=EventApplied=1, K cuối 2/r5/Broadcast=5. Bốn sự kiện trước không được phát lại; snapshot không là callback; Set(6) lặp không là thay đổi.

**4.** (1) Hàm TrySetValue trả result và snapshot phù hợp, vì caller cần kết quả lệnh. (2) OnStateChanged mang Emitter/snapshot đã commit, mỗi listener tự phản ứng. (3) Đọc trạng thái trong Start sau Bind, không sửa nguồn để tạo event giả. (4) Cần hợp đồng tác vụ có mã yêu cầu/kết quả hoàn tất/cách bỏ kết quả cũ; Dispatcher có thể mang thông báo hoàn tất nhưng Call ban đầu không chứng minh tải đã xong.

**5.** Kiểm publisher instance, subscriber object, handler identity. Signature giống không làm hai event thành cùng đăng ký. Xem EventSeen sau ẩn, không chỉ hình. Nếu chính sách tạm đóng là không nghe: Stop với handler gốc, ẩn; mở thì Start ref hợp lệ và nhận snapshot. Không đặt bClosedSelf khi chỉ tạm ẩn, vì cờ đó dành cho kết thúc vòng đời.

**6.** Ảnh chỉ là trạng thái áp gần nhất. Source đã mất không bảo đảm phát snapshot mới; lifecycle cần được host điều phối. Gọi ValidateSource hoặc Stop theo thiết kế; khi ref không dùng được, đóng gate, không gọi qua ref cũ, clear và hiện unavailable. Ghi observed/cleanup/lifecycle là NOT RUN nếu chưa thực thi, không báo PASS hoặc thời điểm bộ nhớ được thu hồi.

</details>

## 14. Câu hỏi tự kiểm tra

1. Call OnStateChanged có tự cập nhật Value không?
2. Hai publisher cùng class có thể bỏ qua việc chọn Target khi Bind không?
3. Vì sao AlreadyListening không sửa được một Unbind All trái hợp đồng?
4. Snapshot đầu khác payload event về mục đích và counter thế nào?
5. Bind theo thứ tự cố định có cho phép listener sau phụ thuộc kết quả listener trước không?
6. IsValid có chứng minh source đã Initialize và chưa ClosePanel không?
7. Unbind có hủy công việc bất đồng bộ handler đã khởi động không?
8. Vì sao test Stop cần listener đối chứng và phải đọc cả EventSeen?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. **Không.** Call phát payload; quyền ghi thuộc TrySetValue. Một thông báo không thay lệnh.
2. **Không.** Binding nhắm instance cụ thể; ref, SourceId và Target cần khớp. R3 kiểm chính sự khác nhau này.
3. **Vì cờ cục bộ không kiểm mọi sửa đổi danh sách bên ngoài.** Sửa mã xóa rộng và Stop/Start để tái lập phiên đúng, không mong AlreadyListening tự chữa.
4. **Snapshot bắt kịp hiện tại; event là lần phát quan sát được.** InitialApplied tách EventSeen, không gọi snapshot là lịch sử đọc bù.
5. **Không.** Multicast không bảo đảm thứ tự đó. Quan hệ hoàn tất bắt buộc cần luồng điều phối riêng.
6. **Không.** Object còn dùng được vẫn có thể bReady=false/bClosed=true. TryReadState kiểm khả dụng nghiệp vụ.
7. **Không.** Unbind giải quyết đường nhận sau; tác vụ đã tạo cần owner/cancel/token riêng. Fixture chính không tạo tác vụ ấy.
8. **Để bắt cleanup rộng hoặc binding sót.** Người còn nghe phải tiếp tục nhận. Guard có thể giữ EventApplied đứng yên nhưng EventSeen tăng từ nguồn cũ, nên hình đúng chưa đủ.

</details>

## 15. Checklist nghiệm thu

- [ ] Tôi chỉ ra được đúng hàm sở hữu Value và Revision, không có đường subscriber tự ghi nguồn.
- [ ] Dispatcher mang snapshot và Emitter rõ ràng, không dùng output “nhờ listener điền” làm kết quả lệnh.
- [ ] Bind và Unbind cùng nhắm đúng publisher instance.
- [ ] Tôi đã so đúng subscriber object và handler identity ở hai delegate, không chỉ so tên gần giống hoặc chữ ký.
- [ ] Start kiểm nguồn mới trước khi làm mất phiên cũ đang tốt.
- [ ] Sau Bind có một lượt đọc snapshot hiện tại, InitialApplied không bị trộn với EventSeen.
- [ ] Start/Stop lặp được kiểm bằng result và counter, không chỉ bằng việc không thấy lỗi.
- [ ] Stop một subscriber vẫn cho đối chứng còn lại nhận event.
- [ ] Sau đổi sang B, callback từ A không còn chạy; guard không được dùng để che binding sót.
- [ ] Tôi đã kiểm Unchanged và dữ liệu ngoài miền không làm BroadcastCount tăng.
- [ ] Handler hiển thị không phụ thuộc thứ tự của listener khác và không có latent trong ca chính.
- [ ] Cleanup đóng gate trước, chỉ gọi Unbind khi source còn dùng được, rồi bỏ ref.
- [ ] EndPlay và tạm ngừng nghe được phân biệt; không chờ đoán garbage collection để cleanup.
- [ ] Mọi bảng đã chạy có actual/result/snapshot đúng instance; phần chưa chạy vẫn NOT RUN.
- [ ] Kết luận không mở rộng sang replication, async completion, streaming hoặc hiệu năng chưa đo.

## Tài liệu tham khảo

Khái niệm dùng UE 5.6; ba API cuối là UE 5.9, cần đối chiếu engine thực tế.

- [Blueprint Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): Chọn quan hệ gọi một-một, capability chung hoặc thông báo cho các bên quan sát.
- [Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): Tạo Dispatcher và khai báo payload đầu vào khớp chữ ký handler.
- [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): Tra danh sách đăng ký, bind lặp và phạm vi Unbind/Unbind All.
- [Creating Dispatcher Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6): Tạo event đúng chữ ký và hiểu Assign là thao tác dựng node trong Editor.
- [Calling Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/calling-event-dispatchers-in-unreal-engine?application_version=5.6): Tạo Call và chọn Target publisher trong Blueprint hoặc Level Blueprint.
- [Multi-cast Delegates](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6): Tra giới hạn giá trị trả về, weak binding và thứ tự thực thi không được xác định.
- [Driving UI Updates with Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/driving-ui-updates-with-events-in-unreal-engine?application_version=5.6): Đối chiếu cập nhật theo sự kiện và khởi tạo phần nhìn sau binding.
- [Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): Tra EndPlay trong các đường rời gameplay và phân biệt với thu hồi bộ nhớ.
- [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): Phân biệt pure/impure, exec rõ ràng và phạm vi truy cập hàm.
- [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): Tổ chức trách nhiệm theo sự kiện và chọn phạm vi tái sử dụng Blueprint.
- [Creating a Scriptable Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-a-scriptable-tool-in-unreal-engine?application_version=5.6): Chỉ tham khảo Create Event chọn hàm theo chữ ký; fixture không cần plugin này.
- [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText): Kiểm Target Text Render Component và kiểu Text của input tại API hiện hành.
- [Set Intensity](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/Light/SetIntensity): Kiểm Target Light Component và input giá trị cường độ tại API hiện hành.
- [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): Kiểm object khác null và không pending kill, không thay kiểm readiness của fixture.
