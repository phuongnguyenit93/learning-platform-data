# Giảm công việc lặp trong Update và tổ chức nhịp cập nhật trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, tối ưu CPU không chỉ là viết một phép tính nhanh hơn. Khi phát triển game bằng Unity — từ scene, GameObject, prefab, C# và `MonoBehaviour` đến vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm thử trên thiết bị đích — bạn phải quyết định **việc gì cần chạy vào mỗi frame, việc gì chỉ cần chạy khi có sự kiện và việc gì có thể trì hoãn một khoảng ngắn**.

Hãy tưởng tượng một arena 3D có **900 enemy**. Mỗi enemy gọi `Update()` để tìm khoảng cách tới người chơi, cập nhật trạng thái nhận biết và tìm lại các reference. Chỉ riêng số lần kiểm tra đã có thể rất lớn, ngay cả khi player đứng yên và không có enemy nào đủ gần để thay đổi trạng thái.

Bài thuộc chương **Tối ưu CPU**, tập trung vào cách **giảm công việc lặp trong Update và tổ chức nhịp cập nhật**. Sau khi học, bạn có thể:

1. Phân biệt giới hạn thời gian frame, CPU main thread và nguyên nhân gây spike.
2. Phân loại tác vụ theo tần suất: mỗi frame, mỗi bước vật lý, theo sự kiện, định kỳ hoặc theo lô.
3. Đo bằng Unity Profiler để xác nhận **mã nào thực sự tốn CPU**, thay vì tối ưu theo cảm giác.
4. Chuyển cập nhật UI và trạng thái không cần polling sang **event-driven**.
5. Viết cảm biến khoảng cách có **nhịp kiểm tra riêng và thời điểm lệch pha**.
6. Xây một **round-robin scheduler** giới hạn số NPC được kiểm tra mỗi frame.
7. Tính ngân sách, độ trễ phát hiện và đánh đổi giữa hiệu năng với phản hồi gameplay.
8. Quản lý vòng đời đăng ký/hủy đăng ký, pause, scene load, pooling và dữ liệu đã cũ.
9. Kiểm thử trong Editor và trên player build, dùng CPU Profiler, marker và số liệu frame time.

## 1. Ngân sách frame và câu hỏi cần tối ưu

Ở tốc độ mục tiêu **60 FPS**, một frame kéo dài trung bình:

\[
T_{60} = \frac{1000}{60} \approx 16{,}67\ \text{ms}
\]

Ở **30 FPS**:

\[
T_{30} = \frac{1000}{30} \approx 33{,}33\ \text{ms}
\]

Đó là **ngân sách thời gian cho toàn frame**, không phải ngân sách dành trọn cho script C#. Render submission, physics, animation, UI, audio, asset loading, GPU và đồng bộ giữa các hệ vẫn phải chia sẻ tài nguyên/thời gian. Một script tốn 4 ms chưa chứng minh FPS bị giới hạn bởi CPU nếu GPU đang tốn 25 ms/frame; cũng không nên cộng thô thời gian của các thread chạy song song để so với 16,67 ms.

### Ba dạng chi phí cần phân biệt

| Dạng | Dấu hiệu | Ví dụ |
| --- | --- | --- |
| **Công việc lặp đều** | CPU main thread cao liên tục, `ScriptRunBehaviourUpdate` đáng kể | Hàng trăm enemy quét mục tiêu mỗi frame |
| **Spike theo sự kiện** | Frame thỉnh thoảng nhảy từ 12 lên 80 ms | 500 NPC cùng chạy tìm đường khi cảnh báo |
| **Allocation/GC** | `GC.Alloc` lặp và có các khoảng thu gom bộ nhớ | Tạo list/string/LINQ mỗi `Update` |

Một kỹ thuật có thể giảm chi phí trung bình nhưng lại tạo **spike**. Ví dụ chuyển 900 phép kiểm tra từ mỗi frame sang `InvokeRepeating` cùng chu kỳ 0,3 s mà tất cả bắt đầu cùng thời điểm: CPU ít việc hơn tính theo giây, nhưng cứ 0,3 s lại có một frame làm cùng lúc 900 lần.

**Mục tiêu đúng:** giảm tổng công việc **và** phân phối công việc trong thời gian, trong khi giữ được độ trễ phản hồi gameplay đã cam kết.

## 2. Không phải mọi Update đều sai

`Update()` được Unity gọi theo nhịp frame đối với `MonoBehaviour` đang hoạt động theo vòng đời. Bản thân phương thức này là nơi thích hợp để thực hiện nhiều hành vi; vấn đề là đưa **công việc không cần thiết** vào đó.

### Ma trận chọn nơi cập nhật

| Công việc | Nhịp thích hợp thường gặp | Lý do |
| --- | --- | --- |
| Đọc input nhấn nút/click | Theo frame hoặc hệ callback của Input System | Không muốn bỏ lỡ cạnh nhấn |
| Di chuyển visual không dùng physics | `Update` với `Time.deltaTime` | Hình ảnh cập nhật theo frame |
| Tác động lực/di chuyển Rigidbody theo physics | `FixedUpdate` hoặc cơ chế physics phù hợp | Đồng bộ bước mô phỏng |
| Camera bám object sau khi object di chuyển | `LateUpdate` hoặc camera controller tương ứng | Dùng pose mới nhất của target |
| Health bar khi HP đổi | **Event** | HP không đổi mỗi frame |
| Kiểm tra enemy ở gần player | **Định kỳ** hoặc event/trigger phù hợp | Không phải lúc nào cũng cần phản ứng từng frame |
| Tìm đường mới cho AI | Theo thay đổi đích, timeout, trạng thái | Tránh tính lại đường khi không cần |
| Quét hàng nghìn object để phân nhóm | **Time slicing / batch** | Không cần hoàn thành trong một frame |
| Hạn chế spawn khi quota đầy | Event khi số active đổi, hoặc nhịp kiểm tra | Không cần đếm lại toàn bộ scene mỗi frame |
| Nhạc nền theo trạng thái combat | Event khi state đổi | Không gọi `Play` mỗi frame |
| Đếm thời gian skill cooldown | Có thể cần logic theo thời gian; UI hiển thị theo nhịp phù hợp | Không đồng nhất gameplay timing và tốc độ refresh nhãn |

**Cấm mọi `Update`** hoặc chuyển tất cả sang coroutine không phải tối ưu. Một phép tính rất rẻ cần phản hồi tức thì có thể hoàn toàn hợp lý ở mỗi frame. Ngược lại, `FixedUpdate` **không phải phiên bản Update rẻ hơn**: khi cần bù bước vật lý, nó có thể chạy nhiều lần trong một frame hiển thị.

### Hỏi bốn câu trước khi thay code

1. **Tín hiệu thay đổi do đâu?** Event đã có sẵn hay chỉ biết bằng polling?
2. **Độ trễ chấp nhận được?** 0 ms theo frame, 100 ms, 250 ms hay 1 giây?
3. **Bao nhiêu object làm cùng việc?** 3 camera controllers hay 900 enemy?
4. **Nếu không cập nhật đúng lúc, hậu quả là gì?** Chỉ animation khác một chút hay nhân vật bị trúng đòn sai?

Từ đó chọn chiến lược cập nhật, thay vì thấy `Update` là lập tức xóa.

## 3. Đo trước: thiết lập baseline bằng Unity Profiler

Tạo một cảnh test giống điều kiện sản phẩm: cùng số NPC, camera, quality level, AI state và asset. **Đừng tối ưu khi chưa biết điểm nghẽn.**

### Bắt đầu với CPU Profiler

1. Mở **Window > Analysis > Profiler** (đường menu có thể thay đổi theo Unity version).
2. Chọn **CPU Usage**, xem cả **Timeline** và **Hierarchy**.
3. Tìm khoảng thời gian liên quan `PlayerLoop`, `Update.ScriptRunBehaviourUpdate`, các nhóm `BehaviourUpdate`, physics, animation, render submission, UI và GC.
4. Chụp baseline trong nhiều giây, ghi **median, p95/p99 frame time và spike**, không chỉ FPS một frame.
5. Thử **Profile Editor** để khoanh vùng ban đầu rồi kiểm chứng bằng **Development Player** có Profiler kết nối khi phù hợp.
6. Đo lại trên **thiết bị đích**, bởi CPU, GPU, cấu hình IL2CPP/Mono, hiệu năng nhiệt và graphics API có thể khác.

Tên marker/nhóm xuất hiện trong Profiler tùy Unity version, backend và package. **Không gán toàn bộ CPU frame time cho Update** chỉ vì dòng `PlayerLoop` lớn.

### Deep Profile và quy tắc A/B

- **Deep Profile** hữu ích để điều tra sâu nhưng có overhead lớn; không dùng số đo của nó làm thành tích tối ưu cuối cùng.
- Ghi cùng điều kiện camera, enemy count, nhịp spawn, target movement và thời gian làm nóng (warm-up).
- Thay **một nhóm nguyên nhân**: trước hết bỏ truy vấn mỗi frame, giữ AI và hiệu ứng khác không đổi.
- Nếu giảm CPU 2 ms nhưng gây phản hồi AI trễ đến 1 giây trong cận chiến, đó chưa phải tối ưu đạt yêu cầu.
- Nếu giảm Update CPU nhưng `GC.Alloc` tăng vì một scheduler tạo list mỗi lần chạy, cần xem lại lợi ích ròng.

### ProfilerMarker cho khối code

Ví dụ một đoạn đo bằng `Unity.Profiling` trong các phiên bản Unity có API này:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class SenseProfilerExample : MonoBehaviour
{
    private static readonly ProfilerMarker SenseMarker =
        new ProfilerMarker("GAME_UNITY.EnemySense");

    private void Update()
    {
        using (SenseMarker.Auto())
        {
            // Đặt công việc đang kiểm tra tại đây.
            // Ví dụ thật cần có target và logic hợp lệ.
        }
    }
}
```

`ProfilerMarker` giúp nhìn một vùng code của mình trong CPU Profiler, nhưng **mẫu trên chưa có workload**, không phải phép đo chứng minh điều gì. Đặt marker quanh thuật toán thực tế, không tạo marker mới mỗi frame. Khi instrumentation hiện diện, kiểm tra overhead ở build tối ưu.

## 4. Loại bỏ polling không cần thiết bằng sự kiện

Giả sử một HUD chạy:

```csharp
private void Update()
{
    healthText.text = playerHealth.Current.ToString();
}
```

Mỗi frame, đoạn này đọc health, chuyển số thành chuỗi và gán lại text — kể cả khi người chơi **không mất máu trong 30 giây**. Việc gán text có thể kéo theo tính toán layout/mesh của UI tùy hệ và điều kiện; nó cũng khó mở rộng nếu hàng chục control làm tương tự.

### Chuyển sang event-driven

Đặt thay đổi trạng thái tại **một điểm duy nhất**. `PlayerHealthState` phát sự kiện khi giá trị thực sự đổi:

```csharp
using System;
using UnityEngine;

public sealed class PlayerHealthState : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public event Action<int, int> HealthChanged;

    private int currentHealth;

    public int Current => currentHealth;
    public int Maximum => maxHealth;

    private void Awake()
    {
        currentHealth = Mathf.Max(1, maxHealth);
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0) return;

        int next = Mathf.Max(0, currentHealth - amount);
        if (next == currentHealth) return;

        currentHealth = next;
        HealthChanged?.Invoke(currentHealth, maxHealth);
    }
}
```

`HealthLabelPresenter` subscribe và cập nhật **một lần ngay khi mở**, sau đó chỉ cập nhật khi nhận event:

```csharp
using TMPro;
using UnityEngine;

public sealed class HealthLabelPresenter : MonoBehaviour
{
    [SerializeField] private PlayerHealthState health;
    [SerializeField] private TMP_Text label;

    private void OnEnable()
    {
        if (health == null || label == null)
        {
            Debug.LogError(
                "HealthLabelPresenter lacks references.", this);
            return;
        }

        health.HealthChanged += OnHealthChanged;
        OnHealthChanged(health.Current, health.Maximum);
    }

    private void OnDisable()
    {
        if (health != null)
            health.HealthChanged -= OnHealthChanged;
    }

    private void OnHealthChanged(int current, int maximum)
    {
        if (label != null)
            label.text = current + " / " + maximum;
    }
}
```

Vì presenter cập nhật từ event, **không cần `Update`** để hiển thị số máu. Phần `OnEnable` đồng bộ ngay lập tức giúp UI hiển thị đúng kể cả khi sự kiện health được phát **trước khi view subscribe**.

**Vòng đời phải rõ:** nếu player thay đổi khi load scene, object `health` cũ có thể bị Destroy. Controller cần unsubscribe reference cũ và subscribe vào `PlayerHealthState` của player mới; chỉ gắn một reference Inspector cố định không đủ cho mọi trò chơi có respawn. Và đừng dùng event để phát mỗi frame nếu bản thân nguồn phát vẫn polling không cần thiết.

### Phân biệt UI phản hồi với gameplay logic

Một health bar nên cập nhật theo event. Nhưng khi nhân vật bị trúng đòn, **damage phải được xử lý ngay** tại thời điểm hit theo luật gameplay. Không trì hoãn damage chỉ để thanh máu cập nhật 5 lần/giây.

## 5. Định lượng lợi ích khi giảm nhịp kiểm tra

Giả sử **900 enemy**, game chạy **60 FPS**. Mỗi enemy kiểm tra khoảng cách tới player trong mỗi `Update`:

\[
N_{\mathrm{calls/sec}} = 900\times60 = 54\,000
\]

Nếu kiểm tra **mỗi 0,3 giây**, số lần lý tưởng:

\[
N_{\mathrm{calls/sec}}\approx\frac{900}{0{,}3}=3\,000
\]

Số lời gọi giảm khoảng:

\[
\frac{54\,000}{3\,000}=18\ \text{lần}
\]

Nhưng **18 lần ít lời gọi không bảo đảm CPU nhanh hơn đúng 18 lần**. Có overhead scheduler, các API khác, CPU cache và chi phí thật của từng phép kiểm tra.

### Mô hình chi phí giả định

Giả sử (chỉ để luyện tính toán) mỗi lần đánh giá tốn **0,025 ms** CPU:

| Phương án | Calls/s | Tổng ms CPU/s (ước lượng) | Tương đương ms CPU/frame ở 60 FPS |
| --- | ---: | ---: | ---: |
| 900 enemy × mỗi frame | 54.000 | 1.350 | 22,5 |
| 900 enemy / 0,3 s | 3.000 | 75 | 1,25 |
| Scheduler 48 lượt/frame | 2.880 | 72 | 1,2 |

Con số 0,025 ms **không đại diện cho mọi phép `Vector3.sqrMagnitude`**; một phép trừ vector đơn giản thường rẻ hơn rất nhiều. Nó chỉ minh họa một **kiểm tra tổng hợp có thể có raycast, lọc mục tiêu hoặc xử lý trạng thái**. Muốn dùng con số cho dự án thật, hãy đo marker đúng tác vụ trên thiết bị.

### Vấn đề độ trễ

Với mỗi enemy kiểm tra 0,3 giây một lần, trường hợp xấu nhất player vừa đi vào phạm vi ngay sau một lần quét: phát hiện có thể chậm **gần 0,3 giây** (chưa tính lịch frame/spike). Điều này có thể chấp nhận cho NPC đứng xa, nhưng không phù hợp với hit detection, phản đòn cực nhanh hoặc telegraph cần chính xác theo frame.

**Tối ưu bằng giảm tần suất là đánh đổi có kiểm soát**, không phải phép biến đổi giữ nguyên mọi hành vi.

## 6. Cách thứ nhất: mỗi NPC tự giãn nhịp và lệch pha

Một bước cải tiến đơn giản là giữ `Update` rất nhẹ, chỉ thực hiện tác vụ khi đến hạn. Để tránh 900 object cùng quét ở một frame, cho mỗi instance **thời điểm khởi đầu lệch pha**.

Tạo `PeriodicTargetSensor.cs`:

```csharp
using System;
using UnityEngine;

public sealed class PeriodicTargetSensor : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0.05f)]
    private float checkInterval = 0.3f;
    [SerializeField, Min(0f)]
    private float detectionRadius = 12f;

    public event Action<bool> InRangeChanged;

    private Transform cachedTransform;
    private float nextCheckAt;
    private bool hasSample;
    private bool isInRange;

    private void Awake()
    {
        cachedTransform = transform;
    }

    private void OnEnable()
    {
        hasSample = false;
        isInRange = false;

        // Tránh tất cả sensor chạy cùng một frame đầu.
        float offset = UnityEngine.Random.Range(
            0f, checkInterval);

        nextCheckAt = Time.time + offset;
    }

    private void Update()
    {
        if (Time.time < nextCheckAt)
            return;

        nextCheckAt = Time.time + checkInterval;
        Poll();
    }

    private void Poll()
    {
        bool detected = false;

        if (target != null)
        {
            Vector3 offset =
                target.position - cachedTransform.position;

            float radiusSquared =
                detectionRadius * detectionRadius;

            detected =
                offset.sqrMagnitude <= radiusSquared;
        }

        if (!hasSample || detected != isInRange)
        {
            hasSample = true;
            isInRange = detected;
            InRangeChanged?.Invoke(detected);
        }
    }

    private void OnDisable()
    {
        // Lần bật tiếp theo cần đo lại trạng thái.
        hasSample = false;
        // Chủ sở hữu AI cần chủ động dọn state khi disable.
    }

    private void OnValidate()
    {
        checkInterval =
            Mathf.Max(0.05f, checkInterval);
        detectionRadius =
            Mathf.Max(0f, detectionRadius);
    }
}
```

### Ý nghĩa từng quyết định

- `Time.time` là **đồng hồ scaled**. Nếu game pause bằng `Time.timeScale=0`, deadline không tiếp tục tăng; trong trường hợp đó việc quét nhận biết player cũng tạm ngưng. Đây là **policy gameplay**, không phải tác dụng phụ luôn mong muốn.
- `Random.Range(0, checkInterval)` chỉ được gọi lúc bật để phân tán lần quét đầu tiên. Sự phân bố là ngẫu nhiên nên **không bảo đảm chính xác mỗi frame có cùng số NPC**.
- `nextCheckAt = Time.time + checkInterval` tránh “đuổi theo” hàng chục lần quét bị lỡ sau một frame lag; đổi lại lịch có **drift nhỏ** theo thời điểm thực hiện. Nếu tác vụ là mô phỏng cần tính đủ bước đã bỏ, phải dùng chiến lược khác.
- `offset.sqrMagnitude <= radius²` so khoảng cách mà **không cần căn bậc hai** của `Vector3.Distance`. Với tác vụ đơn thuần so ngưỡng, kết quả logic tương đương trong sai số dấu phẩy động.
- `InRangeChanged` chỉ phát khi trạng thái đổi **hoặc lần đo đầu tiên**, tránh spam logic AI/UI mỗi frame.
- Script vẫn có **một callback Update trên mỗi NPC** dù phần lớn lượt chỉ check deadline. Khi số lượng rất lớn, một scheduler tập trung có thể phù hợp hơn.

### Khi nào cách này đủ?

Với vài chục đến vài trăm NPC và truy vấn nhẹ, giải pháp theo từng object có ưu điểm: **đơn giản, dễ đọc và phân quyền rõ**. Kiểm tra Profiler trước khi thêm kiến trúc manager. Nếu các sự kiện spawn đồng loạt vẫn tạo spike, có thể dùng vòng phân phối kiểm tra tập trung ở mục 7.

### Những điều mẫu không làm

- Nó **không** kiểm tra line of sight, vật cản, đội, stealth hoặc visibility camera. Đó là các bước khác nếu AI cần.
- Nó chỉ phát sự kiện thay đổi; **AI owner phải dọn target/threat** khi NPC disable/pooled. Trạng thái cũ không tự biến mất trong mọi hệ khác.
- Nếu `target` bị thay thế (respawn), cần một hệ cấp reference mới; không dùng `GameObject.Find` trong mỗi lần Poll.
- Vì cảm biến dùng bán kính sphere 3D, các game top-down muốn bỏ qua trục Y nên tự định nghĩa metric phù hợp.

## 7. Cách thứ hai: Round-robin scheduler giới hạn công việc mỗi frame

Nếu có hàng trăm hoặc hàng nghìn NPC, bạn có thể **chuyển việc quyết định ai được quét từ 900 Update riêng sang một Update của scheduler**. Mỗi frame chỉ xử lý tối đa `maxChecksPerFrame` cảm biến theo vòng tròn.

```text
Frame 1:   Sensor 0..47       (48 lượt)
Frame 2:   Sensor 48..95      (48 lượt)
...
Frame 19:  Phần còn lại và quay về đầu
Frame 20:  Tiếp tục từ vị trí hiện tại
```

Điểm quan trọng là **phân bổ công việc đều hơn**. Không còn frame nào bất ngờ nhận cả 900 lượt quét chỉ vì các timer cùng chạm ngưỡng.

### 7.1. Scheduler

Tạo `RoundRobinSenseScheduler.cs`:

```csharp
using System.Collections.Generic;
using UnityEngine;
using Unity.Profiling;

public sealed class RoundRobinSenseScheduler : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(1)]
    private int maxChecksPerFrame = 48;

    private readonly List<ScheduledTargetSensor> sensors =
        new List<ScheduledTargetSensor>();

    private int cursor;

    private static readonly ProfilerMarker ScanMarker =
        new ProfilerMarker("GAME_UNITY.SenseScheduler");

    public void Register(ScheduledTargetSensor sensor)
    {
        if (sensor == null || sensors.Contains(sensor))
            return;

        // Contains là O(N), nhưng chỉ ở thời điểm đăng ký,
        // không chạy cho mọi sensor ở mỗi frame.
        sensors.Add(sensor);
    }

    public void Unregister(ScheduledTargetSensor sensor)
    {
        int index = sensors.IndexOf(sensor);
        if (index < 0)
            return;

        sensors.RemoveAt(index);

        // Giữ vị trí quét hợp lệ khi danh sách thay đổi.
        if (index < cursor)
            cursor--;

        if (cursor >= sensors.Count)
            cursor = 0;
    }

    private void Update()
    {
        // Chính sách mẫu: pause theo scaled gameplay time.
        if (Time.timeScale == 0f ||
            target == null || sensors.Count == 0)
            return;

        using (ScanMarker.Auto())
        {
            Vector3 targetPosition = target.position;

            int work = Mathf.Min(
                maxChecksPerFrame, sensors.Count);

            for (int i = 0; i < work; i++)
            {
                if (sensors.Count == 0)
                    break;

                if (cursor >= sensors.Count)
                    cursor = 0;

                ScheduledTargetSensor sensor =
                    sensors[cursor];

                // Tăng trước khi callback có thể unregister.
                cursor++;

                if (sensor != null && sensor.isActiveAndEnabled)
                    sensor.ScheduledPoll(targetPosition);
            }
        }
    }

    private void OnDisable()
    {
        // Owner của hệ phải thiết lập lại/đăng ký sensor
        // khi scheduler được bật lại sau scene transition.
    }

    private void OnValidate()
    {
        maxChecksPerFrame =
            Mathf.Max(1, maxChecksPerFrame);
    }
}
```

**Lưu ý về đăng ký lúc đang scan:** mẫu có xử lý trường hợp một sensor tự unregister trong callback, nhưng **không phải một collection scheduler tổng quát chống mọi chỉnh sửa đồng thời**. Nếu hệ gameplay có thể thêm/xóa nhiều cảm biến trong một callback, hãy **defer registration/unregistration** đến sau vòng scan hoặc dùng cấu trúc có hợp đồng mutation rõ ràng. Mã mẫu giả định mọi thao tác diễn ra trên Unity main thread.

### 7.2. Cảm biến không có Update

Tạo `ScheduledTargetSensor.cs`:

```csharp
using System;
using UnityEngine;

public sealed class ScheduledTargetSensor : MonoBehaviour
{
    [SerializeField]
    private RoundRobinSenseScheduler scheduler;

    [SerializeField, Min(0f)]
    private float detectionRadius = 12f;

    public event Action<ScheduledTargetSensor, bool>
        ProximityChanged;

    private Transform cachedTransform;
    private bool hasSample;
    private bool isInRange;

    private void Awake()
    {
        cachedTransform = transform;
    }

    private void OnEnable()
    {
        hasSample = false;
        isInRange = false;

        if (scheduler == null)
        {
            Debug.LogError(
                "ScheduledTargetSensor requires scheduler.",
                this);
            enabled = false;
            return;
        }

        scheduler.Register(this);
    }

    private void OnDisable()
    {
        if (scheduler != null)
            scheduler.Unregister(this);

        hasSample = false;
        // Các listener phải nhận tín hiệu despawn/reset
        // từ owner nếu gameplay đang giữ threat state.
    }

    public void ScheduledPoll(Vector3 targetPosition)
    {
        if (!isActiveAndEnabled)
            return;

        Vector3 offset =
            targetPosition - cachedTransform.position;

        bool detected =
            offset.sqrMagnitude <=
            detectionRadius * detectionRadius;

        if (!hasSample || detected != isInRange)
        {
            hasSample = true;
            isInRange = detected;
            ProximityChanged?.Invoke(this, detected);
        }
    }

    private void OnValidate()
    {
        detectionRadius =
            Mathf.Max(0f, detectionRadius);
    }
}
```

### Cách thiết lập

1. Tạo `SenseScheduler` trong scene, gắn `RoundRobinSenseScheduler`.
2. Gán `Target` là Transform của player hiện hành. Khi player respawn hoặc đổi scene, hệ quản lý player phải cấp lại reference; đừng tìm bằng tên mỗi frame.
3. Với mỗi enemy prefab, thêm `ScheduledTargetSensor`, gán scheduler hiện hành và bán kính.
4. AI controller subscribe `ProximityChanged` trong `OnEnable`, unsubscribe trong `OnDisable`. Khi enemy despawn, AI owner cần xóa trạng thái nhận biết cũ.
5. Đặt `maxChecksPerFrame=48` để kiểm thử đầu tiên; không xem giá trị này là preset hiệu năng chung.
6. Tạo nhiều enemy, đo số lần `GAME_UNITY.SenseScheduler` chạy và thời gian CPU. So với bản `PeriodicTargetSensor` và bản mỗi-frame.
7. Kiểm tra spawn/despawn hàng loạt, chuyển scene và scheduler được bật/tắt để chắc chắn registry không giữ sensor đã bị hủy.

### Độ trễ của vòng quét

Với **900 sensor** và **48 lượt/frame**:

\[
\left\lceil \frac{900}{48} \right\rceil
=19\ \text{frame}
\]

Ở **60 FPS**, tối đa khoảng:

\[
19\times\frac{1}{60}
\approx0{,}317\ \text{giây}
\]

Đây là **ước lượng chu kỳ duyệt** nếu FPS giữ ổn định, số sensor và budget không đổi. Nếu có spike, frame rate giảm, số NPC tăng hoặc nhiều callback phải chạy lâu, độ trễ theo thời gian thực có thể lớn hơn.

Nếu yêu cầu **mỗi enemy được quét ít nhất mỗi 0,2 s ở 60 FPS**, cần khoảng:

\[
\frac{900}{60\times0{,}2}=75\ \text{lượt/frame}
\]

Tăng lượt/frame có thể làm CPU mỗi frame tăng; chỉ chấp nhận nếu Profiler và gameplay latency đáp ứng. Với mục tiêu trên phần cứng yếu, nên tách **NPC gần/player-critical** khỏi nhóm xa thay vì chỉ tăng quota cho tất cả.

## 8. Thiết kế nhiều nhịp cập nhật theo mức quan trọng

Không phải mọi AI cần tần suất giống nhau.

| Nhóm | Ví dụ | Nhịp tham khảo để **thử nghiệm** | Ghi chú |
| --- | --- | --- | --- |
| **Critical** | Đòn đánh gần player, phản ứng hit, input | Event hoặc mỗi frame/bước physics | Không trì hoãn nếu ảnh hưởng hit fairness |
| **Near** | Enemy cách player 0–10 m | 0,05–0,15 s | Phản hồi nhanh, nhiều cảm biến phụ |
| **Mid** | Enemy 10–30 m | 0,2–0,4 s | Nhận biết/xem lại mục tiêu |
| **Far** | Enemy xa, chỉ ambience AI | 0,5–2 s hoặc ngủ | Có thể giảm nhiều |
| **Inactive/Off-screen** | NPC đang ngủ, chưa spawn | Event hoặc không chạy | Không đồng nghĩa mọi logic game đều tắt |

Những giá trị này chỉ là **điểm bắt đầu tuning**, không phải yêu cầu cố định của Unity. Nếu enemy tấn công bằng projectile tốc độ cao, bán kính và góc nhìn có thể yêu cầu nhịp khác.

### Tránh “đánh giá khoảng cách để quyết định tần suất” mỗi frame

Một nghịch lý phổ biến: muốn giảm sense calls ở NPC xa, nhưng lại tính khoảng cách của **mọi NPC mỗi frame** để chọn Near/Mid/Far. Bạn đã chuyển chi phí từ một chỗ sang chỗ khác.

Có thể dùng:

- Kết quả của một vòng quét chậm hơn để cập nhật tier.
- Trigger volumes/spatial partition để biết vùng player.
- Grid/chunk-based ownership cho các NPC gần.
- Scheduler chung phân nhóm và thay đổi tier khi state đổi.
- Giảm tần suất tier reassignment, ưu tiên các event spawn/teleport/scene change.

**Culling renderer không tự tắt AI.** Một NPC ngoài tầm camera vẫn có thể cần tính gameplay nếu liên quan âm thanh, spawn, nhiệm vụ hoặc mạng. Đừng đồng nhất `Renderer.isVisible == false` với “không cần mọi simulation”.

## 9. Time slicing: chia tác vụ lớn thành nhiều frame

Có những tác vụ không phải quét từng NPC theo chu kỳ mà là **một phép xử lý lớn**: xây bảng tìm kiếm, kiểm tra 10.000 điểm spawn, tính score hàng nghìn vị trí hoặc khởi tạo cấu trúc level.

Thay vì xử lý tất cả ở một `Update`, chia thành nhiều nhóm nhỏ:

```text
Frame N:     Xử lý 0–99
Frame N+1:   Xử lý 100–199
Frame N+2:   Xử lý 200–299
...
Frame N+99:  Hoàn tất mục 9.900–9.999
```

### Coroutine là cách diễn đạt một pipeline nhiều bước

Ví dụ xử lý danh sách `Transform` đã được chuẩn bị:

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public sealed class ChunkedDistanceScan : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private List<Transform> candidates;
    [SerializeField, Min(1)]
    private int itemsPerFrame = 100;
    [SerializeField, Min(0f)]
    private float radius = 10f;

    private Coroutine running;

    public void StartScan()
    {
        if (running != null)
            StopCoroutine(running);

        running = StartCoroutine(ScanInChunks());
    }

    private IEnumerator ScanInChunks()
    {
        if (target == null || candidates == null)
        {
            running = null;
            yield break;
        }

        // Snapshot vì dữ liệu có thể đổi giữa các frame.
        // Allocation một lần cho mỗi yêu cầu scan,
        // không phải allocation mỗi mục/mỗi frame.
        Transform[] snapshot = candidates.ToArray();

        float radiusSquared = radius * radius;
        int processed = 0;
        int inRange = 0;

        for (int i = 0; i < snapshot.Length; i++)
        {
            Transform item = snapshot[i];

            if (item != null && target != null)
            {
                Vector3 d = item.position - target.position;
                if (d.sqrMagnitude <= radiusSquared)
                    inRange++;
            }

            processed++;

            if (processed >= itemsPerFrame)
            {
                processed = 0;
                yield return null; // Tiếp tục ở frame sau.
            }
        }

        Debug.Log(
            "Scan finished; inRange=" + inRange, this);

        running = null;
    }

    private void OnDisable()
    {
        if (running != null)
        {
            StopCoroutine(running);
            running = null;
        }
    }
}
```

**Điểm quan trọng:** `yield return null` đưa công việc sang frame sau, **không chuyển phép tính sang thread khác**. Công việc vẫn chạy trên main thread. Coroutine cũng có overhead và allocation cho iterator, nên không thay `Update` bằng hàng nghìn coroutine chỉ để “tối ưu”.

Mẫu cố ý gọi `candidates.ToArray()` **một lần mỗi lần scan** để cố định số phần tử. Nếu danh sách rất lớn hoặc scan chạy thường xuyên, cần bộ đệm có thể tái sử dụng, snapshot version và policy tránh scan kết quả cũ.

### Khi nào có thể cho kết quả “chưa hoàn tất”?

Nếu cần có tất cả 10.000 kết quả **trước khi bắt đầu trận** thì phải hoàn thành trước điểm sử dụng. Nếu muốn dùng kết quả dần, hãy xác định:

- Có cho phép đọc kết quả từng phần không?
- Nếu đổi scene, ai hủy công việc cũ?
- Nếu player đổi vị trí trong 100 frame quét, kết quả có còn cùng một snapshot world state không?
- Cần kiểm tra `generationId`/version để loại bỏ kết quả cũ khi công việc chạy chồng nhau không?

**Time slicing phù hợp khi độ trễ tổng có thể chấp nhận.** Với các thuật toán cần hoàn thành tức thời hoặc áp dụng một tập trạng thái atomically, phải chọn chiến lược khác.

## 10. FixedUpdate, Time.deltaTime và lựa chọn đồng hồ

Khi tái cấu trúc Update, lỗi gameplay thường xuất hiện do chọn nhầm đồng hồ.

| Đồng hồ/callback | Tính chất | Thường phù hợp |
| --- | --- | --- |
| `Update` | Gần nhịp frame render | Input, animation không physics, điều phối |
| `LateUpdate` | Sau nhiều Update trong vòng frame | Camera follow, điều chỉnh pose sau movement |
| `FixedUpdate` | Theo bước vật lý cố định; 0 hoặc nhiều lần mỗi frame render | Rigidbody forces, physics simulation |
| `Time.deltaTime` | Khoảng thời gian gameplay giữa frame theo scale | Di chuyển dựa trên thời gian trong Update |
| `Time.fixedDeltaTime` | Bước mô phỏng vật lý được cấu hình | Phép tính vật lý theo fixed step |
| `Time.time` | Thời gian gameplay scaled | Các deadline AI ngưng khi pause gameplay |
| `Time.unscaledTime` | Không nhân Time.timeScale | UI, một số lịch khi pause |
| `Time.realtimeSinceStartup` | Clock thời gian thực theo Unity API | Tham khảo chẩn đoán/timeout không theo gameplay |

### Đừng đổi Fixed Timestep chỉ để “tối ưu”

Nếu tăng `Time.fixedDeltaTime`, physics chạy ít lần hơn mỗi giây trong điều kiện thông thường, nhưng:

- Độ chính xác mô phỏng và cảm giác điều khiển có thể đổi.
- Fast-moving objects có nguy cơ bỏ qua va chạm nếu không có cấu hình phù hợp.
- Rigidbody interpolation và camera follow phải kiểm tra lại.
- Một frame render có thể có 0, 1 hoặc nhiều fixed steps; spike physics vẫn có thể xảy ra.

**Nơi tính damage, physics contacts và Rigidbody motion phải đúng nghĩa mô phỏng.** Tác vụ nhận biết AI có thể chậm hơn, nhưng không nên trì hoãn collision resolution để giảm số lần gọi `Update`.

### Pause phải có chủ đích

- Với `Time.timeScale=0`, các deadline dựa `Time.time` không tăng; scheduler theo frame như ví dụ mục 7 phải chủ động kiểm tra pause.
- Nếu menu UI vẫn cần cập nhật timer trong pause, sử dụng **unscaled** clock cho đúng tác vụ.
- `WaitForSeconds` phụ thuộc scaled time; `WaitForSecondsRealtime` có hành vi unscaled. Dùng cái nào tùy UX.
- `InvokeRepeating` và nhiều cơ chế lịch theo thời gian của Unity chịu Time.timeScale; kiểm tra phiên bản/API trước khi sử dụng trong gameplay nhạy cảm.
- **Application focus / OS suspend** khác pause bằng Time.timeScale; thời gian khi app quay lại có thể tạo khoảng cách lớn, cần policy không “bù” hàng nghìn lượt kiểm tra vô nghĩa.

## 11. Cache, cấp phát bộ nhớ và những anti-pattern phổ biến

Giảm tần suất thường là thay đổi lớn nhất, nhưng mỗi lần kiểm tra cũng cần tránh công việc thừa.

| Anti-pattern | Hệ quả | Thay thế có kiểm chứng |
| --- | --- | --- |
| `Find...` object/player mỗi `Update` | Duyệt scene hoặc phụ thuộc cơ chế tìm kiếm | Inject/cached reference, cập nhật khi respawn |
| `GetComponent` lặp trong vòng hot path | Lookup component không cần thiết | Cache trong Awake/Initialize |
| `Vector3.Distance` khi chỉ so bán kính | Có thể cần căn bậc hai | `sqrMagnitude` và ngưỡng bình phương |
| `Physics.OverlapSphere` tạo mảng mỗi lần scan | Allocation và có thể kích GC | `OverlapSphereNonAlloc` với buffer và xử lý overflow |
| `new List<>` mỗi frame | Allocation lặp, dễ gây GC | Reuse/clear buffer theo ownership |
| LINQ/closure trong đường nóng | Có thể tạo iterator/delegate/boxing tùy pattern | Vòng `for`/lookup rõ ràng khi profiler xác nhận |
| Gán `Text.text` mỗi frame dù không đổi | Có thể kích hoạt UI mesh/layout rebuild | Chỉ cập nhật theo event |
| String interpolation trong log mỗi frame | Tạo chuỗi ngay cả khi thông điệp không cần | Guard theo build/state, rate limit |
| `Debug.Log` mỗi frame | Format, Console/log I/O và Editor overhead | Log khi state đổi, dùng ProfilerMarker |
| Instantiate/Destroy liên tục | Khởi tạo object, event registration, GC | Pooling có reset state đúng |
| 900 coroutine cùng chu kỳ | Overhead và có thể cùng thức dậy | Stagger hoặc scheduler có budget |
| Một `UpdateManager` quản lý tất cả | O(N) vẫn còn, có thể tạo chỗ nghẽn mới | Chỉ chuyển nhóm có lợi và đo lại |

**Không cực đoan hóa caching:** reference cache có thể trở nên không hợp lệ sau scene unload, respawn hay object pool recycle. Một field cache không được cập nhật **đúng vòng đời** có thể gây bug tệ hơn một lookup có kiểm soát.

### Physics NonAlloc và giới hạn buffer

`Physics.OverlapSphereNonAlloc` ghi kết quả vào một mảng do caller chuẩn bị, giúp tránh cấp phát mảng mới ở mỗi truy vấn. Tuy nhiên, khi số collider vượt sức chứa buffer, kết quả có thể **không đầy đủ**, nên phải có policy:

1. Dành buffer đủ theo mật độ collider dự kiến, thử ở tình huống đông nhất.
2. Nếu số trả về bằng chiều dài buffer, coi là **khả năng đầy/truncated**, không kết luận chắc không có collider khác.
3. Với gameplay quan trọng, tăng buffer, phân vùng không gian hoặc dùng cơ chế truy vấn khác.
4. Không giữ kết quả buffer đã bị overwrite qua nhiều lượt nếu code khác đang dùng cùng mảng.

Tối ưu allocation không được làm hit detection sai hoặc bỏ sót enemy cần tương tác.

## 12. Event, pooling, scene và stale state

Khi mỗi object không còn cập nhật mọi frame, hệ thống thường chuyển sang **event** và **manager**. Đó là một thay đổi kiến trúc với các ràng buộc vòng đời.

### OnEnable/OnDisable đối xứng

Ví dụ AI subscribe:

```csharp
private void OnEnable()
{
    sensor.ProximityChanged += OnProximityChanged;
}

private void OnDisable()
{
    if (sensor != null)
        sensor.ProximityChanged -= OnProximityChanged;
}
```

Đừng chỉ đăng ký trong `Start` rồi quên hủy khi object bị trả về pool; một pooled enemy có thể nhận event từ entity đã chết hoặc chạy callback nhiều lần khi reuse.

### Những bẫy có thể gặp

- **Manager được Destroy trước sensor:** unregister phải kiểm tra reference bằng phép so sánh Unity Object và không phụ thuộc manager còn sống.
- **Sensor được disable khi còn đang “in range”:** AI owner cần dọn target/threat; một event “inRange=false” có thể cần phát ở đường despawn theo hợp đồng.
- **Scene unload trong lúc quét:** scheduler phải dọn danh sách không còn hợp lệ, không giữ reference sang scene mới.
- **Player respawn:** các sensor phải được cấp target mới hoặc controller trung tâm cập nhật target; không tiếp tục dùng Transform cũ.
- **Giữ trạng thái AI từ vòng trước:** khi lấy enemy từ pool, reset `hasSample`, target, path request và các timer liên quan.
- **Event callback làm thay đổi registry:** có thể gây skip/duplicate nếu xóa phần tử ngay trong vòng lặp; dùng command buffer/deferred mutation nếu cần.
- **Nhiều scheduler cùng sở hữu một sensor:** xác định ai đăng ký/quản lý, tránh kiểm tra trùng.

**Giải pháp có ít Update hơn nhưng sai lifecycle không phải giải pháp tốt.** Kiểm thử spawn/despawn hàng trăm lần quan trọng ngang với phép đo CPU.

## 13. Lập kế hoạch hệ thống: nhiều ngân sách, không chỉ một số lượt

`maxChecksPerFrame` là **count-based budget**. Nó giúp phân phối công việc nhưng không đảm bảo thời gian nếu mỗi cảm biến có chi phí khác nhau.

Ví dụ:

- Kiểm tra khoảng cách bằng vector có thể rất rẻ.
- Một enemy quét 20 colliders rồi raycast line-of-sight đắt hơn.
- Một enemy yêu cầu pathfinding hoặc tìm mục tiêu nhóm có thể tốn nhiều CPU hơn nữa.

### Ba kiểu budget

| Kiểu | Cách hoạt động | Phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Theo số tác vụ/frame** | Tối đa 48 sensors mỗi frame | Tác vụ có chi phí tương đối đều | Tác vụ nặng làm spike |
| **Theo thời gian** | Làm đến khi vượt budget ví dụ 0,5 ms | Chi phí tác vụ biến thiên | Phải đo clock và đảm bảo fairness; một tác vụ có thể vượt |
| **Theo ưu tiên/tier** | Near trước, Far sau; mỗi nhóm có quota | Gameplay quan trọng không bị starvation | Scheduler phức tạp hơn |

Với time budget, cần lưu ý **không thể ngắt giữa một lời gọi physics/pathfinding đồng bộ đang chạy**. Nếu một tác vụ đơn lẻ tốn 5 ms, budget 0,5 ms không giúp frame tránh spike; phải **chia nhỏ chính tác vụ** hoặc dùng thuật toán/hệ xử lý khác.

### Chống starvation

Nếu scheduler luôn ưu tiên nhóm Near và budget bị Near dùng hết, Far có thể không bao giờ được xử lý. Một chính sách công bằng:

- Dành **quota tối thiểu** cho các nhóm Mid/Far.
- Cho task tăng priority khi đã chờ quá lâu.
- Tạo **deadline tối đa** cho từng loại công việc.
- Theo dõi `maxAgeSinceLastPoll` và số task bị bỏ qua, không chỉ CPU.

### Những việc không được hoãn tùy tiện

- Damage/hit resolution theo luật gameplay.
- Input edge events và các thao tác người chơi cần phản hồi ngay.
- Network authoritative tick/state cần deadline chính xác.
- Điều kiện kết thúc mission/wave nếu thiết kế cần xác nhận tức thì.
- Save checkpoint đã hứa thành công.
- Các bất biến vật lý hoặc animation gameplay quan trọng.

Nếu cần giảm tải, trước hết hoãn **quan sát, trang trí và tính toán dự đoán có thể làm chậm**, không tùy tiện đổi kết quả trò chơi.

## 14. Profiler và kiểm thử hiệu năng trên thiết bị đích

Một phương án giảm Update cần được chứng minh bằng **số liệu và hành vi**.

### Cách tạo kịch bản so sánh A/B

1. Dựng scene **CpuUpdateLab** với player và **900 enemy** sử dụng cùng prefab/sensing logic.
2. Cấu hình **A:** mỗi enemy kiểm tra một lần/frame.
3. Cấu hình **B:** `PeriodicTargetSensor` kiểm tra mỗi 0,3 s, có stagger.
4. Cấu hình **C:** `RoundRobinSenseScheduler` xử lý tối đa 48 sensor/frame.
5. Chạy cùng camera, movement script, target path, enemy count, fixed timestep, build type và quality level.
6. Đo CPU main thread, `GAME_UNITY.SenseScheduler`, `GC.Alloc`, FPS/frame time p95, spawn spikes và **latency phát hiện**.
7. Kiểm chứng ở Editor, Player Build, sau đó trên thiết bị đích; dùng thời gian warm-up và nhiều lượt đo.

### Bảng báo cáo mẫu (điền bằng số đo thật)

| Metric | A: mỗi-frame | B: định kỳ | C: scheduler |
| --- | --- | --- | --- |
| Số sensor active | 900 | 900 | 900 |
| Số lần Poll/s (ước lượng) | 54.000 | ~3.000 | ~2.880 |
| CPU Sense ms/frame p50 | Đo | Đo | Đo |
| CPU Sense ms/frame p95 | Đo | Đo | Đo |
| Main thread frame time p95 | Đo | Đo | Đo |
| GC.Alloc bytes/frame | Đo | Đo | Đo |
| Max detection latency | Đo | Đo | Đo |
| Spawn 900 NPC trong một frame | Đo spike | Đo spike | Đo spike |
| Mobile thermal/throttle sau 10 phút | Đo | Đo | Đo |

**Các số Poll/s trên chỉ là lý thuyết** ở 60 FPS và cấu hình lý tưởng. Đừng điền các ô CPU/frame p95 bằng con số tính từ một mô hình giả định rồi gọi đó là benchmark.

### Những dữ liệu ngoài CPU Update cũng nên xem

- **GPU frame time:** nếu GPU-bound, giảm Update CPU có thể không đổi FPS.
- **Physics CPU:** thay nhịp query có thể ảnh hưởng số collider processing.
- **GC collection:** đo allocation, collection count và spike sau vài phút, không chỉ 5 giây.
- **Thermal/battery:** mobile có thể chạy tốt phút đầu rồi throttle.
- **Input latency/game feel:** người chơi có cảm nhận enemy phát hiện chậm hoặc UI trễ không?
- **Scene transitions/pooling:** scheduler còn đúng registry khi object bật/tắt hàng loạt không?

**Deep Profiling** và màn hình Profiler trong Editor có overhead; số cuối phải lấy từ pipeline kiểm thử thực tế, đặc biệt nếu sản phẩm dùng IL2CPP/Release.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Sau tối ưu, enemy không nhìn thấy player ngay | Poll interval quá dài | Tăng tần suất Near tier; không hoãn critical cues |
| Mỗi 0,3 s game giật một lần | Tất cả timer/coroutine đồng bộ | Stagger hoặc round-robin |
| CPU trung bình giảm nhưng frame vẫn spike | Một tác vụ nặng vẫn chạy nguyên khối | Time slice chính tác vụ hoặc tối ưu thuật toán |
| 900 enemy vẫn có 900 Update gọi mỗi frame | Chỉ thêm time guard, chưa giảm callback count | Chọn scheduler khi Profiler chứng minh hữu ích |
| Scheduler bỏ qua một số sensor sau despawn | Danh sách bị sửa trong callback | Deferred registration/removal hoặc điều chỉnh cursor |
| NPC xa không bao giờ được quét | Priority scheduler gây starvation | Quota tối thiểu, aging/deadline |
| Enemy đã pool vẫn giữ target cũ | Thiếu reset/unsubscribe | Dọn state trong OnDisable/OnSpawn |
| Sau đổi scene xuất hiện NullReferenceException | Manager/target bị Destroy | Rebind reference, quản lý scene ownership |
| CPU giảm nhưng FPS không tăng | Đang GPU-bound hoặc capped FPS | So CPU/GPU frame time và VSync |
| Hiệu năng xấu đi khi dùng coroutine | Hàng nghìn iterator, allocation, cùng thức dậy | Dùng batch/scheduler có đo |
| GC spike sau chuyển sang event | Callback tạo list/string/closure | Profile allocations, reuse buffers |
| Cảm biến chạy khi pause | Scheduler dựa frame count không kiểm tra pause | Chọn scaled/unscaled clock hoặc pause guard |
| Cảm biến ngừng khi UI pause nhưng vẫn cần | Dùng `Time.time` không phù hợp | Dùng `unscaledTime` cho hệ được phép tiếp tục |
| FixedUpdate quá nhiều lần mỗi frame | Physics catch-up, fixed timestep/tải | Profile physics; không đổi tùy tiện |
| Optimizer làm thay đổi damage gameplay | Dùng kết quả sense chậm để giải quyết hit | Tách critical gameplay khỏi AI observation |
| Label HUD vẫn tốn CPU khi không đổi | Event được phát mỗi frame hoặc code gán text dư | Chỉ phát khi giá trị thay đổi |
| Query NonAlloc bỏ sót target | Buffer bị đầy | Xử lý overflow/density |
| Đo Editor tốt, mobile xấu | Backend/hardware/thermal khác | Kiểm thử player build thiết bị đích |

Một lỗi **nhấp nháy trạng thái AI** khi player đứng đúng bán kính có thể do độ nhiễu vị trí/precision; cân nhắc **hysteresis ngưỡng vào/ra** thay vì tăng tần suất quét vô hạn.

## 16. Ma trận kiểm thử cập nhật và CPU

Tạo `CpuUpdateLab` với player, 900 enemy và ba cấu hình A/B/C. Mỗi phép thử cần ghi cả chất lượng gameplay và số liệu nếu đo hiệu năng.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **CPU-01** | 900 enemy quét mỗi `Update` ở 60 FPS | Có baseline calls/s, CPU p50/p95 |
| **CPU-02** | Chuyển sang 0,3 s per-agent | Calls/s giảm theo lý thuyết, đo latency |
| **CPU-03** | Không stagger timers | Quan sát spike khi nhiều sensor trùng deadline |
| **CPU-04** | Có stagger timers | Workload phân tán hơn; không bảo đảm hoàn toàn đều |
| **CPU-05** | Scheduler 48 sensor/frame | Không quá quota trong vòng scan cơ bản |
| **CPU-06** | 900 sensor ở 60 FPS | Một vòng tối đa khoảng 19 frame khi không thay đổi registry |
| **CPU-07** | Target đi vào bán kính ngay sau poll | Xác định worst-case detection latency |
| **CPU-08** | Player teleport hoặc respawn | Target được rebind, không dùng Transform cũ |
| **CPU-09** | Spawn/despawn 100 sensor trong gameplay | Registry không trùng/giữ reference hỏng |
| **CPU-10** | Disable/enable pooled sensor nhiều lần | Không duplicate events hoặc state cũ |
| **CPU-11** | Đổi scene khi scheduler hoạt động | OnDisable/unregister và cleanup đúng |
| **CPU-12** | Pause `Time.timeScale=0` | Scheduler/periodic sensor xử lý theo policy |
| **CPU-13** | Resume sau 10 giây pause | Không chạy bù hàng trăm poll trong một frame |
| **CPU-14** | Health không đổi trong 30 giây | HUD không tạo 60 text updates/s vô ích |
| **CPU-15** | 1000 item quét bằng coroutine 100/frame | Công việc được chia, cancellation hoạt động |
| **CPU-16** | Query Physics NonAlloc khi buffer đầy | Có đường phát hiện/giải quyết overflow |
| **CPU-17** | Đặt near/far priority + quota tối thiểu | Far không bị starvation |
| **CPU-18** | Bật Deep Profile/không bật | Nhận biết measurement overhead |
| **CPU-19** | Build CPU-bound và GPU-bound | Không gán mọi FPS cải thiện/giảm cho Update |
| **CPU-20** | Build trên thiết bị đích | Đạt CPU budget, độ trễ gameplay và ổn định lâu dài |

**Chỉ đánh dấu PASS khi có bằng chứng tương ứng.** Một test dựa trên profile thiết bị không thể PASS nếu chỉ suy ra từ code; test giới hạn điều phối phải bao gồm spawn/despawn/pause trong lúc chạy.

## 17. Bài tập thực hành và đáp án tự đối chiếu

**Bối cảnh:** game arena trong **GAME_UNITY** có **900 enemy** chạy trong điều kiện **60 FPS**. Phiên bản đầu kiểm tra mục tiêu ở mỗi `Update`. Một thử nghiệm thứ hai đặt chu kỳ kiểm tra **0,3 giây**. Thử nghiệm thứ ba dùng scheduler với **48 lần Poll mỗi frame**. Để luyện tính toán tải, giả định một phép Poll tổng hợp (có thể kèm physics query) mất **0,025 ms** CPU mỗi lần; đây là dữ liệu mô phỏng, không phải benchmark Unity thực.

### Dữ kiện

| Giá trị | Dữ liệu |
| --- | --- |
| Enemy active | 900 |
| FPS mục tiêu | 60 |
| Per-agent interval | 0,3 s |
| Scheduler quota | 48 Poll/frame |
| Chi phí giả định mỗi Poll | 0,025 ms |
| Bán kính phát hiện | 12 m |
| Ngưỡng Near tier thử nghiệm | 10 m |
| Mục tiêu test | CPU p95 tốt hơn nhưng không gây trễ phản hồi vô lý |

### Nhiệm vụ

1. Dùng Profiler ghi baseline `Update.ScriptRunBehaviourUpdate` và marker đo cảm biến trên scene 900 NPC.
2. Tính calls/s của phương án kiểm tra mỗi frame và phương án per-agent 0,3 s.
3. Tính CPU ms/frame trung bình lý thuyết trong hai phương án theo giả định 0,025 ms/call.
4. Gắn `PeriodicTargetSensor`, kiểm tra lệch pha sau khi spawn 900 enemy cùng lúc; đo spike CPU và detection latency.
5. Thay bằng `RoundRobinSenseScheduler` + `ScheduledTargetSensor`, `maxChecksPerFrame=48`; kiểm tra số lượt tối đa và chu kỳ duyệt.
6. Tính quota cần thiết để 900 sensor được quét tối thiểu mỗi 0,2 giây ở 60 FPS.
7. Thử player teleport, pause `Time.timeScale=0`, tắt/mở NPC và chuyển scene; mô tả bug nếu không cleanup.
8. Chuyển `HealthLabelPresenter` sang event, chứng minh label chỉ cập nhật khi health thay đổi hoặc khi UI được enable.
9. Cố ý đổi registry ngay trong callback `ProximityChanged` rồi kiểm thử logic cursor; đề xuất cách defer mutation để bảo đảm hành vi ổn định.
10. Lập nhóm Near/Mid/Far; giữ cơ chế hit/damage tức thời; tránh starvation của nhóm xa.
11. Đo A/B/C trên Player Build và một thiết bị đích; ghi CPU p50/p95, frame time, GC.Alloc, worst-case detection latency và nhiệt độ/throttle sau một lượt dài.
12. Thực hiện CPU-01 đến CPU-20 phù hợp, ghi rõ thiếu kết quả profile nào là **chưa kiểm chứng**.

### Tự đối chiếu

**A. Số Poll mỗi giây khi kiểm tra mỗi frame là bao nhiêu?**

\[
900\times60=54\,000\ \text{lượt/giây}
\]

**B. Số Poll mỗi giây khi mỗi NPC kiểm tra 0,3 s một lần?**

\[
900/0{,}3=3\,000\ \text{lượt/giây}
\]

Giảm **18 lần số lượt** trong mô hình lý tưởng, không tự đồng nghĩa 18 lần CPU nhanh hơn.

**C. Chi phí CPU giả định trong phương án mỗi-frame?**

\[
54\,000\times0{,}025=1\,350\ \text{ms CPU/s}
\]

Ở 60 FPS, trung bình khoảng `1.350 / 60 = 22,5 ms CPU/frame` chỉ riêng phép Poll. Kết quả này cho thấy **giả định tác vụ nặng** khó phù hợp 60 FPS nếu tất cả chạy tuần tự trên main thread.

**D. Chi phí CPU giả định của per-agent 0,3 s?**

\[
3\,000\times0{,}025=75\ \text{ms CPU/s}
\]

Trung bình `75 / 60 = 1,25 ms CPU/frame`, chưa tính scheduler overhead, GC và các hệ khác.

**E. Quota 48/frame có độ trễ vòng quét bao nhiêu?**

`ceil(900/48) = 19 frame`; ở 60 FPS khoảng **0,317 giây**. Kết quả thực có thể lớn hơn khi game chậm hoặc registry thay đổi.

**F. Muốn mọi sensor được kiểm tra trong 0,2 giây, cần ít nhất bao nhiêu lượt/frame?**

\[
900/(60\times0{,}2)=75\ \text{lượt/frame}
\]

Giả định một vòng đều và không có tác vụ phát sinh khác; cần đo xem quota đó có vượt CPU budget không.

**G. Vì sao không đẩy mọi phép kiểm tra của 900 enemy vào một coroutine mỗi 0,3 s?**

Nếu tất cả cùng thức dậy tại một thời điểm, CPU có **spike theo chu kỳ**. Coroutine không tự chạy song song hay rải đều workload. Phải stagger, dùng quota hoặc chia thành chunks.

**H. Nếu scheduler hoạt động đúng nhưng enemy vẫn phản ứng quá chậm, lỗi nằm ở đâu?**

Không nhất thiết là lỗi code: có thể **policy cập nhật quá thưa**. Chọn Near tier với nhịp nhanh hơn hoặc chuyển cảnh báo nguy hiểm sang event/trigger; giữ hit/damage logic theo yêu cầu gameplay.

## 18. Ghi nhớ

- **Đo trước khi tối ưu:** xác định CPU main thread, GC hay GPU là nút thắt, có baseline và thiết bị đích.
- **Update không có lỗi tự thân:** vấn đề là tác vụ dư thừa và số lượng object thực hiện cùng việc.
- **Event-driven** phù hợp với health, inventory, UI, scene state và các giá trị không thay đổi liên tục.
- **Periodic polling** phù hợp với sensing và tính toán có thể chậm một khoảng; **stagger** giúp tránh các đợt dồn.
- **Round-robin scheduler** giúp khống chế số lượt mỗi frame nhưng có tradeoff độ trễ và yêu cầu quản lý registry/lifecycle.
- **Time slicing** chia tác vụ lớn thành nhiều frame; coroutine không tự chuyển code sang thread khác.
- **FixedUpdate là nhịp physics**, không phải công cụ giảm CPU chung; pause cần clock policy rõ.
- **Cache, NonAlloc và pooling** chỉ có ý nghĩa khi có hợp đồng dữ liệu và không gây lỗi state sau scene/unload.
- **Near/Far tier và fairness** giúp ưu tiên gameplay quan trọng mà không để công việc nền bị bỏ quên.
- **Giảm lời gọi không tự chứng minh FPS tăng:** đo CPU/GPU frame time, p95/p99, GC và latency trên build thực.

Câu hỏi cốt lõi khi tối ưu CPU trong **GAME_UNITY** là: **“Tác vụ này có thực sự cần chạy ở frame hiện tại không, nếu được hoãn thì tối đa bao lâu, và làm sao phân phối nó mà vẫn giữ đúng gameplay?”** Chọn đúng nhịp, xác minh bằng Profiler và giữ hợp đồng vòng đời giúp game giảm CPU liên tục lẫn spike, vận hành ổn định trên thiết bị đích.
