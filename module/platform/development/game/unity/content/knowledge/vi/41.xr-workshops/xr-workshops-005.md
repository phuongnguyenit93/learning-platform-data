# Thiết kế giao diện không gian với XR ray, khoảng cách đọc và phản hồi khi người dùng tương tác

> **Chương:** Thực hành XR  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Người chơi đeo kính thực tế ảo, đứng trước một bảng chọn có ba nút: **Bắt đầu**, **Thiết lập** và **Thoát**. Họ đưa bộ điều khiển hướng về nút Bắt đầu. Một đường ray xuất hiện, con trỏ chỉ vào nút, nút sáng lên khi được ngắm, thu nhỏ nhẹ khi nhấn và hiển thị **Đang tải…** sau khi xác nhận. Nếu bảng đặt quá gần mặt hoặc chữ nhỏ đến mức phải cúi sát để đọc, menu có thể chạy đúng về mặt kỹ thuật nhưng vẫn khó sử dụng.

Đây là bài thực hành **giao diện không gian (spatial UI)** với **XR ray**: người dùng chọn UI bằng tia từ controller/hand ray thay vì chạm chuột. Chúng ta sẽ dựng một **Canvas World Space** trong Unity, kết nối **XR Interaction Toolkit (XRI)** với hệ sự kiện UGUI, thiết kế khoảng cách đọc theo **góc nhìn**, rồi bổ sung phản hồi hover/press/confirm/disabled bằng mã C#. Cuối bài là ma trận kiểm thử thiết bị thật, hai tay, tư thế ngồi/đứng, độ tương phản và ngân sách frame XR.

Bối cảnh chính là **VR dùng OpenXR + XR Interaction Toolkit**. Những hệ AR, mixed reality, hand tracking hoặc eye-gaze có thể tái sử dụng nguyên tắc, nhưng cơ chế nhập liệu, occlusion và thông tin người dùng cho phép mỗi thiết bị khác nhau. Tên menu, package và thuộc tính trong Inspector có thể thay đổi giữa **Unity/XRI 2.x–3.x**; hãy xác nhận API và sample đi kèm phiên bản đang cài, không trộn các hướng dẫn dành cho những phiên bản khác nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **World Space UI**, **Screen Space UI**, UI gắn vào đầu và UI cố định trong thế giới VR.
2. Dựng **XR Origin**, hai **XR Ray Interactor**, line visuals, EventSystem và Canvas nhận tương tác UI.
3. Giải thích vai trò khác nhau của **Tracked Device Graphic Raycaster**, **XR UI Input Module**, **Graphic/Physics raycast** và input actions.
4. Tính kích thước vật lý và **góc nhìn** của chữ, nút và bảng từ khoảng cách thực tế trong Unity (1 unit ≈ 1 m).
5. Chọn vị trí, hướng, khoảng cách và vùng tương tác để giảm thao tác đầu/cổ không cần thiết.
6. Tạo phản hồi nhất quán cho **hover, pressed, activated, loading, disabled** và mất target.
7. Viết script dùng `IPointerEnterHandler`, `IPointerDownHandler` và `Button.onClick` mà không xử lý sự kiện hai lần.
8. Thiết kế trạng thái loading và chống bấm nút lặp khi hành động đang thực hiện.
9. Kiểm tra tính tiếp cận: hai tay, người ngồi, độ tương phản, chữ lớn, âm thanh/haptics tùy chọn.
10. Đo và sửa những lỗi thường gặp khi ray nhìn thấy nút nhưng click không hoạt động trên kính thật.

## 2. Kiến trúc: UI XR gồm những lớp nào?

### 2.1. Đường đi của một lần nhấn nút

```mermaid
flowchart LR
    A["Controller/hand input"] --> B["XR Ray Interactor"]
    B --> C["XR UI Input Module (EventSystem)"]
    C --> D["Tracked Device Graphic Raycaster"]
    D --> E["UGUI Button / IPointer events"]
    E --> F["OnClick: gameplay action"]
    F --> G["UI status + âm thanh/haptic"]
```

Trong luồng trên:

- **XR Origin**: xác định hệ tọa độ tracking của người dùng; camera HMD và controller transforms ở trong rig.
- **XR Ray Interactor**: tạo/đánh giá tia chọn; tùy phiên bản XRI và cấu hình, có thể tương tác với **Interactable 3D** và **UI**.
- **XR Interactor Line Visual** hoặc cơ chế vẽ tương đương: làm tia nhìn thấy; **tia đẹp không chứng minh UI events đã được nối đúng**.
- **EventSystem + XR UI Input Module**: biến input/raycast thành chuỗi sự kiện pointer cho hệ Unity UI.
- **Tracked Device Graphic Raycaster** trên Canvas: giúp truy vấn các Graphic UI từ thiết bị ray được XRI hỗ trợ.
- **UGUI Button**: nhận hover/press/click, thực thi `Button.onClick`.
- **Phản hồi**: màu, kích thước, chữ trạng thái, âm thanh và haptics ở lớp ứng dụng.

**Một 3D Physics Raycaster không tự thay cho raycaster UI** của World Space Canvas. Một tia đụng `BoxCollider` của bảng cũng không bảo đảm `Button.onClick` được gọi.

### 2.2. Thành phần khác nhau, lỗi cũng khác nhau

| Thành phần | Trách nhiệm | Triệu chứng khi sai |
| --- | --- | --- |
| `XR Origin` | Camera/head pose và controller poses. | Ray xuất phát sai chỗ, UI lệch so với đầu. |
| `XR Interaction Manager` | Quản lý liên hệ Interactor/Interactable trong XRI khi cần. | Tương tác đối tượng XR không được đăng ký đúng. |
| `XR Ray Interactor` | Ray 3D và khả năng tương tác UI. | Tia không chạm vào bảng hoặc không nhận UI. |
| `XR UI Input Module` | Gửi pointer events cho UGUI. | Nút không hover/click dù ray hiện. |
| `Tracked Device Graphic Raycaster` | Hit test các Graphic trên Canvas. | Ray chỉ xuyên UI, không phát UI event. |
| `Canvas (World Space)` | Hình học bảng UI trong thế giới. | Bảng không đúng vị trí/kích thước/hướng. |
| `Button/Image/TMP_Text` | Target có thể nhấn và nội dung hiển thị. | Nút bị graphic trong suốt che hoặc chữ không đọc được. |
| **Input Actions** | Point/press/select gắn thiết bị thật. | Hover được nhưng bóp cò không click. |

Trong các phiên bản XRI, tên và nơi gán **UI Press**, **Select**, **UI Interaction** hoặc **raycast mask** có thể khác. Ưu tiên prefab/sample Starter Assets của **đúng package version**, rồi kiểm tra tham chiếu trong Inspector thay vì tự chắp nối các đường dẫn action từ hướng dẫn khác đời.

## 3. Chuẩn bị project và XR rig

### 3.1. Package và thiết bị

Với một project VR 3D:

1. Cài **XR Plugin Management** và bật provider **OpenXR** cho build target có hỗ trợ.
2. Cài **XR Interaction Toolkit**, **Input System**; chọn input handling phù hợp nếu Unity hỏi.
3. Nếu dùng hướng dẫn UI bằng TextMeshPro, cài/import **TMP Essentials** nếu project chưa có.
4. Cấu hình **OpenXR interaction profiles** đúng controller/headset cần hỗ trợ; kiểm tra Android build target hoặc PCVR runtime tương ứng.
5. Import **XRI Starter Assets/Default Input Actions** hoặc sample tương thích với phiên bản đang dùng.
6. Tạo **XR Origin (Action-based hoặc tương đương)** theo menu package; có Main Camera và ray cho tay trái/phải.
7. Chạy **XR Device Simulator** trong Editor để kiểm tra flow ban đầu nếu có sample tương thích; kết quả simulator **không thay thế kiểm thử trên kính thật**.

Không giả định một nút “Trigger” trên mọi controller đều có path giống nhau. Device profiles, hand tracking, mapping và Input Actions phải được test bằng thiết bị mục tiêu.

### 3.2. Hierarchy đề xuất

```text
XRSpatialMenuLab
├── XR Origin
│   ├── Camera Offset
│   │   └── Main Camera (Tracked HMD)
│   ├── Left Controller
│   │   ├── XR Ray Interactor
│   │   └── XR Interactor Line Visual
│   └── Right Controller
│       ├── XR Ray Interactor
│       └── XR Interactor Line Visual
├── XR Interaction Manager
├── EventSystem
│   └── XR UI Input Module
└── SpatialMenuRoot
    └── MenuCanvas (Render Mode = World Space)
        ├── PanelBackground (Image)
        ├── Title (TMP_Text)
        ├── StartButton (Button + SpatialButtonFeedback)
        ├── SettingsButton (Button + SpatialButtonFeedback)
        ├── QuitButton (Button + SpatialButtonFeedback)
        └── StatusText (TMP_Text)
```

Đây là cấu trúc **minh họa**, không bắt buộc phụ thuộc cứng vào tên prefab của mọi XRI. Có project dùng ray interactor bên dưới `XR Controller (Action-based)`, project khác dùng cấu trúc `Interactor Group` hoặc hand-tracking controller. Giữ **một nguồn input/action rõ ràng** cho mỗi tay.

### 3.3. Checklist kết nối ray với UGUI

- Canvas đặt **Render Mode = World Space**.
- Canvas có **Tracked Device Graphic Raycaster** tương thích XRI.
- EventSystem dùng **XR UI Input Module** (hoặc module đa nguồn do phiên bản XRI hỗ trợ) và **không có các input module khác cùng tranh quyền phát events**.
- XR Ray Interactor của tay được bật chức năng **tương tác với UI**, nếu phiên bản có cờ riêng.
- Ray/Controller có tham chiếu input actions đúng, **UI Press** đã được enable.
- Button `interactable = true`, CanvasGroup parent không vô hiệu `interactable` hoặc `blocksRaycasts`.
- Graphic của Button thực sự nhận raycast; **Raycast Target** của Text hoặc Image chồng phía trên chỉ nên bật khi cần.
- Canvas Layer và các **blocking/occlusion masks** không loại nhầm bảng.
- Line Visual/reticle hiển thị ray hit, nhưng event **OnClick** phải được test riêng.

**Lưu ý:** `Physics Interaction Layer Mask` và UI Graphic raycast filter không phải một. Một interactor có thể chọn Grab Interactable 3D bình thường nhưng vẫn không click được Canvas vì UI module/raycaster/input action thiếu.

## 4. Đặt bảng trong không gian: không dùng pixel như mét

### 4.1. Unity scale và khoảng cách

Với một XR rig có tracking đúng, **1 Unity world unit thường được thiết kế tương ứng khoảng 1 mét** trong VR. Hãy giữ scale của XR Origin gần quy ước chuẩn, đừng thu nhỏ rig tùy ý chỉ để bảng nhìn to hơn.

Cho bài thực hành, đặt MenuCanvas:

- Khoảng **1,5 m phía trước** vị trí đầu khi bắt đầu;
- Trung tâm gần **ngang tầm mắt hoặc thấp hơn một chút**, để người dùng không phải ngửa cổ;
- Mặt trước **hướng về người dùng**, không bị lật về phía sau;
- Không quá gần near clipping plane hoặc sát mắt;
- Gắn vào **world**, tránh mặc định parent liên tục vào Main Camera khiến bảng bám đầu ở mọi chuyển động.

Khi cần menu theo người (follow), hãy tạo một hành vi **recenter có chủ đích**, hoặc menu đuổi theo với tốc độ/điều kiện chấp nhận được; không dịch chuyển bảng tức thì theo đầu mỗi frame nếu điều đó gây cảm giác UI “dán lên mặt” hoặc đe dọa sự thoải mái.

### 4.2. Dùng kích thước Canvas và localScale

Ví dụ cấu hình Canvas:

```text
Canvas Render Mode: World Space
RectTransform Width  = 720 UI units
RectTransform Height = 420 UI units
Transform Local Scale = (0.001, 0.001, 0.001)
Parent scale = (1, 1, 1)
Distance from HMD ≈ 1.5 m
```

Khi không có scale cha khác hoặc CanvasScaler gây thay đổi ngoài dự tính:

- **Bề rộng vật lý ≈ 720 × 0,001 = 0,72 m**.
- **Chiều cao vật lý ≈ 420 × 0,001 = 0,42 m**.
- Một target cao **72 UI units ≈ 0,072 m = 7,2 cm**.
- Gap **18 UI units ≈ 1,8 cm**.

**Điều quan trọng:** TMP `fontSize = 30` không tương đương chính xác “ký tự cao 30 mm”. Font glyph height, line height, font asset, scaling và actual rendered bounds khác nhau. Khi kiểm tra khả năng đọc, hãy đo/quan sát **glyph thực tế trên thiết bị**, không chỉ con số font size trong Inspector.

### 4.3. Tính góc nhìn của chữ và nút

Với vật cao \(h\) mét, cách mắt \(d\) mét, kích thước góc theo phương tương ứng:

\[
\theta=2\arctan\left(\frac{h}{2d}\right)
\]

Trong đó \(\theta\) đổi từ radian sang **độ** khi cần. Với \(d=1,5\text{ m}\):

| Đối tượng | Chiều cao vật lý | Góc nhìn xấp xỉ |
| --- | ---: | ---: |
| Glyph thực cao 0,015 m | 1,5 cm | 0,57° |
| Glyph thực cao 0,025 m | 2,5 cm | 0,95° |
| Nút cao 0,072 m | 7,2 cm | 2,75° |
| Toàn bảng cao 0,42 m | 42 cm | 15,94° |

Bề rộng 0,72 m ở 1,5 m tạo góc rộng:

\[
2\arctan(0,36/1,5)\approx 26,99^\circ.
\]

Các số trên là **ví dụ hình học**, không phải chuẩn accessibility bắt buộc. Góc nhìn thoải mái còn phụ thuộc headset resolution, optics, IPD, độ sắc nét góc ngoài, thị lực và font. **Độ lớn chữ phải được kiểm tra trên kính thật** với nhóm người dùng mục tiêu; khoảng cách 1,5 m và kích thước glyph 2,5 cm là một điểm bắt đầu để thử nghiệm, không phải quy tắc tuyệt đối.

### 4.4. Nếu kéo bảng từ 1,5 m ra 2,0 m?

Với cùng glyph cao 2,5 cm:

\[
\theta_{1,5}\approx 0,95^\circ,\qquad
\theta_{2,0}\approx 0,72^\circ.
\]

Chữ trông nhỏ hơn về góc. Nếu cần giữ góc nhìn gần như không đổi khi thay khoảng cách từ 1,5 m lên 2,0 m, kích thước vật lý nên tăng xấp xỉ theo tỷ lệ \(2,0/1,5\approx1,33\) với vật nhỏ và góc nhỏ.

**Không giải quyết chữ quá nhỏ bằng cách đặt bảng sát mắt**. Tăng kích thước glyph/target, thay bố cục hoặc cung cấp tùy chọn chữ lớn thường tốt hơn.

## 5. Thiết kế khả năng đọc: typography, chiều sâu và ánh sáng

### 5.1. Bố cục hướng tới việc chọn nhanh

Với bảng 720 × 420 UI units:

- Title: “Chọn chế độ” ở phần trên, ít hơn một dòng nếu có thể.
- Ba nút chính xếp **dọc hoặc theo lưới rõ**; mỗi nút có vùng chạm tối thiểu được kiểm nghiệm, chẳng hạn cao 72 UI units ở scale 0,001 của demo.
- Khoảng cách nút đủ tránh ray jitter đưa con trỏ qua nút kề bên.
- Status nằm dưới các nút, không chồng lên vùng nhấn.
- Nút quan trọng ở gần giữa vùng người dùng nhìn thẳng, không bắt họ xoay đầu quá lớn.
- Bảng nên có **tương phản nền/chữ** ổn định trong cả cảnh tối và cảnh có lighting gắt.

**Không đặt một đoạn hướng dẫn dài vào một bức tường đầy chữ nhỏ** nếu nội dung có thể chia thành các bước và chuyển trang. Trong XR, độ sắc nét chữ thay đổi theo vị trí trên thấu kính, khoảng cách và tư thế đầu.

### 5.2. World-space UI và ánh sáng 3D

UGUI thường được vẽ bằng UI shaders, có thể không chịu ánh sáng vật lý như mesh trong scene. Tuy nhiên người dùng nhìn bảng trong bối cảnh 3D, nơi độ sáng và màu sắc xung quanh ảnh hưởng **cảm nhận tương phản**.

- Dùng nền tách nội dung khỏi môi trường sau bảng.
- Tránh chữ trắng trên vùng sáng hoặc text trong suốt trên VFX nhấp nháy.
- Kiểm tra vật liệu/alpha, **stereo rendering** và chất lượng text trên headset.
- Nếu dùng **passthrough/MR**, môi trường vật lý sau bảng có thể thay đổi nhanh theo ánh sáng ngoài đời: tăng khả năng đọc bằng background panel rõ thay vì dựa vào một màu cố định mỏng.
- Không sử dụng chỉ **màu đỏ/xanh** để báo lỗi/thành công; thêm chữ hoặc biểu tượng.

### 5.3. Occlusion: phải thống nhất hình và tương tác

Nếu một vật 3D nằm trước bảng:

- Người dùng cần nhìn thấy **tại sao ray bị chặn** nếu thiết kế cho vật ấy cản UI.
- Nếu ray xuyên vật thể nhìn thấy rõ để bấm nút phía sau, hành vi có thể gây ngạc nhiên.
- Nếu một Graphic trong suốt lớn che toàn Canvas, ray có thể trúng Graphic này trước Button.
- Những lựa chọn **Blocking Objects/Blocking Mask** của raycaster và ray interactor cần được cấu hình theo phiên bản package, không mặc định mọi vật 3D đều block UI.

**Kiểm tra đồng thời visual occlusion và input occlusion**. Một nút ẩn sau tường nhưng vẫn có thể bấm từ xa là bug UX và đôi khi là vấn đề gameplay.

## 6. XR ray: nhắm, hover, press và click là các sự kiện khác nhau

### 6.1. Vòng đời tương tác

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Hover: Ray vào nút
    Hover --> Pressed: UI press down
    Pressed --> Activated: UI click hợp lệ
    Pressed --> Idle: Ray rời / cancel
    Activated --> Loading: Action bất đồng bộ
    Loading --> Success: Action hoàn tất
    Loading --> Error: Action thất bại
    Success --> Idle: Quay về menu
    Error --> Hover: Có thể thử lại
    Hover --> Idle: Ray rời
```

Mỗi bước cần feedback rõ ràng:

| State | Visual gợi ý | Âm thanh/haptics | Mục tiêu |
| --- | --- | --- | --- |
| **Idle** | Nền bình thường, chữ đủ tương phản. | Không. | Nhìn rõ target. |
| **Hover** | Viền/nền sáng và reticle thay đổi. | Tick rất nhẹ nếu phù hợp, tránh lặp mỗi frame. | Biết ray đang chỉ đúng nút. |
| **Pressed** | Nút nhấn chìm/scale giảm nhẹ. | Impulse ngắn nếu thiết bị hỗ trợ. | Cảm giác có lực xác nhận. |
| **Activated** | Xác nhận trong nháy mắt; status chuyển. | Một click sound. | Biết lệnh đã được nhận. |
| **Loading** | Nút tạm khóa, có status/progress. | Không lặp haptic liên tục. | Ngăn bấm trùng và giảm bất định. |
| **Disabled** | Mờ vừa phải + chữ lý do (nếu cần). | Không. | Biết không thể dùng ngay. |
| **Error** | Thông báo ngắn, nút Retry khi phù hợp. | Âm thanh tùy chọn, không gây hoảng. | Có đường phục hồi. |

**`PointerDown` không đồng nghĩa với `Button.onClick`.** Người dùng có thể nhấn rồi kéo tia ra ngoài target trước khi thả; UI Button có thể không phát click tùy event handling. Vì vậy thực thi hành động nghiệp vụ ở **`Button.onClick`**, không thực thi ở cả `OnPointerDown` và `OnPointerClick` cùng lúc.

### 6.2. Hai tay và nhiều con trỏ

Nếu hai controller cùng hover một Button, có thể nhận hai `PointerEnter` với các `pointerId` khác nhau. Khi tay trái rời nhưng tay phải vẫn nhắm, **không nên xóa highlight ngay**. Một triển khai robust có thể lưu tập pointer IDs đang hover/press. Nếu controller disconnect hoặc UI bị tắt, xóa trạng thái để nút không “kẹt” ở pressed.

Với hand tracking, cần xác định rõ **ray select** và **pinch/press** đến từ action nào. Nếu dùng cả direct poke và far ray, tránh việc một thao tác tạo **hai click** do nhiều interactor cùng gửi sự kiện tới một nút.

## 7. Script 1 — phản hồi cho Button dùng XR pointer events

Tạo `Assets/Scripts/XR/SpatialButtonFeedback.cs`. Script dùng **Unity UI EventSystems**, không gọi trực tiếp API XRI, nên chạy được với **chuột trong Editor** để kiểm tra event và cũng nhận UI events từ XR ray **khi EventSystem/XR UI Input Module được nối đúng**.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

[RequireComponent(typeof(RectTransform))]
public sealed class SpatialButtonFeedback : MonoBehaviour,
    IPointerEnterHandler, IPointerExitHandler,
    IPointerDownHandler, IPointerUpHandler,
    ISelectHandler, IDeselectHandler
{
    [Header("References")]
    [SerializeField] private Button button;
    [SerializeField] private Image background;
    [SerializeField] private AudioSource audioSource;
    [SerializeField] private AudioClip confirmClip;

    [Header("Visual states")]
    [SerializeField] private Color idle = Color.white;
    [SerializeField] private Color hover =
        new Color(0.45f, 0.85f, 1f, 1f);
    [SerializeField] private Color pressed =
        new Color(0.15f, 0.65f, 0.95f, 1f);
    [SerializeField] private Color disabled =
        new Color(0.55f, 0.55f, 0.55f, 0.8f);

    [SerializeField, Range(0.9f, 1.1f)]
    private float hoverScale = 1.035f;

    [SerializeField, Range(0.9f, 1.1f)]
    private float pressScale = 0.97f;

    [SerializeField, Min(1f)]
    private float responseSpeed = 16f;

    private readonly HashSet<int> hoveredPointers =
        new HashSet<int>();

    private readonly HashSet<int> pressedPointers =
        new HashSet<int>();

    private RectTransform rect;
    private Vector3 originalScale;
    private bool keyboardSelected;
    private float pulseUntil;

    private void Awake()
    {
        rect = GetComponent<RectTransform>();

        if (button == null)
            button = GetComponent<Button>();

        if (background == null)
            background = GetComponent<Image>();

        originalScale = rect.localScale;
    }

    private void OnEnable()
    {
        if (button != null)
            button.onClick.AddListener(HandleActivated);
    }

    private void OnDisable()
    {
        if (button != null)
            button.onClick.RemoveListener(HandleActivated);

        hoveredPointers.Clear();
        pressedPointers.Clear();
        keyboardSelected = false;
        pulseUntil = 0f;

        if (rect != null)
            rect.localScale = originalScale;

        if (background != null)
            background.color = idle;
    }

    private bool CanInteract()
    {
        return button != null && button.IsInteractable();
    }

    public void OnPointerEnter(PointerEventData eventData)
    {
        if (CanInteract())
            hoveredPointers.Add(eventData.pointerId);
    }

    public void OnPointerExit(PointerEventData eventData)
    {
        hoveredPointers.Remove(eventData.pointerId);
        pressedPointers.Remove(eventData.pointerId);
    }

    public void OnPointerDown(PointerEventData eventData)
    {
        if (CanInteract())
            pressedPointers.Add(eventData.pointerId);
    }

    public void OnPointerUp(PointerEventData eventData)
    {
        pressedPointers.Remove(eventData.pointerId);
    }

    public void OnSelect(BaseEventData eventData)
    {
        keyboardSelected = true;
    }

    public void OnDeselect(BaseEventData eventData)
    {
        keyboardSelected = false;
    }

    private void HandleActivated()
    {
        // Chỉ phản hồi, KHÔNG gọi action gameplay lần hai.
        pulseUntil = Time.unscaledTime + 0.12f;

        if (audioSource != null && confirmClip != null)
            audioSource.PlayOneShot(confirmClip);
    }

    private void Update()
    {
        if (rect == null || background == null)
            return;

        Color targetColor = idle;
        float targetScale = 1f;

        if (!CanInteract())
        {
            targetColor = disabled;
        }
        else if (pressedPointers.Count > 0 ||
                 Time.unscaledTime < pulseUntil)
        {
            targetColor = pressed;
            targetScale = pressScale;
        }
        else if (hoveredPointers.Count > 0 || keyboardSelected)
        {
            targetColor = hover;
            targetScale = hoverScale;
        }

        // Exponential smoothing không phụ thuộc trực tiếp FPS.
        float blend = 1f - Mathf.Exp(
            -responseSpeed * Time.unscaledDeltaTime
        );

        background.color = Color.Lerp(
            background.color, targetColor, blend
        );

        rect.localScale = Vector3.Lerp(
            rect.localScale,
            originalScale * targetScale,
            blend
        );
    }

    private void OnApplicationPause(bool paused)
    {
        if (!paused)
            return;

        // Tránh feedback bị kẹt sau khi controller/app resume.
        hoveredPointers.Clear();
        pressedPointers.Clear();
        keyboardSelected = false;
        pulseUntil = 0f;
    }
}
```

### 7.1. Nối script vào UI

1. Gắn `SpatialButtonFeedback` lên **mỗi GameObject có Button**.
2. Gán `Button` và `Image` của chính nút; nếu ở cùng object, script tự lấy bằng `GetComponent` khi chưa gán.
3. Với Button `Transition`, chọn **None** trong demo để `Button` không đồng thời tự tint cùng `Image` mà script đang điều khiển.
4. Đặt các màu sao cho chữ luôn có tương phản; có thể thay màu bằng viền/biểu tượng nếu khả năng đọc đòi hỏi.
5. `hoverScale = 1.035` và `pressScale = 0.97` là chuyển động rất nhỏ. Nếu muốn giảm hiệu ứng chuyển động, đặt cả hai về **1.0**; việc tô màu vẫn hoạt động.
6. Nếu dùng tiếng xác nhận, gán `AudioSource` và `confirmClip`. Với XR audio, thử vị trí phát/volume tránh âm thanh bất ngờ sát tai.
7. Không nối hàm game action vào `OnPointerDown`. Nối vào **Button → On Click ()** theo cách Unity UI thông thường.

### 7.2. Vì sao dùng HashSet pointer IDs?

Mỗi pointer đang hover/press được đếm độc lập. Khi một ray rời nút, script chỉ xóa ID của ray đó, vẫn giữ highlight nếu ray khác đang nhắm vào. Điều này quan trọng với hai tay hoặc khi người dùng chuyển giữa controller và UI navigation.

Script vẫn chỉ là **phản hồi UI**; XRI/Input Module chịu trách nhiệm thực tế về pointer lifecycle. Nếu thiết bị ngắt và UI module không gửi `PointerExit`, trạng thái hover có thể còn tới khi module cập nhật hoặc object bị disable/pause. Với sản phẩm nhiều thiết bị, kiểm thử callback disconnect và thêm cơ chế reset từ hệ input khi cần.

### 7.3. Đừng để phản hồi cản hit test

Script chỉ thay `Image.color` và `RectTransform.localScale` nhẹ. Trong bố cục quá sát nhau, scale hover có thể làm Graphic chồng target bên cạnh. Bởi vậy cần **padding đủ** và tránh scale > 1.1 cho menu lựa chọn bằng ray.

Không để một **TextMeshProUGUI** hoặc Image toàn bảng có `Raycast Target=true` nằm phía trước Button nếu nó vô tình chiếm pointer hit. Graphic không có nhiệm vụ tương tác nên tắt Raycast Target.

### 7.4. Haptics đặt ở đâu?

Khi controller hỗ trợ haptic, bạn có thể cấu hình **Haptic Impulse Player**, haptic feedback của interactor hoặc adapter tương ứng phiên bản XRI. Hãy phát **một xung ngắn** ở đúng sự kiện hover-enter hoặc click/confirm, không gọi haptic mỗi `Update`.

Haptics không có sẵn với mọi tay ảo, hand-tracking hoặc controller; UI phải hoàn chỉnh với **visual/text**, âm thanh/haptics chỉ hỗ trợ thêm. Tránh gọi API haptic cũ từ XRI 2.x vào project XRI 3.x khi package đã thay đổi cách cấu hình.

## 8. Script 2 — kiểm tra khoảng cách đọc khi phát triển

Bạn cần một cách nhắc nhóm thiết kế khi Canvas quá gần/quá xa so với vùng **đã chọn để thử nghiệm**. Script sau lấy khoảng cách giữa **HMD camera** và **tâm bảng**, hiển thị trạng thái kiểm tra trên `TMP_Text`. Nó **không** thay thế đánh giá kích thước góc thực tế từng chữ và nút.

Tạo `Assets/Scripts/XR/SpatialReadDistanceGuide.cs`:

```csharp
using TMPro;
using UnityEngine;

public sealed class SpatialReadDistanceGuide : MonoBehaviour
{
    [SerializeField] private Transform hmdCamera;
    [SerializeField] private RectTransform panelRect;
    [SerializeField] private TMP_Text diagnosticText;

    [Header("Vùng thử nghiệm, không phải tiêu chuẩn XR")]
    [SerializeField, Min(0.2f)]
    private float nearMeters = 1.2f;

    [SerializeField, Min(0.3f)]
    private float farMeters = 2.0f;

    [SerializeField, Min(0.05f)]
    private float sampleInterval = 0.25f;

    private enum DistanceBand
    {
        Unknown,
        TooNear,
        WithinRange,
        TooFar
    }

    private DistanceBand previous = DistanceBand.Unknown;
    private float nextSampleTime;

    private void Update()
    {
        if (hmdCamera == null || panelRect == null ||
            diagnosticText == null)
            return;

        if (Time.unscaledTime < nextSampleTime)
            return;

        nextSampleTime =
            Time.unscaledTime + sampleInterval;

        // Center-to-head: không phải khoảng cách tới từng chữ.
        float distance = Vector3.Distance(
            hmdCamera.position, panelRect.position
        );

        float minimum = Mathf.Min(nearMeters, farMeters);
        float maximum = Mathf.Max(nearMeters, farMeters);

        DistanceBand band =
            distance < minimum
                ? DistanceBand.TooNear
                : distance > maximum
                    ? DistanceBand.TooFar
                    : DistanceBand.WithinRange;

        // Chỉ đổi text khi đi sang vùng khác,
        // không format số/memory allocation mỗi frame.
        if (band == previous)
            return;

        previous = band;

        switch (band)
        {
            case DistanceBand.TooNear:
                diagnosticText.text =
                    "Bảng gần hơn vùng thử nghiệm.";
                break;

            case DistanceBand.TooFar:
                diagnosticText.text =
                    "Bảng xa hơn vùng thử nghiệm.";
                break;

            default:
                diagnosticText.text =
                    "Khoảng cách trong vùng thử nghiệm.";
                break;
        }
    }
}
```

### 8.1. Cách dùng và giới hạn

- Gắn script lên `SpatialMenuRoot`; kéo **Main Camera (HMD)**, **MenuCanvas RectTransform** và một TMP_Text debug vào Inspector.
- Dùng khoảng **1,2–2,0 m** như **dải thử nghiệm của bài**, không tuyên bố đây là khoảng cách bắt buộc của mọi headset.
- Script **không tự di chuyển** Canvas hoặc đầu người, không làm menu giật khi người dùng bước tới/lùi.
- Với panel rất rộng, khoảng cách từ HMD đến **mỗi nút ở góc bảng** có thể khác đáng kể khoảng cách đến tâm. Kiểm tra góc nhìn và khả năng đọc ở tất cả target.
- Trạng thái `TooFar` không phải lỗi bắt buộc: bảng có thể vẫn đọc tốt nếu font và vật lý được thiết kế lớn hơn.
- Trong bản phát hành, nếu muốn có tính năng hỗ trợ thật, cung cấp **tùy chọn phóng chữ/đổi vị trí bảng** do người dùng kiểm soát; đừng buộc họ di chuyển thân người đến gần.
- Text cảnh báo nằm chính trên bảng quá xa cũng có thể **không đọc được**. Script chủ yếu dành cho công cụ thử nghiệm/QA; không dùng nó làm cơ chế accessibility duy nhất.

## 9. Script 3 — xác nhận hành động, loading và chống click lặp

Phản hồi màu sắc của nút chỉ xác nhận **input đã được nhận**, không cho biết công việc **đã hoàn thành**. Một nút Bắt đầu có thể cần load scene, khởi tạo XR content hoặc chờ xác nhận quyền truy cập. Nếu không khóa trạng thái, người dùng bóp cò liên tiếp có thể tạo nhiều yêu cầu.

Ví dụ sau là **mô phỏng một công việc tốn thời gian**, không thực sự tải scene hay khởi tạo hệ XR. Tạo `Assets/Scripts/XR/SpatialMenuActionDemo.cs`:

```csharp
using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class SpatialMenuActionDemo : MonoBehaviour
{
    [SerializeField] private Button startButton;
    [SerializeField] private TMP_Text statusText;

    [SerializeField, Min(0.1f)]
    private float demoDurationSeconds = 1.5f;

    private bool busy;

    public void OnStartClicked()
    {
        if (busy || startButton == null)
            return;

        StartCoroutine(RunDemo());
    }

    private IEnumerator RunDemo()
    {
        busy = true;
        startButton.interactable = false;

        if (statusText != null)
            statusText.text = "Đang chuẩn bị...";

        // Demo dùng realtime để không phụ thuộc Time.timeScale.
        yield return new WaitForSecondsRealtime(
            demoDurationSeconds
        );

        if (statusText != null)
            statusText.text = "Đã sẵn sàng.";

        startButton.interactable = true;
        busy = false;
    }

    private void OnDisable()
    {
        // Dọn trạng thái UI nếu menu bị tắt giữa công việc.
        StopAllCoroutines();
        busy = false;

        if (startButton != null)
            startButton.interactable = true;
    }
}
```

### 9.1. Nối sự kiện chính xác

1. Gắn `SpatialMenuActionDemo` trên `SpatialMenuRoot` hoặc GameObject controller riêng.
2. Gán Start Button và StatusText.
3. Trong `StartButton → On Click ()`, nối **duy nhất action nghiệp vụ** `SpatialMenuActionDemo.OnStartClicked()`.
4. `SpatialButtonFeedback` cũng tự đăng ký một listener để **phát click sound/cập nhật visual**, không gọi action lần hai.
5. Nhấn bằng ray: Button phản hồi, status chuyển sang “Đang chuẩn bị…” và nút bị khóa cho tới khi demo xong.
6. Nhấn liên tục trong lúc Loading: không tạo coroutine thứ hai vì `busy` và `interactable=false`.

Trong game thật, thay `WaitForSecondsRealtime` bằng **coroutine/async operation thực**, và sử dụng kết quả thành công/thất bại được báo bởi hệ scene/network. Khi bị tắt menu, cần quy tắc **cancel/cleanup** phù hợp với công việc đó; `StopAllCoroutines` trong demo **không** tự hủy mọi network request hay scene load đã bắt đầu ở nơi khác.

### 9.2. Tránh phản hồi giả

Nếu hành động thất bại:

- Hiển thị **“Không thể mở cảnh, thử lại”** hoặc lý do phù hợp, không giữ “Đã sẵn sàng”.
- Cho phép retry nếu lỗi có thể phục hồi, hoặc đưa người dùng về menu.
- Không phát cùng hiệu ứng “thành công” khi server từ chối hoặc khi loading bị cancel.
- Trạng thái Disabled cần có lý do: “Chưa kết nối” tốt hơn một nút chỉ xám đi.
- Không log thông tin cá nhân, token hoặc dữ liệu cảm biến nhạy cảm trong thông báo UI.

**Một lần click hợp lệ chỉ tạo một hành động**. Sự kiện hover/press/activated và kết quả action nên được phân biệt ở UI lẫn hệ thống telemetry.

## 10. Quy trình thực hành đầy đủ

### 10.1. Dựng scene

1. Tạo `XRSpatialMenuLab`, xác nhận OpenXR/XRI/Input System hoạt động trên build target.
2. Thêm XR Origin, camera HMD và hai ray interactor theo prefab/sample **đúng XRI version**.
3. Thêm một EventSystem; bảo đảm module UI XR là module xử lý phù hợp.
4. Tạo World Space Canvas ở trước người chơi, gần tầm mắt, không gắn trực tiếp theo Main Camera.
5. Đặt RectTransform 720 × 420, scale (0,001; 0,001; 0,001) và root identity như mục 4.
6. Thêm Tracked Device Graphic Raycaster.
7. Tạo panel nền và Title. Tắt Raycast Target cho Graphic chỉ trang trí.
8. Tạo ba Button với target đủ rộng; TextMeshPro ở giữa nút.
9. Gắn `SpatialButtonFeedback` lên từng Button, chỉnh màu và âm thanh tùy chọn.
10. Gắn `SpatialReadDistanceGuide` vào root, dùng TMP_Text riêng cho lời nhắc QA.
11. Gắn `SpatialMenuActionDemo` và nối **StartButton.OnClick**.
12. Cấu hình input actions: controller ray/aim, UI Press, kích hoạt UI interaction.
13. Chạy Editor/simulator: hover → press → loading; sau đó build vào headset thật.

### 10.2. Test một người chơi với hai controller

Thực hiện theo thứ tự:

- Đưa ray tay phải vào StartButton: reticle và nút cùng phản hồi hover.
- Nhấn UI Press: nút chuyển pressed, **chỉ một click** được phát.
- Nhả/đưa ray ra ngoài: pressed/hover được dọn đúng.
- Dùng tay trái ngắm cùng nút trong khi tay phải rời: hover vẫn còn nếu ray trái vẫn trúng.
- Nhấn liên tục lúc Loading: chỉ một action.
- Chuyển nút thành `interactable=false`: không thể click, trạng thái Disabled rõ.
- Tắt menu/đặt app vào pause rồi mở lại: nút không mắc kẹt trong pressed.
- Đứng/ngồi, dịch trái/phải, quay đầu: bảng vẫn đọc và dễ tiếp cận.

### 10.3. Test bằng chuột không đủ

Trong Editor, `IPointerEnterHandler` và `Button.onClick` có thể hoạt động tốt với mouse. Điều đó **không chứng minh** OpenXR controller được ánh xạ đúng, `XR Ray Interactor` gửi UI events, raycaster hoạt động trong stereo render hay haptics được hỗ trợ.

Bắt buộc kiểm tra ít nhất một **thiết bị XR thật** với controller/hand profile mục tiêu. Nếu dự án hỗ trợ nhiều headset, lập ma trận cho từng kiểu nhập liệu quan trọng.

## 11. Kiểm thử khả năng đọc và tính tiếp cận

### 11.1. Ma trận khoảng cách

| Khoảng cách mắt → bảng | Kiểm tra chính | Kết quả cần ghi |
| --- | --- | --- |
| **0,8 m** | Bảng có quá gần, phải đảo mắt/đầu quá nhiều không? | Độ thoải mái và near clipping. |
| **1,2 m** | Glyph, viền nút, spacing có dễ phân biệt? | Tỉ lệ đọc đúng và misclick. |
| **1,5 m** | Vùng đề xuất ban đầu của demo. | Thời gian chọn nút và tỉ lệ sai. |
| **2,0 m** | Text còn rõ, ray có bị jitter khó nhắm không? | Misclick và nhu cầu chữ lớn. |
| **2,5 m** | Trường hợp bảng xa ngoài vùng thử nghiệm. | Cần phóng to hay chuyển vị trí? |

Đừng chỉ hỏi “có nhìn thấy chữ không?”; hỏi người dùng có **đọc chính xác nội dung, xác định target và hoàn thành tác vụ** mà không phải nheo mắt hoặc đổi tư thế quá mức không.

### 11.2. Các nhóm cần kiểm tra

- **Ngồi và đứng:** menu có ở vùng với tới/nhìn thoải mái? Bảng cần tùy chọn recenter khi người dùng đổi tư thế.
- **Thuận tay trái và phải:** hai ray có hành vi tương đương; không bắt dùng một tay duy nhất nếu không có lý do.
- **Thị lực và khả năng đọc:** cỡ chữ có thể tăng; font dễ đọc, không dùng quá nhiều hàng chữ nhỏ.
- **Màu sắc:** tín hiệu hover/disabled/error có thêm icon/chữ/hình học, không chỉ dựa vào hue.
- **Nghe/haptic:** âm thanh/haptic là kênh bổ sung, không phải cách duy nhất báo action thành công.
- **Tính ổn định:** tránh nhấp nháy/pulse mạnh, ray jitter, parallax UI khó chịu và chuyển bảng đột ngột.
- **Input thay thế:** nếu hỗ trợ gamepad, gaze, pinch hoặc direct poke, cần giao diện event nhất quán nhưng **không tự click khi chỉ nhìn** trừ khi có chế độ dwell được thiết kế và người dùng chọn.

### 11.3. Đo khả năng sử dụng

Với một tác vụ “chọn Start, rồi quay lại Settings”:

- **Thời gian hoàn thành** từ lúc menu xuất hiện.
- **Tỉ lệ chọn sai** hoặc click nhầm nút.
- **Số lần phải điều chỉnh đầu/cổ/tay** bất thường.
- **Tỉ lệ nhận biết phản hồi** khi hover, click, loading và lỗi.
- **Mức độ thoải mái tự báo cáo** sau phiên dùng.
- **Tỉ lệ hoàn tất trên từng thiết bị/input modality**.

Đây là dữ liệu UX, bổ sung cho frame time. Một menu có UI CPU time thấp nhưng người dùng nhấn sai 20% số lần vẫn cần sửa.

## 12. Hiệu năng XR: giao diện cũng có ngân sách

### 12.1. Ngân sách frame của headset

Ở headset có refresh rate:

| Tần số | Ngân sách lý thuyết mỗi frame |
| --- | ---: |
| 72 Hz | 13,89 ms |
| 80 Hz | 12,50 ms |
| 90 Hz | 11,11 ms |
| 120 Hz | 8,33 ms |

Đây là ngân sách frame lý thuyết cho **cả trải nghiệm stereo/frame**, không phải mỗi mắt được cộng thêm một ngân sách giống hệt. Compositor, reprojection, GPU timing và các kỹ thuật nền tảng có thể thay đổi cách tính hiệu năng thực tế. Đo trên headset bằng Unity Profiler và **công cụ XR runtime/vendor phù hợp**, không chỉ dựa vào Editor Game view.

### 12.2. UI có thể gây tốn CPU/GPU như thế nào?

| Nguồn chi phí | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| **Canvas rebuild/layout** | Thay text và layout quá thường xuyên. | Chỉ cập nhật khi state thay đổi; tránh rebuild cả Canvas lớn. |
| **Raycast UI quá rộng/nhiều Graphic** | UI raycasting tăng thời gian CPU. | Tắt Raycast Target trên Graphic trang trí; phân tách Canvas theo chức năng. |
| **TextMeshPro atlas/material** | First-use hitch hoặc nhiều font/material variants. | Warm-up/atlas theo nhu cầu, giảm đổi material không cần. |
| **World Space Canvas overdraw** | Nhiều lớp bán trong suốt phủ màn hình. | Giảm các panel transparent chồng nhau; xem GPU/frame debugging. |
| **Stereo shader/pipeline** | Một shader chỉ đúng một mắt hoặc có artifact. | Dùng shader/UI rendering tương thích stereo mode đang cấu hình. |
| **Ray/line/reticle effects** | Line quá dày, nhiều particle phản hồi. | Giữ feedback nhẹ, không spam visual/haptic mỗi frame. |
| **GC allocations** | Text format/log trong mỗi Update. | Cập nhật theo sự kiện hoặc chu kỳ thấp; profiler GC.Alloc. |

Script `SpatialButtonFeedback` dùng `Color.Lerp` và `Vector3.Lerp` không tạo mảng/list mỗi frame. `SpatialReadDistanceGuide` chỉ đổi text khi đổi dải khoảng cách. `SpatialMenuActionDemo` không tạo coroutine từ mỗi frame mà chỉ khi người dùng click. Vẫn cần **đo thật**, đặc biệt khi có nhiều menu đồng thời hoặc heavy UI animation.

### 12.3. Các chỉ số nên lưu

- **Frame p50/p95**, CPU Main/Render Thread và GPU time khi hỗ trợ.
- **UI/Canvas rebuild**, GC.Alloc, raycasting sample khi xem được.
- **Reticle-to-hover latency** và click feedback delay qua test thực tế.
- **Dropped frames/reprojection** theo thống kê XR runtime/vendor.
- **Missed clicks** trên controller/hand tracking của từng headset.
- **Chất lượng chữ** ở render scale, anti-aliasing và headset lens thật.

Một UI chạy 90 Hz nhưng ray hover xuất hiện muộn hoặc sai target có thể gây cảm giác “lag” dù CPU time thấp. Kiểm tra input mapping, raycast và sự đồng bộ giữa input/visual trước khi chỉ tăng hiệu ứng animation.

## 13. Troubleshooting: ray nhìn thấy nhưng nút không click

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Ray hiện nhưng không hover Button | Thiếu Tracked Device Graphic Raycaster hoặc XR UI Input Module. | Kiểm tra Canvas/EventSystem/XRI package tương thích. |
| Hover được nhưng bóp cò không click | UI Press action chưa gán/bật; Select action đang phục vụ tương tác 3D. | Kiểm tra action map/controller binding và click bằng device thật. |
| Chuột click được, VR ray không | Editor pointer hoạt động nhưng interactor UI wiring sai. | Kiểm tra XR Ray Interactor UI interaction và XRUIInputModule. |
| Ray đi xuyên bảng | Canvas world-space sai, layer/blocking mask hoặc Graphic không raycastable. | Kiểm tra Canvas, Button/Image Raycast Target, event camera theo version. |
| Nút bên dưới không được chọn | Một Image/TMP_Text trong suốt nằm phía trên và nhận raycast. | Tắt Raycast Target của graphic trang trí. |
| Hai click cho một lần bóp cò | Hai input modules, nhiều interactors hoặc callback nghiệp vụ được nối đôi. | Giữ một luồng UI event; action chỉ trong Button.onClick. |
| Hover mất khi tay trái rời dù tay phải còn | Chỉ lưu bool hover toàn cục. | Theo dõi nhiều pointerId như trong `SpatialButtonFeedback`. |
| Nút ở trạng thái pressed mãi | Controller disconnect/pause, event up/exit bị mất. | Reset khi disable/pause/disconnect, kiểm thử lifecycle. |
| Line reticle không chạm đúng Button | Raycast blocker, ray length, camera/controller orientation khác. | Đo visual ray và hit target độc lập, kiểm tra layer/UI mask. |
| Bảng chữ mờ | Glyph quá nhỏ theo góc, render scale thấp hoặc font asset/shader không phù hợp. | Đo kích thước thực, tăng font/physical size và test headset. |
| Bảng chỉ đọc được khi cúi đầu | Placement quá thấp/cao hoặc ở mép lens. | Đặt gần vùng nhìn thoải mái, cho phép recenter. |
| Nhấn xong không biết đang tải | Chỉ đổi màu hover nhưng không có action state. | Có StatusText, disabled/loading, success/error rõ ràng. |
| Menu nhấp nháy khi quay đầu | Panel bám head mỗi frame, smoothing/rotation sai. | Dùng world-locked hoặc chế độ recenter có chủ đích. |
| UI xuyên qua tường vẫn click được | Occlusion render và UI raycast không thống nhất. | Cấu hình blocking object/mask và xử lý thứ tự hit. |
| Hand tracking hoạt động không ổn | Pinch threshold, hand ray và direct poke cùng tranh sự kiện. | Chọn rõ modality, debug action/press events, test device. |
| Một mắt hiển thị UI sai | Shader/Canvas material không tương thích stereo rendering mode. | Kiểm tra OpenXR render mode và shader stereo compatible. |
| Input vẫn chọn nút sau khi menu đóng | CanvasGroup không chặn ray, EventSystem selection còn tồn tại. | Set blocksRaycasts=false khi ẩn; dọn selection/focus theo flow. |

### 13.1. Trình tự chẩn đoán nhanh

1. **Ray có đúng vị trí và chỉ vào bảng?** Nếu không, kiểm tra XR Origin/controller poses/line visual.
2. **Canvas có World Space và Tracked Device Graphic Raycaster?**
3. **EventSystem có đúng XR UI Input Module và không có module gây xung đột?**
4. **Button có Interactable + Graphic Raycast Target và không bị overlay che?**
5. **Hover có nhận nhưng click không?** Kiểm tra **UI Press action** và binding trên controller thật.
6. **Click đã tới Button nhưng action không chạy?** Kiểm tra `Button.onClick` và trạng thái `busy`.
7. **Lỗi chỉ trên thiết bị thật?** Kiểm tra OpenXR interaction profile, graphics/stereo, app permissions và logs.
8. **Lỗi chỉ sau pause/recenter?** Kiểm tra reset state và Input Actions khi XR session đổi trạng thái.

Đừng bắt đầu bằng thay hết package/config một lúc. Cô lập từng lớp để biết ray, event, action hay UI feedback là nguyên nhân.

## 14. Bài tập tự luyện

### Bài 1 — Kích thước góc

Một nhãn trên bảng XR có glyph vật lý cao **0,020 m** và cách HMD **1,5 m**. Tính góc nhìn xấp xỉ. Nếu vẫn giữ glyph đó nhưng đặt bảng cách **2,0 m**, góc có tăng hay giảm? Vì sao không nên kết luận chỉ từ TMP font size?

### Bài 2 — Chọn cấu hình raycaster

Scene có XR Ray Interactor và Canvas World Space. Người dùng nhìn thấy line reticle trên panel, nhưng không có `OnPointerEnter` và `Button.onClick`. Hãy liệt kê bốn nơi cần kiểm tra theo đúng vai trò của chúng.

### Bài 3 — Nhiều pointer

Hai ray cùng hover nút Start. Tay trái rời nút trước, tay phải vẫn ngắm. Nếu code chỉ có `bool isHovered` được đặt false khi một pointer exit, vấn đề UX là gì? Đề xuất cấu trúc dữ liệu và quy tắc cập nhật.

### Bài 4 — Click trùng và loading

Một nút Bắt đầu gọi `LoadSceneAsync` ở cả `OnPointerDown` và `Button.onClick`. Người chơi nhấn một lần, hai scene-load requests được khởi tạo. Bạn cần chuyển lệnh sang sự kiện nào và khóa UI trong giai đoạn nào? Điều gì phải hiển thị nếu load thất bại?

### Bài 5 — Đánh đổi đồ họa và khả năng đọc

Bảng VR đặt **1,5 m**, rộng **0,72 m**, chỉ chứa 4 nút. Team giảm render scale để đạt 90 Hz; frame time giảm nhưng chữ nhòe và tỉ lệ click nhầm tăng. Bạn có nên giữ nguyên preset không? Nêu ít nhất ba cách tối ưu khác trước khi chấp nhận giảm khả năng đọc.

### Gợi ý tự đối chiếu

**Bài 1:** \(\theta \approx 2\arctan(0,020/(2 \times 1,5)) \approx 0,76^\circ\). Ở 2,0 m, \(\theta\approx0,57^\circ\), nghĩa là chữ nhỏ hơn về góc. TMP fontSize là đơn vị typography/layout; phải xét font glyph bounds, Canvas/world scale và khoảng cách thật.

**Bài 2:** kiểm tra (1) World Space Canvas + **Tracked Device Graphic Raycaster**, (2) EventSystem với **XR UI Input Module**, (3) XR Ray Interactor cho phép UI interaction/raycast layers, (4) Button/CanvasGroup/Raycast Target và Graphic overlay. Hover không đến thì chưa cần sửa mã hành động nghiệp vụ.

**Bài 3:** hover biến mất sai trong khi vẫn có một tay ngắm nút. Dùng `HashSet<int> hoveredPointerIds`; mỗi Enter thêm pointerId, mỗi Exit xóa đúng ID; highlight duy trì khi tập còn phần tử. Reset khi menu/thiết bị bị disable.

**Bài 4:** action chỉ nên chạy từ **`Button.onClick`**, được bảo vệ bởi `busy` và `interactable=false` khi loading. `OnPointerDown` chỉ hiển thị phản hồi nhấn. Khi thất bại, ghi trạng thái lỗi, dọn/cancel tác vụ theo đúng backend, bật Retry nếu phù hợp; không báo thành công giả.

**Bài 5:** không giữ preset nếu làm giảm khả năng đọc và thao tác. Thử giảm bóng/overdraw/post effects ở scene, tối ưu Canvas rebuild/raycast, giảm particle hoặc shader cost trước; cũng có thể tăng cỡ chữ/target, tách UI render quality phù hợp pipeline và kiểm chứng trên headset. 90 Hz đẹp về số liệu nhưng **misclick tăng** là regression UX.

## 15. Checklist nghiệm thu giao diện XR

- [ ] XR Origin và camera HMD đúng tracking scale; controller/hand ray đúng thiết bị đích.
- [ ] World Space Canvas có kích thước vật lý hợp lý, không nằm quá sát mắt.
- [ ] Đã kiểm tra chữ/nút theo **góc nhìn và khoảng cách thật**, không chỉ UI pixel/font size.
- [ ] Bảng ở vị trí nhìn thoải mái khi ngồi/đứng; có recenter nếu cần.
- [ ] UI không tự bám theo đầu gây giật hoặc che tầm nhìn khi người dùng xoay.
- [ ] EventSystem dùng module UI XR tương thích, không có input module tranh quyền.
- [ ] Canvas có Tracked Device Graphic Raycaster; Button/Graphic có raycast target đúng.
- [ ] XR Ray Interactor được phép tương tác UI; Input Actions có UI Press đúng mapping.
- [ ] Có phản hồi Idle/Hover/Pressed/Activated/Loading/Disabled/Error rõ ràng.
- [ ] Một click chỉ kích hoạt một action; có khóa thao tác trong lúc loading.
- [ ] Hai ray trái/phải không khiến highlight biến mất sai hoặc phát action hai lần.
- [ ] UI có tùy chọn tăng chữ/đổi vị trí hoặc phương án phù hợp người dùng cần trợ năng.
- [ ] Phản hồi không chỉ dựa vào màu, âm thanh hoặc haptic; có text/icon độc lập.
- [ ] Không có Graphic trong suốt chặn nút, hoặc 3D occlusion không nhất quán với ray.
- [ ] Đã kiểm thử kính thật: khoảng cách 0,8/1,2/1,5/2,0 m, ngồi/đứng và tay trái/phải.
- [ ] Đã kiểm thử pause/resume, mất controller, giao diện đóng/mở và ray target đổi nhanh.
- [ ] Đã đo frame time, Canvas rebuild, GC và GPU/reticle latency trên thiết bị XR.
- [ ] Đã kiểm tra cùng scene ở render scale và quality preset của bản phát hành.
- [ ] Những lỗi XR phiên bản package được ghi rõ, không ghép API XRI 2.x và 3.x tùy tiện.

**Kết luận:** giao diện không gian dùng **XR ray** chỉ hiệu quả khi ba lớp cùng đúng: **hình học đọc được ở khoảng cách thực**, **pipeline input từ ray đến UGUI chính xác**, và **phản hồi rõ từ hover đến khi hành động hoàn tất**. Với GAME_UNITY, hãy dựng một World Space Canvas có kích thước vật lý có kiểm chứng, dùng XR UI Input Module/Tracked Device Graphic Raycaster theo package đang cài, viết phản hồi trên các sự kiện UI chuẩn và thử trực tiếp trên kính XR mục tiêu. Một menu đạt frame budget nhưng chữ khó đọc hoặc dễ bấm nhầm vẫn chưa đạt yêu cầu trải nghiệm.
