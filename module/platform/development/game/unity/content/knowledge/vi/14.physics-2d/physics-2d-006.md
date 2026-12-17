# Thiết kế platform một chiều và mặt dốc

Trong game platformer 2D, nhân vật thường phải **nhảy xuyên lên từ phía dưới một bệ**, rồi **đáp xuống và đứng trên bệ** khi rơi từ trên xuống. Ở địa hình nghiêng, nhân vật còn phải đi lên dốc, xuống dốc hoặc trượt nếu mặt quá dốc. Hai yêu cầu này có vẻ là việc đặt Collider, nhưng thực chất liên quan đến **lọc tiếp xúc vật lý, hướng pháp tuyến, loại Rigidbody2D và cách điều khiển chuyển động**.

Bài thuộc chương **Vật lý 2D** của **GAME_UNITY**. Kiến thức này hỗ trợ phát triển trò chơi Unity với Scene, GameObject, Prefab, C# và MonoBehaviour; đồng thời giúp phối hợp collider nhân vật, hoạt ảnh, âm thanh khi tiếp đất và tối ưu mô phỏng trên thiết bị đích. Nội dung tập trung vào **PlatformEffector2D cho bệ một chiều**, **PolygonCollider2D cho mặt dốc** và cách thử nghiệm/chẩn đoán khi nhân vật đi xuyên, bị mắc kẹt hoặc trượt sai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **bệ va chạm hai chiều** với **platform một chiều**, hiểu điều kiện để nhân vật đi từ dưới lên nhưng đáp được từ trên xuống.
- Cấu hình `BoxCollider2D`, `PlatformEffector2D`, `Rigidbody2D` và thiết lập **Used By Effector** theo Inspector của phiên bản Unity đang dùng.
- Giải thích **Surface Arc**, hướng **local up** của platform và vì sao xoay GameObject làm thay đổi mặt được phép đứng.
- Dựng một mặt dốc bằng `PolygonCollider2D` hoặc đường biên phù hợp, hiểu pháp tuyến, góc dốc và giới hạn có thể đi được.
- Tránh nhầm **lọc tiếp xúc của PlatformEffector2D** với **truy vấn `Physics2D.Raycast`**.
- Dùng `PhysicsMaterial2D`, lực, trọng lực và các bước vật lý phù hợp để kiểm tra hành vi đi trên dốc.
- Tự dựng Scene thực hành, đọc log tiếp xúc và thử có kiểm soát các cấu hình đúng/sai.

## 2. Tư duy nền tảng: bệ một chiều và mặt dốc

### 2.1. Platform một chiều là gì?

Một platform bình thường với `BoxCollider2D.isTrigger = false` có thể cản vật thể động từ nhiều hướng. Một **platform một chiều** vẫn dùng Collider không phải trigger, nhưng **chỉ giữ lại các tiếp xúc phù hợp theo hướng**, nhờ `PlatformEffector2D`.

Ví dụ:

```text
          Nhân vật rơi xuống
                ↓
        ┌────────────────┐
        │  ONE-WAY       │  ← tiếp xúc mặt trên: được giữ lại
        └────────────────┘
                ↑
          Nhân vật nhảy lên
          từ phía dưới       ← tiếp xúc mặt dưới: được bỏ qua
```

Vì vậy platform một chiều **không đồng nghĩa với trigger**:

| Cấu hình | Đi từ dưới lên | Rơi từ trên xuống | Vật lý phản ứng khi đáp? |
| --- | --- | --- | --- |
| Collider thường (`isTrigger = false`), không Effector | Có thể bị chặn từ dưới. | Bị chặn từ trên. | Có. |
| Collider trigger (`isTrigger = true`) | Đi xuyên. | Cũng đi xuyên. | Không tự giữ nhân vật đứng. |
| Collider thường + `PlatformEffector2D` một chiều | Có thể đi xuyên từ phía dưới. | Được đỡ từ phía trên khi điều kiện tiếp xúc phù hợp. | Có ở mặt tiếp xúc được phép. |

### 2.2. Mặt dốc khác gì?

Mặt dốc là **hình học va chạm có pháp tuyến nghiêng**, thường tạo từ `PolygonCollider2D`, `EdgeCollider2D` hoặc một collider phù hợp hình nền. Một dốc thông thường vẫn là bề mặt va chạm **hai chiều**, trừ khi bạn chủ động dùng Effector và thiết kế lọc tiếp xúc.

Một dốc có thể gây ra các vấn đề:

- Nhân vật kẹt ở điểm nối giữa sàn phẳng và dốc.
- Rigidbody trượt dù người chơi không nhập lệnh di chuyển.
- Sprite nghiêng theo dốc không đúng thiết kế.
- Lệnh di chuyển ngang cứng khiến nhân vật bật lên/đâm vào bề mặt.
- Mặt dốc quá lớn so với **góc đi được tối đa** của gameplay.

**Bệ một chiều và mặt dốc là hai bài toán độc lập nhưng có thể kết hợp**: một bệ có mặt trên nghiêng vẫn có thể dùng `PlatformEffector2D`, miễn hướng, collider và giới hạn lọc tiếp xúc được thiết kế cẩn thận.

## 3. Các Component Physics 2D cần hiểu

| Component/thiết lập | Chức năng | Vai trò trong bài |
| --- | --- | --- |
| `Rigidbody2D` | Tham gia mô phỏng vật lý 2D; có body type Dynamic, Kinematic, Static. | Nhân vật dùng Dynamic để rơi, nhảy và đáp bệ. |
| `BoxCollider2D` | Vùng va chạm hình chữ nhật. | Bệ một chiều và sàn phẳng. |
| `CapsuleCollider2D` | Vùng va chạm có đầu bo tròn. | Nhân vật dễ đi qua cạnh bệ và điểm nối dốc hơn box sắc góc trong nhiều thiết kế. |
| `PolygonCollider2D` | Đường bao đa giác kín, có thể chỉnh các đỉnh. | Mặt dốc đặc với phần đất bên dưới. |
| `EdgeCollider2D` | Tập các đoạn biên không khép kín. | Mặt đất biểu diễn bằng một đường biên; cần xử lý các đầu mút/cạnh nối. |
| `PlatformEffector2D` | Lọc tiếp xúc theo góc và các quy tắc của Effector. | Cho phép đi xuyên từ dưới lên, đứng từ trên xuống. |
| `PhysicsMaterial2D` | Đặt friction và bounciness cho tiếp xúc 2D. | Điều chỉnh xu hướng trượt/bật của nhân vật và dốc. |
| **Layer Collision Matrix 2D** | Quy định layer nào được xét tương tác trong hệ Physics 2D. | Bảo đảm Player vẫn va chạm Ground/OneWay. |

**Không trộn 2D với 3D.** `Rigidbody2D` và `Collider2D` hoạt động trong `Physics2D`; `Rigidbody`, `Collider` và `Physics.Raycast` thuộc hệ 3D và không thay thế trực tiếp các API 2D.

### 3.1. Dynamic, Kinematic và Static trong bài này

- **Dynamic Rigidbody2D:** nhận trọng lực, lực, xung lực và tiếp xúc; thích hợp cho nhân vật dùng vật lý.
- **Kinematic Rigidbody2D:** chủ động điều khiển bằng mã, không nhận lực/trọng lực như Dynamic; tiếp xúc với những body type khác tùy thiết lập, trong đó có **Full Kinematic Contacts** ở các phiên bản hỗ trợ.
- **Static Collider2D** (Collider không có Rigidbody2D): nền tảng đứng yên, phù hợp với Ground, Ramp và OneWay platform cố định.

Trong ví dụ, **Player có Rigidbody2D Dynamic**; còn Ground, Ramp và OneWay **không cần Rigidbody2D**. Đây là cấu hình đơn giản, đủ để có phản ứng tiếp xúc và thử được Effector. Nếu platform **chuyển động**, nên đánh giá thêm Rigidbody2D Kinematic, cách di chuyển qua API physics và hiện tượng mang theo người chơi; không chỉ dịch Transform tùy ý mỗi frame.

## 4. Thiết lập một platform một chiều với `PlatformEffector2D`

### 4.1. Cấu hình tối thiểu

Trong một Scene 2D:

1. Tạo GameObject `OneWayPlatform` với một Sprite tùy chọn để nhìn thấy bệ.
2. Thêm `BoxCollider2D` và bảo đảm **Is Trigger không bật**.
3. Thêm `PlatformEffector2D` trên GameObject sở hữu Collider.
4. Trên Collider, bật **Used By Effector** (hoặc tùy chọn kết nối Effector tương đương trong Inspector của phiên bản Unity đang dùng).
5. Trên `PlatformEffector2D`, bật **Use One Way**.
6. Đảm bảo **Surface Arc** bao phủ hướng mặt trên cần giữ tiếp xúc, thường bắt đầu thử bằng **180°**.
7. Giữ `OneWayPlatform` không xoay, với **local +Y hướng lên**, rồi kiểm tra đường đi từ dưới lên và rơi từ trên xuống.

Một số phiên bản/Inspector có bố cục hoặc tên thuộc tính kết nối Effector khác nhau. Hãy kiểm tra rằng **Collider thật sự đang dùng Effector**, không chỉ đơn thuần có cả hai Component trên cùng GameObject.

### 4.2. Hướng mặt trên và Surface Arc

`PlatformEffector2D` xác định mặt được xét dựa vào **hướng local up của platform** và **góc cung bề mặt (Surface Arc)**. Khi bệ nằm ngang, local +Y hướng lên thường cho hành vi mong muốn: người chơi từ trên xuống được đỡ; từ dưới lên đi xuyên.

Nếu bạn xoay GameObject **180° quanh Z**, local +Y đảo xuống: **phía được giữ tiếp xúc có thể đảo theo**. Đây là lý do nhiều trường hợp “bệ một chiều hoạt động ngược” không phải do mã nhảy mà do **rotation hoặc Surface Arc**.

```mermaid
flowchart TD
    A["Dynamic Player đi vào vùng collider"]
    B{"Collider platform là trigger?"}
    C["Chỉ phát hiện overlap<br/>không đỡ nhân vật"]
    D{"Collider có sử dụng<br/>PlatformEffector2D?"}
    E["Tiếp xúc collider thường<br/>có thể cản từ nhiều phía"]
    F{"Use One Way và hướng<br/>tiếp xúc phù hợp Surface Arc?"}
    G["Giữ tiếp xúc<br/>đỡ nhân vật"]
    H["Bỏ qua tiếp xúc<br/>cho đi xuyên"]
    A --> B
    B -->|"Có"| C
    B -->|"Không"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Có"| G
    F -->|"Không"| H
```

Sơ đồ khái quát **lọc tiếp xúc**. Trong thực tế còn có Layer Matrix, contact geometry, chuyển động và các tùy chọn khác của Effector. `Use Side Friction` và `Use Side Bounce` liên quan đến tiếp xúc phía bên khi được bật/cấu hình; chúng **không phải công tắc chính** để cho đi xuyên từ dưới lên.

### 4.3. Một số thiết lập cần biết

| Thuộc tính | Ý nghĩa thực hành |
| --- | --- |
| **Use One Way** | Bật lọc tiếp xúc một chiều. |
| **Surface Arc** | Góc cung các pháp tuyến tiếp xúc được chấp nhận ở mặt đứng được; cần kiểm chứng khi xoay/nghiêng bệ. |
| **Use One Way Group** | Có thể nhóm hành vi lọc một chiều cho nhiều Collider trong một tình huống va chạm, hữu ích với nhân vật có nhiều Collider. |
| **Use Collider Mask / Collider Mask** | Hạn chế những Layer mà Effector áp dụng quy tắc của nó, khi dùng tùy chọn này. |
| **Use Side Friction / Use Side Bounce** | Điều chỉnh cách ứng xử của tiếp xúc bên, nếu có trong cấu hình. |

Không cần chỉnh tất cả thuộc tính ngay lần đầu. Hãy bắt đầu với một Player có **một CapsuleCollider2D**, một platform có **một BoxCollider2D** và kiểm tra hai hướng chuyển động. Sau khi hoạt động đúng mới thêm sensor, Collider phụ hoặc bệ xoay.

## 5. Dựng mặt dốc bằng `PolygonCollider2D`

Một mặt dốc ổn định cần **hình Collider khớp với mặt người chơi thực sự đứng**, không chỉ Sprite nhìn nghiêng.

### 5.1. Hình học của một dốc đi lên từ trái sang phải

Giả sử `RampRight` nằm tại World Position `(3, -2)`, Rotation `(0, 0, 0)`, Scale `(1, 1, 1)`. Hãy chỉnh đường bao `PolygonCollider2D` có các đỉnh local theo thứ tự vòng quanh hình:

```text
(-2, -0.8) → (-2, 0) → (2, 1.5) → (2, -0.8) → đóng polygon
```

Mặt trên là đoạn nghiêng nối **`(-2,0)` đến `(2,1.5)`**; các cạnh còn lại bao phần đất bên dưới. Vị trí world của hai đầu mặt dốc là:

| Điểm | Local trong RampRight | World |
| --- | --- | --- |
| Đầu trái mặt dốc | `(-2, 0)` | `(1, -2)` |
| Đầu phải mặt dốc | `(2, 1.5)` | `(5, -0.5)` |

Góc nghiêng mặt trên theo trục ngang được tính từ:

\[
\theta = \arctan\left(\frac{\Delta y}{\Delta x}\right)
= \arctan\left(\frac{1.5}{4}\right)
\approx 20.6^\circ.
\]

Đây là một mặt dốc **tương đối thoải** cho bài thử. Trong Editor, sử dụng **Edit Collider** trên `PolygonCollider2D` để đặt đỉnh, hoặc dựng đường viền phù hợp rồi kiểm tra các điểm thực tế trong Scene view. Dùng Sprite hoặc hình nền phù hợp với đường bao; nếu chỉ dùng Sprite hình vuông, hình hiển thị có thể chưa trùng collider cho đến khi bạn thay artwork.

### 5.2. Pháp tuyến và góc dốc

Tại một mặt phẳng nghiêng, **pháp tuyến** là vector vuông góc với bề mặt. Với sàn phẳng hướng lên, pháp tuyến gần `Vector2.up = (0,1)`. Với một dốc đi lên về bên phải, pháp tuyến trên mặt thường nghiêng sang **trái và lên**.

Nếu đã có pháp tuyến tiếp xúc hoặc raycast `normal`:

```csharp
float slopeAngle = Vector2.Angle(surfaceNormal, Vector2.up);
```

Giá trị này cho **độ nghiêng tuyệt đối** của mặt so với phương ngang, nếu `surfaceNormal` đúng là pháp tuyến của **mặt đứng được**. Ví dụ dốc `20.6°` sẽ có góc pháp tuyến so với `Vector2.up` xấp xỉ `20.6°`.

Muốn chọn một mặt có thể đi được:

```csharp
bool walkable = surfaceNormal.y > 0f &&
                Vector2.Angle(surfaceNormal, Vector2.up) <= maxSlopeAngle;
```

Trong đó `maxSlopeAngle` là ngưỡng do game thiết kế, ví dụ `40°`. **Đây là quy tắc gameplay**, không phải lựa chọn mặc định khiến Unity tự khóa dốc. Bạn phải dùng kết quả để quyết định hành vi nhân vật: bước, trượt, nhảy hoặc không nhận đó là mặt đất.

### 5.3. Hướng di chuyển dọc mặt dốc

Với pháp tuyến đã được xác nhận hướng lên, vector tiếp tuyến chỉ về **phía có X dương** có thể tính:

```csharp
Vector2 tangentRight = new Vector2(
    surfaceNormal.y,
    -surfaceNormal.x).normalized;
```

Nếu `surfaceNormal = (0,1)`, tiếp tuyến là `(1,0)`: đi ngang. Nếu mặt dốc đi lên về bên phải, tiếp tuyến có thành phần Y dương: hướng di chuyển “bám dốc”.

**Không cộng `tangentRight * speed` trực tiếp vào `Transform.position` của Rigidbody2D Dynamic mỗi frame.** Dùng tiếp tuyến như **hướng mong muốn** rồi triển khai lực/vận tốc theo thiết kế motor vật lý; xử lý tiếp đất, gia tốc, ma sát và va chạm trong nhịp fixed. Ví dụ trên chỉ minh họa toán học để chọn hướng.

## 6. Ma sát, đầu mút và giới hạn độ dốc

### 6.1. `PhysicsMaterial2D`

Physics Material 2D có các tham số như:

- **Friction:** ảnh hưởng cản trượt trong tiếp xúc vật lý.
- **Bounciness:** ảnh hưởng độ bật khi va chạm.

Mức friction cao có thể làm nhân vật **bám dốc tốt hơn** nhưng cũng có thể làm khó chuyển động mượt khi cọ cạnh. Friction thấp giúp di chuyển ít mắc hơn nhưng nhân vật có thể **tự trượt** dưới tác dụng trọng lực. Không có một giá trị phù hợp mọi game; thử với CapsuleCollider2D của Player và mặt dốc ở những góc khác nhau.

Khi muốn nhân vật “đứng yên trên dốc” đúng kiểu platformer arcade, đôi khi **chỉ thay friction chưa đủ**. Motor có thể phải chủ động xử lý vận tốc theo dốc, cơ chế grounded, gia tốc, ngưỡng dốc hoặc một trạng thái giữ đứng có kiểm soát.

### 6.2. Tránh mắc ở đường nối giữa sàn và dốc

Tình huống dễ gặp:

```text
             /  dốc
            /
───────────/      sàn phẳng
          ↑
        điểm nối
```

Nếu có khe hở nhỏ, hai Collider chồng hình không hợp lý hoặc nhân vật dùng BoxCollider2D có góc sắc, chuyển động có thể giật/mắc ở điểm nối. Các hướng xử lý:

1. Căn đầu mặt dốc khớp cao độ với sàn phẳng; tránh gờ đứng vô ý.
2. Dùng `CapsuleCollider2D` hoặc hình Collider nhân vật phù hợp.
3. Với địa hình nhiều đoạn, cân nhắc `EdgeCollider2D` hoặc `CompositeCollider2D` để tránh các cạnh/điểm nối không mong muốn; thiết lập hợp nhất còn tùy phiên bản Unity.
4. Chỉ chỉnh ma sát/solver sau khi đã chắc **hình Collider** đúng.
5. Dùng gizmos và ray/contact normal để biết nhân vật đang va với mặt dốc hay cạnh đứng.

**Mặt dốc rất đứng** có thể được gameplay coi là tường. Đừng dựa vào độ ma sát để thay thế kiểm tra góc dốc khi game có giới hạn leo rõ ràng.

## 7. Thực hành: tạo Scene thử platform một chiều và mặt dốc

### 7.1. Bố trí các GameObject

Tạo Scene **2D** mới; sử dụng các Sprite đơn giản để quan sát (Sprite Square cho nền/bệ, nhân vật có Sprite và Collider phù hợp). Chuẩn bị:

| GameObject | Vị trí world | Collider / Rigidbody2D | Ghi chú |
| --- | --- | --- | --- |
| `Ground` | `(0,-2.5,0)` | `BoxCollider2D`, không Rigidbody2D | Scale `(12,1,1)`, mép trên tại Y = -2. |
| `OneWayPlatform` | `(-2,0,0)` | `BoxCollider2D` + `PlatformEffector2D` | Scale `(3,0.25,1)`, Is Trigger tắt, Use One Way bật. |
| `RampRight` | `(3,-2,0)` | `PolygonCollider2D`, không Rigidbody2D | Đỉnh local theo mục 5.1; Scale `(1,1,1)`. |
| `Player` | `(-2,2.2,0)` | `CapsuleCollider2D` + `Rigidbody2D` Dynamic | Scale `(0.7,1.2,1)` nếu dùng Sprite Square, Freeze Rotation Z. |

**Lưu ý khi chọn Sprite:** Scale và kích thước Collider tùy Sprite nguồn; bảng giả định Sprite Square 1×1 đơn vị với Collider kích thước mặc định tương ứng. Nếu hình Sprite khác, hãy xem **Edit Collider / Collider Size** để bảo đảm bệ và nhân vật có kích thước thực giống ví dụ.

**Cấu hình Layer:**

1. Tạo Layer `Player` cho Player và Layer `Ground` cho Ground, OneWayPlatform, RampRight.
2. Vào **Project Settings > Physics 2D**, bảo đảm cặp `Player–Ground` được bật trong **Layer Collision Matrix**.
3. Khi dùng raycast kiểm tra mặt đất, chọn **Ground** trong `LayerMask` của script ở mục 8 để không tự raycast trúng Collider của Player.
4. Ground và Ramp là Collider thường; OneWayPlatform là Collider thường **được sử dụng bởi PlatformEffector2D**, không bật Is Trigger.

**Gợi ý Camera:** Camera 2D thường dùng Orthographic, nhìn theo trục Z hướng vào mặt phẳng XY. Đặt Camera để nhìn được vùng từ X khoảng -5 đến 6 và Y khoảng -3 đến 4; thay Orthographic Size/Aspect nếu cần.

### 7.2. Kiểm tra platform từ trên

Với Player bắt đầu `(-2,2.2,0)`, nhấn Play:

1. Rigidbody2D chịu trọng lực và rơi xuống.
2. Player chạm mặt trên OneWayPlatform.
3. Nếu cấu hình đúng, Player **đứng được trên bệ**, không đi xuyên xuống khi rơi.
4. Nếu rơi xuyên, kiểm tra `Is Trigger`, **Used By Effector**, `Use One Way`, `Surface Arc`, Rigidbody2D, Layer Matrix và hướng local +Y.

Nếu Player rơi xuyên ở lần đầu, hãy tạm kiểm tra bệ bằng một BoxCollider2D **không có Effector**: nếu vẫn không có va chạm, nguyên nhân cơ bản có thể là Collider/Layer/Rigidbody chứ chưa chắc Surface Arc.

### 7.3. Kiểm tra platform từ dưới

Dừng Play, trong Edit Mode đặt Player tại `(-2,-1.35,0)` (phía dưới OneWayPlatform nhưng phía trên Ground), rồi Play và tác động xung lực **hướng lên** bằng nút ở script thực hành mục 8.

Kỳ vọng:

1. Player tăng độ cao và **đi xuyên từ dưới lên** OneWayPlatform.
2. Khi Player đạt đỉnh và bắt đầu rơi, mặt trên bệ trở thành vùng có thể đỡ Player.
3. Nếu Player đập đầu vào underside, kiểm tra bệ chưa được nối Effector hoặc hướng Surface Arc đang ngược.
4. Nếu Player đi xuyên xuống luôn, kiểm tra thời điểm rơi, độ cao tương đối của Collider và bề mặt được cho phép.

Xung lực phải đủ để **đưa toàn bộ Collider của Player lên trên mặt bệ** trước khi trọng lực kéo xuống. Nếu chỉ phần đầu chạm underside rồi rơi xuống, không thể kết luận Effector bị lỗi.

## 8. Script quan sát: lực nhảy, va chạm và góc dốc

Tạo `Assets/Scripts/PlatformSlopeLab2D.cs` với nội dung:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D), typeof(Collider2D))]
public sealed class PlatformSlopeLab2D : MonoBehaviour
{
    [Header("Phát hiện mặt đất")]
    [SerializeField] private LayerMask groundLayers;
    [SerializeField, Min(0.05f)] private float probeExtra = 0.25f;
    [SerializeField, Range(0f, 89f)] private float maxSlopeAngle = 40f;

    [Header("Xung lực thử nghiệm")]
    [SerializeField, Min(0f)] private float jumpImpulse = 12f;
    [SerializeField, Min(0f)] private float pushImpulse = 2.5f;

    private Rigidbody2D body;
    private Collider2D bodyCollider;
    private RaycastHit2D groundHit;
    private float angle;
    private bool walkable;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
        bodyCollider = GetComponent<Collider2D>();
    }

    private void FixedUpdate()
    {
        Bounds bounds = bodyCollider.bounds;
        Vector2 origin = bounds.center;
        float distance = bounds.extents.y + probeExtra;

        groundHit = Physics2D.Raycast(
            origin, Vector2.down, distance, groundLayers);

        walkable = false;
        angle = 0f;

        if (groundHit.collider != null && groundHit.normal.y > 0f)
        {
            angle = Vector2.Angle(groundHit.normal, Vector2.up);
            walkable = angle <= maxSlopeAngle;
        }

        Debug.DrawRay(origin, Vector2.down * distance, Color.yellow);
    }

    private void OnCollisionEnter2D(Collision2D collision)
    {
        if (collision.contactCount == 0)
        {
            return;
        }

        ContactPoint2D contact = collision.GetContact(0);
        Debug.Log(
            "COLLISION: " + collision.collider.name +
            ", normal = " + contact.normal,
            this);
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12f, 12f, 365f, 200f),
            GUI.skin.box);

        string groundName = groundHit.collider != null
            ? groundHit.collider.name : "(không có)";

        GUILayout.Label("PHYSICS 2D: ONE-WAY + SLOPE");
        GUILayout.Label("Raycast hit: " + groundName);
        GUILayout.Label("Slope angle: " + angle.ToString("F1") + " deg");
        GUILayout.Label("Walkable by angle: " + walkable);

        if (GUILayout.Button("Jump: impulse up"))
        {
            body.AddForce(
                Vector2.up * jumpImpulse, ForceMode2D.Impulse);
        }

        if (GUILayout.Button("Push Right"))
        {
            body.AddForce(
                Vector2.right * pushImpulse, ForceMode2D.Impulse);
        }

        if (GUILayout.Button("Push Left"))
        {
            body.AddForce(
                Vector2.left * pushImpulse, ForceMode2D.Impulse);
        }

        GUILayout.EndArea();
    }
}
```

### 8.1. Cách chạy

1. Gắn script `PlatformSlopeLab2D` vào **Player** có Rigidbody2D Dynamic và CapsuleCollider2D.
2. Trong Inspector, trường **Ground Layers** chỉ chọn Layer `Ground` (không chọn Layer `Player`).
3. Đặt Rigidbody2D: **Gravity Scale = 2.5** để thử rơi/nhảy; **Freeze Rotation Z** để nhân vật không lăn khi va mặt dốc. Nếu bài test cần ít rung, có thể thử **Interpolate** khi phù hợp.
4. Giữ `Jump Impulse = 12` và `Push Impulse = 2.5` ban đầu. Điều chỉnh khi khối lượng, trọng lực, friction hoặc Collider của dự án khác.
5. Khi Play, dùng các nút **Jump**, **Push Right**, **Push Left** trong Game view; không cần cài Input System package hoặc thiết lập bàn phím.
6. Quan sát **Console** có log `COLLISION`, **Scene view** có ray vàng và HUD hiển thị Collider trúng ray, góc pháp tuyến và điều kiện walkable.

**Giới hạn có chủ ý:** đây là **công cụ thực nghiệm**, chưa phải controller nhân vật hoàn chỉnh. Nút Jump cho phép thêm xung lực cả khi đang ở trên không; `walkable` chỉ **đánh giá pháp tuyến của kết quả raycast**, chưa khóa nhảy hoặc thay đổi motor. Một raycast có thể trúng Collider mà bộ giải vật lý **đã bỏ qua tiếp xúc** do PlatformEffector2D; vì vậy **raycast hit không đủ để chứng minh grounded**.

### 8.2. Đo dốc

1. Dừng Play, trong Edit Mode chuyển Player đến khoảng **`(0,-0.7,0)`** để bắt đầu ở vùng sàn bên trái RampRight.
2. Play và nhấn **Push Right** một vài lần nếu cần. Nhân vật tiến về dốc khi còn đủ xung lượng.
3. Khi ray vàng đang trúng **mặt trên RampRight**, HUD hiển thị góc gần **20,6°** (có thể thay đổi nếu ray chạm cạnh/điểm nối).
4. Đặt **Max Slope Angle = 15°**: cùng bề mặt có thể cho `walkable = false`.
5. Đặt lại **Max Slope Angle = 40°**: bề mặt có thể cho `walkable = true`.

**Quan trọng:** đổi ngưỡng trên chỉ đổi **giá trị chẩn đoán**. Player vẫn chịu Physics bình thường. Để làm cơ chế “không leo được dốc trên 40°”, controller phải đọc kết quả và **áp dụng chính sách di chuyển** phù hợp.

## 9. Gộp một chiều và mặt dốc: những điều cần kiểm tra

Nếu muốn **một bệ có mặt trên nghiêng** nhưng nhân vật vẫn nhảy xuyên từ dưới lên:

1. Dùng `EdgeCollider2D` hoặc `PolygonCollider2D` có bề mặt nghiêng phù hợp.
2. Đặt `PlatformEffector2D` trên GameObject dùng Collider, nối Collider với Effector.
3. Giữ Collider **Is Trigger = false** và bật **Use One Way**.
4. Chọn **Surface Arc và hướng local +Y** sao cho các pháp tuyến mặt trên mong muốn được giữ tiếp xúc, trong khi underside bị bỏ qua.
5. Thử ở **cả hai hướng**: nhảy xuyên từ dưới, đáp từ trên, đi qua hai đầu bệ.
6. Khi Collider có nhiều cạnh, xem cả phản ứng tại **đầu mút và cạnh bên**, không chỉ ở giữa mặt nghiêng.

Không nên sao chép máy móc một **Surface Arc** từ bệ phẳng sang mọi bệ nghiêng. Nếu mặt quá dốc, pháp tuyến có thể nằm gần hoặc ngoài cung được chấp nhận; cần điều chỉnh arc và cân nhắc liệu mặt ấy có nên đứng được về mặt thiết kế.

### 9.1. Nhiều Collider trên Player

Nhân vật đôi khi có Collider thân, chân và vùng nhận đòn. Nếu tất cả đều tham gia tiếp xúc platform, có thể xảy ra tình huống **Collider này bị bỏ qua một chiều, Collider kia vẫn bị chặn**, khiến nhân vật vướng mép bệ. Các hướng xử lý:

- Tách **Collider va chạm chính** khỏi sensor trigger và hurtbox.
- Kiểm tra `Use One Way Group` khi loại cấu hình đó phù hợp.
- Thử từ dưới bệ ở nhiều vị trí x, đặc biệt gần hai đầu.
- Đừng dùng nhiều Collider có hình chồng lấn chỉ để che lỗi cảm biến.

### 9.2. Chủ động rơi xuyên xuống (drop-through)

PlatformEffector2D một chiều cho phép **đi lên từ dưới**, nhưng **không tự biết người chơi muốn chủ động đi xuyên xuống** khi đang đứng trên bệ. Để có nút “Down + Jump”, cần một cơ chế riêng.

Một hướng kỹ thuật là tạm bỏ qua **cặp Collider Player–platform**:

```csharp
// playerCollider và platformCollider là Collider2D đã gán.
Physics2D.IgnoreCollision(playerCollider, platformCollider, true);

// Cho Player di chuyển xuống; chờ đến khi toàn bộ Collider
// của Player đã vượt xuống dưới platform theo world geometry.

// Sau khi đã tách khỏi platform:
Physics2D.IgnoreCollision(playerCollider, platformCollider, false);
```

Đây là **mẫu ý tưởng**, không phải script đầy đủ: cần theo dõi cặp Collider nào đang bị bỏ qua, kiểm tra việc Player đã rời platform, phục hồi trạng thái khi reset/disable và xử lý nhiều platform nếu có. Nếu bật lại va chạm quá sớm khi hai Collider còn overlap, Player có thể bị đẩy bất thường; nếu quên phục hồi, người chơi sẽ tiếp tục rơi xuyên bệ. Tắt `PlatformEffector2D` toàn cục chỉ để cho một Player đi xuống có thể ảnh hưởng cả những nhân vật khác.

## 10. Chẩn đoán những lỗi phổ biến

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Player không nhảy xuyên được từ dưới lên. | `isTrigger` sai, Collider chưa nối Effector, `Use One Way` tắt, Surface Arc/hướng local +Y sai. | Kiểm tra từng thiết lập, thử bệ phẳng ở Rotation Z = 0. |
| Player rơi xuyên bệ từ phía trên. | Bệ đang là trigger, Effector lọc sai mặt, Player chưa vượt hẳn mặt bệ hoặc lọc Layer. | Thử thả Player từ cao xuống, bật gizmos và kiểm tra Collider thực. |
| Player không va chạm sàn hay dốc. | Collider thiếu/disabled, Rigidbody2D/Layer/Physics 2D chưa đúng. | Kiểm tra đúng Collider2D, Dynamic body, Layer Matrix 2D. |
| Nhảy từ dưới lên chạm mép thì bị mắc. | Cạnh bên Collider còn tạo tiếp xúc hoặc Player có nhiều Collider. | Thử giữa bệ rồi gần mép; xem Surface Arc, collider shape, One Way Group. |
| Trên dốc Player bị kẹt ở chân dốc. | Có gờ đứng do polygon hoặc điểm nối hai Collider. | Chỉnh đỉnh, khớp bề mặt và thử CapsuleCollider2D. |
| Player trượt dù không điều khiển. | Trọng lực tác động dọc dốc, ma sát không giữ đủ. | Thử PhysicsMaterial2D và chính sách đứng yên của motor. |
| Slope HUD báo 0° hoặc không có hit. | Raycast trượt khỏi Collider, Ground LayerMask sai hoặc hit cạnh khác. | Bật ray gizmo, kiểm tra layer, origin, distance và normal. |
| Raycast báo trúng platform nhưng Player vẫn đi xuyên. | Raycast query độc lập với bộ lọc tiếp xúc một chiều. | Không dùng raycast hit đơn lẻ làm cờ grounded; xét chuyển động/contact. |
| Nhân vật bật khỏi dốc khi chuyển động nhanh. | Điều khiển Dynamic Rigidbody2D bằng Transform hoặc va chạm ở đầu mút. | Dùng physics API trong FixedUpdate, kiểm tra collider và step. |
| Đáp bệ không ổn định ở tốc độ cao. | Chuyển động lớn trên mỗi bước; phát hiện va chạm không đủ. | Thử Collision Detection phù hợp, Collider dày hơn, fixed timestep hợp lý. |
| Đổi rotation bệ làm chiều one-way đảo. | Surface Arc dựa trên local up của GameObject. | Kiểm tra Transform rotation và hướng mong muốn. |
| Chọn Ground LayerMask mà không nhận Player. | LayerMask chỉ dùng cho truy vấn, không đổi layer của Player. | Đặt Player/ground đúng Layer; kiểm tra Physics 2D Layer Matrix riêng. |

### 10.1. Vì sao `RaycastHit2D.normal` không luôn bằng pháp tuyến tiếp đất?

`Physics2D.Raycast` có thể gặp tình huống origin **nằm bên trong một Collider**, khi đó normal của hit không đại diện cho mặt trên mà Player đang đứng. Raycast cũng có thể chạm **cạnh đứng** của dốc, hoặc trúng một bệ one-way mà Player đang đi xuyên vì Effector bỏ qua tiếp xúc.

Vì vậy, grounded detection tốt cho game thực có thể cần:

- Sensor tại chân, `Collider2D.Cast`/`Rigidbody2D.Cast` hoặc nhiều raycast theo thiết kế.
- Lọc Layer và loại bỏ trigger nếu không muốn tính chúng là đất.
- Kiểm tra pháp tuyến **hướng lên và nằm trong ngưỡng dốc**.
- Kết hợp trạng thái Rigidbody2D, contact thực tế và hysteresis/coyote time khi gameplay cần.

Đừng bắt buộc mọi trò chơi dùng một cách duy nhất. Mục tiêu là **hiểu giới hạn của tín hiệu** đang đọc trước khi ra quyết định “đang đứng trên nền”.

## 11. Quy trình hoàn thiện và đo trên thiết bị đích

Khi mở rộng từ demo sang game có animation, âm thanh và Prefab:

1. Biến OneWayPlatform và Ramp thành **Prefab** để các màn chơi dùng chung hình Collider, Layer và material được kiểm chứng.
2. Xác định rõ một **Collider chính** chịu va chạm và các Collider sensor/hurtbox có vai trò riêng.
3. Tổ chức controller: đọc input ở `Update` hoặc Input System callback; áp dụng chuyển động vật lý trong `FixedUpdate` theo kiến trúc.
4. Kiểm thử **nhảy lên từ dưới**, **đáp từ trên**, **băng qua mép**, **rơi xuyên theo lệnh**, **đổi dốc**, **đổi chiều chạy**, **Pause/Resume**.
5. Kiểm tra Animator dùng trạng thái grounded và slope từ một nguồn tin cậy; âm thanh tiếp đất không được phát mỗi bước Stay.
6. Dùng **Physics 2D Debug/Scene Gizmos** và **Profiler > Physics 2D / CPU Usage** khi phù hợp để xem số collider, số contact, chi phí xử lý.
7. Kiểm thử trên **thiết bị đích** và ở các mức FPS khác nhau. Bước vật lý cố định không có nghĩa có đúng một `FixedUpdate` cho mỗi frame render.

Tránh tăng tùy tiện số Collider, giảm `Time.fixedDeltaTime` quá mức hoặc dùng quá nhiều raycast cho mỗi nhân vật trước khi đo. Kích thước Collider và cấu trúc địa hình thường có ảnh hưởng lớn tới chất lượng tiếp xúc lẫn hiệu năng.

## 12. Bài tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Trigger hay one-way?

Một bệ cho phép Player nhảy xuyên từ dưới nhưng phải đỡ Player từ trên. Chỉ bật `BoxCollider2D.isTrigger = true` có giải quyết được không? Cần thêm thành phần/thiết lập nào?

### Bài 2 — Hướng bệ

Một platform đã có PlatformEffector2D hoạt động đúng. Người thiết kế xoay GameObject 180° quanh Z. Hành vi một chiều có thể thay đổi ra sao và cần kiểm tra điều gì?

### Bài 3 — Góc dốc

Một dốc tăng độ cao `2` đơn vị trong quãng ngang `5` đơn vị. Tính góc dốc gần đúng. Nếu `maxSlopeAngle = 30°` thì mặt này thường được coi là walkable theo quy tắc ở mục 5 không?

### Bài 4 — Ma sát và điểm nối

Nhân vật trượt khi đứng trên dốc và mắc ở chân dốc. Bạn sẽ kiểm tra ít nhất ba nhóm nguyên nhân nào trước khi tăng lực motor?

### Bài 5 — Raycast và grounded

Player đang nhảy từ dưới lên qua bệ một chiều. Một raycast báo trúng Collider của bệ. Có thể kết luận Player **đã được Physics đỡ trên bệ** không? Vì sao?

### Bài 6 — Drop-through

Nhân vật đang đứng trên OneWayPlatform và người chơi nhấn Down + Jump để đi xuống. Vì sao chỉ cấu hình Use One Way chưa đủ? Nếu dùng `Physics2D.IgnoreCollision`, khi nào có thể phục hồi va chạm?

### Bài 7 — Chẩn đoán

Trong một Scene, Player rơi xuyên cả Ground thường lẫn OneWayPlatform. Nêu thứ tự kiểm tra: Collider, Rigidbody2D, Layer Matrix, rồi mới tới Effector — tại sao nên đi theo thứ tự đó?

### Tự đối chiếu

1. **Bài 1:** Không. Trigger chỉ phát hiện chồng lấn, không tự đỡ nhân vật. Cần Collider không trigger, `PlatformEffector2D`, Collider được kết nối với Effector, bật `Use One Way` và kiểm tra Surface Arc/hướng.
2. **Bài 2:** Local up đảo hướng, nên mặt được giữ tiếp xúc có thể đổi từ trên sang dưới. Kiểm tra Rotation Z, Surface Arc, các cạnh bệ và thử cả hai hướng.
3. **Bài 3:** `arctan(2/5) ≈ 21,8°`, nhỏ hơn 30°, nên **walkable theo ngưỡng góc** nếu normal đúng là mặt trên. Kết quả này chưa tự làm motor chặn hay cho phép leo.
4. **Bài 4:** Xem hình và điểm nối Collider, loại Collider nhân vật/đầu mút, ma sát và bounciness của PhysicsMaterial2D, lực trọng trường, cách điều khiển Rigidbody2D và ngưỡng dốc.
5. **Bài 5:** Không. Raycast query có thể thấy Collider ngay khi Effector đang bỏ qua tiếp xúc vật lý. Cần tín hiệu grounded có kiểm chứng từ contact, hướng di chuyển và pháp tuyến hợp lệ.
6. **Bài 6:** One-way cho đi từ dưới lên, không tự tạo hành vi rơi xuyên xuống theo lệnh. Chỉ phục hồi collision pair khi Player đã **ra khỏi vùng va chạm** và vòng đời/cặp collider còn hợp lệ.
7. **Bài 7:** Nếu cả Ground thường cũng không đỡ Player, lỗi có khả năng nằm ở cấu hình Physics 2D cơ bản: Collider2D/Rigidbody2D, enabled/active, layer filtering, body type, gravity hoặc vị trí; Effector chỉ ảnh hưởng OneWayPlatform.

## 13. Checklist và ghi nhớ

- [ ] Bệ một chiều có Collider2D **không trigger**, dùng đúng `PlatformEffector2D` và bật `Use One Way`.
- [ ] Kiểm tra **Used By Effector**, Surface Arc và hướng local +Y trước khi nghi ngờ code nhân vật.
- [ ] Có ít nhất một Rigidbody2D tham gia cặp tiếp xúc phù hợp; demo dùng Player Dynamic, platform Static.
- [ ] Ground/Ramp có collider thật, đúng Layer và không lẫn Physics 3D.
- [ ] Polygon/Edge Collider mô tả mặt dốc liền mạch, không có gờ/đường nối vô ý.
- [ ] Góc dốc được tính từ **pháp tuyến mặt trên** và so với ngưỡng do gameplay đặt.
- [ ] Chỉ xem `PhysicsMaterial2D` là một yếu tố của hành vi trượt/bám, không phải controller hoàn chỉnh.
- [ ] Raycast phát hiện hình Collider không đồng nghĩa đã có **contact được solver giữ lại**.
- [ ] Nếu hỗ trợ drop-through, luôn dọn/phục hồi trạng thái bỏ qua va chạm đúng lúc.
- [ ] Thử nghiệm nhảy xuyên, đáp, mép bệ, đầu dốc, dốc cao, Pause và nhiều Collider.
- [ ] Kiểm tra sự ổn định và chi phí Physics 2D trên thiết bị đích trước khi mở rộng hàng loạt Prefab.

**Kết luận:** platform một chiều được tạo bằng **Collider2D không phải trigger + PlatformEffector2D lọc tiếp xúc**, trong khi mặt dốc là bài toán **hình học Collider, pháp tuyến, ma sát và chính sách di chuyển**. Khi tách rõ cấu hình physics, tín hiệu raycast/contact và quyết định gameplay, bạn có thể thiết kế bệ nhảy xuyên và địa hình nghiêng ổn định, dễ tái sử dụng trong các Scene và Prefab của trò chơi Unity.
