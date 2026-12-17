# Quản lý đăng nhập, hồ sơ và phiên người chơi trong Unity

## 1. Bài toán: cùng một thiết bị, nhiều người chơi và tiến độ khác nhau

Trong game hành động **MiniRunner Arena**, người chơi có thể chơi thử ngay, mở khóa trang bị, lưu checkpoint và sau đó đăng nhập để tiếp tục trên thiết bị khác. Một gia đình sử dụng chung máy tính bảng; người A đã tới màn 12, người B mới ở màn 2. Khi người A đăng xuất và B đăng nhập, HUD phải hiển thị **đúng tiến độ của B**, không phải dữ liệu còn trong một singleton từ phiên A. Nếu Wi-Fi mất lúc lưu hoặc access token hết hạn, game phải báo tình trạng đồng bộ và không âm thầm ghi đè tiến độ.

Chương **Dịch vụ và tích hợp** của module **GAME_UNITY** kết nối scene, GameObject, prefab và C#/MonoBehaviour với dịch vụ ngoài: Unity Gaming Services (UGS) **Authentication**, **Cloud Save**, nhà cung cấp danh tính bên ngoài và vòng đời phiên người chơi. Bài tập trung vào **định danh, đăng nhập, hồ sơ và phiên**, không biến Authentication thành hệ thống lưu toàn bộ gameplay hoặc quyền chống gian lận.

Hết bài, bạn có thể:

1. Phân biệt **Player ID**, **access token**, **session token**, **Authentication Profile**, **player display name** và **gameplay profile**.
2. Chọn guest/anonymous và đăng nhập qua nhà cung cấp danh tính; biết khi nào cần **link** tài khoản để giữ tiến độ.
3. Khởi tạo Unity Services, xử lý `SignedIn`, `SignedOut`, `Expired`, `SignInFailed` và phân biệt `IsSignedIn` với `IsAuthorized`.
4. Định nghĩa rõ chính sách `SignOut()`, `SignOut(true)`, `ClearSessionToken()` và `SwitchProfile()`.
5. Quản lý cache dữ liệu gameplay theo **đúng Player ID**, ngăn đọc/ghi Cloud Save vào nhầm phiên khi chuyển tài khoản.
6. Xử lý mất mạng, thao tác bất đồng bộ, liên kết tài khoản bị xung đột, bảo vệ token và xóa dữ liệu người chơi.
7. Tạo một flow chạy được trong Unity và xây **ma trận kiểm thử** gồm guest, cached session, hai profile, expiry và cloud conflict.

**Phạm vi kỹ thuật:** Unity 6, package `com.unity.services.authentication` và `com.unity.services.cloudsave` phiên bản tương thích. Code Cloud Save dùng **SDK 3.x trở lên** (`CloudSaveService.Instance.Data.Player`). Tên menu và khả năng đăng nhập bên thứ ba có thể thay đổi theo SDK/nền tảng; trước phát hành kiểm tra tài liệu của package đã khóa trong dự án. Dữ liệu và con số trong bài thực hành là **giả định**, không phải tài khoản hay kết quả người dùng thật.

## 2. Sáu khái niệm thường bị gọi chung là “hồ sơ người chơi”

| Khái niệm | Bản chất | Dùng cho | Không nên dùng thay |
| --- | --- | --- | --- |
| **Player ID** | ID ổn định của người chơi trong Unity Authentication, gắn với định danh trên dịch vụ | Khóa tra cứu Cloud Save, Leaderboards, một số UGS services | Tên hiển thị hoặc bằng chứng người chơi đã đăng nhập |
| **Access token** | Credential có thời hạn, dùng cho yêu cầu dịch vụ | Ủy quyền gọi UGS APIs | ID hiển thị; không lưu/in trong log |
| **Session token** | Credential dài hạn hơn để lấy phiên mới | Khôi phục đăng nhập trên **thiết bị/profile hiện tại** | Phương thức khôi phục guest trên thiết bị khác khi mất token |
| **Authentication Profile** | Không gian lưu phiên cục bộ, được chọn bằng `SetProfile`/`SwitchProfile` | Nhiều tài khoản trên một thiết bị, kiểm thử multiplayer | Gameplay save slot hay Player ID |
| **Player name** | Tên hiển thị do dịch vụ quản lý, có hậu tố phân biệt | HUD, bảng xếp hạng, lobby | Khóa dữ liệu hoặc username/password của identity provider |
| **Gameplay profile** | Level, checkpoint, inventory, cài đặt, version save | Tiến độ và trải nghiệm trong game | Tự động được Authentication lưu giúp |

**Ví dụ:** thiết bị có Authentication Profile `slot_a`, đăng nhập Unity Player ID `Player-A` và Cloud Save `tutorial_step_v1=12`. Nếu cùng máy chuyển sang `slot_b`, một session token khác có thể trả về `Player-B`. Ngay khi B được xác thực, game phải **hủy view/cache của A**, tải tiến độ của B, và không dùng tên profile `slot_b` làm khóa server.

### 2.1. Profile cục bộ khác tài khoản cross-device

Unity Authentication cho phép nhiều **profile** trên một thiết bị. Theo tài liệu, tên profile tối đa **30 ký tự**, chỉ gồm chữ số/chữ cái, `-` và `_`; tên `default` được dùng khi không chỉ định. Profile cô lập session token của SDK trong `PlayerPrefs`, nhưng **không được SDK tự động lưu danh sách profile mà UI game muốn hiển thị**. Nếu dùng danh sách slot, dự án tự quản lý metadata UI theo chính sách riêng, không lưu token thô vào một file mới.

**Không phải cứ tạo `slot_a` ở máy B là lấy được tài khoản của `slot_a` ở máy A.** Cần đăng nhập qua **identity provider** liên kết cùng Player ID. Cũng đừng đồng nhất một “save slot số 1” trong game với Authentication Profile số 1: một tài khoản có thể có nhiều save slots, hoặc hai tài khoản không bao giờ được trộn data.

### 2.2. Player name không phải Player ID

Khi đăng nhập thành công, có thể:

- Lấy `AuthenticationService.Instance.PlayerId` cho ánh xạ dịch vụ.
- Gọi `GetPlayerNameAsync()` khi cần tên hiển thị; lần đầu có thể nhận tên tự tạo.
- Gọi `UpdatePlayerNameAsync("MiniHero")` khi người chơi yêu cầu; dịch vụ thêm hậu tố phân biệt như `MiniHero#12345`.
- Đọc giá trị cached `AuthenticationService.Instance.PlayerName` nếu đã có.

Tên hiển thị phải được kiểm duyệt/xử lý phù hợp sản phẩm, có thể đổi, không bảo đảm duy nhất nếu bỏ hậu tố. **Không ghi progress theo tên hiển thị**.

## 3. Cấu trúc tối thiểu của một hệ đăng nhập đáng tin cậy

```text
                       Unity scene chính
  ┌────────────────────────────────────────────┐
  │ Login / Profile UI                         │
  │ Guest • Link Account • Switch • Sign Out   │
  └────────────────────┬───────────────────────┘
                       │ lệnh người dùng
                       ▼
  ┌────────────────────────────────────────────┐
  │ PlayerAuthSessionGateway (DontDestroyOnLoad)│
  │ - Initialize Unity Services                │
  │ - SignIn / SignOut / SwitchProfile          │
  │ - SignedIn / SignedOut / Expired events     │
  │ - Chặn đổi account khi còn save pending     │
  └────────────┬───────────────────┬───────────┘
               │                    │
               ▼                    ▼
      Unity Authentication      PlayerProgressStore
      Player ID + tokens        - owner PlayerId
      local profile             - tutorialStep
               │               - dirty / busy
               │                    │
               └──────────┬─────────┘
                          ▼
                   UGS Cloud Save
                player-scoped data
                          │
                          ▼
                Gameplay / HUD / Scene
                  chỉ dùng dữ liệu
                 của owner hiện tại
```

**Ba lớp trách nhiệm:**

- **Authentication gateway** xác định *ai là người đang được ủy quyền*, không quyết định số XP hay item.
- **Progress repository/store** quản lý dữ liệu của *chính Player ID đó*, trạng thái chưa lưu và kết quả bất đồng bộ. Nó chỉ đọc/ghi khi authenticated/authorized.
- **Presentation/gameplay** hiển thị dữ liệu và gửi command; không truy cập session token hay gọi `SignOut` rải rác từ từng scene.

Một vài game có multiplayer session/lobby. **Phiên Authentication** là phiên danh tính và quyền gọi dịch vụ; **game session/lobby** là một trận hoặc phòng chơi. Người chơi có thể đã Authentication thành công nhưng chưa join lobby, hoặc rời lobby mà vẫn tiếp tục authenticated. Đừng gắn lifecycle của hai khái niệm vào một boolean.

## 4. Chọn cách đăng nhập và đường nâng cấp từ guest

| Chiến lược | Trải nghiệm | Lợi thế | Rủi ro/phạm vi |
| --- | --- | --- | --- |
| **Anonymous/Guest** | Bấm “Chơi thử”, không nhập mật khẩu | Bắt đầu nhanh; UGS vẫn có Player ID | Nếu session token mất và chưa link, có thể **không khôi phục được account** |
| **Platform provider** | Google Play Games, Apple Game Center, Steam, v.v. | Khôi phục/cross-device tùy nền tảng và link | SDK/consent/sign-in policy khác nhau |
| **Unity Player Accounts** | Browser sign-in, rồi quay lại game | Hỗ trợ danh tính xuyên thiết bị/nền tảng theo cấu hình | Phải thiết lập provider, redirect, xử lý callback và conflict |
| **Username & Password/OIDC** | Game/server hoặc nhà cung cấp ID | Linh hoạt về hệ tài khoản | Không tự viết hệ lưu mật khẩu vào PlayerPrefs; bảo mật/backend |

### 4.1. Vì sao `SignInAnonymouslyAsync` không đồng nghĩa “tạo guest mới”?

Theo Unity Authentication, nếu profile hiện tại đã có **session token cached**, `SignInAnonymouslyAsync()` sẽ **đăng nhập lại tài khoản đã cache**, kể cả trước đó tài khoản ấy đăng nhập qua provider bên ngoài. **Chỉ khi không có cached session**, nó mới tạo một Player ID anonymous mới.

Hệ quả:

- Nút **“Tiếp tục trên thiết bị này”** có thể dùng cached sign-in.
- Nút **“Chơi thử”** trên profile chưa có session token sẽ tạo guest mới.
- Nút **“Tạo tài khoản guest mới”** không nên gọi `SignInAnonymouslyAsync()` trên profile còn token nếu mục tiêu là user mới.
- Cần **xác nhận rõ** trước khi xoá token, đặc biệt với guest đã có thành tựu, vì anonymous account không link có thể mất quyền truy cập vĩnh viễn sau `SignOut(true)` hoặc cài đặt lại game.

### 4.2. Link danh tính thay vì tạo Player ID thứ hai

Khi guest đã có `Player ID A` và muốn đăng nhập Unity Player Accounts/Google/Apple để giữ tiến độ, workflow thông thường là **link identity vào A khi A vẫn đang signed-in**, không gọi `SignInWithUnityAsync` để thay session trước rồi mới tìm cách gộp dữ liệu. Nếu provider identity đã được link với `Player ID B`, API có thể báo `AccountAlreadyLinked`.

**Không tự merge hai Player ID hoặc bật force-link trong nền.** Người chơi cần được thông báo rõ lựa chọn: giữ tài khoản A, chuyển sang B hoặc hủy; việc merge progress/inventory/purchases cần nghiệp vụ có chống trùng và backend/CS có thẩm quyền. Force-link có thể làm account cũ mất khả năng khôi phục.

## 5. Vòng đời phiên: SignedIn khác Authorized

Unity Authentication cấp **access token** có hạn dùng thường **1 giờ** và **session token** dùng cho việc đăng nhập lại. SDK thường tự refresh access token ở các nền tảng hỗ trợ; khi refresh thất bại, sự kiện `Expired` có thể phát sinh. Trên một số console, refresh token phải được ứng dụng chủ động xử lý theo tài liệu nền tảng.

| Trạng thái SDK | Ý nghĩa | Gameplay nên làm |
| --- | --- | --- |
| `IsSignedIn == true` | SDK đang có access token, **có thể token đã hết hạn** | Không dùng điều kiện này một mình để gọi Cloud Save |
| `IsAuthorized == true` | Access token còn hiệu lực | Cho phép thao tác UGS được cấp quyền, có retry/error UI |
| `IsExpired == true` | Access token đã hết hạn | Ngừng yêu cầu mới cần auth, hiện “Kết nối lại” |
| `SessionTokenExists == true` | Có phiên cache cho profile hiện tại | Có thể thử `SignInAnonymouslyAsync` để lấy lại phiên |
| `SignedOut` event | User đã thoát phiên Authentication | Clear HUD/cache thuộc người cũ, không đọc cloud |
| `SignInFailed` event/exception | Đăng nhập không thành công | Giữ dữ liệu local có owner, retry có giới hạn |

```text
          App launch / UnityServices.InitializeAsync
                           │
            ┌──────────────┴───────────────┐
            ▼                              ▼
   Có cached session?                  Chưa có session
            │                              │
            ▼                              ▼
   SignInAnonymouslyAsync             Chờ user chọn guest
            │                              │
            └──────────────┬───────────────┘
                           ▼
                     SignedIn/Authorized
                           │
                 Load Player Data (owner ID)
                           │
           ┌───────────────┴────────────────┐
           ▼                                ▼
       Token refresh                   User logout/switch
           │                                │
        success                        Chờ save kết thúc
           │                                │
     Tiếp tục game                 SignOut / SwitchProfile
           │                                │
        thất bại                            ▼
           ▼                         Clear old view/cache
         Expired                              │
           │                                  ▼
      Re-auth cached                     Next profile
```

### 5.1. Ba cách thoát tài khoản không tương đương

| API | Xóa access token? | Xóa session token cached? | Hậu quả |
| --- | --- | --- | --- |
| `SignOut()` | Có | **Không** theo mặc định | Có thể đăng nhập lại với cached session |
| `SignOut(true)` | Có | **Có** | Guest không link có thể không thể khôi phục |
| `ClearSessionToken()` khi đã signed out | Không còn access token | **Có** | Chuẩn bị tạo guest mới, vẫn rủi ro mất guest cũ |

**SignOut không xoá tài khoản server, không xóa Cloud Save, không hủy mọi yêu cầu đã gửi lên dịch vụ.** Người dùng muốn **xóa tài khoản/dữ liệu** cần một workflow riêng có xác nhận, đối soát dữ liệu ở các dịch vụ và tuân thủ chính sách nền tảng.

## 6. Chuẩn bị Unity Dashboard và scene thử

1. Trong **Window → Package Manager**, cài **Authentication** và **Cloud Save** từ Unity Registry; phần Services Core được cài như dependency.
2. Liên kết project Unity với **UGS Project ID** trong **Edit → Project Settings → Services**; chọn đúng organization/project và environment thử nghiệm. Không dùng môi trường production để test xóa account hay force-link.
3. Trong **Unity Dashboard → Authentication**, cấu hình phương thức đăng nhập cần dùng. Anonymous thường dùng cho lab; với Unity Player Accounts/Steam/Apple cần cấu hình provider và redirect callback riêng.
4. Bật Cloud Save cho environment tương ứng. Đừng coi Cloud Save có nghĩa mọi scene, prefab và inventory được tự động upload.
5. Tạo scene `AuthProfileLab` gồm Canvas với nút **Continue**, **Play Guest**, **Switch A**, **Switch B**, **Sign Out (keep session)**, **Forget Session (confirmed)**, **Load Progress**, **Save Progress**, **Complete Tutorial Step**.
6. Tạo GameObject `PlayerSessionServices` chứa `PlayerAuthSessionGateway` và `PlayerProgressStore`, gán reference giữa hai component. Giữ object qua scene bằng `DontDestroyOnLoad`.
7. Khi UI gọi API, vô hiệu hóa nút lúc `Busy`, và hiện kết quả bằng trạng thái cụ thể. Không cho người dùng spam request chỉ vì một Task đang chờ.

**Về scene và prefab:** Script xử lý auth nên tồn tại một lần ở tầng session/app, không gắn vào mỗi Player prefab hoặc mỗi scene rồi để nhiều instance cùng gọi `UnityServices.InitializeAsync`/`SignInAnonymouslyAsync`. Khi chuyển scene, HUD mới chỉ cần subscribe/truy vấn trạng thái của gateway; không tự lấy token.

## 7. Code 1 — gateway quản lý phiên Authentication

Tạo file `PlayerAuthSessionGateway.cs`. Code minh họa bốn chức năng:

1. Khởi tạo services và **khôi phục cached session nếu có**, không âm thầm tạo guest mới khi app vừa mở.
2. Nút `PlayGuestOrContinue` để người dùng chủ động đăng nhập/tạo guest.
3. Chuyển giữa **hai profile cục bộ** `slot_a` và `slot_b` khi không còn thao tác Cloud Save pending/dirty.
4. Sign out giữ token hoặc xóa token **chỉ sau xác nhận**, đồng thời xóa dữ liệu hiển thị thuộc người cũ.

```csharp
using System;
using System.Threading.Tasks;
using Unity.Services.Authentication;
using Unity.Services.Core;
using UnityEngine;

namespace MiniRunner.PlayerServices
{
    public sealed class PlayerAuthSessionGateway : MonoBehaviour
    {
        public static PlayerAuthSessionGateway Instance
            { get; private set; }

        [SerializeField] private PlayerProgressStore _progress;

        private bool _initialized;
        private bool _busy;
        private bool _subscribed;

        public bool Busy => _busy;
        public bool IsReady => _initialized && !_busy;

        public bool IsAuthorized =>
            _initialized &&
            AuthenticationService.Instance.IsAuthorized;

        public string CurrentPlayerId => IsAuthorized
            ? AuthenticationService.Instance.PlayerId : null;

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }

            Instance = this;
            DontDestroyOnLoad(gameObject);
        }

        private async void Start()
        {
            if (Instance != this) return;
            await InitializeAndResumeAsync();
        }

        private async Task InitializeAndResumeAsync()
        {
            if (_busy || _initialized) return;
            _busy = true;

            try
            {
                var options = new InitializationOptions();
                options.SetProfile("default");
                await UnityServices.InitializeAsync(options);

                if (this == null) return;
                _initialized = true;
                Subscribe();

                // Chỉ resume account đã cache, không tạo
                // anonymous mới khi chưa có sự đồng ý.
                if (AuthenticationService.Instance.SessionTokenExists)
                    await AuthenticationService.Instance
                        .SignInAnonymouslyAsync();
            }
            catch (AuthenticationException ex)
            {
                Debug.LogWarning(
                    "Auth error code=" + ex.ErrorCode);
            }
            catch (RequestFailedException ex)
            {
                Debug.LogWarning(
                    "UGS request code=" + ex.ErrorCode);
            }
            catch (Exception ex)
            {
                Debug.LogWarning(
                    "Init/auth error type=" +
                    ex.GetType().Name);
            }
            finally
            {
                if (this != null) _busy = false;
            }
        }

        private void Subscribe()
        {
            if (_subscribed) return;
            var auth = AuthenticationService.Instance;
            auth.SignedIn += OnSignedIn;
            auth.SignedOut += OnSignedOut;
            auth.Expired += OnExpired;
            auth.SignInFailed += OnSignInFailed;
            _subscribed = true;
        }

        private void OnSignedIn()
        {
            _progress?.BindPlayer(
                AuthenticationService.Instance.PlayerId);
            Debug.Log("[AUTH] Signed in; load player-owned data.");
        }

        private void OnSignedOut()
        {
            _progress?.ClearCurrentPlayer();
            Debug.Log("[AUTH] Signed out; hide prior player UI.");
        }

        private void OnExpired()
        {
            Debug.LogWarning(
                "[AUTH] Access token expired; pause cloud actions.");
        }

        private void OnSignInFailed(RequestFailedException error)
        {
            Debug.LogWarning(
                "[AUTH] Sign-in failed, code=" + error.ErrorCode);
        }

        // UI button: Play Guest / Continue on this device.
        public async void PlayGuestOrContinue()
        {
            if (!_initialized || _busy ||
                AuthenticationService.Instance.IsAuthorized)
                return;

            // Khi token hết hạn, IsSignedIn có thể vẫn true.
            // Không tạo guest mới nếu SDK còn trạng thái phiên cũ
            // nhưng không có cached session để re-auth.
            if (AuthenticationService.Instance.IsSignedIn &&
                !AuthenticationService.Instance.SessionTokenExists)
            {
                Debug.LogWarning(
                    "Phiên cũ không có session token; cần provider login.");
                return;
            }

            _busy = true;
            try
            {
                await AuthenticationService.Instance
                    .SignInAnonymouslyAsync();
            }
            catch (AuthenticationException ex)
            {
                Debug.LogWarning("Auth code=" + ex.ErrorCode);
            }
            catch (RequestFailedException ex)
            {
                Debug.LogWarning("Network code=" + ex.ErrorCode);
            }
            finally
            {
                if (this != null) _busy = false;
            }
        }

        // UI button: kết nối lại phiên cached, không tạo guest mới.
        public void ReconnectCached()
        {
            if (!_initialized || _busy ||
                !AuthenticationService.Instance.SessionTokenExists)
            {
                Debug.LogWarning(
                    "Chưa có cached session để reconnect.");
                return;
            }

            PlayGuestOrContinue();
        }

        private bool CanChangePlayer()
        {
            if (!_initialized || _busy) return false;
            if (_progress == null) return true;

            if (!_progress.CanChangePlayer)
            {
                Debug.LogWarning(
                    "Progress đang tải/lưu hoặc còn thay đổi chưa lưu.");
                return false;
            }
            return true;
        }

        public void SignOutKeepSession()
        {
            SignOutInternal(false);
        }

        // UI PHẢI có hộp thoại xác nhận trước khi gọi.
        public void ForgetSessionConfirmed()
        {
            SignOutInternal(true);
        }

        private void SignOutInternal(bool clearCredentials)
        {
            if (!CanChangePlayer()) return;
            var auth = AuthenticationService.Instance;

            if (auth.IsSignedIn)
                auth.SignOut(clearCredentials);
            else if (clearCredentials)
                auth.ClearSessionToken();

            _progress?.ClearCurrentPlayer();
        }

        public async void SwitchToSlotA()
        {
            await SwitchProfileAsync("slot_a");
        }

        public async void SwitchToSlotB()
        {
            await SwitchProfileAsync("slot_b");
        }

        private async Task SwitchProfileAsync(string profileName)
        {
            if (!CanChangePlayer()) return;
            _busy = true;

            try
            {
                var auth = AuthenticationService.Instance;
                if (auth.IsSignedIn)
                    auth.SignOut(); // Giữ token của profile cũ.

                _progress?.ClearCurrentPlayer();
                auth.SwitchProfile(profileName);

                // Không tạo guest mới âm thầm trong slot trống.
                if (auth.SessionTokenExists)
                    await auth.SignInAnonymouslyAsync();
                else
                    Debug.Log("[AUTH] Slot trống; hãy chọn Play Guest.");
            }
            catch (AuthenticationException ex)
            {
                Debug.LogWarning("Switch auth code=" + ex.ErrorCode);
            }
            catch (RequestFailedException ex)
            {
                Debug.LogWarning("Switch network code=" + ex.ErrorCode);
            }
            finally
            {
                if (this != null) _busy = false;
            }
        }

        private void OnDestroy()
        {
            if (Instance != this) return;

            if (_subscribed)
            {
                var auth = AuthenticationService.Instance;
                auth.SignedIn -= OnSignedIn;
                auth.SignedOut -= OnSignedOut;
                auth.Expired -= OnExpired;
                auth.SignInFailed -= OnSignInFailed;
            }
            Instance = null;
        }
    }
}
```

### 7.1. Lắp và hiểu scope

Đặt hai component gateway/store trên **cùng một GameObject `PlayerSessionServices`** rồi kéo `_progress`. Trong Canvas, liên kết nút UnityEvent:

| Nút | Phương thức | Điều kiện |
| --- | --- | --- |
| Continue / Play Guest | `PlayGuestOrContinue` | SDK đã khởi tạo; người dùng chấp nhận guest khi slot trống |
| Retry Session | `ReconnectCached` | Có cached token; không tạo guest mới nếu token không tồn tại |
| Switch A/B | `SwitchToSlotA/B` | Không còn save/load pending hoặc dirty |
| Sign Out | `SignOutKeepSession` | Không còn thay đổi chưa lưu |
| Forget Session | `ForgetSessionConfirmed` | **Đã xác nhận** nguy cơ mất guest không link |

**Lưu ý:** `IsAuthorized` là cờ cần kiểm tra cho các yêu cầu Cloud Save, không chỉ `IsSignedIn`. Khi `Expired` phát sinh, không tự tạo Player ID mới; hiển thị nút Retry và chỉ dùng `ReconnectCached` khi `SessionTokenExists`. Trên console, cơ chế refresh khác, cần dựa vào tài liệu provider/platform và tích hợp lại credential nếu thiết bị yêu cầu.

**Vì sao không gọi `SignOut` trong `OnDisable`?** UI/HUD có thể bị disable khi chuyển scene, song **authentication session phải sống qua scene**. Controller được đánh dấu `DontDestroyOnLoad`, chỉ đóng phiên khi người chơi chủ động đăng xuất, chuyển account hoặc app teardown theo policy.

### 7.2. Giới hạn của code demo

- Chỉ một gateway, một local progress store và hai slot; app production cần **UI state machine**, loading/error indicators, accessibility và onboarding.
- Một Task đăng nhập đã gửi lên SDK **không có cơ chế huỷ tổng quát** chỉ nhờ `_busy`. Code **chặn thao tác đổi người chơi trong lúc Task đang chạy**; nếu destroy object khi await chưa kết thúc, SDK vẫn có thể hoàn tất, nên app thật cần owner sống suốt phiên và cleanup phù hợp.
- `SwitchProfile` có thể thành công nhưng **resume ở profile đích** thất bại do mạng. Lúc đó profile đã đổi; UI cần hiển thị **slot hiện tại + trạng thái chưa xác thực**, không hiển thị lại cache người chơi cũ.
- Lỗi request khi initialize/resume không tự xóa session token. Cần để người chơi Retry trước khi cân nhắc reset.
- Nếu muốn link external identity, phải thêm workflow của nhà cung cấp và xử lý `AccountAlreadyLinked`; code này **chưa tự link**.

## 8. Cloud Save là dữ liệu của Player ID, không phải session token

Một người chơi có thể có:

```text
Player ID A
 ├─ Player display name: MiniHero#12345
 ├─ Cloud Save:
 │   ├─ tutorial_step_v1 = 12
 │   └─ cosmetic_theme_v1 = "blue"
 ├─ Gameplay inventory/XP/challenge
 └─ Linked providers: Unity Player Account / Platform ...

Player ID B
 ├─ Player display name: ArenaFan#09321
 └─ Cloud Save: tutorial_step_v1 = 2
```

**Khóa dữ liệu Cloud Save thuộc player đã được xác thực**. Khi `Data.Player.SaveAsync` chạy từ client, dịch vụ dùng credential/Player ID hiện tại để phân quyền. Không được tin một chuỗi `playerId` tự truyền từ client như bằng chứng được quyền sửa dữ liệu người khác.

Cloud Save thích hợp cho dữ liệu **nhỏ, có thể serialize**, gắn với người chơi: checkpoint, thiết lập gameplay, cờ tutorial, progression không nhạy cảm. Với tiền ảo, item hiếm, phần thưởng anti-cheat, giao dịch hoặc thống kê cạnh tranh, việc client tự đặt giá trị rồi `SaveAsync` thường **không đủ an toàn**: cần server-authoritative logic (ví dụ Cloud Code) và access class phù hợp.

### 8.1. Player Data access classes

| Access class | Client player có thể làm gì? | Ví dụ |
| --- | --- | --- |
| **Default** | Chủ account đọc/ghi dữ liệu của mình | Tutorial step, lựa chọn giao diện |
| **Public** | Dữ liệu có thể được người khác đọc theo chính sách; chủ account ghi | Một số thông tin hồ sơ công khai |
| **Protected** | Player đọc, **server ghi** | Thành tựu/giá trị cần bảo vệ |

Không lưu email, mật khẩu, access/session token, khóa dịch vụ hoặc thông tin cá nhân vào Cloud Save chỉ vì SDK có khả năng chứa chuỗi JSON. Hạn chế dữ liệu theo mục đích và yêu cầu bảo vệ riêng tư.

### 8.2. Khi đổi account, chỉ clear UI chưa đủ

Một request Save của A được bắt đầu, rồi người dùng chọn Switch sang B trước khi hoàn tất:

```text
t=0.0s  A chỉnh tutorial_step = 12
t=0.1s  SaveAsync(A) bắt đầu, server chưa phản hồi
t=0.2s  User chọn Switch to B
t=0.3s  SaveAsync(A) trả về
```

**Chính sách đúng:** không đổi account trong lúc save còn pending. Nếu không thể chặn (ví dụ session bị hết hạn từ bên ngoài), ít nhất phải **xác minh owner ID của kết quả** trước khi áp vào UI/cache. Chỉ gắn thêm một `if (PlayerId != capturedId)` sau `await` **không đủ để hủy request đã đi tới server**; phải điều phối trước thời điểm phát request.

## 9. Code 2 — lưu tiến độ theo owner, chặn dữ liệu chéo phiên

Tạo `PlayerProgressStore.cs`. Demo chỉ lưu `tutorial_step_v1` (0–50), một giá trị client-owned không nhạy cảm. Store giữ `owner PlayerId`, `dirty` và `busy`; gateway chỉ cho chuyển account khi **không có in-flight request** và **không còn thay đổi chưa lưu**.

```csharp
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Unity.Services.CloudSave;
using UnityEngine;

namespace MiniRunner.PlayerServices
{
    public sealed class PlayerProgressStore : MonoBehaviour
    {
        [SerializeField] private PlayerAuthSessionGateway _session;

        private string _ownerPlayerId;
        private bool _busy;
        private bool _dirty;
        private int _revision;
        private int _tutorialStep;

        public bool Busy => _busy;
        public bool Dirty => _dirty;
        public bool CanChangePlayer => !_busy && !_dirty;
        // HUD không được đọc tiến độ của owner cũ sau đổi account.
        public int TutorialStep => CanUseCloud()
            ? _tutorialStep : 0;

        public void BindPlayer(string playerId)
        {
            // Re-auth cùng Player ID: giữ bản local chưa đồng bộ.
            if (!string.IsNullOrEmpty(playerId) &&
                _ownerPlayerId == playerId)
                return;

            if (_busy || _dirty)
            {
                Debug.LogError(
                    "Không được đổi owner khi có save/load/dirty.");
                return;
            }

            _ownerPlayerId = playerId;
            _tutorialStep = 0;
            _revision = 0;
            _dirty = false;
            Debug.Log("[PROGRESS] Bound to authenticated player.");
        }

        public void ClearCurrentPlayer()
        {
            if (_busy || _dirty)
            {
                Debug.LogError(
                    "Chưa an toàn để bỏ dữ liệu người chơi cũ.");
                return;
            }

            _ownerPlayerId = null;
            _tutorialStep = 0;
            _revision = 0;
            _dirty = false;
        }

        private bool CanUseCloud()
        {
            return _session != null && !_session.Busy &&
                _session.IsAuthorized &&
                !string.IsNullOrEmpty(_ownerPlayerId) &&
                _ownerPlayerId == _session.CurrentPlayerId;
        }

        // Button QA: chỉ tăng dữ liệu tutorial, không tiền ảo.
        public void CompleteNextTutorialStep()
        {
            if (!CanUseCloud() || _tutorialStep >= 50) return;

            _tutorialStep++;
            _revision++;
            _dirty = true;
            Debug.Log("[PROGRESS] Local tutorial step changed.");
        }

        public async void LoadButton()
        {
            await LoadAsync();
        }

        public async Task LoadAsync()
        {
            if (_busy || _dirty || !CanUseCloud())
            {
                Debug.LogWarning(
                    "Load bị chặn: pending/dirty/not authorized.");
                return;
            }

            string ownerAtStart = _ownerPlayerId;
            _busy = true;
            try
            {
                var keys = new HashSet<string>
                {
                    "tutorial_step_v1"
                };
                var data = await CloudSaveService.Instance
                    .Data.Player.LoadAsync(keys);

                if (this == null || !CanUseCloud() ||
                    _ownerPlayerId != ownerAtStart)
                    return;

                int loaded = 0; // Player mới chưa lưu → step 0.
                if (data.TryGetValue(
                    "tutorial_step_v1", out var item))
                    loaded = item.Value.GetAs<int>();

                _tutorialStep = Mathf.Clamp(loaded, 0, 50);
                _revision++;
                _dirty = false;
                Debug.Log("[PROGRESS] Cloud tutorial loaded.");
            }
            catch (CloudSaveException ex)
            {
                Debug.LogWarning(
                    "[PROGRESS] Load failed: " +
                    ex.GetType().Name);
            }
            catch (Exception ex)
            {
                Debug.LogWarning(
                    "[PROGRESS] Unexpected load: " +
                    ex.GetType().Name);
            }
            finally
            {
                if (this != null) _busy = false;
            }
        }

        public async void SaveButton()
        {
            await SaveAsync();
        }

        public async Task SaveAsync()
        {
            if (_busy || !_dirty || !CanUseCloud())
            {
                Debug.LogWarning(
                    "Save bị chặn: pending/clean/not authorized.");
                return;
            }

            string ownerAtStart = _ownerPlayerId;
            int revisionAtStart = _revision;
            int valueToSave = _tutorialStep;
            _busy = true;

            try
            {
                var data = new Dictionary<string, object>
                {
                    ["tutorial_step_v1"] = valueToSave
                };
                await CloudSaveService.Instance.Data.Player
                    .SaveAsync(data);

                if (this != null && CanUseCloud() &&
                    _ownerPlayerId == ownerAtStart &&
                    _revision == revisionAtStart)
                {
                    _dirty = false;
                    Debug.Log("[PROGRESS] Saved confirmed.");
                }
            }
            catch (CloudSaveException ex)
            {
                // Giữ dirty=true để người chơi có thể retry.
                Debug.LogWarning(
                    "[PROGRESS] Save failed: " +
                    ex.GetType().Name);
            }
            catch (Exception ex)
            {
                Debug.LogWarning(
                    "[PROGRESS] Unexpected save: " +
                    ex.GetType().Name);
            }
            finally
            {
                if (this != null) _busy = false;
            }
        }

        // Chỉ nối nút này sau hộp thoại "Bỏ thay đổi chưa lưu?".
        public void DiscardLocalChangesConfirmed()
        {
            if (_busy) return;
            _dirty = false;
            Debug.LogWarning(
                "[PROGRESS] User đã chọn bỏ bản chỉnh sửa chưa lưu.");
        }
    }
}
```

### 9.1. Vì sao dùng cả `busy` lẫn `dirty`?

- `busy` nghĩa là **Task đang chờ phản hồi**; không sign out/switch profile trong lúc yêu cầu này còn chạy.
- `dirty` nghĩa là **bản trong RAM khác bản đã lưu thành công**; không bỏ nó khi bấm Switch/SignOut nếu người chơi chưa chọn Save hoặc “Bỏ thay đổi”.
- `_ownerPlayerId` là **định danh người chơi sở hữu bản dữ liệu hiện trong UI**. Khi kết quả `LoadAsync` đến, kiểm tra đúng owner và còn `IsAuthorized` mới áp lên HUD.
- Khi re-auth **cùng Player ID**, `BindPlayer` không xóa bản local còn `Dirty`; khi người chơi đổi sang Player ID khác trong lúc Store bận, nó từ chối bind. Getter `TutorialStep` cũng chỉ cho UI đọc dữ liệu khi owner trùng tài khoản đã xác thực và gateway đã rảnh.
- `_revision` bảo vệ trường hợp người chơi tiến thêm một bước trong khi `SaveAsync` đang chạy: phản hồi của một revision cũ không được tự gắn cờ “đã lưu” cho bản mới.
- `GetAs<int>()` chỉ phù hợp khi dữ liệu Cloud Save ở key đó có kiểu như kỳ vọng. Với dữ liệu production cần **schema version + migration + kiểm tra input**, không chỉ clamp.

**Quan trọng:** Code là **demo một thiết bị, một key, không xử lý xung đột đa thiết bị**. Nếu máy A và B cùng đăng nhập một Player ID rồi ghi tiến độ song song, chiến lược “last write wins” có thể làm mất dữ liệu. Khi có cạnh tranh ghi, dùng **write lock/optimistic concurrency**, Cloud Code/backend hoặc quy tắc merge theo loại dữ liệu; tuyệt đối không “cộng hai inventory” ngây thơ để tạo item.

### 9.2. Kiểm tra liên kết Inspector

Trong `PlayerSessionServices`:

1. Gắn `PlayerAuthSessionGateway` và `PlayerProgressStore`.
2. Kéo store vào trường `_progress` của gateway, kéo gateway vào `_session` của store.
3. Gắn UI nút Load/Save vào `LoadButton`/`SaveButton` và nút Step vào `CompleteNextTutorialStep`.
4. Sau khi đăng nhập, gọi **Load** trước khi vào gameplay có lưu cloud. Đối với app production, coordinator có thể tự gọi `LoadAsync` khi `SignedIn`, nhưng phải thiết kế loading/error state rõ.
5. Thử mất mạng khi save; `Dirty` phải giữ true và nút Switch phải từ chối cho đến khi lưu lại hoặc user xác nhận bỏ thay đổi.

Code không tự sửa `CloudSave` mỗi lần `Update`, vì mỗi request có latency, quota, chi phí và khả năng thất bại. Với thao tác quan trọng, xác định **mốc lưu** (checkpoint, level complete, quit flow), có UI hiển thị trạng thái, hạn chế retry vô hạn.

## 10. Liên kết Unity Player Accounts và xử lý xung đột

**Unity Player Accounts** là một identity provider có flow trình duyệt. Đây là **lớp khác** với `Authentication Profile`. Muốn link guest đã có progress:

1. Người chơi **đang Authorized với Player ID A** và chưa có request progress dang dở.
2. App gọi `PlayerAccountService.Instance.StartSignInAsync()` để mở browser sign-in.
3. Khi `PlayerAccountService.Instance.SignedIn` báo browser login thành công, lấy `PlayerAccountService.Instance.AccessToken` **trong code**, không log token.
4. Gọi **`AuthenticationService.Instance.LinkWithUnityAsync(accessToken)`** để link provider vào Player ID A.
5. Nếu `AccountAlreadyLinked`, hiển thị **tài khoản ngoài đã thuộc account khác**; không âm thầm đổi Player ID, xóa Cloud Save hoặc force-link.
6. Kiểm tra `GetPlayerInfoAsync` và xác nhận account đã được link. Đối với sign-in người chơi quay lại **khi chưa đăng nhập vào Unity Authentication**, dùng **`SignInWithUnityAsync(accessToken)`**, không dùng `LinkWithUnityAsync`.

Một đoạn code tập trung vào **nhánh link đang Authorized**, giả định app đã cấu hình provider và đã chạy browser sign-in thành công:

```csharp
using System.Threading.Tasks;
using Unity.Services.Authentication;
using Unity.Services.Authentication.PlayerAccounts;
using Unity.Services.Core;
using UnityEngine;

public static class AccountLinkExample
{
    public static async Task TryLinkCurrentPlayerAsync()
    {
        if (!AuthenticationService.Instance.IsAuthorized ||
            !PlayerAccountService.Instance.IsSignedIn)
        {
            Debug.LogWarning("Đăng nhập hai tầng trước khi link.");
            return;
        }

        // Không in ra AccessToken; chỉ dùng để gọi SDK.
        string token = PlayerAccountService.Instance.AccessToken;
        try
        {
            await AuthenticationService.Instance
                .LinkWithUnityAsync(token);
            Debug.Log("Đã link identity vào Player ID hiện tại.");
        }
        catch (AuthenticationException ex)
            when (ex.ErrorCode ==
                  AuthenticationErrorCodes.AccountAlreadyLinked)
        {
            Debug.LogWarning(
                "Identity đã thuộc account khác. " +
                "Hỏi người chơi chọn account hoặc hủy.");
        }
        catch (AuthenticationException ex)
        {
            Debug.LogWarning("Link code=" + ex.ErrorCode);
        }
        catch (RequestFailedException ex)
        {
            Debug.LogWarning("Network code=" + ex.ErrorCode);
        }
    }
}
```

**Đây chỉ là nhánh minh họa, không phải full browser login UI.** Trong app thật, phải subscribe `PlayerAccountService.Instance.SignedIn` và unsubscribe khi owner bị hủy, xử lý browser đóng/cancel, deep link redirect, provider sign-out và trạng thái in-flight. Nút link không được hoạt động khi `PlayerProgressStore` còn `Busy/Dirty`.

### 10.1. Hai phiên sign-in độc lập

Unity Player Accounts và Unity Authentication theo dõi sign-in **riêng**:

| Tác vụ | API | Kết quả |
| --- | --- | --- |
| Đăng nhập browser identity | `PlayerAccountService.Instance.StartSignInAsync` | Token nhà cung cấp sẵn sàng theo event |
| Đăng nhập Unity Authentication bằng identity | `SignInWithUnityAsync` | Session UGS thuộc Player ID |
| Link identity vào account UGS hiện tại | `LinkWithUnityAsync` | Giữ Player ID hiện tại nếu link thành công |
| Sign out UGS | `AuthenticationService.Instance.SignOut` | Kết thúc authorization UGS |
| Sign out Player Accounts | `PlayerAccountService.Instance.SignOut` | Kết thúc trạng thái browser identity phía SDK |

Nếu sản phẩm muốn **đăng xuất hoàn toàn**, cần quyết định rõ có sign out ở **cả hai lớp** không. Không coi `AuthenticationService.SignOut()` là đã đăng xuất browser identity provider. Với đăng nhập social/platform khác, điều khoản SDK và UI cũng có thể khác.

### 10.2. Người chơi thay tên và hiển thị hồ sơ

`AuthenticationService.Instance.GetPlayerNameAsync()` và `UpdatePlayerNameAsync(...)` xử lý **player display name**, không phải gameplay progress. Theo tài liệu hiện hành, tên mới không chứa khoảng trắng, tối đa 50 ký tự và thường có hậu tố phân biệt được dịch vụ thêm. Dữ liệu client-side cần được kiểm tra trước khi gửi, hiển thị tên bằng UI Text/TMP không diễn giải là rich-text không an toàn.

Đối với hồ sơ gameplay đầy đủ (avatar, trang bị, rank), tổng hợp dữ liệu từ các hệ chuyên trách. **Đừng giả định** `GetPlayerInfoAsync` tự trả toàn bộ inventory/Cloud Save hoặc `PlayerName` là khóa tìm level.

## 11. Lỗi mạng, race condition và chính sách đồng bộ

### 11.1. Bốn nhánh lỗi phải tách biệt

| Loại lỗi | Dấu hiệu | Phản ứng |
| --- | --- | --- |
| **Init/SDK configuration** | Project ID/environment/provider chưa đúng | Chặn login, log error code, kiểm tra Dashboard |
| **Sign-in/network/transient** | RequestFailedException, timeout/429/5xx | Cho Retry **có giới hạn/backoff**; không tự tạo guest mới |
| **Authorization expired** | `Expired` hoặc `IsAuthorized=false` | Ngừng cloud actions; re-auth cached/external |
| **Business conflict** | AccountAlreadyLinked, save write-lock conflict, schema mismatch | Hiển thị lựa chọn, không xoá/máy móc retry |

**Không làm retry vô hạn ở mỗi `Update`.** Mỗi lỗi network nếu không được xử lý có thể kích hoạt hàng trăm request, tăng quota và dẫn tới 429. Với 401/expired, **refresh/re-auth** trước khi thử lại; với 409 conflict, cần logic resolution; với 404 sai endpoint/config, phải sửa cấu hình.

### 11.2. Chu kỳ thay đổi tài khoản có thứ tự

Một thao tác “Switch account” nên được coi như giao dịch giao diện:

```text
User requests Switch
  ├─ Nếu đang save/load → chặn / đợi hoàn tất
  ├─ Nếu local dirty → Save / Discard Confirmed / Cancel
  ├─ Ngừng gameplay command và request mới của owner cũ
  ├─ SignOut current UGS authentication (giữ token theo policy)
  ├─ Clear UI/cache/pool dữ liệu có owner cũ
  ├─ SwitchProfile("slot_b")
  ├─ Resume cached account B hoặc chờ B đăng nhập
  ├─ Load Progress B với Player ID B, verify schema
  └─ Enable gameplay UI mới
```

Không nên rời Arena khi `SaveAsync` chưa biết kết quả mà hiển thị “Đã lưu thành công”. Nếu app bị OS kill trong lúc upload, server có thể **đã ghi nhưng client chưa nhận xác nhận**. Retry cùng giá trị/key có thể idempotent cho tutorial progress, nhưng **không** được áp dụng y nguyên với giao dịch cộng tiền, nhận item hoặc mua hàng. Các thao tác có phần thưởng cần **idempotency key/server transaction**.

### 11.3. Hai thiết bị, một Player ID

Khi người A đăng nhập cùng linked account trên điện thoại và laptop:

- Cả hai có thể **Authorized** cùng lúc, phụ thuộc policy dịch vụ.
- A1 tải `tutorial_step=8`, A2 tải `8`; A1 ghi 9, A2 vẫn có thể ghi 8 nếu app không xử lý concurrency.
- Dùng write-lock/version/updated timestamp có kiểm chứng và quy tắc nghiệp vụ để tránh ghi đè ngoài ý muốn.
- Dữ liệu chỉ cần tiến lên (ví dụ “màn cao nhất đã qua”) có thể được server tính theo `max(old, incoming)`; dữ liệu như inventory/purchase cần kiểm soát chặt hơn.
- Đừng so đồng hồ thiết bị thô và tuyên bố “bản mới nhất” nếu clock của client có thể sai.

Đây là **xung đột lưu tiến độ**, không phải lỗi đăng nhập. Người dùng có thể đăng nhập đúng nhưng game hiển thị dữ liệu sai do quy tắc merge.

## 12. Bảo mật, quyền riêng tư và xóa tài khoản

### 12.1. Điều bắt buộc tránh

- **Không ghi access token/session token** vào Console, file log, Analytics, Crash Reports, PlayerPrefs tự tạo hoặc URL query. SDK đã có cơ chế cache token; đừng sao chép credential không cần thiết.
- **Không nhúng Service Account key, server secret hoặc OAuth client secret** vào Unity player build (kể cả đã obfuscate). Mọi byte trong client đều có thể được trích xuất.
- Không dùng `PlayerId` gửi từ client để cấp quyền sửa dữ liệu người khác; server/API phải **xác thực token và quyền**.
- Không dùng display name làm identity; tên thay đổi và không thích hợp để kiểm soát quyền.
- Không lưu thông tin nhạy cảm/PII vào Cloud Save tùy tiện. Chỉ thu những trường cần thiết và công bố chính sách bảo mật phù hợp.
- Không tự động force-link hoặc unlink provider duy nhất của một account có giá trị nếu chưa có xác nhận và đường khôi phục.

**PlayerPrefs không phải kho an toàn cho bí mật do game tự thêm**. Authentication SDK có sử dụng PlayerPrefs cho cache token của nó; nhà phát triển vẫn cần áp dụng đúng chính sách bảo vệ thiết bị, dữ liệu, tài khoản và phiên.

### 12.2. Xóa account không phải đăng xuất

Unity Authentication cung cấp `DeleteAccountAsync()` để người chơi yêu cầu xóa account. Đây là hành động **không thể hiểu như SignOut**:

1. Thông báo rõ hậu quả và yêu cầu người chơi xác nhận bằng UI.
2. Dừng gameplay/services requests và giải quyết dữ liệu chưa lưu.
3. Xóa account qua Authentication API khi được ủy quyền.
4. Thực hiện workflow xóa dữ liệu liên quan **ở các UGS services và backend khác** theo chính sách, không giả định `DeleteAccountAsync` tự xóa toàn bộ Cloud Save, Economy, Analytics hay storage tùy chỉnh.
5. Xác nhận trạng thái đã xử lý, dọn cached/local session, có cơ chế hỗ trợ người dùng/kiểm toán theo yêu cầu.

Nếu cung cấp account qua **Unity Player Accounts**, còn có quy trình/điều khoản xóa và yêu cầu công bố riêng. Đối với phát hành trên các store, cần đối chiếu chính sách review và luật áp dụng tại thời điểm phát hành; không xem một nút xóa trong UI là đã giải quyết mọi nghĩa vụ.

### 12.3. Player Management để hỗ trợ QA/CS

Unity Dashboard có **Player Management** để xem thông tin định danh, provider đã liên kết và dữ liệu theo dịch vụ, tùy quyền được cấp. Chỉ nhân viên phù hợp mới được xem/xóa dữ liệu của người chơi. Khi QA tái hiện lỗi, ưu tiên **test accounts và môi trường staging**, tránh thao tác lên tài khoản thật; không in Player ID và token đầy đủ trong báo cáo public.

## 13. Thực hành MiniRunner: hai profile và một tiến độ tutorial

**Tình huống:** Một game hành động có menu Login, level tutorial với 15 bước và cloud checkpoint. Trên một thiết bị test, profile `slot_a` và `slot_b` tương ứng hai tài khoản độc lập. Người chơi A tới bước **12**, B tới bước **2**. Cả hai tài khoản được tạo bằng phương pháp guest cho lab, sau đó thử link A qua provider test để bảo vệ khả năng khôi phục.

### 13.1. Các bước chạy

1. Cấu hình project UGS staging/test và cài Authentication + Cloud Save tương thích. Tạo scene `AuthProfileLab`, gắn Gateway + Store và liên kết reference.
2. Chạy trên thiết bị/Editor, đợi Unity Services initialize. Nếu profile `default` chưa có session, **không mong game tự tạo guest**; bấm Play Guest khi sẵn sàng.
3. Chuyển sang `slot_a`; nếu chưa có token, bấm Play Guest để tạo account A. Ghi tên slot và **nhận diện account qua UGS Dashboard nội bộ**, không cần copy token vào log.
4. Bấm **Load** (chưa có dữ liệu → tutorial step 0), nhấn **Complete Next** 12 lần và **Save**. Xác nhận Dirty=false và Cloud Save có `tutorial_step_v1=12`.
5. Chuyển sang `slot_b`; nếu slot trống, tạo B. Load, hoàn thành 2 step và Save. Khi B active, HUD phải hiển thị **2**, không phải 12.
6. Quay lại `slot_a`, SDK có cached session; gọi resume, Load và xác nhận step **12**.
7. Khi step vừa tăng thành 13 nhưng chưa lưu, bấm Switch B: gateway phải **chặn**. Chọn Save rồi Switch, hoặc dùng nút xác nhận bỏ thay đổi và ghi rõ hậu quả.
8. Mô phỏng offline/đứt mạng trước Save; UI phải giữ Dirty=true. Kết nối lại và retry có giới hạn, không tạo Player ID mới.
9. Thử `SignOutKeepSession` rồi Continue; nếu token còn hợp lệ, phải vào lại **cùng Player ID**. **Chỉ trên tài khoản QA không có giá trị** mới thử `ForgetSessionConfirmed` để thấy nguy cơ guest không khôi phục.
10. Thử Unity Player Accounts trong môi trường đã cấu hình: link account A khi A đang Authorized; kiểm tra conflict bằng một identity đã link ở account test khác. Không force-link, không merge tự động.
11. Xác minh game sau reload scene không tạo hai `PlayerSessionServices`. Bật Profiler/Console để tìm request trùng, lỗi callback và GC.
12. Đưa kết quả vào bảng báo cáo gồm build ID, environment, tên slot, action, trạng thái IsAuthorized, Dirty/Busy, expected/actual, mã lỗi (không token), và kết luận.

### 13.2. Ma trận 20 ca kiểm thử

| Ca | Tình huống | Kết quả đúng |
| --- | --- | --- |
| A | App start, profile mặc định trống | Initialize xong; chờ người dùng chọn, không tạo guest âm thầm |
| B | Play Guest ở slot trống | Có Player ID, `IsAuthorized=true` |
| C | Đăng nhập khi có cached session | `SignInAnonymouslyAsync` resume cùng Player ID |
| D | SignOut mặc định rồi Continue | Token retained, có thể resume |
| E | SignOut(true) ở guest không link | Cảnh báo rõ nguy cơ mất account, chỉ chạy khi đã xác nhận |
| F | Token hết hạn nhưng `IsSignedIn=true` | Cloud actions bị chặn bởi `IsAuthorized=false` |
| G | Expired sau khi mất mạng | Không tạo guest mới, UI cho reconnect |
| H | Hai nút SignIn được bấm liên tục | Chỉ một request hoạt động; không tạo session trùng |
| I | Switch profile lúc đang signed in | Gateway SignOut trước khi `SwitchProfile` |
| J | Switch profile với tên không hợp lệ | SDK từ chối, UI báo lỗi ClientInvalidProfile |
| K | Slot A có step 12, B có step 2 | HUD và Cloud Save không lẫn dữ liệu |
| L | Save đang pending, bấm Switch B | Không đổi account cho đến khi thao tác kết thúc |
| M | Dirty=true, bấm SignOut | Chặn; user chọn Save/Discard/Cancel |
| N | Cloud Save trả lỗi mạng | Dirty giữ true, không tuyên bố Saved |
| O | Load của account cũ trả muộn | Không áp dữ liệu nếu owner Player ID khác |
| P | Cùng Player ID đăng nhập hai thiết bị | Có chính sách write conflict, không ghi đè vô điều kiện |
| Q | Link guest A vào Player Accounts | Link vào A, giữ progress A khi thành công |
| R | Link identity đã thuộc B | AccountAlreadyLinked; không force-link/merge |
| S | Đổi player display name | Có suffix; Player ID và Cloud Save key không đổi |
| T | Reload scene/chuyển level | Chỉ một gateway sống, session không bị logout do scene unload |

### 13.3. Điều kiện bàn giao

Một bài thực hành được xem là hoàn thành nếu **đăng nhập, switch, sign-out, restore, save/load, link conflict và expiry** có kết quả tái hiện được; không có token trong log; dữ liệu A/B không trộn; bản chưa lưu không bị bỏ âm thầm; UI trạng thái/Retry rõ ràng; và tài liệu ghi môi trường + phiên bản SDK. Không cần tạo production credential, account người dùng thật hoặc gửi token vào báo cáo.

## 14. Bài tập tình huống và tính toán

### Đề bài

1. Một máy có ba Authentication Profiles: `default`, `slot_a`, `slot_b`. Mỗi slot đang giữ một session token riêng. Có bao nhiêu **vùng cache phiên cục bộ** và có chắc chúng đại diện ba tài khoản cloud khác nhau không?
2. Access token có thời hạn **1 giờ** theo tài liệu Unity Authentication. Một người chơi đăng nhập lúc 09:00 và bị offline tới 10:15. Nếu SDK không thể refresh trước hết hạn, sự kiện nào có thể xảy ra? Có được tiếp tục gọi Cloud Save chỉ dựa vào `IsSignedIn`?
3. Người A có `tutorial_step=12` và B có `tutorial_step=2`. Nếu người chơi chuyển sang B mà UI vẫn hiển thị 12 trước khi Load hoàn tất, đó là lỗi quyền sở hữu dữ liệu hay một tính năng cache hợp lệ? Thiết kế khắc phục.
4. Guest chơi trên điện thoại A, đã đạt level 15 nhưng không link account; điện thoại bị reset và session token mất. Chỉ biết display name và Player ID có đủ đăng nhập lại không? Đề xuất cách bảo vệ account trước khi mất.
5. Một user gọi `SignOut()` rồi `SignInAnonymouslyAsync()` với profile vẫn có cached token. SDK có tạo account anonymous mới không? Muốn tạo guest mới có chủ đích phải làm gì?
6. Save A bắt đầu ở `t=0,1s`, người dùng bấm Switch B tại `t=0,2s`, response Save A đến ở `t=0,3s`. Chỉ kiểm tra owner sau await đã đủ tránh **request ghi nhầm** chưa? Vì sao cần chặn switch từ trước?
7. Bản tutorial có 15 bước. A đã hoàn thành 12/15, B 2/15. Tính tỷ lệ hoàn thành của mỗi người. Nếu một lỗi UI hiện progress A cho B, tỷ lệ nhìn thấy bị sai bao nhiêu điểm phần trăm?
8. Hai thiết bị của **cùng Player ID** lần lượt đọc `tutorial_step=8`, máy 1 lưu 9, máy 2 lưu 8 muộn hơn. Nếu dùng last-write-wins, bước còn bao nhiêu? Nêu một chiến lược chống mất progress.
9. Người dùng muốn link một provider identity đã thuộc Player ID B vào guest A. Vì sao không nên gọi force-link tự động? Đưa ra ba lựa chọn UX.
10. Một API nhận chuỗi `playerId` do client gửi và cộng 1.000 coin vào account được chỉ định. Tại sao flow này không an toàn? Cần kiểm tra gì ở backend?

### Tự đối chiếu

- **1:** Có **ba vùng profile cache**; không bảo đảm có ba Player ID khác nhau (có thể cùng provider account ở các profile hoặc slot chưa có token). Profile name chỉ là tên cục bộ, không phải cloud account ID.
- **2:** Access token thường hết hạn sau khoảng 1 giờ nếu refresh không thành công; có thể phát **`Expired`**, `IsAuthorized=false`. Không dùng `IsSignedIn` đơn độc. Thời gian chính xác còn phụ thuộc token issued-at/refresh policy.
- **3:** Là lỗi **cách ly owner/state**: sau Switch phải clear HUD/cache A, hiện loading/placeholder cho B rồi Load dữ liệu B. Không coi dữ liệu 12 là của B.
- **4:** **Không đủ**; Player ID và display name không phải credential đăng nhập. Cần link external identity/platform account trước khi token mất để có cách khôi phục.
- **5:** Có thể **resume account cached**, không tạo guest mới. Muốn guest mới phải **xác nhận** và xóa token bằng `SignOut(true)`/`ClearSessionToken` hoặc dùng profile trống; không làm nếu guest cũ còn cần khôi phục.
- **6:** **Chưa đủ.** Request có thể đã được gửi server trước khi đổi identity. Phải **đợi pending Save kết thúc hoặc hủy an toàn theo SDK** rồi mới switch; check owner sau await chỉ bảo vệ việc áp dữ liệu/UI.
- **7:** A: `12/15 ×100 = 80%`; B: `2/15 ×100 ≈ 13,33%`. Hiển thị A cho B gây chênh **66,67 điểm phần trăm** (80 - 13,33).
- **8:** Với last-write-wins, giá trị có thể quay về **8**, mất bước 9. Dùng **write lock + conflict resolution** hoặc backend lấy `max(old, incoming)` cho dữ liệu tiến độ chỉ tăng, khi phù hợp nghiệp vụ.
- **9:** Force-link có thể làm B mất đường đăng nhập/khôi phục. UX nên cho **giữ A và chọn provider khác**, **chuyển sang B bằng sign-in**, hoặc **hủy**; nếu cần merge, thực hiện với quy trình được xác nhận và bảo vệ giao dịch.
- **10:** Client có thể giả Player ID của người khác và tăng coin. Backend phải **xác thực access token, ánh xạ identity, kiểm tra quyền và luật kinh tế**, dùng transaction/idempotency và không tin client-supplied amount vô điều kiện.

## 15. Lỗi thường gặp và hướng khắc phục

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Mỗi lần chạy app xuất hiện Player ID mới | Xóa session token, dùng profile mới hoặc không cache đúng | Kiểm tra `SessionTokenExists`, đừng gọi SignOut(true) mặc định |
| Guest không thể khôi phục sau reinstall | Chưa link provider, token cũ mất | Đề xuất link sớm; có cảnh báo trước khi clear token |
| `SignInAnonymouslyAsync` không tạo guest mới | Cached session còn dùng được | Phân biệt “Continue” với “Create new”; clear chỉ khi đã xác nhận |
| `SwitchProfile` báo ClientInvalidUserState | Chưa SignOut | SignOut trước, chặn pending saves |
| `SwitchProfile` báo ClientInvalidProfile | Tên slot quá dài/ký tự sai | Dùng tên 1..30, alphanumeric/_/- |
| SignedIn nhưng Cloud Save trả unauthorized | Access token expired hoặc chưa đủ quyền | Dùng `IsAuthorized`, xử lý `Expired` và re-auth |
| Hai scene cùng đăng nhập | Nhiều auth managers bị tạo | Singleton/app-level service, một lifecycle |
| B thấy tiến độ của A | Static/cache/UI chưa xóa khi đổi account | Bind store theo Player ID, clear UI trước Load B |
| Save response về sau Switch | Chuyển account khi Task pending | Chặn switch, đợi/reconcile; owner check sau await |
| Dữ liệu local mất khi ấn SignOut | Dirty state không được kiểm tra | Save/Discard/Cancel rõ ràng |
| Wi-Fi lỗi mà UI vẫn báo Saved | Chỉ tin lệnh đã gửi, chưa await thành công | Chỉ xác nhận sau response, giữ dirty khi lỗi |
| Hai máy làm lùi tiến độ | Last-write-wins, không có version/write lock | Optimistic concurrency/server merge theo luật |
| Link external identity báo conflict | Identity đã thuộc Player ID khác | Hỏi người chơi; không force-link âm thầm |
| Player Accounts sign out mà UGS vẫn Authorized | Hai lớp đăng nhập độc lập | Thiết kế sign-out từng dịch vụ rõ ràng |
| Người chơi đổi tên làm mất hồ sơ | Dùng PlayerName làm khóa lưu | Dùng Player ID, name chỉ để hiển thị |
| Token xuất hiện trong log/crash | Log `AccessToken` hoặc request header | Loại bỏ log credential và thực hiện quy trình bảo mật |
| Hệ economy bị sửa từ client | Trust dữ liệu gửi từ game | Server-authoritative, protected data, idempotency |
| Xóa account nhưng Cloud Save vẫn còn | Chỉ gọi `DeleteAccountAsync` | Xây workflow xoá toàn bộ dữ liệu liên quan |

**Checklist cuối:** Project/environment đúng; auth manager một bản; guest có cảnh báo mất account; session token policy rõ; player profile không trộn với save slot; code kiểm tra `IsAuthorized`; event subscribe/unsubscribe đúng; UI sạch khi switch; save/load theo owner và có dirty/busy; link conflict được xử lý; không có secret trong client/log; có test mạng yếu và hai thiết bị; account deletion có đường xử lý riêng.

## 16. Tổng kết và tài liệu Unity chính thức

Quản lý đăng nhập và phiên người chơi đúng không phải chỉ gọi một lệnh `SignInAnonymouslyAsync`. Cần thiết kế **định danh + quyền truy cập + cache phiên + vòng đời dữ liệu gameplay** như bốn trách nhiệm liên kết nhưng không đồng nhất:

1. **Khởi tạo UGS một lần**, dùng guest có chủ đích và cho phép người chơi link provider để bảo vệ account.
2. **Khôi phục phiên đúng profile**, phân biệt access token và session token; `IsAuthorized` mới là điều kiện cần cho Cloud Save.
3. **Đổi account như một giao dịch UI**: hoàn tất save, clear cache, sign out, switch profile, sign in, load dữ liệu theo Player ID.
4. **Tách tên hiển thị khỏi ID**, tách Authentication Profile khỏi gameplay profile.
5. **Xử lý lỗi mạng, conflict và đa thiết bị**; không tự force-link/merge, không hứa đã lưu trước khi server xác nhận.
6. **Bảo vệ credential và dữ liệu người chơi**, có workflow privacy/account deletion và server authority cho dữ liệu giá trị.

### Tài liệu Unity chính thức

- [UGS — Get started và InitializeAsync](https://docs.unity.com/en-us/services/getting-started)
- [Authentication — Get started](https://docs.unity.com/en-us/authentication/get-started)
- [Authentication — How Authentication works](https://docs.unity.com/en-us/authentication/how-authentication-works)
- [Authentication — Approaches to authentication](https://docs.unity.com/en-us/authentication/approaches-to-authentication)
- [Authentication — Anonymous sign-in](https://docs.unity.com/en-us/authentication/use-anon-sign-in)
- [Authentication — Session management và cached players](https://docs.unity.com/en-us/authentication/session-management)
- [Authentication — Manage local profiles](https://docs.unity.com/en-us/authentication/profile-management)
- [Authentication — Manage player names](https://docs.unity.com/en-us/authentication/player-name-management)
- [Authentication — Unity Player Accounts](https://docs.unity.com/en-us/authentication/unity-player-accounts)
- [Authentication — Linked external identities](https://docs.unity.com/en-us/authentication/identity-management)
- [Authentication — Delete accounts](https://docs.unity.com/en-us/authentication/delete-accounts)
- [Cloud Save — Unity SDK tutorial](https://docs.unity.com/en-us/cloud-save/tutorials/unity-sdk)
- [Cloud Save — Player Data access classes](https://docs.unity.com/en-us/cloud-save/concepts/player-data)
- [Cloud Save — Server-side usage với Cloud Code](https://docs.unity.com/en-us/cloud-save/tutorials/cloud-code)
