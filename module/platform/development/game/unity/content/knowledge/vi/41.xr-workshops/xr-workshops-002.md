# Thiết lập XR Origin và chuyển đổi pose giữa không gian thiết bị, tracking và thế giới với đơn vị cùng độ cao nhất quán

## 1. Bài toán: vì sao bàn 1 mét có thể thành bàn cao ngang mắt?

Một nhóm xây phòng huấn luyện VR bằng Unity. Trong Scene, sàn nằm tại `Y = 0`, chiếc bàn cao `0,75` Unity unit và người chơi đứng trước bàn. Khi chạy trên headset, có người thấy bàn đúng tầm tay, người khác thấy bàn ở ngang ngực hoặc phải cúi thấp bất thường. Sau khi dịch Camera xuống 0,3 m cho “đúng tầm”, tương tác tay lại bị lệch và teleport làm người chơi bất ngờ đổi chiều cao.

Vấn đề thường không nằm ở Mesh bàn mà ở việc **trộn các hệ tọa độ**: vị trí do headset báo, tracking origin do runtime XR cung cấp, `Camera Offset` của XR Origin, tọa độ World của Scene và chiều cao người dùng. Một giá trị `(0, 1.6, 0)` không tự nói rằng đó là vị trí HMD theo **sàn vật lý**, theo **điểm bắt đầu theo dõi**, theo **XR Origin**, hay theo **World**.

Trong chương **Thực hành XR** của module `GAME_UNITY`, bài này tập trung vào **thiết lập XR Origin** và chuyển đổi **pose (vị trí + hướng quay)** giữa các không gian. Các kỹ năng tổ chức Scene, GameObject/Prefab, C# và `MonoBehaviour`, physics, render và đo hiệu năng đều được dùng, nhưng trọng tâm là **đúng tọa độ, đúng tỷ lệ và không gây khó chịu cho người đeo headset**.

Sau bài, bạn có thể:

1. Phân biệt **device pose**, **tracking-space pose**, **XR Origin / rig space** và **Unity world pose**.
2. Chọn **Floor** hoặc **Device** tracking origin khi runtime có hỗ trợ, đặt `Camera Y Offset` một lần đúng chỗ.
3. Chuyển vị trí, rotation, hướng và một pose qua `TransformPoint`, `InverseTransformPoint` và quaternion theo đúng hệ tọa độ.
4. Căn lại vị trí và hướng rig khi teleport/recenter **mà không viết đè tracking pose của Camera**.
5. Giữ **1 Unity unit = 1 mét**, kiểm tra chiều cao mắt/tay/sàn, parent scale và asset import scale.
6. Xây một workshop có mã C# đo pose, phép thử round-trip, tình huống ngồi/đứng và ma trận QA trên headset thật.

**Phạm vi phiên bản:** tên component và menu có thể khác giữa Unity, XR Plug-in Management, OpenXR Plugin, XR Core Utilities và XR Interaction Toolkit (XRI). Ví dụ mã dùng `UnityEngine` và `UnityEngine.XR` khi có thể; các phần XR Origin đề cập loại `XROrigin` thường nằm trong namespace `Unity.XR.CoreUtils`. Hãy kiểm tra phiên bản package của project thay vì giả định mọi template XR giống nhau.

## 2. Sơ đồ các không gian tọa độ

Một hệ XR có nhiều tầng transform. **Runtime XR** nhận dữ liệu tracking từ headset/controller, **XR Origin** quyết định hệ tracking được đặt ở đâu trong Scene, và các đối tượng môi trường sống trong **World**.

```mermaid
flowchart TD
    Physical[Không gian vật lý / guardian / room calibration]
    Tracking[Tracking origin do XR runtime báo]
    Rig[XR Origin transform trong Scene]
    Offset[Camera Floor Offset / Camera Offset transform]
    HMD[Main Camera: tracked HMD local pose]
    Controller[Left / Right controller tracked pose]
    World[Unity World: bàn / sàn / vật thể tương tác]
    Physical --> Tracking
    Rig --> Offset
    Tracking --> HMD
    Tracking --> Controller
    Offset --> HMD
    Offset --> Controller
    Rig --> World
```

Sơ đồ trên mô tả **quan hệ khái niệm**, không phải khẳng định tracking origin luôn là một GameObject riêng. Trong cấu trúc XRI phổ biến, GameObject `XR Origin` là root, `Camera Offset` là child và `Main Camera` nằm dưới Camera Offset. Pose do thiết bị cung cấp được thành phần tracking driver áp thành **local transform** tương ứng, trong khi root/offset quyết định vị trí World.

| Không gian | Gốc tọa độ đại diện | Ví dụ dữ liệu | Điểm dễ nhầm |
| --- | --- | --- | --- |
| **Device / sensor space** | Hệ tọa độ thiết bị/sensor thô; có thể riêng cho từng API | Raw sensor orientation/position | Không mặc định dữ liệu cảm biến thô đã là Unity world; SDK thường chuẩn hóa và chuyển đổi trục trước khi expose. |
| **XR tracking space** | Gốc tracking do XR runtime xác định, phụ thuộc Floor/Device và recenter | `InputDevice` vị trí/rotation theo tracking origin, khi API đó cung cấp | Origin có thể thay đổi khi recenter hoặc đổi tracking mode. |
| **Camera-offset / rig local space** | Local space của parent đang chứa Camera | `Main Camera.localPosition` sau khi tracking driver cập nhật | Không phải mọi mẫu XRI đặt tracking pose trực tiếp dưới root XR Origin; parent offset tạo thêm transform. |
| **Unity world space** | Gốc Scene toàn cục do game đặt | `Camera.transform.position`, vị trí bàn, sàn, hit target | Có thể đã bao gồm root transform, Camera Offset và HMD pose. |
| **Shared/network/anchor space** | Mốc chung do trò chơi, spatial anchor hoặc server định nghĩa | Pose của bàn dùng chung giữa hai headset | Không tự đồng nhất hai tracking origins của hai người. |

Một **pose** bao gồm:

```text
Pose = (position: Vector3, rotation: Quaternion)
```

Pose **không bao gồm scale**. Nếu parent có scale khác 1 hoặc scale không đều, phép chuyển đổi vị trí vẫn tính scale qua `TransformPoint`, nhưng ý nghĩa **mét vật lý** và phép ghép rotation có thể không còn phù hợp cho XR. Bởi vậy thực hành XR thường giữ **XR Origin và tất cả parent phía trên bằng scale (1,1,1)**.

## 3. Quy ước đơn vị: 1 Unity unit = 1 mét

Unity không bắt mọi dự án dùng mét, nhưng hệ tracking XR và trải nghiệm tỉ lệ người thật thường được thiết kế theo quy ước **một đơn vị World tương ứng một mét**. Khi đó khoảng đi bộ 0,5 m ngoài đời nên tạo displacement khoảng 0,5 unit theo tracking; bàn 0,75 m cao đúng khoảng 0,75 unit.

### Ba lỗi tỉ lệ phổ biến

| Lỗi | Triệu chứng | Sửa tại đâu? |
| --- | --- | --- |
| Import mô hình theo centimet nhưng không đổi scale | Bàn bé gấp 100 lần hoặc lớn gấp 100 lần | Kiểm tra **Model Import Scale Factor** hoặc xuất mô hình với unit thống nhất. |
| Scale root `XR Origin = (0.5, 0.5, 0.5)` | Một bước chân vật lý 1 m thành 0,5 world unit | Đưa rig về scale 1; sửa scale của môi trường/model đúng chỗ. |
| Dùng non-uniform scale trên parent Camera | Pose, offset tay/đầu và phương hướng khó đoán | Không scale hierarchy tracking; tách scale cho **visual mesh** nếu cần. |

**Bài kiểm tra nhanh:** đặt một cube có kích thước `1 × 1 × 1` unit và thước đánh dấu trên sàn. Đi một bước đo được khoảng **1 m** trong khu vực an toàn; so thay đổi vị trí `HMD` trong tracking space với thước World, không so pixel trên Game View.

### Không cố “đúng chiều cao” bằng cách scale cả XR rig

Nếu avatar trông quá thấp vì model import sai, **đổi scale của avatar visual hoặc chuẩn hóa rig import**; không dùng `XR Origin.localScale = 1.2` để nâng mắt. Scale rig khiến chuyển động vật lý, ray tương tác, khoảng teleport và physics units sai lệch.

### Tọa độ trục

Trong World mặc định Unity, `+Y` là trục lên, `+Z` thường là forward của Transform, `+X` sang phải. **Không tự đảo trục hay đổi dấu quaternion** khi dữ liệu đã đi qua Unity XR/OpenXR integration: plugin có trách nhiệm chuyển từ quy ước runtime sang hệ Unity mà API của nó công bố. Chỉ làm chuyển đổi trục thủ công khi đang xử lý **dữ liệu từ SDK ngoài Unity** có hệ tọa độ khác, và phải có phép thử kiểm chứng.

## 4. Cấu trúc XR Origin trong một Scene thực hành

Một cấu trúc thường gặp với XR Interaction Toolkit là:

```text
WorkshopXRScene
├── Environment
│   ├── Floor             (Collider, kích thước theo mét)
│   ├── Table             (cao ~0,75 unit)
│   ├── HeightRuler       (vạch 0,5 / 1,0 / 1,5 / 2,0 m)
│   └── TargetMarker      (điểm teleport)
├── XR Origin             (root transform, scale 1)
│   └── Camera Offset / Camera Floor Offset Object
│       ├── Main Camera   (AudioListener + tracked pose driver)
│       ├── Left Controller / Left Hand
│       └── Right Controller / Right Hand
├── XR Interaction Manager / Input setup (tùy template)
└── Diagnostics           (script kiểm tra pose/height)
```

Thứ tự controller object có thể khác template: có mẫu để controller dưới Camera Offset, có mẫu nhóm component input/interactor riêng. Điều bắt buộc không phải tên child, mà là **đường local-to-world transform của pose phải rõ**.

### Các bước thiết lập

1. Tạo Scene thử và cài **XR Plug-in Management**, **OpenXR Plugin**, **XR Interaction Toolkit / XR Core Utilities** ở các phiên bản tương thích với Unity project. Chọn OpenXR và runtime/target platform được dự án hỗ trợ.
2. Từ menu/template XRI phiên bản hiện tại, thêm **XR Origin** phù hợp; nếu dùng Starter Assets hoặc interaction prefabs, kiểm tra Input Action Asset, Interaction Manager và UI input module đã được cấu hình.
3. Đảm bảo chỉ có **một Camera hiển thị chính cho người đeo headset** trong XR rig, gắn tag `MainCamera` khi hệ khác cần; tránh hai Camera hoặc hai tracked pose driver cùng tranh quyền điều khiển.
4. Giữ `XR Origin` ở scale `(1,1,1)` và **mọi parent của root** không chứa non-uniform/negative scaling. Khởi đầu đặt root ở điểm sàn trong Scene.
5. Camera nằm dưới đúng **Camera Offset/Floor Offset transform** mà XR Origin component tham chiếu; nếu hierarchy sửa tay, xác minh những field camera, camera floor offset và tracking mode của component.
6. Tạo floor, table và thước đúng mét, thêm Collider nếu dùng ray/teleport; không đặt floor riêng cho mỗi con mắt.
7. Chạy trên **headset thật hoặc simulator được chỉ định**; simulator hữu ích để dựng Scene, nhưng chỉ headset thật xác nhận chiều cao, tracking origin runtime, safety boundary và cảm giác thoải mái.

### Không gắn hai bộ điều khiển pose vào một Camera

Trong một setup Input System/OpenXR thông dụng, `TrackedPoseDriver (Input System)` hoặc cơ chế tracking tương đương cập nhật Camera từ HMD. Nếu đồng thời có script liên tục ghi `Camera.transform.localPosition`, camera có thể giật hoặc bị cập nhật sai thứ tự giữa `Update` và `Before Render`.

**Nguyên tắc:** **thiết bị sở hữu pose local của Camera**, còn **locomotion/teleport sở hữu Transform của XR Origin**. Chỉ sửa offset/rig theo quy trình calibration được thiết kế rõ; không đẩy Camera trực tiếp để mô phỏng teleport.

## 5. Floor và Device: hai cách định nghĩa gốc tracking

XR runtime có thể cung cấp nhiều tracking origin modes. Hai loại thường gặp:

| Mode | Gốc tracking | Local Y của HMD khi đứng | Camera Y Offset |
| --- | --- | --- | --- |
| **Floor / Stage** | Gốc quy chiếu liên hệ với sàn do runtime calibration | Thường gần **chiều cao mắt thực tế** so với sàn | Thường đặt **0** để không cộng chiều cao hai lần. |
| **Device / Local** | Gốc quy chiếu gần vị trí HMD ban đầu hoặc một không gian local do runtime chọn | Thường gần 0 ở điểm tham chiếu ban đầu, nhưng **không bắt buộc luôn bằng 0** | Có thể dùng một **chiều cao dự kiến** như 1,6 m cho ứng dụng đứng, khi phần mềm cần quy chiếu sàn ảo. |

Sự khác biệt trọng tâm:

- **Floor mode**: runtime đã quy đổi pose tới sàn. Nếu HMD cao 1,68 m, pose tracking Y có thể gần 1,68. Đặt thêm `Camera Y Offset = 1,68` khiến camera World ở khoảng 3,36 m — lỗi **double height offset**.
- **Device mode**: runtime thường không biết sàn thực của phòng. Một offset đại diện mắt cao 1,6 m có thể hữu ích cho mô phỏng **đứng tại chỗ** nếu game giả định nền ảo Y = 0, nhưng nó **không đo chiều cao thật người chơi**.
- Khi đổi sang ngồi, không được giữ giả định “mọi người cao 1,6 m” nếu ứng dụng yêu cầu tay có thể chạm đồ đúng tầm. Cần lựa chọn height calibration hoặc thiết kế seated/standing phù hợp.
- Hỗ trợ Floor/Device phụ thuộc runtime và hệ thống tracking. **Không yêu cầu một mode là chắc chắn sẽ được chấp nhận**; kiểm tra kết quả thực.

### Ví dụ sai: cộng offset lần thứ hai

```text
Tracking origin = Floor
HMD tracking pose y = 1,70 m
Camera Offset y = 1,60 m
XR Origin world y = 0

Camera world y ≈ 0 + 1,60 + 1,70 = 3,30 m  (SAI)

Đúng với Floor mode trong setup đơn giản:
Camera Offset y = 0
Camera world y ≈ 1,70 m
```

Ví dụ trên giả định tất cả Transform đều có rotation identity và scale 1. Trong Scene có root nghiêng hoặc nhiều parent, **không cộng trực tiếp các giá trị Y** mà phải dùng phép biến đổi Transform đầy đủ.

## 6. Camera Floor Offset và phép biến đổi pose thực

Trong nhiều cấu hình XRI, hierarchy gồm:

```text
XR Origin world transform
  -> Camera Floor Offset transform
       -> Main Camera local tracked pose
```

Khi runtime phát pose tracking `P_tracking` và tracking driver đặt trực tiếp nó lên **local transform của Main Camera**, thì:

```text
P_world = T_world_from_trackingParent × P_tracking

trackingParent = Transform trực tiếp làm parent Camera
               (thường là Camera Floor Offset Object)

position_world = trackingParent.TransformPoint(position_tracking)
rotation_world = trackingParent.rotation * rotation_tracking
```

Đối với rig scale = 1, phép ghép rotation quaternion mô tả hướng World đúng. Nếu root/offset có scale khác 1, vị trí theo `TransformPoint` vẫn bị scale; điều đó chính là lý do phải giữ scale tracking hierarchy = 1 trong XR.

### Không dùng nhầm root thay cho Camera Offset

Nếu `XR Origin.position = (10,0,4)`, `Camera Offset.localPosition = (0,1.6,0)` và pose tracking HMD là `(0.2,0,0.1)`, World position khi không xoay là:

```text
World = (10,0,4) + (0,1.6,0) + (0.2,0,0.1)
      = (10.2,1.6,4.1)
```

Nếu code gọi `xrOrigin.TransformPoint(hmdLocalPosition)` thay vì `cameraOffset.TransformPoint(hmdLocalPosition)`, kết quả bị thiếu Camera Offset Y = 1,6. Nếu ngược lại code cộng Camera Offset lần nữa vào `Camera.transform.position`, kết quả cao thừa 1,6 m.

**Đường tham chiếu an toàn:** khi cần vị trí HMD **đã nằm trong World**, dùng `mainCamera.transform.position`. Khi cần biến đổi một **raw tracking-space pose mới** (ví dụ từ `InputDevice`), dùng đúng **tracking-space parent** mà pose đó được định nghĩa tương đối, không lấy World position rồi TransformPoint thêm lần nữa.

## 7. Toán chuyển đổi position, rotation, direction và pose

Một phép chuyển đổi pose phải xử lý cả **translation** và **orientation**. Các API Unity cơ bản:

| Mục đích | API / công thức | Có tính scale không? |
| --- | --- | --- |
| Tracking/local position → World position | `trackingSpace.TransformPoint(p)` | Có. |
| World position → Tracking/local position | `trackingSpace.InverseTransformPoint(pWorld)` | Có. |
| Tracking/local direction → World direction | `trackingSpace.TransformDirection(v)` | **Không** scale; dùng cho hướng. |
| World direction → Tracking/local direction | `trackingSpace.InverseTransformDirection(vWorld)` | Không scale. |
| Local velocity vector → World velocity | `trackingSpace.TransformVector(v)` hoặc `TransformDirection(v)` nếu muốn không scale | `TransformVector` có scale; trong XR scale 1 nên tương ứng. |
| Local rotation → World rotation | `trackingSpace.rotation * localRotation` | Quaternion chỉ rotation. |
| World rotation → Local rotation | `Quaternion.Inverse(trackingSpace.rotation) * worldRotation` | Quaternion chỉ rotation. |
| Local Pose → World Pose | Biến đổi position và rotation như hai dòng tương ứng | Cần bảo đảm cùng tracking frame. |

**Đừng dùng `TransformPoint` cho vector vận tốc/hướng**: điểm được cộng cả translation của rig, khiến một hướng `(0,0,1)` biến thành một vị trí chịu ảnh hưởng gốc World. Ngược lại, không dùng `TransformDirection` cho position HMD vì sẽ bỏ mất vị trí root/offset.

### Ví dụ có xoay rig 90 độ

Rig World nằm tại `(10,0,0)` và xoay yaw `+90°` quanh Y. Với Unity convention, vector local `(0,0,1)` quay thành World khoảng `(1,0,0)`. Một controller trỏ thẳng về forward tracking sẽ trỏ sang **+X World**, không còn +Z World.

Do đó công thức **cộng position trực tiếp** chỉ đúng khi rig/parent không xoay. Phải dùng `TransformPoint` và `trackingSpace.rotation * pose.rotation` ở mọi trường hợp tổng quát.

## 8. Mã C# chuyển đổi pose dùng chung

Đặt `XRSpacePoseConverter.cs` trong runtime assembly (không cần tham chiếu UnityEditor). Nó nhận **Transform của đúng tracking frame**, không tự đoán XR Origin root.

### `XRSpacePoseConverter.cs`

```csharp
using System;
using UnityEngine;

public static class XRSpacePoseConverter
{
    public static Pose TrackingToWorld(
        Transform trackingSpace, Pose trackingPose)
    {
        if (trackingSpace == null)
            throw new ArgumentNullException(nameof(trackingSpace));

        return new Pose(
            trackingSpace.TransformPoint(trackingPose.position),
            trackingSpace.rotation * trackingPose.rotation);
    }

    public static Pose WorldToTracking(
        Transform trackingSpace, Pose worldPose)
    {
        if (trackingSpace == null)
            throw new ArgumentNullException(nameof(trackingSpace));

        return new Pose(
            trackingSpace.InverseTransformPoint(worldPose.position),
            Quaternion.Inverse(trackingSpace.rotation) *
                worldPose.rotation);
    }

    public static Vector3 TrackingDirectionToWorld(
        Transform trackingSpace, Vector3 direction)
    {
        if (trackingSpace == null)
            throw new ArgumentNullException(nameof(trackingSpace));
        return trackingSpace.TransformDirection(direction);
    }

    public static Vector3 WorldDirectionToTracking(
        Transform trackingSpace, Vector3 direction)
    {
        if (trackingSpace == null)
            throw new ArgumentNullException(nameof(trackingSpace));
        return trackingSpace.InverseTransformDirection(direction);
    }
}
```

### Dùng đúng

```csharp
// trackingSpace: Camera Offset (parent của Main Camera) nếu
// raw headset pose thực sự được biểu diễn theo frame đó.
Pose localHeadPose = new Pose(localPosition, localRotation);
Pose worldHeadPose =
    XRSpacePoseConverter.TrackingToWorld(trackingSpace, localHeadPose);

// Khi cần lưu pose tương đối đúng tracking frame:
Pose roundTrip =
    XRSpacePoseConverter.WorldToTracking(
        trackingSpace, worldHeadPose);
```

Các biến `trackingSpace`, `localPosition` và `localRotation` trong đoạn dùng minh họa cần được lấy/gán từ logic tracking của project; đây không phải script độc lập. Đừng gửi `worldHeadPose` vào `TrackingToWorld` lần nữa — đó là lỗi **double transform**.

**Điều kiện đúng:** pose đầu vào phải được định nghĩa **tương đối với chính `trackingSpace`**. Nếu SDK ngoài cung cấp pose relative-to-stage còn Camera đang under một anchor transform bổ sung, phải xác định rõ đường từ stage tới cameraParent trước khi ghép. Không dùng Converter để “đổi bừa mọi pose”.

## 9. Workshop diagnostics: so raw HMD pose với Camera world pose

Một phép thử tốt cần **hai nguồn thông tin**:

1. Pose HMD do XR input/runtime đưa ra, thường tính theo **tracking origin**.
2. World pose thực tế của Main Camera sau khi tracking driver và các parent Transform đã được áp dụng.

Khi đúng frame và cùng thời điểm cập nhật, phép ghép raw tracking pose sẽ gần vị trí World của Camera. Chênh lệch lớn là tín hiệu kiểm tra hierarchy, offset, sai tracking frame hoặc có script khác đang sửa Camera.

### `XRHeadPoseDiagnostics.cs`

```csharp
using UnityEngine;
using UnityEngine.XR;

public sealed class XRHeadPoseDiagnostics : MonoBehaviour
{
    [Header("Gán chính xác theo hierarchy XR Origin")]
    [SerializeField] private Transform trackingSpace;
    [SerializeField] private Transform mainCamera;
    [SerializeField] private Transform xrOriginRoot;
    [SerializeField] private Transform floorReference;

    [ContextMenu("Log Head Pose And Height")]
    public void ReportOnce()
    {
        if (trackingSpace == null || mainCamera == null ||
            xrOriginRoot == null)
        {
            Debug.LogWarning("Thiếu reference XR hierarchy.", this);
            return;
        }

        InputDevice hmd = InputDevices.GetDeviceAtXRNode(XRNode.Head);
        Vector3 localPos = default;
        Quaternion localRot = Quaternion.identity;
        bool hasPosition = hmd.isValid &&
            hmd.TryGetFeatureValue(
                CommonUsages.devicePosition, out localPos);
        bool hasRotation = hmd.isValid &&
            hmd.TryGetFeatureValue(
                CommonUsages.deviceRotation, out localRot);

        if (!hasPosition || !hasRotation)
        {
            Debug.LogWarning(
                "HMD pose chưa khả dụng hoặc tracking chưa sẵn sàng.",
                this);
            return;
        }

        Pose converted = XRSpacePoseConverter.TrackingToWorld(
            trackingSpace, new Pose(localPos, localRot));

        float positionError = Vector3.Distance(
            converted.position, mainCamera.position);
        float angularError = Quaternion.Angle(
            converted.rotation, mainCamera.rotation);

        float worldHeight = float.NaN;
        if (floorReference != null)
        {
            Vector3 up = xrOriginRoot.up;
            worldHeight = Vector3.Dot(
                mainCamera.position - floorReference.position, up);
        }

        Debug.Log(
            $"[XR POSE] HMD tracking={localPos}, " +
            $"converted World={converted.position}, " +
            $"Camera World={mainCamera.position}, " +
            $"position diff={positionError:F3} m, " +
            $"rotation diff={angularError:F2} deg, " +
            $"head height vs floor marker={worldHeight:F3} m; " +
            $"origin scale={xrOriginRoot.lossyScale}",
            this);
    }
}
```

### Cách đọc kết quả

- `InputDevices.GetDeviceAtXRNode(XRNode.Head)` là đường lấy InputDevice tương đối gọn cho ví dụ. Với Input System/OpenXR/XRI hiện đại, ứng dụng có thể dùng **Input Actions** hoặc tracking driver riêng; hãy xác minh dữ liệu `CommonUsages.devicePosition` cùng frame với Camera Offset mà bạn đưa vào Converter.
- `InputDevice.isValid` chỉ cho biết handle thiết bị có vẻ hợp lệ; một thiết bị có thể mất tracking hoặc chưa cung cấp feature pose. Trong sản phẩm, kiểm tra **tracking state/availability** theo API của runtime.
- `position diff` vài cm hoặc `rotation diff` vài độ **không tự động là lỗi** nếu so hai pose được sample ở thời điểm khác. Headset có **late pose update/before-render prediction**; không dùng phép so một lần để kiểm định latency chính xác.
- Nếu `position diff ≈ 1,6 m` và bạn đang ở **Device mode**, kiểm tra code có bỏ quên `Camera Offset` khi chọn trackingSpace hay không.
- Nếu `head height vs floor marker` âm hoặc khoảng 3 m khi người đang đứng, kiểm tra Floor/Device offset, sàn ảo, scale/rotation rig và floorReference có đúng vị trí sàn hay chưa.
- Khi trong **Floor mode**, `height` là chiều cao HMD theo marker sàn ảo trong World đã được căn chỉnh; nó không phải một lời khẳng định về **chiều cao cơ thể** hay tình trạng y tế của người dùng.

**Không log pose liên tục mỗi frame** trên Player phát hành: tạo string và I/O log có thể gây GC/CPU spike, đồng thời pose/tọa độ di chuyển là dữ liệu cần bảo vệ quyền riêng tư. Chỉ log trong chế độ diagnostic có mục đích rõ.

## 10. Kiểm tra và yêu cầu tracking origin mode bằng XRInputSubsystem

Trong các Unity XR runtime hỗ trợ, `XRInputSubsystem` có API kiểm tra **mode được hỗ trợ**, yêu cầu Floor/Device và đọc mode đang có. Tên/đặc điểm có thể thay đổi theo phiên bản Unity XR; gọi các API này chỉ sau khi XR loader/input subsystem đã được khởi tạo.

### `TrackingOriginModeProbe.cs`

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR;

public sealed class TrackingOriginModeProbe : MonoBehaviour
{
    [SerializeField] private bool requestFloorMode = true;
    private readonly List<XRInputSubsystem> subsystems =
        new List<XRInputSubsystem>();

    [ContextMenu("Probe Tracking Origin Mode")]
    public void Probe()
    {
        subsystems.Clear();
        SubsystemManager.GetSubsystems(subsystems);

        bool foundRunning = false;
        foreach (XRInputSubsystem subsystem in subsystems)
        {
            if (subsystem == null || !subsystem.running)
                continue;

            foundRunning = true;
            TrackingOriginModeFlags supported =
                subsystem.GetSupportedTrackingOriginModes();

            TrackingOriginModeFlags wanted =
                requestFloorMode
                ? TrackingOriginModeFlags.Floor
                : TrackingOriginModeFlags.Device;

            bool supportsWanted = (supported & wanted) != 0;
            bool accepted = supportsWanted &&
                subsystem.TrySetTrackingOriginMode(wanted);

            Debug.Log(
                $"[XR ORIGIN] supported={supported}; " +
                $"requested={wanted}; accepted={accepted}; " +
                $"active={subsystem.GetTrackingOriginMode()}",
                this);
        }

        if (!foundRunning)
            Debug.LogWarning(
                "Chưa tìm thấy XRInputSubsystem đang chạy.", this);
    }
}
```

### Không tự coi request thành công

`TrySetTrackingOriginMode` có thể trả false; runtime có thể chỉ cung cấp một mode hoặc cần điều kiện calibration riêng. Phải đọc lại `GetTrackingOriginMode()` rồi kiểm tra pose HMD/floor thực trên headset.

**Nếu component `XROrigin` của XRI cũng quản lý requested tracking origin mode**, đừng để script này liên tục yêu cầu một mode khác trong `Update`. Tạo **một nguồn cấu hình** và để XROrigin/runtime xử lý; probe trên nên chỉ dùng một lần trong Scene kiểm thử hoặc được thay bằng cấu hình tập trung.

Khi mode đổi runtime, `Camera Y Offset` cũng cần cập nhật **đúng một lần theo chính sách**. Ví dụ yêu cầu Floor thành công nhưng Camera Offset vẫn 1,6 m có thể gây double-height. Đừng sửa Camera.localPosition để “trừ bớt”; cập nhật cấu hình XR Origin và kiểm tra đường tracking frame.

## 11. Ngồi, đứng và chiều cao mắt: tách dữ liệu đo khỏi giả định

Chiều cao trong XR gồm ít nhất **ba đại lượng**:

| Đại lượng | Nguồn | Cách dùng |
| --- | --- | --- |
| **Tracking HMD height** | Runtime trong Floor mode hoặc theo calibration cụ thể | Đại diện độ cao HMD thực tế so với gốc tracking; không phải chiều cao cơ thể. |
| **Camera Y Offset / virtual head height** | Policy do ứng dụng đặt trong Device mode | Dựng điểm nhìn ảo khi gốc tracking không nằm ở sàn; là **giả định**. |
| **Avatar visual body height** | Rig/avatar model, IK, calibration từ HMD/hands | Đặt độ dài thân/tay/visual; không nên ép bằng cách scale tracking rig. |

### Hai tình huống khác nhau

**Người đứng trong Floor mode:** HMD ở khoảng 1,72 m so với floor, Camera Offset gần 0. Phần mềm căn marker sàn World trùng sàn vật lý và đặt bàn cao 0,75 m. Nếu người dùng cúi, camera Y tự thay đổi theo tracking; không cần viết code giả lập cúi.

**Người ngồi trong Device mode:** HMD tracking Y có thể gần gốc local; ứng dụng đặt Camera Y Offset 1,2 m như một **điểm khởi tạo minh họa**. Khi thiết bị/recenter thay đổi tracking reference, phải xác minh kết quả; con số 1,2 không phải mặc định đúng cho mọi ghế/người.

### Đừng dùng một ngưỡng chiều cao để ép tư thế

Nếu HMD World Y thấp hơn 1,4 m, không được tự suy người chơi “đang ngồi” hay “lỗi tracking”. Người dùng có thể cúi, ngồi xe lăn, có vóc dáng khác nhau hoặc sàn ảo không khớp. Cần lựa chọn **seated/standing/recenter/calibrate** trong UX và cho phép người dùng kiểm tra tầm với/chiều cao nhìn mà không bị áp đặt một chuẩn cơ thể.

**Quan trọng về an toàn:** chỉ đưa hướng dẫn hiệu chỉnh trong vùng chơi an toàn của headset; không yêu cầu người dùng tiến gần mép guardian, tháo headset khi đang đứng, hay cúi/nhảy để kiểm tra điểm sàn nguy hiểm.

## 12. Di chuyển và xoay XR Origin thay vì ghi đè Main Camera

Camera transform là kết quả tracking. Khi muốn cho người chơi teleport trong game, nên thay đổi **XR Origin root** sao cho Camera đi tới vị trí mong muốn, nhưng vẫn giữ local tracked pose do HMD điều khiển.

Ví dụ: người dùng đang hơi lệch 0,35 m về phía phải so với center rig. Nếu script chỉ đặt `XR Origin.position = target.position`, **head thực tế** có thể nằm lệch target 0,35 m sau teleport. Một lệnh teleport đúng ý nghĩa “đầu người chơi đến marker” phải **tính bù camera offset ngang**.

### `XRHorizontalRigAligner.cs`

```csharp
using UnityEngine;

public sealed class XRHorizontalRigAligner : MonoBehaviour
{
    [SerializeField] private Transform xrOriginRoot;
    [SerializeField] private Transform headCamera;

    // Đưa hình chiếu HMD trên mặt phẳng ngang đến targetWorld,
    // giữ nguyên chiều cao HMD; không set Camera.localPosition.
    public bool AlignHeadHorizontal(Vector3 targetWorld)
    {
        if (xrOriginRoot == null || headCamera == null)
            return false;

        Vector3 up = xrOriginRoot.up;
        Vector3 delta = targetWorld - headCamera.position;
        Vector3 horizontalDelta = Vector3.ProjectOnPlane(
            delta, up);

        xrOriginRoot.position += horizontalDelta;
        return true;
    }

    // Căn hướng nhìn ngang của HMD theo desiredWorldForward
    // bằng cách xoay root quanh vị trí HMD.
    public bool FaceHeadHorizontal(Vector3 desiredWorldForward)
    {
        if (xrOriginRoot == null || headCamera == null)
            return false;

        Vector3 up = xrOriginRoot.up;
        Vector3 current = Vector3.ProjectOnPlane(
            headCamera.forward, up);
        Vector3 wanted = Vector3.ProjectOnPlane(
            desiredWorldForward, up);

        if (current.sqrMagnitude < 0.0001f ||
            wanted.sqrMagnitude < 0.0001f)
            return false;

        float yawDegrees = Vector3.SignedAngle(
            current, wanted, up);

        xrOriginRoot.RotateAround(
            headCamera.position, up, yawDegrees);
        return true;
    }
}
```

**Cách sử dụng:** đặt một marker trên sàn ảo; khi teleport được xác thực, gọi `AlignHeadHorizontal(marker.position)`. Với `FaceHeadHorizontal(marker.forward)`, code xoay rig quanh **HMD World position**, nên tránh làm head bị quét qua cung tròn khi xoay tại tâm root cách đầu một đoạn.

**Không được hiểu nhầm:**

- Code chỉ căn **X/Z theo mặt phẳng vuông góc rig.up**, **không** tự đặt chân người chơi xuống mặt sàn hoặc xử lý collision/navigation/teleport surface. Nếu targetWorld có Y khác sàn hiện tại, phải dùng logic height/ground alignment riêng.
- Với CharacterController, locomotion provider hoặc XRI Teleportation Provider, **không gọi script này đồng thời** để tránh hai hệ cùng di chuyển root. Trong sản phẩm, ưu tiên API XR Origin/locomotion của **phiên bản XRI** (ví dụ các phương thức căn/di chuyển rig theo camera khi có) và chỉ dùng mẫu này để hiểu phép bù.
- Với rig tilted/up không trùng World Y, phép chiếu lên mặt phẳng rig.up đúng hơn việc đặt `delta.y = 0`. Trong VR room-scale thông thường, nên giữ rig up phù hợp với hướng trọng lực World.
- Không teleport camera/head vào tường, mép vực hoặc vùng không hợp lệ: validation cần được game đảm nhiệm trước khi gọi.

### Xoay quanh head và xoay quanh chân

Nếu xoay root quanh gốc root nhưng HMD đang cách gốc 0,4 m, HMD World sẽ dịch một cung tròn. Xoay quanh `headCamera.position` giữ HMD tại chỗ trong phép xoay ngay lúc đó. Tuy nhiên **chuyển động thực của người chơi và cập nhật tracking tiếp theo vẫn xảy ra**; không cố khóa camera để “giữ nguyên” vị trí mãi.

## 13. Tracking recenter và thay đổi reference frame

Người chơi có thể gọi chức năng **recenter** trên headset, runtime XR có thể thay tracking origin pose hoặc đổi định nghĩa center. Một Session AR/XR có thể cập nhật spatial anchors; ứng dụng VR có thể đổi từ Floor sang Device khi thiết bị hạn chế tracking.

### Điều gì có thể xảy ra?

- `Main Camera.localPosition` đổi đột ngột do runtime định nghĩa lại tracking frame; **World Camera pose** có thể thay.
- Những object đã được lưu bằng **tọa độ tracking local cũ** trở nên sai nếu đem áp vào frame mới mà không chuyển đổi.
- Một marker được spawn dưới XR Origin để “đi cùng người chơi” có hành vi khác marker ở **World**.
- Nếu multiplayer, mỗi headset có tracking origin riêng. Gửi raw `localPosition` từ headset A sang headset B mà không chuyển qua **shared-world/reference-anchor space** sẽ đặt object sai.

### Quy tắc lưu pose

| Dữ liệu | Nên lưu trong space nào? | Vì sao? |
| --- | --- | --- |
| HMD/controller pose nhận từ XR API | Tracking-local kèm frame/timestamp tương ứng | Phù hợp pipeline device tracking, dùng để render/infer input. |
| Vị trí bàn/cửa/đích teleport cố định trong Scene | **World space** hoặc space anchor ổn định của level | Không “đi theo” recenter của người chơi. |
| Vị trí vật cầm tay đang tương tác | World pose khi cần physics; local grip offset trong object/hand frame | World hợp với physics; grip offset theo tay để gắn đúng. |
| Dữ liệu network cho vật thể dùng chung | Shared anchor/level space có version, epoch/reference ID | Mỗi client có XR Origin riêng. |
| Calibration chiều cao/tracking origin | Metadata theo session, tracking mode/offset | Tránh áp offset cũ vào mode mới. |

**Tránh viết hệ lưu game chỉ giữ HMD `localPosition` mà không lưu tracking frame**. Sau lần recenter, một local pose trước đây không còn biểu diễn cùng điểm World.

### Sơ đồ thay reference

```mermaid
flowchart TD
    Old[Tracking frame A] --> Raw[Raw pose từ headset]
    Raw --> MapA[Transform WorldFromTracking_A]
    MapA --> Stable[World / Shared anchor pose]
    New[Tracking frame B sau recenter] --> MapB[Transform WorldFromTracking_B]
    Stable --> Inverse[Inverse MapB]
    MapB --> Inverse
    Inverse --> LocalB[Pose tracking-local mới]
```

Ý nghĩa: nếu cần giữ một điểm cố định trong World khi tracking origin đổi, bạn phải **biết phép biến đổi trước và sau** và chuyển thông qua World/shared anchor. Chỉ trừ hai giá trị local Y là không đủ, nhất là khi recenter thay **yaw**.

## 14. Controller, ray tương tác và physics World

XR controller/hand pose cũng có thể được runtime cung cấp trong tracking space. Một ray dùng để chọn vật trong Scene cần **gốc và hướng World**:

```text
controllerWorldPose = TrackingToWorld(trackingSpace,
                                     controllerTrackingPose)
rayOrigin = controllerWorldPose.position
rayDirection = controllerWorldPose.rotation * Vector3.forward
Physics.Raycast(rayOrigin, rayDirection, ...)
```

Nếu dùng `XR Ray Interactor`, component framework thường đã xử lý transform/interaction; không cần tự nhân transform thêm lần nữa. Nhưng để hiểu phép đổi tọa độ, một script độc lập có ích.

### `XRControllerRayProbe.cs`

```csharp
using UnityEngine;

public sealed class XRControllerRayProbe : MonoBehaviour
{
    [SerializeField] private Transform controllerWorldTransform;
    [SerializeField, Min(0.1f)] private float maxReachMeters = 3f;
    [SerializeField] private LayerMask interactableLayers = ~0;

    [ContextMenu("Probe Controller Ray Once")]
    public void ProbeOnce()
    {
        if (controllerWorldTransform == null) return;

        // Transform này đã ở World space do XR hierarchy áp pose.
        Ray ray = new Ray(
            controllerWorldTransform.position,
            controllerWorldTransform.forward);

        if (Physics.Raycast(ray, out RaycastHit hit,
                maxReachMeters, interactableLayers,
                QueryTriggerInteraction.Ignore))
        {
            Debug.Log(
                $"XR ray hit={hit.collider.name}; " +
                $"distance={hit.distance:F2} m; " +
                $"pointWorld={hit.point}",
                this);
        }
    }
}
```

**Đường dùng đúng:** `controllerWorldTransform.position` đã là World; không bọc nó trong `trackingSpace.TransformPoint` lần nữa. Một ray 3 m là khoảng cách **3 Unity units = 3 m** nếu scale World và rig đúng.

Với các controller aim poses, **hướng aim** có thể khác **grip pose** hoặc model controller forward axis. Nếu ray đi lệch 90° hoặc hướng xuống đất, kiểm tra action pose source/aim pose/model orientation thay vì sửa bừa bằng một quaternion offset vào XR Origin root.

### Collider và near interaction

Tương tác gần tay phụ thuộc Collider và physics geometry trong World. Nếu model prop được import sai tỉ lệ, tay “chạm” nhìn đúng nhưng Collider có kích thước khác; phải kiểm tra **visual mesh, collider scale và grip offsets** cùng lúc. Với đồ vật cầm nắm:

- Lưu **local attach pose** của vật so với hand/grip frame.
- Đổi sang World khi cần áp Transform/Rigidbody.
- Khi bỏ vật, mô phỏng Rigidbody trong World và không tiếp tục ghi pose local của tracking device vào Rigidbody mỗi frame.

## 15. Unit test cho phép đổi tọa độ: round-trip

Một lợi ích của việc tách `XRSpacePoseConverter` thành hàm thuần theo Transform là **có thể kiểm thử trong EditMode** ngay cả khi không có headset, miễn project hỗ trợ các API Unity tương ứng.

### `XRSpacePoseConverterTests.cs` (Editor-only Test Assembly)

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class XRSpacePoseConverterTests
{
    [Test]
    public void PoseRoundTripWithTranslatedRotatedParent()
    {
        GameObject owner = new GameObject("TrackingSpaceTest");
        try
        {
            Transform space = owner.transform;
            space.SetPositionAndRotation(
                new Vector3(4f, 0.5f, -2f),
                Quaternion.Euler(0f, 90f, 0f));
            space.localScale = Vector3.one;

            Pose localPose = new Pose(
                new Vector3(0.25f, 1.65f, 0.4f),
                Quaternion.Euler(4f, -30f, 1f));

            Pose worldPose = XRSpacePoseConverter.TrackingToWorld(
                space, localPose);
            Pose result = XRSpacePoseConverter.WorldToTracking(
                space, worldPose);

            Assert.Less(
                Vector3.Distance(result.position, localPose.position),
                0.00001f);
            Assert.Less(
                Quaternion.Angle(result.rotation, localPose.rotation),
                0.0001f);
        }
        finally
        {
            Object.DestroyImmediate(owner);
        }
    }

    [Test]
    public void DirectionDoesNotInheritTranslation()
    {
        GameObject owner = new GameObject("DirectionTest");
        try
        {
            Transform space = owner.transform;
            space.position = new Vector3(50f, 10f, -5f);
            space.rotation = Quaternion.Euler(0f, 90f, 0f);

            Vector3 worldForward =
                XRSpacePoseConverter.TrackingDirectionToWorld(
                    space, Vector3.forward);

            Assert.Less(
                Vector3.Distance(worldForward, Vector3.right),
                0.00001f);
        }
        finally
        {
            Object.DestroyImmediate(owner);
        }
    }
}
```

Test trên xác nhận **công thức đổi tọa độ** khi parent có translation/yaw, không xác nhận runtime XR đang cung cấp raw pose theo frame nào. **Headset integration test** vẫn bắt buộc để xác định Camera Offset, tracking mode và thời điểm cập nhật pose thực tế.

**Không gắn mã NUnit vào Player runtime assembly.** Đặt test trong assembly EditMode tham chiếu assembly chứa converter; cấu hình theo Unity Test Framework và version project.

## 16. Quy trình workshop: từ Scene trống tới phép đo trên headset

### Pha A — Lắp Scene và chọn tracking mode

1. Cài/configure XR Plug-in Management + OpenXR/XRI đúng version, kiểm tra runtime target và thiết bị.
2. Thêm XR Origin; xác minh Camera, Camera Offset và input/tracked pose driver không bị lặp.
3. Đặt Floor collider trong World ở mốc `Y = 0`, xây bàn cao 0,75 unit và thước 1 m.
4. Chọn **Floor** mode nếu được runtime hỗ trợ và ứng dụng hướng tới vị trí sàn thực; để Camera Y Offset theo mode (thường 0 với Floor).
5. Nếu chỉ có **Device** mode, đặt Camera Y Offset theo UX/calibration của game, **không dùng đồng thời một offset trên Camera.localPosition**.
6. Giữ XR Origin scale 1, không đặt rig dưới một prefab parent bị non-uniform scale.

### Pha B — Chẩn đoán head height và controller

1. Đứng/ngồi an toàn theo hướng dẫn headset, đợi tracking ổn định.
2. Chạy `TrackingOriginModeProbe` một lần để ghi mode hỗ trợ/đang hoạt động.
3. Chạy `XRHeadPoseDiagnostics.ReportOnce`; ghi raw tracking pose, converted World pose, Camera World pose, scale và height theo floorReference.
4. Kiểm tra 1 m di chuyển vật lý có tương ứng khoảng 1 unit dịch chuyển tracking khi đi trong khu vực an toàn.
5. Kiểm tra ray controller chạm một Cube Collider cách tay khoảng 1 m; nếu ray lệch, đối chiếu aim/grip pose và controller hierarchy.
6. Thử người đứng và người ngồi với mode/UX phù hợp; không điều chỉnh height bằng cách scale root.

### Pha C — Di chuyển rig và recenter

1. Đặt teleport target ở một vùng sàn hợp lệ (không có vật cản), có khoảng trống cho HMD và tay.
2. Gọi logic teleport **một lần** qua một hệ locomotion; kiểm tra horizontal alignment của HMD và collider.
3. Xoay yaw có kiểm soát, kiểm tra camera không bị dịch vòng cung ngoài ý muốn.
4. Thử recenter từ headset; đọc lại mode, origin và vị trí sàn/điểm tương tác World.
5. Nếu tracking bị mất/phục hồi, không tiếp tục dùng raw pose cũ để điều khiển vật lý; chờ pose hợp lệ và theo chính sách trò chơi.

### Pha D — Kiểm thử build trên thiết bị

1. Build Player tới runtime/headset mục tiêu; Editor XR Simulation chỉ dùng để hỗ trợ phát triển.
2. Ghi Unity/OpenXR/XRI versions, OS/headset, tracking mode, floor calibration, quality và FPS target.
3. Kiểm tra 5–10 phút chơi có cả đứng/ngồi, đi bộ nhỏ, quay đầu, teleport và tương tác.
4. Profile **CPU/GPU frame time, frame pacing và thermal**; sai tỉ lệ World có thể đi cùng lỗi graphics/physics nhưng không được dùng FPS để thay kiểm tra tọa độ.
5. Ghi lỗi theo **tracking space, World space hoặc visual space**, kèm ảnh/video và số liệu thay vì “tay trông hơi sai”.

## 17. Những tình huống thực tế phải xử lý

| Tình huống | Sai lầm dễ gặp | Quy tắc xử lý |
| --- | --- | --- |
| **Room-scale đứng** | Camera Offset 1,7 trong Floor mode | Floor mode thường offset 0, xác minh HMD Y theo sàn thực. |
| **Seated VR** | Ép tất cả người chơi ở World Y 1,7 | Cho lựa chọn seated/calibration; tách giả định Device height khỏi chiều cao người dùng. |
| **XR Origin xoay 90°** | Cộng local position vào World thay vì TransformPoint | Dùng phép chuyển đổi đầy đủ position + rotation. |
| **Headset recenter** | Giữ tracking-local pose của anchor cũ | Chuyển qua World/shared frame hoặc reset/rebind theo epoch. |
| **Teleport** | Đặt root đúng marker nhưng bỏ qua local HMD offset | Căn root theo World Camera position và mục tiêu ngang; giữ tracked camera local. |
| **Snap turn** | Xoay quanh origin khi head đang lệch | Xoay quanh HMD World position theo chính sách locomotion. |
| **Camera rig dưới parent scale 0,5** | Thay offset Y để bù | Chuẩn hóa scale hierarchy = 1, sửa model/world scale. |
| **Two-hand grab** | Một controller pose ở local, cái còn lại ở World | Quy về **cùng World frame** trước khi tính rotation/grip. |
| **Tay được gắn cùng lúc hai driver** | Hand model giật/mất tracking | Chỉ một hệ sở hữu pose; bỏ cập nhật transform thừa. |
| **AR shared anchor** | Coi camera local pose của hai máy là cùng World | Cần shared anchor/spatial alignment, không dùng raw pose như tọa độ chung. |
| **Multiplayer VR** | Gửi vị trí tracking-local từ client A cho client B | Gửi pose trong shared-level/anchor space có identity/version rõ. |
| **Tracking lost** | Dùng ray từ vị trí cũ vô thời hạn | Trạng thái tracking hợp lệ là điều kiện để tương tác; có fallback an toàn. |

## 18. Ma trận kiểm thử XR Origin và chuyển đổi pose

| Mã | Điều kiện | Tiêu chí PASS |
| --- | --- | --- |
| X01 | XR Origin scale (1,1,1), floor marker Y=0 | Một mét vật lý tương ứng khoảng 1 World unit; môi trường đúng tỉ lệ. |
| X02 | Floor mode được runtime hỗ trợ | Camera Offset không double height, HMD height theo floor hợp lý. |
| X03 | Device mode, offset 1,6 m là cấu hình demo | Height ảo hợp lý, không cộng trùng offset trên Camera. |
| X04 | Runtime từ chối Floor mode | Có log/fallback Device, không giả định đã đổi mode. |
| X05 | Parent rig dịch World (10,0,4) | TrackingToWorld bao gồm translation đúng. |
| X06 | Parent rig yaw 90° | Forward tracking đổi sang hướng World chính xác; không đảo trục thêm. |
| X07 | World→Tracking→World với Pose bất kỳ | Position/rotation round-trip trong tolerance test đã định nghĩa. |
| X08 | Camera Offset đang có Y 1,6 | Không dùng xrOrigin.TransformPoint trực tiếp cho pose relative-to-offset. |
| X09 | HMD chuyển 0,5 m an toàn | World displacement khoảng 0,5 unit khi scale 1, không bị nhân hệ số. |
| X10 | Teleport khi HMD lệch tâm rig 0,35 m | Head horizontal projection đến marker, không còn lệch 0,35 m. |
| X11 | Snap turn khi HMD không ở tâm root | Head không bị dịch ngang bất ngờ trong cùng phép xoay. |
| X12 | Người dùng recenter | Camera/anchor/interaction vẫn đúng sau cập nhật tracking frame. |
| X13 | Người ngồi và người đứng | Không ép chiều cao giống nhau, UI/tầm với sử dụng được. |
| X14 | Controller aim ray 1–3 m | Ray trong World trúng Collider đúng, không double transform. |
| X15 | Grip pose và aim pose của controller khác nhau | Model/laser ray dùng đúng nguồn pose, không lệch cố định. |
| X16 | Tracking mất rồi phục hồi | Không tương tác từ pose stale; khôi phục đúng sau tracking hợp lệ. |
| X17 | Scene unload/reload, rig hoặc controller pooled | Event/binding/anchor/reference được reset, không còn pose cũ. |
| X18 | Multiplayer hoặc shared anchor qua hai thiết bị | Pose truyền trong shared frame, hai client thấy cùng vị trí ảo. |
| X19 | Asset model import centimet/thước mét | Model/Collider chuẩn hóa, XR Origin vẫn scale 1. |
| X20 | Headset Player build 5–10 phút | Pose, teleport, comfort và CPU/GPU frame pacing đạt tiêu chí project. |

Với mỗi ca, ghi **Unity, XR packages, runtime, headset, tracking mode, XR Origin/Camera Offset transforms, scale, thao tác, expected/actual, sai số mét/độ, PASS/FAIL/N/A**. Nếu không có headset thật hoặc runtime không hỗ trợ mode, đánh dấu **N/A có lý do**, không báo PASS nhờ simulator.

## 19. Bài tập: phòng VR có bàn, tay cầm và teleport

**Bối cảnh:** một phòng thực hành VR Unity có World Y-up. Floor Collider ở `Y = 0`, một bàn cao `0,75 m`, cube chuẩn `1 × 1 × 1` unit và XR Origin root được đặt tại `(5,0,2)`, rotation identity, scale 1. Có hai tình huống độc lập:

**Tình huống A — Floor tracking**

- XR runtime đã xác nhận **Floor mode**.
- Camera Offset local Y = **0**.
- HMD tracking pose position = `(0.30, 1.68, -0.20)` mét; rotation không cần cho câu tính position.
- Giả sử pose HMD relative-to-Camera-Offset và mọi parent chưa xoay.

**Tình huống B — Device tracking**

- XR runtime đã xác nhận **Device mode**.
- Camera Offset local Y = **1.60 m**.
- HMD local tracking position = `(0.30, 0.06, -0.20)` mét; rotation không cần cho câu position.
- XR Origin root vẫn là `(5,0,2)`, scale 1 và không xoay.

Sau đó, một bài test riêng đặt rig yaw **+90°** và khảo sát controller local forward `(0,0,1)`; bài test teleport đặt marker `(8,0,6)` trong World. Hai tình huống A/B chỉ dùng để so chế độ cao độ, **không cộng dồn** hai pose như thể là cùng một headset.

### Yêu cầu

1. Tính HMD World position trong A và B, giải thích vì sao có thể khác độ cao dù cùng XR Origin World position.
2. Nếu trong A người lập trình **lại đặt thêm Camera Offset Y = 1,60 m**, HMD World Y sẽ là bao nhiêu? Vì sao sai?
3. Nêu chính xác Transform nào dùng làm tham số `trackingSpace` trong `XRSpacePoseConverter` khi raw pose tương đối với Camera Offset.
4. Với rig yaw +90°, controller forward World trỏ hướng nào nếu local forward là `(0,0,1)`?
5. Nếu A đang ở HMD World `(5.30, 1.68, 1.80)` và teleport marker World `(8,0,6)`, tính displacement **ngang** cần áp vào root để head projection tới marker. Vì sao không ép HMD World Y bằng marker Y=0?
6. Đưa ra hai phép thử phát hiện asset import scale bị nhân 100 và rig parent scale 0,5.
7. Thiết kế một test round-trip World→Tracking→World với parent yaw 90° và offset Y 1,60; nêu tolerance trong mét và độ.
8. Đề xuất kịch bản test sau recenter, đổi Floor/Device và một người chơi ngồi để bảo đảm tầm nhìn/tầm với phù hợp.

### Tự đối chiếu

- **A:** HMD World = `(5,0,2)+(0,0,0)+(0.30,1.68,-0.20)=(5.30,1.68,1.80)`.
- **B:** HMD World = `(5,0,2)+(0,1.60,0)+(0.30,0.06,-0.20)=(5.30,1.66,1.80)`. Đây là điểm nhìn *ảo* theo giả định offset của Device mode.
- A bị cộng nhầm offset: World Y = `1,60+1,68=3,28 m` — lỗi double height.
- Dữ liệu relative-to-Offset thì tham số `trackingSpace` là **Transform Camera Offset**, không phải World Camera hay root XR Origin.
- Yaw +90° biến local forward +Z thành World **+X** theo quy ước Unity trong ví dụ.
- Teleport từ head A `(5.30,1.68,1.80)` tới marker `(8,0,6)` theo mặt phẳng ngang: delta `(8−5.30, 0, 6−1.80) = (2.70,0,4.20)`. Root mới = `(7.70,0,6.20)` nếu không xoay, HMD giữ Y = 1,68. Nếu ép head xuống marker Y=0, người chơi sẽ có cảm giác xuyên sàn.
- Tỉ lệ 1 Unity unit/m, Round-trip test của ví dụ có thể dùng tolerance `0,00001 m` và `0,0001°` trong EditMode; headset runtime cần tolerance thực tế lớn hơn do sampling/late update.
- Không kết luận người dùng phải có eye height 1,68 m. Phép thử kiểm tra **nhất quán tỉ lệ, mode và anchor**, không ép chiều cao cơ thể.

## 20. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Camera.localPosition là World position.” | Nó relative-to-parent; World pose đã gồm root/offset/tracking. |
| “XR Origin ở Y=0 thì mắt luôn Y=0.” | HMD tracked pose và Camera Offset quyết định World eye height. |
| “Chọn Floor mode xong vẫn cộng Camera Y Offset 1,7.” | Floor thường đã chứa chiều cao tính từ sàn, cộng nữa gây double height. |
| “Device mode HMD Y phải bằng 0 mãi mãi.” | Tracking reference có thể thay đổi, người dùng có thể cúi/đứng; local Y không nhất thiết 0. |
| “Mọi tọa độ từ OpenXR đều phải đảo trục thêm lần nữa.” | Unity XR plugin thường đã chuẩn hóa dữ liệu vào hệ Unity theo API. |
| “Teleport nghĩa là set Camera.transform.position.” | Di chuyển XR Origin/locomotion root và tính bù HMD offset. |
| “Scale XR Origin lên để avatar cao hơn.” | Thay scale tracking làm mét vật lý sai; sửa visual avatar/import asset. |
| “TransformPoint và TransformDirection giống nhau.” | Point có translation, direction thì không. |
| “Quaternion Euler cứ cộng góc là ra World.” | Ghép rotation theo frame bằng quaternion, tránh trộn thứ tự Euler. |
| “Hai headset cùng raw tracking pose sẽ thấy cùng World.” | Mỗi headset có origin riêng, phải căn shared anchor. |
| “Test trong XR Simulator đã đủ.” | Simulator không xác nhận floor calibration, tracking latency, comfort và guardian. |

## 21. Checklist trước khi bàn giao XR workshop

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã thiết lập đúng XR loader/OpenXR/XRI và Camera hierarchy chưa? | Camera có đúng một tracking driver; XROrigin/cameraOffset references rõ. |
| Mode Floor/Device có được runtime xác nhận không? | Có query supported/active; không mặc định `TrySet` thành công. |
| Camera Y Offset có áp đúng một lần không? | Floor tránh double height, Device dùng policy/calibration phù hợp. |
| Một Unity unit có bằng một mét trong bài thử không? | Root/parents scale 1; cube/bàn/collider đúng kích thước. |
| Raw tracking pose có đi qua đúng frame không? | Không thiếu Offset, không double-transform World pose. |
| Pose có xử lý cả rotation và direction không? | TransformPoint/Inverse, quaternion, TransformDirection đúng. |
| Teleport/snap turn có di chuyển root thay vì tracked Camera không? | Đúng head offset, không drift hoặc double locomotion. |
| Recenter/tracking lost có quy trình cập nhật anchor không? | Không dùng pose cũ sai reference frame. |
| Seated/standing và chiều cao cá nhân có được tôn trọng không? | UX kiểm tra comfort/tầm với, không hardcode body height. |
| Controller ray/collider có cùng World frame không? | Tương tác đúng ngay cả khi rig yaw/offset thay. |
| Đã thử headset thật ngoài EditMode chưa? | Có test mode/pose/height/performance/comfort và log minh chứng. |

**Ghi nhớ:** trong XR, **pose chỉ có nghĩa khi biết rõ nó nằm trong không gian nào**. XR runtime xác định tracking origin, XR Origin và Camera Offset đặt không gian đó vào Unity World, còn Camera/Controller nhận pose từ thiết bị. Giữ tỉ lệ **1 unit = 1 m**, áp chiều cao **đúng một lần**, chuyển đổi bằng Transform/quaternion đúng frame và dùng locomotion để di chuyển **rig thay vì ghi đè Camera**. Khi phối hợp phép đo, phép thử round-trip và kiểm thử trên headset thật, bạn sẽ có Scene XR với **đầu, tay, sàn và vật thể tương tác nhất quán**.
