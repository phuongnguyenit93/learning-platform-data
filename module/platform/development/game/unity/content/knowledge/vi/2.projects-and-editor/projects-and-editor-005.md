# Phân biệt thay đổi trong Edit Mode và Play Mode

Khi phát triển trò chơi bằng Unity, cùng một thao tác kéo GameObject, đổi giá trị trong Inspector hoặc tạo đối tượng mới có thể mang ý nghĩa khác nhau tùy **Editor đang ở Edit Mode hay Play Mode**. Trong **Edit Mode**, bạn thiết kế và lưu nội dung dự án để sử dụng về sau. Trong **Play Mode**, Unity chạy trò chơi ngay trong Editor để kiểm tra hành vi và cho phép thay đổi các giá trị đang được runtime sử dụng. Hầu hết thay đổi đối với **đối tượng trong scene khi Play** chỉ phục vụ phiên thử nghiệm và sẽ mất khi dừng Play.

Việc phân biệt hai chế độ giúp bạn tránh mất công tinh chỉnh nhân vật, camera, prefab hay vật lý rồi phát hiện mọi thứ quay về giá trị cũ. Nó cũng giúp nhận ra trường hợp ngược lại: **một số thay đổi trực tiếp trên asset của dự án có thể vẫn tồn tại sau Play**, dù bạn chỉ định thử tạm.

Sau bài này, bạn có thể:

- Nhận biết trạng thái Edit Mode, Play Mode, Pause và Step trong Unity Editor.
- Dự đoán thay đổi nào của scene, GameObject, component, prefab instance hoặc asset được giữ lại và thay đổi nào sẽ bị hoàn nguyên.
- Dùng Inspector để quan sát trạng thái runtime, đồng thời lưu các điều chỉnh cần thiết về đúng nơi.
- Phân biệt dữ liệu thiết kế với dữ liệu phát sinh khi chạy và thiết kế cách lưu tiến trình trò chơi.
- Thực hiện một thí nghiệm tái hiện và giải thích hiện tượng sau khi nhấn Stop.

## 1. Edit Mode và Play Mode vận hành như thế nào?

| Tiêu chí | Edit Mode | Play Mode |
| --- | --- | --- |
| Mục đích | Xây dựng, cấu hình, tổ chức scene, prefab, GameObject và asset. | Chạy thử logic C#, vật lý, hình ảnh, âm thanh và tương tác người chơi trong Editor. |
| GameObject trong scene | Bạn chỉnh **dữ liệu thiết kế** của scene. | Bạn quan sát và chỉnh **trạng thái đang chạy** của scene. |
| Thời gian trò chơi | Không có vòng lặp gameplay bình thường. | Vòng lặp frame, callback `MonoBehaviour`, vật lý và animation được thực thi. |
| `Transform` bị chỉnh trong Inspector | Thay đổi của scene có thể được lưu để mở lại hoặc đưa vào build. | Thường chỉ áp dụng cho phiên Play hiện tại; thoát Play thì scene trở về trạng thái thiết kế. |
| Đối tượng tạo mới trong Hierarchy | Có thể lưu trong scene. | Đối tượng sinh trong phiên Play thường biến mất khi Stop. |
| Lưu thay đổi | Lưu scene, prefab hoặc asset tương ứng. | Không xem nút Save Scene là cách chuẩn để giữ lại các sửa đổi tạm trên instance đang Play. |
| Cách dùng điển hình | Đặt camera, ánh sáng, prefab, collider, thông số ban đầu. | Kiểm tra chuyển động, thời điểm va chạm, script, tương tác và log. |

Trong giao diện, nút **Play** trên thanh công cụ cho biết Editor đang chạy thử. Khi Play hoạt động, Editor thường thay đổi màu nhấn để bạn dễ nhận biết; màu sắc cụ thể phụ thuộc phiên bản và giao diện. Nút **Pause** tạm dừng mô phỏng, còn **Step** cho runtime tiến thêm một frame khi đang tạm dừng. Pause và Step **vẫn thuộc phiên Play**: chúng không chuyển scene về Edit Mode và không làm thay đổi tạm thời trở nên bền vững.

> Nguyên tắc thực hành: **Edit Mode dùng để định nghĩa trạng thái ban đầu; Play Mode dùng để kiểm chứng trạng thái khi ứng dụng chạy.** Đừng đánh đồng thông số hiển thị trong Inspector ở một frame với dữ liệu đã lưu trong scene trên đĩa.

## 2. Vì sao thay đổi trong Play Mode thường biến mất?

Unity lưu scene và prefab thành **dữ liệu có thể tuần tự hóa (serialized data)**. Dữ liệu thiết kế mô tả các GameObject, component, tham chiếu asset và giá trị khởi tạo. Khi vào Play Mode, Editor dùng những dữ liệu đó để tạo trạng thái có thể thực thi. Từ thời điểm này, script có thể di chuyển đối tượng, điều chỉnh component, tạo hoặc hủy GameObject, thay đổi animation, vận tốc vật lý và nhiều giá trị khác.

Ví dụ, một nhân vật được đặt ở tọa độ `(0, 1, 0)` trong Edit Mode. Khi Play, `Rigidbody` chịu trọng lực làm nhân vật rơi xuống. Đến cuối phiên Play, Inspector có thể cho thấy vị trí `(0, -4, 0)`; đây là kết quả **tại thời điểm mô phỏng**, không phải một thay đổi thiết kế đã được lưu. Khi Stop, scene trở về vị trí ban đầu đã được lưu và Unity thôi chạy mô phỏng.

```mermaid
flowchart TD
    A["Edit Mode: scene/prefab chứa giá trị thiết kế"] --> B["Play: Unity khởi chạy trạng thái runtime"]
    B --> C["Script, vật lý, người thử và Inspector làm đổi trạng thái"]
    C --> D["Pause/Step: kiểm tra tiếp trong cùng phiên Play"]
    D --> C
    C --> E["Stop: kết thúc phiên Play"]
    E --> F["Scene trở về dữ liệu thiết kế trước Play"]
    F --> A
```

Sơ đồ mô tả **thay đổi lên đối tượng của scene** trong hành vi Play Mode thông thường. Asset dùng chung, tệp ghi ra hệ thống, cơ sở dữ liệu hoặc một số thiết lập Editor có vòng đời lưu khác; chúng **không mặc nhiên được hoàn nguyên** theo scene. Đây là ngoại lệ quan trọng sẽ được phân tích ở mục 4.

### Phân biệt ba loại trạng thái

1. **Trạng thái thiết kế (authoring state):** scene, prefab và các asset được tạo để cung cấp giá trị khởi đầu cho trò chơi; muốn dùng cho lần chạy sau cần lưu đúng nội dung vào dự án.
2. **Trạng thái phiên chạy (runtime state):** vị trí sau va chạm, máu còn lại, đối tượng vừa sinh, thời gian đếm ngược hoặc giá trị đang thay đổi bằng script; khi dừng phiên, trạng thái này thông thường kết thúc.
3. **Dữ liệu được lưu bền vững (persistent data):** điểm cao, màn chơi đã mở khóa, tệp save hoặc dữ liệu do chương trình chủ động ghi; chúng tồn tại theo cơ chế lưu trữ riêng, không phụ thuộc việc bạn có nhấn Save Scene hay không.

Để thiết kế tính năng đáng tin cậy, hãy trả lời: *Giá trị này là mặc định của màn chơi, thay đổi trong một trận, hay tiến trình cần lưu giữa nhiều lần mở ứng dụng?* Mỗi câu trả lời dẫn tới cách quản lý khác nhau.

## 3. Những thao tác thường gặp: thay đổi nào được giữ?

Bảng sau giả định bạn đang sửa **một scene đã được lưu**, chạy Play bằng cấu hình thông thường và không có công cụ Editor tùy chỉnh cố tình ghi dữ liệu ngược vào asset.

| Thao tác | Làm trong Edit Mode | Làm trong Play Mode |
| --- | --- | --- |
| Kéo Cube, đổi Position/Rotation/Scale. | Sửa scene; lưu scene để giữ lại. | Có hiệu lực lúc chạy, thường trở về giá trị đã lưu khi Stop. |
| Chỉnh tốc độ trong component script gắn trên đối tượng scene. | Sửa giá trị serialized mặc định của component trong scene. | Chỉ đổi giá trị của instance đang chạy; thường trở về khi Stop. |
| Bật/tắt GameObject hoặc component trong Hierarchy/Inspector. | Sửa trạng thái ban đầu của scene; có thể lưu. | Chỉ ảnh hưởng trạng thái runtime, thường không được giữ. |
| Thêm hoặc xóa GameObject trong scene. | Làm thay đổi cấu trúc scene; lưu để giữ. | Thay đổi scene lúc chạy; các đối tượng thêm/xóa sẽ được hoàn nguyên khi Stop. |
| Gọi `Instantiate()` hoặc `Destroy()` trong script. | Không xảy ra theo vòng lặp gameplay thông thường. | Tạo/hủy đối tượng runtime; bản sao runtime không tự thành prefab hay đối tượng thiết kế. |
| Chỉnh một **prefab instance** đặt trong scene. | Tạo/chỉnh override của instance; có thể lưu scene, hoặc Apply sang prefab asset nếu thật sự muốn dùng chung. | Override tạm của instance thường mất khi Stop. |
| Sửa trực tiếp một **prefab asset, material asset hoặc ScriptableObject asset**. | Thay đổi asset; cần lưu theo cơ chế tương ứng. | **Có thể tác động đến asset thật và tồn tại sau Play**; không được coi là thao tác thử vô hại. |
| Sửa mã `.cs` trong trình soạn thảo. | Thay đổi file mã nguồn và kích hoạt biên dịch lại khi Unity xử lý thay đổi. | Vẫn sửa file mã nguồn thật; việc biên dịch/reload trong Play phụ thuộc cấu hình và phiên bản Editor. |
| Ghi file save hoặc gọi `PlayerPrefs.SetInt()` rồi lưu. | Có thể phát sinh từ công cụ, tùy mã. | Dữ liệu được ghi qua cơ chế lưu trữ; có thể còn sau Stop và lần chạy sau. |

Điểm mấu chốt: **khu vực lưu trữ của giá trị mới quyết định khả năng tồn tại**. Inspector có thể hiển thị cả component của scene lẫn asset dùng chung nên chỉ nhìn thấy ô nhập liệu **không đủ** để kết luận giá trị đó sẽ được hoàn nguyên.

## 4. Scene instance, prefab instance và asset là ba trường hợp khác nhau

### 4.1. GameObject thuộc scene

Ví dụ: `Player` trong scene có `Health.maxHealth = 100`. Trong Edit Mode, đổi `100` thành `150` rồi lưu scene; giá trị khởi tạo cho lần chạy tiếp theo là `150`. Nếu nhấn Play và đổi `maxHealth` thành `200` trên chính component của `Player` trong Inspector, game sẽ sử dụng `200` trong phiên đó, nhưng khi Stop thuộc tính thường trở lại `150`.

Nếu script tăng hoặc giảm trường serialized trong `Update()`, Inspector có thể cập nhật liên tục khi Play. Việc nhìn thấy số thay đổi **không phải** bằng chứng Unity đã ghi số đó vào file scene.

### 4.2. Prefab asset và prefab instance

**Prefab asset** là khuôn mẫu được lưu trong dự án. **Prefab instance** là đối tượng tạo ra từ khuôn mẫu, có thể đặt trong scene hoặc được sinh bằng `Instantiate()` ở runtime.

- Trong **Edit Mode**, đổi một thuộc tính của prefab instance có thể tạo **override** cho instance đó. Lưu scene để lưu override riêng; chỉ dùng **Apply** nếu muốn cập nhật prefab asset và ảnh hưởng những instance sử dụng giá trị kế thừa từ asset.
- Trong **Play Mode**, đổi `Transform` hoặc giá trị component của instance dùng để quan sát hiệu ứng ngay lúc chạy; thay đổi này thông thường biến mất khi Stop.
- Nếu một thao tác hoặc công cụ **sửa trực tiếp prefab asset** trong dự án, đó là thay đổi lên tài nguyên thiết kế và có thể tồn tại sau Play. Hãy kiểm tra đối tượng bạn đang sửa là instance trong Hierarchy hay asset trong Project/Prefab Mode.

Ví dụ: có ba cây được tạo từ `Tree.prefab`. Sửa màu của một component gắn trên **instance** không đồng nghĩa sửa prefab cho cả ba cây. Sửa trực tiếp một **material asset** được cả ba cây tham chiếu có thể làm cả ba cây đổi màu và làm thay đổi tài nguyên dùng chung. Ngược lại, truy cập `Renderer.material` tại runtime có thể tạo bản material riêng cho renderer; phải phân biệt bản sao runtime với asset gốc. Không nên dựa vào hiện tượng hiển thị màu để suy ra file nào đã bị chỉnh.

### 4.3. ScriptableObject và các asset dùng chung

`ScriptableObject` thường chứa cấu hình nhân vật, vũ khí hoặc cấp độ. Khi bạn đặt tham chiếu tới một `ScriptableObject` **asset** trong component, nhiều đối tượng có thể cùng dùng một asset. Nếu script trong Play Mode sửa trực tiếp trường của đối tượng asset đó, giá trị có thể xuất hiện trên asset thật và được giữ lại khi Editor lưu dữ liệu. Vì vậy, `ScriptableObject` asset **không phải** nơi an toàn để lưu máu hiện tại hoặc trạng thái tạm của một trận đấu.

Một cách tách dữ liệu là dùng asset làm **mẫu cấu hình** rồi tạo **bản sao tại runtime**:

```csharp
// SessionConfig.cs
using UnityEngine;

[CreateAssetMenu(menuName = "Game/Session Config")]
public class SessionConfig : ScriptableObject
{
    public int startingLives = 3;
}
```

```csharp
// SessionController.cs
using UnityEngine;

public class SessionController : MonoBehaviour
{
    [SerializeField] private SessionConfig defaultConfig;
    private SessionConfig runtimeConfig;

    private void Awake()
    {
        if (defaultConfig == null)
        {
            Debug.LogError("Chưa gán SessionConfig asset.", this);
            enabled = false;
            return;
        }

        runtimeConfig = Instantiate(defaultConfig);
        runtimeConfig.startingLives -= 1; // Chỉ thay đổi bản sao của phiên chơi.
    }

    private void OnDestroy()
    {
        if (runtimeConfig != null)
        {
            Destroy(runtimeConfig);
        }
    }
}
```

Tạo một `SessionConfig` asset từ menu **Assets → Create → Game → Session Config**, gán vào `Default Config` trên GameObject mang `SessionController`. Khi Play, `runtimeConfig` là bản sao trong bộ nhớ; lệnh trừ một mạng không nhằm chỉnh trực tiếp `defaultConfig`. Trong ứng dụng thực tế, tên `remainingLives` sẽ thích hợp hơn cho biến thể hiện mạng còn lại; ví dụ giữ cấu trúc đơn giản để làm rõ sự khác biệt giữa **asset gốc** và **bản sao runtime**.

## 5. Thực hành có hướng dẫn: điều chỉnh Cube trong hai chế độ

Mục tiêu: trực tiếp quan sát một giá trị `Transform`, một giá trị Inspector của script và một biến được script cập nhật; sau đó dự đoán điều gì xảy ra khi Stop.

**Chuẩn bị:** mở một dự án Unity có scene 3D, Camera nhìn thấy một Cube. Chưa cần build Player hoặc kết nối thiết bị. Nếu đang trong Play Mode, nhấn Stop trước khi bắt đầu.

### Bước 1 — Thiết kế scene trong Edit Mode

1. Tạo Cube, đặt tên `ModeCube`, chọn `Transform → Position = (0, 0, 0)` và `Scale = (1, 1, 1)`.
2. Lưu scene với tên `ModeExperiment`.
3. Tạo file script tên `ModeExperiment.cs` có nội dung bên dưới, gắn vào `ModeCube`.
4. Trong Inspector, đặt `Meters Per Second = 1`, bảo đảm `Distance Traveled = 0`, rồi **lưu scene** khi vẫn đang Edit Mode.

```csharp
using UnityEngine;

public class ModeExperiment : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float metersPerSecond = 1f;

    [SerializeField]
    private float distanceTraveled = 0f;

    private void Update()
    {
        float delta = metersPerSecond * Time.deltaTime;
        transform.Translate(Vector3.right * delta, Space.World);
        distanceTraveled += delta;
    }
}
```

`Update()` chỉ được gọi theo vòng cập nhật runtime thông thường. Vì chuyển động được nhân với `Time.deltaTime`, quãng đường tăng theo thời gian thực thi của trò chơi; đây không phải cơ chế lưu dữ liệu vào scene. Cả hai trường `private` vẫn xuất hiện trên Inspector nhờ `[SerializeField]`.

### Bước 2 — Quan sát trong Play Mode

1. Nhấn **Play**. Theo dõi `ModeCube` dịch chuyển theo trục X, đồng thời xem `Transform.Position.x` và `Distance Traveled` tăng.
2. Trong lúc Play, đổi `Meters Per Second` từ `1` thành `3` trong Inspector. Cube phải di chuyển nhanh hơn trong phần còn lại của phiên thử nghiệm.
3. Nhấn **Pause** để đọc các giá trị hiện tại; có thể nhấn **Step** để thấy chúng tiếp tục thay đổi theo một frame. **Đừng nhấn Save Scene với kỳ vọng lưu các giá trị đang chạy.**
4. Ghi lại ba quan sát: `Position.x` hiện tại, `Meters Per Second = 3` và `Distance Traveled` đang lớn hơn 0.

### Bước 3 — Dừng Play và đối chiếu

Nhấn **Play** lần nữa để **Stop**. Chọn lại `ModeCube` nếu cần. Ở chế độ thiết kế thông thường, các giá trị trở về:

| Thuộc tính | Trước Play | Khi đang Play | Sau Stop (dự kiến) |
| --- | --- | --- | --- |
| `Transform.Position.x` | `0` | Tăng liên tục khi game chạy. | `0` |
| `Meters Per Second` | `1` | Đã đổi thủ công thành `3`. | `1` |
| `Distance Traveled` | `0` | Tăng trong `Update()`. | `0` |

Các con số trong cột giữa phụ thuộc vào thời gian bạn để game chạy. Nếu kết quả không như dự kiến, kiểm tra script đã gắn đúng GameObject, Console có lỗi C# không và bạn có thực sự đang quan sát **instance trong Hierarchy** thay vì một asset riêng trong Project hay không.

### Bước 4 — Thay đổi thực sự cần giữ

Khi Editor đã ở **Edit Mode**, đổi `Meters Per Second` thành `2`, lưu scene, rồi nhấn Play. Lần này giá trị mặc định là `2`; nếu script không đổi tốc độ, Cube di chuyển tương ứng. Sau Stop, `Meters Per Second` vẫn là `2` vì đó là thay đổi đã lưu của scene **trước khi Play**. Sự khác biệt nằm ở **thời điểm và nơi lưu dữ liệu**, không phải ô nhập liệu Inspector trông khác nhau.

**Tiêu chí hoàn thành:** bạn lý giải được vì sao vị trí và quãng đường runtime mất đi sau Stop nhưng một tốc độ được chỉnh ở Edit Mode, lưu scene và sau đó dùng để khởi chạy lại được giữ nguyên.

## 6. Muốn giữ thông số vừa tinh chỉnh trong Play Mode thì làm gì?

Play Mode rất thuận tiện để thử tốc độ, độ cao camera, lực nhảy hay khoảng cách collider vì bạn quan sát được kết quả ngay. Tuy nhiên, **đừng lấy dữ liệu runtime làm nguồn thiết kế chính thức**. Quy trình an toàn:

1. Thử thay đổi trên **instance** trong Play Mode và quan sát tác dụng.
2. Ghi lại các thông số muốn giữ (ví dụ `Jump Force = 7.5`, `Camera Offset.y = 2.2`) ở nơi bạn có thể đối chiếu; có thể dùng thao tác sao chép component của Inspector nếu phiên bản Unity hỗ trợ và bạn hiểu đối tượng đích.
3. Stop Play để quay về Edit Mode.
4. Nhập lại giá trị lên **đúng component trong scene hoặc prefab**; xác định giá trị đó chỉ dành cho một instance hay cần cập nhật prefab asset dùng chung.
5. Lưu scene/prefab/asset phù hợp, rồi Play lại để kiểm chứng.

Ví dụ, khi tinh chỉnh ba chiếc xe cùng dùng `Car.prefab`, nếu tốc độ mới chỉ phù hợp với chiếc xe thử nghiệm, lưu **override trên instance**. Nếu đó là thay đổi chuẩn cho mọi chiếc xe của cùng loại, xem xét cập nhật **prefab asset** sau khi Stop. Việc sửa prefab asset có thể ảnh hưởng nhiều scene, nên cần hiểu những instance nào đang kế thừa giá trị chung.

**Mẹo:** thực hiện các thay đổi thiết kế liên quan trước khi Play, đặt tên scene rõ ràng và lưu lại; sau Stop kiểm tra lại Hierarchy/Inspector. Khi làm việc nhóm, dùng hệ thống quản lý phiên bản để nhìn thấy thay đổi thực sự trên file scene, prefab và asset thay vì chỉ dựa vào hình ảnh trong Game view.

## 7. Trạng thái runtime cần giữ giữa các lần chơi phải được lưu riêng

Một trò chơi phát hành trên máy tính hoặc thiết bị di động cần nhớ điểm cao hoặc màn đã mở khóa. Việc sửa một trường serialized trên `MonoBehaviour` lúc runtime **không tự ghi tiến trình người chơi vào scene**. Một ứng dụng phát hành cũng không có quy trình Stop → Save Scene như trong Editor.

Với một thiết lập nhỏ, Unity cung cấp `PlayerPrefs`:

```csharp
// Lưu ví dụ: màn chơi cao nhất đã mở khóa.
PlayerPrefs.SetInt("unlockedLevel", 3);
PlayerPrefs.Save();

// Lần chạy sau: dùng 1 nếu chưa từng lưu.
int unlockedLevel = PlayerPrefs.GetInt("unlockedLevel", 1);
```

`PlayerPrefs` phù hợp cho một số tùy chọn hoặc giá trị đơn giản; nó không phải kho lưu dữ liệu bảo mật hoặc hệ thống save game phức tạp. Với dữ liệu lớn hơn như vị trí nhân vật, kho vật phẩm, tiến trình nhiệm vụ, bạn có thể tuần tự hóa thành tệp riêng trong `Application.persistentDataPath` và tổ chức cơ chế ghi/đọc có xử lý lỗi. Dữ liệu lưu trữ trên nền tảng đích là một chủ đề khác với **giá trị mặc định của scene/prefab**.

Trường hợp bạn chạy thử Player trên Android hay iOS, quy tắc cơ bản vẫn vậy: trạng thái trong bộ nhớ mất khi ứng dụng kết thúc nếu không được lưu theo cơ chế phù hợp. Save Scene ở Editor không thể thay thế cơ chế lưu trò chơi trong bản phát hành.

## 8. Những trường hợp dễ gây nhầm lẫn trong Editor

### 8.1. Thay đổi material hoặc ScriptableObject asset vẫn còn sau Stop

Một material trong Project có thể được nhiều renderer sử dụng. Nếu bạn sửa **asset gốc** thay vì giá trị runtime trên riêng một renderer, đó có thể là thay đổi bền vững. Tương tự, một `ScriptableObject` asset được nhiều script tham chiếu có thể bị thay đổi bởi code trong Play Mode. Hãy xác định **đối tượng trong Hierarchy**, **prefab asset**, **material asset** và **ScriptableObject asset** trước khi thử sửa thông số. Nếu cần dữ liệu độc lập theo phiên, tạo bản sao runtime và không ghi ngược vào asset thiết kế.

### 8.2. Chỉnh file C# trong khi đang Play

Khi sửa `.cs`, bạn đang thay đổi **mã nguồn trên đĩa**, không chỉ dữ liệu scene. Unity cần biên dịch lại; việc biên dịch ngay, trì hoãn hoặc buộc thoát Play có thể phụ thuộc phiên bản Editor và thiết lập dự án. Nếu logic thay đổi bất ngờ trong lúc thử, hãy kiểm tra trạng thái biên dịch và Console. Sau khi hoàn tất, chạy lại từ trạng thái khởi đầu rõ ràng trước khi kết luận script hoạt động đúng.

### 8.3. Domain Reload, Scene Reload và dữ liệu `static`

Tùy cấu hình **Enter Play Mode Options**, Unity có thể bỏ qua một số thao tác reload để vào Play nhanh hơn. Nếu **Domain Reload** bị tắt, trường `static` và các đăng ký event tĩnh có thể còn trạng thái từ phiên Play trước nếu mã không tự reset. Nếu **Scene Reload** bị tắt, một số giả định về việc khởi tạo lại scene cũng cần được kiểm tra. Điều này khiến hai lần Play liên tiếp có hành vi khác nhau dù các giá trị serialized nhìn có vẻ giống nhau.

Ví dụ về cách đặt lại một biến tĩnh khi khởi tạo runtime:

```csharp
using UnityEngine;

public static class GameSessionState
{
    public static int TotalCoins;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetState()
    {
        TotalCoins = 0;
    }
}
```

Đây chỉ là một cách xử lý trường tĩnh. Nếu bạn đăng ký event tĩnh, cần thiết kế việc hủy đăng ký/reset nhất quán để tránh callback bị gọi nhiều lần. Việc vô hiệu hóa reload là một tối ưu cho vòng lặp làm việc trong Editor, không nên làm thay đổi tính đúng đắn của trò chơi.

### 8.4. Script có thể chạy ngay cả khi chưa Play

Theo mặc định, các callback gameplay như `Update()` trên `MonoBehaviour` thông thường được dùng khi chạy. Nhưng script có thuộc tính `[ExecuteAlways]`, các công cụ tùy chỉnh của Editor và một số callback như `OnValidate()` có thể thực thi trong bối cảnh chỉnh sửa. Chúng có thể cập nhật hoặc làm bẩn dữ liệu scene/asset trong **Edit Mode**. Vì vậy, đừng suy luận “chưa nhấn Play thì chắc chắn không script nào chạy”; hãy đọc mục đích và điều kiện thực thi của script đang dùng.

### 8.5. Pause không phải Stop, Undo không phải hệ thống lưu game

**Pause** giữ phiên Play để quan sát; **Step** tiến thêm một frame. **Stop** kết thúc phiên. Thao tác Undo trong Editor có thể hỗ trợ khôi phục một số chỉnh sửa, nhưng không nên dùng Undo như cách đảm bảo giữ mọi giá trị phát sinh khi Play. Để lưu thông số thiết kế, thay đổi ở đúng đối tượng và chế độ, sau đó lưu scene hoặc asset tương ứng; để lưu tiến trình, dùng hệ thống lưu runtime.

## 9. Xử lý nhanh các hiện tượng thường gặp

| Hiện tượng | Kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Đã kéo vị trí nhân vật rất đẹp nhưng Stop thì quay về chỗ cũ. | Bạn kéo GameObject khi Play hay Edit? | Ghi lại vị trí thử, Stop, đặt lại trong Edit Mode và lưu scene. |
| Đã đổi lực nhảy trong Inspector, lần Play tiếp theo vẫn là giá trị cũ. | Giá trị được đổi trên instance lúc Play? | Tinh chỉnh lại trong Edit Mode, xác định đó là scene override hay prefab asset rồi lưu. |
| Đã tạo vật phẩm bằng `Instantiate()`, vật phẩm biến mất sau Stop. | Đối tượng có được tạo bởi runtime không? | Nếu đó là nội dung thiết kế, tạo prefab/scene ở Edit Mode; nếu là vật phẩm sinh động, việc biến mất sau Stop là bình thường. |
| Sửa màu của một vật, những vật khác cũng đổi màu; sau Stop màu vẫn khác. | Bạn đã sửa material asset dùng chung hay một bản sao runtime? | Kiểm tra tham chiếu material và nơi asset được lưu; dùng asset riêng hoặc bản sao runtime khi cần. |
| Lần Play thứ hai có thêm event hoặc số điểm bất thường. | Có tắt Domain Reload, để sót `static`/event listener? | Khởi tạo lại trạng thái và quản lý đăng ký/hủy event nhất quán. |
| Điểm cao bị mất khi tắt ứng dụng phát hành. | Điểm cao chỉ nằm trong trường của `MonoBehaviour`? | Lưu qua `PlayerPrefs` hoặc một hệ thống save game trước khi kết thúc phiên. |
| Chỉnh scene xong nhưng khi mở lại vẫn là giá trị cũ. | Bạn đã chỉnh trong Edit Mode và lưu **đúng scene** chưa? | Xác định scene hiện hành, lưu, kiểm tra các override của prefab nếu có. |

## 10. Bài tập tự đánh giá

Giả sử scene `Level01` có một `Enemy` đặt tại `(2, 0, 0)`, dùng prefab `Enemy.prefab` và có component `EnemyStats` với `maxHealth = 50`. Một `GameSettings` dạng ScriptableObject asset trong Project có `musicVolume = 0.8`. Bạn đã **lưu scene trong Edit Mode** với các giá trị này.

Hãy tự trả lời trước khi xem lời giải:

1. Trong Play Mode, bạn kéo `Enemy` sang `(6, 0, 0)`, đổi `maxHealth` thành `80` trên instance và Stop. Giá trị nào được kỳ vọng xuất hiện khi Play lại từ đầu?
2. Nếu bạn muốn mọi `Enemy` tạo từ prefab đều có `maxHealth = 80` làm mặc định, bạn nên sửa ở đâu, vào lúc nào?
3. Trong Play Mode, một script sửa trực tiếp `GameSettings.musicVolume = 0.3` trên **asset gốc**. Bạn có chắc giá trị sẽ quay về `0.8` sau Stop không? Vì sao?
4. Nếu một `Enemy` được `Instantiate()` ở runtime từ prefab, sau Stop nó có trở thành một GameObject đã lưu trong scene không?
5. Nếu người chơi hoàn thành màn 4 và thoát ứng dụng, lưu `completedLevel = 4` vào trường `MonoBehaviour` lúc runtime đã đủ chưa?

**Đáp án tự đối chiếu**

1. Trong chế độ Play Mode thông thường, `Enemy` trở về dữ liệu thiết kế: vị trí `(2, 0, 0)` và `maxHealth = 50`, trừ khi có cơ chế khác được thiết kế để thay đổi/lưu dữ liệu.
2. Sau khi Stop, chuyển về Edit Mode và cập nhật giá trị mặc định của `Enemy.prefab` hoặc Apply override phù hợp lên prefab asset; lưu asset để các instance kế thừa giá trị mới theo cách Unity quản lý prefab.
3. **Không.** Đó là thao tác sửa một ScriptableObject **asset**, không chỉ sửa instance của scene. Thay đổi lên asset có thể tồn tại hoặc được ghi lại bởi Editor; nếu chỉ muốn thử, hãy tạo bản sao runtime rồi chỉnh bản sao.
4. **Không.** Đó là một instance runtime, không tự được ghi thành đối tượng scene hay prefab asset. Cần tạo hoặc lưu nội dung thiết kế bằng quy trình phù hợp trong Edit Mode.
5. **Chưa đủ.** Trường runtime mất khi phiên kết thúc nếu không có cơ chế lưu bền vững. Hãy ghi tiến trình bằng hệ thống save game hoặc dạng lưu trữ phù hợp.

Khi làm việc với scene, GameObject, prefab, script C# và tài nguyên của Unity, hãy luôn xác định **mình đang sửa giá trị thiết kế, giá trị của phiên Play hay asset dùng chung**. Nhận biết đúng ranh giới này giúp kiểm thử nhanh trong Editor, giữ được những tinh chỉnh cần thiết và tránh đưa trạng thái tạm của trò chơi vào bản build hoặc tài nguyên phát hành một cách ngoài ý muốn.
