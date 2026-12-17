# Thiết kế AudioMixer, nhóm âm và điều khiển mức âm lượng trong Unity

> **Chương:** Âm thanh  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành game bằng Unity, tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích đường đi **AudioClip → AudioSource → AudioMixerGroup → Master → AudioListener** và phân biệt điều khiển ở từng tầng.
2. Thiết kế cây nhóm **Master, Music, SFX, UI, Voice** có khả năng mở rộng, không để âm thanh đi nhầm bus.
3. Dùng **Audio Mixer Editor**, tạo và **expose** tham số Attenuation của group để điều chỉnh mức âm lượng bằng C#.
4. Chuyển slider tuyến tính `0..1` sang **decibel (dB)** đúng công thức, hiểu tại sao `0.5` không tương đương `-50 dB`.
5. Lưu, khôi phục thiết lập âm lượng và xử lý lỗi thường gặp như slider không có tác dụng, nhóm không được route, âm thanh bị phát hai lần.
6. Phân biệt **user volume** với **AudioMixerSnapshot/ducking**, tránh để snapshot ghi đè lựa chọn của người chơi.
7. Kiểm thử nhạc, hiệu ứng, UI, thoại, pause, đổi scene và đo CPU/voice count trên PC/Android.

## 1. Vì sao cần AudioMixer thay vì chỉnh mọi AudioSource?

Game có nhạc nền, tiếng súng, bước chân, tiếng bấm nút và lời thoại. Nếu đặt âm lượng trực tiếp trên từng `AudioSource`, màn Settings muốn giảm “SFX xuống 30%” sẽ phải tìm và cập nhật tất cả nguồn hiện có; những nguồn sinh từ prefab sau đó có thể vẫn dùng giá trị cũ.

**AudioMixer** tạo một cây xử lý và định tuyến âm thanh tập trung:

```text
Music clip -- AudioSource ----> [Music] --\
                                          \
Gunshot ---- AudioSource ----> [SFX] -------\
                                            \
Button UI -- AudioSource ----> [UI] ----------> [Master] --> AudioListener --> Output
                                            /
Dialogue -- AudioSource ----> [Voice] ------/
```

Trong Unity, một `AudioSource` phát nội dung `AudioClip` hoặc phát thông qua API `PlayOneShot`. Thuộc tính `AudioSource.outputAudioMixerGroup` xác định nhóm trộn đích; âm thanh từ các nhóm con sẽ đi lên nhóm cha theo cấu trúc mixer, qua các volume/effects phù hợp và đến thiết bị phát.

**Ba vấn đề Mixer giải quyết:**

- **Trộn tập trung:** một slider Music ảnh hưởng mọi `AudioSource` đã route đến Music (kể cả được tạo sau).
- **Phân lớp âm lượng:** người chơi giảm nhạc nhưng giữ thoại rõ; âm UI có mức riêng.
- **Xử lý ngữ cảnh:** snapshot giảm nhạc khi thoại đang phát, hoặc chuyển ambience giữa gameplay và pause.

AudioMixer **không tự phát âm**. Cần `AudioSource` hoặc hệ phát âm thanh khác cung cấp tín hiệu, một `AudioListener` phù hợp và audio output hoạt động. Một mixer đẹp trong Project nhưng các AudioSource không được route đúng sẽ không giải quyết được quản lý âm lượng.

## 2. Các khái niệm quan trọng và quyền sở hữu

| Thành phần | Trách nhiệm | Không nên nhầm với |
| --- | --- | --- |
| **AudioClip** | Chứa dữ liệu âm thanh được import/giải mã/stream theo thiết lập. | Không giữ mức âm lượng người chơi cho cả danh mục. |
| **AudioSource** | Phát clip, thiết lập volume/pitch, spatial blend, distance, loop, output group. | Không thay thế cây mixer cho mọi nguồn. |
| **AudioMixer** | Asset định nghĩa cây bus/groups, effects, exposed parameters và snapshots. | Không phải AudioSource hay file nhạc. |
| **AudioMixerGroup** | Một nút trong cây âm thanh, có Attenuation/effects và nhận nguồn/nhóm con. | Không phải một GameObject trong Hierarchy. |
| **Master group** | Nhóm gốc tổng hợp tín hiệu của cây mixer. | Không đồng nghĩa volume của AudioListener. |
| **AudioMixerSnapshot** | Lưu trạng thái các tham số mixer không bị script kiểm soát theo cách cấu hình. | Không phải hồ sơ lựa chọn âm lượng người chơi. |
| **Exposed parameter** | Một thuộc tính mixer được đặt tên để C# gọi `SetFloat/GetFloat`. | Không phải tên AudioMixerGroup hay AudioClip. |
| **AudioListener** | Đại diện cho vị trí nghe và đầu ra game, đặc biệt quan trọng cho âm thanh 3D. | Không thay âm lượng riêng của Music/SFX/Voice bus. |

**Nguồn chân lý cho sở thích:** nếu người chơi chọn “Music 20%”, trạng thái đó thuộc **audio settings**. Nếu cốt truyện cần giảm nhạc tạm thời trong đoạn thoại, trạng thái đó thuộc **mixing context/snapshot**. Không lưu tác động tạm thời của cốt truyện trở thành mức âm lượng mặc định của người chơi.

## 3. Dựng cây bus Master/Music/SFX/UI/Voice

### 3.1. Tạo AudioMixer Asset

1. Trong Project, tạo asset bằng **Create > Audio Mixer** (tên menu có thể khác theo Unity version), đặt `GameAudioMixer`.
2. Mở cửa sổ **Audio Mixer** và chọn asset vừa tạo.
3. Trong nhóm **Master**, tạo các **child groups**: `Music`, `SFX`, `UI`, `Voice`.
4. Đặt Attenuation ban đầu ở **0 dB** cho Master và những group khi muốn mức chuẩn không tăng/giảm gain.
5. Nếu cần xử lý khác nhau cho tiếng súng và ambience, thêm subgroup phù hợp dưới SFX thay vì tạo một Mixer asset riêng cho mỗi prefab.
6. Lưu asset cùng project và commit cấu hình qua version control; ghi rõ bus nào là bus mặc định của từng loại AudioSource.

```text
GameAudioMixer
└── Master
    ├── Music
    ├── SFX
    │   ├── Weapons
    │   ├── Footsteps
    │   └── Environment
    ├── UI
    └── Voice
```

**Không nhất thiết phải tạo mọi subgroup ngay.** Với game nhỏ, bốn nhóm con của Master đủ để quản lý. Chỉ thêm subgroup khi thật sự cần một luật xử lý riêng: ví dụ `Weapons` có giảm tiếng súng đồng loạt khi mở menu, còn `Environment` giữ tiếng gió nhỏ ở nền.

### 3.2. Chọn nhóm cho từng nguồn

| Nguồn âm thanh | Output Audio Mixer Group | Lưu ý |
| --- | --- | --- |
| Nhạc nền chiến đấu | `Music` | Thường 2D, không cần suy giảm theo khoảng cách. |
| Tiếng súng/va chạm | `SFX/Weapons` | Thường là 3D; giữ kết quả spatialization của AudioSource. |
| Bước chân | `SFX/Footsteps` | Có thể route mọi nhân vật vào một bus; giới hạn số nguồn. |
| Tiếng gió/mưa | `SFX/Environment` | Tùy âm thanh 2D ambience hay nguồn 3D. |
| Click/hover UI | `UI` | Thường không spatialized, có thể cần phát khi game pause. |
| Lời thoại nhân vật | `Voice` | Có thể 2D hoặc 3D tùy thiết kế; ưu tiên nghe rõ. |

**Mọi AudioSource cần được route có chủ đích.** Trên component `AudioSource`, kiểm tra **Output** trỏ đến bus tương ứng. Để Output trống có thể đưa nguồn đi theo đường mặc định ngoài cây Mixer đang thiết kế, khiến slider nhóm không có tác dụng lên nguồn đó. Dùng một **prefab AudioSource mẫu** cho các loại âm hoặc script route khi tạo object để giảm sai sót.

### 3.3. Không cộng chồng mọi âm thanh vào Master để sửa lỗi quá nhỏ

Master là nút cuối nhận tổng nhiều âm. Đặt Master gain cao để mọi thứ “nghe rõ” có thể làm tăng nguy cơ clipping/overload khi nhiều nguồn trùng nhau. Thay vì luôn tăng Master, kiểm tra:

- Mức loudness của audio assets và `AudioSource.volume`.
- Số clip có thể phát cùng thời điểm, đặc biệt tiếng súng/bước chân.
- Gain của từng bus và dynamic range phù hợp thể loại.
- Tín hiệu trước/sau hiệu ứng nén/limiter nếu mixer có sử dụng.

**0 dB** của một gain là **không đổi biên độ** (unity gain), không có nghĩa phát âm thanh ở 0 dBFS hoặc chắc chắn nghe vừa. Mức tín hiệu cuối phụ thuộc clip, nhiều nguồn cộng lại và effect chain.

## 4. Volume ở ba tầng: AudioSource, Mixer Group, AudioListener

### 4.1. AudioSource.volume

`AudioSource.volume` là hệ số biên độ cho **một nguồn**, thường trong khoảng `0..1`. Nó phù hợp để cân đối **độ lớn riêng** của tiếng bước chân so với tiếng súng, hoặc fade một AudioSource nhạc cụ thể.

Ví dụ: cùng bus SFX, `GunshotAudioSource.volume = 0.8` và `FootstepAudioSource.volume = 0.4` để thiết kế tỷ lệ hai nguồn. Người chơi giảm **SFX slider** sẽ tác động cả hai qua `AudioMixerGroup` tương ứng.

### 4.2. AudioMixerGroup Attenuation

Group gain thường được thể hiện bằng **dB**; Unity Audio Mixer thường cung cấp dải attenuation xấp xỉ từ **-80 dB đến +20 dB** tùy giao diện và phiên bản. Đây là nơi phù hợp cho **Music/SFX/UI/Voice/Master Settings**, khi mỗi nhóm nhận nhiều AudioSource.

Nếu một nguồn đi qua SFX gain -6 dB và Master -3 dB, và bỏ qua effects/phần cộng tín hiệu khác, **tổng gain trên đường đó** là `-9 dB`. Theo biên độ, gain tương ứng khoảng `10^(-9/20) ≈ 0.355`, tức biên độ riêng nguồn còn khoảng 35,5% trước trộn.

### 4.3. AudioListener.volume

`AudioListener.volume` tác động tới âm lượng nghe chung ở tầng listener; nó không hỗ trợ thiết kế các danh mục âm lượng như Music/SFX. **Đừng vừa dùng AudioListener.volume như Master slider vừa dùng Master Group gain để điều khiển cùng một ý đồ**, trừ khi có lý do kỹ thuật rất rõ, vì hai hệ số sẽ nhân/chồng lên nhau và khó debug.

**Không dùng `Time.timeScale = 0` làm công tắc tắt âm thanh.** Tạm dừng gameplay không tự đảm bảo nhạc/AudioSource dừng theo quy tắc mong muốn. Hãy có một **Audio Pause Policy** riêng: nhạc có tiếp tục? UI click có phát? tiếng môi trường có giảm? thoại có cần hoàn tất?

### 4.4. Âm lượng 3D không do Mixer quyết định hết

Một tiếng bước chân 3D có **Spatial Blend**, Min/Max Distance và rolloff curve. Mức nghe tại camera còn phụ thuộc khoảng cách/hướng, spatializer, occlusion implementation và những cài đặt khác trước hoặc trong quá trình mix.

Không sửa SFX bus chỉ vì một tiếng súng ở xa quá nhỏ. Trước hết kiểm tra **AudioSource distance rolloff/volume**, vị trí AudioListener và thiết kế âm 3D. Mixer phù hợp cho **tỷ lệ danh mục toàn cục**, không thay toàn bộ logic suy giảm theo khoảng cách.

## 5. dB là thang logarithmic: chuyển slider đúng công thức

Decibel mô tả **tỷ số mức**, không phải đơn vị âm lượng 0–100%. Với tỷ số biên độ `A/A_0`:

\[
L_{\mathrm{dB}} = 20\log_{10}\!\left(\frac{A}{A_0}\right).
\]

Khi chọn `A_0 = 1`, một giá trị biên độ tuyến tính `v` trong khoảng `0 < v \le 1` được đổi sang gain dB:

\[
\boxed{G_{\mathrm{dB}} = 20\log_{10}(v)}
\qquad\text{và}\qquad
\boxed{v = 10^{G_{\mathrm{dB}}/20}}.
\]

| Slider `v` | Công thức | Mixer gain gần đúng |
| ---: | --- | ---: |
| 1.00 | `20 log10(1)` | **0 dB** |
| 0.75 | `20 log10(0.75)` | **-2.50 dB** |
| 0.50 | `20 log10(0.5)` | **-6.02 dB** |
| 0.25 | `20 log10(0.25)` | **-12.04 dB** |
| 0.10 | `20 log10(0.1)` | **-20 dB** |
| 0.01 | `20 log10(0.01)` | **-40 dB** |
| 0.0001 | `20 log10(0.0001)` | **-80 dB** |

**Slider 0 không thể đưa trực tiếp vào `log10(0)`**: giá trị tiến đến âm vô cực. Với AudioMixer demo, đặt mức sàn `-80 dB` khi slider = 0 để tạo trạng thái **gần như im lặng theo giới hạn attenuation**. Nếu ứng dụng yêu cầu **mute tuyệt đối** thay vì “rất nhỏ”, cần một cơ chế mute rõ ràng (chẳng hạn điều khiển phát/mute phù hợp) chứ không tuyên bố -80 dB là đúng nghĩa tín hiệu bằng 0.

### 5.1. Vì sao không đưa slider 0.5 thẳng vào SetFloat?

`mixer.SetFloat("MusicVolumeDb", 0.5f)` đặt **0,5 dB**, tương ứng gain **lớn hơn 1 một chút**, không hề giảm nhạc xuống 50%. Tương tự, `mixer.SetFloat("MusicVolumeDb", -50f)` có nghĩa **-50 dB**, nhỏ hơn nhiều so với nửa biên độ.

Lỗi này khiến slider “không đổi”, “tăng khi đáng ra giảm” hoặc “giảm gần như im lặng ngay giữa thang”. **Luôn chuyển `0..1` sang dB** trước khi gửi cho thuộc tính Attenuation đã expose.

### 5.2. Chuyển amplitude không tự là cảm nhận nghe tuyến tính

Tai người và cảm nhận độ to phức tạp hơn phép chuyển toán học; âm lượng nghe còn phụ thuộc tần số, loudness của clip, thiết bị và môi trường. Công thức trên bảo toàn ý nghĩa **hệ số biên độ**, là baseline kỹ thuật dễ kiểm chứng. Nếu cần một slider mà người chơi thấy bước chỉnh đều hơn về cảm giác, hãy thiết kế **curve điều khiển gain** qua usability test; không giả định một đường cong phù hợp mọi game.

## 6. Expose đúng các tham số volume từ Audio Mixer Editor

### 6.1. Các bước cấu hình

1. Chọn `GameAudioMixer`, mở Audio Mixer Editor.
2. Chọn group `Master`; tại thuộc tính **Attenuation > Volume**, dùng thao tác **Expose** (ví dụ nhấp chuột phải vào tham số và chọn **Expose 'Volume' to script** theo phiên bản).
3. Mở danh sách **Exposed Parameters**, đổi tên parameter thành `MasterVolumeDb`.
4. Lặp với `Music`, `SFX`, `UI`, `Voice` thành `MusicVolumeDb`, `SfxVolumeDb`, `UiVolumeDb`, `VoiceVolumeDb`.
5. Ghi tên **chính xác chữ hoa/chữ thường**, không trùng tên; code `SetFloat` nhận **exposed parameter name**, không nhận tên group hiển thị.
6. Để mức ban đầu tại **0 dB** nếu không có yêu cầu mixing ban đầu khác, rồi chụp/ghi bảng cài đặt.

| Mixer Group | Exposed parameter | Chủ sở hữu |
| --- | --- | --- |
| Master | `MasterVolumeDb` | Master slider của Settings. |
| Music | `MusicVolumeDb` | Music slider; lưu theo người chơi. |
| SFX | `SfxVolumeDb` | SFX slider; bao gồm subgroups con. |
| UI | `UiVolumeDb` | UI slider. |
| Voice | `VoiceVolumeDb` | Voice slider. |

**Không expose tham số vô cớ.** Khi một tham số mixer được script điều khiển, hành vi tương tác với snapshot có thể không còn giống những tham số do snapshot quản lý. Nếu muốn user volume và ducking song song, hãy thiết kế **hai tầng gain riêng** ở phần 8.

### 6.2. Hai lỗi cấu hình phổ biến

- Trong Audio Mixer có group tên `Music` nhưng tham số chưa được **Expose**, nên `SetFloat("MusicVolumeDb", value)` trả **false**.
- Đã expose nhưng tên thực là `MusicVolume`, trong khi code gọi `MusicVolumeDb`; nếu không kiểm tra giá trị trả về của `SetFloat`, màn Settings trông hoạt động nhưng Mixer không đổi.

**Kiểm tra bằng mắt:** trong Play Mode, rê slider và quan sát group Attenuation trong Audio Mixer Editor. Nếu volume group thay đổi nhưng nhạc không đổi, hãy kiểm tra AudioSource có route vào đúng bus không, mixer có đúng asset được gán không và nguồn nhạc có thực sự đang phát không.

## 7. C# hoàn chỉnh: slider, AudioMixer.SetFloat và lưu cài đặt

Ví dụ dùng **uGUI Slider** trên màn Settings. Tạo một GameObject `AudioSettingsService` **đang hoạt động từ lúc scene bắt đầu**, gắn script bên dưới và kéo reference đến `GameAudioMixer` cùng năm Slider. Nếu menu Settings được ẩn ngay khi bắt đầu, service vẫn phải **active** để áp mức volume đã lưu trước khi người chơi mở menu.

Tạo file **`GameAudioVolumeSettings.cs`** trong project học tập:

```csharp
using UnityEngine;
using UnityEngine.Audio;
using UnityEngine.UI;

public sealed class GameAudioVolumeSettings : MonoBehaviour
{
    private const string MasterParam = "MasterVolumeDb";
    private const string MusicParam = "MusicVolumeDb";
    private const string SfxParam = "SfxVolumeDb";
    private const string UiParam = "UiVolumeDb";
    private const string VoiceParam = "VoiceVolumeDb";

    private const string MasterKey = "Audio.Master";
    private const string MusicKey = "Audio.Music";
    private const string SfxKey = "Audio.Sfx";
    private const string UiKey = "Audio.UI";
    private const string VoiceKey = "Audio.Voice";

    [Header("Mixer")]
    [SerializeField] private AudioMixer mixer;

    [Header("UI: sliders in range 0..1")]
    [SerializeField] private Slider masterSlider;
    [SerializeField] private Slider musicSlider;
    [SerializeField] private Slider sfxSlider;
    [SerializeField] private Slider uiSlider;
    [SerializeField] private Slider voiceSlider;

    private bool ready;

    private void Start()
    {
        // Mixer.SetFloat: thiết lập sau bước khởi tạo
        // của AudioMixer, không đặt trong Awake/OnEnable.
        if (mixer == null || masterSlider == null
            || musicSlider == null || sfxSlider == null
            || uiSlider == null || voiceSlider == null)
        {
            Debug.LogError(
                "Thiếu AudioMixer hoặc Slider reference.", this);
            enabled = false;
            return;
        }

        Initialize(masterSlider, MasterKey, MasterParam);
        Initialize(musicSlider, MusicKey, MusicParam);
        Initialize(sfxSlider, SfxKey, SfxParam);
        Initialize(uiSlider, UiKey, UiParam);
        Initialize(voiceSlider, VoiceKey, VoiceParam);

        masterSlider.onValueChanged.AddListener(OnMasterChanged);
        musicSlider.onValueChanged.AddListener(OnMusicChanged);
        sfxSlider.onValueChanged.AddListener(OnSfxChanged);
        uiSlider.onValueChanged.AddListener(OnUiChanged);
        voiceSlider.onValueChanged.AddListener(OnVoiceChanged);
        ready = true;
    }

    private void Initialize(
        Slider slider, string saveKey, string mixerParameter)
    {
        slider.minValue = 0f;
        slider.maxValue = 1f;
        slider.wholeNumbers = false;

        float saved = Mathf.Clamp01(
            PlayerPrefs.GetFloat(saveKey, 1f));

        // Không phát OnValueChanged khi load setting.
        slider.SetValueWithoutNotify(saved);
        ApplyToMixer(mixerParameter, saved);
    }

    private void ApplyToMixer(string mixerParameter, float normalized)
    {
        float amplitude = Mathf.Clamp01(normalized);
        float db = amplitude <= 0.0001f
            ? -80f
            : 20f * Mathf.Log10(amplitude);

        if (!mixer.SetFloat(mixerParameter, db))
            Debug.LogError(
                "AudioMixer chưa expose tham số: " + mixerParameter,
                this);
    }

    private void UpdateLevel(
        string saveKey, string mixerParameter, float value)
    {
        if (!ready) return;

        float normalized = Mathf.Clamp01(value);
        ApplyToMixer(mixerParameter, normalized);
        PlayerPrefs.SetFloat(saveKey, normalized);
        // Không PlayerPrefs.Save mỗi lần kéo slider.
    }

    private void OnMasterChanged(float value)
        => UpdateLevel(MasterKey, MasterParam, value);
    private void OnMusicChanged(float value)
        => UpdateLevel(MusicKey, MusicParam, value);
    private void OnSfxChanged(float value)
        => UpdateLevel(SfxKey, SfxParam, value);
    private void OnUiChanged(float value)
        => UpdateLevel(UiKey, UiParam, value);
    private void OnVoiceChanged(float value)
        => UpdateLevel(VoiceKey, VoiceParam, value);

    public void ResetToDefault()
    {
        if (!ready) return;

        ResetOne(masterSlider, MasterKey, MasterParam);
        ResetOne(musicSlider, MusicKey, MusicParam);
        ResetOne(sfxSlider, SfxKey, SfxParam);
        ResetOne(uiSlider, UiKey, UiParam);
        ResetOne(voiceSlider, VoiceKey, VoiceParam);
        PlayerPrefs.Save();
    }

    private void ResetOne(
        Slider slider, string saveKey, string mixerParameter)
    {
        slider.SetValueWithoutNotify(1f);
        ApplyToMixer(mixerParameter, 1f);
        PlayerPrefs.SetFloat(saveKey, 1f);
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused && ready)
            PlayerPrefs.Save();
    }

    private void OnApplicationQuit()
    {
        if (ready)
            PlayerPrefs.Save();
    }

    private void OnDestroy()
    {
        if (masterSlider != null)
            masterSlider.onValueChanged.RemoveListener(OnMasterChanged);
        if (musicSlider != null)
            musicSlider.onValueChanged.RemoveListener(OnMusicChanged);
        if (sfxSlider != null)
            sfxSlider.onValueChanged.RemoveListener(OnSfxChanged);
        if (uiSlider != null)
            uiSlider.onValueChanged.RemoveListener(OnUiChanged);
        if (voiceSlider != null)
            voiceSlider.onValueChanged.RemoveListener(OnVoiceChanged);
    }
}
```

### 7.1. Cách gắn trong Editor

1. Tạo `SettingsPanel` có năm `Slider` và text nhãn **Master/Music/SFX/UI/Voice**.
2. Với mỗi slider, đặt **Min Value = 0**, **Max Value = 1**, **Whole Numbers = false**.
3. Tạo `AudioSettingsService` nằm ngoài panel đang inactive; gắn `GameAudioVolumeSettings`.
4. Kéo `GameAudioMixer` vào field `Mixer`, gán chính xác năm Slider.
5. Expose các group gain theo đúng tên ở phần 6. Không cần tự đăng ký các callback slider trong Inspector vì script dùng `AddListener`.
6. Chạy Play Mode, phát đồng thời nhạc nền và một SFX; kéo Music slider đến `0.5`: `Music` gain gần `-6.02 dB`, còn SFX gain không bị đổi.
7. Kéo SFX về `0`: SFX gần như im lặng ở mức sàn, còn UI/Voice/Music giữ mức riêng (Master vẫn tác động toàn bộ).
8. Reset Default; kiểm tra cả Slider value lẫn group Attenuation trở về `0 dB`.

**Lưu ý về object lifecycle:** nếu service bị hủy mỗi lần đổi scene và các Slider tham chiếu thuộc scene mới, cần một **settings owner/prefab** phù hợp. Không để hai GameObject service cùng ghi vào một mixer khi load scene additive hoặc dùng `DontDestroyOnLoad` mà không chống instance trùng.

### 7.2. Đọc đúng giới hạn mã mẫu

- `PlayerPrefs` phù hợp dữ liệu **tùy chọn nhỏ**, không phải hệ save có đồng bộ cloud, bảo mật hay giao dịch phức tạp. `PlayerPrefs.SetFloat` cập nhật giá trị lưu trong phiên chạy; `PlayerPrefs.Save` ghi xuống lưu trữ tại thời điểm được gọi.
- Nếu người chơi muốn bấm **Apply/Cancel Settings**, hãy tách **giá trị đang thử** khỏi **giá trị đã xác nhận**; mã demo áp ngay khi kéo và lưu khi pause/quit.
- Mã demo log lỗi khi `SetFloat` không tìm thấy tham số; hệ production có thể validate toàn bộ tham số **một lần lúc Start** để tránh in lỗi lặp lại trong lúc người dùng kéo thanh.
- Nếu một slider bị gán nhầm sang Music hai lần, bạn sẽ thấy hai thao tác ghi cùng tham số; luôn kiểm tra reference trong Inspector.
- Khi build chạy trước khi `Start` của service được gọi, âm thanh ở `Awake` có thể phát trong mức mặc định rất ngắn. Nếu bắt buộc có settings ngay lúc boot, tạo **quy trình khởi tạo audio rõ thứ tự** và chỉ bắt đầu phát nguồn sau khi settings đã apply.
- Dùng `SetFloat` để điều khiển exposed parameter có thể làm thay đổi cách snapshot quản lý chính parameter đó; tránh tạo một snapshot cũng muốn fade chính `MusicVolumeDb`.

## 8. AudioMixerSnapshot: giảm nhạc tạm thời mà không ghi đè lựa chọn

Một game nhập vai có nhạc chiến đấu nhưng muốn khi nhân vật bắt đầu thoại, nhạc giảm nhẹ để lời thoại nghe rõ. **Ducking** là tác động tạm thời theo ngữ cảnh, khác với Music slider của người chơi.

### 8.1. Vì sao không gọi SetFloat đè lên Music volume?

Giả sử người chơi đặt Music = `0.25`, tương ứng khoảng `-12.04 dB`. Nếu khi thoại bắt đầu, script gọi:

```csharp
// Không nên dùng như kiến trúc tổng quát:
mixer.SetFloat("MusicVolumeDb", -15f);
// ... rồi kết thúc thoại:
mixer.SetFloat("MusicVolumeDb", 0f);
```

Thao tác này **mất lựa chọn Music = -12.04 dB của người chơi**, đồng thời có thể đua với sự kiện slider, pause hoặc snapshot khác. Ngay cả khi lưu trước/restoring bằng `GetFloat`, nhiều sự kiện ducking lồng nhau (hai đoạn hội thoại/cutscene) sẽ tạo trạng thái khó kiểm soát.

### 8.2. Tách hai tầng gain

Tạo thêm một subgroup dưới Music để snapshot điều khiển riêng:

```text
Master
├── Music             [Exposed: MusicVolumeDb]  <- user slider
│   └── MusicDuck     [Không expose gain]       <- snapshot
├── SFX               [Exposed: SfxVolumeDb]
├── UI                [Exposed: UiVolumeDb]
└── Voice             [Exposed: VoiceVolumeDb]

AudioSource nhạc -> outputAudioMixerGroup = MusicDuck
```

Trong Audio Mixer, tạo hai **Snapshots**:

- `Gameplay`: MusicDuck Attenuation = **0 dB**.
- `Dialogue`: MusicDuck Attenuation = **-10 dB**.

Đảm bảo những tham số khác trong snapshot không vô tình biến đổi một bus khác nếu không muốn. Snapshot điều khiển **MusicDuck gain không expose**, còn người chơi điều khiển **Music group gain đã expose**.

Nếu người chơi chọn Music `-12 dB`, ở Gameplay đường nhạc có tổng attenuation xấp xỉ `-12 + 0 = -12 dB`; khi thoại xuất hiện thì khoảng `-12 + (-10) = -22 dB`, **bỏ qua effect và tín hiệu trộn khác**. Khi thoại kết thúc, về `-12 dB` chứ không về `0 dB`.

### 8.3. Chuyển snapshot bằng C#

Tạo file **`DialogueAudioDucking.cs`**:

```csharp
using UnityEngine;
using UnityEngine.Audio;

public sealed class DialogueAudioDucking : MonoBehaviour
{
    [SerializeField] private AudioMixerSnapshot gameplay;
    [SerializeField] private AudioMixerSnapshot dialogue;
    [SerializeField, Min(0f)]
    private float transitionSeconds = 0.25f;

    private int activeDialogueCount;

    public void DialogueStarted()
    {
        activeDialogueCount++;

        if (activeDialogueCount == 1 && dialogue != null)
            dialogue.TransitionTo(transitionSeconds);
    }

    public void DialogueEnded()
    {
        if (activeDialogueCount <= 0)
        {
            Debug.LogWarning(
                "DialogueEnded được gọi không khớp Started.", this);
            return;
        }

        activeDialogueCount--;

        if (activeDialogueCount == 0 && gameplay != null)
            gameplay.TransitionTo(transitionSeconds);
    }

    public void ResetToGameplay()
    {
        activeDialogueCount = 0;
        if (gameplay != null)
            gameplay.TransitionTo(transitionSeconds);
    }
}
```

**Cách dùng:** khi Dialogue Manager bắt đầu phát một cuộc hội thoại cần ưu tiên thoại, gọi `DialogueStarted()`; khi toàn bộ hội thoại kết thúc/hủy, gọi `DialogueEnded()`. Nếu có hai đoạn thoại chồng nhau, `activeDialogueCount` giúp không khôi phục nhạc ngay khi đoạn đầu kết thúc. **Đếm đúng cặp Started/Ended** và reset có kiểm soát khi scene unload.

**Giới hạn:** hệ đếm này giả định các hội thoại tạo/huỷ theo cặp. Trong game phức tạp, nên dùng **token/handle** thay vì chỉ tăng/giảm count để chống release trùng, và nên đặt một audio context owner ưu tiên **Pause/Cutscene/Dialogue/Gameplay**. Nếu nhiều hệ độc lập cùng gọi `Snapshot.TransitionTo`, snapshot cuối cùng được yêu cầu có thể thắng; cần giải quyết ưu tiên thay vì xem mỗi gọi là một lớp gain tự cộng.

## 9. Định tuyến AudioSource khi spawn prefab

### 9.1. Thiết lập trong prefab là ưu tiên đơn giản nhất

Với một prefab `BulletImpactSfx`, thêm `AudioSource`, kéo output về `SFX/Weapons`, đặt Spatial Blend phù hợp và gán clip. Những prefab của enemy, weapon hoặc môi trường nên có định tuyến đúng ngay trong prefab để không cần tìm mixer bằng tên ở runtime.

Khi cần route bằng C#, tạo **`AudioSourceMixerRoute.cs`**:

```csharp
using UnityEngine;
using UnityEngine.Audio;

[RequireComponent(typeof(AudioSource))]
public sealed class AudioSourceMixerRoute : MonoBehaviour
{
    [SerializeField] private AudioMixerGroup outputGroup;
    private AudioSource source;

    private void Awake()
    {
        source = GetComponent<AudioSource>();

        if (outputGroup == null)
        {
            Debug.LogWarning(
                "Chưa gán output AudioMixerGroup: " + name,
                this);
            return;
        }

        source.outputAudioMixerGroup = outputGroup;
    }
}
```

Mã này chỉ thay **đường đi âm thanh**, không đổi volume, không tự Play và không tự tạo AudioMixerGroup. Gán output Group asset chính xác trong Inspector. Nếu dùng một hệ audio factory/pool, owner có thể set `outputAudioMixerGroup` tại lúc lấy source ra từ pool, sau đó đảm bảo reset khi trả về.

**Cẩn thận với helper phát âm thanh tức thời:** `AudioSource.PlayClipAtPoint` tạo một AudioSource tạm theo cơ chế của Unity; không tự đảm bảo nó được route vào `SFX` của dự án. Nếu cần mọi hiệu ứng tuân thủ SFX slider, nên dùng **prefab/audio pool/service** đã gán AudioMixerGroup. Cũng không phát `PlayOneShot` từ một AudioSource đã route nhầm Music nếu clip là tiếng súng.

### 9.2. PlayOneShot và giới hạn số nguồn

`AudioSource.PlayOneShot(clip, volumeScale)` phù hợp cho nhiều SFX ngắn mà không cần thay `AudioSource.clip` mỗi lần; clip vẫn đi qua **Output Group của AudioSource**. `volumeScale` là hệ số bổ sung cho clip đang phát, không phải user SFX slider.

Nếu súng tự động phát 15 phát/s và mỗi âm kéo dài 0,6 s, xấp xỉ **9 clip** có thể đang chồng ở trạng thái đều (`15 × 0.6 = 9`), chưa kể explosion, footstep, UI. Khi có nhiều NPC, số voice/chi phí trộn sẽ tăng. Cân nhắc:

- Polyphony limit theo loại âm, ví dụ giới hạn số bước chân nghe rõ đồng thời.
- Khoảng cách/priority/virtualization của AudioSource phù hợp gameplay.
- Không phát hai lần cùng một sự kiện bởi animation event **và** gameplay event nếu cả hai gọi Sound Service.
- Dùng một nguồn/nhóm cho loop ambience hoặc music; không tạo một bản nhạc nền trùng mỗi lần load scene.

**Pooling giảm chi phí tạo GameObject/AudioSource**, không miễn phí việc giải mã, trộn, hiệu ứng mixer và phát nhiều clip cùng lúc.

## 10. Pause, mute, snapshot và đổi scene

Các tình huống này liên quan nhưng có **quy tắc âm thanh khác nhau**:

| Tình huống | Hướng điều khiển | Lỗi hay gặp |
| --- | --- | --- |
| Người chơi giảm Music | `MusicVolumeDb` đã expose + lưu preference. | Snapshot hoặc code reset về 0 dB sau cutscene. |
| Người chơi muốn tắt toàn bộ âm | Master slider/mute behavior có chủ đích. | Nhầm -80 dB với vô âm tuyệt đối mà không test. |
| Mở Pause Menu | Pause snapshot giảm SFX/Music tùy thiết kế; vẫn giữ UI click nếu cần. | `Time.timeScale=0` nhưng âm thanh vẫn chạy ngoài ý muốn. |
| Trong đoạn thoại | Snapshot duck MusicDuck -10 dB. | Ghi đè Music slider hoặc không khôi phục khi thoại hủy. |
| Game đưa ra màn kết quả | Chuyển nhạc mới/fade nguồn nhạc, snapshot theo screen owner. | Có hai nhạc nền cùng phát sau scene load. |
| Thiết bị bị tạm ngưng | Lưu settings và xử lý app pause/focus theo platform. | Ghi PlayerPrefs mỗi frame hoặc mất lựa chọn. |

### 10.1. Time.timeScale và AudioListener.pause

`Time.timeScale = 0` ảnh hưởng cơ chế thời gian scaled của gameplay nhưng **không phải** một lệnh tổng quát “dừng mọi âm thanh”. `AudioListener.pause` có hành vi tạm dừng âm thanh ở tầng listener theo API; `AudioSource.ignoreListenerPause` có thể cho phép các nguồn như UI vẫn hoạt động khi cần.

Chọn **một pause policy**:

- Game puzzle: nhạc vẫn phát, SFX gameplay giảm, UI hoạt động → có thể dùng snapshot và gate gameplay events.
- Game hành động: music/ambience tiếp tục rất nhỏ nhưng không phát thêm combat SFX khi pause → snapshot + ngừng tạo event.
- Game yêu cầu dừng hoàn toàn âm thanh theo timeline → xem `AudioListener.pause`/`AudioSource.Pause()` và các trường hợp UI/voice phải ngoại lệ.

**Không bật cả AudioListener.pause và dùng snapshot làm nền mà không test thứ tự khôi phục.** Snapshot có thể vẫn chuyển trạng thái nhưng listener đang pause; khi resume, tín hiệu có thể trở lại ở mix mới. Phải xác định trách nhiệm của game state owner.

### 10.2. Audio source sống qua nhiều scene

Music thường phát liên tục qua loading screen, có thể dùng một AudioManager được giữ bằng `DontDestroyOnLoad`. Nhưng nếu mỗi scene đều instantiate thêm một manager, sẽ có **hai bản nhạc trùng**. Cần cơ chế **single owner / duplicate prevention**, và đảm bảo audio settings được load/áp một lần trước khi nhạc phát.

Đối với AudioSource trên prefab ngắn hạn, khi scene unload hoặc object pool reset cần dừng clip và khôi phục volume/pitch/output group nếu chúng bị thay tạm. **Một SFX cũ không được tiếp tục phát như thuộc scene mới chỉ vì prefab pool còn sống** nếu gameplay không mong muốn.

## 11. Kiểm soát chất lượng trộn và đo hiệu năng

### 11.1. Clipping, loudness và headroom

Khi nhiều tín hiệu cộng lại, đầu ra có thể lớn hơn ngưỡng mà audio pipeline/output xử lý sạch. **Đừng giải quyết bằng cách giảm slider của người chơi**; đó là sở thích, không phải biện pháp mastering.

Một quy trình hợp lý:

1. Chuẩn hóa mức clip/loudness theo nhóm: UI click không nên gây giật mình so với music.
2. Giữ headroom cho lúc nhiều gunshot/explosion đồng thời.
3. Chọn giới hạn polyphony; cần thiết mới cân nhắc compressor/limiter trên bus phù hợp.
4. So trên **loa điện thoại, tai nghe và loa PC** ở mức nghe an toàn; tránh ép mọi thiết bị cùng một con số volume.
5. Đo trong cảnh hỗn loạn nhất, không chỉ nghe một clip đơn lẻ trong Inspector.

`AudioMixerGroup` có thể có các **DSP effects** như EQ, compressor, reverb, send/receive tùy phiên bản. Mỗi hiệu ứng và số nguồn đi qua đều có chi phí CPU/latency nhất định. Chỉ thêm khi có mục tiêu nghe được và đo rõ.

### 11.2. Audio import cũng quyết định chi phí

| Loại audio | Cấu hình Import nên cân nhắc | Đánh đổi |
| --- | --- | --- |
| **Nhạc nền dài** | Streaming/Compressed In Memory theo nền tảng và kích thước; kiểm tra preload. | Streaming giảm nhu cầu giữ toàn bộ PCM nhưng dùng I/O/decoder và có thể tăng latency. |
| **SFX ngắn, gọi thường xuyên** | Decompress On Load hoặc compression phù hợp phần cứng/bộ nhớ. | Giảm decode lúc phát nhưng tăng RAM. |
| **Thoại** | Theo thời lượng, ngôn ngữ, tần suất và deadline playback. | Nhiều file thoại tăng dung lượng/đọc dữ liệu. |
| **UI click cực ngắn** | Preload và cách phát ít latency theo ngân sách. | Dùng hàng trăm biến thể không cần thiết có thể tăng memory. |

**Mixer không sửa được mọi latency.** Nếu UI click trễ vì clip chưa nạp hoặc audio backend bị nghẽn, kéo UI Volume cao hơn không giúp gì. Cần kiểm tra AudioClip Load Type, preload/decoder, số voice, sample rate, DSP buffer và platform.

### 11.3. Đo bằng Profiler và Audio Mixer

| Chỉ số/công cụ | Cần xem | Dấu hiệu |
| --- | --- | --- |
| **Audio Profiler module** | Voice count, audio CPU/DSP, audio memory/load theo hỗ trợ phiên bản. | Tăng khi nhiều NPC và VFX SFX đồng thời. |
| **Audio Mixer Editor** | Meters/gain của Master và groups khi Play. | Nhạc/SFX đi sai bus, gain/clipping bất thường. |
| **CPU Profiler** | Thời gian script gọi Play/Instantiate/pooling. | Spike khi spawning âm thanh mỗi frame. |
| **Build/Memory Profiler** | Clip memory, stream/decode và asset footprint. | Nhạc dài Decompress On Load gây RAM tăng. |
| **Player build** | Latency, âm lượng, lỗi mute/snapshot trên PC/Android. | Sự khác nhau từ DSP buffer, thiết bị và import format. |

**Không đếm AudioSource components rồi coi đó là số voice đang phát.** Một AudioSource có thể phát nhiều `PlayOneShot` chồng nhau; một source có thể inactive/virtual. Số **real/virtual voices** phụ thuộc Audio Settings, ưu tiên nguồn, giới hạn phần cứng và hệ thống âm thanh của Unity. Khi đo, nêu rõ mình đang thống kê components, voice đang chạy hay voice đã được virtualize.

### 11.4. Cách đo tái lập

1. Tạo cảnh thử có nhạc nền, thoại và 1/10/50 nguồn SFX như các mức tải giả định.
2. Giữ âm lượng hệ điều hành/thiết bị ở một mức phù hợp, không cực đại, cố định khi so.
3. Ghi Unity version, platform, clip import setting, sample rate, DSP buffer, mixer effects và voice limits.
4. Chạy player build; kiểm tra clip tải lần đầu và khi đã warm-up.
5. So ảnh chụp mixer gain/Profiler và nhận xét nghe: tiếng thoại có rõ khi Music giảm -10 dB không? Có clipping không?
6. Chỉ thay **một yếu tố mỗi phép thử**: bus routing, snapshot, clip load type, effect hay voice count.

## 12. Các lỗi thường gặp và thứ tự kiểm tra

| Triệu chứng | Nguyên nhân khả dĩ | Việc kiểm tra |
| --- | --- | --- |
| Slider Music đổi nhưng nhạc vẫn to như cũ | AudioSource không route vào Music, sai mixer asset hoặc tham số chưa expose. | AudioSource.Output, Audio Mixer Editor, `SetFloat` trả bool. |
| Slider nửa thanh mà nhạc gần như tắt | Ánh xạ sai, ví dụ lấy slider 0..1 nhân trực tiếp thành -80..0 dB. | Kiểm tra `20 log10(v)` và các giá trị 0.5 = -6.02 dB. |
| Slider Music 0.5 làm nhạc to hơn | `SetFloat(..., 0.5)` đặt +0.5 dB. | Chuyển sang dB trước khi gọi. |
| Volume = 0 sinh NaN/-Infinity | Tính `log10(0)`. | Clamp đầu vào trước phép log và dùng ngưỡng -80 dB. |
| SetFloat trả false | Không có exposed parameter hoặc sai tên chính xác. | Xem danh sách Exposed Parameters, không dùng group name. |
| SFX nghe nhỏ khi đứng xa nhưng UI bình thường | AudioSource 3D rolloff/spatial blend, không phải bus SFX. | AudioListener, position, min/max distance và rolloff curve. |
| Cả Music/SFX đều nhỏ khi chỉ kéo SFX | Nguồn gán nhầm bus hoặc code đã động chạm Master. | Kiểm tra route và tham số SetFloat. |
| Nhạc lớn trở lại khi thoại kết thúc | Ducking script set Music gain về 0 dB, bỏ user setting. | Tách Music user gain và MusicDuck snapshot gain. |
| Nhạc không giảm khi snapshot đổi | Gain bị expose/SetFloat, nguồn route thẳng vào Music thay vì MusicDuck. | Kiểm tra bus phụ và parameter ownership. |
| UI click không nghe trong Pause | `AudioListener.pause` đang bật hoặc AudioSource bị pause; UI group/mute sai. | Pause policy, ignoreListenerPause và routing. |
| Menu Settings mở lần đầu mới áp âm lượng | Service nằm trên panel inactive, Start chưa chạy. | Đặt settings owner active trước khi phát audio. |
| Chuyển scene làm music phát hai lần | Hai AudioManagers tồn tại đồng thời. | Single owner, duplicate prevention, DontDestroyOnLoad. |
| Có hai tiếng súng mỗi phát | Cả animation event và gameplay gọi phát, hoặc nhiều listeners. | Chỉ một hệ thống sở hữu event, log source/play requests. |
| Nhạc bị giật khi chuyển scene | Clip load/streaming, tạo và hủy nguồn, chưa preload. | Kiểm tra import load type, persistent source, Audio Profiler. |
| Audio CPU tăng khi combat đông | Nhiều voices, DSP effects, clip decode hoặc pool chưa kiểm soát. | Profiler, voice limits, giảm polyphony/FX. |
| Android nghe khác PC | Thiết bị/driver, speaker, import settings, mixer, DSP buffer. | Kiểm tra player build và test bằng thiết bị thật. |

## 13. Bài thực hành: thiết kế mix cho game hành động

**Tình huống giả định:** Một game Unity 3D `ArenaMix` phát hành **PC và Android**, có nhạc nền, tiếng bước chân/súng, âm bấm UI và thoại. Nhóm muốn người chơi tự chỉnh **Master, Music, SFX, UI, Voice** trong Settings. Khi thoại diễn ra, music cần giảm **10 dB** so với mức người chơi đã chọn, sau đó trở về đúng lựa chọn cũ. Game có thể tạm dừng nhưng UI click vẫn cần nghe được. Mỗi nhân vật AI có thể tạo tiếng súng liên tiếp, do đó cần kiểm tra số voice.

**Cấu hình thiết kế cho bài:**

| Đường âm | Bus | Mức người chơi ban đầu `v` | Trạng thái |
| --- | --- | ---: | --- |
| Music | Master → Music → MusicDuck | 0.25 | Có snapshot ducking -10 dB. |
| Gunshot/Footstep | Master → SFX | 0.50 | Nhận spatial attenuation theo AudioSource. |
| Button click | Master → UI | 0.80 | Cần phát trong Pause. |
| Dialogue | Master → Voice | 1.00 | Không bị ducking nhạc ảnh hưởng. |
| Master | Master | 1.00 | Điều khiển toàn bộ đầu ra của mixer. |

**Yêu cầu:**

1. Vẽ cây AudioMixer có **Master/Music/MusicDuck/SFX/UI/Voice**, chỉ ra output group cho mỗi AudioSource.
2. Cho công thức đổi slider `v = 0.25` thành mixer gain; làm tương tự với `v = 0.50` và `v = 0.80`. Giải thích vì sao `SetFloat("SfxVolumeDb", 0.50f)` không phải SFX 50%.
3. Nếu Music player gain xấp xỉ `-12.04 dB`, snapshot Dialogue đặt MusicDuck `-10 dB`, **tổng attenuation danh mục Music** là bao nhiêu trước Master/FX? Khi thoại kết thúc, phải khôi phục giá trị nào?
4. Mô tả chính xác các thao tác **Expose** năm volume parameters trong Audio Mixer Editor và cách xác minh `SetFloat` trả true.
5. Phân tích vì sao phải load User Preferences **trước khi bắt đầu âm thanh đáng nghe** và vì sao không gọi `PlayerPrefs.Save` ở mỗi sự kiện kéo Slider.
6. Đề xuất quy tắc **Pause** để UI click còn phát, nhạc giảm, gameplay không tạo thêm gunshot; nêu khi nào chọn snapshot và khi nào dùng `AudioListener.pause`.
7. Giả sử một vũ khí bắn **12 phát/giây**, mỗi âm súng sống trung bình **0,5 s** và không giới hạn voice: ước lượng số tiếng súng có thể chồng ở trạng thái ổn định. Nếu **10 NPC** bắn như vậy, con số xấp xỉ là bao nhiêu?
8. Liệt kê tối thiểu **sáu test** gồm route SFX/Voice/UI, slider 0 và 0.5, snapshot ducking + restore, scene reload, Pause, đa nguồn `PlayOneShot` và player build Android.

### Gợi ý tự đối chiếu

- `20 log10(0.25) ≈ -12.04 dB`; `20 log10(0.50) ≈ -6.02 dB`; `20 log10(0.80) ≈ -1.94 dB`. `SetFloat(..., 0.5)` đặt **+0.5 dB**, không đặt 50% biên độ.
- Khi thoại, Music tổng gain theo đường đơn giản là `-12.04 + (-10) = -22.04 dB`. Khi thoại kết thúc, MusicDuck về `0 dB` và **Music user volume vẫn -12.04 dB**, không bị reset về 0 dB.
- Bus MusicDuck không expose gain; snapshot chỉ fade nó. Exposed parameter MusicVolumeDb thuộc nhóm Music do Settings Service sở hữu.
- Một NPC: `12 × 0.5 = 6` tiếng chồng xấp xỉ; 10 NPC cùng bắn: `10 × 6 = 60` tiếng chồng **trước virtualization, giới hạn voice, ưu tiên nguồn hoặc dừng âm**. Đây là ước lượng, không phải số real voices Unity bắt buộc trộn.
- Pause là trạng thái gameplay riêng; snapshot và quy tắc phát SFX phải đồng bộ, không coi `Time.timeScale=0` là lệnh mute mọi nguồn.
- Test đúng không chỉ là nhìn Slider/Inspector: phải nghe, theo dõi mixer gain, kiểm tra Audio Profiler và thử trên PC/Android thật.

## 14. Checklist triển khai AudioMixer cho game

- [ ] Có AudioMixer Asset với một cây bus dễ hiểu: Master, Music, SFX, UI, Voice và subgroup thật sự cần.
- [ ] AudioSource/prefab/audio pool được gán đúng `outputAudioMixerGroup`.
- [ ] Master gain và các bus ở mức hợp lý, không tăng tất cả để bù clip/mastering thiếu headroom.
- [ ] Exposed parameter tên duy nhất, khớp **chính xác** với tham số được C# `SetFloat`.
- [ ] Slider `0..1` được chuyển qua `20log10(v)`, xử lý biên `v=0` không gọi log10(0).
- [ ] Giá trị Volume Settings có owner duy nhất và được load trước khi game phát audio cần giữ mức người chơi.
- [ ] `PlayerPrefs` hoặc hệ save được ghi hợp lý; không `Save` xuống đĩa mỗi frame kéo slider.
- [ ] User volume và ducking được tách tầng; snapshot không ghi đè Music slider.
- [ ] Dialogue/Pause/Cutscene có audio context owner và quy tắc ưu tiên/khôi phục rõ ràng.
- [ ] UI audio vẫn hoạt động theo yêu cầu khi gameplay pause, không dùng Time.timeScale làm mute.
- [ ] Spatial Blend, distance rolloff và AudioListener của âm 3D được kiểm tra độc lập với bus volume.
- [ ] Giới hạn đa nguồn, `PlayOneShot`, voice priority và pooling phù hợp cảnh combat.
- [ ] Clip import/load type, decoder/streaming, DSP effects và audio CPU/memory được đo.
- [ ] Có test slider 0/0.5/1, đổi scene, app pause/resume, snapshot, mute và lỗi routing.
- [ ] Đã test âm lượng/độ rõ UI/Voice/Music, clipping và hiệu năng trên PC/Android player build.

**Ghi nhớ:** **AudioSource** phát âm thanh, **AudioMixerGroup** nhận và xử lý theo danh mục, **Master** tổng hợp, **Exposed Parameter** cho slider điều chỉnh bằng C# và **Snapshot** phục vụ trạng thái tạm thời. Muốn game nghe nhất quán, hãy route đúng bus, dùng dB đúng nghĩa, không ghi đè mức người chơi khi ducking, và đo cả chất lượng nghe lẫn voice/CPU trên thiết bị phát hành.

## Tài liệu tham khảo chính thức

- [Unity Manual — Audio Mixer](https://docs.unity3d.com/Manual/AudioMixer.html): cây nhóm, effects, snapshots và workflow.
- [Unity Manual — Audio Mixer Groups](https://docs.unity3d.com/Manual/AudioMixerGroups.html): cấu trúc bus/group và đường đi âm thanh.
- [Unity Manual — Audio Mixer Snapshots](https://docs.unity3d.com/Manual/AudioMixerSnapshots.html): chuyển mix theo ngữ cảnh.
- [Unity Scripting API — AudioMixer](https://docs.unity3d.com/ScriptReference/Audio.AudioMixer.html): `SetFloat`, `GetFloat`, `FindSnapshot`.
- [Unity Scripting API — AudioMixer.SetFloat](https://docs.unity3d.com/ScriptReference/Audio.AudioMixer.SetFloat.html): exposed parameter, tên và thời điểm gọi.
- [Unity Scripting API — AudioMixerSnapshot.TransitionTo](https://docs.unity3d.com/ScriptReference/Audio.AudioMixerSnapshot.TransitionTo.html): fade snapshot.
- [Unity Scripting API — AudioSource](https://docs.unity3d.com/ScriptReference/AudioSource.html): `outputAudioMixerGroup`, `PlayOneShot`, `volume` và thiết lập 3D.
- [Unity Scripting API — AudioListener](https://docs.unity3d.com/ScriptReference/AudioListener.html): listener volume/pause.
- [Unity Scripting API — PlayerPrefs](https://docs.unity3d.com/ScriptReference/PlayerPrefs.html): lưu thiết lập người chơi.
- [Unity Manual — Audio Clip](https://docs.unity3d.com/Manual/class-AudioClip.html): import/compression/load type và streaming.
- [Unity Manual — Profiler Audio module](https://docs.unity3d.com/Manual/ProfilerAudio.html): phân tích voice/CPU/memory âm thanh.

> Menu, hiệu ứng DSP, phạm vi volume/attenuation, audio profiler counters và hành vi snapshot có thể khác theo Unity version, nền tảng và cấu hình mixer. Khi đưa vào game thật, đối chiếu tài liệu **đúng phiên bản Unity Editor**, lắng nghe bằng thiết bị phù hợp và kiểm chứng trên player build của nền tảng đích.
