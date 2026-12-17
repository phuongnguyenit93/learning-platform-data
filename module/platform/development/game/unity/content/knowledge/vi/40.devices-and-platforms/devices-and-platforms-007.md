# Đánh giá yêu cầu thiết bị XR và không gian tương tác khi áp dụng

Một trò chơi Unity có thể chạy trên màn hình PC bằng chuột/bàn phím, trên điện thoại bằng cảm ứng hoặc trong môi trường **XR (Extended Reality)** với headset, tay cầm, bàn tay được theo dõi và không gian vật lý xung quanh người chơi. Đưa một scene 3D vào headset **không tự biến game thành trải nghiệm XR tốt**: camera phải tuân theo chuyển động đầu, thao tác phải phù hợp thiết bị, nội dung cần nằm ở khoảng cách sử dụng thoải mái và frame pacing phải đủ ổn định trên phần cứng đích.

Bài thuộc chương **Thiết bị và nền tảng** của module **GAME_UNITY**. Trong quá trình thiết kế scene, GameObject/prefab, lập trình C# và MonoBehaviour, tích hợp hình ảnh, âm thanh, vật lý và đánh giá hiệu năng, nhóm phát triển cần quyết định **có nên dùng XR hay không**, nếu có thì **cần những khả năng thiết bị nào**, và cách ánh xạ **không gian tương tác thực** vào thế giới Unity. Bài lấy các trường hợp VR, MR và mobile AR làm ví dụ, nhưng không yêu cầu mọi game phải hỗ trợ XR.

**Kết quả học tập:** sau bài, bạn có thể lập ma trận yêu cầu phần cứng/runtime, chọn mức tracking và phương thức tương tác phù hợp, tổ chức XR Origin và không gian chơi, viết công cụ chẩn đoán XR bằng C#, xây một mẫu kiểm tra vùng tương tác, ước lượng ngân sách frame XR và thiết kế ma trận thử nghiệm trên Player của thiết bị đích.

## 1. Khi nào nên áp dụng XR?

**XR** là nhóm trải nghiệm sử dụng thiết bị và hệ thống theo dõi để đặt nội dung số vào mối quan hệ với người dùng hoặc môi trường. Các tên thường gặp:

| Hình thức | Trải nghiệm điển hình | Yêu cầu nổi bật |
| --- | --- | --- |
| **VR (Virtual Reality)** | Người chơi quan sát thế giới ảo qua headset và tương tác bằng controller/hand input. | Head pose, stereo rendering, frame pacing/latency, locomotion và an toàn không gian. |
| **MR (Mixed Reality)** | Nội dung ảo cùng hiện diện với môi trường thật qua passthrough hoặc thiết bị tương ứng. | Khả năng passthrough/scene understanding khi sử dụng, quyền riêng tư, neo nội dung. |
| **Mobile AR (Augmented Reality)** | Camera điện thoại hiển thị bề mặt thật và vật thể ảo. | Camera, motion tracking, ánh sáng/plane detection tùy thiết bị và SDK, giao diện cảm ứng. |
| **Không XR** | PC, console, game mobile truyền thống. | Input/màn hình thông thường; không cần XR runtime hoặc thiết bị theo dõi. |

**Câu hỏi đầu tiên không phải “có hỗ trợ OpenXR không?” mà là “tính năng nào chỉ có ý nghĩa khi người chơi hiện diện trong không gian 3D?”**

- **Có lý do áp dụng:** game luyện thao tác không gian hai tay, khám phá bằng góc nhìn đầu, lắp ráp vật thể theo kích thước thật, mô phỏng vị trí/độ sâu, tương tác với phòng thật.
- **Cần cân nhắc kỹ:** game điều khiển bằng một tay khi đi xe buýt, game chiến thuật có giao diện dày đặc, bài học chủ yếu đọc văn bản, game yêu cầu đi bộ quãng lớn dù phần lớn người chơi chỉ có chỗ ngồi.
- **Có thể chọn chế độ tùy chọn:** cùng game hỗ trợ desktop mode và XR mode, nhưng cần **hai layout/input flow**, không chỉ bật/tắt camera stereo.

Đối với tính năng XR chỉ là bổ sung, hãy xác định ngay **fallback** khi máy không có headset hoặc runtime không khởi tạo được. Không để tính năng cơ bản của game phụ thuộc một API XR tùy chọn nếu sản phẩm vẫn được quảng bá là chơi được trên màn hình thường.

## 2. Thu thập yêu cầu thiết bị bằng năng lực, không bằng tên sản phẩm

Một tên headset hoặc điện thoại có thể đại diện cho nhiều đời thiết bị, nhiều controller và các bản firmware/runtime khác nhau. Tạo **hợp đồng năng lực** trước khi ghi “hỗ trợ thiết bị X”.

| Nhóm yêu cầu | Câu hỏi xác định | Mức độ ảnh hưởng |
| --- | --- | --- |
| **Hiển thị** | Headset stereo hay màn hình điện thoại? Mục tiêu refresh rate và độ phân giải mỗi mắt là bao nhiêu? | GPU, pin, frame pacing, UI. |
| **Tracking đầu/thiết bị** | Hệ thống cung cấp orientation 3DoF hay cả position 6DoF? Có mất tracking tạm thời không? | Camera, locomotion, đặt vật thể trong không gian. |
| **Input** | Có controller trái/phải, nút bấm, trigger, joystick, hand tracking, gaze, voice không? | Thiết kế thao tác và đường fallback. |
| **Không gian chơi** | Ngồi, đứng tại chỗ, room-scale hay có thể di chuyển tự do? | Vị trí UI, chiều cao vật thể, dịch chuyển/teleport. |
| **Môi trường thật** | Cần passthrough, plane/depth detection, scene mesh, spatial anchor không? | Quyền truy cập và khác biệt SDK/runtime. |
| **Hiệu năng** | CPU/GPU, RAM, thermal, battery và nhiệt độ trên thiết bị thấp nhất? | Số objects, shader, post-processing, streaming. |
| **Kết nối** | Standalone/offline hay PC-tethered/streaming? | Độ trễ, mạng, khả năng tiếp tục khi mất kết nối. |
| **Hệ sinh thái** | OS, graphics API, Unity version, OpenXR runtime/extension hoặc AR provider? | Build, store validation, mã nguồn/platform settings. |
| **Quyền riêng tư** | Có dùng camera, mic, eye tracking, dữ liệu không gian phòng hay không? | Permissions, lưu trữ, minh bạch và giới hạn dữ liệu. |
| **Tiếp cận** | Người dùng có thể chỉ ngồi, đứng một chỗ, dùng một tay hoặc không dùng controller? | Số người chơi thực sự tiếp cận được sản phẩm. |

### Phân loại yêu cầu theo mức bắt buộc

Giả sử một game VR giải đố dùng tay cầm để nắm vật:

- **Bắt buộc:** XR runtime chạy được, head tracking phù hợp, **ít nhất một** phương thức chọn/nắm đã được hỗ trợ và render đủ ổn định.
- **Có thể thay thế:** controller được thay bởi hand tracking *nếu* interaction logic và thiết bị có khả năng đó; không mặc định mọi gesture đều hoạt động tương đương nút bấm.
- **Tùy chọn:** eye tracking để tối ưu hoặc gợi ý; passthrough để đặt màn hình lựa chọn trong phòng thật.
- **Không cần:** full-body tracking nếu luật chơi không sử dụng.

**Tách điều kiện “có mặt” và “đang sử dụng được”.** Một controller có thể được kết nối nhưng tracking bị mất; runtime có thể hỗ trợ floor origin nhưng chưa hiệu chuẩn; quyền camera có thể chưa được cấp. Kiểm tra trạng thái ở runtime, cho phép người chơi kết nối lại/recenter và cung cấp thông báo rõ ràng.

## 3. Ma trận nền tảng tham khảo: không giả định khả năng đồng nhất

| Loại thiết bị | Đường tích hợp Unity thường gặp | Rủi ro cần đánh giá |
| --- | --- | --- |
| **Headset VR standalone** | Unity XR Plug-in Management + OpenXR provider/runtime được hỗ trợ; XR Interaction Toolkit cho workflow tương tác khi dùng. | CPU/GPU di động, nhiệt/pin, tracking/controllers khác nhau, store-specific requirements. |
| **PC VR** | OpenXR runtime phù hợp với headset/PC và graphics API; cấu hình input/device bindings. | PC GPU/CPU nhiều cấu hình, kết nối headset, frame timing và runtime đang active. |
| **MR headset có passthrough** | OpenXR cùng **feature/extensions** hoặc SDK do nền tảng cung cấp, tùy khả năng. | Passthrough, scene understanding, anchors, permissions và API đặc thù. |
| **iOS mobile AR** | AR Foundation với provider ARKit tương thích thiết bị/phiên bản. | Camera permission, tracking, lighting, giới hạn thiết bị, depth không luôn có. |
| **Android mobile AR** | AR Foundation với provider ARCore tương thích thiết bị/phiên bản. | Danh sách thiết bị hỗ trợ, dịch vụ AR, quyền camera, chất lượng tracking. |
| **Desktop/console không XR** | Camera/GameObject/input thông thường; XR chỉ khi sản phẩm thực sự yêu cầu. | Không được ép phụ thuộc XR runtime hoặc hiển thị XR UI không dùng được. |

**Các đường tích hợp trên là định hướng, không phải danh sách hỗ trợ chính thức cho một phiên bản cụ thể.** Quyền truy cập passthrough, hand tracking, eye tracking, anchors, depth, render modes và XR features có thể cần extension, package hoặc cấp phép riêng. Trước khi chốt thiết bị, kiểm tra **tài liệu của Unity, plugin/provider, runtime và nhà sản xuất** tương ứng với **bản build đang dùng**, cũng như chính sách phát hành của store.

### 3DoF và 6DoF không thể thay thế nhau trong thiết kế gameplay

- **3DoF:** đo hướng quay (yaw/pitch/roll); không cung cấp chuyển động vị trí không gian đầy đủ ở mức mong đợi của 6DoF.
- **6DoF:** đo cả vị trí và hướng; cho phép cúi, né, dịch đầu để nhìn quanh và với tay theo pose.

Một scene cho phép người chơi **cúi xuống nhặt chìa khóa bằng chuyển động đầu/tay** cần tracking vị trí và phương thức tương tác thích hợp. Nếu thiết bị chỉ cung cấp 3DoF, hãy dùng cách khác như gaze + controller/reticle và layout cố định; **không giả vờ rằng dữ liệu vị trí có thể được suy ra chính xác từ hướng quay**.

## 4. Chuỗi cấu hình Unity XR: từ project đến Player

Với dự án VR/MR dùng OpenXR, luồng khái quát:

```text
Project / Build Target
    │
    ▼
XR Plug-in Management + provider OpenXR phù hợp
    │
    ▼
Project Validation / Interaction Profiles / Feature sets
    │
    ▼
Input System + action bindings / XR Interaction Toolkit (nếu dùng)
    │
    ▼
XR Origin + tracked camera + controllers / hands
    │
    ▼
Scene interaction, locomotion, audio, render
    │
    ▼
Build Player → thiết bị đích → đo/kiểm thử
```

**Kiểm tra tối thiểu khi thiết lập:**

1. Cài các package **tương thích** với Unity version; không trộn hướng dẫn của XR Interaction Toolkit phiên bản cũ/mới mà không kiểm tra API.
2. Chọn **Build Target** trước khi đánh giá provider/feature, vì hỗ trợ XR thay đổi theo nền tảng.
3. Trong XR Plug-in Management, bật đúng loader/provider **nền tảng thực sự dùng**; không bật nhiều plugin chồng chéo nếu không có lý do.
4. Với OpenXR, chọn **interaction profiles và optional features** tương thích thiết bị, chạy **Project Validation** và xử lý các cảnh báo liên quan.
5. Cấu hình **Input System** và action maps cho di chuyển, chọn, nắm, hủy, mở menu; kiểm tra mapping của controller thực tế.
6. Thiết lập **XR Origin** với camera tracking; nếu dùng XRI, thêm đúng interactors, interaction manager, locomotion providers và UI input module theo package version.
7. Xây Player, chạy trên **headset thật** hoặc thiết bị AR thật. XR Device Simulator chỉ giúp thử luồng tương tác, **không đo được latency/guardian/tracking/comfort thực**.

**AR Foundation** là đường tích hợp phổ biến cho mobile AR dùng ARKit/ARCore, không đồng nghĩa với việc thiết lập **OpenXR VR**. Chọn provider theo mục tiêu. Một project hỗ trợ cả hai có thể cần scene, settings, scripting definitions và runtime flow riêng để tránh khởi tạo chồng hệ thống XR.

## 5. Hệ tọa độ: XR Origin, head pose và tracking origin

Một lỗi XR khó nhận ra trong Editor là game hoạt động ở pose mặc định nhưng **camera hoặc interaction bị lệch** khi người dùng recenter, ngồi xuống hoặc chuyển tracking origin. Cần phân biệt:

| Không gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Device/head local pose** | Pose do hệ tracking cung cấp trong hệ tọa độ của runtime. | HMD ở vị trí tương đối so với tracking origin. |
| **Tracking origin – Device** | Gốc tham chiếu theo chính sách thiết bị; floor height không mặc định chính xác. | Người dùng ngồi, cần camera offset/height phù hợp. |
| **Tracking origin – Floor** | Hệ tham chiếu có quan hệ với mặt sàn do runtime hiệu chuẩn. | Trải nghiệm đứng/room-scale khi runtime hỗ trợ. |
| **XR Origin transform** | Chuyển toàn bộ không gian tracking của người chơi vào Unity world. | Teleport hoặc đặt người chơi tới spawn point. |
| **Unity world space** | Hệ tọa độ của scene gameplay, physics, raycast, UI thế giới. | Bàn/cửa đang ở world position cố định. |
| **Spatial anchor (khi hỗ trợ)** | Mốc gắn với môi trường để giữ nội dung tương đối ổn định. | Một vật thể MR trên bàn thật, có thể phải relocalize. |

Một hierarchy điển hình trong Unity với XR Origin:

```text
XR Origin (root / locomotion / spawn)
└── Camera Offset (nếu rig/package sử dụng)
    ├── Main Camera (tracked HMD pose)
    ├── Left Controller / Left Hand interactor
    └── Right Controller / Right Hand interactor

World
├── Interaction Station
├── Table and Tools
└── Teleportation Areas (nếu có)
```

**Chìa khóa:** tracking cập nhật pose **của camera/head** tương đối với rig; khi muốn di chuyển người chơi bằng gameplay, thường điều chỉnh **XR Origin/root hoặc locomotion system**, không liên tục đặt `Camera.transform.position` theo ý mình để “khóa đầu”. Làm vậy có thể đối kháng head tracking và gây khó chịu hoặc lệch vị trí tay/đồ vật.

### Device origin và Floor origin

Trong XR InputSubsystem, hệ thống có thể báo `TrackingOriginModeFlags.Device` hoặc `Floor`, tùy runtime và khả năng hiện hành. **Floor tracking chỉ đáng dùng khi thật sự được hỗ trợ và hiệu chuẩn hợp lệ.** Người ngồi không nhất thiết có head height = chiều cao đứng; người mới thay tư thế cũng không làm thay đổi “sàn thật”.

- Nếu chọn **Floor**, vị trí nội dung cần được thiết kế dựa trên mặt sàn và **đo chiều cao người dùng một cách linh hoạt**.
- Nếu chọn **Device**, đừng coi Y = 0 luôn là sàn thật; dùng hệ offset/căn chỉnh được kiểm chứng.
- Khi người dùng recenter hoặc mất tracking rồi phục hồi, **world-facing UI và vật tương tác phải được kiểm tra lại**. Không lưu head local pose từ phiên trước như một tọa độ world bất biến.
- Nếu runtime cung cấp Unbounded hoặc stage-space/anchor semantics khác, cần xác minh rõ API/provider, không tự thay nhãn thành “phòng vô hạn an toàn”.

### Quy ước kích thước

Trong scene XR, dùng quy ước thực dụng **1 Unity unit ≈ 1 mét** cho những vật thể tương tác theo kích thước đời thực. Đây là **quy ước thiết kế**, không phải quy tắc engine cưỡng chế. Scale toàn bộ XR Origin, đặc biệt non-uniform scale, có thể làm sai trải nghiệm khoảng cách/physics và pose; thay đổi thế giới nên qua layout/mesh có tỷ lệ hợp lý.

## 6. Định nghĩa không gian chơi: ngồi, đứng và room-scale

Một game XR tốt không giả định mọi người có cả căn phòng trống. Hãy xác định **play area** trước khi đặt vật tương tác.

| Chế độ | Thiết kế nên ưu tiên | Rủi ro nếu giả định sai |
| --- | --- | --- |
| **Seated (ngồi)** | Tương tác chính gần hướng nhìn, chiều cao điều chỉnh, thao tác không cần đứng/đi bộ. | Vật quá thấp/cao hoặc buộc với tay quá xa. |
| **Standing (đứng tại chỗ)** | Cho phép quay người vừa phải hoặc snap turn, tương tác quanh một vị trí. | Yêu cầu bước ra xa, xoay nhiều gây khó chịu. |
| **Room-scale** | Có thể cho đi lại trong vùng thiết bị đã thiết lập và được người dùng xác nhận. | Không được cho rằng ranh giới luôn an toàn hoặc đủ rộng. |
| **Mobile AR** | Người dùng cầm điện thoại và quan sát không gian thật qua camera. | Người chơi nhìn màn hình mà mất chú ý đến vật cản xung quanh. |

**Guardian/boundary của headset không phải “API đảm bảo không thể va chạm”.** Ranh giới có thể không được ứng dụng truy cập, không hiển thị trong mọi trạng thái, hoặc được người dùng thiết lập không khớp không gian. Không tự động buộc người chơi lùi, bước nhanh hoặc giơ tay mạnh ngoài vùng họ đã xác nhận.

### Chia không gian tương tác theo hành động

```text
Người dùng tại XR Origin
    │
    ├── Vùng tương tác gần: grab, bấm, thao tác hai tay
    ├── Vùng nhìn/chọn từ xa: UI, ray, reticle, gaze
    ├── Vùng di chuyển ảo: teleport/snap turn
    └── Vùng không an toàn hoặc chưa biết: không yêu cầu bước thật
```

Khi đặt nút, bàn, bảng điều khiển và vật nắm, hãy thử với nhiều chiều cao cơ thể, chiều dài tay, tư thế và tay thuận. Những giá trị như **0,45–1,25 m quanh đầu** có thể dùng làm *thông số thử prototype* cho một vài tương tác tầm gần nhưng **không phải chuẩn công thái học hay vùng với tay an toàn cho mọi người**. Cần đo/điều chỉnh theo vai, tay, vị trí ngồi và loại thiết bị; tương tác quan trọng phải có cách tiếp cận thay thế.

### World-locked và head-locked UI

- **World-locked**: UI gắn với bàn/tường/điểm trong scene; hợp với thao tác công việc nhưng có thể nằm ngoài tầm nhìn.
- **Head-locked**: UI di chuyển theo đầu; hữu ích cho một số chỉ báo đơn giản nhưng nếu luôn bám quá sát, to hoặc che tầm nhìn dễ gây mỏi.
- **Body-/rig-relative**: UI theo người chơi ở một mức nhưng không bám cứng vào mắt, có thể dùng cho menu tạm.

Không đưa cả HUD 2D sát camera rồi coi đó là UX XR đạt yêu cầu. Đọc chữ ở khoảng cách, chiều rộng của bảng, độ tương phản và cách người dùng mở/đóng menu phải được thử **bằng headset thật**.

## 7. Phương thức tương tác và phương án thay thế

Trong XR, một hành động như **“chọn vật”** có thể thực hiện bằng nhiều cách:

| Phương thức | Phù hợp khi | Rủi ro cần kiểm thử |
| --- | --- | --- |
| **Direct interactor/controller grab** | Nắm vật ở gần tay, thao tác đồ vật. | Vật quá xa, lệch tracking và sự khác biệt tay thuận. |
| **Ray interactor + trigger** | Chọn menu hoặc vật ngoài tầm tay. | Nhắm mục tiêu quá nhỏ, ray bị che, không thấy focus. |
| **Hand tracking / pinch** | Không muốn phụ thuộc controller, thao tác tự nhiên. | Occlusion, ánh sáng, hand pose/tracking và pinch detection không ổn định. |
| **Gaze / head aim** | Fallback khi input hạn chế, chọn đối tượng lớn. | Dwell quá lâu, mỏi cổ, dễ kích hoạt nhầm. |
| **Voice input** | Một số command không gian hoặc trợ năng. | Ồn, ngôn ngữ, quyền mic, bảo mật và latency. |
| **Touch trên điện thoại AR** | Chọn/đặt AR object qua màn hình. | Occlusion, chạm nhầm và không gian thật thay đổi. |

**Thiết kế hành động ở lớp gameplay**, ví dụ `Select`, `Grab`, `Teleport`, `OpenMenu`; mapping thiết bị là tầng khác. Với XR Interaction Toolkit, có thể dùng interactors/interactables, locomotion và UI integration theo phiên bản package. Tuy nhiên các profile/input action và tên component có thể thay đổi: không viết gameplay trực tiếp phụ thuộc nút bấm của đúng một hãng nếu muốn hỗ trợ nhiều thiết bị.

### Trạng thái tracking phải được coi là biến động

- Controller có thể **mất kết nối**, pin yếu hoặc mất pose.
- Hand tracking có thể dừng khi tay ra khỏi vùng camera.
- Người chơi có thể đổi từ controller sang tay hoặc ngược lại.
- Có HMD pose nhưng **không có input để nắm vật**.
- Eye tracking có thể yêu cầu quyền riêng tư/hiệu chuẩn hoặc hoàn toàn không có.

Thao tác quan trọng phải có **trạng thái focus/hover/selected rõ ràng**, đường **cancel**, timeout hoặc recovery hợp lý. Khi mất tay/controller trong lúc đang nắm vật, game cần quy định sẽ giữ, thả an toàn, tạm dừng hay chuyển sang input khác; không để object bị “kẹt” vào pose không còn hợp lệ.

## 8. Locomotion và cảm giác thoải mái

Di chuyển camera ảo mà không có chuyển động cơ thể tương ứng có thể gây khó chịu cho một số người chơi. Không có một cơ chế locomotion phù hợp với tất cả, nhưng nên đặt **lựa chọn thoải mái** từ đầu.

| Cơ chế | Giá trị sử dụng | Điểm cần kiểm chứng |
| --- | --- | --- |
| **Teleport** | Di chuyển xa mà hạn chế chuyển động ảo liên tục. | Điểm đáp hợp lệ, collider/sàn, hướng sau teleport, tránh vật cản. |
| **Snap turn** | Quay theo bước rời rạc. | Bước góc điều chỉnh, cooldown input, người chơi ngồi có dùng được. |
| **Smooth locomotion** | Dễ điều khiển trong game hành động có tốc độ. | Vận tốc, gia tốc, motion sickness, phương án thay thế. |
| **Smooth turn** | Quay liên tục. | Có thể không phù hợp người nhạy cảm, cần tùy chọn snap turn. |
| **Room-scale walking** | Dùng chuyển động thật trong khu vực cho phép. | Boundary, furniture, giới hạn tracking; không ép đi quá diện tích. |
| **Vehicle/camera animation** | Di chuyển theo kịch bản. | Gia tốc, sway, roll, chuyển camera cưỡng bức và độ trễ. |

**Nguyên tắc:** đừng cố “ổn định camera” bằng cách ghi đè trực tiếp tracked head pose. Dùng XR Origin/locomotion provider để di chuyển rig, đồng thời giữ head tracking có quyền cập nhật pose của người chơi. Tránh camera shake, head bob hoặc ép quay đầu mạnh như ở game màn hình thường nếu chưa kiểm thử sự thoải mái trong headset.

**Khi teleport:** phải xác minh không có việc đưa người chơi vào tường, mép vực hoặc vùng chưa được stream. Điểm đáp phải có collider/nav/interaction data sẵn sàng. Nếu hệ tracking origin là Device, height offset có thể khác khi đứng/ngồi; dùng cơ chế căn chỉnh của XR Origin chứ không hard-code Y = chiều cao 1,7 m cho mọi người.

## 9. Mã C#: chẩn đoán runtime và năng lực tracking

Ví dụ dưới dùng API `UnityEngine.XR` có sẵn trên nhiều cấu hình Unity XR để **quan sát subsystem đang chạy và pose thiết bị**, không cần một thiết bị cụ thể. Đặt file **`XRRuntimeDiagnostics.cs`** trong mã runtime, gắn lên GameObject trong scene XR test:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR;

public sealed class XRRuntimeDiagnostics : MonoBehaviour
{
    private readonly List<XRInputSubsystem> inputs =
        new List<XRInputSubsystem>();
    private readonly List<XRDisplaySubsystem> displays =
        new List<XRDisplaySubsystem>();

    [ContextMenu("Log XR Runtime Status")]
    public void LogStatus()
    {
        inputs.Clear();
        displays.Clear();

        SubsystemManager.GetSubsystems(inputs);
        SubsystemManager.GetSubsystems(displays);

        Debug.Log(
            "[XR] Input subsystems=" + inputs.Count +
            ", display subsystems=" + displays.Count, this);

        foreach (XRInputSubsystem input in inputs)
        {
            Debug.Log(
                "[XR_INPUT] running=" + input.running +
                ", mode=" + input.GetTrackingOriginMode() +
                ", supported=" + input.GetSupportedTrackingOriginModes(),
                this);
        }

        foreach (XRDisplaySubsystem display in displays)
        {
            Debug.Log(
                "[XR_DISPLAY] running=" + display.running, this);
        }

        ReportDevice(XRNode.Head, "Head");
        ReportDevice(XRNode.LeftHand, "LeftHand");
        ReportDevice(XRNode.RightHand, "RightHand");
    }

    private void ReportDevice(XRNode node, string label)
    {
        InputDevice device = InputDevices.GetDeviceAtXRNode(node);
        if (!device.isValid)
        {
            Debug.Log("[XR_DEVICE] " + label + ": unavailable.", this);
            return;
        }

        bool hasTrackingFlag = device.TryGetFeatureValue(
            CommonUsages.isTracked, out bool isTracked);
        bool hasPosition = device.TryGetFeatureValue(
            CommonUsages.devicePosition, out Vector3 position);
        bool hasRotation = device.TryGetFeatureValue(
            CommonUsages.deviceRotation, out Quaternion rotation);

        Debug.Log(
            "[XR_DEVICE] " + label +
            ", name=" + device.name +
            ", isTrackedSupported=" + hasTrackingFlag +
            ", tracked=" + (hasTrackingFlag && isTracked) +
            ", positionSupported=" + hasPosition +
            ", rotationSupported=" + hasRotation,
            this);

        // Pose chỉ để chẩn đoán trong phiên này; không dùng
        // làm tọa độ world cố định qua các lần recenter.
        if (hasPosition && hasRotation)
        {
            Debug.Log(
                "[XR_POSE] " + label +
                " pos=" + position +
                ", rot=" + rotation.eulerAngles, this);
        }
    }
}
```

### Cách đọc log đúng

- `XRInputSubsystem.running = true` và `XRDisplaySubsystem.running = true` là dấu hiệu hệ tương ứng đang hoạt động, **không tự xác nhận game đã đạt FPS, có đủ 6DoF hay người dùng được phép đi lại**.
- `InputDevice.isValid` cho biết thiết bị XR đang hợp lệ với runtime; **không đồng nghĩa** mọi feature position/rotation/trigger đều được hỗ trợ.
- `TryGetFeatureValue` phải được kiểm tra bằng giá trị trả về. Nếu `isTracked` hoặc `devicePosition` không có, đừng coi giá trị mặc định của `out` là phép đo thật.
- Một node `LeftHand` có thể đại diện controller/hand device tùy runtime; **đừng suy “LeftHand nghĩa là có hand tracking skeletal”**.
- `GetSupportedTrackingOriginModes()` chỉ là khả năng được runtime báo; muốn thay mode, phải kiểm tra hỗ trợ và kết quả `TrySetTrackingOriginMode`, rồi xác nhận lại hành vi thực.

**Quan trọng:** không gọi `LogStatus()` mỗi frame trong bản phát hành vì nó tạo chuỗi/log và gây overhead. Dùng khi vào scene test, sau khi kết nối lại thiết bị hoặc bấm nút debug. Đặc tính API của provider/Unity version có thể khác; nếu một feature không khả dụng, ghi nhận **“không hỗ trợ/chưa xác định”**, không tự coi nó là thất bại toàn bộ XR.

## 10. Mã C#: đánh giá vùng đặt tương tác bằng một phép đo prototype

Một bài toán cụ thể: UI bảng điều khiển và nút nắm vật được đặt so với **đầu người chơi**. Muốn tránh tạo các object quá xa hoặc quá cao trong quá trình thiết kế, ta có thể viết phép đo hình học sơ bộ. Đây **không phải hệ thống xác định tầm với tay của mọi người**, và không thay kiểm thử công thái học.

Tạo file **`XRInteractionZoneProbe.cs`**. Gắn lên một GameObject thử nghiệm; kéo Transform của **tracked head camera** và một **target** trong Inspector:

```csharp
using UnityEngine;

public sealed class XRInteractionZoneProbe : MonoBehaviour
{
    [SerializeField] private Transform trackedHead;
    [SerializeField] private Transform target;

    [Header("Prototype thresholds, NOT safety limits")]
    [SerializeField, Min(0f)] private float minHorizontal = 0.45f;
    [SerializeField, Min(0f)] private float maxHorizontal = 1.25f;
    [SerializeField] private float minHeightFromHead = -0.60f;
    [SerializeField] private float maxHeightFromHead = 0.25f;
    [SerializeField, Range(0f, 180f)] private float maxYawAngle = 55f;

    public bool IsInPrototypeZone()
    {
        if (trackedHead == null || target == null)
            return false;

        Vector3 delta = target.position - trackedHead.position;
        float vertical = Vector3.Dot(delta, Vector3.up);
        Vector3 horizontal =
            Vector3.ProjectOnPlane(delta, Vector3.up);
        float distance = horizontal.magnitude;

        Vector3 headForward =
            Vector3.ProjectOnPlane(trackedHead.forward, Vector3.up);
        if (headForward.sqrMagnitude < 0.0001f)
            return false;

        float yaw = distance > 0.0001f
            ? Vector3.Angle(headForward, horizontal)
            : 0f;

        return distance >= minHorizontal &&
               distance <= Mathf.Max(minHorizontal, maxHorizontal) &&
               vertical >= minHeightFromHead &&
               vertical <= maxHeightFromHead &&
               yaw <= maxYawAngle;
    }

    [ContextMenu("Check Prototype Interaction Zone")]
    public void Check()
    {
        Debug.Log(
            "[XR_ZONE] " +
            (IsInPrototypeZone() ? "inside prototype zone" :
                                   "outside/unknown prototype zone"),
            this);
    }

    private void OnDrawGizmosSelected()
    {
        if (trackedHead == null || target == null)
            return;

        Gizmos.color = IsInPrototypeZone()
            ? Color.green : Color.yellow;
        Gizmos.DrawLine(trackedHead.position, target.position);
        Gizmos.DrawWireSphere(target.position, 0.06f);
    }
}
```

### Phạm vi của phép đo

- Bài này dùng **Unity world Y-up**; phép chiếu lên mặt phẳng ngang có ý nghĩa khi world/rig được định hướng như vậy.
- `minHorizontal/maxHorizontal` là **khoảng cách ngang từ đầu đến target**, **không phải khoảng cách từ vai hay khớp tay**; nó không chứng minh target thật sự chạm được.
- `yaw` dựa trên **hướng nhìn đầu**, không phải hướng cơ thể; một người có thể xoay đầu mà không xoay người hoặc controller.
- Ngưỡng **0,45–1,25 m; -0,60 đến +0,25 m; 55°** chỉ là **dữ liệu giả định cho bài lab**, không phải khuyến nghị y khoa, tiêu chuẩn công thái học hay safe boundary.
- Không tự khóa gameplay hoặc từ chối người chơi chỉ vì probe báo ngoài vùng; hãy cung cấp **ray interaction, re-center UI, scaling và chế độ seated** để nhiều người tiếp cận hơn.

Muốn đánh giá **nắm vật thực sự**, hãy đo từ **pose tay/controller** và trạng thái tracking phù hợp, kiểm tra collider/grab volumes, thử các chiều cao cơ thể; đối với MR, còn phải biết tương quan giữa vật thể ảo và vị trí thật sau relocalization.

## 11. Ngân sách hiệu năng XR: đừng chỉ nhìn FPS trung bình

XR thường có yêu cầu khắt khe về **frame pacing và chuyển động đầu** vì khựng hình gần mắt dễ bị nhận ra hơn. Một scene render ổn trên monitor 60 Hz có thể chưa đủ cho headset ở refresh rate khác, với stereo rendering, resolution mỗi mắt, distortion/compositing hoặc feature riêng của runtime.

\[
\text{Ngân sách lý thuyết mỗi frame (ms)}
=\frac{1000}{\text{refresh rate (Hz)}}.
\]

| Refresh rate mục tiêu | Ngân sách mỗi frame (lý thuyết) |
| --- | ---: |
| 60 Hz | 16,67 ms |
| 72 Hz | 13,89 ms |
| 80 Hz | 12,50 ms |
| 90 Hz | 11,11 ms |
| 120 Hz | 8,33 ms |

Đây chỉ là **ngân sách lý thuyết của nhịp hiển thị**. Thời gian CPU/GPU thực được phép dùng có thể thấp hơn do compositor, reprojection, overhead hệ điều hành, nhiệt độ và độ trễ pipeline. Không tự coi một headset cụ thể luôn chạy 90 Hz hoặc kết luận game đạt 90 FPS khi chỉ kiểm tra 90 Hz trong cài đặt.

### Tách CPU, GPU và nhịp hiển thị

| Dấu hiệu | Nghi vấn | Bằng chứng cần thu |
| --- | --- | --- |
| GPU frame time cao khi bật stereo/post | Shader, render scale, overdraw, nhiều render pass, băng thông texture. | GPU Profiler/capture trên headset. |
| CPU Main Thread tăng khi nhiều interactables | Physics ray/overlap, interaction queries, script allocations, UI. | CPU Timeline, ProfilerMarker và GC Alloc. |
| Hình ảnh khựng dù CPU/GPU time thấp | Sync/present, runtime reprojection, tracking, thermal hoặc frame pacing. | Runtime timing, dropped/reprojected frames nếu provider hỗ trợ. |
| Lần đầu nắm một vật tạo spike | Instantiate, shader warm-up, physics setup, Addressables. | Cold vs warm capture. |
| Head pose trễ/giật | Tracking mất, runtime hoặc quá tải hệ thống. | Tracking status và platform diagnostics; không đổ ngay cho camera C#. |

**Stereo rendering:** một số pipeline hỗ trợ Multi Pass, Single Pass Instanced hoặc những mode tương đương khi runtime/pipeline hỗ trợ. Chúng có đánh đổi về CPU submission, GPU work, shader compatibility và render targets. Không có mode nào luôn nhanh nhất trên mọi GPU.

**Foveated rendering, dynamic resolution, refresh-rate selection, reprojection** có thể giúp duy trì trải nghiệm khi thiết bị và SDK hỗ trợ, nhưng đây **không phải giấy phép để bỏ profiling**. Ghi rõ tính năng nào bật, ở cấp nào, hoạt động trên thiết bị nào; thử chất lượng chữ, biên vật thể, VFX transparent và ánh xạ tương tác khi độ phân giải biến đổi.

### Đo qua nhiều bản build

Một lượt benchmark có thể gồm **3.600 frame gameplay ổn định**, thêm các case **cold-start, chuyển scene, teleport, xuất hiện VFX, mất tracking và recenter**. Dùng **p50, p95, p99, maximum và số frame vượt budget**; nếu runtime có counter dropped/reprojected frames hãy báo riêng. So trên **cùng thiết bị, cùng refresh rate, render scale, camera path, độ phân giải và plugin version**. Theo dõi nhiệt/battery trên standalone headset qua nhiều lượt A/B/A.

**Thời gian 3.600 frame không cố định:** ở 90 Hz là khoảng 40 giây nếu mọi frame đạt nhịp; khi frame time thay đổi, thời gian thật khác. Đây là số mẫu minh họa, không phải quy định đo bắt buộc.

## 12. Rủi ro an toàn, quyền riêng tư và khả năng tiếp cận

XR đưa người chơi tiếp xúc gần hơn với phần cứng và môi trường thực. Một feature có thể đạt FPS và compile đúng nhưng **vẫn không phù hợp để phát hành**.

### An toàn không gian và sức khỏe

- **Không buộc di chuyển thật vượt giới hạn đã xác nhận**, không dùng màn hình đen/hiệu ứng để thúc đẩy bước tới vật cản.
- Đặt **Pause/Exit/Recenter** dễ tìm và có cách gọi cả khi người chơi mất một controller.
- Dừng hoặc giảm cường độ khi người chơi chọn tùy chọn comfort; tôn trọng hướng dẫn độ tuổi/thời lượng/giới hạn do nền tảng cung cấp.
- Với camera/pass-through AR, tránh lôi kéo người chơi chạy, lái xe hoặc tiếp tục trò chơi khi đi vào khu vực nguy hiểm.
- Có phương án cho **người ngồi, người thấp/cao, người thuận tay trái và người không thể quay người liên tục**.
- Những thông số prototype về khoảng cách/độ cao chỉ để **tìm trường hợp cần test**, không thay hướng dẫn an toàn/công thái học chính thức.

### Quyền riêng tư và permissions

| Dữ liệu/tính năng | Rủi ro | Cách xử lý |
| --- | --- | --- |
| **Camera/passthrough** | Hình ảnh không gian riêng tư. | Chỉ yêu cầu khi cần, tuân thủ quyền và chính sách SDK/store. |
| **Spatial mesh/room mapping** | Sơ đồ không gian sống của người dùng. | Không thu/lưu/upload khi chưa có cơ sở hợp lệ và sự minh bạch cần thiết. |
| **Microphone/voice** | Giọng nói và dữ liệu cá nhân. | Giải thích chức năng, có lựa chọn tắt, giới hạn thời gian giữ dữ liệu. |
| **Eye tracking** | Dữ liệu gaze có thể nhạy cảm. | Kiểm tra opt-in/quyền theo nền tảng, chỉ dùng lượng dữ liệu cần thiết. |
| **Persistent spatial anchors** | Liên kết với môi trường thật qua nhiều phiên. | Cho phép quản lý/xóa theo chính sách, xử lý relocalization thất bại. |
| **Telemetry pose/input** | Có thể suy ra hành vi người dùng nếu thu quá chi tiết. | Giảm độ chi tiết/retention và bảo vệ dữ liệu theo yêu cầu pháp lý. |

**Không ghi pose/camera/frame buffer thường xuyên ra log sản phẩm** chỉ vì có code debug. Với gameplay cần lưu tiến trình, lưu những dữ liệu **gameplay** cần thiết; việc lưu và đồng bộ cấu trúc phòng hoặc eye tracking là quyết định riêng có yêu cầu quyền riêng tư cao hơn.

### Khả năng tiếp cận

Cho phép chỉnh chiều cao UI, khoảng cách ray, kích cỡ mục tiêu, tay thuận, âm lượng, phụ đề và phương thức xoay/di chuyển. Nếu hand tracking là feature chính, nên có phương án controller khi tracking không đáng tin; nếu dùng controller, cân nhắc ray/điều khiển một tay cho thao tác thiết yếu.

## 13. Kiến trúc ứng dụng: tách gameplay khỏi năng lực XR

Trong GAME_UNITY, các hệ **scene, input, UI, âm thanh, savegame và gameplay state** nên có giao diện rõ ràng. XR chỉ là một cách nhận input và biểu diễn thế giới cho người chơi.

```mermaid
flowchart TD
    A["Product capability matrix"] --> B{"XR mode usable?"}
    B -->|Yes| X["OpenXR / AR provider + XR Origin"]
    B -->|No, desktop mode supported| D["Desktop camera + keyboard/mouse/gamepad"]
    B -->|No fallback| E["Compatibility screen + device guidance"]
    X --> I["Abstract actions: Select, Grab, Move, Pause"]
    D --> I
    I --> G["Game state + interaction rules"]
    G --> U["XR-specific or flat-screen UI/VFX/Audio"]
```

**Không làm mọi hệ gameplay biết tên một controller cụ thể.** Một mô hình hợp lý:

- **GameState/World:** quy tắc vật thể được nhặt, nhiệm vụ hoàn thành, checkpoint, score.
- **Input adapters:** XR controller/hand/ray hoặc mouse/gamepad tạo cùng action có ý nghĩa.
- **Presentation adapters:** VR world-space UI và desktop UI có thể dùng layout khác nhau nhưng đọc cùng state.
- **Capability service:** báo khả năng tracking, hand/passthrough và quyền truy cập theo thời điểm; game quyết định fallback.
- **Platform services:** quản lý permissions, haptic, recenter, anchors, graphics options theo SDK được hỗ trợ.

Khi headset mất tracking, **đừng chuyển toàn bộ gameplay state về New Game**. Dừng thao tác phụ thuộc pose, bảo vệ vật đang nắm, hiển thị hướng dẫn khôi phục và chỉ tiếp tục khi hệ đã có tín hiệu sẵn sàng. Nếu sản phẩm có chế độ màn hình thường, xác định rõ việc chuyển mode giữa phiên có được hỗ trợ hay phải trở về menu.

## 14. Bài thực hành: đánh giá thiết bị và bố trí XRRoomLab

**Bối cảnh:** nhóm phát triển một game giải đố không gian trong Unity. Người chơi đứng hoặc ngồi bên một **bàn ảo**, dùng controller hoặc tay để cầm ba vật nhỏ và đặt lên ba ô. Game chạy chế độ VR khi có thiết bị phù hợp; **desktop mode** là đường fallback trong sản phẩm thử nghiệm. Nếu muốn đưa bảng lên bàn thật trong MR, passthrough và spatial anchors được coi là **tính năng bổ sung có điều kiện**, không là requirement mặc định.

### Dữ kiện prototype (không phải tiêu chuẩn an toàn)

| Hạng mục | Giá trị dùng trong bài lab |
| --- | --- |
| Unity world scale | Quy ước **1 unit ≈ 1 mét**. |
| Head tracking tối thiểu cho VR mode có với tay | **6DoF** để thay đổi vị trí đầu khi quan sát và tương tác. |
| Phương thức input bắt buộc | Một đường **chọn + cầm + thả** hoạt động, mặc định controller; hand tracking tùy chọn. |
| Phương thức quan sát | Tracked head camera + stereo trên runtime được hỗ trợ. |
| Chiều cao bàn trong prototype | **0,80 m** so với world floor khi floor origin đã hiệu chuẩn. |
| Vùng thử mục tiêu | Khoảng ngang **0,45–1,25 m từ head**, height offset **-0,60 đến +0,25 m**, yaw **≤ 55°**. |
| Các chế độ | Seated, Standing; Room-scale là mở rộng, không bắt buộc. |
| Mục tiêu hiển thị thử | **90 Hz** nếu thiết bị/runtime hỗ trợ; budget lý thuyết **11,11 ms/frame**. |
| Fallback | Desktop mouse + ray từ camera, không yêu cầu XR runtime. |
| Dữ liệu đầu vào | Một bàn, ba vật, ba vùng đặt; cùng scene/gameplay rules ở mọi chế độ. |

**Lưu ý:** 0,80 m và các thông số vùng thử là **đề bài để đo**, không được đặt làm yêu cầu cố định cho mọi người. Người chơi ngồi, người có chiều cao/tầm tay khác nhau và người thuận tay trái có thể cần đổi vị trí vật/UI, hoặc dùng ray thay vì cầm trực tiếp.

### Phần A — lập ma trận tương thích

1. Chọn **một headset tham chiếu cụ thể** mà nhóm có thể build và test thực tế; ghi model/OS/runtime/refresh rate mà thiết bị công bố/hỗ trợ tại thời điểm kiểm thử.
2. Điền bảng: head tracking, left/right controller, hand tracking, room boundary, Floor/Device origin, passthrough, input profile, graphics API và cách build/sign/package.
3. Đánh dấu mỗi khả năng **Required / Optional / Not Used / Unknown**; nếu Unknown, ghi ca test cần làm thay vì tự điền “Yes”.
4. Chọn **một thiết bị cấu hình thấp nhất được cam kết hỗ trợ**, không chỉ máy mạnh nhất của nhóm. Nếu không có đủ thiết bị thật, ghi rõ gap, không báo tương thích đã xác nhận.

### Phần B — tạo rig và không gian tương tác

5. Cài XR Plug-in Management/OpenXR và cấu hình theo platform; cài Input System/XR Interaction Toolkit nếu chọn workflow đó. Chạy Project Validation, kiểm tra Console và thử build.
6. Tạo scene `XRRoomLab` gồm XR Origin, tracked camera, một bàn, ba vật tương tác, ba vị trí đặt, nút Pause/Recenter và bảng hướng dẫn world-space. Chỉ dùng **một audio listener/camera policy phù hợp**.
7. Gắn `XRRuntimeDiagnostics`, ghi runtime mode và tình trạng đầu/thiết bị sau khi vào scene. Thử log sau khi ngắt/kết nối lại một controller nếu nền tảng cho phép.
8. Gắn `XRInteractionZoneProbe`, gán tracked camera và từng vật mục tiêu. Thử trong tư thế đứng và ngồi, quan sát khi probe báo ngoài vùng rồi điều chỉnh vị trí UI hoặc cung cấp ray input. **Không dùng probe để quyết định vùng an toàn vật lý**.
9. Thử Device origin và Floor origin **chỉ trên runtime hỗ trợ**; ghi lại độ cao bàn so với head/world floor và hành vi sau recenter. Không tự thay camera pose để ép chiều cao.

### Phần C — kiểm tra tương tác, comfort và hiệu năng

10. Thực hiện **chọn – nắm – đặt – thả** bằng controller; giả lập hoặc kiểm tra thực tế việc mất tracking khi đang nắm. Hệ gameplay không được nhân đôi vật hoặc giữ object lơ lửng ở pose lỗi.
11. Nếu thiết bị có hand tracking, kiểm tra pinch/grab và fallback khi tay bị che. Nếu không có, ghi **Optional not available** thay vì cho bài thực hành thất bại.
12. Thử teleport/snap turn nếu scene cần di chuyển; người chơi ngồi phải có thể hoàn thành ba nhiệm vụ mà không cần bước thật ra khỏi vị trí.
13. Trên Player/headset thật, dùng Unity Profiler và platform counters để đo CPU/GPU frame time, p95/p99, frame spikes, tracking loss và nhiệt. So với target refresh rate đã được **xác nhận**, không đo “90 Hz” nếu thiết bị chỉ đang chạy một mode khác.
14. Chạy **desktop fallback**: UI và ba vật vẫn tương tác được bằng mouse/gamepad mapping, gameplay progression không phụ thuộc HMD pose.

### Phiếu kết quả cần nộp

| Ca | Điều cần báo | Mốc đạt |
| --- | --- | --- |
| **XR runtime** | Provider/version, trạng thái subsystem. | Khởi tạo được trên thiết bị đã cam kết. |
| **Tracking** | Pose 6DoF, mất tracking, recenter. | Không làm hỏng state/đưa camera vào vị trí không hợp lệ. |
| **Input** | Controller, hand optional, mất thiết bị. | Hoàn thành grab/release, có recovery/fallback. |
| **Không gian** | Ngồi/đứng, vị trí bàn/UI, tầm nhìn/với. | Hoàn thành puzzle không cần bước thật ngoài khu vực đã xác nhận. |
| **Comfort** | Turn/locomotion, pause, menu. | Có lựa chọn phù hợp và không ép camera/head movement. |
| **Hiệu năng** | Hz thực, GPU p95/p99, CPU, dropped frames nếu có. | So với ngân sách do nhóm xác định cho thiết bị. |
| **Privacy** | Permissions dùng thực tế, dữ liệu lưu. | Không thu camera/room/eye data không cần thiết. |
| **Fallback** | Desktop actions, UI, savegame. | Luồng chơi chính vẫn hoàn chỉnh nếu sản phẩm cam kết non-XR mode. |

**Tiêu chí đạt:** có ma trận năng lực theo thiết bị, phân biệt required/optional, XR Origin và scene world-space hoạt động trong cả seated/standing, ba thao tác tương tác hoàn thành, xử lý mất tracking hợp lý, và bằng chứng frame pacing trên **Player thật**. Những ô chưa được kiểm chứng phải ghi **Unknown/Not Tested**, không tự diễn giải log Editor thành bằng chứng hỗ trợ phần cứng.

## 15. Ma trận kiểm thử thực tế và cách xử lý lỗi

| Tình huống/triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra hoặc khắc phục |
| --- | --- | --- |
| **Headset không khởi tạo XR** | Plugin/provider sai platform, runtime không active, thiếu feature hoặc build config. | Kiểm tra XR Plug-in Management, OpenXR Project Validation và log Player. |
| **Hình ảnh hiển thị nhưng không có input** | Interaction profile/action map chưa gán hoặc device không có feature. | Kiểm tra Input System action bindings và `InputDevice` capabilities. |
| **HMD pose hợp lệ nhưng không di chuyển vị trí** | Device chỉ cung cấp orientation hoặc không có positional tracking ở thời điểm đó. | Kiểm tra feature position/tracking, không tự suy 6DoF. |
| **Camera quá thấp/cao khi ngồi** | Nhầm Device/Floor origin, offset cứng hoặc floor calibration khác. | Xem tracking mode, XR Origin/Camera Offset, test seated và recenter. |
| **Tay với không tới bàn** | Bàn/UI bố trí theo một chiều cao cơ thể duy nhất. | Cân chỉnh, hỗ trợ ray/grab từ xa, test nhiều tư thế. |
| **Object nhảy khi relocalize** | Chuyển hệ tọa độ/anchor bị cập nhật, lưu world pose sai ngữ cảnh. | Xác minh reference space, anchor lifecycle và hành vi sau tracking restore. |
| **UI rung hoặc không đọc được** | UI quá gần, bám đầu cứng, độ phân giải thấp, kích thước chữ. | Kiểm tra world-space layout trong headset, khoảng cách/contrast và render scale. |
| **Nút grab bị kẹt sau khi controller mất tracking** | Không có state cleanup/cancel hoặc callback không nhận lại. | Tách gameplay state khỏi device pose, thêm release/recovery logic. |
| **Game giật khi nhiều vật xuất hiện** | GPU stereo cost, overdraw, shader warm-up, Instantiate/physics. | CPU/GPU Timeline trên Player, tách cold vs steady-state. |
| **FPS tốt ở Editor nhưng kém trên standalone** | GPU di động, nhiệt, pipeline stereo, texture/render scale khác. | Profile trên headset đích và kiểm tra quality/reprojection. |
| **Room-scale test chạy vào vật thật** | Trò chơi giả định vùng trống quá rộng hoặc yêu cầu bước thật. | Thiết kế không cần bước thực, dùng teleport và tôn trọng guardian. |
| **Passthrough/hand/eye không khả dụng** | Thiếu extension/permission/SDK hoặc thiết bị không hỗ trợ. | Đánh dấu capability unavailable và chọn fallback. |
| **AR đặt vật nhưng trôi/lệch theo thời gian** | Tracking yếu, feature điểm ít, relocalization/anchor không ổn định. | Test nhiều bề mặt/ánh sáng, xử lý tracking loss và re-anchor. |
| **Scene desktop đòi VR controller** | Gameplay nối cứng với XR interaction component. | Ánh xạ hành động trừu tượng, UI/input adapters riêng. |
| **VSync/refresh rate nhầm khi benchmark** | Hz runtime khác cấu hình, FPS cap/reprojection che frame miss. | Thu frame timings thực và platform counters, báo đúng refresh mode. |

### Ma trận tối thiểu trước khi phát hành

Kiểm thử trên từng thiết bị có trong **danh sách hỗ trợ chính thức của sản phẩm**, hoặc nêu rõ lỗ hổng kiểm thử:

| Trục thử nghiệm | Ca bắt buộc theo tính năng được cam kết |
| --- | --- |
| **Tư thế** | Seated, standing; room-scale chỉ nếu game hỗ trợ. |
| **Chiều cao** | Nhiều vị trí đầu/tay và khi recenter. |
| **Input** | Controller chính; hand/gaze/voice khi thực sự hỗ trợ. |
| **Tracking** | Tracking ổn, tạm mất, phục hồi, kết nối lại controller. |
| **Vòng đời** | Pause/resume, đổi scene, tháo/đeo lại headset theo nền tảng, khởi động lại. |
| **Graphics** | Cảnh nhẹ/nặng, shader first-use, VFX/UI trong tầm nhìn, thermal. |
| **Networking** | Mất kết nối nếu game cần cloud/stream; offline nếu cam kết. |
| **Permissions** | Từ chối và cấp lại camera/mic/spatial features tùy trường hợp. |
| **Comfort** | Snap/smooth options, UI, teleport, cancel/exit, seated accessibility. |
| **Fallback** | Không có XR runtime/HMD nếu sản phẩm cam kết chế độ non-XR. |

Không chạy một lần trên XR Device Simulator rồi đánh dấu toàn bộ ma trận PASS. Môi trường mô phỏng hữu ích để kiểm tra logic lựa chọn/hover và input bindings, nhưng không phản ánh chính xác **trọng lượng thiết bị, tracking occlusion, latency, optics, thermal hay ranh giới vật lý**.

## 16. Tự kiểm tra kiến thức

1. Khi nào XR là yêu cầu hợp lý của gameplay, và khi nào chỉ là tính năng tùy chọn?
2. VR, MR và mobile AR khác nhau về môi trường hiển thị và loại dữ liệu thiết bị nào?
3. Vì sao không thể dùng tên headset như một bảo đảm có hand tracking/eye tracking/passthrough?
4. `3DoF` và `6DoF` khác nhau thế nào? Một game buộc người chơi cúi nhặt vật có yêu cầu gì?
5. Vì sao trong XR không nên di chuyển trực tiếp tracked Camera mỗi frame để tạo locomotion?
6. Tracking origin Device khác Floor thế nào, và vì sao không được giả định Y = 0 luôn là sàn thật?
7. `InputDevice.isValid` có xác nhận mọi pose/controller feature đều có không?
8. Vì sao `TryGetFeatureValue` cần kiểm tra giá trị trả về, không chỉ dùng `out position`?
9. Tại sao vùng 0,45–1,25 m trong bài chỉ là prototype, không phải safe reach rule?
10. World-locked UI và head-locked UI có đánh đổi gì?
11. Vì sao một game hỗ trợ seated nên có ray input/teleport hoặc giải pháp thay thế direct grab?
12. Ở 90 Hz, ngân sách lý thuyết là bao nhiêu ms/frame? Nó có bằng toàn bộ thời gian GPU được phép dùng không?
13. Nếu FPS trong Editor ổn nhưng headset có dropped frames, nên thu những bằng chứng nào?
14. Vì sao passthrough, eye tracking và spatial mapping cần xem xét privacy riêng?
15. AR Foundation trên mobile AR có giống cấu hình OpenXR VR headset không?
16. Khi mất tracking giữa lúc nắm vật, gameplay cần quan tâm điều gì ngoài việc camera có tiếp tục vẽ không?

**Gợi ý tự đối chiếu:**

1. Dùng XR khi hiện diện/độ sâu/tương tác không gian phục vụ mục tiêu; nếu không, cân nhắc màn hình thường hoặc chế độ tùy chọn.
2. VR thay thế môi trường nhìn; MR kết hợp thế giới thật/nội dung số; mobile AR dùng camera/motion tracking trên điện thoại, các provider có khác biệt.
3. Runtime, firmware, extension, permissions và bộ điều khiển có thể khác nhau.
4. 3DoF chỉ có orientation; 6DoF có position + orientation. Game cúi/với theo pose cần positional tracking và input phù hợp.
5. Tracked HMD pose phải do XR runtime cập nhật; locomotion nên qua XR Origin/rig để tránh xung đột tracking.
6. Floor tham chiếu sàn theo runtime hiệu chuẩn; Device không bảo đảm sàn ở Y = 0; cần offset/calibration và xác nhận hỗ trợ.
7. **Không.** Phải kiểm tra từng feature và trạng thái hiện hành.
8. `TryGetFeatureValue` có thể trả false, `out` khi đó không phải phép đo pose thật.
9. Tầm với thay đổi theo vai/tay/tư thế và thiết bị; cần người dùng thật và phương thức tương tác thay thế.
10. World-locked ổn định trong scene nhưng có thể ngoài tầm nhìn; head-locked luôn theo người chơi nhưng dễ che/mỏi mắt nếu lạm dụng.
11. Người ngồi có giới hạn với tay và bước thật; tương tác từ xa giúp hoàn thành nhiệm vụ.
12. **1000/90 ≈ 11,11 ms** lý thuyết; hệ compositor và phần cứng cần dự phòng.
13. GPU/CPU frame time Player, refresh thực, dropped/reprojected frames, tracking status, nhiệt và platform log.
14. Chúng có thể liên quan camera/phòng thật/gaze, cần quyền, mục đích sử dụng rõ và retention giới hạn.
15. **Không.** Mobile AR thường dùng AR Foundation + provider ARKit/ARCore; VR OpenXR là pipeline/runtime khác.
16. Phải bảo toàn state/ownership, dừng hoặc cancel thao tác an toàn, cho phép khôi phục/reconnect.

**Kết luận:** đánh giá XR trong Unity không chỉ là chọn headset hoặc bật OpenXR. Hãy xác định **năng lực bắt buộc, phương thức input thay thế, tracking origin, khu vực chơi và giới hạn thiết bị**, sau đó thiết kế scene/XR Origin theo trải nghiệm seated/standing/room-scale thực tế. Kết hợp chẩn đoán runtime, kiểm tra vùng tương tác có điều kiện, quy tắc comfort/privacy và profiling CPU/GPU trên **Player của thiết bị đích**. Nếu XR chỉ là tùy chọn, giữ gameplay state độc lập với thiết bị để có đường fallback rõ ràng; chỉ công bố hỗ trợ khi đã kiểm thử trên cấu hình phần cứng và runtime được cam kết.
