# Gắn Actor vào đối tượng khác và giữ đúng vị trí, hướng, tỷ lệ

> **Trọng tâm bài học:** Gắn cả Actor vào đúng Component hoặc socket bằng quyết định riêng cho vị trí, hướng và tỷ lệ. **Nguyên tắc cốt lõi:** Ghi trạng thái nguồn, chọn bất biến tại thời điểm thao tác rồi kiểm chứng parent/socket cùng transform sau đó; Keep World không tự khóa world transform trước mọi thay đổi tương lai của parent.

## Mục tiêu học tập

- Xác định Actor con, Root Component, Parent Component và socket bằng reference cùng dữ liệu trước/sau attach.
- Chọn và ghi riêng Location Rule, Rotation Rule và Scale Rule theo ba bất biến của yêu cầu.
- Tính và kiểm ngược Location, Yaw, Scale khi parent chỉ xoay quanh Z và dùng uniform scale dương.
- Kiểm chứng sự khác nhau giữa giữ world tại thời điểm attach với giữ world sau khi parent thay đổi.
- Chọn rule detach, xác nhận parent rỗng và kiểm tra child không còn đi theo parent.
- Lập một lượt kiểm chứng có baseline, nhánh từ chối, bằng chứng và giới hạn về physics hoặc Scale.

Một tấm nhãn cần đi cùng bệ trưng bày, nhưng không được phóng lớn chỉ vì bệ đang dùng Scale bằng 2. Một vật trang trí khác đã được đặt đúng trong màn chơi; khi chuyển sang làm con của bệ, nó cần đứng yên ngay lúc gắn. Hai yêu cầu đều là attachment, nhưng không thể giải bằng cùng một lựa chọn mặc định.

Bài học xây bàn thử **DockGallery** gồm hai Actor độc lập và một socket trên Static Mesh. Người học dự đoán trước vị trí, hướng và tỷ lệ, thực hiện một thao tác có quy tắc rõ ràng, rồi đối chiếu dữ liệu ở đúng Component. Mọi kết quả số dưới đây là **kết quả suy luận từ cấu hình**, chưa phải báo cáo chạy Unreal Engine.

## 1. Bối cảnh, phạm vi và điều kiện thực hành

Phần thực hành chính dùng Blueprint trong một project thử riêng:

| Điều kiện | Giá trị cho bàn thử |
|---|---|
| Engine tham chiếu | Unreal Engine 5.6; ghi phiên bản thật đang dùng khi làm |
| Chế độ | Một người chơi, một PIE World, không kiểm tra replication |
| Parent và child | Hai Actor đã đặt trong Level, có Component được tạo trong Blueprint |
| Physics | Không Simulate Physics; không welding |
| Collision | Tắt trên các mesh minh họa để tránh trộn bài toán va chạm |
| Root | Scene Component, không có offset ẩn hoặc cờ Absolute Transform |
| Scale của parent | Uniform, dương, khác 0 |
| Rotation trong bài tính | Chỉ Yaw; Pitch và Roll bằng 0 |
| Logic tự cập nhật | Không Tick, không Timeline, không Construction Script sửa lại transform |

Đây không phải bài tạo khớp vật lý, điều khiển nhân vật, đồng bộ mạng hoặc tối ưu render. Khi điều kiện khác bảng, phải ghi lại điều kiện mới; không lấy bảng số chuẩn để phủ nhận dữ liệu thật.

Các trang khái niệm cuối bài dùng UE 5.6. Một số API Epic hiện có đường dẫn ổn định ở 5.5 hoặc 5.8; chúng được ghi rõ phiên bản để người học tra chữ ký của bản cài đặt, không coi mọi menu và mặc định là giống nhau.

## 2. Gắn cái gì vào cái gì?

### 2.1. Actor con không biến thành một Component của Actor cha

Trong ví dụ, `Badge_A` vẫn là một Actor riêng sau khi được gắn vào `Carrier_A`. Điều thay đổi là quan hệ không gian của Root Component.

Với **Attach Actor To Component**:

- Target là Actor con.
- Parent là một Scene Component cụ thể.
- Root Component của Target nhận quan hệ attachment đó.
- Socket Name xác định điểm gắn trên Parent, nếu dùng socket.

Đó là ý nghĩa của API [AActor::K2_AttachToComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_AttachToComponent?application_version=5.5). API này yêu cầu các Component liên quan đã được đăng ký với World. Bài dùng các Component đã khai báo trong Blueprint và gọi từ lượt gameplay, không thử gắn vào một Component mới tạo nhưng chưa đăng ký.

Đừng thay Parent bằng Actor bất kỳ chỉ vì hai đối tượng trông đúng trên màn hình. Chọn đúng `Carrier_A.DockMesh` khác với chọn `Carrier_A.SceneRoot`: socket của mesh không tự xuất hiện trên một Scene Component không chứa mesh đó.

### 2.2. Ba node có tên gần nhau

| Node | Target chính | Parent cần xác định | Khi phù hợp |
|---|---|---|---|
| Attach Actor To Actor | Actor con | Actor cha; gắn qua root của cha | Đích gắn thật sự nằm ở root của Actor cha |
| Attach Actor To Component | Actor con | Scene Component cha cụ thể | Socket hoặc mốc gắn nằm trên một mesh/component trong Actor cha |
| Attach Component To Component | Scene Component con | Scene Component cha | Đang thiết kế quan hệ giữa các Component, không chuyển root của cả Actor |

Nếu mesh trang trí là con của root nhưng bạn chỉ attach riêng mesh, root của Actor có thể ở nơi khác. Khi đó một lệnh di chuyển Actor, một hệ thống đọc Actor Location và hình mesh đang thấy có thể không còn mô tả cùng một mốc.

Trong DockGallery, yêu cầu là **cả Actor nhãn đi cùng bệ**. Vì vậy bài gắn Actor nhãn thông qua root, không chỉ kéo riêng mesh của nó.

### 2.3. Attachment không phải mọi loại quan hệ khác

Đừng dùng một quan hệ để suy ra tất cả:

| Quan hệ | Câu hỏi nó giúp trả lời |
|---|---|
| Attachment parent | Transform của root đang phụ thuộc vào Scene Component nào? |
| Owner | Actor nào được chỉ định là owner cho một số ngữ nghĩa gameplay/network? |
| Component ownership | Component này thuộc về Actor nào? |
| Folder trong Outliner | Đối tượng được tổ chức để người làm tìm kiếm thế nào? |
| Biến tham chiếu | Logic đang giữ đường dẫn tới đối tượng nào? |

Chuyển folder không tạo attachment. Giữ một biến trỏ tới Carrier không làm Badge tự đi theo. Đổi attachment cũng không phải thao tác tạo lại Actor hoặc chuyển toàn bộ dữ liệu gameplay của nó cho parent.

Trong báo cáo, ghi **attach parent Component và attach socket**, không chỉ ghi “đã là con của Carrier” dựa trên hình cây.

## 3. Mỗi thành phần Transform cần một quyết định

### 3.1. Ba quy tắc

Epic định nghĩa ba giá trị của [EAttachmentRule](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/EAttachmentRule?application_version=5.5):

| Quy tắc | Điều được giữ hoặc đặt tại thời điểm gắn | Điều dễ nhầm |
|---|---|---|
| Keep Relative | Giữ các giá trị relative đang có và diễn giải chúng dưới parent mới | Không bảo đảm giữ hình ảnh hay vị trí world |
| Keep World | Tính relative mới để giữ world transform hiện tại | Không có nghĩa bỏ qua parent trong tương lai |
| Snap to Target | Khớp thành phần tương ứng với điểm gắn | Không có nghĩa mọi thành phần luôn phải cùng Snap |

Bạn chọn **Location, Rotation và Scale độc lập**. Chẳng hạn nhãn có thể khớp vị trí và hướng của socket, nhưng giữ tỷ lệ world hiện có.

Đừng gọi chung cả tổ hợp là “Snap” rồi bỏ mất Scale Rule. Một lỗi phóng to gấp đôi thường không nằm ở Location.

### 3.2. Dịch yêu cầu thành ba dòng

Trước khi nối node, viết câu yêu cầu theo mẫu:

```text
Tại thời điểm attach:
Location: chọn giữ world, giữ relative hoặc khớp điểm gắn; ghi bất biến vị trí.
Rotation: chọn giữ world, giữ relative hoặc khớp điểm gắn; ghi bất biến hướng.
Scale: chọn giữ world, giữ relative hoặc khớp điểm gắn; ghi bất biến tỷ lệ.
Sau khi parent thay đổi:
Những thành phần nào được phép đi theo parent?
```

Ví dụ:

| Yêu cầu | Location | Rotation | Scale |
|---|---|---|---|
| Đã bày đúng trong cảnh, chỉ đổi parent | Keep World | Keep World | Keep World |
| Đặt đúng tâm socket, cùng hướng, cùng tỷ lệ mốc | Snap to Target | Snap to Target | Snap to Target |
| Khớp tư thế socket nhưng giữ kích thước world lúc gắn | Snap to Target | Snap to Target | Keep World |
| Khớp vị trí, giữ hướng và kích thước đang nhìn | Snap to Target | Keep World | Keep World |
| Tái dùng một offset có nghĩa trong hệ mốc mới | Keep Relative theo hợp đồng offset | Quy định rõ | Quy định rõ |

Dòng cuối không phải lời khuyên chọn Keep Relative cho mọi trường hợp. Nó chỉ đúng khi giá trị relative nguồn đã mang ý nghĩa mà parent mới cần dùng.

### 3.3. Giữ tại thời điểm gắn khác giữ mãi

Giả sử nhãn có world Scale `(0.4, 0.6, 0.8)`, còn parent có uniform Scale 2.

Khi dùng Keep World cho Scale, relative Scale cần trở thành `(0.2, 0.3, 0.4)`. Nếu sau đó parent đổi từ Scale 2 thành Scale 3, world Scale của nhãn trở thành `(0.6, 0.9, 1.2)`.

Không có mâu thuẫn:

- Lúc attach, nhãn đã giữ đúng world Scale.
- Sau attach, nhãn vẫn tham gia chuỗi transform của parent.
- Quy tắc attach không tự tạo một cơ chế “kích thước màn hình luôn cố định”.

Nếu sản phẩm đòi giữ kích thước world hoặc hướng world bất chấp mọi thay đổi của bệ, đó là yêu cầu thiết kế bổ sung. Hãy tách yêu cầu ấy khỏi lựa chọn một lần trên node attach.

## 4. Tính một trường hợp đủ đơn giản để đối chiếu

### 4.1. Mô hình trong bài

Ký hiệu:

- `P`: world Location của điểm gắn.
- `R`: world Rotation của điểm gắn.
- `S`: uniform world Scale của điểm gắn.
- `L`: relative Location của root con so với điểm gắn.
- `W`: world Location của root con.

Với điều kiện uniform Scale và chỉ Yaw trong bàn thử:

```text
W = P + R(S × L)

Muốn tìm L từ world Location W:
L = R_nghịch_đảo(W - P) / S
```

Phép tính là công cụ tự kiểm của tình huống này, không phải một thư viện thay thế `FTransform` cho mọi scale và rotation.

Khi Yaw bằng +90° trong dữ kiện bài, hướng X dương của mốc xoay về Y dương:

```text
R90(x, y, z) = (-y, x, z)
R-90(x, y, z) = (y, -x, z)
```

Các trục, không gian và cách đọc mốc có thể tra tại [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6). Bảng tính dưới đây tự đặt số liệu và giới hạn riêng; không áp dụng quy tắc cộng Yaw đơn giản cho nhiều phép xoay không cùng trục.

### 4.2. Tính world transform của socket trước

Dữ kiện Carrier:

```text
Carrier_A world Location = (300, 200, 100) cm
Carrier_A world Rotation = Pitch 0°, Yaw 90°, Roll 0°
Carrier_A world Scale    = (2, 2, 2)

DockMesh relative Location = (0, 0, 0)
DockMesh relative Rotation = (0, 0, 0)
DockMesh relative Scale    = (1, 1, 1)

Socket DockLabel:
relative Location = (50, 0, 25) cm trong mesh
relative Rotation = (0, 0, 0)
relative Scale    = (1, 1, 1)
```

Do DockMesh không có offset và socket không có rotation/scale bổ sung:

```text
Socket Location
= (300, 200, 100) + R90(2 × (50, 0, 25))
= (300, 200, 100) + R90(100, 0, 50)
= (300, 200, 100) + (0, 100, 50)
= (300, 300, 150) cm

Socket Yaw   = 90°
Socket Scale = (2, 2, 2)
```

Nếu dùng root Carrier thay vì DockMesh + DockLabel, mốc Location sẽ là `(300, 200, 100)`, không phải `(300, 300, 150)`. Đây là sai khác có thể phát hiện bằng số trước khi nhìn ảnh.

### 4.3. Mốc của child trước khi attach

Badge chưa có attachment parent:

```text
Badge_A world Location = (340, 340, 170) cm
Badge_A world Rotation = Pitch 0°, Yaw 30°, Roll 0°
Badge_A world Scale    = (0.4, 0.6, 0.8)
```

Root không có Absolute flags hoặc parent ẩn. Trong mốc này, các giá trị relative hiện tại của root chính là những giá trị tương ứng khi chưa có parent.

Với Keep World cho cả ba phần:

```text
Delta world = (340, 340, 170) - (300, 300, 150)
            = (40, 40, 20)

Relative Location = R-90(40, 40, 20) / 2
                  = (40, -40, 20) / 2
                  = (20, -20, 10)

Relative Yaw   = 30° - 90° = -60°
Relative Scale = (0.4, 0.6, 0.8) / 2
               = (0.2, 0.3, 0.4)
```

Kiểm ngược:

```text
(300, 300, 150) + R90(2 × (20, -20, 10))
= (300, 300, 150) + (40, 40, 20)
= (340, 340, 170)
```

Relative Location đổi rất nhiều nhưng nhãn không cần nhảy trong world. Vì thế “các số trong Details đổi” chưa đủ để kết luận Keep World hoạt động sai.

## 5. Socket là một phần dữ liệu của điểm gắn

### 5.1. Socket thuộc mesh, Parent là Component dùng mesh ấy

Socket trên Static Mesh định nghĩa một mốc gắn có tên. Trong DockGallery, mốc ấy thuộc `SM_DockBlock`; Component `Carrier_A.DockMesh` đang dùng asset đó.

Đọc theo chuỗi:

```text
Carrier_A
└─ SceneRoot
   └─ DockMesh sử dụng SM_DockBlock
      └─ socket DockLabel

Badge_A
└─ BadgeRoot
   └─ BadgeMesh
```

Sau attach, BadgeRoot có attach parent là DockMesh, với socket `DockLabel`. BadgeMesh vẫn thuộc Badge_A.

Tài liệu [Using Sockets With Static Meshes](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-sockets-with-static-meshes-in-unreal-engine?application_version=5.6) mô tả Socket Manager và thao tác gắn. Bài không sao chép asset tình huống của tài liệu đó: ta dùng một bản mesh thử riêng và một socket tự định nghĩa.

### 5.2. Kiểm tên trước khi thay đổi quan hệ

Trước lượt dùng socket có tên:

1. Xác nhận Parent là DockMesh đúng instance.
2. Xác nhận mesh asset đang được gán đúng.
3. Gọi `Does Socket Exist` trên chính Parent với `DockLabel`.
4. Nếu không tồn tại, báo lượt thử bị chặn và **không gọi attach**.
5. Chỉ khi hợp lệ mới dùng cùng tên cho thao tác.

`DoesSocketExist` và các truy vấn attach parent/socket có trong [USceneComponent](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5).

Không coi một lần “hình vẫn đi theo Carrier” là bằng chứng socket tồn tại. Gắn vào một mốc khác vẫn có thể tạo quan hệ cha–con nhưng sai hợp đồng đặt nhãn.

Nếu không dùng socket, truyền `None` có chủ đích và dùng transform của Component cha. Đừng biến lỗi chính tả thành một cách chọn mốc mặc định.

### 5.3. Sửa socket có phạm vi lớn hơn sửa một instance

Socket được lưu trong asset mesh. Những Component dùng chung asset đó có thể cùng đọc mốc đã sửa. Vì vậy:

- Tạo một bản mesh trong folder thử riêng.
- Không sửa mesh Engine hoặc asset đang phục vụ bài khác.
- Ghi package path của mesh có socket vào manifest.
- Sau khi lưu socket, đọc lại đúng asset, không chỉ nhìn hình instance đang mở.

Với Skeletal Mesh, cần phân biệt socket thuộc Skeleton và mesh-specific socket. [Skeletal Mesh Sockets](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-sockets-in-unreal-engine?application_version=5.6) giải thích hai phạm vi này. Chuyển bài thử sang nhân vật hoạt ảnh còn đưa thêm bone pose và cập nhật animation; bảng số tĩnh hiện tại không còn là toàn bộ mô hình.

## 6. Sản phẩm mẫu DockGallery

### 6.1. Folder và đầu ra

Trong project thử, dùng một vùng nội dung riêng:

```text
/Game/AttachLab/
├─ Blueprints/
│  ├─ BP_DockCarrier
│  └─ BP_ExhibitBadge
├─ Meshes/
│  └─ SM_DockBlock
└─ Maps/
   └─ L_DockGallery
```

Tên này là quy ước của bài, không phải tên bắt buộc của Unreal Engine.

Đầu ra cần bàn giao:

- Hai Blueprint đủ cấu trúc Component.
- Một Static Mesh thử có socket đúng thông số.
- Level chứa đúng cặp Actor được theo dõi.
- Bảng reset và kết quả của từng case.
- Dữ liệu trước/sau attach, sau đổi parent và sau detach.
- Những case thực tế chưa chạy phải giữ `NOT RUN`.

Không cần tài nguyên tải ngoài, nhân vật, input mapping hay một dự án C++ để hoàn thành tuyến Blueprint.

### 6.2. Tạo mesh có socket

1. Từ Basic Shapes, tìm Cube dùng làm nguồn và xác nhận đường dẫn.
2. Duplicate vào `/Game/AttachLab/Meshes/SM_DockBlock` bằng Content Browser.
3. Mở bản sao, không mở bản Engine để sửa.
4. Trong Static Mesh Editor, mở Socket Manager theo giao diện bản cài đặt.
5. Tạo socket tên `DockLabel`.
6. Nhập Location `(50, 0, 25)`, Rotation `(0, 0, 0)`, Scale `(1, 1, 1)`.
7. Lưu asset và xác nhận lại tên cùng ba nhóm giá trị.

Phép tính attachment dùng origin và socket transform, không phụ thuộc cảm giác Cube lớn hay nhỏ trên ảnh. Tuy nhiên việc dùng Cube chuẩn, pivot tâm và mesh con không có offset giúp người học đối chiếu hình ảnh với số liệu.

Nếu bản sao không thể sửa hoặc lưu, dừng ở bước tạo đầu vào. Đừng bù bằng cách sửa socket trên asset khác rồi giữ nguyên tên trong báo cáo.

### 6.3. Tạo BP_DockCarrier

Tạo Blueprint kế thừa Actor:

| Component | Parent trong Blueprint | Relative Transform | Cấu hình |
|---|---|---|---|
| SceneRoot | Root | Identity | Scene Component, Movable |
| DockMesh | SceneRoot | Identity | Static Mesh = SM_DockBlock, Movable, No Collision, không physics |

Identity nghĩa Location 0, Rotation 0, Scale 1.

Giữ Blueprint không có Tick hoặc Construction Script sửa transform. Không thêm logic BeginPlay vào Carrier cho tuyến thử này.

Đặt một instance vào Level với nhãn `Carrier_A`, rồi nhập world transform đã cho ở mục 4. Nhãn giúp người làm chọn đúng instance; khi graph chạy vẫn cần dùng đúng tham chiếu, không tìm Actor theo chuỗi nhãn rồi đoán kết quả đầu tiên.

### 6.4. Tạo BP_ExhibitBadge

Tạo Blueprint Actor thứ hai:

| Component | Parent trong Blueprint | Relative Transform | Cấu hình |
|---|---|---|---|
| BadgeRoot | Root | Identity trong class | Scene Component, Movable |
| BadgeMesh | BadgeRoot | Identity | Cube minh họa, Movable, No Collision, không physics |

Dùng một Cube nhỏ về hình ảnh bằng Actor Scale ở instance; không tạo thêm offset hoặc Scale ở BadgeMesh.

Đặt instance `Badge_A` với world transform mốc ở mục 4. Không attach thủ công trong Outliner trước khi bắt đầu. Không có logic nào tự chuyển lại vị trí hoặc bắt chước parent.

Hai mesh chỉ giúp đọc hình. Actor transform của BadgeRoot là mốc được nghiệm thu, không phải bounds của mesh.

### 6.5. Tạo tuyến chạy không phụ thuộc thứ tự phím

Dùng Level Blueprint của `L_DockGallery`:

1. Tạo reference tới Carrier_A và Badge_A từ hai Actor đã đặt.
2. Có một biến Integer `CaseId` trong Level Blueprint.
3. Từ BeginPlay, gọi một graph thực hiện đúng case được chọn.
4. Dùng `Switch on Int` hoặc nhánh tương đương cho các case.
5. Mỗi case bắt đầu từ hàm/graph `ResetBaseline`.
6. Không tự nối toàn bộ case vào cùng một chuỗi chạy.
7. Khi đổi CaseId, dừng PIE, thay giá trị thử và bắt đầu một phiên mới.

Không cần một input action tên sẵn có. Các trường hợp chính không có physics hoặc logic theo frame nên có thể chụp số ngay sau chuỗi lệnh tuần tự. Nếu thêm animation/timer ở bản tự mở rộng, phải thiết kế mốc lấy mẫu riêng.

### 6.6. ResetBaseline phải xóa quan hệ cũ trước

Pseudograph dưới đây là chỉ dẫn nối node Blueprint, không phải mã Unreal đã biên dịch:

```text
ResetBaseline:
  IsValid(Carrier_A), IsValid(Badge_A)?
    false -> ghi BLOCKED, dừng case

  Badge_A -> Detach From Actor
    Location Rule = Keep World
    Rotation Rule = Keep World
    Scale Rule    = Keep World

  Carrier_A -> Set Actor Transform
    Location (300,200,100)
    Rotation Pitch0 Yaw90 Roll0
    Scale (2,2,2)
    không Sweep trong bàn thử không collision

  Badge_A -> Set Actor Transform
    Location (340,340,170)
    Rotation Pitch0 Yaw30 Roll0
    Scale (0.4,0.6,0.8)

  ParentComponent = Carrier_A.DockMesh
  ParentComponent.DoesSocketExist("DockLabel")?
    false -> ghi BLOCKED, dừng case

  ghi snapshot BASELINE
```

Sau reset, BadgeRoot phải không có attach parent. Nếu reset chỉ nhập world transform nhưng bỏ quan hệ cũ, dữ liệu relative đang được tính dưới một parent khác; lượt thử sẽ không còn cùng mốc.

Không gắn một lần rồi chạy Keep Relative trên chính trạng thái vừa được Keep World tạo ra, trừ khi đề bài rõ ràng yêu cầu chuỗi đó. Trong bảng chính, **mỗi case độc lập**.

### 6.7. Snapshot cần ghi dữ kiện nào?

Ghi ít nhất:

```text
RunId, CaseId, Step
Carrier world Location/Rotation/Scale
DockMesh world transform
DockLabel world transform
Badge Actor world transform
BadgeRoot relative transform
BadgeRoot attach parent Component
BadgeRoot attach socket name
Attach return value nếu bước có attach
Kết quả dự đoán, quan sát, trạng thái
```

Có thể dùng các getter Actor/Scene Component, Format Text và Print String để thu trong phiên Development/PIE. Khi cần đọc root, lấy `Get Root Component`; khi cần relative, lấy dữ liệu trên BadgeRoot. Không dùng Actor Location làm đại diện cho một mesh con có offset.

Tên object trong PIE có thể có hậu tố riêng theo phiên. Cần so sánh đúng reference và Component thuộc đúng Carrier, không yêu cầu mọi chuỗi nội bộ giống hệt giữa các lần chạy.

Chụp ảnh có ích, nhưng bảng số là bằng chứng chính cho các bất biến của bài. Đặt cả ảnh và log dưới cùng RunId để không ghép hai trạng thái khác nhau.

## 7. Bốn lượt attach từ cùng baseline

### 7.1. Case A1: giữ world transform của nhãn

Thiết lập node:

```text
Target = Badge_A
Parent = Carrier_A.DockMesh
Socket Name = DockLabel
Location Rule = Keep World
Rotation Rule = Keep World
Scale Rule = Keep World
Weld Simulated Bodies = false
```

Đọc Return Value. Nếu false, không chuyển dòng kiểm tra thành PASS chỉ vì hình ảnh chưa đổi.

Kết quả mong đợi:

| Dữ kiện | Sau attach A1 |
|---|---|
| Attach parent | Carrier_A.DockMesh |
| Attach socket | DockLabel |
| Badge world Location | (340, 340, 170) |
| Badge world Yaw | 30° |
| Badge world Scale | (0.4, 0.6, 0.8) |
| BadgeRoot relative Location | (20, -20, 10) |
| BadgeRoot relative Yaw | -60° |
| BadgeRoot relative Scale | (0.2, 0.3, 0.4) |

Với số thực, so Location/Scale bằng ngưỡng phù hợp thay vì chuỗi ký tự tuyệt đối. Trong bàn thử có thể chọn sai số Location 0.01 cm, Scale 0.001 và góc 0.01°. Rotation dạng Euler có thể biểu diễn tương đương khác nhau; đừng coi 300° với -60° là hai hướng khác chỉ vì chữ khác.

Mục tiêu A1 không phải đưa nhãn vào socket, mà là đổi parent **không tạo bước nhảy ngay lúc gắn**.

### 7.2. Case A2: giữ các số relative hiện tại

Reset lại toàn bộ baseline, rồi chọn Keep Relative cho ba rule.

Trước attach, Badge chưa có parent; relative hiện tại là bộ số mốc của nó. Giữ nguyên những số đó dưới socket mới sẽ cho:

```text
Relative Location mới vẫn = (340,340,170)

World Location
= (300,300,150) + R90(2 × (340,340,170))
= (300,300,150) + (-680,680,340)
= (-380,980,490)

World Yaw   = 90° + 30° = 120°
World Scale = 2 × (0.4,0.6,0.8)
            = (0.8,1.2,1.6)
```

Vật nhảy ra xa không tự chứng minh engine lỗi. Bạn vừa yêu cầu diễn giải các số relative cũ trong một hệ mốc mới.

Keep Relative hữu ích khi ta thật sự có offset đã chuẩn bị để chuyển giữa các mốc cùng quy ước. Nó không tự hiểu “nhãn này trông đang đặt đẹp”.

### 7.3. Case A3: khớp cả tư thế và tỷ lệ mốc

Reset baseline, chọn Snap to Target cho Location, Rotation và Scale.

| Dữ kiện | Sau attach A3 |
|---|---|
| Relative Location | (0, 0, 0) |
| Relative Rotation | Identity |
| Relative Scale | (1, 1, 1) |
| World Location | (300, 300, 150) |
| World Yaw | 90° |
| World Scale | (2, 2, 2) |

Nhãn sử dụng cùng Cube nhưng có thể trở nên lớn hơn nhiều so với mốc ban đầu. Đó là kết quả dự đoán từ Scale Rule, không phải lý do chỉnh nhỏ lại asset mesh.

Nếu bạn chỉ nhìn tâm đã đúng mà không đọc world Scale, case chưa đủ dữ liệu để nghiệm thu.

### 7.4. Case A4: khớp tư thế socket, giữ kích thước khi gắn

Reset baseline. Chọn:

```text
Location Rule = Snap to Target
Rotation Rule = Snap to Target
Scale Rule    = Keep World
Weld          = false
```

Kết quả:

| Dữ kiện | Sau attach A4 |
|---|---|
| World Location | (300, 300, 150) |
| World Yaw | 90° |
| World Scale | (0.4, 0.6, 0.8) |
| Relative Location | (0, 0, 0) |
| Relative Yaw | 0° |
| Relative Scale | (0.2, 0.3, 0.4) |

Đây là tổ hợp hợp lý cho nhãn được đặt theo mốc bệ nhưng không muốn nhận cú phóng tỷ lệ ngay lúc gắn. Nó không cam kết kích thước sẽ bất biến khi bệ tiếp tục Scale.

Trong C++, [FAttachmentTransformRules](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FAttachmentTransformRules?application_version=5.5) cho phép truyền riêng ba rule. Các preset như `SnapToTargetNotIncludingScale` cần được đọc theo chữ ký/source của bản engine, không chỉ suy từ tên. Tuyến Blueprint của bài ghi rõ cả ba pin nên không phụ thuộc việc nhớ preset.

## 8. Parent thay đổi sau khi gắn

### 8.1. Di chuyển parent sau A1

Chạy lại A1 từ baseline. Sau snapshot attach, chỉ đổi Carrier Location thành:

```text
(400,200,100)
```

Giữ Rotation và Scale. Carrier đã tăng world X thêm 100 cm. Khi đó:

| Dữ kiện | Mong đợi |
|---|---|
| Socket world Location | (400, 300, 150) |
| Badge world Location | (440, 340, 170) |
| Badge world Yaw | 30° |
| Badge world Scale | (0.4, 0.6, 0.8) |
| BadgeRoot relative Location | Vẫn (20, -20, 10) |

Keep World ở bước attach không khóa world Location ở `(340,340,170)` mãi mãi. Nó đã tạo một offset relative; parent mới dịch thì child đi theo quan hệ ấy.

### 8.2. Đổi Yaw parent là một lượt riêng

Reset baseline, chạy A1, rồi chỉ đổi Carrier Yaw từ 90° thành 0°.

Điểm socket mới:

```text
Socket Location = (300,200,100) + (100,0,50)
                = (400,200,150)
```

Badge giữ relative Location `(20,-20,10)`:

```text
Badge Location = (400,200,150) + 2 × (20,-20,10)
               = (440,160,170)

Badge world Yaw = 0° + (-60°) = -60°
```

Nếu cộng cả thay đổi Location ở lượt trước vào lượt này, bạn đang giải một đề khác. Hãy reset và ghi CaseId riêng.

### 8.3. Đổi Scale parent sau A4

Reset baseline, thực hiện A4, rồi đổi Carrier Scale từ `(2,2,2)` thành `(3,3,3)`.

Do socket local vẫn là `(50,0,25)`:

```text
Socket world Location
= (300,200,100) + R90(3 × (50,0,25))
= (300,350,175)

Badge world Location = (300,350,175)
Badge world Yaw = 90°
Badge world Scale = 3 × (0.2,0.3,0.4)
                  = (0.6,0.9,1.2)
```

Hai phần cùng thay đổi:

- Socket xa origin Carrier hơn vì offset socket cũng nằm trong chuỗi Scale.
- Child lớn hơn vì relative Scale vẫn được nhân với parent.

Muốn đánh giá một yêu cầu “nhãn không lớn theo bệ”, cần thử chính bước sau attach này. Một ảnh chụp ngay sau A4 chưa kiểm được yêu cầu đó.

### 8.4. Reparent phải xét trạng thái nguồn

Giả sử Badge đã attach vào một parent khác. Khi gọi Keep Relative sang DockLabel, dữ liệu được giữ là **relative hiện tại dưới parent cũ**, không phải world transform bạn đang nhìn.

Trước reparent, hãy lưu:

1. Parent cũ và socket cũ.
2. World transform trước.
3. Relative transform trước.
4. Bộ rule cho parent mới.

Chỉ nói “cùng Keep Relative mà lần trước nhảy chỗ khác” là thiếu trạng thái nguồn. Trong bài chuẩn, A2 cố ý bắt đầu từ child chưa có parent để phép tính độc lập và dễ kiểm tra.

## 9. Detach: rời parent nhưng giữ điều gì?

### 9.1. Detach Keep World

Từ A1 sau khi Carrier đã dịch sang `(400,200,100)`, Badge đang ở `(440,340,170)`.

Gọi Detach From Actor trên Badge với cả ba rule Keep World:

| Dữ kiện | Trước detach | Sau detach mong đợi |
|---|---|---|
| Parent | Carrier_A.DockMesh | Không có attach parent |
| Socket | DockLabel | Không còn mốc attachment đó |
| World Location | (440, 340, 170) | (440, 340, 170) |
| World Yaw | 30° | 30° |
| World Scale | (0.4, 0.6, 0.8) | (0.4, 0.6, 0.8) |

Sau đó dịch Carrier thêm 100 cm theo X. Badge phải đứng nguyên theo dữ liệu world nếu không có hệ thống khác đang điều khiển nó.

[EDetachmentRule](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/EDetachmentRule?application_version=5.8) phân biệt Keep Relative và Keep World; không có Snap to Target cho thao tác rời parent. Đừng nghĩ attach và detach luôn là hai phép đảo tự động của cùng một bộ rule.

### 9.2. Detach Keep Relative

Để so sánh độc lập, reset baseline và chạy lại A1 nhưng chưa dịch Carrier.

Relative của BadgeRoot đang là:

```text
Location (20,-20,10)
Yaw -60°
Scale (0.2,0.3,0.4)
```

Nếu detach mà giữ những số relative đó, root không còn parent để diễn giải chúng. Trong điều kiện bài, world transform trở thành:

```text
Location (20,-20,10)
Yaw -60°
Scale (0.2,0.3,0.4)
```

Vật nhảy về gần origin world là một kết quả có thể giải thích từ lựa chọn rule. Nó không phải một lệnh “quay về vị trí trước lần attach”.

Muốn trở lại baseline thật sự, dùng snapshot hoặc dữ kiện reset đã lưu. Detach chỉ giải quyết quan hệ và các rule của lượt tháo, không giữ lịch sử mọi vị trí cũ.

### 9.3. Không dùng detach làm cách ẩn lỗi

Nếu nhãn không đi theo bệ vì đang attach vào sai Component, tháo ra rồi gắn bằng một node khác có thể làm hình tạm đúng nhưng xóa bằng chứng.

Tuyến sửa hợp lý:

1. Ghi parent/socket hiện tại.
2. Ghi dữ liệu trước sửa.
3. Chọn lại yêu cầu giữ World hay Relative.
4. Sửa một nguyên nhân.
5. Đọc parent/socket và transform sau.
6. Chạy lại bước thay đổi parent.
7. Nếu đã có yêu cầu physics hoặc replication, tách thành lượt thử khác.

Cách này chậm hơn một cú kéo chuột nhưng nhanh hơn việc không thể tái hiện lỗi khi thay mesh hoặc bệ thứ hai.

## 10. Các ranh giới không được che bằng một checkbox

### 10.1. Mobility và Component đã đăng ký

Các đối tượng cần thay transform trong gameplay của bàn thử được đặt Movable. [Actor Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-mobility-in-unreal-engine?application_version=5.6) là nguồn tra vai trò của thiết lập này.

Nếu runtime phát cảnh báo về mobility hoặc attachment bị từ chối, ghi lại cảnh báo trước. Không đổi toàn bộ cảnh thành Movable chỉ để một lượt thử hết cảnh báo.

Tương tự, đăng ký Component là một phần vòng đời, không phải thao tác bù tùy tiện trong mọi graph. [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6) phân biệt Scene Component có transform với Actor Component không có mốc không gian. Không thể chọn một Component chỉ quản lý dữ liệu làm Parent spatial chỉ vì nó cùng thuộc Carrier.

### 10.2. Attachment không phải một phép chống xuyên vật

Các lượt thử tắt collision để cô lập transform. Từ đó không được kết luận attach sẽ kiểm tra và tránh mọi hình học nằm giữa vị trí đầu và điểm đích.

Nếu sản phẩm cần đặt vật mà không xuyên bề mặt, phải thiết kế kiểm tra không gian và chính sách từ chối riêng. Đừng phát hiện nhãn nằm trong bệ rồi bật Sweep ở một node không thực hiện lộ trình di chuyển như bạn tưởng.

Ở bài này, tiêu chí là transform và quan hệ đúng; tính hợp lệ về collision là giới hạn được ghi rõ.

### 10.3. Physics simulation có thể thay đổi quan hệ

API [SetSimulatePhysics](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetSimulatePhysics?application_version=5.5) nêu rằng bật simulation trên một simple/single-body Component đang attach sẽ làm nó detach; tắt simulation không tự gắn nó lại. Trường hợp nhiều body như Skeletal Mesh có hành vi khác cần đọc riêng.

Vì vậy đừng trộn chuỗi “bật physics → tắt physics” vào reset chuẩn rồi giả định quan hệ cũ vẫn tồn tại.

Nếu yêu cầu là nhãn được gắn cứng rồi thả mô phỏng, hãy tạo bản thử riêng, xác định Primitive Component nào mô phỏng và bước chuyển quyền điều khiển transform. Cần nghiệm thu cả pose, attachment và physics state, không chỉ độ rơi.

### 10.4. Welding không phải mẹo sửa lệch

Trên node Actor attach, `Weld Simulated Bodies` liên quan việc gộp hình thể physics. Tài liệu API cảnh báo một số thay đổi có thể còn sau khi detach.

Bàn thử ghi rõ `false`; không dựa vào giá trị mặc định của node. Nếu nhóm cần welding cho một sản phẩm khác, hãy làm một test chuyên biệt về body, mass/collision và tháo gỡ. Không bật nó chỉ vì thấy chữ “weld” có vẻ giúp vật bám chắc hơn.

### 10.5. Non-uniform scale, scale âm hoặc scale 0

Công thức ở mục 4 cố ý dùng uniform Scale dương. Với nhiều tầng Scale không đồng nhất kết hợp rotation, trực giác “chia từng tọa độ rồi trừ Euler” không còn là một lời giải tổng quát. Scale 0 cũng làm mất khả năng suy ngược theo phép chia của bàn thử.

Nhánh an toàn khi gặp điều kiện ngoài phạm vi:

- Ghi lại cây Component và toàn bộ transform ở từng tầng.
- Giữ bản gốc, thử trên một bản sao.
- Dùng các phép chuyển đổi Transform của engine trong đúng không gian.
- Chọn bất biến quan sát được thay vì chỉ một bộ số relative đẹp.
- Đánh dấu bảng chuẩn hiện tại là không áp dụng, không ép PASS.

Không tuyên bố sửa bằng cách reset Scale toàn bộ asset dùng chung. Điều đó có thể làm hỏng kích thước đã được các instance khác sử dụng.

## 11. Nghiệm thu và bàn giao đủ bằng chứng

### 11.1. Vì sao DockGallery được thiết kế như vậy?

Có bốn quyết định chính:

1. **Chọn Parent Component cụ thể thay vì Actor cha chung chung.** Socket thuộc DockMesh, nên giao diện hàm phải nêu được Component ấy. Điều này giúp phát hiện lỗi chọn đúng Actor nhưng sai mốc.
2. **Dùng hai Actor riêng và BadgeMesh có relative identity.** Khi root đi, mesh đi cùng; người học không bị một offset mesh che mất ý nghĩa Actor transform.
3. **Dùng parent Scale 2 và Yaw 90°.** Cấu hình đủ khác identity để Keep Relative, Keep World và Snap tạo kết quả phân biệt bằng số; vẫn giữ phép tính kiểm tay được.
4. **Tắt physics/collision và reset mỗi case.** Ta cô lập quy tắc transform trước; thay đổi vật lý hoặc cộng dồn case sẽ khiến nguyên nhân mơ hồ.

Thiết kế không cố mô phỏng mọi kiểu sản phẩm. Nó tạo một bằng chứng nhỏ mà người khác có thể chạy lại và biết phần nào chưa được kiểm.

### 11.2. Sơ đồ quyết định cho một lượt gắn

```mermaid
flowchart TD
    A["Nhận yêu cầu và chọn case"] --> B["Reset cùng baseline"]
    B --> C{"Hai reference và root hợp lệ?"}
    C -- "Không" --> X["BLOCKED: giữ dữ kiện và dừng"]
    C -- "Có" --> D["Chọn đúng Parent Component"]
    D --> E{"Socket có tên tồn tại?"}
    E -- "Không" --> X
    E -- "Có hoặc chủ đích dùng None" --> F["Ghi world và relative trước"]
    F --> G["Chọn riêng Location Rotation Scale"]
    G --> H["Attach với Weld false trong bàn thử"]
    H --> I{"Return Value và parent/socket khớp?"}
    I -- "Không" --> Y["FAIL: không che lỗi bằng chỉnh tay"]
    I -- "Có" --> J["Đọc transform sau và so dự đoán"]
    J --> K["Thay một thuộc tính của parent"]
    K --> L["Thử detach với rule đã ghi"]
    L --> M["Ghi kết quả thật và giới hạn"]
```

Sơ đồ là quy trình do bài tự xây dựng. Nó không hàm ý mọi hệ thống runtime cần có một công cụ test giống hệt Level Blueprint của bài.

### 11.3. Ma trận chấp nhận

| Mã | Điều phải chứng minh | Dữ kiện mong đợi | Không đủ để PASS |
|---|---|---|---|
| DG-01 | Mốc đầu vào đúng | Hai Actor, no parent ở BadgeRoot, socket đúng và mọi cờ đúng phạm vi | Chỉ ảnh trước khi Play |
| DG-02 | A1 giữ world ở thời điểm attach | W=(340,340,170), Yaw30, Scale=(0.4,0.6,0.8) | Return Value true nhưng không đọc transform |
| DG-03 | A2 giữ số relative | W=(-380,980,490), Yaw120, Scale=(0.8,1.2,1.6) | Kéo nhãn lại cho đẹp sau attach |
| DG-04 | A3 snap cả ba | W=(300,300,150), Yaw90, Scale=(2,2,2) | Chỉ tâm đúng |
| DG-05 | A4 giữ world Scale lúc gắn | W tại socket, Yaw90, Scale=(0.4,0.6,0.8) | Bỏ trống Scale Rule trong log |
| DG-06 | Parent di chuyển sau A1 | Badge tăng X 100 cùng parent, relative không đổi | Chỉ nhìn Outliner có thụt dòng |
| DG-07 | Scale parent thay đổi sau A4 | Badge W=(300,350,175), Scale=(0.6,0.9,1.2) | Nói Keep World nên không thể đổi |
| DG-08 | Detach Keep World | Parent rỗng, W giữ nguyên, parent dịch tiếp không kéo Badge | Chỉ gọi node detach |
| DG-09 | Socket sai bị chặn trước mutation | Không gọi attach; transform và quan hệ cũ không đổi | Đổi sang None mà không báo |
| DG-10 | Bàn giao trung thực | Dự đoán tách quan sát, ghi phiên bản và RunId | Tự điền PASS từ bảng sách |

Nhánh DG-09 dùng tên cố ý sai `DockLabel_Missing` trên **một lượt độc lập**. Vì graph kiểm tra trước, việc nhận `false` từ Does Socket Exist phải đi đến BLOCKED_EXPECTED hoặc nhãn kiểm thử âm tương đương, không gọi attach rồi tìm cách kéo nhãn về.

Nếu mốc đầu vào DG-01 không đạt, các phép so số sau không được tính là xác nhận hay bác bỏ công thức chuẩn. Sửa mốc trước, chạy lại từ đầu và giữ kết quả cũ dưới RunId khác.

### 11.4. Phiếu bàn giao mẫu

Đây là bản ghi **tham chiếu chưa chạy**. `null` không có nghĩa transform bằng 0.

```json
{
  "fixture": "DockGallery",
  "engineActual": null,
  "worldMode": "single-player PIE",
  "runId": null,
  "caseId": "A4",
  "targetActor": "Badge_A",
  "parentComponent": "Carrier_A.DockMesh",
  "socket": "DockLabel",
  "rules": {
    "location": "SnapToTarget",
    "rotation": "SnapToTarget",
    "scale": "KeepWorld",
    "weld": false
  },
  "expected": {
    "worldLocationCm": [300, 300, 150],
    "yawDeg": 90,
    "worldScale": [0.4, 0.6, 0.8],
    "relativeLocationCm": [0, 0, 0],
    "relativeYawDeg": 0,
    "relativeScale": [0.2, 0.3, 0.4]
  },
  "observed": null,
  "attachReturned": null,
  "evidence": [],
  "executionStatus": "NOT RUN"
}
```

Khi thật sự chạy, bổ sung snapshot trước/sau, giá trị observed và link/tên bằng chứng. Nếu đồ thị bị chặn vì thiếu socket, giữ nguyên sự thật đó; không điền observed bằng expected để làm đủ mẫu.

Mỗi kết luận nên có dạng: “Trong phiên X, case A4, Parent/Socket đúng, attach trả true, dữ liệu sau khớp ngưỡng; chưa kiểm physics, replication hoặc packaged build.” Đó là kết luận có giới hạn hữu ích hơn “attachment đã xong”.

### 11.5. Cổng bàn giao đầu-cuối từ cùng một mốc

Nối ma trận DG-01–DG-10 với phiếu JSON bằng các cổng dưới đây. Mỗi hàng cần RunId, snapshot đầu vào, snapshot sau thao tác và tên bằng chứng; phiếu tham chiếu vẫn có `observed: null` và `executionStatus: "NOT RUN"` cho đến khi người học thực sự chạy.

| Cổng | Given — đầu vào | When — thao tác có giới hạn | Then — điều kiện chấp nhận |
|---|---|---|---|
| DG-G0 | Hai Actor và mesh thử đã lưu | Đọc lại reference, socket và các cờ trước mutation | Khớp baseline mục 4 và 6; thiếu bất kỳ điều kiện nào thì dừng, không xét các cổng sau |
| DG-G1 | Baseline hợp lệ, case A1 | Attach, dịch Carrier X thêm 100, rồi detach Keep World và dịch Carrier thêm 100 | Attach giữ world trước; sau dịch đầu Badge ở (440,340,170); sau detach parent rỗng và Badge không đi theo dịch tiếp |
| DG-G2 | Hai lượt độc lập từ baseline, A3 và A4 | So Scale ngay sau attach; chỉ trong lượt A4 đổi parent từ Scale 2 lên 3 | Phân biệt Snap Scale với Keep World Scale; A4 cuối có world Scale (0.6,0.9,1.2), không ép bất biến dài hạn chưa được thiết kế |
| DG-G3 | Baseline hợp lệ, tên thử âm DockLabel_Missing | Kiểm socket trước attach | Không gọi attach, không đổi parent hoặc transform; ghi nhánh âm đúng kỳ vọng, không dùng một lần gắn fallback làm PASS |
| DG-G4 | Mọi snapshot và RunId đã được ghép đúng case | Đối chiếu DG-01–DG-10, ngưỡng và giới hạn | Chỉ xác nhận điều đã có bằng chứng; physics, replication hoặc đóng gói chưa kiểm vẫn được ghi riêng là chưa kiểm |

Nếu DG-G0 bị chặn, không chạy tiếp để lấy một ảnh có vẻ đúng. Nếu attach trả false hoặc dữ liệu sau lệch ngưỡng, ghi FAIL cho lượt ấy, giữ snapshot và chẩn đoán một nguyên nhân trước khi reset dưới RunId mới. Với DG-G3, phân biệt **bài kiểm tra âm đạt kỳ vọng** với **một thao tác attach thành công**; không chuyển trạng thái của nhánh này thành bằng chứng đã gắn vào socket.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân cần kiểm tra | Hệ quả | Cách sửa và phép đối chiếu |
|---|---|---|---|
| Nhãn đi theo bệ nhưng lệch đúng bằng offset socket | Chọn SceneRoot thay vì DockMesh có DockLabel | Đúng Actor cha nhưng sai điểm gắn | Ghi Component parent và socket, đối chiếu world transform của socket trước attach |
| Nhãn nhảy xa với Keep Relative | Relative cũ được diễn giải dưới parent mới | Cú nhảy bị nhầm thành lỗi engine | Lưu relative nguồn, tính lại với mốc mới; nếu yêu cầu đứng yên lúc gắn, thử Keep World từ reset |
| Nhãn khớp tâm nhưng quá to | Scale Rule cũng Snap | Kích thước không đúng tiêu chí | Đọc world/relative Scale; dùng Keep World Scale nếu đó là yêu cầu tại thời điểm attach |
| Keep World đúng rồi nhãn vẫn đi theo bệ | Nhầm quy tắc một lần với khóa world vĩnh viễn | Viết lại transform mỗi frame để che hiểu sai | Kiểm case parent dịch; xác định yêu cầu sau attach trước khi chọn kiến trúc bổ sung |
| Gọi node nhưng Parent không đổi | Reference sai, điều kiện vòng đời hoặc attach bị từ chối | Log “đã gắn” không phản ánh trạng thái thật | Đọc Return Value và Get Attach Parent, giữ cảnh báo cùng RunId |
| Socket tên sai nhưng hình vẫn có vẻ đúng | Dùng fallback/mốc khác mà không kiểm sự tồn tại | Thay mesh là bố cục vỡ | Kiểm Does Socket Exist trên đúng Component và chặn trước mutation |
| Root ở một nơi, mesh ở nơi khác | Chỉ attach mesh con hoặc mesh có offset | Hệ thống dùng Actor Location không khớp hình | Ghi cây Component, chọn attach cả Actor qua root nếu đúng yêu cầu |
| Detach làm vật nhảy gần origin | Giữ relative thay vì world khi tháo | Vị trí thả không đúng hợp đồng | Tái hiện từ cùng mốc, chọn Keep World cho ba phần nếu cần giữ tư thế nhìn thấy |
| Tắt physics nhưng vật không tự gắn lại | Nhầm physics state với attachment state | Đối tượng tự do dù giao diện tưởng đã gắn | Ghi hai trạng thái riêng và thực hiện attach có kiểm chứng trong thiết kế phù hợp |
| Bật Weld để chữa lệch | Dùng gộp body thay cho chọn đúng Transform Rule | Thêm trạng thái physics không thuộc bài | Giữ Weld false ở fixture; nếu cần weld, tách test chuyên biệt |
| Đổi socket trên mesh dùng chung | Sửa asset thay vì chỉ cấu hình instance | Các bệ khác đổi mốc theo | Dùng bản mesh thử, ghi package path và kiểm phạm vi nguồn sử dụng |
| Case sau không khớp bảng | Không detach/reset hoặc cộng dồn case | Dữ liệu đầu vào khác đề | Ghi baseline mỗi lượt, chạy một CaseId trong một phiên kiểm soát |
| Scale lạ sau nhiều tầng xoay | Có non-uniform/negative scale hoặc Absolute flags | Phép tính giản lược không còn áp dụng | Dừng so bảng chuẩn, ghi toàn chuỗi và chuyển sang test Transform đúng điều kiện |
| Return Value true được coi là toàn bộ nghiệm thu | Chưa đọc transform hoặc yêu cầu sau attach | Quan hệ có thể đúng nhưng sản phẩm vẫn sai | Kiểm parent/socket, transform ngay sau và bước thay parent riêng |

Khi sửa, đừng đổi đồng thời socket, Scale Rule, root hierarchy và physics. Một lượt giảm được lỗi nhưng không biết điều gì đã tạo kết quả đúng sẽ khó tái sử dụng trong gameplay thật.

## 13. Bài thực hành

Các bài độc lập; không lấy trạng thái cuối của bài trước làm mốc cho bài sau. Ghi phép tính hoặc quyết định trước khi mở phần đối chiếu.

### Bài 1: tính Keep World với mốc không xoay

Dữ kiện:

```text
Parent world Location = (100,0,0)
Parent Yaw = 0°
Parent Scale = (2,2,2)
Socket local Location = (10,0,5)
Socket local Rotation = identity
Socket local Scale = (1,1,1)

Child chưa parent:
world Location = (140,10,20)
world Yaw = 30°
world Scale = (1,2,1)
```

Tính world Location của socket, rồi relative Location/Yaw/Scale của child khi gắn Keep World cho cả ba phần. Chứng minh world Location sau vẫn là `(140,10,20)`.

### Bài 2: chọn ba rule rồi kiểm yêu cầu tương lai

Một bảng tên cần xuất hiện tại tâm socket ngay lúc gắn. Nó phải giữ hướng world và kích thước world trước khi gắn. Bệ sau đó có thể xoay.

1. Chọn ba rule tại thời điểm attach.
2. Các rule ấy có tự bảo đảm bảng tên giữ nguyên hướng world khi bệ tiếp tục xoay không?
3. Viết một phép kiểm để phát hiện khoảng cách giữa yêu cầu một lần và yêu cầu lâu dài. Không cần tự triển khai một hệ billboard.

### Bài 3: đọc đúng Keep Relative

Parent không có socket bổ sung:

```text
Parent world Location = (50,20,0)
Parent Yaw = 90°
Parent Scale = (1,1,1)

Child chưa parent:
relative/world Location = (20,-10,5)
Yaw = 0°
Scale = (1,1,1)
```

Gắn Keep Relative cho ba phần. Tính world Location và Yaw sau. Nếu người làm mong vật không đổi world Location, họ đã chọn sai điều gì?

### Bài 4: hai cách detach từ cùng trạng thái

Dùng hai lượt độc lập có cùng dữ kiện:

```text
Child attach vào một điểm gắn world:
Location (300,300,150), Yaw90°, Scale(2,2,2)

Child relative:
Location(20,-20,10), Yaw-60°, Scale(0.2,0.3,0.4)
```

Tính world transform trước detach. So sánh world transform sau detach Keep World với sau detach Keep Relative khi root không có parent nào khác. Vì sao Keep Relative không phải “trở về trước lần gắn”?

### Bài 5: từ chối đúng Component/socket

Carrier có `SceneRoot` và `DockMesh`. Chỉ mesh asset đang dùng bởi DockMesh có socket `DockLabel`.

Một graph truyền SceneRoot làm Parent và chuỗi `DockLabel`. Người làm nhìn thấy nhãn di chuyển cùng Carrier rồi cho PASS.

Thiết kế ba phép kiểm có thể bác bỏ kết luận đó. Nêu nhánh xử lý khi `Does Socket Exist` trả false trước attach và điều gì không được thay đổi trong nhánh ấy.

### Bài 6: world Scale sau khi parent đổi

Ban đầu parent/socket có Scale `(2,2,2)`. Child có world Scale `(0.4,0.6,0.8)`. Bạn attach với Snap Location, Snap Rotation và Keep World Scale.

1. Tính relative Scale sau attach.
2. Parent đổi thành Scale `(3,3,3)`; tính world Scale child.
3. Có nên sửa mesh asset nguồn nhỏ đi để “sửa lỗi Keep World” không? Giải thích theo phạm vi dữ liệu và yêu cầu.

## 14. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho Bài tập 1–6</summary>

**Bài 1.** Socket world Location là `(120,0,10)`. Delta tới child là `(20,10,10)`; không có rotation nên relative Location bằng `(10,5,5)`. Relative Yaw bằng 30°, relative Scale bằng `(0.5,1,0.5)`. Ghép ngược: `(120,0,10)+2×(10,5,5)=(140,10,20)`. Phải chia theo Scale của điểm gắn, không chỉ lấy child Location trừ Actor Location.

**Bài 2.** Chọn Snap to Target cho Location, Keep World cho Rotation và Scale. Đây là điều kiện tại attach; child vẫn nằm trong quan hệ transform với parent về sau. Ghi world Rotation ngay sau attach, xoay parent một góc biết trước rồi đọc lại world Rotation/relative Rotation của child. Nếu yêu cầu là luôn hướng về cùng một mốc world hoặc camera, cần một thiết kế riêng được nghiệm thu; không thể chứng minh chỉ bằng các rule một lần.

**Bài 3.** `R90(20,-10,5)=(10,20,5)`, nên child world Location là `(60,40,5)`, world Yaw là 90°. Các số relative được giữ nhưng mốc thay đổi. Mong vật không đổi world đòi Keep World ở các thành phần cần bất biến. Việc đổi rule phải được thử lại từ baseline, không chỉnh tay sau kết quả.

**Bài 4.** World trước detach là `(340,340,170)`, Yaw30°, Scale `(0.4,0.6,0.8)`. Keep World giữ bộ world ấy và bỏ parent. Keep Relative giữ các số `(20,-20,10)`, -60°, `(0.2,0.3,0.4)`; khi không còn parent, đó là bộ world trong điều kiện đề. Nó không nhớ lịch sử; chỉ giữ dữ liệu relative ngay trước thao tác.

**Bài 5.** Ba phép kiểm hợp lý là: xác nhận Parent reference đúng DockMesh, kiểm socket tồn tại trên chính reference ấy, và so attach parent/socket cùng world transform điểm gắn sau thao tác. Nhánh false phải dừng trước attach và ghi BLOCKED/negative-test đúng thiết kế. Không tự thay Parent, xóa socket name thành None hoặc kéo nhãn; transform và quan hệ trước phải nguyên vẹn. Hình “đi theo” chỉ chứng minh một phần hành vi, chưa xác nhận đúng socket.

**Bài 6.** Relative Scale là `(0.2,0.3,0.4)`; sau khi parent Scale 3, child world Scale là `(0.6,0.9,1.2)`. Đây là kết quả đúng của chuỗi transform. Sửa asset mesh dùng chung tác động cả nơi sử dụng khác và không giải thích yêu cầu về transform. Cần quyết định parent có được Scale sau gắn không hoặc thiết kế giữ kích thước riêng, rồi kiểm lại; không gọi hành vi đã dự đoán là lỗi engine.

</details>

## 15. Câu hỏi tự kiểm tra

1. Attach Actor To Component thay quan hệ của mesh bất kỳ hay của Root Component của Actor Target?
2. Vì sao chọn đúng Actor cha vẫn có thể chọn sai Parent?
3. Keep World làm relative transform không đổi hay tính relative mới? Nêu một bằng chứng số.
4. Nếu root đã có parent trước khi reparent, Keep Relative lấy dữ liệu nào để giữ?
5. Tại sao cần đọc Return Value và parent/socket chứ không chỉ nhìn đối tượng di chuyển?
6. Tắt simulation có tự khôi phục attachment đã bị tháo do bật simulation không?
7. Vì sao một lượt chỉ xác minh A4 chưa đủ để kết luận nhãn giữ kích thước world khi bệ Scale về sau?
8. Sửa socket trên Static Mesh có cùng phạm vi với sửa Location của một Actor instance không?

<details>
<summary>Đáp án gợi ý cho 8 câu tự kiểm tra</summary>

1. **Root Component của Actor Target.** Bởi vậy cần phân biệt thao tác trên Actor với thao tác chỉ lên một Scene Component con; mesh nhìn thấy có thể đang lệch root.
2. **Socket và offset thuộc Component cụ thể.** Carrier.SceneRoot và Carrier.DockMesh không phải cùng mốc. Parent phải là Component chứa điểm gắn cần dùng.
3. **Tính relative mới để giữ world tại thời điểm gắn.** Trong A1, world Location vẫn `(340,340,170)` nhưng relative Location trở thành `(20,-20,10)`. Đọc Details theo sai không gian sẽ tạo cảm giác vật đã đổi chỗ.
4. **Relative hiện tại dưới parent cũ.** Không lấy world đang nhìn và cũng không tự nhớ offset được dùng trong một phiên cũ. Cần snapshot nguồn trước reparent.
5. **Vì cả quan hệ lẫn sản phẩm đều có thể sai một phần.** Return false là lỗi thao tác; return true cũng chưa chứng minh đúng Component/socket hoặc đúng tỷ lệ. Phải đọc trạng thái và bất biến yêu cầu.
6. **Không.** Với trường hợp single body được API mô tả, bật simulation có thể detach; tắt nó không tự attach lại. Thiết kế cần một bước gắn có kiểm chứng nếu muốn quan hệ trở lại.
7. **Keep World Scale là lựa chọn tại thao tác attach.** Relative Scale vừa tính vẫn được nhân với parent về sau. Case parent 2→3 làm child thành `(0.6,0.9,1.2)`; yêu cầu dài hạn phải có test riêng.
8. **Không.** Socket là dữ liệu asset có thể được nhiều Component cùng sử dụng; Location instance chỉ mô tả một bản đặt. Cần bản mesh thử và kiểm nguồn sử dụng trước khi sửa socket của asset dùng chung.

</details>

## 16. Checklist nghiệm thu

- [ ] Ghi được Actor Target, root của nó, Parent Component và socket, không chỉ hai tên Actor.
- [ ] Xác nhận các Component thuộc đúng World/lượt thử và đủ điều kiện vòng đời trước attach.
- [ ] Đặt rõ Mobility, physics, Weld và Absolute flags trong mốc; không dựa vào mặc định chưa kiểm.
- [ ] Kiểm socket có tên trên chính Parent; nhánh thiếu socket dừng trước mutation.
- [ ] Viết riêng bất biến Location, Rotation và Scale tại thời điểm gắn.
- [ ] Ghi world và relative trước thao tác để giải thích Keep Relative hoặc reparent.
- [ ] Đọc Return Value, attach parent và attach socket ngay sau attach.
- [ ] So transform sau với dự đoán đúng ngưỡng, không chỉ so một ảnh Perspective.
- [ ] Thử ít nhất một thay đổi của parent sau attach để kiểm yêu cầu thật của tính năng.
- [ ] Chọn rõ rule khi detach và xác nhận child không còn bị kéo theo parent sau đó.
- [ ] Reset baseline giữa case, không dùng kết quả case trước làm mốc ngầm.
- [ ] Giữ asset mesh có socket trong phạm vi thử; không sửa nguồn dùng chung để che lỗi instance.
- [ ] Tách physics, replication, non-uniform scale và packaged validation thành giới hạn hoặc test riêng.
- [ ] Ghi expected, observed, RunId, phiên bản và PASS/FAIL/BLOCKED/NOT RUN đúng bằng chứng.

Attachment tốt bắt đầu từ một câu hỏi cụ thể: “Tôi muốn giữ điều gì, ở thời điểm nào, so với mốc nào?” Khi trả lời được câu đó cho cả ba thành phần Transform, node gắn chỉ còn là bước thực thi; phép kiểm trước/sau mới là điều bảo vệ tính năng khỏi sai lệch.

## Tài liệu tham khảo

- [Skeletal Mesh Sockets — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-sockets-in-unreal-engine?application_version=5.6): mô tả socket, phạm vi Skeleton/mesh và các lựa chọn attachment.
- [Using Sockets With Static Meshes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-sockets-with-static-meshes-in-unreal-engine?application_version=5.6): Socket Manager và cách dùng socket trên Static Mesh.
- [AActor::K2_AttachToComponent — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_AttachToComponent?application_version=5.5): Target root, Parent Component, điều kiện đăng ký và cảnh báo welding.
- [EAttachmentRule — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/EAttachmentRule?application_version=5.5): ba quy tắc cho từng thành phần Transform.
- [FAttachmentTransformRules — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FAttachmentTransformRules?application_version=5.5): cấu trúc rule riêng cho Location, Rotation, Scale và các preset.
- [EDetachmentRule — API UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/EDetachmentRule?application_version=5.8): hai quy tắc khi tháo khỏi parent.
- [USceneComponent — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5): transform, attachment và truy vấn socket.
- [Components — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): các loại Component và vòng đời đăng ký.
- [Actor Mobility — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-mobility-in-unreal-engine?application_version=5.6): phạm vi Static, Stationary và Movable.
- [Coordinate System and Spaces — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6): trục và các không gian tọa độ.
- [UPrimitiveComponent::SetSimulatePhysics — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetSimulatePhysics?application_version=5.5): giới hạn single body, detach và việc không tự attach lại khi tắt simulation.
