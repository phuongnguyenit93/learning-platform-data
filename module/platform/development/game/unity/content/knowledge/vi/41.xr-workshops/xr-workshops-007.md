# Dùng AR Foundation để phát hiện mặt phẳng và raycast vị trí đặt nội dung trên môi trường thật

Một ứng dụng AR (Augmented Reality) trong Unity có thể đặt mô hình chiếc đèn lên mặt bàn thật: người dùng hướng điện thoại vào bàn, hệ thống **ước lượng mặt phẳng** từ camera và cảm biến, sau đó người dùng **chạm vào màn hình** để chọn vị trí đặt. Nhìn bên ngoài, thao tác giống “chạm để tạo prefab”; bên trong là chuỗi phụ thuộc vào quyền camera, tracking, **AR plane**, **AR raycast**, hệ tọa độ và vòng đời scene. Nếu bỏ qua một mắt xích, mô hình có thể xuất hiện giữa không trung, trượt khỏi bàn hoặc biến mất sau khi phiên tracking được đặt lại.

Bài thuộc chương **Thực hành XR** của module **GAME_UNITY**. Chúng ta xây một workshop *AR Table Placement* bằng **Unity AR Foundation**, lựa chọn ARCore/ARKit provider theo thiết bị, tổ chức XR Origin và AR Session, phát hiện bề mặt thật, xử lý touch input, đặt **một** GameObject từ prefab, rồi đo kiểm trên Player. Nội dung phù hợp mục tiêu phát triển scene, GameObject/prefab, C# và MonoBehaviour, tích hợp hiển thị và kiểm thử trên thiết bị đích; không yêu cầu viết một hệ SLAM hoặc machine-learning plane detector.

**Sau bài học, bạn có thể:**

- Giải thích vì sao AR Foundation cần **AR provider** và thiết bị thật, không phải chỉ một camera Unity.
- Cấu hình **AR Session, XR Origin (AR), AR Camera, ARPlaneManager, ARRaycastManager** và các quyền nền tảng.
- Phân biệt **plane detection**, **plane boundary**, **AR raycast** và **Physics.Raycast**.
- Từ điểm chạm trên màn hình, chọn `ARRaycastHit` thuộc polygon của mặt phẳng đang được tracking và đặt prefab ở `Pose` phù hợp.
- Xử lý UI, tracking chưa sẵn, mặt phẳng bị cập nhật/hợp nhất, thao tác đặt lại và quản lý instance.
- Biết khi nào cần **AR Anchor**, occlusion, light estimation, collider hoặc cơ chế xác nhận/đổi vị trí.
- Xây checklist kiểm thử bàn thật: thiết bị hỗ trợ, ánh sáng, phản chiếu, tracking loss, FPS, nhiệt, quyền camera và vòng đời ứng dụng.

## 1. Từ camera thật đến một điểm đặt trong Unity

Camera cung cấp hình ảnh môi trường, nhưng chỉ hình ảnh **chưa đủ** để biết một pixel nằm ở đâu trong không gian 3D. AR SDK kết hợp các tín hiệu cảm biến và thuật toán theo dõi để ước lượng **pose camera** và các đối tượng môi trường có thể nhận diện, chẳng hạn mặt phẳng ngang/đứng. AR Foundation là lớp API Unity truy cập khả năng do provider như **ARCore** hoặc **ARKit** cung cấp.

```mermaid
flowchart TD
    A["Thiết bị: camera + cảm biến + AR provider"] --> B["AR Session: tracking và thế giới được ước lượng"]
    B --> C["XR Origin + AR Camera: pose của người dùng"]
    B --> D["ARPlaneManager: các ARPlane đang được theo dõi"]
    E["Điểm chạm trên màn hình"] --> F["ARRaycastManager.Raycast"]
    D --> F
    C --> F
    F --> G{"Hit nằm trong plane polygon hợp lệ?"}
    G -->|Không| H["Giữ nguyên cảnh + hướng dẫn quét bề mặt"]
    G -->|Có| I["Chọn Pose → đặt hoặc di chuyển prefab"]
    I --> J["Theo dõi drift, UX, frame time và lifecycle"]
```

| Khái niệm | Ý nghĩa | Không nên hiểu nhầm |
| --- | --- | --- |
| **AR Session** | Vòng đời và trạng thái phiên tracking AR. | Khởi tạo xong có nghĩa đã phát hiện bàn/sàn. |
| **XR Origin** | Liên hệ hệ tọa độ tracking với Unity world. | Có thể di chuyển camera con tùy tiện mà không ảnh hưởng tracking. |
| **ARPlane** | Bề mặt phẳng **được ước lượng** và cập nhật theo thời gian. | Collider hay hình học thật tuyệt đối chính xác. |
| **ARPlaneManager** | Tạo/cập nhật/quản lý các trackable mặt phẳng. | Bất cứ scene nào cũng tự có plane nếu chưa bật manager/provider. |
| **ARRaycastManager** | Query từ điểm/một tia vào các trackable AR được provider hỗ trợ. | Giống hoàn toàn `Physics.Raycast` vào Collider Unity. |
| **ARRaycastHit** | Kết quả hit chứa pose, loại trackable và ID liên quan. | Vị trí đó đã có đủ diện tích để đặt một mô hình lớn. |
| **AR Anchor** | Theo dõi một pose gắn với môi trường theo cách provider hỗ trợ. | Đảm bảo tuyệt đối không có drift hoặc luôn tồn tại qua phiên. |

**Đầu ra workshop:** người chơi chạm vào vùng mặt bàn đã được phát hiện để đặt một mô hình cốc/đèn ở đúng tỷ lệ. Nếu chưa có mặt phẳng hợp lệ, **không tạo prefab** và hiển thị trạng thái hướng dẫn. Khi chạm lần nữa lên một mặt phẳng hợp lệ, di chuyển instance hiện có thay vì liên tục sinh object mới.

## 2. Kiểm tra nền tảng và phiên bản trước khi làm

AR Foundation **không tự cung cấp thuật toán tracking**. Project phải có package provider tương thích với nền tảng, thiết bị được hỗ trợ và các điều kiện hệ điều hành/runtime cần thiết.

| Mục | Android AR | iOS AR |
| --- | --- | --- |
| Lớp Unity dùng trong workshop | **AR Foundation**. | **AR Foundation**. |
| Provider phổ biến | **Google ARCore XR Plugin**. | **Apple ARKit XR Plugin**. |
| Thiết bị | Android thuộc danh sách hỗ trợ AR của provider, có camera/cảm biến tương thích. | iPhone/iPad và phiên bản iOS có hỗ trợ tính năng AR đang dùng. |
| Quyền và dịch vụ | Camera; có thể cần dịch vụ/phiên bản AR của nền tảng. | Camera usage description và quyền theo yêu cầu của hệ thống. |
| Build | Cấu hình Android, architecture, graphics API, minimum OS theo tài liệu của provider. | Cấu hình iOS, signing/provisioning và yêu cầu của ARKit/Xcode. |
| Plane/raycast | Khả năng và độ ổn định tùy model, ánh sáng và provider. | Khả năng và độ ổn định tùy model, ánh sáng và provider. |

**Trước khi khóa phiên bản:** kiểm tra trong **Package Manager** rằng **AR Foundation**, provider ARCore/ARKit, XR Plug-in Management và **Input System** đang tương thích với Unity Editor dự án. Một số tên component, sample prefab, events (`planesChanged` so với các API `trackablesChanged`) và quy trình setup khác nhau giữa AR Foundation 5.x/6.x. Bài dùng những API cơ sở thường gặp ở các thế hệ này; nếu một API bị đổi, đối chiếu đúng tài liệu của **package version đã cài**, không ghép mã từ các phiên bản bất kỳ.

### Checklist khởi tạo project

1. Chuyển **Build Target** sang Android hoặc iOS theo thiết bị thử nghiệm.
2. Cài **AR Foundation** và **provider tương ứng**; bật XR loader/plugin phù hợp trong XR Plug-in Management theo hướng dẫn package.
3. Cài **Input System** và cấu hình Active Input Handling có hỗ trợ Input System; mã touch ở bài **không dùng Legacy `Input.GetTouch`**.
4. Thiết lập **quyền camera**, minimum OS, graphics API và kiến trúc build theo provider. Trên iOS phải cấu hình mô tả mục đích camera cho người dùng; trên Android xác minh AR runtime/service và permission khi chạy.
5. Dùng template/sample AR của **đúng package version** để tạo XR Origin (AR) hoặc sắp hierarchy tương ứng.
6. Chạy **Project Validation** hoặc kiểm tra tương đương nếu package/provider cung cấp. Build và triển khai **lên điện thoại/tablet AR hỗ trợ thật**.

**Không coi Unity Editor Game View là bằng chứng AR hoạt động:** nếu không có simulation setup phù hợp, Editor không có camera/tracking/bề mặt thật của thiết bị. XR Simulation có thể dùng thử logic UI/scene nhưng không thể chứng minh tracking trong ánh sáng yếu, permission, thermal hoặc camera feed trên máy thật.

## 3. Tổ chức scene AR và vòng đời tracking

Scene `ARTablePlacement` được tối giản: một phiên AR, một rig camera, hai manager và các object UI/gameplay riêng.

```text
ARTablePlacement.unity
├── AR Session
│   └── ARSession
├── XR Origin (AR) / XR Origin (Mobile AR)
│   ├── ARPlaneManager
│   ├── ARRaycastManager
│   └── Camera Offset / Camera Floor Offset (theo prefab/phiên bản)
│       └── AR Camera
│           ├── Camera
│           ├── ARCameraManager
│           ├── ARCameraBackground
│           └── Tracked Pose Driver (hoặc pose driver tương đương)
├── PlacementController
│   └── ARTapPlacement
├── ContentRoot (tùy chọn, world-space root)
└── Canvas (mô tả hướng dẫn + nút Đặt lại + trạng thái)
```

**Tùy phiên bản template, một số component nằm trên root XR Origin, Camera Offset hoặc GameObject khác.** Điều bắt buộc về mặt chức năng là: AR Session có thể chạy, AR camera nhận tracking và vẽ nền thật, PlaneManager quản lý plane trackables, RaycastManager có thể query chúng.

### Cấu hình Inspector theo thứ tự

1. **AR Session:** giữ đúng một phiên và kiểm soát start/stop theo scene/app lifecycle. Nếu app có nhiều scene AR, phải thiết kế chuyển scene để không tạo trùng session vô tình.
2. **XR Origin:** không tùy tiện thay đổi scale camera/rig; quy ước **1 Unity unit ≈ 1 mét** cho nội dung AR với kích thước thật. Xác nhận origin được package tạo đúng.
3. **AR Camera:** kiểm tra `ARCameraBackground` hiển thị camera feed; camera culling/clear settings theo mẫu provider. Không đặt background ảnh giả rồi tuyên bố passthrough đang hoạt động.
4. **ARPlaneManager:** bật tìm **Horizontal** cho mặt bàn/sàn; nếu sản phẩm cần treo tranh, thử **Vertical** riêng. Có thể gán **Plane Prefab** gồm visualization để người học thấy vùng đang được phát hiện.
5. **ARRaycastManager:** gắn vào rig theo hướng dẫn package và kéo tham chiếu vào controller.
6. **PlacementController:** kéo AR Camera, PlaneManager, RaycastManager, content prefab, Canvas và danh sách các vùng UI chặn touch.

**ARPlaneManager.requestedDetectionMode** và **currentDetectionMode** cần phân biệt: game có thể yêu cầu horizontal, nhưng provider mới quyết định mode thực tế hỗ trợ. Đừng cho phép đặt vật lên tường nếu interaction rule thiết kế chỉ dành cho mặt phẳng ngang hướng lên.

### Các trạng thái cần hiển thị

| Trạng thái thực tế | UI phù hợp | Hành động đặt vật |
| --- | --- | --- |
| Chưa có quyền camera/runtime chưa sẵn | Yêu cầu quyền, thông báo tương thích. | Không đặt. |
| `ARSession` đang khởi tạo hoặc tracking hạn chế | “Di chuyển điện thoại nhẹ để nhận diện môi trường”. | Chờ. |
| Tracking hoạt động nhưng chưa có mặt phẳng phù hợp | “Quét mặt bàn/sàn có hoa văn, đủ sáng”. | Chờ. |
| Có mặt phẳng hợp lệ | Hiện vùng gợi ý/reticle (nếu có). | Cho phép chạm để đặt. |
| Đã đặt vật | Hiện nút Xóa/Đặt lại/Điều chỉnh. | Di chuyển hoặc xác nhận theo UX. |
| Mất tracking hoặc reset phiên | Tạm dừng thao tác và thông báo. | Không tiếp tục lấy pose cũ làm dữ liệu mới. |

## 4. Phát hiện ARPlane: nhận dạng là ước lượng liên tục

Khi AR provider phát hiện một vùng mặt phẳng, `ARPlaneManager` tạo/duy trì `ARPlane` tương ứng. Mặt phẳng có thể **thay đổi kích thước/boundary**, thay tracking state hoặc bị **subsumed** bởi một mặt phẳng khác khi mô hình môi trường được điều chỉnh.

| Thuộc tính/khái niệm | Dùng để làm gì? | Điều phải nhớ |
| --- | --- | --- |
| `ARPlane.trackableId` | Định danh trackable trong phiên. | Không phải ID bền vững xuyên mọi lần reset app. |
| `ARPlane.trackingState` | Kiểm tra provider còn theo dõi hợp lệ không. | `Limited/None` không tương đương `Tracking`. |
| `ARPlane.alignment` | Phân biệt mặt phẳng ngang hướng lên/xuống, đứng... | Đặt đồ lên bàn cần **HorizontalUp** theo bài. |
| `ARPlane.boundary` | Polygon 2D ước lượng của mặt phẳng. | Có thể thay đổi qua thời gian và không bao trùm mọi mép thật. |
| `ARPlane.size` | Kích thước vùng bao ước lượng. | Rectangle bounds không bằng vùng polygon chắc chắn chứa vật. |
| `ARPlane.subsumedBy` | Một plane đã được hợp nhất vào plane khác. | Không tiếp tục coi plane cũ là bề mặt độc lập đáng tin. |

### Plane prefab chỉ là cách hiển thị

**Plane detection** là công việc của provider/manager; **plane visualization** là mesh/line/transparent overlay do ứng dụng chọn. Bạn có thể:

- Dùng plane prefab mẫu tương thích với package để tô nhẹ vùng phát hiện, giúp người học hiểu đang có mặt phẳng nào.
- Khi người chơi đã đặt vật, ẩn **MeshRenderer/visualization** mà vẫn giữ các trackable và RaycastManager hoạt động.
- Không giả định mesh visualization có collider Unity. Muốn physics thật cho virtual objects, cần collision geometry phù hợp hoặc một hệ va chạm riêng.
- Tránh tạo một vật thể thật từ mỗi lần plane boundary cập nhật; plane update **không phải lệnh Spawn Prefab**.

Một mặt bàn bóng/phản chiếu, ít texture hoặc ánh sáng thấp có thể khiến provider chưa xác định được mặt phẳng. Đây là giới hạn tracking, không phải dấu hiệu code phải tạo một “sàn tưởng tượng” ở `y=0` để che lỗi.

## 5. Raycast trên trackable AR khác gì Physics.Raycast?

`ARRaycastManager.Raycast(screenPoint, hits, TrackableType.PlaneWithinPolygon)` dùng điểm màn hình và hệ camera AR để lấy những **vị trí được provider đánh trúng** trên các bề mặt trackable theo bộ lọc. Kết quả thường được sắp theo khoảng cách; vẫn nên **kiểm tra từng kết quả** trước khi chọn.

| Cơ chế | Truy vấn vào | Phù hợp với |
| --- | --- | --- |
| `ARRaycastManager.Raycast` | AR planes/feature points/depth tùy `TrackableType` và provider. | Đặt nội dung theo môi trường thật. |
| `Physics.Raycast` | Collider Unity có trong PhysicsScene tương ứng. | Chọn đồ ảo/mesh/collider đã đặt trong Unity. |
| `Physics2D.Raycast` | Collider2D của Physics2D. | Gameplay 2D, không tự phát hiện bàn thật. |
| UI raycast | Graphic/UI elements trong EventSystem. | Ngăn touch bấm nút UI làm đồng thời đặt vật AR. |

**Không dùng `Physics.Raycast(arCamera.ScreenPointToRay(...))` để “phát hiện mặt bàn thật”** khi chưa có collider biểu diễn bàn. ARRaycast làm việc với hệ trackables của provider; Physics.Raycast làm việc với các Collider do Unity biết. Hai cơ chế có thể phối hợp: ARRaycast đặt chiếc cốc trên bàn, Physics.Raycast chọn chiếc cốc có collider để tương tác trong game.

### Lựa chọn TrackableType

- `PlaneWithinPolygon`: yêu cầu điểm rơi **nằm trong polygon ước lượng** của một plane; thích hợp cho bài đặt vật lên bàn/sàn.
- `PlaneWithinBounds`: dựa vào vùng bounds của plane, có thể rộng hơn polygon thực ước lượng; không nên dùng để khẳng định vị trí nằm trên phần bề mặt đã thấy rõ.
- `FeaturePoint`: vị trí điểm đặc trưng; không đại diện một mặt bàn bằng phẳng, độ ổn định/kích thước khác.
- `Depth` hoặc dữ liệu tương đương: phụ thuộc provider/thiết bị/phiên bản và chất lượng depth; cần flow riêng nếu áp dụng.

**Giới hạn quan trọng:** `PlaneWithinPolygon` chỉ bảo đảm **tâm điểm hit** nằm trong polygon theo provider, không bảo đảm **toàn bộ footprint** của một prefab rộng 1,5 m đều nằm trên mặt bàn. Với mô hình lớn, cần kiểm tra polygon/mép bàn hoặc yêu cầu người dùng xác nhận, không chỉ dùng tâm.

## 6. Thiết kế tương tác chạm để đặt vật

Luồng UX đơn giản của workshop:

```text
Chạm lên màn hình
  → TouchPhase.Began?
  → Touch đang nằm trên nút UI?
  → AR Session đang tracking?
  → ARRaycast vào PlaneWithinPolygon?
  → ARPlane còn Tracking, HorizontalUp, chưa subsumed?
  → Lấy Pose vị trí hit
  → Xác định rotation của prefab theo luật chơi
  → Tạo một instance hoặc di chuyển instance đang có
  → Hiện hướng dẫn Xóa/Đặt lại
```

**Các quyết định thiết kế trước khi viết C#:**

1. **Chạm ở đâu để đặt?** Dùng touch màn hình đã bắt đầu, hoặc reticle ở tâm camera nếu game không dùng touch. Đừng trộn hai kiểu input trong một nút mà không mô tả rõ.
2. **Đặt mấy object?** Workshop giữ tối đa **một** instance. Game decor thực tế có thể cần danh sách objects, undo, selection và hạn mức.
3. **Đặt trên mặt gì?** Bài này chỉ chọn plane `HorizontalUp`; hệ treo tranh cần test vertical và rotation khác.
4. **Xoay vật thế nào?** `ARRaycastHit.pose.rotation` biểu thị orientation do provider trả về; không mặc định nó bằng rotation mà prefab “mặt trước hướng người dùng” cần. Bài chọn rotation quanh world Y để một prefab có forward +Z nhìn về phía camera.
5. **Ngăn touch UI ra sao?** Chỉ định những `RectTransform` thực sự chiếm vùng bấm (nút Xóa, nút Hướng dẫn). Không chặn toàn màn hình bằng cả Canvas root.
6. **Khi tracking biến mất?** Không thực hiện raycast đặt mới; có thể tạm giữ hình ảnh cũ nhưng báo trạng thái không chắc chắn. Không khẳng định vị trí vẫn chính xác.

**Tỷ lệ:** dùng prefab nhỏ có đáy/phần pivot gần vị trí chạm, ví dụ cốc cao khoảng **0,20 Unity unit** với giả định 1 unit ≈ 1 mét. Nếu pivot nằm giữa vật thể, có thể cần offset để đáy không chìm vào bàn. Đó là điều chỉnh **hình học prefab**, không nên tự cộng bừa `0.5f` vào tọa độ Y cho mọi model.

## 7. Ví dụ C#: chạm để đặt hoặc di chuyển prefab trên ARPlane

Đây là ví dụ hoàn chỉnh dành cho **Input System + Enhanced Touch**. Tạo file **`ARTapPlacement.cs`** trong thư mục runtime script. Yêu cầu:

- AR Foundation cùng provider AR đang chạy.
- Package **Input System** bật trong project.
- AR Session, XR Origin, AR Camera, ARPlaneManager và ARRaycastManager đã tham chiếu trong Inspector.
- Prefab đã có scale/pivot phù hợp và một Canvas chứa các nút UI nếu cần.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem.EnhancedTouch;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;
using Touch = UnityEngine.InputSystem.EnhancedTouch.Touch;
using InputTouchPhase = UnityEngine.InputSystem.TouchPhase;

public sealed class ARTapPlacement : MonoBehaviour
{
    [Header("AR dependencies")]
    [SerializeField] private ARRaycastManager raycastManager;
    [SerializeField] private ARPlaneManager planeManager;
    [SerializeField] private Camera arCamera;

    [Header("Virtual content")]
    [SerializeField] private GameObject contentPrefab;
    [SerializeField] private Transform contentRoot;
    [SerializeField] private bool allowReposition = true;

    [Header("UI regions blocking placement")]
    [SerializeField] private Canvas uiCanvas;
    [SerializeField] private RectTransform[] uiBlockingRects;

    private readonly List<ARRaycastHit> hits =
        new List<ARRaycastHit>(8);
    private GameObject placedInstance;

    private void OnEnable()
    {
        EnhancedTouchSupport.Enable();
    }

    private void OnDisable()
    {
        EnhancedTouchSupport.Disable();
    }

    private void Update()
    {
        // SessionTracking là điều kiện cơ bản, chưa bảo đảm có plane.
        if (ARSession.state != ARSessionState.SessionTracking ||
            raycastManager == null ||
            planeManager == null ||
            arCamera == null ||
            contentPrefab == null)
            return;

        // Một điểm chạm mới; không xử lý gesture/drag hai ngón.
        var touches = Touch.activeTouches;
        if (touches.Count != 1)
            return;

        Touch touch = touches[0];
        if (touch.phase != InputTouchPhase.Began)
            return;

        Vector2 screenPosition = touch.screenPosition;
        if (IsTouchBlockedByUi(screenPosition))
            return;

        if (!allowReposition && placedInstance != null)
            return;

        hits.Clear();
        bool found = raycastManager.Raycast(
            screenPosition,
            hits,
            TrackableType.PlaneWithinPolygon);

        if (!found)
            return;

        // Không tin hit đầu tiên tuyệt đối: lọc plane theo luật chơi.
        foreach (ARRaycastHit hit in hits)
        {
            ARPlane plane = planeManager.GetPlane(hit.trackableId);
            if (plane == null ||
                plane.trackingState != TrackingState.Tracking ||
                plane.subsumedBy != null ||
                plane.alignment != PlaneAlignment.HorizontalUp)
                continue;

            Quaternion rotation = RotationFacingUser();
            PlaceOrMove(hit.pose.position, rotation);
            break;
        }
    }

    private Quaternion RotationFacingUser()
    {
        // Prefab cần trục local +Z là mặt trước.
        Vector3 toViewer = Vector3.ProjectOnPlane(
            -arCamera.transform.forward, Vector3.up);

        if (toViewer.sqrMagnitude < 0.0001f)
            toViewer = Vector3.forward;

        return Quaternion.LookRotation(
            toViewer.normalized, Vector3.up);
    }

    private void PlaceOrMove(Vector3 position, Quaternion rotation)
    {
        if (placedInstance == null)
        {
            placedInstance = Instantiate(
                contentPrefab, position, rotation, contentRoot);
        }
        else
        {
            placedInstance.transform.SetPositionAndRotation(
                position, rotation);
        }
    }

    private bool IsTouchBlockedByUi(Vector2 screenPosition)
    {
        if (uiBlockingRects == null)
            return false;

        Camera uiCamera = null;
        if (uiCanvas != null &&
            uiCanvas.renderMode != RenderMode.ScreenSpaceOverlay)
            uiCamera = uiCanvas.worldCamera;

        foreach (RectTransform rect in uiBlockingRects)
        {
            if (rect == null || !rect.gameObject.activeInHierarchy)
                continue;

            if (RectTransformUtility.RectangleContainsScreenPoint(
                rect, screenPosition, uiCamera))
                return true;
        }

        return false;
    }

    // Có thể liên kết với Button.onClick trong Inspector.
    public void RemovePlacedContent()
    {
        if (placedInstance == null)
            return;

        Destroy(placedInstance);
        placedInstance = null;
    }
}
```

### Kết nối Inspector và chạy

1. Tạo GameObject `PlacementController`, gắn `ARTapPlacement`.
2. Kéo `XR Origin/ARRaycastManager`, `XR Origin/ARPlaneManager` và `AR Camera` vào các field tương ứng.
3. Kéo Prefab `PlaceableCup`/`PlaceableLamp`. Chọn kích thước vật lý hợp lý, pivot tại chân vật hoặc làm child offset rõ ràng.
4. Tạo một `ContentRoot` trong scene AR, có Transform identity (position 0, rotation identity, scale 1) nếu dùng. **Không parent prefab đặt được trực tiếp vào ARPlane visualization**; ARPlane có thể thay kích thước/hợp nhất.
5. Nếu có nút **Xóa**, kéo `RectTransform` của nút vào `uiBlockingRects`, gán `uiCanvas`; gắn `Button.onClick` tới `RemovePlacedContent()`. Với Canvas Screen Space - Overlay, không cần UI camera.
6. Bật `ARPlaneManager` nhận diện Horizontal; dùng Plane Prefab có visual overlay mờ để nhìn vùng quét.
7. Build lên điện thoại AR hỗ trợ. Quét bàn đủ sáng, chạm vào polygon plane. Mô hình phải xuất hiện ở vị trí hit; chạm lần nữa sẽ di chuyển **cùng một instance**.

### Vì sao mã viết như vậy?

- `EnhancedTouchSupport.Enable()` kích hoạt Enhanced Touch trong thời gian component hoạt động; `Disable()` trả lại khi không dùng. Nếu app có nhiều hệ input, hãy quản lý vòng đời theo policy chung.
- `TouchPhase.Began` chỉ xử lý một lần lúc chạm bắt đầu; không tạo lại vật ở mọi frame khi tay còn trên màn hình.
- `ARRaycastHit` list **được tái sử dụng**, không tạo `new List<...>` mỗi lần cập nhật; raycast chỉ xảy ra khi có chạm.
- `PlaneWithinPolygon` bảo đảm tâm hit nằm trong polygon provider ước lượng; `GetPlane(trackableId)` cho phép xác minh **tracking/alignment/subsumption**.
- `PlaceOrMove` tạo tối đa một instance, hạn chế instantiate lặp; vẫn cần giới hạn nguồn lực nếu game sau này cho đặt nhiều vật.
- `IsTouchBlockedByUi` là **bộ lọc vùng hình chữ nhật UI**, không phải một EventSystem graphic raycast đầy đủ. Nếu giao diện phức tạp, dùng input/pointer IDs tương ứng với Input System UI module và một chính sách lọc UI đáng tin.
- `RotationFacingUser` dành cho prefab đứng trên bề mặt ngang, mặt trước theo +Z. Với vật cần bám vào tường, nghiêng theo surface normal hoặc nằm phẳng như thảm, phải tính rotation theo luật khác.

**Giới hạn:** mã này không triển khai ARAnchor, kiểm tra footprint của object lớn, relocalization recovery, màn hình báo lỗi hoàn chỉnh hay gesture xoay/thu phóng. Nó cũng không có nghĩa khi `ARSession.state = SessionTracking` thì mọi hit đều chính xác; phải kiểm thử tracking và UX trên máy thật.

## 8. Khi nào prefab đặt xong vẫn có thể bị trôi?

Một mặt phẳng AR được **ước lượng liên tục**. Khi camera di chuyển, provider có thể điều chỉnh vị trí/biên plane; một `Pose` lấy từ raycast ở thời điểm \(t_0\) không phải “tọa độ toàn cầu bất biến”.

| Tình huống | Biểu hiện | Hướng xử lý |
| --- | --- | --- |
| Tracking tạm yếu | Vật có thể trượt/tạm lệch so với bàn. | Báo tracking hạn chế; tạm vô hiệu thao tác chính xác. |
| Người dùng recenter/reset AR Session | Hệ tọa độ phiên có thể đổi, trackable IDs không còn như cũ. | Có cơ chế đặt lại hoặc khôi phục pose theo khả năng provider. |
| ARPlane boundary được cập nhật | Vùng polygon nở/thu, tâm hit trước đó gần mép. | Chỉ đặt khi polygon hợp lệ và có khoảng đệm cho vật. |
| Plane bị `subsumedBy` | Một plane nhỏ nhập vào plane lớn. | Theo dõi plane hiện hành, đừng coi ID cũ là ổn định mãi. |
| Object đứng trên mép bàn | Pivot/tâm nằm trong polygon nhưng chân vật vượt mép. | Đánh giá footprint/clearance; yêu cầu người dùng đổi vị trí. |
| Camera mất track rồi lấy lại | Mốc world và mô hình môi trường có thể được điều chỉnh. | Kiểm tra lại alignment, sẵn sàng và khả năng gắn anchor. |

### ARAnchor dùng để làm gì?

Trong sản phẩm thực, có thể dùng **ARAnchorManager** và API anchor phù hợp package/provider để gắn pose nội dung vào một mốc được hệ tracking duy trì. Một số hệ hỗ trợ gắn anchor vào plane; một số dùng anchor độc lập. **API thêm/gắn anchor đã thay đổi giữa các phiên bản AR Foundation**, vì vậy workshop không giả định một tên method duy nhất cho mọi dự án. Luồng đúng về ý tưởng:

```text
Touch + ARRaycast → candidate Pose trên ARPlane
      ↓
Kiểm tra tracking + diện tích + điều kiện sử dụng
      ↓
Tạo/attach anchor (nếu provider và thiết kế cần)
      ↓
Chờ/kiểm tra anchor tracking thành công
      ↓
Gắn content vào anchor hoặc duy trì pose theo anchor
      ↓
Khi xóa content: gỡ reference/anchor theo đúng API
```

**Anchor không bảo đảm zero drift, không mặc nhiên lưu xuyên lần mở ứng dụng, và không giống spatial anchor được persist lên cloud.** Nếu cần đặt vật trở lại **đúng vị trí phòng sau khi đóng app**, phải thiết kế cơ chế lưu/khôi phục anchor được provider hỗ trợ và xử lý relocalization thất bại, permissions và quyền riêng tư. Không chỉ lưu `transform.position` trong PlayerPrefs rồi kỳ vọng nó luôn khớp bàn thật ngày hôm sau.

## 9. Kiểm tra kích thước bề mặt trước khi đặt mô hình lớn

`PlaneWithinPolygon` là điều kiện tốt để chọn **một điểm**, nhưng một chiếc bàn nhỏ không tự đủ chỗ cho tủ rộng 1 mét. Có ba lớp đánh giá:

1. **Tâm:** `ARRaycastHit.pose.position` nằm trong polygon theo provider.
2. **Footprint:** phần đáy mô hình nằm trong polygon với một **khoảng cách an toàn tới mép ước lượng**.
3. **Ngữ cảnh:** bề mặt thật có vật cản, có ổn định và hợp lý để đặt đối tượng đó không?

Một ví dụ mô hình cốc có đáy rộng 0,08 m có thể chấp nhận trên bàn 0,6 m; một sofa có footprint 2,0 × 0,9 m thì không thể chỉ kiểm tra điểm giữa. Có thể:

- Dùng polygon boundary của `ARPlane` (chú ý tọa độ boundary thường là **2D local-space plane**) để kiểm tra các góc/cạnh footprint sau khi biến đổi đúng hệ tọa độ.
- Yêu cầu **khoảng đệm** giữa đáy vật và mép polygon ước lượng; đặt mức đệm theo sản phẩm và sai số quan sát, không coi nó là con số chuẩn.
- Với nội dung cần tương tác vật lý, cân nhắc depth/scene understanding và kiểm tra vùng trống nếu thiết bị hỗ trợ; AR plane riêng không cho biết mọi vật cản trên bàn.
- Khi dữ liệu chưa đủ, hiển thị **preview không hợp lệ** thay vì ép vị trí ước lượng.

**Không so `plane.size` với chiều rộng prefab rồi kết luận footprint nằm trọn trong plane:** `size` là vùng bao, polygon có thể không đầy đủ hoặc méo. Bài lab dùng mô hình nhỏ để tập trung vào raycast trước; đánh giá footprint là bước mở rộng cho game nội thất.

## 10. Chẩn đoán AR Session và số plane đang theo dõi

Một lỗi thông dụng là người học chạm nhiều lần nhưng không thấy vật: **camera được cấp quyền nhưng AR provider chưa có mặt phẳng hợp lệ**, hoặc màn UI chặn toàn bộ touch. Nên có một công cụ báo tình trạng **thực tế** thay vì in log mỗi frame.

Tạo file **`ARPlaneStatusProbe.cs`**:

```csharp
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

public sealed class ARPlaneStatusProbe : MonoBehaviour
{
    [SerializeField] private ARPlaneManager planeManager;
    [SerializeField, Min(0.2f)] private float pollInterval = 1f;

    private float nextPollTime;
    private int lastTrackedCount = -1;
    private ARSessionState lastSessionState;

    private void OnEnable()
    {
        lastTrackedCount = -1;
        nextPollTime = 0f;
    }

    private void Update()
    {
        if (Time.unscaledTime < nextPollTime)
            return;

        nextPollTime = Time.unscaledTime +
            Mathf.Max(0.2f, pollInterval);

        int trackedHorizontalUp = 0;
        if (planeManager != null)
        {
            foreach (ARPlane plane in planeManager.trackables)
            {
                if (plane.trackingState == TrackingState.Tracking &&
                    plane.alignment == PlaneAlignment.HorizontalUp &&
                    plane.subsumedBy == null)
                    trackedHorizontalUp++;
            }
        }

        ARSessionState state = ARSession.state;
        if (state == lastSessionState &&
            trackedHorizontalUp == lastTrackedCount)
            return;

        lastSessionState = state;
        lastTrackedCount = trackedHorizontalUp;

        Debug.Log(
            "[AR_STATUS] session=" + state +
            ", trackedHorizontalUpPlanes=" + trackedHorizontalUp,
            this);
    }
}
```

Mã chỉ log khi session state hoặc số **HorizontalUp planes đang Tracking** thay đổi, và không chạy query plane mỗi frame. Đây là công cụ **debug Development Build**, không phải bộ đo độ chính xác hình học. Số mặt phẳng bằng 1 **không có nghĩa** vật sẽ đặt được: polygon có thể rất nhỏ hoặc điểm chạm nằm ngoài polygon. Nếu trạng thái tracking thường xuyên đổi, kiểm tra môi trường/thiết bị trước khi điều chỉnh raycast code.

**Không coi log này là dữ liệu AR analytics mặc định:** pose camera, ảnh môi trường, mapping phòng hoặc thông tin nhạy cảm không cần ghi lại chỉ để gỡ lỗi một lần chạm. Gỡ hoặc hạn chế log trong bản phát hành.

## 11. Preview reticle, xác nhận đặt và những thao tác tiếp theo

Đặt vật trực tiếp bằng một touch là bước đầu. Một tương tác dễ hiểu hơn có thể sử dụng **reticle preview**:

```text
Tracking usable
   → Raycast theo tâm màn hình hoặc theo touch đang di chuyển
   → Candidate Pose hợp lệ?
       ├── Có: hiện ghost/reticle màu hợp lệ
       └── Không: ẩn preview hoặc hiển thị thông báo
   → Người dùng bấm "Đặt"
   → Spawn một instance hoặc chuyển instance hiện có
   → Người dùng xác nhận / xoay / xóa / đặt lại
```

**Lưu ý kỹ thuật khi mở rộng:**

- `ARRaycastManager.Raycast` có thể được gọi mỗi frame cho **preview**, nhưng kiểm tra allocations, UI responsiveness và thiết bị thật. Chỉ cần raycast khi nội dung/camera thay đổi đủ để tạo giá trị.
- Không tạo/destroy **preview mesh** mỗi frame; tạo một instance reticle và cập nhật pose/visibility.
- Preview có thể hiển thị ghost dạng vật thể nhỏ, tránh shader quá nặng hoặc depth/occlusion sai khiến reticle khó thấy.
- **Đặt** và **chọn object ảo** là hai hành động khác nhau. Khi đã có model, dùng Physics.Raycast hoặc interactor phù hợp để chọn nó trước khi quyết định tap tiếp theo là move hay select.
- Nếu cho phép **rotate/scale** bằng hai ngón, xử lý gesture riêng và không diễn giải một touch `Began` thuộc gesture đang diễn ra thành lệnh spawn.
- Một nút **Reset** có thể chỉ xóa content hoặc reset AR Session; đây là hai mức phá trạng thái **khác nhau**. Reset session có thể làm toàn bộ trackables/anchors thay đổi, cần xác nhận với người dùng.

**Tránh z-fighting/độ sâu:** đặt đáy prefab trùng mặt plane đủ để nhìn tự nhiên, nhưng nếu overlay plane visualization còn hiển thị, hai bề mặt có thể nhấp nháy. Thường nên ẩn plane visual sau khi người dùng hiểu vị trí; không cộng offset lớn khiến object nổi khỏi bàn.

## 12. Kết hợp ánh sáng, che khuất và physics một cách có điều kiện

Đặt đúng vị trí không bảo đảm vật thể trông “thuộc” môi trường thật. Một scene AR có thể cần:

| Thành phần | Khi hữu ích | Giới hạn |
| --- | --- | --- |
| **Light estimation** | Điều chỉnh độ sáng/màu của virtual object theo môi trường nếu provider hỗ trợ. | Không thay hệ đèn thật đầy đủ; độ chính xác khác thiết bị. |
| **AR camera background** | Hiển thị hình ảnh thật phía sau model. | Không phải hệ depth/occlusion; chỉ có video background không che vật ảo sau vật thật. |
| **AR Occlusion Manager/depth** | Che bớt virtual object khi vật thật ở trước, theo dữ liệu depth/segmentation khả dụng. | Không mọi thiết bị có depth; nhiễu và trễ có thể gây viền sai. |
| **Shadow giả/real-time** | Giúp mô hình liên hệ với bàn/sàn. | Shadow receiver trong camera AR cần cấu hình riêng; có thể đắt GPU. |
| **Physics Collider** | Chọn/tương tác với model ảo sau khi đặt. | Không tự tạo collider đúng hình dạng cho mọi vật thật trong phòng. |
| **AR Anchor** | Tăng khả năng bám pose ước lượng khi di chuyển. | Không bảo đảm bền vững tuyệt đối hoặc cross-session. |

Khi đặt chiếc cốc để chọn/di chuyển tiếp bằng raycast Unity, gắn **Collider** thích hợp vào prefab (ví dụ collider đơn giản cho cốc). Đừng nhầm collider của **cốc ảo** với collider **mặt bàn thật**. Muốn một quả bóng ảo va chạm chính xác với mép bàn cần một mô hình môi trường/collider đáng tin, không chỉ ARPlane vô hạn.

**Privacy:** dữ liệu camera, depth, room geometry và spatial anchors có thể liên quan môi trường riêng tư của người dùng. Chỉ yêu cầu quyền và thu thập dữ liệu thực sự cần, giải thích khi cần, không lưu ảnh/phòng/pose lên backend chỉ vì muốn debug placement.

## 13. Hiệu năng: AR tracking và game rendering cùng chia ngân sách

Trên điện thoại AR, CPU/GPU đồng thời xử lý camera/background, tracking AR, render model, UI và hệ gameplay. Một shader đẹp trên PC không chắc đủ nhẹ cho điện thoại có AR đang chạy.

| Vùng đo | Câu hỏi | Cách kiểm tra |
| --- | --- | --- |
| **CPU Main Thread** | Raycast mỗi frame, UI rebuild, instantiate hoặc cập nhật planes có gây spike? | Unity Profiler CPU Timeline trên Player. |
| **GPU frame time** | Shader, transparencies, background, post và shadows có vượt ngân sách? | GPU Profiler/capture khi platform hỗ trợ. |
| **Memory** | Mesh/texture/model có quá lớn hoặc leak khi đặt/xóa lặp? | Memory Profiler và OS process memory. |
| **Tracking** | Camera/plane có mất tracking trong điều kiện sáng/tối? | ARSession state, tracked plane diagnostics, test thật. |
| **Thermal/battery** | Sau vài phút, FPS hoặc tracking có xấu đi? | Lượt đo dài trên thiết bị đích, ghi điều kiện nhiệt. |
| **Scene transitions** | Pause/resume, chuyển màn, mất quyền camera có khôi phục tốt? | Player lifecycle test và logs. |

Ngân sách lý thuyết cho 60 FPS là **16,67 ms/frame**; ở 30 FPS là **33,33 ms/frame**, nhưng mục tiêu thực do nhóm sản phẩm và platform quyết định. **AR camera/tracking không miễn phí**. Nếu render/CPU làm ứng dụng giật, hãy tối ưu model, texture, số draw calls và hiệu ứng trước khi tăng tần suất raycast hoặc tạo thêm preview objects.

### Quy trình đo có thể lặp lại

1. Xác định thiết bị/OS/provider, Unity/AR Foundation version, resolution, quality và mục tiêu FPS.
2. Dùng cùng một bàn có hoa văn, cùng điều kiện ánh sáng, quãng di chuyển camera và một prefab.
3. Đo các giai đoạn: **khởi tạo tracking**, **phát hiện plane đầu tiên**, **touch để đặt**, **reposition 20 lần**, **xóa/đặt lại 20 lần**, **chạy liên tục vài phút**.
4. Thu **p50/p95/p99 frame time**, maximum, GC Alloc và memory; ghi thời điểm touch/instantiate/plane update để đối chiếu spike.
5. Thử cùng kịch bản khi camera không phát hiện được bàn, khi người dùng từ chối permission, khi app pause/resume và khi có nhiều plane.
6. Báo “GPU timing unavailable” nếu thiết bị/API không cung cấp; **không gọi `Time.deltaTime` là GPU time**.

**Không đo trên Editor rồi tuyên bố đạt hiệu năng điện thoại.** Build đúng target/graphics API, dùng Player Development Build để điều tra Profiler khi cần, sau đó xác minh lại ở cấu hình gần phát hành vì profiler/debug overhead có thể thay số liệu.

## 14. Bài thực hành: AR Table Placement

**Bối cảnh:** nhóm làm ứng dụng trưng bày một chiếc đèn bàn ảo. Khi người dùng hướng camera vào **bàn thật**, ứng dụng vẽ vùng mặt phẳng ước lượng; chạm vào vùng hợp lệ để đặt **một** chiếc đèn. Chạm tiếp để di chuyển đèn; nhấn **Xóa** để dỡ prefab; không đặt khi tracking không hợp lệ.

### Dữ kiện của workshop

| Thành phần | Giá trị dùng trong bài |
| --- | --- |
| Nền tảng | Một điện thoại Android **ARCore-compatible** hoặc iPhone/iPad **ARKit-compatible**; kiểm tra model thực tế. |
| Packages | AR Foundation, provider tương ứng, XR Plug-in Management và Input System. |
| Scene | `ARTablePlacement` chứa AR Session, XR Origin (AR), AR Camera, PlaneManager, RaycastManager. |
| Detection | Horizontal plane detection; chỉ nhận `PlaneAlignment.HorizontalUp`. |
| Raycast | `TrackableType.PlaneWithinPolygon`. |
| Content | Prefab `PlaceableLamp`, pivot ở đáy, cao xấp xỉ **0,25 m** theo quy ước 1 unit ≈ 1 m. |
| Số instance tối đa | **1**; chạm tiếp di chuyển instance. |
| UI | “Quét bàn”, “Chạm để đặt”, nút **Xóa**; touch trên nút không gây placement. |
| Kiểm tra điều kiện | Tracking, light, plane polygon, UI blockers, lifecycle và Player frame time. |

### Phần A — chuẩn bị scene và build

1. Kiểm tra thiết bị AR thật, provider và camera permission. Tạo scene `ARTablePlacement` đúng hierarchy mục 3.
2. Trong `ARPlaneManager`, bật Horizontal Detection; gán plane visualization prefab phù hợp package, có overlay dễ thấy nhưng không che camera hoàn toàn.
3. Tạo prefab `PlaceableLamp`: kích thước gần thật, pivot ở chân, mesh đơn giản và collider nếu muốn chọn vật ảo sau này.
4. Tạo `PlacementController` với `ARTapPlacement`; gán đủ dependencies và UI blocking RectTransforms. Kết nối nút **Xóa** đến `RemovePlacedContent()`.
5. Gắn `ARPlaneStatusProbe` để quan sát AR Session và số mặt phẳng ngang đang Tracking. Build lên thiết bị.

### Phần B — xác nhận plane và raycast

6. Hướng camera vào một bàn **đủ sáng, có texture/hoa văn**, di chuyển chậm để provider có dữ liệu theo dõi. Ghi lúc AR Session sang `SessionTracking` và lúc xuất hiện plane đầu tiên.
7. Chạm **bên trong** vùng polygon visualization: đèn xuất hiện ở hit pose và hướng mặt trước về phía người dùng.
8. Chạm ở vị trí khác trên bàn: đèn cũ **di chuyển**, không tạo đèn thứ hai. Kiểm tra Hierarchy/frame capture nếu có.
9. Chạm **ngoài** polygon hoặc lên nút **Xóa**: không được tạo vật mới; nút Xóa loại bỏ instance và touch vào UI không kích hoạt placement.
10. Nghiêng điện thoại hoặc thử một plane đứng: do luật `HorizontalUp`, game **không đặt đèn lên tường**.

### Phần C — kiểm thử độ ổn định và trải nghiệm

11. Thử dưới ánh sáng yếu, bề mặt phản chiếu hoặc bàn ít hoa văn: quan sát thời gian plane được phát hiện và cách UI hướng dẫn. **Không bịa một plane mới ở world Y = 0** khi tracking thất bại.
12. Di chuyển camera quanh chiếc đèn; ghi drift/lệch đáng kể theo quan sát. Nếu sản phẩm yêu cầu ổn định cao, lập kế hoạch thử anchor theo provider/version.
13. Đưa ứng dụng vào background rồi trở lại, thử trường hợp người dùng thu hồi quyền camera hoặc phiên AR reset: app phải báo đúng trạng thái và không tiếp tục dùng hit cũ như hit mới.
14. Đặt, di chuyển và xóa nhiều lần; đo allocations, object counts và frame spikes; kiểm tra không rò các instance/Material runtime không dùng.
15. Thử một prefab **rộng hơn mặt bàn**. Giải thích vì sao raycast tâm vẫn có thể trả hit và đề xuất kiểm tra footprint/boundary để không cho đặt.
16. Ghi CPU/GPU p95/p99 trên Player khi có điều kiện; nếu không có profiler phù hợp, ghi **Not Measured**, không tự điền số.

### Phiếu kết quả thử nghiệm

| Ca kiểm tra | Kết quả kỳ vọng | Bằng chứng cần ghi |
| --- | --- | --- |
| AR provider/permission | Session tracking có thể bắt đầu trên thiết bị hỗ trợ. | Device/OS/package và trạng thái thực. |
| Bàn đủ sáng | Plane HorizontalUp được nhận diện. | Số plane, thời điểm, screenshot. |
| Touch trong polygon | Đặt prefab ở bề mặt. | Pose/ảnh/quan sát vật đứng trên bàn. |
| Touch ngoài polygon | Không đặt. | Số instance trước/sau. |
| Touch UI Xóa | Xóa instance, không phát sinh placement. | Hierarchy/log và UI behavior. |
| Chạm lại | Chỉ di chuyển một instance. | Object count bằng 1. |
| Tracking bị giới hạn | Không nhận touch placement mới. | Session status và UI. |
| Plane bị cập nhật/subsumed | Không giả định plane ID luôn tồn tại. | Log/ảnh và kế hoạch recovery. |
| Đặt object quá rộng | Phát hiện rằng tâm hit chưa đủ xác minh footprint. | Bài giải thích/đề xuất kiểm tra. |
| Pause/resume | Session/UX phục hồi hợp lý. | Test thực trên Player. |
| FPS/memory | Không vượt budget nội bộ. | Profiler/OS tool; hoặc ghi chưa đo. |

**Tiêu chí đạt:** có build hoạt động trên thiết bị AR hỗ trợ, **phát hiện được plane thật**, chỉ đặt trên `PlaneWithinPolygon + HorizontalUp + Tracking`, xử lý touch UI, giữ tối đa một prefab, có phản hồi khi tracking chưa sẵn và giải thích đúng giới hạn plane/anchor. **Không dùng ảnh Editor giả lập làm bằng chứng đã nhận diện môi trường thật.**

## 15. Ma trận sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và khắc phục |
| --- | --- | --- |
| Camera nền đen hoặc AR không chạy | Camera permission, AR provider/loader, thiết bị không hỗ trợ, cấu hình build. | Kiểm tra quyền, AR Session state, provider logs, package/version và thiết bị. |
| Editor thấy scene nhưng Player không có plane | Editor không có tracking thật hoặc provider trên Player lỗi. | Build lên máy tương thích, đọc `ARPlaneStatusProbe` và app logs. |
| AR Session đang Tracking nhưng chưa có ARPlane | Bề mặt ít đặc trưng, tối/phản chiếu hoặc camera chưa quét. | Quét chậm, ánh sáng tốt, kiểm tra Detection Mode. |
| Chạm vào bàn không tạo vật | Touch bị UI chặn, sai Input System, raycast không hit hoặc lọc plane. | Kiểm tra `TouchPhase`, `uiBlockingRects`, hit count, tracking/alignment. |
| Vật xuất hiện trên tường | Dùng mọi loại hit/plane không lọc alignment. | Chỉ nhận `HorizontalUp` cho bài đặt đồ trên bàn. |
| Vật nằm ngoài mép bàn | Chỉ kiểm tra tâm hit; polygon/footprint chưa đủ. | Kiểm tra đáy vật và khoảng cách tới boundary, thêm preview cảnh báo. |
| Vật “bay” hoặc xoay lạ | Pivot/scale không đúng, dùng hit rotation không theo ý đồ prefab. | Chỉnh prefab pivot +Z forward và luật orientation. |
| Chạm UI vẫn làm đặt vật | Không có pointer/UI filter đúng Input System. | Chặn đúng nút UI, tránh dùng full Canvas root. |
| Chạm mỗi frame tạo hàng chục prefab | Đọc `TouchPhase.Moved/Stationary` như placement liên tục. | Xử lý Began, giữ instance và giới hạn số object. |
| Vật trôi khi di chuyển | Tracking/relocalization, plane cập nhật hoặc anchor chưa dùng. | Xem tracking state, thử anchor hợp lệ và UX re-place. |
| Vật biến mất sau ARSession.Reset | Session/trackables thay đổi, pose và ownership chưa phục hồi. | Thiết kế flow reset/relocalize/replacement có chủ đích. |
| Placement xong nhưng vật che sai với bàn thật | Chỉ có camera background, thiếu depth/occlusion. | AR Occlusion Manager nếu provider hỗ trợ và đo chất lượng. |
| Mất frame khi đặt | Instantiate prefab nặng, shader warm-up, raycast/update/UI cấp phát. | CPU/GPU Profiler trên thiết bị, reuse/pool và thử prefab nhẹ. |
| Mô hình quá to/nhỏ | Import scale hoặc pivot sai, world 1 unit không đại diện 1 m. | Đo kích thước prefab theo vật lý và test trên bàn thật. |
| Ứng dụng nóng sau vài phút | Camera/tracking + rendering + post/physics gây tải lâu dài. | Ghi nhiệt/FPS, tối ưu GPU/CPU/quality và kiểm thử dài. |
| Chạy tốt Android nhưng lỗi iOS | ARCore/ARKit khác nhau về permissions/provider/feature. | Kiểm tra từng build target/thiết bị và API package tương ứng. |

## 16. Tự kiểm tra kiến thức

1. AR Foundation có tự phát hiện mặt phẳng mà không cần ARCore/ARKit provider không?
2. Vai trò của AR Session và XR Origin (AR) khác nhau như thế nào?
3. Vì sao một màn hình camera đang chạy không chứng minh plane detection đã thành công?
4. `ARPlaneManager` và `ARRaycastManager` có trách nhiệm gì khác nhau?
5. `ARRaycastManager.Raycast` khác `Physics.Raycast` ở đối tượng bị truy vấn ra sao?
6. Vì sao workshop chọn `TrackableType.PlaneWithinPolygon` thay vì luôn lấy `PlaneWithinBounds`?
7. Tại sao cần kiểm tra `ARPlane.trackingState`, `alignment` và `subsumedBy`?
8. Khi `TouchPhase.Began` xảy ra trên nút Xóa, vì sao không được đồng thời đặt vật?
9. Dùng một prefab với pivot ở giữa thì cần làm gì để đáy đứng trên bàn?
10. Vì sao code giữ một `placedInstance` thay vì gọi `Instantiate` ở mỗi lần chạm?
11. `ARRaycastHit.pose.rotation` có luôn làm mặt trước của prefab hướng về phía người dùng không?
12. `PlaneWithinPolygon` có đảm bảo một sofa 2 mét nằm trọn trên mặt bàn nhỏ không?
13. Dùng ARAnchor có đảm bảo không drift hoặc luôn khôi phục lại vị trí qua những phiên chạy khác nhau không?
14. Nếu thiết bị đang Tracking nhưng chưa có HorizontalUp plane, app nên phản hồi ra sao?
15. Khi đánh giá AR trên mobile, vì sao cần theo dõi cả CPU/GPU frame time và nhiệt?
16. Muốn chứng minh app đặt vật được trên bàn thật, test trong Editor đã đủ chưa?

**Gợi ý tự đối chiếu:**

1. **Không.** Cần provider/runtime cùng thiết bị hỗ trợ tương ứng.
2. AR Session quản lý vòng đời tracking; XR Origin liên hệ hệ tọa độ tracking với thế giới Unity.
3. Camera feed là hình ảnh; plane detection còn cần provider đã ước lượng trackable hợp lệ.
4. PlaneManager quản lý các mặt phẳng được phát hiện; RaycastManager truy vấn một điểm/tia tới trackables.
5. AR raycast hit môi trường theo AR provider; Physics raycast hit Unity Colliders.
6. Polygon phù hợp phần bề mặt đã ước lượng hơn so với rectangle bounds có thể bao thêm vùng không chắc chắn.
7. Để chọn plane đang được theo dõi, đúng hướng đặt và không còn bị hợp nhất vào plane khác.
8. Touch UI phải đi qua bộ lọc input/UI, tránh hai hành động ứng dụng từ cùng một chạm.
9. Chỉnh pivot hoặc đặt child offset đúng kích thước prefab; không hard-code chiều cao cho mọi mẫu.
10. Hạn chế tạo object trùng, dễ xử lý di chuyển/xóa và kiểm soát bộ nhớ.
11. **Không.** Orientation của hit mô tả không gian provider; luật quay của prefab phải tự xác định.
12. **Không.** Chỉ tâm hit ở trong polygon; cần kiểm tra footprint/clearance.
13. **Không.** Anchor giúp theo dõi pose nhưng vẫn có tracking limits và quy tắc persistence riêng.
14. Hướng dẫn quét bề mặt đủ sáng, chờ plane; không tạo hit/plane giả ở world Y=0.
15. Tracking/camera, render, UI, shader và thermal cùng dùng tài nguyên của thiết bị.
16. **Chưa.** Cần chạy trên thiết bị AR thực với camera/tracking, permissions và điều kiện môi trường.

**Kết luận:** AR placement trong Unity không đơn giản là chạm để Instantiate GameObject. Luồng đáng tin gồm **AR Session hoạt động, XR Origin đúng hệ tọa độ, ARPlaneManager phát hiện bề mặt, ARRaycastManager trả hit trong polygon, kiểm tra tracking/alignment**, rồi mới tạo hoặc di chuyển một prefab có scale và pivot phù hợp. Khi mở rộng sang nội thất/AR tương tác thực tế, phải giải quyết **footprint, plane updates, anchors, UI/input, occlusion, quyền riêng tư và hiệu năng**. Hãy xác minh toàn bộ chuỗi trên **Player của thiết bị AR được hỗ trợ**, ghi rõ những giới hạn chưa được kiểm chứng thay vì suy từ Editor hoặc một lượt quét ngắn.
