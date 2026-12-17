# Tổ chức review và tiêu chí hoàn thành cho thay đổi gameplay lẫn tài nguyên

> **Chương:** Cộng tác và CI  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một lập trình viên sửa đòn đánh của boss: thời gian cảnh báo dài hơn, vùng đánh nhỏ hơn và mỗi mục tiêu chỉ chịu sát thương một lần mỗi lượt. Một technical artist đồng thời sửa **Animation Clip**, **prefab VFX**, **AudioClip** và **material**. Pull Request (PR) đã compile, nhưng sau khi merge, đòn vẫn gây damage khi boss bị choáng, Prefab Variant mất override và trên Android hiệu ứng quá mờ để người chơi nhận biết.

Đây không đơn thuần là lỗi code hay lỗi asset. Người chơi thấy **một hành vi hoàn chỉnh**, trong khi nhóm đã review gameplay và tài nguyên như hai việc độc lập. Review đúng phải kiểm tra **yêu cầu**, **tính đúng của luật**, **tài nguyên gắn vào scene**, **trải nghiệm trên thiết bị đích** và **bằng chứng có thể tái hiện**.

Bài này xây quy trình review thực tế cho GAME_UNITY: phân loại rủi ro, phân công reviewer, viết acceptance criteria và Definition of Done (DoD), kiểm tra C# cùng prefab/scene/audio/VFX, lập bằng chứng PR, tự động hóa cổng CI và chuẩn bị rollback. Ca minh họa là **đòn tấn công tích lực của boss**, nhưng phương pháp áp dụng cho UI, input, camera, physics, gameplay network, animation, Addressables và các nền tảng Unity khác.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **acceptance criteria**, **Definition of Done**, **review checklist** và **CI gate**.
2. Mô tả PR bằng **hành vi trước/sau**, tệp bị ảnh hưởng, rủi ro và bằng chứng.
3. Chọn người review phù hợp: gameplay programmer, designer, technical artist, QA, platform owner.
4. Đánh giá **mã C# cùng scene, prefab, ScriptableObject, importer, .meta và GUID**.
5. Chọn mức kiểm tra theo rủi ro thay vì cùng một checklist cho mọi PR.
6. Review timing, damage, input, lifecycle, data migration, multiplayer authority và performance.
7. Viết test **Edit Mode** cho luật thuần C# và hiểu vì sao cần thêm **Play Mode**.
8. Dùng Editor utility kiểm tra prefab và nêu đúng giới hạn của validator.
9. Thiết lập CI gates cho Git diff, Unity import/compile, tests, metadata và build smoke.
10. Quyết định approve, request changes, hold hoặc exception có căn cứ.
11. Lập kế hoạch re-review, hậu kiểm, rollback cho một PR gồm cả mã và tài nguyên.
12. Áp dụng checklist và bài tập để review một tính năng GAME_UNITY thực tế.

## 2. Bốn lớp tiêu chí khác nhau

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Acceptance criteria (AC)** | Người chơi phải nhận được hành vi gì? | Đòn boss cảnh báo trước 0,60 giây, gây damage tối đa một lần/mục tiêu/lượt. |
| **Definition of Done (DoD)** | Được gọi là hoàn thành khi có bằng chứng gì? | Test, asset refs, kiểm thử target, review và rollback phù hợp đã xong. |
| **Review checklist** | Reviewer cần tìm các lỗi nào? | Late animation event, missing script, prefab override sai, GC spikes. |
| **CI gate** | Phần nào hệ thống có thể tự động chặn? | Compile, NUnit, thiếu .meta/GUID trùng, build smoke. |

**CI xanh không đồng nghĩa feature đã Done.** CI có thể biết script compile và unit test Pass, nhưng không tự xác định vùng cảnh báo bị vật 3D che hoặc tiếng báo không nghe được trong một cảnh thật.

**Approve cũng không thay acceptance criteria.** Nếu yêu cầu chỉ ghi “boss đánh công bằng”, programmer, designer và QA có thể mỗi người hiểu một luật khác. Cần mô tả điều kiện có thể tái hiện.

Các phần DoD có thể điều chỉnh theo **rủi ro và nền tảng**, nhưng không đánh dấu Pass cho hạng mục **chưa chạy**. Nếu một bước hợp lệ được miễn, ghi rõ `Not Run` hoặc `N/A` kèm lý do, owner và tác động.

### 2.1. Một thay đổi Done phải đạt những gì?

- **Hành vi đúng:** người chơi nhận kết quả phù hợp AC và trường hợp biên.
- **Cấu trúc đúng:** mã, dữ liệu, scene và tài nguyên còn tham chiếu hợp lệ.
- **Khả năng kiểm chứng:** có test/video/log/trace với điều kiện tái hiện.
- **Phù hợp nền tảng:** build, input, render, audio và hiệu năng ở target liên quan.
- **Có người chịu trách nhiệm:** reviewer đã xem đúng chuyên môn và biết đường rollback.
- **Có ngoại lệ minh bạch:** không che lỗi còn mở dưới nhãn “đã làm xong”.

Không cần stress test đa nền tảng cho một sửa lỗi chính tả, nhưng PR thay schema save hoặc quyền gây sát thương online phải được review sâu dù chỉ thay vài dòng.

## 3. Xem thay đổi Unity như một chuỗi phụ thuộc

```mermaid
flowchart TD
    A["Yêu cầu đòn đánh boss"] --> B["C# gameplay / state"]
    A --> C["Animation Clip + Events"]
    A --> D["Enemy_Boss.prefab / Variant"]
    A --> E["Telegraph VFX / material"]
    A --> F["AudioClip + AudioMixer"]
    B --> G["Physics hitbox / layers"]
    C --> D
    E --> D
    F --> D
    G --> H["BossArena.unity"]
    D --> H
    H --> I["Play Mode / thiết bị đích"]
    I --> J["PR evidence / review decision"]
```

Một lớp C# chạy được không bảo đảm prefab đã gắn reference mới. Một VFX đẹp trong Preview không bảo đảm cảnh báo đọc được trong camera gameplay. Một scene parse được sau merge cũng không bảo đảm animation event vẫn gọi đúng controller.

### 3.1. Những tệp reviewer cần tìm

| Nhóm | Rủi ro cần xem |
| --- | --- |
| `.cs` / assemblies | Luật gameplay, API, event subscription, ownership, lỗi compiler. |
| `.unity` | Instance, hierarchy, light/UI, prefab overrides, ref mất. |
| `.prefab` / variants | Missing Mono Script, nested references, component setup, Apply All ngoài ý muốn. |
| `.asset` / ScriptableObject | Data balance, reference, migration, default values. |
| `.meta` | Asset identity/GUID, importer settings, file mới thiếu metadata. |
| `.anim` / Animator | Transitions, event time, speed, interruption, root motion. |
| `.mat` / shader / textures | Material/shader compatibility, overdraw, platform compression. |
| `.wav` / AudioMixer | Routing, voice count, load type, volume, spatial blend. |
| Addressables/Resources | Labels, groups, handle ownership, build content, unloading. |
| UI/Input/Localization | Điều khiển, glyph, safe area, color/audio-only cues, focus. |

**Reviewer phải nhìn cả đường từ dữ liệu tới hành vi.** Không bắt buộc một người review mọi tệp; thay vào đó, phân công trách nhiệm và tổng hợp kết quả ở một PR.

### 3.2. Phạm vi không nên mở rộng vô ý

Một PR thay đòn đánh boss không nên tiện thể nâng Unity Editor version, thay render pipeline, đổi input system và reserialize toàn bộ scene. Những thay đổi đó làm reviewer khó phân biệt nguyên nhân regression và rollback khó hơn.

Có thể chia feature thành nhiều PR nếu **mỗi PR vẫn giữ nhánh tích hợp build được**. Tránh commit mã cần một prefab chưa được merge, rồi coi build đỏ là “tạm thời được phép”.

## 4. Phân loại rủi ro và phân công reviewer

| Mức | Ví dụ | Mức xác minh hợp lý |
| --- | --- | --- |
| **Thấp** | Sửa typo, icon trang trí không ảnh hưởng gameplay. | Diff review, screenshot/locale, kiểm tra asset refs, CI nhanh. |
| **Vừa** | Thay balance, animator transition, UI flow, VFX cảnh báo. | Gameplay/design hoặc art review; Play Mode scene; target đại diện. |
| **Cao** | Đổi damage/hitbox, save schema, network authority, input core, prefab base nhiều scene. | Cross-functional review, tests tự động + exploratory, player build, plan rollback/migration. |
| **Khẩn cấp** | Hotfix crash hoặc blocker đang phát hành. | Scope nhỏ, owner xác nhận rủi ro, smoke test ưu tiên và post-fix follow-up. |

Một diff một dòng vẫn có thể là **rủi ro cao** nếu thay damage multiplier hoặc quyền ghi một NetworkVariable.

### 4.1. Dấu hiệu cần nâng mức review

- Serialized fields hoặc save format đổi có thể làm mất dữ liệu cũ.
- RPC, server authority, inventory/reward hoặc matchmaking thay semantics.
- Thay physics layers, collision matrix, timer và animation event.
- Đổi prefab base dùng bởi nhiều variants/scene.
- Thêm GPU-heavy shader, particle, texture hoặc AudioClip lớn.
- Xử lý Addressables, async callback, pool reuse và resource cleanup.
- Thay input binding, accessibility warning, localization hoặc platform UI.
- Thay Unity/package version, scripting backend, IL2CPP stripping hoặc build settings.
- Đổi hành vi khi pause/background/scene transition.
- Cần migration/rollback ảnh hưởng dữ liệu người chơi.

### 4.2. Rõ vai trò reviewer

- **Gameplay programmer:** state, timing, damage, networking, C# lifecycle và tests.
- **Game designer:** luật, độ công bằng, input feel, cảnh báo/hitbox.
- **Animator/technical artist:** prefab, clips, shader, VFX, variants, importer.
- **QA:** kịch bản tái hiện, edge cases, device matrix, dấu hiệu regression.
- **Audio/UI/accessibility:** thông tin khi mute, caption, volume, focus và màu sắc.
- **Platform/CI owner:** runtime/SDK, build smoke, profiling, size, compatibility.
- **Data owner:** save migration, SerializedObject/ScriptableObject schema.

Team nhỏ có thể kiêm nhiều vai. Nhưng hai approvals từ hai người chưa mở scene không đồng nghĩa đã có **review tài nguyên và trải nghiệm thực tế**.

## 5. Xây acceptance criteria cho ca boss

Giả sử yêu cầu của bài thực hành:

1. Boss bắt đầu **telegraph trước 0,60 giây** khi hitbox có thể gây damage.
2. Active damage window kéo dài **0,20 giây**.
3. Target trong tầm **2,5 Unity units**, đúng layer và điều kiện nhìn thấy, có thể bị đánh.
4. Mỗi target nhận **tối đa một damage cho mỗi lượt đánh**, kể cả khi `OnTriggerStay` gọi nhiều lần.
5. Nếu boss bị stun trước active window, **không gây damage** và warning được dọn.
6. Người chơi mute vẫn nhận ra cảnh báo nhờ **vùng/hình dạng/biểu tượng**.
7. Prefab/variant và scene không mất reference, VFX tương thích target build.
8. Không gây regression frame/memory vượt ngưỡng mà team đã định nghĩa.

Những thời gian/khoảng cách trên là **giả định phục vụ ví dụ**, không phải chuẩn ngành. Nếu game cần damage-over-time nhiều tick, phải đổi AC trước khi đổi test.

### 5.1. Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| Boss đủ điều kiện đánh | Bắt đầu tích lực | Warning xuất hiện trước hitbox ít nhất 0,60 s. |
| Collider chạm cùng target nhiều lần | Active window đang mở | Target chỉ chịu một lần damage trong lượt. |
| Target ở ngoài 2,5 units | Kiểm tra hit | Không damage. |
| Boss bị stun ở giây 0,55 | Animation bị ngắt | Không mở hitbox sau đó. |
| Device mute audio | Boss tấn công | Visual warning vẫn đủ rõ. |
| Scene/Prefab load lại | Player tiếp tục chơi | Không có hitbox “kẹt”, không replay SFX cũ. |

**Review AC trước implementation.** Nếu designer đổi luật thành warning 0,75 giây, ghi lại bản tiêu chí mới, điều chỉnh tests và video chứ không âm thầm đổi một con số.

## 6. Chuẩn hóa PR để reviewer không phải đoán

### 6.1. Mẫu mô tả PR

```markdown
## Mục tiêu
Boss Quét ngang cảnh báo quá muộn và có thể gây damage lặp.

## Hành vi trước → sau
Trước: VFX sát thời điểm hit; trigger gây damage nhiều lần.
Sau: wind-up 0,60 s; active 0,20 s; một hit mỗi target/lượt.

## Phạm vi
Runtime: AttackHitRules.cs, BossAttackController.cs
Assets: Enemy_Boss.prefab, BossWarning.prefab,
        BossSwipe.anim, BossSwipe.wav, material/texture
Scene: BossArena.unity
Test: AttackHitRulesTests.cs và Play Mode scenarios

## Rủi ro
Damage và animation events, prefab variants, Android GPU.
Không đổi save schema/network (đã xác minh qua diff).

## Acceptance criteria
AC1…AC8… (dẫn tới spec/issue có version)

## Bằng chứng
Edit Mode: [kết quả thật và test report]
Play Mode: [scene/steps/log/video]
Target build: [model, OS, build, frame profile]
Review asset: [Prefab Mode refs/overrides + .meta]

## Chưa kiểm tra/ngoại lệ
[hạng mục, lý do, rủi ro, owner, kế hoạch xử lý]

## Rollback
Revert đúng code + prefab + clip + import settings + scene.
```

Dòng trong ngoặc vuông là **chỗ điền bằng chứng**, không phải kết quả đã được thực thi. PR chưa đủ thông tin nếu reviewer không biết mở scene nào, bấm gì, và thiết bị nào đại diện.

### 6.2. Bằng chứng tốt cần tái hiện được

- Test report có Unity version, commit/build ID, pass/fail/skip.
- Video before/after có scene, camera view và điều kiện gameplay.
- Screenshot Prefab Mode/Inspector khi thay references hoặc overrides.
- Unity Profiler capture cùng build type, thiết bị, quality, duration.
- Log/trace cho timing event, state transitions và lỗi.
- Metadata asset thay đổi về kích thước, importer, shader, Addressables nếu liên quan.
- Danh sách ngoại lệ **Not Run/N/A** thay vì khai Pass không có bằng chứng.

Một video đẹp không chứng minh server authority, save migration, hoặc memory không tăng sau 20 lượt vào/ra scene.

## 7. Review mã: luật gameplay trước style

### 7.1. Trình tự kiểm tra

1. Xác nhận luồng **input/event → state → gameplay result**.
2. Kiểm tra transitions: telegraph → active → recovery, cancel và replay.
3. Kiểm tra hit registration: một hit/target/swing, layer/team/range/LOS.
4. Kiểm tra nguồn thời gian: `Update`/`FixedUpdate`, `Time.deltaTime`, time scale, animator speed.
5. Kiểm tra một VFX/audio event có làm thay đổi gameplay state không.
6. Kiểm tra cleanup: `OnDisable`, `OnDestroy`, object pool, callbacks đến muộn.
7. Kiểm tra network/server authority khi game nhiều người.
8. Kiểm tra tests và trường hợp biên; cuối cùng mới style/naming.

Một C# file rất sạch vẫn sai khi `OnTriggerStay` liên tục trừ máu hoặc animation event bật hitbox sau khi state đã hủy. **Correctness ưu tiên trước code style.**

### 7.2. Bảng câu hỏi cụ thể

| Lớp | Câu hỏi reviewer |
| --- | --- |
| **Timing** | 0,60 s được đo từ sự kiện nào? FPS/slow motion có làm lệch không? |
| **Physics** | Trigger và FixedUpdate có thể gửi nhiều callback trong cùng swing không? |
| **Input** | Một lần nhấn có tạo một action? Controller/touch remapping có bị ảnh hưởng? |
| **State** | Stun, death, scene change có cancel và cleanup hoàn toàn không? |
| **Data** | Serialized field đổi tên/type có mất giá trị các prefab cũ không? |
| **Async** | Callback đến muộn có tạo VFX/hitbox khi object đã despawn không? |
| **Multiplayer** | Client có được ghi damage không, hay server mới có thẩm quyền? |
| **Resources** | Spawn/despawn clip/particles, allocations, Event subscription có sạch không? |
| **Profiler** | Điểm nóng mới nằm ở CPU/GC/GPU hay chỉ trong Editor? |

### 7.3. C# thuần để review/test luật trúng đòn

File minh họa `Assets/Scripts/Combat/AttackHitRules.cs`. Đây là **hàm quyết định eligibility**, không thay controller hay hệ animation.

```csharp
namespace Game.Combat
{
    public enum HitDecision
    {
        Accepted,
        AttackerUnavailable,
        TargetUnavailable,
        FriendlyTarget,
        AlreadyHit,
        Obstructed,
        InvalidDistance,
        OutOfRange
    }

    public static class AttackHitRules
    {
        public static HitDecision Evaluate(
            bool attackerReady,
            bool targetVulnerable,
            bool sameTeam,
            bool hitEarlierThisSwing,
            bool clearLineOfSight,
            float squaredDistance,
            float maxRange)
        {
            if (!attackerReady)
                return HitDecision.AttackerUnavailable;

            if (!targetVulnerable)
                return HitDecision.TargetUnavailable;

            if (sameTeam)
                return HitDecision.FriendlyTarget;

            if (hitEarlierThisSwing)
                return HitDecision.AlreadyHit;

            if (!clearLineOfSight)
                return HitDecision.Obstructed;

            if (float.IsNaN(squaredDistance) ||
                float.IsInfinity(squaredDistance) ||
                squaredDistance < 0f ||
                float.IsNaN(maxRange) ||
                float.IsInfinity(maxRange) ||
                maxRange <= 0f)
            {
                return HitDecision.InvalidDistance;
            }

            return squaredDistance <= maxRange * maxRange
                ? HitDecision.Accepted
                : HitDecision.OutOfRange;
        }
    }
}
```

Hàm nhận **squared distance** để so với bình phương range; không tự gọi `Vector3.Distance`. Nếu dữ liệu đến từ client, hệ authoritative phải xác nhận vị trí/LOS độc lập. Cần tính `hitEarlierThisSwing` **theo từng target**, không dùng một bool chung khiến chỉ target đầu tiên có thể bị đánh.

**Giới hạn:** code trên chưa tự bật/tắt hitbox ở active window, chưa đánh dấu target sau lần `Accepted`, chưa xử lý physics callback, VFX hoặc mạng. Những việc đó cần controller/integration tests riêng. Ví dụ này giúp review một phần luật chính bằng NUnit mà không cần scene.

## 8. Unit test và integration test phải bổ sung nhau

### 8.1. NUnit Edit Mode cho luật

File `AttackHitRulesTests.cs` thuộc **Edit Mode test assembly** có reference tới assembly runtime chứa `AttackHitRules`:

```csharp
using Game.Combat;
using NUnit.Framework;

public sealed class AttackHitRulesTests
{
    private static HitDecision Check(
        float sqrDistance,
        bool hitEarlier = false)
    {
        return AttackHitRules.Evaluate(
            attackerReady: true,
            targetVulnerable: true,
            sameTeam: false,
            hitEarlierThisSwing: hitEarlier,
            clearLineOfSight: true,
            squaredDistance: sqrDistance,
            maxRange: 2.5f);
    }

    [Test]
    public void AtMaxRange_IsAccepted()
    {
        Assert.AreEqual(HitDecision.Accepted, Check(6.25f));
    }

    [Test]
    public void JustBeyondRange_IsRejected()
    {
        Assert.AreEqual(HitDecision.OutOfRange, Check(6.26f));
    }

    [Test]
    public void SecondHitSameTarget_IsRejected()
    {
        Assert.AreEqual(
            HitDecision.AlreadyHit,
            Check(1f, hitEarlier: true));
    }

    [Test]
    public void InvalidDistance_IsRejected()
    {
        Assert.AreEqual(
            HitDecision.InvalidDistance,
            Check(float.NaN));
    }

    [Test]
    public void Ally_IsRejected()
    {
        Assert.AreEqual(
            HitDecision.FriendlyTarget,
            AttackHitRules.Evaluate(
                true, true, true, false, true, 1f, 2.5f));
    }

    [Test]
    public void CancelledAttacker_IsRejected()
    {
        Assert.AreEqual(
            HitDecision.AttackerUnavailable,
            AttackHitRules.Evaluate(
                false, true, false, false, true, 1f, 2.5f));
    }
}
```

Các tests kiểm tra phạm vi, nhập liệu bất thường và chống hit lặp **khi caller truyền đúng trạng thái**. Chúng không xác nhận event animation hay collider thực sự gửi đúng trạng thái đó.

### 8.2. Bảng test bổ sung

| Loại test | Ca | Kết quả mong đợi |
| --- | --- | --- |
| Edit Mode | Boundary 2,5 units | Bằng giới hạn được chấp nhận, vượt giới hạn bị từ chối. |
| Edit Mode | Same target đã trúng | Không nhận hit thứ hai trong swing. |
| Play Mode | Wind-up 0,60 s | Hitbox không gây damage trước khi hết thời gian cảnh báo. |
| Play Mode | Stun ở khoảng 0,55 s | Animation/coroutine cũ không mở hitbox. |
| Play Mode | Pool reuse boss | State/hit targets/particle subscriptions reset. |
| Scene test | Hai targets cùng ở trong vùng | Mỗi target hợp lệ trúng một lần, không phải chỉ target đầu. |
| Asset review | Prefab và variants | Không missing script/clip, đúng animation event và references. |
| Device test | Mute audio | Người chơi vẫn nhận ra cảnh báo trước hit. |
| Device test | Android chất lượng thấp | Shader/texture hợp lệ, GPU budget không vượt ngưỡng. |
| Regression | Pause/scene switch đúng lúc đánh | Không còn collider active hoặc callback gây damage muộn. |

**Không đánh dấu AC “boss cảnh báo đúng” là Pass chỉ vì Edit Mode xanh.** Đó là một phần DoD; behavior hoàn chỉnh cần Play Mode và thiết bị đại diện.

## 9. Review tài nguyên: Prefab Mode chưa phải toàn bộ sự thật

### 9.1. Checklist cho Enemy_Boss.prefab

1. Không có Component `Missing (Mono Script)` ở root/child.
2. Animation Clip gắn đúng Animator Controller và có event/transition ở mốc thiết kế.
3. Hitbox/Collider kích thước đúng, layer và trigger đúng luật.
4. `AudioSource` có `AudioClip` và routing `AudioMixer` đúng; tránh `Play On Awake` ngoài ý định.
5. VFX prefab có ParticleSystem/Shader/Material đúng, không che toàn màn hình.
6. Prefab Variant đang kế thừa hay override trường nào? `Apply All` có thay mọi variant không?
7. Scene instance trong `BossArena.unity` có thêm override nào khác khiến behavior sai không?
8. Asset thêm/move có file `.meta` đúng, GUID không bị tạo lại/trùng.
9. Texture/mesh/audio importer phù hợp target platform, không tăng memory ngoài kiểm soát.
10. Với Addressables, kiểm tra label/group, build content và release lifecycle.

**0 missing scripts không đồng nghĩa 0 broken references.** Prefab có thể vẫn mở được nhưng material không tương thích URP, prefab variant mất override hoặc animation event gọi phương thức không còn tồn tại.

### 9.2. Editor-only kiểm tra missing scripts trong prefab

Đặt file minh họa `Assets/Editor/BossPrefabReviewCheck.cs`; chỉ chạy từ Unity Editor:

```csharp
#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEngine;

public static class BossPrefabReviewCheck
{
    private const string PrefabPath =
        "Assets/Gameplay/Enemies/Enemy_Boss.prefab";

    [MenuItem("Tools/GAME_UNITY/Review Boss Prefab")]
    public static void Run()
    {
        GameObject prefab =
            AssetDatabase.LoadAssetAtPath<GameObject>(
                PrefabPath);

        if (prefab == null)
        {
            Debug.LogError(
                "Không tìm thấy prefab: " + PrefabPath);
            return;
        }

        string root = Path.GetFullPath(
            Path.Combine(Application.dataPath, ".."));

        string absolute = Path.Combine(
            root, PrefabPath.Replace(
                '/', Path.DirectorySeparatorChar));

        if (!File.Exists(absolute + ".meta"))
        {
            Debug.LogError(
                "Thiếu metadata: " + PrefabPath);
        }

        int missing = 0;

        foreach (Transform node in
            prefab.GetComponentsInChildren<Transform>(true))
        {
            missing += GameObjectUtility
                .GetMonoBehavioursWithMissingScriptCount(
                    node.gameObject);
        }

        if (missing > 0)
            Debug.LogError("Missing scripts: " + missing);
        else
            Debug.Log("Không thấy missing Mono Scripts.");
    }
}
#endif
```

Cần đổi `PrefabPath` thành đường dẫn asset **thực có** trong project. Kết quả PASS chỉ nói script component không bị mất theo phép kiểm tra này; không bảo đảm texture/audio/VFX/Animator behavior hợp lệ. Script cũng không biết `.meta` đã được Git **track** hay chưa; cần thêm kiểm tra Git index/CI.

### 9.3. Các khác biệt platform không nhìn thấy từ Inspector

- Texture import/compression làm thay memory và chất lượng trên Android/iOS.
- Shader Graph/URP Renderer feature có thể hoạt động ở PC nhưng fail trên mobile graphics API.
- Audio decompress-on-load/preload có thể tăng peak memory lúc vào scene.
- Particle overdraw lớn làm GPU frame time tăng dù C# marker gần như không đổi.
- Mesh rig/animation import có thể làm clip/event lệch thời điểm.
- Font bản địa hóa thiếu glyph hoặc UI chật khi người chơi tăng text scale.

Cần xem **player build và profiler trên thiết bị mục tiêu** khi rủi ro tương ứng tồn tại.

## 10. CI gates cho PR: nhanh và theo rủi ro

```mermaid
flowchart LR
    A["PR tạo/cập nhật"] --> B["Static diff + meta checks"]
    B --> C["Unity clean import / compile"]
    C --> D["Edit Mode tests"]
    D --> E{"PASS?"}
    E -- "Không" --> F["Chặn merge, sửa và chạy lại"]
    E -- "Có" --> G["Risk-based integration"]
    G --> H["Prefab/scene validation + Play Mode"]
    H --> I["Target build smoke / QA"]
    I --> J["Cross-role review / approve"]
```

### 10.1. Kiểm tra Git

Ví dụ trên runner có Git:

```bash
git status --short
git diff --check
git diff --name-status BASE...HEAD
git ls-files "Assets/**/*.meta"
git ls-files "Packages/manifest.json" "Packages/packages-lock.json"
```

`BASE`/`HEAD` là commit refs minh họa. `git ls-files` **chỉ liệt kê**, không tự fail khi metadata thiếu. CI thật cần so asset paths với `.meta` đã được track, phát hiện GUID sai/trùng, không để test “xanh” nếu chỉ in danh sách.

Nếu repo dùng Git LFS, CI phải tải **nội dung thực** chứ không chỉ pointer. Với private packages, secret cần nằm trong secret store của CI, không commit token vào Unity project.

### 10.2. Unity Test Framework batchmode

Lệnh minh họa trên runner đã cài Editor đúng version/license:

```bash
Unity -batchmode -nographics -projectPath "<unity-project>" \
  -runTests -testPlatform EditMode \
  -testResults "<artifacts>/editmode-results.xml" \
  -logFile "<artifacts>/unity-editmode.log"
```

Trên Windows PowerShell 5.1, cú pháp xuống dòng khác Bash; executable và options cần điều chỉnh theo Unity version. Pipeline phải kiểm tra **exit code, result XML, log compile/import** và lưu artifacts. Không khẳng định Play Mode graphics/audio/VR test chạy đúng chỉ vì Edit Mode headless Pass.

### 10.3. Gate tự động nên và không nên làm

**Nên:** kiểm tra diff conflict markers trong file text; metadata pair; package lock; Unity import; C# compile; NUnit; missing scripts; build smoke cho target có runner.

**Không nên:** tự regenerate GUID để sửa mất metadata; tự chọn một phía của Unity YAML conflict; đánh dấu bỏ qua test red; lưu credential trong artifacts; ép mọi PR art chạy full mobile benchmark trên máy CI không đại diện.

Một gate tốt có **tiêu chí và báo lỗi tái hiện được**. Một gate nhiễu dễ khiến cả team coi lỗi đỏ là chuyện thường.

## 11. Review hiệu năng và thiết bị đích

| Chỉ số | Cần xem | Giới hạn diễn giải |
| --- | --- | --- |
| CPU Main/Render/Jobs | Work khi boss bắt đầu đánh và khi callback hit. | CPU giảm không bảo đảm FPS tăng nếu GPU-bound. |
| `GC.Alloc` / memory | Allocations lúc spawn VFX/audio, pool reuse, scene transitions. | Unity counters không phải toàn bộ OS RAM. |
| GPU time/overdraw | Warning transparency, shader, post effects. | Không suy GPU time chỉ từ draw calls. |
| Audio | Số voices, load type, mixer routing, latency. | Mute phải giữ visual warning. |
| Frame p50/p95/p99 | Spikes đúng lúc animation active. | Không chỉ dùng FPS trung bình Editor. |
| Gameplay timing | Event warn→hit 0,60 s và active 0,20 s. | Đo mốc logic, không suy chính xác từ video 30 FPS. |

### 11.1. A/B test có kiểm soát

- Cùng scene/seed, số boss/targets, camera path và input sequence.
- Cùng device/OS/graphics API, quality, render scale, frame cap.
- Cùng build type và overhead profiler phù hợp.
- Nhiều lượt, cùng warm-up/measurement window, so p95 và spikes.
- Nếu mobile chơi lâu, kiểm tra thermal throttling và memory pressure.
- Báo cả regression được chấp nhận và lý do: ví dụ VFX rõ hơn tăng GPU 0,3 ms nhưng vẫn trong frame budget.

Không dùng một số liệu ví dụ như **ngưỡng bắt buộc cho mọi game**. Chọn frame target theo sản phẩm (30/60/90 FPS, v.v.) và ghi rõ thiết bị tối thiểu.

### 11.2. Đo UX bên cạnh CPU/GPU

Một đòn đánh được tối ưu VFX tới mức chỉ còn ánh sáng màu rất nhẹ có thể làm người chơi khó né. Hãy kiểm tra:

- Người chơi nhận ra **hướng, vùng và thời điểm nguy hiểm** chưa?
- Có hiểu khi tắt tiếng và khi khó phân biệt màu không?
- Có bị warning che HUD, trùng caption hoặc gây nhấp nháy không?
- Controller/touch có cùng cơ hội né không?
- Vùng damage có khớp hình ảnh và camera collision không?

**Tiết kiệm tài nguyên mà phá thông tin gameplay là regression**, không phải kết quả hoàn thành.

## 12. Review bất đồng: từ ý kiến sang test

Một tình huống thường gặp: coder nói unit test Pass; animator nói animation mượt; designer nói đòn đánh vẫn khó né; QA thấy lỗi sau pause.

Thay vì biểu quyết bằng số người:

1. Chỉ ra **AC đang bị tranh luận**.
2. Viết cách tái hiện: scene, vị trí, nút, thời điểm, device.
3. Chọn người có thẩm quyền quyết định **luật gameplay**.
4. Thu thêm log/trace hoặc Play Mode test đúng vấn đề.
5. Nếu cần đổi AC, phiên bản hóa yêu cầu và cập nhật tests.
6. Author sửa, reviewer kiểm tra lại **bản mới nhất** của PR.

Ví dụ comment chất lượng:

> Khi stun boss ở khoảng 0,55 s, animation event vẫn bật hitbox sau đó. Mong đợi theo AC4: không gây damage. Có thể thêm cancellation guard và Play Mode regression test, rồi đính kèm kết quả?

Comment này có **tình huống, kỳ vọng, nguyên nhân nghi vấn và hành động**, thay vì “code này nhìn không ổn”.

## 13. Quyết định approve, request changes và ngoại lệ

| Quyết định | Điều kiện | Tiếp theo |
| --- | --- | --- |
| **Approve** | AC đạt, bằng chứng đủ, không còn blocker. | Merge theo branch policy. |
| **Request changes** | Lỗi tái hiện được hoặc thiếu test/asset refs bắt buộc. | Sửa và re-review. |
| **Hold / Block** | Crash, corrupt prefab, CI fail, data migration chưa chứng minh an toàn. | Không merge khi chưa giải rủi ro. |
| **Documented exception** | Hạng mục không trọng yếu được phép hoãn; có owner, thời hạn, impact và policy cho phép. | Tạo issue follow-up và giới hạn release nếu cần. |

“Android crash nhưng máy QA hết pin nên cứ merge release” **không phải ngoại lệ lành mạnh**. “Chưa test XR vì sản phẩm không hỗ trợ XR” có thể là **N/A hợp lệ**.

### 13.1. Rerun theo bản code cuối

Khi sửa một comment về văn bản, không nhất thiết chạy stress test 20 phút. Nhưng khi thay **Animator transition** hoặc **hitbox collider**, kết quả test trước đó không còn đại diện. Rerun các ca liên quan và cập nhật evidence.

Cần nêu rõ **ai xác nhận** và **mốc revision** của kết quả. Approval của bản commit cũ không bảo đảm bản mới đúng nếu thay đổi làm lệch hành vi.

## 14. Hậu kiểm và rollback sau merge

Merge PR không chấm dứt trách nhiệm:

1. Build/test trên **merge commit thực** và fresh checkout, không chỉ feature branch cũ.
2. Theo dõi crash, QA reports, frame regression và lỗi assets trên target.
3. Khi có regression, cân nhắc revert phạm vi **mã + prefab + clip + material + .meta + scene** nhất quán.
4. Với save migration hoặc Addressables catalog đã phát hành, rollback cần kế hoạch tương thích dữ liệu/bundle.
5. Thêm regression test khi đã tìm nguyên nhân để lỗi không lặp.
6. Ghi owner và điều kiện đóng issue hậu kiểm.

`git revert` một commit gameplay mà không revert prefab mới có thể để lại serialized fields/callbacks không còn khớp. Đồng thời, revert asset mới **không tự** khôi phục một save file đã migrate sang schema khác.

**Feature flag** có thể tắt cơ chế gameplay rủi ro mà không cần build ngay, nhưng không chữa được missing prefab/shader crash, và cần test cả On/Off. Không tích tụ flag vô hạn không có owner.

## 15. Các lỗi review thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| “CI xanh là Done.” | Bỏ qua timing, VFX và asset semantics. | AC + DoD + player/scene review. |
| Chỉ nhìn C# diff. | Missing references, importer/variant regression. | Review code + prefab/scene/data. |
| Chỉ nhìn video VFX. | Double damage, late callback, server authority. | Unit + Play Mode tests và state review. |
| PR chỉ ghi “Fix boss”. | Không rõ behavior và cách tái hiện. | Before/after, AC, risks, evidence. |
| Sửa Unity version và feature cùng PR. | Noise khó review/rollback. | Tách PR migration có tests. |
| Đòi full benchmark mọi typo. | Quy trình chậm và dễ bị bỏ qua. | Risk-based gates. |
| Đánh dấu Pass khi chưa test. | Bằng chứng sai. | Ghi Not Run/N/A có owner/lý do. |
| Shader đẹp trong Editor. | Mobile GPU/graphics API fail. | Target player build/profile. |
| Prefab có .meta nhưng GUID mới. | Scene cũ vẫn broken. | Kiểm tra identity/history/reference. |
| Merge Unity YAML không conflict. | Scene semantics vẫn lỗi. | Mở Editor và Play Mode. |
| NUnit thuần C# Pass. | Animation events/collider chưa được test. | Integration/Play Mode. |
| Audio là cảnh báo duy nhất. | Người chơi mute không thể né. | Visual/shape/zone warning. |
| Input chỉ test chuột. | Gamepad/touch bị hỏng. | Device/control-scheme matrix. |
| So p95 ở máy khác. | Sai kết luận performance. | A/B cùng target/workload. |
| Bỏ qua pooling cleanup. | Hitbox/event lặp ở lần spawn sau. | Reset state/subscriptions. |
| Không có rollback cho save schema. | Khó phục hồi dữ liệu. | Migration/backup/rollback plan. |
| Đóng comment mà không test lại. | Bản mới vẫn regression. | Rerun theo changed scope. |

## 16. Bài tập tự luyện

### Bài 1 — Phân biệt AC và DoD

Nhóm viết “Boss đánh công bằng, animation đẹp, CI xanh”. Hãy đề xuất **3 AC kiểm tra được** và **5 DoD**, phân biệt hành vi với bằng chứng.

### Bài 2 — Review thay đổi chỉ có asset

PR chỉ thay `BossWarning.prefab`, `BossSwipe.anim` và texture 4K; không có C# diff. Author ghi “Chỉ sửa art nên không cần test gameplay”. Có thể approve không? Hãy nêu ít nhất năm phép kiểm tra.

### Bài 3 — Unit test xanh, integration hỏng

Edit Mode `AttackHitRulesTests` Pass, nhưng stun boss ở 0,55 s thì animation event vẫn kích hoạt collider tại 0,60 s. Đây là lỗi gì? Cần thêm test và reviewer nào?

### Bài 4 — Metadata thiếu trong PR

`Warning.png` có trên máy tác giả; CI fresh clone thấy material mất texture vì `Warning.png.meta` chưa commit. Nêu quy trình khôi phục asset identity đúng, không copy GUID từ texture khác.

### Bài 5 — Ngoại lệ với save format

PR sửa save schema và prefab inventory. Chỉ có unit test, chưa thử load save từ phiên bản cũ. Author muốn merge trước rồi hotfix nếu có lỗi. Phân loại rủi ro và quyết định review.

### Bài 6 — Thiết kế test matrix

Với đòn boss: wind-up **0,60 s**, active **0,20 s**, một hit/target/swing, có VFX + audio, hỗ trợ PC/Android. Lập ít nhất sáu dòng test gồm unit, Play Mode, asset, platform và UX.

### Gợi ý tự đối chiếu

**Bài 1:** AC: warning ≥0,60 s, hit tối đa một lần/mục tiêu/lượt, cancel stun và mute vẫn có visual. DoD: unit tests, Play Mode timing, prefab/variant refs, target build/profile, review/evidence/rollback đủ. CI xanh chỉ là **một phần DoD**.

**Bài 2:** Chưa thể approve chỉ dựa vào “không sửa code”. Kiểm tra event timing với hitbox, prefab variants, .meta/GUID, shader/texture compression/size, overdraw/GPU trên Android, audio/mute, cảnh báo có đọc được và scene Play Mode. Cần technical artist + gameplay/design/QA theo rủi ro.

**Bài 3:** Lỗi **kết nối state cancellation với Animator event**, không do luật thuần ở test. Thêm guard cho callback đã hủy và Play Mode regression stun trước active; gameplay coder, animator và QA review.

**Bài 4:** Tìm bản meta đúng trong branch/history hoặc staging của author, commit cặp asset + metadata, kiểm tra references qua Editor và fresh clone. Nếu đã có GUID khác được sử dụng, migration cần có kế hoạch; không copy `.meta` của một asset khác.

**Bài 5:** **Rủi ro cao — request changes/block merge** cho tới khi có test migration từ save cũ, owner chịu trách nhiệm và rollback/data compatibility. “Cứ hotfix sau” không bảo vệ dữ liệu người chơi.

**Bài 6:** Có thể lập: range boundary unit; double-hit unit; warn→hit timing Play Mode; stun/cancel Play Mode; prefab/Animator/.meta audit; mute UX; Android shader/GPU test; PC controller/input smoke; pool-reuse regression. Mỗi dòng cần expected result và evidence.

## 17. Checklist nghiệm thu PR gameplay + tài nguyên

### Trước khi review

- [ ] Issue/spec có **before/after** và Acceptance Criteria được định nghĩa rõ.
- [ ] Scope gồm code, prefab/scene/ScriptableObject/importers, không giấu thay đổi phụ.
- [ ] PR đủ nhỏ để review nhưng vẫn là đơn vị tích hợp có thể build.
- [ ] Mức rủi ro và reviewer cross-functional được xác định.
- [ ] Unity version, target/platform và assumptions được ghi.

### Gameplay/data

- [ ] Luật trong happy path, boundary và invalid input được kiểm tra.
- [ ] Stun/cancel/pause/scene switch/pool reuse không để late callback/hitbox kẹt.
- [ ] Không double-hit/double-click và không để FX quyết định authority.
- [ ] Save/network/schema backward compatibility được xét nếu liên quan.
- [ ] Edit Mode tests kiểm tra luật; Play Mode/integration kiểm tra cảnh thực.
- [ ] Input/controller/touch và interaction scope được test theo product.

### Prefab, scene, art/audio

- [ ] Metadata/GUID của asset mới, move/rename được track đúng.
- [ ] Không Missing Scripts hoặc references prefab/variant/scene bị đứt.
- [ ] Animation events, Collider, VFX, AudioMixer có giá trị đúng.
- [ ] Import settings và shader hoạt động ở platform liên quan.
- [ ] Visual telegraph dễ hiểu kể cả mute/khác biệt màu/quality thấp.
- [ ] Asset/scene diff không chứa reserialization noise ngoài ý định.

### Test, merge, hậu kiểm

- [ ] Static checks, Unity import/compile, tests và build smoke tương xứng rủi ro PASS.
- [ ] Test chưa chạy được ghi **Not Run** có lý do, không ghi giả Pass.
- [ ] Với thay đổi nặng, có profile CPU/GPU/GC/memory trên thiết bị đích.
- [ ] Review comments được giải quyết, bản sửa cuối được chạy lại test liên quan.
- [ ] Có rollback cả code và tài nguyên, migration/catalog nếu cần.
- [ ] CI và clean import trên merge commit vẫn đạt; owner theo dõi regression.
- [ ] Quyết định Approve/Hold/Exception có bằng chứng và người chịu trách nhiệm.

**Kết luận:** review Unity hiệu quả không phải lựa chọn giữa **tính đúng của C#** và **chất lượng hình ảnh/âm thanh**. Chúng cùng thực hiện một hợp đồng gameplay: trạng thái đúng, tín hiệu dễ hiểu, prefab/scene có tham chiếu hợp lệ, hiệu năng đạt trên thiết bị đích và test có thể tái hiện. Với GAME_UNITY, hãy dùng **acceptance criteria** định nghĩa hành vi, **Definition of Done** định nghĩa điều kiện bàn giao, **reviewer theo chuyên môn** để đánh giá điều CI không nhìn thấy, và **CI gates** đủ tin cậy để giữ nhánh tích hợp ổn định.
