# Quản lý vật cản động và kết nối giữa các vùng

> **Chương:** AI và điều hướng  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một NPC đã tính được đường từ phòng A đến phòng B. Người chơi đóng cửa giữa hai phòng: nếu NPC cứ đi theo đường cũ, nó có thể đâm vào cánh cửa. Ở phía bên kia bản đồ, hai sàn đứng tách nhau bởi một khe nhỏ: cả hai đều có NavMesh hợp lệ, nhưng NPC không tự biết **được phép băng qua khe**. Hai tình huống cần hai công cụ khác nhau:

- **Vật cản thay đổi:** tránh vật đang di chuyển hoặc cắt một vùng tạm thời khỏi NavMesh bằng `NavMeshObstacle` và **carving**.
- **Kết nối giữa các vùng:** khai báo đường chuyển tiếp bằng `NavMeshLink`, kể cả khi các đảo NavMesh không nối trực tiếp.

Bài này dùng **AI Navigation package**, `NavMeshSurface`, `NavMeshAgent`, `NavMeshObstacle` và `NavMeshLink`. Trọng tâm là **đúng tuyến đường, đúng thời điểm cập nhật và chi phí có thể đo được**, không phải viết một hệ AI hoàn chỉnh.

## 1. Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt NavMesh được bake, tránh va chạm cục bộ của Agent, vật cản carving và liên kết giữa các vùng.
2. Chọn cấu hình cho **vật cản di chuyển liên tục**, **cửa đứng yên khi đóng** và **địa hình thay đổi thực sự**.
3. Hiểu `Carve Only Stationary`, các ngưỡng thời gian/di chuyển và độ trễ cập nhật NavMesh.
4. Tạo `NavMeshLink` hai chiều hoặc một chiều, đặt điểm đầu/cuối đúng NavMesh và kiểm tra khả năng tới đích.
5. Xử lý `pathPending`, `hasPath`, `pathStatus`, `isOnNavMesh` và yêu cầu tìm lại đường có giới hạn tần suất.
6. Dựng scene gồm **hai phòng có cửa đóng/mở** và **sàn thứ ba nối bằng link qua khe**.
7. Tách điều hướng khỏi điều khiển animation, vật lý và logic gameplay; tránh dừng AI sai khi một đường không tồn tại.
8. Dùng Console, Navigation visualization và Profiler để xác minh tính đúng và chi phí khi có nhiều NPC.

## 2. Mô hình NavMesh: ai quyết định đường đi?

```mermaid
flowchart LR
    A["NavMeshSurface: dữ liệu vùng đi được"] --> D["NavMeshAgent: lập đường đi toàn cục"]
    B["NavMeshObstacle: tránh cục bộ / carving"] --> D
    C["NavMeshLink: nối các vùng"] --> D
    D --> E["Steering / tránh Agent khác"]
    E --> F["Motor / Animator / vị trí NPC"]
```

| Thành phần | Phạm vi | Không có nhiệm vụ |
| --- | --- | --- |
| `NavMeshSurface` | Thu thập hình học, bake/cập nhật bề mặt đi được cho loại Agent cụ thể. | Không tự di chuyển NPC hay tự hiểu mọi cửa động. |
| `NavMeshAgent` | Tìm đường, lái về đích và thực hiện tránh vật cản cục bộ. | Không tự làm cho hai đảo NavMesh tách biệt trở nên có đường nối. |
| `NavMeshObstacle` | Biểu diễn vật cản cho hệ điều hướng; có thể tránh cục bộ hoặc carve. | Không thay thế Collider vật lý; không phải Agent. |
| `NavMeshLink` | Khai báo một kết nối có hướng/chi phí giữa hai vị trí NavMesh. | Không tự tạo animation nhảy, leo hay dịch chuyển tức thời đúng ý đồ gameplay. |
| `NavMeshModifier` / `NavMeshModifierVolume` | Điều chỉnh nguồn bake, vùng/area hoặc cách thu thập hình học. | Không phải công cụ chính để theo dõi một cánh cửa di chuyển ở mỗi frame. |

Hãy phân biệt hai kiểu thay đổi:

- **Đường đi toàn cục (path planning):** Agent xét topology của NavMesh và link để chọn hành lang đi qua.
- **Tránh vật cản cục bộ (local avoidance):** Agent điều chỉnh hướng/tốc độ gần những Agent hoặc obstacle khác; nó không bảo đảm tìm được đường vòng qua mọi vật cản trong không gian chật.

Một `BoxCollider` chặn vật lý không tự động trở thành vật cản **đối với bộ lập đường đi NavMesh runtime**. Khi xây NavMesh, collider có thể góp hình học cho lần bake; còn khi cửa mở/đóng **sau bake**, cần quản lý obstacle/carving hoặc cập nhật NavMesh theo cơ chế phù hợp.

## 3. Vật cản động: tránh cục bộ hay carving?

### 3.1. Ba trường hợp cần chọn khác nhau

| Tình huống | Cách làm thường hợp lý | Lý do |
| --- | --- | --- |
| NPC khác đi lại gần nhau | `NavMeshAgent` avoidance giữa các Agent | Các Agent đã có dữ liệu hướng/tốc độ; không cần gắn Obstacle lên từng Agent đang chạy. |
| Xe đẩy/thùng hàng chuyển động | `NavMeshObstacle`, thường để **Carve Only Stationary** nếu dùng carving | Khi đang chuyển động, Agent tránh cục bộ; khi dừng đủ lâu mới carve. |
| Cửa đóng tạo đường bị chặn tạm thời | `NavMeshObstacle` **Carving**, kích hoạt khi đóng và bỏ khi mở | Đổi topology đi được mà không bake lại toàn bộ level. |
| Cầu được xây/phá, nền đổi hình vĩnh viễn | Cập nhật/bake NavMesh có kiểm soát | Nguồn walkable geometry thật sự đã thay đổi, carving không phải giải pháp cho mọi kiểu xây dựng. |
| Khoảng hở giữa hai sàn có thể băng qua | `NavMeshLink` | Tạo cạnh kết nối nơi NavMesh không có bề mặt liền nhau. |

**Không gắn `NavMeshAgent` và `NavMeshObstacle` vào cùng GameObject để đồng thời điều khiển điều hướng của một NPC.** Hai component có vai trò trái ngược; khi tạo Agent di chuyển, hãy để cơ chế avoidance của Agent xử lý tương tác với các Agent khác. Nếu cần chuyển đối tượng từ NPC sang vật cản bất động, thiết kế trạng thái chuyển vai trò và bật/tắt các thành phần một cách chủ động.

### 3.2. NavMeshObstacle khi không carve

`NavMeshObstacle` có hình Box hoặc Capsule và kích thước riêng cho hệ navigation. Khi **Carve = false**, các Agent có thể tính toán tránh obstacle ở phạm vi cục bộ, nhưng **hệ thống path planning vẫn nhìn thấy hành lang NavMesh cũ**.

Trong một hành lang rộng, Agent có thể lái vòng qua obstacle đang đi ngang. Trong cửa hẹp bị chặn hoàn toàn, tránh cục bộ không tự tạo một đường vòng hợp lệ; NPC có thể đứng chờ hoặc mắc kẹt nếu không có chính sách khác.

**Kích thước NavMeshObstacle phải phản ánh hình học cần tránh.** Không giả định nó tự dùng kích thước BoxCollider hay mesh render; kiểm tra cả hai trong Scene view.

### 3.3. Carving thay đổi điều gì?

Khi bật `Carve`, `NavMeshObstacle` có thể **cắt một lỗ tạm thời** trong NavMesh quanh vật cản, khiến Agent lập đường đi tránh vùng đó. Điều này phù hợp với cánh cửa hoặc thùng hàng bị đẩy xong và nằm chắn lối.

Các trường thường gặp trong Inspector:

- **Shape / Center / Size hoặc Radius / Height:** thể tích vật cản cho hệ điều hướng.
- **Carve:** cho phép cập nhật vùng đi được bằng cách cắt lỗ.
- **Carve Only Stationary:** chỉ carve khi obstacle được xác định là đã dừng; khi di chuyển dùng tránh cục bộ.
- **Move Threshold:** quãng di chuyển tối thiểu có thể kích hoạt cập nhật lại hình carving.
- **Time To Stationary:** khoảng thời gian cần đứng yên trước khi áp carving khi dùng chế độ stationary.

Tên trường có thể thay đổi nhẹ theo phiên bản Unity/AI Navigation. Carving không nhất thiết có tác dụng **ngay trong cùng frame** bạn bật obstacle: engine cần cập nhật dữ liệu và Agent có thể phải tìm đường lại.

### 3.4. Khi nào không nên carve liên tục?

Nếu 100 thùng hàng liên tục di chuyển, để tất cả carve lại NavMesh theo từng biến động nhỏ dễ tạo chi phí cập nhật và repath. Một chính sách thực dụng:

1. Trong lúc thùng đang chuyển động: dùng tránh cục bộ.
2. Khi thùng dừng đủ lâu: carve để đường đi toàn cục vòng qua nó.
3. Khi thùng lại di chuyển: cập nhật/hủy lỗ carving theo cơ chế engine.
4. Với thay đổi diện rộng và dài hạn: cân nhắc xây lại phần NavMesh liên quan có kiểm soát.

Carving là **công cụ thay đổi walkability cục bộ**, không bảo đảm mọi Agent tránh nhau hoàn hảo. Agent radius quá lớn, lối hẹp hoặc obstacle che cả cửa vẫn có thể khiến đường đi không tồn tại.

## 4. Agent, path status và tính lại đường

### 4.1. SetDestination không có nghĩa đã đến được

`NavMeshAgent.SetDestination(target)` gửi yêu cầu lập đường; giá trị trả về cho biết yêu cầu có được chấp nhận, **không chứng minh Agent có đường hoàn chỉnh**.

Những trạng thái nên xem:

| API/thuộc tính | Câu hỏi trả lời |
| --- | --- |
| `agent.enabled` | Component có đang bật không? |
| `agent.isOnNavMesh` | Agent hiện đã được gắn hợp lệ lên một NavMesh chưa? |
| `agent.pathPending` | Việc tính đường đang chờ hoàn tất không? |
| `agent.hasPath` | Agent hiện có path không? |
| `agent.pathStatus` | Path là `PathComplete`, `PathPartial` hay `PathInvalid`? |
| `agent.remainingDistance` | Khoảng cách còn lại theo path; có thể chưa xác định khi path chưa sẵn sàng. |
| `agent.autoRepath` | Cho phép engine thử tìm lại đường khi đường hiện tại trở nên không hợp lệ trong các tình huống hỗ trợ. |
| `agent.isOnOffMeshLink` | Agent đang ở đoạn chuyển tiếp qua link hay không? |

Không nên đọc `remainingDistance` ngay sau `SetDestination` rồi kết luận đến đích nếu nó chưa có giá trị hữu hạn. Đọc `pathPending` và `pathStatus` trước khi quyết định đã tới đích, cần chờ hay đích không thể tới được.

### 4.2. Repath có giới hạn tần suất

Đích có thể di chuyển, cửa có thể mở sau vài giây, hoặc một link bị vô hiệu hóa. Nhưng **gọi `SetDestination` mỗi `Update` cho hàng trăm NPC** là không cần thiết nếu đích không đổi.

Cách điều phối đơn giản:

- Bật `autoRepath` khi phù hợp để engine xử lý đường trở nên không hợp lệ.
- Gọi `SetDestination` khi **đích đã dịch chuyển đáng kể**.
- Nếu đường là `PathPartial` hoặc không có đường, thử lại theo **chu kỳ** (ví dụ mỗi 0,5–1 giây), không phải mỗi frame.
- Khi cửa vừa mở/đóng, hệ thống quản lý cửa có thể **thông báo** để những Agent liên quan yêu cầu repath; vẫn cần tránh dồn mọi NPC vào một frame.
- Nếu đích hoàn toàn không thuộc vùng NavMesh tương thích, thông báo rõ hoặc chọn điểm gần nhất có giới hạn, không lặp tìm đường vô hạn.

**Lưu ý:** `NavMesh.SamplePosition` tìm điểm NavMesh gần vị trí đích, nhưng khoảng tìm quá lớn có thể trả điểm trên tầng hoặc vùng khác không đúng ý đồ. Nó cũng không thay thế kiểm tra reachability qua `pathStatus`.

## 5. Kết nối giữa các vùng bằng NavMeshLink

Hai sàn có thể có NavMesh được bake riêng nhưng **không có polygon nối trực tiếp**. Khi đó Agent không có đường đi toàn cục từ sàn A sang sàn B, kể cả khi hình ảnh cho thấy khoảng hở đủ ngắn để nhảy.

`NavMeshLink` cung cấp **một cạnh chuyển tiếp** giữa hai điểm đã chọn trên các vùng NavMesh. Với AI Navigation package hiện đại, component thường thuộc namespace `Unity.AI.Navigation`; ở dự án Unity cũ có thể gặp `OffMeshLink`/workflow Navigation khác.

### 5.1. Các điều kiện quan trọng

| Thiết lập | Ý nghĩa và lưu ý |
| --- | --- |
| **Start Point / End Point** | Điểm đầu/cuối phải tương thích và đủ gần NavMesh của loại Agent liên quan. |
| **Bidirectional** | Bật khi đi lại cả hai chiều, tắt khi chỉ được đi một chiều. |
| **Width** | Vùng cho phép chọn điểm vào/ra link; không phải độ rộng collider vật lý. |
| **Agent Type** | Phải tương thích Agent Type của NavMeshSurface và NavMeshAgent. |
| **Area Type / Cost Modifier** | Giúp điều khiển Agent có được đi qua link và cách tính chi phí lựa chọn tuyến. |
| **Component enabled** | Có thể dùng để bật/tắt kết nối logic khi cầu thang, thang máy hoặc cửa chuyển trạng thái. |

Nếu bật **Bidirectional**, không có nghĩa mọi loại Agent đều sử dụng được link: agent type, area mask, vị trí hai đầu và path topology vẫn phải phù hợp.

### 5.2. Link không tự thực hiện hoạt ảnh đặc biệt

Nếu chỉ muốn nối tuyến path qua khe nhỏ, để `NavMeshAgent.autoTraverseOffMeshLink = true` có thể đủ để quan sát Agent đi theo link. Nhưng Agent có thể trông như **lướt qua không trung**: đó chưa phải cơ chế nhảy hoàn chỉnh.

Với game thật, có thể:

1. Tắt `autoTraverseOffMeshLink` ở Agent.
2. Khi `agent.isOnOffMeshLink`, đọc `currentOffMeshLinkData` và chuyển sang trạng thái **Jump/Climb/Teleport**.
3. Cho motor hoặc animation điều khiển hành trình qua đoạn nối, xử lý va chạm/an toàn theo loại chuyển động.
4. Hoàn tất bằng `CompleteOffMeshLink()` khi thực sự đã đến phía bên kia và khôi phục quyền điều khiển Agent.
5. Xử lý trường hợp Agent bị Disable, Destroy, đổi scene hoặc link bị tắt khi đang ở giữa đường.

**Chỉ một hệ thống được sở hữu chuyển động của Agent trong đoạn chuyển tiếp.** Không vừa cho Agent auto-traverse, vừa dịch root bằng animation và một coroutine khác.

### 5.3. Đừng dùng link thay cho một cửa đang bị chặn

Một link nối hai vùng có thể giúp Agent vượt khoảng hở, leo bậc hoặc qua thang. Nhưng một cánh cửa đang đóng trong hành lang cần **chặn khả năng đi qua**, không phải tự động sinh một link băng xuyên cánh cửa.

Khi topology thay đổi, hãy đồng bộ các yếu tố:

- Door blocker **đóng** → NavMeshObstacle carving hoặc link dùng riêng cho cửa bị tắt tùy thiết kế.
- Door blocker **mở** → bỏ carving hoặc bật link nếu đó là mô hình kết nối của cửa.
- Agent được yêu cầu đánh giá lại path khi dữ liệu đã cập nhật.
- Collider vật lý, animation cửa và trạng thái gameplay phải thống nhất; không để NavMesh báo “đường mở” trong khi collider vẫn khóa lối.

## 6. Thực hành: hai phòng, một cửa và một khe nối

### 6.1. Mục tiêu scene

Dựng ba vùng:

- **Phòng A/B:** cùng nằm trên một sàn lớn, ngăn bởi tường có một **cửa mở/đóng** ở giữa.
- **Sàn C:** tách khỏi sàn A/B bởi một khe; phải đi qua **NavMeshLink**.
- NPC xuất phát từ A, mục tiêu nằm trên C.

Khi **cửa đóng**, NPC không thể qua từ A sang B. Khi **cửa mở**, NPC đi qua hành lang tới sàn B và dùng link để sang C. Khi **link bị tắt**, NPC không thể hoàn thành tuyến sang C dù cửa đang mở.

### 6.2. Bố trí tham khảo

Ví dụ dùng đơn vị world thống nhất, mặt sàn ở `y = 0`:

| Đối tượng | Center/Position | Size/Scale | Vai trò |
| --- | --- | --- | --- |
| MainFloor (Cube) | `(0, -0.15, 0)` | Size `(16, 0.3, 8)` | Nền chung từ x = -8 đến +8. |
| UpperWall (Cube) | `(0, 1, 2.5)` | Size `(0.6, 2, 3)` | Nửa tường z từ +1 đến +4. |
| LowerWall (Cube) | `(0, 1, -2.5)` | Size `(0.6, 2, 3)` | Nửa tường z từ -4 đến -1. |
| Door (Cube) | `(0, 1, 0)` | Size `(0.8, 2, 2.3)` | Chặn lối cửa z gần -1..+1. |
| IslandC (Cube) | `(11, -0.15, 0)` | Size `(4, 0.3, 8)` | Sàn x từ +9 đến +13. |
| AgentNPC | `(-5, 0, 0)` | NavMeshAgent radius khoảng `0.35` | NPC bắt đầu ở A. |
| DestinationC | `(11, 0, 0)` | Empty Transform | Đích tại sàn C. |
| LinkABtoC | `(8.5, 0, 0)` | Start x≈7.5; End x≈9.5 | Nối sàn B với C qua khe x = 8..9. |

Tọa độ chỉ là **điểm xuất phát cho thí nghiệm**. Bake thực tế thường lùi mép NavMesh vào trong theo Agent radius; có thể phải điều chỉnh link start/end để thực sự chạm hai bề mặt đã bake. Hãy tin hình NavMesh được hiển thị, không chỉ dựa vào con số trong bảng.

### 6.3. Chuẩn bị NavMeshSurface và bake

1. Cài **AI Navigation** (`com.unity.ai.navigation`) trong Package Manager nếu chưa có; dùng phiên bản tương thích Unity Editor dự án.
2. Tạo scene 3D, lưu `Assets/Scenes/DynamicNavigationLab.unity`.
3. Tạo MainFloor, hai tường và IslandC theo bảng. Giữ Collider đủ cho việc kiểm tra hình học; không để hai sàn chạm nhau.
4. Tạo GameObject `NavigationRoot`, gắn `NavMeshSurface`. Chọn **Agent Type** cho NPC; cấu hình Collect Objects/Use Geometry để thu thập đúng nền và tường của scene.
5. **Không bake Door như vật cản vĩnh viễn.** Với bài học, đơn giản nhất là **tạm tắt GameObject Door khi bake**; hoặc dùng `NavMeshModifier` với **Ignore From Build** trong workflow phù hợp. Đường qua cửa phải có NavMesh lúc chưa áp carving.
6. Bake từ NavMeshSurface. Xác minh vùng A và B nối **qua ô cửa**, nhưng sàn C là một **đảo NavMesh riêng**.
7. Bật lại Door sau khi bake, để nó được quản lý bằng NavMeshObstacle trong runtime.
8. Đặt AgentNPC trên NavMesh đã bake, không để capsule cắm vào tường; đặt DestinationC trên sàn C.

Nếu khi bake không thấy NavMesh qua cửa, kiểm tra xem Door có còn được thu thập thành hình học bake hay không; nếu khoảng cửa quá hẹp so với Agent radius, phải tăng độ rộng lối hoặc giảm radius một cách phù hợp, **không thu nhỏ collider chỉ để che lỗi**.

### 6.4. Thiết lập Door là vật cản carving

Trên Door:

- Giữ **BoxCollider** để biểu diễn vật cản vật lý khi đóng.
- Thêm **NavMeshObstacle**, chọn **Shape = Box**.
- Chỉnh Center/Size để bao vùng cửa cần chặn, trùng hoặc hơi lớn hơn hình cánh cửa.
- Bật **Carve** và **Carve Only Stationary**; Door của thí nghiệm đổi trạng thái tức thời, không có animation kéo dài.
- Gắn script `DoorNavMeshBlocker` bên dưới.

**Không đặt Door dưới một Rigidbody Dynamic đang bị AI điều khiển**, và không gắn NavMeshAgent vào Door. Nếu triển khai cửa mở bằng animation chuyển động, phải quy định lúc nào collider được coi là chặn, lúc nào obstacle di chuyển và khi nào carving ổn định.

### 6.5. Script cửa: `DoorNavMeshBlocker.cs`

Tạo file `Assets/Scripts/DoorNavMeshBlocker.cs`:

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshObstacle))]
public sealed class DoorNavMeshBlocker : MonoBehaviour
{
    [SerializeField] private bool startsOpen;
    [SerializeField] private Collider solidCollider;
    [SerializeField] private Renderer doorVisual;

    private NavMeshObstacle obstacle;
    private bool isOpen;

    private void Awake()
    {
        obstacle = GetComponent<NavMeshObstacle>();

        if (solidCollider == null)
            solidCollider = GetComponent<Collider>();

        if (doorVisual == null)
            doorVisual = GetComponent<Renderer>();

        // Demo: cánh cửa không di chuyển bằng animation.
        obstacle.carving = true;
        obstacle.carveOnlyStationary = true;

        SetOpen(startsOpen);
    }

    public void Toggle()
    {
        SetOpen(!isOpen);
    }

    public void SetOpen(bool open)
    {
        isOpen = open;

        // Khi mở: bỏ lỗ carving và vật cản vật lý.
        // Khi đóng: yêu cầu carve và chặn collider.
        if (obstacle != null)
            obstacle.enabled = !isOpen;

        if (solidCollider != null)
            solidCollider.enabled = !isOpen;

        if (doorVisual != null)
            doorVisual.enabled = !isOpen;

        Debug.Log(
            isOpen ? "Cửa mở." : "Cửa đóng.",
            this
        );
    }
}
```

Ở ví dụ này, mở cửa làm cánh cửa **biến mất khỏi hình và collision** để dễ quan sát, nhưng GameObject và script vẫn sống. Trong sản phẩm thật, một cánh cửa có thể xoay/trượt sang bên; khi đó animator, NavMeshObstacle, Collider và gameplay state cần được đồng bộ theo thời điểm cửa thật sự đi khỏi lối.

**Carving không đồng bộ tuyệt đối với lời gọi `SetOpen`.** Sau khi bật/tắt obstacle, engine có thể cần một hoặc vài bước cập nhật trước khi path phản ánh topology mới; đặc biệt với **Carve Only Stationary**, tính cả `Time To Stationary`. Không cho Agent xuyên qua cánh cửa vật lý khi navigation và animation chưa nhất quán.

### 6.6. Thiết lập NavMeshLink qua khe

Trên một Empty GameObject `LinkABtoC` đặt gần mép khe:

1. Thêm **NavMeshLink** từ AI Navigation package.
2. Chọn **Agent Type** trùng với NavMeshSurface và AgentNPC.
3. Đặt **Start Point** trên NavMesh sàn B, **End Point** trên NavMesh sàn C. Nếu object đặt ở `(8.5, 0, 0)`, có thể thử start local `(-1, 0, 0)`, end local `(1, 0, 0)`.
4. Bật **Bidirectional** nếu muốn đi hai chiều. Đặt Width vừa đủ cho một hoặc vài Agent theo thiết kế.
5. Đảm bảo Area Type thuộc những vùng Agent cho phép đi; chi phí link phù hợp bài toán.
6. Mở Navigation visualization hoặc Scene Gizmos, xác nhận hai đầu link thực sự chạm **hai đảo NavMesh**.
7. Để AgentNPC có `autoTraverseOffMeshLink = true` trong bài mẫu; không thêm code nhảy tay.

Khi Agent qua khe, việc tự động đi trên link chỉ chứng minh **tuyến điều hướng đã nối**. Để NPC nhảy qua hố đẹp, phải thêm animation và cơ chế traversal chủ động (mục 5.2).

### 6.7. Bật/tắt kết nối bằng code

Tạo file `Assets/Scripts/RegionLinkSwitch.cs`:

```csharp
using UnityEngine;
using Unity.AI.Navigation;

[RequireComponent(typeof(NavMeshLink))]
public sealed class RegionLinkSwitch : MonoBehaviour
{
    [SerializeField] private bool startsConnected = true;

    private NavMeshLink link;

    private void Awake()
    {
        link = GetComponent<NavMeshLink>();
        SetConnected(startsConnected);
    }

    public void Toggle()
    {
        SetConnected(!link.enabled);
    }

    public void SetConnected(bool connected)
    {
        if (link != null)
            link.enabled = connected;

        Debug.Log(
            connected ? "Link đã bật." : "Link đã tắt.",
            this
        );
    }
}
```

Gắn script trên **cùng GameObject** có `NavMeshLink`. Đây là cách mô phỏng một cây cầu có thể dùng/không dùng ở mức **logic điều hướng**, không tự tạo hoặc hủy mesh cầu vật lý. Nếu game có cầu thật, cần đồng bộ Collider, VFX và trạng thái xây dựng.

**Quan trọng:** khi link bị tắt giữa lúc Agent đang traversal, một hệ thống thực tế phải có quy tắc cho Agent đang đi dở; thí nghiệm trước hết tắt link **khi chưa Agent nào bước lên** để quan sát tác động tới path rõ ràng.

### 6.8. Script Agent kiểm tra đường: `RegionRouteAgent.cs`

Tạo file `Assets/Scripts/RegionRouteAgent.cs`:

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class RegionRouteAgent : MonoBehaviour
{
    [SerializeField] private Transform destination;
    [SerializeField, Min(0.1f)] private float repathInterval = 0.6f;
    [SerializeField, Min(0.01f)] private float targetMoveThreshold = 0.4f;
    [SerializeField, Min(0.1f)] private float sampleRadius = 0.75f;

    private NavMeshAgent agent;
    private float nextRepathTime;
    private Vector3 lastTargetPosition;
    private bool hasRequestedPath;
    private NavMeshPathStatus? lastReportedStatus;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
        agent.autoRepath = true;
        agent.autoTraverseOffMeshLink = true;
    }

    private void Update()
    {
        if (destination == null || agent == null ||
            !agent.enabled || !agent.isOnNavMesh)
        {
            return;
        }

        // Không yêu cầu path mỗi render frame.
        if (Time.time >= nextRepathTime)
        {
            nextRepathTime = Time.time + repathInterval;

            bool targetMoved = !hasRequestedPath ||
                (destination.position - lastTargetPosition)
                .sqrMagnitude > targetMoveThreshold * targetMoveThreshold;

            bool mustRetry = !agent.pathPending &&
                (!agent.hasPath ||
                 agent.pathStatus != NavMeshPathStatus.PathComplete);

            if (targetMoved || mustRetry)
            {
                NavMeshHit hit;

                // Sample gần đích; không dùng bán kính quá lớn.
                if (NavMesh.SamplePosition(
                    destination.position,
                    out hit,
                    sampleRadius,
                    agent.areaMask))
                {
                    if (agent.SetDestination(hit.position))
                    {
                        lastTargetPosition = destination.position;
                        hasRequestedPath = true;
                    }
                }
                else if (targetMoved)
                {
                    Debug.LogWarning(
                        "Đích không ở gần NavMesh phù hợp.",
                        this
                    );
                }
            }
        }

        if (agent.pathPending || !agent.hasPath)
        {
            return;
        }

        NavMeshPathStatus status = agent.pathStatus;

        if (!lastReportedStatus.HasValue ||
            lastReportedStatus.Value != status)
        {
            lastReportedStatus = status;
            Debug.Log($"Trạng thái path: {status}", this);
        }
    }
}
```

Script này minh họa **kiểm tra hợp lệ và retry có giới hạn tần suất**, không phải giải pháp crowd AI hoàn chỉnh:

- Chỉ gọi `SetDestination` khi đích đổi đáng kể hoặc đường hiện tại không hoàn chỉnh/không tồn tại.
- `autoRepath` hỗ trợ xử lý một số thay đổi khiến đường hiện hành không còn hợp lệ; retry theo chu kỳ hỗ trợ khi đường trước đó **chưa thể tới đích** và điều kiện sau này thay đổi.
- Kiểm tra `isOnNavMesh` trước khi gọi navigation API. Agent spawn trên sàn nhưng chưa nằm trên NavMesh có thể không hoạt động.
- `SamplePosition` chỉ lấy một điểm NavMesh gần đích; việc có path đầy đủ vẫn phải kiểm tra `pathStatus` sau khi `pathPending` kết thúc.
- Log chỉ phát khi `pathStatus` đổi, tránh spam Console theo frame. Nếu path không tồn tại và `hasPath = false`, thử kiểm tra thêm gizmos/Profiler và chu kỳ retry.
- Chỉ dùng một source điều khiển vị trí Agent; không gắn motor Rigidbody/CharacterController khác cùng thay root Transform.

**Khi Agent đã đến đích**, ví dụ dựa vào path trạng thái nên không phát “đến đích” tự động. Trong game thật, kiểm tra `!pathPending`, `pathStatus == PathComplete`, `remainingDistance` đủ gần `stoppingDistance` và vận tốc/hasPath phù hợp trước khi phát sự kiện hoàn thành.

### 6.9. Liên kết scene và chạy thử

1. Gắn `RegionRouteAgent` và `NavMeshAgent` lên NPC; đặt **Destination** là `DestinationC`.
2. Gắn `DoorNavMeshBlocker` trên Door, `RegionLinkSwitch` trên LinkABtoC.
3. Đặt `Door startsOpen = false`, `Link startsConnected = true`. Sau Bake, bật lại Door GameObject.
4. Tạo Canvas với hai Button (hoặc gọi các public method từ một script debug) để gọi `DoorNavMeshBlocker.Toggle()` và `RegionLinkSwitch.Toggle()`.
5. Chạy Play. **Cửa đóng:** Agent ở A không có đường hoàn chỉnh tới C nếu không tồn tại lối khác. Chờ carve có hiệu lực và quan sát path.
6. **Mở cửa:** collider và NavMeshObstacle của Door bị tắt; sau bước cập nhật và lần retry, Agent có thể đi từ A qua B và dùng link tới C.
7. Dừng Play rồi thử **cửa mở, link tắt** trước khi Agent bắt đầu qua khe: tuyến tới C phải không hoàn chỉnh.
8. Bật lại link và quan sát path được tìm lại. Với link tự động, Agent có thể di chuyển qua khe mà **chưa có animation nhảy**.
9. Dừng Play. Đổi `Bidirectional = false`, thử đổi mục tiêu để đi từ C về B và kiểm tra chiều nào được cho phép.
10. Thử đặt một đầu link lệch khỏi NavMesh, hoặc đổi Agent Type/Area Mask không tương thích: quan sát lỗi path rồi khôi phục cấu hình.

Các tình huống cần được so sánh trong **cùng cách bake và vị trí camera**, không thêm đường đi phụ vô tình nối B với C. Nếu không thấy path thay đổi khi đóng cửa, kiểm tra xem chính Door có được bake thành vật cản vĩnh viễn không, lỗ carving có thực sự cắt hết ô cửa không và có đường vòng khác hay không.

## 7. Vật cản di chuyển liên tục: tránh chứ không carve mỗi frame

Ngoài cửa đóng/mở, game có thể có **xe đẩy hoặc thùng hàng di chuyển**. Khi còn di chuyển, Agent thường phải tránh trong phạm vi gần; khi xe dừng đủ lâu, carving có thể giúp path toàn cục đi vòng.

### 7.1. Cấu hình chuyển động minh họa

Trên một GameObject `MovingCart`:

- Gắn `BoxCollider`, `Rigidbody` đặt **Is Kinematic = true**, `NavMeshObstacle` dạng Box.
- Trong `NavMeshObstacle`, bật **Carve** và **Carve Only Stationary**. Đặt Move Threshold/Time To Stationary phù hợp quy mô scene.
- Đặt xe ở khu vực **rộng** của sàn B để Agent có thể tránh hai bên. Không đặt trong lối cửa hẹp rồi kết luận avoidance luôn tìm được đường vòng.

Một script mẫu di chuyển vật cản bằng Rigidbody kinematic trong `FixedUpdate`:

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(Rigidbody))]
[RequireComponent(typeof(NavMeshObstacle))]
public sealed class MovingCartObstacle : MonoBehaviour
{
    [SerializeField, Min(0f)] private float amplitude = 2f;
    [SerializeField, Min(0f)] private float cyclesPerSecond = 0.15f;

    private Rigidbody body;
    private Vector3 origin;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        body.isKinematic = true;

        origin = body.position;

        NavMeshObstacle obstacle = GetComponent<NavMeshObstacle>();
        obstacle.carving = true;
        obstacle.carveOnlyStationary = true;
    }

    private void FixedUpdate()
    {
        float phase = Time.fixedTime *
                      cyclesPerSecond * Mathf.PI * 2f;

        Vector3 target = origin + Vector3.right *
                          (Mathf.Sin(phase) * amplitude);

        body.MovePosition(target);
    }
}
```

Với `cyclesPerSecond > 0`, cart luôn dao động qua lại; khi đứng yên (ví dụ đặt chu kỳ bằng 0 lúc Edit Mode hoặc dùng state ngừng riêng), carving có thể được áp sau thời gian stationary. `Rigidbody.MovePosition` ở đây điều khiển **vật cản kinematic**, không phải `NavMeshAgent`. Collider vật lý và NavMeshObstacle phục vụ hai hệ khác nhau.

Nếu cart di chuyển nhanh, obstacle quá lớn, Agent quá đông hoặc hành lang hẹp, local avoidance vẫn có thể không mượt. Cần đo và thiết kế đường, không chỉ đổi một checkbox Carve.

## 8. Kết nối thay đổi theo gameplay

Một link có thể biểu diễn:

- **Cầu thang/bậc cao:** Agent chuyển từ nền thấp sang nền cao khi đường tự nhiên không nối.
- **Cú nhảy qua khe:** link khai báo điều kiện đường đi; motor/animation thực hiện cú nhảy.
- **Thang máy:** link chỉ nên khả dụng khi trạng thái của thang cho phép, hoặc cần controller điều phối hàng đợi/lịch chuyển động.
- **Cầu gập/bắc cầu:** bật khi cầu được mở; tắt khi cầu không tồn tại.
- **Lối đi một chiều:** dùng `Bidirectional = false`, kiểm tra chiều start/end.
- **Cửa khóa theo nhiệm vụ:** có thể dùng obstacle hoặc link có điều kiện tùy topology; quyền mở khóa phải do gameplay quản lý.

### 8.1. Đồng bộ trạng thái trước khi thông báo cho AI

Một state machine cửa có thể đi qua:

```text
Closed → Opening → Open → Closing → Closed
```

Điều cần quyết định là **khi nào Agent được phép đi qua**:

- Đừng tắt obstacle quá sớm nếu cánh cửa còn đang chặn collider.
- Đừng chờ animation hoàn tất mãi khi animation bị cull hoặc object tắt; gameplay state cần timer/điều kiện đáng tin.
- Nếu đóng cửa khi Agent đang ở giữa, cần chính sách an toàn: chờ Agent qua, dừng đóng, đẩy Agent ra hay xử lý kẹt.
- Với link đang có Agent di chuyển, thay đổi enabled theo quy tắc đã thiết kế; tránh hủy kết nối đúng lúc khiến Agent mất quyền hoàn tất traversal.

Bài thực hành dùng cửa bật/tắt tức thời để cô lập vấn đề navigation. Đây là **bước đầu**, chưa phải cơ chế cửa hoàn thiện cho sản phẩm.

### 8.2. Khi nào cập nhật NavMesh thay vì dùng obstacle?

Carving phù hợp vật cản nhỏ và tương đối cục bộ. Khi người chơi **xây nhà, phá tường, đào nền, mở rộng đường** hoặc địa hình đổi hình học liên tục, cần một chiến lược cập nhật NavMesh tổng thể hơn:

- Chỉ đánh dấu và cập nhật các **nguồn hình học liên quan**; tránh bake toàn bộ cảnh ở mỗi frame.
- Dùng workflow `NavMeshSurface` / cập nhật dữ liệu runtime phù hợp phiên bản AI Navigation; cân nhắc async rebuild và thời điểm dữ liệu mới được dùng.
- Có cơ chế khóa/đợi hoặc fallback cho Agent đang đi qua vùng sắp sửa bị sửa.
- Giữ dữ liệu gameplay nhất quán với mesh/collider/render đang thay đổi.
- Đo CPU, thời gian cập nhật, lượng Agent repath và rủi ro spike trên thiết bị đích.

Không có một giải pháp tối ưu cho cả **cửa đóng 1 m** và **hệ thống xây dựng phá hủy cả tòa nhà**.

## 9. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| NPC xuyên qua cửa dù có BoxCollider | NavMesh còn đường đi; Agent không tự coi Collider vật lý runtime là nav obstacle. | Thêm/config `NavMeshObstacle` carving và đồng bộ collider. |
| Cửa mở nhưng NPC không đi qua | Door đã được bake như vật cản vĩnh viễn, hoặc khe hẹp so với Agent radius. | Bake khi Door không tham gia nguồn, kiểm tra cửa trên NavMesh visualization. |
| Đóng cửa mà path chưa đổi ngay | Carving cập nhật sau một nhịp, Time To Stationary hoặc AutoRepath/retry chưa phát. | Chờ cập nhật, kiểm tra Carve settings, retry có giới hạn. |
| Cart di động làm CPU tăng mạnh | Carving cập nhật thường xuyên cho nhiều vật cản di chuyển. | Ưu tiên Carve Only Stationary/local avoidance; đo Profiler. |
| NPC kẹt trước vật cản đang đi ngang | Local avoidance không đủ đường hoặc radius/corridor không hợp lý. | Mở rộng lối, thay topology, thiết kế chờ/đổi đường; không chỉ tăng avoidance quality. |
| Có hai sàn baked nhưng path partial | Hai đảo NavMesh chưa nối. | Thêm NavMeshLink, kiểm tra hai endpoint và agent type. |
| Có NavMeshLink nhưng Agent không dùng | Endpoint nằm ngoài NavMesh, Area Mask loại link, link disabled hoặc hướng một chiều sai. | Bật visualization, kiểm tra Area Type/Cost, Start/End, Bidirectional. |
| NPC “trượt trên không” khi qua khe | Auto traverse link chỉ xử lý navigation, chưa có jump animation/physics. | Dùng manual link traversal với animation/motor phù hợp. |
| SetDestination trả true nhưng Agent không tới | Request được chấp nhận, path có thể `PathPartial` hoặc `PathInvalid`. | Đợi `!pathPending`, đọc `pathStatus`. |
| NavMesh.SamplePosition đưa NPC tới nơi lạ | Bán kính sample quá rộng, chọn sai tầng/vùng gần nhất. | Giới hạn radius và xác minh vùng/agent type trước khi dùng. |
| Đám đông ở cửa giật/chen nhau | Tránh cục bộ, radius, priority và tốc độ thiếu phù hợp. | Chỉnh agent radius/avoidance, điều tiết qua cửa, kiểm tra đường hẹp. |
| NPC đi theo link khi đang đóng cầu | Link enabled không đồng bộ trạng thái gameplay/collider. | Điều khiển enable link bằng state machine và xử lý Agent đang traversal. |
| FPS giảm khi NPC nhiều | SetDestination quá thường xuyên, carving nhiều, avoidance quality cao. | Giới hạn tần suất, phân lô cập nhật, profile CPU Navigation/AI. |
| Agent báo không ở NavMesh | Spawn lệch sàn, Agent Type không khớp hoặc NavMesh chưa được build/loaded. | Kiểm tra `isOnNavMesh`, Bake/Load và spawn point. |

**Mẹo:** bắt đầu với một Agent, một cửa, một link. Xác nhận `NavMeshPathStatus.PathComplete`/`PathPartial` trước khi tăng lên 20–50 NPC. Khi thêm nhiều Agent, thay đổi đầu tiên nên là **quan sát tránh nhau và tần suất repath**, không lập tức viết một thuật toán pathfinding riêng.

## 10. Kiểm thử và đo hiệu năng

### 10.1. Ma trận kiểm thử tối thiểu

| Test | Trạng thái | Kết quả mong đợi |
| --- | --- | --- |
| T1 | Cửa mở, link bật | Agent A → B → C; path đầy đủ nếu cấu hình đúng. |
| T2 | Cửa đóng, link bật | Không có tuyến hoàn chỉnh từ A đến C nếu cửa là lối duy nhất. |
| T3 | Cửa đóng rồi mở trong Play | Sau carving/repath, Agent có thể đổi từ path partial sang complete. |
| T4 | Cửa mở, link tắt | Agent không thể sang đảo C. |
| T5 | Đổi link một chiều | Đi được theo chiều cho phép, chiều ngược lại phải được kiểm tra. |
| T6 | Đặt link endpoint ngoài NavMesh | Path không dùng được link; sửa điểm đầu/cuối thì hoạt động trở lại. |
| T7 | MovingCart chạy ngang | Agent tránh cục bộ khi có khoảng trống; không tái bake cả cảnh mỗi frame. |
| T8 | MovingCart đứng lâu | Carving có thể xuất hiện sau ngưỡng stationary theo cấu hình. |
| T9 | Nhiều Agent đi qua cửa | Không kẹt/va chạm không mong muốn; hiệu năng nằm trong ngân sách. |
| T10 | Đổi scene/disable Agent hoặc link giữa chừng | Không có logic gameplay để lại Agent vô chủ hoặc thao tác trên object đã hủy. |

### 10.2. Quy trình đo

1. Dùng **Unity Profiler** xem CPU Navigation/AI, Script Update và tổng frame time; tên marker tùy phiên bản Unity.
2. Với cùng scene/camera, đo baseline khi **Door luôn mở**; sau đó đo khi đóng/mở nhiều lần và khi có MovingCart.
3. Tăng dần số NPC, ví dụ 1 → 10 → 30, giữ tốc độ và mục tiêu tương tự để quan sát tác động của avoidance/repath.
4. Thử các cấu hình **Carve Only Stationary** và chu kỳ repath khác nhau; ghi CPU ms, frame spike và hành vi kẹt.
5. Đo trên **player build thiết bị đích**, không chỉ Play Mode trong Editor. Rendering, physics và logic gameplay cũng tiêu ngân sách frame.

Nếu thấy CPU tăng sau khi bật thêm NavMeshObstacle, cần xác định tăng do **carving**, **Agent repath**, **local avoidance**, script logging hay chi phí khác. Đừng kết luận nguyên nhân chỉ vì FPS giảm trong một lượt chạy.

### 10.3. Dữ liệu nên ghi lại

| Chỉ số | Trước thay đổi | Sau thay đổi |
| --- | --- | --- |
| CPU frame time (ms) | Đo | Đo |
| Navigation/AI CPU time (ms) | Đo | Đo |
| Số Agent active | Ghi | Giữ bằng nhau |
| Số obstacle đang carve | Ghi | Ghi |
| Tần suất SetDestination trung bình | Ghi | Ghi |
| Số path partial/invalid trong test | Ghi | Ghi |
| Số Agent kẹt hoặc đi xuyên cửa | Quan sát | Quan sát |

Một tối ưu tốt phải **đo được** và không làm sai gameplay. Giảm CPU 0,5 ms bằng cách cho NPC xuyên cửa không phải là kết quả hợp lệ.

## 11. Bài tập tự luyện

### Bài 1 — Chọn tránh cục bộ hay carve

Hành lang rộng 5 m có một xe đẩy đang di chuyển liên tục. Một căn phòng khác có cửa đóng đứng yên trong 10 giây rồi mở. Với hai đối tượng, bạn chọn cách dùng NavMeshObstacle ra sao? Vì sao không dùng cùng chính sách carve mỗi frame?

### Bài 2 — Đường qua khe

Hai sàn đều được NavMeshSurface bake nhưng Agent nhận `PathPartial` khi tới sàn thứ hai. Nêu **bốn** thiết lập cần kiểm tra trên NavMeshLink trước khi nghi ngờ thuật toán tìm đường.

### Bài 3 — Cửa đóng rồi mở

Agent đã gọi SetDestination và nhận `PathPartial` khi cửa đóng. Sau đó người chơi mở cửa, nhưng Agent đứng tại chỗ. Tại sao `SetDestination` trả về true trước đó không bảo đảm Agent tự đi tiếp? Hãy nêu quy trình kiểm tra lại path có giới hạn tần suất.

### Bài 4 — Đồng bộ animation và navigation

NPC sắp nhảy qua khe bằng link. Designer muốn có animation nhảy 0,6 giây và vị trí nhân vật đúng với quỹ đạo. Vì sao không nên vừa cho `autoTraverseOffMeshLink` hoạt động vừa dùng root motion/coroutine khác dịch chuyển Transform? Đề xuất ai sở hữu chuyển động trong lúc qua link.

### Bài 5 — Thiết kế bản đồ thay đổi

Người chơi có thể đặt 200 thùng hàng nhỏ và phá tường bất kỳ trong một thành phố. Bạn sẽ dùng `NavMeshObstacle` cho trường hợp nào, khi nào cần cập nhật NavMesh, và cần đo gì để tránh frame spike?

### Gợi ý tự đối chiếu

**Bài 1:** cart đang di chuyển ưu tiên **local avoidance**; nếu có carving, chọn **Carve Only Stationary** để chỉ cắt lỗ khi dừng. Cửa đóng đứng yên dùng **carving** để chặn path toàn cục và bỏ carve khi mở. Carve mỗi frame cho cart có thể gây cập nhật/repath tốn CPU mà vẫn không có đường vòng ở lối hẹp.

**Bài 2:** kiểm tra **Start/End Point** có chạm hai đảo NavMesh, **Agent Type**, **Area Type/Agent Area Mask**, **Bidirectional/chiều link**, đồng thời xác nhận link đang enabled. Chỉ cần bốn mục chính nhưng nên xem toàn bộ.

**Bài 3:** SetDestination chỉ xác nhận yêu cầu được nhận. Sau khi đổi cửa, NavMesh cần cập nhật carving; Agent có thể chưa có path đầy đủ. Đợi `!pathPending`, đọc `pathStatus`, bật autoRepath hoặc thử SetDestination lại theo chu kỳ/với thông báo cửa mở, không lặp mỗi Update.

**Bài 4:** hai nguồn cùng điều khiển vị trí có thể làm nhân vật dịch chuyển gấp đôi hoặc desync NavMeshAgent. Đặt `autoTraverseOffMeshLink = false`, cho **một motor traversal** điều khiển vị trí/animation, rồi gọi `CompleteOffMeshLink` đúng lúc và trả quyền điều khiển cho Agent.

**Bài 5:** dùng carving cho những vật cản nhỏ đã đứng yên khi cần đổi đường toàn cục, local avoidance cho vật đang di chuyển, và cập nhật NavMesh theo vùng cho phá/xây địa hình thay đổi topology thực. Đo CPU Navigation, thời gian cập nhật, số Agent repath, spike, tính đúng path và bộ nhớ trên thiết bị đích.

## 12. Checklist áp dụng

- [ ] NavMeshSurface, Agent và Link dùng **Agent Type tương thích**; NavMesh đã bake/loaded đúng nguồn hình học.
- [ ] Cửa và obstacle runtime **không bị bake thành vật cản vĩnh viễn** ngoài ý đồ.
- [ ] Vật cản chuyển động dùng tránh cục bộ hợp lý; carving chỉ bật khi có lợi ích và phù hợp tốc độ di chuyển.
- [ ] `Carve Only Stationary`, Move Threshold, Time To Stationary được kiểm tra qua hành vi thực.
- [ ] NavMeshLink có điểm đầu/cuối, area, chiều đi và trạng thái enabled đúng; không coi link là animation jump.
- [ ] Agent kiểm tra `isOnNavMesh`, `pathPending`, `hasPath` và `pathStatus`; không đồng nhất SetDestination true với tới đích.
- [ ] Có chính sách repath khi cửa/link/đích thay đổi, giới hạn tần suất để tránh spike.
- [ ] Collider vật lý, animation và trạng thái cửa/cầu đồng bộ với dữ liệu điều hướng.
- [ ] AI/health/combat không phụ thuộc việc Agent có path trong một frame; có hành vi chờ hoặc fallback khi không tới được.
- [ ] Đã thử đảo chiều link, đóng/mở cửa, di chuyển vật cản, đổi scene và Agent đang traversal.
- [ ] Đã so sánh CPU ms, số Agent, avoidance/repath và độ chính xác path trên bản build/thiết bị đích.

**Kết luận:** quản lý vật cản động và kết nối giữa các vùng là bài toán **topology + steering + vòng đời**. `NavMeshObstacle` giúp Agent tránh hoặc cắt vùng đi được khi vật cản thay đổi, còn `NavMeshLink` khai báo một hành lang chuyển tiếp giữa các vùng chưa nối trực tiếp. Khi kết hợp đúng cách với `NavMeshAgent`, trạng thái cửa/cầu, animation và kiểm tra path có giới hạn tần suất, NPC có thể điều hướng hợp lý trong scene Unity thay đổi theo gameplay mà không làm chi phí CPU vượt kiểm soát.
