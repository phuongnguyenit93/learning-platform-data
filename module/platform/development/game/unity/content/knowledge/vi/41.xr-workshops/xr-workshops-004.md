# Dùng interactor, interactable và interaction layer của XR Interaction Toolkit cho chọn, cầm và thao tác trực tiếp hoặc bằng tia

Trong một phòng thực hành VR xây bằng Unity, người chơi có thể **vươn tay chạm rồi cầm một khối**, hoặc **chĩa tia vào vật ở xa rồi chọn/cầm nó**. Nếu cấu hình không rõ, ray có thể chọn xuyên qua vật cản, tay không chạm được vào vật, một prefab có collider nhưng không thể grab, hoặc nút giao diện bị coi như vật thể 3D. **XR Interaction Toolkit (XRI)** cung cấp những thành phần để xác định *ai tương tác*, *đối tượng nào được tương tác* và *hai bên có được phép kết nối hay không*.

Bài thuộc chương **Thực hành XR** của module **GAME_UNITY**, liên hệ trực tiếp với scene, GameObject/prefab, vật lý, Input System, C#/`MonoBehaviour` và đo hiệu năng trên thiết bị XR. Mục tiêu là dựng một workshop chọn, cầm, thả và kích hoạt đồ vật bằng **XR Direct Interactor** hoặc **XR Ray Interactor**, biết dùng **Interaction Layer Mask** đúng cách, quan sát event và kiểm thử trên headset thực tế. Các menu và namespace có thể khác giữa XRI 2.x và các dòng mới hơn; ví dụ C# trong bài minh họa **XR Interaction Toolkit 2.x**, cần kiểm tra và điều chỉnh namespace/API khi dùng phiên bản khác.

## 1. Mô hình tương tác trong XR Interaction Toolkit

Hãy bắt đầu bằng ba vai trò chính:

- **Interactor:** thành phần đại diện cho nguồn tương tác như tay trái, tay phải, tia chỉ xa, gaze hoặc socket. Nó xác định đối tượng nào đang được hover/select.
- **Interactable:** thành phần gắn lên vật thể hoặc đối tượng tương tác, quy định khả năng hover/select/activate, điểm bám và cách vật chuyển động khi bị grab.
- **XR Interaction Manager:** điều phối, quản lý đăng ký các interactor/interactable và xử lý các trạng thái tương tác mà chúng thỏa điều kiện.

Một hệ thống điển hình:

```text
XR Origin (tracking origin)
  ├── Camera Offset
  │     ├── Main Camera (HMD)
  │     ├── Left Controller
  │     │     ├── XR Direct Interactor ──┐
  │     │     └── XR Ray Interactor ─────┤
  │     └── Right Controller            │
  │           ├── XR Direct Interactor ──┤
  │           └── XR Ray Interactor ─────┘
  │                                      │
  └── Controller input / actions         │
                                         ▼
                              XR Interaction Manager
                                         │
                      cho phép hover / select / activate
                                         │
         ┌───────────────────────────────┴──────────────┐
         ▼                                              ▼
  XR Grab Interactable                          XR Simple Interactable
  (khối, công cụ, chìa khóa)                    (nút, đòn bẩy, điểm chạm)
```

**XR Origin** xác định gốc tracking, camera HMD và các controller/tracked poses. Interactor có thể là component nằm trên cùng object controller hoặc object con, tùy prefab/phiên bản. Không tự tạo một `Camera.main` di chuyển độc lập với camera của XR Origin để điều khiển đầu người chơi; chuyển động cưỡng bức dễ gây sai tracking và khó chịu trong VR.

### 1.1. Hover, Select, Activate và Grab khác nhau

| Trạng thái/hành động | Ý nghĩa | Ví dụ trong workshop |
| --- | --- | --- |
| **Hover** | Interactor đang nhắm vào/ở gần interactable hợp lệ | Tia đổi màu khi đi qua khối |
| **Select** | Interactor giữ quan hệ chọn với interactable khi thỏa select input/rule | Bấm grip/trigger và giữ khối |
| **Activate** | Hành động kích hoạt riêng trên đối tượng đang được chọn, theo mapping XRI | Nhấn nút phụ để bật đèn trên công cụ đang cầm |
| **Grab** | Hành vi chuyên biệt của `XR Grab Interactable` khi được select, bao gồm attach/movement | Khối chuyển theo tay hoặc theo đường ray |
| **Release** | Kết thúc select; tương tác vật lý sau đó tùy movement/throw settings | Thả khối xuống bàn hoặc ném nhẹ |

**Không đồng nhất Hover với Select.** Ray trỏ đúng và hiện highlight chỉ chứng minh đối tượng đang *có thể được nhắm tới*. Để cầm cần input select, điều kiện tương tác phù hợp và interactable hỗ trợ grab. **Không đồng nhất Select với Activate**: hai input action có thể khác nhau; một số component sử dụng activate để vận hành cơ chế riêng.

Ví dụ người dùng chỉ **chĩa tia** vào cánh cửa không nên làm cửa tự mở nếu yêu cầu hành động xác nhận. Dùng sự kiện select/activate hoặc gameplay command rõ ràng theo thiết kế UX, không đặt logic quan trọng trong hover vì hover có thể thay đổi liên tục.

## 2. Chuẩn bị project Unity và bộ điều khiển XR

### 2.1. Gói và cấu hình tối thiểu

Một quy trình thực hành trên phiên bản hỗ trợ XRI:

1. Cài **XR Interaction Toolkit** trong Package Manager; bảo đảm Unity version và phiên bản XRI tương thích. Kiểm tra các package cần thiết như **Input System**, **XR Plug-in Management** và **OpenXR** nếu thiết bị/đích phát hành dùng OpenXR.
2. Cấu hình **XR Plug-in Management/OpenXR** cho **đúng target** (PC VR, Android standalone headset...) và bật feature/controller profile phù hợp. Môi trường Editor có thể có XR runtime khác thiết bị đích.
3. Bật Input System theo hướng dẫn của phiên bản và kiểm tra các **Input Actions**. Nếu import **Starter Assets** mẫu của XRI, giữ rõ asset actions được dùng bởi prefab controller, tránh trộn nhiều asset mà không biết cái nào đang được enable.
4. Tạo **XR Origin** theo menu/prefab của package, bao gồm HMD camera và controller objects. Chỉ dùng **một XR Origin chủ đạo** cho người chơi trong demo; tránh hai camera có AudioListener hoặc hai bộ input cùng điều khiển.
5. Đảm bảo scene có **XR Interaction Manager** và các interactor/interactable đăng ký vào một manager phù hợp; một số template tự thêm manager. Không tạo nhiều manager vô tình làm interactor và interactable đăng ký vào những manager khác nhau.
6. Nếu dùng mẫu action-based controller (XRI 2.x), kiểm tra các action **Select**, **Activate**, **Position/Rotation tracking**, interaction mode và component quản lý enable action maps. Các thành phần và tên có thể thay đổi ở XRI 3.x.
7. Dùng **XR Device Simulator / XR Interaction Simulator** tùy phiên bản để thử luồng trong Editor; sau đó bắt buộc chạy trên **headset và controller thực** hoặc hand-tracking device nếu dự án hỗ trợ.

**Không giả định** một nút vật lý luôn tương ứng với Select trên mọi headset. Mapping phụ thuộc controller profile, Input Action binding, cách user chọn tay và phiên bản sample. Trong workshop, gán rõ: “Select = nút grip/trigger được cấu hình trong asset input”; thử thực tế từng controller thay vì viết hard-code tên nút trong gameplay.

### 2.2. Input workflow không nên tự gọi select bằng Update

```text
Hardware/controller pose + button
           │
   Input System action maps
           │
    XR interactor select/activate
           │
   XR Interaction Manager kiểm tra quy tắc
           │
     Interactable nhận sự kiện
           │
      Gameplay / feedback
```

Đừng đồng thời tự lập một `Update` dùng `Input.GetKey` rồi cưỡng bức đặt `transform.parent = controller` khi `XRGrabInteractable` đã quản lý attach. Hai cơ chế cùng ghi Transform có thể gây giật, double select và lỗi physics. Nếu cần một hành vi đặc biệt, hãy mở rộng bằng sự kiện và cấu hình XRI; chỉ xây custom interactor/interactable khi có yêu cầu không được toolkit đáp ứng.

## 3. Workshop prefab: vật thể cầm bằng tay và bằng tia

Tạo scene `XRInteractionLab`, với sàn cố định, bàn cao vừa tầm đứng/ngồi và ba đối tượng:

- `TrainingCube`: cầm/thả được, dùng tay gần hoặc tia xa.
- `ToolHandle`: có điểm cầm rõ và tùy chọn kích hoạt khi đã chọn.
- `ControlButton`: có thể tương tác, **không** được kéo đi như khối.

### 3.1. Thiết lập TrainingCube

Trên GameObject prefab khối:

1. Thêm `MeshRenderer`/mesh và **Collider** phù hợp hình dạng (Box Collider cho khối). Collider phải được bật, đúng vị trí. Collider dạng trigger chỉ dùng khi thiết kế yêu cầu; raycast và direct detection còn phụ thuộc cách tương tác đã cấu hình.
2. Thêm **Rigidbody** nếu dùng hành vi cầm/thả có physics theo cấu hình của `XR Grab Interactable`. Với rigidbody, kiểm tra `Use Gravity`, `Is Kinematic` và các constraints theo thiết kế; một số movement type của XRI điều khiển trạng thái Rigidbody trong lúc cầm.
3. Thêm **XR Grab Interactable**, chọn collider(s) mà component dùng; nếu tự chỉ định danh sách Colliders, hãy chắc chắn không bỏ sót collider quan trọng.
4. Tạo một child `GripPoint` với Transform đại diện tư thế cầm. Gán nó vào **Attach Transform** nếu muốn có điểm bám chính xác. Kiểm tra pose cho cả tay trái và phải; không để điểm bám xuyên qua mặt bàn hoặc bàn tay.
5. Chọn **Movement Type** phù hợp. Các chế độ thông dụng ở XRI 2.x gồm `Velocity Tracking`, `Kinematic`, `Instantaneous`; chúng có khác biệt về tương tác physics, smoothing, độ trễ và khả năng xuyên collider.
6. Thiết lập **Select Mode = Single** cho khối chỉ được một interactor cầm cùng lúc. Nếu cần hai tay, phải thiết kế riêng chính sách multi-selection, attach và rotation; không đơn thuần bật Multiple rồi mặc nhiên có thao tác hai tay tự nhiên.
7. Chọn **Interaction Layer Mask** theo bảng ở mục 4, không chỉ đổi Unity GameObject Layer.
8. Với hành vi ném, kiểm tra các tùy chọn **throw on detach**, velocity/angular velocity scale và drop; tránh để vật ném quá mạnh do dữ liệu controller tracking giật.

Đặt collider bàn/sàn trên physics layers phù hợp để đồ vật có thể rơi và đứng trên bàn sau khi thả. Nếu không có Rigidbody hoặc collider hợp lệ, khối có thể select nhưng cầm/thả không như kỳ vọng. **Physics collision layer** khác với **XRI Interaction Layer Mask**; chúng phải được cấu hình bổ sung cho nhau.

### 3.2. Thiết lập ControlButton

Dùng `XR Simple Interactable` nếu muốn một vùng có hover/select/activate mà không cần tự kéo nó theo controller. Thêm Collider cho vùng nhấn hoặc target ray. Chỉ một component tương tác không tự tạo animation nút bấm: dùng event/UnityEvent để gọi logic như bật đèn, thay đổi trạng thái mô hình hoặc hiển thị thông báo.

Nếu là nút UI trên Canvas world-space, thường dùng quy trình **XR UI interaction** tương ứng (EventSystem, XR UI Input Module, ray UI support và Graphic Raycaster tương thích). Đừng gắn `XRGrabInteractable` lên từng Text/Button trong Canvas rồi mong UI hoạt động đúng. **3D interactable** và **UI raycast** có hệ thống phát hiện/ưu tiên khác nhau; phải thiết kế khi cả hai có mặt.

### 3.3. Thử cầm trực tiếp trước

Ở controller bên phải, cấu hình **XR Direct Interactor** (đặt trên controller hoặc object con). Với cấu hình thông dụng:

- Vùng cầm là một **trigger collider** vừa tầm tay, gắn với Rigidbody kinematic nếu cấu trúc/phiên bản physics cần để sinh sự kiện trigger.
- Direct Interactor được đăng ký với XR Interaction Manager và có **Interaction Layer Mask** giao với khối.
- Input action **Select** của controller được bật và tạo chuyển tiếp press/release mong muốn.
- Khi đưa tay vào collider target, hover xuất hiện; giữ Select tạo select, khối theo controller theo movement type; nhả Select thì drop.

**Khi tay đang gần:** nên ưu tiên cầm trực tiếp nếu thiết kế cảm giác tay–vật yêu cầu. Đừng để direct và ray cùng kích hoạt select từ một nút mà không có quy tắc ưu tiên; có thể khiến ray cướp vật trước khi tay chọn. Có thể dùng **XR Interaction Group**, logic modality hoặc bật/tắt ray khi đang dùng direct theo tính năng hỗ trợ của phiên bản, rồi test chuyển tiếp.

## 4. Dùng tia để chọn và cầm vật ở xa

### 4.1. XR Ray Interactor không tự giống Direct Interactor

**XR Ray Interactor** tìm mục tiêu bằng raycast (hoặc kiểu ray được toolkit hỗ trợ), thường có line visual/reticle. Nó cho phép người dùng nhắm vật xa mà không đưa tay tới collider, nhưng vẫn phải có **Select input** nếu hành động cần xác nhận.

Thiết lập từng bước:

1. Tạo `RayInteractor` dưới controller hoặc dùng prefab trong Starter Assets, thêm **XR Ray Interactor**.
2. Cấu hình **Raycast Mask** sao cho ray nhận các Collider thuộc physics layers mục tiêu; đồng thời kiểm tra khoảng cách tối đa và kiểu ray (thẳng/cong tùy thiết kế).
3. Cấu hình **Interaction Layer Mask** sao cho ray chỉ được **tương tác** với những loại interactable hợp lệ. Việc ray chạm collider không đồng nghĩa chọn được object nếu interaction layers không giao nhau.
4. Thêm **XR Interactor Line Visual** hoặc đường hiển thị tương ứng để người dùng nhìn thấy ray/reticle. Line Visual chỉ là biểu diễn, không tự cấp quyền select.
5. Cân nhắc **Force Grab** (nếu có trong phiên bản): chọn object ở xa rồi kéo về vị trí cầm theo thiết kế; không mặc định “ray select = object bay vào tay”. Nếu tắt Force Grab, cách object bám/di chuyển phụ thuộc cài đặt interactor và grab interactable.
6. Kiểm tra input **Select** khi nhắm khối, nhả để thả; thử xem vị trí thả có gây xuyên bàn, va chạm bất thường hay ném với vận tốc quá lớn không.
7. Nếu ray cũng dùng **Teleportation** hoặc UI, phân định modality và interaction layers, tránh cùng một Select/Activate vừa teleport vừa grab vật ở xa.

**Raycast Mask là Physics LayerMask; Interaction Layer Mask thuộc XRI.** Đây là hai cổng kiểm tra khác nhau: nếu một trong hai không đạt, đối tượng có thể không được ray chọn. Với XR UI, còn cần cấu hình hệ raycaster/EventSystem tương ứng.

### 4.2. Direct, Ray và UI có nên dùng cùng một Select action?

Có thể dùng cùng một nút nhưng phải có **chính sách ưu tiên rõ**. Chẳng hạn:

```text
Có interactable hợp lệ trong vùng Direct?
   ├─ Có -> ưu tiên Direct; ray tạm ẩn/không chọn
   └─ Không -> cho phép Ray nhắm/chọn ở xa

Đang chọn UI?
   ├─ Có -> sử dụng action UI, không grab vật 3D
   └─ Không -> Select có thể tác động vào target XRI

Đang Teleport?
   └─ Dành riêng select/activate của locomotion mode
```

Đây là **quy tắc thiết kế**, không phải chức năng tự có ở mọi phiên bản. Có thể triển khai qua interaction groups/modality manager hoặc adapter phù hợp; không viết nhiều scripts `Update()` độc lập tự set `enabled` cho interactor mà không xác định một owner của mode.

## 5. Interaction Layer Mask và Unity Physics Layers

Đây là điểm thường gây lỗi nhất trong workshop.

**Unity Layer** của GameObject phục vụ các tính năng engine như camera culling, physics collision matrix và lọc raycast bằng `LayerMask`.

**XR Interaction Layer** xác định **interactor và interactable nào có thể tương tác với nhau** trong XRI. Tên layer/định nghĩa mask được quản lý trong settings của Interaction Toolkit tùy phiên bản. Hai hệ **không phải một**, dù tên chúng có thể giống nhau.

### 5.1. Bảng quy tắc đề xuất cho workshop

Ví dụ tạo các interaction layers `NearGrab`, `FarGrab`, `Activate3D` và `Teleport` (tên chỉ là cấu hình của bài thực hành):

| Component | Interaction Layer Mask | Mục đích |
| --- | --- | --- |
| `RightDirectInteractor` | NearGrab, Activate3D | Cầm khối gần và chạm nút 3D |
| `RightRayInteractor` | FarGrab, Activate3D | Chọn vật xa và nhắm nút 3D |
| `TrainingCube` – XR Grab Interactable | NearGrab, FarGrab | Chấp nhận direct hoặc ray |
| `ControlButton` – XR Simple Interactable | Activate3D | Có thể chọn/kích hoạt, không bị grab |
| `TeleportationArea/Anchor` | Teleport | Dành cho locomotion, không phải cầm vật |
| `Teleport Ray Interactor` | Teleport | Không tự chọn TrainingCube |

Một cặp interactor và interactable chỉ nên được coi là ứng viên chọn nếu **ít nhất một interaction layer giao nhau** và các điều kiện khác (collider, distance, input, select filters, trạng thái hiện tại...) đều hợp lệ.

**Ví dụ lỗi:** Right Ray có mask `FarGrab`, nhưng TrainingCube chỉ bật `NearGrab` → ray có thể nhìn thấy collider/line visual nhưng không chọn được. Sửa bằng cách thêm `FarGrab` vào interactable hoặc đổi policy của ray, **không cần đổi GameObject Layer của khối** nếu raycast vật lý đang hoạt động.

### 5.2. Ba bước chẩn đoán một vật không chọn được

1. **Phát hiện:** ray có hit collider không? Direct trigger có overlap collider của vật không? Nếu không, kiểm tra Physics Layer, Raycast Mask, Collider enabled/trigger, rigidbody và hình học/vị trí.
2. **Cho phép:** Interactor và interactable có **Interaction Layer Mask giao nhau** không? XR Interaction Manager có đúng không? Select Mode, filter, khoảng cách/target restrictions và việc đang bị một tay khác cầm có chặn không?
3. **Thực hiện:** Input Select đã được enable/bind đúng chưa? Đối tượng có `XRGrabInteractable` thay vì chỉ collider không? Attach Transform và movement type có đúng để vật di chuyển khi đã select không?

Đừng chỉ bật mọi mask thành `Everything` để “sửa nhanh”. Làm vậy che lỗi rule và có thể khiến ray vô tình grab teleport target, nút UI hoặc đồ trang trí khác. Sau khi chẩn đoán nên trả lại interaction policy có chủ đích.

### 5.3. Lưu ý khi thao tác nhiều lớp tương tác

- Đối tượng có nhiều Collider: kiểm tra collider nào được XR Grab Interactable quản lý và collider nào chỉ dùng physics.
- GameObject có nhiều interactables: cần rõ target nào đang đại diện vật và target nào là nút riêng, tránh selection tranh chấp.
- Dùng prefab variants: mask ở prefab gốc có thể bị override ở variant/scene.
- UI interaction dùng hệ raycast/UI event riêng khi cần, không chỉ thay Interaction Layer Mask của một Collider.
- Locomotion ray, ray grab và direct grab phải có **scope** riêng hoặc interaction group/mode để tránh input cùng gây hai hành động.

## 6. Ví dụ C#: lắng nghe chọn/thả và biết nguồn Direct hay Ray

Mẫu này **không tự viết hệ thống cầm đồ**: `XRGrabInteractable` đã quản lý select/attach. Script chỉ nhận event để phát âm thanh và hiển thị trạng thái thử nghiệm; nhờ đó bạn có thể chứng minh cùng một prefab được chọn bằng hai interactor khác nhau.

Ví dụ dưới đây dùng **namespace/API phổ biến của XRI 2.x**. XRI 3.x có thay đổi namespace, tên class và một số API; khi dùng phiên bản mới, áp dụng event tương đương theo tài liệu package đang cài. Đặt file `XRGrabEventFeedback.cs` trên `TrainingCube` cùng `XRGrabInteractable`.

```csharp
using UnityEngine;
using UnityEngine.XR.Interaction.Toolkit;

[RequireComponent(typeof(XRGrabInteractable))]
public sealed class XRGrabEventFeedback : MonoBehaviour
{
    [SerializeField] private XRGrabInteractable grab;
    [SerializeField] private AudioSource audioSource;
    [SerializeField] private AudioClip selectClip;
    [SerializeField] private AudioClip releaseClip;

    private bool held;

    public bool IsHeld => held;

    private void Reset()
    {
        grab = GetComponent<XRGrabInteractable>();
        audioSource = GetComponent<AudioSource>();
    }

    private void Awake()
    {
        if (grab == null)
            grab = GetComponent<XRGrabInteractable>();

        if (audioSource == null)
            audioSource = GetComponent<AudioSource>();
    }

    private void OnEnable()
    {
        if (grab == null)
        {
            Debug.LogError("Thiếu XRGrabInteractable.", this);
            enabled = false;
            return;
        }

        grab.selectEntered.AddListener(OnSelected);
        grab.selectExited.AddListener(OnReleased);
    }

    private void OnDisable()
    {
        if (grab != null)
        {
            grab.selectEntered.RemoveListener(OnSelected);
            grab.selectExited.RemoveListener(OnReleased);
        }

        held = false;
    }

    private void OnSelected(SelectEnterEventArgs args)
    {
        held = true;

        string source = "Other";
        if (args.interactorObject is XRDirectInteractor)
            source = "Direct";
        else if (args.interactorObject is XRRayInteractor)
            source = "Ray";

        // Log trong workshop để xác minh, không log
        // mỗi frame ở bản phát hành.
        Debug.Log("TrainingCube được chọn qua " + source, this);
        Play(selectClip);
    }

    private void OnReleased(SelectExitEventArgs args)
    {
        held = false;
        Play(releaseClip);
    }

    private void Play(AudioClip clip)
    {
        if (audioSource != null && clip != null)
            audioSource.PlayOneShot(clip);
    }
}
```

**Cài đặt:** gắn `AudioSource` trên khối (có thể chọn `Spatial Blend = 1` nếu muốn SFX 3D), gán clip chọn/thả, đảm bảo `XRGrabInteractable` hoạt động. Đưa tay trực tiếp vào khối rồi nhấn Select; sau đó thả và thử qua ray. Console của bài lab phải báo **Direct** hoặc **Ray** tùy interactor được XRI chọn thật.

**Giới hạn của ví dụ:**

- `IsHeld` là **trạng thái quan sát local của component**, không tự trở thành trạng thái network authoritative nếu về sau dùng multiplayer.
- Event `selectEntered` và `selectExited` phát theo vòng đời XRI, có thể xuất hiện khi interactor bị disable/unregister hoặc vật bị despawn, không chỉ khi người dùng chủ động nhấn nhả.
- Cặp `AddListener/RemoveListener` giúp tránh listener bị nhân đôi khi prefab enable/disable nhiều lần. Nếu vật được pool, `OnEnable` đăng ký lại; trạng thái `held` phải được reset đúng.
- Một vật có `Select Mode = Multiple` hoặc custom two-hand grab không thể biểu diễn đầy đủ bằng một cờ `held` cập nhật đơn giản ở mọi tổ hợp; cần xem danh sách selecting interactors và event theo lần chọn.
- So sánh `args.interactorObject` theo kiểu XRI 2.x là để chẩn đoán. Nếu dùng custom interactor hoặc lớp khác trong phiên bản mới, nhãn `Other` không có nghĩa tương tác sai.
- `AudioSource` thuộc UnityEngine object: sau khi prefab bị Destroy, không giữ nó trong event subscriber ngoài lifetime của object.

### 6.1. Ví dụ thao tác Activate trên nút 3D

Với một nút có `XR Simple Interactable`, chỉ **kích hoạt đèn khi Activate**, không phải khi Hover. Dạng sự kiện trong XRI 2.x:

```csharp
using UnityEngine;
using UnityEngine.XR.Interaction.Toolkit;

[RequireComponent(typeof(XRSimpleInteractable))]
public sealed class XRWorkshopLightSwitch : MonoBehaviour
{
    [SerializeField] private XRSimpleInteractable interactable;
    [SerializeField] private Light targetLight;

    private void Awake()
    {
        if (interactable == null)
            interactable = GetComponent<XRSimpleInteractable>();
    }

    private void OnEnable()
    {
        if (interactable == null)
        {
            enabled = false;
            return;
        }

        interactable.activated.AddListener(OnActivated);
    }

    private void OnDisable()
    {
        if (interactable != null)
            interactable.activated.RemoveListener(OnActivated);
    }

    private void OnActivated(ActivateEventArgs args)
    {
        if (targetLight != null)
            targetLight.enabled = !targetLight.enabled;
    }
}
```

**Điều kiện để có Activate:** interactor phải chọn được nút và có **Activate action** phát đúng. Nếu chỉ hover hoặc chỉ select mà không phát activate, đèn chưa bật là **đúng với mẫu này**. Muốn nút bật ngay khi select, có thể dùng `selectEntered` thay `activated` nhưng cần ghi rõ đó là **thiết kế khác**, không phải cách sửa lỗi input.

Nếu muốn người dùng bấm tay vào nút vật lý theo hướng lực/ấn thực tế, có thể cần **XR Poke Interactor** hoặc custom pushable/pressable interaction tùy package; `XR Direct Interactor` và một Simple Interactable không tự mô phỏng độ sâu nhấn.

## 7. Lỗi tích hợp thường gặp và cách phân biệt

| Triệu chứng | Kiểm tra trước | Hướng sửa |
| --- | --- | --- |
| Không thấy tay/controller di chuyển | XR Origin, tracking provider, OpenXR runtime, input action bindings | Xác nhận thiết bị/pose hoạt động trước khi debug Grab |
| Direct không Hover dù tay đụng khối | Trigger collider, Rigidbody kinematic theo thiết lập, collision layer matrix, collider của khối | Đảm bảo sự kiện overlap và interactor đăng ký đúng |
| Ray xuyên qua hoặc không hit khối | Physics Raycast Mask, collider, line length, layer, vật che | Sửa mask hoặc geometry; không đổi Interaction Layer bừa |
| Ray hit khối nhưng không Select | XRI Interaction Layer giao nhau, Select action, manager, filter, Select Mode | Đo bước detection–permission–input |
| Chỉ một tay cầm được khối | `Select Mode = Single`, tay kia đã có selection, group policy | Chọn thiết kế 1 tay hoặc làm two-hand thật |
| Khối được chọn nhưng không theo tay | XR Grab Interactable, attach Transform, Rigidbody, movement type | Sửa grab movement trước khi tự parent Transform |
| Cầm đồ vật xuyên bàn | Movement Type Instantaneous/physics, collision detection, object scale | Chọn chế độ phù hợp, test collision và timestep |
| Thả khối văng rất xa | Throw velocity/scale, tracking noise, rigidbody constraints | Giảm throw multiplier, lọc rung, test với thiết bị |
| Vào UI thì đồng thời grab vật 3D | Ray UI/input mode và interaction layers không được phân định | Tách UI mode, ray grabbable, teleport |
| Teleport khi đang cầm/nhắm khối | Ray teleport và grab dùng cùng action hoặc priority sai | Dùng interaction group/modality, action riêng |
| Nút chỉ hover nhưng không kích hoạt | Chưa select/activate; sai binding hoặc script chỉ nghe `activated` | Kiểm tra đúng chuỗi event và thiết kế nút |
| SFX phát hai lần sau enable | Listener đăng ký nhiều lần hoặc có hai script xử lý event | Đăng ký/hủy theo `OnEnable/OnDisable` |
| Simulator chạy, headset thật không chạy | Runtime OpenXR, controller profile, action binding hoặc plugin build khác | Test trực tiếp Player trên thiết bị đích |

**Cách debug tốt:** theo thứ tự **tracking → physics detection → interaction permission → input → select/activate event → movement/feedback**. Nếu bước 2 chưa đạt, thêm `Debug.Log` trong `OnSelected` không giúp tìm ra lỗi vì callback chưa từng được gọi.

## 8. Thiết kế trải nghiệm và hiệu năng XR

VR/AR có các yêu cầu khác màn hình phẳng: độ ổn định khung hình, phản hồi tay, tư thế cầm và khả năng tiếp cận ảnh hưởng trực tiếp cảm giác của người chơi.

### 8.1. Kích thước, khoảng cách và phản hồi

- Đặt các vật cầm thường xuyên trong **tầm với tự nhiên**; tránh bắt người chơi liên tục cúi rất thấp hoặc duỗi tay quá xa.
- Dùng điểm bám hợp lý cho tay trái/phải, kiểm tra object rotation và offset khi người dùng thật cầm.
- Cho người chơi biết mục tiêu ray đã hover: reticle, highlight hoặc âm thanh/haptics nhẹ khi phù hợp, **không kích hoạt liên tục mỗi frame**.
- Phân biệt màu/shape của vật có thể direct grab, ray grab, teleport hoặc chỉ là trang trí. Không dựa duy nhất vào màu với người có khó khăn phân biệt màu.
- Hạn chế chuyển động camera cưỡng bức, tăng tốc đột ngột hoặc kéo vật qua mặt người chơi; tránh thiết kế làm tăng nguy cơ khó chịu/cybersickness.
- Với người chơi ngồi hoặc hạn chế cử động, cung cấp **ray grab hoặc điểm thao tác dễ tiếp cận** thay vì yêu cầu cầm trực tiếp mọi vật.

### 8.2. Ngân sách frame và đo trên headset

Với headset chạy 72 Hz, khung hình có ngân sách khoảng `1000/72 ≈ 13,89 ms`; ở 90 Hz là khoảng `11,11 ms`. Đây là **ngân sách tổng gần đúng của frame**, không phải mỗi CPU/GPU được tùy ý dùng toàn bộ thời gian ấy. Runtime XR có thể dùng reprojection/asynchronous timewarp và báo FPS/latency riêng, vì vậy phải xem thêm chỉ số **dropped frames, compositor time, frame pacing** và đặc điểm thiết bị.

Kiểm tra:

- **CPU Usage:** chi phí nhiều interactor targets, trigger collision, UI events, C# allocation từ event/log; không ghi log mỗi frame trong bản phát hành.
- **GPU/Rendering:** stereo rendering, số draw calls, fragment overdraw từ line visual/transparency, shader và độ phân giải mỗi mắt.
- **Physics:** rigidbody/Collider của hàng trăm vật, detection và fixed timestep; không tự set `Transform` trái với hệ thống XRI movement.
- **Memory:** prefab/texture/audio, object pooling và lifecycle khi đổi workshop scene.
- **Input latency:** từ lúc người dùng nhấn Select tới lúc object theo tay, kiểm tra trên controller/hand tracking thật; simulator không đại diện đầy đủ độ trễ thật.

Nếu scene chỉ có một khối mà GPU đã quá ngưỡng, giảm số interactor chưa chắc hữu ích; phải profile GPU và render pipeline trước. Nếu nhiều vật gây spike ở CPU, xem tần suất query/collision, XR Interaction Manager và event callbacks thay vì giả định mọi vấn đề do render.

## 9. Bài thực hành: phòng workshop với hai cách cầm

### 9.1. Yêu cầu và dữ kiện

Bạn xây scene `XRInteractionLab` trên headset VR có hai controller, mục tiêu **72 Hz**. Phòng có:

- `TrainingCube` (1 khối có Box Collider và Rigidbody), phải cầm được **bằng tay gần** và **bằng tia xa**.
- `ToolHandle` (1 dụng cụ có điểm bám `GripPoint`), chỉ cho một tay cầm mỗi lần.
- `ControlButton` (nút 3D bật/tắt một đèn), chỉ được **Activate**, không bị kéo khỏi bàn.
- `TeleportFloor`, chỉ dành cho teleport ray, không được coi là vật grab.
- Một bảng menu world-space dùng UI, phải nhận ray UI riêng.

Tạo interaction layers: `NearGrab`, `FarGrab`, `Activate3D`, `Teleport`. Hai interactor từ controller bên phải là `RightDirectInteractor` và `RightRayInteractor`; có thêm `TeleportRayInteractor`. Giả sử chúng cùng được quản lý qua XR Interaction Manager phù hợp.

**Ca lỗi ban đầu:**

1. Right Direct có mask `NearGrab`; TrainingCube chỉ có `FarGrab`.
2. Right Ray có `FarGrab`, nhưng Physics Raycast Mask loại GameObject Layer chứa TrainingCube.
3. ControlButton gắn `XRGrabInteractable` thay vì `XRSimpleInteractable` và nghe sự kiện `hoverEntered` để bật đèn.
4. Khi người dùng nhắm ray gần mặt bàn, vừa teleport vừa chọn ToolHandle.
5. TrainingCube có script nghe `selectEntered` nhưng đăng ký thêm listener trong mỗi `OnEnable` mà không hủy khi disable.
6. Dự án đo được frame time p95 = `17 ms` tại mục tiêu 72 Hz trong ca thử trên headset; CPU Usage cho thấy một lượng log lớn trong lúc hover.

**Yêu cầu:**

1. Phân biệt interactor, interactable và manager bằng chính những object của scene.
2. Sửa Interaction Layer Mask của TrainingCube để cả Direct và Ray hợp lệ; giải thích vì sao khác việc đổi Physics Layer.
3. Sửa Raycast Mask để ray nhìn thấy TrainingCube; nêu bước kiểm tra tiếp theo nếu ray đã hit nhưng chưa Select.
4. Đề xuất component và loại event phù hợp để ControlButton chỉ bật đèn khi Activate.
5. Thiết kế chính sách ưu tiên giữa direct grab, ray grab, teleport và UI khi dùng chung controller.
6. Đề xuất cách tổ chức listener `OnEnable/OnDisable` để không phát SFX hai lần.
7. Tính ngân sách frame ở 72 Hz; p95 = 17 ms có đạt không? Nêu ba phép đo cần thực hiện trên headset trước khi chấp nhận bài.
8. Thiết kế checklist ít nhất sáu ca test, gồm cầm/thả, hand switching, ray distance, UI, teleport, disable/enable và Player build.

### 9.2. Tự đối chiếu

**Câu 1.** RightDirectInteractor/RightRayInteractor/TeleportRayInteractor là **interactors**; TrainingCube/ToolHandle có `XRGrabInteractable` và ControlButton có `XRSimpleInteractable` là **interactables**; `XR Interaction Manager` quản lý đăng ký và trạng thái tương tác. XR Origin/Controller mang tracking/input, không phải tự nó là một interactable.

**Câu 2.** TrainingCube phải bật **NearGrab + FarGrab** nếu chính sách cho phép cả hai, trong khi Direct mang NearGrab và Ray mang FarGrab. Interaction Layer Mask quyết định **quan hệ XRI**, khác Physics Layer quyết định lọc raycast/va chạm.

**Câu 3.** Raycast Mask phải bao gồm **GameObject Layer của collider** mục tiêu và không bị vật cản che theo thiết kế. Nếu ray hit được mà không select, kiểm tra giao nhau của Interaction Layer Mask, XR Interaction Manager, Select action, Select Mode, filter và sự kiện.

**Câu 4.** Dùng `XRSimpleInteractable` trên vùng nút và callback `activated` khi interactor đã chọn nút và Activate action được phát. `hoverEntered` chỉ báo đang nhắm; không nên mở cửa/bật đèn theo hover nếu yêu cầu nhấn.

**Câu 5.** Khi tay ở gần vật grab hợp lệ, ưu tiên direct; ray grab được phép khi không có direct selection. Teleport có ray/mode và interaction layer `Teleport` riêng, không thể cùng một hành động chọn vật; UI dùng ray/UI input phù hợp và được ưu tiên khi đang nhắm menu. Dùng nhóm/modalities/input actions theo XRI version.

**Câu 6.** Đăng ký `selectEntered.AddListener` trong `OnEnable`, hủy bằng `RemoveListener` trong `OnDisable`; không đăng ký thêm trong `Update` hoặc mỗi lần select. Kiểm tra không có script thứ hai cùng phát SFX.

**Câu 7.** `1000 / 72 ≈ 13,89 ms`; p95 = 17 ms **vượt ngân sách**, chưa đạt target trong kịch bản. Đo p50/p95 và dropped frames, CPU/GPU XR frame timing, input-to-grab latency hoặc physics/GC callbacks trên **headset thật**. Log hover liên tục có thể làm số đo sai; bỏ log nóng rồi đo lại.

**Câu 8.** Ví dụ: (a) direct hover/select/grab/release; (b) ray hover/select/Force Grab và thả ở xa; (c) hai tay tranh cùng object khi Select Mode Single; (d) ToolHandle bám đúng GripPoint; (e) ControlButton không grab và chỉ kích hoạt đúng action; (f) UI menu ray không đồng thời grab vật; (g) teleport không kích hoạt nhầm object; (h) disable–enable prefab không nhân listener; (i) build OpenXR trên headset và profile frame time/thoải mái người chơi.

### 9.3. Tiêu chí hoàn thành

- Giải thích đúng vai trò **Interactor, Interactable, XR Interaction Manager**, các trạng thái Hover/Select/Activate/Grab.
- Thiết lập được **XR Origin, Input System, Direct và Ray Interactors**, thao tác cầm/thả trong scene workshop.
- Phân biệt **XR Interaction Layer Mask** với **Unity Physics Layer/Raycast Mask**, chẩn đoán được từng tầng khi không select.
- Chọn `XRGrabInteractable` và `XRSimpleInteractable` đúng nhu cầu; biết dùng attach Transform, movement type, Select Mode.
- Quản lý event listener theo vòng đời `MonoBehaviour`, không tạo double feedback hoặc giữ tham chiếu đã Destroy.
- Tổ chức ưu tiên giữa direct/ray/teleport/UI, thử trên headset thực và kiểm tra frame time, input latency và khả năng tiếp cận.

**Kết quả cần đạt:** người học xây dựng được bài thực hành XR chọn, cầm và thao tác vật thể trực tiếp hoặc bằng tia với XR Interaction Toolkit, biết thiết kế interaction layers và input đúng mục đích, gỡ lỗi khi hover/select không hoạt động, sử dụng sự kiện C# an toàn, đồng thời đánh giá trải nghiệm lẫn hiệu năng của workshop Unity trên thiết bị XR đích.
