# Phân biệt tham chiếu cứng với tham chiếu mềm khi liên kết nội dung

> **Trọng tâm bài học:** Chọn tham chiếu cứng hoặc mềm bằng nội dung bắt buộc, thời điểm cần dùng và đường chứng minh kết quả của đúng lựa chọn. **Nguyên tắc cốt lõi:** Tách địa chỉ đã cấu hình, object đã tải, quyền áp dụng và phần sử dụng đang được giữ; một callback hợp lệ không thay cho kiểm token, identity hoặc bằng chứng phân phối.

## Mục tiêu học tập

Sau bài học, bạn cần có thể:

1. Phân biệt Object Reference, Class Reference, Soft Object Reference và Soft Class Reference bằng loại đích và thời điểm cần sử dụng.
2. Giải thích vì sao một soft reference có đường dẫn khác rỗng chưa chứng minh asset đã tải hoặc có trong bản phân phối.
3. Theo dõi riêng đường dẫn nội dung, object đã resolve, quyền giữ object trong bộ nhớ và instance đã spawn.
4. Dựng đường Blueprint tải mesh hoặc lớp theo yêu cầu, kiểm tra kết quả, loại receipt cũ và giữ reference mạnh trong thời gian thực sự dùng.
5. Đọc Reference Viewer cùng phạm vi tìm kiếm, rồi tách bằng chứng phụ thuộc khỏi quan sát bộ nhớ và bằng chứng cook.
6. Bàn giao một ca thử với đầu vào, snapshot, giới hạn và trạng thái NOT RUN trung thực.

Một bảng danh mục trưng bày có thể biết tên một vật phẩm mà chưa cần giữ toàn bộ mesh, vật liệu và lớp biểu diễn của vật phẩm ấy trong bộ nhớ. Ngược lại, một bộ phận luôn xuất hiện ở màn hình khởi động có thể cần liên kết trực tiếp để tránh một trạng thái chờ không có ích. Chọn reference không bắt đầu bằng câu “soft luôn tốt hơn hard”, mà bằng câu hỏi: nội dung nào bắt buộc, lúc nào cần nó và ai chịu trách nhiệm khi nội dung chưa dùng được?

Bài này xây một bàn thử Unreal Engine tên SoftCatalog. Bạn tạo hai loại liên kết tới cùng nhóm tài nguyên, đọc đồ thị phụ thuộc, rồi thực hiện một đường tải theo yêu cầu có kiểm tra kết quả và đời lựa chọn. Mọi bảng kết quả trong bài là **kết quả mong đợi hoặc suy luận từ hợp đồng**, không phải bằng chứng tác giả đã chạy Unreal, đo bộ nhớ hay đóng gói dự án.

## 1. Bốn câu hỏi trước khi chọn kiểu reference

### 1.1. Asset, class hay instance?

Static Mesh asset mô tả hình học dùng lại; Actor đặt trong Level là instance. Blueprint Actor cung cấp lớp có thể dùng để spawn, không phải chính Actor runtime.

Trước khi nối node, ghi rõ: cần loại đích nào, lúc nào cần, UI làm gì khi chưa có và ai thu hồi phần sử dụng sau đó. Ví dụ: “Danh mục giữ địa chỉ lớp; chọn mục mới tải lớp; trong lúc chờ hiện Đang tải; bàn sở hữu Actor preview và hủy nó khi đổi lựa chọn.”

| Kiểu Blueprint | Đích | Điều chưa được chứng minh |
|---|---|---|
| Object Reference | Object/asset cụ thể | Đúng lựa chọn hiện tại hoặc còn dùng được |
| Class Reference | Lớp phù hợp base class | Đã có instance hoặc dependency của lớp nhỏ |
| Soft Object Reference | Địa chỉ asset/object có kiểu | Asset resident, load thành công hoặc có trong build |
| Soft Class Reference | Địa chỉ lớp có giới hạn base | Lớp đã tải hoặc Actor đã spawn |

Trong bài, property trực tiếp được lưu tới nội dung là ví dụ hard reference. Đừng mở rộng điều đó thành “mọi raw pointer C++ đều được GC theo dõi”. Asset picker/thumbnail giống nhau cũng không làm hard và soft property có cùng ý nghĩa. Ghi kiểu property và đường dẫn, không chỉ tên ngắn.

### 1.2. Chọn bằng nhu cầu

Biểu tượng fallback bắt buộc có thể dùng liên kết trực tiếp. Mesh tùy chọn trong danh mục lớn có thể chỉ cần soft. Nhưng chọn soft tạo thêm trách nhiệm xử lý chờ, lỗi và lifetime; nó không tự tối ưu mọi tình huống.

Khái niệm đích object/class và hard/soft bám [Referencing Assets — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6). Toàn bộ hợp đồng và số liệu SoftCatalog dưới đây là thiết kế riêng của bài.

## 2. Hard reference và chuỗi phụ thuộc

Property hard tới một asset/lớp có thể kéo nội dung phụ thuộc khi owner được tải. Một biến “chỉ để đọc tên cho tiện” vẫn phải được tính vào đồ thị dữ liệu lưu.

```text
BP_CatalogHard
  → BP_AmberShowcase_C
      → SM_Amber
          → M_Amber
```

Đổi liên kết đầu sang soft không viết lại các property hard bên trong lớp preview. Nếu driver hoặc map vẫn có một đường hard khác tới Amber, dependency ấy còn tồn tại.

Sơ đồ trên không đo số byte RAM/GPU, thứ tự render hay thời gian tải. Hard cũng không miễn kiểm đầu vào: property có thể chưa gán; Actor reference có thể không còn dùng được hoặc thuộc phiên khác. Luôn tách dependency nội dung khỏi quyền cập nhật runtime.

## 3. Đường dẫn, object sống và quyền sử dụng

### 3.1. Bốn mốc khác nhau

| Mốc | Bằng chứng cần có |
|---|---|
| Đã cấu hình | Soft property khác null và path đã xác minh |
| Đã resolve/tải | Object/class trả về hợp lệ, đúng kiểu/identity |
| Được áp dụng | Token, kind, path còn khớp lựa chọn đang chờ |
| Đang dùng | Field mạnh/Component/instance giữ phần dùng có owner |

Các mốc có thể xảy ra sát nhau; đừng dựa vào giả định async luôn hoàn tất ở frame sau. Set pending state trước khi mở nguồn callback.

### 3.2. Null, pending và valid

Với soft pointer C++, null nghĩa không cấu hình đích; pending nghĩa chưa trỏ tới object sống nhưng có thể resolve sau; valid/Get ra object chỉ nói tại mốc đó có object. Pending không phải cờ “request đang chạy”.

Trong Blueprint, **Is Valid Soft Object Reference** hỏi giá trị soft khác null, không chứng minh đã load. Sau Completed vẫn kiểm output object và điều kiện tính năng. Hai soft path khác nhau cùng Get=null cũng không trở thành cùng một địa chỉ.

Tra [TSoftObjectPtr API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/CoreUObject/UObject/TSoftObjectPtr?application_version=5.5) và [phép kiểm soft](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValidSoftObjectReference). Trang node hiện phục vụ UE 5.9; đọc tooltip/pin trên engine đang dùng.

### 3.3. Soft khác weak cache

Soft pointer còn mang đường dẫn nội dung để resolve/tải. Weak pointer tới một Actor runtime không có cùng nhiệm vụ. Không dùng soft asset path để tìm lại Actor preview cũ. Soft path còn tồn tại cũng không tự giữ target khỏi garbage collection.

## 4. Class load không phải spawn

### 4.1. Ba danh tính cần đọc đúng

```text
Package:
  /Game/SoftCatalog/Previews/BP_AmberShowcase
Blueprint object:
  /Game/SoftCatalog/Previews/BP_AmberShowcase.BP_AmberShowcase
Generated class:
  /Game/SoftCatalog/Previews/BP_AmberShowcase.BP_AmberShowcase_C
```

Gán bằng picker Soft Class Reference đúng base Actor, không tự nối hậu tố từ String chưa kiểm. [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6) giải thích danh tính package/object.

### 4.2. Quy trình dùng lớp

Nhận class → kiểm hợp lệ/base/identity → kiểm request → spawn với transform/policy rõ ràng → kiểm Actor trả về → giữ instance → hủy khi kết thúc sử dụng. Nếu spawn thất bại, không dùng Actor của lựa chọn trước để báo ReadyActor.

Lớp đã tải có dependency của chính nó. Soft Class Reference chỉ đổi ranh giới yêu cầu lớp, không làm mesh/material mặc định bên trong tự thành soft.

## 5. Sản phẩm mẫu: catalog dùng liên kết cứng và mềm

### 5.1. Mục tiêu của bàn thử

Bàn thử có hai tuyến bằng chứng tách biệt:

- **Tuyến logic:** giữ kết quả sẵn có để phát receipt theo thứ tự xác định, kiểm generation, lỗi và cleanup. Tuyến này không dùng để kết luận cold-load hoặc tiết kiệm bộ nhớ.
- **Tuyến nội dung thật:** gọi loader trên soft reference, ghi kết quả thực tế và thử trong bản đóng gói khi có điều kiện. Không áp đặt callback phải chậm hay hoàn tất theo thứ tự chọn.

Mọi thao tác dựng hoặc thay asset đều trong một dự án thử riêng do bạn tạo. Không xóa, đổi tên hoặc ép sửa asset của dự án đang làm để tạo lỗi.

### 5.2. Asset và package cần tạo

Dùng một project Blueprint trống và folder riêng /Game/SoftCatalog. Không cần mua hoặc tải gói ngoài.

| Nhóm | Nội dung |
|---|---|
| Meshes | SM_Amber và SM_Teal, là bản sao do bạn quản lý của hai Basic Shape khác nhau |
| Materials | M_Amber và M_Teal, hai material màu đơn giản |
| Previews | BP_AmberShowcase và BP_TealShowcase, parent Actor |
| Data | ST_CatalogRow, E_CatalogKind, E_CatalogState |
| Blueprints | BP_CatalogHard, BP_CatalogDesk, BP_CatalogLoadTicket |
| Tests | BP_CatalogLogicDriver và BP_CatalogRuntimeDriver |
| Maps | L_CatalogLogic, L_CatalogSoftOnly, L_CatalogHardOnly |

Để có mesh mà không chỉnh nguồn Engine:

1. Bật hiển thị Engine Content nếu cần và tìm BasicShapes/Cube cùng một Basic Shape khác như Sphere.
2. Duplicate vào folder Meshes thuộc /Game/SoftCatalog; đọc đường dẫn mới trước khi sửa.
3. Đặt tên SM_Amber và SM_Teal. Tên gợi danh tính, không dùng tên thay phép kiểm material.
4. Tạo M_Amber và M_Teal bằng material màu hằng tự làm. Trong ví dụ, màu lần lượt là (0.9, 0.35, 0.05) và (0.02, 0.55, 0.55); bạn ghi chính xác giá trị đã chọn.
5. Gán material cho bản mesh thuộc dự án thử; không đổi Basic Shape nguồn.
6. Lưu asset, mở lại và xác nhận package path riêng.

Màu sắc chỉ giúp quan sát. Kết luận identity phải dùng reference/path, không dùng “màu cam trông đúng”.

### 5.3. Hai lớp preview đơn giản

Mỗi Blueprint preview có SceneRoot và một Static Mesh Component con tên Shape. Gán mesh tương ứng ở mặc định, tắt physics và đặt collision NoCollision cho fixture. Không có Tick, timer, BeginPlay hoặc construction logic thay đổi tài nguyên.

BP_AmberShowcase dùng SM_Amber; BP_TealShowcase dùng SM_Teal. Đây là **hard dependency nội bộ của từng lớp**, được giữ cố ý để quan sát quan hệ bắc cầu.

Không đặt Actor preview sẵn trong L_CatalogSoftOnly. Nếu bạn đặt sẵn, nó là một đường dùng nội dung thật ngay từ đầu và làm hỏng câu hỏi đo về tải theo yêu cầu.

### 5.4. Dữ liệu của catalog

E_CatalogKind có Mesh và ActorClass. E_CatalogState có Closed, Idle, WaitingMesh, WaitingClass, ReadyMesh, ReadyActor và Failed.

ST_CatalogRow gồm:

| Field | Kiểu | Nghĩa |
|---|---|---|
| Id | Name | Mã nghiệp vụ ổn định trong fixture |
| Label | Text | Nhãn hiển thị, không phải khóa tra |
| Mesh | Static Mesh Soft Object Reference | Địa chỉ mesh của mục |
| PreviewClass | Actor Soft Class Reference | Địa chỉ lớp tạo preview |

Tạo hai hàng:

| Id | Label | Mesh | PreviewClass |
|---|---|---|---|
| Amber | Mẫu hổ phách | SM_Amber | BP_AmberShowcase |
| Teal | Mẫu xanh ngọc | SM_Teal | BP_TealShowcase |

Gán bằng picker của field đúng kiểu. Catalog không lưu thêm Object Reference tới hai mesh hoặc Class Reference tới hai lớp để “tiện xử lý” ở tuyến mềm.

BP_CatalogHard là đối chứng riêng, có HardMesh kiểu Static Mesh Object Reference gán SM_Amber và HardPreviewClass kiểu Actor Class Reference gán BP_AmberShowcase. Nó không có logic tải bất đồng bộ.

### 5.5. Cấu trúc BP_CatalogDesk

Component tree:

```text
SceneRoot
└── PreviewMesh : StaticMeshComponent
```

PreviewMesh ban đầu không có mesh, không collision, không physics và được ẩn. Bài không bắt buộc một widget. Dùng Print String/Output Log và property snapshots làm bằng chứng; có thể thêm TextRender sau khi core đúng.

Các property cấu hình và runtime:

| Field | Kiểu | Giá trị/giới hạn |
|---|---|---|
| DeskId | Name | Desk_A hoặc Desk_B |
| Rows | Array ST_CatalogRow | Hai hàng Amber, Teal |
| bOpen | Boolean | false ban đầu |
| bSessionUsed | Boolean | false; mỗi Desk chỉ mở một phiên |
| Generation | Integer | 0, tăng khi chọn hợp lệ hoặc đóng phiên |
| SelectedId | Name | None ban đầu |
| PendingKind | E_CatalogKind | Giá trị chỉ có nghĩa khi bAwaiting=true |
| PendingPath | String | Bản chụp danh tính soft đang yêu cầu |
| bAwaiting | Boolean | false ban đầu |
| PendingTicket | BP_CatalogLoadTicket Object Reference | None khi không có phiếu |
| LoadedMesh | Static Mesh Object Reference | Field mạnh khi mesh được chấp nhận |
| LoadedPreviewClass | Actor Class Reference | Field mạnh khi lớp được chấp nhận |
| SpawnedPreview | Actor Object Reference | Instance do bàn sở hữu |
| State | E_CatalogState | Closed ban đầu |
| Started / Received / Applied / Failed / Dropped | Integer | Các bộ đếm của một phiên |

Integer có giới hạn. Trong fixture, chặn yêu cầu mới khi Generation đã đạt 1.000.000; báo GenerationLimit và mở một phiên thử mới bằng cách tạo Desk mới, không quay vòng token để receipt cũ có cơ hội trùng.

### 5.6. Quyền ghi và bất biến

Chỉ BP_CatalogDesk xác nhận lựa chọn và tăng Applied/Failed. Ticket không sửa mesh, không spawn preview và không tự đổi SelectedId.

Giữ các bất biến:

- ReadyMesh chỉ khi LoadedMesh hợp lệ và đã gán cho PreviewMesh của chính Desk.
- ReadyActor chỉ khi lớp được chấp nhận và SpawnedPreview hợp lệ.
- Một token chỉ có tối đa một kết quả terminal được chấp nhận.
- Receipt cũ chỉ tăng Received và Dropped; không được xóa nội dung mới.
- Closed không có ticket đang được bàn cho phép áp dụng, không có preview do bàn còn chủ ý dùng.
- Desk_B không đổi khi chỉ gửi lệnh cho Desk_A.
- Xóa field mạnh là thu hồi phần sử dụng của bàn, không phải chứng minh asset đã rời bộ nhớ toàn engine.

### 5.7. Vì sao chọn các ranh giới này?

1. **Tách LogicDriver khỏi RuntimeDriver và hard baseline:** tuyến inject cần giữ kết quả sẵn để kiểm thứ tự receipt, còn tuyến khảo sát soft không được lẫn chính dependency của công cụ thử. Tách map/driver giúp giải thích mỗi bằng chứng trả lời câu hỏi nào; một lượt logic đúng không tự trở thành phép đo cold-load.
2. **Một Ticket mới cho mỗi request:** generation, kind và path được chụp trước Start, nên callback không phải suy lại lựa chọn hiện tại. Không tái dùng helper để đổi input của một node load đang chờ; đổi lựa chọn tạo đời nhận mới và thử được cả hai thứ tự hoàn tất.
3. **Đóng cổng terminal trước áp dụng hoặc cleanup:** receiver xác nhận một kết quả cuối cho mỗi token, bất kể object cũ vẫn hợp lệ hay callback bị gửi lại. Đây là luật nhất quán nội bộ của fixture, không phải cơ chế xác thực bên gửi qua mạng.
4. **Giữ riêng lớp, instance và mesh đang dùng:** load class chỉ cung cấp khả năng tạo instance; Desk còn phải kiểm spawn và quản lý phần dùng. Gỡ Component, field và Actor theo owner làm cleanup kiểm được, nhưng không bị diễn giải thành lệnh ép GC hoặc global unload.

Nếu path có giá trị nhưng load trả null, giữ Failed cùng bằng chứng của tuyến thật; nếu chỉ inject None ở R3, ghi rõ đó là kiểm nhánh lỗi logic. Khi identity bị redirect mà manifest chưa cập nhật hoặc thiếu điều kiện chạy build, dừng nhánh tương ứng để đối chiếu; không sửa bằng một asset hard dự phòng rồi báo cả tuyến soft đạt.

## 6. Dựng đường tải mà không phụ thuộc tốc độ callback

### 6.1. InitializeSession: mở phiên có điều kiện

Tạo function impure InitializeSession, output Outcome kiểu Name.

Nếu bOpen đã true, trả AlreadyOpen, không reset bộ đếm. Nếu bSessionUsed đã true, trả SessionUsed: không mở lại Desk cũ vì token cũ có thể còn lưu bên ngoài. Nếu PreviewMesh hoặc cấu hình bắt buộc không hợp lệ, trả InvalidSetup và không mở.

Khi mở lần đầu trên Desk mới:

1. Set bSessionUsed=true, bOpen=true, Generation=0, SelectedId=None và bAwaiting=false.
2. Set PendingTicket, LoadedMesh, LoadedPreviewClass và SpawnedPreview=None.
3. Set mesh của PreviewMesh=None và ẩn nó.
4. Set State=Idle; reset năm bộ đếm về 0.
5. Trả Opened.

Không dựa vào thứ tự BeginPlay giữa Driver và Desk. Desk không có BeginPlay mở phiên tự động. Driver gọi InitializeSession rõ ràng sau khi đã kiểm tra reference và Component; nếu điều kiện chưa đủ, ghi BLOCKED thay vì chèn một Delay tùy ý rồi coi là sẵn sàng.

### 6.2. RetireSelection: thu hồi phần bàn sở hữu

Function nội bộ này không tăng Generation. Caller phải làm mất hiệu lực token trước khi gọi cleanup.

Recipe:

```text
RetireSelection
  bAwaiting = false
  OldTicket = PendingTicket
  PendingTicket = None
  If IsValid(OldTicket): OldTicket.CloseTicket()

  OldActor = SpawnedPreview
  SpawnedPreview = None
  If IsValid(OldActor): DestroyActor(OldActor)

  PreviewMesh.SetStaticMesh(None)
  PreviewMesh.SetHiddenInGame(true)
  LoadedMesh = None
  LoadedPreviewClass = None
  PendingPath = ""
```

CloseTicket được định nghĩa ở mục 7. Không dùng Unload như một phép “hủy mọi thứ toàn dự án”; fixture chỉ bỏ những liên kết/instance do Desk quản lý.

### 6.3. SelectRow: chốt token trước khi Start

Tạo Custom Event SelectRow với RowId, Kind và Mode. Mode là enum RealLoader hoặc ManualReceipts dùng cho các tuyến thử tách biệt.

Luồng:

1. Nếu !bOpen, trả receipt lệnh Closed mà không tăng Started.
2. Tìm đúng một hàng có Id=RowId. Không có hoặc trùng Id → InvalidRow, không đổi selection.
3. Chọn field soft theo Kind. Giá trị null → EmptyPath, không đổi selection.
4. Nếu Generation đạt giới hạn → GenerationLimit, không đổi selection.
5. Tăng Generation một đơn vị **trước** cleanup lựa chọn cũ.
6. Gọi RetireSelection.
7. Set SelectedId, PendingKind và PendingPath từ giá trị soft đã chụp.
8. Set bAwaiting=true, State=WaitingMesh hoặc WaitingClass; tăng Started.
9. Spawn BP_CatalogLoadTicket không có collision/geometry. Truyền Desk, Generation, Kind, soft reference và Mode bằng Expose on Spawn.
10. Nếu spawn thất bại: bAwaiting=false, State=Failed, Failed++; ghi TicketCreateFailed.
11. Nếu thành công: Set PendingTicket bằng kết quả, rồi gọi Start trên phiếu.
12. Sau Start, không Set lại bAwaiting hoặc State theo giả định phiếu chưa hoàn tất.

Bước 11 trước Start bảo đảm mọi dữ liệu owner đã xong nếu loader trả kết quả nhanh. Nếu output hoàn tất có thể chạy trong cùng một chuỗi gọi, lệnh cuối Start không được ghi đè ReadyMesh bằng WaitingMesh.

Đây là Custom Event vì đường làm việc có thể kéo dài; nó không trả kết quả asset qua một Return Node đồng bộ. Receipt “Started” chỉ xác nhận yêu cầu hợp lệ đã được nhận, không phải tải thành công.

### 6.4. Đường chọn và đường nhận

```mermaid
flowchart TD
    A["SelectRow trên Desk"] --> B{"Open + hàng duy nhất + soft khác null?"}
    B -- "Không" --> C["Từ chối; giữ selection cũ"]
    B -- "Có" --> D["Tăng Generation; retire phần dùng cũ"]
    D --> E["Chụp kind/path; Waiting; tạo Ticket"]
    E --> F{"RealLoader hay ManualReceipts?"}
    F -- "RealLoader" --> G["Tải object hoặc class từ soft ref"]
    F -- "ManualReceipts" --> H["Chờ receipt do Driver nội bộ cấp"]
    G --> I["Receive với token/path đã chụp"]
    H --> I
    I --> J{"Open + đang chờ + token/kind/path khớp?"}
    J -- "Không" --> K["Received++; Dropped++; giữ nội dung hiện tại"]
    J -- "Có" --> L{"Kết quả hợp lệ và đúng đích?"}
    L -- "Không" --> M["Terminal Failed; không dùng kết quả cũ"]
    L -- "Có" --> N["Giữ reference mạnh; gán mesh hoặc spawn"]
    N --> O{"Phần áp dụng thành công?"}
    O -- "Không" --> M
    O -- "Có" --> P["Ready; Applied++; snapshot"]
```

Sơ đồ biểu diễn hợp đồng điều khiển của fixture, không mô tả thread nội bộ loader hoặc thứ tự tổng quát của Unreal.

## 7. Ticket giữ dữ kiện của từng yêu cầu

### 7.1. Một phiếu cho một request

BP_CatalogLoadTicket là Actor helper không hiển thị, không Tick/physics và không tự Start từ BeginPlay. Các field Expose on Spawn là Desk, CapturedGeneration, CapturedKind, CapturedMesh (soft object), CapturedClass (soft class), Mode. Runtime có bStarted=false, bClosed=false, CapturedPath.

Tính CapturedPath một lần từ field soft đúng Kind tại Start rồi giữ bất biến. Không đọc lại SelectedId/PendingPath hiện tại của Desk trong callback: chúng có thể đã thuộc lựa chọn mới. Không tái sử dụng Ticket.

### 7.2. Start

```text
If bStarted OR bClosed: return
bStarted = true
If Desk invalid OR CapturedGeneration <= 0: CloseTicket; return
Capture canonical expected path from appropriate soft reference
If Mode == ManualReceipts: return; no load is started
If CapturedKind == Mesh:
    Async Load Asset(CapturedMesh)
      Completed(Object): DeliverMesh(Object)
Else:
    Async Load Class Asset(CapturedClass)
      Completed(Class): DeliverClass(Class)
```

Chỉ dùng output **Completed** làm đường nhận kết quả, không dùng exec bắt đầu tải để báo Ready. Đối chiếu pin/tooltip của bản cài đặt với [Async Load Asset](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/AsyncLoadAsset) và [Async Load Class Asset](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Utilities/AsyncLoadClassAsset); website hiện phục vụ hai trang ở UE 5.9. Mỗi Ticket chỉ chạy một node load một lần.

### 7.3. Deliver và CloseTicket

DeliverMesh/DeliverClass kiểm bClosed và Desk hợp lệ. Nếu không còn quyền, CloseTicket rồi dừng. Nếu còn quyền: chụp Desk local; set bClosed=true **trước** lời gọi ngoài; gọi Receive... đúng Kind với CapturedGeneration, CapturedPath và output; clear field Desk; yêu cầu DestroyActor chính Ticket, không tiếp tục dùng nó.

CloseTicket: nếu bClosed=true, trả AlreadyClosed, không hủy giữa Deliver đang chạy. Ngược lại set bClosed=true, clear Desk và yêu cầu hủy. Vì thế Desk có thể gọi CloseTicket idempotent mà không re-enter Receive hoặc phá Deliver; Deliver tự cleanup sau khi quay về.

Đây là thu hồi quyền cập nhật, không phải cam kết hủy I/O. Desk vẫn phải gate receipt muộn; EndPlay đóng quyền trước cleanup.

### 7.4. Giới hạn tuyến manual

Logic Driver gọi cùng Receive... với token/path chụp lúc Select và kết quả có sẵn, tạo thứ tự kiểm xác định. Hard reference trong Driver là **cố ý**, vì vậy tuyến này không chứng minh cold-load, dung lượng hay availability. Manual và RealLoader là hai loại bằng chứng khác nhau.

Driver là code nội bộ đáng tin trong project thử. Token phân biệt đời request, không phải chữ ký hay cơ chế chống giả mạo mạng.

## 8. Nhận kết quả, giữ trong lúc dùng và đóng phiên

### 8.1. Gate chung của receipt

Mỗi ReceiveMeshReceipt hoặc ReceiveClassReceipt bắt đầu bằng:

```text
Received += 1
If !bOpen:
    Dropped += 1
    return DroppedClosed
If !bAwaiting:
    Dropped += 1
    return DroppedTerminal
If InputGeneration != Generation:
    Dropped += 1
    return DroppedGeneration
If Kind khác PendingKind:
    Dropped += 1
    return DroppedKind
If InputExpectedPath != PendingPath:
    Dropped += 1
    return DroppedPath

bAwaiting = false
OldTicket = PendingTicket
PendingTicket = None
```

“InputExpectedPath” là chuỗi đã chụp từ soft reference của request, không phải tên ngắn do UI gửi tùy ý. Sau gate terminal, một receipt khác cùng token cũng phải bị loại, kể cả kết quả giống hệt.

Khi nhận từ tuyến manual, gọi CloseTicket trên OldTicket hợp lệ để phiếu manual không còn được phép hoạt động. Khi nhận từ chính phiếu thật đang Deliver, phiếu đã đặt bClosed; CloseTicket phải là idempotent, không gọi lại Desk. Không truy cập OldTicket sau cleanup.

### 8.2. ReceiveMeshReceipt

Sau gate:

1. Cast Object trả về thành StaticMesh; nếu không hợp lệ thì Failed++, State=Failed và ghi InvalidMeshResult.
2. Đối chiếu đường dẫn kết quả thực tế với danh tính asset đích đã ghi trong manifest của fixture. Nếu có redirector/alias chưa giải thích, ghi IdentityMismatch và dừng ca, không tự chọn asset gần tên.
3. Set LoadedMesh=result hợp lệ.
4. Set PreviewMesh.StaticMesh=LoadedMesh, hiện Component.
5. Kiểm lại field/Component tham chiếu đúng asset; nếu cấu hình Component không còn đáp ứng, ghi ApplyFailed và không báo Ready.
6. Set State=ReadyMesh, Applied++ và ghi snapshot đầy đủ.

LoadedMesh là field Object Reference của Blueprint, còn Component cũng có phần sử dụng mesh của nó. Cả hai cần được bỏ khi RetireSelection. Chỉ clear LoadedMesh nhưng vẫn để Component dùng mesh không hoàn tất hợp đồng cleanup của bàn.

Bảng đếm của bài coi lỗi identity hoặc áp dụng là **một Failed** cho receipt terminal được chấp nhận. Không tăng Failed cho receipt cũ đã bị gate loại.

### 8.3. ReceiveClassReceipt

Sau gate, null hoặc lớp không phù hợp Actor phải thành một Failed, State=Failed và dừng. Với lớp hợp lệ:

1. Đối chiếu generated-class identity ở manifest.
2. Set LoadedPreviewClass bằng lớp đã chấp nhận.
3. Spawn Actor từ LoadedPreviewClass tại transform bàn quy định; fixture dùng no-collision preview và chính sách AlwaysSpawn rõ ràng.
4. Nếu Actor trả về không hợp lệ: clear LoadedPreviewClass, Failed++, State=Failed; ghi SpawnFailed.
5. Nếu có Actor: Set SpawnedPreview=result; xác nhận identity lớp và transform; State=ReadyActor, Applied++.

Không hard-code BP_AmberShowcase ở pin Class để “sửa” một class load null. Cách làm đó vừa che lỗi, vừa tạo dependency khiến phép thử soft class không còn đúng.

Desk_A tạo preview tại (0,0,150); Desk_B tại (400,0,150), Rotation=(0,0,0), Scale=(1,1,1). Không physics hay attachment trong tuyến chuẩn. Hai vị trí là dữ kiện fixture để tìm đúng instance, không phải bằng chứng xử lý collision cho gameplay thật.

### 8.4. CloseSession và EndPlay

CloseSession là function impure:

- Nếu đã closed: trả AlreadyClosed, không đổi Generation hoặc counters.
- Nếu open: set bOpen=false trước, tăng Generation một đơn vị; gọi RetireSelection. Trần chọn 1.000.000 dành sẵn bước đóng tới 1.000.001, không có quay vòng số.
- Set SelectedId=None, State=Closed; giữ bộ đếm để đọc báo cáo.
- Trả ClosedNow.

Đối với EndPlay, không mở một phiên mới và không dùng callback để đổi UI. Đặt bOpen=false và bAwaiting=false, làm mất hiệu lực token rồi thu hồi ticket/preview/phần giữ do Desk sở hữu. Không hứa chính xác khi garbage collection sẽ giải phóng object hoặc khi tài nguyên GPU được thu hồi.

[Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6) giải thích EndPlay có nhiều nguyên nhân và khác với mốc giải phóng bộ nhớ. Bài chỉ dùng nó làm điểm kết thúc quyền của phiên.

## 9. Các lượt thử độc lập và bảng kết quả mong đợi

### 9.1. Dựng Driver và luật độc lập

BP_CatalogLogicDriver có Desk_A, Desk_B và hai mesh cùng một lớp kết quả do bạn gán rõ ràng. Các reference kết quả là hard có chủ đích trong tuyến logic.

Tạo enum E_CatalogCase: R1_SingleMesh, R2_StaleThenCurrent, R3_LoadFailure, R4_ClassThenClose, R5_InvalidAndMismatch, R6_ClosePending. Driver có biến Case, Instance Editable.

Mỗi lượt chạy:

1. Dùng Level thử có Desk_A và Desk_B mới, chưa mở phiên.
2. Driver kiểm ref/asset của ca; thiếu thì báo BLOCKED trước khi phát request.
3. Gọi InitializeSession trên hai Desk; cần Opened, không “reset ngầm” object đang có request.
4. Theo Case, gọi các lệnh đồng bộ manual theo đúng thứ tự bảng.
5. Ghi snapshot sau mỗi lệnh/receipt và snapshot Desk_B cuối.
6. Dừng phiên Play rồi mở lượt mới cho ca khác.

Driver có thể bắt đầu từ Event BeginPlay nhưng không dựa vào BeginPlay của Desk: InitializeSession thực hiện mọi chuẩn bị được dùng. Nếu Component cần thiết chưa dùng được, Driver dừng BLOCKED. Không dùng Delay làm một readiness contract.

Các số dưới đây đều bắt đầu từ bộ đếm 0 trên Desk mới. Không cộng R1 sang R2.

### 9.2. R1: một mesh, một token, một kết quả

Mode=ManualReceipts, chỉ Desk_A nhận yêu cầu.

| Bước | Thao tác | Generation | State | Started | Received | Applied | Failed | Dropped |
|---|---|---:|---|---:|---:|---:|---:|---:|
| 0 | InitializeSession | 0 | Idle | 0 | 0 | 0 | 0 | 0 |
| 1 | Select Amber/Mesh | 1 | WaitingMesh | 1 | 0 | 0 | 0 | 0 |
| 2 | Receipt token 1, path Amber, SM_Amber | 1 | ReadyMesh | 1 | 1 | 1 | 0 | 0 |
| 3 | Gửi lại receipt token 1 giống bước 2 | 1 | ReadyMesh | 1 | 2 | 1 | 0 | 1 |

Bước 3 không phải mô phỏng loader bắt buộc phát hai lần. Nó kiểm quyền terminal của receiver. LoadedMesh và mesh trên PreviewMesh vẫn là SM_Amber, không có Actor preview.

Desk_B cuối: Generation=0, State=Idle và cả năm bộ đếm vẫn 0.

### 9.3. R2: lựa chọn mới không nhận hình cũ

Mode=ManualReceipts. Ghi lại token/path ngay khi Select, không đọc lại để giả receipt sau.

| Bước | Thao tác | Generation | State | Started | Received | Applied | Failed | Dropped |
|---|---|---:|---|---:|---:|---:|---:|---:|
| 0 | Mở Desk mới | 0 | Idle | 0 | 0 | 0 | 0 | 0 |
| 1 | Chọn Amber/Mesh, giữ receipt A dự kiến | 1 | WaitingMesh | 1 | 0 | 0 | 0 | 0 |
| 2 | Chọn Teal/Mesh, giữ receipt T dự kiến | 2 | WaitingMesh | 2 | 0 | 0 | 0 | 0 |
| 3 | Inject A: token 1/path Amber/SM_Amber | 2 | WaitingMesh | 2 | 1 | 0 | 0 | 1 |
| 4 | Inject T: token 2/path Teal/SM_Teal | 2 | ReadyMesh | 2 | 2 | 1 | 0 | 1 |

Một graph chỉ kiểm Object hợp lệ sẽ sai ở bước 3. Mesh Amber có thể hoàn toàn hợp lệ nhưng không còn là kết quả được quyền áp dụng.

Nếu quan sát thật có thứ tự Teal hoàn tất trước Amber, gate vẫn cần giữ ReadyMesh Teal khi receipt Amber cũ tới. Tạo nhánh R2B riêng bằng cùng baseline: gửi T trước rồi A; snapshot cuối vẫn Generation=2, Applied=1, Dropped=1, mesh Teal.

### 9.4. R3: receipt đúng đời nhưng tải thất bại

Mode=ManualReceipts, chọn Amber/Mesh rồi inject Object=None với token/path đúng.

| Bước | Thao tác | State | Started | Received | Applied | Failed | Dropped |
|---|---|---|---:|---:|---:|---:|---:|
| 1 | Select Amber/Mesh | WaitingMesh | 1 | 0 | 0 | 0 | 0 |
| 2 | Receipt đúng token/path, Object=None | Failed | 1 | 1 | 0 | 1 | 0 |
| 3 | Receipt lại SM_Amber cho token đã terminal | Failed | 1 | 2 | 0 | 1 | 1 |
| 4 | Select Teal/Mesh và receipt đúng mới | ReadyMesh | 2 | 3 | 1 | 1 | 1 |

Generation ở bước 4 là 2. Không dùng thành công tới muộn của token 1 để đổi Failed thành Ready; muốn thử lại phải có request mới rõ ràng.

None là dữ kiện giả lập cho lỗi tải, không chứng minh hệ thống đã phát hiện thiếu asset trong cook. Phần packaged ở mục 11 mới kiểm con đường nội dung thật.

### 9.5. R4: soft class, instance và cleanup

Mode=ManualReceipts. Chọn Amber/ActorClass, inject class BP_AmberShowcase_C đúng token/path.

- Sau receipt: Generation=1, State=ReadyActor, Started=1, Received=1, Applied=1, Failed=0, Dropped=0.
- LoadedPreviewClass là class, SpawnedPreview là Actor cụ thể. Hai field không chứa cùng loại đích.
- PreviewMesh của Desk không được tự gán SM_Amber qua đường mesh; hình xuất hiện là Component của Actor preview.
- PreviewActor của Desk_A ở (0,0,150); Desk_B không có preview.

Gọi CloseSession:

- bOpen=false, Generation=2, State=Closed.
- Desk không còn chủ ý giữ LoadedMesh hoặc LoadedPreviewClass; PreviewMesh=None và ẩn.
- SpawnedPreview field=None và Actor cũ đã nhận yêu cầu hủy.
- Applied giữ 1, không tăng thêm do cleanup.

Gọi CloseSession lần nữa: AlreadyClosed, Generation vẫn 2. Nếu muốn xác minh actor cũ không còn dùng được, dùng cơ chế valid/World đúng mốc và ghi kết quả; không thay nó bằng suy luận “field của Desk đã None nên object chắc chắn bị GC”.

### 9.6. R5: path trống, sai kind và sai identity

Đây là ba nhánh trên **ba Desk mới**, không nối tiếp.

| Nhánh | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| R5A | Một bản catalog thử có Amber.Mesh=None; Select Amber/Mesh | EmptyPath; Gen=0, Started=0, State=Idle; không Ticket |
| R5B | Select Amber/Mesh; inject class receipt cùng token/path | DroppedKind; Received=1,Dropped=1,State=WaitingMesh; sau đó receipt mesh đúng vẫn được nhận |
| R5C | Select Amber/Mesh; inject SM_Teal nhưng gắn expected path Amber | Gate token/path qua, nhưng kiểm identity kết quả thất bại; State=Failed,Received=1,Failed=1,Applied=0 |

R5A sửa cấu hình trên bản sao Blueprint/instance thuộc project thử và phục hồi sau ca. Không xóa asset để tạo path lỗi. R5C chỉ đi qua tuyến manual; loader bình thường không được coi là nguồn tùy ý đổi kiểu kết quả.

Có thể thử thêm InvalidRow với RowId=Missing. Nó phải giữ nguyên lựa chọn đang có; đây là lỗi command đầu vào, không phải lỗi load của request đã được nhận.

### 9.7. R6: đóng khi đang chờ

Desk mới, ManualReceipts:

1. Select Amber/Mesh → Gen=1, WaitingMesh, Started=1.
2. CloseSession → Gen=2, Closed, bAwaiting=false.
3. Inject receipt cũ token 1/path Amber/SM_Amber → Received=1,Dropped=1.
4. Không có LoadedMesh/LoadedPreviewClass/SpawnedPreview do receipt cũ tạo.
5. Desk_B không đổi.

Lượt này kiểm “đã thu hồi quyền áp dụng”, không kiểm I/O engine bị hủy ở bước 2. Phiếu manual cũ có thể đã được đóng/hủy; dữ liệu receipt do Driver giữ riêng vẫn đủ để thử receiver.

## 10. Kiểm con đường load thật

### 10.1. Map soft không mang hard đối chứng

L_CatalogSoftOnly chứa hai Desk, RuntimeDriver chỉ giữ Desk/RowId/Kind, camera và đồ nền không dùng optional Amber/Teal. Không đặt CatalogHard, LogicDriver, mesh Actor Amber/Teal hoặc Spawn node pin thẳng tới lớp optional trong map này.

Desk có hard dependency tới helper BP_CatalogLoadTicket là điều cố ý. Helper dùng kiểu chung và soft value truyền vào, không có mặc định hard tới Amber/Teal. Nhánh exec không chạy vẫn có thể chứa property/literal tạo dependency; kiểm dữ liệu lưu, không chỉ dây trắng.

### 10.2. RealMesh và RealClass

Dùng phiên mới, Mode=RealLoader:

1. InitializeSession, ghi path/kind và trạng thái resolve trước request nếu có phép quan sát không tự nạp.
2. Select Amber, ghi mốc Started và Completed thực tế cùng output.
3. Mesh hợp lệ phải được gán đúng PreviewMesh; class hợp lệ còn phải spawn và kiểm Actor/transform.
4. Lỗi giữ Failed cùng lý do, không hard-code asset để che.
5. Chọn Teal, xác nhận receipt cũ không thắng selection mới.
6. Close, kiểm field/Component/preview của Desk và ghi giới hạn chưa chứng minh global unload.

Không bắt buộc Waiting tồn tại đủ một frame để chụp. Cached run kiểm graph không phụ thuộc callback chậm; nó không đo trải nghiệm tải lần đầu.

### 10.3. Cold-load không suy từ mở lại PIE

Editor, thumbnail hoặc consumer khác có thể còn giữ nội dung. Nếu chưa thiết lập phiên đo đúng, ghi “chưa đo residency/cold-load”. Không ép GC, xóa cache hoặc đổi engine tùy tiện để lấy một con số đẹp. Muốn so bộ nhớ/độ trễ cần cùng môi trường, đầu vào và phương pháp quan sát.

## 11. Đồ thị phụ thuộc và bản phân phối

### 11.1. Reference Viewer có phạm vi

Lưu asset; mở graph riêng từ CatalogHard và CatalogDesk. Ghi root, hướng cạnh, path, depth, breadth và filter Hard/Soft. Mở thêm tầng preview→mesh→material nếu câu hỏi cần quan hệ bắc cầu.

Không thấy cạnh thì kiểm filter/độ sâu/dữ liệu đã lưu trước. [Reference Viewer — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6) không phải phép đo residency, cũng không chứng minh mọi path động đều được thấy. Không dùng ảnh graph trống làm giấy phép xóa asset.

### 11.2. Cook và availability là một kiểm tra riêng

Soft path không thay cho rule cook, chunk/plugin phân phối và dữ liệu runtime hợp lệ. Một String tạo từ nguồn ngoài không tự chứng minh cooker đã biết mọi asset có thể được yêu cầu.

Ghi chính sách đưa map và các mục của catalog vào bản thử. Có thể dùng cấu hình project hoặc Asset Manager phù hợp; không tự gọi asset là Primary chỉ vì nằm trong catalog. [Asset Management](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-management-in-unreal-engine?application_version=5.6) là nguồn về audit/quản lý, không phải yêu cầu viết manager riêng cho hai hàng mẫu.

Kiểm trên packaged build tách Editor: lưu build ID/engine/platform, map khởi động, RowId/kind/path, trạng thái phân phối, output tải, kết quả áp dụng và cleanup. Đánh dấu phần chưa chạy, chưa đo. [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6) phân biệt build/cook/stage/package.

Không xóa dữ liệu dự án thật để mô phỏng thiếu cook; chỉ thay cấu hình trên bản project/build thử được quản lý.

### 11.3. Rename và redirector

Đổi tên/chuyển qua Editor trên bản thử, kiểm consumer và canonical target mới, cập nhật manifest/dữ liệu ngoài. Không coi String tự nối và soft property được lưu là cùng cơ chế cập nhật. Không xóa tay redirector để che identity mismatch. Fixup cần resave các package liên quan thành công; xem [Asset Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6).

## 12. Đọc tương đương C++

Đây là khai báo minh họa, không phải class hoàn chỉnh đã build:

```cpp
UPROPERTY(EditDefaultsOnly, Category="Catalog")
TObjectPtr<UStaticMesh> RequiredMesh;

UPROPERTY(EditDefaultsOnly, Category="Catalog")
TSoftObjectPtr<UStaticMesh> OptionalMesh;

UPROPERTY(EditDefaultsOnly, Category="Catalog")
TSubclassOf<AActor> RequiredPreviewClass;

UPROPERTY(EditDefaultsOnly, Category="Catalog")
TSoftClassPtr<AActor> OptionalPreviewClass;

UPROPERTY(Transient)
TObjectPtr<UStaticMesh> MeshInUse;
```

TObjectPtr với UPROPERTY ở đây là field được theo dõi; không gán cùng lời hứa GC cho mọi raw pointer/local. Soft pointer giữ địa chỉ, không tự giữ target sống. Phần dùng cần field reflected, Component hoặc handle/chính sách quản lý đã hiểu; đóng phần mình sở hữu khi xong.

```cpp
// Đọc trạng thái; không tự bắt đầu load.
if (OptionalMesh.IsNull())
{
    // Chưa cấu hình đích.
}
else if (UStaticMesh* Loaded = OptionalMesh.Get())
{
    // Có object tại mốc này; còn kiểm request và quyền dùng.
}
else
{
    // Chưa resolve; không suy ra request đang chạy hoặc asset không tồn tại.
}
```

Không gọi LoadSynchronous để “đo chưa nạp”: thao tác đó có thể tự đổi điều kiện quan sát. Với FStreamableManager, quản lý lifetime/handle và callback an toàn, kiểm result rồi giữ phần dùng sau hoàn tất; không sao chép API cũ như code đã kiểm trên phiên bản hiện tại. Xem [Asynchronous Asset Loading](https://dev.epicgames.com/documentation/en-us/unreal-engine/asynchronous-asset-loading-in-unreal-engine?application_version=5.6) và [Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6).

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm | Nguyên nhân hoặc hệ quả | Cách sửa và phép kiểm |
|---|---|---|
| Soft property có thumbnail nên dùng output ngay | Nhầm địa chỉ cấu hình với object sống; Component nhận None | Đi qua load/resolve và kiểm output; ghi riêng configured path và loaded object |
| Is Valid Soft Object Reference=true nên báo đã tải | Node chỉ kiểm soft khác null; báo Ready khi chưa có object sẽ bỏ qua nhánh chờ/lỗi | Kiểm output object sau Completed; thêm ca path có giá trị nhưng receipt None |
| Đổi một biến sang soft nhưng graph vẫn có hard asset | Literal/property khác còn kéo dependency; phép so sánh không còn cô lập | Rà catalog, driver, preview và map; tách L_CatalogLogic khỏi L_CatalogSoftOnly |
| Load class xong báo đã spawn | UClass và Actor instance khác nhau; bàn có thể không có preview | Ghi riêng class/result Spawn Actor và transform; kiểm spawn thất bại |
| Callback đọc SelectedId mới để đặt tên kết quả cũ | Mất snapshot request; Amber có thể che Teal | Ticket giữ generation/path bất biến; chạy R2 và R2B |
| Receipt đầu đã terminal nhưng nhận thêm kết quả cùng token | Không đóng quyền nhận; Applied hoặc lỗi bị ghi hai lần | bAwaiting=false trước áp dụng; chạy bước lặp của R1/R3 |
| Asset hợp lệ nhưng thuộc mục khác vẫn hiển thị | Chỉ kiểm kiểu, không kiểm identity; dữ liệu ngoài sai khó phát hiện | So canonical expected identity trong baseline; R5C phải Failed |
| Clear LoadedMesh mà mesh vẫn không “unload” | Component hoặc consumer khác vẫn giữ; kết luận unload sai có thể làm báo cáo bộ nhớ mất cơ sở | Gỡ mesh trên Component, clear field do Desk giữ, ghi giới hạn toàn hệ thống |
| Close phiên rồi hình cũ xuất hiện | Quyền nhận chưa đóng trước cleanup; receipt cũ có thể dựng lại phần dùng của phiên đã đóng | bOpen=false và token mất hiệu lực trước retire; chạy R6 |
| Gọi Start rồi mới Set PendingTicket/State | Kết quả nhanh có thể bị ghi đè bởi Waiting | Hoàn tất pending state trước khi mở nguồn; không giả định callback chậm |
| Lỗi tải được che bằng pin hard tới asset mặc định cùng loại | Bản đóng gói hoặc đường dẫn sai không còn được phát hiện | Tách fallback có hợp đồng; giữ Failed/NOT RUN khi chưa đủ bằng chứng |
| Mọi trường hợp load null đều bị gọi là “chưa cook” | Có thể là path, kiểu, plugin, phiên bản hoặc phân phối; chẩn đoán sai dẫn tới sửa cook khi request hoặc kết quả đang sai | Ghi build/path/log/đầu vào và kiểm từng giả thuyết riêng |
| Chỉ đổi map trong Editor để đo cold-load | Asset có thể còn resident do Editor/thumbnail/consumer khác | Ghi đây là cached/editor run; thiết kế phiên độc lập trước khi đo |
| Cứ gọi blocking load trong Tick | Đưa công việc tải vào nhịp khung hình, dễ gây giật hoặc lặp thừa | Tải theo thay đổi nhu cầu, đo trường hợp cụ thể; không cam kết async luôn miễn hitch |
| Dùng Name hoặc String làm bằng chứng cooker biết mọi đích | Dữ liệu động không tự tạo danh mục phân phối đầy đủ | Tách catalog/rule cook và kiểm packaged build thật |
| Không thấy cạnh trong Reference Viewer nên xóa asset | Filter/depth hoặc nguồn động làm thiếu bằng chứng | Ghi phạm vi graph, kiểm consumer khác; không suy ra quyền xóa |
| Dùng soft asset path để tìm lại Actor instance cũ | Nhầm nội dung trên đĩa với đối tượng runtime | Giữ/ref kiểm instance do Desk tạo, định nghĩa vòng đời rõ ràng |
| Giảm hard refs rồi công bố tiết kiệm một lượng RAM cố định | Chưa đo trong cùng môi trường, dependency khác và caching chưa khóa | Ghi “chưa đo”; chỉ báo số liệu khi có phương pháp và trace phù hợp |

Không sửa bằng cách thêm Delay ngẫu nhiên vào sau Select. Delay có thể đổi thứ tự quan sát mà không sửa danh tính request, lifetime hoặc dependency.

## 14. Bài thực hành

### Bài 1: chọn kiểu liên kết

Bạn thiết kế một kiosk có ba nhu cầu độc lập:

- Biểu tượng lỗi nhỏ luôn phải xuất hiện cùng kiosk.
- Một trong 80 mesh trưng bày, chỉ cần khi người dùng chọn mục.
- Một trong 12 lớp Actor preview, chỉ tạo khi người dùng bật chế độ 3D.

Chọn kiểu reference cho mỗi nhu cầu và nêu một trách nhiệm phát sinh. Không giả định 80 mesh có kích thước bằng nhau hoặc tất cả 12 lớp đều chỉ chứa nội dung nhẹ.

### Bài 2: đọc dữ kiện mà không nạp

Một chương trình có hai soft mesh reference A và B, khác đường dẫn. Ở mốc T, cả A.Get() và B.Get() đều trả null. Học viên viết: “Hai reference bằng nhau, cả hai load đang chạy và cả hai asset không tồn tại.”

Chỉ ra ba kết luận sai. Đề xuất các trường cần ghi thêm trước khi bắt đầu một request thật.

### Bài 3: theo dõi receipt

Desk mới được InitializeSession. Chọn Amber/Mesh token 1, rồi Teal/Mesh token 2. Gửi receipt Teal đúng trước, receipt Amber cũ sau, rồi gửi lại receipt Teal lần hai.

Cho biết snapshot cuối của Generation, State, Started, Received, Applied, Failed và Dropped. Giải thích vì sao “cùng asset Teal” chưa đủ để nhận receipt thứ ba.

### Bài 4: đường class và quyền giữ

Một bạn có Soft Class Reference tới BP_AmberShowcase. Sau khi load thành công, bạn ấy clear mọi field class nhưng giữ SpawnedPreview đang tồn tại, rồi tuyên bố “đã unload toàn bộ nội dung lớp”.

Nêu ít nhất ba điểm cần kiểm trước khi kết luận. Viết một trình tự đóng phần dùng do Desk sở hữu, không đưa ra thời điểm GC cố định.

### Bài 5: tìm hard dependency bị sót

L_CatalogSoftOnly có BP_CatalogDesk.Rows dùng soft đúng kiểu. Tuy nhiên BP_CatalogRuntimeDriver có biến Actor Class Reference PreviewForDebug, mặc định gán BP_AmberShowcase. Nhánh dùng biến đó không có exec đi qua trong test.

Graph vẫn hiện hard dependency tới lớp. Vì sao? Đưa ra cách tạo đối chứng tốt hơn mà không làm mất fixture logic manual.

### Bài 6: đánh giá bằng chứng cook và runtime

Báo cáo ghi:

- PIE đã hiện SM_Teal một lần sau khi mở mesh bằng double click.
- Reference Viewer chụp ở depth=1, chỉ bật Hard.
- Bản packaged build chưa được tạo.
- Một đường asset được nối từ String đọc ngoài project.
- Tác giả kết luận: “Soft tiết kiệm 200 MB, mọi asset sẽ tải được trên Windows.”

Tách kết luận nào chưa có bằng chứng, kiểm tra nào có thể làm ngay trong bàn thử và kiểm tra nào cần pipeline/build/đo riêng.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Với yêu cầu đã nêu, biểu tượng lỗi bắt buộc có thể là hard Object Reference do kiosk giữ; mesh theo lựa chọn có thể là Soft Object Reference; lớp theo chế độ 3D có thể là Soft Class Reference với base Actor phù hợp. Phần mềm vẫn phải kiểm cấu hình, loader, lỗi và quyền giữ sau load. Class load phải tách khỏi spawn và quản lý instance. Đây là một phương án theo nhu cầu, không phải chứng minh hard luôn miễn kiểm hoặc soft luôn giảm chi phí.

**Bài 2.** Hai Get null không làm hai path bằng nhau. Chưa resolve không chứng minh có request đang chạy. Chưa resolve ở T cũng không chứng minh asset không tồn tại. Ghi canonical path/type, phiên/build, trạng thái request riêng, nguồn dữ liệu và mốc quan sát; sau đó mới load và đọc kết quả. Nếu gọi blocking load ngay trong phép “đo chưa nạp”, bạn đã thay điều kiện của phép thử.

**Bài 3.** Gen=2, State=ReadyMesh, Started=2, Received=3, Applied=1, Failed=0, Dropped=2. Receipt Teal đầu tiên đóng bAwaiting. Amber cũ không được nhận theo đời lựa chọn; Teal lặp cũng không được nhận vì request terminal. Cùng địa chỉ không cấp lại quyền áp dụng cho cùng token.

**Bài 4.** Spawned Actor còn sống có thể dùng class/mesh/material; Component của nó là một consumer. Engine/Editor hoặc consumer khác cũng có thể giữ nội dung. Clear một field chỉ loại một phần liên kết, không phải lệnh global unload. Đóng bOpen/quyền nhận và làm token cũ mất hiệu lực, đóng phiếu, clear field SpawnedPreview rồi yêu cầu hủy Actor đã lưu local, gỡ mesh trên Component, clear LoadedMesh/LoadedClass; ghi bằng chứng và giới hạn, không hứa mốc GC.

**Bài 5.** Property Class Reference được lưu tạo quan hệ hard dù nhánh exec không chạy. Rà dữ liệu asset chứ không chỉ dây trắng. Giữ Driver có reference mạnh ấy ở L_CatalogLogic để inject xác định; dùng RuntimeDriver khác chỉ giữ Desk/RowId/Kind trong L_CatalogSoftOnly. Chụp graph cả trước và sau khi lưu để chứng minh đã bỏ đúng đường phụ thuộc.

**Bài 6.** Chưa có số đo cùng phương pháp nên 200 MB là không có cơ sở. Lần PIE sau mở mesh không chứng minh cold-load hoặc phân phối thành công. Graph Hard/depth=1 không kiểm đủ soft/transitive/runtime path. Có thể kiểm kiểu/path/dữ liệu driver, lọc graph và các ca manual ngay; cần build có cook/rule đúng và thử con đường thật ngoài Editor cho availability. Muốn báo bộ nhớ cần môi trường và phép đo riêng. Chuỗi ngoài project cần chính sách khám phá/phân phối, không được giả định tự cook mọi tên có thể sinh ra.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao Class Reference phù hợp Actor chưa phải Actor reference?
2. Is Valid Soft Object Reference=true khác output hợp lệ sau Completed thế nào?
3. Vì sao callback không được đọc lại PendingPath hiện tại?
4. Soft reference còn path có luôn giữ target khỏi GC không?
5. Vì sao phải xét cả LoadedMesh và PreviewMesh.StaticMesh khi retire?
6. Null đúng token được tính Failed hay Dropped?
7. Graph phụ thuộc có chứng minh residency hoặc packaged availability không?
8. Đóng Ticket có đồng nghĩa hủy mọi I/O underlying không?

<details>
<summary>Đáp án tám câu tự kiểm tra</summary>

1. Class mô tả loại tạo được; Actor reference chỉ instance cụ thể. Cần spawn, kiểm return và quản lý lifetime.
2. Soft-nonnull chỉ nói có giá trị cấu hình. Kết quả sau Completed vẫn phải kiểm null/type/identity và quyền áp dụng.
3. PendingPath có thể đã đổi. Snapshot của Ticket giữ kết quả gắn với request gốc.
4. Không. Phần dùng cần cơ chế giữ thích hợp, rồi thu hồi theo owner.
5. Đây là hai nơi có thể còn giữ/quy định phần sử dụng. Clear field không gỡ mesh khỏi Component; gỡ cả hai cũng chưa chứng minh consumer khác đã thôi giữ.
6. Failed: kết quả terminal đúng đời nhưng không dùng được. Dropped là receipt không còn quyền tác động.
7. Không. Graph có phạm vi/filter, không đo bộ nhớ theo thời điểm hoặc chạy pipeline phân phối.
8. Không. Fixture thu hồi quyền gửi/nhận, không cam kết hủy I/O engine; receipt muộn vẫn phải bị gate loại.

</details>

## 16. Hồ sơ bàn giao và nghiệm thu

### 16.1. Hồ sơ đầu ra tham chiếu

Giao đường dẫn thật, log và ảnh thực sự tạo. Manifest mẫu:

```json
{
  "fixture": "SoftCatalog",
  "targetEngine": "5.6",
  "maps": {"logic":"/Game/SoftCatalog/Maps/L_CatalogLogic","softRuntime":"/Game/SoftCatalog/Maps/L_CatalogSoftOnly","hardBaseline":"/Game/SoftCatalog/Maps/L_CatalogHardOnly"},
  "dataTypes": ["/Game/SoftCatalog/Data/ST_CatalogRow","/Game/SoftCatalog/Data/E_CatalogKind","/Game/SoftCatalog/Data/E_CatalogState"],
  "actors": {"desk":"/Game/SoftCatalog/Blueprints/BP_CatalogDesk","ticket":"/Game/SoftCatalog/Blueprints/BP_CatalogLoadTicket","hardBaseline":"/Game/SoftCatalog/Blueprints/BP_CatalogHard","logicDriver":"/Game/SoftCatalog/Tests/BP_CatalogLogicDriver","runtimeDriver":"/Game/SoftCatalog/Tests/BP_CatalogRuntimeDriver"},
  "rowPaths": {"Amber":{"mesh":"/Game/SoftCatalog/Meshes/SM_Amber.SM_Amber","previewClass":"/Game/SoftCatalog/Previews/BP_AmberShowcase.BP_AmberShowcase_C"},"Teal":{"mesh":"/Game/SoftCatalog/Meshes/SM_Teal.SM_Teal","previewClass":"/Game/SoftCatalog/Previews/BP_TealShowcase.BP_TealShowcase_C"}},
  "instances": {"target":"Desk_A","control":"Desk_B","sessionRule":"new Desk instances for each independent case"},
  "rows": ["Amber", "Teal"],
  "expectedR1": {"generation":1,"state":"ReadyMesh","started":1,"received":2,"applied":1,"failed":0,"dropped":1},
  "expectedR2": {"generation":2,"state":"ReadyMesh","selectedId":"Teal","started":2,"received":2,"applied":1,"failed":0,"dropped":1},
  "expectedIndependentEnds": {
    "R2B": {"generation":2,"state":"ReadyMesh","started":2,"received":2,"applied":1,"failed":0,"dropped":1,"selectedId":"Teal"},
    "R3": {"generation":2,"state":"ReadyMesh","started":2,"received":3,"applied":1,"failed":1,"dropped":1,"selectedId":"Teal"},
    "R4AfterClose": {"generation":2,"state":"Closed","started":1,"received":1,"applied":1,"failed":0,"dropped":0,"heldUse":"none owned by Desk; no global GC claim"},
    "R5A": {"generation":0,"state":"Idle","started":0,"received":0,"applied":0,"failed":0,"dropped":0,"outcome":"EmptyPath"},
    "R5BAfterWrongKind": {"generation":1,"state":"WaitingMesh","started":1,"received":1,"applied":0,"failed":0,"dropped":1,"awaiting":true},
    "R5BAfterCorrectMesh": {"generation":1,"state":"ReadyMesh","started":1,"received":2,"applied":1,"failed":0,"dropped":1,"awaiting":false},
    "R5C": {"generation":1,"state":"Failed","started":1,"received":1,"applied":0,"failed":1,"dropped":0,"outcome":"IdentityMismatch"},
    "R6": {"generation":2,"state":"Closed","started":1,"received":1,"applied":0,"failed":0,"dropped":1},
    "DeskB": {"generation":0,"state":"Idle","started":0,"received":0,"applied":0,"failed":0,"dropped":0}
  },
  "runStatus": {"R1":"NOT RUN","R2":"NOT RUN","R2B":"NOT RUN","R3":"NOT RUN","R4":"NOT RUN","R5A":"NOT RUN","R5B":"NOT RUN","R5C":"NOT RUN","R6":"NOT RUN"},
  "manualTestsObserved": null,
  "realMeshObserved": null,
  "realClassObserved": null,
  "packagedAvailabilityObserved": null,
  "residencyMeasurement": "NOT RUN",
  "executionStatus": "NOT RUN",
  "handoffStatus": "NOT RUN"
}
```

Expected không phải observed. Chỉ điền observed từ lượt chạy của bạn; không đổi NOT RUN thành PASS vì tính nhẩm đúng.

### 16.2. Tiêu chí chấp nhận theo từng tuyến

| Mã | Given / When — mốc và thao tác | Then — điều kiện đối chiếu |
|---|---|---|
| SC-01 | Catalog mục 5; kiểm trước InitializeSession | Hai Id duy nhất; soft object/class đúng kiểu và path, thiếu đầu vào phải BLOCKED |
| SC-02 | Ba map tách vai trò; rà property/literal sau Save | Tuyến soft không mang hard đối chứng Amber/Teal; không dùng manual để kết luận tải mềm |
| SC-03 | Select hợp lệ; theo dõi trước và sau Start | Token/kind/path, Waiting và PendingTicket có trước nguồn; không ghi đè kết quả nhanh bằng Waiting |
| SC-04 | R1; inject hai receipt giống nhau | Applied=1, Received=2, Dropped=1; field và Component giữ Amber, không có preview Actor |
| SC-05 | R2/R2B độc lập; đổi thứ tự receipt A/T | Cả hai giữ Teal với Gen=2, Applied=1, Dropped=1; không cộng hai phiên |
| SC-06 | R3; None đúng đời rồi gửi lại, sau đó chọn Teal | Failed=1; receipt lặp bị loại; request mới kết thúc ReadyMesh với Applied=1, không fallback che lỗi |
| SC-07 | R4; nhận class, kiểm spawn rồi Close hai lần | Phân biệt class/instance; Actor ở (0,0,150), cuối Closed Gen=2, Applied vẫn 1; lần Close sau không đổi |
| SC-08 | Ba baseline R5A/B/C; kiểm từng nhánh | A không tạo request; B chờ tới mesh đúng; C thành một Failed terminal do sai identity |
| SC-09 | R6; đóng khi Waiting rồi inject token cũ | Closed Gen=2, Received=1, Dropped=1, Applied=0; không dựng preview hoặc mở lại |
| SC-10 | Cuối mỗi ca; chụp Desk_A/Desk_B rồi tạo phiên mới | Desk_B vẫn Idle Gen=0, năm counters bằng 0; không “reset ngầm” request để giả baseline |
| SC-11 | Asset đã lưu; chụp graph có root/hướng/filter/depth | Ghi phạm vi cạnh đã kiểm; ảnh thiếu cạnh không chứng minh residency, availability hoặc quyền xóa |
| SC-12 | Manual, RealMesh, RealClass và packaged chạy riêng | Có trạng thái/observed riêng; build chưa chạy giữ NOT RUN/BLOCKED, không suy PASS từ inject |
| SC-13 | Sau cleanup của Desk; rà field/Component/Actor | Chỉ xác nhận phần owner thu hồi; không gọi đó là global unload hoặc GC/GPU giải phóng ngay |
| SC-14 | Trước so số memory/latency; rà phương pháp và trace | Thiếu môi trường/baseline/cache/thời điểm quan sát thì giữ “chưa đo”, không tự gán mức tiết kiệm |

Gắn từng hàng PASS/FAIL/BLOCKED/NOT RUN: FAIL là quan sát trái điều kiện; BLOCKED là chưa kiểm được do thiếu môi trường/đầu vào; NOT RUN là chưa thực hiện. Nếu một gate identity, terminal hoặc cleanup FAIL, dừng công nhận tuyến đó và giữ log/snapshot trước sửa; không đổi manifest expected để khớp lỗi vừa quan sát. Nếu thiếu build/thiết bị, chỉ chặn kết luận availability hoặc đo tương ứng, không xóa bằng chứng logic đã có.

## 17. Checklist nghiệm thu

- [ ] Ghi loại property, package/object/generated-class path của Amber và Teal; không dùng thumbnail hoặc tên ngắn làm identity.
- [ ] Xác nhận soft-nonnull và loaded output là hai phép kiểm riêng; lưu kết quả của R3 None đúng token.
- [ ] Đọc lại pending token/kind/path/Ticket trước Start; không Set Waiting sau khi Start có thể đã hoàn tất.
- [ ] Ghi R1 với một Applied và một receipt bị loại; thử cả hai thứ tự của R2/R2B trên baseline riêng.
- [ ] Đối chiếu R5A/B/C để phân biệt command bị từ chối, receipt bị loại và kết quả terminal Failed.
- [ ] Kiểm field mạnh cùng PreviewMesh.StaticMesh; với class, kiểm cả loaded class, Actor trả về và transform.
- [ ] Đóng quyền nhận trước cleanup, gọi Close hai lần và xác nhận token/counters không đổi ở lần sau.
- [ ] Giữ Desk_B Idle với counters bằng 0 và tạo Desk mới cho từng ca độc lập.
- [ ] Tách LogicDriver có hard kết quả khỏi RuntimeDriver/map soft; rà cả property và literal không có exec chạy.
- [ ] Bàn giao đường graph với root/hướng/filter/depth, không diễn giải graph thành phép đo bộ nhớ.
- [ ] Đánh dấu riêng manual, load thật, packaged availability và residency; observed chưa có phải để null/NOT RUN hoặc nêu blocker.
- [ ] Thu hồi field/Component/Actor đúng owner; không ghi CloseTicket là hủy I/O, ép GC hoặc global unload.

Hard reference biểu diễn nội dung bắt buộc; soft reference dời thời điểm yêu cầu. Thiết kế đúng phải có hợp đồng, owner, lỗi và bằng chứng, không chỉ đổi kiểu biến sang soft.

## Tài liệu tham khảo

Các liên kết trong bài và sáu nguồn nền tảng sau đều là tài liệu Epic. Phần khái niệm dùng UE 5.6; Native API được ghi 5.5, hai node async đang được website phục vụ ở 5.9 nên cần đối chiếu tooltip phiên bản cài đặt.

1. [Referencing Assets — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/referencing-assets-in-unreal-engine?application_version=5.6): hard/soft và đích tham chiếu.
2. [Asynchronous Asset Loading — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asynchronous-asset-loading-in-unreal-engine?application_version=5.6): load theo yêu cầu và giữ nội dung sau callback.
3. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): soft/weak/strong và GC.
4. [Reference Viewer — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): cạnh phụ thuộc, hướng, filter và độ sâu.
5. [Asset Management — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-management-in-unreal-engine?application_version=5.6): audit và quy tắc phân phối.
6. [Packaging Projects — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): build/cook/stage/package và kiểm trên target.
