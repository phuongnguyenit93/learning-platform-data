# Tổ chức scene để nhiều thành viên có thể cộng tác

Khi một người phát triển trò chơi bằng Unity, họ có thể chỉnh Camera, nhân vật, địa hình, giao diện và logic ngay trong một Scene. Khi có nhiều người cùng làm, cách tổ chức đó dễ gây xung đột: hai người sửa cùng tệp `.unity`, một người làm mất tham chiếu của người khác, hoặc Scene chạy tốt trên máy A nhưng thiếu Asset trên máy B. Tổ chức Scene hợp lý giúp nhóm **chia quyền chỉnh sửa, kết hợp kết quả và kiểm thử độc lập** mà vẫn giữ trải nghiệm trò chơi thống nhất.

Bài học thuộc chương **Quản lý scene** của **GAME_UNITY**. Ngữ cảnh là phát triển và phát hành trò chơi Unity: tổ chức Scene, GameObject và Prefab; lập trình C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Nội dung tập trung vào **cách chia Scene cho cộng tác**, kết hợp Prefab, quản lý tham chiếu và thực hiện quy trình làm việc bằng hệ thống quản lý phiên bản.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao Scene là một **tài sản dùng chung cần quản lý thay đổi**, không đơn thuần là cửa sổ dựng cảnh.
- Chọn cách phân chia Scene theo **màn chơi, khu vực, hệ thống hoặc lớp nội dung**; xác định lúc nào nên dùng Prefab thay cho việc tạo thêm Scene.
- Phân biệt **Scene đang mở**, **Scene đang active**, **Scene đã tải vào runtime** và **Scene được đưa vào danh sách build**.
- Dùng **Multi-Scene Editing** để xem, chỉnh sửa và lưu nhiều Scene trong một phiên Unity Editor.
- Thiết kế ranh giới công việc để các thành viên tránh phải sửa cùng một tệp `.unity`.
- Tổ chức Source Control với tệp `.unity`, `.prefab`, `.meta`, Asset và cấu hình dự án.
- Nêu cách hạn chế tham chiếu xuyên Scene, phối hợp các GameObject khi Scene được tải additive, và kiểm thử tích hợp.
- Thực hành một màn chơi do nhiều vai trò cùng phát triển, có Scene `Bootstrap`, `Level01_World` và `Level01_UI`.

## 2. Vì sao Scene dễ trở thành điểm xung đột?

Trong Unity, **Scene Asset** thường có phần mở rộng `.unity`. Nó lưu thông tin về các GameObject và Component được serialize trong Scene, quan hệ cha–con, Transform, các tham chiếu và nhiều thiết lập liên quan. **Hierarchy** hiển thị những GameObject thuộc các Scene đang mở trong Editor. Các Scene Asset nằm trong **Project**.

Khi hai người cùng sửa một Scene, họ có thể:

- Di chuyển hoặc đổi tên cùng GameObject, thay đổi cấu trúc cha–con.
- Sửa cùng Component, ví dụ cùng chỉnh Transform của Main Camera.
- Cùng thay Prefab instance hoặc override thuộc tính của nó.
- Làm thay đổi thông tin serialize trong tệp `.unity` theo cách Git phải hợp nhất.

Ngay cả khi hai người nhìn thấy hai khu vực khác nhau trong Scene view, thay đổi của họ vẫn có thể cùng nằm trong **một tệp Scene**. Git có thể báo conflict, hoặc tự merge mà kết quả **đúng cú pháp nhưng sai ý định gameplay**.

**Mục tiêu tổ chức cộng tác:** giới hạn số người cần sửa cùng một Scene Asset trong cùng thời điểm, xác định ranh giới sở hữu, và tạo quy trình tích hợp có thể kiểm chứng.

### 2.1. Phân biệt năm khái niệm

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Scene Asset** | Tệp lưu cấu trúc một Scene trong Project. | `Assets/Scenes/Levels/Level01_World.unity`. |
| **GameObject trong Scene** | Instance tồn tại trong Hierarchy của Scene đang mở/tải. | `PlayerSpawn`, `Directional Light`. |
| **Prefab Asset** | Mẫu GameObject có thể tạo nhiều instance và tái sử dụng. | `Assets/Prefabs/Enemies/EnemyGrunt.prefab`. |
| **Scene đang active** | Scene được Unity chọn làm Scene hoạt động trong tập Scene đã tải; tác động tới nơi đặt một số GameObject mới và các thiết lập Scene liên quan. | `Level01_World` được đặt active sau khi tải additive. |
| **Scene trong danh sách build** | Scene được cấu hình để có thể tải bằng tên/chỉ số thông qua cơ chế SceneManager thông thường của bản build. | `Bootstrap`, `Level01_World`, `Level01_UI`. |

Một Scene Asset có thể tồn tại trong Project dù **chưa được mở**; một Scene có thể được mở trong Editor để chỉnh sửa nhưng **chưa nằm trong danh sách build**; một Scene đã tải additive có thể **không phải Scene active**.

## 3. Nguyên tắc chia Scene để làm việc nhóm

Không có một cách chia duy nhất đúng cho mọi dự án. Hãy bắt đầu từ **ranh giới trách nhiệm** và **những tệp thường xuyên bị nhiều người cùng sửa**.

### 3.1. Chia theo màn chơi hoặc khu vực

Ví dụ:

```text
Assets/
└── Scenes/
    ├── Menu/
    │   └── MainMenu.unity
    ├── Levels/
    │   ├── Level01.unity
    │   └── Level02.unity
    └── Results/
        └── Results.unity
```

Cách này dễ hiểu khi các màn chơi có vòng đời riêng. Một người dựng Level01, người khác dựng Level02; hai người ít phải đụng cùng Scene. Tuy vậy, nếu **nhiều người phải cùng sửa Level01**, cách chia một tệp cho cả màn chơi vẫn có điểm nghẽn.

### 3.2. Chia theo lớp nội dung trong cùng một màn chơi

Ví dụ một màn chơi gồm:

```text
Bootstrap.unity
Level01_World.unity
Level01_UI.unity
```

- `Bootstrap`: khởi tạo luồng Scene và dịch vụ có vòng đời phù hợp.
- `Level01_World`: địa hình, vật thể, điểm xuất hiện, Camera, ánh sáng và gameplay trong thế giới.
- `Level01_UI`: Canvas, HUD, popup và EventSystem nếu trò chơi sử dụng nó.

Nhóm có thể mở nhiều Scene cùng lúc để **xem tổng thể** nhưng vẫn lưu thay đổi vào **các tệp Scene riêng**. Ở runtime, dùng tải **additive** để cùng tồn tại trong một màn chơi.

### 3.3. Chia theo hệ thống khi thật sự cần

Dự án lớn có thể có Scene `Environment`, `Lighting`, `Gameplay`, `UI` hoặc phân chia theo khu vực streaming. Cách này giúp người chuyên trách nội dung làm việc độc lập, nhưng tăng chi phí phối hợp và quản lý tham chiếu.

Ví dụ một hệ thống Lighting riêng cần xác định **ai sở hữu ánh sáng chính, volume, baking và thiết lập ánh sáng**, tránh mỗi Scene tự mang một Directional Light hoặc hệ thiết lập kết xuất mâu thuẫn.

**Đừng tạo một Scene cho từng GameObject hoặc từng thành viên chỉ để chia tệp.** Quá nhiều Scene có thể khiến việc tải/unload, cấu hình ánh sáng, tìm đối tượng, test và debug phức tạp không cần thiết. Ranh giới tốt là ranh giới có ý nghĩa về nội dung, vòng đời hoặc quyền chỉnh sửa.

## 4. Chọn Scene hay Prefab?

Scene và Prefab giải quyết hai nhu cầu khác nhau:

| Nhu cầu | Thường ưu tiên | Vì sao? |
| --- | --- | --- |
| Bố trí một màn chơi đầy đủ trong không gian | **Scene** | Lưu mối quan hệ và vị trí các GameObject của màn chơi. |
| Tái sử dụng một loại kẻ địch/vật phẩm qua nhiều Scene | **Prefab** | Có mẫu chung và tạo nhiều instance, giảm cấu hình lặp. |
| Chia việc dựng môi trường và UI cùng một màn chơi | **Nhiều Scene additive** | Các nhóm có thể sửa tệp Scene riêng. |
| Cùng một giao diện HUD dùng ở nhiều màn | **Prefab UI** hoặc UI Scene dùng chung tùy vòng đời | Quyết định dựa vào nhu cầu tái sử dụng, tải và thay thế. |
| Biến thể của một kẻ địch có cấu hình khác | **Prefab Variant** khi phù hợp | Kế thừa cấu hình Prefab gốc và ghi đè có kiểm soát. |
| Bố trí nhiều căn nhà giống nhau trong một Level | **Prefab instance trong Scene** | Giữ bố cục ở Scene nhưng tái sử dụng mẫu nhà. |

Một mẫu tổ chức dễ cộng tác là: người thiết kế Level phụ trách **vị trí đặt Prefab instance trong Scene**; người làm gameplay/đồ họa phụ trách **Prefab Asset gốc**. Hai thay đổi này có thể được review độc lập.

### 4.1. Hiểu Prefab override trước khi cộng tác

Khi bạn chỉnh một **Prefab instance** trong Scene, nhiều thay đổi trở thành **override** của instance đó. Nếu chọn **Apply** để đưa thay đổi vào Prefab Asset gốc, các instance khác có thể chịu ảnh hưởng. **Revert** đưa một override về giá trị từ Prefab gốc; hành vi cụ thể tùy loại thay đổi.

Ví dụ:

- Level Designer đổi Position của `EnemyGrunt` trong `Level01_World`: đó là thay đổi bố trí màn chơi, thường nằm trong Scene.
- Gameplay Programmer đổi thông số `MoveSpeed` mặc định trong `EnemyGrunt.prefab`: có thể ảnh hưởng tới nhiều instance.
- Artist thay Mesh/Material của Prefab gốc: cần kiểm tra tất cả màn có sử dụng nó.

Trước khi **Apply** thay đổi trên Prefab, hãy tự hỏi: *thay đổi này chỉ đúng cho instance hiện tại hay đúng cho mọi instance cùng mẫu?*

## 5. Ví dụ phân chia nhiệm vụ cho một nhóm ba người

Giả sử nhóm cần làm màn chơi `Level01` có nhân vật, môi trường và HUD. Phân công:

| Người phụ trách | Tệp Scene chính | Phạm vi công việc | Tham chiếu/tài sản cần phối hợp |
| --- | --- | --- | --- |
| **A — Level Designer** | `Level01_World.unity` | Địa hình, vật cản, điểm spawn, bố cục Camera, vị trí Prefab. | Dùng các Prefab đã được chốt giao diện dữ liệu; báo thay đổi đường đi, spawn. |
| **B — UI Developer** | `Level01_UI.unity` | HUD, Canvas, nút pause, bố cục theo độ phân giải, UI animation. | Thống nhất cách nhận HP/điểm từ hệ gameplay tại runtime. |
| **C — Integrator/Gameplay** | `Bootstrap.unity` và script tải Scene | Khởi tạo thứ tự Scene, kiểm tra liên kết, chuẩn bị chạy từ điểm vào chung. | Xác nhận tên Scene, quy trình tải, quy ước về hệ thống tồn tại xuyên Scene. |

Đây là **mẫu phân công**, không giới hạn những vai trò khác. Một dự án có thể giao Prefab, hệ thống âm thanh, AI hoặc ánh sáng cho những người riêng; khi đó phải có cơ chế xác định chủ sở hữu **Prefab/Asset dùng chung**.

```mermaid
flowchart TB
    subgraph AUTHORING["Các tệp Scene do nhóm phụ trách"]
        B["Bootstrap.unity<br/>C: luồng khởi tạo"]
        W["Level01_World.unity<br/>A: môi trường + gameplay"]
        U["Level01_UI.unity<br/>B: HUD và UI"]
    end
    P["Prefabs, Materials, Scripts<br/>Asset chung có người phụ trách"]
    B -->|"LoadSceneMode.Additive"| W
    B -->|"LoadSceneMode.Additive"| U
    P --> W
    P --> U
    W -.->|"Giao tiếp runtime qua hợp đồng"| U
```

Không nên tạo tham chiếu Inspector kéo trực tiếp GameObject từ `Level01_World` vào Component nằm trong `Level01_UI` rồi mặc định tham chiếu đó luôn được lưu và hoạt động trong build. Với các Scene được tải độc lập, cần một **cơ chế kết nối runtime** rõ ràng, được giải thích ở mục 9.

## 6. Tổ chức thư mục và quy ước đặt tên

Một cấu trúc mẫu:

```text
Assets/
├── Scenes/
│   ├── Bootstrap.unity
│   ├── Levels/
│   │   ├── Level01_World.unity
│   │   ├── Level02_World.unity
│   │   └── ...
│   └── UI/
│       └── Level01_UI.unity
├── Prefabs/
│   ├── Characters/
│   │   ├── Player.prefab
│   │   └── EnemyGrunt.prefab
│   ├── Environment/
│   └── UI/
├── Scripts/
│   ├── SceneFlow/
│   ├── Gameplay/
│   └── UI/
├── Art/
├── Audio/
└── Materials/
```

Đây là **cấu trúc minh họa**, không phải yêu cầu của Unity. Nhóm có thể đặt tên khác miễn nhất quán và không làm mất Asset references.

Một số quy ước hữu ích:

1. **Tên Scene duy nhất, dễ tìm:** `Level01_World`, `Level01_UI`, `MainMenu`. Tránh nhiều Scene trùng tên ở các thư mục khác nhau nếu hệ thống tải dùng tên ngắn.
2. **Tên GameObject có ý nghĩa:** `PlayerSpawn`, `CameraRig`, `HUDRoot`, `EnemyGroup`. Hạn chế `Cube (42)` hoặc `New GameObject` trong bản giao nộp.
3. **Prefab tập trung theo hệ thống:** Prefab kẻ địch, vũ khí, UI và hiệu ứng có nơi quản lý rõ ràng.
4. **Một người chịu trách nhiệm điều phối Scene chung**: ai cập nhật danh sách Scene được build, Scene khởi động, và quy tắc tải.
5. **Tách nội dung dùng chung khỏi Scene khi phù hợp:** dữ liệu cấu hình có thể là `ScriptableObject` Asset; hành vi dùng lại có thể nằm trong Prefab/script.

**Lưu ý:** đừng tùy tiện đổi tên hoặc di chuyển Asset bằng trình quản lý tệp ngoài Unity khi chưa hiểu tệp `.meta` và tham chiếu. Ưu tiên thao tác trong **Project window** rồi xem lại thay đổi trong Git.

## 7. Multi-Scene Editing trong Unity Editor

Unity cho phép mở nhiều Scene để chỉnh sửa đồng thời. Tính năng này thường được gọi là **Multi-Scene Editing**. Trong Hierarchy, mỗi Scene mở có một vùng/cột tiêu đề riêng để nhận biết GameObject thuộc Scene nào.

### 7.1. Mở và quan sát nhiều Scene

1. Mở `Level01_World.unity` bằng Project window.
2. Thêm `Level01_UI.unity` bằng menu ngữ cảnh của Scene Asset, thường là **Open Scene Additive** (cách hiển thị menu có thể khác theo phiên bản).
3. Trong **Hierarchy**, quan sát **hai tiêu đề Scene**. Mở rộng mỗi tiêu đề để biết GameObject thuộc Scene nào.
4. Chọn GameObject ở từng Scene rồi kiểm tra Component trong **Inspector**.
5. Nếu cần tạo GameObject mới, xác định **Scene đang active** trước; có thể dùng menu ngữ cảnh trên tiêu đề Scene trong Hierarchy và chọn **Set Active Scene**.
6. Lưu các thay đổi ở từng Scene và xem tệp nào trở thành modified trong Source Control.

> **Scene đang mở không mặc định là Scene đang active.** Khi nhiều Scene cùng mở, việc chọn một GameObject trong Scene view và việc đổi Scene active là hai thao tác khác nhau.

### 7.2. Vì sao Scene active quan trọng?

Khi tạo GameObject mới từ menu Editor, Unity cần biết Scene đích. Scene active thường là nơi GameObject mới được thêm vào theo thao tác mặc định. Trong runtime, `SceneManager.SetActiveScene` còn liên quan tới Scene đích mặc định của đối tượng tạo mới và một số thiết lập như lighting của Scene hoạt động.

Nếu người làm UI quên đổi Scene active, họ có thể vô tình tạo `Canvas` trong `Level01_World`. Bản thân Canvas vẫn hiển thị trong Editor nên lỗi này khó nhận ra bằng mắt; nó chỉ bộc lộ khi mở riêng hoặc tải từng Scene.

**Cách kiểm tra:** trong Hierarchy, nhìn tiêu đề Scene chứa Canvas; khi chọn GameObject, xác định nó đang thuộc Scene nào thay vì suy luận từ vị trí hiển thị trên Game view.

### 7.3. Lưu Scene có kiểm soát

Khi nhiều Scene đang mở, hãy:

- Kiểm tra dấu hiệu Scene bị sửa chưa lưu trên tiêu đề/tab của Unity Editor.
- Dùng **File > Save** và xác nhận tất cả Scene có thay đổi được lưu phù hợp; tùy phiên bản, kiểm tra lời nhắc lưu khi đóng Scene.
- Mở danh sách thay đổi trong Git để xác nhận **chỉ những Scene/Asset thuộc phạm vi công việc** bị thay đổi.
- Nếu lỡ sửa nhầm Scene do thành viên khác quản lý, trao đổi trước khi commit; tránh ghi đè hoặc tự ý đưa thay đổi ngoài phạm vi vào nhánh công việc.

Mở nhiều Scene giúp **tích hợp và quan sát chung**, nhưng không tự ngăn hai người cùng chỉnh một tệp. Quy tắc phân chia và quản lý phiên bản vẫn cần thiết.

## 8. Cộng tác bằng Version Control: `.unity`, `.prefab` và `.meta`

Unity lưu nhiều Asset của dự án trên đĩa. Khi nhóm dùng Git hoặc hệ thống quản lý phiên bản tương đương, cần xác định **những tệp nào là nguồn dữ liệu phải chia sẻ**.

### 8.1. Thông thường cần quản lý

| Nhóm dữ liệu | Ví dụ | Vai trò |
| --- | --- | --- |
| **Scene và Prefab** | `Assets/Scenes/*.unity`, `Assets/Prefabs/*.prefab` | Bố trí và cấu hình GameObject; cần dùng lại sau clone/checkout. |
| **Mã nguồn và Asset cấu hình** | `*.cs`, `*.asset`, `*.mat` | Logic, Material, ScriptableObject, cấu hình liên quan. |
| **Tệp `.meta`** | `Player.prefab.meta` | Lưu GUID và thông tin import; giúp tham chiếu giữa Asset ổn định. |
| **Cấu hình dự án** | `ProjectSettings/` | Thiết lập Unity cần thống nhất trong nhóm. |
| **Package manifest/lock** | `Packages/manifest.json`, `Packages/packages-lock.json` nếu có | Phiên bản package và phụ thuộc của dự án. |
| **Asset nguồn** | Texture, âm thanh, model… | Dữ liệu cần để dự án có thể dựng/chạy trên máy người khác. |

Các thư mục sinh ra tại máy, thường không cần đưa vào Git, gồm `Library/`, `Temp/`, `Obj/`, `Logs/`. `UserSettings/` thường là cấu hình cá nhân; việc đưa vào hệ thống quản lý phiên bản tùy chính sách dự án. Dùng mẫu `.gitignore` phù hợp với Unity và phiên bản dự án, sau đó review thay vì xóa bừa dữ liệu theo tên thư mục.

### 8.2. Tệp `.meta` và GUID

Unity dùng GUID trong tệp `.meta` để nhận diện và tham chiếu Asset. Chẳng hạn Scene chứa Prefab instance có thể lưu tham chiếu tới Prefab Asset thông qua GUID thay vì chỉ dựa vào tên hiển thị.

Nếu đồng đội nhận `Player.prefab` nhưng thiếu `Player.prefab.meta`, Unity có thể sinh GUID mới ở máy đó; tham chiếu từ Scene hoặc Asset khác có nguy cơ bị đứt. Vì vậy:

- Commit **Asset và `.meta` tương ứng** khi tạo hoặc di chuyển Asset.
- Ưu tiên đổi tên/di chuyển qua **Unity Project window** để quản lý tham chiếu đúng.
- Không tự sửa GUID trong `.meta` để xử lý conflict nếu chưa có hiểu biết và quy trình kiểm chứng đầy đủ.
- Khi xóa Asset, kiểm tra các Scene/Prefab còn tham chiếu tới Asset đó.

### 8.3. Serialization dạng văn bản

Trong **Edit > Project Settings > Editor**, tìm thiết lập Asset Serialization và chọn **Force Text** khi phù hợp với phiên bản Unity của dự án. Cấu hình văn bản giúp nhiều Scene/Prefab Asset có diff dễ đọc hơn và hỗ trợ các công cụ merge dành cho Unity.

Tuy nhiên **Force Text không biến mọi conflict thành merge an toàn**. Các phần tử serialize có thể thay đổi ID nội bộ, thứ tự hoặc tham chiếu trong YAML. Một bản merge không có marker xung đột vẫn có thể làm sai cấu trúc Scene.

### 8.4. Công cụ merge và tệp nhị phân

Unity cung cấp công cụ **UnityYAMLMerge/Smart Merge** trong các bộ cài/phiên bản phù hợp. Nhóm có thể cấu hình nó với hệ thống quản lý phiên bản để hỗ trợ merge các Asset Unity serialize dưới dạng văn bản. Việc cấu hình đường dẫn và driver phụ thuộc hệ điều hành, phiên bản Unity và chính sách repository.

Đối với Asset nhị phân lớn như `.psd`, `.fbx`, âm thanh hoặc video, Git diff không thể hiện nội dung trực quan như tệp văn bản. Nhóm có thể cân nhắc **Git LFS**, cơ chế khóa tệp hoặc quy tắc một người phụ trách từng Asset. Đây là quyết định ở cấp dự án, không phải giải pháp chung cho mọi loại tệp.

## 9. Tham chiếu xuyên Scene và cách kết nối các hệ thống

Màn chơi có `Player` ở `Level01_World` và `HealthBar` ở `Level01_UI`. Làm sao UI đọc HP của Player?

Vì hai Scene là những đơn vị có thể mở/tải độc lập, **không nên dựa vào việc kéo tham chiếu trực tiếp giữa GameObject ở hai Scene rồi kỳ vọng tham chiếu đó được serialize bền vững trong mọi trường hợp**. Unity thường không cho lưu các tham chiếu trực tiếp xuyên Scene như tham chiếu nội bộ cùng Scene theo cách đơn giản đó.

Các chiến lược thường dùng:

| Cách kết nối | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- |
| **Khởi tạo và truyền tham chiếu tại runtime** | Có một lớp phối hợp nắm thời điểm cả hai Scene tải xong. | Kiểm tra đối tượng tồn tại; tháo kết nối khi Scene unload. |
| **Event / thông điệp gameplay** | UI chỉ cần được thông báo khi HP, điểm số, nhiệm vụ thay đổi. | Đăng ký/hủy đăng ký đối xứng; tránh event tĩnh giữ tham chiếu cũ. |
| **Service được quản lý rõ vòng đời** | Nhiều hệ thống cần đọc trạng thái chung như Score hoặc Save. | Chỉ một nơi chịu trách nhiệm tạo/hủy; tránh singleton trùng khi tải lại Scene. |
| **Prefab được tạo tại runtime** | Một hệ thống sinh Player/HUD rồi truyền đối tượng cho bên phụ thuộc. | Quy ước chủ sở hữu instance và xử lý khi thay Level. |
| **ScriptableObject chứa cấu hình chung** | Các Scene cùng đọc dữ liệu bất biến hoặc cấu hình thiết kế. | Không nhầm Asset cấu hình với trạng thái runtime thay đổi liên tục, đặc biệt trong Editor. |

Ví dụ:

```mermaid
sequenceDiagram
    participant B as Bootstrap
    participant W as Level01_World
    participant U as Level01_UI
    B->>W: Load additive
    W-->>B: Scene tải xong
    B->>U: Load additive
    U-->>B: Scene tải xong
    B->>W: Tìm/nhận dịch vụ trạng thái Player
    B->>U: Truyền nguồn dữ liệu hoặc đăng ký event
    W-->>U: HealthChanged (khi runtime hoạt động)
```

**Quan trọng:** sơ đồ thể hiện **hợp đồng kiến trúc**, không có nghĩa Unity tự động tìm và nối tham chiếu. Nhóm cần viết và kiểm tra logic binding theo giải pháp đã chọn.

### 9.1. Tránh các phụ thuộc khó bảo trì

- Không phụ thuộc `GameObject.Find("Player")` ở nhiều script rải rác rồi mong tên luôn không đổi; tên GameObject không phải hợp đồng API mạnh.
- Tránh để UI phụ thuộc trực tiếp vào cấu trúc con phức tạp bên trong Prefab Player; ưu tiên phương thức, event hoặc interface có trách nhiệm rõ ràng.
- Không đưa hai phiên bản EventSystem/AudioListener/PlayerManager vào hai Scene sẽ được load cùng lúc nếu thiết kế chỉ cho phép một instance.
- Đừng để mã chạy trước thời điểm Scene chứa đối tượng cần dùng đã tải xong. Với `LoadSceneAsync`, hãy chờ hoàn thành và kiểm tra dữ liệu trước khi binding.
- Khi unload Scene, dọn các callback/event subscription liên quan trong `OnDisable`/`OnDestroy` hoặc cơ chế lifecycle rõ ràng.

## 10. Thực hành: tổ chức ba Scene cùng xây dựng Level01

Bạn sẽ tạo một ví dụ nhỏ không yêu cầu package ngoài. Mục đích là cho hai người chỉnh **hai Scene tách biệt**, và một người tích hợp chúng tại runtime.

**Yêu cầu:** dự án Unity 3D, các cửa sổ Project/Hierarchy/Inspector/Console. Nếu chỉ học một mình, hãy đóng vai từng thành viên và thực hiện tuần tự. Tên Scene dưới đây là **một hợp đồng thống nhất**, cần gõ chính xác vì đoạn mã dùng chính các tên đó.

### Bước 1 — Tạo ba Scene Asset

Trong `Assets/Scenes`, chuẩn bị:

```text
Assets/
└── Scenes/
    ├── Bootstrap.unity
    ├── Levels/
    │   └── Level01_World.unity
    └── UI/
        └── Level01_UI.unity
```

Tạo Scene bằng menu của Unity Editor rồi **Save As** đúng thư mục. Không cần tự tạo tệp `.unity` bằng text editor.

**Scene `Bootstrap`:**

- Tạo GameObject rỗng `AppRoot`.
- Dự kiến gắn `CollaborativeSceneLoader` ở bước 4.
- Để Scene này giữ vai trò khởi động; tránh đặt một Camera/Directional Light thứ hai nếu chúng đã thuộc `Level01_World` và sẽ được tải cùng lúc.

**Scene `Level01_World` (phần A):**

- Tạo một Plane tên `Ground`, Position `(0, 0, 0)`.
- Tạo Cube `PlayerVisual`, Position `(0, 0.5, 0)`, Scale `(1, 1, 1)`.
- Tạo hoặc cấu hình một **Main Camera** nhìn về phía Cube và một **Directional Light** phù hợp.
- Tạo Empty GameObject `PlayerSpawn` tại vị trí `(0, 0.5, 0)` làm mốc cho hệ spawn sau này.
- Lưu Scene. Bài này chưa cần viết script chuyển động hay vật lý.

**Scene `Level01_UI` (phần B):**

- Tạo một **Canvas** dạng Screen Space - Overlay.
- Tạo Text hoặc TextMeshPro UI (nếu package liên quan đã sẵn có) với nội dung `LEVEL 01 — DEMO`. Nếu Editor yêu cầu nhập package TextMeshPro Essentials, dùng loại UI Text sẵn có trong phiên bản/đồ án để bài thực hành không phụ thuộc dữ liệu chưa chuẩn bị.
- Tạo **EventSystem** khi có phần tử tương tác cần xử lý input; tránh tạo bản thứ hai nếu Scene tích hợp đã có một EventSystem.
- Lưu Scene. UI Scene chưa cần tham chiếu trực tiếp tới `PlayerVisual`.

Khi cần chọn loại Text hoặc tạo Canvas, menu cụ thể có thể khác tùy hệ UI/package và phiên bản Unity. Mục tiêu vẫn là một Canvas có nội dung nhìn thấy khi Scene UI được tải.

### Bước 2 — Thử mở nhiều Scene trong Editor

1. Mở `Level01_World.unity`.
2. Nhấp phải `Level01_UI.unity` trong Project và chọn **Open Scene Additive**.
3. Trong Hierarchy, xác nhận bạn nhìn thấy các nhóm GameObject thuộc **hai Scene khác nhau**.
4. Chọn `Level01_World` làm Scene active, tạo một Cube `WorldMarker`. Kiểm tra nó xuất hiện dưới đúng tiêu đề Scene.
5. Chọn `Level01_UI` làm active, tạo một UI element `TeamNote`. Kiểm tra nó nằm trong UI Scene.
6. Lưu các Scene, đóng chúng rồi lần lượt mở riêng từng Scene để xem **mỗi tệp chứa đúng nội dung được phân công**.

Nếu một đối tượng lạc vào sai Scene, khi đang chỉnh sửa bạn có thể chuyển GameObject giữa các Scene bằng thao tác Hierarchy phù hợp. Việc chuyển có thể ảnh hưởng tham chiếu và cấu trúc cha–con; hãy kiểm tra lại sau khi chuyển.

### Bước 3 — Bổ sung danh sách Scene cho build

Trong phiên bản Unity mới, tìm **File > Build Profiles** và danh sách Scene của profile đang dùng; ở phiên bản khác, tìm **File > Build Settings** và danh sách **Scenes In Build**.

Đưa cả ba Scene vào danh sách và đảm bảo Scene khởi động `Bootstrap` được bật ở vị trí đầu tiên (thường có build index 0):

```text
0  Bootstrap
1  Level01_World
2  Level01_UI
```

Vị trí chỉ là ví dụ; đoạn mã sắp viết tải theo **tên Scene**, nên yếu tố bắt buộc là các Scene được cấu hình để có thể tải và tên không trùng gây nhập nhằng. Khi có nhiều Build Profile, kiểm tra đúng **profile sẽ dùng để build**.

### Bước 4 — Viết `CollaborativeSceneLoader.cs` (phần C)

Tạo thư mục `Assets/Scripts/SceneFlow` và tạo script `CollaborativeSceneLoader.cs`:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class CollaborativeSceneLoader : MonoBehaviour
{
    [SerializeField] private string worldSceneName = "Level01_World";
    [SerializeField] private string uiSceneName = "Level01_UI";

    private bool isLoading;

    private void Start()
    {
        StartCoroutine(LoadLevel());
    }

    private IEnumerator LoadLevel()
    {
        if (isLoading)
        {
            yield break;
        }

        isLoading = true;

        if (worldSceneName == uiSceneName ||
            !Application.CanStreamedLevelBeLoaded(worldSceneName) ||
            !Application.CanStreamedLevelBeLoaded(uiSceneName))
        {
            Debug.LogError(
                "Thiếu World/UI Scene trong danh sách build, " +
                "hoặc hai Scene có tên trùng nhau.", this);
            isLoading = false;
            yield break;
        }

        if (!SceneManager.GetSceneByName(worldSceneName).isLoaded)
        {
            AsyncOperation worldLoad = SceneManager.LoadSceneAsync(
                worldSceneName, LoadSceneMode.Additive);

            if (worldLoad == null)
            {
                Debug.LogError("Không thể bắt đầu tải World Scene.", this);
                isLoading = false;
                yield break;
            }

            yield return worldLoad;
        }

        Scene world = SceneManager.GetSceneByName(worldSceneName);
        if (!world.isLoaded || !SceneManager.SetActiveScene(world))
        {
            Debug.LogError("Không đặt được World Scene làm active.", this);
            isLoading = false;
            yield break;
        }

        if (!SceneManager.GetSceneByName(uiSceneName).isLoaded)
        {
            AsyncOperation uiLoad = SceneManager.LoadSceneAsync(
                uiSceneName, LoadSceneMode.Additive);

            if (uiLoad == null)
            {
                Debug.LogError("Không thể bắt đầu tải UI Scene.", this);
                isLoading = false;
                yield break;
            }

            yield return uiLoad;
        }

        Debug.Log("Đã tải World và UI Scene additive.", this);
        isLoading = false;
    }
}
```

**Giải thích điểm chính:**

- `LoadSceneMode.Additive` **tải thêm** Scene trong khi `Bootstrap` và các Scene đã tải khác vẫn tồn tại. Khác với `LoadSceneMode.Single` là chế độ thay tập Scene đã tải theo cách Unity quy định.
- `LoadSceneAsync` trả về `AsyncOperation` cho phép chờ Scene tải xong qua `yield return` trong coroutine.
- `GetSceneByName(...).isLoaded` ngăn ví dụ tải lặp một Scene cùng tên khi nó đã loaded. Trong dự án có tên Scene trùng nhau, nên dùng định danh/đường dẫn Scene rõ ràng hơn thay vì dựa vào tên ngắn.
- `SceneManager.SetActiveScene(world)` chọn Scene môi trường làm active cho một số hoạt động runtime, ví dụ Scene đích mặc định của GameObject mới được tạo không có cha. Nó **không chuyển mọi GameObject đang có** từ Scene khác sang World.
- `Application.CanStreamedLevelBeLoaded` giúp phát hiện tên Scene không được cấu hình phù hợp trong danh sách build theo cơ chế thông thường. Nếu dự án dùng Addressables hoặc AssetBundle, cách tải/kiểm tra sẽ khác.
- Cờ `isLoading` tránh kích hoạt đồng thời chính coroutine tải trong instance này nếu sau này có thêm điểm gọi. Mẫu bài học chỉ chạy một lần ở `Start`.

**Phạm vi của mã mẫu:** đây là trình tải Scene đầu vào đơn giản. Nó chưa có màn hình loading, progress bar, xử lý retry, chuyển sang Level02, giải phóng Asset hoặc cơ chế binding Player–HUD. Những khả năng đó nên được thiết kế theo yêu cầu của dự án; mã trên đủ để kiểm chứng việc kết hợp các tệp Scene độc lập.

### Bước 5 — Gắn script và chạy thử

1. Mở **chỉ `Bootstrap.unity`** trong Editor, gắn `CollaborativeSceneLoader` lên `AppRoot`.
2. Trong Inspector, kiểm tra hai trường **World Scene Name** và **UI Scene Name** đúng là `Level01_World` và `Level01_UI`.
3. Lưu `Bootstrap`, đợi Unity biên dịch không lỗi rồi nhấn **Play**.
4. Quan sát **Hierarchy**: sau khi tải xong sẽ có ba Scene đang được nạp: `Bootstrap`, `Level01_World` và `Level01_UI`.
5. Quan sát **Game view**: nhìn thấy Cube/Plane qua Camera của World và nội dung Canvas thuộc UI.
6. Mở **Console** và kiểm tra Log `Đã tải World và UI Scene additive.`. Nếu báo thiếu Scene, xác nhận lại tên và Build Profiles/Build Settings.
7. Dừng Play. Trong Edit Mode, lưu những thay đổi cần giữ. Những chỉnh sửa trực tiếp trong Play Mode thường không được lưu vĩnh viễn về Scene Asset.

**Kiểm tra ranh giới:** sau khi mở lại riêng `Level01_World`, bạn chỉ nên thấy môi trường và gameplay của World; khi mở riêng `Level01_UI`, bạn thấy Canvas và nội dung UI. Hai Scene đều có thể dùng trong một màn chơi sau khi `Bootstrap` tải additive.

## 11. Quy trình làm việc nhóm có thể áp dụng ngay

### 11.1. Trước khi bắt đầu một tính năng

1. Thống nhất **Unity Editor version**, Render Pipeline và package cơ bản cho cùng một dự án.
2. Thống nhất tên Scene, Prefab và vị trí lưu; quyết định Scene nào thuộc về ai.
3. Chốt **hợp đồng giữa các phần**: điểm spawn tên gì, dữ liệu HP/Score được cung cấp qua interface/event/service nào, ai sở hữu Camera/EventSystem/AudioListener.
4. Xác nhận cách quản lý `.meta`, Source Control, Asset nhị phân và cấu hình serialization.
5. Chọn một Scene khởi động chung và một đường chạy thử thống nhất, ví dụ mở `Bootstrap` rồi Play.

Không nhất thiết phải viết tài liệu dài cho mọi thay đổi. Một bảng phân công nhỏ và các quy ước có thể kiểm tra được đã giúp giảm đáng kể xung đột.

### 11.2. Trong khi phát triển

Một nhánh công việc nên có phạm vi rõ ràng, ví dụ:

```text
feature/level01-world-layout
    Assets/Scenes/Levels/Level01_World.unity
    Assets/Prefabs/Environment/...

feature/level01-ui-hud
    Assets/Scenes/UI/Level01_UI.unity
    Assets/Prefabs/UI/...

feature/level01-scene-integration
    Assets/Scenes/Bootstrap.unity
    Assets/Scripts/SceneFlow/...
```

Đây là **minh họa phạm vi thay đổi**, không có nghĩa mỗi nhánh chỉ được sửa đúng những đường dẫn trên. Nếu công việc cần sửa Asset chung, nhóm phải thông báo và phối hợp trước.

Thực hành tốt:

- Đồng bộ nhánh chính định kỳ để sớm phát hiện lỗi tích hợp, nhưng **không ghi đè công việc chưa lưu** của người khác.
- Commit theo thay đổi có ý nghĩa; đi kèm `.meta` khi tạo Asset mới.
- Xem **Git diff** trước khi commit để xác định Scene/Prefab nào thay đổi ngoài dự kiến.
- Chạy Scene riêng của mình trước; sau đó chạy **Scene khởi động chung** để kiểm tra tích hợp.
- Nếu thay Prefab dùng chung, thông báo tác động tới những Scene khác có instance của Prefab.

### 11.3. Tích hợp qua Pull Request hoặc review

Người review nên kiểm tra:

| Kiểm tra | Câu hỏi |
| --- | --- |
| **Phạm vi Scene** | PR sửa đúng Scene được giao hay vô tình thay Scene khác? |
| **Prefab và override** | Có Apply thay đổi mặc định vào Prefab chung ngoài chủ đích không? |
| **GUID và Meta** | Asset mới/đổi tên có `.meta` tương ứng? Có GUID bị sinh lại bất ngờ? |
| **Tham chiếu** | Console có Missing Script, Missing Reference hoặc Asset missing không? |
| **Build** | Scene mới đã được thêm vào danh sách build/profile dùng thật chưa? |
| **Tích hợp** | Chạy từ Bootstrap có World, UI, Camera, EventSystem và dữ liệu cần thiết? |
| **Hiệu năng** | Nếu bổ sung nội dung nặng, đã quan sát FPS, bộ nhớ và thời gian load trên thiết bị đích chưa? |

Review diff chỉ là bước đầu. Với những thay đổi Scene/Prefab quan trọng, hãy **mở dự án trong Unity Editor sau merge** vì các lỗi serialize và gameplay không phải lúc nào cũng xuất hiện rõ trong diff.

## 12. Xử lý conflict và sự cố cộng tác

### 12.1. Khi hai nhánh cùng sửa một Scene

Nếu Git báo xung đột ở `Level01_World.unity`:

1. Xác định phần trách nhiệm của từng thay đổi: đối tượng Camera, địa hình, spawn hay Prefab instance.
2. Trao đổi với người tạo từng thay đổi để biết **ý định**, không tự chọn toàn bộ bản "ours" hoặc "theirs" khi cả hai đều cần giữ.
3. Dùng công cụ merge phù hợp (chẳng hạn UnityYAMLMerge khi dự án đã cấu hình) hoặc phối hợp dựng lại thay đổi trong Unity Editor nếu merge không đáng tin cậy.
4. Khi conflict được xử lý, mở Scene trong Unity, kiểm tra Hierarchy, Inspector, Prefab và Console.
5. Chạy lại luồng tích hợp từ Bootstrap và xác nhận các thay đổi mong muốn đều tồn tại.

Không chỉ xóa các dòng `<<<<<<<`, `=======` và `>>>>>>>` bằng tay rồi coi như đã hoàn thành. Một tệp YAML có thể qua được kiểm tra cú pháp nhưng vẫn làm sai fileID, tham chiếu hoặc cấu trúc GameObject. **Cần kiểm chứng trong Unity Editor.**

### 12.2. Scene hoạt động trên máy A nhưng thiếu GameObject/Asset trên máy B

Kiểm tra:

- Asset/Prefab có được commit cùng `.meta` không?
- Dự án có cùng package và version phụ thuộc không?
- Prefab/script có bị đổi tên, di chuyển hoặc xóa không?
- Scene đang mở ở máy B có đúng phiên bản mới nhất không?
- Console có thông báo `Missing (Mono Script)` hoặc missing reference không?

Không nên sửa bằng cách xóa toàn bộ Scene hoặc xóa thư mục `Library` như thao tác đầu tiên. Hãy xác định Asset/reference nào thiếu, đối chiếu thay đổi và sửa tại nguồn.

### 12.3. Có hai Camera, hai AudioListener hoặc hai EventSystem

Khi load additive, mọi Component trong Scene được tải có thể cùng tồn tại. Nếu mỗi Scene đều có một Main Camera và AudioListener, bạn có thể gặp cảnh báo **multiple AudioListeners** hoặc Camera kết xuất chồng lên nhau không đúng thiết kế.

Quy tắc ví dụ `Level01`:

- **World** sở hữu Camera chính và ánh sáng môi trường.
- **UI** sở hữu Canvas và, khi cần, EventSystem.
- **Bootstrap** chỉ điều phối tải và dịch vụ cần thiết, không tạo thêm Camera/Listener trùng chức năng.

Với các thiết kế đặc biệt (Camera stack, split screen, UI camera), có thể cần nhiều Camera; khi đó phải có quy tắc render và AudioListener rõ ràng, thay vì cấm tuyệt đối nhiều Camera.

### 12.4. Additive Scene đã tải nhưng GameObject mới xuất hiện sai chỗ

Nguyên nhân thường là **Scene active** không như dự kiến. Với GameObject mới không có parent, Unity thường đưa nó vào Scene active. Đặt Scene active đúng lúc qua `SetActiveScene` hoặc tạo/gắn parent theo kiến trúc. Nếu cần chuyển một root GameObject sang Scene đã tải khác ở runtime, Unity có API `SceneManager.MoveGameObjectToScene`, nhưng phải tuân thủ điều kiện của API và kiểm tra cấu trúc cha–con.

### 12.5. UI không đọc được Player sau khi tải additive

Scene được tải không đồng nghĩa Unity tự nối tham chiếu xuyên Scene. Hãy xác nhận:

- World Scene đã tải và Player/dịch vụ trạng thái đã được tạo chưa?
- UI binding có chạy **sau** khi đối tượng nguồn tồn tại không?
- UI có đăng ký sự kiện đúng và hủy đăng ký khi unload không?
- Có script nào giữ tham chiếu Player cũ sau khi đổi Level không?

Tốt hơn là phân định rõ **một điểm kết nối runtime** chịu trách nhiệm liên kết World và UI, thay vì mỗi UI element tự tìm GameObject theo tên.

## 13. Khi nào dùng Single, Additive và tải theo khu vực?

| Cách tổ chức/tải | Phù hợp với | Điều cần kiểm soát |
| --- | --- | --- |
| **LoadSceneMode.Single** | Chuyển từ Menu sang Level mới khi không cần giữ các Scene cũ theo mô hình thông thường. | Đối tượng/Scene hiện tại có thể bị unload; cần giữ dịch vụ xuyên Scene nếu cần. |
| **LoadSceneMode.Additive** | Ghép World, UI, Lighting hoặc khu vực thành các Scene cùng tồn tại. | Scene active, tham chiếu runtime, tài nguyên, thứ tự tải/unload và hệ thống trùng lặp. |
| **Additive streaming theo khu vực** | Thế giới lớn chia khu vực tải gần người chơi. | Điểm chuyển vùng, bộ nhớ, collider/navmesh, ánh sáng và dữ liệu qua ranh giới. |
| **Prefab tạo tại runtime** | Vật thể lặp như đạn, NPC, hiệu ứng, vật phẩm. | Quyền sở hữu instance, pool, tài nguyên và trạng thái reset. |

Scene additive giúp chia nội dung và vòng đời, nhưng **không tự động là hệ thống streaming hoàn chỉnh**. Khi cần phát hành trên thiết bị đích, phải theo dõi thời gian tải, bộ nhớ, khả năng hủy tải và chi phí kết hợp các Scene.

Khi unload một Scene additive bằng `SceneManager.UnloadSceneAsync`, Unity hủy các GameObject thuộc Scene đó theo cơ chế của nó. Việc unload Scene **không nhất thiết lập tức giải phóng mọi Asset được nạp**; quản lý tài nguyên còn liên quan tới tham chiếu đang tồn tại, Resource/Addressables và cơ chế dọn Asset không còn dùng. Không nên tải/unload Scene liên tục trong cùng frame nếu chưa đo chi phí thực tế.

## 14. Bài tập tình huống: nhóm bốn người cùng làm một Level

**Đề bài** (hãy tự xử lý trước khi xem gợi ý):

Một nhóm gồm:

- **An:** thiết kế địa hình, các cổng và điểm spawn.
- **Bình:** thiết kế giao diện HP, điểm và nút Pause.
- **Chi:** viết hệ thống kẻ địch, đạn và Prefab của chúng.
- **Dũng:** tích hợp Scene, viết luồng chuyển từ Menu sang Level01 và chuẩn bị build.

Hiện tất cả cùng sửa `Level01.unity`. Mỗi lần merge thường xung đột và đôi lúc mất Material hoặc script reference. Nhóm đang cân nhắc dùng `Level01_World`, `Level01_UI` và `Bootstrap`.

Hãy trả lời:

1. Nên giao Scene/Prefab nào cho từng người? Ai phụ trách danh sách Scene được build?
2. Khi Chi sửa `EnemyGrunt.prefab`, làm sao An tiếp tục đặt Prefab instance trong World mà ít xung đột?
3. UI của Bình cần dữ liệu HP từ Player ở World; nên kết nối bằng cách nào?
4. Khi Git conflict trong `Level01_World.unity`, vì sao không chỉ chọn toàn bộ một phía?
5. Dũng cần kiểm tra tối thiểu những gì trước khi xác nhận Level tích hợp hoàn chỉnh?

### Tự đối chiếu

1. **Phân công:** An phụ trách `Level01_World.unity` và các Prefab môi trường thuộc phạm vi; Bình phụ trách `Level01_UI.unity` và Prefab UI; Chi phụ trách `EnemyGrunt.prefab`, Prefab đạn, mã Gameplay và giao diện dữ liệu được thống nhất; Dũng phụ trách `Bootstrap.unity`, Scene loader và cấu hình build/profile. Khi thay đổi chéo các tệp, nhóm trao đổi trước và review theo trách nhiệm.
2. **Prefab:** Chi sửa và commit Prefab Asset cùng `.meta`/Asset phụ thuộc nếu có; An đặt các instance và cấu hình override mang tính bố trí trong World. Trước khi Apply vào Prefab gốc, kiểm tra ảnh hưởng tới những Scene khác.
3. **Binding:** Chọn cơ chế runtime qua event/dịch vụ hoặc một thành phần tích hợp truyền tham chiếu sau khi World và UI tải xong. Hủy subscription khi UI/World unload; tránh phụ thuộc vào kéo tham chiếu xuyên Scene.
4. **Merge:** hai phía có thể chứa thay đổi hợp lệ ở các GameObject/Component khác nhau; chọn nguyên một phía sẽ bỏ thay đổi còn lại. Cần hiểu ý định, giải quyết conflict và xác minh lại trong Unity.
5. **Tích hợp:** kiểm tra ba Scene trong danh sách build; chạy từ Bootstrap; quan sát World + UI cùng hiển thị; bảo đảm chỉ có những Camera/EventSystem/AudioListener cần thiết; kiểm tra Console không lỗi thiếu Asset/script; thử luồng gameplay và nếu chuẩn bị phát hành thì kiểm tra hiệu năng trên thiết bị đích.

## 15. Checklist khi giao một Scene cho đồng đội

- [ ] Scene nằm đúng thư mục, có tên dễ nhận biết và không trùng tên gây nhập nhằng.
- [ ] GameObject và Component thuộc đúng **Scene** theo phân công.
- [ ] Prefab gốc và override trên instance được sử dụng có chủ đích.
- [ ] Asset mới có đầy đủ `.meta`, script và dependency cần thiết.
- [ ] Không có tham chiếu Inspector xuyên Scene bị giả định là sẽ tự lưu/tự kết nối.
- [ ] Mọi giao tiếp giữa các Scene có hợp đồng runtime và thời điểm binding rõ ràng.
- [ ] Không sinh Camera/AudioListener/EventSystem trùng trái với kiến trúc.
- [ ] Tệp thay đổi đã được kiểm tra qua Source Control; các thay đổi ngoài phạm vi được trao đổi.
- [ ] Scene mở riêng được khi phù hợp, và Scene tích hợp chạy đúng từ Bootstrap.
- [ ] Build Profile/Scenes In Build và cấu hình package chung được kiểm tra.
- [ ] Console không báo Missing Script/Asset/Reference; các hành vi chính đã chạy thử.
- [ ] Các thay đổi ảnh hưởng tải Scene, ánh sáng hoặc bộ nhớ đã được đánh giá trên thiết bị đích khi cần.

## 16. Ghi nhớ

Tổ chức Scene để nhiều người cộng tác là việc **thiết kế ranh giới sở hữu và quy trình tích hợp**, không chỉ tạo thêm nhiều tệp `.unity`. Scene lưu bố cục/vòng đời của một phần trò chơi; Prefab giúp tái sử dụng mẫu; Git và tệp `.meta` giữ lịch sử cùng các tham chiếu; Multi-Scene Editing cho phép xem chung trong Editor; tải additive kết hợp các phần trong runtime.

Khi nhóm thống nhất **ai sửa Scene nào, ai sở hữu Prefab/Asset chung, dữ liệu đi qua ranh giới Scene ra sao và cách kiểm thử từ một điểm khởi động**, mỗi thành viên có thể tiến triển tương đối độc lập mà vẫn tạo thành một trò chơi Unity nhất quán. Quy trình này cũng là nền tảng để cộng tác hiệu quả với hệ thống vật lý, hình ảnh, âm thanh, quản lý tài nguyên và tối ưu hiệu năng trên thiết bị đích.
