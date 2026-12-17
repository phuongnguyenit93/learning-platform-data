# Cung cấp tùy chọn giảm rung, chớp sáng và chuyển động camera

Một trò chơi Unity có thể tạo phản hồi rất “đã tay” bằng **rung tay cầm**, **lắc camera** lúc trúng đòn, **màn hình lóe sáng** khi nổ và **head bob** khi nhân vật chạy. Tuy nhiên, cùng hiệu ứng đó có thể khiến một số người chơi khó chịu, chóng mặt, mất định hướng hoặc khó nhận biết thông tin gameplay. Người chơi cũng có thể đang dùng chuột, điện thoại hoặc thiết bị không có tính năng rung. Vì vậy, **hiệu ứng tăng cảm giác mạnh không được là con đường duy nhất để truyền đạt một sự kiện quan trọng**.

Bài thuộc chương **Bản địa hóa và tiếp cận** của module **GAME_UNITY**. Phạm vi thực hành là cung cấp các tùy chọn **giảm/tắt rung, chớp sáng và chuyển động camera**, tích hợp vào scene, prefab, MonoBehaviour, UI, VFX và quản lý cấu hình người chơi. Nội dung bao gồm một kiến trúc C# đủ dùng để xây menu thật, xử lý hiệu ứng đang chạy và kiểm thử trên Player của thiết bị đích. Đây là hướng dẫn thiết kế trải nghiệm dễ tiếp cận, **không phải tư vấn y khoa hay chứng nhận một hiệu ứng chắc chắn an toàn với mọi người**.

**Sau bài học, bạn có thể:**

- Phân biệt **rung thiết bị (haptics/rumble)**, **lắc hình ảnh (camera shake)**, **chuyển động camera tự động** và **chớp sáng**.
- Thiết kế bộ tùy chọn độc lập với mặc định tiết chế, có thể điều chỉnh từ menu chính và trong lúc chơi.
- Lưu và phục hồi cấu hình bằng `PlayerPrefs`, đồng thời phát tín hiệu khi người chơi đổi lựa chọn.
- Viết lớp camera shake dùng **offset riêng**, có giới hạn biên độ và dừng ngay khi người chơi giảm mức hiệu ứng.
- Kiểm soát rung tay cầm theo cường độ/thời lượng, trả motor về 0 khi pause, disable hoặc mất quyền điều khiển.
- Thay hiệu ứng lóe bằng **biểu tượng, âm thanh, màu nhấn ổn định hoặc văn bản** mà không làm mất ý nghĩa gameplay.
- Kiểm tra mọi đường tạo hiệu ứng: gameplay, Timeline, Animator, Cinemachine, VFX, UI, post-processing và cutscene.
- Địa phương hóa nhãn tùy chọn, kiểm thử hiệu lực xuyên scene/build và đo các vấn đề còn sót bằng checklist có thể lặp lại.

## 1. Ba nhóm rủi ro không nên gộp thành một nút “Hiệu ứng”

| Nhóm hiệu ứng | Ví dụ trong Unity | Vấn đề có thể gây ra | Tùy chọn phù hợp |
| --- | --- | --- | --- |
| **Rung tay cầm/thiết bị** | Motor của gamepad, haptics từ va chạm hoặc tương tác. | Khó chịu khi rung kéo dài, ồn hoặc mất khả năng nhận biết mức rung. | **Cường độ rung 0–100%**, mặc định tiết chế, ngắt được ngay. |
| **Camera shake** | Camera dịch/chao nhẹ khi nổ, nhận sát thương, hạ cánh. | Khó giữ mục tiêu trong tầm nhìn, chóng mặt, mất phương hướng. | **Cường độ lắc camera 0–100%**, cho phép 0. |
| **Chuyển động camera tự động** | Head bob, sway, camera roll, camera tự quay theo mục tiêu, thay đổi FOV đột ngột. | Người chơi không trực tiếp điều khiển chuyển động thị giác. | **Giảm chuyển động camera**, tắt head bob/roll/zoom động không thiết yếu. |
| **Chớp sáng/nhấp nháy** | Full-screen hit flash, strobe, flicker, bloom/whiteout, các VFX lặp nhanh. | Khó chịu thị giác; nội dung chớp sáng còn có thể gây rủi ro với người nhạy cảm. | **Giảm chớp sáng**, cung cấp feedback tĩnh/nhẹ, hạn chế hiệu ứng ngay cả ở chế độ thường. |
| **Nhòe chuyển động** | Motion blur hậu kỳ, streak và smear trong cutscene. | Mất độ rõ nét khi camera/nhân vật di chuyển. | **Tắt motion blur** độc lập. |

**Không gộp rung tay cầm và rung camera vào cùng một thanh trượt.** Một người có thể muốn giữ rung tay cầm để nhận biết va chạm nhưng không muốn camera lắc; người khác có thể cần camera ổn định và hoàn toàn không dùng haptics. Các lựa chọn độc lập làm rõ kỳ vọng và dễ kiểm thử.

### Quy tắc ưu tiên

1. **Thông tin gameplay trước, hiệu ứng sau.** Nếu đòn tấn công cần được báo, hãy luôn có ít nhất một đường phản hồi không phụ thuộc flash/shake/haptics.
2. **Tắt nghĩa là thật sự tắt.** Khi chọn 0%, không cho một script phụ hoặc cutscene vẫn rung dù menu ghi “Tắt”.
3. **Giảm hiệu ứng lúc đang chạy.** Nếu người chơi tắt trong lúc nổ/camera shake, hiệu ứng đang phát cũng phải được dừng hoặc thay thế.
4. **Giữ quyền điều khiển của người chơi.** Chuyển động camera tự động chỉ nên tồn tại khi có mục đích và được kiểm soát; với XR, không tự ý ghi đè tracked head pose.
5. **An toàn nội dung không chỉ là sở thích.** Chế độ bình thường cũng cần tránh chuỗi chớp sáng không phù hợp; nút “Giảm chớp sáng” không miễn trừ việc kiểm duyệt nội dung hiệu ứng.

## 2. Thiết kế menu để người chơi tìm và dùng được

Đặt **Cài đặt → Khả năng tiếp cận / Chuyển động & hiệu ứng** ngay từ menu chính, rồi cho mở lại từ Pause khi game cho phép. Không buộc người chơi phải chịu một cutscene nhấp nháy trước khi tìm được nút tắt. Mọi điều khiển cần có nhãn rõ, giá trị hiện tại, phần mô tả ngắn và trạng thái focus để thao tác bằng gamepad/bàn phím/cảm ứng.

| Điều khiển hiển thị | Kiểu | Giá trị minh họa | Hành vi cần bảo đảm |
| --- | --- | --- | --- |
| **Cường độ rung tay cầm** | Slider | 0–100%, mặc định 0% trong ví dụ. | 0 nghĩa không gọi motor; thay đổi áp dụng với rung hiện tại. |
| **Cường độ lắc camera** | Slider | 0–100%, mặc định 25%. | 0 loại bỏ phần shake do gameplay. |
| **Giảm chớp sáng** | Toggle | **Bật** theo mặc định ví dụ. | Dùng biểu tượng/feedback không nhấp nháy thay các hiệu ứng trang trí. |
| **Giảm chuyển động camera** | Toggle | **Bật** theo mặc định ví dụ. | Tắt head bob, auto-roll và camera drift không thiết yếu. |
| **Tắt motion blur** | Toggle | **Bật** theo mặc định ví dụ. | Tắt hậu kỳ motion blur khi pipeline hỗ trợ. |
| **Khôi phục gợi ý** | Button | Tùy chọn. | Trả về profile mặc định đã công bố, không ẩn thay đổi. |

**Mặc định trên chỉ là cấu hình minh họa cho workshop.** Nhóm phát triển cần chọn profile theo đối tượng và kiểm thử thực tế; không coi 25% shake là mức an toàn được công nhận. Một game có thể chọn **0% camera shake mặc định** nếu điều khiển đòi hỏi độ chính xác cao hoặc đa số nội dung nhạy chuyển động.

### Trải nghiệm thay đổi cài đặt

- **Phải áp dụng ngay** để người chơi thấy hiệu quả, không cần restart scene.
- **Không tự trình diễn hiệu ứng chớp mạnh** khi người dùng mở menu hoặc kéo slider.
- Nếu có nút “Xem thử”, chỉ phát hiệu ứng **nhẹ, ngắn, có thể dừng** và không dùng chuỗi flash.
- Slider có thể điều khiển bằng d-pad/keyboard, có nhãn phần trăm, không chỉ phân biệt bằng màu.
- Một lựa chọn 0% phải có chữ **Tắt/Off**, không chỉ số nhỏ.
- Các điều khiển phải hoạt động khi `Time.timeScale = 0`, vì menu Pause thường dùng unscaled UI time.
- Đối với game có nhiều tài khoản/profile, quyết định rõ setting theo **thiết bị hay theo người chơi**, không ghi đè lẫn nhau.

## 3. Kiến trúc: một nguồn cấu hình, nhiều nơi tiêu thụ

Không nên cho từng prefab tự đọc `PlayerPrefs` mỗi frame. Hãy tạo **một nơi lưu profile**, một sự kiện thông báo thay đổi và các **adapter** cho từng loại hiệu ứng.

```mermaid
flowchart TD
    A["Menu khả năng tiếp cận"] --> S["ComfortPreferenceStore"]
    S -->|Changed| C["CameraShakeLayer / Cinemachine adapter"]
    S -->|Changed| H["GamepadRumbleDriver / haptics adapter"]
    S -->|Changed| F["HitFeedbackPresenter / VFX adapter"]
    S -->|Changed| M["HeadBob / MotionBlur / Cutscene adapters"]
    C --> P["Hiển thị camera đã điều chỉnh"]
    H --> Q["Motor thiết bị với cường độ giới hạn"]
    F --> R["Feedback thị giác thay thế"]
    M --> P
```

**Lớp gameplay** chỉ phát sự kiện có nghĩa: `PlayerDamaged`, `BossImpact`, `ItemCollected`, `DangerNearby`. **Lớp presentation** quyết định âm thanh, icon, particle, camera impulse hoặc haptics nào được phép bật theo cấu hình. Nhờ vậy, người chơi tắt rung camera không làm mất thông tin “đã trúng đòn”.

### Các yêu cầu hệ thống

| Yêu cầu | Thiết kế |
| --- | --- |
| **Phục hồi khi load scene** | Store sống ở mức ứng dụng; các consumer mới đọc `Current` khi `OnEnable`. |
| **Đổi giữa chừng** | Gửi `Changed`; consumer dừng tác dụng đang chạy nếu phải tắt ngay. |
| **Không rò sự kiện** | Đăng ký `OnEnable` và hủy `OnDisable`. |
| **Tính độc lập** | Rung, shake, flash và camera motion có field riêng. |
| **Không tạo file ngoài ý muốn** | Trong ví dụ, Unity quản lý `PlayerPrefs`; khi triển khai cloud có cơ chế đồng bộ khác. |
| **Nhiều hệ hiệu ứng** | Mọi đường shake/haptics/flash phải đi qua cùng policy hoặc adapter tương đương. |
| **Lựa chọn chưa hỗ trợ** | Vẫn không gọi haptics khi thiết bị không có motor; báo điều khiển không khả dụng nếu cần. |

Đừng dùng một singleton scene dễ bị Destroy khi đổi level rồi khiến các effect mặc định bật lại. Store C# thuần, được các adapter đọc khi tạo, giảm rủi ro này. Tuy nhiên, trạng thái lưu vào `PlayerPrefs` **không mã hóa**, không phù hợp lưu thông tin riêng tư hoặc dữ liệu bảo mật.

## 4. C# — lưu profile và phát sự kiện thay đổi

Tạo file runtime **`ComfortPreferenceStore.cs`**. Đây là ví dụ cho game **một người chơi trên một thiết bị**; đối với nhiều tài khoản hoặc cloud saves, hãy bổ sung scope của profile và chính sách đồng bộ.

```csharp
using System;
using UnityEngine;

[Serializable]
public struct ComfortPreferences
{
    public float CameraShakeStrength;  // 0..1
    public float ControllerRumbleStrength; // 0..1
    public bool ReduceFlashes;
    public bool ReduceCameraMotion;
    public bool DisableMotionBlur;

    public static ComfortPreferences RecommendedDefault =>
        new ComfortPreferences
        {
            CameraShakeStrength = 0.25f,
            ControllerRumbleStrength = 0f,
            ReduceFlashes = true,
            ReduceCameraMotion = true,
            DisableMotionBlur = true
        };
}

public static class ComfortPreferenceStore
{
    private const string Prefix = "comfort.v1.";
    private static bool loaded;
    private static ComfortPreferences current;

    public static event Action<ComfortPreferences> Changed;

    public static ComfortPreferences Current
    {
        get
        {
            if (!loaded)
                Load();
            return current;
        }
    }

    public static void Load()
    {
        ComfortPreferences defaults =
            ComfortPreferences.RecommendedDefault;

        current = Normalize(new ComfortPreferences
        {
            CameraShakeStrength = PlayerPrefs.GetFloat(
                Prefix + "cameraShake", defaults.CameraShakeStrength),
            ControllerRumbleStrength = PlayerPrefs.GetFloat(
                Prefix + "rumble", defaults.ControllerRumbleStrength),
            ReduceFlashes = PlayerPrefs.GetInt(
                Prefix + "reduceFlashes",
                defaults.ReduceFlashes ? 1 : 0) != 0,
            ReduceCameraMotion = PlayerPrefs.GetInt(
                Prefix + "reduceCameraMotion",
                defaults.ReduceCameraMotion ? 1 : 0) != 0,
            DisableMotionBlur = PlayerPrefs.GetInt(
                Prefix + "disableMotionBlur",
                defaults.DisableMotionBlur ? 1 : 0) != 0
        });

        loaded = true;
    }

    public static void Set(ComfortPreferences preferences)
    {
        if (!loaded)
            Load();

        current = Normalize(preferences);
        PlayerPrefs.SetFloat(
            Prefix + "cameraShake", current.CameraShakeStrength);
        PlayerPrefs.SetFloat(
            Prefix + "rumble", current.ControllerRumbleStrength);
        PlayerPrefs.SetInt(
            Prefix + "reduceFlashes", current.ReduceFlashes ? 1 : 0);
        PlayerPrefs.SetInt(
            Prefix + "reduceCameraMotion",
            current.ReduceCameraMotion ? 1 : 0);
        PlayerPrefs.SetInt(
            Prefix + "disableMotionBlur",
            current.DisableMotionBlur ? 1 : 0);

        // Áp dụng ngay cả trước khi người chơi đóng menu.
        Changed?.Invoke(current);
    }

    public static void ResetRecommended()
    {
        Set(ComfortPreferences.RecommendedDefault);
    }

    // Gọi khi đóng Settings hoặc bấm nút Lưu; không mỗi frame.
    public static void Flush()
    {
        PlayerPrefs.Save();
    }

    private static ComfortPreferences Normalize(
        ComfortPreferences value)
    {
        value.CameraShakeStrength =
            Normalize01(value.CameraShakeStrength);
        value.ControllerRumbleStrength =
            Normalize01(value.ControllerRumbleStrength);
        return value;
    }

    private static float Normalize01(float value)
    {
        if (float.IsNaN(value) || float.IsInfinity(value))
            return 0f;
        return Mathf.Clamp01(value);
    }
}
```

### Cách dùng và giới hạn

- `Current` tải lần đầu khi có consumer truy cập. Các MonoBehaviour cần **đọc khi `OnEnable`** vì `Load` không phát lại sự kiện cho subscriber mới.
- `Set` ghi giá trị in-memory qua PlayerPrefs API rồi phát `Changed` ngay. `Flush` yêu cầu ghi xuống thiết bị tại mốc hợp lý, chẳng hạn khi người chơi xác nhận hoặc đóng Settings; không gọi `Save()` sau mỗi lần thanh trượt di chuyển một pixel.
- `Normalize01` xử lý giá trị hỏng/NaN để không truyền cường độ không hợp lệ tới motor hoặc camera.
- `PlayerPrefs` thích hợp với lựa chọn nhỏ, không dùng để lưu password hay dữ liệu cần bảo mật. Giá trị lưu trữ có thể bị xóa khi uninstall, reset thiết bị hoặc thay profile.
- Tên khóa có hậu tố `v1` cho phép viết logic migration khi schema thay đổi; ví dụ chưa triển khai đồng bộ cloud hoặc conflict resolution.
- **Safety policy vẫn phải có ở hệ hiệu ứng.** Người chơi chọn `ReduceFlashes = false` không đồng nghĩa được phép phát mọi chuỗi flash không giới hạn.

## 5. C# — menu Slider/Toggle áp dụng ngay

Tạo Canvas menu chứa `Slider`, `Toggle` và nhãn TextMeshPro. Để ví dụ rõ ràng, file **`ComfortSettingsMenu.cs`** dùng **uGUI** (`UnityEngine.UI`) và các sự kiện `OnValueChanged` nối trong Inspector.

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class ComfortSettingsMenu : MonoBehaviour
{
    [SerializeField] private Slider cameraShakeSlider;
    [SerializeField] private Slider rumbleSlider;
    [SerializeField] private Toggle reduceFlashesToggle;
    [SerializeField] private Toggle reduceCameraMotionToggle;
    [SerializeField] private Toggle disableMotionBlurToggle;

    private void OnEnable()
    {
        ComfortPreferenceStore.Changed += Refresh;
        Refresh(ComfortPreferenceStore.Current);
    }

    private void OnDisable()
    {
        ComfortPreferenceStore.Changed -= Refresh;
        ComfortPreferenceStore.Flush();
    }

    private void Refresh(ComfortPreferences p)
    {
        if (cameraShakeSlider != null)
            cameraShakeSlider.SetValueWithoutNotify(
                p.CameraShakeStrength);
        if (rumbleSlider != null)
            rumbleSlider.SetValueWithoutNotify(
                p.ControllerRumbleStrength);
        if (reduceFlashesToggle != null)
            reduceFlashesToggle.SetIsOnWithoutNotify(p.ReduceFlashes);
        if (reduceCameraMotionToggle != null)
            reduceCameraMotionToggle.SetIsOnWithoutNotify(
                p.ReduceCameraMotion);
        if (disableMotionBlurToggle != null)
            disableMotionBlurToggle.SetIsOnWithoutNotify(
                p.DisableMotionBlur);
    }

    public void OnCameraShakeChanged(float value)
    {
        var p = ComfortPreferenceStore.Current;
        p.CameraShakeStrength = value;
        ComfortPreferenceStore.Set(p);
    }

    public void OnRumbleChanged(float value)
    {
        var p = ComfortPreferenceStore.Current;
        p.ControllerRumbleStrength = value;
        ComfortPreferenceStore.Set(p);
    }

    public void OnReduceFlashesChanged(bool value)
    {
        var p = ComfortPreferenceStore.Current;
        p.ReduceFlashes = value;
        ComfortPreferenceStore.Set(p);
    }

    public void OnReduceCameraMotionChanged(bool value)
    {
        var p = ComfortPreferenceStore.Current;
        p.ReduceCameraMotion = value;
        ComfortPreferenceStore.Set(p);
    }

    public void OnDisableMotionBlurChanged(bool value)
    {
        var p = ComfortPreferenceStore.Current;
        p.DisableMotionBlur = value;
        ComfortPreferenceStore.Set(p);
    }

    public void RestoreRecommended()
    {
        ComfortPreferenceStore.ResetRecommended();
        ComfortPreferenceStore.Flush();
    }
}
```

**Nối UI trong Inspector:** đặt hai slider `Min Value = 0`, `Max Value = 1`, Whole Numbers tắt. Nối sự kiện của từng slider/toggle với đúng method; nút “Khôi phục gợi ý” gọi `RestoreRecommended`. `SetValueWithoutNotify` tránh tạo vòng lặp khi store cập nhật menu. Với game có nhiều menu đang mở đồng thời, tất cả có thể đồng bộ bằng sự kiện `Changed`.

**Điểm cần thử:** sau khi chọn camera shake = 0, đóng panel rồi mở lại phải vẫn hiển thị 0; chuyển từ scene chiến đấu sang menu rồi quay lại không được khôi phục shake mặc định. UI cần có trạng thái focus/hit area đủ lớn, mô tả theo ngôn ngữ đã chọn và hoạt động khi `Time.timeScale = 0`.

## 6. C# — camera shake nằm trên một Transform offset riêng

Với camera game thường, nên tổ chức một **node chỉ dành cho lắc camera** để không tranh quyền cập nhật `Transform` với follow camera, Animator hoặc Cinemachine:

```text
PlayerCameraFollowRoot (do hệ follow/camera điều khiển)
└── CameraShakeOffset (chỉ script bên dưới được chỉnh localPosition)
    └── Camera (không bị script shake ghi đè trực tiếp)
```

Tạo file **`CameraShakeLayer.cs`**. Mỗi va chạm gửi `PlayImpact(intensity, duration)` tới component, nhưng camera chỉ dịch nhỏ và được **clamp** theo cấu hình. Script không tự lắc khi không có sự kiện.

```csharp
using UnityEngine;

public sealed class CameraShakeLayer : MonoBehaviour
{
    [SerializeField] private Transform shakeOffset;
    [SerializeField, Min(0f)] private float maxOffsetMeters = 0.025f;
    [SerializeField, Min(0.1f)] private float noiseFrequency = 14f;

    private Vector3 baseLocalPosition;
    private float remaining;
    private float fullDuration = 0.001f;
    private float authoredIntensity;

    private void OnEnable()
    {
        if (shakeOffset != null)
            baseLocalPosition = shakeOffset.localPosition;

        ComfortPreferenceStore.Changed += OnSettingsChanged;
    }

    private void OnDisable()
    {
        ComfortPreferenceStore.Changed -= OnSettingsChanged;
        ResetOffset();
    }

    // intensity: 0..1; duration: giây, không cộng dồn vô hạn.
    public void PlayImpact(float intensity, float duration)
    {
        if (!isActiveAndEnabled ||
            shakeOffset == null || duration <= 0f)
            return;

        float allowed =
            ComfortPreferenceStore.Current.CameraShakeStrength;
        if (allowed <= 0f)
        {
            ResetOffset();
            return;
        }

        authoredIntensity = Mathf.Clamp01(intensity);
        fullDuration = Mathf.Max(0.001f, duration);
        remaining = fullDuration;
    }

    private void LateUpdate()
    {
        if (shakeOffset == null)
            return;

        float setting =
            ComfortPreferenceStore.Current.CameraShakeStrength;
        if (remaining <= 0f || setting <= 0f)
        {
            ResetOffset();
            return;
        }

        // Hết rung kể cả khi game pause; không để offset mắc kẹt.
        remaining = Mathf.Max(
            0f, remaining - Time.unscaledDeltaTime);
        float envelope = remaining / fullDuration;
        envelope *= envelope;
        float amplitude =
            maxOffsetMeters * authoredIntensity * setting * envelope;

        float t = Time.unscaledTime * noiseFrequency;
        float x = Mathf.PerlinNoise(t, 3.4f) * 2f - 1f;
        float y = Mathf.PerlinNoise(t, 8.1f) * 2f - 1f;
        shakeOffset.localPosition = baseLocalPosition +
            new Vector3(x * amplitude, y * amplitude, 0f);
    }

    private void OnSettingsChanged(ComfortPreferences settings)
    {
        if (settings.CameraShakeStrength <= 0f)
            ResetOffset();
    }

    private void ResetOffset()
    {
        remaining = 0f;
        if (shakeOffset != null)
            shakeOffset.localPosition = baseLocalPosition;
    }
}
```

### Vì sao có nhiều giới hạn?

- Mỗi lần `PlayImpact` chỉ đặt lại một impulse với cường độ đã clamp. **Không cộng 20 impulse thành camera displacement khổng lồ** khi nhiều viên đạn chạm trong cùng frame.
- `maxOffsetMeters` là **trần kỹ thuật của bài mẫu** (2,5 cm theo quy ước 1 unit ≈ 1 m), không phải mức được chứng nhận an toàn. Có thể đặt nhỏ hơn hoặc bằng 0 theo sản phẩm.
- `Time.unscaledDeltaTime` khiến hiệu ứng **tắt dần cả khi Pause**. Nếu game muốn Pause dừng hiệu ứng ngay lập tức, gọi một phương thức dừng hiệu ứng từ flow Pause hoặc cho lớp presentation reset ở sự kiện đó.
- Khi setting chuyển thành 0, `OnSettingsChanged` đặt lại vị trí ngay thay vì chờ một va chạm kế tiếp.
- Chỉ chỉnh **localPosition của node offset**; không ép camera quay, roll, thay FOV hoặc chỉnh tracked HMD. Điều này làm thiết kế ít gây thay đổi thị giác hơn, **không tự chứng minh nó thoải mái cho mọi người chơi**.
- Node offset phải có quyền sở hữu riêng. Nếu Cinemachine/Animator cũng ghi `localPosition` của **chính node này** trong LateUpdate, kết quả phụ thuộc thứ tự update; hãy đổi hierarchy hoặc dùng adapter tích hợp đúng pipeline.

**Giới hạn quan trọng:** ví dụ dành cho **camera thông thường trên PC/mobile**, không dùng để lắc **tracked head camera trong XR**. Trong XR, camera phải đi theo pose của người dùng; các hiệu ứng chuyển động nhân tạo cần chính sách comfort riêng và không được ghi đè head tracking.

## 7. Kiểm soát Cinemachine, Timeline, Animator và cutscene

Một trò chơi thường có **nhiều nguồn camera motion**, không chỉ script ở mục 6:

| Nguồn | Ví dụ | Cách đưa về cùng chính sách |
| --- | --- | --- |
| **Cinemachine Noise** | Handheld noise trên virtual camera. | Nhân amplitude/frequency theo setting hoặc tắt noise ở profile giảm chuyển động. |
| **Cinemachine Impulse** | Va chạm kích hoạt global impulse listener. | Đặt impulse gain của listener theo mức shake; bảo đảm mọi virtual camera/camera output được kiểm soát. |
| **Head bob custom** | Sine offset trong `Update` khi chạy. | Nếu `ReduceCameraMotion` bật, trả node bob về baseline thay vì tiếp tục dao động. |
| **Weapon recoil/camera kick** | Camera ngửa lên khi bắn. | Tách recoil ảnh hưởng **aim/gameplay** và recoil chỉ tạo hình ảnh; không tắt hit registration vô tình. |
| **Camera roll/sway** | Camera nghiêng lúc nghiêng người hoặc di chuyển. | Giảm/tắt roll trang trí, giữ điều khiển và hướng nhìn người chơi. |
| **Dynamic FOV** | FOV thay đổi đột ngột khi sprint hoặc dash. | Cho tắt FOV pumping; thay bằng chỉ báo tốc độ khác. |
| **Timeline/cutscene** | Máy quay tự pan, zoom, rung, chuyển góc nhanh. | Có bản chuyển cảnh ít motion, skip hoặc cut nhẹ; setting phải tác động cả cinematic camera. |
| **Animator camera curves** | Animation làm camera giật. | Điều khiển layer/weight hoặc blend-out theo setting. |
| **Post-processing Motion Blur** | Mờ do vận tốc camera/vật thể. | Disable override motion blur ở profile runtime khi chọn “Tắt”. |

**Cinemachine API khác theo phiên bản:** các lớp và cách truy cập Noise/Impulse của Cinemachine 2.x và 3.x không đồng nhất. Bài đưa **hợp đồng tích hợp**, không giả định một đoạn code component áp dụng cho mọi package. Nếu game có Cinemachine, hãy viết một adapter đọc `ComfortPreferenceStore.Current`, giữ giá trị baseline của từng camera, áp multiplier vào đúng thành phần của **phiên bản đã cài**, và phục hồi khi đổi profile.

### Không phá logic gameplay khi tắt camera motion

Giả sử camera auto-turn để nhìn về phía một cánh cửa mở, giúp người chơi biết đường. Nếu tắt camera turn mà **không thêm chỉ báo**, người chơi có thể không nhận ra cánh cửa. Một phương án thay thế:

- Camera giữ quyền điều khiển của người chơi.
- Hiện **icon/mũi tên chỉ hướng**, âm thanh hoặc text “Cửa phía Bắc đã mở”.
- Nếu game cần buộc chuyển góc cho sự kiện kịch bản, cân nhắc cut/transition không lắc và có khả năng skip.

**Không tự hiểu `ReduceCameraMotion` là “khóa mọi chuyển động camera”.** Camera vẫn cần đi theo input của người chơi và hoạt động trong gameplay. Tùy chọn này giới hạn **chuyển động tự áp đặt, không thiết yếu**; không nên khiến người chơi không thể điều hướng.

### Motion blur và Volume profile

Nếu dùng URP/HDRP post-processing, xác nhận **motion blur override** nào thực sự chạy trên camera/Volume đang active. Thay đổi **runtime instance** của Volume profile hoặc API adapter thích hợp, không vô tình sửa **shared profile asset** làm ảnh hưởng mọi scene/material trong Editor. Cần kiểm tra override ưu tiên giữa Global/Local Volume; một checkbox “Tắt” không có tác dụng nếu Volume khác vẫn bật motion blur.

## 8. Chớp sáng: giảm nguồn phát, không chỉ giảm độ sáng

**Chớp sáng** có thể đến từ nhiều nơi và dễ **chồng lên nhau**:

- Damage flash toàn màn, vignette nhấp nháy, màn hình trắng khi nổ.
- Texture/material emissive đổi sáng–tối nhanh.
- VFX Graph hoặc Particle System tạo các đợt sáng lặp ngắn.
- Animator/Timeline bật tắt Light hoặc UI Image liên tục.
- Bloom/post-processing làm hiệu ứng sáng rộng hơn thiết kế ban đầu.
- Nhiều skill/effect chạy cùng lúc khiến nhịp lóe **cộng dồn** dù mỗi prefab riêng có vẻ nhẹ.

Các hướng dẫn khả năng tiếp cận nội dung phổ biến thường cảnh báo về **nhấp nháy nhanh, độ tương phản lớn hoặc vùng hình ảnh rộng**; một số phép đánh giá dùng mốc **không quá ba flash trong bất kỳ khoảng một giây** cùng các ngưỡng liên quan độ sáng/đỏ và diện tích. **Đây không phải công thức bảo đảm an toàn**, và không nên tự coi việc đếm ba flash là đủ: định nghĩa một flash còn phụ thuộc biên độ thay đổi độ sáng, vùng phủ và sắc độ. Trò chơi cần **thiết kế tránh chuỗi chớp gây rủi ro từ đầu**, rồi sử dụng phương pháp đánh giá phù hợp khi phát hành.

### Biến sự kiện thành phản hồi dễ nhận biết hơn

| Gameplay event | Feedback gây nhiều chuyển động/chớp | Phương án khi giảm hiệu ứng |
| --- | --- | --- |
| Nhân vật mất máu | Full-screen đỏ lóe nhiều lần, camera shake. | Thanh máu thay đổi, icon nhỏ hiện ổn định, âm thanh tùy chọn. |
| Boss dùng kỹ năng | Đèn cảnh báo chớp nhanh và bloom lớn. | Biểu tượng nguy hiểm rõ, telegraph mặt đất không nhấp nháy, âm thanh báo. |
| Thu thập vật phẩm | Whiteout + rung tay cầm. | Icon vật phẩm hiện tĩnh, text “Đã nhận”, âm thanh nhỏ. |
| Vụ nổ lớn | Màn trắng, flash nhiều lớp, zoom camera. | Particle ít sáng hơn, smoke/shape rõ, không ép camera. |
| Cửa mở trong cutscene | Camera giật/zoom liên tiếp. | Mũi tên mục tiêu, caption và transition ít motion. |
| Tín hiệu mất kết nối | UI nháy đỏ liên tục. | Banner đứng yên với icon, chữ và nút thử lại. |

**Không chỉ đổi white flash thành red flash.** Flash đỏ hoặc các màu bão hòa vẫn có thể có vấn đề; ưu tiên **phản hồi tĩnh, chuyển đổi mượt vừa phải và không phụ thuộc màu**. Một hit event cần được hiểu qua HP/text/icon/hit animation, không cần full-screen blink.

## 9. C# — gate hiệu ứng chớp và phản hồi thay thế

Tạo file **`HitFeedbackPresenter.cs`**. Ví dụ chủ động dùng **một icon nhỏ đứng yên** làm phản hồi chính; một `ParticleSystem` nhẹ là hiệu ứng **tùy chọn**. Khi bật giảm chớp sáng, system dừng particle đang chạy và giữ icon. Particle prefab ở chế độ thường **vẫn phải được tác giả xây không có strobe/flash nguy hiểm**.

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class HitFeedbackPresenter : MonoBehaviour
{
    [SerializeField] private Image hitIcon;
    [SerializeField] private ParticleSystem optionalAccentParticles;
    [SerializeField, Min(0.05f)]
    private float iconDurationSeconds = 0.65f;

    private float iconTimeRemaining;

    private void OnEnable()
    {
        ComfortPreferenceStore.Changed += OnSettingsChanged;
        if (hitIcon != null)
            hitIcon.enabled = false;

        OnSettingsChanged(ComfortPreferenceStore.Current);
    }

    private void OnDisable()
    {
        ComfortPreferenceStore.Changed -= OnSettingsChanged;
        StopOptionalParticles();
        iconTimeRemaining = 0f;
        if (hitIcon != null)
            hitIcon.enabled = false;
    }

    public void ShowHit()
    {
        // Icon nhỏ, không nhấp nháy; không phải ảnh phủ toàn màn.
        iconTimeRemaining = iconDurationSeconds;
        if (hitIcon != null)
            hitIcon.enabled = true;

        if (ComfortPreferenceStore.Current.ReduceFlashes)
        {
            StopOptionalParticles();
        }
        else if (optionalAccentParticles != null)
        {
            optionalAccentParticles.Play();
        }
    }

    private void Update()
    {
        if (iconTimeRemaining <= 0f)
            return;

        iconTimeRemaining = Mathf.Max(
            0f, iconTimeRemaining - Time.unscaledDeltaTime);
        if (iconTimeRemaining <= 0f && hitIcon != null)
            hitIcon.enabled = false;
    }

    private void OnSettingsChanged(ComfortPreferences settings)
    {
        if (settings.ReduceFlashes)
            StopOptionalParticles();
    }

    private void StopOptionalParticles()
    {
        if (optionalAccentParticles != null)
        {
            optionalAccentParticles.Stop(
                true,
                ParticleSystemStopBehavior.StopEmittingAndClear);
        }
    }
}
```

**Cách gắn trong scene:** tạo một icon nhỏ cạnh HUD thanh máu, không đặt một `Image` trắng phủ toàn Canvas. Gán `HitFeedbackPresenter` và một ParticleSystem trang trí đã được kiểm thử. Khi `PlayerDamaged` xảy ra, lớp presentation gọi `ShowHit()`. Nếu game có haptics/camera impulse, **cùng sự kiện** sẽ gửi đến các adapter tương ứng, nhưng mỗi adapter phải đọc setting trước khi phát.

**Giới hạn:** mã chỉ quản lý đúng `optionalAccentParticles` được tham chiếu. Nó không tắt flash từ shader khác, màn hình đỏ do Timeline hoặc ánh sáng do prefab khác tạo. Trước phát hành, phải **kiểm kê mọi nguồn flash** và nối chúng với policy, hoặc thiết kế chúng để bản thân không tạo flashing đáng ngại.

Không dùng mã này để thử nghiệm flash mạnh có chủ đích với người nhạy cảm. Kiểm thử kỹ thuật có thể dùng log sự kiện và bản dựng **giảm hiệu ứng**, cùng các công cụ phân tích nội dung phù hợp mà không cần tạo tình huống phơi nhiễm nguy hiểm.

## 10. C# — rung gamepad có giới hạn và biết dừng

Trên Input System, một số gamepad hỗ trợ motor rung qua API tương ứng; **không phải tất cả thiết bị đều hỗ trợ**, và điện thoại/máy chơi game có thể dùng haptics API khác. Ví dụ dùng `UnityEngine.InputSystem.Gamepad` cho trường hợp **một người chơi**, lấy gamepad hiện hành và dừng motor khi setting về 0 hoặc component bị disable.

File **`GamepadRumbleDriver.cs`**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class GamepadRumbleDriver : MonoBehaviour
{
    private Gamepad activeGamepad;
    private float remainingSeconds;
    private float requestedStrength;

    private void OnEnable()
    {
        ComfortPreferenceStore.Changed += OnSettingsChanged;
    }

    private void OnDisable()
    {
        ComfortPreferenceStore.Changed -= OnSettingsChanged;
        StopRumble();
    }

    public void PlayImpact(float strength, float durationSeconds)
    {
        StopRumble();
        if (!isActiveAndEnabled || durationSeconds <= 0f)
            return;

        float userStrength =
            ComfortPreferenceStore.Current.ControllerRumbleStrength;
        requestedStrength = Mathf.Clamp01(strength);

        if (userStrength <= 0f || requestedStrength <= 0f)
            return;

        activeGamepad = Gamepad.current;
        if (activeGamepad == null || !activeGamepad.added)
        {
            activeGamepad = null;
            return;
        }

        remainingSeconds = Mathf.Min(durationSeconds, 0.35f);
        ApplyMotorStrength(userStrength);
    }

    private void Update()
    {
        if (activeGamepad == null)
            return;

        remainingSeconds -= Time.unscaledDeltaTime;
        if (remainingSeconds <= 0f ||
            ComfortPreferenceStore.Current.ControllerRumbleStrength <= 0f)
            StopRumble();
    }

    private void OnSettingsChanged(ComfortPreferences settings)
    {
        if (settings.ControllerRumbleStrength <= 0f)
        {
            StopRumble();
            return;
        }

        // Khi người chơi đổi 100% thành 20% giữa xung,
        // áp dụng ngay biên độ mới, không phát lại timer.
        ApplyMotorStrength(settings.ControllerRumbleStrength);
    }

    private void ApplyMotorStrength(float userStrength)
    {
        if (activeGamepad == null)
            return;
        if (!activeGamepad.added)
        {
            StopRumble();
            return;
        }

        float output = Mathf.Clamp01(
            requestedStrength * userStrength);
        // Motor hỗ trợ hay không còn tùy platform/controller.
        activeGamepad.SetMotorSpeeds(
            output * 0.45f, output * 0.65f);
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused)
            StopRumble();
    }

    private void StopRumble()
    {
        remainingSeconds = 0f;
        if (activeGamepad != null && activeGamepad.added)
            activeGamepad.SetMotorSpeeds(0f, 0f);
        activeGamepad = null;
    }
}
```

### Hợp đồng của ví dụ rung

- `strength` và `userStrength` đều được clamp 0–1; cường độ tổng nhân với **hệ số biên độ kỹ thuật** trước khi gọi motor.
- Mỗi xung bị giới hạn **tối đa 0,35 giây** trong bài lab. Đây là **giới hạn thiết kế minh họa**, không phải mức y khoa.
- `Time.unscaledDeltaTime` bảo đảm motor dừng dù `Time.timeScale = 0`. `OnDisable` và `OnApplicationPause` dừng khi đóng scene/app.
- Không có gamepad hoặc thiết bị không hỗ trợ motor thì gameplay **vẫn phải hoạt động**; không lấy thành công rung làm điều kiện hoàn thành nhiệm vụ.
- `Gamepad.current` chỉ minh họa **single-player**. Với local multiplayer, xác định **Gamepad thuộc PlayerInput nào**, không rung nhầm tay cầm người khác.
- Một adapter phải là **chủ sở hữu duy nhất** của motor trong lúc phát; nếu nhiều script gọi `SetMotorSpeeds` độc lập, script này có thể dừng rung của script khác. Production nên có **haptic mixer/coordinator** để ưu tiên và trộn xung hợp lệ.
- Khi thay đổi slider **từ 100% xuống 20% trong lúc đang rung**, `OnSettingsChanged` tính lại biên độ motor ngay từ `requestedStrength` mà không kéo dài timer. Khi đổi về 0, xung được dừng. Kiểm thử cả tăng, giảm và tắt trong khi xung đang chạy.

Với XR controllers, mobile haptics hoặc nền tảng khác, tạo **adapter tương ứng** và kiểm tra capability/permissions theo SDK. Đừng dùng API gamepad như một lời hứa mọi loại tay cầm đều rung giống nhau.

## 11. Địa phương hóa menu khả năng tiếp cận

Vì bài thuộc **Bản địa hóa và tiếp cận**, nhãn tùy chọn và lời giải thích cũng phải được bản địa hóa. Chỉ đổi ngôn ngữ tiêu đề menu nhưng vẫn hard-code mô tả hiệu ứng bằng tiếng Anh sẽ khiến người chơi khó hiểu ý nghĩa tùy chọn.

| Key localization ví dụ | Tiếng Việt | English |
| --- | --- | --- |
| `accessibility.title` | Khả năng tiếp cận | Accessibility |
| `accessibility.rumble` | Cường độ rung tay cầm | Controller vibration |
| `accessibility.cameraShake` | Cường độ lắc camera | Camera shake intensity |
| `accessibility.reduceFlashes` | Giảm chớp sáng | Reduce flashing effects |
| `accessibility.cameraMotion` | Giảm chuyển động camera tự động | Reduce automatic camera motion |
| `accessibility.motionBlur` | Tắt nhòe chuyển động | Disable motion blur |
| `accessibility.off` | Tắt | Off |
| `accessibility.restore` | Khôi phục cài đặt gợi ý | Restore recommended settings |
| `accessibility.feedbackHint` | Thông tin gameplay vẫn hiển thị khi tắt hiệu ứng. | Gameplay cues remain visible when effects are off. |

### Gợi ý triển khai Unity Localization

1. Khi dự án dùng **Unity Localization package**, tạo **String Table** cho menu, gắn các key vào TextMeshProUGUI thông qua Localize String Event hoặc cơ chế localized binding phù hợp phiên bản.
2. Không hard-code các nhãn trong `ComfortSettingsMenu`; controller chỉ quản lý **giá trị**, còn lớp UI/localization quản lý văn bản.
3. Chuẩn bị **TMP Font Asset/fallback** bao phủ dấu tiếng Việt. Kiểm tra từ “rung”, “chớp”, “chuyển động” và các chữ có dấu không bị hình vuông thiếu glyph.
4. Dùng đơn vị/format nhất quán: `0%`, `25%`; phần trăm là giao diện, còn lưu 0–1. Nếu localization dùng định dạng số theo locale, bảo đảm cách đọc vẫn rõ.
5. Kiểm tra **text expansion**, UI wrap và navigation focus trên màn hình nhỏ/TV/controller. Nhãn tiếng Anh có thể ngắn hơn mô tả tiếng Việt hoặc ngược lại.
6. Menu phải cho người chơi **đọc** mô tả khi không có haptics/âm thanh, và cung cấp cách thao tác bằng input không cần cử động nhanh.

**Không dùng màu đỏ/xanh làm cách duy nhất mô tả trạng thái**. Một toggle phải hiện “Bật/Tắt” hoặc trạng thái tương đương, icon có văn bản và focus state rõ ràng. Nếu sản phẩm dùng screen reader/TTS trên nền tảng hỗ trợ, phải tích hợp theo SDK/hệ thống thực tế; TextMeshPro hiện chữ **không tự bảo đảm** screen reader đọc được.

## 12. Kiểm kê tất cả đường tạo hiệu ứng trong game

Một menu có đủ năm lựa chọn vẫn có thể không đạt mục tiêu nếu chỉ tác động tới **một component**. Cần kiểm kê prefab, Timeline, shader, VFX và những đường sự kiện không thường xuất hiện.

| Nguồn | Điều cần tìm | Khi bật chế độ giảm |
| --- | --- | --- |
| **Damage / explosion prefab** | Camera impulse, particle burst, emissive flash, hit rumble. | Mỗi adapter đọc profile; hiện thanh máu/icon/âm thanh thay thế. |
| **Player movement** | Head bob, sprint FOV, landing bounce, dash roll. | Tắt/chỉnh multiplier với chuyển động không thiết yếu. |
| **Cinemachine camera** | Impulse listeners/noise profiles, procedural shake. | Loại cả các listener/camera phụ khỏi shake khi strength = 0. |
| **Timeline / cinematic** | Animation tracks thay FOV/rotation hoặc bật light chớp. | Cut ít motion/skip, transition và dấu hiệu nội dung thay thế. |
| **UI / HUD** | Image full-screen flash, cảnh báo nhấp nháy, animation quy mô lớn. | Dùng biểu tượng tĩnh, chữ rõ, trạng thái không chỉ màu. |
| **Shader / Materials** | Emission flicker, dissolve với biến thiên sáng nhanh. | Material/keyword/variant không chớp, giới hạn bloom. |
| **Post-processing** | Motion blur, Bloom, screen distortion, chromatic aberration. | Tắt motion blur và các hiệu ứng chuyển động không thiết yếu. |
| **Audio / Haptics** | Rumble ở mọi thiết bị, xung rung quá dài. | Cho phép 0, cap duration, khôi phục motor về 0. |
| **Multiplayer / network VFX** | Một server event tạo nhiều effect khi packet về cùng frame. | Giới hạn spam/burst theo client, không vượt policy. |
| **XR camera** | Head pose, artificial sway/roll, forced rotation. | Giữ tracked head pose, không dùng script shake camera màn hình thường. |

Một cách tổ chức là cho các scene/prefab emit event vào **presentation gateway**: `RequestImpactFeedback`, `RequestCameraCue`, `RequestWarning`. Tại gateway, game áp **comfort profile, budget và cooldown** rồi mới phát hiệu ứng. Cách này làm giảm rủi ro một prefab cũ bỏ qua setting.

### Những thứ không nên thay đổi âm thầm

- **Hitbox, physics, AI, damage và tốc độ nhân vật** không được đổi chỉ vì giảm camera shake.
- **Thời điểm gameplay** không nên dựa vào việc một particle effect kết thúc; khi tắt particle, trạng thái vẫn phải tiến.
- **Âm thanh báo nguy hiểm** không được là phương án duy nhất nếu có người chơi tắt âm thanh.
- **Sự kiện cutscene** phải hoàn tất kể cả khi bỏ qua camera track hoặc flash track.
- **Trạng thái savegame** không phụ thuộc camera position đang bị offset do shake.

## 13. Kiểm thử nhạy chuyển động và chớp sáng có hệ thống

Trọng tâm là **có thể tái tạo và không cần phơi nhiễm người nhạy cảm với hiệu ứng mạnh**. Việc kiểm tra technical state bằng log/capture có thể thực hiện với bản dựng **giảm hiệu ứng**. Đánh giá tiêu chí flash của toàn nội dung cần quy trình/phương tiện kiểm thử phù hợp; không dùng mắt thường hoặc một đoạn script đếm event để tự chứng nhận.

### Kịch bản kiểm tra chức năng

| Kịch bản | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| **Tắt shake trước khi vào combat** | CameraShakeStrength = 0. | Không có offset do shake ở mọi damage/explosion prefab. |
| **Giảm shake giữa impulse** | Chuyển slider về 0 khi hiệu ứng đang chạy. | Offset về baseline ngay, không kẹt sau Pause. |
| **Bật giảm chớp sáng** | ReduceFlashes = true. | VFX flash trang trí dừng; icon/HP feedback vẫn hoạt động. |
| **Đổi giảm flash trong lúc VFX chạy** | Từ false sang true. | Hiệu ứng đang chạy bị dừng, không chỉ chặn lần phát mới. |
| **Tắt rung khi motor đang hoạt động** | Rumble = 0. | Gamepad motor được đưa về 0, không kéo dài sau Pause. |
| **Không gắn gamepad** | Gamepad.current = null. | Gameplay hoạt động, không exception. |
| **Giảm head bob và motion blur** | Hai toggle bật. | Mọi camera/Volume tương ứng thực sự tắt nguồn chuyển động. |
| **Chuyển scene / load prefab mới** | Profile đã lưu rồi vào scene khác. | Adapter mới lấy đúng setting, không hồi về mặc định. |
| **Thay ngôn ngữ** | vi ↔ en khi menu mở. | Nhãn/hướng dẫn cập nhật, không mất giá trị slider. |
| **Pause / Resume** | Mở Settings ở TimeScale = 0. | UI vẫn hoạt động; haptics/shake dừng hợp lý. |
| **Cutscene boss** | Bật chế độ giảm, phát đoạn cinematic. | Không còn auto-roll/flash không mong muốn, tiến trình gameplay vẫn đúng. |
| **VFX chồng sự kiện** | Nhiều hit vào cùng thời điểm. | Không cộng vô hạn camera impulse hoặc haptics; không phát chuỗi flash. |

### Chớp sáng: đo nội dung, không chỉ đếm callback

Một số nguyên tắc đánh giá:

- Phân tích **video đầu ra thực tế của Player**, vì nhiều VFX, Bloom và UI có thể cộng thành một vùng chớp không tồn tại trong từng effect riêng.
- Giữ thông tin về **tốc độ frame capture, độ sáng màn hình, color grading, HDR/tone mapping và thiết bị**. Video quay lại có thể bỏ hoặc tạo nhấp nháy do aliasing với refresh rate; một capture không đủ để chứng minh an toàn.
- Cần xét **diện tích, độ tương phản, biến thiên sáng/tối, màu đỏ và tần suất**, không chỉ số lần gọi `ShowHit()`.
- Các yêu cầu về photosensitivity có chuẩn/phương pháp đánh giá riêng theo sản phẩm/nền tảng; không coi một ngưỡng đơn giản là giấy phép phát strobe.
- Không đề nghị tình nguyện viên có tiền sử nhạy cảm với chớp sáng **tự xem nội dung nguy hiểm để thử**. Bài tập nên dùng bản có hiệu ứng giảm và phép kiểm tự động/phân tích chuyên môn phù hợp.

### Chuyển động camera: đo độ bất ngờ

Trong một bản thử giảm hiệu ứng, đo/ghi nhận:

- Camera offset phải bằng baseline sau khi đổi shake thành 0.
- Không có roll/yaw/FOV thay đổi **không theo input người chơi** nếu đã bật giảm chuyển động (trừ đường gameplay thiết yếu có UX rõ).
- Vị trí camera follow nhân vật vẫn đúng; không giật khi đổi camera, spawn hoặc reset rig.
- Lệnh tắt không làm PlayerController, raycast nhắm bắn hoặc gameplay timing thay đổi.
- Nếu dùng controller/XR, riêng XR cần kiểm chứng tracked pose và comfort trên headset thật.

## 14. Bài thực hành: ComfortLab trong scene chiến đấu

**Bối cảnh:** một game hành động Unity có scene `CombatArena`: nhân vật chạy, bị trúng đòn, dùng vũ khí, gặp vụ nổ và chuyển sang cutscene boss. Trước đây các sự kiện tạo camera shake, rung gamepad, flash và motion blur. Mục tiêu workshop là **cung cấp lựa chọn độc lập và phương án thông tin thay thế** mà không làm thay đổi logic chiến đấu.

**Dữ kiện của bài thực hành:**

| Thành phần | Thiết lập |
| --- | --- |
| FPS mục tiêu | 60 FPS, ngân sách lý thuyết 16,67 ms/frame; không phải tiêu chí an toàn chớp sáng. |
| Menu | Hai slider 0–1; ba toggle; nút khôi phục. |
| Mặc định minh họa | Shake 0,25; Rumble 0; ReduceFlashes true; ReduceCameraMotion true; DisableMotionBlur true. |
| Camera impulse thử | `PlayImpact(0.8f, 0.3f)`; trần offset theo script 0,025 world units. |
| Rung thử | `PlayImpact(0.6f, 0.2f)`, trên gamepad hỗ trợ. |
| Hit UI | Icon nhỏ hiển thị khoảng 0,65 giây, không nhấp nháy. |
| Tình huống | Đòn đánh, 3 hit gần nhau, Pause, load scene, cutscene boss, đổi vi/en. |
| Thử trên Player | PC có gamepad hỗ trợ nếu cần rung, cùng build/profile; mobile kiểm tra adapter phù hợp. |

### Phần A — xây setting và UI

1. Thêm `ComfortPreferenceStore.cs` và `ComfortSettingsMenu.cs`. Tạo menu trong scene Bootstrap hoặc menu chính, dùng uGUI/TMP phù hợp project.
2. Nối hai slider và ba toggle tới method `On...Changed` đúng kiểu. Kiểm tra đổi slider không tạo vòng lặp vì `SetValueWithoutNotify`.
3. Khi Save/đóng menu, gọi `Flush()`. Đóng ứng dụng, mở lại và xác nhận profile đã lưu. Thử reset về mặc định.
4. Tạo String Table với các key ở mục 11; chuyển locale vi/en và kiểm tra text không mất dấu/không tràn nút.

### Phần B — tích hợp camera và feedback

5. Tạo `CameraShakeOffset` riêng trong camera rig; gắn `CameraShakeLayer` và gán Transform chính xác.
6. Khi nhân vật trúng đòn, lớp gameplay phát sự kiện; presentation gọi `CameraShakeLayer.PlayImpact(0.8f, 0.3f)` và `HitFeedbackPresenter.ShowHit()`.
7. Bật ReduceFlashes: tắt các effect chớp trang trí, giữ icon/HP feedback. Với ParticleSystem optional, kiểm tra `StopEmittingAndClear` tác dụng khi đổi setting lúc đang chạy.
8. Nối `GamepadRumbleDriver` với cùng sự kiện trên thiết bị có rumble. Với thiết bị không có motor, game vẫn chạy và feedback còn icon/audio.
9. Tìm tất cả camera noise/impulse/head bob, Timeline và motion blur ở scene; gắn adapter cho chúng theo profile. Với Cinemachine hoặc URP Volume, dùng API của **phiên bản project**, không copy code không tương thích.

### Phần C — bài kiểm thử bắt buộc

10. Đặt camera shake = 0 trước khi bắt đầu combat: nhận đòn vẫn giảm HP, hiện icon, nhưng camera không bị offset.
11. Trong lúc hiệu ứng camera đang chạy, kéo shake về 0: offset lập tức trở về baseline. Lặp lại trong Pause và sau scene load.
12. Khi rung gamepad đang chạy, đổi Rumble về 0: motor dừng. Kiểm tra OnDisable/OnApplicationPause.
13. Bật ReduceCameraMotion và DisableMotionBlur: head bob, roll/sway trang trí, FOV động và Volume blur không còn tác dụng **kể cả khi cutscene bắt đầu**.
14. Phát ba sự kiện hit liên tiếp: không làm camera dịch vượt trần, không khiến rung kéo dài vô hạn và không làm gameplay lệch.
15. Kiểm thử tập trung vào **bản ReduceFlashes = true**, kiểm tra mọi prefab vẫn báo sự kiện qua HUD/icon/chữ và không có effect chớp lọt qua. Đánh giá nội dung chớp của game theo quy trình phù hợp khi phát hành, không phát flash mạnh chỉ để “test”.
16. Chạy trên **Player thiết bị đích**, theo dõi CPU/GC, frame pacing, kích cỡ UI và trạng thái lưu; ghi rõ tính năng haptics/motion blur nào không được thiết bị hỗ trợ.

### Bảng kết quả cần nộp

| Ca | Kết quả mong đợi | Cách xác nhận |
| --- | --- | --- |
| Shake = 0 | Không dịch node camera do hit. | Log/Inspector/camera capture và gameplay vẫn đúng. |
| Rumble = 0 | Motor dừng/không bật. | Thiết bị hỗ trợ haptics, theo dõi adapter. |
| ReduceFlashes = true | Không còn optional VFX flash; feedback chính vẫn có. | Quét danh sách prefab/scene và kiểm chứng Player. |
| ReduceCameraMotion = true | Tắt head bob/roll/FOV trang trí. | So chuyển động camera khi chạy, dash, cutscene. |
| DisableMotionBlur = true | Motion blur thực sự bị vô hiệu trên camera active. | Xem Volume/renderer state và capture. |
| Tải scene khác | Các setting giữ nguyên. | Đóng/mở scene, kiểm tra profile. |
| Menu vi/en | Nhãn đúng, đủ glyph và không che chữ. | Screenshot/navigation trên màn hình đích. |
| Pause và đổi setting | Menu hoạt động, motor/camera sạch trạng thái. | Test khi `timeScale = 0`. |
| Không có gamepad | Không lỗi khi phát hit. | Player chạy mouse/keyboard. |
| Nhiều hit | Không cộng dồn vượt cap hoặc bị kẹt. | Test sequence có điều khiển và Profiler. |

**Tiêu chí đạt:** người chơi đổi được từng lựa chọn, setting lưu và có hiệu lực xuyên scene, mọi đường hiệu ứng quan trọng được kiểm kê, gameplay giữ phản hồi **không phụ thuộc rung/chớp**, và có kết quả thực trên Player. Bảng chỉ được đánh **PASS** với ca đã kiểm chứng; các ca không có thiết bị hỗ trợ phải ghi **Not Tested/Not Available** chứ không tự nhận thành công.

## 15. Chẩn đoán lỗi và các bẫy tích hợp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Chọn Shake = 0 nhưng boss vẫn làm rung camera | Một Cinemachine Impulse/Timeline track hoặc prefab khác bỏ qua store. | Kiểm kê toàn bộ camera listeners/noise/event nguồn, dùng gateway. |
| Camera ở vị trí lệch sau Pause | Shake offset chưa reset, nhiều script cùng ghi Transform. | Dùng node riêng, reset khi disable/setting 0, kiểm tra update order. |
| Giảm camera motion khiến aim lệch | Camera gameplay và visual shake dùng chung transform. | Tách presentation offset khỏi pose gameplay/aim. |
| Rumble vẫn tiếp diễn sau đổi scene | Không dừng motor trong `OnDisable` hoặc owner bị hủy khi motor còn chạy. | Central haptics owner, `StopRumble` lúc pause/disable/unload. |
| Thay slider rumble từ 1 xuống 0,2 nhưng motor còn mạnh | Driver khác chỉ cập nhật khi bắt đầu xung hoặc không đăng ký sự kiện. | Bảo đảm mọi haptics adapter dùng Changed handler để điều chỉnh biên độ **đang phát**. |
| Không rung trên một gamepad | Thiết bị/API không hỗ trợ motor hoặc gamepad khác được chọn. | Feature detect, chọn đúng PlayerInput device, fallback. |
| Flash tắt ở hit thường nhưng vẫn có ở cutscene | Shader/Timeline/Light/Bloom không dùng cùng policy. | Xây danh sách tất cả nguồn nhấp nháy, adapter/cutscene variant. |
| Tắt flash làm người chơi không biết bị trúng đòn | Gameplay chỉ báo qua whiteout; không có alternative. | Thanh máu, icon, caption/âm thanh điều chỉnh. |
| VFX “nhẹ” riêng nhưng tổng thể chớp mạnh | Nhiều effect đồng thời, Bloom khuếch đại. | Phân tích output tổng của Player và thiết lập budget trên gateway. |
| Tắt motion blur nhưng ảnh vẫn nhòe | Local Volume/Camera override khác vẫn bật. | Kiểm tra Volume stack/pipeline và runtime profile instance. |
| Cài đặt biến mất sau khi đổi ngôn ngữ | UI khởi tạo giá trị mặc định thay vì đọc Store. | Refresh từ Current, dùng SetValueWithoutNotify. |
| Mở game lần hai thấy giá trị cũ | Quên `Flush`, key bị đổi hoặc profile khác. | Save ở điểm an toàn, kiểm tra prefix/migration/account scope. |
| Menu không dùng được khi Pause | UI đang dùng scaled time hoặc input module bị disable. | Dùng unscaled UI animation, kiểm tra EventSystem/Input System. |
| Nhãn tiếng Việt thành ô vuông | TMP thiếu glyph/fallback hoặc font bị strip. | Tạo Font Asset hỗ trợ Unicode tiếng Việt, test Player. |
| Bản XR bị chóng mặt dù đã tắt shake | Ghi đè tracked camera, locomotion/roll hoặc reprojection issue. | Giữ HMD pose, test riêng XR comfort và FPS. |
| Performance giảm vì menu | Gọi PlayerPrefs.Save/Debug.Log mỗi slider frame hoặc tạo VFX khi preview. | Chỉ Flush ở điểm hợp lý, không allocate/log ở hot path. |

## 16. Tự kiểm tra kiến thức

1. Vì sao không nên gộp rung tay cầm và camera shake vào cùng một nút?
2. Người chơi đặt shake = 0 thì hệ gameplay nào **vẫn phải hoạt động**?
3. Vì sao bật ReduceFlashes không chỉ là thay flash trắng bằng flash đỏ?
4. Vì sao một ngưỡng đếm số flash/giây đơn giản không đủ chứng minh nội dung an toàn?
5. Bộ xử lý sự kiện gameplay và bộ trình bày hiệu ứng nên được tách như thế nào?
6. `ComfortPreferenceStore.Changed` giải quyết vấn đề gì khi người chơi kéo slider giữa combat?
7. Vì sao các MonoBehaviour consumer phải đọc `Current` khi `OnEnable`?
8. `SetValueWithoutNotify` trong menu có ích gì?
9. Vì sao script camera shake nên chỉnh một node offset riêng, không ghi đè camera của hệ follow/Cinemachine?
10. Điều gì xảy ra khi một hit impulse còn chạy nhưng người chơi chuyển camera shake về 0?
11. `Time.unscaledDeltaTime` giúp rung/camera impulse kết thúc trong Pause ra sao?
12. Vì sao không nên dùng code camera shake của PC để lắc trực tiếp tracked HMD trong XR?
13. Khi dùng Cinemachine và Timeline, vì sao chỉ sửa một `CameraShakeLayer` chưa đủ?
14. Nếu `Gamepad.current` null, game nên phản ứng thế nào khi có hit?
15. Vì sao phải kiểm tra motion blur trên **camera/Volume đang active**?
16. Bản địa hóa lựa chọn Accessibility ngoài dịch nhãn cần kiểm tra gì?
17. Khi giảm tất cả hiệu ứng, làm cách nào giữ thông tin về sát thương/nguy hiểm/nhặt vật?
18. Cần những bằng chứng nào để đánh PASS cho các lựa chọn trên Player?

**Gợi ý tự đối chiếu:**

1. Hai phần tác động đến cơ quan và người dùng khác nhau; có thể muốn giữ một nhưng tắt phần còn lại.
2. Damage, physics, input, HUD, điều khiển, âm thanh/thông tin thay thế vẫn phải đúng.
3. Red flash vẫn là thay đổi thị giác nhanh; nên dùng feedback tĩnh/nhẹ, không chỉ đổi màu.
4. Còn diện tích, mức tương phản, độ sáng, màu và tổng hợp nhiều nguồn; cần đánh giá nội dung thực.
5. Gameplay phát event có nghĩa, presentation chọn hiệu ứng được phép theo profile.
6. Áp setting tới các adapter ngay, kể cả hiệu ứng đang phát.
7. Store có thể đã load trước khi consumer tạo; subscriber mới không tự nhận giá trị cũ.
8. Không kích hoạt ngược callback slider/toggle khi đồng bộ UI từ Store.
9. Tránh tranh quyền transform và giúp reset baseline an toàn.
10. Offset được đưa về baseline ngay trong handler; lần sau không phát shake khi strength 0.
11. Delta không bị `Time.timeScale` làm bằng 0; effect/haptics không bị mắc kẹt khi Pause.
12. Camera XR phải theo tracked head pose; chuyển động nhân tạo cần policy comfort riêng.
13. Noise/Impulse, clip camera hoặc post effects có thể bypass script chính.
14. Bỏ qua rung một cách an toàn, giữ các đường phản hồi gameplay khác.
15. Volume overrides và camera khác có thể còn phát MotionBlur dù một component đã tắt.
16. TMP glyph/fallback, text wrapping, focus/navigation, mô tả, khả năng nhận biết không chỉ màu.
17. Dùng HP/ảnh/icon, tín hiệu hướng, caption/âm thanh tùy chọn và UI không chớp.
18. Kiểm thử change-mid-effect, pause, scene load, không device, cutscene, Player frame/capture và danh sách nguồn hiệu ứng.

**Kết luận:** một menu khả năng tiếp cận tốt trong Unity không dừng ở năm checkbox/slider. Nó cần **một nguồn lưu cấu hình**, các adapter hiệu ứng **tuân thủ ngay** thay đổi, một hệ thống gameplay **không phụ thuộc rung/chớp** và một checklist bao phủ camera, Cinemachine, Timeline, shader, UI, haptics và cutscene. Hãy ưu tiên mặc định tiết chế, thay flash bằng tín hiệu rõ ràng không nhấp nháy, tách camera shake khỏi điều khiển camera, xử lý Pause/vòng đời thiết bị và kiểm thử trên Player. Khi người chơi chọn giảm hiệu ứng, trò chơi phải **vẫn đầy đủ thông tin và điều khiển được** mà không yêu cầu họ chịu rung, chớp sáng hoặc chuyển động camera không mong muốn.
