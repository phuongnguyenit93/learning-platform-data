# Thiết lập dự án mẫu để kiểm tra chuỗi công cụ

> Một dự án mẫu kiểm tra chuỗi công cụ phải đi hết một đường ngắn từ mã và tài nguyên nguồn đến hành vi quan sát được trong bản chạy. Nguyên tắc cốt lõi là chỉ kết luận cho lớp đã có bằng chứng: mở được editor, kiểm tra headless đạt và chạy được bản xuất là ba kết quả khác nhau.

## Mục tiêu học tập

- Chọn một lát cắt gameplay nhỏ để kiểm tra nhiều ranh giới công cụ mà không biến nó thành sản phẩm lớn.
- Thiết lập các cổng nghiệm thu riêng cho nguồn, import, chạy scene, kiểm tra tự động và bản xuất.
- Phân biệt kết quả headless với khả năng hiển thị, tiếp nhận thiết bị đầu vào và chạy trên máy đích.
- Gắn log, mã thoát và mã phiên bản mẫu vào đúng lần chạy để tránh nhận nhầm bằng chứng cũ.
- Thu hẹp lỗi theo cổng đầu tiên thất bại và kiểm tra lại từ nguồn đã bàn giao.

## 1. Dự án mẫu cần trả lời câu hỏi nào?

Một công cụ có thể khởi động nhưng chưa tham gia đúng vào quy trình làm game. Editor nhận diện cú pháp chưa chứng minh runtime dùng đúng script; runtime chạy được chưa chứng minh ảnh nguồn được import và đóng gói; một tệp thực thi được sinh ra chưa chứng minh nó có đủ dữ liệu đi kèm.

Dự án mẫu trong bài là **phép thử tích hợp chuỗi công cụ**, không phải benchmark engine, bài đánh giá chất lượng đồ họa hay bộ kiểm thử đầy đủ cho game thật. Giá trị của nó nằm ở đường đi có thể lặp lại:

```mermaid
flowchart LR
    A["Mã và tài nguyên nguồn"] --> B["Import bằng engine đã chốt"]
    B --> C["Scene chính nạp đúng script"]
    C --> D["Lệnh đổi trạng thái gameplay"]
    D --> E["Phản hồi và tài nguyên hiển thị"]
    D --> F["Smoke test và mã thoát"]
    E --> G["Bản xuất trên nền tảng đích"]
    F --> G
    G --> H["Đọc lại bằng chứng của đúng bản dựng"]
```

Một dòng “Hello World” kiểm tra được một phần đường khởi động, nhưng bỏ qua nhiều ranh giới của game: scene, tài nguyên, input, trạng thái và gói xuất. Ở chiều ngược lại, đưa multiplayer, tài khoản, thanh toán hoặc thư viện tải từ mạng vào dự án mẫu sẽ làm khó phân biệt lỗi công cụ với lỗi dịch vụ và logic nghiệp vụ.

### 1.1. Chọn một lát cắt nhỏ nhưng xuyên lớp

Một mẫu hữu ích có thể chỉ gồm:

- Một scene chính được chỉ định rõ.
- Một ảnh nguồn được import, không dựa vào đường dẫn tuyệt đối trên máy tác giả.
- Một hành động từ bàn phím làm thay đổi trạng thái.
- Một vật phẩm có thể nhận đúng một lần.
- Một số điểm hiển thị từ trạng thái, không tự tăng theo hoạt ảnh.
- Một điều kiện hoàn tất và khả năng bắt đầu lại.
- Một chế độ kiểm tra tự động có đầu ra và mã thoát xác định.

Sự đơn giản này có chủ đích. Bài không cần vật lý liên tục để biết bộ công cụ có đi hết đường chạy hay không. Nếu dự án đích bắt buộc sử dụng C#, plugin native hoặc một nền tảng di động, phải thêm một phép thử đúng phụ thuộc ấy. Mẫu GDScript dưới đây không thể xác nhận SDK Android, chuỗi biên dịch C# hay ABI của plugin chưa được đưa vào.

### 1.2. Kiểm tra công cụ không đồng nghĩa kiểm tra mọi chức năng

| Bằng chứng quan sát được | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| `--version` trả thông tin engine | Executable đó khởi động và báo danh tính | Editor đang mở cũng là executable ấy |
| Import hoàn tất, không có lỗi nguồn bị bỏ qua | Các tài nguyên cần cho lượt import được xử lý | Gói xuất chứa mọi tài nguyên cần thiết |
| Smoke test từ main scene đạt | Đường khởi tạo scene và các hợp đồng được test đã hoạt động trong cấu hình đó | Phím thật, GPU thật và bố cục đều đúng |
| Chơi bằng bàn phím trong cửa sổ | Đường input và phản hồi đang quan sát hoạt động | Bản xuất độc lập cũng hoạt động |
| Bản xuất tự kiểm tra đạt | Artifact đó chạy và vượt bộ kiểm tra trong môi trường đã ghi | Mọi máy cùng hệ điều hành đều chạy được |
| Một máy khác nhận nguồn và làm lại đạt | Quy trình đã lặp lại được ở máy ấy | Tệp nhị phân sinh lại chắc chắn giống từng byte |

Tính tái lập ở đây trước hết là **lặp lại được quy trình và hành vi nghiệm thu**. Muốn cam kết bản dựng xác định từng byte cần kiểm soát thêm toolchain, môi trường, timestamp và đặc tính build; đó không phải điều tự suy ra từ mẫu.

## 2. Đặt các cổng nghiệm thu trước khi tạo dự án

Một cổng có đầu vào, thao tác, điều kiện đạt và bằng chứng. Tránh một ô duy nhất mang tên “toolchain OK”. Cổng sau không xóa kết quả thất bại của cổng trước.

| Cổng | Đường cần kiểm tra | Điều kiện đạt của mẫu | Bằng chứng cần giữ |
| --- | --- | --- | --- |
| G0 — Danh tính | Executable và nguồn | Ghi đúng đường executable, chuỗi phiên bản, nguồn đang dùng | Phiếu môi trường, mã bản nguồn |
| G1 — Import | Nguồn → tài nguyên runtime | Engine import được SVG và nạp được script/scene | Mã thoát và log import của lượt hiện tại |
| G2 — Main scene | Khởi động → trạng thái đầu | Cửa sổ mở đúng mẫu; HUD hiện 0 điểm, 6 lượt | Dấu `TOOLCHAIN_READY`, quan sát cửa sổ |
| G3 — Luật và kết nối | Main scene → thao tác ngữ nghĩa → HUD | 20 kiểm tra mẫu đều đạt, process trả 0 | Dấu PASS có mã mẫu, log và mã thoát |
| G4 — Thiết bị thực | Bàn phím → scene → hình ảnh | Bấm được, không lặp do giữ phím; nhặt một lần, thắng/thua, chơi lại | Phiếu chạy bằng tay trên thiết bị ghi rõ |
| G5 — Artifact | Preset/templates → gói độc lập | Bản xuất vừa tạo chạy được ngoài thư mục nguồn và đạt cùng smoke test | Hash cả gói, log bản xuất, phiếu chạy bằng tay |

Các giá trị 20 kiểm tra, 6 lượt và đường đi trong bài là quy ước của phòng thực hành này, không phải chuẩn chung của Godot hay chuẩn chất lượng game.

### 2.1. Phiếu môi trường tối thiểu

Trước khi chạy, ghi dữ kiện thực của máy. Không điền một phiên bản theo trí nhớ hoặc dùng từ “latest” làm định danh.

```text
Sample ID: tc-parcel-v1
Source revision or source archive hash: <giá trị thực>
Engine executable: <đường dẫn tuyệt đối>
Engine --version: <toàn bộ chuỗi thực nhận>
Host OS and architecture: <giá trị thực>
Language/runtime: GDScript, standard Godot build
Renderer used for GUI: <giá trị thực>
Export target/preset: <nền tảng, kiến trúc, tên preset>
Export template version: <giá trị thực>
Run ID: <mã riêng cho lần chạy>
Result G0..G5: NOT_RUN / PASS / FAIL / BLOCKED
```

Một máy có nhiều bản Godot cần ghi đường dẫn đầy đủ thay vì chỉ `godot` trong PATH. Standard build và bản hỗ trợ C# không được dùng lẫn để kết luận về một dự án có C#. Khi chuyển sang Unity hoặc Unreal Engine, giữ nguyên ý tưởng các cổng nhưng thay thao tác và bằng chứng theo chuỗi công cụ tương ứng.

## 3. Sản phẩm mẫu: “Kiện thư sáu lượt”

### 3.1. Phạm vi và luật cố định

Mẫu dùng Godot 4.x/GDScript và các API được nêu trong phần tham khảo. Khi sử dụng trong nhóm, hãy chốt một bản engine cụ thể, dùng tài liệu tương ứng và lưu kết quả kiểm tra; đừng để nhánh tài liệu `stable` thay cho phiên bản môi trường.

Bàn chơi có 5 cột, 3 hàng. Gốc lưới ở góc trên trái, X tăng sang phải, Y tăng xuống dưới:

- Nhân vật bắt đầu ở `(0, 1)`.
- Kiện thư nằm ở `(2, 1)`.
- Trạm giao nằm ở `(4, 1)`.
- Có 6 lượt di chuyển hợp lệ; mỗi lượt đi đúng một ô theo bốn hướng.
- Đi ra ngoài lưới hoặc gửi lệnh lạ không đổi trạng thái và không tiêu lượt.
- Lần đầu đi tới ô kiện thư nhận 1 điểm; đi lại qua ô ấy không nhận thêm.
- Khi đã có thư và tới trạm giao thì thắng. Kiểm tra thắng trước hết lượt, nên giao đúng ở lượt cuối vẫn thắng.
- Nếu đã dùng hết lượt mà chưa thắng thì thua; sau kết thúc không nhận thêm lệnh di chuyển.
- Phím R tạo ván mới; không giữ lại điểm hoặc lượt của ván cũ.

Mẫu không dùng mạng, vật lý liên tục, âm thanh, plugin hay dịch vụ ngoài. Đối tượng hình học và ảnh SVG được tạo riêng cho bài. Không có tải asset từ Internet khi chơi.

### 3.2. Cây nguồn ban đầu

Tạo một thư mục thực hành riêng, không chép lên một game đang làm. Mẫu có năm tệp nguồn sau:

```text
toolchain-parcel/
├── project.godot
├── main.tscn
├── main.gd
├── rules.gd
└── assets/
    └── parcel.svg
```

Các thư mục import/cache và tệp metadata được engine tạo khi mở là đầu ra của công cụ. Khi thiết lập export, editor còn tạo `export_presets.cfg`; phần cấu hình chia sẻ và metadata cần thiết của đúng phiên bản engine phải đi cùng nguồn bàn giao. Tệp log và sản phẩm xuất nên nằm ở thư mục anh em, không đặt trong `assets/` để rồi vô tình đóng gói chúng.

### 3.3. Cấu hình `project.godot`

Dùng đường tài nguyên tương đối với dự án. Mã `tc-parcel-v1` được in trong log và HUD để phát hiện chạy nhầm mẫu, nhưng nó không thay thế hash nguồn hay mã build.

```ini
config_version=5

[application]
config/name="Toolchain Parcel"
config/version="tc-parcel-v1"
run/main_scene="res://main.tscn"

[display]
window/size/viewport_width=640
window/size/viewport_height=360

[rendering]
renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"
environment/defaults/default_clear_color=Color(0.06, 0.08, 0.12, 1)
```

Compatibility là lựa chọn của phòng thử đơn giản này, không phải bảo đảm mọi GPU đều hỗ trợ. Nếu dự án cần renderer khác, tạo một biến thể có định danh và chạy lại những cổng liên quan; không đổi renderer rồi gộp log cũ vào kết luận mới.

### 3.4. Tài nguyên `assets/parcel.svg`

Ảnh cố ý là tệp bên ngoài script. Nếu chỉ vẽ toàn bộ hình bằng mã, mẫu sẽ không phát hiện được lỗi trong đoạn import ảnh.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
  <rect x="1" y="2" width="14" height="12" rx="2" fill="#f5c65d"/>
  <path d="M2 4 L8 9 L14 4" fill="none" stroke="#253249" stroke-width="1.5"/>
  <path d="M2 13 L6 9 M14 13 L10 9" fill="none" stroke="#253249"/>
</svg>
```

Với tài nguyên đã được Godot import, nạp bằng cơ chế tài nguyên như `preload`/`load`, thay vì giả định luôn có tệp ảnh thô trong bản xuất để tự đọc bằng API tệp. Mã dưới nạp `parcel.svg` như một `Texture2D`.

### 3.5. Lõi luật `rules.gd`

Lõi không biết cửa sổ, phím hay renderer. Hàm trả trạng thái mới và quyết định chấp nhận, giúp kiểm tra rằng lệnh bị từ chối không để lại cập nhật nửa chừng.

```gdscript
extends RefCounted

const SIZE := Vector2i(5, 3)
const PARCEL := Vector2i(2, 1)
const DEPOT := Vector2i(4, 1)
const DIRECTIONS := {
    "left": Vector2i(-1, 0),
    "right": Vector2i(1, 0),
    "up": Vector2i(0, -1),
    "down": Vector2i(0, 1)
}

static func new_game() -> Dictionary:
    return {
        "position": Vector2i(0, 1),
        "remaining": 6,
        "has_parcel": false,
        "score": 0,
        "phase": "playing"
    }

static func apply(source: Dictionary, command: String) -> Dictionary:
    var next: Dictionary = source.duplicate(true)
    if source["phase"] != "playing":
        return {"accepted": false, "state": next, "reason": "finished"}
    if not DIRECTIONS.has(command):
        return {"accepted": false, "state": next, "reason": "unknown"}

    var position: Vector2i = source["position"]
    var target: Vector2i = position + DIRECTIONS[command]
    if target.x < 0 or target.y < 0 or target.x >= SIZE.x or target.y >= SIZE.y:
        return {"accepted": false, "state": next, "reason": "outside"}

    next["position"] = target
    next["remaining"] -= 1
    if target == PARCEL and not next["has_parcel"]:
        next["has_parcel"] = true
        next["score"] += 1

    if target == DEPOT and next["has_parcel"]:
        next["phase"] = "won"
    elif next["remaining"] == 0:
        next["phase"] = "lost"

    return {"accepted": true, "state": next, "reason": "moved"}
```

Hàm này nhận trạng thái nội bộ do `new_game` và chính `apply` tạo. Nó kiểm tra tập lệnh, không phải một bộ validator cho dữ liệu tải từ mạng hoặc save do bên ngoài cung cấp. Nếu đưa dữ liệu ngoài vào, cần bổ sung ranh giới kiểm tra riêng; đừng dùng một dictionary giả với field thiếu rồi coi lỗi ấy là “engine không ổn định”.

### 3.6. Scene chính `main.tscn`

Scene chủ động nhỏ để dễ xem chỗ nối script. Nó không chứa node có tên do người đọc phải tự đoán.

```ini
[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://main.gd" id="1_main"]

[node name="ToolchainParcel" type="Node2D"]
script = ExtResource("1_main")
```

### 3.7. Script kết nối và smoke test `main.gd`

`_dispatch` là cùng một đường cập nhật cho phím thật và smoke test. Smoke test gọi lệnh ngữ nghĩa, **không giả vờ đã kiểm tra thiết bị bàn phím thật**. HUD được đọc lại sau cập nhật để tránh trường hợp luật đúng nhưng scene chưa nối với lớp hiển thị.

```gdscript
extends Node2D

const Rules = preload("res://rules.gd")
const ParcelTexture = preload("res://assets/parcel.svg")
const SAMPLE_ID := "tc-parcel-v1"
const ORIGIN := Vector2(80, 88)
const CELL := 64.0

var state: Dictionary = Rules.new_game()
var hud: Label
var checks := 0
var failures: Array[String] = []

func _ready() -> void:
    hud = Label.new()
    hud.position = Vector2(24, 16)
    add_child(hud)
    _refresh()
    print("TOOLCHAIN_READY id=%s engine=%s" % [
        SAMPLE_ID, Engine.get_version_info()["string"]
    ])
    if OS.get_cmdline_user_args().has("--toolchain-smoke"):
        call_deferred("_smoke")

func _unhandled_key_input(event: InputEvent) -> void:
    if not (event is InputEventKey):
        return
    if not event.pressed or event.echo:
        return
    match event.keycode:
        KEY_LEFT: _dispatch("left")
        KEY_RIGHT: _dispatch("right")
        KEY_UP: _dispatch("up")
        KEY_DOWN: _dispatch("down")
        KEY_R: _reset()

func _dispatch(command: String) -> Dictionary:
    var result: Dictionary = Rules.apply(state, command)
    state = result["state"]
    _refresh()
    return result

func _reset() -> void:
    state = Rules.new_game()
    _refresh()

func _refresh() -> void:
    var phase_text: String = {
        "playing": "ĐANG CHƠI", "won": "THẮNG", "lost": "HẾT LƯỢT"
    }[state["phase"]]
    hud.text = "%s | Điểm: %d | Lượt: %d\nMũi tên: đi một ô. R: chơi lại. %s" % [
        SAMPLE_ID, state["score"], state["remaining"], phase_text
    ]
    queue_redraw()

func _draw() -> void:
    for y in range(Rules.SIZE.y):
        for x in range(Rules.SIZE.x):
            draw_rect(Rect2(ORIGIN + Vector2(x, y) * CELL,
                Vector2.ONE * CELL), Color("#78869e"), false, 1.0)
    draw_rect(Rect2(ORIGIN + Vector2(Rules.DEPOT) * CELL + Vector2(5, 5),
        Vector2(54, 54)), Color("#6fe1a4"), false, 3.0)
    if not state["has_parcel"]:
        draw_texture_rect(ParcelTexture,
            Rect2(ORIGIN + Vector2(Rules.PARCEL) * CELL + Vector2(12, 12),
                Vector2(40, 40)), false)
    draw_rect(Rect2(ORIGIN + Vector2(state["position"]) * CELL + Vector2(16, 16),
        Vector2(32, 32)), Color("#75c9ff"))

func _check(ok: bool, label: String) -> void:
    checks += 1
    if not ok:
        failures.append(label)
        push_error("TOOLCHAIN_CHECK_FAIL " + label)

func _smoke() -> void:
    _check(name == "ToolchainParcel", "01_main_scene")
    _check(ProjectSettings.get_setting("application/config/version") == SAMPLE_ID,
        "02_sample_id")
    _check(ParcelTexture.get_width() == 16 and ParcelTexture.get_height() == 16,
        "03_imported_texture")
    _check(hud.text.contains("Điểm: 0") and state["remaining"] == 6,
        "04_initial_hud")

    var before: Dictionary = state.duplicate(true)
    var result: Dictionary = _dispatch("left")
    _check(not result["accepted"] and state == before, "05_boundary")
    result = _dispatch("teleport")
    _check(not result["accepted"] and state == before, "06_unknown_command")
    result = _dispatch("right")
    _check(result["accepted"] and state["position"] == Vector2i(1, 1)
        and state["remaining"] == 5, "07_move")
    _dispatch("right")
    _check(state["has_parcel"] and state["score"] == 1, "08_pick")
    _dispatch("left")
    _dispatch("right")
    _check(state["score"] == 1 and state["remaining"] == 2, "09_no_double_pick")
    _dispatch("right")
    _dispatch("right")
    _check(state["phase"] == "won" and state["remaining"] == 0, "10_last_turn_win")
    _check(hud.text.contains("THẮNG"), "11_winning_hud")
    before = state.duplicate(true)
    result = _dispatch("left")
    _check(not result["accepted"] and state == before, "12_after_win")

    _reset()
    _check(state["position"] == Vector2i(0, 1) and state["remaining"] == 6
        and not state["has_parcel"], "13_reset_state")
    _check(hud.text.contains("Điểm: 0") and hud.text.contains("ĐANG CHƠI"),
        "14_reset_hud")
    for command in ["up", "right", "left", "right", "left", "right"]:
        _dispatch(command)
    _check(state["phase"] == "lost" and state["score"] == 0, "15_loss")
    _check(hud.text.contains("HẾT LƯỢT"), "16_losing_hud")
    before = state.duplicate(true)
    result = _dispatch("down")
    _check(not result["accepted"] and state == before, "17_after_loss")

    var first: Dictionary = Rules.new_game()
    var second: Dictionary = Rules.new_game()
    second["score"] = 99
    _check(first["score"] == 0, "18_independent_new_games")
    result = Rules.apply(first, "right")
    _check(first["position"] == Vector2i(0, 1)
        and result["state"]["position"] == Vector2i(1, 1), "19_source_unchanged")
    _reset()
    for command in ["right", "right", "right", "right"]:
        _dispatch(command)
    _check(state["phase"] == "won" and state["remaining"] == 2, "20_short_route")

    var verdict := "PASS" if failures.is_empty() else "FAIL"
    print("TOOLCHAIN_SMOKE %s checks=%d id=%s" % [verdict, checks, SAMPLE_ID])
    get_tree().quit(0 if failures.is_empty() else 1)
```

**Vì sao bố trí như vậy?**

1. **Main scene chứa điểm vào thật.** Chạy một script test độc lập có thể bỏ qua lỗi `run/main_scene` hoặc script gắn sai node. Mẫu khởi tạo scene rồi mới test.
2. **Ảnh được preload từ nguồn.** Thiếu đường tài nguyên/import sẽ xuất hiện trên đường nạp, thay vì được che bởi một hình chỉ vẽ bằng mã.
3. **Luật có một nơi quyết định.** Phím, smoke và HUD không tự tăng điểm theo các đường riêng. Điều này làm phép thử có ý nghĩa hơn việc in một dấu PASS cố định trong `_ready`.
4. **Không phụ thuộc `assert` để chốt mã thoát.** Hàm `_check` tự thu lỗi và gọi `quit` với mã phù hợp; bài không dựa vào việc assertion có được bật trong từng bản dựng hay không.
5. **Hai đường thắng được thử.** Đường thẳng còn 2 lượt và đường vòng thắng ở lượt cuối giúp phát hiện đảo ưu tiên thắng/hết lượt, đồng thời thử nhặt lặp.

Cụ thể, smoke không chứng minh `_draw` đã lên màn hình đúng màu hoặc một phím thật đã đi qua `_unhandled_key_input`. Nó chứng minh texture có kích thước mong đợi và scene/luật/HUD đã qua các điều kiện trong mã. Cổng G4 vẫn cần chạy riêng.

## 4. Đi hết đường kiểm tra từ nguồn

### 4.1. Import và chạy smoke bằng PowerShell

Các lệnh dành cho người đọc thực hiện trong **thư mục mẫu riêng**. Chọn chính executable Godot dùng trong phiếu môi trường. Đổi giá trị `$Godot` cho máy thực tế; không coi đường dẫn minh họa là đường đã tồn tại.

```powershell
$Godot = "C:\Tools\Godot\Godot.console.exe"
$Project = (Resolve-Path ".").Path
$Parent = Split-Path -Parent $Project
$RunId = (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + `
    [Guid]::NewGuid().ToString("N").Substring(0, 8)
$Evidence = (New-Item -ItemType Directory -Force `
    -Path (Join-Path $Parent ("evidence-" + $RunId))).FullName

$version = & $Godot --version 2>&1
if ($LASTEXITCODE -ne 0) { throw "G0: executable không báo được phiên bản" }
$version | Set-Content -Encoding utf8 (Join-Path $Evidence "engine.txt")

$importOutput = & $Godot --headless --path $Project --import 2>&1
$importCode = $LASTEXITCODE
$importOutput | Set-Content -Encoding utf8 (Join-Path $Evidence "import.txt")
if ($importCode -ne 0) { throw "G1: import thất bại; đọc import.txt" }

$smokeOutput = & $Godot --headless --path $Project -- --toolchain-smoke 2>&1
$smokeCode = $LASTEXITCODE
$lines = @($smokeOutput | ForEach-Object { "$_" })
$lines | Set-Content -Encoding utf8 (Join-Path $Evidence "source-smoke.txt")
$hasPass = @($lines | Where-Object {
    $_ -eq "TOOLCHAIN_SMOKE PASS checks=20 id=tc-parcel-v1"
}).Count -eq 1
if ($smokeCode -ne 0 -or -not $hasPass) {
    throw "G3: smoke chưa đạt; không chuyển sang kết luận hoàn tất"
}
"G3 PASS: " + $Evidence
```

Dấu `--` phân tách tham số engine và tham số ứng dụng. Bỏ nó có thể khiến lựa chọn của ứng dụng không đến được `OS.get_cmdline_user_args()`. Nếu process tiếp tục chạy vì chế độ smoke không được bật, **không** lấy một log PASS cũ ở thư mục khác để chốt. Khi đưa vào tự động hóa, thêm timeout ở trình điều phối; hết timeout là FAIL/BLOCKED cần điều tra, không phải PASS ngầm.

`--import` là cổng import, không phải một cách chạy gameplay. Với CLI và bản engine khác nhau, xác nhận các tùy chọn bằng `--help` của đúng executable. Không dùng tên cờ gần giống rồi chỉ nhìn mã thoát, vì một đối số không được nhận diện có thể không tạo kết quả mong đợi.

Các lượt `--headless` không cần mở cửa sổ. Chúng phù hợp phát hiện lỗi nguồn/logic sớm, nhưng không tạo bằng chứng đồ họa, âm thanh hay phản hồi thiết bị thực.

### 4.2. Chạy cửa sổ và ghi dấu vết bằng tay

Mở project bằng chính engine đã ghi ở G0 và chạy main scene. Trên bản vẽ, hình xanh là nhân vật, phong bì vàng là vật phẩm, ô viền xanh lá là trạm giao. Thực hiện các ca sau, không chỉ xem cửa sổ có xuất hiện:

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| M1 | Bấm trái ở vị trí đầu | Không đi ra ngoài; vẫn 6 lượt và 0 điểm |
| M2 | Bấm phải hai lần | Ở ô thư; 1 điểm, còn 4 lượt; phong bì không còn vẽ |
| M3 | Bấm trái rồi phải | Vẫn 1 điểm; còn 2 lượt |
| M4 | Bấm phải hai lần | Đến trạm và thắng ở đúng lượt cuối |
| M5 | Sau thắng bấm trái | Không thay vị trí, điểm hoặc kết quả |
| M6 | Bấm R, sau đó đi `lên, phải, trái, phải, trái, phải` | Ván mới rồi thua khi hết lượt, chưa có thư |
| M7 | Bấm R rồi giữ phải | Chỉ lần nhấn đầu được nhận; key echo bị bỏ qua; nhả và nhấn lại mới đi tiếp |

M7 kiểm tra chính sách “mỗi lần nhấn một ô”, không khẳng định loại điều khiển này phù hợp mọi game. Nếu hệ điều hành, bố cục phím hay thiết bị khác cho hành vi khác, ghi đúng môi trường và xử lý ranh giới input trước khi sửa quy tắc điểm số.

Dừng ở breakpoint trong `_dispatch` để xác nhận đường vào nếu cổng input fail. Một breakpoint chỉ dừng trong editor không chứng minh debugger sẽ hoạt động trên artifact release; đây là hai cấu hình khác nhau.

### 4.3. Export một gói độc lập

Trong editor của đúng phiên bản, mở phần Export và tạo preset cho nền tảng đích. Ví dụ Windows x86_64 đặt tên **`Toolchain-Windows`**, cài export templates phù hợp bản engine và lưu preset. Kiểm tra chế độ đưa tài nguyên vào gói để main scene, script và phong bì đều có trong artifact. Mẫu này không cần SDK di động hoặc ký mã; đừng thêm các yêu cầu ấy chỉ để hoàn thành phòng thử desktop.

Sinh bản release vào một thư mục mới cho mỗi lượt chạy:

```powershell
$Build = (New-Item -ItemType Directory -Force `
    -Path (Join-Path $Parent ("build-" + $RunId))).FullName
$Artifact = Join-Path $Build "toolchain.exe"

$exportOutput = & $Godot --headless --path $Project `
    --export-release "Toolchain-Windows" $Artifact 2>&1
$exportCode = $LASTEXITCODE
$exportOutput | Set-Content -Encoding utf8 (Join-Path $Evidence "export.txt")
if ($exportCode -ne 0 -or -not (Test-Path -LiteralPath $Artifact)) {
    throw "G5: chưa có artifact mới hợp lệ"
}
Get-ChildItem -LiteralPath $Build -File |
    Get-FileHash -Algorithm SHA256 |
    Format-Table -AutoSize |
    Out-String |
    Set-Content -Encoding utf8 (Join-Path $Evidence "artifact-hashes.txt")
```

Tên preset phải khớp chính xác cấu hình được lưu. Tệp PCK/ZIP chỉ chứa dữ liệu không tự trở thành một executable có thể chơi. Nếu xuất theo kiểu executable cộng `.pck`, bàn giao **cả bộ**, không gửi riêng một tệp `.exe` rồi suy ra lỗi máy nhận. Nếu chọn nhúng PCK, ghi lựa chọn ấy trong phiếu để cách kiểm tra và bàn giao nhất quán.

Chạy artifact từ thư mục build, không chạy lại editor trỏ vào nguồn. Trong PowerShell, dùng process có chờ kết thúc để lấy đúng mã thoát của ứng dụng Windows; cửa sổ GUI thông thường có thể làm cách chờ/thu log khác với executable console.

```powershell
$BuildLog = Join-Path $Evidence "artifact-smoke.txt"
$proc = Start-Process -FilePath $Artifact -WorkingDirectory $Build `
    -ArgumentList @("--headless", "--log-file", ('"{0}"' -f $BuildLog), `
        "--", "--toolchain-smoke") `
    -Wait -PassThru -WindowStyle Hidden
$artifactLines = @(Get-Content -LiteralPath $BuildLog)
$artifactPass = @($artifactLines | Where-Object {
    $_ -eq "TOOLCHAIN_SMOKE PASS checks=20 id=tc-parcel-v1"
}).Count -eq 1
if ($proc.ExitCode -ne 0 -or -not $artifactPass) {
    throw "G5: artifact smoke chưa đạt"
}
```

Nếu log không được tạo, cổng chưa đạt; đọc lỗi khởi động và cách đóng gói thay vì tự điền PASS. Thêm timeout ở runner dùng lâu dài. Sau smoke, mở artifact bình thường và làm lại M1–M7 trên máy đích; đường headless không thay bước này.

**Thử tách khỏi nguồn:** sao chép toàn bộ bộ tệp xuất sang một thư mục nhận riêng hoặc máy thử được phép dùng và chạy tại đó. Không xóa dự án gốc để “chứng minh độc lập”. Nếu artifact chỉ hoạt động khi thư mục nguồn còn có mặt, tìm đường tuyệt đối, dữ liệu chưa đóng gói hoặc cấu hình môi trường chưa khai báo.

## 5. Đọc kết quả và xử lý thất bại theo lớp

### 5.1. Chặn kết luận tại cổng đầu tiên không có bằng chứng

Dùng bảng **Lỗi thường gặp và cách sửa** phía dưới để chọn phép đối chiếu. Mỗi cổng phải giữ bằng chứng riêng; sửa được một lỗi ở lớp sau không tự làm lớp trước đạt.

Bắt đầu bằng phép thử nhỏ nhất phân biệt được hai giả thuyết. Chẳng hạn, “không nhìn thấy phong bì” có thể là import fail hoặc ảnh bị nhân vật/viewport che; log texture có kích thước đúng chỉ giảm một số giả thuyết, không chứng minh đường vẽ đúng. Mở rộng phép thử từng lớp có bằng chứng.

### 5.2. Phép thử âm tính giúp đánh giá bộ kiểm tra

Một bộ test luôn PASS có thể chỉ đang in một dòng cố định. Trên **bản sao thực hành**, thay tạm ưu tiên kết thúc: nếu xét hết lượt trước thắng, ca `10_last_turn_win` phải thất bại. Sau đó khôi phục thay đổi và chạy lại từ đầu. Ghi cả lần fail lẫn lần pass với mã nguồn tương ứng.

Cách thử này kiểm tra bộ test có nhạy với một lỗi cụ thể hay không; không chứng minh test bắt được mọi lỗi. Đừng phá dữ liệu của dự án đang dùng và đừng sửa kỳ vọng thành sai chỉ để log xanh.

Một phép thử âm tính khác là tạo bản nguồn mới thiếu `assets/parcel.svg`; import/nạp phải không thể cho kết quả G1–G3 đầy đủ. Ghi cổng nào báo lỗi thật, không giả định mọi lỗi tài nguyên đều có cùng mã thoát. Các phép thử thiếu tệp chỉ làm trên bản sao được phép bỏ, giữ nguyên nguồn chuẩn để đối chiếu.

### 5.3. Gói bằng chứng mẫu không được tự nhận đã chạy

Mẫu phiếu sau dùng trạng thái ban đầu, không phải báo cáo thử nghiệm đã xảy ra trên máy người đọc:

```text
Run ID: <mới cho lượt chạy này>
Sample ID: tc-parcel-v1
Source hash: <thực tế>
G0 executable/version: NOT_RUN
G1 import: NOT_RUN
G2 main scene: NOT_RUN
G3 source smoke: NOT_RUN
G4 manual input/visual: NOT_RUN
G5 exported artifact smoke/manual: NOT_RUN

Evidence directory: <thực tế>
Artifact hashes: <thực tế, gồm bộ tệp đi cùng>
Limitations: <ví dụ chưa có thiết bị đích, chưa thử GPU/âm thanh>
Next blocked action: <nếu có>
```

Nếu chỉ chạy Node để đối chiếu thuật toán đã dịch từ GDScript, ghi đó là kiểm tra mô hình, không phải G1, G3 hoặc G5 của Godot. Nếu chỉ xem mã mà chưa mở engine, không ghi “Godot smoke PASS”. Sự trung thực này tiết kiệm thời gian hơn một dấu đạt không thể tái hiện.

## 6. Giữ mẫu nhỏ và hữu ích theo thời gian

Sau khi năm tệp hoạt động, không mặc định đưa mọi tính năng game vào mẫu. Chỉ thêm một phụ thuộc khi nó là rủi ro thật của chuỗi công cụ cần xác nhận:

- **C# bắt buộc:** thêm một class C# được gọi trong đường smoke; ghi bản .NET/SDK và phép build, không dùng GDScript mẫu để thay thế.
- **Plugin native bắt buộc:** một lời gọi an toàn của plugin xuất hiện trong đường chạy; lưu nền tảng/kiến trúc và cấu hình đã dùng.
- **Xuất Web:** kiểm tra artifact bằng máy chủ phù hợp và trình duyệt thật; bản desktop không chứng minh được Web.
- **Di động:** kiểm tra SDK, quyền và bản cài trên thiết bị; editor desktop không kiểm tra cảm ứng hoặc vòng đời ứng dụng di động.
- **Âm thanh/rung bắt buộc:** thêm phép thử thiết bị thực có thể quan sát; headless không được đại diện cho chúng.

Mỗi biến thể nên có định danh và tiêu chí riêng, không âm thầm biến `tc-parcel-v1` thành tập hợp đầu ra khác nhau trên từng máy. Khi nâng engine/plugin, giữ một baseline có thể phục hồi, chạy lại các cổng và đọc chênh lệch. Mục đích là phát hiện rủi ro sớm, không ép mọi người nâng cấp ngay lập tức.

Một thành viên mới nhận gói nguồn, phiếu môi trường và lệnh chạy phải biết: “Tôi đang kiểm tra điều gì? Tôi cần thấy gì? Nếu fail, đọc log nào?”. Đó là dấu hiệu mẫu đang phục vụ nhóm, thay vì là một project chỉ tác giả biết cách mở.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Lệnh CLI dùng một engine, editor đang mở dùng bản khác. | PATH hoặc shortcut trỏ khác executable; log của hai môi trường bị ghép thành một kết luận không tái lập được. | Gọi đường tuyệt đối, lưu toàn bộ `--version` cùng Run ID và xác nhận danh tính editor; không gom log hai bản engine. |
| Không thấy SVG rồi thay bằng hình vẽ mã để có màn hình. | Đường tài nguyên, chữ hoa/thường hoặc import có lỗi; thay ảnh đã bỏ chính ranh giới mà mẫu cần kiểm tra. | Giữ ảnh ngoài script, đối chiếu `res://assets/parcel.svg`, log import và kích thước texture; sau đó mới kiểm tra đường vẽ/viewport. |
| Chạy một scene thử khác rồi đánh dấu main scene đạt. | Bỏ qua `run/main_scene` hoặc script gắn sai root; bản phân phối có thể khởi động vào nơi chưa thử. | Chạy đúng project từ điểm vào mặc định, đối chiếu `TOOLCHAIN_READY`, node và HUD; không dùng scene test khác thay G2. |
| HUD đúng nhưng phím không chạy, nên sửa lõi tăng điểm. | Cửa sổ mất focus, handler hoặc adapter phím sai; sửa luật không giải quyết đường input và có thể tạo lỗi mới. | Kiểm tra focus, pressed/echo, đặt breakpoint trong `_dispatch`, rồi làm M1–M7 trên đúng cửa sổ trước khi thay luật. |
| Source smoke xanh nên bỏ qua hình bị cắt hoặc sai bố cục. | Kiểm tra headless không xác nhận renderer/GPU hay kết quả `_draw`; người chơi vẫn không nhận đủ thông tin. | Ghi G3 riêng, chạy G4 với viewport/renderer đã chốt và ghi quan sát; chỉ sửa đúng lớp hiển thị có bằng chứng sai. |
| Export báo lỗi nhưng vẫn lấy executable có sẵn để bàn giao. | Output cũ và mới bị trộn; file tồn tại không chứng minh là kết quả của lượt export hiện tại. | Tạo thư mục build mới theo Run ID, yêu cầu exit hợp lệ và artifact mới; lưu log rồi tính hash cả bộ tệp. |
| Gửi riêng executable trong chế độ PCK ngoài rồi quy lỗi cho máy nhận. | Gói thiếu dữ liệu, hoặc preset không phù hợp nền tảng/kiến trúc; source smoke không kiểm tra bộ tệp đã gửi. | Kiểm kê cả gói, xác nhận PCK nhúng hay ngoài, đối chiếu kiến trúc và log khởi động; thử artifact tại thư mục nhận độc lập. |
| Mẫu chỉ chạy sau khi tác giả mở editor một lần. | Quy trình bàn giao phụ thuộc cache/generated data hoặc bước import chưa khai báo; máy mới không tạo được cùng trạng thái. | Thử nguồn sạch trong thư mục thực hành mới, chạy import có log và giữ metadata cần thiết; không chữa bằng cách chia sẻ một cache bí mật. |

## Bài thực hành

### Bài 1. Phân loại bằng chứng của một lượt chạy

Nhóm dùng đúng `tc-parcel-v1`. Có bốn dữ kiện:

1. Executable báo phiên bản đúng với phiếu.
2. Lệnh import trả 0, nhưng chưa đọc log.
3. Chạy source smoke tạo đúng dòng PASS với 20 checks và trả 0; trace cho biết main scene đúng và texture có kích thước 16×16.
4. Chưa ai mở cửa sổ; export chưa được chạy.

Hãy lập bảng G0–G5 với PASS, NOT_RUN hoặc còn cần đối chiếu. Nêu ít nhất ba điều không được đưa vào kết luận “toolchain đã hoàn tất”, rồi chọn bước tiếp theo nhỏ nhất để kiểm tra đường input và hình ảnh.

### Bài 2. Dựng lại dấu vết luật để kiểm tra test

Trên một ván mới, gửi lần lượt:

```text
left, right, right, left, right, right, right, left
```

Lập bảng gồm lệnh, chấp nhận/từ chối, vị trí, lượt còn, điểm và phase sau từng dòng. Giải thích vì sao một bản sửa xét hết lượt trước thắng làm hỏng một ca cụ thể. Không thay luật bằng câu “đến đích thường là thắng”.

### Bài 3. Phát hiện artifact cũ và thiếu gói

Một lượt export vào thư mục có sẵn báo mã thoát 1. Trong thư mục còn `toolchain.exe` từ hôm qua và `toolchain.pck` mới vừa được sửa. Người A gửi riêng executable cho người B; B thấy ứng dụng không khởi động. Trước đó, source smoke trên máy A đã đạt.

Đầu ra cần nộp:

- Bốn kết luận được hoặc chưa được hỗ trợ bởi bằng chứng.
- Một quy trình xuất lại có Run ID, thư mục output mới, hash bộ tệp và log riêng.
- Hai phép thử để phân biệt thiếu dữ liệu đóng gói với lỗi kiến trúc/nền tảng.
- Trạng thái G5 đúng trước khi có kết quả mới.

### Bài 4. Nghiệm thu runner khi process bị treo hoặc trả bằng chứng sai lượt

Nhóm đưa **source smoke** vào một runner. Mỗi lượt dự kiến có `run_id=R21`, `source_id=S21`, timeout 10 giây và đúng **một dòng nguyên vẹn** `TOOLCHAIN_SMOKE PASS checks=20 id=tc-parcel-v1`. `S21` là nhãn minh họa cho hash nguồn đã chốt, không phải chuỗi SHA-256 để người học sao chép làm bằng chứng thật. Runner chỉ đọc log do chính process của lượt đó tạo, không quét toàn thư mục tìm chữ PASS.

Các hàng độc lập sau đều xuất phát từ nguồn dự kiến S21:

| Ca | Run ID / source ID được gắn với process và log | Trạng thái process khi đọc | Exit | Số dòng đúng hoàn toàn | Dữ kiện thêm |
| --- | --- | --- | --- | --- | --- |
| A | R21 / S21 | Đã kết thúc sau 2 s | 0 | 1 | Không lỗi được ghi nhận |
| B | R20 / S21 | Đã kết thúc sau 2 s | 0 | 1 | Đây là log được giữ từ lượt trước |
| C | R21 / S21 | Chưa kết thúc ở 10 s | Chưa có | 1 | Đã chạm timeout |
| D | R21 / S21 | Đã kết thúc sau 2 s | 1 | 1 | Process báo lỗi sau khi in dòng PASS |
| E | R21 / S21 | Đã kết thúc sau 2 s | 0 | 2 | Dòng PASS lặp hai lần |
| F | R21 / S21 | Đã kết thúc sau 2 s | 0 | 0 | Có dòng gần giống nhưng ghi `checks=19` |
| G | R21 / S20 | Đã kết thúc sau 2 s | 0 | 1 | Runner chạy nhầm bản nguồn |

Hãy nộp: (1) bảng chấp nhận/từ chối và lý do cho A–G; (2) giả mã điều kiện chốt G3 không mắc lỗi chỉ tìm substring PASS; (3) hành động khi timeout để không để process treo chạy ngầm hoặc xóa bằng chứng. Cuối cùng nêu những cổng vẫn chưa được A xác nhận nếu chưa chạy cửa sổ hoặc export.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1.** Một bảng kết luận đúng phạm vi:

| Cổng | Trạng thái theo dữ kiện đề | Lý do |
| --- | --- | --- |
| G0 | Cần đối chiếu phần nguồn | Executable/phiên bản đúng, nhưng chưa có revision/hash nguồn thực trong đề; hoàn thiện phiếu trước khi chốt cả G0. |
| G1 | Cần đối chiếu log | Exit 0 và texture nạp được là bằng chứng thuận lợi; vẫn phải giữ/đọc log import của đúng lượt để không bỏ lỗi nguồn ngoài kiểm tra mẫu. |
| G2 | Cần kiểm tra cửa sổ | Main scene đã có bằng chứng khởi tạo headless; tiêu chí G2 còn gồm cửa sổ và HUD quan sát được. |
| G3 | PASS trong cấu hình đó | Đúng dấu 20 checks và exit 0, với điều kiện log gắn đúng process/lượt nguồn vừa chạy. |
| G4 | NOT_RUN | Chưa có thao tác bàn phím thật và quan sát hình ảnh. |
| G5 | NOT_RUN | Chưa export hoặc kiểm tra artifact độc lập. |

Không kết luận về phím thật, renderer/GPU, debugger GUI hoặc bản xuất. Bước tiếp theo nhỏ nhất là mở đúng main scene bằng engine đã chốt, làm M1–M7 và ghi môi trường, không thêm multiplayer hay cài lại toàn bộ công cụ.

**Bài 2.** Bảng đúng:

| Lệnh | Nhận? | Vị trí | Còn lượt | Điểm | Phase |
| --- | --- | --- | --- | --- | --- |
| Bắt đầu | — | `(0,1)` | 6 | 0 | `playing` |
| left | Không, ngoài lưới | `(0,1)` | 6 | 0 | `playing` |
| right | Có | `(1,1)` | 5 | 0 | `playing` |
| right | Có | `(2,1)` | 4 | 1 | `playing` |
| left | Có | `(1,1)` | 3 | 1 | `playing` |
| right | Có | `(2,1)` | 2 | 1 | `playing` |
| right | Có | `(3,1)` | 1 | 1 | `playing` |
| right | Có | `(4,1)` | 0 | 1 | `won` |
| left | Không, ván kết thúc | `(4,1)` | 0 | 1 | `won` |

Lần tới kiện thứ hai không tăng điểm vì `has_parcel` đã đúng. Lệnh ngoài lưới bị chặn trước trừ lượt. Ở lần phải cuối cùng, cả điều kiện giao đủ thư và hết lượt cùng đúng; ưu tiên thắng làm kết quả là `won`. Đảo ưu tiên làm `10_last_turn_win` thất bại, nên không được thay kỳ vọng test sang `lost` để che lỗi.

**Bài 3.** Export hiện tại FAIL, chưa chứng minh executable trong thư mục thuộc lượt ấy. Nguồn đạt smoke chỉ hỗ trợ G3, không hỗ trợ G5. Hai file khác thời điểm có thể không cùng một bản dựng; riêng timestamp cũng chưa chứng minh tương thích hay không. Không có đủ bằng chứng để quy lỗi cho máy B. Tạo output mới có mã lượt, xuất bằng preset/engine đã ghi, yêu cầu mã thoát hợp lệ và artifact mới, tính hash toàn bộ bộ tệp rồi chạy artifact từ chính bộ đó ở thư mục nhận. Kiểm tra có đủ PCK nếu không nhúng; đối chiếu nền tảng/kiến trúc của preset với máy nhận và log khởi động. Trước kết quả mới, G5 là FAIL/BLOCKED cần điều tra, không phải PASS vì một `.exe` còn tồn tại.

**Bài 4.** Chỉ A được chấp nhận cho G3 của lượt R21/S21:

| Ca | Quyết định | Lý do |
| --- | --- | --- |
| A | Chấp nhận G3 | Process đúng lượt/nguồn đã kết thúc trước hạn, exit 0 và đúng một marker đầy đủ. |
| B | Từ chối | Run ID cũ; giá trị kiểm tra đẹp không biến nó thành bằng chứng R21. |
| C | TIMEOUT, không PASS | Chưa có exit và process vẫn đang chạy; dòng PASS không thay thế kết thúc hợp lệ. |
| D | FAIL | Exit 1 phủ nhận điều kiện hoàn tất sạch; lưu cả lỗi sau marker để điều tra. |
| E | FAIL theo hợp đồng runner | Hai marker không đúng điều kiện “duy nhất một”; kiểm tra gọi smoke/thu log lặp thay vì tự giảm thành một dòng. |
| F | FAIL | Bộ kiểm tra chưa đạt hợp đồng 20 checks; substring PASS không đủ. |
| G | Từ chối | Sai danh tính nguồn dù cùng Run ID và cùng sample ID; chạy lại từ S21. |

Giả mã bảo vệ điều kiện chốt:

```text
Nếu process/log không thuộc run_id và source_id dự kiến: REJECT
Nếu đã timeout hoặc process chưa kết thúc: TIMEOUT/BLOCKED, không PASS
Nếu exit_code khác 0: FAIL
Đếm các dòng bằng chính xác marker đầy đủ trong log của process đó
Nếu số dòng khác 1: FAIL
Nếu còn lỗi bắt buộc xử lý theo chính sách của lượt chạy: BLOCKED/FAIL
Ngược lại: G3 PASS trong cấu hình nguồn đang kiểm tra
```

Runner cần yêu cầu hủy process mình đã khởi chạy, chờ xác nhận thoát rồi thu/lưu stdout, stderr, mã thoát hoặc việc chưa lấy được mã, cùng lý do timeout. Nếu chưa xác nhận đã dừng, báo process còn sống và không khởi chạy thêm cùng lượt để tránh hai process bị trộn. Không quét và giết process khác, không xóa log để chạy lại rồi nhận dữ liệu mới như lượt cũ. A vẫn chưa xác nhận G4 hay G5 và chưa đủ phần cửa sổ của G2; cũng không tự bổ sung danh tính G0 hoặc kết luận sạch toàn bộ G1 ngoài bằng chứng thực sự đã có.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cả HUD và marker cùng ghi `tc-parcel-v1` vẫn chưa đủ xác nhận đúng nội dung nguồn của một bản chạy?
2. Source smoke gọi `_dispatch("right")` và HUD đổi đúng. Ranh giới nào của thao tác bàn phím vẫn chưa được thử?
3. Vì sao một ảnh SVG ngoài script được `preload` có giá trị trong mẫu này, thay vì chỉ vẽ hình phong bì hoàn toàn bằng mã?
4. Một bản export chỉ chạy khi thư mục nguồn còn ở vị trí cũ: nên đặt câu hỏi ở lớp nào trước khi sửa điều kiện thắng?
5. Vì sao mẫu dùng `_check` thu lỗi và `quit(exit_code)` thay vì dựa hoàn toàn vào `assert` khi nghiệm thu release?
6. Khi nâng engine hoặc thêm plugin bắt buộc, vì sao cần định danh biến thể và chạy lại cổng liên quan dù luật gameplay không đổi?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Sample ID chỉ là nhãn do nguồn in ra và có thể giữ nguyên sau nhiều thay đổi. Phải nối hash/revision nguồn, executable, Run ID và hash artifact nếu có; không dùng một chuỗi tên mẫu làm bằng chứng toàn bộ nội dung giống nhau.
2. Chưa thử thiết bị, focus cửa sổ, nhận `InputEventKey`, chính sách pressed/echo và việc handler thật gọi đúng adapter. G3 có bằng chứng đường ngữ nghĩa–HUD, còn M1–M7 trong G4 kiểm tra đường input thực và quan sát hiển thị.
3. Tệp ngoài script đi qua ranh giới nguồn–import–nạp tài nguyên–đóng gói. Hình chỉ vẽ bằng mã có thể vẫn xuất hiện khi đường import ảnh bị hỏng, nên bỏ mất phép thử mà mẫu chủ ý cần có; texture nạp được cũng chưa chứng minh nó được vẽ đúng.
4. Đối chiếu gói xuất, tài nguyên đã đưa vào, đường tuyệt đối và môi trường runtime. Chạy nguyên bộ artifact tại thư mục nhận với log khởi động; luật thắng không phải giả thuyết đầu tiên khi vấn đề là phụ thuộc nguồn còn sót.
5. `_check` tích lũy các điều kiện đã kiểm tra, marker cho biết số lượng và `quit` trả kết quả process rõ ràng. Không dựa vào việc assertion có được bật trong cấu hình cụ thể; marker vẫn phải được đối chiếu với exit và danh tính lượt, không tự nó là chứng nhận.
6. Import, ABI, SDK, templates, API hoặc đường export có thể đổi độc lập với luật. Giữ baseline có thể phục hồi, ghi phiên bản biến thể mới và thử lại ranh giới bị tác động; không ghép PASS từ cấu hình cũ để che phần mới chưa chạy.

</details>

## Checklist nghiệm thu dự án mẫu

- [ ] Chốt Sample ID, revision/hash nguồn, executable và toàn bộ chuỗi phiên bản trong cùng phiếu môi trường.
- [ ] Bàn giao đủ năm tệp nguồn mẫu, cấu hình chia sẻ và metadata cần thiết; không phụ thuộc đường tuyệt đối máy tác giả.
- [ ] Giữ log import mới và xác nhận SVG/script/scene cần thiết được xử lý, không sửa mẫu để lách ranh giới import ảnh.
- [ ] Khởi động qua main scene đã cấu hình và quan sát đúng HUD ban đầu 0 điểm, 6 lượt.
- [ ] Source smoke của đúng process/lượt kết thúc trước timeout, exit 0 và có đúng một marker đầy đủ 20 checks.
- [ ] Kiểm tra thắng đúng lượt cuối, không nhận kiện hai lần và không cập nhật sau thắng/thua; reset xóa trạng thái ván cũ.
- [ ] Thực hiện M1–M7 bằng thiết bị thật trên cấu hình cửa sổ/renderer đã ghi, không lấy headless thay quan sát input/hình ảnh.
- [ ] Xuất vào thư mục build mới bằng preset và templates đã chốt, giữ exit/log export rồi tính hash toàn bộ bộ tệp đi cùng.
- [ ] Chạy nguyên bộ artifact ở thư mục nhận tách khỏi nguồn và làm lại smoke cùng các ca kiểm tra thủ công cần thiết.
- [ ] Thử ít nhất một lỗi có chủ đích trên bản sao để xác nhận bộ kiểm tra phát hiện lỗi, rồi khôi phục và chạy lại.
- [ ] Ghi riêng PASS, FAIL, NOT_RUN và BLOCKED cho từng cổng, cùng giới hạn như chưa thử GPU, thiết bị đích hoặc plugin bắt buộc.

## Ghi nhớ khi bàn giao mẫu

Một mẫu tốt không đo bằng số file hay số hiệu ứng. Nó tạo ra chuỗi bằng chứng nhỏ nhưng nối được nguồn, import, main scene, luật, phản hồi và artifact. Giữ nguyên cùng một hợp đồng gameplay khi thay môi trường để chênh lệch có thể được giải thích.

Ghi đúng ba mức khi báo cáo: **đã kiểm tra**, **chưa kiểm tra**, **đang bị chặn bởi điều gì**. Đặc biệt, đừng cộng một source smoke của hôm nay với một executable của hôm qua để thành “chuỗi công cụ hôm nay đã đạt”.

## Tài liệu tham khảo

- [Godot Engine — Command line tutorial](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html): tra `--path`, `--headless`, `--import`, tham số người dùng sau `--`, lệnh export và cách chạy main scene bằng CLI; đối chiếu với `--help` của bản engine đã chốt.
- [Godot Engine — Import process](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/import_process.html): tra nguồn tài nguyên, đầu ra import và cách nạp tài nguyên đã import trong editor/bản xuất.
- [Godot Engine — Exporting projects](https://docs.godotengine.org/en/stable/tutorials/export/exporting_projects.html): tra preset, export templates, lựa chọn tài nguyên và phân biệt gói dữ liệu với bản chạy.
- [Godot Engine — Exporting for Windows](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_windows.html): tra kiến trúc đích và bộ tệp xuất cho phòng thử Windows; các bước mẫu không thay yêu cầu ký mã hoặc nền tảng riêng của một sản phẩm thật.
- [Godot Engine — InputEventKey](https://docs.godotengine.org/en/stable/classes/class_inputeventkey.html): tra sự kiện nhấn/thả và `echo` khi kiểm tra chính sách mỗi lần nhấn đi một ô.
- [Godot Engine — SceneTree](https://docs.godotengine.org/en/stable/classes/class_scenetree.html): tra vòng đời scene và `quit(exit_code)` dùng để làm kết quả smoke đọc được từ process.

Các nguồn trên là tài liệu chính thức được đối chiếu cho bài; nhánh `stable` có thể thay đổi. Luật, 20 kiểm tra, mã mẫu và biểu mẫu bằng chứng là thiết kế riêng của bài, không phải kết quả chứng nhận toolchain trên máy người đọc.
