# Xây cây Component và phân biệt transform tương đối với transform thế giới

> **Trọng tâm bài học:** Xây cây Component theo phạm vi chuyển động, rồi đọc Transform tương đối và thế giới từ đúng instance, Target và attachment parent. **Nguyên tắc cốt lõi:** Khóa baseline, đổi một yếu tố và đối chiếu cả nhánh chịu tác động lẫn đối chứng; đặt world tại một thời điểm không tự hủy quan hệ kế thừa từ parent.

## Mục tiêu học tập

Sau khi hoàn thành, bạn cần có thể:

1. Vẽ cây Component từ yêu cầu chuyển động, chỉ ra parent trực tiếp và các nhánh cùng cấp.
2. Phân biệt Transform tương đối của một Scene Component với Transform thế giới của chính nó.
3. Theo một đường từ root qua hai cấp parent để tính vị trí cuối trong trường hợp đã giới hạn rõ.
4. Chọn đúng Target và đúng không gian cho một lệnh đổi vị trí.
5. Chứng minh một thay đổi nhánh nhãn không làm nhánh đèn hoặc vật phẩm thay đổi ngoài ý muốn.
6. Bàn giao cây, bảng số liệu và phép thử mở lại mà không gọi một ảnh phối cảnh đẹp là bằng chứng đầy đủ.

## 1. Bối cảnh và giới hạn của bài

Một Actor kệ trưng bày có nhiều mốc: chân kệ, khung vật phẩm, nhãn và đèn. Gắn mọi thứ vào mesh chân kệ có thể làm lần đổi kích thước kéo giãn các khoảng cách ngoài ý muốn. Ghi world location cho từng phần lại bỏ phí cấu trúc chuyển động theo nhóm.

Bài xây **một Blueprint Actor với cây Component nhiều nhánh**, không phải bài gắn hai Actor. Dùng số liệu để xác định phần nào đi cùng, mỗi bộ số đo từ đâu và thao tác có vượt phạm vi không.

Các bảng kết quả bên dưới là kết quả kỳ vọng được suy ra từ fixture của bài, không phải nhật ký đã chạy trong Unreal Engine. Khi thực hành, phải giữ riêng giá trị quan sát thực tế và phần chưa chạy.

### 1.1. Điều kiện thực hành

Dùng một dự án Unreal Engine có thể tạo Blueprint Actor và một Level thử riêng. Ví dụ được viết với giao diện, khái niệm UE 5.6; các trang Blueprint API hiện hành có thể hiển thị phiên bản mới hơn. Tên node là từ khóa để tìm theo đúng kiểu Target, không phải cam kết mọi phiên bản có cùng vị trí menu hoặc cùng hình thức pin.

Chuẩn bị:

- Một folder nội dung của bài, chẳng hạn `/Game/Labs/BranchShelf`.
- Một map thử tên `L_BranchShelf`.
- Một Static Mesh Cube chuẩn có kích thước nguồn **100 × 100 × 100 cm**, pivot giữa.
- Khả năng xem Components, Details và Output Log.
- Một camera hoặc góc quan sát thuận tiện; không cần xây hệ thống điều khiển người chơi.

Nếu Cube nguồn khác kích thước, vẫn có thể học vị trí origin của Component, nhưng không được dùng các kích thước hình học trong bài như thể đã xác nhận. Không sửa mesh nguồn dùng chung để ép nó trùng fixture; chọn tài nguyên thử phù hợp hoặc ghi rõ thay đổi và tính lại.

### 1.2. Những điều cố tình không đưa vào baseline

Fixture chuẩn không dùng socket, skeletal animation, mô phỏng vật lý, attachment giữa các Actor, replication hay chuyển động theo Tick. Tất cả Scene Component có Location, Rotation, Scale ở chế độ tương đối thông thường; không bật các cờ absolute transform. Các mốc trung gian có Scale bằng `(1, 1, 1)`.

Đây là giới hạn của phép thử, không phải của engine. Thêm cơ chế mới thì phải kiểm chứng lại giả định.

## 2. Cây không gian phải diễn tả quan hệ, không chỉ làm danh sách gọn

Actor sở hữu Component; attachment giữa Scene Component mô tả quan hệ không gian. Mỗi Scene Component có tối đa một parent trực tiếp và có thể có nhiều child, không tạo vòng. ActorComponent thuần không có Transform, còn Scene Component có thể làm mốc không mang hình học. Xem [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6).

Ví dụ, ba quan hệ dưới đây khác nhau:

```text
Cùng được sở hữu bởi BP_BranchShelf_A:
  DisplayFrame, LabelPivot, LampPivot

Gắn không gian:
  LabelPivot nằm dưới DisplayFrame
  LampPivot nằm dưới SceneRoot

Tham chiếu asset:
  StandVisual và ItemVisual có thể cùng dùng mesh Cube
```

Dùng cùng mesh không làm hai Component tự gắn vào nhau. Cùng thuộc một Actor cũng không làm chúng thành quan hệ parent–child trực tiếp.

### 2.1. Đặt câu hỏi trước khi chọn parent

Hãy viết yêu cầu bằng một câu có thể kiểm tra:

- Nâng khung trưng bày thì vật phẩm và nhãn phải cùng nâng.
- Chỉnh nhãn để tránh vật phẩm thì vật phẩm phải đứng yên.
- Xoay giá đỡ đèn thì đèn đổi vị trí quanh giá đỡ, còn nhãn không đổi.
- Di chuyển toàn bộ kệ trong Level thì mọi nhánh phải đi theo.
- Đổi tỷ lệ mesh chân kệ chỉ đổi phần hình học chân kệ, không kéo giãn tọa độ của nhãn hoặc đèn.

Thêm mốc khi có trách nhiệm không gian riêng và một phép kiểm tra phạm vi tương ứng.

### 2.2. Root là mốc chung, không phải thứ tự đầu tiên tùy ý

Transform Actor được lấy từ Root Component phù hợp của nó, chứ không phải từ mesh nào có vẻ lớn nhất. Một mesh child có thể nằm xa root mà vị trí Actor vẫn không đổi. [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6) mô tả mối liên hệ này.

SceneRoot là root trung tính, tách kích thước chân kệ khỏi mốc thiết kế. Actor/root world đặt cả bộ; LabelPivot relative bố trí nhãn so với parent.

## 3. Đọc Transform với đủ danh tính và không gian

Transform gồm Location, Rotation và Scale; cùng số Location trong hai không gian có thể chỉ hai nơi khác nhau.

| Thông tin | Câu hỏi nó trả lời | Ví dụ của bài |
|---|---|---|
| Actor/root world transform | Cả kệ được đặt ở đâu trong Level? | Kệ A ở `(1000, 200, 0)`, Yaw `90°` |
| Component relative transform | Component này được bố trí thế nào so với attachment parent? | `LabelPivot` ở `(0, -80, 30)` so với `DisplayFrame` |
| Component world transform | Origin hiện tại của Component ở đâu trong Level? | `LabelPivot` của A ở `(1000, 380, 150)` tại R0 |
| Hướng gizmo | Thao tác kéo đang căn theo hướng trục nào? | World hoặc Local của công cụ |
| Mesh asset/pivot nguồn | Hình học nằm quanh origin Component ra sao? | Cube 100 cm có pivot giữa |

Mỗi hàng báo cáo cần instance, Component, parent, không gian và đơn vị; “Label = 0, -80, 30” chưa đủ để tái hiện.

### 3.1. Relative là so với parent trực tiếp

LabelPlate đo relative từ parent trực tiếp LabelPivot, không từ root hay DisplayFrame. Trong baseline không socket/absolute, Relative Location `(0,0,0)` đặt nó tại origin LabelPivot, không phải world origin.

`Get Relative Transform` trả Transform so với parent; `Get World Transform` trả component-to-world transform. Chọn cùng một Component cho cả hai getter để có một cặp số có thể đối chiếu. Các node được mô tả trong [Get Relative Transform](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/GetRelativeTransform) và [Get World Transform](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/GetWorldTransform).

### 3.2. Đổi hướng gizmo không đồng nghĩa đổi dữ liệu thành world

Đổi gizmo sang World chỉ đổi hướng thao tác, không tự bỏ parent hoặc biến dữ liệu relative thành world. Dùng getter có tên rõ ràng để xác nhận. Xem [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6) là nguồn tra cứu cho hệ trục và các không gian tọa độ.

### 3.3. Chọn instance và class là một quyết định khác

Sửa mặc định/cây trong Blueprint Editor khác gọi setter trên Component instance A ở Play. B là đối chứng cho phạm vi instance. Trước thao tác, xác nhận đang sửa lớp, bản đặt trong Level hay world của phiên chơi; cùng mesh không đồng nghĩa chung transform.

## 4. Tính bằng chuỗi mốc, không cộng mù các Location

Phần tính số dưới đây là mô hình sư phạm của fixture: Scale của root và mọi mốc trung gian đều bằng 1, chỉ có Rotation quanh Z, không có socket hoặc absolute transform.

Với một child có Relative Location `q`, parent có World Location `p` và World Yaw `θ`:

```text
qx = tọa độ X tương đối của child
qy = tọa độ Y tương đối của child
qz = tọa độ Z tương đối của child

worldX = px + cos(θ) × qx - sin(θ) × qy
worldY = py + sin(θ) × qx + cos(θ) × qy
worldZ = pz + qz
```

Công thức chỉ tính **origin** trong giả định đã khóa, không tính kích thước, collision hoặc mọi tổ hợp Rotation/Scale.

### 4.1. Ba quy tắc xoay để tự đối chiếu

Trong các ca của bài:

| Yaw parent | Offset tương đối `(x, y, z)` sau xoay |
|---:|---|
| `0°` | `(x, y, z)` |
| `90°` | `(-y, x, z)` |
| `180°` | `(-x, -y, z)` |

Sau đó mới cộng vị trí world của parent. Nhầm bước này sẽ làm một child dường như “đi sai trục” dù setter đã nhận đúng đầu vào relative.

Chỉ cộng Yaw theo chuỗi trong trường hợp yaw-only này; không cộng từng ô Euler cho chuỗi Pitch/Roll tùy ý.

### 4.2. Tính từ ngoài vào trong

Ví dụ đầu vào:

```text
Actor A / SceneRoot:
  World Location = (1000, 200, 0)
  World Yaw = 90°

DisplayFrame so với SceneRoot:
  Relative Location = (100, 0, 120)
  Relative Yaw = 90°

LabelPivot so với DisplayFrame:
  Relative Location = (0, -80, 30)
  Relative Yaw = -90°
```

Bước 1, tìm `DisplayFrame`:

```text
Root xoay offset (100, 0, 120) thành (0, 100, 120)
DisplayFrame world location = (1000, 300, 120)
DisplayFrame world yaw = 90° + 90° = 180°
```

Bước 2, tìm `LabelPivot` từ **DisplayFrame đã tính**, không quay lại root:

```text
DisplayFrame xoay offset (0, -80, 30) thành (0, 80, 30)
LabelPivot world location = (1000, 380, 150)
LabelPivot world yaw = 180° - 90° = 90°
```

Nếu cộng trực tiếp ba Location chưa xét xoay, bạn sẽ có `(1100, 120, 150)`. Số đó không phải vị trí nhãn của fixture. Sai lầm nằm ở cách đổi mốc, không phải bằng chứng engine đảo trục.

### 4.3. Dùng engine để đổi mốc khi không muốn tự viết lượng giác

Cho một điểm `q` trong không gian parent, lấy `Get World Transform` của parent rồi đưa vào `Transform Location`. Ngược lại, đưa điểm world và cùng Transform parent vào `Inverse Transform Location` để tìm tọa độ của điểm trong không gian parent.

Hai node xử lý một **vị trí**, bao gồm ảnh hưởng của tịnh tiến. Không thay chúng bằng thao tác đổi vector hướng rồi quên cộng hoặc trừ vị trí gốc. Tham khảo [Transform Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Math/Transform/TransformLocation) và [Inverse Transform Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Math/Transform/InverseTransformLocation).

Chọn sai parent vẫn sai dù node trả đúng kiểu dữ liệu: đừng dùng Transform SceneRoot để đổi một điểm cần đo theo DisplayFrame.

## 5. Sản phẩm mẫu: cây BranchShelf nhiều nhánh

Tạo Blueprint Actor tên `BP_BranchShelf`. Cây chuẩn có tám Component:

```text
BP_BranchShelf
└─ SceneRoot              [Scene Component, root]
   ├─ StandVisual         [Static Mesh Component]
   ├─ DisplayFrame        [Scene Component]
   │  ├─ ItemVisual       [Static Mesh Component]
   │  └─ LabelPivot       [Scene Component]
   │     └─ LabelPlate    [Static Mesh Component]
   └─ LampPivot           [Scene Component]
      └─ LampLight        [Point Light Component]
```

`StandVisual`, `DisplayFrame` và `LampPivot` là các nhánh cùng cấp. `ItemVisual` và `LabelPivot` cùng nằm dưới `DisplayFrame`, nhưng không nằm dưới nhau.

`LabelPlate` là tấm hình học đại diện cho bảng nhãn. Bài không xây font, nội dung văn bản hay đo độ dễ đọc của bảng. `LampLight` là Point Light: thay đổi vị trí nguồn sáng là đối tượng đo; không dùng góc xoay của Point Light để suy ra hướng chùm sáng như một Spotlight.

### 5.1. Bảng mặc định của lớp

Mọi Pitch/Roll bằng `0°`. Yaw được ghi riêng để tránh nhầm thứ tự pin của `Make Rotator`.

| Component | Attachment parent | Relative Location (cm) | Relative Yaw | Relative Scale |
|---|---|---|---:|---|
| `StandVisual` | `SceneRoot` | `(0, 0, 50)` | `0°` | `(2, 1, 1)` |
| `DisplayFrame` | `SceneRoot` | `(100, 0, 120)` | `90°` | `(1, 1, 1)` |
| `ItemVisual` | `DisplayFrame` | `(20, 0, 10)` | `0°` | `(0.4, 0.4, 0.4)` |
| `LabelPivot` | `DisplayFrame` | `(0, -80, 30)` | `-90°` | `(1, 1, 1)` |
| `LabelPlate` | `LabelPivot` | `(0, 0, 0)` | `0°` | `(0.1, 0.6, 0.3)` |
| `LampPivot` | `SceneRoot` | `(-50, 0, 180)` | `0°` | `(1, 1, 1)` |
| `LampLight` | `LampPivot` | `(30, 0, 20)` | `0°` | `(1, 1, 1)` |

`SceneRoot` không có attachment parent trong baseline. Khi đặt Actor vào Level, dùng Actor/root **World Transform** để xác định vị trí cả sản phẩm. Không lấy Relative Location của root không có parent làm trọng tâm nghiệm thu relative trong bài.

### 5.2. Vì sao chọn cấu trúc này?

1. **Mốc trung gian không mang hình học:** `DisplayFrame`, `LabelPivot` và `LampPivot` có Scale 1. Kích thước của tấm nhãn hoặc chân kệ nằm ở mesh leaf, nên các phép đo khoảng cách không bị biến thành cách bù ngược cho Scale của hình học.
2. **Nhánh đèn tách khỏi khung:** nâng khung trưng bày không được tự nâng đèn. Nếu thiết kế thật yêu cầu đèn đi theo khung, phải đổi hợp đồng và parent có chủ ý, không chỉ sửa một hàng kỳ vọng cho hết lỗi.
3. **Nhãn có pivot riêng:** có thể chỉnh origin của bảng nhãn mà không dịch vật phẩm cùng cấp; sau này có thể thêm phản hồi hiển thị dưới nhánh nhãn mà không sửa nhánh vật phẩm.
4. **Một mesh nguồn, ba mục đích hình học:** Cube giúp nhìn thấy vị trí và kích thước đơn giản, nhưng mỗi Component có transform riêng. Việc dùng cùng asset không được đánh tráo thành quan hệ chuyển động.

## 6. Dựng Blueprint và giữ các giả định nhìn thấy được

### 6.1. Tạo và xác nhận root

1. Tạo Blueprint Class từ Actor trong folder thử.
2. Mở tab Components, tạo một Scene Component và đặt tên `SceneRoot`.
3. Đưa nó thành Root Component bằng thao tác phù hợp với phiên bản Editor.
4. Xác nhận `SceneRoot` được hiển thị là root, không vô tình là child của một root cũ còn dùng.
5. Compile và Save, rồi chọn lại root để xác nhận danh tính.

Dùng Blueprint Actor thử mới nếu lớp kế thừa khóa root khác; không sửa lớp không thuộc phạm vi để ép fixture khớp.

### 6.2. Thêm từng nhánh, kiểm indentation ngay

Chọn `SceneRoot`, thêm `StandVisual`, `DisplayFrame` và `LampPivot`. Sau đó chọn đúng parent trước khi thêm child. Cuối cùng đọc lại cây từng dòng, không chỉ đếm đủ tám Component.

Trong Blueprint Viewport, chọn Component bằng danh sách và kiểm tên ở đầu Details rồi mới nhập số. Cách chọn và chỉnh Component trong Viewport được mô tả ở [Blueprint Editor Viewport](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-mode-viewport-in-the-blueprints-visual-scripting-editor-for-unreal-engine).

Sau reparent, đọc lại parent và nhập bảng mặc định trên cây đúng. Chưa coi đây là phép thử attachment rule.

### 6.3. Thiết lập hình học và trạng thái

- Gán cùng Cube chuẩn cho `StandVisual`, `ItemVisual` và `LabelPlate`.
- Nhập Relative Location, Yaw và Scale theo bảng.
- Đặt các Component được di chuyển khi chơi thành `Movable` ở nơi có thuộc tính tương ứng và giữ mobility tương thích dọc cây.
- Đặt `Simulate Physics = false` cho các mesh.
- Dùng `No Collision` cho ba mesh trong fixture, không dùng Sweep ở các lệnh đo.
- Không gán socket hoặc parent bone.
- Không bật absolute Location, Rotation hoặc Scale.
- Giữ Construction Script và Tick không có logic tự đặt lại các transform của bài.

Chọn và ghi độ sáng/radius đèn đủ quan sát. Chỉ đo vị trí trong bài; độ sáng còn phụ thuộc môi trường và exposure.

### 6.4. Một kiểm tra hình học độc lập

Với Cube 100 cm, `StandVisual` có Scale `(2,1,1)` nên kích thước hình học là `200 × 100 × 100 cm` trong điều kiện fixture. Origin của nó ở `Z=50`, do đó đáy hình học ở `Z=0` khi Actor root Z bằng 0 và không có Pitch/Roll.

Đây là kiểm nguồn mesh/scale leaf. DisplayFrame đo từ SceneRoot, không từ mặt trên chân kệ; đổi chiều cao thân không tự làm khung bám mặt trên.

## 7. Xây công cụ chụp số liệu của chính fixture

Không cần viết một hệ thống debug tổng quát. Dùng Component reference cụ thể để người học luôn biết đang đo phần nào.

### 7.1. Ba biến của Actor thử

Tạo các biến instance editable:

| Biến | Kiểu | Mặc định lớp | Cách dùng |
|---|---|---|---|
| `bRunProbe` | Boolean | `false` | Chỉ bật trên A để thực hiện ca thử |
| `ProbeCase` | Integer | `0` | Chọn R0–R5 trên A |
| `RunTag` | String | `CONTROL` | Phân biệt A, B và dữ liệu của phiên |

Không chọn Component cần sửa bằng `Get Component by Class` rồi lấy kết quả đầu tiên. Cây có nhiều Scene Component; kiểu lớp không đủ định danh `LabelPivot`. Kéo đúng Component từ danh sách Components vào graph để có reference được đặt tên.

### 7.2. Function EmitRow

Tạo function `EmitRow` với hai input:

- `Component`: Scene Component Object Reference.
- `Stage`: String.

Graph bằng lời, mỗi bước là một node hoặc một thao tác dữ liệu rõ ràng:

```text
EmitRow(Component, Stage)
  → Is Valid(Component)?
      false: Print String "BRANCHSHELF | invalid component | Stage"
             kết thúc function
      true:
        Name = Get Object Name(Component)
        Parent = Get Attach Parent(Component)
        ParentName = Get Object Name(Parent) nếu Parent valid, ngược lại "<none>"
        Relative = Get Relative Transform(Component)
        World = Get World Transform(Component)
        Break Transform(Relative)
        Break Transform(World)
        Format Text có RunTag, Stage, Name, ParentName,
                    Relative Location, Relative Rotation, Relative Scale,
                    World Location, World Rotation, World Scale
        Convert Text to String
        Print String, Print to Log = true
```

Dùng tên pin khi đọc Rotation; đừng ghi một bộ ba rồi quên nó là Roll/Pitch/Yaw hay Pitch/Yaw/Roll. Một lựa chọn dễ đối chiếu là in cả Rotator và một trường Yaw riêng. Không so chuỗi hiển thị tuyệt đối để xét góc tương đương, vì `180°` và `-180°` có thể biểu diễn cùng hướng.

`Get Object Name` ghi tên object thực tế, có thể có hậu tố do engine tạo; nó không thay một ID nghiệp vụ hay nhãn Actor trong Outliner. Đối chiếu reference đã chọn với tên/parent thực, không viết bộ lọc chỉ nhận đúng một chuỗi tên mẫu nếu phiên bản của bạn có hậu tố. Node được mô tả ở [Get Object Name](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/GetObjectName).

Các getter trong function chỉ đọc. Không nối một setter vào đường chụp dữ liệu. Gọi lại `EmitRow` không được làm cảnh tiếp tục di chuyển.

### 7.3. Function Snapshot

`Snapshot(Stage)` gọi `EmitRow` theo danh sách cố định:

```text
SceneRoot
StandVisual
DisplayFrame
ItemVisual
LabelPivot
LabelPlate
LampPivot
LampLight
```

Danh sách trực tiếp tránh phụ thuộc thứ tự mảng “all components”; fixture này không cần đệ quy.

Một hàng báo cáo tối thiểu:

```text
RunTag=A_R2
Stage=after
Component=LabelPivot
Parent=DisplayFrame
RelLocation=(0,-120,30)
WorldLocation=(1000,420,150)
WorldYaw=90
```

Đây là số kỳ vọng R2, chưa phải log thực. Ghi thêm engine, map, mã ca và stage để không trộn lượt.

### 7.4. Function ApplyABaseline

Function này chỉ được gọi trên instance A của bàn thử. Nó chủ động đặt lại dữ kiện trước mỗi ca:

1. `Set Actor Location and Rotation` cho `Self`: Location `(1000,200,0)`, Pitch/Roll `0`, Yaw `90°`; Sweep tắt.
2. `Set Actor Scale 3D`: `(1,1,1)`.
3. Đặt Relative Transform của bảy Component còn lại đúng bảng mục 5.1.
4. Không thay parent bằng function này; cây phải đúng từ preflight.
5. Không sửa `ProbeCase`, `RunTag` hoặc instance B.

Nếu setter đặt root báo thất bại hoặc các thuộc tính mobility không đúng baseline, dừng lượt và ghi BLOCKED; không tiếp tục gọi các hàng sau là kết quả hợp lệ. Khi đọc snapshot trước ca, kiểm root thật sự đạt Location/Rotation/Scale yêu cầu.

Để nhập bước 3, dùng `Make Transform` với Location từ bảng, Rotation tạo bằng các pin có tên Pitch/Yaw/Roll và Scale tương ứng, nối vào `Set Relative Transform` của đúng Component. Thực hiện đủ bảy setter theo danh sách bảng, không chỉ reset các mốc đã sửa ở ca trước. Hợp đồng node được nêu ở [Set Relative Transform](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeTransform).

Nếu parent sai, dừng ở preflight thay vì dùng baseline transform để che lỗi. Một bộ số đúng trên cây sai vẫn không phải fixture đã được thiết lập đúng.

### 7.5. Đường gọi duy nhất khi bắt đầu phiên

Giữ Construction Script không ghi transform và Event Tick không nối công việc của bài. Dùng một lần gọi BeginPlay cho từng instance:

```text
Event BeginPlay
  → Branch bRunProbe
      false:
        Snapshot("B0")
      true:
        ApplyABaseline()
        Snapshot("R0-before")
        Switch on Int ProbeCase
          0: Snapshot("R0-after")
          1: chạy mutation R1 rồi Snapshot("R1-after")
          2: chạy mutation R2 rồi Snapshot("R2-after")
          3: chạy mutation R3 rồi Snapshot("R3-after")
          4: chạy R4a; Snapshot("R4a-after");
             chạy R4b; Snapshot("R4b-after")
          5: chạy mutation R5 rồi Snapshot("R5-after")
          default: Print String "BLOCKED: ProbeCase outside 0..5"
```

Không dùng delay để che nguồn ghi đè trong fixture đồng bộ, không collision/physics. Tìm và loại nguồn thay đổi ngoài baseline.

Không giả định BeginPlay của A phải in trước B. Dùng tag để gom dữ liệu theo instance và stage; thứ tự giữa hai Actor không phải yêu cầu của bài.

Các đoạn chữ là recipe nối node, không phải script để dán vào Unreal hoặc bằng chứng đã build.

## 8. Ba mốc đọc đầu tiên: class, root thế giới và child tương đối

Đặt hai instance của `BP_BranchShelf` vào `L_BranchShelf`:

| Instance | Actor/root World Location | World Yaw | World Scale | Probe |
|---|---|---:|---|---|
| A | `(1000,200,0)` | `90°` | `(1,1,1)` | `bRunProbe=true`, `ProbeCase=0`, `RunTag=A_R0` |
| B | `(1600,200,0)` | `0°` | `(1,1,1)` | `bRunProbe=false`, `RunTag=B_CONTROL` |

B chụp mặc định lớp cùng root đã đặt; các ca của A không được sửa B. Kiểm và phục hồi override ngoài fixture trước khi dùng B làm đối chứng.

### 8.1. Mốc 1: bảng relative

Trước khi chơi, mở class và xác nhận bảng mặc định mục 5.1. Trong snapshot R0, các child của A và B có Relative Transform giống bảng đó. Riêng world transform khác vì root được đặt khác nhau.

Ví dụ:

```text
A.LabelPivot.RelativeLocation = (0,-80,30)
B.LabelPivot.RelativeLocation = (0,-80,30)

A.LabelPivot.WorldLocation = (1000,380,150)
B.LabelPivot.WorldLocation = (1780,200,150)
```

Đây là phép kiểm trực tiếp rằng relative không đồng nghĩa world và không phải tọa độ của một bản asset toàn cục.

### 8.2. Mốc 2: root → khung

A root Yaw `90°` biến offset khung `(100,0,120)` thành `(0,100,120)`. Vậy `DisplayFrame` của A ở `(1000,300,120)` và có World Yaw `180°`.

B root Yaw `0°` không quay offset ấy. `DisplayFrame` của B ở `(1700,200,120)`, World Yaw `90°`.

### 8.3. Mốc 3: khung → vật phẩm và nhãn

Bảng world R0 kỳ vọng:

| Component | A World Location (cm) | A World Yaw | B World Location (cm) |
|---|---|---:|---|
| `SceneRoot` | `(1000,200,0)` | `90°` | `(1600,200,0)` |
| `StandVisual` | `(1000,200,50)` | `90°` | `(1600,200,50)` |
| `DisplayFrame` | `(1000,300,120)` | `180°` | `(1700,200,120)` |
| `ItemVisual` | `(980,300,130)` | `180°` | `(1700,220,130)` |
| `LabelPivot` | `(1000,380,150)` | `90°` | `(1780,200,150)` |
| `LabelPlate` | `(1000,380,150)` | `90°` | `(1780,200,150)` |
| `LampPivot` | `(1000,150,180)` | `90°` | `(1550,200,180)` |
| `LampLight` | `(1000,180,200)` | `90°` | `(1580,200,200)` |

Bảng World Yaw của A được ghi để chẩn đoán hướng mốc, không để suy ra hướng chùm sáng Point Light. Với B, world yaw nhãn là `0°`, còn khung là `90°`.

Mốc trung gian world Scale 1, mesh leaf giữ scale như bảng relative. Chân kệ không phải parent của khung nên scale của nó không quyết định khoảng cách mốc khung.

Để tự kiểm ItemVisual A, quay offset `(20,0,10)` bằng Yaw 180 của DisplayFrame thành `(-20,0,10)` rồi cộng `(1000,300,120)`. Điểm nhận được là `(980,300,130)`. Hàng này xác nhận bạn đã dùng orientation của parent trực tiếp, không chỉ orientation của Actor root.

## 9. Sáu ca thử tách biệt, chỉ R4 có hai bước nối tiếp

Mỗi ca R0–R5 bắt đầu bằng một phiên mới và `ApplyABaseline` trên A. Chỉ R4 cố tình có R4a rồi R4b trong cùng lượt. Không chạy R1 xong giữ cảnh đó rồi tự coi R2 vẫn bắt đầu từ R0.

Sau khi Stop Play, không dùng Keep Simulation Changes để đưa kết quả thử về mẫu thiết kế. Chỉnh `ProbeCase`, `RunTag` trên instance A rồi chạy phiên mới. Map thử và Blueprint được lưu trước khi bắt đầu.

### 9.1. R0: không mutation, xác nhận công cụ đọc

Chọn `ProbeCase=0`. So `R0-before` và `R0-after`; mọi transform phải không đổi. B0 phải khớp cột B của bảng mốc.

Nếu chính lần chụp snapshot làm số thay đổi, sửa công cụ đọc trước. Một công cụ đo có tác dụng phụ không được dùng để kết luận setter nào sai.

### 9.2. R1: nâng khung, giữ nhánh đèn

Mutation duy nhất:

```text
Set Relative Location
  Target = DisplayFrame
  New Location = (100,0,160)
  Sweep = false
```

Kết quả kỳ vọng trên A:

| Component | World Location sau R1 |
|---|---|
| `SceneRoot` | `(1000,200,0)` |
| `StandVisual` | `(1000,200,50)` |
| `DisplayFrame` | `(1000,300,160)` |
| `ItemVisual` | `(980,300,170)` |
| `LabelPivot` và `LabelPlate` | `(1000,380,190)` |
| `LampPivot` | `(1000,150,180)` |
| `LampLight` | `(1000,180,200)` |

Relative Location của `DisplayFrame` đổi Z thêm 40; Relative Transform của vật phẩm và nhãn không đổi. World Z của chúng cùng tăng 40 vì đi theo parent khung. Root, chân kệ, đèn và toàn bộ B không đổi.

Nếu đèn cũng nâng, kiểm parent của `LampPivot` trước. Đừng sửa thêm một lệnh hạ đèn 40 cm để bù cho cây sai.

### 9.3. R2: chỉnh nhãn, giữ vật phẩm

Từ baseline mới, mutation duy nhất:

```text
Set Relative Location
  Target = LabelPivot
  New Location = (0,-120,30)
  Sweep = false
```

Relative delta của nhãn là `(0,-40,0)`. Parent `DisplayFrame` đang có World Yaw `180°`, nên world delta là `(0,40,0)`.

Kỳ vọng:

- `LabelPivot` và `LabelPlate` tới `(1000,420,150)`.
- `DisplayFrame` vẫn `(1000,300,120)`.
- `ItemVisual` vẫn `(980,300,130)`.
- `LampLight` vẫn `(1000,180,200)`.
- Root, chân kệ và B không đổi.
- `LabelPlate.RelativeLocation` vẫn `(0,0,0)` vì tấm nhãn đi theo pivot của nó.

World Y tăng không chứng minh setter đảo dấu sai; hướng parent giải thích delta của R2.

### 9.4. R3: xoay cả root, giữ cấu trúc bên trong

Mutation từ baseline:

```text
Set Actor Rotation
  Target = Self
  New Rotation = Pitch 0°, Yaw 0°, Roll 0°
```

Kỳ vọng world của A:

| Component | World Location sau R3 |
|---|---|
| `StandVisual` | `(1000,200,50)` |
| `DisplayFrame` | `(1100,200,120)` |
| `ItemVisual` | `(1100,220,130)` |
| `LabelPivot` và `LabelPlate` | `(1180,200,150)` |
| `LampPivot` | `(950,200,180)` |
| `LampLight` | `(980,200,200)` |

Bảng relative của cả bảy child vẫn giữ nguyên. Root không đổi Location và Scale, chỉ đổi Yaw. `DisplayFrame.WorldYaw` trở thành `90°`, `LabelPivot.WorldYaw` thành `0°`.

Cột B trong R0 cũng có root Yaw 0, nhưng root X của B là 1600 thay vì 1000. Không chép cả cột B làm kết quả A; hãy dùng offset root khác nhau để tự kiểm tra.

### 9.5. R4a: đặt nhãn bằng world rồi đọc relative được cập nhật

Từ baseline mới:

```text
Set World Location
  Target = LabelPivot
  New Location = (960,400,170)
  Sweep = false
```

`DisplayFrame` vẫn ở `(1000,300,120)`, Yaw `180°`. Delta world cần đạt là:

```text
(960,400,170) - (1000,300,120) = (-40,100,50)
```

Đổi delta về hệ trục parent bằng phép quay nghịch đảo `-180°`:

```text
LabelPivot.RelativeLocation sau R4a = (40,-100,50)
```

World location nhãn khớp đầu vào, còn Relative Location không còn `(0,-80,30)`. Setter world không tạo ra hai vị trí độc lập mâu thuẫn; nó cập nhật dữ liệu relative để đạt vị trí world tại thời điểm đó. Hành vi này được mô tả trong [Set World Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetWorldLocation).

Relative Rotation của nhãn vẫn `-90°` và Scale vẫn 1 vì ca chỉ đặt Location. Các nhánh khác không đổi.

Một phép đối chiếu độc lập: đưa World Transform của DisplayFrame và world đích `(960,400,170)` vào `Inverse Transform Location`. Kết quả cần khớp relative mới trong tolerance. Nếu không khớp, kiểm lại parent và cờ absolute trước khi nghi ngờ phép cộng trong bảng.

### 9.6. R4b: parent đổi sau lệnh world

Không reset sau R4a. Tiếp tục:

```text
Set Relative Location
  Target = DisplayFrame
  New Location = (100,0,160)
  Sweep = false
```

Nhãn giữ Relative Location mới `(40,-100,50)`. Parent khung tăng World Z từ 120 lên 160, nên nhãn tới `(960,400,210)`.

Set World Location đạt điểm đích tại thời điểm gọi, không khóa world mãi mãi. Cố định world về sau là yêu cầu khác; không bật absolute hay thêm Tick để che kết quả R4b.

### 9.7. R5: xoay nhánh đèn mà không xoay khung

Từ baseline mới:

```text
Set Relative Rotation
  Target = LampPivot
  New Rotation = Pitch 0°, Yaw 90°, Roll 0°
```

Origin của `LampPivot` không đổi: `(1000,150,180)`. World Yaw của nó đổi từ `90°` thành `180°`. Offset của `LampLight` là `(30,0,20)`, nên:

```text
LampLight.WorldLocation sau R5 = (970,150,200)
```

Khung, vật phẩm, nhãn, root, chân kệ và B không đổi. Offset X 30 cm làm nguồn sáng đi quanh pivot. Nếu offset bằng 0, xoay pivot không tạo cùng quỹ đạo; giữ đúng dữ kiện này.

## 10. Quy trình đọc sai lệch và chọn nơi sửa nhỏ nhất

Khi số quan sát khác bảng, đi theo đường sau trước khi sửa hàng loạt:

```mermaid
flowchart TD
    A["Chọn đúng instance và mã ca"] --> B["Kiểm root, parent và điều kiện baseline"]
    B --> C{"Cây và điều kiện có đúng?"}
    C -- "Không" --> D["Dừng ca, ghi nguyên nhân và phục hồi baseline"]
    C -- "Có" --> E["Đọc relative và world của cùng Component"]
    E --> F["Lần parent từ leaf lên root"]
    F --> G["Tính origin theo chuỗi mốc đã khóa"]
    G --> H{"Số khớp trong sai số cho phép?"}
    H -- "Không" --> I["Tìm target, space hoặc nguồn ghi đè"]
    I --> J["Sửa đúng một nguyên nhân và chạy lại ca độc lập"]
    J --> A
    H -- "Có" --> K["Đối chiếu sibling, nhánh khác và instance B"]
    K --> L["Lưu bằng chứng, phân biệt kỳ vọng với quan sát"]
```

### 10.1. Tách lỗi cây, lỗi dữ liệu và lỗi phép đo

- **Lỗi cây:** `LabelPivot` nằm trực tiếp dưới root thay vì dưới khung. Số relative có thể đúng bảng nhưng được đo từ parent sai.
- **Lỗi dữ liệu:** parent đúng, nhưng LabelPivot Y nhập `80` thay vì `-80`.
- **Lỗi phép đo:** đang in `ItemVisual` bằng getter của nhãn, hoặc trộn snapshot A của R2 với snapshot A của R4.
- **Lỗi giả định:** một mesh đang simulate physics, cờ absolute được bật, hoặc một Construction Script đang dựng lại vị trí.
- **Lỗi kết luận:** số transform đúng nhưng dùng nó để tuyên bố collision, chất lượng chiếu sáng hay gameplay đã đạt.

### 10.2. Tolerances và góc tương đương

Dùng ngưỡng fixture:

| Đại lượng | Sai số đối chiếu |
|---|---:|
| Mỗi thành phần Location | `0,1 cm` |
| Góc Yaw sau chuẩn hóa | `0,1°` |
| Mỗi thành phần Scale | `0,001` |

Đây là ngưỡng của bài, không phải thông số chính xác phổ quát cho mọi game. Các góc `180°` và `-180°` phải được so bằng chênh lệch góc ngắn nhất, không bằng chuỗi ký tự hoặc phép trừ chưa chuẩn hóa.

Nếu một bảng kết quả không đạt, giữ giá trị thực và mã ca. Không tăng tolerance lên vài chục centimet chỉ để một parent sai trở thành PASS.

### 10.3. Nonuniform scale, physics và absolute là nhánh chặn, không phải bài cộng tiếp

Bài cố tình đặt Scale khác 1 ở mesh leaf. Nếu đưa `DisplayFrame` thành child của `StandVisual`, scale `(2,1,1)` của StandVisual sẽ đi vào đường mốc. Nếu tiếp tục trộn rotation và nonuniform scale trong nhiều cấp, không được giả định cộng yaw và nhân scale từng ô là đủ mô tả mọi kết quả hình học hoặc shear.

Khi gặp cây như vậy:

1. Ghi toàn bộ world/relative Transform, parent và các cờ liên quan.
2. Tách thử nghiệm đó khỏi R0–R5.
3. Dùng transform thực từ engine để đối chiếu điểm và hình học.
4. Cân nhắc giữ mốc trung gian scale 1 và đưa việc đổi kích thước xuống leaf.
5. Chưa hiểu thì đánh dấu BLOCKED; không “chuẩn hóa” toàn bộ asset hay reset cây thật đang dùng.

Tương tự, không dùng R0–R5 để tuyên bố một child mô phỏng vật lý sẽ luôn giữ attachment giống mesh không physics. Không bật absolute để làm một snapshot khớp rồi bỏ quên thay đổi mô hình kế thừa.

API [USceneComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5) là nguồn tra các parent getter, relative getter và điều khiển absolute; trang được dẫn ở phiên bản 5.5, cần đối chiếu đúng engine khi dùng trong dự án khác.

## 11. Bộ bàn giao của sản phẩm nhỏ

Một người nhận bài cần hiểu cây mà không phải dò toàn bộ graph. Bàn giao bốn nhóm bằng chứng:

1. Ảnh cây tám Component với tên và indentation rõ.
2. Bảng mặc định relative và bảng world R0 đã đối chiếu.
3. Snapshot có tag cho R0–R5, thêm R4a/R4b tách biệt và B0 của từng phiên.
4. Bản ghi lưu/mở lại của map và Blueprint, kèm phần chưa kiểm tra.

Các mã nghiệm thu:

| Mã | Điều kiện | Bằng chứng cần có |
|---|---|---|
| BS-01 | Đúng tám Component, parent của từng nhánh khớp | Ảnh cây và tên parent từ snapshot |
| BS-02 | Mốc trung gian Scale 1, không socket/absolute/physics | Bảng preflight và thuộc tính liên quan |
| BS-03 | R0 khớp hai bảng relative/world, snapshot không làm thay đổi dữ liệu | R0-before, R0-after và B0 |
| BS-04 | R1 nâng đúng nhánh khung, đèn/root/B không đổi | Hàng trước/sau của khung, nhãn, đèn và B |
| BS-05 | R2 chỉ đổi vị trí nhãn và leaf của nhãn | Nhãn `(1000,420,150)`, vật phẩm giữ R0 |
| BS-06 | R3 đổi world theo root nhưng relative của child giữ nguyên | Bảng world R3 và relative trước/sau |
| BS-07 | R4a đổi relative để đạt vị trí world | Nhãn relative `(40,-100,50)` và world đích |
| BS-08 | R4b chứng minh parent vẫn ảnh hưởng sau world setter | Nhãn world `(960,400,210)` |
| BS-09 | R5 đổi riêng cụm đèn theo offset, không đổi khung | LampLight `(970,150,200)` và các đối chứng |
| BS-10 | Mẫu thiết kế còn đúng sau Stop và mở lại | Cây/class defaults/map instance được đọc lại |

Một trạng thái tổng quát có thể được ghi như sau. Đây là **mẫu bàn giao chưa thực thi**, các giá trị observed cố tình để rỗng:

```json
{
  "fixture": "BranchShelf",
  "map": "/Game/Labs/BranchShelf/L_BranchShelf",
  "blueprint": "/Game/Labs/BranchShelf/BP_BranchShelf",
  "executionStatus": "NOT RUN",
  "baseline": {
    "actorA": {"locationCm": [1000, 200, 0], "yawDeg": 90, "scale": [1, 1, 1]},
    "actorB": {"locationCm": [1600, 200, 0], "yawDeg": 0, "scale": [1, 1, 1]}
  },
  "checks": [
    {"id": "BS-01", "expectedComponentCount": 8, "expectedTreeSection": "5", "observed": null, "status": "NOT RUN"},
    {"id": "BS-02", "expectedIntermediateScale": [1, 1, 1], "expectedSocketAbsolutePhysics": false, "observed": null, "status": "NOT RUN"},
    {"id": "BS-03", "run": "R0", "expectedA_LabelWorldCm": [1000, 380, 150], "expectedB_LabelWorldCm": [1780, 200, 150], "expectedSnapshotMutation": false, "observed": null, "status": "NOT RUN"},
    {"id": "BS-04", "run": "R1", "expectedA_LabelWorldCm": [1000, 380, 190], "expectedA_LampWorldCm": [1000, 180, 200], "observed": null, "status": "NOT RUN"},
    {"id": "BS-05", "run": "R2", "expectedA_LabelWorldCm": [1000, 420, 150], "expectedA_ItemWorldCm": [980, 300, 130], "observed": null, "status": "NOT RUN"},
    {"id": "BS-06", "run": "R3", "expectedA_LabelWorldCm": [1180, 200, 150], "expectedChildRelativeUnchanged": true, "observed": null, "status": "NOT RUN"},
    {"id": "BS-07", "run": "R4a", "expectedA_LabelWorldCm": [960, 400, 170], "expectedA_LabelRelativeCm": [40, -100, 50], "observed": null, "status": "NOT RUN"},
    {"id": "BS-08", "run": "R4b", "expectedA_LabelWorldCm": [960, 400, 210], "expectedA_LabelRelativeCm": [40, -100, 50], "observed": null, "status": "NOT RUN"},
    {"id": "BS-09", "run": "R5", "expectedA_LampWorldCm": [970, 150, 200], "expectedA_LabelWorldCm": [1000, 380, 150], "observed": null, "status": "NOT RUN"},
    {"id": "BS-10", "expectedSavedBaselineRestoredOnReopen": true, "expectedSimulationChangesKept": false, "observed": null, "status": "NOT RUN"}
  ],
  "handoffStatus": "NOT RUN",
  "stopReason": null,
  "runtimePhysicsValidated": false,
  "lightingQualityValidated": false,
  "packagedBuildValidated": false
}
```

Dùng PASS cho điều kiện đã có số thực khớp ngưỡng; FAIL cho sai lệch đã quan sát; BLOCKED cho điều kiện không thể thực hiện vì thiếu hoặc sai đầu vào; NOT RUN cho phần chưa thực hiện. Một ca bị chặn ở parent không đúng không được đổi thành PASS chỉ vì ảnh gần giống.

Chỉ chạy mutation sau khi cây/baseline và R0 đạt. Stop Play rồi mở lại class/map để kiểm BS-10; không điền expected vào observed hoặc dùng log runtime để bỏ qua lỗi lưu.

### 11.1. Cổng nghiệm thu theo giai đoạn

Bảng JSON là hợp đồng kỳ vọng, không phải kết quả chạy. Điền observed bằng số hoặc bằng chứng thực ở đúng stage; giữ cả hàng FAIL thay vì chỉ chép hàng đúng. Các tọa độ dưới đây dùng tolerance mục 10.2 và luôn đi kèm tên instance, Component, parent cùng mã phiên.

| Cổng | Given — điều kiện đầu vào | When — lượt độc lập hoặc chuỗi được phép | Then — bằng chứng đủ để đi tiếp |
|---|---|---|---|
| BS-G0 | Map và Blueprint đúng đường dẫn, cây đủ tám Component | Kiểm BS-01–02 trước Play | Parent từng nhánh đúng, mốc trung gian Scale 1 và các cơ chế ngoài baseline đã tắt; sai hoặc chưa xác minh thì BLOCKED, chưa mutation |
| BS-G1 | G0 đạt, A và B đúng bảng root | R0 chụp trước rồi sau không mutation | Cả tám hàng relative/world khớp bảng và hai snapshot không đổi; B.LabelPivot world là (1780,200,150), không phải số của A |
| BS-G2 | Mỗi lượt trở về baseline đã đạt G1 | Chạy riêng R1 và R2, không nối trạng thái | R1 đưa A.LabelPivot tới (1000,380,190) nhưng đèn giữ R0; R2 đưa nhãn tới (1000,420,150), ItemVisual giữ (980,300,130); B không đổi ở cả hai phiên |
| BS-G3 | Baseline A Yaw 90°, child relative đúng bảng | R3 đổi riêng root Yaw thành 0° | Nhãn A tới (1180,200,150), khung tới (1100,200,120), bảy child giữ relative; không chép world của B vì root X khác |
| BS-G4 | Baseline mới, nhãn vẫn gắn DisplayFrame | Chỉ R4a → R4b chạy liên tiếp trong cùng phiên | R4a nhận world (960,400,170) và relative (40,-100,50); R4b giữ relative đó nhưng world thành (960,400,210); có reset xen giữa thì chưa kiểm đúng yêu cầu |
| BS-G5 | Baseline mới, LampLight có offset (30,0,20) | R5 đổi riêng LampPivot Relative Yaw | Đèn tới (970,150,200), nhãn giữ (1000,380,150), các nhánh ngoài cụm đèn và B giữ mốc; không dùng chất lượng chiếu sáng làm thước đo |
| BS-G6 | Có dữ liệu G1–G5 theo đúng phiên và trạng thái lưu trước thử | Stop rồi mở lại map/Blueprint, không Keep Simulation Changes | BS-10 xác nhận cây, class defaults và map instance còn đúng baseline; ghi riêng phần chưa kiểm như physics, lighting quality, packaged build |

**Cổng dừng:** Nếu preflight hoặc setter không đáp ứng điều kiện, giữ BLOCKED cùng nguyên nhân; nếu đã quan sát số sai, giữ FAIL cùng snapshot, sửa đúng một nguyên nhân rồi chạy lại từ baseline. Mục chưa thực hiện vẫn là NOT RUN. Chỉ chốt handoff PASS khi BS-01–10 đều có bằng chứng đạt và các giới hạn chưa kiểm vẫn được ghi rõ; không suy ra PASS từ việc JSON hợp lệ hay ảnh gần giống.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm | Điều cần kiểm tra | Hệ quả nếu bỏ qua | Cách sửa và điểm đối chiếu |
|---|---|---|---|
| Nhãn có relative đúng bảng nhưng world sai | `Get Attach Parent` của nhãn | Đang tính từ sai mốc và có thể bù sai thêm một offset | Phục hồi cây `DisplayFrame → LabelPivot`; nhập lại baseline rồi đối chiếu R0 |
| Sửa chân kệ làm cả khoảng cách đèn thay đổi | Đèn hoặc khung bị đặt dưới mesh có Scale khác 1 | Kích thước hình học bị dùng như thước đo mốc | Tách các mốc về `SceneRoot`, giữ scale leaf ở mesh; kiểm lại parent và world |
| Kéo nhãn làm vật phẩm đi theo | Đang chọn khung hoặc nhãn là parent của vật phẩm | Vi phạm yêu cầu chỉnh độc lập | Xác nhận Target và indentation; R2 phải giữ ItemVisual ở R0 |
| Chỉ nhìn Location của Actor để nói nhãn đúng | Getter đo root thay vì leaf | Bỏ qua hai cấp offset và rotation | Lấy cùng LabelPivot cho hai getter; lưu tên parent trong hàng dữ liệu |
| World và relative trùng nên cho rằng chúng luôn giống nhau | Baseline root/parent đang identity | Một ví dụ đặc biệt bị biến thành quy tắc | Dùng root A Yaw 90 và khung Yaw 90 rồi đọc hai giá trị khác nhau |
| Set World Location xong nhãn lại đi khi parent đi | Đang kỳ vọng ràng buộc world vĩnh viễn | Có thể thêm Tick ghi đè không cần thiết | Đối chiếu R4a/R4b; xác định yêu cầu bất biến trước khi chọn cơ chế mới |
| World Y của R2 tăng dù đầu vào relative Y giảm | Parent World Yaw 180 | Quy nhầm sai số hệ trục cho setter | Quay delta `(0,-40,0)` qua parent; dự đoán world delta `(0,40,0)` |
| Hàng R3 lệch thêm 600 cm | Đã chép world của B sang A | Bỏ quên root Location khác nhau | Tính lại từ root A; so offset tương đương nhưng không dùng cùng world |
| Dữ liệu vừa đúng lại trở về vị trí cũ | Construction Script, Tick, animation hoặc graph khác đang ghi | Snapshot không còn phản ánh một nguồn thay đổi | Ngắt nguồn ghi không thuộc fixture trên bản thử; xác nhận một mutation mỗi ca |
| Chọn một Scene Component nhưng sửa nhầm mốc | Tìm theo class và lấy kết quả đầu | Có nhiều Component cùng kiểu nên danh tính bị mất | Dùng reference có tên từ Components; in tên Target trước khi đổi |
| Ca sau chỉ đúng khi chạy nối tiếp ca trước | Không reset baseline hoặc đã giữ simulation changes | Kết quả phụ thuộc lịch sử không ghi nhận | Chạy phiên mới từng ca; chỉ R4 có hai bước nối tiếp được chỉ rõ |
| Mesh đứng đúng nhưng chiếu sáng khác ảnh mẫu | Exposure, môi trường và thông số light | Trộn chất lượng hiển thị với vị trí transform | Nghiệm thu vị trí bằng số; đánh giá ánh sáng bằng một bài thử riêng |
| Một nhánh không đi theo parent dù tree đúng | Cờ absolute hoặc physics khác baseline | Mô hình relative thông thường không còn áp dụng | Ghi cờ/trạng thái, dừng R0–R5 và phục hồi điều kiện trên bản thử |
| Chỉ sai hướng nhưng vị trí đúng | Relative Rotation hoặc tên pin Yaw bị nhập nhầm | Một origin đúng che mất mốc hướng sai | Đọc cả parent/world yaw và chuẩn hóa góc; sửa đúng field |
| Vẽ cây gọn hơn bằng cách xóa mốc trung gian | Trách nhiệm của pivot bị nhập vào mesh hoặc sibling | Mất khả năng chỉnh độc lập và làm test cũ không còn ý nghĩa | Đánh giá lại từng yêu cầu chuyển động; đổi thiết kế có phiên bản, không xóa để giảm dòng |
| Blueprint preview khác phiên Play | Đang so hai world hoặc giá trị instance bị override | Dùng dữ liệu khác mốc để kết luận engine không ổn định | Ghi world/context, đối chiếu class defaults và instance override trước khi chạy lại |

Chụp cây và dữ liệu trước sửa; reset mọi thứ trước khi ghi nhận có thể làm mất bằng chứng nguyên nhân.

## 13. Bài thực hành

Các bài có dữ kiện riêng, không cộng dồn trạng thái R5 hay sửa đổi giữa bài. Tự giải trước khi mở đáp án.

### Bài 1: chọn cây theo phạm vi thay đổi

Một Actor quầy hướng dẫn có root `GuideRoot`. Có `BodyMesh` chỉ để biểu diễn thân, một nhánh `CardFrame` phải nâng cả `CardMesh` và `CardTitle`, và một `BeaconPivot` điều khiển riêng vị trí đèn `BeaconLight`.

Yêu cầu:

- Di chuyển toàn bộ Actor thì mọi phần đi theo.
- Đổi kích thước `BodyMesh` không làm khoảng cách của card và đèn đổi.
- Nâng `CardFrame` thì card và title cùng nâng.
- Chỉnh riêng title không làm card đổi.

Vẽ cây và chỉ ra nơi nên đặt Scale khác 1 nếu chỉ muốn đổi kích thước thân. Nêu một cây sai có thể khiến phép nâng card kéo theo đèn.

### Bài 2: tính qua hai cấp yaw

Fixture mới chỉ có Scale 1, Pitch/Roll 0, không socket hoặc absolute:

```text
Root world: Location (400,-100,20), Yaw 90°
Arm relative to Root: Location (80,0,30), Yaw -90°
Sign relative to Arm: Location (25,10,40), Yaw 45°
```

Tính World Location và World Yaw của Arm và Sign. Sau đó nâng riêng Arm Relative Z từ 30 lên 50. Tính vị trí Sign mới và nêu giá trị relative nào của Sign thay đổi.

### Bài 3: đặt world không có nghĩa bỏ parent

Parent `P` có World Location `(300,100,50)`, World Yaw `90°`, Scale 1. Child `C` đang gắn trực tiếp vào P, không absolute, không physics.

Thực hiện `Set World Location(C, (250,180,70))`, không collision. Tính Relative Location mới của C. Sau đó P dịch World Location tới `(300,100,80)` mà giữ Yaw và Scale. C ở world nào? Nêu lý do không cần có một lệnh setter thứ hai trên C để nó đi theo.

### Bài 4: sửa báo cáo thiếu không gian

Báo cáo của một người thử ghi:

```text
Test: R2
Label = (0,-120,30)
Kết luận: Label phải nằm ở world Y=-120.
Ảnh: đèn không thay đổi.
```

Dựa trên BranchShelf A baseline của bài, viết lại phần kết luận chính xác. Bổ sung ít nhất bốn trường dữ liệu còn thiếu để báo cáo có thể bàn giao. Nêu vì sao ảnh đèn đứng yên chưa đủ chứng minh ItemVisual không đổi.

### Bài 5: chẩn đoán nhánh bị kéo giãn

Một bản thử có cây:

```text
Root
└─ BodyMesh, Scale (2,1,1)
   ├─ CardPivot, Relative Location (100,0,0)
   └─ LampPivot, Relative Location (-50,0,180)
```

Người làm muốn BodyMesh đổi bề rộng nhưng khoảng cách của CardPivot/LampPivot vẫn đo theo centimet không bị ảnh hưởng bởi scale thân. Bạn có được tuyên bố bảng số BranchShelf còn dùng nguyên vẹn không?

Đề xuất cây mới, một bước bảo toàn bằng chứng trước sửa và một phép thử so sánh. Không cần tính chuỗi có shear hoặc một kết quả renderer chưa quan sát.

### Bài 6: thiết kế một phép kiểm tra không có tác dụng phụ

Một snapshot function đang có đường gọi:

```text
Snapshot
  → Add Relative Location(LabelPivot, (0,0,1))
  → Get World Transform(LabelPivot)
  → Print String
```

Nó được gọi trước và sau mutation để “xem vị trí”. Giải thích điều sai, sửa thành mô tả graph chỉ đọc và nêu phép thử R0 để phát hiện lỗi tương tự. Sau đó nêu cách nhận diện đúng LabelPivot nếu có nhiều Scene Component trong cùng Actor.

## 14. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý Bài thực hành 1–6</summary>

**Bài 1.** Cây phù hợp là:

```text
GuideRoot
├─ BodyMesh
├─ CardFrame
│  ├─ CardMesh
│  └─ CardTitle
└─ BeaconPivot
   └─ BeaconLight
```

Scale đổi kích thước thân nằm ở `BodyMesh`, không ở GuideRoot hoặc một parent của cả card và đèn. CardTitle là sibling của CardMesh dưới CardFrame nên tự sửa title không kéo card. Nếu đặt BeaconPivot dưới CardFrame, phép nâng CardFrame sẽ kéo cả đèn, trái yêu cầu. Một cây như vậy không sai về khả năng tồn tại nhưng sai về hợp đồng sản phẩm.

**Bài 2.** Root Yaw 90 đổi offset Arm `(80,0,30)` thành `(0,80,30)`, nên Arm ở `(400,-20,50)`. World Yaw Arm là `90-90=0°`. Sign không bị quay thêm bởi Arm world Yaw 0, nên ở `(425,-10,90)`, World Yaw `45°`. Nâng Arm Relative Z thêm 20 làm Arm world Z 70 và Sign world Z 110; Sign tới `(425,-10,110)`. Relative Transform của Sign không đổi: nó vẫn `(25,10,40)`, Yaw 45. Thay đổi nằm ở parent.

**Bài 3.** Delta world từ P tới điểm đích là `(-50,80,20)`. Quay nghịch đảo 90° cho `(80,50,20)`, đó là Relative Location mới của C. Khi P tăng world Z 30, C tới `(250,180,100)`. Quan hệ relative giữ nguyên và transform world được suy từ parent nên không cần thêm một setter riêng để tạo chuyển động kế thừa ấy. Một lệnh SetWorldLocation trước đó không tạo khóa world.

**Bài 4.** Hàng `(0,-120,30)` là Relative Location của `A.LabelPivot` so với `A.DisplayFrame`. Với parent ở `(1000,300,120)`, Yaw 180 và scale 1, nhãn ở world `(1000,420,150)`. Báo cáo cần tối thiểu instance tag, parent, không gian/đơn vị, baseline/root Transform, stage trước/sau, mã phiên hoặc kết quả thực/expected. Đèn không đổi chỉ kiểm một nhánh đối chứng; ItemVisual có thể bị một lệnh khác sửa trong khi đèn vẫn đứng yên. Cần đọc chính ItemVisual trước/sau.

**Bài 5.** Không dùng nguyên bảng BranchShelf: parent và đường scale đã khác baseline. Giữ ảnh cây, Relative/World Transform và trạng thái trước khi sửa. Cây đề xuất là Root với BodyMesh, CardPivot và LampPivot cùng cấp; scale hình học chỉ ở BodyMesh. Sau khi thiết lập mốc có chủ ý, đổi riêng scale X của BodyMesh trong một ca và đọc world của hai pivot trước/sau. Chúng phải giữ khoảng cách theo thiết kế mới. Không sửa bằng offset bù ngược tùy scale, vì bù như vậy che cấu trúc không đúng yêu cầu.

**Bài 6.** Snapshot tự nâng nhãn 1 cm mỗi lần gọi. Hàng “trước” và “sau” không cùng mô hình đo, và gọi debug nhiều lần sẽ thay đổi sản phẩm. Bỏ mọi setter hoặc node Add; function chỉ xác nhận reference, lấy tên/parent, GetRelativeTransform, GetWorldTransform và in. R0 gọi hai snapshot liên tiếp không mutation; mọi số phải không đổi. Dùng reference được kéo từ Component tên LabelPivot và in tên/parent, không lấy phần tử đầu tiên theo class SceneComponent.

</details>

## 15. Câu hỏi tự kiểm tra

1. Tại sao một ActorComponent thuần không thích hợp làm mốc không gian cho bảng nhãn?
2. `LabelPlate.RelativeLocation=(0,0,0)` có chứng minh nó ở world origin không? Mốc cần nhìn tiếp là gì?
3. Trong R1, vì sao Relative Location của LabelPivot không đổi mà World Z của nó tăng?
4. Khác biệt chính giữa World/Local của gizmo và Relative/World của dữ liệu getter là gì?
5. Sau R4a, nếu muốn kiểm tra parent có còn ảnh hưởng hay không, vì sao phải làm R4b thay vì chỉ xem ảnh R4a?
6. Tại sao Scale khác 1 nên được giữ ở mesh leaf trong fixture này, dù đó không phải quy tắc bắt buộc cho mọi Blueprint?
7. Một Point Light quay 90° tại đúng origin của nó có đủ làm bằng chứng nguồn sáng đã di chuyển quanh pivot không?
8. Khi B thay đổi trong lúc chạy ca chỉ sửa A, cần kiểm phạm vi nào trước khi kết luận “Blueprint share transform”?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. ActorComponent thuần không có Transform riêng. Muốn đặt một mốc cần SceneComponent hoặc một lớp con có chức năng không gian; dữ liệu hành vi và mốc hình học giải quyết hai việc khác nhau.
2. Không. Giá trị 0 chỉ đặt nó tại origin của attachment parent theo điều kiện baseline. Cần đọc LabelPivot, rồi DisplayFrame và root/world của instance hoặc dùng world getter của chính LabelPlate.
3. LabelPivot đi theo DisplayFrame. Parent tăng world Z 40 trong khi offset nhãn so với parent vẫn 30; giữ relative là điều cho phép quan hệ bố trí bên trong được bảo toàn.
4. Gizmo quyết định hướng thao tác trực quan. Getter quyết định ý nghĩa bộ dữ liệu trả về. Đổi công cụ không tự đổi parent hoặc làm mọi ô dữ liệu trở thành world.
5. R4a chỉ chứng minh vị trí tại một thời điểm. R4b thay parent và đọc lại relative/world, qua đó phân biệt “được đặt ở world hiện tại” với “bị khóa world cho tương lai”.
6. Vì bài muốn tách kích thước hình học khỏi thước đo của các mốc và giữ phép tính số đơn giản. Một thiết kế khác có thể chủ ý dùng scale kế thừa, nhưng phải kiểm chứng mô hình đó riêng.
7. Không. Point Light không phải chùm Spotlight có hướng cần đo trong bài. Để quan sát quỹ đạo vị trí, LampLight có offset 30 cm khỏi LampPivot; xoay pivot làm world location đổi theo offset đó.
8. Kiểm lệnh có chạy trên B không, reference Target có trỏ nhầm B không, đang sửa class defaults hay instance, và có nguồn ghi chung hoặc construction logic khác không. Cùng Blueprint/mesh không tự chứng minh hai instance có chung transform runtime.

</details>

## 16. Checklist nghiệm thu

- [ ] Tôi đọc đúng tên Actor instance, Component và attachment parent trước khi nhập số hoặc gọi setter.
- [ ] Cây có tám Component và parent đúng; đèn không nằm dưới DisplayFrame, nhãn không làm parent của ItemVisual.
- [ ] Mọi mốc trung gian giữ Scale 1, không socket hoặc cờ absolute; physics/collision không chen vào phép đo baseline.
- [ ] Tôi phân biệt được vị trí root của Actor với vị trí world của ItemVisual và LabelPivot.
- [ ] Tôi đọc relative và world từ cùng Component, không dùng hai Target khác nhau trong một hàng đối chiếu.
- [ ] Snapshot không có node thay đổi trạng thái; R0-before và R0-after cho số không đổi.
- [ ] R1 nâng đúng nhánh khung; R2 chỉnh nhãn mà vật phẩm, đèn và B giữ nguyên.
- [ ] R3 giữ bảng relative nhưng đổi world đúng theo root; tôi không chép nhầm tọa độ của B sang A.
- [ ] R4a cho relative mới `(40,-100,50)` và R4b cho world mới `(960,400,210)`.
- [ ] R5 dùng offset nguồn sáng 30 cm để chứng minh vị trí, không lấy cảm giác chiếu sáng làm thước đo transform.
- [ ] Mọi ca độc lập có phiên/tag riêng; chỉ R4a→R4b là chuỗi hai bước được giữ cùng trạng thái.
- [ ] Tôi so góc sau chuẩn hóa và dùng tolerance đã chốt, không nới ngưỡng để che cây sai.
- [ ] Map và Blueprint được lưu/mở lại; không vô tình giữ kết quả runtime bằng Keep Simulation Changes.
- [ ] Hồ sơ tách expected khỏi observed và ghi PASS/FAIL/BLOCKED/NOT RUN đúng bằng chứng.
- [ ] Tôi chưa dùng kết quả này để tuyên bố physics, collision, ánh sáng gameplay hoặc bản đóng gói đã được kiểm thử.

Dùng lại cây từ yêu cầu bất biến và phạm vi lớp/instance. Giữ mốc có nghĩa; mở rộng socket, physics hoặc nonuniform scale bằng một phép thử riêng.

## Tài liệu tham khảo

Các trang khái niệm được dẫn ở UE 5.6; SceneComponent API ở UE 5.5. Blueprint API hiện hành được kiểm tra hiển thị UE 5.9. Đối chiếu pin và menu với engine đang dùng. Các getter và node đổi mốc đã có liên kết tại phần tương ứng; dưới đây là nguồn nền tảng và setter bổ sung.

- [Components, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): phân biệt ActorComponent, SceneComponent, cây attachment và root của Actor.
- [USceneComponent, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5): tra relative/world transform, attachment parent và cờ absolute; đối chiếu phiên bản API trước khi dùng.
- [Construction Script, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/construction-script-in-unreal-engine?application_version=5.6): nhận diện một nguồn có thể dựng lại cấu hình, tránh để nó ghi đè phép thử runtime.
- [Set Relative Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeLocation): tra Target và ý nghĩa vị trí so với attachment parent; kiểm Sweep theo điều kiện fixture.
- [Set Relative Rotation](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeRotation): tra rotation so với parent và giới hạn sweep rotation của node.
- [Set Actor Location And Rotation](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetActorLocationAndRotation): đặt world transform của Actor/root trước từng lượt và kiểm kết quả đầu vào.
- [Set Actor Rotation](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetActorRotation): đổi riêng world rotation của Actor cho phép đối chiếu R3.
