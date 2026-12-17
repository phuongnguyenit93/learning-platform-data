# Quản lý race condition, kết quả trả về muộn và dọn tài nguyên

> **Chương:** Thời gian và bất đồng bộ  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, viết hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

Một người chơi mở bảng chọn trang phục, bấm vào trang phục **A**, rồi rất nhanh chọn **B**. Ảnh xem trước của B tải xong trước nên được hiển thị. Vài giây sau, lượt tải A cũ mới trả về và ghi đè lên B. Người chơi nhìn thấy **A dù lựa chọn hiện tại là B**.

Lỗi này không nhất thiết đến từ hai luồng CPU chạy song song. Nó có thể xuất hiện ngay cả khi mọi callback và coroutine đều thực thi trên **luồng chính Unity**: các công việc được bắt đầu theo thứ tự A → B nhưng hoàn tất theo thứ tự B → A. Đây là một dạng **race condition về thứ tự hoàn tất và hiệu lực của kết quả**.

Bài học tập trung vào ba năng lực gắn chặt với nhau:

1. **Phát hiện và kiểm soát race condition:** xác định yêu cầu nào còn quyền thay đổi trạng thái game.
2. **Xử lý kết quả trả về muộn (stale result):** từ chối kết quả đã lỗi thời thay vì để nó cập nhật UI, Transform hay gameplay.
3. **Dọn tài nguyên và công việc còn sống:** hủy/đánh dấu vô hiệu tác vụ, giải phóng request/handle/instance, và tháo đăng ký sự kiện khi GameObject không còn cần chúng.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Phân biệt **race logic do bất đồng bộ** với **data race trên nhiều thread**.
- Chọn chính sách xử lý nhiều yêu cầu: *latest wins*, *first wins*, hàng đợi tuần tự, hay chấp nhận mọi kết quả.
- Sử dụng **generation ID/request ID** để kiểm tra kết quả còn hợp lệ trước khi cập nhật trạng thái.
- Hiểu giới hạn của `StopCoroutine`, `CancellationToken`, `UnityWebRequest.Abort` và thao tác tải asset bất đồng bộ.
- Dọn GameObject, request mạng, Addressables handle và event subscription theo đúng **quyền sở hữu tài nguyên**.
- Xử lý an toàn vòng đời `OnEnable`, `OnDisable`, `OnDestroy`, đổi scene và object pooling.
- Chạy một ví dụ Unity để tái hiện tình huống A chậm/B nhanh, xác nhận chỉ B được áp dụng và đối tượng cũ được dọn.
- Xây kịch bản test và dùng Profiler/Console để phát hiện tác vụ bị bỏ quên hoặc tài nguyên bị giữ lâu.

## 2. Race condition thực sự nằm ở đâu?

### 2.1. Hai thao tác có thể hoàn tất ngược thứ tự

Xét một UI chọn vật phẩm. Người chơi bấm hai lần liên tiếp:

| Thời điểm minh họa | Sự kiện | Trạng thái mong muốn |
| --- | --- | --- |
| 0,0 giây | Gửi yêu cầu tải preview **A**, giả sử mất 3 giây. | Lựa chọn hiện tại: A. |
| 0,2 giây | Gửi yêu cầu tải preview **B**, giả sử mất 0,5 giây. | Lựa chọn hiện tại: **B**. |
| 0,7 giây | Yêu cầu **B** hoàn tất. | Hiển thị B. |
| 3,0 giây | Yêu cầu **A** hoàn tất muộn. | **B phải tiếp tục hiển thị**; A đã lỗi thời. |

Nếu code chỉ làm `StartCoroutine(Load(A))`, sau đó `StartCoroutine(Load(B))`, rồi mỗi coroutine đều ghi `currentPreview = result` khi kết thúc, kết quả cuối cùng phụ thuộc vào thứ tự hoàn tất, không còn phụ thuộc ý định mới nhất của người chơi.

```mermaid
sequenceDiagram
    participant U as Người chơi
    participant C as Controller
    participant A as Tác vụ A (chậm)
    participant B as Tác vụ B (nhanh)
    U->>C: Chọn A
    C->>A: Bắt đầu tải A
    U->>C: Chọn B
    C->>B: Bắt đầu tải B
    B-->>C: B hoàn tất
    C-->>U: Hiển thị B
    A-->>C: A hoàn tất muộn
    Note over C: Nếu không kiểm tra phiên yêu cầu, A sẽ ghi đè B
```

Đây là **logical race**: thứ tự thực thi các bước được xen kẽ theo thời gian dẫn tới trạng thái cuối sai. Một coroutine Unity **không phải thread mới**; `yield return` cho Unity quyền tiếp tục công việc ở thời điểm khác, nên nhiều coroutine vẫn có thể hoàn tất theo thứ tự không mong muốn dù cùng dùng luồng chính.

### 2.2. Các dạng race phổ biến trong GAME_UNITY

| Dạng race | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Kết quả cũ ghi đè mới** | Tải ảnh trang phục A rồi B, A đến sau. | UI hiển thị lựa chọn sai. |
| **Đối tượng đã biến mất** | Tải tài nguyên xong thì panel UI hoặc enemy đã bị Destroy. | `MissingReferenceException`, kết quả không còn nơi nhận. |
| **Đổi scene trước khi hoàn tất** | Request lưu/tải dữ liệu hoàn tất sau khi chuyển level. | Cập nhật nhầm scene mới hoặc object cũ. |
| **Hai thao tác tranh tài nguyên** | Hai lần bấm nút spawn cùng mục tiêu. | Spawn trùng, âm thanh/phần thưởng bị thực hiện hai lần. |
| **Tài nguyên về sau không ai giải phóng** | Addressables load hoàn tất sau khi panel đóng. | Handle và tài nguyên vẫn bị giữ. |
| **Data race nhiều thread** | `Task.Run` sửa cùng một `List<T>` với luồng game. | Giá trị không nhất quán, collection hỏng, lỗi khó tái hiện. |

Với các hệ thống bất đồng bộ, câu hỏi quan trọng không phải chỉ là “**tác vụ đã xong chưa?**”, mà là:

> **Khi tác vụ xong, ai còn sở hữu kết quả, kết quả còn hợp lệ không, và nếu không dùng thì ai dọn nó?**

### 2.3. Race logic khác với data race

- **Race logic:** cùng một luồng vẫn có thể xảy ra do `await`/`yield`, callback mạng, tải scene hay asset hoàn tất không đúng thứ tự người dùng kỳ vọng. Cách xử lý chính là **xác định quyền áp dụng kết quả**, phiên yêu cầu, trạng thái và vòng đời.
- **Data race:** hai hoặc nhiều thread truy cập trạng thái dùng chung, ít nhất một bên ghi, thiếu cơ chế đồng bộ phù hợp. Cách xử lý đòi hỏi phân chia ownership, immutable data, queue hoặc đồng bộ thread an toàn. **Generation ID đơn thuần không thay thế `lock`/đồng bộ phù hợp** khi biến thực sự được đọc/ghi đồng thời trên nhiều thread.

Unity có nhiều API như tạo/hủy GameObject, sửa `Transform`, UI và hầu hết `UnityEngine.Object` **phải dùng trên luồng chính**. Không chuyển các thao tác đó vào `Task.Run` chỉ để “tránh đơ”. Nếu có công việc CPU thật sự chạy nền, hãy xử lý dữ liệu thuần ở thread nền và đưa kết quả trở về luồng chính trước khi tác động tới scene.

## 3. Hiểu công cụ bất đồng bộ và thời gian trong Unity

### 3.1. Coroutine, async/await và AsyncOperation không giống nhau

| Cơ chế | Bản chất | Điều cần nhớ |
| --- | --- | --- |
| `IEnumerator` + `StartCoroutine` | Tiến trình cộng tác được Unity tiếp tục qua các frame/yield. | **Không tự tạo thread mới**, có thể dừng bằng cơ chế coroutine. |
| `WaitForSeconds` | Chờ thời gian gameplay chịu ảnh hưởng của `Time.timeScale`. | Thời gian chờ gắn với lịch frame, không phải bộ hẹn giờ chính xác đến mili giây. |
| `WaitForSecondsRealtime` | Chờ theo thời gian thực, không chịu ảnh hưởng `Time.timeScale`. | Phù hợp một số UI/timer khi gameplay pause. |
| `Task`/`async`/`await` | Mô hình bất đồng bộ C#; `await` có thể tạm dừng phương thức đến khi công việc hoàn tất. | Không đồng nghĩa có thread riêng; nơi tiếp tục sau `await` phụ thuộc synchronization context/scheduler. |
| `CancellationToken` | Cơ chế **yêu cầu hủy hợp tác** của .NET. | Không bảo đảm tác vụ/callback đã dừng hoặc tài nguyên đã giải phóng. |
| `UnityWebRequestAsyncOperation` | Thông báo tiến độ/hoàn tất một request mạng. | Cần kiểm tra lỗi, xử lý hủy request và dispose object liên quan. |
| `AsyncOperation`, thao tác tải scene/asset | Unity vận hành công việc theo lịch của engine. | Thao tác có thể hoàn tất sau khi người dùng đổi lựa chọn/đổi scene; cách hủy tùy API. |
| Addressables handle | Tay nắm kết quả và quyền tham chiếu đến asset/instance được Addressables quản lý. | Cần **Release/ReleaseInstance** phù hợp khi không còn sử dụng, kể cả khi kết quả đã lỗi thời. |

**Đừng đánh đồng `StopCoroutine` với việc giải phóng mọi tài nguyên mà coroutine liên quan.** Dừng một coroutine chỉ chặn việc chạy tiếp phần mã bên trong nó; một tải tài nguyên hoặc request bên ngoài có thể vẫn tồn tại nếu API ấy không được hủy/giải phóng riêng.

### 3.2. Chọn đồng hồ đúng mục đích

| Nhu cầu | Công cụ phù hợp thường gặp |
| --- | --- |
| Di chuyển thông thường theo mỗi frame | `Time.deltaTime` trong `Update`. |
| Xử lý theo bước vật lý | `Time.fixedDeltaTime` trong `FixedUpdate`. |
| Chờ 2 giây **thời gian gameplay** | `yield return new WaitForSeconds(2f)`. |
| Chờ 2 giây thực dù game đang pause | `yield return new WaitForSecondsRealtime(2f)`. |
| Chờ Task dựa trên thời gian thực | `Task.Delay(..., token)` với lưu ý context/cancellation. |
| Phản hồi khi request tải xong | Chờ chính operation/callback, không giả định mất đúng một số giây cố định. |

`WaitForSeconds` không bảo đảm callback chạy tại thời điểm chính xác tuyệt đối: coroutine tiếp tục ở một frame sau khi thời gian cần chờ đã trôi qua. Với thiết kế gameplay có yêu cầu độ chính xác, phải hiểu sai số do lịch frame, time scale, load scene và độ trễ tải.

### 3.3. Một callback hoàn tất không nhất thiết xảy ra khi object còn sống

Một panel có thể bị tắt trong lúc tải, một scene có thể unload, hoặc một nhân vật bị Destroy. Callback hoặc task đã khởi chạy có thể hoàn tất về sau. Trước khi sửa UI/gameplay, phải xác nhận **host còn hợp lệ**, **yêu cầu còn hiện hành** và **kết quả còn thuộc đúng phiên hoạt động**.

Với kiểu kế thừa `UnityEngine.Object`, phép so sánh `== null` có ngữ nghĩa đặc biệt khi native object đã bị Destroy. Một reference C# còn tồn tại không có nghĩa GameObject/Component còn dùng được. Không nên giữ reference Unity rồi truy cập nó trên background thread để tự kiểm tra sống/chết.

## 4. Chọn chính sách cạnh tranh trước khi viết code

Không phải mọi yêu cầu đều nên “mới nhất thắng”. Hãy đặt **quy tắc sản phẩm** trước, rồi chọn thuật toán.

| Tình huống | Chính sách | Lý do |
| --- | --- | --- |
| Chọn ảnh preview trang phục, nhập chuỗi tìm kiếm | **Latest wins** | Người dùng chỉ quan tâm lựa chọn hiện tại. |
| Người chơi nhấn “Bắt đầu tải” nhiều lần | **First wins/deduplicate** trong khi tải | Không muốn tạo các tải trùng lặp. |
| Gửi tuần tự các thay đổi save game có thứ tự | **Queue/serialize operations** | Bảo đảm trình tự ghi dữ liệu có ý nghĩa. |
| Tải nhiều thumbnail độc lập cho một trang danh sách | **Accept multiple**, giới hạn số tác vụ | Mỗi thumbnail có ô hiển thị riêng, không giành một state duy nhất. |
| Sự kiện gây sát thương nhiều lần độc lập | **Xử lý từng sự kiện hợp lệ** | Không được làm mất các sự kiện hợp lệ chỉ vì chúng xảy ra gần nhau. |
| Mua vật phẩm/thanh toán, cấp thưởng trên server | **Idempotency và xác nhận phía server** | Không thể chỉ dùng cờ client để bảo đảm hành động chỉ xảy ra một lần. |

Với bài thực hành chọn preview bên dưới, ta dùng **latest wins**: mỗi yêu cầu mang một mã tăng dần; chỉ mã mới nhất được quyền cập nhật preview. Tác vụ cũ có thể kết thúc, nhưng kết quả của nó bị bỏ qua hoặc giải phóng.

## 5. Generation ID: kiểm soát kết quả trả về muộn

### 5.1. Ý tưởng

Duy trì một biến `generation` thuộc controller:

1. Mỗi lần người dùng chọn mục mới, **tăng `generation`**.
2. Ghi giá trị đó vào biến cục bộ `myGeneration` khi bắt đầu công việc.
3. Sau mỗi điểm chờ bất đồng bộ, **so sánh** `myGeneration` với `generation` hiện tại.
4. Nếu không khớp, kết quả **đã cũ**: không sửa trạng thái và dọn tài nguyên mình sở hữu.
5. Khi controller bị disable/destroy, tăng `generation` để các kết quả cũ mất hiệu lực.

Mẫu khái niệm:

```csharp
private int generation;

private void RequestSomething()
{
    int requestId = ++generation;
    StartCoroutine(DoWork(requestId));
}

private IEnumerator DoWork(int requestId)
{
    yield return new WaitForSecondsRealtime(1f);

    if (requestId != generation || !isActiveAndEnabled)
    {
        yield break;
    }

    // Chỉ lúc này mới áp dụng kết quả.
}
```

Đoạn này chỉ minh họa **trong thân một lớp MonoBehaviour**. Nếu component không còn hoạt động hoặc có yêu cầu mới, coroutine không được phép cập nhật kết quả. Với tải tài nguyên thật, cần thêm bước giải phóng handle hoặc object đã nhận; `yield break` **không phải giải pháp dọn tài nguyên toàn diện**.

### 5.2. Kiểm tra tại điểm dùng, không chỉ tại điểm bắt đầu

Một lần kiểm tra khi **bắt đầu** công việc không đủ. Trong thời gian `yield` hoặc `await`, người dùng có thể chọn mục khác hoặc scene có thể bị hủy.

Điểm cần kiểm tra gồm:

- **Sau khi chờ** và **trước khi ghi UI/gameplay**.
- **Sau khi nhận resource/handle** mà quá trình nhận có thể kích hoạt callback khác.
- **Trước khi dùng `Transform`/`Renderer`/`GameObject`** nếu vòng đời đã thay đổi.
- **Trước khi phát side effect không thể hoàn tác**, ví dụ thông báo hoàn tất, cộng điểm, spawn hoặc lưu file.

Nếu nguồn kết quả vẫn tiếp tục chạy sau khi bạn gửi yêu cầu hủy, **generation check** là hàng rào cuối cùng. Nếu tài nguyên đã được cấp phát, phải **dọn nó** ngay cả khi kết quả không được áp dụng.

### 5.3. Cancellation và generation không phải hai lựa chọn loại trừ nhau

- **Hủy sớm:** giảm CPU/mạng/tài nguyên nếu API thực sự hỗ trợ.
- **Generation check:** ngăn callback/kết quả cũ thay đổi state, kể cả khi không thể hủy hoặc hủy đến muộn.
- **Dọn tài nguyên:** giải phóng những gì request sở hữu dù request hoàn tất bình thường, thất bại, bị hủy hay trả về muộn.

Một thiết kế vững thường dùng **cả ba**; ở ví dụ minh họa đầu tiên, ta cố tình để tác vụ cũ chạy đến cuối để quan sát tính đúng của generation guard, sau đó mới bàn tối ưu bằng cancellation.

## 6. Thực hành hoàn chỉnh: chọn preview chậm/nhanh

### 6.1. Yêu cầu và dữ kiện

Tạo scene Unity có hai nút **“Chọn A (chậm)”** và **“Chọn B (nhanh)”**. Cả hai đều tạo một bản sao GameObject từ cùng một prefab để giả lập preview. A mất 3 giây; B mất 0,5 giây.

| Tham số | Giá trị minh họa | Mục đích |
| --- | --- | --- |
| Độ trễ yêu cầu A | **3,0 s thực** | Giả lập công việc tải chậm. |
| Độ trễ yêu cầu B | **0,5 s thực** | Giả lập công việc tải nhanh. |
| Kích thước A | **1×** scale của prefab | Phân biệt kết quả A. |
| Kích thước B | **1,5×** scale của prefab | Phân biệt kết quả B. |
| DisplayAnchor | **(0, 1, 0)** | Vị trí xuất hiện preview. |

**Thứ tự thử:** bấm A, trong khoảng 0,2 giây bấm B. Mong đợi B hoàn tất trước và được hiển thị. Khi A hoàn tất sau đó, nó **không được thay B**. Khi controller bị tắt, preview đang có phải bị dọn.

Đây là **mô phỏng tải**, chưa dùng mạng hoặc Addressables. Mục đích là hiểu race và quản lý vòng đời mà không phụ thuộc package hay hạ tầng bên ngoài.

### 6.2. Dựng scene

1. Tạo scene mới, lưu dưới `Assets/Scenes/AsyncPreviewDemo.unity`.
2. Trong Hierarchy, tạo **3D Object → Cube**, đặt tên `PreviewTemplate`, scale `(1, 1, 1)`. Nếu muốn, gán Material màu dễ nhận biết.
3. Kéo Cube từ Hierarchy vào `Assets/Prefabs` để tạo `PreviewTemplate.prefab`, sau đó xóa Cube mẫu trong scene. Không xóa prefab asset.
4. Tạo Empty GameObject `DisplayAnchor`, Position `(0, 1, 0)`.
5. Tạo Empty GameObject `PreviewController`; sẽ gắn script bên dưới.
6. Đặt Main Camera và ánh sáng sao cho nhìn thấy vị trí DisplayAnchor.
7. Tạo **Canvas** có hai UI **Button**; đặt label `Chọn A (chậm)` và `Chọn B (nhanh)`. Unity UI/EventSystem phải hiện diện và nhận được click theo cấu hình dự án.

### 6.3. Code đầy đủ: `PreviewRaceDemo.cs`

Lưu file **`Assets/Scripts/PreviewRaceDemo.cs`**:

```csharp
using System.Collections;
using UnityEngine;

public sealed class PreviewRaceDemo : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private GameObject previewPrefab;
    [SerializeField] private Transform displayAnchor;

    [Header("Simulated delays (unscaled seconds)")]
    [SerializeField, Min(0f)] private float slowDelay = 3f;
    [SerializeField, Min(0f)] private float fastDelay = 0.5f;

    private int generation;
    private GameObject shownPreview;
    private bool closing;

    private void OnEnable()
    {
        // Có thể bật lại component sau khi đã tắt.
        closing = false;
    }

    // Gắn hai phương thức này vào Button.onClick trong Inspector.
    public void RequestSlow()
    {
        RequestPreview("A", slowDelay, 1f);
    }

    public void RequestFast()
    {
        RequestPreview("B", fastDelay, 1.5f);
    }

    private void RequestPreview(
        string label,
        float delaySeconds,
        float sizeMultiplier)
    {
        if (closing || !isActiveAndEnabled)
        {
            return;
        }

        if (previewPrefab == null || displayAnchor == null)
        {
            Debug.LogError(
                "Cần gán Preview Prefab và Display Anchor.",
                this
            );
            return;
        }

        // Mỗi lượt chọn làm vô hiệu mọi kết quả trước đó.
        int requestId = ++generation;

        Debug.Log(
            $"Bắt đầu yêu cầu {label}; generation={requestId}",
            this
        );

        // Cố ý không hủy coroutine cũ trong bài thí nghiệm:
        // muốn quan sát kết quả về muộn bị từ chối.
        StartCoroutine(CompleteAfterDelay(
            requestId,
            label,
            Mathf.Max(0f, delaySeconds),
            sizeMultiplier
        ));
    }

    private IEnumerator CompleteAfterDelay(
        int requestId,
        string label,
        float delaySeconds,
        float sizeMultiplier)
    {
        yield return new WaitForSecondsRealtime(delaySeconds);

        // Kiểm tra sau yield, không chỉ kiểm tra trước yield.
        if (!IsCurrent(requestId))
        {
            Debug.Log(
                $"Bỏ kết quả cũ {label}; generation={requestId}",
                this
            );
            yield break;
        }

        GameObject candidate = Instantiate(
            previewPrefab,
            displayAnchor.position,
            displayAnchor.rotation
        );

        // Instantiate có thể kích hoạt Awake/OnEnable của prefab.
        // Nếu các callback ấy làm đổi yêu cầu, phải loại candidate.
        if (!IsCurrent(requestId))
        {
            Destroy(candidate);
            yield break;
        }

        candidate.name = $"Preview_{label}";
        candidate.transform.localScale *= sizeMultiplier;

        // Controller chỉ giữ một preview đang sở hữu.
        if (shownPreview != null)
        {
            Destroy(shownPreview);
        }

        shownPreview = candidate;

        Debug.Log(
            $"Áp dụng kết quả {label}; generation={requestId}",
            this
        );
    }

    private bool IsCurrent(int requestId)
    {
        return !closing
            && isActiveAndEnabled
            && requestId == generation;
    }

    private void OnDisable()
    {
        CancelAndClear();
    }

    private void OnDestroy()
    {
        CancelAndClear();
    }

    private void CancelAndClear()
    {
        // Vô hiệu các kết quả trước đó, kể cả callback
        // từ hệ thống ngoài nếu sau này được nối thêm.
        generation++;
        closing = true;

        // Script này chỉ dùng coroutine để xử lý preview.
        StopAllCoroutines();

        if (shownPreview != null)
        {
            Destroy(shownPreview);
            shownPreview = null;
        }
    }
}
```

**Giải thích các quyết định:**

- `generation` là **field của một controller**, tăng khi người chơi đưa ra lựa chọn mới.
- Mỗi coroutine nhận bản sao `requestId` của thời điểm bắt đầu. Khi kết thúc chờ, chỉ request có mã trùng hiện tại mới được phép thay preview.
- `WaitForSecondsRealtime` dùng thời gian thực, không bị dừng khi `Time.timeScale = 0`. Điều này phù hợp để mô phỏng một số thao tác UI đang hoạt động trong lúc gameplay pause.
- Kết quả cũ bị bỏ qua **trước khi Instantiate**, nên thông thường không cấp phát GameObject cho kết quả cũ.
- Kiểm tra thêm sau `Instantiate` xử lý một trường hợp tinh tế: tạo prefab có thể gọi `Awake`/`OnEnable` của các component trong prefab, và những callback đó có khả năng phát sinh thay đổi mới. Nếu request mất hiệu lực, `candidate` phải bị hủy.
- `shownPreview` là GameObject do controller tạo và **sở hữu**; controller chịu trách nhiệm `Destroy` khi thay bằng preview mới hoặc không còn hoạt động.
- `OnDisable` và `OnDestroy` cùng gọi hàm dọn an toàn khi gọi lặp. Điều này quan trọng với disable, hủy object và một số luồng chuyển scene.
- `StopAllCoroutines` chỉ dừng các coroutine chạy trên **MonoBehaviour hiện tại**, không dừng coroutine của component khác. Trong ví dụ component này chỉ dùng coroutine cho preview. Trong sản phẩm thật có thêm coroutine khác, nên theo dõi từng `Coroutine` handle hoặc một nhóm request cụ thể để tránh dừng nhầm việc.

**Đừng nhầm `Destroy(shownPreview)` với giải phóng asset prefab gốc:** đây là bản sao trong scene. Với một prefab thông thường gán qua Inspector, ta không được hủy asset gốc chỉ vì một preview không còn hiển thị. Unity thường thực hiện việc hủy GameObject bằng `Destroy` theo lịch vòng đời, không phải giải phóng tức thì mọi loại asset/tài nguyên liên quan.

### 6.4. Nối Inspector và Button

1. Gắn `PreviewRaceDemo` lên GameObject **PreviewController**.
2. Kéo **PreviewTemplate.prefab** từ cửa sổ Project vào field **Preview Prefab**.
3. Kéo **DisplayAnchor** từ Hierarchy vào field **Display Anchor**.
4. Đặt `Slow Delay = 3`, `Fast Delay = 0.5`.
5. Chọn Button A → phần **On Click()** → bấm **+** → kéo PreviewController vào ô object → chọn `PreviewRaceDemo.RequestSlow()`.
6. Chọn Button B → cấu hình tương tự nhưng chọn `PreviewRaceDemo.RequestFast()`.
7. Lưu scene, nhấn **Play**, kiểm tra Console không có lỗi compile và các nút nhận click.

Ví dụ không dùng `Input.GetKeyDown`, nên không phụ thuộc **Legacy Input Manager**. Nếu dự án đang dùng Input System mới, hãy đảm bảo **UI Input Module** của EventSystem phù hợp và nút nhận được pointer click. Trong trường hợp không dùng UI, bạn cũng có thể gọi hai public method từ một controller gameplay khác.

### 6.5. Quan sát ba kịch bản

**Kịch bản A — Không cạnh tranh**

Bấm A một lần; sau khoảng 3 giây thấy preview `Preview_A` (scale 1×). Không có yêu cầu khác, kết quả A còn hợp lệ.

**Kịch bản B — A chậm, B nhanh**

1. Bấm A tại khoảng 0 giây.
2. Bấm B trước khi A hoàn tất (ví dụ tại khoảng 0,2 giây).
3. B hoàn tất và xuất hiện `Preview_B` (scale 1,5×).
4. A hoàn tất muộn; Console ghi `Bỏ kết quả cũ A`, **không có preview A thay B**.

Các log dự kiến theo trình tự chính:

```text
Bắt đầu yêu cầu A; generation=1
Bắt đầu yêu cầu B; generation=2
Áp dụng kết quả B; generation=2
Bỏ kết quả cũ A; generation=1
```

Con số generation có thể khác nếu bạn đã bấm trước đó hoặc bật/tắt component; điều cần xác minh là **mã yêu cầu cũ khác mã hiện hành**.

**Kịch bản C — Đóng panel/tắt controller**

Bấm A, rồi tắt component **PreviewRaceDemo** hoặc tắt GameObject PreviewController trong lúc đang chờ. `OnDisable` phải chạy, làm vô hiệu yêu cầu và dừng coroutine thuộc component. Nếu đang có một preview từ lượt trước, GameObject đó bị yêu cầu hủy. Bật lại component và chọn B để xác nhận controller vẫn hoạt động.

**Lưu ý:** GameObject bị `SetActive(false)` sẽ khiến các coroutine của MonoBehaviour trên nó dừng; nhưng riêng `enabled = false` trên MonoBehaviour không nên được coi là cơ chế hủy coroutine tự động. Vì vậy hàm `OnDisable` chủ động thực hiện cleanup là điểm nhất quán hơn cho ví dụ.

### 6.6. Tại sao không chỉ StopCoroutine ngay khi chọn B?

Với **coroutine nội bộ**, dừng request A ngay khi chọn B giúp giảm việc chờ và thực hiện callback không cần thiết. Tuy nhiên, nó **chưa đủ** trong tình huống tổng quát:

- Một API tải asset có thể tiếp tục tải dù bạn ngừng coroutine chờ kết quả.
- Callback từ dịch vụ khác có thể đã được gửi và đang xếp hàng.
- Tác vụ chạy nền có thể đã vượt qua điểm kiểm tra cancellation.
- Một request có thể hoàn tất đúng lúc người dùng chọn mới, trước khi lệnh hủy kịp tác động.
- Resource được cấp phát trước khi phát hiện stale vẫn cần được giải phóng.

Do đó, đối với một hệ thống thật, chiến lược thường là **hủy phần có thể hủy + kiểm tra generation tại thời điểm áp dụng + giải phóng kết quả cũ**.

## 7. Quản lý cancellation và vòng đời component

### 7.1. Xác định “phạm vi sống” của công việc

Một tác vụ thuộc ai?

- Nếu tải preview chỉ phục vụ **panel đang mở**, khi panel bị tắt thì request mất ý nghĩa. `OnDisable` là nơi hợp lý để yêu cầu hủy và dọn các resource do panel sở hữu.
- Nếu tải dữ liệu phục vụ **game session** ngay cả khi một panel đóng, tác vụ nên thuộc một service/manager có vòng đời dài hơn, không phải bị hủy chỉ vì panel tắt.
- Nếu xử lý dành riêng cho **một enemy**, khi enemy bị Destroy hoặc được trả về object pool, callback cũ không được phép tác động tới instance đã thay vai trò.
- Nếu tải một asset dùng chung cho nhiều consumer, không được để một consumer duy nhất tùy tiện giải phóng resource khi những consumer khác vẫn đang dùng nó.

Đặt **lifetime owner** trước khi chọn `OnDisable` hay `OnDestroy`. Hủy quá sớm sẽ làm mất công việc hợp lệ; dọn quá muộn sẽ gây leak hoặc cập nhật object không còn tồn tại.

### 7.2. Các callback cần phân biệt

| Tình huống | Điều thường xảy ra | Cách xử lý đề xuất |
| --- | --- | --- |
| `MonoBehaviour.enabled = false` | `OnDisable` được gọi; coroutine trên component không mặc định tự dừng chỉ vì đổi `enabled`. | Chủ động StopCoroutine/StopAllCoroutines theo ownership, vô hiệu phiên và dọn. |
| `gameObject.SetActive(false)` | `OnDisable` được gọi; coroutine trên MonoBehaviour của GameObject bị dừng. | Vẫn cleanup reference/resource do bạn quản lý. |
| `Destroy(gameObject)` | Component đi qua vòng đời disable/destroy theo điều kiện thực thi Unity. | Dọn theo cơ chế idempotent; không dùng lại reference sau Destroy. |
| Đổi scene | Các scene object thông thường bị hủy khi scene unload; manager `DontDestroyOnLoad` có thể còn sống. | Ngắt subscription và kiểm tra scene/session ID nếu manager tồn tại xuyên scene. |
| Object pool ẩn rồi dùng lại | `OnDisable` rồi `OnEnable`, nhưng không tạo C# object mới. | Vô hiệu callback cũ, reset state/CTS/handle theo từng lần thuê object. |

**Idempotent cleanup** nghĩa là gọi dọn hai lần không tạo lỗi nghiêm trọng hoặc giải phóng cùng một handle hai lần. Ví dụ `shownPreview = null` sau khi gọi `Destroy`, hoặc `cts = null` sau khi hoàn tất vòng đời token source một cách đúng thời điểm.

### 7.3. Phân biệt “hủy tác vụ” và “từ chối kết quả”

Giả sử bạn gọi `Cancel()` lên một `CancellationTokenSource`. Điều đó **gửi tín hiệu** đến code có quan sát token; nó không tự đóng socket, hủy việc load Addressables, rollback file đã ghi hoặc vô hiệu callback chưa kiểm tra token. Nhiệm vụ của từng lớp trong thiết kế:

- **Cancellation token/Abort/StopCoroutine:** đề nghị tác vụ kết thúc sớm theo API hỗ trợ.
- **Version/generation:** bảo vệ trạng thái hiển thị và gameplay khỏi kết quả trả về muộn.
- **Dispose/Release/Destroy/unsubscribe:** hoàn thành trách nhiệm dọn dẹp của chủ sở hữu.

Cả ba đều quan trọng khi bạn load hình ảnh, prefab, âm thanh, scene, bảng cấu hình hoặc lưu tiến trình trò chơi.

## 8. Mẫu async/await với CancellationTokenSource

Coroutine rất hợp với công việc theo frame, nhưng dự án cũng có thể dùng `async Task` và `CancellationToken`, ví dụ cho tác vụ I/O hoặc API hỗ trợ Task. Mẫu dưới đây dùng `Task.Delay` để giả lập một kết quả bất đồng bộ **không yêu cầu package ngoài**.

### 8.1. Code hoàn chỉnh: `AsyncDebounceDemo.cs`

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public sealed class AsyncDebounceDemo : MonoBehaviour
{
    private CancellationTokenSource currentSource;
    private int generation;

    // Có thể nối vào một UI Button.
    public void RequestMessage()
    {
        // Báo hủy lượt cũ, nhưng lượt cũ tự Dispose
        // nguồn token trong finally của chính nó.
        currentSource?.Cancel();

        CancellationTokenSource mine =
            new CancellationTokenSource();

        currentSource = mine;
        int myGeneration = ++generation;

        // Task được giữ trách nhiệm bắt exception bên trong.
        _ = RunDelayAsync(mine, myGeneration);
    }

    private async Task RunDelayAsync(
        CancellationTokenSource source,
        int myGeneration)
    {
        try
        {
            await Task.Delay(800, source.Token);

            // Hủy là hợp tác, nên vẫn kiểm tra sau await.
            source.Token.ThrowIfCancellationRequested();

            if (this == null ||
                !isActiveAndEnabled ||
                myGeneration != generation)
            {
                return;
            }

            Debug.Log("Áp dụng kết quả của yêu cầu hiện tại.", this);
        }
        catch (OperationCanceledException)
        {
            // Một thao tác hủy mong đợi, không phải lỗi gameplay.
        }
        catch (Exception exception)
        {
            // Quan sát exception để không bỏ sót lỗi Task.
            if (this != null)
            {
                Debug.LogException(exception, this);
            }
        }
        finally
        {
            if (ReferenceEquals(currentSource, source))
            {
                currentSource = null;
            }

            source.Dispose();
        }
    }

    private void OnDisable()
    {
        InvalidateAndCancel();
    }

    private void OnDestroy()
    {
        InvalidateAndCancel();
    }

    private void InvalidateAndCancel()
    {
        generation++;
        currentSource?.Cancel();
    }
}
```

Điểm cần đọc kỹ:

1. `RequestMessage` được gọi từ Unity main thread, ví dụ từ UI Button. `RunDelayAsync` bắt đầu cùng context đó.
2. `await Task.Delay(800, source.Token)` chờ theo **thời gian thực**, không tự phụ thuộc `Time.timeScale` và không chặn frame.
3. Sau `await`, code cần chạy lại ở Unity main thread trước khi truy cập `isActiveAndEnabled`, `Debug.Log` với context, Transform hoặc UI. Với `await` tiêu chuẩn bắt đầu từ Unity main thread, không dùng `ConfigureAwait(false)`, continuation thường quay về `UnitySynchronizationContext`; **không được giả định điều này với mọi API tùy biến hoặc khi bắt đầu từ background thread**.
4. `source.Token.ThrowIfCancellationRequested()` và `myGeneration != generation` giải quyết hai chuyện: tác vụ bị yêu cầu hủy, hoặc một kết quả đã quá cũ.
5. `catch (OperationCanceledException)` xử lý đường đi hủy bình thường; `catch (Exception)` ghi lỗi bất thường thay vì để một Task bị bỏ quên với exception không được quan sát.
6. Mỗi lượt request **tự Dispose CancellationTokenSource của chính mình** trong `finally` sau khi hoạt động kết thúc. Không dispose ngay nguồn đang bị các công việc khác dùng mà không quản lý vòng đời.
7. `OnDisable`/`OnDestroy` tăng generation và gửi yêu cầu hủy. Việc hủy không bảo đảm `finally` đã chạy ngay lập tức; lifecycle của Task có thể kết thúc sau đó.

Mẫu trên là ví dụ **một UI request được gọi tuần tự trên Unity main thread**. Nó không thiết kế để nhiều thread khác nhau gọi trực tiếp `RequestMessage` cùng lúc. Khi có multi-thread thực sự, việc sửa `generation`, `currentSource` và danh sách state cần cơ chế đồng bộ hoặc một queue chuyển về main thread.

### 8.2. Các lỗi thường gặp với async trong Unity

- **Dùng `async void` bừa bãi:** caller không thể `await` để quan sát kết quả; exception khó gom về một nơi. Với tác vụ có thể chờ, ưu tiên `async Task` và có một điểm gọi quản lý Task/exception. Event handler `async void` đôi khi là giao diện bắt buộc, khi đó phải tự bao toàn bộ lỗi.
- **Dùng `Task.Run` rồi gọi `transform.position = ...`:** Unity API phần lớn không an toàn trên worker thread. Chỉ thực hiện CPU work thuần trên thread nền, rồi marshal kết quả về luồng chính.
- **Tin rằng `Cancel()` luôn dừng tác vụ:** nếu API không quan sát token, công việc vẫn chạy; kết quả phải được kiểm tra stale khi về.
- **Sử dụng `ConfigureAwait(false)` rồi chạm Unity API:** continuation có thể chạy ngoài main thread. Chỉ dùng khi toàn bộ đoạn sau là logic thuần phù hợp, hoặc có bước đưa về main thread.
- **Dispose token source không đúng owner:** việc nguồn token bị dispose sớm có thể gây lỗi truy cập các API của source trong tác vụ khác; ownership phải rõ.
- **Không dùng `try/finally` cho tài nguyên:** exception/cancellation khiến đường code giải phóng bị bỏ qua.

## 9. UnityWebRequest: dừng request và Dispose theo quyền sở hữu

Tải JSON, icon hoặc dữ liệu từ server là trường hợp thực tế của kết quả về muộn. Với `UnityWebRequest`, cần nghĩ đến cả **thao tác mạng**, **dữ liệu trả về** và **vòng đời UI**.

### 9.1. Một request đọc dữ liệu trong coroutine

Ví dụ đơn giản minh họa xử lý kết quả và dispose bằng `using`:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

public class SimpleRequestExample : MonoBehaviour
{
    [SerializeField] private string url =
        "https://example.com/game-config.json";

    private IEnumerator Start()
    {
        using (UnityWebRequest request = UnityWebRequest.Get(url))
        {
            yield return request.SendWebRequest();

            if (request.result != UnityWebRequest.Result.Success)
            {
                Debug.LogWarning(request.error, this);
                yield break;
            }

            string json = request.downloadHandler.text;
            Debug.Log($"Nhận {json.Length} ký tự.", this);
        }
    }
}
```

Đây là mẫu nhỏ nhằm minh họa **lifetime của request**, không phải client mạng hoàn chỉnh. Domain `example.com` là placeholder và đường dẫn `/game-config.json` không được bảo đảm tồn tại; không dùng nó để kiểm tra request thật. Ở các phiên bản Unity cũ, API kiểm tra kết quả request có thể khác; dùng API tương thích Editor mục tiêu.

**Những giới hạn của mẫu:**

- Nếu người dùng đổi lựa chọn khi request chưa xong, đoạn code trên **chưa có generation check**.
- `using` bảo đảm đường đi dispose của request theo vòng đời iterator khi nó được giải phóng đúng cách; với một hệ thống thực tế, không nên chỉ dựa vào việc StopCoroutine tự động hoàn thành mọi cleanup của request mạng.
- Nếu cần **chủ động hủy mạng khi panel đóng**, giữ reference tới request và gọi `Abort()`/`Dispose()` đúng owner, phối hợp với việc dừng coroutine và tránh double-dispose.
- Với request đã thành công, parse/validate dữ liệu trước khi áp dụng, kiểm tra phiên yêu cầu và scene/panel còn hợp lệ. JSON tải từ mạng là dữ liệu **không đáng tin mặc định**.

### 9.2. Pattern áp dụng với request thật

Một controller preview/network nên có logic tương tự:

```text
Request mới:
  tăng generation
  yêu cầu hủy request trước nếu không còn cần
  bắt đầu request và nhớ owner/handle

Request hoàn tất:
  xác định request có thành công hay không
  kiểm tra generation, trạng thái panel, scene/session
  nếu stale: bỏ kết quả và dọn request/handler
  nếu current: validate dữ liệu, áp dụng rồi dọn request

Panel bị disable/destroy:
  tăng generation
  Abort request đang sở hữu nếu cần
  StopCoroutine/Cancel token phù hợp
  Dispose request/handler ở đúng nơi, không giải phóng hai lần
  bỏ reference đến object đã hủy
```

**Cẩn thận phân biệt ownership:** nếu một service mạng **dùng chung** request cho nhiều consumer, panel đóng không được tùy ý `Abort` request còn phục vụ consumer khác. Service phải quản lý refcount/đăng ký hoặc tạo request riêng theo từng consumer.

### 9.3. Về thread và callback dữ liệu

Không cập nhật `GameObject` từ callback hoặc Task tiếp tục ở worker thread. Nếu API bất đồng bộ bên ngoài trả kết quả ở thread nền, đưa **dữ liệu C# thuần** về một queue và tiêu thụ trên Unity main thread (thường trong `Update` hoặc qua một dispatcher được quản lý). Generation ID phải được đánh giá tại **thời điểm main thread chuẩn bị áp dụng**, không chỉ khi worker gửi callback.

## 10. Addressables, asset tải muộn và handle bị bỏ quên

Trong dự án nhiều prefab, ảnh, âm thanh hoặc scene, **Addressables** là một lựa chọn để quản lý tài nguyên tải bất đồng bộ. Cần hiểu mô hình ownership, kể cả khi bài thực hành chỉ dùng prefab gán trực tiếp.

### 10.1. Hai kiểu thao tác phải dọn khác nhau

| Cách tạo/tải | Resource nhận được | Cách dọn điển hình |
| --- | --- | --- |
| `Addressables.LoadAssetAsync<T>(key)` | `AsyncOperationHandle<T>` tới asset đã tải. | `Addressables.Release(handle)` khi không còn ai cần quyền sở hữu handle, tuân theo lifecycle phụ thuộc. |
| `Addressables.InstantiateAsync(key)` | Instance được Addressables quản lý (và operation handle tùy cách gọi). | `Addressables.ReleaseInstance(instance)` hoặc overload theo handle tương ứng, không chỉ `Destroy` theo thói quen. |
| `Instantiate(prefab)` với prefab reference thông thường | GameObject clone do bạn tạo trong scene. | `Destroy(instance)` khi không cần; không `Destroy` prefab asset gốc. |
| UnityWebRequest | Request, download handler và dữ liệu. | `Abort` khi cần, `Dispose`/`using` theo owner; quản lý dữ liệu đã chuyển vào Unity object nếu có. |

**Tránh double release.** Không gọi `Addressables.Release(handle)` hai lần lên cùng một quyền sở hữu; không gọi `ReleaseInstance` cho một GameObject không do `Addressables.InstantiateAsync` tạo ra. Cách giải phóng phải khớp với API tạo resource và cách reference count được quản lý.

### 10.2. Nếu yêu cầu A lỗi thời trước khi Addressables hoàn tất

Giả sử bắt đầu tải prefab A qua Addressables, người dùng đổi sang B. Không nên mặc định `StopCoroutine` hoặc `CancellationToken.Cancel` sẽ chặn hoàn toàn quá trình load đã gửi tới hệ thống Addressables. Thiết kế an toàn:

1. Đánh dấu request A **stale** bằng generation mới.
2. Nếu operation của A vẫn hoàn tất, **kiểm tra generation** trước khi Instantiate hoặc dùng result.
3. **Release handle của A** khi không còn ai cần nó, kể cả khi nó hoàn tất sau khi panel đã đóng.
4. Với instance đã được Addressables tạo ra, dùng **ReleaseInstance** đúng API để dọn.
5. Nếu B là yêu cầu hiện hành, chỉ B có quyền thay đổi trạng thái UI/preview.

**Quy tắc riêng:** không release asset handle quá sớm nếu một instance hoặc hệ thống khác còn dựa vào asset được tải qua handle ấy. Cân nhắc quản lý reference count và thứ tự dọn **instance trước, quyền sở hữu asset sau** theo API sử dụng.

### 10.3. Tải scene và tài nguyên tồn tại lâu hơn một panel

Một scene được tải bất đồng bộ có thể hoàn tất sau khi người chơi thay đổi ý định. Không thể áp dụng máy móc “hủy coroutine = hủy load scene” cho mọi phiên bản/API. Nếu thao tác không thể hủy theo yêu cầu, hệ thống chuyển scene cần có **state machine** rõ ràng, kiểm tra phiên yêu cầu và quyết định cách xử lý khi hoàn tất: bỏ qua, unload scene đã tải nếu được phép hoặc chuyển sang trạng thái phù hợp.

Tương tự, nếu tài nguyên được tải để dùng chung giữa gameplay và UI, việc đóng một panel không có nghĩa toàn bộ bundle/audio/texture được phép giải phóng. **Owner phải gắn với lifetime thực của consumer**, không chỉ với GameObject đang hiển thị.

## 11. Event subscription, object pooling và các resource khác

### 11.1. Tháo đăng ký event

Một event handler có thể giữ reference tới component, khiến callback vẫn được gọi khi người chơi không còn thấy nó, hoặc giữ object sống lâu hơn dự kiến nếu publisher có vòng đời dài.

Mẫu đăng ký/hủy đăng ký:

```csharp
using System;
using UnityEngine;

public class SessionEvents : MonoBehaviour
{
    public event Action ScoreChanged;

    public void RaiseScoreChanged()
    {
        ScoreChanged?.Invoke();
    }
}

public class ScoreIndicator : MonoBehaviour
{
    [SerializeField] private SessionEvents source;

    private void OnEnable()
    {
        if (source != null)
        {
            source.ScoreChanged += Refresh;
        }
    }

    private void OnDisable()
    {
        if (source != null)
        {
            source.ScoreChanged -= Refresh;
        }
    }

    private void Refresh()
    {
        Debug.Log("Cập nhật điểm hiển thị.", this);
    }
}
```

Ví dụ này gồm hai **class MonoBehaviour**; trong một dự án dùng file riêng **SessionEvents.cs** và **ScoreIndicator.cs** sẽ dễ bảo trì. Nếu `source` bị thay giữa lúc đang active, cần hủy đăng ký nguồn cũ rồi đăng ký nguồn mới, thay vì chỉ thay field reference.

Điểm quan trọng không phải mỗi event phải dùng `OnEnable/OnDisable`. Phải chọn cặp subscribe/unsubscribe phù hợp **thời gian cần nghe sự kiện**. Nếu receiver vẫn cần nghe khi component tắt, hãy thiết kế owner khác hoặc cặp đăng ký theo vòng đời dài hơn; đồng thời xử lý trường hợp publisher bị Destroy trước receiver.

### 11.2. Object pool có thể hồi sinh object cũ cho mục đích mới

Khi trả một enemy về pool bằng `SetActive(false)`, C# object và reference của nó có thể còn tồn tại. Lần spawn tiếp theo dùng lại cùng instance. Nếu một callback cũ của **lượt sử dụng trước** quay về, nó có thể gán dữ liệu target cũ lên một enemy mới.

Cách xử lý:

- Mỗi lần **thuê object từ pool**, tăng generation/session ID hoặc khởi tạo một lifetime token mới.
- Khi **trả về pool**, vô hiệu mọi request còn treo và dọn các tài nguyên chỉ thuộc lần thuê đó.
- Reset trạng thái như target, velocity, hiệu ứng, timer, callback và subscription theo trách nhiệm.
- Không giả định `Awake` chạy lại khi bật object đã tồn tại.
- Nếu một load tài nguyên đang được service bên ngoài sở hữu, không giải phóng resource dùng chung chỉ vì một enemy được trả về pool.

### 11.3. Một bảng ownership ngắn

| Resource hoặc hoạt động | Chủ sở hữu thường gặp | Quy tắc dọn |
| --- | --- | --- |
| Coroutine chỉ phục vụ panel preview | Component panel/controller | Dừng khi panel không còn cần, vô hiệu generation. |
| `CancellationTokenSource` của một request | Request/controller điều phối | Yêu cầu hủy, sau đó dispose khi không còn task nào sử dụng source. |
| GameObject clone tạo bằng `Instantiate` | Spawner/preview controller hoặc hệ thống nhận ownership | `Destroy` khi không cần; xóa reference sau khi dọn. |
| UnityWebRequest | Request/service tạo ra nó | Abort nếu cần và Dispose đúng một lần. |
| Addressables handle | Service/load scope nhận handle | Release theo đúng cặp API khi không còn dùng. |
| Event handler đăng ký lên publisher | Subscriber hoặc cơ chế subscription quản lý | Hủy đăng ký khi không còn nghe; xử lý đổi nguồn. |
| `NativeArray`/`NativeList`/`JobHandle` | Hệ thống/jobs quản lý native data | Hoàn thành/phối hợp job trước khi dispose tài nguyên native đúng quy tắc. |
| GPU resource tự tạo (texture/buffer) | Hệ thống render tạo ra nó | Release/Dispose/Destroy theo API; không lẫn với asset chia sẻ. |

Không nên chạy các thao tác giải phóng phụ thuộc luồng chính từ worker thread nếu API Unity không cho phép. Nếu tác vụ nền tạo dữ liệu thuần, làm sạch dữ liệu nền an toàn và đưa thao tác đụng tới UnityEngine.Object về main thread.

## 12. Ba bất biến giúp review code bất đồng bộ

Khi đọc một đoạn code có `yield`, `await` hoặc callback trả về, hãy kiểm tra ba **bất biến** sau.

### Bất biến 1 — Không có kết quả lỗi thời được áp dụng

> Một tác vụ chỉ thay đổi UI/gameplay nếu request/lifetime của nó vẫn còn hiện hành.

Có thể thực hiện bằng `generation`, `requestId`, trạng thái selection, scene ID, session ID hoặc hợp đồng tương tự. Nếu một task không bị hủy được, generation guard vẫn chặn stale result.

### Bất biến 2 — Mọi tài nguyên đã nhận đều có đường giải phóng

> Mỗi lần cấp phát/tải/đăng ký thành công có đúng một owner và một đường cleanup tương ứng, kể cả khi exception hoặc cancellation xảy ra.

Ví dụ sau khi nhận Addressables handle, một nhánh stale **không được chỉ `return`** mà quên `Release`. Sau khi nhận GameObject clone, nhánh bị vô hiệu phải `Destroy` đúng clone. Đối với event, unsubscribe đúng handler đã subscribe.

### Bất biến 3 — Không sửa Unity scene từ thread không phù hợp

> Các thao tác cần Unity main thread chỉ diễn ra tại nơi bảo đảm main-thread context.

Một background task có thể giải nén bytes hoặc tính dữ liệu thuần, nhưng không được tùy tiện tạo GameObject, chỉnh Transform, đổi Sprite của UI hoặc gọi API Unity trên worker thread. Sau khi quay về main thread, **vẫn phải kiểm tra generation/lifetime**; thread đúng không đồng nghĩa request còn hợp lệ.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Chọn B nhưng cuối cùng thấy A | Request A chậm hơn và ghi đè kết quả B. | Dùng latest-wins generation; kiểm tra ngay trước khi áp dụng. |
| Tắt panel rồi vẫn thấy popup hoặc log “đã tải” | Task/callback vẫn chạy sau `OnDisable`. | Invalidate generation, yêu cầu hủy, kiểm tra panel còn sống trước side effect. |
| `MissingReferenceException` sau khi đổi scene | Callback dùng Component/GameObject đã bị Destroy. | Dọn ở lifecycle phù hợp; kiểm tra reference và session trước khi dùng. |
| Nhấn liên tục làm sinh nhiều GameObject | Mỗi callback thành công đều Instantiate mà không kiểm soát concurrency. | Chọn chính sách latest-wins/first-wins/queue; dọn instance cũ. |
| Game bị đứng khi “chờ” | Dùng `while` bận trên main thread để đợi thời gian hoặc request. | Dùng coroutine, async operation hoặc `await`; không block Player Loop. |
| Coroutine đã dừng nhưng download vẫn chạy | Tác vụ tải ngoài coroutine không nhận lệnh hủy. | Hủy operation qua API riêng nếu hỗ trợ; dọn handle khi hoàn tất. |
| Memory tăng sau mỗi lần mở/đóng UI | Request/Addressables handle/texture/instance/event không được release. | Theo dõi ownership, dọn đúng API, dùng Memory Profiler/Profiler. |
| Error “get_transform can only be called from main thread” hoặc tương tự | `Task.Run`/continuation chạy trên worker thread và chạm Unity API. | Chỉ xử lý dữ liệu thuần ở background; marshal kết quả về Unity main thread. |
| Hủy token nhưng tác vụ vẫn ghi state | Task không quan sát token hoặc đã qua điểm hủy. | Check token và generation sau await, trước side effect. |
| Dispose token source gây lỗi khó tái hiện | Nguồn token bị dispose trước khi các task đang dùng hoàn tất. | Thiết kế rõ owner; yêu cầu hủy trước và dispose sau khi task kết thúc trong `finally`. |
| Pool object có trạng thái cũ | Callback cũ của lượt dùng trước cập nhật instance tái sử dụng. | Reset generation/lifetime mỗi lần lấy/trả pool; dọn subscription. |
| Mất sự kiện hoặc nhận sự kiện nhiều lần | Đăng ký trùng, không hủy đăng ký hoặc hủy sai nguồn event. | Subscribe/unsubscribe đối xứng theo vòng đời phù hợp; theo dõi publisher. |
| Pause rồi timer UI không chạy | Dùng `WaitForSeconds` hoặc `Time.deltaTime` chịu `timeScale`. | Dùng unscaled/realtime timer khi yêu cầu UI độc lập gameplay time. |
| Release asset rồi instance hiện texture bị thiếu | Đã giải phóng tài nguyên còn consumer đang sử dụng. | Quản lý reference count/owner; release sau khi các consumer hoàn tất. |
| Test qua Editor nhưng bản build lỗi | Khác biệt timing, asset load, platform, input hoặc script phụ thuộc Editor. | Test trên thiết bị đích và cấu hình build thật; đo Profiler. |

## 14. Kiểm thử race condition có chủ đích

### 14.1. Bộ kịch bản tối thiểu

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T1 — Một yêu cầu | Chọn A và không làm gì thêm. | A xuất hiện sau độ trễ. |
| T2 — Mới nhất thắng | Chọn A, sau đó chọn B trước khi A hoàn tất. | Chỉ B được áp dụng; A bị discard khi hoàn tất. |
| T3 — Đảo thứ tự | Chọn B, rồi chọn A ngay sau đó. | A là lựa chọn mới nhất, cuối cùng phải thấy A dù mất nhiều thời gian hơn. |
| T4 — Hủy theo lifetime | Chọn A rồi disable controller trước khi hoàn tất. | Không còn preview mới phát sinh từ request A; preview cũ do controller sở hữu bị dọn. |
| T5 — Re-enable | Disable rồi bật lại controller, chọn B. | Một yêu cầu mới hợp lệ có thể hoàn tất và hiển thị B. |
| T6 — Nhiều lần chọn | Chọn A → B → A → B liên tiếp. | Chỉ lựa chọn cuối cùng được áp dụng; không có object duplicate tồn lại do controller. |
| T7 — Thiếu reference | Gỡ prefab hoặc display anchor trong Inspector. | Có log cấu hình thiếu; không chạy `Instantiate` với reference rỗng. |
| T8 — Thay scene/Destroy | Request đang đợi, scene bị unload hoặc controller bị Destroy. | Không có callback dùng lại object đã chết; request/handle theo lifetime được dọn. |

**Lưu ý với T3:** sau khi B được bắt đầu, A được chọn **cuối cùng**; theo chính sách latest-wins, kết quả A phải được phép áp dụng dù hoàn tất muộn. Điều này chứng minh code không chỉ “ưu tiên tác vụ nhanh” mà thực sự tuân theo ý định mới nhất.

### 14.2. Unit test và PlayMode test kiểm tra khác nhau

- **Unit/EditMode test** có thể kiểm tra logic controller thuần: request ID mới hơn khiến request ID cũ bị từ chối, trạng thái closing chặn apply, chuyển state đúng theo chính sách.
- **PlayMode test** nên kiểm tra vòng đời `MonoBehaviour`, nút/callback, coroutine qua frame, Instantiate/Destroy, OnDisable và tương tác scene.
- **Integration test** cho Addressables/UnityWebRequest cần dùng dữ liệu/tài nguyên kiểm soát được, chủ động làm chậm/đảo thứ tự hoàn tất và kiểm tra đường release. Không nên phụ thuộc trực tiếp vào tốc độ mạng thật để quyết định test pass/fail.
- **Player build test** trên thiết bị mục tiêu giúp phát hiện độ trễ, giới hạn bộ nhớ và khác biệt API/pipeline mà Editor không bộc lộ đầy đủ.

Để test ổn định, hãy **điều khiển thời gian hoàn tất**, ví dụ mock loader có thể hoàn tất A/B theo thứ tự bạn chọn. `WaitForSecondsRealtime` ở bài thực hành đủ để quan sát trực quan nhưng không phải cách lý tưởng cho một bộ test tự động lớn vì vẫn phụ thuộc lịch frame.

### 14.3. Theo dõi tài nguyên

Trong Editor, mở **Console** để quan sát request ID và đường apply/discard. Mở **Profiler**, xem số GameObject, hoạt động CPU và lượng memory ở mức có ý nghĩa; dùng **Memory Profiler** nếu cần phân tích managed/native allocation, texture và asset reference.

Kiểm tra lặp lại chu kỳ mở/đóng UI nhiều lần; nếu số instance hoặc handle đang sở hữu tăng mãi dù đã đóng panel, đó là dấu hiệu cần rà soát. Không kết luận chỉ dựa vào một chỉ số memory sau một lần chạy, vì cache, GC và cơ chế unload asset của Unity có thể làm biểu đồ dao động không đồng nghĩa leak.

## 15. Bài tập vận dụng

### Bài 1 — Tìm race logic

Người chơi chọn skin A mất 2,4 giây để tải, rồi sau 0,1 giây chọn skin B mất 0,3 giây. Cả hai callback đều đặt `preview.sprite = loadedSprite` mà không kiểm tra phiên yêu cầu.

**Câu hỏi:** lựa chọn nào xuất hiện sau cùng và vì sao? Đề xuất một thay đổi để luôn giữ lựa chọn mới nhất, kể cả khi loader không hỗ trợ cancellation.

### Bài 2 — Hủy không bảo đảm cleanup

Một request tải prefab qua Addressables đã được bắt đầu. Panel đóng; developer gọi `StopCoroutine` rồi bỏ reference tới operation handle. Sau đó tải hoàn tất.

**Câu hỏi:** có những lỗi nào có thể xảy ra? Hãy mô tả đường xử lý khi kết quả đã stale và API load không thể hủy thực sự.

### Bài 3 — Vòng đời object pool

Enemy E được lấy từ pool, bắt đầu tìm đường tới mục tiêu A. Enemy bị trả về pool trước khi kết quả tính đường đi về; sau đó cùng instance E được lấy ra để đi tới mục tiêu B. Kết quả cũ A được trả về.

**Câu hỏi:** cần đặt generation/lifetime ở đâu để không áp đường đi cũ A lên lượt thuê mới? Khi nào tăng generation và reset dữ liệu?

### Bài 4 — Đúng owner

Một Texture được tải qua service và cả **Inventory UI** và **Shop UI** đều đang dùng. Inventory đóng, lập trình viên gọi Release handle chung ngay lập tức.

**Câu hỏi:** tại sao cách này có thể sai? Đề xuất owner/refcount để chỉ release khi không còn consumer.

### Bài 5 — Phân biệt thời gian

Một countdown dùng `WaitForSeconds(2f)` và người chơi pause bằng `Time.timeScale = 0`. Một thông báo UI cần tự ẩn sau 2 giây thực kể cả khi pause.

**Câu hỏi:** nên chọn API chờ nào? Vì sao cả hai công việc không nên dùng chung đồng hồ theo mặc định?

### Bài 6 — Kiểm tra ví dụ chính

Chạy `PreviewRaceDemo`, bấm A rồi B, sau đó thử disable controller ngay khi B đang chờ. Ghi log dự kiến, số preview đang tồn tại và vai trò của `generation`, `StopAllCoroutines`, `Destroy`.

### Gợi ý tự đối chiếu

**Bài 1:** B xong tại khoảng 0,4 giây, A xong tại khoảng 2,4 giây. Nếu cả hai đều ghi đè state, A có thể xuất hiện cuối cùng dù B là lựa chọn mới nhất. Dùng mã generation tăng khi chọn B; callback A phải kiểm tra request ID và bỏ kết quả cũ.

**Bài 2:** StopCoroutine không được coi là hủy operation Addressables; handle bị bỏ quên có thể giữ reference/resource, còn callback không được kiểm soát có thể cập nhật panel đã mất. Cần ghi ownership, invalidate request, chờ/nhận completion theo cơ chế phù hợp rồi **Release handle/ReleaseInstance đúng API**, kể cả với kết quả stale.

**Bài 3:** generation thuộc **mỗi instance E và mỗi lượt thuê hợp lệ**. Khi trả về pool hoặc cấp cho nhiệm vụ B, tăng generation, yêu cầu hủy nhiệm vụ cũ nếu được, dọn effect/subscription riêng; kết quả đường tới A không khớp generation mới nên bị bỏ.

**Bài 4:** texture/service là shared resource; Inventory không có toàn quyền release khi Shop vẫn dùng. Service giữ quyền sở hữu handle và đếm/đăng ký consumer, chỉ dọn khi không còn consumer hợp lệ.

**Bài 5:** thông báo UI muốn độc lập pause nên dùng `WaitForSecondsRealtime(2f)` (hoặc timer unscaled tương đương). Countdown gameplay thường dùng `WaitForSeconds` để pause theo `Time.timeScale`.

**Bài 6:** khi A và B đang chờ, generation hiện hành ứng với B; nếu B trả về trước khi disable, nó có thể được hiển thị trong thời gian ngắn rồi bị `Destroy` khi controller tắt. Nếu disable trước cả hai lần hoàn tất, không có preview mới. Trong mọi trường hợp, `generation` vô hiệu kết quả cũ; `StopAllCoroutines` dừng các coroutine thuộc component; `Destroy` dọn clone đang sở hữu.

## 16. Checklist trước khi phát hành tính năng bất đồng bộ

- [ ] Xác định **chính sách cạnh tranh**: latest wins, first wins, queue hay chấp nhận mọi kết quả.
- [ ] Mỗi request có request ID/generation hoặc cơ chế xác định tính hiện hành tương đương.
- [ ] Sau mỗi điểm `yield`/`await`/callback, kiểm tra lifetime và request ID **trước side effect**.
- [ ] Nếu hủy được, có đường gửi tín hiệu hủy đúng API; nếu không, vẫn có đường discard stale an toàn.
- [ ] Mỗi GameObject/request/Addressables handle/event subscription/native resource có **owner và cleanup** rõ ràng.
- [ ] Cleanup an toàn khi chạy lặp ở `OnDisable`/`OnDestroy` và khi dùng object pooling.
- [ ] Không cập nhật Unity scene hay gọi Unity API không an toàn từ background thread.
- [ ] Hệ thống không giả định coroutine là thread mới hoặc `Cancel()` đồng nghĩa công việc chắc chắn đã dừng.
- [ ] Timer dùng đúng **scaled** hoặc **unscaled** time theo thiết kế gameplay/UI.
- [ ] Có test cho kết quả hoàn tất **đảo thứ tự**, đóng UI giữa chừng, đổi scene, Destroy và re-enable.
- [ ] Test có dữ liệu/độ trễ được kiểm soát; không dựa vào mạng thật hoặc tốc độ máy để pass ngẫu nhiên.
- [ ] Đã dùng Console, Profiler và (nếu cần) Memory Profiler để quan sát tài nguyên còn sống sau nhiều lượt mở/đóng.
- [ ] Bản build trên thiết bị đích đã được kiểm tra về độ trễ tải, bộ nhớ và hiệu năng thay vì chỉ dựa vào Play Mode của Editor.

**Kết quả của bài:** người học biết phòng ngừa race condition ngay cả với coroutine trên một luồng, từ chối kết quả trả về muộn bằng request generation, kết hợp cancellation với kiểm tra trạng thái trước khi áp dụng, và dọn đúng tài nguyên của từng hệ thống. Đây là nền tảng để triển khai an toàn các tác vụ tải prefab, âm thanh, texture, scene, dữ liệu mạng và lưu tiến trình trong trò chơi Unity.
