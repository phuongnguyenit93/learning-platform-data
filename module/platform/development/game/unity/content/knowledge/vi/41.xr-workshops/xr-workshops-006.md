# Kết hợp teleport, snap turn hoặc di chuyển liên tục với tùy chọn giảm khó chịu và kiểm tra phạm vi chơi an toàn trong Unity

Trong một trò chơi thực tế ảo (XR/VR), người chơi có thể muốn **dịch chuyển tức thời (teleport)** để tránh cảm giác chuyển động không khớp với cơ thể, **xoay theo nấc (snap turn)** để giảm chuyển động quay nhân tạo, hoặc chọn **di chuyển liên tục (continuous move)** khi đã quen với VR. Một hệ locomotion chỉ tốt khi các lựa chọn **không xung đột**, người chơi có cách quay về chế độ dễ chịu, vị trí đến **hợp lệ trong thế giới ảo** và phạm vi chơi **được kiểm tra trên thiết bị thật**.

Bài thuộc chương **Thực hành XR** của module **GAME_UNITY**: phát triển trò chơi Unity bằng Scene, GameObject/prefab, C#/MonoBehaviour, tương tác vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta xây một workshop tự chứa với **XR Origin + XR Interaction Toolkit (XRI)**, kết hợp **teleport / continuous move** và **snap / continuous turn**, thêm tùy chọn giảm khó chịu, kiểm tra điểm hạ cánh và vùng chơi trong game, rồi chạy thử với headset. Bài không tuyên bố một cấu hình có thể loại bỏ hoàn toàn say VR và **không thay thế hệ thống boundary/Guardian/chaperone của thiết bị**.

## 1. Mục tiêu và sản phẩm của workshop

Sau bài này, bạn có thể:

1. Giải thích vì sao teleport, di chuyển liên tục, snap turn và xoay mượt tác động khác nhau tới **vection** (cảm giác cơ thể đang chuyển động) và trải nghiệm người chơi.
2. Thiết lập XR Origin, controller actions, ray/teleport interactors và locomotion providers trong XRI theo **phiên bản package hiện có**.
3. Phân tách hai quyết định độc lập: **cách di chuyển vị trí** và **cách xoay hướng nhìn**.
4. Tạo menu tùy chọn dễ tiếp cận: tốc độ đi, góc snap turn, hướng di chuyển, vignette/tunneling và nút quay về chế độ dễ chịu.
5. Dùng C# bật đúng các providers mà không vô tình vô hiệu hóa interactor dành cho UI.
6. Kiểm tra landing spot trong **vùng đi lại ảo**, độ dốc, chướng ngại và khoảng trống dành cho người chơi.
7. Phân biệt **ranh giới vật lý do XR runtime quản lý** và **polygon vùng chơi do level designer đặt**.
8. Viết NUnit và PlayMode tests cho lựa chọn mode/vùng chơi, rồi nghiệm thu trên headset với hiệu năng và checklist an toàn.

### 1.1. Kết quả cần bàn giao

Scene mẫu `XRComfortLab` gồm một khu phòng kích thước mô phỏng **8 m × 8 m**, hai bệ teleport, hành lang đi bộ, bàn tương tác, một chướng ngại ở góc và UI bảng điều khiển. Người chơi có thể thay đổi mode từ một menu luôn mở được mà không cần tháo headset.

| Chức năng | Kết quả kỳ vọng |
| --- | --- |
| Teleport | Con trỏ chỉ được landing surface/anchor đã duyệt; không xuyên vật cản hoặc đặt người chơi vào vùng cấm. |
| Continuous move | Đi liên tục theo input có giới hạn tốc độ và va chạm, dừng khi nhả input. |
| Snap turn | Xoay theo nấc có cooldown/ngưỡng input, không lặp liên tục khi giữ stick. |
| Smooth turn tùy chọn | Có tốc độ góc giới hạn; có thể tắt ngay bằng menu hoặc comfort shortcut. |
| Tùy chọn giảm khó chịu | Teleport/snap là mặc định; có thể bật vignette khi di chuyển nhân tạo và điều chỉnh mức độ. |
| Phạm vi ảo | Không teleport tới điểm sát mép, vị trí không có sàn hoặc chồng lên chướng ngại. |
| Phạm vi thật | Người chơi thiết lập boundary của headset và được nhắc dừng khi mất tracking/đến gần vật cản ngoài đời. |
| Test | Thay mode không bật hai providers xung đột; rules không nhận landing không hợp lệ. |

## 2. Vì sao cần nhiều cách di chuyển?

| Cơ chế | Cách hoạt động | Lợi ích thường gặp | Đánh đổi |
| --- | --- | --- | --- |
| **Teleport** | Chọn vị trí đích rồi di chuyển XR Origin gần như tức thời, có thể kèm fade. | Ít chuyển động hình ảnh liên tục so với đi bằng stick. | Đứt mạch chuyển động, ảnh hưởng nhắm/định hướng, cần xác thực landing. |
| **Continuous move** | Dùng stick/input làm thay đổi vị trí XR Origin theo thời gian. | Tự nhiên với người quen game 3D, thuận cho thế giới liền mạch. | Có thể tăng khó chịu vì hình ảnh chuyển động nhưng cơ thể không gia tốc tương ứng. |
| **Snap turn** | Đổi góc hướng theo nấc, ví dụ 30° hoặc 45° một lần. | Giảm thời gian thấy quay cảnh liên tục. | Có thể làm mất định hướng hoặc giật góc nếu không có cooldown. |
| **Smooth turn** | Xoay liên tục với tốc độ góc. | Điều chỉnh hướng mượt, một số người thích. | Chuyển động quay nhân tạo có thể gây khó chịu cao. |
| **Physical room-scale** | Người chơi thực sự bước/xoay người trong vùng vật lý an toàn. | Cảm giác chuyển động đồng bộ hơn. | Bị giới hạn bởi không gian thật và rủi ro va chạm. |

**Không có lựa chọn dễ chịu giống nhau cho mọi người.** Một số người thích teleport, người khác khó định hướng khi nhảy vị trí. Nên cung cấp tùy chọn rõ ràng, có **đường khôi phục nhanh** về teleport + snap, không áp một mode bắt buộc vì game designer đã quen VR.

### 2.1. Tách dịch chuyển vị trí và quay góc

Hai trục tùy chọn độc lập tạo bốn cấu hình:

| Dịch chuyển vị trí | Quay hướng | Phù hợp khi |
| --- | --- | --- |
| **Teleport** | **Snap** | Mặc định thử nghiệm cho người mới, ưu tiên dễ chịu. |
| Teleport | Smooth | Người dùng muốn chọn vị trí nhanh nhưng thích xoay mượt. |
| Continuous | Snap | Muốn đi bằng stick nhưng giảm chuyển động quay liên tục. |
| Continuous | Smooth | Người dùng đã thích nghi, chấp nhận camera motion nhiều hơn. |

**Mặc định của workshop:** Teleport + Snap 30°; bật Continuous Move hoặc Smooth Turn **theo lựa chọn chủ động** của người chơi. Các con số bên dưới là **dữ kiện demo để kiểm thử**, không phải giới hạn y khoa hoặc tiêu chuẩn áp dụng mọi VR game.

### 2.2. Các yếu tố thường làm tăng khó chịu

- **Gia tốc/giảm tốc đột ngột**, chuyển động ngang hoặc xoay nhanh do camera tự điều khiển.
- Camera rung/bob, chuyển động lắc đầu giả lập, camera bị ép theo cutscene khi đầu người chơi đang xoay.
- Chuyển động không nhất quán giữa XR camera và cơ thể trong game.
- **Frame drops**, reprojection không ổn định, tracking giật và input latency.
- Đột ngột thay đổi tốc độ, độ cao, điểm nhìn hoặc scale thế giới không có tín hiệu rõ ràng.
- UI cố định theo đầu với độ sâu/sự dịch chuyển không phù hợp, che tầm nhìn.

Đừng coi vignette là giải pháp cho FPS thấp hoặc thao tác camera sai. Tối ưu frame time/latency và tracking trước; hiệu ứng giảm khó chịu chỉ là **một lớp bổ sung**.

## 3. Chuẩn bị Unity/XRI/OpenXR đúng phiên bản

Workshop dùng những khái niệm chung của:

- **XR Plugin Management + OpenXR** cho runtime/platform đã chọn.
- **Input System** và các input action maps phù hợp tay cầm/headset.
- **XR Interaction Toolkit** cho XR Origin, controllers/interactors, teleportation và locomotion.
- URP hoặc pipeline đồ họa khác mà headset hỗ trợ; bài không phụ thuộc hiệu ứng HDRP.
- Unity Test Framework để kiểm rule thuần và trạng thái providers.

**Khác biệt quan trọng:** các bản **XRI 2.x** thường trình bày `Locomotion System`, `Teleportation Provider`, `Snap Turn Provider` và `Continuous Move Provider` gắn với `XR Origin`. XRI **3.x** sử dụng kiến trúc mới với `Locomotion Mediator`/`XR Body Transformer` và tên component/provider có thể thay đổi. Dùng menu/component được package trong project cung cấp; **không ghép mã API 2.x với một prefab mẫu 3.x** rồi mặc định biên dịch được.

### 3.1. Hierarchy gợi ý

~~~text
XRComfortLab
├── XR Origin (XR Rig)
│   ├── Camera Offset / Origin tracking objects
│   │   ├── Main Camera (HMD pose)
│   │   ├── Left Controller
│   │   └── Right Controller
│   ├── XR Locomotion System / Mediator (tùy XRI)
│   ├── Teleportation Provider
│   ├── Continuous Move Provider (tắt mặc định)
│   ├── Snap Turn Provider (bật mặc định)
│   └── Continuous Turn Provider (tắt mặc định)
├── Dedicated Teleport Ray Interactor (tách khỏi UI ray)
├── UI Ray / Direct Interactors (luôn khả dụng)
├── LocomotionOptionsMenu (World Space UI)
├── Floor / Teleportation Area hoặc Anchors
├── Obstacles + Colliders
├── VirtualPlayableZone
├── Comfort Vignette Renderer
└── PracticeTargets / Diagnostic Status UI
~~~

Đây là **sơ đồ logic**, vị trí chính xác các GameObject tùy prefab/XRI version. Không tạo hai `XR Origin` active hoặc hai camera XR cùng điều khiển HMD. Nếu dùng **XR Device Simulator** để thử input trong Editor, đừng coi mô phỏng đó là bằng chứng headset thật có tracking, boundary, độ trễ hay hiệu năng tương đương.

### 3.2. Checklist cấu hình ban đầu

1. Xác nhận XR runtime đang bật, OpenXR interaction profile của controller mục tiêu và quyền cần thiết theo nền tảng.
2. Dùng một **XR Origin** và gán tracking origin mode (Floor/Device) phù hợp với app; căn vị trí camera offset theo mẫu XR runtime.
3. Kiểm Input Action Manager/action assets, bindings Move/Turn/Teleport/Select/Activate/UI; tránh hai provider tiêu thụ **cùng một stick** gây chuyển động kép.
4. Thiết lập ray chỉ teleport và **ray riêng cho UI**; mở menu vẫn phải thao tác được khi teleport đã tắt.
5. Dùng Teleportation Area/Anchor hoặc interactable hợp lệ, raycast mask chỉ nhận bề mặt được phép.
6. Kiểm collider/character controller và cách XR Origin được di chuyển qua locomotion provider; **không kéo `Camera.main.transform.position` mỗi frame** để mô phỏng di chuyển.
7. Đặt chế độ dịch chuyển mặc định **Teleport**, chế độ xoay mặc định **Snap**.
8. Đặt các nút **Reset comfort**, **Back to safe spawn**, **Pause** ở menu dễ gọi bằng tay cầm, không cần tương tác khó hoặc quay đầu liên tục.

### 3.3. Vì sao di chuyển XR Origin, không cưỡng ép pose HMD?

XR camera nhận **pose từ headset**. Cố thay `Camera.transform.localPosition/localRotation` để đi hoặc quay bằng stick có thể gây bất nhất với tracking, làm camera nhảy hoặc height offset sai. XRI locomotion provider xử lý thay đổi **XR Origin/rig** theo thiết kế, thường cố gắng xoay quanh vị trí nhìn của người chơi và giữ tracking hợp lệ.

Ngay cả khi teleport đúng điểm marker, **vị trí chân/headset và gốc rig không luôn trùng nhau** vì người chơi có thể đang đứng lệch trong play area. Kiểm landing theo **điểm đứng mong muốn và khoảng trống dành cho người dùng**, không chỉ đặt root transform vào chính raycast hit rồi bỏ qua offset.

## 4. Thiết kế tương tác cho teleport và continuous move

### 4.1. Teleport có các giai đoạn rõ ràng

~~~text
Nhấn/giữ nút teleport
     |
     v
Hiện ray cong / đường ngắm + marker đích
     |
     v
Raycast / Teleportation Area hoặc Anchor
     |
     +--> Invalid: marker đỏ, không cho confirm
     |
     +--> Valid: marker xanh, thể hiện vị trí/hướng đến
                         |
                         v
                   Nhả nút / confirm
                         |
                         v
               (Optional) Fade ngắn có kiểm soát
                         |
                         v
                 Teleportation Provider
                         |
                         v
                   Cập nhật XR Origin
                         |
                         v
                   Khôi phục hình ảnh
~~~

**Không dùng màu là tín hiệu duy nhất:** marker hợp lệ/không hợp lệ nên có thêm hình dạng, biểu tượng hoặc thông báo dễ nhận biết. Tắt xác nhận trên những hit không phải bề mặt dịch chuyển; tránh vừa bấm UI Button vừa vô tình teleport vì hai ray dùng chung action.

### 4.2. Kiểm landing trước khi queue teleport

Những câu hỏi cần trả lời ở **đúng thế giới ảo**:

| Kiểm tra | Ví dụ quy tắc thực hành |
| --- | --- |
| **Bề mặt** | Hit thuộc layer có thể teleport, không phải mặt nước/trang trí hoặc UI. |
| **Độ dốc** | `Vector3.Angle(hit.normal, Vector3.up) ≤ 25°` cho sàn demo. |
| **Đủ khoảng trống** | Capsule/collider tại điểm đến không giao tường, hộp hoặc vật cản. |
| **Khoảng mép** | Landing cách biên vùng đi lại ảo ít nhất **0,35 m** trong demo. |
| **Sàn liên tục** | Điểm không nằm sát mép hố/cầu thang hoặc trên collider di chuyển không được hỗ trợ. |
| **Định hướng** | Xoay hướng theo anchor hoặc giữ hướng người dùng chọn; không xoay bất ngờ. |
| **Có thể chơi tiếp** | Không đặt player vào vị trí khóa cửa, kẹt AI hoặc trigger không thể thoát. |

`NavMesh.SamplePosition` có thể hữu ích khi game đã có NavMesh, nhưng **NavMesh đi được với AI không chứng minh đứng đó an toàn cho headset**. Cần riêng logic slope/clearance/collider và kiểm thử thật. Quy tắc 25°/0,35 m là **giả định thiết kế**, tùy avatar, loại level và trải nghiệm; không phải chuẩn an toàn vật lý cho người dùng.

### 4.3. Continuous move nên có giới hạn

Mẫu cấu hình thử:

- Tốc độ ban đầu **1,0 m/s**, cho phép chọn preset thấp hơn và chỉnh theo preference.
- Không tự động sprint; nếu có sprint, là tùy chọn rõ ràng với chỉ dẫn.
- Chọn **hướng dựa trên HMD hoặc controller** ở menu, không thay đổi bất ngờ giữa trận.
- Có collision handling; character controller/capsule phải tương thích với vị trí đầu và tracking.
- Thả stick phải dừng chuyển động nhân tạo; không giữ quán tính kéo dài nếu thiết kế chưa kiểm thử comfort.
- Không thêm camera bob/fake head sway theo chuyển động controller.

### 4.4. Snap turn và smooth turn

**Snap turn:** góc 30° hoặc 45° một lần, có ngưỡng input + thời gian cooldown/chờ stick trở lại neutral để không xoay nhiều lần trong một lần gạt. Một số provider XRI đã có logic debounce; không tự thêm hệ đọc input song song khiến quay hai lần.

**Smooth turn:** bắt đầu với preset tốc độ thấp (ví dụ **45°/giây**), cho phép điều chỉnh và tắt nhanh. Đừng bật snap và smooth turn **cùng lúc trên một binding**. Nếu hỗ trợ quay vật lý bằng cơ thể, vẫn giữ logic locomotion không cưỡng ép camera pose.

## 5. Các tùy chọn giảm khó chịu và khả năng tiếp cận

| Tùy chọn | Mặc định workshop | Lý do và điều cần thử |
| --- | --- | --- |
| Travel Mode | **Teleport** | Giảm chuyển động hình ảnh liên tục; cho đổi về mọi lúc. |
| Turn Mode | **Snap** | Ít visual rotation kéo dài hơn smooth turn. |
| Snap Angle | **30°**, tùy chọn 45° | Người chơi có sở thích khác nhau; tránh nấc quá nhanh liên tiếp. |
| Continuous speed | **1,0 m/s** | Bắt đầu vừa phải, user có thể giảm. |
| Smooth turn speed | **45°/s** | Tốc độ thấp để thử, không ép người chơi dùng. |
| Movement direction | HMD-forward hoặc controller-forward | Giúp người chơi điều khiển theo thói quen; cần ghi rõ trong UI. |
| **Comfort vignette / tunneling** | Bật khi artificial motion, intensity điều chỉnh | Thu hẹp ngoại vi khi move/turn; có thể làm khó chịu hoặc che thông tin với người khác. |
| Teleport fade | Chuyển sáng/tối ngắn, có tùy chọn | Giảm cảm giác nhảy cảnh đột ngột nhưng tránh flash/chớp. |
| Camera shake/head bob | **Off** mặc định trong VR | Tránh ép camera chuyển động không do tracking. |
| Menu/quick reset | Luôn truy cập được | Người chơi phải thoát mode khó chịu mà không phải thao tác phức tạp. |

**Vignette không phải thuốc chữa say VR.** Giảm trường nhìn ngoại vi có thể hữu ích với một số người, nhưng cũng có thể gây khó chịu, che cảnh báo và làm người có nhu cầu tiếp cận cụ thể khó dùng. Cung cấp nút **On/Off** và độ mạnh; đừng che UI thiết yếu hoặc cảnh báo an toàn. Với XR, shader overlay/vignette phải **render đúng cho cả hai mắt** (single-pass/multi-view hay multi-pass), không tạo stereo mismatch.

### 5.1. Nguyên tắc giao diện menu comfort

- Có bảng **World Space UI** trong tầm với/nhìn, kích thước chữ và nút đủ lớn để thao tác ổn bằng controller.
- Cung cấp preset dễ hiểu: **Comfortable**, **Balanced**, **Free Movement**; đồng thời cho điều chỉnh riêng translation/turn.
- Ghi mô tả “Teleport / Đi bằng stick”, “Xoay 30° mỗi nấc / Xoay mượt” thay vì chỉ tên kỹ thuật.
- Mọi tùy chọn có thể thay ở **điểm an toàn**; không đổi provider giữa lúc đang queue teleport hoặc trong fade chưa hoàn tất.
- Có **Back to Comfortable** và **Recenter** theo API/UX được runtime hỗ trợ; recenter không thay đổi boundary vật lý.
- Lưu preference dạng cài đặt, không gắn nhãn người chơi “không chịu được VR” hoặc ép cung cấp thông tin y tế.

### 5.2. Giảm chuyển động camera và đảm bảo frame pacing

Không dùng camera animation hoặc forced head rotation để bù cho locomotion. Đảm bảo **refresh/timing/latency** đúng với headset, giảm hiện tượng dropped frames, kiểm physics spikes và shader overdraw của vignette/ray. Tối ưu performance trên **Player build XR**; không suy luận từ Editor Game View hoặc chỉ một ảnh chụp.

## 6. C#: chọn provider theo mode, không làm hỏng UI interactor

Ví dụ sau là **adapter cấu hình**: chỉ bật/tắt những `Behaviour` được kéo vào Inspector, không gọi trực tiếp API `LocomotionSystem` hay `LocomotionMediator` có thể khác theo phiên bản XRI. Các provider **vẫn phải là component XRI đã cấu hình hợp lệ** với XR Origin, input actions và Locomotion System/Mediator tương ứng.

Tạo `XrComfortModeSelector.cs` trong runtime assembly:

~~~csharp
using UnityEngine;

public sealed class XrComfortModeSelector : MonoBehaviour
{
    public enum TravelMode { Teleport = 0, Continuous = 1 }
    public enum TurnMode { Snap = 0, Smooth = 1 }

    [Header("Only locomotion components, not UI interactors")]
    [SerializeField] private Behaviour teleportProvider;
    [SerializeField] private Behaviour dedicatedTeleportRay;
    [SerializeField] private Behaviour continuousMoveProvider;
    [SerializeField] private Behaviour snapTurnProvider;
    [SerializeField] private Behaviour smoothTurnProvider;

    private const string TravelKey = "xr_demo_travel_mode";
    private const string TurnKey = "xr_demo_turn_mode";
    private bool ready;
    private TravelMode travelMode = TravelMode.Teleport;
    private TurnMode turnMode = TurnMode.Snap;

    public TravelMode CurrentTravelMode => travelMode;
    public TurnMode CurrentTurnMode => turnMode;
    public bool IsConfigured => ready;

    private void Awake()
    {
        ready =
            teleportProvider != null &&
            dedicatedTeleportRay != null &&
            continuousMoveProvider != null &&
            snapTurnProvider != null &&
            smoothTurnProvider != null;

        if (!ready)
        {
            // Không để một provider vô tình hoạt động do thiếu ref.
            DisableLocomotionBindings();
            Debug.LogError(
                "Thiếu locomotion provider/ray trong Inspector.", this);
            return;
        }

        int savedTravel = PlayerPrefs.GetInt(TravelKey, 0);
        int savedTurn = PlayerPrefs.GetInt(TurnKey, 0);
        travelMode = savedTravel == 1
            ? TravelMode.Continuous : TravelMode.Teleport;
        turnMode = savedTurn == 1
            ? TurnMode.Smooth : TurnMode.Snap;

        ApplyModes();
    }

    public void SetTravelMode(int selected)
    {
        if (!ready || (selected != 0 && selected != 1))
            return;

        travelMode = (TravelMode)selected;
        ApplyModes();
    }

    public void SetTurnMode(int selected)
    {
        if (!ready || (selected != 0 && selected != 1))
            return;

        turnMode = (TurnMode)selected;
        ApplyModes();
    }

    public void RestoreComfortable()
    {
        if (!ready)
            return;

        travelMode = TravelMode.Teleport;
        turnMode = TurnMode.Snap;
        ApplyModes();
        // Một lần reset khẩn cần còn hiệu lực khi khởi động lại.
        SavePreferencesWhenMenuCloses();
    }

    public void SavePreferencesWhenMenuCloses()
    {
        if (!ready)
            return;

        PlayerPrefs.SetInt(TravelKey, (int)travelMode);
        PlayerPrefs.SetInt(TurnKey, (int)turnMode);
        PlayerPrefs.Save();
    }

    public bool HasExpectedBindings()
    {
        return ready &&
            teleportProvider.enabled ==
                (travelMode == TravelMode.Teleport) &&
            dedicatedTeleportRay.enabled ==
                (travelMode == TravelMode.Teleport) &&
            continuousMoveProvider.enabled ==
                (travelMode == TravelMode.Continuous) &&
            snapTurnProvider.enabled ==
                (turnMode == TurnMode.Snap) &&
            smoothTurnProvider.enabled ==
                (turnMode == TurnMode.Smooth);
    }

    private void ApplyModes()
    {
        // Chỉ gọi khi đang đứng yên và không có teleport pending.
        DisableLocomotionBindings();

        if (travelMode == TravelMode.Teleport)
        {
            teleportProvider.enabled = true;
            dedicatedTeleportRay.enabled = true;
        }
        else
        {
            continuousMoveProvider.enabled = true;
        }

        if (turnMode == TurnMode.Snap)
            snapTurnProvider.enabled = true;
        else
            smoothTurnProvider.enabled = true;
    }

    private void DisableLocomotionBindings()
    {
        if (dedicatedTeleportRay != null)
            dedicatedTeleportRay.enabled = false;
        if (teleportProvider != null)
            teleportProvider.enabled = false;
        if (continuousMoveProvider != null)
            continuousMoveProvider.enabled = false;
        if (snapTurnProvider != null)
            snapTurnProvider.enabled = false;
        if (smoothTurnProvider != null)
            smoothTurnProvider.enabled = false;
    }
}
~~~

### 6.1. Cấu hình và gọi từ menu

1. Tạo 5 component XRI/provider/ray tương ứng theo **phiên bản package thật**. `Dedicated Teleport Ray` phải chỉ phục vụ teleport; **không** kéo interactor dùng cho UI vào trường này.
2. Gắn script lên GameObject quản lý mode, kéo đủ 5 reference trong Inspector.
3. Trên `Dropdown`/segmented menu cho travel, gọi `SetTravelMode(0)` = Teleport hoặc `SetTravelMode(1)` = Continuous.
4. Menu turn gọi `SetTurnMode(0)` = Snap hoặc `SetTurnMode(1)` = Smooth.
5. Nút **Comfort Reset** gọi `RestoreComfortable()`, còn khi đóng Settings gọi `SavePreferencesWhenMenuCloses()`.
6. Giữ **UI Ray Interactor và menu action riêng** để có thể mở menu khi người dùng đã tắt Teleport Ray.

**Không chuyển mode giữa lúc đang teleport/fade hoặc khi interaction grant đang active.** Ví dụ chỉ có comment, không tự biết khi nào XRI có locomotion pending: trong sản phẩm, menu/mediator cần đợi locomotion kết thúc hoặc khóa switch cho đến khi provider trả về trạng thái idle. Tắt provider tức thì giữa một request có thể làm kết quả bất nhất. Phần quản lý phiên giao dịch locomotion là API-specific và phải triển khai theo XRI version.

`RestoreComfortable()` **lưu lại preset dễ chịu ngay** để một lần khởi động sau không tự quay về mode gây khó chịu vừa được người chơi chủ động thoát. Các thay đổi mode thông thường chỉ lưu khi đóng menu, tránh gọi `PlayerPrefs.Save` liên tục lúc kéo thanh điều khiển.

### 6.2. Code này làm gì, không làm gì?

| Có làm | Không tự làm |
| --- | --- |
| Giữ **một** travel provider và **một** turn provider active. | Tạo đúng Input Actions/locomotion mediator/teleport area. |
| Tách teleport ray khỏi UI ray. | Ngăn một binding khác ở script ngoài gây di chuyển kép. |
| Cho reset về Teleport + Snap. | Tự phân loại mức say VR của người dùng. |
| Lưu hai preference không nhạy cảm. | Lưu speed/vignette/snap angle hoặc hiệu chỉnh IPD. |
| Khi thiếu reference, tắt các binding đã biết. | Thay thế hệ runtime boundary của headset. |

Các giá trị trong `PlayerPrefs` là tùy chọn trải nghiệm, **không phải** dữ liệu bảo mật và không nên dùng để lưu thông tin y tế hoặc đảm bảo an toàn. Việc tắt component qua `enabled` cũng phụ thuộc luồng xử lý XRI version: nghiệm thu trực tiếp với controller để chắc chắn provider dừng/hoạt động như ý.

### 6.3. Tốc độ, góc snap và vignette nên có cấu hình riêng

Đặt speed/turn angle bằng **Inspector của provider XRI** hoặc adapter tương ứng phiên bản đang dùng. Ví dụ UI có ba tốc độ Continuous `0,6 / 1,0 / 1,4 m/s` và hai góc Snap `30° / 45°`. Không dùng reflection để đoán tên property khác nhau giữa XRI 2.x và 3.x; hãy tạo adapter có type references đúng version nếu cần chỉnh runtime.

Đối với **vignette**, shader/renderer nên nhận intensity từ trạng thái locomotion và input, nhưng **không thay đổi pose HMD**. Một hàm tính target intensity dạng thuần logic có thể kiểm:

~~~csharp
using UnityEngine;

public static class ComfortVignettePolicy
{
    public static float TargetOpacity(
        bool continuousMoveEnabled,
        bool smoothTurnEnabled,
        float normalizedMoveAmount,
        float normalizedTurnAmount,
        float userMaxOpacity)
    {
        float move = continuousMoveEnabled
            ? Mathf.Clamp01(Mathf.Abs(normalizedMoveAmount))
            : 0f;

        float turn = smoothTurnEnabled
            ? Mathf.Clamp01(Mathf.Abs(normalizedTurnAmount))
            : 0f;

        return Mathf.Max(move, turn) *
            Mathf.Clamp(userMaxOpacity, 0f, 0.75f);
    }
}
~~~

Đây **chỉ là chính sách opacity** dựa trên input chuyển động nhân tạo, **không phải renderer vignette hoàn chỉnh**. Với headset thật, triển khai trong một hiệu ứng XR tương thích stereo/URP (hoặc công cụ comfort vignette của package), làm mượt opacity khi tăng/giảm bằng `Mathf.MoveTowards`/smoothing có kiểm soát và cho tắt hẳn trong Settings. **Không** bật vignette khi người chơi quay đầu bằng chuyển động vật lý; không chặn cảnh báo boundary hoặc che menu.

## 7. Hai loại ranh giới: vùng đi lại trong game và vùng chơi ngoài đời

Đây là điểm dễ bị đánh đồng nhất của workshop:

| Loại ranh giới | Ai quản lý | Mục đích và giới hạn |
| --- | --- | --- |
| **Virtual playable zone** | Game designer/Unity Scene | Không teleport vào hố, qua tường, sát mép level hoặc điểm làm avatar kẹt. |
| **Tracking/play-space boundary** | Hệ điều hành XR/headset (Guardian/chaperone/boundary) | Cảnh báo người dùng khi gần giới hạn vật lý đã thiết lập; khả năng/API khác theo runtime. |
| **Avatar collision** | Unity Physics/CharacterController/XRI body handling | Không xuyên geometry ảo; không phát hiện bàn ghế ngoài đời nếu không có dữ liệu cảm biến được phép. |
| **Safety behavior** | Người chơi và thiết kế app | Dọn vùng chơi, mang dây đeo, nghỉ khi khó chịu; không bảo đảm bởi một script check polygon. |

**Một polygon vẽ trong Scene không biết kích thước phòng người chơi.** Không dùng `Vector3.Distance` từ XR Origin đến tường ảo để tuyên bố người dùng cách tường thật 0,5 m. Ngược lại, headset boundary có thể được runtime giữ kín, không cấp toàn bộ tọa độ cho app hoặc thay đổi khi recenter/guardian bị tắt; **không tự bịa dữ liệu ranh giới khi API trả unavailable**.

### 7.1. Khi cần đọc boundary từ XR runtime

Một số XR subsystems/SDK cung cấp khả năng truy vấn boundary, ví dụ cơ chế tương ứng `XRInputSubsystem.TryGetBoundaryPoints` ở những runtime hỗ trợ. **Sự hỗ trợ không đồng nhất** giữa OpenXR runtime, Unity/XR package và thiết bị; kết quả có thể trống hoặc theo **tracking-space coordinate system**, không phải world coordinates.

Khi sử dụng API thật, cần:

1. Kiểm runtime có cung cấp boundary đáng tin **và người dùng đã thiết lập đúng** hay chưa.
2. Hiểu **tracking origin mode** và chuyển tọa độ boundary sang world space qua đúng transform của XR Origin/tracking origin. Không cộng trừ trực tiếp tọa độ của hai space khác nhau.
3. Xử lý boundary thay đổi sau **recenter**, đổi sang chế độ seated/standing, tracking loss hoặc chuyển sang headset khác.
4. Tránh hiển thị bản đồ chính xác của không gian thật nếu không cần thiết; không upload dữ liệu boundary/tracking ra dịch vụ ngoài khi không có nhu cầu và quyền phù hợp.
5. Nếu không có dữ liệu, giữ hướng dẫn an toàn và **phụ thuộc boundary hệ thống**, không tự thay bằng một hộp mặc định rồi cho rằng phòng thực an toàn.

**Không có kiểm tra Unity nào bảo đảm ngăn va chạm với người, vật nuôi hoặc đồ vật ngoài đời.** Trước khi thử trên headset, cần kiểm người dùng đã dọn chỗ đứng/đi, chọn chế độ phù hợp (seated/standing), không đứng sát cạnh bàn, cầu thang, cửa kính và các chướng ngại.

## 8. C#: kiểm điểm teleport thuộc vùng đi lại ảo

Vùng game mẫu được khai báo bằng **polygon đơn giản, không tự giao cắt**, các điểm theo thứ tự dọc mép khu vực trên mặt phẳng XZ **trong cùng hệ tọa độ world**. Quy tắc này không kiểm được boundary thật, không kiểm chiều cao/sàn/collider và không thay validation do XRI Teleportation Area/Anchor thực hiện.

Tạo file `VirtualLandingRules.cs` trong runtime assembly:

~~~csharp
using System.Collections.Generic;
using UnityEngine;

public static class VirtualLandingRules
{
    public static bool InsideWithClearance(
        Vector3 worldPoint,
        IReadOnlyList<Vector3> worldPolygon,
        float edgeMarginMeters)
    {
        if (worldPolygon == null || worldPolygon.Count < 3 ||
            float.IsNaN(edgeMarginMeters) ||
            float.IsInfinity(edgeMarginMeters) ||
            edgeMarginMeters < 0f)
        {
            return false;
        }

        // Ray casting trên mặt phẳng XZ.
        bool inside = false;
        int n = worldPolygon.Count;

        for (int i = 0, j = n - 1; i < n; j = i++)
        {
            Vector3 a = worldPolygon[j];
            Vector3 b = worldPolygon[i];

            bool crossesZ =
                (a.z > worldPoint.z) != (b.z > worldPoint.z);

            if (crossesZ)
            {
                float intersectX =
                    a.x + (worldPoint.z - a.z) *
                    (b.x - a.x) / (b.z - a.z);

                if (worldPoint.x < intersectX)
                    inside = !inside;
            }
        }

        if (!inside)
            return false;

        // Không cho hạ cánh sát cạnh vùng chơi ảo.
        Vector2 p = new Vector2(worldPoint.x, worldPoint.z);

        for (int i = 0; i < n; i++)
        {
            Vector3 start = worldPolygon[i];
            Vector3 end = worldPolygon[(i + 1) % n];
            Vector2 a = new Vector2(start.x, start.z);
            Vector2 b = new Vector2(end.x, end.z);
            Vector2 ab = b - a;
            float denominator = ab.sqrMagnitude;

            float t = denominator > 0.000001f
                ? Mathf.Clamp01(Vector2.Dot(p - a, ab) / denominator)
                : 0f;

            Vector2 nearest = a + t * ab;
            if (Vector2.Distance(p, nearest) < edgeMarginMeters)
                return false;
        }

        return true;
    }
}
~~~

### 8.1. Đưa polygon từ Scene vào rule

Gắn `VirtualPlayableZone.cs` lên GameObject trong Scene. Đặt bốn child `Corner_A`...`Corner_D` theo chiều kim đồng hồ hoặc ngược chiều kim đồng hồ quanh vùng không lõm (ví dụ phòng hình chữ nhật) và kéo vào `corners` theo **thứ tự đi quanh chu vi**, không sắp theo chữ cái nếu đó không phải thứ tự hình học.

~~~csharp
using UnityEngine;

public sealed class VirtualPlayableZone : MonoBehaviour
{
    [SerializeField] private Transform[] corners;
    [SerializeField, Min(0f)]
    private float edgeMarginMeters = 0.35f;

    private Vector3[] cachedWorldVertices;

    private void Awake()
    {
        Rebuild();
    }

    public void Rebuild()
    {
        if (corners == null || corners.Length < 3)
        {
            cachedWorldVertices = null;
            return;
        }

        cachedWorldVertices = new Vector3[corners.Length];
        for (int i = 0; i < corners.Length; i++)
        {
            if (corners[i] == null)
            {
                cachedWorldVertices = null;
                return;
            }

            cachedWorldVertices[i] = corners[i].position;
        }
    }

    public bool AllowsWorldLanding(Vector3 worldPoint)
    {
        return VirtualLandingRules.InsideWithClearance(
            worldPoint, cachedWorldVertices, edgeMarginMeters);
    }
}
~~~

**Tại sao cache?** Teleport ray có thể kiểm tra target nhiều lần mỗi giây ở refresh rate cao. Không tạo lại `List/Vector3[]` từ các Transform trong mỗi `Update` nếu zone tĩnh. Nếu designer **di chuyển/biến dạng vùng** trong runtime, gọi `Rebuild()` ở đúng thời điểm; không âm thầm dùng polygon cũ.

### 8.2. Quy trình kết nối với XRI teleport

Ở event/hook kiểm target teleport **của phiên bản XRI đang dùng**, tổng hợp:

~~~text
Ray hit đúng Teleportation Area/Anchor + layer?
        |
        v
Hit point có sàn và normal phù hợp?
        |
        v
IsLandingAllowed(worldPoint, virtualPolygon, margin)?
        |
        v
Capsule không overlap vật cản khi đứng tại điểm đến?
        |
        v
Tính đúng offset HMD/XR Origin và hướng sẽ dùng sau teleport?
        |
        v
Cho phép request Teleportation Provider
hoặc hiển thị marker INVALID và chặn confirm
~~~

Các method tên `AllowsWorldLanding` là **rule của game**, không phải API tích hợp sẵn của XRI. Để chặn teleport thật, cần nối vào cơ chế **filter/custom interactable/provider** đúng phiên bản XRI hoặc chỉ bật interactable cho những anchor đã validate. **Chỉ hiện marker đỏ mà vẫn cho provider xử lý Select/Teleport** là lỗi; test trên headset phải xác nhận người chơi thật sự **không thể hạ cánh** vào đích bị loại.

### 8.3. Những gì polygon không thể biết

- Nó chiếu xuống XZ nên **không kiểm độ cao**: điểm ở tầng trên/tầng dưới có thể có cùng XZ. Cần floor hit, slope và logic level riêng.
- Nó không kiểm Collider/Physics: một chướng ngại nằm **bên trong polygon** vẫn có thể gây kẹt.
- Nó không biết **vị trí thực của HMD trong play space**; điểm XR Origin và điểm đầu người chơi sau teleport có offset phải tính đúng.
- Nó không xử lý polygon tự cắt, đảo trật tự đỉnh hoặc lỗ bên trong khu vực; trường hợp phức tạp cần geometry/navigation representation phù hợp.
- Nó không có thông tin Guardian/chaperone; **không dùng output này như kết luận an toàn vật lý**.

## 9. Kiểm thử EditMode: vùng chơi ảo và tùy chọn giảm khó chịu

Tạo `VirtualLandingRulesTests.cs` trong **EditMode Test Assembly** có tham chiếu tới runtime assembly. Ta dùng hình vuông 4 × 4 m trên XZ, mọi tọa độ dưới đây là **world-space của Scene mô phỏng** chứ không phải phòng thật.

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class VirtualLandingRulesTests
{
    private static readonly Vector3[] Square =
    {
        new Vector3(0f, 0f, 0f),
        new Vector3(4f, 0f, 0f),
        new Vector3(4f, 0f, 4f),
        new Vector3(0f, 0f, 4f)
    };

    [Test]
    public void CenterWithMargin_IsAccepted()
    {
        Assert.IsTrue(VirtualLandingRules.InsideWithClearance(
            new Vector3(2f, 0f, 2f), Square, 0.35f));
    }

    [Test]
    public void NearBorder_IsRejected()
    {
        Assert.IsFalse(VirtualLandingRules.InsideWithClearance(
            new Vector3(0.2f, 0f, 2f), Square, 0.35f));
    }

    [Test]
    public void OutsidePolygon_IsRejected()
    {
        Assert.IsFalse(VirtualLandingRules.InsideWithClearance(
            new Vector3(5f, 0f, 2f), Square, 0.35f));
    }

    [Test]
    public void InvalidPolygon_IsRejected()
    {
        Vector3[] segment = { Square[0], Square[1] };

        Assert.IsFalse(VirtualLandingRules.InsideWithClearance(
            new Vector3(2f, 0f, 2f), segment, 0.35f));
    }

    [Test]
    public void NegativeMargin_IsRejected()
    {
        Assert.IsFalse(VirtualLandingRules.InsideWithClearance(
            new Vector3(2f, 0f, 2f), Square, -0.1f));
    }
}
~~~

Tạo `ComfortVignettePolicyTests.cs` trong cùng EditMode Test Assembly để kiểm logic opacity:

~~~csharp
using NUnit.Framework;

public sealed class ComfortVignettePolicyTests
{
    [Test]
    public void ArtificialMove_RequestsVignette()
    {
        float value = ComfortVignettePolicy.TargetOpacity(
            continuousMoveEnabled: true,
            smoothTurnEnabled: false,
            normalizedMoveAmount: 0.5f,
            normalizedTurnAmount: 0f,
            userMaxOpacity: 0.6f);

        Assert.That(value, Is.EqualTo(0.3f).Within(0.0001f));
    }

    [Test]
    public void TeleportAndSnap_DontRequestMotionVignette()
    {
        float value = ComfortVignettePolicy.TargetOpacity(
            false, false, 1f, 1f, 0.6f);
        Assert.AreEqual(0f, value);
    }

    [Test]
    public void UserOpacity_IsCappedByDemoPolicy()
    {
        float value = ComfortVignettePolicy.TargetOpacity(
            true, true, 1f, 1f, 2f);
        Assert.AreEqual(0.75f, value);
    }
}
~~~

**Kết quả PASS chỉ chứng minh luật số học**, không chứng minh người dùng thấy thoải mái, headset hiển thị đúng cả hai mắt hoặc đã chặn được teleport trong XRI. Các bài thử về collider, slope, UI input và liên kết provider phải được chạy ở PlayMode/Player.

### 9.1. PlayMode kiểm chế độ provider

Tạo `XrComfortLabPlayModeTests.cs` trong **PlayMode Test Assembly** và đưa `XRComfortLab` vào Scenes in Build/Build Profiles dùng cho test.

~~~csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class XrComfortLabPlayModeTests
{
    [UnityTest]
    public IEnumerator Modes_OnlyEnableExpectedProviders()
    {
        AsyncOperation loading = SceneManager.LoadSceneAsync(
            "XRComfortLab", LoadSceneMode.Single);
        Assert.IsNotNull(loading);

        while (!loading.isDone)
            yield return null;

        yield return null; // Để Awake/Start hoàn tất.

        XrComfortModeSelector selector =
            Object.FindObjectOfType<XrComfortModeSelector>();
        Assert.IsNotNull(selector);
        Assert.IsTrue(selector.IsConfigured);

        selector.RestoreComfortable();
        Assert.AreEqual(
            XrComfortModeSelector.TravelMode.Teleport,
            selector.CurrentTravelMode);
        Assert.AreEqual(
            XrComfortModeSelector.TurnMode.Snap,
            selector.CurrentTurnMode);
        Assert.IsTrue(selector.HasExpectedBindings());

        selector.SetTravelMode(1);
        selector.SetTurnMode(1);
        Assert.AreEqual(
            XrComfortModeSelector.TravelMode.Continuous,
            selector.CurrentTravelMode);
        Assert.AreEqual(
            XrComfortModeSelector.TurnMode.Smooth,
            selector.CurrentTurnMode);
        Assert.IsTrue(selector.HasExpectedBindings());

        selector.RestoreComfortable();
        Assert.IsTrue(selector.HasExpectedBindings());
    }
}
~~~

Test này **không cần giả lập một cú teleport thật**: nó kiểm mapping mode → trạng thái `Behaviour.enabled`, nhưng không chứng minh Input Actions, ray selection hay provider đã hoàn tất locomotion đúng. Nếu XRI runtime không sẵn trong Editor, dùng fixture mô phỏng bindings cho phần kiểm logic, sau đó test lại trên **Player/headset thật**. Nếu project dùng API tìm component mới, thay `FindObjectOfType` bằng `FindFirstObjectByType` phù hợp Unity version.

### 9.2. Những PlayMode cases cần thiết ngoài unit test

| Ca | Dữ kiện | Kết quả mong đợi |
| --- | --- | --- |
| Ray vào sàn | Hit bề mặt có Teleportation Area được phép. | Marker hợp lệ, queue teleport thành công. |
| Ray vào tường | Hit collider không thuộc layer teleport. | Marker không hợp lệ, **không** di chuyển rig. |
| Điểm sát mép ảo | Tọa độ chỉ cách mép 0,2 m, yêu cầu margin 0,35 m. | Từ chối landing. |
| Điểm có vật cản | Tọa độ trong polygon nhưng capsule chồng hộp. | Từ chối landing dù phép kiểm polygon PASS. |
| Đổi mode | Đang đứng yên, không có teleport pending. | Một travel provider, một turn provider; UI vẫn tương tác. |
| Snap turn | Giữ stick quá lâu rồi thả và gạt lại. | Không xoay liên tục ngoài chính sách cooldown/neutral. |
| Continuous move | Gạt rồi nhả stick. | Di chuyển có va chạm; nhả thì dừng chuyển động nhân tạo. |
| Recenter/tracking change | Runtime reset origin hợp lệ. | Tọa độ, UI, offset/head height không bị nhân đôi. |
| Reset comfort | Đang ở Continuous + Smooth. | Quay về Teleport + Snap và có thể dùng ngay. |

**Nếu test chỉ assert biến `selectedMode` mà không xác nhận XR Origin thực sự thay đổi**, đó là unit/controller test, chưa phải nghiệm thu locomotion đầy đủ. Khi tích hợp XRI, cần quan sát cả **đầu/head position, XR Origin position, va chạm và điểm đến**.

## 10. Thử an toàn trên headset và các mức chất lượng

### 10.1. Trước khi đeo headset

- Dọn không gian thật, loại bỏ dây điện/vật dễ vấp, khoảng cách với người khác và đồ đạc; dùng **dây đeo tay cầm** khi phù hợp.
- Thiết lập và **kiểm tra boundary theo hướng dẫn của headset/runtime**. Không bỏ qua màn cảnh báo hệ thống chỉ để hoàn thành bài.
- Chọn **seated/standing** phù hợp khả năng người thử; bố trí ghế/điểm tựa khi thử ở trạng thái ngồi.
- Người chưa quen XR bắt đầu bằng **Teleport + Snap**, tốc độ di chuyển nhân tạo bằng 0.
- Chỉ chuyển mode khi cảm thấy ổn; nếu khó chịu, mất định hướng hoặc thấy chóng mặt thì **dừng ngay, tháo headset và nghỉ**. Không tiếp tục để cố đạt bài thử.
- Tránh cố tình đi sát boundary hoặc đặt chướng ngại thật vào vùng chơi để thử va chạm; thử tình huống nguy hiểm qua **simulation** và cơ chế cảnh báo chuẩn của runtime.

### 10.2. Ma trận thử trên Player/headset

| Môi trường | Mode cần thử | Các điểm nghiệm thu |
| --- | --- | --- |
| Standalone headset A (thiết bị tối thiểu) | Teleport + Snap; Continuous + Snap nếu tester chọn | Frame pacing, boundary hệ thống, ray hạ cánh, UI, tracking. |
| Standalone headset B (thiết bị đại diện) | Cả bốn cấu hình nếu an toàn | Vignette stereo, snap/smooth turn speed, camera origin và performance. |
| PCVR/OpenXR headset | Teleport + Snap và Continuous + Smooth tùy chọn | Controller binding, runtime tracking, renderer/Graphics API của PC. |
| Chế độ seated | Teleport + Snap mặc định | Không yêu cầu phải đứng, điểm nhìn/chạm UI hợp lý, recenter không tạo teleport sai. |
| Chế độ standing/room-scale | Teleport + Snap | Collision, headset offset, boundary tracking và tương tác với đồ thật. |
| Mất/recover tracking có kiểm soát theo quy trình SDK | Chỉ mode an toàn, không cố thử trong tình huống nguy hiểm | Không tiếp tục di chuyển nhân tạo khi không có pose tin cậy; phục hồi sau tracking. |

Không cần ép mỗi người dùng thử cả bốn mode nếu họ cảm thấy khó chịu. Kiểm **technical paths** có thể dùng tester đã quen, fixture hoặc XR simulator; kiểm trải nghiệm người dùng cần **sự tự nguyện, khả năng dừng và quan sát phù hợp**.

### 10.3. Performance trong XR quan trọng hơn ảnh Editor

| Refresh rate ví dụ | Ngân sách tổng lý thuyết cho mỗi khung hình |
| ---: | ---: |
| 72 Hz | Khoảng **13,89 ms** |
| 90 Hz | Khoảng **11,11 ms** |
| 120 Hz | Khoảng **8,33 ms** |

Những con số chỉ là `1000 / refresh rate`, **không** phải riêng ngân sách GPU và không bảo đảm target hardware hỗ trợ mọi mức refresh. XR rendering còn chịu compositor, reprojection, single-pass/multi-view hoặc multi-pass, foveation và late-latching tùy runtime.

Đo **CPU main/render-thread, GPU frame time, dropped frames, reprojection, p95/p99** bằng Unity Profiler và tooling OpenXR/device khi được hỗ trợ. Kiểm khi vừa khởi động **và sau khi máy nóng lên**. Nếu FPS thấp, ưu tiên tối ưu scene/shader/overdraw và độ ổn định tracking **trước khi tăng tốc độ locomotion hoặc chỉ bật vignette**.

### 10.4. Kết quả trải nghiệm không đo bằng một giá trị

- Xem người thử có **định hướng được** sau teleport không, có biết hướng marker và nơi sẽ đứng không.
- Xem thao tác chọn UI, reset mode có dễ thực hiện khi đang đứng yên/ngồi không.
- Xác nhận không mất hình ở một mắt, không có vệt sáng/vignette không khớp stereo.
- Hỏi người thử về mức dễ chịu **theo cách không ép buộc**; không thu thập hồ sơ sức khỏe nhạy cảm nếu không có nhu cầu, quyền và bảo vệ phù hợp.
- Với mode gây khó chịu, ghi chính xác bước/cấu hình và chuyển về mode an toàn; **không** khuyên tiếp tục đeo headset để “quen dần”.

## 11. Bài thực hành: hoàn thiện `XRComfortLab`

### 11.1. Tình huống và dữ kiện

Đội phát triển một game khám phá XR trong **Scene `XRComfortLab` 8 × 8 m**, có XR Origin, hai điểm teleport và một hành lang để thử continuous move. Vùng đi lại ảo bên trong Scene được mô phỏng bằng một polygon hình vuông **6 × 6 m** với các đỉnh `(-3, 0, -3)`, `(3, 0, -3)`, `(3, 0, 3)`, `(-3, 0, 3)`. Đây là **tọa độ trong game**, không phải thông tin kích thước phòng thật.

Quy định thử nghiệm:

| Cấu hình | Giá trị dùng trong bài |
| --- | --- |
| Default Travel | `Teleport` |
| Default Turn | `Snap` |
| Góc snap | **30°** mỗi lần gạt hợp lệ |
| Tốc độ continuous move | **1,0 m/s** |
| Tốc độ smooth turn | **45°/s** |
| Virtual edge margin | **0,35 m** |
| Độ dốc bề mặt tối đa | **25°** |
| Vignette opacity tối đa trong demo | **0,60**, cho phép Off |
| UI shortcut | **Comfort Reset** và **Pause/Back to Menu** luôn hoạt động |
| Headset runtime boundary | Do thiết bị tự quản lý; không lấy polygon trong Scene làm boundary thật |

Ba landing candidates:

- **A:** `(0, 0, 0)` trên sàn phẳng, không có vật cản.
- **B:** `(2.8, 0, 0)` trên sàn phẳng, còn cách mép `x = 3` đúng **0,2 m**.
- **C:** `(1, 0, 1)` nằm trong polygon nhưng ở vị trí một hộp có Collider lấp chỗ đứng.

### 11.2. Các nhiệm vụ thực hiện

1. Tạo Scene `XRComfortLab`, cấu hình XR Plugin Management/OpenXR, Input System và XRI đúng package version. Có **một** XR Origin và luồng controller/head tracking hoạt động.
2. Thiết lập **Teleportation Area hoặc Anchors**, dedicated teleport ray; thử hiện marker khi aim và chặn confirm tại điểm sai layer/độ dốc.
3. Cấu hình **Continuous Move Provider**, Snap Turn Provider và Continuous Turn Provider đúng locomotion architecture của XRI hiện tại; điều chỉnh speed/snap angle theo bảng.
4. Gắn `XrComfortModeSelector`, kéo đủ 5 tham chiếu và liên kết menu gọi `SetTravelMode`, `SetTurnMode`, `RestoreComfortable`. **UI ray phải vẫn hoạt động** khi chuyển sang Continuous Move.
5. Tạo `VirtualPlayableZone` với bốn corner theo thứ tự, margin 0,35 m. Nối `AllowsWorldLanding` vào **bước chặn request** teleport chứ không chỉ đổi màu marker.
6. Bổ sung **surface normal check** và **capsule obstacle check** ở tầng teleport filter của dự án, để điểm C bị từ chối.
7. Tích hợp tùy chọn vignette trên đường render XR của phiên bản hiện tại; dùng `ComfortVignettePolicy` làm logic mục tiêu, thêm fade/smoothing và mức Off rõ ràng.
8. Chạy `VirtualLandingRulesTests`, `ComfortVignettePolicyTests`, `XrComfortLabPlayModeTests`; xác nhận test pass rồi thử ray/teleport thật trên Player/headset.
9. Thử ít nhất hai mode được người thử **tự chọn** trên headset, ưu tiên Teleport + Snap trước. Xác nhận reset về Comfortable làm việc ngay và không cần tháo headset.
10. Ghi báo cáo thiết bị: runtime/OpenXR version, controller, refresh rate, render pipeline, input profile, FPS/frame time, đánh giá marker/UI/comfort, ảnh/video nếu phù hợp.

### 11.3. Câu hỏi và đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| Điểm A trong polygon 6 × 6 m có hợp lệ theo margin 0,35 m không? | **Có**, nếu sàn và collider đều hợp lệ. |
| Điểm B chỉ cách mép 0,2 m, được phép teleport không? | **Không**; 0,2 m nhỏ hơn margin 0,35 m. |
| Điểm C nằm trong polygon nhưng có hộp Collider, được phép không? | **Không**; phải qua kiểm khoảng trống, không chỉ polygon. |
| Surface có độ dốc 30°, giới hạn 25°? | **Không đạt** theo quy tắc demo. |
| Snap 30°, muốn xoay tổng 90° cần mấy lần gạt hợp lệ? | **3** lần, có debounce/neutral giữa các lần. |
| Continuous speed 1,0 m/s, đi nhân tạo 3 giây giữ input full? | Xấp xỉ **3 m** nếu không va chạm/không bị giới hạn. Đây không tính chuyển động vật lý của người. |
| Mode Continuous + Snap có hợp lệ không? | **Có**; translation và rotation là hai lựa chọn độc lập. |
| Tắt teleport ray có nên tắt luôn UI interactor không? | **Không**; menu/comfort reset phải còn dùng được. |
| `HasExpectedBindings() == true` chứng minh headset đã teleport đúng không? | **Không**; chỉ chứng minh các `Behaviour.enabled` theo mode. |
| Polygon Scene biết người chơi còn cách bàn thật bao xa không? | **Không**, nó chỉ mô tả vùng đi lại ảo. |
| `TryGetBoundaryPoints` không trả dữ liệu, có nên dùng polygon 6 × 6 m thay Guardian không? | **Không**; phụ thuộc boundary của hệ thống và hướng dẫn người chơi, không suy ra ranh giới vật lý. |
| Vignette có thể che dấu hiệu boss không? | **Có thể**; phải kiểm và cho người chơi tắt/chỉnh mức, không che tín hiệu bắt buộc. |
| Dùng XR Device Simulator PASS đã đủ phát hành chưa? | **Chưa**; headset/Player test mới kiểm tracking, stereo, controller và frame pacing thực. |
| Khi tester thấy chóng mặt nên làm gì? | **Dừng ngay**, tháo headset và nghỉ; không tiếp tục buộc thử. |

### 11.4. Kết quả mẫu cho báo cáo

~~~text
Workshop     : XRComfortLab
Build        : Android XR / revision demo-001
XR runtime   : OpenXR, headset + controller đã kiểm
Pipeline     : URP, quality MobileBalanced
Travel/Turn  : Teleport + Snap 30°
Virtual zone : square 6x6m, margin 0.35m
Landing A    : PASS
Landing B    : BLOCKED (near edge, 0.20m)
Landing C    : BLOCKED (capsule obstacle)
UI/reset     : PASS when mode = Continuous + Smooth
Tracking     : PASS / FAIL / NOT TESTED (evidence)
Device fps   : actual measurement, not guessed
Comfort      : voluntary feedback, no forced exposure
Blockers     : none / issue IDs with screenshot or log
~~~

Đây là **mẫu cấu trúc báo cáo**, không phải kết quả đã chạy trên một headset thật. Đừng điền `PASS` cho trường chưa được quan sát; dùng **NOT TESTED** và ghi điều kiện còn thiếu.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Stick xoay và di chuyển cùng lúc ngoài mong muốn | Gán nhầm input action hoặc bật hai turn/move providers. | Kiểm bindings, `HasExpectedBindings` và locomotion architecture của XRI. |
| Teleport không hoạt động khi ray đến sàn | Ray interaction mask/Teleportation Area/Provider hoặc action không đúng. | Kiểm interactor, raycast hit, select action và mediator/system. |
| Bấm menu xong bị teleport ngoài ý muốn | Teleport ray và UI ray dùng chung input/Interactor không tách đúng. | Dùng dedicated teleport ray, tách layer/actions và kiểm focus. |
| XR Origin bị teleport đến chỗ sai so marker | Bỏ qua offset HMD, camera floor offset hoặc destination orientation. | Xác nhận head/foot position sau teleport, tracking-origin mode. |
| Người chơi lọt qua tường khi đi bằng stick | Collider/CharacterController không được cấu hình hoặc provider đi xuyên vật lý. | Kiểm collision layers, capsule update và locomotion provider. |
| Snap turn xoay nhiều nấc khi giữ stick | Thiếu debounce/cooldown, cùng action bị nhiều script đọc. | Dùng logic provider có ngưỡng neutral, không tự nhân đôi Input System callbacks. |
| Smooth turn gây khó chịu | Tốc độ quá cao, frame pacing kém hoặc forced camera movement. | Cho giảm tốc/tắt, quay về snap; đo hiệu năng và tracking. |
| Vignette xuất hiện ở một mắt | Shader/renderer không hỗ trợ đúng stereo rendering mode. | Kiểm URP XR pass/multi-view/single-pass và Player headset. |
| Vignette che reticle/menu | Compositing/sorting layer hoặc opacity quá lớn. | Chỉnh vị trí render/tối đa alpha, giữ cảnh báo/UI đọc được. |
| Điểm trong polygon nhưng vẫn kẹt | Polygon không kiểm Collider, slope, height hay headset footprint. | Bổ sung physics clearance, floor raycast và XR Origin offset. |
| Đọc boundary nhưng điểm sai vị trí | Tracking-space và world-space bị trộn, recenter đổi origin. | Chuyển hệ đúng runtime, cập nhật khi tracking origin thay đổi. |
| Không lấy được boundary từ SDK | Runtime không expose API hoặc người dùng chưa thiết lập. | Không bịa số; tuân boundary hệ thống và hướng dẫn không gian thật. |
| Đổi mode giữa teleport khiến rig giật | Provider/mediator đang có request chưa hoàn tất. | Chỉ đổi ở menu/idle; đợi transaction kết thúc. |
| Settings đã lưu nhưng không áp đúng | Đổi tên component/provider, thiếu Inspector reference hoặc PlayerPrefs dữ liệu cũ. | Validate bindings, fallback về Comfortable, kiểm QA sau nâng package. |
| Editor Simulator ổn nhưng headset giật | Tracking và compositor/GPU/thermal khác Editor. | Test Player trên headset, Profiler XR và giảm render workload. |
| Ứng dụng ngắt tracking vẫn move | Không khóa locomotion khi pose không đáng tin. | Xử lý tracking state theo runtime/XRI, pause artificial motion an toàn. |

## 13. Tiêu chí Go/No-Go cho workshop

**Go** khi đủ các điều kiện:

- Các providers di chuyển và xoay **không xung đột** ở bốn mode; menu và Comfort Reset luôn truy cập được.
- Teleport **từ chối thực sự** các điểm sai layer, slope, polygon margin và capsule clearance.
- XR Origin/Camera Offset đúng tracking mode và không làm lệch HMD pose sau teleport/recenter.
- Các thiết lập giảm khó chịu có tùy chọn **tắt hoặc giảm cường độ**, không làm mờ cảnh báo an toàn hay tín hiệu gameplay.
- Boundary hệ thống được kiểm trên headset; game không tuyên bố polygon ảo là ranh giới phòng thật.
- UI, stereo vignette, controller input và locomotion mượt trên **Player/headset mục tiêu**.
- Các bài NUnit/PlayMode về logic và Scene đạt; báo cáo có build, thiết bị, runtime, kết quả và evidence.
- Tình huống mất tracking/đổi mode trong khi đang di chuyển được xử lý bằng chính sách an toàn, không làm game giật hoặc tiếp tục move ngoài ý muốn.

**No-Go** khi còn một trong các lỗi: người chơi có thể teleport vào chướng ngại hoặc ra ngoài khu vực ảo bị cấm; menu không thể mở để ngừng smooth turn; XR Origin bị xoay/lệch vị trí không dự đoán; camera/vignette không khớp giữa hai mắt; game khiến người thử phải cố vượt qua cảnh báo boundary; hoặc Player build có frame drops kéo dài gây khó chịu mà chưa có phương án giảm tải.

## 14. Quy tắc triển khai trong GAME_UNITY

- **Bắt đầu từ comfort mặc định:** Teleport + Snap; các lựa chọn chuyển động liên tục phải rõ ràng và dễ đảo ngược.
- **Không trộn dịch chuyển và xoay:** mỗi trục có mode riêng, chỉ bật provider đã chọn; input/UI hoạt động độc lập.
- **Theo đúng XR Interaction Toolkit version:** Locomotion System/Mediator, XR Body Transformer, XR Origin và bindings phải cùng kiến trúc.
- **Di chuyển rig đúng cách:** không cưỡng ép camera HMD hoặc bỏ qua vị trí offset của người đứng trong play area.
- **Kiểm landing toàn diện:** layer, độ dốc, vật cản, vùng ảo, hướng đích và độ cao; chỉ confirm khi hợp lệ.
- **Phân biệt virtual zone với boundary thật:** không dùng vùng vẽ trong Scene như hệ bảo vệ vật lý.
- **Không che cảnh báo hoặc tín hiệu chơi:** vignette/fade và quality phải được nghiệm thu ở cả hai mắt.
- **Kiểm đúng môi trường:** EditMode cho hình học/logic, PlayMode cho provider wiring, Player/headset cho tracking, stereo, comfort và performance.
- **Ưu tiên quyền dừng của người chơi:** luôn có Pause/Comfort Reset; ngừng thử ngay khi khó chịu hoặc mất định hướng.

## Ghi nhớ

**Workshop locomotion XR thành công khi người chơi luôn kiểm soát được cách dịch chuyển, cách quay và khả năng dừng.** Hãy kết hợp **teleport hoặc continuous move** với **snap turn hoặc smooth turn** bằng các providers không xung đột, giữ UI độc lập, cung cấp tùy chọn **vignette, tốc độ, snap angle và Comfort Reset**. Kiểm điểm đến qua **vùng ảo, collider, slope và headset offset**, đồng thời tôn trọng **boundary thật do XR runtime quản lý** — một script trong Scene không thể bảo đảm an toàn ngoài đời. Kết thúc bằng **kiểm thử logic, PlayMode và Player trên headset**, đo frame pacing, kiểm hình stereo và dừng thử khi có bất kỳ dấu hiệu khó chịu hay rủi ro va chạm.
