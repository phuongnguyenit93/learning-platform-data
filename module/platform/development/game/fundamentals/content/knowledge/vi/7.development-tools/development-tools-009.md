# Đặt cùng yêu cầu nguyên mẫu di chuyển, nhặt vật phẩm và tính điểm để đánh giá Unity, Unreal Engine và Godot

> **Trọng tâm bài học:** giữ cùng luật chơi, dữ liệu và tầng bằng chứng khi dựng nguyên mẫu di chuyển–nhặt vật phẩm–tính điểm trên ba engine. **Nguyên tắc cốt lõi:** chỉ so công sức sau khi hành vi chung đã được nghiệm thu, và chỉ kết luận về cấu hình, người thực hiện cùng phạm vi thật sự đã thử.

## Mục tiêu học tập

- Viết một đặc tả chung cho di chuyển, thu nhặt và tính điểm mà không phụ thuộc tên lớp của engine.
- Ánh xạ đặc tả sang Unity, Unreal Engine và Godot mà vẫn giữ tốc độ, dữ liệu, thứ tự xử lý và điều kiện kết thúc.
- Phân biệt nghiệm thu luật chơi với kiểm tra tích hợp, bản xuất và trải nghiệm làm việc.
- Lập một phép thử có giới hạn thời gian, ghi tách thời gian học, cài đặt, triển khai, sửa lỗi và tạo bản chạy.
- Đưa ra quyết định có điều kiện dựa trên yêu cầu bắt buộc và chứng cứ, thay vì chỉ dựa vào số dòng mã hoặc cảm giác quen công cụ.

## 1. Vì sao ba nguyên mẫu “gần giống nhau” vẫn chưa so sánh được?

Nhóm A dùng controller có sẵn với gia tốc và va chạm, nhóm B dịch tọa độ trực tiếp, nhóm C dùng template đã có nhân vật, camera và giao diện. Cả ba đều quay được video nhân vật nhặt vật phẩm. Tuy vậy, thời gian hoàn thành của chúng chưa đo cùng một việc.

Có ít nhất bốn nguồn khác biệt:

| Nguồn khác biệt | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| Luật | Một bản cộng điểm mỗi lần overlap, bản khác mỗi vật phẩm chỉ một lần | Chốt danh tính vật phẩm, điều kiện nhận và bất biến điểm |
| Hỗ trợ ban đầu | Một dự án bắt đầu từ template có sẵn camera/nhân vật | Ghi template, plugin, asset và mã được tái sử dụng |
| Năng lực người làm | Người thử đã dùng C# nhiều năm nhưng mới học Blueprint | Tách giai đoạn làm quen; không quy toàn bộ chênh lệch cho engine |
| Phạm vi bằng chứng | Bản này chỉ chạy trong editor, bản kia đã xuất và mở trên máy đích | Chấm gate bản xuất riêng; không đánh dấu hoàn thành chỉ từ editor |

Cần trả lời hai câu hỏi khác nhau:

1. **Các bản có thực hiện cùng hợp đồng hành vi không?** Đây là điều kiện đầu vào cho việc so sánh.
2. **Với cấu hình và đội ngũ này, con đường nào giúp hoàn thành mục tiêu dự án phù hợp hơn?** Câu trả lời cần thêm dữ liệu công sức, chuỗi công cụ và rủi ro.

Không bắt buộc các bản có cùng số class, cùng ngôn ngữ hay cùng cây scene. Ép Unreal thành một bản sao cấu trúc Unity có thể làm sai lệch bài thử. Phần phải giữ là hành vi quan sát được và phạm vi công việc, còn cơ chế tổ chức cần được ghi rõ.

Bài này chọn một **bảng chơi 2D vẽ bằng hình chữ nhật**, chạy trên desktop với bàn phím. Đây là lựa chọn hẹp có chủ đích để đối chiếu đường từ đầu vào tới luật, hiển thị và bản chạy mà không mua asset hoặc điều chỉnh vật lý. Nó **không** đo chất lượng renderer 3D, Character Controller, hệ vật lý, animation, multiplayer, trình soạn scene hay hiệu năng của một game lớn. Nếu các khả năng đó là điều kiện dự án, cần một vòng thử khác chứ không lén thêm chúng vào một trong ba bản.

## 2. Đặc tả chung phải độc lập với API

### 2.1. Hợp đồng `PARCEL-01`

Đơn vị của bảng là **đơn vị logic**; trong phòng thử quy ước một đơn vị như một mét để đọc tốc độ. Không coi pixel UI là mét vật lý của engine.

| Mục | Giá trị bắt buộc |
| --- | --- |
| Không gian | Mặt phẳng `(u, v)`, mỗi trục từ `0` đến `4`, tính cả biên |
| Bắt đầu | Người chơi tại `(0, 0)`; điểm `0`; chưa nhận vật phẩm nào |
| Đầu vào | A/←: trái; D/→: phải; W/↑: lên; S/↓: xuống |
| Đồng thời | Hai nút cùng hướng không làm mạnh gấp đôi; hai hướng đối nhau triệt tiêu; mỗi thành phần ý định nằm trong `[-1,1]` |
| Hướng chéo | Giới hạn độ dài vector ý định về tối đa `1` |
| Tốc độ | `2` đơn vị logic/giây, không có gia tốc hoặc quán tính |
| Bước cập nhật | Di chuyển trước, chặn vị trí trong bảng, sau đó xét nhận vật phẩm |
| Thời gian | `0 < dt <= 0.05` giây; đầu vào không hữu hạn hoặc `dt` ngoài miền bị từ chối, không đổi trạng thái |
| Vật phẩm | A ở `(2, 0)`, B ở `(2, 2)`, C ở `(0, 2)` |
| Điều kiện nhận | Khoảng cách bình phương từ người chơi tới tâm vật phẩm `<= 0.090001` |
| Quyền nhận | Mỗi ID chỉ được cộng một lần trong một ván |
| Điểm | Mỗi ID cho `10`; điểm tối đa `30` |
| Hoàn tất | Nhận đủ ba ID thì chuyển `done = true`; từ bước tiếp theo bỏ qua mọi di chuyển |
| Chơi lại | R đặt lại toàn bộ trạng thái và vật phẩm, không chỉ số điểm |
| Kiểm thử tích hợp | T chạy chuỗi đầu vào chuẩn bên dưới và in ba snapshot |
| Hiển thị | Người chơi màu xanh; vật phẩm màu vàng và có nhãn A/B/C; điểm bằng chữ; có trạng thái hoàn tất |
| Loại khỏi phạm vi | Tường, trọng lực, va chạm vật lý, camera chuyển động, lưu tiến trình, mạng, âm thanh và hình ảnh tải ngoài |

Bán kính nhận là xấp xỉ `0.3` đơn vị. Ngưỡng bình phương ghi rõ thêm phần rất nhỏ để tránh việc một bản dùng `float`, một bản dùng `double` chỉ khác nhau tại biên làm phép thử thông thường không thể đối chiếu. Đây là **chính sách của bài thử**, không phải một epsilon dùng chung cho mọi bài toán số thực. Các ca đúng ngay ngưỡng cần dùng cùng ngưỡng đã công bố; không tự sửa thành khoảng cách `< 0.3` ở một bản.

Người chơi được mô hình bằng **một điểm luật**, dù hình vuông xanh có kích thước hiển thị. Không suy điều kiện nhận từ hai hình chữ nhật nhìn chạm nhau. Muốn đo trigger/collider gốc của engine thì phải đổi hợp đồng và làm lại cả ba bản với cùng kích thước, bộ lọc và chính sách vật lý.

### 2.2. Trạng thái tối thiểu và bất biến

```text
position = (u, v)
mask = 0..7                  # A: bit 0, B: bit 1, C: bit 2
score = 10 * số bit đang bật
done = (mask == 7)
```

Dòng `done` không phải một loại trạng thái thứ hai độc lập với các vật phẩm. Trong mã mẫu, nó được đặt khi nhận xong và phải luôn khớp với `mask`. Một bản hiện thực khác có thể tính `done` từ mask thay vì lưu, miễn kết quả giống nhau.

Bất biến cần kiểm tra sau mỗi bước:

- Hai tọa độ hữu hạn và đều trong `[0, 4]`.
- Chỉ ba bit thấp của mask được sử dụng.
- Điểm là `0`, `10`, `20` hoặc `30` và khớp số ID đã nhận.
- ID đã nhận không trở lại trạng thái hiện diện trước khi R.
- `done` tương đương nhận đủ A, B và C.
- Sau `done`, một lời gọi bước tiếp theo không đổi vị trí, mask hoặc điểm.

Sự kiện hiển thị “+10” là **kết quả** của việc chuyển quyền nhận. Nó không được tự cộng điểm lần nữa. Ngay cả khi người chơi ở cạnh vật phẩm nhiều khung hình, chỉ bit từ `0` sang `1` mới tạo điểm.

### 2.3. Chuỗi chuẩn trước khi đo thao tác tay

Từ reset, dùng `dt = 0.02` giây cho mỗi bước:

| Giai đoạn | Ý định | Số bước | Snapshot dự kiến cuối giai đoạn |
| --- | --- | ---: | --- |
| 1 | `(1, 0)` | 50 | Vị trí gần `(2, 0)`, mask `1`, điểm `10`, chưa xong |
| 2 | `(0, 1)` | 50 | Vị trí gần `(2, 2)`, mask `3`, điểm `20`, chưa xong |
| 3 | `(-1, 0)` | 50 | Vị trí gần `(0.28, 2)`, mask `7`, điểm `30`, đã xong |

Ở giai đoạn 3, C được nhận khi người chơi còn cách tâm `0.28`. Các bước còn lại bị khóa do `done`, vì vậy kết quả **không phải `(0, 2)`**. Nếu chỉ đối chiếu số điểm, một bản tiếp tục trượt sau khi xong có thể vượt nghiệm thu nhầm.

Dùng dung sai `0.0001` khi đối chiếu tọa độ của chuỗi này. ID, điểm, số lần nhận và trạng thái hoàn tất phải khớp chính xác. Đây không phải cam kết mô phỏng bit-for-bit giữa ba runtime.

## 3. Tổ chức phép thử để kết quả có nghĩa

### 3.1. Chốt cấu hình và người thực hiện

Mã dưới đây minh họa đường API của **Unity 6.0 (`6000.0`)**, **Unreal Engine 5.5 C++** và **Godot 4.5 GDScript**. Đây là mốc tài liệu, không phải lời khẳng định chúng là bản mới nhất hoặc cấu hình nên chọn cho mọi dự án. Trước khi thử thật, điền đầy đủ số bản vá, hệ điều hành, compiler/SDK và chế độ bản xuất đã dùng.

Ví dụ phiếu môi trường chưa có kết quả đo:

```yaml
experiment: PARCEL-01
operator: nguoi-thuc-hien
machine: ma-may-thu
os_build: chua-ghi
engine_build: chua-ghi
language_and_toolchain: chua-ghi
project_template: blank
render_or_ui_path: chua-ghi
target: desktop-local
screen_logical_size: [640, 520]
art_assets: none
reuse: ma-mau-trong-bai
native_engine_run: not-yet-verified
exported_build_run: not-yet-verified
```

Không điền sẵn `PASS` vào các trường này chỉ vì code đã xuất hiện trong tài liệu. Chạy JavaScript oracle không chứng minh C#, GDScript hoặc C++ đã biên dịch trong engine.

Unity trong phòng thử dùng `UnityEngine.Input` cổ điển để giữ script ngắn và không phụ thuộc asset Input Actions. Cần chọn **Active Input Handling** cho phép Input Manager cũ, hoặc cấu hình **Both**, rồi khởi động lại editor nếu được yêu cầu. Đây là một điều kiện của mẫu; dự án dùng Input System mới có thể thay adapter đầu vào, nhưng phải ghi là cấu hình khác và chạy lại cùng gate. Không nên kết luận engine không nhận phím khi chỉ có adapter và backend không khớp.

Unreal dùng C++ và lớp HUD, không dùng template Third Person hoặc Blueprint sẵn. Chi phí compiler, UHT và vòng biên dịch thuộc cấu hình C++ này. Nếu nhóm muốn đánh giá Blueprint, giữ `PARCEL-01` nhưng mở một lượt thử Blueprint riêng, thay vì lấy thời gian C++ đại diện cho mọi cách dùng Unreal.

### 3.2. Tách ba tầng nghiệm thu

```mermaid
flowchart TD
    S["Đặc tả PARCEL-01 và giới hạn"] --> E["Khóa cấu hình và template"]
    E --> O["Oracle và bảng ca thử"]
    O --> U["Unity: luật và adapter UI"]
    O --> R["Unreal: luật và adapter HUD"]
    O --> G["Godot: luật và adapter vẽ"]
    U --> F["Đối chiếu snapshot và hành vi"]
    R --> F
    G --> F
    F --> P["Bản xuất trên máy đích"]
    P --> M["Ghi công sức, lỗi và chứng cứ"]
    M --> D["Quyết định có điều kiện"]
```

- **Tầng luật:** nhận đúng đầu vào, vị trí/điểm/quyền nhận đúng. Dùng chuỗi chuẩn và ca biên.
- **Tầng tích hợp:** cửa sổ có focus, ký tự và hình đọc được, R/T hoạt động, chơi bằng bàn phím không gọi luật trong callback vẽ.
- **Tầng bản xuất:** bản build mở ngoài editor, có thể di chuyển/nhận đủ/chơi lại, không thiếu map hoặc class cấu hình.

Có thể qua tầng luật mà thất bại tầng bản xuất. Giữ hai kết quả riêng để biết cần sửa logic hay chuỗi công cụ.

## 4. Sản phẩm mẫu: ba adapter cho cùng bảng chơi

Các đoạn sau không cần ảnh, model hay plugin trả phí. Chúng là **nguyên mẫu chức năng**, không phải kiến trúc được khuyến nghị cho một game hoàn chỉnh. Dữ liệu logic sử dụng cùng tọa độ `(u,v)`; cả ba adapter vẽ điểm `(u,v)` tại pixel `(40 + 80u, 100 + 80(4-v))`. Nhờ vậy không có vấn đề đổi mét sang centimet hay khác chiều trục thế giới trong bài thử này.

Bảng cố định rộng `320` pixel logic; cửa sổ ít nhất `640 × 520`. Nếu hệ điều hành hoặc engine có scale UI, ghi mức scale; đừng dùng kích thước ảnh chụp làm thước đo tốc độ. Kết quả cần so sánh là tọa độ logic và luật.

### 4.1. Unity: một MonoBehaviour và một scene rỗng

Tạo dự án blank phù hợp môi trường đã chốt, giữ một camera mặc định, tạo GameObject `ParityLab`, gắn script `ParityLab.cs`. Lưu scene và thêm scene này vào danh sách bản build. Kiểm tra backend input như mục 3.1. Không thêm Rigidbody hoặc collider vào đối tượng điều khiển luật.

Lưu nguyên nội dung sau thành `ParityLab.cs`:

```csharp
using System;
using System.Globalization;
using UnityEngine;

public sealed class ParityLab : MonoBehaviour
{
    readonly Vector2[] parcels = {
        new Vector2(2f, 0f), new Vector2(2f, 2f), new Vector2(0f, 2f)
    };
    Vector2 position;
    int mask;
    int score;
    bool done;

    void Awake() { ResetRun(); }

    void ResetRun()
    {
        position = Vector2.zero;
        mask = 0;
        score = 0;
        done = false;
    }

    static bool Finite(float x) => !float.IsNaN(x) && !float.IsInfinity(x);
    static int Held(KeyCode a, KeyCode b) =>
        (Input.GetKey(a) || Input.GetKey(b)) ? 1 : 0;

    void Update()
    {
        if (!Application.isFocused) return;
        if (Input.GetKeyDown(KeyCode.R)) { ResetRun(); return; }
        if (Input.GetKeyDown(KeyCode.T)) { RunTrace(); return; }
        float x = Held(KeyCode.D, KeyCode.RightArrow)
                - Held(KeyCode.A, KeyCode.LeftArrow);
        float y = Held(KeyCode.W, KeyCode.UpArrow)
                - Held(KeyCode.S, KeyCode.DownArrow);
        Advance(x, y, Mathf.Min(Time.unscaledDeltaTime, 0.05f));
    }

    void Advance(float x, float y, float dt)
    {
        if (done || !Finite(x) || !Finite(y) || !Finite(dt)
                 || Mathf.Abs(x) > 1f || Mathf.Abs(y) > 1f
                 || dt <= 0f || dt > 0.05f) return;
        var direction = new Vector2(x, y);
        if (direction.sqrMagnitude > 1f) direction.Normalize();
        position += direction * (2f * dt);
        position.x = Mathf.Clamp(position.x, 0f, 4f);
        position.y = Mathf.Clamp(position.y, 0f, 4f);
        for (int i = 0; i < parcels.Length; ++i)
        {
            int bit = 1 << i;
            if ((mask & bit) == 0 &&
                (position - parcels[i]).sqrMagnitude <= 0.090001f)
            {
                mask |= bit;
                score += 10;
            }
        }
        done = mask == 7;
    }

    void RunTrace()
    {
        ResetRun();
        Vector2[] stages = { Vector2.right, Vector2.up, Vector2.left };
        for (int stage = 0; stage < stages.Length; ++stage)
        {
            for (int k = 0; k < 50; ++k)
                Advance(stages[stage].x, stages[stage].y, 0.02f);
            Debug.Log(string.Format(CultureInfo.InvariantCulture,
                "PARCEL-01 stage={0} u={1:F4} v={2:F4} mask={3} score={4} done={5}",
                stage + 1, position.x, position.y, mask, score, done));
        }
    }

    void Block(Vector2 p, float width, Color color)
    {
        Color old = GUI.color;
        GUI.color = color;
        GUI.DrawTexture(new Rect(40f + p.x * 80f - width / 2f,
            100f + (4f - p.y) * 80f - width / 2f, width, width),
            Texture2D.whiteTexture);
        GUI.color = old;
    }

    void OnGUI()
    {
        GUI.Label(new Rect(20, 15, 600, 25),
            "PARCEL-01 | WASD / arrows | R reset | T trace");
        GUI.Label(new Rect(20, 42, 600, 25),
            $"Score: {score}/30 | {(done ? "DONE" : "PLAYING")}");
        Color old = GUI.color;
        GUI.color = new Color(0.14f, 0.14f, 0.18f);
        GUI.DrawTexture(new Rect(30, 90, 340, 340), Texture2D.whiteTexture);
        GUI.color = old;
        for (int i = 0; i < parcels.Length; ++i)
        {
            if ((mask & (1 << i)) != 0) continue;
            Block(parcels[i], 12f, Color.yellow);
            GUI.Label(new Rect(50 + parcels[i].x * 80,
                90 + (4 - parcels[i].y) * 80, 50, 25), ((char)('A' + i)).ToString());
        }
        Block(position, 16f, Color.cyan);
    }
}
```

`OnGUI` chỉ đọc trạng thái và vẽ. Không đặt `Advance` hoặc cộng điểm ở đây vì callback UI có thể được gọi nhiều lần cho các sự kiện của cùng một frame. [Tài liệu OnGUI của Unity](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnGUI.html) giải thích vòng gọi này. Dùng T để tạo log; sau T ván đang ở trạng thái xong, nhấn R trước khi chơi tay.

### 4.2. Godot: một Control và `_draw`

Tạo project Godot 4.5, scene gốc `Control` tên `ParityLab`, đặt làm main scene. Đặt kích thước cửa sổ `640 × 520`, gắn script `parity_lab.gd`. Không cần Input Map riêng vì mẫu đọc phím vật lý; trong sản phẩm có remap nên thay bằng các action có tên.

```gdscript
extends Control

const PARCELS: Array[Vector2] = [Vector2(2, 0), Vector2(2, 2), Vector2(0, 2)]
var player := Vector2.ZERO
var mask: int = 0
var score: int = 0
var done: bool = false
var skip_update: bool = false

func _ready() -> void:
    reset_run()

func reset_run() -> void:
    player = Vector2.ZERO
    mask = 0
    score = 0
    done = false
    queue_redraw()

func held(a: Key, b: Key) -> float:
    return 1.0 if (Input.is_physical_key_pressed(a) or
        Input.is_physical_key_pressed(b)) else 0.0

func _process(delta: float) -> void:
    if skip_update:
        skip_update = false
        return
    if not get_window().has_focus():
        return
    var x := held(KEY_D, KEY_RIGHT) - held(KEY_A, KEY_LEFT)
    var y := held(KEY_W, KEY_UP) - held(KEY_S, KEY_DOWN)
    advance(x, y, minf(delta, 0.05))
    queue_redraw()

func _unhandled_key_input(event: InputEvent) -> void:
    if event is InputEventKey and event.pressed and not event.echo:
        if event.physical_keycode == KEY_R:
            reset_run()
            skip_update = true
            get_viewport().set_input_as_handled()
        elif event.physical_keycode == KEY_T:
            run_trace()
            skip_update = true
            get_viewport().set_input_as_handled()

func advance(x: float, y: float, dt: float) -> void:
    if done or not is_finite(x) or not is_finite(y) or not is_finite(dt):
        return
    if absf(x) > 1.0 or absf(y) > 1.0 or dt <= 0.0 or dt > 0.05:
        return
    var direction := Vector2(x, y).limit_length(1.0)
    player += direction * (2.0 * dt)
    player = player.clamp(Vector2.ZERO, Vector2(4, 4))
    for i in range(PARCELS.size()):
        var bit: int = 1 << i
        if (mask & bit) == 0 and player.distance_squared_to(PARCELS[i]) <= 0.090001:
            mask |= bit
            score += 10
    done = mask == 7

func run_trace() -> void:
    reset_run()
    var stages: Array[Vector2] = [Vector2.RIGHT, Vector2(0, 1), Vector2.LEFT]
    for stage in range(stages.size()):
        for k in range(50):
            advance(stages[stage].x, stages[stage].y, 0.02)
        print("PARCEL-01 stage=%d u=%.4f v=%.4f mask=%d score=%d done=%s" %
            [stage + 1, player.x, player.y, mask, score, str(done)])
    queue_redraw()

func screen(p: Vector2) -> Vector2:
    return Vector2(40 + p.x * 80, 100 + (4 - p.y) * 80)

func block(p: Vector2, width: float, color: Color) -> void:
    draw_rect(Rect2(screen(p) - Vector2.ONE * width / 2.0,
        Vector2.ONE * width), color)

func _draw() -> void:
    var font := ThemeDB.fallback_font
    draw_string(font, Vector2(20, 30),
        "PARCEL-01 | WASD / arrows | R reset | T trace", HORIZONTAL_ALIGNMENT_LEFT,
        -1, 16, Color.WHITE)
    draw_string(font, Vector2(20, 57), "Score: %d/30 | %s" %
        [score, "DONE" if done else "PLAYING"], HORIZONTAL_ALIGNMENT_LEFT,
        -1, 16, Color.WHITE)
    draw_rect(Rect2(30, 90, 340, 340), Color(0.14, 0.14, 0.18))
    for i in range(PARCELS.size()):
        if (mask & (1 << i)) != 0:
            continue
        block(PARCELS[i], 12, Color.YELLOW)
        draw_string(font, screen(PARCELS[i]) + Vector2(10, 0),
            ["A", "B", "C"][i], HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color.WHITE)
    block(player, 16, Color.CYAN)
```

`Vector2.UP` trong Godot là hướng y âm của không gian 2D. Hợp đồng của bài dùng `v` dương là đi lên trên bảng, nên chuỗi chuẩn dùng `Vector2(0,1)` ở **tầng logic** rồi adapter vẽ mới đảo y. Chép `Vector2.UP` vào stage 2 sẽ thử một luật khác dù tên biến có vẻ hợp lý.

`queue_redraw` yêu cầu cập nhật hình; nó không tự tạo quyền nhận. [Hướng dẫn vẽ của Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/2d/custom_drawing_in_2d.html) tách lần gọi `_draw` khỏi yêu cầu vẽ lại. Lặp `_draw` bao nhiêu lần cũng không được đổi mask. Nếu dự án có Control bắt sự kiện bàn phím trước node gốc, kiểm tra đường nhận `_unhandled_key_input` thay vì gọi thêm `advance` trong handler để “sửa” phím T.

### 4.3. Unreal Engine: lớp HUD C++

Tạo dự án Blank C++ với map rỗng; đặt tên dự án theo lựa chọn của bạn. Tạo lớp kế thừa `HUD` tên `ParityHUD`. Trong module `.Build.cs`, bảo đảm danh sách dependency có `Core`, `CoreUObject`, `Engine` và `InputCore`; không xóa các dependency hợp lệ khác của template.

Sau khi tạo class bằng editor, thay nội dung hai tệp được tạo bằng mã dưới đây. Nếu trình tạo của dự án giữ macro export như `TENPROJECT_API`, có thể giữ macro đó trước tên class thay cho dòng `class AParityHUD`; tên macro phải đúng module thật, không chép tên dự án của người khác.

`ParityHUD.h`:

```cpp
#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ParityHUD.generated.h"

UCLASS()
class AParityHUD : public AHUD
{
    GENERATED_BODY()
public:
    AParityHUD();
    virtual void Tick(float DeltaSeconds) override;
    virtual void DrawHUD() override;
private:
    FVector2D Position = FVector2D::ZeroVector;
    TArray<FVector2D> Parcels;
    int32 Mask = 0;
    int32 Score = 0;
    bool bDone = false;
    void ResetRun();
    void Advance(double X, double Y, double Dt);
    void RunTrace();
    void Block(const FVector2D& P, float Width, FLinearColor Color);
};
```

`ParityHUD.cpp`:

```cpp
#include "ParityHUD.h"
#include "Engine/Canvas.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

AParityHUD::AParityHUD()
{
    PrimaryActorTick.bCanEverTick = true;
    Parcels = { FVector2D(2, 0), FVector2D(2, 2), FVector2D(0, 2) };
}

void AParityHUD::ResetRun()
{
    Position = FVector2D::ZeroVector;
    Mask = 0;
    Score = 0;
    bDone = false;
}

void AParityHUD::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    APlayerController* PC = GetOwningPlayerController();
    if (!PC || !PC->IsLocalController()) return;
    if (PC->WasInputKeyJustPressed(EKeys::R)) { ResetRun(); return; }
    if (PC->WasInputKeyJustPressed(EKeys::T)) { RunTrace(); return; }
    auto Held = [PC](FKey A, FKey B) -> double {
        return (PC->IsInputKeyDown(A) || PC->IsInputKeyDown(B)) ? 1.0 : 0.0;
    };
    const double X = Held(EKeys::D, EKeys::Right) - Held(EKeys::A, EKeys::Left);
    const double Y = Held(EKeys::W, EKeys::Up) - Held(EKeys::S, EKeys::Down);
    Advance(X, Y, FMath::Min(static_cast<double>(DeltaSeconds), 0.05));
}

void AParityHUD::Advance(double X, double Y, double Dt)
{
    if (bDone || !FMath::IsFinite(X) || !FMath::IsFinite(Y) ||
        !FMath::IsFinite(Dt) || FMath::Abs(X) > 1.0 || FMath::Abs(Y) > 1.0 ||
        Dt <= 0.0 || Dt > 0.05) return;
    const double Length = FMath::Sqrt(X * X + Y * Y);
    if (Length > 1.0) { X /= Length; Y /= Length; }
    Position.X = FMath::Clamp(Position.X + X * 2.0 * Dt, 0.0, 4.0);
    Position.Y = FMath::Clamp(Position.Y + Y * 2.0 * Dt, 0.0, 4.0);
    for (int32 I = 0; I < Parcels.Num(); ++I)
    {
        const int32 Bit = 1 << I;
        if ((Mask & Bit) == 0 &&
            (Position - Parcels[I]).SizeSquared() <= 0.090001)
        {
            Mask |= Bit;
            Score += 10;
        }
    }
    bDone = Mask == 7;
}

void AParityHUD::RunTrace()
{
    ResetRun();
    const FVector2D Stages[] = {
        FVector2D(1, 0), FVector2D(0, 1), FVector2D(-1, 0)
    };
    for (int32 Stage = 0; Stage < 3; ++Stage)
    {
        for (int32 K = 0; K < 50; ++K)
            Advance(Stages[Stage].X, Stages[Stage].Y, 0.02);
        UE_LOG(LogTemp, Display,
            TEXT("PARCEL-01 stage=%d u=%.4f v=%.4f mask=%d score=%d done=%d"),
            Stage + 1, Position.X, Position.Y, Mask, Score, bDone ? 1 : 0);
    }
}

void AParityHUD::Block(const FVector2D& P, float Width, FLinearColor Color)
{
    DrawRect(Color, 40.f + static_cast<float>(P.X) * 80.f - Width / 2.f,
        100.f + (4.f - static_cast<float>(P.Y)) * 80.f - Width / 2.f,
        Width, Width);
}

void AParityHUD::DrawHUD()
{
    Super::DrawHUD();
    if (!Canvas) return;
    DrawRect(FLinearColor(0.04f, 0.04f, 0.06f, 1.f),
        0, 0, Canvas->SizeX, Canvas->SizeY);
    DrawText(TEXT("PARCEL-01 | WASD / arrows | R reset | T trace"),
        FLinearColor::White, 20, 15);
    DrawText(FString::Printf(TEXT("Score: %d/30 | %s"),
        Score, bDone ? TEXT("DONE") : TEXT("PLAYING")),
        FLinearColor::White, 20, 42);
    DrawRect(FLinearColor(0.14f, 0.14f, 0.18f, 1.f), 30, 90, 340, 340);
    for (int32 I = 0; I < Parcels.Num(); ++I)
    {
        if ((Mask & (1 << I)) != 0) continue;
        Block(Parcels[I], 12, FLinearColor::Yellow);
        DrawText(FString::Chr(static_cast<TCHAR>('A' + I)), FLinearColor::White,
            50.f + static_cast<float>(Parcels[I].X) * 80.f,
            90.f + (4.f - static_cast<float>(Parcels[I].Y)) * 80.f);
    }
    Block(Position, 16, FLinearColor(0, 1, 1, 1));
}
```

Biên dịch C++ bằng toolchain phù hợp bản engine đã chốt. Tạo GameMode riêng cho map thử; đặt **HUD Class** thành `ParityHUD`, **Default Pawn Class** thành `None` để không có nhân vật mặc định đọc WASD cùng lúc. Gán GameMode đó trong World Settings của map và lưu. Chọn map làm map khởi động/game map của bản xuất, chạy **Play** chứ không chỉ Simulate. Nhấp vào viewport để bàn phím đi vào cửa sổ chơi; mở Output Log để xem T.

`AHUD` là một Actor do GameMode/controller sử dụng, không phải object thường kéo thẳng vào level; xem [API AHUD của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AHUD?application_version=5.5). Nếu log không xuất hiện, kiểm tra đúng GameMode và HUD Class được khởi tạo trước khi sửa toán di chuyển. Nếu dùng cấu hình riêng cho nhiều map, kiểm tra override của map đang chạy.

Trong mẫu, `(u,v)` chỉ là tọa độ logic vẽ lên Canvas. Không nhân tất cả giá trị lên `100` chỉ vì Unreal thường sử dụng centimet trong thế giới 3D. Nếu chuyển sang Actor/mesh thế giới, lúc đó mới viết adapter đơn vị rõ ràng và giữ oracle ở đơn vị logic.

### 4.4. Năm lựa chọn thiết kế cần đọc cùng mã

1. **Đầu vào, luật và vẽ có ranh giới.** `Advance` không đọc bàn phím hay gọi API vẽ. Có thể chạy trace mà không mô phỏng thao tác ngón tay.
2. **Một nguồn điểm.** Vòng xét ID vừa đặt bit vừa tăng điểm. Ẩn hình chỉ trình bày trạng thái ấy; xóa hình trước rồi mới hy vọng callback hoàn thành sẽ rất khó phát hiện cấp trùng.
3. **Độ lớn ý định được chặn trước khi di chuyển.** Hướng `(1,1)` không cho vận tốc dài hơn hướng `(1,0)`. Không dùng tốc độ khác nhau để làm ba video trông giống nhau.
4. **Thời gian được chặn ở adapter, được kiểm tra ở luật.** Mẫu chạy tay dùng tối đa `0.05` giây mỗi callback. Khoảng ngắt dài không được bù bằng một bước lớn; đây là chính sách bỏ thời gian ngoài giới hạn, không phải một fixed timestep có catch-up. Trace dùng `0.02` cố định nên không dựa vào FPS của máy thử.
5. **Phạm vi đồ họa được giữ cố ý thấp.** UI vẽ trực tiếp giúp tạo cùng trải nghiệm tối thiểu mà không cần tài nguyên ngoài. Không dùng kết quả này để so khả năng dựng cảnh hoặc đường làm game được khuyến nghị của engine.

Trường hợp biên cần lưu ý: khi đi hết bảng, vị trí bị clamp nhưng game vẫn xét vật phẩm; ở đây không có vật phẩm tại vị trí spawn. Khi đã xong, `Advance` bỏ qua cả đầu vào sai và đúng, không tạo sự kiện nào nữa. R khôi phục ván trước rồi người chơi mới có thể di chuyển; không giữ mask cũ.

## 5. Oracle chạy được và bộ ca nghiệm thu chung

Đoạn Node dưới đây là **chuẩn tham chiếu thực thi của đặc tả**, không phải bộ mô phỏng engine. Lưu thành `parity-oracle.mjs`, chạy `node parity-oracle.mjs`. Nó không mở editor, đọc file dự án, tạo bản xuất hay đo hiệu năng engine.

```javascript
// parity-oracle.mjs
import assert from 'node:assert/strict';

export const PARCELS = Object.freeze([[2, 0], [2, 2], [0, 2]]);
export function reset() {
  return { u: 0, v: 0, mask: 0, score: 0, done: false };
}
const clamp = x => Math.max(0, Math.min(4, x));

export function step(before, x, y, dt) {
  if (before.done || ![x, y, dt].every(Number.isFinite) ||
      Math.abs(x) > 1 || Math.abs(y) > 1 ||
      dt <= 0 || dt > 0.05) return { ...before };
  const length = Math.hypot(x, y);
  if (length > 1) { x /= length; y /= length; }
  const after = { ...before,
    u: clamp(before.u + x * 2 * dt),
    v: clamp(before.v + y * 2 * dt)
  };
  for (let i = 0; i < PARCELS.length; i++) {
    const bit = 1 << i;
    const [u, v] = PARCELS[i];
    if ((after.mask & bit) === 0 &&
        (after.u - u) ** 2 + (after.v - v) ** 2 <= 0.090001) {
      after.mask |= bit;
      after.score += 10;
    }
  }
  after.done = after.mask === 7;
  return after;
}

export function invariant(s) {
  assert.ok(Number.isFinite(s.u) && s.u >= 0 && s.u <= 4);
  assert.ok(Number.isFinite(s.v) && s.v >= 0 && s.v <= 4);
  assert.ok(Number.isInteger(s.mask) && s.mask >= 0 && s.mask <= 7);
  const count = [1, 2, 4].filter(bit => (s.mask & bit) !== 0).length;
  assert.equal(s.score, count * 10);
  assert.equal(s.done, s.mask === 7);
}
export function advanceMany(s, x, y, n, dt = 0.02) {
  for (let i = 0; i < n; i++) {
    s = step(s, x, y, dt);
    invariant(s);
  }
  return s;
}
const near = (a, b) => assert.ok(Math.abs(a - b) <= 0.0001, `${a} != ${b}`);
let checks = 0;
function check(name, fn) { fn(); checks++; console.log(`PASS ${name}`); }

check('reset', () => {
  assert.deepEqual(reset(), { u: 0, v: 0, mask: 0, score: 0, done: false });
});
check('zero input and invalid data', () => {
  const s = reset();
  assert.deepEqual(step(s, 0, 0, 0.02), s);
  for (const args of [[1, 0, 0], [1, 0, -1], [1, 0, 0.051],
                      [NaN, 0, 0.02], [0, Infinity, 0.02], [1, 0, NaN],
                      [2, 0, 0.02], [0, -2, 0.02]])
    assert.deepEqual(step(s, ...args), s);
});
check('diagonal is not faster', () => {
  const axis = advanceMany(reset(), 1, 0, 25);
  const diagonal = advanceMany(reset(), 1, 1, 25);
  near(Math.hypot(axis.u, axis.v), 1);
  near(Math.hypot(diagonal.u, diagonal.v), 1);
});
check('negative bound and positive bound', () => {
  assert.deepEqual(advanceMany(reset(), -1, -1, 100), reset());
  const s = advanceMany(reset(), 1, 0, 200);
  near(s.u, 4); near(s.v, 0);
  assert.equal(s.score, 10);
});
check('one ID cannot pay twice', () => {
  const s = advanceMany(reset(), 1, 0, 50);
  assert.equal(s.mask, 1);
  assert.equal(s.score, 10);
  assert.deepEqual(advanceMany(s, 0, 0, 300), s);
});
check('points clearly inside and outside pickup threshold', () => {
  const exact = { ...reset(), u: 2 - Math.sqrt(0.090001) };
  const s = step(exact, 0, 0, 0.02);
  // Check a representably inside point, not roundoff from constructing sqrt.
  const inside = step({ ...reset(), u: exact.u + 0.00001 }, 0, 0, 0.02);
  const outside = step({ ...reset(), u: exact.u - 0.00001 }, 0, 0, 0.02);
  assert.ok(s.score === 0 || s.score === 10);
  assert.equal(inside.score, 10);
  assert.equal(outside.score, 0);
});
check('golden trace and freeze', () => {
  let s = reset();
  const snapshots = [];
  for (const [x, y] of [[1, 0], [0, 1], [-1, 0]]) {
    s = advanceMany(s, x, y, 50);
    snapshots.push(s);
  }
  near(snapshots[0].u, 2); near(snapshots[0].v, 0);
  assert.equal(snapshots[0].mask, 1);
  near(snapshots[1].u, 2); near(snapshots[1].v, 2);
  assert.equal(snapshots[1].mask, 3);
  near(s.u, 0.28); near(s.v, 2);
  assert.equal(s.mask, 7); assert.equal(s.score, 30); assert.equal(s.done, true);
  assert.deepEqual(advanceMany(s, 1, -1, 100), s);
  console.log(JSON.stringify({ experiment: 'PARCEL-01', snapshots }, null, 2));
});
console.log(`ORACLE PASS: ${checks} groups`);
```

Ca sát biên sử dụng điểm **nằm rõ ở trong/ngoài** thay vì coi kết quả tạo từ `sqrt` là một số thực toán học biểu diễn chính xác. Điều kiện `<=` vẫn là điều kiện luật. Khi port sang kiểu số khác, lưu giá trị đầu vào thực và ngưỡng thực để giải thích trường hợp chỉ lệch do biểu diễn. Không biến một kiểm tra có khoảng dung sai thành quyền tăng điểm nhiều lần.

### 5.1. Ma trận kiểm tra trên mỗi engine

| Mã | Thao tác | Điều kiện đạt | Chứng cứ cần giữ |
| --- | --- | --- | --- |
| F01 | Mở đúng scene/map | Điểm 0, ba ID hiện diện, người chơi tại góc bắt đầu | Ảnh + log cấu hình |
| F02 | Giữ D và mũi tên phải cùng lúc | Không nhanh hơn chỉ giữ D | Trace tọa độ trong cùng thời gian hợp lệ |
| F03 | Giữ A+D | Thành phần ngang bằng 0 | Snapshot/trực quan |
| F04 | Đi chéo từ reset trong 0.5 giây hợp lệ | Quãng đường gần 1, không phải khoảng 1.414 | Log luật với chuỗi thời gian đã chốt |
| F05 | Nhấn T | Ba snapshot khớp mục 2.3 | Log có nhãn stage 1–3 |
| F06 | Đứng trên vùng A nhiều frame | Chỉ 10 điểm từ A | Mask và điểm trước/sau |
| F07 | Nhận C là vật cuối rồi tiếp tục giữ phím | 30 điểm, dừng ở thời điểm hoàn tất | Snapshot sau nhận và sau 100 bước |
| F08 | R sau hoàn tất | 0 điểm, mask0, ba ID trở lại, vị trí reset | Ảnh + trace reset |
| F09 | Đi ra biên khi chưa xong | Không vượt khoảng [0,4] | Giá trị tọa độ |
| I01 | Mất rồi lấy lại focus | Không có bước nhảy bằng toàn bộ thời gian vắng mặt | Video và log delta/adapter |
| P01 | Xuất, đóng editor, mở bản xuất | Chơi tay, T, R đều hoạt động | Tệp build/phiếu cấu hình/log bản chạy |

F04 không nên đo bằng người cầm đồng hồ trong khi keyboard polling và scheduler tự chọn thời điểm. Hãy gọi cùng chuỗi `Advance` hoặc dùng harness đã ghi thời gian; thao tác tay chỉ kiểm tra tích hợp. Bản xuất cần chạy lại bộ nhỏ đại diện, không được kế thừa PASS của editor một cách tự động.

Trong I01, mỗi nền tảng có thể dùng chính sách focus riêng. Các mẫu Unity/Godot bỏ cập nhật khi cửa sổ không có focus; Unreal phụ thuộc đường nhận input và cấu hình cửa sổ/PIE. Điểm cần nghiệm thu ở đây là không đưa khoảng vắng mặt thành một `dt` rất lớn: adapter đã chặn trên `0.05`. Đây chưa phải triển khai pause/resume sản phẩm; muốn bắt buộc dừng đồng hồ và không đọc phím ở nền thì phải thêm hợp đồng focus giống nhau và đo lại.

## 6. Đo công sức mà không tạo một bảng điểm gây hiểu nhầm

### 6.1. Ghi các loại thời gian riêng

Không gọi tổng thời gian từ “Download” tới “Play” là thời gian lập trình:

| Loại | Bắt đầu/kết thúc đề xuất | Ghi kèm |
| --- | --- | --- |
| Chuẩn bị | Tải/cài/xác nhận engine và SDK tới khi tạo được project | Dung lượng tải, cache, quyền admin, SDK thiếu |
| Làm quen | Đọc hướng dẫn trước khi áp dụng yêu cầu | Kinh nghiệm người làm, tài liệu, template |
| Hiện thực | Project baseline tới F01–F09 đạt | Mã tái sử dụng, trợ giúp ngoài, lỗi |
| Vòng thay đổi | Yêu cầu đổi tham số tới bản chạy đã thử lại | Số vòng biên dịch, thời gian chờ và lỗi phát sinh |
| Xuất/chạy | Bắt đầu tạo bản xuất tới P01 đạt | Target, chế độ build, cache, máy chạy |
| Khôi phục | Bản lỗi đã ghi tới khi tái lập bản tốt | Thứ đã được phục hồi và kiểm tra lại |

Đối với người làm chỉ biết một engine, có thể giữ hai cột: **thời gian của đội hiện tại** và **phần việc chưa biết tách khỏi engine**. Không cần loại kinh nghiệm khỏi quyết định thực tế; đội ngũ chính là một ràng buộc dự án. Chỉ không gọi kết quả ấy là năng suất khách quan của mọi người dùng engine đó.

Không xóa thất bại khỏi thống kê bằng cách chỉ giữ lần làm lại tốt nhất. Có thể báo cả lần đầu và lần lặp sau làm quen, nhưng phải giữ tên và điều kiện riêng.

### 6.2. Yêu cầu thay đổi nhỏ, giống nhau

Sau khi bản đầu tiên qua gate, giao cùng một thay đổi:

> Đổi tốc độ từ 2 thành 3, chuyển B từ `(2,2)` sang `(3,2)`, mỗi vật phẩm 15 điểm; sửa hiển thị và nghiệm thu lại. Không đổi số vật phẩm, camera, input hay điều kiện nhận.

Lượt thay đổi này **không còn dùng snapshot `PARCEL-01` cũ**. Tạo mã hợp đồng `PARCEL-02`, tính lại trace hoặc chọn trace phù hợp. Nếu không thay oracle mà vẫn đòi stage 1 ở `(2,0)` sau 1 giây, sẽ coi một thay đổi đúng là lỗi.

Đo khả năng tìm nơi sửa, tránh giá trị nhân bản và chạy lại kiểm thử. Không chỉ đếm số lần tìm/thay; một biến cấu hình nhất quán có thể tốt hơn ba dòng ngắn được copy sang nhiều chỗ. Không thực hiện thay đổi này trên mã của phần 4 trước khi đã lưu baseline và bằng chứng `PARCEL-01`.

### 6.3. Cổng bắt buộc trước trọng số

Ví dụ mục tiêu giả định của nhóm:

- Cần bản desktop mở ngoài editor trên máy dùng tại buổi học.
- Cần thành viên thứ hai tạo lại bản chơi từ dự án đã bàn giao.
- Cần người thực hiện hiểu đường sửa luật, không chỉ giữ một binary từ template.

Nếu cấu hình chưa qua P01 hoặc chưa tái lập được, trạng thái là **chưa đủ bằng chứng cho điều kiện bắt buộc**. Không cho điểm giao diện đẹp bù cho việc không có bản chạy.

Sau khi đều qua cổng, mới cân các đánh đổi theo dự án: thời gian vòng thay đổi, mức tự chủ của nhóm, độ khó chẩn đoán và khả năng nối tới tính năng kế tiếp. Trọng số là lựa chọn của nhóm, không phải con số tự sinh từ số lượng API.

Ví dụ **hồ sơ mô phỏng** để luyện cách ra quyết định, không phải phép đo Unity/Unreal/Godot:

| Cấu hình mô phỏng | F01–F09 | P01 | Tái tạo bởi người thứ hai | Bằng chứng còn thiếu |
| --- | --- | --- | --- | --- |
| U: Unity/C#/IMGUI | Đạt | Đạt | Đạt | Chưa thử luồng asset/scene thực tế |
| R: Unreal/C++/HUD | Đạt | Chưa chạy | Chưa chạy | Đang thiếu toolchain trên máy thứ hai |
| G: Godot/GDScript/Control | Đạt | Đạt | Đạt | Chưa thử target khác desktop |

Kết luận hợp lệ từ bảng giả định này là: **U và G đủ điều kiện đi tiếp trong phạm vi desktop của bài; R cần hoàn tất P01 và tái lập trước khi so tiếp**. Không suy ra R chậm, tệ hoặc không xuất được desktop. Cũng không suy ra G/U đáp ứng multiplayer hoặc đồ họa nặng.

### 6.4. Dừng phép thử đúng chỗ

Một phép thử engine có thể trở thành dự án không bao giờ xong nếu liên tục thêm đổ bóng, controller, asset hoặc UI. Ghi trước giới hạn công việc và tiêu chí chuyển vòng. Khi một engine cần thêm điều tra, giữ một danh sách câu hỏi có bằng chứng cụ thể, chẳng hạn “bản xuất không tạo HUD do map dùng GameMode khác”. Tránh ghi “Unreal khó” vì không ai biết bước kiểm chứng tiếp theo là gì.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả đối với kết luận | Cách sửa |
| --- | --- | --- |
| Dùng template controller có vật lý ở một bản, dịch tọa độ ở bản khác | Đang đo cả gia tốc, va chạm và asset có sẵn | Khóa baseline hoặc tách một vòng thử controller riêng |
| Nhân tốc độ bằng delta hai lần ở một adapter | Quãng đường phụ thuộc FPS và khác oracle | Quy định `Advance` nhận giây; chỉ nhân `speed * dt` một lần |
| Dùng số callback overlap làm số vật phẩm | Có thể vượt 30 điểm dù chỉ thấy ba hình | ID/mask là nguồn quyền nhận; test đứng lại và nhận lặp |
| Đặt logic trong hàm vẽ | Điểm hoặc chuyển động đổi theo số lần redraw | Di chuyển luật sang callback cập nhật; hàm vẽ chỉ đọc |
| Dùng `Vector2.UP` của API như v dương chung | Godot đi xuống phía logic của trace hoặc bị clamp về 0 | Ghi quy ước riêng cho tầng luật, chỉ đổi dấu ở adapter |
| Chấm PASS vì editor chạy nhưng chưa mở build | Thiếu scene/map/class hoặc SDK bị phát hiện quá muộn | Gate bản xuất độc lập và mở ngoài editor |
| So số dòng của Blueprint với C++ hoặc script | Không đo được học, cấu hình, bảo trì và phần được sinh | Ghi cấu hình, số bước cần hiểu và kết quả một thay đổi giống nhau |
| Coi tự động hóa oracle là đã kiểm thử ba engine | Bỏ sót lỗi biên dịch, focus, UI, GameMode và export | Giữ nhãn “oracle đã chạy” riêng với “engine native đã chạy” |

Không nên bắt đầu bằng tối ưu renderer hoặc profiler của một bảng có ba vật phẩm rồi gọi đó là benchmark engine. Đây là bài kiểm tra một đường làm việc nhỏ; số object, nội dung và khối lượng tính toán chưa đại diện cho dự án lớn.

## Bài thực hành

### Bài 1. Tìm điểm không còn cùng hợp đồng

Ba nhóm gửi báo cáo:

- U dùng tốc độ 2 và cộng 10 theo mask; chỉ có log stage 1 và stage 2.
- R dùng tốc độ 2 nhưng không chuẩn hóa hướng chéo; đã xuất binary mở được.
- G đúng trace ba stage nhưng phím R chỉ đặt điểm về 0, không khôi phục mask.

Với mỗi bản, nêu một ca tối thiểu cần chạy hoặc một sửa đổi bắt buộc trước khi công nhận F01–F09. Có được chọn R chỉ vì là bản duy nhất có binary không? Giải thích theo các tầng nghiệm thu.

### Bài 2. Lập kế hoạch đổi yêu cầu

Baseline đã qua `PARCEL-01`. Nhóm muốn tốc độ 3, B ở `(3,2)`, mỗi ID 15 điểm theo mục 6.2. Hãy liệt kê các giá trị phải thay, các kỳ vọng không còn dùng được và ít nhất ba bất biến vẫn giữ. Nêu cách tránh đánh giá sai khi một bản dùng tốc độ mới mà bộ trace vẫn dùng kỳ vọng cũ.

### Bài 3. Đọc hồ sơ công sức

Dữ liệu sau là **giả định của một người thử**, không phải kết quả thực của các engine:

| Cấu hình | Chuẩn bị | Làm quen | Hiện thực tới F01–F09 | Xuất tới P01 | Vòng thay đổi |
| --- | ---: | ---: | ---: | ---: | ---: |
| U | 40 phút | 15 phút | 50 phút | 12 phút | 9 phút |
| R | 25 phút | 70 phút | 65 phút | Chưa đạt | Chưa đo |
| G | 15 phút | 30 phút | 45 phút | 8 phút | 11 phút |

Người này đã làm C# trước đó nhưng chưa dùng GDScript hoặc C++. Buổi học cần có binary trên máy đích trong hôm nay; tuần sau mới đánh giá controller 3D. Viết một quyết định tạm thời, chỉ ra hai điều bảng chưa chứng minh, và một câu hỏi cụ thể để tiếp tục điều tra cấu hình R.

### Bài 4. Đối chiếu cùng thời gian đồng hồ nhưng khác thời gian mô phỏng

Một nhóm gửi ba log **mô phỏng để luyện đọc bằng chứng**, không phải số đo engine thật. Mỗi ca bắt đầu từ reset của `PARCEL-01`, giữ hướng phải `(1,0)` xuyên suốt và dùng đúng adapter `dt = min(delta, 0.05)` trước khi gọi luật. Không mất focus, không nhấn R/T trong ca và không có thời gian chờ ngoài các callback đã liệt kê.

| Log | Số callback | `delta` của mỗi callback | Tổng thời gian đồng hồ được ghi |
| --- | ---: | ---: | ---: |
| U | 50 | 0.02 giây | 1 giây |
| G | 25 | 0.04 giây | 1 giây |
| R | 5 | 0.20 giây | 1 giây |

1. Tính tổng thời gian thực sự đưa vào luật, vị trí cuối, mask, điểm và `done` của từng log. Chỉ ra vì sao U và G phải gần nhau còn R không bắt buộc ở cùng vị trí.
2. Một người đổi riêng adapter R để gọi thẳng `Advance(1,0,0.20)` ở mỗi callback, giữ nguyên kiểm tra miền thời gian trong luật. Tính vị trí cuối của bản đổi và phân biệt nguyên nhân với trường hợp clamp.
3. Viết quyết định nghiệm thu: có thể kết luận R có tốc độ gameplay thấp hơn hay engine kém hơn không? Nêu cách chạy lại một trace có thể so sánh và hai dấu vết thời gian tối thiểu cần lưu.
4. Đề xuất ba ca hồi quy để việc sửa lịch cập nhật không phá các bất biến của `PARCEL-01`; nêu kết quả phải kiểm tra, không chỉ ghi tên ca.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** U cần stage 3 và ca khóa sau hoàn tất; hai stage không đủ chứng minh quyền nhận C và dừng chuyển động. R phải chuẩn hóa hướng chéo rồi chạy lại F04 và trace; P01 không bù cho sai luật. G phải reset vị trí, mask, điểm và done, sau đó chạy F08 cùng F05 lại. Chưa bản nào được công nhận qua toàn bộ F01–F09 từ chứng cứ đang có. Có thể ưu tiên sửa bản có con đường binary sẵn nếu mục tiêu gấp, nhưng phải sửa/nghiệm thu lại chứ không đổi định nghĩa PASS.

**Bài 2.** Tốc độ, vị trí B, điểm mỗi ID, điểm tối đa 45 và câu chữ UI cần nhất quán. Trace ba chặng 50 bước dùng tốc độ mới không còn có cùng vị trí/điểm theo stage; cần lập `PARCEL-02`, tính lại đường đi hoặc thay độ dài chặng. Các bất biến còn giữ: một ID trả một lần; vị trí trong bảng; tổng điểm khớp số ID nhân 15; done khi đủ ba ID; reset hoàn toàn; không di chuyển sau done. Lưu baseline riêng, ghi version hợp đồng trong log và chạy oracle mới trước khi đối chiếu bản engine. Không điều chỉnh tốc độ ngược lại để ép nó trông giống trace cũ.

**Bài 3.** U và G có P01 theo giả định nên đủ điều kiện cho vòng chọn desktop hôm nay; R chưa đủ cổng bản xuất. Tổng tới P01 của U là 117 phút; của G là 98 phút. Có thể chọn G tạm thời nếu các bằng chứng khác đều đủ và ngân sách hôm nay quan trọng; cũng có thể chọn U nếu năng lực bảo trì C# của nhóm là ưu tiên đã nêu. Bảng không chứng minh hiệu năng runtime, chất lượng controller 3D hay năng suất của một đội khác. Chi phí làm quen cũng không phải đặc tính cố định của engine. Câu hỏi điều tra R nên cụ thể, ví dụ: “Bản build thất bại ở biên dịch C++ do SDK nào, hay đã mở được nhưng map không khởi tạo đúng HUD?” Sau đó thu log tương ứng. Không tự thay ô “Chưa đạt” bằng một số phút để tính tổng hoặc xếp hạng.

**Bài 4.** Đối chiếu theo thời gian được luật chấp nhận, không chỉ theo thời gian đồng hồ:

| Log | Thời gian đưa vào luật | Vị trí cuối gần đúng | Mask | Điểm | `done` |
| --- | ---: | --- | ---: | ---: | --- |
| U | `50 × 0.02 = 1` giây | `(2,0)` | 1 | 10 | false |
| G | `25 × 0.04 = 1` giây | `(2,0)` | 1 | 10 | false |
| R có clamp | `5 × 0.05 = 0.25` giây | `(0.5,0)` | 0 | 0 | false |
| R gọi thẳng 0.20 | 0 giây được chấp nhận | `(0,0)` | 0 | 0 | false |

U và G tích lũy cùng một giây di chuyển với tốc độ 2; việc nhận A trước cuối chặng không dừng ván vì vẫn còn B và C. R có clamp chủ động bỏ `5 × (0.20 − 0.05) = 0.75` giây ngoài giới hạn. Bản gọi thẳng 0.20 bị luật từ chối cả năm lần vì mỗi `dt > 0.05`, không phải vì tốc độ đã đổi. Hai đường xử lý tạo hai kết quả khác nhau, dù đều không chạy bù thời gian đã mất.

Chưa thể kết luận tốc độ luật của R thấp hơn: hệ số tốc độ vẫn là 2. Cũng chưa thể quy số callback ít cho bản chất engine, vì log giả định không chứng minh nguyên nhân, máy, tải, cấu hình hay trạng thái bản xuất. Cả ba cần chạy lại cùng chuỗi chuẩn ba chặng, mỗi chặng 50 lời gọi `Advance` với `dt=0.02`, rồi đối chiếu snapshot ở mục 2.3. Đồng thời giữ ít nhất `delta` nhận từ callback và `dt` đã gửi/được luật chấp nhận, kèm số callback hoặc tổng tích lũy và mã hợp đồng. Nếu muốn hỗ trợ hitch bằng fixed timestep/catch-up, hãy mở hợp đồng mới với cùng ngân sách bù cho cả ba bản; không thay riêng một adapter rồi dùng nó để xếp hạng `PARCEL-01`.

Ba ca hồi quy phù hợp:

- Từ reset đi chéo `(1,1)` trong 25 bước `0.02`: độ dời dài gần 1, không phải gần 1.414; tọa độ mỗi trục gần `0.70710678`, chưa nhận ID nào.
- Chạy đủ trace ba chặng rồi gửi thêm 100 bước hợp lệ: vị trí vẫn gần `(0.28,2)`, mask 7, điểm 30 và `done=true`; lịch mới không được xử lý tiếp phần di chuyển sau hoàn tất.
- Sau trace nhấn R rồi đứng yên một bước hợp lệ: vị trí `(0,0)`, mask 0, điểm 0, `done=false` và ba ID có thể nhận lại; reset không được chỉ xóa dòng điểm hiển thị.


</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bản có ba vật phẩm và 30 điểm vẫn có thể không tương đương với `PARCEL-01`?
2. Vì sao cần giữ `Advance` độc lập với callback vẽ, kể cả nguyên mẫu chỉ có một script?
3. Khi đối chiếu trace, tại sao tọa độ có dung sai nhưng mask và quyền nhận không được so “gần đúng”?
4. Oracle Node PASS chứng minh điều gì, và còn thiếu những lớp bằng chứng nào trước khi nói một bản engine đã nghiệm thu?
5. Giảm `delta` xuống tối đa 0.05 có tương đương với mô phỏng bù toàn bộ thời gian đã qua không? Vì sao?
6. Một adapter được thay backend input nhưng giữ luật và hình như cũ: cần lưu và thử lại những gì trước khi so công sức với baseline?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Tổng cuối không mô tả thứ tự, nguồn quyền nhận và thời điểm dừng. Bản cộng theo overlap có thể cấp trùng; bản nhận đủ vẫn di chuyển có thể kết thúc ở vị trí khác. Cần kiểm tra ID, trace trung gian, freeze và reset chứ không chỉ tổng 30.
2. Callback vẽ có thể được gọi theo lịch khác cập nhật, thậm chí nhiều lần trong một frame. Nếu nó sửa luật, số lần redraw trở thành chi phí hoặc quyền nhận. Hàm vẽ chỉ đọc; `Advance` nhận đầu vào và thời gian tường minh nên kiểm tra được không cần thao tác tay.
3. Các runtime và kiểu số có thể lệch nhỏ ở phép cộng hoặc chuẩn hóa nên tọa độ được đối chiếu theo dung sai đã chốt. Mask là tập quyền nhận rời rạc: khác một bit là khác vật phẩm đã cấp, không phải sai số có thể bỏ qua. Điểm và `done` cũng phải khớp chính xác với tập ấy.
4. Nó chứng minh chương trình tham chiếu vượt các assertion đã chạy trong môi trường Node đó. Nó không chứng minh adapter C#/C++/GDScript đã biên dịch, input/focus/vẽ đúng, map/scene/GameMode đúng hoặc bản xuất mở được. Giữ kết quả luật tham chiếu, engine native và artifact độc lập.
5. Không. Clamp chỉ đưa tối đa 0.05 vào một lần cập nhật; phần lớn hơn bị bỏ, không được tự chia thành nhiều bước. Fixed timestep có catch-up cần accumulator, chính sách giới hạn bù và kiểm tra riêng. Không suy chuyển động bất biến theo thời gian đồng hồ khi các callback liên tục vượt ngưỡng clamp.
6. Ghi backend, action/binding, phiên bản cấu hình, phương thức polling/event và phạm vi tái sử dụng. Thử lại hai phím cùng hướng, hai hướng đối nhau, đường chéo, R/T, mất focus và trace; sau đó thử bản xuất. Giữ thời gian tích hợp backend riêng với thời gian sửa luật để kết luận công sức có ngữ cảnh.

</details>

## Checklist nghiệm thu phép so sánh engine

- [ ] Đặt tên hợp đồng và khóa đủ vị trí, tốc độ, ngưỡng nhận, thứ tự xử lý, điểm và điều kiện kết thúc.
- [ ] Ghi chính xác engine build, ngôn ngữ/toolchain, backend input, template, target và người thực hiện của từng bản.
- [ ] Lưu ba snapshot chuẩn, dùng dung sai tọa độ 0.0001 và so chính xác mask, điểm, `done`.
- [ ] Kiểm tra hai nút cùng hướng, hai hướng đối nhau và đường chéo không làm sai độ lớn ý định.
- [ ] Ghi riêng `delta` callback, `dt` đưa vào luật và chính sách xử lý hitch/focus; không gọi clamp là catch-up.
- [ ] Đứng trong vùng nhận nhiều bước không cấp lại ID, và sau `done` không còn di chuyển hoặc tăng điểm.
- [ ] Nhấn R khôi phục cả vị trí, mask, điểm, trạng thái hoàn tất và sự hiện diện của cả ba ID.
- [ ] Giữ vẽ chỉ đọc trạng thái; thử redraw không gọi luật hoặc tự tạo quyền nhận.
- [ ] Mở artifact ngoài editor trên đúng máy đích, chạy lại chơi tay, T và R, lưu log cấu hình cùng kết quả bản xuất.
- [ ] Tách thời gian chuẩn bị, làm quen, hiện thực, thay đổi và xuất; ô chưa đo giữ là chưa đo, không tự điền 0.
- [ ] Chỉ xếp các phương án đã qua cổng bắt buộc; nêu bằng chứng còn thiếu và không mở rộng kết luận sang khả năng chưa thử.

## Ghi nhớ trước khi kết luận về engine

Sản phẩm của bài thử không chỉ là ba cửa sổ có hình vuông. Nó gồm một hợp đồng được đặt tên, ba cấu hình có thể tái lập, trace đủ chứng minh luật, bản xuất đã mở và hồ sơ công sức có nguyên nhân. Cùng kết quả không đòi cùng API, nhưng cùng kết quả phải được kiểm tra trước khi công sức triển khai có ý nghĩa so sánh.

Nguyên mẫu HUD/UI trong bài ưu tiên khả năng đối chiếu. Khi dự án cần scene có vật lý, prefab, Actor/Component hay Node, hãy kế thừa cách viết yêu cầu và nghiệm thu, rồi mở lượt thử đúng tính năng ấy. Đừng dùng một benchmark nhỏ để bỏ qua câu hỏi quan trọng tiếp theo của chính dự án.

## Tài liệu tham khảo

- [Unity 6.0 — Input.GetKey](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Input.GetKey.html): đối chiếu API polling phím thuộc đường Input cổ điển; kiểm tra backend của project trước khi chạy mẫu.
- [Unity 6.0 — MonoBehaviour.OnGUI](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnGUI.html): tra vòng gọi IMGUI; dùng để giữ vẽ tách khỏi cập nhật luật.
- [Godot 4.5 — Custom drawing in 2D](https://docs.godotengine.org/en/4.5/tutorials/2d/custom_drawing_in_2d.html): tra `_draw` và `queue_redraw` của CanvasItem/Control khi tạo bảng không cần asset.
- [Godot 4.5 — Input](https://docs.godotengine.org/en/4.5/classes/class_input.html): đối chiếu phím vật lý, action và cách lấy đầu vào khi thay adapter.
- [Epic Games — AHUD, Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AHUD?application_version=5.5): tra HUD, Canvas và các hàm vẽ chữ/hình của nguyên mẫu.
- [Epic Games — APlayerController, Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5): tra đường nhận phím, controller cục bộ và quyền sở hữu HUD trong cấu hình Unreal.
- [Node.js — Assert](https://nodejs.org/api/assert.html): tra assertion chế độ strict dùng trong oracle; việc oracle PASS không chứng minh bản native của engine đã chạy.
