# Kiểm tra rò rỉ qua nhiều vòng chơi và nhiều lần chuyển scene trong Unity

Một game Unity có thể chạy ổn sau năm phút nhưng dần tăng bộ nhớ sau mỗi lần vào level, trở về menu hoặc chơi lại. Tới lần thứ 20, bản Android bị hệ điều hành đóng, còn Editor chỉ có biểu hiện chậm dần. Nguyên nhân có thể là **listener giữ đối tượng cũ**, **Addressables handle chưa release**, **RenderTexture được tạo lại**, hoặc **pool tiếp tục giữ tài nguyên của các lượt trước**. Nhưng bộ nhớ tăng chưa tự chứng minh có rò rỉ: cache, warm-up, GC heap và allocator cũng khiến biểu đồ tăng rồi ổn định.

Bài thuộc chương **Bộ nhớ và tải** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, quản lý scene, GameObject và prefab, viết hành vi bằng C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là xây một **phép thử lặp có thể tái hiện**, xác định **ai sở hữu tài nguyên**, tìm đường tham chiếu giữ lại và xác minh bản sửa qua nhiều lượt chơi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **managed memory**, **native memory**, **graphics memory** và bộ nhớ hệ điều hành báo cáo.
2. Nhận diện **rò rỉ thật**, **giữ tài nguyên ngoài ý muốn**, **cache hợp lệ** và **đỉnh sử dụng của pool**.
3. Thiết kế vòng đo nhiều lượt chơi, nhiều lần load/unload scene với **cùng mốc quan sát**.
4. Dùng **Unity Memory Profiler**, CPU Profiler và số đếm owner để tìm tài nguyên tăng không có lý do.
5. Phân tích **managed reference path**, static events, UnityEvent listeners và `DontDestroyOnLoad`.
6. Quản lý đúng vòng đời `Addressables.LoadAssetAsync`, `Addressables.Release` và instance được tạo từ asset.
7. Giải phóng tài nguyên tự tạo như `RenderTexture`, `Texture2D` và `Material` đúng owner.
8. Kiểm soát coroutine, async completion và đăng ký sự kiện khi scene/panel bị hủy.
9. Đánh giá `SceneManager.UnloadSceneAsync`, `Resources.UnloadUnusedAssets`, GC và Enter Play Mode Options đúng vai trò.
10. Viết bài kiểm thử lặp scene và một báo cáo **baseline → reproducer → reference path → fix → retest**.

## 2. Định nghĩa rò rỉ trong một game Unity

Trong C# thuần, rò rỉ thường biểu hiện ở **object không còn cần nhưng vẫn được giữ bởi một strong reference**, khiến GC không thu gom. Trong Unity còn có **native objects và GPU resources** cần vòng đời riêng; object C# mất reference không đồng nghĩa tài nguyên engine đã được dọn ngay.

~~~mermaid
flowchart TD
    A[Qua thêm một vòng chơi] --> B{Bộ nhớ hoặc object count tăng?}
    B -- Không --> C[Chưa thấy dấu hiệu giữ thêm]
    B -- Có --> D{Tăng rồi ổn định?}
    D -- Có --> E[Kiểm tra cache, pool, heap high-water]
    D -- Không --> F[Kiểm tra owner, refs và lifecycle]
    F --> G[Managed reference path]
    F --> H[Native/graphics allocations]
    F --> I[Addressables/ref counts]
    G --> J[Fix và retest cùng kịch bản]
    H --> J
    I --> J
~~~

| Hiện tượng | Có chắc là leak? | Ví dụ |
| --- | --- | --- |
| Object count tăng từng lượt không quay về | Dấu hiệu mạnh, cần xem owner | Mỗi lần mở scene thêm một presenter có static listener |
| Reserved memory tăng rồi đứng yên | **Chưa chắc** | Managed heap/allocator giữ vùng nhớ để tái sử dụng |
| Pool tăng tới capacity rồi ổn định | Thường là chính sách giữ tài nguyên | Pool projectile giữ tối đa 200 object |
| Addressables handle không release | Có khả năng giữ asset/dependencies ngoài ý muốn | Mở cửa hàng nhiều lần, mỗi lần LoadAssetAsync |
| RenderTexture mới mỗi lượt, không Destroy | Có khả năng leak native/GPU resources | Camera minimap đổi scene liên tục |
| Texture còn trong Memory snapshot sau scene unload | Chưa đủ chứng cứ | Material, cache, Addressables hoặc scene khác vẫn tham chiếu |
| CPU GC Alloc lớn trong một frame | **Không đồng nghĩa memory leak** | Dựng nhiều string rồi GC thu gom |
| Hệ điều hành đóng app vì memory | Vượt ngân sách; cần xác định loại memory | Texture/RT, heap, native allocator hoặc nhiều nguyên nhân |

**Định nghĩa thực dụng:** tài nguyên được coi là *giữ ngoài ý muốn* khi **vòng đời nghiệp vụ của nó đã kết thúc nhưng một owner không còn hợp lệ vẫn giữ nó**. Đây là đối tượng cần tìm, không phải mọi allocation còn hiện trong profiler.

## 3. Những vùng nhớ cần tách khi chẩn đoán

| Vùng | Thường chứa | Cách quan sát |
| --- | --- | --- |
| **Managed heap** | C# arrays, lists, delegates, state DTOs, closures | Memory Profiler managed objects + references |
| **Unity native memory** | GameObject/Component nội bộ, Mesh, AudioClip, texture objects | Memory Profiler native objects/allocations |
| **Graphics/driver memory** | GPU texture storage, RenderTextures, buffers | Graphics/Memory Profiler và GPU tools nếu hỗ trợ |
| **Audio memory** | AudioClip compressed/decompressed data, streaming buffers | Audio Profiler + Memory Profiler |
| **Allocator/engine overhead** | Pools, reserved memory, internal caches | Theo dõi reserved/allocated trends |
| **OS process footprint** | Resident/set và nhiều vùng runtime/driver khác | Công cụ nền tảng Android/iOS/desktop |

**Ba phép đo không thay thế nhau:** `Profiler.GetTotalAllocatedMemoryLong()`, managed heap và tổng bộ nhớ process do OS báo cáo là những đại lượng khác nhau. Tùy platform/version, profiler không hiển thị chính xác toàn bộ driver allocations.

### Một ví dụ cảnh báo

Lần đầu vào Level01, Unity load texture, shader variants, AudioClips và warm-up animation. Bộ nhớ tăng 250 MB. Lần hai tăng thêm 5 MB rồi từ lần ba tới lần mười giữ gần như ổn định. Đây **có thể là cache và pool bình thường**.

Ngược lại, sau mỗi lần rời Level01, vẫn còn thêm **một instance `LevelHudController` và một RenderTexture 1024²**, tổng count tăng 1, 2, 3, 4… theo số lượt. Đây là tín hiệu mạnh về ownership hoặc unsubscribe bị lỗi.

## 4. Thiết kế một vòng thử có thể lặp lại

Thay vì bật game lên và xem thanh memory, hãy định nghĩa **một transaction vòng chơi**:

~~~text
Bootstrap/Main Menu (điểm đo B0)
    ↓
Load Level01
    ↓
Spawn wave → đánh nhau → mở inventory → hiển thị minimap
    ↓
Thoát level → Unload Level01 → trở lại Main Menu
    ↓
Đợi quá trình unload/cleanup phù hợp (điểm đo B1)
    ↓
Lặp tương tự: B2, B3, ... B20
~~~

### Chuẩn hóa workload

- Chọn một **seed/dữ liệu spawn cố định**, cùng 100 enemy, 20 hit effects, 5 inventory opens cho mỗi lượt.
- Chỉ có **một Bootstrap manager** tồn tại qua scene; không tạo bản thứ hai khi về Main Menu.
- Giữ chất lượng đồ họa, resolution, camera path, số asset và runtime backend giống nhau.
- Xác định thời điểm chụp snapshot: **sau scene unload, sau khi các release đã hoàn thành**, không so một ảnh ở giữa load với một ảnh ở menu.
- Tách **warm-up** và **vòng đo**. Ví dụ warm-up 2 vòng, rồi đo thêm 10–20 vòng.
- Ghi cả **số lần tạo**, **số lần release**, **số tài nguyên còn sống** và thời gian của các thao tác.

**Mốc ổn định phải được định nghĩa theo trạng thái**, không chỉ “đợi hai giây”. Nếu Addressables vẫn đang tải hoặc một scene additive chưa unload xong, snapshot chưa ở trạng thái tương đương. Có thể dùng khoảng chờ cố định bổ sung để hệ thống ổn định, nhưng cần có **completion signals** cho operations quan trọng.

## 5. Đọc Memory Profiler snapshot một cách có hệ thống

Dùng **Memory Profiler package** tương thích với Unity version đang chạy. Giao diện và thuật ngữ có thể thay đổi giữa các phiên bản, nhưng quy trình phân tích vẫn tương tự.

### Các mốc snapshot nên có

| Snapshot | Thời điểm | Mục đích |
| --- | --- | --- |
| **S0** | Sau khởi động/warm-up tại Main Menu | Baseline ban đầu |
| **S1** | Sau vòng chơi thứ 3, đã unload và cleanup | Kiểm tra giai đoạn cache ổn định |
| **S2** | Sau vòng thứ 10, ở cùng Main Menu | Xem tài nguyên có tăng theo lượt |
| **S3** | Sau vòng thứ 20, ở cùng Main Menu | Xác nhận xu hướng và quy mô |
| **H1** | Khi đang chơi Level01 | Biết những asset nào **được phép còn sống** khi level active |

Không chỉ so S0 với H1. Một Level đang active phải có nhiều object/texture hơn Main Menu; sự khác biệt đó **không phải leak**.

### Quy trình phân tích

1. Trong Player Development Build, kết nối Memory Profiler theo khả năng của nền tảng.
2. Chụp S0, S1, S2, S3 tại **cùng trạng thái scene/owner**.
3. Dùng chế độ compare/diff để tìm loại tăng: **Managed Objects, Native Objects, Graphics/Textures, Strings, arrays, Audio**.
4. Sắp theo **count** và **size**, xem asset/object types và retained references.
5. Chọn một object không nên còn sau unload rồi kiểm tra **References/Paths to Root** nếu snapshot/tooling hỗ trợ.
6. Quay lại code của **owner đang giữ reference**, không chỉ tối ưu đối tượng bị giữ.
7. Sau khi sửa, chạy lại đủ số vòng với workload giống hệt; so tốc độ tăng và lượng còn sống.

### Đọc đường giữ tham chiếu

~~~text
Static event RoundEvents.OnResult
       ↓ delegate.Target
Level01HudPresenter (managed wrapper)
       ↓ field
InventoryViewModel
       ↓ List<Sprite>
Texture assets của Level01
~~~

Trong ví dụ này, sửa chỗ unsubscribe của `Level01HudPresenter` mới giải quyết gốc. Gọi GC nhiều lần hoặc cố xóa texture không phá được **strong reference từ static event**.

**Cẩn thận với Unity object null:** một `MonoBehaviour` đã bị Destroy ở phía native có thể còn managed wrapper trong snapshot vì delegate vẫn giữ nó. Unity có quy tắc so sánh `== null` đặc thù; xem **managed reference graph** và native object status thay vì chỉ so tên object.

## 6. Phân biệt số liệu tăng rồi ổn định với tăng liên tục

Giả sử kết quả minh họa cho một thiết bị sau mỗi 5 vòng:

| Vòng chơi | Native/graphics còn lại (MB) | Pool size | Listener dư |
| --- | ---: | ---: | ---: |
| 0 (sau warm-up) | 420 | 100 | 0 |
| 5 | 428 | 120 | 1 |
| 10 | 438 | 120 | 2 |
| 15 | 449 | 120 | 3 |
| 20 | 460 | 120 | 4 |

**Toàn bộ số liệu là giả định**, không phải benchmark Unity. Pool tăng từ 100 tới 120 rồi dừng, trong khi listener dư tăng đều và memory vẫn tăng. Cần tìm **reference path của listener** và các tài nguyên được giữ theo.

Một cách đọc có ích:

\[
\Delta M_{\text{vòng}} =
\frac{M_{\text{vòng 20}} - M_{\text{vòng 5}}}{20 - 5}
= \frac{460 - 428}{15}
\approx 2.13\ \text{MB/vòng}.
\]

**Slope không tự chẩn đoán leak.** Nó chỉ là tín hiệu chọn hướng điều tra. Nếu sau vòng 20 memory dừng ở 460 MB và ổn định tới vòng 100, có thể là cache đạt trần; phải kiểm tra counts và ownership.

### So sánh nhiều kiểu chi phí

- **Count tăng, bytes nhỏ:** hàng trăm presenter/listeners/Task giữ lại.
- **Bytes tăng, count gần bằng:** texture/RenderTexture được resize lớn hơn, array tăng capacity hoặc asset giữ phân giải khác.
- **Peak tăng nhưng memory menu trở lại:** tải scene có đỉnh cao, có thể cần tối ưu loading peak chứ không phải leak.
- **Reserved tăng, used gần ổn định:** allocator/managed heap high-water; cần quan sát tổng process và số object.
- **GPU memory tăng sau mỗi minimap mở:** kiểm tra `RenderTexture` ownership, không chỉ GC.

## 7. Nguyên nhân phổ biến 1: static event giữ presenter cũ

Static event sống dài hơn scene nếu không được reset/clear đúng lifecycle. Khi một presenter subscribe ở `OnEnable` nhưng không unsubscribe, delegate có thể giữ managed wrapper và những references khác của scene.

### Ví dụ lỗi – không dùng trong sản phẩm

~~~csharp
using System;
using UnityEngine;

public static class RoundEvents
{
    public static event Action<int> ScoreChanged;

    public static void PublishScore(int score)
    {
        ScoreChanged?.Invoke(score);
    }
}

public sealed class LeakyScoreHud : MonoBehaviour
{
    private void OnEnable()
    {
        RoundEvents.ScoreChanged += Render;
    }

    // CỐ TÌNH THIẾU OnDisable và unsubscribe.
    private void Render(int score)
    {
        Debug.Log("Score: " + score);
    }
}
~~~

Sau nhiều lần load/unload Level01, mỗi lần lại có một `LeakyScoreHud` subscribe. GameObject có thể đã bị Destroy phía native, nhưng **delegate.Target vẫn giữ reference tới wrapper**. Một lần `PublishScore` có thể gọi nhiều handlers, thậm chí gây lỗi MissingReference khi callback truy cập object đã bị hủy.

### Cách sửa: đối xứng và snapshot khi bật lại

~~~csharp
using UnityEngine;

public sealed class ScoreHud : MonoBehaviour
{
    [SerializeField] private TMPro.TMP_Text scoreLabel;
    [SerializeField] private int initialScore;

    private void OnEnable()
    {
        RoundEvents.ScoreChanged += Render;
        Render(initialScore); // Thực tế lấy snapshot từ game model.
    }

    private void OnDisable()
    {
        RoundEvents.ScoreChanged -= Render;
    }

    private void Render(int score)
    {
        if (scoreLabel != null)
            scoreLabel.SetText("Score: {0}", score);
    }
}
~~~

**Lưu ý:** `initialScore` trong ví dụ chỉ giúp code biên dịch độc lập. Trong game thật, thay nó bằng điểm hiện tại từ **ScoreState/SessionState**; nếu view bật lại, phải hiện đúng snapshot, không trở về 0.

### Với UnityEvent và lambda

~~~csharp
private void OnEnable()
{
    button.onClick.AddListener(HandleClick);
}

private void OnDisable()
{
    button.onClick.RemoveListener(HandleClick);
}
~~~

Nếu dùng `AddListener(() => Buy(itemId))` rồi `RemoveListener(() => Buy(itemId))` trong một method khác, hai lambda thường là **hai delegate khác nhau**: unsubscribe không tháo được listener đã thêm. Dùng **named handler** hoặc cache đúng delegate instance.

**Đừng “sửa” bằng cách clear toàn bộ static event trong mỗi scene unload**: điều đó có thể xóa listener hợp lệ của Bootstrap hoặc hệ sống xuyên scene. Owner nào đăng ký thì owner đó hủy đăng ký.

## 8. Enter Play Mode Options và vòng chơi trong Editor

Khi bật **Enter Play Mode Options** và **tắt Domain Reload**, static fields và static events có thể tồn tại qua nhiều lần Enter Play Mode. Điều này vừa hữu ích để rút ngắn thời gian phát triển, vừa làm lộ lỗi ownership hoặc tạo cảm giác memory “cộng dồn” chỉ trong Editor.

Một pattern tùy thiết kế là reset **static state do hệ của bạn sở hữu** khi bắt đầu subsystem:

~~~csharp
using UnityEngine;

public static class TestRunEvents
{
    public static event System.Action NewRound;

    public static void RaiseNewRound()
    {
        NewRound?.Invoke();
    }

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
        NewRound = null;
    }
}
~~~

- Cơ chế reset này giúp một event bus thuần static không giữ subscribers từ lần Play trước trong một số cấu hình Editor.
- Không dùng nó thay cho **OnDisable/OnDestroy unsubscribe** theo vòng đời scene; trong một lần chạy Player, scene vẫn có thể unload/load nhiều lần.
- Nếu project dùng **persisted static state có chủ đích**, cần reset theo kiến trúc rõ ràng, không áp `NewRound = null` tùy tiện.
- Để phân biệt Editor artifact với memory issue trong sản phẩm, **chạy Player build** và thử vòng lặp trong cùng một process.

## 9. Nguyên nhân phổ biến 2: Addressables handle chưa release

Load asset qua Addressables thường làm tăng **reference count** của asset và dependencies. Khi scene hoặc panel không cần chúng nữa, owner phải release đúng handle.

### Cần phân biệt đường load và đường giải phóng

| Cách tạo | Cách kết thúc vòng đời thông thường |
| --- | --- |
| `Addressables.LoadAssetAsync<T>()` | `Addressables.Release(handle)` khi mọi consumer đã ngừng dùng |
| `Addressables.InstantiateAsync(...)` | `Addressables.ReleaseInstance(...)` theo instance/handle tương ứng |
| `GameObject.Instantiate(prefab)` từ prefab đã LoadAssetAsync | Destroy instance **trước khi** owner release asset handle, bảo đảm không consumer còn dùng |
| `AssetReference` giữ bởi scene persistent | Bảo đảm load/release policy theo owner, không chỉ tắt GameObject |
| `Resources.Load` | Chỉ có thể unload khi không còn references; dùng lifecycle/API tương ứng và đo |

**Không release bằng cách đoán số lần đã load.** Mỗi operation có một quyền sở hữu rõ ràng; shared asset manager cần reference counting hoặc lease handles của riêng nó.

### AddressablePreviewOwner.cs – một owner duy nhất

Ví dụ menu tải một Sprite addressable, gán vào uGUI Image và release khi panel bị Destroy. Gắn component lên panel **được Destroy khi đóng**, không chỉ SetActive(false).

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.UI;

public sealed class AddressablePreviewOwner : MonoBehaviour
{
    [SerializeField] private AssetReferenceSprite spriteReference;
    [SerializeField] private Image previewImage;

    private AsyncOperationHandle<Sprite> handle;
    private bool ownsHandle;
    private bool completed;

    private IEnumerator Start()
    {
        if (spriteReference == null ||
            !spriteReference.RuntimeKeyIsValid())
            yield break;

        // Một LoadAssetAsync tạo một quyền sở hữu để Release.
        handle = Addressables.LoadAssetAsync<Sprite>(
            spriteReference);
        ownsHandle = true;

        yield return handle;
        completed = true;

        if (handle.IsValid() &&
            handle.Status == AsyncOperationStatus.Succeeded &&
            previewImage != null && isActiveAndEnabled)
        {
            previewImage.sprite = handle.Result;
        }
    }

    private void OnDestroy()
    {
        if (previewImage != null &&
            previewImage.sprite != null &&
            ownsHandle && completed && handle.IsValid() &&
            previewImage.sprite == handle.Result)
        {
            previewImage.sprite = null;
        }

        if (ownsHandle && handle.IsValid())
            Addressables.Release(handle);

        ownsHandle = false;
    }
}
~~~

### Đọc chính sách của mẫu

- Chỉ **một** operation được tạo trong `Start` và được release đúng một lần ở `OnDestroy`.
- Panel bị **disable** không tự release: owner vẫn giữ asset để bật lại, đó là chính sách cache hợp lệ. Muốn release khi disable, cần thiết kế **load lại khi enable** và xử lý operation chưa hoàn tất.
- Nếu scene bị Destroy trong lúc operation đang chạy, việc release handle **không chứng minh tải mạng/IO đã bị hủy tức thì**. Không dùng kết quả async sau khi owner đã chết; với nhiều operations/chuyển scene nhanh, cần một **loading service sống đủ lâu để xử lý completion và cleanup**.
- Mẫu đã ngăn gán Sprite vào view bị disable sau completion, nhưng nếu bật lại sau khi đã tải xong, không có `OnEnable` để gán lại. Với menu thật, thêm hàm bind từ handle đang thành công vào view ở `OnEnable`, hoặc chọn **destroy/recreate panel** theo một policy duy nhất.
- Nếu cùng Sprite còn được UI khác dùng, owner chỉ release **quyền sở hữu handle của mình**; UI còn lại phải có owner/lease riêng. Không tự `Destroy(handle.Result)` vì đây là **asset do Addressables quản lý**.
- Nếu dùng `Addressables.InstantiateAsync` để tạo prefab trực tiếp, đừng chuyển sang `Destroy` thường rồi quên `ReleaseInstance`; phải theo đúng kiểu operation đã tạo.

**Dấu hiệu leak:** sau mỗi lần mở panel rồi Destroy, số handle/dependency còn tồn tại tăng, sprite/texture không giảm ở các mốc ổn định, có reference từ owner sống quá lâu.

## 10. Nguyên nhân phổ biến 3: tài nguyên native/GPU tự tạo

`new RenderTexture`, `new Texture2D`, `new Material` và các GPU buffer được tạo lúc chạy có vòng đời **khác managed arrays**. Chỉ bỏ field reference hoặc đợi GC không phải chiến lược đúng để giải phóng chúng.

### RenderTexture owner rõ ràng

~~~csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class RoundMinimapTarget : MonoBehaviour
{
    [SerializeField] private Camera minimapCamera;
    [SerializeField] private RawImage minimapView;
    [SerializeField, Min(64)] private int textureSize = 512;

    private RenderTexture owned;
    private RenderTexture previousTarget;

    private void OnEnable()
    {
        if (minimapCamera == null)
            return;

        previousTarget = minimapCamera.targetTexture;

        owned = new RenderTexture(
            textureSize, textureSize, 16,
            RenderTextureFormat.ARGB32);

        owned.name = "RoundMinimap_Runtime";
        owned.Create();

        minimapCamera.targetTexture = owned;
        if (minimapView != null)
            minimapView.texture = owned;
    }

    private void OnDisable()
    {
        if (owned == null)
            return;

        if (minimapCamera != null &&
            minimapCamera.targetTexture == owned)
            minimapCamera.targetTexture = previousTarget;

        if (minimapView != null &&
            minimapView.texture == owned)
            minimapView.texture = null;

        owned.Release();
        Destroy(owned);
        owned = null;
        previousTarget = null;
    }
}
~~~

**Điểm chính:** cả Camera và RawImage phải **bỏ reference tới resource thuộc owner** trước khi `Release/Destroy`. Chỉ `RenderTexture.Release()` không thay thế việc Destroy Unity object do `new RenderTexture` tạo. Khi một hệ khác quản lý camera, cần đảm bảo không có **hai owner** đồng thời thay `targetTexture`.

### Những kiểu native resource khác

| Resource | Dấu hiệu bị giữ | Cleanup đúng owner |
| --- | --- | --- |
| Runtime `Texture2D` | Mỗi lượt chụp thumbnail lại tạo texture mới | Bỏ UI reference, `Destroy(texture)` khi không còn dùng |
| `Renderer.material` | Mỗi lần truy cập tạo material instance và giữ lại | Ưu tiên `sharedMaterial` cho shared asset hoặc `MaterialPropertyBlock` để đổi thuộc tính; Destroy clone do code sở hữu |
| `ComputeBuffer`/`GraphicsBuffer` | Buffer được tạo lại khi đổi scene/size | `Release()`/`Dispose()` đúng API và owner |
| Runtime `Mesh` | Voxel/procedural mesh mới mỗi lần vào level | Destroy mesh do code tạo khi hết dùng |
| `AudioClip` runtime | Cắt/ghép PCM tạo nhiều clip lâu dài | Hủy object/giải phóng data theo loại clip và ownership |
| `RenderTexture.GetTemporary` | Không gọi `ReleaseTemporary` | Release trong cùng scope/pass, không giữ như RT thường trú |

**Mỗi tài nguyên có hợp đồng riêng**: Addressables asset, RenderGraph transient texture, RTHandle và `new RenderTexture` không được dọn bằng một hàm chung. Cần dùng API quản lý đúng với nơi tạo ra tài nguyên đó.

## 11. Nguyên nhân phổ biến 4: pool, singleton và DontDestroyOnLoad

Một `ObjectPool` giữ GameObjects không hoạt động để tái sử dụng là **giữ có chủ đích**. Tuy nhiên, nếu pool tăng vô hạn theo mỗi vòng hoặc mỗi scene tạo một pool mới, nó có thể trở thành vấn đề memory nghiêm trọng.

### Câu hỏi bắt buộc với pool

1. Pool thuộc **global session** hay một level cụ thể?
2. Có **maximum capacity**, trim policy và thời điểm clear không?
3. Khi Enemy được trả pool, nó có unsubscribe các events, dừng coroutine/AudioSource và bỏ reference tới level cũ không?
4. Khi quay lại menu, những enemy của Level01 còn cần được giữ không?
5. Nếu prefab chứa RenderTexture/Material runtime, nó bị release khi **Destroy**, hay vẫn giữ vì pooled inactive?
6. Có bao nhiêu pool instances sau 20 vòng – một pool shared hay 20 pool được tạo bởi `Awake` của từng level?

### Singleton và Bootstrap

`DontDestroyOnLoad` giúp service tồn tại qua scene, nhưng nếu mỗi scene có prefab `GameServices` mới và không phát hiện duplicate, có thể tạo thêm:

~~~text
GameServices (persistent từ Main Menu)
GameServices(Clone) (tạo từ Level01)
GameServices(Clone) (tạo từ Level02)
...
~~~

Một bootstrap service phải có **one-instance ownership** và quy tắc xử lý duplicate ngay khi khởi tạo. Nếu Destroy duplicate, cần đảm bảo nó **không kịp subscribe events, load Addressables hoặc tạo RT trước khi bị hủy**. Ưu tiên tạo service từ một Bootstrap scene, các level còn lại chỉ tham chiếu/service-locate theo cơ chế dự án, thay vì đặt service prefab vào mọi scene.

**Bẫy:** trong Memory Profiler thấy Enemy inactive còn sống không đủ để kết luận leak. Xem pool capacity và chính sách: nếu 200 enemy là giới hạn được duyệt và số đó ổn định qua 20 vòng, đây có thể là trade-off RAM để tránh Instantiate spikes.

## 12. Scene unload không tự giải phóng mọi asset

`SceneManager.UnloadSceneAsync` làm việc với scene và objects thuộc scene đó. Tuy nhiên, nhiều asset có thể được giữ bởi:

- Scene khác hoặc một `DontDestroyOnLoad` object.
- Material, Sprite, static collections, global references.
- Pool, UI cache, async operation, Addressables handles.
- Unity internal asset cache hoặc allocator giữ vùng memory để tái sử dụng.

### Chuỗi kết thúc level đáng tin cậy

~~~mermaid
flowchart TD
    A[GameFlow yêu cầu thoát Level01] --> B[Khóa gameplay / stop spawning]
    B --> C[Ngừng music, VFX, async work theo owner]
    C --> D[Unsubscribe events / trả hoặc clear pool]
    D --> E[Detach & release owned native resources]
    E --> F[UnloadSceneAsync Level01]
    F --> G[Release Addressables leases khi hết consumer]
    G --> H[Đợi completion & đo tại Main Menu]
~~~

**Thứ tự trong sơ đồ là khung kiến trúc**, không phải thứ tự bắt buộc cho mọi API. Đặc biệt, khi một Addressables-loaded instance còn active, phải stop/destroy/release instance trước khi asset dependencies được release; nếu scene unload xử lý instance, cần xác nhận lifecycle cụ thể.

### Resources.UnloadUnusedAssets() có tác dụng gì?

`Resources.UnloadUnusedAssets()` yêu cầu Unity dọn những asset được xem là không còn được dùng theo cơ chế reference scanning. Nó có thể **tốn thời gian và gây khựng**, không phải công cụ nên gọi sau mỗi lần mở popup hay mỗi frame.

Trong QA, có thể làm **một lượt đo kiểm soát sau khi tất cả owner đã release**, rồi so before/after để phân biệt tài nguyên còn được reference với cache có thể dọn. Nhưng:

- Không coi `UnloadUnusedAssets` là bản sửa cho static references hoặc Addressables handles sai.
- Không thêm nó vào gameplay loop chỉ để biểu đồ memory thấp hơn.
- Không so một snapshot có gọi UnloadUnusedAssets với một snapshot không gọi rồi kết luận code B không leak.
- GC heap reserved và graphics driver cache có thể vẫn cao sau khi các objects được dọn.

## 13. Async và coroutine: sự kiện hoàn tất sau khi scene đã biến mất

Một scene bắt đầu tải texture/bundle hoặc gọi API mạng, rồi người chơi quay về menu trước khi operation hoàn tất. Nếu callback giữ reference tới `this`/view hoặc tiếp tục tạo object trong scene cũ, có thể xuất hiện **stale UI update, memory retention và object orphan**.

### Checklist với mỗi operation

| Câu hỏi | Cần có |
| --- | --- |
| Ai tạo operation? | Một owner/session ID xác định |
| Khi scene bị hủy, operation làm gì? | Cancel nếu có thể hoặc đánh dấu kết quả stale |
| Nếu không thể cancel thật? | Completion vẫn được handle và release tài nguyên |
| Ai sở hữu result/Addressables handle? | Một lease/handle được release đúng một lần |
| Callback có dùng GameObject đã Destroy? | Kiểm tra lifetime/generation; không chỉ kiểm tra null CLR |
| Có thể vào Level02 trước khi load Level01 xong? | Không cho callback cũ gắn asset vào scene mới |
| Operation chạy trên thread nào? | Unity object access phải tuân theo main-thread rules |

### Mẫu generation token cho completion

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public sealed class SceneQueryPresenter : MonoBehaviour
{
    private CancellationTokenSource lifetime;
    private int generation;

    private void OnEnable()
    {
        generation++;
        lifetime = new CancellationTokenSource();
    }

    public void BeginQuery()
    {
        if (lifetime == null)
            return;

        int requestGeneration = generation;
        _ = QueryAndPresentAsync(
            requestGeneration, lifetime.Token);
    }

    private async Task QueryAndPresentAsync(
        int requestedGeneration, CancellationToken token)
    {
        try
        {
            // Minh họa service bất đồng bộ.
            string result = await SimulateQueryAsync(token);

            if (token.IsCancellationRequested ||
                requestedGeneration != generation ||
                !isActiveAndEnabled)
                return;

            Debug.Log("Kết quả của scene hiện tại: " + result);
        }
        catch (OperationCanceledException)
        {
            // Đóng scene/panel là tình huống hợp lệ.
        }
        catch (Exception ex)
        {
            Debug.LogWarning(
                "Không thể hoàn tất truy vấn: " +
                ex.GetType().Name);
        }
    }

    private static async Task<string> SimulateQueryAsync(
        CancellationToken token)
    {
        await Task.Delay(100, token);
        return "Done";
    }

    private void OnDisable()
    {
        generation++;
        lifetime?.Cancel();
        lifetime?.Dispose();
        lifetime = null;
    }
}
~~~

**Quan trọng:** đây là ví dụ về **lifetime check**, không phải loader Addressables. `Task.Delay` không gọi Unity API từ worker, nhưng continuation context và threading phụ thuộc runtime/Unity version. Nếu dùng Unity objects sau `await`, phải xác minh đang trên main thread. Nếu kết quả chứa native asset/Addressables handle, **không chỉ return khi stale**: phải release resource được tạo/lấy về theo owner.

**Cần tránh:** `async void` không có try/catch; callback `OnCompleted` bị quên; coroutine chỉ bị stop khi disable nhưng handle bên ngoài vẫn pending; static event giữ Task continuation trỏ về scene cũ.

## 14. C# harness: lặp load/unload scene và ghi số liệu

Một bài test tốt cần **đủ vòng** để phát hiện xu hướng. Script dưới đây chạy trong **Bootstrap scene**, load một scene kiểm thử theo chế độ **Additive**, giữ một khoảng hoạt động rồi unload. Nó chỉ báo các số đo Unity Profiler cơ bản để hỗ trợ lấy snapshot, **không tự tuyên bố đã tìm ra leak**.

### SceneCycleMemoryHarness.cs

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.SceneManagement;

public sealed class SceneCycleMemoryHarness : MonoBehaviour
{
    [SerializeField] private string levelSceneName = "Level01";
    [SerializeField, Min(1)] private int numberOfCycles = 20;
    [SerializeField, Min(0.1f)] private float activeSeconds = 2f;
    [SerializeField, Min(0.1f)] private float settleSeconds = 1f;

    private bool running;

    public void BeginCycles()
    {
        if (running)
            return;

        StartCoroutine(RunCycles());
    }

    private IEnumerator RunCycles()
    {
        running = true;

        for (int cycle = 1; cycle <= numberOfCycles; cycle++)
        {
            AsyncOperation load = SceneManager.LoadSceneAsync(
                levelSceneName, LoadSceneMode.Additive);

            if (load == null)
            {
                Debug.LogError(
                    "Không tìm thấy scene trong build: " + levelSceneName);
                break;
            }

            yield return load;

            Scene level = SceneManager.GetSceneByName(levelSceneName);
            if (!level.IsValid() || !level.isLoaded)
            {
                Debug.LogError(
                    "Scene không ở trạng thái loaded.");
                break;
            }

            // Cho hệ Level01 chạy workload đã chuẩn hóa.
            yield return new WaitForSecondsRealtime(activeSeconds);

            AsyncOperation unload =
                SceneManager.UnloadSceneAsync(level);

            if (unload == null)
            {
                Debug.LogError("Không thể unload scene.");
                break;
            }

            yield return unload;
            yield return new WaitForSecondsRealtime(settleSeconds);

            long allocated =
                Profiler.GetTotalAllocatedMemoryLong();
            long reserved =
                Profiler.GetTotalReservedMemoryLong();
            long managedUsed =
                Profiler.GetMonoUsedSizeLong();

            Debug.Log(
                $"Cycle {cycle}: Allocated={ToMiB(allocated):F1} MiB, " +
                $"Reserved={ToMiB(reserved):F1} MiB, " +
                $"ManagedUsed={ToMiB(managedUsed):F1} MiB");
        }

        running = false;
    }

    private static double ToMiB(long bytes)
    {
        return bytes / (1024.0 * 1024.0);
    }
}
~~~

### Thiết lập và giới hạn của harness

1. Thêm **Bootstrap** và **Level01** vào **Build Settings/Build Profiles** tương ứng Unity version; chạy harness từ Bootstrap. Không gắn một harness giống nhau vào Level01.
2. Dùng một nút debug gọi `BeginCycles()`. Scene `Level01` phải có script/spawner **tự thực hiện cùng workload cho mỗi lần load**.
3. Additive mode giữ Bootstrap sống, nên có thể lặp lại mà không restart app; test thêm đường load `Single` riêng vì lifecycle khác.
4. `Time.timeScale` có thể bằng 0 trong menu; `WaitForSecondsRealtime` tránh để harness bị treo chỉ vì gameplay pause.
5. Script không tự gọi `Resources.UnloadUnusedAssets` hoặc `GC.Collect` ở mỗi vòng. Như vậy ta quan sát **lifecycle tự nhiên** và không đưa những operation nặng thành một phần workload.
6. Các giá trị `Allocated/Reserved/ManagedUsed` tùy theo Unity version, profiler enablement và platform; **chúng không phải toàn bộ GPU/OS memory**.
7. Log chỉ là **mốc coarse**. Muốn tìm object leak, chụp Memory Profiler snapshots S0/S1/S2/S3 và xem references.
8. Nếu scene có async Addressables/network work, cần một **level completion signal** và chờ cleanup trước khi đo; `settleSeconds` chỉ là khoảng chờ minh họa.

**Không dùng harness này trong release:** nó là công cụ QA có thể liên tục đổi scene, chạy profiler APIs và tạo log. Đặt trong scene/assembly test hoặc chỉ bật ở development builds.

## 15. Nhiều vòng chơi trong cùng process và nhiều lần khởi chạy khác nhau

Hai bài test khác nhau cho hai loại lỗi:

### Test A – Nhiều lượt trong một process

- Chạy Bootstrap → Level01 → Menu **20–50 lượt**.
- Tái hiện cùng số objects/asset loads ở mỗi lượt.
- Đo sau **mỗi lần unload**; chụp snapshots ở những mốc định trước.
- Phát hiện owners tồn tại sai, listener tích lũy, unbalanced Addressables loads/releases, RenderTexture không Destroy, pools không trim.

### Test B – Nhiều lần khởi động/thoát game

- Khởi động app, chơi 1–3 vòng, thoát theo đường thông thường và chạy lại.
- Lặp trên platform thực để phát hiện **startup duplication, cache/persistence behavior, app pause/resume**.
- Memory leak trong một process **không tích lũy qua process hoàn toàn mới** theo cách giống static references; nhưng dữ liệu cache/download, file trên storage hoặc OS process lifecycle có thể gây hành vi khác.
- Trên mobile cần thử **suspend/resume** và force stop; OS có thể giữ app process khi chuyển nền, nên “mở lại” chưa chắc là restart sạch.

### Editor vs Player

Editor có thể giữ assets, Inspector previews, domain/static state và profiling overhead khác Player. Nếu vấn đề chỉ xảy ra khi Enter Play Mode nhiều lần, kiểm tra **Domain Reload** và công cụ Editor. Nếu lỗi xảy ra trong **Development Player sau 30 scene cycles**, đó là bằng chứng gần sản phẩm hơn.

**Ghi rõ test variant**: Enter Play Mode 20 lần, load scene 20 lần trong một Player process và khởi động app 20 lần là ba phép thử **không thay thế nhau**.

## 16. Đánh dấu owner và viết phép thử kiểm soát số lượng

Trong một game lớn, số liệu memory bytes đôi khi không nói rõ owner nào gây tăng. Hãy bổ sung **instrumentation nhẹ** trong các component quan trọng.

Ví dụ một component chỉ theo dõi số instance còn active trong cả process:

~~~csharp
using UnityEngine;

public sealed class TrackedLevelPresenter : MonoBehaviour
{
    public static int AliveCount { get; private set; }

    private void Awake()
    {
        AliveCount++;
    }

    private void OnDestroy()
    {
        AliveCount--;
    }
}
~~~

### Diễn giải đúng

- Sau khi Level01 unload hoàn toàn, `AliveCount` của những presenters **thuộc Level01** nên trở về 0.
- Nếu còn 1, có thể owner đã được `DontDestroyOnLoad` hoặc Instantiate ngoài scene; không tự kết luận leak chỉ từ counter.
- Khi **Domain Reload tắt**, static count có thể giữ giá trị từ Play Mode trước; cần reset theo test setup hoặc dùng `SubsystemRegistration` thích hợp.
- Counter không phát hiện texture still referenced bởi Material, và không bảo đảm GC thu managed wrappers; phải kết hợp **Memory Profiler reference graph**.
- Không tạo thêm static collection giữ mọi instances chỉ để theo dõi: chính instrumentation đó có thể gây leak.

### Tầng kiểm thử tự động

Có thể thêm **Unity Test Framework PlayMode tests** để:

1. Load scene additive bằng `SceneManager.LoadSceneAsync`.
2. Chạy một hành động tạo N enemy, mở inventory và minimap.
3. Unload scene, chờ completion.
4. Assert `TrackedLevelPresenter.AliveCount == 0` và số owner tài nguyên do game kiểm soát trở về baseline.
5. Lặp ít nhất vài vòng và kiểm tra không tăng số callbacks.

**Đây là test lifecycle**, không thay thế Memory Profiler: script counter có thể về 0 nhưng Addressables handles hoặc GPU buffers vẫn bị giữ bởi owner khác. Một kiểm thử tốt kết hợp **invariant của game** với **snapshot hệ thống**.

## 17. Checklist điều tra theo loại tài nguyên

| Sau nhiều vòng, điều gì tăng? | Nơi nên tìm trước | Bản sửa thường gặp |
| --- | --- | --- |
| `MonoBehaviour` wrappers | Static events, singleton lists, async closures | Unsubscribe, bỏ refs, hủy operations |
| C# List/Dictionary/byte[] | Cache không có giới hạn, static fields | Capacity/eviction policy, clear khi session hết |
| AudioClip/native audio | AudioSource còn reference, clip data preload, handle | Stop/clip=null, release theo owner |
| Texture/Sprite | RawImage, Material, Addressables handle | Detach, Release handle, Destroy runtime texture |
| RenderTexture | Camera.targetTexture, post-process output, minimap | Release + Destroy target do code tạo |
| Materials | Renderer.material clones, UI materials runtime | Sở hữu clone và Destroy khi xong |
| GameObjects inactive | ObjectPool, DontDestroyOnLoad | Bound capacity, clear session pool |
| Scene objects | Additive scene còn loaded, coroutine tạo lại prefab | Unload hoàn tất, cancel stale spawns |
| Async tasks/requests | Callback giữ scene references, pending handles | Generation/cancel + cleanup completion |
| Native reserved memory | Engine allocators/driver caches | Đọc Used/Count và ổn định, không kết luận vội |
| GPU memory tăng sau loading | RT/texture formats, unbalanced resources | GPU capture + references/ownership |
| GC spikes nhưng memory ổn định | String/list allocations khi chơi | Giảm allocations hot path, không gọi là leak |

### Quy trình chẩn đoán ngắn

1. **Tái lập:** cùng kịch bản, cùng số scene cycles.
2. **So mốc đúng:** sau mỗi lần unload và cleanup tương đương.
3. **Phân loại:** managed, native, graphics, assets hay reserved.
4. **Tìm owner:** reference path, Handle counts, camera/material/UI fields.
5. **Sửa một nguyên nhân:** unsubscribe, release, destroy, trim hoặc lifecycle policy.
6. **Chạy lại đủ vòng:** theo dõi count, slope và peak.
7. **Kiểm tra hồi quy:** gameplay, hình ảnh, audio và load transitions còn đúng.

## 18. Thực hành: 20 lượt Level01 với lỗi leak có chủ đích

**Bối cảnh:** một game 3D Unity có Bootstrap/Main Menu, Level01, 100 enemy prefabs, inventory với 40 item icons, minimap 512² và một banner điểm được cập nhật bằng event. Level01 được load/unload nhiều lần, mỗi lượt chơi có cùng số lượng enemy và cùng đường camera.

### Dữ kiện

| Mục | Giá trị |
| --- | --- |
| Bootstrap | Một GameServices persistent |
| Scene thử | Level01 (Additive) |
| Số vòng | 2 warm-up + **20 vòng đo** |
| Enemy | 100 prefab/lượt |
| Inventory | Mở/đóng 5 lần/lượt |
| Minimap | Một RenderTexture 512×512/lượt |
| Score banner | Một listener nhận ScoreChanged |
| Sprite icon | Có thể thử Addressables cho UI |
| Snapshot | S0 sau warm-up, S1 sau vòng 5, S2 sau vòng 10, S3 sau vòng 20 |
| Platform | Desktop Player và mobile Player nếu có |
| Mục tiêu | Không còn owner sai sau unload; memory ổn định hoặc có giải thích được |

### Phần A – Tạo baseline

1. Dựng Bootstrap và Level01, đặt `SceneCycleMemoryHarness` trên Bootstrap.
2. Chuẩn hóa hoạt động mỗi lượt: spawn 100 enemy, mở inventory 5 lần, cập nhật banner 10 lần, bật minimap.
3. Chạy 2 vòng warm-up, chụp S0. Ghi Unity version, render pipeline, graphics API, build target và loại thiết bị.
4. Chạy thêm 5, 10 và 20 vòng; chụp S1/S2/S3 tại cùng Main Menu sau unload.
5. Ghi Allocated, Reserved, ManagedUsed cùng số `TrackedLevelPresenter`, RenderTexture và Addressables owners nếu có.

### Phần B – Tạo và tìm một leak

6. Gắn `LeakyScoreHud` của mục 7 vào Level01. Lặp 10–20 lượt và kiểm tra reference path của delegate ở static `RoundEvents.ScoreChanged`.
7. Thay bằng `ScoreHud` có unsubscribe, chạy lại từ process sạch hoặc reset test state có kiểm soát.
8. Quan sát số callbacks mỗi lần `PublishScore`: **không được tăng theo số lượt**.
9. Bật minimap; cố ý bỏ cleanup trong một **bản test riêng**, xác minh mỗi lượt sinh thêm native RenderTexture; sau đó khôi phục `RoundMinimapTarget` có Release/Destroy.
10. Với UI sprite Addressables, theo dõi số lần LoadAssetAsync và Release theo owner; không giải phóng asset lúc Image khác còn dùng.
11. Kiểm tra `GameServices` không xuất hiện bản duplicate sau nhiều lần scene transition.

**Chỉ tạo lỗi có chủ đích trong bản QA/scene test**, không đưa `LeakyScoreHud` hoặc code bỏ cleanup vào sản phẩm.

### Phần C – Báo cáo số liệu

| Mốc | Scene đã unload? | Managed count dư | Native/RT count dư | Addressables handles còn giữ | Memory ở menu |
| --- | --- | ---: | ---: | ---: | ---: |
| S0 | Có | … | … | … | … |
| S1 (5 vòng) | Có | … | … | … | … |
| S2 (10 vòng) | Có | … | … | … | … |
| S3 (20 vòng) | Có | … | … | … | … |

Các ô “…” là **dữ liệu phải tự đo**. Không có ngưỡng MB cố định cho mọi thiết bị: mục tiêu là **không giữ đối tượng không còn owner và không tăng vô hạn qua những vòng lặp giống nhau**.

### Điều kiện nghiệm thu

- Đủ 20 lượt với workload tái lập và mốc chụp giống nhau.
- Không còn presenter thuộc Level01 sau unload (trừ owner được thiết kế persistent).
- Số lần gọi handler cho một `ScoreChanged` không tăng theo số lượt.
- RenderTexture minimap được detach khỏi camera/RawImage và Release/Destroy.
- Không còn Addressables operation/handle thuộc panel đã Destroy.
- Pool không vượt capacity hoặc vẫn giữ các asset của level không còn cần theo chính sách.
- Phân biệt được memory allocator high-water với reference leak thực.
- Có ít nhất một **reference path xác định owner gây leak** và bản sửa nhắm đúng owner.
- Build mobile/desktop không gặp crash, memory pressure hoặc scene transition lỗi sau nhiều vòng.
- Báo cáo gồm baseline/after, snapshot comparison và hướng dẫn tái lập để người khác kiểm chứng.

## 19. Câu hỏi ôn tập

1. Vì sao memory tăng sau lần load scene đầu chưa chắc là rò rỉ?
2. Managed memory, native memory và graphics memory khác nhau thế nào?
3. Điều gì khiến một delegate static giữ được wrapper MonoBehaviour đã Destroy?
4. Vì sao phải so Memory Profiler snapshots ở cùng Main Menu sau unload thay vì so với ảnh giữa gameplay?
5. Reserved memory tăng nhưng used objects ổn định có thể nói lên điều gì?
6. ObjectPool giữ 200 GameObjects inactive có phải leak trong mọi trường hợp không?
7. `DontDestroyOnLoad` gây vấn đề gì nếu một Bootstrap service bị tạo lặp ở mỗi scene?
8. `Addressables.Release` khác `Addressables.ReleaseInstance` khi asset được tạo bằng các API khác nhau thế nào?
9. Tại sao chỉ tắt một UI panel không có nghĩa Sprite/Texture Addressable đã được release?
10. RenderTexture tự tạo cần được cleanup theo những bước nào?
11. Vì sao GC không giải quyết tài nguyên GPU do `new RenderTexture` tạo mà owner chưa Destroy?
12. `Resources.UnloadUnusedAssets` có nên được gọi sau mỗi scene unload hay không? Vì sao?
13. Khi async load hoàn tất sau khi scene đã Destroy, cần xử lý result và handle ra sao?
14. Tại sao một harness log memory bytes không tự thay thế Memory Profiler reference graph?
15. Editor Domain Reload disabled có thể làm test nhiều lần Play Mode khác Player như thế nào?
16. Khi nào bạn nghi ngờ memory peak do loading, khi nào nghi ngờ leak sau unload?
17. Tại sao kiểm thử “20 lần restart app” khác “20 lượt scene trong cùng process”?
18. Những thông tin nào cần có trong báo cáo leak để người khác lặp lại phép đo?

**Kết luận:** Kiểm tra rò rỉ trong Unity cần **nhiều vòng chơi và chuyển scene có kiểm soát**, không chỉ một ảnh memory lúc FPS giảm. Sau khi warm-up, hãy so snapshots ở cùng mốc lifecycle, đọc managed/native/graphics memory và **tìm đường tham chiếu đến owner giữ tài nguyên**. Static events, Addressables handles, runtime RenderTextures, pools, singleton duplicates và async completions đều có vòng đời riêng. Sửa ownership, release đúng API, đo lại qua đủ số vòng và xác nhận trên **Player build của thiết bị đích** trước khi coi vấn đề đã được giải quyết.

