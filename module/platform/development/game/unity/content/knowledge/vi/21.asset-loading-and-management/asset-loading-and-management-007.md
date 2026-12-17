# Xử lý lỗi tải, mất kết nối và tài nguyên không tương thích

Trong game Unity, một nhân vật có thể được tạo từ prefab có sẵn trong Player, tải qua Addressables, hoặc tải gián tiếp từ AssetBundle trên máy chủ. Khi kết nối yếu, dữ liệu bị hỏng, address không tồn tại hoặc bundle không phù hợp với nền tảng, màn hình chờ có thể quay mãi, nhân vật không xuất hiện, thậm chí scene bị kẹt vì code mặc định **“tải hoàn tất = tải thành công”**.

Bài thuộc chương **Tải và quản lý tài nguyên** của module **GAME_UNITY**. Mục tiêu là thiết kế quy trình tải có **trạng thái, giới hạn chờ, phân loại lỗi, retry có kiểm soát, fallback và giải phóng tài nguyên**, phù hợp với trò chơi có scene, prefab, C#/`MonoBehaviour`, hình ảnh, âm thanh và hiệu năng trên thiết bị đích. Các ví dụ tập trung vào **Unity Addressables** và `UnityWebRequest`; không cần xây một trình tải mạng mới từ đầu.

**Sau bài học, bạn có thể:**

- Phân biệt lỗi **mạng tạm thời**, **không tìm thấy nội dung**, **catalog/phiên bản**, **không tương thích nền tảng** và **thiếu bộ nhớ**.
- Biết khi nào nên thử lại, khi nào phải dừng, và khi nào được phép dùng tài nguyên dự phòng.
- Đọc `AsyncOperationHandle.Status` và `OperationException`, hiểu vòng đời `Addressables.Release`.
- Tổ chức một loader prefab có retry giới hạn, fallback local, hủy khi scene đổi và trạng thái để UI hiển thị.
- Chẩn đoán các trường hợp tải qua `UnityWebRequest`, cache và remote content.
- Kiểm thử mất mạng, đổi scene giữa lúc tải, cache cũ và build trên nền tảng đích.

## 1. Mô hình tải: source, catalog, dependency và instance

Một chuỗi tải Addressables có thể gồm nhiều bước, không nhất thiết tất cả đều cần Internet:

```mermaid
flowchart TD
    A["Yêu cầu key / AssetReference"] --> B["Tìm location qua catalog"]
    B --> C{"Dữ liệu dependency đã có?"}
    C -->|Có / được đóng trong Player| D["Đọc và giải mã nội dung"]
    C -->|Chưa có, cần remote| E["Download bundle và dependency"]
    E --> D
    D --> F{"Operation thành công?"}
    F -->|Có| G["Load prefab / tạo instance"]
    F -->|Không| H["Phân loại lỗi"]
    H --> I{"Retry có ích?"}
    I -->|Có| E
    I -->|Không| J["Fallback / lỗi có thể khôi phục"]
```

**Key** (address, label hoặc `AssetReference`), **location**, **AssetBundle**, **dependency** và **GameObject instance** là những khái niệm khác nhau:

| Khái niệm | Ví dụ | Cần bảo vệ điều gì? |
| --- | --- | --- |
| **Address/key** | `Enemies/Scout` | Phải tồn tại trong catalog phù hợp bản phát hành. |
| **Catalog** | Bảng ánh xạ key đến location/dependency | Phiên bản và đường dẫn remote phải nhất quán. |
| **AssetBundle** | Gói dữ liệu prefab, mesh, texture | Đúng nền tảng/build target và không hỏng khi tải. |
| **Dependency** | Material, shader, animation của prefab | Không giải phóng khi prefab instance còn cần chúng. |
| **Loaded asset** | Prefab `GameObject` sau `LoadAssetAsync` | Giữ handle hợp lệ trong thời gian cần dữ liệu. |
| **Runtime instance** | Bản `Instantiate` trong scene | Cần quản lý Destroy và tài nguyên nguồn riêng. |

Một prefab có thể **load thành công** nhưng vẫn hiển thị sai nếu material/shader không tương thích; hoặc asset có trong cache nhưng catalog hiện tại không còn biết location của nó. Vì thế phải kiểm tra cả **mã lỗi tải**, **kết quả sử dụng**, và **cấu hình đóng gói**.

## 2. Phân loại lỗi trước khi quyết định retry

| Nhóm lỗi | Dấu hiệu | Retry ngay có hợp lý? | Phản ứng đề xuất |
| --- | --- | --- | --- |
| **Mạng tạm thời** | Rớt Wi-Fi, timeout, kết nối bị reset. | Có, với giới hạn và giãn cách. | Hiện trạng thái kết nối, thử lại hoặc cho người chơi thao tác lại. |
| **Máy chủ tạm bận** | HTTP 503/502/504, giới hạn yêu cầu 429. | Có điều kiện. | Dùng backoff; tôn trọng `Retry-After` khi hệ thống có hỗ trợ. |
| **Key/asset không tồn tại** | Address sai, prefab chưa được đánh dấu Addressable, HTTP 404. | Thường không. | Báo lỗi cấu hình/phát hành; dùng fallback hợp lệ nếu có. |
| **Quyền truy cập** | HTTP 401/403, token hết hạn. | Không nên lặp mù. | Làm mới xác thực hoặc yêu cầu đăng nhập, tránh log token. |
| **Catalog/dependency không khớp** | Catalog trỏ bundle không còn, build content sai phiên bản. | Không chỉ bằng retry. | Kiểm tra pipeline publish, catalog và bundle đang phục vụ. |
| **Dữ liệu hỏng / sai checksum** | CRC/hash không khớp, giải nén hoặc giải mã thất bại. | Sau khi xử lý nguồn/cache lỗi. | Lấy lại dữ liệu từ nguồn tin cậy; không sử dụng dữ liệu đã hỏng. |
| **Bundle không tương thích** | Bundle của target/platform khác, shader hoặc type không hỗ trợ. | Không. | Dùng nội dung build đúng target và phiên bản Unity phù hợp. |
| **Hết bộ nhớ / quá tải thiết bị** | Load thất bại, ứng dụng bị hệ điều hành đóng, spike memory. | Retry liên tiếp có thể tệ hơn. | Giảm nội dung tải, release đúng handle, dùng chất lượng phù hợp. |

**Quy tắc:** không dùng cùng một thuật toán “retry 10 lần” cho mọi lỗi. Ví dụ HTTP 404 do tên bundle sai **không tự biến thành thành công** nhờ đợi thêm, còn lỗi mạng ngắn hạn có thể tự hết. Trong Addressables, `OperationException` phụ thuộc provider và các exception lồng nhau; **đừng dựa duy nhất vào chuỗi thông báo để phân loại tuyệt đối**. Hệ production nên có loại lỗi/metadata đến từ HTTP, remote manifest hoặc tầng provider do dự án kiểm soát.

## 3. Trạng thái tải là một phần của UX

UI cần biết **điều gì đang diễn ra** thay vì chỉ có một vòng xoay vô hạn. Một state machine đơn giản:

```text
Idle
  └─ Begin ─> Loading
                 ├─ thành công ─> Ready
                 ├─ lỗi tạm thời ─> Retrying ─> Loading
                 ├─ hết lượt ─> OfflineFallback (nếu được phép)
                 ├─ hết lượt ─> Failed (nếu không thể tiếp tục)
                 └─ người chơi rời scene ─> Cancelled
```

| State | Thông tin UI nên đưa ra | Quyền thao tác |
| --- | --- | --- |
| `Loading` | “Đang tải nội dung…” và tiến trình *nếu có dữ liệu tin cậy*. | Có thể có Cancel. |
| `Retrying` | “Không thể kết nối. Đang thử lại (2/3)…”. | Cancel/Retry manually khi phù hợp. |
| `Ready` | Đã có asset và có thể tiếp tục gameplay. | Cho phép Play/Continue. |
| `OfflineFallback` | Đang dùng nội dung có sẵn, nêu tính năng bị hạn chế. | Tiếp tục nếu fallback có chức năng tương đương cần thiết. |
| `Failed` | Nêu hành động: Retry, kiểm tra kết nối, cập nhật ứng dụng. | Không mở gameplay cần nội dung bắt buộc. |
| `Cancelled` | Ngừng điều phối của scene cũ. | Không hiển thị popup lỗi của tác vụ đã lỗi thời. |

**Không làm giả thanh tiến trình 100%** khi chưa tải hoàn tất. Với Addressables, `PercentComplete` mô tả tiến độ operation theo mô hình engine, không nhất thiết phản ánh chính xác byte đã download; khi cần tiến trình tải mạng hãy xem `GetDownloadStatus()` và xác định tổng byte có biết hay không. UI có thể dùng dạng “đang xử lý” nếu chưa có số đo đáng tin.

## 4. Handle và vòng đời: loaded asset không phải GameObject instance

Đối với Addressables:

- `Addressables.LoadAssetAsync<GameObject>(key)` trả một `AsyncOperationHandle<GameObject>`. Sau khi operation thành công, `Result` là prefab nguồn, **chưa phải instance trong scene**.
- `Addressables.InstantiateAsync(key)` tạo instance theo cơ chế Addressables; khi xong cần dọn bằng `Addressables.ReleaseInstance` theo đúng API và chế độ tracking được dùng.
- Nếu dùng `LoadAssetAsync` rồi `UnityEngine.Object.Instantiate(handle.Result)`, bạn **tự sở hữu instance**, cần `Destroy(instance)` khi xong và giữ **load handle** cho đến khi instance không còn cần asset/dependency.
- `Addressables.Release(handle)` giảm reference count của operation và các dependency tương ứng; **không phải lệnh Destroy cho GameObject đã Instantiate bằng Unity**.
- Release một handle **không đảm bảo hủy ngay HTTP request đang chạy**. Cần ngăn các callback/tác vụ cũ tác động tới scene hoặc UI sau khi người chơi đã rời đi.

| Sai lầm | Hệ quả |
| --- | --- |
| Gọi `Release` ngay sau `Instantiate(prefab)` trong khi instance còn dùng material/mesh | Dependency có thể bị giải phóng ở thời điểm không mong muốn. |
| Chỉ `Destroy(instance)` mà không release load handle | Reference count Addressables còn giữ asset/bundle. |
| Release cùng handle hai lần | Sai quyền sở hữu, reference count không còn hợp lệ. |
| Dừng coroutine rồi mặc định download thật đã bị hủy | Tác vụ nền của provider có thể vẫn tiếp tục; không có chính sách xử lý kết quả đến muộn. |
| Đổi scene nhưng để loader cũ gọi Instantiate | Sinh GameObject “ma” hoặc gắn dữ liệu vào scene khác. |

Thiết kế phải xác định **một chủ sở hữu** của operation handle và thời gian sống của nó. Nếu nhiều system cùng sử dụng asset, cần reference/handle riêng hoặc một manager chia sẻ có quy tắc giữ/release rõ, không để mỗi bên tự đoán bên khác đã xong.

## 5. Ví dụ C#: load prefab có retry giới hạn và fallback

Ví dụ này sử dụng **Addressables package** (cần cài và cấu hình trong dự án), một address prefab `Enemies/Scout` và một prefab dự phòng **tham chiếu trực tiếp trong Inspector**. Fallback được đóng cùng Player, không phụ thuộc vào chính remote catalog đang gặp lỗi.

Tạo file **`ResilientPrefabLoader.cs`**:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class ResilientPrefabLoader : MonoBehaviour
{
    public enum LoadState
    {
        Idle, Loading, Retrying, Ready,
        OfflineFallback, Failed, Cancelled
    }

    [Header("Asset and fallback")]
    [SerializeField] private string address = "Enemies/Scout";
    [SerializeField] private GameObject localFallbackPrefab;
    [SerializeField] private Transform spawnPoint;

    [Header("Retry policy (demo)")]
    [SerializeField, Range(1, 5)] private int maxAttempts = 3;
    [SerializeField, Min(0.1f)] private float baseDelay = 0.5f;

    private Coroutine routine;
    private AsyncOperationHandle<GameObject> assetHandle;
    private bool ownsHandle;
    private bool cancelled;
    private GameObject spawned;

    public LoadState State { get; private set; } = LoadState.Idle;

    [ContextMenu("Begin Load")]
    public void BeginLoad()
    {
        if (!isActiveAndEnabled || routine != null ||
            spawned != null)
            return;

        cancelled = false;
        routine = StartCoroutine(LoadRoutine());
    }

    private IEnumerator LoadRoutine()
    {
        for (int attempt = 1; attempt <= maxAttempts; attempt++)
        {
            State = attempt == 1
                ? LoadState.Loading : LoadState.Retrying;

            // Mỗi lần thử sở hữu một handle.
            assetHandle =
                Addressables.LoadAssetAsync<GameObject>(address);
            ownsHandle = true;

            // Đợi completion, KHÔNG mặc định là thành công.
            yield return assetHandle;

            if (cancelled)
                yield break;

            if (assetHandle.Status == AsyncOperationStatus.Succeeded &&
                assetHandle.Result != null)
            {
                Transform point = spawnPoint != null
                    ? spawnPoint : transform;

                spawned = Instantiate(
                    assetHandle.Result, point.position, point.rotation);

                // Giữ assetHandle khi instance còn tồn tại!
                State = LoadState.Ready;
                routine = null;
                yield break;
            }

            string errorType = assetHandle.OperationException != null
                ? assetHandle.OperationException.GetType().Name
                : "NoExceptionDetails";

            Debug.LogWarning(
                $"[ASSET_LOAD_FAILED] attempt={attempt}/{maxAttempts} " +
                $"errorType={errorType}", this);

            ReleaseHandle();

            if (attempt < maxAttempts)
            {
                // Backoff trong thời gian thực; vẫn tiến khi timeScale=0.
                float delay = Mathf.Min(
                    8f, baseDelay * Mathf.Pow(2f, attempt - 1));
                yield return new WaitForSecondsRealtime(delay);
            }
        }

        if (!cancelled && localFallbackPrefab != null)
        {
            Transform point = spawnPoint != null
                ? spawnPoint : transform;

            spawned = Instantiate(
                localFallbackPrefab, point.position, point.rotation);
            State = LoadState.OfflineFallback;
            Debug.LogWarning("[ASSET_FALLBACK_ACTIVE]", this);
        }
        else if (!cancelled)
        {
            State = LoadState.Failed;
            Debug.LogError(
                "[ASSET_LOAD_TERMINAL] Không có fallback hợp lệ.", this);
        }

        routine = null;
    }

    private void ReleaseHandle()
    {
        if (!ownsHandle)
            return;

        if (assetHandle.IsValid())
            Addressables.Release(assetHandle);

        ownsHandle = false;
    }

    private void OnDisable()
    {
        cancelled = true;
        State = LoadState.Cancelled;

        if (routine != null)
        {
            StopCoroutine(routine);
            routine = null;
        }

        // Trong demo, loader sở hữu instance và dọn khi bị disable.
        if (spawned != null)
        {
            Destroy(spawned);
            spawned = null;
        }

        ReleaseHandle();
    }
}
```

### Cách cấu hình và chạy

1. Trong **Window → Package Manager**, cài Addressables nếu dự án chưa có. Tạo/cấu hình Addressables settings và build nội dung theo quy trình của phiên bản Unity đang dùng.
2. Tạo prefab `Scout.prefab`, đánh dấu Addressable với address **`Enemies/Scout`**. Có thể đặt prefab này ở group local khi thử luồng thành công; thử remote ở giai đoạn sau.
3. Tạo một prefab nhỏ `ScoutFallback.prefab` **không phụ thuộc remote**, chẳng hạn capsule màu xám và animation đơn giản. Kéo nó vào field `Local Fallback Prefab` của loader để nó được đóng cùng Player.
4. Tạo một GameObject `SpawnService` luôn active trong scene, gắn `ResilientPrefabLoader`, gán `spawnPoint`. Trong Play Mode, mở menu ngữ cảnh component, chọn **Begin Load**.
5. Quan sát `State = Ready` và instance Scout xuất hiện. Khi đã xong, disable `SpawnService` và kiểm tra instance được dọn, handle được release.
6. Để thử sai address, dùng một address không tồn tại và chạy lại trong Play Mode. Hết lượt sẽ có `OfflineFallback` nếu đã gán prefab local.

**Đường cleanup có chủ đích:** ví dụ giữ instance **tới khi component loader bị disable**. Nếu cần instance sống lâu qua nhiều scene, hãy chuyển trách nhiệm sở hữu nó và handle cho một session/asset manager riêng; **không** giữ reference tới GameObject đã bị hủy. Khi gọi lại `BeginLoad` sau khi disable rồi enable, trạng thái có thể bắt đầu phiên mới; luồng cũ không được phép sinh instance mới.

**Giới hạn quan trọng:** mã demo retry **mọi lỗi** tối đa `maxAttempts` để minh họa backoff và handle release. Bản phát hành phải **phân loại lỗi**: sai address, HTTP 404, nội dung không tương thích hoặc không đủ quyền không nên retry tự động nhiều lần. `LoadAssetAsync` không cung cấp một timeout HTTP chung trong đoạn code này; đối với remote catalog/bundle phải cấu hình timeout/retry ở **cấp web request/provider** hoặc chính sách toàn hệ thống phù hợp với phiên bản Addressables.

Để tránh nhiều người chơi đồng thời retry theo cùng một nhịp (đặc biệt khi máy chủ vừa khôi phục), hệ thống production thường thêm **jitter**, giới hạn tổng thời gian chờ và nút retry thủ công; code minh họa không cài các cơ chế đó để giữ phạm vi bài học rõ ràng.

## 6. UnityWebRequest: kiểm tra completion, HTTP và dữ liệu

Một yêu cầu mạng `UnityWebRequest` kết thúc sau `yield return request.SendWebRequest()` **không đồng nghĩa nội dung hợp lệ**. Có thể xảy ra lỗi kết nối, HTTP hoặc lỗi xử lý dữ liệu.

Ví dụ tải **một manifest JSON nhỏ** qua HTTPS để minh họa phân loại ở tầng HTTP; dùng URL được cấu hình trong Inspector, không chứa token trong log:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

public sealed class RemoteManifestProbe : MonoBehaviour
{
    [SerializeField] private string manifestUrl;
    [SerializeField, Range(1, 30)] private int timeoutSeconds = 10;

    [ContextMenu("Check Manifest")]
    private void CheckManifest()
    {
        if (isActiveAndEnabled)
            StartCoroutine(FetchOnce());
    }

    private IEnumerator FetchOnce()
    {
        if (string.IsNullOrWhiteSpace(manifestUrl))
        {
            Debug.LogError("[MANIFEST_URL_MISSING]", this);
            yield break;
        }

        using (UnityWebRequest request =
            UnityWebRequest.Get(manifestUrl))
        {
            request.timeout = timeoutSeconds;
            yield return request.SendWebRequest();

            if (request.result ==
                UnityWebRequest.Result.ConnectionError)
            {
                Debug.LogWarning(
                    "[MANIFEST_NETWORK_ERROR] network/timeout", this);
                yield break;
            }

            if (request.result ==
                UnityWebRequest.Result.ProtocolError)
            {
                Debug.LogWarning(
                    "[MANIFEST_HTTP_ERROR] status="
                    + request.responseCode, this);
                yield break;
            }

            if (request.result !=
                UnityWebRequest.Result.Success)
            {
                Debug.LogWarning(
                    "[MANIFEST_PROCESSING_ERROR] result="
                    + request.result, this);
                yield break;
            }

            string json = request.downloadHandler.text;
            if (string.IsNullOrWhiteSpace(json))
            {
                Debug.LogWarning("[MANIFEST_EMPTY]", this);
                yield break;
            }

            // Bước tiếp theo: parse JSON, kiểm tra schema,
            // phiên bản và checksum/signature theo hợp đồng server.
            Debug.Log(
                "[MANIFEST_RECEIVED] chars=" + json.Length, this);
        }
    }
}
```

Script này **chưa xác thực JSON hoặc chữ ký**: nhận được văn bản là bước đầu, không phải bảo đảm nội dung dùng được. Khi triển khai, cần có schema/phiên bản rõ ràng; không tin giá trị đường dẫn, tên asset hoặc hash do nguồn không đáng tin cậy cung cấp. Với HTTP 429/503 có thể chờ rồi retry; với 401/403 cần xử lý quyền truy cập; với 404 thường phải điều tra nội dung được publish.

**Lưu ý vòng đời:** khi rời scene giữa `FetchOnce`, việc hủy coroutine không tự là lời hứa chắc chắn rằng HTTP request đã bị abort ở tầng network. Nếu cần hủy thật, lưu request đang hoạt động, gọi `Abort()`/giải phóng đúng vòng đời, và tránh callback tác động vào đối tượng đã hủy. Ví dụ đơn giản trên chỉ cho kiểm tra một yêu cầu; không dùng làm hệ quản lý nhiều download đồng thời.

## 7. Tài nguyên không tương thích: lỗi không giải quyết bằng retry

Đối với nội dung tải từ xa, **có đủ bytes không đồng nghĩa Unity có thể dùng được asset**. Cần kiểm tra:

| Nguồn không tương thích | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Build target khác nhau** | AssetBundle build cho Windows được phân phối cho Android. | Build content cho đúng nền tảng và phân phối theo platform key/path. |
| **Phiên bản Unity/pipeline không tương thích** | Bundle và Player dùng phiên bản hoặc định dạng serialization không tương thích. | Thống nhất pipeline build content; xác minh yêu cầu tương thích của phiên bản Unity. |
| **Catalog và bundle không đồng bộ** | Catalog mới trỏ bundle đã bị xóa hoặc CDN còn bản cũ. | Publish atomically theo quy trình, giữ dependency cũ đủ lâu, xác minh content URL. |
| **Shader/render pipeline** | Material URP dùng trong Player không có shader/variant cần thiết. | Đảm bảo shader, render pipeline và variant nằm trong build tương ứng. |
| **Kiểu C#/script không còn tồn tại** | Prefab từ content build cũ tham chiếu MonoBehaviour đã đổi assembly/namespace. | Kiểm soát version và tương thích contract giữa Player và remote content. |
| **Định dạng và giới hạn thiết bị** | Texture compression, audio codec hoặc kích thước asset không phù hợp. | Build/override theo platform, dùng fallback chất lượng thấp. |
| **Nội dung hỏng** | Tải thiếu hoặc giải nén/checksum thất bại. | Không dùng dữ liệu; sửa nguồn/cache và tải lại theo cơ chế kiểm tra tính toàn vẹn. |

**AssetBundle không phải định dạng “ghi một lần, chạy mọi nơi”.** Cần build theo nền tảng đích và thử trên thiết bị thật. Addressables chỉ giúp quản lý key, location, dependency và tải; **không tự biến prefab/shader/plugin thành tương thích mọi nền tảng**.

### Content update và catalog

Trong mô hình remote content, phải kiểm soát bộ ba: **Player version ↔ catalog version ↔ bundle version**. Một catalog cập nhật có thể thay đường dẫn/label/dependency của asset. Không nên xóa ngay toàn bộ bundle cũ trên CDN khi nhiều Player cũ vẫn còn tham chiếu chúng.

Nếu dùng **Addressables content update workflow**, hãy giữ đúng dữ liệu build state/cấu hình cần cho quy trình của package, build lại catalog/bundle theo chính sách phát hành và **kiểm thử một Player cũ tải nội dung mới**. Không coi việc cập nhật catalog là cơ chế thay đổi mã C# đã biên dịch trong Player: remote content phải đáp ứng contract của code đã phát hành.

## 8. Cache, checksum và tình trạng mất mạng

Cache có thể giúp Player sử dụng lại AssetBundle đã tải, nhưng cần phân biệt:

1. **Cache còn dữ liệu hợp lệ, catalog biết location:** asset có thể load mà không phải tải lại bytes, tùy nguồn và cấu hình.
2. **Mất mạng trước khi lấy catalog cần thiết:** chưa chắc có đủ thông tin để tìm các remote asset, dù máy từng tải một số bundle.
3. **Catalog mới trỏ nội dung khác:** cache cũ có thể không đủ; hệ thống cần tải bundle theo phiên bản mới.
4. **Bundle cache hỏng hoặc không hợp lệ:** phải phát hiện lỗi và phục hồi bằng nội dung đúng, thay vì cố instantiate kết quả hỏng.

| Biện pháp | Tác dụng | Giới hạn |
| --- | --- | --- |
| Hash/CRC do bundle/catalog cung cấp | Kiểm tra integrity theo cơ chế build và provider. | Không thay thế xác thực nguồn hoặc chính sách phiên bản. |
| HTTPS và xác thực server phù hợp | Giảm rủi ro nội dung bị thay đổi trên đường truyền. | Không tự sửa lỗi logic đóng gói sai nền tảng. |
| Cache theo version/hash | Tái sử dụng nội dung không đổi. | Không bảo đảm mọi dependency đã có sẵn để chơi offline. |
| Fallback đóng cùng Player | Dùng được khi remote không khả dụng. | Chỉ phù hợp khi gameplay có thể chấp nhận nội dung thay thế. |
| Offline manifest/chế độ offline | Chỉ tải những tài nguyên đã biết sẵn hoặc local. | Cần thiết kế từ đầu và kiểm thử mất mạng thật. |

**Không nên “Clear All Cache” mỗi khi tải thất bại.** Xóa cache toàn bộ có thể buộc người chơi tải lại hàng trăm MB và vẫn không sửa được catalog sai hoặc bundle build sai target. Trước hết cần xác định lỗi thuộc bản download, location hay compatibility; nếu cơ chế provider hỗ trợ, chỉ vô hiệu hóa/phục hồi **đúng entry có vấn đề**.

## 9. Chính sách fallback: chức năng, không chỉ hình ảnh

Fallback tốt không chỉ làm UI hết báo lỗi, mà bảo đảm game còn giữ được một **hợp đồng tối thiểu**.

**Ví dụ hợp lệ:**

- Nếu model hiếm chưa tải được, dùng **mesh placeholder** nhưng vẫn có collider và animation cơ bản, khi đồ họa không quyết định luật chơi.
- Nếu ảnh quảng bá trong menu chưa tải được, dùng ảnh mặc định đi kèm Player.
- Nếu tiếng nền remote không có, tiếp tục gameplay không có tiếng đó hoặc dùng clip local có bản quyền phù hợp.

**Ví dụ không nên fallback âm thầm:**

- Level yêu cầu dữ liệu va chạm/map mới nhưng fallback sang map cũ làm vị trí spawn không hợp lệ.
- Vũ khí thiếu script/behavior mới, dùng một prefab khác có damage khác nhưng vẫn cho chơi trận đấu cạnh tranh.
- Dữ liệu save/schema không tương thích, cố ép tải để giữ tiến trình và làm hỏng dữ liệu người chơi.

Một số tính năng có thể **bắt buộc online**. Khi đó, hãy hiển thị lỗi, giữ trạng thái game an toàn và cung cấp hướng dẫn Retry/Update/Return to Menu; đừng tạo fallback giả khiến người chơi tưởng nội dung đầy đủ.

## 10. Quan sát và chẩn đoán lỗi

Thay vì log một dòng “Download failed”, hãy ghi dữ liệu đủ để tái hiện mà **không lộ bí mật**:

| Trường log | Ví dụ |
| --- | --- |
| Operation | `LoadPrefab` hoặc `DownloadCatalog` |
| Key loại tài nguyên | `Enemies/Scout` (không gồm token/credential) |
| Platform/build | `Android / build 1.4.2` |
| Lần thử | `attempt=2/3` |
| Lý do chuẩn hóa | `NetworkTimeout`, `NotFound`, `VersionMismatch` |
| Provider result | `AsyncOperationHandle.Status`, exception type, HTTP status nếu có |
| Tổng thời gian | `elapsedRealtimeMs` |
| Fallback | `fallbackUsed=true/false` |

Không log toàn bộ URL có query token, khóa API, dữ liệu người dùng, nội dung response nhạy cảm hoặc stack trace vô hạn trong bản release. Với lỗi mạng diễn ra hàng loạt, log nên **rate-limit/gộp theo loại lỗi**, nếu không chi phí I/O và lưu trữ log cũng làm game chậm.

**Phân lớp chẩn đoán:**

- Lỗi trước khi load: key, catalog, network/download.
- Lỗi khi giải mã/import bundle: CRC/hash, version, platform, dependency.
- Lỗi sau khi load: prefab thiếu component, shader hỏng, Instantiate không đúng logic, scene unload.
- Lỗi bộ nhớ: nhiều handle chưa release, nhiều instance/pool, tải asset nặng đồng thời.

Khi điều tra, thử **Editor** và **Player**: Editor Asset Database có thể load trực tiếp source nếu Addressables Play Mode Script khác với build thực tế. Để tái hiện remote dependency, phải dùng chế độ và bundle build tương ứng; chỉ chạy Asset Database Mode không đủ kết luận việc download thật.

## 11. Thiết kế retry và hủy cho sản phẩm

Một chính sách đáng tin cần quyết định:

| Câu hỏi | Hướng xử lý |
| --- | --- |
| Những lỗi nào được phép retry? | Chỉ lỗi tạm thời đã phân loại; không lặp vô hạn với lỗi permanent. |
| Retry tối đa bao nhiêu lần? | Ví dụ 3 lần, tùy loại asset/kích thước và UX. |
| Giãn cách thế nào? | Exponential backoff có giới hạn + jitter; dùng `WaitForSecondsRealtime` khi UI Pause vẫn cần xử lý. |
| Tổng thời gian chờ bao lâu? | Timeout toàn tiến trình, không chỉ timeout từng HTTP request. |
| Người chơi thoát scene trong lúc tải? | Đánh dấu cancellation/generation ID; cleanup instance và release handle của phiên cũ. |
| Một asset đang được nhiều nơi yêu cầu? | Dùng coalescing/deduplication hoặc reference-counted manager, không tạo nhiều download giống nhau không cần thiết. |
| Không thể tải? | Fallback đã kiểm chứng hoặc terminal error có hướng khắc phục. |
| Cache có ích không? | Chỉ tái sử dụng nội dung đúng version/contract, không dùng asset hỏng vì “đã có sẵn”. |

Một **generation token** có ích khi người chơi chuyển nhanh giữa màn A → B → C: callback thuộc yêu cầu A không được gắn prefab vào C. Ví dụ đơn giản:

```csharp
// Minh họa trong một MonoBehaviour/coordinator:
private int generation;

private void BeginRequest()
{
    int myGeneration = ++generation;
    // Truyền myGeneration cho callback/asynchronous operation.
    // Callback chỉ được cập nhật scene khi myGeneration == generation.
}

private void InvalidateOldRequests()
{
    generation++;
}
```

Đây chỉ là **phần nhận diện phiên**, không thay cho release handle, timeout hoặc abort ở provider. Trong ví dụ loader ở mục 5, `OnDisable` dừng coroutine và dọn handle; với manager tồn tại qua nhiều scene hoặc dùng callback trực tiếp, token giúp chống kết quả **đến muộn** hơn nữa.

## 12. Bài thực hành: nội dung remote mất mạng giữa phiên

**Bối cảnh:** scene `AssetLoadingLab` cần spawn prefab `Enemies/Scout`. Có một prefab dự phòng local `ScoutFallback`. UI hiển thị trạng thái Loading/Retrying/Ready/OfflineFallback/Failed. Kịch bản có thể thực hiện bằng Addressables local trước, rồi mở rộng sang remote build đã cấu hình.

### Chuẩn bị

1. Cài Addressables, build group chứa `Scout.prefab` theo nền tảng thử. Đặt address `Enemies/Scout`.
2. Tạo prefab `ScoutFallback.prefab` được tham chiếu trực tiếp bởi scene, có collider/visual cơ bản và không phụ thuộc remote bundle.
3. Gắn `ResilientPrefabLoader` trong scene, cấu hình `maxAttempts = 3` và `baseDelay = 0.5` giây. Bật Play và gọi **Begin Load**.
4. Với thử remote: cấu hình Remote Load Path/Build Path hợp lệ, publish catalog/bundle cho môi trường thử nghiệm, build Player tương ứng. Đừng tự giả định việc tắt mạng trong Editor Asset Database Mode đang thử download thật.

### Các ca độc lập

| Ca | Thao tác | Kỳ vọng |
| --- | --- | --- |
| A — Local thành công | Key hợp lệ, content có sẵn | State `Ready`, spawn đúng prefab; giữ handle trong lúc instance sống. |
| B — Key sai | Đổi thành address không tồn tại | Retry tối đa 3 lần ở demo; dùng `OfflineFallback` nếu có; không lặp vô hạn. |
| C — Mất mạng | Ngắt mạng khi đang download remote trên Player thử nghiệm | Có lỗi có thể quan sát; retry/fallback theo policy; không treo scene. |
| D — Khôi phục mạng | Cho mạng trở lại trước một lần retry | Có thể trở về `Ready` nếu catalog/bundle và key hợp lệ. |
| E — Không có fallback | Xóa field local fallback trong Inspector và gây lỗi | `Failed`, UI cho Retry/Return; không tự tạo đối tượng rỗng giả như thành công. |
| F — Đổi scene giữa lúc tải | Disable hoặc unload GameObject loader trong khi operation chưa xong | Không spawn object vào scene mới; instance/handle của loader được cleanup. |
| G — Asset sai platform | Cố ý cấu hình bundle dành cho target khác trong môi trường thử biệt lập | Dừng với lỗi không tương thích; không kỳ vọng retry sửa được. |
| H — Cache cũ | Dùng catalog và nội dung được cập nhật theo quy trình | Không lắp ghép catalog mới với bundle cũ sai version; thử lại theo release contract. |
| I — Nhiều lượt enable/disable | Load → disable → enable → load lại | Không giữ handle/instance cũ, không release hai lần. |

**Đo và đối chiếu:** ghi `State`, số lần retry, thời gian chờ thực, kích thước tải (nếu có), RAM trước/sau unload và log lỗi đã chuẩn hóa. Với AssetBundle nặng, đo trên **Player của thiết bị đích** vì kết quả Editor không đại diện đầy đủ cho tốc độ giải nén, bộ nhớ và kết nối thực tế.

**Tiêu chí đạt:** một lần thất bại không khiến vòng chờ vô hạn, retry có giới hạn, fallback chỉ dùng khi đáp ứng gameplay, scene unload không sinh prefab muộn, giải phóng handle/instance đúng vòng đời, và nội dung sai platform **không được đánh dấu Ready**.

## 13. Sai lầm thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Loading spinner không kết thúc | Chỉ chờ một cờ bool, không có Failed/Timeout. | Tách state và đường kết thúc có hạn. |
| Coroutine đã xong nhưng prefab null | Chỉ đợi handle, chưa kiểm tra `Status`/`Result`. | Kiểm tra success thật trước Instantiate. |
| Mất mạng nhưng Editor vẫn load được | Asset Database Mode dùng source trong Editor. | Thử built content, remote URL và Player thật. |
| Retry mãi với key không tồn tại | Không phân biệt permanent error. | Dừng/ghi lỗi publish/catalog, fallback hợp lệ. |
| Tải được prefab nhưng shader hồng | Shader/variant/render pipeline sai, không phải chỉ lỗi download. | Kiểm tra bundle build target và shader stripping. |
| Sau unload vẫn có object tự xuất hiện | Callback cũ không kiểm tra vòng đời/scene. | Cancellation token/generation ID và cleanup. |
| Tắt loader làm prefab bị mất asset | Release load handle trong khi instance còn cần dependency. | Giữ handle theo vòng đời instance, release sau Destroy. |
| RAM tăng sau nhiều lần vào/ra scene | Handle/reference chưa release, pool còn giữ dữ liệu. | Theo dõi handle và Memory Profiler snapshots. |
| Xóa toàn cache vẫn lỗi | Catalog/key/platform hoặc bundle trên server vốn sai. | Điều tra nguyên nhân thật, chỉ sửa dữ liệu tương ứng. |
| Build Android tải bundle Windows | Đường dẫn hoặc hệ publish không tách platform. | Build và phân phối remote content theo target đúng. |

## 14. Tự kiểm tra kiến thức

1. Vì sao một operation `Addressables.LoadAssetAsync` đã hoàn tất chưa chắc thành công?
2. `Addressables.Release(handle)` khác `Destroy(instance)` thế nào khi prefab được tạo bằng `UnityEngine.Object.Instantiate`?
3. HTTP 404 và timeout mạng cần chính sách retry giống nhau không? Vì sao?
4. Nếu Player Android được phát AssetBundle của Windows, retry tải lại cùng URL có giải quyết được không?
5. Vì sao cache chứa một bundle cũ không bảo đảm ứng dụng có thể tiếp tục chơi offline?
6. Khi người chơi rời scene giữa download, làm sao tránh một callback cũ tạo GameObject trong scene mới?
7. Vì sao không nên xóa toàn bộ cache mỗi khi thấy lỗi tải?
8. `PercentComplete` có luôn bằng phần trăm số byte đã tải qua mạng không?
9. Khi nào fallback local được chấp nhận, khi nào phải từ chối tiếp tục gameplay?
10. Vì sao chỉ kiểm tra prefab xuất hiện trong Editor là chưa đủ để kết luận pipeline remote tương thích?

**Gợi ý đối chiếu:**

1. Phải kiểm tra `Status == Succeeded`, `Result` và dữ liệu có đáp ứng contract hay không.
2. `Release` giảm quyền sở hữu dữ liệu/dependency Addressables; `Destroy` hủy GameObject instance. Với `LoadAssetAsync` + `Instantiate` thông thường cần **cả hai**, đúng thứ tự/vòng đời.
3. **Không.** Timeout có thể do lỗi tạm; 404 thường do URL/address/catalog sai và không tự khắc phục bằng lặp.
4. **Không.** Phải phân phối bundle build đúng platform và tương thích Player.
5. Có thể thiếu catalog/metadata phù hợp hoặc dependency theo phiên bản mới, chưa kể một số asset chưa được tải vào cache.
6. Hủy/đánh dấu phiên cũ, không xử lý kết quả khi token khác, release handle và dọn instance.
7. Xóa toàn cache có thể làm tăng tải mạng và không sửa lỗi nguồn/cấu hình sai.
8. **Không nhất thiết.** Operation progress và download bytes là hai số đo có ý nghĩa khác nhau.
9. Chấp nhận khi asset thay thế giữ đủ luật gameplay; từ chối nếu thiếu dữ liệu bắt buộc, schema save hoặc logic cạnh tranh.
10. Editor có thể tải source thay vì bundle; phải kiểm thử đúng catalog/content build và đúng Player target.

**Ghi nhớ:** xử lý lỗi tải không chỉ là gọi retry. Cần biết **lỗi tạm hay vĩnh viễn, asset có hợp lệ và tương thích không, ai đang sở hữu handle, người chơi có thể tiếp tục bằng fallback không, và khi nào phải dừng an toàn**. Một pipeline tải tốt giữ scene/prefab không bị kẹt, không giữ tài nguyên vô hạn và có kết quả kiểm chứng được trên Player của thiết bị đích.
