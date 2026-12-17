# Tổ chức Root Component, socket và điểm gắn đối tượng

> **Trọng tâm bài học:** Tổ chức Root Component ổn định, anchor theo ý nghĩa tính năng và socket theo hình dạng để thay biểu diễn mà vẫn kiểm chứng đúng các điểm gắn. **Nguyên tắc cốt lõi:** Chốt provider, phạm vi asset và bất biến trước khi bind; tên socket, transform trả về hay ảnh đẹp không thay cho dữ liệu existence, parent và trạng thái đã được chấp nhận.

Một bệ trưng bày có thể đổi kiểu vỏ nhưng vẫn giữ bảng thông tin ở nơi dễ đọc. Ngược lại, một huy hiệu nhỏ đặt trên mặt vỏ phải đi theo điểm gá của đúng mẫu vỏ đó. Nếu đặt cả hai dưới mesh chỉ vì “chúng cùng thuộc một Actor”, lần thay mesh tiếp theo có thể làm bảng thông tin chạy sai chỗ hoặc huy hiệu bám vào một điểm không còn tồn tại.

Bài này tổ chức hai nhu cầu ấy thành hai nhánh riêng: **điểm ngữ nghĩa của tính năng** và **điểm gá thuộc hình dạng**. Root ổn định không giải quyết mọi bài toán attachment; socket có cùng tên cũng chưa đủ để hai asset có cùng hợp đồng.

## Mục tiêu học tập

Sau khi hoàn thành, bạn cần làm được sáu việc:

1. Xác định Root Component của host và giải thích vì sao không chọn nó chỉ theo mesh đang hiển thị.
2. Chọn Scene Component anchor hoặc mesh socket theo ý nghĩa của điểm gắn.
3. Phân biệt nơi lưu socket, Component cung cấp socket và Component/Actor đang được gắn.
4. Dựng một host có hai loại marker, đổi mesh mà không làm trôi marker thuộc tính năng.
5. Xử lý socket thiếu bằng trạng thái chặn hoặc fallback đã khai báo, không mặc nhiên xem transform trả về là bằng chứng hợp lệ.
6. Đối chiếu parent, socket, owner và các tọa độ dự kiến trước khi công nhận cấu hình.

Các bảng số trong bài là **kết quả suy ra từ fixture**, không phải báo cáo đã chạy Unreal. Người học phải điền dữ liệu quan sát khi thực hành; không chuyển nhãn NOT RUN thành PASS chỉ bằng cách chép bảng.

## 1. Root là mốc của host, không phải tên khác của mesh

Unreal lấy Transform của Actor từ Root Component khi Actor có root thích hợp. Vì thế, chọn root là chọn mốc để định vị host, không đơn giản là chọn thứ đang to nhất trong Viewport. [Actors, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6)

Xét một Actor bệ thông tin:

```text
BP_PointHost
└─ HostRoot
   ├─ VisualMesh
   ├─ InfoAnchor
   └─ FallbackAnchor
```

Trong thiết kế của bài:

- `HostRoot` là Scene Component, giữ mốc đặt host.
- `VisualMesh` là Static Mesh Component, chỉ giữ hình dáng vỏ.
- `InfoAnchor` là vị trí bảng thông tin được thiết kế theo bố cục của tính năng.
- `FallbackAnchor` là nơi tạm hiển thị huy hiệu khi người gọi đã cho phép phương án thay thế.

Đây là một quyết định kiến trúc của fixture, không phải yêu cầu mọi Actor phải dùng Scene Component làm root. Một vật chịu mô phỏng vật lý hoặc cần collision làm gốc chuyển động có thể cần cấu trúc khác. Chọn root không xét movement/physics rồi mới “sửa cho hết lệch” bằng offset thường tạo thêm vấn đề.

Root ở đây là một Component cụ thể của từng instance. Hai instance cùng Blueprint không chia sẻ một `HostRoot` trong World. Blueprint lưu mẫu cấu trúc; mỗi host được đặt có bộ Component của mình.

Cũng cần tách ba hành động:

| Hành động | Điều được thay đổi trong fixture | Điều không tự xảy ra |
|---|---|---|
| Di chuyển host | Transform của `HostRoot` | Không chỉnh dữ liệu socket của mesh asset |
| Đổi asset của `VisualMesh` | Hình dáng và tập socket do asset mới cung cấp | Không đổi root của host |
| Đổi parent của một marker | Đường truyền Transform của marker | Không chuyển marker sang Actor owner mới |

## 2. Chọn điểm gắn theo hợp đồng công việc

Scene Components có Transform và có thể tạo cây attachment. Một Scene Component có một attachment parent tại một thời điểm; cây không cho phép chu trình. Đây là nền tảng để đặt các nhánh không gian, không phải lý do để mọi dữ liệu hành vi đều phải thành một nhánh. [Components, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6)

Trong bài, có ba ứng viên:

| Ứng viên | Ai định nghĩa vị trí? | Khi nào chọn? | Rủi ro nếu dùng sai vai |
|---|---|---|---|
| Scene Component anchor | Blueprint/thiết kế host | Điểm thuộc bố cục hoặc ý nghĩa tính năng | Offset có thể bị kéo theo vỏ nếu đặt dưới mesh không phù hợp |
| Static Mesh socket | Static Mesh asset | Điểm phụ thuộc hình dạng của mẫu vỏ | Mesh mới có thể thiếu socket hoặc đặt nó khác nghĩa |
| Skeletal Mesh socket | Skeleton hoặc Skeletal Mesh theo loại socket | Điểm cần theo một bone hoặc cấu trúc có hoạt ảnh | Chọn nhầm phạm vi asset, bone hoặc pose làm điểm không còn như dự kiến |

Bảng thông tin “đứng phía trước bệ để người dùng đọc” thuộc host. Nó không cần biết đỉnh nào của mesh đang được import. Vì vậy `InfoAnchor` đặt trực tiếp dưới `HostRoot`.

Huy hiệu “gắn lên mặt bên có vị trí gá trên mẫu vỏ” thuộc hình dạng. Vì vậy `BadgeMarker` lấy điểm từ socket trên `VisualMesh`.

Nếu artist sửa vỏ từ loại A sang B, điểm gá huy hiệu có thể đổi. Đó là thay đổi mong muốn. Bảng thông tin vẫn giữ vị trí theo bố cục host. Đó cũng là thay đổi mong muốn: **nó không đổi**.

Một anchor có thể là nơi attach các phần trình bày, nhưng bản thân nó không chứng minh phần đó đủ collision, có thể tương tác hoặc được quyền kích hoạt gameplay. Bài chỉ nghiệm thu cấu trúc điểm gắn và vị trí, chưa nghiệm thu tương tác của người chơi.

## 3. Một tên socket chưa phải hợp đồng thay thế asset

Tên `Mount_Badge` là khóa tra cứu. Hợp đồng của bài còn gồm:

```text
Contract ID: Exhibit.BadgeMount.v1
Meaning: origin của marker nằm tại điểm gá huy hiệu trên vỏ
Provider: VisualMesh của đúng host
Socket name: Mount_Badge
Local +X: hướng đưa hình huy hiệu ra ngoài mặt gá
Local +Z: hướng lên trong mẫu thử
Marker offset: origin tại socket; phần hình nằm lệch +X 10 cm
Scale conditions: host và VisualMesh đều (1,1,1)
Missing policy: mặc định chặn; fallback chỉ khi được yêu cầu rõ
```

`Exhibit.BadgeMount.v1` là quy ước tự đặt cho sản phẩm học tập này, không phải version API của Unreal. Hai asset có cùng tên socket nhưng khác hướng trục không nhất thiết cùng đáp ứng quy ước.

Ví dụ:

- Artist đặt `Mount_Badge` ở đúng vị trí nhưng xoay trục X vào trong vỏ. Huy hiệu vẫn attach thành công nhưng hình bị chôn vào vỏ.
- Asset B có socket đúng tên trên mặt khác. Nó có thể hợp lệ nếu thay đổi ấy nằm trong đặc tả.
- Asset C bỏ socket. Không được coi origin của Component là “gần giống”.
- Asset D giữ socket nhưng scale cơ sở hoặc pivot đã đổi. Cần nghiệm thu lại thay vì chỉ đánh dấu “tên vẫn tồn tại”.

Một bản kê cấu hình nên ghi rõ:

| Mục | Ví dụ trong bài | Vì sao cần giữ? |
|---|---|---|
| Host class | `BP_PointHost` | Đọc đúng mẫu cây Component |
| Provider Component | `VisualMesh` của host đang xét | Không nhầm mesh trưng bày khác |
| Asset reference | `SM_Panel_A` hoặc `SM_Panel_B` | Socket là dữ liệu của mẫu vỏ cụ thể |
| Contract | `Exhibit.BadgeMount.v1` | Giải thích nghĩa vị trí và hướng |
| Socket | `Mount_Badge` | Khóa cần kiểm tra |
| Binding mode | Socket/Fallback/Blocked | Không che điều kiện thiếu |
| Marker identity | `BadgeMarker` của chính host | Phát hiện gắn nhầm instance |

Không dùng Actor label trong Outliner làm danh tính duy nhất của provider. Label có thể đổi; trong graph của host, kéo trực tiếp reference tới Component của chính nó sẽ rõ hơn việc quét toàn World theo tên.

## 4. Socket nằm ở asset nào và ai chịu ảnh hưởng khi sửa?

### 4.1. Static Mesh socket

Socket của Static Mesh được tạo và chỉnh trong Static Mesh Editor. Trong UE 5.6, tài liệu Epic hướng dẫn mở Socket Manager, tạo socket rồi đặt Transform tương đối của nó. Lưu mesh asset để giữ thay đổi. [Using Sockets With Static Meshes, Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-sockets-with-static-meshes-in-unreal-engine?application_version=5.6)

Đối với fixture, chỉ chỉnh các bản mesh nằm trong folder học tập. Không chỉnh trực tiếp Cube của Engine rồi làm mọi ví dụ sau phụ thuộc một tài nguyên đã bị thay đổi ngoài ý muốn.

Nếu hai host cùng tham chiếu `SM_Panel_A`, sửa socket trong asset đó là sửa nguồn dùng chung. Nó không phải một offset riêng chỉ cho host đang được chọn. Muốn so sánh hai cách gá độc lập, bài dùng hai mesh asset riêng.

### 4.2. Skeleton socket và Mesh socket

Với Skeletal Mesh, socket thường được tạo dưới bone trong Skeleton Tree. Tài liệu Epic phân biệt socket lưu trên Skeleton với Mesh Socket dành riêng cho một Skeletal Mesh. Chỉnh loại nào thì phải lưu đúng asset tương ứng. [Skeletal Mesh Sockets, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-sockets-in-unreal-engine?application_version=5.6)

Khi chuyển kiến trúc của bài sang một bảng hướng dẫn gắn trên mô hình robot hoạt ảnh, cần hỏi:

1. Điểm phải theo bone nào?
2. Nó dùng chung cho các mesh có cùng Skeleton hay chỉ một mẫu?
3. Pose/animation nào là điều kiện nghiệm thu?
4. Các mức chi tiết và cấu hình cập nhật bone có ảnh hưởng không?
5. Có phải giữ bảng đọc được trong không gian host thay vì cho nó lắc theo bone?

Đó là một nhánh mở rộng có đầu vào khác. Không được lấy kết quả static của bài này làm bằng chứng đã kiểm tra animated socket.

### 4.3. Socket không phải Component con

Socket không thêm một Scene Component riêng vào cây `BP_PointHost`. `BadgeMarker` là Component; `Mount_Badge` là tên điểm do provider cung cấp. Bằng chứng cần ghi cả parent Component và socket name, không chỉ chụp một cây có “thứ gì đó nằm dưới VisualMesh”.

## 5. Sản phẩm mẫu: dựng PointContract

### 5.1. Phạm vi và đầu vào

Tạo folder riêng `/Game/PointContract` và map `L_PointContract`. Dùng dự án thử của mình; không thêm plugin, mạng, lưu tiến trình, Skeletal Mesh hay physics vào tuyến cơ sở.

Tạo:

- ba Static Mesh asset `SM_Panel_A`, `SM_Panel_B`, `SM_Panel_NoSocket`;
- một Blueprint Actor `BP_PointHost`;
- một Blueprint Enum `EPointVariant` gồm `A`, `B`, `MissingSocket`;
- một Blueprint Enum `EBindResult` gồm `Unconfigured`, `ReadySocket`, `ReadyFallback`, `RejectedInput`, `BlockedMesh`, `BlockedMissingSocket`, `BlockedAttach`.

Ba mesh là bản sao được quản lý của cùng Cube chuẩn 100 cm, pivot giữa. Nếu nguồn của bạn không có kích thước đó, dừng và dùng nguồn phù hợp hoặc sửa đặc tả số. Đừng làm cho bảng toán “đúng” bằng cách đổi scale âm thầm.

Bài dùng một màu khác nhau cho mỗi mẫu vỏ để dễ nhận diện. Màu chỉ là dấu hiệu hỗ trợ, không thay đường dẫn asset trong báo cáo.

### 5.2. Cây Component trước khi bind

Tạo Scene Component `HostRoot` và đặt làm root. Sau đó tạo cây:

```text
BP_PointHost
└─ HostRoot : SceneComponent
   ├─ VisualMesh : StaticMeshComponent
   ├─ InfoAnchor : SceneComponent
   │  └─ InfoMarker : SceneComponent
   │     └─ InfoText : TextRenderComponent
   ├─ FallbackAnchor : SceneComponent
   └─ BadgeMarker : SceneComponent
      └─ BadgeShape : StaticMeshComponent
```

`BadgeMarker` bắt đầu dưới root để dễ dựng mẫu. Graph bind sẽ đổi parent của chính Component này; không tạo thêm một marker mới sau mỗi lần đổi vỏ.

Tất cả Component trong cây do host tạo. Attachment không dùng để chuyển quyền sở hữu. `GetOwner` của Component đi theo quan hệ sở hữu của nó, không phải một phép lấy attachment parent. [UActorComponent::GetOwner, Epic API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UActorComponent/GetOwner?application_version=5.5)

### 5.3. Bảng Transform chuẩn

Trong bảng dưới, Location là tương đối với parent trong cây vừa dựng. Rotation là Pitch/Yaw/Roll; tất cả giá trị độ. Scale bằng 1 trừ hình huy hiệu.

| Component | Location cm | Pitch/Yaw/Roll | Scale |
|---|---|---|---|
| `HostRoot` | do Actor instance đặt trong Level | do Actor instance đặt | (1,1,1) |
| `VisualMesh` | (0,0,50) | (0,0,0) | (1,1,1) |
| `InfoAnchor` | (0,-80,120) | (0,0,0) | (1,1,1) |
| `InfoMarker` | (0,0,0) | (0,0,0) | (1,1,1) |
| `InfoText` | (0,0,0) | (0,0,0) | (1,1,1) |
| `FallbackAnchor` | (0,80,120) | (0,0,0) | (1,1,1) |
| `BadgeMarker` | không nghiệm thu vị trí trước bind | (0,0,0) | (1,1,1) |
| `BadgeShape` | (10,0,0) | (0,0,0) | (0.2,0.1,0.2) |

Gán Cube 100 cm cho `BadgeShape`. Kích thước hình là 20 × 10 × 20 cm. Tâm hình lệch +X 10 cm so với marker để toàn bộ bề dày theo X nằm từ mặt gá ra ngoài, thay vì chôn một nửa vào vỏ.

Đặt `InfoText` có chuỗi nhận diện host, chẳng hạn “POINT A”. Tinh chỉnh font hoặc World Size chỉ để đọc; không đổi Transform trong khi đối chiếu số. Nếu hướng chữ khó nhìn, đổi vị trí camera trước. Mọi sửa orientation dùng để trình bày phải được ghi thêm vào đặc tả, không giấu trong dữ liệu đối chiếu.

Đặt các Primitive tham gia thử là Movable, tắt Simulate Physics và tắt collision. Không có bài kiểm chứng va chạm trong tuyến này. Movable là lựa chọn phù hợp với dữ liệu thử có đổi hình/di chuyển trong gameplay; nó không phải lý do để mọi mesh của cả game đều Movable. [Actor Mobility, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-mobility-in-unreal-engine?application_version=5.6)

Tắt Actor Tick: thiết kế này thay đổi theo lệnh, không cần cập nhật attachment lại mỗi frame.

### 5.4. Hai instance để làm đối chứng

Đặt hai instance và ghi rõ:

| Instance | Actor Location cm | Pitch/Yaw/Roll | Scale |
|---|---|---|---|
| `Host_A` | (1000,200,0) | (0,90,0) | (1,1,1) |
| `Host_B` | (1400,200,0) | (0,0,0) | (1,1,1) |

Không attach hai host với nhau. Tất cả absolute transform flags để theo cấu hình tương đối thông thường; không dùng negative/nonuniform scale trong baseline.

## 6. Tạo hai bộ socket và một trường hợp thiếu

### 6.1. Mẫu A

Mở `SM_Panel_A` trong Static Mesh Editor. Mở Socket Manager theo giao diện phiên bản đang dùng, tạo tên `Mount_Badge` và nhập:

```text
Relative Location = (50, 0, 0) cm
Relative Rotation = Pitch 0, Yaw 0, Roll 0
Relative Scale = (1, 1, 1)
```

Với Cube pivot giữa, đây là điểm giữa mặt +X. Ghi lại đường dẫn asset và ảnh socket axes, rồi Save.

### 6.2. Mẫu B

Mở `SM_Panel_B`, tạo socket cùng tên nhưng nhập:

```text
Relative Location = (-50, 0, 30) cm
Relative Rotation = Pitch 0, Yaw 180, Roll 0
Relative Scale = (1, 1, 1)
```

Điểm này nằm trên mặt -X, cao hơn tâm vỏ 30 cm. Trục +X của socket hướng ra phía -X của mesh; `BadgeShape` vẫn dùng offset +X 10 cm trong không gian marker.

Vì thay cả vị trí lẫn hướng điểm gá, B kiểm tra tốt hơn việc chỉ đổi màu một mesh có socket y hệt.

### 6.3. Mẫu không có socket

Mở `SM_Panel_NoSocket` và xác nhận không có `Mount_Badge`. Nếu tạo nó bằng cách duplicate A, phải loại socket trên **bản riêng này**, không sửa A. Lưu và đọc lại tập socket để xác nhận.

Đây là ca dữ liệu lỗi có chủ ý. Không sửa bằng cách nhập tạm socket rồi tiếp tục gọi ca “missing”.

### 6.4. Hai lớp kiểm tra

- **Tồn tại:** provider hiện tại có tên cần dùng không?
- **Ngữ nghĩa:** điểm có đúng vị trí, hướng và phạm vi asset mà hợp đồng yêu cầu không?

`DoesSocketExist` giúp lớp thứ nhất. Việc nhìn tên trả true không tự chứng minh lớp thứ hai. API của Static Mesh Component có các thao tác kiểm socket và lấy transform để bạn thu bằng chứng. [UStaticMeshComponent, Epic API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5)

## 7. Bind marker bằng một đường có trạng thái rõ ràng

### 7.1. Dữ liệu và trách nhiệm

Trong `BP_PointHost`, tạo:

| Biến | Kiểu | Mặc định/ý nghĩa |
|---|---|---|
| `MeshA` | Static Mesh Object Reference | `SM_Panel_A` |
| `MeshB` | Static Mesh Object Reference | `SM_Panel_B` |
| `MeshMissing` | Static Mesh Object Reference | `SM_Panel_NoSocket` |
| `SocketName` | Name | `Mount_Badge`, không sửa trong các run chuẩn |
| `InitialVariant` | `EPointVariant` | A, có thể chỉnh từng instance |
| `bInitialAllowFallback` | Boolean | false |
| `LastResult` | `EBindResult` | Unconfigured, chỉ host cập nhật |
| `CommittedVariant` | `EPointVariant` | chỉ đọc khi kết quả cho biết tuyến đã commit |
| `bBindingReady` | Boolean | false trước bind và khi bị chặn |

Dùng Object Reference cho các mesh được biết trước. Name giữ khóa socket, không giữ cả lý do thiết kế. Quy tắc public/Instance Editable của biến cần được cấu hình có chủ ý; không mở mọi biến trạng thái ra cho các caller ghi trực tiếp. [Blueprint Variables, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6)

Tạo function `ApplyVariant(Variant, AllowFallback)` trả `EBindResult`. Đây là API của Blueprint học tập, không phải function có sẵn của Unreal. Nó điều phối chọn mesh và bind; caller không lần lượt kéo `SetStaticMesh` rồi attach theo một cách khác.

### 7.2. Quy tắc thất bại phải được nói trước

Có hai loại thất bại khác nhau:

- **Input bị từ chối trước mutation:** mesh reference không hợp lệ. Giữ cấu hình, LastResult và bBindingReady đang dùng; Return của yêu cầu là RejectedInput, không phải kết quả bind mới.
- **Cấu hình mới đã đổi nhưng bind không đạt:** VisualMesh có thể đã dùng variant mới, nhưng BadgeShape phải bị ẩn và binding không ready. Đây là Blocked, không phải một lần rollback hoàn chỉnh.

Bài cố ý không hứa transaction xuyên mọi lời gọi engine. Nếu sản phẩm yêu cầu “chỉ đổi hình khi toàn bộ binding đã được kiểm chứng”, cần thiết kế staging/rollback riêng và kiểm thử thêm. ### 7.3. Đường graph cơ sở

Giả mã dưới là chỉ dẫn nối graph theo thứ tự, không phải mã Unreal để dán vào compiler:

```text
ApplyVariant(Variant, AllowFallback):

  RequestedMesh = chọn MeshA / MeshB / MeshMissing theo Variant

  nếu RequestedMesh không hợp lệ:
      trả RejectedInput
      không detach, không đổi mesh hay binding hiện tại

  bBindingReady = false
  BadgeShape.SetVisibility(false)
  BadgeMarker.DetachFromComponent(
      LocationRule = KeepWorld,
      RotationRule = KeepWorld,
      ScaleRule = KeepWorld)

  VisualMesh.SetStaticMesh(RequestedMesh)
  nếu VisualMesh.GetStaticMesh() khác RequestedMesh:
      LastResult = BlockedMesh
      trả LastResult

  nếu VisualMesh.DoesSocketExist(SocketName):
      Parent = VisualMesh
      ChosenSocket = SocketName
      CandidateResult = ReadySocket
  ngược lại nếu AllowFallback:
      Parent = FallbackAnchor
      ChosenSocket = None
      CandidateResult = ReadyFallback
  ngược lại:
      LastResult = BlockedMissingSocket
      trả LastResult

  Attached = BadgeMarker.AttachComponentToComponent(
      Parent,
      ChosenSocket,
      LocationRule = SnapToTarget,
      RotationRule = SnapToTarget,
      ScaleRule = SnapToTarget,
      WeldSimulatedBodies = false)

  nếu Attached là false:
      LastResult = BlockedAttach
      trả LastResult

  nếu GetAttachParent(BadgeMarker) khác Parent:
      LastResult = BlockedAttach
      trả LastResult

  nếu GetAttachSocketName(BadgeMarker) khác ChosenSocket:
      LastResult = BlockedAttach
      trả LastResult

  CommittedVariant = Variant
  LastResult = CandidateResult
  bBindingReady = true
  BadgeShape.SetVisibility(true)
  trả LastResult
```

Các dòng gọi trên được viết ngắn để đọc luồng. Khi nối Blueprint:

1. Kéo reference `BadgeMarker` vào graph, từ nó tạo node **Attach Component To Component**.
2. Target phải là `BadgeMarker`, không phải `BadgeShape`. Nếu attach shape, marker sẽ không đại diện đúng điểm gá nữa.
3. Parent nối đúng Component được chọn; Socket Name là tên ở nhánh socket, None ở nhánh anchor.
4. Đặt rõ cả ba rule và Weld=false, không dựa mặc định của node.
5. Nối Return Value sang Branch rồi mới cập nhật trạng thái ready.
6. Lấy Get Attach Parent/Get Attach Socket Name từ cùng `BadgeMarker` để đọc lại.
7. Cập nhật InfoText sau khi có kết quả, dùng chuỗi cho biết Socket, Fallback hoặc Blocked.

API attachment Component có kết quả thành công/thất bại và rule riêng cho các phần Transform; việc không weld trong fixture là lựa chọn có chủ đích. [USceneComponent::K2_AttachToComponent, Epic API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent/K2_AttachToComponent?application_version=5.5)

`SetStaticMesh` là thao tác đổi asset của instance Component. Với bài này, xác nhận bằng reference sau lời gọi; không dùng một cờ “đã thay đổi” đơn lẻ làm chứng cứ binding hợp lệ. [UStaticMeshComponent::SetStaticMesh, Epic API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent/SetStaticMesh?application_version=5.5)

### 7.4. Khởi tạo và làm lại

Trong BeginPlay, gọi `ApplyVariant(InitialVariant, bInitialAllowFallback)` đúng cho `Self`. Không gọi nó từ Tick.

Để thử các variant bằng tay, trong Level Blueprint tạo reference trực tiếp tới `Host_A`, dùng các Custom Event được đặt tên theo run và gọi function trên reference đó. Cơ chế gọi event có thể dùng input thử của dự án hoặc breakpoint/debug tools; phải ghi rõ cách kích hoạt mà mình thật sự dùng. Mỗi run dưới đây bắt đầu bằng Stop rồi Play mới từ cùng baseline, không cộng dồn trạng thái.

Không đặt cùng một lệnh trong cả BeginPlay host và BeginPlay Level rồi dựa vào một thứ tự ngầm. Tuyến cơ sở chỉ cần host khởi tạo A. Sau khi người thử xác nhận R0 ready bằng dữ liệu, mới gửi lệnh đổi tiếp theo.

### 7.5. Lấy transform không thay cho kiểm socket

Một lời gọi Get Socket Transform có thể trả transform Component khi không tìm thấy socket. Vì thế, “có một vector hợp lý” không xác nhận dữ liệu hợp lệ. Kiểm tên tồn tại trước, sau đó mới đọc transform trong World để so số. [USceneComponent::GetSocketTransform, Epic API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent/GetSocketTransform?application_version=5.5)

Không kết luận thiếu socket từ vị trí bằng origin, vì một socket hợp lệ hoàn toàn có thể được author ở origin. Phép kiểm tồn tại và phép kiểm vị trí có nhiệm vụ khác nhau.

```mermaid
flowchart TD
    A["Yêu cầu đổi variant"] --> B["Chọn mesh đã khai báo"]
    B --> C{"Input hợp lệ?"}
    C -- Không --> D["RejectedInput, giữ cấu hình đang có"]
    C -- Có --> E["Ẩn badge, bỏ binding cũ, đổi VisualMesh"]
    E --> F{"Đúng mesh đã yêu cầu?"}
    F -- Không --> G["BlockedMesh, không ready"]
    F -- Có --> H{"Có Mount_Badge?"}
    H -- Có --> I["Parent VisualMesh và socket"]
    H -- Không --> J{"Đã cho phép fallback?"}
    J -- Không --> K["BlockedMissingSocket, badge ẩn"]
    J -- Có --> L["Parent FallbackAnchor, socket None"]
    I --> M["Attach với rule rõ, không weld"]
    L --> M
    M --> N{"Return và readback parent/socket đúng?"}
    N -- Không --> O["BlockedAttach, badge ẩn"]
    N -- Có --> P["Ghi binding mode, hiện badge"]
    P --> Q["So số và giới hạn trước nghiệm thu"]
```

## 8. Bảy lượt đối chiếu không cộng dồn

### 8.1. Cách tính áp dụng trong bài

Chỉ xét rotation yaw, scale bằng 1 và các offset đã nêu. Với `Host_A` yaw +90°, vector local `(x,y,z)` trở thành world delta `(-y,x,z)`.

Ví dụ `InfoAnchor` local `(0,-80,120)`:

```text
World delta = (80, 0, 120)
Host_A = (1000, 200, 0)
InfoAnchor world = (1080, 200, 120)
```

Đây là phép tính hình học theo điều kiện fixture. Nó không thay thế việc đọc transform thực tế khi parent có nonuniform scale, absolute flags, animation hoặc physics.

Chấp nhận sai số đề xuất cho bàn thử: vị trí 0.1 cm, góc 0.1 độ sau chuẩn hóa và scale 0.001. Đây là ngưỡng do bài chọn, không phải độ chính xác mặc định được engine bảo đảm.

### 8.2. R0 — A hợp lệ

Play từ baseline, để `Host_A` khởi tạo A, fallback=false. Đọc:

| Mốc | World Location dự kiến cm | World Yaw dự kiến |
|---|---|---:|
| `HostRoot` | (1000,200,0) | 90 |
| `VisualMesh` origin | (1000,200,50) | 90 |
| `InfoMarker` origin | (1080,200,120) | 90 |
| `BadgeMarker` origin | (1000,250,50) | 90 |
| `BadgeShape` center | (1000,260,50) | 90 |

Kết quả mong muốn: ReadySocket, BadgeMarker parent=VisualMesh, socket=Mount_Badge, BadgeShape visible.

Tâm BadgeShape khác origin marker 10 cm theo hướng socket. Nếu đọc vị trí của shape nhưng so với bảng marker, bạn sẽ tự tạo một “lỗi 10 cm” không có thật.

### 8.3. R1 — di chuyển host

Làm mới từ baseline A. Di chuyển `Host_A` thêm 100 cm World X bằng một thao tác đã ghi rõ; không thay đổi các Component tương đối.

Kỳ vọng:

| Mốc | World Location cm |
|---|---|
| `HostRoot` | (1100,200,0) |
| `InfoMarker` | (1180,200,120) |
| `BadgeMarker` | (1100,250,50) |
| `BadgeShape` | (1100,260,50) |

Cả hai marker đi theo host, dù một nhánh là anchor và một nhánh là socket. Thí nghiệm này một mình chưa phân biệt được hai kiến trúc; cần R2.

### 8.4. R2 — đổi A sang B

Làm mới baseline, chờ A ready rồi gọi `ApplyVariant(B, false)` trên Host_A.

| Mốc | World Location cm | Yaw |
|---|---|---:|
| `HostRoot` | (1000,200,0) | 90 |
| `VisualMesh` origin | (1000,200,50) | 90 |
| `InfoMarker` | (1080,200,120) | 90 |
| `BadgeMarker` | (1000,150,80) | -90 |
| `BadgeShape` center | (1000,140,80) | -90 |

Yaw 270° và -90° biểu diễn cùng hướng trong phép thử này; đừng báo FAIL chỉ vì cách hiển thị chuẩn hóa khác.

R2 là bằng chứng chính: InfoMarker giữ bố cục host, BadgeMarker theo dữ liệu gá của B. `HostRoot` không đổi. Huy hiệu vẫn có cùng hình và offset; không dùng một offset khác riêng cho B để che socket sai.

### 8.5. R3 — thiếu socket, không cho fallback

Làm mới baseline A, sau đó yêu cầu MissingSocket với AllowFallback=false.

Kỳ vọng:

- VisualMesh đã dùng `SM_Panel_NoSocket` nếu bước đổi mesh thành công.
- `LastResult=BlockedMissingSocket`, `bBindingReady=false`.
- BadgeShape không hiển thị.
- BadgeMarker đã được detach theo thiết kế, không còn một socket bind được công nhận.
- Root và InfoAnchor giữ vị trí chuẩn.
- Báo cáo không ghi “đã fallback” và không ghi binding ready.

Vị trí world còn lại của marker ẩn không phải điểm gá hợp lệ của C. Nó chỉ có thể là transform được giữ lúc detach. Không dùng dữ liệu ấy làm tọa độ “socket không tên”.

Đây không phải rollback về A. Đầu ra bị chặn cho đến khi người thử áp dụng một variant hợp lệ hoặc cho phép fallback. Phân biệt ấy phải xuất hiện trong báo cáo.

### 8.6. R4 — thiếu socket, fallback được yêu cầu rõ

Làm mới baseline A, yêu cầu MissingSocket với AllowFallback=true.

| Mốc | World Location cm | Yaw |
|---|---|---:|
| `InfoMarker` | (1080,200,120) | 90 |
| `FallbackAnchor` | (920,200,120) | 90 |
| `BadgeMarker` | (920,200,120) | 90 |
| `BadgeShape` center | (920,210,120) | 90 |

Kỳ vọng: ReadyFallback, parent=FallbackAnchor, socket=None, BadgeShape visible. InfoText phải cho thấy đang fallback hoặc bằng chứng riêng phải ghi rõ điều đó.

R4 không chứng minh C đạt hợp đồng gá vỏ. Nó chứng minh tính năng có một cách hiển thị thay thế đã được chấp nhận. Nếu yêu cầu sản phẩm không cho điểm thay thế, kết quả này không đủ điều kiện bàn giao dù hình trông dễ đọc.

### 8.7. R5 — chỉ đổi offset của VisualMesh

Làm mới baseline, áp dụng B rồi, trong lượt thử riêng, đổi Relative Location của `VisualMesh` từ `(0,0,50)` sang `(20,0,50)`. Không đổi root hoặc InfoAnchor.

Kỳ vọng:

| Mốc | World Location cm |
|---|---|
| `VisualMesh` origin | (1000,220,50) |
| `InfoMarker` | (1080,200,120) |
| `BadgeMarker` | (1000,170,80) |
| `BadgeShape` center | (1000,160,80) |

Nếu InfoMarker cũng dịch theo, hãy kiểm tra nó có bị đặt dưới VisualMesh hay không. Không sửa công thức để hợp lý hóa một cây sai với đặc tả.

Khôi phục offset chuẩn trước các run khác. Không Save thử nghiệm này lên bản cấu hình chuẩn mà không chủ ý.

### 8.8. R6 — hai host độc lập

Làm mới baseline, cho cả hai host dùng A. Host_B yaw=0° nên có:

| Mốc của Host_B | World Location cm |
|---|---|
| `HostRoot` | (1400,200,0) |
| `VisualMesh` origin | (1400,200,50) |
| `InfoMarker` | (1400,120,120) |
| `BadgeMarker` | (1450,200,50) |
| `BadgeShape` center | (1460,200,50) |

Sau đó chỉ đổi Host_A sang B. Đọc lại Host_B, kỳ vọng không thay asset, parent, socket hoặc các số trên.

Nếu B đổi theo A, phân biệt hai khả năng: graph dùng nhầm reference instance, hoặc bạn đã sửa socket trên asset chung thay vì đổi asset của Component A. Hai nguyên nhân cần hai cách khôi phục khác nhau.

## 9. Giữ rõ kiến trúc C++ và nhánh skeletal

### 9.1. C++ khai báo cấu trúc trước, runtime bind sau

Nếu viết host bằng C++, tạo các default subobject và chọn root trong constructor. `SetupAttachment` được dùng để khai báo parent/socket mong muốn cho Component chưa đăng ký; attach có rule lúc chạy là công việc khác. [USceneComponent::SetupAttachment, Epic API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent/SetupAttachment?application_version=5.5)

Mẫu định hướng sau chỉ mô tả cấu trúc, không phải một class hoàn chỉnh để build:

```cpp
HostRoot = CreateDefaultSubobject<USceneComponent>(TEXT("HostRoot"));
SetRootComponent(HostRoot);

VisualMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VisualMesh"));
VisualMesh->SetupAttachment(HostRoot);

InfoAnchor = CreateDefaultSubobject<USceneComponent>(TEXT("InfoAnchor"));
InfoAnchor->SetupAttachment(HostRoot);

FallbackAnchor = CreateDefaultSubobject<USceneComponent>(TEXT("FallbackAnchor"));
FallbackAnchor->SetupAttachment(HostRoot);

BadgeMarker = CreateDefaultSubobject<USceneComponent>(TEXT("BadgeMarker"));
BadgeMarker->SetupAttachment(HostRoot);
```

Class thực tế còn cần khai báo member/property, includes, các phần trình bày và function bind. Không ghép đoạn này với graph tạo một bộ Component thứ hai cùng chức năng.

Đừng cố đổi Root Component sau mỗi lần đổi mesh để tiết kiệm một Scene Component mà không xem xét attachment, collision, movement và dữ liệu đã lưu. Bài giữ root ổn định chính để giảm phạm vi thay đổi khi biểu diễn đổi.

### 9.2. Theo bone không đồng nghĩa theo vị trí thế giới cố định

Một điểm gắn trên nhân vật hoạt ảnh có thể thay đổi theo pose. Nếu bảng thông tin cần ổn định so với vị trí host, gắn nó vào bone chỉ vì đã có socket tiện dùng có thể đi ngược mục tiêu.

Khi thật sự cần marker theo một bone:

- thay provider bằng đúng Skeletal Mesh Component;
- ghi asset Skeleton/Mesh, socket, bone và pose kiểm chứng;
- kiểm riêng các mesh có chung Skeleton nhưng cần offset khác;
- giữ `InfoAnchor` độc lập nếu thông tin không cần lắc theo animation;
- đọc transform ở mốc cập nhật phù hợp rồi mới so kết quả.

Không có Skeletal Mesh cụ thể trong đầu vào tuyến chính nên bài không đưa một bảng số pose giả làm kết quả chạy.

### 9.3. Gắn Actor ngoài là một hợp đồng khác

Trong fixture, cả hai marker là Component của host. Nếu đổi huy hiệu thành một Actor riêng, Attach Actor To Component gắn **root của Actor con** vào provider; cần thêm lifecycle, ownership nghiệp vụ và xử lý khi Actor con bị thay/hủy. [AActor::K2_AttachToComponent, Epic API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_AttachToComponent?application_version=5.5)

Không đổi node chỉ để làm mất một cảnh báo Target type rồi coi thiết kế không đổi. Đối tượng gắn khác thì bằng chứng identity và cleanup cũng khác.

## 10. Nghiệm thu bằng dữ liệu, không bằng ảnh đẹp

### 10.1. Bộ bằng chứng tối thiểu

Ghi cho mỗi run:

1. Phiên bản Unreal, map, host instance và run ID.
2. Variant yêu cầu, mesh reference đọc lại, fallback input.
3. LastResult và bBindingReady.
4. Root Component identity.
5. BadgeMarker owner, attach parent và socket name.
6. World Location/Yaw của các mốc trong bảng liên quan.
7. Visibility của BadgeShape.
8. Kết quả so với dự kiến và lỗi phát sinh.
9. Ảnh cây Component khi có ích, không chỉ ảnh phối cảnh.
10. Phần chưa kiểm thử.

Bảng runtime nên dùng object path/name đủ phân biệt hai instance. Chuỗi hiển thị có thể thay giữa PIE và phiên khác; không viết điều kiện chỉ hợp lệ khi tên có đúng hậu tố một phiên trước.

Một mẫu kết quả tham chiếu cho R2:

```json
{
  "fixture": "PointContract",
  "run": "R2",
  "hostLabel": "Host_A",
  "expected": {
    "variant": "B",
    "mesh": "/Game/PointContract/SM_Panel_B",
    "result": "ReadySocket",
    "bindingReady": true,
    "parentComponent": "VisualMesh of Host_A",
    "socket": "Mount_Badge",
    "rootWorldCm": [1000, 200, 0],
    "infoMarkerWorldCm": [1080, 200, 120],
    "badgeMarkerWorldCm": [1000, 150, 80],
    "badgeShapeWorldCm": [1000, 140, 80],
    "badgeWorldYawDeg": -90,
    "badgeVisible": true
  },
  "observed": null,
  "executionStatus": "NOT RUN",
  "limitations": [
    "No physics or collision validation",
    "No animated socket validation",
    "No packaged build validation"
  ]
}
```

`observed=null` không phải PASS. Khi thực hành, ghi bản observed riêng, đừng thay trực tiếp các giá trị expected bằng số đo rồi làm mất căn cứ đối chiếu.

Bàn giao đầu-cuối gồm map `/Game/PointContract/L_PointContract`, Blueprint `BP_PointHost`, ba mesh đã lưu và hồ sơ riêng cho R0–R6. Đường dẫn asset chỉ là một phần danh tính: mỗi hồ sơ còn phải ghi provider/marker của đúng instance và mốc đọc sau lệnh. Dùng các cổng dưới đây để nối đầu vào, thao tác và kết quả, thay vì gom mọi quan sát thành một chữ “socket đạt”.

| Cổng | Given → When | Expected để đối chiếu | Observed và trạng thái ban đầu |
|---|---|---|---|
| PC-G0 | Cube datum, cây và baseline đúng → khởi tạo A ở R0 | Root/InfoMarker theo bảng; badge ReadySocket, parent đúng VisualMesh, socket Mount_Badge, visible=true | Chưa thu; NOT RUN |
| PC-G1 | Khởi động lại từ cùng baseline → dịch host ở R1 rồi đổi B trong lượt R2 riêng | R1 cả hai nhánh theo host; R2 InfoMarker giữ (1080,200,120), BadgeMarker tới (1000,150,80), không đổi root | Chưa thu; NOT RUN |
| PC-G2 | Baseline A ready → MissingSocket ở R3, fallback=false | Mesh missing đã commit nếu đổi thành công; BlockedMissingSocket, not-ready và badge ẩn; không báo rollback về A | Chưa thu; NOT RUN |
| PC-G3 | Baseline A ready mới → MissingSocket ở R4, fallback=true | ReadyFallback, parent FallbackAnchor, socket None; marker (920,200,120); vẫn ghi thiếu socket của asset | Chưa thu; NOT RUN |
| PC-G4 | Baseline phục hồi trước mỗi lượt → R5 đổi riêng VisualMesh, R6 đổi riêng Host_A | R5 InfoMarker giữ nguyên còn badge theo offset; R6 asset, parent/socket và các mốc Host_B không đổi | Chưa thu; NOT RUN |
| PC-G5 | Dừng các run, phục hồi cấu hình chuẩn → lưu và mở lại map/Blueprint/mesh | Tập socket, reference và baseline chuẩn còn đúng; không nhận dữ liệu runtime làm cấu hình đã lưu | Chưa thu; NOT RUN |

Mỗi cổng chỉ nhận PASS khi đã có bản observed tương ứng và sai số trong ngưỡng mục 8.1. Sai dữ kiện quan sát là FAIL; thiếu baseline, lỗi Save hoặc chưa xác nhận đúng asset là BLOCKED và ghi điểm dừng. NOT RUN giữ nguyên cho lượt chưa làm; ReadyFallback được chấp nhận theo policy không nâng asset missing thành đạt socket contract. Nếu chuyển sang physics, skeletal hoặc marker Actor ngoài, mở ca riêng thay vì dùng bộ cổng static này để duyệt phần chưa kiểm.

### 10.2. Tiêu chí chấp nhận

| ID | Điều kiện đạt | Bằng chứng phải đọc |
|---|---|---|
| PC-01 | Host dùng đúng HostRoot | Root identity và Transform |
| PC-02 | Marker thông tin không nằm dưới VisualMesh | Parent chain |
| PC-03 | A có đúng điểm gá đã author | Asset/socket axes và R0 |
| PC-04 | B đổi điểm gá nhưng không đổi info layout | R2 cả parent lẫn số |
| PC-05 | Thiếu socket strict không hiển thị huy hiệu giả | R3 blocked/hidden/readback |
| PC-06 | Fallback chỉ chạy khi cho phép và có nhãn riêng | R4: parent=FallbackAnchor, socket=None, input và status |
| PC-07 | Visual offset chỉ ảnh hưởng nhánh cần đi theo nó | R5 |
| PC-08 | Hai host độc lập ở cấp Component instance | R6 và identity |
| PC-09 | Đã lưu đúng asset và mở lại cấu hình chuẩn | Readback sau phiên mới |
| PC-10 | Không biến phần chưa chạy thành kết luận đạt | Báo cáo NOT RUN/BLOCKED đúng thực tế |

### 10.3. Lưu và mở lại

Sau các run, dừng PIE. Phục hồi cấu hình chuẩn trong Editor, Save map, Blueprint và các mesh asset đã tạo. Mở lại map rồi kiểm cây, asset references và socket data trước khi bắt đầu một phiên chạy mới.

Không bấm Keep Simulation Changes để lưu ngầm các phép thử. Việc A dùng B trong một phiên runtime không tự đồng nghĩa InitialVariant của instance đã được lưu sang B.

Nếu Save lỗi hoặc không thể mở lại đúng asset, giữ bằng chứng và dừng nghiệm thu PC-09. Đừng gọi việc “vẫn thấy trong cửa sổ hiện tại” là dữ liệu đã lưu bền vững.

## 11. Vì sao tổ chức như vậy và khi nào phải dừng?

### 11.1. Bốn quyết định có lý do

**Một root ổn định thay cho mesh làm gốc của cả bố cục.** Fixture cần đổi hình vỏ mà không thay mốc đặt host. Một Scene root giúp tách điều đó. Đây không phải thiết kế cho vật ném hoặc rigid body; khi yêu cầu đổi, phải xem lại root.

**InfoAnchor thuộc root, BadgeMarker thuộc điểm gá mesh.** Cây diễn đạt hai bất biến khác nhau. R2 và R5 kiểm chứng chính sự khác biệt ấy; không cần một function “bù lại vị trí bảng” sau mỗi lần đổi mesh.

**Marker origin và hình marker là hai lớp.** BadgeMarker đáp ứng hợp đồng point; BadgeShape giữ offset hình học để không chôn vào mặt gá. Thay hình huy hiệu có thể chỉ đổi lớp con, không sửa mọi socket của các vỏ.

**Fallback là trạng thái được chấp nhận riêng, không là mặc định của API.** Nhờ đó người nhận biết thiếu dữ liệu vẫn tồn tại. Trong sản phẩm không được phép hiển thị sai điểm vật lý, caller giữ AllowFallback=false.

### 11.2. Những cổng dừng

- **Không xác nhận được Cube datum hoặc pivot:** không chạy đối chiếu số từ bảng.
- **Không rõ socket đang lưu trên asset nào:** không sửa “cho tới khi trông đúng”.
- **Asset mới cùng tên socket nhưng chưa xác nhận hướng:** chưa nhận là đáp ứng contract.
- **Attachment return/readback không khớp:** giữ badge ẩn, không ready.
- **Không đạt mobility/physics baseline:** tách tuyến mới, không giải thích mọi lệch bằng một số offset.
- **Cần thay đổi ownership hoặc hủy marker Actor riêng:** thiết kế lại lifecycle, không mở rộng một graph bind Component như thể đã đủ.
- **Yêu cầu dùng kết quả trong multiplayer:** chưa có authority/replication trong bài; không công nhận từ thử một World.

Khi một cổng không đạt, báo rõ dữ kiện nào còn thiếu và vị trí dừng. “Socket lỗi” quá chung để người nhận biết nên sửa asset, graph hay yêu cầu nghiệp vụ.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hệ quả nếu bỏ qua | Cách sửa và kiểm lại |
|---|---|---|---|
| Đổi mesh làm cả bảng thông tin chạy theo mặt vỏ | InfoAnchor nằm dưới VisualMesh | Bố cục tính năng phụ thuộc hình vỏ ngoài ý muốn | Chuyển nhánh đúng thiết kế trên bản thử, chốt lại relative datum rồi chạy R2/R5 |
| Badge có tên socket đúng nhưng hướng vào trong | Axes socket không đáp ứng contract | Hình bị chôn hoặc xoay sai dù attach thành công | Kiểm socket axes của đúng asset, không thêm offset bù riêng cho một caller |
| Socket thiếu mà marker vẫn xuất hiện ở tâm vỏ | Lấy transform fallback hoặc không kiểm tồn tại | Dữ liệu lỗi bị trình bày như thành công | Dùng DoesSocketExist trước, chạy R3 và đọc blocked/hidden |
| Đọc vector hợp lý rồi kết luận socket có thật | Nhầm đầu ra transform với phép kiểm danh tính | Origin bị gọi nhầm là điểm gá | Tách existence, expected axes và readback transform |
| BadgeShape đúng nhưng BadgeMarker sai parent | Attach shape thay marker | Điểm giao tiếp không còn đại diện nguồn hình | Nối Target=BadgeMarker, chạy R0 và đọc cả hai Location |
| Badge luôn lệch đúng 10 cm so với bảng | So center của shape với origin marker | Sửa hỏng offset đã đúng | Ghi tên mốc trong mỗi cột; đối chiếu riêng hai điểm |
| Host_B thay đổi khi thử Host_A | Caller giữ nhầm reference hoặc sửa asset chung | Hai instance mất độc lập | Xác nhận reference, GetOwner và đường dẫn asset; chạy R6 |
| Fallback trông đẹp nên báo asset đạt | Nhầm phương án thay thế với hợp đồng socket | Asset thiếu điểm gá được duyệt nhầm | Giữ ReadyFallback và lý do missing; không gộp ReadySocket |
| Attach return false nhưng badge vẫn hiện | Hiện hình trước kiểm tra hoặc giữ trạng thái cũ | Người nhận thấy một kết quả chưa được chấp nhận | Ẩn trước bind, chỉ hiện sau return và parent/socket readback đạt |
| Thay đổi root để chữa một marker lệch | Không phân biệt host frame với visual frame | Các nhánh khác đổi nghĩa và có thể hỏng dữ liệu cũ | Giữ root; tìm đúng provider, socket hoặc child visual offset |
| R2 ra 270° thay vì -90° | Khác biểu diễn góc tương đương | Báo lỗi giả và sửa dữ liệu đúng | So hướng sau chuẩn hóa, vẫn kiểm cả vị trí và scale |
| Save mesh A nhưng B vẫn sai sau mở lại | Chỉnh hoặc lưu nhầm asset/socket scope | Thay đổi không đi vào provider thực dùng | Browse asset từ VisualMesh đang xét và đọc lại socket của nó |
| Bật physics làm quan hệ không giống bảng | Vượt giả định static/relative | Kết luận sai attachment từ một hệ mô phỏng khác | Trở lại baseline hoặc lập ca physics riêng với root/collision rõ |
| Gắn theo bone nhưng kiểm bằng một ảnh đứng yên | Chưa ghi pose/mốc cập nhật | Marker có thể sai khi hoạt ảnh chạy | Tách nhánh skeletal, kiểm các pose cần thiết và asset scope |
| Mỗi lần đổi vỏ lại thêm BadgeMarker mới | Dùng tạo Component thay cho rebind | Nhiều marker chồng, mất identity | Tái sử dụng đúng Component của instance trong feature, đếm cây và đọc parent |
| Ảnh đẹp nhưng không có object paths | Dùng hình để thay danh tính | Không tái hiện được khi có hai host giống nhau | Ghi host/provider/marker identities cùng dữ liệu số |

## 13. Bài thực hành

Tự làm trước khi mở gợi ý. Mỗi bài có dữ kiện riêng; không lấy trạng thái sau bài trước làm đầu vào.

### Bài 1 — chọn cấu trúc theo bất biến

Một kiosk có:

- mũi tên “hướng dẫn bắt đầu” phải ở vị trí cách root 100 cm phía trước, bất kể dùng mẫu vỏ nào;
- đèn nhỏ phải nằm tại rãnh đã được artist thiết kế riêng trên mỗi mẫu vỏ;
- mesh vỏ có thể được đổi mà không đổi gameplay.

Đề xuất parent cho từng nhánh, loại điểm gắn và hai phép thử chứng minh quyết định. Không được chỉ trả lời “dùng socket cho cả hai”.

### Bài 2 — tính hai điểm khác nhau

Host có World Location `(500,100,20)`, yaw=0°, scale=1. VisualMesh relative location `(0,0,40)`, không xoay. Socket `Mount_Badge` local `(30,-10,20)`, yaw=90°, scale=1. BadgeMarker snap cả ba trường vào socket; BadgeShape relative location `(10,0,0)`.

Tính World Location của BadgeMarker và BadgeShape center. Giải thích vì sao hai kết quả khác nhau dù cả hai cùng đi theo một socket.

### Bài 3 — tìm đúng phạm vi sửa

Hai instance `North` và `South` cùng tham chiếu `SM_Frame_A`. Một người muốn dịch điểm gá chỉ cho North, nên mở mesh asset và sửa socket X từ 50 sang 70.

Nêu phạm vi thật của thay đổi, vì sao nó không phải instance override và hai phương án có chủ ý để chỉ thay North. Với mỗi phương án, nói điều kiện cần kiểm lại.

### Bài 4 — phân loại báo cáo lỗi

Có bốn dòng quan sát từ một run:

```text
RequestedVariant = MissingSocket
DoesSocketExist = false
GetSocketTransform returned Location = (1000,200,50)
Screenshot shows badge at that Location
```

Người thử ghi “attach thành công vì transform hợp lý”. Bác bỏ hoặc chấp nhận nhận xét bằng bằng chứng. Viết lại kết luận cho cả strict mode và fallback được cho phép theo hợp đồng của PointContract.

### Bài 5 — cùng tên, khác hướng

Hai mẫu có `Mount_Badge` tại cùng vị trí local `(50,0,0)`, nhưng A yaw=0°, B yaw=180°. Marker snap vào socket, hình con lệch local +X 10 cm. Không có parent rotation hoặc scale khác.

Tính center hình so với mesh origin ở A và B. Nếu spec yêu cầu huy hiệu đều nhô ra mặt +X, B có đạt không? Cần sửa hợp đồng, socket hay bù caller theo tên mesh?

### Bài 6 — ranh giới Skeleton/Mesh

Ba Skeletal Mesh dùng chung một Skeleton cho mô hình hướng dẫn hoạt ảnh. Hai mesh dùng cùng offset của bảng tên trên bone `DisplayBase`; mesh thứ ba có hình học khác và cần offset riêng. Có người sửa socket trên Skeleton để mesh thứ ba đẹp hơn.

Giải thích ảnh hưởng có thể có lên hai mesh đầu, đề xuất phạm vi socket phù hợp và liệt kê ít nhất bốn mục trong báo cáo cần có trước khi xác nhận kết quả. Không cần một dự đoán tọa độ vì đề không cho pose và transform bone.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–6</summary>

**Bài 1.** Mũi tên dùng Scene Component anchor dưới root, offset thiết kế theo kiosk. Đèn dùng socket do đúng VisualMesh cung cấp. Thử đổi vỏ: mũi tên giữ bố cục còn đèn đi tới điểm gá mới. Thử chỉ đổi offset VisualMesh: đèn đi theo mesh nhưng anchor ngữ nghĩa không đổi. Phải đọc parent và identities, không chỉ chụp hai ảnh.

**Bài 2.** VisualMesh world origin là `(500,100,60)`. Socket/BadgeMarker world là `(530,90,80)`. Yaw socket 90° biến offset hình `(10,0,0)` thành world delta `(0,10,0)`, nên center BadgeShape là `(530,100,80)`. Hai điểm khác vì marker mô tả điểm giao tiếp còn shape mô tả hình học lệch từ nó.

**Bài 3.** Sửa socket của `SM_Frame_A` là sửa asset dùng chung, không chỉ North. Một phương án là tạo asset variant riêng, chuyển North sang variant và nghiệm thu point contract; phải xem quản lý asset/tham chiếu và tránh sửa nhầm nguồn. Phương án khác là xác định yêu cầu thực ra thuộc offset riêng của tính năng, giữ socket rồi dùng lớp anchor/visual offset riêng có nghĩa rõ; kiểm xem offset ấy có còn đúng khi đổi vỏ. Không gọi một bù đặc biệt ngẫu nhiên là hợp đồng dùng lại.

**Bài 4.** Không đủ và đang có bằng chứng socket thiếu. Transform trả về không xác nhận socket, ảnh chỉ cho thấy badge ở một chỗ. Strict mode phải chặn binding và ẩn badge, ghi variant đã đổi nhưng chưa ready nếu đã commit mesh. Fallback chỉ hợp lệ khi input cho phép, parent là FallbackAnchor, socket=None và trạng thái ReadyFallback; không attach mặc nhiên vào VisualMesh origin rồi đặt tên “fallback”.

**Bài 5.** A có center local `(60,0,0)`. B có center local `(40,0,0)` vì offset +X của marker bị xoay về -X. Nếu cả hai phải nhô ra cùng mặt +X, B không đạt contract. Kiểm và sửa dữ liệu socket hoặc chủ ý định nghĩa lại contract/version; không giấu sai bằng điều kiện “nếu mesh B thì đảo offset” tại mọi caller. Nếu B thật sự gá lên mặt -X, phải đổi cả vị trí/đặc tả theo hình học chứ không chỉ xoay tại mặt +X.

**Bài 6.** Socket trên Skeleton có thể ảnh hưởng các mesh dùng dữ liệu chung. Mesh cần offset riêng nên xem xét Mesh Socket dành cho nó thay vì đổi nguồn chung mà không xét các consumer. Báo cáo cần ít nhất asset mesh, Skeleton, socket/bone và phạm vi lưu, pose/animation hoặc mốc cập nhật, parent Component đúng instance, transform đọc lại và các mẫu đối chứng. Không có pose thì không bịa một tọa độ world chắc chắn.

</details>

## 14. Câu hỏi tự kiểm tra

1. Trong fixture, vì sao giữ HostRoot ổn định không có nghĩa bắt mọi marker luôn nằm trực tiếp dưới root?
2. Một socket có cùng tên trên hai asset cần thêm bằng chứng gì để được xem là cùng hợp đồng?
3. GetOwner của BadgeMarker có phải đổi sang VisualMesh sau attach không? Vì sao?
4. Vì sao DoesSocketExist và GetSocketTransform cần hai vai trò riêng?
5. Vì sao ReadyFallback không đủ để kết luận asset mới đã có điểm gá hợp lệ?
6. Nếu ApplyVariant trả BlockedMissingSocket sau SetStaticMesh, có thể nói hệ thống đã rollback hoàn chỉnh về variant trước không?
7. Tại sao không dùng dữ liệu đứng yên của Static Mesh để nghiệm thu một socket theo bone?
8. Khi chuyển BadgeMarker từ Component nội bộ thành Actor ngoài, điều gì cần xét thêm ngoài đổi node Attach?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Root giữ mốc host; các nhánh vẫn phải thể hiện quan hệ mong muốn. InfoMarker theo bố cục host, còn BadgeMarker theo điểm gá của mesh. Dồn cả hai dưới root có thể làm huy hiệu không đi theo vỏ như yêu cầu.
2. Cần kiểm nghĩa điểm, local axes, offset, scale/pivot assumptions, provider và phạm vi asset. Tên đúng chỉ giải quyết tra cứu; nó không mô tả toàn bộ nơi gá.
3. Không. BadgeMarker vẫn là Component do host sở hữu. VisualMesh là attachment parent không gian; GetOwner và GetAttachParent trả lời hai quan hệ khác nhau.
4. Existence kiểm khóa có thật; transform cho dữ liệu không gian. Một transform trả về có thể là fallback của provider, còn socket hợp lệ cũng có thể nằm ở origin. Dùng một phép để thay cả hai sẽ gây kết luận sai.
5. Vì fallback chấp nhận một vị trí thay thế theo chính sách, không tạo socket đang thiếu. Nó phải giữ nhãn và lý do riêng để người nhận không duyệt asset như tuyến Socket.
6. Không. Thiết kế có thể đã đổi VisualMesh, đã ẩn/detach badge và trả Blocked. Đó là trạng thái dừng có thể sửa, không phải transaction tự phục hồi mọi dữ liệu cũ.
7. Animated socket phụ thuộc bone/pose và điều kiện cập nhật. Bảng static không có những đầu vào đó, nên chỉ nghiệm thu đúng tuyến static đã chạy.
8. Cần thêm identity và lifecycle của Actor con, root được attach, ownership nghiệp vụ, xử lý thay/hủy và cleanup. Thành công của một node không tự giải quyết những trách nhiệm này.

</details>

## 15. Checklist nghiệm thu

- [ ] Đọc Root Component thật của từng host, không suy từ mesh đang nhìn.
- [ ] Ghi lý do chọn anchor ngữ nghĩa hoặc mesh socket cho mỗi marker.
- [ ] Xác nhận InfoAnchor là nhánh của HostRoot, không của VisualMesh.
- [ ] Tạo ba mesh thử trong folder riêng, không sửa nguồn Engine dùng chung.
- [ ] Lưu và đọc lại socket của đúng asset A/B; xác nhận mẫu missing thực sự thiếu.
- [ ] Ghi contract ID, local axes và phạm vi chấp nhận của asset thay thế.
- [ ] Nối Attach Target tới BadgeMarker và Parent tới đúng Component.
- [ ] Đặt rõ ba Transform rule, Weld=false và baseline không physics.
- [ ] Đọc return, attach parent, socket name và visibility trước công nhận ready.
- [ ] Tách marker origin khỏi center của hình con khi đối chiếu số.
- [ ] Chạy độc lập R0–R6, phục hồi baseline và giữ Host_B làm đối chứng.
- [ ] Ghi R3 bị chặn và R4 fallback theo đúng policy, không gộp hai kết quả.
- [ ] Lưu, mở lại đúng map/Blueprint/mesh rồi đọc lại cấu hình chuẩn.
- [ ] Giữ NOT RUN cho phần chưa thực hiện; không gọi số dự kiến là số đo.
- [ ] Không suy kết quả physics, animated socket, multiplayer hay bản đóng gói từ bài thử này.

Khi thiết kế hoàn tất, câu hỏi không còn là “gắn vật vào đâu cho đẹp” mà là “điểm này thuộc hợp đồng nào, ai cung cấp và bằng chứng nào xác nhận nó còn đúng sau thay đổi”.

## Tài liệu tham khảo

Các trang khái niệm dùng UE 5.6. Một số trang API Epic được đọc ở bản 5.5 để xác minh tên function, target và semantics; khi dùng engine khác, đối chiếu header/tooltips thực tế thay vì coi chữ ký và giao diện là bất biến.

1. [Actors — Root Component và Transform](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6) — Tra Root Component và nguồn Transform của Actor.
2. [Components — cây Scene Component và attachment](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6) — Tra cây Scene Component, năng lực và quan hệ attachment.
3. [Using Sockets With Static Meshes](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-sockets-with-static-meshes-in-unreal-engine?application_version=5.6) — Tra nơi author, lưu và sử dụng socket của Static Mesh.
4. [Skeletal Mesh Sockets — Skeleton và Mesh Socket](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-sockets-in-unreal-engine?application_version=5.6) — Tra phạm vi Skeleton Socket, Mesh Socket và bone.
5. [UActorComponent::GetOwner](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UActorComponent/GetOwner?application_version=5.5) — Tra quan hệ sở hữu của Component, tách khỏi attachment parent.
6. [UStaticMeshComponent — socket inspection](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5) — Tra thao tác kiểm socket và kiểu provider Static Mesh.
7. [USceneComponent::K2_AttachToComponent](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent/K2_AttachToComponent?application_version=5.5) — Tra Target Component, các Transform rule và kết quả attach.
8. [USceneComponent::GetSocketTransform](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent/GetSocketTransform?application_version=5.5) — Tra đầu ra khi tên socket không được provider tìm thấy.
9. [USceneComponent::SetupAttachment](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent/SetupAttachment?application_version=5.5) — Tra khai báo parent/socket trước khi Component đăng ký.
10. [AActor::K2_AttachToComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_AttachToComponent?application_version=5.5) — Tra việc gắn root của Actor ngoài và điều kiện đăng ký.
11. [UStaticMeshComponent::SetStaticMesh](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent/SetStaticMesh?application_version=5.5) — Tra thao tác thay mesh của chính Component instance.
12. [Actor Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-mobility-in-unreal-engine?application_version=5.6) — Tra giới hạn Static/Stationary/Movable của tuyến gameplay.
13. [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) — Tra dữ liệu cấu hình, reference và quyền chỉnh biến.
