# Quản lý nhạc nền, hiệu ứng, thoại và ưu tiên phát

## Mục tiêu học tập

Trong một cảnh chiến đấu Unity, nhạc nền đang phát, Player liên tục bắn, các Enemy phát tiếng chân và một NPC bắt đầu nói câu thoại quan trọng. Nếu tất cả âm thanh cùng phát không kiểm soát, người chơi có thể **không nghe rõ thoại**, tiếng bắn bị chồng quá lớn, một âm thanh quan trọng bị hệ thống loại khỏi danh sách phát thực, hoặc nhạc bị ngắt mỗi khi chuyển scene.

Bài thuộc chương **Âm thanh** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity với scene, GameObject/prefab, C# và MonoBehaviour, kết hợp vật lý, hình ảnh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Sau bài này, bạn có thể:

1. Chia âm thanh thành **Music, SFX, Voice, UI** và route qua `AudioMixer` theo vai trò.
2. Phân biệt **độ quan trọng đối với gameplay**, `AudioSource.priority` và giới hạn **real/virtual voices** của Unity.
3. Chuyển nhạc bằng hai AudioSource và crossfade mà không cắt clip đột ngột; biết khi nào cần `PlayScheduled`.
4. Giới hạn hiệu ứng âm thanh đồng thời, tránh phát lặp vô hạn và giữ tiếng cảnh báo/thoại quan trọng.
5. Phát thoại có **phụ đề, chính sách ngắt lời và duck nhạc nền**, đồng thời không ghi đè âm lượng mà người chơi chọn.
6. Chọn load type, spatial blend và vòng đời asset phù hợp cho nhạc dài, âm thanh ngắn và thoại.
7. Kiểm thử trường hợp pause, respawn, scene additive, Addressables, mất âm thanh, clipping và các thiết bị khác nhau.

> **Nguyên tắc:** quản lý âm thanh là quản lý **ý nghĩa, quyền phát, tuyến mixer và vòng đời**. Tăng âm lượng mọi nguồn không làm người chơi nghe rõ hơn; phải dành “không gian âm thanh” cho tín hiệu cần thiết.

---

## 1. Thiết kế một kiến trúc âm thanh có chủ sở hữu

Một hệ thống vừa đủ rõ ràng có thể gồm:

~~~mermaid
flowchart LR
    Gameplay["Combat / UI / Quest events"] --> Router["Audio Director"]
    Router --> Music["Music: 2 AudioSources"]
    Router --> SFX["SFX: pool AudioSources<br/>quota + priority"]
    Router --> Voice["Voice: dialogue owner<br/>subtitles + interruption"]
    Router --> UI["UI: source riêng"]
    Music --> MX["AudioMixer"]
    SFX --> MX
    Voice --> MX
    UI --> MX
    MX --> Listener["AudioListener / output device"]
~~~

| Nhóm | Ví dụ | Đặc điểm và chủ thể phát |
| --- | --- | --- |
| **Music/BGM** | Menu theme, exploration loop, boss music. | Thường 1–2 nguồn 2D, tồn tại qua scene khi cần, chuyển bài có kiểm soát. |
| **SFX gameplay** | Đạn, bước chân, vụ nổ, nhặt vật phẩm. | Có thể 3D, tần suất cao, pool và ngân sách số tiếng đồng thời. |
| **Voice/Dialogue** | NPC kể chuyện, thoại nhiệm vụ, cảnh báo cốt truyện. | Có phụ đề/localization, quyền ngắt và mức ưu tiên cao. |
| **UI** | Click, mở menu, xác nhận, lỗi thao tác. | Thường 2D, ngắn; cần nghe được ngay cả trong màn Pause theo chính sách. |
| **Ambience** | Mưa, gió, máy móc trong màn. | Loop theo vùng/scene, có fade và giới hạn theo vị trí. |

Một `AudioSource` nằm trên GameObject phát âm; `AudioListener` nhận và kết hợp nguồn theo quy tắc hệ thống âm thanh. **Mỗi gameplay output thông thường nên có một AudioListener hoạt động** (thường trên Main Camera). Scene Additive hoặc prefab Camera có listener thứ hai cần được xử lý khi load/unload.

**Không dùng `AudioSource.PlayClipAtPoint` làm công cụ mặc định cho mọi phát ngắn:** API này có thể tạo GameObject tạm rồi hủy, tiện cho prototype nhưng không cho quyền kiểm soát pooling/concurrency như một router có chủ sở hữu.

## 2. AudioMixer: tách âm lượng người dùng khỏi logic gameplay

Tạo một AudioMixer asset, ví dụ `MIX_GameAudio`, và chia group:

~~~text
Master
├── Music_UserGain       (Volume exposed: MusicUserDb)
│   └── Music_Duck       (Volume KHÔNG expose; Snapshot điều khiển)
├── SFX                 (Volume exposed: SfxUserDb)
├── Voice               (Volume exposed: VoiceUserDb)
└── UI                  (Volume exposed: UiUserDb, tùy game)
~~~

- Hai AudioSources nhạc route tới **Music_Duck**.
- Các nguồn SFX route tới **SFX**.
- Dialogue AudioSource route tới **Voice**.
- Tiếng click route tới **UI**.
- `Master` giữ vai trò tổng mix/output; có thể đặt limiter theo nhu cầu nhưng không thay thế việc quản lý gain của các bus.

Với Music có **hai tầng gain**, âm lượng nhạc do người chơi chọn ở `Music_UserGain` không bị snapshot ducking ở `Music_Duck` ghi đè. Khi thoại bắt đầu, snapshot giảm child Music_Duck; khi thoại kết thúc, trả lại mức bình thường, còn lựa chọn người chơi vẫn nguyên.

### 2.1. Tại sao slider không ghi trực tiếp số 0–1 vào mixer?

`AudioSource.volume` sử dụng một hệ số tuyến tính, còn Volume của AudioMixer group được biểu diễn bằng **dB**. Một cách đổi slider biên độ chuẩn hóa `v∈[0,1]` sang decibel:

\[
dB =
\begin{cases}
-80, & v=0,\\
20\log_{10}(v), & v>0,
\end{cases}
\]

và giới hạn về mức mute/miền mixer mà dự án chọn. Ví dụ:

| Hệ số biên độ v | Mức dB xấp xỉ |
| ---: | ---: |
| 1,00 | 0 dB |
| 0,50 | −6,02 dB |
| 0,25 | −12,04 dB |
| 0,10 | −20,00 dB |
| 0 | −80 dB (quy ước mute thực hành) |

**Đây là ánh xạ theo biên độ, không phải đường cong độ to cảm nhận.** Nếu muốn slider mượt theo cảm nhận, dùng thêm một response curve được kiểm thử với người chơi; không gọi công thức trên là mô hình tâm âm học đầy đủ.

### 2.2. Ví dụ C#: điều khiển volume của bus

Tạo `AudioBusVolume.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.Audio;

public sealed class AudioBusVolume : MonoBehaviour
{
    [SerializeField] private AudioMixer mixer;

    // Exposed Parameters phải tồn tại đúng tên trong AudioMixer.
    [SerializeField] private string musicParameter = "MusicUserDb";
    [SerializeField] private string sfxParameter = "SfxUserDb";
    [SerializeField] private string voiceParameter = "VoiceUserDb";

    private void Start()
    {
        // Đọc setting đã lưu ở đây (nếu có) sau khi mixer sẵn sàng.
        SetMusic(1f);
        SetSfx(1f);
        SetVoice(1f);
    }

    public void SetMusic(float slider01)
    {
        Apply(musicParameter, slider01);
    }

    public void SetSfx(float slider01)
    {
        Apply(sfxParameter, slider01);
    }

    public void SetVoice(float slider01)
    {
        Apply(voiceParameter, slider01);
    }

    private void Apply(string parameter, float slider01)
    {
        if (mixer == null || string.IsNullOrEmpty(parameter))
            return;

        float v = Mathf.Clamp01(slider01);
        float db = v <= 0f
            ? -80f
            : Mathf.Max(-80f, 20f * Mathf.Log10(v));

        if (!mixer.SetFloat(parameter, db))
            Debug.LogWarning(
                "Không đặt được mixer parameter: " + parameter, this);
    }
}
~~~

**Thiết lập:** trong AudioMixer, mở Volume của group cần thiết, chọn **Expose to script** và đặt chính xác tên parameter. Nếu dùng UI Slider, gọi `SetMusic/SetSfx/SetVoice` khi giá trị slider thay đổi; không cần gọi mỗi frame. Trong sản phẩm, thay giá trị `1f` ở `Start` bằng **giá trị đã lưu** rồi mới áp dụng, tránh khôi phục mặc định làm mất lựa chọn của người chơi.

**Điểm dễ sai:** theo Unity, nên gọi `AudioMixer.SetFloat` trong `Start` hoặc sau đó, không đặt ngay trong `Awake/OnEnable` vì có thể cho kết quả không mong muốn. Khi một parameter đã được expose và điều khiển qua `SetFloat`, **snapshot không còn điều khiển parameter đó**. Vì vậy không expose `Music_Duck` nếu muốn snapshot điều khiển mức duck.

Nguồn: [AudioMixer.SetFloat](https://docs.unity3d.com/ScriptReference/Audio.AudioMixer.SetFloat.html), [AudioMixer.GetFloat](https://docs.unity3d.com/ScriptReference/Audio.AudioMixer.GetFloat.html).

## 3. Snapshot và ducking: để thoại được nghe rõ

**Ducking** là giảm tạm thời một hoặc nhiều nhóm âm khi tín hiệu quan trọng xuất hiện. Ví dụ khi NPC bắt đầu nói, giảm nhạc xuống **−12 dB** và có thể hạ ambience nhẹ, nhưng giữ Voice rõ ràng.

Tạo hai `AudioMixerSnapshot`:

| Snapshot | Music_Duck | Voice | SFX |
| --- | ---: | --- | --- |
| **Normal** | 0 dB | Giữ nguyên lựa chọn người dùng | Giữ nguyên |
| **DuringDialogue** | −12 dB | Giữ nguyên | Có thể hạ SFX trang trí nếu thiết kế cần |

Cách tổ chức:

1. Chỉ đặt Volume của **Music_Duck** ở các snapshot; **không expose** parameter này.
2. Giữ Music_UserGain là tầng parent do slider điều khiển, Voice/SFX có bus volume riêng.
3. Khi thoại bắt đầu gọi `duringDialogue.TransitionTo(0.15f)`.
4. Khi thoại kết thúc hoặc người dùng skip gọi `normal.TransitionTo(0.4f)`.
5. Nếu có **nhiều nguồn voice độc lập**, dùng một **ducking owner hoặc reference count**; không để một câu ngắn kết thúc và trả nhạc lên khi câu quan trọng khác vẫn còn.

Các mức −12 dB và thời gian 0,15/0,4 s là **giá trị thử**, không phải mặc định của Unity. Với một số game, kỹ thuật sidechain bằng **Send/Receive và Duck Volume** phù hợp hơn snapshot điều khiển theo sự kiện; khi đó phải đặt routing, threshold, attack/release và thử trên thiết bị.

**Âm lượng không phải toàn bộ tính dễ nghe:** EQ, frequency overlap, spatialization, nhiều vụ nổ, tiếng nói bị mask và âm lượng loa tai nghe đều ảnh hưởng. Việc tăng Voice bus quá cao có thể tạo clipping ở tổng mix.

Nguồn: [AudioMixerSnapshot.TransitionTo](https://docs.unity3d.com/6000.0/ScriptReference/Audio.AudioMixerSnapshot.TransitionTo.html), [AudioMixer](https://docs.unity3d.com/ScriptReference/Audio.AudioMixer.html).

## 4. Nhạc nền: một chủ thể giữ vòng đời qua scene

Nhạc nền không nên bị `Start()` của từng scene tự phát lại bài mới vô điều kiện. Một quản lý nhạc nên có:

- **Một owner** chịu trách nhiệm track hiện tại và track kế tiếp.
- **Hai AudioSource 2D** để crossfade; cùng route Music_Duck.
- Chặn `SwitchTo` khi yêu cầu đúng clip đang phát.
- Chính sách scene: tiếp tục nhạc exploration, đổi sang boss music, hoặc trở về menu.
- Phân biệt việc chuyển nhạc **mượt theo biên độ** với chuyển nhạc **đúng nhịp BPM/sample**.

### 4.1. Ví dụ đầy đủ: crossfade qua hai AudioSource

Tạo `MusicDirector.cs` trên một GameObject bootstrap. Tạo hai AudioSource con `MusicA` và `MusicB`, đặt `Play On Awake = false`, `Loop = true`, `Spatial Blend = 0`.

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Audio;

public sealed class MusicDirector : MonoBehaviour
{
    [SerializeField] private AudioSource musicA;
    [SerializeField] private AudioSource musicB;
    [SerializeField] private AudioMixerGroup musicGroup;

    private AudioSource current;
    private AudioSource spare;
    private Coroutine transition;

    private void Awake()
    {
        if (musicA == null || musicB == null || musicA == musicB)
        {
            Debug.LogError("Cần hai AudioSource riêng cho nhạc.", this);
            enabled = false;
            return;
        }

        Configure(musicA);
        Configure(musicB);

        current = musicA;
        spare = musicB;
    }

    private void Configure(AudioSource source)
    {
        source.playOnAwake = false;
        source.loop = true;
        source.spatialBlend = 0f;
        source.volume = 0f;
        source.Stop();

        if (musicGroup != null)
            source.outputAudioMixerGroup = musicGroup;
    }

    public void SwitchTo(AudioClip newTrack, float fadeSeconds = 1.5f)
    {
        if (!isActiveAndEnabled || current == null ||
            newTrack == null)
            return;

        if (current.isPlaying && current.clip == newTrack)
            return;

        if (transition != null)
        {
            StopCoroutine(transition);
            transition = null;
        }

        // Nếu đổi bài liên tiếp trong lúc crossfade,
        // nguồn outgoing cũ bị cắt theo chính sách demo.
        spare.Stop();
        spare.clip = newTrack;
        spare.volume = 0f;
        spare.Play();

        AudioSource outgoing = current;
        AudioSource incoming = spare;
        current = incoming;
        spare = outgoing;

        transition = StartCoroutine(
            Crossfade(outgoing, incoming, Mathf.Max(0f, fadeSeconds)));
    }

    private IEnumerator Crossfade(
        AudioSource outgoing, AudioSource incoming, float seconds)
    {
        float outgoingAtStart =
            outgoing.isPlaying ? outgoing.volume : 0f;

        if (seconds <= 0f)
        {
            FinishFade(outgoing, incoming);
            yield break;
        }

        float elapsed = 0f;
        while (elapsed < seconds)
        {
            // Time.timeScale=0 không tự pause âm thanh.
            // Khi AudioListener bị pause, giữ fade tại chỗ.
            if (!AudioListener.pause)
                elapsed += Time.unscaledDeltaTime;

            float t = Mathf.Clamp01(elapsed / seconds);
            outgoing.volume = Mathf.Lerp(outgoingAtStart, 0f, t);
            incoming.volume = t;
            yield return null;
        }

        FinishFade(outgoing, incoming);
    }

    private void FinishFade(
        AudioSource outgoing, AudioSource incoming)
    {
        outgoing.Stop();
        outgoing.clip = null;
        outgoing.volume = 0f;

        incoming.volume = 1f;
        transition = null;
    }

    private void OnDisable()
    {
        if (transition != null)
            StopCoroutine(transition);

        transition = null;

        if (musicA != null)
        {
            musicA.Stop();
            musicA.clip = null;
        }

        if (musicB != null)
        {
            musicB.Stop();
            musicB.clip = null;
        }
    }
}
~~~

**Điểm chính:** crossfade này dùng **Time.unscaledDeltaTime** và điều chỉnh biên độ AudioSource; nó không tự đồng bộ beat, không tự chuẩn hóa loudness giữa các bài và không bảo đảm không xuất hiện trùng pha/đỉnh tổng mức khi hai bài cùng phát. Khi đổi track quá nhanh, demo **cắt nguồn outgoing cũ**; hệ nhạc phức tạp có thể cần queue, state machine và điều kiện transition rõ ràng.

Để nhạc không ngắt khi chuyển scene, đặt manager ở **Bootstrap** và cho root tồn tại bằng `DontDestroyOnLoad`; đồng thời ngăn tạo manager trùng khi quay Menu. Nếu chỉ có manager thuộc scene, nó bị hủy khi scene unload và phải tạo lại ở scene kế tiếp. Không mặc định gọi `DontDestroyOnLoad` cho mọi AudioSource trong game.

### 4.2. Khi cần nối nhạc đúng nhịp

Với đoạn nhạc phải nối sample-accurate, dùng đồng hồ âm thanh:

~~~csharp
double startDspTime = AudioSettings.dspTime + 0.5;
musicSource.clip = introClip;
musicSource.PlayScheduled(startDspTime);
~~~

`AudioSource.PlayScheduled` lập lịch theo **AudioSettings.dspTime**, giảm phụ thuộc vào frame rate và cho audio engine thời gian chuẩn bị clip/stream. Để nối hai đoạn beat-accurate, cần biết **BPM, số ô nhịp, số beats/đoạn, sample rate và thời điểm kết thúc thực**; tính lịch đoạn kế tiếp trước khi đoạn hiện tại kết thúc. Chỉ gọi `Play()` trong `Update` lúc `isPlaying==false` có thể tạo khe hở/cắt đầu đoạn.

**Đừng suy rằng crossfade ở mục 4.1 là hệ thống rhythm game.** Trò chơi đòi nhịp chính xác cần scheduling DSP-time riêng, kiểm thử latency thiết bị và xử lý pause/resume.

Nguồn: [AudioSource.PlayScheduled](https://docs.unity3d.com/ScriptReference/AudioSource.PlayScheduled.html), [AudioSettings.dspTime](https://docs.unity3d.com/ScriptReference/AudioSettings-dspTime.html).

## 5. SFX: độ ưu tiên, số tiếng đồng thời và virtualization

Ví dụ cùng lúc có:

- Một cue **cảnh báo boss** bắt buộc nghe được.
- Bốn tiếng súng gây phản hồi gameplay.
- Hai mươi tiếng bụi/chạm tường mang tính trang trí.
- Nhạc và một câu thoại cốt truyện đang phát.

Nếu gọi `PlayOneShot` vô hạn cho mọi event, các one-shot **có thể chồng lên nhau**. API này **không tự hủy clip đã được phát** từ `PlayOneShot` hoặc `Play`, nên một AudioSource duy nhất có thể có nhiều âm đang trộn và không dễ quản lý từng âm riêng.

### 5.1. AudioSource.priority khác với quota của game

Unity dùng `AudioSource.priority` theo thang:

| Giá trị | Ý nghĩa |
| --- | --- |
| **0** | Ưu tiên phát cao nhất. |
| **32** | Giá trị mẫu cho cue quan trọng. |
| **112** | Giá trị mẫu cho SFX gameplay. |
| **224** | Giá trị mẫu cho SFX trang trí. |
| **255** | Ưu tiên thấp nhất. |

Trong **Project Settings > Audio**, có giới hạn **Maximum Real Voices** và **Maximum Virtual Voices**. Khi nhiều nguồn vượt ngân sách, Unity có thể **virtualize** nguồn kém ưu tiên/độ lớn: tiến độ playback vẫn được theo dõi nhưng nguồn không được phát thực. `AudioSource.isVirtual` giúp quan sát một AudioSource đang bị virtualize.

**Hai lớp giới hạn cần hiểu:**

1. **Ngân sách tự quản ở gameplay:** quyết định có chấp nhận tạo tiếng SFX mới hay không, có ngắt tiếng trang trí không.
2. **Ngân sách audio engine:** quyết định những nguồn nào nằm trong giới hạn real voices; có thể còn chịu độ lớn âm, khoảng cách và platform.

Gán priority cao **không bảo đảm 100% âm thanh luôn nghe được** nếu output bị mute, Listener pause, Volume về 0, clip chưa load hoặc thiết bị lỗi. Unity audio voice virtualization cũng **không thay thế logic ưu tiên của gameplay**.

Nguồn: [AudioSource.priority](https://docs.unity3d.com/ScriptReference/AudioSource-priority.html), [AudioSource.isVirtual](https://docs.unity3d.com/ScriptReference/AudioSource-isVirtual.html), [AudioSource.PlayOneShot](https://docs.unity3d.com/ScriptReference/AudioSource.PlayOneShot.html).

### 5.2. Một bảng ưu tiên thực dụng

| Loại cue | Mức | Chính sách khi tải cao |
| --- | --- | --- |
| Telegraph boss, cue né đòn thiết yếu | **Critical** | Có nguồn dự phòng/cue visual; preempt SFX thấp hơn. |
| Hit xác nhận, súng Player | **Gameplay** | Chặn nhiều tiếng cùng một clip, có giới hạn active. |
| Bước chân NPC xa, tiếng vỡ nhỏ | **Decorative** | Bỏ bớt hoặc giảm số nguồn ở xa. |
| Thoại quest | **Voice owner riêng** | Không đặt cùng ngân sách với debris SFX. |
| UI xác nhận | **UI owner riêng** | Bảo đảm feedback thao tác, độc lập pool SFX 3D. |

**Damage/quest progression không bao giờ phụ thuộc `TryPlaySfx` trả true.** Khi hạn mức âm thanh đầy, logic combat vẫn phải thực thi; dùng thông tin hình ảnh/haptic phù hợp để phản hồi các sự kiện bắt buộc.

### 5.3. Ví dụ C#: pool nguồn SFX có quyền ưu tiên

Tạo `SfxVoicePool.cs`. Tạo sẵn **một số AudioSource child** (ví dụ 12) và gán vào mảng `voices`; mỗi source chỉ phát **một clip tại một thời điểm** bằng `clip + Play`. Điều này cho phép ngắt riêng từng slot, khác với việc gộp hàng chục `PlayOneShot` trên một nguồn.

~~~csharp
using UnityEngine;
using UnityEngine.Audio;

public enum SfxImportance
{
    Critical = 0,
    Gameplay = 1,
    Decorative = 2
}

public sealed class SfxVoicePool : MonoBehaviour
{
    [SerializeField] private AudioSource[] voices;
    [SerializeField] private AudioMixerGroup sfxGroup;
    [SerializeField, Min(1)] private int maxSameClip = 3;

    private SfxImportance[] assigned;
    private double[] startedAt;

    private void Awake()
    {
        if (voices == null || voices.Length == 0)
        {
            Debug.LogError("Chưa gán các SFX AudioSources.", this);
            enabled = false;
            return;
        }

        assigned = new SfxImportance[voices.Length];
        startedAt = new double[voices.Length];

        foreach (AudioSource source in voices)
        {
            if (source == null)
                continue;

            source.playOnAwake = false;
            source.loop = false;

            if (sfxGroup != null)
                source.outputAudioMixerGroup = sfxGroup;

            source.Stop();
        }
    }

    public bool TryPlay(
        AudioClip clip,
        Vector3 worldPosition,
        SfxImportance importance,
        float volume01 = 1f,
        bool spatial = true)
    {
        if (!isActiveAndEnabled || clip == null ||
            assigned == null || AudioListener.pause)
            return false;

        int sameClipPlaying = 0;
        int free = -1;

        for (int i = 0; i < voices.Length; i++)
        {
            AudioSource source = voices[i];
            if (source == null)
                continue;

            if (!source.isPlaying)
            {
                if (free < 0)
                    free = i;
            }
            else if (source.clip == clip)
            {
                sameClipPlaying++;
            }
        }

        // Hạn chế lặp lại tiếng giống nhau. Critical có thể
        // vượt quota same-clip để giữ tín hiệu quan trọng.
        if (importance != SfxImportance.Critical &&
            sameClipPlaying >= maxSameClip)
            return false;

        int selected = free;

        if (selected < 0)
        {
            // Chỉ ngắt nguồn đang phát có độ ưu tiên KÉM HƠN.
            // Trong số nguồn kém hơn, ngắt nguồn kém nhất,
            // rồi nguồn đã bắt đầu sớm nhất.
            for (int i = 0; i < voices.Length; i++)
            {
                if (voices[i] == null || !voices[i].isPlaying ||
                    assigned[i] <= importance)
                    continue;

                if (selected < 0 ||
                    assigned[i] > assigned[selected] ||
                    (assigned[i] == assigned[selected] &&
                     startedAt[i] < startedAt[selected]))
                {
                    selected = i;
                }
            }

            if (selected < 0)
                return false;

            voices[selected].Stop();
        }

        AudioSource chosen = voices[selected];
        chosen.transform.position = worldPosition;
        chosen.spatialBlend = spatial ? 1f : 0f;
        chosen.priority =
            importance == SfxImportance.Critical ? 32 :
            importance == SfxImportance.Gameplay ? 112 : 224;

        chosen.volume = Mathf.Clamp01(volume01);
        chosen.pitch = 1f;
        chosen.loop = false;
        chosen.clip = clip;

        assigned[selected] = importance;
        startedAt[selected] = AudioSettings.dspTime;
        chosen.Play();
        return true;
    }

    private void OnDisable()
    {
        if (voices == null)
            return;

        foreach (AudioSource source in voices)
        {
            if (source == null)
                continue;

            source.Stop();
            source.clip = null;
        }
    }
}
~~~

**Cách dùng:** trong callback trúng đạn:

~~~csharp
// Sound cues là trình bày; sát thương được xử lý riêng.
bool played = sfxPool.TryPlay(
    hitClip, hitPosition, SfxImportance.Gameplay,
    volume01: 0.7f, spatial: true);

// played == false: đã hết ngân sách hoặc dữ liệu chưa hợp lệ.
// KHÔNG bỏ việc trừ HP/hit confirm chỉ vì âm thanh bị từ chối.
~~~

**Vì sao thiết kế thế này?**

- Có nhiều AudioSources nhưng **số lượng cố định**; tránh tạo GameObject mới trong hot path.
- Nếu có nguồn rảnh, phát bình thường. Nếu toàn bộ bận, một cue quan trọng có thể **ngắt** nguồn thấp hơn; cue trang trí không ngắt tiếng gameplay.
- `maxSameClip` hạn chế nhiều tiếng cùng clip làm âm lượng cộng dồn quá lớn.
- `AudioSource.priority` hỗ trợ hệ thống audio engine phân cấp real/virtual voices, nhưng không phải quota của code.
- `isPlaying` cho biết playback state, **không có nghĩa đang nghe được**: nguồn có thể đang **virtual**. Dùng `isVirtual` khi cần debug.
- Nguồn phát **loop/ambience** không được giao cho pool one-shot này; chúng cần owner và stop/fade riêng.

**Giới hạn của mẫu:** một âm thanh Critical vẫn có thể bị từ chối nếu tất cả slot đều là Critical; nếu game cần nhiều cue bắt buộc đồng thời, tăng quota/đặt **pool riêng** hoặc dùng hệ thay thế visual. Mẫu không tự giới hạn **toàn bộ** nguồn AudioSource của nhạc, UI, thoại và hệ thống khác. Khi game pause bằng `AudioSource.Pause()` riêng thay vì `AudioListener.pause`, cần thêm trạng thái paused cho từng slot để không nhầm nguồn đã pause với nguồn rảnh.

## 6. Thoại, phụ đề, ngắt lời và ưu tiên câu nói

Âm thanh thoại có hai đối tượng phụ thuộc:

1. **AudioClip** và quyền phát/ngắt ở kênh Voice.
2. **Nội dung phụ đề** và định danh dòng thoại, ngôn ngữ/đối tượng nói, thời điểm hiển thị.

Chỉ phát âm thanh không đủ: người chơi có thể tắt Voice trong Settings hoặc thiết bị không có loa; **thông tin nhiệm vụ quan trọng vẫn phải truy cập được** bằng text/visual. Ngược lại, khi thoại cũ bị cắt mà subtitle vẫn còn, giao diện và tiếng nói không đồng bộ.

### 6.1. Chính sách thứ tự phát

| Mức thoại | Ví dụ | Được ngắt gì? |
| --- | --- | --- |
| **QuestCritical** (rank 0–30) | Thông báo nhiệm vụ, cảnh báo cốt truyện. | Có thể ngắt chatter/ambient voice. |
| **GameplayCallout** (rank 31–100) | Đồng đội báo hướng tấn công. | Có thể ngắt chatter nhưng không ngắt QuestCritical. |
| **Bark** (rank 101–200) | Câu nói tự phát của Enemy. | Thường bỏ khi Voice đang có câu quan trọng. |

**Rank 0 là quan trọng nhất** là quy ước ở code mẫu, phù hợp chiều của AudioSource.priority nhưng **không tự đồng nhất** hai bộ priority. Một thoại đã được chấp nhận còn phải kiểm AudioMixer, import và device trước khi chắc chắn người chơi nghe.

### 6.2. Ví dụ C#: một Dialogue owner và ducking

Tạo `DialogueAudioPlayer.cs`. Script quản lý **một câu thoại 2D voice-over mỗi lần**, phát phụ đề qua sự kiện và chuyển AudioMixerSnapshot. Phần hiển thị TMP/Localization sẽ subscribe vào `SubtitleChanged`.

~~~csharp
using System;
using UnityEngine;
using UnityEngine.Audio;

public sealed class DialogueAudioPlayer : MonoBehaviour
{
    [SerializeField] private AudioSource voiceSource;
    [SerializeField] private AudioMixerGroup voiceGroup;
    [SerializeField] private AudioMixerSnapshot normalMix;
    [SerializeField] private AudioMixerSnapshot dialogueMix;

    public event Action<string> SubtitleChanged;

    private bool hasLine;
    private int currentRank = 255;

    private void Awake()
    {
        if (voiceSource == null)
        {
            Debug.LogError("Thiếu Voice AudioSource.", this);
            enabled = false;
            return;
        }

        voiceSource.playOnAwake = false;
        voiceSource.loop = false;
        voiceSource.spatialBlend = 0f;

        if (voiceGroup != null)
            voiceSource.outputAudioMixerGroup = voiceGroup;
    }

    public bool TrySpeak(
        AudioClip clip, string subtitle, int importanceRank = 100)
    {
        if (!isActiveAndEnabled || clip == null ||
            voiceSource == null)
            return false;

        int rank = Mathf.Clamp(importanceRank, 0, 255);

        // Số nhỏ hơn = quan trọng hơn.
        // Không ngắt câu cùng/mức thấp hơn.
        if (hasLine && rank >= currentRank)
            return false;

        if (hasLine)
            voiceSource.Stop();

        currentRank = rank;
        hasLine = true;

        voiceSource.clip = clip;
        voiceSource.Play();

        SubtitleChanged?.Invoke(subtitle ?? string.Empty);

        if (dialogueMix != null)
            dialogueMix.TransitionTo(0.15f);

        return true;
    }

    private void Update()
    {
        if (!hasLine || voiceSource == null)
            return;

        // Nếu audio listener đang pause, đừng coi việc không
        // isPlaying là hết thoại và xóa subtitle/duck.
        if (AudioListener.pause && !voiceSource.ignoreListenerPause)
            return;

        if (!voiceSource.isPlaying)
            EndLine();
    }

    public void Skip()
    {
        EndLine();
    }

    private void EndLine()
    {
        if (!hasLine)
            return;

        hasLine = false;
        currentRank = 255;

        if (voiceSource != null)
        {
            voiceSource.Stop();
            voiceSource.clip = null;
        }

        SubtitleChanged?.Invoke(string.Empty);

        if (normalMix != null)
            normalMix.TransitionTo(0.4f);
    }

    private void OnDisable()
    {
        EndLine();
    }
}
~~~

**Phạm vi ví dụ:** mã giả định Voice owner **duy nhất** điều khiển snapshot ducking; không có hai dialogue channels cùng lúc. Nếu hệ thống có thoại NPC 3D song song với voice-over, phải có **ducking coordinator** đếm bao nhiêu channel còn đang nói hoặc quyết định câu nào có quyền duck. Đừng để thoại bark kết thúc và bật nhạc lên khi voice-over mission còn chạy.

**Chỉ số rank và subtitle:** khi dòng mới có rank cao hơn, script dừng câu cũ rồi phát câu mới, ghi đè subtitle. Nếu clip bị thiếu/không load, method từ chối yêu cầu; bản game có localization cần **fallback text-only** (hiển thị theo thời lượng đọc) thay vì im lặng và giấu nội dung quan trọng.

**Quan trọng về pause:** `Time.timeScale = 0` không có nghĩa AudioListener hoặc DSP tự pause. Quy định rõ trường hợp Pause menu: nhạc/Voice/SFX gameplay dừng hay tiếp tục, UI click có phát qua `ignoreListenerPause` hay không, subtitle giữ nguyên cho tới resume. Kịch bản thoại người chơi skip/scene unload phải gọi cleanup một lần; không giữ event listener của UI thuộc scene cũ.

### 6.3. Một ví dụ nối phụ đề

~~~csharp
// Trong component UI được gắn vào cùng scene:
private void OnEnable()
{
    dialogueAudio.SubtitleChanged += ShowSubtitle;
}

private void OnDisable()
{
    dialogueAudio.SubtitleChanged -= ShowSubtitle;
}

private void ShowSubtitle(string subtitle)
{
    subtitleText.text = subtitle;
}
~~~

Đây là **đoạn minh họa**: `dialogueAudio` và `subtitleText` phải được khai báo/gán đúng kiểu trong component thực; khi bootstrap persistent và UI scene mới được tạo, chủ thể UI cần bind/unbind đúng instance. Phụ đề có thể cần speaker name, color, thời gian đọc, forced captions và RTL/localization, không chỉ một chuỗi.

## 7. Spatial audio: khoảng cách và Listener ảnh hưởng ưu tiên nghe

Với âm **2D**, đặt `AudioSource.spatialBlend = 0`: phù hợp BGM, UI, thoại dẫn chuyện. Với âm **3D**, đặt `spatialBlend = 1` và gắn/đặt AudioSource ở vị trí thế giới: phù hợp tiếng chân Enemy, vụ nổ, cửa đóng.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `spatialBlend` | Tỉ lệ 2D/3D, 0 là 2D, 1 là 3D. |
| `minDistance` | Vùng mà âm thanh không tăng thêm do tiến gần hơn theo rolloff. |
| `maxDistance` | Giới hạn/độ xa trong mô hình attenuation, tùy rolloff. |
| `rolloffMode` | Logarithmic, Linear hoặc Custom attenuation curve. |
| `dopplerLevel` | Ảnh hưởng Doppler với chuyển động, chỉ bật nếu phù hợp. |
| `spread`/`spatialize` | Phân bố/spatializer tùy clip/thiết bị/plugin. |
| `AudioSource.isVirtual` | Nguồn bị audio system culling, không có nghĩa code đã Stop. |

**Đừng dùng 3D cho mọi thoại quan trọng.** Nếu người chơi ở quá xa NPC hoặc Camera chuyển vị trí, thông báo nhiệm vụ có thể rất nhỏ. Một số game chọn **Voice 2D** cho hội thoại cốt truyện và **3D Bark** cho lời nói môi trường; hệ phụ đề xử lý cả hai.

### Ví dụ xác định khi nào một SFX xa được bỏ qua

Một Explosion Decorative nằm rất xa Player có thể không đáng gửi tới mixer. Trước khi `TryPlay`, bạn có thể lọc bằng **bình phương khoảng cách** để giảm số yêu cầu:

~~~csharp
Vector3 delta = impactPoint - audioListener.transform.position;
if (delta.sqrMagnitude <= maxAudibleDistance * maxAudibleDistance)
{
    sfxPool.TryPlay(
        explosionClip, impactPoint,
        SfxImportance.Decorative, 0.7f, spatial: true);
}
~~~

Đây là **lọc gameplay ở tầng request**, không thay thế rolloff curve của Unity. Dùng khoảng cách theo quy mô scene, kiểm tra cơ chế camera/spectator, và **không cắt tiếng cảnh báo bắt buộc** chỉ vì xa Listener.

## 8. AudioClip import: memory, CPU decode và tải động

Không có một `Load Type` phù hợp cho mọi clip:

| Load Type | Dữ liệu trong bộ nhớ | Trường hợp thường thử |
| --- | --- | --- |
| **Decompress On Load** | Clip được giải nén khi nạp. | SFX rất ngắn, phát nhiều lần và cần chi phí decode thấp. |
| **Compressed In Memory** | Clip giữ dạng nén, giải mã lúc phát. | Thoại/mid-size clips khi muốn tiết kiệm RAM và chấp nhận CPU decode. |
| **Streaming** | Đọc các đoạn dữ liệu từ nguồn lưu qua bộ đệm. | Nhạc nền hoặc audio dài, giảm việc giữ toàn bộ PCM trong RAM. |

**Đây là điểm khởi đầu, không phải luật tuyệt đối.** Mono/Stereo, sample rate, bitrate, compression format, Preload Audio Data, Load in Background và platform overrides cũng ảnh hưởng latency, RAM, DSP CPU và chất lượng.

### 8.1. Ước lượng bộ nhớ PCM

Ví dụ một clip **10 giây**, **44.100 samples/giây**, **stereo**, **16-bit PCM**:

\[
10\times44\,100\times2\times2
= 1\,764\,000\ \text{byte}\approx1{,}68\ \text{MiB}.
\]

Một bản nhạc dài 3 phút với cùng cấu hình dạng PCM xấp xỉ **30,3 MiB**. Đây là **tính toán định dạng dữ liệu**; Unity có thể giải nén thành định dạng nội bộ khác (ví dụ float PCM), phát sinh bộ đệm và overhead, vì vậy **không dùng phép tính như số đo bộ nhớ trong Profiler**. Nội dung Streamed/Compressed có đặc điểm sử dụng RAM khác.

### 8.2. Nguy cơ khi clip chưa nạp

- Clip có **Load in Background** có thể chưa sẵn sàng đúng frame bạn gọi Play.
- `AudioClip.loadState` và `LoadAudioData` giúp theo dõi việc nạp khi cần theo chế độ import.
- Với Addressables, load handle hoàn tất **không đồng nghĩa mọi thao tác phát/stream/phụ thuộc thiết bị** có latency bằng 0.
- Preload sớm cho **cue gameplay quan trọng**; tránh tạo hàng trăm yêu cầu đồng thời trong một frame combat.
- Không unload clip/Addressables handle trong lúc AudioSource/pool vẫn cần dữ liệu; cleanup sau khi đã Stop/hết owner.
- Nội dung thoại theo ngôn ngữ có thể rất lớn: load theo chương/scene, giữ subtitle/text fallback khi audio chưa sẵn.

Nguồn: [AudioClipLoadType](https://docs.unity3d.com/ScriptReference/AudioClipLoadType.html), [AudioClip](https://docs.unity3d.com/Manual/class-AudioClip.html), [AudioSource](https://docs.unity3d.com/ScriptReference/AudioSource.html).

## 9. Vòng đời qua scene, object pool và Addressables

### 9.1. Chọn chủ thể cho mỗi nhóm âm

| Nhóm | Vòng đời đề xuất |
| --- | --- |
| Nhạc nền xuyên màn | Manager persistent ở Bootstrap; tránh hai MusicDirector cùng phát. |
| SFX đạn, va chạm theo level | SfxVoicePool của scene hoặc chunk; Stop và dọn khi unload. |
| Ambience theo môi trường | Owner theo vùng, fade out khi rời; không giữ tham chiếu Transform đã Destroy. |
| Voice trong cutscene | Owner theo cutscene/quest, phụ đề unbind khi UI scene bị hủy. |
| UI click | Đặt nguồn UI ở menu/AudioManager phù hợp, hoạt động trong Pause theo policy. |

Trong game dùng **scene additive**, listener trên camera gameplay và listener trên cinematic camera không được cùng bật ngoài mục đích. Khi scene đổi, NPC AudioSource đang phát nhưng GameObject đã Destroy sẽ ngừng; nếu cần đuôi âm thanh tiếp tục, phải chuyển **quyền sở hữu** sang object/pool còn sống trước khi unload.

### 9.2. Pool AudioSource: vì sao không dùng một source PlayOneShot cho mọi việc?

Pool SFX ở mục 5 chọn **mỗi slot một clip**. Với `PlayOneShot` trên một nguồn, các clip chồng nhau và không thể đơn giản dùng `source.isPlaying` để xác định riêng clip nào còn trong ngân sách của game. Nếu thích quản lý one-shot theo clip/slot chặt, nên dùng `clip + Play()` trên nhiều nguồn hoặc một mixer/gameplay voice manager có bookkeeping rõ ràng.

Khi trả AudioSource về pool phải reset ít nhất `Stop()`, `clip`, `loop`, `pitch`, `volume`, `spatialBlend`, mixer output group, Transform và các callback liên quan; không để tiếng môi trường của NPC cũ phát ở vị trí NPC mới.

### 9.3. Addressables: ai giữ AudioClip?

Khi `Addressables.LoadAssetAsync<AudioClip>` trả về một handle, owner phải:

1. Kiểm tra operation thành công, request còn hợp lệ, đúng scene/ngôn ngữ.
2. Giữ handle cho tới khi AudioClip không còn được Music/Voice/SFX pool cần.
3. Stop/hủy/đổi những source đang dùng clip và sau đó `Addressables.Release(handle)` đúng một lần.
4. Nếu scene unload hoặc người chơi đổi ngôn ngữ trước khi load xong, **bỏ kết quả cũ đến muộn** nhưng vẫn release handle tương ứng.

**Không release handle ngay sau `AudioSource.Play()`** chỉ vì “âm thanh đã bắt đầu”; clip và dependency vẫn thuộc vòng đời của những nguồn đang phát. Ngược lại, khi nhiều scene cùng chia sẻ một bài nhạc, không để mỗi scene giải phóng handle thuộc manager persistent.

### 9.4. Pause và Audio Focus

- `Time.timeScale = 0` chỉ ảnh hưởng thời gian gameplay, **không tự làm tất cả nguồn âm thanh dừng**.
- `AudioListener.pause` pause phần lớn nguồn âm thanh; `AudioSource.ignoreListenerPause` có thể cho phép UI click/âm thanh hệ thống cần thiết tiếp tục.
- `AudioSource.Pause/UnPause` dùng khi chỉ muốn pause một nguồn; **source.isPlaying** có thể không đủ để phân biệt “pause tạm” với “đã kết thúc” trong logic owner.
- Khi ứng dụng mất focus, nhận cuộc gọi, thay thiết bị audio hoặc hệ điều hành tạm ngắt audio, thử luồng resume/reinitialize theo nền tảng; không mặc định âm thanh phát lại đúng như Editor.

## 10. Profiler, loudness và ngân sách thiết bị

### 10.1. Đo cái gì?

| Chỉ số | Công cụ/cách quan sát | Tại sao quan trọng |
| --- | --- | --- |
| **Active AudioSources/SFX pool usage** | Bộ đếm khi gọi `TryPlay`; Hierarchy/debug. | Phát hiện spam, bị drop hoặc scene còn nguồn cũ. |
| **Real vs virtual voices** | Project Settings > Audio; `AudioSource.isVirtual`; Audio Profiler khi có. | Phát hiện tiếng cảnh báo bị virtualize. |
| **DSP CPU / Streaming CPU** | Audio module Unity Profiler. | Decode/resampling, streaming và mixer effects có thể tốn CPU. |
| **Audio memory/clip count** | Audio/Memory Profiler, theo load type/Addressables. | Nhạc/thoại dài có giữ dữ liệu quá nhiều không? |
| **CPU frame time/GC Alloc** | CPU Profiler quanh event bắn, chuyển scene/nhạc. | Pool và callback có tạo spike/alloc không? |
| **Mixer levels/clipping** | AudioMixer meters, tai nghe/loa mục tiêu, công cụ đo âm thanh nếu có. | Nhiều SFX cộng dồn có gây méo không? |
| **Voice intelligibility** | Thử với nhạc/đạn cùng lúc, nghe bằng các thiết bị. | Thoại quan trọng thực sự được hiểu. |
| **Music transition latency** | Timestamp sự kiện và âm thanh, video/ghi âm kiểm thử. | Crossfade có hẫng/gap, lệch nhịp hay không? |

**Không chỉ đo FPS:** âm thanh có thể gặp dropout/clicking dù CPU frame time bình thường, hoặc âm thanh hoàn hảo nhưng game bị giật do tạo hàng trăm AudioSource trong một frame. DSP buffering, driver và thiết bị phát ảnh hưởng độ trễ thực tế.

### 10.2. Các hiện tượng cần phân biệt

- **Clipping**: tổng tín hiệu vượt mức headroom ở một giai đoạn, có thể méo tiếng. Giảm gain, hạn chế trùng SFX, kiểm mixer; limiter chỉ là mạng bảo vệ cuối, không thay chính sách mix.
- **Masking**: hai âm cùng dải tần che nhau; tăng Voice lên vô hạn không giải quyết bền vững. Duck music/SFX chọn lọc và EQ giúp tăng intelligibility.
- **Virtual voice**: hệ thống không phát một nguồn vì ngân sách real voices; tăng volume toàn bộ không phải giải pháp, cần ưu tiên và quota.
- **Streaming underrun**: dữ liệu/bộ đệm không kịp, gây khoảng trống hoặc drop; kiểm I/O, codec, AudioClip load type, DSP buffer và platform.
- **Latency**: độ trễ từ input đến âm thanh; có thể đến từ gameplay code, queue, DSP buffer, Bluetooth và OS, không phải chỉ kích thước AudioClip.

**Đừng đưa “tổng âm lượng càng to càng tốt” vào tiêu chí QA.** Mức nghe nên nhất quán giữa các nhóm clip, có headroom và hỗ trợ người chơi chỉnh riêng Music/Voice/SFX.

## 11. Ma trận kiểm thử quản lý ưu tiên âm thanh

| ID | Thao tác | Kết quả cần đạt |
| --- | --- | --- |
| **M01** | Vào Menu, vào Level, quay Menu. | Không tạo nhiều nhạc nền cùng lúc hoặc phát lại vô cớ. |
| **M02** | Chuyển exploration → boss bằng crossfade. | Không cắt nhạc giật, không còn nguồn outgoing sau fade. |
| **M03** | Nhấn chuyển track 3 lần nhanh. | Policy ngắt/chọn bài cuối nhất quán, không có 3 bài cùng phát. |
| **M04** | Thử nhạc nối đoạn theo BPM/DSP time. | Không dựa vào Update để canh beat; kiểm nghe trên build. |
| **S01** | Gửi 30 hit SFX trong một frame với pool 12 slot. | Không vượt 12 slot; drop/preempt theo mức quan trọng. |
| **S02** | Ba tiếng cùng clip đang phát, gửi thêm clip tương tự. | Theo `maxSameClip`, không chồng vô hạn. |
| **S03** | Toàn bộ slot Decorative, phát cue Critical. | Cue Critical chiếm slot phù hợp, không làm mất logic combat. |
| **S04** | Nguồn bị virtualize do real voice limit. | `isVirtual`/Profiler xác nhận, cue ưu tiên được phân bổ hợp lý. |
| **S05** | Thử SFX 3D ở gần và xa. | Attenuation đúng, âm ngoài tầm không chiếm ngân sách không cần. |
| **V01** | Bắt đầu thoại khi BGM đang phát. | Duck theo snapshot, subtitle hiện và Voice nghe rõ. |
| **V02** | Thoại QuestCritical ngắt lời Bark. | Bark dừng, subtitle chuyển sang câu đúng. |
| **V03** | Bark đến khi QuestCritical còn phát. | Bark bị từ chối, subtitle cũ không biến mất. |
| **V04** | Skip thoại giữa câu. | Voice Stop, subtitle ẩn và nhạc trở lại mức người chơi chọn. |
| **V05** | Giảm Voice slider về mute. | Subtitle vẫn có thể cung cấp nội dung quan trọng. |
| **P01** | `Time.timeScale=0` và `AudioListener.pause=true`. | Có quy tắc BGM/Voice pause và UI click vẫn phản hồi nếu được phép. |
| **P02** | Chuyển scene/respawn trong lúc đang phát/đang load clip. | Không giữ source/handle thuộc scene cũ, không phát kết quả đến muộn. |
| **P03** | Android/PC, loa/tai nghe/Bluetooth nếu có. | Không clipping, dropout, delay vượt ngưỡng sản phẩm. |
| **P04** | Loop nhạc và thoại từ các codec/load type khác nhau. | Bộ nhớ/DSP CPU/streaming đúng với ngân sách và playback liên tục. |

### Lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| Nhạc phát trùng khi đổi scene | Hai manager persistent hoặc scene tự Play BGM. | Kiểm số MusicDirector/AudioSource, quyền sở hữu scene. |
| Duck nhạc không hoạt động | Volume parameter vừa expose và dùng `SetFloat`, snapshot không điều khiển được. | Tách Music_UserGain / Music_Duck. |
| Voice im lặng dù TrySpeak trả true | Mute, Listener, thiếu clip data, bị virtual, routing sai. | AudioSource.isVirtual, Volume, mixer group, load state. |
| Explosion lấn át thoại | Nhiều SFX one-shot cộng dồn, không duck/limit. | Max simultaneous, maxSameClip, mixer meters. |
| UI click mất tiếng khi pause | `AudioListener.pause` và AudioSource UI không ignoreListenerPause. | Thử chính sách UI source trong Pause. |
| SFX 3D nghe rất nhỏ | Listener xa, max/min distance, rolloff hoặc spatialBlend. | So vị trí Listener/Source và curve attenuation. |
| Nhạc click khi đổi track | Stop/Play đột ngột, clip có điểm nối không sạch. | Crossfade, PlayScheduled, chỉnh biên đầu/cuối clip. |
| Subtitle không tắt sau skip | UI chưa unsubscribe / owner không gọi EndLine. | Cặp event subscribe/unsubscribe và cleanup. |
| Android có dropout dù Editor ổn | Codec/streaming/buffer/device latency. | Build Android, Audio Profiler, load type, sample rate. |
| Memory tăng sau vài scene | Clip/Addressables handle chưa release hoặc manager giữ source cũ. | Track owner, stop trước release, Memory Profiler. |

## 12. Bài thực hành: phòng boss có nhạc, súng và thoại

### Bối cảnh và dữ kiện

Bạn đang làm game hành động Unity 3D (khái niệm tương tự áp dụng cho 2D). Player bước vào `SCN_BossHall` và gặp Boss cùng một NPC đồng đội.

- **Nhạc:** `MUS_Explore` và `MUS_Boss`, mỗi clip dài hơn 60 giây, loop, route qua Music_Duck.
- **SFX:** `SFX_PlayerShot`, `SFX_EnemyShot`, `SFX_Hit`, `SFX_BossWarning`.
- **Thoại:** `VO_Ally_Warning` có phụ đề "Cẩn thận, Boss sắp tấn công!".
- **AudioMixer:** Music_UserGain (exposed), Music_Duck (snapshot), SFX và Voice.
- **Music crossfade:** thử 1,5 giây, tách khỏi DSP music scheduling.
- **SFX pool:** 12 AudioSource; `maxSameClip = 3`, rank Critical/Gameplay/Decorative.
- **Ducking:** Normal 0 dB ở Music_Duck; DuringDialogue giảm Music_Duck **−12 dB** trong 0,15 giây, phục hồi 0,4 giây.
- **Khối sự kiện:** 24 âm thanh hit gần như cùng frame; trong lúc đó `VO_Ally_Warning` được phát.
- **Thiết bị đích:** một máy PC và một thiết bị mobile nếu có. Chưa có số liệu FPS, DSP CPU hoặc latency thực tế; phải thu bằng Profiler.

### Yêu cầu

1. Tạo `MIX_GameAudio` và routing Music/SFX/Voice/UI, xác nhận chỉ **một AudioListener** gameplay active.
2. Tạo Normal/DuringDialogue snapshots sao cho Music_UserGain vẫn do slider điều khiển và ducking không ghi đè giá trị đó.
3. Gắn `MusicDirector` ở Bootstrap, hai AudioSources 2D cùng route Music_Duck; phát Explore rồi chuyển sang Boss bằng 1,5 giây crossfade.
4. Kiểm tra nhấn nút đổi nhạc **liên tiếp ba lần**; không để nhiều bài nhạc không có owner.
5. Tạo 12 child AudioSource trong `SfxVoicePool`; gắn event bắn của Player/Enemy và cảnh báo Boss với mức ưu tiên phù hợp.
6. Gửi 24 hit SFX gần đồng thời; kiểm số tiếng thực sự chấp nhận/bị drop/preempt, kiểm tra không làm thay đổi damage.
7. Phát `VO_Ally_Warning` qua `DialogueAudioPlayer`; liên kết phụ đề UI và kiểm snapshot ducking. Thử `Skip()` giữa câu.
8. Thử mute Voice qua slider: subtitle vẫn mang nội dung nhiệm vụ; kiểm tra khi text/localization đổi nhưng AudioClip chưa sẵn sàng.
9. Đổi `AudioListener.pause` và `Time.timeScale` theo hai ca riêng; quan sát BGM/Voice/UI click, xác nhận policy Pause.
10. Chọn Load Type phù hợp cho nhạc dài, thoại và SFX ngắn; ghi memory, DSP CPU/Streaming CPU, AudioSource real/virtual và latency.
11. Test scene unload/respawn, hai camera additive và Addressables clip load muộn; không để listener trùng hoặc asset handle rò rỉ.
12. Ghi bảng PASS/FAIL các ca M01–P04 ở PC và thiết bị di động, gồm kết quả nghe thực, Profiler và chính sách ưu tiên.

### Tự đối chiếu nhanh

- `AudioSource.priority`: **0 cao nhất, 255 thấp nhất**; không được đảo chiều.
- **Max Real Voices** và **Max Virtual Voices** không giống số slot do `SfxVoicePool` quản lý.
- `PlayOneShot` có thể phát chồng, không tự chặn nhiều tiếng cùng clip.
- Ducking snapshot dùng **Music_Duck không expose**; slider user volume dùng **Music_UserGain exposed**.
- Clip streaming dài giảm áp lực giữ toàn bộ dữ liệu PCM nhưng có chi phí I/O và decode riêng.
- `Time.timeScale = 0` **không tự tạm dừng audio**; phải chủ động chọn chính sách Pause.
- Khi `TryPlay` trả false, gameplay damage/collision vẫn thực thi; subtitle vẫn tồn tại khi Voice mute.
- Bản nhạc chuyển mượt về âm lượng **không có nghĩa** đã chuyển đúng BPM; use DSP scheduling khi cần.
- Kết luận tối ưu chỉ dựa trên số liệu **đã đo trong build**, không dùng dữ kiện giả định làm benchmark.

## 13. Checklist đưa audio manager vào game

- [ ] Một chủ thể MusicDirector, không tạo BGM trùng khi chuyển scene.
- [ ] AudioMixer có bus Music/SFX/Voice/UI và routing chính xác.
- [ ] Âm lượng theo slider được chuyển sang dB và khôi phục settings đã lưu.
- [ ] Snapshot ducking không tranh quyền với parameter exposed của người dùng.
- [ ] Có chính sách chuyển nhạc nhanh, loop, pause và beat-accurate khi cần.
- [ ] SFX có quota, giới hạn cùng clip và mức ưu tiên theo ý nghĩa gameplay.
- [ ] Đã kiểm real/virtual voices và `AudioSource.isVirtual`, không chỉ số nguồn active.
- [ ] Thoại có subtitle, quyền ngắt, skip và fallback text khi thiếu clip.
- [ ] UI audio có chính sách hoạt động khi Pause và AudioListener hợp lệ.
- [ ] AudioClip Load Type, codec, memory và DSP CPU được đo trên thiết bị đích.
- [ ] Mỗi AudioClip/Addressables handle có owner và cleanup sau khi hết người dùng.
- [ ] Scene Additive không để hai listener hoặc giữ âm từ scene đã dỡ.
- [ ] Không clipping, masking quá mức hay mất cảnh báo quan trọng khi combat đông.
- [ ] Có bảng kết quả PC/mobile, DSP/Streaming CPU, Audio memory và phản hồi người nghe.

## 14. Kết luận và tài liệu tham khảo

Để quản lý âm thanh dễ mở rộng, hãy tách **ai yêu cầu phát**, **loại âm thanh**, **mixer bus**, **độ ưu tiên**, **quyền ngắt** và **vòng đời clip/source**. Nhạc nền cần transition có chủ sở hữu; SFX cần quota tránh chen lấn; thoại cần rõ và gắn với phụ đề; AudioMixer phải tôn trọng tùy chọn của người chơi. Cuối cùng, dùng Profiler và nghe kiểm thử trên thiết bị thật để xác nhận không có drop/clipping và các cue quan trọng vẫn được nhận ra.

**Tài liệu Unity chính thức:**

1. Unity, [AudioSource](https://docs.unity3d.com/ScriptReference/AudioSource.html): Play, Stop, loop, spatialBlend, mixer output.
2. Unity, [AudioSource.priority](https://docs.unity3d.com/ScriptReference/AudioSource-priority.html): thang 0–255, real/virtual voice behavior.
3. Unity, [AudioSource.isVirtual](https://docs.unity3d.com/ScriptReference/AudioSource-isVirtual.html): trạng thái bị virtualize.
4. Unity, [AudioSource.PlayOneShot](https://docs.unity3d.com/ScriptReference/AudioSource.PlayOneShot.html): phát chồng one-shot và volumeScale.
5. Unity, [Audio.AudioMixer.SetFloat](https://docs.unity3d.com/ScriptReference/Audio.AudioMixer.SetFloat.html): exposed parameters, thời điểm gọi, snapshot override.
6. Unity, [AudioMixerSnapshot.TransitionTo](https://docs.unity3d.com/6000.0/ScriptReference/Audio.AudioMixerSnapshot.TransitionTo.html): chuyển trạng thái mixer.
7. Unity, [AudioSource.PlayScheduled](https://docs.unity3d.com/ScriptReference/AudioSource.PlayScheduled.html) và [AudioSettings.dspTime](https://docs.unity3d.com/ScriptReference/AudioSettings-dspTime.html): lên lịch theo thời gian DSP.
8. Unity, [AudioClipLoadType](https://docs.unity3d.com/ScriptReference/AudioClipLoadType.html) và [AudioClip](https://docs.unity3d.com/Manual/class-AudioClip.html): Decompress, Compressed, Streaming.
9. Unity, [AudioListener.pause](https://docs.unity3d.com/ScriptReference/AudioListener-pause.html) và [AudioSource.ignoreListenerPause](https://docs.unity3d.com/ScriptReference/AudioSource-ignoreListenerPause.html): pause policy.
10. Unity, [Audio Profiler](https://docs.unity3d.com/Manual/ProfilerAudio.html) và [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): DSP CPU, Streaming CPU, voices và memory.
11. Unity Addressables, [Memory management](https://docs.unity.cn/Packages/com.unity.addressables%401.21/manual/MemoryManagement.html): vòng đời asset và release handle.

> Các số thứ tự rank, quota, mức dB và thời gian fade trong bài là **giá trị học tập đề xuất**. API, AudioMixer effect, platform codec và audio latency phụ thuộc phiên bản Unity/thiết bị. Mã C# cần được biên dịch và thử với AudioClip, Mixer/Scene thực; Content QA chuyên môn sâu thuộc STEP 6.
