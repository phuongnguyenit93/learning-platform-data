# Xây cơ chế chọn vật thể trước camera với khoảng cách và điều kiện tương tác

> **Trọng tâm:** một nhãn đang hiện trên màn hình chưa chắc được phép chọn. Trong phòng trưng bày ảo tĩnh, mỗi lần người dùng bấm chọn cần lấy kết quả truy vấn mới, xác nhận đúng bề mặt nhãn, kiểm tra khoảng cách trong cảnh và gọi `CanInspect`. Chỉ sau đó mới đưa nội dung vào bảng đọc. Khi không đạt điều kiện, bảng phải trở về trạng thái rõ ràng, không giữ nội dung của lần chọn cũ.

> **Nguyên tắc cốt lõi:** Truy vấn chỉ tạo dữ kiện về bề mặt trong cảnh ảo; controller mới quyết định có được công bố nội dung hay không. Dữ kiện mới phải đi qua đủ các cổng kiểm tra, còn mọi nhánh từ chối phải dọn snapshot cũ trước khi hiển thị lý do.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt kết quả va chạm dưới con trỏ với quyết định cho phép đọc một hiện vật.
2. Định nghĩa một giới hạn khoảng cách nhất quán từ góc nhìn trong Unreal Engine đến điểm chạm trên nhãn.
3. Xây luồng Blueprint chọn nhãn, kiểm tra `CanInspect` và cập nhật bảng thông tin mà không giữ tham chiếu Actor trong widget.
4. Xử lý nhãn ngoài phạm vi, bề mặt trang trí, nhãn đã tắt và lựa chọn không còn hợp lệ.
5. Lập bằng chứng kiểm thử riêng cho phép tính, cấu hình collision, luồng nhập và giao diện.

## 1. Bối cảnh và giới hạn bài thực hành

Bài thuộc chương **Va chạm và truy vấn** của module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Phần thực hành chọn Blueprint để việc dựng Actor, Component, PlayerController và UMG được nhìn thấy đầy đủ. Không cần thêm thư viện C++ cho tình huống nhỏ này.

**Sản phẩm cuối:** một phòng trưng bày ảo có hai nhãn định danh, một bảng đọc dễ nhìn và một khối trang trí dùng kiểm tra che khuất. Camera trong trò chơi đứng yên. Người dùng tự bấm lên nhãn trên màn hình; hệ thống không tự chuyển lựa chọn khi con trỏ di chuyển.

**Phạm vi cố ý giữ nhỏ:**

- Một người dùng, một local PlayerController, chế độ Standalone; không thiết kế đồng bộ nhiều người dùng.
- Hình học tĩnh, camera phối cảnh cố định, không thay đổi transform của nhãn trong lúc phiên thực hành chạy.
- Chỉ đọc nội dung hiện vật và thay đổi trạng thái menu; không di chuyển, thu thập hay thay đổi hiện vật.
- Danh sách nhãn được khai báo trước trong cảnh. Nhãn chưa đăng ký không được chọn dù có cùng lớp Blueprint.
- Bảng thông tin có chữ, nút bấm và placeholder. Đây là một bài tập cải thiện khả năng đọc và thao tác của giao diện, không phải chứng nhận đầy đủ mọi yêu cầu accessibility.

Các bước và bảng kết quả bên dưới là **hướng dẫn dựng và kết quả kỳ vọng**. Tài liệu này không khẳng định đã mở Unreal Editor, chạy PIE, biên dịch Blueprint hay kiểm tra một bản đóng gói thực tế.

## 2. Ba câu hỏi không được nhập thành một

### 2.1. Con trỏ đang chạm bề mặt nào?

Dùng node **Get Hit Result Under Cursor by Channel**, gọi trên PlayerController của phiên hiện tại. Node nhận kênh truy vấn và lựa chọn Trace Complex, trả Boolean cùng Hit Result. Chức năng này được Epic mô tả trong API [GetHitResultUnderCursorByChannel](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/GetHitResultUnde-?application_version=5.5).

Trong bài:

- Trace Channel: `Visibility`.
- Trace Complex: `false`.
- Chỉ sử dụng Hit Result của lần gọi hiện tại.
- Bề mặt được phép bấm là Box Collision riêng của nhãn, không phải mọi mesh thuộc cùng Actor.

`Return Value = true` không có nghĩa là “được đọc hiện vật”. Bề mặt đó có thể là khối trang trí hoặc một nhãn ngoài danh sách. Không gọi hàm mở nội dung trực tiếp từ nhánh truy vấn có hit.

### 2.2. Bề mặt đó có nằm trong phạm vi đọc của cảnh không?

Quy tắc của sản phẩm:

```text
ViewLocation = vị trí góc nhìn hiện tại của PlayerController
P = Impact Point của hit mới
R = MaxInspectRange = 400 uu

DistanceSquared = VectorLengthSquared(P - ViewLocation)
WithinRange = (R > 0) AND (DistanceSquared <= R * R)
```

Trong fixture này quy ước `1 uu = 1 cm`; `400 uu` tương ứng `4 m` trong cảnh. Đây là quy ước thiết kế của bài tập, không phải giới hạn mặc định của node truy vấn.

Lấy ViewLocation bằng **Get Player View Point**, không dùng vị trí gốc của PlayerController hay một Pawn khác. Với người chơi, API này cung cấp vị trí và hướng góc nhìn. Xem [GetPlayerViewPoint](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/GetPlayerViewPoint?application_version=5.5).

`Impact Point` là điểm tiếp xúc; `Hit Actor` là Actor sở hữu component được chạm. Hai dữ kiện này có vai trò khác nhau. Không thay Impact Point bằng Actor Location chỉ vì Actor Location dễ lấy hơn. Xem ý nghĩa các trường trong [FHitResult](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/FHitResult?application_version=5.5).

Ví dụ một bảng lớn có tâm ở xa nhưng mép gần nằm trong phạm vi: chính điểm người dùng bấm quyết định khoảng cách. Nếu muốn quy tắc khác như khoảng cách đến tâm hiện vật, phải đổi đặc tả và ca kiểm thử, không âm thầm đổi phép đo.

### 2.3. Nhãn đó có cho phép hiển thị nội dung không?

`CanInspect` là hàm do dự án tạo, không phải tên một node có sẵn của Unreal. Trong bài, hàm nằm trên `BP_MuseumLabel`, chỉ đọc trạng thái:

```text
CanInspect:
    nếu bInspectionEnabled = false -> Disabled
    nếu ExhibitId = None -> ContentUnavailable
    nếu Title rỗng hoặc Body rỗng -> ContentUnavailable
    còn lại -> Ready
```

Hàm này không tạo widget, không đổi selection và không tự tìm PlayerController. Như vậy có thể kiểm tra nó độc lập với con trỏ.

**Quyết định cuối cùng:**

```text
Accept =
    ContextReady
    AND HitExists
    AND CorrectRegisteredLabel
    AND CorrectHitComponent
    AND WithinRange
    AND CanInspect
```

Thứ tự kiểm tra giúp chọn thông báo lỗi dễ hiểu. Ví dụ trong graph mẫu, nhãn ngoài khoảng cách được báo `OutOfRange` trước khi kiểm tra nội dung. Không dùng nhiều điều kiện truy cập object nối thẳng vào một Boolean AND rồi hy vọng nó bảo vệ tham chiếu chưa hợp lệ; hãy dùng các nhánh thực thi Is Valid và Branch nối tiếp.

## 3. Hợp đồng trạng thái và luồng dữ liệu

Có ba loại dữ liệu cần đặt tên riêng:

| Dữ liệu | Tuổi thọ | Được giữ ở đâu? | Điều không được làm |
|---|---|---|---|
| Hit mới | Một lần bấm | Biến local của EvaluateCursor | Dùng lại hit lần trước khi lần mới không có hit |
| Lựa chọn đã chấp nhận | Từ lần bấm đạt điều kiện đến lúc xóa | PlayerController | Để widget tự thay đổi bằng tên hiện vật |
| Snapshot hiển thị | Đến lần cập nhật UI kế tiếp | Các TextBlock trong widget | Cất Actor reference rồi đọc nó bằng binding mỗi frame |

Dùng đúng hai trạng thái lâu dài của selection:

- `Empty`: `bHasSelection = false`, `SelectedLabel = None`, `SelectedId = None`.
- `Selected`: `bHasSelection = true`, nhãn và ID hợp lệ, điểm đã chọn đã được ghi lại.

`NotReady`, `OutOfRange` hay `Disabled` là **lý do hiển thị**, không phải những Actor được chọn tạm. Một lần bấm bị từ chối luôn xóa lựa chọn trước đó rồi hiện placeholder kèm lý do.

```mermaid
flowchart TD
    A[Người dùng bấm ngoài bảng UI] --> B{Ngữ cảnh sẵn sàng?}
    B -- Không --> C[Xóa selection và hiện NotReady]
    B -- Có --> D[Truy vấn mới dưới con trỏ]
    D --> E{Có blocking hit hợp lệ?}
    E -- Không --> F[Xóa selection và hiện NoSurface]
    E -- Có --> G{Actor có trong registry?}
    G -- Không --> H[Xóa selection và hiện NotRegistered]
    G -- Có --> I{Đúng component nhãn?}
    I -- Không --> J[Xóa selection và hiện WrongSurface]
    I -- Có --> K{Điểm chạm trong phạm vi?}
    K -- Không --> L[Xóa selection và hiện OutOfRange]
    K -- Có --> M{CanInspect cho phép?}
    M -- Không --> N[Xóa selection và hiện lý do từ nhãn]
    M -- Có --> O[Ghi selection và gửi snapshot chữ]
    O --> P[Bảng đọc hiện nội dung nhãn]
    P --> Q{Lựa chọn còn hợp lệ ở lần rà trạng thái?}
    Q -- Có --> P
    Q -- Không --> R[Xóa selection và hiện StaleSelection]
```

Không có cạnh nào từ timer quay lại thao tác chọn mới dưới con trỏ. Rà trạng thái cũ không có nghĩa là tự chọn nhãn khác.

## 4. Sản phẩm mẫu: phòng đọc nhãn MuseumInspectLab

### Hợp đồng đầu-cuối và quyết định thiết kế

**Đầu vào cụ thể:** hai nhãn A/B được đăng ký, góc nhìn tĩnh tại `(0,0,120)`, phạm vi đọc 400 uu, một khối che bật/tắt có kiểm soát và một thao tác click ngoài UI. **Đầu ra hoàn chỉnh cần dựng:** map, bốn Blueprint, một widget, enum lý do và struct đánh giá trong cây asset dưới đây; graph từ mục 4–10 cùng 18 ca nghiệm thu ở mục 11 tạo thành một sản phẩm, không phải những snippet rời.

Luồng bàn giao là: dựng collision/registry → kiểm tra ngữ cảnh khi BeginPlay → tạo một bảng và một timer do controller sở hữu → nhận click mới ngoài bảng → đánh giá tuần tự → commit snapshot hoặc clear → rà hiệu lực lựa chọn cũ → dọn đúng tài nguyên khi EndPlay. Dựng xong graph mới chỉ hoàn tất phần triển khai; phải chạy các ca và lưu bằng chứng riêng trước khi đánh dấu runtime PASS.

| Quyết định | Vì sao chọn trong sản phẩm này? | Đánh đổi và cách kiểm chứng |
|---|---|---|
| Dùng LabelHitBox riêng, mesh chữ không collision | Cho phép quy định rõ vùng được bấm thay vì chấp nhận mọi component của Actor | Người dựng phải căn box với hình nền; đối chiếu đúng component và thử bấm mesh phụ |
| Controller giữ selection, widget chỉ nhận snapshot chữ | Tránh để giao diện tự quyết định điều kiện đọc hoặc dereference Actor đã hết hiệu lực | Phải cập nhật đủ bốn TextBlock ở cả đường thành công lẫn clear; đối chiếu AC-02 → AC-03 |
| Registry khai báo và ID duy nhất | Cảnh nhỏ cần đầu vào có thể kiểm toán; class đúng chưa chứng minh hiện vật thuộc phòng | Không tự thu nhận nhãn mới; dữ liệu trùng hoặc thiếu phải dừng cấu hình thay vì lấy phần tử đầu |
| Click mới dùng query mới, timer chỉ rà selection cũ | Tách ý định đọc của người dùng khỏi tác vụ bảo trì trạng thái | Thêm một audit có vòng đời, nhưng rê chuột không được đổi nội dung; xem AC-09, AC-10 và AC-17 |
| Mọi từ chối xóa lựa chọn trước đó | Không để nội dung A bị hiểu là kết quả của lần bấm vào B hoặc vùng trống | Có thể phải chọn lại sau lỗi; thông báo lý do và placeholder phải giải thích trạng thái Empty |

**Ngoại lệ có đầu ra rõ:** registry lỗi dẫn tới ConfigError và không có ngữ cảnh sẵn sàng; click nhãn B ngoài phạm vi dẫn tới OutOfRange và xóa A đang đọc; hủy nhãn đã chọn dẫn tới StaleSelection trước mọi lần đọc reference tiếp theo. Không tăng phạm vi, tự bỏ vật che hay dựng lại registry âm thầm chỉ để bảng nghiệm thu chuyển xanh.

**Cổng nghiệm thu đầu-cuối:** (1) cấu hình đúng Scene/registry/View Target; (2) query và từng guard trả đúng Reason; (3) snapshot/placeholder và định tuyến input không tạo click cảnh ngoài ý muốn; (4) timer/dispatcher được dọn ở cuối phiên; (5) ghi riêng Expected, Actual và NOT RUN/PASS/FAIL theo từng ca. Thiếu một nhóm bằng chứng không được bù bằng việc “click A đã hiện chữ”.

### Bộ asset cần dựng

Tạo một dự án Blueprint Blank tên `MuseumInspectLab`. Không cần Starter Content nếu sử dụng Shapes sẵn có của engine và material màu đơn giản.

Tất cả tên bắt đầu bằng `BP_`, `WBP_`, `E_` và `S_` sau đây là **asset do người học tạo**, không phải tiện ích có sẵn.

```text
/Game/MuseumInspectLab/
    Maps/L_MuseumInspect
    Blueprints/BP_MuseumGameMode
    Blueprints/BP_MuseumPC
    Blueprints/BP_MuseumScene
    Blueprints/BP_MuseumLabel
    UI/WBP_MuseumInspect
    Types/E_MuseumReason
    Types/S_MuseumEvaluation
```

### 4.1. Enum E_MuseumReason

Tạo các giá trị sau, không ghép thông báo UI vào chính tên enum:

```text
Ready
NotReady
NoSurface
NotRegistered
WrongSurface
OutOfRange
Disabled
ContentUnavailable
StaleSelection
Cleared
ConfigError
```

`Ready` nghĩa là đánh giá thành công. `Cleared` nghĩa là người dùng chủ động bỏ chọn. `ConfigError` dành cho cấu hình cảnh không đáp ứng hợp đồng lúc khởi tạo.

### 4.2. Struct S_MuseumEvaluation

| Field | Kiểu Blueprint | Mặc định | Ghi chú |
|---|---|---|---|
| Accepted | Boolean | false | Chỉ true ở đường thành công |
| Label | BP_MuseumLabel Object Reference | None | Chỉ điền khi Accepted |
| ExhibitId | Name | None | ID từ nhãn, không lấy từ text trên màn hình |
| Point | Vector | 0, 0, 0 | Impact Point đã chấp nhận |
| Distance | Real | 0 | Đơn vị uu, chỉ có ý nghĩa khi Accepted |
| Reason | E_MuseumReason | NotReady | Luôn được trả về rõ ràng |

Struct này phục vụ trao đổi **bên trong controller**. Không truyền cả struct sang widget vì nó chứa Actor reference. Widget chỉ nhận bản sao ID, tiêu đề, nội dung và chuỗi trạng thái.

### 4.3. BP_MuseumLabel

Parent Class: Actor. Cây component:

```text
DefaultSceneRoot
    LabelHitBox      Box Collision
    PlateVisual      Static Mesh
    LabelText        Text Render
```

- `LabelHitBox`: Box Extent `(4, 45, 30)`, Scale `(1,1,1)`.
- `PlateVisual`: một khối hộp mỏng, cùng hình dạng nhìn thấy với vùng nhãn.
- `LabelText`: ví dụ “A: Bản đồ màu”; đặt chữ ở mặt nhãn hướng về camera trong cảnh.
- `PlateVisual` và `LabelText`: No Collision.
- `LabelHitBox`: Collision Enabled = Query Only; mọi response Ignore, riêng Visibility = Block.
- Generate Overlap Events tắt; Simulate Physics tắt.
- Nhãn không bật Auto Receive Input, không dùng Event Actor OnClicked.

Vùng bấm có thể lớn hơn vùng chữ để dễ thao tác nhưng phải nhìn được ranh giới bằng hình nền. Không tạo một box vô hình phủ cả phòng rồi coi đó là cải thiện khả năng sử dụng.

Epic phân biệt Query Only với các chế độ collision dành cho mô phỏng; không cần mô phỏng vật lý để truy vấn vùng nhãn. Tham khảo [Collision Response Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.5).

Các biến Instance Editable:

| Biến | Kiểu | Giá trị mẫu |
|---|---|---|
| ExhibitId | Name | MUSEUM_A |
| Title | Text | Bản đồ màu của phòng trưng bày |
| Body | Text | Các mảng màu giúp phân biệt nhóm hiện vật trong phòng ảo. |
| bInspectionEnabled | Boolean | true |

Tạo function không latent `CanInspect`, output `Allowed: Boolean`, `Reason: E_MuseumReason`:

1. Branch theo `bInspectionEnabled`; false trả `false, Disabled`.
2. So sánh Name `ExhibitId == None`; true trả `false, ContentUnavailable`.
3. Dùng node kiểm tra Text rỗng cho Title và Body; nếu một trường rỗng trả `false, ContentUnavailable`.
4. Trả `true, Ready`.

Không viết nội dung vào Construction Script từ một nguồn khác. LabelText có thể được cập nhật từ Title trong Construction Script để dễ dựng cảnh, nhưng Title và Body vẫn là dữ liệu gốc.

### 4.4. BP_MuseumScene

Parent Class: Actor. Cây component:

```text
DefaultSceneRoot
    MuseumCamera       Camera
    BlockerVisual      Static Mesh
    BlockerQuery       Box Collision
```

- Đặt actor ở world origin; Scale `(1,1,1)`.
- MuseumCamera relative location `(0,0,120)`, rotation `(0,0,0)`, Perspective, Field Of View `90`.
- Không có animation hay Blueprint Tick làm đổi camera.
- Bật camera component đang hoạt động; actor chỉ có một camera component.
- BlockerVisual và BlockerQuery ở `(180,-60,120)`; query extents `(3,20,30)`.
- BlockerVisual No Collision; mặc định Hidden In Game = true.
- BlockerQuery mặc định No Collision. Khi bật riêng cho ca kiểm thử, dùng Query Only và Block Visibility, mọi response khác Ignore.

Scene có biến Instance Editable `RegisteredLabels`: array của `BP_MuseumLabel Object Reference`. Người dựng map điền chính xác hai nhãn A và B. Không xây registry bằng cách tìm tên hiển thị của Actor.

Scene cũng có hàm tiện kiểm thử `SetBlockerEnabled(Enabled)`:

```text
Set Hidden In Game(BlockerVisual, NOT Enabled)
if Enabled:
    Set Collision Enabled(BlockerQuery, Query Only)
else:
    Set Collision Enabled(BlockerQuery, No Collision)
```

Hãy cấu hình response Visibility của BlockerQuery ngay trong Defaults. Đổi chế độ collision khi bật/tắt không thay thế việc cấu hình response.

### 4.5. Fixture L_MuseumInspect

Dựng nền và ánh sáng đơn giản để thấy nhãn. Mọi đồ trang trí không tham gia ca che khuất đều No Collision trên kênh Visibility.

| Actor | World Location | Thiết lập chính |
|---|---|---|
| Scene | 0, 0, 0 | BP_MuseumScene duy nhất |
| Label_A | 300, -100, 120 | ID MUSEUM_A; enabled |
| Label_B | 450, 110, 120 | ID MUSEUM_B; enabled |

Nhãn có mặt mỏng theo trục X, độ rộng theo Y và độ cao theo Z. Quay Text Render để chữ nhìn về phía camera; không quay LabelHitBox chỉ để chữa hướng chữ.

Nội dung B:

```text
Title: Bảng chất liệu mô phỏng
Body: Mẫu bề mặt này minh họa sự khác nhau giữa màu nền và độ nhám
trong một cảnh trưng bày ảo.
```

Điền `Scene.RegisteredLabels = [Label_A, Label_B]`. Ở bố trí ban đầu:

- Phần trung tâm nhãn A có khoảng cách điểm chạm khoảng `312 uu`, nên trong phạm vi `400 uu`.
- Phần trung tâm nhãn B có khoảng cách điểm chạm khoảng `459 uu`, nên ngoài phạm vi.
- Các số này là ước tính hình học để dựng fixture, không phải log đo từ Unreal.
- Khi bấm lệch trên cùng một box, Impact Point và khoảng cách thay đổi. Luôn đọc số thực ở lần bấm đó, không so sánh với “312” như một hằng số bắt buộc.

Bảng UI nên chiếm một phần màn hình không che hai nhãn. Nếu nhãn bị bảng che ở độ phân giải bạn dùng, hãy đổi vị trí bảng hoặc bố trí nhãn rồi ghi lại fixture mới; không giả vờ rằng click xuyên qua bảng là hành vi đúng.


## 5. Bảng đọc WBP_MuseumInspect

Tạo Widget Blueprint có root Canvas Panel. Thiết lập:

- Visibility của chính UserWidget và Canvas: **Not Hit-Testable (Self Only)**.
- Một Border `DetailsPanel` ở cạnh phải: anchor `(1, 0.5)`, alignment `(1, 0.5)`, position `(-24, 0)`, size `(320, 560)`.
- Border và các điều khiển cần nhận chuột dùng Visible.
- Bên trong có Vertical Box, các TextBlock `TxtTitle`, `TxtId`, `TxtBody`, `TxtStatus`, và Button `BtnClear`.
- Nội dung dài đặt trong Scroll Box; bật wrap cho Body.
- Tiêu đề khoảng 28 đơn vị Slate; nội dung khoảng 22; tương phản chữ và nền đủ rõ khi thử thực tế.
- Nút ghi “Bỏ chọn”, có focus style nhìn thấy được. Bật Is Focusable cho UserWidget và Button.
- Thực hành ở viewport từ `1280 × 720` trở lên. Chưa coi bố cục này đã phù hợp mọi màn hình.

Hai kiểu Not Hit-Testable không tương đương: kiểu Self Only vẫn để các phần tử con nhận tương tác; kiểu Self & All Children làm cả nhánh không nhận chuột. Xem [ESlateVisibility](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Components/ESlateVisibility?application_version=5.5).

### 5.1. API hiển thị của widget

Tạo function `ShowDetails(Id: Name, InTitle: Text, InBody: Text, DistanceText: Text)`:

```text
TxtTitle.SetText(InTitle)
TxtId.SetText(Format Text "Mã hiện vật: {Id}")
TxtBody.SetText(InBody)
TxtStatus.SetText(Format Text "Đang đọc. Khoảng cách chọn: {DistanceText} uu")
```

Chỉ dùng DistanceText để hiển thị. Không đọc lại số đã làm tròn từ TextBlock để xét khoảng cách.

Tạo function `ShowPlaceholder(Reason: E_MuseumReason)`:

```text
TxtTitle = "Chưa chọn nhãn"
TxtId = "Mã hiện vật: —"
TxtBody = "Bấm một nhãn hợp lệ trong phòng trưng bày để đọc nội dung."
TxtStatus = thông báo lấy từ Reason theo bảng sau
```

| Reason | TxtStatus |
|---|---|
| NotReady | Phòng trưng bày chưa sẵn sàng. |
| NoSurface | Chưa bấm vào một bề mặt nhãn. |
| NotRegistered | Bề mặt này không thuộc danh sách nhãn của phòng. |
| WrongSurface | Hãy bấm vào vùng nhãn có nền rõ ràng. |
| OutOfRange | Nhãn nằm ngoài phạm vi đọc 400 uu của phiên thực hành. |
| Disabled | Nhãn này đang tạm ngưng cung cấp nội dung. |
| ContentUnavailable | Nội dung của nhãn chưa đầy đủ. |
| StaleSelection | Lựa chọn trước không còn hợp lệ. Hãy chọn lại. |
| Cleared | Đã bỏ chọn. |
| ConfigError | Cấu hình phòng không hợp lệ. Cần kiểm tra fixture. |
| Ready | Chưa có nội dung được chọn. |

Nếu thay MaxInspectRange ở bản mở rộng, truyền giá trị phạm vi hiện tại vào hàm thông báo thay vì giữ chữ “400”. Bản chuẩn của bài cố định `400`, nên chuỗi mẫu này không mâu thuẫn cấu hình.

**Cả bốn TextBlock phải được cập nhật ở mỗi lần hiển thị.** Chỉ thay status nhưng giữ Title/Body cũ là lỗi dữ liệu giao diện, dù dòng thông báo lỗi có đúng.

### 5.2. Tách sự kiện UI khỏi việc chọn trong cảnh

Tạo Event Dispatcher không tham số `OnClearRequested`.

- `BtnClear.OnClicked` gọi dispatcher.
- Override `OnKeyDown`: nếu key là Escape, gọi dispatcher rồi trả `Handled`; key khác trả `Unhandled`.
- Override `OnMouseButtonDown`: trả `Handled` cho thao tác bắt đầu trên nền DetailsPanel và bubble lên widget.
- Không override `OnPreviewMouseButtonDown` để nuốt mọi sự kiện trước Button.
- Không viết bất kỳ `Get Hit Result` nào trong widget.

Vì UserWidget và Canvas không tự nhận hit ở vùng trống, phần viewport ngoài DetailsPanel vẫn dành cho cảnh. Các sự kiện trên nền bảng được chặn ở UI; Button tự xử lý click của nó. Epic ghi nhận `OnMouseButtonDown` là sự kiện có cơ chế bubble; xem [UUserWidget::OnMouseButtonDown](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Blueprint/UUserWidget/OnMouseButtonDown?application_version=5.5).

Đây là cấu hình cần **kiểm thử luồng nhập thực tế**. Không suy từ việc bảng nhìn đúng rằng click trên bảng chắc chắn đã không đi xuống PlayerController. Một ca nghiệm thu riêng sẽ kiểm tra điều đó.

## 6. BP_MuseumPC: nơi giữ quyết định chọn

Parent Class: PlayerController. Trong Class Defaults:

- Show Mouse Cursor = true.
- Enable Click Events = false.
- Enable Mouse Over Events = false.
- Auto Manage Active Camera Target = false.

Bài tự bắt phím chuột và tự gọi một truy vấn, nên không cần thêm một luồng Actor OnClicked song song. Những cờ click/mouse-over của engine không thay thế graph của bài.

### 6.1. Biến của controller

| Biến | Kiểu | Mặc định |
|---|---|---|
| Scene | BP_MuseumScene Object Reference | None |
| InspectWidget | WBP_MuseumInspect Object Reference | None |
| bContextReady | Boolean | false |
| MaxInspectRange | Real | 400 |
| bHasSelection | Boolean | false |
| SelectedLabel | BP_MuseumLabel Object Reference | None |
| SelectedId | Name | None |
| SelectedPoint | Vector | 0, 0, 0 |
| SelectionAuditTimer | Timer Handle | không hợp lệ |
| DebugEvaluationCount | Integer | 0 |

Không đánh dấu các biến selection là Instance Editable. Người dùng tương tác với chức năng chọn, không chỉnh trực tiếp kết quả ở UI.

### 6.2. Khởi tạo bằng BeginPlay

Dùng một chuỗi thực thi duy nhất, không đặt các nhánh khởi tạo vào nhiều Sequence độc lập rồi dựa vào thứ tự ngẫu nhiên.

1. Set `bContextReady = false`; reset các biến selection.
2. Branch `Is Local Controller`. Nếu false, dừng luồng thực hành.
3. `Create Widget`, class `WBP_MuseumInspect`, Owning Player = `Self`; lưu vào InspectWidget.
4. Is Valid InspectWidget; nếu không hợp lệ, ghi một thông báo chẩn đoán và dừng. Không cố Add to Viewport bằng tham chiếu rỗng.
5. `Add to Viewport` bằng đúng widget vừa lưu.
6. Bind `OnClearRequested` vào custom event `HandleClearRequested` của controller.
7. Gọi `ClearSelection(NotReady)`.
8. Set Show Mouse Cursor true.
9. `Set Input Mode Game And UI`: PlayerController Self; Widget to Focus InspectWidget; Mouse Lock Mode Do Not Lock; Hide Cursor During Capture false.
10. `Get All Actors Of Class(BP_MuseumScene)`. Chỉ chấp nhận length bằng 1; nếu khác, `ClearSelection(ConfigError)` rồi dừng.
11. Lưu phần tử duy nhất vào Scene; gọi `ValidateRegistry` ở mục kế tiếp.
12. Nếu registry không hợp lệ hoặc MaxInspectRange không lớn hơn 0: `ClearSelection(ConfigError)`, dừng.
13. `Set View Target with Blend`: PlayerController Self, New View Target Scene, Blend Time 0.
14. Bind dispatcher `Scene.OnScenePolicyChanged` vào `HandleScenePolicyChanged`.
15. Set `bContextReady = true`; gọi `ClearSelection(Cleared)`.
16. Dùng `Set Timer by Event`, Time `0.2`, Looping true, delegate nối vào `AuditSelection`; lưu Return Value vào SelectionAuditTimer.

Tạo dispatcher `OnScenePolicyChanged` không tham số trong BP_MuseumScene. Ở cuối hàm `SetBlockerEnabled`, gọi dispatcher này. Khi thay cấu hình khối che bằng hàm đó, lựa chọn đang mở sẽ bị xóa, thay vì để lại nội dung vốn được chọn trước khi cảnh đổi trạng thái.

Tìm Scene một lần lúc khởi tạo là đủ. Không dùng Get All Actors Of Class ở mỗi frame. Không dùng `Get[0]` trước khi kiểm tra length và coi map luôn luôn đúng.

Epic hướng dẫn cặp `Create Widget` và `Add to Viewport`, đồng thời phân biệt các chế độ nhập UI/game trong [Creating Widgets](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-widgets-in-unreal-engine?application_version=5.5). Trong bài, Game And UI là có chủ ý: vùng menu được UI xử lý trước, vùng cảnh còn lại được controller xử lý.

### 6.3. ValidateRegistry

Tạo function **không pure** `ValidateRegistry`, output `Valid: Boolean`. Function chỉ đọc dữ liệu; bỏ Pure để graph nhiều nhánh có thứ tự kiểm tra rõ ràng.

Biến local:

- `SeenLabels`: array BP_MuseumLabel references, ban đầu rỗng.
- `SeenIds`: array Name, ban đầu rỗng.
- `AllValid`: Boolean, ban đầu true.

Thuật toán:

```text
if Scene không Is Valid:
    return false

if Length(Scene.RegisteredLabels) != 2:
    return false

clear SeenLabels
clear SeenIds
AllValid = true

For Each Loop with Break trong Scene.RegisteredLabels:
    nếu Element không Is Valid:
        AllValid = false
        Break
    nếu SeenLabels Contains Element:
        AllValid = false
        Break
    nếu Element.ExhibitId == None:
        AllValid = false
        Break
    nếu SeenIds Contains Element.ExhibitId:
        AllValid = false
        Break
    Add Element vào SeenLabels
    Add Element.ExhibitId vào SeenIds

Completed:
    return AllValid
```

Nhánh lỗi **đặt AllValid false trước Break**. Chân Completed của For Each Loop with Break cũng chạy khi Break, nên không được nối Completed vào Return true vô điều kiện.

Việc ép đúng hai nhãn là hợp đồng fixture nhỏ. Muốn mở rộng số nhãn, đổi điều kiện length thành quy tắc mới rồi bổ sung test; không đổi trong lúc đang đối chiếu bảng nghiệm thu gốc.

ExhibitId là Name ổn định trong một phiên. Không dùng Actor Label của Editor làm ID. Không cho phép đổi ID hoặc thêm/xóa phần tử registry bằng menu người dùng trong sản phẩm chuẩn này.

### 6.4. ValidateContext

Function không pure `ValidateContext`, outputs `Valid`, `Reason`:

```text
if NOT bContextReady:
    return false, NotReady
if NOT Is Local Controller:
    return false, NotReady
if Scene không Is Valid:
    return false, ConfigError
if Get View Target != Scene:
    return false, NotReady
if NOT (MaxInspectRange > 0):
    return false, ConfigError
if ValidateRegistry trả false:
    return false, ConfigError
return true, Ready
```

Các nhánh sau chỉ chạy khi nhánh trước đã qua. Không dereference Scene trước Is Valid.

Hàm kiểm tra `Get View Target` để phiên dùng đúng góc nhìn của phòng. Bài không có đổi camera khi đang đọc. Nếu một menu khác đổi View Target, controller từ chối thao tác chọn mới; không tự đo theo một Actor bất kỳ để “vẫn hoạt động”.

### 6.5. IsPointWithinRange

Function pure của controller:

Inputs `Point: Vector`, `ViewLocation: Vector`, `Range: Real`; outputs `WithinRange: Boolean`, `DistanceSquared: Real`.

```text
Delta = Point - ViewLocation
DistanceSquared = Vector Length Squared(Delta)
WithinRange = (Range > 0) AND (DistanceSquared <= Range * Range)
```

Đây là phần toán thuần, không đọc Actor, không gọi widget và không truy vấn collision. Có thể kiểm tra riêng bằng các vector cụ thể.

Chỉ lấy căn bậc hai khi cần hiển thị khoảng cách ở đường thành công. Trong fixture nhỏ, lợi ích chính của bình phương khoảng cách là đặc tả dễ kiểm tra, không phải một tuyên bố đã tối ưu được số mili giây.

## 7. EvaluateCursor: một lần bấm, một kết quả mới

Tạo function không pure `EvaluateCursor`, output duy nhất `Evaluation: S_MuseumEvaluation`. Không có node Delay hoặc timer trong function.

Ở đầu function, tạo biến local Result bằng **Make S_MuseumEvaluation** với tất cả field về mặc định. Mỗi nhánh từ chối chỉ đặt Reason rồi Return Result. Không giữ một Result của lần gọi trước ở biến thành viên.

### 7.1. Các nhánh thực thi theo thứ tự

1. Tăng `DebugEvaluationCount` một đơn vị.
2. Gọi ValidateContext; nếu false, đặt Result.Reason bằng Reason trả về, rồi Return.
3. Gọi `Get Hit Result Under Cursor by Channel` trên Self, Visibility, Trace Complex false.
4. Nếu Return Value false, Result.Reason = NoSurface; Return.
5. Break Hit Result từ đúng output vừa nhận.
6. Nếu Blocking Hit false hoặc Initial Overlap true, Result.Reason = NoSurface; Return.
7. Is Valid Hit Actor và Hit Component bằng các nhánh riêng; nếu một giá trị không hợp lệ, trả NoSurface.
8. Cast Hit Actor to BP_MuseumLabel. Cast Failed: trả NotRegistered.
9. Nếu Scene.RegisteredLabels không Contains label vừa cast: trả NotRegistered.
10. Nếu Hit Component không bằng `Label.LabelHitBox`: trả WrongSurface.
11. Gọi `Get Player View Point` trên Self; lấy Location.
12. Gọi IsPointWithinRange với Point = Impact Point của hit mới, ViewLocation vừa lấy, Range = MaxInspectRange.
13. Nếu WithinRange false: trả OutOfRange.
14. Gọi `Label.CanInspect`. Nếu Allowed false: trả Reason từ hàm đó.
15. Chỉ ở đường còn lại, tạo Result với Accepted true, Label là nhãn hiện tại, ExhibitId từ nhãn, Point = Impact Point, Distance = Square Root(DistanceSquared), Reason Ready.
16. Return Result.

`Initial Overlap` là trường Blueprint biểu diễn hit bắt đầu trong vùng chồng lấn ban đầu. Fixture thông thường không có tình huống này; từ chối nó giúp không lấy một điểm tiếp xúc không phù hợp với hợp đồng chọn bề mặt.

**Lưu ý về giới hạn truy vấn và giới hạn đọc:**

Node dưới con trỏ không có pin `MaxInspectRange` của sản phẩm. Nó có thể trả một bề mặt xa hơn 400 uu. Graph nhận hit rồi áp điều kiện khoảng cách riêng. Không khẳng định rằng thêm Branch đã rút ngắn truy vấn của engine.

Không dùng `Hit Distance` làm giá trị thay thế nếu đặc tả yêu cầu khoảng cách từ ViewLocation đến Impact Point: điểm bắt đầu của phép truy vấn nội bộ không nhất thiết là vị trí bạn định nghĩa làm mốc sản phẩm.

### 7.2. Vì sao không tìm tiếp nhãn ở phía sau bề mặt không hợp lệ?

Trong phòng này, một bề mặt Block Visibility đứng trước nhãn là ranh giới đọc. Khi hit là khối trang trí, kết quả là NotRegistered, không tiếp tục tìm nhãn phía sau.

Nếu người dựng scene đặt mọi mesh Ignore Visibility để “bấm được mọi thứ”, họ đã bỏ mất điều kiện che khuất của sản phẩm. Sửa đúng collision của từng nhóm component thay vì thay toàn bộ phản hồi thành Ignore.

## 8. Commit và clear: cập nhật selection cùng giao diện

### 8.1. Sự kiện chuột

Trong Event Graph của BP_MuseumPC, thêm input key **Left Mouse Button**, dùng chân Pressed. Đây là sự kiện phím trực tiếp, không đòi một Input Action asset bổ sung cho bài nhỏ này.

```text
Left Mouse Button Pressed:
    EvaluateCursor -> Evaluation
    Branch Evaluation.Accepted
        false:
            ClearSelection(Evaluation.Reason)
        true:
            CommitSelection(Evaluation)
```

Không xử lý đồng thời chân Released. Không dùng thêm Event Actor OnClicked trên nhãn. Một thao tác chọn không nên chạy hai luồng có thứ tự khó giải thích.

### 8.2. CommitSelection

Function không pure, input `Evaluation: S_MuseumEvaluation`.

1. Nếu Evaluation.Accepted false: gọi ClearSelection bằng Reason và Return.
2. Is Valid Evaluation.Label; nếu không: ClearSelection(StaleSelection), Return.
3. Gọi Evaluation.Label.CanInspect lại ngay trước commit; nếu không cho phép, ClearSelection bằng Reason, Return.
4. Set SelectedLabel, SelectedId, SelectedPoint từ Evaluation; set bHasSelection true.
5. Is Valid InspectWidget; nếu không, reset selection và Return. Không để bHasSelection true trong một phiên không có bảng đọc.
6. Gọi ShowDetails trên widget với ID, Title và Body từ SelectedLabel; định dạng Distance của Evaluation tối đa một chữ số thập phân.

Trong graph chuẩn, EvaluateCursor và CommitSelection chạy liên tiếp, không có latent node hay tác vụ bất đồng bộ chen giữa. Hàm commit chỉ được gọi từ sự kiện click trên. Nó không phải một API công khai để các menu tự tạo struct Accepted true. Nếu sau này thêm một đường chọn bằng danh sách ID, đường đó phải có hàm đánh giá riêng đáp ứng cùng hợp đồng, không giả lập kết quả thành công.

Không cần tạo widget mới ở mỗi lần chọn. Một instance giữ trong controller đủ phục vụ phiên.

### 8.3. ClearSelection

Function không pure, input `Reason: E_MuseumReason`:

```text
bHasSelection = false
SelectedLabel = None
SelectedId = None
SelectedPoint = (0,0,0)

if InspectWidget Is Valid:
    InspectWidget.ShowPlaceholder(Reason)
```

Luôn reset trạng thái trước khi đụng tới widget. Nếu widget không còn tồn tại, selection vẫn phải về Empty.

`HandleClearRequested` gọi `ClearSelection(Cleared)`. Nút “Bỏ chọn” chỉ đóng **phần nội dung đang đọc**; vỏ bảng và hướng dẫn placeholder vẫn hiển thị. Vì vậy người dùng luôn biết cách bắt đầu lại.

`HandleScenePolicyChanged` gọi `ClearSelection(StaleSelection)`. Khi tắt hoặc bật khối che bằng API của scene, không giữ lại lựa chọn cũ.

Các thao tác clear là idempotent: gọi hai lần liên tiếp vẫn ở Empty. Không phát sinh lại một lần chọn, không tự gọi EvaluateCursor và không đổi bInspectionEnabled của nhãn.


## 9. Lựa chọn hết hiệu lực và kết thúc vòng đời

### 9.1. AuditSelection không thực hiện chọn mới

Tạo custom event `AuditSelection` không tham số để nối vào Set Timer by Event. Event chỉ gọi function không pure `AuditStoredSelection`, không có input/output.

Graph của AuditStoredSelection:

```text
if bHasSelection = false:
    return

if SelectedLabel không Is Valid:
    ClearSelection(StaleSelection)
    return

ValidateContext
if Valid = false:
    ClearSelection(StaleSelection)
    return

if Scene.RegisteredLabels không Contains SelectedLabel:
    ClearSelection(StaleSelection)
    return

if SelectedLabel.ExhibitId != SelectedId:
    ClearSelection(StaleSelection)
    return

if SelectedLabel.LabelHitBox không Is Valid:
    ClearSelection(StaleSelection)
    return

if LabelHitBox.GetCollisionEnabled != QueryOnly:
    ClearSelection(StaleSelection)
    return

if LabelHitBox.GetCollisionResponseToChannel(Visibility) != Block:
    ClearSelection(StaleSelection)
    return

SelectedLabel.CanInspect
if Allowed = false:
    ClearSelection(StaleSelection)
    return

Get Player View Point -> ViewLocation
IsPointWithinRange(SelectedPoint, ViewLocation, MaxInspectRange)
if WithinRange = false:
    ClearSelection(StaleSelection)
    return

return
```

Hàm rà trạng thái **không**:

- Gọi Get Hit Result Under Cursor để đổi lựa chọn theo vị trí con trỏ.
- Tạo lại widget.
- Phát thông báo ở mỗi lần timer chạy khi trạng thái vẫn hợp lệ.
- Sửa bInspectionEnabled của nhãn.
- Dùng Get All Actors Of Class để tự thay nhãn bị hủy bằng một Actor khác có tên gần giống.

Vì hợp đồng cảnh tĩnh, SelectedPoint là điểm world-space đã chọn còn có ý nghĩa. Nếu đổi sang nhãn chuyển động, giả định này không còn đủ; phải thiết kế lại cách lưu điểm trên bề mặt và ca kiểm tra. Không chỉ tiếp tục dùng SelectedPoint cũ rồi tuyên bố đã hỗ trợ mọi Actor.

Tần suất `0.2 s` là chu kỳ yêu cầu của timer, **không phải bảo đảm độ trễ tuyệt đối** khi game tạm dừng hoặc frame chậm. Với nội dung chỉ đọc, khoảng chờ ngắn trước khi placeholder thay thế là chấp nhận được trong đặc tả bài. Các thao tác bấm mới vẫn luôn kiểm tra điều kiện hiện tại, không đợi timer.

Epic mô tả Set Timer by Event và Timer Handle dùng để quản lý timer trong [K2_SetTimerDelegate](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_SetTimerDelegate?application_version=5.5). Khi node có tùy chọn Max Once Per Frame, có thể bật để một lần rà trạng thái không cần lặp bù nhiều lần trong cùng frame.

### 9.2. Tại sao giữ thêm bHasSelection?

Nếu Actor đã bị hủy, điều kiện `Is Valid SelectedLabel` có thể false. Nếu graph chỉ bắt đầu bằng:

```text
if IsValid(SelectedLabel):
    kiểm tra tiếp
```

thì không có nhánh nào dọn Title/Body cũ khi tham chiếu mất hiệu lực. `bHasSelection` ghi nhận rằng controller đang chịu trách nhiệm cho một selection đã công bố. Khi cờ này true nhưng Actor không còn hợp lệ, phải clear.

Một Object Reference hợp lệ cũng chưa chứng minh selection còn hợp lệ về nghiệp vụ. Nhãn còn tồn tại nhưng bInspectionEnabled false vẫn cần trở về placeholder.

### 9.3. EndPlay

Trong `BP_MuseumPC.Event EndPlay`:

1. Set bContextReady false.
2. `Clear and Invalidate Timer by Handle` bằng SelectionAuditTimer.
3. Nếu Scene Is Valid, unbind đúng sự kiện `HandleScenePolicyChanged` đã bind vào OnScenePolicyChanged.
4. Nếu InspectWidget Is Valid, unbind đúng HandleClearRequested và Remove from Parent.
5. Set InspectWidget None.
6. Gọi ClearSelection(Cleared); lúc này hàm chỉ reset dữ liệu vì widget không còn hợp lệ.
7. Set Scene None.

Không dùng unbind toàn bộ dispatcher nếu sau này có nhiều đối tượng cùng nghe. Cũng không xóa tất cả widget của viewport để dọn một bảng do controller này tạo.

Khi phiên kết thúc, không cần chuyển chế độ input rồi khởi tạo lại giao diện. Nếu phát triển một màn hình menu độc lập có thể mở/đóng trong cùng phiên, hãy viết cặp Open/Close riêng để lưu và khôi phục chính sách input của màn hình trước đó.

## 10. GameMode và bước tích hợp cuối

Tạo `BP_MuseumGameMode`, parent GameModeBase:

- Player Controller Class = BP_MuseumPC.
- Default Pawn Class = None.
- Không đặt sẵn một Pawn nhận chuột hoặc thay góc nhìn trong map.

Trong World Settings của L_MuseumInspect, GameMode Override = BP_MuseumGameMode. Lưu map. Nếu muốn dùng bản đóng gói, đưa map này vào danh sách map nấu nội dung theo cấu hình dự án; bài chưa coi việc chỉ mở map trong Editor là bằng chứng đóng gói thành công.

Sau khi Play, góc nhìn phải đến từ Scene. Nếu thấy màn hình từ vị trí khác, xử lý GameMode/View Target trước khi chẩn đoán khoảng cách. Đo từ một góc nhìn sai có thể cho phép hoặc từ chối nhãn một cách nhất quán nhưng vẫn sai sản phẩm.

## 11. Ma trận nghiệm thu của sản phẩm

Bảng sau là **Expected**, không phải nhật ký test đã chạy. Mỗi ca bắt đầu bằng một phiên mới hoặc khôi phục fixture đúng như cột Chuẩn bị; không cộng dồn các thay đổi của những ca độc lập.

| Mã | Chuẩn bị và thao tác | Kết quả kỳ vọng |
|---|---|---|
| AC-01 | Fixture gốc, bắt đầu phiên, chưa bấm nhãn | Empty; placeholder; chưa có ID hiện vật |
| AC-02 | Bấm giữa Label_A, khối che đang tắt | Selected MUSEUM_A; đúng Title/Body; khoảng cách dưới 400 uu |
| AC-03 | Sau AC-02, bấm Label_B trong bố trí gốc | Empty; OutOfRange; không còn Title/Body của A |
| AC-04 | Sau AC-02, bấm vùng trống không có blocking surface | Empty; NoSurface; không còn A |
| AC-05 | Bật khối che bằng SetBlockerEnabled(true), bấm phần A bị che | Không chọn A; kết quả không được là Ready |
| AC-06 | Đặt một BP_MuseumLabel mới nhưng không thêm vào registry, bấm nó | Empty; NotRegistered |
| AC-07 | A còn hiển thị nhưng bInspectionEnabled false, bấm A | Empty; Disabled |
| AC-08 | A trong phạm vi, Body rỗng trước phiên, bấm A | Empty; ContentUnavailable |
| AC-09 | Chọn A, sau đó đổi bInspectionEnabled false trong phiên thử | Audit đưa selection về Empty; StaleSelection |
| AC-10 | Chọn A, sau đó hủy chính Actor A trong phiên thử | Không có lỗi đọc reference; audit về Empty, StaleSelection |
| AC-11 | Chọn A rồi bấm Bỏ chọn trong bảng | Empty; Cleared; DebugEvaluationCount không tăng vì click UI |
| AC-12 | Bấm nền của DetailsPanel, không bấm Button | DebugEvaluationCount không tăng; selection không đổi |
| AC-13 | Dùng Tab/Enter trên nút Bỏ chọn và Escape khi bảng có focus | Có thể bỏ chọn; trạng thái focus nhìn rõ; không tạo selection mới |
| AC-14 | Cho hai nhãn cùng ExhibitId trước khi bắt đầu phiên | Context không sẵn sàng; ConfigError; không tự chọn một bản bất kỳ |
| AC-15 | RegisteredLabels có tham chiếu None hoặc lặp cùng Actor | ConfigError; không đọc field trên tham chiếu không hợp lệ |
| AC-16 | Không có Scene hoặc có hai Scene | ConfigError; không dùng ngẫu nhiên phần tử đầu |
| AC-17 | Dừng phiên rồi bắt đầu lại nhiều lần | Mỗi phiên chỉ một bảng và một timer; không còn callback từ phiên trước |
| AC-18 | Thay đổi độ phân giải trong phạm vi thử đã công bố | Chữ đọc được, Button dùng được; mọi khác biệt được ghi lại |

AC-05: bật khối che đã clear lựa chọn cũ qua dispatcher. Với fixture chuẩn, hit vào BlockerQuery thuộc Scene nên thường trả NotRegistered. Nếu bạn bấm phần A không bị che thì có thể chọn A; đó không phải lỗi của phép truy vấn. Ghi lại vị trí bấm để ca có thể lặp lại.

AC-06: registry vẫn giữ hai nhãn gốc. Nhãn thứ ba chỉ được đặt vào cảnh như một đối tượng không đăng ký; không đổi array thành ba phần tử trong chính ca này, vì như vậy bạn đang thử lỗi cấu hình registry khác.

AC-10: sau khi A bị hủy, registry của phiên không còn hoàn chỉnh. Audit phải dọn selection cũ trước khi đọc dữ liệu; những lần bấm mới có thể trả ConfigError vì fixture đã bị thay đổi. Để tiếp tục các ca chuẩn, bắt đầu phiên mới. Không âm thầm tự điền một Actor khác vào chỗ trống.

### 11.1. Ca riêng cho giới hạn chính xác

Dùng IsPointWithinRange với ViewLocation `(0,0,0)`, Range `400`:

| Point | DistanceSquared | Expected WithinRange |
|---|---:|---|
| 399.9, 0, 0 | 159920.01 theo số học thập phân | true |
| 400, 0, 0 | 160000 | true |
| 400.1, 0, 0 | 160080.01 theo số học thập phân | false |
| 0, 240, 320 | 160000 | true |
| 0, 0, 0 | 0 | true |

Số thực trong engine có sai số biểu diễn; không viết test đòi chuỗi in ra có mọi chữ số thập phân giống bảng. Với ca biên chính xác, dùng điểm `(400,0,0)` và quan hệ `<=` như đặc tả. Không thêm epsilon tùy tiện để chữa một ca bấm trên bề mặt chưa đo.

Thêm ca Range `0` và Range `-1`: luôn false, dù Point trùng ViewLocation. Đây là kiểm tra cấu hình sai, không phải một khoảng đọc hợp lệ.

### 11.2. Bằng chứng cần ghi

Dùng mẫu nhật ký sau cho từng ca:

```text
Engine version:
Map:
Viewport / DPI:
Case ID:
Fixture reset:
Input action:
Observed reason:
Observed selected ID:
Title/Body cleared when rejected:
DebugEvaluationCount before -> after:
Blueprint errors / warnings:
Actual:
Result: NOT RUN | PASS | FAIL
Evidence file or notes:
```

Các cột Actual, Result và evidence chỉ điền sau khi thực hiện. Nếu mới đọc graph, ghi “review graph”, không ghi “runtime PASS”.

Nếu nghiệm thu bản đóng gói, ghi thêm nền tảng và cấu hình build. Kết quả Standalone trong Editor không tự chứng minh input focus, map mặc định hay font đều đúng trong gói phát hành.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa và ca đối chiếu |
|---|---|---|
| Bấm nền cũng mở nội dung A | Dùng SelectedLabel cũ khi cast mới thất bại làm dữ liệu lần trước được công bố như kết quả click mới | Khởi tạo Result mới, Accepted chỉ true ở đường cuối; đối chiếu AC-02 → AC-04 và bảo đảm mọi từ chối đi qua ClearSelection |
| Bấm mesh phụ cũng chọn nhãn | Chỉ cast Actor nên vùng trang trí cùng Actor bị hiểu là bề mặt có quyền đọc | So sánh Hit Component với LabelHitBox; mesh phụ No Collision; thử riêng bề mặt ngoài box được công bố |
| Dời pivot làm phạm vi thay đổi | Đo đến Actor Location đổi hợp đồng từ điểm bấm sang gốc Actor, gây nhận/từ chối khác dù bề mặt không đổi | Dùng ViewLocation đến Impact Point; đối chiếu bộ vector mục 11.1, không tăng R để che sai mốc |
| Nhãn thấy được nhưng NoSurface | Box không tham gia query, lệch vị trí hoặc Ignore Visibility làm render tồn tại nhưng dữ kiện bề mặt không được trả về | Kiểm tra Query Only, Block Visibility và transform của đúng LabelHitBox; không bật Simulate Physics để chữa mặc định |
| Status OutOfRange nhưng vẫn thấy tiêu đề A | Placeholder chỉ thay một TextBlock nên người đọc nhận hai thông điệp mâu thuẫn về selection | Reset cả selection và bốn TextBlock; thử chuỗi AC-02 → AC-03 rồi kiểm tra cả ID lẫn Body |
| Bấm nền bảng làm counter tăng | Vùng UI không nhận hit-test hoặc trả Unhandled để thao tác đi tiếp xuống controller, có thể chọn nhãn phía sau bảng | Kiểm tra Self Only ở root, Visible ở Border và Handled ở sự kiện bubble; dùng AC-11/12 để xem counter và selection cùng lúc |
| Một lần bấm xử lý hai lần | OnClicked, Released hoặc đường input dư tạo hai evaluate/commit, có thể ghi đè kết quả clear | Giữ duy nhất Left Mouse Button Pressed của controller; đánh dấu điểm vào và đếm một lần tăng counter cho một click cảnh |
| Rê chuột làm bảng tự chuyển nội dung | Audit gọi EvaluateCursor rồi commit, biến tác vụ bảo trì thành ý định chọn mà người dùng chưa thực hiện | Audit chỉ giữ hoặc xóa selection; rà call graph để không có đường từ timer tới EvaluateCursor/CommitSelection |
| Callback chạm UI đã remove | Timer không được clear hoặc binding lặp giữ callback chạy với tài nguyên hết vòng đời, gây lỗi reference hay cập nhật nhiều lần | Lưu một Timer Handle; unbind đúng event và remove đúng widget ở EndPlay; lặp phiên mới theo AC-17 |

Đừng thêm Delay để che lỗi định tuyến UI. Nếu ClearSelection đã chạy đúng rồi một CommitSelection khác chạy tiếp, cần tìm luồng nhập dư, không phải trì hoãn lần clear.

Mỗi lỗi cần sửa ở đúng lớp: collision quyết định bề mặt có tham gia query; controller quyết định selection; widget chỉ hiển thị. Một thay đổi làm “bấm được” nhưng bỏ qua các lớp còn lại chưa phải sửa đúng.

## 13. Bài thực hành

Mỗi bài thực hành dùng dữ kiện riêng dưới đây và bắt đầu từ fixture sạch; không cộng dồn thay đổi của bài trước. Viết đầu ra trước khi mở đáp án. Bài 1–2 đọc trạng thái và kiểm phép đo, bài 3–4 xử lý dữ liệu/hiệu lực, bài 5–6 thiết kế và điều tra một luồng nhập hoàn chỉnh. Không cần truy cập module khác hoặc tự suy ra dữ liệu còn thiếu.

### Bài 1. Ba lần bấm, một trạng thái cuối

Fixture chuẩn, A trong phạm vi và cho phép đọc; B ngoài phạm vi. Người dùng lần lượt:

1. Bấm A.
2. Bấm B.
3. Bấm vùng trống.

Viết sau **mỗi lần bấm**: bHasSelection, SelectedId, Reason và Title/Body có được phép còn là nội dung của A hay không. Không chỉ nêu trạng thái cuối.

### Bài 2. Đổi mốc đo

Một điểm nhãn có Impact Point `(0,240,320)`; ViewLocation `(0,0,0)`; Actor origin của nhãn là `(0,0,600)`; R `400`.

1. Theo hợp đồng của bài, có đạt điều kiện khoảng cách không?
2. Nếu dùng Actor origin, quyết định thay đổi thế nào?
3. Giải thích vì sao hai phép tính không thể tùy ý thay cho nhau.

### Bài 3. Registry và ID

Registry có hai reference khác nhau. Cả hai Actor đều có ExhibitId `MUSEUM_A`, Title và Body đầy đủ, đều trong phạm vi.

Nêu kết quả khởi tạo và cách sửa dữ liệu. Có nên chọn Actor đứng trước trong array không? Vì sao?

### Bài 4. Nội dung biến mất sau khi đã chọn

A được chọn thành công. Sau đó A.bInspectionEnabled chuyển false. Người dùng không bấm gì thêm.

1. Component nào có trách nhiệm xóa selection?
2. Điều gì phải xảy ra với bốn TextBlock?
3. Khi frame chậm, có được cam kết rằng UI luôn đổi trong đúng 200 ms không?

### Bài 5. Menu chọn theo mã, chưa triển khai

Một nhà thiết kế muốn bổ sung menu có hai nút “Đọc MUSEUM_A” và “Đọc MUSEUM_B” nhằm giảm thao tác chính xác bằng chuột. Chưa viết graph mới.

Đề xuất hợp đồng tối thiểu cho đường chọn theo mã sao cho nó không bỏ qua registry, khoảng cách và CanInspect. Phân biệt rõ trường hợp chọn qua nhãn trong cảnh với một danh mục thuần văn bản. Không trả lời bằng cách tự đặt Accepted true trong struct.

### Bài 6. Điều tra click trên UI

Ở một phiên thử, A đang mở. Bấm Bỏ chọn làm bảng về placeholder, nhưng DebugEvaluationCount tăng thêm 1 rồi bảng lại hiện A.

Liệt kê ít nhất ba điểm cần kiểm tra theo thứ tự, và nêu bằng chứng phân biệt lỗi định tuyến UI với lỗi ClearSelection.

## 14. Câu hỏi tự kiểm tra

1. Tại sao Return Value của Get Hit Result Under Cursor by Channel không thể thay thế CanInspect?
2. Thành phần nào xác định phạm vi được phép bấm trên một Actor?
3. Vì sao phải khởi tạo S_MuseumEvaluation mới trong mỗi lần gọi?
4. Trong bài, điểm đúng tại R có được chấp nhận không?
5. Vì sao widget không giữ SelectedLabel reference để binding text trực tiếp?
6. Tại sao bHasSelection vẫn hữu ích khi đã có SelectedLabel?
7. Audit được quyền làm gì và không được quyền làm gì?
8. Bảng Expected có đủ làm bằng chứng rằng Blueprint đã chạy đúng không?

## 15. Đáp án tự đối chiếu

<details>
<summary>Đáp án bài 1: chuỗi ba lần bấm</summary>

- Lần 1: bHasSelection true; SelectedId MUSEUM_A; Ready; Title/Body của A được hiển thị.
- Lần 2: bHasSelection false; SelectedId None; OutOfRange; Title/Body của A phải được thay bằng placeholder.
- Lần 3: bHasSelection false; SelectedId None; NoSurface; vẫn placeholder, không lấy lại A.

Kết quả bị từ chối không có nghĩa là giữ lựa chọn hợp lệ gần nhất. Bài đã chọn chính sách xóa để tránh người dùng hiểu nhầm nội dung đang đọc thuộc lần bấm mới.

</details>

<details>
<summary>Đáp án bài 2: điểm chạm và gốc Actor</summary>

Theo Impact Point, bình phương khoảng cách là 240² + 320² = 160000, bằng 400², nên đạt điều kiện.

Theo Actor origin, khoảng cách là 600, lớn hơn 400, nên sẽ bị từ chối. Cách thứ hai không phải một phép tối ưu tương đương; nó thay đổi câu hỏi sản phẩm từ “điểm nhãn đã bấm cách bao xa” thành “pivot Actor cách bao xa”.

</details>

<details>
<summary>Đáp án bài 3: registry trùng ID</summary>

ValidateRegistry trả false, khởi tạo không đặt bContextReady true, bảng hiện ConfigError. Sửa một ID thành ID duy nhất, chẳng hạn MUSEUM_B, rồi bắt đầu lại fixture.

Không lấy phần tử đầu để tiếp tục: cùng một ID không còn xác định duy nhất nội dung, và thứ tự array không phải một quy tắc lựa chọn được sản phẩm công bố.

</details>

<details>
<summary>Đáp án bài 4: CanInspect thay đổi</summary>

Timer trong controller gọi AuditStoredSelection. Actor còn tồn tại nhưng CanInspect không cho phép, nên controller gọi ClearSelection(StaleSelection).

Title về “Chưa chọn nhãn”, ID về dấu gạch, Body về hướng dẫn, status nói lựa chọn trước không còn hợp lệ. Widget không tự quyết định quyền đọc.

Chu kỳ timer là 0.2 giây theo game time và khả năng xử lý frame. Không cam kết một hạn 200 ms tuyệt đối khi phiên bị pause hoặc frame chậm.

</details>

<details>
<summary>Đáp án bài 5: chọn theo ID cần đặc tả riêng</summary>

Menu không được truyền một Actor tùy ý hoặc tự tạo kết quả Accepted. Controller phải phân giải ID duy nhất trong registry, xác nhận ngữ cảnh, định nghĩa điểm đại diện của nhãn cho phép đo khoảng cách, kiểm tra điều kiện hiện tại và chỉ sau đó commit.

Đường click trong cảnh dùng đúng Impact Point và kết quả truy vấn mới. Đường theo mã không có Impact Point từ click, nên phải công bố một điểm nhãn riêng và quy tắc hiện diện/che khuất nếu vẫn muốn giữ trải nghiệm đọc trong cảnh. Cần test riêng, không giả vờ nó là cùng một input.

Một danh mục văn bản cho phép đọc mọi mục là một tính năng khác có thể hợp lệ về thiết kế, nhưng không được âm thầm coi nó đã đáp ứng chính sách phạm vi của bài hiện tại.

</details>

<details>
<summary>Đáp án bài 6: thao tác UI bị đi xuống cảnh</summary>

Trước hết xem DebugEvaluationCount có tăng đúng lúc bấm trên bảng không. Nếu có, kiểm tra hit-test của Border và root, giá trị Handled của OnMouseButtonDown, input mode và các luồng nhập dư như Actor OnClicked hoặc Released.

Sau đó đặt điểm quan sát vào ClearSelection: xác nhận nó reset bHasSelection và SelectedId trước khi cập nhật placeholder. Nếu đã reset đúng rồi CommitSelection lại chạy sau đó, vấn đề chính là một thao tác UI đã tạo thêm đánh giá/commit, không phải thiếu reset.

Cuối cùng xác nhận BtnClear chỉ phát OnClearRequested một lần và không gọi EvaluateCursor trực tiếp. Không chữa bằng Delay vì sự kiện sai tuyến vẫn tồn tại.

</details>

<details>
<summary>Đáp án tự kiểm tra 1–4</summary>

1. Query chỉ trả thông tin bề mặt; quyền đọc còn phụ thuộc registry, component, phạm vi và nội dung hiện tại.
2. LabelHitBox của một BP_MuseumLabel có trong registry là bề mặt cho phép. Cùng Actor chưa đủ vì PlateVisual, LabelText hoặc component bổ sung không mang hợp đồng đọc; cổng Hit Component ngăn việc mở rộng vùng tương tác ngoài ý muốn.
3. Để nhánh không có hit hoặc bị từ chối không vô tình mang theo reference, ID, điểm hoặc Accepted của lần trước.
4. Có. Hợp đồng dùng bình phương khoảng cách nhỏ hơn hoặc bằng R² với R dương, nên điểm đúng tại R thuộc tập được chấp nhận. Nếu đổi thành dấu nhỏ hơn thì phải đổi đặc tả và kỳ vọng ca biên, không chỉ sửa một node cho qua test.

</details>

<details>
<summary>Đáp án tự kiểm tra 5–8</summary>

5. Widget nhận snapshot chữ để không tự đọc Actor đã hết hiệu lực và không trở thành nơi quyết định điều kiện tương tác.
6. Nó cho biết một selection đã công bố cần được dọn ngay cả khi reference hiện không còn hợp lệ. Nếu chỉ rẽ vào nhánh Is Valid rồi không xử lý nhánh false, Title/Body cũ có thể ở lại sau khi Actor bị hủy.
7. Audit được giữ nguyên hoặc xóa selection hiện có. Không được tìm và commit một nhãn mới theo con trỏ, vì vị trí con trỏ hiện tại không phải một thao tác chọn; tách hai luồng giữ cho nội dung không đổi khi người dùng chỉ rê chuột.
8. Không. Expected là đặc tả; Actual, điều kiện chạy, log và bằng chứng quan sát mới cho biết thử nghiệm đã diễn ra và đạt hay chưa.

</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] Nêu rõ đây là phòng trưng bày ảo tĩnh, local, một người dùng.
- [ ] Scene và registry có hợp đồng xác định, không chọn tùy tiện phần tử đầu.
- [ ] Mỗi lần bấm ngoài UI tạo một kết quả truy vấn mới.
- [ ] Có cổng Actor, registry, component, khoảng cách và CanInspect riêng.
- [ ] Đo từ ViewLocation đến Impact Point; phân biệt phạm vi đọc với độ dài truy vấn.
- [ ] Mọi nhánh từ chối đều xóa selection cũ và thay toàn bộ snapshot chữ.
- [ ] Timer chỉ rà lựa chọn cũ; không đổi lựa chọn khi rê chuột.
- [ ] Nút Bỏ chọn, Escape, vùng nền bảng và vùng cảnh có test input riêng.
- [ ] Tham chiếu hết hiệu lực được xử lý trước khi đọc dữ liệu.
- [ ] EndPlay dọn timer, dispatcher và widget do controller sở hữu.
- [ ] Kết quả toán thuần được tách khỏi kết quả kiểm thử Unreal thực tế.
- [ ] Không ghi PASS cho ca chưa chạy; không suy từ Editor sang bản đóng gói.

**Kết luận:** cơ chế chọn nhãn tốt không dừng ở một đường truy vấn có hit. Nó là một giao dịch nhỏ: lấy dữ kiện mới, xác nhận đúng nhãn và điều kiện đọc, công bố một snapshot rõ ràng, rồi dọn lựa chọn khi điều kiện không còn đúng.

## 17. Tài liệu tham khảo

Các liên kết dưới đây dùng nhánh tài liệu Unreal Engine 5.5 để có một mốc đối chiếu nhất quán. Khi dùng bản engine khác, kiểm tra lại tên pin, vị trí tùy chọn và hành vi nhập bằng ca nghiệm thu; không coi phiên bản tài liệu là bằng chứng runtime của dự án.

Các API về FHitResult, collision và widget đã được dẫn ngay tại mục sử dụng. Các nguồn dưới đây giúp rà lại từng ranh giới chính của sản phẩm:

- [GetHitResultUnderCursorByChannel — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/GetHitResultUnde-?application_version=5.5): tra đầu vào kênh, cờ complex và Hit Result của truy vấn dưới con trỏ; không suy quyền đọc từ Boolean.
- [GetPlayerViewPoint — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/GetPlayerViewPoint?application_version=5.5): tra nguồn Location/Rotation của góc nhìn người chơi dùng làm mốc phạm vi.
- [FInputModeGameAndUI — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/FInputModeGameAndUI?application_version=5.5): tra thứ tự UI/game, widget focus, khóa chuột và tùy chọn giữ con trỏ khi capture.
- [ESlateVisibility — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Components/ESlateVisibility?application_version=5.5): đối chiếu Visible, Self Only và Self & All Children để cấu hình đúng vùng nhận tương tác.
- [K2_SetTimerDelegate / Set Timer by Event — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_SetTimerDelegate?application_version=5.5): tra delegate, Timer Handle, chu kỳ và Max Once Per Frame; không biến chu kỳ yêu cầu thành hạn phản hồi tuyệt đối.
