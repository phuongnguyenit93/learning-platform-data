# Sử dụng snapshot và chuyển trạng thái âm thanh

> **Chương:** Âm thanh  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **AudioSource**, **AudioMixer**, **AudioMixerGroup** và **AudioMixerSnapshot**; hiểu snapshot lưu **trạng thái phối âm**, không lưu tiến độ phát của clip.
2. Tạo các snapshot `Explore`, `Combat`, `Dialogue`, `Paused` và cấu hình mức âm lượng/effect khác nhau theo trạng thái gameplay.
3. Dùng `AudioMixerSnapshot.TransitionTo` và `AudioMixer.TransitionToSnapshots` đúng vai trò, chọn thời gian chuyển hợp lý và tránh gọi chuyển liên tục trong mỗi frame.
4. Tách **quyết định trạng thái** khỏi **cách phát âm thanh**; xử lý ưu tiên `Paused > Dialogue > Combat > Explore`, bao gồm việc khôi phục trạng thái khi bỏ pause.
5. Phân biệt snapshot với **tham số đã Expose** dùng cho thanh âm lượng người chơi; không để hai hệ cùng tranh quyền điều khiển một fader.
6. Đồng bộ nhạc nền, SFX, thoại và UI với sự kiện gameplay, kể cả `Time.timeScale = 0`, chuyển scene và việc tải AudioClip.
7. Thực hành, kiểm thử logic trạng thái và đo CPU/voice count/memory trên bản build thiết bị đích.

## 1. Vấn đề: trạng thái gameplay cần một bản phối âm thanh mới

Một trò chơi hành động Unity thường có những khoảnh khắc âm thanh rất khác nhau. Khi thám hiểm, nhạc nền nhẹ và tiếng môi trường rõ. Khi phát hiện kẻ địch, nhạc chiến đấu tăng, hiệu ứng đòn đánh nổi bật. Khi nhân vật nói chuyện, nhạc và tiếng môi trường giảm để ưu tiên giọng nói. Khi mở menu Pause, nhạc nhỏ đi nhưng tiếng bấm nút vẫn phải nghe được.

Nếu mỗi script tự chỉnh `AudioSource.volume` thì những thay đổi dễ chồng chéo: AI hạ nhạc khi vào hội thoại trong khi menu Pause cũng hạ nhạc; khi đóng menu, script Pause trả volume về 1 rồi vô tình che mất quy tắc hội thoại.

**Audio Mixer Snapshot** giải quyết phần **phối âm**: ta lưu một bộ giá trị của mixer cho từng hoàn cảnh và yêu cầu Unity chuyển dần giữa chúng. Còn **gameplay state manager** quyết định snapshot nào đang được chọn.

```mermaid
flowchart LR
    E[Combat / Dialogue / Pause events] --> R[Giải quyết ưu tiên state]
    R --> D[AudioSnapshotDirector]
    D -->|TransitionTo| S[AudioMixerSnapshot]
    A[AudioSources: clip đang phát] --> G[AudioMixerGroups]
    S -->|Mức gain / effect / send| G
    G --> O[AudioListener / Output]
    U[User Volume Settings] -->|Exposed parameter riêng| G
```

### Bốn khái niệm cần phân biệt

| Khái niệm | Chịu trách nhiệm | Không tự thực hiện |
| --- | --- | --- |
| **AudioSource** | Phát một `AudioClip`, loop, pitch, vị trí 2D/3D, thời điểm phát. | Không quyết định toàn bộ bản phối game khi nhiều source hoạt động. |
| **AudioMixer** | Cấu trúc các group và effect, đường đi tín hiệu, các snapshot. | Không tự hiểu nhân vật đang chiến đấu hay người chơi mở menu. |
| **AudioMixerGroup** | Nhận âm thanh từ các AudioSource rồi áp attenuation, effect, routing. | Không tự chọn clip nhạc nào cần bắt đầu/dừng. |
| **AudioMixerSnapshot** | Ghi lại các giá trị mixer có thể snapshot và chuyển dần tới bộ giá trị ấy. | Không lưu vị trí playback, không tự play/stop clip, không thay mã gameplay. |

Một snapshot `Combat` có thể tăng gain nhóm nhạc chiến đấu trong khi giảm nhạc thám hiểm, **nhưng cả hai AudioSource phải thực sự đang phát** nếu muốn nghe một crossfade liên tục. Nếu nhạc chiến đấu chưa chạy hoặc chưa được đồng bộ, chỉ chuyển snapshot không sinh ra bài nhạc mới.

## 2. Thiết kế cây Audio Mixer theo trách nhiệm

Trong Unity, tạo một **Audio Mixer** (ví dụ `MainMixer.mixer`) và mở **Audio Mixer window**. Tạo các group con như sau:

```text
Master                         ← giới hạn chung và user master volume
├─ Music                       ← user music volume
│  ├─ ExploreMusic             ← snapshot thay gain nhạc khám phá
│  └─ CombatMusic              ← snapshot thay gain nhạc chiến đấu
├─ SFX                         ← user SFX volume
│  └─ SFXState                ← snapshot thay gain hiệu ứng
├─ Dialogue                    ← user voice volume (nếu có)
│  └─ DialogueState           ← snapshot thay gain lời thoại
├─ Ambience                    ← user ambience volume (nếu có)
│  └─ AmbienceState           ← snapshot thay gain môi trường
└─ UI                          ← user UI volume (nếu có)
   └─ UIState                 ← snapshot thay gain tiếng nút bấm
```

Trên từng **AudioSource**, gán `Output`/`Output Audio Mixer Group` đúng đích: AudioSource nhạc thám hiểm vào `ExploreMusic`; nhạc chiến đấu vào `CombatMusic`; tiếng kiếm vào `SFXState`; thoại vào `DialogueState`; âm thanh nút bấm vào `UIState`. Nếu quên routing, source có thể phát trực tiếp tới output hoặc group khác và **không chịu điều chỉnh của snapshot như mong đợi**.

### Một bảng giá trị minh họa

Các mức sau là **attenuation của group** được lưu trong từng snapshot, đơn vị **dB**; đây là dữ liệu bài tập, không phải mức bắt buộc cho mọi thể loại game:

| Group | `Explore` | `Combat` | `Dialogue` | `Paused` |
| --- | ---: | ---: | ---: | ---: |
| `ExploreMusic` | **0 dB** | **-18 dB** | **-16 dB** | **-24 dB** |
| `CombatMusic` | **-80 dB** | **0 dB** | **-16 dB** | **-24 dB** |
| `SFXState` | **0 dB** | **0 dB** | **-12 dB** | **-30 dB** |
| `DialogueState` | **0 dB** | **0 dB** | **0 dB** | **-12 dB** |
| `AmbienceState` | **-6 dB** | **-12 dB** | **-18 dB** | **-30 dB** |
| `UIState` | **0 dB** | **0 dB** | **0 dB** | **0 dB** |

**dB không phải phần trăm:** attenuation 0 dB nghĩa là không giảm biên độ ở fader đó; -6 dB tương đương biên độ xấp xỉ 0,5, -20 dB xấp xỉ 0,1. Mức -80 dB thường được dùng làm gần như im lặng trong fader mixer, nhưng không đồng nghĩa `AudioSource.Stop()` hay giải phóng bộ nhớ/voice.

Ví dụ `UI` giữ ở 0 dB trong `Paused` để người chơi vẫn nghe click. Nhóm `Dialogue` giảm tới -12 dB khi pause là **quy ước của tình huống**; nếu menu Pause xuất hiện trong cutscene có thoại bắt buộc thì cần chính sách khác.

### Phân biệt tuyến volume người dùng và tuyến snapshot

Trong cây trên, **người chơi** có thể chỉnh volume của group cha `Music`/`SFX`/`Master`, còn **snapshot** điều chỉnh các group con `ExploreMusic`, `CombatMusic`, `SFXState`, `DialogueState`, `AmbienceState`, `UIState`. Như vậy người chơi đặt nhạc nền nhỏ vẫn giữ thiết lập đó khi chuyển từ Explore sang Combat.

Đừng vừa **Expose** attenuation của `ExploreMusic` để điều chỉnh qua `AudioMixer.SetFloat` vừa trông chờ snapshot luôn ghi đè đúng fader ấy. Các parameter đã Expose chịu cơ chế điều khiển runtime riêng; xem quy tắc ở mục 7.

## 3. Tạo Audio Mixer Snapshot trong Editor

Quy trình thao tác theo Unity phổ biến (vị trí nút có thể khác theo phiên bản Editor):

1. Trong Project, tạo asset **Audio Mixer**, ví dụ `MainMixer`.
2. Mở mixer và tạo cây group `Music`, `ExploreMusic`, `CombatMusic`, `SFX`, `Dialogue`, `Ambience`, `UI`.
3. Tạo các snapshot có tên nhất quán: **`Explore`**, **`Combat`**, **`Dialogue`**, **`Paused`**.
4. **Chọn snapshot** muốn chỉnh trong vùng Snapshots, sau đó thay các **group attenuation** thuộc group con và các effect như Lowpass/Send theo bảng. Chuyển qua lại từng snapshot để chắc chắn các giá trị đã được lưu riêng.
5. Chọn `Explore` làm trạng thái khởi đầu trong cấu hình mixer khi phiên bản hỗ trợ, đồng thời để controller áp snapshot ban đầu khi chạy để tránh phụ thuộc vào trạng thái trước đó trong Editor.
6. Gán `AudioSource.outputAudioMixerGroup` cho prefab/scene tương ứng. Test **Play** với ít nhất một clip đang loop cho từng nhóm nhạc.

**Kiểm tra khi tạo snapshot:** nếu ở trạng thái `Explore` bạn chỉ đổi `AudioSource.volume` của một nhân vật trong Inspector, thay đổi đó **không trở thành thông số mixer lưu trong snapshot**. Phải thay thuộc tính thuộc Audio Mixer group/effect mà snapshot quản lý.

### Snapshot còn điều khiển effect nào?

Trong Audio Mixer, group có thể có hiệu ứng như **low-pass filter**, **high-pass**, **echo**, **reverb**, send/receive và các mức trộn tương ứng theo tính năng của phiên bản. Ví dụ khi nhân vật rơi xuống nước, một snapshot `Underwater` có thể giảm cutoff của low-pass trên nhóm SFX và hạ ambience, tạo cảm giác âm thanh bị lọc.

**Cần nhớ giới hạn:** snapshot có thể lưu giá trị của hiệu ứng thuộc mixer, **không** trực tiếp thay toàn bộ cấu hình trên từng `AudioSource`, và một low-pass đặt riêng trên AudioSource có cách quản lý khác. Những effect/parameter đã Expose cho script cũng cần quy tắc điều khiển riêng.

## 4. `TransitionTo`: chuyển đến một snapshot theo thời gian

API đơn giản nhất:

```csharp
using UnityEngine;
using UnityEngine.Audio;

public sealed class OneShotMixerTransition : MonoBehaviour
{
    [SerializeField] private AudioMixerSnapshot combatSnapshot;

    public void EnterCombat()
    {
        if (combatSnapshot != null)
            combatSnapshot.TransitionTo(0.75f); // 0,75 giây
    }
}
```

`AudioMixerSnapshot.TransitionTo(timeToReach)` yêu cầu Audio Mixer chuyển dần các thông số đang do snapshot quản lý sang đích. `timeToReach = 0` phù hợp đồng bộ trạng thái khởi đầu hoặc trường hợp phải đổi tức thời; khoảng 0,2–1,5 giây thường tiện để **thử nghiệm**, nhưng thời gian thực tế phụ thuộc loại nhạc, sự kiện và trải nghiệm mong muốn.

**Không gọi `TransitionTo` cùng một mục tiêu liên tục trong `Update()`.** Mỗi lần gọi lại có thể làm khởi động hoặc thay đổi quá trình chuyển đích, gây kết quả khó dự đoán. Thay vào đó, **chỉ yêu cầu chuyển khi trạng thái mục tiêu thật sự đổi**.

### Khi nào snapshot không đủ?

- **Chuyển bài nhạc:** phải cho `AudioSource` phát clip phù hợp, hoặc tạo hệ playlist/nhạc theo layer. Snapshot chỉ quyết định mức nghe và effect.
- **Nhạc theo nhịp:** nếu hai layer phải đồng bộ beat/bar, quản lý playback bằng audio DSP timeline (`AudioSettings.dspTime`, `AudioSource.PlayScheduled`) hoặc hệ nhạc động riêng; `TransitionTo(0.75)` **không tự canh nhịp**.
- **Điều chỉnh âm lượng trong Settings:** phải giữ lựa chọn người dùng nhất quán khi snapshot đổi; xem mục 7.
- **Lỗi âm thanh do source quá xa trong game 3D:** mixer không thay thế `AudioSource.spatialBlend`, min/max distance, rolloff hoặc vị trí AudioListener.

## 5. Bộ điều phối trạng thái: ưu tiên và khôi phục đúng sau Pause

Một trò chơi có thể đồng thời đang chiến đấu, mở hội thoại và bị pause. Không thể chỉ ghi nhớ “snapshot trước khi Pause” theo một biến nếu gameplay cho phép thay đổi điều kiện trong lúc menu đang mở. Cần lưu các **điều kiện đang hoạt động** và mỗi lần tính lại trạng thái có ưu tiên.

Ví dụ quy tắc:

```text
Paused > Dialogue > Combat > Explore
```

Tạo file **`SoundscapeRules.cs`** chứa phép lựa chọn thuần C#, dễ kiểm thử:

```csharp
public enum SoundscapeMode
{
    Explore,
    Combat,
    Dialogue,
    Paused
}

public static class SoundscapeRules
{
    public static SoundscapeMode Resolve(
        bool combatActive, bool dialogueActive, bool paused)
    {
        if (paused) return SoundscapeMode.Paused;
        if (dialogueActive) return SoundscapeMode.Dialogue;
        if (combatActive) return SoundscapeMode.Combat;
        return SoundscapeMode.Explore;
    }
}
```

Tạo file **`AudioSnapshotDirector.cs`** và gắn vào một GameObject điều phối. Gán **bốn AudioMixerSnapshot thuộc cùng AudioMixer** bằng Inspector:

```csharp
using UnityEngine;
using UnityEngine.Audio;

[DisallowMultipleComponent]
public sealed class AudioSnapshotDirector : MonoBehaviour
{
    [Header("Snapshots from the same AudioMixer")]
    [SerializeField] private AudioMixerSnapshot exploreSnapshot;
    [SerializeField] private AudioMixerSnapshot combatSnapshot;
    [SerializeField] private AudioMixerSnapshot dialogueSnapshot;
    [SerializeField] private AudioMixerSnapshot pausedSnapshot;

    [Header("Transition times (seconds)")]
    [SerializeField, Min(0f)] private float combatFade = 0.7f;
    [SerializeField, Min(0f)] private float exploreFade = 1.2f;
    [SerializeField, Min(0f)] private float dialogueFade = 0.4f;
    [SerializeField, Min(0f)] private float pauseFade = 0.2f;

    private bool combatActive;
    private bool dialogueActive;
    private bool paused;
    private bool hasApplied;
    private SoundscapeMode appliedMode;

    public SoundscapeMode CurrentMode =>
        SoundscapeRules.Resolve(combatActive, dialogueActive, paused);

    private void OnEnable()
    {
        // Khởi tạo trạng thái khi manager bật, không phụ thuộc
        // snapshot đã chọn lúc chỉnh Mixer trong Editor.
        hasApplied = false;
        ApplyMode();
    }

    public void SetCombatActive(bool active)
    {
        if (combatActive == active) return;
        combatActive = active;
        if (isActiveAndEnabled) ApplyMode();
    }

    public void SetDialogueActive(bool active)
    {
        if (dialogueActive == active) return;
        dialogueActive = active;
        if (isActiveAndEnabled) ApplyMode();
    }

    public void SetPaused(bool active)
    {
        if (paused == active) return;
        paused = active;
        if (isActiveAndEnabled) ApplyMode();
    }

    // Tiện gọi từ UI Button hoặc một UnityEvent không tham số.
    public void EnterCombat() => SetCombatActive(true);
    public void ExitCombat() => SetCombatActive(false);
    public void BeginDialogue() => SetDialogueActive(true);
    public void EndDialogue() => SetDialogueActive(false);
    public void PauseAudio() => SetPaused(true);
    public void ResumeAudio() => SetPaused(false);

    private void ApplyMode()
    {
        SoundscapeMode targetMode = CurrentMode;
        if (hasApplied && targetMode == appliedMode)
            return; // Không liên tục yêu cầu chuyển khi không đổi.

        AudioMixerSnapshot targetSnapshot =
            GetSnapshot(targetMode);
        if (targetSnapshot == null)
        {
            Debug.LogError(
                $"Thiếu snapshot cho mode {targetMode}.", this);
            return;
        }

        float seconds = hasApplied
            ? GetFadeTime(targetMode)
            : 0f; // Lần đầu: áp ngay trạng thái nhất quán.

        targetSnapshot.TransitionTo(seconds);
        appliedMode = targetMode;
        hasApplied = true;
    }

    private AudioMixerSnapshot GetSnapshot(SoundscapeMode mode)
    {
        switch (mode)
        {
            case SoundscapeMode.Paused: return pausedSnapshot;
            case SoundscapeMode.Dialogue: return dialogueSnapshot;
            case SoundscapeMode.Combat: return combatSnapshot;
            default: return exploreSnapshot;
        }
    }

    private float GetFadeTime(SoundscapeMode mode)
    {
        switch (mode)
        {
            case SoundscapeMode.Paused: return pauseFade;
            case SoundscapeMode.Dialogue: return dialogueFade;
            case SoundscapeMode.Combat: return combatFade;
            default: return exploreFade;
        }
    }
}
```

### Diễn tiến đúng khi các trạng thái chồng nhau

| Sự kiện theo thứ tự | Điều kiện đang bật | Snapshot cần nghe |
| --- | --- | --- |
| Vào màn chơi | Không có điều kiện đặc biệt | `Explore` |
| AI nhìn thấy Player | `combatActive = true` | `Combat` |
| NPC bắt đầu hội thoại giữa combat | Combat + Dialogue | `Dialogue` |
| Người chơi mở Pause | Combat + Dialogue + Pause | `Paused` |
| Đóng Pause, thoại chưa kết thúc | Combat + Dialogue | `Dialogue` |
| Kết thúc thoại, AI vẫn đuổi theo | Combat | `Combat` |
| Không còn kẻ địch | Không có điều kiện đặc biệt | `Explore` |

Đây là **một chuỗi trạng thái liên tiếp**, không phải các test riêng lẻ. Điều quan trọng là manager vẫn nhớ các **cờ gameplay** dưới mức ưu tiên hiện tại; ví dụ tắt Pause không mặc định trả về Explore nếu vẫn đang chiến đấu.

**Quyền sở hữu:** gameplay chỉ gọi `SetCombatActive`/`SetDialogueActive`/`SetPaused`. Chỉ có **một AudioSnapshotDirector đang điều khiển một mixer tại một thời điểm**. Nếu menu, NPC và AI có manager riêng cùng chuyển snapshot trên mixer ấy, chúng lại tranh quyền giống vấn đề ban đầu.

**Giới hạn demo:** các cờ `combatActive`, `dialogueActive` là boolean. Nếu có nhiều enemy encounter hoặc nhiều NPC hội thoại độc lập, một nguồn kết thúc không nên tự đặt `false` khi nguồn khác vẫn còn. Khi dự án mở rộng, nên quản lý **request theo token/owner hoặc bộ đếm** trong gameplay coordinator rồi chuyển trạng thái tổng hợp cho director. Không dùng `OnTriggerExit` của một vùng để tự hủy Combat do vùng khác đang kích hoạt.

## 6. Chuyển giữa hai snapshot với trọng số

Khi cần pha **một phần trạng thái khám phá và một phần căng thẳng**, Unity cung cấp:

```csharp
mixer.TransitionToSnapshots(
    new[] { exploreSnapshot, combatSnapshot },
    new[] { 0.7f, 0.3f },
    1.0f);
```

Ở đây các snapshot thuộc **cùng một AudioMixer**, trọng số không âm và cộng lại thành **1**: 70% trạng thái Explore, 30% trạng thái Combat theo cơ chế blend của mixer; chuyển tới đích trong **1 giây**. Đây là **pha các tham số mixer**, không đồng nghĩa tuyến tính 70% **độ lớn âm thanh chủ quan** hoặc 70% số clip.

Nếu muốn viết controller riêng điều khiển tension theo dữ liệu AI, có thể dùng mẫu **`AudioTensionBlend.cs`**. Đây là **phương án thay thế** cho `AudioSnapshotDirector` trên cùng mixer; **không chạy hai script cùng tranh quyền snapshot**.

```csharp
using UnityEngine;
using UnityEngine.Audio;

public sealed class AudioTensionBlend : MonoBehaviour
{
    [SerializeField] private AudioMixer mixer;
    [SerializeField] private AudioMixerSnapshot exploreSnapshot;
    [SerializeField] private AudioMixerSnapshot combatSnapshot;
    [SerializeField, Range(0f, 1f)] private float initialTension;
    [SerializeField, Min(0f)] private float fadeSeconds = 0.6f;
    [SerializeField, Range(0.001f, 0.2f)]
    private float minChange = 0.05f;

    private AudioMixerSnapshot[] snapshots;
    private readonly float[] weights = new float[2];
    private float lastApplied = -1f;

    private void Awake()
    {
        snapshots = new[] { exploreSnapshot, combatSnapshot };
    }

    private void OnEnable()
    {
        lastApplied = -1f;
        SetTension01(initialTension);
    }

    // Gọi khi AI/gameplay đổi mức căng thẳng,
    // không gọi lại mỗi frame với giá trị gần như không đổi.
    public void SetTension01(float value)
    {
        if (mixer == null ||
            exploreSnapshot == null ||
            combatSnapshot == null)
            return;

        float tension = Mathf.Clamp01(value);
        if (lastApplied >= 0f &&
            Mathf.Abs(tension - lastApplied) < minChange)
            return;

        weights[0] = 1f - tension;
        weights[1] = tension;
        mixer.TransitionToSnapshots(
            snapshots, weights,
            lastApplied < 0f ? 0f : fadeSeconds);
        lastApplied = tension;
    }
}
```

**Cách dùng:** giả sử AI chỉ phát dữ kiện khi mức nguy hiểm thay đổi đáng kể, gọi `SetTension01(0f)`, `SetTension01(0.35f)`, rồi `SetTension01(1f)`. Trọng số lần lượt `(1,0)`, `(0.65,0.35)`, `(0,1)`. Không phát lệnh vô hạn trong `Update` vì đã có một quá trình nội suy của Audio Mixer; `minChange` là ngưỡng lọc **đối với sự kiện input mới**, không phải giá trị smoothing bên trong.

**Lưu ý về `Awake`:** ví dụ khởi tạo `snapshots` từ các reference đã gán trong Inspector. Nếu thay `exploreSnapshot`/`combatSnapshot` **sau khi Awake** bằng hệ tải nội dung, phải cập nhật lại mảng snapshot và kiểm tra chúng thuộc mixer tương ứng trước khi blend.

### Lựa chọn nào phù hợp?

| Nhu cầu | Cách đơn giản |
| --- | --- |
| Game có trạng thái rời rạc Explore/Combat/Dialogue/Paused | `AudioSnapshotDirector` + `TransitionTo`. |
| Muốn trộn mức tension theo nguy hiểm với một trục liên tục | `AudioTensionBlend` + `TransitionToSnapshots`. |
| Vừa cần nhiều trục độc lập (tension, dưới nước, pause, cắt cảnh) | Thiết kế pipeline các group/effect, tham số độc lập và coordinator; tránh nhân mọi tổ hợp thành hàng chục snapshot khó quản lý. |

## 7. Thanh âm lượng người chơi: Exposed Parameters khác Snapshot

Một thanh Settings tên **Music Volume** không nên bị đặt lại 100% khi player vào Combat hoặc Resume. Cách dễ kiểm soát là:

1. Ở Mixer, dùng group cha **`Music`** cho âm lượng nhạc người dùng. Group con `ExploreMusic`/`CombatMusic` dùng fader cho các snapshot.
2. Trong Audio Mixer window, chọn **fader Attenuation của group cha `Music`** và **Expose** nó. Đặt tên tham số duy nhất, ví dụ `UserMusicDb` trong **Exposed Parameters**.
3. Script Settings ghi `UserMusicDb` bằng `AudioMixer.SetFloat`, còn `AudioSnapshotDirector` chỉ chuyển fader/effect do snapshots sở hữu ở group con.
4. Lưu/khôi phục giá trị Settings theo hệ lưu cấu hình của game; người chơi đổi scene hoặc chuyển snapshot không được mất lựa chọn cá nhân.

### Tại sao thanh 0–1 không gán thẳng thành dB?

Một `Slider` thường có giá trị chuẩn hóa 0–1. Đơn vị fader Audio Mixer là **decibel**:

\[
\mathrm{dB}=20\log_{10}(v)
\]

với \(v\) là **hệ số biên độ** dương. `log10(0)` không hữu hạn nên mức 0 cần một ngưỡng gần như mute, ví dụ **-80 dB**. Công thức này chủ yếu dùng cho ánh xạ slider **biên độ**, không khẳng định mức âm lượng nghe chủ quan biến đổi tuyến tính.

Tạo **`AudioVolumeMath.cs`**:

```csharp
using UnityEngine;

public static class AudioVolumeMath
{
    public static float Linear01ToDb(float normalized)
    {
        float v = Mathf.Clamp01(normalized);
        if (float.IsNaN(v) || v <= 0.0001f)
            return -80f;

        return 20f * Mathf.Log10(v);
    }
}
```

Tạo **`UserMusicVolume.cs`** và gán AudioMixer chứa Exposed Parameter `UserMusicDb`:

```csharp
using UnityEngine;
using UnityEngine.Audio;

public sealed class UserMusicVolume : MonoBehaviour
{
    [SerializeField] private AudioMixer mixer;
    [SerializeField] private string exposedParameter = "UserMusicDb";
    [SerializeField, Range(0f, 1f)]
    private float initialVolume01 = 1f;

    private void Start()
    {
        // Với sản phẩm thật: đọc Settings đã lưu trước khi áp.
        SetMusicVolume01(initialVolume01);
    }

    // Kéo vào Slider > On Value Changed (float).
    public void SetMusicVolume01(float value01)
    {
        if (mixer == null ||
            string.IsNullOrEmpty(exposedParameter))
            return;

        float dB = AudioVolumeMath.Linear01ToDb(value01);
        if (!mixer.SetFloat(exposedParameter, dB))
            Debug.LogWarning(
                $"Không tìm thấy exposed parameter: {exposedParameter}",
                this);
    }
}
```

| Slider chuẩn hóa | dB gần đúng | Biên độ so với 1.0 |
| ---: | ---: | ---: |
| **1.0** | **0 dB** | 100% |
| **0.5** | **-6.02 dB** | 50% |
| **0.1** | **-20 dB** | 10% |
| **0** | **-80 dB** theo quy tắc mute mẫu | Gần như im lặng trên fader |

**Quan trọng:** `SetFloat` hoạt động với **Exposed Parameter đúng tên**, thường nên áp ở **Start hoặc sau khi Mixer đã khởi tạo**, không dựa vào cấu hình runtime quá sớm trong `Awake`/`OnEnable`. Nếu script trả `false`, kiểm tra tên expose và reference AudioMixer, **không** coi đây là lỗi snapshot. Theo cơ chế Unity, parameter đã bị script ghi qua `SetFloat` sẽ không còn do snapshot điều khiển như trước; nếu cần trả quyền cho snapshot, dùng `AudioMixer.ClearFloat` với đúng tên và chính sách rõ ràng.

**Không nhân hai lần volume:** nếu user volume ở group cha `Music` và snapshot giảm `ExploreMusic` -18 dB, mức cuối chịu **cả hai** fader. Đây là đúng mục đích: user volume là sở thích, snapshot là hoàn cảnh gameplay. Nhưng không nên vừa giảm volume trên `AudioSource` vì Pause vừa giảm group theo snapshot một cách vô tình, trừ khi bạn cố tình tạo hiệu ứng lớp.

## 8. Pause, nhạc nhiều layer và chuyển scene

### Pause không tự động dừng audio

`Time.timeScale = 0` làm dừng hoặc chậm nhiều hệ thống **thời gian gameplay**, nhưng **không tương đương** với `AudioListener.pause = true`. Trong game menu Pause, ta thường muốn vẫn có tiếng UI click và âm nhạc nền được hạ bằng snapshot.

Một **PauseManager** có quyền sở hữu trạng thái tạm dừng có thể phối hợp:

```csharp
// Trích trong PauseManager hiện có; không phải một file độc lập.
// audioDirector: reference tới AudioSnapshotDirector.
public void ApplyPause(bool isPaused)
{
    Time.timeScale = isPaused ? 0f : 1f;
    audioDirector.SetPaused(isPaused);
}
```

Với cách này, hệ audio có thể chuyển snapshot trong thời gian thực thi của mixer ngay cả khi gameplay ở `timeScale = 0`, tùy trạng thái thiết bị/audio engine. **Không** bật đồng thời `AudioListener.pause = true` nếu yêu cầu tiếng menu, vì cơ chế listener pause có thể làm ngừng cả những AudioSource và đồng hồ DSP trừ các nguồn được cấu hình ngoại lệ. `AudioSource.ignoreListenerPause` có thể được dùng có chọn lọc, nhưng phải kiểm tra trên nền tảng đích.

**Trách nhiệm tách biệt:** `AudioSnapshotDirector.SetPaused` **chỉ đổi bản phối**, không tự thay `Time.timeScale`. Khi menu đóng, PauseManager trả `timeScale` về giá trị phù hợp theo toàn hệ thống (không mặc định 1 nếu game còn slow motion hoặc pause từ nguồn khác).

### Nhạc Explore và Combat phải tồn tại để crossfade

Trong demo, đặt hai AudioSource 2D loop riêng, một vào `ExploreMusic`, một vào `CombatMusic`. Nếu cần chuyển mượt từ hai lớp nhạc:

- Bắt đầu hai source theo một **mốc playback/DSP** chung nếu nhạc được thiết kế cùng tempo và điểm vào.
- Dùng snapshot điều khiển gain các group để layer Combat dần hiện lên và Explore giảm xuống.
- Đừng bắt đầu lại bài nhạc từ giây 0 mỗi lần đổi mode, trừ khi đó là ý đồ âm nhạc; snapshot **không đồng bộ nhịp** thay cho AudioSource.
- Nếu track bị mute bằng -80 dB nhưng vẫn đang phát, decoder/mixer và memory vẫn có thể tốn tài nguyên. Với game có nhiều layer, cần có cơ chế start/stop/schedule dựa trên yêu cầu và đo thực tế.

Để canh nhịp chính xác hơn, các API như `AudioSource.PlayScheduled(AudioSettings.dspTime + leadTime)` có thể dùng trong một hệ nhạc động chuyên biệt. Đây là **lớp quản lý playback**, khác với việc AudioMixer nội suy volume.

### Chuyển scene và prefab

| Tình huống | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Chuyển từ scene menu sang scene gameplay | Có hai manager đổi snapshot cùng mixer. | Một `AudioSnapshotDirector` có quyền sở hữu rõ, hoặc handoff trước khi scene cũ bị unload. |
| Dùng `DontDestroyOnLoad` cho nhạc | Load scene mới lại tạo thêm AudioSource loop. | Giữ một audio service persistent hoặc quản lý kiểm tra instance theo kiến trúc; không tự phát trùng track. |
| Prefab Enemy có AudioSource riêng | Quên gán output group hoặc spawn nhiều source rất lớn. | Chọn mixer group trên prefab, giới hạn voice và vòng đời object. |
| Dùng Addressables tải AudioClip | Clip đã load nhưng handle được release khi source còn dùng. | Đảm bảo asset được giữ trong suốt vòng đời playback; release theo cơ chế tải đúng lúc. |
| Game lưu Settings | Volume người chơi reset khi chuyển scene hoặc launch lại. | Lưu normalized volume và áp vào exposed parameter sau khởi tạo Mixer. |
| App mất focus, bị tạm ngừng | Audio có thể bị hệ điều hành tạm dừng hoặc giảm ưu tiên. | Thử `OnApplicationPause`, chính sách resume và các tình huống audio focus trên thiết bị. |

**Đừng dùng `AudioMixerSnapshot` để mô hình hóa mọi thứ.** Nếu mỗi phòng có trạng thái dưới nước/trên bờ, combat/không combat, pause/không pause, sẽ có hàng chục tổ hợp snapshot nếu nhân tất cả chiều trạng thái với nhau. Khi dự án phức tạp, tách các **bus/effect độc lập** và một bộ quy tắc trạng thái trung tâm thay vì tạo snapshot cho mọi phép kết hợp.

## 9. Kiểm thử phần quyết định trạng thái và ánh xạ dB

Hàm `SoundscapeRules.Resolve` và `AudioVolumeMath.Linear01ToDb` **không cần Audio Mixer chạy** để tính ra kết quả. Kiểm thử chúng bằng **Unity Test Framework — Edit Mode** trước, rồi dùng scene để kiểm thử transition thực tế.

Tạo file **`SoundscapeRulesTests.cs`** trong test assembly có tham chiếu mã gameplay:

```csharp
using NUnit.Framework;

public sealed class SoundscapeRulesTests
{
    [TestCase(false, false, false, SoundscapeMode.Explore)]
    [TestCase(true,  false, false, SoundscapeMode.Combat)]
    [TestCase(true,  true,  false, SoundscapeMode.Dialogue)]
    [TestCase(true,  true,  true,  SoundscapeMode.Paused)]
    [TestCase(true,  false, true,  SoundscapeMode.Paused)]
    [TestCase(false, true,  false, SoundscapeMode.Dialogue)]
    public void HighestPriorityStateWins(
        bool combat, bool dialogue, bool paused,
        SoundscapeMode expected)
    {
        Assert.AreEqual(
            expected,
            SoundscapeRules.Resolve(combat, dialogue, paused));
    }

    [Test]
    public void MusicVolumeMapping_UsesDecibels()
    {
        Assert.That(
            AudioVolumeMath.Linear01ToDb(1f),
            Is.EqualTo(0f).Within(0.01f));
        Assert.That(
            AudioVolumeMath.Linear01ToDb(0.5f),
            Is.EqualTo(-6.0206f).Within(0.01f));
        Assert.That(
            AudioVolumeMath.Linear01ToDb(0.1f),
            Is.EqualTo(-20f).Within(0.01f));
        Assert.That(
            AudioVolumeMath.Linear01ToDb(0f),
            Is.EqualTo(-80f).Within(0.01f));
    }
}
```

**Đây là test logic**, không phải phép đo chất lượng âm thanh. Nó không chứng minh snapshot đã lưu đúng gain, các AudioSource có output group hợp lệ, slider Exposed Parameter được cấu hình đúng hay transition nghe mượt ở bản build. Những phần ấy phải được kiểm tra trong Play Mode và trên thiết bị.

### Kiểm thử tích hợp nên xác minh điều gì?

| Phép thử | Quan sát đúng |
| --- | --- |
| Mở scene và `AudioSnapshotDirector` bật | `Explore` được áp tức thời; clip loop bắt đầu theo hệ playback. |
| Enter Combat một lần | `Combat` được chọn, mixer fade theo thời gian đặt. |
| Enter Combat lần thứ hai khi chưa thay state | Không yêu cầu lại cùng transition. |
| Begin Dialogue khi vẫn có Combat | `Dialogue` có ưu tiên cao hơn, nhạc và SFX giảm theo bảng. |
| Pause khi Dialogue đang hoạt động | `Paused` được chọn; âm thanh UI vẫn nghe nếu source/module phù hợp. |
| Resume trước khi End Dialogue | Trở về `Dialogue`, **không** trở về `Explore`. |
| End Dialogue sau Resume, Combat vẫn bật | Trở về `Combat`. |
| User Music Volume = 0.5, chuyển Explore ↔ Combat | User music gain vẫn khoảng **-6.02 dB** trên group cha. |
| AudioSource phát thẳng ra output thay vì group tương ứng | Không nghe hiệu ứng chuyển ở source đó; phải sửa routing. |

Để dễ nhìn và nghe, có thể tạm phát một clip nhạc thám hiểm loop, một clip nhạc chiến đấu loop, tiếng môi trường, một AudioSource thoại và một tiếng UI click. Nên chọn clip có độ lớn đầu vào vừa phải để tránh clipping khi nhiều lớp cùng phát.

## 10. Bài thực hành: từ khám phá sang chiến đấu rồi Pause

**Tình huống:** một game hành động có màn thám hiểm, chiến đấu, hội thoại NPC và menu Pause. Cần thay đổi **bản phối** mà không đặt trực tiếp volume trên từng AudioSource trong mọi script.

### Dữ kiện bắt buộc để đối chiếu

| Thành phần | Giá trị |
| --- | --- |
| Audio Mixer | `MainMixer` với cây group ở mục 2. |
| Snapshots | `Explore`, `Combat`, `Dialogue`, `Paused`. |
| Thời gian Fade vào Combat | **0.7 s**. |
| Thời gian Fade trở về Explore | **1.2 s**. |
| Thời gian Fade vào Dialogue | **0.4 s**. |
| Thời gian Fade vào Paused | **0.2 s**. |
| Nhóm `UIState` trong mọi snapshot | **0 dB**, không cố tình tắt tiếng click. |
| User Music Volume thử nghiệm | **0.5** (normalized). |
| Mix ở `Paused` | `ExploreMusic` và `CombatMusic` đều **-24 dB**. |

Các con số gain của những group còn lại dùng đúng bảng ở mục 2. Mỗi ca đo attenuation cần **đợi fade hoàn tất** và phân biệt **group gain** với độ lớn âm thanh thực nghe được từ clip.

### Phần A — Tạo Mixer và các AudioSource

1. Tạo `MainMixer`, các group cha/con theo mục 2. Đưa AudioSource nhạc Explore vào `ExploreMusic`, nhạc Combat vào `CombatMusic`, SFX kiếm vào `SFXState`, thoại vào `DialogueState` và âm nút vào `UIState`.
2. Tạo bốn snapshot và lưu attenuation theo bảng. Đặt `UIState` 0 dB ở tất cả snapshot, bảo đảm các nguồn UI click được gán đúng group.
3. Tạo GameObject `AudioDirector` có `AudioSnapshotDirector`, kéo đúng bốn snapshot vào Inspector và đặt fade times theo dữ kiện.
4. Cho hai AudioSource nhạc chạy loop trong scene demo. Chọn hai đoạn clip đã chuẩn bị để nghe rõ sự thay đổi; nếu muốn thử beat sync, hãy dùng hai track cùng tempo/điểm vào và hệ playback có lịch riêng.
5. Tạo một Canvas chứa các Button `Enter Combat`, `Exit Combat`, `Begin Dialogue`, `End Dialogue`, `Pause`, `Resume`; kết nối On Click đến public method tương ứng của director. Các Button chỉ gửi **yêu cầu trạng thái**.

### Phần B — Thử chuỗi trạng thái

1. Nhấn Play, kiểm tra Explore đang chủ đạo, nhạc Combat gần như không nghe vì group -80 dB.
2. Bấm **Enter Combat**, đợi **0.7 s**: nhạc Combat ở 0 dB trên group con, nhạc Explore ở -18 dB.
3. Trong lúc đang Combat, bấm **Begin Dialogue**, đợi **0.4 s**: cả hai group nhạc ở -16 dB, `SFXState` -12 dB, `DialogueState` 0 dB.
4. Bấm **Pause**, đợi **0.2 s**: cả hai group nhạc -24 dB, `SFXState` -30 dB, `UIState` vẫn 0 dB.
5. Bấm **Resume**: khi cờ Dialogue vẫn bật, director trở lại **Dialogue**. Sau đó bấm **End Dialogue** và xác nhận về **Combat**; chỉ sau **Exit Combat** mới về Explore.
6. Thử điều khiển `Time.timeScale = 0` ở PauseManager, kiểm tra âm thanh UI và fade trên thiết bị/Editor. Không dùng `AudioListener.pause` như một thao tác mặc định nếu muốn UI vẫn phát tiếng.

### Phần C — Settings và blend bổ sung

1. **Expose** riêng Attenuation của group cha `Music` tên `UserMusicDb`; đặt `UserMusicVolume` và một Slider 0–1, thử kéo về 0.5. Chuyển Explore → Combat: nhạc phải giữ mức giảm của người chơi ở group cha.
2. Tạm **disable** `AudioSnapshotDirector` và chỉ thử `AudioTensionBlend` với hai snapshot Explore/Combat trên **cùng mixer**. Gọi `SetTension01(0f)`, `SetTension01(0.35f)`, `SetTension01(1f)`; kiểm tra hiệu ứng thay đổi trọng số.
3. Tắt script blend trước khi bật lại director để không tranh quyền snapshot.
4. Trong Play Mode, xem **Audio Mixer window**, `AudioSource.outputAudioMixerGroup`, Console và Profiler để phát hiện lỗi route/parameter. Nếu thay đổi scene, kiểm tra chỉ còn một director sở hữu mixer.

### Tự đối chiếu số liệu

| Điều kiện thử độc lập | Kết quả dự kiến |
| --- | --- |
| Slider Music = **1.0** | Group cha `Music` khoảng **0 dB**. |
| Slider Music = **0.5** | Group cha `Music` khoảng **-6.02 dB**. |
| Slider Music = **0.1** | Group cha `Music` khoảng **-20 dB**. |
| Combat sau fade, user Music = 0.5 | `CombatMusic` 0 dB + `Music` -6.02 dB ⇒ gain gộp khoảng **-6.02 dB** cho nhánh Combat. |
| Combat sau fade, user Music = 0.5 | `ExploreMusic` -18 dB + `Music` -6.02 dB ⇒ gain gộp khoảng **-24.02 dB** cho nhánh Explore. |
| Paused sau fade, user Music = 0.5 | Cả hai nhánh nhạc có tổng gain khoảng **-30.02 dB**. |
| Blend tension = **0.35** | Trọng số Explore/Combat = **0.65 / 0.35**. |
| Resume khi Dialogue + Combat đều còn bật | Chọn snapshot **`Dialogue`**. |
| End Dialogue, vẫn đang Combat | Chọn snapshot **`Combat`**. |
| `AudioSource` Combat không phát | Dù snapshot Combat ở 0 dB, **không có nhạc Combat tự được phát**. |

**Giới hạn phép tính:** các giá trị -6.02/-24.02/-30.02 dB là **tổng attenuation của các fader nối tiếp** trong giả định không có effect/gain khác. Chúng **không** chứng minh mức peak đầu ra, loudness cảm nhận, không tính spatial attenuation, dynamic compression, clipping hoặc headroom. Mỗi ca độc lập cần đặt lại user slider, mode và điều kiện playback phù hợp.

### Câu hỏi tự kiểm tra

1. Snapshot thay những tham số nào, và vì sao nó không tự phát nhạc Combat?
2. Vì sao cần chia `ExploreMusic` và `CombatMusic` thành hai AudioMixerGroup con?
3. Vì sao không nên gọi `TransitionTo` với cùng đích trong mọi `Update`?
4. `TransitionToSnapshots` với trọng số `(0.65, 0.35)` có nghĩa gì, và có đảm bảo crossfade đúng nhịp không?
5. `Paused > Dialogue > Combat > Explore` giải quyết vấn đề nào khi Resume?
6. Vì sao Attenuation dùng cho user volume nên **Expose trên group cha** thay vì group snapshot đang điều khiển?
7. Slider 0.5 tương đương bao nhiêu dB trong công thức của bài?
8. Khi gameplay `Time.timeScale = 0`, tại sao không nên tự coi đó là `AudioListener.pause`?
9. Vì sao việc mute một source bằng -80 dB không chắc tiết kiệm toàn bộ CPU/memory của source?
10. Nếu âm thanh kiếm không thay đổi giữa các snapshot, cần kiểm tra những đâu?

**Đáp án định hướng:** (1) Gain/effect/send của Mixer, không điều khiển AudioSource playback. (2) Để mỗi layer nhạc có đường trộn riêng. (3) Tránh yêu cầu chuyển lặp/khởi động lại quá trình fade. (4) Là trọng số trạng thái mixer, không đặt lịch audio DSP hay beat. (5) Khôi phục trạng thái còn hiệu lực dưới Pause. (6) Tránh `SetFloat` và snapshot ghi cùng parameter, giữ sở thích người chơi xuyên mode. (7) Khoảng -6.02 dB. (8) Pause gameplay và pause audio engine là hai cơ chế khác. (9) Playback/decoder/memory/voice vẫn có thể tồn tại. (10) Output mixer group, AudioSource có phát không, fader snapshot đã lưu, exposed parameters và nhiều controller có tranh quyền hay không.

## 11. Debug lỗi snapshot và đo hiệu năng

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Chọn Combat nhưng nhạc không đổi | Source không route vào group phù hợp hoặc chưa phát clip. | Kiểm tra `Output Audio Mixer Group`, Play/Loop, clip, snapshot gain. |
| Transition gần như tức thời | `timeToReach = 0`, hoặc các snapshot có cùng giá trị group. | Xem Inspector các mức fader từng snapshot và fadeSeconds. |
| Pause xong Resume về nhạc Explore sai | Chỉ nhớ snapshot “trước Pause”, không quản lý điều kiện Combat/Dialogue. | Dùng resolver có ưu tiên và các cờ gameplay đang hoạt động. |
| Volume người dùng bị reset khi vào Combat | Exposed Parameter và snapshot cùng tranh fader, hoặc Settings tự đặt lại slider. | Expose fader group cha; snapshot chỉ đổi group con. |
| `SetFloat` trả `false` | Sai tên exposed parameter, sai Mixer hoặc chưa cấu hình. | Kiểm tra chính xác tên `UserMusicDb` và reference. |
| Không nghe UI click trong Pause | `UIState` bị giảm, source route sai hoặc đã bật `AudioListener.pause`. | Giữ UI group phù hợp, kiểm tra nguồn UI và listener pause. |
| Crossfade bị lệch nhịp | Hai clip bắt đầu ở các mốc playback khác nhau. | Đồng bộ qua hệ music scheduler/PlayScheduled thay vì chỉ snapshot. |
| Vào/ra vùng Combat liên tục gây âm thanh giật | Trạng thái bị bật/tắt nhiều lần theo collider/logic trigger. | Debounce, quản lý owner/token, giới hạn sự kiện hợp lệ. |
| Có nhiều snapshot điều khiển cùng Mixer | Hai director, cả blend và director cùng hoạt động. | Một owner hoặc một coordinator chung. |
| Mixer đổi fader nhưng nghe vẫn méo | Nhiều layer cộng biên độ, gain/effect sau mixer, clipping hoặc clip nguồn quá lớn. | Kiểm tra headroom, meters, compression/limiter có kiểm soát. |
| Đổi scene mà âm thanh loop phát hai lần | Tạo lại music prefab dù service cũ còn tồn tại. | Quản lý một music service/AudioSource vòng đời xuyên scene. |
| CPU/memory audio cao dù nhạc đã “mute” | AudioSource vẫn đang chạy, nhiều voice, clip decompression/streaming. | Unity Profiler Audio, voice count, import settings, quản lý playback. |

### Đo cái gì trước khi tối ưu?

Sử dụng **Unity Profiler (Audio)**, quan sát **voice count, DSP/CPU audio time, memory của clip**, phân biệt **decompress on load**, **compressed in memory** và **streaming** tùy kích thước/tần suất dùng. Với nhạc dài, streaming có thể hợp lý; với SFX ngắn phát nhiều lần, lựa chọn import khác có thể giảm độ trễ nhưng tăng RAM. Cần đo trên **thiết bị đích** và cấu hình Audio Settings thực tế.

Không chỉ đếm số snapshot: bốn snapshot không mặc nhiên tốn hơn một nhạc loop đang giải nén liên tục. Chi phí thực tế còn nằm ở **số AudioSource đang active, số effect mixer, spatial audio, voice virtualization, sample rate, DSP buffer size** và cấu hình nền tảng.

Khi test chất lượng, so sánh âm lượng bằng tai **ở mức nghe an toàn**, dùng meters/recording để phát hiện clipping và lưu ý người chơi có thể dùng tai nghe hoặc loa điện thoại với đặc tính khác nhau. Đừng sửa bằng cách tăng toàn bộ fader trên 0 dB khi còn chưa giải quyết nguồn âm thanh đã clipping.

## Kết luận

Trong Unity, **AudioMixerSnapshot là công cụ chuyển đổi bản phối**, không phải bộ quản lý clip hay trạng thái gameplay. Hãy route AudioSource vào những group có trách nhiệm rõ ràng, lưu gain/effect của các trạng thái `Explore`, `Combat`, `Dialogue`, `Paused`, rồi yêu cầu chuyển chỉ khi **trạng thái ưu tiên thực sự thay đổi**. `TransitionTo` phù hợp chuyển trạng thái rời rạc, còn `TransitionToSnapshots` cho phép pha các thông số mixer theo trọng số; cả hai không tự đồng bộ nhịp hoặc phát clip mới. Tách **user volume** bằng Exposed Parameter trên group riêng, quản lý pause/chuyển scene và kiểm tra audio routing, headroom, voice count, DSP/memory trên thiết bị đích sẽ giúp trải nghiệm âm thanh nhất quán khi trò chơi thay đổi trạng thái.



