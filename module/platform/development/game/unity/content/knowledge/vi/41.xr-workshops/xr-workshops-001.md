# Chuẩn bị dự án XR với XR Plug-in Management và kiểm tra tương thích XR Interaction Toolkit, AR Foundation cùng thiết bị đích

## Mục tiêu học tập

Trong **GAME_UNITY**, phát triển và phát hành game bằng Unity gồm tổ chức scene, GameObject, prefab, lập trình C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đánh giá hiệu năng trên thiết bị đích. Khi mở rộng sang **XR (Extended Reality)**, cần bổ sung một tầng quan trọng: **đúng runtime, đúng thiết bị, đúng nhà cung cấp subsystem và đúng package**. Một scene có camera, controller và nút bấm vẫn có thể không hoạt động khi cài lên kính VR hoặc điện thoại hỗ trợ AR.

Bài thuộc chương **Thực hành XR**, hướng dẫn một quy trình có thể lặp lại: chuẩn bị project, chọn nhà cung cấp qua **XR Plug-in Management**, cấu hình **XR Interaction Toolkit (XRI)** cho tương tác, cấu hình **AR Foundation** cho AR di động, xác nhận **đường đi của input/tracking/camera**, rồi kiểm thử trên thiết bị đích.

Kết thúc bài, bạn có thể:

1. Phân biệt vai trò của **XR Plug-in Management**, **OpenXR**, **XR Interaction Toolkit**, **AR Foundation**, **XR Core Utilities** và provider **ARCore/ARKit**.
2. Chọn nhánh dự án đúng cho **VR standalone/PC VR**, **AR Android**, **AR iOS** hoặc giải pháp MR dựa trên khả năng thiết bị.
3. Tạo **ma trận tương thích Unity Editor – packages – build target – XR runtime/provider – thiết bị**, không chọn version chỉ vì “mới nhất”.
4. Cấu hình XR loaders theo **đúng platform tab** và kiểm tra **Project Validation** trước khi build.
5. Thiết lập **XR Origin**, camera, input actions và tương tác XRI ở nhánh VR.
6. Thiết lập **AR Session**, XR Origin (AR), AR Camera Manager/Background, Plane Manager và Raycast Manager ở nhánh AR.
7. Dùng hai ví dụ C# để kiểm tra **XR loader/subsystems** và **AR Session state**; chạy một phép thử đặt vật thể AR đơn giản.
8. Xử lý những lỗi phổ biến: chạy Editor nhưng không chạy thiết bị, tracking thiếu, controller không nhận, camera AR đen hoặc provider không tải.
9. Đo độ ổn định frame time, nguồn điện/nhiệt và các yêu cầu về trải nghiệm XR.
10. Thực hiện bộ test nghiệm thu và bài tập có đáp án trước khi bắt đầu viết gameplay phức tạp.

**Phạm vi:** bài nói về **thiết lập project và kiểm tra tương thích**, không phải giáo trình đầy đủ về thiết kế tương tác VR, SLAM, dựng ánh sáng hay thuật toán nhận diện môi trường. Tên menu, version range và một số API của các package XR có thể khác giữa các bản Unity; luôn đối chiếu **tài liệu đúng phiên bản đang cài**.

## 1. Bản đồ hệ sinh thái XR trong Unity

**XR** là tên chung cho nhiều trải nghiệm, nhưng yêu cầu thiết bị và đường rendering/tracking không giống nhau.

| Loại trải nghiệm | Thông tin cần có | Ví dụ tính năng |
| --- | --- | --- |
| **VR** | Headset pose, stereo rendering, controllers hoặc hands | Di chuyển, cầm vật, UI trong không gian 3D |
| **AR di động** | Camera thật, motion tracking, plane/raycast/anchors do provider hỗ trợ | Đặt mô hình trên sàn qua điện thoại |
| **MR/passthrough** | Tracking và hiển thị môi trường qua camera/optical display, API theo thiết bị | Vật ảo tương tác với không gian thật |
| **XR Simulation** | Mô phỏng một phần input/tracking trong Editor | Lặp lại logic trước khi có thiết bị, không thay device test |

### Vai trò các thành phần

| Thành phần | Làm gì? | Không tự làm gì? |
| --- | --- | --- |
| **XR Plug-in Management** | Quản lý, khởi tạo và chọn **XR provider/loader** theo build target | Không tự tạo ray interaction, gameplay hoặc UI |
| **OpenXR Plugin** | Tích hợp Unity với runtime OpenXR trên platform/runtime phù hợp | Không đảm bảo mọi extension có trên mọi kính |
| **XR Interaction Toolkit (XRI)** | Hệ interaction, interactor/interactable, locomotion và action-based workflow | Không phải driver headset hay AR tracking provider |
| **XR Core Utilities** | Các tiện ích nền, trong đó có **XR Origin** trong những version tương ứng | Không tự cung cấp runtime thiết bị |
| **AR Foundation** | API/MonoBehaviours cấp cao thống nhất nhiều loại AR subsystems | Không tự cung cấp tracking nếu thiếu ARCore/ARKit hoặc provider thích hợp |
| **Google ARCore XR Plugin** | Provider AR cho Android được hỗ trợ | Không làm ARKit hoạt động trên iOS |
| **Apple ARKit XR Plugin** | Provider AR cho iOS được hỗ trợ | Không làm ARCore hoạt động trên Android |
| **Input System** | Actions, bindings và tín hiệu thiết bị đầu vào | Không tự khởi động OpenXR runtime |
| **Unity render pipeline** | Vẽ scene, shader, lighting, postprocess | Không tự giải quyết tracking, quyền camera hay thiết bị thiếu cảm biến |

**Lỗi kiến trúc thường gặp:** cài **XRI** rồi nghĩ VR headset sẽ được Unity nhận tự động, hoặc cài **AR Foundation** rồi nghĩ mọi điện thoại đều có plane detection. Package giao diện tương tác, API dùng chung và provider phần cứng là **những lớp khác nhau**.

```mermaid
flowchart TD
    A["Scene / Gameplay / UI / C#"] --> B["XR Interaction Toolkit hoặc AR Foundation"]
    B --> C["XR Origin, Input System, AR Managers"]
    C --> D["XR Plug-in Management và XR Subsystems"]
    D --> E{"Build target / runtime"}
    E --> F["OpenXR runtime + headset phù hợp"]
    E --> G["ARCore provider + Android AR device"]
    E --> H["ARKit provider + iOS AR device"]
    F --> I["Kiểm thử tracking/input/render"]
    G --> J["Kiểm thử camera/AR session/planes"]
    H --> J
```

Sơ đồ là mô hình thành phần, **không phải cây phụ thuộc package cố định**. Ví dụ có những workflow AR Foundation không dùng XRI, và việc XR camera rendering ở một nền tảng AR không nhất thiết tạo XRDisplaySubsystem tương tự VR.

## 2. Chọn đúng nhánh thử nghiệm trước khi tạo scene

Đừng bật mọi loader chỉ để “tăng cơ hội tương thích”. Hãy chọn một **mục tiêu triển khai cụ thể**, rồi tạo cấu hình có thể kiểm chứng.

| Nhánh lab | Build target thường gặp | Provider định hướng | Gói gameplay chính | Thử nghiệm đầu tiên |
| --- | --- | --- | --- | --- |
| **VR trên PC** | PC desktop phù hợp runtime | OpenXR | XRI + Input System | HMD pose, controller rays và nút |
| **VR standalone** | Thường là Android trên headset hỗ trợ | OpenXR và extension/vendor support tương ứng | XRI + Input System | Render stereo, input, tracking, frame time |
| **AR trên điện thoại Android** | Android | ARCore XR Plugin | AR Foundation | AR Session tracking, camera background, plane raycast |
| **AR trên iPhone/iPad** | iOS | ARKit XR Plugin | AR Foundation | Camera permission, session tracking, plane raycast |
| **MR/passthrough** | Theo headset và vendor runtime | OpenXR + extension hoặc provider được hỗ trợ | XRI và API MR thích hợp | Passthrough, permissions, capability thật |
| **AR giả lập trong Editor** | Editor | XR Simulation khi workflow hỗ trợ | AR Foundation + simulation tooling | Logic AR; **chưa đạt kiểm thử thiết bị** |

### Các quyết định sớm cần ghi lại

- **Ứng dụng nào sẽ phát hành?** VR thuần, AR di động, MR hay nhiều bản build?
- **Thiết bị đích cụ thể là gì?** Nhà sản xuất, dòng máy/headset, OS, runtime, graphics API.
- **Đường điều khiển nào có thật?** Controller, hand tracking, touchscreen hoặc eye tracking.
- **Render pipeline nào phù hợp?** Built-in, URP hoặc HDRP theo **platform/runtime và khả năng package**; trên mobile thường cần profile chặt GPU.
- **Tính năng nào bắt buộc?** Plane detection, depth occlusion, passthrough, anchors, eye tracking, scene mesh; không thể suy từ nhãn “AR/VR supported”.

**Không hứa một project chạy nguyên xi ở mọi thiết bị XR.** Có thể dùng chung code và asset, nhưng loader, graphics API, manifest, shader và các capability thường phải cấu hình/kiểm thử theo target.

## 3. Ma trận tương thích: Unity, package, provider, device

### “Tương thích” có nhiều tầng

1. **Unity Editor ↔ package:** package version có được nhà cung cấp hỗ trợ với Editor/API/runtime hiện tại không?
2. **Package ↔ package:** các phiên bản XRI, AR Foundation, XR Core Utilities, Input System, OpenXR hoặc ARCore/ARKit có dependencies/API phù hợp không?
3. **Provider ↔ build platform:** plugin loader có được hỗ trợ cho **Android/iOS/PC target** đã chọn không?
4. **Runtime ↔ hardware:** thiết bị thật có runtime/camera/cảm biến/controller/profile theo yêu cầu không?
5. **Scene ↔ capability:** code có sử dụng tính năng như depth/planes/hand tracking chỉ khi provider thật hỗ trợ không?
6. **Graphics ↔ target:** shader, graphics API, stereo mode và render pipeline có chạy ổn trên GPU mục tiêu không?

### Bảng khóa thông tin dự án

Ghi bảng này **trước khi thêm gameplay**. Cột version cần điền từ **Package Manager, Player Settings và thiết bị thực**, không dùng con số ví dụ làm tiêu chuẩn.

| Mục | VR standalone | Android AR | iOS AR |
| --- | --- | --- | --- |
| Unity Editor (phiên bản cụ thể) | Điền thực tế | Điền thực tế | Điền thực tế |
| Render pipeline và phiên bản | Điền | Điền | Điền |
| XR Plug-in Management | Điền | Điền | Điền |
| OpenXR Plugin | Điền nếu dùng | Thường không phải provider mobile AR mặc định | Thường không phải provider mobile AR mặc định |
| XR Interaction Toolkit | Điền nếu dùng | Chỉ điền nếu thiết kế thực sự dùng | Chỉ điền nếu thiết kế thực sự dùng |
| Input System | Điền | Điền nếu cần | Điền nếu cần |
| AR Foundation | Không bắt buộc cho VR thuần | Điền | Điền |
| ARCore XR Plugin | Không mặc định dùng | Điền | Không áp dụng |
| ARKit XR Plugin | Không áp dụng | Không áp dụng | Điền |
| Thiết bị/OS/runtime | Tên thực | Tên thực, ARCore support | Tên thực, ARKit support |
| Graphics API | Kiểm chứng | Kiểm chứng | Kiểm chứng |
| Quyền camera/hand tracking | Theo tính năng | Camera | Camera, usage description |
| Test build ID | Ghi | Ghi | Ghi |

**Một phiên bản package cùng số major không phải bằng chứng tương thích.** Ví dụ XRI và AR Foundation không có quy tắc chung “hai package bắt buộc cùng số major”. Dùng bảng **supported versions**, **Dependencies**, **Project Validation** và release notes của đúng phiên bản; khi nâng cấp, nâng theo một kế hoạch có kiểm thử.

### Quy trình kiểm tra package

1. Mở **Window > Package Manager**; xem package đã cài, phiên bản và nguồn chính thức.
2. Kiểm tra **minimum/supported Editor version** trong documentation của package.
3. Kiểm tra dependencies được resolver cài kèm, đặc biệt `XR Core Utilities` và `Input System` nếu workflow yêu cầu.
4. Không cố ép một dependency xuống phiên bản không được hỗ trợ chỉ để qua lỗi compile.
5. Nếu cần đồng thời VR và AR, xác định cấu hình **theo build target/scene**, không chạy tất cả manager/provider vô điều kiện.
6. Ghi lại những package được dùng thực và version đã kiểm chứng trong hồ sơ build/release.
7. Chỉ nâng package từng nhóm có liên quan, kiểm tra breaking changes trong component, input action, RPC/plugin APIs, manifest và shader.

## 4. Chuẩn bị project: baseline sạch và cấu hình ổn định

Nên tạo **một nhánh thử nghiệm hoặc project trống** trước khi tích hợp vào scene gameplay lớn. Làm như vậy sẽ xác định lỗi do XR setup hay do script/asset cũ.

### Các bước

1. Chọn một **phiên bản Unity ổn định được package và target xác nhận hỗ trợ**. Không chọn dựa riêng vào nhãn LTS/mới nhất.
2. Tạo project 3D với pipeline có căn cứ cho target; lưu một scene **XRBootstrapLab** nhỏ.
3. Trong Unity Hub/installation, bảo đảm có **build support module** cho Android/iOS/desktop cần dùng. iOS thường cần quy trình xuất Xcode và ký app trên môi trường Apple được hỗ trợ.
4. Chọn **build target thực** trong Build Profiles/Build Settings tùy Unity version. Plugin tabs và Player Settings có thể chỉ khác sau khi chuyển target.
5. Mở **Project Settings > Player**; kiểm tra scripting backend, architecture, graphics API, permission settings và input handling theo yêu cầu target/provider.
6. Tạo cảnh baseline chỉ có XR Origin/AR Session thích hợp và một vài primitive; **không nhập ngay texture 4K, heavy shader hay VFX**.
7. Cài các package cần dùng trong **Package Manager**, để dependency resolver giải quyết dependency được công bố.
8. Bật đúng provider trong **XR Plug-in Management** cho platform mục tiêu.
9. Xem **Project Validation** của provider và package, xử lý theo nguyên nhân.
10. Tạo một **Development Build** đầu tiên; kiểm tra khởi động thiết bị/tracking trước khi thêm interaction complexity.

### Không trộn nhiều hệ input tùy ý

XRI trong các workflow action-based thường sử dụng **Input System** và `Input Actions`. Nếu project còn dùng legacy Input Manager, chọn **Active Input Handling** phù hợp package/version và hiểu tác động đến code gameplay cũ. Chuyển sang Input System mới có thể yêu cầu **restart Editor** hoặc cập nhật event bindings.

**Không nhầm:** việc thấy controller trong Device Simulator/Input Debugger **không chứng minh** action references trong scene đã bind đúng hoặc OpenXR interaction profile của thiết bị được bật.

## 5. Cấu hình XR Plug-in Management theo platform

XR Plug-in Management chịu trách nhiệm cấu hình **XR provider loaders** theo build target. Cài một package provider chưa đủ; cần bật loader phù hợp và bảo đảm initialization được thiết lập.

### Quy trình chung

1. Cài package **XR Plug-in Management** trong Package Manager.
2. Mở **Project Settings > XR Plug-in Management** (vị trí/tên tab có thể khác theo version).
3. Chọn **tab platform thực**: PC desktop, Android hoặc iOS.
4. Bật **plugin/provider phù hợp** cho nhánh đã chọn.
5. Xem các trang cài đặt cụ thể của provider như **OpenXR** hoặc **ARCore/ARKit**.
6. Chạy **Project Validation**/các công cụ validation có trong bản package.
7. Đọc **từng lỗi/cảnh báo**, chỉ áp dụng Auto Fix khi hiểu thay đổi Player Settings/manifest/graphics API.
8. Build lên thiết bị và xác nhận provider thật được khởi tạo.

### Sơ đồ lựa chọn loader

```text
ProjectSettings / XR Plug-in Management
│
├── PC build target
│   └── OpenXR loader (nếu runtime/headset hỗ trợ)
│
├── Android build target
│   ├── VR standalone → OpenXR loader theo headset
│   └── AR mobile → ARCore loader theo device
│
└── iOS build target
    └── AR mobile → ARKit loader theo device
```

**Cùng Android không có nghĩa bật ARCore và OpenXR đồng thời là tốt nhất.** VR standalone và AR điện thoại có quy trình khởi tạo/tracking rất khác. Nếu sản phẩm thật muốn hỗ trợ cả hai trên Android, hãy dùng **build profiles/cấu hình rõ ràng**, kiểm thử loader được chọn và không dựa vào thứ tự ưu tiên ngẫu nhiên của nhiều loader.

### Automatic và manual XR initialization

Ở một số cấu hình, XR Plug-in Management có **Initialize XR on Startup** hoặc workflow initialization thủ công. Khi tự quản lý:

- Phải khởi tạo loader/subsystems theo API và lifecycle chính xác của phiên bản.
- Không truy vấn camera/headset trước khi initialization đã hoàn tất rồi kết luận “thiết bị thiếu”.
- Không cố init đồng thời hai loader khi hệ chỉ được thiết kế chạy một provider.
- Khi shutdown/reload, dừng/deinitialize đúng thứ tự để tránh subsystem còn sống.

**Bài lab dùng automatic initialization khi có thể**, và đọc trạng thái runtime sau startup. Một script tự bật XR khi không hiểu rõ lifecycle dễ gây lỗi khác khó chẩn đoán.

## 6. Nhánh VR: OpenXR và xác nhận runtime headset

**OpenXR** là tiêu chuẩn API nhằm tạo đường tích hợp với runtime của thiết bị tương thích; Unity OpenXR Plugin cung cấp loader và cấu hình cần thiết. Nó không bảo đảm mọi thiết bị XR cung cấp **cùng input profiles, hand tracking, passthrough hoặc extension**.

### Các bước cho VR

1. Chọn build target được headset/runtime hỗ trợ.
2. Cài **OpenXR Plugin** và bật loader tương ứng trong XR Plug-in Management.
3. Mở trang **OpenXR settings**; chọn những **interaction profiles/features** được runtime và thiết bị đích hỗ trợ.
4. Kiểm tra **Project Validation**: có lỗi action maps, graphics API, architecture hoặc runtime feature không?
5. Cài **XR Interaction Toolkit** và **Input System** theo tập version tương thích.
6. Tạo một **XR Origin** dành cho VR và Main Camera đúng hierarchy theo template/version.
7. Thiết lập input actions, controllers/hands theo tính năng thực có; thử pose, buttons và controller rays.
8. Build lên headset/PC runtime thật; kiểm tra **HMD tracking, stereo image và input**.
9. Di chuyển/rung đầu, thử recenter/tracking origin và app suspend/resume.
10. Sau khi baseline đạt, mới thêm locomotion, grab, teleports, UI và scene assets phức tạp.

### Interaction profile không đồng nghĩa controller đã hoạt động

OpenXR có nhiều interaction profiles/extension; một thiết bị có thể báo pose nhưng thiếu các bindings bạn muốn. Nếu tay/controller xuất hiện mà trigger không hoạt động:

- OpenXR profile của controller đã được chọn/chấp nhận chưa?
- Input System có action assets đang enable không?
- XRI action references có trỏ đúng action map không?
- Có thiết bị thật nào cung cấp action đó không?
- Controller bindings dùng path nào, phiên bản Starter Assets có phù hợp package không?

**Đừng sửa bằng cách hardcode tên model controller nếu không cần.** Một abstraction bằng actions/profiles thường dễ hỗ trợ thiết bị hơn, nhưng feature đặc thù vẫn cần integration của nhà sản xuất.

## 7. XR Origin trong VR: hierarchy, tracking và tương tác

XR Origin là điểm gốc để chuyển tọa độ tracking thành tọa độ Unity world. Trong các version khác nhau, UI tạo prefab/hierarchy có thể có tên khác (XR Rig cũ, XR Origin, XR Origin VR...); hãy làm theo mẫu đúng package version.

Một hierarchy tư duy:

```text
VR XR Origin
├── Camera Offset / Tracking Origin
│   ├── Main Camera (HMD pose)
│   ├── Left Controller / Hand representation
│   └── Right Controller / Hand representation
└── Locomotion / character components tùy thiết kế

Scene
├── XR Interaction Manager
├── Interactable test cube
└── World-space UI (nếu cần)
```

### Ba ràng buộc quan trọng

**1. Đừng sửa head pose trực tiếp để di chuyển người chơi.** Camera HMD thường được tracking system cập nhật. Locomotion nên đổi **XR Origin/rig root hoặc locomotion rig theo cơ chế phù hợp**, tránh fighting với headset pose.

**2. Chọn tracking origin có chủ đích.** `Floor` và `Device` tracking origin modes có khác biệt về chiều cao/căn gốc; availability thay đổi theo runtime. Test đứng/ngồi và recenter trước khi dùng mức camera cao giả định cố định.

**3. Quy mô world phải nhất quán.** Trong nhiều project XR, **1 Unity unit ≈ 1 mét** là quy ước hữu ích cho cảm giác khoảng cách và interaction. Scaling cả XR Origin sai cách có thể gây sai reach distance, physics interaction và cảm giác không thoải mái.

### Quy trình interaction khởi đầu

1. Thêm một **XR Interaction Manager** khi workflow XRI của version yêu cầu.
2. Thêm **XR Grab Interactable** vào một cube có Collider/Rigidbody theo hướng dẫn XRI.
3. Tạo **XR Direct Interactor** hoặc **XR Ray Interactor** phù hợp controller/hands.
4. Gán **Input Action references** tương ứng: pose, select, activate, UI actions theo starter assets/version.
5. Enable input action asset theo quy trình của scene/template; kiểm tra action maps không bị vô hiệu hóa.
6. Nhìn cube, dùng input grab. Theo dõi object ownership của interaction/physics, không chỉ hiệu ứng highlight.
7. Test controller mất tracking, đổi hand/controller và tạm dừng ứng dụng.

Một hiện tượng **ray xuất hiện nhưng không select được** có thể do: thiếu interactor-interactable matching, interaction layer mask, collider, action binding hoặc input action chưa enabled. Đây là lỗi **cấu hình interaction**, không nhất thiết là lỗi OpenXR loader.

## 8. Nhánh AR di động: AR Foundation và ARCore/ARKit

**AR Foundation** cung cấp API Unity ở tầng cao như **AR Session, AR Plane Manager, AR Raycast Manager, AR Camera Manager, AR Camera Background** và các manager khác. Để tracking thực sự hoạt động, cần **provider AR tương ứng** (thường ARCore trên Android hoặc ARKit trên iOS) và **thiết bị hỗ trợ**.

### Chọn provider theo target

| Platform | Package provider hướng đến | Kiểm chứng cần thiết |
| --- | --- | --- |
| Android | **Google ARCore XR Plugin** | Thiết bị/OS được ARCore hỗ trợ, dịch vụ AR cần thiết, camera permission |
| iOS | **Apple ARKit XR Plugin** | Thiết bị/iOS hỗ trợ tính năng ARKit cần dùng, camera usage description |
| Editor | **XR Simulation** nếu project/version hỗ trợ | Chỉ là giả lập logic; không phải camera/tracking thật |
| VR headset | Theo runtime/vendor/OpenXR feature tương ứng | Không mặc định AR Foundation mobile scene hoạt động như MR passthrough |

Một số thiết bị có thể có tracking nhưng **không hỗ trợ depth, face tracking, body tracking, occlusion hoặc plane classification** theo cùng mức. “Chạy AR Foundation” không đồng nghĩa “mọi feature trong AR Foundation đều có provider”.

### Các package/manager tối thiểu

- `AR Foundation` cho logic AR chung.
- `Google ARCore XR Plugin` **hoặc** `Apple ARKit XR Plugin` theo target.
- `XR Plug-in Management` và loader được kích hoạt cho platform thích hợp.
- `XR Origin` theo workflow AR của version/project.
- `AR Session` để điều phối session.
- `AR Camera Manager` và `AR Camera Background` cho camera frame/background khi được provider hỗ trợ.
- `AR Plane Manager` nếu cần phát hiện mặt phẳng.
- `AR Raycast Manager` nếu cần kiểm tra hit trên trackables.

**Không cần cài XRI chỉ để đặt một cube bằng AR raycast trên màn hình**. Có thể dùng AR Foundation và UI thông thường. Nếu muốn chia sẻ mô hình tương tác hoặc dùng XRI AR features có hỗ trợ, phải đánh giá riêng khả năng tương thích và package examples của version.

## 9. Scene AR: AR Session, XR Origin và đặt vật thể thử nghiệm

Một scene AR cơ bản có thể được tổ chức:

```text
AR Scene
├── AR Session
├── XR Origin (AR)
│   ├── AR Camera
│   │   ├── Camera + pose tracking components
│   │   ├── AR Camera Manager
│   │   └── AR Camera Background
│   ├── AR Plane Manager
│   └── AR Raycast Manager
├── PlacementPreview/placed object prefab
└── Canvas (nút "Đặt vật thể")
```

**Hierarchy không phải quy định tuyệt đối**: một số version gắn AR managers ở XR Origin root, một số template sắp xếp khác. Quan trọng là chúng tham chiếu đúng session/camera/origin, không có hai AR Session hay hai XR Origin hoạt động ngoài ý định.

### Các bước lab

1. Chuyển build target sang Android hoặc iOS; chọn ARCore/ARKit loader tương ứng.
2. Cài AR Foundation cùng plugin provider đúng version; xử lý validation.
3. Tạo scene với `AR Session` và XR Origin (AR).
4. Gắn `AR Camera Manager` + `AR Camera Background` vào camera AR theo template của package.
5. Nếu muốn plane detection, thêm `AR Plane Manager`; gán plane prefab để nhìn thấy các plane trong lab nếu cần.
6. Thêm `AR Raycast Manager` để có phép raycast vào trackables.
7. Tạo một cube prefab nhỏ (chẳng hạn kích thước 0,15 m nếu 1 unit=1 m), có material dễ nhìn và shader được target hỗ trợ.
8. Tạo nút UI gọi hàm raycast **từ tâm màn hình** ở ví dụ mục 13.
9. Build trên điện thoại thật; cho camera nhìn mặt phẳng có texture/ánh sáng phù hợp, chờ session tracking và plane detection.
10. Chỉ sau khi đã thấy hit/placement đúng mới bổ sung anchors, persistence, occlusion và các tính năng nâng cao.

### Tracking và pose

AR tracking đến từ camera, IMU và provider. Không gán `transform.position =...` thủ công lên AR camera mỗi frame để “sửa lỗi tracking”; làm vậy sẽ tranh chấp với pose do subsystem cập nhật.

**Plane detection không đồng nghĩa môi trường đã được nhận diện ngay.** Người chơi cần chuyển camera qua vùng có đặc điểm thị giác; một mặt phẳng quá trơn, thiếu sáng hoặc lóa có thể gây tracking yếu. Kết quả phụ thuộc device/camera và điều kiện thực, không chỉ code.

## 10. Kiểm tra feature support: có subsystem chưa đủ

Một runtime có thể khởi tạo thành công nhưng **thiếu tính năng cụ thể** mà game yêu cầu.

| Tính năng | Cần provider/thiết bị | Nếu không có |
| --- | --- | --- |
| Head pose tracking | VR runtime + HMD | Không cho gameplay VR tiếp tục như thể tracking bình thường |
| Controller select/grab | Controller/hand interaction profiles + Input System/XRI | Hiển thị hướng dẫn thay thiết bị hoặc input fallback phù hợp |
| Hand tracking | Runtime/extension/permission và framework thực | Cho người dùng chuyển sang controller nếu game hỗ trợ |
| Eye tracking | Hardware/permission/extension chuyên biệt | Không tự suy từ OpenXR loader |
| AR plane detection | ARCore/ARKit provider có hỗ trợ, device camera/tracking | Trình bày UX khác; không tạo anchor tùy ý |
| AR raycast | Provider AR raycast và target trackable | Trả “chưa tìm thấy vị trí”, tránh instantiate tại gốc |
| AR depth/occlusion | Depth subsystem và thiết bị hỗ trợ | Tắt occlusion hoặc dùng fallback, không giả depth hợp lệ |
| Anchors/trackable persistence | API/feature theo provider và version | Không hứa vật thể luôn ở cùng tọa độ sau relocalization |
| Passthrough/MR scene mesh | XR runtime/vendor feature/permission | Không xem AR Camera Background là passthrough mặc định |
| Spatial audio/haptics | Audio/input subsystem/SDK theo thiết bị | Giảm chức năng có kiểm soát |

### Quy tắc feature gating

1. Trình bày **capability bắt buộc** ngay ở bước chọn thiết bị hoặc vào scene.
2. Đọc trạng thái/runtime bằng API được tài liệu hóa đúng package.
3. Chỉ bật manager/feature khi có provider tương ứng và đã xử lý permission.
4. Trong gameplay, luôn có đường xử lý khi provider mất tracking hoặc trả result rỗng.
5. Dùng fallback hợp lý hoặc từ chối feature với thông báo rõ nếu đó là yêu cầu không thể thiếu.
6. Kiểm thử tính năng trên **từng nhóm thiết bị**, không chỉ một mẫu máy.

**Đừng suy ra “AR Session Tracking” đồng nghĩa mọi ARPlane/Depth/Anchor feature đều hoạt động.** Session state là tín hiệu tổng quan; mỗi subsystem có capability/state riêng.

## 11. Android XR/AR: Build target, quyền và môi trường thiết bị

Một project có thể compile thành Android APK/AAB nhưng không chạy XR đúng. Nguyên nhân phổ biến là **sai graphics API, ABI, minimum OS/API level, runtime hoặc provider**.

### Checklist cho Android

1. **Unity build support:** Android SDK/NDK/JDK phù hợp bộ Unity Editor; kiểm tra build tools theo hệ cài đặt.
2. **Build Target:** Android được chọn trước khi chỉnh XR Plug-in Management Android tab.
3. **Architecture/Backend:** chọn ABI và scripting backend được headset/provider/app store hỗ trợ; nhiều workflow XR hiện đại yêu cầu ARM64/IL2CPP, nhưng phải xác minh theo target/version.
4. **Graphics API:** kiểm tra **Vulkan/OpenGLES** theo matrix thiết bị/URP/OpenXR/ARCore; không coi tất cả tính năng XR hoạt động ở mọi lựa chọn.
5. **XR loader:** OpenXR cho VR nếu target headset hỗ trợ; ARCore cho nhánh AR mobile.
6. **Input/Tracking features:** enable interaction profiles, features và permission phù hợp; một số SDK/vendor có setting riêng.
7. **Camera permission:** mobile AR cần truy cập camera; xử lý permission và trường hợp người dùng từ chối.
8. **AR availability:** thiết bị có thuộc nhóm hỗ trợ ARCore và dịch vụ/runtime cần thiết đã cài hay không?
9. **Manifest/Gradle:** khi Unity/plugin tạo manifest, kiểm tra merge conflicts, quyền và tính năng được khai báo. Không sửa manifest thủ công theo blog cũ nếu package hiện tại đã tự cấu hình đúng.
10. **Device deployment:** bật developer mode/USB debugging theo hướng dẫn thiết bị, cài build và xem log kiểm thử.
11. **Runtime diagnostics:** kiểm tra loader/subsystem và hành vi camera/tracking thực.
12. **Performance:** đo frame time/thermal sau một thời gian chạy, không chỉ một phút đầu.

### VR standalone khác điện thoại AR dù đều là Android

Cùng một target Android không có nghĩa cùng provider, camera mode hoặc permissions. Một thiết bị VR standalone có thể dùng OpenXR và vendor extensions; điện thoại AR thường dùng ARCore. Nếu muốn một repository phục vụ cả hai, có thể giữ **nhiều build profiles hoặc script cấu hình**, nhưng không bật cả hai loại scene/components cùng lúc mà không có lý do.

### Khi Android AR bị màn hình đen

Khoanh vùng theo thứ tự:

- Người dùng có cấp quyền camera cho app?
- `ARSession.state` là gì? Unsupported, CheckingAvailability, Ready hay Tracking?
- ARCore runtime/service và device support có thỏa yêu cầu?
- AR Camera Manager/Background có trên đúng Camera?
- Camera có phải camera đang render? Shader/material/URP feature có tương thích?
- Có một camera khác render đè màu nền hoặc postprocess không?
- Graphics API và provider runtime có thật được hỗ trợ?

Không kết luận “AR Foundation lỗi” chỉ vì camera background đen khi chưa có trạng thái/capture log.

## 12. iOS AR: ARKit và quy trình ký build

Với iOS AR, project cần **ARKit XR Plugin** tương thích AR Foundation/Unity; app thực thường được xuất thành project Xcode hoặc theo pipeline iOS của Unity và được ký theo yêu cầu Apple.

### Checklist

1. Chọn **iOS build target** và bật ARKit loader trong XR Plug-in Management iOS tab.
2. Xác minh phiên bản iOS, thiết bị/cảm biến và **tính năng ARKit thực sự hỗ trợ**; không dựa riêng vào tên model iPhone/iPad.
3. Cấu hình **camera usage description** và các quyền mà project thực sự yêu cầu. Ứng dụng cần thông báo lý do truy cập camera rõ ràng.
4. Kiểm tra Player Settings liên quan bundle identifier, signing, architecture và graphics API theo workflow hiện hành.
5. Export/build bằng công cụ iOS tương thích, xử lý errors của Xcode/signer, không nhầm lỗi signing với lỗi Unity AR runtime.
6. Cài lên thiết bị thật; cấp quyền camera.
7. Đọc `ARSession.state` và kiểm tra background, plane detection, raycast và tracking.
8. Thử denial permission, resume, camera interruption và thay đổi ánh sáng.
9. Kiểm thử orientation, screen safe areas và UX hướng dẫn quét môi trường.
10. Đo CPU/GPU, nhiệt và battery; AR camera cùng rendering 3D có thể tiêu tốn đáng kể điện năng.

**Không sử dụng AR Session chạy trong Unity Editor như bằng chứng thay cho thiết bị iOS.** Nếu có XR Simulation, đó là lớp hỗ trợ logic; khả năng camera, sensor fusion và performance chỉ xác minh được trên hardware.

## 13. C# lab: kiểm tra XR loader và subsystems khi chạy

Ví dụ này giúp xác nhận XR Plug-in Management có khởi tạo loader trong build hay không. Script dùng `UnityEngine.XR.Management` và các XR subsystem APIs nên cần **XR Plug-in Management** phù hợp.

Tạo `XRRuntimeHealthProbe.cs`:

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR;
using UnityEngine.XR.Management;

public sealed class XRRuntimeHealthProbe : MonoBehaviour
{
#if UNITY_EDITOR || DEVELOPMENT_BUILD
    [SerializeField, Min(0f)]
    private float waitAfterStartup = 0.5f;

    private IEnumerator Start()
    {
        // Chờ qua khởi động XR auto-initialization
        // để tránh kiểm tra khi loader chưa sẵn sàng.
        yield return new WaitForSecondsRealtime(
            waitAfterStartup);

        XRGeneralSettings settings =
            XRGeneralSettings.Instance;

        XRManagerSettings manager =
            settings != null ? settings.Manager : null;

        XRLoader loader =
            manager != null ? manager.activeLoader : null;

        Debug.Log(
            "[XR-LAB] Active loader = " +
            (loader != null ? loader.name : "(none)"),
            this);

        var displays = new List<XRDisplaySubsystem>();
        SubsystemManager.GetSubsystems(displays);

        foreach (XRDisplaySubsystem display in displays)
        {
            if (display == null) continue;

            Debug.Log(
                "[XR-LAB] Display running = " +
                display.running,
                this);
        }

        var inputs = new List<XRInputSubsystem>();
        SubsystemManager.GetSubsystems(inputs);

        foreach (XRInputSubsystem input in inputs)
        {
            if (input == null) continue;

            Debug.Log(
                "[XR-LAB] Input subsystem running = " +
                input.running,
                this);
        }

        var devices = new List<InputDevice>();
        InputDevices.GetDevices(devices);

        Debug.Log(
            "[XR-LAB] Input devices visible = " +
            devices.Count,
            this);

        // Không log serial number, token,
        // đường dẫn tài khoản hoặc device identity.
    }
#endif
}
```

### Cách sử dụng

1. Gắn script vào GameObject debug trong scene baseline.
2. Chạy **Editor hoặc Development Build** có log được kiểm soát.
3. Kiểm tra active loader. Khi project cần XR provider và automatic initialization, `(none)` là lý do để điều tra setup/runtime/target.
4. Với VR, kiểm tra các `XRDisplaySubsystem` và `XRInputSubsystem` đang chạy theo workflow.
5. Với AR mobile, **đừng coi không có XRDisplaySubsystem chạy như lỗi AR**: AR camera và tracking có các AR-specific subsystems; hãy đọc trạng thái `ARSession` ở mục 14.
6. Xác nhận chức năng thực: thấy stereo/head pose/controller input hoặc AR camera/plane; **một dòng log loader không chứng minh tính năng đã sẵn sàng**.
7. Chỉ bật log chẩn đoán cho QA và kiểm soát dữ liệu thu thập; không spam mỗi frame.

### Giới hạn của script

- Đợi 0,5 giây là **thời điểm kiểm tra minh họa**, không bảo đảm mọi runtime đã khởi tạo xong. Nếu dùng manual initialization, phải đợi đúng completion/state.
- Không tự khởi động provider, không chọn OpenXR/ARCore/ARKit và không sửa Player Settings.
- `GetDevices` chỉ liệt kê input devices Unity thấy tại thời điểm gọi, **không bảo đảm mọi action binding hoạt động**.
- Một loader có thể được tạo nhưng camera chưa tracking do permission, sensor hoặc OS runtime.
- Bản Release không chạy logic debug theo compile guards, tránh thu log không cần thiết; class vẫn tồn tại nếu component nằm trong scene.

## 14. C# lab: theo dõi AR Session và thử đặt cube lên mặt phẳng

Đoạn đầu sử dụng **AR Foundation**, vì vậy chỉ thêm vào nhánh project/scene AR đã cài package tương thích.

### 14.1. Log AR Session state

Tạo `ARSessionStateProbe.cs`:

```csharp
using UnityEngine;
using UnityEngine.XR.ARFoundation;

public sealed class ARSessionStateProbe : MonoBehaviour
{
#if UNITY_EDITOR || DEVELOPMENT_BUILD
    private void OnEnable()
    {
        ARSession.stateChanged += HandleStateChanged;
        Debug.Log(
            "[AR-LAB] Current session = " +
            ARSession.state,
            this);
    }

    private void OnDisable()
    {
        ARSession.stateChanged -= HandleStateChanged;
    }

    private void HandleStateChanged(
        ARSessionStateChangedEventArgs args)
    {
        Debug.Log(
            "[AR-LAB] Session changed = " +
            args.state,
            this);
    }
#endif
}
```

Một số state thường gặp là `None`, `CheckingAvailability`, `Unsupported`, `Ready`, `SessionInitializing` và `SessionTracking` (tên/state set có thể khác theo package). **Ready** thể hiện AR khả dụng, **SessionTracking** mới biểu thị phiên đã tracking theo trạng thái được báo. Khi permission bị từ chối hoặc provider không có, cần UX giải thích thay vì khởi tạo vô hạn.

Không dùng log này để khẳng định **plane/depth/anchors** đã có: cần kiểm tra manager/subsystem và kết quả của từng feature.

### 14.2. Đặt object bằng nút UI ở tâm màn hình

Một ví dụ không cần legacy touch input: tạo nút uGUI `Place`, khi bấm sẽ raycast từ tâm màn hình tới plane mà AR Foundation đang phát hiện.

Tạo `ARCenterPlacementLab.cs`:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

public sealed class ARCenterPlacementLab : MonoBehaviour
{
    [SerializeField]
    private ARRaycastManager raycastManager;

    [SerializeField]
    private GameObject placementPrefab;

    private readonly List<ARRaycastHit> hits =
        new List<ARRaycastHit>();

    // Gọi bằng Button.onClick trong scene AR.
    public void TryPlaceAtCenter()
    {
        if (ARSession.state !=
            ARSessionState.SessionTracking)
        {
            Debug.Log(
                "AR session is not tracking yet.",
                this);
            return;
        }

        if (raycastManager == null ||
            placementPrefab == null)
        {
            Debug.LogWarning(
                "Missing AR raycast or prefab reference.",
                this);
            return;
        }

        Vector2 screenCenter = new Vector2(
            Screen.width * 0.5f,
            Screen.height * 0.5f);

        hits.Clear();

        bool found =
            raycastManager.Raycast(
                screenCenter,
                hits,
                TrackableType.PlaneWithinPolygon);

        if (!found || hits.Count == 0)
        {
            Debug.Log(
                "No tracked plane at screen center.",
                this);
            return;
        }

        Pose pose = hits[0].pose;

        Instantiate(
            placementPrefab,
            pose.position,
            pose.rotation);
    }
}
```

### Thiết lập lab

1. Gắn `ARSessionStateProbe` vào GameObject debug.
2. Gắn `ARCenterPlacementLab` vào GameObject điều phối.
3. Tham chiếu `ARRaycastManager` của AR Origin và prefab cube trong Inspector.
4. Gắn `TryPlaceAtCenter()` vào sự kiện `onClick` của nút.
5. Build lên thiết bị Android ARCore hoặc iOS ARKit được hỗ trợ.
6. Cấp quyền camera, di chuyển thiết bị nhẹ nhàng để có tracking/plane.
7. Đưa tâm màn hình tới mặt phẳng đã tìm thấy, bấm Place và kiểm tra cube xuất hiện tại pose trả về.
8. Thử khi chưa có tracking, khi không có plane và khi camera bị che: code phải **trả về an toàn, không tạo object tại (0,0,0)**.

### Những điều ví dụ chưa cam kết

- Vật thể được `Instantiate` vào world Unity; **chưa được gắn AR anchor**. Sau relocalization/tracking reset, vị trí tương đối với môi trường có thể không ổn định theo yêu cầu sản phẩm. Muốn nội dung bám thế giới thật lâu dài, dùng **AR Anchor workflow thích hợp của package/version/provider**, kiểm thử với device.
- Plane detection có thể nhận nhiều mặt phẳng; sample chỉ lấy **hit đầu tiên** theo kết quả raycast, không đánh giá semantics/surface safety.
- Đây là **local placement**, chưa có network sync/multiplayer.
- Không xử lý orientation, scale, occlusion, light estimation hay persistence.
- Khi người dùng spam nút, nhiều object sẽ được tạo; gameplay thật cần quota/pooling và UX.
- Script dùng `ARRaycastManager` và namespace AR Foundation; **không thêm nguyên file vào project VR-only nếu chưa cài package**.

## 15. Xử lý sự cố: tìm lỗi ở tầng đúng

Dùng câu hỏi từ dưới lên: **device/runtime → provider → subsystem → scene → input/AR manager → rendering → gameplay**.

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra trực tiếp |
| --- | --- | --- |
| Cài package nhưng không có XR | Loader chưa bật ở đúng platform | XR Plug-in Management target tab |
| XR editor chạy nhưng build không có | Runtime/device/graphics API/architecture không phù hợp | Build target + thiết bị thật |
| OpenXR validation báo lỗi | Thiếu profile, API hoặc Player Setting | Xem từng rule, đọc tác động Auto Fix |
| Headset hiện hình nhưng pose không đổi | Tracking runtime/permission/origin sai | XR input subsystem, origin mode, HMD |
| Controller ray không xuất hiện | Input actions/interaction profile/reference sai | OpenXR features + XRI bindings |
| Ray có nhưng grab không được | Collider/layer/interactor/interactable/select action | XRI Interaction Manager và action maps |
| VR view sai cao độ | Device/Floor tracking origin hoặc rig offset | Recenter, XR Origin hierarchy |
| VR chóng mặt khi di chuyển | Artificial motion/low frame rate/head-camera conflict | Locomotion policy, stable frame time |
| AR Session Unsupported | Device/provider/OS/availability không đạt | ARCore/ARKit compatibility matrix |
| AR Camera bị đen | Permission, background component hoặc render pipeline | Camera grant, ARCameraBackground, graphics API |
| AR Session Tracking nhưng không có plane | Môi trường thiếu feature, plane manager hoặc provider | Plane Manager status, scene lighting |
| AR raycast không trúng | Không có plane dưới tâm, sai manager/trackable type | ARRaycastManager, debug plane visualization |
| Đặt cube rồi nó trôi | Tracking/relocalization, chưa anchor | AR anchors workflow và world tracking |
| AR shader hồng hoặc vật thể vô hình | Material/shader/URP không tương thích target | Device GPU và shader variant |
| Frame time tăng mạnh | Stereo rendering, transparency, shadow, postprocess | GPU Profiler, render scale, XR runtime |
| Trên iOS không thấy camera | Thiếu usage description/permission | Xcode settings và request permission |
| Android build không chạy | ABI/API level/manifest/provider mismatch | Build log, runtime logs, validation |
| Có XR loader nhưng chức năng không chạy | Subsystem/feature/permission chưa sẵn sàng | Probe + feature-specific checks |
| Khi resume bị mất tracking | OS suspend, runtime đổi trạng thái | Lifecycle handlers, reinitialize policy |
| Cùng project VR/AR xung đột | Cả hai loại loader/managers được dùng ngoài ý định | Platform configuration, scene bootstrap |

**Không sửa lỗi bằng cách cài hàng loạt mọi plugin XR.** Điều đó có thể làm package resolution, Player Settings và loader initialization khó kiểm soát hơn.

## 16. Đo hiệu năng và an toàn trải nghiệm XR

**XR rất nhạy cảm với frame time và chuyển động camera.** Ở VR, giật hình hoặc nhân tạo dịch chuyển đầu sai cách có thể gây khó chịu. Ở AR, camera background + 3D rendering + tracking làm tăng tải pin/nhiệt và memory bandwidth.

### Ngân sách frame theo refresh rate

| Nhịp mục tiêu | Thời gian một frame |
| --- | ---: |
| 30 Hz | \(1000/30 \approx 33{,}33\) ms |
| 60 Hz | \(1000/60 \approx 16{,}67\) ms |
| 72 Hz | \(1000/72 \approx 13{,}89\) ms |
| 90 Hz | \(1000/90 \approx 11{,}11\) ms |
| 120 Hz | \(1000/120 \approx 8{,}33\) ms |

Đây là **thời gian toàn frame**, không phải ngân sách chỉ dành cho C# hay GPU. Thiết bị XR có thể hỗ trợ nhiều chế độ refresh, reprojection hoặc adaptive rendering; không suy “mục tiêu 90 Hz” từ nhãn VR của thiết bị. Phải đo **runtime actual refresh và frame timing** theo API/công cụ tương thích.

### Bài toán pixel workload minh họa

Giả sử một kính VR render hai mắt, mỗi mắt **1.440 × 1.600 pixel**, ứng dụng muốn chạy **90 Hz**:

\[
N_{\text{pixel/frame}} =
2 \times 1440\times1600
=4\,608\,000
\]

\[
N_{\text{pixel/s}} =
4\,608\,000 \times90
=414\,720\,000
\]

Khoảng **414,72 triệu pixel danh nghĩa/giây** trước overdraw, shadows, postprocess, MSAA, render-scale/foveated rendering, lens distortion và các passes khác. Đây **không phải phép đo GPU time** hay kết luận shader phải xử lý đúng từng ấy fragments; nó giúp nhận diện vì sao XR cần ngân sách render cẩn thận.

### Những thứ nên đo

| Nhóm | Chỉ số | Dấu hiệu cần xem |
| --- | --- | --- |
| **CPU** | Main-thread frame time, scripts, physics, XR input/interaction | Chậm khi có nhiều interactables |
| **GPU** | Eye render passes, stereo mode, fill-rate, shadow/transparent | GPU-bound hoặc frame misses |
| **XR runtime** | Tracking/pose, dropped frames, reprojection, refresh | Head movement jitter, missed timing |
| **AR** | Camera frame, plane/raycast, session state, tracking quality | Kết quả AR không ổn định |
| **Memory/loading** | Texture/mesh usage, peak allocations, warm-up | App bị đóng khi vào scene |
| **Thermal/power** | Sau 10–20 phút trên mobile/standalone | FPS đầu tốt, sau đó throttle |
| **Input** | Controller availability, action latency, haptics khi hỗ trợ | Binding sai hoặc late interaction |

**Editor Profiler không thay phép đo trên device.** Với standalone VR, dùng công cụ hiệu năng do runtime/vendor cung cấp khi phù hợp. Với mobile AR, dùng Unity Profiler và công cụ hệ điều hành. Ghi rõ Development Build/Release, graphics API, thiết bị, refresh và version.

### Nguyên tắc an toàn trải nghiệm

- Tránh tự cập nhật HMD camera transform trái với tracking.
- Chọn locomotion, snap turn và comfort options theo loại trải nghiệm; không mặc định continuous motion cho tất cả.
- Test seated/standing, boundary/guardian, recenter và input loss.
- Với AR, cảnh báo người chơi **quan sát môi trường thật**, tránh thao tác khi di chuyển không an toàn và giữ nội dung không che kín toàn màn hình.
- Có thông báo rõ khi camera/tracking mất; không giữ một pose sai rồi tiếp tục tương tác như thật.
- Giữ world scale nhất quán, vật thể tương tác ở tầm với hợp lý và UI dễ đọc.

## 17. Quy trình nghiệm thu: từ project sạch tới thiết bị đích

Sử dụng **hai nhánh bài lab độc lập** nếu muốn học cả VR và AR. Không chấm AR chạy thành công chỉ vì headset VR dùng OpenXR ổn.

### Nhánh A — VR OpenXR + XRI

1. Khóa Unity/package versions và thiết bị VR mục tiêu.
2. Bật OpenXR loader ở đúng build target, xử lý Project Validation.
3. Thêm XR Origin VR, camera, XRI interaction manager, controller/hand input phù hợp.
4. Thử head pose, select action và một object có `XR Grab Interactable`.
5. Đo stereo rendering, input/tracking và frame time trên headset.
6. Thử app pause/resume, recenter, mất controller tracking và kết thúc scene.
7. Ghi mọi tính năng vendor-only, không coi là portable mặc định.

**Tiêu chí tối thiểu:** đúng loader, stereo/head tracking ổn, có input tác động được lên interactable, không lỗi runtime nghiêm trọng, frame time được đo.

### Nhánh B — AR Foundation + ARCore/ARKit

1. Khóa Unity/package versions, chọn Android hoặc iOS và thiết bị được hỗ trợ.
2. Bật **đúng AR provider** cho platform, kiểm tra camera permission.
3. Thêm AR Session, XR Origin AR và AR camera manager/background.
4. Thêm plane/raycast managers, tạo nút đặt vật thể.
5. Đọc `ARSession.state`: kiểm chứng session vào trạng thái tracking trên thiết bị.
6. Di chuyển camera qua khu vực có texture/ánh sáng phù hợp, thử plane hit.
7. Đặt cube, thử mất tracking, denial permission, relocalization và app resume.
8. Đo frame time, pin/nhiệt, memory và chất lượng camera/3D overlay.

**Tiêu chí tối thiểu:** thiết bị được provider hỗ trợ, camera được cấp quyền, session tracking, raycast trúng plane và object xuất hiện đúng; các ca thiếu permission/tracking có UX an toàn.

### Quy tắc ghi kết quả

- **PASS**: có bằng chứng từ build/device hoặc kiểm tra package phù hợp ca test.
- **FAIL**: đã thực hiện và hành vi sai.
- **BLOCKED**: thiếu thiết bị, license, runtime hoặc build environment.
- **NOT RUN**: chưa kiểm tra.

Không biến **BLOCKED** thành PASS bằng suy luận từ Simulator/Editor.

## 18. Ma trận kiểm thử XR-01 đến XR-22

| Mã | Nhánh | Kiểm tra | Kết quả cần có |
| --- | --- | --- | --- |
| **XR-01** | Chung | Ghi Unity/package/device matrix | Có versions và build target thực |
| **XR-02** | Chung | Switch build target | XR Plug-in Management đúng platform tab |
| **XR-03** | Chung | Không có provider được chọn | Probe nhận biết loader thiếu; lỗi được chẩn đoán |
| **XR-04** | VR | OpenXR Project Validation | Các lỗi bắt buộc được xử lý |
| **XR-05** | VR | Build lên headset | Stereo/head tracking có thật |
| **XR-06** | VR | Test pose và recenter | XR Origin/tracking origin đúng |
| **XR-07** | VR | Test XRI action select | Controller input được bind và enable |
| **XR-08** | VR | Test grab một cube | Collider, interactable và interactor đúng |
| **XR-09** | VR | Controller/hand unavailable | UX không crash, fallback hợp policy |
| **XR-10** | VR | Mất tracking khi app pause/resume | Tracking recover, không dịch chuyển vô lý |
| **XR-11** | AR Android | ARCore device availability | Nhận biết supported/unsupported rõ ràng |
| **XR-12** | AR iOS | ARKit device availability | Camera usage description và support đúng |
| **XR-13** | AR | User từ chối camera permission | Không cố dùng camera; thông báo xử lý |
| **XR-14** | AR | AR Session state transitions | Có evidence Tracking/Unsupported, không suy từ Editor |
| **XR-15** | AR | AR Camera Background | Camera thật hiển thị trên thiết bị |
| **XR-16** | AR | Plane detection/raycast | Có hit khi provider xác nhận plane |
| **XR-17** | AR | Placement ở tâm màn hình | Không Instantiate khi raycast rỗng |
| **XR-18** | AR | Relocalization/tracking loss | Không khẳng định world anchor khi chưa anchor |
| **XR-19** | Chung | XR loader và subsystem probe | Log dev có ích, không ghi thông tin nhạy cảm |
| **XR-20** | Chung | Project VR và AR cùng repository | Build profiles/loaders/scenes không xung đột |
| **XR-21** | Chung | Profile trên thiết bị đích | Có CPU/GPU frame time, thermal, memory |
| **XR-22** | Chung | Build release từ cấu hình QA | Không dựa vào debug-only simulation; UX ổn định |

**Lưu ý nghiệm thu:** XR-05, XR-11–XR-18 và XR-21 không thể PASS nếu chỉ chạy Editor. XR-22 còn phụ thuộc signing/distribution và runtime thật. Nếu một feature không hỗ trợ trên thiết bị, quyết định **tắt feature/fallback** hoặc loại thiết bị khỏi target matrix, không cố coi là một lỗi “có thể bỏ qua”.

## 19. Bài tập thực hành có tính toán và tự đối chiếu

### Đề bài: hai bản demo từ một repository GAME_UNITY

Nhóm muốn làm hai bản thử:

**Demo V — VR standalone:** headset Android hỗ trợ OpenXR runtime phù hợp; sử dụng controller ray để select và grab một cube. Mục tiêu refresh cho bài tập là **90 Hz**. Giả định render hai mắt, mỗi mắt **1.440 × 1.600** pixel.

**Demo A — AR trên điện thoại:** có hai bản Android/iOS; dùng **AR Foundation**, ARCore trên Android và ARKit trên iOS. Người dùng bấm nút để đặt cube lên plane gần tâm camera. Một chiếc điện thoại trong bộ test có khả năng **không hỗ trợ plane detection** và người dùng có thể từ chối quyền camera.

Nhóm đã cài một số XR packages trong Editor nhưng chưa có ma trận version/provider/device, chưa xác nhận loader nào khởi tạo và chưa chạy Player build.

**Nhiệm vụ:**

1. Vẽ sơ đồ 4 lớp: scene/gameplay → toolkit/AR API → XR provider → runtime/device.
2. Lập ma trận Unity version, XRI, AR Foundation, OpenXR, ARCore/ARKit, build target, OS, graphics API; điền từ công cụ thực chứ không đoán.
3. Với VR, chọn XR Plug-in Management loader, thiết lập interaction profiles, XR Origin và Input System actions phù hợp.
4. Với AR Android/iOS, chọn provider theo platform, tạo AR Session và camera managers.
5. Giải thích vì sao không nên bật ARCore cùng OpenXR cho một Android build mà không có chiến lược loader rõ ràng.
6. Với VR 90 Hz, tính ngân sách **ms/frame**.
7. Với hai mắt 1.440×1.600 và 90 Hz, tính số pixel danh nghĩa/frame và /giây.
8. Gắn `XRRuntimeHealthProbe` trên Demo V và ghi active loader/display/input; phân biệt loader khởi tạo với controller action thực chạy.
9. Gắn `ARSessionStateProbe` và `ARCenterPlacementLab` trên Demo A; test cả Tracking, Unsupported và No Plane.
10. Khi AR Session không hỗ trợ, mô tả UX hợp lý thay vì tạo cube tại world origin.
11. Khi camera permission bị từ chối, mô tả vì sao cần trạng thái rõ và không tiếp tục giả định camera sẵn sàng.
12. Kiểm thử headset pose, mất controller, recenter, AR tracking loss, app resume và nhiều đồ họa 3D.
13. Dùng ma trận XR-01–XR-22; mọi ca chưa có thiết bị thật ghi **BLOCKED/NOT RUN**, không tự đánh PASS.
14. Ghi câu kết luận riêng cho hai demo: tính tương thích, tính đúng đắn và hiệu năng đã có bằng chứng đến đâu.

### Đáp án tự đối chiếu

**A. Provider nào là lựa chọn khởi đầu?**

- Demo V: **OpenXR** theo target/runtime headset, cùng XRI + Input System cho interaction.
- Demo A Android: **AR Foundation + ARCore XR Plugin** với thiết bị/provider support.
- Demo A iOS: **AR Foundation + ARKit XR Plugin**.
- Relay/networking không liên quan tới việc tự tạo tracking provider; XRI cũng không thay ARCore/ARKit.

**B. Nhịp 90 Hz cho bao nhiêu thời gian mỗi frame?**

\[
T=\frac{1000}{90}\approx11{,}11\text{ ms/frame}
\]

Đây là tổng thời gian frame mục tiêu, **không phải thời gian có thể dành hết cho C# hoặc rendering**.

**C. Pixel/frame và pixel/giây?**

\[
2\times1440\times1600=4\,608\,000\text{ pixel/frame}
\]

\[
4\,608\,000\times90=414\,720\,000\text{ pixel/s}
\]

Kết quả là số pixel danh nghĩa của hai mắt ở độ phân giải giả định, **không phải GPU fragment count thực** vì còn overdraw, render scale, shadow, MSAA và cơ chế XR runtime.

**D. Nếu Loader tồn tại nhưng controller select không chạy?**

Điều tra **OpenXR interaction profile → Input System action asset → XRI action references → action enabled → interaction layers/colliders**. Loader khởi tạo không đảm bảo mọi action có binding hợp lệ.

**E. Vì sao AR Foundation cần ARCore/ARKit?**

AR Foundation là tầng API chung; provider phải cung cấp **camera/tracking/plane/raycast** tương ứng cho thiết bị. Nếu device không hỗ trợ feature, AR Session/manager có thể không có kết quả dù C# code compile.

**F. Nếu AR Session Tracking nhưng raycast trả false?**

Có thể chưa nhận plane dưới tâm màn hình, Plane Manager không bật, scene thiếu đặc điểm nhận dạng hoặc provider chưa có trackable phù hợp. Không instantiate một object tại (0,0,0); hiển thị hướng dẫn quét vùng sáng/có hoa văn, kiểm tra manager rồi thử lại.

**G. Nếu người dùng từ chối camera permission?**

Không tiếp tục coi camera background/tracking là sẵn sàng. Phải giải thích lý do cần camera, cung cấp tùy chọn thử lại hoặc hướng dẫn vào cài đặt hệ điều hành tùy platform, và ngăn các tương tác AR phụ thuộc tracking.

**H. Vì sao test Editor chưa đủ?**

Simulator/Editor không phản ánh đầy đủ **runtime headset, sensor/camera, graphics API, permission, XR extensions, controller profiles, battery/thermal và frame timing**. Phải test từng build target trên device thật.

## 20. Ghi nhớ

- **XR Plug-in Management chọn/khởi tạo provider**, **XRI giải quyết tương tác**, **AR Foundation cung cấp API AR chung**; chúng không thay nhau.
- **OpenXR** là hướng phổ biến cho VR trên runtime hỗ trợ; **ARCore/ARKit** phù hợp cho nhiều nhánh AR mobile, tùy thiết bị và Unity/package version.
- **Không có “phiên bản mới nhất luôn đúng”.** Khóa Unity Editor, package dependencies, runtime, graphics API và device compatibility.
- **Chọn đúng loader theo platform và mô hình trải nghiệm.** Không bật mọi loader để hy vọng hệ tự chọn.
- **XR Origin phải đúng tracking hierarchy**, không tự di chuyển HMD/AR camera trái với subsystem pose.
- **Input System actions và interaction profiles** quyết định controller action có thực sự được nhận; OpenXR loader chạy chưa đủ.
- **AR Session Tracking khác plane/depth/anchor availability**; kiểm tra từng feature và camera permission.
- **XR Simulation chỉ hỗ trợ phát triển**, không thay test headset hoặc điện thoại thật.
- **Code chẩn đoán nên QA-only**, không spam log hoặc thu thiết bị/định danh nhạy cảm.
- **XR cần frame time ổn định và UX an toàn**: kiểm tra tracking loss, app resume, nhiệt và comfort trên thiết bị đích.
- **PASS phải có bằng chứng** từ loader, runtime, scene behavior, device build và Profiler; ca thiếu thiết bị ghi BLOCKED/NOT RUN.

Câu hỏi nền tảng khi chuẩn bị dự án XR trong **GAME_UNITY** là: **“Ứng dụng nhắm thiết bị nào, provider nào thực sự điều khiển tracking/rendering/input trên đó, và package cùng tính năng đã được kiểm chứng trên build thật hay mới chỉ biên dịch trong Editor?”** Trả lời được câu hỏi đó ngay từ đầu sẽ tránh phần lớn lỗi tích hợp XR, giảm chi phí sửa scene/prefab và tạo nền vững chắc để phát triển gameplay, tối ưu và phát hành trên thiết bị đích.
