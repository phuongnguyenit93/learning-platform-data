# Thiết kế state machine cho nhân vật, giao diện và vòng chơi trong Unity

> **Chương:** Kiến trúc mã  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab; lập trình hành vi bằng C# và `MonoBehaviour`; kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Biểu diễn hành vi bằng **trạng thái (state)**, **sự kiện (event)**, **điều kiện chuyển (guard)** và **hành động chuyển (transition action)**.
2. Chuyển một chuỗi `if`, biến `bool` và callback rời rạc thành **finite state machine (FSM)** có luật chuyển rõ ràng.
3. Thiết kế FSM cho **nhân vật** (Idle, Moving, Attacking, Stunned, Dead), **giao diện** và **vòng chơi** (Ready, Playing, Paused, Results).
4. Phân định trách nhiệm giữa **lõi trạng thái C#** và các `MonoBehaviour` thao tác Transform, animation, âm thanh, Canvas và input.
5. Điều phối trạng thái giữa các hệ thống mà không phụ thuộc ngầm vào thứ tự `Awake`, `OnEnable`, `Start` hoặc những singleton tự khởi tạo.
6. Kiểm tra chuyển trạng thái hợp lệ, sự kiện lặp, hành vi pause/restart, object pooling và hiệu năng trên player build.

## 1. Tại sao một trò chơi cần state machine?

Giả sử script điều khiển nhân vật dùng nhiều biến:

```csharp
public bool isMoving;
public bool isAttacking;
public bool isStunned;
public bool isDead;
```

Với bốn biến `bool`, tồn tại tối đa `2^4 = 16` tổ hợp. Một số tổ hợp không có ý nghĩa: nhân vật vừa `isDead` vừa `isAttacking`, hoặc vừa `isStunned` vừa có thể nhận lệnh di chuyển. Khi game bổ sung lăn né, hồi máu, điều khiển từ xa, animation, mạng và UI, số tổ hợp càng khó kiểm soát.

Một FSM đơn giản dùng **một trạng thái chính** tại một thời điểm:

```text
Idle ↔ Moving
  ↘     ↙
  Attacking
      ↓
     Idle

Từ Idle / Moving / Attacking → Stunned → Idle
Từ mọi trạng thái còn sống → Dead
Dead là trạng thái kết thúc của một lượt chơi.
```

Khi nhân vật đang `Attacking`, code phải biết rõ sự kiện nào cho phép rời trạng thái đó: hết thời lượng đánh, bị choáng hoặc chết. Điều này dễ kiểm tra hơn việc nhiều script tự bật/tắt các cờ `bool` không có người chịu trách nhiệm.

State machine còn hữu ích ngoài nhân vật:

- **Giao diện:** màn hình sẵn sàng, HUD gameplay, menu pause, màn hình kết quả; menu inventory và settings có thể là nhánh trạng thái riêng.
- **Vòng chơi:** chuẩn bị → chơi → tạm dừng/tiếp tục → kết quả → chuẩn bị lượt mới.
- **Kẻ địch:** tuần tra → phát hiện → truy đuổi → tấn công → quay về tuần tra hoặc chết.
- **Tác vụ kỹ thuật:** chưa nạp → đang nạp → thành công/thất bại; kết nối mạng hoặc tải Addressables cần thể hiện trạng thái chưa sẵn sàng.

**State machine không tự giải quyết mọi vấn đề kiến trúc.** Nó giúp mô tả và kiểm soát **những luật chuyển trạng thái có ý nghĩa**. Nếu hệ thống chỉ có hai hành vi độc lập rất đơn giản, một `bool` hoặc enum nhỏ có thể đủ; tránh xây dựng một framework trạng thái đồ sộ khi chưa có nhu cầu thực tế.

## 2. Thành phần của một finite state machine

| Khái niệm | Vai trò | Ví dụ trong game |
| --- | --- | --- |
| **State** | Mô tả chế độ hành vi hiện tại. | `Attacking`, `Paused`, `Results`. |
| **Event / trigger** | Yêu cầu hoặc tình huống làm phát sinh khả năng chuyển. | Người chơi nhấn Attack; nhân vật nhận stun; timer hết. |
| **Transition** | Chuyển từ state A sang state B theo luật. | `Moving → Attacking`. |
| **Guard** | Điều kiện cần đạt để cho phép transition. | Còn sống, không choáng, đủ năng lượng. |
| **Entry action** | Việc thực hiện khi vừa vào state mới. | Bắt đầu animation tấn công, mở pause panel. |
| **Exit action** | Việc thực hiện khi rời state cũ. | Dừng VFX tạm, hủy đăng ký một listener. |
| **Invariant** | Điều luôn đúng khi đang ở state. | Ở `Dead` thì không nhận input di chuyển. |
| **Terminal state** | Trạng thái chỉ có thể thoát qua quy trình reset riêng. | `Dead` hoặc `Disposed`. |

Có thể mô tả một chuyển trạng thái bằng công thức:

```text
(CurrentState, Event, Data) -- nếu Guard đúng --> NextState
                                                   |
                                                   +--> Exit/Entry + thông báo
```

Ví dụ: `(Moving, AttackPressed, stamina=30) → Attacking` nếu cần ít nhất 20 stamina. Nếu `stamina=5`, **không chuyển** và có thể trả kết quả `false` để UI báo “không đủ năng lượng”. Một event không đồng nghĩa transition luôn thành công.

### 2.1. Bảng chuyển trạng thái là hợp đồng

Với nhân vật có năm state, bảng tối thiểu:

| Từ trạng thái | Yêu cầu | Điều kiện | Sang trạng thái | Hành vi |
| --- | --- | --- | --- | --- |
| Idle | Bắt đầu di chuyển | Có input hợp lệ | Moving | Áp dụng chuyển động. |
| Moving | Ngừng input | Không còn input | Idle | Dừng chuyển động do input. |
| Idle hoặc Moving | Attack | Có quyền đánh | Attacking | Bắt đầu timer/animation đánh. |
| Attacking | Attack hoàn tất | Timer hoặc animation event hợp lệ | Idle | Bỏ khóa hành động đánh. |
| Idle/Moving/Attacking | Bị choáng | Thời lượng choáng hợp lệ | Stunned | Ngừng điều khiển, ghi timer. |
| Stunned | Hết choáng | Timer kết thúc | Idle | Khôi phục điều khiển. |
| Mọi state còn sống | Chết | Máu về 0 | Dead | Khóa input, phát tín hiệu chết. |
| Dead | Lệnh di chuyển/đánh | Không hợp lệ | Dead | Từ chối. |

Định nghĩa rõ một **nguồn sự thật (single source of truth)** cho trạng thái. `Animator` có thể biểu diễn chuyển động bằng animation state, nhưng không nên vừa để Animator vừa để script gameplay tự quyết độc lập nhân vật “đã chết” hay “đang tấn công”. Animator thường **phản ánh** gameplay state; sự kiện animation có thể thông báo “đã hoàn thành đòn đánh” nếu được kiểm soát.

### 2.2. Vẽ sơ đồ trước khi viết code

```mermaid
flowchart TD
    Idle[Idle] <--> Moving[Moving]
    Idle --> Attack[Attacking]
    Moving --> Attack
    Attack --> Idle
    Idle --> Stun[Stunned]
    Moving --> Stun
    Attack --> Stun
    Stun --> Idle
    Idle --> Dead[Dead]
    Moving --> Dead
    Attack --> Dead
    Stun --> Dead
```

Không có mũi tên từ `Dead` về `Idle` trong một lượt chơi. Khi người chơi restart, **reset lượt mới** là một thao tác kiến trúc riêng, không phải transition gameplay bình thường.

## 3. Thiết kế FSM nhân vật bằng C# thuần

Một cách dễ kiểm thử là cho **lõi FSM** chỉ quản lý luật trạng thái, không tự đọc input, tạo GameObject hoặc điều khiển Animator. `MonoBehaviour` đóng vai trò adapter nhận input và yêu cầu thay đổi.

### 3.1. File `CharacterStateMachine.cs`

```csharp
using System;

public enum CharacterMode
{
    Idle,
    Moving,
    Attacking,
    Stunned,
    Dead
}

public sealed class CharacterStateMachine
{
    public CharacterMode Current { get; private set; } = CharacterMode.Idle;

    // Thông báo chỉ phát khi thực sự đổi state.
    public event Action<CharacterMode, CharacterMode> Changed;

    public bool TryChange(CharacterMode next)
    {
        if (next == Current || !CanChange(Current, next))
            return false;

        CharacterMode previous = Current;
        Current = next;
        Changed?.Invoke(previous, next);
        return true;
    }

    private static bool CanChange(CharacterMode from, CharacterMode to)
    {
        if (from == CharacterMode.Dead)
            return false;

        // Mọi trạng thái còn sống đều có thể chuyển sang Dead.
        if (to == CharacterMode.Dead)
            return true;

        switch (from)
        {
            case CharacterMode.Idle:
                return to == CharacterMode.Moving
                    || to == CharacterMode.Attacking
                    || to == CharacterMode.Stunned;

            case CharacterMode.Moving:
                return to == CharacterMode.Idle
                    || to == CharacterMode.Attacking
                    || to == CharacterMode.Stunned;

            case CharacterMode.Attacking:
                return to == CharacterMode.Idle
                    || to == CharacterMode.Stunned;

            case CharacterMode.Stunned:
                return to == CharacterMode.Idle;

            default:
                return false;
        }
    }

    // Chỉ hệ thống quản lý vòng chơi được gọi khi chuẩn bị lượt mới.
    public void ResetForNewRound()
    {
        CharacterMode previous = Current;
        Current = CharacterMode.Idle;

        if (previous != Current)
            Changed?.Invoke(previous, Current);
    }
}
```

**Những thuộc tính quan trọng:**

1. `Current` chỉ cho bên ngoài **đọc**. Mọi transition gameplay phải gọi `TryChange`.
2. Một yêu cầu chuyển không hợp lệ trả `false`; mã gọi có thể log hoặc thông báo trên UI.
3. Event `Changed` chỉ phát khi **có transition thành công**; tránh âm thanh/VFX bị kích hoạt lặp vì `Update` gửi lại cùng state mỗi frame.
4. `Dead` là terminal state trong gameplay thường. `ResetForNewRound` có tên riêng, được điều phối bởi vòng chơi.
5. Không có `MonoBehaviour`, `Transform` hoặc `Time` trong lõi; có thể kiểm thử các cặp state bằng C# thuần hoặc Unity Test Framework.

Đây là **FSM tối giản**. Guard “đủ stamina”, “vũ khí đã nạp” hay “không bị vô hiệu hóa” có thể nằm trong lớp xử lý yêu cầu hoặc được đưa vào đối tượng điều kiện khi FSM cần tái sử dụng. Tránh để mọi hệ thống ngoài tự bypass `TryChange`.

### 3.2. Lựa chọn nào nên ở lõi, lựa chọn nào nên ở Unity?

| Trách nhiệm | Lõi FSM | `MonoBehaviour`/hệ thống gameplay |
| --- | --- | --- |
| Kiểm tra `Dead → Attacking` có được phép không | **Có** | Không tự cấp quyền vòng qua FSM. |
| Đọc bàn phím/gamepad/mobile touch | Không | **Có**, qua Input System/adapter. |
| Đếm thời gian attack/stun | Có thể, nếu được cấp `deltaTime` rõ ràng | Ví dụ bài này để ở adapter, dùng `Time.deltaTime`. |
| Di chuyển Transform/Rigidbody | Không | **Có**, theo hệ chuyển động của game. |
| Đổi animation và phát âm thanh | Lõi phát event thay đổi state | Adapter nghe event rồi tác động Animator/AudioSource. |
| Khởi tạo prefab và kết nối hệ thống | Không | Factory/bootstrap của scene. |
| Chuyển scene hoặc mở kết quả vòng chơi | Không | Game flow nhận event phù hợp. |

Không nên tạo mỗi lần vào `Idle` một GameObject mới hoặc dùng `FindObjectOfType` trong lõi FSM. Quy tắc thuần túy dễ kiểm tra hơn và không cần phụ thuộc thứ tự callback.

## 4. Đưa FSM nhân vật vào MonoBehaviour

Ví dụ sau điều khiển một nhân vật **không dùng physics** để tập trung vào kiến trúc. Nó đọc input bằng **Legacy Input Manager** (`Input.GetAxisRaw`, `Input.GetKeyDown`). Dự án dùng Input System mới có thể thay lớp đọc input bằng action/callback tương đương, giữ nguyên FSM.

### 4.1. File `CharacterActor.cs`

```csharp
using System;
using UnityEngine;

public sealed class CharacterActor : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 4f;
    [SerializeField, Min(0.01f)] private float attackSeconds = 0.35f;
    [SerializeField, Min(0.01f)] private float defaultStunSeconds = 0.6f;

    private readonly CharacterStateMachine machine =
        new CharacterStateMachine();

    private GameLoopController game;
    private float attackRemaining;
    private float stunRemaining;

    public CharacterMode Mode => machine.Current;

    // Chỉ công bố sự kiện, không cho code ngoài đổi state tùy tiện.
    public event Action<CharacterMode, CharacterMode> ModeChanged
    {
        add { machine.Changed += value; }
        remove { machine.Changed -= value; }
    }

    public bool Initialize(GameLoopController owner)
    {
        if (owner == null || game != null)
            return false;

        game = owner;
        return true;
    }

    private void Update()
    {
        // Update vẫn có thể được Unity gọi khi Time.timeScale = 0.
        if (game == null || game.Phase != GamePhase.Playing)
            return;

        if (machine.Current == CharacterMode.Dead)
            return;

        if (machine.Current == CharacterMode.Attacking)
        {
            attackRemaining -= Time.deltaTime;
            if (attackRemaining <= 0f)
                machine.TryChange(CharacterMode.Idle);
            return;
        }

        if (machine.Current == CharacterMode.Stunned)
        {
            stunRemaining -= Time.deltaTime;
            if (stunRemaining <= 0f)
                machine.TryChange(CharacterMode.Idle);
            return;
        }

        // Chỉ đọc input khi Idle/Moving.
        float axis = Input.GetAxisRaw("Horizontal");

        if (Input.GetKeyDown(KeyCode.J))
        {
            if (machine.TryChange(CharacterMode.Attacking))
                attackRemaining = attackSeconds;
            return;
        }

        if (Mathf.Abs(axis) < 0.01f)
        {
            machine.TryChange(CharacterMode.Idle);
            return;
        }

        machine.TryChange(CharacterMode.Moving);
        transform.position +=
            Vector3.right * (axis * moveSpeed * Time.deltaTime);
    }

    public void ApplyStun()
    {
        if (game == null || game.Phase != GamePhase.Playing)
            return;

        if (machine.Current == CharacterMode.Stunned)
        {
            stunRemaining = Mathf.Max(stunRemaining, defaultStunSeconds);
            return;
        }

        if (machine.TryChange(CharacterMode.Stunned))
            stunRemaining = defaultStunSeconds;
    }

    public void Kill()
    {
        if (game != null && game.Phase == GamePhase.Playing)
            machine.TryChange(CharacterMode.Dead);
    }

    public void ResetForNewRound()
    {
        if (game == null || game.Phase != GamePhase.Ready)
            throw new InvalidOperationException(
                "Chỉ reset CharacterActor khi game đã về Ready.");

        attackRemaining = 0f;
        stunRemaining = 0f;
        machine.ResetForNewRound();

        // Game thực cần reset cả health, vị trí, vận tốc, VFX, buff...
    }

    // Dùng menu context của component để thử trong Play Mode.
    [ContextMenu("Demo Stun")]
    private void DemoStun() => ApplyStun();

    [ContextMenu("Demo Kill")]
    private void DemoKill() => Kill();
}
```

Ví dụ giả định có một `GameLoopController` được giới thiệu ở phần 6 và được bootstrap truyền vào. Nó không dùng `Awake` hoặc singleton để tự tìm game flow.

**Các quy tắc rõ trong adapter:**

- Ở `Paused`, `Ready` hoặc `Results`: nhân vật không nhận input/di chuyển từ script này.
- Trong `Attacking` và `Stunned`: lệnh di chuyển không được xử lý.
- Bấm `J` để tấn công khi đang Idle/Moving; hết `attackSeconds` thì trở về Idle.
- Gọi `ApplyStun` có thể ngắt `Attacking`; thời gian còn lại của đòn đánh không tự động tiếp tục sau choáng.
- Gọi `Kill` làm FSM sang Dead và phát event một lần; ví dụ bootstrap sẽ xử lý chuyển game sang Results.
- `ResetForNewRound` không phải “chết rồi tự sống lại”; chỉ bước điều phối khi vòng chơi kết thúc mới được gọi.

**Phạm vi của chuyển động minh họa:** `transform.position` phù hợp với ví dụ GameObject không dùng physics. Nếu nhân vật gắn `Rigidbody`/`Rigidbody2D` và va chạm vật lý là yêu cầu quan trọng, di chuyển phải theo thiết kế physics (ví dụ vận tốc hoặc `MovePosition` trong `FixedUpdate` khi phù hợp). FSM vẫn giữ nguyên luật, nhưng adapter phải tách **thu input** ở `Update` khỏi **áp dụng chuyển động vật lý** và điều kiện ground/collision.

### 4.2. Kết nối Animator đúng vai trò

Một phương thức bắt sự kiện có thể phản chiếu state gameplay lên Animator:

```csharp
// Minh họa bên trong component đã có tham chiếu Animator:
private void OnModeChanged(CharacterMode previous, CharacterMode next)
{
    animator.SetInteger("Mode", (int)next);
}
```

Trước khi dùng, cần tạo parameter `Mode` kiểu `int` trong Animator Controller và có quy ước ánh xạ giá trị enum. Đăng ký/hủy handler vào `ModeChanged` theo vòng đời component. Nếu animation đánh **quyết định thời điểm gây sát thương**, animation event hoặc marker có thể phát tín hiệu gameplay; vẫn kiểm tra state đang `Attacking` để tránh event animation cũ gây sát thương sau khi nhân vật đã choáng/chết.

Không để Animator tự đặt một biến khác tên `isDead` độc lập với FSM mà không có cơ chế đồng bộ. Trường hợp cần nhiều layer animation (tay đánh trong khi chân chạy) nên xem phần trạng thái song song, thay vì ép một FSM đơn quá tải.

## 5. State machine giao diện: biểu diễn màn hình và luồng thao tác

UI trong Unity có Canvas, Panel, Button, Text/TMP, animation và âm thanh. Người dùng có thể bấm nút rất nhanh, nhận sự kiện mạng, đóng menu rồi mở lại. Nếu các script gọi `SetActive(true/false)` cho panel không thông qua quy ước chung, game có thể đồng thời hiển thị màn kết quả và pause, hoặc mất nút Resume.

### 5.1. Phân biệt game phase và UI state

**Game phase** xác định luật vòng chơi. **UI state** xác định những gì người chơi nhìn thấy và tương tác:

| Game phase | UI dự kiến | Tương tác chính |
| --- | --- | --- |
| Boot | Có thể có màn loading | Chưa được bấm Start nếu chưa ready. |
| Ready | Ready panel | Bắt đầu vòng mới. |
| Playing | HUD | Pause, điều khiển nhân vật. |
| Paused | HUD và Pause panel | Resume; có thể mở Settings. |
| Results | Results panel | Xem kết quả, restart. |

Không nhất thiết lưu cả `gameIsPaused`, `showPauseMenu`, `isGameplayLocked` trong ba biến `bool` riêng nếu cả ba đều là kết quả của một `GamePhase.Paused`. UI có thể **derive** màn hình chính từ game phase. Mỗi màn mở rộng độc lập (Inventory, Settings, Map) có thể có state machine **riêng**, vì nó không cùng nghĩa với vòng chơi.

```mermaid
flowchart TD
    Boot[Boot] --> Ready[Ready + Ready panel]
    Ready --> Playing[Playing + HUD]
    Playing --> Paused[Paused + Pause panel]
    Paused --> Playing
    Playing --> Results[Results + Results panel]
    Results --> Ready
```

Sơ đồ này đặt trọng tâm ở **vòng chơi**, UI phản chiếu trạng thái tương ứng. Những transition ở đây được thực hiện bởi `GameLoopController`, còn presenter chỉ hiển thị.

### 5.2. File `GameUiPresenter.cs`

Tạo một GameObject `UIRoot` luôn active, gắn presenter. Các panel được kéo vào Inspector và là con/sibling phù hợp. **Không gắn presenter vào chính một panel sẽ bị `SetActive(false)`**, vì điều đó có thể làm script mất khả năng xử lý sự kiện tiếp theo.

```csharp
using UnityEngine;

public sealed class GameUiPresenter : MonoBehaviour
{
    [SerializeField] private GameObject readyPanel;
    [SerializeField] private GameObject hudPanel;
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject resultsPanel;

    private GameLoopController game;

    public bool Initialize(GameLoopController owner)
    {
        if (owner == null || game != null
            || owner.Phase == GamePhase.Boot
            || readyPanel == null || hudPanel == null
            || pausePanel == null || resultsPanel == null)
        {
            Debug.LogError("GameUiPresenter thiếu dependency hoặc panel.", this);
            return false;
        }

        game = owner;
        game.PhaseChanged += HandlePhaseChanged;

        // Đọc state hiện tại ngay: event có thể đã phát trước lúc subscribe.
        Render(game.Phase);
        return true;
    }

    private void HandlePhaseChanged(GamePhase previous, GamePhase next)
    {
        Render(next);
    }

    private void Render(GamePhase phase)
    {
        readyPanel.SetActive(phase == GamePhase.Ready);
        hudPanel.SetActive(
            phase == GamePhase.Playing || phase == GamePhase.Paused);
        pausePanel.SetActive(phase == GamePhase.Paused);
        resultsPanel.SetActive(phase == GamePhase.Results);
    }

    public void OnStartClicked()
    {
        if (game != null) game.TryStart();
    }

    public void OnPauseClicked()
    {
        if (game != null) game.TryPause();
    }

    public void OnResumeClicked()
    {
        if (game != null) game.TryResume();
    }

    public void OnRestartClicked()
    {
        if (game != null) game.TryRestart();
    }

    private void OnDestroy()
    {
        if (game != null)
            game.PhaseChanged -= HandlePhaseChanged;
    }
}
```

Gán callback `OnStartClicked`, `OnPauseClicked`, `OnResumeClicked`, `OnRestartClicked` từ sự kiện `Button.onClick` của các nút tương ứng. Nút chỉ **gửi yêu cầu**; controller vẫn kiểm tra transition có hợp lệ hay không. Khi người dùng bấm Start hai lần, yêu cầu thứ hai không khiến game khởi động vòng hai bất ngờ vì `Ready → Playing` chỉ thành công một lần.

Một số dự án dùng UI Toolkit thay UGUI. Tư tưởng vẫn giống nhau: view phát ý định người dùng, controller quyết định state, view render state; chỉ lớp gắn kết với UI thay đổi.

### 5.3. Menu con có FSM riêng khi cần

Trong `Paused`, người chơi có thể mở `Settings` hoặc `Inventory`. Tránh tạo các state vòng chơi như `PausedWithInventoryOpen`, `PausedWithSettingsOpen` và `PausedWithSettingsAndTooltipOpen` nếu các tình huống đó thuộc tầng UI.

Một enum riêng có thể là:

```csharp
public enum PausePage
{
    Main,
    Settings,
    Inventory
}
```

UI controller chỉ cho phép chuyển `Main → Settings` khi pause overlay đang mở, và đóng Settings về Main. Khi game resume, reset page theo quy ước. Nếu menu có animation chuyển trang, có thể bổ sung `Opening`/`Closing` hoặc một guard ngăn spam. Đó là **FSM giao diện**, độc lập với FSM vòng chơi nhưng tuân theo ràng buộc do vòng chơi cấp.

## 6. FSM vòng chơi: người sở hữu luật Ready, Playing, Paused, Results

Vòng chơi có trách nhiệm xác định **khi nào input gameplay được phép**, **khi nào hệ thống tạm dừng** và **khi nào kết quả được công bố**. Nó không nên đọc trực tiếp bàn phím nhân vật hay thay đổi màu từng enemy. Những nhiệm vụ đó thuộc các adapter và hệ thống chuyên biệt.

### 6.1. Bảng transition vòng chơi

| Hiện tại | Yêu cầu | Sang | Ghi chú |
| --- | --- | --- | --- |
| Boot | Prepare thành công | Ready | Bootstrap đã có các dependency bắt buộc. |
| Ready | Start | Playing | Bắt đầu lượt chơi; gameplay nhận input. |
| Playing | Pause | Paused | Tạm dừng chuyển động theo cơ chế pause của dự án. |
| Paused | Resume | Playing | Tiếp tục lượt chơi, không tạo lượt mới. |
| Playing | Finish | Results | Khóa input và hiển thị kết quả. |
| Results | Restart | Ready | Reset trạng thái của lượt cũ qua bộ điều phối. |
| Paused | Finish (ví dụ này) | Không đổi | Yêu cầu phải xử lý qua một luồng riêng nếu game hỗ trợ kết thúc khi pause. |
| Results | Pause | Không đổi | Trạng thái kết quả không nhận pause gameplay. |

### 6.2. File `GameLoopController.cs`

```csharp
using System;
using UnityEngine;

public enum GamePhase
{
    Boot,
    Ready,
    Playing,
    Paused,
    Results
}

public sealed class GameLoopController : MonoBehaviour
{
    public GamePhase Phase { get; private set; } = GamePhase.Boot;

    public event Action<GamePhase, GamePhase> PhaseChanged;

    private float timeScaleBeforePause = 1f;
    private bool ownsPause;

    public bool TryPrepare() => TryTransition(GamePhase.Boot, GamePhase.Ready);
    public bool TryStart() => TryTransition(GamePhase.Ready, GamePhase.Playing);
    public bool TryPause() => TryTransition(GamePhase.Playing, GamePhase.Paused);
    public bool TryResume() => TryTransition(GamePhase.Paused, GamePhase.Playing);
    public bool TryFinish() => TryTransition(GamePhase.Playing, GamePhase.Results);
    public bool TryRestart() => TryTransition(GamePhase.Results, GamePhase.Ready);

    private bool TryTransition(GamePhase expected, GamePhase next)
    {
        if (Phase != expected)
            return false;

        GamePhase previous = Phase;

        if (previous == GamePhase.Paused)
            RestoreTimeScale();

        if (next == GamePhase.Paused)
        {
            timeScaleBeforePause = Time.timeScale;
            Time.timeScale = 0f;
            ownsPause = true;
        }

        Phase = next;
        PhaseChanged?.Invoke(previous, next);
        return true;
    }

    private void RestoreTimeScale()
    {
        if (!ownsPause) return;

        Time.timeScale = timeScaleBeforePause;
        ownsPause = false;
    }

    private void OnDestroy()
    {
        // Đảm bảo không bỏ lại global Time.timeScale = 0 nếu unload scene.
        RestoreTimeScale();
    }
}
```

**Ý nghĩa kiến trúc:**

- `Phase` chỉ có getter công khai; code khác phải gọi phương thức yêu cầu transition.
- Mỗi method chỉ chấp nhận đúng state nguồn; ví dụ `TryPause` không thể chạy khi đã `Paused`.
- `PhaseChanged` chỉ phát khi yêu cầu thành công. UI và bộ điều phối dùng event này để cập nhật.
- `Time.timeScale` được khôi phục về giá trị **trước lúc pause**, thay vì luôn gán cứng `1f`; ví dụ chỉ hỗ trợ **một nơi sở hữu pause**.
- Vì `Time.timeScale` là **biến toàn cục**, nếu game còn cơ chế slow motion, cutscene hoặc nhiều pause source thì nên xây dựng **PauseService** hoặc chính sách cấp quyền tập trung, tránh hai controller cùng ghi đè.

**Hiểu đúng `Time.timeScale = 0`:** nó làm thời gian scaled dừng và thường ngăn các bước physics `FixedUpdate` chạy như bình thường, nhưng `Update` và sự kiện UI vẫn có thể xảy ra. `Time.unscaledDeltaTime`, `WaitForSecondsRealtime` hoặc các Animator chạy unscaled time vẫn có thể tiến. Vì vậy **khóa gameplay bằng `GamePhase`**, không chỉ dựa vào `Time.timeScale`. Với multiplayer và một số tác vụ mạng, pause còn có thể chỉ là trạng thái giao diện cục bộ chứ không dừng simulation của server.

### 6.3. Kết quả vòng chơi được gửi từ đâu?

Một actor bị chết có thể phát sự kiện `ModeChanged(…, Dead)`. Game bootstrap hoặc hệ thống luật thắng/thua lắng nghe và gọi `game.TryFinish()`. Tương tự, khi tiêu diệt đủ enemy, một `VictoryCondition` có thể báo cho game flow. **GameLoopController không cần biết mọi loại enemy, HUD hay loot.**

Nếu một sự kiện đến khi game đang `Paused`, `TryFinish` sẽ bị từ chối theo luật của ví dụ. Dự án thật phải quyết định rõ: xếp sự kiện vào hàng chờ, resume rồi xử lý, hoặc cho phép `Paused → Results` với bước thoát pause đúng. Không nên âm thầm bypass method bằng cách gán `Phase = Results`.

## 7. Composition root: nối các FSM mà không phụ thuộc thứ tự Awake

Lõi nhân vật, vòng chơi và UI không tự tìm nhau qua `FindObjectOfType` hoặc singleton tạo ngầm. Một GameObject **Bootstrap** ở scene giữ các reference serialized, khởi tạo theo thứ tự rõ ràng:

```text
Unity tạo scene
      |
      v
ArenaBootstrap.Start
      |
      +-- GameLoop.TryPrepare(): Boot -> Ready
      |
      +-- CharacterActor.Initialize(GameLoop)
      |
      +-- GameUiPresenter.Initialize(GameLoop)
      |
      +-- Kết nối CharacterActor.ModeChanged
      |                    |
      |                    +-- Dead -> GameLoop.TryFinish
      |
      v
UI nút Start -> GameLoop.TryStart: Ready -> Playing
```

### 7.1. File `ArenaBootstrap.cs`

```csharp
using UnityEngine;

public sealed class ArenaBootstrap : MonoBehaviour
{
    [SerializeField] private GameLoopController game;
    [SerializeField] private CharacterActor character;
    [SerializeField] private GameUiPresenter ui;

    private bool initialized;

    private void Start()
    {
        if (game == null || character == null || ui == null)
        {
            Debug.LogError("ArenaBootstrap thiếu component reference.", this);
            return;
        }

        if (!game.TryPrepare()
            || !character.Initialize(game)
            || !ui.Initialize(game))
        {
            Debug.LogError("ArenaBootstrap khởi tạo thất bại.", this);
            return;
        }

        character.ModeChanged += OnCharacterModeChanged;
        game.PhaseChanged += OnGamePhaseChanged;
        initialized = true;
    }

    private void OnCharacterModeChanged(
        CharacterMode previous, CharacterMode next)
    {
        if (!initialized) return;

        if (next == CharacterMode.Dead)
            game.TryFinish();
    }

    private void OnGamePhaseChanged(GamePhase previous, GamePhase next)
    {
        if (!initialized) return;

        if (previous == GamePhase.Results && next == GamePhase.Ready)
            character.ResetForNewRound();
    }

    private void OnDestroy()
    {
        if (character != null)
            character.ModeChanged -= OnCharacterModeChanged;

        if (game != null)
            game.PhaseChanged -= OnGamePhaseChanged;
    }
}
```

Ở `Start`, mọi bước thực hiện **đồng bộ**. Các component còn lại chỉ bắt đầu tiêu thụ game state khi bootstrap đã thành công; mẫu `CharacterActor.Update` kiểm tra dependency và `Phase`, UI cũng chỉ nhận controller khi `Initialize` thành công. Không dựa vào thứ tự `Start` giữa nhiều script khác nhau để một script “may mắn” chạy trước.

**Giới hạn minh bạch:** Mã mẫu chưa phải hệ thống hồi phục sau lỗi khi bước khởi tạo giữa chừng thất bại. Trong sản phẩm, cần trạng thái `Initializing/Failed` và quy trình rollback thích hợp để UI không cho người chơi bắt đầu. Cũng chưa có logic reset vị trí, health, hiệu ứng, Rigidbody hoặc điều kiện thắng; cần mở rộng `ResetForNewRound` bằng các thành phần thuộc lượt chơi.

### 7.2. Hướng dẫn dựng scene thử

Tạo bốn GameObject độc lập:

```text
ArenaScene
├── GameLoop           (GameLoopController)
├── Player             (CharacterActor)
├── UI                 (GameUiPresenter)
│   ├── ReadyPanel     (nút Start)
│   ├── HudPanel       (nút Pause)
│   ├── PausePanel     (nút Resume)
│   └── ResultsPanel   (nút Restart)
└── Bootstrap          (ArenaBootstrap)
```

1. Tạo năm file C# ở trên đúng theo tên class (file `CharacterStateMachine.cs`, `CharacterActor.cs`, `GameLoopController.cs`, `GameUiPresenter.cs`, `ArenaBootstrap.cs`) và đợi Unity compile.
2. Tạo các GameObject theo sơ đồ; có thể dùng một Canvas cho UI và tạo các Panel con. Gắn `GameUiPresenter` lên GameObject `UI` luôn active.
3. Kéo `ReadyPanel`, `HudPanel`, `PausePanel`, `ResultsPanel` vào field tương ứng của presenter.
4. Gán các reference `game`, `character`, `ui` vào `ArenaBootstrap`; không yêu cầu Player hoặc UI phải là child của GameLoop.
5. Gắn các button `OnClick` tới method public của presenter. Đảm bảo Canvas có EventSystem để xử lý tương tác.
6. Mở **Project Settings > Player > Active Input Handling** và chọn cấu hình hỗ trợ **Legacy Input Manager** cho ví dụ dùng `Input.GetAxisRaw`. Nếu dự án dùng Input System mới, chuyển phần đọc input sang action; không đổi cơ chế FSM.
7. Nhấn Play: Ready panel xuất hiện; nhấn Start để vào Playing; dùng trục Horizontal/A-D để di chuyển, `J` để tấn công; nhấn Pause/Resume và dùng context menu `Demo Kill` trên CharacterActor để vào Results; nhấn Restart để về Ready.

Trong ví dụ, một số Panel có thể ban đầu đang active trong scene; `GameUiPresenter.Initialize` sẽ đồng bộ lại trạng thái hiển thị khi bootstrap khởi tạo. Nếu UI dùng animation thay `SetActive` trực tiếp, phải thể hiện thêm các trạng thái `Opening/Closing` và xử lý input trong lúc transition.

## 8. State machine liên quan nhiều hệ thống: quy tắc ưu tiên

### 8.1. Một sự kiện cần có một chủ sở hữu

Nếu Player chết:

```text
DamageSystem -> CharacterActor.Kill()
   -> Character FSM: Dead
      -> ModeChanged event
         -> ArenaBootstrap: GameLoop.TryFinish()
            -> GamePhase: Results
               -> PhaseChanged event
                  -> GameUiPresenter.Render(Results)
```

Trong luồng này:

- Hệ thống sát thương quyết định **máu và điều kiện chết**.
- Character FSM quyết định **nhân vật có thể hành động ở state nào**.
- Game flow quyết định **vòng chơi có kết thúc không**.
- UI quyết định **hiển thị gì** cho game phase hiện tại.

Không để UI tự đặt `CharacterActor.Mode = Dead` hoặc tự kết luận Results từ một hình ảnh có thanh máu bằng 0. Khi mọi lớp đều thay state của nhau, các phụ thuộc vòng và race condition sẽ trở nên khó kiểm soát.

### 8.2. Guard quan trọng hơn thứ tự callback

Ví dụ nhân vật đang `Attacking`, nhận stun và đồng thời máu về 0 trong một frame. Cần một quy tắc ưu tiên:

1. **Dead** có ưu tiên cao nhất: không để bộ đếm stun sau đó tự trả về Idle.
2. **Stunned** có thể ngắt Attacking nếu luật game cho phép.
3. Input di chuyển chỉ xử lý nếu state là Idle hoặc Moving và vòng chơi là Playing.

Với mã `CharacterActor.Update`, nếu state chuyển Dead, lần `Update` tiếp theo sẽ return ngay. Nếu có nhiều event đến trong cùng frame, thứ tự xử lý giữa các hệ thống có thể ảnh hưởng kết quả; dự án cần định nghĩa nguồn xử lý và thứ tự ưu tiên, ví dụ sát thương/điều kiện chết đi qua một điểm xử lý chung thay vì mọi script ghi state trực tiếp.

### 8.3. Đừng lẫn trạng thái của animation và trạng thái gameplay

Một Animation Controller có thể blend giữa Idle/Run, chia layer cho phần thân trên và thân dưới, hoặc phát transition mượt. Những animation state đó không phải lúc nào tương đương gameplay FSM:

- Gameplay `Attacking` có thể phát animation chuyển tiếp và chỉ cho gây damage ở một khoảng frame.
- Gameplay `Moving` có thể blend nhiều animation chạy theo hướng mà không cần tạo thêm 8 game state cho mỗi hướng.
- Gameplay `Dead` có thể giữ animation kết thúc, nhưng logic phải khóa input ngay khi state đổi, không đợi animation chạy xong.

Nếu animation event về muộn sau khi enemy đã despawn/reused, kiểm tra **lượt spawn/session** hoặc current state trước khi xử lý. Tránh để event cũ kích hoạt hành động thuộc lượt mới.

## 9. Trạng thái song song và cách tránh bùng nổ số state

Không phải mọi đặc tính gameplay đều loại trừ lẫn nhau. Ví dụ nhân vật có thể vừa `Moving` vừa `Poisoned`; game đang `Paused` trong lúc UI mở `Settings`. Nếu ghép mọi lựa chọn thành một enum lớn, số state có thể tăng nhanh:

```text
5 trạng thái hành động × 3 hiệu ứng trạng thái × 4 màn UI
= 60 tổ hợp tiềm năng
```

Thay vào đó có thể tách **các trục độc lập**:

| Lớp | State | Ai sở hữu? |
| --- | --- | --- |
| Hành động nhân vật | Idle, Moving, Attacking, Stunned, Dead | `CharacterStateMachine`. |
| Hiệu ứng trạng thái | Không bị độc, bị độc, đang hồi độc | StatusEffectSystem. |
| Vòng chơi | Ready, Playing, Paused, Results | `GameLoopController`. |
| Trang menu pause | Main, Settings, Inventory | PauseMenuController. |

Mỗi lớp có **luật riêng** và một số ràng buộc xuyên lớp, ví dụ gameplay chỉ đọc input khi `GamePhase.Playing`; menu Settings chỉ mở khi pause panel đang ở trạng thái phù hợp.

Không phải trạng thái nào cũng cần một FSM riêng. Hiệu ứng độc có thể là một danh sách hiệu ứng với thời lượng, hoặc một bit flag khi nhiều hiệu ứng cùng tồn tại. Nếu chúng thật sự độc lập, ép vào một enum loại trừ nhau là sai mô hình.

### Khi nào cần hierarchical state machine?

Nếu nhân vật có các nhóm lớn như `Grounded`, `Airborne`, `Disabled`, bên trong `Grounded` có Idle/Move/Crouch, bên trong `Airborne` có Jump/Fall, **hierarchical FSM** giúp chia luật chung theo nhóm. Đối với bài học khởi đầu, một FSM đơn và các lớp độc lập thường đủ. Chỉ chuyển sang mô hình phân cấp khi số transition và điều kiện đã vượt khả năng theo dõi của một bảng đơn.

## 10. Những vấn đề Unity thực tế cần xử lý

### 10.1. `Awake`, `OnEnable`, `Start` và khởi tạo tường minh

Unity không bảo đảm `Awake` của GameObject A luôn trước `Awake` của GameObject B. `OnEnable` có thể diễn ra trước lúc các dependency bên ngoài chuẩn bị xong. Đừng viết:

```csharp
// Phản ví dụ minh họa khi controller khác khởi tạo muộn:
private void Awake()
{
    GameObject.Find("GameLoop")
        .GetComponent<GameLoopController>()
        .TryStart();
}
```

Đoạn code phụ thuộc tên đối tượng, thứ tự scene và làm game chuyển Playing trước khi bootstrap cấp đủ reference. Thay bằng serialized reference và `Initialize` từ một composition root. Gọi method UI/character khi dependency sẵn sàng, không chỉ khi GameObject tồn tại.

Với prefab được `Instantiate` giữa lúc chơi, `Awake`/`OnEnable` trên prefab active có thể chạy **trước khi lời gọi `Instantiate` trả về**. Nếu phải cấp session cho enemy mới, tránh gameplay logic phụ thuộc session trong `OnEnable` trước injection; dùng factory, khởi tạo explicit và bước bắt đầu theo state Ready.

### 10.2. Object pooling và reset state

Một enemy được spawn lần hai từ pool không tự chạy lại `Awake`. Nếu state trước đó là Dead, timer, subscription, animation và VFX có thể tồn tại ngoài ý muốn. Thiết kế rõ hai API:

- `Initialize` **một lần** cho dependency dài hạn của instance.
- `ResetForSpawn` hoặc `OnSpawn` **mỗi lượt spawn** để reset FSM, health, position, timer, visual và event tạm thời.

Đặt một session ID hoặc token cho callback async/animation dài hạn; khi object despawn, các callback cũ phải bị hủy hoặc bị bỏ qua. Không dùng `OnDestroy` làm cơ chế reset duy nhất cho object pool vì pooled object thường chỉ bị disable.

### 10.3. Scene reload, additive scene và trạng thái Boot

Trong game nhiều scene, `GameLoopController` có thể sống theo từng scene hoặc được giữ lại qua `DontDestroyOnLoad`. Phải xác định rõ **một owner của vòng chơi** và **khi nào bắt đầu session mới**. Nếu cùng lúc tồn tại hai controller xử lý Pause, cả hai có thể ghi `Time.timeScale` gây xung đột.

Khi nạp scene bằng `SceneManager.LoadSceneAsync` hoặc Addressables, đừng đánh dấu Ready chỉ vì gọi hàm load. Chuỗi đúng có thể là:

```text
Boot -> LoadingScene -> WiringDependencies -> Ready
                                |
                                +-- lỗi -> Failed
```

Ở ví dụ code trước, `TryPrepare` chạy đồng bộ trong scene mẫu; dự án cần tải scene/asset bất đồng bộ nên bổ sung `Loading/Failed` và chỉ chuyển Ready sau khi load + initialization hoàn thành. Trong khi tải, event có thể đến sau lúc scene đã unload; cần kiểm tra lifetime/session trước khi chạm vào component.

### 10.4. Pause, thời gian và tác vụ ngoài gameplay

Khi `Time.timeScale = 0`:

- Script `Update` vẫn có thể chạy; `Time.deltaTime` của scaled time thường bằng 0.
- UI Button và input vẫn có thể đến, vì vậy menu Resume hoạt động.
- Coroutine đợi `WaitForSeconds` theo thời gian scaled thường không tiếp tục trong lúc pause; `WaitForSecondsRealtime` vẫn theo thời gian thực.
- Animation có thể dùng scaled hoặc unscaled update tùy thiết lập.
- Networking, âm thanh, async task hoặc code không phụ thuộc scaled time có thể tiếp tục.

Vì thế các consumer cần đọc `GamePhase` hoặc một PauseService nhất quán. Không coi `Time.timeScale = 0` là khóa toàn bộ C# hoặc giải pháp bảo đảm game an toàn trước mọi event.

### 10.5. Event và vòng đời đăng ký

Nên phân biệt:

- **Event phát khi chuyển:** `PhaseChanged`, `ModeChanged`; subscribe để nhận thay đổi, đọc trạng thái hiện tại khi vừa subscribe vì event trước đó có thể đã xảy ra.
- **Command/yêu cầu:** `TryPause`, `TryStart`, `Kill`; có thể bị từ chối theo guard.
- **Dữ liệu tham số:** máu, damage, timer; không nên tự tạo state mới cho từng giá trị số.

Subscribe một lần khi dependency sẵn sàng và unsubscribe khi không còn cần. Nếu một HUD disable rồi enable nhiều lần, subscription cần tương ứng vòng đời; nếu chỉ unsubscribe trong `OnDestroy` mà HUD tiếp tục nhận event trong trạng thái disabled, điều đó có thể là không phù hợp với mục đích của UI. Với example presenter luôn active, `OnDestroy` đủ cho vòng đời scene; với UI tái sử dụng, chuyển sang cơ chế subscribe/unsubscribe theo `OnEnable`/`OnDisable` **sau khi reference đã được cấp** và render lại state khi bật.

### 10.6. Animation, VFX và chi phí cập nhật

Không cần tạo một GameObject/state component mới mỗi lần `Update`. FSM nhỏ dùng enum, switch và event chuyển state có chi phí thấp, nhưng hàng nghìn entity vẫn có thể tốn CPU bởi:

- Hàng nghìn `MonoBehaviour.Update` và logic ra quyết định mỗi frame.
- `Animator`, physics, pathfinding, raycast và renderer chạy bên cạnh FSM.
- Event handler tạo allocation hoặc thao tác `Instantiate/Destroy` khi chuyển state quá thường xuyên.
- Log mỗi frame hoặc tìm object trong mỗi state update.

Đo thời gian CPU, GC allocation, frame time p95 và memory bằng **Unity Profiler** trên build/thiết bị mục tiêu. Tránh “tối ưu” state machine bằng cách bỏ hết guard/event nếu những thứ đó giữ đúng luật gameplay; hãy xác định phần chi phí thực tế trước.

## 11. Kiểm thử state machine bằng bất biến

Kiểm thử đáng tin cậy tập trung vào **state và kết quả transition**, không dựa vào thứ tự callback tình cờ trong Editor.

### 11.1. Một số phép kiểm tra lõi thuần C#

Với `CharacterStateMachine`:

```csharp
// Minh họa đoạn logic trong test method:
var machine = new CharacterStateMachine();

bool attackAccepted = machine.TryChange(CharacterMode.Attacking);
bool deadAccepted = machine.TryChange(CharacterMode.Dead);
bool moveAfterDeath = machine.TryChange(CharacterMode.Moving);

// Kỳ vọng:
// attackAccepted == true
// deadAccepted == true
// moveAfterDeath == false
// machine.Current == CharacterMode.Dead

machine.ResetForNewRound();
// machine.Current == CharacterMode.Idle
```

Có thể sử dụng Unity Test Framework/NUnit để biến những kỳ vọng thành `Assert` trong unit test. Khi kiểm thử event, đăng ký handler tăng counter và xác minh một transition hợp lệ chỉ phát **một** notification.

### 11.2. Ma trận kiểm thử có thể lặp lại

| Kịch bản | Thao tác | Điều kiện đạt |
| --- | --- | --- |
| Start lần đầu | Boot → Prepare → Ready → Start | UI mở đúng Ready/HUD; nhân vật chỉ nhận input khi Playing. |
| Nhấn Start hai lần | Gọi `TryStart` liên tiếp | Lần đầu thành công, lần hai trả `false`; không mở hai lượt. |
| Tấn công liên tục | Nhấn J nhiều lần trong Attacking | Không restart timer/animation bất ngờ nếu luật không cho cancel. |
| Bị stun khi đánh | Gọi `ApplyStun` ở Attacking | Sang Stunned, khóa input; hết timer về Idle. |
| Chết trong lúc di chuyển | Gọi `Kill` khi Moving | Sang Dead, vòng chơi sang Results, UI hiện kết quả. |
| Input sau khi chết | Nhấn di chuyển/J | Nhân vật không hành động, FSM không rời Dead. |
| Pause và resume | Playing → Paused → Playing | Nhân vật dừng, UI vẫn nhận Resume; time scale khôi phục đúng. |
| Restart | Results → Ready → Playing | Nhân vật được reset state/timer trước lượt mới; UI theo pha mới. |
| Reload scene khi Paused | Unload GameLoop owner | Không để lại `Time.timeScale = 0` khi vào scene mới. |
| Event bị lặp | Enable/disable HUD hoặc spawn nhiều lần | Không có subscriber trùng, không xử lý event của instance cũ. |
| Dữ liệu nạp muộn | Giả lập load thành công/thất bại | Không chuyển Ready trước khi dependency sẵn sàng; lỗi có thông báo. |
| Player build | Chạy cùng kịch bản trên thiết bị đích | State, UI, input, animation và thời gian hoạt động đúng; frame time đạt ngân sách. |

Với một mục tiêu 60 FPS, ngân sách toàn frame khoảng `16,7 ms`; đây **không phải** ngân sách dành riêng cho FSM. Nếu kết quả chậm, dùng Profiler phân biệt chi phí chính do logic AI, animation, physics, UI hoặc rendering. Đừng suy ra “FSM nặng” chỉ vì scene có nhiều GameObject.

## 12. Lỗi kiến trúc thường gặp

| Triệu chứng | Nguyên nhân gốc có thể | Cách sửa |
| --- | --- | --- |
| Nhân vật vừa đánh vừa chết, UI vẫn nhận di chuyển | Nhiều `bool` độc lập hoặc state bị gán từ nhiều script. | Tập trung luật trong FSM, Dead có ưu tiên và guard rõ. |
| Nhấn Pause hai lần thì game resume rồi lại pause ngoài ý muốn | Toggle dựa vào cờ UI không đồng bộ với game phase. | Dùng `TryPause`/`TryResume` chỉ từ đúng state nguồn. |
| Menu kết quả và pause cùng hiện | Mỗi hệ thống tự bật panel, không có một state render chính. | Presenter render từ `GamePhase`; menu phụ có state riêng. |
| HUD không hiển thị đúng khi mới subscribe | Event Ready đã phát trước khi presenter đăng ký. | Sau subscribe, đọc và render **state hiện tại**. |
| Dùng `Start` nhưng game vẫn lỗi thứ tự | Các script khác cũng khởi tạo trong Start hoặc prefab được tạo muộn. | Dùng bootstrap/`Initialize` và xác nhận ready. |
| Enemy từ pool vừa spawn đã chết | Reset chỉ thực hiện trong `Awake`; Dead của lượt trước còn tồn tại. | `ResetForSpawn` cho mỗi lượt sử dụng. |
| Pause xong chuyển scene mới vẫn đứng yên | Time scale bị giữ ở 0 hoặc nhiều nơi cùng sửa. | Một owner pause; phục hồi trong transition và cleanup. |
| Animation event làm sát thương sau khi enemy biến mất | Callback từ lượt spawn/animation cũ vẫn chạy. | Kiểm tra current state/session, hủy callback khi despawn. |
| Enum có hàng trăm state kết hợp UI + gameplay + status | Ghép các trục độc lập vào một máy trạng thái duy nhất. | Tách state machine theo trách nhiệm, thêm guard liên kết. |
| FSM quá nhiều `new`/`Find` trong transition | Lõi FSM gắn trực tiếp vào scene, animation và asset. | Cho FSM quyết định luật, adapter thực hiện side effect. |

## 13. Bài thực hành: thiết kế FSM cho game arena một lượt

**Tình huống giả định:** Một game hành động Unity dùng C# và `MonoBehaviour`, chạy trên Android và PC. Scene `Arena` có Player, ba enemy, Canvas HUD, menu Pause và màn Results. Player có 100 HP, được phép chạy, đánh, bị stun rồi chết. Đòn đánh kéo dài **0,4 giây**, stun kéo dài **0,8 giây**. Vòng chơi bắt đầu ở Ready; thắng khi cả ba enemy bị hạ, thua nếu Player chết. Khi Paused, input di chuyển/đánh bị chặn, menu Resume vẫn hoạt động.

**Yêu cầu:**

1. Vẽ hai state machine: một cho Player (Idle, Moving, Attacking, Stunned, Dead), một cho vòng chơi (Boot, Ready, Playing, Paused, Results).
2. Xác định ít nhất **năm transition** và điều kiện guard, bao gồm tấn công khi đang stun, chết khi đang tấn công và Pause khi đang Results.
3. Thiết kế một UI presenter hiển thị Ready/HUD/Pause/Results theo `GamePhase`, không dùng bốn biến `bool` làm nguồn sự thật độc lập.
4. Chỉ rõ ai xử lý `PlayerDead`, ai xử lý `AllEnemiesDefeated`, ai ra lệnh `TryFinish`.
5. Đề xuất cách reset player, enemy, timer và event khi từ Results về Ready, tránh dùng lại state cũ của object pool.
6. Liệt kê tối thiểu **sáu trường hợp kiểm thử**, có trường hợp pause→scene reload, stun→death và restart nhiều lần.

### Gợi ý tự đối chiếu (đọc sau khi tự giải)

**(1)–(2):** Player có `Idle ↔ Moving`; từ Idle/Moving có thể vào Attacking; sau 0,4 giây chuyển Idle; Attacking có thể bị stun rồi sau 0,8 giây về Idle; từ mọi state sống có thể vào Dead. Không cho `Stunned → Attacking` và `Dead → Moving`. Vòng chơi có `Boot → Ready → Playing ↔ Paused`, `Playing → Results → Ready`. Pause trong Results bị từ chối. Nếu stun và death trong cùng frame, death phải thắng theo luật game.

**(3):** Presenter subscribe event chuyển pha, render state hiện tại khi mới được khởi tạo; các nút chỉ gửi yêu cầu. UI phụ như Settings có thể có enum riêng.

**(4):** Player/HealthSystem quyết định nhân vật đã chết; enemy manager tính khi nào đủ ba enemy bị hạ; **bộ luật vòng chơi** nhận tín hiệu và gọi `TryFinish` với lý do thắng/thua. Màn Results chỉ hiển thị dữ liệu đã được quyết định, không tự xác định kết quả.

**(5):** Một bootstrap/factory chịu trách nhiệm reset trong thứ tự rõ ràng: xóa state cũ, reset health/timer/vị trí/velocity, reinitialize enemy từ pool và đăng ký lại event. `Awake` không thay thế `ResetForSpawn`; trong demo `ResetForNewRound` chỉ xử lý state/timer nên cần mở rộng cho gameplay thật.

**(6):** Test nhấn Start đôi, spam Attack, bị stun đang đánh, chết khi stun, Pause/Resume nhiều lần, thắng khi enemy cuối chết, Restart hai lần, reload scene khi pause, object pool spawn/despawn và player build trên ít nhất một thiết bị mục tiêu. Điều kiện đạt là state hợp lệ, đúng kết quả và không event trùng.

## 14. Checklist khi đưa state machine vào dự án Unity

- [ ] Mỗi FSM có **một trách nhiệm rõ**, tên state dễ hiểu và bảng transition được ghi lại.
- [ ] Mỗi state có invariant/guard, đặc biệt cho Dead, Paused, Loading và Results.
- [ ] State không bị nhiều script gán trực tiếp; code ngoài dùng method yêu cầu transition.
- [ ] Event chuyển state chỉ phát khi thực sự chuyển, và consumer biết đọc state hiện tại khi subscribe.
- [ ] Lõi FSM không phụ thuộc việc GameObject nào `Awake` trước hoặc singleton nào được tạo ngầm.
- [ ] `MonoBehaviour` nhận input/physics/animation/UI thông qua adapter và giới hạn khi game không Playing.
- [ ] UI render trạng thái từ game phase; menu phụ có FSM riêng nếu thực sự cần.
- [ ] Có owner rõ ràng cho `Time.timeScale`, không xem pause là dừng tất cả callback.
- [ ] Dead/Results chỉ được reset qua quy trình chuẩn bị lượt mới, không bị state change ngẫu nhiên.
- [ ] Object pool và scene reload có phương thức reset/cleanup và không giữ event từ session cũ.
- [ ] Async load/scene additive có trạng thái loading, ready, failed/canceled hợp lệ.
- [ ] Đã thử transition hợp lệ và bị từ chối, spam input, timer, animation event, pause/restart và player build.
- [ ] Khi có vấn đề hiệu năng, đã đo Profiler/GC/frame time trên thiết bị đích trước khi tối ưu.

**Ghi nhớ:** State machine biến những trạng thái mơ hồ thành **hợp đồng hành vi có thể kiểm tra**. Nhân vật quản lý hành động, vòng chơi quản lý quyền chơi/tạm dừng/kết quả, UI phản chiếu trạng thái và phát yêu cầu. Khi ba lớp này được nối bằng reference và event rõ ràng, game dễ mở rộng sang nhiều prefab, scene, animation và nền tảng phát hành mà ít phát sinh tổ hợp hành vi sai.

## Tài liệu tham khảo

- [Unity Manual — Order of execution for event functions](https://docs.unity3d.com/Manual/ExecutionOrder.html): vòng đời `MonoBehaviour`, nhóm callback và giới hạn về thứ tự thực thi.
- [Unity Scripting API — MonoBehaviour.Update](https://docs.unity3d.com/ScriptReference/MonoBehaviour.Update.html): vòng cập nhật mỗi frame.
- [Unity Scripting API — Time.timeScale](https://docs.unity3d.com/ScriptReference/Time-timeScale.html): tác động của tốc độ thời gian lên gameplay.
- [Unity Scripting API — WaitForSecondsRealtime](https://docs.unity3d.com/ScriptReference/WaitForSecondsRealtime.html): thời gian không phụ thuộc time scale.
- [Unity Manual — Animation State Machines](https://docs.unity3d.com/Manual/StateMachineBasics.html): cách Animator Controller thể hiện các animation state.
- [Unity Manual — Unity UI](https://docs.unity3d.com/Manual/UISystem.html): thành phần giao diện, Canvas và sự kiện UI.
- [Unity Manual — Unity Test Framework](https://docs.unity3d.com/Manual/testing-editortestsrunner.html): chạy kiểm thử logic trong Edit/Play Mode theo bản Unity phù hợp.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): theo dõi CPU, memory, rendering và frame time.

> Trường hợp dùng Input System mới, Animator nâng cao, multiplayer hoặc các bản Unity khác có thể cần thay lớp adapter và quy ước pause. Khi triển khai thật, kiểm tra tài liệu đúng phiên bản Unity/package, xác minh dữ liệu scene/prefab và thử nghiệm trên thiết bị đích.
