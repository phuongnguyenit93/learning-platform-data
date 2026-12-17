# Sử dụng Hierarchy, Scene, Game, Inspector, Project và Console

Trong quá trình phát triển trò chơi bằng Unity (`GAME_UNITY`), lập trình C# chỉ là một phần công việc. Bạn còn phải tạo và tổ chức GameObject, bố trí chúng trong Scene, cấu hình Component, quản lý tài nguyên và kiểm tra hành vi của trò chơi. Sáu cửa sổ **Hierarchy, Scene, Game, Inspector, Project và Console** là nơi diễn ra phần lớn những thao tác đó.

Bài học thuộc chương **Dự án và Editor**. Các ví dụ dùng Scene 3D nhỏ, nhưng nguyên tắc làm việc với sáu cửa sổ cũng áp dụng cho dự án 2D. Tên hoặc vị trí của một số nút có thể khác đôi chút giữa các phiên bản Unity Editor.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích chức năng của sáu cửa sổ và phân biệt các khái niệm dễ nhầm: **Asset**, **GameObject**, **Component**, **Scene** và **Prefab**.
- Sử dụng Hierarchy và Scene để tạo, chọn, sắp xếp, di chuyển, xoay và thay đổi kích thước đối tượng.
- Đọc và sửa thuộc tính GameObject hoặc Asset trong Inspector.
- Tổ chức thư mục và sử dụng Asset trong Project.
- Chạy trò chơi trong Game, hiểu sự khác nhau giữa **Edit Mode** và **Play Mode**.
- Đọc Log, Warning, Error trong Console và truy ngược lỗi tới mã nguồn.
- Thực hiện một luồng làm việc hoàn chỉnh từ tạo Scene, gắn script C# đến kiểm thử và lưu kết quả.

## 2. Bản đồ tư duy: mỗi cửa sổ trả lời câu hỏi gì?

| Cửa sổ | Câu hỏi chính | Bạn thường làm gì tại đây? |
| --- | --- | --- |
| **Hierarchy** | Scene đang có những GameObject nào? | Tạo, chọn, đổi tên, nhóm cha–con, bật/tắt GameObject. |
| **Scene** | Các đối tượng được bố trí trong không gian ra sao? | Quan sát môi trường dựng cảnh và chỉnh vị trí, góc xoay, tỉ lệ bằng công cụ trực quan. |
| **Game** | Người chơi nhìn thấy gì qua Camera khi trò chơi chạy? | Chạy thử, quan sát khung hình, tương tác và kiểm tra giao diện. |
| **Inspector** | Đối tượng đang chọn có những thuộc tính và Component nào? | Chỉnh Transform, cấu hình Camera, Material, script, tham chiếu, thêm Component. |
| **Project** | Dự án đang lưu những tài nguyên nào? | Tìm, tạo, phân loại, nhập và kéo thả Scene, script, Material, Sprite, Prefab, âm thanh… |
| **Console** | Editor hoặc trò chơi đang báo điều gì? | Xem thông báo, cảnh báo, lỗi biên dịch/lỗi chạy và vị trí phát sinh lỗi. |

Một cách hình dung mối quan hệ:

```mermaid
flowchart TD
    P["Project<br/>Lưu Asset: script, Material, Prefab, Scene..."]
    H["Hierarchy<br/>Các GameObject của Scene đang mở"]
    I["Inspector<br/>Xem và sửa mục đang chọn"]
    S["Scene<br/>Quan sát, bố trí và chỉnh đối tượng"]
    G["Game<br/>Xem kết quả được Camera dựng khi chạy"]
    C["Console<br/>Thông báo, cảnh báo, lỗi"]

    P -->|"Kéo Asset vào Scene"| H
    H -->|"Chọn GameObject"| I
    H <-->|"Chọn và thao tác"| S
    S -->|"Lưu bố trí trong Scene"| P
    H -->|"Chạy Play Mode"| G
    I -->|"Cấu hình Component"| H
    G -->|"Log và lỗi khi chạy"| C
```

Đừng đồng nhất **Asset** với **GameObject**. Chẳng hạn, tệp `Assets/Scripts/RotateObject.cs` là Asset trong **Project**; đối tượng `DemoCube` là GameObject trong **Hierarchy**. Khi gắn script vào DemoCube, Unity tạo một **Component** thuộc về GameObject đó; bạn chỉnh các trường của Component qua **Inspector**.

**Scene** là tài nguyên lưu bố trí và cấu hình GameObject của một màn chơi hoặc một phần trò chơi. **Prefab** là Asset dùng để lưu cấu hình một GameObject hoặc cả cây GameObject để có thể tái sử dụng, tạo nhiều instance và quản lý đồng bộ khi cần. Một Prefab có thể nằm trong Project, còn các instance của nó xuất hiện trong Hierarchy.

## 3. Chuẩn bị môi trường Editor

1. Mở một dự án Unity 3D bằng Unity Hub hoặc mở dự án Unity hiện có. Nếu dùng dự án 2D, bạn vẫn có thể học các cửa sổ theo cùng nguyên tắc; ví dụ thực hành bên dưới cần các đối tượng 3D.
2. Quan sát thanh tab của Editor. Trong bố cục phổ biến, Hierarchy nằm bên trái, Scene/Game ở giữa, Inspector bên phải, Project/Console ở phía dưới. **Đây chỉ là bố cục**, bạn có thể kéo tab để di chuyển hoặc ghép cửa sổ.
3. Nếu không thấy một cửa sổ, tìm nó trong menu **Window** (thường thuộc nhóm **General**). Dùng lựa chọn Layout/Default của phiên bản Editor để khôi phục bố cục nếu các tab bị xáo trộn.
4. Trước khi làm bài thực hành, tạo thư mục `Assets/Scenes` trong Project nếu chưa có. Lưu Scene đang mở bằng **File > Save As** hoặc **Ctrl+Shift+S** (Windows), đặt tên `EditorPanelsPractice` trong `Assets/Scenes`.

> **Lưu ý:** Lưu Scene là lưu bố trí GameObject và giá trị được lưu trong Scene. Mã C# phải được lưu riêng trong trình soạn thảo mã. Khi dừng Play Mode, các thay đổi trạng thái thử nghiệm thông thường không được tự động giữ lại.

## 4. Hierarchy — danh sách đối tượng trong Scene

Hierarchy thể hiện **cây GameObject** của Scene đang mở. Một dự án có thể chứa nhiều Scene Asset, nhưng Hierarchy chỉ hiển thị GameObject thuộc các Scene **đang được mở** trong Editor; Unity cũng hỗ trợ mở nhiều Scene cùng lúc để chỉnh sửa.

### 4.1. Các thao tác thường dùng

| Mục đích | Cách làm | Điều cần kiểm tra |
| --- | --- | --- |
| Chọn đối tượng | Bấm tên GameObject trong Hierarchy. | Inspector chuyển sang hiển thị Component của đối tượng đó; đối tượng thường được đánh dấu trong Scene. |
| Tạo đối tượng | Chọn **GameObject** trên thanh menu hoặc dùng menu ngữ cảnh trong Hierarchy, chẳng hạn **3D Object > Cube**. | GameObject mới xuất hiện trong Hierarchy. |
| Đổi tên | Chọn GameObject, dùng **F2** trên Windows hoặc menu đổi tên. | Tên có ý nghĩa như `Ground`, `MainCamera`, `DemoCube`. |
| Tạo quan hệ cha–con | Kéo một GameObject thả lên GameObject khác trong Hierarchy. | Đối tượng con thụt vào dưới đối tượng cha. |
| Thay thứ tự | Kéo đối tượng trong Hierarchy. | Với UI, thứ tự anh em có thể ảnh hưởng thứ tự vẽ; với đối tượng 3D thông thường, thứ tự Hierarchy không quyết định độ sâu hiển thị. |
| Bật/tắt | Chọn GameObject và thay đổi ô trạng thái Active ở phần đầu Inspector. | Đối tượng bị vô hiệu hóa và các Component/đối tượng con chịu ảnh hưởng theo cấu trúc. |
| Xóa | Chọn GameObject rồi nhấn **Delete**. | Đối tượng bị xóa khỏi Scene; Asset gốc trong Project thường vẫn còn. |

### 4.2. Hiểu cấu trúc cha–con

Ví dụ:

```text
EditorPanelsPractice
├── Main Camera
├── Directional Light
├── Ground
└── RobotRoot
    ├── Body
    └── Head
```

`RobotRoot` là GameObject cha của `Body` và `Head`. Trong Inspector, Transform của đối tượng con thường hiển thị **tọa độ local so với cha**. Khi dịch chuyển RobotRoot, Body và Head di chuyển cùng cha theo hệ biến đổi. Vì vậy:

- **Local Position** của con khác **World Position** nếu cha có vị trí hoặc phép biến đổi khác mặc định.
- Việc kéo thả để đổi cha có thể làm thay đổi các giá trị Transform local, dù vị trí nhìn thấy trong Scene có thể được giữ nguyên.
- Tắt GameObject cha thường khiến các con không hoạt động trong Scene; các trạng thái `activeSelf` và `activeInHierarchy` có thể khác nhau.

Đặt tên rõ ràng và nhóm có chủ đích sẽ giúp bạn dễ tìm lỗi, gắn script và tái sử dụng đối tượng.

## 5. Scene — không gian dựng cảnh

**Scene view** là góc nhìn dành cho người phát triển: bạn có thể bay quanh, phóng to và thao tác với đối tượng ngay cả khi không có Camera nào hướng vào chúng. Hình bạn thấy trong Scene view **không nhất thiết** là hình người chơi sẽ thấy trong Game view.

### 5.1. Công cụ biến đổi (Transform)

Khi chọn một GameObject trong Hierarchy hoặc Scene, các công cụ trên thanh công cụ giúp chỉnh:

| Phím tắt phổ biến | Công cụ | Công dụng |
| --- | --- | --- |
| **Q** | Hand/View | Di chuyển góc nhìn làm việc trong Scene. |
| **W** | Move | Di chuyển GameObject trên các trục X, Y, Z. |
| **E** | Rotate | Xoay GameObject. |
| **R** | Scale | Thay đổi tỉ lệ GameObject. |
| **T** | Rect | Chỉnh hình chữ nhật, thường dùng cho đối tượng UI/2D. |
| **F** | Frame Selected | Đưa góc nhìn Scene tập trung vào đối tượng đang chọn. |

Các phím tắt có thể được thay đổi trong cấu hình phím của Editor. Bạn cũng có thể kéo biểu tượng trục (gizmo) trực tiếp hoặc nhập số chính xác trong **Inspector > Transform**.

**Ví dụ:** chọn `DemoCube`, dùng Move kéo theo trục Y lên `0.5`, hoặc nhập `Position = (0, 0.5, 0)` trong Transform. Cách nhập số giúp tái lập kết quả chính xác hơn khi làm theo hướng dẫn.

### 5.2. Điều khiển góc nhìn và tránh nhầm Camera

- Dùng con lăn để phóng to/thu nhỏ; chọn GameObject rồi nhấn **F** để tìm lại vị trí của nó.
- Trong chế độ 3D, các thao tác điều hướng bằng chuột, **Alt + kéo chuột** hoặc **giữ chuột phải + phím di chuyển** thường hỗ trợ xoay/di chuyển góc nhìn, tùy cấu hình Editor.
- Nút **2D** trong Scene view chuyển cách quan sát phù hợp cho dự án 2D; đây không phải công tắc chuyển toàn bộ dự án thành trò chơi 2D.
- Các biểu tượng **Gizmos** có thể hiển thị Camera, Light, Collider và các chỉ dẫn biên tập. Chúng giúp dựng cảnh nhưng không mặc nhiên xuất hiện trong khung hình cuối cùng của người chơi.

Chỉ khi bạn chủ động sửa **Transform của Main Camera**, góc nhìn Camera dùng để kết xuất Game mới thay đổi. Việc xoay góc nhìn tự do trong Scene view không tự động xoay Main Camera.

## 6. Game — kết quả từ Camera trong lúc kiểm thử

**Game view** hiển thị hình ảnh mà hệ thống Camera kết xuất theo cấu hình trò chơi, gần với những gì người chơi nhìn thấy. Nơi này dùng để kiểm tra khung hình, giao diện, ánh sáng, chuyển động và tương tác.

### 6.1. Ba trạng thái kiểm thử cần phân biệt

| Trạng thái | Ý nghĩa | Bạn nên làm gì? |
| --- | --- | --- |
| **Edit Mode** (chưa Play) | Chỉnh sửa Scene, Asset và cấu hình để chuẩn bị chạy. | Tạo đối tượng, gắn Component, đặt giá trị và lưu Scene. |
| **Play** | Unity mô phỏng/chạy trò chơi bên trong Editor; các callback như `Start`, `Update` của script hoạt động. | Quan sát Game view, nhập điều khiển, đọc Console. |
| **Pause / Step** | Tạm dừng chạy hoặc tiến lần lượt các bước cập nhật theo điều khiển của Editor. | Quan sát trạng thái tại thời điểm cần tìm lỗi. |

Nút **Play**, **Pause**, **Step** nằm trên thanh điều khiển của Editor. Nhấn Play lần nữa để thoát chế độ chạy.

**Cảnh báo quan trọng về Play Mode:** nhiều thay đổi bạn thực hiện lên GameObject/Component trong lúc Play chỉ phục vụ thử nghiệm và sẽ được khôi phục về trạng thái trước Play khi thoát. Hãy chỉnh giá trị cần lưu ở Edit Mode, rồi lưu Scene hoặc Asset thích hợp. Cũng không nên dựa vào việc dừng Play để lưu dữ liệu runtime.

### 6.2. Game view không giống Scene view

| Scene view | Game view |
| --- | --- |
| Góc nhìn độc lập dành cho người làm game. | Hiển thị khung hình do Camera trong trò chơi kết xuất. |
| Cho phép chọn, bố trí, thao tác trực quan với GameObject. | Phù hợp để tương tác, kiểm thử và quan sát kết quả. |
| Có thể thấy Gizmos, lưới và đối tượng ngoài khung Camera. | Phụ thuộc Camera, lớp hiển thị, ánh sáng và cấu hình kết xuất. |
| Xoay/pan góc nhìn không làm đổi Main Camera. | Thay đổi khi Camera hoặc các đối tượng trong trò chơi thay đổi. |

Game view còn có lựa chọn **tỉ lệ khung hình/độ phân giải xem trước**; thử các tỉ lệ khác nhau giúp phát hiện UI bị cắt hoặc bố cục không phù hợp. Đó là kiểm thử trong Editor, chưa thay thế việc đo hiệu năng và thử trên thiết bị đích.

Nếu Scene có Cube nhưng Game view không thấy, hãy kiểm tra **Main Camera**: Camera có hoạt động không, có hướng tới Cube không, Cube có nằm trong khung nhìn và lớp được kết xuất không. Đây thường là vấn đề bố trí Camera, không phải Cube biến mất khỏi Project.

## 7. Inspector — thuộc tính và Component của mục đang chọn

Inspector thay đổi theo mục bạn chọn:

- Chọn **GameObject trong Hierarchy**: xem tên, trạng thái Active, Tag/Layer, Transform và các Component gắn với đối tượng.
- Chọn **script C# trong Project**: xem thông tin Asset và các tùy chọn phù hợp với kiểu Asset; không phải Inspector của một GameObject đang chạy.
- Chọn **Material trong Project**: chỉnh thuộc tính Material.
- Chọn **Prefab Asset hoặc instance**: xem và chỉnh các thuộc tính; instance có thể có những override so với Prefab Asset gốc.

### 7.1. Transform và Component

Mọi GameObject thông thường đều có Transform (đối tượng UI thường dùng RectTransform). Với GameObject 3D:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Position** | `(0, 0.5, 0)` | Vị trí, mặc định thể hiện theo hệ tọa độ của cha nếu là đối tượng con. |
| **Rotation** | `(0, 45, 0)` | Góc quay thể hiện trong Inspector, thường theo độ Euler. |
| **Scale** | `(1, 1, 1)` | Tỉ lệ trên từng trục. |

GameObject có thể có thêm **Mesh Filter**, **Mesh Renderer**, **Collider**, **Rigidbody**, **Camera**, **Audio Source**, script kế thừa `MonoBehaviour`... tùy chức năng. Nhấn **Add Component** trong Inspector để tìm và gắn Component phù hợp.

Không nhầm:

- **GameObject** là thực thể trong Scene.
- **Component** quy định dữ liệu hoặc hành vi của GameObject.
- **Asset** là dữ liệu/tệp được dự án quản lý trong Project; một Component có thể tham chiếu Asset, ví dụ Mesh Renderer dùng Material Asset.

Nút bật/tắt cạnh Component (đối với loại Component hỗ trợ) khác với ô **Active** của cả GameObject. Việc tắt một Component không đồng nghĩa xóa đối tượng.

### 7.2. Giá trị được Inspector hiển thị từ script

Ví dụ script có trường:

```csharp
[SerializeField] private float degreesPerSecond = 45f;
```

Khi script được gắn làm Component, Inspector thường hiển thị trường **Degrees Per Second** để bạn thay đổi mà không cần sửa mã. `[SerializeField]` yêu cầu Unity serialize trường `private` được hỗ trợ, giúp nó hiện trong Inspector; không phải mọi kiểu dữ liệu hoặc thuộc tính C# đều tự động được Unity serialize.

Nếu bạn đang chọn nhầm **Asset script** trong Project thay vì **GameObject đã gắn script** trong Hierarchy, sẽ không thấy trường cấu hình của instance như mong đợi.

Một số phiên bản Editor có biểu tượng **khóa Inspector** để giữ nguyên mục đang xem khi bạn chọn đối tượng khác. Nếu Inspector không đổi theo lựa chọn, hãy kiểm tra trạng thái khóa.

## 8. Project — nơi quản lý Asset của dự án

Project window cho biết các tài nguyên được Unity quản lý. Phần **Assets** thường chứa:

```text
Assets/
├── Scenes/
│   └── EditorPanelsPractice.unity
├── Scripts/
│   └── RotateObject.cs
├── Materials/
│   └── CubeMaterial.mat
└── Prefabs/
    └── ExamplePrefab.prefab
```

Cây này là **cấu trúc minh họa**, chỉ các tệp bạn thực sự tạo mới xuất hiện. Tùy dự án, Project cũng có khu vực **Packages** hoặc tài nguyên gói phụ thuộc. Không nên chỉnh trực tiếp các tệp nằm trong package bên ngoài phạm vi tài nguyên của dự án khi chưa hiểu cách gói đó được quản lý.

### 8.1. Thao tác thường dùng

1. **Tạo thư mục:** bấm chuột phải ở `Assets` trong Project, chọn mục tạo **Folder**; đặt tên có ý nghĩa (`Scenes`, `Scripts`, `Materials`...).
2. **Tạo Asset:** dùng menu **Assets > Create** hoặc menu ngữ cảnh trong Project để tạo Scene, Material, script hoặc Prefab; các mục cụ thể tùy phiên bản Unity và package cài đặt.
3. **Tìm Asset:** dùng ô Search trong Project; việc chọn Asset làm Inspector hiển thị thuộc tính của Asset đó.
4. **Sử dụng Asset:** kéo Material từ Project thả lên GameObject tương ứng, kéo script vào Inspector/GameObject, hoặc kéo Prefab vào Scene/Hierarchy để tạo instance.
5. **Đổi tên, di chuyển:** ưu tiên thao tác ngay trong Unity Editor để Unity cập nhật cơ sở dữ liệu Asset và tham chiếu một cách nhất quán.

Unity thường lưu một tệp `.meta` bên cạnh Asset để theo dõi nhận dạng tài nguyên (GUID) và thông tin nhập liệu. Khi dùng hệ thống quản lý phiên bản như Git, cần giữ các tệp `.meta` của Asset cùng với nội dung tài nguyên; làm mất/chuyển nhầm chúng có thể gây đứt tham chiếu.

### 8.2. So sánh Project và Hierarchy qua ví dụ

| Tình huống | Project | Hierarchy |
| --- | --- | --- |
| Có `RotateObject.cs` trong `Assets/Scripts` | Chứa tệp script. | Chưa có GameObject nào tự nhiên xuất hiện chỉ vì có script. |
| Tạo Cube trong Scene | Không mặc nhiên tạo Prefab Asset. | Có một GameObject Cube mới. |
| Gắn script vào Cube | Tệp script vẫn nằm trong `Assets/Scripts`. | Cube có Component script; Inspector cho chỉnh tốc độ. |
| Kéo Prefab vào Scene | Prefab Asset gốc vẫn tồn tại. | Thêm một instance của Prefab trong Scene. |
| Xóa một instance trong Hierarchy | Prefab Asset gốc không bị xóa theo. | Instance bị xóa khỏi Scene. |

## 9. Console — thông báo, cảnh báo và lỗi

**Console** là nơi Unity Editor thu thập thông tin từ quá trình biên dịch script, từ Editor và từ mã đang thực thi. Dùng Console kết hợp với **Game** và **Inspector** sẽ giúp khoanh vùng lỗi nhanh hơn.

| Mức thông báo | API thường dùng | Ví dụ và cách hiểu |
| --- | --- | --- |
| **Log** | `Debug.Log("Đã bắt đầu");` | Thông tin thông thường: GameObject hoặc hệ thống đã chạy tới vị trí cần kiểm tra. |
| **Warning** | `Debug.LogWarning("Tốc độ đang bằng 0");` | Dấu hiệu đáng chú ý nhưng không nhất thiết khiến trò chơi dừng. |
| **Error** | `Debug.LogError("Thiếu tham chiếu bắt buộc");` | Vấn đề cần xử lý; lỗi còn có thể đến từ biên dịch hoặc exception runtime. |

Các tính năng Console phổ biến:

- **Clear**: xóa thông báo đang hiển thị khỏi danh sách Console; không sửa lỗi trong mã nguồn.
- **Collapse**: gộp các thông báo có nội dung giống nhau để đỡ bị lặp.
- **Clear on Play / Error Pause** (tùy phiên bản): hỗ trợ xóa thông báo khi bắt đầu Play hoặc tạm dừng khi gặp lỗi.
- **Bộ lọc Log/Warning/Error**: kiểm soát loại thông báo đang thấy. Một loại bị ẩn không đồng nghĩa vấn đề đã được sửa.
- **Chọn thông báo**: xem chi tiết, stack trace và đường dẫn; **nhấp đúp** thường giúp mở đúng vị trí mã nguồn khi có thông tin nguồn phù hợp.

### 9.1. Thói quen đọc lỗi có hệ thống

Khi thấy Error:

1. Xem **dòng thông báo chính**: tên lỗi và đối tượng/thành phần liên quan.
2. Đọc **stack trace**, chú ý tệp `.cs` và số dòng của mã do bạn viết.
3. Chọn GameObject liên quan trong **Hierarchy**, kiểm tra Component, tham chiếu và trạng thái của nó tại **Inspector**.
4. Sửa nguyên nhân trong mã hoặc Scene, lưu tệp, đợi Unity biên dịch lại và chạy thử.
5. Xác nhận lỗi không còn tái xuất hiện; chỉ bấm Clear sẽ không giải quyết nguyên nhân.

Ví dụ, lỗi `NullReferenceException` thường liên quan đến việc dùng một tham chiếu chưa được gán hoặc không còn hợp lệ. Hãy kiểm tra trường tham chiếu trong Inspector và đường đi của mã, thay vì mặc định kết luận Unity Editor bị hỏng.

## 10. Thực hành: đi qua cả sáu cửa sổ với một Cube xoay

**Mục tiêu:** tạo Scene chứa mặt đất và một Cube, gắn script `RotateObject`, chỉnh tốc độ qua Inspector, quan sát chuyển động trong Game và tìm thông báo ở Console.

**Kết quả mong đợi:** Cube xuất hiện trong Game view và xoay quanh trục Y khi Play; Console ghi một Log lúc script bắt đầu; Scene đã được lưu để mở lại.

### Bước 1 — Tạo và lưu Scene (Project)

1. Mở Scene mới phù hợp dự án 3D (có thể dùng menu **File > New Scene** và chọn mẫu có Camera/Light nếu được hỏi).
2. Trong **Project**, tạo thư mục `Assets/Scenes` nếu thiếu, rồi lưu Scene với tên `EditorPanelsPractice` trong thư mục này.
3. Đảm bảo Scene có **Main Camera** và nguồn sáng phù hợp (ví dụ **Directional Light**); nếu mẫu Scene không có, tạo chúng qua menu **GameObject**.

Sau bước này, **Project** chứa `Assets/Scenes/EditorPanelsPractice.unity` và **Hierarchy** hiển thị các GameObject của Scene đang mở.

### Bước 2 — Tạo Ground và DemoCube (Hierarchy + Scene + Inspector)

1. Trong **Hierarchy**, tạo **GameObject > 3D Object > Plane**, đổi tên thành `Ground`. Chọn Ground và đặt **Transform > Position** thành `(0, 0, 0)`, **Scale** thành `(1, 1, 1)`.
2. Tạo **GameObject > 3D Object > Cube**, đổi tên thành `DemoCube`. Đặt **Position = (0, 0.5, 0)**, **Rotation = (0, 0, 0)** và **Scale = (1, 1, 1)**.
3. Chọn DemoCube trong Hierarchy, nhấn **F** khi trỏ chuột ở Scene view để tập trung góc nhìn, rồi thử công cụ **W**, **E**, **R**. Sau khi thử, đặt lại thông số chính xác như trên trong Inspector.
4. Chọn **Main Camera** và điều chỉnh Transform nếu cần để Cube nằm rõ trong khung nhìn Camera. Có thể dùng vị trí `(0, 2, -6)` và góc xoay `(15, 0, 0)` làm điểm bắt đầu cho một Camera hướng theo trục Z dương; kiểm tra khung hình trực tiếp trong Game view để tinh chỉnh.

Ở vị trí Y = 0.5, Cube cao 1 đơn vị chạm mặt phẳng Ground ở Y = 0, với giả định Scale và Rotation như trên.

### Bước 3 — Tạo script C# (Project)

1. Tạo thư mục `Assets/Scripts` trong Project.
2. Tạo script `RotateObject.cs` bằng menu tạo script của phiên bản Unity đang dùng, ví dụ **Create > Scripting > MonoBehaviour Script** hoặc **Create > C# Script**.
3. Mở script trong trình soạn thảo mã, thay nội dung bằng đoạn sau và lưu:

```csharp
using UnityEngine;

public class RotateObject : MonoBehaviour
{
    [SerializeField] private float degreesPerSecond = 45f;

    private void Start()
    {
        Debug.Log($"RotateObject started on {gameObject.name}", this);

        if (Mathf.Approximately(degreesPerSecond, 0f))
        {
            Debug.LogWarning(
                "Degrees Per Second đang bằng 0, Cube sẽ không xoay.", this);
        }
    }

    private void Update()
    {
        transform.Rotate(
            0f,
            degreesPerSecond * Time.deltaTime,
            0f,
            Space.World);
    }
}
```

Giải thích:

- `MonoBehaviour` cho phép script hoạt động như một Component của GameObject.
- `Start()` thường chạy khi Component bắt đầu hoạt động trong vòng đời của nó; ở ví dụ này, nó ghi một Log khi Play.
- `Update()` chạy theo các lần cập nhật frame khi Component đang hoạt động. `Time.deltaTime` giúp lượng xoay theo giây ít phụ thuộc hơn vào tốc độ khung hình.
- `transform.Rotate(..., Space.World)` xoay theo trục Y của hệ tọa độ thế giới. Giá trị `45` nghĩa là khoảng **45 độ/giây** khi chạy bình thường.
- `[SerializeField]` làm trường tốc độ hiện trong Inspector của Component để dễ chỉnh mà không sửa mã.

Tên **tệp `RotateObject.cs`** và **lớp `RotateObject`** phải khớp nhau để Unity có thể nhận diện script MonoBehaviour đúng cách. Chờ Unity hoàn tất biên dịch; nếu có lỗi C#, xem Console và sửa trước khi tiếp tục.

### Bước 4 — Gắn và cấu hình script (Hierarchy + Inspector)

1. Chọn **DemoCube** trong Hierarchy.
2. Kéo Asset `RotateObject.cs` từ Project thả vào Inspector của DemoCube, hoặc dùng **Add Component** để tìm `RotateObject`.
3. Kiểm tra Component **Rotate Object** đã xuất hiện và trường **Degrees Per Second** có giá trị **45**.
4. Thử đổi thành **90** khi đang ở Edit Mode. Lưu Scene bằng **Ctrl+S**.

Nếu trường tốc độ không xuất hiện, hãy kiểm tra đã chọn **DemoCube trong Hierarchy** chưa, script đã được gắn chưa và Console có lỗi biên dịch không.

### Bước 5 — Chạy thử và đọc Console (Game + Console)

1. Mở tab **Game** và nhấn **Play** trên thanh công cụ.
2. Quan sát Cube xoay tại vị trí đã đặt. Nếu chưa thấy Cube, kiểm tra góc nhìn **Main Camera** qua Inspector và Scene.
3. Mở **Console**. Tìm thông báo gần giống `RotateObject started on DemoCube`. Chọn dòng Log để xem thông tin; tham chiếu `this` trong lệnh Log giúp Unity gắn ngữ cảnh của Component phát ra thông báo.
4. Thoát Play. Đổi **Degrees Per Second = 0** trong Inspector khi ở Edit Mode, lưu và chạy lại. Cube không xoay; Console xuất hiện **Warning** giải thích nguyên nhân.
5. Thoát Play, đổi tốc độ về **45** hoặc **90**, lưu Scene và chạy lại để xác minh Cube tiếp tục xoay. Kiểm tra rằng Warning không tái xuất hiện với giá trị tốc độ khác 0.

**Chú ý:** Không dùng nút Clear như bằng chứng đã sửa lỗi. Muốn xác minh, phải chạy lại kịch bản gây Log/Warning/Error rồi xem kết quả thực tế. Một số thông báo có thể còn lưu từ lần chạy trước nếu Console không bật Clear on Play.

### Bước 6 — Đọc lại sự khác nhau giữa Scene và Game

Trong khi **không Play**, chọn DemoCube ở Hierarchy, di chuyển góc nhìn Scene sang một hướng khác và quan sát:

- **Scene** thay đổi góc nhìn làm việc theo thao tác điều hướng.
- **Game** vẫn phụ thuộc Transform của Main Camera, nên không tự đổi góc nhìn theo Scene.
- **Inspector** cho thấy Transform và Component của DemoCube.
- **Project** vẫn chứa Asset script và Scene.
- **Console** chứa thông báo đã được tạo trong quá trình kiểm thử.

Lưu Scene lần cuối. Khi mở lại `EditorPanelsPractice.unity`, các GameObject cùng cấu hình đã lưu phải xuất hiện đúng trong Hierarchy/Inspector.

## 11. Chẩn đoán tình huống thường gặp

| Triệu chứng | Nơi kiểm tra đầu tiên | Nguyên nhân có thể gặp và cách xử lý |
| --- | --- | --- |
| Tạo Cube nhưng không thấy trong Game. | **Hierarchy → Inspector Main Camera → Game** | Cube nằm ngoài khung Camera, Camera bị tắt hoặc cấu hình kết xuất không phù hợp. Chọn Cube trong Scene, kiểm tra Transform và điều chỉnh Camera. |
| Không tìm thấy một GameObject trong cảnh. | **Hierarchy → Scene** | Đối tượng đang ngoài góc nhìn Scene, bị tắt hoặc thuộc một Scene chưa mở. Chọn trong Hierarchy và nhấn F để tìm. |
| Inspector không hiện Component cần sửa. | **Hierarchy / Project → Inspector** | Đang chọn Asset thay vì GameObject, Component chưa được gắn hoặc Inspector bị khóa. |
| Script có trong Project nhưng Cube không xoay. | **Inspector DemoCube → Console → Game** | Script chưa gắn, GameObject/Component không hoạt động, `degreesPerSecond = 0`, hoặc mã C# biên dịch lỗi. |
| Console hiện lỗi C# và hành vi không chạy. | **Console** | Xem lỗi đầu tiên và vị trí tệp/dòng mã, sửa cú pháp hoặc tên lớp/tệp, đợi biên dịch lại. |
| Console không thấy Log mong đợi. | **Console → Inspector → Game** | Bộ lọc Log bị tắt, script chưa chạy, đối tượng chưa active hoặc Console chỉ đang hiển thị thông báo của lần trước. Kiểm tra lại và chạy thử. |
| Chỉnh vị trí hoặc tốc độ khi Play, thoát Play thì mất. | **Game / Inspector** | Thay đổi runtime thường được khôi phục khi thoát Play. Chỉnh giá trị ở Edit Mode, sau đó lưu Scene. |
| Thấy Asset trong Project nhưng không thấy đối tượng trong Hierarchy. | **Project / Hierarchy** | Asset chưa được đưa vào Scene hoặc Scene chứa đối tượng chưa mở. Kéo Prefab vào Scene/Hierarchy nếu muốn tạo instance. |
| Dịch chuyển cha làm con cũng thay đổi vị trí. | **Hierarchy → Inspector Transform** | Transform con phụ thuộc Transform cha. Kiểm tra local/world coordinates và cấu trúc parent. |
| Đã xóa instance trong Hierarchy nhưng Prefab vẫn còn. | **Project / Hierarchy** | Xóa instance khỏi Scene không xóa Prefab Asset gốc. Chỉ xóa Asset nếu thực sự muốn xóa tài nguyên. |

## 12. Bài luyện tập tự kiểm tra

Thực hiện trong Scene `EditorPanelsPractice` và thử trả lời trước khi xem phần đối chiếu.

**Bài 1 — Phân biệt đối tượng và tài nguyên**

Bạn tạo `DemoCube` trong Hierarchy, sau đó tạo `RotateObject.cs` trong Project. Hỏi:

1. Tệp script nằm ở cửa sổ nào?
2. Muốn Cube có hành vi xoay, cần làm thêm thao tác gì?
3. Muốn thay đổi tốc độ xoay mà không sửa code, bạn chọn mục nào và sửa ở đâu?

**Bài 2 — Kiểm tra góc nhìn**

Ở Scene view, bạn xoay góc nhìn để thấy mặt sau Cube. Trong Game view, người chơi vẫn thấy mặt trước như cũ. Giải thích vì sao và nêu cách thực sự thay đổi góc nhìn của người chơi.

**Bài 3 — Theo dõi lỗi**

Bạn đặt `Degrees Per Second = 0`, chạy trò chơi, Cube đứng yên và Console xuất hiện Warning. Hãy xác định cửa sổ dùng để thay giá trị, cửa sổ dùng để quan sát Cube và cửa sổ dùng để đọc giải thích.

**Bài 4 — Kiểm tra Play Mode**

Bạn chỉnh Position của DemoCube thành `(3, 0.5, 0)` trong lúc Play. Khi thoát Play, vị trí quay lại `(0, 0.5, 0)`. Đây có phải lỗi lưu Scene không? Bạn cần thao tác thế nào để giữ vị trí mới?

### Tự đối chiếu

1. **Bài 1:** Script là Asset trong **Project**. Gắn script vào DemoCube để tạo Component. Chọn **DemoCube trong Hierarchy**, sửa trường **Degrees Per Second** của Component **Rotate Object** trong **Inspector**.
2. **Bài 2:** Scene view có góc nhìn biên tập riêng; Game view phụ thuộc Camera. Muốn đổi góc nhìn người chơi, chỉnh Transform/thiết lập của **Main Camera** hoặc logic điều khiển Camera.
3. **Bài 3:** Sửa ở **Inspector** khi chọn DemoCube từ **Hierarchy**; quan sát chuyển động ở **Game**; đọc Warning ở **Console**.
4. **Bài 4:** Đây là hành vi bình thường của Play Mode. Thoát Play trước, sửa Position trong **Inspector** hoặc **Scene** khi ở Edit Mode, rồi lưu Scene bằng **Ctrl+S**.

## 13. Ghi nhớ để làm việc hiệu quả

Trong một phiên làm game bằng Unity, hãy đi theo chuỗi thao tác có chủ đích:

1. **Project:** chuẩn bị Scene và Asset.
2. **Hierarchy:** xác định GameObject cần tạo hoặc chỉnh.
3. **Scene:** bố trí đối tượng; **Inspector:** nhập chính xác thuộc tính và gắn Component.
4. **Game:** chạy thử và quan sát kết quả thực tế qua Camera.
5. **Console:** đọc thông báo, cảnh báo và lỗi; quay lại script/Inspector để sửa nguyên nhân.
6. **Edit Mode + Save:** xác nhận trạng thái cần lưu trước khi kết thúc.

Khi hiểu vai trò và mối liên hệ của sáu cửa sổ này, bạn sẽ có nền tảng để tổ chức Scene, GameObject và Prefab, viết hành vi bằng C# và MonoBehaviour, tích hợp vật lý/hình ảnh/âm thanh, quản lý tài nguyên và kiểm thử hiệu năng của trò chơi Unity trên thiết bị đích ở những bài học tiếp theo.
