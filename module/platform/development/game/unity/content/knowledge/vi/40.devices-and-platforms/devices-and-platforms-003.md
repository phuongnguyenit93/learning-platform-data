# Xử lý pause, resume, focus và gián đoạn trên thiết bị di động trong Unity

> **Chương:** Thiết bị và nền tảng  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity, từ scene, GameObject, prefab, C# và MonoBehaviour đến vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài tập trung vào **vòng đời ứng dụng trên Android/iOS**, không thay thế hệ save game, networking hoặc input đầy đủ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **mất focus**, **ứng dụng bị pause**, **resume**, **process bị hệ điều hành chấm dứt** và **người chơi tự pause**.
2. Sử dụng `OnApplicationPause(bool)` và `OnApplicationFocus(bool)` mà không giả định thứ tự callback cố định hoặc ứng dụng luôn kịp chạy `OnApplicationQuit`.
3. Định nghĩa chính sách thích hợp cho **game offline** và **game online**: input, physics/time, audio, UI, network và trạng thái phiên.
4. Viết một **lifecycle coordinator** có xử lý lặp (idempotent), chỉ lưu checkpoint nhỏ khi cần và thông báo khi cần xác minh lại trạng thái sau resume.
5. Thiết kế checkpoint **hai khe lưu** để có bản cũ dự phòng khi ghi bị gián đoạn; biết giới hạn về durability, dung lượng và xác thực dữ liệu.
6. Dùng `Time.timeScale`, unscaled time, điều khiển audio và Input System có chủ đích, tránh treo menu hoặc giữ input đang nhấn khi trở lại.
7. Kiểm thử bằng **thiết bị Android/iOS thật** với Home, notification shade, cuộc gọi, khóa màn hình, thay ứng dụng, thiếu bộ nhớ, mất mạng, kill process và khởi động lại.

## 1. Vì sao lifecycle trên điện thoại khó hơn nút Pause trong game?

Trên PC, người chơi thường chủ động bấm Esc để mở menu pause. Trên Android/iOS, ứng dụng có thể bị gián đoạn bởi **Home gesture, cuộc gọi, notification, ứng dụng khác, bàn phím ảo, thông báo hệ thống, khóa màn hình, quảng cáo, quyền truy cập thiết bị hoặc việc hệ điều hành thu hồi tài nguyên**.

Không phải mọi gián đoạn đều giống nhau:

| Tình huống | Điều bạn biết | Điều **không** được tự suy ra |
| --- | --- | --- |
| `OnApplicationFocus(false)` | Unity báo ứng dụng mất focus/input focus. | Chưa đủ kết luận process bị suspend hoặc game phải đóng. |
| `OnApplicationPause(true)` | Unity thông báo ứng dụng đang chuyển sang trạng thái pause/background theo cơ chế platform. | Không bảo đảm còn nhiều frame để chạy coroutine hay lưu file lớn. |
| `OnApplicationPause(false)` | Unity thông báo chuyển ra khỏi trạng thái pause. | Chưa chắc đã có focus, network đã reconnect, dữ liệu server còn hợp lệ. |
| `OnApplicationFocus(true)` | Unity báo lấy lại focus. | Chưa chắc các tài nguyên, phiên mạng và input state đã an toàn để tiếp tục. |
| `OnApplicationQuit()` | Có thể được gọi khi đóng ứng dụng theo cách bình thường. | **Không bảo đảm được gọi** khi OS kill process/crash/force-stop trên mobile. |
| Mở app lần đầu / relaunch | Có một process hoặc scene mới. | Không thể mặc định dữ liệu chỉ lưu trong RAM từ phiên trước vẫn tồn tại. |

**Quy tắc thiết kế:** callback là **tín hiệu thay đổi trạng thái**, không phải một chuỗi lệnh chắc chắn đến theo đúng một thứ tự. Viết code chịu được **callback trùng, callback thiếu, thứ tự khác** và process bị chấm dứt đột ngột.

### 1.1. Không đồng nhất focus với pause

Một số trường hợp Android hiển thị bàn phím ảo hoặc system UI có thể làm focus đổi mà không phải một lần tạm dừng gameplay theo ý nghĩa sản phẩm. Khi kéo **notification shade**, focus và pause có thể thay đổi khác nhau tùy phiên bản hệ điều hành, Unity và thiết bị.

Nếu game của bạn tự reset level ngay mỗi khi nhận `OnApplicationFocus(false)`, người chơi mở bàn phím nhập tên có thể bị mất tiến trình. Nếu game online ngừng toàn bộ mô phỏng local khi focus mất, nhân vật có thể quay lại với trạng thái client không còn khớp server. Cần một **bảng chính sách** thay vì xử lý mọi callback như lệnh “Restart”.

### 1.2. Đừng dựa vào một callback duy nhất để lưu dữ liệu

Hệ điều hành có thể kill ứng dụng khi thiếu RAM hoặc khi nó đã ở background. Trong một số tình huống, game **không có cơ hội nhận callback trước khi process chết**. Vì vậy:

- Lưu **định kỳ theo checkpoint hợp lý**, khi hoàn thành nhiệm vụ, sau giao dịch có ý nghĩa và trước những chuyển cảnh quan trọng.
- Dùng `OnApplicationPause(true)` làm **cơ hội bổ sung** để flush phần trạng thái nhỏ còn bẩn (dirty), không phải thời điểm lưu duy nhất.
- `OnApplicationQuit` có thể hỗ trợ best effort, **không** là cơ chế recovery chính.
- Dữ liệu mua hàng/tiền tệ online phải do **backend authoritative** quản lý khi thiết kế yêu cầu, không coi file local là nguồn tin cậy tuyệt đối.

## 2. Mô hình trạng thái: foreground, focus, pause và user pause

Thay vì một biến `isPaused` dùng cho tất cả, hãy tách:

| Biến logic | Ai thay đổi? | Mục đích |
| --- | --- | --- |
| `hasFocus` | `OnApplicationFocus` | Cho phép/từ chối nhận **input gameplay local**. |
| `osPaused` | `OnApplicationPause` | Biết Unity đã báo ứng dụng pause; quyết định save nhanh và resume policy. |
| `userPaused` | Menu Pause của trò chơi | Giữ ý định người chơi, khác với OS pause. |
| `isOnlineSession` | Session manager | Quyết định có được dừng local simulation/timeScale hay không. |
| `needsRevalidation` | Lifecycle/network manager | Sau gián đoạn phải xác minh dữ liệu/network trước khi nhận lại lệnh quan trọng. |
| `isSaveDirty` | Game data owner | Chỉ lưu khi tiến trình thực sự thay đổi. |

```text
                  Đang chơi / focus
                         |
          +--------------+---------------+
          |                              |
    Focus lost                      OS Pause(true)
          |                              |
     Chặn input                    Chặn input + checkpoint
     theo chính sách                + pause offline
          |                              |
          +--------------+---------------+
                         |
           Trạng thái ứng dụng không sẵn
                         |
             Focus(true), Pause(false)
             có thể tới khác thứ tự
                         |
                  Đủ điều kiện?
             focus && !osPaused
                         |
          +--------------+---------------+
          |                              |
      Offline game                   Online game
      Khôi phục timeScale           Revalidate connection/
      nếu user chưa pause           snapshot/session rồi mở input
```

### 2.1. Chính sách tham khảo cho offline và online

| Hành vi | Offline game | Online real-time game |
| --- | --- | --- |
| Mất focus | Chặn input; tùy UX có thể pause local. | Chặn input local; **server vẫn tiếp tục**. |
| `OnApplicationPause(true)` | Lưu checkpoint nhỏ, pause gameplay local. | Lưu setting local cần thiết, đánh dấu reconnect/resync; không tuyên bố server cũng pause. |
| Người chơi bấm Pause | Tạm dừng game world nếu luật cho phép. | Chỉ mở menu, chặn input hoặc dùng mode spectate/AFK; không pause server. |
| Resume | Kiểm focus, khôi phục đúng trạng thái pause trước đó. | Xác thực session/network, nhận state authoritative mới, xử lý lệnh cũ trước khi cho điều khiển. |
| Audio | Có thể pause gameplay audio và dùng UI audio riêng. | Có thể giảm/pause âm cục bộ; không sửa luật mô phỏng từ audio. |
| Timer | Timer gameplay dùng scaled/game time hoặc server time đúng thiết kế. | Timer trận/respawn authoritative dựa server time, không dựa thời gian client bị pause. |

**Không có chính sách duy nhất đúng cho mọi game.** Một game nhịp điệu có thể phải reset nhịp nhạc/sync sau một cuộc gọi; game turn-based có thể giữ lượt và không cần reconnect tức thời; game co-op realtime không thể làm dừng server chỉ vì một điện thoại mất focus.

## 3. Unity callbacks: cách dùng an toàn

### 3.1. `OnApplicationPause(bool paused)`

Unity gửi thông báo pause/resume theo lifecycle của ứng dụng. Ở một số cấu hình, callback có thể được gửi với `false` gần lúc khởi động; **đừng** cho rằng `false` luôn là “vừa chơi lại sau 5 phút”. Nếu callback được viết thành coroutine, Unity có thể gọi/tiếp tục theo cơ chế riêng; ở đường lưu dữ liệu khẩn cấp nên dùng **void callback ngắn, đồng bộ**.

```csharp
private void OnApplicationPause(bool paused)
{
    if (paused)
    {
        // Chốt checkpoint nhỏ nếu dirty.
        // Không bắt đầu một coroutine dài rồi mặc định
        // nó sẽ hoàn tất sau khi app bị suspend.
    }
    else
    {
        // Kiểm focus và điều kiện tiếp tục ở bước khác.
    }
}
```

### 3.2. `OnApplicationFocus(bool hasFocus)`

Focus là tín hiệu quan trọng để chặn **input đang giữ**. Ví dụ người chơi đang kéo joystick ảo sang phải, rồi có cuộc gọi; nếu hệ input không reset đúng, khi trở lại nhân vật có thể tiếp tục chạy mặc dù người chơi đã bỏ tay.

**Đừng gọi mọi focus loss là system pause**: bàn phím ảo, pop-up quyền truy cập và UI của platform có thể ảnh hưởng focus theo cách khác nhau. Nếu game cần dừng thế giới offline khi focus mất, đó là **một lựa chọn cấu hình** có test riêng.

### 3.3. `OnApplicationQuit()` và mất process

Không dùng `OnApplicationQuit` để lưu dữ liệu duy nhất. Trên mobile, force stop/OS termination có thể không gọi callback. Chạy save **trước các ranh giới gameplay quan trọng**, bảo đảm bản lưu gần nhất có thể dùng lại. Các kỹ thuật recovery như **hai file checkpoint, transaction hoặc server-side state** quan trọng hơn việc thêm `Application.Quit` trong code.

### 3.4. Sự kiện áp lực bộ nhớ

Unity cung cấp `Application.lowMemory` trên những nền tảng hỗ trợ; đây là tín hiệu để giảm cache/làm sạch nội dung không thiết yếu theo quy trình an toàn. **Không cố tải hoặc unload cả scene nặng ngay trong callback chỉ vì còn vài MB RAM**; nếu chưa có kế hoạch memory budget, sự kiện này không tự cứu được một process sắp bị kill.

Kế hoạch đúng là giữ **peak memory** phù hợp từ trước: texture streaming, pooling có giới hạn, giải phóng asset handles theo ownership và test thiết bị RAM thấp. Không xem `lowMemory` như một lời hứa callback sẽ xảy ra trước mọi lần OS kill.

## 4. Time.timeScale, input, audio và UI cần chính sách khác nhau

### 4.1. `Time.timeScale=0` làm gì và không làm gì?

| Thành phần | Khi `Time.timeScale=0` | Điểm cần kiểm |
| --- | --- | --- |
| `Time.deltaTime` | Thời gian scaled tương ứng thường bằng 0 khi pause. | Logic đang dùng deltaTime không tiến triển. |
| `FixedUpdate`/physics bước cố định | Thông thường không có bước `FixedUpdate` khi scaled game time ngừng. | Không dùng logic quan trọng khác đòi FixedUpdate vẫn chạy khi paused. |
| `MonoBehaviour.Update` | **Vẫn có thể chạy** mỗi frame. | Phải check game state, không chạy attack/input chỉ vì Update được gọi. |
| `WaitForSeconds` | Chờ theo scaled time, thường không tiến khi scale=0. | Không dùng cho animation menu pause. |
| `WaitForSecondsRealtime` | Dùng thời gian không scaled. | Phù hợp một số UI/timer local; không thay server authoritative time. |
| `Time.unscaledDeltaTime` | Không nhân theo game timeScale. | Có thể dùng UI pause/transition nếu app còn xử lý frames. |
| `Animator` | Theo update mode, có thể dừng khi dùng scaled time. | UI animation có thể dùng Unscaled Time theo nhu cầu. |
| AudioSource | **Không tự giả định pause chỉ vì timeScale=0**. | Quản lý AudioListener/AudioMixer/AudioSources riêng. |
| Unity/network transport | Không phải mọi hệ đều dừng theo timeScale. | Online session vẫn cần policy/reconnect. |

**Tránh hai nguồn cùng ghi `Time.timeScale`.** Nếu UI pause, cutscene, slow motion và lifecycle manager đều tự chỉnh scale, thứ tự callback có thể làm game resume sai (ví dụ đang slow motion `0,5` nhưng OS resume ép `1`). Hãy có **một owner** của game clock và trạng thái ưu tiên rõ; ví dụ trong bài giả định owner đó quản lý scale cho offline game.

### 4.2. Input cần bị chặn và được làm mới

- Khi mất focus/pause: vô hiệu hóa gameplay input/action map cần thiết, **xóa các nút/touch đang giữ** trong hệ điều khiển.
- Khi resume: kiểm focus, pause menu, session readiness và trạng thái thiết bị trước khi nhận input mới.
- Với **Unity Input System**, có thể dùng `PlayerInput.DeactivateInput()/ActivateInput()` theo phiên bản; nhớ test UI action maps vẫn có hoạt động như mong muốn. Với legacy input hoặc touch controller riêng, tự đặt input gate và reset cached state.
- Không suy rằng sự kiện `OnPointerUp` hay `InputAction.canceled` **luôn tới** ngay trước OS suspend; chủ động reset khi bị gián đoạn.
- Khi chuyển giữa touch, gamepad và bàn phím, xác minh control scheme hiện tại sau resume; một số thiết bị input có thể được OS kết nối lại.

### 4.3. Audio có vòng đời độc lập

Một game offline có thể dùng `AudioListener.pause=true` để pause âm gameplay; những AudioSource có `ignoreListenerPause` theo khả năng API có thể phục vụ âm UI. Hệ audio chuyên nghiệp có thể chọn **AudioMixer snapshot** để duck/mute nhẹ thay vì stop toàn bộ.

**Đừng đặt audio pause/unpause ở ba nơi cùng lúc.** Nhạc đang pause theo lệnh người chơi không nên tự bật lại khi `OnApplicationFocus(true)`. Nếu native OS audio interruption chiếm audio focus hoặc reset session, khôi phục audio cần test theo iOS/Android và plugin audio đang dùng. Việc đặt `AudioListener.pause=false` không bảo đảm tự lấy lại audio focus của hệ điều hành trong mọi môi trường.

## 5. C# mẫu: bộ điều phối lifecycle có trạng thái rõ ràng

Mục tiêu của ví dụ là **gom những callback từ Unity vào một nơi**. Khi mất focus/pause, nó chặn input. Với **offline game**, nó có thể dừng game time; với **online game**, nó không được làm dừng mô phỏng server, và chỉ mở lại input khi network owner xác minh trạng thái đã sẵn sàng. Dữ liệu quan trọng được yêu cầu ghi **một cách đồng bộ, nhanh** nếu còn dirty.

Tạo file **`MobileInterruptionCoordinator.cs`** trong code runtime:

```csharp
using System;
using UnityEngine;

public sealed class MobileInterruptionCoordinator : MonoBehaviour
{
    [Header("Session policy")]
    [SerializeField] private bool onlineSession;
    [SerializeField] private bool pauseOfflineOnFocusLoss = true;
    [SerializeField, Min(0.01f)]
    private float activeGameTimeScale = 1f;

    [Header("Checkpoint lives with this bootstrap object")]
    [SerializeField] private MobileCheckpointStore checkpointStore;

    private bool hasFocus = true;
    private bool osPaused;
    private bool userPaused;
    private bool networkReady;
    private bool resumeCheckNeeded;
    private bool firstPolicy = true;
    private bool lastInputAllowed;
    private bool lastOfflinePaused;

    public event Action<bool> InputPermissionChanged;
    public event Action<bool> OfflinePauseChanged;
    public event Action ResumeValidationRequested;

    public bool CanAcceptLocalInput =>
        hasFocus && !osPaused && !userPaused
        && (!onlineSession || networkReady);

    public bool IsOfflineSimulationPaused =>
        !onlineSession
        && (userPaused || osPaused
            || (pauseOfflineOnFocusLoss && !hasFocus));

    private void Awake()
    {
        // Đặt một instance owner trong bootstrap scene.
        // Không có script khác tự ghi Time.timeScale.
        networkReady = !onlineSession;
        hasFocus = Application.isFocused;
        ApplyPolicy();
    }

    public void SetUserPaused(bool value)
    {
        if (userPaused == value)
            return;

        userPaused = value;
        ApplyPolicy();
    }

    // Networking owner gọi sau khi connect + resync xong.
    public void SetNetworkReady(bool value)
    {
        if (!onlineSession || networkReady == value)
            return;

        networkReady = value;
        ApplyPolicy();
    }

    private void OnApplicationPause(bool paused)
    {
        // Callback có thể gửi lại cùng giá trị; tránh
        // lặp save/revalidation không cần thiết.
        if (osPaused == paused)
            return;

        osPaused = paused;
        if (paused)
        {
            resumeCheckNeeded = true;
            if (onlineSession)
                networkReady = false;

            SaveCriticalProgress();
        }

        ApplyPolicy();
        if (!paused)
            RequestResumeCheckIfPossible();
    }

    private void OnApplicationFocus(bool focused)
    {
        if (hasFocus == focused)
            return;

        hasFocus = focused;
        if (!focused)
        {
            // Focus mất có thể chỉ do system UI/keyboard.
            // SaveIfDirty bỏ qua dữ liệu không thay đổi.
            resumeCheckNeeded = true;
            SaveCriticalProgress();
        }

        ApplyPolicy();
        if (focused)
            RequestResumeCheckIfPossible();
    }

    private void RequestResumeCheckIfPossible()
    {
        if (!resumeCheckNeeded || osPaused || !hasFocus)
            return;

        resumeCheckNeeded = false;

        if (onlineSession)
        {
            // Không bật input trước khi đã hỏi server.
            // Focus của bàn phím ảo cũng có thể kích hoạt
            // lượt kiểm tra; networking owner nên làm rẻ
            // nếu kết nối/session vẫn còn hợp lệ.
            networkReady = false;
            ApplyPolicy();
        }

        ResumeValidationRequested?.Invoke();
    }

    private void SaveCriticalProgress()
    {
        if (checkpointStore != null)
            checkpointStore.TrySaveIfDirty();
    }

    private void ApplyPolicy()
    {
        bool freezeOffline = IsOfflineSimulationPaused;
        bool allowInput = CanAcceptLocalInput;

        // Ví dụ giả định đây là OWNER DUY NHẤT của
        // offline Time.timeScale trong cả ứng dụng.
        if (!onlineSession
            && (firstPolicy
                || freezeOffline != lastOfflinePaused))
        {
            Time.timeScale = freezeOffline
                ? 0f : activeGameTimeScale;
        }

        if (firstPolicy
            || freezeOffline != lastOfflinePaused)
            OfflinePauseChanged?.Invoke(freezeOffline);

        if (firstPolicy
            || allowInput != lastInputAllowed)
            InputPermissionChanged?.Invoke(allowInput);

        lastOfflinePaused = freezeOffline;
        lastInputAllowed = allowInput;
        firstPolicy = false;
    }

    private void OnApplicationQuit()
    {
        // Chỉ best-effort; OS kill có thể bỏ qua.
        SaveCriticalProgress();
    }

    private void OnDestroy()
    {
        // Nếu scene owner bị hủy khi pause, tránh để
        // một scene offline tiếp theo mãi timeScale=0.
        if (!onlineSession)
            Time.timeScale = activeGameTimeScale;
    }
}
```

### 5.1. Cách dùng và những giả định cần tôn trọng

1. Đặt **một** coordinator trong bootstrap scene; nếu dùng `DontDestroyOnLoad`, có cơ chế singleton/ownership để không spawn bản thứ hai. Ví dụ cố ý **không** tự tạo singleton toàn cục.
2. Gán `checkpointStore` là component bền vững thuộc cùng vòng đời. Các scene gameplay gọi `RecordProgress` trên store khi dữ liệu thực sự đổi.
3. UI Pause gọi `SetUserPaused(true/false)`, **không** sửa thẳng `Time.timeScale` từ Button.
4. Hệ input subscribe `InputPermissionChanged` và **đọc `CanAcceptLocalInput` ngay khi được bật**: event đã phát trong `Awake` không tự được replay cho subscriber đến muộn.
5. Hệ networking subscribe `ResumeValidationRequested`, kiểm transport/session, lấy state authoritative mới nếu cần, rồi gọi `SetNetworkReady(true)` **sau khi** hợp lệ. Không gọi nó ngay chỉ vì ứng dụng có focus.
6. Các callback có thể tới theo thứ tự **Focus(false) → Pause(true) → Pause(false) → Focus(true)** hoặc khác. Coordinator giữ cả hai cờ nên chỉ mở input khi **đủ điều kiện**.
7. Với game online, `SetUserPaused(true)` chỉ chặn input local. **Không dùng `Time.timeScale=0` để tuyên bố server đã tạm dừng trận đấu**.

**Giới hạn mẫu:** đây là một chính sách minh họa, không phải middleware toàn diện. Nếu ứng dụng có cutscene, slow motion, photo mode, quảng cáo fullscreen, in-app purchase, nhận voice chat hoặc native audio focus, cần thêm các lý do pause/input lock vào **một state owner duy nhất** và xác định thứ tự ưu tiên. Tránh dùng nhiều script cùng “khôi phục mặc định” trong callback resume.

### 5.2. Cầu nối Input System (khi dự án đã cài package)

Đoạn **tùy chọn** dưới đây dùng Unity Input System; nếu project chỉ dùng legacy Input, không thêm namespace `UnityEngine.InputSystem`. Tạo file `MobilePlayerInputGate.cs` nếu cần:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class MobilePlayerInputGate : MonoBehaviour
{
    [SerializeField] private MobileInterruptionCoordinator lifecycle;
    [SerializeField] private PlayerInput playerInput;

    private void OnEnable()
    {
        if (lifecycle == null)
            return;

        lifecycle.InputPermissionChanged += Apply;
        Apply(lifecycle.CanAcceptLocalInput);
    }

    private void OnDisable()
    {
        if (lifecycle != null)
            lifecycle.InputPermissionChanged -= Apply;
    }

    private void Apply(bool allowed)
    {
        if (playerInput == null)
            return;

        if (allowed)
            playerInput.ActivateInput();
        else
            playerInput.DeactivateInput();

        // Với virtual joystick và cached input tự viết,
        // phải reset thêm held state ở input owner.
    }
}
```

**Quan trọng:** nếu UI Pause và gameplay dùng chung `PlayerInput` bị deactivate, người chơi có thể không bấm được nút Resume. Trong production, tách **UI action map / input owner** khỏi gameplay action map, hoặc dùng logic map switching phù hợp. Bridge chỉ minh họa input gameplay; không giả định API tự xử lý mọi touch/gesture của plugin khác.

## 6. Ghi checkpoint khi pause: nhỏ, đồng bộ và có đường dự phòng

Một thao tác save **đợi coroutine chạy 15 frame** hoặc **Task tiếp tục trong background** có thể không hoàn tất nếu OS suspend/kill process ngay sau callback. Bởi vậy đường `OnApplicationPause(true)` nên **rất ngắn**: lấy snapshot dữ liệu đã chuẩn bị sẵn và ghi nhanh nếu dirty. Những save lớn nên diễn ra **trước đó**, vào điểm checkpoint có kế hoạch, không dồn vào lúc hệ điều hành gián đoạn.

### 6.1. Tại sao dùng hai khe lưu?

Nếu chỉ có `progress.json` và dùng `File.WriteAllText` trực tiếp để ghi đè, hệ điều hành kill tiến trình giữa lúc ghi có thể để lại file dở. **Two-slot journal** dùng `progress-0.json` và `progress-1.json`:

```text
Lần lưu 1 -> slot 1 (sequence = 1)
Lần lưu 2 -> slot 0 (sequence = 2)
Lần lưu 3 -> slot 1 (sequence = 3)

Khi ghi slot mới:
  Slot cũ còn nguyên cho tới khi slot mới hoàn tất.

Khi khởi động:
  Đọc cả hai -> kiểm phiên bản, cấu trúc, checksum
             -> chọn sequence hợp lệ lớn nhất.
```

Đây là **cách giảm khả năng mất cả bản save**, không phải bảo đảm chống mất điện ở cấp filesystem: dữ liệu có thể còn trong OS cache; `File.WriteAllText` đóng stream nhưng không hứa mọi thiết bị/OS đã flush toàn bộ storage bền vững. Checksum đơn giản cũng **không phải bảo vệ chống sửa dữ liệu hoặc gian lận**. Với giao dịch giá trị cao, cân nhắc cơ chế transaction/database/backend phù hợp.

### 6.2. C# mẫu: MobileCheckpointStore

Ví dụ chỉ lưu **level index và coins** để tập trung vào lifecycle; game thật có thể thêm HP, inventory ID, quest state, timestamp và schema migration. Store được đặt trên GameObject bền vững của bootstrap scene. Tạo file **`MobileCheckpointStore.cs`**:

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class MobileCheckpointStore : MonoBehaviour
{
    private const string Magic = "GAME_UNITY_CHECKPOINT_V1";
    private const int SchemaVersion = 1;

    [Serializable]
    private sealed class SaveRecord
    {
        public string magic;
        public int version;
        public long sequence;
        public int levelIndex;
        public int coins;
        public int checksum;
    }

    private int levelIndex;
    private int coins;
    private long sequence;
    private bool dirty;

    public int CurrentLevel => levelIndex;
    public int Coins => coins;
    public bool IsDirty => dirty;

    private void Awake()
    {
        SaveRecord slot0 = ReadSlot(0);
        SaveRecord slot1 = ReadSlot(1);

        SaveRecord best = slot0 == null ? slot1
            : slot1 == null ? slot0
            : slot0.sequence >= slot1.sequence
                ? slot0 : slot1;

        if (best != null)
        {
            levelIndex = best.levelIndex;
            coins = best.coins;
            sequence = best.sequence;
        }

        dirty = false;
    }

    // Gọi từ game-state owner khi progress thay đổi;
    // không cần gọi từ mọi MonoBehaviour.Update.
    public void RecordProgress(int newLevel, int newCoins)
    {
        if (newLevel < 0 || newCoins < 0)
            return;

        if (levelIndex == newLevel && coins == newCoins)
            return;

        levelIndex = newLevel;
        coins = newCoins;
        dirty = true;
    }

    public bool TrySaveIfDirty()
    {
        if (!dirty)
            return true;

        SaveRecord record = new SaveRecord
        {
            magic = Magic,
            version = SchemaVersion,
            sequence = sequence + 1,
            levelIndex = levelIndex,
            coins = coins
        };
        record.checksum = CalculateChecksum(record);

        // Luôn ghi vào slot còn lại; slot thành công
        // trước đó vẫn tồn tại nếu lần ghi mới hỏng.
        int slot = (int)(record.sequence % 2);

        try
        {
            string json = JsonUtility.ToJson(record);
            File.WriteAllText(
                GetSlotPath(slot), json, Encoding.UTF8);

            sequence = record.sequence;
            dirty = false;
            return true;
        }
        catch (Exception error)
        {
            // Giữ dirty để thử lại ở checkpoint sau.
            Debug.LogWarning(
                "Checkpoint chưa lưu được: " +
                error.Message, this);
            return false;
        }
    }

    private static string GetSlotPath(int slot)
    {
        return Path.Combine(
            Application.persistentDataPath,
            "progress-" + slot + ".json");
    }

    private static SaveRecord ReadSlot(int slot)
    {
        try
        {
            string path = GetSlotPath(slot);
            if (!File.Exists(path))
                return null;

            string json = File.ReadAllText(
                path, Encoding.UTF8);
            SaveRecord record =
                JsonUtility.FromJson<SaveRecord>(json);

            if (record == null || record.magic != Magic
                || record.version != SchemaVersion
                || record.sequence <= 0
                || record.levelIndex < 0 || record.coins < 0
                || record.checksum
                   != CalculateChecksum(record))
                return null;

            return record;
        }
        catch (Exception)
        {
            // File hỏng, permission lỗi, JSON sai...
            // Thử slot còn lại; không crash ở startup.
            return null;
        }
    }

    // Checksum minh họa phát hiện hỏng dữ liệu ngẫu
    // nhiên, KHÔNG phải mã hóa hoặc chống gian lận.
    private static int CalculateChecksum(SaveRecord value)
    {
        unchecked
        {
            int hash = 17;
            hash = hash * 31 + value.version;
            hash = hash * 31
                + (int)(value.sequence
                         ^ (value.sequence >> 32));
            hash = hash * 31 + value.levelIndex;
            hash = hash * 31 + value.coins;
            return hash;
        }
    }
}
```

### 6.3. Luồng kiểm thử store

1. Tại checkpoint 1, gọi `RecordProgress(1, 50)` và `TrySaveIfDirty()`: tạo record sequence 1.
2. Tại checkpoint 2, gọi `RecordProgress(2, 80)` và lưu: tạo sequence 2 trong slot còn lại.
3. Đóng/rerun build bình thường: store chọn sequence 2 và khôi phục **level 2, 80 coins**.
4. Giả lập slot mới bị hỏng **trên bản sao dữ liệu test**: store có thể đọc slot 1 (sequence 1), lùi về **level 1, 50 coins**, tốt hơn mất toàn bộ dữ liệu.
5. Thử không đổi gì sau khi save: `TrySaveIfDirty()` không ghi thêm file; các callback pause/focus gần nhau không tạo nhiều bản lưu vô ích.
6. Thử thiết bị gần đầy storage/permission error: hàm trả `false` và vẫn giữ `dirty=true` để thử lại, không tuyên bố save thành công.

**Điều cần ghi rõ khi áp dụng production:**

- Store không có mã hóa, chống giả mạo, đồng bộ cloud, migration nhiều version hoặc rollback khi user chỉnh thiết bị; nó là ví dụ **checkpoint nhỏ cho bài lifecycle**.
- `JsonUtility` hỗ trợ tập dữ liệu theo quy tắc Unity serialization; với dictionaries/polymorphism, cần DTO/serializer được kiểm chứng. Không serialize trực tiếp GameObject/Transform để khôi phục vô điều kiện sau relaunch.
- Mảng đầu vào/field phải được **validate theo logic gameplay** sau khi đọc: coins không âm chưa chứng minh đây là giá trị hợp lệ của một giao dịch.
- Nếu sequence đã chạm giới hạn kiểu `long` hoặc dữ liệu bị copy từ phiên khác, phải có policy xử lý; code mẫu hướng tới phiên thông thường, không xử lý overflow đặc biệt.
- Việc gọi `File.WriteAllText` vẫn là **I/O đồng bộ trên Main Thread**, có thể gây hitch nếu dữ liệu lớn hoặc flash storage chậm. Giữ record nhỏ, đo thời gian ghi, và lưu lớn **ngoài callback pause**.
- Lưu progress sớm ở các mốc gameplay; việc có hai khe không cứu phần tiến trình **chưa từng được ghi** trước khi OS kill.

## 7. Thời gian và tác vụ bất đồng bộ sau gián đoạn

### 7.1. Đồng hồ game khác đồng hồ thực và đồng hồ server

| Đồng hồ | Ví dụ sử dụng | Cảnh báo |
| --- | --- | --- |
| **Scaled game time** như `Time.time`, `Time.deltaTime` | Gameplay offline, hồi chiêu được pause cùng game. | `Time.timeScale=0` ngừng tiến triển theo game time. |
| **Unscaled/realtime** như `Time.unscaledDeltaTime`, `Time.realtimeSinceStartup` | Hiệu ứng UI, đo elapsed time khi app còn chạy. | Không mặc định coroutine/UI tiếp tục chạy trong lúc OS suspend. |
| **Wall clock** như `DateTimeOffset.UtcNow` | Ghi thời điểm checkpoint, nhắc giờ ngoài đời. | Người dùng/OS có thể chỉnh đồng hồ; không tin để xác nhận reward kinh tế. |
| **Server-authoritative time** | Match timer, hồi chiêu online, phiên giao dịch cần chống giả mạo. | Client cần resync/ước lượng offset và xử lý latency. |

**Ví dụ:** người chơi offline đang ở đếm ngược 10 giây thì chuyển app sang background 18 giây. Nếu game thiết kế **pause world**, khi resume bộ đếm nên còn xấp xỉ 10 giây, không tự trừ đi 18 giây. Với **trận online**, server có thể đã tiếp tục 18 giây; khi client trở lại phải hiển thị **trạng thái mới từ server**, không tiếp tục timer local cũ như chưa có gì xảy ra.

### 7.2. Đừng cố “bù” toàn bộ frame bị bỏ qua

Trên mobile, app có thể không nhận update trong hàng chục giây. Nếu code đo một khoảng delta rất lớn rồi gọi:

```csharp
// PHẢN MẪU: cố mô phỏng lại mọi physics tick đã mất
// trong một frame ngay sau resume.
// while (simulatedTime < wallClockNow)
// {
//     SimulateFullWorldOneFixedStep();
//     simulatedTime += fixedDelta;
// }
```

thì một lần quay lại app có thể khiến CPU làm hàng nghìn bước vật lý và treo. Unity có cơ chế bước cố định và giới hạn delta riêng, nhưng **game code không được tự tạo vòng bù vô hạn**.

Offline game nên **đóng băng gameplay time** nếu đang pause. Những idle game cố ý tính phần thưởng offline cần **công thức tổng hợp có giới hạn và kiểm tra gian lận**; không mô phỏng mỗi frame đã mất. Online game phải **đồng bộ lại từ server**.

### 7.3. Coroutine, Task, tải scene và asset

- `Coroutine` chạy trên Main Thread qua các bước `yield`. Nó **không bảo đảm tiếp tục** khi process bị suspend/kill, và không thể thay cho checkpoint bền vững.
- `Task.Run` cũng không có bảo đảm hoàn thành khi OS chấm dứt process. Không đưa `Transform`/`GameObject` vào worker và tiếp tục dùng sau scene unload.
- `Resources.LoadAsync`, Addressables hoặc `SceneManager.LoadSceneAsync` có thể đang tải dở; sau resume kiểm lại **request/handle còn hợp lệ và scene owner còn sống**, không dùng kết quả của đời scene cũ.
- Nếu cần hủy request cũ, dùng cancellation/generation token theo API của hệ thống tải. Không gọi UnityEngine APIs không thread-safe từ callback Task worker.
- Nếu player build bị kill rồi launch lại, mọi **in-memory queue, Task, coroutine và static cache** đều không phải dữ liệu phục hồi đáng tin cậy. Chỉ state đã lưu hoặc server state có thể dùng để dựng lại.

### 7.4. Khi nào xử lý resume là an toàn?

Một chuỗi bước hợp lý:

1. Nhận tín hiệu `Pause(false)` hoặc `Focus(true)`, **cập nhật cờ**.
2. Nếu focus vẫn mất hoặc OS còn paused, **chưa** mở input.
3. Kiểm game mode và trạng thái người chơi tự pause.
4. Offline: restore dữ liệu/scene nếu cần, kiểm load xong, khôi phục **base game timeScale** nếu user không pause.
5. Online: kiểm connection, xác thực/rejoin khi cần, nhận state authoritative, loại các lệnh local stale.
6. Xác minh audio/input device và UI overlay theo từng platform.
7. Cho input hoạt động trở lại **sau khi** các điều kiện quan trọng thỏa mãn.

Không nhất thiết mọi bước chạy trong **cùng một frame**. Giao diện có thể hiện **“Đang kết nối lại…”** hoặc spinner dùng unscaled time, nhưng game logic quan trọng không được dựa vào state chưa xác thực.

## 8. Resume trong trò chơi nhiều người: không pause được thế giới server

Với game online realtime, việc một client bị background **không làm server pause**. Khi resume:

```text
Mobile client background
          |
     Khóa local input
          |
  Kết nối có thể còn hoặc mất
          |
      Foreground + Focus
          |
     Kiểm transport/session
       /                \
  Còn kết nối         Đã mất kết nối
       |                 |
  Xin snapshot       Reconnect/auth
  hoặc kiểm sync     theo session ID
       |                 |
       +--------+--------+
                |
       Nhận server state mới
                |
   Kiểm player object / owner /
   match phase / positions / HP
                |
       Bỏ input queue cũ không hợp lệ
                |
      SetNetworkReady(true)
                |
         Mở lại local input
```

**Không gọi `SetNetworkReady(true)` ngay khi `OnApplicationPause(false)` tới.** App có thể trở lại mạng Wi-Fi khác, transport cũ timeout, server đã chuyển round, player bị đánh bại hoặc host đã rời.

### 8.1. Những dữ liệu cần xác minh sau reconnect

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| **Connection/authentication** | Có còn cùng tài khoản và session hợp lệ không? Có duplicate login? |
| **Player ownership** | Local client còn sở hữu đúng NetworkObject/player avatar không? |
| **Game phase** | Trận còn tiếp diễn, đã kết thúc, hay chuyển scene? |
| **Player state** | HP/position/inventory/cooldown hiện tại từ server là gì? |
| **Input commands** | Những lệnh cũ đã được ack hay cần bỏ? Có request ID/idempotence? |
| **Interpolation/prediction** | Snapshot buffer cũ có còn hợp lệ hay phải khởi tạo lại? |
| **UI/audio** | Loading overlay, chỉ báo reconnect, voice chat và mix âm đã đúng? |

**Không replay mù tất cả input đã được queue trong 18 giây offline**: một lệnh “bắn” hoặc “mua item” có thể đã hết hiệu lực, server đã xử lý hoặc người chơi không còn vị trí đó. Với các hành động có retry hợp lệ, dùng request ID/idempotence; với movement thời gian thực thường bỏ input cũ và bắt đầu lại từ snapshot mới.

### 8.2. Nếu session không khôi phục được

Chuyển sang trạng thái **Disconnected / Session Expired**, hiển thị lựa chọn reconnect hoặc trở về menu, không “giả vờ vẫn online” bằng state local cũ. Nếu game có reconnect grace period, thời hạn phải do **server** áp; client không tự kéo dài bằng `Time.timeScale`.

## 9. Gián đoạn bởi UI hệ thống, âm thanh và thiết bị nhập

| Nguồn gián đoạn | Điều có thể xảy ra | Chính sách nên kiểm thử |
| --- | --- | --- |
| **Home/app switcher** | Focus loss, pause/background, có thể suspend. | Chặn input, checkpoint nhanh, restore/resync khi quay lại. |
| **Khóa màn hình** | App không nhận frame hoặc bị suspend; audio focus đổi. | Không dựa coroutine để lưu, tránh audio/gameplay chạy ngoài chủ ý. |
| **Cuộc gọi/notification shade** | Focus/pause/audio interruption thay đổi theo OS. | Callback idempotent, không resume sớm, kiểm microphone/audio. |
| **Bàn phím ảo** | Focus thay đổi dù game vẫn ở foreground. | Không reset level, không tự logout; UI text input vẫn hoạt động. |
| **Dialog cấp quyền** | Input và focus bị hệ thống chiếm; permission có thể bị từ chối. | Chỉ tiếp tục tính năng sau khi đã kiểm quyền, có fallback. |
| **Quảng cáo fullscreen/in-app purchase** | SDK có thể dùng native Activity/ViewController, callback và UI chồng lên game. | Có **interruption owner**, khóa gameplay input, kiểm transaction/result sau khi đóng SDK. |
| **Audio focus loss** | Nhạc/game audio có thể bị giảm/tạm dừng. | Resume audio theo policy và native SDK; không tự phát lại mọi clip. |
| **Tay cầm Bluetooth ngắt/nối** | Input device thay đổi khi app background. | Kiểm control scheme và release held input; gamepad reconnect test. |
| **Thiếu bộ nhớ** | OS kill process hoặc gửi memory pressure event. | Peak memory budget, checkpoint trước, cold-start recovery. |
| **Network switch Wi-Fi → mobile** | Connection có thể mất dù focus trở lại bình thường. | Transport/session revalidation, không gửi lệnh stale. |

**Với plugin native/SDK**, một số callback của SDK có thể báo “dialog closed” trước/sau Unity focus callbacks. Đừng mở input trong cả hai nơi độc lập. Cho dialog/ad/purchase manager **đăng ký một lý do khóa input** vào lifecycle owner; chỉ khi **tất cả lý do khóa** đã được giải tỏa mới cho chơi tiếp.

### 9.1. Audio pause và UI cần tách owner

Ví dụ khi offline game bị OS pause, có thể đặt game music/ambient/3D SFX ở trạng thái pause. Tuy nhiên:

- Một **pause menu** vẫn có thể cần âm UI và animation dùng unscaled time.
- AudioSource có `ignoreListenerPause` hoặc AudioMixer snapshots phải được cấu hình theo workflow đúng phiên bản.
- Khi OS lấy mất audio focus, có thể cần một bước native audio-session recovery ngoài việc đổi biến Unity.
- Không cho callback Resume tự phát lại một `AudioSource.Play()` nếu track đã được paused/stopped vì lý do khác.
- Không để quảng cáo native và game audio đồng thời phát nếu SDK đã yêu cầu âm thanh riêng.

**Test thực tế trên iOS và Android là bắt buộc**; trình giả lập hoặc Unity Editor không đại diện đầy đủ cho interruption/audio focus trên mọi mẫu máy.

## 10. Phân tích hiệu năng của pause và resume

Gián đoạn có thể kéo theo **I/O save, asset reload, shader warm-up, khôi phục render targets, audio reinitialization hoặc networking handshake**. Mục tiêu không phải chỉ “resume không crash”, mà còn **không xuất hiện frame khựng vô hạn hoặc state sai**.

| Phép đo | Dùng để phát hiện |
| --- | --- |
| `OnApplicationPause(true)` → checkpoint duration (ms) | I/O sync quá lâu trên Main Thread. |
| `OnApplicationPause(false)` → ready/input available (ms) | Thời gian người chơi phải chờ sau resume. |
| CPU Main/Render Thread Timeline | Các callback hoặc scene activation làm spike. |
| Frame p95/p99 sau resume | Trải nghiệm ổn định hay có nhiều frame xấu. |
| GC.Alloc/Memory Profiler | Tạo object khi khôi phục UI, giữ asset trùng, leak sau mỗi vòng. |
| Texture/graphics memory | Tài nguyên render bị tái tạo, peak memory và thiết bị GPU yếu. |
| Audio latency/cutoff | Nhạc/hit cues bị phát lại sai hoặc bị mất. |
| RTT/jitter/reconnect time | Resume online có thật sự cập nhật trạng thái server? |
| Checkpoint sequence/load outcome | Recovery dùng bản mới hay fallback bản trước? |

**Đo trên player build**, không chỉ Editor Play Mode. Unity Profiler và log giúp khoanh vùng nhưng instrumentation có overhead. Khi đo release performance, dùng cấu hình gần phát hành và thiết bị thấp nhất trong danh sách hỗ trợ.

### 10.1. Đừng log dữ liệu lớn ngay trong pause

Lưu log trong callback từng frame hoặc dựng JSON khổng lồ khi OS chuẩn bị suspend có thể tự kéo dài callback. Chỉ ghi một vài dấu mốc/đếm tổng, sau đó gửi telemetry khi session hoạt động bình thường. Không log account tokens, session secrets hay nội dung save riêng tư.

### 10.2. Thời gian resume không đồng nghĩa tất cả do Unity

Giả sử người dùng quay lại và thấy màn “Đang kết nối” 2 giây. Trong đó:

- 300 ms xác nhận network transport;
- 900 ms xác thực/reconnect với server;
- 400 ms tải snapshot mới;
- 400 ms dựng lại scene/animation/UI.

Đây là **ví dụ giả định các pha nối tiếp**, không phải con số chuẩn. Nếu các bước chồng lấn, không cộng chúng để giải thích wall-clock. Hãy đánh dấu mỗi pha trong trace để không tối ưu texture trong khi phần chậm chính là authentication.

## 11. Ma trận kiểm thử lifecycle trên thiết bị thật

Để kiểm được ứng dụng **Android/iOS** đúng nghĩa, phải có các build dành cho thiết bị mục tiêu, không chỉ nhấn nút Pause trong Unity Editor. Với Android, dùng thao tác Home, Recent Apps, notification shade, khóa màn hình và công cụ log của thiết bị; với iOS, dùng Home/app switcher, cuộc gọi giả lập theo khả năng môi trường test, audio interruptions và công cụ debug của Xcode khi có.

| Trường hợp | Cách kích hoạt | Kết quả mong đợi |
| --- | --- | --- |
| **Khởi động lần đầu** | Xóa data bản test, mở app. | Có trạng thái mặc định hợp lệ; không nhầm callback pause=false ban đầu với resume sau gián đoạn. |
| **User pause rồi OS pause** | Bấm Pause, bấm Home, quay lại. | Vẫn ở menu Pause; không tự unpause do focus=true. |
| **Focus lost không pause** | Mở notification/bàn phím ảo theo platform. | Không reset scene; input gameplay bị khóa theo policy, text UI vẫn hoạt động. |
| **Pause(true) rồi Focus(false)** | Home/khóa màn hình trên thiết bị có trình tự này. | Checkpoint tối đa một lần nếu dirty; trạng thái cuối nhất quán. |
| **Focus(false) rồi Pause(true)** | Cùng kịch bản trên thiết bị/OS có trình tự khác. | Không có xử lý double pause, không nhân đôi thay đổi state. |
| **Resume chưa có focus** | Thử system UI khi app chuẩn bị quay lại. | Không bật gameplay input cho đến khi focus hợp lệ. |
| **Pause lặp lại cùng giá trị** | Test callback/harness với hai lần true. | Không ghi lặp checkpoint khi không có dữ liệu mới; side effect idempotent. |
| **Offline timeScale** | Đợi 10 giây game, OS pause 18 giây. | Timer gameplay đóng băng theo policy, không trừ 18 giây khi resume. |
| **Pause menu animation** | Hiện menu khi timeScale=0. | Animation/transition dùng unscaled time vẫn chạy khi app có frame. |
| **Held touch/joystick** | Giữ nút chạy rồi chuyển app, thả tay. | Khi quay lại nhân vật không tiếp tục chạy do cached input cũ. |
| **Audio focus** | Cuộc gọi/nhạc từ app khác. | Không có hai luồng âm chồng hoặc nhạc restart sai vị trí. |
| **Bàn phím ảo** | Nhập tên/ô chat, đóng bàn phím. | Không logout, mất save hoặc load lại level vì focus đổi. |
| **Checkpoint dirty** | Tăng coins, bấm Home. | Ghi được record nhỏ trong giới hạn thời gian thực tế đã đo. |
| **Checkpoint clean** | Không đổi state, focus/pause nhiều lần. | Không tạo file mới và không kéo dài callback vô ích. |
| **Hỏng slot mới** | Sao lưu file test, cố ý làm hỏng slot có sequence cao. | Fallback slot hợp lệ trước đó; không crash. |
| **Force-stop/process kill** | Android/iOS test theo cơ chế OS, **không** giả lập bằng menu Quit. | Khởi động lại từ checkpoint gần nhất; không dựa `OnApplicationQuit`. |
| **Thiếu bộ nhớ** | Device RAM thấp, chuyển qua app nặng. | Nếu bị kill, khôi phục từ checkpoint; không kỳ vọng lowMemory callback luôn chạy. |
| **Async scene load** | OS pause khi đang load scene/Addressables. | Resume không instantiate trùng, không dùng handle đã invalid. |
| **Online mất mạng** | Pause rồi tắt Wi-Fi hoặc chuyển sang dữ liệu di động. | Không mở input trước reconnect/resync; có timeout/fallback. |
| **Online phase đổi** | Client background trong lúc server kết thúc round. | Resume nhận phase mới, không chạy tiếp trận cũ. |
| **SDK permission/ad** | Mở dialog quyền hoặc quảng cáo theo SDK test. | Input lock và audio policy được xử lý, không double resume. |
| **Gamepad reconnect** | Ngắt/nối tay cầm qua Bluetooth khi background. | Control scheme được nhận lại, không giữ action pressed cũ. |
| **20 vòng background/foreground** | Lặp liên tục với các scene khác nhau. | Không tăng memory vô hạn, nhân đôi listener, audio hoặc save. |
| **Android/iOS phiên bản khác** | Thử nhiều OS/device/graphics API. | Các khác biệt callback được ghi lại và policy vẫn đạt. |

**Tiêu chí đạt phải đo được.** Ví dụ “không crash” chưa đủ: cần biết **level/coins khôi phục đúng**, input không tự giữ, thời gian nối lại mạng có ngưỡng, không có music playback trùng và không tăng footprint sau 20 vòng.

### 11.1. Không dùng test từ Editor để kết luận hành vi OS

Nhấn mất focus của cửa sổ Game View trong Editor **không tái tạo** việc mobile OS suspend process hay reclaim RAM. Editor hỗ trợ kiểm state machine nhanh nhưng không thay:

- Android player build trên vài thiết bị RAM/GPU thấp và cao.
- iOS player build trên thiết bị thật; simulator chỉ hỗ trợ một phần.
- Thử cold start, background/foreground và force-stop/termination.
- Thử quảng cáo/permission SDK đúng phiên bản trong release pipeline.
- Đo CPU/GC/Memory và network behavior trên thiết bị đích.

## 12. Lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm chứng/sửa |
| --- | --- | --- |
| Nhạc tự phát lại sau cuộc gọi | Resume gọi `AudioSource.Play()` dù trước đó đang paused/stopped. | Audio owner lưu state, kiểm audio focus và mixer policy. |
| Người chơi bị mất pause menu | `OnApplicationFocus(true)` ép `Time.timeScale=1` không xét userPaused. | Tách user pause và OS pause; chỉ một time owner. |
| Bàn phím chat mở làm level reset | Coi mọi Focus(false) là ứng dụng đóng. | Chỉ chặn gameplay input, giữ session/scene; test keyboard. |
| App vào background nhưng vẫn chạy AI offline | Chỉ khóa input, quên pause gameplay time. | Chính sách offline: cờ + timescale + kiểm Update vẫn chạy. |
| Online resume thấy player ở vị trí cũ | Cho input trở lại trước khi nhận snapshot server. | Mark network not ready, reconnect/resync và validate ownership. |
| Input joystick bị “kẹt” | Không reset cached touch/held state khi mất focus. | Deactivate gameplay actions, reset controller state và re-arm khi focus. |
| Vòng pause save làm giật 200 ms | Serialize/file write lớn trong callback. | Save checkpoint nhỏ trước, đo I/O, trì hoãn dữ liệu không critical. |
| Save không bao giờ được ghi khi force-stop | Chỉ lưu trong `OnApplicationQuit`. | Lưu định kỳ theo checkpoint; pause chỉ là cơ hội bổ sung. |
| File JSON bị hỏng không mở được game | Ghi đè trực tiếp một file, không validate. | Two-slot/backup, schema validation, graceful fallback. |
| Checkpoint cũ bị load sai | Chọn slot theo tên thay vì sequence hợp lệ. | Kiểm version/checksum và chọn record mới nhất hợp lệ. |
| Resume làm FPS tụt trong vài giây | Recreate resources, tải asset, shader warm-up hoặc GC. | Profiler Timeline và Memory; phân pha resume, tránh burst work. |
| Online bị nhiều lệnh bắn cũ khi quay lại | Replay input queue trong thời gian offline. | Hủy stale commands, request ID và authoritative resync. |
| Giờ hồi chiêu online sai | Dùng thời gian client scaled khi app background. | Dựa server time/tick và trạng thái xác minh sau resume. |
| Coroutine đang tải scene tạo hai scene | Resume gọi lại load mà không kiểm request/owner/generation. | State machine load, cancel/ignore stale completion. |
| Game không có âm sau resume | Native audio focus chưa được khôi phục hoặc nhiều owner cùng mute. | Test audio session plugin, tập trung một audio owner. |
| Memory tăng sau mỗi 20 lần resume | Listener không unsubscribe, asset handles hoặc cache tăng. | Snapshot diff, kiểm subscriptions/Addressables release. |
| Thấy callback true/false khác tài liệu | Unity/Android/iOS/keyboard behavior có khác biệt. | Ghi log thứ tự thực tế và kiểm policy theo trạng thái hợp nhất. |
| Client tự dừng cả game online bằng timeScale=0 | Dùng logic pause offline cho phiên mạng. | Đặt online policy riêng, server tiếp tục authoritative simulation. |

## 13. Bài thực hành: gián đoạn trong game HarborRun

**Bối cảnh giả định:** `HarborRun` là game Unity phát hành trên Android và iOS, gồm **chế độ chơi offline** và một **chế độ co-op online**. Game có nhân vật điều khiển bằng touch/Input System, audio mix, một scene gameplay có checkpoint level/coins, và UI pause. Đội kiểm thử trên Android cấu hình thấp ở mục tiêu **30 FPS**.

### 13.1. Dữ kiện

| Thành phần | Dữ liệu giả định |
| --- | --- |
| Mục tiêu frame | **30 FPS**, ngân sách khoảng **33,33 ms/frame**. |
| Trạng thái offline ban đầu | Level 4, coins 120; người chơi đang ở menu pause. |
| Thời gian ở background | **18 giây**. |
| Đồng hồ đếm ngược offline | Còn **10 giây** ngay trước OS pause. |
| Checkpoint slot 0 | Sequence **42**, level 4, coins 120, dữ liệu hợp lệ. |
| Checkpoint slot 1 | Sequence **41**, level 4, coins 100, dữ liệu hợp lệ. |
| Lần ghi tiếp theo | Sequence **43**, level 5, coins 140, bị gián đoạn làm slot mới không hợp lệ. |
| Thời gian ghi snapshot nhỏ | **8 ms** trong một phép thử riêng trên thiết bị. |
| Thời gian ghi save lớn | **150 ms** trong một phép thử khác, không cộng với 8 ms. |
| Phiên co-op online | Server tiếp tục trận trong **18 giây** client background. |
| Tình huống mạng | Wi-Fi mất khi background; client có thể phải reconnect. |

**Giả định:** dữ liệu slot 42 và 41 đã được ghi thành công trước lần 43; checksum/version validation phát hiện bản 43 hỏng. Không có yêu cầu đồng bộ cloud, và các số thời gian trên là dữ kiện học tập **không phải benchmark thiết bị thật**.

### Câu hỏi

1. Giải thích sự khác nhau giữa `OnApplicationFocus(false)` và `OnApplicationPause(true)`. Khi mở bàn phím ảo, code nên làm gì để không reset level?
2. Nếu người chơi đã tự pause trước khi bấm Home, sau `Pause(false)` và `Focus(true)` trạng thái **userPaused** nên còn thế nào? Có nên ép `Time.timeScale=1`?
3. Với offline countdown còn 10 giây trước background 18 giây, game thiết kế pause world nên hiển thị còn bao nhiêu giây khi quay lại?
4. Tính tỷ lệ 8 ms và 150 ms so với ngân sách frame **33,33 ms**. Tại sao không nên dồn save lớn 150 ms vào callback system pause?
5. Khi thử ghi sequence 43 hỏng, store hai khe chọn record nào và khôi phục level/coins bao nhiêu? Đó có phải bảo đảm dữ liệu **không bao giờ mất** không?
6. Nếu ứng dụng bị force-stop mà không gọi `OnApplicationQuit`, gameplay phục hồi bằng dữ liệu nào? Vì sao không thể chỉ rely vào một coroutine save khởi động lúc pause?
7. Trong online mode, server tiếp tục 18 giây. Khi client resume, vì sao không thể tiếp tục dùng HP/position/cooldown trước background ngay lập tức?
8. Liệt kê cách quản lý held touch, audio focus, UI unscaled time và những input actions của menu.
9. Thiết kế một test có trình tự **Focus(false) → Pause(true) → Pause(false) → Focus(true)** và một test **Pause(true) → Focus(false) → Focus(true) → Pause(false)**. Ở mỗi bước, input được phép hay không và khi nào phải save?
10. Đề xuất ma trận ít nhất tám test trên Android/iOS: Home, keyboard, call, screen lock, network switch, reconnect, low memory, process kill, audio và scene loading.

### Gợi ý tự đối chiếu

- **Mất focus** liên quan quyền input/focus, **OS pause** liên quan vòng đời ứng dụng. Đường keyboard không nên xóa tiến trình.
- `userPaused` vẫn **true** khi trở lại; vì vậy offline game vẫn pause cho tới khi người chơi chủ động Resume.
- Countdown offline giữ xấp xỉ **10 giây** vì thiết kế đã đóng băng game time; app không chạy 18 giây không được tự tính thành 18 giây gameplay.
- `8/33,33≈24%` budget một frame; `150/33,33≈4,5` lần budget, đủ gây hitch rõ nếu chạy trên Main Thread giữa frame. Không cộng 8 ms + 150 ms vì hai phép thử độc lập.
- Slot sequence **43 bị hỏng** bị từ chối. Store chọn record hợp lệ có sequence lớn nhất **42**, khôi phục **level 4, coins 120**. Mất tiến trình chưa kịp commit là có thể; two-slot giảm rủi ro mất cả hai bản.
- Force-stop/OS kill có thể bỏ qua quit/pause callbacks. Chỉ dữ liệu **đã lưu thành công** hoặc server-authoritative state mới là cơ sở phục hồi.
- Online client phải xác minh **transport/session/ownership, server snapshot, match phase** rồi mới mở input. Server không pause theo `Time.timeScale` của điện thoại.
- Cả hai thứ tự callback phải dẫn tới cùng trạng thái hợp nhất: **input chỉ mở khi focus và không OS paused**, và với online còn phải network ready; save chỉ khi dirty, xử lý callback lặp idempotent.

## 14. Checklist triển khai mobile interruption

- [ ] Đã phân biệt user pause, OS pause, focus và process termination; không dùng một cờ cho tất cả.
- [ ] Callback `OnApplicationPause`/`OnApplicationFocus` không phụ thuộc một thứ tự cố định.
- [ ] `OnApplicationQuit` chỉ best effort; dữ liệu quan trọng được checkpoint trước các gián đoạn khó dự đoán.
- [ ] Có một lifecycle/input owner xử lý callback lặp và giữ trạng thái nhất quán.
- [ ] Offline game pause đúng gameplay clock; online game không dừng server bằng `Time.timeScale`.
- [ ] Menu UI/animation sử dụng unscaled time khi cần, vẫn hoạt động trong pause nếu app còn frames.
- [ ] Input bị chặn lúc mất focus/OS pause và held touch/actions được reset theo hệ input của game.
- [ ] Khi resume, input chỉ mở lại sau khi focus, user pause và network/session readiness đều hợp lệ.
- [ ] Audio pause/duck/resume có owner riêng, tôn trọng native audio focus và lựa chọn người chơi.
- [ ] Checkpoint có dirty flag, schema/version, kiểm đầu vào và fallback khi file lỗi.
- [ ] Save đường pause đủ nhỏ, chạy nhanh và đo trên flash storage của thiết bị thật; không phụ thuộc coroutine/Task để hoàn tất.
- [ ] Đã test mất process giữa khi ghi, khôi phục slot trước, kiểm không báo save thành công giả.
- [ ] Scene load/Addressables/coroutine/Task có xử lý hủy và bỏ kết quả stale.
- [ ] Có kế hoạch reconnect, resync server state, bỏ input/network commands quá hạn và báo session expired.
- [ ] Không để keyboard, permission dialog, quảng cáo native hoặc cuộc gọi gây resume/reset sai.
- [ ] Đã kiểm áp lực bộ nhớ, peak khi resume, CPU/GC frame p95/p99 và thời gian ready trở lại.
- [ ] Có test Home/Recent Apps/lock screen/audio/network switch và force-stop trên **Android/iOS player builds**.
- [ ] Không log dữ liệu nhạy cảm, không spam Console ở callback lifecycle; có telemetry đủ để truy lỗi.

**Ghi nhớ:** Trên thiết bị di động, “pause” không đồng nghĩa “mất focus”, và “resume” không đồng nghĩa “ngay lập tức tiếp tục”. Hãy **lưu checkpoint sớm**, xử lý callback như các tín hiệu trạng thái có thể tới khác thứ tự, **chặn input trong lúc không sẵn**, phục hồi clock/audio đúng ý định người chơi và **đồng bộ lại server** khi online. Chỉ coi giải pháp hoàn chỉnh khi đã thử **gián đoạn thật và process kill** trên thiết bị đích.

## Tài liệu tham khảo chính thức

- [Unity Scripting API — MonoBehaviour.OnApplicationPause](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnApplicationPause.html): callback pause/resume và hành vi vòng đời.
- [Unity Scripting API — MonoBehaviour.OnApplicationFocus](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnApplicationFocus.html): callback thay đổi focus, lưu ý bàn phím di động.
- [Unity Scripting API — MonoBehaviour.OnApplicationQuit](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnApplicationQuit.html): giới hạn quit callback trên platform.
- [Unity Scripting API — Application.lowMemory](https://docs.unity3d.com/ScriptReference/Application-lowMemory.html): memory pressure event.
- [Unity Scripting API — Time.timeScale](https://docs.unity3d.com/ScriptReference/Time-timeScale.html): ảnh hưởng scaled time và FixedUpdate.
- [Unity Scripting API — Time.unscaledDeltaTime](https://docs.unity3d.com/ScriptReference/Time-unscaledDeltaTime.html): UI và logic không phụ thuộc scaled time.
- [Unity Scripting API — WaitForSecondsRealtime](https://docs.unity3d.com/ScriptReference/WaitForSecondsRealtime.html): chờ theo thời gian unscaled.
- [Unity Scripting API — AudioListener.pause](https://docs.unity3d.com/ScriptReference/AudioListener-pause.html): trạng thái tạm dừng âm thanh.
- [Unity Input System — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/PlayerInput.html): quản lý action maps và input gating theo package.
- [Unity Scripting API — Application.persistentDataPath](https://docs.unity3d.com/ScriptReference/Application-persistentDataPath.html): nơi lưu dữ liệu ứng dụng.
- [Unity Scripting API — JsonUtility](https://docs.unity3d.com/ScriptReference/JsonUtility.html): JSON cho DTO có thể serialize.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU/GC/memory profiling trên player.
- [Unity Manual — Android application development](https://docs.unity3d.com/Manual/android.html): cấu hình Android và thử nghiệm trên thiết bị.
- [Unity Manual — iOS application development](https://docs.unity3d.com/Manual/iphone.html): build/đặc tính iOS theo Unity version.

> Tên callback, thời điểm focus/pause, hỗ trợ Input System, xử lý background và native audio khác nhau theo **Unity Editor, Android/iOS version, thiết bị và plugin SDK**. Khi triển khai thật, tra tài liệu đúng phiên bản project, kiểm thử trên player build và **không giả định OS luôn báo trước khi chấm dứt process**.
