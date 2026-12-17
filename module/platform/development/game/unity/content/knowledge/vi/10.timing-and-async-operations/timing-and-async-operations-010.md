# Thiết kế hàng đợi thao tác và giới hạn tải công việc mỗi khung hình trong Unity

> **Chương:** Thời gian và bất đồng bộ  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; viết C# với `MonoBehaviour`; phối hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện một tác vụ gây giật khung hình và giải thích vì sao chia nhỏ công việc khác với tạo luồng chạy song song.
2. Thiết kế **hàng đợi thao tác (work queue)** có thứ tự, giới hạn số bước và **ngân sách thời gian xử lý trên mỗi frame**.
3. Tách một việc lớn thành nhiều **bước đủ nhỏ**, sử dụng `Update`, coroutine hoặc `async/await` đúng mục đích.
4. Áp dụng các quy tắc **ưu tiên, công bằng, chống nghẽn hàng đợi, hủy tác vụ và kiểm soát vòng đời**.
5. Phân biệt các loại thời gian trong Unity: `Time.deltaTime`, `Time.unscaledDeltaTime`, `Time.timeScale` và **thời gian thực tế tiêu tốn trên CPU**.
6. Đo kết quả bằng **Unity Profiler**, so sánh frame time, hàng đợi tồn đọng và độ trễ hoàn thành trên player build của thiết bị mục tiêu.

## 1. Vấn đề: công việc đúng nhưng làm sai thời điểm

Giả sử một game hành động 3D phải tạo 600 đạo cụ khi bắt đầu màn. Phiên bản ban đầu:

```csharp
using UnityEngine;

public sealed class PropSpawnerUnsafe : MonoBehaviour
{
    [SerializeField] private GameObject propPrefab;

    private void Start()
    {
        for (int i = 0; i < 600; i++)
        {
            Instantiate(
                propPrefab,
                new Vector3(i * 1.5f, 0f, 0f),
                Quaternion.identity);
        }
    }
}
```

Trong một frame, Unity có thể phải tạo 600 GameObject, component, collider, renderer, chạy các callback phù hợp và cập nhật dữ liệu scene. Nếu tổng chi phí lớn, người chơi thấy khung hình đứng lại dù code vẫn cho ra kết quả cuối cùng chính xác. Cùng vấn đề có thể xuất hiện khi:

- Khởi tạo nhiều prefab của enemy, vật phẩm, VFX hoặc UI cell.
- Duyệt danh sách hàng chục nghìn đối tượng để cập nhật dữ liệu.
- Tính đường đi hoặc tạo hình học procedural quá lâu trên main thread.
- Xây một danh sách UI dài và buộc hệ thống layout phải cập nhật nhiều lần.
- Tải asset rồi áp dụng hàng loạt kết quả tải cùng một frame.
- Xử lý quá nhiều thông báo mạng hoặc kết quả từ một công việc nền.

Mục tiêu không phải làm cho **tổng chi phí biến mất**, mà là **phân bổ một công việc có thể chia nhỏ qua nhiều frame** để mỗi frame còn đủ thời gian xử lý input, animation, physics, rendering và âm thanh.

**Ví dụ ngân sách:** nếu game đặt mục tiêu 60 FPS, một frame có khoảng `1000 / 60 ≈ 16,67 ms` cho toàn bộ hệ thống. Một hàng đợi chiếm đều 2 ms/frame vẫn có thể quá lớn nếu rendering, physics và gameplay đã dùng gần hết ngân sách. Giá trị 2 ms chỉ là **giả định thực hành**, không phải cấu hình chuẩn cho mọi dự án.

## 2. Phân biệt ba cách giải quyết công việc dài

| Cơ chế | Điều xảy ra | Có tự đưa công việc khỏi main thread? | Nên dùng khi |
| --- | --- | --- | --- |
| **Hàng đợi theo frame** | Chạy một số bước nhỏ trong `Update`, giữ phần chưa xong sang frame kế tiếp. | **Không.** Các bước vẫn chạy trên main thread. | `Instantiate`, gán component, tạo UI, thao tác Transform hoặc cập nhật Unity API. |
| **Coroutine** | Hàm dạng `IEnumerator` nhường quyền tại `yield`; Unity tiếp tục ở thời điểm thích hợp. | **Không.** Coroutine thông thường cũng chạy trên main thread. | Chuỗi công việc cần đợi frame, thời gian hoặc điều kiện, với các đoạn xử lý không quá dài. |
| **Task/luồng nền** | Đẩy phần tính toán thuần hoặc I/O phù hợp sang tác vụ khác; sau đó đưa kết quả về Unity thread. | **Có thể**, tùy cách chạy và nền tảng; `async` tự nó không đồng nghĩa đa luồng. | Xử lý dữ liệu độc lập Unity API, giải mã dữ liệu phù hợp, I/O; cần tuân thủ nền tảng. |

Một lệnh `await` không làm cho đoạn code CPU-bound tự động phân tán trên nhiều frame; một coroutine có 500 lệnh `Instantiate` trước lần `yield` đầu tiên vẫn có thể gây spike. **Điều quyết định là điểm nhường quyền và kích thước của từng đoạn công việc.**

Trong Unity, phần lớn thao tác trực tiếp lên `GameObject`, `Transform`, `Renderer`, `Animator`, scene và các API liên quan phải thực hiện ở **main thread**. Công việc nền nên trả về **dữ liệu .NET thuần**; khâu áp dụng dữ liệu vào scene được điều phối về main thread theo một ngân sách riêng.

## 3. Các loại thời gian: chọn đúng đồng hồ

### 3.1. Thời gian mô phỏng không phải thời gian CPU

| Giá trị/API | Ý nghĩa | Có phù hợp để đo 2 ms CPU đã tiêu tốn trong vòng lặp? |
| --- | --- | --- |
| `Time.deltaTime` | Khoảng thời gian mô phỏng từ frame trước đến frame hiện tại, chịu ảnh hưởng `timeScale`. | **Không.** Không đo thời gian mã của vòng lặp đang chạy. |
| `Time.unscaledDeltaTime` | Khoảng thời gian frame không nhân với `timeScale`. | **Không.** Vẫn là khoảng thời gian giữa các frame, không phải stopwatch của đoạn mã. |
| `Time.timeScale` | Hệ số thời gian mô phỏng chung, ảnh hưởng scaled time và các cơ chế liên quan. | Không phải công cụ đo; có thể dùng trong **chính sách pause**. |
| `Time.realtimeSinceStartupAsDouble` | Thời gian thực từ khi khởi động ứng dụng, không phụ thuộc `timeScale`. | Có thể đo elapsed time, nhưng cần hiểu độ phân giải/nền tảng. |
| `System.Diagnostics.Stopwatch` | Đồng hồ đo thời gian thực đã trôi qua, có độ phân giải phù hợp để đo một đoạn code. | **Có**, tiện cho ngân sách xử lý hàng đợi. |
| **Unity Profiler** | Ghi thời gian CPU, GC, Rendering, Physics, UI... theo frame và marker. | **Có**, dùng để xác minh tối ưu thực tế trên build. |

**Phản ví dụ:**

```csharp
float elapsed = 0f;
while (pending.Count > 0 && elapsed < 0.002f)
{
    DoWork();
    elapsed += Time.deltaTime; // SAI: không tăng theo thời gian CPU của DoWork.
}
```

`Time.deltaTime` thường giữ cùng một giá trị trong các lần đọc của một frame. Cách cộng nó sau mỗi mục không đo được chi phí CPU; ở mục tiêu 60 FPS, giá trị đó khoảng 0,0167 giây, làm hàng đợi có thể chỉ chạy một bước dù bước ấy rất rẻ. Ngược lại, khi `timeScale = 0` có thể gặp delta 0 khiến vòng lặp không thoát nếu chỉ dựa vào điều kiện này.

**Đúng hơn:**

```csharp
using System.Diagnostics;

long started = Stopwatch.GetTimestamp();

// ... thực hiện một số bước công việc ...

double elapsedMs =
    (Stopwatch.GetTimestamp() - started) * 1000.0
    / Stopwatch.Frequency;
```

`Stopwatch` đo **thời gian tường (wall-clock elapsed time)** của đoạn xử lý: nó không tự phân tích thread, không chứng minh mọi mili giây đều thuộc riêng CPU xử lý của bạn. Nếu có GC, chờ hoặc công việc hệ thống trong khoảng đo, elapsed time vẫn phản ánh thời gian thực đã trôi qua. Muốn hiểu chính xác nút thắt của một frame, cần kết hợp Profiler.

### 3.2. Hai giới hạn nên dùng cùng nhau

Một scheduler an toàn cần ít nhất:

1. **Ngân sách thời gian**: ví dụ dừng khi đã sử dụng khoảng 1,5 ms trong frame.
2. **Giới hạn số bước**: ví dụ tối đa 24 bước/frame, tránh một lượng lớn bước cực nhỏ làm phát sinh overhead.

Ngoài ra, cần **giới hạn độ dài hàng đợi** để không nhận vô hạn việc mới khi hệ thống xử lý chậm hơn nguồn sản xuất.

**Lưu ý quan trọng:** Kiểm tra đồng hồ **trước** khi thực hiện một bước **không thể ngắt bước đang chạy**. Một `Step()` riêng lẻ mất 12 ms vẫn làm frame vượt ngân sách 1,5 ms. Bởi vậy **từng bước phải được thiết kế đủ nhỏ**, đồng thời đặt giới hạn nội bộ cho các bước có độ phức tạp biến thiên.

## 4. Thiết kế hợp đồng của work queue

Thay vì đẩy thẳng mọi `Action` dài vào hàng đợi, có thể định nghĩa một **work item có thể xử lý từng phần**:

```text
Producer
   |
   v
Queue<IFrameWorkItem> --- tối đa N item đang chờ
   |
   v
FrameWorkQueue.Update
   |  Kiểm tra số bước + thời gian đã dùng
   |  Lấy item đầu hàng đợi
   |  Gọi Step() MỘT lần
   |  Đã xong? -> bỏ khỏi queue
   |  Chưa xong? -> đưa xuống cuối queue
   v
Frame tiếp theo
```

Hợp đồng `IFrameWorkItem`:

- `Step()` làm **một phần hữu hạn**, không tự chạy một vòng lặp vô hạn hoặc chờ đồng bộ nhiều giây.
- Trả `true` khi công việc hoàn tất, `false` khi còn bước kế tiếp.
- `Cancel()` bỏ phần công việc **chưa xử lý** và giải phóng những tài nguyên do item sở hữu nếu có.
- Work item tự bảo đảm không sử dụng reference đã bị hủy hoặc session không còn hợp lệ.
- Queue chỉ thực hiện `Step()` trên Unity main thread, trong `Update`.

Ví dụ một công việc cần tạo 300 đạo cụ có thể được biểu diễn bằng **một item có 300 bước** thay vì 300 delegate/coroutine riêng. Khi `Step` chỉ tạo một prefab, scheduler có thể chọn số prefab được tạo trong mỗi frame dựa trên ngân sách.

### 4.1. Đừng nhầm giới hạn item với số bước còn tồn đọng

Một item có thể đại diện cho hàng nghìn bước. Nếu queue chỉ kiểm tra `pending.Count < 100` thì vẫn có thể nhận 100 job, mỗi job có hàng triệu bước. Với hệ thống lớn, cần thêm quota theo **đơn vị công việc**, dung lượng byte, thời hạn hoặc ngân sách backlog ước tính. Bài này dùng hàng đợi giới hạn **số item**, sau đó trình bày cách mở rộng khi cần.

## 5. Ví dụ hoàn chỉnh: scheduler giới hạn công việc mỗi frame

Tạo file **`FrameWorkQueue.cs`**. Ví dụ dưới đây dùng `Queue<T>` FIFO với **round-robin**: item chưa xong được đưa về cuối để các item khác có cơ hội chạy. Queue này **chỉ nhận việc từ main thread**; `Queue<T>` của .NET không an toàn khi nhiều thread cùng đọc/ghi.

```csharp
using System;
using System.Collections.Generic;
using System.Diagnostics;
using UnityEngine;

public interface IFrameWorkItem
{
    // true: xong; false: cần được gọi lại ở frame hiện tại hoặc tiếp theo.
    bool Step();

    // Dừng phần việc chưa làm; item tự cleanup resource nếu cần.
    void Cancel();
}

public sealed class FrameWorkQueue : MonoBehaviour
{
    [SerializeField, Min(0.1f)]
    private float maxMillisecondsPerFrame = 1.5f;

    [SerializeField, Min(1)]
    private int maxStepsPerFrame = 24;

    [SerializeField, Min(1)]
    private int maxPendingItems = 128;

    [SerializeField]
    private bool runWhenTimeScaleZero;

    private readonly Queue<IFrameWorkItem> pending =
        new Queue<IFrameWorkItem>();

    public int PendingCount => pending.Count;
    public int LastFrameSteps { get; private set; }
    public double LastFrameWorkMilliseconds { get; private set; }

    // Chỉ gọi Enqueue trên Unity main thread.
    public bool Enqueue(IFrameWorkItem item)
    {
        if (item == null || !isActiveAndEnabled)
            return false;

        if (pending.Count >= Mathf.Max(1, maxPendingItems))
            return false; // Backpressure: không nhận thêm việc.

        pending.Enqueue(item);
        return true;
    }

    private void Update()
    {
        LastFrameSteps = 0;
        LastFrameWorkMilliseconds = 0.0;

        // Chính sách của ví dụ: việc gameplay chờ khi game pause.
        if (!runWhenTimeScaleZero && Time.timeScale == 0f)
            return;

        long frameStart = Stopwatch.GetTimestamp();
        int stepLimit = Mathf.Max(1, maxStepsPerFrame);
        float timeLimit = Mathf.Max(0.1f, maxMillisecondsPerFrame);

        while (pending.Count > 0
               && LastFrameSteps < stepLimit
               && isActiveAndEnabled)
        {
            double elapsedMs = MillisecondsSince(frameStart);
            if (elapsedMs >= timeLimit)
                break;

            IFrameWorkItem item = pending.Dequeue();
            LastFrameSteps++;

            bool completed;
            try
            {
                completed = item.Step();
            }
            catch (Exception exception)
            {
                UnityEngine.Debug.LogException(exception, this);
                TryCancel(item);
                continue;
            }

            // Chưa xong: cho item khác tới lượt.
            if (!completed)
            {
                if (isActiveAndEnabled)
                    pending.Enqueue(item);
                else
                    TryCancel(item);
            }
        }

        LastFrameWorkMilliseconds = MillisecondsSince(frameStart);
    }

    private static double MillisecondsSince(long startTimestamp)
    {
        return (Stopwatch.GetTimestamp() - startTimestamp)
            * 1000.0 / Stopwatch.Frequency;
    }

    private void OnDisable()
    {
        CancelPending();
    }

    public void CancelPending()
    {
        while (pending.Count > 0)
            TryCancel(pending.Dequeue());
    }

    private void TryCancel(IFrameWorkItem item)
    {
        try
        {
            item.Cancel();
        }
        catch (Exception exception)
        {
            UnityEngine.Debug.LogException(exception, this);
        }
    }
}
```

### 5.1. Phân tích các quyết định trong scheduler

| Quyết định | Lý do | Giới hạn |
| --- | --- | --- |
| Dùng `Stopwatch.GetTimestamp()` | Đo thời gian thực đã trôi qua khi xử lý queue. | Một bước riêng lẻ vẫn có thể vượt ngân sách. |
| `maxStepsPerFrame` | Chặn số bước tối đa, giảm overhead với các item rất ngắn. | Không suy ra mỗi bước có chi phí bằng nhau. |
| `maxPendingItems` | Tránh sản xuất item nhanh vô hạn. | Chỉ đếm item, không đếm số bước bên trong. |
| `Dequeue()` rồi `Enqueue()` nếu chưa xong | Round-robin giúp nhiều item thay phiên tiến triển. | Không có ưu tiên giữa item quan trọng và item nền. |
| `try/catch` quanh `Step()` | Một exception không làm hỏng toàn bộ vòng xử lý; item lỗi được hủy. | Không nên coi log exception là cơ chế phục hồi nghiệp vụ. |
| `OnDisable()` hủy pending | Không giữ queue ngầm khi scene/scheduler bị tắt. | Bật lại scheduler sẽ **không tự tiếp tục** việc đã hủy. |
| `runWhenTimeScaleZero` | Tác vụ gameplay có thể dừng khi pause; nếu cần tải UI lúc pause thì bật tùy mục đích. | `timeScale` không thay được trạng thái Pause của game phức tạp. |

Code trên được thiết kế làm ví dụ dễ thử, chưa phải một job system đa luồng. Nó không hứa hoàn thành trước deadline và không có cơ chế thu hồi bước đã xử lý. Trong `CancelPending`, job có thể đã tạo một số GameObject — **chỉ phần chưa tạo bị hủy lịch**; việc xóa các GameObject đã tạo là một quyết định riêng của chủ sở hữu scene/job.

**Chi tiết về tần suất:** nếu một item ngắn và queue chỉ có một item, `Step()` có thể được gọi nhiều lần trong cùng một frame đến khi đạt giới hạn. Điều này không sai vì mỗi lần là một bước nhỏ; nếu yêu cầu “mỗi item chỉ được một bước/frame”, cần snapshot số item ở đầu frame hoặc theo dõi lượt đã chạy, thay vì round-robin như ví dụ này.

### 5.2. Điều chỉnh ngân sách không phải chỉnh FPS bằng tay

Ví dụ trên mặc định `maxMillisecondsPerFrame = 1.5` và `maxStepsPerFrame = 24`. Trong thực tế:

- Chọn ngân sách từ **frame time mục tiêu trừ phần công việc còn lại** trên thiết bị yếu nhất cần hỗ trợ, không từ cảm giác Editor chạy mượt.
- Nếu gameplay đang quá tải, có thể giảm số bước hoặc không chạy công việc nền ở frame quan trọng.
- Nếu đang ở màn loading không có gameplay real-time, có thể dành ngân sách lớn hơn để rút ngắn thời gian chờ.
- Nếu item có chi phí không đồng đều, dựa vào thời gian đo để tự điều chỉnh số bước được xử lý thay vì chỉ có một con số item/frame cố định.

**Đừng dùng `Application.targetFrameRate` làm cơ chế chia công việc.** Đổi target FPS có thể ảnh hưởng thời gian hiển thị và tiêu thụ điện, nhưng không thay đổi bản chất một frame chạy quá nhiều việc.

## 6. Work item thực tế: tạo prefab thành từng bước

Tạo file **`SpawnBatchJob.cs`**:

```csharp
using System;
using UnityEngine;

public sealed class SpawnBatchJob : IFrameWorkItem
{
    private readonly GameObject prefab;
    private readonly Transform parent;
    private readonly Vector3 startPosition;
    private readonly float spacing;
    private readonly int total;

    private int remaining;

    public SpawnBatchJob(
        GameObject prefab,
        Transform parent,
        int amount,
        Vector3 startPosition,
        float spacing)
    {
        if (prefab == null)
            throw new ArgumentNullException(nameof(prefab));

        if (amount < 1)
            throw new ArgumentOutOfRangeException(nameof(amount));

        this.prefab = prefab;
        this.parent = parent;
        this.total = amount;
        this.remaining = amount;
        this.startPosition = startPosition;
        this.spacing = spacing;
    }

    // Mỗi bước chỉ tạo một GameObject.
    public bool Step()
    {
        if (remaining <= 0)
            return true;

        if (prefab == null)
            throw new InvalidOperationException("Prefab đã bị hủy.");

        int index = total - remaining;
        Vector3 position = startPosition
            + Vector3.right * (index * spacing);

        // Unity API phải chạy trên main thread.
        UnityEngine.Object.Instantiate(
            prefab, position, Quaternion.identity, parent);

        remaining--;
        return remaining == 0;
    }

    public void Cancel()
    {
        // Chỉ dừng bước tạo mới; không rollback các object đã tạo.
        remaining = 0;
    }
}
```

Tạo file **`SpawnQueueDemo.cs`**:

```csharp
using UnityEngine;

public sealed class SpawnQueueDemo : MonoBehaviour
{
    [SerializeField] private FrameWorkQueue workQueue;
    [SerializeField] private GameObject propPrefab;
    [SerializeField, Min(1)] private int amount = 200;
    [SerializeField, Min(0.1f)] private float spacing = 1.5f;

    private void Start()
    {
        if (workQueue == null || propPrefab == null)
        {
            Debug.LogError("Thiếu FrameWorkQueue hoặc Prop Prefab.", this);
            return;
        }

        var job = new SpawnBatchJob(
            propPrefab,
            transform, // Toàn bộ prop được tạo thuộc GameObject này.
            amount,
            transform.position,
            spacing);

        if (!workQueue.Enqueue(job))
        {
            Debug.LogWarning(
                "Hàng đợi đang tắt hoặc đã đạt giới hạn; job chưa được nhận.",
                this);
        }
    }
}
```

### 6.1. Các bước thực hiện trong Unity Editor

1. Tạo một prefab `PropPrefab` rất đơn giản (ví dụ một Cube với MeshRenderer); chỉ thêm collider, script và VFX nếu muốn **đo riêng** chi phí bổ sung.
2. Tạo GameObject `WorkQueue` trong scene, gắn component `FrameWorkQueue`. Đặt `Max Milliseconds Per Frame = 1.5`, `Max Steps Per Frame = 24`, `Max Pending Items = 128`.
3. Tạo GameObject `PropBatchRoot`, gắn `SpawnQueueDemo`; kéo reference tới `WorkQueue` và `PropPrefab`. Đặt `Amount = 200`.
4. Nhấn Play, quan sát những Cube lần lượt xuất hiện theo các frame; dùng Inspector hoặc log chẩn đoán có kiểm soát để theo dõi `PendingCount` và `LastFrameSteps`.
5. Tăng số lượng lên 600, thử giới hạn bước 5/24/100 trong cùng điều kiện. So sánh frame time với bản tạo toàn bộ trong một lần `Start`.
6. Trong Play Mode, disable `WorkQueue` giữa chừng. Theo code trên, phần chưa xử lý bị hủy; những Cube đã được tạo vẫn còn dưới `PropBatchRoot`. Rời scene hoặc hủy root để dọn các Cube theo vòng đời bạn đã định.

**Giới hạn cố ý của demo:** Prefab đơn giản, không có dependency runtime, xử lý spawn theo tọa độ trục X, không đặt camera tự động. Một prefab enemy thật có thể có `Awake`/`OnEnable`, AI, network state hoặc dependency chưa inject. Nếu `OnEnable` cần session, factory/job phải thiết kế **khởi tạo rõ ràng** trước khi cho gameplay hoạt động; queue chỉ quản lý thời điểm chạy bước, không thay thế quản lý vòng đời component.

### 6.2. Vì sao một bước `Instantiate` vẫn có thể gây spike?

Một prefab có Animator phức tạp, nhiều Collider, script tìm tài nguyên, layout UI hoặc shader/material tạo lúc spawn có thể mất nhiều hơn 1,5 ms. Queue **không thể ngắt giữa chừng** lời gọi `Instantiate`. Khi đó:

- Tối ưu prefab và callback khởi tạo; bỏ tìm kiếm và allocation không cần thiết.
- Tách bước xử lý sau `Instantiate` thành nhiều giai đoạn nếu engine và luật gameplay cho phép.
- **Prewarm object pool** ở màn loading và cấp lại object ở lúc gameplay.
- Giảm số prefab cần tạo, dùng culling/LOD/đại diện đơn giản khi phù hợp.
- Đo bằng Profiler để biết phần nặng nằm ở instantiate, renderer, physics, UI hay script.

Không thể làm cho một thao tác engine nguyên khối trở nên **preemptible** chỉ bằng cách đặt nó vào queue.

## 7. Coroutine: nhường quyền theo frame và theo thời gian

Coroutine là giải pháp gọn khi muốn chia một chuỗi hoạt động. Ví dụ:

```csharp
using System.Collections;
using UnityEngine;

public sealed class CoroutineBatchSpawner : MonoBehaviour
{
    [SerializeField] private GameObject propPrefab;
    [SerializeField, Min(1)] private int total = 200;
    [SerializeField, Min(1)] private int itemsPerFrame = 10;

    private IEnumerator Start()
    {
        if (propPrefab == null)
            yield break;

        for (int i = 0; i < total; i++)
        {
            Instantiate(
                propPrefab,
                transform.position + Vector3.right * i,
                Quaternion.identity,
                transform);

            // Mỗi nhóm N item mới nhường quyền sang frame tiếp theo.
            if ((i + 1) % itemsPerFrame == 0)
                yield return null;
        }
    }
}
```

`yield return null` nhường quyền và tiếp tục ở frame sau theo lịch của Unity. Nó **không tạo thread mới** và không cam kết mức chi phí cố định trên từng frame. Nếu một item giá 1 ms thì 10 item có thể dùng khoảng 10 ms, dù mục tiêu queue là 1,5 ms.

### Khi nào chọn Coroutine thay vì scheduler?

| Nhu cầu | Coroutine | Work queue có ngân sách |
| --- | --- | --- |
| Chạy một chuỗi gameplay ngắn với vài lần đợi | Thường **đơn giản hơn**. | Có thể quá nhiều cấu trúc. |
| Có nhiều hệ thống cùng gửi việc theo thời điểm khác nhau | Khó quản trị ngân sách toàn cục nếu tạo nhiều coroutine độc lập. | **Phù hợp** khi cần một nơi phân bổ CPU. |
| Chỉ giới hạn số item mỗi frame | Dễ triển khai. | Cũng làm được. |
| Giới hạn **thời gian thực tế** theo frame | Phải tự dùng stopwatch, check điểm yield và phối hợp coroutine khác. | Có thể điều phối tập trung. |
| Hủy nhiều job khi unload scene | Cần quản lý coroutine handle và trạng thái dọn dẹp. | Có thể có một điểm `CancelPending`. |
| Thứ tự ưu tiên và backlog | Phải tự triển khai. | Dễ thêm queue/priority/policy. |

**Lưu ý về đợi thời gian:** `WaitForSeconds` dùng thời gian đã chịu `timeScale`, `WaitForSecondsRealtime` dùng thời gian thực. Đây là cách **đợi một khoảng gameplay/real time**, không phải cách tính ngân sách CPU 1,5 ms. Coroutine cũng có quy tắc vòng đời riêng khi GameObject hoặc behaviour bị tắt/hủy; không nên dùng việc disable làm phương án cleanup duy nhất cho tài nguyên do coroutine tạo.

## 8. Bất đồng bộ thật: chuẩn bị dữ liệu nền, áp dụng trong queue main thread

Giả sử game cần tính toán thuần C# để sinh dữ liệu vị trí, sau đó tạo prefab ở những vị trí đó. Có thể chia hai giai đoạn:

```text
Worker thread / Task                 Unity main thread
----------------------               ----------------------
Tính dữ liệu vị trí (không Unity API) -> hàng đợi dữ liệu thread-safe
                                     -> kiểm tra budget mỗi frame
                                     -> áp dụng Transform/Instantiate
                                     -> scene thay đổi an toàn
```

**Không làm trên worker thread:** `GameObject.Find`, `Instantiate`, thay `Transform`, gọi component hoặc truy cập đa số UnityEngine API. Không giả định một API chỉ đọc là thread-safe nếu Unity không cam kết điều đó.

### 8.1. Ví dụ bộ đệm kết quả tính toán thuần

Tạo file **`PreparedDataInbox.cs`** để quan sát quá trình một `Task` sinh dữ liệu thuần và `Update` lấy tối đa một số kết quả/frame. Để ví dụ không vô tình gọi Unity API ở thread nền, worker chỉ tạo số `float`; main thread mới chuyển thành `Vector3` và hiển thị chẩn đoán.

```csharp
using System;
using System.Collections.Concurrent;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public sealed class PreparedDataInbox : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxReadPerFrame = 32;

    private readonly ConcurrentQueue<float> inbox =
        new ConcurrentQueue<float>();

    private CancellationTokenSource cancellation;
    private Task producer;
    private int appliedCount;

    private void Start()
    {
        cancellation = new CancellationTokenSource();
        CancellationToken token = cancellation.Token;

        producer = Task.Run(() =>
        {
            // Không dùng GameObject, Transform, Debug.Log ở thread này.
            for (int i = 0; i < 500; i++)
            {
                token.ThrowIfCancellationRequested();

                // Phép tính C# thuần chỉ minh họa kết quả công việc.
                float x = (i * 0.75f) + (i % 7) * 0.1f;
                inbox.Enqueue(x);
            }
        }, token);
    }

    private void Update()
    {
        int processed = 0;
        int limit = Mathf.Max(1, maxReadPerFrame);

        while (processed < limit && inbox.TryDequeue(out float x))
        {
            // Từ đây đã ở Unity main thread: có thể dùng Unity API.
            Vector3 position = new Vector3(x, 0f, 0f);

            // Demo chỉ đếm, không tạo 500 GameObject hoặc log mỗi item.
            // Trong game: gửi vị trí này tới factory / work queue có budget.
            _ = position;
            processed++;
            appliedCount++;
        }

        if (producer != null && producer.IsFaulted)
        {
            Debug.LogException(producer.Exception, this);
            producer = null;
        }
    }

    private void OnDestroy()
    {
        if (cancellation != null)
        {
            cancellation.Cancel();
            cancellation.Dispose();
            cancellation = null;
        }

        while (inbox.TryDequeue(out _))
        {
            // Bỏ kết quả thuộc session đã kết thúc.
        }
    }
}
```

**Giới hạn quan trọng của ví dụ:**

- `ConcurrentQueue<T>` cho phép producer và consumer ở thread khác nhau trao đổi kết quả; nó không tự giới hạn backlog. Với producer chạy lâu, cần quota như `SemaphoreSlim`, bounded channel hoặc cơ chế chờ khi bộ đệm đầy.
- `maxReadPerFrame` chỉ giới hạn **số kết quả**, không đo thời gian xử lý. Khi mỗi kết quả làm công việc Unity nặng, phải kết hợp với work queue có time budget hoặc dùng điểm kiểm tra `Stopwatch` ngay ở khâu áp dụng.
- Khi destroy GameObject, `Cancel()` gửi yêu cầu hủy; **không có nghĩa worker dừng ngay lập tức**. Code worker phải kiểm tra token và không phát kết quả ảnh hưởng session cũ. `Task` có thể hoàn tất hoặc fault muộn. Trong sản phẩm, cần có nơi quan sát exception, đảm bảo tài nguyên của producer được giải phóng khi task đã hoàn thành và tránh disposing resource đang được sử dụng không đúng cách.
- `Task.Run` cần hỗ trợ runtime/threading của nền tảng đích; với những target có giới hạn (đặc biệt môi trường WebGL hoặc cấu hình không hỗ trợ worker thread như mong muốn), không coi nó là giải pháp phổ quát.
- Khi dùng `async/await` với Unity API, phải xác minh **continuation đang chạy trên Unity main thread**. `ConfigureAwait(false)` hoặc code ở thread pool có thể làm thay đổi ngữ cảnh; không tiếp tục gọi Unity API nếu chưa quay về main thread bằng cơ chế tương thích với phiên bản/runtime của dự án.

Để chuyển ví dụ thành pipeline thực tế, worker chỉ đưa `PreparedSpawnData` thuần vào buffer; main thread đọc theo quota, **đưa job hợp lệ tới `FrameWorkQueue.Enqueue`** rồi để scheduler giới hạn việc `Instantiate`. Nếu queue đầy, consumer phải giữ kết quả hoặc thông báo producer giảm tốc, không được thả mất dữ liệu gameplay quan trọng một cách im lặng.

## 9. Các chính sách hàng đợi ngoài FIFO

### 9.1. FIFO, round-robin và priority

| Chính sách | Hành vi | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **FIFO job trọn gói** | Xử lý xong job đầu rồi mới sang job khác. | Dễ hiểu, bảo đảm thứ tự job. | Một job dài chặn mọi job sau. |
| **Round-robin theo bước** | Mỗi lần cho một job làm một bước rồi về cuối queue. | Các job cùng tiến triển; hợp với tác vụ chia nhỏ. | Job gấp vẫn đợi job nền. |
| **Priority queue** | Job ưu tiên cao được phục vụ trước. | Phù hợp input/UI/gần camera. | Job ưu tiên thấp có thể **starvation**. |
| **Nhiều queue theo ngân sách** | Ví dụ queue UI, spawn, asset apply; mỗi nhóm có quota riêng. | Dễ bảo vệ công việc quan trọng và phân tích. | Cần điều phối tổng ngân sách; quota cộng lại không được vượt phần còn lại của frame. |

Ví dụ game có một job sửa hình ảnh HUD cần hoàn tất ngay và job tạo 300 đạo cụ trang trí chưa cần xuất hiện. Nếu cùng queue round-robin, tác vụ HUD phải chờ. Có thể:

1. Xử lý UI/input thiết yếu trong hệ thống bình thường, không đưa vào queue nền.
2. Có queue **urgent** và queue **background**, dành quota tối thiểu cho cả hai.
3. Ưu tiên item **gần camera** hoặc liên quan gameplay hơn asset ở xa.
4. Dùng **aging**: job chờ quá lâu được tăng độ ưu tiên để không đói vĩnh viễn.

**Không dùng ưu tiên chỉ theo tên class.** Một job có thể thay độ cấp thiết khi camera di chuyển hoặc scene chuẩn bị unload; ưu tiên phải phản ánh nhu cầu hiện tại.

### 9.2. Backpressure: xử lý nhanh hơn tốc độ sinh việc

Giả sử producer thêm 100 bước công việc/frame nhưng queue xử lý trung bình 20 bước/frame:

```text
Mỗi frame: +100 bước đến -20 bước đã xử lý = +80 bước tồn đọng
Sau 100 frame: xấp xỉ 8.000 bước còn chờ
```

Đây là **ví dụ số học**, giả định tốc độ ổn định và không có hủy/bộ đệm khác. Nếu cứ nhận vô hạn, hàng đợi tăng bộ nhớ, độ trễ và có thể lưu reference tới GameObject/scene đã bị unload.

Các cách kiểm soát:

- **Giới hạn đầu vào:** `Enqueue` trả `false` nếu vượt quota; caller phải xử lý từ chối.
- **Hoãn producer:** chỉ gửi lô mới khi queue giảm dưới ngưỡng thấp (*low-water mark*).
- **Coalescing:** nhiều yêu cầu cập nhật **cùng một mục tiêu** được gộp thành giá trị mới nhất. Hợp với cập nhật tiến độ/thanh máu, nhưng **không hợp** với giao dịch phải ghi đủ từng sự kiện.
- **Drop có chủ đích:** bỏ hiệu ứng trang trí ít quan trọng khi quá tải; không bỏ sát thương, dữ liệu save hay thông báo mạng quan trọng.
- **Tách budget:** dùng một queue nhỏ cho công việc gấp, queue nền chỉ chạy khi còn ngân sách.

**Cảnh báo:** Giới hạn queue không có nghĩa có thể âm thầm bỏ mọi công việc. Với dữ liệu gameplay bắt buộc, phải trả lỗi, lưu bền ở nơi thích hợp hoặc yêu cầu hệ thống gọi lại; với VFX có thể cho phép bỏ nếu ngân sách căng.

### 9.3. Công bằng và tránh một item chiếm toàn bộ budget

Round-robin theo `Step` trong ví dụ giúp phân phối lượt giữa các item, nhưng không bảo đảm phân phối đều **thời gian CPU** nếu có item mất 0,1 ms và item khác mất 5 ms. Để tăng công bằng:

- Thiết kế chi phí `Step` nhỏ và gần nhau theo từng loại job.
- Tách nhóm việc nặng thành các bước nhỏ hơn, nếu thuật toán có điểm nhường quyền an toàn.
- Ghi thời gian mỗi loại `Step` bằng Profiler marker và điều chỉnh quota riêng.
- Giới hạn số bước của một job trong một frame nếu cần độ trễ dự đoán được.
- Tránh tác vụ nền chạy liên tục làm giảm phản hồi input, UI hoặc animation.

## 10. Cách chọn kích thước của một bước công việc

“Một bước” không nhất thiết là một GameObject. Nó là **đơn vị công việc có thể hoàn thành mà không cần nhường quyền giữa chừng**.

| Loại việc | Ví dụ một bước tốt | Ví dụ một bước quá lớn |
| --- | --- | --- |
| Tạo prefab | Tạo một prefab đơn giản hoặc một nhóm rất nhỏ đã đo. | Tạo 1.000 prefab có Animator và Collider trong một `Step`. |
| Chuẩn bị dữ liệu bản đồ | Xử lý một phần của mảng tile/chunk. | Tạo toàn bộ terrain lớn, mesh, collider và upload dữ liệu trong một lần. |
| Áp dụng dữ liệu save | Khôi phục một entity và những reference cần thiết. | Tải file, parse, instantiate và kết nối mọi hệ thống trong một `Step` duy nhất. |
| Cập nhật UI list | Tạo/cập nhật vài cell rồi nhường quyền; ưu tiên virtualization. | Tạo vài nghìn UI element và layout rebuild lặp lại. |
| Xử lý sự kiện gameplay | Gộp sự kiện thay thế được hoặc xử lý một batch nhỏ không phá thứ tự. | Bỏ hàng nghìn sự kiện bắt buộc mà không có chính sách. |
| Xây navigation | Tính phần dữ liệu thuần theo chunk; áp dụng kết quả hợp lệ về main thread. | Chạy thuật toán nặng rồi chỉ `yield` khi đã hoàn tất. |

Một số Unity API như thay đổi collider, upload texture, tính mesh phức tạp hoặc nạp asset có phần công việc **không thể chia nhỏ từ mã C#**. Trong trường hợp đó, công cụ thích hợp có thể là API async gốc của Unity, engine job system/Burst khi phù hợp, loading screen hoặc thiết kế nội dung giảm chi phí; work queue không thay thế chúng.

### 10.1. Tiến độ phải biểu diễn đúng

Nếu công việc có 300 bước bằng nhau, có thể tính `progress = processed / 300f`. Nhưng nếu các bước có chi phí rất khác nhau, phần trăm bước không tương ứng phần trăm thời gian. UI loading nên nói rõ tiến độ mang tính **ước lượng**. Nếu xử lý qua nhiều giai đoạn, có thể cho trọng số hợp lý và cập nhật khi có dữ liệu thực tế.

Không nên đợi mọi job hoàn tất mới render một lần: hàng đợi cho phép game **giữ khả năng phản hồi** và hiển thị tiến độ từng phần. Tuy nhiên với nội dung phải xuất hiện đồng bộ (ví dụ mở khóa cánh cửa chỉ sau khi đủ collider), cần **barrier/ready state** rõ ràng trước khi cho người chơi tiếp cận.

## 11. Cancellation và vòng đời scene/prefab

### 11.1. Cancel là dừng lịch, không phải rollback

Một job đã tạo 40 trong số 200 enemy; sau đó người chơi rời scene. `Cancel()` có thể dừng 160 lần tạo còn lại, nhưng 40 enemy đã tạo vẫn tồn tại cho đến khi được scene/factory/pool giải phóng. Vì vậy có hai yêu cầu riêng:

- **Cancellation:** không khởi chạy bước mới, hủy producer và bỏ dữ liệu cũ.
- **Cleanup hoặc rollback:** dọn những tài nguyên đã tạo nếu chúng không còn thuộc scene/session hiện tại.

Không bao giờ mặc định hủy work item đồng nghĩa Unity tự động hủy mọi GameObject được tạo bởi các bước trước.

### 11.2. Gắn công việc với session

Nếu game nạp scene additive, dùng object pool hoặc cho phép restart giữa lúc loading, một job có thể giữ reference thuộc **session cũ**. Ví dụ:

```text
Arena session #12: job chuẩn bị 300 enemy
            |
            +-- người chơi thoát về menu
            |
Menu session #13: job #12 còn nằm trong queue?
                  -> nếu tiếp tục có thể tạo enemy vào scene sai
```

Một thiết kế thực tế gắn **session ID hoặc cancellation token** với mỗi job. `Step` kiểm tra token còn hiệu lực; scheduler hoặc owner xóa công việc khi rời scene. Đối tượng Unity bị hủy có thể so sánh `== null` theo ngữ nghĩa đặc biệt của `UnityEngine.Object`; không dựa vào reference C# còn tồn tại để kết luận GameObject vẫn dùng được.

Ví dụ hợp đồng tối thiểu cho item có token:

```csharp
// Phác thảo, không phải một script hoàn chỉnh:
// IFrameWorkItem.Step():
//   if (cancellationToken.IsCancellationRequested) return true;
//   if (targetSceneOwner == null) return true;
//   ApplyOneSmallStep();
//   return IsFinished;
```

Hệ thống hoàn chỉnh cần xác định quyền sở hữu token/`CancellationTokenSource`, thời điểm `Cancel`, khi nào `Dispose` và ai dọn object đã tạo. Không chia một `CancellationTokenSource` vô thời hạn giữa các session nếu chưa thiết kế reset.

### 11.3. Khi pause không đồng nghĩa hủy

Một số job được phép chạy trong pause:

- Load UI settings, avatar hoặc asset cho menu.
- Chuẩn bị dữ liệu gameplay của vòng tiếp theo trong màn loading.
- Tải dữ liệu mạng không liên quan simulation.

Các job khác nên dừng:

- Sinh enemy để tham gia gameplay đang tạm dừng.
- Tiến hành animation/timer theo thời gian game.
- Cập nhật AI hoặc physics của session đã khóa.

`Time.timeScale = 0` không tự dừng `Update`, stopwatch, coroutine `yield return null` hoặc những tác vụ nền. Hàng đợi cần **chính sách pause tường minh**, như field `runWhenTimeScaleZero` trong ví dụ, hoặc kiểm tra state `GamePhase` của hệ thống game.

## 12. Tính đúng đắn quan trọng không kém hiệu năng

### 12.1. Thứ tự và phụ thuộc giữa các công việc

Không phải mọi job độc lập. Ví dụ:

```text
Load map asset -> tạo collider -> tạo enemy -> bắt đầu AI
```

Nếu scheduler round-robin các bước mà không có ràng buộc, enemy có thể spawn trước khi collider hoặc navigation data sẵn sàng. Cần một trong các cách:

- **Giai đoạn rõ ràng:** chỉ enqueue bước tiếp theo khi bước trước hoàn thành.
- **Ready guard:** job kiểm tra phụ thuộc đã sẵn sàng trước khi chạy bước áp dụng.
- **Dependency graph:** với tác vụ lớn, mô tả quan hệ trước–sau giữa job.
- **Atomic commit:** chuẩn bị dữ liệu riêng rồi chỉ công bố cho gameplay khi toàn bộ nhóm bước bắt buộc hoàn tất.

Việc đặt cùng một queue FIFO không bảo đảm hai **job có nhiều Step** sẽ chạy tuần tự từ đầu đến cuối. Với round-robin, job A và B sẽ xen kẽ; nếu B phụ thuộc việc A hoàn thành, phải có cơ chế rõ ràng ngoài thứ tự enqueue.

### 12.2. Tránh job không idempotent chạy hai lần

`Instantiate`, trừ máu, lưu item hoặc gửi giao dịch mạng là các thao tác có side effect. Nếu gọi lại sau exception hoặc request được gửi hai lần, có thể tạo object/trừ máu hai lần. Khi có retry, cần xác định:

- Job đã hoàn thành bước nào? Có checkpoint không?
- Có idempotency key cho giao dịch quan trọng không?
- Có thể hủy và tạo lại an toàn không?
- Nếu bước tạo object đã thành công nhưng phần đánh dấu “đã xử lý” bị lỗi, retry có tạo object trùng không?

**Không áp dụng retry tự động cho mọi Step lỗi.** Với job ảnh hưởng gameplay hoặc dữ liệu save, phải thiết kế xử lý một lần, kiểm tra trước khi tái thực hiện và có log đủ để phân tích.

### 12.3. Không ép mọi việc vào queue

Input, phản hồi bấm nút, bước vật lý bắt buộc, logic va chạm cần nhất quán hoặc cập nhật camera quan trọng không nên bị trì hoãn tùy tiện chỉ vì queue “tiết kiệm frame”. Queue phù hợp hơn với việc **không bắt buộc xong ngay trong frame hiện tại**, hoặc khi có luật gameplay cho phép từng phần.

Ngược lại, nếu yêu cầu phải tạo chính xác toàn bộ collider trước khi bắt đầu trận, dùng queue trong **loading phase** rồi chuyển trạng thái game sang Ready khi hoàn thành, thay vì để người chơi di chuyển trong khu vực chưa đủ collider.

## 13. Đo hiệu năng và quan sát hàng đợi

### 13.1. Bốn nhóm chỉ số nên theo dõi

| Nhóm | Ví dụ chỉ số | Mục đích |
| --- | --- | --- |
| **Frame time** | CPU main-thread p50/p95/p99, tổng frame time, GPU frame time. | Xác định spike và FPS thực tế. |
| **Queue throughput** | Số step hoàn tất/frame, job hoàn tất/giây. | Xem hệ thống xử lý nhanh đến đâu. |
| **Backlog / latency** | PendingCount, số bước tồn đọng, tuổi job cũ nhất, thời gian từ enqueue tới hoàn thành. | Biết hàng đợi có đang phình và người chơi chờ bao lâu. |
| **Resources/correctness** | GC alloc, RAM, số prefab/collider đã tạo, số việc bị từ chối/hủy/lỗi. | Phát hiện leak, allocation và hệ thống bỏ mất việc. |

Trong ví dụ `FrameWorkQueue`:

- `PendingCount` là số **job/item** còn xếp hàng, không phải tổng bước.
- `LastFrameSteps` là số lần gọi `Step` đã thử trong frame gần nhất, bao gồm bước ném exception.
- `LastFrameWorkMilliseconds` là thời gian thực kể từ lúc vòng xử lý bắt đầu tới khi nó kết thúc; có thể vượt `maxMillisecondsPerFrame` nếu bước cuối tốn quá lâu.
- Không có báo cáo hoàn thành/thời gian chờ của từng job; một hệ thống sản phẩm nên bổ sung kết quả hoàn tất hoặc metrics nếu cần.

Đừng in một log cho từng step của hàng nghìn entity: log có thể tự tạo spike và làm sai phép đo.

### 13.2. Ví dụ số liệu giả định

Giả sử trên một thiết bị Android, game cần sinh 240 prefab trang trí. Bảng sau là **số liệu minh họa**, không phải kết quả đo thật:

| Chỉ số | Tạo tất cả trong `Start` | Work queue, 1,5 ms/frame | Nhận xét |
| --- | ---: | ---: | --- |
| Main-thread frame time p95 khi vào scene | 62 ms | 18 ms | Frame spike được phân bổ, nhưng chưa chắc đạt 60 FPS. |
| Frame time tệ nhất | 120 ms | 25 ms | Một số bước/renderer vẫn có thể gây frame chậm. |
| Thời gian đến khi đủ 240 prefab | 0,12 s trong một spike | 1,1 s rải qua nhiều frame | Thời gian hoàn tất **tăng**. |
| Số prefab cuối cùng | 240 | 240 | Kết quả cuối tương đương nếu không bị hủy. |
| Khả năng nhận input trong quá trình spawn | Có thể giật/đứng hình | Thường mượt hơn | Cần kiểm chứng với cả GPU/UI/physics. |

**Trade-off quan trọng:** queue thường cải thiện **độ mượt** bằng cách giảm spike, nhưng có thể làm **thời gian hoàn thành tổng** dài hơn vì overhead và việc chờ qua nhiều frame. Nếu game có màn tải và cần hoàn tất càng nhanh càng tốt, ngân sách có thể thay đổi theo game phase; không nhất thiết cố giữ 1,5 ms ở mọi nơi.

### 13.3. Cách làm benchmark có thể tái lập

1. Chọn cùng scene, cùng số prefab, cùng camera, quality settings, graphics API và thiết bị.
2. Chạy **Development Build + Profiler** khi cần phân tích CPU/GC; sau đó kiểm tra bản build gần phát hành để loại trừ overhead của profiling.
3. Khởi động vài lần, xét asset loading/warmup; giữ điều kiện pin/nhiệt độ tương đương.
4. Ghi ít nhất vài lần chạy, so sánh p50/p95, max frame, throughput, backlog và thời gian hoàn tất.
5. Dùng Profiler Timeline/CPU Usage để xem `Instantiate`, `BehaviourUpdate`, GC, Physics, Rendering/UI; kiểm tra GPU riêng.
6. Nếu queue vượt budget, tìm **bước chậm** chứ không chỉ giảm `maxStepsPerFrame`.
7. Kiểm tra kết quả gameplay: số object đúng, thứ tự phụ thuộc đúng, không spawn sau unload, không giữ object từ session cũ.

Với ứng dụng hướng 60 FPS, `16,67 ms` là ngân sách cho toàn bộ frame. Nếu phần GPU đã 19 ms, giảm work queue từ 2 ms còn 1 ms không tự đảm bảo đạt 60 FPS. Nếu game đã ổn trên PC nhưng tụt FPS trên điện thoại, quyết định ngân sách phải dựa vào **player build trên thiết bị di động**.

## 14. Bài thực hành: giữ khung hình mượt khi nạp một khu vực

**Bối cảnh giả định:** Game Unity 3D có một khu vực `ForestArena`. Mỗi lần vào khu vực, game tạo 300 prop, 40 enemy và 100 biểu tượng UI nhiệm vụ. Một số enemy dùng Animator/Collider; bản Android mục tiêu 60 FPS, ngân sách toàn frame xấp xỉ 16,67 ms. Tại thời điểm đang tạo, profiler của **một lần chạy giả định** cho thấy frame tệ nhất 75 ms, trong đó phần lớn tập trung ở Instantiate và UI rebuild. Mục tiêu là giảm spike, vẫn tạo đúng số object cần thiết và chỉ cho người chơi bắt đầu khi những collider gameplay bắt buộc đã sẵn sàng.

**Yêu cầu người học:**

1. Chia việc thành ít nhất ba nhóm: **bắt buộc trước Ready**, **có thể rải trong Playing**, **chỉ mang tính trang trí**. Giải thích cách phân chia.
2. Thiết kế queue xử lý tối đa **30 bước/frame** và budget **2 ms/frame** trong giai đoạn Playing; mô tả vì sao vẫn có thể vượt 2 ms.
3. Với 300 prop, nếu scheduler trung bình làm 20 prop/frame và không có job khác, tính số frame tối thiểu để tạo đủ prop và thời gian tương ứng ở 60 FPS. Nêu các giả định.
4. Đề xuất giải pháp xử lý 40 enemy có Animator/Collider mà mỗi bước spawn riêng có thể đã vượt 2 ms.
5. Khi người chơi chuyển sang khu vực khác giữa lúc queue còn 100 prop chưa tạo, mô tả thao tác hủy, cleanup và xử lý kết quả async đến muộn.
6. Đề xuất ít nhất **sáu trường hợp kiểm thử** cho backlog, hủy, pause, scene reload, object pool và frame time trên Android.

### Gợi ý tự đối chiếu (chỉ xem sau khi làm)

**(1)** Collider/nav và object ảnh hưởng gameplay ngay ở đầu trận phải tạo trong loading/ready phase hoặc có barrier xác nhận sẵn sàng. Prop trang trí và UI không thiết yếu có thể chia nhỏ nếu xuất hiện muộn không gây khó hiểu; UI quan trọng cho người chơi cần sẵn trước khi cho input.

**(2)** Check `elapsedMs < 2` trước mỗi `Step` cùng `steps < 30`. Nếu một `Step` mất 6 ms, frame vẫn có thể vượt 2 ms vì không thể ngắt `Step` đang chạy.

**(3)** `ceil(300 / 20) = 15` frame. Ở 60 FPS lý tưởng, `15 / 60 = 0,25` giây. Đây là ước lượng không gồm overhead, chờ scene, các job khác hoặc frame chậm; queue bắt đầu ở frame nào và thời gian hiển thị thực tế có thể khác.

**(4)** Prewarm pool lúc loading, giảm chi phí prefab, dùng cấu hình Animator/Collider phù hợp, tách giai đoạn setup nếu hợp lệ; đo lại Profiler. Queue không làm một lời gọi Instantiate 6 ms trở thành 2 ms.

**(5)** Hủy pending job và nguồn dữ liệu thuộc session cũ, bỏ kết quả đến muộn theo token/ID, giải phóng các GameObject đã tạo nhưng không còn cần. Không nhầm cancel với rollback.

**(6)** Test 300 prop bình thường; producer nhiều hơn consumer để thử backpressure; pause/resume; unload scene khi còn pending; spawn từ pool nhiều lượt; giả lập một Step lỗi; kết quả async đến sau khi scene hủy; Development Build Android đo CPU/GPU p95 và RAM. Kết quả đạt khi không có work item vượt quyền sở hữu, số object đúng, không memory leak và frame time đáp ứng tiêu chí dự án.

## 15. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng Coroutine nhưng frame vẫn giật | Một vòng lặp lớn chạy **trước** khi `yield` hoặc `Instantiate` đơn lẻ quá nặng. | Chia nhỏ giữa các `yield`, tối ưu prefab, dùng time budget/pool. |
| Queue đặt 2 ms nhưng đo thấy 8 ms | Một `Step` cuối có thể kéo dài 8 ms; budget chỉ kiểm tra trước bước. | Làm bước nhỏ hơn hoặc dùng API/thiết kế công việc khác. |
| Queue tăng mãi | Producer nhanh hơn consumer, không có quota. | Thêm backpressure, coalescing, điều chỉnh tốc độ producer. |
| Input vẫn lag dù queue có budget | Phần còn lại của frame đã quá tải, hoặc một job cản main thread. | Đo toàn frame, dành ngân sách cho gameplay, hạ background budget. |
| Công việc bị mất khi queue đầy | Caller bỏ qua `Enqueue == false`. | Chọn retry/buffer/báo lỗi hoặc drop có chủ đích theo mức quan trọng. |
| UI cập nhật sau một giây dù người chơi vừa bấm | Tác vụ UI gấp đang đứng sau hàng trăm job nền. | Dành ưu tiên/budget cho việc cần phản hồi ngay. |
| Job spawn vào scene cũ sau khi unload | Không hủy job, không kiểm tra owner/session, async callback đến muộn. | Hủy theo session, check reference/token, cleanup đúng owner. |
| Game pause nhưng queue vẫn chạy | `Update` và stopwatch không bị `timeScale = 0` dừng tự động. | Chính sách pause rõ ràng ở scheduler. |
| Spawn entity rồi AI chạy trước data ready | Round-robin làm các job phụ thuộc xen kẽ; prefab active chạy `OnEnable` sớm. | Bootstrap/Initialize/barrier; đừng dùng thứ tự queue thay guard. |
| Tạo rất nhiều Task gây tốn RAM/CPU | Mỗi item nhỏ tạo một Task mới hoặc producer không có giới hạn. | Dùng ít worker phù hợp, buffer bounded, gom công việc thuần. |
| Task nền báo UnityException | Gọi UnityEngine API từ worker thread. | Chỉ tính dữ liệu thuần ở nền, apply qua main-thread queue. |
| Build Android chậm dù Editor mượt | Phần cứng/GC/GPU/physics khác hoặc thiết lập build khác. | Đo trên thiết bị, phân tích profiler thay vì dựa vào Editor. |

## 16. Checklist áp dụng work queue vào dự án

- [ ] Đã xác định công việc **có thể hoàn thành muộn** mà không phá luật gameplay.
- [ ] Mỗi `Step` có ranh giới công việc đủ nhỏ; không có vòng lặp vô hạn hay chờ blocking.
- [ ] Có **cả giới hạn số bước và giới hạn thời gian thực tế mỗi frame**; đã hiểu rủi ro bước đơn lẻ vượt budget.
- [ ] Có quota/backpressure khi producer tạo việc nhanh hơn consumer.
- [ ] Queue không bị dùng trực tiếp từ thread nền nếu không có cơ chế đồng bộ.
- [ ] Các Unity API thao tác scene/GameObject/prefab/Renderer chạy trên main thread.
- [ ] Coroutine/Task/async được lựa chọn theo bản chất công việc; không nhầm `yield`/`await` với chạy trên thread khác.
- [ ] Từng job có chủ sở hữu, session và đường hủy/cleanup rõ.
- [ ] Job phụ thuộc có barrier/guard; không giả định round-robin FIFO job đảm bảo hoàn thành theo thứ tự.
- [ ] Đã có chính sách priority/fairness để tác vụ nền không chặn input/UI quan trọng.
- [ ] Pause và time scale được xử lý tường minh, không dùng `deltaTime` để đo CPU.
- [ ] Có đo backlog, throughput, độ trễ, exception và tài nguyên runtime.
- [ ] Đã thử quá tải, job lỗi, unload scene, async trả muộn, pool và build trên thiết bị đích.
- [ ] Đã so sánh p95/max frame time **cùng** thời gian hoàn tất để tránh tối ưu một chỉ số rồi làm hỏng trải nghiệm khác.

**Ghi nhớ:** Work queue không làm biến mất chi phí và không tự tạo xử lý song song. Nó cho phép **lập lịch những phần việc có thể trì hoãn**, giữ ngân sách cho frame hiện tại và kiểm soát backlog, độ ưu tiên cùng vòng đời. Trong Unity, thiết kế đúng là chia nhỏ công việc, chỉ thao tác Unity API trên main thread, bảo vệ dependency và cancellation, rồi dùng Profiler để điều chỉnh ngân sách phù hợp với scene/prefab và thiết bị phát hành thật.

## Tài liệu tham khảo

- [Unity Manual — Time and Frame Rate Management](https://docs.unity3d.com/Manual/TimeFrameManagement.html): frame, `deltaTime`, fixed timestep và thời gian trong Unity.
- [Unity Manual — Coroutines](https://docs.unity3d.com/Manual/Coroutines.html): coroutine, điểm `yield` và hành vi trên main thread.
- [Unity Scripting API — Time.unscaledDeltaTime](https://docs.unity3d.com/ScriptReference/Time-unscaledDeltaTime.html): thời gian không nhân với `timeScale`.
- [Unity Scripting API — Time.timeScale](https://docs.unity3d.com/ScriptReference/Time-timeScale.html): tác động của pause/time scaling.
- [Unity Scripting API — MonoBehaviour.Update](https://docs.unity3d.com/ScriptReference/MonoBehaviour.Update.html): vòng cập nhật của behaviour.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): kiểm tra thời gian CPU/GPU, bộ nhớ và hiệu năng.
- [Unity Manual — Job System](https://docs.unity3d.com/Manual/JobSystem.html): xử lý song song theo công cụ của Unity khi phù hợp.
- [Microsoft Learn — Stopwatch](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.stopwatch): đồng hồ đo elapsed time trong .NET.
- [Microsoft Learn — ConcurrentQueue<T>](https://learn.microsoft.com/en-us/dotnet/api/system.collections.concurrent.concurrentqueue-1): hàng đợi trao đổi dữ liệu an toàn giữa các thread.
- [Microsoft Learn — CancellationToken](https://learn.microsoft.com/en-us/dotnet/api/system.threading.cancellationtoken): phối hợp hủy công việc bất đồng bộ.

> API, cách lập lịch coroutine/async, hỗ trợ thread trên từng target và tên marker Profiler có thể thay đổi theo phiên bản Unity/package. Trước khi áp dụng cho sản phẩm, hãy đối chiếu tài liệu đúng bản Editor/runtime, thiết kế vòng đời scene và kiểm tra bằng player build trên thiết bị đích.
