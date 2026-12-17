# Xây dựng lộ trình học qua các prototype có phạm vi rõ ràng

## 1. Vì sao nên học Unity qua các prototype nhỏ?

Unity là môi trường phát triển và phát hành trò chơi, nơi **Scene** chứa các **GameObject**, **Component** xác định hành vi của chúng, **Prefab** giúp tái sử dụng đối tượng, còn script C# kế thừa **MonoBehaviour** kết nối logic với vòng đời của Unity. Để làm được một trò chơi chạy trên thiết bị đích, người học còn cần nắm vật lý, hình ảnh, âm thanh, tài nguyên, giao diện, quy trình build và đo hiệu năng.

Nếu bắt đầu ngay bằng một trò chơi nhiều màn, hệ thống trang bị, kẻ địch, lưu dữ liệu và cửa hàng, rất khó biết vấn đề đến từ kiến thức nào. **Prototype** (bản thử nghiệm) là một dự án hoặc một nhánh thử nghiệm nhỏ nhằm trả lời **một câu hỏi học tập hoặc kỹ thuật cụ thể** bằng thứ có thể chạy và kiểm chứng được.

Ví dụ:

- “Làm thế nào cho nhân vật di chuyển mượt theo bàn phím?” → prototype điều khiển.
- “Collider và Rigidbody2D tương tác thế nào khi nhặt vật phẩm?” → prototype va chạm và trigger.
- “Người chơi có hiểu mục tiêu, nhận phản hồi và biết khi nào thắng/thua?” → prototype vòng lặp gameplay.
- “Bản build có chạy ổn trên máy đích?” → prototype phát hành và đo hiệu năng.

Ở đây, **phạm vi rõ ràng** nghĩa là mỗi prototype có mục tiêu, danh sách tính năng bắt buộc, những việc chủ động chưa làm, thời lượng dự kiến và điều kiện hoàn thành. Prototype không cần đồ họa đẹp hoặc kiến trúc dùng cho dự án lớn; nó cần **chạy được, đo/quan sát được và giải thích được vì sao hoạt động**.

Sau bài này, bạn có thể: (1) chia một mục tiêu lớn thành các prototype liên tiếp; (2) viết tiêu chí hoàn thành có thể kiểm chứng; (3) chuyển từng kỹ năng Unity thành sản phẩm chạy được; và (4) quyết định khi nào nên dừng, sửa hoặc chuyển sang prototype kế tiếp.

## 2. Xác định đường học và thiết bị đích trước khi mở Unity

Một lộ trình mẫu phù hợp người mới là **game 2D nhìn từ trên xuống (top-down), chơi bằng bàn phím trên máy tính**. Lý do: người học có thể tập trung vào Scene, GameObject, C#, va chạm và vòng lặp trò chơi trước khi phải giải quyết camera 3D, điều khiển góc nhìn hoặc cảm ứng. Đây là **lựa chọn minh họa**, không phải yêu cầu mọi game Unity đều phải là 2D.

Chốt bốn quyết định ban đầu:

| Quyết định | Ví dụ trong lộ trình này | Vì sao cần chốt? |
| --- | --- | --- |
| Nền tảng thử nghiệm | Máy tính, bàn phím WASD | Quyết định cách đọc input, độ phân giải và cách kiểm thử. |
| Hướng hình ảnh/vật lý | 2D, camera trực giao, `Rigidbody2D`/`Collider2D` | Tránh trộn nhầm API vật lý 2D và 3D. |
| Phiên bản Unity | Chọn một phiên bản Unity ổn định, thống nhất cho cả chuỗi | Giảm rủi ro khác API, package và cấu hình build giữa các bài. |
| Tiêu chí chạy được | Có thể Play trong Editor; các mốc cuối xuất được build cho máy đích | Giữ việc “chạy trên thiết bị” trong phạm vi học, không chỉ nhìn trong Editor. |

Tạo một project Unity phù hợp mẫu 2D, cài **Input System** qua Package Manager nếu chọn cách nhập liệu ở ví dụ phần 5, và thiết lập **Active Input Handling** tương thích với Input System trong Player Settings. Những bước giao diện/cấu hình có thể thay đổi theo phiên bản Unity; xác nhận tên menu bằng phiên bản thực tế đang dùng. Chỉ đưa package vào khi prototype cần đến, ghi lại phiên bản package để người khác tái hiện được.

Nếu mục tiêu cuối cùng là game 3D hoặc di động, giữ nguyên nguyên tắc chia phạm vi nhưng đổi dần thành `Rigidbody`/`Collider` 3D, camera phối cảnh, điều khiển cảm ứng và build cho thiết bị tương ứng. **Không trộn `OnTriggerEnter2D` với collider 3D**: đây là hai hệ vật lý riêng.

## 3. Công thức đóng phạm vi cho một prototype

Trước khi viết code, trả lời các câu hỏi sau trong một “phiếu prototype”.

| Mục | Câu hỏi cần trả lời | Ví dụ ngắn |
| --- | --- | --- |
| Câu hỏi trọng tâm | Mình đang kiểm chứng điều gì? | Nhân vật nhặt được vật phẩm khi hai collider chạm nhau không? |
| Đầu vào | Người chơi hoặc hệ thống tác động thế nào? | WASD để di chuyển. |
| Kết quả quan sát | Dấu hiệu nào chứng minh tính năng hoạt động? | Vật phẩm biến mất, điểm tăng đúng một lần. |
| Trong phạm vi | Tối đa vài thành phần bắt buộc là gì? | Một Scene, Player, năm vật phẩm, bộ đếm điểm. |
| Ngoài phạm vi | Chủ động **chưa** làm gì? | Inventory, shop, lưu game, mạng, animation phức tạp. |
| Giới hạn thực hiện | Dừng khi nào để đánh giá? | Ví dụ hai buổi học, mỗi buổi 60–90 phút. |
| Điều kiện hoàn thành | Kiểm thử nào phải qua? | Nhặt năm vật phẩm được năm điểm, không báo lỗi Console. |
| Bằng chứng | Giữ lại gì sau khi làm xong? | Scene/prefab/script, bản ghi kết quả kiểm thử, ảnh hoặc video ngắn. |

Một công thức hữu ích là:

> **Một prototype = một cơ chế chính + một kết quả quan sát được + một giới hạn rõ + một bài kiểm thử tối thiểu.**

Nếu mô tả phải dùng nhiều chữ “và” như “nhân vật chạy **và** bắn **và** có cửa hàng **và** có boss”, hãy tách thành những prototype khác nhau. Chỉ giữ một số tính năng phụ thực sự cần để kiểm chứng cơ chế chính. Tài nguyên tạm (hình vuông, hình tròn, âm thanh mẫu được phép sử dụng) là đủ ở giai đoạn đầu.

**Quy tắc dừng:** khi tiêu chí hoàn thành đã đạt, ghi lại bài học và chuyển mốc. Khi hết giới hạn thời gian mà chưa đạt, thu hẹp tính năng, ghi lỗi còn lại và quyết định học thêm phần nền tảng; đừng lặng lẽ tăng phạm vi để “làm cho thật hoàn chỉnh”.

## 4. Lộ trình gợi ý: từ Scene đầu tiên đến bản build có số liệu

Thời lượng dưới đây chỉ để lập kế hoạch cho người mới đã biết C# cơ bản; điều chỉnh theo kinh nghiệm và thiết bị. Mỗi hàng là **một kết quả học tập độc lập**, không phải cam kết hoàn tất cả game trong vài ngày.

| Mốc | Prototype và thời lượng tham khảo | Kiến thức Unity trọng tâm | Sản phẩm tối thiểu và cửa kiểm thử |
| --- | --- | --- | --- |
| **P0** | **Sân chơi tĩnh** · 2–3 giờ | Editor, Hierarchy, Inspector, Scene, GameObject, Transform, camera, Sprite, lưu Scene | Một Scene hiển thị sân, Player và vật cản; đóng/mở Scene vẫn giữ bố cục. |
| **P1** | **Điều khiển một nhân vật** · 3–5 giờ | MonoBehaviour, `Awake`/`Update`, C#, Input System, biến `[SerializeField]`, `Time.deltaTime` | Di chuyển được bốn hướng, tốc độ có thể chỉnh trong Inspector; không phụ thuộc rõ rệt vào tốc độ khung hình. |
| **P2** | **Nhặt vật phẩm** · 4–7 giờ | `Rigidbody2D`, `Collider2D`, trigger, `FixedUpdate`, Prefab, Instantiate/Destroy, quản lý trạng thái | Năm vật phẩm đặt từ một prefab; mỗi lần chạm, một vật phẩm biến mất và điểm tăng một lần. |
| **P3** | **Vòng lặp chơi trọn vẹn** · 6–10 giờ | UI, trạng thái bắt đầu/chơi/kết thúc, đếm ngược, hình ảnh/âm thanh phản hồi, scene restart | Có mục tiêu thắng/thua, điểm và thời gian dễ nhìn, nút Chơi lại; người khác tự chơi được mà không cần giải thích. |
| **P4** | **Build và đo trên thiết bị đích** · 4–7 giờ | Build Profiles/Build Settings, cấu hình nền tảng, quản lý assets, Profiler, tối ưu cơ bản | Bản build chạy trên máy đích; có bảng đo và một thay đổi được đo lại trước/sau. |

Khi đã đi được P0–P4, có thể rẽ nhánh **P5 (tùy chọn)**: làm một thử nghiệm 3D nhỏ, âm thanh không gian, cảm ứng di động hoặc cơ chế AI đơn giản. P5 nên có câu hỏi và tiêu chí riêng; không “nhét thêm” vào P4 đang dùng để đo hiệu năng.

### P0 — Làm quen cấu trúc Scene và GameObject

Tạo một Scene gồm nền, một nhân vật tượng trưng bằng Sprite đơn giản và vài vật cản. Chỉnh Transform trong Inspector, đặt tên đối tượng có ý nghĩa (`Player`, `Wall`, `PickupSpawnArea`) và lưu Scene. Phân biệt **Scene** là tập hợp trạng thái/bố cục, **GameObject** là đối tượng có thể chứa nhiều **Component**, còn **Prefab** (sẽ dùng từ P2) là mẫu để tái sử dụng các GameObject cùng cấu trúc.

**Ngoài phạm vi:** chuyển Scene, giao diện, vật lý và code điều khiển. **Đạt:** Play hiển thị đúng, thoát Play và mở lại Scene vẫn có bố cục đã lưu. Lưu ý thay đổi thực hiện trong Play Mode thường không được giữ sau khi thoát Play, trừ khi chủ động áp dụng thay đổi theo công cụ/phiên bản.

### P1 — Thử một cơ chế điều khiển duy nhất

Thêm script C# kế thừa `MonoBehaviour`; công khai tốc độ bằng `[SerializeField]` để chỉnh trong Inspector. Thử di chuyển theo bốn hướng bằng một Input Action `Move` kiểu `Vector2`. Lúc chỉ học Transform, có thể dùng cập nhật vị trí với `Time.deltaTime`; khi bước sang tương tác vật lý ở P2, chuyển cách di chuyển sang **Rigidbody2D trong `FixedUpdate`** để vật lý xử lý nhất quán.

**Ngoài phạm vi:** nhặt đồ, animation nhiều trạng thái, nhảy, điều khiển tay cầm và đa nền tảng. **Đạt:** phím nào ra hướng đó, thả phím thì dừng, di chuyển chéo không nhanh hơn trục đơn, chỉnh tốc độ trong Inspector tạo thay đổi quan sát được.

### P2 — Ghép prefab, vật lý và dữ liệu nhỏ

Tạo `Pickup` làm prefab có SpriteRenderer và Collider2D đặt `Is Trigger`. Player có `Rigidbody2D` và Collider2D. Khi hai đối tượng chạm nhau, code xác nhận Player, cộng điểm và hủy vật phẩm. Đặt năm instance từ **cùng một prefab** để thử việc thay đổi prefab ảnh hưởng đến các instance phù hợp.

**Ngoài phạm vi:** lưu điểm qua lần chơi, inventory, random spawn và UI đẹp. **Đạt:** nhặt mỗi vật phẩm đúng một lần, không có vật phẩm nào phải được viết script riêng, điểm hiển thị đúng ít nhất qua Console. Ví dụ thực thi ngắn ở phần 5.

### P3 — Biến cơ chế thành vòng lặp có đầu, giữa và cuối

Đặt mục tiêu “nhặt đủ năm vật phẩm trong 60 giây”. Có màn bắt đầu/giới thiệu ngắn hoặc lời nhắc trong game, hiển thị `Score` và `Time`, thông báo thắng khi nhặt đủ, thua khi hết giờ; nút Chơi lại phải đưa trò chơi về trạng thái đầu. Thêm hiệu ứng hình ảnh hoặc âm thanh ngắn **chỉ khi hỗ trợ người chơi hiểu hành động** (ví dụ: phản hồi khi nhặt thành công).

**Ngoài phạm vi:** menu nhiều tầng, tài khoản, lưu dữ liệu, skin và nhiều màn. **Đạt:** một người chưa thấy mã nguồn có thể tự hiểu cách chơi; sau khi thắng/thua không cộng điểm tiếp; Chơi lại đặt đúng điểm, đồng hồ và vị trí vật phẩm.

### P4 — Kiểm chứng trên máy chạy thật

Xác nhận nền tảng build và cài module hỗ trợ nền tảng trong Unity Hub nếu cần. Build và chạy trên đúng loại thiết bị/OS dự định, kiểm tra tỷ lệ màn hình, input, âm thanh, giao diện, log và các cảnh cần có trong build. Đo hiệu năng bằng **Unity Profiler** trên trường hợp tải điển hình; khi có thể, kết nối Profiler tới bản Development Build trên thiết bị để dữ liệu đại diện hơn cho mục tiêu phát hành.

Ghi **thời điểm đo, thiết bị, cấu hình build, độ phân giải, tình huống thử, FPS hoặc frame time, CPU/GC và bộ nhớ khi có số liệu**. Chọn một vấn đề có bằng chứng (ví dụ tạo và hủy nhiều đối tượng gây cấp phát), thay đổi một biến, đo lại cùng điều kiện. Không suy rằng số FPS trong Editor bằng số FPS ở thiết bị đích; cũng không tuyên bố “đã tối ưu” khi chưa đo trước/sau.

**Ngoài phạm vi:** tối ưu mọi hệ thống, phát hành lên cửa hàng và hỗ trợ mọi đời thiết bị. **Đạt:** có build chạy được, bảng đo có thể lặp lại và ít nhất một nhận xét dựa trên số liệu; nếu hiệu năng chưa đạt mục tiêu tự đặt ra, ghi rõ giới hạn và bước cải thiện tiếp theo.

## 5. Ví dụ thực hành có thể chạy: P2 “Nhặt năm tinh thể”

Ví dụ sau minh họa cách chuyển phạm vi thành Scene, Component và script. Nó dùng **vật lý 2D** và **Input System** (package `com.unity.inputsystem`) với một nhân vật, năm tinh thể. Kết quả được in ra Console để chủ động chưa kéo theo việc thiết kế UI của P3.

### 5.1. Phiếu phạm vi của P2

| Thuộc tính | Quy định |
| --- | --- |
| Câu hỏi | Làm sao tái sử dụng prefab và phát hiện Player nhặt vật phẩm bằng trigger? |
| Trong phạm vi | Một Scene, một Player, năm `Pickup` dùng cùng prefab, di chuyển WASD, cộng 1 điểm mỗi vật phẩm. |
| Ngoài phạm vi | Chọn màn, đếm giờ, animation, âm thanh, lưu điểm, nhiều người chơi. |
| Định nghĩa hoàn thành | Di chuyển được; chạm từng pickup thì biến mất; Console ghi điểm lần lượt 1–5; không có exception. |
| Bằng chứng | Scene, prefab, ba script ngắn, ảnh Console điểm cuối và kết quả kiểm thử. |

### 5.2. Dựng Scene và nhập liệu

1. Tạo `Player` có `SpriteRenderer`, `Collider2D` phù hợp hình và `Rigidbody2D`. Với kiểu chuyển động top-down, đặt **Gravity Scale = 0**, khóa quay trục Z nếu không muốn nhân vật xoay do va chạm. Có thể dùng **Body Type = Dynamic** để hệ vật lý xử lý va chạm với chướng ngại.
2. Tạo Input Actions asset, thêm action tên `Move`, **Action Type = Value**, **Control Type = Vector2**. Gán composite binding `2D Vector` cho WASD; có thể thêm cụm phím mũi tên. Script dưới đây nhận tham chiếu đến action qua `InputActionReference` trong Inspector. Tránh dùng thêm một bộ `PlayerInput` tự quản lý cùng action nếu chưa cần.
3. Tạo `Pickup` với SpriteRenderer và Collider2D bật **Is Trigger**. Kéo đối tượng từ Hierarchy vào thư mục Project để tạo prefab, sau đó đặt năm instance trong Scene; gắn tag `Player` cho nhân vật.
4. Tạo `ScoreManager` rỗng để giữ điểm cho phiên Play hiện tại; dùng Console để quan sát số điểm ở mốc này.

Đặt mỗi `public class` dưới đây trong một file `.cs` **trùng tên lớp**. Ví dụ này cần một phiên bản Unity hỗ trợ Input System và các thành phần `Rigidbody2D`/`Collider2D`; với phiên bản Unity khác, cần kiểm tra API và cấu hình package trước khi sao chép.

**`TopDownMover2D.cs`** — đọc input trong `Update`, áp dụng di chuyển vật lý trong `FixedUpdate`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public class TopDownMover2D : MonoBehaviour
{
    [SerializeField] private InputActionReference moveAction;
    [SerializeField, Min(0f)] private float speed = 4f;

    private Rigidbody2D body;
    private Vector2 input;

    private void Awake() => body = GetComponent<Rigidbody2D>();

    private void OnEnable()
    {
        if (moveAction != null) moveAction.action.Enable();
    }

    private void OnDisable()
    {
        if (moveAction != null) moveAction.action.Disable();
    }

    private void Update()
    {
        input = moveAction != null
            ? Vector2.ClampMagnitude(moveAction.action.ReadValue<Vector2>(), 1f)
            : Vector2.zero;
    }

    private void FixedUpdate()
    {
        body.MovePosition(body.position + input * speed * Time.fixedDeltaTime);
    }
}
```

Để thử: gắn script cho Player, kéo action `Move` vào trường `Move Action`, sau đó nhấn Play. `Update` lấy ý định di chuyển mỗi frame; `FixedUpdate` cập nhật Rigidbody2D theo bước vật lý. Việc chuẩn hóa độ dài vector ngăn chạy chéo nhanh hơn chạy ngang. `MovePosition` phù hợp chuyển động ngắn mỗi bước; vận tốc quá lớn hoặc cấu hình va chạm không phù hợp vẫn có thể gây hiện tượng đi xuyên ở tình huống cực đoan, vì vậy phải thử với tốc độ thực dùng.

**`Pickup2D.cs`** — chỉ xử lý một lần khi có va chạm trigger với Player:

```csharp
using System;
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public class Pickup2D : MonoBehaviour
{
    public static event Action<int> PickedUp;

    [SerializeField, Min(1)] private int points = 1;
    private bool collected;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected || !other.CompareTag("Player")) return;

        collected = true;
        PickedUp?.Invoke(points);
        Destroy(gameObject);
    }
}
```

**`PrototypeScore.cs`** — theo dõi điểm và hủy đăng ký event đúng vòng đời của Component:

```csharp
using UnityEngine;

public class PrototypeScore : MonoBehaviour
{
    private int score;

    private void OnEnable() => Pickup2D.PickedUp += AddPoints;
    private void OnDisable() => Pickup2D.PickedUp -= AddPoints;

    private void AddPoints(int points)
    {
        score += points;
        Debug.Log($"Score: {score}");
    }
}
```

Gắn `Pickup2D` vào **prefab** (không cần gắn riêng từng instance), gắn `PrototypeScore` vào `ScoreManager`. Đảm bảo Collider2D của Pickup bật trigger và Player có cả Collider2D lẫn Rigidbody2D. Mỗi lần đi qua một pickup, sự kiện cộng điểm phát đúng một lần; cờ `collected` bảo vệ trường hợp nhiều callback xảy ra trước khi `Destroy` có hiệu lực cuối frame. Khi áp dụng vào project lớn, có thể thay event tĩnh bằng sự kiện thuộc đối tượng điều phối hoặc cơ chế tín hiệu khác để kiểm soát phiên chơi; cách trên chỉ phục vụ prototype nhỏ.

### 5.3. Kịch bản kiểm thử đủ nhỏ để thực sự chạy

| Thử nghiệm | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Di chuyển | Giữ W/A/S/D và thử hai phím chéo | Player đi đúng hướng, chéo không nhanh hơn hướng đơn. |
| Trigger | Đi vào một tinh thể | Tinh thể biến mất; Console in `Score: 1`. |
| Tái sử dụng prefab | Thu nhặt bốn tinh thể còn lại | Điểm lần lượt là 2, 3, 4, 5; không viết script riêng cho mỗi tinh thể. |
| Không tính nhầm | Đi vào vùng đã nhặt, hoặc va vào tường | Không cộng thêm điểm vì vùng đã trống hoặc vật thể không phải pickup. |
| Cấu hình lỗi có chủ ý | Tạm tắt `Is Trigger` rồi thử lại | Hiểu vì sao `OnTriggerEnter2D` không còn chạy; bật lại để khôi phục. |
| Console | Hoàn tất một lượt chơi | Không có lỗi đỏ; nếu có lỗi, lưu thông báo và truy vết tới GameObject/script. |

Điểm quan trọng của P2 là biết **giải thích đường đi của một sự kiện**: Input Action → `TopDownMover2D` → Rigidbody2D → trigger → `Pickup2D` → event → `PrototypeScore`. Không cần thêm UI điểm nếu đường đi này chưa được kiểm chứng.

## 6. Chuyển giao giữa các prototype mà không làm phình phạm vi

Mỗi prototype cần một ghi chú kết thúc ngắn với bốn phần: **đã chứng minh**, **chưa chứng minh**, **vấn đề gặp phải**, **điều sẽ tái sử dụng**. Ví dụ, P2 chứng minh trigger và prefab hoạt động, nhưng chưa chứng minh người chơi nhận ra mục tiêu; đó là câu hỏi của P3.

Có hai cách tổ chức hợp lý tùy quy mô:

- **Một Unity project, mỗi prototype một Scene và thư mục riêng:** thuận tiện chia sẻ asset và so sánh, nhưng phải tránh Scene mới phụ thuộc ngầm vào GameObject của Scene cũ.
- **Mỗi prototype một project nhỏ:** tách biệt package/cấu hình, dễ thử nhiều lựa chọn kỹ thuật, đổi lại cần ghi chép rõ khi mang kiến thức hoặc code sang project tiếp theo.

Ví dụ cách chia thư mục nếu làm chung một project (minh họa, không phải yêu cầu cố định):

```text
Assets/
  Prototypes/
    P01_Movement/
      Scenes/
      Scripts/
    P02_Pickup/
      Scenes/
      Scripts/
      Prefabs/
      Sprites/
    P03_GameLoop/
      Scenes/
      Scripts/
      UI/
      Audio/
```

Đặt tên Scene, script và prefab theo công dụng; ghi ý định của các serialized field quan trọng. Chỉ chuyển code đã hiểu từ P2 sang P3; khi chuyển, kiểm tra lại prefab reference, action binding, layer collision matrix và scene references. Nếu dùng hệ thống quản lý phiên bản, lưu các mốc có ý nghĩa sau khi từng prototype chạy được và bảo đảm project có thể mở lại.

**Không nên mang nguyên cả hệ thống vào prototype tiếp theo** chỉ vì đã viết xong. Ví dụ, P3 cần số điểm và trạng thái thắng/thua, nhưng chưa nhất thiết cần một framework event tổng quát, object pooling, service locator hoặc hệ thống lưu dữ liệu. Chúng chỉ có lý do xuất hiện khi một prototype riêng chứng minh được nhu cầu.

## 7. Đánh giá tiến độ bằng kỹ năng và bằng chứng

Thay vì đánh giá theo số giờ ngồi trong Editor, hãy dùng các cửa kiểm chứng sau:

| Trục đánh giá | Câu hỏi tự kiểm | Bằng chứng tốt |
| --- | --- | --- |
| Kết quả chạy | Có tái hiện được cơ chế mục tiêu từ trạng thái bắt đầu không? | Một lượt Play/build thành công theo kịch bản đã ghi. |
| Hiểu cấu trúc Unity | Giải thích được vai trò Scene, GameObject, Component và Prefab không? | Chỉ ra đúng đối tượng và Inspector field liên quan. |
| Hiểu dòng thực thi | Biết callback nào làm gì và khi nào được gọi không? | Giải thích `Update`, `FixedUpdate`, trigger và vòng đời event ở ví dụ P2. |
| Khả năng kiểm thử | Có cả đường đúng lẫn tình huống lỗi có kiểm soát không? | Bảng thao tác → kết quả mong đợi → kết quả thực tế. |
| Khả năng vận hành | Có thể mở lại project, build, và đo trên máy đích không? | Build chạy được cùng thông số Profiler/thiết bị. |

Đối với một mốc, có thể tự chấm từng trục **0 = chưa chứng minh, 1 = hoạt động nhưng chưa giải thích/kiểm tra đủ, 2 = làm lại và giải thích được**. Tổng điểm chỉ là công cụ phản tư; **không thay thế** tiêu chí hoàn thành cụ thể đã đặt trước khi thực hiện.

Những lỗi học tập thường gặp và cách thu nhỏ để xử lý:

| Biểu hiện | Nguyên nhân hay gặp | Cách xử lý trong phạm vi prototype |
| --- | --- | --- |
| Script đúng nhưng nhân vật đứng yên | Input Action chưa Enable/gán reference, script chưa gắn vào Player hoặc tốc độ bằng 0 | Xác minh Inspector trước, log giá trị input, rồi mới thử bước chuyển động. |
| Điểm không tăng khi chạm pickup | Dùng nhầm Collider 3D, thiếu Rigidbody2D, `Is Trigger` tắt, tag không khớp | Kiểm tra từng Component và callback với một pickup duy nhất. |
| Tốc độ di chuyển bất thường | Không chuẩn hóa vector chéo, dùng thời gian sai chỗ hoặc xử lý di chuyển ở nhiều script | Giữ một nguồn điều khiển, đo theo cùng khoảng thời gian. |
| Scene chạy trong Editor nhưng build lỗi | Scene không được đưa vào danh sách build, cấu hình input/nền tảng khác, asset tham chiếu thiếu | Kiểm tra cấu hình build, Development Build và log thiết bị trước khi thêm chức năng mới. |
| FPS thấp không rõ lý do | Đo trong Editor, thiếu kịch bản tải cố định, đoán nguyên nhân theo cảm giác | Dùng Profiler, cố định điều kiện đo và thay đổi một yếu tố mỗi lần. |

## 8. Bài luyện tập: thiết kế prototype kế tiếp trong 30 phút

Sau khi chạy P2, hãy **viết phiếu P3 trước khi thêm code** cho trò chơi “Thu thập năm tinh thể trước khi hết 60 giây”. Yêu cầu tối thiểu:

1. Viết một câu mô tả câu hỏi mà P3 cần trả lời (liên quan tới vòng lặp và phản hồi người chơi).
2. Liệt kê tối đa năm tính năng bắt buộc và ít nhất ba tính năng ngoài phạm vi.
3. Xác định rõ điều kiện **thắng**, **thua**, hành vi **Chơi lại**, cùng ba ca kiểm thử.
4. Nêu một chỉ số hoặc quan sát sẽ thu thập khi đưa bản build cho người khác thử (ví dụ họ có biết cần nhặt vật phẩm mà không được giải thích hay không).

**Gợi ý tự đối chiếu:** Một phiếu đạt yêu cầu có tiêu chí kiểm thử quan sát được, chẳng hạn “nhặt đủ năm vật phẩm khi thời gian còn lớn hơn 0 → hiển thị Thắng và dừng đồng hồ”, “đồng hồ về 0 trước khi đủ điểm → hiển thị Thua và khóa nhặt”, “Chơi lại → điểm về 0, thời gian về 60, năm vật phẩm xuất hiện lại”. “Đồ họa đẹp hơn” chưa phải một tiêu chí kiểm thử đủ rõ nếu không nêu cách quan sát hoặc đo.

## 9. Kết quả cần giữ lại sau cả lộ trình

Một chuỗi prototype hiệu quả tạo ra **hồ sơ học tập có thể chạy lại**, gồm: Scene và prefab mẫu; script C# nêu bật mỗi cơ chế; ảnh/video ngắn minh chứng; bảng kiểm thử; cấu hình build; số đo hiệu năng và các quyết định cắt giảm phạm vi. Với hồ sơ đó, bạn có thể chọn cơ chế đủ chắc để phát triển thành game lớn hơn và biết chính xác phần nào còn cần thử nghiệm.

Trọng tâm của lộ trình là đi từ **một câu hỏi rõ → bản thử nhỏ → bằng chứng chạy được → ghi nhận điều học được → câu hỏi tiếp theo**. Đây là nền tảng để tiến xa hơn trong Unity mà vẫn giữ kiểm soát được độ phức tạp của Scene, GameObject, prefab, MonoBehaviour, vật lý, tài nguyên và hiệu năng trên thiết bị đích.
