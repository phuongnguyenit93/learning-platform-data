# Sử dụng gizmo, snap, grid và công cụ bố trí đối tượng trong Unity Editor

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trước khi lập trình tương tác, cần biết đặt đối tượng đúng vị trí, xoay đúng hướng và căn chỉnh nhất quán trong scene.

Sau bài học thuộc chương **Dự án và Editor** này, bạn có thể:

- Phân biệt **gizmo hiển thị trong Scene view**, **tay nắm (handle) của công cụ biến đổi**, **Scene Gizmo** định hướng góc nhìn và **lưới (grid)**.
- Dùng Move, Rotate, Scale, Rect/Transform Tool để bố trí GameObject; đọc và nhập các giá trị Transform trong Inspector.
- Chọn đúng **Global/Local** và **Pivot/Center** khi thao tác trên đối tượng đơn lẻ hoặc nhiều đối tượng.
- Dùng **increment snapping**, **grid snapping** và **vertex snapping** đúng tình huống, hiểu giới hạn của từng cách.
- Dựng một bố cục 3D có số đo rõ ràng, kiểm tra căn chỉnh bằng Inspector và tránh lỗi do hệ tọa độ, parent, pivot hoặc kích thước asset.

## 1. Bản đồ công cụ trong Unity Editor

Khi mở một scene trong Unity, ba cửa sổ quan trọng nhất cho việc bố trí là:

| Khu vực | Vai trò khi bố trí đối tượng |
| --- | --- |
| **Hierarchy** | Chọn GameObject, tạo quan hệ cha–con, nhân bản, nhóm và đổi tên đối tượng trong scene. |
| **Scene view** | Quan sát và thao tác trực tiếp với đối tượng bằng tay nắm, lưới và các biểu tượng hỗ trợ. |
| **Inspector** | Xem/nhập chính xác Position, Rotation, Scale cùng các component liên quan. |

Cửa sổ **Project** chứa những asset dùng để dựng scene: prefab, model, material, texture, audio và script. Kéo prefab từ Project vào Scene view hoặc Hierarchy sẽ tạo **instance** để bạn bố trí. Chỉnh Transform của instance thường thay đổi instance đó trong scene, không tự sửa mặc định của prefab asset.

### Phân biệt các yếu tố dễ bị gọi chung là “gizmo”

- **Transform handles**: các mũi tên, vòng xoay và khối điều khiển xuất hiện quanh đối tượng đang chọn khi dùng Move/Rotate/Scale. Chúng giúp thay đổi Transform.
- **Scene Gizmo**: khối/trục định hướng ở góc Scene view, giúp đổi hướng nhìn theo X, Y, Z và chuyển góc nhìn phối cảnh/trực giao tùy cấu hình. Thao tác này **đổi camera của Scene view**, không tự xoay GameObject.
- **Gizmos trong Scene view**: các biểu tượng, đường vẽ hỗ trợ như camera, ánh sáng, vùng collider hoặc gizmo do script vẽ bằng `OnDrawGizmos`. Nút **Gizmos** bật/tắt phần hiển thị hỗ trợ; nó không quyết định đối tượng có được render trong Game view hay không.
- **Grid**: các đường tham chiếu theo trục/mặt phẳng giúp quan sát khoảng cách và căn chỉnh. **Hiện lưới** và **thực sự bật chế độ hút vào lưới (snapping)** là hai hành vi khác nhau.

> Trong bài này, “gizmo của công cụ” chỉ tay nắm điều khiển biến đổi, còn “Scene Gizmo” là bộ điều hướng góc nhìn.

## 2. Các công cụ bố trí cơ bản

Các phím tắt dưới đây là phím mặc định thường gặp trong Unity Editor. Có thể kiểm tra hoặc thay đổi chúng trong **Shortcuts Manager**; tên và vị trí nút giao diện có thể hơi khác giữa các phiên bản Unity.

| Công cụ | Phím mặc định | Việc thực hiện | Cách dùng điển hình |
| --- | --- | --- | --- |
| **View/Hand** | `Q` | Điều hướng Scene view | Quan sát bố cục từ nhiều góc, không chủ ý đổi Transform đối tượng. |
| **Move** | `W` | Tịnh tiến đối tượng theo một hoặc nhiều trục | Đặt tường, cửa, vật phẩm vào vị trí mong muốn. |
| **Rotate** | `E` | Xoay đối tượng quanh các trục | Quay hướng cửa, camera hoặc đèn. |
| **Scale** | `R` | Thay đổi tỷ lệ đối tượng | Điều chỉnh kích thước khối mẫu; cân nhắc giữ tỷ lệ mô hình thật. |
| **Rect** | `T` | Chỉnh vị trí/kích thước trong mặt phẳng hiển thị | Hữu ích cho UI với `RectTransform`, Sprite 2D. |
| **Transform** | `Y` | Điều chỉnh nhiều thuộc tính biến đổi trong một công cụ | Thao tác tổng hợp khi phù hợp với bố cục. |

### Move: chọn trục trước khi kéo

Với Move Tool, kéo **mũi tên trục** để chỉ di chuyển theo một trục; kéo **tay nắm mặt phẳng** để di chuyển trên hai trục tương ứng. Màu mặc định thường là **X đỏ**, **Y xanh lá**, **Z xanh dương**. Khi đặt vật trên mặt sàn 3D, hãy ưu tiên di chuyển trên mặt phẳng XZ rồi chỉnh Y theo độ cao vật.

Bạn cũng có thể nhập trực tiếp `Transform > Position` trong Inspector. Thao tác nhập số phù hợp khi cần đồng bộ nhiều vật tại khoảng cách chính xác, ví dụ hai cột đèn cách nhau 2 đơn vị.

### Rotate: xoay có chủ đích

Rotate Tool hiển thị các vòng xoay. Trong scene 3D có trục Y hướng lên, xoay quanh Y thường làm đối tượng đổi hướng trên mặt sàn. Với nhân vật hoặc vật thể đã nhập từ phần mềm 3D, cần quan sát **hướng trục của chính model** để biết góc xoay nào là đúng.

Giá trị Rotation trong Inspector được thể hiện theo góc Euler để dễ nhập; Unity lưu và xử lý phép quay nội bộ theo quaternion. Vì vậy, các góc hiển thị có thể được chuẩn hóa lại, và không phải mọi chuỗi xoay trên nhiều trục đều trực quan như cộng các góc độc lập.

### Scale: tỷ lệ không thay thế kích thước thiết kế

Scale Tool thay đổi `localScale`. Với Cube nguyên bản của Unity (kích thước mặc định 1 × 1 × 1 đơn vị), Scale `(4, 0.2, 6)` tạo ra một khối rộng 4, cao 0,2 và sâu 6 **nếu không có parent gây biến dạng tỷ lệ**. Tuy nhiên, một model nhập từ `.fbx` có thể đã mang kích thước mesh và hệ số chuyển đổi riêng; `localScale = (1,1,1)` không có nghĩa model luôn dài 1 đơn vị.

Scale không đồng nghĩa thay đổi độc lập từng kích thước theo thế giới khi parent có rotation/scale; các phép biến đổi lồng nhau có thể làm kết quả khác dự kiến. Với Rigidbody/Collider, đặc biệt khi tỷ lệ lệch nhau nhiều, cần kiểm tra collider và tương tác vật lý sau khi chỉnh scale.

### Rect Tool và đối tượng UI

Với một UI GameObject sử dụng `RectTransform`, cách căn chỉnh phụ thuộc **anchors, pivot, kích thước, offset và Canvas**. Rect Tool hỗ trợ kéo cạnh/góc trực quan; không nên dùng cách nghĩ “đặt tọa độ Position trên lưới 3D” để thay thế việc thiết lập anchor cho UI đáp ứng nhiều độ phân giải màn hình.

## 3. Global, Local, Pivot và Center

Đây là bốn chế độ có thể làm cùng một thao tác kéo tạo kết quả khác hẳn.

### Global và Local: tay nắm đang hướng theo trục nào?

- **Global**: tay nắm căn theo trục thế giới X/Y/Z. Kéo X của Move Tool sẽ di chuyển theo X thế giới, dù GameObject đang xoay.
- **Local**: tay nắm căn theo hướng trục của Transform được chọn. Ví dụ, một hành lang quay 45° quanh trục Y có trục Z local hướng dọc theo hành lang; kéo trục Z local sẽ di chuyển theo hướng hành lang.

Lưu ý: **hướng của tay nắm** không phải tên của field đang lưu. Trong Inspector, `Transform.position` của API là vị trí world, còn `Transform.localPosition` là vị trí so với parent; `Transform > Position` trong Inspector thông thường hiển thị vị trí local đối với GameObject có parent. Chuyển nút Global/Local không có nghĩa tự chuyển toàn bộ cách lưu dữ liệu Transform.

### Pivot và Center: tay nắm đặt ở đâu?

- **Pivot**: tay nắm đặt tại pivot của đối tượng đang chọn (hoặc vị trí gốc dùng khi chọn nhiều đối tượng theo cơ chế của Editor). Pivot phụ thuộc asset/model, không nhất thiết nằm ở giữa hình học.
- **Center**: tay nắm đặt tại tâm phần đối tượng được chọn theo cách Editor tính toán, tiện cho thao tác nhóm hoặc vật thể lệch pivot.

Đổi Pivot/Center **không sửa trực tiếp pivot trong mesh asset**. Với một GameObject rỗng dùng làm parent, bạn có thể thay đổi vị trí/hệ trục điều khiển cả nhóm bằng cách sắp xếp GameObject con tương đối với parent. Nếu muốn sửa pivot thực sự của mesh, thường cần chỉnh trong phần mềm tạo mô hình hoặc cách tổ chức hierarchy phù hợp.

**Ví dụ:** hai thùng hàng có pivot tại đáy và tại tâm. Cả hai đặt vị trí Y = 0 thì thùng có pivot ở tâm có thể chìm một nửa xuống sàn. Để căn đúng mặt sàn, cần biết **khoảng cách từ pivot đến đáy vật**; snap một mình không tự sửa sai lệch này.

### Parent và child: tại sao kéo một vật làm nhiều vật di chuyển?

Ví dụ:

```text
RoomRoot (Transform)
├── Wall_North (Transform, MeshRenderer, Collider)
├── Wall_East  (Transform, MeshRenderer, Collider)
└── Crate      (Transform, MeshRenderer, Collider)
```

Khi di chuyển `RoomRoot`, tất cả GameObject con cùng thay đổi vị trí world vì chúng thừa hưởng Transform của parent. Khi di chuyển riêng `Crate`, các tường không tự di chuyển. Nếu gán parent cho một đối tượng, hãy kiểm tra lựa chọn duy trì vị trí thế giới và các field local sau thao tác; đừng mặc định `localPosition` sẽ vẫn giữ nguyên.

## 4. Snap: hút đối tượng theo quy tắc căn chỉnh

**Snapping** giúp chọn vị trí/góc/tỷ lệ theo bước cố định hoặc điểm hình học. Nó giúp thiết kế chính xác hơn thao tác kéo tự do, nhưng không thay thế việc kiểm tra Transform và collider.

| Kiểu snap | Định nghĩa | Nên dùng khi | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Increment snapping** | Khi di chuyển/xoay/scale, giá trị đổi theo bước đã cấu hình | Đặt vật cách nhau 0,5 đơn vị; quay nhiều vật theo 15° | Bước hiện tại, trục đang kéo, giá trị gốc của đối tượng |
| **Grid snapping** | Căn vị trí đối tượng theo các đường/điểm của lưới Scene view | Xếp gạch, module tường, sàn theo ô | Trục/mặt phẳng lưới đang dùng, bước ô và trạng thái bật snap |
| **Vertex snapping** | Kéo một đỉnh mesh của đối tượng tới đỉnh mesh khác | Ghép các phần mesh có đỉnh tương ứng, ráp mô-đun | Chọn đúng đỉnh, mesh/pivot, sự sai khác hình học |

### 4.1. Increment snapping

Trên nhiều phiên bản Unity, **giữ `Ctrl` (Windows) hoặc `Command` (macOS) khi kéo handle** của công cụ biến đổi sẽ kích hoạt tăng theo bước, tùy công cụ và cách cấu hình. Giá trị bước thường được chỉnh trong phần **Grid and Snap** hoặc **Snap Settings** của Editor. Ví dụ:

- Move increment = **0,5** đơn vị.
- Rotate increment = **15°**.
- Scale increment = **0,1** (hệ số tỷ lệ, không phải số mét).

Nếu một vật đang ở X = 0,2, việc kéo theo bước 0,5 có thể khiến nó đi đến X = 0,7; **increment snapping không nhất thiết đưa vị trí về đúng các tọa độ bội số 0,5 của lưới gốc**. Muốn tất cả vật thẳng hàng tại X = 0, 0,5, 1,0…, hãy dùng grid snap có điểm gốc phù hợp hoặc nhập số rồi kiểm tra.

### 4.2. Grid snapping và điều khiển lưới

Unity cung cấp các chức năng hiển thị/chọn trục lưới và bật chế độ hút vào lưới trong khu vực Scene view, thường nằm trong **Grid and Snap overlay** (tên/vị trí nút có thể khác theo phiên bản). Với bố cục 3D:

1. Chọn đối tượng cần căn, rồi bật hiển thị lưới trên mặt phẳng phù hợp. Mặt sàn thường nằm trên **XZ** vì Y là chiều cao.
2. Cấu hình kích thước ô lưới theo quy ước của dự án, chẳng hạn 1 đơn vị.
3. Bật **Grid Snapping** hoặc dùng lệnh **Align to Grid/Push to Grid** khi cần đưa đối tượng vào các vị trí theo lưới.
4. Dùng Move Tool để bố trí; sau thao tác hãy đọc lại Position trong Inspector để xác nhận tọa độ thực.

Một số chức năng grid snap chỉ áp dụng theo hướng của công cụ Move và lưới được chọn; đừng giả định bật hiển thị lưới sẽ tự căn rotation, scale hoặc mọi tọa độ. Dự án 2D thường làm việc trên mặt phẳng XY và có thể dùng **Grid/Tilemap** riêng để đặt ô bản đồ; các cell Tilemap không mặc nhiên giống bước snapping của Transform trong Scene view.

### 4.3. Vertex snapping

Khi muốn ghép mép hai mô hình có các đỉnh phù hợp, dùng **vertex snapping**. Trong quy trình Unity Editor thường gặp, giữ **`V`** khi di chuyển đối tượng bằng Move Tool, chọn đỉnh nguồn trên mesh và kéo tới đỉnh đích. Chỉ thị/điểm bắt được phụ thuộc loại mesh, vị trí con trỏ và chế độ công cụ.

Vertex snapping hữu ích với những module như đoạn đường ống hoặc khung cửa được thiết kế có đỉnh khớp nhau. Nó **không bảo đảm** hai mặt lưới có bề dày, hướng pháp tuyến hay collider khớp chuẩn nếu model gốc không tương thích. Kiểm tra lại từ nhiều góc và trong Game view.

### 4.4. Nên chọn snap nào?

```text
Cần đặt tại tọa độ chính xác có quy tắc ô?
  ├─ Có, theo toàn cảnh/mặt phẳng → Grid snapping + kiểm tra Inspector
  └─ Không
      ├─ Cần dịch/xoay theo các bước cố định → Increment snapping
      ├─ Cần ghép hai đỉnh mesh → Vertex snapping
      └─ Cần chỉnh tự do, rồi nhập trị số cuối → Handle + Inspector
```

Khi một thao tác “hút không đúng ý”, hãy kiểm tra lại loại snap đang bật, kích thước bước, Local/Global, Pivot/Center, trạng thái parent và vị trí ban đầu. Không nên sửa bằng cách kéo liên tiếp nhiều lần mà không hiểu nguyên nhân.

## 5. Thực hành có số liệu: dựng góc phòng 3D

**Mục tiêu:** dùng Unity Editor dựng một góc phòng đơn giản gồm sàn, hai bức tường và hai thùng hàng; bố trí chính xác để có thể dùng tiếp khi thêm ánh sáng, vật lý, âm thanh và hành vi C#.

### Quy ước và dữ kiện

- Dùng hệ tọa độ thế giới **Y hướng lên**, mặt sàn nằm tại **Y = 0**.
- Quy ước **1 Unity unit = 1 mét** trong bài tập. Đây là quy ước thiết kế thường dùng, không phải phép đo mà Unity tự áp vào mọi model.
- Dùng **3D Cube nguyên bản** (mesh đơn vị, pivot ở tâm), không đặt dưới parent bị Scale/Rotate khác mặc định trong lúc điền số liệu.
- Đặt Move/Grid increment **1 đơn vị** để sắp theo ô nếu muốn; nhập số lẻ bằng Inspector cho các vị trí chính xác như `-0.1`, `0.5` và `2.9`.

Tạo scene mới `RoomLayoutDemo` và các GameObject Cube theo bảng:

| GameObject | Position (X, Y, Z) | Scale (X, Y, Z) | Ý nghĩa |
| --- | --- | --- | --- |
| `Floor` | `(0, -0.1, 0)` | `(6, 0.2, 6)` | Mặt trên của sàn ở Y = 0 |
| `Wall_North` | `(0, 1, 2.9)` | `(6, 2, 0.2)` | Tường cao 2 đơn vị ở cạnh Z dương |
| `Wall_East` | `(2.9, 1, 0)` | `(0.2, 2, 6)` | Tường cao 2 đơn vị ở cạnh X dương |
| `Crate_A` | `(1, 0.5, 1)` | `(1, 1, 1)` | Thùng nằm trên sàn |
| `Crate_B` | `(-1, 0.5, 1)` | `(1, 1, 1)` | Thùng thứ hai cách `Crate_A` 2 đơn vị theo X |

**Kiểm tra số học:** mặt trên Floor = `-0.1 + 0.2/2 = 0`; mặt đáy tường = `1 - 2/2 = 0`; mặt đáy thùng = `0.5 - 1/2 = 0`. Với Cube mặc định và các Transform gốc không bị ảnh hưởng bởi parent, cả tường và thùng đều tiếp xúc mặt sàn theo Y.

### Các bước thực hiện

1. **Tạo và lưu scene.** Trong Project tạo hoặc chọn thư mục scene phù hợp, lưu scene thành `RoomLayoutDemo.unity`. Tạo một Empty GameObject tên `RoomRoot` tại Position `(0,0,0)`, Rotation `(0,0,0)`, Scale `(1,1,1)`.
2. **Tạo sàn.** Tạo Cube, đổi tên `Floor`, đặt các giá trị Transform theo bảng trong Inspector. Chọn `W` và thử kéo trên mặt phẳng XZ; sau đó nhập lại giá trị chính xác. Nhấn `F` trong Scene view để đưa đối tượng đang chọn vào vùng quan sát nếu cần.
3. **Dựng tường.** Tạo hai Cube `Wall_North` và `Wall_East`; dùng `R` để điều chỉnh kích thước sơ bộ rồi nhập số chuẩn trong Inspector. Bật lưới XZ để quan sát đường mép, dùng Grid Snapping nếu thuận tiện.
4. **Đặt hai thùng.** Tạo `Crate_A` theo bảng; nhân bản nó bằng lệnh **Duplicate** (`Ctrl+D` thường là phím mặc định trên Windows), đổi tên `Crate_B`, nhập Position mới hoặc di chuyển theo bước để đến X = -1. Lưu scene.
5. **Tạo hierarchy.** Đưa Floor, hai tường và hai thùng thành con của `RoomRoot`, bảo đảm vị trí thế giới sau thao tác vẫn đúng. Nếu có sai lệch, khôi phục theo bảng và kiểm tra lại Transform của parent.
6. **Thử Global/Local và Pivot/Center.** Xoay tạm `Crate_B` quanh Y một góc 45°; bật Move Tool, chuyển Global sang Local và quan sát tay nắm đổi hướng. Thử Pivot/Center với hai thùng được chọn để thấy vị trí tay nắm khi chọn nhóm. Hoàn tác các thay đổi không muốn lưu.
7. **Quan sát Scene Gizmo và Gizmos.** Dùng Scene Gizmo đổi hướng quan sát từ trên xuống hoặc nhìn ngang; bật/tắt Gizmos và nhận biết phần nào là hỗ trợ biên tập, phần nào vẫn hiện trong Game view. Kiểm tra các vật từ nhiều góc.

Sơ đồ mặt bằng XZ (không theo tỷ lệ):

```text
                    +Z
                     ↑
         Wall_North (Z ≈ 2.9)
        ┌────────────────────┐
        │                    │
        │   Crate_B  Crate_A │   Wall_East
        │                    │   (X ≈ 2.9)
        │                    │
        └────────────────────┘ → +X
           Floor: 6 × 6
```

Đây là **góc phòng có hai tường**, chưa phải phòng kín. Hai tường gặp nhau tại góc; trong ví dụ, hình khối của chúng có thể chồng lên nhau tại đoạn giao nhau. Đó là kết quả có thể chấp nhận với bài thực hành bố cục cơ bản; nếu dựng level hoàn chỉnh, nên xử lý kết cấu/mesh/collider theo mục tiêu hình ảnh và vật lý.

### Tự kiểm tra kết quả

- Chọn từng Cube và đối chiếu Transform trong Inspector với bảng.
- Nhìn từ bên cạnh: thùng và tường không nổi khỏi hoặc xuyên xuống mặt sàn theo trục Y.
- Nhìn từ trên: hai thùng có X đối xứng qua 0, cùng Z = 1, cách nhau 2 đơn vị theo X.
- Đổi Global/Local làm tay nắm đổi hướng trên đối tượng đã xoay; việc đổi chế độ một mình không làm vật tự di chuyển.
- Bật/tắt Gizmos làm thay đổi phần hiển thị hỗ trợ trong Scene view, không trực tiếp xóa đối tượng.
- Di chuyển `RoomRoot` sẽ tác động đến toàn bộ các GameObject con; biến đổi từng thùng không đổi Transform của tường.

## 6. Đưa thao tác bố trí vào quy trình phát triển trò chơi

Các công cụ trên không chỉ phục vụ scene mẫu. Khi xây dựng level thật trong **GAME_UNITY**, chúng gắn với prefab, vật lý và trải nghiệm trên thiết bị đích.

### Bố trí prefab và các module level

Một nhóm đối tượng như cột đèn, khung cửa hoặc thùng có thể được lưu thành prefab để tái sử dụng. Snap theo lưới phát huy hiệu quả khi kích thước module được thiết kế thống nhất, ví dụ các đoạn sàn dài đúng 1 hoặc 2 đơn vị, pivot đặt ở vị trí có quy tắc và model không mang scale ngầm khó kiểm soát.

Với prefab instance, thay đổi Position/Rotation/Scale trên scene có thể trở thành **instance override**. Nếu chủ ý áp dụng thay đổi cho mọi instance, cần chỉnh prefab asset hoặc áp dụng override có chọn lọc; tránh vô tình đổi mẫu chung vì đang căn một cửa riêng.

### Vật lý, renderer và collider sau khi bố trí

Một đối tượng nhìn khớp trên Scene view chưa chắc collider cũng khớp. Hãy bật hiển thị collider nếu cần, kiểm tra `BoxCollider`, `MeshCollider`, `Rigidbody`, kích thước mesh và tiếp xúc giữa các vật. Với GameObject có Rigidbody động, đặt đối tượng chồng lấn collider từ trước khi chạy có thể gây phản ứng vật lý bất ngờ. Tránh lạm dụng non-uniform scale cho mô hình và collider phức tạp; thử Play Mode sau khi bố trí.

Scene view và Game view phục vụ hai mục đích khác nhau: Scene view có thể hiện lưới, gizmo và góc nhìn chỉnh sửa, còn Game view cho thấy những gì camera trò chơi render. Đừng kết luận một vật sẽ xuất hiện rõ trên màn hình điện thoại chỉ vì nó dễ nhìn trong Scene view; cần kiểm tra camera, ánh sáng, UI, tỷ lệ màn hình và hiệu năng trên thiết bị đích.

### Khi cần chính xác bằng mã C#

Transform có thể được nhập trong Inspector, nhưng cũng có thể được điều khiển bằng mã. Ví dụ, một `MonoBehaviour` có thể đặt vị trí world khi chạy:

```csharp
using UnityEngine;

public class PlaceOnGrid : MonoBehaviour
{
    [SerializeField, Min(0.01f)] private float cellSize = 1f;

    [ContextMenu("Snap World Position To Grid")]
    private void SnapWorldPositionToGrid()
    {
        if (cellSize <= 0f) return;

        Vector3 p = transform.position;
        transform.position = new Vector3(
            Mathf.Round(p.x / cellSize) * cellSize,
            Mathf.Round(p.y / cellSize) * cellSize,
            Mathf.Round(p.z / cellSize) * cellSize
        );
    }
}
```

Script minh họa thao tác **làm tròn tọa độ world** theo bước `cellSize` khi chọn lệnh trong menu ngữ cảnh của component. Nó **không tự tái hiện toàn bộ Grid Snapping của Editor** (ví dụ tùy chọn mặt phẳng lưới, điểm gốc, snap theo mesh hoặc chế độ Local). Vì làm tròn cả Y, hãy chỉ dùng khi chủ ý căn trên cả ba trục; muốn giữ cao độ vật đứng trên sàn thì chỉ làm tròn X và Z. Với Rigidbody động, cần thao tác vị trí phù hợp vòng đời vật lý thay vì liên tục ghi `transform.position` mỗi frame.

## 7. Lỗi thường gặp và cách xử lý

| Hiện tượng | Khả năng gây ra | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Kéo trục X nhưng đối tượng đi theo hướng chéo so với sàn | Đang để **Local**, trong khi đối tượng đã xoay | Đổi sang Global hoặc chọn trục local đúng mục đích. |
| Đã bật lưới nhưng vật vẫn không nằm trên đường lưới | Chỉ bật **hiển thị grid**, chưa bật snap; pivot đang lệch | Kiểm tra chế độ grid snapping, bước ô, điểm đặt pivot và Position thực. |
| Hai đoạn mesh vẫn hở sau vertex snap | Đỉnh được chọn không tương ứng; mesh/scale/pivot không tương thích | Kiểm tra đỉnh nguồn và đích, scale, hướng mặt và collider. |
| Object con nhảy vị trí sau khi đổi parent | Vị trí local bị hiểu khác hoặc parent có transform khác | So sánh Position world trước/sau; kiểm tra Rotation/Scale của parent. |
| Nhiều vật xoay quanh tâm ngoài ý muốn | Đang chọn **Center** thay vì Pivot, hoặc chọn nhiều đối tượng | Chọn đúng Pivot/Center và thử trên bản sao trước khi chỉnh hàng loạt. |
| Cube chạm mặt sàn không đúng dù Position Y = 0 | Pivot ở tâm, chiều cao vật không phải 0 | Tính Y của tâm từ cao độ mặt sàn và nửa chiều cao thực tế. |
| Scene đẹp trong Editor nhưng camera không thấy vật | Scene view không giống Game view | Kiểm tra Main Camera, vị trí/góc quay, clipping planes, culling mask và Game view. |
| Tọa độ thay đổi bất ngờ khi Play | Script, animation, physics hoặc parent đang điều khiển Transform | Kiểm tra component, runtime state và giá trị Transform trong Play Mode. |

## 8. Bài tập tự luyện

**Đề bài:** Từ scene `RoomLayoutDemo` ở mục 5, tạo một hàng ba thùng dọc theo trục X tại `Z = -1`, giữ đáy thùng trên mặt sàn. Mỗi thùng có Scale `(1, 1, 1)`, các tọa độ X lần lượt `-2`, `0`, `2`. Sau đó:

1. Nhân bản từ một thùng có sẵn, dùng Move Tool kết hợp bước snap 1 đơn vị hoặc nhập số trong Inspector.
2. Xoay riêng thùng giữa 30° quanh trục Y; quan sát khác nhau giữa Local và Global khi kéo tay nắm Move.
3. Bật/tắt Grid và Gizmos; ghi lại chức năng nào chỉ thay đổi cách quan sát, chức năng nào thực sự thay đổi Transform.
4. Nhóm ba thùng dưới GameObject `CrateRow` có Position `(0,0,0)`, Rotation `(0,0,0)`, Scale `(1,1,1)`; di chuyển `CrateRow` lên 1 đơn vị theo Y rồi hoàn tác.
5. Lưu scene, chuyển sang Game view, kiểm tra từ camera trò chơi. Nếu vật chưa nằm trong khung hình, điều chỉnh camera mà không đổi số liệu bố trí đã yêu cầu.

**Tự đối chiếu:**

- Vì Cube cao 1, pivot ở tâm và sàn có mặt trên Y = 0, vị trí mỗi thùng phải có **Y = 0,5** để đáy chạm sàn. Các Position mong đợi là `(-2, 0.5, -1)`, `(0, 0.5, -1)` và `(2, 0.5, -1)`.
- Xoay 30° quanh Y thay đổi hướng tay nắm trong Local, còn trong Global trục tay nắm vẫn theo thế giới. Xoay thùng ở tâm không tự đổi Position của hai thùng còn lại.
- Hiển thị grid/Gizmos là công cụ quan sát; Move/Rotate/Scale, nhập Inspector hoặc hành động snap mới có thể thay đổi Transform.
- Khi di chuyển `CrateRow` lên Y = 1, các thùng con có vị trí world Y tăng tương ứng; hoàn tác sẽ trả về trạng thái trước đó nếu không có thay đổi khác xen vào.
- Camera trong Game view có thể cần thay đổi góc nhìn để thấy cả ba thùng. Scene view không đại diện cho camera chơi game.

## 9. Ghi nhớ

Khi bố trí một đối tượng trong Unity Editor, hãy kiểm tra theo thứ tự: **đang chọn GameObject nào → đang dùng công cụ gì → Global hay Local → Pivot hay Center → bật kiểu snap nào và bước bao nhiêu → Transform trong Inspector đã đúng chưa**. Với prefab và hierarchy, hãy xác định thay đổi thuộc instance, prefab asset hay parent.

Gizmo giúp **nhìn và thao tác**; grid giúp **tham chiếu không gian**; snap giúp **căn theo quy tắc**; Inspector giúp **xác nhận bằng số**. Kết hợp bốn nhóm công cụ này giúp scene dễ bảo trì, prefab dễ tái sử dụng và việc tích hợp vật lý, camera, âm thanh và gameplay chính xác hơn.
