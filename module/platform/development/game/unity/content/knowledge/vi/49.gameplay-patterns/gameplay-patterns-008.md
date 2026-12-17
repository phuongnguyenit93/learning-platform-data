# Hiển thị thưởng hằng ngày theo thời điểm máy chủ và kiểm tra lại quyền nhận khi mở ứng dụng

Một game Unity có thể tặng **30 pha lê mỗi ngày** khi người chơi đăng nhập. Trên điện thoại, người chơi đổi giờ hệ điều hành sang ngày mai; trên máy tính, họ đăng nhập cùng tài khoản và bấm **Nhận thưởng** gần như cùng lúc. Nếu game dùng `DateTime.Now.Date` và cờ `PlayerPrefs.SetInt("claimed", 1)` làm nguồn quyết định, cả hai máy có thể cấp quà trùng, hoặc một người chơi bị từ chối sau khi đổi múi giờ dù máy chủ đã sang ngày mới.

Bài thuộc chương **Mẫu gameplay Unity** của module **GAME_UNITY**. Ta xây luồng nhận thưởng gắn với scene, GameObject, UI, C#/`MonoBehaviour`, tài nguyên hiển thị và dữ liệu người chơi: **máy chủ xác định ngày, điều kiện và giao dịch cấp thưởng**, Unity chỉ **hiển thị trạng thái được xác minh** và gửi yêu cầu. Sau khi mở ứng dụng, mở lại panel, trở về từ nền hoặc mất mạng rồi kết nối lại, client **phải lấy trạng thái mới từ server** thay vì tin cache từ phiên trước.

Mục tiêu không chỉ là hiện một đồng hồ đếm ngược đẹp: người học cần thiết kế được **hợp đồng client–server**, chống cấp thưởng trùng, xử lý phản hồi đến muộn và kiểm thử trên Player build thiết bị đích. Các mốc UTC, số pha lê và quy tắc reset trong bài là **giả định minh họa của sản phẩm**, không phải mặc định của Unity hay một SDK dịch vụ cụ thể.

## 1. Phân biệt định nghĩa phần thưởng, quyền nhận và đồng hồ hiển thị

Có ba nhóm dữ liệu không được lẫn:

| Dữ liệu | Ai là nguồn sự thật? | Ví dụ |
| --- | --- | --- |
| **Định nghĩa phần thưởng** | Catalog phiên bản do game/backend quản lý | Ngày thưởng: 30 pha lê, icon tinh thể, localization key |
| **Quyền nhận** (*eligibility/claim state*) | Backend có thẩm quyền theo tài khoản và cửa sổ thưởng | `CanClaim = true`, `AlreadyClaimed = false`, `WindowId = 2026-12-15` |
| **Thời gian còn lại để hiển thị** | Dựa trên thời gian server trả về; client chỉ ước lượng để vẽ UI | “Còn 02:15 đến lần reset tiếp theo” |

Client có thể dùng `ScriptableObject` để định nghĩa **màu, icon, prefab VFX, text hoặc reward preview**, nhưng không lưu “tài khoản này đã nhận hôm nay” trên asset dùng chung. Trạng thái nhận thuộc **player account + reward window**, tương tự một inventory có số lượng từng người chơi, không phải thuộc toàn bộ item definition.

### 1.1. Những bất biến phải giữ

1. **Một tài khoản chỉ được cấp một lượt thưởng cho mỗi cửa sổ hợp lệ** theo chính sách game.
2. **Không nhận thưởng chỉ vì đồng hồ trên máy đã sang ngày.**
3. **Không cộng pha lê khi mới bấm nút**; chờ server xác nhận giao dịch hoặc đọc lại số dư đáng tin.
4. **Đóng app, đổi thiết bị, đổi timezone hay retry HTTP không được tạo lượt cấp trùng.**
5. **Đổi tài khoản phải hủy/ngắt kết quả đang chờ của tài khoản cũ** để không cập nhật UI của người mới đăng nhập.
6. **Khi mở lại app, UI không tin quyền nhận cũ**; phải gọi status API trước khi bật nút Nhận.
7. **Không tự xóa/cắt số dư** nếu lần đồng bộ thất bại; hiển thị trạng thái “chưa xác minh”, giữ dữ liệu do server quản lý.

Một UI có thể hiện dấu tích “đã nhận” dựa trên cache khi offline **nếu ghi rõ là trạng thái lần kiểm tra trước**, nhưng cache ấy **không được mở nút Nhận**. Nếu game hỗ trợ nhận thưởng offline thực sự, đó là một sản phẩm khác cần giao thức chứng thực, lịch đồng bộ và mô hình gian lận riêng; ví dụ này yêu cầu **xác nhận online**.

## 2. Thời gian server: chọn quy tắc reset trước khi viết code

“Thưởng hằng ngày” có ít nhất ba ý nghĩa:

| Chính sách | Cách tính | Điểm cần quyết định |
| --- | --- | --- |
| **Ngày UTC** | Mỗi cửa sổ từ 00:00:00 UTC tới trước 00:00:00 UTC hôm sau | Dễ nhất quán giữa khu vực, giờ reset địa phương thay đổi theo múi giờ |
| **Ngày theo timezone của sản phẩm** | Ví dụ 00:00 tại một timezone do đội chọn và backend áp dụng | Cần xử lý múi giờ, giờ mùa hè (DST) và thay đổi quy tắc |
| **24 giờ kể từ lần nhận cuối** | `nextEligibleAt = lastGrantedAt + 24h` | Không đồng nghĩa lịch ngày; UI không được ghi “reset 0 giờ” |

**Bài học này chọn ngày UTC** để ví dụ và test nhất quán: cửa sổ `2026-12-15` bắt đầu `2026-12-15T00:00:00Z`, kết thúc ngay trước `2026-12-16T00:00:00Z`. `WindowId` là **định danh bất biến của cửa sổ do server trả**, không phải ngày tự đoán bằng `DateTime.Now`.

Nếu game có thưởng theo chuỗi ngày liên tiếp (*streak*), cần định nghĩa thêm: bỏ lỡ một ngày có reset chuỗi không, ngày đầu tiên lấy mốc nào, có “giữ chuỗi” không, nhận vào phút cuối tính về ngày nào. **Tất cả do backend xử lý**; Unity chỉ hiển thị `StreakCount`/`RewardId` từ response.

### 2.1. Ví dụ UTC và giờ Việt Nam

Giả định ở server là **15/12/2026, 23:55 UTC**:

```text
Server now (UTC):    2026-12-15 23:55:00Z
Reward window ID:    2026-12-15
Next reset (UTC):    2026-12-16 00:00:00Z
Countdown:           00:05:00

Giờ Việt Nam (UTC+07:00) tương ứng:
                     2026-12-16 06:55:00+07:00
Lần reset kế tiếp:   2026-12-16 07:00:00+07:00
```

Nếu điện thoại chạy giờ Việt Nam đã hiển thị **ngày 16**, người chơi **không tự động được quyền của ngày UTC 16** khi máy chủ vẫn ở ngày UTC 15. Ngược lại, khi server qua 00:00 UTC, quyền cửa sổ mới được xác minh dù người chơi có đổi timezone sang khu vực khác.

**UTC không làm giờ địa phương vô dụng:** có thể chuyển mốc `NextResetUtcMs` sang timezone người chơi để trình bày “Đặt lại lúc 07:00” nếu muốn, nhưng sự chuyển đổi ấy **chỉ phục vụ hiển thị**. Không sử dụng `DateTime.Now.Date`, `DateTime.Today` hoặc timezone của client làm khóa chống nhận trùng.

### 2.2. Đồng hồ nào dùng cho mục đích gì?

- **Backend/server clock**: quyết định `WindowId`, trạng thái eligible, thời điểm claim commit và reset/streak. Máy chủ cần đồng bộ thời gian, giám sát skew giữa node, dùng UTC/timezone policy chung.
- **`ServerNowUtcMs` từ response**: mốc server mà client dùng làm cơ sở vẽ countdown. Gửi qua HTTPS cùng dữ liệu status; cần ghi thời điểm/semantics ở server.
- **`Time.realtimeSinceStartupAsDouble` của Unity**: đo *thời gian trôi qua* sau khi nhận status; không phụ thuộc `Time.timeScale` hay người chơi sửa giờ hệ điều hành. Vẫn phải làm mới khi quay lại ứng dụng.
- **`DateTimeOffset.UtcNow` trên client**: có thể dùng cho log chẩn đoán có ghi nguồn, **không** có quyền quyết định nhận thưởng.
- **`Time.time`/`WaitForSeconds`**: bị ảnh hưởng bởi time scale; không dùng làm nền cho đếm ngược reset khi gameplay pause nếu muốn đồng hồ vẫn chạy.

Countdown client chỉ **ước lượng**. Network latency giữa lúc server đóng gói response và lúc Unity nhận response làm mốc bị trễ một ít; app có thể bị background/suspend; timer hiển thị không thay thế request xác minh khi gần ranh giới ngày.

## 3. Hợp đồng API: status và claim là hai thao tác tách biệt

Một giao thức có thể định nghĩa như sau (tên endpoint **do dự án tự đặt**, không phải API Unity có sẵn):

```text
GET /v1/rewards/daily/status
  Yêu cầu: phiên xác thực hiện hành
  Trả về:
  {
    "windowId": "2026-12-15",
    "serverNowUtcMs": 1797378900000,
    "nextResetUtcMs": 1797379200000,
    "canClaim": true,
    "alreadyClaimed": false,
    "rewardId": "currency.crystal",
    "rewardAmount": 30,
    "streakCount": 4
  }

POST /v1/rewards/daily/claim
  Xác thực: account/session token trong cơ chế bảo mật
  Body:
  {
    "expectedWindowId": "2026-12-15",
    "requestId": "c937b...unique-per-attempt"
  }
  Trả về:
    Granted / AlreadyClaimed / WindowExpired /
    NotEligible / TemporarilyUnavailable
  + dữ liệu quyền nhận/số dư mới nếu đã commit
```

Các mốc epoch milliseconds là **minh họa theo cửa sổ UTC 15/12/2026**; service phải tạo giá trị từ đồng hồ server thật, không hard-code ngày trong ứng dụng. Client có thể đưa `expectedWindowId` để phòng claim vào một ngày khác lúc request tới server, **nhưng server không được tin field này**: phải tự tính cửa sổ hợp lệ ở thời điểm xử lý.

**Không đưa `rewardAmount` trong request để server cộng đúng số đó.** Server tra catalog/chính sách thưởng hiện hành; client chỉ yêu cầu nhận **quyền hợp lệ**. Metadata reward/ảnh preview có thể đến từ asset, nhưng ledger phải ghi loại và số thưởng đã thực sự cấp theo quy tắc backend.

### 3.1. “Mở ứng dụng” cần gọi lại status khi nào?

Các điểm kiểm tra tối thiểu:

1. Sau khi **đăng nhập/xác định tài khoản**, trước khi UI cho phép bấm Nhận.
2. Khi **mở panel Daily Reward** lần đầu hoặc mở lại sau khi đã đóng.
3. Khi ứng dụng **từ nền quay về**, hoặc WebGL tab được focus lại (có thể có hai callback; cần chống request trùng).
4. Khi **server reset window** theo đồng hồ ước tính, dùng một lần refresh thay vì tự đặt `CanClaim = true`.
5. Sau khi **claim trả thành công, AlreadyClaimed, lỗi không chắc chắn hoặc timeout** để đối chiếu quyền nhận/số dư.
6. Khi **đổi tài khoản**, đổi session hoặc nhận tín hiệu server từ hệ thống entitlement/inventory.

Có thể cache một status trong bộ nhớ để hiển thị **lần xác minh gần nhất**, nhưng mỗi khi mở app từ cold start, phải **đợi server** trước khi bật nút. Nếu request chưa trả, ghi “Đang kiểm tra...”/“Chưa thể xác minh”, không mặc định `canClaim = true`.

### 3.2. Trạng thái UI không trùng với phản hồi HTTP

```text
CLOSED / UNINITIALIZED
    │ Open App / Open Panel / Resume
    ▼
CHECKING_STATUS
    ├─ thất bại ─► UNVERIFIED (disable claim; retry)
    └─ server status hợp lệ
            ├─ CanClaim ───────► AVAILABLE
            ├─ AlreadyClaimed ─► CLAIMED
            └─ NotEligible ────► LOCKED / NEXT_RESET

AVAILABLE ─► USER_CLAIM ─► CLAIM_PENDING
                               ├─ Granted ───────┐
                               ├─ AlreadyClaimed ┤
                               ├─ WindowExpired ─┤
                               ├─ Timeout/Unknown ┤
                               └─ Other error ───┘
                                                  ▼
                                            RECHECK_STATUS
                                                  │
                                         chỉ sau đồng bộ:
                                          AVAILABLE / CLAIMED
```

Phản hồi claim thành công **không bắt buộc dẫn đến tăng số pha lê hiển thị một cách cộng tay**. Nếu server trả số dư đã commit thì UI có thể dùng snapshot có version; cách an toàn, dễ hiểu trong bài là **refresh inventory/status** sau claim. Một request timeout có thể đã được commit trên server, nên không nói “chắc chắn thất bại” và càng không tự gửi một lượt cấp mới khác mà không có idempotency.

## 4. Backend cấp thưởng đúng một lần: ledger và transaction

Để bảo đảm mỗi tài khoản nhận một lần cho một cửa sổ, **backend** cần lưu trạng thái bền vững. Một ràng buộc duy nhất tối thiểu:

```text
UNIQUE(account_id, reward_program_id, window_id)
```

Nhờ đó hai thiết bị dùng chung tài khoản gửi hai POST cùng lúc vẫn không tạo hai bản ghi claim. Nếu có nhiều chương trình daily reward, thêm `reward_program_id` để tránh vô tình chặn nhau. Cần xác định account ID từ **authentication** của server, không từ một chuỗi `accountId` do client tự nhập.

### 4.1. Giao dịch cấp thưởng minh họa

```text
BEGIN TRANSACTION
  Xác thực account và quyền tham gia chương trình thưởng
  serverNow = trusted backend clock
  currentWindow = RewardPolicy(serverNow)

  nếu expectedWindowId khác currentWindow:
       trả WindowExpired, không cộng thưởng

  nếu đã tồn tại ledger(account, program, currentWindow):
       trả AlreadyClaimed cùng trạng thái đã cấp

  nếu account chưa đủ điều kiện:
       trả NotEligible, không cộng thưởng

  ghi claim record duy nhất với ràng buộc UNIQUE
  tra rewardAmount và rewardId từ server-side catalog
  cộng 30 pha lê vào wallet/inventory của account
  cập nhật streak và reward state theo policy
COMMIT

Trả Granted + inventory/entitlement snapshot đã commit
```

Nếu dùng một cơ sở dữ liệu hỗ trợ transaction, **claim record và cộng số dư phải commit atomically**. Nếu wallet nằm ở dịch vụ khác, cần mô hình **transactional outbox/consumer idempotent hoặc orchestration được thiết kế rõ**; đừng ghi claim “đã nhận” rồi HTTP cộng pha lê bên ngoài thất bại khiến người chơi mất quà.

**Không chỉ khóa nút UI** để chống trùng: hai thiết bị, reconnect, retry proxy và callback đến muộn vẫn có thể tạo request song song. **Không chỉ dedupe theo requestId**: hai thiết bị tạo hai request IDs khác nhau cho cùng một ngày. Khóa nghiệp vụ `(account, program, window)` mới là rào chắn quan trọng.

### 4.2. Claim ngay tại ranh giới ngày

Giả sử status trước đó ghi `windowId = 2026-12-15`, nhưng tới server thì đã là `2026-12-16T00:00:02Z`:

- Backend **không** âm thầm cấp ngày 16 theo status cũ, vì người chơi có thể không hiểu mình vừa nhận của ngày nào.
- Backend trả `WindowExpired` và status mới; client hiển thị quyền ngày 16 rồi người chơi chủ động bấm lại nếu hợp lệ.
- Nếu request đã đến và được xử lý **trước** ranh giới ngày, ledger ghi ngày 15; status sau đó có thể hiển thị ngày 16 đã mở. **Hai ngày riêng biệt** có thể đều hợp lệ nếu chính sách cho phép, không gọi đó là “cấp trùng cùng ngày”.

Nếu server có nhiều node, chính sách cửa sổ và việc đọc thời điểm giao dịch phải thống nhất, tránh hai node tính hai ngày khác nhau vì timezone/skew. Sử dụng thời gian từ nguồn đáng tin và điều kiện transaction phù hợp với hệ thống.

### 4.3. Mất phản hồi sau khi server đã commit

```text
Client POST claim(day=15)
     │
     ▼
Backend commit ledger + 30 pha lê thành công
     │
     ╳ Response bị mất / app bị kill
     │
Client mở lại
     ▼
GET status từ backend: day 15 AlreadyClaimed = true
GET balance: đã tăng 30 pha lê đúng một lần
     │
     ▼
UI hiện "Đã nhận" và số dư mới
```

**Không lấy việc không thấy response để suy server chưa commit.** Đây là lý do mục tiêu “kiểm tra lại quyền nhận khi mở ứng dụng” quan trọng: GET status phải đọc **trạng thái bền vững**, và ledger phải chịu được callback/POST trùng. Nếu GET cũng lỗi, UI vẫn ở trạng thái **chưa xác minh**.

## 5. Kiến trúc Unity: gameplay chỉ sử dụng kết quả đã xác minh

```text
Bootstrap / AccountService
          │ current authenticated account
          ▼
IDailyRewardGateway (adapter HTTP/SDK riêng)
          │ GET status / POST claim
          ▼
DailyRewardPanel (MonoBehaviour của scene/UI)
          ├─ TMP_Text: trạng thái, giờ reset, reward preview
          ├─ Button: Nhận / Thử lại
          └─ countdown dùng server time + monotonic elapsed
          │
          ▼
Server reward policy + transactional ledger
          └─ authoritative account inventory/wallet
                      │
                      ▼
           InventoryService/HUD refresh
```

**Quyền sở hữu:**

- **Backend:** điều kiện nhận, cửa sổ, streak, loại và lượng thưởng, đồng bộ account, ghi ledger và số dư.
- **Gateway:** xác thực request, parse JSON, timeout/retry/backoff, xử lý HTTP status, map error, không gọi trực tiếp Unity UI từ worker thread.
- **Panel:** hiển thị snapshot đã nhận và gửi ý định claim; không tự cập nhật `PlayerPrefs.claimedDay` như một quyền.
- **Inventory HUD:** hiển thị số dư từ nguồn đã đồng bộ, không tự cộng “30” khi người dùng chạm màn hình.
- **Catalog ScriptableObject:** có thể giữ Sprite/icon/VFX/tooltip của phần thưởng, không giữ cờ `claimedToday` theo account.

Nếu một app có nhiều scene, chỉ giữ các service cần thiết xuyên scene; panel có thể bị Destroy mỗi lần đóng menu. Phải **unsubscribe/hủy request** khi panel mất hiệu lực để callback cũ không ghi text của GameObject đã Destroy.

## 6. C# thuần: thời gian UTC và countdown không phụ thuộc giờ máy

Ví dụ `DailyRewardClock.cs` chứa quy tắc ngày UTC dùng cho **unit test** và hàm tính countdown từ status server. Hàm tạo cửa sổ sẽ được dùng ở **backend logic hoặc mô phỏng**, **không được chạy ở client để tự cấp quyền**.

```csharp
using System;
using System.Globalization;

public static class DailyRewardClock
{
    // Quy tắc cửa sổ của bài: ngày UTC.
    // Chỉ backend dùng để QUYẾT ĐỊNH cửa sổ hợp lệ.
    public static string WindowIdUtc(DateTimeOffset serverNow)
    {
        return serverNow.ToUniversalTime().ToString(
            "yyyy-MM-dd", CultureInfo.InvariantCulture);
    }

    public static long NextUtcMidnightMs(
        DateTimeOffset serverNow)
    {
        DateTimeOffset utc = serverNow.ToUniversalTime();

        var startOfDay = new DateTimeOffset(
            utc.Year, utc.Month, utc.Day,
            0, 0, 0, TimeSpan.Zero);

        return startOfDay.AddDays(1).ToUnixTimeMilliseconds();
    }

    // elapsedSeconds lấy từ đồng hồ monotonic của Unity.
    // Kết quả CHỈ để hiển thị, không mở quyền nhận.
    public static int SecondsUntilReset(
        long serverNowUtcMs,
        long nextResetUtcMs,
        double elapsedSeconds)
    {
        if (nextResetUtcMs <= serverNowUtcMs ||
            double.IsNaN(elapsedSeconds) ||
            double.IsInfinity(elapsedSeconds))
            return 0;

        double elapsed = Math.Max(0, elapsedSeconds);
        double remainingMs =
            (double)nextResetUtcMs -
            serverNowUtcMs - elapsed * 1000.0;

        if (remainingMs <= 0)
            return 0;

        return (int)Math.Min(
            int.MaxValue, Math.Ceiling(remainingMs / 1000.0));
    }

    public static string FormatCountdown(int seconds)
    {
        if (seconds < 0) seconds = 0;

        int hours = seconds / 3600;
        int minutes = (seconds % 3600) / 60;
        int rest = seconds % 60;

        return string.Format(
            CultureInfo.InvariantCulture,
            "{0:D2}:{1:D2}:{2:D2}", hours, minutes, rest);
    }
}
```

**Tại sao không dùng `Time.timeScale`?** Khi game pause (`Time.timeScale = 0`), số giờ tới reset vẫn phải trôi theo thời gian thực. `Time.realtimeSinceStartupAsDouble` giúp đếm khoảng thời gian trong phiên; sau khi app resume cần lấy status lại vì thời gian có thể trôi qua ở nền và trạng thái có thể đã đổi bởi một thiết bị khác.

**Network latency:** nếu server gửi mốc tại thời điểm tạo response, countdown bắt đầu khi Unity nhận có thể chậm hơn thực tế vài trăm ms. Muốn ước lượng tốt hơn có thể lấy mẫu RTT/server timestamp hoặc ước lượng one-way delay, nhưng **không tăng độ chính xác của UI thành quyền nhận**. Gần reset, nút phải bị khóa và status phải refresh để server quyết định.

## 7. Contract C# của status và claim

Đặt `DailyRewardContracts.cs` trong runtime assembly. Đây là **contract do game định nghĩa**, chưa phải SDK HTTP hoàn chỉnh.

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

[Serializable]
public sealed class DailyRewardStatus
{
    public string WindowId;
    public long ServerNowUtcMs;
    public long NextResetUtcMs;

    public bool CanClaim;
    public bool AlreadyClaimed;

    public string RewardId;
    public int RewardAmount;
    public int StreakCount;
}

public enum DailyClaimOutcome
{
    Granted,
    AlreadyClaimed,
    WindowExpired,
    NotEligible,
    TemporarilyUnavailable
}

[Serializable]
public sealed class DailyClaimResult
{
    public DailyClaimOutcome Outcome;
}

public interface IDailyRewardGateway
{
    Task<DailyRewardStatus> GetStatusAsync(
        CancellationToken cancellation);

    Task<DailyClaimResult> ClaimAsync(
        string expectedWindowId,
        string requestId,
        CancellationToken cancellation);
}
```

**Ý nghĩa các field:**

- `WindowId` được backend tính theo chính sách; khóa nhận thưởng không dựa trên máy local.
- `ServerNowUtcMs` và `NextResetUtcMs` là epoch milliseconds từ backend; **phải dùng cùng đơn vị**. Không trộn Unix seconds với milliseconds.
- `CanClaim` và `AlreadyClaimed` là **snapshot có thời điểm**, có thể trở nên cũ sau khi mở trên thiết bị thứ hai.
- `RewardAmount` dùng để hiển thị; POST claim không tin lượng đó, backend tự tra catalog.
- `StreakCount` là kết quả server; nếu đổi reward plan, cần version/ID quy tắc và migration.
- `requestId` là mã tracing/idempotency cho một attempt; dedupe nghiệp vụ vẫn cần unique `(account, program, window)` trong database.

Trong sản phẩm thật, gateway còn cần **session token, account scope, status/error code có kiểu, request correlation ID, timeout và retry policy**. Không dùng URL/token cố định hay lưu raw authentication headers vào Unity Console/analytics.

## 8. MonoBehaviour: hiển thị, làm mới lúc mở ứng dụng và chống callback cũ

Ví dụ `DailyRewardPanel.cs` sử dụng UI TextMeshPro và `UnityEngine.UI.Button`. Game-level bootstrap sẽ gọi `Configure(gateway)` với adapter đã xác thực đúng tài khoản; panel không tự tạo client HTTP trong `Update`.

Điểm quan trọng trong code:

- `OnEnable` luôn đưa panel vào trạng thái **chưa xác minh** và gọi GET status khi đã có gateway.
- `OnApplicationFocus(true)`/`OnApplicationPause(false)` yêu cầu GET lại; request đồng thời được **gộp**, không spam mỗi frame.
- `OnDisable` hủy token và tăng generation; phản hồi cũ không được sửa UI mới.
- Claim chỉ khi **status hợp lệ, còn trong cửa sổ, không có request đang chạy**.
- Sau mọi kết quả claim có thể quan sát, panel **GET lại** thay vì tự cộng thưởng.
- Countdown chỉ chạy ở UI; khi hết mốc, panel **khóa nút và GET lại** một lần cho cửa sổ cũ.

### 8.1. DailyRewardPanel.cs

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class DailyRewardPanel : MonoBehaviour
{
    [SerializeField] private TMP_Text statusText;
    [SerializeField] private TMP_Text countdownText;
    [SerializeField] private Button claimButton;
    [SerializeField] private Button retryButton;

    private IDailyRewardGateway gateway;
    private CancellationTokenSource lifetime;
    private DailyRewardStatus status;

    private int generation;
    private bool refreshing;
    private bool claiming;
    private bool recheckRequested;

    private double snapshotAtRealtime;
    private double nextUiTick;
    private string expiredWindowRefreshSentFor;

    private void Awake()
    {
        if (claimButton != null)
            claimButton.onClick.AddListener(OnClaimClicked);

        if (retryButton != null)
            retryButton.onClick.AddListener(RequestRefresh);
    }

    public void Configure(IDailyRewardGateway service)
    {
        // Khi đổi account/service, loại kết quả request cũ.
        if (ReferenceEquals(gateway, service))
            return;

        gateway = service;
        InvalidateCurrentRequests();

        if (isActiveAndEnabled)
        {
            lifetime = new CancellationTokenSource();
            RequestRefresh();
        }
    }

    private void OnEnable()
    {
        generation++;
        lifetime = new CancellationTokenSource();

        status = null;
        refreshing = false;
        claiming = false;
        recheckRequested = false;
        ShowUnknown("Đang kiểm tra quyền nhận...");

        RequestRefresh();
    }

    private void OnDisable()
    {
        InvalidateCurrentRequests();
    }

    private void OnDestroy()
    {
        if (claimButton != null)
            claimButton.onClick.RemoveListener(OnClaimClicked);

        if (retryButton != null)
            retryButton.onClick.RemoveListener(RequestRefresh);
    }

    private void InvalidateCurrentRequests()
    {
        generation++;

        if (lifetime != null)
        {
            lifetime.Cancel();
            lifetime.Dispose();
            lifetime = null;
        }

        status = null;
        refreshing = false;
        claiming = false;
        recheckRequested = false;
        ShowUnknown("Chưa xác minh quyền nhận.");
    }

    private void OnApplicationFocus(bool hasFocus)
    {
        if (hasFocus && isActiveAndEnabled)
            RequestRefresh();
    }

    private void OnApplicationPause(bool isPaused)
    {
        if (!isPaused && isActiveAndEnabled)
            RequestRefresh();
    }

    // Có thể gọi từ OnEnable, nút Retry hoặc app resume.
    public void RequestRefresh()
    {
        if (!isActiveAndEnabled ||
            lifetime == null || gateway == null)
            return;

        if (refreshing || claiming)
        {
            recheckRequested = true;
            return;
        }

        _ = FetchStatusAsync();
    }

    private async Task FetchStatusAsync()
    {
        refreshing = true;
        status = null;
        ShowUnknown("Đang kiểm tra máy chủ...");

        int ticket = generation;
        CancellationToken token = lifetime.Token;
        IDailyRewardGateway requestGateway = gateway;

        try
        {
            DailyRewardStatus received =
                await requestGateway.GetStatusAsync(token);

            if (!IsCurrent(ticket, token))
                return;

            if (received == null ||
                string.IsNullOrWhiteSpace(received.WindowId) ||
                received.NextResetUtcMs <= received.ServerNowUtcMs ||
                received.RewardAmount < 0 ||
                received.StreakCount < 0 ||
                (received.CanClaim && received.AlreadyClaimed))
                throw new InvalidOperationException(
                    "Invalid daily reward status.");

            status = received;
            snapshotAtRealtime =
                Time.realtimeSinceStartupAsDouble;

            RenderStatus();
        }
        catch (OperationCanceledException)
        {
            // Panel bị đóng hoặc account/session đổi.
        }
        catch (Exception error)
        {
            if (IsCurrent(ticket, token))
            {
                status = null;
                ShowUnknown(
                    "Không thể xác minh. Hãy thử lại.");
                Debug.LogWarning(
                    "[DailyReward] status failed: " +
                    error.GetType().Name, this);
            }
        }
        finally
        {
            if (IsCurrent(ticket, token))
            {
                refreshing = false;

                if (recheckRequested)
                {
                    recheckRequested = false;
                    RequestRefresh();
                }
                else
                {
                    UpdateButtons();
                }
            }
        }
    }

    private bool IsCurrent(
        int ticket, CancellationToken token)
    {
        return this != null &&
            isActiveAndEnabled &&
            generation == ticket &&
            !token.IsCancellationRequested;
    }

    private int GetRemainingSeconds()
    {
        if (status == null)
            return 0;

        double elapsed = Math.Max(0,
            Time.realtimeSinceStartupAsDouble -
            snapshotAtRealtime);

        return DailyRewardClock.SecondsUntilReset(
            status.ServerNowUtcMs,
            status.NextResetUtcMs,
            elapsed);
    }

    private void Update()
    {
        if (status == null || refreshing || claiming)
            return;

        double now = Time.realtimeSinceStartupAsDouble;
        if (now < nextUiTick)
            return;

        nextUiTick = now + 0.25; // Không cấp phát text mỗi frame.
        int remaining = GetRemainingSeconds();

        if (countdownText != null)
            countdownText.text =
                DailyRewardClock.FormatCountdown(remaining);

        if (remaining == 0 &&
            expiredWindowRefreshSentFor != status.WindowId)
        {
            // Không tự bật quyền nhận khi hết countdown.
            expiredWindowRefreshSentFor = status.WindowId;
            status = null;
            ShowUnknown("Đang cập nhật cửa sổ thưởng...");
            RequestRefresh();
        }
        else
        {
            UpdateButtons();
        }
    }

    private void RenderStatus()
    {
        if (statusText != null)
        {
            statusText.text = status.AlreadyClaimed
                ? "Bạn đã nhận thưởng trong ngày này."
                : status.CanClaim
                    ? "Bạn có thể nhận thưởng."
                    : "Chưa đủ điều kiện nhận thưởng.";
        }

        if (countdownText != null)
            countdownText.text =
                DailyRewardClock.FormatCountdown(
                    GetRemainingSeconds());

        UpdateButtons();
    }

    private void UpdateButtons()
    {
        if (claimButton != null)
            claimButton.interactable =
                status != null &&
                status.CanClaim &&
                !status.AlreadyClaimed &&
                !refreshing &&
                !claiming &&
                GetRemainingSeconds() > 0;

        if (retryButton != null)
            retryButton.interactable =
                lifetime != null &&
                gateway != null &&
                !refreshing &&
                !claiming;
    }

    private void ShowUnknown(string message)
    {
        if (statusText != null)
            statusText.text = message;

        if (countdownText != null)
            countdownText.text = "--:--:--";

        if (claimButton != null)
            claimButton.interactable = false;

        if (retryButton != null)
            retryButton.interactable = false;
    }

    private async void OnClaimClicked()
    {
        if (status == null ||
            !status.CanClaim ||
            status.AlreadyClaimed ||
            GetRemainingSeconds() <= 0 ||
            refreshing || claiming ||
            lifetime == null || gateway == null)
            return;

        claiming = true;
        UpdateButtons();

        int ticket = generation;
        CancellationToken token = lifetime.Token;
        string observedWindowId = status.WindowId;
        string attemptId = Guid.NewGuid().ToString("N");

        IDailyRewardGateway requestGateway = gateway;

        try
        {
            DailyClaimResult result =
                await requestGateway.ClaimAsync(
                    observedWindowId, attemptId, token);

            if (!IsCurrent(ticket, token))
                return;

            // KHÔNG tự cộng pha lê, kể cả khi Granted.
            status = null;

            if (statusText != null)
                statusText.text = result == null
                    ? "Chưa rõ kết quả, đang đối chiếu..."
                    : result.Outcome == DailyClaimOutcome.Granted
                        ? "Đang đồng bộ phần thưởng..."
                        : "Đang kiểm tra trạng thái mới...";
        }
        catch (OperationCanceledException)
        {
            // Request có thể đã commit trên server.
        }
        catch (Exception error)
        {
            if (IsCurrent(ticket, token))
            {
                status = null;
                ShowUnknown(
                    "Chưa rõ kết quả. Đang đối chiếu...");
                Debug.LogWarning(
                    "[DailyReward] claim uncertain: " +
                    error.GetType().Name, this);
            }
        }
        finally
        {
            if (IsCurrent(ticket, token))
            {
                claiming = false;
                recheckRequested = false;
                RequestRefresh(); // Đọc ledger/số dư server.
            }
        }
    }
}
```

### 8.2. Những giới hạn của bản minh họa

- Đây là **ví dụ UI/coordinator**, không phải mã backend hay HTTP adapter hoàn chỉnh. Adapter `IDailyRewardGateway` cần kết nối server thật, parse status/result, xác thực tài khoản và xử lý timeout/HTTP errors. Unity Editor fake gateway không chứng minh hệ thống chống gian lận.
- `Configure` được gọi sau `OnEnable` vẫn hoạt động: khi chưa có gateway, panel hiển thị “chưa xác minh”; khi được inject, panel tạo lifetime mới và GET status.
- Khi đổi account, `InvalidateCurrentRequests()` hủy và chặn callback cũ bằng `generation`; backend vẫn chịu trách nhiệm gắn giao dịch với account từ auth token và áp dụng idempotency.
- Hai callback `OnApplicationFocus(true)` và `OnApplicationPause(false)` có thể cùng xuất hiện lúc resume; cờ `recheckRequested` gộp để tránh nhiều request đồng thời, nhưng có thể tạo **hai request nối tiếp**. Production có thể debounce theo thời gian và chỉ giữ một refresh bắt buộc sau resume.
- `CancellationToken` là yêu cầu hủy **tại client**. Nó không bảo đảm POST đã bị hủy ở server; bởi vậy lần mở lại vẫn phải GET status, không thể “rollback” một claim đã commit.
- `Task` và `await` cần kiểm thử trên **Unity Player và API compatibility level đã chọn**. Adapter phải trả completion về **Unity main thread** trước khi code chạm `TMP_Text`, `Button`, `Time` hoặc `GameObject`. Nếu adapter tự dùng `ConfigureAwait(false)` hoặc worker thread, hãy dispatch rõ qua main-thread dispatcher/synchronization context phù hợp.
- `RenderStatus` chưa hiển thị icon VFX/amount/streak; các view này chỉ đọc `RewardId`, `RewardAmount`, `StreakCount` và catalog đã xác minh. Kết quả inventory/wallet cần refresh riêng sau claim.
- `Update()` chỉ vẽ countdown khoảng bốn lần/giây, **không gửi HTTP mỗi frame**. Nếu status trả về cho **cửa sổ đã hết hạn** vì latency, UI yêu cầu refresh rồi giữ nút khóa; phía server luôn có quyền quyết định cuối.
- Để không hiển thị trạng thái stale quá lâu khi tab nền, luôn GET khi focus/resume. Nếu server không phản hồi, giữ nút Nhận **disabled**.
- Ở production, cần xử lý error taxonomy, HTTP auth expiry/login, timeout có backoff, retry policy, localization và accessibility trên các thiết bị đích. Không log auth token, dữ liệu account nhạy cảm hoặc reward transaction receipt.

### 8.3. Đừng coi giao diện làm nguồn dữ liệu

Sai:

```csharp
// PHẢN VÍ DỤ: đặt trong một component có field playerCrystals.
// Đoạn này có thể biên dịch nhưng KHÔNG bảo đảm chống nhận trùng.
string today = System.DateTime.Now.ToString("yyyy-MM-dd");
if (PlayerPrefs.GetString("lastRewardDate", "") != today)
{
    playerCrystals += 30;
    PlayerPrefs.SetString("lastRewardDate", today);
}
```

Đoạn này **đúng kiểu dữ liệu nhưng sai về tính tin cậy**: nó ghép ngày trên máy, local save và tiền tệ vào một quyết định chỉ ở client. Đổi giờ máy, xóa PlayerPrefs hoặc dùng hai thiết bị đều tạo cơ hội nhận trùng; ngay cả khi lưu cả timestamp thay vì chuỗi, vấn đề **không được giải quyết** vì server chưa xác minh và commit giao dịch.

Đúng: UI đợi **status từ server**, POST yêu cầu claim có xác thực, server transaction commit **một lần theo tài khoản và cửa sổ**, rồi client refresh quyền nhận/điểm số mới.

## 9. Streak, danh sách quà, ngày bỏ lỡ và quyền nhận chưa sẵn sàng

Một bảng thưởng bảy ngày hay quay vòng lịch làm luật phức tạp hơn một nút nhận 30 pha lê.

### 9.1. Luật streak nên nằm ở backend

Ví dụ game chọn:

- Mỗi cửa sổ UTC nhận **một lần**, nếu nhận liên tiếp các ngày hợp lệ thì `streakCount` tăng.
- Nếu bỏ lỡ một ngày, lần nhận sau tính streak mới từ 1.
- Phần thưởng ngày thứ 7 theo bảng quay vòng; backend tính `rewardDayIndex`.
- Nếu đổi quy tắc sau phát hành, cần `rewardProgramVersion` và chính sách đối với người đang giữa chuỗi.

Những luật này là **giả định**; một game khác cho phép “freeze streak” hoặc nhận bù có thể có kết quả khác. Client không tự suy `streakCount++` sau khi người chơi nhấn, vì hai thiết bị hoặc callback retry có thể làm tăng hai lần.

### 9.2. Hiển thị phần thưởng mà không cấp quà trước

```text
Server response:
  windowId = 2026-12-15
  canClaim = true
  alreadyClaimed = false
  streakCount = 4
  rewardId = currency.crystal
  rewardAmount = 30

Unity UI:
  Icon = CrystalDefinition.Icon
  Text = "Nhận 30 pha lê"
  Nút Nhận = bật sau khi status hợp lệ
  Countdown = tính từ server time
```

UI có thể dựng preview từ `ScriptableObject`/Localization/Addressables; nếu icon chưa tải, hiện placeholder. **Không xóa/quên claim state** chỉ vì sprite, audio hoặc VFX load lỗi. Nếu người chơi tắt âm, phải có text và visual cue thể hiện đã nhận; nếu bật tùy chọn giảm chuyển động, không bắt buộc phát animation dài mới hoàn tất giao dịch.

### 9.3. Trạng thái chưa xác minh là một trạng thái sản phẩm hợp lệ

Bảng UI nên phân biệt:

| Trạng thái | Nút Nhận | Thông báo nên hiển thị |
| --- | --- | --- |
| Đang tải status | Tắt | “Đang kiểm tra quyền nhận...” |
| Sẵn sàng nhận theo server | Bật | “Nhận phần thưởng hôm nay” |
| Đã nhận trong cửa sổ | Tắt | “Đã nhận” + thời gian reset |
| Chưa đủ điều kiện | Tắt | Hướng dẫn điều kiện theo sản phẩm |
| Mất mạng, status không xác minh được | Tắt | “Không thể kiểm tra; thử lại khi có mạng” |
| Đã gửi claim nhưng không chắc kết quả | Tắt | “Đang đồng bộ; đừng bấm liên tục” |
| Cửa sổ đã đổi hoặc mã cũ hết hạn | Tắt, GET lại | “Đang cập nhật ngày thưởng...” |
| Đổi tài khoản | Tắt, xóa snapshot cũ | “Đang tải quyền cho tài khoản hiện tại” |

Đừng hiển thị “Nhận thất bại, thử trả lại 30 pha lê” khi chỉ có network timeout. Câu chữ phải mô tả **điều biết chắc** và cho đường retry an toàn, không gây hoang mang hoặc lừa người chơi bấm liên tục.

## 10. Kiểm thử unit: ngày UTC, timeout và hai thiết bị

Các unit tests dưới đây không kết nối server thật. Chúng kiểm quy tắc thời gian và minh họa **ràng buộc cấp một lần** trong một giả lập ledger; bản production cần unique database constraint/transaction và integration tests.

### 10.1. Fake ledger cho test logic (không dùng làm backend production)

```csharp
using System;
using System.Collections.Generic;

public sealed class DailyClaimLedgerModel
{
    // In-memory demo: production dùng DB UNIQUE(account, program, window)
    // và transaction cộng số dư một lần.
    private readonly HashSet<string> granted =
        new HashSet<string>(StringComparer.Ordinal);

    public DailyClaimOutcome TryClaim(
        string accountId,
        string requestedWindow,
        string currentWindow,
        bool eligible)
    {
        if (string.IsNullOrWhiteSpace(accountId) ||
            string.IsNullOrWhiteSpace(requestedWindow) ||
            string.IsNullOrWhiteSpace(currentWindow))
            return DailyClaimOutcome.NotEligible;

        if (!string.Equals(
            requestedWindow, currentWindow,
            StringComparison.Ordinal))
            return DailyClaimOutcome.WindowExpired;

        // Mã demo dùng separator cố định; trong DB thật,
        // lưu các cột riêng biệt với UNIQUE constraint.
        string key = accountId + "|" + currentWindow;

        if (granted.Contains(key))
            return DailyClaimOutcome.AlreadyClaimed;

        if (!eligible)
            return DailyClaimOutcome.NotEligible;

        granted.Add(key);
        return DailyClaimOutcome.Granted;
    }
}
```

Lưu ý: `HashSet` trong một process không chống được hai backend nodes, crash, restart hay việc cộng wallet ở hệ thống khác. Nó **chỉ minh họa khóa nghiệp vụ** trong unit test. Nếu chuyển code này vào production rồi gọi nhiều instance server, một account vẫn có thể nhận trùng; cần transaction/unique constraint bền vững và cơ chế đồng bộ inventory.

### 10.2. DailyRewardTests.cs

```csharp
using System;
using NUnit.Framework;

public sealed class DailyRewardTests
{
    [Test]
    public void UtcBoundary_IgnoresLocalTimezone()
    {
        DateTimeOffset inVietnam =
            new DateTimeOffset(2026, 12, 16, 6, 55, 0,
                TimeSpan.FromHours(7));

        Assert.AreEqual(
            "2026-12-15",
            DailyRewardClock.WindowIdUtc(inVietnam));

        DateTimeOffset nextReset = DateTimeOffset
            .FromUnixTimeMilliseconds(
                DailyRewardClock.NextUtcMidnightMs(inVietnam));

        Assert.AreEqual(
            new DateTimeOffset(2026, 12, 16, 0, 0, 0,
                TimeSpan.Zero),
            nextReset);
    }

    [Test]
    public void Countdown_UsesServerTimestampAndElapsedTime()
    {
        var serverNow = new DateTimeOffset(
            2026, 12, 15, 23, 55, 0,
            TimeSpan.Zero);

        long now = serverNow.ToUnixTimeMilliseconds();
        long reset = DailyRewardClock
            .NextUtcMidnightMs(serverNow);

        Assert.AreEqual(
            300,
            DailyRewardClock.SecondsUntilReset(now, reset, 0));

        Assert.AreEqual(
            240,
            DailyRewardClock.SecondsUntilReset(now, reset, 60));

        Assert.AreEqual(
            0,
            DailyRewardClock.SecondsUntilReset(now, reset, 301));
    }

    [Test]
    public void TwoDevices_OneGrantPerAccountAndWindow()
    {
        var ledger = new DailyClaimLedgerModel();

        Assert.AreEqual(
            DailyClaimOutcome.Granted,
            ledger.TryClaim(
                "G01", "2026-12-15",
                "2026-12-15", true));

        // Thiết bị thứ hai/HTTP retry có cùng quyền.
        Assert.AreEqual(
            DailyClaimOutcome.AlreadyClaimed,
            ledger.TryClaim(
                "G01", "2026-12-15",
                "2026-12-15", true));

        // Cùng loại thưởng nhưng tài khoản khác độc lập.
        Assert.AreEqual(
            DailyClaimOutcome.Granted,
            ledger.TryClaim(
                "G02", "2026-12-15",
                "2026-12-15", true));
    }

    [Test]
    public void WindowChanged_RejectsStaleRequest()
    {
        var ledger = new DailyClaimLedgerModel();

        Assert.AreEqual(
            DailyClaimOutcome.WindowExpired,
            ledger.TryClaim(
                "G01", "2026-12-15",
                "2026-12-16", true));

        Assert.AreEqual(
            DailyClaimOutcome.Granted,
            ledger.TryClaim(
                "G01", "2026-12-16",
                "2026-12-16", true));
    }

    [Test]
    public void IneligibleUser_CannotGrant()
    {
        var ledger = new DailyClaimLedgerModel();

        Assert.AreEqual(
            DailyClaimOutcome.NotEligible,
            ledger.TryClaim(
                "G01", "2026-12-15",
                "2026-12-15", false));
    }
}
```

**Bài test cần thêm:** server-side concurrent POST vào database thật, một node crash sau khi commit nhưng trước response, client đổi account khi status đang tải, app background giữa claim, ranh giới UTC trên hai server có clock skew, retry trên hai thiết bị, migration streak và kiểm inventory total sau mỗi lần.

## 11. Kịch bản kiểm thử trên Player và thiết bị thật

| Ca | Thao tác | Kết quả bắt buộc |
| --- | --- | --- |
| **T1** | Fresh launch khi online, chưa có status | Nút Nhận tắt cho đến khi server trả trạng thái |
| **T2** | Đổi giờ hệ điều hành thêm 2 ngày | Không mở thêm lượt claim; countdown dựa server time |
| **T3** | Đổi timezone trên điện thoại | Không đổi `WindowId`; chỉ text giờ địa phương thay đổi |
| **T4** | Login một account trên PC và phone, POST cùng cửa sổ | Chỉ **một ledger claim** và **một lần cộng quà** |
| **T5** | POST commit rồi chặn/mất response, kill app, mở lại | GET trả AlreadyClaimed; không cộng quà lần hai |
| **T6** | Status lấy trước 00:00 UTC, bấm sau mốc reset | Server trả WindowExpired/resolve; UI không nhận nhầm ngày |
| **T7** | Đang mở panel, app chạy qua UTC midnight | Đếm về 0, nút khóa, GET trạng thái cửa sổ mới |
| **T8** | Đưa app về nền, nhận trên máy khác, quay lại | Recheck server; máy cũ chuyển từ Available sang Claimed |
| **T9** | Offline khi mở app | Thông báo chưa xác minh, disable claim, retry sau mạng |
| **T10** | HTTP 401/token hết hạn hoặc đổi account giữa request | Không hiển thị entitlement account cũ; yêu cầu đăng nhập/refresh |
| **T11** | Server trả status không hợp lệ, thiếu WindowId/next reset | Fail closed, không bật nút claim |
| **T12** | Spam/double-tap nút Nhận trên touch/gamepad | UI không gửi hai request đang chạy; backend vẫn idempotent |
| **T13** | Đổi scene/hủy panel khi HTTP đang chờ | Không callback vào GameObject đã Destroy, không leak listener |
| **T14** | Tắt tiếng/giảm chuyển động, nhận thưởng | Text và số dư đúng; không phụ thuộc audio/animation để commit |
| **T15** | Máy có refresh rate/quality tier khác nhau | UI không đếm sai do `Time.timeScale`/FPS; không gọi GET mỗi frame |
| **T16** | Mở lại sau khi bỏ lỡ một ngày hoặc update reward plan | Streak và bảng thưởng khớp backend, không suy theo local cache |

**Kiểm thử thiết bị đích:** thử ít nhất Android/iOS thuộc phạm vi phát hành, WebGL nếu hỗ trợ, cùng một tài khoản được đồng bộ qua thiết bị theo quy định kiểm thử. Trên Android/iOS kiểm `OnApplicationPause`/`OnApplicationFocus` khi khóa màn hình, thông báo hệ thống, mạng Wi‑Fi ↔ di động và app bị OS kill. Trên WebGL kiểm tab blur/focus, browser cache, mạng mất giữa GET/POST và quyền riêng tư.

**Performance:** panel chỉ cần update chuỗi countdown ở nhịp thấp; dùng Unity Profiler xem GC allocations, Canvas rebuild và số request khi mở lại app. Đừng dùng một request status mỗi `Update` hay tạo coroutine trùng vô hạn mỗi lần focus. Backend cần giới hạn rate, timeout và retry có backoff để không bị đột biến tải tại thời điểm UTC midnight.

## 12. Bài thực hành: nhận 30 pha lê một lần mỗi ngày

### 12.1. Dữ kiện

Game co-op `SkyHarbor` có thưởng **30 pha lê mỗi cửa sổ ngày UTC**, reset **00:00 UTC**. G01 chơi trên **Android** và **Windows** với **cùng một tài khoản đã xác thực**. Server lưu ledger unique theo `(accountId, rewardProgramId, windowId)` và cộng pha lê trong cùng transaction. Mỗi trường hợp sau là một ca **độc lập** bắt đầu từ trạng thái riêng được nêu; không cộng chồng 30 pha lê giữa các ca nếu không có chỉ dẫn.

- **R1 – Hiển thị:** lúc `2026-12-15T23:55:00Z`, server trả `windowId=2026-12-15`, `canClaim=true`, `alreadyClaimed=false`, `nextReset=2026-12-16T00:00:00Z`. Android đang ở múi giờ Việt Nam UTC+07:00.
- **R2 – Đổi giờ máy:** sau khi nhận status của R1, người dùng chỉnh ngày trên Android tiến **hai ngày** nhưng server **chưa qua UTC midnight**.
- **R3 – Hai thiết bị:** Android và Windows cùng gọi claim cho cửa sổ `2026-12-15`, tạo **hai request IDs khác nhau**. Cả hai request đều tới backend; ban đầu ledger chưa có record ngày đó.
- **R4 – Mất phản hồi:** backend commit **một lượt 30 pha lê** cho G01 lúc `23:59:30Z` nhưng response bị mất. Android bị kill, mở lại lúc `23:59:45Z`.
- **R5 – Ranh giới ngày:** client còn status `2026-12-15` lúc `23:59:59Z` nhưng POST tới server lúc `2026-12-16T00:00:02Z`. Quy tắc backend yêu cầu `expectedWindowId` phải trùng cửa sổ hiện tại.
- **R6 – Quay lại từ nền:** sau khi G01 trên Windows đã claim, Android nằm nền; lúc được focus lại, UI Android vẫn cache trạng thái `CanClaim=true` cũ.
- **R7 – Offline:** app mở mới, không thể gọi status và chỉ còn snapshot của hôm qua.
- **R8 – Dữ liệu thử:** server ghi **60 lần gọi claim** cho một ngày, trong đó **48 request hợp lệ khác nhau từ 48 tài khoản đủ điều kiện**, **8 request lặp lại cửa sổ đã commit của các tài khoản đó**, **4 request không đủ điều kiện**. Giả định mỗi request hợp lệ đem lại tối đa một lượt 30 pha lê, các request không đủ điều kiện chưa từng được grant trong ngày đó.

**Yêu cầu:**

1. Với R1, tính countdown và giờ reset hiển thị ở Việt Nam. Có được tự dùng `DateTime.Today` để tính `CanClaim` không?
2. Với R2, việc chỉnh ngày máy có mở quyền nhận mới không? Đồng hồ countdown nên dựa trên hai mốc nào?
3. Với R3, tối đa bao nhiêu lần cộng pha lê và bao nhiêu record claim được commit? Vì sao `requestId` riêng chưa đủ chống trùng?
4. Với R4, sau khi mở lại ở 23:59:45Z, UI nên hiển thị điều gì trước và sau GET thành công? Có gửi lại để cộng thêm không?
5. Với R5, backend trả trạng thái gì? UI có được tự áp quyền cửa sổ 16 mà không hỏi server không?
6. Với R6 và R7, mô tả hành vi nút Nhận, status/error message và luồng thử lại.
7. Với R8, tính số lần grant hợp lệ, số request **không tạo quà mới**, và tổng pha lê cấp (giả định mỗi một trong 48 tài khoản chỉ có một lượt hợp lệ).
8. Vẽ sơ đồ `GameServices → gateway → DailyRewardPanel → backend ledger/wallet`, chỉ ra nơi khởi tạo SDK/HTTP và nơi giữ source of truth.
9. Đề xuất tối thiểu tám test từ T1–T16, gồm hai thiết bị, UTC boundary, background, đổi account, mất mạng và lỗi sau commit.
10. Giải thích tại sao Unit test với `HashSet` không thể thay transaction/unique constraint trên database khi game có nhiều server nodes.

### 12.2. Tự đối chiếu

**R1.** Countdown từ `23:55Z` tới `00:00Z` là **5 phút = 300 giây**. Giờ Việt Nam khi đó là **06:55 ngày 16/12**, reset hiển thị **07:00 ngày 16/12**. Ngày UTC của quyền nhận vẫn là `2026-12-15`, không phải ngày theo điện thoại.

**R2.** **Không mở quyền mới**: server vẫn ở cửa sổ `2026-12-15`. Countdown lấy `ServerNowUtcMs` và `NextResetUtcMs` của server, trừ khoảng elapsed từ đồng hồ monotonic của phiên; đổi `DateTime.Now` không được ảnh hưởng.

**R3.** **Một** ledger record cho G01/program/window và **một** lần cộng **30 pha lê**. Hai request IDs khác nhau không cùng khóa idempotency request; backend phải khóa theo **account+program+window** và transaction. Response thứ hai trả `AlreadyClaimed` hoặc kết quả idempotent tương đương, không grant lần nữa.

**R4.** Trước GET, UI là **“Đang kiểm tra/Chưa xác minh”**, nút Nhận tắt. Sau GET thành công cùng cửa sổ, trạng thái **đã nhận**, số dư server có **+30 pha lê** đúng một lần. Không tự cộng thêm; nếu callback claim lần trước đến sau khi panel bị destroy, nó cũng không được sửa UI.

**R5.** Backend trả `WindowExpired` cho `expectedWindowId=2026-12-15` vì cửa sổ hiện tại đã là `2026-12-16`. UI GET status mới rồi mới bật claim nếu eligible, không tự gửi “nhận ngày 16” từ status cũ.

**R6.** Khi resume, panel tắt nút khi đang kiểm tra, GET status theo account hiện hành. Vì đã claim trên Windows, server trả `AlreadyClaimed=true`; UI Android cập nhật dấu tích/score theo nguồn tin cậy, không cho nhận lại.

**R7.** Khi offline, snapshot hôm qua chỉ là **lần kiểm tra cuối**; không đủ điều kiện để mở nút. UI hiện “Không thể xác minh; thử lại khi có mạng”, giữ quyền từ snapshot đã biết cho những màn hình offline có chính sách rõ, nhưng **không tự cấp 30 pha lê**.

**R8.** Có **48 lượt grant hợp lệ**, **8 request lặp** và **4 request không đủ điều kiện**, nên **12 request không tạo quà mới**. Tổng pha lê `48 × 30 = 1.440`. Không lấy 60 × 30 hoặc 56 × 30 vì 8 lần lặp chỉ nhận kết quả đã commit.

**Câu 8.** Backend quản lý account/window/ledger/wallet; gateway adapter điều khiển HTTP/auth/retry, panel hiển thị status server và chống stale callbacks; GameServices cung cấp gateway/identity. ScriptableObject chỉ giữ reward preview/static settings, không giữ `claimedToday` chung.

**Câu 9.** Ví dụ test: (a) fresh open khi online; (b) giờ máy tiến hai ngày; (c) timezone đổi; (d) PC+Android claim đồng thời; (e) response mất sau commit; (f) claim qua 00:00 UTC; (g) resume sau claim trên thiết bị khác; (h) offline mở app; (i) auth đổi account; (j) scene/panel bị Destroy; (k) giảm chuyển động/caption; (l) đo request rate và GC trên Player.

**Câu 10.** `HashSet` chỉ sống trong một process và không gắn với transaction cập nhật wallet. Hai backend nodes hoặc restart có thể vượt qua hàng rào ấy; production cần **database unique constraint và giao dịch atomic**, hoặc cơ chế outbox/idempotent consumer nếu các dịch vụ độc lập.

### 12.3. Tiêu chí hoàn thành

- Phân biệt **server reward window**, **quyền nhận đã xác minh** và **countdown UI**.
- Không dùng `DateTime.Now`, timezone của client, `PlayerPrefs` hoặc ScriptableObject state để cấp quyền nhận.
- Tách GET status và POST claim; xử lý đổi window, timeout, status cũ và claim đã commit nhưng response bị mất.
- Bảo đảm một lần grant trên backend qua unique key và atomic ledger/wallet, không chỉ disable nút hoặc dedupe request ID.
- Khi cold start/resume/mở panel/đổi account, kiểm lại quyền nhận trước khi bật nút.
- Viết MonoBehaviour nhận injection gateway, hủy callback cũ, countdown dùng monotonic elapsed và không gửi HTTP mỗi frame.
- Kiểm thử UTC boundary, hai thiết bị, foreground/background, mạng lỗi, accessibility/UI, consistency của save/inventory và thời gian thực trên thiết bị đích.

**Kết quả cần đạt:** người học xây được hệ thống thưởng hằng ngày trong Unity mà **ngày và quyền nhận do máy chủ xác định**, UI chỉ hiển thị dựa trên snapshot được xác minh, mọi lần mở ứng dụng hoặc resume đều kiểm tra lại trạng thái; đồng thời triển khai được luồng claim idempotent, xử lý mất phản hồi/race tại mốc reset, bảo toàn số dư khi dùng nhiều thiết bị và kiểm chứng bằng Unit test, integration test cùng Player QA.
