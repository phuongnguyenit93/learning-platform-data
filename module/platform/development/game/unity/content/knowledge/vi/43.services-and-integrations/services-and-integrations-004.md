# Tích hợp thành tích, bảng xếp hạng và dịch vụ nền tảng trong Unity

Trong game Unity, sau khi người chơi hạ boss, hệ tiến trình lưu cột mốc “Hoàn thành màn đầu”. Nhóm muốn đồng thời trao một **achievement**, ghi **điểm xếp hạng** và cho người chơi xem hồ sơ từ hệ Steam, Google Play Games hoặc Apple Game Center. Ở Editor, hành động có vẻ chỉ cần một lệnh gọi SDK. Trong Player thực, kết nối có thể mất ngay lúc gửi, tài khoản chưa đăng nhập, callback về sau khi scene đã unload, hoặc bảng xếp hạng nhận số điểm do client bị chỉnh sửa.

Bài thuộc chương **Dịch vụ và tích hợp** của module **GAME_UNITY**, gắn với việc phát triển/phát hành game Unity sử dụng scene, GameObject/prefab, C#/MonoBehaviour, physics, đồ họa, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **phân tách gameplay với dịch vụ bên ngoài**, xác định nguồn dữ liệu đáng tin, quản lý trạng thái bất đồng bộ và kiểm chứng từng nền tảng trước khi phát hành.

> **Giới hạn phiên bản:** Steamworks/Steamworks.NET, Unity Gaming Services, Apple Game Center, Google Play Games Services và SDK console thay đổi theo package, build target và chính sách dịch vụ. C# trong bài thiết kế **interface độc lập provider**; không giả định các SDK có tên hàm, mô hình tài khoản hoặc khả năng pagination giống nhau. Khi viết adapter thật phải tham chiếu tài liệu đúng phiên bản, môi trường test và giấy phép.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **achievement**, **leaderboard**, **identity/authentication**, **overlay**, **cloud save** và **backend**.
2. Xác định nơi nào giữ **game progress chính thức** và điều kiện ghi thành tích/điểm.
3. Tạo danh mục **game key → provider ID** ổn định, có cấu hình test/production.
4. Cách ly SDK bằng **provider adapter** và sử dụng mock trong Editor.
5. Quản lý trạng thái khởi tạo, signed-out, offline, retry, rate limit và bị từ chối.
6. Dùng **operation ID/idempotency** để hạn chế ghi trùng khi mất response.
7. Thiết kế leaderboard **higher/lower is better**, best-of, season và bảng global/friends.
8. Giải thích vì sao **leaderboard cạnh tranh không nên tin score từ client**.
9. Tổ chức UI async mà không làm chậm frame hoặc cập nhật panel bị hủy.
10. Kiểm thử qua tài khoản sandbox/staging và Player build trên platform thật.

## 2. Phân biệt các thành phần hệ thống

| Thành phần | Nhiệm vụ chính | Không tự bảo đảm |
| --- | --- | --- |
| **Gameplay Progress** | Level đã qua, quest, checkpoint, điều kiện thắng | Không tự đồng bộ giữa tài khoản |
| **Achievement** | Ghi nhận cột mốc đã đạt trên tài khoản | Không thay thế save game |
| **Leaderboard** | Lưu, sắp xếp và đọc kết quả | Không xác nhận gameplay hợp lệ nếu client tự gửi |
| **Authentication/Identity** | Xác định tài khoản và quyền gọi dịch vụ | Không chứng minh điểm/chiến thắng là thật |
| **Platform Overlay** | Hiển thị thành tích, bảng xếp hạng, bạn bè theo SDK | Không bảo đảm có trên mọi thiết bị/mode |
| **Cloud Save** | Đồng bộ file/trạng thái người chơi | Không tự giải quyết conflict hai thiết bị |
| **Backend Authoritative** | Xác minh run, tính điểm và bảo vệ bảng xếp hạng | Không tự thực hiện Unity gameplay/visual UI |
| **Telemetry** | Đo tỷ lệ thành công, lỗi, độ trễ, số request | Không thay nguồn xác nhận giao dịch |

**Tách hai nguồn sự thật:** game lưu `level01Completed = true` vào tiến trình; platform achievement `first_level_clear` có thể chưa được đồng bộ vì offline. Khi mạng trở lại, service gửi sự kiện pending. Nếu dùng trạng thái achievement của SDK làm nguồn duy nhất để mở Level02, người chơi sẽ bị chặn bởi mất mạng dù đã thắng hợp lệ.

## 3. Chọn stack theo nền tảng và bài toán

| Provider/hệ sinh thái | Điểm xuất phát hợp lý | Điều cần xác minh trên SDK thực |
| --- | --- | --- |
| **Steamworks** (ví dụ Steamworks.NET wrapper) | Game PC phân phối qua Steam | Steam client, App ID, publish achievement/stat/leaderboard, account test, callback lifecycle |
| **Google Play Games Services** | Achievement/leaderboard cho Android và tài khoản tương ứng | Signing/package identity, Play Console, testers, plugin version, auth/consent |
| **Apple Game Center** | Achievement/leaderboard cho iOS/iPadOS | App Store Connect, capabilities/entitlements, sandbox/TestFlight và player login |
| **Unity Gaming Services (UGS)** | Leaderboards/Authentication trong project đa nền tảng có dịch vụ Unity | Project/environment, sign-in policy, SDK và target support, quota và data policy |
| **Backend riêng** | Ranking chung PC/mobile, luật xác minh riêng, competitive rewards | Auth, chống gian lận, database, API, rate limits, hosting |
| **Console platform services** | Trophies/achievements theo nền tảng console | Devkit, quyền SDK, certification, account, hợp đồng |
| **Giải pháp bên thứ ba khác** | Cross-platform/social feature đặc thù | License, compliance, server operation, chi phí và khả năng migrate |

**Không có một danh sách “có hỗ trợ mọi nền tảng” đáng tin nếu thiếu phiên bản và phép thử.** Cần test từ build thật: đăng nhập được, mở achievement, nộp điểm, đọc rank, offline/reconnect, overlay và tài nguyên theo vòng đời.

### Khi muốn một leaderboard chung

Tài khoản Steam, Game Center và Play Games không mặc nhiên là cùng một người. Muốn ranking xuyên nền tảng phải có **game identity có xác thực, chính sách account linking** và một nguồn xếp hạng chung được chấp nhận, thường là backend hoặc dịch vụ phù hợp. Không hợp nhất bằng nickname; tên hiển thị có thể trùng, đổi hoặc bị giả mạo.

## 4. Tổ chức theo tầng và quyền sở hữu

~~~mermaid
flowchart TD
    A[Gameplay / Level / GameProgress] --> B[Progression Rules]
    B --> C[PlatformProgressService]
    C --> D[Catalog key → provider ID]
    C --> E[Pending operations / retry policy]
    D --> F[Provider Adapter]
    E --> F
    F --> G[Platform SDK / backend]
    H[Leaderboard UI] --> C
    I[Auth / account session] --> F
    C --> J[Local save / telemetry trạng thái]
~~~

- **Gameplay** chỉ gửi sự kiện `LevelCompleted` hoặc `RunFinalized` đã xác nhận, không biết Steam/Game Center.
- **Rules/Progression** quyết định cột mốc và kiểu score. UI thắng trận không phải nơi quyết định unlock.
- **PlatformProgressService** quản lý pending operation, mapping, điều kiện đủ sẵn sàng, retry và trạng thái đồng bộ.
- **Provider adapter** biết cách gọi SDK thật và phân loại lỗi/permissions.
- **Account session** điều phối đăng nhập/đăng xuất, không cho operation của profile cũ gửi vào profile mới.
- **UI** chỉ đọc bảng, hiển thị tiến trình và trạng thái; không dùng nút “Refresh” để sinh thêm score.

**Bootstrap owner** của platform service thường sống qua nhiều scene. Nếu mỗi scene lại tạo một manager và đăng ký callback, sau 20 lượt chuyển scene có thể phát sinh duplicate submissions và listeners không giải phóng.

## 5. Danh mục ID và quyền thay đổi nội dung

Tên logic nên ổn định qua bản dịch hoặc đổi nhà cung cấp.

| Game key | Ví dụ provider ID | Nghĩa |
| --- | --- | --- |
| `first_level_clear` | `ACH_FIRST_CLEAR` (ID minh họa) | Hoàn thành Level01 |
| `no_damage_boss` | `ACH_NO_DAMAGE` (ID minh họa) | Đánh boss không nhận sát thương |
| `arena_high_score` | `LB_ARENA_SCORE` (ID minh họa) | Điểm cao nhất của một trận Arena |
| `arena_fastest_time` | `LB_ARENA_TIME` (ID minh họa) | Thời gian hoàn thành ngắn nhất |

Các provider IDs thực có thể do portal cấp, phải được tạo/publish riêng và có quy tắc riêng. Ví dụ trong bảng **không phải ID để dùng trực tiếp**.

### Quy tắc mapping

1. Game logic chỉ biết **game key**, adapter nhận provider ID tương ứng với platform.
2. Không tạo provider ID bằng cách suy tên từ string ở mỗi `MonoBehaviour`.
3. Khóa ý nghĩa achievement: nếu thay điều kiện mở từ “qua màn 1” thành “qua màn khó nhất”, có thể cần tạo key/ID mới.
4. Phân biệt **staging/test và production**, không gửi dữ liệu thử nghiệm vào bảng live.
5. Có công cụ audit: game key thiếu mapping → **FAIL trước release**.
6. Lưu ID công khai ở cấu hình phù hợp, **không nhúng service secret/privileged API key vào Unity build**.
7. Overlay title/description ở platform portal và tên thành tích trong UI Localization cần **cùng ngữ nghĩa**, có kiểm tra nhiều locale.

Nếu một game có nhiều season, cấu hình bảng xếp hạng cần thêm **season ID**, ngày bắt đầu/kết thúc, quy tắc reset và xếp hạng cũ. Không tái sử dụng key một cách mơ hồ rồi ghi lẫn kết quả.

## 6. Vòng đời SDK, phiên đăng nhập và trạng thái UI

~~~text
App/Bootstrap
  ↓
Initialize provider + config environment
  ↓
Sign-in/authenticate hoặc chọn Guest/Offline
  ↓
Ready + mapping + capability hợp lệ?
  ├── Không → Gameplay theo offline policy
  └── Có → Flush pending operations
                ↓
          Unlock / Submit / Ack
                ↓
          Đọc leaderboard khi panel cần
                ↓
          Sign-out / Quit / app background
~~~

| Trạng thái | Ý nghĩa | Ứng xử |
| --- | --- | --- |
| **NotInitialized** | SDK chưa khởi tạo | Không gọi network methods |
| **Initializing** | Đang thiết lập service | Chờ có timeout/policy |
| **SignedOut** | Chưa có account hợp lệ | Không gán score vào danh tính cũ |
| **Ready** | Có khả năng gửi và đọc | Cho phép flush/lookup |
| **Offline** | Thiếu mạng hoặc dịch vụ gián đoạn | Queue hợp lệ hoặc thông báo rõ |
| **Syncing** | Đang gửi backlog | Không tạo hai flush concurrent |
| **RateLimited** | Hết quota/tốc độ cho phép | Backoff, không spam |
| **Rejected** | Sai ID/permission/score validation | Không retry vô hạn lỗi vĩnh viễn |

**Không coi `PlayerPrefs.SetInt("IsLoggedIn", 1)` là bằng chứng xác thực.** Danh tính/token/capabilities phải do provider và quy trình sign-in xác minh. Khi người chơi đổi tài khoản, pending phải được scope đúng profile.

### Điểm cần kiểm tra cho mobile và PC

- App tạm dừng/khôi phục: callback có thể trả muộn; cần state machine và recovery.
- Mở overlay: có thể mất focus/input; gameplay pause hoặc tiếp tục theo policy.
- SDK sign-out/token expire: UI không được gửi vào profile trước.
- Sandbox/test users: có thể khác account production.
- Dedicated server: không mặc nhiên dùng SDK platform client/overlay trên server.

## 7. Achievement: mở một lần theo sự kiện nghiệp vụ

Một achievement có thể là **one-shot**, **progressive** (ví dụ hạ 100 kẻ địch), **hidden**, hoặc **server-validated**. Adapter phải khai báo capability nếu SDK hỗ trợ progress percentage, incremental updates hoặc secret achievements theo version.

### Luồng mở khóa

~~~text
Boss defeated
   ↓
GameProgress xác minh điều kiện và ghi save/checkpoint
   ↓
Tạo operation "profile:achievement:first_level_clear:v1"
   ↓
Lưu pending theo offline policy
   ↓
Nếu provider ready: gửi provider ID tương ứng
   ↓
Nhận ack → đánh dấu synced và xóa pending
~~~

**Không gửi unlock ở `WinPanel.OnEnable`.** Panel có thể mở lại, scene có thể reload và callback có thể được phát trùng. Điều kiện đạt cột mốc phải được quyết định ở **GameProgress** với semantics rõ ràng.

### Mất mạng sau khi server đã ghi

Giả sử provider đã ghi achievement nhưng response về bị mất. Client retry với **cùng operation ID**; hệ thống nhận phải xử lý việc lặp theo cơ chế idempotent hoặc client phải reconcile với trạng thái provider. Dedupe trong một HashSet chỉ bảo vệ **một process**, chưa bảo đảm sau restart.

**Không tự suy rằng “đã gọi hàm SDK không ném exception” luôn tương ứng đã ghi thành công.** Một số API trả request pending và có callback/result riêng, cần adapter chờ đúng acknowledgement.

## 8. Leaderboard: đặt luật đo trước khi viết code

| Thuộc tính | Cần định nghĩa | Ví dụ |
| --- | --- | --- |
| **Metric** | Score, thời gian, wave, số mạng | Arena score |
| **Direction** | **Higher** hay **Lower is better** | Score lớn hơn tốt; thời gian nhỏ hơn tốt |
| **Update policy** | Best-of, latest, cumulative | Giữ điểm cao nhất mỗi profile |
| **Unit** | Điểm nguyên, milliseconds, fixed-point | Hoàn thành 185.500 ms |
| **Scope** | Global, friends, region, event | Global top 20 |
| **Period/season** | Theo mùa, tuần, all-time | Season 2027-01 |
| **Tie handling** | Điểm bằng nhau xử lý sao | Có cùng rank hay dùng luật khác |
| **Visibility** | Tên hiển thị/ẩn danh, moderation | Tùy chính sách quyền riêng tư |
| **Eligibility** | Run hợp lệ, online/offline, account status | Server-confirmed run |

### Ví dụ ba lần chơi

| Run | Arena score | Finish time |
| --- | ---: | ---: |
| A | 1.800 | 178.000 ms |
| B | 2.400 | 201.000 ms |
| C | 2.100 | 165.000 ms |

**High score**: B đứng đầu với 2.400. **Fastest time**: C đứng đầu với 165.000 ms. Không ghi score và thời gian vào một leaderboard chung không có units/ranking direction rõ.

Một số SDK cho phép cấu hình sort direction trên portal; số khác có luật cập nhật khác. **Không đổi dấu thời gian thành số âm tùy tiện** vì có thể gặp giới hạn kiểu dữ liệu hoặc xung đột với semantics backend.

## 9. Server authority và chống gửi điểm giả

Một client Unity có thể bị sửa. Đăng nhập thành công chỉ chứng minh **request thuộc account**, không chứng minh trận đã thực sự tạo score 999.999.

| Mức tin cậy | Mô hình | Thích hợp |
| --- | --- | --- |
| **Thấp** | Client tự submit score | Bảng giải trí không có thưởng |
| **Trung bình** | Client gửi run replay/seed có thể kiểm tra | Khi thuật toán xác thực đủ mạnh và chống thao túng |
| **Cao hơn** | Gameplay server quyết định score | Multiplayer cạnh tranh |
| **Cao hơn nữa theo phạm vi** | Backend kiểm tra session, run ID, luật anti-abuse và ghi | Ranking có giá trị, giải thưởng/competitive |

~~~mermaid
flowchart LR
    A[Client gửi input/run request] --> B[Game server xác minh gameplay]
    B --> C[Backend xác minh score + run ID + account]
    C --> D{Hợp lệ và chưa xử lý?}
    D -- Có --> E[Lưu authoritative result]
    E --> F[Ghi leaderboard]
    D -- Không --> G[Reject hoặc trả kết quả cũ]
~~~

**Không nhúng secret có quyền ghi điểm thay mọi người vào Player build.** Với backend, server phải kiểm tra xác thực, quyền, rate limits, thời gian run và tính khả thi của score. Với các SDK chỉ cho user tự submit dưới profile của mình, cần cân nhắc rủi ro theo mức cạnh tranh.

Ở phần tiếp theo, contract/adapter sẽ cho thấy cách gọi provider mà không đưa API nhà cung cấp vào gameplay.


## 10. C# contract chung: dùng adapter thay vì phụ thuộc SDK

Lớp gameplay chỉ làm việc với các **game keys**; code kết nối với platform map sang provider IDs và thực thi các lệnh tương ứng.

### PlatformProgressContracts.cs

~~~csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

public enum ProgressOperationKind
{
    Achievement,
    LeaderboardScore
}

[Serializable]
public sealed class PendingProgressOperation
{
    public string OperationId;
    public ProgressOperationKind Kind;
    public string GameKey;
    public string ProviderId;
    public long Score;
}

public readonly struct LeaderboardEntry
{
    public readonly string DisplayName;
    public readonly long Score;
    public readonly int Rank;

    public LeaderboardEntry(string name, long score, int rank)
    {
        DisplayName = name ?? "";
        Score = score;
        Rank = rank;
    }
}

public interface IPlatformProgressProvider
{
    bool IsReady { get; }

    Task InitializeAsync(CancellationToken token);

    Task UnlockAchievementAsync(
        string providerAchievementId,
        string operationId,
        CancellationToken token);

    Task SubmitScoreAsync(
        string providerLeaderboardId,
        long score,
        string operationId,
        CancellationToken token);

    Task<IReadOnlyList<LeaderboardEntry>> GetTopAsync(
        string providerLeaderboardId,
        int count,
        CancellationToken token);
}
~~~

### Các quyết định cần hiểu

- `OperationId` là **định danh một thao tác nghiệp vụ**, không phải callback ID mới được sinh cho mỗi lượt retry.
- Một số provider SDK **không hỗ trợ truyền operation ID**. Adapter có thể không chuyển tham số này tới SDK; nếu cần at-most-once processing, hãy dùng backend idempotency hoặc đối chiếu trạng thái provider, không hứa bảo đảm mà SDK không có.
- `LeaderboardEntry.DisplayName` đến từ mạng, không phải một string đáng tin để nhúng nguyên vào TMP rich text; cần escape, giới hạn độ dài và policy moderation.
- API thực có thể dùng số nguyên 32-bit, loại score khác, pagination token hoặc callback thay Task. Adapter cần **chuyển kiểu và kiểm tra giới hạn**, không ép SDK thành giao diện giả để rồi làm mất dữ liệu.
- `CancellationToken` chỉ có hiệu lực nếu adapter xử lý đúng; native SDK không nhất thiết hủy network request đã gửi khi token bị cancel.

**Đừng copy code bên trong một `Enemy.cs` rồi gọi trực tiếp Steam/Game Center.** Đặt interface tại vùng code không phụ thuộc SDK để EditMode tests và PlayMode tests có thể dùng mock.

## 11. C# service: hàng đợi, chống trùng và gửi có thứ tự

Một service đơn giản có thể nhận sự kiện tiến trình đã được xác nhận và gửi tới provider khi sẵn sàng. Mã dưới đây **chỉ giữ queue trong memory**, nhằm minh họa trạng thái pending và luật chỉ xóa khi có acknowledgement. Nó không đảm bảo giữ dữ liệu nếu ứng dụng bị kill.

### ProgressSyncService.cs

~~~csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

public sealed class ProgressSyncService
{
    private readonly IPlatformProgressProvider provider;
    private readonly Queue<PendingProgressOperation> pending =
        new Queue<PendingProgressOperation>();

    private readonly HashSet<string> pendingIds =
        new HashSet<string>(StringComparer.Ordinal);

    private bool flushing;

    public int PendingCount => pending.Count;

    public ProgressSyncService(IPlatformProgressProvider provider)
    {
        this.provider = provider ??
            throw new ArgumentNullException(nameof(provider));
    }

    public bool Enqueue(PendingProgressOperation operation)
    {
        if (operation == null ||
            string.IsNullOrWhiteSpace(operation.OperationId) ||
            string.IsNullOrWhiteSpace(operation.GameKey) ||
            string.IsNullOrWhiteSpace(operation.ProviderId))
            return false;

        if (!pendingIds.Add(operation.OperationId))
            return false;

        // Snapshot để caller không thể sửa nội dung đã queue.
        pending.Enqueue(new PendingProgressOperation
        {
            OperationId = operation.OperationId,
            Kind = operation.Kind,
            GameKey = operation.GameKey,
            ProviderId = operation.ProviderId,
            Score = operation.Score
        });

        return true;
    }

    public async Task FlushAsync(CancellationToken token)
    {
        if (flushing || !provider.IsReady)
            return;

        flushing = true;

        try
        {
            while (pending.Count > 0)
            {
                token.ThrowIfCancellationRequested();
                PendingProgressOperation item = pending.Peek();

                switch (item.Kind)
                {
                    case ProgressOperationKind.Achievement:
                        await provider.UnlockAchievementAsync(
                            item.ProviderId,
                            item.OperationId,
                            token);
                        break;

                    case ProgressOperationKind.LeaderboardScore:
                        await provider.SubmitScoreAsync(
                            item.ProviderId,
                            item.Score,
                            item.OperationId,
                            token);
                        break;

                    default:
                        throw new InvalidOperationException(
                            "Không nhận diện được operation kind.");
                }

                // Dequeue chỉ sau một kết quả thành công.
                pending.Dequeue();
                pendingIds.Remove(item.OperationId);
            }
        }
        finally
        {
            flushing = false;
        }
    }
}
~~~

### Giải thích semantics

1. `Enqueue` chỉ nhận một operation ID khi **ID ấy còn pending**. Sau khi gửi thành công, cùng ID có thể được thêm lại. Muốn bảo đảm qua nhiều lượt chơi/restart phải lưu **synced IDs**, đọc trạng thái provider hoặc dùng server idempotency.
2. Khi provider ném lỗi, vòng lặp thoát và **giữ phần tử đầu tiên** trong queue. Caller phải phân loại lỗi, ghi nhận và lên lịch retry. Tránh gọi `FlushAsync` liên tục mỗi frame.
3. `flushing` tránh hai flush chồng nhau trong **một owner context**; code không thread-safe. Toàn bộ thao tác trên queue và continuation chạm vào queue phải được điều phối theo một context/main thread hợp lệ.
4. `CancellationToken` cho phép caller ngừng chờ/ghi nhận trạng thái; nếu adapter native tiếp tục xử lý, server có thể đã nhận request. Retry phải giữ ID cũ.
5. Service không tự auth hoặc validate score; chỉ gửi khi provider ready. **Score competitive phải đến từ kết quả đã xác minh**, không trực tiếp từ text input ở UI.
6. Queue chưa có **dead-letter**, retry backoff, giới hạn số lượng, persistence và account scoping. Đây là những bổ sung bắt buộc nếu game cam kết offline sync thực.

### Vì sao không xóa operation ngay sau khi gửi?

Nếu request đã phát ra nhưng chưa có server/provider acknowledgement, xóa ngay có thể làm **mất achievement/score** khi người chơi tắt app. Ngược lại, giữ nguyên và retry bằng ID mới có thể khiến **ghi trùng**. Chính sách đúng là **stable operation ID + acknowledgement + retry có phân loại**, đồng thời chấp nhận rằng SDK không hỗ trợ idempotency cần reconciliation bổ sung.

## 12. Mock provider để phát triển và unit test

Trước khi test trên tài khoản platform thật, tạo mock mô phỏng một người chơi và một leaderboard dạng **highest-score wins**. Không dùng mock để khẳng định hỗ trợ Steam/Android/iOS.

### InMemoryProgressProvider.cs

~~~csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

public sealed class InMemoryProgressProvider :
    IPlatformProgressProvider
{
    private bool ready;

    private readonly HashSet<string> unlocked =
        new HashSet<string>(StringComparer.Ordinal);

    private readonly Dictionary<string, long> bestScores =
        new Dictionary<string, long>(StringComparer.Ordinal);

    public bool IsReady => ready;

    public Task InitializeAsync(CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        ready = true;
        return Task.CompletedTask;
    }

    public Task UnlockAchievementAsync(
        string providerAchievementId,
        string operationId,
        CancellationToken token)
    {
        token.ThrowIfCancellationRequested();

        if (!ready)
            throw new InvalidOperationException("Not signed in.");

        unlocked.Add(providerAchievementId);
        return Task.CompletedTask;
    }

    public Task SubmitScoreAsync(
        string providerLeaderboardId,
        long score,
        string operationId,
        CancellationToken token)
    {
        token.ThrowIfCancellationRequested();

        if (!ready)
            throw new InvalidOperationException("Not signed in.");

        if (!bestScores.TryGetValue(
                providerLeaderboardId, out long current) ||
            score > current)
        {
            bestScores[providerLeaderboardId] = score;
        }

        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<LeaderboardEntry>> GetTopAsync(
        string providerLeaderboardId,
        int count,
        CancellationToken token)
    {
        token.ThrowIfCancellationRequested();

        IReadOnlyList<LeaderboardEntry> result =
            Array.Empty<LeaderboardEntry>();

        if (ready && count > 0 &&
            bestScores.TryGetValue(
                providerLeaderboardId, out long score))
        {
            result = new[]
            {
                new LeaderboardEntry("MockPlayer", score, 1)
            };
        }

        return Task.FromResult(result);
    }

    public bool IsUnlocked(string providerAchievementId)
    {
        return unlocked.Contains(providerAchievementId);
    }
}
~~~

### NUnit EditMode tests

~~~csharp
using System.Threading;
using System.Threading.Tasks;
using NUnit.Framework;

public sealed class ProgressSyncServiceTests
{
    [Test]
    public async Task DuplicatePendingAchievement_QueuesOnce()
    {
        var provider = new InMemoryProgressProvider();

        await provider.InitializeAsync(CancellationToken.None);
        var sync = new ProgressSyncService(provider);

        var firstClear = new PendingProgressOperation
        {
            OperationId = "profileA:ach:first_clear:v1",
            Kind = ProgressOperationKind.Achievement,
            GameKey = "first_level_clear",
            ProviderId = "TEST_FIRST_CLEAR"
        };

        Assert.IsTrue(sync.Enqueue(firstClear));
        Assert.IsFalse(sync.Enqueue(firstClear));
        Assert.AreEqual(1, sync.PendingCount);

        await sync.FlushAsync(CancellationToken.None);

        Assert.AreEqual(0, sync.PendingCount);
        Assert.IsTrue(provider.IsUnlocked("TEST_FIRST_CLEAR"));
    }

    [Test]
    public async Task LowerScore_DoesNotReplaceBest()
    {
        var provider = new InMemoryProgressProvider();

        await provider.InitializeAsync(CancellationToken.None);

        await provider.SubmitScoreAsync(
            "TEST_ARENA", 2400, "runB",
            CancellationToken.None);

        await provider.SubmitScoreAsync(
            "TEST_ARENA", 2100, "runC",
            CancellationToken.None);

        var rows = await provider.GetTopAsync(
            "TEST_ARENA", 20, CancellationToken.None);

        Assert.AreEqual(1, rows.Count);
        Assert.AreEqual(2400L, rows[0].Score);
    }
}
~~~

**Test này chỉ chứng minh mock và queue trong memory hoạt động như thiết kế.** Không có account thật, provider portal, network, rate limit, upload retry hay cross-platform leaderboard. Cần integration tests ở Player build.

## 13. Đưa queue từ demo thành tính năng offline

| Tình huống | Policy của sản phẩm |
| --- | --- |
| Achievement mở khi offline | Lưu local progress và pending operation nếu được phép |
| App bị kill ngay sau khi thắng | Journal phải recover được sau restart |
| Server đã ghi nhưng response timeout | Retry **cùng operation ID**, server idempotency hoặc provider reconciliation |
| Người chơi đổi account | Pending của A không được gửi dưới account B |
| Token hết hạn | Re-auth/refresh theo SDK, không spam retry |
| Rate limit / lỗi tạm | Backoff có giới hạn và jitter nếu phù hợp |
| Request cấu hình ID sai | Dừng/reject/quarantine, không retry vô hạn |
| Score competitive khi offline | Chỉ ghi bảng nếu có đường xác minh hợp lệ |
| Người chơi yêu cầu xóa dữ liệu | Có policy retention/delete phù hợp |
| Sync trạng thái từ hai thiết bị | Quy tắc conflict resolution riêng |

### Operation journal

Một record bền vững có thể chứa:

~~~text
schemaVersion
localProfileId
operationId
kind
gameKey
providerId
value
createdAtUtc
attemptCount
lastErrorCategory
~~~

**Không lưu access token, private keys hoặc credentials** trong journal. Dùng storage phù hợp nền tảng và ghi dữ liệu atomically theo API có thể kiểm chứng; `PlayerPrefs` không phải transactional journal.

### Retry phân loại lỗi

- **Temporary network / server 5xx:** retry sau delay có giới hạn.
- **Rate limit:** theo `Retry-After`/policy provider, không bắn mỗi frame.
- **Auth expired:** refresh/re-auth, rồi replay nếu được phép.
- **Permission denied / unknown provider ID / invalid score:** ghi lỗi và không lặp vô hạn.
- **Timeout không rõ server đã nhận hay chưa:** retry với stable ID hoặc query để reconcile.

Không thể đảm bảo tuyệt đối **exactly-once** chỉ bằng một queue client khi mạng có thể mất. Có thể đạt **at-least-once delivery attempt + idempotent processing** nếu service nhận hỗ trợ; nếu SDK không hỗ trợ, cần cách đối chiếu/luật nghiệp vụ tương ứng.

## 14. Leaderboard UI: tải bất đồng bộ, không giữ callback của scene cũ

Một panel đang tải top 20 có thể bị đóng khi người chơi chuyển scene. Nếu response về sau, callback không được ghi vào TMP_Text đã bị Destroy.

### LeaderboardPanel.cs

~~~csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;

public sealed class LeaderboardPanel : MonoBehaviour
{
    [SerializeField] private TMP_Text statusLabel;
    [SerializeField] private TMP_Text rowsLabel;
    [SerializeField] private string providerLeaderboardId;
    [SerializeField, Range(1, 100)] private int topCount = 20;

    private IPlatformProgressProvider provider;
    private CancellationTokenSource requestLifetime;
    private int generation;

    public void Configure(IPlatformProgressProvider value)
    {
        provider = value;
    }

    private void OnEnable()
    {
        requestLifetime = new CancellationTokenSource();
        int requestGeneration = ++generation;
        _ = RefreshAsync(
            requestGeneration, requestLifetime.Token);
    }

    private async Task RefreshAsync(
        int requestGeneration, CancellationToken token)
    {
        try
        {
            if (statusLabel != null)
                statusLabel.text = "Loading...";

            if (provider == null || !provider.IsReady)
            {
                SetStatusIfCurrent(
                    requestGeneration, "Unavailable");
                return;
            }

            IReadOnlyList<LeaderboardEntry> entries =
                await provider.GetTopAsync(
                    providerLeaderboardId, topCount, token);

            if (token.IsCancellationRequested ||
                requestGeneration != generation ||
                !isActiveAndEnabled)
                return;

            var lines = new List<string>();

            foreach (LeaderboardEntry entry in entries)
            {
                // Minh họa sanitization cơ bản cho TMP Rich Text.
                string safeName = (entry.DisplayName ?? "")
                    .Replace("<", "‹").Replace(">", "›");

                lines.Add(
                    $"{entry.Rank}. {safeName}: {entry.Score}");
            }

            if (rowsLabel != null)
                rowsLabel.text = string.Join("\n", lines);

            if (statusLabel != null)
                statusLabel.text = "Loaded";
        }
        catch (OperationCanceledException)
        {
            // Đóng panel là một đường lifecycle hợp lệ.
        }
        catch (Exception error)
        {
            SetStatusIfCurrent(
                requestGeneration, "Không tải được bảng xếp hạng.");

            Debug.LogWarning(
                "Leaderboard request failed: " +
                error.GetType().Name, this);
        }
    }

    private void SetStatusIfCurrent(
        int requestGeneration, string message)
    {
        if (requestGeneration == generation &&
            isActiveAndEnabled &&
            statusLabel != null)
            statusLabel.text = message;
    }

    private void OnDisable()
    {
        generation++;
        requestLifetime?.Cancel();
        requestLifetime?.Dispose();
        requestLifetime = null;
    }
}
~~~

### Giới hạn cần hiểu

1. `Configure(provider)` phải chạy **trước khi panel bật**; nếu provider sẵn sàng trễ, controller cần trigger refresh phù hợp.
2. `OnDisable` tăng generation, cancel và dispose token source; response cũ không ghi vào panel.
3. Adapter/native SDK có thể vẫn đang xử lý request sau cancel; phải đảm bảo callback không giữ resource/owner vô hạn.
4. Ví dụ giả định continuation chạy trên **Unity main-thread synchronization context**. Nếu SDK/task dùng thread pool hoặc `ConfigureAwait(false)`, phải đưa cập nhật TMP/UnityEngine trở lại main thread.
5. String `Loading/Loaded` phải chuyển sang **LocalizedString** trong sản phẩm và có trạng thái **Empty, Offline, SignedOut, Retry, RateLimited** riêng.
6. Dùng một TextMeshPro block chỉ phù hợp top ít hàng. Với bảng lớn, dùng **uGUI row pooling** hoặc **UI Toolkit ListView** để tránh Instantiate nhiều GameObjects mỗi lần.
7. Tên hiển thị từ mạng cần moderation, giới hạn chiều dài, Unicode handling và escape markup đầy đủ; thay dấu ngoặc ở ví dụ là **minh họa tối thiểu**, không phải giải pháp bảo mật hoàn chỉnh.

## 15. Vòng đời tài khoản, platform SDK và quyền riêng tư

### Những điểm phải thử trên môi trường thật

| Tình huống | Vấn đề có thể xảy ra | Kiểm tra |
| --- | --- | --- |
| **Editor** | SDK không có native client/platform context | Mock hoặc chế độ SDK chính thức hỗ trợ |
| **Steam Player** | App ID/account/Steam client thiếu hoặc stats chưa publish | Khởi tạo, unlock, overlay và callback |
| **Android Player** | Signing/package ID chưa khớp Play Console | Test user, auth và IDs |
| **iOS Player** | Entitlements/Game Center config thiếu | Sign-in, sandbox/TestFlight |
| **Console** | Quyền SDK/cert policy chưa đủ | Test với devkit được cấp phép |
| **Account switching** | Trộn pending A/B | Queue/session scope theo account |
| **App suspend/resume** | Callback/auth state thay đổi | Reconnect và không stale UI |
| **Offline first launch** | Không có token/config đã tải | Gameplay vẫn có fallback phù hợp |
| **Production rollout** | Dùng nhầm staging project/table | Build/environment check |

**Không lấy nickname làm bằng chứng hai tài khoản thuộc cùng người.** Nếu có cross-save và ranking chung giữa Steam/mobile, account linking phải được xác thực và có chính sách consent, unlink, merge/conflict.

### Logging và bảo mật

- Không log access token, API secret, session cookie hoặc dữ liệu cá nhân không cần thiết.
- Dùng correlation ID đã ẩn danh, build ID, platform/provider/environment, error category và latency.
- Backend phải có rate limits, authentication, quyền tối thiểu và kiểm soát ai được ghi score.
- Định nghĩa retention, account deletion và việc tên người chơi hiển thị công khai theo chính sách sản phẩm.
- Nếu dùng services của bên thứ ba, kiểm tra terms, data residency, quota và thay đổi giá/giấy phép **ở thời điểm phát hành**.

## 16. Ma trận kiểm thử trước phát hành

| ID | Kịch bản | PASS khi |
| --- | --- | --- |
| **S01** | Đăng nhập tài khoản test hợp lệ | Ready, đúng profile |
| **S02** | Không đăng nhập/guest | Gameplay theo offline policy, UI không treo |
| **S03** | Hoàn thành Level01 | Unlock đúng ID và điều kiện |
| **S04** | Phát sự kiện thắng hai lần | Không ghi side effect thừa |
| **S05** | Mất mạng trước submit | Pending hoặc thông báo đúng |
| **S06** | Server ghi xong, client mất response | Retry ID cũ không nhân đôi |
| **S07** | Submit high score A/B/C | Giữ đúng 2.400, không ghi 2.100 đè lên |
| **S08** | Submit fastest time | Số nhỏ hơn đứng đầu theo policy |
| **S09** | Đọc top 20 với tên Unicode | Rank và text hiển thị đúng |
| **S10** | Đóng panel khi request pending | Không callback tới UI đã hủy |
| **S11** | Chuyển scene 20 lần | Không listener/manager duplicate |
| **S12** | App background và resume | Auth/session phục hồi đúng |
| **S13** | Account A → B | Không gửi pending của A cho B |
| **S14** | Score giả/mức vượt luật | Server/backend reject |
| **S15** | Build staging và production | Không ghi nhầm môi trường |
| **S16** | ID không tồn tại/quyền thiếu | Lỗi rõ, không retry vô hạn |
| **S17** | Rate limit/5xx/timeout | Backoff và quan sát được |
| **S18** | Overlay không có | Fallback UI phù hợp |

### Cấp kiểm thử

1. **EditMode:** catalog mapping, score comparison, dedupe, mock, retry classification.
2. **PlayMode:** event lifecycle, UI panel và scene transitions với mock failure injection.
3. **Staging integration:** provider/portal thật, test accounts, config và đối chiếu kết quả.
4. **Player build:** Steam/Android/iOS/console trong phạm vi phát hành, signed-in/out/offline.
5. **Load/abuse:** request bursts và rate limiting trong môi trường được phép; không spam production.
6. **Release candidate:** ID đã publish, app signing, privacy, license và operation monitoring.

### Chỉ số tối thiểu

| Chỉ số | Ý nghĩa |
| --- | --- |
| Submission success rate | Tỷ lệ ghi được provider xác nhận |
| Pending count / oldest pending age | Queue có bị kẹt không |
| Retry count by error | Có spam mạng không |
| API latency p50/p95 | Tốc độ đọc/ghi khi mạng yếu |
| Sent/received bytes | Traffic/quota |
| CPU/GC của UI và serialization | Không giật khung hình khi mở bảng |
| Account-switch errors | Có rò dữ liệu giữa profiles không |
| Duplicate run IDs | Lỗi idempotency hoặc hành vi bất thường |
| Invalid score rejection rate | Anti-cheat policy có hoạt động không |

**Không có một PASS chung cho mọi nền tảng**: test Steamworks chạy thành công trên Windows không chứng minh achievements của Play Games hoạt động trên Android. Ma trận bắt buộc ghi provider SDK version, build ID, environment và account test.

## 17. Bài thực hành: achievement “qua Arena” và bảng điểm top 20

**Bối cảnh:** game Unity 3D có `MainMenu → Arena → Results`. Người chơi đánh boss; sau kết quả trận, game lưu tiến trình, trao achievement và hiển thị bảng xếp hạng. Đội chưa chọn SDK cuối nên bắt đầu bằng mock, sau đó làm một adapter trên platform mục tiêu.

### Dữ kiện

| Mục | Giá trị |
| --- | --- |
| Achievement game key | `first_arena_clear` |
| Achievement provider ID | Tạo trong portal từng platform |
| Leaderboard game key | `arena_high_score` |
| Kiểu score | `long`, **higher is better** |
| Run A | 1.800 điểm |
| Run B | 2.400 điểm |
| Run C | 2.100 điểm |
| Top list | 20 hàng |
| Offline achievement | Được phép pending có lưu bền nếu công bố |
| Competitive score | Chỉ ghi khi backend/server xác minh |
| Test profiles | Account A và B |
| Test lỗi | Offline, timeout, rate-limit, đổi account, panel bị đóng |
| Nền tảng | Một Player build PC và một Player build mobile khi khả dụng |

### Phần A — Tổ chức code

1. Đặt game keys trong catalog, map sang test provider IDs; không gọi SDK ở `ResultsPanel`.
2. Dùng `InMemoryProgressProvider` + `ProgressSyncService` trong Editor.
3. Sau khi Arena được xác nhận thắng, lưu local progress rồi enqueue achievement với operation ID ổn định.
4. Gửi các score của A, B, C, xác nhận mock giữ **2.400**.
5. Kết nối `LeaderboardPanel` qua provider, kiểm tra loading/empty/error và lifecycle.
6. Chỉ sau khi logic hoạt động mới viết adapter Steam/Play Games/Game Center/UGS phù hợp target.

### Phần B — Tái hiện lỗi

7. Enqueue `first_arena_clear` hai lần khi còn pending; chỉ còn một operation.
8. Giả lập provider chưa ready, queue phải giữ lại thay vì xóa.
9. Giả lập timeout sau server acknowledgement; replay **cùng operation ID**, kiểm tra backend không ghi trùng.
10. Giả lập lỗi ID/permission và rate limit; phân loại permanent/temporary.
11. Đóng ResultsPanel khi query pending, không được cập nhật TMP component đã Destroy.
12. Chuyển Menu/Arena/Results 20 lượt; không tăng number of listeners hoặc duplicate managers.
13. Đổi tài khoản A → B, xác nhận không gửi pending của A cho B.

### Phần C — Tích hợp và nghiệm thu

14. Tạo các definitions trong portal sandbox/test với đúng app identity.
15. Chạy Player build thật với test account, submit và đọc rank từ provider.
16. Thử mất mạng, app pause/resume, sign-out, account switch và version mismatch.
17. Với score cạnh tranh, kiểm tra server/backend xác minh điểm và từ chối score giả.
18. Ghi success rate, API latency, retry count, pending age, CPU/GC và dữ liệu lỗi đã ẩn danh.

| Ca | Mock EditMode/PlayMode | Provider staging | Player target |
| --- | --- | --- | --- |
| Unlock achievement | … | … | … |
| Dedupe và retry | … | … | … |
| Higher-is-better best score | … | … | … |
| Offline/restart recovery | … | … | … |
| Account A/B isolation | … | … | … |
| UI async + scene lifecycle | … | … | … |
| Fake score rejected | … | … | … |
| Publish/configuration verified | … | … | … |

Dấu “…” là **chưa có kết quả**, không phải PASS. Queue memory mẫu **không đáp ứng offline/restart recovery**; nếu đó là yêu cầu phát hành, phải bổ sung journal, idempotency/reconciliation và test crash.

**Tiêu chí hoàn thành:** gameplay không biết SDK; IDs có mapping; achievement không bị phát lặp; score cao nhất giữ đúng 2.400; server validation phù hợp mức cạnh tranh; UI không chặn frame/stale callbacks; pending theo đúng account; có bằng chứng test provider trên Player build và chính sách xử lý lỗi.

## 18. Câu hỏi ôn tập

1. Achievement khác save game ở trách nhiệm nào?
2. Vì sao không đặt Steam/Play Games API trực tiếp vào script điều khiển boss?
3. Game key khác provider ID thế nào?
4. Vì sao mỗi nền tảng có thể yêu cầu cấu hình achievement/leaderboard riêng?
5. Vì sao xác thực tài khoản thành công không chứng minh score hợp lệ?
6. Khi người chơi mất mạng sau khi thắng, bạn lưu và đồng bộ sự kiện ra sao?
7. Vì sao `WinPanel.OnEnable` không phải nơi đáng tin để trao thành tích?
8. Tại sao một HashSet chỉ chống trùng trong process chưa đủ?
9. Stable operation ID giúp xử lý lỗi mất response như thế nào?
10. Với high-score A = 1.800, B = 2.400, C = 2.100, score nào nên được giữ?
11. Leaderboard fastest-time khác high-score ở ranking direction nào?
12. Khi nào cần server-authoritative score?
13. Vì sao không nhúng API key có quyền ghi mọi kết quả trong Player build?
14. Lỗi 429/rate-limit khác lỗi ID sai ở chính sách retry?
15. Khi đổi tài khoản, vì sao pending phải được tách theo profile?
16. Vì sao `CancellationToken.Cancel()` không bảo đảm hủy toàn bộ native SDK request?
17. Cách ngăn callback update panel đã bị đóng là gì?
18. Mock tests và staging tests chứng minh những điều khác nhau nào?
19. Vì sao còn cần Player build trên từng platform dù Editor mock đã PASS?
20. Một bài kiểm thử chuẩn cho kết nối offline/restart phải có những bước nào?

**Kết luận:** Tích hợp achievement và leaderboard trong Unity cần nhiều hơn một lệnh gọi SDK. Hãy **giữ luật gameplay độc lập**, map game keys sang provider IDs, quản lý account/service lifecycle, thiết kế **queue/retry/idempotency** với giới hạn rõ, và phân biệt bảng xếp hạng giải trí với bảng cạnh tranh cần **authoritative validation**. UI cần chịu được request bất đồng bộ, scene unload và chuyển tài khoản. Chỉ cam kết tính năng sau khi hoàn thành unit/PlayMode tests, staging integration và **Player build trên nền tảng đích**.
