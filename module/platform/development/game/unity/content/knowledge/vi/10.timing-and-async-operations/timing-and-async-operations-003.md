# Quản lý pause, slow motion và thời gian cho giao diện trong Unity

## 1. Mục tiêu và tình huống

Trong trò chơi làm bằng **Unity**, người chơi có thể mở menu tạm dừng giữa trận, kích hoạt hiệu ứng **slow motion** khi né đòn, hoặc xem một bảng kết quả có hiệu ứng mờ dần. Những hệ thống này không nhất thiết sử dụng cùng loại thời gian: thế giới game có thể dừng, nhưng nút **Resume**, hoạt ảnh menu và bộ đếm “3 giây nữa sẽ tiếp tục” vẫn phải phản hồi.

Bài học thuộc chương **Thời gian và bất đồng bộ** của module `GAME_UNITY`. Nội dung kết nối `MonoBehaviour`, coroutine, vật lý, Animator, UI và âm thanh với việc đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

- Giải thích `Time.timeScale`, `Time.deltaTime`, `Time.unscaledDeltaTime`, `Time.fixedDeltaTime` và đồng hồ thời gian thực.
- Phân biệt **pause gameplay**, **slow motion**, **pause âm thanh** và **pause do ứng dụng đi vào nền**.
- Chọn đúng `WaitForSeconds` hoặc `WaitForSecondsRealtime`, kể cả khi `timeScale = 0`.
- Tạo bộ điều khiển thời gian có trạng thái rõ ràng, giữ nguyên trạng thái trước khi pause và phục hồi an toàn.
- Cho UI, animation và hiệu ứng chuyển màn hình hoạt động khi gameplay đã dừng.
- Kiểm thử các trường hợp đổi scene, object pooling, sự kiện và thời gian trôi qua không ổn định.

## 2. Unity có nhiều cách đo thời gian

### 2.1. Time.timeScale là gì?

`Time.timeScale` là hệ số **thời gian mô phỏng được scale** ở phạm vi toàn ứng dụng Unity:

- `1f`: tốc độ mô phỏng thông thường.
- `0.25f`: thời gian gameplay được scale trôi với một phần tư tốc độ thực; thường dùng cho slow motion.
- `0f`: thời gian mô phỏng được scale dừng; thường dùng cho pause.

Nó **không tắt vòng dựng hình**, không tự vô hiệu hóa GameObject, và không tự ngừng mọi script. Khi `timeScale = 0`, `Update()` vẫn có thể được Unity gọi mỗi frame, nhưng `Time.deltaTime` bằng 0 đối với những frame đó. Những logic sử dụng thời gian **không scale** vẫn có thể chạy.

Ví dụ di chuyển:

```csharp
// Đặt trong Update của một MonoBehaviour đang enabled.
transform.position += Vector3.right * moveSpeed * Time.deltaTime;
```

Nếu `moveSpeed = 6` đơn vị game/giây và `timeScale = 0.25f`, vận tốc quan sát theo **giây thực** của chuyển động này xấp xỉ 1,5 đơn vị/giây. Khi pause bằng `timeScale = 0`, phép cộng không đổi vị trí vì `deltaTime = 0`. Tuy nhiên, mã tự cập nhật vị trí bằng `Time.unscaledDeltaTime` sẽ **vẫn di chuyển** trừ khi bạn kiểm tra trạng thái pause.

### 2.2. Bảng tra cứu các đồng hồ

| API | Có chịu `timeScale`? | Ý nghĩa và ứng dụng |
| --- | --- | --- |
| `Time.deltaTime` | **Có** | Thời gian game (giây) giữa các frame; chuyển động/đếm giờ gameplay trong `Update` |
| `Time.time` | **Có** | Thời gian game tích lũy theo các frame đã cập nhật; dùng cho mốc sự kiện gameplay |
| `Time.unscaledDeltaTime` | **Không** | Thời gian không scale giữa các frame; hoạt ảnh menu, đồng hồ UI, fade |
| `Time.unscaledTime` | **Không** | Thời điểm không scale ở đầu frame hiện tại; đo deadline theo thời gian ứng dụng |
| `Time.realtimeSinceStartup` | **Không** | Thời gian thực đã trôi kể từ khi ứng dụng khởi động; hữu ích để đo khoảng thời gian không chịu `timeScale` |
| `Time.fixedDeltaTime` | Không tự thay đổi cùng `timeScale` | Khoảng bước mô phỏng cố định **theo thời gian game**, mặc định thường là 0,02 giây; có thể cấu hình |
| `Time.fixedUnscaledDeltaTime` | **Không** | Khoảng thời gian không scale tương ứng với bước fixed đang được xử lý |

`Time.deltaTime` được dùng theo callback: trong `FixedUpdate`, nó phản ánh bước fixed được scale; trong `Update`, nó phản ánh khoảng frame được scale. Không lấy `Time.unscaledDeltaTime` của giao diện làm căn cứ để điều khiển vật lý muốn dừng theo pause.

**Lưu ý tính chính xác:** Các phép đo theo frame không phải đồng hồ hẹn giờ chính xác tuyệt đối ở mức mili giây. Frame có thể đến không đều; `Time.maximumDeltaTime` có thể giới hạn một số giá trị delta khi game bị khựng. Khi lập đồng hồ UI cần chính xác theo deadline, cân nhắc so mốc `Time.unscaledTime` hoặc `Time.realtimeSinceStartup` thay vì giả định luôn có 60 frame mỗi giây.

### 2.3. Ví dụ số khi slow motion

Giả sử thiết bị đang chạy khoảng **60 FPS**, mỗi frame mất khoảng `1/60 ≈ 0,0167` giây thực:

| `Time.timeScale` | `Time.unscaledDeltaTime` (xấp xỉ) | `Time.deltaTime` (xấp xỉ) | Trạng thái |
| --- | --- | --- | --- |
| `1f` | 0,0167 s | 0,0167 s | Bình thường |
| `0.5f` | 0,0167 s | 0,0083 s | Chậm một nửa |
| `0.25f` | 0,0167 s | 0,0042 s | Chậm còn một phần tư |
| `0f` | 0,0167 s | 0 s | Gameplay theo scaled time dừng |

Số liệu chỉ để giải thích: thời gian mỗi frame thực tế thay đổi theo tải CPU/GPU. Slow motion không làm tăng FPS của máy; nó chỉ thay đổi tỉ lệ thời gian game tiến lên so với thời gian thực.

## 3. Pause không đồng nghĩa dừng tất cả

Khi gọi:

```csharp
Time.timeScale = 0f;
```

trong cấu hình Unity thông thường (không tự mô phỏng vật lý bằng tay), các tác động là:

| Hệ thống | Trong lúc `timeScale = 0` | Cần làm thêm nếu muốn pause toàn bộ? |
| --- | --- | --- |
| `Update` của `MonoBehaviour` | **Vẫn được gọi** nếu component đang hoạt động | Tự kiểm tra `IsPaused` cho các hành động không phụ thuộc delta |
| Chuyển động tính bằng `deltaTime` | Không tiến theo scaled time | Kiểm tra những đường cập nhật không dùng `deltaTime` |
| `FixedUpdate` và mô phỏng vật lý tự động theo fixed step | Không được gọi/chạy theo nhịp fixed bình thường | Tránh tự gọi `Physics.Simulate` khi muốn dừng vật lý |
| Coroutine đang chờ `WaitForSeconds` | Không tiến triển khi scaled time không chạy | Dùng `WaitForSecondsRealtime` khi chủ đích là chờ real time |
| Coroutine `yield return null` | Tiếp tục khi các frame vẫn cập nhật | Trong thân coroutine, phải chủ động sử dụng đồng hồ đúng |
| Input trong `Update` / nút UI | Vẫn có thể được xử lý | Khóa input gameplay hoặc đổi action map; giữ input Resume |
| Animator ở chế độ Normal | Tiến theo scaled time, nên thường dừng | Animator cho UI có thể dùng `UnscaledTime` |
| AudioSource đang phát | Không tự dừng chỉ vì `timeScale = 0` | Gọi `AudioListener.pause`, pause nguồn hoặc dùng AudioMixer theo yêu cầu |
| UI animation dùng `unscaledDeltaTime` | Vẫn tiến triển | Bảo đảm GameObject chứa UI vẫn active |
| `Task.Delay` trong mã async C# | Chờ thời gian thực, không theo `timeScale` | Quản lý cancellation, lifetime và main-thread access |

Vì vậy, một nút Pause đáng tin cậy cần **chính sách theo từng hệ thống**, không chỉ một dòng `Time.timeScale = 0`.

### 3.1. Khác biệt giữa pause gameplay và vô hiệu hóa GameObject

`GameObject.SetActive(false)` vô hiệu hóa cả đối tượng trong Hierarchy và làm các coroutine trên MonoBehaviour thuộc đối tượng đó bị dừng. `MonoBehaviour.enabled = false` ngừng nhiều callback cập nhật của component, nhưng **không tự dừng coroutine đã chạy trên component ấy**. `Time.timeScale = 0` không hề tắt GameObject hay component; những coroutine dựa vào thời gian thực vẫn có thể chạy.

Khi thiết kế menu pause, tránh đặt **script Resume duy nhất** trên một GameObject mà bạn đã `SetActive(false)`. Cũng tránh dùng coroutine trong scene sắp unload để khôi phục trạng thái sau unload; coroutine nên chạy trên manager có lifetime đủ dài.

## 4. Slow motion và bước thời gian của vật lý

### 4.1. timeScale không tự sửa fixedDeltaTime

Một sai lầm phổ biến là đổi `Time.timeScale` rồi giả định `Time.fixedDeltaTime` cũng được Unity tự đổi theo. Trong thực tế, chúng là hai thuộc tính khác nhau. `fixedDeltaTime` xác định khoảng bước mô phỏng vật lý theo **thời gian game**; khi giảm `timeScale` mà giữ nguyên `fixedDeltaTime`, số lượt fixed step **trên một giây thực** thường giảm.

Unity thường khuyến nghị giảm `fixedDeltaTime` theo cùng tỉ lệ khi giảm `timeScale` để giữ độ phân giải mô phỏng phù hợp với chuyển động chậm. Ví dụ:

```csharp
// Chỉ là minh họa nếu baseFixedDeltaTime đã được lưu trước đó.
Time.timeScale = 0.25f;
Time.fixedDeltaTime = baseFixedDeltaTime * Time.timeScale;
```

Giả sử bước gốc là 0,02 giây game:

| `timeScale` | `fixedDeltaTime` được chọn | Số fixed step/giây thực (xấp xỉ ở điều kiện ổn định) |
| --- | --- | --- |
| 1 | 0,02 s game | 50 |
| 0,25, **giữ bước gốc** | 0,02 s game | 12,5 |
| 0,25, **scale bước theo tỉ lệ** | 0,005 s game | 50 |

Scale `fixedDeltaTime` có thể giữ số lần cập nhật vật lý trên giây thực gần mức ban đầu, nhưng các bước nhỏ cũng có chi phí CPU và ảnh hưởng khác tùy scene. Không có một công thức luôn tối ưu: hãy đo bằng **Unity Profiler** trên thiết bị đích khi cần slow motion với nhiều Rigidbody/collider.

**Khi pause:** Không đặt `Time.fixedDeltaTime = 0`. Hãy giữ giá trị bước fixed **dương** đã chọn, để vật lý không chạy do `timeScale = 0`, rồi khôi phục bước hợp lệ khi Resume. Luôn lưu **giá trị gốc từ cấu hình dự án**, không mặc định cứng `0.02f` trong mọi project.

### 4.2. Vật lý và tính nhất quán

- Với chuyển động Rigidbody, ưu tiên logic vật lý ở `FixedUpdate` và API physics phù hợp. Không thay mọi vận tốc bằng `velocity * unscaledDeltaTime` chỉ để “chạy mượt” khi slow motion.
- Nếu bạn mô phỏng bằng `Physics.Simulate` hoặc `Physics2D.Simulate` theo cách thủ công, phải có policy pause riêng vì chính code của bạn quyết định lúc nào mô phỏng.
- Animation nhân vật, hitbox, VFX và âm thanh có thể dùng cơ chế thời gian khác nhau: slow motion chỉ cho cảm giác thống nhất nếu những hệ thống liên quan được điều phối.
- Đặt `timeScale` trên một manager có quyền sở hữu rõ; nhiều script cùng ghi sẽ tạo lỗi khó tái hiện (ví dụ hiệu ứng đòn đánh đặt 0,2 nhưng menu Resume đặt 1 ngay giữa lúc hiệu ứng còn chạy).

## 5. Thiết kế một GameTimeController duy nhất

Ví dụ này có ba trạng thái: **Running** với scale 1, **SlowMotion** với scale 0,25 và **Paused** với scale 0. Khi Pause trong lúc SlowMotion, controller lưu tỉ lệ slow motion để khi Resume quay về đúng tốc độ trước đó.

Tạo file `GameTimeController.cs`:

```csharp
using System;
using UnityEngine;

namespace MiniRunner.Timing
{
    public sealed class GameTimeController : MonoBehaviour
    {
        [SerializeField, Range(0.1f, 1f)]
        private float _slowMotionScale = 0.25f;

        private float _baseFixedDeltaTime;
        private float _runningScale = 1f;
        private bool _paused;

        public bool IsPaused => _paused;
        public float RunningScale => _runningScale;

        public event Action<bool> PauseChanged;

        private void Awake()
        {
            // Chỉ một controller trong ứng dụng sở hữu hai giá trị toàn cục.
            _baseFixedDeltaTime = Time.fixedDeltaTime;
            ApplyRunningScale();
        }

        public void TogglePause()
        {
            if (_paused)
            {
                Resume();
            }
            else
            {
                Pause();
            }
        }

        public void Pause()
        {
            if (_paused)
            {
                return;
            }

            _paused = true;
            Time.timeScale = 0f;
            // Không đặt fixedDeltaTime bằng 0.
            PauseChanged?.Invoke(true);
        }

        public void Resume()
        {
            if (!_paused)
            {
                return;
            }

            _paused = false;
            ApplyRunningScale();
            PauseChanged?.Invoke(false);
        }

        public void EnableSlowMotion()
        {
            _runningScale = Mathf.Clamp(_slowMotionScale, 0.1f, 1f);
            if (!_paused)
            {
                ApplyRunningScale();
            }
        }

        public void DisableSlowMotion()
        {
            _runningScale = 1f;
            if (!_paused)
            {
                ApplyRunningScale();
            }
        }

        private void ApplyRunningScale()
        {
            Time.timeScale = _runningScale;
            Time.fixedDeltaTime = _baseFixedDeltaTime * _runningScale;
        }

        private void OnDestroy()
        {
            // Tránh để lại pause/slow motion toàn cục khi controller bị hủy.
            Time.timeScale = 1f;
            Time.fixedDeltaTime = _baseFixedDeltaTime;
        }
    }
}
```

**Cách hoạt động:**

1. `Awake` lấy bước fixed gốc của project khi controller bắt đầu sở hữu thời gian, rồi đặt trạng thái Running.
2. `EnableSlowMotion` chỉ đổi **tỉ lệ đang chạy**. Nếu game đang Pause thì không tự bỏ Pause; lần Resume tiếp theo sẽ dùng tỉ lệ vừa lưu.
3. `Pause` đặt `timeScale = 0` nhưng không thay giá trị `_runningScale`, nên khôi phục được slow motion.
4. `Resume` khôi phục cả `timeScale` lẫn `fixedDeltaTime`.
5. `OnDestroy` đặt lại thông số toàn cục để scene kế tiếp không vô tình ở chế độ dừng/chậm.

**Phạm vi mẫu:** Chỉ có **một** `GameTimeController` sống tại một thời điểm. Với dự án nhiều scene, đặt nó trong scene Bootstrap và điều phối các yêu cầu thời gian qua một dịch vụ duy nhất. Nếu tạo controller thứ hai **trước khi controller cũ bị hủy**, controller thứ hai có thể ghi đè/capture sai `fixedDeltaTime` và `OnDestroy` của controller cũ có thể khôi phục sai tốc độ. Cần bảo đảm thứ tự chuyển ownership hoặc giữ một controller xuyên suốt session.

Đây là ví dụ chủ động chỉ dùng tỉ lệ `0.1–1`. Một số dự án có fast forward hoặc bullet time phức tạp hơn sẽ cần state machine/tween thời gian, giới hạn min/max, và các nguồn yêu cầu có độ ưu tiên thay vì cho nhiều script tự đặt `Time.timeScale`.

## 6. Giao diện vẫn phải hoạt động khi pause

### 6.1. Đọc input Pause độc lập với gameplay

Tạo `PauseKeyboardInput.cs` trên GameObject **không bị tắt lúc Pause**:

```csharp
using UnityEngine;

namespace MiniRunner.Timing
{
    public sealed class PauseKeyboardInput : MonoBehaviour
    {
        [SerializeField] private GameTimeController _time;

        private void Update()
        {
            if (_time != null && Input.GetKeyDown(KeyCode.Escape))
            {
                _time.TogglePause();
            }
        }
    }
}
```

Đoạn này dùng **Input Manager cũ** (`UnityEngine.Input`). Với project chỉ bật **Input System** mới, hãy thay phần đọc `GetKeyDown` bằng `InputAction` hoặc adapter input tương ứng. Bất kể dùng hệ input nào, phải giữ action **Pause/Resume** hoạt động khi `timeScale = 0`; đồng thời chặn hành động di chuyển/đánh/nhặt đồ nếu chúng còn gây thay đổi gameplay không dựa vào `Time.deltaTime`.

### 6.2. View bật menu bằng CanvasGroup

Tạo `PauseMenuView.cs` và đặt trên một GameObject UI **luôn active**, có tham chiếu đến `CanvasGroup` của panel Pause:

```csharp
using UnityEngine;

namespace MiniRunner.Timing
{
    public sealed class PauseMenuView : MonoBehaviour
    {
        [SerializeField] private GameTimeController _time;
        [SerializeField] private CanvasGroup _pausePanel;
        [SerializeField] private Animator _uiAnimator;

        private void Awake()
        {
            if (_uiAnimator != null)
            {
                _uiAnimator.updateMode = AnimatorUpdateMode.UnscaledTime;
            }
        }

        private void OnEnable()
        {
            if (_time != null)
            {
                _time.PauseChanged += OnPauseChanged;
            }

            Refresh();
        }

        private void OnDisable()
        {
            if (_time != null)
            {
                _time.PauseChanged -= OnPauseChanged;
            }
        }

        public void ResumeFromButton()
        {
            if (_time != null)
            {
                _time.Resume();
            }
        }

        private void OnPauseChanged(bool paused)
        {
            SetPanel( paused );
        }

        private void Refresh()
        {
            SetPanel(_time != null && _time.IsPaused);
        }

        private void SetPanel(bool visible)
        {
            if (_pausePanel == null)
            {
                return;
            }

            _pausePanel.alpha = visible ? 1f : 0f;
            _pausePanel.interactable = visible;
            _pausePanel.blocksRaycasts = visible;
        }
    }
}
```

Khi Pause, panel hiện; khi Resume, panel ẩn mà không cần tắt root có chứa controller/view. `CanvasGroup` thay đổi **hiển thị và khả năng tương tác**, không thay thế việc quản lý focus, điều hướng gamepad hoặc event system trong một UI phức tạp. Cũng lưu ý các child có `CanvasGroup` riêng, `Ignore Parent Groups` hoặc hệ raycast đặc biệt có thể cần kiểm tra thêm.

`AnimatorUpdateMode.UnscaledTime` cho phép Animator UI tiến theo thời gian không scale. Nếu animation controller thực tế cần phát animation “Open” hoặc “Close”, hãy thêm trigger hoặc state transition tương ứng; đoạn mã chỉ minh họa cấu hình thời gian và bật/ẩn panel tức thì.

### 6.3. Fade và countdown: dùng unscaledDeltaTime

Một hiệu ứng menu tăng alpha từ 0 đến 1 trong 0,3 giây thực:

```csharp
using System.Collections;
using UnityEngine;

namespace MiniRunner.Timing
{
    public sealed class PauseOverlayFader : MonoBehaviour
    {
        [SerializeField] private CanvasGroup _overlay;

        public IEnumerator FadeTo(float targetAlpha, float durationSeconds)
        {
            if (_overlay == null)
            {
                yield break;
            }

            float start = _overlay.alpha;
            float elapsed = 0f;
            targetAlpha = Mathf.Clamp01(targetAlpha);

            if (durationSeconds <= 0f)
            {
                _overlay.alpha = targetAlpha;
                yield break;
            }

            while (elapsed < durationSeconds)
            {
                elapsed += Time.unscaledDeltaTime;
                float t = Mathf.Clamp01(elapsed / durationSeconds);
                _overlay.alpha = Mathf.Lerp(start, targetAlpha, t);
                yield return null;
            }

            _overlay.alpha = targetAlpha;
        }
    }
}
```

Một script điều phối có thể gọi `fader.StartCoroutine(fader.FadeTo(1f, 0.3f));`, với `fader` là component `PauseOverlayFader` trên GameObject đang active. Coroutine này thuộc `fader`, nên nó sẽ dừng nếu GameObject chứa `fader` bị vô hiệu hóa. Nếu cùng một panel được yêu cầu fade nhiều lần, cần giữ handle và hủy coroutine cũ hoặc có state machine để tránh hai coroutine cùng ghi `alpha`. Đừng dùng `Time.deltaTime` cho menu fade nếu cần nó chạy khi gameplay pause.

Nếu đồng hồ UI là “Đếm ngược 3 giây thực để tiếp tục”, có thể dùng `Time.unscaledDeltaTime` hoặc deadline `Time.unscaledTime`. Nếu đồng hồ là “Còn 30 giây **thời gian game** để hoàn thành nhiệm vụ”, dùng `Time.deltaTime`. **Nội dung hiển thị UI không quyết định đồng hồ; quy tắc sản phẩm mới quyết định.**

## 7. Coroutine: WaitForSeconds khác WaitForSecondsRealtime

`IEnumerator` và `yield` không tự tạo luồng C# mới. Coroutine của Unity được tiến triển theo các bước của vòng lặp engine, thường trên main thread, nên không phù hợp để thực hiện tác vụ CPU nặng mà không chia nhỏ công việc.

### 7.1. Hai loại chờ

```csharp
using System.Collections;
using UnityEngine;

public sealed class TimingWaitDemo : MonoBehaviour
{
    public IEnumerator RespawnAfterGameSeconds()
    {
        yield return new WaitForSeconds(3f);
        Debug.Log("Đã qua 3 giây theo scaled game time.");
    }

    public IEnumerator HideTooltipAfterRealSeconds()
    {
        yield return new WaitForSecondsRealtime(3f);
        Debug.Log("Đã qua khoảng 3 giây thời gian thực.");
    }
}
```

**`WaitForSeconds(3f)`:** chờ 3 giây **đã scale**. Nếu chạy liên tục với `timeScale = 0.25f`, nó mất xấp xỉ **12 giây thực**; nếu `timeScale = 0f`, thao tác chờ không kết thúc cho đến khi thời gian game được khôi phục. **`WaitForSecondsRealtime(3f)`:** chờ theo thời gian không scale, nên vẫn kết thúc khi trò chơi đang Pause — miễn là coroutine vẫn còn hoạt động.

Thời điểm coroutine được tiếp tục phụ thuộc ranh giới frame, nên “3 giây” là thời gian tối thiểu gần đúng chứ không phải bảo đảm callback đúng vào một thời khắc tuyệt đối. `WaitForSeconds` cũng bắt đầu tính khoảng đợi từ cuối frame mà yield được thực hiện.

### 7.2. Coroutine có thể bị dừng do lifecycle

- Đặt `MonoBehaviour.enabled = false` **không tự dừng** coroutine đã khởi chạy trên component đó.
- Gọi `gameObject.SetActive(false)` trên đối tượng chứa coroutine **dừng coroutine**; bật lại đối tượng không tự khôi phục coroutine cũ.
- Hủy `MonoBehaviour` hoặc GameObject cũng kết thúc coroutine liên quan.
- `StopCoroutine` hoặc `StopAllCoroutines` có thể được gọi có chủ đích; `StopAllCoroutines` chỉ tác động đến coroutine thuộc chính MonoBehaviour được gọi, không phải mọi coroutine trong game.

Vì vậy, coroutine đếm ngược để Resume sau Pause cần được đặt trên **manager không bị tắt**. Nếu coroutine ở chính panel bạn tắt bằng `SetActive(false)`, countdown có thể không hoàn tất.

### 7.3. Chọn coroutine, Invoke hay Task như thế nào?

| Cơ chế | Thời gian / vòng đời | Nên dùng |
| --- | --- | --- |
| `Update + deltaTime` | Thời gian game, callback mỗi frame | Chuyển động, game timer |
| `Update + unscaledDeltaTime` | Thời gian không scale, callback mỗi frame | Đồng hồ UI, hiệu ứng không pause |
| `WaitForSeconds` | Chờ scaled time, coroutine phụ thuộc GameObject owner | Cooldown gameplay chịu slow motion/pause |
| `WaitForSecondsRealtime` | Chờ unscaled time, vẫn phụ thuộc owner | Tooltip, menu và hiệu ứng real-time |
| `Invoke/InvokeRepeating` | Lịch gọi theo scaled time của Unity | Trường hợp đơn giản, cần hiểu cách hủy `CancelInvoke` |
| `Task.Delay` | Chờ thời gian thực của .NET, không theo timeScale | Luồng công việc async C# có cancellation/lifetime rõ |

`Task.Delay` không đồng nghĩa mọi phần tiếp theo chạy được phép gọi API Unity ở thread bất kỳ. Hầu hết API `UnityEngine` cần main thread; xử lý đúng context/dispatcher và dùng `CancellationToken` khi đối tượng hoặc scene có thể biến mất. **Không dùng `Thread.Sleep` trong Unity main thread** để “pause 2 giây”: nó chặn render, input và phần còn lại của engine.

## 8. Đồng hồ cho UI: chọn theo ngữ nghĩa sản phẩm

| Trường hợp | Đồng hồ đề xuất | Khi game Pause | Vì sao |
| --- | --- | --- | --- |
| Thời gian còn lại để hoàn thành màn chơi | `deltaTime` / scaled time | Dừng | Gameplay timer phải pause cùng game |
| Số giây đếm trước khi Resume | `unscaledDeltaTime` hoặc deadline theo `unscaledTime` | Tiếp tục | Cần bật lại dù scaled time đang 0 |
| Hiệu ứng mở menu, fade màn hình | `unscaledDeltaTime` | Tiếp tục | Người chơi vẫn thấy giao diện phản hồi |
| Tooltip tự ẩn sau 2 giây | `WaitForSecondsRealtime` | Tiếp tục | Độ dài hiện tooltip theo thời gian thực |
| Cooldown kỹ năng chịu hiệu ứng slow motion | `deltaTime` / `WaitForSeconds` | Dừng/chậm lại | Cooldown thuộc luật game |
| Đồng hồ đếm thời gian thi đấu theo giờ thực | Deadline dựa trên nguồn thời gian phù hợp, có xử lý background | Theo thiết kế | Không nên tự động phụ thuộc `timeScale` |
| Timer gửi analytics/network | Clock + cancellation của hệ thống thích hợp | Có thể tiếp tục | Không thuộc gameplay frame, cần tính đến app lifecycle |

### 8.1. Ví dụ timer gameplay và timer UI trong cùng một script

```csharp
using UnityEngine;

public sealed class TwoClocksExample : MonoBehaviour
{
    [SerializeField] private float _gameplaySeconds = 30f;
    [SerializeField] private float _tipSeconds = 3f;

    private void Update()
    {
        // Hết giờ nhiệm vụ: chịu pause và slow motion.
        _gameplaySeconds = Mathf.Max(
            0f, _gameplaySeconds - Time.deltaTime);

        // Thời gian còn hiển thị tooltip: không chịu timeScale.
        _tipSeconds = Mathf.Max(
            0f, _tipSeconds - Time.unscaledDeltaTime);
    }
}
```

Khi `timeScale = 0`, `_gameplaySeconds` không giảm, còn `_tipSeconds` vẫn giảm nếu GameObject chứa script hoạt động. Trong sản phẩm thật, nên phát event/chuyển trạng thái **một lần** lúc timer chạm 0, thay vì gọi xử lý hết giờ ở mọi frame sau đó.

### 8.2. Dùng deadline khi cần thời gian thực

Việc cộng `unscaledDeltaTime` thích hợp cho hiệu ứng theo frame. Nhưng đối với thông báo hết hạn hoặc khoảng thời gian phải **không phụ thuộc FPS**, có thể ghi lại thời điểm:

```csharp
float expiresAt = Time.unscaledTime + 5f;

// Về sau, trong Update hoặc khi ứng dụng được foreground trở lại:
bool expired = Time.unscaledTime >= expiresAt;
```

Đối với tính năng cần tính cả thời gian ứng dụng ở background, hoặc phải thống nhất với đồng hồ máy chủ, hãy thiết kế nguồn thời gian riêng (`UTC`, server time, đồng hồ monotonic, chính sách chống sửa giờ) theo nhu cầu. `Time.unscaledTime` đo đồng hồ ứng dụng Unity và không nên được coi là “giờ hiện tại” dùng để xác thực dữ liệu lâu dài.

## 9. Slow motion và âm thanh, animation, VFX

### 9.1. Animator gameplay và Animator UI

Animator ở chế độ `AnimatorUpdateMode.Normal` thường sử dụng scaled time, phù hợp với chuyển động nhân vật chịu pause/slow motion. Đối với menu cần hoạt động lúc pause:

```csharp
pauseMenuAnimator.updateMode = AnimatorUpdateMode.UnscaledTime;
```

Nhưng một số hệ thống animation có cách cập nhật riêng, ví dụ animation đồng bộ với physics hoặc tween library. Nếu dùng thư viện tween ngoài Unity, cần cấu hình update mode **unscaled** ở thư viện đó, không mặc định nó tự nhận `Animator.updateMode`.

ParticleSystem và VFX có cấu hình thời gian riêng tùy loại hiệu ứng và phiên bản Unity; kiểm tra `MainModule.useUnscaledTime` cho ParticleSystem nếu hiệu ứng cần chạy theo thời gian thực. Các hiệu ứng gameplay chịu pause thì thường nên theo thời gian game, trừ khi có yêu cầu ngược lại.

### 9.2. timeScale không tự dừng hoặc làm chậm audio

`Time.timeScale = 0` **không tự pause AudioSource**. Với menu Pause bạn có thể cần:

```csharp
AudioListener.pause = true;   // Pause audio theo listener.
AudioListener.pause = false;  // Tiếp tục audio.
```

Nếu muốn âm thanh UI vẫn phát khi phần còn lại bị pause, có thể cấu hình `AudioSource.ignoreListenerPause` cho nguồn UI phù hợp, hoặc thiết kế nhóm âm thanh riêng qua AudioMixer. Kiểm tra trải nghiệm khi bật/tắt pause, chuyển scene và khi app mất focus để tránh âm thanh phát “kẹt” hoặc không Resume.

`AudioSource.pitch` có thể điều chỉnh cao độ/tốc độ phát, nhưng không tương đương hoàn toàn với slow motion vật lý và cũng thay đổi cảm nhận âm thanh. Đừng tự đặt pitch của **mọi** nguồn theo `timeScale` nếu nhạc nền hoặc lời thoại phải giữ nguyên.

### 9.3. Camera, tween và hiệu ứng không chịu pause

Camera quay theo player dựa trên `Time.deltaTime` sẽ chậm/dừng cùng game. Nhưng camera dùng `unscaledDeltaTime` cho chuyển động giao diện (ví dụ menu zoom) vẫn hoạt động. Hãy chủ động phân loại **camera gameplay**, **camera cinematic** và **camera UI** để không có đối tượng ngoài ý muốn tiếp tục chạy khi pause.

## 10. Thử nghiệm tích hợp trong scene Unity

### 10.1. Chuẩn bị

1. Tạo scene `TimeDemo` và một GameObject root `GameSystems`, gắn `GameTimeController`.
2. Tạo GameObject `PauseInput`, gắn `PauseKeyboardInput` và kéo `GameSystems` vào field `_time`.
3. Tạo Canvas có panel `PausePanel` với `CanvasGroup`, một nút **Resume**, một nút **Slow Motion** và một Text thông báo. Giữ Canvas cùng `PauseMenuView` **active** khi pause.
4. Gắn `PauseMenuView` lên Canvas root, kéo `GameTimeController` và `PausePanel.CanvasGroup` vào Inspector. Nối `Button.onClick` của Resume đến `PauseMenuView.ResumeFromButton`; nút Slow Motion có thể gọi `GameTimeController.EnableSlowMotion` hoặc `DisableSlowMotion` qua Button tương ứng.
5. Thêm GameObject `Mover` với script di chuyển theo `Time.deltaTime`, một `Rigidbody2D` (hoặc Rigidbody 3D tùy scene), một Animator cho gameplay và `TwoClocksExample`.
6. Tạo một UI Animator riêng, gắn vào `_uiAnimator` để quan sát hoạt ảnh unscaled. Nếu dùng UI animation, hãy đảm bảo Animation Clip có chuyển động nhìn thấy.
7. Chạy Play Mode và dùng phím **Escape** để Pause/Resume, hoặc nút Resume trong panel. Có thể log thêm giá trị `Time.timeScale`, `Time.deltaTime`, `Time.unscaledDeltaTime` để so sánh.

### 10.2. Ma trận kiểm thử

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| A | Vào scene, scale mặc định 1 | Mover chạy bình thường, gameplay timer và UI timer giảm |
| B | Nhấn Escape để pause | `timeScale=0`; movement theo delta dừng; gameplay timer dừng; UI timer tiếp tục; Resume vẫn bấm được |
| C | Pause khi đang chạy `WaitForSeconds(3)` | Coroutine chờ scaled time không hoàn tất cho đến khi Resume |
| D | Pause khi đang chạy `WaitForSecondsRealtime(3)` | Coroutine hoàn tất sau khoảng 3 giây thực nếu GameObject còn active |
| E | Resume | `timeScale` trở về tỉ lệ trước Pause; scaled movement và timer tiếp tục |
| F | Bật slow motion 0,25 | Movement theo scaled time chậm lại; UI animation unscaled không bị chậm |
| G | Pause giữa slow motion, rồi Resume | Trở về `timeScale=0.25`, **không ép về 1** |
| H | Tắt slow motion | `timeScale=1`, `fixedDeltaTime` về bước ban đầu |
| I | Gỡ scene/chuyển scene | Global time được khôi phục theo policy; UI và audio không bị bỏ lại ở trạng thái pause |

Khi kiểm thử âm thanh, thêm hai nguồn AudioSource: một nguồn gameplay và một nguồn UI có thể bỏ qua `AudioListener.pause`. Quan sát sự khác biệt giữa **chỉ pause Time** và **pause cả audio**.

### 10.3. Bài thực hành tự giải

**Tình huống:** Game `MiniRunner` có nhiệm vụ hoàn thành trong **45 giây thời gian game**. Khi bị trúng đòn đặc biệt, game chạy slow motion `0.25` trong **4 giây thời gian thực**, sau đó khôi phục tỉ lệ bình thường. Người chơi có thể mở menu Pause trong giai đoạn slow motion. Menu có fade-in **0,4 giây thực** và countdown Resume **3 giây thực**.

**Yêu cầu:**

1. Chỉ ra timer nào dùng `Time.deltaTime`, timer nào dùng `Time.unscaledDeltaTime` hoặc `WaitForSecondsRealtime`.
2. Thiết kế cách quản lý **yêu cầu slow motion** nếu đang Pause: hiệu ứng slow motion cần tiếp tục đếm thời gian thực hay tạm dừng? Chọn một chính sách rõ ràng và ghi ra.
3. Viết code điều phối để sau 4 giây thực khôi phục scale chạy, **không gọi `Time.timeScale = 1f` trực tiếp từ coroutine hiệu ứng** nếu controller đang Pause.
4. Làm menu fade-in trong lúc `timeScale=0` và bảo đảm các nút vẫn nhận input.
5. Kiểm tra bước vật lý, hoạt ảnh gameplay, hoạt ảnh UI và âm thanh khi bật slow motion rồi pause.
6. Tạo các ca test: pause trước khi slow motion hết hạn, Resume sau khi đã hết hạn, chuyển scene giữa lúc Pause, và spam nút Pause liên tục.

**Tự đối chiếu:**

- **Timer nhiệm vụ 45 giây:** dùng scaled time để dừng cùng game và chậm lại khi slow motion.
- **Fade 0,4 giây và countdown Resume 3 giây:** dùng unscaled time để vẫn hoạt động khi Pause.
- **Slow motion 4 giây thực:** một policy hợp lệ là hết hạn kể cả khi game Pause; khi hết hạn, gọi `GameTimeController.DisableSlowMotion()`. Nếu đang Pause, controller chỉ đổi `_runningScale`, vẫn để `Time.timeScale = 0`; khi Resume trở về scale 1. Policy khác (đóng băng hiệu ứng khi Pause) cũng hợp lệ nếu ghi rõ và dùng đồng hồ tương ứng.
- **Không để hai nơi cùng sở hữu timeScale:** mọi yêu cầu qua controller. Giao diện và hiệu ứng chỉ ra lệnh; không ghi trực tiếp property toàn cục.
- **Khi chuyển scene:** khôi phục hoặc duy trì trạng thái thời gian theo lifetime của controller, không để scene mới bị “kẹt” ở `timeScale=0` do controller cũ đã mất.

## 11. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách kiểm tra / khắc phục |
| --- | --- | --- |
| Pause rồi không thể bấm Resume | Input/panel bị tắt theo GameObject hoặc logic Resume chờ `WaitForSeconds` | Đặt input/controller/UI trên object vẫn active; dùng unscaled time cho chờ UI |
| Pause mà Animator UI dừng | Animator dùng Normal scaled time | Đặt animator UI vào `AnimatorUpdateMode.UnscaledTime` |
| Mover vẫn chạy khi Pause | Script dùng `unscaledDeltaTime`, trực tiếp tăng vị trí hoặc không gate input | Phân loại movement gameplay; kiểm tra `IsPaused` và dùng scaled time đúng |
| `WaitForSeconds(2)` không hoàn thành khi Pause | Wait dùng scaled time | Dùng `WaitForSecondsRealtime` nếu muốn chờ real time |
| Slow motion xong game vẫn “kẹt” tốc độ chậm | Chỉ restore `timeScale` mà quên `fixedDeltaTime` hoặc có script khác ghi | Một controller quản lý cả hai giá trị; restore từ base |
| Pause giữa slow motion, Resume về tốc độ thường | Pause làm mất trạng thái scale trước khi dừng | Lưu `_runningScale` và áp lại lúc Resume |
| Physics chậm hoặc giật bất thường | Cấu hình `fixedDeltaTime` không phù hợp scale, quá nhiều collider/solver cost | Profile FixedUpdate/Physics; cân nhắc scale bước và trade-off CPU |
| Âm thanh vẫn chạy khi gameplay dừng | `timeScale` không quản lý AudioSource | Thiết kế pause audio qua `AudioListener.pause` hoặc AudioMixer |
| Coroutine countdown bị dừng khi ẩn panel | GameObject chứa coroutine bị `SetActive(false)` | Chạy coroutine trên manager còn active hoặc đừng tắt parent chứa nó |
| Bật/tắt UI nhiều lần gây lặp event | Đăng ký PauseChanged nhiều lần, không unsubscribe | Đăng ký/hủy cân đối `OnEnable/OnDisable` |
| Chuyển scene rồi scene mới vẫn paused | `Time.timeScale` là giá trị toàn cục, controller không restore | Quản lý ownership và reset theo policy chuyển scene |
| Build bị khựng khi menu mở | Fade tạo cấp phát hoặc log quá nhiều trong Update | Dùng Unity Profiler, giảm log và cấp phát không cần thiết |

## 12. Nguyên tắc kiến trúc và đo hiệu năng

**Một nguồn sự thật cho thời gian gameplay:** scene, prefab, AI và hệ thống VFX không nên tự đổi `Time.timeScale` ngẫu nhiên. Lệnh Pause, Resume, SlowMotion phải đi qua service/controller có state rõ ràng và xử lý thứ tự ưu tiên.

**Timer gắn với ý nghĩa:** cooldown và đồng hồ nhiệm vụ thuộc luật chơi, thường theo scaled time; menu fade, nút bấm, tooltip và countdown quay lại game thường theo unscaled time. Đối với đồng hồ server hoặc dữ liệu lưu, dùng nguồn thời gian và cơ chế đồng bộ chuyên biệt.

**Giữ đúng vòng đời:** coroutine, event và async callback phải có owner, cơ chế hủy khi scene bị gỡ và đường khôi phục hợp lệ khi GameObject bị tắt. Đừng dùng timer để truy cập một `Transform` đã bị hủy.

**Đo trên thiết bị đích:** slow motion và menu có thể làm thay đổi lịch vật lý, animator, audio mixer và GC. Dùng Unity Profiler để xem CPU Usage, Physics, Timeline và GC Alloc; kiểm tra cả 60 FPS, FPS không ổn định và lúc app mất focus. Không tự khẳng định một cấu hình `fixedDeltaTime` tốt cho mọi máy.

### Tài liệu Unity chính thức

- [Unity Scripting API — Time.timeScale](https://docs.unity3d.com/ScriptReference/Time-timeScale.html)
- [Unity Scripting API — Time.deltaTime](https://docs.unity3d.com/ScriptReference/Time-deltaTime.html)
- [Unity Scripting API — Time.unscaledDeltaTime](https://docs.unity3d.com/ScriptReference/Time-unscaledDeltaTime.html)
- [Unity Scripting API — Time.fixedDeltaTime](https://docs.unity3d.com/ScriptReference/Time-fixedDeltaTime.html)
- [Unity Scripting API — WaitForSeconds](https://docs.unity3d.com/ScriptReference/WaitForSeconds.html)
- [Unity Scripting API — WaitForSecondsRealtime](https://docs.unity3d.com/ScriptReference/WaitForSecondsRealtime.html)
- [Unity Scripting API — AnimatorUpdateMode](https://docs.unity3d.com/ScriptReference/AnimatorUpdateMode.html)
- [Unity Scripting API — AudioListener.pause](https://docs.unity3d.com/ScriptReference/AudioListener-pause.html)
- [Unity Manual — Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html)
