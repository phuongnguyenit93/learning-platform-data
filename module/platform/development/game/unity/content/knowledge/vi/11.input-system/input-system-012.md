# Lưu binding người chơi đã đổi và khôi phục thao tác mặc định khi thiết bị không còn phù hợp

> **Chương:** Nhập liệu  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một người chơi đổi phím **Nhảy** từ `Space` sang `K`. Lần mở game sau, họ muốn dùng lại `K` chứ không phải cấu hình mặc định. Tuy nhiên, khi đang dùng gamepad, người chơi rút tay cầm ra và chuyển sang bàn phím; trò chơi cần **vẫn điều khiển được**, không tiếp tục đợi nút trên thiết bị không còn kết nối. Trong trường hợp một bản lưu cũ chứa binding cho loại tay cầm không còn được hỗ trợ, game còn cần cung cấp đường **khôi phục binding mặc định**.

Ba vấn đề này liên quan nhưng không đồng nhất:

1. **Lưu và tải lại binding override:** giữ lựa chọn hợp lệ của người chơi giữa các phiên chơi.
2. **Chuyển control scheme/thiết bị đang dùng:** chọn đường input tương thích khi thiết bị thay đổi.
3. **Khôi phục default binding:** bỏ một override không hợp lệ hoặc theo yêu cầu người chơi, nhưng **không xóa nhầm toàn bộ tùy chỉnh chỉ vì gamepad tạm thời bị rút**.

Bài học sử dụng **Unity Input System package** (action-based input), `InputActionAsset`, `PlayerInput`, `PerformInteractiveRebinding` và cơ chế lưu JSON từ **binding overrides**. Nội dung dành cho game Unity có scene, prefab, UI và nhiều loại thiết bị điều khiển; ví dụ tập trung vào một người chơi để dễ quan sát vòng đời và quyền sở hữu dữ liệu.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **Input Action**, **binding**, **control path**, **binding override** và **control scheme**.
- Thiết kế action map có cả bàn phím/chuột lẫn gamepad, tránh hard-code phím trực tiếp trong gameplay.
- Cho người chơi thay một binding ở runtime bằng interactive rebinding, chọn đúng **binding index**, hỗ trợ hủy và tránh đổi sang thiết bị sai nhóm.
- Lưu tùy chỉnh bằng `SaveBindingOverridesAsJson()` và khôi phục bằng `LoadBindingOverridesFromJson()`.
- Hiểu vì sao nên thao tác với `playerInput.actions` thay vì tùy tiện sửa asset gốc khi dùng `PlayerInput`.
- Phát hiện thiết bị mất kết nối, chọn scheme phù hợp, giữ các override cho thiết bị chưa có mặt và xử lý tình huống không có thiết bị thay thế.
- Đưa ra hai đường khôi phục: **tạm thời dùng binding/scheme khác** và **xóa override để dùng đường mặc định**.
- Kiểm tra lưu/tải, rebind bị hủy, ngắt/nối gamepad, cấu hình cũ không tương thích, xung đột phím và Play Mode/bản build.

## 2. Từ phím vật lý đến hành động trong game

### 2.1. Các khái niệm cần nắm

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Input Action** | `Jump`, `Move`, `Pause` | Mô tả hành động mà gameplay cần nhận, không gắn chặt với một thiết bị. |
| **Action Map** | `Gameplay`, `UI` | Nhóm các action có thể bật/tắt theo ngữ cảnh. |
| **Binding** | `Jump` → `<Keyboard>/space` | Mô tả control nào kích hoạt action. Một action có thể có nhiều binding. |
| **Binding path** | `<Gamepad>/buttonSouth` | Đường dẫn tới control dựa trên layout của Input System. |
| **Binding override** | Mặc định Space, người chơi đổi thành K | Thay đổi tại runtime; `path` gốc còn, `overridePath` lưu sự thay đổi. |
| **Effective path** | `binding.effectivePath` | Đường dẫn thực tế sau khi tính override (nếu có). |
| **Control scheme** | `KeyboardMouse`, `Gamepad` | Nhóm thiết bị và binding phù hợp cho một cách điều khiển. |
| **PlayerInput** | Component trên `Player` | Quản lý actions, ghép thiết bị, scheme và thông báo thay đổi đối với người chơi. |

Ví dụ một action `Jump` có hai binding mặc định:

```text
Gameplay/Jump (Button)
├── KeyboardMouse: <Keyboard>/space
└── Gamepad:       <Gamepad>/buttonSouth
```

Người chơi rebinding phím bàn phím sang `<Keyboard>/k`. Binding gamepad **vẫn có thể giữ `<Gamepad>/buttonSouth`**. Việc đổi một binding không bắt buộc thay tất cả binding khác của action.

Một cách tiếp cận dễ vỡ là chỉ viết `Input.GetKeyDown(KeyCode.Space)` trong gameplay rồi lưu chuỗi `"K"` ở nơi khác: hai phần không tự kết nối với nhau. Với Input System mới, gameplay nên **đọc action `Jump`**, còn menu cài đặt chịu trách nhiệm thay binding mà action sử dụng.

### 2.2. Những giá trị tuyệt đối không được nhầm

- `InputBinding.path`: đường dẫn **mặc định đã thiết kế** trong Input Actions asset.
- `InputBinding.overridePath`: đường dẫn **ghi đè** mà người chơi hoặc hệ thống đặt lên binding; có thể là `null` nếu không override. Chuỗi rỗng có thể mang ý nghĩa binding bị vô hiệu hóa, không phải “chưa override”.
- `InputBinding.effectivePath`: đường dẫn đang có hiệu lực sau khi kết hợp default và override.
- `InputActionAsset`: tài sản chứa nhiều action map/action; bản được runtime sử dụng có thể là một **instance/copy** do `PlayerInput` quản lý.
- **Binding ID**: định danh binding trong asset, hữu ích khi lưu/khôi phục override ngay cả khi thứ tự hiển thị trong Editor đổi. Tuy vậy, xóa rồi tạo lại binding hoặc sửa cấu trúc asset có thể làm dữ liệu override cũ không còn ánh xạ phù hợp.

**Không thay đổi `binding.path` trên asset gốc mỗi khi người dùng đổi phím.** Hãy sử dụng cơ chế **binding override**. Điều này giữ cho cấu hình mặc định của game độc lập với thiết lập của từng người.

## 3. Thiết lập Input System và cấu hình mặc định

### 3.1. Kiểm tra package và input backend

1. Mở **Window → Package Manager**, kiểm tra **Input System** (`com.unity.inputsystem`) đã được cài ở phiên bản tương thích Editor.
2. Trong **Edit → Project Settings → Player → Other Settings → Active Input Handling**, chọn **Input System Package (New)** hoặc **Both** nếu dự án cần tương thích mã input cũ. Unity có thể yêu cầu khởi động lại Editor khi thay backend.
3. Nếu tạo menu bằng UI Button, đảm bảo scene có **EventSystem** và UI input module tương thích với Input System đang dùng (thường `InputSystemUIInputModule`).
4. Xác nhận game nhận bàn phím trong Game view và gamepad trong môi trường thử; không tự suy ra gamepad có mặt chỉ vì Editor đang mở.

Tên menu có thể thay đổi đôi chút giữa các phiên bản Unity. Ví dụ C# dưới đây dùng API thuộc namespace `UnityEngine.InputSystem`; nó **không dành cho Legacy Input Manager** đơn thuần.

### 3.2. Tạo Input Actions asset

Trong Project, tạo Input Actions asset tên **`GameControls.inputactions`** rồi mở Action Editor:

| Action Map | Action | Action Type / Control Type | Binding | Nhóm |
| --- | --- | --- | --- | --- |
| `Gameplay` | `Move` | Value / Vector2 | 2D Vector composite: W/A/S/D | `KeyboardMouse` |
| `Gameplay` | `Move` | Value / Vector2 | `<Gamepad>/leftStick` | `Gamepad` |
| `Gameplay` | `Jump` | Button | `<Keyboard>/space` | `KeyboardMouse` |
| `Gameplay` | `Jump` | Button | `<Gamepad>/buttonSouth` | `Gamepad` |

Với composite W/A/S/D, chọn từng part **Up, Down, Left, Right** và gán phím tương ứng. Phần mềm sẽ tạo binding composite và các binding part; khi rebind một part, bạn cần chọn **chính part đó**, không phải dòng composite gốc.

Tạo hai **Control Schemes**:

- **`KeyboardMouse`:** yêu cầu `Keyboard` và `Mouse` trong bài thực hành này.
- **`Gamepad`:** yêu cầu `Gamepad`.

Đặt **Binding Group** tương ứng cho mỗi binding. Tên `KeyboardMouse` và `Gamepad` phải khớp chính xác với tên scheme mà script sử dụng; chúng không phải chuỗi mặc định bắt buộc của Unity.

> Nếu trò chơi của bạn chỉ cần bàn phím mà không dùng chuột, có thể thiết kế scheme `KeyboardOnly` thay vì bắt buộc Mouse. Nếu game có mobile/touch, cần thêm binding và control scheme riêng cho touch hoặc on-screen controls; không giả định bàn phím tồn tại trên mọi thiết bị.

### 3.3. Tạo PlayerInput

1. Trong Hierarchy, tạo GameObject `Player`.
2. Gắn component **PlayerInput**.
3. Kéo `GameControls.inputactions` vào field **Actions**, đặt **Default Action Map = Gameplay**.
4. Đặt **Behavior = Invoke C# Events** trong ví dụ, để script có thể lắng nghe event `onControlsChanged`.
5. Với tình huống **một người chơi**, để cơ chế tự chuyển scheme của PlayerInput hoạt động theo cấu hình dự án. Nếu bạn cố định/pair thiết bị thủ công, phải tự xác định cách chuyển khi thiết bị biến mất.
6. Chuẩn bị Canvas có các UI Button để gọi những phương thức public của script ở phần thực hành.

**Đa người chơi là trường hợp khác:** mỗi `PlayerInput` có thể giữ bản action và thiết bị được pair riêng. Không nên chỉ dùng `Keyboard.current` hoặc `Gamepad.current` để đoán ai sở hữu thiết bị trong multiplayer. Bài thực hành chỉ minh họa **single-player**; khi mở rộng cần quản lý `InputUser`, pairing và khóa cấu hình lưu theo từng người chơi.

## 4. Lưu binding override giữa các phiên chơi

### 4.1. API cốt lõi

Input System hỗ trợ xuất và nhập override dưới dạng JSON:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public class SimpleBindingStorage : MonoBehaviour
{
    [SerializeField] private PlayerInput playerInput;

    private const string SaveKey = "GAME_UNITY_Bindings_v1";

    public void Save()
    {
        string json = playerInput.actions.SaveBindingOverridesAsJson();
        PlayerPrefs.SetString(SaveKey, json);
        PlayerPrefs.Save();
    }

    public void Load()
    {
        string json = PlayerPrefs.GetString(SaveKey, "");

        if (!string.IsNullOrEmpty(json))
        {
            playerInput.actions.LoadBindingOverridesFromJson(json);
        }
    }

    public void ResetAll()
    {
        playerInput.actions.RemoveAllBindingOverrides();
        PlayerPrefs.DeleteKey(SaveKey);
        PlayerPrefs.Save();
    }
}
```

Đây là **mẫu API tối giản**, giả định `playerInput` đã gán và JSON hợp lệ. Phần 7 cung cấp script hoàn chỉnh với kiểm tra thiếu tham chiếu, xử lý JSON lỗi, rebinding, device fallback và dọn operation.

Ý nghĩa:

- `SaveBindingOverridesAsJson()` **không phải** cách lưu toàn bộ Action Asset thành một bản asset mới. Nó lấy thông tin **override**, không biến source asset thành tùy chỉnh vĩnh viễn.
- `LoadBindingOverridesFromJson(json)` áp override tương ứng vào **actions mà component đang sử dụng**.
- `RemoveAllBindingOverrides()` khôi phục toàn bộ binding của asset về default tại runtime; cần cập nhật lưu trữ nếu muốn lần mở sau cũng trở về default.
- `PlayerPrefs` phù hợp cho cài đặt nhỏ, đơn giản như một chuỗi JSON. Nó **không mã hóa/không bảo đảm bí mật**, không phù hợp để lưu thông tin nhạy cảm hoặc dữ liệu cần chống gian lận.

### 4.2. Vì sao dùng `playerInput.actions`?

Khi `PlayerInput` quản lý action của một người chơi, nó có thể sử dụng **bản action runtime** khác với asset nguồn hiển thị trong Project (đặc biệt ở chế độ nhiều người chơi). Nếu bạn Apply override lên một `InputActionAsset` khác với bản mà gameplay đọc, UI có thể báo “đã đổi phím” nhưng người chơi vẫn dùng phím cũ.

Trong menu input, hãy lấy reference tới **đúng `PlayerInput` đang điều khiển game**, sau đó lưu/load bằng `playerInput.actions`. Nếu một menu cài đặt nằm ở scene riêng, phải có quy trình gán PlayerInput hoặc quản lý input state phù hợp với vòng đời scene.

### 4.3. Lưu lúc nào?

Một trình tự khuyến nghị:

1. Khởi tạo actions và PlayerInput.
2. **Load override** khi thiết lập người chơi được áp dụng, trước khi họ bắt đầu tương tác gameplay.
3. Khi interactive rebind **hoàn tất hợp lệ**, gọi Save ngay.
4. Khi người chơi chọn **Reset to Defaults**, xóa override và cập nhật/delete bản lưu.
5. Khi người chơi đổi account/profile, lưu và tải theo **profile hiện hành**, không dùng chung một key tùy tiện.

Không nên chỉ lưu lúc ứng dụng thoát: trên mobile/console, tiến trình có thể bị tạm dừng/kết thúc bất ngờ. Với tùy chỉnh nhỏ, lưu ngay sau thao tác được xác nhận là đơn giản và đáng tin cậy hơn.

### 4.4. Cấu hình được lưu qua phiên bản game mới

Nếu bạn thay đổi Action Asset sau một bản cập nhật, ví dụ xóa/tạo lại binding, đổi action map, chỉnh cách tổ chức control scheme hoặc cập nhật schema, dữ liệu override JSON cũ có thể không áp được như mong đợi.

Cần có kế hoạch:

- **Version key/schema**, ví dụ `GAME_UNITY_Bindings_v1`.
- Thử tải dữ liệu cũ sau khi chỉnh Input Actions asset.
- Khi JSON lỗi hoặc không còn tương thích, **ghi log có thể chẩn đoán**, rồi dùng cấu hình mặc định an toàn.
- Phân biệt **dữ liệu đã hỏng** với **thiết bị tạm thời không kết nối**; trường hợp thứ hai **không** phải lý do xóa mọi tùy chỉnh.
- Nếu game có cloud save, giải quyết xung đột giữa profile và thiết bị; không dùng một key `PlayerPrefs` cho tất cả người chơi.

## 5. Rebind một action ở runtime

### 5.1. Quy trình interactive rebinding

Để cho người chơi đổi phím `Jump`:

1. Xác định **binding cụ thể** của action `Jump` thuộc `KeyboardMouse`.
2. Nếu action đang bật, **Disable** action đó trước khi bắt đầu interactive rebind.
3. Tạo `PerformInteractiveRebinding(bindingIndex)` với ràng buộc nhận **control bàn phím**.
4. Hiển thị lời nhắc “Nhấn phím mới; Escape để hủy”.
5. Khi thành công: hoàn tất operation, áp override, lưu JSON, hiển thị tên phím mới và bật lại action.
6. Khi hủy: không lưu override mới; Dispose operation, khôi phục trạng thái enabled trước đó.
7. Khi scene/menu đóng: hủy operation đang chạy để nó không tiếp tục chờ input hoặc cập nhật state sau khi UI biến mất.

**Không để hai rebinding operation cùng tranh lấy một input**, và không để thao tác bấm nút UI để bắt đầu rebind vô tình trở thành input được gán mới.

### 5.2. Chọn binding index có chủ đích

Một action có thể có các binding:

```text
Jump
  [0] <Keyboard>/space     groups = KeyboardMouse
  [1] <Gamepad>/buttonSouth groups = Gamepad
```

Chỉ số trong bảng chỉ để minh họa, **không phải cam kết index luôn bằng 0/1** trong mọi asset. Nếu thêm binding, composite hoặc sắp xếp lại Action Asset, chỉ số thay đổi.

Giải pháp trong code hoàn chỉnh:

- Duyệt `jumpAction.bindings`.
- Tìm binding có **binding group** mục tiêu.
- Bỏ qua `isComposite` và `isPartOfComposite` khi ví dụ chỉ rebinding một phím đơn.
- Kiểm tra kết quả; không rebind sai nhóm hoặc đi theo index hard-code.
- Với ứng dụng phức tạp, lưu/chọn theo **binding ID** để bền vững hơn khi sắp xếp lại danh sách; khi binding được xóa và tạo lại, ID cũng có thể đổi.

Đối với `Move` có **2D Vector composite**, bạn phải rebind lần lượt các **part** `Up/Down/Left/Right`; không thể coi cả composite root là một phím đơn.

### 5.3. Phòng xung đột và phím hủy

Có thể đặt `WithControlsHavingToMatchPath("<Keyboard>")` khi rebinding keyboard, `WithCancelingThrough("<Keyboard>/escape")` để Escape hủy. Với gamepad, phải dùng filter và đường hủy tương ứng.

Nhưng *được chọn từ đúng loại thiết bị* không bảo đảm *không xung đột*. Ví dụ người chơi gán `Jump` và `Interact` cùng là `E`. Input System có thể cho phép chúng cùng được kích hoạt nếu thiết kế action maps/interaction như vậy. Sản phẩm cần chính sách rõ: cảnh báo, cho phép trùng có chủ đích, không cho trùng hoặc hoán đổi binding.

Một UX tốt nên hiển thị `GetBindingDisplayString(bindingIndex)` thay vì ép người chơi đọc `<Keyboard>/k` hoặc phụ thuộc vào tên key do tự cắt chuỗi path.

## 6. Thiết bị không còn phù hợp: fallback khác với Reset

### 6.1. Hai kiểu “không tương thích”

**Trường hợp A — Thiết bị bị ngắt kết nối:** người chơi đang dùng gamepad rồi rút gamepad. Binding gamepad đã lưu có thể **vẫn hoàn toàn hợp lệ** khi gamepad được cắm lại. Hành động đúng là chuyển sang scheme còn khả dụng, ví dụ `KeyboardMouse`, hoặc nhắc người chơi kết nối thiết bị. **Không tự xóa gamepad override chỉ vì thiết bị vắng mặt.**

**Trường hợp B — Override không khớp layout/control hiện có:** người chơi từng gán một nút đặc biệt trên tay cầm loại cũ. Giờ họ dùng gamepad mới không có control đó. Nếu binding override không resolve được trên thiết bị hiện hành nhưng binding mặc định `<Gamepad>/buttonSouth` vẫn hỗ trợ, game nên cảnh báo và cho phép **khôi phục riêng binding này** về default, hoặc thực hiện fallback có kiểm soát theo chính sách đã thông báo.

Cả hai khác với tình huống game chạy trên thiết bị **không hề có keyboard/gamepad**: khi không có binding/scheme khả dụng, phải cung cấp điều khiển khác (touch/on-screen UI/accessibility) hoặc thông báo yêu cầu phần cứng. Không có API nào tự biến một binding keyboard thành hệ điều khiển touch hoàn chỉnh.

### 6.2. Cơ chế ưu tiên

```mermaid
flowchart TD
    A["Thiết bị hoặc scheme thay đổi"] --> B{"Scheme hiện tại còn thiết bị tương thích?"}
    B -- "Có" --> C["Tiếp tục dùng scheme; giữ override"]
    B -- "Không" --> D{"Có scheme khác khả dụng?"}
    D -- "Có" --> E["Chuyển scheme; không xóa override cũ"]
    D -- "Không" --> F["Thông báo: cần thiết bị/cách nhập khác"]
    C --> G{"Binding hiện hành có override không resolve?"}
    E --> G
    G -- "Không" --> H["Giữ tùy chỉnh"]
    G -- "Có" --> I{"Binding mặc định dùng được?"}
    I -- "Có" --> J["Cảnh báo và cho phép reset binding đó"]
    I -- "Không" --> F
    J --> K["RemoveBindingOverride + lưu thiết lập mới"]
```

**Phân biệt khôi phục tạm và khôi phục vĩnh viễn:**

- **Fallback scheme** chuyển đường input đang sử dụng; override của scheme không có mặt vẫn được giữ cho lần kết nối sau.
- **Reset override** loại bỏ tùy chỉnh đã lưu cho một binding và chọn lại đường mặc định. Nếu thao tác này được lưu, lần sau tùy chỉnh cũ sẽ không tự trở lại.
- **Reset all** xóa mọi override. Đây là thao tác rộng, nên có một nút/cảnh báo rõ ràng, không phải phản ứng mặc định khi có sự kiện unplug.

### 6.3. Kiểm tra “khả dụng” với sự thận trọng

Bạn có thể dùng `InputControlPath.TryFindControl(device, binding.effectivePath)` để xem một đường dẫn control **resolve được trong cây InputControl** của thiết bị hay không. Đây là phép kiểm tra theo **layout/control mà Input System nhìn thấy**; nó không chứng minh người chơi có thể bấm được nút vật lý, có công thái học phù hợp hoặc không xung đột với một action khác.

Khi kiểm tra compatibility cho **một người chơi**, ưu tiên các thiết bị đang được **pair với PlayerInput đó** (`playerInput.devices`), không quét mọi thiết bị toàn máy rồi tùy tiện chọn tay cầm của người chơi khác.

## 7. Thực hành hoàn chỉnh: lưu override, rebinding và fallback

### 7.1. Mục tiêu

Trong một scene có `PlayerInput` và hai UI Button, thực hiện:

- Button **Đổi phím Jump (bàn phím)**: chờ người dùng nhấn phím mới, Escape để hủy.
- Button **Khôi phục Jump nếu không tương thích**: chỉ bỏ override của binding Jump thuộc scheme hiện tại **khi override không resolve trên thiết bị đã pair nhưng default resolve được**.
- Button **Đặt lại tất cả về mặc định**: xóa toàn bộ override đã lưu (người chơi xác nhận hành động).
- Khi gamepad bị rút, game ưu tiên **scheme KeyboardMouse** nếu keyboard/mouse có mặt; nếu keyboard/mouse bị thiếu nhưng gamepad có mặt thì thử ngược lại.
- Không xóa tùy chỉnh gamepad chỉ vì nó tạm thời không kết nối.
- Qua một lần thoát/mở game hoặc Play Mode mới, keyboard Jump giữ phím tùy chỉnh nếu đã được Save.

### 7.2. Chuẩn bị scene

1. Tạo Input Actions asset theo phần 3, với action map `Gameplay`, action `Jump` và hai control scheme tên chính xác `KeyboardMouse`/`Gamepad`.
2. Gắn `PlayerInput` lên GameObject `Player`, gán Action Asset và Default Map `Gameplay`.
3. Đặt **Behavior = Invoke C# Events** để nhận `onControlsChanged`. Bài minh họa dành cho một PlayerInput; với multiplayer cần thay cách pair.
4. Tạo một GameObject `InputSettings` trong scene hoặc gắn script trực tiếp lên Player.
5. Tạo Canvas có ba Button; bảo đảm `EventSystem`/UI Input Module phù hợp và có thể click.
6. Lưu scene trước khi thử; khi Play, đợi Unity compile thành công và mở Console theo dõi.

### 7.3. Mã hoàn chỉnh `InputBindingSettings.cs`

Lưu đoạn sau vào **`Assets/Scripts/InputBindingSettings.cs`** (hoặc thư mục runtime tương ứng). Script chỉ dùng Input System, PlayerPrefs và UnityEngine — **không có `using UnityEditor`**.

```csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class InputBindingSettings : MonoBehaviour
{
    private const string PrefKey = "GAME_UNITY_BindingOverrides_v1";
    private const string KeyboardScheme = "KeyboardMouse";
    private const string GamepadScheme = "Gamepad";

    [SerializeField] private PlayerInput playerInput;

    private InputAction jumpAction;
    private InputActionRebindingExtensions.RebindingOperation rebindOperation;
    private bool jumpWasEnabled;
    private bool deviceCheckPending;

    private void Awake()
    {
        if (playerInput == null)
        {
            playerInput = GetComponent<PlayerInput>();
        }
    }

    private void OnEnable()
    {
        InputSystem.onDeviceChange += OnDeviceChange;

        if (playerInput != null)
        {
            // Cần Behavior = Invoke C# Events trên PlayerInput.
            playerInput.onControlsChanged += OnControlsChanged;
        }

        deviceCheckPending = true;
    }

    private void Start()
    {
        if (playerInput == null || playerInput.actions == null)
        {
            Debug.LogError("Chưa gán PlayerInput/Actions.", this);
            enabled = false;
            return;
        }

        jumpAction = playerInput.actions.FindAction(
            "Gameplay/Jump", throwIfNotFound: false
        );

        if (jumpAction == null)
        {
            Debug.LogError("Thiếu action Gameplay/Jump.", this);
            enabled = false;
            return;
        }

        LoadOverrides();
        deviceCheckPending = true;
        PrintKeyboardJumpBinding();
    }

    private void Update()
    {
        if (!deviceCheckPending || jumpAction == null)
        {
            return;
        }

        deviceCheckPending = false;
        EnsureUsableControlScheme();
        WarnAboutIncompatibleActiveJumpOverride();
    }

    private void OnDeviceChange(
        InputDevice device,
        InputDeviceChange change)
    {
        if (change == InputDeviceChange.Disconnected ||
            change == InputDeviceChange.Removed ||
            change == InputDeviceChange.Added ||
            change == InputDeviceChange.Reconnected)
        {
            // Đợi Update để PlayerInput xử lý pairing trước.
            deviceCheckPending = true;
        }
    }

    private void OnControlsChanged(PlayerInput source)
    {
        deviceCheckPending = true;
    }

    private void EnsureUsableControlScheme()
    {
        if (!playerInput.isActiveAndEnabled)
        {
            return;
        }

        bool hasPairedGamepad = false;

        foreach (InputDevice device in playerInput.devices)
        {
            if (device is Gamepad)
            {
                hasPairedGamepad = true;
                break;
            }
        }

        bool canUseKeyboardMouse =
            Keyboard.current != null && Mouse.current != null;

        string current = playerInput.currentControlScheme;

        // Gamepad không còn được pair: ưu tiên keyboard/mouse.
        if ((current == GamepadScheme && !hasPairedGamepad) ||
            string.IsNullOrEmpty(current))
        {
            if (canUseKeyboardMouse)
            {
                playerInput.SwitchCurrentControlScheme(
                    KeyboardScheme,
                    Keyboard.current,
                    Mouse.current
                );
            }
            else if (Gamepad.current != null)
            {
                playerInput.SwitchCurrentControlScheme(
                    GamepadScheme,
                    Gamepad.current
                );
            }
        }
        else if (current == KeyboardScheme &&
                 !canUseKeyboardMouse &&
                 Gamepad.current != null)
        {
            playerInput.SwitchCurrentControlScheme(
                GamepadScheme,
                Gamepad.current
            );
        }

        if (string.IsNullOrEmpty(playerInput.currentControlScheme))
        {
            Debug.LogWarning(
                "Không có control scheme phù hợp; cần thiết bị "
                + "hoặc cơ chế nhập khác.", this
            );
        }
    }

    public void BeginKeyboardJumpRebind()
    {
        if (jumpAction == null || rebindOperation != null)
        {
            return;
        }

        int index = FindJumpBindingIndex(KeyboardScheme);

        if (index < 0)
        {
            Debug.LogWarning(
                "Không tìm thấy binding Jump của KeyboardMouse.", this
            );
            return;
        }

        jumpWasEnabled = jumpAction.enabled;
        if (jumpWasEnabled)
        {
            jumpAction.Disable();
        }

        Debug.Log("Nhấn phím Jump mới; Escape để hủy.", this);

        rebindOperation = jumpAction
            .PerformInteractiveRebinding(index)
            .WithControlsHavingToMatchPath("<Keyboard>")
            .WithCancelingThrough("<Keyboard>/escape")
            .OnComplete(op => FinishRebind(op, true))
            .OnCancel(op => FinishRebind(op, false));

        rebindOperation.Start();
    }

    private void FinishRebind(
        InputActionRebindingExtensions.RebindingOperation operation,
        bool completed)
    {
        try
        {
            if (completed)
            {
                SaveOverrides();
                Debug.Log("Đã lưu binding Jump vừa đổi.", this);
            }
            else
            {
                Debug.Log("Đã hủy đổi phím Jump.", this);
            }
        }
        finally
        {
            operation.Dispose();
            rebindOperation = null;

            // Khôi phục nếu action trước đó đang bật.
            if (jumpWasEnabled &&
                playerInput != null &&
                playerInput.isActiveAndEnabled)
            {
                jumpAction.Enable();
            }

            PrintKeyboardJumpBinding();
        }
    }

    private int FindJumpBindingIndex(string scheme)
    {
        if (jumpAction == null)
        {
            return -1;
        }

        for (int i = 0; i < jumpAction.bindings.Count; i++)
        {
            InputBinding binding = jumpAction.bindings[i];

            // Ví dụ Jump chỉ có binding đơn (không composite).
            if (binding.isComposite || binding.isPartOfComposite)
            {
                continue;
            }

            string groups = binding.groups;
            if (string.IsNullOrEmpty(groups))
            {
                continue;
            }

            string[] names = groups.Split(';');
            foreach (string name in names)
            {
                if (string.Equals(
                    name.Trim(),
                    scheme,
                    StringComparison.OrdinalIgnoreCase))
                {
                    return i;
                }
            }
        }

        return -1;
    }

    private bool PairedDeviceCanUse(string path)
    {
        if (string.IsNullOrEmpty(path))
        {
            return false;
        }

        foreach (InputDevice device in playerInput.devices)
        {
            if (InputControlPath.TryFindControl(device, path) != null)
            {
                return true;
            }
        }

        return false;
    }

    private void WarnAboutIncompatibleActiveJumpOverride()
    {
        string scheme = playerInput.currentControlScheme;

        if (string.IsNullOrEmpty(scheme))
        {
            return;
        }

        int index = FindJumpBindingIndex(scheme);
        if (index < 0)
        {
            return;
        }

        InputBinding binding = jumpAction.bindings[index];

        // Null nghĩa là không override; empty có thể là
        // thao tác vô hiệu hóa binding có chủ đích.
        if (string.IsNullOrEmpty(binding.overridePath))
        {
            return;
        }

        if (!PairedDeviceCanUse(binding.effectivePath) &&
            PairedDeviceCanUse(binding.path))
        {
            Debug.LogWarning(
                "Jump override không khớp thiết bị hiện tại. "
                + "Có thể khôi phục binding mặc định.", this
            );
        }
    }

    // Nối với nút "Khôi phục Jump khi không tương thích".
    public void RestoreIncompatibleJumpDefault()
    {
        if (jumpAction == null || playerInput == null)
        {
            return;
        }

        int index = FindJumpBindingIndex(
            playerInput.currentControlScheme
        );

        if (index < 0)
        {
            Debug.LogWarning("Không có binding Jump để reset.", this);
            return;
        }

        InputBinding binding = jumpAction.bindings[index];

        if (string.IsNullOrEmpty(binding.overridePath) ||
            PairedDeviceCanUse(binding.effectivePath) ||
            !PairedDeviceCanUse(binding.path))
        {
            Debug.Log(
                "Không cần reset hoặc default cũng không khả dụng.",
                this
            );
            return;
        }

        jumpAction.RemoveBindingOverride(index);
        SaveOverrides();

        Debug.Log("Đã khôi phục Jump mặc định cho scheme hiện tại.", this);
        PrintKeyboardJumpBinding();
    }

    // Nối với nút "Đặt lại tất cả".
    public void ResetAllBindingsToDefaults()
    {
        if (playerInput == null || playerInput.actions == null)
        {
            return;
        }

        CancelRebindIfNeeded();

        playerInput.actions.RemoveAllBindingOverrides();
        PlayerPrefs.DeleteKey(PrefKey);
        PlayerPrefs.Save();

        Debug.Log("Đã xóa mọi binding override đã lưu.", this);
        PrintKeyboardJumpBinding();
    }

    private void LoadOverrides()
    {
        string json = PlayerPrefs.GetString(PrefKey, "");

        if (string.IsNullOrEmpty(json))
        {
            return;
        }

        try
        {
            playerInput.actions.LoadBindingOverridesFromJson(json);
        }
        catch (Exception exception)
        {
            // Ví dụ phục hồi khi dữ liệu bị hỏng.
            Debug.LogWarning(
                $"Không đọc được binding đã lưu: {exception.Message}",
                this
            );

            playerInput.actions.RemoveAllBindingOverrides();
            PlayerPrefs.DeleteKey(PrefKey);
            PlayerPrefs.Save();
        }
    }

    private void SaveOverrides()
    {
        string json = playerInput.actions.SaveBindingOverridesAsJson();

        PlayerPrefs.SetString(PrefKey, json);
        PlayerPrefs.Save();
    }

    private void PrintKeyboardJumpBinding()
    {
        int index = FindJumpBindingIndex(KeyboardScheme);
        if (index < 0)
        {
            return;
        }

        Debug.Log(
            "Jump/KeyboardMouse: "
            + jumpAction.GetBindingDisplayString(index),
            this
        );
    }

    private void CancelRebindIfNeeded()
    {
        // Cancel kích hoạt OnCancel và Dispose qua FinishRebind.
        if (rebindOperation != null)
        {
            rebindOperation.Cancel();
        }
    }

    private void OnDisable()
    {
        InputSystem.onDeviceChange -= OnDeviceChange;

        if (playerInput != null)
        {
            playerInput.onControlsChanged -= OnControlsChanged;
        }

        CancelRebindIfNeeded();
    }

    private void OnDestroy()
    {
        CancelRebindIfNeeded();
    }
}
```

### 7.4. Các quyết định trong code

**Lưu và khôi phục:** `Start` lấy `PlayerInput.actions`, tìm `Gameplay/Jump`, rồi load JSON đã lưu. `SaveOverrides` dùng bản actions runtime, không tùy ý sửa dữ liệu mặc định trên asset `GameControls.inputactions`.

**Rebind đúng binding:** `FindJumpBindingIndex("KeyboardMouse")` tìm binding đơn theo nhóm đã khai báo. `WithControlsHavingToMatchPath("<Keyboard>")` giữ việc đổi phím trong loại thiết bị bàn phím; `WithCancelingThrough` cho phép Escape hủy. Đoạn code chủ động Disable action trước khi bắt đầu rebinding và khôi phục trạng thái sau khi kết thúc.

**Operation lifecycle:** operation được `Dispose` trong `FinishRebind`. Khi menu/controller bị disable hoặc destroy, `CancelRebindIfNeeded` dừng việc chờ input. `OnDisable` hủy đăng ký các event của Input System để không còn listener treo khi object không hoạt động.

**Chuyển scheme:** khi Input System báo thêm/bớt/ngắt/nối thiết bị, script đánh dấu cờ và đợi tới `Update` tiếp theo để kiểm tra. Điều này giảm nguy cơ quyết định dựa vào pairing chưa cập nhật trong chính callback device event. Ví dụ là **single-player**, nơi việc chuyển sang keyboard/gamepad hiện có là chính sách hợp lệ.

**Không xóa tùy chỉnh chỉ vì unplug:** `EnsureUsableControlScheme` chỉ chuyển scheme. Khi gamepad trở lại, override gamepad đã lưu vẫn còn. Nếu một **override của scheme hiện hành** không resolve được trong cây control của thiết bị đã pair mà **đường mặc định** resolve được, `WarnAboutIncompatibleActiveJumpOverride` cảnh báo; người chơi có thể chọn khôi phục riêng binding đó.

**Reset có phạm vi:** `RestoreIncompatibleJumpDefault` chỉ bỏ override của binding Jump hiện hành **khi có bằng chứng default khả dụng**, còn `ResetAllBindingsToDefaults` xóa toàn bộ override và key lưu. Hai thao tác này nên có **nút UI và mô tả tách biệt**.

**Giới hạn để nhớ:** đây là ví dụ thiết kế cho một action `Jump` có **một binding đơn cho mỗi scheme**. Trong hệ thống thực có nhiều binding cùng nhóm, composite, action map UI hoặc nhiều thiết bị cùng loại, bạn phải xác định đúng binding bằng ID/role và tính quyền sở hữu từng thiết bị. `Keyboard.current`/`Mouse.current` chỉ được dùng ở đây như một lựa chọn fallback single-player, không phải lời giải cho multiplayer hay input accessibility đa nền tảng.

### 7.5. Nối ba Button

1. Gắn `InputBindingSettings` lên `Player` (đã có `PlayerInput`) hoặc GameObject `InputSettings` riêng; nếu dùng GameObject riêng, kéo chính `PlayerInput` của Player vào field **Player Input**.
2. Chọn Button **Đổi phím Jump**. Trong mục **On Click()**, bấm **+**, kéo GameObject có `InputBindingSettings` vào target, chọn **InputBindingSettings → BeginKeyboardJumpRebind()**.
3. Button **Khôi phục Jump nếu không tương thích**: nối `RestoreIncompatibleJumpDefault()`.
4. Button **Đặt lại tất cả**: nối `ResetAllBindingsToDefaults()`. Trong sản phẩm thật nên có bước xác nhận khi thao tác sẽ xóa nhiều tùy chỉnh.
5. Lưu scene. Chạy Play, mở Console, nhấn nút đổi phím rồi gõ `K`. Console phải in tên binding mới.
6. Dừng và chạy lại; nếu cấu hình đã được lưu vào PlayerPrefs, `Start` load lại override và Jump keyboard hiển thị `K`.
7. Nhấn Escape khi đang rebinding: thao tác phải hủy, không ghi nhận Escape thành phím Jump.
8. Reset All và chạy lại: Jump keyboard trở về mặc định Space; dữ liệu override đã lưu bị xóa.

### 7.6. Thử ngắt và nối gamepad

1. Kết nối gamepad trước khi Play (hoặc khi game đang chạy nếu nền tảng hỗ trợ hotplug), tương tác để PlayerInput chọn `Gamepad`.
2. Đổi sang gamepad đang được dùng; thử `Jump` bằng nút `buttonSouth` mặc định hoặc override đã đặt.
3. Ngắt gamepad; nếu keyboard/mouse có mặt và PlayerInput có thể đổi scheme, gameplay phải có đường input qua `KeyboardMouse`.
4. Kiểm tra Console: sự kiện device change/scheme change được xử lý; script **không gọi RemoveAllBindingOverrides** do gamepad bị ngắt.
5. Nối lại gamepad và thử điều khiển. Override của gamepad, nếu đã lưu đúng, **không bị mất chỉ bởi bước ngắt thiết bị**.
6. Nếu không có keyboard/mouse hay scheme khác phù hợp, hệ thống cần hiển thị hướng dẫn kết nối thiết bị hoặc cung cấp control scheme khác; không nên tiếp tục cho rằng người chơi có thể điều khiển bình thường.

**Không đảm bảo mọi nền tảng tự động hotplug giống nhau.** Tính năng kết nối lại, quyền truy cập thiết bị và hỗ trợ input trên Windows, macOS, Linux, Android/iOS, web hay console phụ thuộc Input System và nền tảng. Kiểm tra trên bản build/thiết bị đích, không chỉ trong Editor.

### 7.7. Thử override cũ không hợp với thiết bị mới

Trường hợp có ý nghĩa để test: giả sử `Jump` của nhóm `Gamepad` đã được override tới một control đặc thù không tồn tại trên gamepad hiện đang pair, trong khi default `<Gamepad>/buttonSouth` vẫn tồn tại.

1. Tạo một dữ liệu override như vậy bằng môi trường test/thiết bị khác hoặc bằng một công cụ kiểm thử có chủ đích; không cần làm giả thiết bị từ Inspector.
2. Tải lại overrides và chuyển sang Gamepad hiện tại.
3. Kiểm tra `WarnAboutIncompatibleActiveJumpOverride` thông báo khi effective path không resolve mà default path resolve.
4. Gọi `RestoreIncompatibleJumpDefault` bằng nút tương ứng.
5. Xác nhận `overridePath` của binding đó bị bỏ và Jump hoạt động lại với default; lưu JSON để lần sau giữ cấu hình đã sửa.
6. Xác nhận những override không liên quan (ví dụ phím Jump bàn phím) **không bị xóa**.

**Hạn chế quan trọng:** phép kiểm tra path chỉ xác nhận layout/control có thể resolve; nó không phát hiện mọi lỗi về firmware, bàn phím vật lý đặc biệt, xung đột action, deadzone, processor hay accessibility. Không dùng phép kiểm tra này để âm thầm xóa mọi binding mà người chơi đã tùy chỉnh.

## 8. Lưu theo profile, thao tác UI và các trường hợp mở rộng

### 8.1. Mỗi người chơi cần storage key riêng

Mẫu dùng một `PrefKey` chung vì chỉ có **một người chơi**. Với nhiều tài khoản hoặc local co-op, thiết lập input phải theo profile hoặc `PlayerInput` tương ứng:

```text
GAME_UNITY_Bindings_v1_profile_001
GAME_UNITY_Bindings_v1_profile_002
```

Khi có nhiều PlayerInput, mỗi người có thể dùng action instance riêng, có thiết bị pair riêng và có thể cần profile thiết bị riêng. Thao tác load/save phải trỏ đúng **actions của người đó**. Đừng dùng một biến `static` chứa override đang hoạt động rồi vô tình áp cho mọi người chơi.

### 8.2. Hiển thị binding đúng thiết bị đang hoạt động

Menu cài đặt nên lấy **display string** từ binding của scheme hiện tại. Ví dụ:

```csharp
int index = FindJumpBindingIndex(
    playerInput.currentControlScheme
);

if (index >= 0)
{
    string label = jumpAction.GetBindingDisplayString(index);
    Debug.Log($"Nút Jump hiện tại: {label}");
}
```

Đoạn này được đặt **bên trong class `InputBindingSettings`** vì nó dùng helper `FindJumpBindingIndex` và field `jumpAction`. Trong UI thật, thay `Debug.Log` bằng cập nhật label tương ứng.

Đừng chỉ hiển thị “Press Space” hard-code. Sau rebind, UI phải đọc lại display string; khi chuyển từ keyboard sang gamepad, UI cũng cần đổi gợi ý điều khiển. Với gamepad icon, có thể xây cơ chế ánh xạ control path/layout sang sprite icon và chuẩn bị đường fallback chữ khi không có icon phù hợp.

### 8.3. Composite, thiết bị hỗ trợ một phần và interaction

- **Composite `Move`:** cần hiển thị/rebind từng hướng của composite W/A/S/D. Với mỗi part, dùng binding index/ID riêng và kiểm tra `isPartOfComposite`.
- **Nhiều gamepad layouts:** `<Gamepad>/buttonSouth` là control theo layout tổng quát, không phải tên in trên mọi tay cầm. Một override trỏ tới control chỉ có ở loại gamepad riêng có thể không tương thích với thiết bị khác.
- **Interaction:** ví dụ hold/tap có thể khiến cùng một nút cho hành vi khác nhau. Phép kiểm tra binding path không thay thế kiểm tra action interaction.
- **Processors:** deadzone/invert có thể là cấu hình riêng, không phải binding path. Hãy tách menu chỉnh độ nhạy/invert với menu rebinding để tránh nhầm mục đích.
- **On-screen controls:** thiết bị ảo do UI cung cấp có thể tham gia Input System theo layout đã cấu hình. Cần kiểm tra tương tác với control scheme, UI module và vòng đời GameObject của các on-screen controls.

### 8.4. Đừng reset tùy chỉnh hợp lệ do thiết bị vắng mặt

Giả sử người chơi có cả keyboard và tay cầm với binding riêng:

```text
KeyboardMouse/Jump default: Space
KeyboardMouse/Jump override: K

Gamepad/Jump default: buttonSouth
Gamepad/Jump override: rightShoulder
```

Khi ngắt gamepad, hệ thống có thể chuyển sang keyboard; lúc này Jump vẫn dùng **K**, vì đó là tùy chỉnh phù hợp. Gamepad override **rightShoulder** vẫn được lưu. Khi nối gamepad trở lại và scheme chuyển về Gamepad, người chơi có thể tiếp tục dùng **rightShoulder**.

Chỉ khi một override không còn resolve được trên **thiết bị hiện hành**, hoặc người chơi chủ động yêu cầu reset, mới xét việc bỏ riêng override đó. Nếu muốn cho phép nhiều tay cầm có layout rất khác nhau, nên thiết kế **profile thiết bị riêng** thay vì xóa preference mỗi khi đổi thiết bị.

## 9. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Lưu rồi mà lần Play sau vẫn về Space | Chưa gọi Save sau rebind, key khác, hoặc Load trên sai actions instance. | Dùng `playerInput.actions`, log JSON/key lúc phát triển, Save sau OnComplete và Load lúc khởi tạo. |
| Rebind thành công nhưng gameplay vẫn dùng phím cũ | UI sửa action asset khác với bản PlayerInput đang dùng, hoặc action map/binding khác. | Kiểm tra `PlayerInput.actions`, tên map/action, binding group và scheme hiện hành. |
| Rebind nhận nhầm gamepad khi đang đổi keyboard | Không lọc loại control trong operation. | Giới hạn `WithControlsHavingToMatchPath("<Keyboard>")` hoặc filter phù hợp. |
| Escape bị ghi thành binding thay vì hủy | Chưa đặt cancel path hoặc chọn sai control. | Dùng `WithCancelingThrough("<Keyboard>/escape")` và xử lý OnCancel. |
| Chọn nút đổi phím rồi không nhận input | Action còn enabled, PlayerInput chưa sẵn sàng, operation không được Start hoặc UI mất focus. | Kiểm tra Console, Disable action khi cần, gọi Start và giữ focus cửa sổ Game view. |
| Gamepad rút nhưng game vẫn đợi gamepad | Scheme bị khóa, không có keyboard fallback hoặc PlayerInput không auto-switch theo cấu hình. | Kiểm tra PlayerInput/pairing, hỗ trợ scheme thay thế và thông báo khi thiếu thiết bị. |
| Ngắt gamepad khiến mất mọi tùy chỉnh | Code gọi `RemoveAllBindingOverrides` khi thấy device removed. | Chỉ chuyển scheme; giữ override của thiết bị vắng mặt. |
| Tay cầm mới không dùng được binding cũ | Override path không tồn tại trên layout thiết bị hiện tại. | Kiểm tra effective/default path và cho phép reset **đúng binding**; không xóa mọi profile. |
| Reset trên màn hình nhưng lần khởi động sau phím cũ quay lại | Đã xóa override runtime nhưng chưa cập nhật dữ liệu lưu. | Xóa/sửa key PlayerPrefs hoặc Save JSON sau reset. |
| Một người đổi phím làm người khác cũng đổi | Dùng chung actions instance hoặc một key override cho nhiều PlayerInput/profile. | Tách actions, device pairing và storage per-player. |
| UI Button không click được khi bật Input System mới | EventSystem/UI Input Module không tương thích hoặc chưa có device input cho UI. | Dùng module UI phù hợp và kiểm tra focus/selection. |
| Phím Jump và Interact trùng làm chạy hai hành động | Chưa có chính sách conflict detection. | Duyệt binding trong map/scheme để cảnh báo, cho phép có chủ đích hoặc đề nghị đổi. |
| JSON không áp sau cập nhật game | Binding IDs/structure đổi hoặc dữ liệu cũ không còn tương thích. | Đặt phiên bản schema, test migration, fallback mặc định và thông báo phù hợp. |
| Mobile không có keyboard/gamepad vẫn không điều khiển được | Chưa thiết kế touch/on-screen controls. | Thêm scheme và UI input phù hợp nền tảng, không chỉ reset binding. |
| Game hiện “Không có scheme” dù đã cắm gamepad | Thiết bị chưa pair, không khớp requirements hoặc PlayerInput bị cấu hình khác. | Kiểm tra `playerInput.devices`, scheme requirements và thời điểm device change. |

## 10. Kiểm thử có hệ thống

### 10.1. Ma trận thực hành

| Test | Bước thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Lưu keyboard override** | Rebind Jump Space → K, thoát và mở lại game. | Keyboard Jump còn là K. |
| **T2 — Hủy rebind** | Bắt đầu rebind, nhấn Escape. | Override trước đó giữ nguyên; không lưu Escape. |
| **T3 — Reset All** | Sau khi đổi nhiều binding, nhấn Reset All và mở lại. | Các binding trở về default, không có override cũ. |
| **T4 — Mất gamepad** | Đang dùng gamepad, rút thiết bị khi keyboard/mouse có sẵn. | Có scheme tương thích khác; không xóa override gamepad. |
| **T5 — Nối lại gamepad** | Nối lại thiết bị, chọn dùng nó. | Binding gamepad đã lưu vẫn có hiệu lực nếu layout hỗ trợ. |
| **T6 — Layout khác** | Nạp override chỉ có ở gamepad cũ trên gamepad khác. | Cảnh báo không tương thích, có đường reset đúng binding nếu default dùng được. |
| **T7 — Không thiết bị thay thế** | Rút thiết bị duy nhất. | Cảnh báo/UX yêu cầu thiết bị hoặc cách điều khiển khác; game không khẳng định input vẫn hoạt động. |
| **T8 — Trùng phím** | Gán Jump và Interact cùng key. | UI đưa ra thông báo theo chính sách của game, không im lặng che giấu xung đột. |
| **T9 — Nhiều người chơi** | Hai PlayerInput khác profile đổi binding khác nhau. | Dữ liệu của mỗi người tách biệt, không giành device. |
| **T10 — Bản build** | Thử trên Windows/macOS/console/mobile đích theo phạm vi sản phẩm. | Input, lưu/tải và hotplug phù hợp thiết bị thật. |

### 10.2. Phân biệt test trên Editor và thiết bị thật

Input System thường cung cấp công cụ **Input Debugger** và khả năng mô phỏng/ghi nhận sự kiện để hỗ trợ kiểm tra. Bạn có thể kiểm tra binding path, control scheme và dữ liệu của PlayerInput ngay trong Editor, nhưng phải thử lại:

- Lưu/tải giữa **những lần chạy ứng dụng thật**, không chỉ khi nhấn/tắt Play trong cùng Editor.
- Gamepad thuộc nhiều layout và hãng, nếu sản phẩm tuyên bố hỗ trợ nhiều loại.
- Rút/kết nối lại USB/Bluetooth, ngủ/khôi phục thiết bị, chuyển cửa sổ và thay scene.
- Thiết bị có hoặc không có bàn phím, chuột; touch/virtual controls nếu dùng mobile.
- Các trường hợp pause game, mở menu, chuyển action map sang `UI` rồi quay lại `Gameplay`.

**Đo hiệu năng** vẫn quan trọng: không nên mỗi `Update` quét tất cả binding của mọi action để tìm lỗi compatibility. Gắn việc kiểm tra vào **sự kiện thiết bị/scheme thay đổi**, thao tác xác nhận rebind hoặc điểm tải profile; phần ví dụ dùng cờ để xử lý một lần sau event.

## 11. Bài tập vận dụng

### Bài 1 — Dự đoán cấu hình sau unplug

`Jump` có default keyboard `Space`, default gamepad `buttonSouth`. Người chơi đã đổi keyboard thành `K` và gamepad thành `rightShoulder`, cả hai override đã Save. Họ rút gamepad trong khi keyboard/mouse còn hoạt động.

**Hỏi:** scheme nào nên được sử dụng, phím Jump là gì, và override gamepad có nên bị xóa không?

### Bài 2 — Khôi phục có phạm vi

Override gamepad trỏ tới control không có trên gamepad mới, trong khi default `buttonSouth` vẫn resolve được. Keyboard Jump của người chơi đã tùy chỉnh thành `K`.

**Hỏi:** nên gọi `RemoveBindingOverride(index)` hay `RemoveAllBindingOverrides()`? Sau thao tác, phải lưu thế nào để chỉ reset gamepad Jump mà vẫn giữ keyboard K?

### Bài 3 — Load sai bản actions

UI cài đặt dùng một reference tới asset `GameControls.inputactions` trong Project; gameplay lại đọc `playerInput.actions` của PlayerInput đang chạy. Khi menu rebind, gameplay không nhận thay đổi.

**Hỏi:** lỗi nằm ở đâu? Cần lấy và lưu/load override trên đối tượng nào?

### Bài 4 — Tránh index cứng

Action `Move` có 2D Vector composite với bốn part W/A/S/D, và một binding Gamepad leftStick. Bạn cần cho người chơi rebind riêng **Up**.

**Hỏi:** tại sao không gọi `PerformInteractiveRebinding(0)` theo thói quen? Nên xác định binding nào và cần chú ý `isComposite`, `isPartOfComposite` ra sao?

### Bài 5 — Thiết kế dự phòng trên mobile

Một trò chơi chạy trên điện thoại có Touchscreen nhưng không có keyboard/mouse/gamepad. Action map chỉ có `KeyboardMouse` và `Gamepad`.

**Hỏi:** tại sao reset mọi override vẫn không giúp người chơi điều khiển? Hãy đề xuất cách bổ sung scheme/binding UI phù hợp.

### Tự đối chiếu

**Bài 1:** chuyển sang `KeyboardMouse` nếu PlayerInput pairing và requirements hỗ trợ. Jump dùng **K**. Giữ override `rightShoulder` của gamepad để khi thiết bị tương thích trở lại người chơi không phải cài lại.

**Bài 2:** chỉ `RemoveBindingOverride(index)` của binding Jump thuộc gamepad, sau đó `SaveBindingOverridesAsJson()` và ghi lại JSON. Không gọi Reset All vì thao tác đó xóa cả tùy chỉnh K ở keyboard.

**Bài 3:** menu đã sửa **khác InputActionAsset instance** với thứ gameplay sử dụng. Lấy `playerInput.actions` của đúng người chơi, thao tác rebinding và Save/Load trên bản actions đó.

**Bài 4:** index `0` có thể là **composite root**, không phải part Up, và thứ tự thay đổi khi asset được sửa. Tìm binding part `Up` theo ID/nhóm/đặc điểm phù hợp rồi gọi rebinding ở **index của part**, không phải index root.

**Bài 5:** không có device nào đáp ứng hai scheme hiện tại. Phải thêm **Touch/on-screen controls** hoặc một sơ đồ UI input dùng được với thiết bị đó, ghép Action bindings và module UI phù hợp. Reset override không tự tạo ra nguồn input mới.

## 12. Checklist trước khi phát hành

- [ ] Gameplay dùng **Input Actions**, không hard-code phím trong mọi component.
- [ ] Input Actions asset có action maps, binding groups và control schemes được định nghĩa nhất quán.
- [ ] `PlayerInput` sử dụng đúng action asset và quản lý device pairing theo mô hình một hay nhiều người chơi.
- [ ] Rebind nhắm đúng binding/part, giới hạn loại thiết bị, hỗ trợ hủy và Dispose operation.
- [ ] Có chính sách phát hiện/giải quyết trùng phím với action khác.
- [ ] Sau rebind hợp lệ, đã lưu JSON từ **bản actions đang hoạt động** và đã kiểm tra tải lại qua phiên chơi.
- [ ] Có tính đến migration hoặc fallback nếu phiên bản Action Asset thay đổi.
- [ ] Thiết bị bị ngắt sẽ kích hoạt fallback scheme nếu có, **không tự xóa** tùy chỉnh của thiết bị tạm vắng.
- [ ] Override không phù hợp với layout hiện hành được kiểm tra có điều kiện; reset riêng binding hoặc reset toàn bộ là những thao tác **khác nhau**.
- [ ] Khi không có scheme hợp lệ, UI nêu rõ thiết bị/đường điều khiển cần thiết.
- [ ] Đã thử khôi phục mặc định và đảm bảo JSON/PlayerPrefs cũng được cập nhật.
- [ ] Nếu có nhiều người chơi, key lưu và thiết bị pair được tách theo player/profile.
- [ ] Đã thử UI input, hotplug và lưu/tải trên bản build và thiết bị đích; theo dõi lỗi/chi phí xử lý bằng Console và Profiler.

**Kết quả mong đợi:** người học xây được menu đổi phím bằng Unity Input System, lưu chính xác binding overrides của người chơi, hiển thị binding đang có hiệu lực và khôi phục mặc định khi thật sự cần. Khi thiết bị điều khiển không còn khả dụng, game có thể chuyển sang scheme dự phòng mà **không xóa nhầm lựa chọn đã lưu**, giúp trải nghiệm nhập liệu nhất quán hơn giữa scene, phiên chơi và thiết bị khi phát hành game Unity.
