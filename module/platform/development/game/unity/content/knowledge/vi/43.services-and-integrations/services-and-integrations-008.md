# Xử lý callback, xác minh kết quả và thao tác lặp

## 1. Vì sao tích hợp dịch vụ chạy đúng một lần vẫn có thể sai?

Trong một game Unity, người chơi hoàn thành trận đấu, nhận phần thưởng, lưu cloud save và xem quảng cáo thưởng. Trên máy thử nghiệm với mạng ổn định, mọi thứ có vẻ hoạt động: gọi API, callback báo thành công, cập nhật UI và chuyển Scene. Nhưng khi người chơi mất mạng ngay lúc server đã nhận yêu cầu, callback có thể báo timeout; người chơi nhấn lại, hệ thống lại cộng thưởng **hai lần**. Ở một trường hợp khác, SDK gửi callback sau khi cửa hàng đã đóng, script cũ cố cập nhật một `GameObject` bị `Destroy`. Đôi khi callback nói “purchase finished” nhưng game tự cấp vật phẩm **trước khi chứng từ giao dịch được xác minh**.

Những lỗi này thường xảy ra vì ta nhập nhằng ba câu hỏi:

1. **Callback có đến hay không?** — Đây là tín hiệu từ API, SDK, coroutine hoặc transport.
2. **Kết quả có hợp lệ và được bên có thẩm quyền chấp nhận không?** — Cần kiểm tra response, quyền truy cập, receipt, trạng thái giao dịch và ràng buộc nghiệp vụ.
3. **Thao tác đã được thực hiện đúng một lần về mặt nghiệp vụ chưa?** — Cần idempotency, lưu trạng thái và cơ chế xử lý retry/duplicate có chủ sở hữu.

Bài thuộc chương **Dịch vụ và tích hợp** của module `GAME_UNITY`: phát triển và phát hành game bằng Unity, tổ chức Scene/GameObject/Prefab, lập trình C#/`MonoBehaviour`, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Tình huống gồm đăng nhập, bảng xếp hạng, cloud save, remote configuration, quảng cáo thưởng và giao dịch mua hàng trong ứng dụng. Các ví dụ không yêu cầu kết nối nhà cung cấp cụ thể; khi tích hợp SDK thật phải kiểm tra **hợp đồng callback, hỗ trợ nền tảng và phiên bản package**.

Sau bài học, bạn có thể:

1. Thiết kế **hợp đồng callback** với kết quả rõ ràng, chống callback lặp và callback đến sai thời điểm.
2. Tách **network success**, **response hợp lệ**, **server verification** và **business commit**.
3. Chuyển callback cần cập nhật UI về **Unity main thread**, quản lý vòng đời Scene và việc hủy request.
4. Dùng **idempotency key** theo thao tác logic, retry cùng key với exponential backoff/jitter và trạng thái **chưa rõ kết quả**.
5. Phòng cấp thưởng hai lần trong các luồng IAP, quảng cáo thưởng, thành tích hoặc phần thưởng trận.
6. Xây bài thử có timeout, packet duplication, mất kết nối, Scene unload và restart để xác minh kết quả bền vững.

## 2. Các loại callback trong một dự án Unity

Không phải callback nào cũng đến từ mạng. Hiểu nguồn callback giúp chọn owner và xử lý chính xác:

| Nguồn | Ví dụ | Nguy cơ cần xử lý |
| --- | --- | --- |
| **Unity lifecycle** | `Awake`, `OnEnable`, `OnDisable`, `OnDestroy` | Không phải phản hồi từ server; chỉ cho biết vòng đời Component/Scene. |
| **Coroutine / UnityWebRequest** | Kết thúc `SendWebRequest` hoặc timeout | HTTP response có thể đã được gửi tới server dù client nhận lỗi kết nối. |
| **SDK login/identity** | Callback đăng nhập thành công/thất bại | Token hết hạn, callback trễ, user switch, quyền bị thu hồi. |
| **Cloud save/leaderboards** | Upload/save result, submit score callback | Thao tác trùng, xung đột revision, thiếu xác minh server. |
| **In-app purchases (IAP)** | Purchase pending/completed/failed/restore | Giao dịch được chuyển lại sau restart, receipt chưa xác minh, cấp vật phẩm lặp. |
| **Rewarded ads** | Ad loaded, shown, closed, reward callback | Đóng quảng cáo không đồng nghĩa đủ điều kiện thưởng; callback lặp hoặc không tới. |
| **Remote Config** | Fetch complete, activated | Fetch thành công không bảo đảm dữ liệu đúng schema/phù hợp build. |
| **Cloud analytics / telemetry** | Flush/delivery callback | Gửi được không đồng nghĩa server lưu chắc chắn nếu hợp đồng không xác nhận; không nên chặn gameplay. |
| **Platform services** | Achievement/entitlement/session callback | Hệ điều hành thay tài khoản, app pause/resume, platform API khác nhau. |

**Một quy tắc chung:** callback chỉ là **một sự kiện thông báo**. Không được viết logic dựa trên giả định “một request sẽ luôn gọi đúng một callback thành công rồi không gọi nữa”, trừ khi SDK hợp đồng rõ và hệ của bạn vẫn có chiến lược khôi phục khi crash/restart.

## 3. Phân biệt transport, protocol, verification và commit

Một lời gọi tới dịch vụ thường có ít nhất bốn lớp:

```mermaid
flowchart TD
    UI[Người chơi nhấn thao tác] --> Op[Tạo logical operation ID]
    Op --> Send[Gửi request bằng SDK / HTTP]
    Send --> Transport{Transport đến được?}
    Transport -->|Không/timeout| Unknown[Không biết server đã xử lý chưa]
    Transport -->|Có| Parse[Kiểm tra status + schema + ID]
    Parse --> Valid{Response hợp lệ?}
    Valid -->|Không| Reject[Không cam kết thành công]
    Valid -->|Có| Verify[Xác minh quyền / receipt / phiên / điều kiện]
    Verify --> Committed{Server commit bền vững?}
    Committed -->|Có| Show[Đồng bộ state + UI xác nhận]
    Committed -->|Không/không rõ| Unknown
    Unknown --> Retry[Truy vấn trạng thái hoặc retry cùng key]
    Retry --> Send
```

| Lớp | Điều gì có thể đúng? | Điều gì chưa được chứng minh? |
| --- | --- | --- |
| **Transport** | Có HTTP 200 / SDK callback success | Nội dung response đủ field? Tài khoản và dữ liệu đúng? |
| **Protocol** | JSON đọc được, schema/version phù hợp, ID khớp request | Quyền sở hữu vật phẩm hoặc receipt có hợp lệ không? |
| **Verification** | Server tin cậy đã kiểm tra proof, user, amount và trạng thái | Đã **ghi nhận/fulfill** bền vững hay chỉ chấp thuận tạm thời? |
| **Commit** | Transaction/ledger/record đã được ghi bằng thao tác idempotent | Client đã nhận callback để hiển thị trạng thái mới chưa? |
| **Presentation** | UI hiển thị vật phẩm/điểm/thành tích đã xác nhận | Không phải bằng chứng độc lập cho quyền sở hữu hay thanh toán. |

### Bẫy “HTTP 200 = xong”

Server có thể trả 200 với `{"success":false}`, trạng thái `pending` hoặc bản lưu đã được cập nhật ở revision khác. Với HTTP 202 Accepted, server thường chỉ xác nhận **đã nhận để xử lý**, chưa nhất thiết commit. Với HTTP 409/412, yêu cầu có thể xung đột state; không nên tự động ghi đè cloud save chỉ để “hết lỗi”.

**Contract API** nên ghi rõ: HTTP status nào thể hiện commit; field nào trả `operationId`, `serverRevision`, `commitStatus`; cách query một operation chưa rõ kết quả; và response nào được phép retry.

## 4. Thiết kế một thao tác logic có định danh ổn định

Một nút “Lưu trận đấu” có thể dẫn đến **nhiều lần gửi request**, nhưng về nghiệp vụ nó phải là **một thao tác**. Hãy tạo `operationId` (hoặc `idempotencyKey`) **một lần khi thao tác bắt đầu** rồi dùng lại cho mọi lần retry.

```text
UserAction: Nhận thưởng trận #A872
  operationId: reward-match-A872-player-42
  attempt 1: POST -> server COMMIT -> response mất
  attempt 2: POST (CÙNG operationId) -> server trả lại kết quả đã commit
  result: tiền thưởng cộng một lần, client đồng bộ trạng thái
```

Trong thực tế, key cần được ràng buộc với **người chơi, loại thao tác và payload**. Với reward trận, key nên được sinh từ **server-owned match/reward event ID** hoặc định danh do hệ tin cậy quản lý; không lấy một chuỗi tự đặt từ client làm bằng chứng được nhận thưởng.

### Ba mức đảm bảo cần phân biệt

| Mức | Ý nghĩa | Cách đạt |
| --- | --- | --- |
| **At-most-once callback UI** | Trong một phiên component, callback kết thúc chỉ cập nhật UI một lần | Completion guard, generation/session check, dispatch main thread. |
| **At-least-once delivery** | Yêu cầu có thể được gửi lại cho tới khi có kết quả chắc chắn | Retry cùng operation ID, trạng thái Pending/Unknown, outbox bền vững nếu cần. |
| **Effectively-once business effect** | Dù nhận thao tác nhiều lần, server chỉ commit hiệu ứng một lần cho cùng định danh logic | Idempotency key + transactional ledger/unique constraint + replay result. |

Một TCP connection, coroutine hay `lock` ở client **không tự tạo đảm bảo exactly-once xuyên mạng**. Nếu server đã commit rồi response mất, client không biết kết quả nếu không có cách **truy vấn trạng thái hoặc retry idempotent**. Đây là lý do “callback đến một lần” và “đã trả thưởng đúng một lần” là hai vấn đề khác nhau.

## 5. Vòng đời một request: state machine tránh chuyển trạng thái sai

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Sending
    Sending --> Verifying: Có response đủ điều kiện kiểm tra
    Sending --> Unknown: Timeout / disconnect
    Sending --> Rejected: Lỗi xác định không được chấp nhận
    Verifying --> Committed: Server đã commit
    Verifying --> Rejected: Chứng từ / quyền / payload sai
    Verifying --> Unknown: Không có kết luận cuối
    Unknown --> Sending: Retry cùng ID hoặc query status
    Unknown --> Escalated: Hết retry budget, lưu trạng thái cần đồng bộ
    Committed --> [*]
    Rejected --> [*]
    Escalated --> [*]
```

| Trạng thái | Ý nghĩa | UI có thể hiển thị |
| --- | --- | --- |
| `Created` | Đã tạo logical operation ID, chưa gửi | “Đang chuẩn bị…” |
| `Sending` | Request đang đi | “Đang đồng bộ…” + nút không gửi operation mới trùng. |
| `Verifying` | Response đến, đang xác minh quyền và commit | “Đang xác nhận…”; không cộng tiền chính thức. |
| `Committed` | Server commit và trả kết quả tin cậy | Đồng bộ số dư/vật phẩm; thông báo thành công. |
| `Rejected` | Server xác nhận không hợp lệ hoặc xung đột không tự giải | Thông báo lỗi rõ, không âm thầm cấp thưởng. |
| `Unknown` | Không biết đã commit hay chưa vì timeout/đứt kết nối | “Chưa thể xác nhận, đang kiểm tra lại.” |
| `Escalated` | Hết retry tự động; còn record cần khôi phục/đối soát | Cho người chơi thử lại hoặc báo support với operation ID phù hợp. |

**Cancellation khác rollback.** Người chơi rời Scene khi request đang gửi **không có nghĩa server có thể hủy thao tác đã commit**. Hủy UI listener và hủy network transfer là hai hành động khác với undo business transaction. Trạng thái `Unknown` phải được quản lý bởi service có vòng đời dài hơn popup.

## 6. Callback có thể không ở Unity main thread

Nhiều API Unity gọi callback trên main thread, nhưng **không nên giả định mọi SDK/plugin đều làm vậy**. Một số native plugin, callback network hoặc Task continuation có thể chạy trên thread khác, tùy implementation và phiên bản.

Unity API như cập nhật `TMP_Text`, kích hoạt `GameObject`, gọi phần lớn `Transform` hay `SceneManager` phải thực hiện trên **Unity main thread**. Nếu callback chạy từ worker thread, hãy gửi dữ liệu **thuần managed** sang main thread rồi cập nhật UI tại một điểm điều phối.

### Ba quy tắc an toàn

1. **Biết hợp đồng SDK:** callback đã được marshal về Unity thread hay chưa? Nếu chưa biết, dùng dispatcher ở ranh giới tích hợp.
2. **Không chạm UnityEngine.Object trong worker callback:** hạn chế logic ở xác định dữ liệu, enqueue hành động và đồng bộ cần thiết.
3. **Không bắt callback sống cùng một panel:** UI có thể đóng trước khi request xong; service vẫn phải ghi nhận trạng thái nghiệp vụ.

### `UnityCallbackDispatcher.cs`

```csharp
using System;
using System.Collections.Concurrent;
using UnityEngine;

public sealed class UnityCallbackDispatcher : MonoBehaviour
{
    private static readonly ConcurrentQueue<Action> Pending =
        new ConcurrentQueue<Action>();

    private static UnityCallbackDispatcher instance;
    private const int MaxActionsPerFrame = 128;

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStaticState()
    {
        instance = null;
        while (Pending.TryDequeue(out _)) { }
    }

    private void Awake()
    {
        if (instance != null && instance != this)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public static void Post(Action action)
    {
        if (action != null)
            Pending.Enqueue(action);
    }

    private void Update()
    {
        int processed = 0;
        while (processed < MaxActionsPerFrame &&
               Pending.TryDequeue(out Action action))
        {
            try
            {
                action();
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
            }
            processed++;
        }
    }
}
```

**Thiết lập:** thêm một GameObject bootstrap có `UnityCallbackDispatcher` **trước khi kết nối dịch vụ**. Nó sống qua Scene nhờ `DontDestroyOnLoad`. Tránh tạo hai dispatcher do prefab xuất hiện ở nhiều Scene. Nếu không có instance active, queue vẫn nhận dữ liệu nhưng **không ai xử lý** — project phải bảo đảm bootstrap.

**Giới hạn production:** queue trong ví dụ có thể **tăng không giới hạn** nếu plugin gửi callback nhanh hơn khả năng xử lý. Với telemetry/frequent events, cần quy tắc backpressure, giới hạn số phần tử hoặc coalescing. Không được lặng lẽ bỏ một sự kiện tài chính đã commit; dữ liệu nghiệp vụ quan trọng phải được lưu/đối soát bằng server. Cơ chế reset static hỗ trợ các phiên Play Mode không domain reload nhưng phải bảo đảm không giữ callback từ phiên cũ.

## 7. UI chỉ xử lý callback còn thuộc phiên hiển thị hiện tại

Giả sử popup leaderboard mở, user bấm tải, sau đó đóng popup và mở lại khi callback của request cũ vừa đến. Nếu script cũ chỉ kiểm tra “callback success”, nó có thể ghi dữ liệu của trang/season cũ lên trang mới.

Giải pháp là **request generation/version**:

```csharp
using System;
using UnityEngine;

public struct UiQueryResult
{
    public bool Succeeded;
    public string Message;
}

public sealed class CallbackBoundPanel : MonoBehaviour
{
    private int generation;

    private void OnEnable() => generation++;
    private void OnDisable() => generation++;

    // SDK adapter nhận delegate này và có thể gọi từ thread khác.
    public Action<UiQueryResult> CreateCallback()
    {
        int requestGeneration = generation;

        return response =>
        {
            UnityCallbackDispatcher.Post(() =>
            {
                if (this == null || !isActiveAndEnabled ||
                    requestGeneration != generation)
                    return; // UI hiện tại không còn sở hữu request.

                if (response.Succeeded)
                    Debug.Log($"UI nhận kết quả: {response.Message}");
                else
                    Debug.LogWarning("Không tải được dữ liệu UI.");
            });
        };
    }
}
```

Đây là **mẫu lifecycle cho presentation**, không phải callback xử lý giao dịch tài chính. Với thanh toán, **service persistent** phải nhận và xử lý receipt ngay cả khi popup store đã đóng; UI chỉ đăng ký quan sát **trạng thái đã lưu**. Không hủy operation ledger chỉ vì `OnDisable` đã chạy.

### Chú ý generation và callback cũ

- `generation++` khi đóng/mở giúp phân biệt hai phiên UI, nhưng không phải ID bảo mật.
- Một callback đến chậm sẽ bị bỏ qua ở **UI**, trong khi trạng thái business vẫn nằm trong service/store.
- Với nhiều request song song trên cùng một panel, mỗi query nên có **query ID/filter hash** bên cạnh generation để tránh kết quả trang 1 đè trang 2.
- Nếu một request bị cancel, SDK có thể vẫn gửi callback hoàn tất. Hãy coi đó là tình huống hợp lệ cần xử lý, không giả định cancel đảm bảo callback sẽ không đến.

## 8. Chống gọi callback kết thúc hai lần trong một phiên

Ngay cả khi SDK gọi success và timeout gần như đồng thời, UI chỉ nên nhận **một lần kết thúc**. `Interlocked` cho phép completion gate được dùng từ các thread khác nhau mà không phải dựa vào `bool` không đồng bộ.

### `OneShotCompletion.cs`

```csharp
using System;
using System.Threading;

public sealed class OneShotCompletion<T>
{
    private readonly Action<T> callbackOnMainThread;
    private int delivered;

    public OneShotCompletion(Action<T> callback)
    {
        callbackOnMainThread = callback;
    }

    public bool TryComplete(T result)
    {
        if (Interlocked.CompareExchange(
                ref delivered, 1, 0) != 0)
            return false;

        UnityCallbackDispatcher.Post(
            () => callbackOnMainThread?.Invoke(result));
        return true;
    }
}
```

Mẫu này đảm bảo **at-most-once post** cho một instance `OneShotCompletion<T>` trong một phiên process. Nó **không đảm bảo callback UI cuối cùng đã chạy** nếu ứng dụng bị tắt hoặc dispatcher bị thiếu, và **không phải** cơ chế chống cấp vật phẩm trùng qua nhiều lần khởi động. Nó chỉ giảm lỗi **completion trùng trong cùng request lifetime**.

**Cẩn trọng:** “first callback wins” chỉ đúng khi các callback thuộc **cùng giai đoạn kết thúc**. Ví dụ SDK thanh toán có callback `Pending` rồi `Verified`, nếu gộp chúng thành một `OneShotCompletion` thì Pending có thể thắng và che mất kết quả sau. Các trạng thái tiến triển phải đi qua **state machine**, không ép tất cả sự kiện qua one-shot gate.

## 9. Tên sự kiện và mã trạng thái phải nói rõ ngữ nghĩa

Thiết kế API client dưới dạng `OnSuccess(bool)` rất dễ dẫn đến việc người gọi tự diễn giải. Một hợp đồng tốt phân tách:

| Sự kiện / trạng thái | Ý nghĩa | Tác động UI/nghiệp vụ |
| --- | --- | --- |
| `SdkInitialized` | SDK sẵn sàng, có thể gọi API | Bật nút login/store theo điều kiện; chưa có giao dịch. |
| `RequestAccepted` | Server nhận request hoặc đưa vào queue | Hiển thị Pending, chưa cấp thưởng. |
| `VerificationPending` | Chờ receipt/provider/server kiểm tra | Hiển thị đang xác minh, cho phép rời popup an toàn. |
| `Committed` | Backend đã ghi nhận giao dịch | Đồng bộ inventory/currency và thông báo. |
| `AlreadyCommitted` | Operation đã được ghi trước đó | Đọc kết quả cũ, **không cộng thêm**. |
| `Rejected` | Không đủ điều kiện, token/receipt không hợp lệ | Không cấp; thông báo phù hợp, tránh lộ dữ liệu nhạy cảm. |
| `Conflict` | Revision hoặc trạng thái nguồn khác request | Refetch/merge có kiểm soát; không retry ghi đè mù. |
| `Unknown` | Timeout/mất kết nối, chưa xác định commit | Query status/retry cùng key theo policy. |

Một response nên có **request ID / operation ID**, **server time/revision nếu cần**, **version schema** và **trạng thái cuối có ý nghĩa**. Không dùng riêng `Debug.Log("Success")` làm bằng chứng server đã lưu dữ liệu.

## 10. Retry: khi nào thử lại, khi nào dừng?

Retry là phép gửi lại **cùng thao tác logic**, không phải tạo giao dịch mới.

| Tình huống | Có thể retry tự động? | Điều kiện |
| --- | --- | --- |
| Network timeout / connection reset | Thường có, nhưng kết quả ban đầu là **Unknown** | Cùng idempotency key; nếu có API trạng thái, ưu tiên query. |
| HTTP 408 / 429 / 5xx | Thường có với giới hạn và tuân thủ rate limit | Backoff có jitter; tôn trọng `Retry-After` khi server cung cấp. |
| HTTP 400 do dữ liệu không hợp lệ | Không nên | Sửa payload/schema; retry nguyên dạng chỉ tạo thêm tải. |
| HTTP 401 | Không retry vô hạn | Làm mới đăng nhập/token an toàn một lần theo policy, rồi thử lại nếu hợp lệ. |
| HTTP 403 | Không tự retry | Quyền truy cập bị từ chối; hướng người dùng xử lý. |
| HTTP 409 / 412 cloud-save revision | Không ghi đè tự động | Refetch revision và merge/resolve conflict theo gameplay. |
| Receipt không hợp lệ | Không tự cấp thưởng | Xác minh nguồn và hướng dẫn support; không tin client flag. |
| Server trả `Pending` | Không coi đã hoàn thành | Poll status với giới hạn hoặc chờ notification theo provider contract. |

### Exponential backoff có jitter

Một ví dụ công thức:

```text
attempt 1: gửi ngay
attempt 2: đợi khoảng 0,5 giây + jitter
attempt 3: đợi khoảng 1,0 giây + jitter
attempt 4: đợi khoảng 2,0 giây + jitter

delay = min(cap, baseDelay * 2^(retryIndex - 1))
        + random(0, jitterLimit)
```

Nếu 10.000 máy cùng retry đúng tại 0,5/1/2 giây, server có thể chịu **retry storm**. Jitter giúp phân tán. Với HTTP 429, server có thể yêu cầu chờ lâu hơn; **không vượt rate limit hoặc bỏ qua Retry-After** chỉ để UI nhìn nhanh hơn.

### Retry budget

Chọn **số lần thử, tổng thời gian, thời hạn business và chính sách offline**. Một leaderboard chỉ cần báo thất bại có thể dừng sau 2–3 lần; một giao dịch IAP đang chờ xác minh có thể cần **khôi phục qua lần khởi động kế tiếp** bằng operation record bền vững. Không dùng coroutine chạy vô hạn và spam endpoint trong background.

## 11. Ví dụ C#: retry lưu cloud với cùng operation ID

Ví dụ sau là **client HTTP minh họa** cho một endpoint do game backend sở hữu. Hợp đồng giả định:

- `POST /v1/save` nhận JSON có `operationId`, `slot`, `baseRevision` và `jsonData`.
- Header `Idempotency-Key` cũng mang cùng `operationId`.
- Khi **server đã commit**, trả 2xx với JSON có `committed=true`, `operationId` giống request và `storedRevision`.
- Khi revision xung đột, trả `409` hoặc `412` để client refetch/resolve.
- Server lưu idempotency record cùng transaction ghi save và trả lại **cùng kết quả** cho retry trùng key. Client **không thể tự cung cấp đảm bảo này**.

Không đưa URL demo vào game phát hành nếu chưa có endpoint HTTPS, authentication, authorization và schema kiểm chứng. Đây **không phải SDK cloud-save chính thức**.

### `CloudSaveRetryClient.cs`

```csharp
using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

public enum CloudSaveOutcome
{
    Committed,
    Conflict,
    Rejected,
    Unknown,
    InvalidResponse,
    InvalidConfiguration
}

public struct CloudSaveResult
{
    public CloudSaveOutcome Outcome;
    public string OperationId;
    public int StoredRevision;
}

[Serializable]
public sealed class CloudSaveRequestDto
{
    public string operationId;
    public string slot;
    public int baseRevision;
    public string jsonData;
}

[Serializable]
public sealed class CloudSaveAckDto
{
    public bool committed;
    public string operationId;
    public int storedRevision;
}

public sealed class CloudSaveRetryClient : MonoBehaviour
{
    [SerializeField] private string httpsEndpoint;
    [SerializeField, Range(1, 6)] private int maxAttempts = 3;
    [SerializeField, Min(1)] private int timeoutSeconds = 12;
    [SerializeField, Min(0.1f)] private float baseDelaySeconds = 0.5f;
    [SerializeField, Min(0f)] private float maxJitterSeconds = 0.3f;

    public void Submit(
        string operationId,
        string slot,
        int baseRevision,
        string jsonData,
        Action<CloudSaveResult> completed)
    {
        if (!isActiveAndEnabled || string.IsNullOrWhiteSpace(operationId) ||
            string.IsNullOrWhiteSpace(slot) ||
            !Uri.TryCreate(httpsEndpoint, UriKind.Absolute, out Uri url) ||
            url.Scheme != Uri.UriSchemeHttps)
        {
            completed?.Invoke(new CloudSaveResult
            {
                OperationId = operationId,
                Outcome = CloudSaveOutcome.InvalidConfiguration
            });
            return;
        }

        var payload = new CloudSaveRequestDto
        {
            operationId = operationId,
            slot = slot,
            baseRevision = baseRevision,
            jsonData = jsonData ?? string.Empty
        };

        StartCoroutine(SendWithRetry(
            JsonUtility.ToJson(payload), operationId, completed));
    }

    private IEnumerator SendWithRetry(
        string payloadJson,
        string operationId,
        Action<CloudSaveResult> completed)
    {
        byte[] bytes = Encoding.UTF8.GetBytes(payloadJson);

        for (int attempt = 1; attempt <= maxAttempts; attempt++)
        {
            using (var request = new UnityWebRequest(
                httpsEndpoint, UnityWebRequest.kHttpVerbPOST))
            {
                request.uploadHandler = new UploadHandlerRaw(bytes);
                request.downloadHandler = new DownloadHandlerBuffer();
                request.timeout = timeoutSeconds;
                request.SetRequestHeader(
                    "Content-Type", "application/json");
                request.SetRequestHeader(
                    "Idempotency-Key", operationId);

                yield return request.SendWebRequest();

                long code = request.responseCode;
                bool httpOk =
                    request.result == UnityWebRequest.Result.Success &&
                    code >= 200 && code < 300;

                if (httpOk)
                {
                    CloudSaveAckDto ack = null;
                    try
                    {
                        ack = JsonUtility.FromJson<CloudSaveAckDto>(
                            request.downloadHandler.text);
                    }
                    catch (ArgumentException) { }

                    if (ack == null ||
                        ack.operationId != operationId ||
                        !ack.committed ||
                        ack.storedRevision < 0)
                    {
                        Complete(CloudSaveOutcome.InvalidResponse);
                        yield break;
                    }

                    completed?.Invoke(new CloudSaveResult
                    {
                        Outcome = CloudSaveOutcome.Committed,
                        OperationId = operationId,
                        StoredRevision = ack.storedRevision
                    });
                    yield break;
                }

                if (code == 409 || code == 412)
                {
                    Complete(CloudSaveOutcome.Conflict);
                    yield break;
                }

                bool transient =
                    request.result ==
                        UnityWebRequest.Result.ConnectionError ||
                    code == 408 || code == 429 ||
                    (code >= 500 && code <= 599);

                if (!transient)
                {
                    Complete(CloudSaveOutcome.Rejected);
                    yield break;
                }
            }

            if (attempt < maxAttempts)
            {
                float exponential = baseDelaySeconds *
                    Mathf.Pow(2f, attempt - 1);
                float backoff = Mathf.Min(exponential, 8f) +
                    UnityEngine.Random.Range(0f, maxJitterSeconds);
                yield return new WaitForSecondsRealtime(backoff);
            }
        }

        // Một response bị mất KHÔNG chứng minh server chưa commit.
        Complete(CloudSaveOutcome.Unknown);

        void Complete(CloudSaveOutcome outcome)
        {
            completed?.Invoke(new CloudSaveResult
            {
                Outcome = outcome,
                OperationId = operationId
            });
        }
    }
}
```

### Những điều mã chứng minh được

- `operationId` được truyền **từ caller**, không tạo mới trong mỗi lần gửi. Caller cần tạo một lần cho một logical save, giữ nguyên nếu muốn retry.
- `UnityWebRequest` trả `Result.Success` + HTTP 2xx **chưa được tin ngay**; còn kiểm tra JSON, `committed`, `operationId` và revision.
- 409/412 được xem là **xung đột**, không tự ghi đè save.
- Sau retry exhaustion, trả `Unknown` chứ không khẳng định “server chưa lưu”.
- `WaitForSecondsRealtime` khiến backoff không phụ thuộc `Time.timeScale`; đây là quyết định của ví dụ, không phải lúc nào game nên retry khi tạm dừng.

### Giới hạn cần xử lý trước khi dùng production

1. **Authentication/authorization** chưa được hiện thực ở mã demo: endpoint phải xác thực session, kiểm tra người dùng sở hữu slot, validate payload/size và dùng HTTPS với chính sách chứng chỉ an toàn. Không hardcode API secret trong Unity client.
2. **Retry-After** chưa được đọc: production phải tôn trọng header/rate-limit server và nên dùng full-jitter theo chính sách backend.
3. **Một request đang chạy có thể bị dừng khi Component/Scene bị hủy**. Đối với save cần bảo đảm, chủ sở hữu nên là persistent service và có **outbox durable** để khôi phục operation sau restart.
4. **Cloud save cùng slot cần serialize hoặc kiểm soát revision**: hai thao tác khác ID cùng ghi slot có thể đua nhau. Dùng optimistic concurrency (baseRevision/ETag) và resolve conflict.
5. **Không dùng lại cùng operationId cho payload khác**. Backend phải ràng buộc key với user + operation type + hash payload để phát hiện reuse sai.
6. `JsonUtility` hỗ trợ cấu trúc JSON giới hạn, không phù hợp mọi schema phức tạp; nếu contract lớn, chọn serializer an toàn phù hợp project/version.
7. Trong WebGL, header tự đặt như `Idempotency-Key` có thể cần cấu hình **CORS preflight** ở server; trên mobile phải thử tình huống app background/network switch.
8. Hàm `completed` ở ví dụ chạy trên Unity main thread **vì coroutine UnityWebRequest đang ở main-thread path**. Nếu thay bằng SDK callback background, phải dùng dispatcher đã giới thiệu.
9. Server cần **xác nhận commit bằng transaction**. Mã client chỉ kiểm tra phản hồi server, không xác minh được độ trung thực của backend hay chứng minh tự thân transaction đã bền vững.

## 12. Idempotency phải được thực thi trên server

Một client có thể chặn nút mua khi request đang gửi, nhưng **người dùng vẫn có thể thử lại sau restart**, nhận callback phục hồi từ store hoặc gửi nhiều request từ hai thiết bị. Chỉ một hệ có **trạng thái bền vững và kiểm tra nguyên tử** mới có thể chống commit trùng đáng tin cậy.

### Hợp đồng server gợi ý

```text
POST /v1/operations
Authorization: user session token
Idempotency-Key: stable-logical-operation-id

Server:
  1. Authenticate user; validate operation type + payload.
  2. Tìm (userId, operationType, operationId).
  3. Nếu đã Committed: trả lại stored result.
  4. Nếu Pending: trả Pending/status URI theo contract.
  5. Nếu chưa có: tạo/khóa record với unique constraint.
  6. Validate authoritative proof/business rules.
  7. Trong transaction phù hợp:
       ghi entitlement / currency / save revision
       ghi operation là Committed + stored result
  8. Trả kết quả; retry cùng key trả lại kết quả cũ.
```

**Đặc biệt đối với thưởng/tiền ảo:** backend phải chống **race condition** giữa hai request cùng key. “Check tồn tại rồi insert” không dùng transaction/unique constraint vẫn có thể cấp hai lần khi hai worker xử lý đồng thời.

### Chống dùng lại key sai

| Trường | Vì sao cần |
| --- | --- |
| Authenticated user ID | Client không tự chọn tài khoản hưởng lợi. |
| Operation type | Không được dùng ID save để đánh dấu đã mua hàng. |
| Logical operation ID | Xác định thao tác trùng. |
| Payload hash / request fingerprint | Cùng key nhưng payload khác phải bị từ chối, không ghi đè kết quả. |
| Provider transaction ID / event ID nếu có | Chống một receipt/provider event được dùng lại với key khác. |
| Commit status / stored result | Retry phải trả lại cùng outcome đã xác minh. |
| Expiry/retention policy | Đủ lâu cho retry, restore, chargeback/recovery theo nghiệp vụ; không xóa record quá sớm. |

Một idempotency key có thể ngẫu nhiên (GUID) cho thao tác lưu dữ liệu, nhưng với giao dịch có giá trị cần đối chiếu **transaction ID do provider/server cấp**. Chỉ dựa vào GUID do client tự sinh không chống được người gian lận gửi cùng receipt với **GUID mới**.

## 13. Thanh toán trong ứng dụng: callback mua không phải quyền sở hữu

Với Unity IAP hoặc SDK cửa hàng, quá trình mua có thể gồm: chọn sản phẩm, store UI, trạng thái pending/processed, receipt hoặc purchase token, xác minh, cấp entitlement rồi xác nhận hoàn tất theo **API và phiên bản IAP**. Không dựa vào tên callback cũ từ tài liệu phiên bản khác: API của Unity IAP và các store thay đổi theo package/platform.

```mermaid
sequenceDiagram
    participant U as Người chơi
    participant C as Unity client / IAP SDK
    participant P as Store provider
    participant B as Game backend
    U->>C: Mua vật phẩm
    C->>P: Bắt đầu purchase
    P-->>C: Purchase event / receipt / transaction token
    C->>B: Gửi proof + session (operation ID)
    B->>P: Xác minh theo provider contract
    P-->>B: Trạng thái transaction
    B->>B: Atomic grant + ledger dedupe
    B-->>C: Entitlement committed / already committed
    C->>C: Refresh inventory UI
    C->>P: Acknowledge/finish theo contract store khi an toàn
```

### Điểm rủi ro cần kiểm tra

1. **Store UI closed** không đồng nghĩa giao dịch bị hủy hay mua thành công.
2. **Client receipt/token không phải tín hiệu tự cấp thưởng**; server xác minh provider, sản phẩm, tài khoản, trạng thái, môi trường sandbox/production và trùng transaction.
3. Với **consumable**, mỗi provider transaction có thể cấp phần thưởng một lần, nhưng một người có thể mua nhiều giao dịch hợp lệ. Dedupe theo transaction ID, không khóa theo product ID để ngăn mọi lần mua thứ hai.
4. Với **non-consumable/subscription**, quyền sử dụng cần xét entitlement, expiry, renewal, refund/revocation và restore theo contract.
5. Khi callback lặp sau restore/restart, server trả `AlreadyCommitted`; client **không cộng thêm coin**.
6. **Thời điểm acknowledge/confirm pending purchase** phải dựa vào cơ chế store/IAP cụ thể và trạng thái fulfillment đã lưu bền vững. Xác nhận quá sớm có thể mất cơ hội phục hồi giao dịch nếu app crash; quá muộn có thể dẫn tới quy định store không được đáp ứng.
7. Không ghi log nguyên receipt, access token, thông tin thanh toán hay định danh nhạy cảm. Debug log nên dùng ID đã rút gọn/redacted.

### Điều gì nếu callback không bao giờ tới?

Khi người chơi khởi động lại game, hệ thống cần **restore/query transaction state** theo SDK và backend; UI hiển thị “Đang kiểm tra giao dịch” thay vì tự cộng tiền hoặc kết luận thất bại. Nếu provider đã thu tiền nhưng backend chưa cấp vật phẩm, cần đối soát trong server-side pending ledger/support flow.

**Không cố tự triển khai xác minh store bằng cách hardcode shared secrets trong ứng dụng Unity.** Khóa bí mật thuộc server hoặc hệ xác minh có kiểm soát.

## 14. Quảng cáo thưởng: on-close và on-reward không thể đánh đồng

Luồng quảng cáo thưởng thường có nhiều tín hiệu: `Loaded`, `Shown`, `Clicked`, `Closed`, `ShowFailed` và một event thể hiện người chơi đủ điều kiện thưởng theo **contract của provider**.

| Event | Điều có thể suy ra | Không được suy ra |
| --- | --- | --- |
| Ad loaded | Creative có thể sẵn sàng | Người chơi đã xem hoặc đủ điều kiện thưởng. |
| Ad shown | Nội dung bắt đầu hiển thị | Đã xem đủ thời gian hoặc đã hoàn thành. |
| Ad closed | UI quảng cáo đóng | Tự động được nhận reward. |
| Reward eligible | Provider/SDK báo đủ điều kiện theo contract | Backend đã commit thưởng một lần hay proof đủ mạnh cho chống gian lận. |
| Provider server-to-server verification (nếu hỗ trợ) | Backend nhận một event xác minh với dữ liệu/provider signature | Không được bỏ qua chống trùng/kiểm tra account, event ID, signature, expiry. |

### Thiết kế an toàn hơn

- Tạo **reward attempt/session ID** khi bắt đầu một lượt xem hợp lệ.
- UI nhận `Closed` để đóng overlay; **không grant currency ở đây**.
- Chỉ event thưởng hợp lệ được đưa vào pipeline verify; nếu provider hỗ trợ **server-side verification (SSV)**, backend kiểm tra signature/payload và xử lý idempotently.
- Nếu chỉ có **client-side reward callback**, đánh giá rủi ro gian lận và giới hạn loại/quy mô phần thưởng theo yêu cầu sản phẩm; đừng tuyên bố callback client là proof bảo mật mạnh.
- Gói thưởng được commit bởi nguồn có thẩm quyền, rồi client đồng bộ inventory/currency.
- Khi game bị tắt giữa quảng cáo hoặc mất mạng ngay sau reward, cho phép backend/pending attempt có cơ chế query/reconcile tùy provider.

**Không bắt buộc mọi mạng quảng cáo có SSV hoặc event semantics giống nhau.** Đọc contract của SDK/mediation adapter/version để xác định khi nào người chơi đủ điều kiện, có thể validate bằng cách nào và cách restore.

## 15. Login, cloud save và leaderboard: xác minh đúng loại kết quả

### Đăng nhập

“SDK login callback success” có thể nghĩa là client đã có một token tạm thời. Backend phải xác minh signature/issuer/audience/expiry theo loại token và provider, ánh xạ tới user nội bộ, kiểm tra account linking và session validity. Không chuyển token từ người dùng A sang kết quả cache của người dùng B sau khi logout/login.

### Cloud save

Một thao tác lưu dữ liệu thường cần:

- **Slot ID** và owner user.
- **Base revision / ETag** khi overwrite, tránh mất tiến trình của thiết bị khác.
- **Operation ID** cho retry cùng payload.
- **Commit result + new revision** để UI báo “Đã lưu”.
- **Conflict handling**: cho người chơi chọn/merge theo logic game; không tự động “last request wins” đối với dữ liệu quan trọng nếu chưa có policy.

Tình huống: điện thoại A và PC B đều sửa save revision 12. A lưu thành revision 13; B tiếp tục gửi với `baseRevision=12` phải nhận **Conflict** nếu server dùng optimistic concurrency. Retry B y nguyên nhiều lần không giúp; phải refetch và merge.

### Leaderboard/achievements

Với **high score**, server có thể áp `max(previousScore, newScore)` nếu thành tích chỉ tăng, giúp operation trở nên idempotent về giá trị; nhưng vẫn phải verify nguồn score/anti-cheat theo game. Với **cộng tiền thưởng theo trận**, phép `balance += 100` không idempotent nếu thiếu event ID/ledger. Không dùng cùng chiến lược cho hai loại nghiệp vụ.

## 16. Một callback đến trễ có thể phá state Scene như thế nào?

Một Scene loading gọi cloud profile; trong lúc đợi người chơi đổi tài khoản hoặc quay về menu. Callback của lần gọi cũ đến sau và gắn avatar/currency cũ vào Scene mới.

### Chống stale response theo ba tầng

| Tầng | Khóa xác minh | Tác dụng |
| --- | --- | --- |
| **UI session** | Panel generation + query ID | Không render dữ liệu lên view đã đóng hoặc view mới. |
| **Account session** | Authenticated user ID + session epoch | Không áp kết quả user cũ sau khi logout/login. |
| **Business operation** | Operation ID + server record | Không commit/cấp thưởng trùng qua Scene/restart. |

**Không thay các tầng này bằng một `bool isLoading`.** Một flag không phân biệt request A/B, user A/B hay một giao dịch đã commit trước đó.

### MonoBehaviour lifecycle

`OnDisable` phù hợp để unsubscribe UI events hoặc hủy coroutine presentation. Nhưng một **purchase entitlement verification** không nên phụ thuộc Store Popup sống bao lâu. Tách:

```text
AppServices (persistent)
  AuthenticationService
  Purchase/RewardOperationService
  CloudSaveOperationService
  Local durable operation record
  Event / state store

Scene UI (ephemeral)
  StorePopup
  CloudSaveIndicator
  LeaderboardPanel
```

UI vào Scene mới đọc **current state snapshot** từ service và subscribe updates. Khi UI bị Destroy, service tiếp tục đối soát, không tạo thêm grant.

## 17. Nút Retry và thao tác lặp do người chơi

Người dùng bấm liên tục vì nút không có phản hồi, mạng chậm hoặc popup hiện “Lỗi, thử lại”. Có hai loại “lặp”:

1. **Lặp kỹ thuật:** gửi lại **cùng thao tác** vì chưa biết kết quả.
2. **Lặp nghiệp vụ:** người dùng muốn thực hiện **một thao tác mới** (ví dụ mua thêm một gói vật phẩm khác).

Hai hành động này **không được dùng cùng rule ID**.

| Hành động | Operation ID | Vì sao |
| --- | --- | --- |
| Retry cloud save chưa rõ trạng thái | **Giữ nguyên** | Server có thể đã commit lượt đầu. |
| Retry verify một store receipt | **Giữ nguyên transaction/provider identity** | Receipt cũ chỉ nên fulfill một lần. |
| Người chơi bấm “Mua thêm” sau khi giao dịch cũ hoàn tất | **Transaction mới** | Đây là ý định mua mới hợp lệ. |
| Người chơi đạt một achievement đã ghi | Dùng achievement/event identity và policy server | Không cộng reward lại nếu event cũ bị gửi trùng. |
| User bấm tải trang 2 leaderboard sau trang 1 | Query ID mới, session UI chung | Không để callback trang 1 ghi đè trang 2. |

### UX để tránh request storm

- Hiển thị ngay `Pending`, vô hiệu hóa nút **gửi mới cùng operation** khi đã có request đang chạy.
- Cho Retry ở `Unknown` nhưng **không tự tạo operation ID mới**.
- Dùng timeout đủ dài và message rõ; đừng hiển thị “Thất bại” khi commit chưa rõ.
- Khi người dùng đóng popup, service tiếp tục xử lý hoặc lưu pending state đúng hợp đồng.
- Với thao tác thực sự mới, yêu cầu hành động chủ động và xác nhận nếu có chi phí thật.

## 18. Mất mạng, background và restart: cần cơ chế khôi phục

Một retry coroutine chỉ sống trong process. Trên Android/iOS, OS có thể suspend/kill app mà không gọi hết mọi callback. Nếu operation có giá trị, **không đặt toàn bộ trạng thái trong một `MonoBehaviour` Scene**.

### Durable outbox ở mức thiết kế

```text
OperationRecord
  operationId
  authenticatedUserId
  operationType
  payloadFingerprint / receipt reference
  createdAt + lastAttemptAt
  lastKnownState: Pending / Unknown / Committed / Rejected
  retryAfter / nextAttemptAt

Startup / Reconnect:
  Load pending operation records
  Re-establish authenticated session
  Query backend status by operationId
  Retry safely under policy if still unknown
  On committed: refresh server state, clear pending record
```

**Không lưu receipt/token nhạy cảm trong PlayerPrefs plaintext** như một “outbox bảo mật”. Cách lưu, encryption-at-rest, thời hạn và quyền truy cập cần theo yêu cầu platform/backend; khi có thể chỉ lưu **reference/operation ID không nhạy cảm** rồi query server. Cũng không xem mã hóa trên client là thay thế xác thực server.

### Các trường hợp phải phân biệt

- **Mất mạng trước khi gửi:** có thể chưa xảy ra effect, nhưng nếu đã mở kết nối thì vẫn cần contract để biết.
- **Server commit rồi response mất:** client nhận timeout, phải query/retry cùng ID.
- **Client nhận success rồi crash trước khi update UI:** lần mở tiếp theo đọc state đã commit từ backend; không grant lại.
- **Logout giữa request:** service không áp response lên user mới; server xác thực owner độc lập.
- **App background lâu:** tránh retry storm khi resume, tôn trọng token expiry và network connectivity.

## 19. Logging, telemetry và bảo mật khi xử lý callback

Không thể sửa lỗi callback lặp nếu mọi log chỉ là “success/failed”. Một record chẩn đoán nên chứa:

| Trường | Giá trị phục vụ điều tra |
| --- | --- |
| Operation type | `purchase_verify`, `cloud_save`, `leaderboard_submit`. |
| Logical operation ID (redacted/hash khi cần) | Nối các attempt thành cùng thao tác. |
| Attempt number | Xem retry storm và backoff. |
| SDK/provider + version | Biết contract callback nào đang chạy. |
| Response class | Timeout, auth failure, transient, conflict, committed. |
| State transition | `Sending → Unknown → Committed`. |
| Scene/session epoch | Phát hiện callback stale UI/session. |
| Duration/retry delay | Phân tích trải nghiệm người dùng. |
| Final server revision/transaction reference có kiểm soát | Đối soát một lần commit, tránh log receipt nguyên văn. |

### Bảo vệ dữ liệu

Không log access token, refresh token, receipt payload, payment/card details, toàn bộ cloud save của người chơi hay thông tin nhận dạng không cần thiết. Khi server trả lỗi, không đổ toàn bộ response body nhạy cảm vào `Debug.LogError` của bản phát hành. Telemetry có **chính sách lưu trữ, quyền truy cập, retention và privacy** phù hợp.

### Metrics nên theo dõi

- `callback_delay_ms`: thời gian từ request đến callback.
- `duplicate_callback_count`: số callback trùng thuộc cùng request lifetime.
- `unknown_outcome_count` và `recovered_after_restart_count`.
- `verification_rejected_count` theo loại lý do (không lưu proof).
- `retry_attempts_per_operation` và tỉ lệ HTTP 429/5xx.
- `idempotency_replay_count` ở backend: số lần trả kết quả commit cũ.
- `grant_duplicate_prevented_count` (server ledger), không dựa vào client.
- `stale_ui_callback_ignored_count`, phân loại theo Scene/session.

Lưu ý **sự kiện duplicate không tự là bug**: ở hệ at-least-once, việc nhận lại có thể là hành vi đúng. Bug là **effect bị thực thi trùng**, không phải chỉ một request được thử nhiều lần.

## 20. Quy trình A/B thử nghiệm thao tác lặp

Trong Scene `ServicesIntegrationLab`, có thể tạo một backend giả ở môi trường kiểm thử với ba endpoint: `POST /save`, `GET /operations/{id}` và một endpoint xác minh giả lập (không xử lý tiền thật). Mục tiêu là **kiểm thử client state machine và idempotency contract**, không mô phỏng phương thức thanh toán của store sản xuất.

### Thiết kế thử nghiệm

| Biến thể | Hành vi client | Kết quả mong đợi |
| --- | --- | --- |
| A — Không idempotency | Mỗi retry tạo ID mới | Có nguy cơ tạo nhiều commit; dùng như **negative test cô lập**. |
| B — Giữ một operation ID | Retry 3 lần cùng ID | Server commit một lần, trả kết quả cũ cho duplicate. |
| C — B + Unknown reconciliation | Sau timeout query status | UI phân biệt chưa rõ kết quả, không cộng trùng. |
| D — C + restart recovery | Đóng app sau khi server commit nhưng trước UI success | Khi chạy lại, truy vấn record cũ, hiển thị kết quả chính xác. |

**Không chạy negative test trên tiền thật, tài khoản phát hành hoặc inventory sản xuất.** Dùng sandbox/mock backend và test accounts để tránh gây tác động tài chính/điều chỉnh số dư không thể thu hồi.

### Các thông số phải giữ

Giữ cùng payload, user giả, backend state ban đầu, build, Scene và network simulator. Chỉ thay một cơ chế: ID reuse, retry policy hoặc recovery. Ghi số lượt **request đã gửi**, số **response nhận được**, số **transaction commit**, UI state, thời gian hồi phục và log.

## 21. Ma trận QA callback, verification và idempotency

| Mã | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| S01 | Callback thành công đúng một lần | Kết quả hợp lệ, UI cập nhật đúng, không double grant. |
| S02 | Cùng một completion callback được gọi 2 lần | UI completion guard phát một lần; backend effect không trùng. |
| S03 | Callback đến từ worker thread | Không gọi UnityEngine API ngoài main thread; dispatcher xử lý. |
| S04 | Popup bị Disable/Destroy trước callback | Không cập nhật view stale; service vẫn ghi business outcome. |
| S05 | Popup đóng rồi mở lại khi request cũ chưa xong | Generation/query ID ngăn kết quả cũ đè kết quả mới. |
| S06 | Scene unload khi cloud save đang gửi | Owner policy xử lý Pending/Unknown, không ngầm mất durable operation. |
| S07 | Logout user A, login user B, callback A đến | Không gán inventory/leaderboard/save của A cho B. |
| S08 | HTTP 200 nhưng `committed=false` | Không gọi Committed, không cộng tiền. |
| S09 | HTTP 200 JSON sai schema/operationId | Protocol error, không áp payload không hợp lệ. |
| S10 | HTTP timeout sau server đã commit | Retry/query cùng key trả kết quả cũ; chỉ một commit. |
| S11 | Hai request cùng operationId đến đồng thời | Unique transaction/ledger chặn cấp thưởng trùng. |
| S12 | Cùng key nhưng khác payload/user | Backend từ chối, không tái sử dụng record sai. |
| S13 | HTTP 429 có `Retry-After` | Client tôn trọng thời điểm server yêu cầu, không retry storm. |
| S14 | HTTP 401/403 | Auth policy đúng, không retry vô hạn hoặc rò token. |
| S15 | Cloud save baseRevision cũ | 409/412 Conflict; không ghi đè tiến trình mới. |
| S16 | IAP callback restore/duplicate transaction | Backend xác minh provider và trả AlreadyCommitted, không double grant. |
| S17 | IAP receipt bất hợp lệ/sai account | Bị từ chối, không cấp entitlement. |
| S18 | Rewarded ad closed trước khi đủ điều kiện | Không cấp thưởng từ sự kiện close. |
| S19 | Reward event lặp hoặc SSV đến muộn | Dedupe theo provider event/transaction, cập nhật state đúng. |
| S20 | App kill sau commit nhưng trước response | Startup recovery lấy trạng thái server, không tạo operation mới. |
| S21 | Network switch/mobile background/resume | Không spam retry, Pending tồn tại đúng, login được làm mới khi cần. |
| S22 | Backend unavailable kéo dài | Retry bounded, UI Unknown/Escalated rõ ràng, có cách hỗ trợ. |
| S23 | Hai cloud saves cùng slot song song | Revision/ordering policy rõ, không mất update âm thầm. |
| S24 | Dispatcher nhận 1.000 callback trong một frame | Không treo main thread, queue/backpressure/critical events policy rõ. |
| S25 | Android/iOS/WebGL/desktop Player build | Callback thread/lifecycle, CORS, auth và timeouts đúng theo platform. |
| S26 | Analytics delivery mất hoặc retry | Dữ liệu phụ không khóa gameplay; không lộ thông tin cá nhân. |

Mỗi ca ghi **SDK/package version, Unity version, backend version, operationId đã rút gọn, attempt count, HTTP/SDK status, commit count, state transitions, Scene/user session và kết quả thực tế**. Test có thiếu SDK/provider sandbox phải ghi `N/A` có lý do. Không suy PASS chỉ vì xuất hiện một log “success”.

## 22. Bài tập: xác minh thưởng sau trận và retry khi timeout

**Bối cảnh giả định:** người chơi nhận **250 coin** khi thắng trận có `matchId = M-904`. Server authoritative đã xác nhận chiến thắng và sinh một `rewardEventId = R-904-P17` cho người chơi P17. Client sẽ gửi yêu cầu hiển thị/đồng bộ phần thưởng; server thực hiện ledger grant và phản hồi. Mỗi request truyền cùng `operationId = R-904-P17`.

Trong lần thử:

1. **Attempt 1** được gửi lúc `t = 0 s`. Server commit thêm **250 coin** tại `t = 0,15 s`, nhưng response bị mất do network reset.
2. Client nhận timeout ở `t = 1,00 s`, chuyển trạng thái **Unknown**.
3. **Attempt 2** gửi lại cùng ID lúc `t = 1,70 s`. Server thấy ledger `R-904-P17` đã `Committed` nên trả **stored result**, không cộng coin.
4. Client nhận response hợp lệ lúc `t = 1,90 s` rồi cập nhật UI theo số dư từ server.
5. Sau restart, provider/SDK mô phỏng **callback trùng** cho event `R-904-P17`. Backend vẫn trả `AlreadyCommitted`.

Để tính toán rõ, giả sử số dư ban đầu là **1.200 coin**; không có hoạt động cộng/trừ khác trong khoảng trên. Các con số là **dữ liệu bài tập**, không phải hành vi cố định của bất kỳ store/SDK Unity nào.

### Yêu cầu

1. Vẽ state transitions từ `Created` tới `Committed`, chỉ ra trạng thái tại `t = 1,00 s`.
2. Tính số dư sau attempt 1 commit, sau attempt 2 và sau callback trùng hậu restart. Vì sao không được cộng 250 coin ở mỗi callback?
3. Nếu attempt 2 dùng một `operationId` mới, server có thể bị gì nếu không dedupe bằng `rewardEventId` authoritative?
4. Phân biệt `OnPurchaseComplete` hoặc `OnAdClosed` với kết quả `RewardCommitted` trong một hệ có giá trị.
5. Nếu UI của trận M-904 đã bị Destroy trước `t = 1,90 s`, tầng nào còn phải giữ kết quả, và tầng nào được bỏ qua callback stale?
6. Nếu HTTP 200 trả `operationId = R-OTHER` thay vì `R-904-P17`, client cần xử lý ra sao?
7. Viết chính sách retry cho HTTP 408, 429 có Retry-After, 401, 409 và malformed JSON. Trường hợp nào nên giữ Unknown?
8. Đề xuất tối thiểu sáu ca regression gồm server commit rồi mất response, concurrent duplicate, restart, account switch, Scene unload và mobile background.

### Tự đối chiếu

- Sau commit ở attempt 1: `1.200 + 250 = 1.450 coin`. Attempt 2 và callback hậu restart **không cộng thêm**; số dư đúng vẫn **1.450**.
- Ở `t = 1,00 s`, client chưa biết server đã commit; trạng thái phía client phải là **Unknown**, không phải Failed chắc chắn. Lần gửi sau dùng **cùng operationId**.
- Nếu dùng operation ID mới và backend chỉ dedupe theo key mới, có nguy cơ cộng **250 coin thêm lần nữa**. Backend cần nhận **server-owned rewardEventId** như identity có unique constraint.
- HTTP 200 với operationId không khớp **không được** tin là commit của thao tác hiện tại; phải báo invalid response và đối soát.
- UI đã bị Destroy không được tự ghi; persistent service/backend ledger vẫn giữ business result. Sau khi vào Scene mới, giao diện đọc lại trạng thái từ service.
- Retryable transport/5xx thường giữ Unknown cho tới khi query được; 401 cần auth refresh policy; 409 là conflict có nghĩa, không tự ghi đè; JSON sai schema không được báo Committed.

## 23. Bài học rút ra từ một kịch bản cloud save nhiều thiết bị

Giả sử tài khoản chơi ở điện thoại và PC. Cả hai tải **revision 20**. Điện thoại lưu thay đổi thành **revision 21**. PC vẫn gửi save với `baseRevision=20`:

| Cách xử lý | Hậu quả |
| --- | --- |
| Cho PC ghi đè thẳng lên revision 21 | Có thể làm mất tiến trình mới của điện thoại. |
| Retry PC 10 lần với payload cũ | Không giải quyết xung đột và tạo tải lên server. |
| Gửi PC với operation ID mới mỗi lần | Không giải quyết stale baseRevision, khó theo dõi thao tác. |
| Trả Conflict, refetch revision 21 rồi merge theo policy | Người chơi hoặc game quyết định cách hợp nhất, không mất update âm thầm. |

**Idempotency không thay thế concurrency control.** Idempotency đảm bảo một thao tác logic không được áp nhiều lần; revision/ETag đảm bảo hai thao tác **khác nhau** không vô tình đè lên dữ liệu của nhau. Hai cơ chế xử lý **hai loại lỗi độc lập**, cần dùng kết hợp cho save quan trọng.

## 24. Các hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Callback success nghĩa là đã cấp thưởng thành công.” | Cần validation + server verification + durable commit. |
| “Một nút chỉ cho bấm một lần là đủ chống cộng trùng.” | Duplicate từ retry/restart/hai thiết bị vẫn có thể xảy ra. |
| “Timeout là server đã thất bại.” | Timeout nghĩa là kết quả chưa rõ; server có thể đã commit. |
| “Retry thì tạo GUID mới cho sạch.” | Retry cùng logical operation phải dùng cùng ID. |
| “Có operation ID client là chống gian lận.” | Server cần xác thực user, event/receipt/provider identity và giao dịch nguyên tử. |
| “Callback SDK luôn ở main thread Unity.” | Tùy SDK/platform; xác minh contract hoặc dispatch. |
| “OnDisable hủy luôn thao tác server.” | Nó hủy vòng đời UI, không đảo ngược server commit. |
| “HTTP 200 là business success.” | Cần parse schema, state, ID và xác minh contract. |
| “Bấm lại save 10 lần khi 409 sẽ thành công.” | Revision conflict cần giải quyết, không brute-force. |
| “Đóng rewarded ad nghĩa là đã đủ điều kiện.” | Chỉ dùng reward eligibility event theo contract, có server verification nếu hỗ trợ. |
| “Mua cùng product ID lần hai là duplicate.” | Hai transaction mua hợp lệ khác nhau vẫn cần được fulfill. |
| “Exactly-once callback là exactly-once business effect.” | Chống trùng UI và commit ledger là hai tầng khác nhau. |
| “Log receipt và token để debug cho dễ.” | Dữ liệu nhạy cảm phải được bảo vệ, redacted hoặc không log. |

## 25. Checklist bàn giao tích hợp SDK

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Callback của SDK có contract rõ không? | Biết thread, thứ tự, duplicate, pending và cancel semantics. |
| Có state machine cho thao tác quan trọng không? | Created/Sending/Unknown/Verified/Committed/Rejected rõ. |
| Transport success và business commit đã tách chưa? | HTTP/SDK status, schema, quyền và commit đều được kiểm tra. |
| Logical operation ID có giữ qua retry không? | Cùng ID, cùng fingerprint, cùng owner; không tạo ID mới mỗi attempt. |
| Server có transactional idempotency không? | Unique ledger và replay stored result, chống concurrent duplicate. |
| Có query/restore khi Unknown và restart không? | Pending record bền vững hoặc provider recovery theo yêu cầu. |
| UI callback có main-thread và generation guard không? | Không truy Unity API ngoài main, không ghi UI sau Scene unload. |
| User/account switch có cô lập session không? | Không lấy kết quả user cũ áp cho user mới. |
| Retry budget có backoff/jitter/rate limit không? | Không retry storm, không retry sai với 400/409/403. |
| IAP/reward có xác minh theo provider không? | Không cấp từ client boolean/on-close, xử lý restore và duplicate. |
| Cloud save có revision conflict policy không? | Không mất dữ liệu khi hai máy lưu đồng thời. |
| Logs/telemetry có tránh lộ proof/token không? | Chỉ lưu metadata cần thiết và có quyền truy cập/retention. |
| Đã kiểm thử timeout, mất gói, background và restart trên Player chưa? | Có QA matrix, trace và commit count từ backend. |

**Ghi nhớ:** một tích hợp Unity đáng tin cậy cần hiểu rằng **callback không phải bằng chứng nghiệp vụ**. Hãy đưa callback về đúng thread, chỉ cập nhật UI còn hiệu lực, phân loại trạng thái rõ ràng và giữ **một operation ID qua mọi retry**. Những phần thưởng, giao dịch hoặc dữ liệu quan trọng phải được **server xác minh và commit idempotently**; còn trường hợp timeout cần được xem là **chưa rõ kết quả** cho đến khi đối soát. Khi có lifecycle ownership, backoff hợp lý và phép thử callback đến muộn/trùng, dịch vụ có thể vận hành ổn định ngay cả khi người chơi chuyển Scene, đổi thiết bị hoặc gặp mạng không đáng tin cậy.
