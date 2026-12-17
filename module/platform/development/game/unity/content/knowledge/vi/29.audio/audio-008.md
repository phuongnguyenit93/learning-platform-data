# Quản lý nguồn phát bằng pool và giới hạn số âm đồng thời

> **Chương:** Âm thanh  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Trong một trận chiến, mười kẻ địch cùng bắn, ba nhân vật trúng đòn và người chơi nhấn nút mở menu. Nếu mỗi sự kiện tạo một GameObject có `AudioSource` mới, game có thể tạo hàng chục nguồn phát trong vài frame rồi phải hủy chúng. Nếu gom mọi âm vào **một AudioSource** và gọi `PlayOneShot` liên tục, các clip vẫn có thể **phát chồng**; giới hạn “một AudioSource” không có nghĩa “một âm đang vang”.

Bài này xây dựng **pool AudioSource có số lượng cố định** cho âm thanh ngắn (SFX). Mỗi thành viên pool chỉ phát **một clip** bằng `AudioSource.clip` + `Play()` tại một thời điểm, có giới hạn tổng và giới hạn theo nhóm **UI / Combat / Ambient**, mức ưu tiên khi nguồn phát bận, chống spam cùng clip, giải phóng khi âm kết thúc và xử lý pause/đổi scene. Nhạc nền dài hoặc âm lặp liên tục sẽ được quản lý riêng.

Mục tiêu không phải làm cho mọi âm đều được phát, mà là giữ **âm quan trọng dễ nghe, số nguồn phát có giới hạn và chi phí ổn định** trên thiết bị đích.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **AudioClip**, **AudioSource**, **AudioListener** và **AudioMixerGroup** trong đường phát âm thanh Unity.
2. Giải thích vì sao gọi `PlayOneShot` nhiều lần trên một source vẫn có thể tạo nhiều voice chồng nhau.
3. Thiết kế pool có **một source cho mỗi voice được quản lý** và vòng đời Free → Playing → Free.
4. Phân biệt **giới hạn tổng số voice**, **giới hạn theo loại**, **cooldown** và **priority-based voice stealing**.
5. Cài đặt một `SfxPoolManager` không Instantiate/Destroy nguồn phát mỗi khi có tiếng súng.
6. Giải phóng nguồn phát đúng thời điểm bằng `AudioSource.isPlaying`, tránh trả nguồn về pool nhầm khi đã Pause.
7. Cho phép tiếng click UI tiếp tục phát trong menu pause, đồng thời tạm dừng âm gameplay theo chính sách rõ ràng.
8. Kết nối các event va chạm/combat và UI với pool; gán âm 2D/3D và AudioMixerGroup phù hợp.
9. Đo độ trễ âm, CPU, bộ nhớ AudioClip và số voice thực tế/virtual trên thiết bị đích.

## 2. Các thành phần của đường âm thanh

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **AudioClip** | Dữ liệu âm thanh đã import; có thể được nạp/giải mã theo cấu hình clip. | `SwordHit.wav`, `UiClick.wav`. |
| **AudioSource** | Component phát clip với volume, pitch, spatial blend, distance, mixer output. | Một voice đang phát tiếng va chạm. |
| **AudioListener** | Điểm nghe trong scene, thường nằm trên Main Camera. | Nhận âm 3D dựa theo vị trí người chơi/camera. |
| **AudioMixerGroup** | Nhánh mixer để chỉnh gain, routing, effect và snapshot. | `SFX_UI`, `SFX_Combat`, `SFX_World`. |
| **Pool Manager** | Phân phối source rảnh, đặt giới hạn và thu hồi source. | `SfxPoolManager` sống qua các scene. |

```mermaid
flowchart LR
    A["Gameplay event: Hit / UI Click"] --> B["SfxPoolManager.TryPlay"]
    B --> C{"Còn ngân sách voice?"}
    C -- "Có" --> D["Lấy AudioSource rảnh"]
    C -- "Không" --> E{"Âm mới ưu tiên cao hơn?"}
    E -- "Không" --> F["Từ chối âm mới"]
    E -- "Có" --> G["Dừng voice ưu tiên thấp"]
    G --> D
    D --> H["Gán clip, mixer, vị trí, Play"]
    H --> I["AudioListener / AudioMixer"]
    H --> J["Hết clip hoặc bị thu hồi"]
    J --> K["Stop, bỏ clip, trả nguồn về pool"]
```

**Âm được phát là hành vi trình bày.** Khi đạn trúng mục tiêu, combat system xác nhận sát thương rồi mới yêu cầu SFX; nếu pool từ chối tiếng va chạm do quá tải, **sát thương vẫn phải được áp dụng đúng một lần**.

## 3. Voice khác với GameObject và AudioSource

### 3.1. Vì sao một source không bảo đảm chỉ một voice?

Unity có hai lối phát dễ gặp:

```csharp
// Gán một clip cho source và phát clip đó.
source.clip = hitClip;
source.Play();

// Có thể phát nhiều one-shot cùng source khi gọi nhiều lần.
source.PlayOneShot(hitClip);
source.PlayOneShot(hitClip);
```

`PlayOneShot` hữu ích để phát clip ngắn mà không thay đổi clip chính của source; những lời gọi chồng nhau có thể được trộn và phát cùng lúc. Nhưng vì thế, **đếm số AudioSource không đủ để giới hạn số one-shot đang vang**.

Trong bài này, pool đặt ra hợp đồng chặt hơn:

- Mỗi `AudioSource` thuộc pool **chỉ có một clip active tại một thời điểm**.
- Muốn phát clip mới trên source đó, nguồn phải **rảnh** hoặc clip cũ bị **Stop** theo chính sách ưu tiên.
- Dùng `source.clip = clip; source.Play();`, không gọi `PlayOneShot` trên các source của pool.
- Khi clip kết thúc, bỏ reference `source.clip` rồi đánh dấu voice rảnh.
- Pool **không** cố đếm các AudioSource thuộc hệ khác như nhạc nền, Timeline hay video.

Với hợp đồng này, **số voice SFX mà pool cho phép** không vượt số source đang được quản lý. Đây là **giới hạn ở tầng gameplay**, không phải cam kết Unity chỉ trộn đúng chừng ấy voice toàn ứng dụng.

### 3.2. Unity còn có giới hạn real/virtual voices

Unity Audio Settings có khái niệm **Real Voices** và **Virtual Voices** tùy phiên bản/nền tảng. Một số source có thể tiếp tục tiến triển logic âm thanh nhưng bị ảo hóa hoặc không được trộn thành âm thật do giới hạn của hệ audio.

Do đó cần phân biệt:

1. **Pool capacity:** số AudioSource/voice mà code SFX của bạn quản lý.
2. **SFX đang phát:** số voice pool đang active ở một thời điểm.
3. **Voice thực/ảo của Unity:** do audio system, mức ưu tiên, nguồn phát khác và thiết bị quyết định.
4. **Âm người nghe thực sự nghe thấy:** còn phụ thuộc attenuation, mixer volume, mute, khoảng cách và chất lượng loa.

Hãy đo trong **Audio Profiler** và thử tai trên thiết bị thật. Không coi giá trị pool capacity là số voice phần cứng thực tế.

## 4. Ba loại ngân sách cần phối hợp

### 4.1. Tổng, theo nhóm và khoảng lặp

Giả sử đặt:

| Thông số | Giá trị demo | Mục đích |
| --- | ---: | --- |
| **Global pool capacity** | 12 voice | Không tạo quá 12 AudioSource SFX. |
| **UI cap** | 2 voice | Tránh nhiều tiếng click cùng lúc. |
| **Combat cap** | 8 voice | Giới hạn tiếng súng, kiếm và va chạm. |
| **Ambient cap** | 6 voice | Giới hạn các tiếng môi trường ngắn. |
| **Minimum repeat interval** | 0,04 giây với hit clip | Tránh một clip bị gọi dày liên tiếp từ nhiều callback. |

Tổng các giới hạn theo nhóm \(2+8+6=16\) **lớn hơn ngân sách tổng 12**. Đây là chủ ý: từng nhóm không được chiếm quá ngân sách riêng, **và mọi nhóm phải chia sẻ tối đa 12 voice**. Không cộng cả ba giới hạn rồi cho rằng pool mặc nhiên cấp đủ 16 source.

Trong sản phẩm, ngân sách phải được đo trên từng phân khúc thiết bị. Giá trị 12 chỉ để kiểm chứng quy tắc, không phải ngưỡng chuẩn cho Unity mobile.

### 4.2. Ưu tiên khi hết nguồn phát

Dùng điểm ưu tiên của **gameplay**, trong khoảng 0–100, **số lớn quan trọng hơn**:

| Âm | Loại | Ưu tiên gợi ý |
| --- | --- | ---: |
| Xác nhận UI/âm báo lỗi quan trọng | UI | 90 |
| Trúng đòn của Player | Combat | 75 |
| Va chạm vũ khí thông thường | Combat | 40 |
| Bước chân NPC | Combat | 15 |
| Tiếng lá/cát rơi thoáng qua | Ambient | 10 |

Chính sách ví dụ:

1. Nếu clip đang trong khoảng **cooldown** → từ chối.
2. Nếu nhóm đã đạt cap → chỉ phát nếu có thể **thay một voice cùng nhóm có ưu tiên thấp hơn**.
3. Nếu còn slot trống của pool → sử dụng slot.
4. Nếu pool đã hết slot → chỉ phát nếu có thể **thay một voice thuộc nhóm bất kỳ có ưu tiên thấp hơn**.
5. Khi nhiều ứng viên cùng ưu tiên thấp, chọn **voice phát lâu nhất**.
6. Nếu chỉ có voice ưu tiên bằng hoặc cao hơn → **bỏ âm mới**, không giật âm quan trọng.

Chính sách này giữ voice quan trọng, nhưng có thể **cắt ngang** một âm khi bị thay. Vì vậy, với tiếng nổ dài hoặc lời thoại, nên có nhóm/cơ chế riêng có fade-out hoặc voice reservation; không đưa thoại cốt truyện vào pool SFX tổng quát này.

### 4.3. Ưu tiên của pool khác AudioSource.priority

Trong code mẫu, `priority = 90` nghĩa là **quan trọng cao** theo quy ước game. Nhưng `AudioSource.priority` của Unity dùng **giá trị số thấp quan trọng hơn** (thường 0 là cao nhất, 256 là thấp nhất).

Nếu truyền thẳng 90 vào `AudioSource.priority` mà không biết ý nghĩa, bạn có thể tạo hai chính sách ưu tiên ngược chiều nhau. Script sẽ chuyển đổi điểm ưu tiên gameplay sang `AudioSource.priority` tương ứng để hỗ trợ hệ audio khi cần chọn real/virtual voice.

## 5. Vòng đời pool và quyền sở hữu

```mermaid
stateDiagram-v2
    [*] --> Free: Awake tạo sẵn nguồn
    Free --> Playing: TryPlay thành công
    Playing --> Free: Clip kết thúc
    Playing --> Paused: SetGameplayPaused(true)
    Paused --> Playing: SetGameplayPaused(false)
    Playing --> Free: Voice ưu tiên cao cướp slot
    Playing --> Free: Scene unload / manager stop
    Paused --> Free: Scene unload / manager stop
```

**Ai sở hữu gì?**

- **`SfxPoolManager`** sở hữu GameObject chứa AudioSource, danh sách voice và quy tắc giới hạn.
- **Gameplay emitter** chỉ gửi **yêu cầu phát** (clip, vị trí, nhóm, ưu tiên), **không tự Destroy source**.
- **AudioClip** là asset được chia sẻ; pool giữ reference tới clip **khi voice đang hoạt động**, rồi bỏ reference khi kết thúc.
- **AudioMixer** cấu hình routing/volume; nó không tự điều phối số lượng voice gameplay.
- **Nhạc nền/ambience loop dài** có owner riêng để không bị một tiếng UI click cướp chỗ hoặc ngắt giữa bài.

Điểm quan trọng là chỉ một service được quyền `Play`/`Stop` những AudioSource nằm trong pool. Không trao reference của source đó cho script khác để họ tự `PlayOneShot` hoặc đổi clip bất ngờ.

## 6. Chuẩn bị AudioClip, mixer và scene

### 6.1. Tổ chức dự án

Một bố cục tham khảo:

```text
Assets/
├── Audio/
│   ├── Clips/
│   │   ├── UI_Click.wav
│   │   ├── Combat_Hit.wav
│   │   └── World_Drip.wav
│   └── Mixer/
│       └── GameAudio.mixer
├── Scripts/
│   ├── SfxPoolManager.cs
│   ├── HitSfxEmitter.cs
│   └── UiClickSfx.cs
└── Scenes/
    ├── AudioPoolLab.unity
    └── AudioPoolNext.unity
```

Tên file chỉ minh họa; không bắt buộc một cấu trúc folder đặc biệt để AudioSource hoạt động.

### 6.2. Audio Mixer nên được đặt theo mục đích

Tạo một **Audio Mixer** từ Project window và ba AudioMixerGroup:

- `SFX_UI`: tiếng click, thông báo menu, thường là âm 2D.
- `SFX_Combat`: vũ khí, hit, bước chân, thường là âm 3D.
- `SFX_Ambient`: tiếng nhỏ môi trường ngắn; **không** dùng nhóm này thay cho hệ nhạc nền.

Có thể thêm group `Music` riêng, nhưng không đặt track nhạc dài vào pool SFX của bài.

Để âm lượng người chơi kiểm soát được, thông thường điều khiển **Audio Mixer group exposed parameter/snapshot** và lưu giá trị thiết lập riêng. Không sửa volume trực tiếp trên mọi source chỉ vì người chơi kéo thanh SFX: sẽ khó quản lý voice đang phát và voice mới.

### 6.3. Import AudioClip theo thời lượng

| Loại clip | Hướng import thường cân nhắc | Vì sao |
| --- | --- | --- |
| Click/hit rất ngắn, gọi liên tục | **Decompress On Load** nếu ngân sách RAM cho phép | Giảm chi phí decode khi cần phát ngay. |
| Clip trung bình, ít phát | **Compressed In Memory** khi phù hợp | Tiết kiệm RAM so với PCM, đổi lại decode lúc phát. |
| Nhạc dài/voice-over dài | **Streaming** với owner riêng | Không phải kiểu clip tốt để đưa vào pool one-shot cố định. |

Phụ thuộc format/quality, **Preload Audio Data**, **Load In Background**, sample rate, channel count và platform override. Một clip stereo ngắn đôi khi không cần âm 3D stereo; cân nhắc mono cho SFX định vị không gian khi phù hợp.

**Không có preset import tốt cho mọi game.** Thử latency và Memory Profiler trên thiết bị đích. Pool AudioSource **không tự giải quyết** bộ nhớ AudioClip quá lớn.

## 7. Cài đặt SfxPoolManager.cs

### 7.1. Mô hình và ràng buộc

Ví dụ chạy trong scene 3D, dùng `AudioSource.Play()` thay vì `PlayOneShot()` để một source biểu diễn **một voice SFX**.

Một số quyết định có chủ đích:

- **12 AudioSource** được tạo trong `Awake`, không tăng thêm giữa trận chiến.
- Mỗi voice có `InUse`, `Kind`, `Priority` và số thứ tự phát để chọn âm cũ nhất.
- Mỗi clip có cooldown toàn cục trong demo, dùng `Time.unscaledTime` để không phụ thuộc timeScale.
- Source phát **không loop**. Nhạc và âm lặp cần service khác.
- `Update` thu hồi voice khi `!AudioSource.isPlaying`, **trừ voice gameplay đã tạm Pause bằng chính manager**.
- Khi đổi scene, manager vẫn tồn tại nhưng dừng các SFX cũ, bỏ reference clip và reset bảng cooldown. Đây là **chính sách chuyển cảnh của demo**.

### 7.2. Script hoàn chỉnh

Tạo file **`Assets/Scripts/SfxPoolManager.cs`**:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Audio;
using UnityEngine.SceneManagement;

public enum SfxKind
{
    UI,
    Combat,
    Ambient
}

public sealed class SfxPoolManager : MonoBehaviour
{
    public static SfxPoolManager Instance { get; private set; }

    [Header("Fixed voice budget")]
    [SerializeField, Min(1)] private int maxTotalVoices = 12;
    [SerializeField, Min(1)] private int maxUiVoices = 2;
    [SerializeField, Min(1)] private int maxCombatVoices = 8;
    [SerializeField, Min(1)] private int maxAmbientVoices = 6;

    [Header("Audio mixer routing")]
    [SerializeField] private AudioMixerGroup uiGroup;
    [SerializeField] private AudioMixerGroup combatGroup;
    [SerializeField] private AudioMixerGroup ambientGroup;

    private sealed class Voice
    {
        public AudioSource Source;
        public bool InUse;
        public SfxKind Kind;
        public int Priority;
        public long StartOrder;
    }

    private readonly List<Voice> voices = new List<Voice>();

    // Dùng instance ID của AudioClip: cooldown toàn cục theo clip.
    private readonly Dictionary<int, float> lastPlayTime =
        new Dictionary<int, float>();

    private long nextStartOrder;
    private bool gameplayPaused;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);

        int count = Mathf.Max(1, maxTotalVoices);

        for (int i = 0; i < count; i++)
        {
            GameObject go = new GameObject(
                "SfxVoice_" + i
            );

            go.transform.SetParent(transform, false);

            AudioSource source = go.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.loop = false;
            source.spatialBlend = 1f;
            source.dopplerLevel = 0f;

            voices.Add(new Voice { Source = source });
        }
    }

    private void OnEnable()
    {
        if (Instance == this)
            SceneManager.sceneLoaded += OnSceneLoaded;
    }

    private void OnDisable()
    {
        if (Instance != this)
            return;

        SceneManager.sceneLoaded -= OnSceneLoaded;
        StopAllVoices();
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    private void Update()
    {
        ReleaseCompletedVoices();
    }

    public bool TryPlay(
        AudioClip clip,
        Vector3 position,
        SfxKind kind,
        int priority = 40,
        float volume = 1f,
        float pitch = 1f,
        float minRepeatInterval = 0.04f)
    {
        if (clip == null)
            return false;

        // Vẫn cho âm menu trong lúc gameplay tạm dừng.
        if (gameplayPaused && kind != SfxKind.UI)
            return false;

        priority = Mathf.Clamp(priority, 0, 100);
        float now = Time.unscaledTime;
        int clipId = clip.GetInstanceID();

        // Dọn các clip vừa kết thúc trước khi xét ngân sách.
        ReleaseCompletedVoices();

        float minInterval = Mathf.Max(0f, minRepeatInterval);
        if (minInterval > 0f &&
            lastPlayTime.TryGetValue(clipId, out float last) &&
            now - last < minInterval)
        {
            return false;
        }

        // Nếu nhóm đầy, chỉ được thay voice cùng nhóm
        // có ưu tiên THẤP HƠN yêu cầu mới.
        if (CountActive(kind) >= GetKindCap(kind))
        {
            Voice candidate = FindStealableVoice(priority, kind);

            if (candidate == null)
                return false;

            ReleaseVoice(candidate);
        }

        Voice free = FindFreeVoice();

        // Nếu toàn pool đầy, thử thay một âm ít quan trọng.
        if (free == null)
        {
            Voice candidate = FindStealableVoice(
                priority,
                null
            );

            if (candidate == null)
                return false;

            ReleaseVoice(candidate);
            free = candidate;
        }

        if (free == null)
            return false;

        ConfigureAndPlay(
            free, clip, position, kind,
            priority, volume, pitch
        );

        // Chỉ cập nhật cooldown khi yêu cầu đã được nhận.
        lastPlayTime[clipId] = now;
        return true;
    }

    private void ConfigureAndPlay(
        Voice voice,
        AudioClip clip,
        Vector3 position,
        SfxKind kind,
        int priority,
        float volume,
        float pitch)
    {
        AudioSource source = voice.Source;

        source.transform.position = position;
        source.clip = clip;
        source.loop = false;
        source.playOnAwake = false;
        source.volume = Mathf.Clamp01(volume);
        source.pitch = Mathf.Clamp(pitch, 0.5f, 2f);

        source.spatialBlend = kind == SfxKind.UI ? 0f : 1f;
        source.minDistance = 1.5f;
        source.maxDistance = 25f;
        source.rolloffMode = AudioRolloffMode.Logarithmic;
        source.dopplerLevel = 0f;

        // UI có thể được cho phép khi AudioListener.pause
        // được hệ thống khác quản lý. Bài dùng pause theo source.
        source.ignoreListenerPause = kind == SfxKind.UI;

        source.outputAudioMixerGroup = GetMixerGroup(kind);

        // Priority của Unity: số thấp hơn quan trọng hơn.
        source.priority = Mathf.Clamp(
            255 - Mathf.RoundToInt(priority * 2.55f),
            0, 255
        );

        voice.Kind = kind;
        voice.Priority = priority;
        voice.StartOrder = ++nextStartOrder;
        voice.InUse = true;

        // Một clip trên một source; không dùng PlayOneShot.
        source.Play();
    }

    private AudioMixerGroup GetMixerGroup(SfxKind kind)
    {
        switch (kind)
        {
            case SfxKind.UI:
                return uiGroup;
            case SfxKind.Combat:
                return combatGroup;
            default:
                return ambientGroup;
        }
    }

    private int GetKindCap(SfxKind kind)
    {
        int configured;

        switch (kind)
        {
            case SfxKind.UI:
                configured = maxUiVoices;
                break;
            case SfxKind.Combat:
                configured = maxCombatVoices;
                break;
            default:
                configured = maxAmbientVoices;
                break;
        }

        return Mathf.Clamp(configured, 1, voices.Count);
    }

    private int CountActive(SfxKind kind)
    {
        int count = 0;

        foreach (Voice voice in voices)
        {
            if (voice.InUse && voice.Kind == kind)
                count++;
        }

        return count;
    }

    private Voice FindFreeVoice()
    {
        foreach (Voice voice in voices)
        {
            if (!voice.InUse)
                return voice;
        }

        return null;
    }

    private Voice FindStealableVoice(
        int incomingPriority,
        SfxKind? onlyKind)
    {
        Voice oldestLowPriority = null;

        foreach (Voice voice in voices)
        {
            if (!voice.InUse)
                continue;

            if (onlyKind.HasValue && voice.Kind != onlyKind.Value)
                continue;

            // Voice bằng hoặc cao ưu tiên hơn không bị cướp.
            if (voice.Priority >= incomingPriority)
                continue;

            if (oldestLowPriority == null ||
                voice.Priority < oldestLowPriority.Priority ||
                (voice.Priority == oldestLowPriority.Priority &&
                 voice.StartOrder < oldestLowPriority.StartOrder))
            {
                oldestLowPriority = voice;
            }
        }

        return oldestLowPriority;
    }

    private void ReleaseCompletedVoices()
    {
        foreach (Voice voice in voices)
        {
            if (!voice.InUse)
                continue;

            // AudioSource.isPlaying có thể false khi Pause().
            // Không thu hồi nhầm voice gameplay đang tạm dừng.
            if (gameplayPaused && voice.Kind != SfxKind.UI)
                continue;

            if (!voice.Source.isPlaying)
                ReleaseVoice(voice);
        }
    }

    private static void ReleaseVoice(Voice voice)
    {
        if (voice == null || !voice.InUse)
            return;

        voice.Source.Stop();
        voice.Source.clip = null;

        voice.InUse = false;
        voice.Priority = 0;
        voice.StartOrder = 0;
    }

    public void SetGameplayPaused(bool paused)
    {
        if (gameplayPaused == paused)
            return;

        gameplayPaused = paused;

        foreach (Voice voice in voices)
        {
            if (!voice.InUse || voice.Kind == SfxKind.UI)
                continue;

            if (paused)
                voice.Source.Pause();
            else
                voice.Source.UnPause();
        }
    }

    public void StopAllVoices()
    {
        foreach (Voice voice in voices)
            ReleaseVoice(voice);

        gameplayPaused = false;
    }

    public int GetActiveCount()
    {
        int count = 0;

        foreach (Voice voice in voices)
        {
            if (voice.InUse)
                count++;
        }

        return count;
    }

    // Có thể nối vào Button debug; tránh log mỗi frame.
    public void LogActiveVoices()
    {
        Debug.Log(
            "Active SFX voices: " + GetActiveCount()
            + " / " + voices.Count,
            this
        );
    }

    private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        // Chính sách demo: ngắt SFX của level cũ.
        StopAllVoices();
        lastPlayTime.Clear();
    }
}
```

### 7.3. Đọc code theo từng hợp đồng

**Một source = một clip đang phát:** `ConfigureAndPlay` gán `source.clip` rồi gọi `source.Play()`. Không có `PlayOneShot` trong pool; do đó một source không mang nhiều one-shot ẩn mà code không đếm được.

**Không cấp phát source sau Awake:** mọi AudioSource của pool được tạo một lần trong vòng lặp `Awake`. Mỗi request chỉ lặp qua danh sách có kích thước tối đa 12 (ở cấu hình demo). Không `Instantiate` hoặc `Destroy` GameObject khi bắn tiếng súng.

**Cooldown là chính sách ngoài ngân sách:** trước khi xét một clip có thể phát, code kiểm tra lần phát gần nhất qua `Time.unscaledTime`; nếu quá sớm, từ chối. Chỉ yêu cầu thành công mới ghi `lastPlayTime`. Demo áp dụng cooldown **toàn cục theo AudioClip**, vì thế cùng clip phát từ hai kẻ địch trong 0,04 giây có thể bị giảm còn một tiếng.

**Trả nguồn về pool:** `ReleaseCompletedVoices` gọi `ReleaseVoice` khi `isPlaying` false. `ReleaseVoice` dừng source, bỏ `clip` reference và đánh dấu voice rảnh, không Destroy source.

**Cướp voice:** nếu cap nhóm đã đầy, chỉ cướp âm cùng nhóm **ưu tiên thấp hơn**. Nếu cap nhóm còn chỗ nhưng pool tổng đã đầy, có thể cướp voice ít quan trọng hơn từ nhóm khác. SFX mới bị từ chối nếu không có ứng viên; đây là hành vi **bình thường** khi giới hạn được áp dụng.

**Scene change:** manager dùng `DontDestroyOnLoad` để không tạo lại pool; `OnSceneLoaded` dừng toàn bộ SFX để không mang tiếng trận cũ qua level mới. Trong ứng dụng muốn tiếng chuyển cảnh tiếp tục vang, đổi chính sách này và xác định owner của tiếng ấy rõ ràng.

### 7.4. Vì sao không dùng clip.length để tự do voice?

Một cách thường gặp là:

```csharp
// Dễ sai nếu pitch, pause hoặc scheduling thay đổi.
float releaseAt = Time.time + clip.length;
```

`clip.length` không đủ làm đồng hồ vòng đời chính xác khi:

- `AudioSource.pitch` khác 1;
- gameplay pause nhưng `Time.time` không chạy;
- source bị Stop hoặc bị voice stealing trước khi clip hết;
- audio scheduling/virtualization hoặc nền tảng có đặc thù phát;
- clip dài/streaming dùng cơ chế khác.

Bài dùng `AudioSource.isPlaying` **khi không pause** và một cờ pause riêng. Với hệ âm đồng bộ âm nhạc, cần `AudioSettings.dspTime`, `PlayScheduled` và kiến trúc khác; không biến pool SFX ngắn này thành music sequencer.

## 8. Gắn vào scene và gọi từ gameplay

### 8.1. Tạo manager

1. Tạo GameObject `SfxPoolManager` trong scene `AudioPoolLab`, gắn script `SfxPoolManager.cs`.
2. Để **Global Capacity = 12**, UI Cap = 2, Combat Cap = 8, Ambient Cap = 6.
3. Gán ba AudioMixerGroup nếu đã tạo; để null nghĩa là source sẽ phát qua routing mặc định phù hợp, không tự tạo group.
4. Giữ một **AudioListener** hợp lệ, thường trên Main Camera. Tránh hai Camera cùng có AudioListener hoạt động.
5. Tạo một Ground và vài Cube để thử nguồn âm 3D ở các vị trí khác nhau.
6. Đặt Camera/AudioListener tại vị trí có thể nghe hit, ví dụ `(0,2,-8)`; âm 3D ở `(0,0,0)`.
7. Bấm Play, kiểm tra Hierarchy thấy đúng **12 child SfxVoice** dưới manager, không phát sinh thêm khi bấm nút.

Nếu scene khác cũng chứa prefab manager, `Awake` chỉ giữ instance đầu tiên và hủy bản trùng. Đừng để một script khác tạo manager mới mỗi khi bắn.

### 8.2. HitSfxEmitter.cs: phát âm khi gameplay xác nhận hit

Tạo file **`Assets/Scripts/HitSfxEmitter.cs`**:

```csharp
using UnityEngine;

public sealed class HitSfxEmitter : MonoBehaviour
{
    [SerializeField] private AudioClip hitClip;
    [SerializeField, Range(0, 100)]
    private int priority = 40;

    // Gọi từ combat logic sau khi xác nhận trúng đòn.
    public void PlayHit(Vector3 worldHitPoint)
    {
        if (SfxPoolManager.Instance == null || hitClip == null)
            return;

        bool accepted = SfxPoolManager.Instance.TryPlay(
            hitClip,
            worldHitPoint,
            SfxKind.Combat,
            priority: priority,
            volume: 0.9f,
            pitch: Random.Range(0.95f, 1.05f),
            minRepeatInterval: 0.04f
        );

        // accepted == false chỉ nghĩa là không phát âm.
        // Combat đã xác nhận hit, không được hoàn tác sát thương.
        if (!accepted)
        {
            // Không log mỗi hit trong bản phát hành.
        }
    }

    [ContextMenu("Debug / Burst 20 hits")]
    private void DebugBurst()
    {
        if (SfxPoolManager.Instance == null || hitClip == null)
            return;

        for (int i = 0; i < 20; i++)
        {
            // Tắt cooldown để cô lập phép thử voice budget.
            SfxPoolManager.Instance.TryPlay(
                hitClip,
                transform.position,
                SfxKind.Combat,
                priority: priority,
                minRepeatInterval: 0f
            );
        }

        SfxPoolManager.Instance.LogActiveVoices();
    }
}
```

Dùng `PlayHit(hitPoint)` từ hệ đòn đánh/va chạm đang có. Với test, chạy **Context Menu → Debug / Burst 20 hits** (tên menu có thể hiện ở Inspector theo bản Unity) để gửi 20 yêu cầu gần như cùng lúc.

**Dự đoán:** nếu không có voice Combat đang phát từ trước và priority đều bằng 40, chỉ tối đa **8 yêu cầu** được nhận vì Combat cap = 8, dù Global Capacity = 12. Mỗi yêu cầu từ thứ 9 trở đi không cướp voice ưu tiên bằng nhau. Không có 20 GameObject mới trong Hierarchy.

### 8.3. UiClickSfx.cs: phát âm 2D khi bấm nút

Tạo file **`Assets/Scripts/UiClickSfx.cs`**:

```csharp
using UnityEngine;

public sealed class UiClickSfx : MonoBehaviour
{
    [SerializeField] private AudioClip clickClip;

    // Nối tới Button.onClick (uGUI) hoặc gọi từ UI Toolkit.
    public void PlayClick()
    {
        if (SfxPoolManager.Instance == null || clickClip == null)
            return;

        SfxPoolManager.Instance.TryPlay(
            clickClip,
            Vector3.zero, // UI có spatialBlend = 0.
            SfxKind.UI,
            priority: 90,
            volume: 0.8f,
            pitch: 1f,
            minRepeatInterval: 0.03f
        );
    }
}
```

UI Sound dùng `spatialBlend = 0`, nên không phụ thuộc vị trí của AudioListener. Trong một game có thể pause gameplay, **tiếng click menu vẫn cần phát**; manager vì vậy chỉ Pause các voice không phải UI.

Nếu UI Toolkit đăng ký `Button.clicked`, hãy nhớ **gỡ callback khi màn hình tắt/đổi scene**; nếu cùng một nút có hai listener, nó có thể gửi **hai yêu cầu TryPlay**. Cooldown có thể làm chỉ một tiếng được chấp nhận, nhưng **không sửa được lỗi callback trùng**; phải sửa vòng đời đăng ký ở lớp UI.

## 9. Pause, timeScale và vòng đời âm thanh

### 9.1. Time.timeScale = 0 không tự tắt audio

`Time.timeScale` ảnh hưởng đồng hồ gameplay và physics. Âm thanh Unity dùng hệ DSP/audio riêng; **không được giả định** mọi AudioSource tự Pause khi bạn đặt timeScale bằng 0.

Một game single-player có thể phối hợp:

```csharp
// Trong logic điều khiển pause của game, không gọi mỗi frame:
Time.timeScale = 0f;
SfxPoolManager.Instance.SetGameplayPaused(true);

// Khi người chơi Resume:
Time.timeScale = 1f;
SfxPoolManager.Instance.SetGameplayPaused(false);
```

Đây là **snippet minh họa**; không đặt các câu lệnh trên vào mọi script UI. Nếu game có slow-motion trước pause, hãy giữ và phục hồi timeScale đúng chính sách của session manager thay vì luôn ép 1.

`SetGameplayPaused(true)` gọi `AudioSource.Pause()` cho voice Combat/Ambient đang phát và từ chối yêu cầu phát mới thuộc hai nhóm đó. Voice UI tiếp tục nhận click. `SetGameplayPaused(false)` gọi `UnPause()` cho voice gameplay đang được giữ.

### 9.2. Bẫy isPlaying khi đã Pause

`AudioSource.isPlaying` có thể trả về **false sau khi gọi Pause()**. Nếu code thu hồi mọi source có `!isPlaying` khi gameplay đang pause, một voice chưa phát xong sẽ bị:

1. Dừng và giải phóng sai;
2. Cấp lại cho tiếng khác;
3. Mất khả năng tiếp tục đúng vị trí khi Resume.

Vì thế `ReleaseCompletedVoices` trong script **bỏ qua voice gameplay đang paused**. Khi resume, chúng tiếp tục và sẽ được thu hồi khi thực sự kết thúc.

Nếu dự án còn sử dụng `AudioListener.pause` hoặc `AudioMixerSnapshot` để mute/duck, phải có **một chính sách chủ sở hữu pause thống nhất**. Không bật/tắt cả source-level pause, listener-level pause và mute mixer từ nhiều script độc lập. Với `AudioListener.pause`, AudioSource UI có thể cần `ignoreListenerPause` như cấu hình trong bài; nhưng hiệu ứng của từng source, scheduling và điều kiện `isPlaying` vẫn phải được test cụ thể.

### 9.3. Đổi scene và âm chưa phát xong

Trong code mẫu, `SfxPoolManager` tồn tại qua scene, nhưng `OnSceneLoaded` gọi `StopAllVoices()`. Cách này phù hợp khi không muốn tiếng trận đấu cũ còn vang tại menu/level mới.

Nếu game yêu cầu **âm transition kéo dài qua scene**, đừng bỏ `OnSceneLoaded` một cách tùy tiện. Hãy xác định tiếng đó thuộc service nào, có được giữ lại hay không, cách hoàn tất/fade-out ra sao, và những reference scene cũ có còn hợp lệ không.

**Một lưu ý về thứ tự:** callback `sceneLoaded` xảy ra quanh quá trình khởi tạo scene mới. Nếu một component scene mới phát SFX quá sớm (ví dụ trong `Awake`) trước khi manager xử lý sự kiện sceneLoaded, âm ấy có thể bị dừng theo chính sách trên. Với demo, phát lời chào/menu SFX từ `Start` hoặc sau bước scene initialization có chủ đích.

## 10. Lựa chọn chính sách nâng cao

### 10.1. Cooldown toàn cục theo clip hay theo emitter?

Demo dùng key `clip.GetInstanceID()`. Nếu 20 NPC dùng cùng `Combat_Hit.wav` trong một frame, cooldown 0,04 giây khiến phần lớn yêu cầu bị từ chối — có thể chấp nhận để tránh âm bị chồng dày, nhưng không phải lúc nào cũng đúng.

Các lựa chọn:

| Kiểu chống spam | Khóa đề xuất | Khi nào phù hợp |
| --- | --- | --- |
| **Theo clip toàn cục** | AudioClip ID | Click UI và hit sound trùng quá dày. |
| **Theo emitter** | Enemy/weapon ID + loại event | Hai vũ khí ở hai nơi vẫn có thể phát độc lập. |
| **Theo ô không gian** | Loại âm + vị trí đã lượng tử hóa | Nhiều va chạm xảy ra sát nhau có thể gộp âm. |
| **Theo frame/gameplay tick** | Event type + tick | Tránh nhiều callback cùng báo một hit trong một tick. |
| **Theo nhóm âm** | Nhóm vo/character/event | Cân bằng âm UI, footstep, va chạm. |

Chọn **một chính sách có ý nghĩa gameplay**. Một pool cố định không đồng nghĩa mọi clip phải có cooldown giống nhau. Với âm quan trọng như “đạn cuối” hoặc xác nhận mua vật phẩm, có thể đặt cooldown thấp/hay tắt cooldown nhưng vẫn giới hạn voice và priority.

### 10.2. Steal ngay hay fade-out?

Demo dùng `Stop()` tức thì để thu hồi source. Nếu cắt giữa tiếng nổ, có thể gây **click/pop** âm thanh hoặc cảm giác không tự nhiên.

Trong game thật, bạn có thể:

- **Không cướp** các âm cốt truyện/voice-over;
- Dùng **fade-out ngắn** rồi mới tái sử dụng source, nhưng cần thêm trạng thái FadingOut và tính nó vào ngân sách;
- Dùng riêng **reserved pool** cho UI/critical events;
- Giới hạn lượng tiếng súng bằng âm pha trộn/âm nhóm thay vì 20 tiếng riêng lẻ;
- Ưu tiên theo **khoảng cách đến AudioListener**, mức độ quan trọng gameplay và trạng thái nghe được.

**Không cướp source rồi chỉ hạ volume từ từ trên chính source ấy** nếu source phải phát clip mới ngay; như vậy hai nhiệm vụ tranh nhau cùng một voice. Fade-out muốn đúng phải giữ nguồn cũ cho đến khi nó dừng, hoặc dùng kỹ thuật trộn chuyên biệt.

### 10.3. Distance và priority

Một tiếng va chạm cách camera 100 mét có thể không cần chiếm chỗ của tiếng sát thương ngay cạnh Player. Với hệ âm 3D:

- Dùng `spatialBlend`, `minDistance`, `maxDistance` và rolloff phù hợp;
- Có thể **lọc sự kiện quá xa trước khi gọi TryPlay**;
- Có thể hạ **priority gameplay** theo khoảng cách/quan trọng, nhưng không làm thay đổi luật gameplay;
- Đừng tin rằng âm bị attenuation xuống gần 0 sẽ tự giải phóng voice của pool — AudioSource vẫn có thể được đánh dấu đang phát.

**UI** luôn là âm 2D trong demo; **Combat** và **Ambient one-shot** là 3D. Với game 2D, bạn vẫn có thể dùng âm 3D định vị theo Camera/AudioListener nếu thiết kế yêu cầu, hoặc chọn 2D/stereo panning theo pipeline âm thanh riêng.

## 11. AudioMixer, nhạc nền và tránh mất cân bằng âm lượng

### 11.1. AudioMixerGroup không phải pool

AudioMixer điều khiển đường mix và volume, có thể áp compression/limiter/ducking theo thiết kế. Nhưng Mixer **không đảm bảo** rằng một loại âm không được yêu cầu phát 100 lần.

Pool xử lý **số nguồn/voice gameplay**; Mixer xử lý **cách những voice được trộn và nghe**. Hai hệ hỗ trợ nhau nhưng không thay thế nhau.

Ví dụ một số nguyên tắc:

- Nhạc nền dùng AudioSource riêng có `loop = true`, không chịu Combat cap.
- Âm UI được routing tới UI group, tránh bị mute khi pause gameplay theo chính sách.
- Âm súng/hit đi qua Combat group, có thể giảm tổng gain để không lấn tiếng thoại.
- Ambience loop dài dùng manager riêng, còn tiếng lá rơi/giọt nước ngắn có thể dùng SFX pool.
- Không dùng AudioSource 3D cho nhạc nền nếu người chơi phải nghe với âm lượng ổn định ở mọi nơi.

### 11.2. Headroom và cộng nhiều âm

Khi nhiều clip giống nhau phát chồng, tổng tín hiệu có thể quá lớn dù từng `AudioSource.volume = 0.8`. Giới hạn voice giúp giảm mật độ, nhưng vẫn cần trộn âm:

- Điều chỉnh gain của clip và mixer;
- Dùng compression/limiter đúng art direction khi cần;
- Kiểm tra tiếng ở tình huống xấu nhiều hit cùng lúc;
- Đừng đẩy mọi clip lên full volume và coi voice cap là giải pháp tránh clipping duy nhất.

Nếu chỉnh volume trên slider UI, lưu giá trị thiết lập riêng và áp tới Mixer; đừng sửa từng pooled AudioSource trong một vòng lặp mỗi frame.

## 12. Kiểm thử giới hạn số âm đồng thời

### 12.1. Ma trận kiểm thử

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Tạo pool** | Nhấn Play, xem Hierarchy. | Có đúng 12 AudioSource child, không có âm đang phát lúc khởi tạo. |
| **T2 — Một hit** | Gọi `PlayHit` một lần. | Một voice Combat active, hết clip trở về Free. |
| **T3 — Burst 20** | Chạy `Debug / Burst 20 hits` với cooldown = 0. | Combat nhận tối đa 8 voice ưu tiên bằng nhau; không sinh 20 source. |
| **T4 — Cooldown** | Gọi cùng clip liên tiếp dưới 0,04 s. | Yêu cầu sau bị từ chối theo cooldown; không nhầm với thiếu voice. |
| **T5 — Steal cùng nhóm** | Đầy 8 Combat priority 10, yêu cầu Combat priority 75. | Một voice Combat ưu tiên thấp bị Stop; âm quan trọng được nhận. |
| **T6 — Không steal đồng hạng** | Đầy Combat priority 40, yêu cầu Combat priority 40. | Yêu cầu mới bị từ chối; không cắt âm cùng hạng. |
| **T7 — Tổng pool** | Cho UI/Combat/Ambient cùng hoạt động vượt tổng 12. | Active toàn pool không vượt 12, dù tổng cap nhóm là 16. |
| **T8 — UI khi pause** | Pause gameplay, bấm UI Click. | Combat/Ambient tạm dừng, UI click vẫn phát. |
| **T9 — Resume** | Resume gameplay khi Combat clip chưa hết. | Voice Combat tiếp tục, không bị thu hồi sớm trong lúc pause. |
| **T10 — Chuyển scene** | Chuyển tới `AudioPoolNext` khi đang có SFX. | Manager vẫn có 12 source, SFX cũ bị Stop theo chính sách demo. |
| **T11 — 3D distance** | Phát hit ở gần rồi xa Listener. | Âm gần/xa khác nhau theo spatial rolloff; UI không bị ảnh hưởng bởi khoảng cách. |
| **T12 — AudioMixer** | Giảm volume của Combat group. | Combat giảm âm, UI vẫn theo group riêng. |
| **T13 — Stress** | Phát nhiều đợt trong 1–2 phút. | Số GameObject/AudioSource không tăng dần; không tích lũy clip reference đã xong. |
| **T14 — Player build** | Thử trên PC/mobile thật. | Giới hạn, latency và nghe thực tế phù hợp yêu cầu sản phẩm. |

**Khi test T5:** có thể gắn hai emitter với priority khác nhau hoặc tạo nút debug gọi `TryPlay` trực tiếp; hãy đảm bảo cooldown của clip thử bằng 0 hoặc sử dụng clip khác, nếu không bài test sẽ bị chặn bởi **cooldown** trước khi đi tới nhánh steal.

### 12.2. Ghi nhận hai loại từ chối

`TryPlay` trả `false` cho nhiều lý do: clip null, gameplay paused, cooldown, nhóm đầy hoặc pool đầy không có ứng viên. Khi phát triển, có thể tách thành mã kết quả:

```csharp
public enum SfxPlayResult
{
    Played,
    NoClip,
    GameplayPaused,
    Cooldown,
    GroupLimit,
    GlobalLimit
}
```

Đây là **hướng mở rộng**, chưa được tích hợp vào script `SfxPoolManager`. Trong bản game phát hành, tránh `Debug.Log` mỗi lần một tiếng súng bị từ chối vì có thể tạo nhiều log và GC allocations hơn chính phần SFX.

Thay vào đó, bạn có thể đếm số request/accepted/rejected theo nhóm trong một cửa sổ thời gian rồi hiển thị ở debug HUD hoặc Profiler marker.

### 12.3. Hệ số quan sát đúng

| Chỉ số | Cách quan sát | Vì sao cần |
| --- | --- | --- |
| **Active pooled voices** | `LogActiveVoices()` hoặc HUD debug | Kiểm tra hợp đồng số voice do game quản lý. |
| **Unity real/virtual voices** | Audio Profiler/Audio Settings | Pool không kiểm soát tất cả voice ngoài nó. |
| **CPU frame time, GC allocations** | Profiler trong burst/stress | Đảm bảo không Instantiate/Destroy hay log dày. |
| **AudioClip memory** | Memory Profiler/import settings | Pool source cố định không giảm kích thước clip nguồn. |
| **Latency phát âm** | Nghe/đo khi có hit và UI click | Clip streaming/decode/buffer có thể làm âm phản hồi chậm. |
| **Mức âm và clipping** | Mixer meters/thiết bị nghe | Quá nhiều âm vẫn có thể lấn nhau dù được giới hạn. |

Đo theo từng platform target, ghi sample rate/audio import format/DSP buffer khi so sánh. Editor có profiler overhead và đường âm có thể khác bản build.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Giới hạn 12 AudioSource nhưng vẫn nghe 30 tiếng | Gọi `PlayOneShot` nhiều lần trên cùng source. | Mỗi source chỉ phát một `clip + Play` hoặc tự quản lý voice one-shot đúng nghĩa. |
| Số AudioSource tăng theo số lần đánh | Instantiate AudioSource prefab trong mỗi event, không tái sử dụng. | Tạo pool cố định trong Awake, không spawn theo hit. |
| Âm Combat bị mất dù còn nhiều source trống | **Combat cap** đã đạt 8 hoặc clip đang cooldown. | Phân biệt group cap với global cap; kiểm tra priority/cooldown. |
| UI click bị trễ hoặc không nghe lúc pause | Hệ thống audio pause cả UI hoặc mixer UI bị mute. | Đặt policy UI riêng, không Pause UI source; kiểm tra AudioListener/mixer. |
| Tiếng đang pause bị mất khi Resume | Code trả voice về pool vì `isPlaying == false` trong lúc Pause. | Không release paused voices; dùng cờ pause theo owner. |
| Âm bị cắt giữa chừng | Voice có priority thấp bị steal hoặc sceneLoaded StopAll. | Điều chỉnh steal policy/fade và scene transition policy. |
| Có hai manager và tiếng khó dự đoán | Nhiều prefab manager persistent hoặc thiếu singleton guard. | Chỉ một Instance; hủy duplicate trong Awake. |
| Vị trí âm không đúng | Source chưa được đặt về worldHitPoint khi tái sử dụng. | Set position trước Play; kiểm tra spatialBlend và Listener. |
| Âm 3D rất nhỏ khi Player xa | Rolloff/maxDistance và vị trí camera/listener. | Xác nhận attenuation, khoảng cách và clip volume. |
| Âm nhạc bị ngắt bởi click | Dùng chung pool SFX cho nhạc loop hoặc voice stealing không phân nhóm. | MusicSource riêng, không chịu cap/steal của SFX. |
| FPS/GC spike khi spam âm | Instantiate/Destroy, logging dày, audio decode, số component quá nhiều. | Pool cố định, log tổng hợp, import clip phù hợp và profile. |
| Pool không thu hồi một voice | Clip loop hoặc manager bị pause mãi, voice bị quản lý ngoài API. | Đảm bảo source.loop=false, chính sách Resume, chỉ owner quản source. |
| Âm bị cắt và có tiếng lách cách | Stop một voice đang phát khi steal. | Thử fade hoặc từ chối âm mới, bảo vệ tiếng quan trọng. |
| Audio Profiler có hơn 12 voices | Nhạc, UI khác, Timeline, Video, nguồn ngoài pool hoặc virtual voices. | Xác định toàn bộ audio owner; cap của demo chỉ dành cho SFX pool. |
| SFX không phát trong player build | AudioClip chưa được gán, routing/mixer sai, AudioListener thiếu hoặc volume zero. | Kiểm tra Inspector, build log, audio import/platform override. |

**Thứ tự debug nhanh:** kiểm tra clip → source → AudioListener → mixer → `TryPlay` có nhận hay từ chối → group cap → global cap → pause/scene lifecycle → Audio Profiler.

## 14. Bài tập tự luyện

### Bài 1 — Tính giới hạn

Pool có 12 source, cap UI = 2, Combat = 8, Ambient = 6. Ở thời điểm ban đầu có 2 UI, 7 Combat và 2 Ambient voice active (tổng 11). Một Combat priority 40 mới xuất hiện, không có cooldown và mọi voice Combat hiện hành đều priority 40.

**Hỏi:** yêu cầu có được nhận không? Nếu tiếp tục gửi một Ambient priority 10 mới, chuyện gì xảy ra? Giải thích theo cả hai giới hạn.

### Bài 2 — PlayOneShot và số voice

Một MonoBehaviour có đúng một `AudioSource`; trong một frame gọi `PlayOneShot(hitClip)` mười lần. Có thể kết luận rằng **chỉ một tiếng** đang vang vì chỉ có một component hay không? Vì sao cách đếm AudioSource sẽ sai trong ví dụ này?

### Bài 3 — Pause và isPlaying

Một source đang phát clip dài 0,8 giây được Pause ở giây thứ 0,3. Code manager chạy mỗi frame:

```csharp
if (!source.isPlaying)
{
    ReturnToPool(source);
}
```

Vì sao code này có thể thu hồi sai? Viết điều kiện cần bổ sung nếu manager sở hữu trạng thái `gameplayPaused`.

### Bài 4 — Ưu tiên và voice stealing

Tám Combat voices đều bận: bốn voice priority 10, hai voice priority 30 và hai voice priority 80. Một yêu cầu Combat priority 75 tới, không bị cooldown. Theo policy của bài, voice nào có thể bị dừng và vì sao không dừng priority 80?

### Bài 5 — Chọn giải pháp âm thanh

Phân loại các âm sau vào **pool SFX** hoặc **manager riêng**: (A) tiếng click menu 0,1 giây; (B) 30 tiếng va chạm đạn trong một giây; (C) nhạc nền dài 3 phút có loop; (D) tiếng mưa lặp liên tục cả scene; (E) tiếng cảnh báo 0,5 giây phải nghe rõ hơn các âm phụ.

Đề xuất nhóm, priority và cách xử lý khi pool đầy.

### Gợi ý tự đối chiếu

**Bài 1:** Combat còn 1 slot nhóm và tổng còn 1, nên yêu cầu Combat được nhận: tổng thành 12, Combat thành 8. Ambient tiếp theo làm nhóm Ambient tăng từ 2 lên 3 (chưa quá 6) nhưng **pool tổng đã đầy**. Với priority 10, chỉ được nhận nếu có voice toàn pool có priority **thấp hơn 10**; nếu không, bị từ chối. Cap nhóm không bảo đảm còn slot tổng.

**Bài 2:** Không. `PlayOneShot` có thể phát nhiều clip chồng trên cùng AudioSource, nên một component không tương đương một voice đang phát. Muốn cap theo số âm, dùng một clip `Play` mỗi pooled source hoặc một bộ quản lý one-shot có đếm voice thực sự.

**Bài 3:** `isPlaying` có thể false khi Pause, dù clip chưa hết. Cần điều kiện kiểu `if (!gameplayPaused && !source.isPlaying) ReturnToPool(source);` cho voice gameplay (hoặc cờ pause riêng theo voice). Khi Resume, `UnPause` rồi mới thu hồi khi phát xong.

**Bài 4:** yêu cầu 75 có thể cướp một voice priority 10; nếu có nhiều voice cùng hạng thấp nhất thì chọn **voice phát lâu nhất**. Priority 80 cao hơn 75, nên không được cắt theo policy này.

**Bài 5:** A dùng UI SFX priority cao, B dùng Combat SFX priority trung bình và cooldown/gộp theo nguồn, E dùng UI hoặc Warning group có priority rất cao; C và D nên có owner riêng quản nhạc/ambience loop, không chịu stealing của SFX. Khi pool đầy, từ chối âm ít quan trọng hoặc steal theo chính sách đã định, không làm gameplay thất bại.

## 15. Checklist trước khi tích hợp vào game thật

- [ ] Đã phân biệt AudioClip, AudioSource, AudioListener, AudioMixerGroup và voice thực/ảo.
- [ ] Không đếm một `AudioSource.PlayOneShot` như chắc chắn chỉ có một âm.
- [ ] Pool SFX tạo số AudioSource cố định, không Instantiate/Destroy source theo từng hit.
- [ ] Mỗi source trong pool chỉ có một clip phát bằng `clip + Play` trong thiết kế này.
- [ ] Có giới hạn tổng và giới hạn theo nhóm; biết rõ khi nào yêu cầu bị từ chối.
- [ ] Priority gameplay có quy ước rõ, không nhầm chiều với `AudioSource.priority` của Unity.
- [ ] Có chính sách cooldown theo clip/emitter/event thích hợp; không vô tình chặn âm quan trọng.
- [ ] Chỉ steal voice ưu tiên thấp hơn, có phương án riêng nếu cắt âm tạo artifact khó chịu.
- [ ] Khi clip kết thúc, source được Stop, bỏ clip reference và trả về pool.
- [ ] Khi pause, không dùng `!isPlaying` để thu hồi nguồn đang `Pause()`.
- [ ] UI click có thể phát khi gameplay pause theo chính sách, và menu không gửi trùng callback.
- [ ] Nhạc nền/ambience loop/voice-over quan trọng không bị cấp nhầm vào pool SFX ngắn.
- [ ] Đã kiểm tra routing AudioMixer, spatialBlend, rolloff, AudioListener và giới hạn distance.
- [ ] Đã xác định chính sách âm tồn tại hay dừng khi đổi scene; không giữ clip scene cũ vô hạn.
- [ ] Đã thử burst cùng clip với cooldown = 0, group/global cap, voice stealing, pause/resume và scene unload.
- [ ] Đã đo số pooled voices, Audio Profiler real/virtual voices, CPU/GC, AudioClip memory và latency trên thiết bị đích.

**Kết luận:** pooling không chỉ là tái sử dụng GameObject có `AudioSource`. Để **giới hạn số âm thực sự được yêu cầu phát đồng thời**, GAME_UNITY cần một hợp đồng rõ: mỗi pooled source biểu diễn một voice, có ngân sách tổng/theo nhóm, ưu tiên khi quá tải, cooldown phù hợp và vòng đời thu hồi đúng kể cả khi pause hoặc đổi scene. Khi kết hợp AudioMixer, import AudioClip hợp lý và kiểm thử trên thiết bị đích, game giữ được âm phản hồi quan trọng mà không tạo nguồn phát vô hạn hay chi phí CPU/bộ nhớ khó kiểm soát.
