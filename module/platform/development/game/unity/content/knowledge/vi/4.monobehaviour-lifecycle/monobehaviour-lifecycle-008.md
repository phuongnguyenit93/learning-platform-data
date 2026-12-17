# Quản lý đăng ký sự kiện theo vòng đời đối tượng

## 1. Mục tiêu và bối cảnh

Khi phát triển game với Unity, một **GameObject** có thể phát tín hiệu để các đối tượng khác phản ứng mà không phải biết trước mọi đối tượng nhận. Chẳng hạn, nhân vật nhặt vật phẩm thì bộ đếm điểm cập nhật; người chơi mất máu thì thanh máu đổi; một Scene được tải thì bộ điều phối nhạc chuyển bài. Những tín hiệu đó thường được truyền bằng **event C#**, **UnityEvent** hoặc callback của các hệ thống như Input System và `SceneManager`.

Vấn đề không chỉ là viết `+=` để đăng ký sự kiện, mà là **đăng ký vào thời điểm nào và hủy đăng ký khi nào**. Một script `MonoBehaviour` có thể được bật, tắt, hủy hoặc tồn tại qua nhiều lần chuyển Scene. Nếu giữ đăng ký sai thời gian, người chơi có thể gặp điểm tăng hai lần, UI vẫn cập nhật khi đã ẩn, callback chạy vào đối tượng đã bị hủy, hoặc tham chiếu còn bị giữ sau khi màn chơi kết thúc.

Sau bài này, bạn có thể:

1. Giải thích quan hệ giữa `Awake`, `OnEnable`, `Start`, `OnDisable`, `OnDestroy` và thời gian lắng nghe sự kiện.
2. Chọn cặp đăng ký/hủy đăng ký phù hợp với thời gian tồn tại mong muốn của subscriber.
3. Viết publisher và subscriber trong một prototype game Unity có thể chạy thử.
4. Tránh đăng ký trùng, lambda không thể hủy, mất đồng bộ trạng thái và tham chiếu còn sót khi đổi Scene.
5. Kiểm thử bằng cách bật/tắt đối tượng, thay nguồn sự kiện và chạy lại Play Mode.

Trong bài, **publisher** là nguồn phát sự kiện, **subscriber** là đối tượng lắng nghe. Ví dụ dùng GameObject, script C# kế thừa `MonoBehaviour`, TextMeshPro để trình bày điểm, và một Scene thử nghiệm; cùng nguyên tắc có thể áp dụng cho vật lý, hoạt ảnh, âm thanh, UI và vòng đời tài nguyên trên thiết bị đích.

## 2. Cơ chế đăng ký: nguồn giữ danh sách các hàm nhận

Xét một sự kiện C# kiểu `Action<int>`:

```csharp
public event System.Action<int> ScoreChanged;
```

Một script khác có thể gắn hàm nhận bằng `+=` và tháo đúng hàm đó bằng `-=`:

```csharp
scoreBank.ScoreChanged += HandleScoreChanged; // đăng ký
scoreBank.ScoreChanged -= HandleScoreChanged; // hủy đăng ký

private void HandleScoreChanged(int newScore)
{
    Debug.Log($"Điểm mới: {newScore}");
}
```

Khi publisher gọi `ScoreChanged?.Invoke(score)`, các subscriber còn đăng ký được gọi **đồng bộ, ngay trong lời gọi đó**, theo ngữ nghĩa thông thường của delegate C#. Sự kiện không tự kiểm tra GameObject của subscriber có đang active hoặc Component có `enabled` hay không. Nói cách khác, **tắt một MonoBehaviour không đồng nghĩa C# tự gỡ callback của nó**.

Một publisher có vòng đời dài (ví dụ đối tượng `DontDestroyOnLoad` hoặc `static event`) có thể tiếp tục giữ tham chiếu đến các delegate của subscriber ngắn đời. Nếu callback trỏ đến phương thức instance, delegate cũng có thể giữ tham chiếu quản lý đến instance đó. Vì vậy, quản lý đăng ký là một phần của quản lý vòng đời và tài nguyên, không chỉ là xử lý giao diện.

```mermaid
flowchart LR
    A[ScoreBank: publisher] -->|ScoreChanged += Handler| B[ScoreLabel: subscriber]
    A -->|Invoke với điểm mới| B
    B -->|OnDisable: -= Handler| A
```

**Phân biệt với callback của Unity:** `OnTriggerEnter2D`, `Update`, `OnEnable` là những phương thức Unity gọi theo quy tắc của engine; chúng không phải các sự kiện C# mà ta tự viết `+=`. Ngược lại, `Button.onClick`, `SceneManager.sceneLoaded` và `InputAction.performed` là ví dụ những nguồn sự kiện mà ta có thể chủ động thêm hoặc bỏ listener.

## 3. Chọn thời điểm bằng vòng đời của MonoBehaviour

| Callback | Thời điểm liên quan | Vai trò với sự kiện |
| --- | --- | --- |
| `Awake()` | Khi instance script được Unity khởi tạo và tải vào vòng đời hoạt động của nó | Lấy tham chiếu, khởi tạo dữ liệu; có thể đăng ký nếu cần lắng nghe suốt đời instance. |
| `OnEnable()` | Khi Component được bật và GameObject đang active trong hierarchy | **Đăng ký** các sự kiện chỉ cần nghe khi đối tượng hoạt động. Có thể xảy ra nhiều lần. |
| `Start()` | Trước lần cập nhật đầu tiên của Component được bật | Khởi tạo cần các đối tượng khác; thường không nên dùng làm nơi đăng ký duy nhất nếu cần nghe ngay từ lúc bật. |
| `OnDisable()` | Khi Component bị tắt, GameObject trở nên inactive, hoặc vòng đời đang kết thúc | **Hủy đăng ký** các sự kiện đã gắn ở `OnEnable`. Có thể xảy ra nhiều lần. |
| `OnDestroy()` | Khi Unity hủy đối tượng (theo các điều kiện vòng đời của engine) | Dọn đăng ký còn tồn tại **đến lúc đối tượng bị hủy**, đặc biệt với đăng ký từ `Awake`. |

Với một MonoBehaviour đang active, trình tự thông thường là:

```text
Tạo/khởi tạo:       Awake -> OnEnable -> Start -> Update...
Tạm tắt:                                    -> OnDisable
Bật lại:                                       OnEnable -> Update...
Hủy đối tượng:                             -> OnDisable -> OnDestroy
```

Đây là sơ đồ định hướng, không phải lời hứa thứ tự khởi tạo **giữa các GameObject khác nhau**. Không nên giả định `Awake` của script A luôn chạy trước `OnEnable` của script B nếu Unity không có ràng buộc thứ tự phù hợp. `Start` thường chỉ chạy **một lần**, còn `OnEnable` có thể chạy nhiều lần sau mỗi lần bật lại. Tài liệu Unity có những điều kiện cụ thể cho `OnDestroy` (chẳng hạn đối tượng phải từng active), nên đừng dựa vào nó để dọn một subscription vốn cần dừng ngay khi UI bị ẩn.

### Quy tắc chọn cặp callback

| Mục đích lắng nghe | Cặp phù hợp | Ví dụ |
| --- | --- | --- |
| Chỉ xử lý trong khi GameObject/Component đang active | `OnEnable` **đăng ký** / `OnDisable` **hủy** | HUD điểm, nút điều khiển, hiệu ứng trạng thái, audio cue theo màn. |
| Cần nhận sự kiện trong cả thời gian Component tạm disabled, nhưng chỉ trong suốt đời instance | `Awake` **đăng ký** / `OnDestroy` **hủy** | Đối tượng điều phối muốn ghi nhận thay đổi kể cả khi Component không cập nhật. |
| Tạo và hủy listener theo một phiên làm việc rõ ràng khác | Phương thức `Attach`/`Detach` hoặc `StartListening`/`StopListening`, được gọi đối xứng | Hệ thống bắt đầu/kết thúc một round, đăng nhập/đăng xuất, đổi nguồn dữ liệu. |

**Quyết định phải dựa trên ý nghĩa hành vi:** nếu bảng điểm đã ẩn thì không cần nhận cập nhật để vẽ UI, dùng `OnEnable`/`OnDisable`. Nếu một bộ lưu trạng thái phải tiếp tục lắng nghe dù bị tắt `Update`, cần một thời gian đăng ký khác được quản lý rõ ràng. Trộn `OnEnable` với `OnDestroy` thường làm listener còn hoạt động suốt thời gian đối tượng disabled; nếu đó không phải ý định, sẽ sinh lỗi khó tìm.

## 4. Ví dụ thực hành: cập nhật điểm cho HUD

Ta dựng một Scene nhỏ: `ScoreBank` phát sự kiện khi điểm thay đổi; `ScoreLabel` nhận sự kiện để cập nhật chữ trên Canvas. Không có vật lý hay GameObject nhặt vật phẩm ở bước này: việc cộng điểm được kích hoạt bằng một lệnh thử trong Inspector để tập trung vào **vòng đời đăng ký**. Cơ chế này sau đó có thể nối với `OnTriggerEnter2D` của vật phẩm hoặc các hành vi gameplay khác.

### 4.1. Publisher: `ScoreBank.cs`

Tạo file `ScoreBank.cs`, gắn script lên GameObject `GameSession`:

```csharp
using System;
using UnityEngine;

public sealed class ScoreBank : MonoBehaviour
{
    public event Action<int> ScoreChanged;

    public int Score { get; private set; }

    public void AddScore(int amount)
    {
        if (amount <= 0) return;

        Score += amount;
        ScoreChanged?.Invoke(Score);
    }

    // Chỉ phục vụ thử nghiệm trong Inspector khi đang Play.
    [ContextMenu("Demo/Add 10 points")]
    private void AddTenForDemo()
    {
        AddScore(10);
    }
}
```

`ScoreBank` sở hữu dữ liệu điểm và chỉ phát event **sau khi** điểm đã thay đổi. Bên ngoài không được gán trực tiếp vào `ScoreChanged` hoặc tự `Invoke` sự kiện; cú pháp `event` giới hạn quyền đó tại publisher. Đối tượng nghe không cần biết điểm được cộng từ trigger, nhiệm vụ, nút thử nghiệm hay AI.

### 4.2. Subscriber: `ScoreLabel.cs`

Tạo file `ScoreLabel.cs`, gắn lên GameObject UI đang chứa TextMeshPro. Kéo `GameSession` vào trường `Source`, kéo TextMeshPro text vào trường `Score Text`. Mẫu này chủ động lưu **nguồn đã đăng ký thật sự** để hủy đúng nguồn khi đổi tham chiếu lúc đang chạy.

```csharp
using TMPro;
using UnityEngine;

public sealed class ScoreLabel : MonoBehaviour
{
    [SerializeField] private ScoreBank source;
    [SerializeField] private TMP_Text scoreText;

    private ScoreBank subscribedSource;

    private void OnEnable()
    {
        Bind(source);
    }

    private void OnDisable()
    {
        Unbind();
    }

    // Dùng phương thức này khi đổi ScoreBank trong lúc Play.
    public void SetSource(ScoreBank nextSource)
    {
        source = nextSource;

        if (isActiveAndEnabled)
        {
            Bind(source);
        }
    }

    private void Bind(ScoreBank nextSource)
    {
        // Bảo đảm mỗi lần Bind đều tháo subscription trước đó.
        Unbind();

        if (nextSource == null)
        {
            ShowUnavailable();
            return;
        }

        subscribedSource = nextSource;
        subscribedSource.ScoreChanged += OnScoreChanged;

        // Event chỉ báo thay đổi; UI cần biết cả trạng thái hiện tại.
        OnScoreChanged(subscribedSource.Score);
    }

    private void Unbind()
    {
        // ReferenceEquals kiểm tra managed reference, kể cả khi
        // UnityEngine.Object đã bị Destroy và so sánh == null.
        if (ReferenceEquals(subscribedSource, null)) return;

        subscribedSource.ScoreChanged -= OnScoreChanged;
        subscribedSource = null;
    }

    private void OnScoreChanged(int newScore)
    {
        if (scoreText != null)
        {
            scoreText.text = $"Điểm: {newScore}";
        }
    }

    private void ShowUnavailable()
    {
        if (scoreText != null)
        {
            scoreText.text = "Điểm: --";
        }
    }
}
```

**Những điểm cần đọc kỹ:**

- `OnEnable()` gọi `Bind`, `OnDisable()` gọi `Unbind`: số lần đăng ký và hủy đăng ký được ghép theo từng vòng active.
- `Bind()` luôn gọi `Unbind()` trước: bảo vệ trường hợp một nguồn được chọn lại hoặc `SetSource` được gọi nhiều lần khi Component đang bật.
- `subscribedSource` lưu đúng publisher mà callback đang nằm trong danh sách. Khi `source` đổi, `Unbind` vẫn thao tác với publisher cũ, tránh tháo nhầm nguồn mới.
- `OnScoreChanged(subscribedSource.Score)` **đồng bộ UI ngay khi bắt đầu nghe**, kể cả khi điểm đã tăng trong lúc UI tắt. Event thường thông báo *có thay đổi*, không tự phát lại mọi thay đổi đã bỏ lỡ.
- `ReferenceEquals` trong `Unbind` dùng để kiểm tra tham chiếu C# thật; `UnityEngine.Object` có ngữ nghĩa `== null` riêng sau `Destroy`. Việc `-=` ở đây chỉ thao tác trên event C# của managed instance. Trong phần lớn ví dụ đơn giản, `if (subscribedSource != null)` cũng hoạt động khi cả hai đối tượng còn sống, nhưng không xử lý tình huống đối tượng Unity đã bị hủy một cách đầy đủ như trên.

Với bản demo này, `Score` mặc định bắt đầu từ `0`, nên việc subscriber đọc trạng thái sớm ở `OnEnable` không phụ thuộc thời điểm `Awake` của một GameObject khác. Nếu publisher cần khởi tạo dữ liệu phức tạp trong `Awake`, hãy thiết kế hợp đồng khởi tạo rõ ràng, tránh dựa vào thứ tự ngầm giữa các object; có thể cung cấp phương thức khởi tạo bảo đảm trạng thái sẵn sàng hoặc đẩy cập nhật khi khởi tạo hoàn tất.

### 4.3. Cách chạy và quan sát

1. Tạo một Scene và GameObject `GameSession`, gắn `ScoreBank`.
2. Tạo Canvas với **Text - TextMeshPro** (UI). Chấp nhận nhập TMP Essential Resources nếu dự án yêu cầu.
3. Gắn `ScoreLabel` lên đối tượng UI, đặt hai field `Source` và `Score Text` bằng cách kéo thả trong Inspector.
4. Nhấn **Play**: text phải hiển thị `Điểm: 0`.
5. Mở menu của component `ScoreBank` trong Inspector, chạy **Demo/Add 10 points**: text thành `Điểm: 10`. Chạy thêm một lần: `Điểm: 20`.
6. Tắt GameObject chứa `ScoreLabel`, cộng thêm 10 điểm, rồi bật lại. Text phải hiển thị `Điểm: 30`, dù không lắng nghe trong lúc tắt.
7. Thử tắt/bật `ScoreLabel` nhiều lần và cộng thêm điểm. Mỗi lần thay đổi phải chỉ tạo **một** lần xử lý `OnScoreChanged` từ event, không tích lũy các subscription trùng.

Nếu muốn kiểm tra bằng Console, tạm thêm `Debug.Log` vào `OnScoreChanged` rồi quan sát số log sau mỗi lần cộng; xóa dòng log khi hoàn thành. Mỗi lần bật lại có thể có **một log đồng bộ trạng thái** do gọi trực tiếp `OnScoreChanged` trong `Bind`; log đó khác với một lần nhận event do `AddScore`.

## 5. Các lỗi phổ biến và nguyên nhân thực sự

### 5.1. Đăng ký bằng `OnEnable` nhưng chỉ hủy trong `OnDestroy`

```csharp
// SAI nếu mục tiêu là chỉ nghe khi Component đang bật.
private void OnEnable()  => source.ScoreChanged += Handle;
private void OnDestroy() => source.ScoreChanged -= Handle;

private void Handle(int value) { /* ... */ }
```

Giả sử cùng một Component được bật ba lần và tắt hai lần. `OnEnable` thêm cùng một callback **ba lần**, nhưng `OnDestroy` mới loại bỏ một lượt đăng ký. Một event có thể gọi `Handle` nhiều lần; thậm chí khi Component đã disabled, callback vẫn nhận event. Cách sửa là hủy ở `OnDisable` hoặc dùng cơ chế đăng ký idempotent có lưu nguồn như phần 4.

### 5.2. Hủy lambda bằng một lambda khác

```csharp
// SAI: hai lambda tạo ra các delegate khác nhau trong trường hợp này.
private void OnEnable()
{
    source.ScoreChanged += score => Debug.Log(score);
}

private void OnDisable()
{
    source.ScoreChanged -= score => Debug.Log(score);
}
```

Hai biểu thức lambda trông giống nhau không bảo đảm cùng một delegate đã đăng ký. Việc `-=` có thể không gỡ listener và lỗi tích lũy xuất hiện sau nhiều lần bật/tắt. Cách đơn giản là dùng **method group** với một phương thức đặt tên:

```csharp
private void OnEnable()  => source.ScoreChanged += HandleScore;
private void OnDisable() => source.ScoreChanged -= HandleScore;

private void HandleScore(int score) => Debug.Log(score);
```

Nếu cần lambda bắt biến ngoài, tạo và lưu delegate vào một field **một lần**, rồi dùng chính field đó cho cả `+=` và `-=`. Không tạo một lambda mới khi hủy.

### 5.3. Đăng ký trong `Start` nhưng hủy ở `OnDisable`

`Start` chỉ chạy một lần trong vòng đời thông thường của một instance; `OnDisable` có thể chạy nhiều lần. Sau khi bật lại, `Start` không nhất thiết chạy nữa nên subscriber **không được gắn lại**. Sửa bằng cặp `OnEnable`/`OnDisable` nếu listener chỉ cần hoạt động lúc enabled; dùng cặp `Awake`/`OnDestroy` nếu có chủ đích nghe xuyên các lần bật/tắt.

### 5.4. Đăng ký lại mà không lấy trạng thái hiện hành

Nếu HUD bị tắt khi điểm tăng từ 10 lên 20, khi bật lại chỉ `+=` sẽ không tự nhận event cũ. Nó có thể còn hiển thị 10 đến khi điểm tăng tiếp. Cần **subscribe rồi đọc trạng thái hiện hành** từ publisher, như `OnScoreChanged(source.Score)`. Với publisher có khởi tạo bất đồng bộ, cần cơ chế báo *đã sẵn sàng* hoặc gửi snapshot hợp lệ.

### 5.5. Đổi publisher nhưng tháo nhầm tham chiếu

```csharp
// Dễ lỗi nếu source đổi từ A sang B trước khi OnDisable.
private void OnEnable()  => source.ScoreChanged += Handle;
private void OnDisable() => source.ScoreChanged -= Handle;
```

Nếu code khác gán `source = B` khi đang enabled, event ở A vẫn giữ callback, còn `OnDisable` lại thử tháo ở B. Cần lưu `subscribedSource` như phần 4 và cung cấp một phương thức **đổi nguồn có unbind/rebind**. Đổi trực tiếp trường serialized trong Inspector khi đang chạy không tự gọi `SetSource`; hãy thử cơ chế runtime theo phương thức công khai hoặc chủ động xử lý thay đổi đó.

### 5.6. Dựa vào `enabled = false` để ngăn event bên ngoài

Tắt `enabled` ngăn một số callback vòng đời/cập nhật do Unity gửi, nhưng không làm delegate C# tự biến mất. Nếu subscriber vẫn đăng ký vào publisher sống lâu, callback bình thường vẫn được gọi. Đây là lý do `OnDisable` phải chủ động `-=`. Tránh dùng `if (!isActiveAndEnabled) return` làm cách dọn duy nhất: nó chỉ bỏ qua công việc trong callback, còn nguồn vẫn giữ đăng ký.

## 6. Event dài đời: Scene, static event và tài nguyên

Khi phát triển game nhiều Scene hoặc có đối tượng `DontDestroyOnLoad`, **publisher thường sống lâu hơn subscriber**. Ví dụ GameManager ở lại sau chuyển Scene, nhưng HUD cũ bị hủy. Nếu HUD không hủy đăng ký, event của GameManager còn giữ managed delegate trỏ tới UI cũ; lần phát sau có thể gây `MissingReferenceException` khi callback truy cập `UnityEngine.Object` đã bị hủy. Đây là vấn đề chức năng và cũng có thể làm giữ bộ nhớ không cần thiết.

Đối với các sự kiện tĩnh, thời gian sống còn dài hơn:

```csharp
using System;
using UnityEngine;

public static class RoundEvents
{
    public static event Action RoundFinished;

    public static void FinishRound()
    {
        RoundFinished?.Invoke();
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetForPlayMode()
    {
        RoundFinished = null;
    }
}
```

Đoạn `ResetForPlayMode` minh họa một cách **đặt lại trạng thái static khi bắt đầu phiên runtime**, hữu ích trong Editor khi bật *Enter Play Mode Options* và tắt Domain Reload. Nếu không reset, một số static state hoặc event có thể giữ từ phiên Play trước, làm kết quả thử nghiệm không ổn định. Đây là biện pháp bổ sung ở **chủ sở hữu sự kiện**; subscriber vẫn phải `-=` đúng thời điểm vì trong **cùng một phiên chơi**, publisher còn sống có thể tiếp tục phát event sau khi subscriber biến mất.

Không phải mọi event đều nên biến thành `static`: khi nhiều người chơi, nhiều phiên chơi hoặc test đồng thời, sự kiện toàn cục dễ làm mất ranh giới nguồn và khó cô lập lỗi. Hãy bắt đầu bằng publisher instance cho cơ chế gắn với một Scene hoặc một đối tượng; chỉ dùng nguồn toàn cục khi phạm vi toàn cục thật sự có ý nghĩa và có quy tắc reset cụ thể.

### Ví dụ `SceneManager.sceneLoaded`

`SceneManager.sceneLoaded` là một sự kiện tĩnh do Unity cung cấp. Một subscriber muốn nhận thông báo **chỉ khi đang active** có thể dùng:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public class SceneLoadNotice : MonoBehaviour
{
    private void OnEnable()
    {
        SceneManager.sceneLoaded += OnSceneLoaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= OnSceneLoaded;
    }

    private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log($"Đã tải Scene: {scene.name} ({mode})");
    }
}
```

Khi GameObject nhận bị vô hiệu hóa hoặc bị hủy theo vòng đời thông thường, `OnDisable` tháo listener khỏi nguồn tĩnh. Nếu mục tiêu là theo dõi Scene ngay cả khi đối tượng tạm tắt, hãy dùng một đối tượng giám sát có vòng đời được quản lý nhất quán thay vì vô tình giữ subscription ở UI ngắn đời.

## 7. UnityEvent, nút UI và sự kiện của Input System

Không phải nguồn sự kiện nào cũng có cú pháp `+=`/`-=`. Cách đăng ký phụ thuộc API:

| Loại nguồn | Đăng ký | Hủy đăng ký | Lưu ý |
| --- | --- | --- | --- |
| C# `event Action<T>` | `source.Changed += Handle` | `source.Changed -= Handle` | Gỡ đúng delegate, đúng publisher. |
| `UnityEvent`/`Button.onClick` | `AddListener(Handle)` | `RemoveListener(Handle)` | `RemoveListener` xử lý listener thêm lúc runtime; các listener persistent được cấu hình trong Inspector có cơ chế quản lý riêng. |
| Input System `InputAction.performed` | `action.performed += OnPerformed` | `action.performed -= OnPerformed` | Callback có kiểu `InputAction.CallbackContext`; phân biệt đăng ký với `Enable`/`Disable` action. |
| `SceneManager.sceneLoaded` | `+= OnSceneLoaded` | `-= OnSceneLoaded` | Event tĩnh, phải tránh giữ listener của Scene cũ. |

Một nút UI phát âm thanh mỗi lần được nhấn có thể viết:

```csharp
using UnityEngine;
using UnityEngine.UI;

public class StartButtonListener : MonoBehaviour
{
    [SerializeField] private Button startButton;

    private void OnEnable()
    {
        if (startButton != null)
            startButton.onClick.AddListener(OnClicked);
    }

    private void OnDisable()
    {
        if (startButton != null)
            startButton.onClick.RemoveListener(OnClicked);
    }

    private void OnClicked()
    {
        Debug.Log("Đã nhấn Bắt đầu");
    }
}
```

**Không gắn cùng hành vi ở Inspector lẫn code mà không có chủ đích**: hai con đường có thể cùng gọi hàm, khiến hành động chạy hai lần. Ngoài ra, nếu `startButton` được thay khi Component đang bật, phải xử lý unbind/rebind với nút cũ tương tự ví dụ `ScoreLabel`.

Với Input System, việc `action.Enable()` và việc đăng ký `action.performed += Handler` là **hai việc khác nhau**. Enable/Disable quyết định action có xử lý input hay không; `+=`/`-=` quyết định callback nào nhận thông báo. Khi dùng `PlayerInput` hoặc chia sẻ một `InputAction` giữa nhiều script, cần xác định rõ **ai sở hữu quyền Enable/Disable**, tránh một listener tắt action chung khiến listener khác ngừng nhận input.

## 8. Checklist kiểm thử vòng đời trong Unity Editor

Để kiểm thử một listener, đừng chỉ tạo một event rồi thấy UI đổi. Hãy cố ý thay đổi vòng đời:

| Tình huống | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Lần bật đầu | Play Scene với HUD active | HUD đăng ký đúng một lần, hiển thị điểm hiện tại. |
| Publisher phát liên tiếp | Gọi `AddScore(10)` ba lần | Điểm thành 30; callback xử lý đúng ba event, không phải 6 hoặc 9. |
| Tắt subscriber | `SetActive(false)` trên HUD rồi cộng điểm | Không nhận callback qua event khi HUD inactive. |
| Bật lại subscriber | `SetActive(true)` trên HUD | Chỉ có một đăng ký mới và HUD đồng bộ ngay điểm mới. |
| Bật/tắt nhiều vòng | Lặp lại thao tác trên 3–5 lần | Không tăng số callback cho một event. |
| Đổi nguồn khi đang bật | Gọi `SetSource(otherScoreBank)` qua code thử | Không nhận cập nhật từ nguồn cũ; nhận cập nhật và snapshot từ nguồn mới. |
| Hủy subscriber | `Destroy` HUD khi publisher vẫn tồn tại | Publisher không còn callback của HUD cũ. |
| Tải lại Scene / chạy lại Play | Lặp lại với publisher tồn tại lâu hoặc static event | Không còn listener của Scene/phiên trước. |

Một cách ghi log để phân biệt nguồn lỗi:

```csharp
Debug.Log($"Subscribe: {name}", this);
Debug.Log($"Unsubscribe: {name}", this);
Debug.Log($"Event received: {newScore}", this);
```

Chỉ chèn log ở đúng vị trí tương ứng khi điều tra; xóa log liên tục sau khi xong. Dùng **Console** để phát hiện callback trùng/exception và **Profiler** khi nghi ngờ listener tồn tại quá lâu hoặc sự kiện bị phát với tần suất cao. Đo trên build thiết bị đích nếu vấn đề hiệu năng chỉ xuất hiện trên thiết bị, nhưng bắt đầu từ việc đếm và hiểu đường đi event trước khi tối ưu.

### Lưu ý về bất đồng bộ và dữ liệu đến muộn

`-=` ngăn **những event phát tiếp theo** từ publisher gọi listener đó; thao tác này không tự hủy một coroutine, request mạng, `Task` hoặc callback đã được đưa vào hàng đợi ở hệ thống khác. Nếu luồng công việc được bắt đầu bởi event còn chạy sau khi GameObject bị ẩn/hủy, cần quản lý thêm **hủy tác vụ** hoặc phiên bản request, rồi kiểm tra vòng đời trước khi động đến UI. Bài học cơ bản vẫn là xác định ai sở hữu công việc và thời điểm ngừng xử lý.

## 9. Bài tập vận dụng

Một trò chơi 2D có `PlayerHealth` quản lý lượng máu, HUD có `HealthBar` và cửa sổ tạm dừng có thể bị tắt/bật nhiều lần. Hãy thiết kế đăng ký sự kiện theo yêu cầu:

1. `PlayerHealth` công khai `HealthChanged(int current, int max)` và một phương thức giảm máu; chỉ phát sự kiện khi giá trị thực sự thay đổi.
2. `HealthBar` hiển thị đúng giá trị ngay khi xuất hiện, kể cả khi đã mất máu trong lúc HUD ẩn.
3. Tắt/bật `HealthBar` năm lần không làm một lần mất máu dẫn tới năm callback.
4. Khi đổi Player (ví dụ respawn), HUD bỏ nguồn cũ và nhận nguồn mới mà không lệ thuộc thứ tự hủy GameObject.
5. Liệt kê ít nhất bốn ca kiểm thử và kết quả mong đợi; thêm ca reload Scene nếu health manager tồn tại xuyên Scene.

**Tự đối chiếu:** một thiết kế tốt chỉ định rõ `PlayerHealth` là publisher, `HealthBar` là subscriber; dùng `OnEnable`/`OnDisable` cho UI chỉ nghe khi hiện; hủy đúng source cũ trước khi đăng ký source mới; sau đăng ký đọc snapshot `(current, max)` để đồng bộ; khi máu không thay đổi không phát event thừa. Nếu HUD có animation nội suy theo thời gian, cần phân biệt **giá trị dữ liệu hiện tại** với **hiệu ứng đang chạy**, và hủy hoặc đặt lại animation khi HUD bị tắt.

## 10. Ghi nhớ khi đưa vào game thực tế

Một subscription có ba phần cần được quyết định cùng nhau: **nguồn sự kiện**, **thời gian cần nghe**, và **đối xứng đăng ký/hủy đăng ký**. Với UI hoặc hiệu ứng chỉ hoạt động khi visible/active, cặp `OnEnable` và `OnDisable` là lựa chọn mặc định dễ hiểu. Với đối tượng cần nghe suốt đời instance, hãy thiết kế rõ việc gắn trong `Awake` và tháo trong `OnDestroy`, kèm xử lý những tình huống vòng đời có thể thay đổi.

Khi chuyển Scene, respawn, thay UI, chuyển nền tảng hoặc dùng nguồn sự kiện toàn cục, luôn kiểm tra lại ai sống lâu hơn ai. **Đăng ký đúng một lần, hủy đúng delegate/nguồn và đồng bộ trạng thái sau khi đăng ký** giúp gameplay, hình ảnh, âm thanh và giao diện nhất quán; đồng thời hạn chế callback vô ích và tham chiếu còn tồn tại khi chạy lâu trên thiết bị đích.
