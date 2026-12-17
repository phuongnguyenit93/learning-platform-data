# Quản lý override, apply, revert và ảnh hưởng tới các thể hiện

## 1. Mục tiêu: thay đổi một Prefab mà không làm hỏng các thể hiện khác

Trong Unity, **Prefab** là tài sản (asset) lưu cấu trúc GameObject, các Component, giá trị đã serialize và quan hệ cha–con để có thể tạo lại cùng một loại đối tượng. Một game có thể dùng cùng Prefab cho hàng chục kẻ địch, vật phẩm, đạn, cửa ra vào hoặc phần tử giao diện. Khi kéo Prefab từ cửa sổ Project vào Scene, ta tạo một **Prefab instance** (thể hiện) có liên kết đến Prefab gốc.

Giả sử Prefab `GemPickup` có hình màu xanh và giá trị một điểm. Trong `Level01`, ta đặt ba thể hiện; viên ở góc bản đồ cần trị giá năm điểm. Nếu sửa thuộc tính của riêng thể hiện đó, ta có **override**. Nếu muốn thay mặc định cho tất cả viên đá cùng loại, ta cần sửa Prefab asset hoặc **apply** thay đổi phù hợp. Nếu chỉ thử tạm và muốn bỏ thay đổi, ta **revert**.

Ba thao tác có phạm vi tác động khác nhau:

| Thao tác | Nơi thay đổi được ghi | Ảnh hưởng chính |
| --- | --- | --- |
| **Override** | Trong Scene chứa instance hoặc ở lớp Prefab/Variant chứa nested instance | Chỉ thể hiện đó (và những thể hiện của lớp sở hữu override, nếu được lưu trong một Prefab khác). |
| **Apply** | Đưa thay đổi được chọn về **Prefab asset đích** | Có thể thay đổi mọi instance và Variant thừa hưởng thuộc tính đó từ asset đích. |
| **Revert** | Gỡ override tại **lớp đang chỉnh** | Thể hiện quay về giá trị/cấu trúc mà lớp nguồn hiện tại cung cấp; không nhất thiết quay về giá trị từng có lúc mới tạo. |

Sau bài này, bạn sẽ phân biệt giá trị gốc và giá trị override, thao tác bằng Inspector, dự đoán ảnh hưởng của Apply/Revert lên các instance khác, xử lý Prefab Variant và nested Prefab, và kiểm thử trước khi đưa tài nguyên vào bản build của trò chơi Unity.

## 2. Mô hình kế thừa giá trị giữa Prefab asset và instance

Một trường được serialize trong một Component có thể có **giá trị mặc định ở Prefab asset**. Instance sử dụng giá trị này cho đến khi chính trường đó được override tại cấp instance. Unity lưu các thay đổi tương ứng của instance, thay vì coi mỗi instance như một bản sao độc lập hoàn toàn.

```mermaid
flowchart TD
    A[Prefab asset: GemPickup] --> B[Instance A ở Level01]
    A --> C[Instance B ở Level01]
    A --> D[Instance C ở Level02]
    C --> E[Override riêng: Points = 5]
```

Ví dụ một trạng thái ban đầu:

| Đối tượng | `Points` | `SpriteRenderer.color` | Nguồn giá trị |
| --- | ---: | --- | --- |
| Prefab asset `GemPickup` | 1 | Xanh | Giá trị mặc định của asset. |
| Instance A | 1 | Xanh | Kế thừa từ asset. |
| Instance B | **5** | Xanh | `Points` được override; màu vẫn kế thừa. |
| Instance C | 1 | **Đỏ** | Màu được override; `Points` vẫn kế thừa. |

Nếu đổi giá trị `Points` **trên asset** từ 1 thành 2, instance A và C nhận 2, còn instance B tiếp tục dùng override 5. Nếu đổi màu **trên asset** từ xanh sang vàng, A và B nhận vàng, còn C vẫn đỏ. Đây là ý nghĩa của quy tắc:

> **Thay đổi của nguồn đi xuống các lớp phụ thuộc, trừ những phần đã bị override ở lớp con.**

Không phải mọi thay đổi đều chỉ liên quan tới một trường dữ liệu. Thêm Component, xóa Component, thêm GameObject con, xóa đối tượng con hay tạo Prefab Variant đều ảnh hưởng đến cấu trúc và có cách hiển thị override riêng. Phải kiểm tra cả Hierarchy lẫn Inspector trước khi Apply hàng loạt.

## 3. Những loại override cần nhận biết

Một Prefab instance có thể khác nguồn ở nhiều mức:

| Loại | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Property override** | `Points = 5`, màu khác, `Rigidbody2D.mass` khác | Chỉ thuộc tính được chọn có override; các thuộc tính khác vẫn có thể kế thừa. |
| **Added Component** | Thêm `AudioSource` vào riêng một thể hiện | Apply có thể đưa Component vào asset, làm các instance khác cũng có Component này. |
| **Removed Component** | Gỡ `Collider2D` vốn có ở nguồn khỏi instance | Apply việc xóa có thể gỡ collider khỏi asset và các instance khác. |
| **Added GameObject** | Thêm đối tượng con `ParticleAnchor` bên trong instance | Apply vào đúng nguồn có thể thêm con đó cho các instance khác. |
| **Removed GameObject** | Xóa một GameObject con vốn có ở Prefab nguồn | Revert có thể khôi phục đối tượng con; Apply có thể thay đổi cấu trúc Prefab nguồn. |
| **Override ở Prefab Variant/nested Prefab** | Variant `EliteEnemy` tăng máu; `Room` thay màu instance `Door` lồng bên trong | Xác định rõ **lớp nào sở hữu** override và **asset nào nhận** Apply. |

Trong Inspector, Unity thường hiển thị thuộc tính override bằng **chữ đậm và dấu hiệu trực quan** cạnh trường thay đổi; danh sách `Overrides`/các mục Apply và Revert giúp xem khác biệt trước khi thao tác. Vị trí và nhãn giao diện có thể thay đổi theo phiên bản Unity. Dấu hiệu trong Inspector mang tính hỗ trợ; **danh sách thay đổi thực tế và asset đích** mới quyết định thao tác có an toàn hay không.

### Override đặc biệt ở Transform gốc

Vị trí và hướng quay của **root GameObject** thuộc Prefab instance thường được Unity coi là **default override**, vì các instance cần đặt ở những vị trí khác nhau trong Scene. Các thay đổi mặc định này không được xử lý giống việc đổi một trường script thông thường khi Apply/Revert All. Một số thuộc tính `RectTransform` ở root UI Prefab cũng có quy tắc riêng.

Ví dụ: kéo cùng `Enemy` Prefab tới các điểm spawn khác nhau không có nghĩa là mỗi lần bạn di chuyển một Enemy trong Scene thì Prefab asset phải đổi vị trí. Nếu mục đích là thay bố cục **bên trong** Prefab, hãy mở Prefab Mode và chỉnh GameObject con phù hợp, hoặc kiểm tra chính xác mục override có thể Apply thay vì giả định `Apply All` sẽ đưa mọi thay đổi Transform vào asset.

## 4. Thực hành cơ bản: tạo Prefab và thử property override

Thực hiện trong **một Scene thử nghiệm** của project Unity 2D. Mục tiêu là quan sát tác dụng của ba thao tác; chưa cần viết hệ thống điểm hoàn chỉnh hay tích hợp vật lý và âm thanh.

### 4.1. Tạo Prefab nguồn

1. Tạo GameObject tên `GemPickup` với `SpriteRenderer`, chọn một Sprite đơn giản và đặt màu xanh.
2. Thêm `CircleCollider2D` và bật **Is Trigger** nếu muốn mở rộng thành vật phẩm nhặt bằng va chạm 2D.
3. Tạo script `GemPickupData.cs` như dưới đây, gắn lên GameObject và đặt `Points = 1` trong Inspector.
4. Kéo `GemPickup` từ Hierarchy vào một thư mục trong Project (ví dụ `Assets/Game/Prefabs`) để tạo asset `GemPickup.prefab`.
5. Từ Project, kéo Prefab vào Scene ba lần, đổi tên phần tử Scene thành `Gem_A`, `Gem_B`, `Gem_C` để dễ theo dõi; không đổi tên asset gốc.

```csharp
using UnityEngine;

public sealed class GemPickupData : MonoBehaviour
{
    [SerializeField, Min(1)] private int points = 1;

    public int Points => points;
}
```

**Lưu ý về dữ liệu:** giá trị `[SerializeField]` của `points` được ghi trong asset/Scene của Unity. Sau khi asset đã chứa một giá trị serialize, việc sửa số mặc định `= 1` trong mã C# không phải cách đáng tin cậy để cập nhật mọi instance đã serialize. Hãy thay giá trị trong Inspector đúng phạm vi mong muốn và quan sát override.

### 4.2. Tạo một override có kiểm soát

1. Chọn `Gem_B` trong Hierarchy, tại component `GemPickupData` đặt `Points = 5`.
2. Quan sát dấu hiệu override tại trường `Points` và danh sách `Overrides` của Prefab instance.
3. Chọn `Gem_A` và `Gem_C`: hai thể hiện này vẫn dùng `Points = 1`.
4. Lưu Scene, thoát Play Mode nếu đang chạy. Giá trị 5 là **override được lưu trong Scene** của B, không phải giá trị mới của `GemPickup.prefab`.

Nếu chỉ muốn tạo một vật phẩm hiếm, đây đã là kết quả đúng: một Prefab dùng chung cho hình dáng và Component, mỗi thể hiện có thể cấu hình điểm khác nhau. Không cần tạo Prefab riêng cho từng con số nếu sự khác biệt chỉ là dữ liệu của một thể hiện.

### 4.3. Thay asset để kiểm chứng tính kế thừa

Mở `GemPickup.prefab` trong **Prefab Mode** bằng cách mở asset từ Project. Đổi `Points` của asset từ 1 sang 2, lưu asset và quay lại Scene.

Kết quả kỳ vọng:

| Thể hiện | Trước khi đổi asset | Sau khi đổi asset | Vì sao? |
| --- | ---: | ---: | --- |
| `Gem_A` | 1 | **2** | Không override. |
| `Gem_B` | 5 | **5** | Override 5 được giữ. |
| `Gem_C` | 1 | **2** | Không override. |

Đây là điểm quan trọng khi tổ chức nhiều Scene: một thay đổi trên asset `GemPickup.prefab` có thể ảnh hưởng cả instance nằm trong những Scene **khác** đang tham chiếu cùng asset, khi Scene đó được mở/tải. Cần xem xét nơi tái sử dụng, không chỉ Scene đang hiện trên màn hình.

## 5. Revert: bỏ thay đổi cục bộ và nhận lại giá trị nguồn hiện tại

Sau thí nghiệm trên, `Gem_B` có `Points = 5` trong khi asset là 2. Chọn `Gem_B`, mở mục `Overrides` hoặc menu ngữ cảnh của trường `Points`, chọn thao tác **Revert** phù hợp cho riêng thuộc tính đó. `Gem_B.Points` trở thành 2.

Phân biệt hai phạm vi:

- **Revert một thuộc tính / một thay đổi cụ thể:** chỉ gỡ override được chọn; các thay đổi khác ở instance vẫn còn.
- **Revert All:** gỡ những override thuộc phạm vi mà Unity cho phép trên instance đang chọn. Đây là thao tác rộng; những phần được coi là *default override* hoặc thuộc phạm vi nested/Variant riêng có thể được xử lý theo quy tắc của Unity.

Revert **không quay ngược thời gian** về dữ liệu lúc instance mới được tạo. Ví dụ B đã từng kế thừa `Points = 1`, nhưng sau khi asset thay thành 2, Revert sẽ nhận 2 — giá trị nguồn **hiện tại**.

Với thay đổi cấu trúc:

| Override trên instance | Tác dụng của Revert được chọn |
| --- | --- |
| Thêm `AudioSource` chỉ ở instance | Gỡ Component được thêm ở instance. |
| Xóa `CircleCollider2D` vốn có ở Prefab asset | Khôi phục Component từ nguồn, theo cấu hình nguồn hiện tại. |
| Thêm GameObject con chỉ trong instance | Gỡ đối tượng con được thêm tại lớp override đó. |
| Xóa GameObject con vốn có trong nguồn | Khôi phục đối tượng con nguồn vào instance. |

**Cẩn trọng với dữ liệu thiết kế:** nếu một Level Designer đã cố ý điều chỉnh vài trường của instance để cân độ khó, `Revert All` có thể bỏ các thay đổi đó. Trước khi Revert, xem danh sách override và mục đích của từng mục; ưu tiên Revert từng mục khi chỉ muốn sửa một lỗi.

## 6. Apply: đưa thay đổi từ instance vào Prefab asset

Giả sử asset `GemPickup.prefab` đang có `Points = 2`, các instance A, B, C đều kế thừa 2. Người thiết kế muốn **đổi giá trị mặc định cho mọi viên đá** thành 3. Có hai cách tương đương về mục tiêu:

1. **Sửa trực tiếp Prefab asset:** mở Prefab Mode, chỉnh `Points = 3`, lưu asset.
2. **Apply từ một instance:** chỉnh `Gem_A.Points = 3` ở Scene, kiểm tra override của trường này, sau đó chọn **Apply** đúng property về `GemPickup.prefab`.

Sau Apply đúng phạm vi, asset có `Points = 3`. Những instance **không override `Points`** sẽ nhận 3. Instance nào đang override `Points = 5` vẫn giữ 5. Thay đổi đó áp dụng cả các Scene khác tham chiếu asset, không chỉ nơi thực hiện Apply.

### Apply một mục và Apply All khác nhau ở đâu?

| Lựa chọn | Phạm vi | Rủi ro cần nhận biết |
| --- | --- | --- |
| **Apply property** | Một trường được chọn, ví dụ `Points` | Hẹp, dễ kiểm soát; vẫn phải xác định đúng asset đích. |
| **Apply Component/override cụ thể** | Một nhóm thay đổi của Component hoặc cấu trúc đã chọn | Có thể mang theo nhiều thuộc tính cùng một Component hoặc một mục cấu trúc. |
| **Apply All** | Nhiều override có thể áp dụng ở phạm vi instance được chọn | Dễ đưa nhầm thay đổi mang tính riêng của level vào asset dùng chung. |

Ví dụ thực tế: khi thử một Enemy ở Scene, người lập trình vừa tăng `MaxHealth`, vừa thêm `AudioSource` thử và chỉnh màu cảnh báo chỉ dùng cho boss. Nếu nhấn `Apply All` mà không kiểm tra, Prefab nguồn có thể nhận thêm cả audio và màu boss cho hàng chục kẻ địch khác. **Chỉ Apply thay đổi đã được xác nhận là mặc định mới của loại đối tượng đó.**

### 6.1. Dự đoán ảnh hưởng của Apply theo bảng

Giả sử trước thao tác:

| Nơi | `Points` | Màu Sprite | Override |
| --- | ---: | --- | --- |
| Asset | 2 | Xanh | Nguồn. |
| A | **3** | Xanh | `Points = 3`. |
| B | **5** | Xanh | `Points = 5`. |
| C | 2 | **Đỏ** | Màu đỏ. |

Áp dụng **chỉ `Points = 3` của A** về asset:

| Nơi | `Points` sau Apply | Màu sau Apply | Giải thích |
| --- | ---: | --- | --- |
| Asset | 3 | Xanh | Chỉ thuộc tính `Points` của nguồn đổi. |
| A | 3 | Xanh | A trùng giá trị asset sau Apply; override đã áp dụng không còn cần thiết ở cấp đó. |
| B | **5** | Xanh | Override Points của B được giữ. |
| C | 3 | **Đỏ** | Points kế thừa giá trị mới; override màu vẫn giữ. |

Nếu sau đó Revert Points ở B, B trở về 3. Nếu đổi màu asset thành vàng, A và B đổi vàng trong khi C vẫn đỏ. Bài tập nhỏ này giúp tránh suy luận sai rằng “Apply một instance sẽ ép mọi instance giống hệt instance đó”.

### 6.2. Khi Apply không có tác dụng như mong đợi

Đừng vội bấm lại liên tục. Hãy kiểm tra:

- Thuộc tính có phải override được phép Apply hay thuộc nhóm **default override** của Transform/RectTransform root?
- Đang chọn **Prefab instance** trong Scene, một **nested Prefab**, hay một **Prefab Variant**?
- Target được ghi trong danh sách Apply có đúng asset dự định? Có phải đang sửa **Variant** thay vì Base Prefab?
- Thể hiện cần thay đổi có override riêng nên cố ý không nhận thay đổi từ nguồn không?
- Prefab asset có phải **read-only/imported Model Prefab** không? Với nguồn không sửa trực tiếp được, cân nhắc Prefab Variant hoặc Prefab thường theo quy trình dự án.

Sửa trực tiếp asset trong Prefab Mode và Apply từ instance đều là **thay đổi tài nguyên dùng chung**; cần phối hợp với thành viên thiết kế level và kiểm tra tác động lên các Scene khác.

## 7. Prefab Variant: hai cấp thừa hưởng và hai nơi có thể override

**Prefab Variant** là một Prefab asset kế thừa cấu trúc/giá trị từ một Prefab nguồn, đồng thời lưu những khác biệt cần thiết. Ví dụ `EnemyBase.prefab` có tốc độ 3 và máu 20; `EnemyElite.prefab` được tạo dưới dạng Variant, override máu thành 50 nhưng vẫn dùng tốc độ từ Base. Những instance `EnemyElite` đặt trong Scene lại có thể override tiếp một trường riêng.

```mermaid
flowchart TD
    A[EnemyBase.prefab: HP 20, Speed 3]
    A --> B[EnemyElite.prefab: Variant HP 50]
    B --> C[Elite_A trong Level01: không override]
    B --> D[Elite_B trong Level02: override Speed 4]
```

| Cấp | HP | Speed | Cấp đang sở hữu override |
| --- | ---: | ---: | --- |
| `EnemyBase` asset | 20 | 3 | Nguồn. |
| `EnemyElite` Variant asset | **50** | 3 | Variant override HP; Speed kế thừa Base. |
| `Elite_A` instance của Variant | 50 | 3 | Không override thêm. |
| `Elite_B` instance của Variant | 50 | **4** | Scene instance override Speed. |

Nếu đổi **HP của Base** từ 20 thành 25, Variant vẫn 50 và hai instance vẫn nhận 50, do Variant đã override HP. Nếu đổi **Speed của Base** từ 3 thành 3,5, Variant nhận 3,5; instance A nhận 3,5, còn B giữ override 4. Nếu **Revert HP tại Variant**, Variant nhận HP 25 từ Base và A/B cũng nhận 25 nếu không có override HP ở Scene.

### Apply ở cấp nào?

- Đổi riêng một `Elite_A` trong Scene rồi Apply **vào `EnemyElite` Variant**: các instance của Variant có thể nhận thay đổi mới, nhưng `EnemyBase` không nhất thiết thay đổi.
- Sửa **`EnemyBase`**: mọi Variant/instance không override thuộc tính đó có thể bị ảnh hưởng.
- Revert override của **instance**: trở về giá trị hiện tại của Variant.
- Revert override của **Variant**: trở về giá trị hiện tại của Base.

Khi có nhiều lớp, **Revert không có một “giá trị gốc tuyệt đối” duy nhất**: mỗi cấp kế thừa từ nguồn ngay phía trên nó. Danh sách Apply/Revert của Unity có thể cung cấp nhiều mục tiêu tùy ngữ cảnh; xem tên asset đích trước khi xác nhận. Nếu chỉ cần thay một kẻ địch trong level, không Apply lên Variant hoặc Base.

## 8. Nested Prefab: một Prefab chứa instance của Prefab khác

Một phòng chơi `Room.prefab` có thể chứa instance `Door.prefab` và `Chest.prefab`. Khi đó `Door` là **nested Prefab instance** nằm bên trong `Room`. Cùng một thay đổi trên cửa có thể mang hai ý nghĩa khác nhau:

1. **Sửa mọi cánh cửa trong game:** cập nhật `Door.prefab`, để những nơi không override thừa hưởng.
2. **Chỉ cửa trong mẫu phòng này màu đỏ:** giữ thay đổi đối với nested `Door` như một override trong `Room.prefab` (và không sửa `Door.prefab`). Những instance của `Room` sẽ kế thừa biến thể cửa của phòng.

```mermaid
flowchart LR
    Door[Door.prefab] --> RoomDoor[Door instance nằm trong Room.prefab]
    Room[Room.prefab] --> R1[Room_A ở Scene]
    Room --> R2[Room_B ở Scene]
    RoomDoor --> Room
```

Để ra quyết định, hãy tự hỏi **thay đổi này là đặc tính của mọi Door, mọi Room, hay chỉ một Room instance trong Scene?**

| Mục tiêu | Nơi nên lưu khác biệt |
| --- | --- |
| Mọi Door cần có Collider mới | `Door.prefab`. |
| Mọi Room của một kiểu cần cửa màu đỏ | Override của nested Door trong `Room.prefab` hoặc một Room Variant phù hợp. |
| Chỉ `Room_B` ở level 2 cần cửa bị khóa | Override ở `Room_B` trong Scene, hoặc thiết kế biến thể nếu được dùng lại. |

Ở nested Prefab, menu Apply/Revert thường có nhiều phạm vi. Có thể làm thay đổi `Door.prefab`, `Room.prefab` hoặc Variant liên quan tùy thao tác và ngữ cảnh. **Trước khi Apply, xem rõ tên asset đích**. Để tránh vô tình tác động mọi Door, có thể mở `Room.prefab` ở Prefab Mode và chỉnh đúng phần override của nested instance, rồi kiểm tra lại asset `Door.prefab` chưa bị thay đổi ngoài ý muốn.

Một thay đổi ở **nguồn Door** cũng có thể đi xuyên vào các Room instance, ngoại trừ các thuộc tính đã override ở nested instance hoặc ở cấp cao hơn. Khi debug, kiểm tra theo chuỗi: Base → Variant (nếu có) → nested instance trong asset chứa → instance của asset chứa trong Scene.

## 9. Chỉnh Prefab trong Prefab Mode, Inspector và Play Mode

Ba ngữ cảnh dễ bị nhầm lẫn:

| Ngữ cảnh | Bạn đang sửa ở đâu? | Điều cần nhớ |
| --- | --- | --- |
| **Prefab Mode** mở từ asset ở Project | Cấu trúc/giá trị của Prefab asset hoặc lớp Prefab đang mở | Lưu asset có thể ảnh hưởng nhiều Scene; kiểm tra nested/Variant nếu có. |
| **Scene Editor** với Prefab instance | Instance trong Scene | Sửa một trường thường tạo override tại Scene; muốn đổi nguồn phải chủ động Apply. |
| **Play Mode** | Đối tượng runtime đang chạy thử | Thay đổi runtime thường mất khi thoát Play Mode; không coi thử nghiệm là đã lưu asset. |

Trong phát triển game, script có thể gọi:

```csharp
using UnityEngine;

public sealed class GemSpawner : MonoBehaviour
{
    [SerializeField] private GameObject gemPrefab;
    [SerializeField] private Transform spawnPoint;

    public void SpawnOne()
    {
        if (gemPrefab == null || spawnPoint == null) return;

        Instantiate(gemPrefab, spawnPoint.position, spawnPoint.rotation);
    }
}
```

`Instantiate` tạo một GameObject runtime từ Prefab được tham chiếu. Thay đổi `GemPickupData.Points` trên bản spawn trong lúc chơi chỉ làm đổi trạng thái của đối tượng runtime đó (nếu code có cơ chế sửa), **không tự sửa** `GemPickup.prefab` trên đĩa. Các API như `UnityEditor.PrefabUtility` dành cho **Editor**, không dùng trong build trò chơi. Muốn lưu tiến trình người chơi, dùng hệ thống lưu dữ liệu phù hợp; không dùng Apply Prefab để lưu điểm hay trạng thái tạm thời của một lượt chơi.

Việc đổi giá trị serialize của Prefab khi soạn game cũng khác với **object pooling**: pooling tái sử dụng instance ở runtime nhằm hạn chế tạo/hủy quá thường xuyên. Nguồn Prefab vẫn là định nghĩa khởi tạo, còn dữ liệu phát sinh trong lượt chơi do hệ thống runtime quản lý.

## 10. Quy trình an toàn trước khi Apply thay đổi lớn

Trong nhóm phát triển, một Prefab có thể được tham chiếu bởi nhiều Scene, Variant, prefab chứa và hệ thống spawn. Trước khi Apply thay đổi có phạm vi rộng, làm theo thứ tự:

1. **Xác định ý định:** thay đổi dành cho một instance, mọi instance của một Variant hay tất cả instance của Base Prefab?
2. **Kiểm tra override:** chọn instance, xem danh sách `Overrides`; ghi nhận property, Component và GameObject được thêm/xóa. Chú ý cả các thay đổi do kéo thả trong Hierarchy hoặc chỉnh Inspector trước đó.
3. **Chọn phạm vi nhỏ nhất:** chỉ Apply thuộc tính cần thiết. Nếu nhiều thay đổi liên quan nhau, cân nhắc sửa trực tiếp asset trong Prefab Mode để quan sát đầy đủ cấu trúc.
4. **Xác nhận target:** đặc biệt với Variant và nested Prefab, đọc đúng tên asset sẽ nhận thay đổi.
5. **Kiểm thử mẫu ảnh hưởng:** xem một instance không override, một instance có override và một instance của Variant hoặc một Scene khác đang dùng asset đó.
6. **Kiểm tra gameplay:** collider, layer, trigger, script serialized reference, sprite, âm thanh, animation và cấu hình tài nguyên có hoạt động như mong muốn không?
7. **Lưu có khả năng truy vết:** lưu Scene/Prefab liên quan và tạo commit có mục đích rõ nếu project dùng quản lý phiên bản; nếu cần quay lại, revert một override khác với hoàn tác một commit đã thay cả asset.

Những thay đổi “nhìn có vẻ trang trí” như thêm `AudioSource`, thay `ParticleSystem`, đổi sprite hoặc tăng số GameObject con có thể làm tăng **chi phí CPU, render, âm thanh và bộ nhớ** khi được nhân lên hàng trăm instance. Sau khi Apply tài nguyên được dùng rộng rãi, cần đo lại trong Scene có số instance đại diện và trên thiết bị đích, thay vì chỉ xem một instance trong Editor.

## 11. Các lỗi thường gặp khi quản lý override

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Đã đổi asset nhưng một instance không cập nhật | Instance có override riêng của trường đó | Kiểm tra `Overrides`; Revert đúng trường nếu instance phải kế thừa nguồn. |
| Chỉnh một kẻ địch mà tất cả kẻ địch khác thay đổi | Vô tình Apply lên Prefab asset hoặc chỉnh trực tiếp Prefab Mode | Kiểm tra lịch sử thay đổi, xác nhận nguồn bị sửa và phạm vi cần khôi phục. |
| Revert không về giá trị ban đầu lúc kéo Prefab | Giá trị ở Prefab nguồn đã thay đổi | Revert nhận **nguồn hiện tại**, không phải lịch sử cũ. |
| Một Variant không nhận update từ Base | Variant đã override trường tương ứng | Xem override ở Variant; chỉ Revert khi muốn nhận lại giá trị Base. |
| Áp màu cửa trong phòng nhưng tất cả cửa khác cũng đổi | Apply vào `Door.prefab` thay vì override trong `Room.prefab` | Xác định đúng lớp nested và asset đích; tách biến thể nếu cần. |
| Di chuyển instance mà không thấy Apply vị trí | Transform root được Unity xử lý như default override | Xem quy tắc default override; đặt vị trí riêng trong Scene là bình thường. |
| Revert All làm biến mất Component mới | Component được thêm chỉ tại cấp instance | Kiểm tra danh sách override cấu trúc; Apply đúng nơi nếu muốn nó thành mặc định. |
| Thấy màu đúng trong Editor nhưng build sai | Tài nguyên/tham chiếu khác cấu hình build, hoặc chỉnh lúc Play mà không lưu | Thử ngoài Play, lưu asset và Scene, chạy build kiểm chứng. |
| Sau Apply hiệu năng giảm | Asset dùng chung nhận thêm renderer, collider, hiệu ứng hoặc script | Đo Profiler trong Scene có nhiều thể hiện, xác định chi phí trước/sau. |

**Đừng dùng Unpack Prefab như cách sửa mọi lỗi override.** Unpack làm mất một phần hoặc toàn bộ liên kết Prefab của instance tùy lựa chọn, khiến cập nhật từ asset không còn lan truyền như trước. Chỉ Unpack khi bạn thực sự muốn đối tượng trở thành cấu trúc Scene độc lập và đã cân nhắc chi phí bảo trì; `Revert` và `Apply` mới là công cụ chính để quản lý khác biệt có liên kết.

## 12. Bài tập thực hành: ba viên đá, một Variant và một Prefab lồng

**Đề bài:** Trong project Unity 2D, tạo `GemPickup.prefab` có `GemPickupData.Points = 1`, `SpriteRenderer` màu xanh và `CircleCollider2D` bật trigger. Đặt ba instance A, B, C trong `Level01`. Sau đó:

1. Override `Points = 5` trên B và màu đỏ trên C. Ghi ra giá trị hiện tại của A/B/C và asset.
2. Vào Prefab Mode đổi `Points` của asset từ 1 thành 2. Dự đoán và kiểm chứng Points của từng instance.
3. Revert **chỉ** thuộc tính `Points` trên B. Kiểm tra B nhận giá trị nào; màu đỏ trên C có thay đổi không?
4. Trên A, đổi `Points = 3`, sau đó Apply **chỉ thuộc tính này** về `GemPickup.prefab`. Kiểm tra asset và các instance khác.
5. Tạo Variant `GemRare.prefab` từ Prefab nguồn; trong Variant override `Points = 10`. Đặt một instance của Variant vào `Level02`. Sau đó sửa Points của **Base Prefab** thành 4 và giải thích tại sao Variant có hoặc không thay đổi.
6. (Mở rộng) Tạo `TreasureRoom.prefab` chứa một instance `GemPickup`. Đổi màu **chỉ viên đá nằm trong mẫu phòng**, lưu khác biệt ở `TreasureRoom` rồi quan sát một instance `GemPickup` nằm độc lập ngoài phòng có bị ảnh hưởng không.

Trước khi thử, ghi rõ **thao tác mong đợi**, **asset đích** và **điều gì không được đổi**. Chụp hoặc ghi bảng trạng thái sau mỗi bước. Không chọn `Apply All` chỉ vì nút này nhanh hơn.

### Tự đối chiếu kết quả

| Bước | Kết quả mong đợi |
| --- | --- |
| 1 | Asset/A: 1 và xanh; B: 5 và xanh; C: 1 và đỏ. |
| 2 | Asset/A/C: 2 điểm; B vẫn 5; màu giữ như trước. |
| 3 | B trở thành 2; C vẫn đỏ. |
| 4 | Asset/A/B/C: 3 điểm nếu không còn override Points; C vẫn đỏ. |
| 5 | Variant vẫn 10 điểm do override; Base là 4; một instance Variant không override Points vẫn 10. |
| 6 | Chỉ nested Gem thuộc `TreasureRoom` (và các instance của Room không override) nhận màu riêng của phòng; Gem độc lập vẫn thừa hưởng màu từ `GemPickup` nguồn. |

Nếu kết quả khác bảng, xem lại cấp override và target của Apply/Revert trước khi chỉnh tiếp. Với nested Prefab hoặc Variant, mở từng lớp để tìm nơi khác biệt thực sự đang được lưu; tránh chỉ nhìn màu hoặc con số trên một GameObject ở Scene rồi suy đoán nguồn.

## 13. Tổng kết kiến thức cần áp dụng khi phát triển game

Khi thiết kế GameObject và Prefab trong Unity, hãy xem **Prefab asset là định nghĩa dùng chung**, **Prefab instance là nơi có thể giữ khác biệt cục bộ**, **Apply là thay đổi định nghĩa ở lớp nguồn được chọn**, và **Revert là bỏ khác biệt tại lớp hiện tại để trở về nguồn hiện hành**. Với Variant và nested Prefab, luôn xác định đường kế thừa và asset đích; với Transform root, lưu ý các default override.

Một thay đổi nhỏ có thể lan sang nhiều Scene và hàng trăm thể hiện, làm khác gameplay, vật lý, hình ảnh, âm thanh hoặc chi phí tài nguyên. Vì vậy, trước khi Apply, hãy trả lời ba câu hỏi: **mục nào đang override, muốn đổi ở cấp nào, và những instance nào sẽ kế thừa?** Khi kiểm tra được cả ba, bạn sẽ tận dụng tính tái sử dụng của Prefab mà vẫn kiểm soát được các khác biệt cần thiết giữa từng màn chơi.
