# Theo dõi trạng thái tracking, mất theo dõi và recenter để nội dung không nhảy hoặc giữ vị trí sai

Trong một ứng dụng XR Unity, người dùng đặt một mô hình máy móc lên mặt bàn, quay đầu sang chỗ khác rồi trở lại. Nếu headset mất tracking trong chốc lát, mô hình có thể **nhảy vị trí khi tracking phục hồi**; bàn tay ảo đôi khi đứng yên tại pose cũ và tiếp tục kích hoạt nút. Khi người dùng chọn **Recenter**, bảng hướng dẫn có thể xuất hiện quá gần, lệch cao hoặc xoay sai hướng. Chỉ làm cho GameObject “đứng yên” trong vài frame **không giải quyết** vấn đề: phải biết **hệ theo dõi còn cung cấp pose đáng tin không, tracking origin có đổi không và đối tượng thuộc hệ tọa độ nào**.

Bài thuộc chương **Thực hành XR** của **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, lập trình hành vi C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài dùng **XR Plug-in Management / OpenXR / XR Origin** và API `UnityEngine.XR` để theo dõi headset và tay; cách lắp prefab hoặc phần mềm XR Runtime cụ thể phụ thuộc package, thiết bị và nền tảng. Khi làm AR/MR có spatial anchors, ta bổ sung quy tắc **xác minh lại anchor** trước khi hiện nội dung gắn vào thế giới thật.

**Nguyên tắc chủ đạo:** tạm ngăn **hành động gameplay dựa trên pose không đáng tin**, nhưng **không tự điều khiển Camera theo pose cũ** để che mất tracking; sau recenter phải xác định lại cách ánh xạ **tracking space → Unity world space**, không cộng offset tùy tiện.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **device connected**, **pose tracked**, **rotation-only (3DoF)**, **position + rotation (6DoF)** và trạng thái **không rõ**.
- Đọc `InputDevices.GetDeviceAtXRNode`, `CommonUsages.isTracked` và `CommonUsages.trackingState` mà không nhầm việc có thiết bị với việc tracking ổn định.
- Giải thích **tracking origin**, `Device`, `Floor` và lý do `XROrigin`/Camera Offset ảnh hưởng vị trí nội dung.
- Thiết kế state machine **khóa tương tác ngay khi mất tracking**, chỉ mở lại sau khi tracking đủ tốt liên tục trong một khoảng thời gian ngắn.
- Xử lý **mất tracking đầu**, **mất tracking một tay**, **tracking tạm chỉ còn rotation** và **headset mới khởi tạo** bằng những chính sách khác nhau.
- Phân biệt **recenter do người dùng yêu cầu**, **tracking origin tự thay đổi** và **căn chỉnh lại nội dung với spatial anchor**.
- Dùng `XRInputSubsystem.TryRecenter`, `trackingOriginUpdated`, `GetTrackingOriginMode` đúng hợp đồng và chấp nhận runtime có thể từ chối recenter.
- Xây ví dụ `XRTrackingGuard`, `XRRecenterCoordinator` và `XRWorldAnchorAligner` có đường cleanup sự kiện rõ ràng.
- Viết bảng kiểm thử Editor/simulator và **thiết bị thật** về tương tác, độ ổn định không gian, recenter, pause/resume và hiệu năng.

## 2. Bản đồ hệ tọa độ: nơi “nhảy vị trí” bắt đầu

Một XR Runtime trả về vị trí/hướng của thiết bị tương đối với **tracking origin**. Unity dùng **XR Origin** để ánh xạ dữ liệu đó sang **Unity world space**. Camera và controller thường là GameObject con của XR Origin, được cập nhật bởi hệ XR/Input System/Tracked Pose Driver tương ứng.

```text
Unity Scene (World)
├── XROrigin                         <-- ánh xạ tracking space vào world
│   ├── Camera Offset                <-- offset chiều cao tùy origin mode
│   │   └── Main Camera (XR tracked) <-- pose đầu do runtime cập nhật
│   ├── Left Controller/Hand         <-- pose thiết bị trái
│   └── Right Controller/Hand        <-- pose thiết bị phải
├── WorldContentRoot                 <-- đối tượng đặt trong thế giới ảo/thật
│   ├── MachineModel
│   └── InstructionMarker
└── TrackingStatusUI                 <-- feedback khi pose không tin cậy
```

Mô hình ánh xạ đơn giản:

\[
P_{\text{world}} =
T_{\text{XR Origin→World}}\,
T_{\text{Tracking→Origin}}\,
P_{\text{device local}}.
\]

Ký hiệu thể hiện **thành phần biến đổi** chứ không yêu cầu tạo ba ma trận bằng tay trong bài thực hành: `XR Origin` và XR runtime đã quản lý nhiều phép biến đổi. Nếu runtime **đổi origin tham chiếu** trong khi script lại cộng một offset “sửa camera” lần nữa, thế giới ảo có thể bị dịch/đảo hướng **hai lần**.

### 2.1. Ba loại nội dung cần chính sách khác nhau

| Loại nội dung | Gắn vào đâu? | Khi mất tracking | Sau recenter |
| --- | --- | --- | --- |
| **World-locked VR**: bàn, checkpoint, vật phẩm trong level. | WorldContentRoot của Scene, **không gắn trực tiếp vào Camera**. | Dừng thao tác phụ thuộc pose, giữ trạng thái gameplay có chủ đích; không ghi đè Camera. | Kiểm lại vị trí tương đối người chơi/không gian an toàn; chỉ dịch cả world root nếu chủ ý căn chỉnh lại. |
| **Spatially anchored AR/MR**: vật bám vào bàn thật, tường thật. | Anchor/trackable từ AR Foundation hoặc platform spatial anchors. | Ẩn/tạm khóa vật nếu anchor chưa tracking đủ hoặc mất relocalization. | Chờ anchor được resolve/relocalize rồi căn chỉnh, không dùng pose cache như thể còn hợp lệ. |
| **View-relative UI**: hướng dẫn ngắn hoặc trạng thái ứng dụng. | UI theo camera hoặc hệ XR UI thích hợp. | Không giả định HMD vẫn cho pose để hiển thị chính xác; có thể dùng system UI/mirror output. | Đặt lại hướng/khoảng cách **một lần** sau tracking ổn định nếu UI cần theo hướng mới. |

**Không lấy “vật không dịch trong Unity Transform” làm tiêu chuẩn duy nhất.** Với AR, một `WorldContentRoot` có thể giữ nguyên Transform trong Scene nhưng **trượt khỏi vật thể thật** sau relocalization; đánh giá theo **mốc vật lý** mới có ý nghĩa.

### 2.2. Chế độ tracking origin

| Origin mode | Ý nghĩa sử dụng | Điểm dễ sai |
| --- | --- | --- |
| `TrackingOriginModeFlags.Device` | Gốc tham chiếu gần vị trí/orientation thiết bị lúc khởi tạo/recenter, không tự hàm ý gốc trên mặt sàn. | Đặt Camera Offset cao hai lần; hiểu local y là chiều cao so mặt sàn. |
| `TrackingOriginModeFlags.Floor` | Gốc do runtime xác định gần mặt sàn, pose bao gồm độ cao thiết bị so với sàn. | Thêm offset chiều cao người dùng lần nữa làm camera/vật lệch dọc. |
| `TrackingOriginModeFlags.Unbounded` hoặc mode theo tracking reference | Runtime dùng mốc phù hợp môi trường/hệ, có thể thay đổi. | Giả định tọa độ tracking origin không bao giờ được cập nhật. |
| `Unknown` | Không thể xác định mode. | Coi gốc chưa xác minh là world calibration chính xác. |

**Không áp đặt Floor cho mọi thiết bị**; hỏi `XRInputSubsystem.GetSupportedTrackingOriginModes`/`GetTrackingOriginMode` hoặc để cấu hình XR Origin lựa chọn theo runtime. `TrySetTrackingOriginMode` có thể không thành công. Chiều cao, vị trí đứng/ngồi và guardian/boundary đều là yếu tố phải thử trên headset thật.

## 3. Trạng thái tracking: connected khác tracked

`InputDevice.isValid` chỉ cho biết handle thiết bị hiện hợp lệ. Nó **không chứng minh 6DoF pose đang được track**. Trong Unity XR:

- `CommonUsages.isTracked` (bool) thông báo thiết bị đang được theo dõi khi runtime cung cấp usage.
- `CommonUsages.trackingState` trả `InputTrackingState` dạng cờ: `Position`, `Rotation`, có thể thêm `Velocity`/`AngularVelocity` và các cờ khác.
- `TryGetFeatureValue(...)` trả **false** nếu usage không có hoặc thiết bị không hợp lệ; không tự đồng nhất “feature không hỗ trợ” với “giá trị pose = zero”.
- Cờ **Rotation** không tự bảo đảm có **Position**. App yêu cầu tay 6DoF phải kiểm cả hai.
- Mất tín hiệu track của controller **không có nghĩa headset cũng mất tracking**; không cần khóa mọi chức năng chỉ vì một tay đã ra ngoài vùng camera.

| Tình huống | isValid | isTracked | trackingState (ví dụ) | Quyết định của lab 6DoF |
| --- | --- | --- | --- | --- |
| Headset ổn định | true | true | Position + Rotation | Có thể mở tương tác sau thời gian ổn định. |
| Headset còn biết hướng | true | true | Rotation, không Position | **Degraded**: không dùng hành động đòi vị trí thật. |
| Hệ đã báo mất theo dõi | true | false | Bất kỳ | **Lost**: khóa tương tác nguy cơ cao. |
| Chưa có thiết bị/khởi tạo | false | Không đọc được | Không đọc được | **Unknown**: khóa cho đến khi xác minh. |
| Runtime không cung cấp trackingState | true | true/không có | TryGetFeatureValue trả false | **Unknown** trong lab; phải có fallback được thử riêng trên platform. |

**Thận trọng với 3DoF:** một app được thiết kế thật sự cho 3DoF có thể **cho phép interaction dựa trên rotation-only**. Lab này yêu cầu **6DoF** cho tay/head position, nên quy tắc khóa khi thiếu Position là chủ ý của bài, không phải quy định toàn ngành.

## 4. Thiết kế state machine: khóa nhanh, mở lại có kiểm chứng

Một XR app cần hai loại hành động khác nhau:

1. **Không cho phép hành động rủi ro** ngay khi dữ liệu pose không đủ: grab/drop, teleport, chọn mục tiêu, bấm xác nhận bằng ray từ tay mất tracking.
2. **Không bật/tắt trạng thái liên tục** khi tracking vừa khôi phục và dao động vài frame: đợi dữ liệu 6DoF **liên tục** trong khoảng ngắn trước khi mở lại.

```mermaid
flowchart TD
    A["Khởi động<br/>Unknown / Locked"]
    B["Đọc trạng thái Head + Hands"]
    C{"Head có Position + Rotation<br/>và alignment hợp lệ?"}
    D["Locked: chặn hành động<br/>không cập nhật pose giả"]
    E["Reacquiring<br/>đợi stable 0,5 s"]
    F["Ready: cho phép head-dependent actions"]
    G["Origin updated / recenter<br/>invalidate alignment nếu cần"]
    A --> B --> C
    C -->|"Không"| D --> B
    C -->|"Có"| E --> F
    F -->|"mất tracking"| D
    F -->|"recenter"| G --> D
```

**Không áp dụng delay trước khi khóa** một hành động nguy cơ cao: khoảng 100–200 ms thiếu tracking vẫn có thể tạo tương tác sai. Thời gian chờ chỉ dùng khi **khôi phục**. Với feedback hiển thị, có thể làm mượt chuyển đổi trực quan riêng, nhưng trạng thái cho phép tương tác vẫn phải an toàn.

### 4.1. Chính sách ứng dụng

| Chất lượng hiện tại | Hành vi gameplay | Phản hồi người dùng |
| --- | --- | --- |
| Head Unknown/Lost | Khóa interaction phụ thuộc head pose; pause input không an toàn. | Thông báo đơn giản; không dựa duy nhất vào panel 3D nếu headset không hiển thị đúng. |
| Head RotationOnly | Không teleport/đặt vật bằng 6DoF; chỉ tính năng 3DoF được thiết kế rõ. | Nêu “Chưa có theo dõi vị trí”. |
| Head Full6DoF, tay trái Lost | Head/world view vẫn hoạt động; chỉ khóa hành động tay trái. | Ẩn ray/ghost hand trái hoặc báo trạng thái controller. |
| Head Full6DoF nhưng anchor chưa xác minh | Không cho tương tác với nội dung anchored dù HMD pose đã tốt. | Chờ định vị lại nội dung, hiển thị placeholder đáng tin. |
| Tracking Full6DoF liên tục đủ khoảng ổn định | Mở lại action phù hợp; không replay input cũ. | Tắt cảnh báo/cho thao tác mới. |

**Không đóng băng `Main Camera.transform`** bằng cách chép pose cuối trong `LateUpdate`. Camera XR được runtime/Tracked Pose Driver cập nhật, và can thiệp camera kiểu này có thể gây lệch hình, tăng motion sickness hoặc xung đột reprojection. Hệ thống an toàn của headset và guardian vẫn phải được ưu tiên.

## 5. Chuẩn bị workshop: XR Origin và môi trường thử

### 5.1. Cấu hình dự án

1. Xác nhận **Unity Editor**, render pipeline và **XR Plug-in Management / OpenXR** tương thích target headset. Nếu dự án dùng **XR Interaction Toolkit (XRI)**, ghi rõ package version vì cấu trúc prefab/component và API interactor thay đổi giữa major versions.
2. Tạo Scene `XRTrackingLab` có **một XR Origin** đúng template. Đảm bảo **Main Camera** được pose driver cập nhật từ headset; không thêm một camera script khác đồng thời ghi world pose.
3. Dùng Input System/XRI nếu cần UI/controller interactions; không bắt buộc XRI chỉ để đọc `UnityEngine.XR` tracking flags.
4. Thêm `WorldContentRoot` và một mô hình mẫu `TableMarker` ở vị trí an toàn trong Scene. **Không parent TableMarker dưới Camera.**
5. Thêm một panel/label trạng thái `TrackingWarning`, có phương án phản hồi khi HMD pose không còn đáng tin. Với VR, panel chỉ mang tính hỗ trợ; **không thay thế system UI/guardian** của thiết bị.
6. Thêm GameObject `TrackingServices` chứa hai script ở mục 6 và 8. Khi dùng nội dung anchored trong MR/AR, thêm `XRWorldAnchorAligner` (mục 10) và nguồn anchor độc lập từ runtime/platform.
7. Chạy ở Editor với XR simulator cho **state-machine tests**, sau đó build lên **headset thật** để kiểm tracking loss, recenter, boundary và cảm giác người dùng.

**Lưu ý:** một số XR simulators mô phỏng pose đầu/tay nhưng **không mô phỏng đầy đủ mất tracking, relocalization, stage recenter hoặc boundary native**. Các kiểm thử đó không thể kết luận chỉ bằng Editor.

### 5.2. Hierarchy đề xuất

```text
XRTrackingLab
├── XR Origin (XROrigin component)
│   ├── Camera Offset
│   │   └── Main Camera (tracked HMD pose)
│   ├── Left Controller
│   └── Right Controller
├── WorldContentRoot                (không nằm trong XR Origin)
│   ├── TableMarker
│   └── ContentReference            (đối chiếu anchor nếu có)
├── TrackingServices
│   ├── XRTrackingGuard
│   └── XRRecenterCoordinator
├── TrackingWarning                 (UI trạng thái)
└── ResolvedPhysicalAnchor          (từ hệ anchor, tùy chọn)
```

## 6. Code 1 — `XRTrackingGuard.cs`: đọc pose và khóa tương tác

Script dùng **`UnityEngine.XR`**, không phụ thuộc trực tiếp namespace XRI. Nó quan sát **Head/LeftHand/RightHand**, chỉ cho phép head-dependent actions khi Head đạt **Position + Rotation liên tục** và **alignment đã được xác nhận**. Hand interactions phải kiểm thêm tay tương ứng.

Tạo `Assets/Scripts/XR/XRTrackingGuard.cs`:

```csharp
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.XR;

public sealed class XRTrackingGuard : MonoBehaviour
{
    public enum PoseQuality
    {
        Unknown,
        Lost,
        RotationOnly,
        FullSixDof
    }

    [Header("Policy for this 6DoF workshop")]
    [SerializeField, Min(0f)]
    private float stableRecoverySeconds = 0.5f;

    [Header("Optional feedback; not a native XR safety UI")]
    [SerializeField] private GameObject trackingWarning;
    [SerializeField] private UnityEvent onInteractionBlocked;
    [SerializeField] private UnityEvent onInteractionReady;

#if UNITY_EDITOR
    [Header("Policy test only; not real tracking loss")]
    [SerializeField] private bool simulateHeadLossInEditor;
#endif

    private bool ready;
    private bool alignmentConfirmed = true;
    private float fullTrackingSince = -1f;

    public PoseQuality HeadQuality { get; private set; }
    public PoseQuality LeftHandQuality { get; private set; }
    public PoseQuality RightHandQuality { get; private set; }

    public bool CanInteract => ready;
    public bool CanUseLeftHand =>
        ready && LeftHandQuality == PoseQuality.FullSixDof;
    public bool CanUseRightHand =>
        ready && RightHandQuality == PoseQuality.FullSixDof;

    private void OnEnable()
    {
        ready = false; // Fail closed at startup.
        fullTrackingSince = -1f;
        if (trackingWarning != null)
            trackingWarning.SetActive(true);
        onInteractionBlocked?.Invoke();
    }

    private void Update()
    {
        HeadQuality = ReadQuality(XRNode.Head);
        LeftHandQuality = ReadQuality(XRNode.LeftHand);
        RightHandQuality = ReadQuality(XRNode.RightHand);

#if UNITY_EDITOR
        if (simulateHeadLossInEditor)
            HeadQuality = PoseQuality.Lost;
#endif

        bool headReliable =
            HeadQuality == PoseQuality.FullSixDof;

        if (!headReliable || !alignmentConfirmed)
        {
            fullTrackingSince = -1f;
            SetReady(false);
            return;
        }

        if (fullTrackingSince < 0f)
            fullTrackingSince = Time.unscaledTime;

        if (!ready && Time.unscaledTime - fullTrackingSince
            >= stableRecoverySeconds)
        {
            SetReady(true);
        }
    }

    // Gọi khi runtime đổi tracking origin,
    // kể cả khi pose vẫn báo tracked.
    public void NotifyOriginChanged()
    {
        fullTrackingSince = -1f;
        SetReady(false);
    }

    // Dùng khi world-anchored content cần relocalization.
    public void RequireAnchorRevalidation()
    {
        alignmentConfirmed = false;
        NotifyOriginChanged();
    }

    // Chỉ gọi sau khi nguồn anchor thật sự xác nhận
    // đã có pose hợp lệ, và content được căn đúng.
    public void ConfirmAnchorAlignment()
    {
        alignmentConfirmed = true;
        fullTrackingSince = -1f;
        SetReady(false);
    }

    private void SetReady(bool value)
    {
        if (ready == value)
            return;

        ready = value;
        if (trackingWarning != null)
            trackingWarning.SetActive(!value);

        if (value)
            onInteractionReady?.Invoke();
        else
            onInteractionBlocked?.Invoke();
    }

    public static PoseQuality ReadQuality(XRNode node)
    {
        InputDevice device =
            InputDevices.GetDeviceAtXRNode(node);

        if (!device.isValid)
            return PoseQuality.Unknown;

        bool hasTrackedFlag = device.TryGetFeatureValue(
            CommonUsages.isTracked, out bool isTracked);

        if (hasTrackedFlag && !isTracked)
            return PoseQuality.Lost;

        if (!device.TryGetFeatureValue(
            CommonUsages.trackingState,
            out InputTrackingState state))
        {
            // Không đoán Position từ isTracked=true.
            return PoseQuality.Unknown;
        }

        bool hasRotation =
            (state & InputTrackingState.Rotation) != 0;
        bool hasPosition =
            (state & InputTrackingState.Position) != 0;

        if (hasRotation && hasPosition)
            return PoseQuality.FullSixDof;
        if (hasRotation)
            return PoseQuality.RotationOnly;

        return PoseQuality.Lost;
    }

    private void OnDisable()
    {
        ready = false;
        fullTrackingSince = -1f;
        if (trackingWarning != null)
            trackingWarning.SetActive(true);
        onInteractionBlocked?.Invoke();
    }
}
```

### 6.1. Đọc chính xác hoạt động của script

- **Không có headset khi khởi động:** `device.isValid=false` → `Unknown` → `CanInteract=false`. Không coi vị trí camera ở `(0,0,0)` là pose hợp lệ.
- **Thiết bị báo tracked nhưng chỉ có Rotation:** `RotationOnly` → khóa tác vụ cần 6DoF. UI có thể thông báo rõ lý do.
- **Mất tracking:** `CanInteract` chuyển sang false **ngay tại frame quan sát được lỗi**. Những thao tác gameplay cần **gọi guard ở điểm xử lý action**, không chỉ nhìn icon cảnh báo.
- **Lấy lại tracking:** phải đủ `stableRecoverySeconds` dùng `Time.unscaledTime`, nên vẫn khôi phục được khi game đặt `Time.timeScale=0`.
- **Origin thay đổi:** `NotifyOriginChanged` cắt quyền tương tác và bắt đầu lại khoảng ổn định. Nếu nội dung có spatial anchor, `RequireAnchorRevalidation` giữ khóa cho tới khi `ConfirmAnchorAlignment` được gọi sau khi relocalize.
- **Tay trái/tay phải:** `CanUseLeftHand` và `CanUseRightHand` yêu cầu **vừa có HMD ổn định vừa có pose tay tương ứng**, không phụ thuộc tay còn lại.

**Giới hạn cố ý:** Runtime nào **không hỗ trợ `CommonUsages.trackingState`** sẽ trả `Unknown` trong lab, kể cả khi `isTracked=true`. Đó là cách **fail closed** cho một bài kiểm thử 6DoF. Sản phẩm có thể cần adapter theo OpenXR/Meta/SteamVR/AR Foundation để xác nhận chất lượng bằng API khác; phải thử trên thiết bị thật trước khi thay fallback.

### 6.2. Sử dụng guard trong interaction, không chỉ ở UI

Ví dụ đoạn mã trong gameplay script xử lý một hành động ở tay phải:

```csharp
// Trong một Component sở hữu gameplay action:
[SerializeField] private XRTrackingGuard trackingGuard;

public void TryUseToolFromRightHand()
{
    if (trackingGuard == null ||
        !trackingGuard.CanUseRightHand)
        return;

    // Chỉ tại đây mới đọc controller pose/đặt đối tượng
    // hoặc thực hiện hành động đã được server/logic cho phép.
    PerformToolAction();
}

private void PerformToolAction()
{
    // Thay bằng hành động thực tế của ứng dụng.
}
```

Đây là **đoạn trích để gắn trong một MonoBehaviour đang có**, không phải một file C# độc lập. Các thành phần XRI như ray interactors, teleport providers và grab interactors có API bật/tắt theo package version. Cần **tắt/khoá đúng interactor hoặc check guard trước gameplay command**, không vô hiệu hóa toàn bộ XR tracking subsystem vì một tay bị mất pose.

### 6.3. Vì sao không lấy ngưỡng “nhảy 0,5 m” làm nguồn sự thật?

Một người có thể **thật sự di chuyển nhanh**. So delta giữa hai Camera poses mà không biết vận tốc, frame time, origin change và trạng thái runtime sẽ tạo false positive. Ngược lại, headset có thể đứng ở vị trí cũ khi tracking đã mất nên delta bằng 0 — **không chứng minh tracking còn tốt**. Đọc cờ tracking là nguồn ban đầu; số đo delta/pose được dùng **để phát hiện bất thường bổ sung và điều tra**, không thay thế trạng thái runtime.

## 7. Recenter là thay đổi mốc tọa độ, không phải “đặt Camera bằng zero”

**Recenter** thường là yêu cầu runtime xác định lại cách tham chiếu pose đầu/thiết bị. Hệ quả tùy runtime, tracking origin mode và chính sách XR Origin:

- Camera local pose có thể thay đổi dù người dùng không di chuyển theo cách nhận thức thông thường.
- Tracking origin **Device** hoặc một mốc khác có thể dịch/yaw lại; với **Floor**, runtime có thể từ chối một số thao tác recenter.
- `XRInputSubsystem.TryRecenter()` trả **bool**: `false` là không được hỗ trợ/không thực hiện; **không được giả báo đã căn lại**.
- `XRInputSubsystem.trackingOriginUpdated` có thể phát khi mode hoặc vị trí origin thay đổi, **kể cả không do nút recenter của game**.
- Điều chỉnh camera height/offset hai lần sau một tracking-origin change làm nội dung lệch dọc.
- Nút recenter VR không thay thế **relocalization của AR spatial anchors** hay sửa tự động đồ vật world-locked bị đặt sai.

**Không gọi recenter liên tục trong `Update` hoặc mỗi lần tracking mất rồi có lại.** Người dùng có thể đang di chuyển trong không gian thật; tự recenter có thể gây bước nhảy ngoài ý muốn. Nên để recenter là **hành động rõ ràng của người dùng**, trừ khi thiết kế platform có quy trình định vị khác được hỗ trợ.

### 7.1. Chính sách theo từng loại nội dung

| Nội dung | Sau recenter cần làm gì? | Không nên làm gì? |
| --- | --- | --- |
| Bàn/đạo cụ VR theo level | Giữ hierarchy world đúng; nếu app chủ ý reset hướng spawn, dịch **XR Origin/level root** theo API và luật gameplay đã định. | Đặt Camera.transform về `Vector3.zero` mỗi lần. |
| UI đặt cách mặt 1–2 m | Đợi Head Full6DoF ổn định, tính lại vị trí/hướng UI một lần theo phương ngang và khoảng cách an toàn. | Lerping UI theo pose đã mất mỗi frame tạo drift. |
| Vật gắn bàn thật bằng spatial anchor | Đợi provider xác nhận anchor tracking/relocalized; align content root với mốc hợp lệ. | Lấy **last known anchor pose** làm sự thật mãi mãi. |
| Teleport checkpoint | Tạm chặn teleport/locomotion trong giai đoạn mất tracking/recenter. | Recenter biến thành teleport ngoài ý muốn. |

## 8. Code 2 — `XRRecenterCoordinator.cs`: lắng nghe đổi origin và yêu cầu recenter

Tạo file `Assets/Scripts/XR/XRRecenterCoordinator.cs`. Script lấy `XRInputSubsystem` từ Unity, đăng ký `trackingOriginUpdated`, đồng thời hỗ trợ **nút do người dùng bấm**. Nó chỉ báo rằng hệ XR đã nhận yêu cầu recenter; **không tự di chuyển WorldContentRoot hoặc Camera**.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.XR;

public sealed class XRRecenterCoordinator : MonoBehaviour
{
    [SerializeField] private XRTrackingGuard trackingGuard;
    [SerializeField] private bool contentRequiresAnchorValidation;
    [SerializeField] private UnityEvent onOriginUpdated;
    [SerializeField] private UnityEvent onRecenterAccepted;

    private readonly List<XRInputSubsystem> available =
        new List<XRInputSubsystem>();
    private readonly List<XRInputSubsystem> subscribed =
        new List<XRInputSubsystem>();

    private Coroutine polling;
    public TrackingOriginModeFlags LastOriginMode
    {
        get;
        private set;
    }

    private void OnEnable()
    {
        RefreshSubsystems();
        polling = StartCoroutine(RefreshWhileEnabled());
    }

    private IEnumerator RefreshWhileEnabled()
    {
        // XR loader có thể khởi tạo sau OnEnable.
        var interval = new WaitForSecondsRealtime(1f);
        while (true)
        {
            RefreshSubsystems();
            yield return interval;
        }
    }

    public void RefreshSubsystems()
    {
        available.Clear();
        SubsystemManager.GetSubsystems(available);

        // Unsubscribe subsystem không còn được trả về.
        for (int i = subscribed.Count - 1; i >= 0; i--)
        {
            XRInputSubsystem subsystem = subscribed[i];
            if (subsystem != null && available.Contains(subsystem))
                continue;

            if (subsystem != null)
                subsystem.trackingOriginUpdated -= HandleOriginUpdated;
            subscribed.RemoveAt(i);
        }

        foreach (XRInputSubsystem subsystem in available)
        {
            if (subsystem == null || subscribed.Contains(subsystem))
                continue;

            subsystem.trackingOriginUpdated += HandleOriginUpdated;
            subscribed.Add(subsystem);
        }
    }

    // Gắn với nút "Recenter" có chủ đích của người dùng.
    public void RequestUserRecenter()
    {
        RefreshSubsystems();

        foreach (XRInputSubsystem subsystem in subscribed)
        {
            if (subsystem == null || !subsystem.running)
                continue;

            if (subsystem.TryRecenter())
            {
                InvalidateTrackingUntilStable();
                onRecenterAccepted?.Invoke();
                return;
            }
        }

        Debug.LogWarning(
            "XR runtime không thực hiện recenter ở origin mode hiện tại.",
            this);
    }

    private void HandleOriginUpdated(XRInputSubsystem subsystem)
    {
        LastOriginMode = subsystem.GetTrackingOriginMode();
        InvalidateTrackingUntilStable();
        onOriginUpdated?.Invoke();
    }

    private void InvalidateTrackingUntilStable()
    {
        if (trackingGuard == null)
            return;

        if (contentRequiresAnchorValidation)
            trackingGuard.RequireAnchorRevalidation();
        else
            trackingGuard.NotifyOriginChanged();
    }

    private void OnDisable()
    {
        if (polling != null)
            StopCoroutine(polling);

        polling = null;
        foreach (XRInputSubsystem subsystem in subscribed)
        {
            if (subsystem != null)
                subsystem.trackingOriginUpdated -= HandleOriginUpdated;
        }
        subscribed.Clear();
        available.Clear();
    }
}
```

### 8.1. Điều cần kiểm trong Inspector

- Gán `TrackingGuard` đúng instance của Scene.
- **`Content Requires Anchor Validation = false`** nếu Scene chỉ là level VR thuần và content không phụ thuộc spatial anchor; khi origin đổi, guard tạm khóa và mở lại sau Head ổn định.
- **`Content Requires Anchor Validation = true`** nếu nội dung world-anchored AR/MR phải được resolve lại; guard sẽ **giữ khóa** cho đến khi một hệ anchor tin cậy gọi `ConfirmAnchorAlignment`.
- `On Origin Updated` có thể nối với một **anchor relocalization service** tùy platform, nhưng **không gọi align liên tục bằng last-known pose**.
- Nút Recenter gọi `RequestUserRecenter`; `TryRecenter() == true` **không chứng minh** toàn bộ anchor/gameplay đã được căn lại. Runtime cũng có thể phát `trackingOriginUpdated` sau đó, nên callback phải **idempotent**.

**Quan trọng:** `RefreshWhileEnabled` quét các subsystem theo chu kỳ để xử lý XR loader khởi động muộn. Production project có thể thay polling bằng lifecycle hooks của XR manager; không cần mỗi frame. Từ công cụ này có thể thấy `GetTrackingOriginMode` là origin mode hiện tại, **không phải vị trí world anchor**.

### 8.2. Không đồng nhất hai sự kiện

**User-requested recenter accepted** là kết quả `TryRecenter`. **Origin updated** là sự kiện runtime báo hệ tọa độ đã thay đổi. Đôi khi cả hai xảy ra gần nhau; đôi khi origin thay đổi do tracking recovery/platform settings; đôi khi user-request bị từ chối. **Phải xử lý được cả ba**.

## 9. Khi nội dung anchored không còn ở đúng chỗ: đừng dựa vào pose cache

Với VR thuần, GameObject ở level world-space có thể được đặt theo thiết kế Scene. Với AR/MR, `WorldContentRoot` có thể phải khớp vị trí thật của **một bàn, mặt phẳng hoặc spatial anchor**. Hệ thống theo dõi và hệ thống anchor **không phải một**:

- **Head tracked** không bảo đảm **spatial anchor tracked**. Head có 6DoF nhưng anchor bàn đang bị mất hoặc đang relocalize.
- **ARSession tracking/relocalizing** (AR Foundation) cần được kiểm theo phiên bản ARSubsystems/AR Foundation, khác với `InputTrackingState` của HMD.
- **ARAnchor/ARTrackable** có tracking state theo provider, và một persistent anchor ID có thể cần **resolve lại** khi khởi động/session đổi.
- Khi tracking origin thay đổi, có thể cần **đối chiếu lại origin transform với mốc thật**, không được áp offset cũ như “hệ số sửa”.
- Nếu không có anchor hợp lệ, nên **ẩn hoặc khóa tương tác vật anchored** và thông báo không gian đang được định vị lại.

### 9.1. Ba câu hỏi trước khi sửa Transform

1. Nội dung có cần giữ **cùng vị trí trong thế giới thực** hay chỉ cần cùng vị trí trong level ảo?
2. Mốc nào cung cấp sự thật: **spatial anchor**, mặt phẳng/marker được track, calibration point do người dùng chọn, hay pose HMD?
3. Mốc đó **còn hợp lệ sau recenter** chưa? Nếu không, phải chờ relocalization thay vì dùng `lastKnownPose` mãi mãi.

**Đừng lấy Camera làm “anchor thật”** cho đồ vật gắn mặt bàn: camera chuyển động theo người dùng. Ngược lại, một UI cần luôn cách mắt 1,5 m thì cũng không nên cố bám vào spatial anchor của bàn.

## 10. Code 3 — `XRWorldAnchorAligner.cs`: căn world root sau khi anchor hợp lệ

Đây là **mẫu căn chỉnh một mốc theo yaw + vị trí** cho phòng học VR/MR. Nó chỉ áp dụng khi bạn **đã có pose world-space hợp lệ của một mốc thực** từ hệ anchor/marker riêng. Không dùng script này để “tự tìm” anchor hoặc để ép Camera.

Tạo `Assets/Scripts/XR/XRWorldAnchorAligner.cs`:

```csharp
using UnityEngine;

public sealed class XRWorldAnchorAligner : MonoBehaviour
{
    [Header("Content hierarchy")]
    [SerializeField] private Transform contentRoot;
    [SerializeField] private Transform contentReference;

    [Header("Independently resolved physical reference")]
    [SerializeField] private Transform resolvedAnchor;
    [SerializeField] private XRTrackingGuard trackingGuard;

    // Chỉ gọi khi nhà cung cấp anchor đã xác nhận:
    // - anchor tracked/valid;
    // - pose là world-space cùng hệ với content;
    // - nội dung thực sự cần giữ tại mốc vật lý đó.
    public bool AlignAfterAnchorIsVerified()
    {
        if (contentRoot == null ||
            contentReference == null ||
            resolvedAnchor == null ||
            !contentReference.IsChildOf(contentRoot) ||
            resolvedAnchor.IsChildOf(contentRoot))
        {
            Debug.LogWarning(
                "Anchor/content hierarchy không hợp lệ.", this);
            return false;
        }

        // Chỉ quay yaw để giữ mặt sàn nằm ngang.
        float deltaYaw = Mathf.DeltaAngle(
            contentReference.eulerAngles.y,
            resolvedAnchor.eulerAngles.y);

        contentRoot.Rotate(
            Vector3.up, deltaYaw, Space.World);

        // Sau quay, dịch root để reference trùng anchor.
        Vector3 delta = resolvedAnchor.position -
                        contentReference.position;
        contentRoot.position += delta;

        // Cho phép guard chờ tracking ổn định trước resume.
        if (trackingGuard != null)
            trackingGuard.ConfirmAnchorAlignment();

        return true;
    }
}
```

### 10.1. Khi nào ví dụ này đúng?

**Giả định cần giữ:** `ContentReference` là mốc con của `WorldContentRoot`; `ResolvedAnchor` là mốc thật **không nằm dưới content root**, đã có pose **hợp lệ trong cùng Unity world space**; hệ chỉ yêu cầu khớp **vị trí và hướng yaw**, không có scale drift và không đòi khớp pitch/roll. Nếu mốc thực yêu cầu xoay đủ 3D hoặc căn chỉnh nhiều mốc, cần thuật toán 6DoF/multi-anchor khác và kiểm chất lượng phép đo.

**Không gọi hàm này mỗi frame:** dữ liệu anchor có thể nhiễu; mỗi frame quay/dịch content root sẽ gây rung. Gọi một lần **sau khi anchor relocalized và pose ổn định**; có thể ẩn content trong lúc chỉnh và hiện khi đã qua bước xác nhận. Nếu runtime tự cung cấp đúng world pose cho từng anchored object, **không cần thêm script root alignment**: tránh căn chỉnh hai lần.

### 10.2. Một lỗi thường gặp khi hệ tọa độ đổi

Giả sử content reference ở world `(2,0,3)` và resolved physical anchor được xác nhận ở `(2.2,0,3.1)`, hai hướng yaw bằng nhau. Dịch root thêm `(+0.2,0,+0.1)` sẽ khớp vị trí tham chiếu. Nếu **mỗi lần trackingOriginUpdated** lại cộng `(+0.2,0,+0.1)` từ phép đo cũ, sau hai lần bạn sẽ dịch tổng cộng `(+0.4,0,+0.2)` — **drift do cộng offset lặp**. Vì vậy phải **tính lại delta từ current reference sang current valid anchor**, không tái sử dụng delta cũ.

## 11. Thực hành từng bước: từ mất tracking tới recenter

### 11.1. Lab A — Head tracking

1. Dựng `XRTrackingLab` như mục 5, đặt `XRTrackingGuard` trên `TrackingServices` và gán `TrackingWarning`.
2. Bật XR simulator trong Editor; xác nhận trạng thái `FullSixDof` **nếu simulator thực sự cung cấp cả hai tracking flags**. Nếu báo `Unknown`, đó có thể là giới hạn của simulator/provider, không sửa code thành “isValid nghĩa là full”.
3. Trong Editor, bật **Simulate Head Loss In Editor** ở Guard. `CanInteract` phải thành false **trong frame kiểm**, panel cảnh báo bật. Camera vẫn thuộc XR runtime/simulator, không bị ép pose.
4. Tắt cờ mô phỏng; khi có đủ head tracking, đợi **0,5 giây unscaled** rồi `CanInteract` mới true.
5. Thử bật/tắt mô phỏng nhiều lần liên tục; hệ không tự phát gameplay interaction trong các khoảng mất tracking.
6. Dừng Play Mode; kiểm không để state UI/editor settings bất thường. Mô phỏng này chỉ xác nhận **policy của app**, chưa chứng minh hệ tracking thật.

### 11.2. Lab B — Một tay mất tracking

1. Đặt một action thử ở tay phải, handler kiểm `guard.CanUseRightHand`.
2. Đưa controller ra ngoài vùng tracking **chỉ khi đang ngồi hoặc đứng an toàn, có người giám sát và theo hướng dẫn headset**, hoặc dùng tính năng simulator/API test tương ứng.
3. Khi RightHand thiếu Position/Rotation, action tay phải không thực hiện; action dùng tay trái không bị khóa nếu head và tay trái vẫn tốt.
4. Khi tay phải trở lại, tiếp tục **chỉ sau khi tracking flags hợp lệ**. Ở bài mẫu, thời gian phục hồi HMD áp dụng trên `CanInteract`, còn tay phải được chấp nhận ngay khi quality báo Full6DoF. Sản phẩm cần **thêm debounce riêng cho tay** nếu dữ liệu hand tracking hay nhấp nháy.
5. Kiểm không còn đối tượng bị “giữ” bằng ray/attach cũ sau khi tay mất tracking; owner của grab interaction phải có quy tắc cancel hoặc drop an toàn.

**Không cố tình đi khỏi vùng guardian hoặc tháo headset khi đang di chuyển** để tạo lỗi. Dùng simulation, test tools của runtime hoặc thao tác tĩnh có kiểm soát.

### 11.3. Lab C — User recenter không có spatial anchor

1. Đặt `Content Requires Anchor Validation = false` trong coordinator.
2. Chạy trên headset hỗ trợ, đứng/ngồi ở vị trí an toàn; nhấn nút `RequestUserRecenter`.
3. Nếu `TryRecenter` bị từ chối, log rõ và **không tuyên bố đã căn lại**.
4. Nếu được chấp nhận hoặc runtime tự phát `trackingOriginUpdated`, guard tạm khóa input; chỉ mở lại sau Full6DoF ổn định.
5. Kiểm `Camera` vẫn do runtime cập nhật; `TableMarker` không bị “giật theo camera” do parent sai.
6. Kiểm khoảng cách UI, hướng teleport target và floor height theo tracking origin mode. Nếu sai, sửa **cấu hình XR Origin/camera offset** chứ không ép pose head ở Update.

### 11.4. Lab D — Spatial anchor và thay đổi origin

1. Trước khi recenter, cung cấp một anchor/marker có tracking state **hợp lệ từ hệ AR/MR riêng**; đặt `ContentReference` đúng mốc trên model.
2. Bật `Content Requires Anchor Validation = true`. Khi origin đổi, `CanInteract` giữ false.
3. Đợi nhà cung cấp anchor xác nhận relocalization/resolve thành công. Không tái sử dụng raw pose từ phiên trước khi chưa được xác minh.
4. Nếu content root cần hiệu chỉnh, gọi `AlignAfterAnchorIsVerified()` **một lần**; sau đó script gọi `ConfirmAnchorAlignment`.
5. Chờ HMD Full6DoF ổn định rồi mở tương tác; xác nhận `TableMarker` vẫn trùng mốc vật lý.
6. Lặp vài lần cùng một recenter/relocalize case và kiểm không **tích lũy offset**.

**Tiêu chí chính của Lab D là vị trí so với thế giới thật**, không phải vị trí tuyệt đối trong scene Unity có bất biến hay không.

## 12. Ma trận kiểm thử chấp nhận

| ID | Tình huống | Kỳ vọng | Cách kiểm |
| --- | --- | --- | --- |
| X01 | XR Runtime chưa khởi động. | Head = Unknown; interactions bị khóa. | Khởi chạy Scene khi loader chưa ready, xem guard. |
| X02 | Head isValid nhưng isTracked=false. | Head = Lost; không dùng pose cũ. | Simulator/feature test. |
| X03 | Head có Rotation, thiếu Position. | RotationOnly; khóa hành động 6DoF. | Input tracking feature test có hỗ trợ. |
| X04 | Head Full6DoF ổn định 0,5 s. | CanInteract chuyển true một lần. | Log chuyển state có giới hạn. |
| X05 | Head mất pose một frame rồi phục hồi. | Khóa ngay; đợi stable lại. | Toggle simulation, kiểm không thực hiện action cũ. |
| X06 | Chỉ tay phải lost. | Không grab/teleport bằng tay phải; tay trái được xét riêng. | Thử 2 tay theo chính sách. |
| X07 | Recenter được hỗ trợ. | Guard khóa tạm, runtime phát hiện thay đổi; không reset Camera bằng code. | Headset thật; origin-mode và logs. |
| X08 | `TryRecenter` trả false. | Không thông báo thành công; app tiếp tục an toàn. | Mode/runtime không hỗ trợ. |
| X09 | Runtime tự thay tracking origin. | Sự kiện origin updated được xử lý ngay cả không nhấn nút. | Mô phỏng/runtime đổi mode khi có hỗ trợ. |
| X10 | Floor-origin chuyển sang Device-origin. | Không cộng Camera height hai lần. | Kiểm khoảng cách mắt–sàn thật. |
| X11 | Origin đổi, anchor chưa valid. | World-anchored content vẫn khóa/ẩn. | AR/MR test với anchor manager. |
| X12 | Anchor resolve thành công. | Root align một lần, không drift sau nhiều recenter. | So mốc vật lý qua 3 chu kỳ. |
| X13 | Anchor mất lại trong lúc Head vẫn tracked. | Không tương tác vật anchored. | Event tracking state của anchor. |
| X14 | Pause `Time.timeScale=0`. | Guard vẫn đợi recovery bằng unscaled time. | Pause rồi khôi phục head tracking. |
| X15 | Chuyển Scene/disable service. | Không còn listener trackingOriginUpdated mồ côi. | Bật/tắt service lặp, xem số callbacks. |
| X16 | Quay đầu nhanh nhưng tracking vẫn valid. | Không khóa chỉ vì delta pose lớn. | Thiết bị thật, trong vùng an toàn. |
| X17 | Runtime không hỗ trợ trackingState usage. | Guard Unknown, không suy diễn Full6DoF. | Provider capability test. |
| X18 | Thiết bị hồi tracking nhưng UI cảnh báo không hiển thị do compositor. | Có chiến lược an toàn ngoài UI 3D. | Kiểm UX theo runtime/platform. |

### 12.1. Điều kiện PASS quan trọng hơn một ảnh đẹp

- **Không có gameplay action từ pose không đáng tin**, kể cả khi UI bị lag.
- **Không override XR camera pose** để che tracking loss.
- **Không có world-anchored content bị đặt sai vị trí vật lý mà vẫn cho tương tác**.
- **Không có double offset** sau nhiều lần recenter hoặc đổi Floor/Device tracking origin.
- **Không có listener tồn tại sau OnDisable** và không tạo garbage/log spam mỗi frame.
- **Không kết luận sai rằng recenter thành công** khi runtime trả false.
- **Có phương án phục hồi** nếu anchor không bao giờ resolve; cho người dùng hủy/đặt lại content với xác nhận rõ.

## 13. Đo và ghi nhận sự kiện mà không làm XR giật

Trong XR, spike CPU/GPU có thể làm tracking/render latency cảm nhận nghiêm trọng hơn. Không nên `Debug.Log` pose mỗi `Update` hoặc tự chụp toàn bộ screenshot/video mỗi frame. Một telemetry nhỏ nên ghi **chỉ khi state đổi**:

| Trường log | Ví dụ | Vì sao cần |
| --- | --- | --- |
| `event` | `TrackingLost` / `TrackingRecovered` / `OriginUpdated` / `AnchorResolved` | Phân biệt nguyên nhân. |
| `unscaledTime` | 128,32 s | So thời gian khi game pause. |
| `node` | Head, LeftHand, RightHand | Không gộp lỗi tay với đầu. |
| `qualityBefore/After` | FullSixDof → RotationOnly | Xác định loss loại nào. |
| `originMode` | Floor → Device | Debug camera height/offset. |
| `anchorId/validity` | Một ID test đã ẩn, valid/invalid | Kiểm relocalization không rò ID nhạy cảm. |
| `canInteract` | false | Kiểm invariant gating. |
| `contentRoot pose before/after` | world position/yaw | Tìm double compensation hoặc drift. |

Để phân tích hiệu năng, dùng **Unity Profiler CPU Usage/Timeline** và **GPU/Frame Timing** nếu target hỗ trợ. Ghi số lần `XRTrackingGuard.Update` chạy, event chuyển state và số Canvas/UI updates. Khi tracking đổi trạng thái, tránh Instantiate/Destroy liên tục để hiện thông báo; **tái sử dụng UI**.

### 13.1. Hai số đo không được nhầm

1. **Tracking quality**: cờ runtime nói pose có được track không. Không thể suy ra chỉ từ FPS.
2. **Render/frame stability**: CPU/GPU frame time, latency ứng dụng, khung hình rơi. Một app có FPS tốt vẫn có thể bị mất tracking vì môi trường/cảm biến; tracking tốt không bảo đảm app sẽ đạt 72/90/120 FPS của headset.

Khi điều tra nhảy vị trí, ghi **tracking origin mode + event time + provider tracking status + world-root transform** cùng mốc, thay vì chỉ ghi camera position.

## 14. Troubleshooting: xác định đúng tầng lỗi

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm/sửa theo thứ tự |
| --- | --- | --- |
| Camera ở `(0,0,0)` khi không đeo headset. | XR chưa khởi tạo hoặc không có pose hợp lệ. | `isValid`/isTracked/trackingState; đừng coi zero là tracked. |
| Camera cao gấp đôi mong đợi. | `Floor` mode và Camera Y Offset bị áp thêm. | XR Origin tracking origin mode, Camera Offset/cấu hình. |
| Camera luôn quay lại pose do script đặt. | Script khác ghi Camera Transform mỗi Update/LateUpdate. | Bỏ tranh chấp với XR pose driver. |
| Bàn tay ảo đứng yên nhưng vẫn nhặt được đồ. | Tracking lost song interactor vẫn nhận last pose. | Guard check + cancel/suspend interaction đúng XRI version. |
| Head tốt, tay phải mất mà mọi gameplay bị khóa. | Logic gộp head và cả hai hand vào một flag. | Khóa theo từng hành động cần tay tương ứng. |
| Head chỉ rotation nhưng nút teleport vẫn dùng vị trí ảo. | App hiểu `isTracked` là đủ 6DoF. | Kiểm Position flag hoặc disable positional locomotion. |
| Guard không bao giờ ready trên simulator. | Provider không cung cấp `trackingState`. | Probe capabilities, adapter fallback đã validate; không ép ready. |
| Ready bật/tắt mỗi frame. | Không debounce recovery, tracking nhiễu. | Dùng unscaled stable window và policy fail closed. |
| Sau recenter bảng hướng dẫn chui vào mặt. | UI re-anchor sai hướng/khoảng cách hoặc reuse old pose. | Đợi Full6DoF rồi đặt view-relative UI theo forward phẳng. |
| World model nhảy theo đầu. | Parent model dưới Camera/XR tracked controller. | Đặt world-root riêng đúng hierarchy. |
| Model AR lệch bàn dù head tracked. | Anchor mất/trôi/relocalized nhưng chưa resolve. | Kiểm anchor tracking state, world calibration. |
| Mỗi lần recenter model lệch thêm 20 cm. | Cộng offset cũ lặp lại hoặc compensate hai lần. | Recompute current delta từ anchor valid, tránh double origin correction. |
| `TryRecenter` trả false. | Origin mode/runtime không hỗ trợ. | Kiểm mode được hỗ trợ, cho UI fallback rõ. |
| `trackingOriginUpdated` không được bắt. | Subscription quá sớm/muộn, subsystem lifecycle đổi. | Refresh sau XR loader, OnEnable/OnDisable symmetry. |
| Scene load lại có callback origin gấp đôi. | Không unsubscribe hoặc có hai coordinator. | Kiểm singleton/Scene ownership và listeners. |
| Recenter làm teleport ra khỏi guardian. | App tự dịch player rig/locomotion ngoài chủ ý. | Dừng tự dịch camera, kiểm XR Origin/teleport policy. |
| App pause, recovery không bao giờ mở khóa. | Dùng scaled `Time.time`/`WaitForSeconds`. | Dùng `Time.unscaledTime`/realtime cho policy recovery. |
| AR vật bám đúng trong Editor nhưng trôi trên máy. | Simulator không có real-world relocalization/drift. | Test thiết bị thật và spatial anchors đúng provider. |

**Trình tự debug:** **thiết bị & tracking flags → XR Origin/tracking mode → head/hand interaction gate → origin events/recenter → spatial anchor validity → world content hierarchy/offset → profiler**. Không thêm một script “làm mượt camera” trước khi xác định tầng gây lỗi.

## 15. Bài tập tự kiểm tra

Mỗi bài là một tình huống độc lập. Tự trả lời rồi xem phần đối chiếu.

### Bài 1 — Connected nhưng không tracked

`InputDevice.isValid=true`, `isTracked=false` và vị trí cuối vẫn ở `(0,1.6,0)`. Có được dùng pose đó để grab không? Vì sao?

### Bài 2 — Rotation-only

Head báo `InputTrackingState.Rotation` nhưng không có `Position`; app là bài lab 6DoF. Nên bật teleport bằng hand-ray ngay không? Vì sao một app 3DoF khác có thể có chính sách khác?

### Bài 3 — Mất một tay

Head Full6DoF, LeftHand Full6DoF, RightHand Lost. Những loại hành động nào nên bị khóa? Có cần luôn khóa tương tác tay trái?

### Bài 4 — Độ ổn định recovery

`stableRecoverySeconds=0,5 s`. Head mất tracking ở t=10s, báo Full6DoF liên tục từ t=10,2s. Sớm nhất guard có thể mở lại vào thời điểm nào nếu không có origin/anchor invalidation?

### Bài 5 — Recenter trả false

`XRInputSubsystem.TryRecenter()` trả false ở Floor origin. App có thể hiển thị “Đã căn lại” không? Nêu một xử lý UX đúng.

### Bài 6 — Đồng bộ hai hệ tọa độ

Sau recenter, camera local pose thay đổi. Dev cộng một offset cố định vào `XROrigin.transform.position` **mỗi frame** để giữ mô hình dưới mắt. Tại sao nguy hiểm? Nên kiểm gì trước?

### Bài 7 — Căn world root

`ContentReference` hiện ở `(2,0,3)`, resolved anchor hợp lệ ở `(2.2,0,3.1)`, yaw giống nhau. Cần dịch content root bao nhiêu? Nếu dùng lại cùng delta hai lần thì sai bao nhiêu?

### Bài 8 — Pose đầu tốt, anchor sai

Head Full6DoF nhưng ARAnchor của vật trên bàn báo không tracking/relocalizing. Có nên tiếp tục cho người dùng đặt vật phụ thuộc anchor? Cần điều kiện gì trước `ConfirmAnchorAlignment`?

### Bài 9 — Paused time

Game pause `Time.timeScale=0`. Recovery timer dùng `Time.time`. Tại sao guard có thể không mở lại dù tracking phục hồi? Nên dùng loại đồng hồ nào?

### Bài 10 — Kiểm đúng trên thiết bị

Simulator cho phép bật tắt `simulateHeadLossInEditor` và tất cả test PASS. Có thể tuyên bố sản phẩm đã xử lý XR tracking/recenter hoàn toàn không? Nêu ít nhất bốn ca phải thử trên headset/AR device thật.

### Tự đối chiếu

1. **Bài 1:** Không. `isValid` chỉ nói handle còn hợp lệ; `isTracked=false` cho thấy pose không đáng tin. Khóa action và chờ tracking lại, không dùng last-known pose.
2. **Bài 2:** Không với lab 6DoF: thiếu Position. App 3DoF chuyên biệt có thể cho phép UI dạng gaze/rotation-only vì không yêu cầu vị trí thật.
3. **Bài 3:** Khóa grab/ray/teleport phụ thuộc tay phải; các hành động dùng riêng tay trái vẫn có thể chạy nếu head và tay trái đủ tin cậy. Đừng tự gộp hai tay.
4. **Bài 4:** Sớm nhất **t=10,7 s** nếu dữ liệu Full6DoF liên tục trong 0,5 s và guard được cập nhật ở thời điểm đó.
5. **Bài 5:** Không. Hiển thị “Không thể căn lại trên chế độ hiện tại” hoặc hướng dẫn thao tác recenter của hệ điều hành/XR runtime theo platform.
6. **Bài 6:** Có nguy cơ drift/double compensation, xung đột XR pose driver và làm người dùng thấy thế giới nhảy. Kiểm origin mode, hierarchy, camera offset, runtime origin event và policy world/view content.
7. **Bài 7:** Dịch `(+0,2,0,+0,1)` một lần khi yaw giống nhau. Cộng offset hai lần khiến tổng dịch `(+0,4,0,+0,2)` — lệch thêm `(+0,2,0,+0,1)`.
8. **Bài 8:** Không. Chờ anchor provider báo tracking/resolve hợp lệ, xác nhận pose cùng world space rồi align root nếu cần; mới gọi `ConfirmAnchorAlignment`.
9. **Bài 9:** `Time.time` dùng thời gian game scaled nên không tiến bình thường khi paused. Dùng `Time.unscaledTime` hoặc `Time.realtimeSinceStartup` cho recovery state.
10. **Bài 10:** Chưa. Thử mất 6DoF thật, mất một tay, 3DoF degradation, user recenter/return false, đổi Floor/Device origin, anchor relocalization, pause/resume và boundary/system UI; simulator chỉ kiểm policy.

## 16. Checklist bàn giao và tài liệu chính thức

- [ ] XR Origin chỉ có một hệ điều khiển Camera pose từ runtime/Tracked Pose Driver, không có script ghi đè Camera mỗi frame.
- [ ] Đã phân biệt **device valid**, `isTracked` và cờ `trackingState`; 6DoF yêu cầu Position + Rotation theo bài lab.
- [ ] Trạng thái Unknown không được “nâng” lên Full6DoF chỉ vì pose bằng tọa độ không-zero.
- [ ] Head loss khóa gameplay interactions ngay; phục hồi chỉ khi pose tốt liên tục đủ thời gian unscaled.
- [ ] Mất tracking một tay chỉ ảnh hưởng các hành động cần tay tương ứng, không tự khóa mọi XR inputs.
- [ ] Event/hành động gameplay kiểm `CanInteract`/`CanUseLeftHand`/`CanUseRightHand` tại **điểm thực thi**.
- [ ] Không replay button action trước lúc mất tracking, không giữ ghost controller để grab vật.
- [ ] World-locked content nằm ngoài Camera hierarchy; view-relative UI và spatially anchored content có chính sách riêng.
- [ ] Không coi việc Camera/WorldRoot đứng yên trong Unity là bằng chứng còn đúng mốc vật lý.
- [ ] TrackingOriginModeFlags và camera height/offset đã kiểm theo platform: Device, Floor, Unbounded khi có.
- [ ] `TryRecenter` chỉ gọi theo hành động có chủ đích, kiểm bool kết quả; không auto-recenter mỗi lần lost.
- [ ] `trackingOriginUpdated` được subscribe/unsubscribe rõ; xử lý cả origin update không do user request.
- [ ] Sau recenter, guard tạm khóa; với anchored content phải đợi relocalization + align hợp lệ trước mở lại.
- [ ] Không cộng offset cũ lặp qua nhiều recenter, không đặt lại Camera.transform bằng zero.
- [ ] Không dùng last-known anchor pose làm sự thật khi AR trackable đang mất tracking.
- [ ] Có test Editor/simulator **và** headset thật; test trong vùng an toàn, không cưỡng ép hành động nguy hiểm.
- [ ] Có kiểm thử pose head/tay, pause, scene reload và các trạng thái không hỗ trợ trackingState.
- [ ] Có telemetry chỉ khi chuyển trạng thái, ghi time/origin/anchor validity và không spam mỗi frame.
- [ ] Không báo PASS nếu world-anchored content còn sai vị trí vật lý dù GameObject world Transform không đổi.

### Tài liệu Unity để đối chiếu theo phiên bản

- [Unity 6 — XR Origin và tracking space](https://docs.unity.com/en-us/engine/6000.6/manual/xr/configuring-project-for/scene-setup/origin): ánh xạ tracking space và cấu trúc XR Origin/Camera.
- [Unity XR — CommonUsages.isTracked](https://docs.unity3d.com/cn/6000.0/ScriptReference/XR.CommonUsages-isTracked.html): trạng thái thiết bị đang tracking.
- [Unity XR — CommonUsages.trackingState](https://docs.unity3d.com/cn/6000.0/ScriptReference/XR.CommonUsages-trackingState.html): cờ các giá trị đang được track.
- [Unity XR — TrackingOriginModeFlags](https://docs.unity3d.com/ja/current/ScriptReference/XR.TrackingOriginModeFlags.html): Device, Floor, Unbounded và mốc tracking.
- [Unity 6 — XRInputSubsystem.TryRecenter](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/xr/xrinputsubsystem/tryrecenter): yêu cầu recenter và kết quả bool.
- [Unity 6 — XRInputSubsystem.trackingOriginUpdated](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/xr/xrinputsubsystem/trackingoriginupdated): event khi runtime đổi origin.
- [Unity XR — XRInputSubsystem](https://docs.unity3d.com/ja/current/ScriptReference/XR.XRInputSubsystem.html): origin mode, boundary và lifecycle subsystem.
- [Unity XR — XRNodeState](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/xr/xrnodestate): TryGetPosition/Rotation và tình trạng tracking của node.
- [Unity — XR scene setup](https://docs.unity3d.com/cn/2022.3/Manual/xr-scene-setup.html): XR Origin và cấu hình XR Scene.

**Ghi nhớ:** **tracking loss** là vấn đề **độ tin cậy dữ liệu pose**, còn **recenter** là vấn đề **mốc tọa độ**. Một headset có thể khôi phục Head Full6DoF nhưng nội dung AR anchored vẫn sai chỗ; ngược lại, một Scene VR có origin đổi nhưng không cần dịch toàn bộ world content theo camera. Do đó phải quản lý **head/hand tracking, interaction gating, origin event và anchor validity** như những mối quan tâm có liên hệ nhưng không được đánh đồng.

Trong **GAME_UNITY**, quy trình thực hành đáng tin cậy là **thiết lập XR Origin đúng → quan sát isTracked/trackingState → khóa tương tác không an toàn → xử lý origin change/recenter theo runtime → xác minh anchor trước khi căn world content → khôi phục sau một khoảng tracking ổn định → kiểm trên thiết bị thật**. Cách này giúp trải nghiệm XR không tự động gây “nhảy vị trí” do sửa pose sai, đồng thời tránh để nội dung ở vị trí cũ khi hệ không gian đã được định vị lại.
