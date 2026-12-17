# Hỗ trợ đổi phím, kích thước chữ và tương phản

Trong một trò chơi Unity, người chơi có thể thuận tay trái, chỉ sử dụng một tay, chơi với gamepad hoặc cần chữ lớn hơn để đọc rõ trên TV. Nếu nút **Nhảy** bị khóa cứng ở Space, lời thoại chỉ đọc được ở cỡ chữ mặc định và nút **Xác nhận** có chữ xám nhạt trên nền xám, trò chơi có thể chạy đúng về kỹ thuật nhưng **khó hoặc không thể sử dụng** đối với một phần người chơi.

Bài thuộc chương **Bản địa hóa và tiếp cận** của **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, lập trình hành vi C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Chúng ta xây một màn **Accessibility Settings** có ba nhóm chức năng thực tế:

1. **Đổi phím/nút điều khiển** bằng Unity **Input System**: xem binding hiện tại, thu nhận phím mới, hủy thao tác, phát hiện trùng phím, khôi phục mặc định và lưu theo hồ sơ người chơi.
2. **Tăng kích thước chữ** trong TextMeshPro (TMP): chọn từ 100% tới 200%, giữ bố cục có thể co giãn, không cắt hoặc tự thu chữ về mức khó đọc.
3. **Chuyển chế độ tương phản cao**: dùng palette rõ ràng, kiểm tỷ lệ tương phản, giữ focus/selection và không chỉ dựa vào màu để truyền đạt thông tin.

Các ví dụ tập trung vào **uGUI (Canvas, Button, Slider, Toggle) + TextMeshPro + Input System + PlayerInput**. Dự án dùng UI Toolkit có hệ style/theme khác; kiến trúc tùy chọn và kiểm thử vẫn áp dụng được nhưng **không chép nguyên mã uGUI sang UI Toolkit**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `InputAction`, `InputBinding`, `InputActionAsset`, `PlayerInput.actions` và **binding override**.
- Tạo thao tác đổi phím với `PerformInteractiveRebinding`, chỉ nhắm **một binding cụ thể**, kể cả **part binding** của tổ hợp WASD.
- Chặn phím bị dành riêng cho Back/Cancel, kiểm trùng binding theo **action map/control scheme**, và xử lý hủy/khôi phục mà không làm mất quyền điều khiển.
- Gọi `Dispose()` cho `RebindingOperation`, tránh để một operation còn lắng nghe sau khi màn Settings đóng.
- Lưu/đọc binding overrides bằng `SaveBindingOverridesAsJson`/`LoadBindingOverridesFromJson`; không sửa trực tiếp file `.inputactions` runtime.
- Tổ chức một dịch vụ lưu **text scale** và **high contrast** cùng các overrides, có **Reset Defaults** và phân biệt lưu cục bộ với profile cloud.
- Áp dụng tỷ lệ chữ dựa trên cỡ gốc TMP, **không nhân dồn** sau mỗi lần đổi Scene/Enable.
- Thiết kế bố cục cho văn bản 200% với localization, wrap, scroll, safe area, keyboard/gamepad focus và subtitle.
- Tính tỷ lệ tương phản theo độ sáng tương đối, biết mốc tham khảo **4,5:1** cho chữ thường, **3:1** cho chữ lớn và thành phần UI quan trọng.
- Kiểm tra các tùy chọn trên nhiều thiết bị, độ phân giải, ngôn ngữ và trạng thái game pause/scene transition.

## 2. Ba nhu cầu khác nhau nhưng phải hoạt động cùng nhau

Một màn Settings chỉ đạt yêu cầu khi người chơi **vẫn điều khiển được chính màn Settings sau khi đổi phím**, **đọc được nút xác nhận sau khi tăng chữ**, và **nhìn ra nút nào đang được chọn sau khi bật tương phản cao**.

| Nhu cầu | Tính năng | Điều dễ sai |
| --- | --- | --- |
| Khả năng vận động | Đổi phím Jump, Interact, Crouch, di chuyển WASD/gamepad. | Hai hành động cần dùng đồng thời cùng một nút; phím Cancel bị chiếm mất. |
| Thị lực / khoảng cách xem | Cỡ chữ 100–200%, chữ phụ đề/UI lớn. | Text overflow; Auto Size tự thu lại; vùng bấm không lớn theo. |
| Phân biệt màu/độ tương phản | Chủ đề tối–sáng hoặc tương phản cao, viền focus rõ. | Chỉ thay màu chữ nhưng nền động vẫn không đủ độ tương phản. |
| Bản địa hóa | Chuỗi dịch, định dạng số, font fallback. | Tiếng Việt thiếu dấu; tiếng Đức dài hơn; ngắt dòng sai. |
| Điều hướng | Chuột, bàn phím, gamepad và touch. | Không còn đường thoát Settings; focus không rõ. |

### 2.1. Phân biệt quyền truy cập với cảm giác gameplay

**Accessibility setting là lựa chọn của người chơi**, không nên bị game tự ghi đè vì thay Scene. Tuy nhiên, mỗi trò chơi vẫn cần xác định giới hạn rõ ràng: ví dụ **Jump** có thể là nút gamepad phía dưới và **Pause** luôn phải có ít nhất một đường truy cập. Nếu thay đổi binding ảnh hưởng gameplay nhiều người chơi hoặc macro, quyền xác thực của server vẫn phải giữ nguyên; client rebind **chỉ đổi cách phát sinh input**, không thay luật authoritative.

## 3. Kiến trúc Settings xuyên Scene

Đề xuất dùng ba vai trò độc lập:

```mermaid
flowchart LR
    P["AccessibilityPreferences<br/>giữ TextScale / HighContrast / bindings"]
    B["AccessibleRebindRow<br/>thu phím, Cancel, kiểm conflict"]
    V["AccessibleUIPresentation<br/>áp TMP font size + palette"]
    I["PlayerInput.actions<br/>per local player"]
    S["PlayerPrefs<br/>lưu tùy chọn phi nhạy cảm"]
    P --> B
    P --> V
    P --> I
    P --> S
```

| Thành phần | Sở hữu điều gì? | Khi đổi Scene |
| --- | --- | --- |
| `AccessibilityPreferences` | Tỷ lệ chữ, chế độ tương phản, action overrides **của một local player**; sự kiện thông báo đổi Settings. | Có thể giữ qua Scene (service) hoặc tạo lại, đọc cùng profile key từ lưu trữ. |
| `AccessibleRebindRow` | Một hàng Settings gắn với action path và binding index; `RebindingOperation` khi đang thu phím. | Hủy/Dispose operation khi UI đóng, không giữ reference tới Button đã hủy. |
| `AccessibleUIPresentation` | Mảng label/surface của **một Canvas/Scene**, cỡ chữ và màu gốc. | Mỗi Scene tự đăng ký sự kiện và áp lại cài đặt khi bật. |
| `PlayerInput` | Bản actions runtime mà người chơi hiện tại thực sự sử dụng. | Không chỉnh nhầm `InputActionAsset` gốc dùng chung cho người chơi khác. |
| `PlayerPrefs` | Lưu lựa chọn cục bộ bằng khóa có version/profile ID. | Giữ qua lần chạy; **không mã hóa**, không tự đồng bộ cloud. |

**Quan trọng với split-screen:** mỗi `PlayerInput` có thể dùng bản copy của InputActionAsset, nên rebind phải nhắm **`playerInput.actions` của đúng người chơi**, không sửa một shared asset rồi tưởng rằng mọi runtime instance đã thay đổi. Nếu có hai local profiles, phải dùng **profile key khác nhau** và tách giao diện Settings/owner.

## 4. Phần A — Thiết lập Input System có thể đổi phím

### 4.1. Tạo Input Actions

1. Trong **Package Manager**, cài **Input System** tương thích Unity version. Bật **Active Input Handling** phù hợp dự án; khi Editor yêu cầu, khởi động lại.
2. Tạo `GameControls.inputactions` với map **Gameplay** và map **UI**. Map Gameplay có:
   - `Move` (Value/Vector2): tổ hợp **2D Vector** gồm Up, Down, Left, Right trên keyboard và một binding `<Gamepad>/leftStick`.
   - `Jump` (Button): ví dụ `<Keyboard>/space` và `<Gamepad>/buttonSouth`.
   - `Interact` (Button): ví dụ `<Keyboard>/e` và `<Gamepad>/buttonWest`.
   - `Pause` (Button): ví dụ `<Keyboard>/escape` và `<Gamepad>/start`.
3. Map UI cần có Navigate, Submit, Cancel, Point/Click theo cấu hình `InputSystemUIInputModule`. Đảm bảo một đường **Cancel/Back có thể hoạt động ngay cả khi một gameplay action tạm bị Disable**.
4. Gắn `PlayerInput` đúng action asset/runtime player. Đặt Default Action Map theo thiết kế game.
5. Gắn EventSystem có `InputSystemUIInputModule`. **Không để song song nhiều EventSystem/UI input modules gây hai lần click**.

### 4.2. Binding index và 2D Vector composite

| Loại binding | Ví dụ | Có rebind trực tiếp không? |
| --- | --- | --- |
| Binding thường của Jump | `<Keyboard>/space` | Có, nhắm đúng index. |
| Binding gamepad Jump | `<Gamepad>/buttonSouth` | Có, nhắm binding riêng. |
| **Composite root** Move 2D Vector | `2DVector` | **Không** gọi `PerformInteractiveRebinding(rootIndex)`. |
| **Part binding** Move Up | `<Keyboard>/w` | Có, rebind part index tương ứng. |
| Move Down/Left/Right | `<Keyboard>/s`, `a`, `d` | Rebind từng part với index riêng. |

**Không hardcode “Move Up luôn là index 1” cho mọi asset.** Người thiết kế có thể thêm binding hoặc đổi thứ tự trong `.inputactions`. Trong bản demo, mỗi hàng UI giữ `actionPath + bindingIndex` đã kiểm tại Inspector. Sản phẩm nên lưu **binding ID**/lookup theo group và kiểm sau khi thay asset, thay vì dựa mãi vào số thứ tự.

### 4.3. Quy tắc cho nút thoát an toàn

- Nút **Cancel của UI** không được mất chức năng trong lúc gameplay Jump đang rebind.
- Nên giữ một **đường thoát bằng chuột/touch**, một **nút Back riêng trên gamepad** và phím Esc trên keyboard theo thiết kế.
- Khi đang thu phím, tạm Disable **chính action mục tiêu** để nút mới không đồng thời kích hoạt gameplay; không Disable toàn bộ UI map.
- **Esc** nên dùng để **hủy** rebind keyboard, không đồng thời trở thành phím mới cho Jump. Với gamepad, ví dụ dùng `buttonEast` để hủy. Điều này là **chính sách của bài lab**, không phải bố trí bắt buộc trên mọi gamepad.
- Xung đột với hành động trong **cùng map và cùng control scheme** phải được xử lý; các map khác (Gameplay/UI) cũng cần kiểm **phím dành riêng toàn cục**.

## 5. Code 1 — `AccessibilityPreferences.cs`: lưu tùy chọn và runtime overrides

Script này sở hữu cấu hình của **một local player**. Dùng `PlayerPrefs` để giữ các lựa chọn không nhạy cảm. `profileId` cần duy nhất trong phạm vi thiết bị nếu game có nhiều người chơi cục bộ.

```csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class AccessibilityPreferences : MonoBehaviour
{
    [SerializeField] private PlayerInput playerInput;
    [SerializeField] private string profileId = "player-1";

    public event Action Changed;

    public float TextScale { get; private set; } = 1f;
    public bool HighContrast { get; private set; }

    public InputActionAsset Actions =>
        playerInput != null ? playerInput.actions : null;

    private string Prefix =>
        "gameunity.access.v1." + profileId + ".";

    private void Start()
    {
        // PlayerInput runtime actions đã khởi tạo,
        // không sửa trực tiếp asset dùng chung.
        Load();
    }

    public void Load()
    {
        TextScale = Mathf.Clamp(
            PlayerPrefs.GetFloat(Prefix + "textScale", 1f),
            1f, 2f);
        HighContrast =
            PlayerPrefs.GetInt(Prefix + "highContrast", 0) == 1;

        if (Actions != null)
        {
            Actions.RemoveAllBindingOverrides();
            string json = PlayerPrefs.GetString(
                Prefix + "bindings", string.Empty);

            if (!string.IsNullOrEmpty(json))
            {
                try
                {
                    Actions.LoadBindingOverridesFromJson(json);
                }
                catch (Exception exception)
                {
                    // Không để JSON cũ/hỏng khóa gameplay.
                    Actions.RemoveAllBindingOverrides();
                    Debug.LogWarning(
                        "Không đọc được binding overrides: " +
                        exception.Message, this);
                }
            }
        }

        Changed?.Invoke();
    }

    // Gắn Slider.onValueChanged vào method này.
    public void SetTextScale(float scale)
    {
        float next = Mathf.Clamp(scale, 1f, 2f);
        if (Mathf.Approximately(TextScale, next))
            return;

        TextScale = next;
        Changed?.Invoke();
    }

    // Gắn Toggle.onValueChanged vào method này.
    public void SetHighContrast(bool value)
    {
        if (HighContrast == value)
            return;

        HighContrast = value;
        Changed?.Invoke();
    }

    public void Save()
    {
        PlayerPrefs.SetFloat(Prefix + "textScale", TextScale);
        PlayerPrefs.SetInt(
            Prefix + "highContrast", HighContrast ? 1 : 0);

        if (Actions != null)
        {
            string json =
                Actions.SaveBindingOverridesAsJson();
            PlayerPrefs.SetString(Prefix + "bindings", json);
        }

        // Gọi khi người chơi xác nhận, không mỗi pixel
        // của Slider để tránh thao tác lưu quá dày.
        PlayerPrefs.Save();
    }

    public void SaveBindingsAndRefresh()
    {
        Save();
        Changed?.Invoke();
    }

    public void ResetDefaults()
    {
        if (Actions != null)
            Actions.RemoveAllBindingOverrides();

        TextScale = 1f;
        HighContrast = false;
        Changed?.Invoke();
        Save();
    }
}
```

### 5.1. Ý nghĩa vòng đời

`Load()` đọc tỷ lệ chữ, chế độ tương phản và binding overrides khi service bắt đầu. `SetTextScale/SetHighContrast` cập nhật **preview ngay**; `Save()` ghi ra lưu trữ khi người dùng chọn **Áp dụng** hoặc khi màn Settings đóng có chủ đích. `ResetDefaults()` khôi phục cả ba nhóm và lưu. Khi scene khác có UI presentation riêng, nó đăng ký `Changed` và áp lại cấu hình.

**Giới hạn để tránh hiểu nhầm:**

- `PlayerPrefs` **không an toàn cho secrets/passwords**; chỉ lưu tùy chọn. Muốn cloud sync, tạo cơ chế đăng nhập, version, conflict resolution và quyền riêng tư riêng.
- `LoadBindingOverridesFromJson` dựa vào **binding IDs** và cấu trúc actions. Khi đổi asset ở phiên bản game mới, cần **migration hoặc fallback**, test không để người chơi mất nút điều khiển.
- Khi **đang rebind**, không bấm Reset hay chuyển hồ sơ người chơi trong lúc operation còn chạy: phải **Cancel/Dispose** trước.
- Dự án có **nhiều PlayerInput** phải tạo service/khóa riêng cho từng local player. Code demo chưa xử lý việc **đăng nhập/đăng xuất và chuyển profile trong cùng Scene**.
- Nếu muốn **Cancel các thay đổi chưa áp dụng**, cần giữ bản snapshot của textScale/highContrast/binding JSON trước khi mở màn, rồi phục hồi khi bấm Cancel. Bài demo sử dụng **preview ngay, Save khi Apply, Reset mặc định**; không giả bộ có rollback hoàn chỉnh.

## 6. Code 2 — `AccessibleRebindRow.cs`: ghi nút mới an toàn

Gắn một instance script vào **một hàng UI** (ví dụ Jump/Keyboard). Mỗi hàng chỉ sửa **một binding index** của action trong `PlayerInput.actions`. Đoạn code có **Cancel**, **Restore Previous**, kiểm trùng **trong cùng action map** và giải phóng `RebindingOperation` để không leak.

```csharp
using System;
using TMPro;
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class AccessibleRebindRow : MonoBehaviour
{
    [SerializeField] private AccessibilityPreferences preferences;
    [SerializeField] private string actionPath = "Gameplay/Jump";
    [SerializeField, Min(0)] private int bindingIndex;
    [SerializeField] private TMP_Text bindingLabel;
    [SerializeField] private TMP_Text feedbackLabel;

    [Header("Choose one device category or leave empty")]
    [SerializeField] private string devicePath = "<Keyboard>";

    private InputAction action;
    private bool wasEnabled;
    private string oldOverridePath;
    private InputActionRebindingExtensions.RebindingOperation operation;

    private void OnEnable()
    {
        if (preferences != null)
            preferences.Changed += RefreshLabel;
        RefreshLabel();
    }

    private void OnDisable()
    {
        CancelRebind();
        if (preferences != null)
            preferences.Changed -= RefreshLabel;
    }

    public void BeginRebind()
    {
        if (operation != null || preferences == null ||
            preferences.Actions == null)
            return;

        InputAction candidate =
            preferences.Actions.FindAction(actionPath, false);
        if (candidate == null ||
            bindingIndex < 0 ||
            bindingIndex >= candidate.bindings.Count ||
            candidate.bindings[bindingIndex].isComposite)
        {
            Feedback("Action hoặc binding index không hợp lệ.");
            return;
        }

        action = candidate;
        wasEnabled = action.enabled;
        oldOverridePath = action.bindings[bindingIndex].overridePath;

        // Chỉ tắt action mục tiêu; UI Cancel còn hoạt động.
        if (wasEnabled)
            action.Disable();

        try
        {
            string cancelPath =
                devicePath == "<Gamepad>"
                    ? "<Gamepad>/buttonEast"
                    : "<Keyboard>/escape";

            var pending = action
                .PerformInteractiveRebinding(bindingIndex)
                .WithCancelingThrough(cancelPath)
                .WithControlsExcluding("<Pointer>/position")
                .WithControlsExcluding("<Pointer>/delta")
                .WithControlsExcluding(
                    "<Pointer>/{PrimaryAction}")
                .OnComplete(OnComplete)
                .OnCancel(OnCancel);

            // Một hàng Keyboard chỉ nhận Keyboard,
            // một hàng Gamepad chỉ nhận Gamepad.
            if (!string.IsNullOrEmpty(devicePath))
                pending.WithControlsHavingToMatchPath(devicePath);

            operation = pending;
            operation.Start();
            Feedback("Nhấn nút mới hoặc chọn Hủy.");
        }
        catch (Exception exception)
        {
            Feedback("Không thể bắt đầu đổi phím: " +
                     exception.Message);
            FinishOperation();
        }
    }

    private void OnComplete(
        InputActionRebindingExtensions.RebindingOperation pending)
    {
        string newPath =
            action.bindings[bindingIndex].effectivePath;

        bool reserved =
            string.Equals(newPath, "<Keyboard>/escape",
                StringComparison.OrdinalIgnoreCase) ||
            string.Equals(newPath, "<Gamepad>/buttonEast",
                StringComparison.OrdinalIgnoreCase);

        if (string.IsNullOrEmpty(newPath) ||
            reserved ||
            HasConflict(newPath))
        {
            RestorePrevious();
            Feedback("Nút trùng hoặc dành riêng. Đã hoàn tác.");
        }
        else
        {
            preferences.SaveBindingsAndRefresh();
            Feedback("Đã đổi thành: " +
                action.GetBindingDisplayString(bindingIndex));
        }

        FinishOperation();
        RefreshLabel();
    }

    private void OnCancel(
        InputActionRebindingExtensions.RebindingOperation pending)
    {
        RestorePrevious();
        Feedback("Đã hủy đổi phím.");
        FinishOperation();
        RefreshLabel();
    }

    public void CancelRebind()
    {
        if (operation != null)
            operation.Cancel(); // Kích hoạt OnCancel.
    }

    private void RestorePrevious()
    {
        if (action == null)
            return;

        if (string.IsNullOrEmpty(oldOverridePath))
            action.RemoveBindingOverride(bindingIndex);
        else
            action.ApplyBindingOverride(
                bindingIndex, oldOverridePath);
    }

    private bool HasConflict(string candidatePath)
    {
        if (action == null || action.actionMap == null)
            return false;

        string group = action.bindings[bindingIndex].groups;

        foreach (InputAction other in action.actionMap.actions)
        {
            for (int index = 0; index < other.bindings.Count; index++)
            {
                if (other == action && index == bindingIndex)
                    continue;

                InputBinding binding = other.bindings[index];
                if (binding.isComposite ||
                    !SameGroup(group, binding.groups))
                    continue;

                if (string.Equals(binding.effectivePath,
                    candidatePath, StringComparison.OrdinalIgnoreCase))
                    return true;
            }
        }
        return false;
    }

    // Empty group can apply to all control schemes.
    private static bool SameGroup(string a, string b)
    {
        if (string.IsNullOrEmpty(a) ||
            string.IsNullOrEmpty(b))
            return true;

        string[] left = a.Split(';');
        string[] right = b.Split(';');

        foreach (string x in left)
            foreach (string y in right)
                if (string.Equals(x.Trim(), y.Trim(),
                    StringComparison.OrdinalIgnoreCase))
                    return true;

        return false;
    }

    private void FinishOperation()
    {
        var old = operation;
        operation = null;
        if (old != null)
            old.Dispose();

        if (action != null && wasEnabled)
            action.Enable();

        action = null;
        wasEnabled = false;
    }

    private void RefreshLabel()
    {
        if (bindingLabel == null || preferences == null ||
            preferences.Actions == null)
            return;

        InputAction found =
            preferences.Actions.FindAction(actionPath, false);
        bindingLabel.text =
            found != null &&
            bindingIndex >= 0 &&
            bindingIndex < found.bindings.Count
                ? found.GetBindingDisplayString(bindingIndex)
                : "Chưa cấu hình";
    }

    private void Feedback(string message)
    {
        if (feedbackLabel != null)
            feedbackLabel.text = message;
    }
}
```

### 6.1. Sử dụng script trong Inspector

Với từng hàng UI:

| Hàng | Action Path | Binding Index | Device Path |
| --- | --- | --- | --- |
| Jump – Keyboard | `Gameplay/Jump` | Index của `<Keyboard>/space` | `<Keyboard>` |
| Jump – Gamepad | `Gameplay/Jump` | Index của `<Gamepad>/buttonSouth` | `<Gamepad>` |
| Move Up – Keyboard | `Gameplay/Move` | Index của **Up part** trong `2D Vector` | `<Keyboard>` |
| Interact – Keyboard | `Gameplay/Interact` | Index của `<Keyboard>/e` | `<Keyboard>` |

Các chỉ số phải **đọc từ Input Actions Editor của dự án**; không thể gán cố định một index chung vì asset mỗi game khác nhau. Gắn **Đổi phím → BeginRebind**, **Hủy → CancelRebind**. Có thể bật/tắt nhóm UI để người dùng không bấm **Reset** trong lúc operation đang chạy.

### 6.2. Giới hạn quan trọng của bản kiểm trùng

Code kiểm **effectivePath trùng đúng chuỗi** trong **cùng action map** và **những binding group giao nhau**. Đây là **lớp phòng vệ tối thiểu**, chưa giải quyết mọi cách ánh xạ phức tạp:

- Phím/modifier composites (Ctrl+K), các đường dẫn input alias/physical keyboard layouts và các controls khác nhau có thể cùng thao tác thực tế.
- Hai action ở **hai map khác nhau nhưng active cùng lúc** (Gameplay + UI) có thể dùng cùng phím và gây hành vi không mong muốn.
- Các binding mask/control schemes áp dụng thực tế và nhiều thiết bị cùng loại có thể đòi quy tắc khác.
- Một game có thể **cho phép trùng** hai hành động không thể dùng đồng thời hoặc cố ý dùng chung nút; đó là chính sách thiết kế, không phải lỗi bắt buộc.
- `Escape`/`buttonEast` được bài lab dành riêng; trên gamepad khác, cách xác định nút Back có thể khác và cần hiển thị hướng dẫn theo layout.

Với sản phẩm hoàn chỉnh, cần **kiểm conflict theo tập action maps đang active**, binding group/mask và device pairing, kèm UI cho người chơi chọn **Giữ, Hoán đổi, Hủy** theo chính sách. Đừng âm thầm cướp nút Back hoặc làm biến mất đường điều khiển UI.

### 6.3. Vì sao phải Dispose RebindingOperation?

`PerformInteractiveRebinding` tạo một operation lắng nghe Input System. **Nó không tự biến mất chỉ vì GameObject Button đóng**. Nếu không Dispose khi Complete, Cancel hoặc OnDisable, có thể giữ các subscriptions/unmanaged memory và khiến lần sau bấm nút bị xử lý hai lần. Bài lab giữ đúng **một operation cho một hàng** và Dispose khi kết thúc. <https://docs.unity.cn/Packages/com.unity.inputsystem@1.6/manual/ActionBindings.html>

## 7. Phần B — Tăng chữ mà không phá giao diện

Đổi `TMP_Text.fontSize` có vẻ đơn giản, nhưng một nút chứa hai từ ở 18 pt có thể thành **hai dòng** khi tăng lên 36 pt; nút cố định chiều cao 40 px sẽ cắt phần dưới. Dịch tiếng Việt có dấu hoặc các ngôn ngữ có từ dài lại càng dễ bộc lộ lỗi.

### 7.1. Nguyên tắc thiết kế

- **Nhân từ cỡ gốc**, ví dụ `18 × 1,5 = 27`, không lặp `fontSize *= 1,5` khi OnEnable gây phóng đại theo mỗi lần mở Settings.
- Cho phép **ít nhất một khoảng tùy chỉnh hữu ích**, bài lab dùng **100–200%** ở Slider. Mốc 200% là **tham chiếu từ WCAG cho resize text trên web**, không phải chứng nhận tự động cho game UI.
- `TMP_Text.enableAutoSizing` có thể **tự giảm cỡ chữ** để vừa khung; nếu mục tiêu là hỗ trợ nhìn rõ, tránh để Auto Size âm thầm đưa chữ về nhỏ hơn lựa chọn của người chơi. Tốt hơn là **mở rộng hoặc scroll layout**.
- Dùng `Vertical Layout Group`, `Content Size Fitter`, `Layout Element` hoặc layout co giãn hợp lý; tránh xây cây layout gây vòng dependency và rebuild liên tục.
- Đối với màn có nhiều văn bản, sử dụng **ScrollRect** và giới hạn chiều rộng; không kéo dài toàn UI tràn ra ngoài Safe Area.
- `CanvasScaler` và accessibility text scale xử lý **hai vấn đề khác nhau**: CanvasScaler cho độ phân giải/tỷ lệ màn hình, còn text scale là **lựa chọn đọc chữ của người chơi**.

| Thành phần UI | Khi chữ tăng 200% | Cách tránh cắt |
| --- | --- | --- |
| Button có label | Label có thể wrap thành hai dòng. | Minimum height / preferred size, padding theo chiều dọc. |
| Dialogue/subtitle | Một câu cần nhiều dòng hơn. | Khung có giới hạn nhưng đủ chỗ, scroll/advance theo người dùng. |
| Inventory tooltip | Nội dung dài làm che vật khác. | Tooltip có vùng cuộn và anchor tránh mép màn. |
| Settings list | Danh sách dài hơn màn hình. | ScrollRect + focus điều hướng gamepad nhìn thấy được. |
| HUD nhỏ ở góc | Có thể che gameplay. | Tách HUD scale/caption size và tùy chọn bố cục. |
| Text thay đổi ngôn ngữ | Độ dài không ổn định. | Fallback fonts có glyph, test actual localized strings. |

### 7.2. Phần phụ đề phải được xem riêng

Nhiều game dùng một cỡ chữ cho UI nhưng cần một lựa chọn độc lập cho **subtitles/captions**, vì người chơi cần đọc lời thoại trong khi vẫn điều khiển. Bài demo gộp text scale để ngắn gọn, nhưng code sản phẩm nên phân biệt **UiTextScale** và **SubtitleTextScale**, đồng thời cho phép nền mờ/đậm sau phụ đề. Không bảo đảm phụ đề dễ đọc chỉ vì menu Settings đã đạt tương phản.

## 8. Phần C — Tương phản: tính, kiểm và không chỉ dùng màu

Tương phản là mức chênh lệch **độ sáng tương đối** giữa hai màu hiển thị. Công thức của **WCAG** dùng các giá trị sRGB đã chuyển về linear light:

\[
C=\frac{L_{\mathrm{lighter}}+0.05}{L_{\mathrm{darker}}+0.05}.
\]

Với một kênh sRGB `c` chuẩn hóa từ 0 tới 1:

\[
c_\mathrm{linear}=
\begin{cases}
c/12.92, & c\le 0.04045,\\
((c+0.055)/1.055)^{2.4}, & c>0.04045.
\end{cases}
\]

\[
L = 0.2126R_\mathrm{linear}
  + 0.7152G_\mathrm{linear}
  + 0.0722B_\mathrm{linear}.
\]

**Ví dụ:** đen `#000000` trên trắng `#FFFFFF` có tỷ lệ **21:1**; chữ xám `#777777` trên trắng khoảng **4,48:1**, *thấp hơn một chút* so với 4,5:1 cho chữ thường. Chỉ nhìn “màu khá sáng” là không đủ.

### 8.1. Các mốc thực hành

| Loại nội dung | Tỷ lệ tham chiếu | Diễn giải |
| --- | --- | --- |
| Chữ thường | **Ít nhất 4,5:1** | WCAG 2.2 SC 1.4.3 (AA). |
| Chữ lớn | **Ít nhất 3:1** | WCAG 2.2 SC 1.4.3; “large text” có điều kiện riêng. |
| Viền/nút/đối tượng UI thiết yếu | **Ít nhất 3:1** đối với màu kề liên quan | WCAG 2.2 SC 1.4.11 Non-text Contrast. |
| Tương phản nâng cao | **7:1** cho chữ thường | Mốc WCAG AAA tham khảo; không phải yêu cầu tối thiểu cho mọi trò chơi. |
| Không chỉ dựa vào màu | Có **nhãn, biểu tượng, pattern hoặc trạng thái rõ** | Ví dụ HP thấp có cả chữ và biểu tượng, không chỉ màu đỏ. |

**WCAG là tiêu chuẩn hướng dẫn cho nội dung web**; dùng các tỷ lệ làm **tham chiếu kỹ thuật hữu ích** khi xây game UI, **không tự tuyên bố game đã đạt chứng nhận WCAG** chỉ nhờ màu sắc. Trong Unity, phải kiểm **kết quả đã render** sau alpha blending, overlay, post-processing/HDR và nền động; màu hex trong Inspector chưa chắc là màu pixel cuối.

### 8.2. Chế độ tương phản cao cho bài lab

| Vai trò | Palette mặc định minh họa | Palette tương phản cao |
| --- | --- | --- |
| Background của panel | Màu đang thiết kế trong Prefab | **Đen #000000** |
| Chữ chính | Màu đang thiết kế | **Trắng #FFFFFF** |
| Focus outline | Màu đang thiết kế | Vàng sáng **#FFD54A** trên nền đen |
| Error/Warning | Icon + chữ + màu | **Icon + chữ rõ**; không chỉ dùng màu |
| Disabled state | Màu xám có thể quá mờ | Có nhãn/biểu tượng disabled, vẫn phân biệt trạng thái |

Không áp màu trắng vào **tất cả Graphic** mà bỏ qua bố cục: nếu nền của button cũng chuyển thành trắng thì chữ trắng biến mất. Tách arrays **text**, **surfaces** và **focus borders** có thứ tự rõ ràng; đối tượng nào cần palette riêng phải cấu hình/kiểm thử riêng.

## 9. Code 3 — `AccessibleUIPresentation.cs`: áp chữ và palette

Script đặt trên một Canvas/UI subtree. Nó **ghi nhớ font size và màu gốc một lần trong Awake**, đăng ký `Changed` và áp tỷ lệ tuyệt đối thay vì nhân dồn. Mọi màn Settings, Shop, Pause, Dialogue có thể có **một instance riêng**.

```csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class AccessibleUIPresentation : MonoBehaviour
{
    [SerializeField] private AccessibilityPreferences preferences;
    [SerializeField] private TMP_Text[] texts;
    [SerializeField] private Graphic[] panelSurfaces;
    [SerializeField] private Graphic[] focusBorders;

    private float[] baseFontSizes;
    private Color[] baseTextColors;
    private Color[] basePanelColors;
    private Color[] baseFocusColors;

    private readonly Color highText = Color.white;
    private readonly Color highBackground = Color.black;
    private readonly Color highFocus =
        new Color(1f, 0.835f, 0.29f, 1f);

    private void Awake()
    {
        baseFontSizes = new float[texts.Length];
        baseTextColors = new Color[texts.Length];
        for (int i = 0; i < texts.Length; i++)
        {
            if (texts[i] == null)
                continue;
            baseFontSizes[i] = texts[i].fontSize;
            baseTextColors[i] = texts[i].color;
        }

        basePanelColors = CaptureColors(panelSurfaces);
        baseFocusColors = CaptureColors(focusBorders);
    }

    private static Color[] CaptureColors(Graphic[] graphics)
    {
        Color[] colors = new Color[graphics.Length];
        for (int i = 0; i < graphics.Length; i++)
            if (graphics[i] != null)
                colors[i] = graphics[i].color;
        return colors;
    }

    private void OnEnable()
    {
        if (preferences != null)
            preferences.Changed += Apply;
        Apply();
    }

    private void OnDisable()
    {
        if (preferences != null)
            preferences.Changed -= Apply;
    }

    public void Apply()
    {
        float scale = preferences != null
            ? preferences.TextScale : 1f;
        bool high = preferences != null &&
                    preferences.HighContrast;

        for (int i = 0; i < texts.Length; i++)
        {
            TMP_Text label = texts[i];
            if (label == null)
                continue;

            // Không: label.fontSize *= scale.
            label.fontSize = baseFontSizes[i] * scale;
            label.color = high
                ? highText : baseTextColors[i];
        }

        ApplyColors(
            panelSurfaces, basePanelColors,
            high ? highBackground : (Color?)null);

        ApplyColors(
            focusBorders, baseFocusColors,
            high ? highFocus : (Color?)null);
    }

    private static void ApplyColors(
        Graphic[] graphics,
        Color[] originals,
        Color? overrideColor)
    {
        for (int i = 0; i < graphics.Length; i++)
        {
            if (graphics[i] == null)
                continue;
            graphics[i].color = overrideColor ??
                                originals[i];
        }
    }
}
```

### 9.1. Những lựa chọn cố ý trong code

- **Baseline trong `Awake`** tránh lỗi mở Settings ba lần rồi `fontSize *= 1.5` thành 18 → 27 → 40,5 → 60,75.
- **Subscription trong `OnEnable` / unsubscribe trong `OnDisable`** tránh giữ callback tới UI của Scene đã hủy.
- Nếu bật **TMP Auto Size**, cỡ chữ hiển thị có thể co lại; trong những label cần đảm bảo chọn 200%, nên **tắt Auto Size trong Inspector và thiết kế layout cho nhiều dòng**.
- Mã không tự thay `RectTransform.sizeDelta`/kích thước vùng bấm. Đây là trách nhiệm prefab/layout riêng; kiểm **preferred height, padding, ScrollRect và Button hit area**.
- Không đưa **cùng Graphic** vào nhiều mảng màu có ý nghĩa mâu thuẫn; một `TMP_Text` đồng thời nằm trong `panelSurfaces` sẽ bị overwrite màu.
- Mỗi Scene/prefab mới cần **đăng ký các text/surface** của nó hoặc dùng hệ style manager phức tạp hơn. Mã không tự quét mọi `TMP_Text` trong game, vì quét runtime vô hạn dễ sai và tốn chi phí.
- Các label cần màu ngữ nghĩa (warning, error, success) nên có **style role riêng**, không đồng loạt trắng nếu như vậy mất ngữ nghĩa; luôn hiển thị biểu tượng/nhãn cùng màu.

## 10. Code 4 — Bộ kiểm tỷ lệ tương phản

Để tránh quyết định chỉ bằng cảm giác, dùng helper sRGB. Đầu vào là **màu sRGB đã chuẩn hóa** (ví dụ tạo từ mã màu hex), **không phải màu RGB linearized** được lấy tùy tiện từ một shader. Khi dùng `Project Settings > Color Space = Linear`, hãy đảm bảo phép tính nhận **giá trị sRGB ban đầu** thay vì lấy lại các giá trị linear đang ở hệ khác.

Tạo `Assets/Scripts/Accessibility/ContrastMath.cs`:

```csharp
using UnityEngine;

public static class ContrastMath
{
    private static float ToLinear(float channel)
    {
        channel = Mathf.Clamp01(channel);
        return channel <= 0.04045f
            ? channel / 12.92f
            : Mathf.Pow(
                (channel + 0.055f) / 1.055f, 2.4f);
    }

    public static float RelativeLuminance(Color srgb)
    {
        float r = ToLinear(srgb.r);
        float g = ToLinear(srgb.g);
        float b = ToLinear(srgb.b);

        return 0.2126f * r +
               0.7152f * g +
               0.0722f * b;
    }

    public static float Ratio(Color foreground, Color background)
    {
        float a = RelativeLuminance(foreground);
        float b = RelativeLuminance(background);
        float lighter = Mathf.Max(a, b);
        float darker = Mathf.Min(a, b);
        return (lighter + 0.05f) / (darker + 0.05f);
    }
}
```

Ví dụ: `ContrastMath.Ratio(Color.white, Color.black)` gần bằng **21**. Nếu một màu dùng alpha 0,5 trên background ảnh động, helper **không tự compositing alpha**; phải xác định **màu pixel sau pha trộn** rồi mới đánh giá. Ngoài ra, **viền focus**, icon và Button selected/highlight states cần được đo riêng, không chỉ đo chữ tĩnh trong screenshot menu.

## 11. Lắp màn Settings hoàn chỉnh

Tạo Scene `AccessibilitySettingsLab` (hoặc một Prefab overlay trong main menu):

```text
AccessibilitySettingsLab
├── EventSystem + InputSystemUIInputModule
├── Player (PlayerInput + AccessibilityPreferences)
└── Canvas (CanvasScaler, GraphicRaycaster)
    ├── SettingsPanel (AccessibleUIPresentation)
    │   ├── RebindRows (ScrollRect)
    │   │   ├── JumpKeyboardRow (AccessibleRebindRow)
    │   │   ├── JumpGamepadRow (AccessibleRebindRow)
    │   │   ├── MoveUpRow (AccessibleRebindRow)
    │   │   └── InteractRow (AccessibleRebindRow)
    │   ├── TextScaleSlider (1.0 - 2.0)
    │   ├── HighContrastToggle
    │   ├── ApplyButton
    │   ├── ResetDefaultsButton
    │   ├── CancelRebindButton
    │   └── PreviewArea
    └── BackButton
```

### 11.1. Các kết nối Inspector

1. **PlayerInput** trỏ tới `GameControls.inputactions` và chạy cùng UI Input Module. Gán instance `PlayerInput` vào `AccessibilityPreferences`.
2. `TextScaleSlider`: Min **1**, Max **2**, bước tùy chọn 0,25; `onValueChanged(float)` → `AccessibilityPreferences.SetTextScale`. Ban đầu hiển thị `TextScale` đã Load, không ép slider về 1 sau khi Settings đã tải.
3. `HighContrastToggle`: `onValueChanged(bool)` → `SetHighContrast`. Set trạng thái ban đầu từ `HighContrast`, tránh vòng callback ghi đè dữ liệu vừa load; với UI runtime có thể dùng `SetIsOnWithoutNotify` và `Slider.SetValueWithoutNotify` khi đồng bộ.
4. `ApplyButton` → `AccessibilityPreferences.Save`.
5. `ResetDefaultsButton` → **Cancel tất cả rebind đang chạy trước**, sau đó `ResetDefaults`; đồng bộ lại Slider/Toggle/label trên màn.
6. Mỗi row `AccessibleRebindRow` có `actionPath` và `bindingIndex` đúng với **runtime InputAction**. `BindingLabel` hiển thị `GetBindingDisplayString`.
7. `AccessibleUIPresentation` nhận toàn bộ labels, panel backgrounds và focus borders; **không đưa một Graphic vào hai nhóm màu đối lập**.
8. Canvas có `CanvasScaler > Scale With Screen Size` với reference resolution phù hợp game. TextScale vẫn được áp **độc lập**.
9. `BackButton` luôn hiển thị, có vùng bấm đủ rộng và điều hướng bằng keyboard/gamepad. Khi rebind đang nghe input, nút Back cần **hủy operation trước khi rời Settings**.

### 11.2. Lưu thay đổi khi đổi Scene

Ví dụ quy trình:

```text
Vào Settings
    |
Load profile đã lưu (khi service bắt đầu)
    |
Preview: remap / text 150% / high contrast
    |
Apply -> Preferences.Save()
    |
Chuyển Scene -> UI mới OnEnable -> Apply(settings hiện tại)
    |
Thoát game -> Mở lại -> Load cùng profileId
```

Đối với các Scene không giữ `AccessibilityPreferences` xuyên suốt, tạo service mới với **cùng profile key** rồi Load trước khi bắt đầu gameplay, và đảm bảo PlayerInput sử dụng đúng bản actions. Không cần một singleton toàn cục nếu lifecycle service rõ ràng; nếu dùng `DontDestroyOnLoad`, phải tránh tạo bản sao service/PlayerInput khi quay về menu.

## 12. Bản địa hóa kết hợp với cỡ chữ và nút hiển thị

Một trò chơi có **Localization package** nên đưa chuỗi Settings vào **String Table** với keys, ví dụ:

| Key | Tiếng Việt | Tiếng Anh | Kiểm thử |
| --- | --- | --- | --- |
| `settings.access.title` | Khả năng tiếp cận | Accessibility | Không cắt trong 200%. |
| `settings.controls.jump` | Nhảy | Jump | Binding label nằm cùng hàng. |
| `settings.controls.rebind` | Đổi phím | Rebind | Có thể điều hướng bằng gamepad. |
| `settings.text.scale` | Cỡ chữ | Text size | Slider 100–200%. |
| `settings.contrast.high` | Tương phản cao | High contrast | Toggle + focus rõ. |
| `settings.rebind.cancel` | Hủy đổi phím | Cancel rebinding | Không phụ thuộc một nút duy nhất. |
| `settings.reset` | Khôi phục mặc định | Reset defaults | Có confirmation nếu cần. |

Các string literal tiếng Việt trong mã demo là **placeholder để giải thích**; khi phát hành nên thay bằng **localized strings** và quản lý fallback locale. Label binding từ `GetBindingDisplayString` có thể phản ánh keyboard/gamepad layout theo Input System; muốn giao diện hoàn toàn bản địa hóa, dùng display-name override/translation phù hợp package và kiểm trên thiết bị.

### 12.1. Glyph và font fallback

- Font **TextMeshPro Font Asset** phải có các ký tự tiếng Việt: `Ă Â Đ Ê Ô Ơ Ư ă â đ ê ô ơ ư` và dấu thanh kết hợp; với dynamic atlas cần kiểm behavior khi chạy trên thiết bị.
- Khi có CJK/Arabic/Thai, cần font fallback phù hợp, line breaking và directionality/RTL adapter chuyên biệt; không giả định mọi locale có thể hiển thị bằng một atlas Latin.
- Với cỡ chữ 200%, các dấu tiếng Việt không được bị cắt ở đỉnh/dưới dòng; kiểm **line spacing**, masking và Content Size Fitter.
- Tránh hardcode văn bản có độ dài cố định rồi dùng `SetText` để cắt chuỗi bằng số ký tự. Không dùng dấu “…” như giải pháp duy nhất khi văn bản quan trọng.
- Thay locale trong runtime có thể thay chiều cao/chiều dài text; UI presentation phải cho phép layout reflow mà không nhân dồn font sizes.

## 13. Test strategy: đúng chức năng, không mất đường thao tác

### 13.1. Ma trận kiểm thử đề xuất

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| A01 | Rebind Jump từ Space sang J. | Gameplay Jump dùng J, label hiển thị J. |
| A02 | Bấm Esc khi chờ keyboard rebind. | Hủy, giữ binding cũ, operation Dispose. |
| A03 | Đóng Settings giữa lúc đang thu phím. | Không còn operation nghe input; action khôi phục enabled state. |
| A04 | Chọn phím đã dùng cho Interact cùng control scheme. | Hàng báo conflict và hoàn tác theo policy bài lab. |
| A05 | Bấm đổi Move Up vào composite root. | Không được phép; phải chọn Up part index. |
| A06 | Rebind Jump gamepad. | Chỉ bắt nút gamepad theo device path; nút Cancel gamepad vẫn hoạt động. |
| A07 | Rút gamepad khi rebind đang chờ. | Không treo UI; có đường Cancel bằng UI/thiết bị khác. |
| A08 | Hai local players có cấu hình khác nhau. | Mỗi PlayerInput/profile chỉ nhận đúng overrides của mình. |
| A09 | Apply, thoát game và mở lại. | Binding, text scale và contrast load đúng. |
| A10 | Reset Defaults. | Cả ba nhóm về mặc định; không mất Back/Cancel. |
| A11 | TextScale = 100%, 150%, 200%. | Không nhân dồn sau mỗi lần OnEnable; font size đúng cỡ gốc × scale. |
| A12 | Đổi locale tiếng Việt/Anh, văn bản dài. | Glyph đầy đủ, không clipped/overflow. |
| A13 | 16:9, 16:10, ultrawide, màn nhỏ, safe area. | Menu có ScrollRect, nút và focus luôn tới được. |
| A14 | Tăng chữ lên 200% rồi điều hướng gamepad. | Focus không lạc khỏi vùng nhìn; Button vẫn bấm được. |
| A15 | Tương phản cao trên panel đen. | Chữ trắng rõ, focus border nhìn thấy; thông tin không chỉ bằng màu. |
| A16 | UI có alpha và nền gameplay sáng/tối. | Tỷ lệ tương phản được đo trên **pixel cuối**, không chỉ màu source. |
| A17 | Mất focus hoặc chuyển Scene khi đang chọn Rebind. | Operation hủy/Dispose; không còn nhấn nút gây gameplay ngẫu nhiên. |
| A18 | Gameplay paused với `Time.timeScale=0`. | Menu Settings vẫn thao tác và hiển thị thông tin đúng. |
| A19 | Bật/tắt high contrast 50 lần. | Không leak material instance, UI event listener hoặc tăng GC liên tục. |
| A20 | Chạy Player build trên target. | Cài đặt hoạt động như Editor; font fallback/controls đúng thiết bị. |

### 13.2. Kiểm tự động và kiểm thủ công

**Edit Mode test** có thể kiểm `ContrastMath` và logic lưu/khôi phục state được tách khỏi MonoBehaviour. **Play Mode test** kiểm scene lifecycle, Button/Slider events, reset, action binding. **Device test** vẫn cần cho gamepad glyphs, keyboard layout, hệ thống nhập liệu, screen reader/safe area và trải nghiệm thực ở TV/mobile.

Ví dụ Edit Mode test cho phép đo màu:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class AccessibilityContrastTests
{
    [Test]
    public void BlackWhiteContrast_IsTwentyOne()
    {
        float ratio =
            ContrastMath.Ratio(Color.black, Color.white);
        Assert.That(ratio, Is.EqualTo(21f).Within(0.01f));
    }

    [Test]
    public void SameColorContrast_IsOne()
    {
        Color gray = new Color(0.5f, 0.5f, 0.5f);
        float ratio = ContrastMath.Ratio(gray, gray);
        Assert.That(ratio, Is.EqualTo(1f).Within(0.01f));
    }
}
```

**Test tỷ lệ màu không thay được review hình ảnh cuối.** Vùng text của TextMeshPro có khử răng cưa, outline, shadow, material và alpha blending; các pixel biên glyph có mức sáng khác phần lõi. Hãy xem chữ trong bố cục thật, đảm bảo đạt **khả năng đọc**, không đánh giá một pixel viền antialiasing như toàn bộ text.

## 14. Tối ưu trải nghiệm và hiệu năng

Đổi Settings thường không diễn ra mỗi frame, nên **ưu tiên hành vi đúng và rõ** trước micro-optimization. Tuy vậy:

- Không `FindObjectsOfType<TMP_Text>()` mỗi `Update` để đổi kích thước chữ; lưu danh sách tham chiếu hoặc có registry theo UI subtree.
- Không gọi `PlayerPrefs.Save()` ở mọi sự kiện kéo Slider/Update; lưu khi Apply/đóng Settings hoặc theo cơ chế debounce được kiểm chứng.
- Thay `TMP_Text.fontSize` có thể làm phát sinh **Canvas layout rebuild**; chỉ thực hiện khi giá trị thay đổi, không mỗi frame.
- Bật/tắt theme có thể làm dirty Graphic và Canvas; phân tầng Canvas HUD/Settings để hạn chế rebuild toàn bộ.
- Tránh tạo `new Material` cho từng chữ khi chỉ cần đổi `TMP_Text.color`. Các TMP materials dùng chung/instances có quyền sở hữu riêng.
- Khi đổi Locale hoặc Font Asset, kiểm dynamic atlas population và fallback memory trên Player; một vài ký tự thiếu không nên làm spam log liên tục.
- Tạo UI preview với các trạng thái **normal, hovered, selected, pressed, disabled**; màu tương phản cao chỉ cho normal state là chưa đủ.

Đo **Profiler UI/CPU Usage**, GC Alloc và frame p95 trên thiết bị đích khi mở màn Settings, đổi chữ 100 → 200%, đổi locale và bật/tắt contrast nhiều lần. Nếu trễ một frame trong Settings do rebuild hiếm khi xảy ra có thể chấp nhận; nhưng việc rebind để lại listener gây memory leak hoặc mất phím thoát **không thể chấp nhận**.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Rebind không nhận phím. | Sai action path/bindingIndex, action map không active, device filter quá hẹp. | Kiểm `PlayerInput.actions` và binding index thực. |
| Đổi phím xong vẫn nhảy bằng nút cũ. | Gameplay đang đọc `Input.GetKeyDown` thay vì Input Action, hoặc đọc bản asset khác. | Dùng Input System action của PlayerInput đúng instance. |
| Rebind làm mất UI Back. | Đổi nhầm binding UI/reserved hoặc disable toàn bộ map. | Giữ UI Cancel độc lập, chặn nút dành riêng. |
| Rebind thu ngay cú click chuột bắt đầu. | Pointer primary action không bị loại khi capture. | Exclude `<Pointer>/{PrimaryAction}` và đợi input mới. |
| Rebind Move báo invalid composite. | Nhắm `2DVector` root thay vì part. | Chọn Up/Down/Left/Right binding riêng. |
| Một phím gây hai hành động. | Same effectivePath, các maps active cùng lúc hoặc composite overlap. | Quét conflict đúng action maps/schemes, cung cấp swap/cancel UX. |
| Reset Defaults không cập nhật label. | UI không đăng ký `Changed` hoặc dùng cached display. | Refresh display string khi restore; kiểm event lifecycle. |
| Mở lại game mất tùy chọn. | Không gọi Save, key/profile ID khác, actions mới không load overrides. | Kiểm PlayerPrefs prefix, `LoadBindingOverridesFromJson`, asset migration. |
| Multiplayer local players dùng chung phím mới. | Rebind trên shared InputActionAsset. | Nhắm `PlayerInput.actions` theo từng local player và profile. |
| TextScale 150% rồi 200% thành 300%. | Nhân dồn `fontSize *= scale`. | Lưu baseFontSize một lần rồi áp `base × scale`. |
| Chữ tự thu nhỏ dù slider 200%. | TMP Auto Size đang bật hoặc layout cắt. | Tắt auto-shrink cho nội dung quan trọng; cho wrap/scroll. |
| Chữ tiếng Việt mất dấu. | TMP Font Asset thiếu glyph hoặc fallback không đúng. | Font fallback/dynamic atlas và kiểm build target. |
| Nút bị cắt khi tăng chữ. | RectTransform cao cố định, Mask/ContentSize không phù hợp. | Preferred sizes, padding, ScrollRect và safe area. |
| Tương phản cao vẫn khó đọc. | Nền động/alpha/shadow khiến pixel cuối giảm contrast. | Đo màu sau compositing, thêm nền đặc cho văn bản. |
| Focus biến mất ở theme đen. | Selection outline chung màu nền hoặc chỉ phân biệt bằng màu. | Vẽ viền/symbol rõ, kiểm gamepad focus states. |
| Đổi theme làm UI chớp/rác. | Mỗi lần tạo Material mới hoặc đổi toàn Canvas liên tục. | Reuse graphics/palette, chỉ apply khi setting đổi. |
| PlayerPrefs bị hỏng sau update. | Schema/version của binding action đã đổi, key cũ không khớp. | Try/catch, fallback default, migration & regression test. |
| Đổi Settings khi Pause không hiệu lực. | UI dùng scaled coroutine hoặc gameplay giữ riêng input map. | Kiểm EventSystem/UI map và cập nhật không phụ thuộc TimeScale. |

**Thứ tự debug hiệu quả:** **PlayerInput/action path → binding index/effectivePath → rebind operation lifecycle → load/save JSON → TMP base size/layout → rendered contrast → Player build trên thiết bị đích**. Không sửa font size khi lỗi gốc là Input Action không hề dùng trong gameplay.

## 16. Bài tập tự kiểm tra

Các tình huống **độc lập**. Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Composite

`Move` dùng 2D Vector composite gồm W/A/S/D. Người chơi muốn đổi phím **Up** thành mũi tên lên. Bạn gọi `PerformInteractiveRebinding` trên composite root hay part binding? Vì sao?

### Bài 2 — Hai người chơi cùng máy

Hai `PlayerInput` sử dụng cùng input action asset gốc nhưng có runtime instances riêng. Người chơi 1 đổi Jump từ Space sang J. Phải sửa và lưu ở đâu để người chơi 2 không tự đổi theo?

### Bài 3 — Hủy rebind

Người chơi bấm **Đổi phím**, sau đó bấm Esc. Những bước nào cần thực hiện về binding cũ, enabled state và memory của `RebindingOperation`?

### Bài 4 — Trùng phím

Jump và Interact trong cùng Gameplay map/control scheme đang dùng hai nút khác nhau. Người chơi chọn cùng phím E cho Jump. Nêu hai chính sách hợp lý, và tại sao không nên im lặng chấp nhận trùng trong mọi game.

### Bài 5 — Nhân tỷ lệ chữ

Label gốc 18 pt. Khi người chơi chọn 150%, phải là bao nhiêu? Sau khi mở lại Settings 3 lần, cỡ chữ nên là bao nhiêu nếu vẫn chọn 150%?

### Bài 6 — Auto Size

Người chơi chọn 200%, nhưng TMP vẫn hiển thị chữ nhỏ trong một button cao cố định. Cần kiểm gì trước? Vì sao đặt `fontSize=36` chưa chắc đủ?

### Bài 7 — Tương phản đen trắng

Tỷ lệ tương phản của chữ trắng `#FFFFFF` trên nền đen `#000000` là bao nhiêu? Có đáp ứng mốc 4,5:1 cho chữ thường không?

### Bài 8 — Chữ xám trên trắng

Mã màu chữ `#777777` trên nền trắng `#FFFFFF` có tỷ lệ khoảng 4,48:1. Nếu mục tiêu mốc 4,5:1 cho chữ thường, PASS hay FAIL? Có được làm tròn 4,48 lên 4,5 để tuyên bố đạt không?

### Bài 9 — Không chỉ dùng màu

Một vật phẩm có trạng thái “Không thể dùng” chỉ thể hiện bằng cách chuyển nút từ xanh sang đỏ. Đề xuất ít nhất hai cách thể hiện bổ sung cho người khó phân biệt màu.

### Bài 10 — Lưu cấu hình

Người chơi đổi Jump, chọn chữ 200% và bật tương phản cao. Trò chơi đổi Scene rồi mở lại. Nêu những thứ phải lưu/khôi phục và hai ca cần kiểm khi thay InputActionAsset ở bản cập nhật game.

### Tự đối chiếu

1. **Bài 1:** Rebind **Up part binding**, không phải composite root. Root đại diện tổ hợp Vector2 và không thể dùng trực tiếp như một nút đơn.
2. **Bài 2:** Sửa **`playerInput.actions` của người chơi 1**, lưu binding overrides theo `profileId` riêng; không sửa asset gốc hoặc dùng chung key.
3. **Bài 3:** Giữ/restore `overridePath` cũ, re-enable action nếu trước đó active, `Cancel` rồi `Dispose` operation, refresh label.
4. **Bài 4:** Có thể **từ chối + hoàn tác**, hoặc **hoán đổi binding** có xác nhận và bảo đảm không mất UI Back. Trùng nút có thể kích hai hành động xung đột.
5. **Bài 5:** `18 × 1,5 = 27 pt`. Sau ba lần mở vẫn **27 pt**, vì lấy base × scale chứ không nhân dồn.
6. **Bài 6:** Kiểm `enableAutoSizing`, min/max size, RectTransform/mask, Layout Group và ScrollRect. TMP có thể tự co chữ hoặc bị cắt trong vùng cao cố định.
7. **Bài 7:** **21:1**, vượt 4,5:1.
8. **Bài 8:** **FAIL** so với mốc 4,5:1; không làm tròn ngưỡng để đánh dấu đạt.
9. **Bài 9:** Thêm **icon khóa**, nhãn “Không thể dùng”, tooltip lý do và trạng thái disabled rõ; không chỉ dựa vào xanh/đỏ.
10. **Bài 10:** Lưu `TextScale`, `HighContrast` và JSON binding overrides cho đúng local profile; Load khi service/player khởi tạo, mỗi Scene UI apply. Kiểm **binding IDs/migration** và **phím Back không mất** sau cập nhật asset.

## 17. Checklist bàn giao và tài liệu tham khảo

- [ ] Game sử dụng **Input System actions thật**, không có đường `Input.GetKey` cứng còn chi phối gameplay được rebind.
- [ ] Các hàng UI gắn **đúng PlayerInput runtime**, action path, binding index và control scheme.
- [ ] Move composite được rebind **từng part**, không rebind root.
- [ ] Có Begin/Cancel/Restore/Reset; operation được Dispose ở mọi đường thoát.
- [ ] Không để người chơi mất đường **Back/Cancel** và có phương án khi gamepad bị rút.
- [ ] Có phát hiện conflict và chính sách xử lý rõ, kiểm thêm UI/global maps trong sản phẩm.
- [ ] Binding overrides được serialize/load và version hóa key theo profile; lưu trữ không chứa secrets.
- [ ] TextScale 100–200% dựa trên base font, không nhân dồn khi đổi Scene.
- [ ] TMP glyph/fallback đủ cho locale và văn bản dài, không bị cắt dấu/overflow.
- [ ] Layout cho wrap/scroll, safe area và điều hướng keyboard/gamepad còn hoạt động ở 200%.
- [ ] CanvasScaler xử lý độ phân giải, text scale xử lý lựa chọn người chơi; không nhầm hai lớp.
- [ ] Tương phản cao dùng text/surface/focus roles rõ, không biến chữ và nền thành cùng màu.
- [ ] Đã kiểm tỷ lệ contrast thực sau alpha blending và nền động, không chỉ màu Inspector.
- [ ] Không dùng màu làm tín hiệu duy nhất cho lỗi, trạng thái hoặc nhiệm vụ.
- [ ] Cài đặt được lưu/khôi phục qua Scene và lần chơi, Reset Defaults đúng cả ba nhóm.
- [ ] Có test Edit Mode/Play Mode/Player, gamepad, locale tiếng Việt và tình huống pause/resize.
- [ ] Đã đo UI rebuild, GC và memory khi đổi theme/cỡ chữ nhiều lần, không tạo listener/material leak.

### Tài liệu chính thức và nguồn tiêu chuẩn

- [Unity Input System — Interactive rebinding](https://docs.unity.cn/Packages/com.unity.inputsystem@1.6/manual/ActionBindings.html): rebind, overrides, lưu/khôi phục, composite và Rebinding UI sample.
- [Unity Input System — RebindingOperation API](https://docs.unity.cn/Packages/com.unity.inputsystem@1.6/api/UnityEngine.InputSystem.InputActionRebindingExtensions.RebindingOperation.html): OnComplete/OnCancel, lọc control path và Dispose.
- [Unity Input System — InputActionRebindingExtensions](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/api/UnityEngine.InputSystem.InputActionRebindingExtensions.html): `PerformInteractiveRebinding`, `SaveBindingOverridesAsJson` và `LoadBindingOverridesFromJson`.
- [Unity Input System — PlayerInput](https://docs.unity.cn/Packages/com.unity.inputsystem@1.6/manual/PlayerInput.html): bản actions runtime và local multiplayer.
- [Unity TextMeshPro — TMP_Text API](https://docs.unity3d.com/Packages/com.unity.textmeshpro@3.0/api/TMPro.TMP_Text.html): `fontSize`, `enableAutoSizing` và font configuration.
- [Unity Manual — Canvas Scaler](https://docs.unity3d.com/Manual/script-CanvasScaler.html): Scale With Screen Size và reference resolution.
- [Unity Localization package](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/index.html): String Tables, Localized Strings và quản lý locale.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): SC 1.4.1 Use of Color, 1.4.3 Contrast (Minimum), 1.4.4 Resize Text, 1.4.11 Non-text Contrast.

**Ghi nhớ:** hỗ trợ **đổi phím**, **kích thước chữ** và **tương phản** không phải ba nút rời rạc. Chúng phải phối hợp để người chơi luôn có thể **đọc màn hình, thấy mục đang được chọn và điều khiển menu**. Đổi binding cần được lưu và khôi phục đúng PlayerInput; tăng chữ cần bố cục co giãn; tương phản cao cần đo trên màu hiển thị thật và có tín hiệu không chỉ dựa vào màu.

Trong **GAME_UNITY**, quy trình triển khai là **định nghĩa input actions và fallback Cancel → rebind có kiểm soát → lưu overrides theo profile → áp text scale từ cỡ gốc → kiểm palette tương phản → test trên nhiều locale, độ phân giải và thiết bị → đo lại hiệu năng UI và kiểm vòng đời Scene**. Một màn Accessibility Settings đáng tin cậy là màn mà người chơi **không bao giờ bị mắc kẹt chỉ vì họ đã dùng chính các tùy chọn tiếp cận được cung cấp**.
