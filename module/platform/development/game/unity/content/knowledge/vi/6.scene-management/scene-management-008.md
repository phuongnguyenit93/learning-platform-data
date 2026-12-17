# Thiết kế màn hình tải, tiến độ và xử lý thất bại

Trong trò chơi Unity, chuyển từ menu sang màn chơi thường không chỉ là thay đổi giao diện: engine có thể phải đọc scene, tải texture và mesh, tạo GameObject/prefab, khởi tạo script C# và chuẩn bị dữ liệu cần thiết để người chơi bắt đầu tương tác. Nếu nhấn **Chơi** rồi màn hình đứng yên, người chơi khó biết trò chơi đang hoạt động, bị lỗi hay đã mất phản hồi. Một **màn hình tải** (loading screen) tốt cần giải quyết ba việc: **cho biết hệ thống đang làm gì, phản ánh tiến độ một cách trung thực và đưa ra hướng xử lý khi thao tác thất bại**.

Bài này thuộc chủ đề **Quản lý scene** trong phát triển trò chơi bằng Unity. Nội dung kết hợp `SceneManager`, `AsyncOperation`, UI, coroutine và quản lý tài nguyên; nguyên tắc cũng hữu ích khi tải prefab, âm thanh, hình ảnh hoặc nội dung qua mạng. Các số liệu thời gian trong ví dụ là **mức giả định để thực hành**, không phải chuẩn bắt buộc của Unity hoặc cam kết hiệu năng cho mọi thiết bị.

## 1. Xác định phạm vi “đang tải” trong trò chơi

Một chuyển cảnh thường có nhiều công đoạn. Chúng có thể nối tiếp, chồng lấp hoặc xảy ra ở những thời điểm khác nhau tùy kiến trúc dự án:

1. **Tiếp nhận yêu cầu:** người chơi bấm nút, game kiểm tra điều kiện chuyển màn và khóa thao tác lặp.
2. **Chuẩn bị dữ liệu:** lưu trạng thái cần giữ, xác định scene đích, kiểm tra tài nguyên và các phụ thuộc.
3. **Tải scene/tài nguyên:** Unity đọc dữ liệu và chuẩn bị những đối tượng cần có cho scene mới.
4. **Kích hoạt scene:** chuyển sang môi trường mới; các callback vòng đời của GameObject/MonoBehaviour hoạt động theo quy tắc Unity.
5. **Khởi tạo gameplay:** đăng ký hệ thống, gắn dữ liệu người chơi, tải thêm nội dung, đưa camera/UI và điều khiển vào trạng thái sẵn sàng.
6. **Cho phép tương tác:** màn hình tải biến mất hoặc chuyển bằng hiệu ứng ngắn, người chơi điều khiển được.

**Scene đã tải xong về mặt API chưa chắc đồng nghĩa người chơi có thể bắt đầu chơi ngay.** Ví dụ, một hệ thống tự tải dữ liệu nhiệm vụ qua mạng trong `Start` có thể chưa sẵn sàng dù `AsyncOperation.isDone` của scene đã là `true`. Khi ấy phải có tiêu chí “gameplay ready” riêng do ứng dụng định nghĩa.

### 1.1. Khi nào nên có màn hình tải?

| Tình huống | Trải nghiệm phù hợp | Lưu ý |
| --- | --- | --- |
| Chuyển từ menu sang màn chơi lớn | Loading UI toàn màn hình với tên màn, trạng thái và thanh tiến độ phù hợp | Tránh để nút Chơi có thể bấm nhiều lần |
| Tải lại màn sau khi thua | Màn hình tải ngắn hoặc chuyển cảnh | Đảm bảo reset trạng thái cũ và không nhân đôi listener |
| Tải thêm nội dung giữa lúc đang chơi | Chỉ báo nhỏ, hiển thị tải nền nếu gameplay vẫn chạy | Không chặn toàn bộ điều khiển khi chưa cần |
| Tải prefab/ảnh/âm thanh lần đầu | Spinner, thanh tiến độ nếu nguồn có dữ liệu đo được | Cần cache và quản lý vòng đời tài nguyên |
| Tải nội dung từ mạng | Có trạng thái kết nối, retry hoặc chọn chơi offline nếu sản phẩm hỗ trợ | Phân biệt lỗi mạng với lỗi tải scene cục bộ |
| Chuẩn bị scene VR/thiết bị yếu | Màn che/chuyển cảnh phù hợp, tránh frame giật kéo dài | Kiểm tra hiệu năng và mức thoải mái trên thiết bị thật |

Một scene cực nhỏ có thể chuyển nhanh đến mức không cần thanh phần trăm. Ngược lại, nếu thời gian chờ thay đổi lớn hoặc người chơi có thể tưởng trò chơi đứng, một giao diện tải rõ trạng thái sẽ hữu ích.

### 1.2. Chọn kiến trúc màn hình tải

Có hai cách cơ bản:

- **Overlay trong scene hiện tại:** Canvas chứa loading panel nằm trong Menu hoặc scene đang chơi. Khi bắt đầu `LoadSceneAsync(..., LoadSceneMode.Single)`, overlay vẫn còn cho tới lúc scene mới kích hoạt và scene cũ bị thay thế. Cách này đơn giản, phù hợp một luồng Menu → Gameplay.
- **Loading scene hoặc loading service tồn tại lâu:** một scene nhỏ chứa UI, âm thanh tối giản và bộ điều phối, hoặc một manager được giữ bằng `DontDestroyOnLoad`. Cách này phù hợp nhiều màn chơi, tải cộng dồn (`LoadSceneMode.Additive`), chuyển nhiều bước và cần chờ hệ thống gameplay báo sẵn sàng.

Nếu dùng `DontDestroyOnLoad`, phải bảo đảm không tạo nhiều bản sao manager khi quay về menu, không để tham chiếu tới scene cũ còn tồn tại và có quy tắc tháo sự kiện khi đối tượng bị hủy. Nếu dùng `Additive`, cần chủ động quản lý scene nào đang active, scene nào được unload và thứ tự bàn giao UI; việc một scene được tải thêm **không tự thay thế scene trước đó**.

## 2. Hiểu chính xác tiến độ của SceneManager.LoadSceneAsync

Unity cung cấp `SceneManager.LoadSceneAsync` để yêu cầu tải scene theo cách không chặn toàn bộ quá trình giống gọi tải đồng bộ. Hàm trả về `AsyncOperation`, có các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa | Không nên suy diễn |
| --- | --- | --- |
| `progress` | Giá trị tiến độ mà Unity công bố cho tác vụ, trong khoảng 0–1 | Không phải phần trăm byte tải từ ổ đĩa hoặc phần trăm toàn bộ thời gian chờ |
| `isDone` | Cho biết thao tác bất đồng bộ đã hoàn tất | Không đảm bảo mọi hệ thống gameplay tùy chỉnh đã sẵn sàng |
| `allowSceneActivation` | Cho phép Unity kích hoạt scene sau khi giai đoạn tải đạt điểm chuẩn bị | `false` không phải lệnh hủy tải |
| `completed` | Sự kiện thông báo operation hoàn tất | Không thay thế xử lý lỗi ở các dịch vụ tải mạng/tài nguyên ngoài scene |

### 2.1. Quy tắc mốc 0,9

Khi đặt `operation.allowSceneActivation = false`, `AsyncOperation.progress` của tải scene thường tiến tới khoảng **0,9**, rồi **dừng ở đó** để chờ cho phép kích hoạt. Trong giai đoạn chờ này, `isDone` vẫn là `false`. Sau khi đặt `allowSceneActivation = true` và Unity hoàn tất kích hoạt, operation có thể đạt trạng thái hoàn thành.

Điều này dẫn tới hai lỗi dễ gặp:

```csharp
// Lỗi 1: chờ progress >= 1f trong khi activation bị khóa.
operation.allowSceneActivation = false;

while (operation.progress < 1f)
{
    yield return null; // Có thể đợi vô hạn ở khoảng 0,9.
}

// Lỗi 2: xem 0,9 là hoàn thành tất cả công việc.
progressLabel.text = "100%"; // Chưa chắc gameplay đã sẵn sàng.
```

Cần xây dựng một **trạng thái kích hoạt** riêng:

```text
Bắt đầu tải
   ↓
Đọc/chuẩn bị scene (progress 0 → khoảng 0,9)
   ↓
Chờ kích hoạt (allowSceneActivation == false, isDone == false)
   ↓
Cho kích hoạt (allowSceneActivation = true)
   ↓
Scene hoàn tất → kiểm tra gameplay ready → cho điều khiển
```

**Không giữ `allowSceneActivation = false` lâu chỉ để chờ người dùng bấm “Tiếp tục” nếu hệ thống vẫn cần thực hiện các `AsyncOperation` khác.** Trong một số luồng Unity, thao tác bị giữ ở mốc chờ kích hoạt có thể làm hàng đợi operation bất đồng bộ khác không tiến hành. Cần thiết kế thứ tự tải, quyền sở hữu operation và thời điểm mở khóa phù hợp.

### 2.2. Có nên hiện phần trăm?

Có thể hiện phần trăm **nếu nói rõ nó đo điều gì**. Giá trị `progress` là tiến độ kỹ thuật của một operation Unity, không phản ánh tuyệt đối số byte hay thời gian còn lại; tốc độ có thể không đều, thậm chí đứng một lúc vì khởi tạo tài nguyên.

Một số lựa chọn giao diện:

- **Đang chuẩn bị màn chơi…** kèm spinner nếu không có dữ liệu tiến độ đáng tin.
- Thanh tiến độ **tải scene 0–90** (hoặc thanh mang tính định hướng) rồi đổi trạng thái thành **“Đang mở màn chơi…”** khi vào bước kích hoạt.
- Một thanh cho **toàn bộ quy trình** nếu ứng dụng có mô hình nhiều giai đoạn và từng giai đoạn xác nhận được trạng thái hoàn thành.
- Thanh phần trăm “ước lượng” có ghi rõ ngữ nghĩa, nếu sản phẩm có đủ dữ liệu để hiệu chỉnh trọng số.

Không chia `operation.progress / 0.9f` rồi ngay lập tức gọi giá trị ấy là **100% game đã tải xong** khi `progress = 0,9`. Công thức ấy chỉ có ý nghĩa nếu gắn nhãn cụ thể là **100% giai đoạn chuẩn bị scene**, và các bước kích hoạt/khởi tạo tiếp tục được hiển thị riêng.

### 2.3. Tiến độ mượt so với tiến độ thật

UI có thể nội suy hình ảnh để thanh không nhảy cục bộ:

```csharp
// displayProgress và measuredProgress trong [0, 1].
displayProgress = Mathf.MoveTowards(
    displayProgress,
    measuredProgress,
    0.4f * Time.unscaledDeltaTime);
```

`MoveTowards` tiến tối đa 0,4 đơn vị mỗi giây trong ví dụ, nhưng **không làm thao tác tải nhanh hơn**. Nếu cần thanh không lùi khi phần việc mới được thêm vào, có thể dùng `measuredProgress = Mathf.Max(measuredProgress, latestProgress)` sau khi xác định cấu trúc stage. **Không nâng UI lên 100% trước khi ứng dụng thật sự sẵn sàng**; thay vào đó chuyển nhãn thành “Đang hoàn tất…” nếu phần việc cuối không có tiến độ định lượng.

Dùng `Time.unscaledDeltaTime` giúp animation trên màn hình tải tiếp tục hoạt động ngay cả khi game tạm đặt `Time.timeScale = 0`. Tránh phụ thuộc vào `WaitForSeconds` theo scaled time trong luồng tải khi time scale có thể bằng 0.

## 3. Thiết kế giao diện tải có thể sử dụng được

Một màn hình tải cơ bản nên có:

1. **Ngữ cảnh:** đang vào màn nào hoặc hành động gì, ví dụ “Vào Rừng Sương Mù”.
2. **Phản hồi:** spinner, thanh tiến độ hoặc thông báo trạng thái có thể đọc được.
3. **Trạng thái khác nhau:** “Đang tải dữ liệu”, “Đang mở màn”, “Đang kết nối”, “Không thể tải”.
4. **Hướng xử lý lỗi:** nút Thử lại, quay về Menu hoặc hướng dẫn khắc phục, **chỉ hiện nếu thao tác thật sự khả dụng**.
5. **Thiết kế phù hợp thiết bị:** chữ dễ đọc trên điện thoại, bố cục an toàn với notch, hỗ trợ tay cầm/bàn phím nếu cần và tương phản đủ cao.
6. **Tránh thao tác lặp:** khóa nút bắt đầu khi đã có yêu cầu tải, hiển thị phản hồi ngay.

Không nên đặt nhiều hiệu ứng particle, shader hoặc video nặng lên chính màn tải, vì chúng cạnh tranh CPU/GPU và bộ nhớ với tác vụ đang chuẩn bị scene mới. Màn hình tải cần đặc biệt nhẹ trên thiết bị cấu hình thấp.

Ví dụ trạng thái và câu chữ:

| Trạng thái nội bộ | Nội dung hiển thị | Tương tác phù hợp |
| --- | --- | --- |
| `Idle` | “Sẵn sàng vào màn chơi” | Nút Chơi |
| `Validating` | “Đang kiểm tra màn chơi…” | Vô hiệu hóa nút Chơi |
| `Loading` | “Đang tải màn chơi…” | Hiển thị spinner/progress; không gọi load lần thứ hai |
| `Activating` | “Đang mở màn chơi…” | Tiếp tục chờ kích hoạt |
| `WaitingForGameplay` | “Đang chuẩn bị nhân vật…” | Chờ hệ thống đích xác nhận sẵn sàng |
| `Failed` | Nêu lỗi hiểu được và bước kế tiếp | Chỉ bật Thử lại/Hủy nếu thao tác cho phép |
| `Ready` | Ẩn UI tải, cho phép điều khiển | Gameplay hoạt động |

Các trạng thái này là **mô hình thiết kế đề xuất**, không phải enum hay callback bắt buộc của Unity. Một hệ thống đơn giản có thể gộp nhiều trạng thái; hệ thống lớn có thể tách thêm tải mạng, xác thực người chơi và nạp nội dung động.

## 4. Ví dụ hoàn chỉnh: màn tải từ Menu sang Gameplay

Giả sử dự án có scene **MainMenu** và **Gameplay**. Trong MainMenu, tạo Canvas chứa một panel tải với `Slider` và hai `Text` (ví dụ này dùng **Unity UI/uGUI**), cùng nút **Thử lại**. Dùng `TextMeshProUGUI` cũng được nhưng cần đổi kiểu field và bảo đảm package TextMeshPro có trong project.

Trong **Build Profiles/Build Settings → Scene List** của phiên bản Unity tương ứng, thêm scene Gameplay. Nếu nhiều scene trùng tên, nên dùng đường dẫn scene rõ ràng để tránh nạp nhầm; ví dụ này giả định tên `Gameplay` là duy nhất.

Tạo file `MenuSceneLoader.cs`:

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

public sealed class MenuSceneLoader : MonoBehaviour
{
    [Header("Scene")]
    [SerializeField] private string destinationScene = "Gameplay";

    [Header("Loading UI")]
    [SerializeField] private Slider progressBar;
    [SerializeField] private Text progressLabel;
    [SerializeField] private Text statusLabel;
    [SerializeField] private Button retryButton;

    private bool loading;

    // Gán phương thức này vào OnClick của nút Chơi và Thử lại.
    public void BeginLoad()
    {
        if (loading)
            return;

        if (progressBar == null ||
            progressLabel == null ||
            statusLabel == null ||
            retryButton == null)
        {
            Debug.LogError(
                "Chưa gán đủ tham chiếu UI cho MenuSceneLoader.", this);
            return;
        }

        retryButton.gameObject.SetActive(false);
        progressBar.minValue = 0f;
        progressBar.maxValue = 1f;
        progressBar.value = 0f;
        progressLabel.text = "Tiến độ scene: 0%";
        statusLabel.text = "Đang kiểm tra màn chơi...";

        if (string.IsNullOrWhiteSpace(destinationScene) ||
            !Application.CanStreamedLevelBeLoaded(destinationScene))
        {
            ShowFailure("Không tìm thấy scene đích trong bản build.", false);
            return;
        }

        StartCoroutine(LoadSceneRoutine());
    }

    private IEnumerator LoadSceneRoutine()
    {
        loading = true;
        statusLabel.text = "Đang chuẩn bị màn chơi...";

        // Cho Unity cơ hội vẽ khung UI trước khi bắt đầu tải.
        yield return null;

        AsyncOperation operation;

        try
        {
            operation = SceneManager.LoadSceneAsync(
                destinationScene,
                LoadSceneMode.Single);
        }
        catch (Exception exception)
        {
            Debug.LogException(exception, this);
            ShowFailure("Không thể bắt đầu tải màn chơi.", true);
            yield break;
        }

        if (operation == null)
        {
            ShowFailure("Unity không tạo được tác vụ tải scene.", true);
            yield break;
        }

        // Giữ scene hiện tại hiển thị trong khi chuẩn bị scene đích.
        operation.allowSceneActivation = false;

        float lastProgress = 0f;
        float secondsWithoutProgress = 0f;
        bool warned = false;
        int displayedPercent = -1;

        while (operation.progress < 0.9f)
        {
            float progress = Mathf.Clamp01(operation.progress);
            progressBar.value = progress;

            // Chỉ đổi Text khi số nguyên thay đổi.
            int percent = Mathf.RoundToInt(progress * 100f);
            if (percent != displayedPercent)
            {
                progressLabel.text = $"Tiến độ scene: {percent}%";
                displayedPercent = percent;
            }

            if (progress > lastProgress + 0.0001f)
            {
                lastProgress = progress;
                secondsWithoutProgress = 0f;
                if (warned)
                {
                    statusLabel.text = "Đang chuẩn bị màn chơi...";
                    warned = false;
                }
            }
            else
            {
                secondsWithoutProgress += Time.unscaledDeltaTime;
            }

            if (secondsWithoutProgress >= 20f && !warned)
            {
                // Đây là cảnh báo chậm, chưa khẳng định đã thất bại.
                statusLabel.text =
                    "Tải lâu hơn dự kiến. Vui lòng tiếp tục chờ.";
                warned = true;
            }

            yield return null;
        }

        // 90% là trạng thái chờ activation, chưa phải hoàn tất.
        progressBar.value = 0.9f;
        progressLabel.text = "Đã chuẩn bị scene";
        statusLabel.text = "Đang mở màn chơi...";

        // Cho người chơi đọc trạng thái chuyển bước ít nhất một frame.
        yield return null;

        operation.allowSceneActivation = true;

        // Với LoadSceneMode.Single, scene chứa UI này sẽ bị thay thế.
        // Mọi khởi tạo gameplay sau khi scene mới hoạt động do scene đích lo.
    }

    private void ShowFailure(string message, bool canRetry)
    {
        loading = false;
        statusLabel.text = message;
        progressLabel.text = "Chưa tải được màn chơi";
        retryButton.gameObject.SetActive(canRetry);
    }
}
```

### 4.1. Cách lắp trong Unity Editor

1. Trong MainMenu, tạo GameObject `LoadingController` và gắn `MenuSceneLoader`.
2. Tạo Canvas và một panel chứa `Slider`, `Text` hiển thị tiến độ, `Text` hiển thị trạng thái, nút `RetryButton`.
3. Kéo đúng các UI object vào `progressBar`, `progressLabel`, `statusLabel` và `retryButton` trong **Inspector**.
4. Ở `Button.onClick` của nút Chơi, kéo `LoadingController` và chọn `MenuSceneLoader.BeginLoad`. Gán tương tự cho nút Thử lại.
5. Đặt `destinationScene` thành `Gameplay`, bảo đảm scene này nằm trong danh sách build đang dùng, lưu cả hai scene.
6. Đặt panel tải hiển thị khi nhấn Chơi (hoặc để sẵn panel theo thiết kế menu); trạng thái UI ban đầu nên do giao diện điều phối. **Không đặt nút Retry hoạt động từ trước khi có lỗi**.
7. Nhấn Play để kiểm tra. Trong build thật trên thiết bị đích, quan sát tải scene, UI và log Console/Player.

Đoạn mã cố ý chỉ giải quyết **đường chuyển scene cục bộ**. Nút Thử lại chỉ được bật khi **không khởi động được operation**; nó không được bật chỉ vì một frame chậm. Khi scene không có trong danh sách build, ví dụ báo lỗi và ẩn nút Thử lại vì đây là **lỗi cấu hình không thể sửa bằng cách tải lại**. Giao diện sản phẩm nên có thêm hành động **Quay về Menu** trong nhánh lỗi này, sử dụng UI/menu còn tồn tại ở scene hiện tại và không tạo request tải mới.

### 4.2. Đọc ví dụ đúng cách

- `LoadSceneAsync` giúp trình tải hoạt động theo cơ chế bất đồng bộ, nhưng **không cam kết không có spike trên main thread**. Việc chạy `Awake`, `OnEnable`, `Start`, cấp phát hoặc khởi tạo tài nguyên lớn vẫn có thể gây giật.
- Vì `allowSceneActivation = false`, ví dụ hiển thị tiến độ kỹ thuật tối đa khoảng 90% rồi chuyển sang **“Đang mở màn chơi…”**. Nó không trình bày 90% như bằng chứng toàn bộ ứng dụng đã sẵn sàng.
- Khi đặt `allowSceneActivation = true`, scene Gameplay được kích hoạt. Với `LoadSceneMode.Single`, GameObject chứa `MenuSceneLoader` thường bị hủy khi scene hiện tại được unload. **Không đặt logic quan trọng như lưu tiến trình sau câu lệnh cuối của coroutine này**; hãy hoàn tất trước khi tải, hoặc chuyển phần điều phối sang manager có vòng đời rõ ràng.
- `secondsWithoutProgress >= 20f` là **ngưỡng cảnh báo minh họa**, không phải bằng chứng chắc chắn operation bị treo. Đừng tự coi chậm tải là lỗi đã có thể retry.
- Khối `catch` chỉ bắt lỗi đồng bộ **khi gọi** `LoadSceneAsync`. Nó không tự bắt mọi lỗi ở các frame tải sau, lỗi script trong scene mới hoặc lỗi ngoài tiến trình do thiếu bộ nhớ.
- Unity UI/uGUI dùng `Slider` và `Text`. Nếu chọn TextMeshPro, thay `Text` bằng `TMP_Text` và khai báo `using TMPro;` theo project.

Trong sản phẩm thực tế, hãy khóa cả nút Chơi lẫn thao tác điều hướng menu khi bắt đầu load, hoặc bảo vệ mọi entry point bằng cùng trạng thái `loading`. Giao diện có thể hiện nút Quay lại **trước khi tạo operation**; sau khi operation đã chạy, cần tuân thủ giới hạn hủy tải ở mục 6.

### 4.3. Tại sao dùng coroutine?

Coroutine trả quyền điều khiển về cho Unity ở mỗi `yield return null`, cho phép engine tiếp tục cập nhật UI và theo dõi tiến độ trong những frame tiếp theo. **Coroutine không mặc định chạy trên một thread nền riêng** và không làm phép xử lý C# đồng bộ nặng tự động chuyển ra khỏi main thread.

Đặt một vòng lặp tính toán dài trong `Awake` của scene mới vẫn có thể khóa khung hình, dù scene được yêu cầu bằng `LoadSceneAsync`. Cần chia nhỏ việc chuẩn bị dữ liệu khi phù hợp, hoặc dùng Job System/giải pháp bất đồng bộ đúng loại công việc; thao tác Unity API trên GameObject thường cần main thread.

## 5. Thiết kế tiến độ cho nhiều công đoạn tải

Trong một game có tải asset, tải scene rồi khởi tạo gameplay, chỉ nhìn `SceneManager.LoadSceneAsync.progress` là chưa đủ. Có thể tổ chức **pipeline**:

```text
[Kiểm tra điều kiện và lưu tiến trình]
                  ↓
[Tải/giải nén asset cần thiết, nếu có]
                  ↓
[LoadSceneAsync đến trạng thái chờ activation]
                  ↓
[Kích hoạt scene]
                  ↓
[Chuẩn bị gameplay và xác nhận điều khiển sẵn sàng]
                  ↓
[Đóng loading UI]
```

Giả sử dự án có ba công đoạn mà nhóm quyết định hiển thị tiến độ có trọng số:

| Công đoạn | Trọng số ví dụ | Dữ liệu đo được |
| --- | ---: | --- |
| Tải nội dung bổ sung | 30% | Số byte tải về / tổng byte được cung cấp bởi dịch vụ tải |
| Chuẩn bị scene | 50% | `LoadSceneAsync.progress` trong giai đoạn chuẩn bị; quy đổi tương đối theo giới hạn 0,9 |
| Khởi tạo gameplay | 20% | Số tác vụ thực sự hoàn tất / tổng tác vụ đã xác định |

Nếu từng công đoạn có tiến độ chuẩn hóa `p1`, `p2`, `p3` trong khoảng 0–1, hiển thị tạm tính:

```text
display = 0.30 * p1 + 0.50 * p2 + 0.20 * p3
```

Ví dụ `p1 = 1`, `p2 = 0,6`, `p3 = 0` thì `display = 0,30 + 0,30 = 0,60`, tức **60% kế hoạch hiển thị**, không phải 60% thời gian thực. Các trọng số là **giả định UX ban đầu**, nên hiệu chỉnh bằng số liệu trên thiết bị. Không nên chia trọng số tùy tiện rồi quảng bá là phần trăm đo trực tiếp nếu thời lượng giữa các công đoạn biến động mạnh.

**Đặc biệt:** khi `p2` được chuẩn hóa từ `AsyncOperation.progress / 0.9f`, giá trị 1 chỉ có nghĩa **giai đoạn chuẩn bị scene đã đạt mốc sẵn sàng kích hoạt**. Công đoạn kích hoạt và gameplay ready vẫn phải được tính ở stage riêng; đừng báo toàn bộ 100% sớm.

Nếu một công đoạn có thời lượng không đo được (biên dịch shader, tạo cache, xác thực, khởi tạo SDK), nên hiển thị **trạng thái định tính hoặc spinner** thay vì bịa số phần trăm. Với tải mạng, đo được byte nhận qua API không nhất thiết phản ánh chi phí giải nén và instantiate sau khi hoàn tất download.

### 5.1. Chuyển giữa các giai đoạn không làm thanh “nhảy lùi”

Bốn nguyên tắc hữu ích:

1. **Chốt tổng công việc và trọng số** trước khi hiển thị % nếu có thể; đừng thêm đột ngột hàng loạt tác vụ vào mẫu số khi thanh đã ở gần 100%.
2. Nếu biết tiến độ giai đoạn, chuyển về **một hệ tọa độ duy nhất 0–1** trước khi cập nhật UI.
3. Duy trì `displayProgress <= measuredProgress` nếu muốn UI không hứa hẹn quá thực tế; có thể nội suy tiến dần tới mục tiêu, không cần nổ đà qua nó.
4. Giữ thanh ở mức dưới 100% cho tới khi trạng thái sẵn sàng đã được xác nhận, rồi hoàn tất hoặc chuyển hẳn vào gameplay.

Với một màn loading chỉ có vài trăm mili giây, việc tạo hoạt ảnh 0–100% dài hơn thời gian thực có thể làm người chơi **chờ giả tạo**. Đừng trì hoãn chuyển cảnh chỉ để thanh chạy hết nếu người chơi đã có thể tương tác an toàn.

## 6. Phân loại lỗi, timeout, thử lại và hủy thao tác

Thiết kế loading screen cần phân biệt **không thể bắt đầu**, **đang chậm** và **đã xác nhận thất bại**. Đây là ba tình huống khác nhau về cả kỹ thuật lẫn cách nói với người chơi.

### 6.1. Ma trận xử lý lỗi

| Nhóm lỗi | Dấu hiệu | Cách xử lý phù hợp |
| --- | --- | --- |
| Scene đích không có trong build | `CanStreamedLevelBeLoaded` trả `false` hoặc Unity báo không tìm thấy | Thông báo rõ; quay về menu hoặc sửa Scene List ở bản build; bấm Retry không giúp nếu cấu hình chưa thay đổi |
| Trạng thái lưu game không hợp lệ | Dữ liệu checkpoint/level ID sai trước khi bắt đầu load | Kiểm tra, dùng checkpoint hợp lệ, cho phép chọn màn khác; không tải mù |
| Tải mạng lỗi | API download trả mã lỗi/timeout, HTTP status không hợp lệ, mất kết nối | Thử lại có giới hạn, có thể dùng cache/offline nếu được hỗ trợ, bảo toàn dữ liệu đã tải hợp lệ |
| Tải tài nguyên động lỗi | Hệ thống như Addressables/AssetBundle trả kết quả thất bại | Kiểm tra handle/exception theo API, release đúng lifecycle, chỉ retry khi trạng thái an toàn |
| Scene chuyển chậm | `progress` không tăng trong một khoảng thời gian | Hiển thị đang chờ và ghi chẩn đoán; **không tự kết luận thất bại** chỉ dựa trên đồng hồ |
| Script trong scene đích lỗi | Console/Player log có exception; game không đạt trạng thái ready | Hiện lỗi qua coordinator/persistent UI nếu có, ghi mã lỗi; có hướng quay menu an toàn |
| Hết bộ nhớ hoặc tiến trình bị hệ điều hành đóng | Ứng dụng dừng hoặc khởi động lại, có log/crash phù hợp | Giảm đỉnh bộ nhớ, đo trên máy tối thiểu; không thể cam kết màn hình tải sẽ vẫn hiển thị sau khi app đã bị đóng |

Nếu một tác vụ quan trọng thất bại, UI không nên chỉ kẹt vĩnh viễn ở “99%”. Cần có **định nghĩa rõ ai xác nhận lỗi**, **ai dọn tài nguyên tạm**, **người chơi còn làm gì được** và **thông tin gì cần ghi log**.

### 6.2. Timeout là tín hiệu giám sát, chưa chắc là kết luận

Ví dụ, một scene tải trên máy mạnh mất 2 giây nhưng trên thiết bị cấu hình thấp mất 18 giây. Đặt timeout cứng 10 giây và tự động chuyển sang tải lại sẽ tạo lỗi giả cho thiết bị yếu. Nên phân biệt:

- **Timeout có bằng chứng:** một yêu cầu mạng mà API quy định thời hạn và trả về lỗi timeout; có thể xử lý như thất bại thật.
- **Timeout theo dõi:** không thấy progress thay đổi trong 20 giây; chỉ biết thao tác chậm hoặc không báo cáo được tiến độ, chưa chắc bị treo.
- **Deadline sản phẩm:** sau một ngưỡng UX, thông báo “Tải lâu hơn bình thường” và hướng dẫn phù hợp, có thể đề nghị khởi động lại nếu không còn đường hồi phục an toàn.

Ghi log thời gian từng công đoạn bằng `Time.realtimeSinceStartup` hoặc `Time.unscaledTime`, vì `Time.timeScale` có thể bằng 0. Các mốc cần đo gồm bắt đầu tải, tiến độ cuối cùng thay đổi, chuẩn bị scene xong, scene được kích hoạt và gameplay ready. Không dùng `Time.deltaTime` theo scaled time để xác định thao tác đã chờ bao lâu khi game đang pause.

### 6.3. Giới hạn hủy LoadSceneAsync

**`SceneManager.LoadSceneAsync` không cung cấp một thao tác hủy tổng quát có thể bảo đảm dừng một request đã bắt đầu.** Đặt `allowSceneActivation = false` chỉ giữ bước kích hoạt, **không phải cancel**. Hơn nữa, giữ request ở mốc 0,9 có thể chặn những operation bất đồng bộ khác.

Do đó:

- Cho nút **Hủy/Quay lại** khi yêu cầu **chưa bắt đầu**, hoặc khi hệ thống tải tài nguyên cụ thể có API hỗ trợ hủy.
- Sau khi bắt đầu load scene tiêu chuẩn, ưu tiên cho operation hoàn tất và điều phối chuyển trạng thái một cách an toàn. Nếu sản phẩm cần bỏ qua kết quả, thiết kế màn trung gian/coordinator rõ trách nhiệm thay vì giả lập hủy.
- Không đặt `allowSceneActivation = false` vô thời hạn rồi liên tiếp gọi `LoadSceneAsync` khác để “tải lại” cùng scene.
- Không bật Retry khi operation cũ còn hoạt động; nếu có dịch vụ tải mạng/Addressables, cần kết thúc hoặc release operation theo hợp đồng API trước khi thử lại.

Đối với tải qua Addressables, AssetBundles hoặc networking, mỗi API có semantics của handle, release và cancellation riêng. **Không suy luận cơ chế hủy của các dịch vụ ấy giống `SceneManager.LoadSceneAsync`**.

### 6.4. Retry có kiểm soát

Một luồng retry chuẩn nên gồm:

1. Xác định lỗi có **thể phục hồi** không (ví dụ mất kết nối tạm thời) hay phải sửa nội dung/build (ví dụ thiếu scene).
2. Hoàn tất hoặc hủy operation trước theo API hỗ trợ; dọn handle/bộ đệm tạm phù hợp.
3. Giới hạn số lần retry và, với mạng, áp dụng delay tăng dần phù hợp; không gửi lặp liên tục.
4. Giữ lại checkpoint/dữ liệu đã lưu; ngăn duplicate event, GameObject, prefab hoặc giao dịch.
5. Cho người chơi lựa chọn rõ ràng: **Thử lại**, **Quay về Menu**, hoặc **Chơi offline** nếu game thật sự có chế độ ấy.

Phần trình bày lỗi nên có **thông điệp cho người chơi** tách biệt **chi tiết chẩn đoán**. Ví dụ UI: “Không tải được dữ liệu màn chơi. Kiểm tra kết nối và thử lại.”; log: tên scene/asset, giai đoạn, duration, API error và stack trace khi có. Tránh hiển thị đường dẫn máy nội bộ hoặc chuỗi exception dài lên màn hình người chơi.

## 7. Trạng thái gameplay ready sau khi scene đã kích hoạt

Với một loading screen nằm trong MainMenu và `LoadSceneMode.Single`, UI của menu sẽ biến mất khi scene mới được kích hoạt. Nếu scene Gameplay cần tải thêm dữ liệu sau `Start`, có thể xuất hiện màn hình đen hoặc khựng. Có hai hướng thiết kế:

**Cách đơn giản:** chỉ đưa vào scene các phụ thuộc thiết yếu và thực hiện khởi tạo nhẹ trong `Awake`/`Start`. Người chơi thấy scene khi đủ sẵn sàng. Dùng overlay của chính scene Gameplay để che phần việc khởi tạo còn lại nếu cần.

**Cách nhiều bước:** dùng một **loading coordinator**/UI có vòng đời rõ (ví dụ scene loading riêng tải additive, hoặc manager tồn tại qua scene) để giữ giao diện cho tới khi scene đích **phát tín hiệu ready**. Tín hiệu này do code ứng dụng xác định, chẳng hạn khi spawn player xong, camera gắn đúng target, dữ liệu nhiệm vụ hợp lệ, UI gameplay đã được liên kết và input đã được bật.

Không nên đặt điều kiện ready bằng `yield return new WaitForSeconds(3)` rồi giả định mọi thiết bị đều đủ nhanh. Một khoảng đợi cố định có thể vừa thừa trên máy mạnh, vừa thiếu trên máy yếu; cần **kiểm tra trạng thái thực**.

Nếu dùng `LoadSceneMode.Additive` cho luồng có loading scene riêng:

- Tải scene đích additive và chờ kích hoạt.
- Thiết lập scene active khi phù hợp bằng `SceneManager.SetActiveScene` (chỉ khi scene đích đã load hợp lệ).
- Điều phối chuyển tham chiếu tới người chơi, camera, audio và dữ liệu.
- Unload scene không cần thiết bằng `SceneManager.UnloadSceneAsync`, sau đó giải phóng asset theo cơ chế thích hợp nếu còn giữ.
- Chỉ ẩn UI loading khi scene đích đã báo ready, đồng thời bảo đảm không hủy nhầm coordinator đang điều khiển quá trình.

Thứ tự chính xác phụ thuộc cấu trúc camera/scene, nên phải có **một nơi chịu trách nhiệm chuyển cảnh** để tránh hai hệ thống cùng gọi load/unload.

## 8. Tối ưu thời gian chờ và kiểm thử trên thiết bị đích

Loading UI không khắc phục được nguyên nhân thật sự khiến scene tải chậm. Khi tối ưu, hãy xem:

| Điểm nghẽn | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Scene chứa quá nhiều GameObject hoặc component cần khởi tạo | Spike khi kích hoạt, `Awake`/`OnEnable` tốn CPU | Giảm số đối tượng cần active tức thì, chia nhỏ khởi tạo, tận dụng prefab/pooling phù hợp |
| Asset lớn và phụ thuộc không cần thiết | I/O, thời gian tải hoặc đỉnh RAM cao | Phân nhóm asset, nén theo nền tảng, tải đúng thứ cần dùng, quản lý unload/release |
| Shader hoặc hiệu ứng cần chuẩn bị | Khựng gần lần hiển thị đầu tiên | Kiểm tra shader variants, warm-up theo chiến lược phù hợp, giảm tài nguyên thừa |
| Managed allocations/GC trong giai đoạn tải | GC spike, frame time tăng | Dùng Profiler tìm mảng/list/string tạm và code khởi tạo quá nặng |
| Các API chặn main thread | Spinner đứng dù load async | Tránh xử lý đồng bộ dài ở `Awake`, `Start`, callback của scene |
| Nhiều scene/additive cùng giữ tài nguyên | RAM tăng sau mỗi lần chuyển | Kiểm tra scene đã unload, tham chiếu còn giữ, lifetime của asset và manager |
| Tải qua mạng | Chậm theo kết nối, thất bại rời rạc | Cache, kích thước tải, retry hợp lý, phân biệt download với instantiate |

Dùng **Unity Profiler** xem CPU Usage, Timeline và GC Alloc; dùng **Memory Profiler** kiểm tra managed/native và đỉnh tải; dùng thông tin từ hệ thống tải asset/network tương ứng nếu có. Kiểm tra trên **Development Build ở thiết bị đích**, sau đó đối chiếu bằng build gần phát hành vì profiler/debug có overhead.

Các phép đo nên gồm:

- **Thời gian từ nhấn Chơi đến frame đầu tiên có thể điều khiển**, tính bằng đồng hồ thực.
- **Thời gian từng giai đoạn**: kiểm tra, tải tài nguyên, scene chuẩn bị, activation, gameplay ready.
- **p50/p95/p99 của thời gian tải** nếu có đủ số lần đo; một phép đo đơn lẻ không phản ánh được tính ổn định.
- **Đỉnh bộ nhớ khi chuyển scene**: có thể cao hơn nhiều so với bộ nhớ ổn định vì tài nguyên scene cũ và mới cùng tồn tại trong giai đoạn chuyển tiếp.
- **Số lỗi, số lần retry, tỷ lệ hoàn tất** và các bước phục hồi thực tế.
- **Mức phản hồi của UI**: thanh tiến độ/spinner có còn cập nhật, nút có phản hồi và có hiển thị đúng thông báo khi tải chậm hay không.

### 8.1. Các kịch bản kiểm thử cần có

1. **Thành công nhanh:** scene nhỏ, kiểm tra UI không nháy quá mức hoặc trì hoãn không cần thiết.
2. **Thành công chậm:** thiết bị yếu hoặc scene nhiều tài nguyên, kiểm tra spinner/progress không đứng và không báo hoàn tất sớm.
3. **Scene cấu hình sai:** đặt tên scene không có trong Scene List, kiểm tra thông báo và nút Retry/Quay về.
4. **Bấm nút lặp:** nhấn Chơi nhiều lần liên tiếp; chỉ có một operation được tạo.
5. **Tạm dừng/khôi phục ứng dụng:** trên mobile, bấm Home, quay lại, xoay màn hình hoặc gặp thông báo hệ điều hành; quan sát UI và vòng đời app.
6. **Tải nhiều lần:** quay menu và tải gameplay lặp lại, kiểm tra scene/asset có bị giữ trong bộ nhớ, event có bị đăng ký trùng.
7. **Mạng lỗi:** chỉ khi dự án có tải online; thử mất mạng giữa chừng, tốc độ chậm, service timeout và retry có giới hạn.
8. **Gameplay chưa ready:** giả lập khởi tạo player chậm, xác nhận không cho điều khiển trước khi các phụ thuộc thiết yếu hợp lệ.
9. **Chạm giới hạn tài nguyên:** đo bộ nhớ, nhiệt và frame time trên thiết bị sát cấu hình tối thiểu, bảo đảm không cần một loading UI quá nặng.

Lúc kiểm thử, phân biệt tình huống có thể **giả lập trong Editor** với tình huống cần **thiết bị thực**. Ví dụ cắt mạng có thể tạo test download, nhưng lỗi hệ điều hành đóng ứng dụng vì thiếu bộ nhớ thường cần đo trên phần cứng và log chuyên dụng.

## 9. Bài thực hành: thiết kế loading screen cho một game Unity

### 9.1. Tình huống

Giả sử trò chơi 3D có ba scene: `MainMenu`, `Loading` và `ForestLevel`. Khi người chơi bấm **Bắt đầu** từ MainMenu, game cần hiển thị tiến độ tải scene `ForestLevel`; sau khi scene kích hoạt, hệ thống tạo người chơi và camera rồi mới bật điều khiển.

Để tự tính toán, một lượt đo giả định cho thấy:

- Tải dữ liệu cần thiết: **2 giây** (có chỉ số tiến độ đo được).
- Chuẩn bị scene: **5 giây** (sử dụng `LoadSceneAsync`).
- Kích hoạt scene và chuẩn bị gameplay: **1,5 giây**.
- Tổng thời gian đến khi điều khiển được: **8,5 giây** theo giả định các công đoạn này nối tiếp và không chồng lấp.
- UI thiết kế dùng trọng số minh họa: **20% tải dữ liệu**, **60% chuẩn bị scene**, **20% khởi tạo gameplay**.

Ở một thời điểm, giai đoạn tải dữ liệu đã xong (`p1=1`), `AsyncOperation.progress=0,45`, chưa bắt đầu khởi tạo gameplay (`p3=0`). Giả sử nhóm chuẩn hóa giai đoạn chuẩn bị scene bằng `p2 = progress / 0,9`.

**Câu hỏi:**

1. Tính `p2` và phần trăm tổng hợp UI tại thời điểm đó. Giá trị này có nghĩa là bao nhiêu phần trăm **thời gian thực** đã trôi qua không?
2. Khi `AsyncOperation.progress=0,9` nhưng `allowSceneActivation=false`, có thể cho người chơi vào điều khiển chưa? Vì sao?
3. Thiết kế ba thông điệp UI phù hợp cho các trạng thái: đang tải bình thường, tiến độ không đổi suốt 20 giây, và API tải qua mạng xác nhận timeout.
4. Người chơi nhấn nút Quay lại khi `LoadSceneAsync` đã chờ ở 0,9. Có nên hiểu `allowSceneActivation=false` là đã hủy việc tải và ngay lập tức gọi một `LoadSceneAsync` khác không?
5. Khi load `ForestLevel` hoàn tất nhưng chưa spawn player, nên đo và phát tín hiệu “gameplay ready” từ đâu? Đề xuất một kiểm thử để phát hiện việc UI ẩn quá sớm.

### 9.2. Gợi ý tự đối chiếu

**Câu 1.** `p2=0,45/0,9=0,5`. Tiến độ tổng hợp = `0,20×1 + 0,60×0,5 + 0,20×0 = 0,50`, tức **50% theo trọng số hiển thị**. Đây không chắc là 50% thời gian thực. Nếu các giai đoạn không chồng lấp như giả định, mốc đo này chỉ chứng minh phần tải dữ liệu đã xong và chuẩn bị scene đã đạt một mức tiến độ API; không suy ra chính xác số giây còn lại từ `p2`.

**Câu 2.** Chưa. 0,9 khi khóa activation thường là mốc **sẵn sàng kích hoạt**, `isDone` vẫn `false`; sau khi cho kích hoạt còn phải chờ hệ thống gameplay của dự án báo sẵn sàng.

**Câu 3.** Ví dụ: “Đang tải Rừng Sương Mù…”; “Tải lâu hơn dự kiến. Vui lòng chờ thêm.”; “Không tải được dữ liệu mạng. Kiểm tra kết nối và thử lại.” Thông báo cuối chỉ hiện khi API đã **xác nhận lỗi** và retry thật sự có đường thực hiện.

**Câu 4.** Không. `allowSceneActivation=false` không hủy operation; việc chờ tại 0,9 còn có thể chặn tác vụ async khác. Cần điều phối cho operation đi tới trạng thái an toàn và quản lý chuyển cảnh, thay vì phát thêm request tải chồng chéo.

**Câu 5.** Coordinator hoặc controller của `ForestLevel` xác nhận nhân vật được spawn, camera có target, dữ liệu gameplay hợp lệ và input sẵn sàng, rồi gửi tín hiệu ready cho UI/manager còn sống. Một kiểm thử hữu ích là cố ý trì hoãn quá trình spawn 3 giây sau khi scene kích hoạt: UI tải phải còn che (nếu thiết kế dùng persistent loading) hoặc UI nội bộ của ForestLevel phải tiếp tục báo trạng thái, không cho điều khiển hay hiển thị màn trống.

### 9.3. Checklist nghiệm thu

- Đã chọn được kiến trúc overlay hoặc loading scene phù hợp với `Single`/`Additive`.
- Không lẫn **tiến độ của Unity** với **phần trăm thực của toàn bộ game**; xử lý đúng mốc 0,9 và `isDone`.
- Có trạng thái `Loading`, `Activating`, `Ready`, `Failed` rõ ràng và thông điệp người chơi hiểu được.
- Phân biệt **tải chậm**, **request thất bại** và **gameplay chưa sẵn sàng**.
- Chỉ cho retry/cancel khi thật sự có cơ chế an toàn; không tạo nhiều operation trùng lặp.
- Có phép đo thời gian đến gameplay ready và đỉnh bộ nhớ trên thiết bị đích, không chỉ đo trong Unity Editor.

**Kết quả cần đạt:** người học thiết kế được màn hình tải Unity có phản hồi UX rõ ràng, sử dụng đúng `SceneManager.LoadSceneAsync` và trạng thái activation, trình bày tiến độ có ý nghĩa, tổ chức điểm bàn giao sang scene đích, xử lý thất bại/retry theo khả năng API và kiểm thử thời gian tải, bộ nhớ, khả năng phục hồi trên thiết bị thật.
