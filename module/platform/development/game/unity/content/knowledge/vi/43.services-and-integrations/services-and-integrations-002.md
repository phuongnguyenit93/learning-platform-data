# Thiết kế timeout, retry và trạng thái khi không có mạng

> **Chương:** Dịch vụ và tích hợp  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mất kết nối thiết bị**, **dịch vụ không phản hồi**, **HTTP lỗi**, **phản hồi sai cấu trúc** và **yêu cầu bị hủy do chuyển scene**.
2. Xác định **timeout cho một lần thử**, **ngân sách thời gian toàn thao tác** và số lần retry tối đa; không để người chơi bị kẹt ở màn Loading.
3. Lập chính sách **retry có điều kiện** cho yêu cầu idempotent, có exponential backoff, jitter và xử lý `Retry-After` từ server.
4. Thiết kế trạng thái UI **Loading, Retrying, ReadyOnline, ReadyOffline, Unavailable, Cancelled**, cùng hành động có thể thực hiện khi offline.
5. Viết một Unity `MonoBehaviour` tải **danh sách màn chơi chỉ đọc** qua `UnityWebRequest`, kiểm tra dữ liệu, lưu cache nhỏ và dọn request khi `OnDisable`.
6. Bảo vệ các thao tác ghi như mua vật phẩm, nhận phần thưởng hoặc lưu tiến trình khỏi **double-submit** khi timeout hoặc mạng chập chờn.
7. Kiểm thử chính sách với NUnit, tái hiện lỗi bằng môi trường mạng có kiểm soát và đo kết quả trên **player build/thiết bị đích**.

## 1. Một request thất bại có thể có nhiều ý nghĩa

Game Unity thường kết nối tới API để lấy cấu hình sự kiện, danh sách màn chơi, đăng nhập, leaderboard, cloud save hoặc xác thực mua hàng. Hành vi ứng dụng khi mạng không ổn phải tùy **loại dữ liệu và rủi ro khi gửi lại**, không đơn giản là gọi request trong một vòng lặp vô hạn.

| Tình huống | Biểu hiện có thể thấy | Quyết định hợp lý |
| --- | --- | --- |
| Không có đường kết nối | Thiết bị bật chế độ máy bay, DNS/socket không kết nối được. | Hiện thông báo ngoại tuyến; đọc cache hợp lệ nếu có; cho **Thử lại** khi mạng phục hồi. |
| API chậm hơn giới hạn chờ | Request chưa nhận phản hồi trong ngân sách thời gian. | Hủy lần thử, cân nhắc retry **chỉ nếu an toàn**, giữ UI không bị kẹt. |
| HTTP `503`, `502`, `500` | Backend hoặc gateway gặp sự cố tạm thời. | Retry có giới hạn với backoff nếu yêu cầu idempotent. |
| HTTP `429 Too Many Requests` | Server yêu cầu giảm tần suất. | Tôn trọng `Retry-After` khi hợp lệ; không tạo vòng gọi dồn dập. |
| HTTP `401`, `403` | Phiên đăng nhập/quyền truy cập không hợp lệ. | Không retry cùng thông tin đăng nhập liên tục; xử lý refresh phiên hoặc đăng nhập theo chính sách xác thực. |
| HTTP `404`, `400`, `422` | Tài nguyên sai, tham số không hợp lệ hoặc dữ liệu không đạt điều kiện. | Không retry nguyên yêu cầu như lỗi mạng; sửa đường dẫn/input hoặc hiển thị lỗi phù hợp. |
| HTTP `200` nhưng JSON hỏng/sai phiên bản | Request hoàn thành nhưng payload không dùng được. | **Không** lưu dữ liệu lỗi vào cache; hiển thị fallback, log loại lỗi. |
| Người chơi rời scene trong lúc request chạy | Consumer không còn tồn tại, callback đến muộn. | Cancel/Abort theo vòng đời owner; không gắn UI cũ vào scene mới. |
| Timeout khi gửi lệnh mua vật phẩm | **Không biết** server đã ghi nhận giao dịch hay chưa. | Không tự gửi lệnh mua lần nữa nếu không có idempotency/transaction reconciliation. |

**Không có mạng** và **không liên lạc được backend** không đồng nghĩa nhau. `Application.internetReachability` chỉ cung cấp gợi ý về kiểu kết nối mạng, không xác minh được DNS, Internet hay dịch vụ cụ thể đang hoạt động. Trong game thật, chỉ biết request thất bại sau khi quan sát lỗi transport/response, và phải phân biệt được nó với người dùng chủ động hủy.

### Ba mục tiêu có thể xung đột

- **Tính đúng:** không trừ tiền hai lần, không áp cloud save cũ đè dữ liệu mới và không coi JSON không hợp lệ là thành công.
- **Độ trễ cảm nhận:** người chơi có thể tiếp tục game offline hoặc thấy thông báo dễ hiểu; không chờ vô hạn.
- **Tải hệ thống:** thiết bị và server không bị retry storm khi nhiều client đồng thời mất kết nối.

Thiết kế tốt là chọn **chính sách theo từng API**, không dùng một số retry chung cho đăng nhập, mua hàng, tải catalog và tải asset.

## 2. State machine: dữ liệu hiển thị được phải nói rõ độ tin cậy

Ví dụ xuyên suốt: game có màn **Level Select** cần tải catalog JSON chỉ đọc từ một backend HTTPS. Catalog được phép cache cục bộ để người chơi xem màn chơi đã biết khi không có mạng; **quyền mở khóa, thanh toán hoặc điểm leaderboard không được quyết định bởi cache này**.

```mermaid
flowchart TD
    A[Idle] --> B[Loading]
    B -->|HTTP 2xx + payload hợp lệ| C[ReadyOnline]
    B -->|Lỗi tạm thời, còn lượt và thời gian| D[Retrying]
    D --> B
    B -->|Hết lượt / lỗi cố định| E{Cache còn hạn?}
    E -->|Có| F[ReadyOffline]
    E -->|Không| G[Unavailable]
    B -->|Đóng UI / unload scene| H[Cancelled]
    D -->|Đóng UI / unload scene| H
    F -->|Người dùng thử lại| B
    G -->|Người dùng thử lại| B
```

| Trạng thái | Thông điệp gợi ý cho người chơi | Hành động |
| --- | --- | --- |
| `Idle` | Chưa bắt đầu tải. | Mở màn để yêu cầu dữ liệu. |
| `Loading` | “Đang tải danh sách màn chơi…” | Hiện tiến trình không xác định nếu chưa biết dung lượng; có thể đóng màn. |
| `Retrying` | “Kết nối gián đoạn. Đang thử lại…” | Không spam các lần click; có quyền Hủy/Thoát. |
| `ReadyOnline` | “Đã cập nhật danh sách.” | Hiển thị dữ liệu mới được kiểm tra hợp lệ. |
| `ReadyOffline` | “Ngoại tuyến — đang hiển thị bản đã lưu lúc …” | Cho duyệt nội dung cache **không cần quyền xác thực thời gian thực**; có nút Thử lại. |
| `Unavailable` | “Chưa tải được dữ liệu. Kiểm tra kết nối và thử lại.” | Retry thủ công hoặc quay về menu; không treo UI. |
| `Cancelled` | Không cần thông báo sau khi người dùng đã đóng màn. | Dừng request và bỏ kết quả đến muộn. |

**Không dán nhãn “Đã đồng bộ” cho `ReadyOffline`.** Khi dữ liệu cũ còn được hiển thị, nên ghi thời điểm cập nhật và có chính sách hết hạn. Với các tính năng yêu cầu xác nhận server (mở khóa vật phẩm, giá thực, entitlement), không được dùng UI offline như bằng chứng giao dịch đã thành công.

## 3. Timeout: phân biệt một lần gửi và toàn thao tác

Giả định trong bài thực hành:

- Tối đa **3 lần gửi HTTP** cho catalog (1 lượt đầu + 2 lượt retry).
- Timeout **5 giây cho mỗi lần gửi**.
- Tổng thời gian dành cho thao tác là **12 giây** (bao gồm chờ request và backoff).
- Sau lỗi tạm thời của lần 1: backoff nền **0,5 giây**; sau lần 2: **1,0 giây**, cộng jitter dương tới 20%.
- Sau lần 3: **không còn retry**. Nếu còn cache hợp lệ, chuyển `ReadyOffline`; nếu không, `Unavailable`.

| Đồng hồ | Bắt đầu | Kết thúc | Công dụng |
| --- | --- | --- | --- |
| **Per-attempt timeout** | Khi gửi một HTTP request mới. | Khi response hoàn tất hoặc quá giới hạn chờ. | Không để một socket/request giữ UI vô hạn. |
| **Total deadline** | Khi người dùng bắt đầu tải catalog. | Khi thành công, bị hủy hoặc hết 12 giây. | Chặn tổng thời gian của nhiều lượt retry. |
| **Backoff timer** | Sau một lỗi *được phép* retry. | Khi tới lượt thử tiếp theo và vẫn còn deadline. | Giảm tải và tránh mọi client gọi lại cùng lúc. |
| **Cache TTL** | Khi payload thành công được lưu. | Khi vượt thời gian lưu cho phép. | Quyết định dữ liệu offline còn phù hợp hay không. |

Với 3 lần gửi, nếu mọi lần đều chạm timeout 5 giây, tổng thời gian thô có thể lên **ít nhất 15 giây chưa kể backoff** nếu không đặt deadline. Đây là lý do phải có đồng hồ **toàn thao tác**; mỗi timeout riêng **không** bảo đảm tổng chờ tối đa.

**Lưu ý Unity/OS:** `UnityWebRequest.timeout` nhận số giây nguyên, nhưng hành vi chính xác có thể khác giữa nền tảng (ví dụ Android và các lần redirect). Với mục tiêu cần giới hạn wall-clock, dùng **thêm deadline theo `Time.realtimeSinceStartup`** và tự `Abort` khi hết ngân sách; deadline trong coroutine vẫn chịu độ trễ ít nhất một lần scheduler/frame, không phải hard real-time guarantee.

Không dùng `Time.time` hoặc `WaitForSeconds` để đo các lần chờ mạng nếu game có `Time.timeScale = 0` khi Pause. Dùng **realtime/unscaled time** để việc tải và hủy request có thể hoạt động đúng dù gameplay đang dừng.

## 4. Retry an toàn: phân loại lỗi, idempotency và backoff

### GET và POST không được xử lý giống nhau

**GET catalog** là thao tác chỉ đọc/idempotent theo hợp đồng HTTP, nên có thể thử lại khi mất kết nối hoặc server tạm quá tải. Ngược lại, một **POST mua hàng, nhận thưởng hoặc ghi cloud save** có thể **đã được server thực thi dù client timeout trước khi đọc response**. Tự retry POST bằng bản sao của request có thể tạo hai giao dịch.

| Trạng thái HTTP/transport | Retry GET catalog? | POST có side effect? |
| --- | --- | --- |
| Mất kết nối, socket reset, timeout | **Có giới hạn**, nếu còn deadline. | **Không tự retry** nếu chưa có hợp đồng idempotency. |
| `408 Request Timeout` | Có giới hạn. | Chỉ khi backend có cơ chế nhận diện cùng yêu cầu. |
| `429 Too Many Requests` | Có, nhưng theo `Retry-After` và giới hạn thời gian. | Thận trọng theo API contract, không bỏ qua rate limit. |
| `500`, `502`, `503`, `504` | Có giới hạn; không thể biết backend hồi phục ngay. | Không tự gửi lại thao tác ghi thiếu idempotency. |
| `401`, `403` | Không; phải xử lý auth/quyền. | Không. |
| `400`, `404`, `409`, `422` | Thường không; xử lý lỗi nghiệp vụ. | Không gửi lại cùng dữ liệu khi chưa giải quyết nguyên nhân. |
| `2xx` với JSON sai schema | Không retry vô điều kiện; báo lỗi dữ liệu. | Không coi HTTP success là giao dịch hợp lệ nếu payload/receipt không xác minh. |

### Exponential backoff và jitter

Đặt \(b=0{,}5\) giây, \(k\) là **lần thất bại** (bắt đầu từ 1):

\[
d_k=\min(d_{\max}, b\times2^{k-1})\times(1+j),\qquad 0\le j\le0{,}2.
\]

Với \(d_{\max}=4\) giây, lần 1 chờ **0,50–0,60 s**; lần 2 chờ **1,00–1,20 s**. `jitter` làm các client không đồng loạt kết nối lại cùng lúc. Đây là **một chính sách minh họa**, không phải tỷ lệ áp dụng bắt buộc cho mọi API.

Nếu server trả `Retry-After: 8` (giây), client nên trì hoãn theo tín hiệu server **ít nhất 8 giây**, không tự rút xuống 1 giây. Nếu số giây chờ khiến **deadline 12 giây** không đủ để thử tiếp, **dừng retry** và chuyển fallback; không vi phạm tín hiệu server chỉ để có thêm một lần thử. Header cũng có dạng HTTP-date và có thể chứa dữ liệu không hợp lệ; production phải phân tích theo đặc tả và đặt giới hạn hợp lý để chống header bị lạm dụng.

Không tạo vòng `while(true)` gửi request ngay khi vừa nhận HTTP 503. Nhiều client cùng thực hiện điều đó sẽ gây **retry storm**, làm hệ thống đang lỗi khó phục hồi hơn.

## 5. Offline-first có giới hạn: cache là fallback, không phải sự thật của server

Trong ví dụ, server trả một **Level Catalog** chỉ để hiển thị:

```json
{
  "version": 1,
  "levels": [
    { "id": "level-01", "title": "Màn mở đầu" },
    { "id": "level-02", "title": "Rừng đêm" }
  ]
}
```

`version` và trường `levels` được kiểm tra trước khi đưa vào game. Dữ liệu mới hợp lệ có thể được lưu kèm dấu thời gian UTC; khi gọi mạng thất bại, cache chỉ được chấp nhận nếu **chưa quá 24 giờ** theo chính sách của ví dụ.

| Dữ liệu | Có thể dùng offline? | Tại sao |
| --- | --- | --- |
| Tên/ảnh mô tả màn chơi công khai đã tải | **Có**, nếu còn trong giới hạn phiên bản và TTL; ghi là bản offline. | Nội dung chỉ đọc, không xác định quyền hoặc tiền. |
| Tiến trình chơi local chưa đồng bộ | Có thể cho chơi local, nhưng đánh dấu **Chưa đồng bộ** và lưu bền vững. | Cần giải quyết xung đột khi kết nối lại. |
| Quyền sở hữu DLC, tiền ảo, giá bán, phần thưởng online | **Không tin cache client là nguồn xác thực**. | Dữ liệu phải có chính sách kiểm chứng/ủy quyền phía server hoặc store. |
| Xếp hạng online đang biến động | Có thể hiển thị snapshot **ghi rõ thời điểm**, không coi đó là thứ hạng trực tiếp. | Stale data không phải kết quả hiện tại. |
| Token/refresh token, thông tin cá nhân | Không lưu vào `PlayerPrefs` như cache demo. | Cần cơ chế lưu trữ, xác thực và bảo vệ riêng theo nền tảng. |

### Nguyên tắc cache đúng

1. **Validate response trước khi ghi:** HTTP 200 không có nghĩa payload đúng schema. Nếu JSON bị lỗi hoặc phiên bản không được hỗ trợ, **giữ cache cũ** và báo lỗi theo loại.
2. **Giới hạn tuổi:** cache cũ vẫn có thể nằm trên đĩa nhưng không hiển thị như dữ liệu hiện tại; tùy ứng dụng có thể cho “Xem bản lưu đã cũ” bằng một trạng thái **riêng**, không âm thầm coi là online.
3. **Nhận diện nguồn dữ liệu:** UI luôn biết mình đang hiển thị `ReadyOnline` hay `ReadyOffline`, không chỉ nhận chuỗi JSON.
4. **Lưu nhỏ, công khai:** `PlayerPrefs` trong demo chỉ lưu một JSON catalog ngắn để dễ học. Nó **không mã hóa, không chống chỉnh sửa**, không phù hợp lưu tài khoản, hóa đơn, dữ liệu lớn hoặc tiến trình quan trọng.
5. **Mốc thời gian máy có thể sai:** sử dụng `DateTime.UtcNow` cho TTL minh họa, nhưng đồng hồ thiết bị có thể bị thay đổi. Nếu TTL liên quan quyền truy cập hoặc chống gian lận, backend phải xác thực.

### Định nghĩa lỗi hiển thị

Nếu không có mạng và cache hết hạn, trạng thái là `Unavailable`, **không phải** `ReadyOffline`. Nếu server phản hồi thành công nhưng JSON lỗi, vẫn có thể hiển thị cache hợp lệ đã lưu trước đó, nhưng phải ghi rõ dữ liệu **đến từ cache** và phân loại sự cố là **lỗi phản hồi**, không giả làm “thiết bị không có Internet”.

## 6. C# — tách chính sách retry khỏi việc gửi HTTP

Tạo file **`CatalogNetworkPolicy.cs`** trong assembly runtime. Phần logic này không thực hiện mạng, nên có thể kiểm thử trong Edit Mode. Những trường hợp `NetworkError`, HTTP 408/429 và 5xx được xem là tạm thời **cho GET catalog**; `DataProcessingError` và lỗi 4xx khác không retry vô điều kiện.

```csharp
using System;
using System.Globalization;
using UnityEngine;
using UnityEngine.Networking;

public enum CatalogState
{
    Idle,
    Loading,
    Retrying,
    ReadyOnline,
    ReadyOffline,
    Unavailable,
    Cancelled
}

public static class CatalogNetworkPolicy
{
    public const int MaxAttempts = 3;
    public const float PerAttemptSeconds = 5f;
    public const float TotalBudgetSeconds = 12f;
    public const float CacheLifetimeHours = 24f;

    public static bool IsTransientGetFailure(
        UnityWebRequest.Result result, long httpStatus)
    {
        if (result == UnityWebRequest.Result.ConnectionError)
            return true;

        return httpStatus == 408 || httpStatus == 429 ||
               (httpStatus >= 500 && httpStatus <= 599);
    }

    // failedAttempt đánh số từ 1; jitter01 nằm trong [0,1].
    public static float BackoffSeconds(
        int failedAttempt, float jitter01)
    {
        if (failedAttempt < 1)
            throw new ArgumentOutOfRangeException(
                nameof(failedAttempt));

        float baseDelay =
            Mathf.Min(4f, 0.5f * Mathf.Pow(2f, failedAttempt - 1));
        return baseDelay * (1f + 0.2f * Mathf.Clamp01(jitter01));
    }

    // Retry-After hỗ trợ cả delta-seconds và HTTP-date.
    // false nghĩa là header không hợp lệ hoặc không có.
    public static bool TryReadRetryAfter(
        string raw, DateTimeOffset utcNow, out float delaySeconds)
    {
        delaySeconds = 0f;
        if (string.IsNullOrWhiteSpace(raw))
            return false;

        if (long.TryParse(raw, NumberStyles.None,
            CultureInfo.InvariantCulture, out long seconds))
        {
            if (seconds < 0) return false;
            delaySeconds = seconds;
            return true;
        }

        if (DateTimeOffset.TryParse(
            raw, CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal |
            DateTimeStyles.AdjustToUniversal,
            out DateTimeOffset date))
        {
            double remaining = (date - utcNow).TotalSeconds;
            delaySeconds = (float)Math.Max(0.0, remaining);
            return true;
        }

        return false;
    }

    // Cần còn thời gian để chờ và bắt đầu lượt tiếp;
    // chính request tiếp theo vẫn bị chặn bởi deadline.
    public static bool CanRetry(
        bool transient, int failedAttempt,
        float secondsLeft, float requiredDelay)
    {
        return transient &&
               failedAttempt < MaxAttempts &&
               secondsLeft > requiredDelay + 0.01f;
    }
}
```

**Quy tắc `Retry-After`:** giá trị server là **khoảng chờ tối thiểu**, nên lấy `Max(backoff, serverDelay)`. Khi header có nội dung mà không parse được, demo ở phần tiếp theo **không tự retry** yêu cầu `429/503` kèm header lỗi; production có thể ghi telemetry và chọn chính sách riêng, nhưng không tự thay header `Retry-After: 8` bằng chờ 0,5 giây.

`float` giây từ thời gian UTC là đủ cho lịch retry ngắn; không dùng độ chính xác `float` để lập lịch giao dịch kéo dài nhiều ngày. Xử lý header cực lớn bằng cách **không retry nếu vượt ngân sách**, không cắt ngắn chỉ để thử tiếp.

## 7. C# — UnityWebRequest với timeout, retry và cache

Tạo **`LevelCatalogClient.cs`**, gắn component lên một GameObject có vòng đời **bằng màn Level Select**. Code minh họa yêu cầu **UnityWebRequest.result** (Unity phiên bản có API này), HTTPS và response JSON theo mục 5. Nó không sử dụng token đăng nhập hoặc lưu thông tin nhạy cảm.

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

[Serializable]
public sealed class LevelInfo
{
    public string id;
    public string title;
}

[Serializable]
public sealed class LevelCatalog
{
    public int version;
    public LevelInfo[] levels;
}

[Serializable]
public sealed class CachedCatalog
{
    public string json;
    public long savedAtUtcTicks;
}

public sealed class LevelCatalogClient : MonoBehaviour
{
    private const string CacheKey = "Demo.LevelCatalog.v1";
    private const ulong MaxPayloadBytes = 64 * 1024;

    [SerializeField]
    private string endpointUrl =
        "https://example.invalid/catalog.json";

    private Coroutine routine;
    private UnityWebRequest activeRequest;
    private readonly System.Random jitter = new System.Random();

    public CatalogState State { get; private set; } =
        CatalogState.Idle;
    public string CurrentCatalogJson { get; private set; }
    public string StatusMessage { get; private set; }

    public event Action<CatalogState, string> StateChanged;

    private void OnEnable()
    {
        Refresh();
    }

    public void Refresh()
    {
        if (!isActiveAndEnabled)
            return;

        CancelRunningRequest();
        CurrentCatalogJson = null;

        if (!Uri.TryCreate(endpointUrl, UriKind.Absolute,
                out Uri uri) ||
            uri.Scheme != Uri.UriSchemeHttps)
        {
            FinishUnavailable("Cấu hình HTTPS endpoint không hợp lệ.");
            return;
        }

        ChangeState(CatalogState.Loading, "Đang tải dữ liệu...");
        routine = StartCoroutine(LoadRoutine());
    }

    private IEnumerator LoadRoutine()
    {
        float startedAt = Time.realtimeSinceStartup;

        // Bảo đảm ít nhất một yield trước khi coroutine kết thúc:
        // Refresh() gán được handle để có thể hủy một cách nhất quán.
        yield return null;

        for (int attempt = 1;
             attempt <= CatalogNetworkPolicy.MaxAttempts;
             attempt++)
        {
            float remaining =
                CatalogNetworkPolicy.TotalBudgetSeconds -
                (Time.realtimeSinceStartup - startedAt);
            if (remaining <= 0f)
                break;

            // Mỗi lần thử tạo request mới. Không tái sử dụng
            // một UnityWebRequest đã SendWebRequest.
            UnityWebRequest request =
                UnityWebRequest.Get(endpointUrl);
            request.timeout = Mathf.CeilToInt(Mathf.Min(
                remaining, CatalogNetworkPolicy.PerAttemptSeconds));

            activeRequest = request;
            float attemptStart = Time.realtimeSinceStartup;
            UnityWebRequestAsyncOperation op =
                request.SendWebRequest();

            while (!op.isDone &&
                   Time.realtimeSinceStartup - attemptStart <
                       CatalogNetworkPolicy.PerAttemptSeconds &&
                   Time.realtimeSinceStartup - startedAt <
                       CatalogNetworkPolicy.TotalBudgetSeconds)
            {
                yield return null;
            }

            bool timedOut = !op.isDone;
            if (timedOut)
                request.Abort();

            UnityWebRequest.Result result = request.result;
            long httpStatus = request.responseCode;
            bool successful =
                !timedOut && result == UnityWebRequest.Result.Success &&
                httpStatus >= 200 && httpStatus < 300;

            bool withinPayloadLimit =
                request.downloadedBytes <= MaxPayloadBytes;
            string json = successful && withinPayloadLimit
                ? request.downloadHandler.text : null;
            string retryAfter =
                request.GetResponseHeader("Retry-After");

            bool transient = timedOut ||
                CatalogNetworkPolicy.IsTransientGetFailure(
                    result, httpStatus);

            activeRequest = null;
            request.Dispose();

            if (successful)
            {
                if (withinPayloadLimit &&
                    IsValidCatalog(json))
                {
                    SaveCache(json);
                    CurrentCatalogJson = json;
                    ChangeState(CatalogState.ReadyOnline,
                        "Danh sách màn chơi đã cập nhật.");
                    routine = null;
                    yield break;
                }

                // JSON/schema không đúng hoặc payload quá lớn:
                // KHÔNG retry như lỗi transport, KHÔNG ghi cache.
                break;
            }

            float delay = CatalogNetworkPolicy.BackoffSeconds(
                attempt, (float)jitter.NextDouble());

            if (!string.IsNullOrWhiteSpace(retryAfter))
            {
                if (!CatalogNetworkPolicy.TryReadRetryAfter(
                    retryAfter, DateTimeOffset.UtcNow,
                    out float serverDelay))
                    break;

                delay = Mathf.Max(delay, serverDelay);
            }

            remaining =
                CatalogNetworkPolicy.TotalBudgetSeconds -
                (Time.realtimeSinceStartup - startedAt);

            if (!CatalogNetworkPolicy.CanRetry(
                transient, attempt, remaining, delay))
                break;

            ChangeState(CatalogState.Retrying,
                "Kết nối gián đoạn, sẽ thử lại...");
            yield return new WaitForSecondsRealtime(delay);

            // Deadline được kiểm tra lại ở đầu lượt tiếp theo.
            ChangeState(CatalogState.Loading,
                "Đang thử tải lại...");
        }

        if (TryReadCache(out string cachedJson))
        {
            CurrentCatalogJson = cachedJson;
            ChangeState(CatalogState.ReadyOffline,
                "Chưa có dữ liệu mới: đang dùng bản lưu còn hạn.");
        }
        else
        {
            FinishUnavailable(
                "Không tải được catalog và không có cache hợp lệ.");
        }

        routine = null;
    }

    private static bool IsValidCatalog(string json)
    {
        if (string.IsNullOrWhiteSpace(json))
            return false;

        try
        {
            LevelCatalog data =
                JsonUtility.FromJson<LevelCatalog>(json);
            if (data == null || data.version != 1 ||
                data.levels == null || data.levels.Length > 100)
                return false;

            foreach (LevelInfo level in data.levels)
            {
                if (level == null ||
                    string.IsNullOrWhiteSpace(level.id) ||
                    string.IsNullOrWhiteSpace(level.title))
                    return false;
            }
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }

    private static void SaveCache(string json)
    {
        var entry = new CachedCatalog
        {
            json = json,
            savedAtUtcTicks = DateTime.UtcNow.Ticks
        };

        // Cache chỉ là tối ưu trải nghiệm: thất bại ghi
        // không được biến request online thành thất bại.
        try
        {
            PlayerPrefs.SetString(
                CacheKey, JsonUtility.ToJson(entry));
            PlayerPrefs.Save();
        }
        catch (Exception)
        {
            Debug.LogWarning("Không lưu được catalog cache.");
        }
    }

    private static bool TryReadCache(out string json)
    {
        json = null;
        string raw = PlayerPrefs.GetString(CacheKey, "");
        if (string.IsNullOrEmpty(raw))
            return false;

        try
        {
            CachedCatalog entry =
                JsonUtility.FromJson<CachedCatalog>(raw);
            if (entry == null ||
                !IsValidCatalog(entry.json))
                return false;

            DateTime savedAt =
                new DateTime(entry.savedAtUtcTicks,
                    DateTimeKind.Utc);
            double ageHours =
                (DateTime.UtcNow - savedAt).TotalHours;

            if (ageHours < 0.0 ||
                ageHours > CatalogNetworkPolicy.CacheLifetimeHours)
                return false;

            json = entry.json;
            return true;
        }
        catch (Exception)
        {
            return false; // Hỏng cache hoặc timestamp không hợp lệ.
        }
    }

    private void ChangeState(CatalogState next, string message)
    {
        State = next;
        StatusMessage = message;
        StateChanged?.Invoke(next, message);
    }

    private void FinishUnavailable(string reason)
    {
        ChangeState(CatalogState.Unavailable, reason);
        routine = null;
    }

    private void CancelRunningRequest()
    {
        if (routine != null)
        {
            StopCoroutine(routine);
            routine = null;
        }

        if (activeRequest != null)
        {
            activeRequest.Abort();
            activeRequest.Dispose();
            activeRequest = null;
        }
    }

    private void OnDisable()
    {
        CancelRunningRequest();
        State = CatalogState.Cancelled;
        // Không phát callback UI khi owner đang bị tháo/hủy.
    }

    private void OnDestroy()
    {
        CancelRunningRequest(); // Idempotent khi OnDisable đã chạy.
    }
}
```

### Điểm cần hiểu trong luồng xử lý

1. **Ba lượt là tối đa**, không phải bắt buộc: HTTP 400 hoặc JSON lỗi dừng ngay; HTTP 503 chỉ retry nếu còn deadline.
2. `timeout` của UnityWebRequest và vòng `while (!op.isDone)` cùng giới hạn thời gian. `Abort()` được gọi khi quá thời gian; không gắn nhãn hủy do chuyển scene thành timeout.
3. `WaitForSecondsRealtime` giúp backoff tiếp tục theo đồng hồ thực khi `Time.timeScale=0`. Nếu người chơi đóng panel trong lúc đợi, `StopCoroutine` hủy việc lên lịch lần thử tiếp theo.
4. `activeRequest` chỉ có **một request đang hoạt động**. `OnDisable`/`OnDestroy` gọi `Abort` và `Dispose` để không giữ handle; callback trên giao diện phải tự hủy đăng ký khi không còn cần.
5. JSON chỉ được đưa vào `CurrentCatalogJson` khi **đã validate**, hoặc khi cache còn hạn; không coi payload lỗi là một catalog thành công. Trạng thái `ReadyOffline` trong demo nghĩa là **đang dùng dữ liệu cache**, không khẳng định về mặt kỹ thuật rằng thiết bị đã mất Internet; lỗi có thể đến từ backend hoặc JSON.
6. `PlayerPrefs` chỉ dùng cho **catalog nhỏ không nhạy cảm**. Ghi cache khi nhận phản hồi online, không `Save()` mỗi frame; phần gameplay cần backend authoritative không được dựa vào cache này.

**Giới hạn của demo:** chưa dùng HTTP cache headers (`ETag`/`If-None-Match` và 304), chưa đặt giới hạn tốc độ toàn client, chưa có mạch ngắt (circuit breaker), offline queue bền vững hay khả năng đo hàng nghìn request. Code không đảm bảo đủ bảo mật để xử lý token, thanh toán hoặc dữ liệu cá nhân. Với request body rất lớn, cần giới hạn ngay ở layer tải/stream thay vì chỉ kiểm tra `downloadedBytes` **sau** khi nhận.

`https://example.invalid/catalog.json` là **địa chỉ ví dụ cố ý không hoạt động**. Trước khi chạy, thay bằng HTTPS endpoint thử nghiệm do đội kiểm soát, trả đúng schema, không cần dữ liệu nhạy cảm. Không bỏ kiểm tra HTTPS hoặc chấp nhận mọi certificate chỉ để demo chạy được.

## 8. Kết nối trạng thái backend với UI và vòng đời scene

Tải mạng thường chạy trong khi người chơi mở Level Select, tạm Pause hoặc chuyển scene. UI cần một **nguồn trạng thái** dễ hiểu, không tự gửi request trong mỗi `Update`.

Tạo **`LevelCatalogStatusView.cs`** cho một panel uGUI, gán `LevelCatalogClient`, `Text`, `Button` và nhãn offline vào Inspector:

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class LevelCatalogStatusView : MonoBehaviour
{
    [SerializeField] private LevelCatalogClient client;
    [SerializeField] private Text statusText;
    [SerializeField] private Button retryButton;
    [SerializeField] private GameObject offlineLabel;

    private void OnEnable()
    {
        if (client != null)
            client.StateChanged += Render;
        if (retryButton != null)
            retryButton.onClick.AddListener(OnRetryClick);

        // Tránh mất thông báo nếu client OnEnable trước view.
        if (client != null)
            Render(client.State, client.StatusMessage);
    }

    private void OnDisable()
    {
        if (client != null)
            client.StateChanged -= Render;
        if (retryButton != null)
            retryButton.onClick.RemoveListener(OnRetryClick);
    }

    private void Render(CatalogState state, string message)
    {
        if (statusText != null)
            statusText.text = message ?? string.Empty;

        if (offlineLabel != null)
            offlineLabel.SetActive(
                state == CatalogState.ReadyOffline);

        if (retryButton != null)
            retryButton.interactable =
                state == CatalogState.ReadyOffline ||
                state == CatalogState.Unavailable;
    }

    private void OnRetryClick()
    {
        if (client != null)
            client.Refresh();
    }
}
```

**Giới hạn UI mẫu:** nó chỉ hiện trạng thái. Một `LevelListPresenter` riêng cần đọc `CurrentCatalogJson`, parse `LevelCatalog` và dựng danh sách sau khi trạng thái thành `ReadyOnline` hoặc `ReadyOffline`. Presenter phải thể hiện dữ liệu cache **đã lưu**, không dùng dữ liệu client để xác thực quyền mở khóa. Khi offline, production nên hiển thị cả **thời gian lưu** từ cache metadata; mẫu đang chỉ ghi “bản lưu còn hạn”.

### Những thời điểm cần quyết định trạng thái

| Tình huống | Cách xử lý |
| --- | --- |
| Người dùng nhấn Thử lại ba lần liên tiếp | `Refresh()` hủy routine/request cũ trước khi bắt đầu **một** thao tác mới; ở production còn cần throttle thao tác thủ công để tránh spam. |
| Người dùng đóng Level Select | Disable/destroy owner và view; abort request, dừng backoff, unsubscribe UI. |
| Người dùng Pause game (`Time.timeScale=0`) | Đồng hồ realtime vẫn chạy; UI có thể cho Cancel, không tạo `WaitForSeconds` vô hạn. |
| App mất focus hoặc xuống nền | Chính sách phải rõ: hủy và thử lại khi foreground, hoặc duy trì request nếu platform/OS cho phép; không dựa vào thứ tự callback cố định. |
| Dùng cache offline | Chỉ bật thao tác có thể thực hiện khi không cần server; nút giao dịch online phải được disable hoặc hiển thị “Cần kết nối”. |
| Dịch vụ trả 401 khi có cache công khai | Catalog công khai có thể được hiển thị theo chính sách, nhưng không che lỗi phiên đăng nhập nếu API thực ra đòi auth. |

**Không đồng nhất mạng mất với game Pause.** `OnApplicationPause(bool)` và `OnApplicationFocus(bool)` có thể được gọi khác nhau theo OS/Unity version. Nếu game muốn hủy request khi xuống nền, nên thêm xử lý `CancelRunningRequest()` khi `paused=true`, rồi `Refresh()` khi quay lại **và view vẫn active**. Trong ví dụ hiện tại, `OnDisable` mới là tín hiệu hủy chắc chắn do owner; hệ thống điều phối app lifecycle phải quyết định thêm hành vi khi app vẫn enabled nhưng bị đưa xuống nền.

### Hai loại dữ liệu sau khi trở lại online

- **Catalog read-only:** có thể gọi lại GET, cập nhật bản đã lưu và thay `ReadyOffline` bằng `ReadyOnline` khi thành công.
- **Tiến trình chơi cần đồng bộ:** không thể giải quyết chỉ bằng GET retry; phải có hàng đợi bền vững, phiên bản dữ liệu/server revision, chiến lược xử lý xung đột và xác thực quyền ghi. Tính năng này cần một thiết kế riêng, không giấu vào `LevelCatalogClient`.

## 9. Timeout của lệnh ghi: trạng thái “chưa biết kết quả”

Giả sử người chơi bấm **Nhận 100 xu** hoặc **Mua skin**:

1. Client gửi lệnh ghi tới backend.
2. Backend có thể **đã ghi nhận** giao dịch.
3. Kết nối đứt trước khi client nhận phản hồi.
4. Client nhận timeout. Điều này **không chứng minh giao dịch thất bại**.
5. Nếu client lập tức gửi lệnh mua mới, server có thể xử lý **hai lần**.

Trạng thái nên phân biệt:

| Trạng thái nghiệp vụ | Ý nghĩa | UI được phép hiển thị |
| --- | --- | --- |
| `NotSubmitted` | Người chơi chưa xác nhận hoặc lệnh chưa gửi. | Nút xác nhận có thể bật. |
| `Submitting` | Đã gửi, đang chờ xác nhận. | Chặn double-click, hiện tiến trình. |
| `UnknownOutcome` | Timeout/mất kết nối sau khi gửi; không biết backend đã thực hiện chưa. | “Đang kiểm tra kết quả”; **không** báo thất bại chắc chắn. |
| `Confirmed` | Có response/receipt hợp lệ hoặc truy vấn trạng thái từ server xác nhận. | Chỉ lúc này cập nhật tài sản/quyền theo kết quả xác thực. |
| `Rejected` | Backend trả lý do từ chối xác định. | Hiển thị thông điệp phù hợp; không tự retry cùng lệnh. |

### Idempotency key phải được thực thi ở server

Nếu API hỗ trợ, tạo một **ID thao tác ổn định** trước khi gửi, ví dụ `operationId = Guid.NewGuid().ToString("N")`. Lưu bền ID cùng yêu cầu trước lần gửi đầu tiên, dùng **lại cùng ID và cùng nội dung** nếu được phép gửi lại. Backend phải thực thi các yêu cầu như:

- Cùng tài khoản + cùng `operationId` chỉ được **áp dụng tác dụng phụ một lần**, trong một transaction bền vững.
- Lần gửi lại có cùng key/payload trả kết quả đã lưu hoặc trạng thái lệnh tương ứng; cùng key nhưng payload khác bị từ chối.
- Client có API **tra cứu tình trạng giao dịch** (`GET /operations/{id}`) hoặc cơ chế reconciliation an toàn trước khi thay đổi UI/tiền.
- Có chính sách thời gian lưu key/receipt, xử lý cạnh tranh và kết quả khi client mất mạng quá lâu.

**Chỉ tạo một GUID ở client không bảo đảm idempotency.** Backend phải triển khai khử trùng và dữ liệu phải sống qua restart; nếu API **không có** khả năng này, không tự động retry các lệnh mua/chi tiêu hoặc lệnh có side effect. Với thanh toán thật, còn phải kiểm chứng receipt từ store/server, tuyệt đối không tin `PlayerPrefs` làm sổ cái.

### Offline queue không phải là hàng đợi retry vô điều kiện

Một số lệnh như thay đổi tùy chọn không nhạy cảm có thể được **queue và đồng bộ sau** nếu dự án xác định conflict/version policy. Các lệnh có tính duy nhất hoặc cần kiểm chứng trực tuyến (mua hàng, tiêu xu, claim reward cạnh tranh) thường nên **không cho thực hiện offline**, hoặc chỉ nhận thao tác vào **Pending** với cơ chế server reconciliation rất rõ. Không gọi việc ghi vào PlayerPrefs là đã “đồng bộ” thành công.

## 10. NUnit và kiểm thử có kiểm soát, không phụ thuộc Internet công cộng

Chia thành hai tầng:

- **Edit Mode NUnit** cho policy: phân loại retryable error, tính backoff, đọc `Retry-After`, kiểm tra budget và số lần gửi. Không cần mạng thật.
- **Play Mode/player integration** dùng endpoint thử nghiệm do đội kiểm soát (có thể trả 200/401/503/429, JSON lỗi, phản hồi chậm), bật/tắt mạng trên thiết bị đích theo kịch bản an toàn. Test này mới xác minh `UnityWebRequest`, luồng coroutine, UI và hành vi background.

Tạo **`CatalogNetworkPolicyTests.cs`** trong Edit Mode test assembly có reference tới runtime:

```csharp
using System;
using NUnit.Framework;
using UnityEngine.Networking;

public sealed class CatalogNetworkPolicyTests
{
    [TestCase(UnityWebRequest.Result.ConnectionError, 0, true)]
    [TestCase(UnityWebRequest.Result.ProtocolError, 408, true)]
    [TestCase(UnityWebRequest.Result.ProtocolError, 429, true)]
    [TestCase(UnityWebRequest.Result.ProtocolError, 503, true)]
    [TestCase(UnityWebRequest.Result.ProtocolError, 401, false)]
    [TestCase(UnityWebRequest.Result.ProtocolError, 404, false)]
    [TestCase(UnityWebRequest.Result.DataProcessingError, 200, false)]
    public void OnlyTransientGetFailuresMayRetry(
        UnityWebRequest.Result result, long code, bool expected)
    {
        Assert.AreEqual(expected,
            CatalogNetworkPolicy.IsTransientGetFailure(
                result, code));
    }

    [Test]
    public void Backoff_GrowsAndJitterHasBoundedRange()
    {
        Assert.That(
            CatalogNetworkPolicy.BackoffSeconds(1, 0f),
            Is.EqualTo(0.5f).Within(0.00001f));
        Assert.That(
            CatalogNetworkPolicy.BackoffSeconds(1, 1f),
            Is.EqualTo(0.6f).Within(0.00001f));
        Assert.That(
            CatalogNetworkPolicy.BackoffSeconds(2, 0f),
            Is.EqualTo(1f).Within(0.00001f));
        Assert.That(
            CatalogNetworkPolicy.BackoffSeconds(2, 1f),
            Is.EqualTo(1.2f).Within(0.00001f));
    }

    [Test]
    public void RetryAfter_ParsesSecondsAndDate()
    {
        var now = new DateTimeOffset(
            2026, 12, 15, 0, 0, 0, TimeSpan.Zero);

        Assert.IsTrue(CatalogNetworkPolicy.TryReadRetryAfter(
            "8", now, out float seconds));
        Assert.That(seconds,
            Is.EqualTo(8f).Within(0.00001f));

        Assert.IsTrue(CatalogNetworkPolicy.TryReadRetryAfter(
            "Tue, 15 Dec 2026 00:00:10 GMT", now,
            out float dateSeconds));
        Assert.That(dateSeconds,
            Is.EqualTo(10f).Within(0.01f));
    }

    [Test]
    public void InvalidRetryAfter_IsNotTakenAsZeroSeconds()
    {
        Assert.IsFalse(CatalogNetworkPolicy.TryReadRetryAfter(
            "wait-forever", DateTimeOffset.UtcNow,
            out float ignored));
    }

    [Test]
    public void Retry_StopsOnThirdAttemptOrInsufficientBudget()
    {
        Assert.IsFalse(CatalogNetworkPolicy.CanRetry(
            true, 3, 20f, 1f));
        Assert.IsFalse(CatalogNetworkPolicy.CanRetry(
            true, 1, 7f, 8f));
        Assert.IsFalse(CatalogNetworkPolicy.CanRetry(
            false, 1, 20f, 0.5f));
        Assert.IsTrue(CatalogNetworkPolicy.CanRetry(
            true, 1, 4f, 0.5f));
    }
}
```

**Cách diễn giải:** NUnit chứng minh các hàm policy theo dữ kiện đầu vào, **không chứng minh backend thật** đã gửi `Retry-After` đúng, không chứng minh Android/iOS cho timeout đúng 5 giây và không chứng minh cache đã được ghi trong phiên chơi. Các phần đó cần kiểm thử với endpoint/mock server và player build.

### Kịch bản tích hợp tối thiểu

| Ca | Phản hồi từ endpoint thử nghiệm | Điều cần thấy |
| --- | --- | --- |
| `N1` | GET trả `200` và catalog đúng schema. | `ReadyOnline`, cache được ghi; một lần tải dữ liệu. |
| `N2` | GET đầu `503`, sau đó `200`. | `Retrying` → thử lại sau delay, `ReadyOnline` khi dữ liệu hợp lệ. |
| `N3` | GET trả `429`, `Retry-After: 8`; tổng deadline chỉ còn 7 giây. | **Không gửi lại trước 8 giây**; khi không đủ budget thì fallback. |
| `N4` | Mất kết nối hoặc không nhận response. | Không treo Loading quá ngân sách; cache còn hạn → `ReadyOffline`, không có → `Unavailable`. |
| `N5` | GET trả `401`, `404`, hoặc JSON hỏng. | Không retry như lỗi 503; cache hợp lệ mới được dùng làm fallback theo hợp đồng catalog công khai. |
| `N6` | Người chơi đóng panel trong khi request/backoff pending. | Hủy coroutine/request; không có callback tạo UI sau khi scene đã đóng. |
| `N7` | Đã có cache 23 giờ, sau đó 25 giờ. | Cache 23 giờ còn hạn; 25 giờ không được dùng làm `ReadyOffline`. |
| `N8` | Pause gameplay (`Time.timeScale=0`) trong lúc retry. | Timeout/backoff theo realtime; vẫn có thể cancel/đóng màn. |
| `N9` | POST có side effect đã gửi nhưng client timeout. | `UnknownOutcome`, tra cứu/reconcile; không gửi lệnh thứ hai khi chưa có idempotency. |

**Không gửi thật một POST mua vật phẩm để tạo lỗi thử nghiệm.** Dùng server sandbox/mock với tài khoản và dữ liệu không có giá trị tài chính; nếu backend không hỗ trợ idempotency, dừng ở việc mô phỏng trạng thái không chắc chắn.

### Đo hiệu quả bằng thước đo đúng

Ghi số liệu theo **mỗi thao tác tải catalog**, không chỉ theo mỗi HTTP attempt: tổng thời gian người chơi đợi (P50/P95), số request thực gửi, tỷ lệ thành công online, tỷ lệ dùng cache, tỷ lệ hết timeout/deadline, số thao tác hủy, HTTP status và có/không `Retry-After`. Phân biệt:

- **RTT của một attempt** với **latency tổng thao tác** (gồm nhiều attempts/backoff).
- **Thành công HTTP** với **payload được validate**.
- **Có kết nối Internet** với **backend hoạt động và người dùng đã được xác thực**.
- **Lượt tải kết thúc** với **giao dịch ghi được server xác nhận**.

Không log token, session key, toàn payload người dùng, địa chỉ riêng tư hoặc URL chứa credentials vào telemetry/Console. Có thể ghi request ID ngẫu nhiên, endpoint **logical name**, mã lỗi, số lần thử và thời gian, phù hợp chính sách dữ liệu của dự án.

## 11. Bài thực hành: Level Select vẫn dùng được khi backend gián đoạn

**Bối cảnh:** game Unity cho phép người chơi xem danh sách màn chơi online nhưng vẫn muốn dùng bản lưu khi không có kết nối. Bạn được giao cài `LevelCatalogClient`, kiểm tra trạng thái và hoàn thành bảng kịch bản. **Không** đưa quyền mở khóa hoặc tiền ảo vào file cache. Cần một endpoint HTTPS thử nghiệm có thể điều khiển status/độ trễ/response; không dùng dịch vụ production để gây lỗi.

### Dữ kiện dùng chung

| Thành phần | Giá trị |
| --- | --- |
| Loại request | **GET catalog chỉ đọc**. |
| Mẫu JSON hợp lệ | `{"version":1,"levels":[{"id":"level-01","title":"Màn mở đầu"}]}` |
| Số attempts tối đa | **3** (1 lần gốc + 2 lần retry). |
| Timeout per-attempt | **5 s**. |
| Deadline tổng thao tác | **12 s**. |
| Backoff nền | **0,5 s** sau attempt 1; **1,0 s** sau attempt 2. |
| Jitter | **0–20%** của delay nền; trong các phép tính tay lấy **0%** để có đáp án xác định. |
| Cache TTL | **24 giờ**, chỉ với catalog version 1 đã validate. |
| Hành động offline | Hiển thị bản catalog hợp lệ; **không** dùng cache để cấp entitlement/hoàn tất giao dịch. |

### Phần A — Dựng UI và baseline thành công

1. Tạo ba script runtime `CatalogNetworkPolicy.cs`, `LevelCatalogClient.cs`, `LevelCatalogStatusView.cs`; đặt client lên owner của Level Select, gán panel status và Retry Button.
2. Thay `https://example.invalid/catalog.json` bằng **địa chỉ HTTPS test** do đội kiểm soát; server trả đúng JSON schema. Không đưa URL thật chứa token vào tài liệu hoặc log.
3. Chạy Edit Mode NUnit tests ở mục 10. Nếu policy logic sai, không chuyển sang thử delay mạng cho đến khi các test đạt.
4. Chạy ca `N1` với HTTP 200 và payload hợp lệ: ghi state `Loading → ReadyOnline`, danh sách hiển thị và cache được ghi một lần.
5. Đóng Level Select trong lúc request chạy để thử `OnDisable`; mở lại và xác minh không còn request/callback từ owner cũ.

### Phần B — Bốn tình huống định lượng độc lập

**Tình huống A — retry rồi thành công.** Attempt 1 nhận HTTP `503` sau **0,4 s**. Jitter bằng 0, nên backoff là **0,5 s**. Attempt 2 nhận JSON hợp lệ sau **0,6 s**. Hỏi tổng thời gian từ lần bấm Load đến `ReadyOnline` và số HTTP requests thực gửi.

**Tình huống B — `Retry-After` dài hơn thời gian còn lại.** Attempt 1 nhận HTTP `503` sau **5,0 s**, đồng thời header `Retry-After: 8`. Deadline tổng là 12 s. Hỏi client có được gửi attempt 2 không và nên hiện trạng thái nào nếu có/không có cache hợp lệ.

**Tình huống C — mọi attempt đều timeout.** Mỗi request sẽ không phản hồi nếu không bị hủy; timeout mỗi attempt là 5 s. Giả định **không có frame scheduling jitter** và jitter backoff bằng 0. Tính thời điểm bắt đầu ba lượt và thời điểm chạm **deadline 12 s**. Lượt cuối có được chờ đủ 5 s không?

**Tình huống D — TTL của cache.** Ở một thiết bị có đồng hồ UTC đúng, cache catalog version 1 đã được lưu **23 giờ** trước hoặc **25 giờ** trước. Sau đó mạng thất bại. Hỏi lúc nào được `ReadyOffline`, lúc nào phải `Unavailable`?

### Phần C — kiểm tra trạng thái nghiệp vụ

1. Cho server trả `401` hoặc `404`, xác nhận client không retry lặp lại như 503; với API thật có auth, UI phải có luồng đăng nhập/quyền tương ứng.
2. Cho server trả `200` nhưng `version=2`, thiếu `levels` hoặc JSON hỏng. Chắc chắn không ghi đè cache đang hợp lệ.
3. Đóng màn trong lúc `Retrying`: không còn request kế tiếp, không tạo UI trong scene cũ; bật màn lại thì là một thao tác mới.
4. Pause gameplay (`Time.timeScale=0`) trong lúc backoff: đồng hồ realtime vẫn tiến và người chơi có thể đóng màn.
5. Trong sandbox, mô phỏng timeout sau khi gửi một lệnh có side effect: hiển thị `UnknownOutcome`; tra cứu transaction ID trước khi quyết định thành công/thất bại, không gửi lại lệnh khác với ID mới.
6. Chạy trên desktop và thiết bị mobile đích nếu dự án phát hành ở đó; kiểm tra network switching Wi-Fi/cellular, OS background và timeout thực tế, không đánh dấu PASS dựa trên Editor Simulator.

### Bảng tự đối chiếu

| Câu hỏi của từng ca | Đáp án |
| --- | --- |
| A: 503 sau 0,4 s + chờ 0,5 s + 200 sau 0,6 s | **1,5 s** tổng thời gian lý tưởng; **2 HTTP requests**; trạng thái cuối `ReadyOnline`. |
| B: sau 5,0 s còn bao nhiêu trong deadline? | **7 s**. `Retry-After: 8` dài hơn thời gian còn lại; **không thử lại**, fallback. |
| B có cache hợp lệ còn hạn | `ReadyOffline`, nêu rõ là bản lưu; **không** nhận là online. |
| B không có cache hợp lệ | `Unavailable`, cho người dùng Thử lại sau. |
| C: attempt 1 | Bắt đầu **t=0**, timeout **t=5 s**. |
| C: backoff đầu và attempt 2 | Chờ **0,5 s**; attempt 2 bắt đầu **t=5,5 s**, timeout **t=10,5 s**. |
| C: backoff thứ hai và attempt 3 | Chờ **1,0 s**; attempt 3 bắt đầu **t=11,5 s**. |
| C: thời gian tối đa còn lại của attempt 3 | **0,5 s**, dừng ở **t≈12 s**, không chờ thêm đủ 5 s. |
| D: cache 23 giờ, schema còn hợp lệ | Có thể `ReadyOffline` theo TTL 24 giờ của bài. |
| D: cache 25 giờ | **Không** dùng làm `ReadyOffline`; `Unavailable` nếu mạng vẫn lỗi. |
| HTTP 200 nhưng JSON version 2 | **Không** ghi cache mới; fallback cũ nếu hợp lệ. |
| Timeout sau POST mua/nhận thưởng | `UnknownOutcome`, không kết luận chắc chắn thành công hoặc thất bại. |

**Giới hạn của phép tính:** các thời điểm trong bảng là **trường hợp giả định với jitter bằng 0 và scheduler lý tưởng**, không phải số đo trên Unity/Android/iOS. Trong player thực, coroutine tiếp tục ở frame kế tiếp, redirect/OS và phân phối thời gian có thể làm mốc `t≈12` sai khác. Các tình huống A–D là **ca độc lập**, không cộng dồn thời gian hoặc cache từ A sang B/C/D nếu đề không chỉ rõ.

### Phiếu báo cáo của một ca thử trên thiết bị đích

| Trường | Ghi gì |
| --- | --- |
| Build/thiết bị | Unity version, build ID, platform, OS, graphics API khi liên quan. |
| Endpoint | Tên logic của API, loại phương thức GET/POST; không ghi credentials. |
| Test case | `N1`–`N9`, trạng thái mạng, giả lập response và delay. |
| Kết quả | PASS/FAIL/CHƯA THỬ, trạng thái cuối, có cache hay không. |
| Time | Attempt durations, retry delays, elapsed tổng, có vượt deadline không. |
| HTTP/transport | Mã status, ConnectionError/DataProcessingError, `Retry-After`. |
| UI | Nội dung thông báo, Retry/Cancel hoạt động, offline label hiển thị đúng. |
| Correctness | Không có request gửi trùng ngoài policy, cache đúng version, không double-submit. |
| Lỗi | Bước tái hiện, screenshot UI/log **đã loại dữ liệu nhạy cảm** và người phụ trách sửa. |

## 12. Lỗi thường gặp khi thiết kế timeout và retry

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Loading quay mãi khi API mất phản hồi | Chỉ chờ coroutine/request mà không có timeout hoặc tổng deadline. | Có per-attempt timeout + deadline và fallback cuối. |
| Game Pause làm retry “đứng hình” | Dùng `WaitForSeconds`/`Time.time` phụ thuộc `timeScale`. | Dùng realtime/unscaled time cho mạng. |
| Wi-Fi báo có nhưng không mở được catalog | `Application.internetReachability` không chứng minh backend reachable. | Dựa trên kết quả request, mã lỗi và UI có khả năng retry. |
| HTTP 503 khiến server nhận hàng trăm GET | Retry vô hạn, không backoff/jitter hoặc nhiều panel gửi cùng lúc. | Giới hạn attempts, jitter, deduplicate và đặt ngân sách toàn client. |
| HTTP 429 vẫn retry sau 0,5 s | Bỏ qua `Retry-After`. | Phân tích header, tôn trọng khoảng chờ hoặc dừng nếu deadline không đủ. |
| HTTP 401 bị thử lại nhiều lần | Nhầm auth failure thành lỗi transport. | Chuyển sang quy trình xác thực/refresh token có giới hạn. |
| Server trả 200 nhưng UI hiện dữ liệu lỗi | Không validate schema/version/size trước khi dùng. | Validate trước cache/render; tách dữ liệu lỗi khỏi thành công HTTP. |
| Thay scene nhưng callback vẫn tạo object | Request owner sống lâu hơn UI, không abort/cancel, listener chưa unsubscribe. | Owner theo scene, hủy request/StopCoroutine và gỡ event. |
| Cache sai phiên bản vẫn hiển thị | Không kiểm tra `version`, TTL hoặc nguồn dữ liệu. | Schema/version/TTL validation và nhãn offline rõ ràng. |
| Thiết bị đổi giờ làm cache chưa bao giờ hết hạn | Chỉ tin `DateTime.UtcNow` trên máy người chơi. | Với dữ liệu nhạy cảm cần server-authoritative TTL; loại timestamp bất hợp lý. |
| Mua vật phẩm hai lần sau timeout | Tự động retry POST không có idempotency. | Stable operation ID, server dedupe và reconciliation; không gửi lại bừa. |
| Có retry nhưng người chơi vẫn bị lỗi sau 12 s | Backend down kéo dài, retry không thể tự sửa mọi outage. | Offline fallback, manual Retry và status page/telemetry nếu thích hợp. |
| Thấy FPS giảm khi load catalog | JSON parse, PlayerPrefs.Save, tạo UI lớn hoặc logging trên main thread. | Profile CPU/GC tại điểm xử lý response, giảm công việc render/parse, không đặt vào mỗi frame. |
| Editor ổn nhưng mobile timeout bất thường | Redirect, OS background, captive portal, transport/platform khác. | Đo trên device thật, ghi request timing và trạng thái ứng dụng. |

### Checklist trước khi đưa vào game

- **Timeout:** có ngân sách cho **từng attempt và toàn thao tác**, kể cả Pause và platform background không?
- **Retry:** chỉ áp với lỗi tạm thời và thao tác an toàn, có giới hạn/jitter/`Retry-After` không?
- **UI:** luôn có kết quả cuối sau deadline và một cách Retry/Back/Cancel phù hợp không?
- **Offline:** dữ liệu cache còn hạn, đã validate và có nhãn nguồn dữ liệu không? Có vô tình cấp quyền/tiền từ client cache không?
- **Lifecycle:** đóng panel/unload scene có hủy request đang chạy và tránh callback cũ không?
- **Ghi dữ liệu:** backend có idempotency key/receipt/status lookup hay đang nguy cơ double-submit?
- **Observability:** đã ghi attempts/elapsed/status/timeout/cache usage mà không log bí mật chưa?
- **Device:** đã test mạng yếu, mất kết nối, chuyển nền/foreground và deadline trên thiết bị đích chưa?

## 13. Câu hỏi tự kiểm tra

1. Vì sao `Application.internetReachability != NotReachable` không chứng minh được API đang hoạt động?
2. Khác biệt giữa timeout 5 giây cho từng request và deadline 12 giây của toàn thao tác?
3. Trong ví dụ tối đa 3 attempts, có bao nhiêu lần **retry**?
4. HTTP 503, 429, 401 và 404 khác nhau thế nào về quyết định retry GET?
5. Vì sao phải dùng backoff và jitter khi hàng nghìn người chơi cùng gặp lỗi?
6. Nếu server trả `Retry-After: 8` mà deadline chỉ còn 7 giây, nên làm gì?
7. Khi game Pause với `Time.timeScale=0`, coroutine đợi mạng nên dùng đồng hồ nào?
8. Sau khi đóng panel, vì sao phải `Abort` và `Dispose` request thay vì chỉ ẩn UI?
9. JSON trả HTTP 200 nhưng thiếu `levels`, có nên ghi đè cache trước đó không?
10. `ReadyOffline` khác `ReadyOnline` về quyền tin dữ liệu và thông điệp hiển thị?
11. Vì sao cache 24 giờ lưu trong PlayerPrefs không phù hợp xác nhận quyền sở hữu DLC hoặc coin?
12. Khi timeout sau POST mua vật phẩm, trạng thái đúng là Failed chắc chắn hay UnknownOutcome?
13. Một idempotency key được client tự tạo có ngăn double charge nếu server bỏ qua key không?
14. Một bài NUnit policy test có thay thế được thử nghiệm network switching trên điện thoại không?
15. Một GET có số lượt thử thấp nhưng response JSON rất lớn có thể gây vấn đề hiệu năng gì?

**Gợi ý đáp án:** (1) Chỉ là thông tin kết nối cục bộ. (2) Một request có thể timeout, nhưng nhiều lượt + backoff cần giới hạn tổng. (3) **2**. (4) 503/429 có thể retry có giới hạn, 429 tôn trọng `Retry-After`, 401/404 không retry cùng request. (5) Tránh retry storm và các client đồng loạt gửi lại. (6) Không gửi lượt tiếp; fallback/cảnh báo. (7) Realtime/unscaled. (8) Tránh request/callback sống sau consumer và giải phóng tài nguyên. (9) Không, validate trước cache. (10) Offline từ bản lưu có hạn/không chứng thực trạng thái server hiện tại. (11) Client có thể sửa, đồng hồ sai, không mã hóa. (12) **UnknownOutcome**. (13) Không; backend phải khử trùng trong transaction. (14) Không, cần player/OS thật. (15) Có thể tốn download memory, JSON parse và tạo UI, cần kiểm soát size/CPU.

## Kết luận

Thiết kế **timeout, retry và trạng thái không có mạng** trong Unity cần bắt đầu từ **hợp đồng của từng API** chứ không phải gắn cùng một vòng lặp retry vào mọi request. Với dữ liệu GET chỉ đọc, hãy đặt **timeout mỗi lần gửi, deadline toàn thao tác, retry có giới hạn cùng backoff/jitter**, tôn trọng `Retry-After` và phân biệt `ReadyOnline` với `ReadyOffline` từ cache đã kiểm tra. Với thao tác ghi như cloud save, phần thưởng hoặc thanh toán, một timeout có thể để lại **kết quả chưa biết**; chỉ idempotency và đối soát phía backend mới giúp xử lý an toàn. Cuối cùng, dùng NUnit để xác minh policy, kiểm tra UnityWebRequest/scene lifecycle trong player build và thử kết nối gián đoạn trên **thiết bị đích**. Khi đó game không treo ở màn tải, không lặp giao dịch nguy hiểm và vẫn cho người chơi một đường tiếp tục rõ ràng khi dịch vụ tạm thời không sẵn sàng.





