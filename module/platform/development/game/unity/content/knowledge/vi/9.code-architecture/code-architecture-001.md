# Tách logic trò chơi khỏi hiển thị, nhập liệu và truy cập dịch vụ trong Unity

## 1. Mục tiêu: chia trách nhiệm thay vì gom mọi thứ vào MonoBehaviour

Trong một dự án **Unity**, phiên bản đầu của một trò chơi thường có script vừa đọc bàn phím, di chuyển nhân vật, tính điểm, phát âm thanh, cập nhật UI và ghi dữ liệu lưu. Cách viết này có thể chạy khi game còn nhỏ, nhưng về sau chỉ một thay đổi — ví dụ đổi bàn phím sang tay cầm hoặc đổi cách lưu điểm — cũng buộc sửa script chứa luật chơi. Để kiểm tra một phép tính đơn giản, nhóm lại phải chạy cả scene, tạo GameObject và khởi tạo những dịch vụ không liên quan.

Chương **Kiến trúc mã** trong module `GAME_UNITY` tập trung vào tổ chức C# và `MonoBehaviour` để phát triển, phát hành và bảo trì game Unity. Bài này giải thích cách **tách logic trò chơi khỏi hiển thị, nhập liệu và truy cập dịch vụ** mà không biến dự án nhỏ thành một hệ thống quá phức tạp.

Sau bài học, bạn có thể:

- Phân biệt **luật chơi (domain)**, **điều phối hành động (application)**, **UI/hiển thị**, **nhập liệu**, **hạ tầng/dịch vụ** và **điểm lắp ghép đối tượng**.
- Thiết kế hướng phụ thuộc để thuật toán tính điểm, luật sát thương hoặc inventory không cần biết `GameObject`, `Canvas`, `Input` hay `PlayerPrefs`.
- Dùng interface và constructor để thay dịch vụ thật bằng giả lập trong kiểm thử.
- Viết ví dụ Unity đầy đủ: nhặt coin, cập nhật điểm trên HUD, dùng phím lưu/reset và lưu qua `PlayerPrefs`.
- Tổ chức scene, prefab, ScriptableObject, vòng đời sự kiện và unit test để thay đổi độc lập hơn.

Đây là **quy ước thiết kế**, không phải yêu cầu bắt buộc cho mọi script. Với một hiệu ứng đơn giản chỉ điều khiển một ParticleSystem, một `MonoBehaviour` nhỏ có thể đã đủ tốt; tách nhiều lớp chỉ có ích khi ranh giới trách nhiệm làm thay đổi và kiểm thử trở nên dễ hơn.

## 2. Nhận diện dấu hiệu coupling trong một script

Giả sử `CoinPickup` nhận va chạm và làm mọi công việc:

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class CoupledCoinPickup : MonoBehaviour
{
    [SerializeField] private int _points = 10;
    [SerializeField] private Text _scoreText;
    [SerializeField] private AudioSource _audioSource;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (!other.CompareTag("Player"))
        {
            return;
        }

        int score = PlayerPrefs.GetInt("score", 0) + _points;
        PlayerPrefs.SetInt("score", score);
        _scoreText.text = "Score: " + score;
        _audioSource.Play();
        gameObject.SetActive(false);
    }
}
```

Đây là **ví dụ phản diện (anti-example)**, không nên dùng làm mẫu production. Nó có nhiều vấn đề:

1. **Luật chơi** (được cộng bao nhiêu điểm, điều kiện hợp lệ) trộn với callback vật lý.
2. **Hiển thị** (`Text`) trở thành dependency trực tiếp của coin; nếu thay HUD bằng UI Toolkit hoặc TextMeshPro, phải sửa coin.
3. **Lưu dữ liệu** (`PlayerPrefs`) bị gọi mỗi khi va chạm, không có điểm kiểm soát thời điểm ghi và khó thay bằng save file/cloud.
4. **Âm thanh** và **vòng đời GameObject** gắn chặt với điểm số. Khi test một quy tắc tính điểm, phải có cả collider, Text và AudioSource.
5. Nếu prefab coin nằm trong scene khác, field `_scoreText` có thể thiếu hoặc giữ tham chiếu không còn hợp lệ.
6. Không có cơ chế rõ ràng để reset điểm, tránh nhặt trùng, kiểm soát tràn số hoặc khôi phục session.

Tách code không nhất thiết làm giảm tổng số dòng lúc đầu; mục tiêu là giảm **số nơi phải sửa vì một thay đổi nghiệp vụ**.

## 3. Phân lớp theo trách nhiệm

### 3.1. Những lớp nào nên biết điều gì?

| Lớp trách nhiệm | Công việc | Có nên phụ thuộc Unity API? |
| --- | --- | --- |
| **Domain / game rules** | Giá trị điểm, điều kiện cộng điểm, quy tắc sát thương, luật thắng/thua, inventory | Thường **không cần**, nếu chỉ dùng C# và kiểu dữ liệu thuần |
| **Application / use case** | Điều phối “nhặt coin”, “bắt đầu lượt chơi”, “lưu phiên”; phối hợp luật chơi và interface dịch vụ | Nên tránh phụ thuộc vào scene, UI và API nền tảng khi có thể |
| **Presentation / view** | Hiển thị điểm, máu, sprite, animation, âm thanh hoặc VFX | Có thể phụ thuộc `UnityEngine`, UI, Animator |
| **Input adapter** | Đọc bàn phím, tay cầm, touch, UI Button rồi chuyển thành yêu cầu hành động | Có, nhưng không được tự định nghĩa luật chơi |
| **Service adapter / infrastructure** | Đọc/ghi `PlayerPrefs`, tệp save, cloud SDK, API network, analytics | Có thể phụ thuộc Unity/SDK tương ứng |
| **Composition root / installer** | Tạo các đối tượng, chọn adapter thật, nối dependency, quản lý scope | Thường dùng `MonoBehaviour` tại ranh giới scene/game |

Luật tính điểm không biết điểm được hiển thị bằng chữ hay thanh tiến trình, không biết người chơi nhặt coin bằng collider hay phím bấm, và không biết dữ liệu được lưu ở `PlayerPrefs` hay backend.

### 3.2. Hướng phụ thuộc

Một bố cục đơn giản:

```mermaid
flowchart TD
    IN["Input adapter / Physics adapter"] --> APP["Application: ScoreGame"]
    APP --> DM["Domain: ScoreState"]
    APP --> PORT["Port: IScoreStore"]
    STORE["PlayerPrefsScoreStore"] -. "implements" .-> PORT
    VIEW["HUD view"] --> READ["IScoreReadOnly"]
    DM -. "implements" .-> READ
    ROOT["Scene Installer"] --> IN
    ROOT --> APP
    ROOT --> STORE
    ROOT --> VIEW
```

Các mũi tên liền biểu diễn dependency ở cấp code. `ScoreGame` chỉ biết **hợp đồng `IScoreStore`**, không biết cách lưu thật. `PlayerPrefsScoreStore` triển khai hợp đồng này; **dependency của mã nguồn từ adapter hướng về interface**, còn lúc chạy ứng dụng gọi adapter qua interface. `Scene Installer` biết các lớp cụ thể để lắp chúng lại.

Điều cần giữ ổn định nhất: **domain không import `UnityEngine` và không gọi trực tiếp view/input/service**. Các lớp bên ngoài có thể thay đổi mà không phải sửa thuật toán lõi.

### 3.3. Interface là ranh giới, không phải mục tiêu tự thân

Một interface hữu ích khi một lớp cần **hành vi** mà không cần biết **triển khai**:

```csharp
public interface IScoreStore
{
    int Load();
    void Save(int score);
}
```

Thay bằng `PlayerPrefsScoreStore` hoặc `InMemoryScoreStore` đều được vì lớp application chỉ gọi `Load/Save`. Nhưng không cần tạo interface cho mọi lớp nhỏ. Nếu chỉ có một thuật toán thuần C# và chưa có lý do thay thế, lớp cụ thể đơn giản vẫn dễ hiểu hơn.

## 4. Kiến trúc minh họa: nhặt coin, cập nhật HUD và lưu điểm

Ta xây một ví dụ **MiniRunner**:

- Coin chứa `Collider2D` dạng trigger; khi nhân vật mang tag `Player` chạm coin, điểm tăng 10.
- HUD hiển thị số điểm hiện tại và thay đổi khi domain phát sự kiện.
- Phím **R** reset điểm, phím **S** lưu điểm; cách nhập liệu có thể đổi mà luật chơi không thay đổi.
- `PlayerPrefs` dùng làm **adapter lưu trữ minh họa**; về sau có thể thay bằng save file/cloud.
- Các class C# thuần có thể được kiểm thử bằng NUnit ngay cả khi không dựng scene hay tạo GameObject.

Sơ đồ dữ liệu:

```text
Player Collider2D ─→ CoinPickup (Unity adapter) ─→ ScoreGame
                                                    │
Keyboard input ────→ ScoreKeyboardInput ────────────┤
                                                    ├─→ ScoreState (luật điểm)
                                                    │         │
                                                    │         └─event→ ScoreHud (UI)
                                                    │
                                                    └─→ IScoreStore
                                                           ↑
                                                 PlayerPrefsScoreStore

                       ScoreSceneInstaller (lắp dependency)
```

## 5. Bước 1 — Domain: luật chơi thuần C#

### 5.1. Hợp đồng chỉ đọc dành cho UI

Tạo file `IScoreReadOnly.cs`:

```csharp
using System;

namespace MiniRunner.Domain
{
    public interface IScoreReadOnly
    {
        int Value { get; }
        event Action<int> ScoreChanged;
    }
}
```

View chỉ cần đọc điểm và nhận thông báo đổi điểm, **không cần quyền tự cộng điểm**. Interface giúp thể hiện rõ phần nào của domain được phép sử dụng từ bên ngoài.

### 5.2. ScoreState giữ quy tắc tính điểm

Tạo file `ScoreState.cs`:

```csharp
using System;

namespace MiniRunner.Domain
{
    public sealed class ScoreState : IScoreReadOnly
    {
        public int Value { get; private set; }
        public event Action<int> ScoreChanged;

        public bool TryAdd(int amount)
        {
            // Không cho cộng số âm/0 và tránh tràn số nguyên.
            if (amount <= 0 || Value > int.MaxValue - amount)
            {
                return false;
            }

            Value += amount;
            ScoreChanged?.Invoke(Value);
            return true;
        }

        public void Reset(int value = 0)
        {
            if (value < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(value));
            }

            Value = value;
            ScoreChanged?.Invoke(Value);
        }
    }
}
```

`ScoreState` **không kế thừa `MonoBehaviour`, không gọi `Debug.Log`, không truy cập `PlayerPrefs` và không tham chiếu `Text`**. Nó chỉ xử lý một luật cụ thể: điểm không âm, chỉ cộng lượng dương và không vượt `int.MaxValue`. `ScoreChanged` phát ra số điểm mới mỗi khi giá trị được cập nhật.

Nếu game có thể thu thập vật phẩm giá trị 0, đó là quyết định **luật gameplay**: ví dụ “nhặt key nhưng không cộng điểm” có thể thuộc use case vật phẩm, không bắt buộc gọi `TryAdd(0)`. Tránh nhầm “không cộng điểm” với “không được phép nhặt”.

## 6. Bước 2 — Application: điều phối use case

### 6.1. Port cho dịch vụ lưu điểm

Tạo file `IScoreStore.cs`:

```csharp
namespace MiniRunner.Application
{
    public interface IScoreStore
    {
        int Load();
        void Save(int score);
    }
}
```

### 6.2. ScoreGame làm đầu mối hành động

Tạo file `ScoreGame.cs`:

```csharp
using System;
using MiniRunner.Domain;

namespace MiniRunner.Application
{
    public sealed class ScoreGame
    {
        private readonly ScoreState _state;
        private readonly IScoreStore _store;

        public IScoreReadOnly Score => _state;

        public ScoreGame(ScoreState state, IScoreStore store)
        {
            _state = state ?? throw new ArgumentNullException(nameof(state));
            _store = store ?? throw new ArgumentNullException(nameof(store));
        }

        public void LoadSession()
        {
            int savedScore = _store.Load();
            _state.Reset(Math.Max(0, savedScore));
        }

        public bool CollectCoin(int points)
        {
            return _state.TryAdd(points);
        }

        public void ResetSession()
        {
            _state.Reset();
        }

        public void SaveSession()
        {
            _store.Save(_state.Value);
        }
    }
}
```

Ở đây:

- `CollectCoin` là use case; nó không biết hành động được kích hoạt từ trigger hay nút bấm.
- `LoadSession/SaveSession` nói **khi nào** tương tác với persistence, không quyết định lưu bằng cách nào.
- `Score` chỉ trả về `IScoreReadOnly` cho HUD, hạn chế UI gọi trực tiếp thao tác cộng điểm.
- Constructor nhận dependency qua tham số, giúp truyền vào store giả trong unit test.

Đây là mã **đồng bộ**, phù hợp với `PlayerPrefs` minh họa. Nếu dùng cloud/API bất đồng bộ, cần thiết kế thêm trạng thái đang lưu, xử lý lỗi, hủy tác vụ và giao diện `Task` hoặc cơ chế async tương ứng; không sửa domain chỉ để phù hợp một SDK cụ thể.

## 7. Bước 3 — Service adapter: PlayerPrefsScoreStore

Tạo file `PlayerPrefsScoreStore.cs`:

```csharp
using MiniRunner.Application;
using UnityEngine;

namespace MiniRunner.Infrastructure
{
    public sealed class PlayerPrefsScoreStore : IScoreStore
    {
        private const string SaveKey = "minirunner.score.v1";

        public int Load()
        {
            return PlayerPrefs.GetInt(SaveKey, 0);
        }

        public void Save(int score)
        {
            PlayerPrefs.SetInt(SaveKey, score);
            PlayerPrefs.Save();
        }
    }
}
```

**Chỉ adapter này biết `PlayerPrefs`**. Nếu chuyển sang hệ thống save file, bạn viết `FileScoreStore : IScoreStore` và thay đối tượng được tạo trong composition root; `ScoreState`, `ScoreGame`, `ScoreHud` và `CoinPickup` vẫn dùng hợp đồng cũ.

Giới hạn thực tế: `PlayerPrefs` phù hợp dữ liệu nhỏ như tùy chọn hoặc điểm minh họa, **không mã hóa bảo mật** và không phải save game có giao dịch/rollback. `PlayerPrefs.Save()` có thể gây chi phí I/O, vì vậy chỉ lưu ở thời điểm có chủ đích (nút Save, checkpoint, pause/quit theo chính sách), không gọi mỗi frame. Ứng dụng thực tế cần xử lý lỗi storage, thay đổi version save và trường hợp dữ liệu bị mất/hỏng.

## 8. Bước 4 — View, input và physics adapter bằng MonoBehaviour

### 8.1. ScoreHud chỉ hiển thị

Ví dụ dưới đây dùng **Unity UI (uGUI)** và component `UnityEngine.UI.Text` để không phụ thuộc package giao diện bổ sung. Nếu dự án dùng TextMeshPro hoặc UI Toolkit, chỉ cần thay phần view — **không đổi domain**.

Tạo file `ScoreHud.cs`:

```csharp
using MiniRunner.Domain;
using UnityEngine;
using UnityEngine.UI;

namespace MiniRunner.UnityAdapters
{
    public sealed class ScoreHud : MonoBehaviour
    {
        [SerializeField] private Text _scoreText;
        private IScoreReadOnly _score;

        public void Bind(IScoreReadOnly score)
        {
            if (_score != null && isActiveAndEnabled)
            {
                _score.ScoreChanged -= OnScoreChanged;
            }

            _score = score;

            if (_score != null && isActiveAndEnabled)
            {
                _score.ScoreChanged += OnScoreChanged;
            }

            Refresh();
        }

        private void OnEnable()
        {
            if (_score != null)
            {
                _score.ScoreChanged += OnScoreChanged;
            }

            Refresh();
        }

        private void OnDisable()
        {
            if (_score != null)
            {
                _score.ScoreChanged -= OnScoreChanged;
            }
        }

        private void Refresh()
        {
            if (_score != null)
            {
                OnScoreChanged(_score.Value);
            }
        }

        private void OnScoreChanged(int currentScore)
        {
            if (_scoreText != null)
            {
                _scoreText.text = "Score: " + currentScore;
            }
        }
    }
}
```

View **đăng ký event khi được bật**, hủy đăng ký khi tắt. Phương thức `Bind` cũng xử lý trường hợp được gọi **sau khi `OnEnable` đã chạy**, tránh bỏ lỡ subscription. Khi HUD được bật lại, `OnEnable` đăng ký và đọc giá trị hiện tại nên hiển thị không bị lỗi thời. Với UI có vòng đời phức tạp, có thể bổ sung `Unbind()` rõ ràng tại lúc gỡ scene hoặc thay session.

### 8.2. ScoreKeyboardInput chỉ ánh xạ phím sang lệnh

Tạo file `ScoreKeyboardInput.cs`:

```csharp
using MiniRunner.Application;
using UnityEngine;

namespace MiniRunner.UnityAdapters
{
    public sealed class ScoreKeyboardInput : MonoBehaviour
    {
        private ScoreGame _game;

        public void Bind(ScoreGame game)
        {
            _game = game;
        }

        private void Update()
        {
            if (_game == null)
            {
                return;
            }

            if (Input.GetKeyDown(KeyCode.R))
            {
                _game.ResetSession();
            }

            if (Input.GetKeyDown(KeyCode.S))
            {
                _game.SaveSession();
            }
        }
    }
}
```

Ví dụ dùng **Input Manager cũ** (`UnityEngine.Input`); trong Project Settings → Player → Active Input Handling cần bật `Input Manager (Old)` hoặc `Both` ở các phiên bản Unity hỗ trợ tùy chọn này. Nếu dự án chỉ dùng **Input System package mới**, thay bằng adapter xử lý `InputAction`/`PlayerInput` hoặc nút UI. `ScoreGame` hoàn toàn không cần biết thiết bị, keycode hay tên action.

Đặc biệt, không đặt `Input.GetKeyDown` hoặc callback phím vào `ScoreState`; như vậy sẽ làm mất khả năng test luật điểm khi không có Unity input loop.

### 8.3. CoinPickup chỉ chuyển va chạm thành yêu cầu gameplay

Tạo file `CoinPickup.cs`:

```csharp
using MiniRunner.Application;
using UnityEngine;

namespace MiniRunner.UnityAdapters
{
    public sealed class CoinPickup : MonoBehaviour
    {
        [SerializeField, Min(1)] private int _points = 10;
        private ScoreGame _game;
        private bool _collected;

        public void Bind(ScoreGame game)
        {
            _game = game;
        }

        private void OnEnable()
        {
            // Khi dùng lại object từ pool, cho phép một lượt nhặt mới.
            _collected = false;
        }

        private void OnTriggerEnter2D(Collider2D other)
        {
            if (_collected || _game == null ||
                !other.CompareTag("Player"))
            {
                return;
            }

            if (!_game.CollectCoin(_points))
            {
                return;
            }

            _collected = true;
            gameObject.SetActive(false);
        }
    }
}
```

Adapter này chỉ:

1. Biến **sự kiện vật lý Unity** thành lệnh `CollectCoin`.
2. Đảm bảo không xử lý lặp cùng một instance trong một lượt hoạt động.
3. Ẩn đối tượng bằng `SetActive(false)` khi nhận kết quả thành công.

Nó không trực tiếp sửa điểm, cập nhật Text hoặc lưu PlayerPrefs. Việc tắt GameObject phù hợp với thử nghiệm; game thật có thể yêu cầu gọi object pool hoặc phát VFX/audio trước khi ẩn. Khi đổi chính sách đó, sửa adapter/vật thể hiển thị, không sửa luật tính điểm.

**Điều kiện vật lý 2D:** coin cần `Collider2D` được bật `Is Trigger`; ít nhất một bên của cặp tương tác cần `Rigidbody2D` phù hợp để Unity phát callback trigger theo cấu hình physics. Player phải mang tag `Player` (kiểm tra Tag trong Editor). Với game 3D dùng `Collider`, `Rigidbody` và `OnTriggerEnter(Collider other)` thay vì API 2D.

## 9. Bước 5 — Composition root: nơi lắp các phần lại

Tạo file `ScoreSceneInstaller.cs`:

```csharp
using MiniRunner.Application;
using MiniRunner.Domain;
using MiniRunner.Infrastructure;
using UnityEngine;

namespace MiniRunner.UnityAdapters
{
    public sealed class ScoreSceneInstaller : MonoBehaviour
    {
        [SerializeField] private ScoreHud _hud;
        [SerializeField] private ScoreKeyboardInput _keyboard;
        [SerializeField] private CoinPickup[] _coins;

        private ScoreGame _game;

        private void Awake()
        {
            ScoreState state = new ScoreState();
            IScoreStore store = new PlayerPrefsScoreStore();
            _game = new ScoreGame(state, store);
            _game.LoadSession();

            if (_hud != null)
            {
                _hud.Bind(_game.Score);
            }
            else
            {
                Debug.LogWarning("ScoreSceneInstaller chưa gán HUD.", this);
            }

            if (_keyboard != null)
            {
                _keyboard.Bind(_game);
            }

            if (_coins == null)
            {
                return;
            }

            foreach (CoinPickup coin in _coins)
            {
                if (coin != null)
                {
                    coin.Bind(_game);
                }
            }
        }
    }
}
```

Installer là **nơi duy nhất trong ví dụ biết và khởi tạo store thật**. `ScoreGame` chỉ biết `IScoreStore`. UI và coin được gán bằng Inspector, nên chúng không phải tìm đối tượng theo tên hay dựa vào singleton toàn cục.

Các `CoinPickup` đặt sẵn trong scene được kết nối qua mảng `_coins`. Nếu game sinh coin runtime từ prefab, **factory/spawner phải gọi `coin.Bind(_game)`** khi tạo instance, hoặc đưa dependency qua một scope/controller đã được cấu hình. Không mong chờ prefab asset tự giữ reference đến một `ScoreGame` C# được tạo lúc chạy.

### 9.1. Tạo scene thử nghiệm

1. Tạo các thư mục code, ví dụ `Scripts/Domain`, `Scripts/Application`, `Scripts/Infrastructure` và `Scripts/UnityAdapters`. Đặt các file đúng namespace và tên đã nêu.
2. Trong scene, tạo `Canvas` → một Text (uGUI) ghi điểm; thêm `ScoreHud` lên GameObject UI phù hợp, kéo Text vào field `_scoreText`. Với Unity phiên bản không cung cấp Legacy Text sẵn, cài/enable Unity UI hoặc thay lớp hiển thị sang TextMeshPro.
3. Tạo GameObject `Player`, gán tag `Player`, thêm `Rigidbody2D` và `Collider2D`; chọn cấu hình phù hợp để Player đi xuyên qua trigger coin mà không vướng va chạm cứng.
4. Tạo ít nhất hai coin có `Collider2D` bật `Is Trigger` và component `CoinPickup`, mỗi coin đặt `_points = 10`.
5. Tạo GameObject `GameRoot`, thêm `ScoreKeyboardInput` và `ScoreSceneInstaller`; kéo HUD, Keyboard và các coin vào đúng field.
6. Chạy Play Mode: điểm hiển thị từ dữ liệu đã lưu (hoặc 0 lần đầu). Nhặt hai coin, quan sát điểm tăng 20; nhấn **S** để lưu, **R** để reset trên màn hình; nhấn **S** lần nữa nếu muốn lưu điểm 0.
7. Dừng và chạy lại Play Mode để xem `LoadSession` đọc giá trị lưu. Nếu muốn reset sạch cho thử nghiệm, dùng thao tác reset rồi lưu, hoặc xóa đúng key lưu trong công cụ thử nghiệm của dự án.

**Lưu ý về vòng đời:** `Awake` của các GameObject khác nhau không mặc định có thứ tự cố định. Trong ví dụ này, các adapter không dùng `_game` trong `Awake` của chính mình; installer kết nối trong `Awake` trước khi bắt đầu tương tác vật lý hoặc Update bình thường. Nếu mở rộng thành nhiều installer, hệ thống network hoặc scene additive, phải thiết kế trình tự khởi tạo rõ ràng (factory, scene controller hoặc application bootstrap) thay vì dựa vào may mắn thứ tự callback.

### 9.2. Những gì thay đổi mà không phải sửa luật chơi

| Yêu cầu mới | Tệp/tầng thay đổi chính | Tầng vẫn giữ |
| --- | --- | --- |
| Thay phím R/S bằng tay cầm, touch hoặc UI Button | Input adapter | `ScoreState`, `ScoreGame`, `IScoreStore` |
| Dùng TextMeshPro hoặc UI Toolkit thay uGUI Text | View `ScoreHud` | Domain và application |
| Lưu lên cloud thay vì PlayerPrefs | Adapter triển khai `IScoreStore` và cấu hình installer | Domain, input, view |
| Thêm âm thanh khi nhặt coin | Presentation/physics adapter hoặc event phản hồi thích hợp | Quy tắc tính điểm |
| Quy tắc mỗi coin tối đa 10 điểm | `ScoreState` hoặc use case (tùy ý nghĩa quy tắc) | View và service adapter |
| Đổi coin trigger 2D sang tương tác bằng phím | Adapter tương tác | Domain và application |

Một thiết kế tốt không làm mọi thay đổi chỉ sửa đúng một file, nhưng **giảm nhu cầu chỉnh sửa các tầng không liên quan** và làm phạm vi tác động dễ dự đoán hơn.

## 10. Kiểm thử logic không cần scene Unity

### 10.1. NUnit unit test cho domain và application

Tạo test assembly **EditMode** bằng Unity Test Framework; nếu tách mã thành `.asmdef`, thêm reference phù hợp từ test assembly tới phần Domain và Application. Ví dụ file `ScoreGameTests.cs`:

```csharp
using MiniRunner.Application;
using MiniRunner.Domain;
using NUnit.Framework;

public sealed class ScoreGameTests
{
    private sealed class FakeScoreStore : IScoreStore
    {
        public int StoredScore;

        public int Load()
        {
            return StoredScore;
        }

        public void Save(int score)
        {
            StoredScore = score;
        }
    }

    [Test]
    public void CollectAndSave_UsesRulesWithoutUnityScene()
    {
        var store = new FakeScoreStore { StoredScore = 7 };
        var state = new ScoreState();
        var game = new ScoreGame(state, store);

        game.LoadSession();
        Assert.That(game.Score.Value, Is.EqualTo(7));

        Assert.That(game.CollectCoin(10), Is.True);
        Assert.That(game.CollectCoin(-3), Is.False);
        Assert.That(game.Score.Value, Is.EqualTo(17));

        game.SaveSession();
        Assert.That(store.StoredScore, Is.EqualTo(17));
    }

    [Test]
    public void AddingPoints_CannotOverflow()
    {
        var state = new ScoreState();
        state.Reset(int.MaxValue);

        Assert.That(state.TryAdd(1), Is.False);
        Assert.That(state.Value, Is.EqualTo(int.MaxValue));
    }
}
```

Tại đây không có `GameObject`, `Canvas`, `Collider2D`, `PlayerPrefs` hoặc `Time.deltaTime`. Test tập trung vào **hành vi nghiệp vụ**: dữ liệu đọc vào, luật cộng điểm, xử lý đầu vào không hợp lệ và lệnh lưu. Một test của domain sai thường dễ khoanh vùng hơn lỗi chỉ nhìn thấy sau hàng phút chơi một level.

### 10.2. Test tích hợp vẫn cần Unity

Unit test **không chứng minh toàn bộ gameplay đã đúng**. Cần thêm kiểm thử PlayMode cho các ranh giới Unity:

- Collider2D có thật sự phát `OnTriggerEnter2D` khi Player chạm coin?
- Installer có gán đủ tham chiếu không, kể cả coin inactive và coin spawn từ prefab?
- Khi HUD bị tắt/bật hoặc scene bị gỡ, có còn subscriber event trỏ tới UI cũ không?
- Khi sử dụng object pool, coin có reset cờ `_collected` và không xử lý cùng lượt hai lần không?
- Nếu `PlayerPrefs.Save` bị lỗi, UI và flow gameplay sẽ xử lý thế nào trong hệ thống thật?
- Khi nạp scene additive, component còn giữ tham chiếu đến đối tượng scene cũ sau unload không?

Kiểm thử EditMode phù hợp logic thuần và validation asset; PlayMode test cần cho vòng đời `MonoBehaviour`, scene, vật lý, Animator, UI, audio và asset loading. Với tính năng nhạy hiệu năng, đo bằng Profiler trên build/thiết bị đích thay vì giả định code tách tầng luôn nhanh hơn hoặc chậm hơn.

## 11. Ranh giới quan trọng trong dự án Unity thực tế

### 11.1. ScriptableObject là cấu hình, không mặc định là session state

`ScriptableObject` hữu ích để lưu cấu hình enemy, vũ khí, mức khó, item catalog mà nhiều prefab cùng tham chiếu. Nhưng một `ScriptableObject` asset dùng chung không tự trở thành container lưu **HP hiện tại** riêng cho từng enemy hay save game bền vững. Nếu nhiều instance ghi vào cùng một asset cấu hình, chúng có thể ảnh hưởng lẫn nhau; trong Editor, một số thay đổi vào asset lúc chạy còn có tác dụng ngoài mong đợi.

Thiết kế điển hình:

```text
EnemyConfig.asset ──→ dữ liệu gốc (MaxHealth, MoveSpeed)
EnemyModel instance ──→ trạng thái runtime (CurrentHealth)
EnemyView prefab ──→ sprite, animation, hit effect
EnemyInput/AI adapter ──→ yêu cầu hành động
```

Domain chỉ cần nhận những giá trị thích hợp, không nhất thiết giữ reference trực tiếp tới `ScriptableObject`. Bạn có thể chuyển dữ liệu cấu hình Unity thành cấu trúc C# thuần ở composition root khi khởi tạo model.

### 11.2. Không cho domain tự tìm service hoặc scene

Các dấu hiệu ranh giới bị phá vỡ:

- Trong `ScoreState` xuất hiện `FindObjectOfType`, `GetComponent`, `GameObject.Find` hoặc `Camera.main`.
- Domain gọi `PlayerPrefs`, `AudioSource.Play`, `Animator.SetTrigger` hay `SceneManager.LoadScene`.
- View nhận và sửa trực tiếp mọi field của model, khiến một nút UI có thể bỏ qua luật hợp lệ.
- `static Singleton.Instance` được dùng ở mọi tầng để “tiện truy cập” mà không rõ lifetime/test replacement.

Hãy truyền **giá trị hoặc hợp đồng hành vi cần thiết** vào lớp ứng dụng. Một dependency có thể được gắn ở Inspector trong `MonoBehaviour`, truyền qua constructor của lớp C# thuần, hoặc cung cấp bởi một container DI nếu dự án đủ lớn; không bắt buộc dùng framework DI ngay từ đầu.

### 11.3. Event và vòng đời có thể gây lỗi sau khi đổi scene

Event C# không tự hiểu vòng đời của scene. Nếu một manager persistent giữ event với listener từ scene đã gỡ, listener managed có thể vẫn được giữ và callback có thể cố dùng `UnityEngine.Object` đã hủy.

- Đăng ký và hủy đăng ký **đối xứng**; với view chỉ hoạt động khi bật, cặp `OnEnable/OnDisable` là lựa chọn phổ biến.
- Nếu view có thể được bind nhiều lần, gỡ subscription cũ trước khi gắn model mới.
- Dùng `OnDestroy` hoặc `Dispose` ở những hệ thống cần giải phóng tài nguyên kéo dài quá một lần enable/disable.
- Với async service, cân nhắc `CancellationToken` hoặc mã phiên/generation để bỏ callback trả về khi scene đã không còn hợp lệ.
- Không giả định `DontDestroyOnLoad` khiến mọi reference đến scene cũ tự được thay mới.

### 11.4. Đường đi dữ liệu cho animation, vật lý và âm thanh

Sự tách biệt không có nghĩa domain không bao giờ cần tọa độ hay thời gian. Có thể truyền **giá trị đầu vào** hoặc những kiểu dữ liệu đơn giản:

- Input adapter tạo yêu cầu: “di chuyển theo vector hướng X/Y”.
- Application quyết định liệu có được di chuyển, tấn công hay không dựa trên trạng thái domain.
- Adapter vật lý áp dụng chuyển động qua `Rigidbody2D`/`Rigidbody` theo lịch `FixedUpdate` nếu gameplay yêu cầu.
- View nhận trạng thái và đặt `Animator` parameter, phát VFX/audio, cập nhật UI mà không tự thay quy tắc damage.

Trong những game cần dùng nhiều math Unity, domain có thể phụ thuộc `Unity.Mathematics` hay `Vector2` mà vẫn tách được khỏi `MonoBehaviour`; mức độc lập cụ thể là một **trade-off**. Điều quan trọng là dependency không trở thành tham chiếu đến scene, tài nguyên và API hệ điều hành ngoài nhu cầu thuật toán.

### 11.5. Quản lý scope và assembly khi dự án lớn

Có thể tổ chức:

```text
Assets/_Game/
├── Scripts/
│   ├── Domain/
│   │   ├── IScoreReadOnly.cs
│   │   └── ScoreState.cs
│   ├── Application/
│   │   ├── IScoreStore.cs
│   │   └── ScoreGame.cs
│   ├── Infrastructure/
│   │   └── PlayerPrefsScoreStore.cs
│   └── UnityAdapters/
│       ├── ScoreHud.cs
│       ├── ScoreKeyboardInput.cs
│       ├── CoinPickup.cs
│       └── ScoreSceneInstaller.cs
├── Prefabs/
│   ├── PFB_Coin.prefab
│   └── PFB_Hud.prefab
├── Scenes/
│   └── Gameplay.unity
└── Tests/
    └── Editor/
        └── ScoreGameTests.cs
```

Khi cần chia `.asmdef`, hướng reference có thể là:

```text
MiniRunner.Domain (không phụ thuộc assembly gameplay khác)
MiniRunner.Application → MiniRunner.Domain
MiniRunner.Infrastructure → MiniRunner.Application
MiniRunner.UnityAdapters → Domain + Application + Infrastructure
MiniRunner.Tests → Domain + Application
```

Không tạo reference vòng giữa các assembly. Với một game nhỏ, thư mục và namespace rõ ràng đã đủ; thêm `.asmdef` khi cần quản lý phụ thuộc, test assembly hoặc tối ưu thời gian biên dịch. **Không phải mỗi lớp tương ứng một assembly.**

## 12. Cách áp dụng dần vào code đang có

Nếu hệ thống hiện tại là một `GameManager` dài hàng nghìn dòng, đừng viết lại mọi thứ cùng lúc. Có thể thực hiện theo những bước nhỏ có kiểm chứng:

1. **Chọn một use case ổn định:** tính điểm, inventory hay tính damage thường phù hợp hơn là refactor toàn bộ AI ngay.
2. **Viết test cho hành vi hiện tại:** xác nhận giá trị và tình huống rìa trước khi chuyển code.
3. **Tách luật thuần:** đưa phép tính và điều kiện ra class C# không gọi Unity API.
4. **Tạo application method:** gom trình tự “nhận hành động → cập nhật state → lưu/trả kết quả”.
5. **Đưa input và view về adapter:** script cũ chỉ chuyển sự kiện Unity thành lệnh; UI chỉ trình bày state.
6. **Bọc truy cập dịch vụ:** tạo interface khi cần thay thế/giả lập, viết adapter cho `PlayerPrefs`, file, web hoặc analytics.
7. **Tạo composition root:** nối dependency tại entry point rõ ràng thay vì global lookup.
8. **Chạy lại test và đo:** kiểm tra scene và prefab bị ảnh hưởng, quan sát Console, GC Alloc, CPU, thời gian chuyển scene.

Không xóa script cũ hoặc sửa hàng loạt prefab khi chưa kiểm tra đối tượng nào đang reference chúng. Khi chuyển `MonoBehaviour` sang lớp C# thuần, Unity không còn gắn class đó lên GameObject; cần thay điểm tích hợp bằng component adapter và kiểm tra serialization/ref của prefab.

### 12.1. Chọn mức trừu tượng phù hợp

| Quy mô / nhu cầu | Mức tách có thể đủ |
| --- | --- |
| Prototype vài script, thay đổi liên tục | `MonoBehaviour` có nhiệm vụ rõ, tránh trộn UI và save nếu không cần |
| Game nhỏ có gameplay tái sử dụng | Lớp luật C# thuần + MonoBehaviour adapter + một installer đơn giản |
| Nhiều scene, prefab và nguồn input | Application use case, interface cho dịch vụ quan trọng, vòng đời event rõ |
| Nhiều nền tảng, cloud save, content pipeline, đội lớn | Assembly/module boundary, CI tests, dependency injection có kiểm soát, quan sát và profiling |

Đừng sao chép nguyên xi mô hình kiến trúc ứng dụng doanh nghiệp nếu nó không giải quyết vấn đề thực của game. Quy tắc tốt là **thêm một lớp khi nó tạo ranh giới thay đổi hoặc kiểm thử có giá trị**.

## 13. Bài thực hành: thay view và dịch vụ mà không đổi game rules

**Tình huống:** Nhóm đang phát triển `MiniRunner`. Một coin cho **10 điểm**, HUD hiển thị tổng điểm và người chơi có thể lưu phiên. Phiên bản đầu dùng bàn phím và `PlayerPrefs`; bản mobile cần nút chạm và cách lưu khác. Yêu cầu là **không sửa `ScoreState` chỉ vì thay input, UI hay storage**.

**Nhiệm vụ:**

1. Triển khai đủ các lớp ở mục 5–9 và tạo scene gồm Player, hai coin, HUD và installer. Đảm bảo trigger vật lý đúng và UI tăng điểm.
2. Tạo một nút UI **Reset** và một nút **Save**. Viết adapter nhận sự kiện `Button.onClick` rồi gọi `ScoreGame.ResetSession()` / `SaveSession()`. Không đặt `PlayerPrefs` hoặc thay `ScoreState` trong callback Button.
3. Thay view sang TextMeshPro hoặc một UI khác (nếu dự án có package), giữ cách bind `IScoreReadOnly` và subscription.
4. Tạo `InMemoryScoreStore : IScoreStore` chỉ lưu điểm trong một field. Sửa **chỉ composition root hoặc cấu hình thử nghiệm** để thay store thật bằng fake; chạy unit test xác nhận Save/Load đúng.
5. Thử đưa coin prefab sang scene khác hoặc spawn từ pool; bảo đảm mỗi instance nhận dependency và một coin chỉ cộng điểm một lần trong mỗi lượt hoạt động.
6. Dùng Unity Test Runner chạy unit test ở mục 10. Kiểm tra lỗi null reference/event sau khi bật/tắt HUD hoặc thay scene.
7. Vẽ sơ đồ mũi tên phụ thuộc và xác nhận `ScoreState` không có dependency vào `UnityEngine`, `ScoreHud`, `Input` hay `PlayerPrefs`.

**Tự đối chiếu:**

- Nhặt hai coin 10 điểm từ trạng thái 0 cho tổng điểm **20**; hai lần va chạm vào **cùng instance** chưa được tái kích hoạt không làm điểm tăng thêm.
- Nhấn Save lưu **20**; nhấn Reset cho điểm **0** trên HUD. Nếu không Save sau Reset, điểm lưu vẫn là 20 — đây là sự khác nhau có chủ đích giữa **runtime state** và **persistence**.
- Chuyển bàn phím sang nút UI chỉ thay **adapter nhập liệu**; chuyển uGUI sang TextMeshPro chỉ thay **view**; đổi sang InMemoryScoreStore chỉ thay **adapter dịch vụ và cách lắp ghép**.
- Unit test `CollectAndSave_UsesRulesWithoutUnityScene` chạy được mà không cần dựng Canvas hay Collider.
- Với coin được tái sử dụng từ pool, chính sách reset `_collected` phải rõ ràng; nếu không reset, coin có thể không hoạt động ở lần spawn sau.

**Câu hỏi tự kiểm tra:** Nếu nhà thiết kế yêu cầu “khi điểm đạt 100 thì mở cửa”, điều kiện `>= 100` thuộc domain/application hay ScoreHud? Nếu game dùng controller, vì sao luật tính điểm không cần biết `InputAction`? Nếu hệ thống cloud bị lỗi mạng, tầng nào nên phát hiện và biểu diễn tình huống để UI hiển thị thông báo?

## 14. Lỗi thiết kế thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Thay UI phải sửa mọi prefab coin | Coin trực tiếp giữ `Text` hoặc cập nhật HUD | Cho coin gọi use case; view theo dõi state/event |
| Unit test buộc chạy scene | Luật tính điểm trộn với `MonoBehaviour`, `Time`, physics | Tách thuật toán ra C# thuần; truyền giá trị cần thiết |
| Runtime bị `NullReferenceException` ngay khi Instantiate | `Awake` dùng dependency chỉ được bind sau khi tạo instance | Phân chia Awake/Bind/Initialize; dùng factory hoặc khởi tạo trước khi enable |
| HUD cập nhật lặp hoặc gọi vào view đã destroy | Event đăng ký lặp hoặc quên hủy khi gỡ scene | Gỡ subscription cũ trước Bind, hủy ở `OnDisable`/`OnDestroy` theo lifetime |
| Chuyển scene khiến điểm mất | State nằm trong component bị hủy cùng scene | Đưa session state sang scope sống qua scene hoặc capture/restore bằng dữ liệu thuần |
| Dự án có hàng chục `Manager.Instance` và khó test | Service Locator/Singleton ẩn dependency | Truyền dependency rõ ràng; chỉ dùng global cho phạm vi thực sự cần |
| Đổi save backend gây sửa hàng loạt use case | Gọi API lưu trực tiếp trong domain/application | Dùng port như `IScoreStore` và adapter triển khai |
| UI gây thay đổi điểm sai quy tắc | View thao tác trực tiếp field mutable của model | Chỉ cung cấp read model cho UI, command qua application |
| Script tạo GC/giật frame sau khi phân lớp | Tạo object, closure, string hoặc IO mỗi frame | Profile trước khi tối ưu; cache phù hợp, không Save mỗi Update |
| Tests pass nhưng coin không nhặt được | Thiếu setup Collider2D/Rigidbody2D/Tag hoặc dependency của prefab | Bổ sung PlayMode integration test, kiểm tra scene setup |

## 15. Ghi nhớ

Nguyên tắc cốt lõi là **luật chơi không được phụ thuộc cách người chơi nhập lệnh, cách game hiển thị kết quả hoặc cách dữ liệu được lưu**. `MonoBehaviour` vẫn quan trọng để tích hợp `GameObject`, prefab, scene, vòng đời, UI, vật lý và âm thanh; nó là **adapter** tới engine, không bắt buộc là nơi chứa mọi phép tính và quy tắc.

Một kiến trúc Unity dễ bảo trì có luồng rõ: **Input/Physics → Application → Domain → thông báo state → View**, với **Service Adapter** ở ranh giới lưu trữ/network, và **Composition Root** kết nối các phần. Dựa trên nhu cầu thực của dự án, chỉ tách những dependency đang làm thay đổi khó hoặc kiểm thử đắt đỏ.

### Tài liệu tra cứu thêm

- Unity Manual — [MonoBehaviour](https://docs.unity3d.com/Manual/class-MonoBehaviour.html), vòng đời callback và tổ chức component.
- Unity Manual — [Assembly definitions](https://docs.unity3d.com/Manual/assembly-definitions-intro.html), quản lý reference giữa các phần code.
- Unity Test Framework — [Test Framework package](https://docs.unity3d.com/Packages/com.unity.test-framework@latest), EditMode/PlayMode tests.
- Unity Scripting API — [PlayerPrefs](https://docs.unity3d.com/ScriptReference/PlayerPrefs.html), lưu giá trị đơn giản.
- Unity Scripting API — [MonoBehaviour.OnTriggerEnter2D](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnTriggerEnter2D.html), tương tác vật lý 2D.
- Microsoft Learn — [Interfaces (C#)](https://learn.microsoft.com/dotnet/csharp/fundamentals/types/interfaces), [Events (C#)](https://learn.microsoft.com/dotnet/csharp/events-overview).
