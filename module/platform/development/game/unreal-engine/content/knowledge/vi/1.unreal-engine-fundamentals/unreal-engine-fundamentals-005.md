# Tọa độ, đơn vị đo và phép biến đổi trong không gian ba chiều

> **Trọng tâm bài học:** Đọc một tọa độ cùng đơn vị, hệ quy chiếu và đối tượng làm mốc trước khi dùng nó để đặt Actor hoặc Component. **Nguyên tắc cốt lõi:** Biến đổi điểm phải xét scale, rotation và translation theo đúng thứ tự; biến đổi hướng không được cộng vị trí, và phép đổi ngược chỉ có ý nghĩa khi dữ liệu không bị mất thông tin.

## Mục tiêu học tập

- Đọc đúng trục X, Y, Z và chuyển kích thước thiết kế sang centimet.
- Phân biệt vị trí, độ dời, hướng và ba thành phần của Transform.
- Chuyển một điểm giữa không gian local và world bằng Blueprint hoặc C++.
- Dựng một cụm trưng bày có điểm đánh dấu đi theo đúng vị trí khi cả cụm dịch chuyển, xoay hoặc đổi tỉ lệ.
- Kiểm chứng kết quả bằng sai số world, phép đi-về và ca scale suy biến; chỉ rõ giới hạn của từng phép kiểm tra.

## 1. Đọc một con số trong không gian

Một bảng tên đặt đúng trên bàn khi bàn chưa xoay có thể trôi sang bên cạnh sau khi xoay cả cụm. Một mô hình trông hợp lý trong phần mềm dựng hình có thể quá nhỏ khi đưa vào màn chơi. Hai lỗi này thường bắt đầu từ cùng một thiếu sót: dữ liệu có số nhưng thiếu **đơn vị**, **hệ quy chiếu** hoặc **đối tượng làm mốc**.

Trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++, kiến thức này là nền tảng để đặt Actor, bố trí Component, dựng màn chơi, gắn hiệu ứng và tổ chức các điểm tương tác. Bài học tập trung vào vị trí, hướng và kích thước; chưa triển khai hệ thống di chuyển nhân vật, vật lý hay hoạt ảnh.

Các con số và tên Blueprint bên dưới là ví dụ học tập do bài này xây dựng. Dùng một level thử riêng; không cần tải asset ngoài.

## 2. Trục tọa độ và đơn vị đo

### 2.1. Quy ước trục của Unreal Engine

Unreal Engine dùng hệ tọa độ tay trái, Z hướng lên. Quy ước thông dụng là +X hướng trước, +Y hướng phải và +Z hướng lên; màu trục tương ứng là đỏ, xanh lá và xanh dương. Gốc của một không gian có tọa độ (0, 0, 0). [Tài liệu Coordinate System and Spaces của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine).

“Trước” ở đây là một hướng theo hệ trục, không phải hướng camera đang nhìn. Một mesh được dựng quay mặt theo trục khác vẫn có thể hiển thị nghiêng so với hướng trước của Actor.

Giả sử level thử lấy một góc sàn làm gốc:

| Điểm world | Cách đọc trong level thử |
| --- | --- |
| (0, 0, 0) | Tại gốc đã chọn |
| (300, 0, 0) | Cách gốc 300 đơn vị theo +X |
| (300, -200, 50) | Theo +X 300, theo -Y 200, theo +Z 50 |
| (-100, 0, 0) | Theo -X 100 |

Tọa độ âm không phải lỗi. Nó cho biết điểm nằm ở phía âm của trục đang xét. Camera quay không làm đổi tọa độ world của các điểm này.

### 2.2. Quy ước centimet và độ

Khoảng cách trong Unreal mặc định dùng centimet; góc dùng độ. Cần phân biệt đơn vị hiển thị trong Editor với quy ước số của API và dữ liệu dự án, không coi việc đổi nhãn đơn vị là thao tác đổi kích thước toàn bộ asset. [Tài liệu Units of Measurement của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine).

Với quy ước centimet của bài:

| Kích thước thiết kế | Giá trị dùng cho khoảng cách |
| --- | ---: |
| 5 cm | 5 |
| 1 m | 100 |
| 1,8 m | 180 |
| 2,5 m | 250 |
| 10 m | 1000 |

Ví dụ cửa cao 2,1 m tương ứng 210 cm. Không nhập 2,1 vào vị trí Z rồi kỳ vọng đó là 2,1 m.

Đặt tên dữ liệu để tránh đoán đơn vị:

```text
StandHeightCm = 100
MarkerOffsetLocalCm = (200, 0, 100)
MoveSpeedCmPerSec = 120
TurnSpeedDegPerSec = 45
```

Nếu tự tính độ dời từ tốc độ, đơn vị phải khớp:

```text
Độ dời (cm) = Tốc độ (cm/s) × Thời gian (s)
120 cm/s × 0,5 s = 60 cm
```

Đây là phép tính của logic mẫu, không phải khẳng định mọi thuộc tính tốc độ trong mọi hệ thống Unreal đều nhận cùng một đơn vị. Đọc đơn vị của thuộc tính cụ thể trước khi nối dữ liệu.

## 3. Vị trí, độ dời, hướng và Transform

### 3.1. Cùng ba số nhưng không cùng ý nghĩa

Một Vector có thể được dùng để biểu diễn nhiều loại dữ liệu. Ý nghĩa do ngữ cảnh quyết định:

| Dữ liệu | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Vị trí | PointWorldCm = (500, 300, 100) | Một điểm trong world |
| Độ dời | DeltaWorldCm = (20, 0, 0) | Dịch thêm 20 cm theo world X |
| Hướng đơn vị | DirectionWorld = (0, 1, 0) | Hướng +Y, độ dài bằng 1 |
| Tỉ lệ | Scale = (2, 1, 1) | Nhân đôi theo một trục, không có đơn vị chiều dài |

Hai điểm có thể trừ cho nhau để tạo độ dời:

```text
A = (100, 50, 0) cm
B = (400, 450, 0) cm

B - A = (300, 400, 0) cm
Khoảng cách A đến B = sqrt(300² + 400²) = 500 cm
Hướng từ A đến B = (0,6; 0,8; 0)
```

Không dùng trực tiếp một vị trí world làm hướng. Điểm (400, 450, 0) không mang nghĩa “đi về phía B” nếu người đi không xuất phát từ gốc.

### 3.2. Ba phần của Transform

Transform mô tả phép biến đổi gồm:

- **Translation/Location:** đặt gốc của đối tượng ở đâu.
- **Rotation:** định hướng các trục của đối tượng.
- **Scale:** nhân tỉ lệ theo các trục.

Identity Transform có tịnh tiến bằng 0, không xoay và Scale bằng (1, 1, 1). Scale bằng (0, 0, 0) không phải identity. Kiểu FTransform cung cấp các phép biến đổi và phép nghịch đảo dùng trong các ví dụ của bài. [API TTransform của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/TTransform).

Với một điểm local p, có thể hiểu phép biến đổi chuẩn theo thứ tự:

```text
Điểm local
  -> nhân Scale theo từng trục
  -> áp dụng Rotation
  -> cộng Translation
  -> điểm ở không gian đích

pWorld = R(S ⊙ pLocal) + T
```

Ký hiệu ⊙ là nhân từng thành phần, không phải tích vô hướng. Ví dụ (2, 3, 1) ⊙ (10, 20, 5) = (20, 60, 5). Tài liệu API hình học của Epic mô tả cùng dạng QST: xoay điểm đã scale rồi cộng translation. [API TTransformSRT3::TransformPosition](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GeometryCore/TTransformSRT3/TransformPosition?lang=en-US).

Thứ tự quan trọng: xoay một điểm quanh gốc rồi dịch ra xa không cho cùng kết quả với dịch điểm ra xa rồi xoay quanh gốc.

### 3.3. Chọn phép đổi theo ý nghĩa dữ liệu

Sơ đồ sau là luồng suy luận cho một transform local-to-world đã xác định đúng mốc, không phải sơ đồ chân execution của Blueprint. Nhánh hướng áp dụng cho hướng đơn vị cần giữ độ dài, còn nhánh điểm dùng đầy đủ transform.

```mermaid
flowchart TD
    A["Ghi đơn vị và không gian đầu vào"] --> B["Xác định transform của mốc thực tế"]
    B --> C{"Dữ liệu là điểm hay hướng?"}
    C -->|Điểm| D["Nhân scale theo trục local"]
    D --> E["Áp dụng rotation"]
    E --> F["Cộng translation"]
    F --> G["Nhận vị trí world"]
    G --> H{"Scale cho phép đổi ngược?"}
    H -->|Có| I["Inverse Transform Location về local"]
    I --> J["Đối chiếu local gốc và vị trí Component world"]
    H -->|Không| K["Báo dữ liệu suy biến, không kết luận round-trip"]
    C -->|Hướng đơn vị| L["Đổi hướng bằng rotation, bỏ translation và scale"]
    L --> M["Đối chiếu hướng và độ dài"]
```

Phép đi-về phát hiện được nhiều lỗi nối dữ liệu, nhưng không chứng minh rằng mốc đã đúng: dùng cùng một transform sai ở cả hai chiều vẫn có thể khôi phục điểm ban đầu. Vì vậy sản phẩm mẫu còn so sánh với world location thật của Marker.

## 4. World, local và relative không phải ba bộ số tùy ý

### 4.1. Chọn mốc trước khi chọn số

- **World space:** dùng mốc của level.
- **Local space của đối tượng:** dùng gốc và trục riêng của đối tượng.
- **Relative transform của một Component:** mô tả quan hệ với Component cha đang gắn vào.

SceneComponent mang transform; các Component gắn vào nó có thể có transform tương đối với cha. Transform của Actor gắn với RootComponent. [Tài liệu Actors của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine).

“Relative” phải trả lời được câu hỏi **tương đối với ai**. Không mặc định relative location của mọi Component đều tương đối với Actor nếu giữa chúng còn một Component cha khác.

Xét cây đơn giản:

```text
BP_ExhibitStand
└── StandRoot             SceneComponent, Root
    ├── StandMesh         StaticMeshComponent
    └── Marker            SceneComponent hoặc ArrowComponent
```

Marker là con trực tiếp của StandRoot. Vì vậy offset của Marker được hiểu trong không gian của StandRoot. Nếu chuyển Marker vào dưới StandMesh, transform của StandMesh cũng tham gia quan hệ cha-con.

### 4.2. Tính một ví dụ bằng tay

Cho StandRoot có world transform:

```text
Location = (500, 300, 0) cm
Rotation = Pitch 0°, Yaw 90°, Roll 0°
Scale = (1, 1, 1)

Marker relative location = (200, 0, 100) cm
```

Trong trường hợp chỉ quay Yaw +90°, local +X quay sang world +Y. Khi đó:

```text
Sau scale:      (200, 0, 100)
Sau xoay:       (0, 200, 100)
Sau tịnh tiến:  (500, 500, 100)
```

Marker world location phải xấp xỉ (500, 500, 100) cm. Con số xấp xỉ cho phép sai số số thực nhỏ, không phải cho phép một sai lệch nhìn thấy rõ.

Đổi StandRoot Scale thành (2, 2, 2):

```text
Sau scale:      (400, 0, 200)
Sau xoay:       (0, 400, 200)
Sau tịnh tiến:  (500, 700, 200)
```

Offset relative vẫn là (200, 0, 100), nhưng khoảng cách world tăng gấp đôi. Đây là hệ quả mong đợi của việc scale cả cụm.

### 4.3. Gizmo và dữ liệu lưu là hai câu hỏi khác nhau

Chọn chế độ World hoặc Local cho gizmo quyết định hướng thao tác trong viewport. Nó không có nghĩa mọi field relative của Component đều tự biến thành field world.

Details cho phép xem/chỉnh Location, Rotation và Scale; transform tương đối và tuyệt đối cần được phân biệt khi đối tượng có cha. Nhãn và cách bố trí điều khiển có thể khác giữa phiên bản Editor. [Tài liệu Transform Category của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/transform-category?application_version=4.27).

Trước khi ghi một tọa độ, kiểm tra đối tượng đang chọn, Component cha và loại transform mà field hoặc node nhận. Không suy từ màu của gizmo rằng số trong một biến đã có cùng hệ quy chiếu.

## 5. Chuyển điểm và chuyển hướng

### 5.1. Chuyển một điểm local sang world

Trong Blueprint, dùng **Transform Location** với transform local-to-world của đối tượng làm mốc. Trong C++, thao tác tương ứng là TransformPosition trên FTransform. Node này biến đổi một vị trí, nên bao gồm ảnh hưởng của translation. [API TransformLocation của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UKismetMathLibrary/TransformLocation).

```text
StandToWorld = Get Actor Transform của BP_ExhibitStand
MarkerWorldCm = Transform Location(StandToWorld, MarkerOffsetLocalCm)
```

Transform không tự biết “đây là local-to-world”. Ý nghĩa phụ thuộc transform đưa vào: Get Actor Transform của cụm trong ví dụ là phép đổi từ local của Actor sang world. Nếu đưa một transform tương đối với cha, kết quả chỉ đi đến không gian của cha đó.

### 5.2. Chuyển một điểm world về local

Dùng **Inverse Transform Location** với cùng transform làm mốc để đưa điểm world trở lại local. Không chỉ lấy điểm world trừ Location của Actor nếu Actor có Rotation hoặc Scale. [API InverseTransformLocation của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UKismetMathLibrary/InverseTransformLocation).

Với ví dụ vừa tính:

```text
MarkerWorldCm = (500, 500, 100)
StandToWorld = transform có Location (500, 300, 0), Yaw 90°, Scale 1

Inverse Transform Location(StandToWorld, MarkerWorldCm)
  ≈ (200, 0, 100)
```

Nếu chỉ trừ Location, ta nhận (0, 200, 100). Đó mới là độ dời theo trục world, chưa phải tọa độ theo trục của cụm đã xoay.

Một kiểm tra hữu ích là đi-về:

```text
local -> world -> local
Sai số = độ dài(ĐiểmLocalKhôiPhục - ĐiểmLocalBanĐầu)
```

Chọn ngưỡng 0,01 cm cho ví dụ nhỏ này. Không dùng ngưỡng đó như một tiêu chuẩn chung cho mọi dự án hoặc mọi quy mô thế giới.

### 5.3. Chuyển hướng không giống chuyển điểm

Một hướng không có vị trí gốc để cộng translation. Blueprint **Transform Direction** đổi hướng theo transform và giữ nguyên độ dài; không dùng Transform Location thay cho nó. [Tài liệu Transform Direction của Epic](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Math/Transform/TransformDirection).

```text
Hướng trước local = (1, 0, 0)
Cụm có Yaw 90°

Hướng trước world = (0, 1, 0)
```

Trong C++ có thể dùng TransformVectorNoScale cho trường hợp chỉ cần đổi hướng bằng rotation. Khi dữ liệu là một độ dời cần chịu scale của cụm, TransformVector là lựa chọn khác. Đặt tên hàm và biến theo mục đích thay vì coi mọi Vector đều có thể biến đổi bằng cùng một cách. [API TransformVectorNoScale của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/Math/TTransform/TransformVectorNoScale?application_version=5.5).

Ví dụ thiết kế hai yêu cầu khác nhau:

- “Đặt bảng tên cách gốc cụm 200 cm local, để scale cả cụm làm khoảng cách tăng theo”: biến đổi **điểm** bằng transform đầy đủ.
- “Lấy hướng trước của cụm để vẽ một đoạn chỉ dẫn dài đúng 200 cm world”: đổi **hướng**, chuẩn hóa nếu cần rồi nhân 200; không để scale của cụm làm đoạn chỉ dẫn dài gấp đôi.

## 6. Rotation và Scale cần đọc đúng ngữ nghĩa

### 6.1. Pitch, Yaw, Roll

FRotator dùng độ; thứ tự tham số constructor là Pitch, Yaw, Roll. Yaw quay quanh trục hướng lên, Pitch quanh trục hướng phải và Roll quanh trục hướng trước. Quy ước dấu của Rotator không đồng nhất cho mọi trục với quaternion axis-angle, vì vậy không tự áp một quy tắc dấu nhớ từ thư viện khác. [API TRotator của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TRotator?application_version=5.8).

```cpp
// Pitch = 0, Yaw = 90, Roll = 0.
const FRotator FacingRight(0.0, 90.0, 0.0);
```

Đừng đọc đoạn trên như bộ XYZ vị trí. Khi trao đổi dữ liệu với hệ thống khác, ghi rõ từng tên thành phần thay vì đưa ba số không nhãn.

Trong bài nền tảng, chỉ thay một góc mỗi lần để nhìn được trục quay. Khi cần điều khiển hướng phức tạp, không tự cộng từng góc rồi cho rằng mọi thứ tự quay đều tương đương.

### 6.2. Scale của Actor khác kích thước mesh

Scale là hệ số, không phải chiều rộng tính bằng centimet. Nếu mesh gốc rộng 100 cm, Scale X bằng 2 làm kích thước theo trục tương ứng tăng lên 200 cm. Nếu mesh gốc rộng 50 cm thì cùng Scale X chỉ cho 100 cm.

Khi một mesh nhập vào sai kích thước, kiểm tra kích thước gốc và cấu hình import trước. Không để mọi Actor trong level phải dùng một hệ số bù khó hiểu mà không ghi lại nguyên nhân.

Trong ví dụ, nếu chỉ muốn chiếc bàn trưng bày dài hơn mà không muốn đổi khoảng cách Marker, hãy đổi Scale của StandMesh thay vì scale StandRoot. Marker là nhánh ngang hàng với StandMesh, nên quyết định này tách việc chỉnh hình dáng bàn khỏi vị trí điểm đánh dấu.

### 6.3. Tránh scale bằng không trong bài toán đổi ngược

Scale bằng 0 làm mất thông tin trên một trục. Không thể suy ra duy nhất tọa độ local ban đầu của mọi điểm sau khi cả trục đó bị ép về 0. API có xử lý an toàn riêng cho phép nghịch đảo scale, nhưng không làm phép biến đổi suy biến trở thành khả nghịch về mặt toán học. [API TTransform, mục GetSafeScaleReciprocal](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/TTransform).

Bài thực hành chỉ dùng scale dương, khác 0 và đồng đều để người học tập trung vào hệ quy chiếu. Scale âm hoặc chuỗi cha-con vừa xoay vừa scale không đều cần được kiểm tra riêng, không suy rộng kết quả đơn giản của bài sang mọi cấu hình.

## 7. Ghép transform theo đúng thứ tự

Một điểm có thể đi qua nhiều mốc:

```text
Điểm trong local của Marker
    -> không gian StandRoot
    -> world
```

Với FTransform, phép A * B có nghĩa áp dụng A trước rồi B. Ví dụ dưới đây dùng scale bằng 1 để tránh đưa các trường hợp phức tạp vào ví dụ đầu tiên. [API TTransform::Multiply của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TTransform/Multiply?lang=en-US).

```cpp
const FTransform MarkerToStand(
    FRotator::ZeroRotator,
    FVector(200.0, 0.0, 100.0),
    FVector(1.0));

const FTransform StandToWorld(
    FRotator(0.0, 90.0, 0.0),
    FVector(500.0, 300.0, 0.0),
    FVector(1.0));

const FTransform MarkerToWorld = MarkerToStand * StandToWorld;
const FVector MarkerOriginWorld =
    MarkerToWorld.TransformPosition(FVector::ZeroVector);
```

Kết quả mong đợi là (500, 500, 100). Tên MarkerToStand và StandToWorld cho biết thứ tự ghép tốt hơn những tên T1 và T2.

Một cách kiểm tra dễ đọc là biến đổi điểm lần lượt:

```cpp
const FVector PInMarker(10.0, 0.0, 0.0);
const FVector PInStand = MarkerToStand.TransformPosition(PInMarker);
const FVector PInWorld = StandToWorld.TransformPosition(PInStand);
```

Với dữ kiện trên, PInStand là (210, 0, 100), PInWorld là (500, 510, 100). Không sao chép thứ tự nhân từ một thư viện toán khác nếu chưa xác nhận quy ước của thư viện đó.

## 8. Sản phẩm mẫu: Blueprint điểm đánh dấu của cụm trưng bày

### 8.1. Chuẩn bị cụm

Tạo Blueprint Actor BP_ExhibitStand trong một level thử. Tạo cây Component như mục 4:

1. StandRoot là SceneComponent gốc.
2. StandMesh là con của StandRoot; gán một mesh đơn giản để nhìn thấy cụm.
3. Marker là SceneComponent hoặc ArrowComponent, con trực tiếp của StandRoot.
4. Marker có Relative Location (200, 0, 100), Relative Rotation bằng 0 và Relative Scale bằng 1.
5. Actor không gắn vào một Actor khác; Location (500, 300, 0), Rotation chỉ Yaw 90°, Scale (1, 1, 1).
6. Không bật các chế độ absolute riêng trên Marker. Không bật mô phỏng vật lý cho cụm trong bài này.

Set Relative Location là thao tác đặt vị trí Component theo cha của nó, phù hợp với Marker trong cấu trúc trên. [API K2_SetRelativeLocation của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent/K2_SetRelativeLocation?application_version=5.5).

### 8.2. So sánh giá trị tự tính và giá trị Component

Thêm biến Vector MarkerOffsetLocalCm mặc định (200, 0, 100). Luồng BeginPlay dưới đây là nhánh đầu vào hợp lệ; đặt bước chặn scale không hợp lệ ở mục 8.5 trước nhánh này:

```text
Event BeginPlay
  -> Set Relative Location
       Target = Marker
       New Location = MarkerOffsetLocalCm

  -> Tính ExpectedWorldCm:
       Get Actor Transform
       + MarkerOffsetLocalCm
       -> Transform Location

  -> Tính ActualWorldCm:
       Marker -> Get World Location

  -> Tính ErrorCm:
       Vector Distance(ExpectedWorldCm, ActualWorldCm)

  -> Print String:
       ExpectedWorldCm, ActualWorldCm, ErrorCm

  -> Draw Debug Sphere:
       Center = ExpectedWorldCm
       Radius = 10
       Duration = 10 giây
```

Các dòng “Tính” là mô tả luồng dữ liệu: những node pure lấy dữ liệu cho Print String và Draw Debug Sphere; không phải tất cả đều có chân execution.

Mục tiêu là nhìn thấy sphere tại gốc Marker và ErrorCm không vượt 0,01 trong các ca dưới đây. Việc vẽ sphere chỉ là hiển thị kiểm chứng, không tự tạo gameplay tương tác.

### 8.3. Chạy các ca độc lập

Dừng Play, đổi thông số Actor rồi Play lại cho mỗi ca. Không cộng dồn thao tác giữa các hàng:

| Ca | Actor Location | Yaw | Actor Scale | Marker world mong đợi |
| --- | --- | ---: | --- | --- |
| A | (500, 300, 0) | 0° | (1, 1, 1) | (700, 300, 100) |
| B | (500, 300, 0) | 90° | (1, 1, 1) | (500, 500, 100) |
| C | (1000, 0, 50) | 90° | (1, 1, 1) | (1000, 200, 150) |
| D | (500, 300, 0) | 90° | (2, 2, 2) | (500, 700, 200) |

Ở ca B, nối thêm Inverse Transform Location:

```text
T = Get Actor Transform
Location = ActualWorldCm
Result -> LocalRecoveredCm
Vector Distance(LocalRecoveredCm, MarkerOffsetLocalCm) -> RoundTripErrorCm
```

LocalRecoveredCm cần gần (200, 0, 100). Nếu việc đổi ngược thất bại, kiểm tra có dùng cùng transform và cùng thời điểm lấy dữ liệu hay không.

### 8.4. Tại sao thiết kế như vậy?

- Giữ offset theo cụm giúp bố trí một lần rồi đặt lại cụm ở nhiều vị trí trong level.
- Tách StandMesh và Marker thành hai nhánh giúp quyết định rõ việc đổi hình dáng mesh có ảnh hưởng điểm đánh dấu hay không.
- So sánh bằng số tách lỗi hệ quy chiếu khỏi việc camera làm hai điểm trông như trùng nhau.

Tình huống dễ gây lỗi: Marker bị chuyển xuống làm con của StandMesh trong khi logic vẫn dùng Get Actor Transform. Lúc đó công thức đang bỏ qua transform trung gian của StandMesh. Hoặc đưa Marker về làm con trực tiếp của StandRoot như thiết kế ban đầu, hoặc đổi phép tính để dùng đúng transform của Component cha thực tế.

Sản phẩm của phần thực hành là một Blueprint đặt được ở nhiều vị trí, có cây Component rõ ràng và kết quả so sánh cho bốn ca. Không cần thêm Niagara, animation hay hệ thống tương tác để chứng minh kiến thức tọa độ.

### 8.5. Nhánh biên và tiêu chí bàn giao

Để có một sản phẩm thử nghiệm đầu-cuối, thêm bước kiểm tra scale ngay đầu BeginPlay, trước khi chạy luồng mục 8.2. Với phạm vi bài này, lấy Actor Scale, tách X/Y/Z; chỉ chấp nhận khi từng thành phần lớn hơn 0,0001 và chênh lệch tuyệt đối giữa X với Y, X với Z không quá 0,0001. Đây là chính sách dữ liệu của Blueprint mẫu, không phải giới hạn chung của Unreal.

- Nhánh hợp lệ: chạy luồng mục 8.2, rồi tính LocalRecoveredCm và RoundTripErrorCm với cùng transform lấy ở thời điểm kiểm tra.
- Nhánh không hợp lệ: Print String ghi tên Actor, scale và `REJECTED_INVALID_SCALE`, kết thúc luồng kiểm tra; không gọi phép đổi ngược và không in kết luận PASS.
- Không tự đổi scale thành 1 để giấu lỗi. Với scale âm hoặc không đều, ghi nhận là ngoài phạm vi sản phẩm mẫu, rồi dùng một bài kiểm thử riêng nếu dự án thực sự cần hỗ trợ.

Đầu ra bàn giao gồm Blueprint với cây Component ở mục 8.1, luồng tính ở mục 8.2, nhánh chặn trên và biên bản kết quả cho các ca độc lập. Mỗi bản ghi ca hợp lệ chứa tên ca, Actor Location/Yaw/Scale, MarkerOffsetLocalCm, ExpectedWorldCm, ActualWorldCm, ErrorCm và RoundTripErrorCm. Đây là đặc tả đầu ra cần thực hiện, không phải kết quả đã chạy sẵn.

| Given – When | Then: điều kiện nghiệm thu |
| --- | --- |
| Cây Component và offset đúng mục 8.1; chạy độc lập từng ca A–D | ActualWorldCm gần tọa độ mong đợi ở mục 8.3; ErrorCm và RoundTripErrorCm đều không quá 0,01 cm |
| Ca B chạy với camera nhìn từ hướng khác | Tọa độ world mong đợi không đổi; chỉ góc quan sát thay đổi |
| Chỉ scale StandMesh thành (2, 2, 2), còn Actor Scale 1 và Marker là nhánh ngang hàng | Marker giữ vị trí của ca B, vì transform của StandMesh không nằm trên đường cha-con của Marker |
| Actor Scale là (0, 1, 1) | Xuất thông báo từ chối kèm scale; không chạy round-trip và không công bố PASS |
| Marker bị gắn dưới StandMesh có Relative Location khác 0 | Kiểm tra phát hiện sai số nếu vẫn dùng công thức Actor cũ; sửa hierarchy hoặc dùng transform world của cha thực tế trước khi nghiệm thu lại |

Ba lựa chọn thiết kế ở mục 8.4 vì vậy không chỉ phục vụ cách trình bày: offset local cho phép tái sử dụng cụm, hai nhánh Component tách hai nhu cầu chỉnh kích thước, và sai số có đơn vị tạo tiêu chí kiểm chứng được. Nhánh từ chối bảo vệ ý nghĩa của phép đổi ngược thay vì cố tạo một đáp số cho dữ liệu đã suy biến.

## 9. Ví dụ C++ thuần tính toán để đối chiếu

Đoạn sau minh họa phép tính trong một file .cpp của dự án Unreal. Gọi DemoCoordinateLesson() một lần từ BeginPlay của Actor thử nếu muốn xem log. Đây không phải một class Actor hoàn chỉnh; không cần tạo lại Gameplay Framework chỉ để chạy phép tính.

```cpp
#include "CoreMinimal.h"
#include "Math/Transform.h"

static void DemoCoordinateLesson()
{
    const FVector MarkerLocalCm(200.0, 0.0, 100.0);
    const FTransform StandToWorld(
        FRotator(0.0, 90.0, 0.0),
        FVector(500.0, 300.0, 0.0),
        FVector(1.0));

    const FVector MarkerWorldCm =
        StandToWorld.TransformPosition(MarkerLocalCm);

    const FVector LocalRecoveredCm =
        StandToWorld.InverseTransformPosition(MarkerWorldCm);

    const FVector ForwardWorld =
        StandToWorld.TransformVectorNoScale(FVector::ForwardVector);

    const double RoundTripErrorCm =
        FVector::Dist(LocalRecoveredCm, MarkerLocalCm);

    UE_LOG(
        LogTemp, Display,
        TEXT("World=%s LocalRecovered=%s Forward=%s ErrorCm=%.6f"),
        *MarkerWorldCm.ToString(),
        *LocalRecoveredCm.ToString(),
        *ForwardWorld.ToString(),
        RoundTripErrorCm);

    ensureAlwaysMsgf(
        MarkerWorldCm.Equals(FVector(500.0, 500.0, 100.0), 0.01),
        TEXT("Unexpected world marker position"));

    ensureAlwaysMsgf(
        RoundTripErrorCm <= 0.01,
        TEXT("Round-trip error too large"));
}
```

Giá trị mong đợi:

```text
World ≈ (500, 500, 100)
LocalRecovered ≈ (200, 0, 100)
Forward ≈ (0, 1, 0)
ErrorCm ≈ 0
```

Các kiểm tra ensure trong ví dụ nhằm giúp phát hiện sai giả định khi phát triển; không thay thế việc xử lý dữ liệu không hợp lệ trong gameplay phát hành. Đoạn mã là mẫu học tập, cần biên dịch và chạy trong dự án/phiên bản Unreal thực tế của người học trước khi dùng lại.

Đổi scale thành (2, 2, 2), vị trí world của Marker phải đổi, nhưng ForwardWorld vẫn có độ dài 1 vì dùng phép đổi hướng không scale. So sánh hai kết quả này để thấy tại sao “điểm” và “hướng” không được dùng lẫn.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Bảng tên chỉ đúng khi cụm chưa xoay; cộng offset thẳng vào Location world | Phép cộng coi offset local là độ dời world, bỏ rotation; sau xoay bảng tên lệch khỏi bàn | Dùng Transform Location với transform local-to-world của mốc, rồi so với Get World Location của Marker |
| Sau xoay 90°, bảng tên vẫn đi theo world X thay vì theo cụm | Dùng dữ liệu world cho thao tác relative hoặc ngược lại; vị trí bị biến đổi sai không gian | Ghi hậu tố LocalCm/WorldCm và chọn đúng node đặt relative/world; với offset local, biến đổi trước nếu muốn đặt world |
| Điểm đổi ngược không về đúng offset khi chỉ trừ Location | Chưa loại rotation/scale; kết quả vẫn là độ dời theo trục world, không phải local | Dùng Inverse Transform Location với cùng mốc; ca B phải khôi phục gần (200, 0, 100) |
| Đổi Scale bàn làm bảng tên đi quá xa | Scale Actor/cha chung nhân cả offset Marker; sửa hình dáng mesh đã kéo theo vị trí nhãn | Chỉ scale StandMesh khi muốn giữ khoảng cách Marker; giữ Marker là nhánh ngang hàng với mesh |
| Actor quay đúng nhưng mesh nhìn sang bên | Hướng hình học mesh lệch trục Actor; tăng góc Actor để bù làm logic hướng của cả cụm sai theo | Đối chiếu trục mesh và relative rotation của StandMesh, điều chỉnh nhánh mesh thay vì bù vào mọi phép tính Actor |
| Tọa độ Marker khác số tự tính sau đổi hierarchy | Cha trung gian hoặc absolute flag làm giả định local-to-Actor không còn đúng; công thức bỏ sót một phép biến đổi | Kiểm tra đường cha-con và flag; dùng transform world của cha thực tế hoặc khôi phục hierarchy ban đầu |
| Hướng chỉ dẫn dài gấp đôi khi scale cụm thành 2 | Dùng phép biến đổi có scale cho hướng đơn vị; độ dài vô tình mang tỉ lệ của cụm | Dùng Transform Direction hoặc TransformVectorNoScale cho mục đích giữ độ dài, rồi nhân độ dài world mong muốn và kiểm tra lại |

Khi kiểm tra, thay một yếu tố mỗi lần. Nếu vừa đổi cha, scale, offset và góc quay, kết quả sai sẽ khó truy về một nguyên nhân.

Một log có ích nên ghi được bốn thông tin: tên đối tượng, tên không gian, đơn vị và giá trị. “Position=(200,0,100)” thiếu ngữ cảnh; “MarkerOffsetLocalCm=(200,0,100), Parent=StandRoot” dễ điều tra hơn.

## Bài thực hành

### Bài 1: Hai điểm trong world

A = (50, 100, 0) cm, B = (350, 500, 0) cm. Tính độ dời từ A đến B, khoảng cách và hướng đơn vị. Giải thích vì sao B không thể dùng trực tiếp làm hướng từ A.

### Bài 2: Offset đi theo cụm

Một cụm có Location (100, 200, 0), Yaw 90°, Scale (1, 1, 1). Điểm local là (100, 0, 50). Tính world location bằng ba bước. Sau đó tính lại khi Scale là (2, 2, 2).

### Bài 3: Phép đổi ngược với dữ liệu suy biến

Cho transform có Location (20, 30, 40) cm, Rotation bằng 0 và Scale (0, 1, 1). Hai điểm local P = (30, 40, 50) cm và Q = (80, 40, 50) cm. Tính world location của từng điểm, giải thích vì sao không thể khôi phục duy nhất thành phần local X, rồi mô tả đầu ra mà nhánh kiểm tra của Blueprint mẫu phải trả về. Không dùng một vector local “đoán lại” làm kết quả hợp lệ.

### Bài 4: Tìm transform bị bỏ sót

StandRoot có transform identity. StandMesh là con của StandRoot, có Relative Location (0, 50, 0), không xoay và Scale 1. Marker là con của StandMesh, có Relative Location (100, 0, 20). Người viết dùng Get Actor Transform để biến đổi thẳng offset của Marker.

Kết quả sai bao nhiêu theo từng trục? Nêu hai cách sửa cấu trúc hoặc phép tính mà không đổi vị trí mong muốn của Marker.

### Gợi ý tự đối chiếu

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1:** B - A = (300, 400, 0) cm; khoảng cách 500 cm; hướng (0,6; 0,8; 0). B là vị trí theo gốc world, chưa trừ vị trí xuất phát A.

**Bài 2:** Scale 1 cho điểm sau xoay (0, 100, 50), rồi world (100, 300, 50). Scale 2 cho (0, 200, 100) sau xoay, rồi world (100, 400, 100).

**Bài 3:** Cả P và Q đều cho world (20, 70, 90) cm: scale X bằng 0 xóa khác biệt giữa 30 và 80 trước khi cộng translation. Vì nhiều đầu vào khác nhau cho cùng đầu ra, local X không thể được suy ra duy nhất. Nhánh kiểm tra phải ghi scale (0, 1, 1), thông báo `REJECTED_INVALID_SCALE` và dừng kiểm tra đổi ngược; không kết luận PASS từ một giá trị do API trả về.

**Bài 4:** Marker world đúng là (100, 50, 20). Phép tính sai cho (100, 0, 20), lệch (0, -50, 0) so với kết quả đúng. Có thể dùng world transform của StandMesh để biến đổi offset của Marker. Hoặc đưa Marker thành con trực tiếp của StandRoot, đổi relative location thành (100, 50, 20) để giữ vị trí.

</details>

Trước khi rời bài, thử diễn giải bằng lời: “điểm nào, đo theo mốc nào, đơn vị gì, dùng phép đổi nào”. Nếu thiếu một trong bốn phần, chưa nên nối thêm logic gameplay vào dữ liệu đó.

## Câu hỏi tự kiểm tra

1. Vì sao Scale (0, 0, 0) không phải identity, dù ba thành phần đều bằng 0?
2. Chuyển gizmo từ World sang Local có tự đổi một biến MarkerOffsetLocalCm thành tọa độ world không? Vì sao?
3. Nếu tăng riêng translation của transform, kết quả đổi một điểm và kết quả đổi một hướng đơn vị khác nhau thế nào?
4. Vì sao tên “Relative Location” chưa đủ để quyết định dùng Get Actor Transform cho một Component?
5. Vì sao ngưỡng sai số 0,01 cm trong ví dụ không nên áp nguyên xi cho mọi quy mô dự án?
6. Một phép local → world → local trả đúng điểm gốc có đủ chứng minh rằng Marker đã đặt đúng trong level không? Cần thêm kiểm tra gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Identity giữ nguyên dữ liệu nên scale phải là (1, 1, 1), đồng thời rotation và translation phải là identity tương ứng. Scale 0 ép mọi điểm về gốc trước khi tịnh tiến, làm mất thông tin.
2. Không. Gizmo chọn hướng thao tác trong viewport; ý nghĩa không gian của biến do dữ liệu và cách dùng node quyết định. Muốn có điểm world phải áp dụng transform phù hợp, không chỉ đổi chế độ hiển thị.
3. Điểm world dịch theo translation vì là một vị trí. Hướng đơn vị không được cộng translation, nên chỉ thay translation sẽ không đổi kết quả đổi hướng.
4. Relative phải đi kèm tên Component cha. Get Actor Transform chỉ đủ cho offset đo trực tiếp theo mốc Actor/Root trong cấu hình đang xét; một cha trung gian có transform riêng sẽ làm phép tính bỏ sót quan hệ.
5. Ngưỡng phụ thuộc quy mô, sai số biểu diễn và yêu cầu sản phẩm. 0,01 cm là điều kiện thử của level nhỏ này; dự án khác cần chọn và ghi lại ngưỡng theo yêu cầu thay vì biến nó thành quy tắc toàn engine.
6. Chưa đủ: hai chiều có thể dùng cùng một mốc sai nên vẫn triệt tiêu nhau. Phải đối chiếu world location tính được với Get World Location của Marker, kiểm tra hierarchy và dùng ca có kết quả mong đợi độc lập.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đơn vị cm, độ và hệ quy chiếu trong tên hoặc mô tả dữ liệu đầu vào.
- [ ] Kiểm tra +X trước, +Y phải, +Z lên bằng một ca đơn giản, không suy hướng từ camera.
- [ ] Xác nhận Marker là con trực tiếp của StandRoot và không bật chế độ absolute ngoài thiết kế.
- [ ] Dùng phép đổi điểm cho MarkerOffsetLocalCm; không dùng một hướng thay thế vị trí.
- [ ] Dùng phép đổi hướng bỏ translation/scale khi yêu cầu đoạn chỉ dẫn có độ dài world cố định.
- [ ] Chạy độc lập bốn ca A–D và ghi ActualWorldCm cùng ExpectedWorldCm, không cộng dồn thông số giữa ca.
- [ ] Đối chiếu ErrorCm và RoundTripErrorCm với ngưỡng 0,01 cm của level thử; không chỉ nhìn sphere.
- [ ] Thử Actor Scale (0, 1, 1), xác nhận nhánh từ chối dừng trước phép đổi ngược và không công bố PASS.
- [ ] Thử scale riêng StandMesh, xác nhận Marker ngang hàng không bị kéo giãn khoảng cách.
- [ ] Lưu cấu hình hierarchy, phiên bản dự án thực tế và biên bản thử; phân biệt kết quả đã chạy với giá trị mong đợi trong bài.

## Tài liệu tham khảo

Các trang dưới đây dùng để đối chiếu khái niệm và API; chọn bộ tài liệu khớp phiên bản Unreal của dự án khi triển khai.

- [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine): hệ trục và các không gian tọa độ.
- [Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine): đơn vị đo và tùy chọn hiển thị.
- [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine): Actor, SceneComponent và quan hệ transform.
- [TRotator](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/TRotator?application_version=5.8): quy ước góc quay và thứ tự tham số.
- [TTransform](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/TTransform): các phép đổi vị trí, vector và phép đổi ngược.
- [TransformLocation](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UKismetMathLibrary/TransformLocation), [InverseTransformLocation](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UKismetMathLibrary/InverseTransformLocation): đổi điểm giữa hai không gian.
- [Transform Direction](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Math/Transform/TransformDirection): đổi hướng mà không đổi độ dài.
