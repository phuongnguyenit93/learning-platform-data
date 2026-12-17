# Sử dụng Cinemachine theo phiên bản package của dự án

Trong Unity, một Camera có thể bám theo nhân vật, giữ nhân vật ở vùng an toàn trên màn hình, chuyển góc nhìn khi ngắm bắn và chuyển cảnh mượt từ góc rộng sang góc cận. **Cinemachine** giúp cấu hình các hành vi đó mà không cần tự viết toàn bộ phép nội suy vị trí, xoay và khung hình. Tuy nhiên, **Cinemachine 2.x và 3.x có những thay đổi lớn về Component, namespace và Inspector**: làm theo hướng dẫn 2.x trên một dự án dùng 3.x thường dẫn đến lỗi không tìm thấy class hoặc không thấy mục cấu hình được mô tả.

Bài thuộc chương **Nhân vật và camera** của **GAME_UNITY**. Trong quy trình phát triển trò chơi bằng Unity, Camera phải phối hợp với GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tải Scene và đo hiệu năng trên thiết bị đích. Nội dung tập trung vào **xác định chính xác phiên bản package Cinemachine mà dự án đang dùng**, chọn thao tác phù hợp với phiên bản đó, rồi thiết kế và kiểm thử một hệ Camera theo nhân vật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định **phiên bản Cinemachine đã cài** bằng Package Manager hoặc thông tin package của chính dự án, thay vì đoán theo tên Unity Editor.
- Phân biệt **Unity Camera**, **Cinemachine Brain** và **camera điều khiển shot**; giải thích tại sao tạo một Cinemachine Camera không đồng nghĩa tạo thêm Camera render.
- Chọn đúng workflow cho **Cinemachine 2.x** (`CinemachineVirtualCamera`/`CinemachineFreeLook`) và **3.x** (`CinemachineCamera` cùng các Component điều khiển).
- Thiết lập target, follow offset, damping, framing, aiming, priority và blend.
- Biết cách nối input điều khiển góc nhìn theo **Input System package** hoặc hệ input đang dùng, không trộn những API khác phiên bản.
- Chọn update method và interpolation phù hợp với nhân vật dùng `Transform`, `CharacterController` hoặc `Rigidbody`.
- Thực hành hai shot Follow và Close-up, chuyển shot tại runtime và xử lý các lỗi điển hình.
- Lập checklist khi nâng cấp Cinemachine hoặc chia sẻ Scene/Prefab qua Source Control.

## 2. Bước bắt buộc: kiểm tra phiên bản đang dùng

**Không nên bắt đầu bằng việc chép script từ video/hướng dẫn bất kỳ.** Hãy xác minh package:

1. Mở dự án bằng phiên bản **Unity Editor** mà nhóm đã thống nhất.
2. Mở **Window > Package Manager**, chọn nguồn danh sách package **In Project** hoặc tương đương.
3. Tìm **Cinemachine** (`com.unity.cinemachine`) và đọc **số phiên bản thực tế**.
4. Nếu Cinemachine chưa được cài, xem package có sẵn và yêu cầu tương thích với **Unity Editor của dự án** trước khi cài.
5. Khi cần kiểm tra qua Source Control, đối chiếu `Packages/manifest.json` và `Packages/packages-lock.json` theo chính sách dự án; không sửa trực tiếp phiên bản một cách ngẫu nhiên.
6. Ghi lại phiên bản, chẳng hạn `2.9.x`, `2.10.x` hay `3.1.x`, trong ghi chú kỹ thuật của nhóm.

Một dự án dùng Unity Editor tương đối mới **không nhất thiết** đang dùng Cinemachine 3.x. Dự án cũ có thể chủ động giữ Cinemachine 2.x để duy trì Scene, Prefab và script hiện có. Ngược lại, hai dự án dùng cùng Editor có thể dùng hai nhánh Cinemachine khác nhau.

### 2.1. Bảng nhận diện nhanh

| Câu hỏi | Cinemachine **2.x** | Cinemachine **3.x** |
| --- | --- | --- |
| Namespace C# | `using Cinemachine;` | `using Unity.Cinemachine;` |
| Camera điều khiển shot phổ biến | `CinemachineVirtualCamera` | `CinemachineCamera` |
| Camera quay tự do | `CinemachineFreeLook` | Cấu hình dựa trên `CinemachineCamera`, thường dùng `Orbital Follow`/FreeLook modifier hoặc preset tương ứng. |
| Gán mục tiêu | `Follow` và `Look At` riêng trên Virtual Camera. | `Tracking Target`; có thể chỉ định mục tiêu nhìn riêng nếu cấu hình yêu cầu. |
| Di chuyển/aim trong Inspector | Các phần **Body**, **Aim**, **Noise** trong pipeline vcam. | **Position Control**, **Rotation Control** và các Component/extension tương ứng. |
| Theo dõi vị trí cơ bản | `Transposer`, `Framing Transposer`… | `Cinemachine Follow`, `Position Composer`… |
| Hướng nhìn mục tiêu | `Cinemachine Composer`… | `Cinemachine Rotation Composer`… |
| Chống bị vật cản che | `Cinemachine Collider` (và lựa chọn tùy phiên bản) | `Cinemachine Deoccluder` hoặc cơ chế tránh vật cản phù hợp Camera rig. |
| Lọc camera cho nhiều Brain | Thường theo **Unity Layer / Culling Mask** của Brain. | Dùng **Cinemachine Channel / Channel Mask**. |
| Component nhận input nhìn quanh | Thường dùng `CinemachineInputProvider` với Input System mới hoặc cấu hình input legacy. | `CinemachineInputAxisController` cho các trục điều khiển phù hợp. |

Đây là bảng cho **nhánh 2.x và 3.x phổ biến**, không phải cam kết tên mọi menu và field ở mọi bản vá. Nếu package đang dùng có phiên bản khác hoặc API tiếp tục thay đổi, hãy mở tài liệu **đúng phiên bản được liên kết từ Package Manager** và xác nhận trên Inspector thực tế.

> **Nguyên tắc quan trọng:** khi code báo thiếu `CinemachineVirtualCamera` hoặc `CinemachineCamera`, trước tiên kiểm tra **phiên bản và namespace**. Đừng vội cài thêm một bản Cinemachine khác hoặc sửa tất cả Prefab chỉ để làm cho một script mẫu biên dịch.

## 3. Kiến trúc: Unity Camera, Cinemachine Brain và shot camera

Một Camera thực sự render cảnh vẫn là GameObject mang **`UnityEngine.Camera`**. **Cinemachine Brain** gắn trên Camera này, chọn shot đang có hiệu lực và áp dụng vị trí, hướng nhìn, lens cùng blend. Một camera Cinemachine (2.x gọi phổ biến là *Virtual Camera*) **không tự render hình ảnh như một Unity Camera độc lập**.

```mermaid
flowchart TD
    P["Player và CameraTarget<br/>Transform trong Scene"]
    F["Follow shot<br/>Cinemachine camera"]
    C["Close-up shot<br/>Cinemachine camera"]
    B["Cinemachine Brain<br/>trên Main Camera"]
    U["Unity Camera<br/>Render Game View"]
    P --> F
    P --> C
    F -->|"Priority / Timeline / trạng thái"| B
    C -->|"Priority / Timeline / trạng thái"| B
    B -->|"Áp dụng shot và blend"| U
```

| Thành phần | Trách nhiệm | Lỗi thường gặp |
| --- | --- | --- |
| **Main Camera + Camera** | Render Scene, kết hợp culling mask, lens và các thành phần kết xuất. | Có nhiều Camera/AudioListener ngoài chủ đích. |
| **Cinemachine Brain** | Chọn shot live, cập nhật/blend Camera thật. | Chưa gắn Brain hoặc Brain không nhận shot vì filter. |
| **Follow/Close-up shot** | Quy định theo dõi, hướng nhìn, bố cục, offset và lens. | Không gán target, thiết lập pipeline sai phiên bản. |
| **Player / CameraTarget** | Cung cấp Transform làm đối tượng được theo dõi. | Target bị Destroy khi đổi Scene, Camera bám sai root. |

**Không đặt `CinemachineBrain` lên cả những GameObject shot camera** để mong chúng render riêng. Đối với màn chơi một góc nhìn, thường chỉ cần **một Unity Camera có Brain** cùng các shot camera cần thiết.

### 3.1. Follow khác Look At

- **Follow**: quyết định Camera đặt ở đâu tương quan với mục tiêu.
- **Look At / Rotation Control**: quyết định Camera nhìn theo hướng nào và bố cục mục tiêu trên màn hình.

Ví dụ game góc nhìn thứ ba có thể cho Camera **theo PlayerRoot**, nhưng **nhìn vào CameraTarget** ở độ cao vai/đầu thay vì chân nhân vật. Cách này tránh đặt toàn bộ nhân vật quá thấp trong khung hình. Ở Cinemachine 3.x, mục tiêu Tracking thường được dùng cho cả vị trí và hướng nhìn; tùy rig có thể cấu hình mục tiêu nhìn riêng.

### 3.2. Follow offset, damping, framing và lens

| Thuộc tính/cơ chế | Công dụng |
| --- | --- |
| **Follow Offset** | Độ lệch mong muốn giữa Camera và mục tiêu; hướng offset phụ thuộc binding mode/rig. |
| **Damping** | Làm Camera theo sau có độ trễ mềm thay vì bám tức thì; quá lớn có thể khiến phản hồi chậm. |
| **Screen Composition** | Giữ mục tiêu ở vùng mong muốn của khung hình, cân bằng dead/soft zones khi rig hỗ trợ. |
| **FOV / Orthographic Size** | Phối cảnh hoặc vùng nhìn theo hình chiếu; thay đổi để tạo shot cận/rộng. |
| **Noise / Impulse** | Tạo rung Camera có kiểm soát, ví dụ khi va chạm hoặc vụ nổ. |
| **Camera Collision / Occlusion** | Giúp tránh Camera bị tường che theo extension/rig phù hợp, không phải Collider cho nhân vật. |

**Damping không sửa được input lag của nhân vật** và không đảm bảo camera mượt nếu target được cập nhật không đúng nhịp. Hãy tách vấn đề điều khiển nhân vật, lịch cập nhật vật lý và Camera.

## 4. Workflow dành cho Cinemachine 2.x

Chỉ làm theo mục này khi Package Manager xác nhận dự án dùng **Cinemachine 2.x**.

### 4.1. Tạo Virtual Camera theo dõi Player

1. Chuẩn bị GameObject `PlayerRoot` và một child `CameraTarget` (ví dụ local position `(0, 1.5, 0)`). Nếu Player là Capsule, target nằm khoảng vai/đầu sẽ dễ căn khung hơn.
2. Đảm bảo Main Camera có **Cinemachine Brain**. Khi tạo Virtual Camera từ menu Cinemachine, Unity thường hỗ trợ thêm Brain nếu chưa có; hãy **kiểm tra lại** trên Inspector thay vì giả định.
3. Trong menu **Cinemachine** của Editor, tạo **Virtual Camera**; đặt tên `CM_Follow`.
4. Ở Inspector, gán **Follow = PlayerRoot** (hoặc CameraTarget tùy rig), **Look At = CameraTarget**.
5. Chọn **Body** theo nhu cầu. Với bám theo đơn giản, thử `Transposer` hoặc `Framing Transposer`; điều chỉnh Follow Offset và damping.
6. Chọn **Aim** chẳng hạn `Composer` nếu muốn tự xoay Camera để giữ CameraTarget trong bố cục.
7. Nhấn Play, di chuyển Player và quan sát Game view; chỉnh offset/Composer trước khi thêm rung hoặc tránh vật cản.

Tên lựa chọn có thể thay đổi theo **2.9 / 2.10** và preset đã chọn. Khái niệm cần giữ là **Follow target + Body position + Aim rotation**.

### 4.2. Góc nhìn tự do ở 2.x

`CinemachineFreeLook` trong Cinemachine 2.x thường dùng các rig/orbit cho góc nhìn thứ ba quay quanh mục tiêu. Cấu hình **Follow** và **Look At** trước, sau đó chỉnh bán kính/độ cao các rig, tốc độ trục nhìn quanh, damping và input theo thiết bị.

Nếu dùng **Input System package** mới, cách cấu hình theo 2.x thường liên quan tới **`CinemachineInputProvider`** và các Input Action tương ứng. Nếu đang dùng Legacy Input Manager, có thể gặp các tên trục input cũ. Không dùng hướng dẫn thêm `CinemachineInputAxisController` của 3.x vào Prefab 2.x rồi kỳ vọng nó hoạt động.

## 5. Workflow dành cho Cinemachine 3.x

Chỉ làm theo mục này khi Package Manager xác nhận dự án dùng **Cinemachine 3.x**.

### 5.1. Tạo Cinemachine Camera theo dõi Player

1. Chuẩn bị `PlayerRoot` và child `CameraTarget` như mục 4.
2. Chọn **GameObject > Cinemachine > Targeted Cameras > Follow Camera** nếu menu đó có trong phiên bản đã cài; hoặc tạo **Cinemachine Camera** rồi cấu hình các Component thủ công.
3. Kiểm tra Unity Camera đang render có **Cinemachine Brain**.
4. Đổi tên camera Cinemachine vừa tạo thành `CM_Follow`.
5. Gán **Tracking Target = CameraTarget** (hoặc target được thiết kế). Trong ví dụ Follow Camera của Cinemachine 3.1, preset có thể thêm **Cinemachine Follow** để điều khiển vị trí và **Cinemachine Rotation Composer** để điều khiển hướng nhìn.
6. Chỉnh **Position Control** (follow offset/damping), **Rotation Control** (screen composition/damping) và **Lens**.
7. Play và kiểm tra Main Camera có theo đúng target không.

Trong 3.x, người học cần đọc **tên Component hiện có trên GameObject**, thay vì tìm đúng tên “Body = Transposer” hoặc “Aim = Composer” trong một Inspector mới. Cinemachine 3.x có các lớp/component mới, dù mục tiêu thị giác tương tự Cinemachine 2.x.

### 5.2. Orbit và Third Person Follow ở 3.x

Một số lựa chọn:

- **Orbital Follow / FreeLook modifier**: dùng khi muốn orbit xung quanh target, điều khiển yaw/pitch theo input.
- **Third Person Follow**: hữu ích cho góc qua vai. Theo mô hình thường dùng, Camera bám theo **hướng của một tracking/aim target**; muốn quay góc nhìn, bạn có thể cần **xoay target điều khiển**, không chỉ gán input lên Camera.
- **Position/Rotation Composer**: khi cần giữ target theo bố cục màn hình và làm mượt theo dõi.

Không nên trộn các rig này một cách ngẫu nhiên. Chọn trước mục tiêu gameplay: Camera bám đuôi, nhìn quanh tự do, góc qua vai cố định hay Camera rail/cutscene. Sau đó mới chọn component.

### 5.3. Input điều khiển Camera trong 3.x

`CinemachineInputAxisController` là component kết nối input với những trục có thể điều khiển của Camera/rig. Với rig cần input như Orbital Follow:

1. Bảo đảm Input System package hoặc cơ chế Legacy Input mà dự án chọn đã được cấu hình.
2. Thêm `CinemachineInputAxisController` lên Cinemachine Camera cần nhận input.
3. Xem các axis mà component phát hiện. Nối **Input Action** phù hợp cho trục nhìn ngang/dọc, đúng expected control type.
4. Chỉnh **Gain**, tăng/giảm tốc, inversion và các quy tắc trục nếu cần.
5. Nếu game có Pause, kiểm tra tùy chọn **Ignore Time Scale** và trạng thái input gameplay/UI.

Thêm Input Axis Controller lên một **Follow Camera không có axis tương ứng** không tự biến nó thành FreeLook. Rig phải có các trục mà controller có thể điều khiển.

## 6. Bảng chuyển đổi thuật ngữ 2.x → 3.x

Bảng sau dùng khi **đọc tutorial hoặc lên kế hoạch migration**, không phải danh sách thao tác máy móc “đổi tên là xong”:

| Cinemachine 2.x | Cinemachine 3.x điển hình |
| --- | --- |
| `CinemachineVirtualCamera` | `CinemachineCamera` |
| `CinemachineFreeLook` | `CinemachineCamera` kết hợp thiết lập FreeLook/Orbital phù hợp |
| `CinemachineTransposer` | `CinemachineFollow` |
| `CinemachineFramingTransposer` | `CinemachinePositionComposer` |
| `CinemachineComposer` | `CinemachineRotationComposer` |
| `CinemachineOrbitalTransposer` | `CinemachineOrbitalFollow` |
| `CinemachinePOV` | `CinemachinePanTilt` |
| `Cinemachine3rdPersonFollow` | `CinemachineThirdPersonFollow` |
| `CinemachineCollider` | `CinemachineDeoccluder` |
| `CinemachineConfiner` | `CinemachineConfiner2D` hoặc `CinemachineConfiner3D` |
| `using Cinemachine;` | `using Unity.Cinemachine;` |

Ở 3.x, một số class 2.x có thể vẫn xuất hiện dưới dạng **deprecated** để hỗ trợ chuyển đổi dự án cũ. Việc một class cũ **vẫn biên dịch** không chứng minh bạn đang dùng workflow 2.x chuẩn trên package 3.x. Khi mở Prefab cũ trong dự án đã nâng cấp, hãy kiểm tra Inspector và công cụ nâng cấp của chính phiên bản đang dùng.

## 7. Thực hành: hai shot Follow và Close-up trong cùng một Scene

Ví dụ này không yêu cầu tự lập trình Input System. Mục tiêu là **thiết lập hai shot trong Editor**, xem cách Brain chọn shot và chuyển mượt giữa chúng. Các bước khởi tạo giống nhau, phần tạo camera chọn **một trong hai nhánh 2.x hoặc 3.x**.

### 7.1. Dựng đối tượng mẫu

Trong một Scene 3D:

1. Tạo Plane `Ground` và một vài Cube làm mốc để nhận biết Camera đang di chuyển.
2. Tạo Capsule `PlayerRoot` tại `(0,1,0)`; để GameObject ở Layer Default, chưa cần Rigidbody. 
3. Tạo child Empty `CameraTarget` có Local Position `(0,0.6,0)`. Vì root Capsule cao khoảng 2 đơn vị, điểm này nằm phía trên tâm đối tượng, phù hợp làm điểm nhìn ban đầu.
4. Đặt Main Camera ở vị trí thấy được PlayerRoot, gắn `CinemachineBrain` theo quy trình phiên bản phù hợp.
5. Tạo `CM_Follow` và `CM_Close` thuộc đúng class/preset của **phiên bản package đã cài**.
6. Lưu Scene trước Play.

Hierarchy dự kiến:

```text
Main Camera
  - Camera
  - Cinemachine Brain

PlayerRoot
└── CameraTarget

CM_Follow   (camera Cinemachine)
CM_Close    (camera Cinemachine)
Ground
CameraLab   (script điều phối thử nghiệm)
```

### 7.2. Cấu hình hai shot

| Shot | Target | Bố cục gợi ý | Ý định |
| --- | --- | --- | --- |
| `CM_Follow` | PlayerRoot/CameraTarget | Camera ở sau và cao, góc rộng, damping vừa. | Góc chơi thông thường. |
| `CM_Close` | Cùng mục tiêu hoặc CameraTarget | Camera gần hơn, nhìn ngang vai/đầu, damping nhỏ hơn. | Góc nhấn mạnh khi ngắm bắn/nhìn chi tiết. |

**Ở 2.x:** mỗi shot dùng một `CinemachineVirtualCamera`, cấu hình **Follow**, **Look At**, Body/Aim và Lens trên Inspector.

**Ở 3.x:** mỗi shot dùng một `CinemachineCamera`, gán **Tracking Target** và chọn Position/Rotation Control thích hợp. Có thể bắt đầu bằng cách tạo hai Follow Camera rồi chỉnh offset/lens khác nhau.

Trên Brain, chọn **Default Blend = Ease In Out** và một thời lượng thử nghiệm, chẳng hạn **0,7 giây**. Mỗi camera có **Priority** để xác định camera live; giá trị lớn hơn thường được ưu tiên khi không có Timeline/override điều khiển.

### 7.3. Script di chuyển target không phụ thuộc Cinemachine

Tạo `DemoCharacterMotion.cs`, gắn vào `PlayerRoot`. Script tạo chuyển động qua lại để bạn quan sát Camera mà không cần cấu hình input:

```csharp
using UnityEngine;

public sealed class DemoCharacterMotion : MonoBehaviour
{
    [SerializeField, Min(0f)] private float travel = 3f;
    [SerializeField, Min(0f)] private float frequency = 0.5f;

    private Vector3 startPosition;

    private void Awake()
    {
        startPosition = transform.position;
    }

    private void Update()
    {
        float displacement =
            Mathf.Sin(Time.time * frequency * Mathf.PI * 2f) * travel;

        transform.position =
            startPosition + Vector3.right * displacement;
    }
}
```

`frequency = 0.5` nghĩa là chu kỳ dao động khoảng **2 giây game**. Script chỉ dịch Transform theo trục X trong `Update`, **không dùng Rigidbody động**; nếu thay bằng nhân vật sử dụng Physics, cần áp dụng mô hình di chuyển vật lý phù hợp thay vì sao chép trực tiếp thao tác Transform vào Rigidbody.

### 7.4. Chọn đúng một script chuyển shot theo phiên bản

Hai script dưới đây có cùng ý tưởng nhưng **dùng class Cinemachine khác nhau**. **Chỉ tạo tệp/script tương ứng với phiên bản package hiện tại.** Nếu đặt script 2.x vào dự án dùng 3.x (hoặc ngược lại), lỗi biên dịch là điều có thể xảy ra.

**Phiên bản Cinemachine 2.x — `ShotSwitchCinemachine2.cs`:**

```csharp
using UnityEngine;
using Cinemachine;

public sealed class ShotSwitchCinemachine2 : MonoBehaviour
{
    [SerializeField] private CinemachineVirtualCamera followShot;
    [SerializeField] private CinemachineVirtualCamera closeShot;
    [SerializeField] private int lowPriority = 10;
    [SerializeField] private int highPriority = 20;

    private void Start()
    {
        ShowCloseShot(false);
    }

    public void ShowCloseShot(bool close)
    {
        if (followShot == null || closeShot == null)
        {
            Debug.LogWarning("Chưa gán đủ hai virtual camera.", this);
            return;
        }

        followShot.Priority = close ? lowPriority : highPriority;
        closeShot.Priority = close ? highPriority : lowPriority;
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(new Rect(12, 12, 260, 100), GUI.skin.box);

        if (GUILayout.Button("Follow shot"))
            ShowCloseShot(false);
        if (GUILayout.Button("Close-up shot"))
            ShowCloseShot(true);

        GUILayout.EndArea();
    }
}
```

**Phiên bản Cinemachine 3.x — `ShotSwitchCinemachine3.cs`:**

```csharp
using UnityEngine;
using Unity.Cinemachine;

public sealed class ShotSwitchCinemachine3 : MonoBehaviour
{
    [SerializeField] private CinemachineCamera followShot;
    [SerializeField] private CinemachineCamera closeShot;
    [SerializeField] private int lowPriority = 10;
    [SerializeField] private int highPriority = 20;

    private void Start()
    {
        ShowCloseShot(false);
    }

    public void ShowCloseShot(bool close)
    {
        if (followShot == null || closeShot == null)
        {
            Debug.LogWarning("Chưa gán đủ hai Cinemachine Camera.", this);
            return;
        }

        // CM 3.x dùng PrioritySettings; có chuyển đổi ngầm từ int.
        followShot.Priority = close ? lowPriority : highPriority;
        closeShot.Priority = close ? highPriority : lowPriority;
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(new Rect(12, 12, 260, 100), GUI.skin.box);

        if (GUILayout.Button("Follow shot"))
            ShowCloseShot(false);
        if (GUILayout.Button("Close-up shot"))
            ShowCloseShot(true);

        GUILayout.EndArea();
    }
}
```

Ở Cinemachine 3.x, API `Priority` là một kiểu cấu hình có hỗ trợ gán số nguyên theo tài liệu **3.1**. Các phiên bản khác có thể bổ sung thay đổi API; nếu script không biên dịch, đối chiếu **API của phiên bản package đã cài**, không tự ý đổi namespace sang 2.x.

### 7.5. Chạy thử theo thứ tự

1. Tạo Empty `CameraLab` rồi gắn **một** script chuyển shot đúng phiên bản.
2. Kéo `CM_Follow`, `CM_Close` vào hai field của script trên Inspector.
3. Bảo đảm cả hai shot đang enabled, Brain có thể nhận chúng (đúng channel/layer).
4. Nhấn Play. `PlayerRoot` di chuyển qua lại; theo mặc định script chọn **Follow shot**.
5. Bấm **Close-up shot** trên HUD IMGUI và xem Main Camera chuyển góc trong khoảng thời gian Blend đã cấu hình.
6. Bấm **Follow shot** để quay lại. Thử đổi thời lượng Blend thành **Cut** rồi xem khác biệt.
7. Trong Play Mode, kiểm tra trạng thái camera live và debug display trên Brain nếu phiên bản có hỗ trợ.
8. Dừng Play, cấu hình lại ở Edit Mode và lưu Scene/Prefab nếu muốn giữ thay đổi.

**Kết quả đạt:** chỉ **Main Camera** render, hai shot Cinemachine thay phiên điều khiển nó, và chuyển góc không yêu cầu tự viết `Vector3.Lerp`/`Quaternion.Slerp` cho Main Camera.

## 8. Tối ưu chuyển động Camera và phối hợp với nhân vật

### 8.1. Update Method và Rigidbody

Một nguyên nhân gây giật Camera là **target di chuyển theo một nhịp**, còn Camera đọc theo nhịp khác. Ví dụ, nhân vật Rigidbody thường được cập nhật bởi vật lý theo `FixedUpdate`; Camera có thể được cập nhật ở `LateUpdate` hoặc chế độ tự chọn.

Trên **Cinemachine Brain**, kiểm tra:

- **Smart Update**: thường là lựa chọn khởi đầu tốt, để Cinemachine chọn nhịp phù hợp với cách target được cập nhật.
- **Late Update**: thường thích hợp với target biến đổi trong `Update` và Camera cần theo sau gameplay trước render.
- **Fixed Update**: cân nhắc khi cần đồng bộ với Physics, nhưng có thể nhìn kém mượt ở FPS cao nếu không nội suy.
- **Blend Update Method**: thời điểm Brain thực hiện blend và áp dụng trạng thái cho Unity Camera; tránh thay đổi tùy tiện trước khi đo.

Với Rigidbody, thử **Interpolation** phù hợp trước khi tự chuyển mọi mã Camera sang FixedUpdate. Dù chọn Smart Update, Camera vẫn có thể giật do target dịch chuyển tức thời, animation root motion hoặc thay đổi parent không dự kiến.

### 8.2. Damping không phải “độ trễ đầu vào”

Nếu người chơi bấm trái mà Camera phản ứng chậm, cần phân biệt:

1. Nhân vật nhận input và di chuyển chậm thực sự.
2. Camera có damping quá cao nên bám theo trễ.
3. Update Method không khớp nhịp target.
4. Cinemachine đang blend giữa hai shot thay vì đã chuyển xong.

Kiểm tra từng nguyên nhân. Giảm damping xuống 0 để **thử phân lập** có thể hữu ích, nhưng sau đó phải đặt lại theo cảm giác game. Không đo bằng cảm quan Editor duy nhất; hãy thử trên thiết bị đích.

### 8.3. Camera bị tường che

Khi bám theo nhân vật đi sát tường, Camera có thể bị vật cản chắn giữa Camera và target. Tùy phiên bản và rig:

- **2.x:** xem extension như `CinemachineCollider`.
- **3.x:** xem `CinemachineDeoccluder` hoặc cơ chế tránh vật cản của `CinemachineThirdPersonFollow`.

Chọn LayerMask chỉ bao gồm **vật cản cần xét**, tránh để Camera phản ứng với trigger, hiệu ứng hoặc collider của chính Player theo cách sai thiết kế. Chống che khuất của Camera **không làm thay đổi va chạm vật lý của nhân vật**.

### 8.4. Camera 2D và ranh giới bản đồ

Đối với game 2D, bạn có thể cần Camera **Orthographic**, bám theo Player trong mặt phẳng XY và bị giới hạn trong vùng bản đồ.

- **Cinemachine 2.x:** dùng Confiner/Confiner 2D theo thành phần mà phiên bản cài hỗ trợ.
- **Cinemachine 3.x:** `CinemachineConfiner2D` để giới hạn camera 2D theo hình học biên phù hợp.

Sau khi đổi geometry collider hoặc kích thước/lens camera, hãy kiểm tra lại kết quả confine theo tài liệu của phiên bản. Confiner không phải công cụ thay thế Canvas UI hoặc hệ logic xử lý Scene streaming.

## 9. Priority, Blend, Timeline và camera nhiều người chơi

### 9.1. Priority không có nghĩa là số Camera đang render

Ở cả hai phiên bản, một cách chọn shot là đặt **Priority** cho các camera Cinemachine. Khi hai shot cùng được kích hoạt và Brain có thể thấy chúng, shot đủ điều kiện với priority cao hơn thường trở thành **live**.

Khi **Timeline** điều khiển Cinemachine Shot, Timeline có thể **tạm thời ghi đè lựa chọn dựa vào priority**. Vì vậy, nếu thay Priority mà Camera không đổi trong một đoạn cutscene, hãy kiểm tra Timeline đang phát hay không.

### 9.2. Blend không phải fade màn hình

**Blend** nội suy trạng thái Camera như vị trí, hướng và lens từ shot này sang shot khác. Nó không đồng nghĩa fade-to-black hoặc transition UI. Nếu cần chuyển cảnh bằng màn hình đen, bạn phải thêm logic UI/render phù hợp.

Với custom blends, Cinemachine có thể dựa vào **tên shot** để nhận diện cặp chuyển. Vì vậy, đổi tên `CM_Follow` hoặc `CM_Close` có thể ảnh hưởng bảng custom blend theo tên; hãy kiểm tra trong Brain sau khi đổi tên.

### 9.3. Hai người chơi chia đôi màn hình

Khi có nhiều Unity Camera và nhiều Cinemachine Brain:

- **2.x:** hướng dẫn phổ biến dùng Unity Layer/Culling Mask để lọc shot cho mỗi Brain.
- **3.x:** dùng **Cinemachine Channel** của shot và **Channel Mask** trên Brain để định tuyến phù hợp.

Đừng áp dụng cách lọc bằng Unity Layer của 2.x rồi giả định nó vẫn định tuyến shot ở 3.x. Ngoài ra cần bố trí **Camera.rect**, UI Canvas và input theo đúng từng người chơi; Cinemachine chỉ quản lý hành vi Camera, không tự tạo toàn bộ hệ local multiplayer.

## 10. Nâng cấp từ Cinemachine 2.x lên 3.x có kiểm soát

**Nâng cấp là một thay đổi kiến trúc**, không đơn thuần đổi phiên bản package. Unity có hướng dẫn và công cụ nâng cấp; việc chuyển dữ liệu Scene, Prefab, Animation, Timeline và script có thể đòi sửa thủ công.

Quy trình đề xuất:

1. **Xác nhận sự cần thiết**: tính năng mới, hỗ trợ Editor, yêu cầu dự án; tránh nâng cấp giữa kỳ chỉ để làm theo tutorial.
2. **Sao lưu/commit** toàn bộ Scene, Prefab, `.meta`, script, Timeline, package manifests và Project Settings liên quan.
3. **Lập danh sách phụ thuộc**: các class `CinemachineVirtualCamera`, `CinemachineFreeLook`, input provider, extension, custom editor và Timeline references.
4. Nâng cấp trên **nhánh thử nghiệm** bằng Package Manager và xem Console. Sửa namespace `Cinemachine` → `Unity.Cinemachine` và các class/field đổi tên theo hướng dẫn.
5. Sử dụng **Cinemachine Upgrader** của phiên bản 3.x khi phù hợp. Với Prefab, Scene và Animation có tham chiếu chéo, cân nhắc chế độ **nâng cấp toàn dự án** theo hướng dẫn; đây là thao tác lớn và không thể coi là Undo thông thường.
6. Kiểm tra lại **Cinemachine Brain**, Tracking Target, các component Position/Rotation Control, priority, input, channel, lens và custom blend.
7. Mở các Scene đại diện, prefab camera và Timeline; kiểm tra tham chiếu bị mất, cả khi Editor không báo compile error.
8. Chạy thử trên thiết bị đích, so sánh Camera behavior/CPU và chỉ merge nếu kết quả được chấp nhận.

Một số class CM2 còn hiện diện trong CM3 dưới dạng **deprecated** để hỗ trợ chuyển đổi. Đừng xem điều đó là cam kết duy trì vĩnh viễn. Không nên đổi GUID/fileID trong YAML hoặc xóa prefab camera cũ trước khi xác nhận quy trình migration.

## 11. Chẩn đoán lỗi Cinemachine theo phiên bản

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `CinemachineVirtualCamera` không tìm thấy | Đang dùng 3.x, khác namespace/class hoặc assembly. | Package Manager; xem `using Unity.Cinemachine;` và `CinemachineCamera` nếu dùng 3.x. |
| `CinemachineCamera` không tìm thấy | Dùng 2.x nhưng chép code 3.x. | Dùng `CinemachineVirtualCamera` theo 2.x, hoặc quyết định nâng cấp có kế hoạch. |
| Tạo shot nhưng Main Camera không thay đổi | Chưa có Brain, target null, shot chưa eligible hoặc bị filter. | Inspector Main Camera, trạng thái shot, priority, Layer/Channel theo phiên bản. |
| Camera không theo Player | Gán sai Follow/Tracking Target hoặc Position Control không thiết lập. | Kiểm tra target Transform, rig và Scene đang chạy. |
| Camera theo nhưng không nhìn đúng đầu nhân vật | Look At/Rotation Control hoặc CameraTarget sai vị trí. | Đặt child CameraTarget có offset phù hợp; xem screen composition. |
| Camera giật theo Rigidbody | Update Method và interpolation không khớp, hoặc target bị teleport. | Kiểm tra Brain Smart Update, Rigidbody interpolation, chuyển động root. |
| Input nhìn quanh không hoạt động | Sai input component hoặc rig không có trục input. | 2.x: Input Provider/Legacy input; 3.x: Input Axis Controller + trục rig. |
| Camera bị tường che | Chưa cấu hình xử lý occlusion. | Extension/rig phù hợp và LayerMask vật cản. |
| Đổi Priority nhưng không đổi shot | Timeline đang override, hai shot bị filter, hoặc priority chưa được bật tùy version. | Kiểm tra Brain/Timeline/Channel và trạng thái live. |
| Blend bất ngờ thành Cut | Brain Default Blend/Custom Blends đặt Cut hoặc đổi tên shot. | Kiểm tra blend rule, tên camera và thời lượng. |
| Nhiều camera split-screen cùng theo một shot | Filter của Brain sai. | 2.x: Layer/Culling Mask; 3.x: Channel/Channel Mask. |
| Sau migration có Missing Reference | Class/data format đổi, script/prefab/timeline binding chưa chuyển. | So sánh nhánh trước/sau, chạy Upgrader đúng phạm vi và kiểm tra Inspector từng Scene. |

**Thứ tự debug hữu ích:** phiên bản package → class/namespace → Brain → target → shot live/priority/filter → Position/Rotation Control → input → update/blend. Kiểm tra theo thứ tự này giúp tránh sửa damping trong khi nguyên nhân thực tế là Brain không chọn Camera.

## 12. Bài tập tự kiểm tra

Hãy tự giải trước khi xem phần đối chiếu.

### Bài 1 — Nhận diện phiên bản

Trong Package Manager, dự án có `com.unity.cinemachine@2.10.1`. Bạn thấy tutorial sử dụng `using Unity.Cinemachine;` và `CinemachineCamera`. Có nên chép nguyên script không? Hãy nêu cách áp dụng đúng.

### Bài 2 — Brain và shot

Một Scene có `CM_Follow` và `CM_Close` nhưng Main Camera chỉ có `Camera`, không có `CinemachineBrain`. Vì sao thay Priority không cho kết quả mong muốn?

### Bài 3 — Theo dõi nhân vật

Camera nhìn quá thấp, luôn hướng về chân Player. Bạn nên chỉnh target nào nếu muốn nhân vật được đặt ở giữa khung hình hơn? Trong 2.x và 3.x, các trường mục tiêu được gọi ra sao?

### Bài 4 — Damping và vật lý

Nhân vật sử dụng Rigidbody động trong `FixedUpdate`. Camera bị giật ở tốc độ render cao. Nêu ít nhất hai thiết lập/hệ thống cần kiểm tra trước khi viết lại Camera controller.

### Bài 5 — Input orbit

Một người thêm `CinemachineInputAxisController` vào dự án Cinemachine 2.9 và không thấy chức năng nhìn quanh. Vấn đề ở đâu? Nếu chuyển sang 3.x, còn phải kiểm tra điều gì ngoài Input Axis Controller?

### Bài 6 — Chuyển shot

`CM_Follow` priority 20, `CM_Close` priority 10. Khi nhấn Aim, bạn muốn Close-up trở thành shot live. Cần thay các giá trị thế nào? Brain làm gì nếu Default Blend là Ease In Out 0,7 giây?

### Bài 7 — Nâng cấp

Nhóm muốn nâng từ Cinemachine 2.x lên 3.x ngay trước ngày phát hành. Có các Prefab camera và Timeline được dùng trên 20 Scene. Vì sao không nên chỉ nâng package và đổi namespace rồi coi như xong?

### Bài 8 — Split-screen

Hai Brain phục vụ hai người chơi. Dự án cũ 2.x lọc camera bằng Unity Layer. Sau nâng cấp 3.x, cả hai Brain nhận sai camera. Nên kiểm tra cơ chế lọc nào?

### Tự đối chiếu

1. **Bài 1:** Không. Dự án 2.x dùng namespace `Cinemachine` và `CinemachineVirtualCamera`; làm theo bước Inspector 2.x hoặc lên kế hoạch nâng package có kiểm chứng.
2. **Bài 2:** Brain là bộ phận áp dụng trạng thái shot lên Unity Camera. Không có Brain, chỉ đổi Priority trên shot không tự điều khiển Main Camera.
3. **Bài 3:** Tạo/điều chỉnh `CameraTarget` ở vai/đầu. 2.x dùng **Follow/Look At**; 3.x dùng **Tracking Target** và cấu hình Look At riêng khi cần.
4. **Bài 4:** Kiểm tra **Brain Update Method (Smart Update)** và **Rigidbody Interpolation**, cùng việc có di chuyển target bằng Transform sai nhịp hoặc damping quá lớn hay không.
5. **Bài 5:** `CinemachineInputAxisController` thuộc workflow 3.x; 2.x thường dùng `CinemachineInputProvider` khi dùng Input System mới hoặc cấu hình legacy. Trên 3.x còn phải có rig như Orbital Follow với trục được điều khiển và input action hợp lệ.
6. **Bài 6:** Đặt Close-up priority cao hơn Follow, ví dụ Close 20/Follow 10. Brain nội suy giữa hai trạng thái Camera theo Ease In Out khoảng 0,7 giây thay vì cắt ngay.
7. **Bài 7:** 3.x thay class/data format; Prefab, animation, Timeline và tham chiếu cần được nâng cấp/kiểm thử. Sao lưu, chạy migration trên nhánh riêng và kiểm tra mọi Scene quan trọng trước khi phát hành.
8. **Bài 8:** 3.x dùng **Cinemachine Channel** trên shot và **Channel Mask** trên mỗi Brain thay cơ chế 2.x dựa vào Layer/Culling Mask.

## 13. Checklist sử dụng Cinemachine đúng phiên bản

- [ ] Đã xác minh **phiên bản Cinemachine trong Package Manager** của dự án hiện tại.
- [ ] Script, namespace và Component thuộc đúng nhánh phiên bản; không trộn tutorial 2.x và 3.x.
- [ ] Unity Camera render có **Cinemachine Brain** và chỉ có số Camera/AudioListener cần thiết.
- [ ] Camera shot có target hợp lệ, Position/Body và Rotation/Aim được cấu hình đúng.
- [ ] Follow offset, damping, framing và lens đáp ứng yêu cầu gameplay.
- [ ] Priority/Blend hoạt động; đã xác định Timeline có đang override shot hay không.
- [ ] Input nhìn quanh được nối với đúng rig và action/hệ input của dự án.
- [ ] Brain Update Method và Rigidbody interpolation được kiểm tra khi camera giật.
- [ ] Giải pháp chống vật cản/Confiner sử dụng đúng Component của phiên bản package.
- [ ] Nếu có nhiều Brain, cơ chế lọc shot theo Layer (2.x) hoặc Channel (3.x) hoạt động đúng.
- [ ] Target, Prefab và Scene vẫn còn tham chiếu hợp lệ sau khi đổi Scene/spawn nhân vật.
- [ ] Khi nâng cấp, đã backup, chạy migration thích hợp và kiểm thử Prefab, Timeline, animation, script.
- [ ] Đã quan sát độ mượt, culling và chi phí Camera trên thiết bị đích.

## 14. Tài liệu tham khảo theo nhánh phiên bản

Ưu tiên tài liệu được liên kết từ **Package Manager của dự án**. Các trang sau minh họa những nhánh API được nói tới trong bài:

- [Cinemachine 2.9 — Virtual Camera / Body và Aim](https://docs.unity.cn/Packages/com.unity.cinemachine@2.9/manual/CinemachineVirtualCamera.html).
- [Cinemachine 2.9 — FreeLook Camera](https://docs.unity.cn/Packages/com.unity.cinemachine@2.9/manual/CinemachineFreeLook.html).
- [Cinemachine 3.1 — Follow and frame a character](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/setup-follow-camera.html).
- [Cinemachine 3.1 — Input Axis Controller](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/CinemachineInputAxisController.html).
- [Cinemachine 3.1 — Cinemachine Brain](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/CinemachineBrain.html).
- [Cinemachine 3.1 — Upgrade from Cinemachine 2.x](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/CinemachineUpgradeFrom2.html).

**Ghi nhớ:** Cinemachine 2.x và 3.x cùng giải quyết bài toán điều khiển shot Camera, nhưng **không dùng cùng toàn bộ class và workflow**. Luôn xác định phiên bản trước, dựng một shot Follow hoạt động với Brain, rồi mới thêm điều khiển orbit, chuyển shot, chống che khuất và tối ưu. Đây là cách tổ chức Camera có thể kiểm chứng và bảo trì khi nhóm phát triển trò chơi Unity trên nhiều Scene, Prefab và thiết bị đích.
