# Lựa chọn Update, FixedUpdate và LateUpdate theo loại công việc

> **Chương:** MonoBehaviour  
> **Phạm vi module GAME_UNITY:** phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, viết hành vi C# với `MonoBehaviour`, làm việc với vật lý, hình ảnh, âm thanh, tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

Một GameObject đang di chuyển, một camera đang theo nhân vật và một nút bấm vừa được nhấn có vẻ đều là công việc “cập nhật liên tục”. Tuy nhiên, Unity cung cấp nhiều thời điểm cập nhật khác nhau. Đặt logic đúng thời điểm giúp input ít bị bỏ sót, chuyển động vật lý ổn định và camera bám mục tiêu dễ quan sát hơn.

Ba callback quan trọng là **`Update()`, `FixedUpdate()` và `LateUpdate()`**. Chúng đều là phương thức vòng đời của `MonoBehaviour`, nhưng khác nhau về **lịch chạy**, **dữ liệu nên xử lý** và **mối quan hệ với mô phỏng vật lý**. Bài học hướng dẫn cách lựa chọn theo công việc thực tế, thay vì mặc định đặt mọi thứ trong `Update`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thời điểm Unity gọi `Update`, `FixedUpdate` và `LateUpdate`.
2. Chọn callback phù hợp cho input, chuyển động bằng `Transform`, chuyển động `Rigidbody`, camera, UI, hiệu ứng và nhiệm vụ tính toán.
3. Dùng đúng `Time.deltaTime` và `Time.fixedDeltaTime`; hiểu vì sao FPS không quyết định trực tiếp số lượt xử lý vật lý.
4. Truyền dữ liệu giữa `Update` và `FixedUpdate` để xử lý input liên tục và sự kiện bấm một lần.
5. Dựng một scene có khối lập phương điều khiển bằng bàn phím và camera theo dõi, rồi quan sát tần suất callback khi thay đổi FPS hoặc Fixed Timestep.
6. Chẩn đoán tình huống game bị giật, mất lần nhấn phím, chuyển động nhanh/chậm khác nhau theo máy và thứ tự script không như mong đợi.

## 2. Bức tranh tổng thể: ba thời điểm cập nhật

| Callback | Khi nào được gọi? | Công việc phù hợp | Điểm cần tránh |
| --- | --- | --- | --- |
| **`Update()`** | Theo từng frame trò chơi khi component đang hoạt động. | Đọc input; điều khiển trạng thái gameplay; chuyển động không dựa trên vật lý; cập nhật bộ đếm theo thời gian. | Không giả định một lần gọi là một khoảng thời gian cố định; tránh chạy công việc nặng trong mỗi frame. |
| **`FixedUpdate()`** | Theo bước thời gian cố định của hệ thống mô phỏng; trong một frame hình ảnh có thể chạy **0, 1 hoặc nhiều lần**. | Đưa lực vào `Rigidbody`; thao tác chuyển động vật lý; xử lý dữ liệu cần đồng bộ với bước vật lý. | Không đọc sự kiện `GetKeyDown` ở đây; không giả định số lần gọi bằng số frame. |
| **`LateUpdate()`** | Sau khi các `Update()` của frame hiện tại đã hoàn tất, thường một lần cho mỗi frame đang chạy. | Theo dõi camera sau khi đối tượng được cập nhật; căn chỉnh đối tượng hiển thị phụ thuộc vị trí mới nhất của đối tượng khác. | Không dùng như giải pháp tổng quát cho mọi vấn đề thứ tự hoặc thay cho vòng lặp vật lý. |

Ví dụ lựa chọn nhanh:

- **Nhấn phím để đi trái/phải:** đọc trạng thái phím ở `Update` hoặc nhận callback từ Input System mới, rồi lưu ý định điều khiển.
- **Đối tượng không có Rigidbody chuyển động trực tiếp bằng Transform:** thường xử lý ở `Update` với `Time.deltaTime`.
- **Nhân vật có Rigidbody chịu mô phỏng vật lý:** áp dụng lực hay lệnh di chuyển vật lý ở `FixedUpdate`.
- **Camera nhìn theo nhân vật vừa di chuyển:** cập nhật ở `LateUpdate`.
- **Thay điểm HUD khi nhặt xu:** tốt nhất cập nhật khi **điểm thay đổi** bằng phương thức/sự kiện; không bắt buộc chọn một trong ba callback.

### 2.1. Thứ tự trong một frame, ở mức khái quát

```mermaid
flowchart TD
    A["Bắt đầu một frame"] --> B{"Có bước thời gian vật lý cần xử lý?"}
    B -- "Có" --> C["FixedUpdate của các component liên quan"]
    C --> D["Bước mô phỏng vật lý"]
    D --> B
    B -- "Không hoặc đã xử lý đủ" --> E["Update của các component"]
    E --> F["LateUpdate của các component"]
    F --> G["Các giai đoạn kết xuất và hiển thị"]
    G --> H["Frame tiếp theo"]
```

Sơ đồ là cách nhìn **giản lược** của Player Loop mặc định. Unity có các giai đoạn khác như input, animation, sự kiện UI và rendering; một số hệ thống hoặc cấu hình cho phép thay đổi thời điểm cập nhật. Không nên suy từ sơ đồ rằng mọi callback của mọi đối tượng chạy theo cùng một thứ tự nội bộ cố định.

Hai quy tắc cần nhớ:

1. Trong một frame thông thường, **các `Update` được xử lý trước các `LateUpdate`**. Vì vậy, `LateUpdate` là nơi hợp lý để camera đọc vị trí sau khi target cập nhật bằng `Update`.
2. **`FixedUpdate` không chạy “mỗi frame một lần”**. Unity chạy các lượt cố định theo thời gian mô phỏng tích lũy. Nếu frame đồ họa nhanh hơn bước vật lý, có frame không có `FixedUpdate`; nếu frame chậm, có frame phải xử lý nhiều lượt cố định.

**Thứ tự giữa hai script cùng dùng `Update`** không được mặc định theo vị trí của chúng trong Hierarchy hay thứ tự component trong Inspector. Tương tự, thứ tự giữa hai callback `LateUpdate` thuộc hai script khác nhau cũng không phải điều để dựa vào tùy tiện. Nếu cần phụ thuộc dữ liệu, ưu tiên thiết kế giao tiếp rõ ràng; chỉ cấu hình Script Execution Order khi có lý do cụ thể và kiểm soát được sự phụ thuộc.

## 3. `Update()`: xử lý theo frame hiển thị

### 3.1. Đặc điểm

`Update()` là phương thức Unity gọi khi component được bật và GameObject hoạt động trong scene. Unity gọi nó theo từng frame được xử lý; số lượt gọi trong một giây thay đổi theo CPU, GPU, công việc trong game, thiết lập giới hạn FPS và nền tảng chạy.

Nếu game chạy khoảng **60 FPS**, `Update` thường được gọi khoảng 60 lần/giây. Khi FPS giảm còn khoảng **30**, số lần gọi giảm tương ứng. Vì vậy, viết:

```csharp
private void Update()
{
    transform.position += Vector3.right * 1f;
}
```

có nghĩa **mỗi frame đi một đơn vị**, làm tốc độ thay đổi theo FPS. Muốn chuyển động khoảng 3 đơn vị mỗi giây, hãy viết:

```csharp
[SerializeField, Min(0f)] private float moveSpeed = 3f;

private void Update()
{
    Vector3 displacement = Vector3.right * (moveSpeed * Time.deltaTime);
    transform.position += displacement;
}
```

`Time.deltaTime` là khoảng thời gian Unity dùng để biểu diễn bước cập nhật của frame trước/current theo ngữ cảnh, tính bằng **giây** và chịu ảnh hưởng của `Time.timeScale`. Phép nhân có ý nghĩa:

```text
đơn vị/giây × giây/frame = đơn vị/frame
```

Đoạn này phù hợp với đối tượng **không điều khiển bằng Rigidbody vật lý**. Nếu gắn Rigidbody động lên cùng đối tượng rồi đồng thời chỉnh `transform.position` mỗi frame, bạn có thể xung đột với kết quả mô phỏng vật lý, dẫn đến va chạm hoặc chuyển động khó dự đoán.

### 3.2. Đọc input trong `Update`

Với Input Manager kiểu cũ, `Input.GetKeyDown` chỉ báo `true` vào frame phát hiện phím vừa được nhấn. Do đó, cần đọc loại sự kiện này ở thời điểm xử lý input theo frame:

```csharp
private bool jumpRequested;

private void Update()
{
    if (Input.GetKeyDown(KeyCode.Space))
    {
        jumpRequested = true;
    }
}
```

`jumpRequested` là một field `bool` của lớp. Nếu bước nhảy cần dùng vật lý, `FixedUpdate` có thể tiêu thụ cờ này **một lần**; cách đầy đủ được mô tả ở phần phối hợp callback.

**Chú ý phiên bản input:** ví dụ `Input.GetKey`/`Input.GetKeyDown` trong bài sử dụng **Input Manager cũ**. Trong những dự án đặt **Active Input Handling = Input System Package (New)**, API này có thể không hoạt động và gây lỗi. Khi sử dụng **Input System mới**, đọc Input Action theo cơ chế tương ứng hoặc nhận sự kiện `performed`, lưu trạng thái/yêu cầu và chuyển cho bước vật lý nếu cần. Đường dẫn thiết lập thường là **Edit → Project Settings → Player → Other Settings → Active Input Handling**; tên mục và các lựa chọn có thể khác giữa phiên bản Unity.

### 3.3. Những công việc khác phù hợp với `Update`

- Đếm ngược thời gian gameplay không liên quan trực tiếp đến vật lý bằng `timer -= Time.deltaTime`.
- Xử lý điều hướng, chọn mục tiêu, mở menu hoặc trạng thái hoạt động của gameplay.
- Quay vật thể hiển thị không chịu vật lý, ví dụ vật phẩm trang trí.
- Điều khiển hiệu ứng hiển thị theo frame khi thực sự cần cập nhật liên tục.

Ví dụ bộ đếm ngược:

```csharp
[SerializeField, Min(0f)] private float countdown = 5f;
private bool finished;

private void Update()
{
    if (finished)
    {
        return;
    }

    countdown -= Time.deltaTime;

    if (countdown <= 0f)
    {
        countdown = 0f;
        finished = true;
        Debug.Log("Hết giờ!");
    }
}
```

Đây là **một ví dụ độc lập**; đoạn mã được đặt trong thân lớp kế thừa `MonoBehaviour`. Khi hết giờ, cờ `finished` ngăn gọi xử lý kết thúc lặp lại ở mỗi frame. Với đồng hồ phải chạy ngay cả khi `Time.timeScale = 0`, xem xét `Time.unscaledDeltaTime` hoặc nguồn thời gian không bị pause tác động.

## 4. `FixedUpdate()`: cập nhật theo bước vật lý

### 4.1. Fixed Timestep và số lượt gọi

Unity dùng một bước cố định để tiến hành mô phỏng vật lý. Thiết lập này thường nằm trong **Edit → Project Settings → Time → Fixed Timestep**. Một giá trị mặc định thường gặp là **0,02 giây thời gian game**, tương ứng với **50 bước mỗi giây thời gian mô phỏng** khi hệ thống theo kịp và time scale bình thường. Đây là **tham số mô phỏng**, không phải số FPS bắt buộc của game.

Giả sử `Fixed Timestep = 0.02`, FPS ổn định và không có giới hạn hiệu năng đặc biệt:

| Tình huống | Frame hình ảnh | Bước cố định | Điều có thể xảy ra |
| --- | --- | --- | --- |
| Máy hiển thị 100 FPS | Khoảng 0,01 s/frame | 0,02 s/bước | Nhiều frame không gọi `FixedUpdate`; trung bình khoảng 1 bước mỗi 2 frame. |
| Máy hiển thị 50 FPS | Khoảng 0,02 s/frame | 0,02 s/bước | Thường gần 1 bước cho mỗi frame, nhưng không phải cam kết tuyệt đối. |
| Máy hiển thị 25 FPS | Khoảng 0,04 s/frame | 0,02 s/bước | Một frame có thể xử lý khoảng 2 bước vật lý. |

Đây chỉ là phép tính minh họa. Khi lag mạnh, thay đổi `Time.timeScale`, giới hạn thời gian mô phỏng hoặc cấu hình Player Loop, số bước thực tế có thể khác. **Fixed timestep nhỏ hơn** cho độ phân giải vật lý cao hơn nhưng thường tăng số lần phải mô phỏng và chi phí CPU. Không giảm Fixed Timestep theo cảm tính chỉ để “chữa mọi loại giật”.

### 4.2. Làm việc với `Rigidbody`

Các thao tác dùng hệ thống vật lý như **`Rigidbody.AddForce`**, lựa chọn cập nhật vận tốc và **`Rigidbody.MovePosition`** thường nên được thực hiện trong `FixedUpdate`. Với `Rigidbody2D`, sử dụng API vật lý 2D tương ứng.

Ví dụ bổ sung lực cho Rigidbody động:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public class ConstantPush : MonoBehaviour
{
    [SerializeField, Min(0f)] private float acceleration = 2f;
    private Rigidbody body;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
    }

    private void FixedUpdate()
    {
        body.AddForce(
            Vector3.right * acceleration,
            ForceMode.Acceleration
        );
    }
}
```

Để chạy, gắn component lên GameObject có `Rigidbody` **không bật Is Kinematic**. `ForceMode.Acceleration` biểu diễn gia tốc, không phụ thuộc khối lượng; engine tính toán tích phân theo bước vật lý. **Không tự nhân thêm `Time.fixedDeltaTime` vào `AddForce` với ForceMode.Acceleration chỉ vì đang dùng FixedUpdate**: việc tích phân theo thời gian do hệ thống vật lý thực hiện. Với những công thức vật lý khác, cần xét đơn vị của đại lượng và tài liệu API cụ thể.

Nếu đối tượng là **Rigidbody kinematic** và cần di chuyển có kiểm soát theo các bước vật lý, `Rigidbody.MovePosition` có thể phù hợp:

```csharp
private Rigidbody body;
private float speed = 3f;

private void Awake()
{
    body = GetComponent<Rigidbody>();
}

private void FixedUpdate()
{
    Vector3 nextPosition = body.position
        + Vector3.forward * (speed * Time.fixedDeltaTime);

    body.MovePosition(nextPosition);
}
```

Đoạn này giả định GameObject đã có Rigidbody và **Is Kinematic = true** trong Inspector. Cả hai ví dụ là **những trường hợp độc lập**; không đặt hai cách điều khiển lên cùng đối tượng rồi cho chúng tranh quyền cập nhật vị trí.

### 4.3. Thời gian bên trong `FixedUpdate`

Trong `FixedUpdate`, sử dụng **`Time.fixedDeltaTime`** để biểu diễn khoảng thời gian của bước cố định:

```csharp
private void FixedUpdate()
{
    float stepDistance = speed * Time.fixedDeltaTime;
    // Dùng stepDistance để tính vị trí mục tiêu của một bước vật lý.
}
```

Unity cũng trả về giá trị timestep cố định khi truy cập `Time.deltaTime` trong `FixedUpdate`; tuy nhiên, viết `Time.fixedDeltaTime` tường minh giúp người đọc thấy ý định và tránh nhầm với chuyển động theo frame.

Đừng dùng `Time.fixedDeltaTime` làm khoảng thời gian cho một chuyển động thực hiện trong `Update`, vì số frame hình ảnh thay đổi. Ngược lại, đừng lấy khoảng thời gian frame làm cơ sở cho một phép dịch chuyển cố định khi logic thực sự chạy mỗi bước vật lý.

### 4.4. Những hiểu lầm về FixedUpdate

**Không đúng:** “`FixedUpdate` luôn chạy đúng 50 lần mỗi giây thực.”

**Đúng hơn:** số bước được tính theo thời gian mô phỏng và cấu hình Fixed Timestep. Time scale, giới hạn mô phỏng bù và tình trạng quá tải có thể làm số lượt tính theo giây thực khác dự kiến.

**Không đúng:** “Chuyển mọi thứ từ `Update` sang `FixedUpdate` sẽ khiến game mượt hơn.”

**Đúng hơn:** physics ổn định hơn khi cập nhật ở đúng bước mô phỏng, nhưng hình ảnh vẫn được render theo frame. Màn hình 120 FPS với vật lý 50 bước/giây có thể cho thấy đối tượng dịch chuyển theo các nấc nếu không dùng interpolation hoặc một chiến lược hiển thị thích hợp.

**Không đúng:** “Mọi sự kiện va chạm đều bắt buộc phải tự dò trong `FixedUpdate`.”

**Đúng hơn:** Unity có callback va chạm như `OnCollisionEnter`, `OnCollisionStay` và `OnCollisionExit` (với 2D dùng nhóm API tương ứng). Nhiều tác vụ phản ứng với va chạm nên được đặt tại callback sự kiện phù hợp, thay vì quét trạng thái vật lý mỗi bước.

## 5. `LateUpdate()`: hoàn tất cập nhật hình ảnh sau Update

### 5.1. Vì sao camera thường dùng `LateUpdate`?

Giả sử nhân vật đổi vị trí trong `Update`. Nếu camera cũng đọc vị trí trong `Update`, không có đảm bảo script camera chạy sau script nhân vật. Một frame camera có thể đọc vị trí từ trước khi nhân vật di chuyển, gây cảm giác lệch hoặc rung.

Khi camera đọc target trong **`LateUpdate`**, các `Update` của frame hiện tại đã hoàn tất, nên đây là lựa chọn tự nhiên cho **camera follow** và các đối tượng trang trí phụ thuộc kết quả cập nhật theo frame.

Ví dụ component camera:

```csharp
using UnityEngine;

public class LateCameraFollow : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 offset = new Vector3(0f, 3f, -7f);
    [SerializeField, Min(0f)] private float responsiveness = 8f;

    private void LateUpdate()
    {
        if (target == null)
        {
            return;
        }

        Vector3 desiredPosition = target.position + offset;

        // Hệ số làm mượt có xét thời gian thực của frame.
        float blend = 1f - Mathf.Exp(
            -responsiveness * Time.deltaTime
        );

        transform.position = Vector3.Lerp(
            transform.position,
            desiredPosition,
            blend
        );

        transform.LookAt(target.position);
    }
}
```

Tạo file **`LateCameraFollow.cs`**, gắn lên Main Camera rồi kéo Transform của đối tượng cần theo dõi vào field **Target**. `Offset` xác định vị trí camera so với mục tiêu trong tọa độ thế giới. `Responsiveness` càng lớn, camera càng đuổi theo nhanh; bằng 0 thì camera không tự đổi vị trí dù vẫn nhìn về mục tiêu.

Hệ số `1 - exp(-k × deltaTime)` nằm trong khoảng `[0, 1]` khi `k >= 0` và `deltaTime >= 0`, giúp phản ứng của phép làm mượt ổn định hơn khi FPS thay đổi so với cách dùng một hệ số tĩnh cho mọi frame.

### 5.2. LateUpdate không tự chữa được mọi loại giật

Khi mục tiêu dùng **Rigidbody** và chỉ thay đổi vị trí ở các bước `FixedUpdate`, các frame hình ảnh ở giữa bước vật lý có thể nhìn thấy cùng một vị trí. Chuyển camera sang `LateUpdate` không tự tạo thêm các vị trí vật lý trung gian.

Hướng xử lý thường gặp:

1. Đảm bảo logic di chuyển vật lý được đặt đúng trong `FixedUpdate`.
2. Thử **Interpolation** trên Rigidbody nếu loại chuyển động và phiên bản Unity hỗ trợ phù hợp; kiểm tra chi phí và độ trễ hiển thị có thể xuất hiện.
3. Cho camera theo dõi vị trí đã được hiển thị/làm mượt phù hợp trong `LateUpdate`.
4. Kiểm tra bằng **Game view hoặc bản build trên thiết bị đích**, vì Scene view và FPS Editor không luôn phản ánh hành vi thực tế khi phát hành.

Với nhân vật do hệ thống animation/root motion điều khiển, thời điểm cập nhật còn phụ thuộc **Animator Update Mode**, các callback animation và hệ thống camera sử dụng. Trước khi can thiệp Script Execution Order, cần biết **hệ thống nào thực sự ghi Transform cuối cùng**.

### 5.3. Các việc thường chọn LateUpdate

- Camera follow/orbit đọc vị trí và hướng của nhân vật sau khi trạng thái của nhân vật đã được cập nhật.
- Health bar trong không gian thế giới cần hướng mặt về camera, nếu phụ thuộc orientation cuối cùng của camera trong frame.
- Đối tượng trang trí đi theo mục tiêu đã cập nhật Transform, ví dụ bóng đổ giả hoặc vòng chỉ thị.
- Một số bước hiệu chỉnh cuối trên phần hiển thị mà không ảnh hưởng trực tiếp tới mô phỏng vật lý.

Nếu dùng hệ thống camera có pipeline riêng như **Cinemachine**, cần xem cấu hình update của hệ thống đó và cơ chế blend thay vì mặc định gắn thêm một script tự sửa Transform camera sau nó.

## 6. Bảng chọn callback theo loại công việc

| Công việc cụ thể | Ưu tiên | Lý do và lưu ý |
| --- | --- | --- |
| Đọc phím giữ, phím vừa nhấn, input chuột trên Input Manager cũ | `Update` | Input theo frame; lưu trạng thái hoặc yêu cầu cho bước vật lý. |
| Nhận sự kiện từ Input System mới | Callback Input Action và/hoặc bước đọc thích hợp | Ghi nhận sự kiện/trạng thái và truyền vào nơi xử lý gameplay; tránh phụ thuộc vào polling cũ nếu dự án chỉ bật Input System mới. |
| Di chuyển một vật trang trí không có Rigidbody | `Update` + `Time.deltaTime` | Di chuyển theo thời gian frame, không phụ thuộc FPS. |
| Dùng `Rigidbody.AddForce` với Rigidbody động | `FixedUpdate` | Đưa tác động vào mỗi bước mô phỏng vật lý. |
| Di chuyển Rigidbody kinematic bằng `MovePosition` | `FixedUpdate` | Giữ lệnh di chuyển đồng bộ với bước vật lý. |
| Phản ứng khi bắt đầu va chạm | `OnCollisionEnter` / `OnTriggerEnter` và bản 2D tương ứng | Dùng event callback của Unity, không cần quét toàn bộ đối tượng ở mỗi frame. |
| Camera bám target có chuyển động cập nhật ở `Update` | `LateUpdate` | Camera đọc Transform sau khi target đã cập nhật theo frame. |
| Camera theo Rigidbody | Thường `LateUpdate` + xem xét Rigidbody Interpolation | Phải giải quyết cả chênh lệch giữa tần suất physics và tần suất render. |
| Cập nhật thanh máu khi bị trừ máu | Hàm/sự kiện khi máu đổi | Giảm việc gán UI không cần thiết ở mọi frame. |
| Phát âm thanh khi nhặt vật phẩm | Callback tương tác/sự kiện | Âm thanh là hệ quả của sự kiện, không cần phát lặp trong callback cập nhật. |
| Sinh prefab theo timer | `Update`/coroutine/timer hoặc scheduler phù hợp | Chọn theo nhu cầu gameplay và thời gian; không tự động cần `FixedUpdate` nếu không liên quan physics. |
| AI chọn mục tiêu mỗi 0,2 giây | Timer/coroutine/hệ thống cập nhật theo lịch | Không nhất thiết đánh giá toàn bộ AI ở mọi frame hoặc bước vật lý. |
| Logic UI sau cập nhật bố cục | Sự kiện UI hoặc cơ chế canvas/layout chuyên dụng | `LateUpdate` không đảm bảo mọi phép layout tùy chỉnh đã hoàn tất. |
| Vật thể được Animator điều khiển | Theo cấu hình Animator và callback animation | Không áp quy tắc Update/FixedUpdate một cách máy móc cho root motion. |

**Nguyên tắc chọn:** trước tiên hỏi **ai sở hữu trạng thái cần thay đổi?** Nếu chính hệ thống vật lý sở hữu chuyển động, ưu tiên callback liên quan vật lý. Nếu dữ liệu đến từ input theo frame, ghi nhận đúng lúc input xuất hiện. Nếu kết quả cần đọc sau khi các đối tượng khác cập nhật, cân nhắc `LateUpdate` hoặc cơ chế cập nhật riêng của hệ thống đó.

## 7. Phối hợp Update và FixedUpdate khi điều khiển Rigidbody

Một pattern thường dùng có ba bước:

1. **Đọc ý định ở `Update`:** lấy trục điều khiển, phát hiện lần nhấn phím ngắn hoặc cập nhật state từ Input System mới.
2. **Lưu dữ liệu vào field:** giữ trạng thái phím liên tục và đặt cờ/đếm yêu cầu cho sự kiện một lần.
3. **Tiêu thụ ở `FixedUpdate`:** dùng trạng thái gần nhất để điều khiển Rigidbody; sau khi xử lý một yêu cầu thì xóa cờ.

Tách hai bước giúp tránh việc `FixedUpdate` **không chạy** trong frame người dùng bấm nút, dẫn đến bỏ lỡ `GetKeyDown`. Đồng thời, hành động vật lý được áp dụng tại đúng nhịp mô phỏng.

### 7.1. Sự khác nhau giữa trạng thái liên tục và sự kiện một lần

| Input | Dạng dữ liệu lưu | Cách xử lý |
| --- | --- | --- |
| Giữ A/D để di chuyển | `float horizontalInput` hoặc hai giá trị `bool` | `Update` ghi trạng thái mới nhất; mỗi `FixedUpdate` dùng giá trị đó. |
| Nhấn Space một lần để đổi chế độ | `bool toggleRequested` | `Update` đặt `true`; `FixedUpdate` xử lý rồi đặt `false`. |
| Nhiều sự kiện cần giữ nguyên số lượng | Bộ đếm hoặc hàng đợi sự kiện | Không chỉ dùng một `bool` nếu mọi lần nhấn riêng biệt đều quan trọng. |
| Input được xử lý bởi Input System mới | Callback hoặc Input Action state | Lưu dữ liệu theo hệ thống input đã cấu hình, chuyển cho bước physics nếu cần. |

Nếu người dùng nhấn Space hai lần giữa hai lần xử lý vật lý mà code chỉ lưu một `bool`, hai sự kiện sẽ hợp thành một yêu cầu. Với tương tác cần bảo toàn **từng lần nhấn**, dùng bộ đếm có giới hạn hoặc queue, rồi xác định rõ cách tiêu thụ. Đối với cơ chế nhảy thật, còn cần kiểm tra mặt đất, thời gian đệm nhấn (jump buffer) và khoảng thời gian cho phép nhảy sau khi rời mép (coyote time) theo thiết kế gameplay.

### 7.2. Không tự nhân deltaTime vào mọi API vật lý

Với chuyển động kinematic tính bằng `MovePosition`, thường cần tự tính bước dịch chuyển:

```csharp
Vector3 displacement = Vector3.right
    * (moveInput * speed * Time.fixedDeltaTime);

body.MovePosition(body.position + displacement);
```

Với `AddForce(..., ForceMode.Acceleration)`, giá trị truyền vào là gia tốc, và engine tích phân theo bước vật lý:

```csharp
body.AddForce(
    Vector3.right * (moveInput * acceleration),
    ForceMode.Acceleration
);
```

Hai mẫu dùng **đơn vị khác nhau**. Tránh áp cùng một công thức có `deltaTime` vào mọi hành động chỉ vì chúng đều xuất hiện trong `FixedUpdate`.

## 8. Thực hành: điều khiển Cube bằng bước vật lý, camera cập nhật sau

### 8.1. Bối cảnh và yêu cầu

Trong scene 3D, tạo một Cube tên **Player** có Rigidbody kinematic. Người học giữ **A/D** để di chuyển trái/phải; nhấn **Space** để bật/tắt tăng tốc. Cả input liên tục và sự kiện nhấn một lần đều được đọc ở `Update`; Cube được di chuyển qua `Rigidbody.MovePosition` ở `FixedUpdate`. Camera theo Player ở `LateUpdate`.

**Dữ kiện thực hành:**

| Thuộc tính | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Vị trí ban đầu Player | `(0, 0.5, 0)` | Cube cao 1 đơn vị nằm trên Plane ở y = 0. |
| Base Speed | `4` đơn vị/giây | Tốc độ khi không boost. |
| Boost Multiplier | `2` | Tốc độ boost là 8 đơn vị/giây. |
| Fixed Timestep | `0.02` giây (nếu chọn dùng giá trị này) | Mỗi bước physics của chuyển động thường đi tối đa khoảng 0,08 đơn vị khi giữ một hướng. |
| Camera Offset | `(0, 3, -7)` | Camera ở phía trên và phía sau mục tiêu theo trục thế giới. |
| Camera Responsiveness | `8` | Hệ số phản hồi cho phép làm mượt camera. |

Các giá trị là dữ kiện của **một bài thực hành độc lập**, không phải thông số tối ưu bắt buộc cho mọi trò chơi. Không dùng Rigidbody động trong ví dụ này để tránh trộn logic gia tốc/lực với kinematic movement.

### 8.2. Dựng scene

1. Mở Unity Editor, tạo scene mới và lưu vào `Assets/Scenes/Main.unity`.
2. Tạo **3D Object → Plane**, đặt tên `Ground`, Transform Position `(0, 0, 0)`.
3. Tạo **3D Object → Cube**, đặt tên `Player`, Transform Position `(0, 0.5, 0)`.
4. Trong Inspector của Player, thêm **Rigidbody**; bật **Is Kinematic**, tắt **Use Gravity** nếu muốn dễ nhận diện thiết lập, chọn **Interpolation = Interpolate** khi muốn kiểm tra độ mượt chuyển động giữa các bước physics. Cube có Collider mặc định.
5. Đảm bảo scene có **Main Camera** và ánh sáng đủ để nhìn rõ Player trong Game view.
6. Tạo thư mục `Assets/Scripts` để lưu hai file C# ở phần tiếp theo.

**Lưu ý:** Rigidbody kinematic không phản ứng với lực và trọng lực như Rigidbody động; `MovePosition` được dùng để đặt vị trí mục tiêu theo bước vật lý. Nếu muốn gameplay va chạm/đẩy vật lý tự nhiên, hãy xây controller Rigidbody động và áp dụng lực/đặt vận tốc theo quy tắc vật lý phù hợp.

### 8.3. Script thứ nhất: `PhysicsInputMover.cs`

Tạo file **`PhysicsInputMover.cs`** chứa toàn bộ nội dung:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public class PhysicsInputMover : MonoBehaviour
{
    [Header("Movement")]
    [SerializeField, Min(0f)] private float baseSpeed = 4f;
    [SerializeField, Min(1f)] private float boostMultiplier = 2f;

    private Rigidbody body;
    private float horizontalInput;
    private bool toggleBoostRequested;
    private bool boostEnabled;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();

        // Ví dụ này chỉ dùng Rigidbody kinematic.
        if (!body.isKinematic)
        {
            Debug.LogError(
                "Hay bat Is Kinematic tren Rigidbody cua Player.",
                this
            );
            enabled = false;
        }
    }

    private void Update()
    {
        // Input Manager cu: doc phim theo frame.
        horizontalInput = 0f;

        if (Input.GetKey(KeyCode.A))
        {
            horizontalInput -= 1f;
        }

        if (Input.GetKey(KeyCode.D))
        {
            horizontalInput += 1f;
        }

        // Ghi nho lan nhan, cho FixedUpdate xu ly.
        if (Input.GetKeyDown(KeyCode.Space))
        {
            toggleBoostRequested = true;
        }
    }

    private void FixedUpdate()
    {
        if (toggleBoostRequested)
        {
            boostEnabled = !boostEnabled;
            toggleBoostRequested = false;
        }

        float currentSpeed = boostEnabled
            ? baseSpeed * boostMultiplier
            : baseSpeed;

        Vector3 displacement = Vector3.right
            * (horizontalInput * currentSpeed * Time.fixedDeltaTime);

        body.MovePosition(body.position + displacement);
    }
}
```

Giải thích dòng chảy:

- **`Awake`:** lấy và cache tham chiếu tới Rigidbody của chính GameObject; từ chối chạy nếu nó không kinematic vì ví dụ được xây cho chế độ đó.
- **`Update`:** đọc trạng thái A/D theo frame, đưa thành `horizontalInput` bằng `-1`, `0` hoặc `1`; nhận sự kiện Space và đặt cờ `toggleBoostRequested`.
- **`FixedUpdate`:** tiêu thụ cờ Space, chuyển đổi `boostEnabled` đúng một lần cho yêu cầu đã ghi; tính khoảng dịch chuyển theo `Time.fixedDeltaTime` rồi gọi `MovePosition`.
- **`[SerializeField]`:** hiển thị `baseSpeed` và `boostMultiplier` để bạn cấu hình từ Inspector mà không cần mở mã nguồn.
- **`[RequireComponent]`:** yêu cầu có component Rigidbody; **không** tự đặt Rigidbody thành kinematic, nên vẫn phải kiểm tra Inspector.

Nếu A và D được giữ cùng lúc, chúng triệt tiêu nhau và `horizontalInput = 0`. Khi không giữ phím di chuyển, Cube đứng yên. Nhấn Space đổi trạng thái boost kể cả lúc Cube đứng yên; lần giữ A/D tiếp theo sẽ dùng mức tốc độ đang bật.

**Về Input System:** script này cố ý dùng **Input Manager cũ** để trình bày rõ việc đọc `GetKeyDown` trong `Update`. Với dự án dùng riêng Input System mới, hãy chuyển phần đọc phím sang Input Action `performed` hoặc state tương ứng và giữ nguyên nguyên tắc lưu state/request → tiêu thụ ở `FixedUpdate`. Không dùng đồng thời hai hệ thống trong cùng controller nếu không có kế hoạch xử lý input trùng lặp.

### 8.4. Script thứ hai: `LateCameraFollow.cs`

Tạo file **`LateCameraFollow.cs`** với nội dung:

```csharp
using UnityEngine;

public class LateCameraFollow : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 offset = new Vector3(0f, 3f, -7f);
    [SerializeField, Min(0f)] private float responsiveness = 8f;

    private void LateUpdate()
    {
        if (target == null)
        {
            return;
        }

        Vector3 desiredPosition = target.position + offset;
        float blend = 1f - Mathf.Exp(
            -responsiveness * Time.deltaTime
        );

        transform.position = Vector3.Lerp(
            transform.position,
            desiredPosition,
            blend
        );

        transform.LookAt(target.position);
    }
}
```

Script camera giống ví dụ minh họa ở phần `LateUpdate` nhưng được trình bày lại thành một file độc lập, có thể biên dịch ngay. Không gắn script này lên Player: **gắn lên Main Camera** và gán Target là Transform của Player.

Việc di chuyển Player theo bước vật lý làm thay đổi transform được camera đọc. Nếu camera theo cảm giác giật khi FPS rất cao hoặc không đều, quan sát ảnh hưởng của **Rigidbody Interpolation** và độ trễ làm mượt từ `responsiveness`, thay vì tự chuyển camera sang `FixedUpdate`.

### 8.5. Chạy và quan sát

1. Gắn **PhysicsInputMover** lên Player; giữ `Base Speed = 4`, `Boost Multiplier = 2`.
2. Gắn **LateCameraFollow** lên Main Camera; kéo **Player** vào field `Target`.
3. Kiểm tra Rigidbody Player có **Is Kinematic = true**. Lưu scene và đợi Unity biên dịch; sửa mọi lỗi trong Console nếu có.
4. Nhấn **Play**; bấm vào **Game view** để cửa sổ nhận bàn phím.
5. Giữ **D**: Player đi theo trục X dương; giữ **A**: đi theo trục X âm; nhả phím: ngừng dịch chuyển. Camera bám Player và hướng về nó.
6. Nhấn **Space** một lần rồi giữ **D**: tốc độ nhanh hơn khoảng hai lần. Nhấn Space lần nữa: trở về tốc độ cơ bản.
7. Thử chuyển **Interpolation** từ None sang Interpolate ở Rigidbody, và điều chỉnh `Responsiveness` của camera. So sánh cảm giác mượt mà/độ trễ trong Game view.
8. Dừng Play trước khi sửa và lưu scene. Thay đổi trực tiếp trong lúc Play có thể bị khôi phục khi thoát Play Mode.

**Dự đoán định lượng:** tại `Base Speed = 4` đơn vị/giây, nếu giữ D đủ 1 giây thời gian mô phỏng và hệ thống theo kịp, Player đi xấp xỉ **4 đơn vị** theo X. Khi boost hoạt động với hệ số 2, khoảng cách xấp xỉ **8 đơn vị**. Chênh lệch thực tế có thể đến từ thời điểm input được lấy mẫu, nhịp physics, time scale và khoảng bắt đầu/kết thúc đo.

### 8.6. Vì sao cần cả ba callback?

```mermaid
flowchart LR
    A["Update: đọc A/D, Space"] --> B["Field: horizontalInput và toggleBoostRequested"]
    B --> C["FixedUpdate: xử lý boost, MovePosition Rigidbody"]
    C --> D["Player được hệ thống vật lý cập nhật"]
    D --> E["LateUpdate: camera đọc Player và theo dõi"]
```

Sơ đồ thể hiện **luồng dữ liệu** giữa các callback, không có nghĩa tất cả bước chạy đúng một lần trong mỗi frame. `Update` cung cấp ý định mới nhất; `FixedUpdate` có thể dùng lại ý định đó trong nhiều lượt vật lý; `LateUpdate` cập nhật camera theo nhịp frame và kết quả Transform hiện có.

## 9. Thí nghiệm: quan sát số lần gọi Update và FixedUpdate

Muốn tự kiểm tra sự khác biệt, tạo thêm file **`LifecycleCounter.cs`**:

```csharp
using UnityEngine;

public class LifecycleCounter : MonoBehaviour
{
    private int updateCalls;
    private int fixedCalls;
    private int lateCalls;
    private float nextReportTime;

    private void Start()
    {
        nextReportTime = Time.unscaledTime + 1f;
    }

    private void Update()
    {
        updateCalls++;
    }

    private void FixedUpdate()
    {
        fixedCalls++;
    }

    private void LateUpdate()
    {
        lateCalls++;

        if (Time.unscaledTime < nextReportTime)
        {
            return;
        }

        Debug.Log(
            "Update: " + updateCalls
            + ", FixedUpdate: " + fixedCalls
            + ", LateUpdate: " + lateCalls,
            this
        );

        updateCalls = 0;
        fixedCalls = 0;
        lateCalls = 0;
        nextReportTime = Time.unscaledTime + 1f;
    }
}
```

Gắn script lên một Empty GameObject **Diagnostics** rồi chạy scene. Khoảng mỗi giây thời gian thực, Console hiển thị số lượt đã quan sát.

Bạn có thể thử các thay đổi **trong môi trường học tập**:

1. Đặt **Fixed Timestep = 0,02 s**, chạy và ghi lại số lượt trong một vài khoảng giây. Giá trị `FixedUpdate` thường quanh 50/giây thời gian mô phỏng nếu `Time.timeScale = 1` và hệ thống không quá tải; `Update`/`LateUpdate` gần với FPS đang đạt.
2. Đặt **Fixed Timestep = 0,01 s**, chạy lại. Nếu CPU vẫn theo kịp, số lượt `FixedUpdate` thường tăng lên khoảng 100 mỗi giây; FPS có thể giảm nếu tăng tải tính toán vật lý.
3. Bật/tắt **VSync** hoặc điều chỉnh giới hạn FPS theo nền tảng, quan sát thay đổi ở `Update` nhưng không nhất thiết kéo số lượt physics theo cùng tỷ lệ.
4. Đưa Fixed Timestep về giá trị ban đầu sau khi thử, để không ảnh hưởng các scene hoặc bài học khác trong cùng dự án.

Vì Console log có chi phí và thời gian báo cáo được kiểm tra theo frame, số đếm không phải phép đo benchmark chính xác. Nó dùng để **quan sát xu hướng**. Để đo hiệu năng thật, xem **Unity Profiler**, tiến trình CPU Physics và các chỉ số trên bản build của thiết bị đích. Không đặt một `Debug.Log` trực tiếp trong **mỗi `FixedUpdate`** khi đánh giá FPS; log quá nhiều tự tạo ra chi phí và làm sai quan sát.

## 10. Tình huống lỗi và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Nhấn Space rất nhanh nhưng đôi khi không thực hiện nhảy/hành động | Đọc `Input.GetKeyDown` trực tiếp trong `FixedUpdate`; frame có sự kiện có thể không có physics step. | Đọc sự kiện ở `Update` hoặc Input Action callback; lưu yêu cầu và tiêu thụ trong `FixedUpdate`. |
| Vật thể chạy nhanh hơn trên máy FPS cao | Mỗi `Update` cộng cùng một lượng vị trí, không nhân `Time.deltaTime`. | Với Transform chuyển động theo frame, dùng tốc độ × `Time.deltaTime`. |
| Rigidbody va chạm thất thường | Script sửa Transform trực tiếp ở `Update` trong khi physics cũng điều khiển đối tượng. | Thống nhất chủ sở hữu chuyển động; dùng API Rigidbody ở `FixedUpdate` khi phù hợp. |
| Camera trễ một frame hoặc giật khi theo Player | Camera và Player cùng dùng `Update`, hoặc physics bước thấp hơn FPS render. | Chuyển camera follow sang `LateUpdate`; kiểm tra Rigidbody Interpolation, cấu hình camera và phương pháp làm mượt. |
| Tăng Fixed Timestep frequency khiến CPU nặng | Mô phỏng vật lý chạy nhiều bước hơn, mỗi bước có chi phí. | Đo Profiler, tối ưu Rigidbody/Collider và logic physics; chỉ tăng tần suất khi thật cần. |
| Cùng một frame, các callback không diễn ra theo thứ tự đã suy từ Hierarchy | Unity không bảo đảm thứ tự giữa các script cùng một loại callback. | Đặt quan hệ dữ liệu rõ ràng; sử dụng Script Execution Order có kiểm soát khi không thể tránh. |
| Script đọc phím báo lỗi Input hoặc không có phản hồi | Dự án dùng chỉ Input System mới nhưng script gọi Input Manager cũ. | Kiểm tra Active Input Handling; cập nhật code theo Input Action hoặc chọn cấu hình tương thích. |
| Hành động Space bị xử lý lặp nhiều lần | Cờ request không được xóa sau khi xử lý hoặc dùng trạng thái giữ phím như sự kiện. | Phân biệt `GetKey` với `GetKeyDown`; xóa cờ sau khi tiêu thụ trong `FixedUpdate`. |
| Timer tiếp tục/dừng sai khi pause | Sử dụng `deltaTime` chịu ảnh hưởng `timeScale` nhưng yêu cầu đồng hồ thực. | Xác định rõ timer theo thời gian gameplay hay thực; cân nhắc `Time.unscaledDeltaTime`. |
| Thấy `FixedUpdate` quá nhiều trong một frame lag | Unity cố xử lý các bước physics tích lũy; game đang quá tải. | Dùng Profiler; xem số Rigidbody/Collider, script physics, Fixed Timestep và Maximum Allowed Timestep/Maximum Delta Time trong Project Settings. |

### Hai đoạn mã đối chiếu

**Sai với sự kiện input ngắn:**

```csharp
private void FixedUpdate()
{
    if (Input.GetKeyDown(KeyCode.Space))
    {
        // Có nguy cơ bỏ sót một lần nhấn.
    }
}
```

**Đúng hướng khi physics phải xử lý yêu cầu:**

```csharp
private bool actionRequested;

private void Update()
{
    if (Input.GetKeyDown(KeyCode.Space))
    {
        actionRequested = true;
    }
}

private void FixedUpdate()
{
    if (!actionRequested)
    {
        return;
    }

    actionRequested = false;
    // Thực hiện đúng một hành động physics.
}
```

Các đoạn trên là mẫu đặt **trong lớp `MonoBehaviour`**, sử dụng Input Manager cũ. Với Input System mới, phần ghi nhận sự kiện có thể diễn ra trong callback action; điều quan trọng là **yêu cầu được lưu đến lúc bước vật lý tiêu thụ**.

## 11. Bài tập tự kiểm tra

### Bài 1 — Chọn callback

Cho các yêu cầu:

- A. Mỗi khi nhận input quay camera bằng chuột, đọc giá trị chuột và lưu góc nhìn.
- B. Đẩy một Rigidbody bằng lực.
- C. Đặt lại vị trí camera theo vị trí nhân vật sau khi nhân vật chạy logic di chuyển bằng Transform.
- D. Khi số điểm thay đổi, hiển thị điểm mới lên UI.
- E. Ghi nhận lần nhấn phím nhảy, sau đó áp xung lực cho Rigidbody.

Hãy chọn callback hoặc loại sự kiện phù hợp, giải thích vì sao. Một yêu cầu có thể cần phối hợp nhiều thời điểm.

### Bài 2 — Tính bước dịch chuyển

Một đối tượng kinematic có `speed = 5` đơn vị/giây, `Fixed Timestep = 0,02` giây, di chuyển liên tục theo trục X dương, không bị cản. Hỏi mỗi lần xử lý `FixedUpdate` nên tăng vị trí bao nhiêu đơn vị? Nếu trong một frame hình ảnh Unity xử lý **ba** bước vật lý liên tiếp, tổng quãng đường tính theo lệnh di chuyển là bao nhiêu?

### Bài 3 — Phân biệt hai loại “giật”

- Trường hợp 1: Camera theo Player bằng `Update`, còn Player cũng di chuyển bằng `Update`, nhưng không có thứ tự script rõ ràng.
- Trường hợp 2: Player dùng Rigidbody cập nhật ở `FixedUpdate` 50 Hz, màn hình hiển thị 120 FPS, camera đã đặt ở `LateUpdate`.

Hỏi tại sao cả hai có thể trông giật, và điều chỉnh gì cần kiểm tra trước?

### Bài 4 — Sửa logic bỏ sót input

Giả sử bạn đang đọc `Input.GetKeyDown(KeyCode.Space)` trực tiếp trong `FixedUpdate` để tạo cú nhảy vật lý. Hãy tách việc đọc yêu cầu và áp dụng lực thành hai callback, xóa cờ sau khi áp lực, đồng thời giải thích giới hạn của việc lưu sự kiện chỉ bằng một `bool`.

### Tự đối chiếu

**Bài 1:** A: input theo frame (`Update`/Input Action), cập nhật camera thường `LateUpdate`; B: `FixedUpdate`; C: `LateUpdate`; D: cập nhật khi điểm đổi bằng sự kiện/phương thức; E: đọc input ở `Update` hoặc Input Action callback, lưu yêu cầu, áp xung lực ở `FixedUpdate`.

**Bài 2:** bước dịch chuyển là `5 × 0,02 = 0,1` đơn vị; sau ba bước là **0,3 đơn vị**. Đây là quãng đường của ba phép dịch chuyển và giả định không có chặn chuyển động.

**Bài 3:** trường hợp 1 có phụ thuộc thứ tự giữa hai `Update`, nên chuyển camera follow sang `LateUpdate`. Trường hợp 2 đến từ chênh lệch giữa physics step và FPS render; kiểm tra **Rigidbody Interpolation**, cách camera đọc target và thiết lập smoothing. Việc chỉ đổi callback có thể chưa đủ.

**Bài 4:** mẫu lời giải chính là `actionRequested` ở cuối mục 10. Một `bool` gộp nhiều lần nhấn trước bước tiêu thụ thành một yêu cầu; dùng counter/queue nếu thiết kế cần bảo toàn từng sự kiện. Với jump, còn cần thêm kiểm tra grounded và quy tắc gameplay.

## 12. Checklist trước khi đưa vào dự án game thật

- [ ] Xác định ai sở hữu chuyển động của GameObject: **Transform trực tiếp**, **Rigidbody**, **Animator** hay hệ thống khác.
- [ ] Đọc input tại thời điểm input có hiệu lực; không trông chờ `GetKeyDown` trong `FixedUpdate`.
- [ ] Sử dụng `Time.deltaTime` cho phép di chuyển/đếm thời gian theo frame và `Time.fixedDeltaTime` cho phép tính bước cố định khi phù hợp.
- [ ] Không nhân `deltaTime` tùy tiện vào `AddForce` nếu ForceMode/API đã mô tả đại lượng theo cách khác.
- [ ] Đưa lệnh điều khiển Rigidbody vào bước vật lý; tránh cạnh tranh cập nhật Transform.
- [ ] Cập nhật camera follow ở thời điểm đọc được target đã cập nhật; đánh giá Interpolation nếu target dùng physics.
- [ ] Không giả định thứ tự giữa các script cùng callback; ghi rõ phụ thuộc dữ liệu và lựa chọn cơ chế điều phối khi cần.
- [ ] Tránh xử lý nặng hoặc `Debug.Log` dày đặc mỗi `Update`/`FixedUpdate`.
- [ ] Thử trên FPS cao/thấp và thiết bị mục tiêu; dùng Profiler để tìm điểm nghẽn thực tế.

**Kết quả mong đợi:** người học phân biệt được ba callback theo **lịch chạy và trách nhiệm**: `Update` tiếp nhận và xử lý trạng thái theo frame, `FixedUpdate` thực thi công việc gắn với mô phỏng vật lý, còn `LateUpdate` hoàn thiện các phụ thuộc sau khi `Update` kết thúc. Phối hợp đúng ba thời điểm giúp hành vi C# trong `MonoBehaviour` dễ kiểm soát, giảm lỗi input và giật hình, đồng thời tạo nền tảng cho camera, điều khiển nhân vật, vật lý, prefab và đo hiệu năng khi phát triển trò chơi Unity.
