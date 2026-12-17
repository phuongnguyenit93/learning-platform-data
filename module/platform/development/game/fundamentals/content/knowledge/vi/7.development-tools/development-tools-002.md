# Thiết lập trình soạn thảo, SDK và công cụ gỡ lỗi

> Thiết lập môi trường phát triển chỉ hoàn tất khi ta sửa được đúng mã nguồn, chạy được đúng dự án và dừng được đúng tiến trình tại một dòng có ý nghĩa. Nguyên tắc cốt lõi là kiểm tra từng liên kết bằng một nguyên mẫu nhỏ, thay vì coi việc cài đủ ứng dụng hoặc thấy gợi ý mã là bằng chứng cả chuỗi đã hoạt động.

## Mục tiêu học tập

- Phân biệt trình soạn thảo, dịch vụ ngôn ngữ, runtime, SDK, engine và bộ gỡ lỗi.
- Chọn bộ công cụ tối thiểu theo ngôn ngữ và nền tảng đích của nguyên mẫu game.
- Xác nhận executable, phiên bản, thư mục dự án và cấu hình chạy bằng bằng chứng cụ thể.
- Dùng breakpoint, biến trong phạm vi và call stack để tìm một lỗi điều kiện biên.
- Phân loại lỗi môi trường và lỗi gameplay trước khi sửa hoặc cài lại công cụ.

## 1. Môi trường phát triển là một chuỗi hợp đồng

Một dự án game thường đi qua nhiều chương trình. Trình soạn thảo lưu văn bản; công cụ ngôn ngữ phân tích văn bản ấy; engine hoặc bộ build nạp các tài nguyên và mã; bộ chạy thực thi một bản cụ thể; debugger trao đổi với chính bộ chạy đó.

Vì vậy, ba hiện tượng sau không tương đương:

1. Mã được tô màu và hoàn thành tên hàm.
2. Dự án được phân tích hoặc biên dịch thành công.
3. Một breakpoint được chạm trong đúng lượt chơi đang quan sát.

Một editor có thể dùng dịch vụ ngôn ngữ đúng nhưng khởi chạy nhầm bản engine. Một terminal có thể tìm thấy SDK mà editor mở từ trước chưa nhìn thấy. Một game có thể chạy tốt, nhưng debugger đang chờ một tiến trình khác.

| Thành phần | Trách nhiệm | Bằng chứng tối thiểu | Không tự chứng minh |
| --- | --- | --- | --- |
| Trình soạn thảo / IDE | Mở, lưu, điều hướng và sửa mã | Sửa một chuỗi trong tệp đúng, lưu, lần chạy sau hiện chuỗi mới | SDK hoặc engine đã đúng |
| Dịch vụ ngôn ngữ | Hiểu ký hiệu, kiểu, chẩn đoán, chuyển tới định nghĩa | Nhận ra một lỗi tên biến và điều hướng tới hàm đúng | Debugger đã kết nối |
| Runtime | Thực thi chương trình đã chuẩn bị | Chạy mẫu bằng runtime được xác định | Có công cụ build đầy đủ |
| SDK / toolchain | Công cụ phát triển cho ngôn ngữ hoặc nền tảng | Lệnh kiểm tra và một build của dự án mục tiêu thành công | Game chạy được trên mọi thiết bị |
| Engine editor | Quản lý scene, tài nguyên và chạy thử | Mở đúng project, nhập tài nguyên và chạy scene chính | Bản xuất có đủ phụ thuộc |
| Debug adapter / debugger | Điều khiển, quan sát tiến trình đang chạy | Dừng tại breakpoint, đọc biến, tiếp tục | Số đo hiệu năng đại diện bản phát hành |
| Export templates / công cụ nền tảng | Chuẩn bị gói cho một đích cụ thể | Tạo và thử bản xuất trên đích đã chọn | Chỉ cần để chạy trong editor |

**SDK không phải một hộp duy nhất áp dụng cho mọi game.** Với GDScript trong Godot, đường chạy nhập môn không đòi hỏi cài Python chỉ vì cú pháp có thụt dòng. Với Godot C#, phải chọn bản engine hỗ trợ .NET và SDK .NET phù hợp. Với một bản xuất cho thiết bị khác, còn có thể cần các công cụ của nền tảng đó. Việc thêm SDK nên xuất phát từ nhu cầu build hoặc export đã xác định, không từ danh sách cài đặt của một video khác dự án.

## 2. Chốt cấu hình tối thiểu trước khi thêm tích hợp

### 2.1. Ghi một hồ sơ môi trường có thể kiểm tra lại

Trước khi cài hoặc thay phiên bản, ghi những dữ kiện sau cho **một dự án cụ thể**:

| Trường | Ví dụ cần ghi | Vì sao cần |
| --- | --- | --- |
| Mục tiêu hiện tại | Nguyên mẫu desktop, điều khiển bằng chuột | Không đưa SDK mobile vào đường chẩn đoán chưa cần thiết |
| Hệ điều hành, kiến trúc | Tên/bản hệ điều hành, x64 hoặc ARM64 | Tránh trộn executable và SDK khác kiến trúc |
| Ngôn ngữ | GDScript hoặc C#, không chỉ “Godot” | Hai nhánh có yêu cầu công cụ khác nhau |
| Engine | Toàn bộ chuỗi phiên bản và đường dẫn executable | Phân biệt hai bản cài tồn tại cùng lúc |
| Project root | Thư mục chứa `project.godot` | Xác định ngữ cảnh của `res://` và lệnh chạy |
| Scene vào game | `res://Main.tscn` trong phòng thử của bài | Không chạy nhầm một scene đang mở |
| Editor ngoài | Tên, phiên bản, extension đang dùng nếu có | Tái lập tích hợp và tách lỗi extension |
| Lệnh / hồ sơ chạy | Executable, args, working directory | Không phụ thuộc vào trí nhớ về một nút Play |
| Kết quả kiểm tra | Run, breakpoint, smoke test, giới hạn chưa thử | Phân biệt thiết lập đã xác nhận với thiết lập dự kiến |

Không cần ghi đường dẫn cá nhân của một người khác vào cấu hình dùng chung. Dùng biến môi trường hoặc cấu hình riêng của máy khi công cụ hỗ trợ. Không đưa token, chứng chỉ ký ứng dụng hay mật khẩu thiết bị vào hồ sơ công cụ hoặc log chia sẻ.

### 2.2. Kiểm tra executable từ terminal

Các lệnh dưới đây là ví dụ cho người học thực hiện trên máy của mình, không phải bằng chứng máy nào đó đã được cấu hình. Thay đường dẫn minh họa bằng đường dẫn đã xác nhận.

Trong PowerShell:

```powershell
$Godot = 'C:\Tools\Godot\Godot.exe'
& $Godot --version
& $Godot --help
```

Dấu `&` gọi executable được giữ trong biến hoặc đường dẫn có khoảng trắng. `C:\Tools\Godot\Godot.exe` là vị trí minh họa, không phải tên tệp tải xuống bắt buộc.

Trong shell trên Linux, khi đã biết đường dẫn thật:

```bash
GODOT='/opt/godot/Godot'
"$GODOT" --version
"$GODOT" --help
```

Nếu dự định dùng tên ngắn như `godot`, trước hết xác nhận tên đó giải ra executable nào. Không suy từ biểu tượng trên desktop rằng terminal và IDE dùng cùng bản. Sau khi thay `PATH`, thử lại trong terminal mới; nếu IDE kế thừa môi trường cũ, đóng và mở lại IDE rồi kiểm tra terminal tích hợp.

Một lần chạy `--version` thành công chỉ xác nhận executable khởi động và báo danh tính. Bước tiếp theo vẫn phải mở đúng project và chạy một scene có mã của ta.

### 2.3. Chọn nhánh SDK theo dự án

| Nhánh | Cần xác nhận | Sai lầm cần tránh |
| --- | --- | --- |
| Godot + GDScript | Engine phù hợp với project, editor tích hợp, thư mục project | Cài Python như một phụ thuộc chạy GDScript |
| Godot + C# | Bản Godot hỗ trợ .NET; SDK .NET tương thích với bản engine; C# editor/debugger | Có runtime .NET thì kết luận đã có compiler và công cụ build |
| Mã native / extension | Compiler, linker, build tools và ABI theo đúng tài liệu engine | Trộn header hoặc thư viện của bản engine khác |
| Xuất sang mobile | Công cụ nền tảng, template/preset, thiết bị và quyền cần thiết | Cài mọi SDK nhưng chưa có một bản build đích cụ thể |

Với .NET, có thể bắt đầu điều tra bằng:

```text
dotnet --info
dotnet --list-sdks
dotnet --list-runtimes
```

Danh sách runtime và SDK trả lời hai câu hỏi khác nhau. Chạy các lệnh trong ngữ cảnh thực hiện build, vì dự án có thể ghim SDK riêng. Không lấy “mới nhất trên máy” thay cho “phù hợp với project”. Các yêu cầu phiên bản của Godot C# thay đổi theo bản engine; dùng [hướng dẫn C# của Godot](https://docs.godotengine.org/en/stable/tutorials/scripting/c_sharp/c_sharp_basics.html) cho bản đã chọn thay vì chép một số phiên bản cố định từ bài này. Cách đọc các lệnh trên có trong [tài liệu CLI .NET](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet).

## 3. Thiết lập editor theo hai đường riêng

### 3.1. Đường chuẩn nhập môn: editor tích hợp của Godot

Với phòng thử ở phần sau, dùng Godot 4 và GDScript. Đây là lựa chọn để giảm số điểm có thể sai khi học công cụ, không phải kết luận rằng mọi dự án nên dùng cùng bộ công cụ.

Trình tự đề xuất:

1. Chuẩn bị một thư mục bài tập riêng, không đặt bên trong dữ liệu nguồn của dự án đang làm.
2. Đặt các tệp mẫu đúng tên và giữ cùng cấu trúc.
3. Import `project.godot` bằng đúng executable đã ghi trong hồ sơ.
4. Mở `Main.gd`, xác nhận editor nhận ra script và không báo lỗi phân tích.
5. Chạy **project**, không chỉ một scene bất kỳ đang mở.
6. Xác nhận giao diện và chuỗi log có tiền tố `[tool-lab]`.
7. Dừng game, đặt breakpoint, chạy lại và kiểm tra biến.

Đừng thay renderer, extension và đường dẫn SDK cùng lúc để chữa một lỗi. Giữ đường chuẩn nhỏ để mỗi thay đổi có một kết quả đối chiếu.

### 3.2. Đường tùy chọn: VS Code làm editor ngoài

Chỉ thêm editor ngoài sau khi mẫu đã chạy và dừng được bằng debugger tích hợp. Khi đó, nếu tích hợp mới hỏng, ta vẫn có một đường chuẩn để tách lỗi.

Có ba liên kết cần kiểm tra độc lập:

| Liên kết | Phép thử | Khi thất bại, xem trước |
| --- | --- | --- |
| Godot mở editor ngoài | Mở một script từ engine và tới đúng tệp | Đường dẫn chương trình và đối số mở tệp |
| Editor có hiểu GDScript | Đi tới định nghĩa và nhận chẩn đoán | Extension, project đang mở, kết nối dịch vụ ngôn ngữ |
| Editor điều khiển debug | Dừng trong `request_step()` của đúng lượt chạy | Hồ sơ debug, adapter, executable, cổng và project |

Theo hướng dẫn Godot, chọn editor ngoài trong phần `Text Editor > External`. Tài liệu hiện hành lưu ý VS Code trên Windows dùng `code.cmd` cho đường mở editor; không giả định rằng trỏ đến một executable khác luôn tương đương. Nếu có tùy chọn tự nhận đối số, kiểm tra kết quả thực tế trước khi ghi đè bằng một chuỗi cũ.

LSP phục vụ tính năng ngôn ngữ; DAP phục vụ trao đổi gỡ lỗi. Có gợi ý mã không chứng minh DAP hoạt động. Với GDScript, giữ một Godot editor đang mở đúng project và đối chiếu cấu hình kết nối ở cả hai phía. Không đổi tất cả số cổng thành cùng một giá trị: dịch vụ ngôn ngữ, adapter và kết nối game là các vai trò khác nhau. Dùng tài liệu/extension tương ứng với bản cài để tạo hồ sơ, rồi nghiệm thu bằng breakpoint thay vì chỉ nhìn cấu hình JSON. Xem [hướng dẫn editor ngoài của Godot](https://docs.godotengine.org/en/stable/tutorials/editor/external_editor.html).

Các kết nối gỡ lỗi chỉ nên nằm trên máy hoặc môi trường phát triển được kiểm soát. Không mở cổng ra Internet để sửa một lỗi kết nối cục bộ. Nếu dùng máy từ xa, áp dụng cơ chế truy cập đã được nhóm cho phép; không phát tán khóa hoặc địa chỉ riêng trong tài liệu công khai.

```mermaid
flowchart TD
    A["Chọn mục tiêu và ngôn ngữ"] --> B["Xác nhận executable và phiên bản"]
    B --> C["Mở đúng project root"]
    C --> D["Phân tích hoặc build mẫu nhỏ"]
    D --> E["Chạy đúng scene chính"]
    E --> F["Chạm breakpoint và đọc trạng thái"]
    F --> G["Chạy kiểm tra không cần giao diện"]
    G --> H["Ghi kết quả và giới hạn xác minh"]
    F --> I["Tùy chọn thêm editor ngoài"]
    I --> J["Kiểm tra mở tệp, ngôn ngữ và debug riêng"]
    J --> H
```

## 4. Ví dụ hoàn chỉnh: phòng thử giao thư trong ba bước

### 4.1. Hợp đồng và phạm vi

Phòng thử có một nhân vật biểu diễn bằng chỉ số ô, chưa có ảnh, vật lý hay âm thanh. Mỗi lần nhấn nút đi tiếp, nhân vật tiến một ô và mất một pin. Đi từ ô 0 tới ô 3 với đúng 3 pin phải thắng; đến đích ở pin 0 vẫn là thắng. Nếu bắt đầu với 2 pin trong một fixture kiểm tra, nhân vật dừng ở ô 2 và thua. Sau khi ván kết thúc, lệnh đi tiếp bị từ chối và không đổi trạng thái gameplay.

Mẫu cố ý dùng luật nhỏ để đo được chuỗi **editor → mã nguồn → bộ chạy → debugger**, không dùng đồ họa đẹp làm bằng chứng công cụ đã đúng.

Cấu trúc người học tạo:

```text
tool-lab/
  project.godot
  Main.tscn
  Main.gd
  smoke.gd
```

Ba tệp đầu tạo ứng dụng có cửa sổ. Tệp cuối là kiểm tra tự động dùng chính scene và mã ấy. Không cần asset tải thêm, gói bên thứ ba, tài khoản hay SDK nền tảng khác. Giữ `Main` đúng chữ hoa vì hệ thống tệp của máy khác có thể phân biệt hoa/thường.

### 4.2. `project.godot`

```ini
config_version=5

[application]
config/name="Phong thu cong cu - Giao thu"
run/main_scene="res://Main.tscn"

[display]
window/size/viewport_width=720
window/size/viewport_height=360

[rendering]
renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"
```

Renderer trong mẫu là một lựa chọn cho phòng thử desktop nhỏ. Nó không thay yêu cầu phần cứng hoặc chính sách của dự án thật. Nếu máy không tạo được cửa sổ, ghi lỗi đồ họa riêng và dùng kiểm tra headless để tách phần luật; headless PASS không có nghĩa renderer đã hoạt động.

### 4.3. `Main.tscn`

```ini
[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://Main.gd" id="1_main"]

[node name="Main" type="Control"]
layout_mode = 3
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2
script = ExtResource("1_main")

[node name="Panel" type="VBoxContainer" parent="."]
layout_mode = 0
offset_left = 24.0
offset_top = 24.0
offset_right = 696.0
offset_bottom = 336.0
theme_override_constants/separation = 12

[node name="Title" type="Label" parent="Panel"]
layout_mode = 2
text = "Giao thư trong ba bước"

[node name="Status" type="Label" parent="Panel"]
layout_mode = 2
text = "Đang chuẩn bị"

[node name="Step" type="Button" parent="Panel"]
layout_mode = 2
text = "Đi tiếp một ô"

[node name="Restart" type="Button" parent="Panel"]
layout_mode = 2
text = "Chơi lại"

[node name="Result" type="Label" parent="Panel"]
layout_mode = 2
text = ""

[node name="Help" type="Label" parent="Panel"]
layout_mode = 2
text = "Ba lần đi hợp lệ phải tới ô 3 với pin 0 và thắng.\nLog [tool-lab] giúp phân biệt phiên và lần nhận lệnh."
```

### 4.4. `Main.gd`

```gdscript
extends Control

const GOAL: int = 3

var cell: int = 0
var energy: int = 3
var phase: String = "playing"
var run_id: int = 0
var sequence: int = 0

@onready var status_label: Label = $Panel/Status
@onready var result_label: Label = $Panel/Result
@onready var step_button: Button = $Panel/Step
@onready var restart_button: Button = $Panel/Restart

func _ready() -> void:
    step_button.pressed.connect(_on_step_pressed)
    restart_button.pressed.connect(reset_run)
    reset_run()

func _on_step_pressed() -> void:
    request_step()

func reset_run() -> void:
    run_id += 1
    sequence = 0
    cell = 0
    energy = 3
    phase = "playing"
    _present({"accepted": true, "reason": "restart"})

func request_step() -> Dictionary:
    sequence += 1
    if phase != "playing":
        return _finish_request(false, "finished")
    if energy <= 0:
        return _finish_request(false, "no_energy")

    cell += 1
    energy -= 1
    if cell >= GOAL:
        phase = "won"
    elif energy <= 0:
        phase = "lost"

    var reason: String = "moved"
    if phase == "won":
        reason = "arrived"
    elif phase == "lost":
        reason = "exhausted"
    return _finish_request(true, reason)

func _finish_request(accepted: bool, reason: String) -> Dictionary:
    var result: Dictionary = {
        "accepted": accepted,
        "reason": reason,
        "run_id": run_id,
        "sequence": sequence
    }
    _present(result)
    return result

func _present(result: Dictionary) -> void:
    status_label.text = "Ô %d/%d | Pin %d | %s | Phiên %d" % [
        cell, GOAL, energy, phase, run_id
    ]
    result_label.text = "Kết quả: %s" % result["reason"]
    step_button.disabled = phase != "playing"
    print("[tool-lab] run=%d seq=%d accepted=%s reason=%s cell=%d energy=%d phase=%s" % [
        run_id, sequence, str(result["accepted"]),
        result["reason"], cell, energy, phase
    ])
```

`sequence` là số lần nhận yêu cầu trong một phiên, kể cả yêu cầu bị từ chối. Nó phục vụ dấu vết, không phải pin hoặc điểm thưởng. Khi nói “từ chối không đổi trạng thái gameplay”, ta đang nói đến `cell`, `energy` và `phase`; bộ đếm chẩn đoán vẫn được phép tăng theo hợp đồng này.

Kết nối tín hiệu chỉ thực hiện một lần trong `_ready()`. Chơi lại đặt lại dữ kiện ván, không đăng ký thêm callback. Bởi vậy một lần bấm sau nhiều lần reset không được biến thành hai hoặc ba bước.

### 4.5. Kiểm tra tự động bằng `smoke.gd`

```gdscript
extends SceneTree

var failures: int = 0
var checks: int = 0

func _initialize() -> void:
    call_deferred("_run")

func check(condition: bool, label_text: String) -> void:
    checks += 1
    if not condition:
        failures += 1
        push_error("SMOKE FAIL: " + label_text)

func _run() -> void:
    var packed: PackedScene = load("res://Main.tscn") as PackedScene
    if packed == null:
        push_error("SMOKE FAIL: khong nap duoc Main.tscn")
        quit(1)
        return

    var game = packed.instantiate()
    root.add_child(game)
    var step_button: Button = game.get_node("Panel/Step") as Button
    check(game.cell == 0 and game.energy == 3, "initial data")
    check(game.phase == "playing", "initial phase")

    var first: Dictionary = game.request_step()
    check(first["accepted"], "first accepted")
    check(game.cell == 1 and game.energy == 2, "first state")
    game.request_step()
    var third: Dictionary = game.request_step()
    check(third["reason"] == "arrived", "third arrives")
    check(game.cell == 3 and game.energy == 0, "last energy spent")
    check(game.phase == "won", "win has priority at goal")

    var rejected: Dictionary = game.request_step()
    check(not rejected["accepted"], "reject after finish")
    check(game.cell == 3 and game.energy == 0, "rejection preserves data")
    check(game.phase == "won", "rejection preserves outcome")

    var old_run: int = game.run_id
    game.reset_run()
    check(game.run_id == old_run + 1, "new run identity")
    check(game.cell == 0 and game.energy == 3, "reset data")
    check(not step_button.disabled, "button enabled again")

    # Fixture: thay nang luong chi trong phep thu co kiem soat.
    game.energy = 2
    game.request_step()
    game.request_step()
    check(game.cell == 2 and game.energy == 0, "two-energy path")
    check(game.phase == "lost", "loss before goal")
    check(step_button.disabled, "button disabled on loss")
    check(not game.request_step()["accepted"], "reject after loss")
    check(game.cell == 2 and game.energy == 0, "no extra step after loss")

    game.reset_run()
    game.reset_run()
    step_button.pressed.emit()
    check(game.cell == 1 and game.energy == 2, "one callback after resets")
    check(game.sequence == 1, "one request after resets")

    print("SMOKE checks=%d failures=%d" % [checks, failures])
    game.free()
    quit(0 if failures == 0 else 1)
```

Phép thử dùng kiểm tra tường minh và exit code, không chỉ `assert`. Đây là cách tránh kết luận thành công vì một cấu hình build đã loại bỏ assertion. Mã fixture được tách khỏi luồng chơi thật: sửa trực tiếp `energy` trong smoke test để dựng dữ kiện không có nghĩa UI được phép bỏ qua luật trong sản phẩm.

### 4.6. Cách chạy và đầu ra cần quan sát

Trên PowerShell, sau khi chọn đúng executable:

```powershell
$Project = 'C:\Practice\tool-lab'
& $Godot --path $Project --editor
```

Trong editor, chạy project. Dấu vết kỳ vọng của dữ kiện gameplay:

| Thời điểm | Ô | Pin | Phase | Reason |
| --- | ---: | ---: | --- | --- |
| Bắt đầu | 0 | 3 | `playing` | `restart` |
| Đi lần 1 | 1 | 2 | `playing` | `moved` |
| Đi lần 2 | 2 | 1 | `playing` | `moved` |
| Đi lần 3 | 3 | 0 | `won` | `arrived` |
| Chơi lại | 0 | 3 | `playing` | `restart` |

Dừng lượt chạy trước khi thực hiện smoke test độc lập:

```powershell
& $Godot --headless --path $Project --script res://smoke.gd
if ($LASTEXITCODE -ne 0) {
    throw 'Smoke test that bai: doc log truoc khi tiep tuc.'
}
```

Trên shell Linux, cùng hợp đồng lệnh có dạng:

```bash
"$GODOT" --headless --path '/home/me/practice/tool-lab' --script res://smoke.gd
```

Đường dẫn cũng chỉ là ví dụ. Khi mẫu hoạt động như đặc tả, dòng kết quả cuối là `SMOKE checks=20 failures=0` và tiến trình trả mã 0. Nếu parse hoặc load lỗi, đừng chỉ tìm chữ PASS trong log cũ: xác nhận exit code của lần chạy vừa thực hiện.

Các cờ lệnh được mô tả trong [Command line tutorial của Godot](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html). Headless kiểm tra nạp scene và đường luật mà không hiển thị cửa sổ. Nó **không** xác nhận việc bố trí chữ, thao tác chuột trên màn hình, màu sắc hoặc phần cứng đồ họa. Ngược lại, bấm được ba lần trong cửa sổ không tự chứng minh smoke test có thể chạy bằng terminal của một máy khác.

## 5. Dùng phòng thử để nghiệm thu debugger

### 5.1. Kiểm tra đúng bản đang chạy

Trước khi đặt breakpoint, đổi tiêu đề hiển thị của bài tập thành một chuỗi dễ nhận, chẳng hạn thêm `LAB-A`, rồi lưu. Chạy lại từ hồ sơ dự định dùng. Nếu không thấy dấu mới, chưa nên chẩn đoán debugger: có thể mã chưa lưu, scene khác đang chạy, project clone khác được mở hoặc bạn đang nhìn một cửa sổ cũ.

Ghi bốn thứ cùng một lần:

- Đường dẫn project.
- Chuỗi phiên bản của executable khởi chạy.
- Dấu nhận diện bản bài tập vừa sửa.
- Dòng log có `run` và `seq` của hành động đang quan sát.

Giữ chúng cùng nhau giúp tránh tình huống sửa tệp A, chạy bản B rồi đọc log của lượt C.

### 5.2. Một phiên dừng và bước qua có mục tiêu

Đặt breakpoint tại dòng `cell += 1` trong `request_step()`, sau các kiểm tra từ chối. Chạy bằng editor, bấm đi tiếp. Khi dừng, quan sát:

| Dữ kiện | Kỳ vọng ở lần đầu | Ý nghĩa |
| --- | --- | --- |
| Hàm / frame trên stack | `request_step()` | Đang ở đường xử lý luật, không chỉ callback UI |
| `cell` | 0 | Dòng tăng vị trí chưa thực hiện |
| `energy` | 3 | Chi phí chưa bị trừ |
| `phase` | `playing` | Yêu cầu còn hợp lệ |
| `sequence` | 1 | Đây là yêu cầu thứ nhất của phiên |

Bước qua dòng tăng vị trí rồi dòng trừ pin, đọc lại giá trị. Tiếp tục để `_present()` cập nhật UI. Khi dừng ở lượt thứ ba, dữ kiện trước cập nhật phải là ô 2, pin 1; sau hai phép cập nhật là ô 3, pin 0. Theo dõi nhánh thắng chạy trước nhánh hết pin.

Dùng call stack để biết callback nào dẫn tới luật. Dùng step into khi cần đi vào một hàm; dùng step over khi chỉ muốn xem kết quả sau lời gọi. Không liên tục đi sâu vào nội bộ UI khi câu hỏi là “vì sao pin 1 không cho đi?”. Các nút và phím tắt có thể khác theo bố cục hoặc keymap, nên đọc tên thao tác và trạng thái dừng thay vì học thuộc một phím duy nhất. Đối chiếu [Debugger panel của Godot](https://docs.godotengine.org/en/stable/tutorials/scripting/debug/debugger_panel.html) khi thao tác trên bản cài của bạn.

Nếu dùng evaluator/watch, ưu tiên biểu thức chỉ đọc như `cell`, `energy`, `phase` hoặc `cell == GOAL`. Gọi `request_step()` ngay trong cửa sổ đánh giá sẽ làm thay đổi ván và dấu vết; từ đó phép tái hiện không còn giống ba lần bấm ban đầu. Thay đổi biến trực tiếp chỉ phù hợp một thí nghiệm được ghi rõ, không phải cách âm thầm “chữa” trạng thái để tiếp tục thử.

### 5.3. Thí nghiệm tìm lỗi có chủ đích

Chỉ trong bản sao bài tập, thay điều kiện:

```gdscript
if energy <= 0:
```

bằng điều kiện sai để tạo lỗi:

```gdscript
# Loi co chu dich: tu choi ca khi van con dung mot pin.
if energy <= 1:
```

Sau hai bước, game còn ở ô 2 và pin 1. Lần bấm thứ ba trả `no_energy` và vẫn `playing`. Đây là lỗi điều kiện gameplay, không phải SDK thiếu hay DAP hỏng.

Cách điều tra:

1. Khôi phục trạng thái bằng nút chơi lại, không kéo biến bằng tay trong lúc ghi trace.
2. Đặt breakpoint ở dòng điều kiện pin, vì breakpoint phía sau nhánh trả về sẽ không được chạm khi lệnh bị từ chối.
3. Bấm theo đúng chuỗi và đọc `energy == 1` ở lần thứ ba.
4. So sánh với luật: mỗi bước cần ít nhất một pin, vì vậy pin 1 phải được chấp nhận.
5. Sửa lại điều kiện đúng, lưu và khởi chạy lại từ đầu.
6. Chạy lại cả đường thắng và fixture thua của smoke test.

Một breakpoint không được chạm không luôn là lỗi debugger. Đường điều khiển có thể trả về trước nó. Ngược lại, breakpoint không bind được hoặc trỏ sang tệp không đúng là vấn đề khác; phải kiểm tra cấu hình và ánh xạ nguồn trước khi suy luận về luật.

### 5.4. Vì sao thiết kế mẫu theo cách này?

- **Luật đủ nhỏ để tính bằng tay:** bảng bốn trạng thái cho ta đáp án đối chiếu độc lập với engine.
- **Không cần tài nguyên ngoài:** nếu mẫu không chạy, phạm vi điều tra không bao gồm mạng tải asset hay plugin của bên khác.
- **Một scene cho UI và smoke test:** hai đường cùng gọi `request_step()`, tránh kiểm tra một thuật toán viết lại không khớp mã đang chơi.
- **Phiên và số yêu cầu tách khỏi pin:** log phân biệt hành động lặp, nhưng không trở thành nguồn quyết định cấp bước.
- **Reset không đăng ký lại signal:** kiểm tra công cụ cũng bộc lộ một lỗi vòng đời thường xuất hiện khi lặp chơi thử.

Giới hạn: luật này không đánh giá độ thú vị; không có multiplayer, lưu game hoặc bộ vật lý. Khi chuyển sang dự án thật, giữ cách nghiệm thu đường công cụ nhưng chọn một lát hành vi phù hợp với dự án đó.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo lớp, không cài lại theo cảm giác. Bảng nối biểu hiện với nguyên nhân cần phân biệt, bằng chứng cần thu và cách sửa có kiểm soát.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả; bằng chứng cần thu | Cách sửa / kiểm tra cụ thể |
| --- | --- | --- |
| Lệnh engine không được tìm thấy | Shell có thể chưa phân giải đúng lệnh; thu tên lệnh, shell và đường dẫn executable thật để phân biệt lỗi tìm chương trình với lỗi chương trình | Gọi bằng đường dẫn đầy đủ trước; xác nhận lại `PATH` trong terminal mới |
| Godot mở nhưng không thấy project | Project root có thể sai nên engine không tìm đúng cấu hình; thu thư mục thực tế và vị trí `project.godot` | Mở đúng project root; đừng truyền thư mục con chứa script như root |
| Báo lỗi phân tích GDScript | Cú pháp hoặc API có thể không khớp bản engine; thu tệp, dòng, thông báo đầu tiên và phiên bản engine trước khi sửa toolchain khác | Kiểm tra cú pháp và API đúng bản; không cài thêm SDK C# để chữa lỗi `.gd` |
| Gợi ý mã ngoài editor không hoạt động | Editor ngoài có thể chưa nối đúng dịch vụ ngôn ngữ; thu project mở ở cả hai bên, extension và trạng thái dịch vụ, không coi đây là lỗi chạy gameplay | Thử editor tích hợp; kiểm tra riêng kết nối ngôn ngữ, không sửa luật game |
| Gợi ý mã có nhưng debug không dừng | Dịch vụ ngôn ngữ không thay cho debug adapter; thu executable, hồ sơ debug, tiến trình và breakpoint để phân biệt kết nối sai với nhánh chưa chạy | Kiểm tra adapter và đường chạy; xác nhận dòng có thực sự được thực thi |
| Game đang chạy khác bản mã mở | Sửa một clone nhưng chạy clone khác làm mọi kết luận trên mã mở mất căn cứ; đối chiếu dấu `LAB-A`, đường tệp và log phiên | Dừng cửa sổ cũ, mở đúng clone, lưu và khởi chạy lại |
| Có .NET runtime nhưng C# không build | Runtime thực thi binary nhưng không cung cấp đủ công cụ build; thu kết quả `--list-sdks`, bản engine và log build trong cùng môi trường | Cài/chọn SDK phù hợp theo tài liệu đúng bản; xác nhận IDE nhìn cùng môi trường |
| Smoke test PASS nhưng cửa sổ lỗi | Headless không mở đường hiển thị nên có thể bỏ qua lỗi đồ họa; thu exit code headless và lỗi renderer khi chạy GUI riêng | Điều tra lớp hiển thị/driver riêng; không gọi headless là bằng chứng GPU hoạt động |
| Chậm khi đang dừng ở breakpoint | Breakpoint cố ý ngừng tiến trình, khiến thời gian quan sát không đại diện tốc độ game; ghi trạng thái paused và công cụ đang thu số liệu | Không dùng khoảng dừng để kết luận tốc độ game; chạy phiên đo riêng không breakpoint |

Khi một bước hỏng, lưu thông báo đầu tiên có liên quan trước khi thay cấu hình. Đừng xóa cả cache, cài lại mọi SDK, tắt bảo vệ máy hoặc sửa cấu hình toàn cục của nhóm như phản ứng đầu tiên. Mỗi phép thử nên chỉ thay một biến và có kết quả mong đợi.

Log nên chứa điều kiện tái hiện và danh tính bản chạy, không chứa dữ liệu cá nhân của người thử. Khi gửi báo cáo lỗi môi trường, lược bỏ đường dẫn riêng không cần thiết nhưng giữ cấu trúc đủ để giải thích sai project hoặc sai executable.

## Bài thực hành

### Bài 1. Nghiệm thu ba liên kết

Bạn dùng Godot 4 và GDScript trên desktop. Trước mắt không có mục tiêu C# hoặc mobile. Hãy lập hồ sơ môi trường cho phòng thử gồm: executable và phiên bản thực, project root, scene chính, đường sửa mã, đường chạy và đường debug. Chạy đường thắng ba bước, dừng ở `cell += 1`, ghi giá trị trước/sau bước đầu, rồi chạy smoke test.

Đầu ra cần có là một bảng bằng chứng riêng cho: editor lưu đúng nguồn; bộ chạy nạp đúng nguồn; debugger đọc đúng trạng thái. Nếu chưa có giao diện hoặc debugger, ghi rõ phần chưa thử thay vì điền PASS theo dự đoán.

### Bài 2. Phân loại lỗi trước khi sửa

Xét bốn tình huống độc lập:

1. Terminal ngoài chạy được engine bằng tên ngắn, nhưng terminal tích hợp IDE mở từ hôm trước không tìm thấy nó.
2. VS Code có gợi ý GDScript, game chạy, nhưng breakpoint ở dòng tăng vị trí không chạm. Log của lần bấm ghi `reason=no_energy`, pin 1, phase `playing`.
3. Máy mở được game C# đã biên dịch, nhưng `dotnet --list-sdks` không trả SDK nào trong môi trường build.
4. Smoke test trả mã 0, nhưng chạy GUI báo không tạo được thiết bị đồ họa.

Với mỗi tình huống, ghi lớp nghi ngờ, một kiểm tra đầu tiên có rủi ro thấp và một kết luận **chưa được phép** đưa ra.

### Bài 3. Tạo báo cáo tái hiện có thể chuyển giao

Một bạn cùng nhóm nói “bấm lần cuối không thắng”. Bạn có log trên bản sao bài tập với điều kiện sai `energy <= 1`:

| Seq | Cell sau lệnh | Energy sau lệnh | Phase | Reason |
| ---: | ---: | ---: | --- | --- |
| 1 | 1 | 2 | `playing` | `moved` |
| 2 | 2 | 1 | `playing` | `moved` |
| 3 | 2 | 1 | `playing` | `no_energy` |

Viết báo cáo ngắn gồm luật mong đợi, bước tái hiện, vị trí breakpoint phù hợp, giá trị cần quan sát, nguyên nhân và phép kiểm tra hồi quy sau sửa. Không gộp lỗi này với một lỗi SDK chưa có bằng chứng.

### Bài 4. Nghiệm thu lại sau khi đổi executable

Một nhóm dùng hai cấu hình GDScript desktop gọi là **E-A** và **E-B**. Đây là nhãn của hai executable đã được ghi đường dẫn/phiên bản riêng, không phải số phiên bản Godot thật. Bản nguồn hiện tại được gắn dấu `LAB-B`; một bản sao cũ có dấu `LAB-A`.

Bạn nhận bốn bằng chứng sau, mỗi dòng là một lần chạy độc lập:

| Mã | Cấu hình và kết quả được ghi |
| --- | --- |
| T1 | E-B + project `LAB-B`, headless trả mã 0, log của lần chạy vừa kết thúc ghi `SMOKE checks=20 failures=0` |
| T2 | Terminal tích hợp đang giải tên ngắn tới E-A; cửa sổ mở từ đó hiện `LAB-A` |
| T3 | Editor ngoài đang mở nguồn `LAB-B`, có gợi ý mã; breakpoint không bind vào tiến trình T2 |
| T4 | Editor tích hợp của E-B mở đúng `LAB-B`; chưa chạy GUI hoặc đặt breakpoint |

Lập bảng cho biết từng dòng xác nhận được gì và chưa xác nhận được gì. Sau đó đề xuất trình tự nghiệm thu lại để chỉ đổi một yếu tố mỗi lượt, chỉ rõ điều kiện trước/sau lệnh đi đầu tiên và tiêu chí kết thúc. Đầu ra gồm bảng bốn dòng, kế hoạch kiểm tra ngắn và một kết luận bàn giao không được ghi PASS cho bước chưa thử. Không yêu cầu mua/cài engine hay mở cổng ra mạng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Không có một chuỗi phiên bản chung để chép cho mọi máy. Bảng đạt phải chứa dữ kiện thực của máy thử và kết quả riêng của từng đường. Trước dòng tăng vị trí đầu tiên: `cell=0`, `energy=3`, `phase=playing`, `sequence=1`; sau tăng ô/trừ pin: `cell=1`, `energy=2`. Sau ba lệnh hợp lệ: ô 3, pin 0, `won`. Smoke test đúng mẫu báo 20 kiểm tra và 0 lỗi; chỉ ghi điều này như kết quả thực sau khi chạy thành công. Dừng tại breakpoint và đọc biến mới xác nhận đường debug; một ảnh có tô màu cú pháp không thay được bằng chứng ấy.

**Bài 2.**

| Ca | Lớp nghi ngờ | Kiểm tra đầu tiên | Chưa kết luận |
| --- | --- | --- | --- |
| 1 | Môi trường shell/IDE | Gọi đúng đường dẫn đầy đủ trong IDE, mở lại terminal/IDE và kiểm tra resolver | Engine hỏng hoặc mã game sai |
| 2 | Điều kiện luật và đường điều khiển | Đặt breakpoint trước kiểm tra pin; đọc pin 1 và nhánh trả về | Chỉ vì breakpoint sau nhánh không chạm mà kết luận DAP hỏng |
| 3 | Toolchain build .NET | Đối chiếu SDK và bản engine trong đúng môi trường build | Chạy được binary thì máy có compiler/build SDK |
| 4 | Renderer/môi trường đồ họa | Giữ nguyên luật; đọc lỗi GUI và kiểm tra cấu hình đồ họa của bản chạy | Headless PASS chứng minh phần hiển thị đã đúng |

**Bài 3.** Mong đợi: pin 1 đủ mua bước thứ ba, tới ô 3 và thắng dù pin còn 0. Tái hiện từ reset rồi bấm ba lần trên đúng bản có lỗi. Đặt breakpoint tại điều kiện pin, không chỉ sau nhánh trả về. Lần thứ ba thấy `energy=1`; điều kiện `<=1` sai vì loại bỏ một bước hợp lệ. Khôi phục `<=0`, chạy lại ba bước và smoke test, gồm thắng ở pin cuối, thua trước đích với fixture hai pin, từ chối sau kết thúc và reset không nhân callback. Ghi executable/project của lần kiểm tra để người khác không thử nhầm bản.

**Bài 4.** Các bằng chứng không gộp thành một lần nghiệm thu duy nhất:

| Mã | Đã xác nhận | Chưa được kết luận |
| --- | --- | --- |
| T1 | E-B nạp đúng project `LAB-B` và đường smoke mới đạt 20/0 với exit 0 | GUI/renderer hoạt động hoặc editor ngoài debug được |
| T2 | Tên ngắn của terminal này đang dẫn tới E-A và cửa sổ hiện bản cũ | Lỗi của nguồn `LAB-B`; đây chưa phải lượt chạy đúng đích cần bàn giao |
| T3 | Editor hiểu nguồn đang mở nhưng breakpoint chưa gắn vào tiến trình T2 | Toàn bộ DAP hỏng; nguồn và tiến trình hiện không thuộc cùng cấu hình/bản dựng đã chọn |
| T4 | E-B mở được đúng project/nguồn trong editor tích hợp | Game GUI đã chạy và debugger đã chạm breakpoint |

Đầu tiên lưu hồ sơ T1 và dừng cửa sổ cũ T2 để tránh nhầm log. Không thay luật hoặc cài lại SDK. Chốt E-B bằng đường dẫn đầy đủ và mở đúng root `LAB-B` trong editor tích hợp. Chạy GUI để kiểm tra dấu `LAB-B` và thao tác ba bước; nếu không tạo được cửa sổ thì ghi lỗi hiển thị riêng, giữ kết quả T1 trong phạm vi headless. Khi GUI chạy, reset và đặt breakpoint ở `cell += 1`; trước bước đầu phải thấy `cell=0, energy=3, phase=playing, sequence=1`, sau tăng ô/trừ pin là `1, 2`. Kiểm tra bước cuối thắng và reset không nhân callback.

Sau khi đường tích hợp đạt, mới đồng bộ cấu hình editor ngoài sang E-B/root `LAB-B`, nghiệm thu mở tệp rồi dịch vụ ngôn ngữ rồi debug riêng. Ghi lệnh/hồ sơ thực, danh tính executable và kết quả mới; nếu chỉnh PATH phải kiểm tra lại terminal/IDE nhận môi trường nào. Kết luận trước khi làm các lượt bổ sung là: **headless E-B/`LAB-B` đã đạt; GUI và debugger của cấu hình bàn giao chưa xác nhận**. Chỉ ghi các bước tiếp theo PASS sau khi có bằng chứng tương ứng, vì T1 không thay cho T4 hoặc phép thử editor ngoài.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tô màu cú pháp và đi tới định nghĩa chưa chứng minh debugger hoạt động?
2. Vì sao máy chạy được game C# đã biên dịch vẫn có thể không build được dự án C#?
3. Trong phòng thử, vì sao tới ô 3 với pin 0 là thắng chứ không phải thua? Công cụ nào giúp kiểm tra thứ tự nhánh?
4. Vì sao bộ đếm `sequence` tăng sau lệnh bị từ chối không mâu thuẫn với “không đổi trạng thái gameplay”?
5. Tại sao gọi `request_step()` trong evaluator có thể làm hỏng bằng chứng tái hiện lỗi?
6. Sau khi cập nhật PATH, vì sao một terminal mới thấy engine nhưng terminal trong IDE cũ có thể chưa thấy? Một kết quả headless PASS còn thiếu bằng chứng nào để bàn giao giao diện/debugger?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Hai tính năng đó thuộc lớp editor/dịch vụ ngôn ngữ. Debugger phải nối đúng tiến trình và nguồn, dừng tại dòng thực thi, đọc biến trong phạm vi rồi tiếp tục; đây là đường nghiệm thu riêng.
2. Runtime cung cấp đường thực thi binary, còn SDK chứa công cụ cần cho build như compiler và MSBuild. Đối chiếu SDK trong môi trường build và bản Godot hỗ trợ .NET; không suy từ lần chạy binary rằng toolchain đã đủ.
3. Luật xét tới đích trước hết pin sau khi cập nhật ô và chi phí. Breakpoint/step over cho thấy ô 2, pin 1 trước cập nhật thành ô 3, pin 0 rồi nhánh thắng chạy trước; smoke test bảo vệ kết quả này khi sửa mã sau đó.
4. Bộ đếm này ghi số yêu cầu đã nhận để chẩn đoán. Hợp đồng bảo toàn khi từ chối áp vào `cell`, `energy` và `phase`, không vào toàn bộ mọi biến của chương trình; phân biệt hai nhóm giúp log đầy đủ mà không cấp thêm bước.
5. Đó là lời gọi có tác dụng phụ: tăng bộ đếm và có thể đổi ô/pin/phase ngoài chuỗi thao tác đã ghi. Dùng biểu thức chỉ đọc khi quan sát; nếu cố ý thí nghiệm thay dữ liệu, ghi rõ và khởi tạo lại trước phép tái hiện chuẩn.
6. IDE có thể giữ môi trường kế thừa từ lúc khởi động, còn terminal mới nhận môi trường mới. Thử đường dẫn đầy đủ rồi mở lại môi trường cần kiểm tra; headless chỉ bảo vệ đường nạp/luật của lần chạy ấy, chưa chứng minh renderer, bố trí UI, thao tác thật hay breakpoint của debugger.

</details>

## Checklist nghiệm thu môi trường phát triển

- [ ] Ghi ngôn ngữ, hệ điều hành/kiến trúc và mục tiêu chạy hiện tại, không thêm SDK chưa có nhu cầu.
- [ ] Xác nhận đường dẫn executable và chuỗi phiên bản trong chính terminal hoặc hồ sơ dùng để chạy.
- [ ] Chốt project root chứa `project.godot` và scene chính đúng chữ hoa/thường.
- [ ] Lưu dấu nhận diện mới của nguồn và quan sát đúng dấu ấy ở lượt chạy vừa mở.
- [ ] Kiểm tra độc lập đường editor lưu tệp, dịch vụ ngôn ngữ và debug adapter nếu dùng editor ngoài.
- [ ] Chạm breakpoint trên đường thực thi có thật, ghi stack và ô/pin trước–sau bước đầu.
- [ ] Chạy và ghi bằng chứng cho thắng ở pin cuối, fixture thua trước đích và từ chối sau kết thúc.
- [ ] Xác nhận reset nhiều lần không làm một lần bấm phát sinh nhiều callback.
- [ ] Đọc exit code và log của chính lượt smoke test mới, không tái dùng log PASS cũ.
- [ ] Tách kết quả headless khỏi kiểm tra GUI/renderer và khỏi kết quả debugger thực.
- [ ] Lưu giới hạn chưa thử, lược bỏ bí mật và dữ liệu cá nhân không cần thiết khỏi hồ sơ chia sẻ.

## Ghi nhớ khi bàn giao môi trường

Thiết lập tốt không nhất thiết có nhiều extension. Nó có đường chạy dễ giải thích, dữ kiện phiên bản đủ tái lập và một phép thử nhỏ cho mỗi liên kết.

Trước khi chuyển sang lập trình game lớn hơn, hãy trả lời được: mã nào đang chạy, bằng chương trình nào, ở project nào, debugger đang quan sát tiến trình nào và kết quả nào mới chỉ được giả định. Sau một nâng cấp công cụ, chạy lại phòng thử nhỏ trước khi đồng thời sửa hàng loạt mã gameplay.

## Tài liệu tham khảo

- [Godot Engine — Using an external text editor](https://docs.godotengine.org/en/stable/tutorials/editor/external_editor.html): tra tích hợp editor ngoài, đường mở tệp và phân biệt kết nối LSP/DAP. Dùng tài liệu đúng bản engine khi chốt cấu hình.
- [Godot Engine — Debugger panel](https://docs.godotengine.org/en/stable/tutorials/scripting/debug/debugger_panel.html): tra breakpoint, stack, biến và các công cụ trong phiên dừng. Các luật và log giao thư là ví dụ tự xây dựng của bài này.
- [Godot Engine — Command line tutorial](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html): tra `--version`, `--path`, `--editor`, `--headless` và `--script` trước khi đưa lệnh vào quy trình của dự án.
- [Godot Engine — C# basics](https://docs.godotengine.org/en/stable/tutorials/scripting/c_sharp/c_sharp_basics.html): tra yêu cầu bản engine hỗ trợ .NET và SDK tương thích; không áp nhánh C# vào mẫu GDScript của bài.
- [Microsoft Learn — dotnet command](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet): phân biệt thông tin SDK/runtime và đọc môi trường mà CLI đang dùng.
- [Godot Engine — GDScript reference](https://docs.godotengine.org/en/stable/tutorials/scripting/gdscript/gdscript_basics.html): đối chiếu cú pháp, kiểu và hành vi ngôn ngữ khi chuyển mẫu sang một bản engine cụ thể.
