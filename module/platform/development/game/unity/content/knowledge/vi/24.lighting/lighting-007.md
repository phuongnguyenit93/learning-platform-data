# Xử lý thay đổi ánh sáng theo thời gian hoặc trạng thái màn chơi

> **Chương:** Ánh sáng  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **ánh sáng thay đổi theo thời gian** (chu kỳ ngày–đêm, hoàng hôn, nhấp nháy) và **ánh sáng thay đổi theo trạng thái màn chơi** (báo động, mất điện, kết thúc nhiệm vụ).
2. Chọn đúng **Realtime**, **Baked** hoặc **Mixed Light**; hiểu vì sao đổi `Light.intensity` không tự tính lại lightmap, light probe hay reflection probe đã bake.
3. Thiết kế một bộ điều phối ánh sáng gồm đồng hồ mô phỏng, trạng thái gameplay, quy tắc ưu tiên và phép chuyển mượt.
4. Viết MonoBehaviour C# điều khiển `Light.color`, `Light.intensity`, hướng Directional Light và đèn báo động bằng giá trị tính theo thời gian.
5. Dùng `RenderSettings` đúng ngữ cảnh, phân biệt **ambient light**, ánh sáng trực tiếp, skybox, fog và exposure theo render pipeline.
6. Kết nối trigger/UI/gameplay event với bộ điều phối mà không để nhiều script tranh nhau ghi cùng thuộc tính ánh sáng.
7. Kiểm thử các mốc giờ, chuyển trạng thái, pause, chuyển scene và hiệu năng GPU bằng tình huống thực hành cụ thể.

## 1. Hai nguồn thay đổi ánh sáng trong gameplay

Xét một màn chơi 3D có sân ngoài trời và khu công nghiệp. Theo đồng hồ, mặt trời dịch chuyển: buổi trưa sáng, hoàng hôn vàng, ban đêm tối. Khi nhân vật bước vào vùng bị phát hiện, đèn khẩn cấp chuyển đỏ; khi mất điện, một số nguồn sáng nhân tạo tắt. Những thay đổi này xảy ra vì **hai nguyên nhân khác nhau**:

| Nguyên nhân | Câu hỏi của hệ thống | Ví dụ |
| --- | --- | --- |
| **Thời gian** | Ở mốc nào của ngày hoặc chu kỳ hoạt cảnh? | 06:00 bình minh, 12:00 trưa, 18:00 hoàng hôn. |
| **Trạng thái gameplay** | Chế độ chiếu sáng nào đang được yêu cầu? | `Normal`, `Alert`, `Blackout`. |
| **Sự kiện tức thời** | Điều gì vừa xảy ra? | Công tắc bật đèn, cửa mở, AI phát hiện Player. |
| **Cấu hình trình bày** | Ánh sáng có đủ rõ trên thiết bị/màn hình không? | Exposure, ambient, fog, hậu xử lý. |

**Đừng để từng NPC, công tắc và hệ thời tiết tự sửa `sun.intensity` một cách độc lập.** Khi nhiều script ghi vào cùng một `Light` trong `Update()`, kết quả phụ thuộc thứ tự chạy chứ không còn phản ánh một quy tắc thiết kế rõ ràng.

Kiến trúc đơn giản và dễ kiểm thử:

```mermaid
flowchart TD
    T[Đồng hồ ngày–đêm] --> C[SceneLightingController]
    E[Sự kiện báo động / mất điện / nhiệm vụ] --> C
    C --> P[Tính mục tiêu ánh sáng]
    P --> B[Nội suy trạng thái]
    B --> S[Directional Light / đèn cục bộ]
    B --> A[Ambient nếu được sở hữu]
    S --> R[Render Pipeline + GPU]
    A --> R
```

## 2. Chọn Realtime, Baked hay Mixed trước khi viết code

Unity có thể lưu ảnh hưởng ánh sáng theo nhiều phương thức. **Không phải mọi ánh sáng trông giống nhau trong Editor đều có thể đổi hoàn toàn khi chạy.**

| Light Mode | Phù hợp | Khi đổi intensity/color/transform ở runtime |
| --- | --- | --- |
| **Realtime** | Đèn báo động, đèn pin, đèn di chuyển, Directional Light cho ngày–đêm. | Thành phần **chiếu sáng trực tiếp realtime** có thể thay đổi; shadow và số đèn có thể tốn GPU. |
| **Baked** | Đèn kiến trúc tĩnh, nội thất không đổi; bề mặt được lightmap. | Lightmap/gián tiếp đã bake **không tự bake lại** khi script thay thuộc tính Light. |
| **Mixed** | Cần kết hợp phần bake và phần realtime theo pipeline/mode đã cấu hình. | Chỉ phần realtime được cập nhật động như kỳ vọng; phần đã bake vẫn phản ánh trạng thái lúc bake. |

Để thử bài học, dùng **Directional Light Realtime** cho mặt trời và **Point/Spot Light Realtime** cho báo động. Đặt chế độ phù hợp với pipeline/phiên bản dự án. Nếu muốn nhà máy có hai chế độ chiếu sáng tĩnh được bake riêng, có thể thiết kế **bộ lightmap/lighting scenario** và hệ chuyển có chủ đích; **không phải mọi phiên bản URP, HDRP hay Built-in đều có chức năng hoán đổi lightmap tự động chỉ bằng `Light.enabled`**.

### Các dữ liệu có thể vẫn giữ trạng thái cũ

- **Lightmap**: ánh sáng/bóng gián tiếp đã lưu ở texture trong lần bake trước.
- **Light Probe**: dữ liệu chiếu sáng gián tiếp được lấy mẫu cho vật thể động, phụ thuộc thiết lập bake.
- **Reflection Probe**: cubemap phản xạ có thể là baked, realtime hoặc được cập nhật theo chính sách riêng; không tự thay mỗi khi đèn đổi màu.
- **Skybox và ambient**: skybox đẹp không có nghĩa bầu trời, ambient probe, mặt trời và exposure đã đồng bộ vật lý với nhau.

Vì vậy, một scene có đèn đỏ báo động realtime nhưng tường vẫn hắt ánh sáng vàng từ lightmap là tình huống **có thể xảy ra**, không nhất thiết do mã đổi `Light.color` bị lỗi. Nếu mục tiêu là chuyển môi trường từ ngày sang đêm hoàn chỉnh, phải tính cả các lớp GI và reflection trong pipeline được chọn.

## 3. Mô hình chu kỳ ngày–đêm bằng thời gian chuẩn hóa

Giả sử một ngày trong game dài **120 giây thực**. Ta biểu diễn thời gian bằng `phase` trong khoảng `[0, 1)`:

| `phase` | Giờ giả định | Mốc hình ảnh |
| ---: | ---: | --- |
| `0.00` | 00:00 | Nửa đêm. |
| `0.25` | 06:00 | Mặt trời bắt đầu mọc. |
| `0.50` | 12:00 | Mặt trời lên cao nhất. |
| `0.75` | 18:00 | Mặt trời lặn. |
| Gần `1.00` | Gần 24:00 | Trở về nửa đêm. |

Cập nhật pha theo `Time.deltaTime`:

\[
p_{\text{mới}}=\operatorname{Repeat}\left(p_{\text{cũ}}+\frac{\Delta t}{T_{\text{ngày}}},\,1\right)
\]

Trong đó `T_ngày = 120 s`. Từ 12:00 (`p = 0.5`), sau **30 giây** thì pha tăng `30/120 = 0.25`, tức 18:00 (`p = 0.75`). Sau thêm 30 giây là 00:00 của ngày kế tiếp.

Một mô hình mặt trời đơn giản cho game giả lập:

\[
s(p)=\operatorname{Clamp01}\!\left[\sin\big(2\pi(p-0.25)\big)\right]
\]

`s` là hệ số chiếu sáng trực tiếp từ **0 đến 1**. Tại 06:00 và 18:00, `s = 0`; tại 12:00, `s = 1`. Đây là **đường cong nghệ thuật** để dạy cách điều khiển ánh sáng, **không phải mô phỏng thiên văn** theo mùa, vĩ độ hoặc độ cao mặt trời thật.

```mermaid
flowchart LR
    A[Pha thời gian p] --> B[Hệ số daylight s]
    B --> C[Intensity mặt trời cơ bản]
    B --> D[Màu hoàng hôn → màu ban ngày]
    C --> E[Nhân độ sáng theo trạng thái]
    D --> F[Light.color]
    E --> G[Light.intensity]
```

**Lưu ý về đơn vị:** `Light.intensity` có ý nghĩa và thang số khác nhau tùy loại Light, render pipeline và thiết lập đơn vị vật lý. Các con số trong bài là **giá trị để thử trong một scene cụ thể**, không gọi mặc định là lux hay candela áp dụng cho mọi pipeline.

## 4. Trạng thái gameplay và quy tắc ưu tiên

Giả sử chúng ta muốn ba chế độ chiếu sáng:

| Trạng thái | Hệ số độ sáng môi trường mô phỏng | Đèn báo động | Ý nghĩa |
| --- | ---: | --- | --- |
| `Normal` | **1.00** | Tắt | Đang chơi bình thường; ánh sáng thay đổi theo giờ. |
| `Alert` | **0.55** | Đỏ nhấp nháy | Có báo động; ánh sáng môi trường giảm theo cách dàn dựng điện ảnh. |
| `Blackout` | **0.04** | Tắt | Màn chơi rơi vào bóng tối có chủ ý. |

Các hệ số này là **quy tắc thẩm mỹ cho một demo**, không phải định luật vật lý. Trong một nhà máy thực tế, **mất điện không làm mặt trời bên ngoài yếu đi**: hệ thống sản phẩm nên điều khiển **nhóm đèn điện trong nhà**, không nhân toàn bộ ánh sáng tự nhiên với 0.04. Bài thực hành cố tình cho phép dim môi trường toàn scene để thấy rõ việc kết hợp thời gian và trạng thái; cần đổi cách phân nhóm khi áp dụng cho game thật.

Khi chuyển `Normal → Alert`, không nên đặt đèn đột ngột từ 1 xuống 0.55 nếu thiết kế muốn cảm giác dịu. Ta giữ **giá trị xuất phát**, **giá trị đích** và **thời gian chuyển trạng thái**, rồi dùng nội suy; có thể dùng `SmoothStep` để bớt gắt ở đầu/cuối. Khi chuyển mode mới giữa lúc đang fade, lấy giá trị **đang hiển thị** làm điểm bắt đầu của lần fade mới.

### Nếu nhiều hệ yêu cầu mode cùng lúc

Một trigger có thể yêu cầu Alert trong khi hệ nhiệm vụ yêu cầu Blackout. Cần một **bộ điều phối có chủ sở hữu** và chính sách ưu tiên, ví dụ:

`Blackout` (ưu tiên cao) > `Alert` > `Normal`.

Nên lưu những **yêu cầu đang hoạt động** theo nguồn, tính mode cuối cùng, rồi truyền **một mode** tới controller. Ví dụ cơ bản ở mục 6 chỉ triển khai thao tác `SetMode` **theo lời gọi cuối**, phù hợp demo với **một nguồn quyết định tại một thời điểm**; nó **không tự thực thi** hệ ưu tiên nhiều nguồn. Khi mở rộng cần tránh trường hợp một trigger thoát vùng gọi `Normal` và vô tình hủy Blackout vẫn còn hiệu lực.

## 5. Chuẩn bị scene và phân quyền điều khiển

Tạo scene `LightingStateDemo` trong một project Unity 3D:

1. Thêm `Ground` và vài mesh tường, material có phản ứng ánh sáng (ví dụ material **Lit** phù hợp pipeline). **Unlit shader không đổi độ sáng theo nguồn sáng** nên không thích hợp để đánh giá hiệu quả `Light.intensity`.
2. Tạo `Sun` là **Directional Light** ở chế độ Realtime, cho phép đổ bóng nếu thiết bị đích đáp ứng.
3. Tạo `AlarmLamp` là **Point Light hoặc Spot Light** Realtime, đặt gần máy móc/cửa, chọn màu đỏ; ví dụ mã sẽ điều chỉnh màu và intensity của nó.
4. Tạo GameObject rỗng `SceneLighting` và gắn component điều khiển viết ở mục 6. Gán `Sun` và `AlarmLamp` trong Inspector.
5. Nếu cần demo ambient, dùng **một** nơi điều khiển `RenderSettings` cho scene, hiểu rằng thay đổi ambient là **cấu hình cấp scene/toàn môi trường**, không chỉ một material.
6. Nếu project có baked lightmaps, thử một scene không bake GI trước để quan sát phần realtime rõ ràng; sau đó mới đối chiếu vấn đề GI ở mục 9.

**Quy tắc sở hữu:** chỉ `SceneLightingController` ghi `Sun.intensity`, `Sun.color` và `AlarmLamp.intensity` trong demo. Các trigger, UI Button, nhiệm vụ hoặc Timeline **gọi phương thức chuyển trạng thái**, không trực tiếp ghi những thuộc tính trên. Nếu Animator/Timeline cũng animate cùng Light, phải xác định ai nắm quyền trong từng khoảng thời gian.

## 6. C# hoàn chỉnh: đồng hồ ngày–đêm kết hợp trạng thái

Để công thức ngày–đêm dễ kiểm thử, tạo **`LightingMath.cs`**:

```csharp
using UnityEngine;

public static class LightingMath
{
    // phase = 0: nửa đêm; 0.25: bình minh;
    // 0.5: trưa; 0.75: hoàng hôn.
    public static float Daylight01(float phase)
    {
        float wrapped = Mathf.Repeat(phase, 1f);
        float sunHeight = Mathf.Sin(
            (wrapped - 0.25f) * 2f * Mathf.PI);
        return Mathf.Clamp01(sunHeight);
    }
}
```

Tạo **`SceneLightingController.cs`**:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

public enum LightingMode
{
    Normal,
    Alert,
    Blackout
}

public sealed class SceneLightingController : MonoBehaviour
{
    [Header("Light references")]
    [SerializeField] private Light sun;
    [SerializeField] private Light alarmLamp;

    [Header("Clock")]
    [SerializeField, Min(1f)] private float daySeconds = 120f;
    [SerializeField, Range(0f, 24f)] private float initialHour = 12f;
    [SerializeField] private bool runClock = true;

    [Header("Sun")]
    [SerializeField, Min(0f)] private float maxSunIntensity = 1.6f;
    [SerializeField] private Color middayColor = Color.white;
    [SerializeField] private Color twilightColor =
        new Color(1f, 0.55f, 0.25f, 1f);

    [Header("Local alarm light")]
    [SerializeField, Min(0f)] private float alarmMaxIntensity = 3f;
    [SerializeField] private Color alarmColor = Color.red;
    [SerializeField, Min(0f)] private float blinkCyclesPerSecond = 1.5f;

    [Header("Transition")]
    [SerializeField, Min(0f)] private float fadeSeconds = 2f;

    [Header("Optional ambient override")]
    [SerializeField] private bool writeFlatAmbient;
    [SerializeField] private Color dayAmbient =
        new Color(0.6f, 0.65f, 0.7f, 1f);
    [SerializeField] private Color nightAmbient =
        new Color(0.08f, 0.1f, 0.2f, 1f);

    private float dayPhase;
    private LightingMode activeMode = LightingMode.Normal;

    private float brightness = 1f;
    private float alarmWeight;
    private float fromBrightness = 1f;
    private float toBrightness = 1f;
    private float fromAlarm;
    private float toAlarm;
    private float fadeElapsed;

    private AmbientMode previousAmbientMode;
    private Color previousAmbientColor;
    private bool ownsAmbient;

    public LightingMode ActiveMode => activeMode;
    public float DayPhase => dayPhase;

    private void Awake()
    {
        dayPhase = Mathf.Repeat(initialHour / 24f, 1f);
        fadeElapsed = fadeSeconds;

        if (sun == null)
            Debug.LogWarning("Chưa gán Directional Light Sun.", this);
    }

    private void OnEnable()
    {
        // Chỉ một controller trong scene được sửa ambient toàn cục.
        if (writeFlatAmbient)
        {
            previousAmbientMode = RenderSettings.ambientMode;
            previousAmbientColor = RenderSettings.ambientLight;
            RenderSettings.ambientMode = AmbientMode.Flat;
            ownsAmbient = true;
        }

        ApplyLighting();
    }

    private void Update()
    {
        float dt = Time.deltaTime; // Tạm dừng khi timeScale = 0.
        if (runClock)
            dayPhase = Mathf.Repeat(
                dayPhase + dt / daySeconds, 1f);

        fadeElapsed += dt;
        float t = fadeSeconds <= 0f
            ? 1f : Mathf.Clamp01(fadeElapsed / fadeSeconds);
        float ease = t * t * (3f - 2f * t);

        brightness = Mathf.Lerp(
            fromBrightness, toBrightness, ease);
        alarmWeight = Mathf.Lerp(fromAlarm, toAlarm, ease);

        ApplyLighting();
    }

    public void SetMode(LightingMode nextMode)
    {
        if (nextMode == activeMode) return;

        // Nếu nhận lệnh mới khi đang fade, tiếp tục từ giá trị hiện tại.
        fromBrightness = brightness;
        fromAlarm = alarmWeight;
        activeMode = nextMode;

        switch (nextMode)
        {
            case LightingMode.Normal:
                toBrightness = 1f;
                toAlarm = 0f;
                break;
            case LightingMode.Alert:
                toBrightness = 0.55f;
                toAlarm = 1f;
                break;
            case LightingMode.Blackout:
                toBrightness = 0.04f;
                toAlarm = 0f;
                break;
        }

        fadeElapsed = 0f;
        if (fadeSeconds <= 0f)
        {
            brightness = toBrightness;
            alarmWeight = toAlarm;
            ApplyLighting();
        }
    }

    // Các hàm không có tham số dùng cho UI Button/UnityEvent.
    public void RequestNormal() => SetMode(LightingMode.Normal);
    public void RequestAlert() => SetMode(LightingMode.Alert);
    public void RequestBlackout() => SetMode(LightingMode.Blackout);

    public void SetClockRunning(bool shouldRun)
    {
        runClock = shouldRun;
    }

    public void SetHour(float hour)
    {
        dayPhase = Mathf.Repeat(hour / 24f, 1f);
        ApplyLighting();
    }

    private void ApplyLighting()
    {
        float daylight = LightingMath.Daylight01(dayPhase);

        if (sun != null)
        {
            // Với Directional Light, hướng chiếu theo trục forward.
            sun.transform.rotation = Quaternion.Euler(
                dayPhase * 360f - 90f, 160f, 0f);
            sun.color = Color.Lerp(
                twilightColor, middayColor, daylight);
            sun.intensity =
                maxSunIntensity * daylight * brightness;
        }

        if (alarmLamp != null)
        {
            // Sóng sáng chỉ chạy trong phần Alert đang có trọng số.
            float pulse = 0.55f + 0.45f * Mathf.Sin(
                Time.time * 2f * Mathf.PI * blinkCyclesPerSecond);
            alarmLamp.color = alarmColor;
            alarmLamp.intensity =
                alarmMaxIntensity * alarmWeight * pulse;
            alarmLamp.enabled = alarmWeight > 0.001f;
        }

        if (ownsAmbient)
        {
            Color ambient = Color.Lerp(
                nightAmbient, dayAmbient, daylight);
            RenderSettings.ambientLight = ambient * brightness;
        }
    }

    private void OnDisable()
    {
        if (!ownsAmbient) return;

        // Đưa ambient của scene về trạng thái trước demo.
        RenderSettings.ambientLight = previousAmbientColor;
        RenderSettings.ambientMode = previousAmbientMode;
        ownsAmbient = false;
    }
}
```

### Giải thích những chi tiết dễ sai

- **`Update` và `Time.deltaTime`:** đồng hồ tăng theo thời gian gameplay, không phụ thuộc số frame. Khi `timeScale = 0`, cả chu kỳ ngày–đêm, fade và nhấp nháy trong mẫu đều tạm dừng.
- **`dayPhase`:** chỉ nằm trong `[0, 1)` nhờ `Mathf.Repeat`; khi gọi `SetHour(24)` nó quay về 00:00.
- **`Light.transform.rotation`:** góc X trong ví dụ đặt hướng mặt trời ở phía đường chân trời lúc 06:00 và phía trên cao lúc 12:00. Đây là quy ước demo cho **Directional Light**, không phải mô phỏng hướng thiên văn hay công cụ vị trí mặt trời theo địa lý.
- **`Mathf.Lerp` kết hợp SmoothStep:** fade tính từ **giá trị đang hiển thị** tới đích, hoàn tất trong khoảng `fadeSeconds`; nếu gọi mode khác giữa lúc fade, lần chuyển mới không nhảy về trạng thái cũ.
- **Báo động nhấp nháy:** `pulse` nằm trong khoảng **0.10–1.00**, còn `alarmWeight` chuyển từ 0 đến 1. Mẫu điều khiển một **Point/Spot Light**, không cần tạo mới GameObject trong mỗi frame.
- **Ambient là tùy chọn:** khi `writeFlatAmbient` được bật, controller đổi **global ambient mode** sang Flat, thay `RenderSettings.ambientLight` rồi phục hồi khi bị disable. Chỉ dùng khi scene có **một chủ sở hữu ambient**; nếu một scene mới hoặc controller khác thay RenderSettings trong lúc này, việc restore có thể ghi đè thay đổi ấy.
- **Không tự cập nhật GI:** thay `RenderSettings.ambientLight` và `sun.intensity` không biến lightmap, light probes hoặc reflection probes đã bake thành realtime.

`OnEnable` chỉ chạy sau `Awake` đối với một GameObject được khởi tạo bình thường, nên `dayPhase` đã được gán trước lần áp ánh sáng đầu. Khi chọn `writeFlatAmbient` lúc đang Play, cần disable/enable component hoặc khởi tạo lại cơ chế sở hữu để nó ghi nhận trạng thái trước và bật Flat đúng vòng đời.

### Một ranh giới quan trọng trong scene thực

`Blackout` ở mẫu nhân hệ số lên **Directional Light và ambient** để dạy cơ chế state. Đây là hiệu ứng **darkening toàn scene**. Với màn chơi có khu ngoài trời và trong nhà, hãy tách:

- **Mặt trời**: chỉ phụ thuộc thời gian, không thay vì mất điện nội thất.
- **Đèn điện**: phụ thuộc công tắc/trạng thái điện và được nhóm theo khu.
- **Đèn khẩn cấp**: bật khi có báo động hoặc mất điện theo quy tắc điện dự phòng.
- **Ambient/skybox/exposure**: kiểm soát theo thiết kế hình ảnh của scene và pipeline.

Điều này cho phép áp dụng cùng bộ điều phối mà không biến một công tắc cầu dao thành thao tác làm trời tối ngoài sân.

## 7. Kết nối trạng thái từ gameplay, UI và trigger

Các public method `RequestNormal()`, `RequestAlert()` và `RequestBlackout()` có thể gắn với **UI Button > On Click** hoặc được hệ nhiệm vụ/AI gọi khi điều kiện thay đổi. UI chỉ gửi yêu cầu; **không** tự đặt `sun.intensity = 0.1f`.

Ví dụ tạo **`AlarmZone3D.cs`** cho một khu vực phát cảnh báo:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class AlarmZone3D : MonoBehaviour
{
    [SerializeField] private SceneLightingController lighting;

    private void Reset()
    {
        Collider zone = GetComponent<Collider>();
        zone.isTrigger = true;
    }

    private void OnTriggerEnter(Collider other)
    {
        if (lighting != null && other.CompareTag("Player"))
            lighting.RequestAlert();
    }

    private void OnTriggerExit(Collider other)
    {
        if (lighting != null && other.CompareTag("Player"))
            lighting.RequestNormal();
    }
}
```

**Thiết lập đúng điều kiện vật lý 3D:** GameObject chứa Zone có Collider `Is Trigger = true`; Player có Collider 3D và **cặp tương tác trigger phải thỏa điều kiện Rigidbody/physics của Unity** (thường có Rigidbody trên một bên), được phép phát event theo Layer Collision Matrix. Tag **Player** phải nằm trên GameObject của Collider được callback nhận hoặc script phải có quy tắc truy root hợp lệ. Không dùng `OnTriggerEnter2D` với Collider 3D.

Đây là mẫu **chỉ cho một zone**, không phải bộ quản lý chồng vùng. Nếu có nhiều AlarmZone hoặc một nhiệm vụ Blackout kéo dài, **thoát một Zone không được tự hủy yêu cầu của nguồn khác**. Khi ấy, dùng `LightingRequestCoordinator` quản lý tập yêu cầu, ưu tiên/timeout/owner của từng yêu cầu; chỉ coordinator gọi `SetMode` sau khi giải quyết xung đột.

### Khác biệt giữa đổi state và hoạt cảnh ngắn

| Tác vụ | Gợi ý chủ sở hữu |
| --- | --- |
| Ngày–đêm liên tục | Bộ đồng hồ/lighting controller. |
| Khu vực đang báo động | Hệ gameplay/state coordinator. |
| Một bóng đèn chớp khi bị bắn | Component đèn cục bộ với hiệu ứng ngắn hoặc animation. |
| Camera cutscene và ánh sáng sân khấu đã dàn dựng | Timeline/Animation trong khoảng nắm quyền hoặc yêu cầu preset từ controller. |
| Thay đổi sau khi Player hoàn tất nhiệm vụ | Quest manager gửi sự kiện đổi mode. |

Nếu cần **Timeline** điều khiển ánh sáng trong cutscene, hãy tạm ngừng hoặc chuyển quyền sở hữu thuộc tính mà Timeline đang animate; sau khi kết thúc hay skip phải **trả quyền lại và đồng bộ trạng thái**. Tránh đồng thời để Timeline animate `Light.color` và script trong `Update` ghi lại giá trị khác.

## 8. Đồng bộ ambient, skybox, fog và exposure

**Một đèn mặt trời thay đổi không đồng nghĩa toàn bộ bầu không khí đã thay đổi.** Độ sáng nền có thể đến từ skybox/ambient probe, ánh sáng gián tiếp, light probes, các đèn phụ và post-processing. Với cảnh 3D ngày–đêm, hãy xét chúng như những **lớp có quyền sở hữu khác nhau**.

| Lớp | Ý nghĩa | Khi cần cập nhật |
| --- | --- | --- |
| **Directional Light** | Hướng, màu và thành phần chiếu sáng trực tiếp. | Đổi theo đồng hồ; shadow realtime nếu bật và được hỗ trợ. |
| **Ambient Lighting** | Ánh sáng môi trường mang tính toàn cục, không cần một nguồn đèn cụ thể trong scene. | Có thể chuyển màu/độ sáng có kiểm soát; cách áp dụng phụ thuộc Ambient Source và pipeline. |
| **Skybox** | Hình nền bầu trời, có thể có shader thay đổi theo thời gian. | Chuyển tham số skybox hoặc material/volume thích hợp; ánh sáng ambient lấy mẫu từ skybox có thể **không tự cập nhật ngay**. |
| **Fog** | Màu và mật độ sương tạo chiều sâu không gian. | Thường chỉnh dần màu/density ở các giai đoạn chiều tối; phải bật fog và dùng cơ chế đúng pipeline. |
| **Exposure / Tonemapping** | Biến đổi hình ảnh cuối cùng, ảnh hưởng độ sáng nhìn thấy. | Điều chỉnh qua **Volume** hoặc cơ chế hậu xử lý tương ứng; có thể làm sự thay đổi Light ít rõ ràng. |
| **Lightmap, Light Probe, Reflection Probe** | Dữ liệu chiếu sáng/ánh xạ phản xạ đã tính hoặc được cập nhật riêng. | Có chính sách bake, đổi scenario hoặc cập nhật probe, **không** tự tính lại qua việc đổi Sun. |

Trong demo, chỉ khi bật `writeFlatAmbient`, controller mới chọn `AmbientMode.Flat` và thay `RenderSettings.ambientLight` theo ngày–đêm/trạng thái. Đây là cách **đơn giản để học**, nhưng có hai giới hạn:

1. **Global Ambient/Lighting Settings** có phạm vi scene và cách sử dụng khác nhau giữa Built-in, URP, HDRP. Một render pipeline có thể dùng ambient probe, sky scattering hoặc Volume riêng; không nên chuyển mọi project sang Flat chỉ để mã chạy giống nhau.
2. Thay đổi ánh sáng môi trường có thể cần quá trình cập nhật khác nếu dự án đang dựa vào **skybox-generated ambient probe**. `DynamicGI.UpdateEnvironment()` không phải nút “rebake mọi thứ”; chi phí và phạm vi cập nhật phụ thuộc hệ GI/pipeline/phiên bản. Không gọi nó **mỗi frame** chỉ vì mặt trời đang quay.

### Khi màn hình tự động bù sáng khiến ngày và đêm nhìn giống nhau

Trong URP/HDRP, **exposure hoặc auto exposure** có thể tăng độ sáng hình ảnh khi cảnh tối, khiến thay đổi `sun.intensity` không còn rõ như dự đoán. Hãy thử **khóa exposure** trong scene kiểm thử, rồi bật lại để đánh giá cảm giác cuối cùng. Tên component Volume và khả năng auto exposure phụ thuộc package/pipeline cụ thể.

Một cảnh chơi ban đêm vẫn cần **đọc rõ đường đi, HUD và mục tiêu tương tác**. Không nên chỉ giảm toàn bộ light về 0 rồi cho rằng đã đạt trải nghiệm tốt. Có thể dùng đèn dẫn đường, ánh sáng phụ có kiểm soát và UI không phụ thuộc hoàn toàn ánh sáng thế giới.

## 9. Baked GI, lightmap và các trường hợp không thể chỉ fade đèn

Một ví dụ dễ kiểm chứng:

1. Tạo phòng có tường tĩnh, một đèn **Baked/Mixed** màu vàng và bake lighting phù hợp project.
2. Trong Play Mode, giảm `Light.intensity` về 0.
3. Quan sát: tùy mode/pipeline, phần chiếu sáng realtime có thể giảm, nhưng **màu hắt vàng đã lưu trong lightmap** vẫn hiện trên tường.
4. Thử một **Realtime Light** chiếu trực tiếp lên đối tượng tương tự: phần trực tiếp thay đổi ngay; đổi lại phải chi phí render realtime.

| Nhu cầu | Phương án thường phù hợp | Điều cần cân nhắc |
| --- | --- | --- |
| Đèn báo động đỏ bật/tắt | Realtime Point/Spot Light, có thể thay mesh phát sáng cùng lúc. | Chi phí đèn/đổ bóng động và giới hạn additional lights. |
| Chu kỳ ngày–đêm liên tục | Directional Light Realtime, ambient/sky/exposure theo pipeline. | Lighting gián tiếp bake có thể không thay theo thời gian. |
| Phòng có hai trạng thái ánh sáng tĩnh rõ ràng | Bộ dữ liệu lighting scenario/lightmap được tạo trước, có hệ hoán đổi phù hợp. | Quản lý asset, light probes/reflection và độ tương thích phiên bản. |
| Đèn neon nhấp nháy không cần sáng mọi vật | Emissive material hoặc hiệu ứng đồ họa có kiểm soát; thêm Realtime Light nếu thật sự cần chiếu sáng. | **Emission không tự bảo đảm realtime GI** lên tường trong mọi pipeline. |
| Camera đi từ ngoài trời vào nhà | Exposure/Volume và nhóm đèn theo khu. | Tránh để global ambient hoặc auto exposure gây thay đổi không mong muốn toàn màn. |

**Phân biệt chiếu sáng với hiệu ứng phát sáng:** đặt Emission trên Material làm bề mặt nhìn sáng hơn; hiệu ứng Bloom có thể làm nó có quầng sáng, nhưng **không chứng minh bề mặt lân cận đã được chiếu sáng bằng GI realtime**. Nếu cần ánh sáng đỏ thực sự rọi lên tay nhân vật khi đi qua, cần nguồn chiếu sáng hoặc kỹ thuật phù hợp.

## 10. Thời gian, chuyển scene và tính ổn định

### Chọn clock theo ý đồ gameplay

| Clock | Phù hợp | Nếu không chú ý |
| --- | --- | --- |
| `Time.deltaTime` / `Time.time` | Ngày–đêm và đèn báo động dừng khi gameplay pause. | `Time.timeScale = 0` làm các hiệu ứng thời gian của mẫu dừng. |
| `Time.unscaledDeltaTime` / `Time.unscaledTime` | Hiệu ứng UI, cutscene hoặc trạng thái cảnh cần chạy dù pause. | Có thể làm ánh sáng tiếp tục đổi trong khi AI/vật lý đã dừng. |
| Đồng hồ mô phỏng do game quản lý | Đồng bộ save/load, fast-forward, lịch nhiệm vụ và nhiều scene. | Nếu mỗi scene tự tạo clock, thời gian có thể nhảy khi load. |
| Thời gian authoritative từ server | Gameplay nhiều người chơi cần một nguồn quyết định chung. | Mỗi client tự chạy daySeconds khác nhau gây lệch thời điểm báo động/ẩn nấp. |

Mẫu dùng `Time.deltaTime`, phù hợp **single-player**. Nếu game cần fast-forward, có thể tính pha từ **GameClock** riêng rồi gọi `SetHour` hoặc đặt một API `SetDayPhase`, thay vì nhân bừa `Time.deltaTime` trong nhiều script. Với save/load, lưu **giờ gameplay và mode đã được quyết định**, không chỉ lưu màu cuối cùng vì màu đó còn phụ thuộc công thức.

### Xử lý vòng đời scene

- Khi tải scene bằng **additive loading**, xác định scene nào sở hữu Directional Light và ambient. Hai controller cùng chỉnh `RenderSettings` có thể ghi đè nhau.
- Khi chuyển scene, `RenderSettings` và các Volume/camera có thể được thiết lập lại theo scene mới. Nếu cần chuyển mượt giữa các scene, dùng **lighting coordinator tồn tại xuyên scene** với quyền sở hữu rõ ràng hoặc tái áp ánh sáng sau khi tải xong.
- Khi controller bị disable, mẫu phục hồi `ambientMode/ambientLight` đã ghi nhớ. Đây là hành vi của **demo một owner**; ở game có nhiều scene, phải tránh khôi phục một giá trị cũ sau khi scene khác đã tiếp quản.
- Khi dùng prefab đèn được spawn ở runtime, chỉ bind và điều khiển những Light hợp lệ; dọn tham chiếu khi prefab bị hủy. Không tạo và hủy Point Light liên tục chỉ để mô phỏng nhấp nháy.
- Khi dùng Timeline, Animator hoặc cutscene, quản lý rõ chế độ **tạm nhận quyền** và **trả quyền** điều khiển Light, giống các hệ input/camera.

## 11. Đánh giá hiệu năng: đổi màu rẻ, bóng đổ có thể đắt

Thay một giá trị `Light.color` hoặc `Light.intensity` trên vài Light có thể ít tốn CPU, nhưng **tổng chi phí khung hình** còn phụ thuộc render pipeline, số nguồn sáng ảnh hưởng lên vật thể, shadow maps, overdraw, draw calls và phần hậu xử lý.

| Tình huống | Chi phí/rủi ro nổi bật | Chiến lược |
| --- | --- | --- |
| Một Directional Light có bóng đổ realtime | Shadow map, cascades, số object cast shadow. | Chọn chất lượng/shadow distance theo thiết bị, profile thực tế. |
| Hàng trăm Point Lights nhấp nháy | Additional lights, light culling, fragment shading; shadow cục bộ có thể rất đắt. | Chỉ bật đèn có ích; giảm số đèn đổ bóng, range và tần suất cập nhật. |
| Mọi frame gọi `DynamicGI.UpdateEnvironment()` | Công việc cập nhật môi trường/GI tốn kém hoặc không phù hợp pipeline. | Chỉ gọi theo những mốc lớn đã kiểm chứng, không theo từng `Update`. |
| Hệ thống liên tục tạo/hủy Light | Cấp phát, quản lý object và render state. | Pool hoặc giữ Light rồi điều chỉnh intensity/enabled. |
| Thay `RenderSettings` và Volume từ nhiều script | Kết quả không ổn định, chi phí cập nhật không cần thiết. | Một chủ sở hữu, cache reference, chỉ xử lý khi cần. |
| Đèn ngoài vùng nhìn vẫn có shadow | Tiêu tốn render dù không đóng góp đáng kể cho camera. | Light culling, layer/light layers theo pipeline, giảm shadow. |

Trong URP, giới hạn **additional lights**, cách render Forward/Deferred và cấu hình shadow ảnh hưởng kết quả. HDRP có cơ chế và độ phức tạp khác. **Đừng lấy một số lượng “đèn tối đa” cố định áp cho tất cả phiên bản/project**.

Đo bằng **Unity Profiler** (CPU/Rendering/Memory), **Frame Debugger** (draw/pass/light/shadow), công cụ GPU profiler nếu thiết bị hỗ trợ và **build trên phần cứng mục tiêu**. Ghi rõ: nền tảng, độ phân giải, số đèn, số đèn có shadows, pipeline/quality settings, FPS và frame time.

Một hiệu ứng “mất điện” tiết kiệm hiệu năng có thể đặt `Light.enabled = false` cho **nhóm đèn điện** thật sự không cần chiếu sáng, nhưng vẫn phải bảo đảm nguồn sáng dự phòng và gameplay nhìn rõ. Việc tắt nhiều Light có thể làm thay đổi danh sách nguồn sáng và chi phí culling; kiểm tra bằng Profiler thay vì mặc định “tắt là miễn phí”.

## 12. Kiểm thử công thức bằng NUnit và quan sát trong Play Mode

Vì `LightingMath.Daylight01` không phụ thuộc GameObject, nó thích hợp cho **Edit Mode test**. Tạo **`LightingMathTests.cs`** trong test assembly Unity Test Framework có tham chiếu assembly chứa mã gameplay:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class LightingMathTests
{
    [TestCase(0f, 0f)]     // 00:00
    [TestCase(0.25f, 0f)]  // 06:00
    [TestCase(0.50f, 1f)]  // 12:00
    [TestCase(0.75f, 0f)]  // 18:00
    [TestCase(1f, 0f)]     // 24:00 -> 00:00
    public void Daylight_ProducesExpectedMilestones(
        float phase, float expected)
    {
        Assert.That(
            LightingMath.Daylight01(phase),
            Is.EqualTo(expected).Within(0.0001f));
    }

    [Test]
    public void ThirtySecondsAfterNoon_IsSunset()
    {
        float startPhase = 12f / 24f;
        float phaseAfter30Seconds = Mathf.Repeat(
            startPhase + 30f / 120f, 1f);

        Assert.That(
            phaseAfter30Seconds,
            Is.EqualTo(0.75f).Within(0.0001f));
        Assert.That(
            LightingMath.Daylight01(phaseAfter30Seconds),
            Is.EqualTo(0f).Within(0.0001f));
    }
}
```

**Phạm vi test:** NUnit chỉ xác minh **toán thời gian**, không chứng minh material đang dùng shader Lit, `Light` được gán đúng, shadow của pipeline hoạt động hay ambient đã được update. Những phần này cần kiểm tra trong **Play Mode** hoặc một scene integration test có camera và mesh thật.

Trong Play Mode, bạn có thể tạm tắt `runClock` qua Inspector hoặc gọi `SetClockRunning(false)`, sau đó dùng một nút/UI test gọi `SetHour(6)`, `SetHour(12)` hoặc `SetHour(18)`. Gọi `RequestNormal`, `RequestAlert`, `RequestBlackout` và **đợi đủ `fadeSeconds` theo đồng hồ gameplay** trước khi so giá trị cuối. Không đọc `Light.intensity` ngay khi vừa gọi SetMode rồi kết luận nội suy bị lỗi.

## 13. Thực hành: sân nhà máy từ trưa tới báo động và mất điện

**Tình huống:** bạn thiết kế một màn chơi Unity 3D với ánh sáng ngoài trời thay đổi trong **120 giây/ngày giả lập**. Hệ nhiệm vụ có ba mode `Normal`, `Alert`, `Blackout`. Người học cần thấy rõ hai yếu tố **thời gian** và **trạng thái** kết hợp ra sao, đồng thời phát hiện khi baked lighting hoặc post-processing khiến kết quả không như mong muốn.

### Dữ kiện của bài

| Tham số | Giá trị cố định để đối chiếu |
| --- | --- |
| `daySeconds` | **120 s** cho 24 giờ gameplay. |
| `initialHour` | **12:00** khi vào Play Mode. |
| `maxSunIntensity` | **1.6** theo thang intensity của scene demo. |
| `fadeSeconds` | **2 s** theo `Time.deltaTime`. |
| Hệ số Normal | **1.00** |
| Hệ số Alert | **0.55**, báo động đỏ nhấp nháy. |
| Hệ số Blackout | **0.04**, đèn báo động tắt. |
| `alarmMaxIntensity` | **3.0** trong mode Alert. |
| `blinkCyclesPerSecond` | **1.5** chu kỳ/giây. |
| Sun Factor tại 00:00/06:00/12:00/18:00 | **0 / 0 / 1 / 0**. |

Đây là một **mô hình định lượng có chủ ý**, không phải khẳng định mọi Light của URP/HDRP sẽ có cùng độ sáng nhìn thấy ở mức intensity 1.6. Khi so phần giá trị, hãy đặt `writeFlatAmbient = false` nếu không cần kiểm tra ambient, khóa exposure nếu pipeline đang tự bù sáng, và đặt vật thể dùng material Lit.

### Phần A — Dựng scene và chu kỳ thời gian

1. Tạo một scene riêng, đặt `Ground`, vài thùng máy và vật thể có **material Lit**. Đặt `Sun` (Directional Realtime) và `AlarmLamp` (Point/Spot Realtime) vào scene.
2. Gắn `SceneLightingController` lên `SceneLighting`. Gán cả hai Light, xác nhận chúng **khác nhau** và không có script khác điều khiển cùng thuộc tính.
3. Cài các tham số theo bảng, bật `runClock`, bắt đầu Play Mode từ **12:00**. Quan sát mặt trời ở đỉnh đường chuyển động và các vật thể sáng trực tiếp.
4. Sau **30 giây gameplay**, kiểm tra đồng hồ chuyển tới **18:00** theo công thức và phần intensity trực tiếp từ Sun giảm về gần 0.
5. Để xem những mốc chính xác mà không cần đợi, tắt `runClock` rồi gọi lần lượt `SetHour(0)`, `SetHour(6)`, `SetHour(12)`, `SetHour(18)` qua một script/UI debug. Không dùng những lời gọi này trong mọi `Update()` vì sẽ khóa giờ.

### Phần B — Chuyển trạng thái

1. Đặt giờ **12:00**, giữ clock dừng, gọi `RequestNormal` và đợi mọi fade kết thúc: intensity Sun dự kiến **1.6**.
2. Gọi `RequestAlert`, quan sát Sun giảm mượt và `AlarmLamp` bật đỏ nhấp nháy. Sau **2 giây gameplay**, intensity Sun dự kiến **0.88** (`1.6 × 0.55`).
3. Giữa lúc đang fade từ Normal sang Alert, gọi `RequestBlackout`: màu/độ sáng không nên nhảy ngược về đầu chuyển động; một fade mới bắt đầu từ giá trị đang hiển thị. Khi hoàn tất, intensity Sun dự kiến **0.064** (`1.6 × 0.04`).
4. Gọi `RequestNormal` và đợi 2 giây để quay lại. Thử `Time.timeScale = 0`: với mã hiện tại, clock/fade và nhấp nháy cùng tạm dừng. Trả `Time.timeScale = 1` để khôi phục.
5. Gắn `AlarmZone3D` có Collider trigger và gán đúng controller. Cho Player đi vào/ra vùng; xác nhận `Alert` và `Normal`. Nếu test có nhiều zone hoặc Blackout đang hoạt động, **không dùng ví dụ trigger đơn giản như giải pháp ưu tiên hoàn chỉnh**.

### Phần C — Đánh giá baked light và chi phí

1. Tạo hoặc dùng một scene thử có đèn đã bake và lightmap, rồi đổi intensity. Ghi nhận bề mặt đã bake có thay đổi toàn bộ theo Light hay không; **không** áp kết luận của Realtime lên Baked/Mixed.
2. Nếu project cho phép, bật `writeFlatAmbient` trong scene test chỉ có **một** lighting owner. Quan sát vật thể ban đêm còn nhận ambient màu xanh tối dù Sun intensity bằng 0; sau khi tắt controller, xem ambient có trở về cấu hình trước không.
3. Kiểm tra skybox, fog và exposure: bật/tắt exposure tự động (nếu pipeline hỗ trợ) để thấy độ sáng màn hình có thể khác intensity của Light.
4. Mở Profiler/Frame Debugger, so cảnh có **1 đèn báo động không shadow** với cảnh có nhiều Point Light đổ bóng. Ghi số nguồn sáng, các pass/shadow, frame time và thiết bị/quality settings.
5. Thử chuyển scene hoặc tắt/bật controller, kiểm tra không xuất hiện hai script cùng điều khiển ambient và trạng thái sau khi quay về scene.

### Bảng tự đối chiếu

| Tình huống độc lập | Giá trị/hiện tượng kỳ vọng | Giả định |
| --- | --- | --- |
| 12:00, mode Normal, đã ổn định | `Sun.intensity = 1.6`. | Realtime Sun, clock tắt khi đo, không có script khác ghi. |
| 12:00, mode Alert sau khi fade xong | `Sun.intensity = 0.88`; AlarmLamp nhấp nháy đỏ. | Hệ số 0.55, đèn báo động đã gán. |
| 12:00, mode Blackout sau khi fade xong | `Sun.intensity = 0.064`; AlarmLamp tắt. | Hệ số 0.04. |
| 06:00 hoặc 18:00, mode Normal | `Sun.intensity ≈ 0`. | Hàm `Daylight01` của bài. |
| 00:00, bất kỳ mode nào | Intensity mặt trời trực tiếp bằng 0; đèn báo động **vẫn có thể sáng** nếu mode Alert. | Nguồn sáng cục bộ tách với Sun. |
| Bắt đầu 12:00, thời gian trôi 30 s trong ngày dài 120 s | Đến **18:00**; phase từ 0.50 sang 0.75. | Không pause hoặc chỉnh đồng hồ giữa chừng. |
| Giữ `timeScale = 0` | Clock và fade không tiến; pulse dùng `Time.time` dừng. | Mẫu dùng scaled time. |
| Đổi Baked Light nhưng lightmap đã bake | Thành phần GI bake có thể vẫn thể hiện dữ liệu cũ. | Không có hệ rebake/lighting scenario riêng. |

**Không cộng dồn các ca độc lập** khi tự đối chiếu. Ví dụ phải trở lại 12:00 rồi đợi fade hoàn tất trước khi tính 0.88; nếu đã để đồng hồ chạy tới 18:00, độ sáng Sun bằng 0 không chứng minh mode Alert sai. Với báo động nhấp nháy, **không có một intensity cố định** tại mọi thời điểm vì còn phụ thuộc pha sóng và thời gian hiện tại.

## 14. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
| --- | --- | --- |
| Đèn không thay đổi dù code chạy. | Field `sun`/`alarmLamp` chưa gán, Light bị component khác ghi đè. | Kiểm tra Inspector, log, Animator/Timeline và quyền sở hữu property. |
| Đổi Light nhưng mesh vẫn sáng như cũ. | Material **Unlit** hoặc bề mặt nhận chủ yếu baked GI. | Thử material Lit, Realtime Light và kiểm tra lightmap/ambient. |
| Ban đêm trời vẫn sáng mạnh. | Skybox/ambient probe/exposure vẫn ở chế độ ban ngày. | Kiểm tra Lighting Settings, Volume và pipeline, không chỉ `sun.intensity`. |
| Đèn báo động bật nhưng không rọi lên tường. | Point Light ngoài range, layer/lighting mask sai, shader Unlit, light bị culling hoặc dùng emission thuần. | Kiểm tra range, Light mode, material và giới hạn additional lights. |
| Đèn nhấp nháy giật theo FPS. | Dùng số frame hoặc đổi intensity ngẫu nhiên mỗi frame. | Dùng thời gian/sóng liên tục; với random flicker cần seed và tần suất rõ. |
| Fade chưa hoàn tất đã tính giá trị cuối. | Đọc intensity ngay sau `RequestAlert` khi `fadeSeconds > 0`. | Đợi đủ thời gian hoặc kiểm tra t theo phép nội suy. |
| Đi ra AlarmZone làm hủy Blackout. | Nhiều nguồn gọi trực tiếp `SetMode`, không có ưu tiên/owner. | Coordinator quản lý yêu cầu, không để trigger đặt Normal vô điều kiện. |
| Mất điện trong nhà làm cả ngoài trời tối. | Blackout đang nhân độ sáng Sun toàn cục. | Tách Sun tự nhiên khỏi nhóm đèn điện; demo chỉ có hiệu ứng stylized. |
| Ánh sáng gián tiếp không thay khi đổi realtime Light. | Lightmap/probe đã bake. | Dùng pipeline dynamic GI/scenario thích hợp, không kỳ vọng rebake tự động. |
| Chuyển scene làm ambient bị đổi ngược. | Controller cũ restore global settings sau khi scene mới sở hữu. | Một lighting coordinator/owner, phân định thứ tự load/unload. |
| Hiệu năng GPU thấp khi bật cảnh báo. | Nhiều đèn shadow và overdraw, shadow distance cao. | Profiler/Frame Debugger, giảm shadow/range/số light cần thiết. |
| Pause rồi đèn đứng yên ngoài ý muốn. | Code dùng `Time.deltaTime` và `Time.time`. | Nếu thiết kế yêu cầu vẫn chạy, thống nhất unscaled clock. |

### Câu hỏi tự kiểm tra

1. Vì sao cần tách đồng hồ thời gian và trạng thái báo động khi xử lý ánh sáng?
2. `Light.intensity` thay đổi trên Realtime và Baked Light khác nhau về kết quả hiển thị như thế nào?
3. `phase = 0.5` ứng với mấy giờ trong mô hình này, và `Daylight01` trả giá trị nào?
4. Sau 30 giây với một ngày dài 120 giây, 12:00 chuyển thành mấy giờ?
5. Vì sao tách `fromBrightness` và `toBrightness` lại hữu ích khi nhận mode mới giữa lúc fade?
6. Trong mode Alert, vì sao `AlarmLamp.intensity` không có một giá trị bất biến dù mode không đổi?
7. Vì sao chỉ bật emission/Bloom chưa chắc tường được chiếu sáng bằng GI realtime?
8. Tại sao `Time.timeScale = 0` làm fade và đèn chớp dừng trong mã mẫu?
9. Vì sao `RenderSettings.ambientLight` không nên được viết bởi nhiều MonoBehaviour độc lập?
10. Khi người chơi đi ra vùng Alarm nhưng nhiệm vụ Blackout vẫn còn, ai nên chọn mode cuối?
11. Vì sao `DynamicGI.UpdateEnvironment()` không phải giải pháp cập nhật môi trường ở mỗi frame?
12. Những yếu tố nào cần đo trên bản build để biết đèn báo động có quá tốn tài nguyên?

**Gợi ý:** (1) Hai nguồn điều kiện khác nhau và cần quy tắc kết hợp. (2) Realtime direct lighting có thể thay ngay; dữ liệu bake không tự cập nhật. (3) 12:00 và 1. (4) 18:00. (5) Fade mới bắt đầu từ giá trị đang hiển thị, tránh nhảy. (6) Còn hệ số sóng nhấp nháy. (7) Emission/Bloom mô tả bề mặt/quầng sáng, không bảo đảm nguồn chiếu sáng động. (8) Dùng scaled time. (9) Global state dễ bị tranh quyền và restore sai. (10) Coordinator theo ưu tiên/yêu cầu đang hoạt động. (11) Chi phí, phạm vi và hỗ trợ pipeline khác nhau; không tự rebake toàn bộ GI. (12) GPU/CPU frame time, shadow passes, số nguồn sáng, memory, độ phân giải, thiết bị và quality settings.

## Kết luận

Xử lý ánh sáng thay đổi trong Unity cần **một mô hình thời gian**, **quy tắc trạng thái gameplay** và **chủ sở hữu rõ ràng** cho những giá trị Light/ambient được điều khiển. Bộ điều phối có thể tính ngày–đêm bằng pha chuẩn hóa, nội suy từ trạng thái hiện tại sang `Normal`, `Alert` hoặc `Blackout`, rồi áp kết quả lên Directional Light và đèn cục bộ. Tuy nhiên, thay đổi thuộc tính Light **không tự cập nhật lightmap, light probe, reflection probe hoặc mọi thành phần bầu trời/hậu xử lý đã được cấu hình riêng**. Khi phân biệt Realtime/Baked/Mixed, phối hợp đúng render pipeline, quản lý pause/chuyển scene và đo hiệu năng trên thiết bị đích, hệ ánh sáng sẽ phục vụ gameplay ổn định thay vì chỉ trông đúng trong cửa sổ Editor.



