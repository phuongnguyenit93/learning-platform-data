# Áp dụng lực, xung lực và thay đổi vận tốc theo mô hình chuyển động

> **Chương:** Vật lý 3D  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một thùng hàng bị đẩy liên tục, quả bóng nhận một cú sút và nhân vật cần chuyển động ngay theo hướng joystick có thể đều sử dụng `Rigidbody`, nhưng **không nhất thiết được điều khiển bằng cùng một API**. Đẩy bằng lực tạo gia tốc theo thời gian; cú sút tạo biến thiên động lượng gần như tức thời; còn gán vận tốc trực tiếp áp một quy tắc điều khiển thay cho quá trình tăng tốc tự nhiên.

Bài học tập trung vào việc chọn **`Rigidbody.AddForce` với bốn `ForceMode`** hoặc **thay đổi vận tốc** theo mô hình chuyển động mong muốn. Bạn cũng sẽ tính được biến thiên vận tốc, xử lý input đúng nhịp vật lý và dựng scene đối chiếu trong Unity Editor.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả vai trò của `Rigidbody`, khối lượng, lực, xung lực, vận tốc và trọng lực trong vật lý 3D.
2. Phân biệt `ForceMode.Force`, `Acceleration`, `Impulse` và `VelocityChange` bằng đơn vị, công thức và tình huống sử dụng.
3. Tính biến thiên vận tốc lý tưởng khi biết khối lượng, độ lớn lực và thời lượng tác dụng.
4. Áp lực và xung lực trong `FixedUpdate`, đồng thời ghi nhận input ngắn ở `Update`.
5. Đọc/đặt vận tốc tuyến tính của Rigidbody trong Unity 6 và các phiên bản dùng API `velocity`.
6. Chọn giữa lực vật lý, đặt vận tốc và di chuyển kinematic theo yêu cầu gameplay; tránh các cách làm xung đột engine vật lý.
7. Thực hiện thí nghiệm thay khối lượng và chế độ lực, dự đoán kết quả rồi đối chiếu quan sát.
8. Chẩn đoán lỗi phổ biến như nhân sai `fixedDeltaTime`, bỏ lỡ phím bấm, vật thể không chuyển động hoặc bị giật hình.

## 2. Mô hình vật lý trước khi viết code

### 2.1. Những đại lượng quan trọng

| Đại lượng | Ký hiệu | Đơn vị trong mô hình SI | Ý nghĩa với Rigidbody |
| --- | --- | --- | --- |
| Khối lượng | `m` | kg | Mức quán tính; cùng lực thì vật nặng hơn tăng tốc chậm hơn. |
| Lực | `F` | N = kg·m/s² | Tác động làm thay đổi vận tốc theo thời gian. |
| Gia tốc | `a` | m/s² | Mức biến thiên vận tốc theo giây. |
| Vận tốc | `v` | m/s | Độ lớn và hướng chuyển động tại thời điểm xét. |
| Xung lực | `J` | N·s | Tác động làm biến đổi động lượng, thường mô hình hóa một cú tác động ngắn. |
| Bước mô phỏng | `Δt` | giây | Khoảng thời gian giữa hai bước vật lý. |

Với quy ước **1 Unity world unit xấp xỉ 1 mét** và các giá trị thiết lập nhất quán, các công thức cơ bản dễ áp dụng hơn. Engine không bắt buộc mọi art asset phải theo tỷ lệ này; nếu quy mô quá nhỏ/lớn hoặc đơn vị không thống nhất, kết quả vật lý có thể khó điều chỉnh.

Định luật Newton cho vật có khối lượng không đổi:

```text
F = m × a
a = F / m
Δv ≈ a × Δt = (F / m) × Δt
```

Ví dụ một khối nặng **2 kg**, chịu lực không đổi **10 N** theo trục X trong **0,5 giây**, bỏ qua lực khác:

- Gia tốc: `10 / 2 = 5 m/s²`.
- Biến thiên vận tốc: `5 × 0,5 = 2,5 m/s`.

Đây là tính toán lý tưởng. Trong Unity, trọng lực, damping, lực cản tiếp xúc, va chạm, ràng buộc Rigidbody và các bước mô phỏng rời rạc đều có thể thay đổi vận tốc quan sát được.

### 2.2. Xung lực khác lực liên tục

Xung lực là tích phân lực theo thời gian, và trong trường hợp đơn giản:

```text
J = m × Δv
Δv = J / m
```

Một xung lực **10 N·s** tác động lên cùng vật **2 kg** tạo biến thiên vận tốc lý tưởng **5 m/s**. Đây không phải “10 N được áp trong một frame”: nó là một đại lượng khác đơn vị, phù hợp khi mô tả một cú sút, va đập hoặc hành động bật nhảy ngắn.

Cần phân biệt ba câu hỏi thiết kế:

- Vật cần **tiếp tục tăng tốc khi người chơi giữ nút**? Cân nhắc lực hoặc gia tốc.
- Vật cần **nhận một cú đẩy duy nhất khi sự kiện xảy ra**? Cân nhắc xung lực hoặc thay đổi vận tốc tức thời.
- Vật cần **đạt tốc độ điều khiển mong muốn ngay**, ví dụ di chuyển arcade? Có thể cần điều khiển vận tốc trực tiếp, thường kèm quy tắc giới hạn tốc độ và xử lý va chạm.

## 3. Bốn ForceMode của Rigidbody.AddForce

Cú pháp chung:

```csharp
body.AddForce(direction * magnitude, ForceMode.Force);
```

`direction` nên biểu diễn hướng có ý nghĩa (thường là vector đã chuẩn hóa), còn `magnitude` có **đơn vị phụ thuộc `ForceMode`**.

| `ForceMode` | Giá trị truyền vào được hiểu là | Biến thiên vận tốc lý tưởng | Có phụ thuộc khối lượng? | Tình huống phù hợp |
| --- | --- | --- | --- | --- |
| `Force` | Lực, đơn vị N | `Δv = F × Δt / m` | **Có** | Động cơ, lực đẩy duy trì, kéo/đẩy vật. |
| `Acceleration` | Gia tốc, m/s² | `Δv = a × Δt` | **Không** | Điều khiển nhiều vật với cùng gia tốc dù khác khối lượng. |
| `Impulse` | Xung lực, N·s | `Δv = J / m` | **Có** | Cú sút bóng, va đập, nhảy bằng xung lực. |
| `VelocityChange` | Mức đổi vận tốc, m/s | `Δv = giá trị truyền vào` | **Không** | Tăng/giảm vận tốc tức thời bất kể khối lượng. |

Các công thức trên là **mô hình đơn giản theo một hướng**, trước khi tính va chạm và các ảnh hưởng khác. `AddForce` đưa tác động vào hệ thống vật lý; kết quả được tích hợp bởi engine theo bước mô phỏng.

### 3.1. Hai nhóm tác động

**Theo thời gian:** `Force` và `Acceleration` thường được gọi **trong mỗi `FixedUpdate` mà tác động còn hiệu lực**. Hệ thống vật lý sử dụng timestep để tích lũy sự thay đổi vận tốc.

**Một lần:** `Impulse` và `VelocityChange` phù hợp cho **sự kiện rời rạc**. Gọi lại chúng ở nhiều bước vật lý sẽ cộng thêm nhiều lần, không còn là “một cú đẩy”.

### 3.2. Không nhân thêm deltaTime vào AddForce theo thói quen

Đúng khi dùng lực mỗi bước:

```csharp
private void FixedUpdate()
{
    body.AddForce(
        Vector3.forward * thrustNewtons,
        ForceMode.Force
    );
}
```

Thông thường **không tự nhân `Time.fixedDeltaTime`** vào `thrustNewtons` ở lời gọi trên: `ForceMode.Force` đã có ngữ nghĩa lực được engine tích hợp theo thời gian.

Tương tự, không biến một xung lực thành `impulse * Time.fixedDeltaTime` nếu biến `impulse` đã biểu diễn N·s. Tự nhân thêm làm kết quả nhỏ hơn không đúng ý nghĩa đơn vị.

Ngoại lệ là khi **chính bạn tính một đại lượng khác** trước khi gọi API, chẳng hạn tự tính xung lực từ một lực kéo dài trong một khoảng thời gian xác định. Khi đó hãy nêu rõ phép đổi đơn vị, không coi đó là quy tắc áp dụng chung cho mọi `AddForce`.

## 4. Chọn mô hình chuyển động theo yêu cầu gameplay

| Đối tượng/hành vi | Cách tiếp cận thường phù hợp | Vì sao |
| --- | --- | --- |
| Xe hoặc tên lửa có động cơ đẩy, cần cảm giác quán tính | `AddForce(..., ForceMode.Force)` | Khối lượng và lực đẩy cùng tham gia tốc độ tăng tốc. |
| Nhiều vật có khối lượng khác nhau nhưng muốn gia tốc giống nhau | `ForceMode.Acceleration` | Mô hình gia tốc không phụ thuộc mass. |
| Quả bóng nhận một cú đá | `ForceMode.Impulse` | Mô hình cú tác động ngắn và bảo toàn ảnh hưởng khối lượng. |
| Dash tức thời tăng tốc cùng mức cho vật nặng/nhẹ | `ForceMode.VelocityChange` | Thay đổi vận tốc trực tiếp, không phụ thuộc mass. |
| Nhân vật arcade cần tốc độ ngang chính xác theo input | Gán vận tốc ngang mục tiêu | Chấp nhận bớt tính tự nhiên để kiểm soát phản hồi. |
| Platform hoặc vật cản được điều khiển bằng đường đi cố định | `Rigidbody.MovePosition` với Rigidbody kinematic khi phù hợp | Dịch chuyển theo bước vật lý thay vì dùng lực tác động lên vật dynamic. |
| Nhân vật dùng `CharacterController` | API di chuyển của CharacterController | Không dùng `Rigidbody.AddForce` nếu không có Rigidbody dynamic điều khiển. |
| Hiệu ứng trang trí không cần va chạm vật lý | Transform/animation theo frame | Không cần thêm Rigidbody chỉ để dịch chuyển hình ảnh. |

Không có một ForceMode “tốt nhất” cho mọi game. Một trò chơi mô phỏng lái xe ưu tiên lực và quán tính; trò chơi platformer arcade có thể ưu tiên đặt vận tốc ngang để nhân vật đổi hướng rõ ràng. Yếu tố quyết định là **hợp đồng chuyển động**: tốc độ phản hồi, ảnh hưởng khối lượng, va chạm, trọng lực và mức kiểm soát của người chơi.

### 4.1. Rigidbody dynamic và kinematic

Một **Rigidbody dynamic** (`isKinematic = false`) được engine tích hợp với các lực, trọng lực và tương tác va chạm. Các ví dụ `AddForce` của bài này giả định đối tượng **dynamic**.

Một **Rigidbody kinematic** (`isKinematic = true`) không phản ứng với lực như một Rigidbody dynamic. Nếu cần điều khiển đối tượng kinematic theo đường đi, dùng `MovePosition`/`MoveRotation` theo mục đích và cấu hình vật lý. Chỉ thêm `AddForce` rồi thắc mắc vì sao đối tượng kinematic không tăng tốc là nhầm mô hình điều khiển.

### 4.2. Gravity, damping và constraints

Trước khi so sánh số liệu, kiểm tra:

- **Use Gravity:** lực hấp dẫn có thể thay đổi vận tốc dọc trục Y; trong bài đo chuyển động ngang độc lập có thể tạm tắt.
- **Mass:** ảnh hưởng `Force` và `Impulse`; không ảnh hưởng trực tiếp `Acceleration` và `VelocityChange`.
- **Linear Damping/Drag:** làm giảm vận tốc theo thời gian. Tên thuộc tính có thể là **Linear Damping** ở Unity 6 hoặc **Drag** ở các bản cũ.
- **Constraints:** Freeze Position X/Z hoặc Freeze Rotation có thể ngăn dạng chuyển động bạn đang quan sát.
- **Collider và Physic Material:** tiếp xúc nền tạo phản lực và ma sát; để đo riêng lực, tránh va chạm trong thí nghiệm.
- **Interpolation:** làm mượt cách vị trí Rigidbody được hiển thị giữa các bước physics; **không tự thay đổi công thức lực**.

## 5. Đọc input theo frame, tác động Rigidbody theo bước vật lý

`Update` được gọi theo frame hiển thị; `FixedUpdate` được gọi theo nhịp mô phỏng vật lý. Một frame có thể có **0, 1 hoặc nhiều** lượt `FixedUpdate`. Vì vậy, phân biệt hai loại input:

- **Trạng thái giữ nút** như “đang giữ W”: đọc ở `Update` rồi giữ trong một field; `FixedUpdate` dùng trạng thái mới nhất cho mỗi bước.
- **Sự kiện nhấn một lần** như “vừa nhấn Space để nhảy”: nhận ở `Update`, lưu thành cờ yêu cầu; `FixedUpdate` tiêu thụ và xóa cờ để không áp xung lực lặp.

```mermaid
flowchart LR
    I["Update: đọc W và lần nhấn Space"] --> S["Lưu trạng thái/cờ yêu cầu"]
    S --> P["FixedUpdate: AddForce theo ForceMode"]
    P --> R["Physics simulation cập nhật Rigidbody"]
    R --> V["Frame hiển thị: vị trí/rotation"]
```

Mẫu ngắn:

```csharp
private bool moveHeld;
private bool jumpRequested;

private void Update()
{
    moveHeld = Input.GetKey(KeyCode.W);

    if (Input.GetKeyDown(KeyCode.Space))
    {
        jumpRequested = true;
    }
}

private void FixedUpdate()
{
    if (moveHeld)
    {
        body.AddForce(
            Vector3.forward * thrust,
            ForceMode.Force
        );
    }

    if (jumpRequested)
    {
        jumpRequested = false;
        body.AddForce(
            Vector3.up * jumpImpulse,
            ForceMode.Impulse
        );
    }
}
```

Đoạn này là **một phần của lớp `MonoBehaviour`** có field `Rigidbody body`, `float thrust` và `float jumpImpulse`. Để nhảy thực tế, phải thêm điều kiện kiểm tra **đang trên mặt đất**; nếu không, người chơi có thể bấm nhảy giữa không trung liên tục.

**Lưu ý về input:** `Input.GetKey` và `Input.GetKeyDown` thuộc **Input Manager cũ**. Nếu dự án chỉ bật **Input System Package (New)**, đoạn đọc phím này không phù hợp; hãy sử dụng `InputAction`, lưu giá trị/sự kiện vào field và vẫn giữ nguyên nguyên tắc đưa tác động vật lý vào `FixedUpdate`. Không gọi `GetKeyDown` trong `FixedUpdate` vì một lần nhấn ngắn có thể bị bỏ lỡ.

## 6. Thực hành chính: so sánh bốn ForceMode trên cùng scene

### 6.1. Dữ kiện thí nghiệm

Tạo các Cube giống nhau, có `Rigidbody` dynamic, không dùng trọng lực và không tiếp xúc với nền. Mỗi Cube thử một `ForceMode`. Sử dụng độ lớn tác động **10** theo trục Z dương; khối lượng thử lần lượt **1 kg** và **2 kg**.

| Nhóm | `ForceMode` | Input | Cách áp dụng |
| --- | --- | --- | --- |
| A | `Force` | Giữ **W** | Áp lực 10 N mỗi bước `FixedUpdate` còn giữ W. |
| B | `Acceleration` | Giữ **W** | Áp gia tốc 10 m/s² trong các bước còn giữ W. |
| C | `Impulse` | Nhấn **Space** một lần | Áp xung lực 10 N·s đúng một lần cho mỗi lần nhấn. |
| D | `VelocityChange` | Nhấn **Space** một lần | Cộng 10 m/s vận tốc tức thời đúng một lần cho mỗi lần nhấn. |

Không nên so sánh số **10** của bốn mode như cùng một đại lượng: chúng có **đơn vị khác nhau**. Thí nghiệm cho thấy sự khác biệt về **khối lượng** và **thời gian tác động**.

### 6.2. Dựng đối tượng trong Editor

1. Tạo scene 3D và lưu thành `Assets/Scenes/ForceModeLab.unity`.
2. Tạo **3D Object → Cube**, đặt scale `(1, 1, 1)` và Position `(-6, 2, 0)`.
3. Thêm **Rigidbody**. Tắt **Use Gravity**, để **Is Kinematic = false**, đặt **Mass = 1** và **Linear Damping/Drag = 0**.
4. Giữ BoxCollider của Cube; nếu muốn thêm Plane trang trí, đặt Plane ở y = 0 để Cube thử nghiệm nằm cao hơn mặt phẳng, không tiếp xúc khi chỉ chuyển động ngang.
5. Tạo ba bản sao tại `(-2, 2, 0)`, `(2, 2, 0)`, `(6, 2, 0)`. Đặt tên `ForceCube`, `AccelerationCube`, `ImpulseCube`, `VelocityChangeCube` tương ứng.
6. Không bật **Freeze Position Z**, không đặt script khác sửa vận tốc/Transform và không để các Cube va vào nhau khi thử.
7. Chỉnh camera quan sát đủ bốn Cube theo hướng Z dương; có thể điều chỉnh vị trí camera trong Scene view rồi dùng chức năng Align With View theo phiên bản Editor.

### 6.3. Script C# hoàn chỉnh `ForceModeLab.cs`

Tạo file `Assets/Scripts/ForceModeLab.cs`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class ForceModeLab : MonoBehaviour
{
    [Header("Physics input")]
    [SerializeField] private ForceMode mode = ForceMode.Force;
    [SerializeField, Min(0f)] private float magnitude = 10f;
    [SerializeField] private Vector3 localDirection = Vector3.forward;

    private Rigidbody body;
    private bool continuousHeld;
    private bool oneShotRequested;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();

        if (body.isKinematic)
        {
            Debug.LogError(
                "ForceModeLab cần Rigidbody dynamic (Is Kinematic = false).",
                this
            );
            enabled = false;
        }
    }

    private void Update()
    {
        // Dùng Legacy Input Manager trong thí nghiệm.
        continuousHeld = Input.GetKey(KeyCode.W);

        if (Input.GetKeyDown(KeyCode.Space))
        {
            oneShotRequested = true;
        }
    }

    private void FixedUpdate()
    {
        Vector3 direction = transform.TransformDirection(
            localDirection.normalized
        );

        if (direction.sqrMagnitude < 0.0001f)
        {
            oneShotRequested = false;
            return;
        }

        if (mode == ForceMode.Force ||
            mode == ForceMode.Acceleration)
        {
            if (continuousHeld)
            {
                body.AddForce(direction * magnitude, mode);
            }
        }
        else if (oneShotRequested)
        {
            // Impulse hoặc VelocityChange đúng một lần.
            body.AddForce(direction * magnitude, mode);
        }

        // Mỗi nhịp vật lý tiêu thụ tối đa một yêu cầu.
        oneShotRequested = false;
    }

    private void OnDisable()
    {
        continuousHeld = false;
        oneShotRequested = false;
    }
}
```

**Giải thích phần quan trọng:**

- `[RequireComponent(typeof(Rigidbody))]` yêu cầu component Rigidbody hiện diện; `Awake` còn kiểm tra đối tượng không ở chế độ kinematic.
- `mode` là enum `ForceMode`, hiển thị trong Inspector. Một script dùng cho cả bốn thí nghiệm, giảm lặp code.
- `magnitude` có đơn vị theo mode; **không nhân thêm `Time.fixedDeltaTime` khi gọi `AddForce`**.
- `localDirection` được chuẩn hóa rồi biến đổi sang hướng thế giới bằng `TransformDirection`; quay cả Cube làm thay đổi hướng lực.
- `Update` chỉ ghi input; `FixedUpdate` áp lực/gia tốc liên tục khi giữ W hoặc xung lực/thay đổi vận tốc một lần khi nhấn Space.
- `oneShotRequested` được xóa sau khi tiêu thụ. Nếu có nhiều lần nhấn nhanh trước cùng một bước vật lý, cờ `bool` gộp chúng thành một yêu cầu; với thiết kế phải giữ từng sự kiện, cần bộ đếm/hàng đợi.
- `OnDisable` xóa trạng thái input đang giữ, tránh dùng lại trạng thái cũ khi component bật lại.

### 6.4. Cấu hình bốn Cube

Gắn component `ForceModeLab` cho cả bốn Cube, rồi đặt Inspector:

| Cube | Mode | Magnitude | Local Direction |
| --- | --- | ---: | --- |
| ForceCube | `Force` | 10 | `(0, 0, 1)` |
| AccelerationCube | `Acceleration` | 10 | `(0, 0, 1)` |
| ImpulseCube | `Impulse` | 10 | `(0, 0, 1)` |
| VelocityChangeCube | `VelocityChange` | 10 | `(0, 0, 1)` |

Đảm bảo **bốn Rigidbody đều Mass = 1**, Use Gravity tắt, Damping/Drag bằng 0. Lưu scene và nhấn Play, đặt focus vào Game view.

- Giữ **W** khoảng 0,5 giây: chỉ ForceCube và AccelerationCube tăng tốc theo Z.
- Nhả W: không còn lực từ script nhưng hai Cube có thể **tiếp tục trôi** vì chưa có ma sát/damping; đây là quán tính, không nhất thiết là lỗi.
- Nhấn **Space** một lần: ImpulseCube và VelocityChangeCube nhận cú thay đổi vận tốc rồi tiếp tục trôi.
- Dừng Play để về trạng thái ban đầu. Ở Edit Mode, đổi **Mass** của từng Cube thành **2**, Play và lặp thí nghiệm.

Khi không có các lực phụ hoặc collision, ở **Mass = 1**, cả bốn mode với cùng giá trị số 10 có thể cho những kết quả khác nhau **vì thời gian tác dụng**. Ở **Mass = 2**, Force và Impulse làm thay đổi vận tốc ít hơn, còn Acceleration và VelocityChange cho thay đổi vận tốc tương ứng với tham số gần như không đổi.

### 6.5. Tính trước khi quan sát

Giả sử W được giữ đúng **0,5 giây thời gian mô phỏng**, Fixed Timestep = 0,02 giây, và engine thực hiện **25 bước vật lý** với lực không đổi:

| Mode | Độ lớn | `m = 1 kg` | `m = 2 kg` |
| --- | --- | --- | --- |
| `Force`, trong 0,5 s | 10 N | `Δv ≈ 5 m/s` | `Δv ≈ 2,5 m/s` |
| `Acceleration`, trong 0,5 s | 10 m/s² | `Δv ≈ 5 m/s` | `Δv ≈ 5 m/s` |
| `Impulse`, một lần | 10 N·s | `Δv ≈ 10 m/s` | `Δv ≈ 5 m/s` |
| `VelocityChange`, một lần | 10 m/s | `Δv ≈ 10 m/s` | `Δv ≈ 10 m/s` |

Ví dụ cách tính hàng Force với m = 2: `10 N ÷ 2 kg × 0,5 s = 2,5 m/s`.

Các số liệu là **dự báo lý tưởng**, không phải kết quả phải trùng tuyệt đối khi người học giữ phím bằng tay: thời gian nhận input theo frame có sai lệch, physics tính theo các bước rời rạc, và có thể còn giới hạn/thiết lập khác trên Rigidbody.

Để đo chính xác hơn, hãy ghi nhận giá trị vận tốc trong Inspector ở Debug mode hoặc bằng một script đo có kiểm soát, xem **thành phần Z** trước và sau số bước cố định cụ thể. Khi muốn quan sát quỹ đạo dễ hơn, bạn có thể bật Rigidbody Interpolation; nhưng nó chủ yếu ảnh hưởng phần hiển thị.

## 7. Thay đổi vận tốc trực tiếp: khi cần điều khiển chủ động

`Rigidbody.AddForce` tạo thay đổi vận tốc thông qua cơ chế lực. Nhưng có loại gameplay cần đặt **vận tốc mục tiêu**, chẳng hạn nhân vật chạy sang trái/phải với tốc độ gần như cố định ngay sau khi nhận input.

Trong **Unity 6**, API đọc/ghi vận tốc tuyến tính là `Rigidbody.linearVelocity`. Nhiều dự án sử dụng **Unity 2022 LTS hoặc phiên bản cũ hơn** dùng `Rigidbody.velocity`. Đừng sao chép tên property của phiên bản khác mà không kiểm tra API được dự án hỗ trợ.

### 7.1. Ví dụ controller vận tốc ngang

File `Assets/Scripts/ArcadeVelocityMover.cs`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class ArcadeVelocityMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 5f;

    private Rigidbody body;
    private Vector2 moveInput;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();

        if (body.isKinematic)
        {
            Debug.LogError(
                "ArcadeVelocityMover cần Rigidbody dynamic.", this
            );
            enabled = false;
        }
    }

    private void Update()
    {
        // Input Manager cũ; đổi sang Input Actions nếu cần.
        float x = 0f;
        float z = 0f;

        if (Input.GetKey(KeyCode.A)) x -= 1f;
        if (Input.GetKey(KeyCode.D)) x += 1f;
        if (Input.GetKey(KeyCode.S)) z -= 1f;
        if (Input.GetKey(KeyCode.W)) z += 1f;

        moveInput = Vector2.ClampMagnitude(new Vector2(x, z), 1f);
    }

    private void FixedUpdate()
    {
#if UNITY_6000_0_OR_NEWER
        Vector3 velocity = body.linearVelocity;
#else
        Vector3 velocity = body.velocity;
#endif

        // Chỉ thay vận tốc ngang, giữ Y cho gravity/jump.
        velocity.x = moveInput.x * moveSpeed;
        velocity.z = moveInput.y * moveSpeed;

#if UNITY_6000_0_OR_NEWER
        body.linearVelocity = velocity;
#else
        body.velocity = velocity;
#endif
    }
}
```

Dùng component này cho **một Rigidbody dynamic riêng**, không gắn đồng thời với `ForceModeLab` lên cùng object; hai script điều khiển cùng Rigidbody theo mô hình khác nhau sẽ tranh quyền thay đổi vận tốc.

Khác biệt với lực liên tục:

- Tham số `moveSpeed` có đơn vị **m/s**, không phải N; **không nhân `Time.fixedDeltaTime`** vào vận tốc mục tiêu.
- `Vector2.ClampMagnitude(..., 1f)` ngăn đi chéo nhanh hơn so với đi thẳng.
- Chỉ ghi thành phần X/Z, giữ Y để trọng lực hoặc cú nhảy vẫn có tác dụng.
- Do đặt vận tốc ngang **mỗi bước**, ta đang chủ động triệt bớt tác động của lực ngang trước đó. Cách này hợp lý cho arcade controller, nhưng không phù hợp nếu muốn hộp tiếp tục bị đẩy ngang tự nhiên sau va chạm.
- Chuyển từ 0 lên `moveSpeed` tức thời làm chuyển động nhạy; muốn có **gia tốc tối đa** và quán tính, hãy dùng `AddForce` hoặc tính dần vận tốc mục tiêu theo `maxAcceleration × Δt`.

### 7.2. Vì sao không sửa `transform.position` cho Rigidbody dynamic mỗi frame?

Một Rigidbody dynamic có trạng thái vật lý do engine quản lý. Khi script liên tục sửa Transform trực tiếp ở `Update`, thông tin vị trí có thể không đồng bộ với quá trình mô phỏng và kiểm tra va chạm, gây xuyên vật cản hoặc giật. Nếu cần **teleport** có chủ đích, xử lý theo API Rigidbody và cập nhật trạng thái phù hợp; không dùng teleport liên tục như một phương pháp mô phỏng lực.

Đối tượng kinematic di chuyển theo lộ trình thường phù hợp với `Rigidbody.MovePosition` trong `FixedUpdate`. Đây là lựa chọn khác với việc gán vận tốc cho Rigidbody dynamic hoặc dùng `AddForce`, không nên trộn nếu chưa có thiết kế rõ ràng.

## 8. Nhảy, hất văng và giới hạn thay đổi vận tốc

### 8.1. Nhảy một lần bằng Impulse

Bước nhảy thường dùng một cú tác động dọc trục Y:

```csharp
// Minh họa nằm trong FixedUpdate của script có Rigidbody body.
if (jumpRequested)
{
    jumpRequested = false;

    if (isGrounded)
    {
        body.AddForce(
            Vector3.up * jumpImpulse,
            ForceMode.Impulse
        );
    }
}
```

`isGrounded` trong snippet là kết quả **kiểm tra mặt đất được cập nhật đúng cách** (raycast, spherecast hoặc tiếp xúc collider có kiểm soát). Không nên chỉ đặt `isGrounded = true` trong `Start` rồi không cập nhật nữa.

Nếu muốn mỗi lần nhảy có **mức tăng vận tốc như nhau bất kể khối lượng**, `ForceMode.VelocityChange` có thể phù hợp. Nếu muốn một cú nhảy ảnh hưởng bởi mass, chọn `Impulse`. Với game có thiết kế “nhảy đạt đỉnh cao cố định”, còn phải xét trọng lực, vận tốc Y hiện tại, giới hạn nhảy và thời gian giữ nút.

### 8.2. Hất văng khi bị trúng đòn

Một projectile đập vào Rigidbody có thể dùng một xung lực theo hướng va chạm hoặc hướng từ kẻ tấn công tới mục tiêu. Ví dụ trong một handler **đã biết Rigidbody trúng đòn**:

```csharp
Vector3 away = (target.position - attacker.position).normalized;

if (away.sqrMagnitude > 0f)
{
    targetBody.AddForce(
        away * knockbackImpulse,
        ForceMode.Impulse
    );
}
```

Điều kiện giả định: `target`, `attacker` và `targetBody` là các reference hợp lệ; `knockbackImpulse` không âm và đối tượng đích có Rigidbody dynamic. Một hệ thống combat thật phải xác định **một hit được áp bao nhiêu lần**, cooldown, invulnerability và đường nhận sự kiện; không đưa xung lực va chạm vào `Update` để áp lặp mỗi frame.

### 8.3. Giới hạn tốc độ khi giữ lực liên tục

Nếu liên tục áp lực mà không có damping, ma sát hoặc giới hạn gameplay, Rigidbody có thể tăng vận tốc nhiều hơn bạn mong đợi. Không nhất thiết giải quyết bằng cách gán vận tốc về 0 mỗi frame.

Các lựa chọn:

- Giới hạn **lực điều khiển** khi gần đạt vận tốc mục tiêu.
- Dùng damping/ma sát theo kiểu chuyển động mong muốn.
- Điều khiển bằng **gia tốc hướng về vận tốc mục tiêu** thay vì lực luôn cùng độ lớn.
- Dùng vận tốc mục tiêu trực tiếp nếu game thực sự cần phản hồi arcade.

Đo và đánh giá trong tình huống va chạm thật trước khi lựa chọn. Việc giới hạn vận tốc trần và xử lý phản lực va chạm nên có quy tắc rõ; không vô tình xóa mọi tác động vật lý hợp lệ.

## 9. Chẩn đoán kết quả không như mong đợi

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `AddForce` không làm Cube di chuyển | Rigidbody đang kinematic, constraints khóa trục, force bằng 0 hoặc component disable. | Kiểm tra Inspector, Mass, Is Kinematic, Constraints, vector hướng. |
| Cùng lực, vật nặng tăng tốc chậm hơn | `Force` phụ thuộc mass theo `F/m`. | Đây thường là hành vi đúng; dùng Acceleration nếu muốn bỏ ảnh hưởng mass. |
| Nhấn Space một lần mà vật “bay” quá nhanh | Gọi `Impulse` ở nhiều `FixedUpdate` hoặc trị số xung lực quá lớn. | Buffer và xóa cờ sau đúng một lần xử lý; kiểm tra đơn vị N·s. |
| Giữ W ngừng rồi Cube vẫn trôi | Không có lực cản đáng kể sau khi ngừng đẩy. | Kiểm tra damping, ma sát và mô hình dừng mong muốn. |
| Force yếu bất thường | Đã tự nhân thêm `Time.fixedDeltaTime` vào `AddForce(... ForceMode.Force)`. | Bỏ nhân dư nếu tham số thực sự biểu diễn N. |
| Vật nặng/nhẹ nhận `VelocityChange` giống nhau | Mode này bỏ ảnh hưởng mass. | Chọn Impulse nếu mục tiêu là ảnh hưởng bởi mass. |
| Tốc độ di chuyển thay đổi theo FPS | Mỗi `Update` cộng một lượng vị trí cố định, hoặc dùng sai thời gian. | Với Rigidbody dùng bước physics; với Transform dùng tốc độ × `Time.deltaTime`. |
| Thỉnh thoảng bấm nhảy không có phản hồi | Đọc `GetKeyDown` ở `FixedUpdate`. | Nhận sự kiện ở `Update` hoặc Input Action callback, tiêu thụ ở `FixedUpdate`. |
| Rigidbody giật dù FPS cao | Physics step thấp hơn frame render; hai script tranh cập nhật, hoặc thiếu interpolation. | Kiểm tra ownership chuyển động, Rigidbody Interpolation và Profiler. |
| Gán vận tốc nhưng không hoạt động ở Unity khác phiên bản | Dùng `linearVelocity` trên bản cũ hoặc `velocity` trên Unity 6 theo API đã thay đổi. | Kiểm tra API theo phiên bản; chọn property tương ứng. |
| Vật xuyên collider khi di chuyển nhanh | Tốc độ lớn, vật quá nhỏ, collision detection chưa phù hợp hoặc teleport Transform. | Kiểm tra Collision Detection Mode (Discrete/Continuous...), collider và Fixed Timestep. |
| Game chậm sau khi tăng physics frequency | Số lượt mô phỏng/giây tăng và chi phí CPU vật lý cao hơn. | Dùng Unity Profiler, tối ưu Collider/Rigidbody và script trong FixedUpdate. |

**Ghi chú về va chạm:** lựa chọn chế độ phát hiện va chạm liên tục có giới hạn áp dụng theo kiểu Rigidbody, Collider và phiên bản Unity; nó cũng tốn thêm tài nguyên. Không mặc định bật chế độ đắt nhất cho mọi object.

## 10. Kiểm chứng bằng thí nghiệm có kiểm soát

Để phân biệt vấn đề mô hình và vấn đề triển khai, hãy thay đổi **một tham số mỗi lần**:

1. **Khối lượng:** giữ mode, magnitude, timestep như cũ; đổi mass `1 → 2` rồi so sánh biến thiên vận tốc.
2. **ForceMode:** giữ mass = 2, thử cả bốn mode; đối chiếu đơn vị trong bảng mục 3.
3. **Thời gian tác động:** giữ W `0,5 → 1,0` giây; chỉ các mode **liên tục** dự kiến tích lũy thêm tác động.
4. **Bước vật lý:** đổi Fixed Timestep từ `0,02` sang `0,01` trong môi trường thử. Với cùng lực và cùng **thời gian mô phỏng thực sự đã trôi qua**, kết quả lý tưởng của Force/Acceleration nên gần tương đương; lượng bước và chi phí CPU khác nhau.
5. **Thêm trọng lực hoặc tiếp xúc nền:** bật Use Gravity hoặc để Cube va vào Plane, quan sát sự khác biệt do lực khác, ma sát và phản lực.
6. **Hiển thị:** bật/tắt Interpolation khi di chuyển, so sánh **độ mượt hình ảnh** chứ không lẫn nó với gia tốc vật lý.

Đừng viết một `Debug.Log` trong **mọi `FixedUpdate`** khi đo FPS, vì thao tác log dày đặc tự tạo tải CPU và có thể làm sai quan sát. Với phép đo định lượng, thu thập dữ liệu theo số bước hoặc khoảng thời gian được kiểm soát, sau đó in kết quả một lần; dùng **Profiler** để xem Physics, CPU và rendering trên thiết bị đích.

### 10.1. Gợi ý phân lớp code cho game thật

- **Input reader:** thu nhận trạng thái và sự kiện từ bàn phím, gamepad hoặc Input System mới.
- **Movement controller:** chọn mục tiêu điều khiển, lực hoặc vận tốc theo đặc tả gameplay.
- **Rigidbody:** thực hiện tương tác vật lý và cập nhật theo FixedUpdate.
- **Visual/animation:** đọc trạng thái hoặc vận tốc đã có để phát animation, camera và âm thanh, không ghi ngược vào Rigidbody một cách tùy tiện.

Cách tách trách nhiệm giúp thay input (bàn phím → gamepad), đổi mô hình chuyển động (lực → vận tốc) và kiểm thử dễ hơn mà không sửa toàn bộ prefab hoặc các hệ thống khác.

## 11. Bài tập tự luyện

### Bài 1 — Tính lực

Một hộp nặng **4 kg** bắt đầu đứng yên, chịu lực ngang **16 N** trong **0,25 giây**, bỏ qua lực cản và va chạm. Tính gia tốc và biến thiên vận tốc. Nếu giữ cùng lực nhưng tăng khối lượng lên **8 kg**, kết quả thay đổi thế nào?

### Bài 2 — Chọn chế độ lực

Với từng yêu cầu, chọn một ForceMode và giải thích:

- A. Bắn quả bóng nặng 2 kg và muốn xung lực 6 N·s theo hướng bắn.
- B. Hai nhân vật khác khối lượng vẫn phải tăng vận tốc thêm 4 m/s khi dash.
- C. Phi thuyền tăng tốc khi người chơi **giữ** nút đẩy, chịu ảnh hưởng mass.
- D. Nhiều prefab có mass khác nhau cùng nhận gia tốc 3 m/s² trong thời gian giữ nút.

### Bài 3 — Dự đoán với FixedUpdate

`Fixed Timestep = 0,02 s`. Một script gọi `body.AddForce(Vector3.forward * 20f, ForceMode.Force)` trong mỗi bước vật lý của **0,1 giây**. Mass = **2 kg**.

Hỏi có khoảng bao nhiêu bước và biến thiên vận tốc lý tưởng bao nhiêu? Điều gì sai nếu nhân thêm `Time.fixedDeltaTime` một lần nữa vào lực truyền cho `AddForce`?

### Bài 4 — Nhảy bị áp lặp

Một developer viết trong `FixedUpdate`:

```csharp
if (Input.GetKey(KeyCode.Space))
{
    body.AddForce(Vector3.up * 8f, ForceMode.Impulse);
}
```

Tại sao người chơi giữ Space lại có thể bay nhanh bất thường? Hãy nêu cách nhận input, điều kiện grounded và tiêu thụ cú nhảy đúng một lần.

### Bài 5 — Điều khiển vận tốc

Bạn đang làm nhân vật 3D arcade: nhấn W/A/S/D để thay vận tốc ngang, trọng lực vẫn kéo theo Y. Vì sao không thể đơn giản ghi `body.linearVelocity = Vector3.forward * speed` trong mọi FixedUpdate? Nêu một phiên bản xử lý tốt hơn có tính tới vận tốc Y và đi chéo.

### Gợi ý tự đối chiếu

**Bài 1:** `a = 16 / 4 = 4 m/s²`; `Δv = 4 × 0,25 = 1 m/s`. Với 8 kg, `a = 2 m/s²` và `Δv = 0,5 m/s`.

**Bài 2:** A: `Impulse`; B: `VelocityChange`; C: `Force`; D: `Acceleration`. Với A/C, mass ảnh hưởng trực tiếp; với B/D, tham số bỏ ảnh hưởng mass.

**Bài 3:** khoảng `0,1 / 0,02 = 5` bước; `Δv = (20 / 2) × 0,1 = 1 m/s`. Nhân `0,02` thêm vào tham số lực làm giá trị lực nhỏ đi 50 lần so với 20 N dự định.

**Bài 4:** `GetKey` luôn đúng khi giữ phím, và mỗi FixedUpdate lại áp **một xung lực 8 N·s**, nên vận tốc Y tăng lặp nhiều lần. Nhận `GetKeyDown` trong `Update` hoặc Input Action callback, lưu cờ, kiểm tra grounded trong bước vật lý, áp một `Impulse` rồi xóa cờ.

**Bài 5:** gán cả `Vector3.forward * speed` sẽ xóa thành phần vận tốc Y, khiến trọng lực/nhảy bị can thiệp và không điều khiển các hướng khác đúng ý. Đọc vận tốc hiện tại, **chỉ gán X/Z**, giữ Y, chuẩn hóa vector input để không đi chéo nhanh hơn.

## 12. Checklist sử dụng trong dự án Unity

- [ ] Rigidbody dùng lực là **dynamic**, có Collider và không bị constraints khóa hướng cần chuyển động.
- [ ] Đã chọn ForceMode đúng **đơn vị** và đúng ảnh hưởng của khối lượng.
- [ ] `Force/Acceleration` dùng cho tác động theo thời gian; `Impulse/VelocityChange` được gọi đúng số lần của sự kiện.
- [ ] Không nhân `Time.fixedDeltaTime` tùy tiện vào `AddForce`; biết phần nào engine tự tích hợp thời gian.
- [ ] Đọc input ở `Update`/Input System callback, áp tác động vật lý trong `FixedUpdate` và buffer sự kiện nhấn ngắn.
- [ ] Không trộn `transform.position`, `MovePosition`, `AddForce` và gán vận tốc lên cùng đối tượng khi chưa có một chủ sở hữu chuyển động rõ ràng.
- [ ] Với controller đặt vận tốc, giữ lại những thành phần cần chịu trọng lực hoặc va chạm theo thiết kế.
- [ ] Khi dùng API vận tốc, đã đối chiếu phiên bản Unity (`linearVelocity` hoặc `velocity`).
- [ ] Đã kiểm tra mass, gravity, damping, Collider, Collision Detection, Interpolation và Fixed Timestep.
- [ ] Đã thử nghiệm cả FPS cao/thấp, va chạm thật và đo bằng Profiler trên thiết bị đích.

**Kết luận:** lực tạo gia tốc theo thời gian, xung lực tạo một cú biến thiên động lượng và điều khiển vận tốc trực tiếp đặt ra quy tắc phản hồi riêng. Khi chọn đúng `ForceMode`, hiểu vai trò khối lượng và phối hợp `Update` với `FixedUpdate`, bạn có thể tạo chuyển động 3D dễ dự đoán, dễ kiểm thử và phù hợp phong cách gameplay — từ bóng, hộp vật lý đến nhân vật và phương tiện trong GAME_UNITY.
