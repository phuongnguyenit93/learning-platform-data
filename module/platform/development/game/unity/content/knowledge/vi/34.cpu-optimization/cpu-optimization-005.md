# Phân bổ AI, truy vấn vật lý và công việc nền qua nhiều frame trong Unity

> **Chương:** Tối ưu CPU  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity, tổ chức scene/GameObject/prefab, viết hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại công việc Unity thành **cần xử lý ngay**, **có thể chạy với tần suất thấp** và **có thể xử lý theo từng phần** mà không thay đổi kết quả gameplay ngoài giới hạn thiết kế.
2. Tính ngân sách CPU theo **ms/frame**, số tác vụ mỗi frame và **độ trễ tối đa** của AI khi phân bổ round-robin.
3. Viết một **scheduler trên main thread** chia lượt AI perception, giới hạn cả số lượng và thời gian mỗi frame, tránh vòng lặp bù backlog.
4. Dùng truy vấn `Physics.Raycast`/`Physics.OverlapSphereNonAlloc` có chủ đích, lọc bằng khoảng cách/layer, kiểm soát buffer, chọn đúng `Update` hay `FixedUpdate` theo yêu cầu.
5. Phân biệt **Coroutine**, **C# Task/thread**, **Unity Job System/Burst** và API bất đồng bộ của Unity; không gọi API scene/physics không an toàn từ worker thread.
6. Xây một tác vụ **chia khối qua nhiều frame** bằng coroutine, công bố kết quả chỉ khi hoàn tất để tránh trạng thái trung gian không nhất quán.
7. Đo hiệu quả bằng Unity Profiler, frame time p95/p99, số truy vấn, độ trễ phản ứng, CPU spikes và kiểm thử trên PC/Android.

## 1. Bài toán: tổng công việc không đổi nhưng đỉnh CPU rất khác

Giả sử một màn chơi có **120 kẻ địch**. Mỗi kẻ địch chạy logic tìm người chơi, kiểm tra góc nhìn, bắn ray kiểm tra vật cản và chọn hành vi. Nếu mọi kẻ địch đều thực hiện tất cả trong **cùng một frame**, thời gian CPU dễ tăng đột biến dù người chơi không cần từng đối tượng ra quyết định mới ở mỗi frame render.

```text
Không phân bổ:

Frame 1:  [AI x120][Physics x120]     -> SPIKE
Frame 2:  [AI x120][Physics x120]     -> SPIKE
Frame 3:  [AI x120][Physics x120]     -> SPIKE

Phân bổ có hạn mức:

Frame 1:  [AI + Physics x10]          -> phần việc nhỏ
Frame 2:  [AI + Physics x10]
Frame 3:  [AI + Physics x10]
...
Frame 12: [AI + Physics x10]          -> hết một vòng 120 tác nhân
```

Ở **60 FPS**, 12 frame tương ứng khoảng **200 ms**. Đó có thể là độ trễ cảm nhận chấp nhận được cho **phát hiện người chơi từ xa**, nhưng **không chấp nhận được** đối với va chạm, một đòn đánh đang chạm người chơi hoặc phản ứng phòng thủ cần ngay lập tức.

**Tối ưu CPU không chỉ là giảm tổng phép tính.** Có ba cách khác nhau:

- **Giảm việc:** không dò AI khi kẻ địch ở quá xa, cache dữ liệu, dùng điều kiện rẻ trước phép kiểm đắt.
- **Giãn việc:** làm cùng lượng công việc nhưng chia qua nhiều frame để giảm đỉnh.
- **Chuyển nơi làm:** đưa phép toán dữ liệu thuần sang worker/job khi thích hợp, song vẫn cần giới hạn và đồng bộ kết quả.

Chia việc có thể cải thiện **p95/p99 frame time** mà không giảm tổng CPU, thậm chí tăng chút overhead scheduler. Vì vậy cần đo cả **mức độ ổn định frame** và **CPU trung bình**; đừng tuyên bố mọi workload chia frame đều nhanh hơn.

## 2. Ngân sách frame và chi phí của tác vụ

Với mục tiêu `f` FPS:

\[
B_{\text{frame}}=\frac{1000}{f}\;\text{ms}.
\]

| Mục tiêu | Tổng ngân sách lý thuyết | Ý nghĩa |
| --- | ---: | --- |
| 30 FPS | 33,33 ms/frame | Phải dành cho CPU, GPU, physics, UI, audio và trình bày. |
| 60 FPS | 16,67 ms/frame | Không phải toàn bộ 16,67 ms đều dành cho AI. |
| 90 FPS | 11,11 ms/frame | Cần tính đến thiết bị/refresh rate và frame pacing. |
| 120 FPS | 8,33 ms/frame | AI/physics/main thread có ít dư địa hơn. |

**CPU và GPU chạy chồng theo pipeline** trong nhiều cấu hình, nên không mặc định tổng frame time là CPU + GPU. Tuy nhiên công việc mới chiếm thêm **1 ms Main Thread** vẫn có thể gây spike nếu Main Thread đã gần giới hạn. Dùng **Unity Profiler CPU Timeline** để xác định CPU active work và thời gian chờ `WaitForTargetFPS`/`Present`; không cộng mọi marker chờ vào “logic gameplay”.

### 2.1. Tính hạn mức theo yêu cầu độ tươi

Ký hiệu:

- `N`: số agent cần được kiểm tra;
- `f`: số frame mỗi giây **thực tế dùng làm điều kiện thiết kế**, không chỉ target ghi trên menu;
- `L`: thời gian tối đa cho phép giữa hai lần cập nhật perception, đơn vị giây;
- `k`: số agent phải được phục vụ **ít nhất mỗi frame** trong điều kiện đều;
- `c`: chi phí trung bình ước lượng của một lượt kiểm tra, đơn vị ms;
- `B`: ngân sách CPU dự định dành cho hệ đó, đơn vị ms/frame.

Với lịch round-robin không bỏ lượt, ước lượng:

\[
k_{\min}\approx\left\lceil\frac{N}{fL}\right\rceil,
\qquad
C_{\text{frame}}\approx k\,c.
\]

**Ví dụ:** `N=120`, `f=60`, `L=0,2 s`. Số frame cho một vòng là `60×0,2=12`, vì vậy cần `k=⌈120/12⌉=10` lượt/frame. Nếu chi phí một lượt **0,12 ms**, tổng khoảng **1,2 ms/frame**, phù hợp ngân sách AI giả định **1,5 ms/frame**.

Nếu toàn bộ 120 agent kiểm tra mỗi frame, chi phí ước lượng thành `120×0,12=14,4 ms/frame` — gần hết ngân sách 60 FPS chỉ cho perception.

**Điều kiện quan trọng:** ở 30 FPS mà vẫn giữ `k=10`, một vòng mất `120/10=12` frame nhưng tương đương **400 ms**; độ trễ gấp đôi. Muốn giữ tối đa 200 ms ở 30 FPS, cần `⌈120/(30×0,2)⌉=20` lượt/frame, ước khoảng **2,4 ms/frame**, vượt ngân sách AI 1,5 ms. Không có mẹo scheduler nào tự giải quyết được mâu thuẫn này: phải giảm số agent cần xét, giảm chi phí/lượt, thay deadline hoặc nâng budget.

### 2.2. Các phép tính là mô hình, không phải chứng minh deadline

Chi phí truy vấn physics thay đổi theo số collider, vùng không gian, layer, trạng thái broadphase và công việc liên quan. Một tác vụ có thể tốn 0,05 ms, tác vụ khác 0,8 ms. Scheduler **ngừng xếp thêm việc sau khi đã vượt budget** không thể ngắt giữa một lời gọi `Physics.Raycast` đang chạy. Do đó **budget theo thời gian là mềm (soft budget)**, không phải cam kết real-time cứng.

Nếu deadline gameplay là yêu cầu bắt buộc, phải dùng thiết kế tối giản cho đường critical path, ưu tiên sự kiện vật lý đúng thời điểm, kiểm worst-case và có cơ chế fallback; không dựa hoàn toàn vào một budget loop.

## 3. Chia việc nào và giữ việc nào ở nhịp cố định?

| Công việc | Có thể chia frame? | Lý do/điều kiện |
| --- | --- | --- |
| AI chọn mục tiêu ở xa / đánh giá ưu tiên | **Có**, với ngưỡng stale data. | 100–300 ms có thể chấp nhận tùy thể loại. |
| Perception tầm xa / line-of-sight | **Có**, nếu gameplay cho phép. | Dùng khoảng cách rẻ để lọc và quota để không spike. |
| Chọn điểm tuần tra / cập nhật mục tiêu pathfinding | **Có**, tùy tốc độ NPC. | Không gửi request đường đi mỗi render frame vô ích. |
| Quét vài nghìn waypoint/tile metadata | **Có**, chia khối hoặc chạy job dữ liệu thuần. | Chỉ công bố kết quả khi hoàn tất. |
| Raycast để xác nhận cú bắn vừa xảy ra | **Thường không** được trì hoãn. | Hit registration cần phản hồi đúng sự kiện. |
| Giải va chạm/Physics simulation | **Không tự chia theo ý muốn**. | Thuộc fixed-step engine và quyết định kết quả mô phỏng. |
| Kiểm tra ground contact trước xử lý nhảy | **Thường cần kịp thời** ở nhịp xử lý motor. | Trì hoãn làm input không nhạy hoặc nhân vật lọt mặt đất. |
| Một nhóm raycast chỉ phục vụ UI marker dự đoán | **Có thể** phân kỳ nếu phản hồi đủ nhanh. | Phải thử cảm giác trễ của người chơi. |
| Sinh world metadata từ mảng dữ liệu | **Có**; coroutine/Job System hợp lý. | Tránh thay đổi đồng thời dữ liệu gameplay đang dùng. |
| Instantiate 500 prefab khi mở màn | **Có**, nhưng sẽ có thời gian tải dài hơn. | Phân kỳ spawn, tránh áp logic của object chưa khởi tạo. |
| Ghi save/đọc file và mã hóa dữ liệu thuần | **Có**, nhưng lưu an toàn và ownership là yêu cầu riêng. | Không đụng `Transform`/Unity API từ worker. |

**Nguyên tắc:** không chọn tần suất theo lớp component (“mọi AI cứ 5 frame một lần”) mà theo **hậu quả nếu dữ liệu bị cũ**. Phát hiện địch ở 50 m và phát hiện địch chuẩn bị đánh cận chiến thường cần deadline khác nhau.

### 3.1. Phân tầng cập nhật theo mức quan trọng

Một cơ chế LOD cho logic:

| Nhóm | Ví dụ | Chính sách gợi ý |
| --- | --- | --- |
| **Critical** | Địch đang đánh trong tầm cận chiến. | Kiểm tra sự kiện tức thời hoặc nhịp FixedUpdate khi liên quan vật lý. |
| **Near** | Địch 5–15 m, người chơi nhìn thấy. | Perception khoảng 5–10 Hz, có thể cần nhanh hơn. |
| **Mid** | Địch tuần tra xa. | Perception khoảng 2–5 Hz. |
| **Far/Off-screen** | Agent chưa có khả năng tương tác ngay. | 0,5–1 Hz hoặc sleep theo điều kiện, không suy chỉ theo camera culling. |

Các tần suất chỉ là **ví dụ để benchmark và playtest**. Một địch đứng ngoài camera nhưng gần player vẫn có thể tấn công hoặc phát âm; đừng coi “không được render” là “không có gameplay”.

### 3.2. Không cho các agent cập nhật cùng thời điểm

Nếu mỗi agent dùng `InvokeRepeating("Sense", 0f, 0.2f)` với cùng pha bắt đầu, hàng trăm agent vẫn cập nhật cùng frame theo từng nhịp **200 ms**. Kết quả là “giật định kỳ” thay vì giật mỗi frame.

Cách khắc phục:

- Lịch **round-robin** trung tâm: mỗi frame phục vụ một số phần tử.
- Phân kỳ lần cập nhật đầu bằng seed/ID ổn định nếu mỗi agent tự quản.
- Ưu tiên agent quan trọng thay vì chỉ thứ tự Instantiate/Hierarchy.
- Theo dõi **last update time** để phát hiện agent bị bỏ đói (starvation).

## 4. Thiết kế scheduler: giới hạn số lượng lẫn thời gian

Một scheduler tối thiểu cho **AI perception chạy trên Unity main thread** cần:

1. Có danh sách agent đang hoạt động, cập nhật khi prefab được bật/tắt hoặc pool trả object.
2. Duyệt **round-robin** để agent sau không bị bỏ quên vĩnh viễn.
3. Giới hạn cả **maxChecksPerFrame** và **timeBudgetMilliseconds**; hiểu budget là mềm.
4. Không chạy một vòng **“bù đủ các tác vụ quá hạn”** trong một frame sau một lần lag.
5. Có timestamp/frame cuối cập nhật để đo độ trễ.
6. Tách logic nhận biết khỏi movement/collision critical.

```text
OnEnable Agent ---> Register(agent) -----+
                                         |
                          [PerceptionBudgetScheduler]
                                         |
                Update mỗi render frame  |
                     +-------------------+
                     |
             Quota tối đa k checks
                     |
              Soft budget B ms
                     |
              RR index -> Agent.Sense()
                     |
              Chọn agent kế tiếp
                     |
OnDisable Agent --> Unregister(agent)
```

### 4.1. C# ví dụ: PerceptionBudgetScheduler

Tạo file **`PerceptionBudgetScheduler.cs`** trên một GameObject `AISystems` đang active. Code dùng `Stopwatch.GetTimestamp` để giới hạn khoảng thời gian thực thi mà không tạo một đối tượng Stopwatch mới mỗi frame. `ProfilerMarker` ghi một vùng quan sát trong CPU Profiler.

```csharp
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;

public sealed class PerceptionBudgetScheduler : MonoBehaviour
{
    private static readonly ProfilerMarker RunMarker =
        new ProfilerMarker("AI.PerceptionBudget");

    [SerializeField, Min(1)]
    private int maxChecksPerFrame = 10;

    [SerializeField, Min(0.05f)]
    private float timeBudgetMilliseconds = 1.5f;

    private readonly List<PerceptionAgent> agents =
        new List<PerceptionAgent>();

    private int nextIndex;

    public void Register(PerceptionAgent agent)
    {
        if (agent == null || agents.Contains(agent))
            return;

        agents.Add(agent);
    }

    public void Unregister(PerceptionAgent agent)
    {
        int index = agents.IndexOf(agent);
        if (index < 0)
            return;

        agents.RemoveAt(index);
        if (index < nextIndex)
            nextIndex--;

        if (nextIndex >= agents.Count)
            nextIndex = 0;
    }

    private void Update()
    {
        if (agents.Count == 0)
            return;

        long startedTicks =
            System.Diagnostics.Stopwatch.GetTimestamp();

        int checkedCount = 0;
        int visited = 0;
        int countAtStart = agents.Count;

        using (RunMarker.Auto())
        {
            while (visited < countAtStart
                && checkedCount < maxChecksPerFrame
                && agents.Count > 0)
            {
                // Cho phép ít nhất một check để hệ vẫn
                // tiến lên; một check riêng có thể vượt B.
                if (checkedCount > 0
                    && ElapsedMs(startedTicks)
                       >= timeBudgetMilliseconds)
                    break;

                if (nextIndex >= agents.Count)
                    nextIndex = 0;

                PerceptionAgent agent = agents[nextIndex];
                nextIndex++;
                visited++;

                if (agent == null || !agent.isActiveAndEnabled)
                    continue;

                agent.SampleSensing();
                checkedCount++;
            }
        }
    }

    private static double ElapsedMs(long startedTicks)
    {
        long elapsedTicks =
            System.Diagnostics.Stopwatch.GetTimestamp()
            - startedTicks;

        return elapsedTicks * 1000.0
            / System.Diagnostics.Stopwatch.Frequency;
    }
}
```

**Thiết kế quan trọng:**

- `List` được thay đổi khi `Register/Unregister`, không duyệt tìm tất cả GameObject trong mỗi `Update`.
- `nextIndex` đi theo vòng tròn, giúp các agent được phục vụ công bằng **khi danh sách tương đối ổn định**.
- `maxChecksPerFrame` giới hạn số lời gọi ngay cả khi từng tác vụ rất rẻ; `timeBudgetMilliseconds` dừng thêm khi hết budget.
- Một lần `SampleSensing` đã bắt đầu **không thể bị ngắt giữa chừng**. Nếu một agent mất 4 ms, một budget 1,5 ms vẫn có thể bị vượt.
- Khi `Register/Unregister` xảy ra rất thường xuyên và callback có thể làm thay đổi danh sách ngay trong `SampleSensing`, nên dùng **pending add/remove queue** áp ở đầu frame để iteration có snapshot membership ổn định. Mẫu này giả định `SampleSensing` không làm thay đổi danh sách agent.

**Chưa có priority scheduling:** đây là round-robin cho agent đồng hạng. Trong hệ production, hãy có hàng **critical/high/normal/far**, giới hạn riêng và bảo đảm nhóm thấp vẫn có thời gian phục vụ. Nếu chỉ cho nhóm ưu tiên cao ăn hết budget, agent thấp có thể bị starvation.

## 5. C# ví dụ: perception có cheap tests trước raycast

Tạo file **`PerceptionAgent.cs`** và gắn vào prefab enemy. Trong Inspector, gán `PerceptionBudgetScheduler` và Transform của người chơi; với prefab spawn từ factory/pool, cần đảm bảo gán reference scheduler trước hoặc lúc bật prefab.

Ví dụ áp dụng cho **3D Physics**. Game 2D phải dùng `Physics2D`/Collider2D và hệ tọa độ 2D tương ứng.

```csharp
using UnityEngine;

public sealed class PerceptionAgent : MonoBehaviour
{
    [Header("Dependencies")]
    [SerializeField] private PerceptionBudgetScheduler scheduler;
    [SerializeField] private Transform target;

    [Header("Perception")]
    [SerializeField, Min(0.5f)]
    private float maxDistance = 15f;
    [SerializeField, Range(1f, 360f)]
    private float fieldOfViewDegrees = 120f;
    [SerializeField] private LayerMask obstacleMask;
    [SerializeField] private float eyeHeight = 1.5f;

    private bool lastVisible;
    private float lastSenseRealTime = float.NegativeInfinity;

    public bool LastVisible => lastVisible;
    public float SecondsSinceLastSense =>
        Time.realtimeSinceStartup - lastSenseRealTime;

    private void OnEnable()
    {
        if (scheduler != null)
            scheduler.Register(this);
    }

    private void OnDisable()
    {
        if (scheduler != null)
            scheduler.Unregister(this);
    }

    public void SampleSensing()
    {
        lastSenseRealTime = Time.realtimeSinceStartup;
        lastVisible = false;

        if (target == null)
            return;

        Vector3 origin =
            transform.position + Vector3.up * eyeHeight;
        Vector3 targetPoint =
            target.position + Vector3.up * eyeHeight;

        Vector3 toTarget = targetPoint - origin;
        float sqrDistance = toTarget.sqrMagnitude;
        float maxSqr = maxDistance * maxDistance;

        // Không gọi raycast nếu đã ở ngoài bán kính.
        if (sqrDistance > maxSqr || sqrDistance < 0.0001f)
            return;

        float distance = Mathf.Sqrt(sqrDistance);
        Vector3 direction = toTarget / distance;
        float minDot = Mathf.Cos(
            fieldOfViewDegrees * 0.5f * Mathf.Deg2Rad);

        if (Vector3.Dot(transform.forward, direction) < minDot)
            return;

        // QueryTriggerInteraction.Ignore: bỏ trigger
        // nếu trigger không có ý nghĩa chắn tầm nhìn.
        bool blocked = Physics.Raycast(
            origin, direction, distance,
            obstacleMask, QueryTriggerInteraction.Ignore);

        lastVisible = !blocked;
    }
}
```

**Đường ra quyết định:** `distance squared` → kiểm tra góc nhìn bằng `dot` → **chỉ khi ứng viên có thể thấy mới Raycast**. Điều này có thể giảm số physics queries so với bắn ray mọi frame cho mọi enemy.

**Lưu ý về độ chính xác:** đây là **một ray tới một điểm ngắm**. Nhân vật có kích thước, tường kính, vật cản động, fog và các cơ chế che khuất khác cần nhiều điểm ray hoặc quy tắc nâng cao. `obstacleMask` phải chỉ chứa layer thực sự chắn tầm nhìn; nếu để mask rỗng, ray không thấy vật cản; nếu đưa cả target vào mask, nó có thể tự bị coi là vật cản tùy hướng/collider. `LastVisible` là kết quả **của lần kiểm tra gần nhất**, không phải trạng thái vật lý luôn chính xác tức thời.

### 5.1. Vì sao không luôn dựa vào kết quả perception đã cũ?

Giả sử agent chỉ được kiểm tra mỗi 0,2 giây, người chơi bất ngờ bước qua cửa rồi va chạm một đòn cận chiến. AI có thể dùng `LastVisible` để quyết định **chiến lược**, nhưng hệ thống **hit detection, collision, damage và các gameplay events cần kịp thời** phải kiểm tra lại điều kiện ở thời điểm tương tác nếu luật game yêu cầu. Không lấy một cache 200 ms tuổi để kết luận “đòn đánh hiện tại chắc chắn trúng”.

### 5.2. Hành vi pool/scene lifecycle

Khi trả enemy về pool, `OnDisable` bỏ đăng ký. Khi kích hoạt lại, `OnEnable` thêm lại. Nếu prefab được bật trước khi tham chiếu scheduler được gán, `Register` không chạy; factory có thể cấp dependency qua API rồi đăng ký theo một hợp đồng lifecycle rõ. Nếu scheduler bị hủy trước agent khi unload scene, mọi callback phải xử lý null và không phụ thuộc thứ tự `OnDisable` giữa nhiều GameObject.

Không sử dụng `GameObject.FindWithTag("Player")` hay `FindObjectOfType` mỗi lần `SampleSensing`. Lấy dependency qua factory/scene owner và cache reference; cập nhật khi Player respawn.

## 6. Truy vấn vật lý: giảm số lần trước khi cố tối ưu từng lần

Một physics query không chỉ là phép tính khoảng cách thuần. Engine có thể phải kiểm tra không gian broadphase, collider shape, trigger policy và kết quả. Chi phí phụ thuộc thế giới vật lý, **không có hằng số ms/raycast đúng mọi scene**.

### 6.1. Chiến lược hai tầng

Để tìm enemy trong bán kính 10 m:

1. **Lọc rẻ:** distance squared từ Transform đã cache, team/faction flag, active state hoặc cell/grid/spatial partition.
2. **Query vật lý có mục đích:** dùng `Physics.Raycast` nếu cần line-of-sight; `Physics.CheckSphere` nếu chỉ cần biết vùng có collider; `Physics.OverlapSphere`/nonalloc variant nếu thật sự cần tập collider.
3. **Chọn đúng layer mask** và `QueryTriggerInteraction`.
4. **Cache kết quả** trong khoảng độ tươi cho phép; invalidate khi có sự kiện quan trọng.
5. Đo lại chi phí và bảo đảm không bỏ sót tình huống gameplay.

**Không luôn thay mọi raycast bằng distance squared.** Kiểm tra khoảng cách không phát hiện tường chắn; một bức tường cần physics query hoặc spatial map collision data thích hợp.

| Nhu cầu | API 3D thường dùng | Cân nhắc |
| --- | --- | --- |
| Có collider nào trong vùng? | `Physics.CheckSphere` | Chỉ cần bool, không cần mảng trả về. |
| Cần biết tia có gặp vật cản? | `Physics.Raycast` trả bool. | Có thể tránh tạo `RaycastHit[]`. |
| Cần hit point/normal | `Physics.Raycast` với `out RaycastHit`. | `RaycastHit` là struct; không mặc nhiên cấp phát managed heap. |
| Cần nhiều kết quả trong vùng | `Physics.OverlapSphereNonAlloc`/API nonalloc phù hợp phiên bản. | Mảng tự quản, có thể thiếu kết quả khi đầy. |
| Cần nhiều ray độc lập | `RaycastCommand.ScheduleBatch` với Job System khi phù hợp. | Đòi NativeArray, dependencies và `Complete` đúng lúc. |
| Game physics 2D | `Physics2D.Raycast`, `OverlapCircle`/nonalloc/filter API theo phiên bản. | Không trộn `Physics` 3D với `Collider2D`. |

**Lưu ý phiên bản:** một số phương thức `NonAlloc` trong tài liệu Unity mới có thể được khuyến nghị thay bằng overload nhận buffer/`ContactFilter`. Hãy tra API của đúng Editor package. Mục tiêu không phải tên hàm cố định, mà là **tái sử dụng vùng nhớ kết quả và xử lý đầy buffer**.

### 6.2. Buffer không cấp phát lặp lại và dữ liệu bị cắt

Tạo file **`NearbyThreatProbe.cs`** và gắn vào một GameObject có nhiệm vụ quét địch trong bán kính, gọi `Scan()` từ scheduler hoặc một action thật sự cần quét — **không gọi từng frame chỉ để kiểm thử code**.

```csharp
using UnityEngine;

public sealed class NearbyThreatProbe : MonoBehaviour
{
    [SerializeField, Min(0.1f)]
    private float radius = 8f;
    [SerializeField, Min(1)]
    private int maxResults = 16;
    [SerializeField] private LayerMask threatMask;

    private Collider[] results;

    private void Awake()
    {
        // Cấp phát một lần, không new Collider[] khi quét.
        results = new Collider[maxResults];
    }

    public bool Scan(
        out Transform closest,
        out bool mayBeTruncated)
    {
        closest = null;
        mayBeTruncated = false;

        if (results == null)
            return false;

        int count = Physics.OverlapSphereNonAlloc(
            transform.position, radius, results,
            threatMask, QueryTriggerInteraction.Ignore);

        // Khi buffer đầy, có thể còn Collider khác.
        // Không khẳng định closest là gần nhất toàn vùng.
        mayBeTruncated = count >= results.Length;

        float nearestSqr = float.PositiveInfinity;
        for (int i = 0; i < count; i++)
        {
            Collider hit = results[i];
            if (hit == null)
                continue;

            // Bỏ collider thuộc chính object này.
            if (hit.transform.IsChildOf(transform))
                continue;

            float distanceSqr =
                (hit.transform.position
                 - transform.position).sqrMagnitude;

            if (distanceSqr < nearestSqr)
            {
                nearestSqr = distanceSqr;
                closest = hit.transform;
            }
        }

        return closest != null;
    }
}
```

**Vấn đề bẫy của mảng cố định:** nếu `maxResults=16` nhưng khu vực có 40 Collider thuộc mask, Unity chỉ có thể ghi tối đa số phần tử mà mảng chứa. Những Collider bị bỏ sót không nhất thiết là xa nhất. Vì vậy:

- Nếu `mayBeTruncated=true`, không dựa vào `closest` như “gần nhất toàn cục”.
- Có thể mở rộng buffer theo một giới hạn tối đa, thử lại sau khi có sự kiện tràn, hoặc dùng spatial index/đường tìm ứng viên khác.
- Ghi **số lần buffer full** vào telemetry/test để biết kích thước hợp lý; không in log liên tục.
- Nếu chỉ cần biết có địch bất kỳ, dùng query trả bool hoặc kết quả hạn chế đúng semantics thay vì quét tất cả.

**Góc chính xác:** ví dụ lấy khoảng cách từ `hit.transform.position`, không phải điểm gần nhất trên collider. Với collider dài/lệch pivot, người “gần nhất” theo pivot có thể không phải gần nhất theo bề mặt vật lý. Khi luật game yêu cầu chính xác, dùng `Collider.ClosestPoint` hoặc quy tắc mục tiêu riêng, có đo chi phí.

### 6.3. Cache kết quả không được trở thành nguồn chân lý vĩnh viễn

AI có thể cache **last-known target** trong 0,2 giây. Nhưng nếu target bị `Destroy`/despawn, reference cần được kiểm tra trước khi truy cập; nếu target dịch chuyển tức thời hoặc mở cửa, có thể cần **invalidate** kết quả ngay.

Đề xuất các sự kiện invalidate:

- Target chết, đổi team, respawn hoặc dịch chuyển bằng teleport.
- Cửa/collider chặn tầm nhìn được mở/đóng.
- AI chuyển sang trạng thái đánh cận chiến hoặc đang trong hành động quan trọng.
- Agent được lấy từ pool; cache cũ thuộc lượt spawn trước không còn hợp lệ.

## 7. Update hay FixedUpdate? Thứ tự mô phỏng là một phần tính đúng

Unity có hai nhịp dễ bị nhầm:

- `Update` được gọi theo nhịp render/player loop, tần suất thay đổi theo FPS.
- `FixedUpdate` chạy theo **fixed timestep** của vật lý. Trong một frame render có thể có **0, 1 hoặc nhiều** lần FixedUpdate.

Giả sử `Time.fixedDeltaTime=0.02 s`, mô phỏng đặt mục tiêu khoảng **50 physics steps/giây**. Nếu render 60 FPS, không phải mọi render frame đều có FixedUpdate. Khi CPU bị chậm và engine phải bắt kịp, một render frame có thể chứa nhiều FixedUpdate làm spike lớn hơn.

| Tác vụ | Thời điểm phù hợp | Điều cần lưu ý |
| --- | --- | --- |
| Điều khiển Rigidbody/force và tương tác physics | `FixedUpdate` theo motor/physics architecture. | Không dùng `Time.deltaTime` tùy tiện thay cho fixed time trong physics step. |
| Đọc input/animation/UI/chiến lược AI ít khẩn cấp | `Update`/event-driven/scheduler. | Không đọc trực tiếp input “một lần” ở FixedUpdate nếu có thể bỏ lỡ press ngắn. |
| Raycast xác nhận cú bắn từ camera | Theo input/gameplay event phù hợp. | Xác nhận ở thời điểm bắn, không đợi round-robin 200 ms. |
| Perception tầm xa | Scheduler `Update` hoặc định kỳ. | Query phản ánh physics state đang sẵn có, có thể cũ giữa physics steps. |
| Collider queries gắn với giải tương tác motor | `FixedUpdate` hoặc physics callback. | Bảo đảm trạng thái collision nhất quán với mô phỏng. |

**Không xem scheduler Update là một hệ thay thế Physics FixedUpdate.** Nó phân bổ **những physics queries không khẩn cấp**, không chia nhỏ việc `Physics.Simulate` của engine hoặc ngăn collision callback chạy đúng bước.

### 7.1. Physics Transform synchronization

Khi code thay `Transform.position` trực tiếp trên collider, dữ liệu physics broadphase có thể không được đồng bộ vào đúng lúc truy vấn, tùy cấu hình/phiên bản và thời điểm mô phỏng. `Physics.SyncTransforms` có thể đồng bộ thủ công nhưng có **chi phí**; gọi trước mỗi raycast để “cho chắc” thường là một phản mẫu tối ưu CPU.

Giải pháp tốt hơn:

1. Với vật thể physics, dùng Rigidbody APIs và luồng FixedUpdate hợp lý.
2. Nếu buộc phải sửa Transform rồi query ngay, xác định thời điểm đồng bộ và đo `SyncTransforms` một lần tại điểm giao tiếp rõ ràng.
3. Dùng physics debugger và kiểm tra vị trí thực tế, không suy rằng raycast luôn dùng Transform mới ngay lập tức trong mọi cấu hình.

### 7.2. Đừng tạo bão FixedUpdate để “đảm bảo chính xác”

Giảm `Time.fixedDeltaTime` từ `0.02` xuống `0.01` có thể làm số bước vật lý khoảng **gấp đôi** trong điều kiện lý tưởng. Điều này có thể cải thiện độ mịn mô phỏng nhưng tăng CPU; nếu engine đang quá tải thì càng tăng backlog.

Trước khi đổi timestep, cần xem physics step time, số rigidbodies/contacts, queries và `Time.maximumDeltaTime`/Maximum Allowed Timestep theo phiên bản. Tối ưu truy vấn AI không đồng nghĩa phải sửa physics timestep toàn game.

## 8. Coroutine: chia một bài toán lớn thành nhiều frame trên main thread

Coroutine cho phép một hàm **tạm dừng bằng `yield`** rồi tiếp tục ở các frame/điểm lịch khác. Nó **không phải thread nền**, không tự đưa code C# sang CPU core khác và không làm một vòng lặp nặng bên trong một lần resume chạy nhanh hơn.

Một pattern đúng:

```text
Xử lý 4096 ô dữ liệu:

Frame 1: xử lý tối đa 256 ô hoặc 0.6 ms -> yield null
Frame 2: xử lý tối đa 256 ô hoặc 0.6 ms -> yield null
Frame 3: ...
...
Khi hoàn tất: publish toàn bộ kết quả.
```

**Chỉ publish dữ liệu hoàn chỉnh.** Nếu hệ pathfinding đang dùng grid cost từ phiên trước, không nên để nó đọc mảng mới khi mới có 15% ô được tính, trừ khi gameplay có định nghĩa dữ liệu partial rõ ràng.

### 8.1. C# mẫu: xây bảng chi phí địa hình theo khối

Ví dụ dữ liệu thuần: mỗi cell có ID `0=grass, 1=mud, 2=blocked`. Công việc tạo một mảng cost mới theo ID, chia workload qua nhiều frame; không truy cập Unity Tilemap/Physics trong lõi tính toán. Dùng code này để hiểu scheduler, không phải thay thế thuật toán pathfinding đầy đủ.

Tạo file **`IncrementalTerrainCostBuilder.cs`**:

```csharp
using System;
using System.Collections;
using Unity.Profiling;
using UnityEngine;

public sealed class IncrementalTerrainCostBuilder
    : MonoBehaviour
{
    private static readonly ProfilerMarker WorkMarker =
        new ProfilerMarker("World.BuildCostsChunk");

    [SerializeField, Min(1)]
    private int width = 128;
    [SerializeField, Min(1)]
    private int height = 128;
    [SerializeField, Min(1)]
    private int maxCellsPerFrame = 512;
    [SerializeField, Min(0.05f)]
    private float budgetMilliseconds = 0.6f;

    private byte[] publishedCosts;
    private Coroutine currentBuild;
    private int generation;
    private int publishedGeneration = -1;

    public bool IsReady => publishedCosts != null
        && currentBuild == null
        && publishedGeneration == generation;

    // terrainIds: 0=grass, 1=mud, 2=blocked.
    public void RequestBuild(byte[] terrainIds)
    {
        if (terrainIds == null
            || (long)width * height != terrainIds.Length)
        {
            Debug.LogError(
                "Input terrain IDs không khớp size.", this);
            return;
        }

        // Snapshot dữ liệu thuần; caller có thể tiếp tục
        // sửa mảng gốc mà không làm thay đổi job đã nhận.
        byte[] inputSnapshot =
            (byte[])terrainIds.Clone();

        generation++;
        if (currentBuild != null)
            StopCoroutine(currentBuild);

        currentBuild = StartCoroutine(
            BuildOverFrames(inputSnapshot, generation));
    }

    private IEnumerator BuildOverFrames(
        byte[] input, int requestGeneration)
    {
        // Luôn nhường một frame trước lần xử lý đầu:
        // StartCoroutine không thể hoàn tất trước khi
        // RequestBuild gán handle cho currentBuild.
        yield return null;

        byte[] nextCosts = new byte[input.Length];
        int index = 0;

        while (index < input.Length)
        {
            long started =
                System.Diagnostics.Stopwatch.GetTimestamp();
            int processed = 0;

            using (WorkMarker.Auto())
            {
                while (index < input.Length
                    && processed < maxCellsPerFrame)
                {
                    // Giới hạn thời gian mềm; một phép
                    // tính đơn lẻ không thể bị ngắt giữa chừng.
                    if (processed > 0
                        && ElapsedMs(started)
                           >= budgetMilliseconds)
                        break;

                    byte terrain = input[index];
                    if (terrain == 0)
                        nextCosts[index] = 1;
                    else if (terrain == 1)
                        nextCosts[index] = 3;
                    else
                        nextCosts[index] = byte.MaxValue;

                    index++;
                    processed++;
                }
            }

            if (index < input.Length)
                yield return null; // tiếp tục ở frame sau
        }

        if (requestGeneration == generation)
        {
            // Atomic publication ở mức tham chiếu
            // mảng trên cùng main thread.
            publishedCosts = nextCosts;
            publishedGeneration = requestGeneration;
            currentBuild = null;
        }
    }

    public bool TryGetCost(
        int x, int y, out byte cost)
    {
        cost = 0;
        if (publishedCosts == null
            || x < 0 || y < 0
            || x >= width || y >= height)
            return false;

        cost = publishedCosts[y * width + x];
        return true;
    }

    private static double ElapsedMs(long started)
    {
        return (System.Diagnostics.Stopwatch.GetTimestamp()
                - started) * 1000.0
            / System.Diagnostics.Stopwatch.Frequency;
    }

    private void OnDisable()
    {
        generation++;
        if (currentBuild != null)
        {
            StopCoroutine(currentBuild);
            currentBuild = null;
        }
    }
}
```

**Cách thử:**

1. Chuẩn bị mảng `byte[] terrainIds` có `width×height` phần tử, dữ liệu 0/1/2.
2. Gọi `RequestBuild` từ một scene controller **sau khi dữ liệu terrain có sẵn**.
3. Trong Profiler, quan sát `World.BuildCostsChunk` xuất hiện qua nhiều frame thay vì một spike lớn.
4. Không cho một hệ đọc `publishedCosts` trước khi `IsReady`; dữ liệu cũ có thể được giữ đến khi bản mới hoàn tất.
5. Thử gọi `RequestBuild` lần hai khi lần đầu chưa xong: coroutine cũ bị dừng; chỉ generation mới được publish.
6. Thử deactivate GameObject khi đang build; công việc bị hủy theo `OnDisable` để tránh có kết quả không còn thuộc scene.

**Giới hạn/lưu ý kỹ thuật:**

- Coroutine vẫn chạy trên **main thread**. `yield return null` chia công việc, không song song hóa lõi tính toán.
- `maxCellsPerFrame` và `budgetMilliseconds` là hai giới hạn; ví dụ này kiểm tra elapsed bằng `Stopwatch` thường xuyên, tạo overhead đo. Với phép tính cực rẻ, kiểm thời gian sau mỗi **khối 32/64 ô** có thể hiệu quả hơn.
- Mỗi yêu cầu tạo **bản copy input + output array**; đây là phân bổ có chủ đích. Với map lớn, phải tính peak memory và reuse buffers nếu an toàn.
- Khi input thay đổi giữa lúc build, snapshot được chốt ở lần gọi. Gameplay phải quyết định dùng old grid, block đường nguy hiểm hoặc tạm dừng AI cho tới khi new grid ready. `IsReady` chỉ đúng khi generation mới nhất đã được publish; một mảng cũ còn tồn tại không làm lần build mới được xem là hoàn tất.
- Nếu `width/height` đổi sau khi build, dữ liệu cũ có thể không còn cùng layout. Trong game thật cần đóng gói **width/height + cost array + version** trong một object kết quả bất biến, không chỉ đổi một mảng.
- Nếu GameObject bị hủy/scene đổi, phải hủy build và không giữ reference stale. Không dùng coroutine như cơ chế save bền hoặc tác vụ chạy nền khi app đã đóng.

### 8.2. Khi nào dùng `yield return null`, WaitForSeconds và WaitForFixedUpdate?

| Yield | Ý nghĩa thông dụng | Phù hợp |
| --- | --- | --- |
| `yield return null` | Tiếp tục ở frame tiếp theo trong player loop. | Chia khối xử lý CPU theo render frames. |
| `WaitForSeconds(t)` | Chờ theo scaled game time. | Logic gameplay không cần chạy khi pause; không dùng làm budget CPU ms. |
| `WaitForSecondsRealtime(t)` | Chờ theo thời gian thực không scaled. | UI/tool cần nhịp ngay cả khi `Time.timeScale=0`. |
| `WaitForFixedUpdate` | Tiếp tục ở nhịp fixed update thích hợp. | Công việc cần gắn bước physics, không phải tác vụ chung nào cũng nên dùng. |
| `AsyncOperation`/API async | Đợi một thao tác engine có thể tiến hành bất đồng bộ. | Scene/asset load; vẫn có pha activation/CPU main. |

**Yield không tạo bảo đảm deadline cứng** và không tự giảm tổng lượng việc. Nếu GameObject chứa coroutine bị deactivate/destroy, coroutine có thể bị dừng theo vòng đời Unity. Nếu muốn duy trì công việc khi đóng panel/scene, owner phải là manager đúng lifecycle, đồng thời kiểm tính hợp lệ của kết quả sau khi hoàn tất.

## 9. Background work: Task, thread, Job System và Burst

“Công việc nền” có thể chỉ là **việc được hoãn qua frame** (coroutine), hoặc thật sự là **tính toán chạy trên worker threads** (Task/Unity Jobs). Phân biệt này quan trọng:

| Công nghệ | Có chạy trên thread khác? | Điều phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Coroutine** | **Không**, phần thân C# chạy trên main thread. | Chia khối việc theo frames, UI/progress, luồng lifecycle. | Một khối nặng vẫn block frame. |
| **`Task.Run` / ThreadPool** | Có thể có worker threads tùy runtime/platform. | JSON, nén, giải mã dữ liệu thuần C#, tính số học không phụ thuộc Unity scene. | Thread safety, cancellation, thread pool contention, platform support. |
| **Unity Job System** | Có scheduler chạy việc trên worker threads; có thể có trường hợp chạy cùng thread khi cấu hình/thời điểm thay đổi. | Mảng dữ liệu lớn, phép toán độc lập, dependencies rõ. | NativeArray lifetime, schedule/Complete, race, data copy. |
| **Burst compiler** | Tối ưu code job phù hợp khi đã cấu hình package/compile. | Thuật toán số học trên Native data. | API bị giới hạn, không dùng managed object tùy ý. |
| **RaycastCommand.ScheduleBatch** | Batching raycast qua jobs khi API hỗ trợ. | Nhiều query độc lập, kết quả lấy về đúng kỳ. | Latency, job handles/results buffer, phải `Complete` trước khi đọc. |
| **Addressables/Asset APIs** | Engine tổ chức công việc tải theo khả năng platform. | Tải dependencies/scene. | Một số bước vẫn chiếm Main Thread/GPU upload/activation. |

### 9.1. Quy tắc tuyệt đối khi chuyển sang worker

**Không gọi `transform.position`, `gameObject.SetActive`, `Physics.Raycast`, `Instantiate` hoặc phần lớn UnityEngine API từ `Task.Run`/thread tùy ý**. Những API này phụ thuộc engine main thread hoặc có hợp đồng thread safety riêng. Cách làm an toàn:

```text
Unity Main Thread
  |
  +--> Capture snapshot thuần (positions, IDs, masks)
  |             |
  |             v
  |      Task/Job: tính trên dữ liệu riêng
  |             |
  |             v
  +<-- Publish result khi task hoàn tất
  |
  +--> Validate generation/scene/target còn hợp lệ
  |
  +--> Apply cho GameObject/AI/Physics trên main thread
```

Ví dụ tính điểm ưu tiên 10.000 enemy từ một mảng `Vector3`/`float3` đã snapshot: worker có thể tính khoảng cách và xếp điểm trên dữ liệu thuần. Nhưng kết quả “enemy #101 là mục tiêu tốt nhất” **chưa được phép** dùng nếu enemy #101 đã despawn và ID được tái sử dụng; game cần **generation/handle** và xác thực ở thời điểm apply.

### 9.2. Job dependency và `Complete` đúng lúc

Với Unity Jobs, luồng phổ biến:

1. Chụp input vào `NativeArray`/`NativeContainer` có owner rõ.
2. `Schedule` job sớm, nhận `JobHandle`.
3. Cho phép Main Thread làm **việc độc lập** trong lúc job chạy.
4. Kiểm `IsCompleted` hoặc chuẩn bị điểm đồng bộ; **`Complete`** theo hợp đồng API trước khi đọc kết quả và trước khi dispose container đang được job dùng.
5. Chỉ apply kết quả sau khi target/scene/generation vẫn hợp lệ.

**Nếu `Schedule` rồi gọi `Complete` ngay trong cùng dòng Update**, việc có thể vẫn bị block main thread, bỏ mất lợi thế chồng công việc. Nhưng trì hoãn `Complete` qua frame đồng nghĩa kết quả có **độ trễ**, phải phù hợp gameplay. Với 1–2 raycast nhỏ, chi phí schedule/copy có thể lớn hơn lợi ích.

### 9.3. Task.Run có hoạt động trên mọi nền tảng?

Không nên giả định ThreadPool, Task và blocking I/O có cùng đặc điểm trên **WebGL, console, mobile và desktop**. Một số runtime/platform có giới hạn threading hoặc cơ chế thực thi khác. Nếu target không hỗ trợ worker threads phù hợp, dùng **coroutine chia việc dữ liệu thuần** hoặc hệ engine/API được platform hỗ trợ.

Khi phát hành, phải test **build thực tế**, không chỉ Editor; không dùng `Task.Result`/`Wait()` trên main thread khi task chưa xong và không truy cập Unity API tùy tiện từ callback worker.

## 10. Ưu tiên, deadline và phản ứng khi game quá tải

Scheduler round-robin giảm đỉnh nếu workload tương đối ổn định. Nhưng một game thực có **AI boss**, enemy gần và enemy xa; có lúc 100 NPC spawn trong 2 frame. Một scheduler production cần **quy tắc ưu tiên và xử lý overload**.

### 10.1. Chia ngân sách có chủ đích

Ví dụ hệ CPU perception có tổng soft budget **1,5 ms/frame**:

| Nhóm | Quota/budget giả định | Quy tắc |
| --- | --- | --- |
| **High priority** | ≤0,7 ms | AI đang giao chiến, gần player. |
| **Normal** | ≤0,5 ms | AI tuần tra gần vùng chơi. |
| **Background** | ≥0,3 ms dành trước nếu có việc | AI xa, hoạt động chỉ để cập nhật coarse state. |

Chỉ là ví dụ; **không thể phân chia tuyệt đối theo thời gian** khi một tác vụ đơn lẻ không bị ngắt giữa chừng. Nhưng dành **một quota tối thiểu** cho nhóm thấp giúp giảm starvation.

Với tác vụ có deadline cụ thể, có thể xây **priority queue hoặc earliest-deadline-first** cùng chính sách chống bỏ đói. Tuy nhiên scheduling càng phức tạp càng có overhead; hãy đo số tác vụ/frame, độ trễ và số deadline miss trước khi thay round-robin.

### 10.2. Khi tải vượt khả năng thiết bị

Nếu `N=120` agent cần cập nhật mỗi ≤200 ms ở 30 FPS, 20 checks/frame là yêu cầu tối thiểu theo phép tính lý tưởng. Nhưng budget đo chỉ cho phép 8 checks/frame, ta có:

\[
L_{\text{observed}}\approx \frac{120}{8\times30}=0{,}5\;\text{s}.
\]

Thời gian từ lượt này tới lượt kế tiếp khoảng **500 ms**, không đáp ứng yêu cầu 200 ms. **Không được che lỗi bằng cách chỉ nâng `maxChecksPerFrame`** nếu CPU đã gần giới hạn.

Cách ứng phó theo thiết kế:

- Cắt số agent active trong vòng perception bằng **spatial partition/activation** mà không bỏ interaction quan trọng.
- Chuyển AI xa sang tần suất thấp, ưu tiên cao cho nhóm gần/đang giao chiến.
- Giảm số ray bằng distance/FOV/faction filter; dùng kết quả physics đã có khi hợp lý.
- Đơn giản hóa perception của nhiều loại NPC, không đánh đổi hành vi boss cần phản ứng nhanh.
- Cân nhắc Jobs/Burst nếu phần nóng là **dữ liệu thuần đủ lớn**, không phải hàng nghìn lần gọi Unity scene API.
- Hạ số NPC/quality level trên thiết bị yếu theo luật gameplay/UX được chấp thuận, không làm gameplay không công bằng.

### 10.3. Độ trễ tổng cộng qua nhiều hệ

Một hệ AI có perception mỗi tối đa 200 ms, planner mỗi tối đa 100 ms và animation decision mỗi tối đa 50 ms **có thể có độ trễ tổng trong trường hợp xấu gần tổng các chặng** (cộng thêm fixed-step/input/network nếu có), nhất là khi pipeline lệch pha.

Vì vậy khi thiết kế deadline cần đánh giá **end-to-end latency** từ lúc Player xuất hiện đến lúc enemy quay đầu/di chuyển/bắn. Một hệ con đáp ứng 200 ms chưa chứng minh toàn bộ hành vi đáp ứng 200 ms.

Nếu phải phản ứng tức thời với một sự kiện critical như nhận sát thương, có thể kích hoạt **event-driven state transition** thay vì chờ vòng perception/planner. Scheduler định kỳ quản lý tình huống bình thường, còn event quan trọng được xử lý theo đường ưu tiên có kiểm soát.

## 11. Đo bằng Profiler: không chỉ xem tổng thời gian Update

Lịch phân bổ chỉ thật sự tốt khi chứng minh được ba nhóm kết quả:

1. **Frame time:** Main Thread active work, p50/p95/p99 và số frame vượt budget giảm.
2. **Tải thực tế:** số lần AI check/physics query trên một frame, worst-case cost của một check, allocation/GC và thời gian hoàn thành công việc chia khối được kiểm soát.
3. **Chất lượng gameplay:** target detection latency, event reaction, tỷ lệ bỏ sót, kết quả vật lý và AI state vẫn đúng.

### 11.1. Marker theo cấp hệ thống

Những marker có ích trong bài:

| Marker/nhóm trong Profiler | Câu hỏi cần trả lời |
| --- | --- |
| `AI.PerceptionBudget` | Scheduler dùng bao nhiêu CPU ms trên frame đang xét? |
| `Gameplay/AI movement/decision` nếu dự án có | AI planning hay movement chiếm chi phí lớn hơn sensing? |
| `Physics.Raycast`/`Physics.Simulate` theo các markers thực tế phiên bản | Chi phí truy vấn riêng và chi phí physics simulation lớn tới đâu? |
| `World.BuildCostsChunk` | Từng khối background-like work tốn bao nhiêu ms/frame? |
| `GC.Alloc` và GC collection markers | Scheduler, closure, task/coroutine đang cấp phát managed mỗi frame không? |
| `ScriptRunBehaviourUpdate`, FixedUpdate groups | Có còn spike do scripts/fixed steps ngoài scheduler không? |
| `WaitForTargetFPS`/Present markers | Có phải đang đợi frame cap/GPU thay vì CPU active work? |

Không mọi phiên bản Unity có tên marker giống nhau. Hãy xem **CPU Profiler Timeline/Hierarchy** của Editor/build đang dùng và đánh dấu vùng code thật bằng `ProfilerMarker`, thay vì so một bảng tên marker cứng với mọi Unity version.

### 11.2. Đo hiệu quả đúng đơn vị

Giả sử baseline:

| Chỉ số | Trước phân bổ | Sau phân bổ |
| --- | ---: | ---: |
| AI sensing checks trong frame nặng | 120 | Tối đa 10 |
| Perception Main Thread thời gian đo ở frame xấu | 15,5 ms | 1,4 ms |
| Total Main Thread p95 trong scene | 28 ms | 15,8 ms |
| Total frame p99 | 45 ms | 21 ms |
| Worst-case thời gian giữa hai perception checks | 16,7 ms | 200 ms |

Đây là **số ví dụ để suy luận**, không phải số đo thiết bị cụ thể. Có hai đánh đổi:

- **CPU spike/p99 tốt hơn** là lợi ích.
- **Dữ liệu perception cũ hơn** là chi phí về độ trễ.

Không chỉ báo **“CPU giảm 14,1 ms”** rồi kết luận hoàn tất: phải playtest xem 200 ms có làm enemy phát hiện sai, bắn trễ, nhìn xuyên tường hay bỏ lỡ sự kiện không. Nếu game cạnh tranh hoặc nhịp cận chiến nhanh, deadline phải nghiêm hơn.

### 11.3. Counter hữu ích cho scheduler

Ngoài marker thời gian, một hệ production nên đo/tổng hợp:

- `checksExecutedThisFrame` và **số task bị hoãn** khi hết quota.
- `activeAgents`, `eligibleAgents` theo tier near/mid/far.
- `oldestSampleAgeMs` và p95/p99 age trên các agent cần cập nhật.
- Số physics ray/overlap mỗi frame, **buffer overflow count**.
- **Budget overrun count**, max/median cost mỗi task.
- Số job đang chờ, thời gian `Complete` làm Main Thread bị block.
- Số lần có event urgent yêu cầu perception/hit validation ngay.

**Không gọi `Debug.Log` cho mỗi agent mỗi frame** để ghi counter. Nó có thể tạo allocations và Console overhead, làm thay đổi chính số liệu đo. Dùng counters gộp, Profiler counters/markers theo API phiên bản và log một lần cho mỗi capture/test. Nếu cần xuất CSV, chụp/ghi **theo cửa sổ** ngoài đường nóng.

### 11.4. Cách so sánh công bằng

1. Cố định scene, NPC count, camera path, physics timestep, quality/render pipeline, input replay và target build.
2. Đo baseline với scheduler **tắt** nhưng đảm bảo chức năng tương đương (hoặc code path được ghi rõ).
3. Đo phiên bản bật scheduler với cùng số agent, giữ các tính toán perception giống nhau.
4. Lặp nhiều lượt, tách **warm-up** khỏi khoảng đo, không so Editor với Android build.
5. Chụp CPU Timeline ở frame p99 và thống kê **tuổi dữ liệu** perception.
6. Xác định CPU trước đó có thật sự là bottleneck: nếu GPU đang 29 ms/frame trên Android, giảm CPU 4 ms có thể không đổi FPS do GPU vẫn giới hạn.
7. Đo lại sau thay đổi trên **thiết bị thấp nhất cần hỗ trợ**, theo dõi thermal throttling và background OS tasks.

**Budget chỉ là mục tiêu thiết kế.** Một marker có 0,9 ms trong Editor không chứng minh nó cũng 0,9 ms trong Android IL2CPP build. Khi quyết định shipping cần số liệu trên thiết bị thật.

## 12. Kiểm thử tính đúng và trường hợp biên

Phân bổ logic thường làm xuất hiện lỗi **thời gian** khó tái hiện bằng test “chạy một lần xem có crash không”. Một test plan cần gồm cả đúng chức năng, vòng đời và tải quá mức.

| Thử nghiệm | Điều kiện | Tiêu chí đạt |
| --- | --- | --- |
| **Số agent không chia hết quota** | 103 agent, 10 checks/frame. | Sau tối đa 11 frame vòng thường, không agent bị bỏ quên. |
| **60 FPS bình thường** | 120 agent, 10 checks/frame. | Cập nhật khoảng ≤200 ms theo điều kiện frame ổn định. |
| **30 FPS trên Android** | Giữ quota 10. | Phát hiện freshness tăng ~400 ms; có policy giảm số agent/tăng quota. |
| **Một query tốn hơn budget** | Tạo một Collider scene phức tạp. | Không treo scheduler; biết soft budget có thể bị vượt. |
| **Spawn 50 enemy trong một frame** | Pool Activate hàng loạt. | Không nhân đôi đăng ký, không có 50 lần sensing tức thời ngoài budget. |
| **Disable/despawn khi đang chơi** | Enemy biến mất giữa các frame. | Agent được bỏ đăng ký; không gọi Sense trên object chết. |
| **Target respawn/teleport** | Destroy player cũ và tạo player mới. | Reference/cached state được cập nhật, không dùng stale target. |
| **Raycast có tường** | Người chơi sau Wall collider. | `LastVisible` phản ánh đúng sau lần cảm biến, không thấy xuyên vật cản. |
| **Sai LayerMask** | Mask rỗng hoặc chứa cả target. | Test phát hiện cấu hình sai; không coi đó là lỗi scheduler. |
| **Overlap buffer full** | 24 threat colliders, buffer 16. | `mayBeTruncated` được báo; không khẳng định nearest tuyệt đối. |
| **Physics event khẩn cấp** | Attack/collision trong lúc Sense chưa được chọn. | Hệ damage/hit validation vẫn hoạt động đúng thời điểm. |
| **Physics fixed steps nhiều** | FPS giảm/physics load tăng. | Không tạo bão Update+FixedUpdate ngoài budget, đo backlog. |
| **Coroutine bị cancel** | Build grid nửa chừng, RequestBuild mới. | Chỉ kết quả generation mới được publish. |
| **Scene unload** | Deactivate/Destroy manager giữa job. | Không apply kết quả vào scene đã unload. |
| **Pause timeScale = 0** | Tạm dừng gameplay. | AI policy đúng: dừng/còn chạy có chủ đích; không dùng scaled time làm budget ms. |
| **Job completion chậm** | Job chưa xong khi Main Thread cần dữ liệu. | Không đọc NativeArray trước Complete; ghi được thời gian chờ. |
| **Runtime 2D** | Player dùng Collider2D. | Script dùng Physics2D API, không gọi Physics 3D sai hệ. |
| **GC khi scheduler hoạt động** | Bật profiler trong 60 giây. | Không phát sinh allocation lớn mỗi frame từ logging/buffers/list mới. |

### 12.1. Test fairness và starvation

Với `N=103`, `k=10`, cần `ceil(103/10)=11` frame để một vòng đi qua toàn bộ agent **nếu không có budget stop hay agent đổi danh sách**. Một bài test có thể gắn counter `sampleCount` cho từng agent và chạy 11 frame: xác minh ai cũng được phục vụ ít nhất một lần. Khi budget thời gian thường xuyên dừng trước quota, phải đo **số lượt thực thi thực tế**, không tin con số maxChecksPerFrame trong Inspector.

Với nhiều tier priority, test 100 high-priority luôn có việc và 20 background agents: background vẫn phải được cập nhật trong giới hạn được thiết kế, không đứng mãi vì high queue liên tục đầy.

### 12.2. Test thứ tự sống/chết của object

Trong game có pooling và scene additive, cần test những thứ tự bất lợi:

- Scheduler bị disable trước enemy.
- Enemy bị disable trước scheduler.
- Player bị hủy khi đã là target của nhiều agent.
- Scene mới load xong trong khi coroutine/job của scene cũ chưa kết thúc.
- AI đổi hành vi trong chính lần Sense và yêu cầu unregister.

Nếu phát hiện mutation-during-iteration, nâng cấp scheduler bằng **pending register/unregister** và flush ở đầu frame. Nếu kết quả async hoàn tất muộn, gắn **generation/version** và bỏ qua khi owner không còn hợp lệ. Không dựa vào thứ tự gọi `OnDisable` của những object độc lập để bảo đảm tính đúng.

## 13. Lỗi phổ biến và cách sửa theo nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và xử lý |
| --- | --- | --- |
| CPU vẫn spike cứ 0,2 giây | Tất cả enemy dùng chung pha `InvokeRepeating`. | Phân kỳ start, dùng round-robin/priority scheduler. |
| AI mất phản ứng khi FPS thấp | Quota theo frame cố định làm dữ liệu cũ theo giây. | Tính lại `N/(fL)` ở frame rate thấp, giảm workload/LOD. |
| Có 1 agent “đứng hình” mãi | Priority starvation hoặc danh sách lỗi sau unregister. | Counter sample age, kiểm index/mutation, reserve quota. |
| Budget đặt 1 ms nhưng có frame dùng 4 ms | Một task riêng lẻ đã vượt budget mềm. | Profile worst check, chia nhỏ nội bộ hoặc giảm cost. |
| Scheduler tốn CPU hơn hệ cũ | Quá nhiều quản lý queue/time-check hoặc workload quá nhỏ. | Đo overhead, batch time checks và giảm cấu trúc phức tạp. |
| AI nhìn xuyên tường | Mask sai hoặc cached LOS quá cũ. | Physics debug, obstacle layers, invalidation events. |
| Player bị đánh sau khi đã né | Hit validation trì hoãn dùng cache perception. | Tách hit critical khỏi scheduler, kiểm lúc attack. |
| Overlap bỏ sót mục tiêu gần nhất | Buffer kết quả đầy, không đảm bảo thứ tự. | Báo truncate, tăng/resize theo budget hoặc spatial index. |
| Physics raycast đọc vị trí cũ | Transform/physics chưa sync trong thứ tự update. | Rigidbody APIs, FixedUpdate, điểm SyncTransforms hợp lý. |
| FixedUpdate càng nhiều khi máy lag | Physics backlog do bước quá dày hoặc quá nhiều contacts. | Đo physics step, kiểm fixed timestep và Maximum Allowed Timestep. |
| Coroutine vẫn giật mạnh | Bên trong một chunk có vòng lặp/Unity API tốn nhiều ms. | Đặt marker quanh từng chunk, giảm quota/đơn giản hóa thao tác. |
| Coroutine “làm nền” không sử dụng core khác | Coroutine chạy trên main thread. | Dùng Jobs/Task cho **dữ liệu thuần**, đánh giá overhead và latency. |
| Kết quả world grid bị nửa cũ nửa mới | Publish mảng khi mới xử lý một phần. | Double buffer, publish sau khi hoàn tất, generation validation. |
| Job gây main thread stall | `Complete` ngay sau `Schedule` hoặc job chưa xong. | Tách điểm schedule/consume, đo completion cost. |
| Worker thread báo UnityException | Truy cập GameObject/Physics từ Task.Run. | Snapshot data main thread, compute off-thread, apply main thread. |
| AI chạy tiếp khi pause ngoài ý muốn | Scheduler dùng realtime mà không kiểm game state. | Policy pause explicit, dừng update hoặc vẫn chạy theo yêu cầu. |
| GC.Alloc tăng khi tối ưu | Dùng LINQ/new List/new Collider[] mỗi frame, log quá nhiều. | Reuse containers, remove logging per-frame, profiler allocations. |
| GPU vẫn giới hạn frame dù CPU giảm | GPU-bound rendering; tối ưu CPU không đổi critical path. | Đo GPU ms và p99, báo CPU win có điều kiện. |
| Camera/animation giật do kết quả AI cập nhật thưa | Đổi target position/state trực tiếp thành bước nhảy. | Làm mượt rendering/animation, giữ authority gameplay rõ. |

## 14. Bài thực hành: chia cảm biến cho 120 lính canh

**Bối cảnh giả định:** Game Unity 3D `GuardArena` có 120 NPC dùng C# perception và raycast 3D, chạy PC (mục tiêu **60 FPS**) và Android phổ thông (mục tiêu **30 FPS**). Game có prefab enemy được pooling, hệ vũ khí dùng raycast xác nhận trúng đích và bản đồ terrain 128×64 cell cần tính chi phí đi lại.

**Dữ kiện cố định cho bài:**

| Tham số | Giá trị giả định |
| --- | --- |
| Số NPC đang xét | **120** |
| Thời gian giữa hai lượt Sense tối đa mong muốn | **0,2 giây** đối với NPC đang hoạt động |
| Chi phí trung bình một lượt Sense sau lọc | **0,12 ms** trên thiết bị test |
| Soft budget được giao cho AI perception | **1,5 ms/frame** |
| Frame rate giả định khi tính lịch PC | **60 FPS ổn định** |
| Frame rate giả định khi tính lịch Android | **30 FPS ổn định** |
| Kích thước terrain cost map | **128 × 64 = 8.192 ô** |
| Thời gian giả định tính một ô | **0,005 ms** |
| Quota coroutine đề xuất | **128 ô/frame** |
| Buffer overlap test | **16 Collider** |
| Số Collider thực tế trong vùng test | **24 Collider** |

**Giả định:** các lượt Sense có chi phí **trung bình** 0,12 ms; đó không phải upper bound và không có bảo đảm GPU/render frame song song chỉ dựa trên số này. Các bài toán PC, Android, map và buffer được tính **độc lập**, không cộng dồn chi phí giữa các thí nghiệm trừ khi đề yêu cầu rõ.

### Bài tập

1. Tính ngân sách toàn frame cho **60 FPS** và **30 FPS**. Giải thích tại sao không được dành toàn bộ ngân sách đó cho AI.
2. Nếu cả 120 NPC chạy Sense mỗi frame, **tổng CPU trung bình** dành cho lượt Sense là bao nhiêu ms/frame? Nó chiếm bao nhiêu phần trăm ngân sách 60 FPS?
3. Để mỗi NPC được kiểm tra tối đa một lần mỗi **0,2 s** ở 60 FPS, chọn tối thiểu bao nhiêu lượt/frame theo mô hình round-robin? Tính chi phí trung bình/frame.
4. Nếu Android chỉ chạy 30 FPS nhưng vẫn giữ quota PC, sau bao lâu (ms) mỗi NPC được cập nhật? Có đạt 200 ms không? Nếu không, cần bao nhiêu checks/frame và chi phí trung bình là bao nhiêu?
5. Với chi phí bất thường một lượt Sense tốn **2,3 ms** dù budget đặt 1,5 ms, scheduler có thể **dừng lời gọi ấy giữa chừng** không? Nêu cách giảm rủi ro.
6. Nếu trong vùng có 24 Collider nhưng `NearbyThreatProbe` chỉ cấp buffer 16, có được khẳng định `closest` luôn là collider gần nhất không? Cần làm gì khi `mayBeTruncated=true`?
7. Tổng thời gian thuần để tính toàn bộ **8.192 ô** nếu làm một lần là bao nhiêu ms? Với quota **128 ô/frame**, cần bao nhiêu frame và bao nhiêu giây ở 60 FPS, **bỏ qua budget stop và overhead**?
8. Mô tả cách xử lý một phát súng trong lúc enemy Sense đang chờ quota. Vì sao raycast xác nhận hit không nên chờ vòng 200 ms?
9. Thiết kế thí nghiệm A/B trên **player build**: so mức p95/p99 frame time, `AI.PerceptionBudget`, GC.Alloc, số checks/frame, worst-case sample age và gameplay reaction.
10. Nêu ít nhất **tám test** gồm NPC spawn/despawn, FPS drop, physics FixedUpdate, raycast bị tường chặn, buffer full, coroutine cancel, pause, Job completion và Android thermal throttling.

### Gợi ý tự đối chiếu

- `B_{60} ≈ 16,67 ms/frame` và `B_{30}≈33,33 ms/frame`, bao gồm toàn bộ công việc render/gameplay/physics/present theo kiến trúc thực tế.
- Chạy hết 120 NPC: `120 × 0,12 = 14,4 ms/frame`, chiếm khoảng `14,4/16,67 ×100 ≈ 86,4%` ngân sách 60 FPS chỉ tính lượt Sense trong mô hình giả định.
- 60 FPS và 200 ms: `60 × 0,2 = 12 frame`; `k = ceil(120/12) = 10` check/frame; chi phí `10 × 0,12 = 1,2 ms/frame`, dưới soft budget 1,5 ms khi chi phí đủ đều.
- 30 FPS giữ quota 10: mỗi vòng `120/10=12 frame`, tương đương `12/30=0,4 s=400 ms`; **không đạt deadline**. Muốn 200 ms ở 30 FPS cần `k=ceil(120/(30×0,2))=20`, trung bình `20×0,12=2,4 ms/frame`, vượt soft budget 1,5 ms: phải giảm số agent, chi phí hoặc điều chỉnh thiết kế.
- Một query đơn lẻ **2,3 ms** có thể vượt budget mềm **1,5 ms**; vòng scheduler không ngắt được lệnh đồng bộ đang chạy.
- Buffer 16 trong vùng 24 Collider **có thể thiếu kết quả**; không biết nearest tuyệt đối. Dùng flag overflow, mở buffer hoặc spatial strategy được kiểm thử.
- Tính grid một lần: `8.192×0,005 = 40,96 ms`. Quota 128: `8.192/128 = 64 frame`, ở 60 FPS khoảng `64/60≈1,067 s` (nếu tính frame thực thi đầu ngay khi gọi, thời điểm hoàn tất theo wall-clock còn tùy player loop). Chi phí trung bình mỗi chunk `128×0,005=0,64 ms`, chưa tính overhead.
- Đạn/hit critical cần xác nhận theo event lúc phát bắn hoặc physics step có hợp đồng rõ; perception cache chỉ hỗ trợ quyết định AI và không thay hit validation.
- A/B phải dùng **cùng target device, scene, target count, camera path, timestep và build quality**, báo cả CPU time lẫn độ trễ. Không coi p99 giảm là thành công nếu AI hành xử sai hoặc mất tương tác.

## 15. Checklist trước khi áp dụng scheduler vào dự án thật

- [ ] Có baseline CPU Main/Render/Physics, p50/p95/p99 và target FPS trên PC/Android.
- [ ] Biết hệ nào thực sự CPU-bound; không tối ưu AI khi GPU/VSync mới là giới hạn chính.
- [ ] Phân loại critical events và soft-deadline tasks; không trì hoãn hit validation/collision quan trọng.
- [ ] Tính `N/(fL)` ở FPS **thực tế tối thiểu**, không chỉ ở target PC.
- [ ] Scheduler có quota số lượng, soft budget thời gian và fairness; hiểu một task có thể vượt budget.
- [ ] Không tạo bão `InvokeRepeating` cùng pha hoặc tích lũy backlog rồi xử lý tất cả một frame.
- [ ] Tránh `FindObjectOfType`/GetComponent lặp không cần thiết; dependency được gán/cache có vòng đời rõ.
- [ ] Physics queries có distance/FOV/layer filters; phù hợp 2D/3D và trigger policy.
- [ ] Buffer nonalloc có cơ chế phát hiện **đầy/truncated**, không phụ thuộc thứ tự kết quả.
- [ ] Có quy tắc invalidate perception cache khi target/door/scene thay đổi.
- [ ] FixedUpdate/Physics simulation không bị thay bằng scheduler Update tùy tiện; kiểm physics sync/timestep.
- [ ] Coroutine chia đủ nhỏ, chỉ publish khi hoàn tất; hỗ trợ cancel/generation khi scene đổi.
- [ ] Phân biệt coroutine với thread thực; không gọi UnityEngine scene/Physics APIs từ Task worker.
- [ ] Jobs/NativeArray có owner/dependencies và `Complete` đúng thời điểm, không block main vô tình.
- [ ] Có priority/LOD cho AI quan trọng, phòng starvation cho tier thấp.
- [ ] Có telemetry số task/frame, worst sample age, overrun, GC.Alloc và thời gian hoàn thành.
- [ ] Đã test pooling/spawn/despawn, pause, teleport, FPS drop, buffer full và thiết bị Android yếu.
- [ ] Đã đo cả hiệu năng **và chất lượng gameplay** sau tối ưu; có đường rollback nếu thay đổi không đạt.

**Ghi nhớ:** Phân bổ AI, truy vấn vật lý và công việc nền qua nhiều frame là bài toán **ngân sách CPU kết hợp độ tươi dữ liệu**. Dùng scheduler để giãn những phép tính **không khẩn cấp**, giảm số physics queries trước khi tối ưu từng query, dùng coroutine để chia công việc **vẫn ở main thread**, và chỉ chuyển dữ liệu thuần sang Jobs/Task khi đủ lợi ích. Mọi thay đổi phải được chứng minh bằng **Profiler + deadline/latency tests trên thiết bị đích**, không chỉ FPS trung bình.

## Tài liệu tham khảo chính thức

- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): ghi/đọc CPU Timeline và phân tích hiệu năng.
- [Unity Manual — CPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerCPU.html): Main/Render/Worker threads, samples và GC.
- [Unity Scripting API — ProfilerMarker](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerMarker.html): gắn marker trong C#.
- [Unity Manual — Event functions: order of execution](https://docs.unity3d.com/Manual/ExecutionOrder.html): Update/FixedUpdate và thứ tự lifecycle.
- [Unity Manual — Coroutines](https://docs.unity3d.com/Manual/Coroutines.html): ý nghĩa yield, lifecycle và giới hạn main thread.
- [Unity Scripting API — Physics.Raycast](https://docs.unity3d.com/ScriptReference/Physics.Raycast.html): raycast 3D, layer mask và trigger policy.
- [Unity Scripting API — Physics.OverlapSphereNonAlloc](https://docs.unity3d.com/ScriptReference/Physics.OverlapSphereNonAlloc.html): truy vấn mảng kết quả do caller quản lý.
- [Unity Scripting API — Physics.SyncTransforms](https://docs.unity3d.com/ScriptReference/Physics.SyncTransforms.html): đồng bộ thay đổi Transform với physics.
- [Unity Scripting API — Time.fixedDeltaTime](https://docs.unity3d.com/ScriptReference/Time-fixedDeltaTime.html): chu kỳ fixed-step.
- [Unity Manual — Job System](https://docs.unity3d.com/Manual/JobSystem.html): lịch job, phụ thuộc dữ liệu và worker threads.
- [Unity Scripting API — RaycastCommand](https://docs.unity3d.com/ScriptReference/RaycastCommand.html): batch physics queries qua Job System.
- [Unity Burst package manual](https://docs.unity3d.com/Packages/com.unity.burst@1.8/manual/index.html): biên dịch tối ưu cho job/data-oriented code.
- [Unity Manual — Optimizing garbage collection](https://docs.unity3d.com/Manual/performance-garbage-collection-best-practices.html): giảm cấp phát C# trong hot path.
- [Unity Manual — Mobile optimization](https://docs.unity3d.com/Manual/MobileOptimizationPracticalScriptingOptimizations.html): cân nhắc CPU/bộ nhớ trên mobile.

> Tên Profiler markers, API physics NonAlloc và các tùy chọn Job/Burst khác nhau theo Unity Editor/package version. Trước khi áp dụng trong game thật, đối chiếu **tài liệu đúng phiên bản đang sử dụng**, kiểm worst-case độ trễ AI và xác minh kết quả trên player build PC/Android hoặc nền tảng phát hành.
