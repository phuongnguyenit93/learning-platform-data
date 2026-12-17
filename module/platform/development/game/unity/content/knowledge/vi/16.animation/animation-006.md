# Đồng bộ animation với hành động, âm thanh và sự kiện gameplay

Một đòn đánh trông thuyết phục khi nhân vật vung vũ khí, tiếng vung phát đúng lúc, hiệu ứng va chạm xuất hiện ở điểm trúng đích và mục tiêu nhận sát thương đúng theo quy tắc trò chơi. Nếu mỗi hệ thống dùng một bộ hẹn giờ riêng, người chơi có thể thấy **kiếm chưa chạm nhưng mục tiêu đã mất máu**, tiếng bước chân phát khi nhân vật đang đứng yên hoặc một đòn đánh gây sát thương hai lần khi animation chuyển state.

Bài thuộc chương **Animation** của **GAME_UNITY**. Trong quá trình phát triển và phát hành trò chơi bằng Unity, ta phải kết nối Animator với C#/MonoBehaviour, Scene, GameObject, Prefab, hệ vật lý, hình ảnh, âm thanh và vòng đời đối tượng. Mục tiêu là chọn **đúng nơi phát tín hiệu** và **đúng hệ thống chịu trách nhiệm**, thay vì coi Animation Clip là nguồn sự thật cho mọi quyết định gameplay.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **yêu cầu hành động gameplay**, **trạng thái Animator**, **Animation Event** trên clip và **sự kiện gameplay** do code phát ra.
- Dùng parameter `Bool`, `Float`, `Trigger` và transition để đồng bộ locomotion, attack, hit reaction và death.
- Đặt **Animation Event** vào thời điểm chân chạm đất hoặc vũ khí va mục tiêu, rồi gọi đúng method trên Component nhận sự kiện.
- Dùng `StateMachineBehaviour.OnStateEnter/OnStateExit` để quản lý vòng đời animation state và ngăn gọi sự kiện lặp.
- Phát âm thanh ngắn bằng `AudioSource.PlayOneShot`, tránh trộn lẫn đồng hồ animation với đồng hồ âm thanh.
- Thiết kế một demo có Idle/Walk/Attack, tiếng bước chân, âm thanh tấn công, kiểm tra mục tiêu bằng Physics và phát sự kiện `HitConfirmed`.
- Nhận diện các tình huống mất hoặc lặp event do **transition, interrupt, layer, speed, culling, disable**.
- Biết khi nào Animation Event chỉ nên dùng cho **SFX/VFX**, khi nào gameplay đòi hỏi **hit detection có thẩm quyền và bảo đảm tính đúng**.

## 2. Bốn lớp trách nhiệm cần tách riêng

Hãy xét một nút tấn công:

```mermaid
flowchart LR
    I["Input / AI<br/>yêu cầu tấn công"]
    G["Gameplay Controller<br/>kiểm tra cooldown, trạng thái"]
    A["Animator Controller<br/>Attack state + clip"]
    E["Animation Event<br/>thời điểm vung/chạm"]
    S["SFX / VFX<br/>cảm nhận của người chơi"]
    H["Hit System<br/>kiểm tra mục tiêu hợp lệ"]
    N["Gameplay event<br/>HitConfirmed"]
    I --> G
    G -->|"SetTrigger Attack"| A
    A --> E
    E --> S
    E -.->|"Demo đơn giản: yêu cầu kiểm tra hit"| H
    H --> N
```

| Lớp | Trách nhiệm | Điều không nên làm |
| --- | --- | --- |
| **Input/AI** | Phát **yêu cầu**: chạy, nhảy, đánh, tương tác. | Tự xác nhận trúng đích chỉ vì nút vừa được nhấn. |
| **Gameplay Controller** | Quyết định có được hành động không: cooldown, tài nguyên, trạng thái khóa, vũ khí. | Lệ thuộc hoàn toàn vào một event mỹ thuật để duy trì trạng thái sống còn. |
| **Animator + Animation Clip** | Trình diễn chuyển động, blend, timing hình ảnh. | Xem độ dài clip là luật gameplay duy nhất, bất chấp speed hoặc interrupt. |
| **Animation Event / StateMachineBehaviour** | Thông báo **mốc trong clip** hoặc **vào/ra state**, kích hoạt cue/đổi trạng thái liên quan. | Giả định event luôn được gọi đúng một lần trong mọi hoàn cảnh. |
| **Gameplay event (C# event/UnityEvent)** | Thông báo kết quả đã được hệ thống xác nhận cho UI, điểm số, quest, âm thanh. | Đánh đồng event này với marker Animation Event của Unity. |

**Nguyên tắc kiến trúc:** gameplay quyết định **được thực hiện hành động hay không**; animation quyết định **trình diễn hành động như thế nào**. Ở game một người chơi đơn giản, thời điểm gây damage có thể được kích hoạt bằng Animation Event để khớp hình ảnh. Ở game online, combat cạnh tranh hoặc hệ thống cần tính tái lập, nên để hit system/gameplay có thẩm quyền và dùng animation marker chủ yếu cho trình diễn.

## 3. Animator Controller: nối hành động với trạng thái hiển thị

Animator Controller chứa **states**, **transitions**, **parameters** và tùy chọn **layers**. Một state tham chiếu Animation Clip hoặc Blend Tree.

Ví dụ nhân vật có ba state:

```text
                    Moving == true
           +---------------------------+
           |                           v
        [Idle] <-------------------- [Walk]
           ^       Moving == false     |
           |                           |
           +----------[Attack]---------+
                        ^
                Trigger Attack
             (Any State -> Attack)
```

Sơ đồ mang tính khái niệm. Khi dựng trong Animator window, có thể dùng **Any State → Attack**, **Attack → Idle**; nếu `Moving` vẫn đúng, Idle chuyển tiếp sang Walk.

### 3.1. Chọn đúng kiểu parameter

| Parameter | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| `Bool` | Trạng thái kéo dài cho tới khi thay đổi. | `Moving`, `Grounded`, `Aiming`. |
| `Float` | Đại lượng liên tục điều khiển blend. | `Speed`, hướng di chuyển, mức nghiêng. |
| `Int` | Một nhóm trạng thái hoặc kiểu lựa chọn. | `WeaponType`, `Stance`. |
| `Trigger` | Yêu cầu chuyển trạng thái tại một thời điểm. | `Attack`, `HitReaction`, `JumpStart`. |

Ví dụ:

```csharp
private static readonly int MovingId = Animator.StringToHash("Moving");
private static readonly int AttackId = Animator.StringToHash("Attack");

animator.SetBool(MovingId, true);
animator.SetTrigger(AttackId);
```

`Animator.StringToHash` tránh phải nhập lại chuỗi ở mỗi lần cập nhật. Tuy nhiên tên trong mã **phải khớp chính xác** tên parameter ở Animator Controller. `SetTrigger` chỉ yêu cầu một transition phù hợp; nó **không bảo đảm** nhân vật đã chuyển sang Attack nếu điều kiện transition không cho phép.

### 3.2. Transition và Has Exit Time

Đối với locomotion, có thể để Idle ↔ Walk chuyển nhanh khi giá trị `Moving` thay đổi. Đối với Attack:

1. **Bắt đầu Attack** khi gameplay chấp nhận hành động và gửi Trigger.
2. Tránh transition từ Attack sang locomotion quá sớm trước mốc tiếp xúc cần trình diễn.
3. Chọn **Has Exit Time** cho Attack → Idle nếu muốn hoàn thành clip gần hết rồi mới trở về.
4. Quy định rõ **Interruption Source**, transition duration và hành vi khi bị stun/death.

**Has Exit Time không phải một cơ chế gameplay cooldown hoàn chỉnh.** Clip có thể bị đổi speed, ngắt, thay Controller hoặc Animator bị disable. Cooldown, lượt đánh hợp lệ và giới hạn combo phải có chính sách tại gameplay.

## 4. Ba cơ chế báo thời điểm trong hệ animation

| Cơ chế | Thời điểm hoạt động | Mạnh ở đâu? | Giới hạn |
| --- | --- | --- | --- |
| **Animation Event** | Marker tại một thời điểm trên **Animation Clip**. | Tiếng bước chân, vung kiếm, bụi đất, mốc va chạm hình ảnh. | Có thể bị bỏ qua hoặc lặp do clip không được sample qua marker, transition/interruption và loop. |
| **StateMachineBehaviour** | Khi Animator đánh giá state bắt đầu, cập nhật hoặc kết thúc. | Quản lý vòng đời state Attack, khóa mở hành động, dọn trạng thái. | Callback gắn với state/layer; không mặc nhiên là mốc frame chính xác của clip. |
| **Code/gameplay event** | Khi gameplay đã xác minh một kết quả. | Damage hợp lệ, điểm số, quest, authoritative event, network. | Cần đồng bộ riêng với hình ảnh nếu thời điểm gameplay và clip khác nhau. |

Ví dụ phát tiếng bước chân cần **thời điểm bàn chân chạm nền trong clip** → Animation Event phù hợp. Muốn biết nhân vật đã **rời state Attack** vì clip kết thúc hay bị ngắt → `OnStateExit` phù hợp. Muốn ghi nhận **mục tiêu thực sự mất HP** → event từ hit/health system phù hợp.

## 5. Animation Event: đặt dấu mốc lên Clip

Unity hỗ trợ đặt **Animation Events** tại các vị trí trên timeline của Animation Clip. Khi Animator phát clip và đánh giá qua mốc đó trong điều kiện phù hợp, Unity tìm method khớp tên trên script nhận event.

### 5.1. Chữ ký method và tham số

Ví dụ receiver trên GameObject có Animator:

```csharp
using UnityEngine;

public sealed class AnimationEventExample : MonoBehaviour
{
    public void AE_Footstep()
    {
        Debug.Log("Đã đến mốc bước chân.", this);
    }

    public void AE_FootstepVolume(float volume)
    {
        Debug.Log("Âm lượng bước chân: " + volume, this);
    }
}
```

Animation Event có thể gọi method với **không tham số**, hoặc **một tham số** thuộc dạng hỗ trợ như `float`, `int`, `string`, tham chiếu `UnityEngine.Object` hay `AnimationEvent`. Không truyền tùy tiện nhiều tham số kiểu C# thông thường. Tránh overload nhiều method trùng tên khiến việc chọn function trong Inspector khó kiểm soát.

**Vị trí receiver:** đặt Component có method nhận Animation Event trên **GameObject sở hữu Animator/Animation đang phát clip**. Nếu Animator nằm trên child `CharacterVisual` còn gameplay controller nằm trên root `PlayerRoot`, hãy dùng một Component receiver/proxy ở `CharacterVisual` để chuyển lời gọi về root thay vì giả định event tự tìm xuyên Hierarchy.

### 5.2. Vị trí đặt marker

| Clip | Mốc nên đặt | Ý nghĩa |
| --- | --- | --- |
| `Walk` | Khoảnh khắc chân trái/phải chạm nền, mỗi bước một marker. | Phát footstep SFX hoặc bụi đất. |
| `Attack` | Thời điểm lưỡi kiếm/đòn đánh đi qua vùng trúng mục tiêu. | Cue trúng đích, kiểm tra hit đơn giản. |
| `Reload` | Khi ổ đạn thật sự vào đúng vị trí hình ảnh. | Âm thanh lắp đạn, VFX vỏ đạn. |
| `Land` | Khi chân chạm đất ở frame trình diễn. | Âm thanh/hiệu ứng tiếp đất; trạng thái grounded thực do vật lý quyết định. |

Với clip tự tạo, mở **Window > Animation > Animation**, chọn GameObject/Clip và thêm marker ở dòng **Events**. Với clip lấy từ FBX/model import, chọn Asset nguồn rồi xem tab **Animation/Events** trong Import Settings; thao tác có thể khác tùy phiên bản Editor.

### 5.3. Những cam kết Animation Event không đưa ra

- Marker **không phải đồng hồ hệ thống độc lập**: phải có clip được Animator đánh giá qua thời điểm đó.
- Nếu chuyển state **trước mốc marker**, có thể không có sự kiện bạn chờ.
- Nếu clip được loop, marker có thể xuất hiện **mỗi chu kỳ**.
- Trong transition/blend, hai clip có thể được đánh giá ở cùng giai đoạn; cần kiểm tra các event chồng lấn.
- Khi tắt Animator/GameObject, thay Controller, đổi update mode hoặc culling, chuỗi event thực tế có thể khác dự kiến.
- Bước frame dài, thay speed lớn hoặc sampling bất thường không phải môi trường phù hợp để giả định đúng một callback cho mỗi event gameplay quan trọng.

Vì thế **Animation Event rất hữu ích cho SFX/VFX**, nhưng không nên là **đảm bảo duy nhất** rằng một thao tác mang tính giao dịch/gameplay sống còn sẽ hoàn tất.

## 6. StateMachineBehaviour: biết state vào và ra lúc nào

`StateMachineBehaviour` là script đặc biệt gắn vào **state trong Animator Controller**, không phải MonoBehaviour gắn trực tiếp lên GameObject.

- `OnStateEnter`: được gọi khi Animator bắt đầu đánh giá state.
- `OnStateUpdate`: các lượt cập nhật state đang được đánh giá.
- `OnStateExit`: khi Animator không còn đánh giá state đó theo cơ chế state transition.

Đây là công cụ hợp lý để:

1. Đánh dấu lượt Attack bắt đầu.
2. Reset tập mục tiêu đã trúng **mỗi lượt Attack**.
3. Cho phép nhận một Animation Event impact thuộc đúng state.
4. Khi state bị chuyển ra (kể cả một số trường hợp bị ngắt), dọn cờ khóa và trạng thái đang dùng.

**Cần chú ý Animator Layers:** cùng state có thể được đánh giá trên nhiều layer hoặc synchronized layers, khiến callback không phải lúc nào cũng đúng một lần cho cả nhân vật. Ví dụ cuối bài dùng một **Base Layer** để dễ học. Dự án nhiều layer cần xác định layer ownership, tránh đếm lặp.

## 7. Âm thanh: khớp hành động nhưng không trộn đồng hồ

Với SFX ngắn, cách phổ biến là một `AudioSource` và:

```csharp
if (footstepClip != null)
{
    audioSource.PlayOneShot(footstepClip, 0.8f);
}
```

`PlayOneShot` không tự cắt các clip OneShot đang phát trước đó; nhiều event tới sát nhau có thể khiến nhiều âm thanh chồng lên nhau. Vì vậy:

- Đặt marker footstep đúng lúc chân chạm đất, không gọi trong mọi `Update`.
- Nếu clip chạy nhanh hoặc transition lặp event, thêm **cooldown/throttle**, giới hạn voice hoặc chính sách Audio Mixer.
- Chọn **Spatial Blend**: SFX của vật thể trong thế giới thường cần 3D; âm thanh UI thường dùng 2D.
- Với nhiều nguồn âm trong Scene, kiểm tra khoảng cách tối đa, rolloff, mixer group và AudioListener.
- Nếu AudioClip không được gán, **bỏ qua một cách an toàn** thay vì tạo Exception.

### 7.1. `Time.timeScale` không tự đồng bộ AudioSource

Khi đặt `Time.timeScale = 0`, animation chạy ở chế độ **Normal** thường dừng tiến, nhưng âm thanh **không mặc nhiên dừng theo cùng cơ chế**. Nếu thiết kế muốn Pause cả SFX, có thể quản lý AudioSources hoặc `AudioListener.pause`. Nếu cần âm thanh menu vẫn chạy trong Pause, xem `AudioSource.ignoreListenerPause` và kiến trúc Audio Mixer.

Tương tự, tăng `Animator.speed` không tự động tăng tốc độ phát của tất cả AudioClip theo đúng tỷ lệ. Nếu cần âm thanh chuyển động phù hợp với Slow Motion, hãy thiết kế **pitch, time stretching hoặc mixer policy** riêng và kiểm thử chất lượng.

### 7.2. Khi cần đồng bộ chính xác ở cấp mẫu âm thanh

Các sự kiện bước chân/va chạm thông thường chịu độ trễ callback của frame và bộ đệm âm thanh; Unity không hứa audio phát **chính xác tới một sample** chỉ vì Animation Event ở một frame cụ thể. Với nhạc nhịp điệu hoặc gameplay cần đồng bộ chính xác âm thanh, hãy dùng đồng hồ **`AudioSettings.dspTime`** và lịch phát như `AudioSource.PlayScheduled` theo thiết kế riêng, thay vì phụ thuộc đơn thuần vào Animation Event.

## 8. Ví dụ thực hành: Walk, Attack và một mục tiêu thử nghiệm

Demo có **một Animator Controller** với ba state `Idle`, `Walk`, `Attack`. Người học dùng nút IMGUI để chuyển **Moving** và yêu cầu **Attack** mà không cần cài Input System package. Marker trên Walk phát SFX bước chân; marker trên Attack phát cue va chạm và thử tìm mục tiêu trong một vùng nhỏ.

**Quyết định có chủ ý của demo:** thời điểm hit được kích hoạt từ Animation Event để người học nhìn thấy kết nối clip → gameplay. Đây là ví dụ **single-player cục bộ**, không phải bảo đảm hit detection cho multiplayer/network hoặc hệ thống đòi tính tái lập. Khi làm hệ combat sản phẩm, gameplay/hitbox cần có thẩm quyền và xử lý việc animation bị ngắt.

### 8.1. Cấu trúc GameObject

Tạo Scene 3D có Plane, Main Camera và các GameObject:

```text
AnimationLab
├── PlayerRoot                  (Animator, AudioSource, AnimationSyncDriver)
│   ├── Visual                  (Capsule Mesh, clip animate local transforms)
│   └── AttackPoint             (Transform vị trí đánh, local: 0,1,1)
└── TrainingDummy               (BoxCollider, TrainingTarget, layer Hittable)
```

Gợi ý:

- `PlayerRoot` tại `(0, 0, 0)`, hướng mặt về **world +Z**.
- `Visual` là Capsule child tại local `(0, 1, 0)`, có thể dùng animation local rotation/scale nhỏ để nhìn ra Walk/Attack.
- `AttackPoint` là Empty child ở local `(0, 1, 1)`.
- `TrainingDummy` là Cube tại world `(0, 1, 1.7)`, Scale khoảng `(1, 1.6, 1)`, có `BoxCollider` và được đặt vào Layer tự tạo `Hittable`.
- `PlayerRoot` có `Animator` và `AudioSource`; **tắt Play On Awake** trên AudioSource.

Để bài tập không phụ thuộc asset nghệ thuật, bạn có thể tạo các Animation Clip ngắn bằng **Animation window** chỉ thay đổi `Visual.localRotation` hoặc `Visual.localScale`, **không keyframe vị trí của PlayerRoot**. Nếu dùng clip nhân vật thật, hãy kiểm tra thêm Avatar, rig và root motion như mục 11.

### 8.2. Code 1: `AnimationSyncDriver.cs`

Script này **phải nằm trên cùng GameObject với Animator phát clip** để Animation Events gọi được các method `AE_Footstep` và `AE_AttackContact`.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[RequireComponent(typeof(Animator), typeof(AudioSource))]
public sealed class AnimationSyncDriver : MonoBehaviour
{
    private static readonly int MovingId =
        Animator.StringToHash("Moving");
    private static readonly int AttackId =
        Animator.StringToHash("Attack");

    [Header("Âm thanh")]
    [SerializeField] private AudioClip footstepClip;
    [SerializeField] private AudioClip swingClip;
    [SerializeField] private AudioClip impactClip;
    [SerializeField, Min(0f)] private float minFootstepInterval = 0.12f;

    [Header("Kiểm tra hit (demo single-player)")]
    [SerializeField] private Transform attackPoint;
    [SerializeField, Min(0.05f)] private float attackRadius = 0.8f;
    [SerializeField] private LayerMask hittableLayers;

    public event Action<TrainingTarget> HitConfirmed;

    private Animator animator;
    private AudioSource soundSource;
    private bool moving;
    private bool attackRequested;
    private bool attackStateActive;
    private bool impactDelivered;
    private float lastFootstepAt = float.NegativeInfinity;

    private readonly Collider[] hitBuffer = new Collider[16];
    private readonly HashSet<TrainingTarget> damagedThisAttack =
        new HashSet<TrainingTarget>();

    private void Awake()
    {
        animator = GetComponent<Animator>();
        soundSource = GetComponent<AudioSource>();
    }

    public void SetMoving(bool value)
    {
        if (!isActiveAndEnabled)
            return;

        moving = value;
        animator.SetBool(MovingId, value);
    }

    [ContextMenu("Request Attack")]
    public void RequestAttack()
    {
        if (!isActiveAndEnabled || attackRequested)
            return;

        // Trong game thật, kiểm tra cooldown, stun, stamina tại đây.
        attackRequested = true;
        animator.SetTrigger(AttackId);
    }

    // Được AttackStateRelay gọi khi Animator vào state Attack.
    public void EnterAttackState()
    {
        attackStateActive = true;
        impactDelivered = false;
        damagedThisAttack.Clear();
        PlayIfAssigned(swingClip);
    }

    // Được AttackStateRelay gọi khi Animator rời state Attack.
    public void ExitAttackState()
    {
        attackStateActive = false;
        attackRequested = false;
        impactDelivered = false;
        damagedThisAttack.Clear();
    }

    // Animation Event: đặt trên clip Walk lúc chân chạm nền.
    public void AE_Footstep()
    {
        if (!Application.isPlaying ||
            !isActiveAndEnabled || !moving || attackStateActive)
            return;

        if (Time.unscaledTime - lastFootstepAt < minFootstepInterval)
            return;

        lastFootstepAt = Time.unscaledTime;
        PlayIfAssigned(footstepClip);
    }

    // Animation Event: đặt đúng một marker trên clip Attack.
    public void AE_AttackContact()
    {
        if (!Application.isPlaying ||
            !isActiveAndEnabled ||
            !attackStateActive || impactDelivered)
            return;

        // Chặn event trùng trong cùng lượt tấn công.
        impactDelivered = true;
        PlayIfAssigned(impactClip);

        if (attackPoint == null)
        {
            Debug.LogWarning("Chưa gán Attack Point.", this);
            return;
        }

        int count = Physics.OverlapSphereNonAlloc(
            attackPoint.position,
            attackRadius,
            hitBuffer,
            hittableLayers,
            QueryTriggerInteraction.Ignore);

        for (int i = 0; i < count; i++)
        {
            TrainingTarget target =
                hitBuffer[i].GetComponentInParent<TrainingTarget>();

            if (target == null || target.transform.root == transform.root)
                continue;

            // Nhiều Collider của cùng target chỉ nhận một lần hit.
            if (!damagedThisAttack.Add(target))
                continue;

            target.ApplyHit(1);
            HitConfirmed?.Invoke(target);
        }

        if (count == hitBuffer.Length)
        {
            Debug.LogWarning(
                "Hit buffer đã đầy; demo có thể bỏ sót Collider.",
                this);
        }
    }

    private void PlayIfAssigned(AudioClip clip)
    {
        if (clip != null)
            soundSource.PlayOneShot(clip);
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12f, 12f, 260f, 135f),
            GUI.skin.box);

        GUILayout.Label("ANIMATION SYNC DEMO");

        if (GUILayout.Button(moving ? "Stop Walk" : "Start Walk"))
            SetMoving(!moving);

        if (GUILayout.Button("Request Attack"))
            RequestAttack();

        GUILayout.Label(
            "Attack busy: " + attackRequested);
        GUILayout.EndArea();
    }

    private void OnDisable()
    {
        moving = false;
        attackRequested = false;
        attackStateActive = false;
        impactDelivered = false;
        damagedThisAttack.Clear();

        if (animator != null)
        {
            animator.SetBool(MovingId, false);
            animator.ResetTrigger(AttackId);
        }
    }

    private void OnDrawGizmosSelected()
    {
        if (attackPoint == null)
            return;

        Gizmos.color = Color.yellow;
        Gizmos.DrawWireSphere(
            attackPoint.position, attackRadius);
    }
}
```

**Vì sao code viết như vậy?**

- `RequestAttack` chỉ gửi **yêu cầu**; không tự gây damage khi người chơi bấm nút. Trong dự án thực phải kiểm tra cooldown/trạng thái trước khi gửi Trigger.
- `EnterAttackState`/`ExitAttackState` là cặp quản lý vòng đời. Khi animation bị chuyển sớm, callback Exit là cơ hội dọn cờ khóa.
- `AE_AttackContact` chỉ xử lý nếu **đang ở state Attack** và chưa phát impact trong lượt đó, giúp giảm lỗi gọi lặp khi clip/blend có event.
- `OverlapSphereNonAlloc` thử tìm Collider trong bán kính mà không tạo một mảng mới mỗi lần. Buffer 16 phần tử có thể **không đủ** nếu có quá nhiều Collider; trường hợp đó cần chính sách mở rộng hoặc truy vấn phù hợp.
- `HashSet` giúp một mục tiêu có nhiều Collider không nhận hai lần damage trong cùng một marker impact.
- `HitConfirmed` là **C# gameplay event sau khi đã gọi ApplyHit**, khác với **Animation Event marker**.
- `OnDisable` là đường dọn khi GameObject bị vô hiệu hóa hoặc được trả về pool; không trông chờ state Exit luôn chạy khi đối tượng bị hủy.

**Giới hạn:** bài demo cố tình kích hoạt hit từ Animation Event để quan sát đồng bộ hình ảnh–gameplay. Trong hệ thống cần tính đúng cao, hãy chuyển việc xác nhận damage sang motor/hit system hoặc máy chủ, còn `AE_AttackContact` chỉ yêu cầu/phát cue tương ứng. Đừng coi việc đặt cờ `impactDelivered` là giải pháp cho mọi trường hợp bỏ lỡ event.

### 8.3. Code 2: `AttackStateRelay.cs`

Tạo script sau, **không gắn lên GameObject**. Trong **Animator window**, chọn state `Attack` → **Add Behaviour** → `AttackStateRelay`.

```csharp
using UnityEngine;

public sealed class AttackStateRelay : StateMachineBehaviour
{
    public override void OnStateEnter(
        Animator animator,
        AnimatorStateInfo stateInfo,
        int layerIndex)
    {
        AnimationSyncDriver driver =
            animator.GetComponent<AnimationSyncDriver>();

        if (driver != null)
            driver.EnterAttackState();
    }

    public override void OnStateExit(
        Animator animator,
        AnimatorStateInfo stateInfo,
        int layerIndex)
    {
        AnimationSyncDriver driver =
            animator.GetComponent<AnimationSyncDriver>();

        if (driver != null)
            driver.ExitAttackState();
    }
}
```

Relay này tìm Component trên **cùng GameObject với Animator**. Nếu chuyển Animator xuống một child của nhân vật, cần sửa đường kết nối (ví dụ một receiver trên child giữ tham chiếu owner) thay vì âm thầm để callback mất hiệu lực.

`OnStateEnter/Exit` không thay thế mọi hành vi cleanup: reset Controller, disable giữa chừng hoặc nhiều synchronized layers cần được xử lý theo vòng đời và kiến trúc cụ thể.

### 8.4. Code 3: `TrainingTarget.cs`

Tạo Component nhận kết quả kiểm tra hit:

```csharp
using UnityEngine;

public sealed class TrainingTarget : MonoBehaviour
{
    [SerializeField, Min(1)] private int startingHp = 3;
    private int currentHp;

    private void Awake()
    {
        currentHp = startingHp;
    }

    public void ApplyHit(int damage)
    {
        if (damage <= 0 || currentHp <= 0)
            return;

        currentHp = Mathf.Max(0, currentHp - damage);
        Debug.Log(
            "TrainingDummy HP: " + currentHp,
            this);

        if (currentHp == 0)
            Debug.Log("TrainingDummy bị hạ gục.", this);
    }
}
```

Gắn vào `TrainingDummy`, đặt **Starting Hp = 3**. Đối tượng phải có một **Collider 3D** trên Layer mà `Hittable Layers` của `AnimationSyncDriver` chấp nhận. `Physics.OverlapSphereNonAlloc` ở đây bỏ qua Trigger Collider và không dùng Physics 2D.

### 8.5. Sự kiện gameplay: tách người phát và người nghe

Các hệ thống điểm số, quest, UI hoặc âm thanh không cần dò lại Clip. Chúng có thể lắng nghe `HitConfirmed` do gameplay code phát ra. Một listener khác có thể dùng:

```csharp
using UnityEngine;

public sealed class HitLogObserver : MonoBehaviour
{
    [SerializeField] private AnimationSyncDriver driver;
    private int confirmedHits;

    private void OnEnable()
    {
        if (driver != null)
            driver.HitConfirmed += OnHitConfirmed;
    }

    private void OnDisable()
    {
        if (driver != null)
            driver.HitConfirmed -= OnHitConfirmed;
    }

    private void OnHitConfirmed(TrainingTarget target)
    {
        confirmedHits++;
        Debug.Log(
            "HitConfirmed #" + confirmedHits +
            " trên " + target.name,
            this);
    }
}
```

Đây là script **tùy chọn**. Nếu tạo nó, gắn lên một GameObject độc lập và gán `driver` trong Inspector. Cặp `+=`/`-=` đảm bảo tắt/bật observer không tích lũy listener trùng. **Sự kiện C# không tự phát lại cho người nghe đăng ký muộn**; hãy chọn cơ chế dữ liệu trạng thái riêng nếu UI cần hiển thị kết quả trước đó.

## 9. Dựng Animator Controller và gắn Animation Events

### 9.1. Chuẩn bị ba clip

Tạo một Animator Controller, ví dụ `PlayerDemo.controller`, cùng ba Animation Clip:

| Clip | Độ dài minh họa | Loop? | Chuyển động nên key |
| --- | ---: | --- | --- |
| `Idle.anim` | 1,0 giây | Có | `Visual` gần như đứng yên, hơi thở rất nhẹ nếu muốn. |
| `Walk.anim` | 1,0 giây | Có | `Visual` lắc/nhún nhẹ, **không dịch chuyển PlayerRoot**. |
| `Attack.anim` | 0,8 giây | Không | `Visual` xoay/đưa về trước rồi trở về vị trí ban đầu. |

Các thời lượng này chỉ để dễ quan sát marker. Bạn có thể dùng clip nhập từ FBX/rig nhân vật thật, nhưng phải đối chiếu thời điểm tiếp xúc với hoạt ảnh thực tế. Với clip tự tạo, keyframe thuộc tính của child `Visual` để tránh xung đột với hệ điều khiển root.

### 9.2. Thiết lập state và transitions

1. Mở **Window > Animation > Animator**, gán Controller lên Animator của `PlayerRoot`.
2. Tạo state `Idle` (default), `Walk` và `Attack`, mỗi state dùng clip tương ứng.
3. Trong tab **Parameters**, thêm **Bool `Moving`** và **Trigger `Attack`**.
4. Tạo transition **Idle → Walk** khi `Moving = true`; **Walk → Idle** khi `Moving = false`. Tắt Has Exit Time cho hai transition này và chọn transition duration ngắn để phản hồi dễ thấy.
5. Tạo **Any State → Attack** với điều kiện **Attack trigger**. Tắt **Has Exit Time** ở đường vào Attack; tắt **Can Transition To Self** nếu tùy chọn này xuất hiện.
6. Tạo **Attack → Idle** với **Has Exit Time** khoảng **0,9 normalized time**, transition duration ngắn để clip không bị giữ mãi.
7. Chọn state `Attack`, thêm **AttackStateRelay** bằng **Add Behaviour**.
8. Đảm bảo state Attack **không loop** và chỉ có một Base Layer trong demo.

**Đơn vị normalized time:** giá trị `0.9` tương ứng khoảng **90% tiến độ của một chu kỳ clip**, không phải 0,9 giây. Với `Attack.anim` dài 0,8 giây, mốc 90% tương ứng khoảng 0,72 giây ở speed thông thường, trước khi tính transition và các điều chỉnh tốc độ.

### 9.3. Đặt marker trên clip

Trong Animation window:

1. Chọn **Walk.anim**. Đặt hai Animation Events tại khoảng **0,20 s** và **0,70 s**, cùng gọi `AE_Footstep`, không tham số.
2. Chọn **Attack.anim**. Đặt **một** Animation Event tại khoảng **0,35 s**, gọi `AE_AttackContact`, không tham số.
3. Xem lại tên function, clip, thời gian marker. Đảm bảo receiver là `AnimationSyncDriver` trên GameObject có Animator.
4. Với clip import (FBX), dùng **Events** trong Import Settings của clip, sau đó Apply thay đổi import theo quy trình Editor.

Không đặt marker vào frame cuối cùng một cách mù quáng: transition có thể kết thúc đánh giá clip trước thời điểm đó. Với Attack, đặt impact ở đoạn vũ khí thực sự chạm mục tiêu, thường **trước** phần trở về tư thế nghỉ.

### 9.4. Gán tài nguyên trong Inspector

1. `PlayerRoot`: Animator Controller đúng, AudioSource có **Play On Awake = false**.
2. `AnimationSyncDriver`: gán `Footstep Clip`, `Swing Clip`, `Impact Clip` nếu có AudioClip phù hợp. Chưa có tài nguyên âm thanh thì demo vẫn chạy nhưng không phát tiếng.
3. `Attack Point`: kéo Transform `AttackPoint`.
4. `Hittable Layers`: chọn Layer `Hittable`.
5. `TrainingDummy`: gán Layer `Hittable`, có `BoxCollider` và `TrainingTarget`.
6. Nếu dùng `HitLogObserver`, gán `driver` đúng instance `PlayerRoot`.
7. Camera phải nhìn thấy Player và TrainingDummy; trong Scene view bật Gizmos để xem hình cầu attack radius khi chọn Player.

## 10. Kiểm thử các kịch bản đồng bộ

| Thao tác | Kết quả mong đợi | Nếu sai, kiểm tra |
| --- | --- | --- |
| Play, không nhấn nút trên HUD. | Animator ở Idle; không có footstep/impact. | Default state, parameter Moving. |
| Bấm **Start Walk**. | Animator sang Walk, SFX bước chân được yêu cầu tại marker ở từng chu kỳ. | Loop clip, Animation Event, receiver, AudioClip/AudioSource. |
| Bấm **Stop Walk**. | Sang Idle; tiếng bước chân mới ngừng phát theo marker (OneShot đang phát có thể còn kéo dài). | Transition, Moving Bool, clip blending. |
| Bấm **Request Attack**. | Animator vào Attack, relay phát âm thanh swing nếu có, sau đó marker contact chạy. | Any State transition, Trigger, AttackStateRelay. |
| Đặt TrainingDummy trong bán kính AttackPoint. | Target mất 1 HP và `HitConfirmed` phát tối đa một lần ở marker của lượt đánh. | LayerMask, collider, attack radius, marker, receiver. |
| Di chuyển TrainingDummy ra xa vùng đánh. | Clip/SFX vẫn chạy; **không có HitConfirmed**. | Đừng nhầm âm thanh impact với xác nhận trúng đích. |
| Nhấn Attack nhiều lần rất nhanh. | Demo bỏ yêu cầu mới khi `attackRequested` vẫn true; không nhân đôi damage trong cùng lượt. | Khóa lượt, transition self, marker lặp. |
| Tắt GameObject trong lúc Attack. | Trạng thái controller cục bộ được reset; không chờ một event exit không đến. | OnDisable, pooling, audio còn đang phát. |
| Thay speed/transition. | Timing event bám theo cách clip được đánh giá; cần kiểm tra lại khớp vũ khí. | Animator.speed, duration, transition, timeScale. |

**Điểm cần nhìn kỹ:** âm thanh impact được phát theo **mốc hoạt ảnh**, còn `HitConfirmed` chỉ phát khi tìm được một `TrainingTarget` hợp lệ. Một cú vung hụt vẫn có thể phát tiếng vung và hiệu ứng chém gió; không nên tăng điểm chỉ vì Animation Event đã xảy ra.

### 10.1. Kiểm tra ngắt animation giữa chừng

Trong một thử nghiệm độc lập, thêm transition **Any State → HitReaction** hoặc **Attack → Idle** có thể ngắt sớm khi một Bool riêng được bật:

1. Yêu cầu Attack rồi ngắt **trước marker 0,35 s**.
2. Quan sát **AE_AttackContact không nhất thiết được gọi**.
3. Xem `AttackStateRelay.OnStateExit` dọn cờ khóa nếu state thực sự được rời.
4. Bật lại một lượt Attack mới và xác nhận không bị kẹt `attackRequested`.

Điều này chứng minh **Animation Event không có bảo đảm nghiệp vụ**. Nếu hệ thống combat yêu cầu hit phải được kiểm tra ngay cả khi client bỏ khung hình hoặc chuyển clip, gameplay phải dùng quy trình xác nhận riêng và trình diễn hoạt ảnh theo kết quả đó.

### 10.2. Lỗi do có nhiều Layer hoặc hai clip cùng phát

Giả sử Base Layer đang blend Walk → Attack trong khi Upper Body Layer cũng phát clip có marker Footstep. Người chơi có thể nghe hai tiếng bước chân sát nhau.

Hướng xử lý:

- Xác định **layer nào sở hữu âm thanh bước chân**.
- Dùng Avatar Mask và cấu hình state/layer phù hợp.
- Chặn event không đúng lúc bằng trạng thái gameplay/`attackStateActive`, throttle theo thời gian, hoặc tổ chức marker trên **một nguồn clip** có trách nhiệm duy nhất.
- Không chỉ tăng âm lượng/tắt bớt AudioSource để che nguyên nhân callback kép.

## 11. Root Motion, vật lý, speed và đồng hồ thời gian

### 11.1. Root Motion hay code điều khiển vị trí?

Hai cách thiết kế phổ biến:

| Cách điều khiển | Quyền quyết định di chuyển | Lưu ý đồng bộ |
| --- | --- | --- |
| **Code-driven motion** | `CharacterController`, Rigidbody hoặc controller điều khiển tọa độ. | Animator nhận Speed/Moving từ vận tốc thực; clip chủ yếu minh họa chuyển động. |
| **Root Motion** | Animation root motion cung cấp độ dịch/xoay để áp dụng. | Cần chính sách xử lý va chạm, lệnh điều khiển, network và kết hợp Rigidbody rõ ràng. |

**Không đồng thời** cho một hệ thống sửa `Transform.position` theo `Update` và bật Root Motion làm thay đổi cùng root mà không có thiết kế phối hợp. Nếu nhân vật rung/trượt chân (*foot sliding*), hãy kiểm tra vận tốc thực, độ dài bước animation, tốc độ playback và root motion trước khi thử chèn thêm offset tùy tiện.

### 11.2. Update Mode và thời gian

Unity có các chế độ cập nhật Animator; tên hiển thị có thể khác giữa phiên bản:

- **Normal**: đánh giá animation theo vòng cập nhật thông thường.
- **Fixed** (một số bản cũ dùng tên **Animate Physics**): gắn đánh giá animation với bước vật lý cố định khi phù hợp.
- **Unscaled Time**: đánh giá animation không phụ thuộc `Time.timeScale`, thường dùng cho UI khi game Pause.

Với **Rigidbody động**, đừng kết luận đổi Animator sang Fixed là đủ để chuyển động luôn chính xác: code điều khiển, interpolation, root motion và callback physics phải đồng bộ về quyền sở hữu. Với UI, `Unscaled Time` giúp animation tiếp tục khi `timeScale = 0`, nhưng âm thanh và gameplay state phải được xử lý riêng.

### 11.3. Dùng đúng biến thời gian cho cửa sổ hit

Trong code gameplay, `Time.deltaTime`/`Time.time` thường phản ánh **giây game** chịu ảnh hưởng timeScale; `Time.unscaledDeltaTime` dành cho logic cần tiếp tục qua Pause/Slow Motion.

Nếu dùng cửa sổ tấn công kéo dài **0,15 giây game**, chỉ nên mở/đóng cửa sổ theo một hệ thời gian nhất quán, hoặc dùng mốc state/clip khi thiết kế yêu cầu **phụ thuộc tốc độ animation**. Đừng trộn “0,15 giây thực” với một clip bị giảm speed còn 25% mà không chủ đích.

`Animator.speed`, multiplier trong state, clip speed, transition duration và timeScale đều có thể làm thời điểm hiển thị khác giả định ban đầu. Vì vậy một timer hard-code như `WaitForSeconds(0.35f)` **không tự đồng bộ chính xác** với marker ở 0,35 giây clip khi các tốc độ này đổi.

## 12. Khi nào không nên để Animation Event quyết định damage?

Một ví dụ gameplay đơn giản có thể gọi `ApplyHit` từ `AE_AttackContact`. Nhưng với sản phẩm thực tế:

1. **Nhân vật có thể bị ngắt animation:** stun, death, weapon swap hoặc Timeline làm mốc không còn được đánh giá.
2. **Client có thể không render/đánh giá cùng nhịp:** frame drop, culling, speed, blend và các hệ thống mạng khác nhau.
3. **Hit có thể phải xác minh theo vật lý:** collider, raycast, layer, line of sight, khoảng cách, trạng thái né/đỡ.
4. **Đòn đánh có thể tác động nhiều mục tiêu hoặc nhiều hit windows:** cần quản lý số lượt và trạng thái cho từng mục tiêu.
5. **Không được tin trực tiếp sự kiện hình ảnh từ client** làm bằng chứng trúng đích trong gameplay online có cạnh tranh.

### 12.1. Kiến trúc đề xuất cho gameplay có tính đúng cao

```mermaid
flowchart TD
    I["Input / AI request"]
    C["Combat Controller xác nhận<br/>stamina / cooldown / state"]
    H["Hit System xác minh<br/>window + physics + mục tiêu"]
    G["Gameplay event có thẩm quyền<br/>HitConfirmed / DamageApplied"]
    A["Animator thể hiện hành động"]
    V["Animation Events<br/>footstep / swing / VFX"]
    S["Audio / VFX / UI"]
    I --> C
    C --> H
    C --> A
    H --> G
    G --> S
    A --> V --> S
```

Trong sơ đồ này, Animator **nhận quyết định gameplay** và phát cue trình diễn. Hit System mở/đóng vùng gây damage theo luật gameplay, có thể được căn chỉnh với animation nhưng không đòi một callback mỹ thuật phải diễn ra chính xác trong mọi trường hợp. Nếu gameplay single-player chọn Animation Event để khởi động hit window, hãy có **cơ chế đóng window khi state exit/disable**, timeout hoặc fallback thích hợp và chống hit lặp.

### 12.2. Tránh lỗi “event được gọi nhưng không phải đòn đánh hợp lệ”

Ví dụ một animation Attack có hai marker impact do import sai. Khi chạy blend, cả hai callback cùng đến. Nếu code gọi damage mỗi lần:

```csharp
public void AE_AttackContact()
{
    // Không nên: thiếu kiểm tra state/lượt đánh,
    // mỗi event đều áp dụng damage vô điều kiện.
    target.ApplyHit(1);
}
```

Code demo đã dùng `attackStateActive`, `impactDelivered` và `damagedThisAttack` để hạn chế lỗi đó. Nhưng **chống gọi lặp không chữa được bỏ lỡ sự kiện**; hai loại lỗi cần hai chiến lược khác nhau.

## 13. Chẩn đoán theo triệu chứng

| Triệu chứng | Điểm kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Nhấn Attack nhưng clip không chạy. | Tên Trigger, transition điều kiện, Has Exit Time của đường vào, Controller. | Kiểm tra Animator window trong Play, trạng thái live và parameter. |
| Clip chạy nhưng không nghe footstep. | Walk clip có marker chưa? Function name và receiver cùng GameObject Animator? AudioClip/Source? | Quan sát Console, Animation window, Inspector, âm lượng/mixer. |
| Tiếng bước chân phát hai lần. | Marker trùng, clip blend/layer, callback bị gọi nhiều lần. | Giảm nguồn event, kiểm tra layer, thêm throttle có kiểm soát. |
| Attack Animation Event báo “function missing”. | Method không tồn tại đúng tên/chữ ký trên GameObject có Animator. | Đặt receiver đúng nơi, không dùng overload khó phân biệt, sửa tên marker. |
| Impact SFX phát nhưng target không mất HP. | AttackPoint/radius/LayerMask/Collider/TrainingTarget. | Xem Gizmos bán kính, kiểm tra hit target đúng Layer/Collider. |
| Target mất HP hai lần cho một cú đánh. | Nhiều marker/collider, sự kiện phát lặp, thiếu cờ lượt tấn công. | Chặn bằng `impactDelivered` và HashSet theo mỗi attack; xem thiết kế nhiều-hit. |
| Attack bị kẹt busy sau khi ngắt. | Chưa gắn StateMachineBehaviour, controller không exit như dự kiến, vòng đời disable. | Kiểm tra relay, OnStateExit và chính sách cancel/reset. |
| Impact không xảy ra khi bị stun giữa clip. | State chuyển trước marker; event không được đánh giá. | Đây có thể là hành vi đúng; nếu gameplay đòi hit thì có hit system/fallback riêng. |
| Animation bị Pause nhưng audio vẫn tiếp tục. | timeScale và audio playback dùng chính sách riêng. | Quản lý AudioListener/AudioSource hoặc mixer state khi Pause. |
| SFX chậm khi thiết bị giật. | Event phụ thuộc animation update và audio buffer. | Giảm tải, xem Profiler; yêu cầu nhạc chính xác thì dùng DSP scheduling. |
| Nhân vật trượt chân trong Walk. | Tốc độ gameplay khác vận tốc clip/root motion. | Đồng bộ Animator Speed với vận tốc, xem root motion/loop. |
| Combat collider luôn gây damage ngoài đòn đánh. | Hitbox không được đóng khi exit/disable. | Quản lý active window ở controller, reset khi rời state và pooling. |
| Clip hoạt động trong Editor nhưng khác khi build. | Animator culling, import settings, stripping/binding, AudioMixer, thời gian/hiệu năng. | Kiểm tra build trên thiết bị đích và đường load Scene/Prefab. |

### 13.1. Quy trình debug ngắn

1. **Có đúng animation state không?** Mở Animator window khi Play, quan sát transitions/parameters.
2. **Clip có mốc event không?** Kiểm tra Animation window hoặc Import Settings.
3. **Receiver có đúng tên/chữ ký và đúng GameObject không?** Tạo Log ngắn để xác minh.
4. **Event có đến nhiều lần hoặc bị bỏ qua không?** Thử loop, ngắt state, đổi speed.
5. **SFX có tài nguyên và AudioSource hợp lệ không?** Xem Console và mixer.
6. **Gameplay có xác nhận target hợp lệ không?** Kiểm tra collider, layer, hit window và quyền sở hữu.
7. **Dọn trạng thái đã đủ chưa?** Thử disable, destroy, đổi Scene và object pooling.

Không giữ `Debug.Log` ở mọi frame `OnStateUpdate` hoặc ở nhiều đối tượng cùng animation trong build thực tế; log có thể làm chậm Editor, phân bổ bộ nhớ và che lỗi hiệu năng.

## 14. Bài tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Chọn nguồn sự kiện

Một nhân vật chạy có hai chân chạm đất luân phiên. Bạn cần phát tiếng bước chân đúng lúc **tiếp đất trong clip**, nhưng trạng thái `Grounded` phải dựa trên vật lý thật. Hệ nào nên phát tiếng bước chân? Hệ nào quyết định grounded?

### Bài 2 — Không gọi được event

Animator nằm trên child `VisualRig`; script `CharacterCombat` chứa method `AE_AttackContact` lại gắn ở root `Player`. Clip có marker đúng tên nhưng không được gọi. Nguyên nhân và cách sửa?

### Bài 3 — Chuyển state sớm

Clip Attack dài 0,8 giây, marker impact ở 0,35 giây. Nhân vật bị stun sau 0,2 giây và Animator chuyển thẳng sang Stunned. Có nên dựa vào impact event để bảo đảm damage được áp dụng không? Nếu thiết kế yêu cầu hủy đòn đánh khi stun thì chuyện gì nên xảy ra?

### Bài 4 — Lặp damage

Mục tiêu có ba Collider child đều nằm trong hit sphere; một Animation Event gọi `OverlapSphere`. Làm sao bảo đảm mỗi mục tiêu chỉ mất HP một lần trong một lượt đánh?

### Bài 5 — Timeline, speed và SFX

Một clip Attack dài 1 giây, marker swing ở 0,3 giây clip. Animator phát ở speed 2.0, không có transition/cơ chế khác can thiệp. Marker xuất hiện sau khoảng bao nhiêu giây game? Có nên dùng `WaitForSeconds(0.3f)` để phát cùng tiếng swing không?

### Bài 6 — StateMachineBehaviour

Vì sao `OnStateExit` phù hợp để reset `attackRequested` hơn việc chỉ đặt một marker ở cuối clip? Có cần xử lý `OnDisable` nữa không?

### Bài 7 — Âm thanh và Pause

Bạn đặt `Time.timeScale = 0`. Animator Normal đứng yên, nhưng âm thanh tiếng bước chân đã được phát bằng `PlayOneShot` vẫn còn vang. Đây có nhất thiết là lỗi Unity không? Bạn quản lý như thế nào nếu game muốn Pause toàn bộ SFX nhưng vẫn phát tiếng bấm nút menu?

### Bài 8 — Gameplay online

Trong game online, client gửi sự kiện `AE_AttackContact` và yêu cầu server trừ HP mục tiêu ngay. Rủi ro ở đâu? Nên phân chia trách nhiệm xác nhận hit thế nào?

### Bài 9 — Thực hành code

Trong demo, nếu không gán `footstepClip` nhưng mọi marker hoạt động, có phát sinh `NullReferenceException` không? Nếu `HitConfirmed` không có listener, liệu code gọi event có gây lỗi không?

### Tự đối chiếu

1. **Bài 1:** Animation Event trên Walk/Run clip phát SFX ở mốc chân chạm. Grounded do hệ vật lý/controller xác minh bằng contact/cast theo thiết kế; không phụ thuộc footstep marker.
2. **Bài 2:** Receiver Animation Event phải ở GameObject phù hợp với Animator. Đặt một proxy/receiver trên `VisualRig` rồi gọi sang `CharacterCombat` ở root, hoặc tổ chức Animator và script cùng GameObject nếu kiến trúc cho phép.
3. **Bài 3:** Không. Marker có thể không được đánh giá. Nếu stun hủy attack thì hit không xảy ra; gameplay reset trạng thái và không cần áp damage. Nếu hit đã được hệ có thẩm quyền xác nhận trước đó, cần luật xử lý riêng.
4. **Bài 4:** Quy về một `TrainingTarget`/Health component từ Collider, dùng `HashSet` mục tiêu đã trúng cho một lượt Attack và reset khi bắt đầu lượt tiếp.
5. **Bài 5:** Xấp xỉ **0,15 giây game** nếu speed 2.0 và không có ảnh hưởng khác. `WaitForSeconds(0.3f)` theo thời gian game không tự đổi theo playback speed nên lệch; dùng marker hoặc cơ chế đồng bộ theo timeline/animation phù hợp.
6. **Bài 6:** Marker cuối clip có thể không chạy khi state bị interrupt; `OnStateExit` theo vòng đời state giúp dọn khi rời state. `OnDisable` vẫn cần để dọn trong trường hợp dừng/hủy GameObject hoặc không có một exit thông thường.
7. **Bài 7:** Không nhất thiết. Audio playback không tự dừng theo timeScale. Dùng `AudioListener.pause`/AudioSource hoặc mixer policy; AudioSource của UI có thể dùng `ignoreListenerPause` khi thiết kế yêu cầu.
8. **Bài 8:** Client/animation marker không đáng tin để xác nhận damage hoặc thứ tự gameplay; event có thể bị lặp/mất hoặc bị giả mạo. Server/hit system có thẩm quyền cần xác nhận hành động, phạm vi, thời điểm và target; client dùng animation marker cho hiệu ứng.
9. **Bài 9:** `PlayIfAssigned` kiểm tra clip null nên bỏ qua an toàn. `HitConfirmed?.Invoke(target)` bỏ qua khi không có listener, không tạo NullReferenceException do event null.

## 15. Checklist triển khai animation đồng bộ

- [ ] Animator Controller có states, transitions và parameter đặt tên khớp mã.
- [ ] Gameplay xác nhận hành động hợp lệ **trước** khi gửi Trigger.
- [ ] Animation Event đặt tại **mốc hình ảnh có ý nghĩa**, không bị trùng hoặc đặt sát cuối clip thiếu kiểm chứng.
- [ ] Script receiver nằm trên GameObject phù hợp với Animator, đúng method name/chữ ký.
- [ ] Clip loop, transition/interruption và animation layers đã được kiểm thử để tránh event kép.
- [ ] Có cơ chế giới hạn một lượt đánh: cờ hit, danh sách mục tiêu đã trúng, hoặc cửa sổ hit có chủ sở hữu.
- [ ] StateMachineBehaviour và OnDisable/OnDestroy/pooling dọn trạng thái khi action bị ngắt.
- [ ] SFX dùng AudioSource/Audio Mixer phù hợp, không bị phát hàng chục lần mỗi frame.
- [ ] Phân biệt đồng hồ game, Animator update mode, Audio DSP và chính sách Pause/Slow Motion.
- [ ] Root Motion và controller vật lý không cùng ghi Transform root ngoài chủ ý.
- [ ] Sự kiện **HitConfirmed** chỉ phát sau khi hit system chấp nhận mục tiêu; UI/quest/điểm số đăng ký/hủy đăng ký listener cân xứng.
- [ ] Gameplay quan trọng không dựa hoàn toàn vào độ tin cậy của Animation Event, nhất là ở multiplayer hoặc hệ thống cần tính tái lập.
- [ ] Đã thử Scene/Prefab trên thiết bị đích, xem chi phí Animator, Physics, Audio và số event thực tế.

## 16. Tài liệu tham khảo và ghi nhớ

Các tài liệu Unity chính thức liên quan:

- [Unity Manual — Animation Events](https://docs.unity3d.com/Manual/AnimationEventsOnImportedClips.html): mốc sự kiện trên clip nhập từ Model.
- [Unity Scripting API — StateMachineBehaviour](https://docs.unity3d.com/ScriptReference/StateMachineBehaviour.html): các callback khi vào/ra/cập nhật state.
- [Unity Scripting API — AnimatorUpdateMode](https://docs.unity3d.com/ScriptReference/AnimatorUpdateMode.html): cách Animator dùng thời gian thường, fixed và unscaled.
- [Unity Scripting API — AudioSource.PlayOneShot](https://docs.unity3d.com/ScriptReference/AudioSource.PlayOneShot.html): phát âm thanh ngắn, có thể chồng nhiều clip.

**Ghi nhớ:** **Animation Clip** thể hiện chuyển động; **Animator Controller** quyết định clip/state nào đang chạy; **Animation Event** đánh dấu một thời điểm trình diễn; **StateMachineBehaviour** mô tả vòng đời state; còn **gameplay event** thông báo kết quả được hệ thống gameplay xác nhận. Tách đúng trách nhiệm rồi kết nối tại các mốc cần thiết giúp tiếng bước chân, đòn đánh, âm thanh và hiệu ứng khớp hình ảnh, đồng thời tránh lỗi trùng hoặc bỏ lỡ sự kiện khi animation bị ngắt.

Khi áp dụng vào GameObject, Prefab và hệ thống nhân vật có vật lý, âm thanh hoặc mạng, hãy bắt đầu bằng một demo nhỏ, kiểm thử transition/speed/culling và dọn trạng thái đầy đủ. Đó là nền tảng để hệ animation của trò chơi Unity vừa có cảm giác phản hồi tốt, vừa dễ kiểm chứng và bảo trì.
