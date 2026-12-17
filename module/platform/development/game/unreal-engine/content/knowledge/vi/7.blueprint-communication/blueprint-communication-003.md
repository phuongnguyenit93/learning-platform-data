# Thiết kế Blueprint Interface cho các đối tượng có hành vi chung

> **Trọng tâm bài học:** Thiết kế một nghĩa hành vi chung cho các Blueprint khác cấu trúc, rồi xác nhận kết quả trên đúng instance thay vì suy từ việc node đã được gọi. **Nguyên tắc cốt lõi:** Tách khả năng hỗ trợ, readiness, ý định và snapshot sau xử lý; chỉ công nhận outcome đúng hợp đồng, còn reply mặc định hoặc hình thay đổi không tự là bằng chứng thành công.

Một bộ điều khiển triển lãm cần làm nổi bật đèn và bảng theo hai cách khác nhau mà không biết Component riêng. Bài xây `BPI_ExhibitMode` cho hai Blueprint độc lập: chốt nghĩa chung, tách truy vấn/lệnh và kiểm kết quả. “Đã gọi node” không đồng nghĩa “yêu cầu thành công”.

## Mục tiêu học tập

- Viết chữ ký Interface diễn tả một khả năng chung thay vì phơi bày chi tiết của từng lớp.
- Phân biệt Blueprint Interface asset, Blueprint triển khai Interface và instance nhận lời gọi.
- Chọn giữa lời gọi trên object đã biết, tham chiếu Interface và Interface Message theo kiểu dữ liệu đầu vào.
- Thiết kế truy vấn snapshot và lệnh có kết quả rõ, bao gồm không sẵn sàng, sai đích và xung đột revision.
- Dựng hai cách biểu diễn khác nhau nhưng giữ cùng nghĩa của trạng thái `Idle` và `Featured`.
- Kiểm tra object không hợp lệ, object không hỗ trợ và object tuyên bố hỗ trợ nhưng trả lời sai hợp đồng.

## 1. Chọn ý nghĩa chung trước khi tạo Interface

### 1.1. Giống thao tác bên ngoài chưa đủ

Tên `Activate` có thể nghĩa là tăng sáng, hiện dấu hoặc bắt đầu âm thanh. Nhưng caller cần biết: gọi lại có bỏ qua, bắt đầu lại hay bị từ chối? Cùng tên node chưa đủ nếu các implementation trả lời khác nhau.

Trong sản phẩm mẫu, nghĩa chung nhỏ hơn và có thể kiểm tra được:

> Hiện vật nhận một trạng thái mong muốn: bình thường hoặc nổi bật. Nếu chấp nhận thay đổi, mô hình của chính instance đó chuyển sang trạng thái mới và revision tăng một. Gửi lại đúng trạng thái hiện tại bằng revision hiện tại không tạo thay đổi mới.

`Featured` không có nghĩa mọi thiết bị dùng cùng cường độ, cùng vị trí hay cùng âm thanh. Nó có nghĩa hiện vật đang được đánh dấu nổi bật theo cách biểu diễn của mình. Caller chỉ biết trạng thái chung, danh tính, readiness và kết quả yêu cầu.

### 1.2. Hợp đồng không phải thư viện xử lý chung

Blueprint Interface định nghĩa các function và kiểu dữ liệu đi qua ranh giới; phần thực thi nằm ở Blueprint triển khai. Interface asset không phải chỗ thêm biến runtime, cây Component hay graph thuật toán dùng chung. Đây là khác biệt cần nắm trước khi bắt đầu. [Blueprint Interface, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-interface-in-unreal-engine?application_version=5.6)

Hai host của bài tạo trực tiếp từ Actor. Interface chia sẻ contract, không chia sẻ thuật toán; gom implementation vào Component là quyết định khác.

### 1.3. Ba câu hỏi để quyết định có dùng Interface

| Câu hỏi | Câu trả lời của bài | Hệ quả |
|---|---|---|
| Caller cần một khả năng hay cần dữ liệu riêng của lớp? | Cần đặt chế độ nổi bật | Dùng contract về chế độ, không trả PointLight |
| Các đối tượng có thể thực hiện theo nhiều cách hợp lệ? | Có | Mỗi host giữ implementation riêng |
| Caller có cần yêu cầu trực tiếp một đích và đọc kết quả? | Có | Gọi function trên đúng target, không thay bằng broadcast |

Nếu caller chỉ cần sửa cường độ của một đèn cụ thể đã biết kiểu, lời gọi trực tiếp có thể rõ hơn. Nếu nhiều người quan sát chỉ cần nghe “trạng thái đã đổi”, dispatcher có vai trò khác. Lựa chọn giao tiếp nên bám quan hệ và kết quả cần có, không phải dùng Interface cho mọi dây nối. [Blueprint Communication Usage, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6)

## 2. Tách khai báo, triển khai và danh tính nhận lời gọi

### 2.1. Ba đối tượng dễ bị nhập làm một

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Interface asset | `BPI_ExhibitMode` | Định nghĩa chữ ký |
| Blueprint class triển khai | `BP_ModeLantern` | Viết cách xử lý của loại hiện vật |
| Runtime instance | `Lantern_A` trong lượt PIE hiện tại | Giữ mode, revision và Component cụ thể |

Thêm `BPI_ExhibitMode` vào Class Settings của một Blueprint không tự tạo thêm Actor trong Level. Ngược lại, việc có biến kiểu `Actor Object Reference` cũng không làm target hỗ trợ Interface.

Trong bàn thử, hai instance `Lantern_A` và `Plaque_B` không chia sẻ trạng thái chỉ vì cùng hỗ trợ `BPI_ExhibitMode`. Thay `Lantern_A` không được làm revision của `Plaque_B` tăng.

### 2.2. Object, Interface và Message là ba ngữ cảnh gọi

Tài liệu Epic phân biệt lời gọi theo object lớp đã biết, theo Interface reference và dạng Message. Message nhận target rộng hơn; khi target không triển khai Interface, lời gọi có thể không tạo phản hồi mà caller mong đợi. Vì vậy, im lặng không phải kết quả thành công. [Implement Interface in Blueprint, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6)

Trong bài:

- `BP_ModeCaller` nhận `Actor Object Reference` để cố ý thử cả đích hợp lệ lẫn không hỗ trợ.
- Nó kiểm tính hợp lệ của reference.
- Nó kiểm khả năng hỗ trợ `BPI_ExhibitMode`.
- Chỉ sau đó mới gửi node có hậu tố `(Message)` đến target đã chụp cho lần gọi.
- Sau Message, nó vẫn kiểm dữ liệu trả về.

Khi đã có Interface reference đúng kiểu, caller có thể dùng kiểu lời gọi Interface thay vì cố ép mọi thứ về Actor. Tuy nhiên, một biến có kiểu cụ thể hơn không thay cho readiness hay kiểm kết quả nghiệp vụ.

### 2.3. Đối tượng hợp lệ khác với khả năng hợp lệ

`Is Valid` không chứng minh capability, đúng ID hay readiness. Kiểm riêng từng điều rồi đọc receipt. API Is Valid hiện hiển thị 5.9, nên đối chiếu tooltip UE 5.6 khi dựng bài. [Is Valid, Epic API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid)

Tìm node `Does Implement Interface` theo tên do bản cài đặt hiển thị; đầu vào là object instance và Interface cần hỏi, không phải class asset. Phép kiểm được đối chiếu bằng thư viện Kismet chính thức; không cần chạy Python. [SystemLibrary, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/SystemLibrary?application_version=5.6)

## 3. Viết contract thành dữ liệu có nghĩa

### 3.1. Hai function, hai trách nhiệm

Tạo Interface `BPI_ExhibitMode` với đúng hai function:

| Function | Đầu vào | Đầu ra | Trách nhiệm |
|---|---|---|---|
| `ReadExhibitState` | Không | `State: ST_ExhibitState` | Đọc snapshot của một đích |
| `TrySetExhibitMode` | `Request: ST_ModeRequest` | `Receipt: ST_ModeReceipt` | Kiểm yêu cầu rồi đặt trạng thái nếu hợp lệ |

Cả hai có output nên được triển khai bằng function graph. Không thêm Delay vào implementation để cố trả kết quả của tương lai. Bàn thử là giao thức đồng bộ, đơn máy và không có mạng.

`ReadExhibitState` được gọi qua dây exec ở caller để chụp một mốc rõ ràng. Nó không sửa mode, revision hay readiness. Đặt tên `Read` không tự bảo đảm điều này; người viết implementation phải giữ đúng lời hứa.

Function có thể có input, output và biến cục bộ; việc tách pure/impure ảnh hưởng cách graph thực thi. Với bài này, không cố dùng một truy vấn pure nhiều nơi làm bản ghi quá khứ. Chụp output vào biến cục bộ ngay sau lời gọi để các phép kiểm cùng đọc một snapshot. [Functions, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6)

### 3.2. Enum của bài

Tạo `E_ExhibitMode`:

- `Idle`: trạng thái bình thường.
- `Featured`: trạng thái nổi bật.

Tạo `E_ModeOutcome`, để `Unknown` ở đầu danh sách:

| Giá trị | Nghĩa trong contract |
|---|---|
| `Unknown` | Chưa có phản hồi được implementation xác nhận |
| `InvalidRequest` | Request thiếu ID hoặc revision âm |
| `NotReady` | Instance chưa sẵn sàng nhận thay đổi |
| `WrongTarget` | ID được yêu cầu không phải ID của target |
| `Conflict` | Revision caller cung cấp khác revision hiện tại |
| `Applied` | Mode thay đổi và revision tăng một |
| `Unchanged` | Request hợp lệ nhưng mode vốn đã đúng, revision giữ nguyên |

Không cho `Applied` là giá trị mặc định của enum. Một struct chưa được implementation điền không được trông giống thành công.

`Unknown` là sentinel của bài. Implementation vẫn có thể bịa `Applied`; từng host phải có kiểm thử riêng.

### 3.3. Ba struct và giá trị mặc định

Tạo các asset Structure trong `/Game/InterfaceModeLab/Types`. Dữ liệu struct chỉ chứa scalar và enum; không trả reference Component riêng của từng host.

| Struct | Field | Kiểu | Default |
|---|---|---|---|
| `ST_ExhibitState` | `bReplyValid` | Boolean | false |
| `ST_ExhibitState` | `ExhibitId` | Name | None |
| `ST_ExhibitState` | `bReady` | Boolean | false |
| `ST_ExhibitState` | `Mode` | E_ExhibitMode | Idle |
| `ST_ExhibitState` | `Revision` | Integer | 0 |
| `ST_ModeRequest` | `RequestedId` | Name | None |
| `ST_ModeRequest` | `DesiredMode` | E_ExhibitMode | Idle |
| `ST_ModeRequest` | `ExpectedRevision` | Integer | -1 |
| `ST_ModeReceipt` | `bHandled` | Boolean | false |
| `ST_ModeReceipt` | `Outcome` | E_ModeOutcome | Unknown |
| `ST_ModeReceipt` | `EchoRequest` | ST_ModeRequest | default như trên |
| `ST_ModeReceipt` | `State` | ST_ExhibitState | default như trên |

Struct tập hợp các trường có quan hệ, còn Make/Break hoặc Split Struct Pin giúp nối từng phần ở graph. Khi dựng output, điền đủ field có nghĩa thay vì để một số pin mặc định vô tình làm hợp đồng. [Struct Variables, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6)

`Name` dùng làm ID và `Integer` dùng làm revision ở quy mô nhỏ của bài. Nếu hiển thị câu chữ cho người chơi, dùng `Text` theo nhu cầu bản địa hóa; không biến `ExhibitId` thành câu tiếng Việt để làm cả khóa và nhãn. Các kiểu này được mô tả trong [Blueprint Variables, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6).

### 3.4. Bất biến phải ghi ngoài chữ ký

Chữ ký chỉ ràng buộc kiểu. Các dòng sau là luật của fixture:

1. `ReadExhibitState` trả `bReplyValid=true` ở implementation đúng, kể cả khi `bReady=false`.
2. `Revision` luôn không âm trong một phiên đã khởi tạo của bài.
3. `Applied` làm revision tăng đúng một so với trước lệnh.
4. `Unchanged` và mọi từ chối không làm mode hoặc revision đổi.
5. `EchoRequest` chép đúng ba trường đầu vào, không tự sửa ID hay revision để hợp thức hóa caller.
6. Snapshot trong receipt thuộc trạng thái sau lần xử lý ấy, không phải dữ liệu đoán của caller.
7. Cùng trạng thái mong muốn không có nghĩa cùng request luôn trả cùng outcome: revision cũ vẫn gây `Conflict`.
8. Không có cấu trúc nào ở đây là cơ chế bảo mật, xử lý mạng hoặc lưu lâu dài.

## 4. Sản phẩm mẫu: dựng InterfaceModeLab

### 4.1. Phạm vi và asset

Dùng dự án Blueprint thử nghiệm hoặc bản sao không chứa nội dung quan trọng. Không cài plugin, không tải asset bên ngoài. Bài không cần âm thanh hay chuyển động vật lý.

Tạo folder và asset sau:

```text
/Game/InterfaceModeLab/
  Types/E_ExhibitMode
  Types/E_ModeOutcome
  Types/ST_ExhibitState
  Types/ST_ModeRequest
  Types/ST_ModeReceipt
  Interfaces/BPI_ExhibitMode
  Actors/BP_ModeLantern
  Actors/BP_ModePlaque
  Actors/BP_UnsupportedBox
  Actors/BP_ClaimOnly
  Actors/BP_ModeCaller
  Actors/BP_ModeDriver
  Maps/L_InterfaceModeLab
```

Tạo `L_InterfaceModeLab` có mặt sàn và ánh sáng nền đủ quan sát. Đặt:

| Instance | Class | Location cm | Vai trò |
|---|---|---|---|
| `Lantern_A` | BP_ModeLantern | (0, 0, 0) | Hiện vật L01 |
| `Plaque_B` | BP_ModePlaque | (300, 0, 0) | Hiện vật P01 và đối chứng |
| `Box_U` | BP_UnsupportedBox | (600, 0, 0) | Actor hợp lệ, không hỗ trợ |
| `Claim_F` | BP_ClaimOnly | (900, 0, 0) | Khai báo hỗ trợ nhưng trả default |
| `Caller_C` | BP_ModeCaller | (0, -200, 0) | Caller generic |
| `Driver_D` | BP_ModeDriver | (0, -400, 0) | Chọn ca thử và giữ reference chính xác |

Đặt nhãn để nhìn được Outliner. Vị trí không tham gia luật; không dùng trace hay khoảng cách trong fixture.

### 4.2. Dữ liệu runtime riêng của hai host

Trong cả hai host, tạo cùng các biến nội bộ:

| Biến | Kiểu | Mốc ban đầu |
|---|---|---|
| `ExhibitId` | Name | L01 cho A, P01 cho B |
| `Mode` | E_ExhibitMode | Idle |
| `Revision` | Integer | 0 |
| `bReady` | Boolean | false |
| `bInitialized` | Boolean | false |
| `AppliedCount` | Integer | 0 |
| `UnchangedCount` | Integer | 0 |
| `RejectedCount` | Integer | 0 |

Các counter chỉ là chẩn đoán. Chúng không nằm trong snapshot contract vì caller không cần biết cách host đếm nội bộ. Driver được đọc chúng bằng helper chẩn đoán của đúng class trong fixture.

Không bật `Instance Editable` cho `Revision` và counter. `ExhibitId` có thể editable để cấu hình hai đích, nhưng driver phải kiểm đúng L01/P01 trước khi bắt đầu. Không sửa ID trong khi đang chạy một ca.

Tạo helper `InitializeFixture` ở mỗi host. Đây là function chuẩn bị có kiểu class cụ thể để Driver dùng, không thêm nó vào `BPI_ExhibitMode`:

```text
InitializeFixture -> bSuccess
  if bInitialized:
      return bReady
  if ExhibitId is None:
      return false
  if required local Components are not valid:
      return false
  Mode = Idle
  Revision = 0
  ApplyViewFromMode()
  bInitialized = true
  bReady = true
  return true
```

Không có thứ tự BeginPlay toàn cục nào được giả định. `Driver_D` gọi chuẩn bị từ một đường rõ ràng trước ca chính. Các host không tự nhận yêu cầu của người chơi trong lúc này.

Các counter bắt đầu từ default 0 của instance mới; `InitializeFixture` không đặt lại chúng. Điều này giữ được dấu từ chối nếu một command tới trước readiness, như R5. Một lần gọi khởi tạo lại sau khi thành công cũng không reset tiến độ. Để chạy ca độc lập, dừng PIE rồi bắt đầu phiên mới. Không dùng helper reset tùy tiện giữa các bước của cùng ca.

### 4.3. Thêm Interface và triển khai thật

Mở từng Blueprint host, vào Class Settings và thêm `BPI_ExhibitMode` trong danh sách Implemented Interfaces. Compile rồi mở các function Interface để viết implementation. Tài liệu triển khai chính thức minh họa đường vào này; vị trí hiển thị có thể khác nhẹ theo phiên bản Editor. [Implement Interface in Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6)

Không tạo một function thường trùng tên rồi coi nó là implementation. Mở đúng entry thuộc Interface. Sau khi thay chữ ký, Compile và đọc lại pin ở cả implementation lẫn caller; xử lý các pin cũ trước khi tiếp tục.

Với `BP_UnsupportedBox`, cố ý không thêm Interface. Với `BP_ClaimOnly`, thêm Interface nhưng triển khai hai function chỉ trả struct default. Đây là đối chứng âm có chủ ý, không phải mẫu để dùng trong sản phẩm thật.

## 5. Hai implementation khác hình thức, cùng contract

### 5.1. BP_ModeLantern

Tạo cây Component:

```text
SceneRoot
  BodyMesh        -> Cube, không mô phỏng vật lý
  ExhibitLight    -> PointLight, Mobility = Movable
```

`BodyMesh` chỉ giúp nhận diện hiện vật. Đặt `ExhibitLight` ở relative location (0, 0, 120), chọn phạm vi chiếu nhỏ đủ nhìn trên sàn. Ghi cấu hình light đã dùng trong ảnh baseline, giữ nó không đổi giữa ca.

Helper `ApplyViewFromMode`:

```text
if Mode == Featured:
    ExhibitLight.SetIntensity(800)
else:
    ExhibitLight.SetIntensity(120)
```

Các số 120 và 800 là dữ liệu của fixture, không phải chuẩn chiếu sáng. Giữ Intensity Units và các tùy chọn light cố định khi so. Kiểm bằng thuộc tính cường độ trên đúng Component; độ sáng cảm nhận còn phụ thuộc cảnh, exposure và cấu hình render.

Epic mô tả khả năng đổi cường độ của PointLight tùy Mobility; bài chọn Movable để tránh trộn nội dung tĩnh với thay đổi runtime. [Point Lights, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6) Node `Set Intensity` có Target là Light Component; trang API hiện hiển thị 5.9, nên đọc tooltip bản cài đặt khi dựng UE 5.6. [Set Intensity, Epic API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/Light/SetIntensity)

### 5.2. BP_ModePlaque

Tạo cây khác:

```text
SceneRoot
  BoardMesh       -> Cube, Scale (2, 0.2, 1)
  MarkerPivot     -> SceneComponent, relative (0, 0, 0)
    MarkerMesh    -> Cube, nhỏ, không collision, không physics
```

Helper `ApplyViewFromMode` chỉ đặt `MarkerPivot`, không dịch Actor:

```text
if Mode == Featured:
    MarkerPivot.SetRelativeLocationAndRotation(
        Location=(0,0,40), Rotation=(0,0,0),
        Sweep=false, Teleport=false)
else:
    MarkerPivot.SetRelativeLocationAndRotation(
        Location=(0,0,0), Rotation=(0,0,0),
        Sweep=false, Teleport=false)
```

Scale root và các anchor bằng 1; không parent hai Actor vào nhau. Đơn vị location ở bài là centimet. Mốc Z=0 và Z=40 thuộc relative space của `MarkerPivot`, không phải world Z của Actor.

Trang node `Set Relative Location And Rotation` xác định Target là Scene Component và đầu vào tương đối với parent. Bài không dùng nó để kiểm collision hay physics. Trang API hiện ở 5.9, các pin phải được đối chiếu trong phiên bản đang chạy. [Set Relative Location And Rotation, Epic API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeLocationAndRotation)

### 5.3. Vì sao không đưa Component vào Interface?

`GetLightComponent` khiến bảng phải giả làm đèn; `MoveMarkerZ` khiến đèn phải hiểu đơn vị cm không liên quan. `TrySetExhibitMode` chỉ yêu cầu nghĩa chung, host tự ánh xạ. Caller không sửa Component riêng.

## 6. Read và TrySet phải tạo phản hồi ở mọi nhánh

### 6.1. ReadExhibitState

Ở từng host, triển khai:

```text
ReadExhibitState:
  State = Make ST_ExhibitState
      bReplyValid = true
      ExhibitId = local ExhibitId
      bReady = local bReady
      Mode = local Mode
      Revision = local Revision
  return State
```

Không tăng counter, không gọi `InitializeFixture` và không sửa light trong function đọc. Chạy query hai lần liên tiếp phải cho cùng dữ liệu nếu không có lệnh hoặc thao tác quản trị xen vào.

Khi `bReady=false`, snapshot vẫn có thể là phản hồi hợp lệ. `bReplyValid` trả lời “implementation đã điền dữ liệu theo contract”, còn `bReady` trả lời “đích có nhận thay đổi được chưa”. Không gộp hai Boolean này.

### 6.2. Chuẩn bị receipt cục bộ

Ở `TrySetExhibitMode`, tạo biến cục bộ `LocalReceipt`. Ngay entry:

1. Chép `Request` vào một local để dùng nhất quán trong lần gọi.
2. Make receipt với `bHandled=true`, `EchoRequest=Request`.
3. Gọi helper nội bộ `BuildState` hoặc dùng cùng Make struct như Read.
4. Điền snapshot của trạng thái hiện tại trước khi xét nhánh.
5. Mỗi nhánh kết thúc phải đặt `Outcome` rõ ràng.

### 6.3. Thứ tự kiểm tra và cập nhật

Dùng cùng thứ tự ở cả hai host:

```text
TrySetExhibitMode(Request):
  if Request.RequestedId is None or Request.ExpectedRevision < 0:
      RejectedCount += 1
      return Receipt(InvalidRequest, current state)

  if not bReady:
      RejectedCount += 1
      return Receipt(NotReady, current state)

  if Request.RequestedId != ExhibitId:
      RejectedCount += 1
      return Receipt(WrongTarget, current state)

  if Request.ExpectedRevision != Revision:
      RejectedCount += 1
      return Receipt(Conflict, current state)

  if Request.DesiredMode == Mode:
      UnchangedCount += 1
      return Receipt(Unchanged, current state)

  Mode = Request.DesiredMode
  Revision += 1
  AppliedCount += 1
  ApplyViewFromMode()
  return Receipt(Applied, newly built current state)
```

`Receipt(...)` là ký pháp recipe, không phải node engine. Dùng Make `ST_ModeReceipt` với handled/outcome/echo và snapshot mới. Helper đóng gói không tự tăng revision hoặc quyết định thành công.

### 6.4. Không lẫn mô hình với bằng chứng render

`Applied` trong fixture xác nhận đường cập nhật model đã chạy đúng và helper biểu diễn được gọi sau commit. Nó không chứng minh một frame đã được render, một ảnh đã được chụp hoặc mọi thiết bị đều thấy rõ.

Các Component bắt buộc được kiểm ở khởi tạo; fixture không thay/xóa chúng giữa command. Nếu mở rộng cho tình huống representation có thể mất trong runtime, phải bổ sung contract lỗi và chính sách khôi phục. Không trả `Rejected` sau khi đã commit rồi giả vờ model chưa đổi.

Bài không gọi mã ngoài hoặc phát dispatcher trong `TrySet`. Nếu thêm notification có thể gọi ngược vào lệnh, hãy thiết kế reentrancy riêng trước khi công bố; không để notification vô tình thành đường cập nhật thứ hai.

### 6.5. Luồng quyết định

```mermaid
flowchart TD
    A["Chụp Target và Request"] --> B{"Reference dùng được?"}
    B -- "Không" --> C["InvalidTarget, không gửi"]
    B -- "Có" --> D{"Hỗ trợ BPI_ExhibitMode?"}
    D -- "Không" --> E["Unsupported, không gửi"]
    D -- "Có" --> F["TrySetExhibitMode Message"]
    F --> G{"Receipt đúng schema?"}
    G -- "Không" --> H["InvalidReply, không công nhận"]
    G -- "Có" --> I{"Outcome"}
    I --> J["InvalidRequest / NotReady / WrongTarget / Conflict"]
    I --> K["Unchanged, giữ revision"]
    I --> L["Applied, kiểm state mới"]
    J --> M["Lưu kết quả lần gọi"]
    K --> M
    L --> M
    M --> N["Đọc lại và đối chiếu model cùng representation"]
```

## 7. Caller generic: không cast, nhưng không tin mù

### 7.1. Hai function của caller

Trong `BP_ModeCaller` tạo:

- `ReadTarget(Target: Actor Object Reference)`, trả `bReadOk`, `ReadRoute` và `State`.
- `SendMode(Target: Actor Object Reference, Request: ST_ModeRequest)`, trả `CallRoute` và `Receipt`.

`ReadRoute` có thể là enum riêng: `InvalidTarget`, `Unsupported`, `InvalidReply`, `ReadOk`.

`CallRoute` có thể là enum riêng: `InvalidTarget`, `Unsupported`, `InvalidInput`, `InvalidReply`, `ReceiverRejected`, `Applied`, `Unchanged`. Outcome chi tiết của receiver vẫn nằm trong Receipt. Không dùng một String tùy ý lúc thì ghi lỗi engine, lúc thì ghi trạng thái nghiệp vụ.

Caller giữ counter chẩn đoán:

| Counter | Tăng khi nào |
|---|---|
| `AttemptCount` | Mỗi entry SendMode |
| `ForwardedCount` | Ngay trước Message thực sự được gửi |
| `AppliedReplyCount` | Receipt hợp lệ có outcome Applied |
| `UnchangedReplyCount` | Receipt hợp lệ có outcome Unchanged |
| `RejectedReplyCount` | Receipt hợp lệ thuộc nhánh receiver từ chối |
| `InvalidReplyCount` | Schema/echo/quan hệ outcome không hợp lệ |
| `InvalidTargetCount` | Target không dùng được |
| `UnsupportedCount` | Object dùng được nhưng không hỗ trợ |

### 7.2. Chụp target, phân loại trước khi gửi

Recipe `SendMode`:

```text
Entry:
  AttemptCount += 1
  LocalTarget = Target
  LocalRequest = Request
  LocalReceipt = default ST_ModeReceipt

  if not IsValid(LocalTarget):
      InvalidTargetCount += 1
      return InvalidTarget, LocalReceipt

  if not DoesImplementInterface(LocalTarget, BPI_ExhibitMode):
      UnsupportedCount += 1
      return Unsupported, LocalReceipt

  if LocalRequest.RequestedId is None or LocalRequest.ExpectedRevision < 0:
      return InvalidInput, LocalReceipt

  ForwardedCount += 1
  LocalReceipt = TrySetExhibitMode (Message)
      Target = LocalTarget
      Request = LocalRequest

  if not ValidateReceipt(LocalRequest, LocalReceipt):
      InvalidReplyCount += 1
      return InvalidReply, LocalReceipt

  classify Outcome
  update exactly one reply counter
  return route, LocalReceipt
```

`InvalidInput` do caller chặn trước Message, nên không tăng `RejectedReplyCount` của receiver. Có thể thêm counter riêng cho nó; không bắt buộc ở các ca chính. Receiver vẫn có nhánh `InvalidRequest` để bảo vệ contract trước caller khác không dùng helper này.

Tạo helper `GetFixtureDiagnostics` trên từng host, chỉ để Driver đọc bReady, Mode, Revision, ba counter và một Real `ViewValue`. Ở Lantern, ViewValue đọc intensity của ExhibitLight; ở Plaque, nó đọc Relative Location Z của MarkerPivot. Helper không ghi trạng thái. Driver giữ reference đúng class để gọi dụng cụ này, nhưng không truyền helper hoặc output riêng của view vào chữ ký Interface.

Không dùng Get All Actors of Class rồi lấy phần tử 0. Bài đã cho reference cụ thể. Thêm tìm kiếm tùy ý sẽ làm điều đang kiểm là chất lượng contract bị phụ thuộc vào thứ tự danh sách.

### 7.3. Kiểm receipt theo schema và outcome

`ValidateReceipt` là function local của caller, không phải một phép xác minh sự thật tuyệt đối. Nó trả false nếu:

- `bHandled=false`.
- `State.bReplyValid=false`.
- `State.ExhibitId=None` hoặc `State.Revision<0`.
- `EchoRequest` không khớp cả ba trường request đầu vào.
- `Outcome=Unknown`.
- Quan hệ outcome không khớp các điều kiện dưới đây.

| Outcome | Điều kiện nhất quán caller kiểm thêm |
|---|---|
| Applied | Ready; ID đúng requested; mode bằng desired; revision bằng expected + 1 |
| Unchanged | Ready; ID đúng; mode bằng desired; revision bằng expected |
| Conflict | Ready; ID đúng; revision khác expected |
| WrongTarget | Ready; ID khác requested |
| NotReady | State.bReady=false |
| InvalidRequest | Đầu vào thực sự có ID None hoặc expected âm |

Các ca dùng revision nhỏ nên không chạm giới hạn số nguyên. Nếu mở rộng thành hệ thống chạy lâu, phải định nghĩa tràn revision, phiên và danh tính qua restart; không tự dựa vào `Integer` như khóa toàn cục vô hạn.

Một host sai có thể trả schema khớp nhưng không cập nhật state. Vì vậy, sau `Applied`, Driver còn gọi Read và kiểm representation. Caller không thể phát hiện mọi lỗi implementation chỉ bằng một struct.

### 7.4. Query không đồng nghĩa cấp quyền tương lai

`ReadTarget` kiểm valid/capability, gửi Read Message, chụp output rồi kiểm `bReplyValid`, ID và revision. Nó không yêu cầu `bReady=true` để công nhận một snapshot hợp lệ.

Caller lấy `ExpectedRevision` từ snapshot ở một mốc. Nếu một lệnh khác chạy trước command, revision có thể đã đổi. Đây là tình huống bình thường cần được receiver trả `Conflict`, không phải lý do caller tự sửa revision trong receipt.

## 8. Chạy các ca độc lập và đọc kết quả

### 8.1. Driver chỉ là dụng cụ thử, không phải Interface thứ ba

`BP_ModeDriver` có các reference editable được gán rõ: A, B, U, F và C. Chỉ Driver biết lớp cụ thể của các host để gọi `InitializeFixture` và đọc counter chẩn đoán. `BP_ModeCaller` không biết chúng.

Tạo enum `CaseSelector` R1–R6. Trong BeginPlay của Driver:

1. Kiểm từng reference đúng instance, các ID đúng cấu hình.
2. Khởi tạo Caller counter về 0.
3. Theo case, gọi `InitializeFixture` của A/B; riêng R5 cố ý trì hoãn A.
4. Gọi sequence đồng bộ của đúng case, không lồng Delay.
5. Ghi các output vào biến local hoặc array báo cáo theo thứ tự.
6. Sau command, gửi query qua Caller rồi đối chiếu model và view.
7. Không tự sửa kết quả nếu gặp FAIL; dừng để điều tra.

Dừng PIE và mở lượt mới khi đổi case. Chỉ các bước bên trong một case mới nối tiếp nhau.

Mọi số sau đây là kết quả suy luận từ graph đã mô tả, không phải log hay ảnh được thu trong một phiên Unreal đã chạy. Người học phải điền `observed` bằng dữ liệu thật khi thực hành.

### 8.2. R1: lệnh tuyệt đối và revision trên Lantern_A

Baseline: A sẵn sàng, `Idle/0`, intensity 120; B `Idle/0`, MarkerPivot Z=0.

| Bước | Target/request | Outcome dự kiến | A sau bước | Intensity A |
|---|---|---|---|---:|
| 1 | A, L01, Featured, expected 0 | Applied | Featured/1 | 800 |
| 2 | A, L01, Featured, expected 1 | Unchanged | Featured/1 | 800 |
| 3 | A, L01, Idle, expected 0 | Conflict | Featured/1 | 800 |
| 4 | A, L01, Idle, expected 1 | Applied | Idle/2 | 120 |

Final receiver A: `AppliedCount=2`, `UnchangedCount=1`, `RejectedCount=1`. Receiver B giữ cả ba counter bằng 0.

Final caller: Attempts=4, Forwarded=4, AppliedReply=2, UnchangedReply=1, RejectedReply=1, InvalidReply=0, Unsupported=0, InvalidTarget=0.

Đây không phải “bấm hai lần chỉ chạy một lần” theo nghĩa tổng quát. Bước 2 có revision hiện tại nên là Unchanged; bước 3 có revision cũ nên bị từ chối. Caller không được gộp hai outcome ấy thành cùng một mã “không có gì xảy ra”.

### 8.3. R2: cùng caller, implementation của Plaque_B

Baseline mới. A và B đều Idle/0, các counter về 0.

| Bước | Target/request | Outcome | B sau bước | MarkerPivot relative Z |
|---|---|---|---|---:|
| 1 | B, P01, Featured, expected 0 | Applied | Featured/1 | 40 |
| 2 | B, P01, Idle, expected 1 | Applied | Idle/2 | 0 |
| 3 | B, P01, Idle, expected 2 | Unchanged | Idle/2 | 0 |

Final caller: Attempts=3, Forwarded=3, AppliedReply=2, UnchangedReply=1, RejectedReply=0.

A vẫn Idle/0 và intensity 120. Caller dùng cùng `SendMode`, không thêm Branch “nếu là bảng thì dịch marker”. Nếu còn chuỗi Cast To các host trong Caller, bài chưa đạt mục tiêu thiết kế.

### 8.4. R3: ba loại không thành công khác nhau

Baseline mới; dùng request có ID `X01`, desired Featured, expected 0.

| Bước | Target | Điều caller quan sát | Forwarded tăng? | CallRoute |
|---|---|---|---|---|
| 1 | None | Reference không dùng được | Không | InvalidTarget |
| 2 | Box_U | Valid nhưng không có Interface | Không | Unsupported |
| 3 | Claim_F | Có Interface nhưng trả struct default | Có | InvalidReply |

Final caller: Attempts=3, Forwarded=1, InvalidTarget=1, Unsupported=1, InvalidReply=1, AppliedReply=0, UnchangedReply=0, RejectedReply=0.

`Claim_F` không phải receiver từ chối hợp lệ: nó chưa đưa ra một outcome có nghĩa. Đừng ép default thành `NotReady` để bỏ qua lỗi implementation.

Sau ca, A và B vẫn Idle/0. Có thể gọi query riêng tới Claim_F để thấy `bReplyValid=false`; query này không tính vào ba Attempt của bảng trên.

### 8.5. R4: snapshot cũ và quyết định đọc lại

Baseline mới. Caller đọc A và lưu local `S0=Idle/0`.

1. Gửi L01/Featured/0: Applied, A thành Featured/1.
2. Cố dùng `S0.Revision` để gửi L01/Idle/0: Conflict, A vẫn Featured/1.
3. Gửi query mới, lưu `S1=Featured/1`.
4. Quyết định vẫn muốn Idle, gửi L01/Idle/1: Applied, A thành Idle/2.

Có ba command, hai query: Attempts=3, Forwarded=3, AppliedReply=2, RejectedReply=1, UnchangedReply=0. Đây là mô phỏng xen giữa đồng bộ, không phải kiểm concurrency hay mạng.

### 8.6. R5: snapshot hợp lệ nhưng chưa sẵn sàng

Baseline mới nhưng chỉ Initialize B. A có config L01, Mode Idle, Revision 0 và Ready=false.

1. Read A: snapshot có `bReplyValid=true`, `bReady=false`.
2. Gửi L01/Featured/0: NotReady, A vẫn Idle/0.
3. Driver gọi `InitializeFixture` A; kiểm trả true.
4. Read A: Idle/0 và Ready=true.
5. Gửi lại L01/Featured/0: Applied, A thành Featured/1.

Final A: AppliedCount=1, RejectedCount=1. Caller: Attempts=2, Forwarded=2, AppliedReply=1, RejectedReply=1. B không đổi.

Không dùng một Delay tùy ý để “chắc BeginPlay đã xong”. Fixture có dấu sẵn sàng cụ thể; khi thực hành, nếu khởi tạo thất bại, ghi BLOCKED và giữ lỗi thay vì cưỡng bức Ready=true.

### 8.7. R6: target reference và requested ID phải cùng nghĩa

Baseline mới, A L01 và B P01 cùng Idle/0.

| Bước | Target/request | Outcome | A | B |
|---|---|---|---|---|
| 1 | A, P01, Featured, 0 | WrongTarget | Idle/0 | Idle/0 |
| 2 | B, P01, Featured, 0 | Applied | Idle/0 | Featured/1 |
| 3 | A, L01, Featured, 0 | Applied | Featured/1 | Featured/1 |

Final caller: Attempts=3, Forwarded=3, AppliedReply=2, RejectedReply=1. A rejected1/applied1, B applied1. A intensity 800, B marker Z=40.

Bước 1 giải thích vì sao receipt có cả `EchoRequest` và actual `State.ExhibitId`. Echo vẫn là P01, state là L01. Caller phải chấp nhận đây là WrongTarget có nghĩa, không thay ID trong request để giấu lỗi gán reference.

## 9. Từ contract tới sản phẩm có thể bàn giao

### 9.1. Bộ bằng chứng tối thiểu

Tạo báo cáo trong vùng bài thực hành của chính bạn gồm:

- Phiên bản engine và nền tảng Editor.
- Đường dẫn Interface, enum, struct và hai class triển khai.
- Instance ID/nhãn Outliner và reference gán trên Driver.
- Chữ ký hai function cùng default của struct.
- Bảng từng command: request, outcome, echoed request, snapshot sau.
- Readback độc lập sau command.
- Giá trị Component biểu diễn đúng target, không chỉ một ảnh tổng.
- Counter của receiver đích và receiver đối chứng.
- Những ca chưa chạy ghi NOT RUN, không điền PASS bằng suy luận.

Ví dụ báo cáo dự kiến cho R1:

```json
{
  "fixture": "InterfaceModeLab",
  "case": "R1",
  "caller": "Caller_C",
  "target": "Lantern_A",
  "expectedId": "L01",
  "expectedFinal": {"mode":"Idle","revision":2,"intensity":120,"receiverApplied":2,"receiverUnchanged":1,"receiverRejected":1,"callerAttempts":4,"callerForwarded":4},
  "control": {"instance":"Plaque_B","mode":"Idle","revision":0,"markerRelativeZCm":0},
  "artifacts": {
    "map": "/Game/InterfaceModeLab/Maps/L_InterfaceModeLab",
    "interface": "/Game/InterfaceModeLab/Interfaces/BPI_ExhibitMode",
    "enums": ["/Game/InterfaceModeLab/Types/E_ExhibitMode","/Game/InterfaceModeLab/Types/E_ModeOutcome"],
    "structs": ["/Game/InterfaceModeLab/Types/ST_ExhibitState","/Game/InterfaceModeLab/Types/ST_ModeRequest","/Game/InterfaceModeLab/Types/ST_ModeReceipt"],
    "hostClasses": ["/Game/InterfaceModeLab/Actors/BP_ModeLantern","/Game/InterfaceModeLab/Actors/BP_ModePlaque"],
    "callerClass": "/Game/InterfaceModeLab/Actors/BP_ModeCaller",
    "driverClass": "/Game/InterfaceModeLab/Actors/BP_ModeDriver",
    "negativeClasses": ["/Game/InterfaceModeLab/Actors/BP_UnsupportedBox","/Game/InterfaceModeLab/Actors/BP_ClaimOnly"]
  },
  "expectedIndependentRuns": {
    "R2": {"target":"Plaque_B","mode":"Idle","revision":2,"markerRelativeZCm":0,"receiverApplied":2,"receiverUnchanged":1,"receiverRejected":0,"callerAttempts":3,"callerForwarded":3,"callerAppliedReply":2,"callerUnchangedReply":1,"callerRejectedReply":0,"control":"Lantern_A Idle/0, intensity 120, receiver counters 0"},
    "R3": {"routes":["InvalidTarget","Unsupported","InvalidReply"],"callerAttempts":3,"callerForwarded":1,"callerInvalidTarget":1,"callerUnsupported":1,"callerInvalidReply":1,"callerAppliedReply":0,"callerUnchangedReply":0,"callerRejectedReply":0,"controls":"Lantern_A and Plaque_B remain Idle/0"},
    "R4": {"target":"Lantern_A","mode":"Idle","revision":2,"intensity":120,"commandOutcomes":["Applied","Conflict","Applied"],"callerAttempts":3,"callerForwarded":3,"callerAppliedReply":2,"callerUnchangedReply":0,"callerRejectedReply":1,"receiverApplied":2,"receiverUnchanged":0,"receiverRejected":1},
    "R5": {"target":"Lantern_A","mode":"Featured","revision":1,"intensity":800,"commandOutcomes":["NotReady","Applied"],"receiverApplied":1,"receiverUnchanged":0,"receiverRejected":1,"callerAttempts":2,"callerForwarded":2,"callerAppliedReply":1,"callerRejectedReply":1,"control":"Plaque_B unchanged"},
    "R6": {"commandOutcomes":["WrongTarget","Applied","Applied"],"callerAttempts":3,"callerForwarded":3,"callerAppliedReply":2,"callerRejectedReply":1,"A":{"id":"L01","mode":"Featured","revision":1,"intensity":800,"receiverApplied":1,"receiverRejected":1},"B":{"id":"P01","mode":"Featured","revision":1,"markerRelativeZCm":40,"receiverApplied":1,"receiverRejected":0}}
  },
  "runStatus": {"R1":"NOT RUN","R2":"NOT RUN","R3":"NOT RUN","R4":"NOT RUN","R5":"NOT RUN","R6":"NOT RUN"},
  "observed": null,
  "observedIndependentRuns": null,
  "executionStatus": "NOT RUN",
  "handoffStatus": "NOT RUN"
}
```

Đây là báo cáo tham chiếu. Chỉ đổi NOT RUN sau khi thu bằng chứng thực tế.

### 9.2. Điều kiện chấp nhận

| Mã | Given — đầu vào và mốc | When — thao tác trong đúng lượt | Then — bằng chứng cần đối chiếu |
|---|---|---|---|
| IM-01 | Hai host trong manifest và Caller_C đã được gán đúng | Mở chữ ký, implementation và graph Caller | Cùng BPI và schema; Caller không có cast hay nhánh theo class host |
| IM-02 | Một instance đã chốt ID/readiness/mode/revision | Gọi Read hai lần, không command xen giữa | Hai snapshot khớp đúng ID; state, view và counter receiver không đổi |
| IM-03 | R1 từ baseline mới, A Idle/0 | Gửi bốn command theo 8.2 | Outcome Applied/Unchanged/Conflict/Applied; final A Idle/2, intensity 120, counter 2/1/1; B giữ baseline |
| IM-04 | R2 từ baseline mới, B Idle/0 | Gửi ba command theo 8.3 qua cùng SendMode | Final B Idle/2, marker relative Z=0; receiver 2/1/0, caller Attempts=3/Forwarded=3; A không đổi |
| IM-05 | R3 với request X01/Featured/0 | Lần lượt gửi None, Box_U và Claim_F | Ba route tách biệt; Attempts=3, Forwarded=1, InvalidTarget=1, Unsupported=1, InvalidReply=1; không có reply Applied |
| IM-06 | R4 có S0=Idle/0 được giữ riêng | Applied rồi gửi expected cũ, sau đó query và quyết định gửi lại | Conflict không sửa Featured/1; chỉ command từ S1 mới đưa A về Idle/2; query không tính thành SendMode Attempt |
| IM-07 | R5 chỉ B được khởi tạo, A còn Ready=false | Read A, command, Initialize A rồi Read và command lại | Read trước vẫn hợp lệ; NotReady không đổi Idle/0, cuối Featured/1; rejected ban đầu còn 1, không bị init xóa |
| IM-08 | R6 A có L01, B có P01 | Gửi P01 tới ref A trước hai command đúng đích | WrongTarget giữ echo P01 và actual ID L01; bước đầu không sửa host nào, cuối A/B đều Featured/1 |
| IM-09 | Một target và một đối chứng tách instance | Chạy R1, R2 hoặc bước đầu R6 từ baseline riêng | Đúng host nhận lệnh có trace; model và Component của đối chứng giữ mốc được yêu cầu, không chỉ đúng class name |
| IM-10 | Request và LocalReceipt của mỗi entry đã chụp riêng | Đi qua từng nhánh trả kết quả và validator | Echo giữ đủ ba field; snapshot và relation outcome/revision đúng 7.3, không tái dùng receipt trước |
| IM-11 | Model/readback và Component biểu diễn được định danh | Đối chiếu sau Applied và khi cố ý dùng Claim_F | Kiểm đúng intensity hoặc relative Z; InvalidReply hay view lệch phải còn dấu lỗi, không được sửa receipt để báo PASS |
| IM-12 | Mỗi ca có phiên riêng và dữ liệu expected như manifest | Ghi observed thực tế, reference và dấu vết từng bước | PASS chỉ khi mọi bằng chứng của ca khớp; FAIL khi sai; BLOCKED khi chưa đủ điều kiện; ca chưa chạy giữ NOT RUN |

Nếu bất kỳ invariant về revision hoặc state sai, dừng mở rộng host mới. Nếu output không hợp lệ, điều tra implementation hoặc dây gọi trước, không chuyển sang caller cast để “làm chạy được” mà bỏ contract. Thiếu reference, khởi tạo thất bại hoặc chưa chốt đúng pin của bản Editor là BLOCKED, không phải lý do sửa Ready/receipt bằng tay. Bộ JSON là expected suy luận, không phải kết quả chạy: chỉ chuyển handoff sang PASS sau khi IM-01–IM-12 có observed tương ứng; FAIL/BLOCKED phải giữ nguyên bằng chứng và nguyên nhân.

### 9.3. Bốn quyết định thiết kế cần bảo vệ

1. **Mode tuyệt đối thay vì Toggle:** caller có thể nói rõ kết quả muốn có. Yêu cầu lặp với state hiện tại không làm đèn đảo ngoài ý muốn.
2. **Snapshot scalar thay vì Component reference:** caller không phải biết loại view và không có thêm đường sửa representation riêng.
3. **Revision kỳ vọng thay vì nhận mọi lệnh:** bài có cách quan sát stale read. Nó vẫn chưa phải một giao thức giao dịch mạng.
4. **Hai chức năng Read/TrySet:** việc hỏi trạng thái không tự khởi tạo hay thay đổi state; người đọc graph nhìn được đâu là quyền ghi.

## 10. Mở rộng contract mà không mở rộng nhầm lời hứa

### 10.1. Thử mở rộng mà không sửa caller

Tạo `BP_ModeRibbon` trực tiếp từ Actor, ID R01. Idle đặt một mesh không collision ở yaw 0; Featured đặt yaw 25. Cùng Read/TrySet, cùng luật revision, cùng helper khởi tạo. Gửi Featured/0, Featured/1, Idle/1: dự kiến Applied, Unchanged, Applied; final Idle/2.

Chứng minh Caller graph không thêm cast, receipt không đổi schema và host cũ vẫn qua hồi quy. Không đổi Featured thành “bắt đầu quay liên tục” rồi giữ receipt như thể đã đặt xong trạng thái. Đọc cả mode/revision/yaw, không chỉ nhìn ảnh.

### 10.2. Nếu công việc thực sự bất đồng bộ

Giả sử Featured phải tải nội dung rồi mới xuất hiện. Không cho `TrySetExhibitMode` trả Applied ngay chỉ vì đã bắt đầu tải, nếu contract cũ nói state đã chuyển xong.

Các lựa chọn cần thiết kế riêng:

- Chỉ cho phép command khi nội dung đã sẵn sàng; nếu chưa, trả NotReady.
- Hoặc tạo giao thức mới có receipt Accepted/Pending, operation ID và một kênh báo hoàn tất/tra cứu.
- Định nghĩa rõ khi target bị đóng, thay phiên hoặc kết quả đến muộn.
- Không thêm Delay vào function trả output để giả tạo kết quả đồng bộ.

Dispatcher có thể báo sự kiện cho nhiều người quan sát, nhưng notification không tự là output hoàn tất của lần gọi trước. Ai đăng ký, ai tháo và payload nhận diện operation nào cần được ghi rõ. [Event Dispatchers, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6)

Nhánh bất đồng bộ chưa triển khai; không suy ra bảo đảm tải asset hoặc mạng từ ca đồng bộ.

### 10.3. Nếu cần sửa chữ ký

Ghi contract cũ, lý do đổi, caller/implementation bị ảnh hưởng và default tương thích trước khi sửa. Compile rồi đọc lại pin ở mỗi phía; chạy lại các nhánh từ chối, Unchanged, Applied và đối chứng. Không thêm `bSuccess` cạnh `Outcome` nếu không định nghĩa quan hệ giữa chúng: hai nguồn “sự thật” lệch nhau sẽ khiến caller chọn dữ liệu thuận tiện.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa và bằng chứng |
|---|---|---|
| Caller gọi node nhưng không có state đổi | Target không hỗ trợ; Message không tạo hành vi mong muốn | Kiểm valid rồi capability, ghi Unsupported thay vì Applied |
| Capability true nhưng receipt Unknown | Implementation chưa được viết hoặc trả default; nếu coi là NotReady sẽ che lỗi triển khai như một lần chờ hợp lệ | Mở đúng function Interface, điền mọi nhánh và chạy Claim_F đối chứng |
| Query làm revision tăng | Đường đọc vô tình đi qua lệnh/khởi tạo; lần quan sát có thể làm snapshot caller vừa lấy bị cũ | Tách BuildState khỏi TrySet; đọc hai lần và so cả counter |
| Mọi host trả cùng intensity | Caller lôi chi tiết PointLight vào contract; bảng bị buộc giả làm đèn và caller không còn dùng được cho host khác | Đổi đầu vào thành mode có nghĩa; để từng host ánh xạ |
| Target trong log đúng tên class nhưng sai instance | Reference gán nhầm giữa hai bản đặt | Ghi ID/nhãn instance và đối chiếu R6, không dựa vào class name |
| Unchanged vẫn tăng revision | Nhánh cập nhật chạy trước phép so mode | Kiểm expected revision rồi so mode trước commit; lặp state hiện tại |
| Request cũ ghi đè state mới | Receiver bỏ qua ExpectedRevision | Thêm Conflict trước phép so state; chạy R4 với snapshot cũ |
| Conflict bị coi là InvalidReply | Validator áp quy tắc Applied cho mọi outcome | Kiểm receipt theo từng outcome; Conflict phải giữ revision hiện tại khác expected |
| WrongTarget bị che bằng sửa ID | Receiver/caller tự chuẩn hóa sang ID thực | Echo nguyên request và trả actual state riêng; R6 phải còn dấu sai đích |
| NotReady bị hiểu là object không tồn tại | Gộp validity, capability và readiness | Giữ ba phép kiểm riêng; chạy R5 với A chưa init nhưng ref hợp lệ |
| Counter caller bị mang kết quả lần trước | Dùng property output cũ hoặc nhánh không chạy; một target không hỗ trợ có thể bị báo nhầm thành Applied của lời gọi trước | LocalReceipt về default ở mỗi entry; ghi cả Attempt/Forwarded |
| Applied đúng nhưng view không khớp | Target Component sai, config view lệch hoặc setter không nằm trên đường commit | Đọc model rồi đúng Component; kiểm target pin và giữ vật đối chứng |
| Thêm host mới cần sửa Caller | Caller còn cast hoặc branch theo lớp riêng | Chỉ dùng contract; thử Ribbon với caller graph không đổi |
| Bị treo luồng kết quả sau khi thêm Delay | Trộn công việc tương lai vào function đồng bộ | Giữ NotReady hoặc thiết kế Accepted/operation completion riêng |
| Tuyên bố Interface tự replicate | Nhầm cơ chế gọi local với vận chuyển qua mạng | Ghi phạm vi đơn máy; mạng/authority là thiết kế khác chưa kiểm |
| Schema receipt đúng nhưng state không đúng | Implementation bịa output hoặc snapshot cũ | Readback độc lập và kiểm revision/view; schema chỉ kiểm tính nhất quán hình thức |

Đặt breakpoint ở entry implementation và ngay trước Return, chọn đúng instance trong Debug Object. Watch có ý nghĩa ở mốc node đã thực thi, không phải ảnh chụp một pin chưa chạy. [Blueprint Debugging Example, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6)

## 12. Bài thực hành

### Bài 1. Viết một contract không lộ cách biểu diễn

Một bảo tàng có `BP_QuietLamp` đổi intensity và `BP_SlideCard` dịch thẻ giới thiệu. Caller chỉ cần đưa chúng vào trạng thái `Normal` hoặc `Highlighted`. Đề xuất một query và một command, các input/output tối thiểu để:

- Phân biệt target không hỗ trợ với implementation từ chối.
- Caller không cần nhận Component riêng.
- Một query cũ không ghi đè state đã đổi.
- Lệnh tuyệt đối lặp lại không gây toggle.

Không chép tên asset của fixture để thay cho giải thích semantics. Viết một đoạn ngắn nêu điều outcome thành công xác nhận và điều chưa xác nhận.

### Bài 2. Tính trace từ trạng thái đã cho

Target T07 sẵn sàng, Idle/revision 4. Xử lý tuần tự bằng luật của bài:

1. T07/Featured/4.
2. T07/Featured/5.
3. T07/Idle/4.
4. T08/Idle/5.
5. T07/Idle/5.

Viết outcome, mode và revision sau từng bước. Tính AppliedCount, UnchangedCount và RejectedCount của đúng năm command, không cộng lịch sử trước revision 4.

### Bài 3. Phân loại bốn trường hợp caller

Một caller thực hiện bốn SendMode, request đều có ID A01 và expected 0:

- Target None.
- Một Actor còn tồn tại nhưng không khai báo Interface.
- Một Actor khai báo Interface, trả bHandled=false và Outcome Unknown.
- Một Actor triển khai đúng, Ready=false, trả bHandled=true, echo đúng và snapshot hợp lệ.

Cho CallRoute từng trường hợp, ForwardedCount tổng và số ReceiverRejected. Giải thích vì sao trường hợp thứ ba không được đếm cùng trường hợp cuối.

### Bài 4. Sửa một lỗi contract, không vá triệu chứng

Một implementation làm theo thứ tự:

```text
Mode = DesiredMode
Revision += 1
if ExpectedRevision != Revision:
    return Conflict
return Applied
```

Ban đầu Idle/0; request Featured/0. Chỉ ra cả hai lỗi có thể quan sát. Viết lại thứ tự đúng với nhánh Unchanged và nêu hai ca thử tối thiểu giúp tránh tái phạm.

### Bài 5. Thiết kế host mở rộng

Thêm `BP_MuseumFlag` hỗ trợ cùng contract. Idle dùng relative yaw 0, Featured dùng yaw 30; các Component không physics, không collision, parent scale 1. ID F01.

Đề bài yêu cầu:

- Caller graph không đổi.
- Command Featured/0, Featured/1, Idle/1 có expected trace rõ.
- Có query readback và một Actor đối chứng không bị tác động.
- Nêu ít nhất ba bằng chứng cần thu ngoài ảnh cờ đã xoay.

Không cần thêm âm thanh, input người chơi hay mạng.

### Bài 6. Quyết định ranh giới bất đồng bộ

Một bảng cần tải ảnh trước khi Featured có thể xuất hiện. Hiện chữ ký TrySet vẫn hứa trả snapshot sau cập nhật đồng bộ. Có người đề nghị “gọi tải, trả Applied ngay, xong rồi Delay một giây để hiện ảnh”.

Nêu vì sao đề nghị vi phạm contract. Đưa hai phương án hợp lệ về mặt thiết kế, mô tả outcome hoặc operation identity cần có, và ghi rõ điều phải kiểm khi bảng đóng trước khi tải hoàn tất.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Mở sau khi đã tự giải sáu bài</summary>

**Bài 1.** Một lời giải phù hợp là ReadState trả ID, Ready, Mode, Revision và dấu reply hợp lệ; TrySetMode nhận DesiredMode, RequestedId, ExpectedRevision, trả handled/outcome/echo/snapshot. Caller kiểm object và capability trước gửi. Implementation đúng vẫn có thể từ chối vì chưa ready hoặc revision cũ. Thành công xác nhận state theo contract tại mốc xử lý; nó chưa chứng minh frame render, audio hoàn tất, dữ liệu lưu lâu dài hay mọi máy trong mạng đã đồng bộ. Tên function có thể khác, nhưng phải giữ được các phân biệt này.

**Bài 2.**

| Bước | Outcome | Mode sau | Revision sau |
|---|---|---|---:|
| 1 | Applied | Featured | 5 |
| 2 | Unchanged | Featured | 5 |
| 3 | Conflict | Featured | 5 |
| 4 | WrongTarget | Featured | 5 |
| 5 | Applied | Idle | 6 |

AppliedCount=2, UnchangedCount=1, RejectedCount=2. Bước 3 bị chặn vì snapshot cũ. Bước 4 có expected hiện tại nhưng sai danh tính nên không được sửa. Revision 4 là đầu vào của bài, không có nghĩa bốn command trước đó thuộc các counter đang tính.

**Bài 3.** Lần lượt InvalidTarget, Unsupported, InvalidReply, ReceiverRejected với receipt NotReady. ForwardedCount=2 vì chỉ hai object cuối đi tới Message. ReceiverRejected=1. Object khai báo Interface nhưng trả default không hoàn thành lời hứa phản hồi, nên không có một từ chối hợp lệ để caller hiểu; nếu gộp nó với NotReady, implementation chưa viết sẽ trông như hệ thống chỉ đang chờ.

**Bài 4.** Graph sửa state trước khi xác nhận quyền cập nhật. Nó còn tăng revision rồi so với expected cũ, nên request hợp lệ Featured/0 làm state đổi thành Featured/1 nhưng bị trả Conflict. Sửa theo thứ tự validate request → ready → ID → expected revision hiện tại → nếu mode đã bằng desired thì Unchanged → commit mode/revision → Applied. Hai ca tối thiểu: request hợp lệ Idle/0→Featured/1 phải Applied; request stale Idle/expected0 khi state Featured/1 phải Conflict mà không đổi state. Thêm ca lặp Featured/expected1 phải Unchanged và revision vẫn 1 để kiểm không toggle.

**Bài 5.** Triển khai cùng Read/TrySet trên Flag, view helper đọc mode rồi đặt yaw tuyệt đối 0 hoặc 30. Trace Applied/Featured1/yaw30; Unchanged/Featured1/yaw30; Applied/Idle2/yaw0. Ngoài ảnh, ghi ID F01 và reference target, echo request/outcome từng bước, readback mode/revision, relative yaw của đúng Component và trạng thái đối chứng. Caller không thêm Cast To BP_MuseumFlag. Nếu phải sửa graph theo lớp, thử thách mở rộng chưa đạt.

**Bài 6.** “Applied ngay” hứa state đã hoàn tất trong khi chỉ mới khởi động công việc. Delay một giây không chứng minh ảnh đã tải, còn target có thể đóng hoặc đổi lựa chọn. Phương án nhỏ là trả NotReady cho đến khi tài nguyên sẵn, caller quyết định yêu cầu lại. Phương án lớn là một contract Accepted/Pending với operation ID và kênh query/notification hoàn tất, tách accepted khỏi applied; phải kiểm token/đời lựa chọn còn hiệu lực khi kết quả về. Khi đóng, thu hồi quyền áp dụng trước cleanup; không suy rằng tháo widget hay bỏ reference đã hủy I/O. Việc triển khai cụ thể của hai nhánh này nằm ngoài fixture đồng bộ hiện tại.

</details>

## 14. Câu hỏi tự kiểm tra

1. Interface asset đã định nghĩa hai function có cung cấp sẵn biến Mode cho mọi instance không?
2. Vì sao Is Valid trả true chưa đủ để gửi và công nhận một yêu cầu?
3. Khác biệt giữa Message và lời gọi qua Interface reference nằm ở đâu trong lựa chọn target của caller?
4. Tại sao Read có bReplyValid=true và bReady=false vẫn là phản hồi hợp lệ?
5. Vì sao request cùng DesiredMode có lúc Unchanged, có lúc Conflict?
6. Khi outcome WrongTarget, EchoRequest.RequestedId có được đổi sang actual State.ExhibitId không?
7. Một receipt có schema hợp lệ có bảo đảm implementation đã đổi đúng Component không?
8. Nếu một Interface implementation bắt đầu công việc bất đồng bộ, output đồng bộ của function hiện tại nên được hiểu thế nào?

<details>
<summary>Đáp án tự kiểm tra 1–8</summary>

1. Không. Interface định nghĩa chữ ký; từng implementation giữ state của từng instance. Nếu hai host dùng chung một biến ngoài ý muốn, đó là thiết kế khác cần kiểm, không phải hành vi Interface cung cấp.
2. Reference còn dùng được chưa chứng minh capability, đúng đích, readiness hay revision. Bài kiểm các trục ấy riêng và còn xác minh receipt/readback.
3. Message chấp nhận reference object rộng, nên caller cần nhánh không hỗ trợ rõ. Interface reference biểu diễn một contract cụ thể hơn; cả hai vẫn cần đúng instance và kết quả hợp lệ. Không biến sự khác nhau về kiểu gọi thành đo hiệu năng chưa thực hiện.
4. Implementation đã trả snapshot có nghĩa về trạng thái chưa sẵn sàng. Gộp hai cờ sẽ làm caller không phân biệt “chưa viết phản hồi” với “đích có phản hồi nhưng chưa nhận lệnh”.
5. Chỉ khi revision kỳ vọng khớp hiện tại mới xét mode đã đúng. Snapshot cũ bị Conflict trước, dù desired tình cờ đang bằng state; điều đó giữ cho quyết định caller không được xác nhận bằng mốc sai.
6. Không. Echo phải giữ nguyên ý định đã gửi; actual ID thuộc state của target. Hai dữ kiện khác nhau chính là bằng chứng gán sai đích.
7. Không. Schema chỉ giúp phát hiện một số mâu thuẫn. Cần readback và đối chiếu representation ở đúng Component, cùng đối chứng, để kiểm implementation có giữ lời hứa không.
8. Nó chỉ có thể xác nhận điều đã được định nghĩa tại thời điểm trả về, chẳng hạn chấp nhận yêu cầu. Không gọi là hoàn tất nếu việc đó còn chờ; phải có giao thức pending/completion phù hợp hoặc giữ NotReady.

</details>

## 15. Checklist nghiệm thu contract

- [ ] Viết được một câu mô tả nghĩa chung mà mọi host thực sự giữ được.
- [ ] Caller chỉ cần mode/ID/revision, không cần Component riêng của đèn hay bảng.
- [ ] Interface asset chỉ khai báo chữ ký; từng host có implementation rõ.
- [ ] Đã kiểm class khai báo Interface khác với instance target được gán.
- [ ] Query không làm mode, readiness, revision hoặc counter receiver đổi.
- [ ] Struct default không thể bị hiểu là Applied.
- [ ] Từng nhánh trả receipt có echo và snapshot đúng mốc.
- [ ] ExpectedRevision được kiểm trước commit và trước nhánh Unchanged.
- [ ] Không có đường caller tự ghi Mode hoặc tự tăng revision của host.
- [ ] Validity, capability, readiness và outcome được phân biệt.
- [ ] R1–R6 có expected riêng, không cộng dồn các phiên độc lập.
- [ ] Đã kiểm target đối chứng cùng model và Component biểu diễn.
- [ ] Host mới có thể triển khai mà không thêm cast theo lớp vào caller.
- [ ] Phần bất đồng bộ, mạng và lưu lâu dài được ghi là chưa triển khai, không suy từ ca đơn máy.
- [ ] Bằng chứng thực tế và kết quả suy luận được giữ tách biệt trước bàn giao.

Contract tốt làm rõ quyền yêu cầu và bằng chứng phải trả. Nó không tự chọn đúng đích hay biến im lặng thành thành công; từng implementation vẫn phải qua kiểm tra độc lập.

## Tài liệu tham khảo

- [Blueprint Interface, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-interface-in-unreal-engine?application_version=5.6): chữ ký và giới hạn asset.
- [Implement Interface in Blueprint, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6): implementation và Object/Interface/Message.
- [Blueprint Communication Usage, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): quan hệ giao tiếp.
- [Functions, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): input/output và pure/impure.
- [Struct Variables, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6): đóng gói snapshot.
- [Blueprint Debugging Example, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): instance, breakpoint và Watch.
- [Blueprint Best Practices, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): phạm vi và tính dùng lại.

Các nguồn API về validity, Interface capability, PointLight, setter Transform và dispatcher đã liên kết ngay tại phần sử dụng. Trang API hiện hành có ghi rõ khác biệt phiên bản; dùng tooltip của bản cài đặt để đối chiếu pin trước khi thực hành.
