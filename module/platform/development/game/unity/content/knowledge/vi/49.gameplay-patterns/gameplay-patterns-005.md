# Dùng ObjectPool cho hiệu ứng nhặt vật phẩm và đặt lại trạng thái khi lấy ra khỏi pool

## 1. Tình huống: nhặt 30 pha lê, vì sao FPS giật dù hiệu ứng rất ngắn?

Trong một game Unity, người chơi chạy qua đường có nhiều pha lê. Mỗi khi nhặt một viên, game cộng một đơn vị tài nguyên, phát một cụm hạt sáng, âm thanh và vệt lấp lánh. Một cách triển khai đơn giản là gọi `Instantiate` Prefab hiệu ứng, chờ hai giây rồi `Destroy`. Khi chỉ có một viên, cách này hoạt động. Nhưng lúc hút nhiều vật phẩm bằng nam châm hoặc nhận thưởng cuối màn, hàng chục Prefab được tạo và hủy gần như cùng một lúc.

Việc tạo/hủy liên tục có thể kéo theo cấp phát managed/native, khởi tạo GameObject/Component, cập nhật hệ ParticleSystem, Animator/AudioSource, callback vòng đời và công việc giải phóng sau đó. Nó không có nghĩa **mọi** `Instantiate` đều gây GC spike hoặc pooling luôn nhanh hơn; kết quả phụ thuộc Prefab, tần suất và thiết bị. Tuy nhiên với một hiệu ứng **ngắn, lặp đi lặp lại, có trạng thái dễ khôi phục**, tái sử dụng instance thường là một ứng viên tối ưu tốt.

Unity có API pooling trong namespace `UnityEngine.Pool`, gồm `ObjectPool<T>` và `LinkedPool<T>` trên các phiên bản hỗ trợ. Bài này dùng **`ObjectPool<PickupVfx>` để tái sử dụng hiệu ứng nhặt vật phẩm**, nhưng giữ **logic cộng thưởng** độc lập với vòng đời VFX.

Bài thuộc chương **Mẫu gameplay Unity** trong module `GAME_UNITY`: phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject/Prefab, xử lý C# và `MonoBehaviour`, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ví dụ tập trung vào game single-player 3D có Collider/Trigger; phần cuối phân tích những điều cần đổi khi chuyển sang 2D, multiplayer hoặc Addressables.

### Sau bài này, bạn có thể

1. Mô tả vòng đời `Get → chơi hiệu ứng → Release → Get` và phân biệt object active với instance được lưu nhàn rỗi.
2. Dùng `ObjectPool<T>` với callback `createFunc`, `actionOnGet`, `actionOnRelease`, `actionOnDestroy`, `collectionCheck`, `defaultCapacity` và `maxSize`.
3. Reset đúng **ParticleSystem, TrailRenderer, AudioSource, Transform, coroutine/timer** và các thuộc tính có thể bị thay trong lượt dùng trước.
4. Ngăn **double release**, coroutine cũ trả nhầm instance đang được dùng lại và hiệu ứng còn “dính” trạng thái cũ.
5. Tách **giao dịch nhặt pha lê** khỏi **hiệu ứng trình bày**, để bỏ bớt VFX khi quá tải mà không làm mất thưởng.
6. Đặt prewarm, ngân sách đồng thời và giới hạn instance nhàn rỗi; đo tác động lên frame time, GC, memory và Scene transition.
7. Xây ma trận QA gồm nhặt liên tục, pause, Scene unload, âm thanh dài, hạt looping, pooling đầy và build trên thiết bị đích.

**Lưu ý phiên bản:** mẫu C# dành cho các phiên bản Unity có `UnityEngine.Pool.ObjectPool<T>` và các API `ParticleSystem`/`AudioSource` tương ứng. Code là ví dụ để đưa vào project có các component cần thiết, **chưa được biên dịch hoặc kiểm thử trong Unity** ở bước soạn bài. Các phần liên quan physics/network/asset ownership cần điều chỉnh theo kiến trúc dự án.

## 2. Đừng nhầm pooling hiệu ứng với việc nhặt vật phẩm

Tình huống có **hai đối tượng mang trách nhiệm khác nhau**:

| Trách nhiệm | Đối tượng | Điều cần đảm bảo |
| --- | --- | --- |
| **Gameplay** | Pha lê nằm trên sàn, trigger nhặt, ví tiền hoặc inventory | Người chơi chỉ được cộng thưởng theo luật gameplay; không cộng lại vì callback VFX lặp. |
| **Presentation** | Particle, flash, Trail, âm thanh và thông báo | Có thể tạo ít/một lần rồi tái sử dụng; thiếu VFX không được làm sai số pha lê. |

```mermaid
flowchart TD
    Trigger[Collider người chơi chạm pha lê] --> Guard{Đã nhặt trước đó?}
    Guard -->|Có| Ignore[Bỏ qua]
    Guard -->|Chưa| Commit[Đánh dấu đã nhặt và cộng thưởng]
    Commit --> Visual{Ngân sách VFX còn chỗ?}
    Visual -->|Có| Get[ObjectPool.Get]
    Visual -->|Không| Skip[Bỏ bớt VFX, gameplay vẫn đúng]
    Get --> Play[Reset + đặt vị trí + phát hiệu ứng]
    Play --> Finish[Đã kết thúc hoặc hết timeout]
    Finish --> Return[Release và clear]
    Return --> Idle[Instance nhàn rỗi trong pool]
    Idle --> Get
```

**Không cộng tiền ở `OnParticleSystemStopped`, `OnDisable` hoặc `actionOnRelease`.** Các callback đó là chi tiết vòng đời hiệu ứng, có thể chạy khác thời điểm, bị gọi do Scene unload hoặc không chạy khi game bị đóng. Quyết định cộng thưởng thuộc hệ gameplay và, nếu có multiplayer/tài sản có giá trị, thuộc hệ thống authoritative.

## 3. Instantiate/Destroy và pooling khác nhau ở điểm nào?

### Không dùng pool

```csharp
// Ví dụ ngắn để nhận diện pattern cấp phát lặp.
GameObject effect = Instantiate(
    pickupEffectPrefab, transform.position, Quaternion.identity);
Destroy(effect, 2f);
```

Mỗi sự kiện có thể làm phát sinh một GameObject mới, Component setup và sau đó là chi phí hủy. `Destroy(effect, 2f)` không bảo đảm Particle/Audio đã phát xong đúng lúc hai giây; hiệu ứng ngắn có thể ở lại vô ích, còn âm thanh dài có thể bị cắt.

### Dùng pool

```text
Lần đầu: Get không có object rảnh
  -> Create Prefab
  -> Reset
  -> Play
  -> Release về pool

Lần tiếp: Get object rảnh
  -> Reset lại TOÀN BỘ trạng thái cần thiết
  -> Play tại vị trí mới
  -> Release về pool
```

Pooling đổi chi phí “tạo/hủy theo sự kiện” thành “tạo một số instance ban đầu rồi tái sử dụng”. Đổi lại, nó **giữ object và tài nguyên nhàn rỗi trong bộ nhớ**, đòi hỏi quản lý owner, reset và chính sách giới hạn. Nếu hiệu ứng rất hiếm, Prefab rất nhỏ hoặc đã được engine xử lý hiệu quả, pooling có thể không mang lại lợi ích đáng kể.

### Bảng quyết định nhanh

| Tình huống | Nên cân nhắc ObjectPool? | Lý do |
| --- | --- | --- |
| Hiệu ứng nhặt vật phẩm lặp hàng chục lần mỗi giây | **Có** | Instance cùng cấu trúc, tồn tại ngắn, reset được. |
| Đạn, dấu va chạm hoặc damage popup xuất hiện liên tục | **Có**, nếu lifetime được quản lý rõ | Tần suất tạo/hủy lớn và vòng đời lặp. |
| Một cutscene chỉ xuất hiện một lần trong cả màn | **Thường không cần** | Pool giữ memory nhàn rỗi không có lợi rõ. |
| Một boss duy nhất với state machine phức tạp | **Không mặc định** | Reset toàn bộ AI/physics/events có thể đắt và rủi ro hơn tạo mới. |
| VFX có script tham chiếu Scene khác, subscriber khó dọn | **Chỉ sau khi sửa ownership** | Dễ mang state cũ qua Scene. |
| Hàng nghìn đối tượng dữ liệu thuần managed | **Tùy trường hợp** | ObjectPool<GameObject> không thay chiến lược struct/jobs/data-oriented. |

## 4. Vòng đời chuẩn của một pooled instance

```mermaid
stateDiagram-v2
    [*] --> Created: Create instance lần đầu
    Created --> Inactive: Initialize + deactivate
    Inactive --> Borrowed: pool.Get / actionOnGet
    Borrowed --> Playing: Reset + PlayAt
    Playing --> Returning: Hết hạt + hết audio hoặc timeout
    Returning --> Inactive: pool.Release / actionOnRelease
    Returning --> Destroyed: Pool đầy khi Release
    Inactive --> Destroyed: pool.Clear/Dispose
    Destroyed --> [*]
```

Một instance nên có ít nhất ba bất biến:

1. **Đang ở pool:** GameObject không chạy hiệu ứng, không phát audio, không giữ timer/coroutine, không nằm trong một gameplay collection active.
2. **Đang được mượn:** không thể cho người khác mượn cùng instance; mọi dữ liệu từ lượt trước đã bị xóa hoặc khôi phục.
3. **Đang trả:** chỉ được trả **một lần** cho cùng lượt mượn; callback trễ của lượt trước không được trả nhầm instance đã mượn lại.

### Các callback của `ObjectPool<T>`

| Callback | Thời điểm | Trách nhiệm với VFX |
| --- | --- | --- |
| `createFunc` | Get khi chưa có object rảnh | Instantiate prefab, gắn owner pool, cache component, đưa về trạng thái ban đầu. |
| `actionOnGet` | Mỗi lần Get, kể cả instance mới | Reset state, đánh dấu in-use, bật GameObject để sẵn sàng Play. |
| `actionOnRelease` | Khi Release và pool còn nhận thêm object rảnh | Stop/Clear, dừng coroutine/audio, tắt GameObject. |
| `actionOnDestroy` | Pool không giữ object được trả vì đầy, hoặc Clear/Dispose hủy các instance nhàn rỗi | Destroy GameObject và tài nguyên do chính instance sở hữu. |
| `collectionCheck` | Kiểm lỗi đưa cùng instance vào pool nhiều lần, theo hỗ trợ của runtime/Editor | Hữu ích khi debug, **không thay** state guard và test trên Player. |

**`defaultCapacity` không tự prewarm prefab.** Nó chủ yếu là sức chứa cấu trúc dữ liệu nội bộ ban đầu. Muốn có sẵn N instance, cần chủ động `Get` N lần (giữ đồng thời) rồi `Release` chúng.

**`maxSize` không phải giới hạn số object đang hoạt động!** Với `ObjectPool<T>`, nó giới hạn lượng instance **nhàn rỗi được giữ lại** khi Release; nếu 100 hiệu ứng cùng lúc và pool trống, `Get` vẫn có thể tạo hơn `maxSize` active instances. Muốn giảm bớt VFX khi peak cao, đặt **ngân sách active riêng** trước `Get`.

## 5. Checklist reset: thứ gì còn sót sau lần nhặt trước?

Đặt lại `transform.position` là chưa đủ. Một Prefab VFX có thể chứa nhiều hệ thống có trạng thái riêng:

| Thành phần | State dễ bị giữ qua lượt cũ | Reset khi lấy ra/trả về |
| --- | --- | --- |
| **Transform** | Position, rotation, scale, parent hoặc offset đã bị animation/script thay đổi | Gắn lại đúng parent, scale mặc định, set world position/rotation mới, dọn child offsets nếu script có sửa. |
| **ParticleSystem** | Hạt còn sống, emission/trails/subemitters, seed/time, `isPlaying` | `Stop` với `StopEmittingAndClear`, thiết lập thông số mặc định đã lưu, sau đó `Play` đúng root. |
| **TrailRenderer** | Vệt của lần cũ và đường nối từ vị trí cũ tới mới | `Clear()`, tốt nhất cả sau khi teleport sang điểm spawn mới. |
| **AudioSource** | Clip, volume, pitch, loop, mixer group, spatialBlend, playhead | `Stop()`, phục hồi cấu hình đã thay, sau đó `Play()` đúng clip và vị trí. |
| **Animator** | Current state, normalizedTime, parameters/triggers | Reset parameters/`Rebind()` khi thực sự dùng Animator và kiểm chi phí; không mặc định mọi Prefab phải gọi. |
| **SpriteRenderer/Renderer** | Color/alpha, material instance, `MaterialPropertyBlock` | Phục hồi giá trị; tránh vô tình tạo material mới bằng `renderer.material` mỗi lượt. |
| **UI/TMP** | Text, alpha, scale, animation, vị trí HUD | Xóa text cũ và trạng thái fade, bind dữ liệu mới. |
| **Coroutine/async/tween** | Timer trả pool, callback hoàn tất, tween đang chạy | Hủy tác vụ cũ; dùng generation token để callback trễ không chạm lượt mới. |
| **Event subscriptions** | Sự kiện từ Scene/input/gameplay cũ | Unsubscribe đúng owner hoặc tránh giữ subscriber khi inactive. |
| **Physics** | Rigidbody velocity/angularVelocity, collider trigger state | Reset velocity và collision state nếu object có tham gia physics. |
| **Gameplay fields** | Damage, target, owner, collected, attack timestamp | Không dựa vào VFX reset để sửa nghiệp vụ; gameplay object cần quy tắc riêng. |

**Trọng tâm:** pool chỉ biết giữ instance; nó **không tự khôi phục state**. `gameObject.SetActive(false)` không xóa TrailRenderer, không chắc hủy mọi Task/tween bên ngoài, và `OnEnable` không được coi là phép reset toàn bộ.

### Reset trước hay sau khi bật?

Một trình tự dễ kiểm:

```text
ActionOnGet:
  1. Đánh dấu instance được mượn, tăng generation.
  2. Hủy coroutine/tween cũ.
  3. Stop/Clear particles + trails + audio.
  4. Khôi phục default mutable state/scale/parent.
  5. SetActive(true).

PlayAt:
  6. Đặt world position/rotation mới.
  7. TrailRenderer.Clear() lần nữa sau teleport.
  8. Play particle/audio.
  9. Khởi động một tác vụ auto-return cho generation này.
```

Prefab mẫu nên có `ParticleSystem.main.playOnAwake = false` và `AudioSource.playOnAwake = false`, để việc `SetActive(true)` không tự phát hiệu ứng **trước** khi code gán vị trí mới.

## 6. Setup Scene và Prefab trong Unity

Ví dụ game 3D:

```text
PickupLab (Scene)
├── GameLoop / SaveManager
├── Player
│   ├── Rigidbody hoặc CharacterController theo project
│   ├── Collider
│   └── CrystalWallet (nhận thưởng theo gameplay)
├── CrystalPickup_01 .. CrystalPickup_30
│   ├── Collider (Is Trigger = true)
│   └── CrystalPickup (gửi sự kiện nhặt, không sinh VFX thủ công)
└── PickupVfxPool (GameObject chủ sở hữu pool)
    └── PickupVfx.prefab (asset được tham chiếu, KHÔNG đặt instance dư)
        ├── PickupVfx (root script, root tắt khi nằm trong pool)
        ├── ParticleRoot (ParticleSystem, Play On Awake = off)
        │   └── Sparks/Glow child systems
        ├── Trail (TrailRenderer nếu có)
        └── Audio (AudioSource, Play On Awake = off)
```

### Cấu hình cần làm trên Inspector

1. Tạo `PickupVfx.prefab` có script quản lý hiệu ứng, một `ParticleSystem` root được khai báo rõ, các particle con/subemitters theo nhu cầu.
2. Tắt **Play On Awake**, tắt looping nếu hiệu ứng phải tự kết thúc; đặt duration/lifetime đủ để hạt cuối biến mất trước khi recycle.
3. Cấu hình `TrailRenderer`/`AudioSource` tùy nhu cầu; AudioClip phải là âm thanh nhặt ngắn, không loop.
4. Tạo GameObject `PickupVfxPool` trong Scene bootstrap hoặc một Scene có lifetime rõ; kéo Prefab vào trường tham chiếu.
5. Đặt `initialCapacity`, `prewarmCount`, `maxInactive`, `maxConcurrent` theo tải dự kiến thay vì chọn số lớn vô hạn.
6. Gán pool cho các `CrystalPickup` hoặc đưa qua service/factory theo kiến trúc; tránh tìm `FindObjectOfType` mỗi lần nhặt.
7. Thử vòng nhặt–trả–nhặt ở **hai vị trí xa nhau** để thấy ngay lỗi vệt kéo dài từ điểm cũ.

### Quy tắc parent

Ví dụ giữ mọi instance của pool làm **con của `PickupVfxPool`** và di chuyển bằng **world position**. Không reparent vào CrystalPickup sắp bị Destroy; nếu làm vậy, khi CrystalPickup bị xóa, VFX sẽ chết theo và pool mất quyền quản lý. Khi cần follow target, hãy quản lý reference/target lifecycle độc lập, clear khi Release.

## 7. C# phần 1 — một hiệu ứng tự biết trả về pool

File `PickupVfx.cs` đặt trên root Prefab hiệu ứng. Nó không cộng pha lê, chỉ quản lý **ParticleSystem, AudioSource, TrailRenderer** và thời điểm trả về. Ví dụ dùng một ParticleSystem root có thể chơi cả các child systems; nếu thiết kế có nhiều particle roots độc lập, mở rộng thành danh sách roots được chỉ định rõ thay vì tự Play mọi subemitter.

```csharp
using System.Collections;
using UnityEngine;

public sealed class PickupVfx : MonoBehaviour
{
    [SerializeField] private ParticleSystem particleRoot;
    [SerializeField, Min(0.25f)]
    private float maxActiveSeconds = 6f;

    private ParticleSystem[] allParticles;
    private TrailRenderer[] trails;
    private AudioSource audioSource;
    private PickupVfxPool ownerPool;
    private Transform originalParent;
    private Vector3 originalScale;
    private AudioClip originalClip;
    private float originalVolume;
    private float originalPitch;
    private bool originalLoop;
    private float originalSpatialBlend;

    private Coroutine returnRoutine;
    private int useGeneration;
    private bool isReturned = true;

    // Pool gọi một lần cho mỗi instance mới tạo,
    // kể cả khi Prefab root đang inactive.
    public void Initialize(PickupVfxPool pool)
    {
        ownerPool = pool;
        originalParent = transform.parent;
        originalScale = transform.localScale;

        allParticles =
            GetComponentsInChildren<ParticleSystem>(true);
        trails = GetComponentsInChildren<TrailRenderer>(true);
        audioSource =
            GetComponentInChildren<AudioSource>(true);

        if (particleRoot == null && allParticles.Length > 0)
            particleRoot = allParticles[0];

        if (audioSource != null)
        {
            originalClip = audioSource.clip;
            originalVolume = audioSource.volume;
            originalPitch = audioSource.pitch;
            originalLoop = audioSource.loop;
            originalSpatialBlend = audioSource.spatialBlend;
        }

        StopAndClear();
    }

    // Mỗi Get đều phải đi qua đây trước khi phát.
    public void PrepareForReuse()
    {
        CancelOldReturn();
        useGeneration++;
        isReturned = false;

        if (transform.parent != originalParent)
            transform.SetParent(originalParent, false);
        transform.localScale = originalScale;
        StopAndClear();
    }

    public void PlayAt(Vector3 worldPosition, Quaternion rotation)
    {
        if (isReturned)
            return;

        transform.SetPositionAndRotation(worldPosition, rotation);

        // Xóa thêm một lần sau teleport để không nối
        // vệt của vị trí cũ và vị trí mới.
        foreach (TrailRenderer trail in trails)
            if (trail != null) trail.Clear();

        if (particleRoot != null)
            particleRoot.Play(true);

        if (audioSource != null && audioSource.clip != null)
            audioSource.Play();

        returnRoutine =
            StartCoroutine(ReturnAfterPlaying(useGeneration));
    }

    private IEnumerator ReturnAfterPlaying(int token)
    {
        // Cho ParticleSystem một frame để cập nhật trạng thái.
        yield return null;
        float elapsed = 0f;

        while (elapsed < maxActiveSeconds)
        {
            if (isReturned || token != useGeneration)
                yield break;

            bool hasLivingParticles = false;
            foreach (ParticleSystem particle in allParticles)
            {
                if (particle != null && particle.IsAlive(false))
                {
                    hasLivingParticles = true;
                    break;
                }
            }

            bool audioPlaying = audioSource != null &&
                                audioSource.isPlaying;
            if (!hasLivingParticles && !audioPlaying)
                break;

            // Dùng game-time: khi Time.timeScale = 0, bộ
            // hẹn giờ không đếm tiếp trong ví dụ.
            elapsed += Time.deltaTime;
            yield return null;
        }

        returnRoutine = null;
        ReturnOnce();
    }

    public void ReturnOnce()
    {
        if (isReturned)
            return; // Chặn hai callback trả cùng lượt.

        isReturned = true;
        ownerPool.Return(this);
    }

    // Callback actionOnRelease: chỉ khôi phục state.
    public void PrepareForStorage()
    {
        CancelOldReturn();
        StopAndClear();
        gameObject.SetActive(false);
    }

    private void CancelOldReturn()
    {
        if (returnRoutine == null)
            return;

        StopCoroutine(returnRoutine);
        returnRoutine = null;
    }

    private void StopAndClear()
    {
        if (allParticles != null)
        {
            foreach (ParticleSystem particle in allParticles)
            {
                if (particle != null)
                    particle.Stop(
                        false,
                        ParticleSystemStopBehavior.StopEmittingAndClear);
            }
        }

        if (trails != null)
        {
            foreach (TrailRenderer trail in trails)
                if (trail != null) trail.Clear();
        }

        if (audioSource != null)
        {
            audioSource.Stop();
            audioSource.clip = originalClip;
            audioSource.volume = originalVolume;
            audioSource.pitch = originalPitch;
            audioSource.loop = originalLoop;
            audioSource.spatialBlend = originalSpatialBlend;
        }
    }
}
```

### Đọc mẫu theo vòng đời

- `Initialize` cache Component một lần; không liên tục gọi `GetComponentInChildren` trong mỗi pickup.
- `PrepareForReuse` tăng `useGeneration`, dừng coroutine cũ, khôi phục scale/parent và clear mọi thứ đang chơi.
- `PlayAt` đặt **world transform mới** rồi clear trails trước khi phát, ngăn đường nối kỳ lạ giữa hai viên pha lê cách xa nhau.
- `ReturnAfterPlaying` chờ hạt/audio hết, nhưng có `maxActiveSeconds` để tự giải phóng hiệu ứng có particle looping hoặc bug không kết thúc.
- `ReturnOnce` đánh dấu đã trả **trước** khi gọi pool, ngăn callback lặp hoặc code ngoài gọi release lần hai.
- `PrepareForStorage` Stop/Clear rồi mới tắt GameObject. Không dựa vào `OnDisable` để tự gọi `Release`.

### Những giới hạn cần hiểu

1. **Pause:** timer dùng `Time.deltaTime`, do đó khi `timeScale=0` sẽ đợi. Một AudioSource có thể vẫn chơi theo chính sách audio/pause của game; nếu muốn trả theo **thời gian thực**, phải thiết kế riêng bằng `Time.unscaledDeltaTime`/`WaitForSecondsRealtime` và kiểm tra hạt có dùng unscaled time hay không.
2. **Looping:** nếu ParticleSystem hoặc AudioSource loop, timeout sẽ cắt effect. Với pickup VFX ngắn, nên **tắt loop trong Inspector** và xem timeout như biện pháp phòng lỗi.
3. **Nested transforms:** ví dụ reset root scale/position/rotation, nhưng **không reset mọi child local transform** nếu Animator/tween thay đổi chúng. Prefab dùng animation phức tạp phải snapshot/restore các child properties liên quan.
4. **Multi-audio:** ví dụ chỉ cache một `AudioSource`; nếu Prefab có nhiều nguồn audio, mở rộng thành mảng và phục hồi từng nguồn.
5. **External tween/Task:** `StopCoroutine` chỉ hủy coroutine của chính component; nó **không tự hủy** DOTween, animation callback hoặc Task từ service bên ngoài. Phải giữ owner/handle và stop/cancel theo API đó.
6. **Token không phải server authority:** `useGeneration` chỉ chống callback trễ trong cùng instance. Nó không chống một giao dịch nhặt item trùng qua mạng/save.

## 8. C# phần 2 — Pool manager, prewarm và ngân sách active

File `PickupVfxPool.cs` đặt lên GameObject quản lý pool trong Scene. `ObjectPool<T>` giữ object nhàn rỗi theo cơ chế LIFO; ví dụ **prewarm** vào đầu Scene và **bỏ qua VFX** khi quá nhiều instance đang hoạt động.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;

public sealed class PickupVfxPool : MonoBehaviour
{
    [SerializeField] private PickupVfx prefab;

    [Header("Pool giữ instance nhàn rỗi")]
    [SerializeField, Min(1)]
    private int initialCapacity = 24;
    [SerializeField, Min(1)]
    private int maxInactive = 40;
    [SerializeField, Min(0)]
    private int prewarmCount = 24;

    [Header("Ngân sách VFX đồng thời (khác maxInactive)")]
    [SerializeField, Min(1)]
    private int maxConcurrent = 48;

    private ObjectPool<PickupVfx> pool;
    private bool shuttingDown;

    private void OnValidate()
    {
        initialCapacity = Mathf.Max(1, initialCapacity);
        maxInactive = Mathf.Max(initialCapacity, maxInactive);
        maxConcurrent = Mathf.Max(1, maxConcurrent);
        prewarmCount = Mathf.Clamp(
            prewarmCount, 0, Mathf.Min(maxInactive, maxConcurrent));
    }

    private void Awake()
    {
        if (prefab == null)
        {
            Debug.LogError("PickupVfxPool chưa gán prefab.", this);
            enabled = false;
            return;
        }

        pool = new ObjectPool<PickupVfx>(
            createFunc: CreateInstance,
            actionOnGet: OnBorrow,
            actionOnRelease: OnStore,
            actionOnDestroy: DestroyInstance,
            collectionCheck: true,
            defaultCapacity: initialCapacity,
            maxSize: maxInactive);

        Prewarm();
    }

    private PickupVfx CreateInstance()
    {
        PickupVfx instance = Instantiate(prefab, transform);
        instance.gameObject.SetActive(false);
        instance.Initialize(this);
        return instance;
    }

    private void OnBorrow(PickupVfx instance)
    {
        instance.PrepareForReuse();
        instance.gameObject.SetActive(true);
    }

    private void OnStore(PickupVfx instance)
    {
        instance.PrepareForStorage();
    }

    private void DestroyInstance(PickupVfx instance)
    {
        if (instance != null)
            Destroy(instance.gameObject);
    }

    private void Prewarm()
    {
        // Phải giữ N object đang được mượn cùng lúc;
        // Get + Release ngay trong mỗi vòng sẽ chỉ tái
        // dùng một object, KHÔNG tạo N instance.
        var borrowed = new List<PickupVfx>(prewarmCount);
        for (int i = 0; i < prewarmCount; i++)
            borrowed.Add(pool.Get());

        foreach (PickupVfx instance in borrowed)
            pool.Release(instance);
    }

    public bool TryPlay(Vector3 worldPosition)
    {
        if (shuttingDown || pool == null || !isActiveAndEnabled)
            return false;

        // maxInactive không chặn số instance đang active.
        // Đây mới là ngân sách concurrent thực của bài.
        if (pool.CountActive >= maxConcurrent)
            return false;

        PickupVfx instance = pool.Get();
        instance.PlayAt(worldPosition, Quaternion.identity);
        return true;
    }

    internal void Return(PickupVfx instance)
    {
        if (instance == null)
            return;

        if (shuttingDown || pool == null)
        {
            Destroy(instance.gameObject);
            return;
        }

        pool.Release(instance);
    }

    public void LogCounts()
    {
        if (pool == null)
            return;

        Debug.Log(
            $"[PICKUP-POOL] all={pool.CountAll}, " +
            $"active={pool.CountActive}, " +
            $"inactive={pool.CountInactive}", this);
    }

    private void OnDestroy()
    {
        shuttingDown = true;
        pool?.Clear();  // Hủy các instance nhàn rỗi.
        pool = null;

        // Instance active vẫn là con của Pool GameObject,
        // nên bị Destroy theo hierarchy khi pool root chết.
    }
}
```

### Tại sao cần cả `maxInactive` và `maxConcurrent`?

`maxInactive=40` nói rằng pool **giữ tối đa 40 instance đã trả**; khi nhiều hơn được trả, `actionOnDestroy` có thể được gọi thay vì lưu thêm. Nhưng khi cả 40 đã active, `Get` vẫn có thể tạo instance mới, nên `maxConcurrent=48` là quy tắc riêng: **nếu đang có 48 VFX thì bỏ VFX thứ 49**. Người chơi vẫn nhận pha lê bình thường.

**Bỏ VFX là một chính sách, không phải mặc định luôn đúng.** Với hiệu ứng quan trọng như cảnh báo sát thương, không nên drop âm thầm. Có thể ưu tiên VFX gần camera, dùng LOD VFX, coalesce nhiều pickup thành một burst hoặc dùng hiệu ứng UI tổng hợp. Đối với hạt nhặt pha lê trang trí, drop có kiểm soát thường chấp nhận được.

### Những điều cần ghi trong QA

- `Prewarm` tạo và giữ nhiều instance trong giai đoạn khởi tạo, có thể làm **loading spike** và tăng memory ban đầu. Không chạy prewarm trong frame đầu gameplay cần phản hồi nhanh.
- `ObjectPool<T>` **không tự là thread-safe**. Mọi `Instantiate`/`Destroy`/`SetActive`/ParticleSystem/Transform APIs của Unity phải được điều phối trên **Unity main thread**. Callback nền phải dispatch trước khi gọi `TryPlay`.
- `pool.Clear()` hủy các instance nhàn rỗi; bản thân `ObjectPool<T>` không biết toàn bộ GameObjects active bên ngoài. Mẫu này buộc tất cả effect instances vẫn là **children của pool root** để chúng được dọn cùng Scene. Nếu reparent/detach, cần cơ chế tracking active và teardown riêng.
- `LogCounts` là hàm debug có chủ đích, **không gọi trong mỗi frame**. Nội dung log có allocation và chi phí Console/Player log.
- Nếu game có SceneManager additive hoặc `DontDestroyOnLoad`, chọn **một owner pool per Scene hoặc persistent service**, tránh sinh nhiều pool cùng cấp phát asset sau transition.

## 9. C# phần 3 — nhặt vật phẩm một lần, hiệu ứng có thể được bỏ qua

Để ví dụ khép kín, ta tạo một `CrystalWallet` lưu số pha lê trong bộ nhớ và một pickup có trigger. Đây là **gameplay single-player mẫu**, không phải hệ save/commerce/backend production. VFX pool được gọi sau khi cộng thành công nhưng **không quyết định kết quả gameplay**.

### `CrystalWallet.cs`

```csharp
using UnityEngine;

public sealed class CrystalWallet : MonoBehaviour
{
    public int Crystals { get; private set; }

    public void AddCrystals(int amount)
    {
        if (amount <= 0)
            return;

        Crystals += amount;
        // Production: phát event cho HUD và SaveManager
        // tại một điểm cập nhật gameplay có chủ sở hữu.
    }
}
```

### `CrystalPickup.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class CrystalPickup : MonoBehaviour
{
    [SerializeField] private PickupVfxPool effectPool;
    [SerializeField, Min(1)] private int crystalAmount = 1;

    private bool collected;

    private void OnTriggerEnter(Collider other)
    {
        if (collected)
            return;

        // Nếu Collider nằm ở child của Player, tìm wallet
        // từ Collider đi lên root. Chỉ dùng trong sự kiện nhặt.
        CrystalWallet wallet =
            other.GetComponentInParent<CrystalWallet>();
        if (wallet == null)
            return;

        // Chặn nhiều Collider/callback cùng nhặt một item.
        collected = true;
        wallet.AddCrystals(crystalAmount);

        // VFX là phần tùy chọn. Nếu pool hết budget,
        // crystalAmount vẫn đã được cộng chính xác.
        if (effectPool != null)
            effectPool.TryPlay(transform.position);

        // Ví dụ KHÔNG pool đối tượng gameplay pickup.
        // Có thể thiết kế pool khác khi thật sự cần.
        Destroy(gameObject);
    }
}
```

### Yêu cầu về Collider và vòng đời

- Đặt Collider của pickup là **Is Trigger**, bảo đảm cấu hình Rigidbody/Collider layers hợp lệ để `OnTriggerEnter` được gọi trong physics pipeline Unity; với 2D, thay bằng `Collider2D`/`OnTriggerEnter2D`.
- `collected` ngăn một instance vật phẩm cộng hai lần khi Player có nhiều Colliders hoặc trigger callback lặp trước khi `Destroy` thực thi cuối frame.
- `Destroy(gameObject)` chỉ áp cho **pickup vật lý** trong ví dụ, không phải effect pool. Nếu muốn pool cả vật phẩm, cần state machine riêng cho spawn/availability, save identity, collider reset và quyền nhặt — đừng tái dùng logic VFX để cấp thưởng.
- `CrystalWallet` chỉ giữ số trong RAM, chưa persist qua Scene/restart. Hệ save/cloud cần quyết định thời điểm commit và identity của pickup; test VFX pool không chứng minh dữ liệu tiến trình an toàn.
- Khi có Netcode, client không được tự gọi `AddCrystals` làm quyền thưởng cuối; server authoritative xác minh pickup ID/owner và gửi state. VFX có thể chơi trên client như biểu diễn.

## 10. Những bẫy vòng đời thường tạo double release

Một sai lầm là viết:

```csharp
// KHÔNG dùng trực tiếp như thế này.
private void OnDisable()
{
    pool.Release(this);
}
```

Khi `actionOnRelease` gọi `gameObject.SetActive(false)`, `OnDisable` chạy và **lại Release** chính object vừa được trả. Trong Editor, collection check có thể phát hiện; ở môi trường không kiểm, internal pool state có thể bị sai hoặc object được mượn hai lần.

**Thiết kế an toàn hơn:** chỉ phương thức `ReturnOnce()` của VFX quyết định trả. `OnDisable` và `OnDestroy` nên dọn các subscription/resources cục bộ phù hợp, **không mặc định Release ngược vào pool**. Nếu có cơ chế buộc trả khi disable từ bên ngoài, cần một owner rõ và state guard, tránh reentrant callback.

### Race của coroutine lượt cũ

```text
t=0.00: FX #17 cho pha lê A, token=4
t=0.50: FX #17 Return, vào pool
t=0.60: FX #17 Get cho pha lê B, token=5
t=0.65: Callback/tween cũ của A đến muộn

Sai: callback cũ gọi Release(#17)
     -> B đang phát bị tắt giữa chừng!

Đúng: callback lưu token=4;
      nếu current token=5, bỏ qua.
```

Ví dụ `PickupVfx` đã có **`useGeneration`** trong coroutine và `CancelOldReturn` trước khi tái dùng. Nếu một plugin animation/âm thanh có **callback riêng**, nó cũng phải kiểm token hoặc hủy callback chính xác theo lifetime.

**Lưu ý:** chỉ dùng `bool isActive` không phân biệt lượt A và B. Sau khi FX được mượn lại, bool lại true; callback của A có thể tưởng mình vẫn đúng. Generation tăng theo mỗi `Get` giải quyết vấn đề **stale callback trong một instance**.

## 11. Cách quyết định thời điểm trả effect

| Chính sách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Delay cố định** với coroutine/timer | Đơn giản, ổn khi Prefab được thiết kế thời lượng cố định | Âm thanh/hạt dài có thể bị cắt; hiệu ứng ngắn giữ quá lâu. |
| **ParticleSystem.IsAlive** | Phù hợp với hạt không looping, kể cả lifetime thay đổi | Không tính AudioSource hoặc tween ngoài hệ particles. |
| **AudioSource.isPlaying + IsAlive** | Không trả khi audio hoặc hạt còn chơi | Audio loop/bị pause có thể kéo dài; vẫn cần max lifetime. |
| **ParticleSystem stop callback** | Tiết kiệm polling khi cấu hình Stop Action Callback đúng | Callback có thể xuất hiện ở thời điểm không như dự kiến với nhiều child/subemitters; cần guard. |
| **Explicit completion from animator/tween** | Hợp VFX có timeline được điều khiển | Phải cancel/hủy callback cũ, không double release. |
| **Max lifetime timeout** | Chặn effect kẹt do loop hoặc lỗi plugin | Có thể cắt hiệu ứng hợp lệ nếu ngưỡng quá nhỏ. |

Ví dụ dùng **IsAlive + isPlaying + timeout**. Nó vẫn kiểm mỗi frame **chỉ trên object active**; số objects đồng thời có ngân sách. Với nhiều nghìn instances, cân nhắc hiệu ứng đơn giản hơn, batch/ParticleSystem shared hoặc điều phối completion tập trung.

### Khi dùng `OnParticleSystemStopped`

Trong Unity, một ParticleSystem có cấu hình `Stop Action = Callback` có thể gửi `OnParticleSystemStopped` tới script liên quan khi hệ dừng, theo cơ chế hỗ trợ. Nếu effect có nhiều particle children, âm thanh/tween kéo dài hoặc `Stop(true, StopEmittingAndClear)` được gọi lúc reset, không được kết luận chỉ một callback là tất cả VFX đã kết thúc. Muốn dùng callback để Release phải kiểm **đúng generation và các hệ phụ đã hoàn tất**, không Release ngay trong callback bất kỳ.

## 12. Trạng thái Animator, shader và vật liệu thường bị quên

Một pickup effect có SpriteRenderer đổi alpha, Animator scale/root rotation hoặc shader property `_Dissolve`. Nếu sau lượt A, alpha bằng 0 và lượt B không reset, hiệu ứng B có thể vô hình dù ParticleSystem đã phát.

### Quy tắc

- Nếu Animator thay local position/scale và state, có thể dùng `Animator.Rebind()`/`Animator.Update(0f)` lúc checkout theo bản Unity, nhưng đo chi phí và kiểm lại triggers/parameters.
- Với fading script, lưu **default alpha/color** và phục hồi; nếu dùng `MaterialPropertyBlock`, clear/reset các property được thay. Chú ý MaterialPropertyBlock có thể ảnh hưởng SRP Batcher tùy render pipeline.
- Không truy `renderer.material` mỗi lần để reset color: property đó có thể **tạo material instance** và tăng memory/draw calls. Dùng shared materials đúng khi bất biến, hoặc cơ chế per-instance data được lựa chọn.
- Nếu scale tween được áp lên child, việc reset `transform.localScale` của **root** không tự phục hồi scale của child. Cache transforms cần sửa ở nơi sở hữu chúng.
- Nếu effect có Light/Decal/Volume, phải khôi phục intensity, enabled và lifetime nếu gameplay tạm đổi.

**Tối ưu bền vững:** tách phần “Prefab mặc định” khỏi “các field được runtime thay đổi”. Mỗi runtime-mutated field phải có nơi reset và bài test cụ thể. Không reset hàng trăm component không liên quan “cho chắc” vì chính reset cũng có chi phí.

## 13. Âm thanh nhặt vật phẩm: chọn chiến lược phù hợp

Một `AudioSource` gắn vào pooled VFX giúp âm thanh đi theo vị trí pickup, nhưng cũng khiến lifetime của effect phải tính cả âm thanh. Nếu 30 pickup đồng thời, có thể có 30 AudioSources; số voice và sound design phải được quản lý.

| Chiến lược | Khi phù hợp | Chú ý |
| --- | --- | --- |
| **AudioSource trong VFX Prefab** | SFX 3D ngắn ở vị trí pickup | Reset clip/volume/pitch/loop, giữ effect tới khi audio kết thúc hoặc policy cắt. |
| **Một AudioManager với audio pool riêng** | Nhiều VFX dùng chung hệ âm thanh | Quản lý giới hạn voice và vị trí 3D tách particle lifecycle. |
| **AudioSource.PlayOneShot** trên nguồn được quản lý | Nhiều clip ngắn không đòi source riêng cho mỗi effect | Không Stop source sớm làm cắt OneShot; theo dõi voice concurrency. |
| **Gộp âm thanh theo burst** | Hút nhiều pha lê cùng lúc | Không phát 50 tiếng giống nhau làm méo âm; dùng throttling/variation. |

**Không nhất thiết giữ VFX sống đúng bằng AudioClip.length** nếu pitch/loop/audio mixer/pause policies làm thời lượng khác. `AudioSource.isPlaying` và một thời hạn tối đa được thiết kế phù hợp thường an toàn hơn một con số cố định, nhưng vẫn phải test pause và cắt audio.

## 14. Prewarm và giới hạn bộ nhớ: tính thay vì đoán

Giả sử một màn chơi có nhịp nhặt trung bình **24 pha lê/giây** trong một đoạn hút vật phẩm; mỗi effect sống khoảng **0,8 giây**. Số effect đồng thời kỳ vọng theo công thức gần đúng:

```text
activeConcurrent ≈ spawnRate × activeLifetime
                 ≈ 24/s × 0,8 s
                 ≈ 19,2 instance → khoảng 20 instance
```

Một cấu hình ban đầu có thể là **prewarm 24, maxInactive 40, maxConcurrent 48**. Đây chỉ là **gợi ý cho bài tập**, không phải số cố định của Unity. Nếu thực tế có một burst 60 pickup trong một frame, `maxConcurrent=48` nghĩa là tối đa 48 VFX được hiển thị (hoặc chính sách ưu tiên khác), dù thưởng gameplay vẫn được ghi nhận đủ.

### Đặc biệt với burst

Nhịp trung bình 24/s không phản ánh mọi điểm cực đại. Nên đo:

- **Peak concurrent VFX** trong scenario thực.
- **Số Get phải Create** ngoài prewarm.
- **Số VFX bị drop** vì maxConcurrent.
- **CountInactive và CountAll** sau màn/Scene load.
- **Time spent prewarming** trong loading, không đưa vào frame đầu cần input.
- **Memory retained** do ParticleSystems, textures, AudioClips và Prefab references.

### Không nhầm capacity

| Giá trị | Ý nghĩa với `ObjectPool<T>` | Nếu quá thấp/quá cao |
| --- | --- | --- |
| `defaultCapacity` | Sức chứa cấu trúc dữ liệu nội bộ ban đầu | Quá thấp có thể làm collection nới; quá cao giữ overhead nhỏ không cần. |
| `prewarmCount` | Số instance chủ động tạo/return trước gameplay | Thấp gây Instantiate lúc burst; cao tăng loading/memory. |
| `maxSize`/`maxInactive` | Số instance **được giữ khi đã Release** | Thấp phải tạo/hủy lại; cao giữ memory nhàn rỗi. |
| `maxConcurrent` (policy riêng) | Trần VFX active tại một thời điểm | Thấp mất hiệu ứng; cao tạo peak CPU/GPU/memory. |

**Thực tế đo trước, điều chỉnh sau.** Pool không làm giảm số ParticleSystems đang hoạt động trong một burst; nó chủ yếu giảm cấp phát tạo/hủy và giúp kiểm soát retention. Nếu GPU fill-rate/overdraw mới là bottleneck, ObjectPool không giải quyết gốc rễ: cần giảm số hạt, kích thước màn hình chiếm bởi particle, render mode, shader hoặc tần suất VFX.

## 15. ObjectPool<T> và LinkedPool<T> nên chọn loại nào?

`UnityEngine.Pool` có các triển khai khác nhau theo phiên bản Unity:

| Loại | Đặc điểm | Phù hợp |
| --- | --- | --- |
| `ObjectPool<T>` | Dùng cấu trúc lưu phần tử nhàn rỗi kiểu stack/list theo implementation Unity; API Get/Release, count, clear | Điểm khởi đầu đơn giản cho GameObject VFX; dễ quan sát CountActive/Inactive. |
| `LinkedPool<T>` | Dùng cấu trúc danh sách liên kết cho phần tử nhàn rỗi theo implementation | Có thể hữu ích trong profile nhất định, nhưng node overhead/behavior cần đo; không tự nhiên nhanh hơn. |
| Pool tự viết | Quyết định ownership, eviction/LRU, priority, hard max active, async create | Khi cần chính sách mà built-in pool không đáp ứng; dễ tạo lỗi lifecycle hơn. |

**Không chọn LinkedPool chỉ vì tên “linked”** hoặc đổi implementation theo suy đoán về tốc độ. Dùng Unity Profiler trên version/device thực và so thêm số lượng allocations, cache misses, peak memory. Phần lớn workshop pickup VFX nên bắt đầu với `ObjectPool<T>` để tập trung vào reset state và ownership.

## 16. Điều gì xảy ra khi Scene unload hoặc chuyển sang Scene khác?

Một pool Scene-scoped trong `PickupLab` chỉ nên sống chừng nào Scene còn hoạt động. Khi load Scene mới:

1. Không tạo VFX mới từ Scene đang unload.
2. Các effect đang chạy phải thuộc lifecycle manager hoặc được hủy rõ.
3. Các effect nhàn rỗi được `Clear`/`Dispose` theo owner, không giữ tham chiếu sang Scene đã unload.
4. Các callbacks/Coroutine/Audio/Tween từ Scene cũ không được gọi `Release` vào pool đã bị Destroy.
5. Scene mới tạo một pool riêng hoặc nhận pool persistent đã được thiết kế với quy tắc retention qua Scene.

Ví dụ manager **giữ tất cả effect GameObjects dưới pool root**, gọi `pool.Clear()` khi manager bị hủy để dọn inactive instances; các active children được Unity hủy theo parent hierarchy. Nếu game có script **reparent FX ra ngoài pool root** hoặc static dictionary giữ effect, phải bổ sung tracking active/cleanup — thiết kế mẫu không còn đủ.

### Persistent pool có nên dùng `DontDestroyOnLoad`?

Có thể, nếu nhiều Scene dùng **cùng Prefab**, cần tránh prewarm lại và đủ bộ nhớ cho retention. Nhưng cần:

- Một instance service thật sự, không tạo thêm ở từng Scene.
- Không giữ reference đến Pickup/Player/AudioMixer của Scene cũ.
- Bỏ hoặc trả những active effects đang ở Scene cũ trước khi scene chuyển, theo policy.
- Tránh cùng một Material/AudioClip/AssetBundle bị pin trong RAM qua toàn game.

**Không mặc định mọi pool nên global.** Với Prefab boss đặc thù chỉ xuất hiện ở một chapter, pool theo Scene/chapter thường dễ quản lý bộ nhớ hơn.

## 17. Addressables và pool: quyền sở hữu Prefab không tự biến mất

Nếu `PickupVfx.prefab` được tải bằng Addressables, pool có thêm **một tầng ownership của asset handle**. Không được Release prefab handle rồi tiếp tục tạo VFX từ Prefab đã được giải phóng dependencies.

```text
Addressables.LoadAssetAsync<GameObject>(key)
  -> giữ AssetHandle trong lifecycle của pool
  -> instantiate VFX instances từ prefab đã tải
  -> Get/Release VFX trong suốt gameplay
  -> dọn active+inactive GameObjects đúng thứ tự
  -> chỉ sau đó Release AssetHandle
```

| Mẫu tải | Cần làm gì khi dọn? |
| --- | --- |
| `LoadAssetAsync<GameObject>` rồi `Instantiate` bằng Unity | Destroy mọi instances do pool tạo, sau đó Release asset handle còn giữ. |
| `Addressables.InstantiateAsync` | Quản lý và gọi `Addressables.ReleaseInstance` cho đúng instances theo contract Addressables, không thay bằng return-to-pool đơn thuần. |
| Prefab tham chiếu trực tiếp trong Scene/Player | Không cần Addressables handle riêng cho nguồn prefab; vẫn phải dọn GameObjects khi pool owner mất. |

**Đừng trộn các kiểu tạo rồi áp cùng cách hủy cho mọi instance.** Một pool dùng `Addressables.InstantiateAsync` còn có async create callback, cancellation và handle owner phức tạp hơn ví dụ đồng bộ. Với Prefab nhỏ đã nằm trong Scene, pooling đồng bộ đơn giản thường dễ kiểm chứng trước.

## 18. Tối ưu CPU không đồng nghĩa tối ưu GPU

ObjectPool thường nhắm giảm setup/teardown và allocations CPU. Nhưng số effects active, số hạt, overdraw và shader không giảm chỉ vì tái sử dụng GameObject.

| Hạng mục | Pool có thể giúp? | Vẫn cần biện pháp khác |
| --- | --- | --- |
| GameObject create/destroy spikes | **Có thể** giảm, nhất là burst | Prewarm, giới hạn số active, thiết kế component đơn giản. |
| Managed GC allocations do scripts tạo/hủy | **Có thể**, nếu code reset ít allocate | Không log/allocate per-frame, cache references, tránh closure/tween allocations lặp. |
| CPU ParticleSystem simulation | **Không tự giảm** khi cùng số particles đang chạy | Giảm spawn count/particle count, culling/LOD/simulation budget. |
| GPU overdraw của flash/glow trong suốt | **Không** | Giảm kích thước hạt, shader cost, alpha overdraw và số effects đồng thời. |
| Âm thanh quá nhiều voice | **Không** | Audio concurrency, voice priority và gộp burst SFX. |
| RAM retained của Prefab/particle textures | Có thể **tăng** do giữ object nhàn rỗi | MaxInactive, scene-scoped pool, asset unload đúng owner. |
| FPS khi nhặt một pha lê hiếm | Có thể khác rất ít | Đo trên thiết bị; không tối ưu nếu không có bottleneck. |

### Đo đúng trên Player build

1. Tạo **hai biến thể** trên cùng Unity revision/target/quality: A instantiate/destroy, B ObjectPool; chỉ thay cơ chế VFX.
2. Dùng **cùng Scene, camera path, số pha lê, seed/tần suất nhặt, độ sáng/render scale và thiết bị**.
3. Đo frame time P50/P95/P99, main thread, GC Alloc, peak memory và VFX CountActive; đánh dấu warm-up/prewarm rõ.
4. Có ca **burst 40–60 pickups**, ca nhặt đều trong 2 phút và ca Scene load/unload lặp để phát hiện retention.
5. Đo riêng **first-time prewarm** và **sustained gameplay**; không loại loading spike nếu đó là phần UX quan trọng.
6. Dùng Unity Profiler/Memory Profiler và công cụ thiết bị phù hợp; **Development Profiling có overhead**, nên xác nhận KPI trên Release-like Player.
7. Nếu visual fidelity thay đổi (drop FX, giảm particles), ghi rõ: không thể công bố toàn bộ chênh lệch là do ObjectPool.

### Dữ liệu giả định để luyện cách đọc

| Chỉ số | A: Instantiate/Destroy | B: Pool với cùng số effects | Diễn giải |
| --- | ---: | ---: | --- |
| P95 frame interval khi burst | 21,4 ms | 17,8 ms | Giảm 3,6 ms trong kịch bản giả định; cần lặp đo. |
| GC Alloc từ logic tạo hiệu ứng, mỗi event | 1,6 KB | 0,1 KB | Giảm allocation theo event nếu reset không cấp phát thêm. |
| Peak process memory | 248 MB | 261 MB | Pool **giữ thêm 13 MB**; trade-off phải nằm trong budget. |
| VFX bị bỏ do maxConcurrent | 0 | 0 | Hai biến thể có số effects hiển thị tương đương ở case này. |

Các số trên là **mẫu minh họa**, không phải benchmark Unity chính thức. Nếu pool phiên B **drop 10/50 effects**, benchmark GPU/CPU không còn cùng visual workload; cần một phép so riêng cho chính sách giảm VFX và báo đúng nguyên nhân.

## 19. Ma trận QA cho hiệu ứng nhặt vật phẩm được pool

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| P01 | Nhặt một pha lê | Cộng đúng một lần; effect ở đúng vị trí, phát âm/hạt rồi trả. |
| P02 | Nhặt 20 pha lê liên tiếp ở hai vị trí rất xa | Không xuất hiện TrailRenderer kéo dài nối hai vị trí. |
| P03 | Nhặt cùng một item khi Player có nhiều Colliders | Không double reward/double gameplay commit. |
| P04 | Prefab particle có subemitters | Hạt còn sống được xét đúng, không Release trước khi effect hoàn tất. |
| P05 | Cấu hình một ParticleSystem looping (negative test) | Timeout chặn effect giữ active mãi; ghi lỗi cấu hình để sửa. |
| P06 | AudioClip dài hơn particle | Không cắt audio ngoài policy; quản lý đúng thời điểm Return. |
| P07 | AudioSource loop bị bật nhầm | Không giữ active vô hạn; có QA cảnh báo. |
| P08 | Pool Get → Release → Get cùng instance | Scale/color/alpha/clip/pitch/volume trả về mặc định; không giữ state cũ. |
| P09 | Callback/tween cũ đến sau khi instance được dùng lại | Token/lifetime guard bỏ qua, không tắt lượt mới. |
| P10 | Release cùng instance hai lần | `ReturnOnce` không trả trùng; collection check báo nếu có đường bypass. |
| P11 | Pool có `maxInactive=40`, release 50 | Giữ không quá 40 idle objects; surplus bị destroy theo policy. |
| P12 | Burst đạt `maxConcurrent=48` | VFX thứ 49 bị skip/priority policy áp dụng, **tổng số pha lê vẫn đúng**. |
| P13 | Prewarm 24 | Tạo đủ 24 distinct instances rồi Release; không chỉ tạo một. |
| P14 | Tải Scene khác khi 10 VFX còn active | Không lỗi pool đã Destroy, không orphan VFX hoặc stale scene refs. |
| P15 | Pool persistent qua 3 Scene (nếu dùng) | Chỉ một owner, memory được kiểm và không pin content chapter cũ. |
| P16 | Game pause/timeScale=0 rồi resume | VFX return timing theo policy đã định; không treo vô hạn ngoài mục tiêu. |
| P17 | Android/iOS app background giữa effect | Khi resume không còn hiệu ứng/âm thanh stale hoặc double reward. |
| P18 | Color fade/tween dùng material properties | Reset đúng, không tạo material instances bất ngờ mỗi lượt. |
| P19 | Rigidbody/Collider nếu VFX có physics | Không giữ velocity/collision callback từ lượt trước. |
| P20 | Pool prefab từ Addressables | Asset handle chỉ Release sau khi mọi instances bị dọn. |
| P21 | Dùng ParticleSystem Stop Action Callback | Không double Release do cả timer và callback cùng chạy. |
| P22 | 2 phút nhặt đều và 1 burst 60 pha lê | Đo P95/GC/active peak, không tạo spike ngoài budget. |
| P23 | A/B với cùng visual workload | Không đánh giá gain do giảm số hạt như gain của pool. |
| P24 | 10 lần load/unload Scene | CountActive/Inactive, memory và event subscriptions không tăng không giới hạn. |
| P25 | Multiplayer gameplay (nếu có) | Server quyết định reward; client VFX không cấp thưởng. |
| P26 | Release-like Player trên thiết bị mục tiêu | Không có crash/warning lặp, ngân sách frame time/memory được đo thật. |

### Cách ghi bằng chứng

Ghi Unity version, scripting backend, platform, model/OS thiết bị, Prefab variant, Pool config, số lần nhặt, tốc độ/burst, thời gian effect, số lượng pool active/inactive, frame time, GC Alloc, memory, ảnh/video lỗi trail/visual và PASS/FAIL/N/A. Với test 2D hoặc mobile background, chỉ đánh PASS khi đã chạy đúng Player/backend được hỗ trợ; Editor Play Mode không tự chứng minh hành vi OS trên thiết bị.

## 20. Bài tập: chọn pool size và xử lý burst

**Bối cảnh giả định:** trong một màn chơi, người chơi hút pha lê với nhịp trung bình **24 pha lê/giây**, effect sống trung bình **0,8 giây**. Một pha nhặt cuối màn tạo **60 pickup events trong một frame**. Nhóm dự kiến dùng:

```text
initialCapacity = 24
prewarmCount    = 24
maxInactive     = 40
maxConcurrent   = 48
```

Gameplay phải cộng **mỗi pha lê một lần**, kể cả khi VFX bị drop. Người chơi di chuyển từ điểm A tới điểm B cách xa 25 m; prefab có ParticleSystem, TrailRenderer và AudioSource. Giả sử mọi effect đều có cùng thời gian sống **0,8 s** ở phép tính trung bình, và không có effect nào hoạt động trước burst để dễ xét trường hợp cực đại riêng.

### Yêu cầu

1. Tính số instance **đồng thời kỳ vọng** ở nhịp 24/s × 0,8 s. Prewarm 24 đã đủ cho nhịp ổn định trung bình chưa?
2. Với **burst 60 trong một frame** và `maxConcurrent=48`, tối đa bao nhiêu VFX được phát? Bao nhiêu VFX bị bỏ? Có phải bỏ bớt pha lê không?
3. Giả sử sau burst, 48 instances được Release gần như đồng thời và không có hoạt động khác. Với `maxInactive=40`, tối đa bao nhiêu object còn được giữ nhàn rỗi và tối thiểu bao nhiêu object bị hủy vì vượt giới hạn?
4. Phân biệt `initialCapacity=24` với `prewarmCount=24`. Nếu vòng lặp gọi `Get` rồi `Release` ngay **24 lần**, có tạo 24 instance không?
5. Nếu TrailRenderer lần A tạo vệt ở x=0 rồi instance được Get cho lần B ở x=25, phải reset ở những thời điểm nào?
6. Một callback/tween của lần A giữ `token=8` đến sau khi instance đã được Get lại với `token=9`. Có được gọi `Release` không?
7. Có nên gọi `Release` trong `OnDisable` nếu `actionOnRelease` đang dùng `SetActive(false)`? Vì sao?
8. Nếu `AudioSource.clip` của lượt A được đổi thành âm thanh dài còn lượt B cần âm mặc định, state nào cần reset?
9. Thiết kế sáu ca QA: multi-Collider, burst, Scene unload, pause, shader alpha và A/B Player profiling.
10. Nếu pooling giúp giảm GC nhưng tăng memory 13 MB và GPU vẫn overdraw, hướng tối ưu tiếp theo là gì? Không quy mọi cải thiện FPS cho pool nếu số VFX active bị thay.

### Tự đối chiếu

- **Concurrency trung bình:** `24 × 0,8 = 19,2`, cần khoảng **20 instance** trong trạng thái đều và ít biến động; prewarm **24** có headroom nhỏ. Burst thực có thể cao hơn nhiều.
- **Burst:** ngân sách active 48 nên **48 VFX phát, 12 VFX bị bỏ** trong trường hợp không có active trước đó. **Cả 60 pha lê vẫn phải được cộng** bởi gameplay; drop VFX không thay đổi reward.
- **Pool sau burst:** `maxInactive=40` giữ tối đa **40 idle**, trong 48 instances trả về có **8 instance không được giữ** và bị hủy khi pool đầy (giả sử pool không có idle khác trước khi Release). Lưu ý `maxInactive` không ngăn 48 instance đã active.
- **Prewarm đúng:** giữ đồng thời 24 results của `Get` rồi trả tất cả. `Get/Release` ngay từng lượt có thể chỉ tạo **một instance**, dù vòng lặp chạy 24 lần.
- **Trail:** Stop/Clear khi Return hoặc Borrow, **Clear sau khi teleport** để không nối vị trí A→B; reset parent/scale và child state nếu bị mutate.
- **Callback cũ:** token 8 khác token 9 nên **bỏ qua**, tuyệt đối không Release instance đang phát lượt B.
- **Âm thanh:** Stop, phục hồi original clip/volume/pitch/loop/spatialBlend và bắt đầu lượt mới; test pause/clip dài.
- **Memory/overdraw:** đo retained instances, GPU overdraw, particle count, LOD/VFX priority, không chỉ sửa pool capacity.

## 21. Chẩn đoán lỗi phổ biến

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Mỗi lần nhặt ở xa có đường sáng nối hai điểm | `TrailRenderer` chưa Clear trước/ sau teleport | Dùng `Clear()` đúng lifecycle. |
| Có hiệu ứng vô hình từ lần nhặt thứ hai | Alpha/Animator/material state không reset | Snapshot/restore đúng field được runtime thay đổi. |
| Cùng một Prefab phát hai âm mỗi lượt | AudioSource Play On Awake + code Play, hoặc duplicate sources | Tắt Play On Awake, giới hạn audio source/voice. |
| Hiệu ứng chạy mãi không trả | Looping ParticleSystem/AudioSource hoặc coroutine bị stop ngoài ý muốn | Tắt loop, thêm max lifetime, kiểm paused state. |
| Coroutine cũ tắt hiệu ứng mới | Callback lượt cũ không có generation token hoặc không cancel | Hủy tác vụ cũ và kiểm token. |
| Editor báo object released twice | OnDisable gọi Release, actionOnRelease SetActive false gây vòng lặp | Chỉ ReturnOnce và dọn state trong OnRelease. |
| FPS vẫn giảm khi 50 VFX cùng lúc | GPU fill rate/particle simulation chứ không phải instantiate | Giảm số active/particles, culling và kiểm GPU Profiler. |
| RAM tăng qua mỗi Scene load | Pool persistent/dynamic materials/Addressables handles giữ refs | Dọn pool owner, material instances và asset handles. |
| VFX bị hủy khi CrystalPickup bị Destroy | VFX bị reparent vào pickup gameplay | Giữ dưới pool root hoặc owner độc lập. |
| UI pha lê không tăng khi pool đầy | Logic cộng thưởng đang nằm trong VFX callbacks | Tách commit gameplay khỏi presentation. |
| Prewarm 24 nhưng CountAll chỉ 1 | Get rồi Release tuần tự | Giữ 24 borrowed cùng lúc rồi Release. |
| Thấy maxSize=40 nhưng vẫn tạo 60 objects | Nhầm giới hạn inactive với giới hạn active | Thêm maxConcurrent/drop policy rõ. |
| Player build mới gặp lỗi mà Editor không | Backend/asset/lifecycle/device timing khác | Thu Player logs + Profiler, test cùng build/Prefab state. |

## 22. Mở rộng sang UI popup, 2D và multiplayer

### Popup chữ `+1 pha lê`

Nếu thay ParticleSystem bằng TextMeshPro popup, pool vẫn dùng `Get/Release` nhưng reset **text, color/alpha, RectTransform anchoredPosition/scale, tween, CanvasGroup và thời gian hiển thị**. Đừng gửi lại popup cũ khi HUD đã đổi Scene hoặc player identity.

### Game 2D

Phương pháp giống nhau, chỉ thay Collider/Trigger `3D` bằng `Collider2D`/`OnTriggerEnter2D` và vị trí visual ở mặt phẳng 2D. Nếu dùng sprite atlas/VFX Graph/shader, reset các thông số được sửa qua runtime như trong bảng, không tự sao chép code 3D Collider vào 2D.

### Multiplayer

Việc một client nhìn thấy particle ở điểm nhặt **không phải bằng chứng vật phẩm được cộng hợp lệ**. Server phải xác minh event ID/owner/target và xử lý reward idempotently khi cần. Client có thể phát VFX dự đoán nhưng phải reconcile nếu server từ chối. **Không gửi GameObject pooled qua mạng**; đồng bộ event/semantic data, rồi mỗi client lấy hiệu ứng visual từ pool **riêng của mình**.

## 23. Checklist trước khi dùng ObjectPool trong bản phát hành

| Kiểm tra | Tiêu chí |
| --- | --- |
| Có thật sự cần pooling không? | Đã đo tần suất tạo/hủy và nhận diện hotspot hoặc burst. |
| Gameplay và VFX đã tách chưa? | Drop hoặc thiếu pool không làm mất/nhân đôi reward. |
| Prefab có owner rõ chưa? | Instance thuộc pool manager; không bị Destroy theo pickup sớm. |
| Các callback Pool đúng chức năng chưa? | Create cache, Get reset, Release clear, Destroy cleanup. |
| ParticleSystem có loop/playOnAwake đúng không? | Hiệu ứng kết thúc, không phát sớm trước khi gán vị trí. |
| TrailRenderer có Clear sau teleport không? | Không có vệt kéo từ vị trí nhặt cũ. |
| Audio/Animator/material/tween state reset đầy đủ chưa? | Không clip/alpha/trigger/scale từ lượt trước. |
| Coroutine/tween callback trễ có guard không? | Generation token và idempotent ReturnOnce. |
| Có double Release do OnDisable không? | Không callback reentrant khi SetActive(false). |
| Prewarm là N object distinct không? | Borrow đồng thời rồi Release, CountAll khớp mong đợi. |
| Có ngân sách active riêng không? | maxSize không bị nhầm với giới hạn concurrent. |
| Scene unload/persistent pool xử lý đúng chưa? | Không orphan instances, callbacks hay Addressables handles. |
| Có test khi pause/background/restart không? | Tác vụ return và âm thanh theo policy trên Player thật. |
| Đo performance đúng chưa? | P95/GC/CPU/GPU/memory của cùng visual workload, có prewarm/retention. |
| Có ca stress 2D/3D/Multiplayer theo scope không? | Chỉ PASS với các biến thể đã được chạy thực. |

**Ghi nhớ:** `ObjectPool<T>` không phải phép “xóa sạch rồi tái sử dụng” tự động. Cốt lõi của pattern là **quyền sở hữu, reset đầy đủ và trả lại đúng một lần**. Với hiệu ứng nhặt vật phẩm, hãy **cộng thưởng ở hệ gameplay**, dùng pool chỉ để phát Particle/Trail/Audio, clear những gì lượt trước để lại, chặn coroutine cũ bằng generation token và đặt **maxConcurrent** riêng với `maxSize`. Cuối cùng, đo trên Player thực để xác nhận pooling giảm chi phí tạo/hủy mà không làm sai gameplay, cắt âm thanh, kéo vệt sáng hoặc giữ bộ nhớ quá mức.
