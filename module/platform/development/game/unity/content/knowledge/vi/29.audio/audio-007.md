# Thiết kế chuyển đoạn, fade và lặp nhạc trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, âm thanh là một phần của hệ gameplay bên cạnh scene, prefab, C# và `MonoBehaviour`, vật lý, hình ảnh, quản lý tài nguyên và tối ưu trên thiết bị đích. Âm nhạc cần chuyển trạng thái từ menu sang khám phá, từ khám phá sang chiến đấu hoặc từ chiến thắng sang kết quả mà không bị **ngắt đột ngột, lệch nhịp, chồng quá lớn hay phát trễ**.

Bài thuộc chương **Âm thanh**, tập trung vào ba kỹ thuật: **lặp nhạc liền mạch (loop)**, **điều chỉnh độ lớn theo thời gian (fade)** và **chuyển giữa các đoạn/bản nhạc (transition/crossfade)**.

Sau bài, bạn có thể:

1. Phân biệt loop, fade-in/out, crossfade, beat/bar-aligned transition và cấu trúc intro–loop–outro.
2. Chuẩn bị `AudioClip` có điểm lặp phù hợp, hiểu ranh giới giữa dữ liệu âm thanh và cách Unity phát lại.
3. Dùng `AudioSettings.dspTime` và `AudioSource.PlayScheduled` để đặt **thời điểm bắt đầu chính xác hơn** việc chờ `Update` rồi gọi `Play`.
4. Giải thích linear fade và equal-power crossfade, cũng như điều kiện chúng có thể nghe khác nhau.
5. Viết controller gồm **hai AudioSource**, đặt lịch chuyển nhạc tại ranh giới ô nhịp và fade theo DSP clock.
6. Tách âm lượng nhạc khỏi Music/SFX/UI bằng `AudioMixer`, tránh sửa tổng âm lượng của toàn game ngoài ý muốn.
7. Quy định xử lý các yêu cầu chuyển liên tiếp, pause, scene transition, preload và fallback.
8. Kiểm thử bằng tai, waveform, profiler và bản build trên nền tảng đích.

## 1. Đặt đúng tên cho hành vi âm nhạc

| Thuật ngữ | Ý nghĩa | Trường hợp |
| --- | --- | --- |
| **Loop** | Chơi lại đoạn nhạc khi tới điểm kết thúc | Nhạc nền khám phá dài 16 giây |
| **Fade-in** | Tăng dần gain từ gần 0 lên mức đích | Vào menu chính |
| **Fade-out** | Giảm dần gain trước khi dừng | Kết thúc trận |
| **Crossfade** | Bản cũ giảm gain trong khi bản mới tăng gain | Khám phá → chiến đấu |
| **Beat-aligned** | Bắt đầu chuyển ở mốc phách (beat) | Bật nhạc hành động đúng nhịp |
| **Bar-aligned** | Bắt đầu ở mốc ô nhịp (bar) | Đổi chương nhạc 4/4 |
| **Intro–loop–outro** | Đoạn mở đầu phát một lần, phần giữa lặp, phần kết phát khi rời trạng thái | Boss music nhiều pha |
| **Stinger** | Âm thanh ngắn chồng lên nền, đánh dấu sự kiện | Nhặt vật phẩm, boss xuất hiện |

**Crossfade không mặc định là beat-matched.** Hai `AudioSource` có thể cùng chạy nhưng đoạn mới bắt đầu giữa ô nhịp của đoạn cũ, nghe hụt hoặc chỏi phách. Ngược lại, bắt đầu đúng ô nhịp nhưng tăng/giảm âm lượng quá nhanh vẫn gây cảm giác “bật công tắc”.

### Âm nhạc phải phản ánh trạng thái game

Ví dụ:

```text
Boot/Menu
    └── MainMenuMusic [Loop]
          ↓ Start Game
ExplorationMusic [Loop]
          ↓ Enemy Alert
CombatMusic [Loop, crossfade tại bar]
          ↓ Combat End
ExplorationMusic [Loop, bar-aligned]
          ↓ Player Defeated
DefeatStinger → DefeatMusic [Loop hoặc kết thúc]
```

Các sự kiện **Start Game, Enemy Alert, Combat End** do gameplay/scene manager phát. Music controller chỉ chịu trách nhiệm **diễn giải trạng thái thành hành vi âm thanh**, không tự quyết định enemy còn sống hay không.

## 2. Chất lượng vòng lặp bắt đầu từ file âm thanh

`AudioSource.loop = true` phát lại toàn bộ clip khi tới cuối, nhưng **không bảo đảm file nguồn tự nhiên liền mạch**. Nếu đầu/cuối clip có khoảng lặng không cần thiết hoặc waveform không liên tục, sẽ nghe rõ một khoảng hụt, tiếng “click” hoặc nhịp bị lệch sau nhiều vòng.

### Kiểm tra nội dung file trong DAW

Một vòng nhạc nên được xuất với:

- **Tempo và số phách mỗi ô nhịp** rõ ràng: ví dụ 120 BPM, 4/4.
- **Đúng độ dài âm nhạc**: 8 ô nhịp, 16 ô nhịp… theo thiết kế.
- **Điểm đầu/cuối có waveform liên tục** hoặc có biện pháp xử lý mép phù hợp.
- **Reverb/delay tail** được xử lý: có thể đưa tail vào phần đầu trong quá trình xuất, hoặc thiết kế loop đặc biệt, thay vì cắt tail tạo “click”.
- Không còn **silence/padding** do trình xuất âm thanh thêm vào ngoài ý muốn.
- Mức loudness phù hợp với các đoạn khác; tránh tự động normalize mọi clip nếu cần giữ tương phản âm nhạc có chủ đích.

**Đừng sửa file bằng cách fade-out nửa giây ở cuối mà không nghe lại điểm nối.** Khi vòng lặp trở về đầu, năng lượng có thể bị hụt. Nếu bản nhạc có tail dài, nên chuẩn bị loop asset thật sự hoặc dùng các stem/layer được dựng đúng điểm nối.

### Phép tính theo mẫu âm thanh

Giả sử đoạn nhạc **120 BPM, 4 phách/ô nhịp, 8 ô nhịp**, sample rate **48.000 Hz**:

\[
T_{\mathrm{beat}}=\frac{60}{120}=0.5\ \text{s}
\]

\[
T_{\mathrm{bar}}=4\times0.5=2\ \text{s}
\]

\[
T_{\mathrm{loop}}=8\times2=16\ \text{s}
\]

\[
N_{\mathrm{samples}}=16\times48\,000=768\,000
\]

Đoạn loop lý tưởng có **768.000 sample frames trên mỗi kênh** theo giả định này. Stereo có hai kênh nhưng `AudioClip.samples` đếm số sample frames **trên mỗi kênh**, không nhân đôi giá trị để tính thời lượng.

Nếu tệp đã import có **16,02 giây** thay vì 16 giây, nó có thể lệch so với grid BPM 120. Qua 100 vòng, sai khác thời gian tích lũy so với grid lý thuyết là khoảng **2 giây**. Điều này đặc biệt quan trọng khi chuyển bài vào **mốc bar** của một controller dựa trên BPM cố định.

**Lưu ý định dạng nén:** codec có thể có encoder delay/padding, granule alignment hoặc yêu cầu giải mã riêng. Phải thử loop **trên bản build và hệ nén thực**, không chỉ nghe WAV nguồn trong DAW.

## 3. Chọn AudioClip import settings theo mục đích

Trong Project, chọn file âm thanh rồi mở **Audio Import Settings**. Tên/tùy chọn chính xác có thể khác giữa các phiên bản Unity và nền tảng.

| Nhóm setting | Vai trò | Gợi ý cho nhạc dài |
| --- | --- | --- |
| **Load Type: Decompress On Load** | Giải nén clip vào bộ nhớ khi load | Hợp với clip ngắn cần phản hồi nhanh; nhạc dài có thể tốn RAM |
| **Compressed In Memory** | Giữ dữ liệu nén và giải mã khi phát | Cân nhắc theo CPU/RAM/platform |
| **Streaming** | Đọc/giải mã theo tiến độ từ dữ liệu nén hoặc nguồn stream hỗ trợ | Thường phù hợp nhạc nền dài; phải chuẩn bị đủ trước lúc chuyển |
| **Compression Format** | PCM/ADPCM/Vorbis hoặc định dạng được hỗ trợ | Chọn theo độ dài, chất lượng và phần cứng |
| **Quality / Sample Rate** | Chất lượng và băng thông | Thử nghe, đo RAM/CPU và artifacts trên thiết bị |
| **Preload Audio Data / Load In Background** | Thời điểm chuẩn bị dữ liệu | Tránh gọi chuyển nhạc trước khi clip sẵn sàng |

Đừng khẳng định **Streaming luôn nhanh/nhẹ hơn** cho mọi đoạn: nó tiết kiệm bộ nhớ toàn clip trong nhiều trường hợp nhưng có chi phí I/O và decode; một đoạn 300 ms cần phản hồi tức thì có thể phù hợp cách load khác.

### Ví dụ bộ nhạc

```text
Audio/Music/
├── M_Menu_Loop.wav
├── M_Exploration_Loop.wav
├── M_Combat_Loop.wav
├── M_Combat_Intro.wav
├── M_Combat_Outro.wav
└── M_Victory_Stinger.wav
```

Ở đây, các tệp `Loop` là **đoạn có thể lặp liền mạch**. `Intro` và `Outro` không được đặt `loop=true` nếu chúng có điểm kết thúc cố định. Chỉ dùng những phần này khi architecture/đường phát có hỗ trợ; mã mẫu ở mục 8 chỉ chuyển giữa các **loop-only clips**.

## 4. Đồng hồ DSP: tại sao không dùng Time.time cho mốc nhạc?

Unity có nhiều khái niệm thời gian:

| Đồng hồ/API | Đặc tính | Dùng cho |
| --- | --- | --- |
| `Time.time` | Thời gian gameplay đã xét scale/pause theo engine | Gameplay, animation thông thường |
| `Time.unscaledTime` | Không nhân `Time.timeScale` | UI pause/fade giao diện |
| `AudioSettings.dspTime` | Thời gian của hệ xử lý âm thanh theo độ chính xác double | Lập lịch phát nhạc/đồng bộ theo nhịp |
| `AudioSource.time` | Vị trí phát của một clip, có thể bị giới hạn độ phân giải/định dạng | Hiển thị tiến độ hoặc kiểm tra sơ bộ |
| `AudioSource.timeSamples` | Vị trí đọc tương ứng sample frame theo API | Kiểm tra vòng lặp/sample, lưu ý đặc tính stream/compression |

Nếu viết:

```csharp
if (Time.time >= nextBar)
    musicSource.Play();
```

thì lệnh `Play()` được gọi **sau khi một frame Update đã tới mốc**. Khi GPU bị chậm 40 ms, thời điểm chuyển có thể trễ và mỗi lần trễ khác nhau. Mọi hiệu ứng nhịp chính xác không nên dựa vào polling frame để quyết định **thời điểm bắt đầu phát**.

### PlayScheduled

`AudioSource.PlayScheduled(double dspTime)` cho phép yêu cầu audio engine **bắt đầu phát ở một mốc DSP trong tương lai**, độc lập hơn với lịch Update của main thread. Mã khái niệm:

```csharp
double startAt = AudioSettings.dspTime + 0.5;
musicSource.clip = musicClip;
musicSource.PlayScheduled(startAt);
```

Đây là cách tốt hơn để **đặt mốc bắt đầu**, nhưng có hai điều kiện:

1. **Clip/dữ liệu âm thanh phải sẵn sàng**, đặc biệt khi dùng Streaming/Addressables.
2. Phải **lên lịch đủ sớm** cho audio engine/decoder và I/O. Dùng lead time phù hợp với target (ví dụ khởi điểm 0,5–1 giây để đo), không coi 0,01 giây là bảo đảm trên mobile.

`PlayScheduled` không tự tạo crossfade, không kiểm tra BPM và không bảo đảm **mọi vòng lặp bên trong clip** được master đúng nhịp nếu chính thời lượng file sai.

### Đặt lịch theo ô nhịp

Giả sử bản hiện tại có BPM `b`, `k` phách/ô nhịp và bắt đầu tại mốc `t_0`:

\[
T_{\mathrm{bar}}=\frac{60k}{b}
\]

Với thời điểm hiện tại `t` và khoảng chuẩn bị `L`:

\[
t_{\mathrm{next}}=
t_0+
\left\lceil\frac{t+L-t_0}{T_{\mathrm{bar}}}\right\rceil
T_{\mathrm{bar}}
\]

Đây là **ô nhịp tiếp theo không sớm hơn t + L** theo grid của bản hiện tại. Ví dụ BPM 120, 4/4 ⇒ `T_bar=2 s`. Nếu bản hiện tại bắt đầu lúc DSP `100 s`, yêu cầu chuyển được nhận ở `105,2 s` và cần chuẩn bị `0,5 s`, mốc hợp lệ tiếp theo là **106 s**, không phải 105,7 s.

**Giả định quan trọng:** clip nguồn khớp với grid mà controller lưu. Nếu một clip được xuất có intro pickup/anacrusis hoặc thay tempo trong đoạn, công thức “bar = 60×k/BPM” cố định không đủ; cần **nhạc metadata hoặc timeline các marker chuyển đoạn**.

## 5. Fade và crossfade: các đường cong khác nhau

Với thời gian bắt đầu fade `t_0`, thời lượng `D>0`, đặt tiến độ:

\[
x=\operatorname{clamp}\left(\frac{t-t_0}{D},0,1\right)
\]

### Linear crossfade (theo biên độ)

\[
g_{\mathrm{old}}=1-x,\quad g_{\mathrm{new}}=x
\]

Hai gain cộng lại bằng 1. Dễ hiểu và ít tính toán, nhưng khi hai bản nhạc **không tương quan**, cảm giác âm lượng ở đoạn giữa có thể bị lõm.

### Equal-power crossfade

\[
g_{\mathrm{old}}=\cos\left(\frac{\pi x}{2}\right),\quad
g_{\mathrm{new}}=\sin\left(\frac{\pi x}{2}\right)
\]

Khi hai tín hiệu **ít tương quan**, bình phương gain cộng lại bằng 1. Ở `x=0.5`, mỗi gain bằng xấp xỉ **0,707**, thay vì **0,5** của linear fade.

| Tiến độ | Old (linear) | New (linear) | Old/New (equal-power) |
| --- | ---: | ---: | ---: |
| 0% | 1,00 | 0,00 | 1,00 / 0,00 |
| 50% | 0,50 | 0,50 | 0,707 / 0,707 |
| 100% | 0,00 | 1,00 | 0,00 / 1,00 |

**Equal-power không có nghĩa loudness luôn giữ nguyên.** Hai stem có pha tương quan mạnh có thể cộng làm âm lượng tăng; hai bản phối khác nhau có thể có integrated loudness chênh lệch lớn. Cần đo loudness và nghe thật, dùng bản master phù hợp, cân nhắc gain compensation.

### Linear gain và decibel

`AudioSource.volume` thường được điều khiển bằng hệ số tuyến tính trong miền `0..1`. `AudioMixer` exposed volume thường được điều chỉnh theo **dB** trong phạm vi tham số cho phép.

\[
G_{\mathrm{dB}} = 20\log_{10}(g)
\]

Ví dụ `g=0.5` tương đương khoảng **−6,02 dB** về biên độ. Không gọi `Mathf.Log10(0)`: khi mute cần cắt ở floor dB thích hợp, ví dụ **−80 dB** nếu mixer/thiết kế dùng mức này.

Cần tách:

- **Music crossfade:** gain tương đối của hai AudioSource đang chuyển.
- **Music bus volume:** mức âm lượng chung của nhạc do người chơi chọn.
- **Master bus:** mức âm lượng toàn game.
- **SFX/Voice/UI bus:** các nhóm không nên bị kéo xuống chỉ vì đang fade nhạc.

Nếu dùng AudioMixer để điều khiển Music bus, **không** để script crossfade ghi đè tham số mà menu Options đang điều khiển; hai hệ sẽ giành quyền trên cùng giá trị.

## 6. Cấu trúc scene và AudioMixer

Một cấu hình rõ ràng cho game nhỏ:

```text
PersistentAudioRoot
├── Music_A                       [AudioSource]
├── Music_B                       [AudioSource]
└── MusicTransitionDirector       [MonoBehaviour]

AudioMixer
└── Master
    ├── Music                      [Music_A và Music_B cùng output]
    ├── SFX
    ├── Voice
    └── UI
```

**Hai AudioSource** dùng để bản cũ và bản mới có thể cùng phát trong cửa sổ crossfade. Đặt cả hai:

- **Play On Awake = Off**.
- **Spatial Blend = 0 (2D)** để nhạc nền không bị suy giảm theo vị trí camera.
- **Loop = On** đối với các clip `*_Loop`.
- **Volume** ban đầu 0; controller sẽ điều khiển khi cần.
- **Output Audio Mixer Group = Music** để menu âm lượng điều khiển một bus.
- Tránh bật spatialization, doppler hoặc hiệu ứng 3D không cần cho background music.

### Quyền sở hữu âm nhạc

Đặt `PersistentAudioRoot` là một đối tượng có **vòng đời rõ ràng**. Nếu nó được giữ qua scene bằng `DontDestroyOnLoad`, cần bảo đảm không tạo bản thứ hai khi scene tiếp theo cũng có prefab AudioRoot. Có thể dùng bootstrap duy nhất hoặc scene service; không cần gọi `FindObjectOfType` mỗi frame.

Khi scene thay đổi:

- Scene gameplay phát **ý định chuyển nhạc** qua controller.
- AudioRoot thực hiện crossfade và giữ hai AudioSource.
- Scene cũ không nên trực tiếp `Stop()` AudioSource của service sau khi đã giao quyền sở hữu.
- Khi thoát trận hoặc reset audio, có chính sách dừng/silence cụ thể; tránh âm nhạc cũ phát xuyên sang menu lỗi.

## 7. Trạng thái chuyển nhạc trước khi viết code

Để giảm lỗi do hai sự kiện đến gần nhau, controller mẫu sử dụng trạng thái đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Scheduled : RequestMusic(loopClip)
    Playing --> Scheduled : RequestMusic(nextLoopClip)
    Scheduled --> Fading : DSP time đạt start
    Fading --> Playing : Fade hoàn tất
    Playing --> Playing : Request cùng clip (no-op)
    Scheduled --> Scheduled : Request mới bị từ chối
    Fading --> Fading : Request mới bị từ chối
    Scheduled --> Idle : Disable/StopAll
    Fading --> Idle : Disable/StopAll
    Playing --> Idle : Disable/StopAll
```

**Chính sách cố ý của mã mẫu:** chỉ có **một transition đang diễn ra**. Yêu cầu khác nhận trong lúc đã lên lịch hoặc đang fade sẽ trả **false**. Hệ gameplay phải quyết định **thử lại, xếp hàng, hoặc ưu tiên theo trạng thái mới nhất**; ví dụ này không xếp hàng ngầm để tránh phát combat music sau khi trận đã kết thúc.

Khi mở rộng:

- **Latest wins:** lưu trạng thái nhạc mong muốn mới nhất, khi chuyển xong thì xét lại ngay.
- **Priority:** stinger chiến thắng có thể ưu tiên cao hơn khám phá.
- **Interruptible fade:** ngắt/chuyển hướng fade đang chạy; phải tính gain hiện tại và tránh ba nguồn phát chồng bất ngờ.
- **Quantized cues:** sự kiện boss phase có thể chỉ cho phép chuyển tại marker cụ thể thay vì bất kỳ bar.

Bắt đầu bằng **một policy có thể kiểm thử**, không để mỗi enemy hoặc scene script tùy tiện `Play`/`Stop` các nguồn nhạc riêng.

## 8. C# thực hành: hai AudioSource, fade theo DSP time, chuyển ở ô nhịp

Đoạn code sau minh họa **loop-to-loop transitions**. Nó đặt lịch bắt đầu bản mới theo `AudioSettings.dspTime`, sử dụng **nhịp của bài đang phát** khi cần đồng bộ ô nhịp, rồi thay đổi gain trong `Update`. Fade gain cập nhật **theo frame**, còn thời điểm **bắt đầu clip** được lịch hóa ở audio engine.

Tạo `MusicTransitionDirector.cs`:

```csharp
using System;
using UnityEngine;

public sealed class MusicTransitionDirector : MonoBehaviour
{
    [Header("Two independent 2D Music AudioSources")]
    [SerializeField] private AudioSource sourceA;
    [SerializeField] private AudioSource sourceB;

    [Header("Transition")]
    [SerializeField, Min(0.05f)]
    private float fadeSeconds = 2f;

    [SerializeField, Min(0.1f)]
    private float scheduleLeadSeconds = 0.5f;

    [SerializeField]
    private bool equalPowerFade = true;

    private AudioSource current;
    private AudioSource incoming;

    // Mốc âm nhạc của clip hiện tại.
    private double currentStartDsp;
    private float currentBpm = 120f;
    private int currentBeatsPerBar = 4;

    // Một lần chuyển đang được lên lịch hoặc fade.
    private bool transitioning;
    private double transitionStartDsp;
    private double transitionEndDsp;
    private float pendingBpm;
    private int pendingBeatsPerBar;

    private void Awake()
    {
        if (sourceA == null || sourceB == null ||
            sourceA == sourceB)
        {
            Debug.LogError(
                "Assign two different Music AudioSources.", this);
            enabled = false;
            return;
        }

        Setup(sourceA);
        Setup(sourceB);
    }

    private static void Setup(AudioSource source)
    {
        source.Stop();
        source.clip = null;
        source.playOnAwake = false;
        source.loop = true;
        source.spatialBlend = 0f;
        source.volume = 0f;
        // Keep outputAudioMixerGroup assigned in Inspector.
    }

    /// <summary>
    /// Accepts a preloaded, seamless loop clip.
    /// Returns false if another transition is in progress.
    /// </summary>
    public bool RequestMusic(
        AudioClip nextClip,
        float bpm,
        int beatsPerBar,
        bool alignToNextBar = true)
    {
        if (!isActiveAndEnabled ||
            nextClip == null || transitioning)
            return false;

        if (float.IsNaN(bpm) ||
            float.IsInfinity(bpm) ||
            bpm <= 0f || beatsPerBar < 1)
        {
            Debug.LogWarning("Invalid music tempo.", this);
            return false;
        }

        if (current != null && current.clip == nextClip)
            return true; // Already playing: no-op.

        AudioSource target =
            current == sourceA ? sourceB : sourceA;

        target.Stop();
        target.clip = nextClip;
        target.loop = true;
        target.volume = 0f;

        double now = AudioSettings.dspTime;
        double scheduledStart =
            now + Math.Max(0.1, scheduleLeadSeconds);

        if (alignToNextBar && current != null)
        {
            double barSeconds =
                60.0 * currentBeatsPerBar / currentBpm;

            double elapsedBars =
                (scheduledStart - currentStartDsp) /
                barSeconds;

            double nextBarIndex = Math.Max(
                0.0, Math.Ceiling(elapsedBars));

            scheduledStart =
                currentStartDsp + nextBarIndex * barSeconds;
        }

        // Schedule the next song independently of frame time.
        target.PlayScheduled(scheduledStart);

        incoming = target;
        transitionStartDsp = scheduledStart;
        transitionEndDsp =
            scheduledStart + Math.Max(0.05, fadeSeconds);

        pendingBpm = bpm;
        pendingBeatsPerBar = beatsPerBar;
        transitioning = true;

        return true;
    }

    private void Update()
    {
        if (!transitioning)
            return;

        double now = AudioSettings.dspTime;

        if (now < transitionStartDsp)
            return; // Old song continues until the bar.

        float t = Mathf.Clamp01((float)(
            (now - transitionStartDsp) /
            (transitionEndDsp - transitionStartDsp)));

        float oldGain;
        float newGain;

        if (equalPowerFade)
        {
            oldGain =
                Mathf.Cos(0.5f * Mathf.PI * t);
            newGain =
                Mathf.Sin(0.5f * Mathf.PI * t);
        }
        else
        {
            oldGain = 1f - t;
            newGain = t;
        }

        if (current != null)
            current.volume = oldGain;

        incoming.volume = newGain;

        if (t < 1f)
            return;

        // The old source no longer contributes to the mix.
        if (current != null)
        {
            current.Stop();
            current.clip = null;
            current.volume = 0f;
        }

        current = incoming;
        incoming = null;

        currentStartDsp = transitionStartDsp;
        currentBpm = pendingBpm;
        currentBeatsPerBar = pendingBeatsPerBar;
        transitioning = false;
    }

    private void OnDisable()
    {
        if (sourceA != null)
        {
            sourceA.Stop();
            sourceA.clip = null;
            sourceA.volume = 0f;
        }

        if (sourceB != null)
        {
            sourceB.Stop();
            sourceB.clip = null;
            sourceB.volume = 0f;
        }

        current = null;
        incoming = null;
        transitioning = false;
    }
}
```

### Cách thiết lập trong Editor

1. Tạo GameObject `PersistentAudioRoot` và hai child `Music_A`, `Music_B` có `AudioSource`.
2. Gán cùng `Music AudioMixerGroup` cho cả hai, tắt **Play On Awake**, đặt **Spatial Blend = 0**.
3. Gắn `MusicTransitionDirector` lên root; kéo hai AudioSource vào reference tương ứng.
4. Bắt đầu thử `fadeSeconds = 2` và `scheduleLeadSeconds = 0.5`.
5. Chuẩn bị hai clip **loop-only**, ví dụ `M_Exploration_Loop` và `M_Combat_Loop`, có BPM/metre rõ ràng.
6. Từ script gameplay/controller điều phối, gọi một lần khi trạng thái đổi:

```csharp
// Ví dụ ở hệ gameplay có reference musicDirector và combatClip.
// 120 BPM, 4 phách mỗi ô nhịp; chuyển ở bar tiếp theo.
bool accepted = musicDirector.RequestMusic(
    combatClip, 120f, 4, true);

if (!accepted)
{
    // Lưu "desired music state" để thử lại theo policy,
    // không gọi lặp liên tục mỗi frame.
}
```

Mã ví dụ chỉ minh họa **lời gọi**; `musicDirector` và `combatClip` là các reference được khai báo/gán ở script điều phối thực tế.

### Điểm cần hiểu về mã mẫu

- Lần gọi đầu tiên không có bản hiện tại: lịch phát bắt đầu sau `scheduleLeadSeconds` rồi **fade-in từ im lặng**.
- Khi đã có bản nhạc: `current` tiếp tục chơi cho tới mốc bar tính theo BPM của bản hiện tại; `incoming` được lịch hóa ngay để bắt đầu đúng mốc.
- Trong cửa sổ fade, controller thay đổi `AudioSource.volume` của hai nguồn; **Music bus** của AudioMixer vẫn kiểm soát âm lượng tổng.
- Sau fade, bản cũ bị dừng, bản mới trở thành current và ghi lại **tempo/mốc bắt đầu DSP** cho lần chuyển kế tiếp.
- Gọi cùng clip đang phát là **no-op**. Gọi khi `transitioning=true` trả **false**, không tự xếp hàng.
- Nếu component bị disable, cả hai nguồn dừng; với hệ thống nhạc persistent cần bảo đảm GameObject không bị disable vô ý khi đổi scene.

**Giới hạn chính xác:** `PlayScheduled` đặt lịch bắt đầu clip theo DSP time, nhưng **gain fade được cập nhật mỗi frame** bởi `Update`. Vì vậy độ mượt fade có giới hạn bởi frame rate; nếu cần automation sample-accurate, cân nhắc audio DSP/plugin hoặc phương thức phù hợp thay vì gọi bản mẫu này là “fade chính xác theo từng sample”.

**Giới hạn dữ liệu:** controller không tự tải `AudioClip` qua Addressables, không kiểm tra mọi lỗi đọc stream và không tự đổi tempo/audio stretch. Nó giả định clip đã sẵn sàng, loop được master chuẩn, và tempo metadata đúng.

## 9. Kết hợp intro–loop–outro và nhạc nhiều lớp

Cấu trúc intro–loop–outro thường yêu cầu kiểm soát đoạn **chính xác hơn loop toàn clip**.

```text
Intro (chỉ phát 1 lần)
    ↓
Loop A (lặp nhiều lần tại mốc)
    ↓ khi rời trạng thái / marker hợp lệ
Outro (chỉ phát 1 lần)
    ↓
Next cue
```

### Thiết kế tài nguyên

Ví dụ boss music gồm:

| Asset | Vai trò | Loop? |
| --- | --- | --- |
| `Boss_Intro` | Mở đầu tạo căng thẳng | Không |
| `Boss_Loop` | Phần giao tranh dài 8 bars | Có |
| `Boss_Outro` | Đoạn kết sau khi boss bị đánh bại | Không |
| `Boss_Stinger` | Nhấn sự kiện chuyển phase | Không |

**Không** gán `AudioSource.loop=true` cho toàn bộ chuỗi Intro+Loop+Outro trong một clip rồi mong Unity chỉ lặp vùng giữa; `AudioSource.loop` lặp **toàn clip**. Để lặp đúng đoạn giữa, cần:

- Tách thành clip riêng và lập lịch mỗi phần bằng DSP clock.
- Hoặc dùng middleware/hệ music timeline hỗ trợ loop regions/transition markers.
- Hoặc thiết kế custom audio DSP system khi yêu cầu có tính mẫu chính xác đặc biệt.

### Đặt lịch intro → loop

Giả sử intro dài chính xác `T_intro` giây trên dữ liệu đã import, bắt đầu tại `t_intro`. Mốc tiếp theo theo thiết kế:

\[
t_{\mathrm{loopStart}}=t_{\mathrm{intro}}+T_{\mathrm{intro}}
\]

Dùng hai nguồn hoặc hệ scheduler hỗ trợ để lịch hóa loop **trước khi intro kết thúc**. Với `AudioClip`:

\[
T_{\mathrm{intro}}=
\frac{\mathrm{clip.samples}}{\mathrm{clip.frequency}}
\]

Kết quả là thời lượng audio sample frames trong asset đã import, không đơn thuần là một con số “đẹp” lấy từ tên file. Nhưng với codec/streaming, ranh giới chính xác vẫn cần **kiểm chứng thực tế** và xử lý padding/encoder delay phù hợp.

**Không dùng `WaitForSeconds(T_intro)` làm trigger duy nhất** cho điểm nối cần chính xác, vì nó chịu lịch frame và `Time.timeScale`.

### Chuyển giữa các layer/stems

Một số game giữ nhạc nền và bổ sung layer trống, bộ gõ hoặc synth khi combat tăng cường độ. Các stem được xuất **cùng tempo, cùng độ dài, cùng điểm đầu** có thể được **PlayScheduled tại cùng DSP time** và điều khiển gain riêng.

Ví dụ:

- `Exploration_Base` chạy mọi lúc.
- `Combat_Drums` phát đồng bộ với Base nhưng ban đầu gain 0.
- Khi combat, fade-in Drums mà **không restart Base**.

Khi số layer tăng, cần ngân sách voice, bộ nhớ, streaming và quyền sở hữu AudioMixer riêng. Đừng tự phát một stem mới bằng `Play()` từ Update rồi kỳ vọng nó đồng bộ hoàn toàn với stem đã chạy.

## 10. Pause, Time.timeScale, scene transition và yêu cầu dồn dập

### Time.timeScale không phải đồng hồ âm nhạc

Khi menu Pause gọi `Time.timeScale = 0`, các coroutine dùng `WaitForSeconds` có thể ngừng tiến độ; nhiều lệnh `Update` vẫn chạy nhưng `Time.deltaTime` thường bằng 0.

Controller ở mục 8 tính fade theo `AudioSettings.dspTime`, nên **không phụ thuộc `Time.timeScale`** trong tình huống game pause bằng time scale nhưng hệ audio vẫn chạy. Game có thể chọn:

- **Giữ nhạc nền khi pause:** audio tiếp tục, SFX gameplay bị dừng/tắt theo policy.
- **Tắt/mute một số bus:** dùng AudioMixer snapshots hoặc gain thay vì dừng toàn bộ chương trình âm thanh vô điều kiện.
- **Pause cả hệ audio:** sử dụng cơ chế AudioListener/AudioSource phù hợp; khi audio engine bị pause/suspend, xử lý DSP scheduling cần được kiểm tra vì clock/queue có thể tạm dừng theo nền tảng.

**Đừng tự giả định** rằng pause bằng Time.timeScale=0 cũng dừng `AudioSettings.dspTime`. Ngược lại, mất focus app hoặc hệ điều hành tạm treo audio là một sự kiện khác: cần test resume thật trên mobile/console.

### Khi combat ngắt đúng lúc đang chuyển nhạc

Ví dụ:

```text
t=0.0  Menu → Exploration, fade 2 s
t=0.6  Enemy alert → Combat
t=1.1  Enemy defeated → Exploration
```

Nếu request combat và exploration được xếp hàng không có policy, sau khi fade đầu kết thúc game có thể phát combat music dù đã hết combat.

Một policy đề xuất cho game nhỏ:

1. Gameplay luôn giữ **desiredMusicState** mới nhất.
2. Khi controller đang transition, chỉ lưu lại state mong muốn, không phát thêm nguồn thứ ba.
3. Khi transition hoàn tất, so desired state với current; nếu khác, yêu cầu chuyển một lần.
4. Với sự kiện ưu tiên cao như Defeat/Victory, có thể thiết kế **interrupt** riêng hoặc stinger độc lập.

Mã mẫu cố ý trả `false` khi đang chuyển để buộc hệ điều phối xử lý tình huống; nếu gọi lại `RequestMusic` mỗi frame, bạn sẽ tạo log/logic rối mà không giải quyết được yêu cầu dồn dập.

### Scene ownership

Nhạc nền không nên bị restart mỗi lần tải scene additive hoặc UI scene. Hãy chọn một Music Service giữ xuyên scene hoặc quyết định rõ scene nào sở hữu AudioRoot. Kiểm tra `DontDestroyOnLoad`/bootstrap và các sự kiện cleanup để tránh tạo **hai Music Directors cùng phát**.

## 11. AudioMixer snapshots: khi nào nên dùng?

`AudioMixer` và **Snapshots** hỗ trợ chuyển tập tham số mix như volume, effects và filters theo thời gian. Các tình huống phù hợp:

- Khi Pause: giảm Music −3 dB, hạ SFX −12 dB, bật low-pass theo chủ đích.
- Khi underwater: chuyển filter/ambience ở nhóm SFX.
- Khi hội thoại: duck Music bus để giọng thoại nổi rõ.
- Khi thay môi trường: blend một số reverb/ambience settings.

`AudioMixerSnapshot.TransitionTo(duration)` hỗ trợ chuyển trạng thái mixer, nhưng **không tự chọn AudioClip, đặt lịch chuyển nhạc ở phách hay ghép loop region**. Nó là công cụ **mix parameter automation**, không thay `PlayScheduled`.

### Phân quyền để tránh xung đột

| Quyền điều khiển | Thành phần |
| --- | --- |
| Âm lượng tương đối giữa Music_A và Music_B | MusicTransitionDirector |
| Mức Music do người chơi chọn | SettingsService → AudioMixer Music bus |
| Pause/Dialogue ducking | AudioMixer snapshots hoặc hệ bus automation |
| Bản nhạc nào cần phát | GameplayMusicStateController |
| Khi nào clip mới bắt đầu | MusicTransitionDirector + DSP clock |

Nếu snapshot đang điều chỉnh cùng exposed parameter mà menu Options liên tục `SetFloat` trên mixer, hai hệ có thể ghi đè nhau. Thiết kế **các tầng gain/mix riêng**, hoặc một service điều phối giá trị cuối cùng. Kiểm thử cả chuỗi: đang crossfade → Pause → mở lại gameplay → đổi Music slider.

## 12. Bộ nhớ, streaming và độ trễ trên thiết bị đích

Giả sử một track stereo, PCM, **48 kHz, 16-bit, dài 120 giây**. Kích thước dữ liệu PCM lý thuyết:

\[
120\times48\,000\times2\text{ kênh}\times2\text{ byte}
=23\,040\,000\text{ byte}
\approx21.97\text{ MiB}
\]

Hai track dài như vậy được **Decompress On Load** cùng lúc có thể cần khoảng **43,95 MiB dữ liệu PCM** (chưa tính overhead/buffers). Đây là ước lượng cho **mỗi track PCM decoded**; định dạng runtime và đường load có thể khiến số liệu thực khác.

Các tradeoff:

| Quyết định | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| **Streaming nhạc dài** | Có thể giảm RAM lưu toàn clip | I/O/decode liên tục; cần lead time |
| **Preload cả hai clip trước chuyển** | Giảm nguy cơ trễ ở thời điểm vào combat | Bộ nhớ/chi phí tải ban đầu |
| **Compressed in Memory** | Có thể giảm RAM so với PCM decoded | Decode CPU và khác biệt theo nền tảng |
| **Crossfade dài** | Nghe chuyển mượt hơn | Hai clip phát đồng thời lâu hơn |
| **Hai AudioSource chạy chồng** | Cho phép crossfade | Thêm voice, decode và mix |
| **Nhiều stems đồng bộ** | Chuyển nhạc tương tác tốt | Tăng số nguồn/audio streams |

Đối với mobile, cần thử trên **thiết bị có tốc độ lưu trữ và CPU decode thấp** hơn PC phát triển. Nếu nguồn mới bị im lặng khi lịch hóa, có thể clip chưa load xong, streaming chưa đủ buffer hoặc request đến quá sát mốc DSP; **không** vội sửa bằng cách tăng âm lượng.

### Cần đo gì?

- **Audio Profiler**: số voice, mức dùng DSP/CPU, clip đang phát, streams theo tính năng profiler của phiên bản.
- **CPU Profiler**: spike khi tải clip, gọi Asset loading, tạo/hủy source hoặc code điều phối.
- **Memory Profiler**: clip loaded, decoded data, cache và scene lifetime.
- **Âm thanh ghi thực tế**: nghe điểm nối sau 30–100 loops, điểm chuyển combat ở các tải CPU/GPU khác nhau.
- **Player build**: Android/iOS/PC đích, headphone và loa thiết bị; kiểm tra pause/resume/mất focus.

Lỗi click hoặc nhịp lệch **không đo được chỉ bằng FPS**.

## 13. Bảng chẩn đoán lỗi nhanh

| Dấu hiệu | Nguyên nhân đáng kiểm tra | Cách khoanh vùng |
| --- | --- | --- |
| Có tiếng click mỗi lần loop | Waveform không liên tục, tail bị cắt, padding/codec | Kiểm tra sample đầu/cuối, nghe WAV và player build |
| Loop có khoảng lặng ngắn | Export có silence, decoder padding, clip dài hơn số bars | So `samples/frequency` với grid BPM |
| Nhạc chuyển chậm hơn beat | Gọi `Play` trong Update hoặc lịch quá sát | Dùng DSP scheduling, tăng lead time |
| Crossfade ở giữa nghe nhỏ đi | Linear amplitude fade với hai track ít tương quan | Thử equal-power và nghe loudness |
| Crossfade ở giữa nghe to bất thường | Hai tín hiệu tương quan hoặc master levels khác | So master/gain, kiểm tra phase và loudness |
| Fade dừng khi pause | Coroutine dùng `Time.deltaTime` / `WaitForSeconds` | Dùng DSP clock hoặc unscaled policy có chủ đích |
| Nhạc đột ngột mất khi đổi scene | AudioRoot thuộc scene cũ bị Destroy | Chọn owner persistent |
| Một combat cue phát trễ sau trận | Queue không xét desired state mới nhất | Latest-wins/policy priority |
| Hai bài nhạc cùng phát mãi | Không Stop source cũ sau fade hoặc nhiều Directors | So owner, source state, cleanup |
| Clip mới bắt đầu nhưng không nghe | Streaming/loading chưa sẵn sàng, mixer mute hoặc clip null | Kiểm tra clip load và mixer routing |
| Slider âm lượng bị fade ghi đè | Controller ghi cùng Mixer Music volume | Tách Music bus gain khỏi source gains |
| Chuyển nhạc lệch dần theo thời gian | Loop length khác nhịp hoặc tempo metadata sai | Kiểm tra số samples, BPM, bars |
| Intro bị lặp cùng Loop | Đặt `loop=true` cho clip chứa cả intro | Tách clip intro/loop/outro |
| Stinger chen làm nhạc chính bị dừng | Dùng chung AudioSource khi cần chồng lớp | Dùng source/bus riêng cho stinger |
| Pause rồi resume nhảy vị trí lạ | Chính sách pause/AudioListener/scheduling không nhất quán | Test DSP và app focus theo platform |
| Fade bị gợn khi frame rate thấp | Gain automation bằng Update | Dùng automation/DSP phù hợp nếu cần sample accuracy |

**Trình tự điều tra:** xác định lỗi ở **asset nguồn → import/streaming → lịch DSP → nguồn phát/gain → AudioMixer → scene lifecycle → platform**. Không đổi năm thông số cùng lúc vì khó chứng minh nguyên nhân.

## 14. Ma trận kiểm thử chuyển đoạn và loop

Dựng scene `MusicTransitionLab` với hai loop-only clips BPM/nhịp rõ ràng, hai AudioSource và một bộ nút gọi controller. Dùng cùng master volume và cùng phiên bản import để so A/B.

| Mã | Bài thử | Kết quả mong đợi |
| --- | --- | --- |
| AU-01 | Phát loop khám phá lần đầu | Fade từ im lặng, không mất tiếng đầu |
| AU-02 | Nghe 30 vòng của clip loop | Không click/hụt rõ hoặc drift so với grid thiết kế |
| AU-03 | Chuyển Exploration → Combat ở 120 BPM 4/4 | Clip mới bắt đầu tại bar theo DSP scheduling |
| AU-04 | Yêu cầu chuyển ngay trước ranh giới bar | Có lead time; nếu quá sát, chọn bar tiếp theo |
| AU-05 | Linear vs equal-power fade cùng hai bản nhạc | So loudness đoạn giữa, không coi curve nào luôn tốt |
| AU-06 | Gọi lại cùng clip đang phát | No-op; không restart |
| AU-07 | Gọi chuyển thứ hai khi transition chưa xong | Trả false theo policy demo; không tạo chồng ba nguồn |
| AU-08 | Chuyển menu → combat → exploration liên tiếp | Hệ điều phối giữ desired state mới nhất |
| AU-09 | Đổi Music volume khi đang crossfade | Source fade không ghi đè Music bus settings |
| AU-10 | Pause bằng Time.timeScale=0 | Theo policy, nhạc/DSP vẫn xử lý nếu audio không bị pause |
| AU-11 | AudioListener/OS audio pause và resume | Không mất/lặp lệch nghiêm trọng; hành vi được xác minh |
| AU-12 | Đổi scene additive/đổi scene đơn | Không tạo thêm Music Director, nhạc không restart vô cớ |
| AU-13 | Disable Music Director khi đang fade | Dừng hai nguồn, không để clip bị treo |
| AU-14 | Thử clip streaming chưa chuẩn bị | Có chiến lược preload/fallback hoặc request được xử lý an toàn |
| AU-15 | Tách Intro → Loop → Outro (hệ nâng cao) | Intro/outro phát một lần, chỉ đoạn giữa lặp |
| AU-16 | Thêm một stinger theo sự kiện | Không cắt sai nhạc nền; bus/voice budget rõ |
| AU-17 | 120 giây stereo PCM 48kHz/16-bit | Ước tính ~21,97 MiB một track decoded |
| AU-18 | Player build trên thiết bị đích | Chuyển nhạc đúng, không spike tải, không có codec artifact đáng kể |

Với **AU-15**, chỉ ghi PASS khi đã triển khai hệ Intro–Loop–Outro; controller hai nguồn ở mục 8 chỉ giải quyết **loop-to-loop**. Với **AU-11**, cần test trên phần cứng/OS thật nếu hành vi khi suspend là yêu cầu sản phẩm.

## 15. Bài tập tổng hợp và tự đối chiếu

**Bối cảnh:** game arena trong **GAME_UNITY** có hai trạng thái âm nhạc: khám phá và giao tranh. Cả hai đoạn đã xuất từ DAW ở **120 BPM, 4/4**, phần loop dài **8 bars**, sample rate **48.000 Hz**, và được master để lặp liền mạch. Music controller giữ hai AudioSource, crossfade trong **2 giây**, chuẩn bị trước **0,5 giây**, chọn thời điểm bắt đầu bản mới tại ô nhịp tiếp theo. Nền tảng thử là PC và một thiết bị mobile được dự án hỗ trợ.

### Đề bài

1. Tính thời lượng một phách, một ô nhịp, tám ô nhịp và số sample frames trên mỗi kênh của loop.
2. Giả sử nhạc khám phá bắt đầu ở `dspTime = 100 s`. Người chơi kích hoạt combat tại `105,2 s`. Với lead time 0,5 s, bản chiến đấu nên được lên lịch bắt đầu ở mốc DSP nào?
3. Tính gain của bản cũ và bản mới tại **giữa crossfade** (x=0,5) theo linear và equal-power.
4. Tạo GameObject AudioRoot, AudioMixer Music bus, hai AudioSource 2D và gắn `MusicTransitionDirector`.
5. Chuyển Exploration → Combat khi nhấn một nút kiểm thử; xác minh bản cũ không bị Stop trước khi fade kết thúc.
6. Trong khi đang fade, yêu cầu đổi trở lại Exploration. Ghi nhận `RequestMusic` trả về gì và đề xuất policy xử lý trạng thái mong muốn mới nhất.
7. Tạm đặt `Time.timeScale=0` trong khi đang fade, nhưng **không pause audio engine**; nghe và giải thích vì sao thời gian fade trong ví dụ vẫn tiến triển.
8. Thử một bản loop có thêm **0,02 giây khoảng lặng** ở cuối. Lặp 100 vòng, mô tả hiện tượng và tính sai lệch thời gian tích lũy so với grid BPM 120.
9. Thay một AudioClip bằng chế độ Streaming, thử đổi nhạc lúc asset còn đang tải; thiết kế preload/scheduling lead hoặc fallback phù hợp.
10. Tạo bảng đo Audio Profiler và Memory Profiler cho Desktop/Mobile. Chạy các ca AU-01 đến AU-18 phù hợp.

### Đáp án đối chiếu

**A. Thời lượng theo tempo và sample rate**

\[
T_{\mathrm{beat}}=60/120=0.5\ \text{s}
\]

\[
T_{\mathrm{bar}}=4\times0.5=2\ \text{s}
\]

\[
T_{8\ \mathrm{bars}}=8\times2=16\ \text{s}
\]

\[
N_{\mathrm{samples}}=16\times48\,000=768\,000
\]

Số **768.000** là sample frames **mỗi kênh** của một clip dài đúng 16 giây.

**B. Thời điểm bắt đầu nhạc chiến đấu**

Tại `105,2 s` cộng lead 0,5 s được `105,7 s`. Các bar từ mốc 100 s xuất hiện tại 100, 102, 104, **106**, 108… Vì vậy `PlayScheduled(106.0)` là mốc tiếp theo phù hợp.

**C. Gain tại giữa crossfade**

- Linear: bản cũ `0,5`, bản mới `0,5`.
- Equal-power: cả hai xấp xỉ `0,707`.

Equal-power không bảo đảm loudness không đổi nếu hai bản phối khác nhau về năng lượng/tương quan.

**D. Nếu combat request đến khi transition đang diễn ra?**

Mẫu `MusicTransitionDirector` trả `false`. Hệ gameplay nên giữ **desiredMusicState mới nhất** rồi yêu cầu lại sau transition, hoặc có chính sách interrupt/priority rõ, tránh phát cue cũ muộn.

**E. Nếu loop dài 16,02 s thay vì 16 s?**

Sai lệch mỗi vòng so với grid là **0,02 s**. Sau 100 vòng, sai lệch lý thuyết khoảng **2 giây**. Không thể sửa bằng cách thay fade curve; cần kiểm tra file xuất, sample frames, codec padding và metadata BPM.

**F. Vì sao fade dùng DSP time thay vì Time.deltaTime?**

Vì thời gian âm nhạc cần độc lập với `Time.timeScale` của gameplay; `PlayScheduled` còn cho phép lập lịch mốc bắt đầu âm thanh chính xác hơn việc đợi Update tới thời điểm đó. Nhưng gain fade của mã mẫu vẫn được cập nhật mỗi frame, nên không có độ chính xác tới từng audio sample.

**G. Hai track PCM stereo 48 kHz/16-bit, mỗi track 120 giây, tốn RAM decoded bao nhiêu?**

Một track: khoảng **21,97 MiB**; hai track khoảng **43,95 MiB** dữ liệu PCM lý thuyết, chưa tính metadata/buffers. Streaming hoặc compressed-in-memory có tradeoff CPU/I/O/RAM khác, phải profile.

## 16. Ghi nhớ

- **Loop liền mạch bắt đầu từ asset nguồn:** điểm cắt, reverb tail, sample count và codec quan trọng như checkbox Loop.
- **DSP scheduling** giúp đặt thời điểm bắt đầu clip theo nhịp; `PlayScheduled` không tự làm crossfade hoặc chữa một loop không khớp BPM.
- **Crossfade cần hai nguồn đang phát chồng**, rồi giảm source cũ, tăng source mới theo đường cong có chủ đích.
- **Linear và equal-power** có cảm giác âm lượng khác nhau; hãy nghe và đo, đừng chọn máy móc.
- **Nhịp/ô nhịp** phải dựa trên BPM, beats-per-bar và mốc DSP của track hiện hành; intro pickup hoặc tempo change cần marker riêng.
- **AudioMixer** điều khiển Music bus và ducking; controller chuyển nhạc chỉ điều khiển gain riêng từng source.
- **Gameplay phát ý định, audio service phát nhạc:** có một owner, policy khi yêu cầu dồn dập và vòng đời qua scene rõ ràng.
- **Intro–Loop–Outro** cần scheduler/clip tách biệt, không dùng `loop=true` cho cả chuỗi.
- **Đừng dựa vào FPS để kết luận âm nhạc liền mạch:** đo voices, streaming, memory, frame spikes và đặc biệt nghe bản build thực.
- **Pause cần policy:** `Time.timeScale` không đồng nghĩa audio engine dừng; xử lý OS suspend và resume theo target.

Khi thiết kế một lần đổi nhạc, hãy trả lời ba câu: **“Bản mới phải bắt đầu ở mốc âm nhạc nào, hai bản sẽ giao nhau bằng đường cong gain nào, và clip đã được chuẩn bị đủ để phát đúng mốc chưa?”** Giải quyết đúng ba điều đó giúp **GAME_UNITY** tạo chuyển đoạn, fade và loop nhạc tự nhiên, có thể mở rộng theo trạng thái gameplay mà vẫn kiểm soát hiệu năng trên thiết bị đích.
