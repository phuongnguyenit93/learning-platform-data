# Đo frame time, render hai mắt và độ ổn định tracking trên thiết bị rồi điều chỉnh chất lượng theo ngân sách XR

> **Chương:** Thực hành XR  
> **Phạm vi GAME_UNITY:** Phát triển trò chơi Unity bằng scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài tập trung vào một **workshop XR**: đo trên headset thật, phân tích render stereo và tracking, rồi điều chỉnh mức chất lượng đồ họa; không thay thế hướng dẫn thiết lập OpenXR cho mọi hãng thiết bị.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **tần số màn hình headset**, **frame time của ứng dụng**, **GPU/CPU frame time**, **thời điểm pose được dùng để render** và **frame tổng hợp bởi compositor**.
2. Tính ngân sách mili giây theo **72/90/120 Hz** và xác nhận tần số thực đang dùng, không suy từ target FPS trong Editor.
3. Phân tích vì sao XR thường phải tạo hình cho **hai góc nhìn** và so **Multi Pass** với **Single Pass Instanced/Multiview** theo khả năng pipeline/thiết bị.
4. Tạo phép đo riêng cho **thời gian giữa các frame Update** và **khả năng nhận pose tracking**; không gọi các chỉ số này là GPU timing hoặc độ trễ motion-to-photon.
5. Đo tracking **khi đứng yên** để phát hiện pose jump và frame thiếu tracking, phân biệt chuyển động người dùng bình thường với lỗi theo dõi.
6. Thiết kế tier **Low/Balanced/High** và một thứ tự giảm render scale, shadows, transparency/post-processing mà không làm mất **UI, tương tác và tín hiệu an toàn**.
7. Tổ chức kiểm thử trên thiết bị với cảnh chuẩn, cảnh đông, thermal soak, recenter, thay đổi ánh sáng và headset removal; ghi kết quả có điều kiện, có thể tái hiện.

## 1. Ba đường thời gian trong XR: ứng dụng, compositor, tracking

Trò chơi phẳng thường nói đến “đạt 60 FPS” như một mục tiêu tổng quát. Trong XR, headset phải thể hiện hình ảnh phản hồi chuyển động đầu với **độ đều khung hình và độ trễ thấp**. Hệ thống XR runtime/compositor có thể **reproject** hình từ khung hình ứng dụng đã có dựa trên pose mới, hoặc dùng kỹ thuật tổng hợp khung hình tùy thiết bị. Vì thế màn hình phát lại ở 90 Hz **không bảo đảm ứng dụng Unity đang render 90 frame mới mỗi giây**.

```text
  Đầu/controller               Unity application               XR runtime
      |                               |                               |
  Tracking poses ----> Input/Simulation/Camera ----> Draw hai mắt ----> Compositor
      |                      CPU        GPU                            |
      |                                                               |
      +----------------- Pose mới để late update/reprojection ---------+
                                                                      |
                                                             Headset display

  Cần đo riêng: tracking validity, app CPU/GPU time, missed app frames,
                compositor/reprojection và độ trễ cảm nhận.
```

### 1.1. Các khái niệm không được gộp

| Khái niệm | Trả lời câu hỏi | Công cụ/nguồn quan sát |
| --- | --- | --- |
| **Display refresh rate** | Màn hình XR làm mới ở bao nhiêu Hz? | XR runtime/device performance overlay, cấu hình refresh rate thực. |
| **Application frame interval** | Khoảng thời gian giữa các lần Unity tiếp tục frame là bao lâu? | `Time.unscaledDeltaTime`/Unity Profiler; chỉ là tín hiệu gần đúng. |
| **Main Thread / Render Thread time** | Công việc CPU của game/render submission tốn bao nhiêu? | Unity Profiler CPU Timeline, marker của dự án. |
| **GPU application time** | GPU thực thi công việc đồ họa ứng dụng mất bao lâu? | GPU timings được runtime/graphics API hỗ trợ, profiler trên thiết bị. |
| **Compositor timing / reprojected frames** | Bao nhiêu frame mới do app giao, bao nhiêu frame được runtime bù? | Overlay/tracing của runtime, không chỉ `Application.targetFrameRate`. |
| **Tracking availability/quality** | Hệ thống có pose vị trí/hướng hợp lệ, ổn định không? | XR input/tracking flags, pose sampling, thử nghiệm đứng yên. |
| **Motion-to-photon latency** | Từ chuyển động thật đến photon trên màn mất bao lâu? | Công cụ đo end-to-end/chuyên dụng; **không** lấy từ `deltaTime`. |

**Một frame có vẻ mượt nhờ reprojection vẫn có thể làm tương tác chậm hoặc hiện artifact.** Cần ghi rõ mục tiêu là **ứng dụng tạo frame thật đều đặn**; không chỉ nhìn hình trong headset hoặc số Hz của màn hình rồi kết luận đã đạt.

### 1.2. Ngân sách theo tần số thiết bị

Giới hạn thời gian lý tưởng cho **một frame mới**:

\[
B_{\mathrm{frame}}=\frac{1000}{f_{\mathrm{display}}}\ {\rm ms}.
\]

| Tần số hiển thị đang dùng | Ngân sách/frame lý tưởng | Phép tính |
| --- | ---: | --- |
| **72 Hz** | **13,89 ms** | `1000 / 72` |
| **80 Hz** | **12,50 ms** | `1000 / 80` |
| **90 Hz** | **11,11 ms** | `1000 / 90` |
| **120 Hz** | **8,33 ms** | `1000 / 120` |

Đây là **ngân sách toàn frame/pipeline**, không có nghĩa CPU và GPU bắt buộc cộng nối tiếp. CPU/GPU có thể overlap; vẫn phải dành phần dư cho compositor/driver và biến động tải. Trong nhiều thiết bị, một scene có GPU time **12 ms** ở chế độ **90 Hz** đã vượt ngân sách 11,11 ms, dù CPU chỉ 6 ms. Không được chữa bằng cách bỏ qua GPU time hoặc chỉ nhìn FPS trung bình.

**Không tự áp 90 Hz cho mọi headset.** Tần số do phần cứng, chế độ nguồn điện, runtime, cài đặt người dùng hoặc yêu cầu ứng dụng quyết định. Trước khi đo, lấy **giá trị refresh thực** từ công cụ runtime, ghi lại cấu hình và kiểm xem hệ thống có tự chuyển mode giữa buổi test.

### 1.3. Reprojection không phải giấy phép bỏ ngân sách

Khi app không kịp nộp frame mới, XR runtime có thể:

- Dùng lại frame cũ với pose mới (ví dụ timewarp/reprojection).
- Tạo frame trung gian theo cơ chế runtime, nếu được hỗ trợ.
- Bỏ/sắp lại frame hoặc điều chỉnh tốc độ giao frame, tùy platform.

Những kỹ thuật này có thể giảm cảm giác giật **một số loại chuyển động**, nhưng không thể khôi phục đầy đủ thay đổi gameplay, vật thể động và tương tác chưa render. Vì vậy nên báo cả **app frame rate / missed frames / reprojection ratio** và GPU/CPU times, **không** chỉ “headset vẫn hiển thị 90 Hz”.

## 2. Render hai mắt: hiểu pixel cost và render submission

Ở XR stereo, cùng một thế giới được xem từ **hai pose mắt khác nhau**, tạo hai hình ảnh trước khi compositor đưa ra màn hình. Cách engine thực thi phụ thuộc render pipeline, graphics API, OpenXR runtime và stereo rendering mode. **Không được mặc định chi phí GPU luôn đúng gấp đôi bản chơi phẳng**: một số dữ liệu/culling/pass có thể tái sử dụng, nhưng nhiều công việc vertex/pixel/render target lại phát sinh cho mỗi mắt.

### 2.1. Hai đường render thường gặp

```text
Multi Pass (mô tả khái niệm)
  Camera Left  -> Culling/Draw Left  -> Left Eye Target
  Camera Right -> Culling/Draw Right -> Right Eye Target

Single Pass Instanced / Multiview (theo hỗ trợ runtime)
  Stereo cameras/views -> One instanced/multiview render submission path
                       -> Stereo eye slices/targets

  Cả hai vẫn tạo hình khác nhau cho hai mắt.
```

| Nội dung | Multi Pass | Single Pass Instanced / Multiview |
| --- | --- | --- |
| Draw submissions | Có thể lặp nhiều lần theo mắt. | Có thể giảm số lần gửi draw/CPU overhead. |
| GPU pixels | Vẫn cần render cả hai góc nhìn. | **Không** tự giảm còn một mắt; vẫn có hai hình. |
| Shader support | Thường dễ tương thích shader truyền thống hơn. | Shader/renderer features/custom passes phải hỗ trợ stereo. |
| Custom post FX | Thường phải xử lý đúng từng eye target. | Phải dùng texture arrays/stereo macros/UV mapping đúng pipeline. |
| Hiệu năng | Có thể tốn CPU render submission hơn. | Nhiều trường hợp tốt hơn, **không bảo đảm** mọi thiết bị/pass. |
| Kiểm thử | Cả hai mắt phải đúng hình. | Kiểm shader một mắt đen, UV sai, depth lệch hoặc hiệu ứng một mắt. |

**Chọn mode bằng kết quả đo**, không chỉ vì tên “Single Pass” nghe nhanh hơn. Không phải mọi nền tảng hỗ trợ mọi chế độ; URP, OpenXR provider và các custom shaders có thể đặt ràng buộc khác nhau. Đừng ép mode gây lỗi stereo chỉ để giảm một vài draw calls.

### 2.2. Tính số pixel của hai mắt

Giả sử **độ phân giải render target minh họa** của mỗi mắt là **1.832 × 1.920 pixel**:

\[
P_{\mathrm{eye}}=1832\times1920=3.517.440,
\]

\[
P_{\mathrm{stereo}}=2\times3.517.440=7.034.880\ \mathrm{pixel}.
\]

Khi tỷ lệ render **0,85 theo cả chiều rộng và chiều cao**:

\[
\frac{P_{\mathrm{new}}}{P_{\mathrm{base}}}=0{,}85^2=0{,}7225.
\]

Số pixel mục tiêu lý tưởng giảm **27,75%** (còn khoảng 72,25%). Tuy vậy, **GPU ms không tự giảm 27,75%** vì chi phí geometry, shadows, culling, CPU submission, fixed post passes, foveation và compositor không nhất thiết biến đổi theo tỷ lệ diện tích. Độ phân giải mắt thực tế còn có thể lớn hơn/khác panel display resolution do optics distortion/overscan; phải đo theo render target runtime đang dùng.

### 2.3. Các loại chi phí stereo cần ghi riêng

| Loại | Ví dụ trong game | Kiểm chứng |
| --- | --- | --- |
| **CPU draw submission** | 2.000 object có 3 materials mỗi object, camera hai mắt. | CPU Render Thread / render passes và mode stereo. |
| **Vertex/skin work** | Nhiều NPC skinned meshes ở gần. | LOD, culling, vertex profiler, GPU trace. |
| **Transparent overdraw** | Smoke particle phủ gần hết trường nhìn. | Thử tắt khói, giảm quad size/coverage, GPU fragment cost. |
| **Shadows** | Main directional shadow và nhiều realtime point lights. | Tách shadow pass time, distance/cascades/resolution. |
| **Post-processing** | Bloom, AO, full-screen blur trên stereo targets. | Bật/tắt từng effect, kiểm đúng hai mắt. |
| **Memory/bandwidth** | Double eye targets, depth, MSAA, intermediate textures. | Native/graphics memory, bandwidth, render target allocation. |

Ví dụ **khói trong suốt** có thể che diện tích lớn ở **hai mắt**. Tắt 50% particle không nhất thiết giảm GPU tương ứng nếu các quad còn lại vẫn lấp kín phần lớn màn; cần đo **screen coverage, shader cost và số lớp alpha**.

## 3. Chọn thiết bị, build và cảnh chuẩn trước khi profile

### 3.1. Checklist môi trường

Ghi ít nhất những thông tin sau vào báo cáo:

- **Unity Editor**, phiên bản **OpenXR Plugin**, **URP/HDRP** (nếu dùng), XR Interaction Toolkit (nếu dùng), scripting backend.
- **Headset model/firmware**, thiết bị PC kết nối hay **standalone**, graphics API, độ phân giải eye render target, chế độ refresh đang hoạt động.
- **Stereo Rendering Mode** thực tế, render scale, MSAA, foveated rendering setting, shadows, post FX và VFX quality.
- Chế độ build **Development/Release**, Profiler attached hay không, hardware performance level/power settings nếu runtime hỗ trợ.
- Thời gian test, trạng thái pin/nhiệt, ánh sáng căn phòng, tracking origin, số người chơi và camera path.

**Không so Editor Game View với headset build như hai phép đo tương đương.** XR runtime, compositor, GPU driver, graphics API, shader variants và thermal throttling có thể khác hẳn.

### 3.2. Ba cảnh chuẩn có mục tiêu riêng

| Cảnh workshop | Nội dung | Mục tiêu |
| --- | --- | --- |
| **XR-Lab-Static** | Phòng đơn giản, vài vật thể, một điểm nhìn cố định, không có VFX nặng. | Baseline frame timing, tracking đứng yên, kiểm render hai mắt. |
| **XR-Lab-Stress** | 30 vật thể động, 12 đèn trang trí, bóng đổ, khói gần camera và UI world-space. | Phát hiện GPU/CPU bottleneck, overdraw, shadow và stereo pass. |
| **XR-Lab-Interaction** | Controller ray, grab/throw, một cửa tương tác, audio cue, HUD cảnh báo. | Kiểm input/tracking, độ rõ ở tier Low và cảm giác tương tác. |

Đây là **cấu hình bài tập**, không phải một scene benchmark đã có sẵn trong mọi dự án. Dùng cùng route/head movement pattern, cùng số vật thể và hiệu ứng trên mọi tier. Nếu có người đứng đeo headset di chuyển ngẫu nhiên ở từng lượt, dữ liệu camera/occlusion và tracking **không còn đủ tương đương**; nên có bài thử đứng yên và bài thử chuyển động **riêng**.

### 3.3. Quy trình thu số liệu

1. Build/cài ứng dụng đúng target và kết nối công cụ profiler mà headset/runtime hỗ trợ.
2. Xác nhận **refresh rate**, render scale/eye target size, chế độ stereo và **app FPS** thực trước khi ghi số.
3. Chạy **warm-up** cho shader, asset streaming và nhiệt ban đầu; ghi tách cold start spike.
4. Chạy từng cảnh và thu ít nhất một cửa sổ đủ dài để tính **p50, p95, p99** của app frame interval, CPU/GPU times và missed frames.
5. Dùng công cụ compositor/runtime để quan sát **reprojected frames**, app submit rate và thông tin GPU nếu có.
6. Ghi **tracking valid sample ratio**, pose jump trong bài test đứng yên và thời gian phục hồi tracking sau che camera/đổi ánh sáng có kiểm soát.
7. So tier A/B **chỉ đổi một yếu tố** trước, sau đó thử tổng thể Low/Balanced/High.
8. Chạy **soak 10–20 phút** trên headset độc lập để thấy ảnh hưởng nhiệt/power; không công bố kết quả 30 giây đầu như hiệu năng bền.

**Lưu ý thống kê:** p95/p99 của app frame interval là phép đo khoảng thời gian giữa các frame cập nhật; p95/p99 GPU frame time phải đến từ **GPU timing**. Không tráo số `deltaTime` thành GPU ms. Frame compositor tạo thêm cũng không được đếm như frame render mới của Unity.

## 4. Tracking ổn định là gì?

**Tracking** gồm nhiều khía cạnh: hệ thống có pose hợp lệ không, độ nhiễu khi headset đứng yên, độ trễ pose so với chuyển động thật, thời gian lấy lại tracking sau gián đoạn, và độ chính xác trong không gian. Không thể kết luận toàn bộ “tracking tốt” bằng cách kiểm một biến bool.

| Chỉ số | Đo được gì? | Giới hạn |
| --- | --- | --- |
| **isTracked / trackingState** | Runtime có báo pose vị trí/hướng hợp lệ hay không. | Có thể vẫn có noise hoặc lag khi tracked=true. |
| **Valid tracking sample ratio** | Tỷ lệ mẫu cập nhật có đủ position+rotation. | Phụ thuộc tần suất sample và trạng thái runtime. |
| **Position/rotation delta đứng yên** | Pose biến thiên giữa các sample khi headset được giữ cố định. | Phải loại chuyển động vật lý thật, recenter và tracking-origin changes. |
| **Tracking reacquisition time** | Bao lâu từ lúc mất tracking đến lúc pose trở lại hợp lệ. | Cần điều kiện thí nghiệm và timestamp rõ. |
| **Pose-to-render latency** | Pose dùng cho hình ảnh đã cũ bao lâu. | Cần công cụ runtime hoặc đo ngoài, không suy từ delta pose đơn giản. |
| **Controller tracking** | Tay cầm còn vị trí/rotation hợp lệ không. | Không tự suy từ trạng thái headset; test riêng từng tay. |

### 4.1. Bài test headset đứng yên

1. Đặt headset **trên giá cố định, không đeo**, trong vùng tracking an toàn, có ánh sáng và texture môi trường đủ.
2. Không tự ý chặn camera/đổi tracking origin trong cửa sổ baseline.
3. Thu pose local của `XRNode.Head` trong khoảng **60 giây**, ghi phần trăm mẫu có position+rotation hợp lệ.
4. Tính **delta giữa hai pose liên tiếp**; đặt ngưỡng **2 cm** và **2°** như **ngưỡng cảnh báo minh họa**, không phải chuẩn tracking của mọi headset.
5. Ghi pose jump, số lần mất tracking và thí nghiệm lặp lại sau khi giảm/tăng chất lượng.
6. Lặp ở **ánh sáng tối**, **ánh sáng chói**, khi che một phần cảm biến **theo hướng dẫn an toàn của hãng**, và sau khi recenter. Ghi rõ mỗi điều kiện.

**Không nhầm:** delta pose lớn trong lúc **đầu đang di chuyển** là chuyển động bình thường; không được tính thành jitter. Ngược lại, tracked=true không chứng minh latency thấp. Khi recenter hoặc tracking origin thay đổi, pose local có thể nhảy hợp lệ; phải đánh dấu sự kiện này và tách khỏi lỗi độ ổn định.

### 4.2. Tracking drop liên quan GPU hay môi trường?

Nếu GPU p95 cao và app frames bị bỏ, người chơi có thể thấy world judder/latency **dù runtime tracking còn tốt**. Ngược lại, headset có thể mất tracking do thiếu ánh sáng/che cảm biến trong lúc GPU vẫn có đủ headroom. Muốn xác định nguyên nhân:

- Đặt **tracking valid** cạnh **GPU app time, compositor reprojection và app missed frames** trong cùng cửa sổ.
- Lặp bài test đứng yên khi GPU workload nhẹ/nặng **không đổi môi trường**.
- Lặp điều kiện ánh sáng/occlusion khi GPU workload giữ nguyên.
- Nếu tracking drop theo ánh sáng thay vì GPU tải, giảm bóng đổ của game có thể **không sửa được lỗi tracking**.

**Ưu tiên trải nghiệm và an toàn:** không buộc người thử liên tục vận động khi cảnh giật, không bật chuyển động camera nhân tạo chỉ để “kiểm stress” nếu dễ gây say XR. Khi tracking mất, gameplay cần **dừng tương tác nguy hiểm hoặc đưa ra trạng thái an toàn**, không giả định pose cuối vẫn đúng để xử lý va chạm.

## 5. C# workshop: lấy mẫu frame interval và trạng thái tracking

Mục tiêu của script dưới đây là **giúp ghi một phần bằng chứng ngay trên thiết bị** khi không tiện mở mọi cửa sổ profiler. Nó thu hai nhóm dữ liệu:

1. `Time.unscaledDeltaTime` khi Unity đang chạy frame; tính p50/p95/p99 của **application frame interval** trên tối đa 900 mẫu gần nhất, và đếm mẫu vượt ngân sách theo refresh rate **do người thử nhập từ runtime**.
2. Cờ tracking và pose đầu từ `UnityEngine.XR.InputDevices`: tỷ lệ mẫu có **position+rotation hợp lệ**, số lần dữ liệu tracking không hợp lệ, và số pose jump vượt ngưỡng trong **bài thử headset thật sự đứng yên**.

**Không đo:** thời gian GPU, số compositor frames, motion-to-photon latency, mức sai lệch tracking so với không gian thật hoặc tracking của tay cầm. Những chỉ số đó cần profiler/runtime tools hoặc thiết bị đo tương ứng.

### 5.1. Script `XrFrameTrackingProbe.cs`

Gắn script lên một GameObject **không bị disable khi đổi scene kiểm thử**, hoặc chủ động tạo lại phép đo cho từng cảnh. Script không dùng `FindObjectOfType` hay cấp phát array mỗi `Update`; chỉ tạo mảng mới khi in báo cáo.

```csharp
using System;
using UnityEngine;
using UnityEngine.XR;

public sealed class XrFrameTrackingProbe : MonoBehaviour
{
    private const int MaxFrameSamples = 900;
    private const float IgnoreLongPauseSeconds = 0.25f;

    [Header("Enter measured display mode from XR runtime")]
    [SerializeField, Range(60f, 144f)]
    private float observedRefreshHz = 90f;

    [Header("Only true when headset is physically stationary")]
    [SerializeField]
    private bool stationaryTestMode;
    [SerializeField, Min(0.001f)]
    private float poseJumpMeters = 0.02f;
    [SerializeField, Min(0.1f)]
    private float poseJumpDegrees = 2f;

    private readonly float[] intervalsMs =
        new float[MaxFrameSamples];

    private int intervalCount;
    private int nextIntervalSlot;
    private int intervalsOverBudget;
    private int skippedPauseIntervals;
    private int trackingSamples;
    private int validPoseSamples;
    private int missingPoseSamples;
    private int stationaryJumpSamples;

    private InputDevice headDevice;
    private bool hadPreviousValidPose;
    private Vector3 previousPosition;
    private Quaternion previousRotation;

    private void OnEnable()
    {
        ResetMeasurement();
    }

    [ContextMenu("Reset XR measurement")]
    public void ResetMeasurement()
    {
        intervalCount = 0;
        nextIntervalSlot = 0;
        intervalsOverBudget = 0;
        skippedPauseIntervals = 0;
        trackingSamples = 0;
        validPoseSamples = 0;
        missingPoseSamples = 0;
        stationaryJumpSamples = 0;
        hadPreviousValidPose = false;
        headDevice = InputDevices.GetDeviceAtXRNode(XRNode.Head);
    }

    private void Update()
    {
        SampleFrameInterval();
        SampleHeadPose();
    }

    private void SampleFrameInterval()
    {
        float delta = Time.unscaledDeltaTime;

        // Lúc resume/scene loading có thể có khoảng rất dài.
        // Theo dõi riêng, không trộn vào cửa sổ frame
        // bình thường rồi gọi đó là GPU performance.
        if (delta <= 0f || delta > IgnoreLongPauseSeconds)
        {
            skippedPauseIntervals++;
            return;
        }

        float valueMs = delta * 1000f;
        intervalsMs[nextIntervalSlot] = valueMs;

        nextIntervalSlot =
            (nextIntervalSlot + 1) % MaxFrameSamples;
        if (intervalCount < MaxFrameSamples)
            intervalCount++;

        if (valueMs > 1000f / observedRefreshHz)
            intervalsOverBudget++;
    }

    private void SampleHeadPose()
    {
        trackingSamples++;

        if (!headDevice.isValid)
            headDevice =
                InputDevices.GetDeviceAtXRNode(XRNode.Head);

        if (!headDevice.isValid)
        {
            CountMissingPose();
            return;
        }

        bool hasTrackedFlag = headDevice.TryGetFeatureValue(
            CommonUsages.isTracked, out bool isTracked);
        bool hasTrackingState = headDevice.TryGetFeatureValue(
            CommonUsages.trackingState,
            out InputTrackingState state);

        InputTrackingState needed =
            InputTrackingState.Position
            | InputTrackingState.Rotation;

        bool validFlags = hasTrackedFlag
            && isTracked
            && hasTrackingState
            && (state & needed) == needed;

        if (!validFlags
            || !headDevice.TryGetFeatureValue(
                CommonUsages.devicePosition,
                out Vector3 position)
            || !headDevice.TryGetFeatureValue(
                CommonUsages.deviceRotation,
                out Quaternion rotation))
        {
            CountMissingPose();
            return;
        }

        validPoseSamples++;

        if (stationaryTestMode && hadPreviousValidPose)
        {
            float positionDelta = Vector3.Distance(
                previousPosition, position);
            float rotationDelta = Quaternion.Angle(
                previousRotation, rotation);

            if (positionDelta > poseJumpMeters
                || rotationDelta > poseJumpDegrees)
                stationaryJumpSamples++;
        }

        previousPosition = position;
        previousRotation = rotation;
        hadPreviousValidPose = true;
    }

    private void CountMissingPose()
    {
        missingPoseSamples++;
        hadPreviousValidPose = false;
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused)
            hadPreviousValidPose = false;
    }

    private void OnApplicationFocus(bool focused)
    {
        if (!focused)
            hadPreviousValidPose = false;
    }

    [ContextMenu("Print XR measurement summary")]
    public void PrintSummary()
    {
        if (intervalCount == 0)
        {
            Debug.Log("Chưa có frame samples hợp lệ.", this);
            return;
        }

        // Allocation chỉ xảy ra khi in báo cáo, không
        // xảy ra liên tục trong Update.
        float[] sorted = new float[intervalCount];
        Array.Copy(intervalsMs, sorted, intervalCount);
        Array.Sort(sorted);

        float validRatio = trackingSamples == 0
            ? 0f
            : 100f * validPoseSamples / trackingSamples;

        Debug.Log(
            "XR app intervals (ms): p50=" +
            Percentile(sorted, 0.50f).ToString("F2") +
            ", p95=" +
            Percentile(sorted, 0.95f).ToString("F2") +
            ", p99=" +
            Percentile(sorted, 0.99f).ToString("F2") +
            ". Samples=" + intervalCount +
            ", overBudgetCount=" + intervalsOverBudget +
            ", ignoredLongIntervals=" +
            skippedPauseIntervals +
            ". Head valid=" +
            validRatio.ToString("F1") + "%" +
            ", missing=" + missingPoseSamples +
            ", stationaryJumps=" + stationaryJumpSamples,
            this);
    }

    private static float Percentile(float[] sorted, float p)
    {
        int index = Mathf.Clamp(
            Mathf.CeilToInt(p * sorted.Length) - 1,
            0, sorted.Length - 1);

        return sorted[index];
    }
}
```

### 5.2. Đọc kết quả đúng cách

| Output | Có thể kết luận | **Không thể** kết luận |
| --- | --- | --- |
| p95 application interval = 13 ms | Khoảng thời gian cập nhật Unity phần lớn ≤13 ms trong cửa sổ đo. | GPU tốn đúng 13 ms hoặc headset nộp frame mới đúng 90 Hz. |
| `overBudgetCount > 0` | Có mẫu `deltaTime` vượt budget do người đo khai báo. | Mọi mẫu đều là lỗi GPU; có thể do CPU/VSync/loading. |
| Head valid = 99,5% | Phần lớn mẫu đọc được pose có cờ position+rotation hợp lệ. | Tracking chính xác dưới 1 mm hay latency motion-to-photon thấp. |
| Stationary jumps > 0 | Trong điều kiện đặt “đứng yên”, có pose delta vượt ngưỡng. | Chắc chắn lỗi headset: có thể giá đỡ rung hoặc vừa recenter. |
| Long intervals > 0 | Có khoảng `deltaTime` lớn bị tách riêng. | Chắc chắn OS pause: có thể scene load/CPU spike lớn. |

**Lưu ý về cửa sổ:** 900 mẫu gần nhất ở 90 Hz tương đương khoảng 10 giây nếu app thực sự chạy đều ở 90 FPS; ở 45 FPS là khoảng 20 giây. `intervalsOverBudget` trong code là số đếm **tích lũy kể từ Reset**, còn p95/p99 chỉ nằm trong **cửa sổ 900 mẫu gần nhất**. Không tính tỷ lệ over-budget của cửa sổ bằng `overBudgetCount / intervalCount` khi đã có hơn 900 mẫu; muốn thống kê tỷ lệ cùng cửa sổ, hãy thêm một ring buffer bool hoặc reset tại mỗi lượt capture.

### 5.3. Cảnh báo về API tracking

Script dùng `UnityEngine.XR.InputDevices`/`CommonUsages`, là một đường truy xuất pose phổ biến trong Unity XR. **Khả năng cung cấp cờ `trackingState` và `isTracked` phụ thuộc XR provider/runtime**. Nếu provider không cung cấp một feature, code mẫu đánh dấu mẫu **không đạt bộ điều kiện**; điều đó không tự chứng minh phần cứng mất tracking. Khi triển khai thật, đọc tài liệu OpenXR/provider tương ứng hoặc dùng API tracking phù hợp với XR Origin/XR Hands để xác định cờ chính xác.

**Không đem pose `devicePosition` này so trực tiếp với `transform.position` của camera XR mà không biết tracking origin.** Pose từ XR input thường là trong reference space riêng; XR Origin và camera hierarchy có thể thêm offset/recenter. Dữ liệu pose jump chỉ có nghĩa khi bạn giữ cùng reference space trong cửa sổ và loại mọi recenter.

### 5.4. Không log từng frame

`Debug.Log` mỗi frame có thể tạo GC/CPU overhead, làm tăng app frame interval và khiến kết quả đo tự sai. Dùng `PrintSummary` qua UI debug/ContextMenu khi phù hợp hoặc ghi summary một lần sau mỗi cửa sổ đo; với headset cần hỗ trợ thiết bị, có thể hiển thị panel XR debug dùng TextMeshPro/Canvas **không update chuỗi mỗi frame**. Profiler capture vẫn là nguồn dữ liệu chính cho chẩn đoán CPU/GPU.

## 6. Đo GPU/CPU và render hai mắt bằng công cụ phù hợp

### 6.1. Những gì Unity Profiler làm được

- **CPU Timeline:** xem Main Thread, Render Thread, Jobs, script callbacks, physics, XR plugin waits. Tách **active work** khỏi các marker chờ frame/present.
- **Rendering/Frame Debugger:** xem render pass, draw calls, materials/shadows và render target, hỗ trợ xác định lỗi stereo/eye texture. Frame Debugger **không** tự là GPU timer.
- **GPU Usage Profiler:** lấy GPU timings **nếu graphics API, runtime và device hỗ trợ**; trên một số XR device, hỗ trợ/độ tin cậy có thể bị giới hạn.
- **Memory Profiler/driver tools:** nhận biết render target size, texture residency, MSAA buffers và peak native/graphics memory.

Nếu GPU timings của Unity không khả dụng, hãy dùng **công cụ performance overlay/tracing của XR runtime hoặc GPU vendor** phù hợp. Những chỉ số như app GPU ms, compositor GPU ms, app missed frames và reprojection ratio có thể có tên khác nhau ở từng hãng. **Không tự suy GPU time từ số draw calls, FPS hoặc `Time.deltaTime`**.

### 6.2. Quy trình xác định CPU hay GPU giới hạn

```text
App frame miss ở 90 Hz?
         |
         +-- CPU Main/Render cao --> Scripts, physics,
         |                        culling, draw submission?
         |
         +-- GPU app time cao ----> Stereo eyes, shadows,
         |                        transparent overdraw,
         |                        pixel shaders, post FX?
         |
         +-- Cả hai thấp ---------> Compositor, frame pacing,
                                  XR runtime waits, I/O,
                                  tracking/driver timing?
```

Nếu app GPU p95 là **14 ms ở 90 Hz** và CPU p95 **7 ms**, GPU là ứng viên giới hạn rõ trong cảnh đó. Nếu CPU p95 **16 ms**, GPU p95 **8 ms**, hạ render scale có thể không tăng app submit rate. Nếu cả CPU/GPU dưới 11,11 ms nhưng runtime báo nhiều missed frames, phải xem **frame deadlines, scheduling, compositor và các spike**; p95 riêng chưa đủ giải thích p99 hoặc frame bị bỏ.

**Không cộng CPU p95 + GPU p95 như thể luôn nối tiếp.** Pipeline có thể overlap và p95 của hai chuỗi thậm chí đến từ **những frame khác nhau**. Cần trace/frame timeline cùng một lượt để xác định critical path.

### 6.3. So sánh stereo mode có kiểm soát

1. Xác nhận build/pipeline hỗ trợ cả hai mode; nếu không, ghi rõ **không thể so**.
2. Giữ scene, eye target resolution, refresh rate, foveation, MSAA, render scale, shaders và ánh sáng **như nhau**.
3. Chạy Multi Pass, lấy CPU Render Thread/GPU app ms, screenshots **mắt trái/phải**, frame miss và memory.
4. Chạy Single Pass Instanced/Multiview theo hỗ trợ, đo lại y hệt.
5. So **CPU submission cost và GPU ms** riêng; không chỉ nhìn “bớt draw calls”.
6. Kiểm các custom shaders/particles, post FX, full-screen passes và world-space UI không chỉ hiện một mắt hoặc sai depth.
7. Chọn mode ít lỗi stereo, đạt ngân sách bền vững trên thiết bị; ghi mode đã dùng vào báo cáo.

**Lỗi thường gặp:** texture sampler/screen UV trong shader custom không stereo-aware nên hiệu ứng hiện đúng ở mắt trái nhưng sai ở mắt phải. Một chế độ nhanh hơn mà mất depth/đúng hình là **không đạt**.

## 7. Chẩn đoán tracking và tương tác theo môi trường

### 7.1. Mẫu kiểm thử tách nguyên nhân

| Thí nghiệm | GPU workload | Điều kiện tracking | Mục tiêu |
| --- | --- | --- | --- |
| **A – baseline** | Thấp | Đủ sáng, headset đứng yên. | Xác định pose validity/jumps nền. |
| **B – GPU stress** | Cao | Giữ nguyên môi trường A. | Xem missed app frames tăng mà pose tracking vẫn hợp lệ không. |
| **C – ánh sáng xấu** | Thấp | Giảm ánh sáng theo mức an toàn. | Kiểm khả năng mất tracking do môi trường. |
| **D – recenter** | Thấp | Thực hiện recenter có timestamp. | Phân biệt thay đổi reference space với jump ngoài ý muốn. |
| **E – controller** | Thấp | Tay cầm che một phần/tự do di chuyển có kiểm soát. | Tách tracking tay cầm khỏi tracking đầu. |

Không cộng gộp số liệu **A/B/C/D/E** như một kết quả duy nhất, vì các điều kiện khác nhau. Ví dụ GPU p95 A 7 ms, B 13 ms và tracking lost C 5% **không chứng minh** GPU load là nguyên nhân tracking lost: C đổi điều kiện ánh sáng.

### 7.2. Tracking mất thì gameplay nên phản ứng ra sao?

Hệ tương tác phải có **trạng thái an toàn**: nếu pose tay không còn hợp lệ, ngừng ray grab/hit dựa trên vị trí tay cũ; nếu vị trí headset mất, ngừng các thao tác cần định vị chính xác, hiển thị hướng dẫn theo runtime UX khi phù hợp. Không dựa vào phép nội suy pose cũ vô hạn để điều khiển vật lý có thể gây tác động sai.

Với một game XR puzzle, có thể tạm dừng việc nhấc vật khi controller mất tracking, nhưng **không** tự reset toàn bộ scene/chuyển player location. Khi tracking được khôi phục, lấy pose hiện tại từ runtime và áp quy tắc restore/grab state rõ ràng.

### 7.3. Giảm chất lượng đồ họa không đồng nghĩa sửa tracking

Nếu tracking kém do bề mặt trơn/thiếu điểm nhận dạng hoặc quá ít ánh sáng cho camera inside-out, giảm particle thường **không** làm pose chính xác hơn. Hạ tier có thể giảm **application frame miss và độ trễ hiển thị cảm nhận**, nhưng cần sửa đúng **ánh sáng/occlusion/tracking origin** nếu nguyên nhân là hệ tracking.

**Báo cáo kết luận theo hai trục độc lập:** “app GPU p95 giảm từ 13,5 ms còn 9,2 ms ở 90 Hz” là cải thiện đồ họa; “mẫu pose thiếu giảm từ 4% xuống 0,2% khi tăng ánh sáng” là cải thiện điều kiện tracking. Không gán cả hai cải thiện cho một nút Low/High khi các lượt test khác điều kiện.

## 8. Chọn quality tier theo ngân sách XR

Quality tier là một bộ cấu hình được **kiểm chứng trên thiết bị**, không phải chỉ gọi `QualitySettings.SetQualityLevel(0)`. Đặc biệt với Unity URP/OpenXR, một số thông số (render scale, shadows, MSAA, renderer features) nằm ở **Render Pipeline Asset**, một số nằm ở **camera/Volume/scene**, và một số như foveated rendering có thể thuộc **runtime/vendor SDK**.

### 8.1. Thứ tự giảm hiệu ứng theo tác động cảm nhận

| Ưu tiên thử nghiệm | Thay đổi | Lợi ích GPU có thể có | Rủi ro XR cần kiểm |
| --- | --- | --- | --- |
| **1. Trang trí không thiết yếu** | Giảm khói hạt alpha phủ gần camera, bụi, sparks phụ. | Giảm overdraw fragment/pixel ở hai mắt. | Không tắt dấu hiệu đạn nguy hiểm hoặc vật tương tác. |
| **2. Fullscreen effects** | Giảm/tắt depth of field, motion blur, AO/post FX phụ. | Giảm pixel passes và bandwidth. | DOF/blur thường có thể gây khó chịu; không dùng để che frame miss. |
| **3. Realtime shadows** | Giảm distance/resolution, số đèn có bóng/cascades. | Giảm shadow map và shader cost. | Mất ground cues/độ sâu, khó nhận diện vị trí bàn tay/vật. |
| **4. Render scale** | Ví dụ 1,0 → 0,85 → 0,75 theo khả năng SRP. | Giảm số pixel raster/fragment. | Text thế giới, đường ray và cạnh vật thể có thể mờ. |
| **5. Geometry/LOD** | Giảm mesh complexity/tessellation/skinned mesh không cần thiết. | Giảm vertex/skin/bandwidth. | Pop-in ở gần mắt, flickering, culling giữa hai mắt. |
| **6. Băng thông và bộ nhớ** | MSAA/texture size/format, render target allocation. | Giảm memory bandwidth/peak GPU memory. | Aliasing khó chịu, texture kém sắc và shimmering khi di chuyển. |

Thứ tự trên là **điểm bắt đầu**, không phải luật cứng. Nếu profiler cho thấy shadows ngốn 5 ms nhưng smoke 0,2 ms, ưu tiên thử nghiệm shadows; không nhất thiết làm đúng thứ tự bảng. Hãy thay **một yếu tố** rồi đo GPU ms, visual correctness và tracking riêng.

### 8.2. Ma trận Low / Balanced / High (minh họa)

Giả sử game XR dùng **URP trên headset độc lập**. Các trị số sau là **cấu hình test giả định**, phải xác minh khả năng của headset và SRP đang chạy:

| Hạng mục | Low | Balanced | High |
| --- | --- | --- | --- |
| **Render scale theo pipeline** | 0,75 | 0,85 | 1,00 |
| **Shadow distance** | 8 m | 18 m | 30 m |
| **Realtime shadow casters** | Chỉ vật thiết yếu | Giới hạn | Nhiều hơn khi đủ headroom |
| **Additional lights** | Không có bóng hoặc rất ít | Một số đèn cần thiết | Nhiều nếu kiểm GPU đạt |
| **MSAA** | 2× hoặc mức khả dụng được test | 2×/4× theo thiết bị | 4× nếu memory/GPU đủ |
| **AO/DOF/motion blur** | Tắt loại không thiết yếu | Chỉ effect đã được test | Không mặc định bật mọi post FX |
| **Khói/debris phụ** | Bỏ lớp trang trí lớn | Mật độ trung bình | Đầy đủ theo art direction |
| **Foveated rendering** | Chỉ nếu runtime hỗ trợ và hình ảnh đạt | Tùy cơ chế/thiết bị | Không gán “off” là luôn đẹp hơn |
| **XR tracking/interaction** | **Giữ nguyên** | **Giữ nguyên** | **Giữ nguyên** |
| **HUD, ray, reticle, hit cue** | **Luôn đọc được** | **Luôn đọc được** | **Luôn đọc được** |

**MSAA** có thể hữu ích ở XR vì cạnh hình nhấp nháy khi đầu chuyển động, nhưng tăng MSAA cũng tăng memory/bandwidth và phụ thuộc renderer. Không tự coi **Low = MSAA tắt** là lựa chọn tốt nếu làm cảnh bị shimmer/khó chịu. Cần đo và xem qua kính thực tế.

### 8.3. Foveated rendering và eye tracking

- **Fixed foveated rendering** giảm mức xử lý ở ngoại vi theo vùng cố định khi runtime hỗ trợ.
- **Eye-tracked foveated rendering** có thể điều chỉnh vùng chất lượng theo gaze, nếu headset/cấp quyền/API hỗ trợ và người dùng đồng ý.
- Tính năng có thể phụ thuộc **XR runtime, graphics API, pipeline, render target mode**; không phải lúc nào cũng tương thích với mọi post FX/custom shader.
- Với eye tracking, phải tuân thủ **quyền riêng tư và quyền truy cập**, không tự thu/log gaze để benchmark khi chưa có đồng ý và mục đích rõ ràng.

**Không giả lập foveation bằng cách làm mờ ngẫu nhiên ngoại vi camera**: cảm nhận XR và thời gian render khác kỹ thuật hỗ trợ bởi phần cứng. Hãy bật tính năng chính thức theo provider, kiểm hình hai mắt và đo GPU time.

### 8.4. UI và tín hiệu an toàn không được suy giảm mù quáng

Trong workshop có một **tấm bảng hướng dẫn an toàn**, một ray pointer để chọn vật và một cảnh báo va chạm. Dù ở Low:

- Chữ vẫn đủ đọc ở khoảng cách và góc nhìn kiểm thử.
- Ray, reticle, viền vật được chọn và **tay/controller** phải rõ ràng.
- Cảnh báo vùng nguy hiểm vẫn giữ thời lượng, vị trí, tương phản.
- Không disable **XR Origin, camera tracking, input actions hoặc colliders gameplay** để lấy FPS.
- Không dùng camera shake hoặc hiệu ứng blur che lỗi frame/timing; chuyển động camera do phần mềm áp đặt có thể làm khó chịu.

Đối với **MR/passthrough** hoặc AR có occlusion, phải đo cả camera passthrough/compositor/runtime overhead (nếu công cụ hỗ trợ). Một app AR trên điện thoại có thể không render hai mắt; ma trận stereo của workshop này áp dụng cho **headset XR stereo**, không được copy nguyên sang handheld AR.

## 9. Cấu hình tier trong Unity và mã chuyển chất lượng an toàn

### 9.1. Thiết lập trong Editor trước khi dùng code

1. Xác định **Unity version + OpenXR Plugin + URP package** và kiểm plugin feature set cho target headset.
2. Trong **Project Settings > Quality**, chuẩn bị ba level tên **Low**, **Balanced**, **High** (hoặc tên do dự án thống nhất).
3. Nếu dùng URP, tạo **URP Pipeline Asset riêng** cho từng level và gán đúng asset trong quality settings theo phiên bản Unity.
4. Đặt render scale, MSAA, shadow distance/cascades, additional lights và renderer features trong **asset/renderer owner** thích hợp.
5. Phân lớp **essential gameplay visuals** và **optional decorative visuals** ngay trong prefab, không tắt cả GameObject có XR interaction hoặc damage logic.
6. Tạo profiles ScriptableObject cho những setting **runtime controller có quyền điều khiển**, như mật độ hạt trang trí và bật/tắt đèn phụ.
7. Test chuyển level **qua UI/điểm nghỉ**; kiểm có sự thay đổi render target/reallocation hoặc shader warm-up gây hitch không.
8. Profile **active pipeline asset, stereo mode, render target resolution và GPU ms**, không chỉ tin label “Low” trên menu.

**Không sửa trực tiếp một URP Pipeline Asset dùng chung giữa mọi tier** rồi mong nó tự khôi phục. Với SRP, chỉ gọi `SetQualityLevel` có thể không thay đổi những thông số nào **nếu quality level chưa trỏ tới các assets khác nhau**.

### 9.2. ScriptableObject `XrQualityTierProfile.cs`

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "XrQualityTier",
    menuName = "GAME_UNITY/XR/Quality Tier")]
public sealed class XrQualityTierProfile : ScriptableObject
{
    [Header("Exact level name in Project Settings > Quality")]
    public string qualityLevelName = "Balanced";

    [Header("Optional visuals only")]
    public bool showDecorativeVisuals = true;
    public bool showDecorativeLights = true;

    [Range(0.1f, 1f)]
    public float optionalParticleEmissionScale = 1f;
}
```

Tạo ba asset `XrTierLow`, `XrTierBalanced`, `XrTierHigh`; gán `qualityLevelName` khớp với tên trong Project Settings. Trường emission **chỉ được áp cho ParticleSystem trang trí**. Những particle hit cues hoặc hiệu ứng dẫn hướng VR được giữ **ngoài danh sách đó** hoặc có biến thể nhẹ nhưng vẫn đúng ý nghĩa.

### 9.3. MonoBehaviour `XrQualityTierController.cs`

```csharp
using System;
using UnityEngine;

public sealed class XrQualityTierController : MonoBehaviour
{
    [SerializeField] private XrQualityTierProfile[] tiers;
    [SerializeField, Min(0)] private int initialTier = 1;

    [Header("Visual-only objects; never XR Origin or gameplay")]
    [SerializeField] private GameObject[] optionalVisualRoots;
    [SerializeField] private Light[] decorativeLights;
    [SerializeField] private ParticleSystem[] optionalParticles;

    private float[] originalEmission;

    public int CurrentTierIndex { get; private set; } = -1;
    public int MaxTierIndex =>
        tiers == null ? -1 : tiers.Length - 1;

    private void Awake()
    {
        int count = optionalParticles == null
            ? 0 : optionalParticles.Length;

        originalEmission = new float[count];

        for (int i = 0; i < count; i++)
        {
            ParticleSystem system = optionalParticles[i];
            originalEmission[i] = system == null
                ? 0f
                : system.emission.rateOverTimeMultiplier;
        }
    }

    private void Start()
    {
        TryApplyTier(initialTier);
    }

    public bool TryApplyTier(int index)
    {
        if (tiers == null || index < 0
            || index >= tiers.Length || tiers[index] == null)
            return false;

        XrQualityTierProfile tier = tiers[index];
        int unityIndex = Array.IndexOf(
            QualitySettings.names, tier.qualityLevelName);

        if (unityIndex < 0)
        {
            Debug.LogWarning(
                "Quality level chưa cấu hình: " +
                tier.qualityLevelName, this);
            return false;
        }

        if (CurrentTierIndex == index)
            return true;

        // Chỉ đổi theo UI/điểm chuyển được phép;
        // có thể tái tạo tài nguyên pipeline và gây hitch.
        QualitySettings.SetQualityLevel(unityIndex, true);

        if (optionalVisualRoots != null)
        {
            foreach (GameObject root in optionalVisualRoots)
            {
                if (root != null)
                    root.SetActive(tier.showDecorativeVisuals);
            }
        }

        if (decorativeLights != null)
        {
            foreach (Light light in decorativeLights)
            {
                if (light != null)
                    light.enabled = tier.showDecorativeLights;
            }
        }

        if (optionalParticles != null)
        {
            for (int i = 0; i < optionalParticles.Length; i++)
            {
                ParticleSystem system = optionalParticles[i];
                if (system == null)
                    continue;

                var emission = system.emission;
                // Tính lại từ baseline, không nhân chồng
                // Low -> Balanced -> Low.
                emission.rateOverTimeMultiplier =
                    originalEmission[i]
                    * tier.optionalParticleEmissionScale;
            }
        }

        CurrentTierIndex = index;
        return true;
    }
}
```

### 9.4. Cách ghép scene và giới hạn mẫu

- Tạo một `XRGraphicsManager` và gắn controller. Đưa ba profile theo thứ tự **Low → Balanced → High**. Đặt `initialTier` phù hợp thiết bị mục tiêu.
- Các đối tượng trong `optionalVisualRoots` phải **chỉ là hình ảnh trang trí**. Không chứa ray interactor, locomotion, controller driver, interaction collider, world-space menu cần thiết hoặc gameplay logic.
- `decorativeLights` chỉ gồm đèn phụ **không bắt buộc cho thị giác và an toàn**. Không tắt đèn chính làm mất khả năng thấy vật cản.
- `optionalParticles` chỉ gồm hệ hạt có thể giảm mật độ; không gọi `GetComponentsInChildren` mỗi frame để tự thay toàn bộ effect trong scene.
- Nếu VFX được instantiate sau khi `Awake`, ví dụ này **chưa tự đăng ký chúng**. Trong production, VFX factory cần nhận **current tier** khi spawn và áp baseline riêng cho prefab mới.
- Nếu một script khác cũng ghi `rateOverTimeMultiplier`, phải có **quyền sở hữu chung** hoặc thông báo tier changed rõ ràng; tránh tranh nhau ghi cùng property.
- `SetQualityLevel(..., true)` không đổi mọi thuộc tính XR của runtime. Foveation, refresh rate, dynamic resolution và một số OpenXR features có **API, permission và lifecycle riêng**.
- Nếu tier được đổi trong khi gameplay đang hoạt động, có thể xảy ra particle pop, render target allocation hoặc shader compilation. Chọn **menu/checkpoint/điểm không nhạy với chuyển động** và đo frame spike của chính lúc chuyển.

## 10. Chuyển tier tự động: chỉ khi có GPU data đáng tin

Một cơ chế tự điều chỉnh thiếu hysteresis có thể làm tier **nhảy liên tục High → Low → High** khi GPU dao động quanh ngưỡng. Trong headset, độ sắc nét/ánh sáng thay đổi bất ngờ giữa chuyển động đầu còn dễ gây khó chịu hơn ở game phẳng.

### 10.1. Điều kiện được phép auto-adjust

- Người chơi đã chọn **Auto**, hoặc product đã công bố chính sách tự giảm.
- Có **app GPU p95** hợp lệ từ runtime/profiler thích hợp; **không** dùng `Time.unscaledDeltaTime` như GPU time.
- Đã tách **CPU-bound**, tracking loss do môi trường và compositor reprojection khỏi trường hợp GPU quá tải.
- Dùng **nhiều cửa sổ** liên tiếp để quyết định; có **ngưỡng nâng thấp hơn nhiều** so với ngưỡng giảm.
- Có **cooldown** sau mỗi lần chuyển và loại frame chuyển tier/shader warm-up khỏi cửa sổ đánh giá.
- Không đổi trong cảnh nguy hiểm, thời điểm người chơi đang grab vật, teleport, recenter hoặc khi hệ tracking đang mất.
- Giới hạn bởi power/thermal policy và lựa chọn của người chơi; **không tự bật mức quality cao hơn** khi headset nóng chỉ vì workload giảm trong vài giây.

### 10.2. Chính sách ví dụ ở 90 Hz

Giả sử ngân sách `B=11,11 ms` và mỗi lần đánh giá tương ứng một **cửa sổ 5 giây** có GPU timing hợp lệ:

| Điều kiện | Ngưỡng ví dụ | Hành động |
| --- | --- | --- |
| **GPU p95 > 90% B** | `>10,00 ms` trong **3 cửa sổ xấu liên tiếp**. | Đề xuất hạ một tier, không hạ nhiều mức ngay. |
| **GPU p95 < 65% B** | `<7,22 ms` trong **8 cửa sổ tốt liên tiếp**. | Cân nhắc nâng một tier nếu nhiệt/comfort và user policy cho phép. |
| **Ở giữa hai ngưỡng** | `7,22–10,00 ms`. | Giữ tier đang chạy. |
| **Sau khi chuyển thành công** | **30 giây**. | Cooldown, thu số liệu mới sau khi warm-up. |
| **GPU timing không hỗ trợ** | Không có mẫu hợp lệ. | **Không tự quyết định**; cho người chơi chọn tier thủ công. |

Các ngưỡng chỉ là **giả định workshop**, không phải quy định của Unity hay headset. Nhiều ứng dụng XR cần headroom lớn hơn và phải kiểm missed frames/p99 chặt hơn; đo và điều chỉnh theo target thực. **Tracking drop** phải được báo điều tra riêng; không lạm dụng hạ tier như giải pháp cho camera tracking bị che.

### 10.3. Gate C# thuần để minh họa hysteresis

Đây là **logic ra quyết định**, không phải hệ thu GPU time. Nguồn dữ liệu đo phải cung cấp một mẫu tổng hợp **mỗi cửa sổ**, gồm GPU p95, cờ “GPU timing đáng tin và thật sự GPU-bound”, và cờ “runtime ổn định/không trong interruption”. Chỉ gọi `ConfirmApplied` khi `XrQualityTierController.TryApplyTier` thành công.

```csharp
public sealed class XrAdaptiveQualityGate
{
    private int badWindows;
    private int goodWindows;
    private float lastSwitchAt = float.NegativeInfinity;

    public int Recommend(
        int currentTier, int maximumTier,
        float gpuP95Milliseconds, float frameBudgetMs,
        bool validGpuBoundWindow, bool runtimeStable,
        float realtimeSeconds)
    {
        if (!validGpuBoundWindow || !runtimeStable
            || float.IsNaN(gpuP95Milliseconds)
            || float.IsInfinity(gpuP95Milliseconds)
            || gpuP95Milliseconds <= 0f
            || frameBudgetMs <= 0f
            || currentTier < 0 || maximumTier < 0)
        {
            badWindows = 0;
            goodWindows = 0;
            return currentTier;
        }

        if (realtimeSeconds - lastSwitchAt < 30f)
            return currentTier;

        if (gpuP95Milliseconds > frameBudgetMs * 0.90f)
        {
            badWindows++;
            goodWindows = 0;
            if (badWindows >= 3 && currentTier > 0)
                return currentTier - 1;
        }
        else if (gpuP95Milliseconds < frameBudgetMs * 0.65f)
        {
            goodWindows++;
            badWindows = 0;
            if (goodWindows >= 8
                && currentTier < maximumTier)
                return currentTier + 1;
        }
        else
        {
            badWindows = 0;
            goodWindows = 0;
        }

        return currentTier;
    }

    public void ConfirmApplied(float realtimeSeconds)
    {
        lastSwitchAt = realtimeSeconds;
        badWindows = 0;
        goodWindows = 0;
    }
}
```

**Ghép từ tầng điều phối:** 

```csharp
// Ví dụ tại thời điểm một GPU-metrics window đã kết thúc.
int proposed = gate.Recommend(
    controller.CurrentTierIndex,
    controller.MaxTierIndex,
    gpuP95FromRuntimeMs,
    1000f / actualHeadsetRefreshHz,
    gpuBoundMetricIsValid,
    xrRuntimeIsStable,
    Time.realtimeSinceStartup);

if (autoModeEnabled
    && proposed != controller.CurrentTierIndex
    && controller.TryApplyTier(proposed))
{
    gate.ConfirmApplied(Time.realtimeSinceStartup);
}
```

Đây là **snippet tích hợp**, không thể biên dịch độc lập nếu chưa khai báo `gate`, `controller` và nguồn đo GPU. Những tên biến đó cố ý nêu rõ **dependency phải được cấp từ runtime/tools**, thay vì bịa GPU time từ `deltaTime`. Nếu không có nguồn đo đáng tin, dùng tier **manual** hoặc preset theo thiết bị đã benchmark.

**Giới hạn:** gate chỉ quyết định có nên **đề xuất**; không thay việc lấy GPU p95 thực, thông số thermal, user lock, tracking safety và kiểm màn hình. Hạ từ Balanced xuống Low vẫn phải đo lại GPU p99/missed frames và độ rõ tương tác; không tự thông báo “đạt chuẩn 90 Hz” khi mới đổi tier.

## 11. Quy trình A/B trên headset thật và tiêu chí nghiệm thu

### 11.1. Tách bài đo đồ họa khỏi bài đo tracking

Với mỗi thay đổi render scale, shadows hoặc stereo mode:

1. Giữ **headset/refresh rate, scene, camera path, tracking environment và build version** như nhau.
2. Chạy ít nhất hai lượt ở mỗi setting, ghi cả **cold run** và **warm run** khi shader/asset loading ảnh hưởng.
3. Lấy **GPU application time**, CPU Main/Render time và dropped application frames từ **công cụ có hỗ trợ**.
4. Chụp ảnh/stereo captures hoặc kiểm trực tiếp qua kính cả hai mắt: UI, depth, particles, grab ray và edges.
5. Quan sát **graphics memory/peak** khi đổi chất lượng, không chỉ GPU ms.
6. Nếu thay đổi có tác động lớn, chạy **soak 10–20 phút** để phát hiện thermal throttling/battery power limits.

Sau đó làm **bài tracking riêng** với headset đặt cố định, điều kiện ánh sáng được kiểm soát. Không dùng kết quả “Low có ít pose jump hơn” để khẳng định GPU là nguyên nhân nếu lượt Low còn khác hướng đặt headset, thời gian sau recenter hoặc độ sáng.

### 11.2. Ví dụ mẫu báo cáo ngắn

| Mục | Nội dung cần ghi |
| --- | --- |
| **Thiết bị/firmware** | Model, OS/runtime version, nguồn pin/điều kiện nhiệt. |
| **Ứng dụng** | Unity/OpenXR/URP version, commit/build ID, scripting backend. |
| **Cấu hình render** | Active quality level, eye target size, render scale, stereo mode, MSAA, shadows, foveation. |
| **Mục tiêu** | 90 Hz app frame budget 11,11 ms, headroom nội bộ, tỷ lệ missed app frames cho phép. |
| **Kết quả** | App GPU p50/p95/p99, CPU Main/Render, dropped/missed frames, runtime reprojection, memory. |
| **Tracking** | Vị trí đặt headset, lighting, pose-valid ratio, jump counts, reacquisition; đánh dấu recenter. |
| **Visual QA** | Hai mắt đúng hình, UI đọc được, không shimmer khó chịu, ray/telegraph giữ nguyên. |
| **Kết luận** | Pass/fail từng tiêu chí, giả thuyết, đề xuất tier và bước thử tiếp theo. |

Các số `p95`, `p99` cần nêu **cửa sổ đo và cách lấy mẫu**. Mỗi chỉ số đến từ công cụ khác nhau có thể dùng **clock/domain khác nhau**, không mặc định sample GPU frame N ứng với đúng một record app `deltaTime` N nếu chưa căn thời gian.

### 11.3. Điều kiện từ chối một phương án chất lượng

Không chấp nhận tier chỉ vì GPU p95 giảm nếu:

- Hình một mắt bị đen, UV hoặc depth lệch khi chuyển stereo mode.
- Chữ, ray/controller hoặc tín hiệu nguy hiểm mờ/biến mất.
- Tăng peak memory tới mức app bị hệ điều hành đóng hoặc shader/texture streaming giật.
- Mức app frame misses/reprojection vẫn gây discomfort rõ ràng dù GPU median đẹp.
- Thay quality ngay khi đang di chuyển gây hitch dài, sai pose/camera hoặc làm văng vật đang grab.
- Giảm chất lượng không cải thiện bottleneck vì CPU/render submission mới là giới hạn.

**Đổi tần số màn hình không phải cùng loại với đổi chất lượng hình.** Nếu runtime hỗ trợ 72 Hz thay 90 Hz, ngân sách lý thuyết tăng từ 11,11 lên 13,89 ms; nhưng cảm nhận chuyển động, latency, sự hỗ trợ thiết bị và UX cũng thay đổi. Đây là một **quyết định sản phẩm/comfort cần kiểm thử riêng**, không phải “nâng budget miễn phí”.

## 12. Bài thực hành: chọn tier cho headset của dự án OrbitLab

**Bối cảnh giả định:** `OrbitLab` là trò chơi Unity dùng **URP + OpenXR**, có một scene phòng thí nghiệm stereo VR, UI world-space, một ray tương tác, khói trang trí và bóng đổ. Team test trên **một headset độc lập** ở chế độ **90 Hz**. Họ đã xác nhận GPU timings qua công cụ XR runtime phù hợp; các con số bên dưới **đều là dữ liệu giả định cho bài tập**, không phải benchmark của một hãng headset.

### 12.1. Dữ liệu đo đồ họa

Ba cấu hình được test riêng, cùng scene, camera path, nhiệt ban đầu và refresh 90 Hz:

| Quality tier | Render scale | App GPU p95 | App GPU p99 | CPU p95 | Missed app frames / 1.000 frames |
| --- | ---: | ---: | ---: | ---: | ---: |
| **High** | 1,00 | **13,6 ms** | **17,8 ms** | 7,1 ms | 180 |
| **Balanced** | 0,85 | **10,1 ms** | **11,7 ms** | 6,9 ms | 28 |
| **Low** | 0,75 | **8,0 ms** | **9,9 ms** | 6,7 ms | 8 |

**Chính sách nghiệm thu giả định:** GPU p95 cần không quá **95% budget** (để có một ít headroom), GPU p99 không vượt **100% budget**; số missed app frames cần được ghi và playtest, nhưng bảng này chưa quy định một ngưỡng phần trăm tự động pass/fail. Sau khi chọn tier, phải kiểm **UI/VR comfort/interaction**; chưa có dữ liệu visual QA nào được cho sẵn để tự kết luận toàn bộ bài đã pass.

Một lượt thí nghiệm riêng so **hai chế độ stereo** ở cùng render scale, cùng asset và cùng cấu hình:

| Stereo mode | CPU Render Thread p95 | App GPU p95 | Lưu ý |
| --- | ---: | ---: | --- |
| **Multi Pass** | 4,0 ms | 9,8 ms | Hình hai mắt đã kiểm không lỗi. |
| **Single Pass Instanced** | 2,7 ms | 9,4 ms | Shader custom chưa được xác minh bằng eye captures. |

**Không cộng kết quả stereo trên vào số GPU của Low/Balanced/High**: đây là lượt thử độc lập, có thể trùng/khác scene detail và không mô tả combined configuration.

### 12.2. Dữ liệu tracking độc lập

Headset được giữ trên giá cố định trong hai điều kiện khác nhau, mỗi bài thu **3.000 samples**:

| Điều kiện | Mẫu pose hợp lệ | Pose jumps vượt ngưỡng minh họa | GPU workload |
| --- | ---: | ---: | --- |
| **Đủ sáng, tracking origin không đổi** | **2.994 / 3.000** | 2 | Low, không thay đổi trong test. |
| **Thiếu sáng (thử nghiệm có kiểm soát)** | **2.880 / 3.000** | 30 | Low, giữ nguyên như lượt đủ sáng. |

Các ngưỡng jump trong bài là **2 cm hoặc 2° giữa hai pose liên tiếp** lúc headset thật sự đứng yên. Lượt thiếu sáng không khẳng định tracker của mọi hãng sẽ có kết quả này; nó chỉ phục vụ kỹ năng **tách điều kiện môi trường khỏi GPU quality tier**.

### 12.3. Câu hỏi

1. Tính budget ở **72 Hz, 90 Hz và 120 Hz**. Ở 90 Hz, ngưỡng GPU p95 95% budget và ngưỡng p99 100% là bao nhiêu?
2. Trong ba tier **High/Balanced/Low**, tier nào thỏa **đồng thời** tiêu chí p95 và p99 GPU đã đặt? Có đủ dữ liệu để khẳng định tier đó hoàn toàn đạt chuẩn shipping XR không?
3. Nếu High GPU p95 là 13,6 ms ở 90 Hz, mức vượt budget trung bình ở p95 là khoảng bao nhiêu ms và bao nhiêu phần trăm budget? Vì sao CPU p95 7,1 ms không loại trừ GPU-bound?
4. Từ **High → Balanced** và **Balanced → Low**, tính số mili giây và phần trăm giảm GPU p95 **trong từng phép so sánh riêng**.
5. Với render scale **1,00 → 0,85**, số pixel render target lý thuyết còn bao nhiêu phần trăm? Nếu mỗi mắt 1.832 × 1.920, hai mắt có bao nhiêu pixel trước khi scale?
6. Ở thí nghiệm stereo riêng, Single Pass Instanced giảm **CPU Render Thread p95** bao nhiêu mili giây và bao nhiêu phần trăm so với Multi Pass? Có được chọn ngay mà không kiểm shader cả hai mắt không?
7. Tính valid tracking ratio của bài **đủ sáng** và **thiếu sáng**. Có thể kết luận hạ render scale sẽ sửa mất tracking không? Vì sao?
8. Với adaptive gate, mỗi cửa sổ dài **5 giây**, trong trường hợp không có cooldown trước đó cần bao nhiêu giây đo liên tục vượt ngưỡng để **đề xuất hạ tier**? Cần bao nhiêu cho đề xuất **nâng tier**?
9. Thiết kế kế hoạch **thermal soak 15 phút** ở 90 Hz và điều kiện cố định. Những thông số nào phải được so ở phút 1, phút 5 và phút 15?
10. Xây bảng A/B để kiểm giả thuyết **khói alpha** gây GPU overdraw: giữ mọi thứ khác không đổi và test Off/On, kèm phương án Low vẫn giữ ray/UI/telegraph. Nêu khi nào phải rollback.

### 12.4. Gợi ý tự đối chiếu

- `1000/72 ≈13,89 ms`; `1000/90≈11,11 ms`; `1000/120≈8,33 ms`. Ở 90 Hz, p95 target bằng `0,95×11,11≈10,56 ms`, p99 limit `≈11,11 ms`.
- **High:** GPU p95 13,6 > 10,56 và p99 17,8 > 11,11 → không đạt. **Balanced:** p95 10,1 ≤10,56 nhưng p99 11,7 >11,11 → chưa đạt đồng thời. **Low:** p95 8,0 ≤10,56 và p99 9,9 ≤11,11 → **đạt hai tiêu chí thời gian GPU giả định**, nhưng cần visual/comfort/tracking/thermal QA.
- High vượt budget 90 Hz ở p95 khoảng `13,6−11,11=2,49 ms`, tương đương `2,49/11,11×100≈22,4%`. CPU p95 7,1 ms là một chỉ số khác, GPU vẫn có thể giới hạn throughput.
- High → Balanced giảm `13,6−10,1=3,5 ms`, khoảng `3,5/13,6×100≈25,7%`. Balanced → Low giảm `10,1−8,0=2,1 ms`, khoảng `2,1/10,1×100≈20,8%`. Đây không phải “tổng GPU savings” khi kết hợp hai thí nghiệm khác.
- Render scale 0,85 theo hai chiều cho `0,85²=0,7225`, tức còn **72,25% số pixel**, giảm lý tưởng **27,75%**. Hai mắt 1.832×1.920 có `2×1832×1920=7.034.880 pixel` trước khi scale; GPU ms không đổi theo pixel ratio tuyến tính.
- Stereo mode riêng: CPU Render Thread giảm `4,0−2,7=1,3 ms`, tương đương `1,3/4,0×100=32,5%`; GPU p95 giảm 0,4 ms trong phép thử. **Chưa chọn** Single Pass nếu chưa kiểm shader/eyes/depth.
- Đủ sáng valid ratio `2994/3000×100=99,8%`; thiếu sáng `2880/3000×100=96,0%`. Chỉ thay ánh sáng khi GPU workload giữ nguyên, vì vậy không thể gán cải thiện tracking cho quality tier.
- Gate mẫu: **3 cửa sổ xấu ×5 giây = 15 giây** để đề xuất hạ; **8 cửa sổ tốt ×5 giây = 40 giây** cho nâng, và **30 giây cooldown** sau lần áp tier thành công; các khoảng invalid không được tính.
- Thermal soak: ghi GPU/CPU p95/p99, app misses/reprojection, refresh thực, nhiệt/power, graphics memory và pose availability theo các mốc; không công bố chỉ số ở phút 1 là hiệu năng bền vững của phút 15.

## 13. Lỗi thường gặp trong XR profiling và chất lượng

| Triệu chứng/kết luận sai | Vì sao chưa đúng? | Phương án xử lý |
| --- | --- | --- |
| “Headset chạy 90 Hz, vậy app đạt 90 FPS.” | Compositor có thể reproject frame cũ. | Đo **app submitted frames, missed frames, reprojection ratio**. |
| “Time.unscaledDeltaTime = GPU time.” | Nó là khoảng thời gian frame game, chịu CPU/VSync/OS. | Dùng GPU timing thật từ runtime/profiler hỗ trợ. |
| “Hai mắt luôn tốn GPU đúng gấp đôi.” | Stereo mode, shared passes, shader và culling khác nhau. | Capture per-eye/total GPU, mode A/B. |
| “Single Pass chắc chắn nhanh và đúng.” | Custom shader/depth/UV có thể chỉ đúng một mắt. | Visual QA hai mắt + GPU/CPU trace. |
| “Giảm resolution 20% giảm GPU 20%.” | Scale hai chiều đổi pixel theo bình phương; nhiều chi phí không scale. | Tính `scale²` và đo GPU ms. |
| “Giảm particle count là đủ chữa khói.” | Quad lớn vẫn phủ nhiều pixel/overdraw. | Đo transparency coverage/shader, dùng variant đơn giản. |
| “CPU thấp ⇒ hết missed app frames.” | GPU/compositor/frame pacing còn có thể chậm. | Đo CPU/GPU/eye delivery cùng cửa sổ. |
| “Không có GPU timings ⇒ GPU đã rảnh.” | Thiết bị/API có thể không hỗ trợ timestamp. | Ghi **unknown**, dùng runtime tools hoặc test khác. |
| “Head pose thay đổi khi đi lại = jitter.” | Đó có thể là chuyển động thật. | Test trên giá cố định, tách stationary/motion. |
| “trackingState thiếu = headset hỏng.” | Provider có thể không cung cấp feature đó. | Kiểm XR provider, XR Origin/track API, metadata. |
| “Recenter gây pose jump, vậy tracking lỗi.” | Reference space đã đổi hợp lệ. | Đánh dấu recenter, reset baseline và so cửa sổ mới. |
| “Giảm GPU time sẽ sửa mất tracking khi tối.” | Thiếu ánh sáng/camera occlusion là nguyên nhân khác. | Cô lập môi trường tracking, GPU giữ nguyên để test. |
| “Low cho phép tắt ray/controller.” | Đây là input/interaction cần cho gameplay và an toàn. | Chỉ suy giảm visual trang trí, giữ core cues. |
| “Hạ tier xong FPS tăng, không cần test VR.” | Có thể mất stereo correctness, shimmer hoặc comfort. | Playtest trực tiếp cả hai mắt và UI. |
| “Frame đầu ổn nghĩa là chạy lâu ổn.” | Standalone headset có thể throttling khi nóng. | Thermal soak nhiều phút, đo cuối lượt. |
| “Auto đổi tier mỗi frame theo FPS.” | Gây oscillation, không biết CPU/GPU bottleneck. | GPU windows hợp lệ, hysteresis/cooldown/manual override. |
| “Quality level đổi là URP render scale đổi.” | Chưa chắc asset pipeline được gán khác nhau. | Kiểm active URP asset/eye target thực tế. |
| “Bật foveation là đủ cho mọi máy.” | Hỗ trợ/runtime/permission và shader có thể khác nhau. | Verify capability, privacy, per-eye QA và GPU cost. |

## 14. Checklist nghiệm thu workshop XR

- [ ] Ghi **headset, runtime, Unity/OpenXR/URP versions**, build mode và actual refresh rate.
- [ ] Tính ngân sách ms/frame ở tần số thật; xác nhận **app frame delivery** độc lập compositor refresh.
- [ ] Thu CPU Main/Render, **GPU app timing**, missed frames/reprojection khi thiết bị hỗ trợ; ghi rõ metrics thiếu.
- [ ] Đã phân biệt p95/p99 `deltaTime` với GPU p95/p99; không gán nhầm loại chỉ số.
- [ ] Đo đúng stereo mode và eye render target size; kiểm custom shader/UI/particles/depth **cả hai mắt**.
- [ ] Có A/B Multi Pass/Single Pass nếu platform hỗ trợ, không chọn chỉ theo draw calls.
- [ ] Tính pixel cost theo `renderScale²` nhưng **đo lại GPU ms** khi đổi resolution.
- [ ] Tách tracking pose-valid, stationary jitter/jump, reacquisition, recenter và controller tracking.
- [ ] Lặp bài tracking ở điều kiện ánh sáng khác, không gán GPU bottleneck cho lỗi tracking môi trường.
- [ ] Giữ **XR Origin, interaction input, ray, HUD, hit cues và cảnh báo an toàn** nguyên vẹn ở Low.
- [ ] Tier Low/Balanced/High liên kết đúng Quality Settings/URP assets, kiểm render scale/shadows/MSAA thực.
- [ ] Có một owner áp settings; optional VFX dùng **baseline** chứ không nhân chồng multiplier khi đổi tier.
- [ ] Nếu dùng auto, có GPU telemetry hợp lệ, user consent/lock, hysteresis và cooldown; không dùng app `deltaTime` giả GPU time.
- [ ] Đã đo hitch/reallocation và shader warm-up khi thay tier; không chuyển ở thời điểm XR tương tác quan trọng.
- [ ] Có visual QA trong headset, kiểm shimmering, blur, hand position và comfort khi di chuyển.
- [ ] Có bài thermal soak trên thiết bị độc lập; so phút đầu và phút cuối, cả graphics memory/peak.
- [ ] Báo số liệu từng **điều kiện độc lập**; không cộng GPU savings của các phép test riêng.
- [ ] Có báo cáo pass/fail và rollback nếu tier đạt GPU nhưng sai hai mắt/tracking/UX.

**Ghi nhớ:** XR cần đồng thời ba loại bằng chứng: **ứng dụng tạo frame đúng ngân sách**, **hai mắt hiển thị đúng**, và **tracking/interaction ổn định trong điều kiện thực tế**. Hạ shadows, VFX, render scale hay đổi stereo mode chỉ là giải pháp khi phép đo xác nhận bottleneck; đừng dùng quality tier để che lỗi tracking, và đừng đánh đổi tín hiệu an toàn hoặc sự thoải mái để lấy một con số FPS.

## Tài liệu tham khảo chính thức

- [Unity Manual — XR development](https://docs.unity3d.com/Manual/XR.html): kiến trúc XR và các nền tảng hỗ trợ.
- [Unity Manual — XR performance](https://docs.unity3d.com/Manual/xr-graphics.html): các cân nhắc stereo rendering và tối ưu đồ họa XR theo Unity version.
- [Unity XR Plug-in Management](https://docs.unity3d.com/Packages/com.unity.xr.management@4.4/manual/index.html): cấu hình các XR loaders/providers.
- [Unity OpenXR Plugin](https://docs.unity3d.com/Packages/com.unity.xr.openxr@1.13/manual/index.html): OpenXR, feature settings và thiết bị tương thích.
- [Unity Universal Render Pipeline](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.0/manual/index.html): pipeline settings, stereo rendering và asset configuration theo package.
- [Unity XR Interaction Toolkit](https://docs.unity3d.com/Packages/com.unity.xr.interaction.toolkit@3.0/manual/index.html): XR Origin, interactors và input/locomotion.
- [Unity Scripting API — InputDevices.GetDeviceAtXRNode](https://docs.unity3d.com/ScriptReference/XR.InputDevices.GetDeviceAtXRNode.html): lấy XR input device.
- [Unity Scripting API — CommonUsages](https://docs.unity3d.com/ScriptReference/XR.CommonUsages.html): tracking flags và pose features.
- [Unity Scripting API — InputTrackingState](https://docs.unity3d.com/ScriptReference/XR.InputTrackingState.html): các bit hợp lệ của pose.
- [Unity Scripting API — Time.unscaledDeltaTime](https://docs.unity3d.com/ScriptReference/Time-unscaledDeltaTime.html): frame interval theo thời gian không scaled.
- [Unity Scripting API — QualitySettings.SetQualityLevel](https://docs.unity3d.com/ScriptReference/QualitySettings.SetQualityLevel.html): chuyển quality level runtime.
- [Unity Manual — CPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerCPU.html): Main/Render Threads và các marker chờ.
- [Unity Manual — GPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerGPU.html): GPU timings và giới hạn nền tảng.
- [Unity Manual — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): truy render passes và draw calls.
- [Unity Manual — Memory Profiler](https://docs.unity3d.com/Manual/ProfilerMemory.html): bộ nhớ và tài nguyên đồ họa.

> **Lưu ý phiên bản:** stereo mode, OpenXR features, foveated rendering, eye target size, quyền truy cập tracking flags và GPU/compositor telemetry phụ thuộc **Unity Editor, package/OpenXR runtime, graphics API, firmware và headset**. Hãy đối chiếu tài liệu **đúng phiên bản dự án**, kiểm mode/metrics được runtime hỗ trợ và xác minh bằng player build trên thiết bị thực, không suy từ Editor hoặc từ số liệu giả định trong bài.
