# Tái sử dụng vật liệu qua Material Instance và bộ tham số

> **Trọng tâm:** tái sử dụng không có nghĩa là để mọi đối tượng cùng chia sẻ một giá trị có thể sửa. Hãy dùng Material cha để sở hữu cấu trúc, Material Instance để sở hữu cấu hình, Dynamic Material Instance để sở hữu thay đổi riêng lúc chạy và Material Parameter Collection cho trạng thái thật sự dùng chung. **Nguyên tắc cốt lõi:** phạm vi giá trị phải khớp chủ ghi và đối tượng chịu tác động; số đọc đúng chưa đủ nếu material slot trỏ sai đối tượng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Material cha, Material Instance Constant (MIC), Material Instance Dynamic (MID), nhóm tham số trong trình biên tập và Material Parameter Collection (MPC).
- Thiết kế tên, kiểu, khoảng hợp lệ, mặc định và chủ sở hữu cho một bộ tham số vật liệu nhỏ.
- Tạo các MIC có kế thừa rõ ràng, không nhân bản đồ thị chỉ để đổi màu hoặc độ nhám.
- Dựng một đồ thị vật liệu cùng Blueprint điều khiển hai mẫu riêng và một mẫu đối chứng tĩnh trong bảo tàng ảo.
- Tách thay đổi cục bộ qua MID khỏi thay đổi toàn cảnh qua MPC, đồng thời phát hiện việc sửa nhầm đối tượng.
- Kiểm tra giá trị, tham chiếu material slot và kết quả quan sát như ba loại bằng chứng khác nhau.
- Bàn giao một ca thực hành có dữ liệu đầu vào, thao tác, kết quả kỳ vọng, đường lỗi và cách kết thúc hữu hạn.

## 1. Vấn đề: ba tấm mẫu, một đồ thị, những phạm vi khác nhau

Bảo tàng ảo có ba tấm mẫu trang trí A, B, C. Mỗi tấm có màu nền, màu dải nhấn, bề rộng dải, độ nhám và độ kim loại. Người biên tập lưu các kiểu thiết kế; khách đổi riêng A hoặc B trong phiên. Công tắc “ánh màu triển lãm” tác động lên cả ba.

Sao chép Material cho từng tấm làm các đồ thị dễ lệch nhau. Gán chung một MID cho A/B làm thay đổi riêng thành thay đổi chung. Đưa màu riêng vào MPC lại tác động cả C. Cần giải quyết **quyền sở hữu**, không chỉ tìm node đổi màu.

| Thành phần | Vai trò |
|---|---|
| A/B | Mỗi tấm giữ một MID riêng, dù cùng nguồn MIC |
| C | Đối chứng tĩnh, giữ MIC và không tạo MID |
| Hai preset | Dữ liệu cố định để áp lên mẫu đang chọn |
| MPC | Một scalar dùng chung trong world hiện tại |
| Readout | Hiện giá trị đọc lại và mức bằng chứng |

Phòng thử chỉ gồm tấm mẫu và nhãn vô hại, không có mạng, lưu tiến trình hay logic ngoài chủ đề. Mọi kết quả dưới đây là **kỳ vọng cần kiểm chứng**, không phải báo cáo đã chạy Unreal Editor.

Phân biệt bốn lớp: Material cha sở hữu cấu trúc; MIC sở hữu cấu hình tài sản; Blueprint giữ MID sở hữu trạng thái riêng trong phiên; một chủ ghi điều khiển trạng thái MPC chung. “Bộ tham số” có thể chỉ struct preset, nhóm editor hoặc MPC. Luôn gọi rõ loại; nhóm `Surface` không tạo phạm vi chia sẻ runtime.

## 2. Mô hình kế thừa và giới hạn thay đổi

Material Instance kế thừa từ cha, chỉ cung cấp override cho các tham số mà cấu trúc cha cho phép. MIC phù hợp với biến thể nội dung được chuẩn bị trước; MID phù hợp với giá trị thay đổi lúc chạy. Các tham số scalar/vector thông thường khác với static switch: static switch tham gia lựa chọn khi biên dịch và không phải công tắc runtime tương đương một float. Không suy ra rằng mọi thay đổi trên mọi instance đều không phát sinh biên dịch hoặc luôn giúp tăng tốc. Xem phần phân biệt của [Epic về instanced materials](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6).

Trong bài, chuỗi tài sản được giữ nông:

```text
M_MuseumLabel
└── MI_MuseumBase
    └── MI_MuseumPottery

Khi chạy:
MeshA.slot[0] -> MID_A, tạo từ MI_MuseumBase
MeshB.slot[0] -> MID_B, tạo từ MI_MuseumBase
MeshC.slot[0] -> MI_MuseumPottery, không thay bằng MID
```

`MID_A != MID_B` là điều kiện về **tham chiếu đối tượng**, không phải so sánh tên hiển thị. Hai MID có thể chứa cùng màu, cùng cha và cùng giá trị nhưng vẫn phải là hai đối tượng khác nhau. Ngược lại, hai biến Blueprint có tên khác nhau vẫn có thể trỏ cùng một MID.

Không dùng chuỗi MIC quá sâu chỉ để minh họa kế thừa. Khi kiểm tra một giá trị, người học phải trả lời được nó đến từ override của tài sản hiện tại hay được nhận từ cha. Nếu cần đi qua nhiều tầng không có trách nhiệm rõ ràng, cấu trúc đang làm việc bảo trì khó hơn.

### 2.1. Ba quyết định thiết kế

- **Một cha nhỏ:** không tạo “siêu vật liệu” với hàng chục static switch. Đổi màu chỉ đổi dữ liệu; đổi công thức phải xét tác động lên tất cả con.
- **Hai MID riêng và một MIC đối chứng:** A/B chứng minh độc lập runtime; C chứng minh MPC tác động qua đồ thị tham chiếu collection, không cần chuyển C thành MID.
- **Một giá trị toàn cục:** MPC chỉ chứa ExhibitTintMix. Phạm vi nhỏ giúp xác định chủ ghi, phát hiện xung đột và giải thích hoàn nguyên.

Giữ chuỗi kế thừa nông. Với mỗi trường, phải trả lời được nó đến từ override hiện tại hay cha; không thêm tầng MIC không có trách nhiệm rõ ràng.

## 3. Hợp đồng tham số trước khi nối node

Bộ tên dưới đây là giao diện của vật liệu. Gõ đúng cả tên và kiểu; không sử dụng một tên cho hai ý nghĩa. Đổi tên phải được xem là thay đổi hợp đồng và kiểm tra các Blueprint dùng tên cũ.

| Tên chính xác | Kiểu | Nhóm trong editor | Mặc định của cha | Miền được ứng dụng chấp nhận |
|---|---|---|---|---|
| `BodyTint` | Vector, Linear Color | `01_Colors` | (0.20, 0.35, 0.50, 1) | Mỗi RGB từ 0 đến 1, alpha bằng 1 |
| `AccentTint` | Vector, Linear Color | `01_Colors` | (0.80, 0.65, 0.15, 1) | Mỗi RGB từ 0 đến 1, alpha bằng 1 |
| `AccentCoverage` | Scalar | `02_Layout` | 0.25 | 0 đến 1 |
| `SurfaceRoughness` | Scalar | `03_Surface` | 0.55 | 0.10 đến 0.90 |
| `SurfaceMetallic` | Scalar | `03_Surface` | 0 | Chỉ 0 hoặc 1 trong preset của bài |
| `ExhibitTintMix` | Scalar trong MPC | Không phải nhóm local | 0 | Chỉ 0 hoặc 1 trong lệnh của bài |

Mọi số màu ở đây là **giá trị tuyến tính** nhập trong các trường số tương ứng. Không nhập chúng vào ô Hex rồi kỳ vọng cùng kết quả. Không dùng ảnh chụp màn hình để suy ngược rằng một RGB tuyến tính bằng đúng một RGB đã qua hiển thị.

Nhóm và thứ tự sắp xếp giúp trình biên tập dễ đọc; checkbox override mới quyết định một MIC có giữ giá trị riêng cho tham số đó không. Slider min/max chỉ hỗ trợ thao tác trong editor; ứng dụng vẫn phải kiểm tra dữ liệu trước setter. Cách tạo tham số, instance, bật override và tổ chức nhóm được trình bày trong [hướng dẫn tạo Material Instance của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6).

### 3.1. Hai preset là dữ liệu, không phải hai đoạn logic

Tạo struct Blueprint `ST_LabelPreset` với `PresetId` kiểu Name, hai Linear Color và ba Float theo đúng bảng. Tạo hai biến struct chỉ đọc theo quy ước trên Blueprint quản lý, không cho giao diện sửa trực tiếp:

| Trường | `Default` | `Pottery` |
|---|---|---|
| BodyTint | (0.20, 0.35, 0.50, 1) | (0.65, 0.20, 0.12, 1) |
| AccentTint | (0.80, 0.65, 0.15, 1) | (0.90, 0.80, 0.50, 1) |
| AccentCoverage | 0.25 | 0.40 |
| SurfaceRoughness | 0.55 | 0.70 |
| SurfaceMetallic | 0 | 0 |

Khi áp preset, luôn ghi **cả năm tham số local**, không chỉ những trường “có vẻ khác”. Nếu lần trước A mang dữ liệu khác, một setter thiếu roughness sẽ để lại trạng thái pha trộn không còn tương ứng preset nào. Tên preset dùng để giải thích ý định; giá trị đọc lại mới dùng để xác nhận việc áp dụng.

`ResetLocal` trong bài có nghĩa rõ ràng: áp toàn bộ bản ghi `Default` cho mẫu đang chọn. Nó **không** mang nghĩa xóa tất cả override trên MID, không đổi cha, không ghi ngược vào MIC và không đặt MPC về 0. Nếu giao diện dùng từ “khôi phục”, phải ghi kèm “mẫu đang chọn”.

## 4. Dựng Material cha bằng một công thức có thể kiểm tra

Bài hướng tới Unreal Engine 5.6 cho thao tác editor. Một số API tham chiếu ở cuối bài được ghim tài liệu 5.5 để làm rõ chữ ký. Khi dựng trên bản khác, đối chiếu node và pin thực tế; không coi đường dẫn tài liệu là bằng chứng dự án đã chạy trên phiên bản đó.

Tạo thư mục nội dung `/Game/MuseumMaterials`, sau đó tạo `M_MuseumLabel`:

- Material Domain: Surface; Blend Mode: Opaque; Shading Model: Default Lit.
- Two Sided: tắt. Không dùng opacity, World Position Offset, texture, material layer hoặc static switch trong đồ thị này.
- Tạo năm parameter node đúng bảng. Gán Group và Sort Priority tăng dần trong từng nhóm.
- Tạo `MPC_MuseumSession` với đúng một Scalar Parameter `ExhibitTintMix = 0`.
- Trong đồ thị Material, dùng Collection Parameter trỏ đúng collection và đúng scalar này.

Tên vật liệu, collection và năm tên parameter là một phần hợp đồng bàn giao. Mỗi asset chỉ được tạo một lần; không tạo bản trùng có hậu tố tự động rồi để Blueprint trỏ nhầm.

### 4.1. Mặt nạ dải nhấn

Từ `TextureCoordinate` có Coordinate Index 0, dùng ComponentMask R để lấy U. Nối `AccentCoverage` qua Clamp 0..1. Tạo node `If` với:

```text
If.A       = UV0.R
If.B       = Clamp(AccentCoverage, 0, 1)
If.A > B   = 0
If.A == B  = 0
If.A < B   = 1
StripMask  = If.Result
LocalColor = Lerp(BodyTint.RGB, AccentTint.RGB, StripMask)
```

Không bỏ trống pin bằng nhau rồi suy rằng biên dải luôn giống nhau giữa mọi cách dựng. Đặt ngưỡng so sánh bằng nhau của node ở giá trị mặc định đã ghi lại trong bằng chứng editor; các điểm đối chiếu số dùng U = 0.10, 0.50, 0.90, tránh biên gần ngưỡng. Mặt nạ lý tưởng là 1 khi U nhỏ hơn coverage; vùng bằng/ngang ngưỡng thuộc màu nền theo cấu hình trên.

UV không phải tọa độ world. Di chuyển tấm trong phòng không làm dải “trượt” nếu UV của mesh giữ nguyên. Coverage cũng không tự là bề rộng tính bằng centimét: với UV chuẩn hóa của fixture, nó là phần tỷ lệ trên bề ngang tấm.

### 4.2. Màu toàn cảnh và đầu ra bề mặt

Nối tiếp các node:

```text
GlobalMix  = Saturate(CollectionParameter.ExhibitTintMix)
GlobalTint = Constant3Vector(0.50, 0.75, 1.00)
TintFactor = Lerp(Constant3Vector(1, 1, 1), GlobalTint, GlobalMix)
BaseColor  = Saturate(LocalColor * TintFactor)

Roughness = Clamp(SurfaceRoughness, 0.10, 0.90)
Metallic  = Saturate(SurfaceMetallic)
Specular  = 0.50
AmbientOcclusion = 1
EmissiveColor = (0, 0, 0)
```

Nối các kết quả vào các đầu vào tương ứng. Normal để mặc định; không gán một vector màu vào Normal. Đây là lớp phối màu trang trí, **không phải mô phỏng vật lý chính xác của ánh sáng màu**. Chữ “ánh màu” trên giao diện chỉ là tên sản phẩm cho phép nhân Base Color.

Clamp trong shader là hàng rào cuối cho đầu ra, không thay thế kiểm tra dữ liệu Blueprint. Ví dụ roughness đầu vào 5 bị clamp vẫn là một yêu cầu sai hợp đồng, dù hình không trở thành vô hạn. Bảng trạng thái phải báo dữ liệu không hợp lệ thay vì coi clamp là xác nhận thành công.

### 4.3. Kiểm tra bằng phép tính trước khi kiểm tra hình

Với preset Default, GlobalMix = 0:

- U = 0.10 thuộc dải nhấn, LocalColor = (0.80, 0.65, 0.15).
- U = 0.50 hoặc 0.90 thuộc thân, LocalColor = (0.20, 0.35, 0.50).
- TintFactor = (1, 1, 1), nên BaseColor bằng LocalColor.

Với cùng preset nhưng GlobalMix = 1, điểm thân có BaseColor kỳ vọng (0.10, 0.2625, 0.50); điểm nhấn có BaseColor kỳ vọng (0.40, 0.4875, 0.15). Đây là phép tính trên **đầu vào shader**, không phải pixel cuối cùng của ảnh có ánh sáng, tone mapping và chuyển đổi hiển thị. Người học cần giữ khác biệt này khi viết báo cáo.

## 5. Tạo MIC và kiểm tra kế thừa có chủ đích

Trong Content Browser, tạo Material Instance từ `M_MuseumLabel`, đặt tên `MI_MuseumBase`. Mở instance, xác nhận Parent chính xác, bật override cho cả năm tham số local và nhập bộ Default. Việc các giá trị đang trùng mặc định cha không làm checkbox vô nghĩa: trong fixture này, MIC gốc cố ý ghim cấu hình bàn giao.

Tạo `MI_MuseumPottery` từ `MI_MuseumBase`. Xác nhận chuỗi cha, bật override cho hai màu, coverage và roughness theo bộ Pottery. **Để SurfaceMetallic không override** ở MIC con; nó nhận 0 từ MI_MuseumBase. Không đưa ExhibitTintMix vào danh sách local vì nó thuộc MPC.

Thử nghiệm trong editor, trước khi dùng runtime:

1. Đọc giá trị SurfaceMetallic trên con, ghi “kế thừa từ MI_MuseumBase”.
2. Tạm thay giá trị ở cha thành 1 trong một phiên chỉnh sửa kiểm soát, quan sát con nhận theo nếu không override.
3. Bật override Metallic trên con thành 0, xác nhận từ lúc đó con không nhận thay đổi cùng trường từ cha.
4. Hoàn nguyên cha về 0 và tắt override Metallic trên con; lưu cấu hình đúng bảng.
5. Đóng rồi mở lại hai MIC, kiểm tra Parent, checkbox và giá trị. Không chỉ nhìn thumbnail.

Đây là **quy trình người học phải thực hiện**, không phải lời xác nhận các asset đã tồn tại. Lưu ảnh hoặc ghi chép trạng thái trước khi hoàn nguyên để giải thích kế thừa; không để thí nghiệm tạm trở thành mặc định bàn giao.

MPC là asset định nghĩa các scalar/vector dùng chung và được truy cập qua collection instance của world. Nó không phải một MIC chứa nhiều preset. Trong bài chỉ Blueprint quản lý được ghi collection lúc chạy; đổi tham số riêng của A vẫn đi qua MID_A. Xem cơ chế và node Blueprint collection trong [hướng dẫn MPC của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-material-parameter-collections-in-unreal-engine?application_version=5.6).

## 6. Sản phẩm mẫu: phòng thử vật liệu bảo tàng ảo

### 6.1. Chuẩn bị một mesh có hợp đồng UV rõ ràng

Dùng một quad phẳng tên `SM_LabelQuad`, một material slot ở index 0. Có thể tạo quad trong công cụ dựng mesh của dự án hoặc nhập từ công cụ DCC; trước khi tiếp tục, người học phải xác nhận các điều kiện hình học sau:

| Thuộc tính | Giá trị fixture |
|---|---|
| Mặt phẳng local | X = 0 |
| Chiều ngang local | Y từ -50 đến +50 cm |
| Chiều cao local | Z từ 0 đến 100 cm |
| Pháp tuyến mặt trước | Hướng +X |
| UV channel 0 | U tăng từ Y = -50 đến Y = +50; V phủ 0..1 theo chiều cao |
| Material slots | Đúng 1 slot; toàn bộ mặt dùng index 0 |
| Transform ở component | Scale (1, 1, 1); không scale âm |

Nếu dùng mesh có sẵn, không mặc định UV của nó đã đúng chỉ vì nó trông như tấm bảng. Mở Static Mesh Editor và đối chiếu slot/UV. Với UV bị đảo, màu vẫn đổi nhưng dải nhấn xuất hiện bên ngược; đó là lỗi fixture, không phải bằng chứng MID ghi sai giá trị.

Tạo `BP_InstanceDesk` kiểu Actor, có SceneRoot và ba Static Mesh Component `MeshA`, `MeshB`, `MeshC`, đều dùng quad này. Đặt vị trí local lần lượt (0, -140, 40), (0, 0, 40), (0, 140, 40). A/B nhận MI_MuseumBase; C nhận MI_MuseumPottery trong cấu hình editor. Thêm Camera Component ở (450, 0, 90), rotation (Pitch 0, Yaw 180, Roll 0), FOV 60 để nhìn về phía mặt trước. Nhãn A/B/C có thể là TextRender đặt không chồng lên phần màu; material của chữ **không** tham chiếu MPC của bài.

Tạo level `L_MuseumInstanceLab`, chỉ đặt một BP_InstanceDesk. Dùng ánh sáng cố định đủ nhìn mặt trước và một Post Process Volume với thiết lập phơi sáng cố định do người học ghi lại. Không thay ánh sáng giữa hai ảnh đối chiếu. Camera, hướng mặt, phơi sáng và khả năng hiển thị cần được kiểm tra trên máy thực; các tọa độ trên là cấu hình khởi đầu được thiết kế, chưa phải xác nhận hình ảnh đạt.

### 6.2. Danh sách tài sản bàn giao

```text
/Game/MuseumMaterials/
  M_MuseumLabel
  MPC_MuseumSession
  MI_MuseumBase
  MI_MuseumPottery
  SM_LabelQuad
  E_DeskStage
  E_LabelSelection
  ST_LabelPreset
  ST_DeskReadback
  ST_DeskSnapshot
  BP_InstanceDesk
  BP_MuseumPC
  WBP_DeskReadout
  GM_MuseumInstanceLab
  L_MuseumInstanceLab
```

`E_DeskStage` gồm Boot, Ready, Busy, Fault, Closed. `E_LabelSelection` chỉ có A và B; không có lựa chọn C. `GM_MuseumInstanceLab` dùng BP_MuseumPC làm Player Controller, không tạo nhân vật có logic thay material. Mọi lớp khác trong fixture không có setter material. Không đưa Construction Script vào đường tạo MID; Construction Script ở bài này để trống.

### 6.3. Biến của BP_InstanceDesk

| Biến | Kiểu và ý nghĩa |
|---|---|
| SourceBase / SourcePottery | Material Interface, gán đúng hai MIC cố định |
| SessionCollection | Material Parameter Collection, gán MPC_MuseumSession |
| MID_A / MID_B | Material Instance Dynamic, tham chiếu mạnh riêng |
| OriginalA / OriginalB / OriginalC | Material Interface đọc từ slot 0 trước mọi tạo MID |
| OriginalMix | Float đọc từ collection trước mọi lệnh ghi |
| ExpectedA / ExpectedB | ST_LabelPreset, trạng thái local đã xác nhận gần nhất |
| ExpectedMix | Float đã xác nhận gần nhất |
| Selection | E_LabelSelection, khởi đầu A |
| Stage / Revision | Enum và Integer, Boot và 0 lúc bắt đầu |
| bOwnA / bOwnB | Bool, có MID do phiên tạo và đã kiểm tra gán slot |
| bOwnCollection | Bool, đã tiếp nhận quyền ghi collection theo hợp đồng |
| bCloseStarted | Bool chống lặp cleanup |
| PulseCount / AuditHandle | Integer và Timer Handle cho kiểm tra hữu hạn |
| ControllerOwner | BP_MuseumPC đã khởi tạo bàn thử |
| FaultCode / LastRawReadback | Name và ST_DeskReadback để giữ bằng chứng lỗi |

Không đánh dấu các tham chiếu runtime là Editable để người dùng gán tùy ý trong Details. Chỉ các asset cấu hình đầu vào được thiết lập trước phiên. Để dễ đối chiếu, lưu năm tên tham số thành các biến Name hằng theo quy ước trong cùng Blueprint; mọi setter/getter dùng chúng, không gõ lại tên rải rác.

`ST_DeskReadback` chứa RefA, RefB, RefC; ValuesA, ValuesB; GlobalMix; bRefsValid và chuỗi ghi chú. ValuesA/B dùng struct preset nhưng PresetId để trống: phép đọc số không tự nhận diện tên preset. Không giả vờ đọc được năm giá trị local của C bằng cách cast MIC thành MID.

`ST_DeskSnapshot` chứa Stage, Revision, Selection, ExpectedA/B, ExpectedMix, RawReadback, FaultCode, PulseCount và chuỗi `VisualEvidence`. Giá trị khởi đầu của VisualEvidence luôn là `NOT_OBSERVED`; Blueprint không tự đổi nó thành “đạt” sau một getter.

### 6.4. Controller và giao diện không sở hữu tham số vật liệu

BP_MuseumPC giữ DeskRef, WidgetRef và CachedRevision. WBP_DeskReadout chỉ có các Text Block:

- `TXT_State`: stage, selection, revision và số lần kiểm tra.
- `TXT_A`, `TXT_B`: năm giá trị đọc lại của từng MID.
- `TXT_Global`: ExhibitTintMix và danh tính slot C.
- `TXT_Message`: lỗi, ý nghĩa ResetLocal và nhắc “hình ảnh chưa quan sát”.

Widget có function `PresentSnapshot(InSnapshot)`, chỉ Format Text và Set Text; không có Tick, binding thuần chạy mỗi khung hay setter vật liệu. Widget không được sửa một bản sao ExpectedA rồi coi đó là đã thay MID. Đây là quyết định thiết kế thứ tư: **giao diện trình bày kết quả, không trở thành nguồn sự thật thứ hai**.

### 6.5. Đường đi đầu-cuối và gói bàn giao

Sản phẩm mẫu là một **bộ asset và Blueprint có hợp đồng kiểm chứng**, không phải các setter rời. Đầu vào cố định là hai preset ở mục 3, một bàn A/B/C với slot và UV đã xác nhận, MPC có mix gốc 0 và schema gate do người dựng kiểm tra. Các mục 7–9 đặc tả đầy đủ đường thực thi của bộ này; bảng sau nối chúng thành một phiên sử dụng, từ tiếp nhận đầu vào tới thu hồi tài nguyên.

| Chặng | Hành động và đầu ra kỳ vọng của đúng phiên này | Bằng chứng cần bàn giao |
|---|---|---|
| Chuẩn bị | Lưu Material, hai MIC, collection và map; kiểm tra parent/override rồi mới bật schema gate | Phiên bản engine, bảng tên/kiểu, ảnh parent và slot; đây là audit thủ công |
| Khởi tạo | Controller tìm đúng một bàn; InitializeDesk thành công cho Ready, Revision 1, A/B Default, mix 0 | Hai tham chiếu MID khác nhau, slot A/B gắn đúng MID, C giữ MIC |
| Đổi riêng A | Selection ban đầu là A; nhấn W cho A Pottery, B Default, mix 0; Revision kỳ vọng 2 | RawAfter có đủ năm trường A/B và ba slot, không chỉ tên preset |
| Đổi toàn cảnh | Nhấn G cho mix 1, local A/B giữ nguyên; Revision kỳ vọng 3 | Readback collection theo world và quan sát riêng cả A/B/C khi có máy chạy |
| Khôi phục riêng A | Nhấn R cho A Default, B vẫn Default, mix vẫn 1; Revision kỳ vọng 4 | Chứng minh local reset không tắt lớp phối màu chung |
| Kết thúc | Nhấn X khi các tài nguyên còn thuộc phiên; trả slot A/B và mix về giá trị gốc, C không có setter | Báo cáo cleanup từng tài nguyên, khóa lệnh và dừng audit; không suy PASS từ việc world biến mất |

Ba lựa chọn thiết kế quyết định gói bàn giao này:

1. **Ghim cấu hình ở MIC, tách biến thiên ở MID:** người nhận có một mốc Default/Pottery để kiểm tra mà không cần suy lịch sử thao tác runtime; hai tham chiếu riêng ngăn A vô tình sở hữu dữ liệu của B.
2. **Giữ C tĩnh nhưng vẫn dùng MPC:** một đối chứng không nhận setter local giúp phân biệt sai phạm vi ghi với hiệu ứng phối màu đúng của graph, thay vì kiểm tra chỉ trên chính target vừa sửa.
3. **Bàn giao readback cùng hợp đồng, không chỉ viewport:** người nhận có thể phát hiện getter đúng nhưng slot sai, đồng thời không nhầm phép tính Base Color với pixel đã qua ánh sáng và hiển thị.

**Nhánh biên phải đi hết:** nếu collection đọc được 0.5 trước init, phiên dừng ở preflight với UnexpectedInitialGlobal, không nhận quyền ghi và không ép về 0. Nếu một bên khác đổi collection sau init, guard/audit báo Fault; Close chỉ trả phần còn sở hữu theo mục 9.2. Không dùng nhánh khôi phục để che sự can thiệp đó.

Gói đầu ra gồm các asset ở mục 6.2, hợp đồng tham số ở mục 3, các hàm Blueprint ở mục 7–9 và phiếu từng ca T01–T22 ở mục 10. Mỗi phiếu phải giữ riêng kết quả số, tham chiếu, hình ảnh và cleanup. Khi chưa dựng/chạy trong Unreal, điền NOT_RUN hoặc NOT_OBSERVED theo mẫu, không đưa bảng kỳ vọng trên thành kết quả nghiệm thu thực tế.

## 7. Các hàm nền: kiểm tra, đọc và so sánh

Phần dưới là đặc tả nối Blueprint, không phải mã có thể dán vào C++ để biên dịch. Mỗi hàm có đầu vào, đầu ra và thứ tự xử lý; đặt tên tương ứng trong Blueprint để người khác có thể lần theo. Các vòng lặp đều có số phần tử cố định. Không chèn Delay, tác vụ bất đồng bộ hoặc mở giao diện modal giữa bước kiểm tra và ghi.

### 7.1. ValidatePreset: từ chối yêu cầu sai trước setter

`ValidatePreset(P) -> bOK, Reason`:

1. Với mỗi Float x cần xét, yêu cầu `x == x` và `Abs(x) <= 1000000`. Điều kiện đầu loại NaN; điều kiện sau loại giá trị vô hạn và quá lớn trước kiểm tra miền.
2. Kiểm tra RGB của cả hai màu thuộc [0, 1]; alpha gần 1 với epsilon 0.0001.
3. Coverage thuộc [0, 1], Roughness thuộc [0.10, 0.90].
4. Metallic phải gần 0 hoặc gần 1 với epsilon trên, không chấp nhận 0.3 trong fixture này.
5. PresetId phải là Default hoặc Pottery và toàn bộ payload phải khớp bản ghi tương ứng. Giao diện không có chế độ chỉnh tay.
6. Nếu sai, trả Reason có tên trường; không clamp âm thầm và không ghi một trường nào.

### 7.2. EqualLocal và ReadAll

`EqualLocal(X, Y)` so sánh từng thành phần RGBA của hai màu và ba scalar bằng `Abs(a-b) <= 0.0001`, sau khi cả hai phía vượt qua kiểm tra số hữu hạn và miền. Không dùng tên preset thay cho giá trị; không dùng equality trực tiếp trên float cho số đọc lại.

`ReadAll() -> ST_DeskReadback` có thứ tự:

```text
RefA = MeshA.GetMaterial(0)
RefB = MeshB.GetMaterial(0)
RefC = MeshC.GetMaterial(0)

Nếu MID_A hoặc MID_B không hợp lệ:
    bRefsValid = false; không gọi getter trên tham chiếu lỗi
Ngược lại:
    ValuesA.BodyTint = MID_A.GetVectorParameterValue(BodyTint)
    ValuesA.AccentTint = MID_A.GetVectorParameterValue(AccentTint)
    ValuesA.AccentCoverage = MID_A.GetScalarParameterValue(AccentCoverage)
    ValuesA.SurfaceRoughness = MID_A.GetScalarParameterValue(SurfaceRoughness)
    ValuesA.SurfaceMetallic = MID_A.GetScalarParameterValue(SurfaceMetallic)
    Thực hiện cùng năm phép đọc trên MID_B
    bRefsValid = mọi mesh/MID/collection còn hợp lệ

GlobalMix = GetScalarParameterValue(
    Collection = SessionCollection,
    ParameterName = ExhibitTintMix,
    WorldContext = self trong BP_InstanceDesk)
```

Có hai họ node dễ nhầm: getter/setter trên **Target là MID** và getter/setter trên **Collection là MPC**. Kéo dây từ biến MID để tìm node local; chọn node có pin Collection cho giá trị chung. Không dùng một sơ đồ có hai node trùng nhãn mà giấu các pin nhận diện.

API của MID cung cấp getter scalar/vector và setter tương ứng; getter số không có cờ thành công riêng cho việc tìm tên. Vì vậy “đọc được 0” không tự chứng minh parameter tồn tại, nhất là Metallic mặc định bằng 0. Hợp đồng tên và kiểm tra schema thủ công của Material cha là điều kiện bắt buộc. Xem [UMaterialInstanceDynamic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Materials/UMaterialInstanceDynamic?application_version=5.5).

Giá trị collection cũng phải được đọc trong đúng world. API thư viện vật liệu có world context và đầu vào collection; không đọc một collection khác cùng tên hiển thị. Tài liệu [GetScalarParameterValue của thư viện vật liệu](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UKismetMaterialLibrary/GetScalarParameterValue?lang=en-US) làm rõ phạm vi phép đọc này.

### 7.3. CheckOwnership và CheckExpected

`CheckOwnership(Raw)` trả false nếu có bất kỳ điều kiện nào:

- Mesh hoặc MID không hợp lệ, MID_A bằng MID_B, hay hai MID bằng một trong các source MIC.
- RefA khác MID_A hoặc RefB khác MID_B sau khi khởi tạo.
- RefC khác OriginalC; bàn thử không được đổi slot đối chứng.
- Bất kỳ giá trị đọc nào không hợp lệ theo miền của hợp đồng.

`CheckExpected(Raw, ExpA, ExpB, ExpMix)` gọi CheckOwnership rồi so cả năm giá trị A/B với expected và GlobalMix với ExpMix bằng epsilon. Không đọc một MID đã bị tháo khỏi slot rồi kết luận mesh vẫn đúng: kiểm tra tham chiếu slot phải diễn ra cùng lần chụp.

Với C, hợp đồng runtime chỉ chứng minh **slot vẫn là OriginalC** và collection dùng chung đang có giá trị nào. Năm giá trị local của C được xác nhận từ cấu hình MIC trong editor, không nằm trong phép đọc MID. Đánh giá hình của C là một bước nghiệm thu riêng. Phạm vi bằng chứng hẹp nhưng trung thực tốt hơn một bảng “PASS tất cả” không có phép đo tương ứng.

### 7.4. EnterFault và Publish

`EnterFault(Code, Raw)` đặt Stage = Fault, giữ FaultCode và LastRawReadback, dừng timer audit, tăng Revision một lần khi chuyển từ trạng thái không Fault. Sau đó gọi Publish. Không gọi setter để “sửa hộ” trong hàm này. Một lỗi sau ba setter có thể để lại trạng thái dở dang; snapshot phải giữ phần đã quan sát được.

`Publish` tạo ST_DeskSnapshot từ dữ liệu hiện có và phát Event Dispatcher `OnSnapshot`. Controller nhận struct, cập nhật CachedRevision và gọi Widget.PresentSnapshot. Khi Ready, snapshot chứa lần ReadAll vừa xác nhận; khi Fault, ghi rõ raw cuối cùng, không hiển thị expected như thể đó là readback. Khi Closed, giữ báo cáo cleanup và khóa điều khiển.

## 8. Blueprint khởi tạo và đường lệnh đầy đủ

### 8.1. Luồng tổng thể

```mermaid
flowchart TD
    A[Controller BeginPlay] --> B[Đếm đúng một bàn thử]
    B -->|Sai| C[Hiện lỗi cấu hình và không tạo MID]
    B -->|Đúng| D[Tạo readout và bind snapshot]
    D --> E[Boot kiểm tra asset slot và schema gate]
    E -->|Sai| F[Fault không nhận lệnh sửa]
    E -->|Đúng| G[Lưu material gốc và collection gốc]
    G --> H[Tạo MID A rồi MID B]
    H --> I[Kiểm tra MID riêng và slot đã gán]
    I -->|Sai| F
    I -->|Đúng| J[Áp Default và đọc lại toàn bộ]
    J -->|Sai| F
    J -->|Đúng| K[Ready và khởi động audit hữu hạn]
    K --> L[Nhận lệnh với Revision hiện tại]
    L --> M[Kiểm tra quyền sở hữu và expected]
    M -->|Lệch| F
    M -->|Khớp| N[Thực hiện đúng phạm vi lệnh]
    N --> O[Đọc lại và so cả target lẫn đối chứng]
    O -->|Sai| F
    O -->|Đúng| K
    K --> P[Đóng hoặc hết số lần audit]
    F --> P
    P --> Q[Cleanup có kiểm tra xung đột]
    Q --> R[Closed và báo mức xác nhận]
```

### 8.2. Controller BeginPlay: chủ thể duy nhất bắt đầu phiên

Trong BP_MuseumPC:

1. Gọi Get All Actors of Class với BP_InstanceDesk. Nếu số lượng khác 1, hiện thông báo qua một readout tối thiểu và dừng; không chọn đại phần tử đầu.
2. Gán DeskRef, tạo WBP_DeskReadout với Owning Player là self, Add to Viewport.
3. Bind event nhận `DeskRef.OnSnapshot` vào hàm trình bày, không gọi ngược một lệnh thay material từ event này.
4. Lưu View Target hiện tại, Set View Target with Blend sang DeskRef với Blend Time 0; camera đang active là Camera Component của bàn.
5. Gọi `DeskRef.InitializeDesk(self)`. Actor không tự khởi tạo trong BeginPlay, tránh hai nơi cùng bắt đầu.
6. Chỉ nhận phím khi DeskRef tồn tại. Nếu init lỗi, vẫn cho phím X gọi đóng để thu hồi phần đã tạo.

Để dựng input không phụ thuộc cấu hình Enhanced Input của dự án, dùng các sự kiện Keyboard trên Player Controller cho đúng các phím dưới đây, nhánh Pressed, không dùng Released. Không có UMG nút bấm lấy focus; widget là readout thuần. Đặt Input Mode Game Only, không chiếm phím bằng một widget khác trong fixture. Khi PIE ở chế độ có cửa sổ, người học cần đưa focus vào viewport.

| Phím | Hàm gọi trên DeskRef |
|---|---|
| 1 | RequestSelect(A, CachedRevision) |
| 2 | RequestSelect(B, CachedRevision) |
| Q | RequestPreset(Default, CachedRevision) |
| W | RequestPreset(Pottery, CachedRevision) |
| R | RequestPreset(Default, CachedRevision), ghi intent ResetLocal |
| G | RequestGlobalToggle(CachedRevision) |
| H | RequestCapture(CachedRevision), chỉ đọc |
| X | RequestClose(UserClose) |

Không dùng phím Esc cho Close vì Editor có thể dùng nó để dừng PIE trước khi đường đóng chủ động hoàn tất. CachedRevision đến từ snapshot gần nhất, không do controller tự tăng dự đoán.

### 8.3. InitializeDesk: chỉ một lần

Đầu vào Controller phải hợp lệ, Stage phải là Boot và chưa có ControllerOwner. Nếu gọi lần nữa, từ chối với thông báo, không tạo thêm MID. Có biến editor `bSchemaAudited` mặc định false; người dựng chỉ bật sau khi đối chiếu năm parameter, collection và parent theo checklist. Biến này là **lời xác nhận thủ công**, không được mô tả như kiểm tra schema tự động.

Preflight tiếp theo:

- Ba component tồn tại, có Static Mesh và GetNumMaterials bằng 1.
- SourceBase, SourcePottery và SessionCollection được gán chính xác.
- Slot A/B đang là SourceBase, slot C đang là SourcePottery.
- Read collection trong world hiện tại cho kết quả gần 0. Nếu không, dừng với `UnexpectedInitialGlobal`; không đặt 0 để che xung đột.
- Stage chưa từng rời Boot. Không cho một instance bàn thử được “khởi động lại” bằng cùng hàm sau Fault.

Lưu OriginalA/B/C và OriginalMix trước khi thay slot. Gán ExpectedA/B = Default, ExpectedMix = OriginalMix; gán ControllerOwner và bOwnCollection = true sau preflight thành công. Không có setter MPC ở bước này.

Trên **MeshA**, gọi node `Create Dynamic Material Instance`, Element Index = 0, Source Material = SourceBase, Optional Name = MuseumLabel_A. Lưu Return Value vào MID_A. Xác nhận Is Valid và MeshA.GetMaterial(0) bằng MID_A rồi đặt bOwnA = true. Làm tương tự với MeshB và tên MuseumLabel_B. Nếu A thành công nhưng B lỗi, EnterFault; không tạo B lặp vô hạn.

Phải chọn biến thể node có Target là mesh component. Node thư viện tạo MID độc lập không đồng nghĩa slot đã nhận MID. Tài liệu API nêu trường hợp Element Index không hợp lệ có thể trả null và không thay material; vì vậy kiểm tra return và đọc lại slot là hai việc riêng. Xem [CreateDynamicMaterialInstance của UPrimitiveComponent](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/CreateDynamicMaterialInstance?application_version=5.5).

Sau khi xác nhận MID_A khác MID_B, gọi `WriteLocal(MID_A, Default)` rồi `WriteLocal(MID_B, Default)`. ReadAll, CheckExpected với Default/Default/0. Nếu đạt, Stage = Ready, Revision = 1, PulseCount = 0, Publish rồi tạo timer audit theo mục 9. Nếu không đạt, EnterFault(`BootReadbackMismatch`, Raw). Chỉ chữ Ready sau bước này mới có nghĩa là cấu hình số và slot đã được đọc lại; hình ảnh vẫn chưa được nghiệm thu.

### 8.4. WriteLocal: chỉ năm setter, không quản lý trạng thái

Tạo function nội bộ `WriteLocal(TargetMID, P)`. Chỉ InitializeDesk và RequestPreset được gọi hàm này; bản thân hàm không tự tìm mesh hoặc tự tạo MID.

```text
TargetMID.SetVectorParameterValue(BodyTint, P.BodyTint)
TargetMID.SetVectorParameterValue(AccentTint, P.AccentTint)
TargetMID.SetScalarParameterValue(AccentCoverage, P.AccentCoverage)
TargetMID.SetScalarParameterValue(SurfaceRoughness, P.SurfaceRoughness)
TargetMID.SetScalarParameterValue(SurfaceMetallic, P.SurfaceMetallic)
```

Setters không trả một giao dịch gồm năm trường. Thứ tự trên được giữ để người đọc dễ theo dấu, nhưng không hứa rằng hệ thống khác sẽ thấy một cập nhật nguyên tử nhiều giá trị. Fixture một người ghi, không có callback gọi setter giữa chuỗi; lỗi vẫn phải đọc lại và báo rõ.

### 8.5. GuardRequest: cổng chung trước các lệnh

`GuardRequest(ExpectedRevision) -> bAllowed, RawBefore`:

1. Stage phải là Ready; Closed/Fault/Busy đều không nhận lệnh thay đổi.
2. ExpectedRevision phải bằng Revision. Nếu lệch, chỉ trả snapshot hiện tại và `StaleRequest`; không ghi, không tự phát lại.
3. ReadAll và CheckExpected với trạng thái đã xác nhận gần nhất.
4. Nếu quyền sở hữu hoặc giá trị lệch, EnterFault(`ExternalDrift`, RawBefore).
5. Chỉ khi cả ba điều kiện đạt mới cho lệnh tiếp tục.

### 8.6. RequestSelect: đổi lựa chọn không đổi material

GuardRequest thành công, kiểm tra enum chỉ là A hoặc B. Đặt Selection, tăng Revision rồi Publish với RawBefore. Không gọi WriteLocal, CreateDynamicMaterialInstance, SetMaterial hoặc setter MPC. Chọn A không “làm mới” material của A; nó chỉ đổi đích cho lệnh sau.

Nếu chọn lại chính A, trả snapshot không tăng Revision; ghi `NoSelectionChange`. Quy tắc nhỏ này giúp người học phân biệt lệnh không làm gì với một lần ghi thành công.

### 8.7. RequestPreset: thay đúng một đối tượng

Sau GuardRequest:

1. Từ PresetId chọn bản ghi cố định; ValidatePreset trước mọi setter.
2. Xác định TargetMID theo Selection hiện tại. Chụp ExpectedA/B và ExpectedMix cũ để lập kỳ vọng.
3. Đặt Stage = Busy; gọi WriteLocal đúng một lần cho target.
4. ReadAll. Nếu target A, so A với preset mới, B với ExpectedB cũ, GlobalMix với ExpectedMix cũ và slot C vẫn OriginalC. Nếu target B thì đối xứng.
5. Nếu khớp, cập nhật chỉ Expected của target, Stage = Ready, tăng Revision, Publish RawAfter.
6. Nếu không khớp, EnterFault(`LocalReadbackMismatch`, RawAfter); không ghi nhận preset đã đạt.

Nút R dùng cùng đường này với Default. Nếu target đã đúng Default, vẫn có thể chọn trả `NoLocalChange` trước WriteLocal sau khi GuardRequest đã xác nhận. Fixture chọn cách tối giản này: không setter, không tăng Revision khi toàn bộ local đã bằng dữ liệu yêu cầu. Cấm chỉ so PresetId rồi bỏ qua các giá trị.

### 8.8. RequestGlobalToggle: đổi toàn cảnh nhưng không sửa local

GuardRequest thành công, tính NewMix = 1 nếu ExpectedMix gần 0, ngược lại NewMix = 0 nếu ExpectedMix gần 1. Giá trị khác hai đầu mút phải Fault vì không thuộc trạng thái hợp đồng.

Đặt Busy, gọi **Set Scalar Parameter Value thuộc Material Collection** với Collection = SessionCollection, Parameter Name = ExhibitTintMix và Parameter Value = NewMix. World context lấy từ actor bàn thử. Không đưa MID_A vào đường node này.

ReadAll sau setter. Điều kiện chấp nhận: GlobalMix gần NewMix; cả năm local A/B vẫn bằng expected cũ; ba tham chiếu slot không đổi. Thành công mới gán ExpectedMix, tăng Revision và trở về Ready. Thất bại báo `GlobalReadbackMismatch`, không tự toggle thêm lần nữa để “đảo lại”.

Do phép nhân ở Material cha, hình của cả A/B/C **được kỳ vọng** thay đổi khi GlobalMix từ 0 sang 1. Getter BodyTint trên MID_A vẫn giữ màu cũ là kết quả đúng: nó đọc tham số local, không đọc màu đã nhân trong shader.

### 8.9. RequestCapture: ghi bằng chứng mà không tạo tác dụng phụ

Sau GuardRequest, Publish RawBefore với nhãn `CaptureRequested`, không tăng Revision và không sửa bất kỳ tham số nào. Người học ghi snapshot vào phiếu nghiệm thu hoặc chụp readout cùng viewport. Đây là một yêu cầu thu thập bằng chứng thủ công, không có chức năng tự lưu ảnh hay tự chứng nhận hình.


## 9. Audit hữu hạn và hoàn nguyên có kiểm tra xung đột

### 9.1. Timer chỉ kiểm tra, không liên tục ghi lại preset

Sau khi Ready, Set Timer by Event với Time = 0.5 giây theo thời gian game, Looping bật và lưu handle. Event `AuditPulse` chỉ làm:

1. Nếu không Ready, Clear and Invalidate Timer by Handle rồi trả về.
2. Tăng PulseCount; ReadAll và CheckExpected.
3. Nếu lệch, EnterFault(`AuditDrift`, Raw) và không có setter.
4. Nếu đúng, Publish; khi PulseCount đạt 240, gọi RequestClose(`AuditBudgetReached`).

Giới hạn này làm phiên tự kết thúc sau tối đa 240 lượt audit đã gọi. Khoảng 120 giây game là lịch danh nghĩa của timer, **không phải số giây thực đo được**; pause và lịch cập nhật có thể ảnh hưởng thời điểm callback. Timer không phải công cụ đo hiệu năng, không chứng minh tốc độ render và không tạo quyền ghi độc quyền trên MPC.

Một writer ngoài hợp đồng có thể ghi rồi hoàn nguyên giữa hai lần audit nên không bị phát hiện. Vì vậy “không thấy drift” chỉ có nghĩa mẫu kiểm tra khớp tại các thời điểm đọc. Điều kiện một người ghi vẫn phải được bảo đảm trong thiết kế level.

### 9.2. RequestClose: trả lại cái mình còn sở hữu

RequestClose được chấp nhận từ Boot, Ready hoặc Fault. Nếu bCloseStarted đã true, trả báo cáo đóng hiện có; không chạy lại các setter. Đầu hàm đặt bCloseStarted = true, chặn input thay đổi và dừng timer.

Với từng mesh A/B, áp quy tắc riêng:

```text
Nếu không có MID do phiên tạo:
    báo NotAcquired, không SetMaterial
Nếu mesh không còn hợp lệ:
    báo Unavailable, không dereference
Nếu GetMaterial(0) khác MID của phiên:
    báo ForeignSlotRetained, không ghi đè material hiện tại
Nếu GetMaterial(0) vẫn là MID của phiên:
    SetMaterial(0, OriginalMaterial)
    đọc GetMaterial(0) để xác nhận bằng OriginalMaterial
    nếu khác: báo RestoreReadbackMismatch
```

C không có đường SetMaterial trong toàn bộ fixture, kể cả cleanup. Nếu C bị thay bên ngoài, báo lệch đối chứng; không “sửa” một thứ bàn thử chưa từng sở hữu.

Với collection: chỉ xét khi bOwnCollection true và collection/world còn hợp lệ. Đọc CurrentMix. Nếu nó không gần ExpectedMix, báo `ForeignCollectionRetained`, giữ nguyên để tránh ghi đè trạng thái ngoài hợp đồng. Nếu khớp và khác OriginalMix, setter về OriginalMix rồi đọc lại để xác nhận; nếu đã bằng OriginalMix, ghi `AlreadyOriginal` và không setter. Nếu đọc lại sai, giữ chi tiết `CollectionRestoreMismatch`.

Sau các bước có thể thực hiện, đặt Stage = Closed, Publish báo cáo từng tài nguyên. Chỉ xóa tham chiếu MID_A/B sau khi đã giữ thông tin chẩn đoán cần thiết; không cần và không hứa “xóa ngay khỏi bộ nhớ”. Không lưu MID thành asset, không sửa SourceBase hoặc SourcePottery.

Controller tháo binding OnSnapshot sau snapshot Closed cuối, khóa phím thay đổi. Nếu View Target hiện tại vẫn là DeskRef và View Target trước phiên còn hợp lệ, trả lại target cũ; nếu bên khác đã đổi camera, giữ nguyên và báo rõ. Có thể giữ readout Closed cho người học chép bằng chứng, không bắt buộc gỡ widget ngay.

### 9.3. EndPlay không phải đường nghiệm thu chính

Trong EndPlay, yêu cầu cùng logic thu hồi theo kiểu best effort nếu các đối tượng cần thiết còn truy cập được, không tạo timer mới và không khởi động lại phiên. Nếu world đang hủy và không đọc lại được, ghi mức `CleanupRequested_NotVerified`, không tuyên bố hoàn nguyên đã đạt.

Thử đóng chủ động bằng X khi world còn hoạt động để kiểm tra phục hồi. Đừng chỉ dừng PIE rồi kết luận material runtime đã được hoàn nguyên đúng. Việc các đối tượng runtime biến mất khi phiên kết thúc khác với việc Blueprint đã thực hiện và xác nhận đường cleanup của nó.

## 10. Nghiệm thu kỹ thuật: dữ liệu, tham chiếu và hình ảnh

### 10.1. Điều kiện trước khi thử

Người học phải hoàn tất schema audit: tên/kiểu parameter đúng, hai MIC có parent/checkbox đúng, collection chỉ có scalar của bài, UV và material slot đã kiểm tra. Với màu, đối chiếu trường số tuyến tính thay vì tên màu trong mô tả. Lưu phiên bản engine, map, cấu hình camera và phơi sáng dùng để thử.

Trong ReadAll, tách `ValidateLocalDomain` khỏi `ValidatePreset`: hàm đầu chỉ kiểm tra miền các trường số, dùng cho raw không có PresetId; hàm sau còn kiểm tra tên và payload của hai bản ghi yêu cầu. Không buộc raw getter phải tự biết tên preset.

Các phép GetMaterial/SetMaterial dùng index cụ thể. Tài liệu [UPrimitiveComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5) phân biệt lấy material của một element và gán material cho element đó. Trong fixture, bằng chứng slot là tham chiếu ở index 0, không phải tên actor hay thumbnail của asset.

### 10.2. Ma trận ca thử

Mỗi ca cần một dòng kết quả thực tế riêng; cột cuối bên dưới là **kỳ vọng**, không phải kết quả đã chạy. Các ca phá cấu hình thực hiện trên bản sao level thử nghiệm hoặc hoàn nguyên đầu vào trước phiên kế tiếp. Không chọc trực tiếp vào state của phiên đang dùng làm báo cáo chuẩn.

| Mã | Thao tác / đầu vào | Điều kiện chấp nhận cần kiểm chứng |
|---|---|---|
| T01 | Khởi động fixture đúng | Ready; A/B Default; GlobalMix = 0; A/B dùng MID khác nhau; C giữ MIC |
| T02 | Nhấn 2 rồi 1 | Chỉ Selection đổi; tham chiếu và năm giá trị của cả hai MID không đổi |
| T03 | Chọn A, nhấn W | A khớp đủ bộ Pottery; B vẫn Default; GlobalMix vẫn 0; Cslot không đổi |
| T04 | Chọn B, nhấn W, sau đó Q | B lần lượt Pottery rồi Default; A giữ kết quả trước đó |
| T05 | Chọn A, nhấn R | A trở về Default; B không đổi; không sửa collection |
| T06 | Từ trạng thái đã xác nhận, nhấn G | GlobalMix từ 0 thành 1; local A/B và cả ba slot không đổi |
| T07 | Nhấn G lần nữa | GlobalMix về 0; không tạo MID mới; local giữ nguyên |
| T08 | Khi GlobalMix = 1, nhấn R cho A | A Default nhưng GlobalMix vẫn 1; hình không bị hiểu nhầm là “chưa reset” |
| T09 | Nhấn H hai lần | Snapshot được trình bày; không setter và không đổi Revision |
| T10 | Gửi thử request có Revision cũ | StaleRequest; không thay tham số, không tự phát lại |
| T11 | Cho A/B cùng trỏ một MID trong bản lỗi có chủ đích | CheckOwnership phát hiện; Fault; không báo độc lập đạt |
| T12 | Đổi slot A bằng một material ngoài fixture | Audit/guard phát hiện drift; đóng không ghi đè slot ngoài đó |
| T13 | Một Blueprint thử đổi MPC sang 0.5 | Audit/guard phát hiện lệch; Fault; đóng giữ giá trị xung đột, báo rõ |
| T14 | SourceBase thiếu hoặc slot không đúng index | Boot thất bại trước áp preset; không che bằng fallback im lặng |
| T15 | Đổi tên một parameter nhưng chưa cập nhật hợp đồng | Schema audit không được thông qua; getter 0 không được dùng để chứng nhận |
| T16 | Gọi InitializeDesk lần hai | Bị từ chối; MID cũ không bị thay và không tăng số tài nguyên |
| T17 | Đặt hai bàn thử trong map | Controller báo sai số lượng; không chọn đại một bàn để ghi MPC |
| T18 | Chờ tới giới hạn 240 audit callback | Closed theo AuditBudgetReached; không có timer ghi tiếp sau đóng |
| T19 | Đóng X rồi gọi Close lần nữa | Cleanup không lặp setter; trả cùng báo cáo đóng |
| T20 | Đóng khi slot/collection vẫn thuộc phiên | Đọc lại material gốc và mix gốc đạt; mức hình ảnh vẫn ghi riêng |
| T21 | Quan sát A/B/C khi mix 0 rồi 1 | Cũng một camera/phơi sáng; cả ba nhận lớp nhân màu; chữ đối chứng không nhận |
| T22 | Quan sát dải tại coverage 0.25 rồi 0.40 | Ranh giới thay theo UV của target; không dịch theo vị trí world |

### 10.3. Phiếu bằng chứng không trộn các cấp độ

Dùng mẫu sau cho từng ca, không gộp một câu “mọi thứ ổn”:

```text
CaseId:
EngineVersion / Map:
Precondition:
Input:
ExpectedSelection / Revision:
ObservedSlotRefs:
ObservedA:
ObservedB:
ObservedGlobalMix:
ObservedCSlot:
NumericReadback: NOT_RUN | PASS | FAIL
OwnershipReadback: NOT_RUN | PASS | FAIL
VisualInspection: NOT_OBSERVED | PASS | FAIL
CleanupReadback: NOT_RUN | PASS | FAIL | PARTIAL
FaultCode / Notes:
```

Một ảnh nhìn gần giống không thay thế getter. Getter đúng không chứng minh material đã gắn vào mesh. Slot và getter đúng không chứng minh camera đang thấy mặt trước, ánh sáng phù hợp hoặc shader đã hiển thị như mong muốn. Kết luận chỉ rộng bằng bằng chứng đã thu được.

Nếu chỉ xây được đồ thị trên giấy, cả NumericReadback và OwnershipReadback phải là NOT_RUN. Bài viết này không chứa kết quả chạy, số draw call, thời gian GPU, mức dùng bộ nhớ hay khẳng định biên dịch thành công.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Hậu quả | Sửa và kiểm chứng |
|---|---|---|---|
| Đổi A làm B đổi dù Selection là A | MID_A và MID_B cùng trỏ một đối tượng; hai tên biến không tạo hai instance | Preset riêng ghi đè cả B, làm đối chứng độc lập không còn giá trị | Sai: gán Return Value của A cho cả hai biến → Đúng: tạo trên từng mesh một lần, lưu riêng và kiểm tra MID_A khác MID_B cùng hai slot |
| Áp Pottery cho A nhưng C cũng đổi màu riêng | Đưa BodyTint vào collection hoặc dùng setter Collection cho yêu cầu local | Mẫu tĩnh bị tác động ngoài yêu cầu; không thể quy kết thay đổi cho A | Giữ BodyTint trên MID của target; MPC chỉ có ExhibitTintMix. Thử local với mix cố định, so cả local B và slot C trước/sau |
| Gọi setter nhưng màu/roughness không đổi | Sai tên parameter, sai kiểu hoặc chọn nhầm họ node MID/MPC | Yêu cầu không đến tham số dự định; getter trả 0 có thể khiến báo cáo nhầm là hợp lệ | Đối chiếu tên/kiểu trong graph, pin Target hoặc Collection và bảng hợp đồng; chạy lại schema audit trước phiên mới, không dùng giá trị 0 làm cờ tìm thấy |
| Getter MID_A khớp Pottery nhưng tấm A vẫn giữ hình cũ | MID được tạo độc lập hoặc slot đã bị thay sau init | Readout mô tả đối tượng không còn được mesh dùng, nên PASS số không chứng minh hiển thị | Kiểm tra biến thể tạo MID trên component và GetMaterial(0) bằng MID_A; khi slot lệch phải Fault, không thêm setter lặp vào MID đã bị tháo |
| Một tấm không thấy dù slot và số đọc đúng | Mặt trước, rotation, scale hoặc camera không khớp hợp đồng quad | Người học sửa material để bù lỗi hình học rồi đánh giá sai phép thử màu | So normal +X, scale không âm và camera nhìn mặt trước; sửa fixture trước, không bật Two Sided chỉ để che nguyên nhân |
| Dải đảo chiều | U của UV0 bị đảo | Bố cục sai | Kiểm tra UV, không đảo màu để bù |
| Đổi preset còn roughness cũ | Chỉ ghi vài trường | Trạng thái lai | Ghi đủ năm trường và đọc lại |
| MIC con không nhận cha | Override bật | Kế thừa bị chặn | So checkbox và parent; tắt override khi muốn nhận cha |
| Readout còn số cũ | Widget tự giữ expected | Báo cáo sai | PresentSnapshot từ chủ quản, tách raw với expected |
| Reset A tắt màu toàn phòng | Lệnh local ghi MPC | Tác dụng phụ toàn cục | R chỉ áp Default, G mới đổi collection |
| Chọn lại tạo thêm MID | Tạo trong input/Tick | Tham chiếu biến động | Chỉ tạo trong init; chọn chỉ đổi enum |
| RGB số đúng, ảnh khác | Nhầm tuyến tính với hiển thị | Kết luận sai | Tách shader input, lighting và hiển thị |
| Static switch không đổi | Dùng scalar setter cho cấu trúc | Đường điều khiển sai | Chọn loại parameter phù hợp, không hứa đổi topology |
| Sau Close, material do bên khác vừa gán bị mất | Restore OriginalMaterial mà không so tham chiếu slot hiện tại | Cleanup ghi đè tài nguyên phiên không còn sở hữu và làm mất dấu xung đột | Chỉ SetMaterial khi GetMaterial(0) vẫn bằng MID của phiên; nếu khác, giữ slot và báo ForeignSlotRetained trong kết quả riêng của mesh |
| MPC bị kéo về mặc định dù một bên khác đã đổi mix | Nhiều writer cùng ghi hoặc cleanup đặt 0 vô điều kiện | Trạng thái chung dao động, người nhận không biết giá trị nào phản ánh yêu cầu cuối | Thiết kế một chủ ghi; Close đọc current rồi so expected, chỉ hoàn nguyên khi còn khớp; lệch thì giữ giá trị và báo ForeignCollectionRetained |

Không thêm setter vào Tick để che drift. Cách đó có thể làm hình đúng trong vài khung nhưng không sửa quyền sở hữu và khiến bằng chứng khó hiểu hơn.

## 12. Bài thực hành

Sáu bài độc lập, không mang kết quả bài trước sang bài sau. Bài 1–2 luyện phân loại và tính toán; bài 3–4 phân tích trạng thái/bằng chứng; bài 5–6 xử lý thay hợp đồng và tổng hợp bàn giao. Mỗi bài dùng một phiên sạch với đúng dữ kiện riêng. Viết câu trả lời trước khi mở đối chiếu.

### Bài 1: phân loại phạm vi

Màu nhãn từng hiện vật cần lưu trước; khách đổi roughness riêng khi chạy; cả phòng cùng pha ánh màu; tham số cần xếp nhóm màu/bề mặt. Phân loại vào Material cha, MIC, MID, MPC hoặc nhóm editor. Nêu tác dụng phụ nếu phân loại sai.

### Bài 2: tính màu

Với Pottery, coverage 0.40, tính LocalColor và BaseColor tại U = 0.20, U = 0.80 khi mix = 0 và mix = 1. Vì sao số này không phải RGB screenshot?

### Bài 3: lần theo thao tác

Từ init sạch: chọn A, áp Pottery, bật global, chọn B, áp Pottery, ResetLocal B. Nêu Selection, local A/B, mix cuối, số MID được tạo và slot C. R có tạo MID mới không?

### Bài 4: đọc đúng nhưng không hiển thị

Getter MID_A khớp Pottery nhưng MeshA.GetMaterial(0) là MI_MuseumBase. Kiểm thử đánh dấu PASS vì readout đã đổi. Thiếu bằng chứng nào? Stage nào đúng? Cần sửa gì; thêm getter có đủ không?

### Bài 5: thay giá trị và thay hợp đồng

Pottery không override Metallic. Người biên tập đổi Metallic ở MI_MuseumBase thành 1, đồng thời đổi BodyTint thành LabelBody ở Material cha. Phân biệt tác động và nêu các kiểm tra MIC/Blueprint/schema trước phiên mới.

### Bài 6: cleanup khi có xung đột

Phiên đã đặt mix = 1 nhưng bên khác đổi thành 0.5. A còn MID_A, B đã nhận material ngoài; C vẫn OriginalC. OriginalMix là 0 và các đối tượng đều còn hợp lệ. Thiết kế phiếu Close gồm bốn dòng A/B/C/MPC với điều kiện quyền sở hữu, hành động, kết quả đọc lại cần có và mã báo cáo. Viết thêm hai tiêu chí Given–When–Then cho nhánh A còn sở hữu và nhánh MPC đã xung đột; nêu Closed có nghĩa mọi thứ đã hoàn nguyên không. Không bổ sung chức năng giành lại quyền ghi.

<details>
<summary>Đáp án và giải thích bài tập</summary>

**Bài 1.** Công thức thuộc Material cha; cấu hình lưu trước thuộc MIC; thay riêng runtime thuộc MID; pha toàn phòng thuộc MPC; nhóm là tổ chức editor. Đưa roughness riêng vào MPC làm những material tham chiếu nó nhận cùng dữ liệu. Nhóm editor không tạo instance runtime.

**Bài 2.** U = 0.20 ở dải, LocalColor = (0.90, 0.80, 0.50); U = 0.80 ở thân, LocalColor = (0.65, 0.20, 0.12). Mix 0 giữ các số đó. Mix 1 cho dải (0.45, 0.60, 0.50), thân (0.325, 0.15, 0.12). Không giá trị nào bị Saturate đổi. Đây là Base Color trước chiếu sáng và hiển thị, không phải pixel cuối.

**Bài 3.** Selection B, A Pottery, B Default, mix 1. Có hai MID tạo lúc init; R không tạo mới. C vẫn MI_MuseumPottery. Reset chỉ áp năm trường Default lên target, không sửa collection hay source MIC.

**Bài 4.** Thiếu xác nhận slot đang trỏ MID_A. CheckOwnership phải đưa hệ thống vào Fault. Kiểm tra biến thể node tạo MID trên component và writer có thay slot không. Getter thêm trên MID bị tháo khỏi slot không nối lại vật liệu với mesh; sửa đường gán rồi thử phiên sạch.

**Bài 5.** Metallic là thay giá trị kế thừa nên con nhận theo nếu không override. Đổi BodyTint là thay giao diện tên. Kiểm tra parent/checkbox; cập nhật tên trong getter/setter, bảng hợp đồng và mapping preset; audit lại graph rồi mới bật schema gate. Getter cũ trả 0 không chứng minh hợp đồng mới đúng.

**Bài 6.** Phiếu thiết kế cần phân biệt tài nguyên được hoàn nguyên với tài nguyên cố ý giữ nguyên:

| Tài nguyên | Điều kiện và hành động Close | Bằng chứng / kết luận dự kiến |
|---|---|---|
| A | Slot còn MID_A nên SetMaterial về OriginalA đúng một lần | Đọc slot bằng OriginalA mới xác nhận phục hồi; nếu lệch, RestoreReadbackMismatch |
| B | Slot khác MID_B nên không setter | Giữ material ngoài, báo ForeignSlotRetained; không tuyên bố B đã phục hồi |
| C | Chỉ đối chiếu slot với OriginalC; không có quyền ghi | Ghi đối chứng giữ nguyên, không bịa một lần restore C |
| MPC | Current 0.5 khác ExpectedMix 1 nên không setter về OriginalMix 0 | Giữ 0.5 và báo ForeignCollectionRetained |

Given A còn MID_A và OriginalA hợp lệ, When Close lần đầu, Then chỉ gán OriginalA rồi đọc lại slot; gọi Close lần hai không thêm setter. Given collection đang 0.5 còn expected là 1, When Close, Then không ghi collection và báo xung đột. Hai tiêu chí tách biệt chứng minh cleanup không phải lệnh khôi phục mù. Closed chỉ nghĩa đã khóa lệnh và xử lý cleanup theo quyền còn lại; mức hoàn nguyên phải đọc từng dòng. Đây là đáp án thiết kế, không phải kết quả chạy.

</details>

## 13. Câu hỏi tự kiểm tra

1. Cùng cha có làm hai MID đồng bộ override riêng không?
2. Group editor có thay MPC để chia sẻ dữ liệu runtime được không?
3. BodyTint không đổi sau G có chứng minh global setter lỗi không?
4. Getter Metallic trả 0 đã đủ chứng minh tên đúng chưa?
5. Vì sao không tự phát lại request có Revision cũ?
6. Không drift qua 240 lần đọc có chứng minh không có writer khác?
7. Vì sao vẫn cần quan sát C khi slot C không đổi?
8. Kết thúc PIE có chứng minh cleanup đã đạt?

<details>
<summary>Gợi ý đối chiếu tự kiểm tra</summary>

1. Không; mỗi MID giữ override riêng, quan hệ cùng cha không hợp nhất dữ liệu runtime.
2. Không; Group chỉ sắp xếp giao diện, MPC cung cấp giá trị collection theo world.
3. Không; G đổi mix trong công thức, không sửa local BodyTint. Cần đọc mix và kiểm tra slot.
4. Chưa; giá trị 0 không chứng minh tên được tìm thấy. Phải audit tên và kiểu trước.
5. Lựa chọn/trạng thái có thể đã khác ý định ban đầu; trả snapshot mới và chờ yêu cầu chủ động.
6. Không; audit lấy mẫu có thể bỏ lỡ thay đổi giữa hai lần đọc. Một chủ ghi là ràng buộc thiết kế.
7. Slot đúng không chứng minh UV, mặt trước, camera, ánh sáng và graph hiển thị đúng.
8. Không; hủy world khác với đường Close đã restore rồi đọc lại. Thiếu bằng chứng phải ghi chưa xác minh.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi bài chỉ tập trung tái sử dụng vật liệu và bộ tham số.
- [ ] Material cha có đúng năm local parameter, kiểu và tên trùng hợp đồng.
- [ ] MPC chỉ chứa ExhibitTintMix cho lớp phối màu toàn cảnh.
- [ ] MIC gốc ghim Default; MIC con Pottery kế thừa Metallic có chủ đích.
- [ ] Checkbox override và parent chain đã được ghi bằng chứng trong editor.
- [ ] Quad có UV0, mặt trước và đúng một material slot.
- [ ] Hai MID được tạo một lần trong init; tham chiếu khác nhau và gắn đúng slot.
- [ ] C giữ MIC, không có đường runtime thay material của C.
- [ ] Preset là dữ liệu; WriteLocal ghi đủ năm tham số trên đúng target.
- [ ] Giá trị raw được kiểm tra miền; PresetId không thay thế phép đọc số.
- [ ] Guard kiểm tra stage, revision, quyền sở hữu và expected trước lệnh.
- [ ] Widget chỉ trình bày snapshot, không trở thành writer vật liệu.
- [ ] Local reset không sửa collection; global toggle không sửa local.
- [ ] Timer audit có giới hạn và không làm setter định kỳ.
- [ ] Fault giữ raw readback, không tự sửa rồi che mất lỗi.
- [ ] Close chỉ trả tài nguyên còn thuộc phiên, báo riêng các xung đột.
- [ ] Numeric, ownership, visual và cleanup có kết quả riêng theo từng ca.
- [ ] Không ghi PASS cho một ca chưa chạy hoặc chưa quan sát.
- [ ] Không tuyên bố lợi ích hiệu năng khi chưa có phép đo tương ứng.
- [ ] Phiên bản engine và các khác biệt node thực tế được ghi khi người học thử.

## 15. Tài liệu tham khảo

Nguồn dùng đối chiếu cơ chế/API; fixture, bộ số và ma trận thử là thiết kế của bài, chưa được chạy trong engine.

- [Material Instances, 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6): kế thừa, MIC/MID, static parameter.
- [Creating Material Instances, 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6): tạo instance, override và nhóm.
- [Material Parameter Collections, 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-material-parameter-collections-in-unreal-engine?application_version=5.6): collection và Blueprint.
- [CreateDynamicMaterialInstance, 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/CreateDynamicMaterialInstance?application_version=5.5): component, index, source, null.
- [UMaterialInstanceDynamic, 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Materials/UMaterialInstanceDynamic?application_version=5.5): getter/setter local.

Đọc loại Target, kiểu pin và phiên bản tài liệu, không chỉ tên node. Khi bàn giao, tách điều đã chạy, điều chưa quan sát và điều chưa đo; không biến một phép đọc số thành cam kết về toàn bộ hình ảnh.
