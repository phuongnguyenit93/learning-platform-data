# Hỗ trợ đổi phím, độ nhạy và thiết lập theo người chơi trong Unity

Một trò chơi dễ tiếp cận không nên buộc mọi người chơi dùng cùng bàn phím, tay cầm hoặc cùng tốc độ xoay camera. Người chơi PC có thể muốn đổi **Jump từ Space sang J**, người chơi tay cầm muốn giảm độ nhạy cần analog, còn người khác muốn **đảo trục Y** khi nhìn lên/xuống. Khi chơi local multiplayer, mỗi người còn cần giữ thiết lập của **chính mình**, không làm thay đổi điều khiển của người bên cạnh.

Trong chương **Nhập liệu** của module **GAME_UNITY**, bài này hướng dẫn thiết kế tính năng điều chỉnh điều khiển bằng **Unity Input System package**: tổ chức Input Actions, đổi phím ở runtime (*interactive rebinding*), độ nhạy riêng cho chuột/tay cầm, lưu và khôi phục *binding overrides*, cùng cấu hình theo người chơi. Ví dụ kết nối với `MonoBehaviour`, GameObject trong Scene, prefab nhân vật, giao diện thiết lập và vòng đời của trò chơi. Đây là một phần quan trọng của việc phát triển, kiểm thử và phát hành trò chơi trên nhiều thiết bị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Action**, **Binding**, **Control Scheme**, **Binding Override** và **profile thiết lập người chơi**.
2. Cấu hình một Input Action Asset có các action `Move`, `Look`, `Jump`, `Interact` trên bàn phím/chuột và gamepad.
3. Dùng `PerformInteractiveRebinding` để cho người chơi chọn lại control, xử lý composite binding và hủy thao tác đổi phím.
4. Áp dụng độ nhạy, giới hạn giá trị và tùy chọn đảo trục Y, **không nhầm delta chuột với giá trị cần analog**.
5. Lưu và tải riêng **override JSON** bằng API Input System, cùng các thiết lập khác trong một profile có version.
6. Xử lý nhiều `PlayerInput`, chọn đúng thiết bị/profile cho từng người và kiểm tra xung đột binding.
7. Xây dựng giao diện Reset/Save/Cancel dễ hiểu, kiểm thử hành vi khi đổi Scene, ngắt tay cầm và nâng cấp phiên bản game.

## 2. Cơ sở: từ thiết bị đến hành động gameplay

Trong Input System mới, gameplay nên đọc **ý định** từ `InputAction` thay vì luôn kiểm tra một nút cụ thể như `Keyboard.current.spaceKey`. Khi đó, cùng một lệnh Jump có thể nhận từ Space, nút A trên tay cầm hoặc một phím do người chơi tự chọn.

~~~text
Thiết bị vật lý
 ├── Keyboard (Space / J / ...)
 ├── Mouse (delta)
 └── Gamepad (sticks / buttons)
          |
          v
Bindings + Control Schemes
          |
          v
Input Actions: Move, Look, Jump, Interact
          |
          v
Adapter Input trong Player prefab
          |
          v
Logic gameplay: di chuyển, nhảy, tương tác
~~~

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `InputActionAsset` | Tập hợp các Action Map, Action, Binding và Control Scheme được thiết kế trong Editor. | `PlayerControls.inputactions` |
| **Action Map** | Nhóm các action cùng ngữ cảnh; có thể bật/tắt theo màn hình. | `Gameplay`, `UI` |
| **Input Action** | Ý nghĩa của lệnh và kiểu dữ liệu mong đợi. | `Jump` kiểu Button; `Move` kiểu Value/Vector2 |
| **Binding** | Đường dẫn từ một control cụ thể đến action. | `<Keyboard>/space`, `<Gamepad>/buttonSouth` |
| **Composite Binding** | Ghép nhiều control thành một giá trị. | 2D Vector từ W/A/S/D cho `Move` |
| **Control Scheme** | Nhóm thiết bị và binding phù hợp với kiểu điều khiển. | `Keyboard&Mouse`, `Gamepad` |
| **Binding Override** | Thay đổi binding được áp dụng **ở runtime**, không sửa thiết kế gốc. | Space → J cho `Jump` |
| **Player Profile** | Cấu hình lưu cho một người/slot. | Override JSON + mouse sensitivity + gamepad sensitivity + invert Y |

**Phân biệt đặc biệt quan trọng:** đổi binding qua API override **không đồng nghĩa sửa file `.inputactions` gốc**. Nếu không lưu override ở một nơi bền vững, thay đổi có thể mất khi kết thúc phiên chơi. Ngược lại, việc lưu lại cả asset chỉ để nhớ một phím được đổi là không cần thiết.

### 2.1. Chuẩn bị dự án

1. Trong **Package Manager**, bảo đảm dự án có package **Input System**. Tùy phiên bản Unity, khi bật hệ input mới Unity có thể yêu cầu cập nhật **Active Input Handling** trong Player Settings và khởi động lại Editor.
2. Tạo `PlayerControls.inputactions` bằng menu tạo Input Actions, mở Input Actions Editor.
3. Thêm Action Map `Gameplay` và các action như bảng sau.
4. Tạo ít nhất hai Control Scheme: `Keyboard&Mouse` gồm Keyboard + Mouse, và `Gamepad` gồm Gamepad. Gán binding vào nhóm phù hợp.
5. Trong Player prefab, thêm component `PlayerInput`, gán Input Actions Asset, thiết lập Default Map là `Gameplay` và lựa chọn cách nhận sự kiện phù hợp kiến trúc.
6. Nếu làm menu với Unity UI, dùng `EventSystem` và `InputSystemUIInputModule` được cấu hình đúng để tương tác nút/slider qua hệ Input System.

| Action | Action Type / Control Type | Keyboard & Mouse | Gamepad |
| --- | --- | --- | --- |
| `Move` | Value / Vector2 | Composite 2D Vector: W/A/S/D | `<Gamepad>/leftStick` |
| `Look` | Value / Vector2 | `<Mouse>/delta` | `<Gamepad>/rightStick` |
| `Jump` | Button | `<Keyboard>/space` | `<Gamepad>/buttonSouth` |
| `Interact` | Button | `<Keyboard>/e` | `<Gamepad>/buttonWest` |

Các đường dẫn control trong bảng là ví dụ; có thể bổ sung mũi tên bàn phím, nút tay cầm khác, touch hoặc thiết bị hỗ trợ tiếp cận. **Action name, map name và binding layout phải thống nhất với tên mà script tìm kiếm.** Nếu UI có action `Submit` và `Cancel` riêng, tránh khiến người chơi không thể đóng menu khi đang đổi phím.

## 3. Thiết kế dữ liệu thiết lập theo từng người chơi

Nên chia thiết lập làm ba lớp:

| Lớp | Phạm vi | Ví dụ | Nơi sở hữu |
| --- | --- | --- | --- |
| **Default Action Asset** | Mặc định của bản game | Space là Jump, gamepad A là Jump | Asset trong Project |
| **Runtime profile** | Riêng từng người hoặc save slot | Jump = J; chuột 0,6; gamepad 1,3; invert Y | Component/service quản lý input của player |
| **Persisted profile** | Qua các lần chạy game | JSON override, độ nhạy, schema version | PlayerPrefs/file/cloud theo kiến trúc |

**Không để profile 1 và profile 2 cùng ghi một key** như `"input.settings"` nếu mục tiêu là cho mỗi người chơi điều khiển riêng. Trong ví dụ bên dưới, ta dùng `profileId` được cấp từ **save slot**: `local-slot-1` và `local-slot-2`. Trong game có tài khoản, profile ID nên dựa trên định danh người dùng ổn định, không phụ thuộc thứ tự thiết bị cắm vào.

Các ràng buộc đề xuất cho bài thực hành:

- Độ nhạy chuột có hệ số từ **0,1 đến 5**, mặc định **0,5**; đây là hệ số ví dụ cho camera.
- Độ nhạy gamepad có hệ số từ **0,25 đến 3**, mặc định **1**.
- `invertY` mặc định `false`.
- Input settings schema version = **1**.
- Khi dữ liệu lưu thiếu/hỏng/không đúng version, dùng mặc định và ghi log; **không crash vòng khởi động**.
- Nút **Reset to Defaults** chỉ xóa override trong profile hiện hành, không sửa asset mặc định và không reset profile khác.

## 4. Lưu và tải binding override đúng cơ chế Input System

Input System cung cấp các extension method chuyên dùng cho binding override:

~~~csharp
using UnityEngine.InputSystem;

// assetOrPlayerActions là InputActionAsset runtime đang dùng.
string overridesJson =
    assetOrPlayerActions.SaveBindingOverridesAsJson();

assetOrPlayerActions.LoadBindingOverridesFromJson(
    overridesJson, removeExisting: true);

assetOrPlayerActions.RemoveAllBindingOverrides();
~~~

Ý nghĩa:

- `SaveBindingOverridesAsJson()` xuất **những override**, không xuất đầy đủ định nghĩa action asset.
- `LoadBindingOverridesFromJson(json, removeExisting: true)` nạp override và thay tập override đang có; cần tải vào **đúng runtime action asset** của người chơi.
- `RemoveAllBindingOverrides()` bỏ các override runtime, đưa binding trở lại **mặc định đã khai báo trong asset**.

Các override có liên quan tới **action/binding ID**. Nếu cập nhật asset rồi xóa và tạo lại binding làm đổi ID, hồ sơ lưu cũ có thể không ánh xạ được như mong đợi. Vì vậy nên **giữ ID khi chỉnh nội dung**, kiểm tra tương thích khi phát hành bản cập nhật và thiết kế migration hoặc reset có thông báo khi cần.

Không dùng chuỗi JSON này làm dữ liệu để cho người dùng sửa tùy ý trong gameplay. Khi cần hiển thị tên phím, dùng `GetBindingDisplayString(bindingIndex)` sau khi đã tải profile; đây là tên hiển thị thân thiện hơn một control path thô.

## 5. Ví dụ đầy đủ: DTO và controller quản lý profile

Ví dụ sau cố ý tách **serialization** khỏi **logic đọc input**. Một `PlayerInputSettings` gắn với một `PlayerInput` cụ thể sẽ chịu trách nhiệm tải/lưu profile của player đó.

### 5.1. DTO có version

Tạo file **`InputSettingsRecord.cs`**:

~~~csharp
using System;

[Serializable]
public sealed class InputSettingsRecord
{
    public int schemaVersion = 1;
    public string bindingOverridesJson = "";
    public float mouseSensitivity = 0.5f;
    public float gamepadSensitivity = 1f;
    public bool invertY = false;
}
~~~

`[Serializable]` cho phép `JsonUtility` lưu các **field** của DTO. Trường `bindingOverridesJson` là một **chuỗi JSON con** do Input System tạo; `JsonUtility.ToJson` sẽ lưu nó như một chuỗi đã được escape hợp lệ. Ta không cần tự phân tích mảng override.

### 5.2. Hàm validation C# thuần

Tạo file **`SensitivityRules.cs`**:

~~~csharp
using System;

public static class SensitivityRules
{
    public static float ClampFinite(
        float value, float min, float max, float fallback)
    {
        if (min > max ||
            float.IsNaN(min) || float.IsNaN(max) ||
            float.IsInfinity(min) || float.IsInfinity(max))
        {
            throw new ArgumentException("Giới hạn không hợp lệ.");
        }

        if (float.IsNaN(value) || float.IsInfinity(value))
        {
            return fallback;
        }

        return Math.Max(min, Math.Min(max, value));
    }

    // Hướng Y bình thường: đẩy chuột lên thì nhìn lên.
    // Dấu âm dùng cho góc pitch theo cách định nghĩa ở ví dụ camera.
    public static float PitchSign(bool invertY)
    {
        return invertY ? 1f : -1f;
    }
}
~~~

Lớp này không cần GameObject hoặc Scene; các giới hạn truyền từ caller và có thể kiểm thử với số cụ thể. Trong sản phẩm, các hằng `min/max/fallback` nên thống nhất giữa UI Slider, validation khi load và nơi áp dụng thực tế.

### 5.3. Component PlayerInputSettings

Tạo file **`PlayerInputSettings.cs`** trên Player prefab, cùng GameObject với `PlayerInput`:

~~~csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
public sealed class PlayerInputSettings : MonoBehaviour
{
    private const int Schema = 1;
    private const string KeyPrefix = "GAME_UNITY.input.profile.";

    private const float DefaultMouse = 0.5f;
    private const float DefaultGamepad = 1f;

    private PlayerInput owner;
    private string profileId;

    private float mouseSensitivity = DefaultMouse;
    private float gamepadSensitivity = DefaultGamepad;
    private bool invertY;

    public bool HasProfile => !string.IsNullOrEmpty(profileId);
    public float MouseSensitivity => mouseSensitivity;
    public float GamepadSensitivity => gamepadSensitivity;
    public bool InvertY => invertY;

    // Quan trọng: dùng bộ actions của PlayerInput này.
    public InputActionAsset Actions =>
        owner != null ? owner.actions : null;

    private void Awake()
    {
        owner = GetComponent<PlayerInput>();
    }

    public void ConfigureProfile(string stableProfileId)
    {
        if (string.IsNullOrWhiteSpace(stableProfileId))
        {
            throw new ArgumentException(
                "Profile ID không được rỗng.",
                nameof(stableProfileId));
        }

        if (HasProfile && profileId != stableProfileId)
        {
            throw new InvalidOperationException(
                "Profile đã gán; cần hủy phiên trước khi đổi chủ.");
        }

        if (Actions == null)
        {
            throw new InvalidOperationException(
                "PlayerInput chưa có InputActionAsset.");
        }

        profileId = stableProfileId;
        LoadProfile();
    }

    private void ApplyRuntimeDefaults()
    {
        mouseSensitivity = DefaultMouse;
        gamepadSensitivity = DefaultGamepad;
        invertY = false;
    }

    public void LoadProfile()
    {
        if (!HasProfile || Actions == null)
        {
            Debug.LogError("Chưa cấu hình player/profile.", this);
            return;
        }

        // Bắt đầu từ mặc định của phiên bản game hiện tại.
        Actions.RemoveAllBindingOverrides();
        ApplyRuntimeDefaults();

        string saved = PlayerPrefs.GetString(KeyPrefix + profileId, "");
        if (string.IsNullOrEmpty(saved))
        {
            return;
        }

        try
        {
            InputSettingsRecord data =
                JsonUtility.FromJson<InputSettingsRecord>(saved);

            if (data == null || data.schemaVersion != Schema)
            {
                Debug.LogWarning(
                    "Profile schema chưa hỗ trợ; dùng mặc định.",
                    this);
                return;
            }

            // Giá trị 0 cũng có thể là field bị thiếu trong save cũ.
            float savedMouse = data.mouseSensitivity > 0f
                ? data.mouseSensitivity : DefaultMouse;
            float savedGamepad = data.gamepadSensitivity > 0f
                ? data.gamepadSensitivity : DefaultGamepad;

            mouseSensitivity = SensitivityRules.ClampFinite(
                savedMouse, 0.1f, 5f, DefaultMouse);
            gamepadSensitivity = SensitivityRules.ClampFinite(
                savedGamepad, 0.25f, 3f, DefaultGamepad);
            invertY = data.invertY;

            if (!string.IsNullOrEmpty(data.bindingOverridesJson))
            {
                Actions.LoadBindingOverridesFromJson(
                    data.bindingOverridesJson,
                    removeExisting: true);
            }
        }
        catch (Exception error)
        {
            Debug.LogWarning(
                "Không đọc được input profile: " + error.Message,
                this);
            Actions.RemoveAllBindingOverrides();
            ApplyRuntimeDefaults();
        }
    }

    public void SetMouseSensitivity(float requested)
    {
        mouseSensitivity = SensitivityRules.ClampFinite(
            requested, 0.1f, 5f, DefaultMouse);
    }

    public void SetGamepadSensitivity(float requested)
    {
        gamepadSensitivity = SensitivityRules.ClampFinite(
            requested, 0.25f, 3f, DefaultGamepad);
    }

    public void SetInvertY(bool enabled)
    {
        invertY = enabled;
    }

    public void SaveProfile()
    {
        if (!HasProfile || Actions == null)
        {
            Debug.LogError("Chưa có profile để lưu.", this);
            return;
        }

        var data = new InputSettingsRecord
        {
            schemaVersion = Schema,
            mouseSensitivity = mouseSensitivity,
            gamepadSensitivity = gamepadSensitivity,
            invertY = invertY,
            bindingOverridesJson =
                Actions.SaveBindingOverridesAsJson()
        };

        PlayerPrefs.SetString(
            KeyPrefix + profileId,
            JsonUtility.ToJson(data));

        // Ghi khi người chơi bấm Apply/Save, không ghi mỗi frame.
        PlayerPrefs.Save();
    }

    public void ResetToDefaultsAndSave()
    {
        if (!HasProfile || Actions == null)
        {
            return;
        }

        Actions.RemoveAllBindingOverrides();
        ApplyRuntimeDefaults();
        SaveProfile();
    }
}
~~~

**Điểm cần quan sát:**

- `ConfigureProfile(stableProfileId)` phải được hệ thống quản lý player gọi **sau khi `PlayerInput` có bộ actions runtime** và **trước khi gameplay bắt đầu tiêu thụ thiết lập**. Đừng để hai player cùng nhận mặc định một `profileId` trong prefab.
- `LoadProfile()` xóa override cũ **của runtime action asset đang dùng** rồi mới nạp profile đã chọn; nếu load profile khác chồng lên, có thể còn binding của người trước.
- `SetMouseSensitivity` và `SetGamepadSensitivity` kiểm tra NaN/infinity và giữ giá trị trong miền cho phép.
- `SaveProfile()` được gọi khi người chơi xác nhận; `PlayerPrefs` là ví dụ lưu cục bộ đơn giản, **không phải kho bảo mật hoặc cơ chế đồng bộ cloud**.
- `ResetToDefaultsAndSave()` xóa override **chỉ của runtime action asset được tham chiếu** và cập nhật profile đang chọn; nếu nhiều PlayerInput đang vô tình chia sẻ cùng một asset runtime thì thao tác này có thể ảnh hưởng player khác. Cần kiểm tra cách sở hữu action asset khi triển khai local multiplayer.

**Chính sách schema:** ví dụ có version 1 và dùng mặc định nếu khác version. Khi cập nhật game thực tế, bạn nên triển khai migration có kiểm thử để bảo toàn phím/độ nhạy của người chơi, hoặc hiển thị thông báo khi phải reset. Dữ liệu profile không nên tự bị ghi đè trong trường hợp load thất bại mà chưa có quyết định từ người dùng.

## 6. Interactive rebinding: cho người chơi tự chọn lại phím

Input System cung cấp `InputAction.PerformInteractiveRebinding(bindingIndex)`. Thao tác sẽ lắng nghe input kế tiếp phù hợp và áp dụng **binding override** vào action. Nên bắt đầu qua menu riêng, có thông báo “Nhấn phím hoặc nút mới”, có nút **Cancel**, và hiển thị lại control sau khi hoàn thành.

### 6.1. Binding index không giống action index

Một action có thể có nhiều binding:

~~~text
Gameplay/Jump
  binding 0: <Keyboard>/space    [Keyboard&Mouse]
  binding 1: <Gamepad>/buttonSouth [Gamepad]

Gameplay/Move
  binding 0: 2D Vector composite (root)
  binding 1: Up    -> <Keyboard>/w
  binding 2: Down  -> <Keyboard>/s
  binding 3: Left  -> <Keyboard>/a
  binding 4: Right -> <Keyboard>/d
  binding 5: <Gamepad>/leftStick
~~~

Chỉ số này là **minh họa**: thực tế phụ thuộc thứ tự binding trong asset của bạn. Với 2D Vector composite, người chơi phải đổi **một phần của composite** như Up/Down/Left/Right, **không rebind trực tiếp binding root**. Dùng thuộc tính `isComposite` và `isPartOfComposite` để xác định trường hợp.

Nếu menu cấu hình dùng index hardcode, việc kéo binding lên/xuống trong Editor có thể khiến nút “Đổi Jump bàn phím” lại đổi binding Gamepad. Trong sản phẩm nên lưu ID của binding và tìm lại index hiện tại trước khi rebind, hoặc có tool build menu từ metadata của Action Asset.

### 6.2. Script cho nút Rebind

Tạo **`RebindActionButton.cs`** và gắn vào một GameObject UI (ví dụ cạnh nút đổi Jump). Script dưới đây phụ thuộc `PlayerInputSettings` của người chơi đang mở menu.

~~~csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class RebindActionButton : MonoBehaviour
{
    [SerializeField] private PlayerInputSettings settings;
    [SerializeField] private string actionPath = "Gameplay/Jump";
    [SerializeField] private int bindingIndex;

    private InputAction currentAction;
    private bool wasEnabled;
    private InputActionRebindingExtensions.RebindingOperation operation;

    // Gắn vào Button.onClick trong Inspector.
    public void BeginRebind()
    {
        if (operation != null || settings == null ||
            !settings.HasProfile || settings.Actions == null)
        {
            Debug.LogWarning(
                "Rebind đang chạy hoặc chưa cấu hình profile.",
                this);
            return;
        }

        InputAction action = settings.Actions.FindAction(
            actionPath, throwIfNotFound: false);

        if (action == null ||
            bindingIndex < 0 ||
            bindingIndex >= action.bindings.Count)
        {
            Debug.LogError("Action hoặc binding index không hợp lệ.", this);
            return;
        }

        InputBinding binding = action.bindings[bindingIndex];
        if (binding.isComposite)
        {
            Debug.LogWarning(
                "Hãy chọn một phần của composite (Up/Down/Left/Right).",
                this);
            return;
        }

        currentAction = action;
        wasEnabled = action.enabled;
        action.Disable(); // Cần tắt action trong lúc rebinding.

        try
        {
            operation = action.PerformInteractiveRebinding(bindingIndex)
                .WithCancelingThrough("<Keyboard>/escape")
                .WithControlsExcluding("<Pointer>/position")
                .OnComplete(op => FinishRebind(op, true))
                .OnCancel(op => FinishRebind(op, false));

            // Một phần của 2D Vector cần nhận phím/nút, không phải Vector2.
            if (binding.isPartOfComposite)
            {
                operation.WithExpectedControlType("Button");
            }

            operation.Start();
            Debug.Log("Nhấn control mới; Esc để hủy.", this);
        }
        catch (Exception error)
        {
            Debug.LogException(error, this);
            operation?.Dispose();
            operation = null;
            RestoreActionState();
        }
    }

    private void FinishRebind(
        InputActionRebindingExtensions.RebindingOperation completed,
        bool accepted)
    {
        completed.Dispose();
        operation = null;
        RestoreActionState();

        if (accepted)
        {
            settings.SaveProfile();
        }

        Debug.Log(
            accepted
                ? "Đã lưu binding mới: " + GetBindingLabel()
                : "Đã hủy đổi phím.",
            this);
    }

    private void RestoreActionState()
    {
        if (wasEnabled && currentAction != null)
        {
            currentAction.Enable();
        }

        currentAction = null;
    }

    // Có thể gắn vào nút Cancel trên UI.
    public void CancelRebind()
    {
        operation?.Cancel();
    }

    public string GetBindingLabel()
    {
        if (settings == null || settings.Actions == null)
        {
            return "(chưa có profile)";
        }

        InputAction action = settings.Actions.FindAction(
            actionPath, throwIfNotFound: false);

        if (action == null ||
            bindingIndex < 0 ||
            bindingIndex >= action.bindings.Count)
        {
            return "(không tìm thấy binding)";
        }

        return action.GetBindingDisplayString(bindingIndex);
    }

    private void OnDisable()
    {
        // UI bị tắt/chuyển Scene giữa chừng: không giữ operation treo.
        CancelRebind();
    }
}
~~~

**Lưu ý khi dùng script:**

1. `settings` phải trỏ đúng `PlayerInputSettings` của người chơi đang mở menu.
2. `actionPath` như `"Gameplay/Jump"` phải trùng Action Map/Action thực tế.
3. `bindingIndex` là vị trí binding cần thay, không phải player index; hiển thị `GetBindingLabel()` để người chơi nhìn tên phím sau khi load profile hoặc rebind.
4. Binding trong composite phải chọn **phần** có `isPartOfComposite == true`. Phương thức trong ví dụ không tự tạo giao diện cho mọi phần.
5. `Esc` hiện là phím **Cancel**, nên flow mẫu không cho gán Esc làm phím mới. Nếu muốn cho phép gán Esc, cần chọn cơ chế hủy khác, chẳng hạn một nút Cancel riêng.
6. Không đảm bảo giao diện đã chặn mọi control không mong muốn (ví dụ chuột bị click trong lúc chờ, gamepad nhận input từ người khác); nên thêm bộ lọc theo thiết bị/control scheme và xác nhận conflict theo nhu cầu.

### 6.3. Giữ phiên rebind đúng control scheme

Trong game có nhiều nhóm thiết bị, người chơi đang sửa `Jump` của **Keyboard&Mouse** không nên vô tình áp dụng nút Gamepad. Có thể giới hạn tập control ứng viên của `RebindingOperation` theo nhóm binding hoặc đường dẫn control phù hợp, chẳng hạn thêm `WithBindingGroup("Keyboard&Mouse")` khi binding thực sự thuộc nhóm đó.

Không nên đoán tên nhóm: kiểm tra `binding.groups` của action asset và control schemes đã khai báo. Nếu một binding được dùng trong nhiều nhóm hoặc thiết bị là tùy chọn, hãy thiết kế chính sách riêng; tránh chặn thiết bị hợp lệ bằng một bộ lọc quá hẹp.

**Xung đột binding không tự được giải quyết:** nếu người chơi gán cùng phím J cho `Jump` và `Interact` trong cùng action map/nhóm thiết bị, hai hành động có thể cùng kích hoạt. Hệ thống sản phẩm nên định nghĩa một trong các chính sách:

- **Từ chối** binding trùng, giữ phím cũ và thông báo lý do.
- **Đổi chỗ** hai binding khi cùng loại control, nếu tương thích.
- **Cho phép** trùng có chủ đích giữa các action map loại trừ nhau (ví dụ Gameplay và UI), nhưng vẫn cảnh báo khi có xung đột thực tế.

Khi phát hiện conflict, so sánh các **effectivePath** của binding đang dùng, có xét **binding groups**, action map và các phần composite; đừng chỉ so sánh tên action. Với rebind bị từ chối, hãy **khôi phục override cũ** và chỉ lưu profile nếu người chơi chấp nhận kết quả cuối.

## 7. Thiết kế độ nhạy chuột và tay cầm theo đúng đơn vị

Một lỗi phổ biến là nhân cùng một công thức `sensitivity * Time.deltaTime` cho cả chuột và gamepad. **Chuột delta** mô tả độ dịch chuyển thiết bị kể từ lần Input System xử lý đầu vào; **gamepad stick** thường biểu diễn mức nghiêng hiện tại trong khoảng gần [-1, 1]. Hai loại đầu vào có ý nghĩa khác nhau.

### 7.1. Đề xuất đơn vị

| Thiết bị | Giá trị Action `Look` | Cách diễn giải | Phép nhân thời gian |
| --- | --- | --- | --- |
| Mouse | Vector2 `<Mouse>/delta` | Độ dịch chuyển pointer trong kỳ lấy input | **Không** nhân `deltaTime` lần nữa nếu muốn góc theo độ dịch chuyển chuột |
| Gamepad | Vector2 `<Gamepad>/rightStick` | Tỷ lệ nghiêng stick, diễn giải như vận tốc quay mong muốn | Nhân **độ/giây × Time.deltaTime** |
| Touch | Delta/gesture do adapter thiết kế | Tùy thao tác kéo hoặc swipe | Thiết kế và hiệu chỉnh riêng, không tự coi như mouse/gamepad |

Giả sử:

- Base gamepad speed = **180 độ/giây**.
- Player A đặt gamepad sensitivity = **1,5**.
- Người chơi giữ right stick sang phải mức **0,5** trong **1 giây gameplay**.

Khi đó góc quay lý tưởng là `0,5 × 180 × 1,5 × 1 = 135°`. Nếu chỉ giữ 0,5 giây, góc quay lý tưởng là **67,5°**. Khi `Time.timeScale = 0` và dùng `Time.deltaTime`, camera dựa trên game time sẽ không tiếp tục quay; nếu cần camera UI di chuyển khi pause thì phải chọn clock khác có chủ đích.

Với chuột, sensitivity là **hệ số độ/đơn vị delta pointer** trong ví dụ. Giá trị thật cảm nhận còn tùy DPI, hệ điều hành, mouse acceleration, update mode và cách Input System xử lý delta. Vì vậy không thể cam kết cùng con số sensitivity cho cảm giác giống hệt trên mọi máy.

### 7.2. Script camera nhìn theo chuột hoặc gamepad

Tạo **`PlayerLookController.cs`** trên Player prefab, có một `yawRoot` và một `pitchPivot` (pitchPivot nằm dưới yawRoot trong Hierarchy). Yaw xoay ngang quanh Y; pitch xoay dọc quanh X.

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInputSettings))]
public sealed class PlayerLookController : MonoBehaviour
{
    [SerializeField] private Transform yawRoot;
    [SerializeField] private Transform pitchPivot;
    [SerializeField, Min(0f)]
    private float baseGamepadDegreesPerSecond = 180f;
    [SerializeField, Range(1f, 89f)]
    private float maxPitchDegrees = 80f;

    private PlayerInputSettings settings;
    private InputAction lookAction;
    private float yaw;
    private float pitch;

    private void Start()
    {
        settings = GetComponent<PlayerInputSettings>();
        if (settings.Actions != null)
        {
            lookAction = settings.Actions.FindAction(
                "Gameplay/Look", throwIfNotFound: false);
        }
    }

    private void Update()
    {
        if (settings == null || !settings.HasProfile ||
            lookAction == null ||
            yawRoot == null || pitchPivot == null)
        {
            return;
        }

        Vector2 look = lookAction.ReadValue<Vector2>();
        bool fromMouse =
            lookAction.activeControl?.device is Mouse;

        float gain = fromMouse
            ? settings.MouseSensitivity
            : baseGamepadDegreesPerSecond *
              settings.GamepadSensitivity *
              Time.deltaTime;

        yaw += look.x * gain;
        pitch += look.y * gain *
            SensitivityRules.PitchSign(settings.InvertY);

        pitch = Mathf.Clamp(
            pitch, -maxPitchDegrees, maxPitchDegrees);

        yawRoot.localRotation = Quaternion.Euler(0f, yaw, 0f);
        pitchPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f);
    }
}
~~~

Ví dụ dành cho **hai nguồn Look**: Mouse delta và Gamepad rightStick. Nếu game có Touch/gyro hoặc binding `Look` khác, hãy mở rộng nhánh nhận diện thiết bị/đơn vị; không mặc định mọi control không phải Mouse đều là gamepad. `activeControl` có thể bằng `null` khi chưa có control đang điều khiển action; khi giá trị `Look` bằng zero, nhánh còn lại không tạo chuyển động mới.

**Ràng buộc Hierarchy:** trong cấu hình camera FPS điển hình, `yawRoot` có thể là player body, còn `pitchPivot` làm con chứa camera. Nên dùng `localRotation` có chủ đích; nếu camera có controller hoặc animation khác cũng ghi rotation, cần tách trách nhiệm để tránh hai script ghi đè nhau. Đoạn mã không xử lý va chạm camera hay camera follow; nó minh họa chính sách sensitivity/invert Y.

### 7.3. Tránh hai lớp sensitivity chồng lên nhau

Input System còn hỗ trợ **processors** như Deadzone, Scale và Normalize. Nếu trên binding `Look` đã có Scale Vector2, rồi code tiếp tục nhân sensitivity, tổng hiệu ứng có thể bị nhân **hai lần**. Nên chọn rõ:

- **Cách A:** processor xử lý deadzone và chuẩn hóa cơ bản; độ nhạy người chơi áp dụng trong controller.
- **Cách B:** áp dụng mức sensitivity qua processor/binding override có hệ thống; code gameplay không nhân lại cùng hệ số.

Ví dụ dùng **Cách A** để thấy được đơn vị và phân biệt mouse/gamepad. Deadzone nhỏ cho stick giúp giảm drift; quá lớn làm mất điều khiển tinh. Không áp đặt cùng deadzone cho chuột delta.

## 8. Thiết lập theo từng PlayerInput trong local multiplayer

Trong chế độ một người chơi, dự án thường chỉ có một `PlayerInput`. Với local multiplayer, `PlayerInputManager` có thể tạo nhiều Player prefab và gán thiết bị cho từng người. Mỗi `PlayerInput` cần dùng **bộ action instance phù hợp**, đúng cặp thiết bị, đúng profile và đúng UI đang chỉnh.

~~~text
PlayerInputManager
 ├── Player 1 (keyboard + mouse)
 │     ├── PlayerInput.actions
 │     └── PlayerInputSettings(profileId: local-slot-1)
 │
 └── Player 2 (gamepad)
       ├── PlayerInput.actions
       └── PlayerInputSettings(profileId: local-slot-2)

Settings UI của Player 1 -> chỉnh Player 1 actions/profile
Settings UI của Player 2 -> chỉnh Player 2 actions/profile
~~~

Khi nhiều `PlayerInput` cùng xuất phát từ một Input Action Asset, Input System có cơ chế **tạo bản actions riêng khi cần** để phục vụ nhiều player. Tuy vậy, không nên giả định mọi tham chiếu tới **asset gốc** đã được cách ly: một số đường code có thể còn giữ asset chung hoặc một bản runtime đã được chỉnh trước khi player khác tham gia. **Luôn dùng `playerInput.actions` của đúng người chơi**, kiểm tra thời điểm gán/cloning của asset và test việc join theo thứ tự khác nhau. Nếu kiến trúc có nguy cơ một player mang override của người khác, hãy cấp riêng một bản runtime asset trước khi nạp profile, quản lý việc giải phóng và xác minh không chia sẻ trạng thái.

### 8.1. Gắn profile khi người chơi tham gia

Tạo file **`LocalPlayerProfileRouter.cs`** trên GameObject điều phối:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class LocalPlayerProfileRouter : MonoBehaviour
{
    // Gắn vào PlayerInputManager > Player Joined Event
    // khi Notification Behavior = Invoke Unity Events.
    public void HandlePlayerJoined(PlayerInput player)
    {
        if (player == null)
        {
            return;
        }

        PlayerInputSettings settings =
            player.GetComponent<PlayerInputSettings>();

        if (settings == null)
        {
            Debug.LogError(
                "Player prefab thiếu PlayerInputSettings.",
                player);
            return;
        }

        // Chỉ là cách gán slot cho bài thực hành.
        string slotId = "local-slot-" + (player.playerIndex + 1);
        settings.ConfigureProfile(slotId);
    }
}
~~~

Trong Inspector của `PlayerInputManager`, chọn **Notification Behavior = Invoke Unity Events** (hoặc cấu hình callback tương ứng trong phiên bản package) rồi nối `Player Joined Event` tới `HandlePlayerJoined(PlayerInput)`. Nếu làm một người chơi không dùng manager, cần gọi `ConfigureProfile("local-slot-1")` trong bước khởi tạo một player tương đương **trước khi mở menu settings/gameplay**.

**Quan trọng về định danh:** `playerIndex` trong ví dụ phản ánh thứ tự người chơi do runtime quản lý, **không bảo đảm luôn đại diện cùng một người thật**. Trong game thực tế, người chơi nên được gán vào một profile/save slot rõ ràng. Nếu tay cầm A thay tay cầm B hoặc người chơi đổi chỗ, đừng mặc định settings theo `deviceId` là settings của người đó.

### 8.2. Không chỉnh trực tiếp InputSystem.actions chung

Trong script gameplay, có thể lấy action như:

~~~csharp
PlayerInput playerInput = GetComponent<PlayerInput>();
InputAction jump = playerInput.actions.FindAction(
    "Gameplay/Jump", throwIfNotFound: false);
~~~

Tránh dùng một tham chiếu asset toàn cục (như field trong ScriptableObject gốc) để nạp override của cả hai player nếu đang kỳ vọng profile riêng. Người chơi 1 đổi Jump sang J **không được** làm người chơi 2 đổi theo. Tương tự, khi reset profile player 2, không xóa profile player 1.

**Device pairing:** nếu PlayerInputManager cho hai tay cầm tham gia, mỗi PlayerInput phải sở hữu đúng gamepad tương ứng. Khi thiết bị mất kết nối, kiểm tra sự kiện `onDeviceLost` / `onDeviceRegained` hoặc cơ chế thông báo phù hợp của `PlayerInput`, tạm dừng điều khiển hoặc yêu cầu ghép lại thiết bị theo chính sách UI. Binding override thuộc **profile**, không tự chuyển thành một cặp device; đó là hai lớp trách nhiệm khác nhau.

## 9. Giao diện settings: Apply, Cancel, Reset, Restore

Một giao diện thiết lập dễ dùng nên có:

| Thành phần UI | Nhiệm vụ | Hành vi mong đợi |
| --- | --- | --- |
| Nút `Jump: Space` | Mở interactive rebind đúng binding | Hiển thị “Đang chờ phím”, sau đó cập nhật nhãn |
| Nút `Cancel Rebind` | Hủy thao tác đang chờ | Không ghi override mới, khôi phục trạng thái action |
| Slider `Mouse Sensitivity` | Sửa hệ số mouse của profile hiện hành | Giới hạn 0,1–5 và preview theo ý định |
| Slider `Gamepad Sensitivity` | Sửa hệ số gamepad | Giới hạn 0,25–3 |
| Toggle `Invert Y` | Đảo chiều pitch | Không ảnh hưởng chiều yaw |
| Nút `Apply/Save` | Xác nhận cấu hình | Gọi `SaveProfile()`, cập nhật UI |
| Nút `Reset to Defaults` | Về binding/sensitivity mặc định | Có thể yêu cầu xác nhận, chỉ ảnh hưởng profile hiện tại |
| Nút `Back/Cancel Settings` | Rời menu | Phải định nghĩa rõ giữ hay hủy thay đổi chưa lưu |

**Lưu ý mẫu code:** `RebindActionButton` đang **lưu ngay khi rebind hoàn thành**, còn thay đổi Slider/Toggle chỉ được lưu khi UI gọi `SaveProfile()`. Vì vậy nút **Back** trong thiết kế mẫu không thể hủy tất cả thay đổi như một giao dịch duy nhất. Nếu sản phẩm muốn **Apply/Cancel đồng nhất**, hãy sửa kiến trúc để giữ **draft settings** và snapshot các binding override cũ, chỉ commit toàn bộ khi Apply; Cancel khôi phục snapshot. Hãy ghi rõ chính sách trên giao diện.

### 9.1. Kết nối UI với component

Với Unity UI Slider, ở sự kiện `On Value Changed (float)` có thể nối tới `PlayerInputSettings.SetMouseSensitivity(float)` hoặc `SetGamepadSensitivity(float)`. Với Toggle, nối `On Value Changed (bool)` tới `SetInvertY(bool)`. Nút Save nối tới `SaveProfile()`; nút Reset tới `ResetToDefaultsAndSave()`.

Khi mở menu, cần lấy các giá trị **đã được load** từ property `MouseSensitivity`, `GamepadSensitivity` và `InvertY` rồi hiển thị lên UI. Hãy tránh việc callback của Slider chạy trong quá trình cập nhật dữ liệu UI và vô tình ghi lại giá trị mặc định: có thể dùng `SetValueWithoutNotify` (với UI component hỗ trợ) khi nạp giá trị vào Slider/Toggle.

Với local multiplayer, menu phải biết **đang sửa player nào**. Đừng kéo cố định `PlayerInputSettings` của Player 1 vào một UI được dùng chung nếu người chơi 2 cũng có thể mở menu. Hãy truyền tham chiếu settings tương ứng cho UI controller khi nó được mở.

### 9.2. Trải nghiệm truy cập và an toàn điều khiển

- Đừng cho người chơi mất tất cả các đường thoát menu sau khi đổi phím; ưu tiên một nút Cancel hoạt động cả bằng chuột lẫn gamepad.
- Hiển thị **control đang dùng** thay vì chỉ hiển thị hành động: “Jump: J”, “Jump: Gamepad South”.
- Cân nhắc hướng dẫn **ấn nút để xác nhận** thay vì tự chấp nhận chuyển động chuột khi người dùng vô tình dịch pointer.
- Cho chỉnh độc lập **X/Y sensitivity**, deadzone, hold/toggle, aim assist hoặc camera inversion nếu trò chơi cần; bài này dùng một hệ số đơn giản để tập trung vào kiến trúc.
- Khi người chơi đổi giữa keyboard/gamepad, hiển thị icon và nhãn phù hợp với `currentControlScheme`; đừng coi tên phím bàn phím là nhãn duy nhất cho mọi thiết bị.
- Bảo đảm đối tượng và action đang **disabled/enabled** đúng sau khi hủy rebind hoặc chuyển Scene. UI Input Module phải tiếp tục hoạt động trong lúc Gameplay action bị tắt để rebind.

## 10. Lưu dữ liệu bền vững và tương thích phiên bản

### 10.1. PlayerPrefs phù hợp cho gì?

`PlayerPrefs` là ví dụ đơn giản để lưu **settings cục bộ**. Nó không mã hóa dữ liệu; người dùng có thể chỉnh dữ liệu tùy nền tảng. Không lưu mật khẩu, token hay thông tin nhạy cảm vào `PlayerPrefs`. Với game nhiều tài khoản hoặc cloud save, có thể thay nơi lưu bằng file/app data service có validation và chính sách đồng bộ rõ ràng.

Chu trình phù hợp:

~~~text
Player chọn profile
     |
     v
Khởi tạo bộ PlayerInput.actions phù hợp
     |
     v
Load saved record (schema validation)
     |
     v
Load binding overrides + sensitivity/invert Y
     |
     v
Hiển thị UI với giá trị hiện tại
     |
     v
Người chơi rebind/chỉnh slider
     |
     v
Save record vào key riêng của profile
~~~

### 10.2. Các trường hợp nâng cấp

- **Thêm action mới:** action mới dùng binding mặc định; overrides cũ của action khác thường vẫn có thể áp dụng nếu ID giữ nguyên.
- **Đổi/xóa binding:** override được lưu theo binding ID có thể mất liên kết; cần test compatibility hoặc migration.
- **Đổi tên map/action:** code dùng chuỗi `"Gameplay/Jump"` cũng phải được cập nhật, dù một số ID binding không đổi.
- **Thay đổi miền sensitivity:** phải quyết định clamp giá trị cũ, chuyển tỷ lệ hoặc thông báo cho người dùng.
- **Thêm schema version 2:** tạo quá trình đọc dữ liệu v1 và chuyển thành v2 có kiểm thử thay vì tự mặc định xóa mọi cấu hình cũ.
- **Thay platform/input device:** một override tham chiếu control path không tồn tại trên thiết bị hiện tại sẽ không tạo được input từ control đó; cần binding dự phòng và khả năng Reset.

**ID quan trọng hơn vị trí:** `bindingIndex` phù hợp ví dụ cơ bản nhưng không bền khi authoring thay đổi thứ tự binding. Với menu sản phẩm, lưu GUID của binding và tìm index tại runtime; khi ID không tồn tại, ẩn/disable nút tương ứng và yêu cầu chọn binding lại thay vì sửa sai một binding khác.

## 11. Kiểm thử logic và tích hợp input

### 11.1. EditMode: validation độ nhạy

Tạo test assembly **EditMode** và file **`SensitivityRulesTests.cs`** dùng NUnit:

~~~csharp
using NUnit.Framework;

public sealed class SensitivityRulesTests
{
    [Test]
    public void MouseSensitivity_ClampsToExpectedRange()
    {
        Assert.AreEqual(
            0.1f,
            SensitivityRules.ClampFinite(-2f, 0.1f, 5f, 0.5f));
        Assert.AreEqual(
            5f,
            SensitivityRules.ClampFinite(99f, 0.1f, 5f, 0.5f));
        Assert.AreEqual(
            0.75f,
            SensitivityRules.ClampFinite(0.75f, 0.1f, 5f, 0.5f));
    }

    [Test]
    public void InvalidStoredValue_UsesFallback()
    {
        Assert.AreEqual(
            0.5f,
            SensitivityRules.ClampFinite(
                float.NaN, 0.1f, 5f, 0.5f));
        Assert.AreEqual(
            1f,
            SensitivityRules.ClampFinite(
                float.PositiveInfinity, 0.25f, 3f, 1f));
    }

    [Test]
    public void InvertY_ReversesPitchSign()
    {
        Assert.AreEqual(-1f, SensitivityRules.PitchSign(false));
        Assert.AreEqual(1f, SensitivityRules.PitchSign(true));
    }
}
~~~

Các test này không cần Scene, GameObject hoặc Input Action Asset. Chúng xác nhận dữ liệu độ nhạy bị nhập sai không làm hỏng state.

### 11.2. PlayMode: test override JSON khôi phục đúng binding

Với Unity Test Framework, bạn có thể dùng một `InputAction` được tạo cho test để kiểm tra vòng lưu/khôi phục override; cách này không cần giả lập input từ bàn phím thật:

~~~csharp
using NUnit.Framework;
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class BindingOverridesTests
{
    [Test]
    public void JsonRoundTrip_RestoresEffectivePath()
    {
        var actions = ScriptableObject.CreateInstance<InputActionAsset>();
        var map = new InputActionMap("Gameplay");
        var jump = map.AddAction("Jump", InputActionType.Button);
        jump.AddBinding("<Keyboard>/space");
        actions.AddActionMap(map);

        try
        {
            jump.ApplyBindingOverride(0, "<Keyboard>/j");
            string json = actions.SaveBindingOverridesAsJson();

            actions.RemoveAllBindingOverrides();
            Assert.AreEqual(
                "<Keyboard>/space",
                jump.bindings[0].effectivePath);

            actions.LoadBindingOverridesFromJson(
                json, removeExisting: true);
            Assert.AreEqual(
                "<Keyboard>/j",
                jump.bindings[0].effectivePath);
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(actions);
        }
    }
}
~~~

Test này kiểm tra serialization của override trên một action asset tạo trong bộ nhớ, **không cần giả lập input người chơi**. Nó là test logic/serialization phù hợp để chạy trong môi trường Unity Test Framework; việc xếp test vào EditMode hay PlayMode tùy cấu hình package/assembly của dự án. Nếu triển khai kiểm thử input tương tác, Input System có các tiện ích test như `InputTestFixture` để cấp thiết bị ảo và gửi sự kiện giả lập; nên kiểm tra theo phiên bản package đang dùng.

### 11.3. Ma trận kiểm thử cần thực hiện

| Kịch bản | Mong đợi |
| --- | --- |
| Player 1 đổi Jump Space → J | J kích hoạt Jump, Space không còn kích hoạt binding đã thay |
| Player 2 dùng cấu hình mặc định | Không tự đổi theo Player 1 |
| Save rồi thoát Play, mở lại cùng profile | Override và sensitivity được khôi phục |
| Reset Player 1 | Chỉ Player 1 trở về default; Player 2 giữ nguyên |
| Hủy rebind bằng Esc hoặc nút Cancel | Không lưu binding mới; action được phục hồi |
| Rebind composite Move/Up | Chỉ phần Up đổi, không vô tình thay toàn bộ 2D Vector |
| Gán trùng Jump và Interact | UI phản ứng theo chính sách conflict đã chọn |
| Cắm/rút tay cầm giữa phiên | UI nhận thay đổi thiết bị; game không tự nhập input của người khác |
| Schema hỏng hoặc giá trị sensitivity NaN | Dùng mặc định an toàn, không crash |
| Thay đổi thứ tự binding trong asset | Menu tìm đúng binding theo ID hoặc phát hiện binding không còn tồn tại |

Đừng chỉ test trong Editor với một bàn phím. Với GAME_UNITY, cần thử trên **thiết bị phát hành thật**, kiểm tra độ trễ input, tần suất cập nhật, deadzone, cảm giác camera, điều khiển UI và hiệu năng khi Scene/prefab được tải lại. Rebinding bản thân không phải lý do để tìm action bằng tên hoặc cấp phát chuỗi mới mỗi `Update`; cache `InputAction` hợp lệ khi vòng đời/player configuration đã rõ.

## 12. Bài thực hành: hai profile, hai kiểu điều khiển

**Mục tiêu:** xây dựng menu nhỏ cho phép đổi Jump, chỉnh độ nhạy, đảo trục Y, lưu/khôi phục và bảo đảm hai profile độc lập.

### Dữ liệu đầu vào

| Thông số | Profile A | Profile B |
| --- | --- | --- |
| ID | `local-slot-1` | `local-slot-2` |
| Control scheme chủ yếu | Keyboard&Mouse | Gamepad |
| Jump mặc định | Space | Gamepad buttonSouth |
| Jump muốn đổi | J | Gamepad buttonNorth |
| Mouse sensitivity | 0,8 | 0,5 (mặc định, không dùng khi chỉ có gamepad) |
| Gamepad sensitivity | 1 | 1,5 |
| Invert Y | Không | Có |

Đây là **hai profile độc lập** dùng để kiểm tra, không phải dữ liệu phải cộng dồn. Với gamepad có cách đặt tên nút khác, sử dụng control path `<Gamepad>/buttonNorth` thay vì dựa vào nhãn A/B/X/Y của từng hãng.

### Chuẩn bị

1. Hoàn thành `PlayerControls.inputactions` với `Gameplay/Jump` và `Gameplay/Look` như mục 2; xác định đúng binding index của Jump bàn phím và gamepad.
2. Tạo Player prefab có `PlayerInput`, `PlayerInputSettings` và `PlayerLookController` (nếu muốn quan sát camera). Gán hai transform `yawRoot`, `pitchPivot` đúng cấu trúc.
3. Tạo UI gồm hai nút **Rebind Jump** và **Cancel Rebind**, hai slider Sensitivity, một Toggle Invert Y, nút **Save** và **Reset**.
4. Gắn `RebindActionButton` lên nút tương ứng; gán `settings` và `bindingIndex` của đúng profile/player.
5. Với local multiplayer, tạo `PlayerInputManager` và cấu hình `LocalPlayerProfileRouter.HandlePlayerJoined`. Nếu không có hai thiết bị trong một phiên thử, có thể thử **lần lượt** hai slot bằng cách khởi tạo riêng phiên player với ID khác nhau, không ghi đè cùng key.

### Thực hiện

1. **Profile A:** vào Play, gọi `ConfigureProfile("local-slot-1")` qua bootstrap/player join, kiểm tra Jump đang hiển thị Space.
2. Nhấn Rebind Jump cho binding bàn phím, sau đó nhấn **J**. Kiểm tra `GetBindingLabel()` hiển thị control mới. Dùng UI để chỉnh mouse sensitivity thành **0,8**, invert Y = false, nhấn Save.
3. Thoát và vào lại Play với Profile A. Xác nhận J và 0,8 được tải lại. Với chuột, kéo theo cùng một quãng delta khi sensitivity khác sẽ cho góc quay tương ứng khác theo hệ số được cấu hình.
4. **Profile B:** gọi `ConfigureProfile("local-slot-2")` trên PlayerInput của B; gán gamepad thật nếu có. Chỉnh Jump thành buttonNorth, gamepad sensitivity **1,5**, invert Y = true, nhấn Save.
5. Với right stick X = **0,5** trong **1 giây gameplay** và base speed 180 độ/giây, dự đoán góc yaw lý tưởng khi profile B dùng sensitivity 1,5.
6. Quay lại Profile A, kiểm tra Jump vẫn là J và mouse sensitivity vẫn 0,8. Chọn **Reset** của Profile B rồi kiểm tra Profile A không thay đổi.
7. Thử Cancel Rebind trước khi nhấn phím mới; sau đó thử gán cùng một phím cho hai action trong Gameplay và xác nhận UI có chính sách cảnh báo/xử lý conflict.
8. Chạy `SensitivityRulesTests` và `BindingOverridesTests` trong Unity Test Runner. Kiểm tra nơi lưu profile hoạt động sau khi mở lại bản build, không chỉ trong một lần Play Mode Editor.

### Đáp án tự đối chiếu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| A đổi Jump Space → J và lưu | Binding override của Profile A là J; settings A chứa mouse sensitivity 0,8 |
| A vào lại phiên | Tải đúng binding và độ nhạy đã lưu |
| B đổi Jump sang buttonNorth | Profile B lưu override gamepad, không thay J của A |
| B đặt sensitivity 1,5, stick X = 0,5, 1 giây | Yaw ≈ `0,5 × 180 × 1,5 = 135°` trong mô hình lý tưởng |
| B bật Invert Y | Hướng pitch đổi dấu so với cùng input trước đó; yaw không đổi dấu |
| Reset B | B trở về binding/sensitivity mặc định; A giữ nguyên |
| Rebind bị Cancel | Override trước đó vẫn giữ; không phát sinh save mới từ thao tác hủy |
| Profile có JSON không hợp lệ | Fallback về mặc định và log cảnh báo |

### Câu hỏi kiểm tra tư duy

1. **Vì sao không sửa `.inputactions` asset mỗi khi người chơi đổi phím?** Vì asset mô tả mặc định của game; lựa chọn cá nhân cần được lưu bằng binding override riêng.
2. **Vì sao không gọi `PlayerPrefs.SetString("input.settings", ...)` cho mọi player?** Vì mỗi lần lưu sẽ ghi đè dữ liệu của người chơi trước; phải dùng key theo profile ID.
3. **Vì sao chuột delta không nhân lại `Time.deltaTime` như gamepad stick?** Vì chuột delta là lượng dịch chuyển đã ghi nhận trong khoảng cập nhật; gamepad stick được diễn giải là vận tốc mong muốn và cần nhân thời gian.
4. **Có thể rebind trực tiếp root 2D Vector composite không?** Không trong cách làm mẫu; phải chọn binding con như Up/Down/Left/Right.
5. **Khi binding override được tải mà thiết bị không có control path đó, game có tự đổi về mặc định không?** Không nên giả định như vậy; cần thiết kế đường điều khiển dự phòng, hiển thị trạng thái và cho Reset.
6. **Khi Player 2 vào sau Player 1, tại sao cần test thứ tự join?** Vì action asset/runtime copies có thể được tạo ở các thời điểm khác nhau; phải xác nhận override của P1 không bị thừa hưởng sang P2.

## 13. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Người chơi đổi phím nhưng vào lại game bị mất | Chỉ áp dụng override runtime, không lưu JSON | Gọi `SaveBindingOverridesAsJson` và lưu theo profile |
| Hai người chơi cùng bị đổi phím | Ghi cùng key hoặc chỉnh chung action asset | Dùng profile riêng, `playerInput.actions` đúng instance và kiểm tra asset ownership |
| Đổi binding Move làm mất cả trục | Rebind vào composite root thay vì binding con | Chọn `isPartOfComposite`, rebind từng hướng |
| Chạm gamepad khi đang đổi phím bàn phím | Rebinding không lọc control scheme | Giới hạn binding group/thiết bị và cung cấp nút Cancel |
| Không thể thoát menu sau khi đổi phím | Không có đường Cancel dự phòng | Giữ UI navigation/cancel riêng hoặc cơ chế reset bằng mouse/gamepad |
| Đổi phím thành công nhưng action không hoạt động | Action bị Disable trong rebind và chưa Enable lại | Lưu trạng thái enabled trước thao tác và khôi phục khi Complete/Cancel |
| Nhãn UI vẫn hiện Space sau khi đổi sang J | UI giữ label hardcode hoặc chưa refresh | Gọi `GetBindingDisplayString` sau load/rebind |
| Kéo chuột FPS cao làm camera nhạy bất thường | Nhân sai `deltaTime` hoặc có hai lớp sensitivity | Xác định đơn vị delta và nơi áp dụng gain; đo trên thiết bị |
| Stick có drift dù người chơi không chạm | Không có deadzone hoặc deadzone quá nhỏ | Cấu hình deadzone processor phù hợp, cho tùy chỉnh khi cần |
| Sensitivity = NaN hoặc vô cùng làm camera hỏng | Chưa validation dữ liệu save/slider | Clamp giá trị hữu hạn, fallback an toàn |
| Profile khác version không load | Schema hoặc binding ID thay đổi | Migration, kiểm thử tương thích, reset có thông báo |
| Mất kết nối tay cầm nhưng input bị ghép sai | Lẫn profile settings với device pairing | Dùng cơ chế pairing/Join, xử lý lost/regained device |
| UI slider của Player 2 lại chỉnh Player 1 | Tham chiếu settings gắn cứng trong UI dùng chung | Truyền current player/profile vào UI khi mở menu |
| Cùng phím kích hoạt Jump và Interact | Không kiểm tra conflict giữa effective bindings | Áp dụng chính sách từ chối/hoán đổi/cảnh báo theo action map/group |

## 14. Nguyên tắc đưa vào trò chơi thực tế

- **Mặc định và override là hai tầng:** Input Action Asset định nghĩa controls mặc định; profile lưu lựa chọn cá nhân mà không sửa định nghĩa chung.
- **Phạm vi per-player rõ ràng:** mỗi player có action instance, device pairing, profile ID và UI settings riêng; test thứ tự join và reset để phát hiện chia sẻ ngoài ý muốn.
- **Độ nhạy có đơn vị:** xử lý chuột delta khác gamepad stick; giới hạn input, inversion và deadzone theo nhu cầu gameplay.
- **Vòng đời rebind an toàn:** disable đúng action, nhận input, Complete/Cancel/Dispose operation, phục hồi action, xử lý UI tắt giữa chừng.
- **Lưu với schema version và validation:** dùng API Input System để xuất override JSON; dữ liệu độ nhạy lưu riêng và có fallback/migration.
- **Tôn trọng khả năng tiếp cận:** nút reset, cancel, hiển thị control hiện tại, cảnh báo binding trùng và hỗ trợ các thiết bị khác nhau.
- **Đo trên thiết bị đích:** đánh giá điều khiển cảm nhận, độ trễ, cập nhật Input System, quản lý Scene/prefab/UI và CPU/GC bằng Unity Profiler khi cần. Không gọi tìm action theo chuỗi hoặc serialize profile mỗi frame.

## Ghi nhớ

Để **hỗ trợ đổi phím, độ nhạy và thiết lập theo người chơi** trong Unity, hãy dùng **Input Actions** cho ý nghĩa hành động, **binding overrides** cho các lựa chọn điều khiển và **profile có ID ổn định** để lưu riêng từng người. `PerformInteractiveRebinding` giúp đổi control; `SaveBindingOverridesAsJson` và `LoadBindingOverridesFromJson` hỗ trợ lưu/khôi phục, còn `RemoveAllBindingOverrides` đưa profile trở về mặc định. Xử lý **mouse delta không nhân lại deltaTime** và **gamepad stick theo độ/giây × deltaTime**, áp dụng inversion và validation rõ ràng. Trong local multiplayer, dùng đúng `PlayerInput.actions`, thiết bị và UI của player hiện hành, kiểm tra conflict và trường hợp rejoin. Kiểm thử cả logic, vòng đời rebind và trải nghiệm thực tế trên thiết bị phát hành.
