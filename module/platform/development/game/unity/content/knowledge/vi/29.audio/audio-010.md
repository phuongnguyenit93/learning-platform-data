# Kiểm thử thiết bị đầu ra, gián đoạn và thay đổi vòng đời ứng dụng

## 1. Một game có âm thanh tốt phải hoạt động đúng khi thiết bị thay đổi

Một game Unity có nhạc nền, tiếng bước chân, lời thoại, hiệu ứng va chạm và âm thanh UI có thể phát hoàn hảo trên loa máy tính khi Play trong Editor. Nhưng trên điện thoại, người chơi cắm tai nghe giữa trận, chuyển sang tai nghe Bluetooth, nhận cuộc gọi, khóa màn hình, mở ứng dụng khác rồi quay lại. Sau mỗi chuyển đổi, game cần giữ **trạng thái hợp lý**: không phát nhạc trùng, không mất âm vĩnh viễn, không tự bật tiếng khi người chơi đã chọn mute và không gây tiếng nổ lớn do thiết lập âm lượng bị reset.

Trong module `GAME_UNITY`, bài học này thuộc chương **Âm thanh** và gắn với thiết kế Scene/GameObject/Prefab, `AudioSource`/`AudioListener`, điều phối bằng C# và `MonoBehaviour`, sử dụng `AudioMixer`, quản lý tài nguyên và kiểm thử trên **Player build của thiết bị đích**.

Sau bài học, bạn có thể:

1. Phân biệt **AudioSource → AudioMixer → AudioListener → hệ thống xuất âm thanh** với thiết bị phát vật lý do hệ điều hành điều phối.
2. Xử lý riêng **pause/resume**, **focus**, **audio configuration change** và trạng thái tạm dừng do gameplay.
3. Viết bộ điều phối tránh phát lại âm thanh hai lần khi nhiều callback lifecycle xuất hiện.
4. Thiết kế test case cho loa, tai nghe có dây, Bluetooth, USB, gián đoạn bởi ứng dụng khác và chuyển Scene.
5. Đọc log, đo thời gian trễ/độ ổn định, chẩn đoán âm bị mất, đổi pitch, trễ Bluetooth và tài nguyên audio giữ lại.

**Giới hạn quan trọng:** Unity không có một API chung, bảo đảm hoạt động trên mọi nền tảng, để liệt kê và buộc chọn tất cả thiết bị đầu ra như một hộp chọn của hệ điều hành. Việc định tuyến tới loa, tai nghe, Bluetooth hay USB thông thường do **OS, driver và chính sách audio session/audio focus** quyết định. Nếu sản phẩm thật sự cần chọn output device thủ công hoặc tính năng thoại/voice chat riêng, phải kiểm tra API/plugin nền tảng và yêu cầu cấp quyền cụ thể; không được giả định `AudioSource.outputAudioMixerGroup` là công cụ chọn tai nghe vật lý.

## 2. Mô hình đường đi của tín hiệu âm thanh

```mermaid
flowchart LR
    Clip[AudioClip: Music / SFX / Voice] --> Source[AudioSource]
    Source --> Group[AudioMixer Groups: Music / SFX / Voice / UI]
    Group --> Master[AudioMixer Master]
    Master --> Listener[AudioListener và Audio Engine]
    Listener --> OS[OS Audio Session / Driver]
    OS --> Route[Loa / Tai nghe / Bluetooth / USB]
    State[Gameplay pause, focus, settings] --> Source
    State --> Master
    Events[OnApplicationPause / OnApplicationFocus / Audio config] --> State
```

| Thành phần | Điều khiển gì? | Không đồng nghĩa với |
| --- | --- | --- |
| `AudioClip` | Dữ liệu âm thanh, import/load type, length và compression | Đường xuất vật lý hoặc quyền phát nền của OS. |
| `AudioSource` | Phát một clip, volume/pitch, loop, spatial blend, mixer group | Thiết bị đầu ra được OS chọn. |
| `AudioMixer` | Nhóm, gain, hiệu ứng trộn, ducking/snapshot, volume game | Nút chỉnh âm lượng hệ thống hoặc audio focus của OS. |
| `AudioListener` | Điểm nghe 3D; trạng thái pause chung của Unity audio | Đảm bảo mọi hệ thống âm thanh bên ngoài Unity đều dừng. |
| `AudioSettings` | Cấu hình audio engine và thông báo khi cấu hình thay đổi | Một danh sách device selection đa nền tảng hoàn chỉnh. |
| Hệ điều hành | Route, audio focus/session, interrupt, volume thiết bị | Trạng thái gameplay, HP hay UI của game. |

Trong Scene có nhiều camera, thường chỉ nên có **một AudioListener hoạt động** cho trải nghiệm người chơi thông thường; camera phụ cho minimap/RenderTexture không cần tự thêm một Listener thứ hai. Khi đổi camera cutscene, hãy chuyển quyền nghe có chủ đích thay vì để hai Listener cùng hoạt động.

### Những điều cần định nghĩa trước khi viết mã

- **User mute**: người chơi chủ động tắt âm trong Settings. Quyền này phải được giữ khi đổi Scene, đổi output và resume.
- **Gameplay pause**: game tạm dừng do menu; có thể giữ âm thanh UI nhưng dừng nhạc/hiệu ứng gameplay theo thiết kế.
- **Application paused**: app tạm ngừng/đi nền; chính sách phát nền phụ thuộc sản phẩm và nền tảng.
- **Focus lost**: cửa sổ không còn focus; trên PC có thể vẫn cần nhạc, còn mobile có nhiều sự kiện focus ngắn từ bàn phím/overlay.
- **Device/configuration changed**: OS hoặc Unity thay đầu ra/tần số sample/buffer; game cần kiểm tra playback nhưng không mặc định phát lại mọi AudioSource.

**Lỗi phổ biến:** mỗi callback `OnApplicationPause(false)`, `OnApplicationFocus(true)` và `OnAudioConfigurationChanged(...)` đều gọi `musicSource.Play()`. Khi điện thoại quay lại từ cuộc gọi, nhiều callback có thể đến gần nhau làm nhạc bắt đầu lại, ngắt giữa chừng hoặc tạo hai instance nhạc nếu hệ thống spawn thêm source.

## 3. Thiết kế chính sách gián đoạn theo nhu cầu game

Không có một chính sách duy nhất phù hợp game offline, game có voice chat, game nhịp điệu và ứng dụng cần phát nhạc nền. Phải thống nhất **quy tắc sản phẩm** trước khi gắn lifecycle callbacks.

| Sự kiện | Trò chơi thông thường có thể chọn | Cần kiểm chứng |
| --- | --- | --- |
| Mở menu Pause | Dừng gameplay audio; có thể phát UI confirm nếu thiết kế yêu cầu | `AudioListener.pause` có thể dừng cả UI nếu `ignoreListenerPause` không được xử lý riêng. |
| App vào nền hoặc màn hình bị khóa | Dừng/phục hồi audio theo OS và chính sách game | Không tiếp tục tiếng SFX trong nền; không đánh mất trạng thái user mute. |
| Mất focus trên desktop | Tùy chọn tiếp tục nhạc hoặc tự pause | Test Alt-Tab, nhiều màn hình, cửa sổ game không còn focus. |
| Bàn phím ảo/system popup trên mobile | Không tự coi mọi focus loss là một lần thoát hẳn game | Tránh pause/resume rung liên tục. |
| Người dùng đổi loa sang tai nghe | Tuân theo route mới do OS chọn | Không phát song song loa và tai nghe, không mất kênh âm. |
| Thiết bị Bluetooth ngắt/kết nối lại | Theo route fallback OS, kiểm tra độ trễ và playback | Độ trễ BT có thể thay đổi lớn; không sửa bằng gọi `Play()` liên tục. |
| Cuộc gọi/báo thức/trợ lý giọng nói | OS có thể chiếm audio focus/session | Phục hồi một lần khi hợp lệ; không ghi đè nhạc của ứng dụng khác trái chính sách. |
| Cập nhật cấu hình sample rate | Engine có thể reconfigure/resample | Nhạc, giọng nói, pitch và âm lượng vẫn hợp lý sau thay đổi. |
| Chuyển Scene/cutscene | Chỉ một hệ giữ nhạc persistent và Listener chính | Không spawn bản `MusicManager` thứ hai. |

### Tạm dừng ≠ mute ≠ stop

- `AudioSource.Pause()`/`UnPause()` tác động lên một source; phù hợp khi gameplay điều khiển một luồng cụ thể.
- `AudioSource.Stop()` dừng source và thường khiến phát lại bắt đầu từ đầu; không phải cách mặc định để “giữ vị trí bài nhạc” khi người chơi tạm dừng.
- `AudioListener.pause` dừng chung phần audio engine do Listener quản lý; trạng thái DSP/scheduling có ảnh hưởng đến `AudioSettings.dspTime` và các sound đã lên lịch. `AudioSource.ignoreListenerPause` có thể cho phép nguồn cụ thể phát trong lúc Listener pause.
- `AudioMixer` giảm gain xuống mức thấp là **mute về âm lượng**, nhưng nguồn có thể tiếp tục chạy logic phát và giải mã; nó không tương đương ngừng simulation hay giải phóng bộ nhớ clip.
- **OS audio interruption** có thể khiến hệ thống ngừng xuất tiếng mà không phải do một lệnh Stop/Pause nào trong gameplay.

Với **background app**, không trông chờ `AudioListener.pause` sẽ chặn mọi trường hợp nếu có source đặt `ignoreListenerPause = true`. Nếu game không được phép phát nền, cần xem chính sách tất cả nhóm âm thanh, cấu hình ứng dụng và hành vi OS trên thiết bị thật.

## 4. Chuẩn bị Scene và Mixer cho phép thử

Tạo Scene `AudioLifecycleLab` và một Prefab `AudioBootstrap` dùng chung qua Scene. Nội dung tối thiểu:

```text
AudioLifecycleLab
├── AudioBootstrap (DontDestroyOnLoad, duy nhất một instance)
│   ├── AudioLifecycleCoordinator.cs
│   ├── MusicSource (AudioSource, 2D, loop, group Music)
│   ├── SfxSource (AudioSource, 2D, group SFX)
│   └── AudioOutputSmokeTest.cs
├── PlayerCamera (AudioListener duy nhất)
├── TestUI (Canvas: Play Loop / Stop / SFX / Pause / Mute)
└── TestEnvironment (có thể thêm một AudioSource 3D)
```

Tạo `AudioMixer` với các nhóm `Master`, `Music`, `SFX`, `UI` và `Voice` khi cần. Gán `AudioSource.outputAudioMixerGroup` tương ứng; tách nhóm giúp người dùng chỉnh volume, game giảm tiếng nhạc khi thoại và QA kiểm thử từng loại riêng.

Chọn ba clip **do nhóm có quyền sử dụng**:

1. **Loop nền ổn định**, có nhịp/điểm đánh dấu dễ nghe để phát hiện bị bắt đầu lại.
2. **One-shot ngắn** với âm đầu sắc để kiểm tra có phát và độ trễ tương đối.
3. **Clip stereo kiểm tra trái/phải** (tín hiệu kiểm tra do nhóm tự tạo hoặc có quyền) để kiểm tra đổi kênh/tai nghe; không dùng âm lượng đột ngột quá lớn.

Đặt volume ban đầu ở mức an toàn, không ép âm lượng hệ thống lên tối đa. Đảm bảo không có `AudioListener` ngoài ý muốn trên camera phụ. Trước khi test route, xác nhận clip import đúng `Load Type`: `Decompress On Load`, `Compressed In Memory` hoặc `Streaming` theo nhu cầu và phiên bản Unity.

### Cấu hình Audio trong Project

Trong **Project Settings → Audio** (vị trí/tên tùy Unity version), xem DSP buffer, speaker mode, sample rate hoặc lựa chọn hệ thống âm thanh được cung cấp. Không thay đổi `DSP Buffer Size` bừa bãi chỉ để làm thấp latency: buffer nhỏ hơn có thể tăng nguy cơ dropout khi CPU yếu.

Với sản phẩm có nhạc streaming dài, cần thử khi thiết bị bị treo I/O hoặc app đi nền; khi `AudioClip.loadType` và streaming buffer tương tác với app lifecycle, tình trạng “đã resume nhưng chưa có tiếng” có thể khác clip được giữ sẵn trong RAM.

## 5. Ví dụ C#: một nơi điều phối Pause/Focus/Configuration

Mẫu sau đặt trên `AudioBootstrap` tồn tại qua các Scene, chỉ cho phép **một instance**. Nó giữ ba loại trạng thái khác nhau: app pause, gameplay pause và focus. Mặc định **không pause chỉ vì mất focus**; có thể bật tùy chọn này cho game desktop.

### `AudioLifecycleCoordinator.cs`

```csharp
using UnityEngine;

public sealed class AudioLifecycleCoordinator : MonoBehaviour
{
    private static AudioLifecycleCoordinator instance;

    [SerializeField] private bool pauseWhenFocusLost;

    private bool appPaused;
    private bool gamePaused;
    private bool hasFocus = true;

    private void Awake()
    {
        if (instance != null && instance != this)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        DontDestroyOnLoad(gameObject);
    }

    private void OnEnable()
    {
        if (instance != this) return;
        AudioSettings.OnAudioConfigurationChanged +=
            OnAudioConfigurationChanged;
        ApplyPauseState("OnEnable");
        LogAudioConfig("Startup", false);
    }

    public void SetGameplayPaused(bool paused)
    {
        gamePaused = paused;
        ApplyPauseState("GameplayPause");
    }

    private void OnApplicationPause(bool paused)
    {
        if (instance != this) return;
        appPaused = paused;
        ApplyPauseState(paused ? "AppBackground" : "AppResume");
    }

    private void OnApplicationFocus(bool focus)
    {
        if (instance != this) return;
        hasFocus = focus;
        ApplyPauseState(focus ? "FocusGained" : "FocusLost");
    }

    private void OnAudioConfigurationChanged(bool deviceWasChanged)
    {
        if (instance != this) return;
        LogAudioConfig("AudioConfigChanged", deviceWasChanged);
        // Chỉ khôi phục chính sách pause đã biết.
        // Không Play lại mọi AudioSource theo sự kiện này.
        ApplyPauseState("AudioConfigChanged");
    }

    private void ApplyPauseState(string reason)
    {
        bool shouldPause = appPaused || gamePaused ||
            (pauseWhenFocusLost && !hasFocus);

        if (AudioListener.pause == shouldPause) return;

        AudioListener.pause = shouldPause;
        Debug.Log(
            $"[AUDIO] {reason}; listenerPause={shouldPause}; " +
            $"appPaused={appPaused}; gamePaused={gamePaused}; " +
            $"focused={hasFocus}; t={Time.realtimeSinceStartupAsDouble:F2}");
    }

    private static void LogAudioConfig(string source, bool deviceChanged)
    {
        AudioConfiguration config = AudioSettings.GetConfiguration();
        Debug.Log(
            $"[AUDIO] {source}; deviceChanged={deviceChanged}; " +
            $"sampleRate={config.sampleRate}; " +
            $"dspBuffer={config.dspBufferSize}; " +
            $"speakerMode={config.speakerMode}; " +
            $"realVoices={config.numRealVoices}; " +
            $"t={Time.realtimeSinceStartupAsDouble:F2}");
    }

    private void OnDisable()
    {
        if (instance != this) return;
        AudioSettings.OnAudioConfigurationChanged -=
            OnAudioConfigurationChanged;

        // Mẫu dùng đúng một owner của AudioListener.pause.
        // Không để một instance bị dỡ khiến Listener kẹt pause.
        AudioListener.pause = false;
    }

    private void OnDestroy()
    {
        if (instance == this) instance = null;
    }
}
```

**Giải thích trạng thái:** nếu game đang Pause, `SetGameplayPaused(true)` được gọi. Trong lúc đó người chơi chuyển app ra nền rồi trở lại; `OnApplicationPause(false)` chỉ xóa cờ `appPaused`, nhưng `gamePaused` vẫn true, nên âm thanh **không tự mở lại trái ý muốn**. Chỉ khi menu gameplay gọi `SetGameplayPaused(false)`, Coordinator mới có thể bỏ `AudioListener.pause` nếu mọi điều kiện khác đều cho phép.

**Lưu ý khi tích hợp:**

- Đây là ví dụ về **một nơi sở hữu `AudioListener.pause`**. Nếu game còn hệ cinematic, voice chat hoặc audio manager khác trực tiếp ghi thuộc tính này, cần hợp nhất thành chính sách pause theo token/priority thay vì để nhiều script tranh quyền.
- `OnApplicationPause` và `OnApplicationFocus` không có thứ tự tuyệt đối giống nhau giữa Android, iOS, desktop, phiên bản OS và loại interruption. Code giữ **các cờ độc lập**, tránh suy “focus gained = chắc chắn app đã resume”.
- `pauseWhenFocusLost` có thể gây pause ngắn khi người dùng tương tác với bàn phím ảo, notification hoặc system overlay. Giữ mặc định false cho thử nghiệm mobile, rồi quyết định chính sách theo sản phẩm.
- `OnDisable` bỏ pause vì manager được giả định là owner duy nhất và persistent. Khi sản phẩm cần handoff nhiều owner, **không dùng thao tác reset này nguyên xi**; phải chuyển ownership một cách xác định.
- Log chỉ ghi khi lifecycle/config thay đổi, không mỗi frame. Với bản Release, chuyển sang telemetry thưa hoặc tắt log nhạy cảm/không cần thiết; tên thiết bị cá nhân và dữ liệu tài khoản không thuộc log này.

**Điều script không làm:** chọn tai nghe Bluetooth, giành audio focus từ ứng dụng khác, bật quyền phát nhạc nền của iOS/Android, bảo đảm audio hardware sẽ hồi phục trong một frame hoặc tự sửa dữ liệu streaming bị hỏng. Unity và hệ điều hành quản lý những phần đó theo cấu hình nền tảng; cần thử trên thiết bị thật.

## 6. Ví dụ C#: bảng kiểm tra đường xuất và khả năng phát lại

Gắn script thử nghiệm vào `AudioBootstrap`; gán một `AudioSource` nhạc loop, một `AudioSource` SFX và một clip kiểm tra. Các nút UI có thể gọi trực tiếp các hàm public. Sử dụng **hai source** để tránh `PlayOneShot` tác động sai lên state của nhạc nền.

### `AudioOutputSmokeTest.cs`

```csharp
using UnityEngine;

public sealed class AudioOutputSmokeTest : MonoBehaviour
{
    [SerializeField] private AudioSource loopSource;
    [SerializeField] private AudioSource sfxSource;
    [SerializeField] private AudioClip sfxClip;

    private bool userRequestedLoop;

    public void StartLoop()
    {
        if (loopSource == null || loopSource.clip == null) return;

        userRequestedLoop = true;
        loopSource.loop = true;
        if (!loopSource.isPlaying) loopSource.Play();
        Log("LoopRequested");
    }

    public void StopLoop()
    {
        userRequestedLoop = false;
        if (loopSource != null) loopSource.Stop();
        Log("LoopStopped");
    }

    public void PlayProbeSfx()
    {
        if (sfxSource == null || sfxClip == null) return;
        sfxSource.PlayOneShot(sfxClip);
        Log("ProbeSfx");
    }

    public void InspectPlayback()
    {
        bool playing = loopSource != null &&
                       loopSource.isPlaying;
        Debug.Log(
            $"[AUDIO TEST] userWantsLoop={userRequestedLoop}; " +
            $"isPlaying={playing}; listenerPause={AudioListener.pause}; " +
            $"time={Time.realtimeSinceStartupAsDouble:F2}");
    }

    private static void Log(string action)
    {
        Debug.Log(
            $"[AUDIO TEST] {action}; " +
            $"time={Time.realtimeSinceStartupAsDouble:F2}");
    }
}
```

**Quy trình thử:**

1. Bấm **Start Loop**, nghe nhạc ổn định và xác nhận âm lượng an toàn.
2. Bấm **Probe SFX** nhiều lần với khoảng cách rõ ràng, xác nhận không tự phát đôi.
3. Cắm/rút tai nghe hoặc đổi output theo UI của hệ điều hành, chờ route ổn định.
4. Bấm **Inspect Playback**: đối chiếu `userWantsLoop`, `isPlaying`, `AudioListener.pause`, **âm thanh thực sự nghe được** và log `OnAudioConfigurationChanged`.
5. Nếu nhạc bị mất sau một chuyển đổi, kiểm tra xem do Listener pause, AudioSource, mixer mute, clip/load hay OS audio session. Chỉ khi hiểu nguyên nhân mới quyết định cơ chế recovery.

`AudioSource.isPlaying` **không đủ để kết luận người dùng đang nghe thấy tiếng**: có thể mixer mute, volume thiết bị = 0, route không mong muốn, OS interruption hoặc nguồn phát ở vị trí 3D ngoài phạm vi nghe. Ngược lại, khi tạm dừng, giá trị `isPlaying` cần được diễn giải cùng state pause; không tự gọi `Play()` chỉ vì thấy false.

Nếu một stream thực sự không hồi phục sau route change trên một platform cụ thể, có thể bổ sung **recovery một lần** khi app active và chính sách cho phép, dựa trên `userRequestedLoop` và tình trạng nguồn phát. Phải kiểm soát khả năng **khởi động lại bài nhạc** hoặc lệch đồng bộ; đừng phát lại mọi instance khi một notification đến.

## 7. Volume game, mute và âm lượng hệ điều hành

Game thường có slider `Master`, `Music`, `SFX`, `Voice`. Những slider đó nên điều khiển **AudioMixer groups**, không chỉnh âm lượng vật lý của điện thoại. Khi headset được rút ra, không tự “cứu âm” bằng cách tăng mixer lên 0 dB nếu người chơi đã hạ xuống -30 dB.

### Quy đổi mức slider tuyến tính sang decibel

Với giá trị slider `v` trong [0,1], một quy đổi phổ biến để bắt đầu:

```text
gainDb = 20 × log10(max(v, 0.0001))
if v == 0: use an explicit mute floor such as -80 dB
```

Ví dụ `v = 0,5` tương đương khoảng **-6,02 dB**, không phải “một nửa độ to cảm nhận”. Với nhiều AudioMixer, tên parameter phải được **Expose** trước để C# `AudioMixer.SetFloat` có thể điều khiển.

### `UserVolumeSetting.cs`

```csharp
using UnityEngine;
using UnityEngine.Audio;

public sealed class UserVolumeSetting : MonoBehaviour
{
    [SerializeField] private AudioMixer mixer;
    [SerializeField] private string exposedParameter = "MasterVolumeDb";

    public void SetVolume01(float sliderValue)
    {
        if (mixer == null) return;

        float volume = Mathf.Clamp01(sliderValue);
        float decibels = volume <= 0f
            ? -80f
            : Mathf.Clamp(20f * Mathf.Log10(volume), -80f, 0f);

        if (!mixer.SetFloat(exposedParameter, decibels))
            Debug.LogWarning("AudioMixer parameter chưa Expose.");
    }
}
```

Script minh họa **không tự lưu settings**. Trong game thật, giữ giá trị user trong một `AudioSettingsModel` hoặc hệ lưu phù hợp và áp lại sau khi đọc dữ liệu người chơi. Nếu dùng `AudioMixerSnapshot` để duck nhạc khi có thoại, kiểm tra tương tác với các **Exposed Parameters** vì việc điều khiển trực tiếp một parameter có thể khác mong đợi khi transition snapshot.

**Phân biệt:**

- Volume của AudioMixer/SFX có thể là 100% trong game, nhưng người dùng tắt âm lượng hệ thống: đây không nhất thiết là lỗi Unity.
- Người dùng bật `mute` trong game: đổi route thiết bị hoặc resume **không được tự gỡ mute**.
- iOS silent switch, Android audio focus, chế độ chuông/media và quyền phát nền có hành vi khác nhau theo platform/configuration. Không suy từ một máy rằng tất cả máy đều giống.

## 8. Đổi output device: ba mức kiểm thử

### 8.1. Loa tích hợp ↔ tai nghe có dây

**Setup:** chạy một clip stereo có tín hiệu trái/phải, một loop và SFX riêng. Bắt đầu với loa; cắm tai nghe khi loop đang chạy, rồi rút khi SFX vừa kết thúc. Ghi:

- Route thay đổi có được OS thực hiện không? Âm có chuyển đúng tới thiết bị người dùng chọn không?
- Có âm phát trùng, phát ở cả loa và tai nghe khi không mong muốn, bị ngắt vĩnh viễn hoặc đột ngột tăng âm lượng không?
- SFX đã phát trước khi cắm thiết bị có kết thúc hợp lý không? Nhạc có giữ vị trí tương đối thay vì luôn quay về đầu không?
- Stereo trái/phải có đúng trên tai nghe không? `AudioSource.panStereo` và 3D spatialization có làm sai kênh không?

Việc AudioSettings gửi `OnAudioConfigurationChanged(true)` là dấu hiệu hữu ích, nhưng **không đảm bảo mọi thay đổi route đều có callback trên mọi OS/driver**. Biên bản QA cần ghi hành vi nghe được và thông tin nền tảng ngay cả khi không có callback.

### 8.2. Bluetooth/AirPods/loa không dây

Bluetooth có thể phát sinh độ trễ lớn hơn loa có dây. Với thiết bị hỗ trợ micro Bluetooth, OS có thể đổi giữa profile nghe nhạc và profile thoại khi một app khác bật microphone. Các tính năng và profile cụ thể phụ thuộc hệ điều hành, thiết bị và phiên bản.

**Bài kiểm tra:** kết nối tai nghe BT, phát nhạc và SFX, đổi route sang loa, chuyển lại BT; bật một ứng dụng khác có voice call hoặc microphone trong điều kiện được phép, rồi quay lại game. Không giả định latency/pitch phải giữ nguyên từng millisecond sau profile switch; mục tiêu là **không mất tiếng, không méo nặng, không gấp đôi âm và có độ trễ chấp nhận được**.

Với game âm nhạc/nhịp điệu, latency BT là một yêu cầu sản phẩm riêng: cần bước **hiệu chuẩn độ trễ thực tế** hoặc cảnh báo khi thiết bị không đáp ứng. Đổi `DSP Buffer Size` của Unity không xóa độ trễ mã hóa, truyền không dây và buffer từ OS.

### 8.3. USB audio, HDMI và nhiều thiết bị trên PC

Khi người chơi chuyển thiết bị mặc định của Windows/macOS hoặc cắm USB DAC/HDMI, audio engine có thể được OS hoặc Unity cấu hình lại. Không tự suy rằng AudioMixer group sẽ chuyển route. Test ít nhất:

- Đổi **default output** trước khi mở game.
- Đổi khi loop đang chạy.
- Rút thiết bị output đang dùng để OS fallback về loa khác.
- Mở game ở chế độ full-screen/windowed rồi Alt-Tab trong lúc đổi output.

Nếu game cần cho người dùng chọn output độc lập với OS, đây là **yêu cầu native integration hoặc middleware chuyên dụng** cần được kiểm chứng trên từng platform; chỉ dùng `AudioSettings.GetConfiguration()` không liệt kê được danh sách tên thiết bị cho một dropdown đa nền tảng.

## 9. Gián đoạn bởi OS và các ứng dụng khác

| Gián đoạn | Thiết lập test | Điều cần xác minh |
| --- | --- | --- |
| Cuộc gọi tới/đang diễn ra | Thiết bị test có sim/dịch vụ phù hợp hoặc công cụ mô phỏng đáng tin cậy | Game ngừng/phục hồi audio hợp chính sách, không phát bất ngờ lên loa. |
| Báo thức/thông báo | Dùng notification/alarm trên máy test, không liên quan dữ liệu cá nhân | Không reset loop hoặc user settings chỉ vì có âm thanh hệ thống. |
| Ứng dụng nhạc khác | Mở nhạc khác rồi vào game, sau đó quay lại app nhạc | Quy tắc audio focus/mixing/ducking được tôn trọng theo sản phẩm. |
| Trợ lý giọng nói | Gọi trợ lý theo thao tác người dùng trên máy test | Không kẹt trạng thái mute sau khi đóng overlay. |
| Micro/voice chat | Bật/tắt quyền micro hoặc phiên thoại trong kịch bản có consent | Output route, sample rate, latency và audio mixing không vỡ. |
| Permission dialog/system settings | Mở hộp thoại hoặc trang Settings rồi quay lại | Không nhầm focus loss ngắn với gameplay pause vĩnh viễn. |
| Màn hình khóa/ứng dụng nền | Khóa/mở màn hình, Home → quay lại | Không tự bật audio trong nền nếu game không có quyền/chính sách đó. |

**Không tự phát âm nền bằng cách bật `Application.runInBackground` rồi cho rằng OS sẽ cho phép.** Thuộc tính này ảnh hưởng vòng lặp ứng dụng trong những ngữ cảnh hỗ trợ, không thay thế quyền audio background/session, quy định cửa hàng hoặc chính sách OS.

### Cần lưu những state gì để khôi phục?

Ít nhất nên có: `userMuted`, lựa chọn Music/SFX/Voice volume, `gamePaused`, âm nhạc mà người chơi **chủ động muốn phát**, trạng thái Scene/cutscene và mixer state. Với nhạc cần đồng bộ chặt, có thể lưu một mốc playback/timeSamples/DSP schedule khi phù hợp, nhưng phải xét clip compression, buffering và việc audio engine có bị tái cấu hình. **Không dùng `AudioSettings.dspTime` như đồng hồ chạy đều qua mọi pause:** thời gian DSP có thể bị dừng khi Unity audio pause.

Một cách phục hồi đúng thường là:

1. Nhận callback lifecycle; **cập nhật cờ**, không vội spawn nguồn mới.
2. Chờ game/OS ở trạng thái active theo chính sách; xác định user vẫn muốn nghe gì.
3. Kiểm tra nguồn đang sống, Mixer không mute ngoài ý muốn, clip/stream còn hợp lệ.
4. Chỉ **restart/re-schedule** nội dung cần thiết một lần nếu được chứng minh đã mất; ghi dấu sự kiện recovery.
5. Không khôi phục một SFX one-shot đã kết thúc từ nhiều giây trước chỉ vì app vừa trở lại.

## 10. Chuyển Scene, AudioListener và singleton manager

Một lỗi phổ biến là Scene menu có `MusicManager`, Scene gameplay cũng có `MusicManager`. Khi dùng `DontDestroyOnLoad`, cả hai tồn tại và phát hai bản nhạc. Ngược lại, nếu AudioSource nhạc là child của Scene cũ và bị Destroy, manager persistent có thể giữ một reference Unity không còn hợp lệ.

### Quy tắc sở hữu

- Chỉ một **AudioBootstrap/AudioDirector** quản lý nhạc dài và Mixer trong ứng dụng thông thường; duplicate phải bị hủy hoặc không được tạo.
- **AudioListener** thuộc camera người chơi đang hoạt động. Khi chuyển cutscene, cân nhắc disable/enable Listener theo một owner; không để thêm Listener trên camera mini-map, RenderTexture hoặc Scene preview.
- SFX theo gameplay có thể là các `AudioSource` trên Prefab hoặc một **pool one-shot**; Scene unload phải dọn source theo vòng đời đã thiết kế.
- Nếu nhạc phải nối mượt qua nhiều Scene, giữ nguồn nhạc trong bootstrap, không gọi `Play()` từ cả `Start` menu và `Start` gameplay.
- Nếu phải thay nhạc, crossfade hai source có chủ đích qua Mixer/group/volume, giới hạn số nguồn và giải phóng clip/bundle khi không còn dùng.
- Tránh gọi `Resources.UnloadUnusedAssets` hoặc release Addressables handle của clip khi nguồn/instance vẫn cần clip đó; giải phóng đúng theo owner và dependency.

### Chú ý AudioMixer và Pause

Nhiều game muốn âm UI vẫn phát trong **gameplay pause**. `AudioSource.ignoreListenerPause` có thể dùng cho một UI source trong thiết kế phù hợp. Nhưng nếu người chơi chuyển app ra nền, source này có thể là ngoại lệ đối với `AudioListener.pause`. Vì vậy, ứng dụng phát hành nên tách **gameplay-paused** và **app-background** ở tầng chính sách âm thanh, hoặc điều khiển nhóm/AudioSource riêng để không phát UI ngoài ý muốn khi app không hoạt động.

## 11. Độ trễ, DSP buffer, sample rate và giọng nói

### Độ trễ của tín hiệu kiểm tra

Một phép đo thô:

```text
DSP buffer duration ≈ dspBufferSize / sampleRate
```

Ví dụ cấu hình có `dspBufferSize = 512` samples, `sampleRate = 48000` Hz thì một buffer tương ứng **512/48000 = 0,01067 giây ≈ 10,67 ms**. Đây **không phải độ trễ tai nghe thực tế**. Tổng thời gian từ nút bấm đến âm thanh nghe được còn có input processing, audio engine queuing, nhiều buffer, OS, driver, DAC, Bluetooth và độ trễ xử lý của thiết bị.

Muốn đo **input-to-audible latency**, cần một phép đo ngoài hệ thống hoặc setup loopback/ghi nhận audio có đồng hồ đồng bộ đáng tin cậy. Đo `Time.realtimeSinceStartup` trước/sau `AudioSource.PlayOneShot` chỉ đo thời điểm **gọi API**, không phải thời điểm loa phát âm thanh. Nếu dùng microphone để đo, cần xin quyền phù hợp và tránh thu dữ liệu âm thanh cá nhân ngoài mục tiêu test.

### Sample rate và pitch

Clip có thể được import ở sample rate khác output device (ví dụ nguồn 44,1 kHz còn output 48 kHz). Audio engine có thể resample; điều này không có nghĩa clip sẽ tự phát sai pitch. Khi đổi output, theo dõi:

- `AudioSettings.GetConfiguration().sampleRate` và `dspBufferSize` trước/sau đổi.
- Âm thanh bị **rè, đứt, méo, tăng/giảm pitch**, hoặc bị thiếu kênh.
- Streaming clip có bị mất tiếng vì I/O/tải clip không?
- Giọng nói và nhạc 3D có thay âm lượng tương quan ngoài dự kiến không?

`AudioSettings.OnAudioConfigurationChanged(bool deviceWasChanged)` chỉ nói rằng cấu hình engine thay đổi và có cờ gợi ý nguyên nhân. Nó không cung cấp một hợp đồng để mọi nguồn tự restart sau khi callback; nếu có một bug platform-specific, cần log trạng thái và test workaround trên đúng phiên bản OS/Unity.

### 2D/3D audio và mono/stereo

Khi thử loa và tai nghe, tách:

- **2D audio** (`AudioSource.spatialBlend = 0`): phù hợp music/UI, thường không cần định vị theo thế giới.
- **3D audio** (`spatialBlend = 1`): nghe theo khoảng cách, vị trí Listener, rolloff, spatializer nếu có.
- **Mono vs stereo** và kênh trái/phải: một clip stereo có thể nghe đúng qua tai nghe nhưng một thiết lập spatialization/AudioMixer sai khiến nguồn 3D lệch cảm giác.

Nếu thiết bị Bluetooth chuyển profile khi dùng microphone, chất lượng hoặc channel layout có thể đổi; với voice chat, phải thử mic permission, input/output route và lẫn tiếng/echo theo công cụ riêng, không suy từ bài test nhạc 2D rằng toàn hệ thoại đúng.

## 12. Ma trận kiểm thử thực tế trên thiết bị đích

Trước khi chạy, ghi **build ID, Unity version, OS, model thiết bị, route ban đầu, sample rate, DSP buffer, clip load type, volume game, volume OS, trạng thái user mute, trạng thái ứng dụng và kỳ vọng sản phẩm**. Mỗi ca dùng cùng bộ clip; không tự thay nhạc hoặc source giữa hai lượt.

| Mã | Tình huống | Tiêu chí kiểm tra |
| --- | --- | --- |
| A01 | Khởi động game với loa tích hợp | Nhạc/one-shot phát đúng, không có hai AudioListener. |
| A02 | Cắm tai nghe có dây trong lúc nhạc loop | Route chuyển đúng, không restart/trùng nhạc ngoài chủ đích. |
| A03 | Rút tai nghe trong lúc nhạc/SFX | Fallback hợp OS, không tăng âm bất ngờ, không mất tiếng vĩnh viễn. |
| A04 | Stereo trái/phải qua tai nghe | Đúng kênh, không đảo nhầm bởi pan/spatialization. |
| A05 | Kết nối/disconnect Bluetooth khi chơi | Route/latency chấp nhận được, không tạo source trùng. |
| A06 | Tai nghe BT chuyển profile khi app khác dùng mic | Không crash/không kẹt mute, voice/mixer theo chính sách. |
| A07 | PC đổi default output (USB/HDMI/loa) | Engine/OS chọn output theo thiết kế, log config hữu ích. |
| A08 | Alt-Tab/mất focus trên PC | Âm tiếp tục hay pause đúng setting `pauseWhenFocusLost`. |
| A09 | App mobile về Home rồi trở lại | Không phát tiếng không được phép ở nền, resume đúng một lần. |
| A10 | Khóa/mở màn hình | Không restart vô hạn, không phát one-shot cũ sau resume. |
| A11 | Cuộc gọi/trợ lý/notification | Tôn trọng audio focus/interrupt, giữ user mute và gameplay state. |
| A12 | Pause menu đang mở → app đi nền → trở lại | Game vẫn paused, không tự phát nhạc khi chưa unpause. |
| A13 | App đi nền khi đang stream clip dài | Phục hồi hoặc báo lỗi có kiểm soát, không kẹt silence. |
| A14 | Đổi Scene menu → gameplay → menu 20 lần | Không tăng AudioDirector/Listener/source ngoài ý muốn. |
| A15 | Chuyển Camera gameplay ↔ cutscene | Chỉ một Listener active, không đổi âm 3D sai vị trí. |
| A16 | User đặt mute/âm lượng thấp rồi đổi route | Không tự reset volume, không gây tiếng lớn sau chuyển output. |
| A17 | Thiết bị sample rate/buffer thay đổi | Không sai pitch, stutter kéo dài, nguồn không bị mất ngoài dự kiến. |
| A18 | Android/iOS/PC bản Release | Đúng chính sách OS, hiệu năng và volume; không dựa chỉ vào Editor. |

**Không nhất thiết mọi máy hỗ trợ mọi thiết bị:** nếu smartphone không có cổng tai nghe, ghi **N/A – thiếu hardware**, rồi dùng USB-C/adapter hoặc máy phù hợp khác. Không đánh dấu PASS cho tình huống chưa thử được. Khi test cuộc gọi hoặc quyền micro, dùng thiết bị thử và tài khoản/nguồn liên lạc được phép; không lấy mẫu thoại/âm thanh người dùng thật làm dữ liệu QA ngoài mục đích.

### Kiểm thử dài hạn và “recovery storm”

Chạy thêm **20 chu kỳ route change hoặc app pause/resume**, có khoảng cách giữa các chu kỳ. Sau mỗi lần:

1. Xác minh đúng số MusicSource, SFXSource và AudioListener.
2. Ghi sự kiện pause/focus/configuration cùng **thứ tự callback thực tế**, không giả định thứ tự.
3. Phát một SFX kiểm tra; nhạc loop không xuất hiện thành hai luồng song song.
4. Đảm bảo âm lượng user và trạng thái Pause giữ nguyên.
5. So snapshot/counter bộ nhớ sau lượt 1, 10, 20 và kiểm tra clip/bundle/source nào còn reference.

Việc callback đến nhiều lần không nhất thiết là bug; bug là **xử lý không idempotent**, ví dụ cứ mỗi callback tạo thêm một source hoặc gọi `PlayOneShot` của âm thông báo resume.

## 13. Cách đo và phân tích khi test thất bại

| Triệu chứng | Tầng cần ưu tiên | Phép thử phân biệt |
| --- | --- | --- |
| Không tiếng sau resume | Listener.pause, source, mixer, OS focus, clip streaming | So `userRequestedLoop`, `isPlaying`, mixer gain và SFX 2D khi app active. |
| Nhạc bắt đầu từ đầu sau cắm BT | Script gọi `Play()` trong callback hoặc engine reset | Kiểm tra log thứ tự route/config và số lần StartLoop/recovery. |
| Hai bản nhạc chồng nhau | Duplicate AudioDirector, nhiều AudioSource, PlayOneShot không giới hạn | Đếm source active và Instance giữ qua Scene. |
| SFX bị mất nhưng nhạc vẫn phát | SFX group mute, voice count, source/pool, import clip | Thử one-shot trên source khác cùng Mixer group và clip có dữ liệu. |
| Âm phát sau khi user mute | Settings chưa được áp lại, mixer parameter reset, source bypass group | So giá trị lưu, AudioMixer route, group/source. |
| Mất stereo/đổi pitch | Device profile, spatialization, format/sample rate, plugin | Test clip kênh trái/phải và config trước/sau route. |
| Có tiếng ở nền khi không muốn | `ignoreListenerPause`, quyền background audio, audio session | Kiểm tra UI source và OS; không chỉ nhìn cờ `AudioListener.pause`. |
| Lag sau quay lại app | Shader/asset load, streaming, CPU spike hoặc audio reinit | Dùng Profiler CPU/Timeline, log audio events và frame time. |
| Pop/click khi đổi route | Đột ngột thay gain, clip boundary, audio hardware reinit | So fade/mixer, waveform và device/OS behavior. |
| SFX trễ rõ qua Bluetooth | Codec/profile/OS buffering | So có dây và BT cùng thao tác; đo latency thực nếu game nhịp điệu. |
| Bộ nhớ tăng sau 20 lần chuyển Scene | Clip/AudioSource/AudioMixer refs, Manager trùng, Addressables handle | Memory Profiler snapshot và kiểm tra owner/`OnDisable`. |
| Không có `OnAudioConfigurationChanged` khi rút tai nghe | Platform/OS không phát callback cho tình huống đó | Lấy bằng chứng audio route thực, không phụ thuộc callback duy nhất. |

### Profiler nào giúp điều tra?

- **CPU Usage/Timeline**: chi phí main thread lúc resume, script callback, giải nén/tải clip, tạo nguồn phát và GC.
- **Audio module của Unity Profiler** (khi khả dụng): active voices, audio memory, clips và nguồn đang phát theo phiên bản.
- **Memory Profiler**: vòng đời clip/native audio buffer, AudioSource GameObject, tham chiếu giữ bởi singleton, Addressables/AssetBundle.
- **Android Studio, logcat, Xcode Instruments và log nền tảng**: trạng thái audio focus/route/session, crash hoặc process restart trong những giới hạn được hỗ trợ.
- **Thiết bị nghe thật hoặc thiết bị đo loopback**: xác minh âm phát vật lý, mức âm và latency. Số liệu Unity `isPlaying` không thay thế phép nghe.

**Lưu ý:** Development Build/Profiler có thể làm tăng latency hoặc thay đổi frame time. Phép xác minh cuối về route, âm lượng và cảm nhận phải chạy trên **build đại diện phát hành** với đúng OS/hardware mục tiêu.

### Mẫu log kiểm thử thủ công

```text
Build: GAME_UNITY-Android-QA-017 (ví dụ minh họa)
Device/OS: model test / OS version
Route before: Wired Headphones
Route after: Built-in Speaker
Scenario: A03 - unplug during loop playback
Unity audio config: sampleRate=48000; dspBuffer=512
App state: active; gameplayPaused=false; userMuted=false
Music state: intended=playing; playback perceived=continuous
One-shot SFX: 1 click/1 user input
Result: PASS / FAIL / N-A
Evidence: internal video/log identifier
```

Đây là **mẫu**, không phải dữ liệu đo thực tế. Không ghi số điện thoại, cuộc gọi hay danh tính người dùng vào biên bản không cần thiết.

## 14. Bài tập tình huống: game mobile có nhạc và tai nghe Bluetooth

**Bối cảnh:** game hành động Unity chạy trên Android và iOS. Một `AudioBootstrap` persistent có MusicSource đang loop, SFXSource cho trúng đòn và AudioMixer phân Music/SFX/UI. Player mở Pause menu rồi khóa điện thoại. Trong lúc khóa, người chơi kết nối tai nghe Bluetooth. Khi mở khóa, Unity gửi hai callback lifecycle gần nhau và có thể có thông báo đổi cấu hình audio. Team từng gặp lỗi **nhạc tự phát hai lần**, còn SFX UI đôi khi vẫn phát dù app đang ở nền.

Dữ kiện kỹ thuật giả định để tính toán: output sample rate **48.000 Hz**, DSP buffer **512 samples**; nhạc nền dài 90 giây; mục tiêu game **30 FPS**. Các số là tình huống học tập, không phải yêu cầu chung của mọi thiết bị.

### Yêu cầu

1. Giải thích khác biệt giữa **gamePaused**, **appPaused**, **hasFocus** và **audio configuration changed**. Đề xuất quy tắc để không tự resume khi menu Pause vẫn mở.
2. Tìm hai nguyên nhân có thể khiến nhạc phát đôi và hai nguyên nhân khiến UI SFX vẫn phát trong nền. Xác định quyền sở hữu MusicSource/Listener.
3. Tính thời lượng lý thuyết một DSP buffer từ **512/48.000 giây**. Giải thích vì sao kết quả **không phải** input-to-ear latency của tai nghe Bluetooth.
4. Thiết kế UI kiểm thử với nút Loop/Stop/SFX/Inspect và thông tin log tối thiểu.
5. Lập sáu ca thử có: loa → tai nghe BT, nhận cuộc gọi, Pause → background → resume, Scene reload, user mute và fallback khi BT mất kết nối.
6. Nếu callback đổi cấu hình xuất hiện ba lần sau mở khóa, chứng minh vì sao không nên gọi `AudioSource.Play()` ba lần; mô tả cơ chế idempotent hoặc recovery có điều kiện.
7. Nêu dữ liệu cần đo/ghi trên Android, iOS và build Release để kết luận lỗi đã được xử lý.

### Tự đối chiếu

- `gamePaused` là trạng thái từ menu; `appPaused` thuộc lifecycle; `hasFocus` không đồng nghĩa chắc chắn app active; config change có thể xảy ra riêng. Chỉ bỏ pause khi **mọi điều kiện đang giữ pause đã được gỡ**.
- Nhạc phát hai lần có thể do hai AudioDirector qua Scene hoặc callback tạo/phát thêm một source; nguồn UI `ignoreListenerPause` hoặc cơ chế OS audio session/background có thể là yếu tố khiến UI vẫn phát.
- `512/48000 ≈ 0,01067 s = 10,67 ms`, không kể OS, Bluetooth, decode/codec và các buffer khác.
- Recovery phải kiểm tra user intent, pause/mute, AudioSource còn sống và bằng chứng mất playback; **không replay one-shot cũ**.
- Bộ kiểm thử cần cả nghe thực, log event, số AudioSource/Listener, memory sau nhiều chu kỳ và quan sát OS audio route.

## 15. Checklist phát hành

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Chính sách audio khi gameplay pause, app pause và mất focus rõ chưa? | Có state độc lập và một owner điều phối. |
| User mute/volume được giữ sau route change và resume chưa? | Không reset gain, không phát bất ngờ. |
| Loa, tai nghe, Bluetooth, USB/HDMI có được test khi phù hợp chưa? | Có kết quả PASS/FAIL/N-A, thiết bị và OS đi kèm. |
| Sự kiện cấu hình audio có được xử lý idempotent không? | Không spawn/Play trùng trong các callback liên tiếp. |
| Đã thử interruption hệ điều hành và micro/voice chat nếu có chưa? | Tôn trọng audio focus/session và quyền thiết bị. |
| Có dọn AudioSource, clip/handle và Listener qua Scene không? | Không duplicate singleton, không giữ reference sai hoặc leak. |
| Có hiểu khác biệt DSP buffer và latency nghe được không? | Không tuyên bố latency từ riêng một API timestamp. |
| Đã kiểm tra audio trên Player build thiết bị đích chưa? | Có build ID, OS/route, log, bằng chứng nghe, Profiler và test nhiều vòng. |

**Ghi nhớ:** âm thanh Unity không chỉ là `AudioSource.Play()`. Chất lượng sản phẩm còn phụ thuộc đường xuất do hệ điều hành quản lý, chính sách gián đoạn, vòng đời ứng dụng và cách giữ trạng thái của người chơi. Hãy **tách gameplay pause khỏi app pause và focus**, phản ứng với đổi cấu hình audio mà không phát trùng, giữ nhất quán quyền sở hữu AudioSource/Mixer/Listener và kiểm thử trên loa, tai nghe cùng build thiết bị thật. Một lần resume thành công là khi người chơi nghe đúng thứ họ mong muốn, ở đúng mức âm lượng, **không bị đánh thức bởi âm thanh cũ hoặc nguồn phát ngoài ý muốn**.
