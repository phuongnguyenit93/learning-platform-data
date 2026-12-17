# Phân biệt công việc trên luồng chính với công việc có thể xử lý nền

## 1. Bài toán: một tác vụ nặng có thể làm cả game đứng hình

Trong Unity, người chơi mong đợi nhân vật phản hồi input, vật lý vận hành, animation chạy, hình ảnh được render và âm thanh tiếp tục phát đều đặn. Thế nhưng chỉ một đoạn code duyệt hàng triệu điểm tìm đường, đọc một lượng lớn dữ liệu hoặc dựng cấu trúc màn chơi cũng có thể khiến game khựng lại nếu tất cả được làm trong một lần gọi trên **luồng chính (main thread)**.

Để thiết kế game có hiệu năng trên thiết bị đích, cần trả lời hai câu hỏi riêng:

1. **Công việc này có cần truy cập trạng thái và API Unity trên main thread không?**
2. **Công việc này có bắt buộc hoàn thành trong cùng một frame không, hay có thể chia nhỏ/chờ bất đồng bộ/xử lý trên worker thread?**

Ví dụ: người chơi mở bản đồ. Ta cần đọc vị trí các GameObject trong Scene, phân tích một mảng ô để tìm đường rồi hiển thị tuyến đường bằng các Sprite/LineRenderer. **Đọc `Transform.position` và cập nhật Renderer** thuộc phần phải thực hiện trên main thread. **Tính đường đi từ bản sao dữ liệu số thuần C#** có thể là ứng viên xử lý nền, tùy tính chất thuật toán và hỗ trợ của nền tảng.

Bài học này tập trung vào **ranh giới công việc của main thread và background work**, nằm trong chủ đề thời gian và bất đồng bộ của module `GAME_UNITY`. Các ví dụ dùng C#, MonoBehaviour, giao diện đơn giản và công cụ Profiler; nguyên tắc áp dụng được khi tổ chức Scene, Prefab, vật lý, hình ảnh, âm thanh và quản lý tài nguyên.

Sau bài học, bạn có thể:

- Nhận biết công việc phải chạy trên main thread và dữ liệu có thể tính toán bằng C# ngoài main thread.
- Phân biệt `Update`/`FixedUpdate`, coroutine, `async/await`, `Task.Run` và Job System.
- Tách một thao tác thành **thu thập dữ liệu Unity → xử lý dữ liệu độc lập → áp dụng kết quả lên Unity**.
- Viết ví dụ không khóa frame, có xử lý lỗi và hủy công việc khi MonoBehaviour bị tắt.
- Đo tác động lên frame time và tránh các giả định sai về khả năng chạy đa luồng của thiết bị đích.

## 2. Main thread thực hiện những gì?

Unity có một vòng lặp engine theo frame. Phần lớn script `MonoBehaviour` gắn với GameObject được gọi từ **luồng chính Unity** theo các giai đoạn của Player Loop. Tại đây game xử lý trạng thái Scene, GameObject, Component, các callback của script và nhiều thao tác giao tiếp với hệ thống engine.

Ví dụ các tác vụ **nên thực hiện trên main thread** trừ khi tài liệu của đúng API nói rõ hỗ trợ đa luồng:

| Tác vụ | Lý do |
| --- | --- |
| `Instantiate` / `Destroy` GameObject hoặc Component | Thay đổi cấu trúc đối tượng Unity và vòng đời trong Scene. |
| Đọc/ghi `Transform.position`, bật/tắt GameObject, chỉnh `Renderer` | Truy cập các đối tượng `UnityEngine.Object` và trạng thái engine. |
| Thao tác `Rigidbody2D`, `Collider2D`, callback trigger/collision | Tương tác với hệ thống vật lý Unity; callback gameplay thông thường chạy theo vòng lặp Unity. |
| Tạo/hủy Scene, gọi `SceneManager.LoadSceneAsync` | API điều phối tài nguyên và đối tượng do Unity quản lý. |
| Đổi `TMP_Text.text`, `Button.interactable`, điều khiển UI | Cập nhật Component và hệ thống giao diện Unity. |
| Thay `AudioSource.clip`, `Play()`, `Stop()` | Điều khiển đối tượng âm thanh của engine. |
| Tạo `Texture2D`, upload dữ liệu texture, gán `Mesh`/`Material` | Thao tác tài nguyên thuộc engine; một số API có đường xử lý không đồng bộ chuyên dụng nhưng không mặc định thread-safe. |

**Không suy luận rằng một hàm an toàn trên worker chỉ vì nó không trực tiếp vẽ lên màn hình.** Ví dụ đọc một GameObject để lấy kích thước, truy vấn hierarchy hoặc lấy Component vẫn liên quan tới Unity API. Với API có hỗ trợ thread-safe đặc biệt, hãy xem hợp đồng của chính API đó trước khi dùng.

### Frame và ngân sách thời gian

Nếu mục tiêu là 60 FPS, một frame có ngân sách xấp xỉ `1000 / 60 = 16,67 ms` cho **toàn bộ công việc**, không phải riêng script của ta. Với 30 FPS, con số tương ứng là khoảng `33,33 ms`. Hệ thống render, vật lý, animation, audio, GC, giao tiếp GPU và những thread khác đều ảnh hưởng đến trải nghiệm thực tế.

Nếu một thuật toán chiếm 45 ms trên main thread trong một frame, việc các frame trước đạt 60 FPS không giúp che được tình trạng khựng tại frame đó. Mục tiêu khi phân loại công việc là **giảm thời gian main thread bị chiếm liên tục**, chứ không chỉ làm tổng số phép tính nhỏ đi.

## 3. Những cơ chế có tên “async” nhưng không giống nhau

| Cơ chế | Thường chạy ở đâu? | Có tự tạo worker thread không? | Trường hợp thích hợp |
| --- | --- | --- | --- |
| `Update` | Main thread | **Không** | Đọc input, điều khiển gameplay, áp dụng thay đổi mỗi frame. |
| `FixedUpdate` | Main thread trong vòng lặp vật lý thông thường | **Không** | Bước cập nhật logic vật lý với fixed timestep. |
| Coroutine (`IEnumerator` và `yield return`) | Code coroutine tiếp tục trên main thread trong các lần Player Loop gọi | **Không** | Chia thao tác qua nhiều frame; chờ thời gian hoặc chờ AsyncOperation. |
| `async` / `await` | Phụ thuộc công việc được `await` và ngữ cảnh tiếp tục | **Không nhất thiết** | Chờ I/O hoặc Task mà không chặn main thread. |
| `Task.Run` | Yêu cầu chạy delegate trên ThreadPool khi môi trường hỗ trợ | **Có thể dùng worker thread** | Tính toán C# thuần, CPU-bound, dữ liệu tách khỏi Unity API. |
| Unity Job System (+ Burst nếu dùng) | Hệ thống lập lịch job chuyên dụng của Unity; có thể phân phối lên worker threads | **Có** trên cấu hình hỗ trợ | Tính toán song song trên dữ liệu có kiểu/layout phù hợp, kiểm soát quyền truy cập bộ nhớ. |
| `SceneManager.LoadSceneAsync` / engine async APIs | Unity tự quản lý tiến trình load; một phần công việc vẫn chạy trên main thread | **Không phải giấy phép chạy mọi Unity API ngoài main thread** | Tải Scene, tài nguyên theo API chuyên dụng mà không khóa toàn bộ vòng chờ. |

Một phương thức có từ khóa `async` **không tự chạy nền**. Chẳng hạn:

```csharp
public async System.Threading.Tasks.Task ExampleAsync()
{
    // Nếu được gọi từ main thread, vòng lặp này vẫn chạy
    // trên main thread cho đến lần await thực sự chưa hoàn thành.
    for (int i = 0; i < 100000000; i++)
    {
        // Tính toán đồng bộ, chưa chuyển sang worker.
    }

    await System.Threading.Tasks.Task.Delay(100);
}
```

Vòng lặp có thể làm đứng hình trước khi tới `await`. Lệnh `Task.Delay` là cơ chế **chờ theo thời gian** không cần khóa thread trong thời gian chờ, chứ không phải cách đẩy tính toán trước đó sang worker.

Tương tự, coroutine không tự tạo thread. Mã trong coroutine vẫn có thể gây khựng nếu thực hiện một vòng lặp nặng mà không `yield`.

## 4. `Update`, `FixedUpdate` và thời gian game không phải đa luồng

Unity gọi `Update` theo frame; `Time.deltaTime` cung cấp thời gian đã được scale giữa những lần cập nhật phù hợp. Điều này hữu ích cho chuyển động theo thời gian:

```csharp
using UnityEngine;

public sealed class SimpleMover : MonoBehaviour
{
    [SerializeField] private float unitsPerSecond = 3f;

    private void Update()
    {
        transform.position += Vector3.right *
                              (unitsPerSecond * Time.deltaTime);
    }
}
```

Ví dụ dùng `Transform` cho chuyển động đơn giản không dựa trên Rigidbody. Nếu vật thể được điều khiển bằng physics, hãy thiết kế thao tác tại bước vật lý thích hợp, ví dụ `Rigidbody2D.MovePosition` từ `FixedUpdate` theo yêu cầu component.

`FixedUpdate` có lịch gọi theo **fixed timestep**, có thể được gọi 0, 1 hoặc nhiều lần trong một frame hiển thị khi engine cần bù bước vật lý. Nó **không phải một thread chạy song song** với `Update` chỉ vì có nhịp thời gian khác. `Time.fixedDeltaTime` là bước thời gian cấu hình cho mô phỏng; việc sửa `Time.timeScale` ảnh hưởng tới nhịp thời gian game và các hoạt động phụ thuộc scaled time.

| Nhu cầu | Lựa chọn thường dùng | Ghi chú |
| --- | --- | --- |
| Điều khiển/tác động nhìn thấy theo frame | `Update` + `Time.deltaTime` | Không phụ thuộc cứng vào số FPS. |
| Tác động lực/vận tốc và tương tác vật lý | `FixedUpdate` + Rigidbody API thích hợp | Không giả định FixedUpdate chạy trên worker. |
| Bộ đếm thời gian gameplay có thể tạm dừng | Thời gian đã scale, ví dụ `Time.deltaTime`, `WaitForSeconds` | Bị ảnh hưởng bởi `Time.timeScale`. |
| UI loading hoặc đồng hồ vẫn chạy khi pause | `Time.unscaledDeltaTime` / `WaitForSecondsRealtime` | Không bị `Time.timeScale` làm chậm theo cách scaled time. |
| Tác vụ CPU độc lập cần hoàn thành trên nền tảng hỗ trợ threads | `Task.Run` hoặc Job System | Phải tránh Unity API trên worker. |

Lưu ý: `Time.timeScale = 0` không có nghĩa “mọi hoạt động trong ứng dụng dừng”. Các quá trình không dùng scaled time, luồng công việc nền và một số callback vẫn có thể tiếp tục. Thiết kế hệ thống Pause cần quyết định từng phần nào được phép chạy.

## 5. Coroutine: chia việc trên main thread qua nhiều frame

Nếu công việc **bắt buộc dùng Unity API** hoặc chạy trên nền tảng không cho worker threads, có thể chia nhỏ thành nhiều lần cập nhật. Mỗi lần xử lý một phần rồi `yield return null` để trả quyền cho vòng lặp Unity.

### 5.1. Coroutine chờ không khóa frame

```csharp
using System.Collections;
using UnityEngine;

public sealed class DelayEffect : MonoBehaviour
{
    [SerializeField] private GameObject effectObject;

    public void Begin()
    {
        StartCoroutine(ShowAfterDelay());
    }

    private IEnumerator ShowAfterDelay()
    {
        yield return new WaitForSeconds(2f);
        // Khi tiếp tục, đang ở main thread trong lịch coroutine Unity.
        if (effectObject != null)
            effectObject.SetActive(true);
    }
}
```

`WaitForSeconds` dùng scaled time, trong khi `WaitForSecondsRealtime` dùng unscaled time. Chờ bằng coroutine là **không bận chờ**; mã được Unity gọi lại vào thời điểm thích hợp. Độ chính xác kích hoạt phụ thuộc frame và thời điểm bắt đầu chờ, nên không xem nó là bộ hẹn giờ thời gian thực có độ chính xác tuyệt đối.

### 5.2. Chia xử lý bằng giới hạn thời gian mỗi frame

Ví dụ cần đếm số nguyên tố từ 2 đến một giới hạn. Đây là bài toán CPU-bound thuần C#, dùng để minh họa thời gian; không phải thuật toán tối ưu sản xuất. Nếu muốn vẫn xử lý **trên main thread**, ta dành khoảng 2 ms mỗi frame rồi trả quyền cho Unity.

```csharp
using System.Collections;
using System.Diagnostics;
using UnityEngine;

public sealed class SlicedPrimeCounter : MonoBehaviour
{
    [SerializeField, Range(1000, 1000000)]
    private int maxNumber = 200000;

    private Coroutine running;

    public void StartCounting()
    {
        if (running != null) StopCoroutine(running);
        running = StartCoroutine(CountInSlices());
    }

    private IEnumerator CountInSlices()
    {
        int count = 0;
        Stopwatch timer = Stopwatch.StartNew();

        for (int value = 2; value <= maxNumber; value++)
        {
            if (IsPrime(value)) count++;

            if (timer.Elapsed.TotalMilliseconds >= 2.0)
            {
                yield return null; // Trả frame cho Unity.
                timer.Restart();  // Đo lại ngân sách của lần tiếp tục.
            }
        }

        UnityEngine.Debug.Log("Số nguyên tố: " + count, this);
        running = null;
    }

    private static bool IsPrime(int number)
    {
        for (int divisor = 2; divisor <= number / divisor; divisor++)
        {
            if (number % divisor == 0) return false;
        }
        return number >= 2;
    }

    private void OnDisable()
    {
        if (running == null) return;
        StopCoroutine(running);
        running = null;
    }
}
```

Ở đây `StopCoroutine` là thao tác dừng có chủ đích khi MonoBehaviour bị vô hiệu hóa. Một coroutine được khởi chạy từ MonoBehaviour thường bị dừng khi GameObject mang nó bị vô hiệu hóa hoặc bị hủy; **chỉ đặt `enabled = false` trên MonoBehaviour không tự dừng coroutine đã chạy**, nên quản lý rõ `OnDisable` vẫn hữu ích.

Giới hạn 2 ms là mục tiêu thực hành chứ không phải bảo đảm tuyệt đối: một bước tính riêng lẻ có thể lâu hơn ngưỡng, cách đo `Stopwatch` có overhead và toàn frame còn nhiều công việc khác. Nếu cần ngắn hơn, chia nhỏ vòng bên trong hoặc tối ưu thuật toán.

**Ưu điểm:** thuật toán vẫn chạy ở main thread theo từng phần, có thể cập nhật tiến độ giữa các `yield` và không đòi hỏi hỗ trợ đa luồng. **Nhược điểm:** tổng số phép tính vẫn chiếm ngân sách main thread và mất nhiều frame để hoàn tất; một phép tính nặng không thể cắt giữa chừng sẽ vẫn gây khựng.

## 6. `Task.Run`: xử lý nền cho dữ liệu C# độc lập

Một phép tính CPU-bound như tìm đường trên mảng ô, phân tích dữ liệu save đã đọc, lọc danh sách lớn hoặc xử lý số học có thể được đưa sang ThreadPool khi nền tảng mục tiêu có hỗ trợ thread.

**Điều kiện quan trọng:** worker nhận một **snapshot dữ liệu thuần C#**, không đọc/chỉnh GameObject, Transform, Scene hoặc Component Unity trong lúc tính toán.

```mermaid
flowchart LR
    A[Main thread: đọc dữ liệu từ Unity] --> B[Snapshot độc lập: số, mảng, DTO]
    B --> C[Worker thread: thuật toán C# thuần]
    C --> D[Kết quả: số, mảng, DTO]
    D --> E[Main thread: kiểm tra vòng đời và áp dụng vào Unity]
```

Việc tạo snapshot có thể cần thêm bộ nhớ và thời gian sao chép. Với công việc rất nhỏ, overhead `Task.Run`, đồng bộ và cấp phát có thể lớn hơn chi phí tính ngay trên main thread. Do đó, không xem “chạy nền” là tối ưu mặc định cho mọi phép tính.

### 6.1. Mẫu tính số nguyên tố khi người chơi nhấn nút

Trong một Scene có Canvas, tạo Button `Calculate` và TextMeshPro UI text `Result`. Gắn script sau lên một GameObject đang active, gán hai trường trong Inspector:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class BackgroundPrimeCounter : MonoBehaviour
{
    [SerializeField] private Button calculateButton;
    [SerializeField] private TMP_Text resultText;
    [SerializeField, Range(1000, 1000000)]
    private int maxNumber = 200000;

    private CancellationTokenSource currentRequest;

    private void OnEnable()
    {
        if (calculateButton != null)
            calculateButton.onClick.AddListener(OnCalculateClicked);
    }

    private void OnDisable()
    {
        if (calculateButton != null)
            calculateButton.onClick.RemoveListener(OnCalculateClicked);

        // Ra tín hiệu dừng; hàm async sẽ xử lý hoàn tất và Dispose.
        currentRequest?.Cancel();
    }

    // async void chỉ dùng vì Button.onClick yêu cầu callback void.
    // Mọi exception có thể xảy ra được bắt trong chính callback này.
    private async void OnCalculateClicked()
    {
        if (currentRequest != null) return;

        var request = new CancellationTokenSource();
        currentRequest = request;

        // Chụp dữ liệu từ Inspector trên main thread trước khi chạy nền.
        int limit = Mathf.Clamp(maxNumber, 1000, 1000000);
        CancellationToken token = request.Token;

        try
        {
            if (resultText != null)
                resultText.text = "Đang tính...";

            int count = await Task.Run(
                () => CountPrimes(limit, token),
                token);

            // Sau await, với ngữ cảnh Unity main thread đã được capture,
            // ta quay lại main thread để cập nhật UI.
            if (!token.IsCancellationRequested &&
                isActiveAndEnabled && resultText != null)
            {
                resultText.text = "Số nguyên tố: " + count;
            }
        }
        catch (OperationCanceledException)
        {
            // Bị hủy khi MonoBehaviour bị tắt: không cập nhật UI cũ.
        }
        catch (Exception error)
        {
            // Đoạn catch này chạy sau khi quay về ngữ cảnh main thread.
            if (isActiveAndEnabled && resultText != null)
                resultText.text = "Có lỗi khi tính toán.";

            UnityEngine.Debug.LogException(error, this);
        }
        finally
        {
            if (ReferenceEquals(currentRequest, request))
                currentRequest = null;

            request.Dispose();
        }
    }

    // Hàm này được gọi trên ThreadPool: chỉ dùng dữ liệu C#/.NET.
    private static int CountPrimes(int limit, CancellationToken token)
    {
        int count = 0;

        for (int number = 2; number <= limit; number++)
        {
            // Kiểm tra hủy định kỳ, không phải ở mọi phép chia.
            if ((number & 255) == 0)
                token.ThrowIfCancellationRequested();

            bool prime = true;
            for (int divisor = 2; divisor <= number / divisor; divisor++)
            {
                if (number % divisor == 0)
                {
                    prime = false;
                    break;
                }
            }

            if (prime) count++;
        }

        token.ThrowIfCancellationRequested();
        return count;
    }
}
```

**Ranh giới được tôn trọng trong mẫu:**

1. `OnCalculateClicked` nhận sự kiện UI trên main thread, đọc `maxNumber` và tạo `CancellationTokenSource`.
2. `Task.Run` nhận **chỉ** số `limit` và `token`, chạy `CountPrimes` thuần C#; không gọi `UnityEngine` trong worker.
3. `await` không chặn main thread trong lúc đợi `Task` hoàn tất; game có thể tiếp tục xử lý các frame.
4. Trong cách gọi thông thường từ Button của Unity, Unity cung cấp `SynchronizationContext` cho main thread; `await` mặc định capture ngữ cảnh này để phần tiếp theo được thực hiện trên main thread. **Không** dùng `ConfigureAwait(false)` ở đoạn cần cập nhật Unity UI nếu chưa có cơ chế chuyển về main thread riêng.
5. `OnDisable` chỉ phát tín hiệu hủy. Worker kiểm tra token và thoát khi có thể; mã tiếp tục sau `await` kiểm tra token và `isActiveAndEnabled` trước khi chạm UI.
6. `finally` giải phóng `CancellationTokenSource` sau khi thao tác kết thúc, kể cả khi có lỗi hoặc bị hủy.

**Giới hạn mẫu:** đây là ví dụ đơn giản cho một request tại một thời điểm. Nếu tắt rồi bật Component cực nhanh, request cũ có thể chưa hoàn tất và nút mới chưa được nhận cho đến khi callback cũ dọn xong. Trong sản phẩm cần cho phép nhiều request song song hoặc thay request cũ tức thì, dùng mã yêu cầu (generation ID), cơ chế hủy có quản lý và ownership rõ ràng.

### 6.2. Không chuyển nguyên Component sang worker

**Sai:**

```csharp
// Có nguy cơ truy cập Unity API ngoài main thread.
await Task.Run(() =>
{
    Vector3 p = transform.position;
    transform.position = p + Vector3.right;
});
```

**Đúng hướng:** đọc snapshot trên main thread, tính dữ liệu mới bên worker, rồi mới áp dụng trở lại main thread:

```csharp
// Đoạn minh họa trong một phương thức async gọi từ main thread.
Vector3 startPosition = transform.position;
float x = startPosition.x;
float y = startPosition.y;

// Worker chỉ dùng số thực thuần C#, không dùng transform.
float nextX = await Task.Run(() => x + 100f);

// Sau await thông thường đã quay lại Unity main context.
if (this != null && gameObject.activeInHierarchy)
    transform.position = new Vector3(nextX, y, startPosition.z);
```

Ví dụ tính một phép cộng nhỏ như trên **không nên dùng Task.Run trong thực tế**, vì overhead lớn hơn công việc; đoạn code chỉ minh họa **ranh giới an toàn**. Với dữ liệu lớn, hãy snapshot mảng/struct thuần C#, tránh giữ hoặc sửa đồng thời cùng một `List<T>` đang được gameplay dùng trên main thread.

### 6.3. Biến dùng chung và lỗi race condition

Hai thread cùng ghi một `Dictionary`/`List` hoặc cùng tăng một biến mà không đồng bộ có thể tạo ra kết quả sai, exception hoặc trạng thái khó tái hiện. Một số cấu trúc có cơ chế đồng bộ riêng như `ConcurrentQueue<T>`; nếu cần, có thể dùng queue để chuyển **dữ liệu thuần** từ worker về main thread rồi áp dụng trong `Update`. Nhưng queue và các primitive đồng bộ không làm Unity API tự thread-safe.

Ưu tiên cho mỗi tác vụ nền một bản snapshot **không thay đổi trong suốt phép tính**, và trả về kết quả riêng. Khi cần nhiều request cùng lúc, xác định kết quả nào còn hợp lệ nếu Scene/Player/input đã đổi trong thời gian xử lý.

## 7. `async/await` với I/O: chờ khác với tính CPU

Tải file, gửi HTTP request hoặc đợi một API engine hoàn tất không giống thuật toán CPU-bound:

| Công việc | Đặc điểm | Lựa chọn thường dùng |
| --- | --- | --- |
| Đọc dữ liệu nhỏ đã nằm trong RAM | Hoàn thành rất nhanh | Làm đồng bộ ở nơi thích hợp; không tạo thread chỉ để sao chép vài byte. |
| Tính tìm đường trên bản đồ lớn | CPU-bound | Worker `Task.Run` hoặc Job System nếu dữ liệu độc lập; coroutine chia frame nếu cần chạy main. |
| Đợi phản hồi từ mạng | I/O-bound | API mạng không đồng bộ như `UnityWebRequest.SendWebRequest`; không bận chờ trong `Update`. |
| Tải một Scene | Unity engine operation | `SceneManager.LoadSceneAsync` và đợi `AsyncOperation`. |
| Hiện thanh tiến độ | Tương tác Unity UI | Main thread; cập nhật theo frame/tiến độ đã có. |
| Tính toán trên `NativeArray` với Job System | Data-oriented computation | Lập lịch Job/Burst phù hợp, hoàn thành trước khi đọc kết quả. |

**Không cần bọc mọi lời gọi `UnityWebRequest` hay `LoadSceneAsync` bằng `Task.Run`.** Các API engine đã cung cấp cơ chế bất đồng bộ riêng; đẩy cả lời gọi Unity API sang worker có thể vi phạm ranh giới thread.

### Ví dụ tải UI Scene mà không khóa vòng chờ

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class AdditiveSceneLoader : MonoBehaviour
{
    public void LoadHud()
    {
        StartCoroutine(LoadHudRoutine());
    }

    private IEnumerator LoadHudRoutine()
    {
        Scene scene = SceneManager.GetSceneByName("GameplayUI");
        if (scene.IsValid() && scene.isLoaded) yield break;

        AsyncOperation operation = SceneManager.LoadSceneAsync(
            "GameplayUI", LoadSceneMode.Additive);

        if (operation == null) yield break;

        yield return operation; // Unity tiếp tục công việc ở các frame.

        // Sau khi operation hoàn thành, có thể bind HUD trên main thread.
        Debug.Log("Đã tải GameplayUI.", this);
    }
}
```

Trong ví dụ, GameObject chứa loader phải tiếp tục tồn tại trong thời gian chờ. Nếu loader nằm trong Scene bị dỡ bởi một lần load `Single`, coroutine của nó có thể không tiếp tục đến dòng cuối; khi cần điều phối xuyên Scene, dùng manager có vòng đời phù hợp. Tên Scene phải có trong danh sách Scene được cấu hình để build.

Với `LoadSceneAsync`, việc tải không đồng nghĩa khung hình hoàn toàn miễn phí: kích hoạt Scene có thể gây spike do tạo object, `Awake`/`OnEnable`, tải asset hoặc khởi tạo hệ thống. Cần đo phần việc đó thay vì cho rằng chữ “Async” loại bỏ mọi chi phí main thread.

## 8. Hủy, lỗi và vòng đời MonoBehaviour

GameObject có thể bị `Destroy`, Scene bị unload, nút bị ẩn hoặc Player respawn trong lúc một tác vụ còn chạy. Vì vậy, bất đồng bộ phải có **người sở hữu** và một quy tắc hủy.

### Ba trường hợp thường gặp

| Sự kiện | Tác động cần thiết |
| --- | --- |
| UI tắt hoặc Component bị disabled | Gỡ listener, hủy việc chỉ phục vụ UI, không cập nhật Component đã tắt. |
| Scene gameplay bị dỡ | Hủy tác vụ gắn với Scene; không tham chiếu GameObject đã bị hủy. |
| Bắt đầu request mới thay thế request cũ | Hủy/đánh dấu request cũ là hết hiệu lực; bỏ kết quả trả về muộn. |

`CancellationTokenSource.Cancel()` phát tín hiệu hủy; nó **không cưỡng bức dừng mọi phép tính**. Worker phải kiểm tra `CancellationToken` hoặc API awaited phải hỗ trợ cancellation. Một số thao tác engine/third-party có cơ chế hủy riêng; `Cancel()` một Task không tự dừng một `AsyncOperation` đang chạy nếu API đó không cung cấp liên kết hủy.

Một số lỗi dễ gặp:

- `async void` được gọi ngoài ngữ cảnh event, exception không có nơi để `await` và dễ bị bỏ sót. Ưu tiên `Task` cho phương thức bất đồng bộ có thể chờ; nếu phải dùng `async void` cho event Unity, hãy bắt exception trong chính phương thức.
- Dùng `task.Wait()` hoặc `task.Result` từ main thread để đợi công việc chưa hoàn tất sẽ chặn frame và **có thể deadlock** nếu Task cần tiếp tục trên main `SynchronizationContext`.
- Sử dụng `ConfigureAwait(false)` rồi gọi `transform`, UI hoặc `SceneManager` trong đoạn tiếp theo có thể chạy trên worker, gây lỗi thread. Mã thư viện C# thuần có thể dùng cấu hình khác, nhưng lớp tích hợp Unity phải chuyển về main thread rõ ràng.
- Tạo nhiều `Task.Run` trong mỗi lần `Update` dễ làm đầy ThreadPool, tăng tranh chấp CPU và tạo GC, dù mỗi tác vụ riêng không trực tiếp khóa main thread.
- Bắt mọi `Exception` rồi lờ đi sẽ che lỗi trong worker. Bổ sung log đúng ngữ cảnh, thông điệp cho UI và đường khôi phục.
- Sau một `await`, không giả định Scene/Component/reference vẫn như trước khi chờ. Kiểm tra lại điều kiện hợp lệ trên main thread.

## 9. Job System, Burst và giới hạn của xử lý nền trong Unity

Với những phép tính song song trên dữ liệu có cấu trúc, **C# Job System** và **Burst** có thể tận dụng nhiều lõi CPU hiệu quả hơn so với tạo nhiều Task nhỏ. Các job thường xử lý dữ liệu kiểu giá trị trong container được Unity hỗ trợ, ví dụ `NativeArray<T>`, theo những quy tắc an toàn và ownership của Job System.

Phân biệt:

- **`Task.Run`:** thường phù hợp với việc tính toán C# thuần tự chủ, lượng công việc đủ lớn, trên nền tảng hỗ trợ ThreadPool.
- **Job System:** phù hợp với dữ liệu thuần và tác vụ có thể chia thành job theo mô hình Unity, có thể dùng Burst khi đáp ứng các yêu cầu API/kiểu dữ liệu.
- **Coroutine:** đơn giản cho công việc cần trải qua nhiều frame nhưng vẫn chạy trên main thread, nhất là các thao tác UI/Unity Object.
- **API engine bất đồng bộ:** dùng cho tải Scene, asset, request mạng hoặc các thao tác chuyên biệt mà Unity đã cung cấp cách chờ.

Một job không được tùy ý gọi `GameObject.GetComponent`, tạo Prefab hoặc đổi `Transform.position` như code `MonoBehaviour` thông thường. Luồng chính **schedule** job, các job xử lý dữ liệu được phép, sau đó hệ thống hoàn tất/synchronize trước khi main thread đọc kết quả. Gọi `JobHandle.Complete()` quá sớm trên main thread có thể biến việc chờ job thành điểm nghẽn, nên phải sắp xếp lịch và phụ thuộc hợp lý.

Không cần chuyển sang Job System chỉ vì một thao tác chậm; hãy đo nguyên nhân, kiểm tra cấu trúc dữ liệu, số lượng thực thể và chi phí chuyển dữ liệu trước.

### Khả năng hỗ trợ theo nền tảng

Không được giả định mọi nền tảng xuất bản Unity có cùng khả năng đa luồng. Đặc biệt với mục tiêu WebGL/WebAssembly, cần xác minh phiên bản Unity, cấu hình browser, điều kiện hỗ trợ threads của target và cơ chế fallback; không mặc định `Task.Run` đem lại một worker thread chạy song song như trên máy tính để bàn. Trên điện thoại, quá nhiều công việc nền vẫn dùng chung CPU, có thể gây nóng máy, tụt pin và tranh chấp tài nguyên với render/audio.

Với dự án đa nền tảng, có thể cung cấp hai cách triển khai cho cùng một thao tác: **tính theo lát cắt coroutine** ở môi trường hạn chế threads và **Task/Job System** ở nơi đã kiểm chứng hỗ trợ. Dùng phép đo thực tế để chọn chứ không dựa chỉ vào cấu hình Editor.

## 10. Dùng Profiler để phân biệt vấn đề CPU, main thread và tải dữ liệu

Không thể kết luận một tác vụ “đã tối ưu” chỉ vì frame không đứng hình trong một lần thử. Khi chuyển công việc khỏi main thread, CPU vẫn thực hiện phép tính ở nơi khác; tổng sử dụng CPU, bộ nhớ, GC và mức nhiệt có thể tăng.

Quy trình đo đề xuất:

1. **Đặt ca đo cố định:** cùng số lượng thực thể, cùng Scene, cùng limit tìm đường/đếm số, cùng vị trí camera và chất lượng đồ họa.
2. **Đo baseline:** xem Unity Profiler mục CPU Usage, Timeline và frame time khi chạy thuật toán đồng bộ trên main thread.
3. **Đo coroutine:** xem frame time cải thiện ra sao, tổng thời gian hoàn tất tăng bao nhiêu và có spike ở bước nào không.
4. **Đo worker Task:** quan sát main thread, thread khác, thời gian hoàn tất, GC Alloc và hành vi khi hủy/đổi Scene. Với các job, xem vùng Job System và điểm chờ `Complete`.
5. **Đo Memory/GC:** snapshot/array clone, Task, delegate và output buffer đều có chi phí. Đảm bảo tài nguyên được release/hủy đúng vòng đời.
6. **Đo trên build thiết bị đích:** thử trên thiết bị có CPU, GPU và bộ nhớ thực tế của nhóm người chơi mục tiêu. Kết quả Editor không thay thế kết quả build.

| Dấu hiệu trong Profiler | Điều cần điều tra trước |
| --- | --- |
| Một `Update`/callback chiếm hàng chục ms | Công việc đồng bộ trên main thread; chia lát/tính nền hoặc giảm thuật toán. |
| Main thread chờ `Task.Result`/`Wait` | Đang chặn thay vì `await`; có thể có deadlock. |
| Vài worker bận liên tục, FPS vẫn giảm | CPU contention, quá nhiều Task, chi phí đồng bộ hoặc GPU/main thread vẫn là nút cổ chai. |
| `JobHandle.Complete` gây spike | Job chưa hoàn tất lúc main cần kết quả; kiểm tra lịch schedule và dependency. |
| `LoadSceneAsync` xong nhưng game khựng | Chi phí kích hoạt GameObject, `Awake`, `OnEnable`, asset upload hoặc GC. |
| GC Alloc tăng nhiều mỗi frame | Cấp phát mảng snapshot/Task/delegate liên tục; tránh tạo không cần thiết. |

Với vật lý và hình ảnh, một nút thắt FPS còn có thể là GPU hoặc số draw call, không phải tính toán C#. **Không thể sửa GPU bottleneck bằng cách đưa `Update` sang `Task.Run`**. Phân tích đúng hệ thống tiêu thụ thời gian trước khi chọn công cụ bất đồng bộ.

## 11. Bài tập thực hành: tìm đường trên bản đồ ô vuông

Cho prototype game Unity 2D có bản đồ `100 x 100` ô. Một `Tilemap` hoặc các GameObject chứa thông tin ô bị chặn; khi nhấn nút “Tìm đường”, game cần xác định đường đi từ ô đầu đến ô đích rồi vẽ các điểm đường đi trên Scene.

### Yêu cầu

1. Vẽ sơ đồ ba giai đoạn **thu thập → tính toán → hiển thị**, đánh dấu công đoạn nào được phép gọi Unity API.
2. Chọn kiểu dữ liệu snapshot, chẳng hạn `bool[] blocked` chiều dài 10.000 cùng `width`, `height`, `startIndex` và `endIndex`. Nêu lý do không gửi trực tiếp `Tilemap` hoặc `Transform[]` vào worker.
3. Viết chữ ký một hàm thuần C# `FindPath(bool[] blocked, int width, int height, int start, int end, CancellationToken token)` và mô tả hợp đồng trả kết quả (danh sách index hoặc mảng index).
4. Phác thảo hai hướng thực hiện: coroutine chia tìm kiếm thành từng đợt theo frame; hoặc `Task.Run` tính trên snapshot rồi `await`, quay về main thread để hiển thị.
5. Nếu Player chuyển sang Scene mới hoặc đổi điểm đích trong lúc đang tính, mô tả cách hủy tác vụ cũ/bỏ kết quả muộn.
6. Liệt kê ít nhất năm ca kiểm thử gồm đường hợp lệ, không có đường, bấm nút liên tục, tắt HUD khi đang tính và chạy trên thiết bị có hạn chế về threads.

### Tiêu chí tự đối chiếu

| Thành phần | Kết quả mong đợi |
| --- | --- |
| Lấy dữ liệu từ Scene | Thực hiện trên main thread; snapshot rõ, không dùng reference tới Unity Object trong thuật toán nền. |
| Thuật toán | Chỉ dùng dữ liệu số, collection C# phù hợp và `CancellationToken`; không gọi `GameObject`/`Transform`. |
| Kết quả | Trả về index/tọa độ thuần; có quy ước rõ cho trường hợp không có đường. |
| Trình bày | Chỉ áp dụng trên main thread khi Scene và yêu cầu còn hợp lệ; không tạo line/prefab trong worker. |
| Request cũ | Hủy có hợp tác hoặc kiểm tra generation ID; không ghi đè kết quả mới. |
| Hiệu năng | So sánh frame time, thời gian hoàn thành, memory/GC; test trực tiếp nền tảng mục tiêu. |

Không cần đưa toàn bộ thuật toán A* vào bài tập này; trọng tâm là **quyết định nơi thực thi và điểm đồng bộ giữa dữ liệu Unity với dữ liệu C# thuần**. Nếu có đường đi nhưng UI render nhầm hoặc lỗi khi đổi Scene, cần kiểm tra vòng đời/handoff trước khi tối ưu thuật toán.

## 12. Checklist quyết định trước khi viết code bất đồng bộ

| Câu hỏi | Quyết định nên hướng tới |
| --- | --- |
| Công việc có đọc/ghi GameObject, Transform, Scene, UI, vật lý, âm thanh? | Đặt thao tác Unity trên main thread, hoặc dùng API đa luồng được tài liệu hỗ trợ rõ ràng. |
| Có thể chuyển thành số/mảng/DTO độc lập? | Cân nhắc snapshot để tính CPU-bound trên worker. |
| Có bắt buộc hoàn tất trong một frame? | Nếu không, cân nhắc chia lát theo frame hoặc API async. |
| Đang chờ I/O hay đang dùng CPU? | I/O dùng chờ bất đồng bộ thích hợp; CPU có thể cần Task/Job/coroutine slicing. |
| Platform hỗ trợ worker threads không? | Xác minh trước khi chọn `Task.Run`/Job; chuẩn bị fallback nếu cần. |
| Ai sở hữu và hủy công việc? | Gắn token/operation với vòng đời Scene, MonoBehaviour hoặc phiên xử lý. |
| Kết quả có thể tới sau khi đối tượng bị hủy? | Kiểm tra token, thế hệ request và trạng thái đối tượng trước khi áp dụng. |
| Có đo bằng Profiler trên thiết bị đích chưa? | Đo frame time, CPU thread, GC, bộ nhớ và thời gian hoàn thành. |

## 13. Tổng kết

Trong Unity, **main thread là nơi điều phối phần lớn trạng thái của Scene và GameObject**, vì vậy cần dành ngân sách frame cho input, physics, animation, UI và các bước tương tác với engine. Những công việc tính toán độc lập, đủ lớn, sử dụng dữ liệu thuần C# có thể xử lý trên worker nếu nền tảng hỗ trợ; những công việc phải thao tác với Unity Object có thể được chia qua nhiều frame bằng coroutine hoặc dùng API bất đồng bộ do engine cung cấp.

Hãy ghi nhớ: **coroutine không phải thread, `async/await` không tự là đa luồng, và `Task.Run` không làm Unity API trở nên thread-safe**. Thiết kế bền vững tách ba giai đoạn — lấy snapshot trên main thread, xử lý dữ liệu theo cách thích hợp, rồi kiểm tra vòng đời và áp dụng kết quả trở lại main thread. Kết hợp với hủy tác vụ, kiểm soát phụ thuộc Scene/Prefab, đo bằng Profiler và kiểm chứng trên thiết bị đích, cách chia công việc này giúp trò chơi phản hồi ổn định mà không đánh đổi tính đúng đắn của trạng thái gameplay.
