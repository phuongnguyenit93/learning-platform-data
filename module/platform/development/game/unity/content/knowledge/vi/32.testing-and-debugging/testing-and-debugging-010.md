# Xây dựng smoke test cho vòng chơi, chuyển scene và lưu dữ liệu trong Unity

Game chạy tốt trong Scene `Arena` chưa chắc hoạt động khi người chơi bấm **New Game → nhặt vật phẩm → mở cổng → lưu checkpoint → chuyển sang màn kết quả → Continue**. Có thể UI vẫn phản hồi nhưng nút Continue nạp sai Scene, trạng thái cổng mất sau khi chuyển Scene hoặc thao tác save trả thành công trong khi file không thể đọc lại. Những lỗi này nằm **ở đường nối giữa các hệ thống**, khó phát hiện chỉ bằng unit test cho từng class.

Bài thuộc chương **Kiểm thử và gỡ lỗi** của module **GAME_UNITY**, nơi Scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tải tài nguyên và đo hiệu năng trên thiết bị đích phối hợp thành một vòng chơi hoàn chỉnh. Ta xây một **smoke test có thể chạy lặp lại** cho đường đi tối thiểu của người chơi, tự động hóa bằng Unity Test Framework và bổ sung bước nghiệm thu trên Player build. Ví dụ sử dụng ba Scene mẫu và dữ liệu save rất nhỏ; mục đích là hiểu cách kiểm thử, không xây lại toàn bộ hệ save production.

## 1. Smoke test là gì và nên kiểm tra đến đâu?

**Smoke test** là bộ phép thử **ngắn, ưu tiên đường đi quan trọng**, trả lời câu hỏi: *“Bản build hiện tại có đủ hoạt động để tiếp tục kiểm thử sâu hơn không?”* Nó thường chạy sau thay đổi tích hợp, trước khi tester dành thời gian cho regression, performance hoặc exploratory testing.

| Loại kiểm thử | Mục tiêu | Ví dụ với game Unity |
| --- | --- | --- |
| **Unit / EditMode** | Một quy tắc nhỏ hoạt động đúng, độc lập Scene. | JSON round-trip của `SmokeSaveData`; validate HP. |
| **Integration / PlayMode** | Nhiều đối tượng/hệ thống phối hợp trong Unity runtime. | Nhặt xu, mở cổng, save rồi load Scene và khôi phục. |
| **Smoke** | Vài luồng đại diện phải chạy được sau một thay đổi. | Khởi động → chơi → checkpoint → Results → Continue. |
| **Regression** | Các chức năng đã có không bị hỏng ở nhiều trường hợp. | Tất cả nhiệm vụ, nâng cấp, nhiều loại save và mọi cổng. |
| **Performance / soak** | Tốc độ khung hình, bộ nhớ, tải lâu và ổn định dài hạn. | 30 phút chạy trên điện thoại cấu hình thấp. |

Smoke test **không thay thế regression**. Một smoke test pass không chứng minh tất cả gameplay không có lỗi; nó chỉ nói **những đường đi và điều kiện đã định nghĩa** còn hoạt động.

### 1.1. Bốn thuộc tính của một smoke test tốt

1. **Nhanh và ổn định:** đủ ngắn để chạy mỗi build, không phụ thuộc người điều khiển ngẫu nhiên.
2. **Có oracle rõ ràng:** mỗi bước có điều kiện PASS/FAIL quan sát được, không chỉ “có vẻ đúng”.
3. **Độc lập và dọn dẹp:** không đọc, xóa hoặc ghi đè save thật; không rò GameObject hoặc Scene giữa các bài test.
4. **Có dấu vết:** khi fail, biết **bước nào, Scene nào, save slot nào** và log cụ thể; không chỉ báo “Assert failed”.

## 2. Chốt luồng vàng và điều kiện nghiệm thu

Trong ví dụ **ForestRunner**, người chơi đi qua các Scene:

~~~text
Smoke_Boot
   |
   | Khởi tạo SmokeGameSession duy nhất
   v
Smoke_Arena
   |
   | Nhặt một đồng xu: coins 0 → 1
   | Mở cổng: gateOpen false → true
   | Save checkpoint ra slot dành riêng cho test
   v
Smoke_Results
   |
   | Hiển thị coins = 1
   | Đặt lại state trong RAM để mô phỏng mất session
   | Đọc checkpoint từ ổ đĩa
   | Continue
   v
Smoke_Arena
   |
   | coins = 1
   | gateOpen = true
   | HP và levelId đúng
   v
PASS
~~~

**Bộ dữ kiện cố định:** level ID `smoke-arena`, HP ban đầu **100**, coins ban đầu **0**, cổng ban đầu **đóng**; nhặt một xu làm coins thành **1** và cho phép mở cổng. Không tiêu xu khi mở. Save cần giữ `version = 1`, `levelId`, `hp`, `coins` và `gateOpen`. Đây là **dữ kiện bài học**, không phải giả định về game thật.

| Bước | Hành động | Assertion bắt buộc |
| --- | --- | --- |
| S0 | Mở `Smoke_Boot` | Chỉ một `SmokeGameSession` đang active. |
| S1 | Vào `Smoke_Arena` | Active Scene đúng, HP=100, coins=0, cổng đóng. |
| S2 | Nhặt xu bằng handler gameplay | coins=1, không tăng hai lần từ một lần nhặt. |
| S3 | Mở cổng | `gateOpen=true` và hình ảnh/collider cổng được cập nhật. |
| S4 | Save checkpoint | Hàm báo thành công, **file thật tồn tại và đọc lại được**. |
| S5 | Chuyển `Smoke_Results` | Active Scene đúng, tóm tắt hiện coins=1. |
| S6 | Xóa state RAM rồi restore | Dữ liệu load hợp lệ; coins/HP/cổng được phục hồi. |
| S7 | Continue quay về Arena | Scene đúng và state được áp lên các GameObject mới. |
| S8 | Cleanup | Test slot và session tạm không còn rò sang test tiếp theo. |

Với S3, không chỉ kiểm tra biến bool nếu game thật dùng cổng có Collider: **hình hiển thị, cản đường, NavMesh/AI và animation** phải nhất quán. Code mẫu bên dưới kiểm cả biến và **visual**, còn collider/AI được đưa vào bước kiểm thử gameplay bổ sung.

### 2.1. Những trường hợp lỗi cần có trong smoke suite

Ngoài **happy path**, ưu tiên ít nhất một negative path:

- File chưa tồn tại: `TryLoad` trả lỗi rõ; không tự tạo dữ liệu “đã save” rồi báo thành công.
- File JSON hỏng: không crash, **không ghi đè state hiện tại bằng dữ liệu đọc dở**.
- Save có `version` không hỗ trợ: báo cần migration/chặn load; không tiếp tục vô điều kiện.
- Scene name không được đưa vào build hoặc sai catalog: test fail ở bước chuyển Scene.
- Người chơi tiếp tục sau khi thay Scene: không mất listener/camera/session hoặc tạo hai session cùng hoạt động.

Đừng mở rộng smoke suite thành kiểm hết hàng trăm item. Hãy dùng **một đường đi vàng** và **một vài failure mode ảnh hưởng toàn bộ quy trình**; còn những biến thể nội dung thuộc regression.

## 3. Tổ chức fixture Scene và ranh giới trách nhiệm

Tạo đúng ba Scene mẫu trong một **project/nhánh học tập** và đưa chúng vào **Build Settings/Build Profiles** được dùng để chạy test:

| Scene | Thành phần bắt buộc | Công việc |
| --- | --- | --- |
| `Smoke_Boot` | Một GameObject gắn `SmokeGameSession` | Khởi tạo session duy nhất, tồn tại qua chuyển Scene bằng `DontDestroyOnLoad`. |
| `Smoke_Arena` | `SmokeArenaController`, Player/camera, Coin, GateClosedVisual, GateOpenVisual | Cung cấp handler nhặt xu/mở cổng/save/chuyển Scene, cập nhật visual sau load. |
| `Smoke_Results` | `SmokeResultsView`, UI tóm tắt và nút Continue | Đọc coins hiện tại, chuyển lại Arena qua handler thật. |

**Test code không nên tự tạo một “giả game” khác với logic sản phẩm.** Các handler được UnityEvent, trigger hoặc Input System gọi trong gameplay cũng phải là handler mà test gọi. Nếu game thật dùng scene service khác, thay lớp demo bằng adapter nhỏ vào hệ production thay vì duy trì hai bộ luật nhận coin/mở cổng.

### 3.1. Sơ đồ kiến trúc

~~~text
UI/Button/Trigger
       |
       v
SmokeArenaController  ---->  SmokeGameSession (DontDestroyOnLoad)
       |                              |
       |                              +-- SmokeSaveData (DTO)
       |                              |
       v                              +-- SmokeSaveCodec
SceneManager                            |
       |                              +-- SmokeFileStore (slot riêng)
       v
SmokeResultsView  -------------------> SmokeGameSession

SmokeLoopPlayModeTests
       ├── Gọi cùng handler gameplay
       ├── Xác nhận SceneManager active Scene
       ├── Kiểm file và reload DTO thật
       └── Xóa test slot trong TearDown
~~~

### 3.2. Ổn định dữ liệu đầu vào

- Tắt random spawn hoặc **cố định seed** trong test fixture nếu gameplay dùng random.
- Chọn camera, vị trí Player, Enemy và trạng thái cổng **xác định**.
- Không để test phụ thuộc audio, tween, FPS hoặc thời gian thực không cần thiết.
- Hệ thống quan trọng báo **ready** sau khi Scene load; tránh `WaitForSeconds(2)` như một cách chữa lỗi race.
- Với thứ tự `Awake/OnEnable/Start`, đừng dựa vào thứ tự tự nhiên giữa hai GameObject nếu không có giao thức khởi tạo rõ.

## 4. Save data độc lập và luật kiểm tra

Tạo `SmokeSaveData.cs` trong mã runtime (không nằm trong `Editor`). Các lớp dữ liệu không chứa `GameObject`, `Transform`, `MonoBehaviour` hay object reference của Scene.

~~~csharp
using System;
using UnityEngine;

[Serializable]
public sealed class SmokeSaveData
{
    public int version = 1;
    public string levelId = "smoke-arena";
    public int hp = 100;
    public int coins = 0;
    public bool gateOpen = false;
}

public static class SmokeSaveCodec
{
    public const int SupportedVersion = 1;
    public const string SupportedLevel = "smoke-arena";

    public static bool TryValidate(
        SmokeSaveData value, out string error)
    {
        if (value == null)
        {
            error = "Không có dữ liệu save.";
            return false;
        }

        if (value.version != SupportedVersion)
        {
            error = "Không hỗ trợ save version=" + value.version;
            return false;
        }

        if (value.levelId != SupportedLevel)
        {
            error = "Level ID không hợp lệ: " + value.levelId;
            return false;
        }

        if (value.hp < 0 || value.hp > 100 ||
            value.coins < 0 || value.coins > 9999)
        {
            error = "HP hoặc coins ngoài giới hạn.";
            return false;
        }

        if (value.gateOpen && value.coins < 1)
        {
            error = "Cổng mở khi chưa nhặt xu.";
            return false;
        }

        error = null;
        return true;
    }

    public static string ToJson(SmokeSaveData value)
    {
        if (!TryValidate(value, out string error))
            throw new ArgumentException(error);

        return JsonUtility.ToJson(value, prettyPrint: true);
    }

    public static bool TryFromJson(
        string json, out SmokeSaveData value, out string error)
    {
        value = null;
        if (string.IsNullOrWhiteSpace(json))
        {
            error = "JSON rỗng.";
            return false;
        }

        try
        {
            SmokeSaveData candidate =
                JsonUtility.FromJson<SmokeSaveData>(json);

            if (!TryValidate(candidate, out error))
                return false;

            value = candidate;
            error = null;
            return true;
        }
        catch (Exception e)
        {
            error = "Không parse được JSON: " + e.Message;
            return false;
        }
    }
}
~~~

**Ý nghĩa:** DTO chứa **giá trị có thể sống qua một lần khởi động mới**. `JsonUtility` ở ví dụ này phù hợp vì các trường đều là primitive, string và bool; nó không tự serialize mọi Dictionary, polymorphism hoặc tham chiếu scene runtime. Khi thay luật game, phải nâng `version` và làm migration đúng; **không âm thầm giải thích dữ liệu version mới bằng model cũ**.

Kết quả JSON minh họa sau khi nhặt xu và mở cổng:

~~~json
{
  "version": 1,
  "levelId": "smoke-arena",
  "hp": 100,
  "coins": 1,
  "gateOpen": true
}
~~~

## 5. Kho lưu file có thể dùng slot riêng cho smoke test

Nếu test sử dụng `slot-0.json` của người chơi, một lần chạy CI trên máy chung hoặc một lượt PlayMode có thể ghi đè tiến trình thật. Hãy cho storage nhận **đường dẫn được cấp riêng** (dependency/configuration), và đặt tên test slot có prefix rõ ràng.

Tạo `SmokeFileStore.cs` cho mẫu local filesystem:

~~~csharp
using System;
using System.IO;
using System.Text;

public static class SmokeFileStore
{
    public static bool TryWrite(
        string path, SmokeSaveData value, out string error)
    {
        if (!SmokeSaveCodec.TryValidate(value, out error))
            return false;

        try
        {
            string folder = Path.GetDirectoryName(path);
            Directory.CreateDirectory(folder);

            string temp = path + ".tmp";
            string backup = path + ".bak";
            File.WriteAllText(
                temp, SmokeSaveCodec.ToJson(value),
                new UTF8Encoding(false));

            if (File.Exists(path))
            {
                // File.Replace phụ thuộc khả năng filesystem/target.
                File.Replace(temp, path, backup);
            }
            else
            {
                File.Move(temp, path);
            }

            error = null;
            return true;
        }
        catch (Exception e)
        {
            error = "Không ghi được save: " + e.Message;
            return false;
        }
    }

    public static bool TryRead(
        string path, out SmokeSaveData value, out string error)
    {
        value = null;
        try
        {
            if (!File.Exists(path))
            {
                error = "Chưa tồn tại file save.";
                return false;
            }

            string json = File.ReadAllText(path, Encoding.UTF8);
            return SmokeSaveCodec.TryFromJson(
                json, out value, out error);
        }
        catch (Exception e)
        {
            error = "Không đọc được save: " + e.Message;
            return false;
        }
    }
}
~~~

**Giới hạn quan trọng:**

- `File.Replace` không được hỗ trợ đồng nhất trên mọi hệ file và nền tảng (đặc biệt sandbox/WebGL/mobile theo SDK); test trên Player build mục tiêu. Không “sửa” lỗi bằng cách xóa file chính trước khi move file mới nếu chưa có chiến lược an toàn mất điện.
- File tạm và backup **giảm rủi ro**, nhưng không chứng minh mọi dạng crash/power loss đều an toàn. Cần test recovery và backend production riêng.
- `TryRead` chỉ giao ra dữ liệu sau khi parse và validate thành công. Một tệp JSON hỏng không được làm state runtime chuyển sang trạng thái nửa vời.
- Ví dụ là **local save nhỏ**. Game thực có cloud sync, nhiều slot hoặc filesystem riêng cần dùng **chính backend lưu trữ của sản phẩm** trong smoke test, không chỉ thử một lớp thay thế và tuyên bố tính năng production đã PASS.

### 5.1. Tên slot riêng và cleanup

Với PlayMode test, tạo tên có dạng `smoke-test-<GUID>.json` trong `Application.persistentDataPath`. Chỉ dọn đúng file `.json`, `.tmp`, `.bak` **mang tên do test tạo**; không gọi `Directory.Delete(Application.persistentDataPath, true)` và không xóa save mặc định của người chơi. Ở CI, thu thập log trước khi cleanup nếu test fail.

## 6. Session sống qua Scene nhưng không làm rò trạng thái giữa các test

Tạo `SmokeGameSession.cs` trong runtime assembly. GameObject chứa component này chỉ xuất hiện một lần ở `Smoke_Boot`; `DontDestroyOnLoad` giữ nó trong các Scene tiếp theo.

~~~csharp
using System;
using System.IO;
using UnityEngine;

public sealed class SmokeGameSession : MonoBehaviour
{
    public static SmokeGameSession Instance { get; private set; }

    private SmokeSaveData state = new SmokeSaveData();
    private string slotFileName = "slot-0.json";

    public int Hp => state.hp;
    public int Coins => state.coins;
    public bool GateOpen => state.gateOpen;

    public string SavePath => Path.Combine(
        Application.persistentDataPath, slotFileName);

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

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    public void ResetInMemory()
    {
        state = new SmokeSaveData();
    }

    public void PickUpCoin()
    {
        state.coins = Mathf.Min(state.coins + 1, 9999);
    }

    public bool TryOpenGate()
    {
        if (state.coins < 1)
            return false;

        state.gateOpen = true;
        return true;
    }

    public bool SaveCheckpoint(out string error)
    {
        return SmokeFileStore.TryWrite(
            SavePath, state, out error);
    }

    public bool RestoreCheckpoint(out string error)
    {
        if (!SmokeFileStore.TryRead(
                SavePath, out SmokeSaveData restored, out error))
        {
            // Failure: state hiện tại không được thay đổi.
            return false;
        }

        state = restored;
        return true;
    }

    // Chỉ dành cho fixture test; không đưa ra UI người chơi.
    public void UseIsolatedTestSlot(string fileName)
    {
        if (string.IsNullOrWhiteSpace(fileName) ||
            !fileName.StartsWith(
                "smoke-test-", StringComparison.Ordinal) ||
            !fileName.EndsWith(
                ".json", StringComparison.OrdinalIgnoreCase) ||
            Path.GetFileName(fileName) != fileName)
        {
            throw new ArgumentException(
                "Tên test slot không hợp lệ.", nameof(fileName));
        }

        slotFileName = fileName;
        ResetInMemory();
    }
}
~~~

**Trách nhiệm của session:** giữ một state nhỏ xuyên Scene, thu nhận hành động gameplay, giao dữ liệu cho store và cập nhật state **chỉ khi load thành công**. Nó không trực tiếp điều khiển Camera, Player prefab, Scene object, HUD hoặc Audio. Khi thay vào game thật, trích dữ liệu từ service gameplay đang là **nguồn sự thật**; không giữ thêm một biến HP/coins độc lập chỉ để test.

Điểm hạn chế của ví dụ: `ResetInMemory()` chỉ **giả lập mất dữ liệu RAM trong cùng một process**, không tương đương tắt app rồi mở lại. Một lần **cold restart** phải được kiểm riêng trên Player build. Test slot được cấu hình qua code có thể xuất hiện trên build demo; production nên đặt cơ chế test injection vào test-only assembly/bootstrap hoặc loại bỏ entrypoint debug khỏi bản phát hành.

## 7. Handler gameplay thật: nhặt xu, mở cổng và đổi Scene

Tạo `SmokeArenaController.cs` gắn lên GameObject `ArenaRoot`. Đặt hai GameObject visual cổng vào Inspector. Nút `Save` và `Results` gọi các phương thức công khai; nếu game dùng trigger/Interact, chúng cũng gọi **chính những handler này**.

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SmokeArenaController : MonoBehaviour
{
    [SerializeField] private GameObject gateClosedVisual;
    [SerializeField] private GameObject gateOpenVisual;

    public bool IsGateVisuallyOpen =>
        gateOpenVisual != null && gateOpenVisual.activeSelf;

    private void Start()
    {
        RefreshGateVisual();
    }

    public void PickUpCoin()
    {
        if (SmokeGameSession.Instance == null)
        {
            Debug.LogError("Chưa có SmokeGameSession.", this);
            return;
        }

        SmokeGameSession.Instance.PickUpCoin();
    }

    public bool TryOpenGate()
    {
        var session = SmokeGameSession.Instance;
        if (session == null)
        {
            Debug.LogError("Chưa có SmokeGameSession.", this);
            return false;
        }

        bool opened = session.TryOpenGate();
        RefreshGateVisual();
        return opened;
    }

    public void RefreshGateVisual()
    {
        bool isOpen = SmokeGameSession.Instance != null &&
            SmokeGameSession.Instance.GateOpen;

        if (gateClosedVisual != null)
            gateClosedVisual.SetActive(!isOpen);

        if (gateOpenVisual != null)
            gateOpenVisual.SetActive(isOpen);
    }

    public bool SaveCheckpoint(out string error)
    {
        if (SmokeGameSession.Instance == null)
        {
            error = "Thiếu session.";
            return false;
        }

        return SmokeGameSession.Instance.SaveCheckpoint(out error);
    }

    public void SaveFromUi()
    {
        if (!SaveCheckpoint(out string error))
            Debug.LogError("Save lỗi: " + error, this);
    }

    public void GoToResults()
    {
        SceneManager.LoadScene(
            "Smoke_Results", LoadSceneMode.Single);
    }
}
~~~

Một đồng xu trong Scene được gắn `SmokeCoinPickup.cs`, Collider đặt `Is Trigger` và Player có tag `Player`. Để `OnTriggerEnter` hoạt động với Physics 3D, cần cấu hình Collider/Rigidbody phù hợp ở các đối tượng va chạm; với game 2D đổi sang `OnTriggerEnter2D(Collider2D)` và Physics2D.

~~~csharp
using UnityEngine;

public sealed class SmokeCoinPickup : MonoBehaviour
{
    [SerializeField] private SmokeArenaController arena;
    private bool consumed;

    private void Start()
    {
        // Một xu duy nhất trong fixture: nếu đã nhặt,
        // lần load lại Arena không tái sinh xu.
        if (SmokeGameSession.Instance != null &&
            SmokeGameSession.Instance.Coins > 0)
        {
            consumed = true;
            gameObject.SetActive(false);
        }
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        PickupOnce();
    }

    public void PickupOnce()
    {
        if (consumed || arena == null)
            return;

        consumed = true;
        arena.PickUpCoin();
        gameObject.SetActive(false);
    }
}
~~~

**Vì sao có `consumed`?** Trigger hoặc người chơi có thể chạm nhiều Collider; một đồng xu **không được cộng hai lần**. Trong test tự động, gọi `PickupOnce()` hai lần để kiểm tính idempotent của chính handler, rồi xác minh coins vẫn bằng 1. Nhưng điều đó **chưa chứng minh Physics event/Player tag** được cấu hình đúng — cần bước PlayMode thao tác thật hoặc test va chạm riêng.

**Giới hạn gameplay:** demo dùng `Coins > 0` để coi đồng xu duy nhất đã nhặt. Game thật có nhiều xu phải lưu **stable coin IDs** hoặc collected set riêng, không suy ra tất cả vật phẩm đã nhặt chỉ từ tổng số coin. Cổng mẫu mới đổi visual; production phải đồng bộ Collider, NavMesh obstacle và các hệ phụ trợ nếu cửa có va chạm.

### 7.1. Scene kết quả sử dụng state, không giữ reference tới Arena cũ

Gắn `SmokeResultsView.cs` vào `ResultsRoot` ở `Smoke_Results`, kéo nhãn TextMeshPro vào `coinsLabel`. Component đọc state hiện tại và cung cấp nút Continue.

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SmokeResultsView : MonoBehaviour
{
    [SerializeField] private TMP_Text coinsLabel;

    public int CoinsShown { get; private set; }
    public string LabelShown =>
        coinsLabel != null ? coinsLabel.text : "";

    private void Start()
    {
        var session = SmokeGameSession.Instance;
        if (session == null)
        {
            Debug.LogError("Thiếu session cho Results.", this);
            return;
        }

        CoinsShown = session.Coins;
        if (coinsLabel != null)
            coinsLabel.text = "Coins: " + CoinsShown;
    }

    public void ContinueToArena()
    {
        SceneManager.LoadScene(
            "Smoke_Arena", LoadSceneMode.Single);
    }
}
~~~

Nên phân biệt hai nút: **Continue** từ Results (dùng state trong session vừa có/đã restore) và **Load Game** từ menu khởi động (đọc slot trước khi mở Arena). Ví dụ PlayMode dưới đây kiểm cả Scene flow và restore nhưng chưa dựng toàn bộ menu/camera rig của sản phẩm. Các đường đi khác vẫn phải có smoke case tương ứng khi quan trọng.

## 8. PlayMode smoke test: chạy luồng có dữ liệu và kiểm tra thật

Tạo test trong **PlayMode Test Assembly** dùng Unity Test Framework/NUnit. Các Scene tên đúng như ví dụ phải nằm trong **Scenes in Build / Build Profiles** cho môi trường chạy test, nếu không `SceneManager.LoadSceneAsync` hoặc `LoadScene` sẽ thất bại. Trước khi chạy, kiểm tra `Smoke_Boot` có session, `Smoke_Arena` có một đồng xu và hai visual cổng, `Smoke_Results` có TMP label.

Tạo file `SmokeLoopPlayModeTests.cs`:

~~~csharp
using System;
using System.Collections;
using System.IO;
using System.Text;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class SmokeLoopPlayModeTests
{
    private string testSlotPath;

    [UnityTest]
    [Timeout(30000)]
    public IEnumerator GoldenPath_Save_Results_Restore_Arena()
    {
        yield return OpenScene("Smoke_Boot");

        var session = SmokeGameSession.Instance;
        Assert.IsNotNull(session, "S0: Boot thiếu session.");

        string slotName = "smoke-test-" +
            Guid.NewGuid().ToString("N") + ".json";

        session.UseIsolatedTestSlot(slotName);
        testSlotPath = session.SavePath;

        yield return OpenScene("Smoke_Arena");
        Assert.AreEqual("Smoke_Arena",
            SceneManager.GetActiveScene().name);

        // Với Unity version mới có thể thay FindObjectOfType
        // bằng FindFirstObjectByType.
        var arena = UnityEngine.Object
            .FindObjectOfType<SmokeArenaController>();
        var coin = UnityEngine.Object
            .FindObjectOfType<SmokeCoinPickup>();

        Assert.IsNotNull(arena, "S1: Thiếu Arena controller.");
        Assert.IsNotNull(coin, "S1: Thiếu Coin component.");
        Assert.AreEqual(100, session.Hp);
        Assert.AreEqual(0, session.Coins);
        Assert.IsFalse(arena.IsGateVisuallyOpen);

        coin.PickupOnce();
        coin.PickupOnce(); // Không được cộng xu lần hai.
        Assert.AreEqual(1, session.Coins, "S2: coins sai.");

        Assert.IsTrue(arena.TryOpenGate(), "S3: Không mở cổng.");
        Assert.IsTrue(session.GateOpen);
        Assert.IsTrue(arena.IsGateVisuallyOpen);

        Assert.IsTrue(
            arena.SaveCheckpoint(out string saveError),
            "S4: Save thất bại: " + saveError);
        Assert.IsTrue(File.Exists(testSlotPath));
        Assert.IsTrue(SmokeFileStore.TryRead(
            testSlotPath, out SmokeSaveData saved,
            out string readError), readError);
        Assert.AreEqual(1, saved.coins);
        Assert.IsTrue(saved.gateOpen);

        arena.GoToResults();
        yield return WaitForActiveScene("Smoke_Results");

        var results = UnityEngine.Object
            .FindObjectOfType<SmokeResultsView>();
        Assert.IsNotNull(results, "S5: Thiếu Results view.");
        Assert.AreEqual(1, results.CoinsShown);
        Assert.AreEqual("Coins: 1", results.LabelShown);

        // Giả lập session mất state, KHÔNG phải app restart.
        session.ResetInMemory();
        Assert.AreEqual(0, session.Coins);
        Assert.IsFalse(session.GateOpen);

        Assert.IsTrue(
            session.RestoreCheckpoint(out string loadError),
            "S6: Restore thất bại: " + loadError);
        Assert.AreEqual(1, session.Coins);
        Assert.AreEqual(100, session.Hp);
        Assert.IsTrue(session.GateOpen);

        results.ContinueToArena();
        yield return WaitForActiveScene("Smoke_Arena");

        var reopenedArena = UnityEngine.Object
            .FindObjectOfType<SmokeArenaController>();
        Assert.IsNotNull(reopenedArena);
        Assert.IsTrue(reopenedArena.IsGateVisuallyOpen);
        Assert.AreEqual(1, session.Coins);

        // Scene đã thay đổi nhưng session vẫn là instance cũ.
        Assert.AreSame(session, SmokeGameSession.Instance);
    }

    [UnityTest]
    public IEnumerator CorruptJson_DoesNotReplaceLiveState()
    {
        yield return OpenScene("Smoke_Boot");
        var session = SmokeGameSession.Instance;
        Assert.IsNotNull(session);

        string slotName = "smoke-test-" +
            Guid.NewGuid().ToString("N") + ".json";

        session.UseIsolatedTestSlot(slotName);
        testSlotPath = session.SavePath;
        session.PickUpCoin();

        // Chỉ cố ý phá file test riêng, KHÔNG sửa save thật.
        File.WriteAllText(
            testSlotPath, "{ invalid json", Encoding.UTF8);

        bool loaded = session.RestoreCheckpoint(out string error);
        Assert.IsFalse(loaded);
        Assert.IsFalse(string.IsNullOrEmpty(error));
        Assert.AreEqual(1, session.Coins,
            "State bị thay đổi dù restore thất bại.");
    }

    [UnityTearDown]
    public IEnumerator Cleanup()
    {
        if (SmokeGameSession.Instance != null)
        {
            UnityEngine.Object.Destroy(
                SmokeGameSession.Instance.gameObject);
        }

        yield return null; // Đợi Destroy hoàn tất.

        // Chỉ xóa file mà CHÍNH test này tạo.
        if (string.IsNullOrEmpty(testSlotPath))
            yield break;

        string name = Path.GetFileName(testSlotPath);
        if (!name.StartsWith(
                "smoke-test-", StringComparison.Ordinal))
        {
            Assert.Fail("Không được xóa slot không phải test.");
        }

        foreach (string path in new[]
        {
            testSlotPath, testSlotPath + ".tmp",
            testSlotPath + ".bak"
        })
        {
            if (File.Exists(path))
                File.Delete(path);
        }
    }

    private static IEnumerator OpenScene(string name)
    {
        AsyncOperation op =
            SceneManager.LoadSceneAsync(name, LoadSceneMode.Single);
        Assert.IsNotNull(op, "Không thể bắt đầu load: " + name);

        while (!op.isDone)
            yield return null;

        yield return null; // Cho các Start() đầu Scene chạy.
    }

    private static IEnumerator WaitForActiveScene(string name)
    {
        float deadline = Time.realtimeSinceStartup + 10f;

        while (SceneManager.GetActiveScene().name != name)
        {
            if (Time.realtimeSinceStartup > deadline)
                Assert.Fail("Timeout chuyển đến Scene: " + name);

            yield return null;
        }

        yield return null;
    }
}
~~~

**Ba lưu ý về automation:**

1. Test **gọi handler gameplay thực** (`PickupOnce`, `TryOpenGate`, `GoToResults`, `ContinueToArena`), không chỉ gán thẳng `session.GateOpen` rồi assert chính nó. Tuy nhiên việc gọi handler trực tiếp **chưa xác nhận input/touch hoặc Collider trigger vật lý thực sự hoạt động**; cần test bổ sung trên Player.
2. `Smoke_Results` và `Smoke_Arena` phải có mọi reference Inspector đúng; ở Scene thực, label/text, animation, cổng Collider và camera còn các nghĩa vụ kiểm thử riêng.
3. `Timeout(30000)` và vòng `WaitForActiveScene` tránh test chạy vô hạn khi Scene không load, nhưng CI máy yếu có thể cần giới hạn đã hiệu chỉnh. **Đừng bỏ timeout** hoặc thay bằng chờ một số giây cố định khi có tín hiệu readiness tốt hơn.

Trong dự án có nhiều PlayMode test, mỗi test cần **slot và session riêng**. Nếu một test fail giữa đường, `[UnityTearDown]` vẫn là nơi cố gắng cleanup; khi quá trình Editor bị kill/crash, file test có thể còn. Có thể có bước dọn các file `smoke-test-` **chỉ trong sandbox CI đã được cấp riêng**, sau khi giữ log và biết chính xác thư mục, không dọn toàn bộ `persistentDataPath` trên máy người dùng.

## 9. EditMode tests: phát hiện lỗi dữ liệu trước khi vào Scene

Các hàm validate, serialize và parse JSON là lớp tương đối độc lập với Scene; kiểm chúng bằng EditMode để có phản hồi nhanh trước khi chạy PlayMode lâu hơn. Tạo `SmokeSaveCodecTests.cs` trong **EditMode Test Assembly** có reference đến runtime assembly:

~~~csharp
using NUnit.Framework;

public sealed class SmokeSaveCodecTests
{
    [Test]
    public void RoundTrip_KeepsCheckpointFields()
    {
        var before = new SmokeSaveData
        {
            version = 1,
            levelId = "smoke-arena",
            hp = 80,
            coins = 1,
            gateOpen = true
        };

        string json = SmokeSaveCodec.ToJson(before);

        Assert.IsTrue(SmokeSaveCodec.TryFromJson(
            json, out SmokeSaveData after, out string error),
            error);

        Assert.AreEqual(1, after.version);
        Assert.AreEqual("smoke-arena", after.levelId);
        Assert.AreEqual(80, after.hp);
        Assert.AreEqual(1, after.coins);
        Assert.IsTrue(after.gateOpen);
    }

    [Test]
    public void InvalidVersion_IsRejected()
    {
        string json =
            "{\"version\":5,\"levelId\":\"smoke-arena\"," +
            "\"hp\":100,\"coins\":0,\"gateOpen\":false}";

        Assert.IsFalse(SmokeSaveCodec.TryFromJson(
            json, out _, out string error));
        StringAssert.Contains("version", error);
    }

    [Test]
    public void OpenGateWithNoCoin_IsRejected()
    {
        var invalid = new SmokeSaveData
        {
            coins = 0,
            gateOpen = true
        };

        Assert.IsFalse(SmokeSaveCodec.TryValidate(
            invalid, out _));
    }

    [Test]
    public void MalformedJson_DoesNotReturnPartialData()
    {
        Assert.IsFalse(SmokeSaveCodec.TryFromJson(
            "{ broken json",
            out SmokeSaveData result, out string error));

        Assert.IsNull(result);
        Assert.IsFalse(string.IsNullOrEmpty(error));
    }

    [Test]
    public void HealthOutsideRange_IsRejected()
    {
        var data = new SmokeSaveData { hp = -5 };
        Assert.IsFalse(
            SmokeSaveCodec.TryValidate(data, out _));
    }
}
~~~

Các test này chứng minh **hợp đồng dữ liệu v1**, không chứng minh file commit an toàn khi mất điện, đúng Scene sau khi load hay UI được render. Một kiểm thử tốt phải có **đúng cấp độ**: đừng dùng một test `ToJson → FromJson` thay cho PlayMode test thực sự đi qua `SceneManager`.

### 9.1. Mở rộng ca lỗi có ranh giới rõ

- **Save chưa tồn tại:** dùng một tên `smoke-test-<GUID>.json` chưa được tạo; `TryRead` phải báo false mà không sinh file mới.
- **File sai version:** viết bản dữ liệu v2 vào **test slot**, bảo đảm không được áp lên session v1.
- **Tải không thành công:** giữ state runtime trước khi thử restore và assert nó **không bị thay đổi**.
- **Đọc tệp backup:** nếu product storage có chính sách phục hồi `.bak`, test riêng đường hợp lệ và đường cả hai file hỏng.
- **Save hai lần:** nếu product có autosave, kiểm rằng lần thứ hai không bỏ mất dữ liệu hợp lệ hoặc tự báo thành công khi flush chưa xong.

Với lưu bất đồng bộ, test không nên giả định `SaveAsync()` vừa được gọi là đã ghi xong. Hãy đợi **kết quả thật** của task/callback, xác minh không còn thao tác ghi đang diễn ra trước khi đọc và kết thúc test.

## 10. Chạy smoke suite trong CI

Một pipeline dễ hiểu sẽ tách kiểm tra nhanh, kiểm tra tích hợp và bản build:

~~~text
Checkout Unity project + .meta/package lock
                  |
                  v
Unity import / C# compile
                  |
                  v
EditMode tests: codec, validation
                  |
                  v
PlayMode smoke: Boot → Arena → Results → Arena
                  |
                  v
Build Player đúng target + build content (nếu có)
                  |
                  v
Device smoke: startup, touch/input, save, cold restart
                  |
                  v
Go / No-Go cho nhánh release
~~~

Trong runner Unity được cấu hình với Test Framework, lệnh tham khảo cho một lần chạy EditMode và một lần chạy PlayMode (thay placeholder thành đường dẫn thật của máy CI):

~~~powershell
& "<UnityEditorExecutable>" -batchmode -quit -projectPath "<UnityProject>" -runTests -testPlatform EditMode -testResults "<artifacts>/editmode.xml" -logFile "<artifacts>/editmode.log"

& "<UnityEditorExecutable>" -batchmode -quit -projectPath "<UnityProject>" -runTests -testPlatform PlayMode -testResults "<artifacts>/smoke-playmode.xml" -logFile "<artifacts>/smoke-playmode.log"
~~~

**Trên CI cần bảo đảm:** Unity Editor version và packages khớp repository; có license/quyền truy cập phù hợp; Scene fixtures được đưa vào Build Settings/Profiles; đường ghi XML/log tồn tại và có quyền ghi; runner kiểm tra **exit code, nội dung Test Results và tình trạng timeout**. Một test không được tìm thấy hoặc bước compile thất bại **không được báo thành công chỉ vì chưa có assertion nào fail**.

`-batchmode` cho phép chạy không tương tác. Chỉ dùng `-nographics` nếu các phép thử **thực sự không cần graphics backend**; các test kiểm material, frame rendering, GPU, screenshot hoặc một số UI/camera có thể không phù hợp với headless mode. Smoke build trên thiết bị vẫn cần môi trường thực hoặc farm thiết bị.

### 10.1. Những artifact nên giữ khi fail

| Artifact | Dùng để làm gì |
| --- | --- |
| `editmode.xml` / `smoke-playmode.xml` | Tên test, pass/fail, thời gian và thông báo. |
| `Editor.log`, CI `.log` | Lỗi compile, Scene load, exception và stack trace. |
| Player log | Lỗi chỉ xảy ra ở Android/iOS/desktop build. |
| Build revision, Unity version, target | Tái hiện đúng môi trường. |
| Screenshot/video có mã bước S0–S8 | Thấy UI che nút, Scene đen hoặc trạng thái cửa hiển thị sai. |
| Tóm tắt test slot/levelId/step | Phân biệt lỗi save và lỗi ánh xạ Scene. |

**Không đưa thông tin cá nhân, đường dẫn nhạy cảm hay nội dung save của người dùng thật vào artifact CI.** Dùng dữ liệu giả cho smoke suite và giới hạn quyền truy cập build logs khi cần.

### 10.2. Go/No-Go và môi trường chạy

Với smoke suite bắt buộc, một trong các trường hợp sau nên là **No-Go**: không mở được Scene, UI không thể đưa người chơi vào vòng chơi, thiếu checkpoint, không load lại được, state cổng/HP/tiền tệ sai, build crash khi vừa khởi động. Warning về hiệu năng nhỏ có thể chuyển sang vòng profiling, nhưng **lỗi save gây mất tiến trình** cần xử lý trước khi cho QA/release tiếp tục.

Không nên dùng `Assert.Ignore` để che một smoke test liên tục fail trên platform mục tiêu. Nếu tính năng không áp dụng cho platform đó, đánh dấu điều kiện skip rõ và có test riêng cho đường tương đương; nếu chưa sửa xong, ghi blocker cụ thể.

## 11. Kiểm tra trên Player build: những gì PlayMode chưa chứng minh

PlayMode tự động ở Editor chủ yếu xác nhận logic và Scene lifecycle trong môi trường Editor. Để phát hành, chạy **manual/automated device smoke** trên ít nhất thiết bị tối thiểu và một thiết bị đại diện của các nền tảng được hỗ trợ.

| Bước trên Player build | Cần quan sát |
| --- | --- |
| Mở app từ trạng thái chưa chạy | Vào menu không crash, scene/camera/audio/input đúng, không màn hình đen. |
| Bấm New Game | Đúng Scene Arena, nhân vật điều khiển được, trigger hoạt động. |
| Nhặt xu bằng touch/gamepad/keyboard thật | Số coin tăng đúng **một lần**, không mất UI hoặc âm thanh quan trọng. |
| Mở cổng, đi qua cổng | Visual, collider, animation, AI/navigation nhất quán. |
| Bấm Save | Chỉ báo thành công sau khi lưu thật; file/save backend hợp lệ. |
| Chuyển Results và Continue | Active Scene đúng, state của session không bị mất hoặc nhân đôi. |
| **Đóng hẳn app, mở lại, Load Game** | Trạng thái có thể phục hồi từ lưu trữ bền vững, không chỉ RAM cũ. |
| Chuyển nền/foreground ứng dụng | Không mất save đang ghi; đường suspend/resume có kiểm tra. |
| Chơi trên build IL2CPP/target thật | Không lỗi chỉ xuất hiện do stripping, đường dẫn lưu, filesystem hoặc backend. |

Đặc biệt, **`ResetInMemory` trong test không thay việc kill/relaunch Player**. Với game chạy trên thiết bị di động, việc đưa app ra background cũng không phải lúc nào tương đương đóng process; xác minh cold restart thực sự trong quy trình QA.

### 11.1. Khi game dùng Addressables hoặc Scene additive

Ví dụ trên dùng `SceneManager.LoadScene` với tên Scene có trong build. Nếu game dùng **Addressables**, smoke test phải xác nhận catalog/dependencies được tải từ nguồn đang phát hành, handle được release đúng và level ID resolve tới đúng Scene. Nếu thế giới dùng **additive scenes**, kiểm tra thứ tự service ready, active Scene, object ID duy nhất trên tập Scene đang load và việc unload không hủy session sai.

Một smoke test chỉ chạy bằng tên Scene có sẵn ở Editor **không chứng minh** một remote catalog mới được phát hành đúng; cần thêm ca test trên bản Player sử dụng content build/catalog tương ứng.

### 11.2. Khi game có bất đồng bộ

- **Chờ điều kiện nghiệp vụ**, không chờ tùy ý 5 giây. Ví dụ sau khi load: đợi `SceneManager.sceneLoaded`, service ready hoặc chính state machine của game.
- **Ghi timeout có ý nghĩa**, ví dụ “S6: Restore checkpoint quá 10 giây” thay vì một lỗi null reference ở bước tiếp theo.
- **Phân biệt ‘khởi tạo xong’ và ‘UI hiển thị xong’**: TextMeshPro, layout và camera có thể cập nhật vào frame sau.
- **Không truy cập tham chiếu Scene đã unload**: lấy lại component từ Scene mới hoặc qua service registry có lifecycle rõ.
- **Không dùng random seed/clock của máy** cho dữ liệu kiểm thử nếu oracle yêu cầu kết quả cố định.

## 12. Khi smoke test fail: khoanh vùng theo bước

| Dấu hiệu | Nguyên nhân thường gặp | Cách chẩn đoán |
| --- | --- | --- |
| S0 thiếu session | Bootstrap thiếu prefab, singleton bị destroy, Scene sai. | Kiểm tra `Smoke_Boot`, `DontDestroyOnLoad` và Hierarchy lúc Play. |
| S1 không load được Arena | Sai Scene name, Scene không có trong build profile, content chưa sẵn sàng. | Kiểm tra `SceneManager` logs và danh sách Scene được build. |
| S2 coins tăng thành 2 | Trigger gọi lặp, nhiều Collider, thiếu cờ consumed. | Log event; kiểm tra `SmokeCoinPickup` và lần xử lý đầu. |
| S3 gateOpen=true nhưng cửa vẫn đóng | Chỉ cập nhật model, quên apply visual/collider. | Kiểm tra `RefreshGateVisual`, Animator/Collider và lifecycle. |
| S4 hàm Save thành công nhưng file trống | Bắt lỗi sai, chưa await async write, path sai. | Đọc lại file đúng slot, validate JSON, so timestamp. |
| S4 lỗi riêng trên thiết bị | Filesystem/`File.Replace` không hỗ trợ hoặc thiếu quyền. | Xem Player log, dùng storage backend phù hợp platform. |
| S5 Results hiện 0 coins | Session nhân đôi, Results đọc trước khởi tạo, UI binding sai. | Log session identity, coins trước/ sau sceneLoaded, kiểm TMP label. |
| S6 restore ra state mặc định | Sai slot/path, version mismatch, dữ liệu chưa được parse/validate. | Ghi tên slot test, đọc DTO và error từ `TryRead`. |
| S7 cổng đóng lại sau khi load | Scene `Start` đặt default đè restored state, hoặc thiếu apply khi ready. | Tách initialize default và restore, xác nhận thứ tự callback. |
| Test ngẫu nhiên fail tại CI | Race, timeout quá ngắn, fixture phụ thuộc test trước, trạng thái static rò. | Isolated slot/scene setup, teardown, signal readiness, log từng bước. |
| Editor PASS nhưng mobile FAIL | Input, IL2CPP, Build Settings, Addressables, đường dẫn/lifecycle khác. | Chạy Player smoke trên target, so log và content revision. |
| Test xóa mất save thật | Cleanup dùng path hoặc tên slot không được kiểm soát. | Ngừng test; chỉ xóa slot do test tạo, có guard prefix/đường dẫn. |

**Mẫu báo lỗi hữu ích:**

~~~text
SMOKE_FAIL S7
Build: Android Development, revision: abc123
Scene expected: Smoke_Arena
Scene actual: Smoke_Arena
Slot: smoke-test-<generated-id>.json
Expected: coins=1, gateOpen=true, GateOpenVisual.active=true
Observed: coins=1, gateOpen=true, GateOpenVisual.active=false
Likely owner: Arena visual restore / scene initialization
Evidence: Player.log + screenshot + test result
~~~

Khi model đúng nhưng visual sai, **không “sửa” bằng cách ghi đè save**. Hãy tìm code cập nhật view khi Scene mới khởi tạo. Với nhân vật dùng `Rigidbody/CharacterController`, việc khôi phục vị trí cũng cần phối hợp physics/motor; test thêm spawn point an toàn để tránh Player rơi qua mặt đất.

## 13. Bài thực hành: một đường đi vàng và một file save hỏng

### Đề bài

Bạn nhận dự án `ForestRunner` có ba Scene `Smoke_Boot`, `Smoke_Arena` và `Smoke_Results`. Dữ kiện ban đầu: HP=**100**, coins=**0**, gateOpen=**false**, version=**1**, levelId=`smoke-arena`. Khi nhặt **một** xu, người chơi đủ điều kiện mở cổng; sau đó ghi checkpoint rồi chuyển Results và Continue về Arena.

**Yêu cầu:**

1. Chuẩn bị các Scene, component và reference như mục 3, 6, 7; Scene names phải nằm trong Build Settings/Profiles.
2. Tạo DTO + Codec và FileStore, chạy các `SmokeSaveCodecTests`.
3. Bật một PlayMode Test Assembly, thêm `SmokeLoopPlayModeTests`. Kiểm tra cổng mở, coins=1, kết quả và restore sau khi reset state RAM.
4. Thử cố ý **gọi PickupOnce hai lần** để xác minh coin không tăng thành 2.
5. Chạy ca **CorruptJson_DoesNotReplaceLiveState**, chỉ dùng test slot; state hiện tại phải giữ nguyên.
6. Kiểm tra CI/Unity Test Runner có thể xuất log và XML kết quả; khi lỗi Scene hoặc Assert, pipeline phải fail.
7. Chạy bản Development/Release build phù hợp và tự thực hiện **cold restart**: lưu, thoát hẳn, mở lại, load, kiểm state trên thiết bị thật.
8. Viết báo cáo PASS/FAIL có **bước S0–S8**, build revision, target, slot test và nguyên nhân/owner nếu fail.

### Dữ liệu tự đối chiếu

| Kiểm tra | Kết quả đúng |
| --- | --- |
| Sau Bootstrap | `SmokeGameSession.Instance` khác null và duy nhất. |
| Trước nhặt xu | coins=0, HP=100, gateOpen=false. |
| Gọi `PickupOnce` lần đầu | coins=1. |
| Gọi `PickupOnce` lần hai trên cùng coin | coins **vẫn là 1**. |
| Gọi `TryOpenGate` sau khi có xu | true, model cổng mở và visual mở active. |
| Save JSON checkpoint | version=1, levelId=`smoke-arena`, coins=1, HP=100, gateOpen=true. |
| Results sau chuyển Scene | Active Scene `Smoke_Results`; nhãn `Coins: 1`. |
| Sau `ResetInMemory` | coins=0, gateOpen=false; file save vẫn tồn tại. |
| Sau `RestoreCheckpoint` | coins=1, HP=100, gateOpen=true. |
| Continue về Arena | Scene đúng, visual cổng mở và session vẫn là một instance. |
| File JSON hỏng | Restore thất bại có error; **không làm mất state đang có**. |
| Cold restart thực sự | Cần **kiểm trên Player build**, không thể kết luận chỉ từ `ResetInMemory`. |

### Bài tập mở rộng

Game có `Arena_A` và `Arena_B`, mỗi level có nhiều vật phẩm. Nâng smoke data gồm **levelId ổn định**, danh sách `collectedObjectIds` và checkpoint ID thay vì chỉ một biến coins. Thiết kế thêm hai ca: (1) save ở Arena_B rồi load không được áp vào Arena_A; (2) một prefab vật phẩm bị đổi tên nhưng **stable ID không đổi**, dữ liệu cũ vẫn resolve được. Khi triển khai, tránh serialize `GetInstanceID()`, `GameObject` hoặc tên `"(Clone)"` làm định danh lưu lâu dài.

## 14. Checklist nghiệm thu trước release

- **Golden path tự động PASS:** khởi động, vào Scene, tương tác, save, Results, restore và quay về Scene được xác nhận bằng assertion.
- **Negative path PASS:** thiếu/hỏng JSON không crash hoặc ghi đè state, version sai bị từ chối hợp lý.
- **Không rò dữ liệu giữa tests:** test slot riêng, cleanup đúng file, session không sống sót ngoài vòng test.
- **Build đúng target:** Scene fixtures/content được đóng gói; không chỉ chạy được trong Unity Editor.
- **Cold restart được thử:** tiến trình phục hồi sau khi app thực sự thoát và mở lại, cùng kiểm tra suspend/resume nếu mục tiêu hỗ trợ.
- **Báo cáo có thể hành động:** XML/log, bước S0–S8, scene/slot/target và owner lỗi rõ ràng.
- **Không lẫn smoke với full QA:** animation, shader, audio, UI, networking, bảo mật save và performance vẫn cần test phù hợp.

## Ghi nhớ

**Smoke test có giá trị khi kiểm tra một vòng chơi có thật, không chỉ những biến riêng lẻ.** Với Unity, hãy xác định luồng **Bootstrap → Gameplay → Save → Scene transition → Results → Restore → Gameplay**, dùng dữ liệu và Scene fixture có thể lặp lại, gọi cùng handler mà game sử dụng, assert cả **model lẫn kết quả hiển thị**, giữ save slot test độc lập và dọn dẹp trong TearDown. Unit/EditMode giúp kiểm JSON và rule nhanh; PlayMode kiểm tích hợp Scene; **Player-device smoke và cold restart** mới xác minh hành vi phát hành. Khi một bước fail, báo đúng bước, Scene, dữ liệu kỳ vọng và log — không dùng một test PASS để thay thế toàn bộ kiểm thử sản phẩm.
