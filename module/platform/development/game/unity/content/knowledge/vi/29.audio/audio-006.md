# Đồng bộ âm thanh với animation, vật lý và sự kiện trò chơi

Một tiếng bước chân phát quá sớm, tiếng kiếm va chạm vang trước khi trúng mục tiêu hay tiếng chiến thắng lặp hai lần đều khiến trò chơi Unity thiếu thuyết phục. Khó khăn không chỉ nằm ở việc gọi `AudioSource.Play()`, mà ở câu hỏi **hệ thống nào xác nhận thời điểm phát âm thanh**: mốc trong clip animation, va chạm của physics hay một sự kiện gameplay đã được kiểm tra hợp lệ?

Trong module **GAME_UNITY**, bài này kết nối `Animator`, `Animation Event`, `Rigidbody2D`/`Rigidbody`, `MonoBehaviour`, `AudioSource`, `AudioMixer` và dữ liệu sự kiện C# để xây dựng hiệu ứng âm thanh nhất quán. Các ví dụ dùng Unity 2D cho bước chân và va chạm, nhưng nguyên tắc tương đương với vật lý 3D; tên thuộc tính và một số công cụ âm thanh có thể khác theo phiên bản Unity và nền tảng build.

## 1. Chọn đúng nguồn thời điểm phát âm thanh

Không phải âm thanh nào cũng nên do `Animation Event` hoặc `OnCollisionEnter2D` phát. Phân loại theo **ý nghĩa của tín hiệu**, không chỉ theo nơi dễ chèn code:

| Âm thanh | Nguồn sự kiện nên cân nhắc | Vì sao |
| --- | --- | --- |
| Bước chân đặt xuống đất | Mốc chân tiếp đất trong animation, có kiểm tra grounded/moving | Cần bám nhịp hình ảnh thay vì timer ngẫu nhiên |
| Tiếng gió khi vung kiếm (*whoosh*) | Animation Event tại khung vung kiếm | Dù không đánh trúng, vũ khí vẫn chuyển động |
| Tiếng đánh trúng và nhân vật đau | Hệ thống combat xác nhận hit/damage hợp lệ | Không phát tiếng trúng đích khi vung hụt hoặc mục tiêu bất tử |
| Thùng gỗ rơi xuống sàn | Collision/impact có ngưỡng tốc độ | Sự kiện phụ thuộc chuyển động và vật lý, không phụ thuộc clip |
| Nhặt vật phẩm, mở khóa cửa, hoàn thành nhiệm vụ | Event nghiệp vụ sau khi hành động thành công | Không bị phát hai lần khi animation/UI lặp |
| Nhạc chuyển cảnh hoặc âm thanh trúng nhịp | Audio DSP timeline, kết hợp trạng thái màn chơi | Cần đồng bộ thời gian chặt hơn nhịp render frame |

Một hành động có thể cần **nhiều lớp âm thanh**. Ví dụ đòn chém gồm `Whoosh` khi bắt đầu vung kiếm và `Impact` **chỉ khi** hệ thống va chạm/chiến đấu xác nhận trúng mục tiêu. Không nên gắn cả hai vào cùng một frame animation vì clip đánh vẫn chạy cả khi hụt.

### 1.1. Ba loại “đồng hồ” cần phân biệt

```text
Update / Animator     : cập nhật hình ảnh và sự kiện theo nhịp frame
FixedUpdate / Physics : mô phỏng va chạm theo các bước thời gian vật lý
Audio DSP             : bộ trộn và lịch phát âm thanh theo thời gian audio
```

- `Update` và nhiều callback animation chạy theo vòng cập nhật của Unity; nếu frame chậm, thời điểm callback nhìn từ người chơi có thể dao động.
- `FixedUpdate` chạy theo nhịp vật lý cố định cấu hình trong project; một frame render có thể có 0, 1 hoặc nhiều bước physics. Callback collision thuộc kết quả mô phỏng, không đồng nghĩa một mẫu âm thanh sẽ bắt đầu đúng tại mili giây va chạm vật lý.
- `AudioSettings.dspTime` là mốc thời gian dạng `double` do hệ thống audio cung cấp, dùng với `AudioSource.PlayScheduled` khi cần lập lịch trước một điểm chính xác trong timeline audio.

**`Time.timeScale = 0` không phải nút mute audio**: nó ảnh hưởng thời gian mô phỏng gameplay nhưng không tự động dừng toàn bộ âm thanh đang phát. Khi pause, phải có chính sách riêng cho nhạc, SFX, UI và `AudioListener.pause`/AudioMixer nếu cần. Ngược lại, DSP scheduling **không tự làm hình ảnh chính xác tới từng sample audio**: animation vẫn chịu độ phân giải frame.

## 2. Cấu trúc AudioSource và phối âm trong scene

Trong Unity, `AudioClip` là dữ liệu âm thanh, `AudioSource` phát clip và `AudioListener` nhận âm thanh trong không gian. Có thể route AudioSource tới `AudioMixerGroup` để điều khiển tập trung âm lượng hoặc hiệu ứng.

Một cấu trúc đơn giản:

```text
AudioMixer
├── Music   : nhạc nền/chuyển cảnh
├── SFX     : bước chân, va chạm, vũ khí, kẻ địch
└── UI      : click, confirm, pause

Scene / GameObject
├── MainCamera (AudioListener, thường chỉ một listener hoạt động)
├── MusicController (AudioSource → Music)
├── Player
│   └── CharacterAudio (AudioSource → SFX)
├── FallingCrate (Rigidbody2D, Collider2D, AudioSource → SFX)
└── UI (AudioSource → UI)
```

Đặt `Play On Awake = false` cho nguồn chỉ phát theo sự kiện; gán `Output` đúng mixer group, chỉnh `Volume`, `Pitch`, `Spatial Blend` và khoảng cách cho loại âm thanh tương ứng:

- UI và nhạc nền thường dùng **2D** (`Spatial Blend = 0`) để không bị giảm âm lượng vì vị trí trong world.
- Tiếng động trong scene 3D thường dùng **3D** (`Spatial Blend = 1`), kiểm tra rolloff, `minDistance`, `maxDistance`, orientation và vị trí `AudioListener`.
- Game 2D có thể dùng âm thanh 2D hoặc thiết kế vị trí 3D theo mặt phẳng game; không mặc định mọi `AudioSource` có `Spatial Blend = 1` mới đúng.
- Nếu âm thanh phải **theo nhân vật chuyển động**, đặt emitter trên object phù hợp. Nếu vật thể bị hủy ngay khi sự kiện xảy ra, cần nguồn âm thanh có vòng đời độc lập hoặc pool thay vì hủy emitter cùng lúc.

`AudioSource.PlayOneShot(clip, volumeScale)` thích hợp cho SFX ngắn và có thể chồng nhiều tiếng trên cùng nguồn; `AudioSource.Play()` phát `source.clip` và phù hợp cho một luồng âm thanh được điều khiển bằng source. `PlayOneShot` **không tạo thêm GameObject** nhưng các one-shot có thể chồng lên nhau, vượt số voice thực tế và gây quá tải nếu phát không giới hạn.

## 3. Đồng bộ tiếng bước chân và vung kiếm với Animation Event

**Animation Event** là một mốc đặt trên `AnimationClip`; khi clip được phát và đi qua mốc đó, Unity có thể gọi một phương thức tương thích trên component của GameObject phát animation. Mốc nên nằm ở **tư thế chân đặt đất** hoặc **khung vũ khí vung qua không khí**, không nhất thiết ở đầu clip.

### 3.1. Tạo event trong Unity Editor

1. Tạo `Animator Controller` có clip `Run`, `Attack` và gắn cho nhân vật.
2. Mở **Window → Animation → Animation**, chọn object cùng clip cần chỉnh.
3. Di chuyển timeline tới thời điểm chân chạm mặt đất trong clip `Run`; thêm event gọi `AnimationFootstep`. Với một chu kỳ có hai bước, thường có hai mốc tương ứng chân trái và phải.
4. Trong clip `Attack`, tạo event `AnimationSwing` tại thời điểm lưỡi kiếm đang quét qua.
5. Gắn script xử lý event trên GameObject nhận sự kiện animation (thường cùng object chứa `Animator`), cấu hình `AudioSource` và các clip qua Inspector.
6. Phát thử ở nhiều tốc độ `Animator.speed` và khi chuyển state/interrupt, so sánh âm thanh với hình ảnh trong Game view.

**Không đặt tiếng đánh trúng ở `AnimationSwing`.** Animation không tự biết đòn đánh đã trúng; sự kiện gây sát thương phải đến từ quy tắc combat và kiểm tra collision/hitbox thực tế.

### 3.2. Ví dụ CharacterAnimationAudio.cs

```csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class CharacterAnimationAudio : MonoBehaviour
{
    [SerializeField] private AudioSource source;
    [SerializeField] private AudioClip[] footstepClips;
    [SerializeField] private AudioClip swingClip;

    [SerializeField, Min(0f)] private float minimumMoveSpeed = 0.1f;
    [SerializeField, Min(0f)] private float footstepCooldown = 0.08f;

    private bool grounded;
    private float horizontalSpeed;
    private float nextFootstepTime;

    private void Awake()
    {
        if (source == null)
            source = GetComponent<AudioSource>();
    }

    // Motor/ground-check của nhân vật gọi mỗi khi có trạng thái mới.
    public void SetMotionState(bool isGrounded, float speed)
    {
        grounded = isGrounded;
        horizontalSpeed = Mathf.Abs(speed);
    }

    // Tên được chọn trong Animation Event của clip Run.
    public void AnimationFootstep()
    {
        if (!isActiveAndEnabled || source == null ||
            !grounded || horizontalSpeed < minimumMoveSpeed ||
            Time.time < nextFootstepTime ||
            footstepClips == null || footstepClips.Length == 0)
            return;

        int index = Random.Range(0, footstepClips.Length);
        AudioClip clip = footstepClips[index];

        if (clip == null) return;

        nextFootstepTime = Time.time + footstepCooldown;
        source.PlayOneShot(clip);
    }

    // Tên được chọn trong Animation Event của clip Attack.
    public void AnimationSwing()
    {
        if (!isActiveAndEnabled || source == null || swingClip == null)
            return;

        source.PlayOneShot(swingClip);
    }
}
```

Ở đây, `SetMotionState` được **motor/ground-check** cung cấp, không lấy `Animator` làm nguồn chân lý cho việc nhân vật có chạm đất thật không. Ví dụ minh họa thời gian gameplay mặc định của Animator; nếu game cho Animator chạy theo **unscaled time trong pause**, cần bổ sung cờ chặn gameplay để không phát bước chân khi đang mở menu.

Các điểm cần hiểu:

- **Mốc animation cho đúng nhịp hình**; điều kiện `grounded` và `horizontalSpeed` loại bước chân không hợp lệ khi clip đang pha trộn state hoặc nhân vật bị nâng khỏi mặt đất.
- `footstepCooldown` làm giảm phát trùng khi hai animation/event bị kích hoạt sát nhau; giá trị 0,08 giây chỉ là **ví dụ**, phải chỉnh theo tốc độ bước chân thật.
- `PlayOneShot` cho phép tiếng bước chân trước còn ngân trong khi bước sau được phát. Tuy nhiên, không nên phát hàng trăm one-shot không kiểm soát ở mỗi frame.
- Chọn ngẫu nhiên một clip tạo đa dạng âm sắc; nếu muốn tránh hai lần liên tục trùng clip, có thể lưu index cuối và chọn lại trong tập hợp đủ lớn. Không nhất thiết áp dụng cho VFX/audio quy mô nhỏ.
- Khi nhân vật chuyển từ `Run` sang `Jump` hoặc animation bị interrupt, clip `Run` có thể không đi qua event mong muốn. Đối với gameplay **cần có âm thanh để báo hiệu quy tắc**, hãy dùng event gameplay thay cho một Animation Event thuần trình bày.

**Chính xác đến đâu?** Animation Event là mốc gắn với clip và thường được xử lý theo cập nhật Animator, nên có thể xuất hiện sai lệch theo frame hoặc khi blending. Nó phù hợp cho tiếng bước chân/tiếng vung ngắn, nhưng không thay thế lịch DSP khi cần đồng bộ nhạc theo beat ở độ chính xác cao.

## 4. Âm thanh từ vật lý: chỉ phát khi va chạm đủ mạnh

`OnCollisionEnter2D(Collision2D collision)` cho biết một va chạm vật lý 2D mới được phát hiện. Có thể dùng `collision.relativeVelocity.magnitude` làm chỉ số **tốc độ tương đối** để quyết định mức độ mạnh/yếu của âm thanh. Nó **không phải xung lực chính xác** và không phản ánh mọi chi tiết vật liệu; với vật nặng/nhẹ cần quy tắc khác nếu muốn mô phỏng hiện thực.

### 4.1. Ví dụ ImpactAudio2D.cs

```csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class ImpactAudio2D : MonoBehaviour
{
    [SerializeField] private AudioSource source;
    [SerializeField] private AudioClip impactClip;

    [SerializeField, Min(0f)] private float minimumImpactSpeed = 2f;
    [SerializeField, Min(0.01f)] private float fullVolumeSpeed = 8f;
    [SerializeField, Min(0f)] private float minimumInterval = 0.12f;

    private float nextAllowedTime;

    private void Awake()
    {
        if (source == null)
            source = GetComponent<AudioSource>();
    }

    private void OnCollisionEnter2D(Collision2D collision)
    {
        if (!isActiveAndEnabled || source == null || impactClip == null ||
            Time.time < nextAllowedTime)
            return;

        float speed = collision.relativeVelocity.magnitude;
        if (speed < minimumImpactSpeed)
            return;

        nextAllowedTime = Time.time + minimumInterval;

        float t = Mathf.InverseLerp(
            minimumImpactSpeed,
            Mathf.Max(minimumImpactSpeed + 0.01f, fullVolumeSpeed),
            speed);

        source.PlayOneShot(impactClip, Mathf.Lerp(0.25f, 1f, t));
    }
}
```

Cách thử trong Editor: gắn `Rigidbody2D` và `Collider2D` lên một thùng gỗ có `ImpactAudio2D`, tạo nền có `Collider2D`, thả thùng từ độ cao khác nhau rồi nghe. Đảm bảo các collider không được dùng như trigger nếu mong nhận `OnCollisionEnter2D`; trigger dùng các callback `OnTrigger...` khác và không có dữ liệu contact/relative velocity tương đương.

Ví dụ với `minimumImpactSpeed = 2` (đơn vị vận tốc world/giây theo quy ước dự án): va chạm tốc độ 1,2 không phát; va chạm tốc độ 3,5 phát tiếng; nếu một sự kiện va chạm khác xảy ra **0,05 giây** sau lần đầu, cooldown 0,12 giây chặn lần sau. Đây là quy tắc **chống spam âm thanh**, không phải thuật toán kiểm chứng va chạm vật lý.

**Khi nào không dùng một nguồn trên mỗi vật?** Nếu có hàng trăm mảnh vỡ, mỗi mảnh đều phát tiếng, phải giới hạn số voice/loại bớt event ít quan trọng, hoặc dùng **audio emitter pool** ở vị trí tiếp xúc. `AudioSource.PlayClipAtPoint` tiện để thử nhanh nhưng tạo GameObject tạm và tự hủy sau khi phát; gọi liên tục cho mọi mảnh vỡ có thể tạo chi phí cấp phát/khởi tạo không mong muốn.

### 4.2. Phân biệt tiếng va chạm với tiếng trúng đòn

Một projectile vừa chạm collider vừa gây sát thương có thể đi qua cả logic physics và combat:

```text
Collision/Trigger
      │
      ▼
Kiểm tra phe, hitbox, cooldown, miễn nhiễm
      │
      ├─ va vào tường/thùng ─► tiếng vật liệu/impact world
      │
      └─ trúng nhân vật hợp lệ ─► hệ thống Damage
                                      │
                                      ▼
                                  DamageApplied
                                      │
                                      ▼
                                tiếng Hit / Death
```

Không đặt cả `OnCollisionEnter2D` và `OnDamageApplied` cùng phát **một tiếng trúng kiếm** nếu đó là cùng một hit. Chỉ có **một hệ thống được quyền xác nhận sự kiện gameplay**; hệ thống khác lắng nghe và trình bày hiệu ứng. Với collision contact, vật thể có nhiều collider hoặc nhiều projectile chạm cùng lúc, có thể cần ID của hit/attack hoặc khoảng cooldown theo **cặp tác nhân** để tránh nhân đôi damage và âm thanh.

## 5. Sự kiện trò chơi: đồng bộ âm thanh với kết quả thật

Một thông báo như `EnemyDied`, `ItemCollected` hay `QuestCompleted` nên phát **sau khi** gameplay đã xác nhận trạng thái thay đổi. Âm thanh, UI và animation có thể cùng lắng nghe một sự kiện, thay vì mỗi hệ thống tự kiểm tra điều kiện và có nguy cơ cho kết quả khác nhau.

### 5.1. Ví dụ trạng thái máu không phụ thuộc AudioSource

```csharp
using System;
using UnityEngine;

public sealed class EnemyHealth : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 30;

    public event Action Damaged;
    public event Action Died;

    private int currentHealth;
    private bool dead;

    private void Awake()
    {
        currentHealth = Mathf.Max(1, maxHealth);
    }

    public void ApplyDamage(int amount)
    {
        if (dead || amount <= 0) return;

        currentHealth = Mathf.Max(0, currentHealth - amount);

        if (currentHealth == 0)
        {
            dead = true;
            Died?.Invoke(); // Lethal hit: chỉ một tín hiệu death.
        }
        else
        {
            Damaged?.Invoke();
        }
    }
}
```

`EnemyHealth` không import `AudioSource`, không cần tìm `AudioManager.Instance` và không phụ thuộc UI. Sự kiện `Died` chỉ phát một lần vì `dead` chặn các yêu cầu sát thương sau khi tử vong.

### 5.2. Component phản hồi âm thanh

```csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class EnemySoundFeedback : MonoBehaviour
{
    [SerializeField] private EnemyHealth health;
    [SerializeField] private AudioSource source;
    [SerializeField] private AudioClip hurtClip;
    [SerializeField] private AudioClip deathClip;

    private void Awake()
    {
        if (health == null)
            health = GetComponent<EnemyHealth>();
        if (source == null)
            source = GetComponent<AudioSource>();
    }

    private void OnEnable()
    {
        if (health == null) return;
        health.Damaged += PlayHurt;
        health.Died += PlayDeath;
    }

    private void OnDisable()
    {
        if (health == null) return;
        health.Damaged -= PlayHurt;
        health.Died -= PlayDeath;
    }

    private void PlayHurt()
    {
        if (source != null && hurtClip != null)
            source.PlayOneShot(hurtClip);
    }

    private void PlayDeath()
    {
        if (source != null && deathClip != null)
            source.PlayOneShot(deathClip);
    }
}
```

Gắn hai component lên enemy prefab, gán clip, rồi hệ thống combat chỉ gọi `EnemyHealth.ApplyDamage(amount)`. Như vậy **Hit → Hurt SFX**, **Lethal hit → Death SFX**, không phát cả hai khi HP về 0. Presenter animation hoặc VFX có thể subscribe riêng vào sự kiện tương ứng.

**Vòng đời rất quan trọng:** nếu một hệ thống `Destroy(enemy.gameObject)` ngay trong cùng frame `Died`, `AudioSource` nằm trên enemy có thể bị hủy trước khi phát hết tiếng chết. Có hai giải pháp:

- Để enemy tồn tại cho tới khi animation/âm thanh cần thiết kết thúc, rồi cleanup bởi hệ thống chịu trách nhiệm hủy.
- Gửi yêu cầu phát tiếng tại tọa độ hiện tại đến **audio emitter pool** có vòng đời độc lập; gameplay object có thể bị hủy ngay.

Đừng lưu `AudioSource` của một enemy vào `static` event bus mà không dọn listener. Mẫu `OnEnable`/`OnDisable` chỉ phù hợp khi feedback cần nghe trong lúc active; nếu xử lý âm thanh kể cả khi object tạm disabled, phải chọn điểm subscribe khác và cleanup khi destroy.

### 5.3. Tách sự kiện khỏi “tác động đã xảy ra”

Sự kiện `AttackStarted` có thể kích hoạt **tiếng vung vũ khí** nếu animation không phải nguồn mốc phù hợp; nhưng `AttackStarted` không khẳng định **damage thành công**. Sự kiện `DamageApplied` mới phù hợp để phát tiếng trúng đích. Việc đặt tên sự kiện theo **điều đã được xác nhận** giúp các hệ thống game không đoán ý nhau.

Với game mạng, client có thể phát âm thanh **dự đoán** để giảm độ trễ, nhưng phải có chính sách khi server bác kết quả. Không coi một event local là bằng chứng tuyệt đối của kết quả authoritative nếu game vận hành theo mô hình server authority.

## 6. Khi cần đúng beat: dùng DSP scheduling

Một sự kiện phát từ `Update`, `FixedUpdate` hay Animation Event thường đủ cho SFX gameplay, nhưng âm nhạc cần đồng bộ nhịp có thể lộ sai lệch do biến động frame rate. `AudioSource.PlayScheduled(double dspTime)` cho phép **lập lịch phát trước** tại mốc thời gian của audio engine.

Ví dụ hai nguồn phát một bài nhạc và một clip nhấn ở beat thứ năm (quy ước beat đầu là số 1):

```csharp
using UnityEngine;

public sealed class BeatCueScheduler : MonoBehaviour
{
    [SerializeField] private AudioSource musicSource;
    [SerializeField] private AudioSource cueSource;
    [SerializeField] private AudioClip musicClip;
    [SerializeField] private AudioClip cueClip;

    [SerializeField, Range(40f, 240f)] private float bpm = 120f;
    [SerializeField, Min(0.1f)] private float scheduleAhead = 0.5f;

    public void ScheduleMusicAndFifthBeat()
    {
        if (musicSource == null || cueSource == null ||
            musicClip == null || cueClip == null)
            return;

        // Clip phải sẵn sàng theo import/load policy của project.
        musicSource.Stop();
        cueSource.Stop();

        double start = AudioSettings.dspTime + scheduleAhead;
        double secondsPerBeat = 60.0 / bpm;

        musicSource.clip = musicClip;
        cueSource.clip = cueClip;

        musicSource.PlayScheduled(start);
        cueSource.PlayScheduled(start + 4.0 * secondsPerBeat);
    }
}
```

Với **120 BPM**, mỗi beat dài `60 / 120 = 0,5` giây; beat thứ năm nằm **2 giây sau beat thứ nhất**. Nếu `AudioSettings.dspTime = 100,0` giây tại lúc gọi và `scheduleAhead = 0,5`, nhạc được lên lịch ở **100,5**, cue ở **102,5** (giây trên DSP timeline). Phép tính giả định **beat thứ nhất thực sự bắt đầu đúng tại đầu file nhạc**. Nếu clip có khoảng im lặng đầu, phải trừ/bù offset hoặc dùng metadata beat grid.

**Điều kiện cần:** clip và audio data phải sẵn sàng trước thời điểm phát; `scheduleAhead` đủ lớn cho buffering/streaming trên thiết bị; hai AudioSource có cấu hình hợp lệ; không nhầm BPM với `Time.timeScale`. Nếu clip được tải bất đồng bộ, chỉ lập lịch sau khi hệ thống xác nhận clip sẵn sàng. `PlayScheduled` không tự bảo đảm animation/video frame cũng chính xác tới từng mẫu âm thanh — muốn hiển thị đúng nhịp, cập nhật visual dựa trên cùng DSP timeline và chấp nhận giới hạn độ phân giải frame.

Khi pause hoặc chuyển scene, cần quy tắc dừng/hủy lịch phát của source, ví dụ `AudioSource.Stop()`, `Pause()` hoặc logic music director phù hợp. Đừng để một cue đã lên lịch tiếp tục vang khi màn chơi đã bị unload mà không có chủ sở hữu rõ.

## 7. Tránh trễ, trùng âm và giảm hiệu năng

### 7.1. Nhận diện sai lệch và trễ âm

Âm thanh có thể trễ vì nhiều nguyên nhân:

- **Thời điểm gọi sai:** event đặt lệch khung trong AnimationClip hoặc phải đợi combat xác nhận hit.
- **Frame hitch:** main thread bị chặn do `Instantiate`, GC, loading hoặc `Awake`/script nặng.
- **Audio loading/decompression:** clip chưa preload, giải nén/tải chưa sẵn sàng tại lúc cần phát.
- **DSP buffer và phần cứng:** đầu ra âm thanh có latency; không thể loại bỏ hoàn toàn chỉ bằng cách chuyển sang `PlayScheduled`.
- **Tranh chấp voices:** quá nhiều one-shot làm mixer giới hạn, voice có thể bị virtualized hoặc ưu tiên khác.
- **Distance/spatialization:** AudioSource quá xa listener, cấu hình `Spatial Blend`/rolloff không phù hợp khiến tưởng âm bị mất.

Khi kiểm thử, so sánh **thời điểm gameplay xác nhận sự kiện**, frame animation hiển thị, thời điểm code gọi Play và âm thực nghe thấy. Đừng vội “dịch event 100 ms” trên mọi clip khi nguyên nhân là frame spike hoặc import settings.

### 7.2. Import Settings cho từng loại clip

| Nhóm clip | Hướng cân nhắc | Rủi ro |
| --- | --- | --- |
| Footstep, UI click, hit ngắn và phát thường xuyên | Dùng cách nạp/giải mã có độ trễ thấp, preload nếu phù hợp với ngân sách | Quá nhiều clip uncompressed làm tăng RAM |
| Một nhóm SFX nhiều biến thể ít gọi | Chọn nén/loading phù hợp tần suất và kích thước | Decode đúng lúc có thể tăng CPU hoặc trễ |
| Nhạc nền dài | Cân nhắc streaming/compressed theo nền tảng | I/O và buffer; phải load trước khi cần đồng bộ beat |
| Âm thanh theo vùng/cảnh | Chỉ tải khi cần, release khi không còn scene sử dụng | Giữ asset từ scene cũ gây tăng bộ nhớ |

Các tùy chọn `Load Type` như **Decompress On Load**, **Compressed In Memory**, **Streaming**, cùng `Compression Format`, `Preload Audio Data`, `Load In Background` phụ thuộc asset và nền tảng. Không có một tổ hợp tốt nhất cho mọi clip. Kiểm tra kích thước file, bộ nhớ giải nén, CPU decode, thời gian lần phát đầu và sự hỗ trợ của bản build đích.

### 7.3. Kiểm soát số âm thanh đồng thời

- Đặt **cooldown** hoặc giới hạn phát cho âm thanh lặp có tần suất cao (bước chân, impact, giao diện).
- Có chính sách **ưu tiên**: tiếng cảnh báo quan trọng không nên bị tiếng mảnh vỡ chiếm hết voice.
- Với SFX không gian, chỉ phát khi đủ gần listener hoặc quy mô sự kiện đáng nghe; cân nhắc camera distance, nhưng không dùng culling để làm mất âm thanh gameplay cần thiết.
- Dùng **AudioMixer groups** để điều chỉnh âm lượng Music/SFX/UI, ducking hoặc snapshot khi pause; không sửa `AudioSource.volume` của từng clip tùy tiện từ nhiều script.
- Hạn chế tạo/hủy emitter mỗi va chạm; với số lượng lớn, **audio emitter pool** có cleanup và vòng đời riêng thường phù hợp.
- Đo trong **Unity Profiler/Audio Profiler**, CPU/GC, voices, buffer, thời gian phản hồi và đỉnh memory trên **thiết bị đích**.

Cần phân biệt **lỗi kỹ thuật** (clip không phát, phát hai lần) với **lỗi thiết kế âm học** (tiếng quá nhỏ, cùng loại âm chồng lấn gây mệt, không nghe rõ thông tin quan trọng). Cả hai đều ảnh hưởng trải nghiệm người chơi.

## 8. Các tình huống lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Bước chân vang khi nhân vật đang nhảy | Clip Run còn event khi transition/blend | Kiểm tra grounded/motion ở lúc callback; chỉnh transition |
| Hai tiếng trúng kiếm trong một đòn | Animation Event và combat cùng phát hit | Animation chỉ phát whoosh; combat xác nhận và phát hit |
| Vật nằm yên nhưng tiếng rơi lặp | Nhiều callback va chạm nhỏ hoặc collider phức tạp | Ngưỡng tốc độ và cooldown theo vật/contact phù hợp |
| Chết xong âm bị cắt | `AudioSource` bị hủy cùng enemy | Giữ object đủ lâu hoặc dùng pooled emitter riêng |
| Clip chỉ trễ ở lần phát đầu | Audio data chưa preload/giải mã sẵn | Kiểm tra Load Type, preload, warm-up trên platform |
| Âm từ object xa không nghe thấy | Spatial Blend/rolloff/listener sai | Kiểm tra 2D/3D, distance, mixer routing, listener |
| SFX phát nhiều lần sau chuyển scene | Event handler không unsubscribe, manager trùng | Quản lý owner/subscription, kiểm tra scene lifecycle |
| Nhạc lệch beat khi FPS giảm | Dùng `Invoke`, `Update` hoặc timer frame để canh beat | Lên lịch qua DSP time, preload clip, tính offset nhạc |
| Rớt FPS/giật âm lúc 100 vật va chạm | Quá nhiều one-shot, source instantiate, giải nén | Voice budget, pool, culling/priority và profile |
| Pause nhưng SFX vẫn tiếp tục | Chỉ đặt `Time.timeScale = 0` | Có chính sách pause/mixer/audio sources rõ ràng |

## 9. Bài thực hành: đồng bộ âm thanh cho nhân vật và vật thể

### 9.1. Dữ kiện

Một game Unity 2D gồm:

- Nhân vật có clip `Run` dài **0,8 giây**, có **hai mốc chân chạm đất** ở thời điểm **0,2** và **0,6 giây**; clip `Attack` có một mốc vung kiếm. Nhân vật có `Animator`, `Rigidbody2D` và các clip footstep/whoosh.
- Một thùng gỗ có `Rigidbody2D`, `Collider2D`, `ImpactAudio2D` với `minimumImpactSpeed = 2` đơn vị/giây và `minimumInterval = 0,12` giây. Va chạm đầu tiên có tốc độ tương đối **3,5** đơn vị/giây, va chạm kế tiếp đến sau **0,05 giây**.
- Enemy nhận **hai đòn sát thương**: đòn đầu giảm HP từ **30 xuống 12**, đòn thứ hai giảm HP từ **12 xuống 0**. Enemy có clip `hurt` và `death`.
- Nhạc có nhịp **120 BPM**, beat thứ nhất bắt đầu tại thời điểm DSP được lên lịch là **100,5 giây**. Một cue phải phát vào beat thứ năm.

**Yêu cầu:**

1. Với clip Run, đặt Animation Event ở đâu và thêm điều kiện gì để không có footstep khi nhân vật ở trên không?
2. Phân biệt sự kiện phát `whoosh` và âm thanh `hit` khi vung kiếm hụt so với vung trúng.
3. Thùng gỗ phát bao nhiêu tiếng impact theo quy tắc cooldown/threshold đã cho? Giải thích.
4. `EnemyHealth` nên phát sự kiện nào cho mỗi đòn để không nghe cả Hurt và Death đồng thời khi HP về 0?
5. Tính thời điểm DSP của cue ở beat thứ năm. Vì sao không nên canh nhịp chỉ bằng cách cộng `Time.deltaTime` trong `Update`?
6. Đề xuất tối thiểu bốn phép kiểm thử có xét Animator transition, nhiều va chạm, scene unload và build thiết bị đích.

### 9.2. Tự đối chiếu

**Câu 1.** Đặt sự kiện tại **0,2 s và 0,6 s** khi chân chạm đất, method `AnimationFootstep`. Trước khi phát, kiểm tra `grounded`, có di chuyển, clip không null và cooldown phù hợp. Nếu Animator vẫn phát event trong transition khi nhân vật vừa nhảy, điều kiện grounded giúp tránh tiếng không hợp lệ.

**Câu 2.** `whoosh` đi theo **mốc animation** vì vũ khí vẫn vung cả khi hụt. `hit` chỉ phát khi **combat/hitbox xác nhận trúng hợp lệ**, không gắn vào animation như bằng chứng luôn gây damage.

**Câu 3.** Va chạm đầu có tốc độ **3,5 ≥ 2** nên phát tiếng. Va chạm thứ hai sau **0,05 < 0,12 giây** bị cooldown chặn, nên tổng cộng **một tiếng** (giả định cùng một `ImpactAudio2D` và không có collision khác trước đó).

**Câu 4.** Đòn đầu: `Damaged` → Hurt. Đòn thứ hai: HP về 0, `Died` → Death, **không phát lại `Damaged`** cho cùng đòn chí tử. Bảo đảm emitter còn sống đủ lâu để tiếng chết được phát hết.

**Câu 5.** Mỗi beat dài `60/120 = 0,5` giây. Beat thứ năm cách beat đầu bốn khoảng, tức **2,0 giây**; DSP target = `100,5 + 2,0 = 102,5` giây. `Update` có độ dài frame biến động, nên cộng `deltaTime` rồi gọi Play tại frame nhận biết có thể lệch nhịp, đặc biệt khi FPS tụt.

**Câu 6.** Ví dụ: (a) Run → Jump/Hurt ở nhiều thời điểm để kiểm tra không phát bước chân sai; (b) thả nhiều thùng và đo số SFX/voices không spam; (c) enemy chết và bị destroy để phát hiện tiếng Death bị cắt; (d) unload/reload scene để kiểm tra không còn event subscriber cũ; (e) thử pause/resume, âm lượng mixer và khoảng cách listener; (f) kiểm tra DSP beat trên build/thiết bị đích thay vì chỉ Editor.

### 9.3. Tiêu chí hoàn thành

- Phân biệt được **Animation Event**, **physics collision** và **gameplay event** theo ý nghĩa nguồn kích hoạt.
- Đồng bộ footstep/whoosh với hình ảnh nhưng chỉ phát hit/death khi logic gameplay xác nhận.
- Dùng `AudioSource.PlayOneShot` và DSP scheduling đúng trường hợp, hiểu hạn chế frame time/latency.
- Kiểm soát spam âm thanh, lifecycle của `AudioSource`, đăng ký event và scene unload.
- Cấu hình được AudioMixer/spatialization/import settings phù hợp và đo hiệu năng trên thiết bị đích.

**Kết quả cần đạt:** người học thiết kế được hệ thống âm thanh Unity phản hồi đúng chuyển động nhân vật, va chạm vật lý và sự kiện trò chơi; biết chọn nguồn thời điểm phát, dùng Animation Event và callback/observer hợp lý, lập lịch âm thanh theo DSP time khi cần đồng bộ nhịp, đồng thời quản lý emitter, memory, số voice và kiểm thử chất lượng trên thiết bị đích.
