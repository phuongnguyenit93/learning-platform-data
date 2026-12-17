# Bàn giao bản Unity Hành Trình Sao kèm bằng chứng Q01 chỉ cộng 100 vàng một lần khi yêu cầu được gửi lại

Một trò chơi Unity tên **Hành Trình Sao** có nhiệm vụ `Q01` trong mùa `M01`: hoàn thành nhiệm vụ sẽ mở **một quyền nhận 100 vàng** cho tài khoản. Người chơi **P01** bắt đầu có **50 vàng**, đã hoàn thành Q01. P01 bấm nhận trên desktop, máy chủ đã ghi thưởng nhưng phản hồi bị mất; P01 mất kết nối, đăng nhập bằng điện thoại và gửi lại yêu cầu. Khi desktop xử lý phản hồi cũ muộn, HUD có thể vô tình cộng thêm 100 nếu coi “phản hồi thành công” là lệnh cộng tiền tại client.

**Bản bàn giao đạt yêu cầu** không chỉ là nhìn thấy 150 vàng: phải chứng minh bằng **mã quyền, mã lần gửi, mã bút toán, số dư xác minh từ server và nhật ký vòng đời Unity** rằng Q01 chỉ tạo **một bút toán X05**, bất kể người chơi gửi R1, R2 hay R3; một callback R1 đến muộn không tạo giao dịch mới và không được cập nhật HUD của phiên khác.

Bài thuộc chương **Thực hành tổng hợp** của module **GAME_UNITY**. Ta kết nối scene, GameObject/prefab, C#/`MonoBehaviour`, UI HUD, đăng nhập, đối tượng mạng, tích hợp client–server, lưu quyền nhiệm vụ, kiểm thử và đo hiệu năng/độ ổn định trên bản dựng thực. Tình huống thực hành chính là **`thu-lai-quyen-q01` — Thử lại quyền nhận thưởng khi đổi kết nối** do nhóm cung cấp; mọi mã và số liệu của tình huống được giữ nguyên. Phần mở rộng (API, code fake server, hệ thống log) là **mẫu thiết kế để người học hiện thực**, không phải một dịch vụ Unity có sẵn.

## 1. Đích nghiệm thu và ranh giới nguồn sự thật

Sau bài này, người học phải có thể:

1. Xác định **quyền nhận** theo `(mùa, nhiệm vụ, tài khoản)`, thay vì `connectionId`, `requestId` hoặc màu nút UI.
2. Chứng minh một quyền có tối đa **một bút toán thưởng 100 vàng**, bất kể số request, reconnect, thiết bị và thứ tự callback.
3. Phân biệt **server đã commit** với **client đã nhận response**. Response bị mất không xóa giao dịch.
4. Tách **dữ liệu nghiệp vụ** (quest completion, entitlement, ledger, wallet) khỏi **sự kiện trình bày** (mở/đóng panel, toast, màu nút, VFX, audio).
5. Dùng **số dư đã xác minh từ server** để hiển thị HUD; không `gold += 100` sau mỗi response `ok`.
6. Xử lý callback đến muộn bằng **account/session/view generation**, hủy subscription trong `OnDisable`/`OnDestroy`, không tin cancellation là rollback giao dịch.
7. Chạy hai phiên Unity riêng; đối chiếu player network object, quyền sở hữu và HUD update sau chuyển scene/đăng nhập lại.
8. Bàn giao **build + cấu hình + log Unity/backend + ma trận test + kết luận PASS/FAIL dựa bằng chứng**, không chỉ chụp một màn hình.

### 1.1. Bốn khái niệm khác nhau

| Thực thể | Ví dụ | Mục đích | Có quyết định đã cấp quà không? |
| --- | --- | --- | --- |
| **Account ID** | `P01` | Chủ sở hữu quyền và ví | Cùng mùa+nhiệm vụ tạo khóa nghiệp vụ |
| **Entitlement / business key** | `M01:Q01:P01` | Định danh một quyền nhận | **Có**, server dùng khóa này |
| **Request ID** | `R1`, `R2`, `R3` | Theo dõi từng lần gửi/retry | **Không**; nhiều requests cho một quyền |
| **Connection/session ID** | `C1`, `C2` | Đường kết nối hiện tại, có thể đổi | **Không**; một account đăng nhập lại có ID khác |
| **Ledger transaction ID** | `X05` | Bút toán đã commit, chứng cứ thực tế | **Có**; chỉ một record cho khóa nghiệp vụ |
| **Response/callback** | `ok`, `lost`, `late_response` | Điều client quan sát được | **Không**; có thể trễ, lặp hoặc biến mất |
| **HUD balance** | `150 vàng` | Giá trị đã đối chiếu, hiển thị | Là projection từ wallet server, không phải quyền cấp |
| **Quest progress** | `Q01 completed` | Điều kiện nghiệp vụ | Server xác minh, không tin cờ do client gửi |

**Quy tắc:** key `(M01,Q01,P01)` có thể được gửi qua C1/R1, C2/R2, C2/R3. Ba cách gửi vẫn là **một quyền**. `X05` là **bút toán duy nhất**, không phải một bút toán mới cho mỗi request. P02 là **một tài khoản khác**, chưa hoàn thành Q01 nên không được “mượn” entitlement P01.

### 1.2. Dữ liệu phải có trước khi bật nút Nhận

Trạng thái tối thiểu cần xác minh:

```text
Authenticated account:       P01
Season/Quest:                M01 / Q01
Server quest progress:       completed
Business entitlement key:    M01:Q01:P01
Server ledger state:         not yet granted / granted(X05)
Authoritative wallet balance: 50 / 150
Wallet revision:             tăng khi wallet thực sự thay đổi
Current UI/view generation:  g1, g2... (chỉ cho callback)
```

Dữ liệu trong ví dụ này tồn tại ở **máy chủ mô phỏng**; một bản thực cần backend/database và authentication xác định account từ phiên đăng nhập. Không dùng `PlayerPrefs` hoặc một `ScriptableObject` chứa `claimedQ01` làm quyền authoritative cho hai thiết bị.

## 2. Đọc đúng tình huống `thu-lai-quyen-q01`

### 2.1. Dữ kiện và thứ tự sự kiện cố định

Bài thử dùng **máy chủ mô phỏng và hai máy khách**. P01 đã hoàn thành Q01 của M01 và có **50 vàng ban đầu**. Mỗi quyền chỉ sinh một bút toán **100 vàng**. Bảng bên dưới là *một dòng thời gian duy nhất*, phải thực hiện **theo đúng thứ tự**; không được coi các bước là năm quyền độc lập.

| Bước | Account / máy | Kết nối | Request | Phía server hoặc sự kiện | Client thấy |
| --- | --- | --- | --- | --- | --- |
| **1** | P01 / desktop | C1 | R1 | `commit_X05` | `lost` |
| **2** | P01 / desktop | C1 | Không có | `disconnect` | `none` |
| **3** | P01 / mobile | C2 | R2 | `replay_X05` | `ok` |
| **4** | P01 / desktop | C1 | R1 cũ | `late_response` | `ok` |
| **5** | P01 / mobile | C2 | R3 | `replay_X05` | `ok` |

**Ý nghĩa chính xác:**

- **Bước 1:** server **đã commit X05** và cộng 100 vào ví P01. Chỉ response bị mất; không có rollback. Số dư server là **150** ngay sau bước 1.
- **Bước 2:** kết nối C1 mất; **disconnect không xóa entitlement/ledger/wallet**.
- **Bước 3:** R2 từ C2 là một lần gửi mới của cùng account/key, server đọc lại **X05**; không tạo X06.
- **Bước 4:** một callback R1 đã nằm trong hàng chờ desktop và đến trễ; đây **không phải POST mới**, và không có giao dịch server mới.
- **Bước 5:** R3 là lần gửi khác, nhưng server vẫn trả trạng thái tương ứng **X05**, không ghi thêm.
- **Cuối bài:** P01 có **150 vàng**, tổng bút toán mới **một X05**, cộng thêm được đúng **100 vàng** so với 50 ban đầu. C2 không được tăng thêm khi callback cũ của C1 tới.

**Điểm dễ nhầm:** giá trị `response=ok` ở bước 3/4/5 **không tương đương ba lần cấp 100 vàng**; nó chỉ cho thấy client nhận thông điệp của các request/response khác nhau. Không tính số quà từ số `ok`.

### 2.2. Hai trục timeline cần ghi riêng

```text
SERVER — nghiệp vụ bền vững
  R1 (P01/M01/Q01)
       |
       +-- check completed Q01
       +-- ledger UNIQUE(M01,Q01,P01) -> insert X05
       +-- wallet(P01): 50 -> 150
       +-- commit
       +-- response mất
  Disconnect C1
  R2 (C2) --> ledger X05 có sẵn, không commit mới
  R3 (C2) --> ledger X05 có sẵn, không commit mới

CLIENT — quan sát không bền vững
  Desktop C1/R1: pending -> disconnect -> callback cũ ok
  Mobile C2/R2:  recheck -> replay X05 -> verify 150
  Mobile C2/R3:  replay X05 -> verify 150 (không cộng tay)
```

Hai timeline có thể **không cùng thứ tự quan sát** do networking/scheduler. Server ledger là quyết định; UI là một projection có thể đến muộn.

### 2.3. Bằng chứng tối thiểu trong trace

Mỗi dòng trace nên ghi:

```text
scenario_id, build_id, timestamp_utc, server_sequence,
account_id, season_id, quest_id, entitlement_key,
device_id, connection_id, request_id,
event_type, business_outcome,
ledger_transaction_id, committed_count_for_key,
server_balance_after, wallet_revision,
view_generation, hud_apply_result
```

Ở bước **2** và **4** không có claim POST mới; trường `request_id` tại bước 4 là **R1 của callback cũ**, không tạo thêm một request mới. Có thể dùng `server_sequence` / `event_type` phân biệt “server operation” với “client callback” và **không cộng bước 4 vào thống kê server requests**. Dùng ID giả trong dữ liệu bàn giao, không log auth tokens/passwords hoặc dữ liệu người dùng ngoài phạm vi cần thiết.

## 3. Kiến trúc tích hợp Unity: năm nơi giữ năm trách nhiệm

```text
Unity Scene: QuestBoard / ClaimPanel / HUD
              |
              | (user intent: claim M01/Q01)
              v
Client RewardCoordinator [MonoBehaviour / scene service]
       |             |
       |             +-- ViewGeneration/Cancel/Unsubscribe
       v
IQuestRewardGateway (HTTP/SDK adapter, authenticated account)
       |
       | GET status / POST claim(requestId)
       v
Server auth -> QuestCompletion -> Entitlement Ledger
                                  UNIQUE(season,quest,account)
                                  transaction X05
                                     |
                                     v
                            Wallet P01: 50 -> 150
                                     |
                                     v
                          Verified Status/Wallet Snapshot
                                     |
                                     v
                   VerifiedWalletModel -> HUD view
```

**Ranh giới cụ thể:**

- **Quest definition/config:** loại nhiệm vụ Q01, icon, text, phần thưởng preview; trong Unity có thể là ScriptableObject. Giá trị UI “100” chỉ mang tính mô tả; **server** quyết định con số cấp.
- **Quest progress:** bản ghi authoritative `P01 đã hoàn thành Q01 trong M01`. Một checkbox local không đủ quyền cấp vàng.
- **Entitlement ledger:** một record unique cho `(M01,Q01,P01)`, với `ledgerTxnId = X05` và amount **100**.
- **Wallet:** số dư tài khoản được cập nhật **trong cùng transaction** với ledger; chỉ server/bộ lưu trữ có thẩm quyền tạo bút toán.
- **Gateway:** thêm auth, gửi request, nhận status/claim result, xử lý timeout/retry, map errors. Không tự tăng vàng.
- **Coordinator:** điều phối UI theo session/account hiện hành, hủy subscription, lọc callbacks cũ, yêu cầu recheck nếu không rõ kết quả.
- **HUD:** hiển thị `VerifiedWalletModel`, cập nhật bằng **snapshot có revision** sau khi server xác minh; không đếm một response là một lần cộng vàng.
- **Network player object:** đại diện nhân vật/ownership trên một connection ở scene; **không phải** nơi duy nhất lưu entitlement. Khi reconnect spawn một network object mới, ledger vẫn như cũ.

**Không tạo hai nguồn sự thật:** nếu gameplay vừa có `PlayerWallet.gold += 100` ở client, vừa nhận số dư từ server, một callback đến muộn có thể làm vàng tăng lên 250 trong HUD dù server chỉ có 150. Bỏ hoàn toàn đường cộng local khi xử lý claim.

## 4. Server: khóa nghiệp vụ và bút toán atomic

### 4.1. Khóa duy nhất là bộ ba, không phải request hoặc kết nối

Ở database production nên có ràng buộc độc lập:

```sql
CREATE UNIQUE INDEX uq_quest_reward_entitlement
ON quest_reward_ledger (season_id, quest_id, account_id);
```

Ví dụ schema logic:

```text
quest_progress:
  account_id, season_id, quest_id, completed_at, progress_version

quest_reward_ledger:
  ledger_txn_id, season_id, quest_id, account_id,
  reward_currency, amount, committed_at, request_trace_id
  UNIQUE(season_id, quest_id, account_id)

wallet:
  account_id, gold_balance, wallet_revision
```

**Authentication quan trọng:** server lấy account ID từ credential đã xác minh, không đọc account ID tự gửi từ client rồi tin. Nếu P02 gửi payload chứa `account=P01`, server vẫn phải xử lý theo **P02** và từ chối vì P02 chưa hoàn thành Q01.

### 4.2. Giao dịch xử lý yêu cầu claim

```text
POST Claim(M01, Q01, requestId=R1) từ authenticated P01

BEGIN TRANSACTION
  account = verified auth identity  [P01]
  key = (M01, Q01, P01)

  kiểm ledger đã có key?
     Có -> không cộng; đọc txn X05 + authoritative wallet
     Chưa -> kiểm P01 hoàn thành Q01 trong M01?
             Không -> NotEligible, không ghi ví/ledger
             Có -> tạo ledger unique key và txn X05,
                   cộng 100 vàng vào wallet(P01),
                   tăng wallet_revision,
                   commit như MỘT giao dịch
COMMIT

Trả: Granted/AlreadyGranted + verified ledgerTxnId,
     entitlement key, wallet balance, revision.
```

Với hai request **gần như đồng thời**, cả hai có thể cùng đọc “chưa có ledger” nếu chỉ kiểm trước rồi insert tự do. Production cần **unique constraint + transaction/row lock và xử lý conflict đúng**, để một request thành công, request còn lại trả AlreadyGranted (có thể cần đọc sau commit). Không dùng `lock` trong một process làm giải pháp database phân tán.

Nếu wallet nằm ở dịch vụ khác, không có transaction chung, cần **transactional outbox / idempotent wallet consumer / saga có đối soát** được thiết kế kỹ; không được ghi “đã nhận” rồi gửi một HTTP cộng 100 có thể thất bại mãi khiến người chơi mất thưởng.

### 4.3. Ba mã có ý nghĩa khác nhau

```text
Business key:  M01:Q01:P01  (ổn định, unique)
Send/attempt:  R1 -> R2 -> R3 (mỗi lần gửi mã khác nhau)
Ledger txn:    X05           (được tạo đúng một lần)
Connection:    C1 -> C2      (đổi mà entitlement không đổi)
```

Request ID có ích để trace, phát hiện repeat exact send và hỗ trợ retry; nhưng **không đủ** để chống nhận trùng vì R1, R2, R3 khác nhau. Connection ID càng không đủ vì nó đổi sau reconnect. Một `ledgerTxnId` có thể được trả lại nhiều lần cùng một bút toán mà không có “giao dịch mới”.

## 5. Hợp đồng C# của gateway và kết quả server

Phân biệt **reply đã xác minh** với **trạng thái UI**. Các kiểu sau là *contract trong dự án*, không phải API tên sẵn của Unity Services/Netcode:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public enum ClaimOutcome
{
    Granted,
    AlreadyGranted,
    NotEligible,
    ConflictRetry,
    Unavailable
}

[Serializable]
public sealed class QuestRewardStatus
{
    public string AccountId;
    public string SeasonId;
    public string QuestId;
    public bool QuestCompleted;
    public bool AlreadyGranted;
    public string LedgerTransactionId;
    public long ServerGoldBalance;
    public long WalletRevision;
    public string EntitlementKey;
}

[Serializable]
public sealed class QuestClaimReply
{
    public ClaimOutcome Outcome;
    public string AccountId;
    public string SeasonId;
    public string QuestId;
    public string RequestId;
    public string EntitlementKey;
    public string LedgerTransactionId;
    public long ServerGoldBalance;
    public long WalletRevision;
}

public interface IQuestRewardGateway
{
    // Gateway gắn với authenticated account hiện hành.
    // Backend lấy account từ auth, không tin account do UI gửi.
    Task<QuestRewardStatus> FetchStatusAsync(
        string seasonId,
        string questId,
        CancellationToken cancellation);

    Task<QuestClaimReply> ClaimAsync(
        string seasonId,
        string questId,
        string requestId,
        CancellationToken cancellation);
}
```

### 5.1. Điều kiện để client coi snapshot hợp lệ

Một response hợp lệ tối thiểu phải:
- Khớp **authenticated account hiện tại** và `SeasonId/QuestId` của panel; nếu không, **bỏ qua và ghi lỗi**.
- Có `EntitlementKey` khớp bộ ba do server ký/đọc từ auth. Client có thể so chuỗi để bắt nhầm routing, nhưng **không tự dùng chuỗi client làm quyền server**.
- Có `WalletRevision` không lùi so với trạng thái đã áp cho cùng account. Sau claim commit, status phải có consistency phù hợp (read-your-writes/strong read hoặc version-aware).
- Nếu `AlreadyGranted = true`, phải có ledger transaction hợp lệ; trong bài `X05`. Nếu chưa được cấp, không được dựa vào response `ok` để tự sinh txn ID.
- Khi không có mạng, auth hết hạn, status sai account hoặc lỗi parse, **giữ UI chưa xác minh**; không bật nút để cộng quà offline.

`ClaimReply` có thể mang balance/revision sau commit cho UI tối ưu; nhưng để bàn giao bằng chứng chắc chắn, bài vẫn **GET status/balance** sau claim, đảm bảo HUD khớp server wallet và ledger. Cần tránh phản hồi GET từ replica cũ ghi đè snapshot mới; xử lý version và consistency tại backend/gateway.

## 6. Fake server C# cho bài mô phỏng một process

Để kiểm thuật toán trước khi nối HTTP/database, có thể dùng một model thuần C# với `lock` bảo vệ thao tác **check–grant–ledger–wallet** trong một process. Đây là **test double**, không phải backend production. Nó giúp tái hiện dữ kiện P01/Q01 và R1–R3 mà không phải tạo một dịch vụ thật trong bài học.

### 6.1. `FakeQuestRewardServer.cs`

```csharp
using System;
using System.Collections.Generic;

public sealed class FakeQuestRewardServer
{
    private sealed class LedgerRecord
    {
        public string TransactionId;
        public string EntitlementKey;
        public long BalanceAfter;
        public long Revision;
    }

    private readonly object gate = new object();

    private readonly Dictionary<string, long> balances =
        new Dictionary<string, long>(StringComparer.Ordinal);

    private readonly Dictionary<string, long> revisions =
        new Dictionary<string, long>(StringComparer.Ordinal);

    private readonly HashSet<string> completed =
        new HashSet<string>(StringComparer.Ordinal);

    private readonly Dictionary<string, LedgerRecord> ledger =
        new Dictionary<string, LedgerRecord>(
            StringComparer.Ordinal);

    private int nextTransactionNumber = 5;

    // Test fixture: dùng ID không chứa ký tự ":".
    // Production phải dùng ba CỘT UNIQUE thay vì nối chuỗi.
    private static string Key(
        string season, string quest, string account)
    {
        return season + ":" + quest + ":" + account;
    }

    public void Seed(
        string account,
        long gold,
        string completedSeason,
        string completedQuest)
    {
        lock (gate)
        {
            balances[account] = gold;
            revisions[account] = 1;

            if (!string.IsNullOrEmpty(completedSeason) &&
                !string.IsNullOrEmpty(completedQuest))
            {
                completed.Add(
                    Key(completedSeason, completedQuest, account));
            }
        }
    }

    public QuestRewardStatus GetStatus(
        string authenticatedAccount,
        string season,
        string quest)
    {
        lock (gate)
        {
            string key = Key(
                season, quest, authenticatedAccount);

            LedgerRecord record;
            bool already = ledger.TryGetValue(
                key, out record);

            return new QuestRewardStatus
            {
                AccountId = authenticatedAccount,
                SeasonId = season,
                QuestId = quest,
                EntitlementKey = key,
                QuestCompleted = completed.Contains(key),
                AlreadyGranted = already,
                LedgerTransactionId =
                    already ? record.TransactionId : null,
                ServerGoldBalance = balances[authenticatedAccount],
                WalletRevision = revisions[authenticatedAccount]
            };
        }
    }

    public QuestClaimReply Claim(
        string authenticatedAccount,
        string season,
        string quest,
        string requestId)
    {
        if (string.IsNullOrWhiteSpace(requestId))
            throw new ArgumentException("Request ID required.");

        lock (gate)
        {
            string key = Key(
                season, quest, authenticatedAccount);

            LedgerRecord existing;
            if (ledger.TryGetValue(key, out existing))
            {
                return Reply(
                    ClaimOutcome.AlreadyGranted,
                    authenticatedAccount, season,
                    quest, requestId, key, existing);
            }

            if (!completed.Contains(key))
            {
                return Reply(
                    ClaimOutcome.NotEligible,
                    authenticatedAccount, season,
                    quest, requestId, key, null);
            }

            // Atomic CHỈ bên trong fake one-process lock.
            // Backend thật dùng DB transaction + UNIQUE.
            long updatedBalance = checked(
                balances[authenticatedAccount] + 100L);
            long updatedRevision = checked(
                revisions[authenticatedAccount] + 1L);

            string txn = "X" +
                nextTransactionNumber.ToString("D2");
            nextTransactionNumber++;

            var record = new LedgerRecord
            {
                TransactionId = txn,
                EntitlementKey = key,
                BalanceAfter = updatedBalance,
                Revision = updatedRevision
            };

            ledger.Add(key, record);
            balances[authenticatedAccount] = updatedBalance;
            revisions[authenticatedAccount] = updatedRevision;

            return Reply(
                ClaimOutcome.Granted,
                authenticatedAccount, season,
                quest, requestId, key, record);
        }
    }

    public int CommittedCount(
        string account, string season, string quest)
    {
        lock (gate)
        {
            return ledger.ContainsKey(
                Key(season, quest, account)) ? 1 : 0;
        }
    }

    private QuestClaimReply Reply(
        ClaimOutcome outcome,
        string account, string season,
        string quest, string requestId,
        string key, LedgerRecord record)
    {
        return new QuestClaimReply
        {
            Outcome = outcome,
            AccountId = account,
            SeasonId = season,
            QuestId = quest,
            RequestId = requestId,
            EntitlementKey = key,
            LedgerTransactionId = record == null
                ? null : record.TransactionId,
            ServerGoldBalance = balances[account],
            WalletRevision = revisions[account]
        };
    }
}
```

### 6.2. Thiết lập fixture đúng dữ kiện

```csharp
var server = new FakeQuestRewardServer();

// Dữ liệu bài thử: P01 đã xong Q01/M01, có 50 vàng.
server.Seed("P01", 50, "M01", "Q01");

// Dữ kiện P02 chỉ nói CHƯA hoàn thành Q01.
// Ở fixture riêng, chọn số dư 0 để test không cộng.
// Không dùng số dư 0 của P02 như dữ kiện gốc của đề.
server.Seed("P02", 0, null, null);

QuestClaimReply first =
    server.Claim("P01", "M01", "Q01", "R1");
// Granted, txn X05, serverGold 150.

QuestClaimReply replay =
    server.Claim("P01", "M01", "Q01", "R2");
// AlreadyGranted, vẫn X05, serverGold 150.

QuestClaimReply another =
    server.Claim("P01", "M01", "Q01", "R3");
// AlreadyGranted, vẫn X05, serverGold 150.

QuestClaimReply denied =
    server.Claim("P02", "M01", "Q01", "P02-R1");
// NotEligible; P02 không dùng được entitlement P01.
```

**Cảnh báo quan trọng:** `lock` chỉ chống hai threads **trong cùng một instance test**. Nó mất dữ liệu khi process crash và không đồng bộ giữa hai server nodes. Bản bàn giao Unity cho production phải đối chiếu **database unique constraint, atomic commit, persistence và quyền từ server**. Giả lập không đủ chứng minh hạ tầng server thật an toàn.


## 7. Ví vàng chỉ nhận số dư đã xác minh, không nhận “sự kiện +100”

HUD cần một state model riêng cho **số dư đã xác minh**. Nó không xử lý request và không suy từ `ClaimOutcome.Granted` rằng phải cộng 100. Mỗi snapshot wallet từ server có:

- `AccountId`: account chủ sở hữu mà gateway xác thực.
- `ServerGoldBalance`: số dư đã commit, ví dụ 50 hay 150.
- `WalletRevision`: phiên bản tăng đơn điệu **trên cùng account**, giúp bỏ qua response cũ/lặp.
- `LedgerTransactionId` của quyền liên quan (nếu đã grant) để đối chiếu bằng log, **không** dùng trực tiếp làm phép cộng.

### 7.1. `VerifiedWalletState.cs`

```csharp
using System;

public sealed class VerifiedWalletState
{
    public string AccountId { get; private set; }
    public bool IsVerified { get; private set; }
    public long Gold { get; private set; }
    public long Revision { get; private set; }

    // Chỉ phát khi ĐÃ ÁP snapshot xác minh mới
    // làm thay đổi số dư (hoặc lần xác minh đầu).
    public event Action<long, long> BalanceVerified;

    // Dùng để xóa số hiển thị khi đổi account.
    public event Action AccountInvalidated;

    public VerifiedWalletState()
    {
        Revision = long.MinValue;
    }

    public void BindAccount(string accountId)
    {
        if (string.Equals(
            AccountId, accountId,
            StringComparison.Ordinal))
            return;

        AccountId = accountId;
        IsVerified = false;
        Gold = 0;
        Revision = long.MinValue;
        AccountInvalidated?.Invoke();
    }

    public bool TryApply(QuestRewardStatus status)
    {
        if (status == null ||
            !string.Equals(
                status.AccountId, AccountId,
                StringComparison.Ordinal) ||
            status.ServerGoldBalance < 0 ||
            status.WalletRevision < 0 ||
            status.WalletRevision <= Revision)
            return false;

        bool goldChanged = !IsVerified ||
            Gold != status.ServerGoldBalance;

        Revision = status.WalletRevision;
        Gold = status.ServerGoldBalance;
        IsVerified = true;

        if (goldChanged)
            BalanceVerified?.Invoke(Gold, Revision);

        return true;
    }
}
```

Đây là **mô hình trạng thái trong phiên Unity**, không phải database wallet. Sau đổi tài khoản, `BindAccount` làm snapshot cũ mất hiệu lực. Khi status P01 ở revision mới được chấp nhận, HUD hiển thị 150 từ server. Khi R2, R3 hoặc callback muộn mang **cùng revision cũ**, `TryApply` không phát thêm một lần cập nhật tiền.

**Vấn đề consistency:** một account có thể mua/chi vàng ở hệ thống khác, khiến balance revision tăng dù vàng giảm; model vẫn chấp nhận revision mới. Khi response đến ngoài thứ tự, snapshot revision nhỏ hơn không được ghi đè lớn hơn. Nếu backend có nhiều replicas, cần bảo đảm revision có thứ tự per-account và trạng thái GET sau claim có khả năng **read-after-write**, hoặc dùng token/version để đợi dữ liệu nhất quán; không chấp nhận “GET trả 50” sau khi commit X05 rồi giảm HUD từ 150 xuống 50.

### 7.2. `WalletHudView.cs` và giới hạn đếm cập nhật

```csharp
using TMPro;
using UnityEngine;

public sealed class WalletHudView : MonoBehaviour
{
    [SerializeField] private TMP_Text goldText;

    private VerifiedWalletState wallet;

    // Bộ đếm dành cho QA, không phải bút toán server.
    public int VerifiedBalanceUpdateCount { get; private set; }

    public void Bind(VerifiedWalletState state)
    {
        if (wallet != null)
        {
            wallet.BalanceVerified -= OnBalanceVerified;
            wallet.AccountInvalidated -= OnAccountInvalidated;
        }

        wallet = state;

        if (isActiveAndEnabled && wallet != null)
            Subscribe();

        Render();
    }

    private void OnEnable()
    {
        Subscribe();
        Render();
    }

    private void OnDisable()
    {
        if (wallet == null)
            return;

        wallet.BalanceVerified -= OnBalanceVerified;
        wallet.AccountInvalidated -= OnAccountInvalidated;
    }

    private void OnDestroy()
    {
        // Phòng trường hợp scene bị hủy giữa lifecycle.
        if (wallet != null)
        {
            wallet.BalanceVerified -= OnBalanceVerified;
            wallet.AccountInvalidated -= OnAccountInvalidated;
        }
    }

    private void Subscribe()
    {
        if (wallet == null)
            return;

        // Chống subscribe hai lần khi bind sau OnEnable.
        wallet.BalanceVerified -= OnBalanceVerified;
        wallet.AccountInvalidated -= OnAccountInvalidated;

        wallet.BalanceVerified += OnBalanceVerified;
        wallet.AccountInvalidated += OnAccountInvalidated;
    }

    private void OnAccountInvalidated()
    {
        Render(); // Placeholder, KHÔNG tăng số cập nhật ví.
    }

    private void OnBalanceVerified(long gold, long revision)
    {
        VerifiedBalanceUpdateCount++;
        Render();
    }

    private void Render()
    {
        if (goldText == null)
            return;

        goldText.text =
            wallet != null && wallet.IsVerified
                ? wallet.Gold.ToString() + " vàng"
                : "Đang xác minh vàng...";
    }
}
```

**Đếm đúng:** lần nạp số dư ban đầu từ server (50 vàng) là một bản snapshot được xác minh. Sau R1, một lần đổi **50 → 150** là **một cập nhật số dư mới**; R2/R3 không thêm cập nhật `+100`. Việc panel được bật/tắt, `Render()` gọi để vẽ lại text hoặc một callback cũ đến muộn **không phải** bút toán và không được làm tăng `VerifiedBalanceUpdateCount` nếu không có snapshot mới thực sự thay đổi số dư.

Nếu UI được tạo lại qua scene, bộ đếm trên một `MonoBehaviour` mới có thể về 0; log QA cần định danh **scene instance + wallet revision** để tổng hợp chính xác. Không dùng con số `UpdateCount` một mình thay cho server ledger count.

## 8. `QuestClaimPanel`: lọc callback cũ theo account và vòng đời

Một đường kết nối như C1 có thể bị đóng nhưng callback R1 vẫn nằm trong hàng đợi main thread; một request bị cancel ở client cũng có thể đã commit ở server. Vì vậy cần **hai tầng phòng vệ**:

1. **Server:** idempotent grant theo business key, luôn là tầng có thẩm quyền.
2. **Client:** token/generation + account scope + UI lifetime, để không áp response cũ lên phiên mới.

### 8.1. Máy trạng thái UI

```text
CLOSED / UNKNOWN
       |
    login/open panel/scene load
       v
VERIFYING  ----error----> UNVERIFIED (disable Claim, allow Retry)
       |
       +----completed=false----> NOT_ELIGIBLE
       |
       +----alreadyGranted-----> CLAIMED (txn X05)
       |
       +----completed=true and not claimed----> AVAILABLE
                                                |
                                                | click
                                                v
                                            CLAIM_PENDING
                                                |
                           granted / duplicate / timeout /
                           disconnected / unknown result
                                                |
                                                v
                                            VERIFYING
                                                |
                                          server status
                                                v
                                          CLAIMED / ...
```

Nếu POST bị mất response, trạng thái client **chưa rõ kết quả** chứ không phải “chưa được cấp”. Cần GET status/ledger trước khi phát thông báo thành công/thất bại hoặc mở đường retry. Cả khi reply `AlreadyGranted` về thành công, UI vẫn không làm `Gold += 100`.

### 8.2. `QuestClaimPanel.cs`

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class QuestClaimPanel : MonoBehaviour
{
    [SerializeField] private TMP_Text statusText;
    [SerializeField] private Button claimButton;
    [SerializeField] private Button retryButton;

    private IQuestRewardGateway gateway;
    private VerifiedWalletState wallet;

    private string accountId;
    private string seasonId;
    private string questId;

    private CancellationTokenSource lifetime;
    private QuestRewardStatus verifiedStatus;

    private int viewGeneration;
    private bool refreshing;
    private bool claiming;
    private bool refreshAgain;

    private void Awake()
    {
        if (claimButton != null)
            claimButton.onClick.AddListener(OnClaimClicked);

        if (retryButton != null)
            retryButton.onClick.AddListener(RequestRefresh);
    }

    public void Bind(
        IQuestRewardGateway authenticatedGateway,
        VerifiedWalletState verifiedWallet,
        string currentAccount,
        string season,
        string quest)
    {
        // Bất kể scene/account/connection nào,
        // mọi kết quả của binding cũ đều hết hiệu lực.
        Invalidate();

        gateway = authenticatedGateway;
        wallet = verifiedWallet;
        accountId = currentAccount;
        seasonId = season;
        questId = quest;

        if (wallet != null)
            wallet.BindAccount(accountId);

        if (isActiveAndEnabled)
        {
            lifetime = new CancellationTokenSource();
            RequestRefresh();
        }
    }

    private void OnEnable()
    {
        // Trường hợp panel bật sau khi đã được Bind.
        viewGeneration++;
        lifetime = new CancellationTokenSource();

        verifiedStatus = null;
        refreshing = false;
        claiming = false;
        refreshAgain = false;

        ShowUnknown("Đang xác minh quyền Q01...");
        RequestRefresh();
    }

    private void OnDisable()
    {
        Invalidate();
    }

    private void OnDestroy()
    {
        if (claimButton != null)
            claimButton.onClick.RemoveListener(OnClaimClicked);

        if (retryButton != null)
            retryButton.onClick.RemoveListener(RequestRefresh);
    }

    private void Invalidate()
    {
        viewGeneration++;

        if (lifetime != null)
        {
            lifetime.Cancel();
            lifetime.Dispose();
            lifetime = null;
        }

        verifiedStatus = null;
        refreshing = false;
        claiming = false;
        refreshAgain = false;

        ShowUnknown("Chưa xác minh quyền nhận.");
    }

    private bool IsCurrent(
        int generation,
        CancellationToken token,
        string capturedAccount)
    {
        return this != null &&
            isActiveAndEnabled &&
            !token.IsCancellationRequested &&
            generation == viewGeneration &&
            string.Equals(
                capturedAccount, accountId,
                StringComparison.Ordinal);
    }

    private bool SameScope(QuestRewardStatus status)
    {
        return status != null &&
            string.Equals(
                status.AccountId, accountId,
                StringComparison.Ordinal) &&
            string.Equals(
                status.SeasonId, seasonId,
                StringComparison.Ordinal) &&
            string.Equals(
                status.QuestId, questId,
                StringComparison.Ordinal) &&
            string.Equals(
                status.EntitlementKey,
                seasonId + ":" + questId + ":" + accountId,
                StringComparison.Ordinal);
    }

    public void RequestRefresh()
    {
        if (!isActiveAndEnabled ||
            lifetime == null || gateway == null)
            return;

        if (refreshing || claiming)
        {
            refreshAgain = true;
            return;
        }

        _ = RefreshAsync();
    }

    private async Task RefreshAsync()
    {
        refreshing = true;
        verifiedStatus = null;
        ShowUnknown("Đang hỏi máy chủ về quyền Q01...");

        int generation = viewGeneration;
        CancellationToken token = lifetime.Token;
        string capturedAccount = accountId;
        IQuestRewardGateway capturedGateway = gateway;
        string capturedSeason = seasonId;
        string capturedQuest = questId;

        try
        {
            QuestRewardStatus status =
                await capturedGateway.FetchStatusAsync(
                    capturedSeason, capturedQuest, token);

            if (!IsCurrent(
                generation, token, capturedAccount))
                return; // Late callback, KHÔNG cập nhật HUD.

            if (!SameScope(status) ||
                status.ServerGoldBalance < 0 ||
                status.WalletRevision < 0 ||
                (status.AlreadyGranted &&
                 string.IsNullOrWhiteSpace(
                     status.LedgerTransactionId)))
            {
                throw new InvalidOperationException(
                    "Invalid reward status scope/protocol.");
            }

            if (wallet != null && wallet.IsVerified &&
                status.WalletRevision < wallet.Revision)
            {
                throw new InvalidOperationException(
                    "Stale wallet revision in reward status.");
            }

            verifiedStatus = status;

            // Một điểm duy nhất chấp nhận server wallet.
            if (wallet != null)
                wallet.TryApply(status);

            if (status.AlreadyGranted)
                SetMessage(
                    "Q01 đã nhận. Bút toán: " +
                    status.LedgerTransactionId);
            else if (!status.QuestCompleted)
                SetMessage(
                    "Q01 chưa hoàn thành; không có quyền nhận.");
            else
                SetMessage("Q01 đã hoàn thành. Có thể nhận thưởng.");
        }
        catch (OperationCanceledException)
        {
            // Hủy callback ở client không rollback server.
        }
        catch (Exception error)
        {
            if (IsCurrent(
                generation, token, capturedAccount))
            {
                verifiedStatus = null;
                ShowUnknown(
                    "Chưa xác minh được quyền. Hãy tra cứu lại.");
                Debug.LogWarning(
                    "[Q01] status error: " +
                    error.GetType().Name, this);
            }
        }
        finally
        {
            if (IsCurrent(
                generation, token, capturedAccount))
            {
                refreshing = false;
                bool requested = refreshAgain;
                refreshAgain = false;

                if (requested)
                    RequestRefresh();
                else
                    UpdateButtons();
            }
        }
    }

    private void OnClaimClicked()
    {
        // async void chỉ nằm tại điểm bắt sự kiện UI.
        _ = SendClaimAsync();
    }

    private async Task SendClaimAsync()
    {
        if (gateway == null ||
            lifetime == null ||
            verifiedStatus == null ||
            !SameScope(verifiedStatus) ||
            !verifiedStatus.QuestCompleted ||
            verifiedStatus.AlreadyGranted ||
            refreshing || claiming)
            return;

        claiming = true;
        UpdateButtons();

        int generation = viewGeneration;
        CancellationToken token = lifetime.Token;
        string capturedAccount = accountId;
        IQuestRewardGateway capturedGateway = gateway;
        string capturedSeason = seasonId;
        string capturedQuest = questId;

        // Một mã riêng cho lần gửi. KHÔNG dùng làm khóa
        // cấp quà; backend vẫn dedupe bằng M01/Q01/P01.
        string requestId = Guid.NewGuid().ToString("N");

        try
        {
            QuestClaimReply reply =
                await capturedGateway.ClaimAsync(
                    capturedSeason,
                    capturedQuest,
                    requestId,
                    token);

            if (!IsCurrent(
                generation, token, capturedAccount))
            {
                // Callback đến muộn là bằng chứng vòng đời,
                // KHÔNG phải một sự kiện cấp tiền mới.
                Debug.Log(
                    "[Q01] IgnoredStaleCallback request=" + requestId);
                return;
            }

            if (reply == null ||
                !string.Equals(
                    reply.AccountId, capturedAccount,
                    StringComparison.Ordinal) ||
                !string.Equals(
                    reply.RequestId, requestId,
                    StringComparison.Ordinal) ||
                !string.Equals(
                    reply.SeasonId, capturedSeason,
                    StringComparison.Ordinal) ||
                !string.Equals(
                    reply.QuestId, capturedQuest,
                    StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    "Claim reply scope mismatch.");
            }

            // KHÔNG gọi wallet.Gold += 100.
            // Kể cả Granted/AlreadyGranted đều recheck.
            verifiedStatus = null;
            SetMessage(
                "Đã có phản hồi. Đang đối chiếu sổ server...");
        }
        catch (OperationCanceledException)
        {
            // Request có thể đã commit; query khi mở lại.
        }
        catch (Exception error)
        {
            if (IsCurrent(
                generation, token, capturedAccount))
            {
                verifiedStatus = null;
                SetMessage(
                    "Chưa rõ kết quả R. Đang kiểm tra lại...");
                Debug.LogWarning(
                    "[Q01] claim uncertain: " +
                    error.GetType().Name, this);
            }
        }
        finally
        {
            if (IsCurrent(
                generation, token, capturedAccount))
            {
                claiming = false;
                refreshAgain = false;
                RequestRefresh(); // GET authoritative status.
            }
        }
    }

    private void UpdateButtons()
    {
        if (claimButton != null)
            claimButton.interactable =
                verifiedStatus != null &&
                verifiedStatus.QuestCompleted &&
                !verifiedStatus.AlreadyGranted &&
                !refreshing && !claiming;

        if (retryButton != null)
            retryButton.interactable =
                gateway != null &&
                lifetime != null &&
                !refreshing && !claiming;
    }

    private void ShowUnknown(string message)
    {
        SetMessage(message);

        if (claimButton != null)
            claimButton.interactable = false;

        if (retryButton != null)
            retryButton.interactable =
                gateway != null && lifetime != null &&
                !refreshing && !claiming;
    }

    private void SetMessage(string message)
    {
        if (statusText != null)
            statusText.text = message;
    }
}
```

### 8.3. Đọc code theo tình huống R1 đến muộn

- Trên desktop khi mất kết nối, panel có thể `OnDisable` hoặc `Bind` lại theo account/session; `Invalidate()` tăng `viewGeneration` và cancel token. Trong chế độ thử, ánh xạ các nhãn R1/R2/R3 của kịch bản với request IDs thực tế do `Guid.NewGuid()` tạo trong log correlation, không dùng nhãn test làm khóa nghiệp vụ.
- Khi callback R1 nằm trong hàng chờ và trở lại, `IsCurrent(...)` trả **false**; **không** gọi `wallet.TryApply`, không hiển thị toast “đã cộng thêm”, không tăng HUD update count.
- Trên mobile C2, R2/R3 tra được entitlement `M01:Q01:P01` đã có `X05`; GET status trả verified `Gold=150` và revision hiện tại. `VerifiedWalletState` không phát thêm event khi snapshot giống nhau.
- Nếu desktop còn mở panel của **cùng P01** mà callback R1 tới, vẫn không được coi response như phép cộng vàng. Một response hợp lệ ở panel active cũng chỉ dẫn tới **GET status**; việc hủy/đổi generation là phòng ngừa lỗi UI stale, không phải điều kiện để backend idempotent.
- Nếu P02 đăng nhập khi R1 của P01 còn chờ, `Bind(P02 gateway, "P02")` làm response P01 vô hiệu ở panel; server gateway xác thực P02 bằng session P02, không nhận quyền P01.
- Kết nối `C1` hoặc `C2` **không xuất hiện trong business key** hay phép cộng tiền; nó chỉ được log để lần theo lifecycle.

**Không dựa vào `CancellationToken` như bằng chứng server hủy giao dịch.** Cancel thường chỉ tác động yêu cầu/callback client. Nếu POST đã được backend commit thì mạng ngắt vẫn không hoàn tiền; khi mở app phải hỏi server.

### 8.4. Những giới hạn có chủ ý của ví dụ panel

- `OnApplicationFocus(true)`/`OnApplicationPause(false)` và refresh token/auth expiry có thể được đặt trong app-level coordinator, gọi `RequestRefresh()` khi app resume. Đừng quên cold start và mở lại panel; code hiện đã refresh ở `OnEnable` và `Bind`.
- `ClaimReply` trong code kiểm account/request/season/quest; production nên kiểm thêm `EntitlementKey`, outcome, phiên bản giao thức và dữ liệu wallet nếu cần, và xác thực chữ ký/session ở gateway. Server vẫn là source of truth.
- `GetStatus` có thể trả snapshot cũ nếu đi qua replica chưa đồng bộ; phải có revision consistency hoặc read-after-write guarantee. Chỉ riêng client `TryApply` không sửa được backend stale reads khi đây là snapshot đầu của phiên.
- Hai callbacks resume gần nhau có thể yêu cầu refresh nối tiếp; nên gộp/debounce và giới hạn retry/backoff khi triển khai sản phẩm.
- Mã ví dụ dựa trên `Task`/`async` với giả định gateway hoàn thành trên **Unity main thread**. Nếu adapter dùng `ConfigureAwait(false)`, threadpool hoặc native callbacks, bắt buộc dispatch về main thread trước khi đụng `TMP_Text`, `Button`, `UnityEngine.Object`.
- `Time.timeScale`, màu button và animation không thay đổi quyền đã nhận. Tắt panel/hủy scene không phải rollback ledger.
- `BindAccount` làm wallet unknown khi đổi account. Nếu login lại cùng account nhưng gateway/session mới, panel generation vẫn reset; app-level coordinator nên làm rõ khi nào wallet cache được phép tái sử dụng cho UI, nhưng **nút claim vẫn phải GET mới**.
- Các thao tác `try/catch`, error taxonomy và auth refresh cần được bổ sung trong gateway thật; không đưa auth token vào logger hoặc hard-code secret trong Unity project.

## 9. Chuyển scene, Netcode và đối tượng player

Trong bản thử Unity cần chạy **hai phiên ứng dụng riêng** (desktop, mobile hoặc hai Player builds giả lập theo nhóm). Máy chủ mô phỏng có thể là một process độc lập phục vụ cả hai. Không chạy hai đối tượng P01 trong một Editor rồi suy đó là hai đăng nhập thật khi chưa cô lập auth/scene/network lifetime.

### 9.1. Sơ đồ scene đề xuất

```text
Bootstrap
  AccountSessionService (scene-persistent)
  RewardGatewayFactory (theo auth token)
  VerifiedWalletState (cùng account scope)
  NetworkSessionManager (nếu tích hợp Netcode)
        |
        v
Lobby / QuestBoard
  PlayerNetworkObject (spawn theo kết nối có thẩm quyền)
  QuestClaimPanel
  WalletHudView
        |
     LoadScene/Disconnect/Re-login
        v
QuestBoard lần 2
  PlayerNetworkObject mới theo session/connection mới
  QuestClaimPanel mới và subscription mới
  HUD mới bind lại VerifiedWalletState đúng account
```

**NetworkObject và wallet không phải một thứ:** trong Netcode for GameObjects hay một giải pháp netcode khác, player object có ownership/network object ID/session lifecycle tùy framework. Sau disconnect C1/reconnect C2, **network object mới** có thể được tạo, nhưng account P01 và key `M01:Q01:P01` không đổi. Không lưu quyền nhận bền vững trên `NetworkObjectId` hoặc ClientId dễ thay đổi.

### 9.2. Quy tắc vòng đời bắt buộc

- `AccountSessionService` quản lý ID đã xác thực, thông báo đổi account/session, cung cấp gateway hợp lệ; không giữ một gateway P01 rồi đưa cho panel P02.
- `QuestClaimPanel` subscribe nút trong `Awake`, remove trong `OnDestroy`; invalidate pending request trong `OnDisable`, `Bind`.
- `WalletHudView` subscribe `BalanceVerified` trong `OnEnable`, unsubscribe trong `OnDisable`. Khi scene được mở lại, không nhân đôi listener.
- App-level `WalletState` gắn đúng account, không phụ thuộc instance `NetworkObject`. Khi đổi account phải invalidate trước khi render.
- Khi Netcode player despawn, **không xóa ledger X05**; việc spawn/despawn là lifecycle network/gameplay, không phải transaction ví.
- Nếu server gửi wallet snapshot qua Netcode state, phải có **account scope + wallet revision** và quyền sở hữu rõ. Client không tin message của peer khác như xác nhận cộng tiền.
- Không để UI ở scene cũ còn giữ reference tới TMP_Text/UI Image đã Destroy rồi callback gọi tiếp; generation guard và hủy listeners phải được kiểm bằng log.

### 9.3. Bằng chứng network-object cần ghi

| Mốc | Log cần có | Đọc như thế nào |
| --- | --- | --- |
| Desktop C1 mở QuestBoard | `Account=P01`, player net object/owner ID, scene generation | Object thuộc phiên desktop |
| Desktop C1 disconnect | Net object despawn/disconnect event, scene/view invalidation | Không đổi ledger/wallet |
| Mobile C2 login | `Account=P01`, connection mới C2, object/owner ID mới nếu có | Không tạo entitlement mới |
| R2 trả X05 | Snapshot wallet 150/revision, HUD bound P01 | Không cộng lần hai |
| Desktop callback R1 muộn | R1, view generation cũ, `IgnoredStaleCallback` | Không cập nhật C2/không thêm X05 |
| Mobile R3 | C2, R3, `AlreadyGranted X05` | Không có HUD delta +100 |
| P02 login | `Account=P02`, quest incomplete, own net object | Không nhìn thấy/nhận X05 của P01 |

Nếu framework/transport không hiển thị ClientId trực tiếp trong mọi log, tạo **correlation ID của session** ở gateway/scene. Không suy account identity từ NetworkObjectId hoặc connection index; các ID này có thể được cấp lại ở phiên sau.

## 10. Các đường lỗi phải có câu trả lời trước khi bàn giao

| Tình huống | Trạng thái phía server | Client/UI nên làm |
| --- | --- | --- |
| R1 commit, response lost | X05 đã lưu, P01=150 | Chưa rõ → GET status; không POST cấp tiền local |
| C1 disconnect | X05 vẫn tồn tại | Hủy callback UI đời cũ, giữ trạng thái chưa xác minh cho lần sau |
| R2 từ C2 | AlreadyGranted X05 | HUD nhận verified 150; không +=100 |
| R1 callback đến sau trên desktop | **Không phát sinh transaction** | Bỏ qua callback stale; log reason |
| R3 từ C2 | AlreadyGranted X05 | Vẫn 150, không phát thêm HUD balance update |
| Hai requests đến đồng thời | Một giao dịch thắng unique | Trả Granted/AlreadyGranted, cả hai cùng một txn cuối |
| P02 chưa hoàn thành Q01 | Không có entitlement hợp lệ cho P02 | NotEligible; không đọc ví P01 |
| Logout P01, login P02 khi đang GET | Không làm đổi backend ledger | Chặn status P01 khỏi view P02 |
| HTTP timeout trước khi biết commit | Có thể đã hoặc chưa commit | Recheck trước retry; retry được server idempotent |
| Status API cũng lỗi | Không xác minh được | Disable claim, hiển thị “Thử lại” |
| Client crash sau server commit | X05 vẫn có | Cold start GET status và wallet 150 |
| Server crash giữa check và commit | Transaction rollback hoặc commit nguyên vẹn | Truy vấn DB; không có “ledger đã có nhưng wallet chưa cộng” |
| Duplicate callback từ SDK | Không là request/giao dịch mới | Generation guard; revision guard HUD |
| Sai mùa hoặc quest | Key khác hoặc không eligible | Không biến M01/Q01 thành quyền mặc định cho mọi mùa |
| Wallet replica chậm | Có thể thấy revision cũ | Version-aware status/strong read/đối soát, không overwrite snapshot mới |

**Không hiển thị “Nhận thưởng thất bại, hãy bấm thêm để nhận 100”** khi request có thể đã commit. Thông điệp đúng là **“Chưa rõ kết quả, đang kiểm tra lại”** hoặc **“Đã nhận (X05)”** sau xác minh.

## 11. Test tách ba lớp: logic, tích hợp và Player

- **Unit tests:** khóa nghiệp vụ, điều kiện P02, duplicate sends, concurrency trong fake server, wallet revision dedup, toán học 50+100.
- **Integration tests:** backend thật dùng DB unique + transaction, retry qua network faults, GET consistency, auth identity, native/transport errors. Fake model không chứng minh phần này.
- **Play Mode Unity:** panel enable/disable, scene transitions, network object spawn/despawn, callback trễ, HUD listeners và revision guards.
- **Player tests:** hai phiên Unity độc lập, Windows/mobile hoặc đúng thiết bị mục tiêu, Wi‑Fi/cellular disconnect/reconnect, app suspend/kill/relaunch, asset/scene loads, Profiler/logs.

### 11.1. NUnit tests cho fake server

```csharp
using System.Threading.Tasks;
using NUnit.Framework;

public sealed class Q01EntitlementTests
{
    private static FakeQuestRewardServer NewServer()
    {
        var server = new FakeQuestRewardServer();
        server.Seed("P01", 50, "M01", "Q01");
        server.Seed("P02", 0, null, null);
        return server;
    }

    [Test]
    public void ThreeRequestIds_OneLedgerAndOneHundredGold()
    {
        var server = NewServer();

        QuestClaimReply first =
            server.Claim("P01", "M01", "Q01", "R1");

        QuestClaimReply second =
            server.Claim("P01", "M01", "Q01", "R2");

        QuestClaimReply third =
            server.Claim("P01", "M01", "Q01", "R3");

        Assert.AreEqual(ClaimOutcome.Granted, first.Outcome);
        Assert.AreEqual(
            ClaimOutcome.AlreadyGranted, second.Outcome);
        Assert.AreEqual(
            ClaimOutcome.AlreadyGranted, third.Outcome);

        Assert.AreEqual("X05", first.LedgerTransactionId);
        Assert.AreEqual("X05", second.LedgerTransactionId);
        Assert.AreEqual("X05", third.LedgerTransactionId);

        Assert.AreEqual(
            1, server.CommittedCount("P01", "M01", "Q01"));
        Assert.AreEqual(
            150L,
            server.GetStatus(
                "P01", "M01", "Q01").ServerGoldBalance);
    }

    [Test]
    public void P02_QuestNotCompleted_IsNotEligible()
    {
        var server = NewServer();

        QuestClaimReply denied =
            server.Claim("P02", "M01", "Q01", "P02-R1");

        Assert.AreEqual(
            ClaimOutcome.NotEligible, denied.Outcome);

        Assert.AreEqual(
            0, server.CommittedCount("P02", "M01", "Q01"));

        Assert.AreEqual(
            0L,
            server.GetStatus(
                "P02", "M01", "Q01").ServerGoldBalance);
    }

    [Test]
    public void SameRevision_DoesNotEmitExtraHudUpdate()
    {
        var server = NewServer();
        var wallet = new VerifiedWalletState();
        wallet.BindAccount("P01");

        int updates = 0;
        wallet.BalanceVerified += (gold, revision) => updates++;

        Assert.IsTrue(wallet.TryApply(
            server.GetStatus("P01", "M01", "Q01")));
        Assert.AreEqual(50, wallet.Gold);
        Assert.AreEqual(1, updates);

        server.Claim("P01", "M01", "Q01", "R1");

        Assert.IsTrue(wallet.TryApply(
            server.GetStatus("P01", "M01", "Q01")));
        Assert.AreEqual(150, wallet.Gold);
        Assert.AreEqual(2, updates);

        // R2/R3 chỉ trả lại cùng revision hiện tại.
        server.Claim("P01", "M01", "Q01", "R2");
        server.Claim("P01", "M01", "Q01", "R3");

        Assert.IsFalse(wallet.TryApply(
            server.GetStatus("P01", "M01", "Q01")));
        Assert.AreEqual(150, wallet.Gold);
        Assert.AreEqual(2, updates);
    }

    [Test]
    public void WalletRejectsSnapshotFromOtherAccount()
    {
        var server = NewServer();
        var wallet = new VerifiedWalletState();
        wallet.BindAccount("P02");

        QuestRewardStatus p01 =
            server.GetStatus("P01", "M01", "Q01");

        Assert.IsFalse(wallet.TryApply(p01));
        Assert.IsFalse(wallet.IsVerified);
    }

    [Test]
    public void NearSimultaneousRequests_CommitOnce()
    {
        var server = NewServer();

        Task<QuestClaimReply> a = Task.Run(
            () => server.Claim("P01", "M01", "Q01", "R1"));

        Task<QuestClaimReply> b = Task.Run(
            () => server.Claim("P01", "M01", "Q01", "R2"));

        Task.WaitAll(a, b);

        Assert.AreEqual(
            1, server.CommittedCount("P01", "M01", "Q01"));
        Assert.AreEqual(
            150L,
            server.GetStatus(
                "P01", "M01", "Q01").ServerGoldBalance);

        Assert.AreEqual(
            "X05", a.Result.LedgerTransactionId);
        Assert.AreEqual(
            "X05", b.Result.LedgerTransactionId);
    }
}
```

**Cảnh báo về test concurrency:** `Task.Run` chạy hai request gần nhau trong giả lập dùng `lock`. Kết quả **request nào thắng có thể khác**, nhưng transaction và balance phải bất biến. Unit test này không chứng minh DB transaction distributed, queue redelivery hay server restarts; cần integration test nhiều process và failure injection riêng.

### 11.2. Bộ test Player/UI cần lập

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **U1** | R1 commit nhưng response bị mất | Server 150, X05; client trạng thái chờ |
| **U2** | Đóng/mở app sau bước 1 | Cold start GET X05/150, không cộng mới |
| **U3** | Disconnect C1, đăng nhập C2 | Account P01 giữ entitlement, connection thay đổi |
| **U4** | R2 replay | Same X05, HUD verified 150 |
| **U5** | R1 callback cũ đến trễ sau khi view bị hủy | IgnoredStaleCallback, không cập nhật HUD C2 |
| **U6** | R3 replay lần nữa | Vẫn một X05, không extra balance event |
| **U7** | Hai POST gần đồng thời từ hai máy | Chỉ một ledger unique và một cộng 100 |
| **U8** | P02 chưa hoàn thành Q01 | NotEligible, không nhận quyền P01 |
| **U9** | Chuyển scene rồi mở lại QuestBoard | Nút/UI subscribe một lần, verified status lại |
| **U10** | Đổi P01→P02 khi GET đang chờ | Response P01 bị loại bỏ |
| **U11** | R2 timeout nhưng backend đã trả X05 | GET đối chiếu, không đoán đã fail |
| **U12** | Server trả status account/season/quest sai | Fail closed, không bật nút |
| **U13** | Duplicate callbacks với cùng revision | HUD không phát BalanceVerified hai lần |
| **U14** | Server restart sau commit | X05/wallet vẫn bền vững nếu database thật |
| **U15** | Netcode player object đổi ID sau reconnect | Quyền vẫn theo account, không theo object ID |
| **U16** | Background/resume hoặc app kill khi claim | Recheck khi trở lại, không lost reward/double grant |
| **U17** | Audio/VFX kết thúc trễ | Không tự cộng vàng khi animation/toast xong |
| **U18** | Profile hai Player trên device | Không leak subscriptions/GC hay spam GET trong Update |

Ngoài các phép kiểm tự động, cần **bằng chứng hai cửa sổ Player/thiết bị riêng**, server logs cùng correlation IDs, ảnh màn hình trạng thái chờ trước nối lại và snapshot ví đã xác minh sau mỗi bước.


## 12. Dựng đường thử kết nối để thu được bằng chứng tái lập

Một bài bàn giao chất lượng phải **có thể chạy lại**, không chỉ có mã tham khảo. Sắp xếp mô hình test:

```text
Machine/Process A:  Fake/real test backend
  Auth fixture, QuestProgress, EntitlementLedger, Wallet
  Fault injector: drop response AFTER commit
  Replay responder: returns existing X05
  Server trace: account/season/quest/request/txn/balance/revision

Machine/Process B:  Unity Player desktop
  Auth as P01, connection C1
  QuestBoard panel + Wallet HUD
  Queued callback R1 can be released late

Machine/Process C:  Unity Player mobile
  Auth as P01, connection C2
  QuestBoard panel + Wallet HUD
  Retry as R2 and R3
```

Nếu không có ba máy vật lý, có thể chạy nhiều **process độc lập** trên hai thiết bị thử, miễn từng client có scene lifecycle, auth session/connection và log tách biệt. Không giả lập C1/C2 bằng cách đổi một biến trên cùng một panel rồi coi đó là reconnect thật.

### 12.1. Fault injection có kiểm soát

Để tái tạo “commit nhưng response lost”, phải làm cho lỗi xảy ra **sau khi server commit thành công**:

```text
R1 arrives (P01/M01/Q01)
  ├─ Auth P01 verified
  ├─ Progress Q01 completed
  ├─ INSERT ledger X05 + Wallet +100 ATOMIC
  ├─ COMMIT persists
  └─ DROP response to desktop C1 [fault injector]

Observed:
  Server log: committed X05, wallet=150
  Desktop UI: no success response; UNKNOWN/PENDING
```

**Không** đóng socket trước khi request tới server rồi gọi tình huống đó là R1. Nếu socket mất trước commit, không có dữ kiện chứng minh X05. Cần chặn **response delivery** ở gateway/test proxy hoặc fault injection server **sau commit**, và ghi rõ fault code/time. **Không** ghi hai lần X05 trong ledger chỉ để mô phỏng replay.

R2/R3 phải có **request IDs khác** R1; server trả lại entitlement/ledger hiện có. Với callback R1 late, tạo một **hàng đợi callback phía desktop** hoặc một fake network adapter giữ response đã nhận nhưng chưa dispatch tới UI, rồi giải phóng sau khi C2 đã xác minh R2. Khi phát callback này, **không gọi `Claim` trên server lần nữa**.

### 12.2. Kịch bản từng bước: hành động, ảnh chụp, truy vấn

| Bước | Lệnh thử / sự kiện | Bằng chứng ngay sau bước |
| --- | --- | --- |
| **Trước 1** | Seed P01=50, Q01 completed M01, ledger rỗng | Snapshot DB: balance 50, count=0, completion true |
| **1** | Desktop C1 gửi R1, server commit X05 rồi drop response | Server log X05 +100, balance 150; desktop `PENDING/UNVERIFIED`; chụp màn hình trước reconnect |
| **2** | Ngắt C1, unload/đóng QuestBoard hoặc app | Log disconnect và `viewGeneration` invalidated; ledger vẫn X05, balance 150 |
| **3** | Mobile C2 login P01, gửi R2, response replay X05 `ok` | Trạng thái verified 150; log R2 liên kết X05; 0 txn mới |
| **4** | Desktop xử lý callback cũ R1 `ok` từ queue | Log `IgnoredStaleCallback` hoặc callback chỉ dẫn recheck, không HUD +100; không server POST mới |
| **5** | Mobile C2 gửi R3, response replay X05 `ok` | Verified balance 150; cùng X05; không thêm HUD delta |
| **Kết thúc** | GET status/DB count đối chiếu P01/M01/Q01 | Đúng một X05, sum reward=100, final P01=150 |

**Cảnh báo về thời điểm chụp:** ảnh màn hình desktop `PENDING` ở bước 1 **không chứng minh** server chưa cấp thưởng. Nó chỉ chứng minh client chưa có phản hồi xác minh. Bằng chứng X05 và số dư **150** nằm trong **server ledger/wallet**, còn màn hình là một mảnh bằng chứng riêng về UI xử lý kết nối.

### 12.3. Ma trận trace mong đợi với request và số dư

| Bước | Business key | Request | Ledger record mới? | Transaction được truy chiếu | Số dư server P01 | Ghi chú |
| ---: | --- | --- | --- | --- | ---: | --- |
| 0 | M01:Q01:P01 | — | 0 | — | **50** | Q01 đã hoàn thành |
| 1 | M01:Q01:P01 | **R1** | **+1** | **X05** | **150** | Commit, response lost |
| 2 | M01:Q01:P01 | **Không có** | **0** | X05 đã tồn tại | **150** | Disconnect C1 |
| 3 | M01:Q01:P01 | **R2** | **0** | **X05** | **150** | C2 replay, `ok` |
| 4 | M01:Q01:P01 | **R1 cũ** | **0** | **X05** | **150** | Local late callback; **không POST mới** |
| 5 | M01:Q01:P01 | **R3** | **0** | **X05** | **150** | C2 replay, `ok` |

**Kiểm tổng:** `100 vàng × 1 bút toán = 100 vàng phát sinh`. `50 + 100 = 150 vàng`. Có **3 lần gửi claim riêng** (R1, R2, R3), **1 late callback** của R1, **1 bút toán X05**, **không có** X06/X07 do replay. `C2` không được nhận riêng thêm 100 chỉ vì C1 có callback `ok`.

### 12.4. Ghi hai bộ log và đối chiếu bằng correlation IDs

Ví dụ **mẫu log dự kiến** (không phải kết quả chạy thực tế):

```csv
step,account,device,connection,request,client_event,business_key,server_txn,server_balance,applied_hud_balance
1,P01,desktop,C1,R1,claim_pending,M01:Q01:P01,X05,150,unknown
2,P01,desktop,C1,,disconnect,M01:Q01:P01,X05,150,unknown
3,P01,mobile,C2,R2,verified_replay,M01:Q01:P01,X05,150,150
4,P01,desktop,C1,R1,ignored_stale_callback,M01:Q01:P01,X05,150,unchanged
5,P01,mobile,C2,R3,verified_replay,M01:Q01:P01,X05,150,unchanged
```

**Giải thích các cột:** `server_txn` trong dòng 2/4 là **trạng thái ledger được đối chiếu**, không phải giao dịch được phát ở dòng đó. `server_balance` trong dòng 4 được lấy từ trạng thái xác minh/server trace, **không** phải từ callback UI tự ý khai báo. `applied_hud_balance=unchanged` nghĩa không có lần áp số dư mới, không có cộng thêm vàng. Dùng một field riêng `new_ledger_insert`/`server_operation` trong log thật để tránh người đọc nhầm một record được tham chiếu với một insert mới.

Để đối chiếu, mỗi dòng client nên liên kết `requestId`, `accountId`, `sceneGeneration`, `viewGeneration` và `walletRevision` với dòng server tương ứng. Callback trễ R1 phải có cùng ID đã gửi ở bước 1. Có thể hiển thị một **session epoch** riêng trong log, nhưng không biến session epoch thành khóa nghiệp vụ.

### 12.5. Kiểm server bằng truy vấn độc lập với client

Ví dụ SQL kiểm sau bài:

```sql
-- Có đúng một record cho quyền P01 trong M01/Q01.
SELECT COUNT(*) AS ledger_count,
       SUM(amount) AS total_gold
FROM quest_reward_ledger
WHERE account_id = 'P01'
  AND season_id = 'M01'
  AND quest_id = 'Q01';

-- Kỳ vọng: ledger_count=1, total_gold=100.

SELECT ledger_txn_id, amount
FROM quest_reward_ledger
WHERE account_id = 'P01'
  AND season_id = 'M01'
  AND quest_id = 'Q01';

-- Kỳ vọng: X05, 100.

SELECT gold_balance
FROM wallet
WHERE account_id = 'P01';

-- Kỳ vọng: 150.
```

Schema là **minh họa của bài**; nhóm có backend thật phải thay tên bảng/cột tương ứng, không chạy SQL nguyên xi lên database production khi chưa review. Với fake server, dùng `GetStatus`/`CommittedCount` thay cho SQL và log kết quả.

## 13. Kiểm thử cạnh tranh R1/R2 và tài khoản P02 trên bản sao dữ liệu

### 13.1. Hai request gần đồng thời: có thể khác request thắng

Tạo một **bản sao seed** với P01=50, Q01 completed, chưa có ledger. Gửi R1 và R2 gần đồng thời từ hai client đã xác thực cùng P01:

```text
        R1                    R2
         |                     |
         v                     v
       backend transaction / unique constraint
                       |
                 Một request thắng
                       |
                INSERT ledger X05
                wallet 50 -> 150
                       |
       +---------------+---------------+
       |                               |
  Granted X05                  AlreadyGranted X05
       |                               |
       +------ GET verified wallet ------+
                        150
```

Có lần R1 commit trước, có lần R2 commit trước. **Điều kiện đạt không phải “R1 luôn thắng”**; điều kiện đạt là **duy nhất một bản ghi sổ và đúng một lần tăng 100 vàng**. Nếu dùng in-memory fake ở mục 6, lock bảo toàn trong một process; nếu dùng server thật, cần chạy hai process/request gần nhau để kiểm unique constraint/transaction.

**Không cộng chồng hai ca:** ca R1 response-lost tuần tự và ca R1/R2 đồng thời là **hai lần chạy trên hai bản sao seed riêng**. Không dùng ledger từ ca trước khiến ca concurrency chỉ còn AlreadyGranted rồi báo “đã kiểm thử race”.

### 13.2. P02 chưa hoàn thành Q01

Ở một bản sao fixture, đăng nhập **P02** (chưa hoàn thành Q01 trong M01) bằng credential P02 và thử claim:

- Server phải suy ra account **P02 từ auth**, không lấy P01 từ một field tự khai trong payload.
- `QuestCompleted=false` ⇒ `NotEligible`, **không** có record `M01:Q01:P02`.
- Phải kiểm **P02 không bị cấp 100 vàng**, không truy cập/hiển thị entitlement X05 của P01.
- Số dư P02 không được nêu trong dữ kiện thực hành, vì vậy chỉ kiểm **trước = sau**; nếu fake fixture đặt 0 vàng thì vẫn 0 chỉ là **giá trị test riêng**, không phải số gốc của câu chuyện.
- Khi P02 login sau P01 trên cùng thiết bị, view generation mới bỏ mọi callback P01; wallet state đổi scope, UI hiển thị “chưa xác minh” tới khi GET P02.

Thử thêm trường hợp client cố gửi `"account":"P01"` trong body khi auth là P02; backend vẫn phải xử lý theo P02, không nhận quyền P01. Không tin một NetworkObject ID hoặc connection C2 làm bằng chứng account.

### 13.3. Restart, retry và tính bền vững

Test unit fake server chỉ giữ dữ liệu trong RAM. Nếu muốn **bàn giao một bản chạy thật**, thêm:

- Khởi động lại backend **sau khi commit X05 nhưng trước response**; ledger và wallet phải còn sau restart.
- Gửi R2 sau restart; phải trả AlreadyGranted/X05 và số dư 150.
- Gửi hai requests đến hai backend nodes khác nhau; unique constraint chung quyết định.
- Gây lỗi ghi wallet đúng lúc ghi ledger: transaction phải **rollback cả hai** hoặc commit cả hai. Nếu wallet tách dịch vụ, outbox/consumer idempotent phải đối soát.
- Kiểm read-after-write: R2 không được GET balance 50 nếu đã trả Granted/AlreadyGranted và dữ liệu chưa nhất quán, trừ khi UI có cơ chế Pending Sync rõ và không ghi đè revision mới.
- Test auth token hết hạn, đổi account, mất mạng, mở lại app, scene unload và callback late.

## 14. Hồ sơ bàn giao Unity: phải kèm chứng cứ chứ không chỉ gửi build

Một thư mục hoặc hồ sơ bàn giao tham khảo:

```text
handoff/Q01-once-only/
  README-handoff.md            [mô tả phiên bản và cách tái hiện]
  build-manifest.txt           [Unity/Netcode/backend, commit, hashes]
  player-desktop-build/        [artifact cho desktop nếu được tạo]
  player-mobile-build/         [artifact cho mobile nếu được tạo]
  evidence/
    desktop-C1-pending.png     [screenshot trước reconnect]
    mobile-C2-verified.png     [screenshot verified 150]
    server-ledger-X05.csv      [bằng chứng unique key]
    server-wallet-P01.csv      [balance 50/150 theo mốc]
    client-desktop.log         [R1 pending/disconnect/late ignored]
    client-mobile.log          [R2/R3 replay]
    backend.log                [txn commit/replay/correlation]
    test-run-summary.md        [pass/fail + lỗi còn lại]
```

Đây là **danh sách artifact người học cần tự tạo khi chạy thực hành**, không có nghĩa các file/build kể trên đã tồn tại hoặc bài này đã thực hiện build. Không để auth token, mật khẩu, certificate private key hoặc dữ liệu cá nhân thật trong hồ sơ. Với binary phát hành, ghi hash/checksum và nguồn build/revision để đối chiếu.

### 14.1. Nội dung bắt buộc của build manifest

| Hạng mục | Cần ghi |
| --- | --- |
| Game và bài | Hành Trình Sao, `M01/Q01`, `thu-lai-quyen-q01` |
| Unity Editor | Chính xác version được dùng để build |
| Backend/Scripting | Mono hoặc IL2CPP và API compatibility level |
| Netcode/Transport | Package, transport version, mode host/dedicated |
| Client platforms | Desktop OS/architecture, mobile OS/architecture |
| Backend revision | Server build ID, database schema migration |
| Content | Quest config Q01, reward amount 100 và season M01 |
| Scene setup | Bootstrap, QuestBoard, Reload/second session |
| Connection setup | C1 desktop, C2 mobile, account P01 |
| Fault injection | Drop response **after commit**, release R1 late |
| Evidence IDs | R1, R2, R3, X05 và entitlement key |
| Build verification | Checksums, install/launch instructions, logs |
| Result | PASS/FAIL, blocker, known issues, reproduction steps |

Không tự gán một version Unity/Netcode nếu chưa có bản build thật; mỗi nhóm điền bằng dữ liệu từ project của mình. Trong QA, chạy lại cùng backend seed/snapshot, game configs và điều kiện mạng để bảo đảm kết quả có thể so sánh.

### 14.2. Tiêu chí nghiệm thu khách quan

| Tiêu chí | PASS nếu | FAIL nếu |
| --- | --- | --- |
| Khóa quyền | Một key `M01:Q01:P01` có tối đa một ledger record | Dùng C1/R1 làm khóa cấp thưởng |
| Ledger | Chỉ `X05`, reward 100, count=1 | Có bút toán thứ hai do R2/R3 |
| Balance P01 | 50 → 150 sau bước 1, còn 150 qua bước 5 | 250/350 hoặc 50 cuối ca |
| Response lost | UI chờ xác minh, không cộng tiền tại client | Báo thành công và +=100 từ nút bấm |
| Retry C2 | R2/R3 tham chiếu X05, không tạo txn mới | Mỗi retry thêm 100 |
| Late callback C1 | Không update HUD của view/session khác | Callback cũ tạo cộng vàng hoặc lỗi destroyed UI |
| Session/scene | Rebind đúng account, không double subscriptions | HUD nhiều sự kiện từ một snapshot |
| P02 chưa completed | NotEligible, balance không đổi | P02 nhận entitlement P01 |
| Concurrency | R1/R2 một insert, một increment dù ai thắng | Hai inserts hoặc wallet +200 |
| Backend durability | X05 vẫn tồn tại qua restart nếu test production | Restart reset ledgers |
| Build evidence | Có Player logs + backend logs + DB status | Chỉ có screenshot màu nút |
| Performance | Không spam network/persistent leak; đo đúng target | Request mỗi frame, callback rò rỉ sau scene |

Một bản demo đẹp nhưng thiếu truy vấn server hoặc không có log khi response bị mất **chưa đủ bằng chứng để bàn giao PASS**. Ngược lại, một HUD ở trạng thái “Đang xác minh” trong khi server đã commit là **hành vi đúng** cho đến khi nhận được status authoritative.

## 15. Bài thực hành cuối: `thu-lai-quyen-q01`

### 15.1. Đề bài

Bạn tham gia nhóm bàn giao bản **Unity Hành Trình Sao**. P01 có **50 vàng**, đã hoàn thành **Q01 trong mùa M01**. Quyền nhận được xác định theo **mùa + nhiệm vụ + tài khoản**, mỗi quyền tạo tối đa **một bút toán 100 vàng**. Máy chủ mô phỏng dùng hai client desktop/mobile, C1/C2 là mã kết nối có thể thay đổi.

Theo bảng năm bước của mục 2: **R1 commit X05 nhưng response lost**, sau đó desktop C1 disconnect; mobile C2 gửi **R2** trả replay X05; desktop nhận callback **R1 cũ** muộn; mobile gửi **R3** trả replay X05. Callback R1 muộn **không phải giao dịch mới**.

**Nhiệm vụ thực hành:**

1. Vẽ sơ đồ nguồn sự thật giữa Unity UI, gateway, auth, quest progress, entitlement ledger và wallet. Chỉ ra nơi duy nhất có quyền cộng 100 vàng.
2. Lập bảng trace từng bước, ghi `M01:Q01:P01`, request (hoặc không có request), X05, số insert mới và số dư server. Không biến sự kiện UI thành giao dịch nghiệp vụ.
3. Chụp trạng thái **PENDING/UNVERIFIED** ở desktop sau bước 1 và trước khi C1 reconnect/đóng ứng dụng; ghi vì sao server đã 150 dù client chưa có response.
4. Đóng/mở lại app và chạy R2/R3 trên C2; yêu cầu xác minh từ server. Báo số lần HUD thật sự đổi số dư, phân biệt initial verified 50, transition 150 và redraw khi scene enable.
5. Khi desktop xử lý callback R1 cũ ở bước 4, kiểm `viewGeneration`/account scope và xác nhận C2 không nhận thêm 100 vàng.
6. Trên **bản sao seed riêng**, gửi R1/R2 gần như đồng thời. Chứng minh một record unique dù request thắng có thể khác.
7. Đăng nhập P02 chưa hoàn thành Q01 bằng auth riêng, thử claim và thử fake payload P01; chứng minh P02 không nhận nhầm entitlement của P01.
8. Chuyển scene/relogin, kiểm network player object/owner IDs mới và listener HUD không bị nhân đôi.
9. Tạo log bàn giao: client desktop, client mobile, backend, ledger/status/wallet, màn hình pending, manifest build, kết quả Unit/Play/Player tests.
10. Đánh dấu rõ những phần đã **chạy thật trên Player/backend** và những phần mới **kiểm bằng giả lập/logic**. Không viết “đã pass thiết bị thật” nếu chưa có log thực.

### 15.2. Tự đối chiếu — lời giải theo từng bước

**Câu 1.** Backend có quyền cấp: xác minh account từ auth, xác minh P01 hoàn thành Q01/M01, ghi unique ledger `(M01,Q01,P01)` và cộng 100 trong giao dịch atomic. Gateway/UI chỉ gửi yêu cầu và hiển thị. `PlayerPrefs`, scene object, HUD event, `NetworkObjectId`, connection C1/C2 và request R1/R2/R3 đều không có quyền trực tiếp cấp vàng.

**Câu 2 — Trace và số dư chính xác:**

| Bước | Request mới tại server | Trạng thái bút toán | Balance sau bước |
| ---: | --- | --- | ---: |
| Trước 1 | — | Chưa có X05 | **50** |
| **1** | **R1** | **Commit X05**, một lần cộng +100 | **150** |
| **2** | Không | Ledger X05 giữ nguyên | **150** |
| **3** | **R2** | **Replay X05**, không insert | **150** |
| **4** | **Không** — callback cũ của R1 | Không transaction mới | **150** |
| **5** | **R3** | **Replay X05**, không insert | **150** |

**Câu 3.** Desktop `PENDING/UNVERIFIED` là đúng vì response `lost`, dù server đã commit X05. Phải chụp UI đang chờ trước khi nối lại và đối chiếu cùng mốc server log `wallet=150`; không suy từ UI rằng chưa được cấp. Nếu UI mất mạng, hiển thị “Chưa rõ kết quả, sẽ kiểm tra lại”.

**Câu 4.** Sau cold start/resume, `GET status` xác minh `AlreadyGranted=true`, `LedgerTransactionId=X05`, `ServerGoldBalance=150`. HUD nếu đã xác minh 50 ở đầu ca thì **chỉ có một lần thay đổi số dư 50→150**. Nếu C2 mở như một client mới và lần xác minh đầu là 150 thì nó có **một lần hiển thị snapshot 150**, không có “+100” thứ hai. Redraw UI khi đổi scene **không phải** bút toán và không được tính như delta.

**Câu 5.** Callback R1 từ C1 đến muộn phải bị bỏ nếu view đã hủy/rebind account/session khác. Nếu một view của P01 còn sống và nhận nó, chỉ được recheck server; tuyệt đối không cộng từ response. Vì R1 **không phải POST mới** ở bước 4, server ledger vẫn có một X05 và C2 vẫn 150.

**Câu 6.** Hai request mới đến gần đồng thời phải bị chặn bởi transaction/unique key. Một request là `Granted X05`, request còn lại là `AlreadyGranted X05` hoặc kết quả idempotent tương đương; **thứ tự người thắng không xác định**. Kết quả chung: một record, 100 vàng, số dư 150. Dùng bản sao seed riêng để không bị ảnh hưởng bởi ca trước.

**Câu 7.** P02 chưa hoàn thành Q01 trong M01 ⇒ server trả **NotEligible**, không có `M01:Q01:P02`, số dư P02 **không tăng** (không cần biết số ban đầu). Auth P02 không có quyền khai là P01 để nhận X05.

**Câu 8.** C1/C2 và NetworkObject IDs có thể đổi khi disconnect/relogin, còn business key P01/M01/Q01 không đổi. Đăng ký/hủy callback và HUD listeners đúng `OnEnable/OnDisable/OnDestroy`, dùng scene/view generation; verified snapshot cùng wallet revision không phát thêm balance event.

**Câu 9.** Hồ sơ đủ tối thiểu: manifest phiên bản và cách cài bản Unity, log riêng desktop/mobile, log server commit/replay, truy vấn ledger count=1/X05/amount=100, wallet P01 final=150, ảnh Pending trước reconnect và Verified sau replay, ma trận test/known issues. Bỏ credentials/secrets khỏi log.

**Câu 10.** Unit tests kiểm mô hình một process; Play Mode kiểm Unity scene/HUD; Player tests kiểm kết nối thật trên target; integration tests DB kiểm unique transaction/restart. Không thay thế bằng một ảnh HUD hay fake `lock` test khi cần bằng chứng backend durable.

### 15.3. Checklist tự chấm trước khi bàn giao

- [ ] Chỉ có một key `M01:Q01:P01` và một bút toán `X05`.
- [ ] Số dư P01 **50 ban đầu, 150 sau bước 1 và 150 cuối bước 5**.
- [ ] R1/R2/R3 khác mã gửi nhưng không làm tăng số lần grant.
- [ ] Bước 4 là **late callback R1**, không phải POST mới.
- [ ] Có screenshot PENDING sau commit/lost response và trước reconnect.
- [ ] Có test concurrency gần đồng thời chạy **trên bản sao dữ liệu**.
- [ ] P02 chưa hoàn thành Q01 không nhận vàng, không dùng entitlement P01.
- [ ] HUD chỉ nhận wallet snapshot verified và lọc revision, không tự cộng.
- [ ] Đóng/mở ứng dụng hoặc chuyển scene không làm mất X05 hay nhân đôi listener.
- [ ] Có log player network object/account/session lifecycle sau đăng nhập lại.
- [ ] Có build manifest, backend logs, kết quả test và blocker nếu còn.
- [ ] Phân biệt rõ bằng chứng đã chạy trên thiết bị với phần giả lập.

**Kết quả cần đạt:** người học bàn giao được một bản thử Unity **Hành Trình Sao** có thể tái hiện đầy đủ `thu-lai-quyen-q01`, chứng minh bằng ledger/wallet và log rằng **Q01 của P01 trong M01 chỉ cấp một lần 100 vàng (X05)** dù R1 mất response, C1 ngắt kết nối, R2/R3 gửi lại và callback R1 về muộn; đồng thời kiểm được P02 không nhận nhầm quyền, HUD không cộng hai lần, scene/network player object không làm sai identity, và hồ sơ bàn giao đủ dữ liệu để nhóm khác tự kiểm chứng.
