# Đánh giá độ ổn định, tính tái lập và chi phí mô phỏng vật lý 3D trong Unity

> **Chương:** Vật lý 3D  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity, tổ chức scene/GameObject/prefab, viết hành vi C# với `MonoBehaviour`, tích hợp vật lý 3D với hình ảnh, âm thanh và tài nguyên, đồng thời đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **độ ổn định**, **tính tái lập** và **chi phí mô phỏng**; đặt tiêu chí đo cho cả ba thay vì chỉ nhìn FPS.
2. Giải thích tác động của `Time.fixedDeltaTime`, số bước physics mỗi frame, solver, collider, chuyển động và collision detection.
3. Thiết kế một kịch bản thử nghiệm vật lý 3D có điều kiện đầu giống nhau, tác động theo **fixed tick** và kết quả ghi lại có thể so sánh.
4. Nhận biết ranh giới của **determinism** trong Unity/PhysX: tái lập tốt trong điều kiện kiểm soát không đồng nghĩa bit-for-bit giống nhau trên mọi nền tảng.
5. Đọc chỉ số CPU/GC, số bước mô phỏng, độ trễ và hiện tượng xuyên vật/rung/lệch vị trí bằng Unity Profiler và một probe C# nhỏ.
6. Đề xuất thay đổi có kiểm soát, thử lại và chỉ chấp nhận tối ưu khi **đúng hành vi lẫn ngân sách frame**.

## 1. Ba tiêu chí đánh giá không thể thay thế nhau

Một scene có thể chạy nhanh nhưng vật xuyên tường; cũng có thể không xuyên tường nhưng hai lần chơi cùng thao tác lại cho kết quả khác nhau. Cần đánh giá độc lập:

| Tiêu chí | Câu hỏi cần trả lời | Dấu hiệu/đơn vị có thể đo |
| --- | --- | --- |
| **Độ ổn định (stability)** | Vật có nổ lực, rung kéo dài, xuyên collider, xuyên sàn hoặc chuyển động bất thường không? | Số lần xuyên, độ lệch/dao động vị trí, tốc độ cực đại, contact/joint failure. |
| **Tính tái lập (repeatability)** | Cùng scene, cấu hình, điều kiện đầu và chuỗi input có cho kết quả đủ gần nhau sau N bước mô phỏng không? | Sai số vị trí (m), góc (độ), số/sự kiện tiếp xúc, kết quả thắng/thua. |
| **Chi phí mô phỏng (simulation cost)** | Physics dùng bao nhiêu CPU, frame có bị dồn nhiều bước FixedUpdate, có đạt ngân sách máy đích không? | Physics CPU time, p95/p99 frame time, fixed steps/frame, GC alloc, số body/contact. |

**Một phép đo tốt cần cả điều kiện đạt.** Ví dụ game bắn bi muốn bóng không lọt qua sàn mỏng, điểm rơi sau 250 bước chỉ lệch trong dung sai cho phép và p95 main-thread frame time dưới ngân sách mục tiêu. Dung sai phải dựa vào gameplay; không có ngưỡng “chuẩn Unity” áp dụng cho mọi game.

### Ví dụ phân biệt

- Tăng số solver iterations làm chồng hộp vững hơn, nhưng có thể làm Physics CPU tăng: **stability tăng, cost tăng**.
- Hạ `fixedDeltaTime` từ `0.02` xuống `0.01` có thể giảm sai số theo bước trong vài tình huống, nhưng tăng số bước mô phỏng mỗi giây: **cần đo lại hiệu năng**.
- Hai lần test có sai số tọa độ cực nhỏ nhưng một lần kích hoạt trigger, một lần không: **tái lập về kết quả gameplay chưa đạt**, dù số đo vị trí gần nhau.
- Một scene có FPS trung bình 60 nhưng thỉnh thoảng frame 80 ms: trải nghiệm vẫn giật; **FPS trung bình không mô tả spike**.

## 2. Fixed timestep và áp lực lên frame

### 2.1. Physics step không trùng render frame

Trong chế độ mô phỏng tự động thường dùng, vật lý 3D được cập nhật theo bước thời gian cố định do `Time.fixedDeltaTime` điều khiển. Mặc định thường là `0.02` giây game, tức **50 bước/giây game** khi time scale bình thường. Render chạy theo nhịp riêng: ở 60 FPS, một frame hiển thị dài khoảng **16,67 ms**.

```text
Thời gian thực (minh họa, 60 FPS render và 50 Hz physics)

Render:  |----frame----|----frame----|----frame----|----frame----|
Physics: |------step 1------|------step 2------|------step 3------|

Một frame render có thể có 0, 1 hoặc nhiều bước FixedUpdate.
```

Phân chia trách nhiệm phù hợp:

- `Update` hoặc callback Input System: **thu ý định** di chuyển, nhảy, bắn.
- `FixedUpdate`: dùng ý định đã lưu để áp lực, vận tốc hoặc lệnh di chuyển vật lý phù hợp.
- `Rigidbody`, collider và Physics solver: mô phỏng tương tác.
- Camera/render: hiển thị kết quả; `Rigidbody.Interpolate` có thể giúp chuyển động mượt ở tốc độ render khác physics.

**Không dùng `Time.deltaTime` như đồng hồ đo thời gian CPU của physics.** Nó là bước thời gian game theo frame. Cũng không coi `Interpolate` là cách nâng độ chính xác va chạm: interpolation chỉ tác động cách trình bày transform giữa các bước.

### 2.2. Đổi fixedDeltaTime ảnh hưởng nhiều hơn Physics

| `fixedDeltaTime` | Tần suất danh nghĩa khi `timeScale = 1` | Hệ quả cần kiểm tra |
| --- | ---: | --- |
| 0,04 s | 25 Hz | Ít bước hơn, nhưng chuyển động/va chạm có thể thô hơn. |
| 0,02 s | 50 Hz | Điểm khởi đầu phổ biến, không mặc định tối ưu. |
| 0,01 s | 100 Hz | Nhiều bước hơn; có thể cải thiện một số tình huống nhưng tăng CPU. |

Tần suất là phép tính `1 / fixedDeltaTime`, **không phải cam kết** rằng thiết bị luôn xử lý đúng số bước theo đồng hồ thực trong mọi tình huống. Nếu frame chậm, Unity có thể cố chạy nhiều bước fixed để bắt kịp. Kết quả là Physics, những script `FixedUpdate` và xử lý collision callbacks cùng tăng tải trong frame đó.

`Time.maximumDeltaTime` giới hạn mức thời gian mà Unity cố “bắt kịp” theo những quy tắc của vòng lặp, giúp tránh tích lũy công việc vật lý vô hạn khi máy quá tải. Tuy nhiên, đặt giới hạn thấp không tự sửa solver; nó có thể khiến **thời gian mô phỏng tiến chậm so với thời gian thực**. Tăng hay giảm giới hạn phải gắn với chính sách của game và đo trên máy yếu.

### 2.3. Dấu hiệu “spiral of death”

Một frame chậm → phải chạy nhiều fixed steps để bắt kịp → chính số bước ấy lại làm frame tiếp theo chậm → game tiếp tục tụt. Khi gặp hiện tượng này, không chỉ hạ `fixedDeltaTime` hoặc tăng solver iteration để “mượt hơn”: những thay đổi đó có thể làm vòng lặp nặng hơn. Hãy đo **số bước physics/frame, chi phí từng bước và chi phí toàn frame**.

## 3. Nhận diện vấn đề ổn định theo triệu chứng

| Triệu chứng | Nguyên nhân thường cần kiểm tra | Cách điều tra đầu tiên |
| --- | --- | --- |
| Đạn/vật nhanh xuyên vật mỏng | **Tunneling** do lấy mẫu rời rạc, collider nhỏ, vận tốc cao. | So sánh Discrete/CCD phù hợp, quét `Raycast`/`SphereCast` theo quãng đường. |
| Chồng hộp rung, lún, bắn ra | Vật bắt đầu chồng lấn, collider sai, khối lượng rất chênh, solver chưa đủ. | Kiểm tra hình học, điểm spawn, mass ratio, solver iterations. |
| Rigidbody bị kéo giật theo camera | Fixed timestep khác render, camera update không phù hợp hoặc đổi Transform trực tiếp. | So sánh có/không `Interpolate`; kiểm tra script di chuyển/camera. |
| Vật kinematic đẩy dynamic bất thường | Di chuyển/teleport kinematic quá lớn hoặc collider xuyên vào vật khác. | Dùng API physics thích hợp, xét tốc độ/đường đi và contact. |
| Vật quay mất kiểm soát hoặc joint vỡ | Hình va chạm, ràng buộc, mass, timestep, lực/torque và solver. | Tách joint, giảm độ khó của scene thử, thử từng tham số. |
| Trigger/collision lúc có lúc không | Pair bị lọc theo layer, Rigidbody/trigger setup sai, vật đi qua trong một bước. | Dùng Physics Debugger, collision matrix, so sánh với cast. |
| Scene chỉ chậm khi nhiều vật cùng chạm | Số contact pairs, solver, callbacks hoặc script trong `OnCollisionStay`. | Profiler Timeline; tách Physics.Simulate khỏi mã callback và GC. |

### 3.1. Solver iterations và tỷ lệ khối lượng

Solver giải những ràng buộc tiếp xúc và joint theo số lần lặp hữu hạn. Unity cung cấp các thông số như **Default Solver Iterations**, **Default Solver Velocity Iterations** trong Physics settings, và một số override trên Rigidbody. Tăng số vòng lặp có thể cải thiện ổn định của chồng vật/joint trong trường hợp phù hợp, **đổi lại chi phí CPU**.

Trước khi tăng, kiểm tra:

1. Các collider có **đang chồng lấn ngay từ lúc spawn** không?
2. Có một Rigidbody cực nặng tác động lên đối tượng rất nhẹ không?
3. Có script liên tục ghi đè transform/velocity sau khi solver vừa xử lý không?
4. Một đối tượng thật sự cần MeshCollider non-convex động hay có thể dùng compound primitive?
5. Có phải joint bị ép quá xa chỉ sau một bước vì input/teleport?

Không coi việc tăng solver lên mức rất cao là giải pháp mặc định cho mọi lỗi.

### 3.2. CCD và kích thước bước

Các mode như `Continuous`, `Continuous Dynamic` và `Continuous Speculative` có thể giúp hạn chế xuyên vật trong những **cặp đối tượng được hỗ trợ**, nhưng có giới hạn và trade-off. Speculative CCD cũng có thể phát sinh tiếp xúc được dự đoán mà người chơi cảm thấy như va chạm sớm.

Với đạn cực nhanh, một cách tiếp cận khác là kiểm tra **đoạn di chuyển dự kiến trong bước này** bằng ray/sphere cast rồi xử lý trúng đích. Cơ chế đó vẫn cần xác định rõ mask, trigger và trường hợp đạn sinh ra bên trong collider. Không đồng thời dùng cast và OnCollisionEnter để gây sát thương hai lần.

### 3.3. Độ ổn định không chỉ là số học

Một object từ pool được tái sử dụng nhưng còn velocity cũ, một parent bị scale khác 1, animation ghi Transform cùng lúc physics, hoặc callback từ scene cũ chạy muộn cũng tạo ra hành vi “vật lý bất ổn”. Vì thế trước khi chỉnh solver, cần kiểm tra **vòng đời GameObject/prefab**, thứ tự khởi tạo và ai sở hữu chuyển động.

## 4. Tính tái lập khác với determinism tuyệt đối

**Tái lập thực nghiệm:** tạo cùng điều kiện đầu, chạy cùng số fixed steps và cùng chuỗi tác động, rồi so sánh kết quả theo dung sai gameplay. **Determinism tuyệt đối:** cùng trạng thái/đầu vào luôn tạo ra chính xác cùng trạng thái ở mọi bước, đôi khi đòi tương đương bit-for-bit.

Unity Physics 3D thông thường dùng **PhysX** và số thực dấu phẩy động. Không nên giả định simulation luôn deterministic bit-for-bit giữa:

- Hai nền tảng hoặc kiến trúc CPU khác nhau.
- Các phiên bản Unity/PhysX khác nhau, cách compile hoặc cấu hình khác.
- Hai lần chạy có thứ tự khởi tạo/contact/async khác nhau.
- Scene chứa nhiều tiếp xúc gần ngưỡng, joint phức tạp hoặc xử lý không cố định theo tick.

Ngay cả khi `Random.InitState(seed)` được gọi với cùng seed, **điều đó chỉ kiểm soát luồng sinh số ngẫu nhiên tương ứng**; nó không buộc Physics solver và mọi callback phải tái tạo kết quả bit-for-bit. Với game multiplayer lockstep hoặc replay cạnh tranh cần tính xác định nghiêm ngặt, phải nghiên cứu một giải pháp simulation phù hợp (ví dụ fixed-point/deterministic engine hoặc kiến trúc server-authoritative); không chỉ dựa vào Rigidbody PhysX mặc định.

### 4.1. Điều kiện tối thiểu cho phép thử có giá trị

Ghi và giữ nguyên:

- Phiên bản Unity, cấu hình build/Physics settings, backend và nền tảng.
- Scene/prefab, số Rigidbody/collider, layer collision matrix, physics material, mass, constraints.
- Vị trí, rotation, vận tốc/độ quay ban đầu, các object active và **không để collider bắt đầu chồng lấn** ngoài ý định.
- `Time.fixedDeltaTime`, collision detection, solver iterations, gravity và sleep settings.
- Thứ tự tạo object, fixed tick áp dụng lực/input, dữ liệu random được seed ở đúng thời điểm.
- Số **fixed steps đã chạy** thay vì chỉ ghi “chạy 5 giây đồng hồ”.

```text
Run A                           Run B
-----                           -----
Load same scene                 Load same scene
Reset same initial state        Reset same initial state
Apply inputs at tick 1, 40...   Apply inputs at tick 1, 40...
Simulate exactly N steps        Simulate exactly N steps
Capture outcome                 Capture outcome
            \                 /
             compare positions,
             contacts, outcomes
```

Trong một scene quá phức tạp, bắt đầu bằng **một vật và một sàn** rồi thêm từng yếu tố. Cách này giúp phân biệt lỗi do mô hình vật lý với lỗi do script, animation hoặc nguồn input.

### 4.2. Đo theo dung sai và theo gameplay outcome

Giả sử sau 250 fixed steps, vị trí cuối của bóng trong hai lần chạy lần lượt là `A = (2,00; 0,50; 0,00)` và `B = (2,01; 0,50; 0,00)` (đơn vị Unity world). Độ lệch:

\[
e_p = \lVert \mathbf{p}_A - \mathbf{p}_B \rVert = 0{,}01
\]

Nếu bài thử cho phép lệch tối đa `0,02` world units, vị trí **đạt**; nhưng phải tiếp tục kiểm tra quả bóng đã chạm target đúng lần, không lọt qua sàn và kết quả gameplay có giống nhau không. Dung sai này **do bài thử tự định nghĩa**, không phải ngưỡng an toàn mặc định của Unity.

Các tiêu chí có thể phân loại:

| Kết quả | So sánh | Hợp lý khi |
| --- | --- | --- |
| Vị trí | `Vector3.Distance(A, B)` | Gameplay chịu được lệch tọa độ nhỏ. |
| Hướng quay | `Quaternion.Angle(A, B)` | Vật có hướng ảnh hưởng va chạm/camera. |
| Tốc độ/đường đi | Chụp mẫu ở một số tick xác định | Lỗi xảy ra giữa đường dù vị trí cuối giống nhau. |
| Collision / trigger | Số sự kiện, cặp collider và tick sự kiện | Pickup, hit detection hoặc va chạm là điều kiện gameplay. |
| Trạng thái cuối | Alive/Dead, thắng/thua, đã nhặt item | Kết quả có ý nghĩa hơn sai số số học nhỏ. |

Không nên so sánh **chuỗi log theo thứ tự callback** như bằng chứng determinism nếu không xác định rõ cơ chế sắp xếp. Khi nhiều vật đồng thời tiếp xúc, thứ tự sự kiện có thể khác; nếu logic game phụ thuộc thứ tự, đó chính là một rủi ro cần xử lý.

## 5. Thực hành có thể lặp lại: bóng va chạm và chồng hộp

### 5.1. Dựng một scene kiểm thử cô lập

Tạo scene `PhysicsTrial` (ví dụ trong project thực tế, không cần tạo trong bài đọc này):

```text
PhysicsTrial
├── Floor                  (BoxCollider; static)
├── TargetWall             (BoxCollider; static)
├── ProbeBall              (SphereCollider + Rigidbody + PhysicsTrialProbe)
└── BoxStack
    ├── Box_01             (BoxCollider + Rigidbody)
    ├── ...
    └── Box_08             (BoxCollider + Rigidbody)
```

Đặt kích thước/điều kiện ban đầu rõ ràng: ví dụ sàn `(12,1,12)` ở `(0,-0,5,0)`; bóng tại `(-3,2,0)`, scale `(1,1,1)`, Rigidbody Mass `1`, Use Gravity bật, Is Kinematic tắt; tường đặt ở `x = 3`. Chồng 8 hộp **không xuyên nhau từ khi spawn**, dùng collider đơn giản và khối lượng tương đương.

Thử nghiệm gồm hai nhóm:

1. **Bóng đơn lẻ:** đo sau 250 fixed steps với cùng một xung lực để quan sát đường đi, contact và kết quả.
2. **Chồng hộp:** quan sát ổn định/sụp đổ sau cùng số bước và so sánh tác động của solver iterations.

Không dùng kết quả của chồng hộp để giải thích tự động mọi sai lệch của bóng. Hai thí nghiệm có mục tiêu và độ nhạy khác nhau.

### 5.2. File `PhysicsTrialProbe.cs`

Script dưới đây chỉ áp dụng **một xung lực ở fixed tick đầu tiên** và ghi **một bản tóm tắt sau N bước vật lý**. Gắn nó lên `ProbeBall`, cùng GameObject có `Rigidbody` và `SphereCollider`. Nó cố tình không ghi log mỗi frame để tránh chính Logger làm sai phép đo.

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class PhysicsTrialProbe : MonoBehaviour
{
    [SerializeField, Min(1)] private int fixedSteps = 250;
    [SerializeField] private Vector3 initialImpulse =
        new Vector3(3f, 0f, 0f);

    private Rigidbody body;
    private Vector3 startPosition;
    private Vector3 previousPosition;
    private float maxStepTravel;
    private int submittedSteps;
    private int collisionEntries;
    private int triggerEntries;
    private int firstCollisionStep = -1;
    private bool finished;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        startPosition = body.position;
        previousPosition = startPosition;
    }

    private void FixedUpdate()
    {
        if (finished || body == null) return;

        // FixedUpdate hiện tại nhìn thấy trạng thái đã có từ
        // những bước physics trước; chụp tới bước N cho phép
        // so sánh dữ liệu cùng mốc ở mọi lần chạy.
        Vector3 current = body.position;
        if (submittedSteps > 0)
        {
            float distance = Vector3.Distance(
                previousPosition, current);
            maxStepTravel = Mathf.Max(maxStepTravel, distance);
        }
        previousPosition = current;

        if (submittedSteps >= fixedSteps)
        {
            finished = true;
            Debug.Log(
                $"PhysicsTrial | steps={fixedSteps} " +
                $"dt={Time.fixedDeltaTime:F4} " +
                $"start={startPosition.ToString("F4")} " +
                $"end={current.ToString("F4")} " +
                $"maxStepTravel={maxStepTravel:F4} " +
                $"collisionEnter={collisionEntries} " +
                $"triggerEnter={triggerEntries} " +
                $"firstContactStep={firstCollisionStep} " +
                $"unity={Application.unityVersion}",
                this);
            return;
        }

        if (submittedSteps == 0)
            body.AddForce(initialImpulse, ForceMode.Impulse);

        submittedSteps++;
    }

    private void OnCollisionEnter(Collision collision)
    {
        if (finished) return;
        collisionEntries++;
        if (firstCollisionStep < 0)
            firstCollisionStep = submittedSteps;
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!finished)
            triggerEntries++;
    }
}
```

**Cách chạy và đọc kết quả:**

1. Cấu hình scene, Rigidbody, Physics Materials và `Time.fixedDeltaTime`. Giữ nguyên các giá trị khi so sánh những lần chạy cùng cấu hình.
2. Vào Play Mode. Probe gửi impulse trong `FixedUpdate` đầu tiên; chỉ ở `FixedUpdate` sau khi **250 lượt simulation đã có cơ hội chạy** mới xuất một log tổng hợp.
3. Dừng Play, tải lại scene về trạng thái ban đầu và chạy lại ít nhất ba lần. Chép các trường `end`, `maxStepTravel`, `collisionEnter` và `firstContactStep` ra bảng kết quả.
4. Thay đổi **một yếu tố** (ví dụ fixed timestep hoặc collision detection), chạy lại đủ lần rồi so sánh cả **chất lượng va chạm lẫn frame time**.

Mốc `firstContactStep` là tick được ghi bởi callback collision khi giải mô phỏng; có thể phản ánh tick xử lý callback theo vòng đời physics. Dùng nhất quán để **so sánh trong cùng môi trường**, không coi nó là đồng hồ chính xác đến mili giây thực.

**Giới hạn:** `maxStepTravel` đo khoảng dịch chuyển giữa các mẫu, không đo trực tiếp độ xuyên collider hoặc contact penetration. Probe chỉ xem một Rigidbody, không thu thập toàn bộ contact của chồng hộp. Nếu game tự reset/tạo lại instance trong Play, cần đảm bảo mỗi lần bắt đầu từ một scene/session mới; script không tự reset vận tốc và những object khác.

### 5.3. Bảng ghi thử

| Run | Fixed dt (s) | CCD | Solver Iterations | End position (x,y,z) | Collision enters | p95 Physics CPU (ms) |
| --- | ---: | --- | ---: | --- | ---: | ---: |
| A1 | 0,02 | Discrete | 6 | Ghi sau chạy | Ghi sau chạy | Ghi sau chạy |
| A2 | 0,02 | Discrete | 6 | Ghi sau chạy | Ghi sau chạy | Ghi sau chạy |
| A3 | 0,02 | Discrete | 6 | Ghi sau chạy | Ghi sau chạy | Ghi sau chạy |
| B1 | 0,01 | Discrete | 6 | Ghi sau chạy | Ghi sau chạy | Ghi sau chạy |
| C1 | 0,02 | CCD phù hợp | 6 | Ghi sau chạy | Ghi sau chạy | Ghi sau chạy |

**Các số 6, 0,02 và 0,01 chỉ là thiết lập thử minh họa**, không phải khuyến nghị chung. Mỗi nhóm B/C cần lặp lại nhiều lượt giống nhóm A để thấy biến thiên. Khi so sánh `fixedDeltaTime` khác nhau, phải quyết định so sánh **cùng số fixed steps** hay **cùng thời gian mô phỏng**: 250 bước × 0,02 s = **5 s**, còn 250 bước × 0,01 s = **2,5 s**. Muốn so sánh đúng mốc 5 s, cấu hình 0,01 s cần **500 bước**, không giữ 250 rồi kết luận quỹ đạo khác do solver.

## 6. Input replay: phải ghi lệnh theo tick, không theo frame hiển thị

Để thử tính tái lập của một nhân vật, tránh mô tả input kiểu “nhấn Jump khoảng giây thứ 2” hoặc chạy lại bằng tay với tốc độ màn hình khác nhau. Thay vào đó, lưu **lệnh gameplay đã chuẩn hóa kèm chỉ số fixed tick**:

```text
Fixed tick  1: Impulse (3, 0, 0)
Fixed tick 40: Impulse (0, 5, 0)
Fixed tick 90: Force  (1, 0, 0) cho một fixed step
...
```

Trong game thật, có thể lưu một cấu trúc `struct PhysicsCommand { int tick; Vector3 value; ForceMode mode; }` với ID actor. Khi replay, scheduler áp lệnh ở đúng tick, với cùng state ban đầu. Input System vẫn có thể thu sự kiện trên render frame, nhưng **bước chuyển input sang lệnh physics** phải rõ ràng để một cú nhấn không bị dùng 0 hoặc 2 lần khi frame rate thay đổi.

### 6.1. Những yếu tố làm replay sai dù “đầu vào giống”

- Callback đọc input/ra lệnh ở `Update` và gọi `AddForce` trực tiếp theo FPS.
- Dùng `Random.Range` ở các script có thứ tự chạy hoặc số lần gọi thay đổi.
- Spawn prefab ở những frame khác nhau; `Awake`/`OnEnable` có side effect hoặc thay đổi state toàn cục.
- Logic `OnCollisionEnter` tự tạo lực, hủy object hoặc spawn VFX làm thay đổi mô phỏng.
- Chạy animation và script đồng thời điều khiển Rigidbody/Transform theo hai lịch cập nhật khác nhau.
- Thứ tự xử lý một tập hợp đối tượng phụ thuộc dictionary/hash order, thread hoặc async completion.

Replay tốt cần kiểm soát cả **dữ liệu khởi tạo**, **lệnh tác động**, **thứ tự hệ thống** và **điểm ghi nhận kết quả**. Dù vậy, với PhysX thông thường, một bản replay chỉ nên hứa tính nhất quán **trong dung sai đã thử**, không hứa determinism bit-for-bit trên mọi máy.

## 7. Đo chi phí mô phỏng bằng Profiler

### 7.1. Phân biệt phần việc của Physics và phần việc của script

Trong Unity Profiler, một frame có thể chứa:

```text
Main thread frame
├── Scripts / Update
├── FixedUpdate (có thể lặp nhiều lần)
│   ├── Script FixedUpdate
│   ├── Physics simulation / contact solving
│   └── Collision/Trigger callbacks
├── Animation
├── UI / Rendering preparation
└── Các hệ thống khác
```

Tên marker và cách nhóm chính xác phụ thuộc phiên bản Unity và chế độ Profiler. Một script `OnCollisionStay` nặng có thể xuất hiện dưới nhóm callback/script gần Physics; đừng quy toàn bộ thời gian đó cho engine solver.

| Chỉ số | Hỏi điều gì? | Hướng hành động |
| --- | --- | --- |
| **Physics simulation CPU** | Bao nhiêu thời gian cho mô phỏng/solver và hoạt động physics của frame? | So sánh số body/contact, solver/CCD, collider, số fixed steps. |
| **FixedUpdate script CPU** | Script chạy trên mỗi bước fixed có nặng không? | Loại bỏ tìm kiếm, log, cấp phát; chỉ làm việc cần ở fixed tick. |
| **Main-thread frame time p95/p99** | Có frame giật dù trung bình tốt không? | Kiểm tra frame có nhiều fixed steps hoặc GC/Instantiate. |
| **GC Alloc và memory** | Callback collision, pooling, logging có cấp phát quá nhiều? | Profile code path nặng và vòng đời đối tượng. |
| **Số active Rigidbody/contact** | Có tăng bất ngờ khi spawn hoặc chồng vật? | Kiểm tra layer matrix, phạm vi scene và loại collider. |
| **GPU frame time** | Nút thắt có thật ở vật lý không? | Nếu GPU-bound, chỉ tối ưu solver không chắc tăng FPS. |

**Đọc số liệu trong cùng bối cảnh:** cùng scene, số vật thể, camera, đồ họa, device, thermal state tương đối, build settings và quãng thời gian đo. Khi bật Deep Profiling, overhead tăng; nên dùng để tìm nguyên nhân, không lấy số tuyệt đối làm KPI duy nhất.

### 7.2. Ví dụ phép tính ngân sách

Ở 60 FPS, ngân sách trung bình toàn frame khoảng `1000 / 60 ≈ 16,67 ms`. Nếu trên Android, phần render preparation, animation, UI và gameplay đã mất **12,5 ms** ở p95 (số liệu giả định), khoảng ngân sách còn lại rất ít cho Physics, audio, engine overhead và spike. Nếu một frame bắt kịp **ba bước physics × 2 ms/bước = 6 ms**, tổng chi phí dễ vượt 16,67 ms.

Phép tính này chỉ minh họa cơ chế **dồn bước**; không cộng bừa marker lồng nhau trong Profiler. Hãy xác nhận frame time bằng Timeline, vì một số số liệu có thể thuộc các thread hoặc lồng bên trong vùng đo khác.

### 7.3. Một số hướng giảm chi phí có kiểm chứng

1. **Collision Layer Matrix:** bỏ tương tác không có ý nghĩa, ví dụ vật trang trí không cần phát hiện nhau.
2. **Collider shape:** ưu tiên primitive/compound phù hợp, tránh mesh phức tạp trên hàng trăm Rigidbody động.
3. **Dynamic/kinematic/static:** vật thật sự đứng yên không cần Rigidbody động; vật di chuyển có kiểm soát phải dùng cấu trúc physics phù hợp.
4. **Sleeping:** cho vật đủ điều kiện nghỉ; đừng liên tục viết vào Rigidbody đã yên làm nó thức dậy không cần thiết.
5. **CCD chọn lọc:** chỉ vật nhanh/thực sự có nguy cơ xuyên mới cần phương pháp liên tục.
6. **Fixed timestep/solver:** giảm bước/số vòng lặp khi vẫn đạt ổn định, không chỉnh mù để ép FPS.
7. **Callbacks và queries:** tránh raycast, tìm kiếm, log hoặc allocation lớn trong hàng nghìn `FixedUpdate`/`OnCollisionStay`.
8. **Transform sync:** hạn chế di chuyển collider qua Transform liên tục rồi gọi `Physics.SyncTransforms` lặp lại; chỉ đồng bộ khi thật sự cần truy vấn physics tức thời theo thiết kế.

Trong những game dùng nhiều raycast, có thể thử API batch/Job System phù hợp nhưng phải tuân thủ lifecycle, scheduling và hạn chế truy cập Unity API ngoài thread được hỗ trợ. Không mặc định phương án phức tạp nhanh hơn nếu chưa đo.

## 8. Thử nghiệm có kiểm soát: tránh tối ưu nhầm

Thiết kế một ma trận thí nghiệm nhỏ:

| Biến muốn đánh giá | Baseline | Biến thể | Điều bắt buộc giữ nguyên |
| --- | --- | --- | --- |
| Fixed timestep | 0,02 s | 0,01 s | **Cùng thời gian mô phỏng**, cùng đầu vào theo thời gian/tick đã quy đổi. |
| CCD của bóng | Discrete | Continuous mode phù hợp | Tốc độ, đường đi, collider và fixed timestep. |
| Solver iterations | Giá trị baseline | Tăng vừa phải | Số hộp, mass, vị trí spawn, timestep, vật liệu. |
| Loại collider | MeshCollider nặng | Compound primitive | Hình va chạm chấp nhận được và số vật active. |
| Layer filtering | Cho các layer trang trí va chạm | Tắt tương tác không cần | Không thay luật va chạm gameplay quan trọng. |

Với mỗi biến thể, ghi **stability, repeatability, cost**. Ví dụ thay MeshCollider bằng BoxCollider có thể giảm CPU nhưng tạo hitbox quá rộng khiến vật “chạm tường vô hình”; kết quả performance tốt hơn **không có nghĩa thay đổi hợp lệ**.

### 8.1. Quy trình đo có thể tái lập

1. Chốt bản Unity, nền tảng và player build cấu hình đo; lưu lại các thiết lập Physics liên quan.
2. Chuẩn bị scene test với vị trí ban đầu có số liệu, không nhập input thủ công khi chạy.
3. Chạy thử warm-up nếu có asset load/compile; sau đó lặp ít nhất ba lần baseline.
4. Thu kết quả probe sau cùng mốc bước/thời gian game, kết quả va chạm và profiler frame time.
5. Thay một biến, giữ nguyên các biến còn lại; đo lặp lại như baseline.
6. Kiểm tra sai số vị trí/góc và **kết quả gameplay** trong dung sai do dự án quy định.
7. Đo lại trên **thiết bị yếu nhất được hỗ trợ**, kiểm tra cả CPU và GPU.
8. Chấp nhận thay đổi khi giảm chi phí **hoặc** cải thiện độ ổn định theo mục tiêu mà không làm hỏng các tiêu chí còn lại.

## 9. Khi cần mô phỏng chủ động hoặc tách Physics Scene

Một số test cần điều khiển số bước mô phỏng **chính xác**, không phụ thuộc render loop. Unity có các API như `Physics.Simulate` và `PhysicsScene.Simulate` trong những chế độ/phạm vi phù hợp. Điểm quan trọng:

- Khi mô phỏng Physics Scene mặc định theo **chế độ tự động**, Unity quản lý fixed simulation; không tự gọi thêm `Physics.Simulate` trên cùng scene rồi tạo bước ngoài dự kiến.
- Trong chế độ **script/manual simulation** được phiên bản Unity hỗ trợ, code quyết định gọi bước mô phỏng với kích thước `dt` thích hợp. `Physics.Simulate` **không tự phát `FixedUpdate`** cho bạn như vòng lặp bình thường; test harness phải lên lịch các lệnh/tick riêng.
- Có thể dùng **Local Physics Scene**/`PhysicsScene` để tách bài test ra khỏi scene gameplay nếu phù hợp. Một số API, flag và quy trình tạo scene thay đổi theo phiên bản; cần đọc tài liệu đúng Editor đang sử dụng.
- Dù control chính xác số lần gọi simulate, **không mặc nhiên đạt deterministic bit-for-bit** trên các CPU/Unity version khác nhau.

Mô phỏng thủ công hữu ích khi làm automated test, chạy physics riêng hoặc tái hiện bug khó, nhưng làm tăng trách nhiệm kiểm soát các hệ thống khác: animation, script update, scene lifetime, callbacks và input. Với bài nhập môn đánh giá stability/cost, probe fixed-step trên scene cô lập ở phần 5 thường là điểm khởi đầu đơn giản hơn.

## 10. Bài tập tự đánh giá

**Bối cảnh giả định:** Game Unity 3D có 40 thùng Rigidbody động, một đạn bay nhanh và một sàn mỏng. Mục tiêu 60 FPS trên Android. Scene dùng `Time.fixedDeltaTime = 0,02 s`. Trong một lần chạy thử giả định, bóng có lúc xuyên sàn, chồng hộp rung và p95 main-thread frame time đạt **22 ms**; Profiler cho thấy vài frame phải mô phỏng nhiều fixed steps. Nhóm muốn giảm spike nhưng vẫn giữ kết quả trúng đạn và độ ổn định của chồng hộp.

**Yêu cầu:**

1. Nêu **ba tiêu chí** cần theo dõi, ít nhất hai metric cho mỗi tiêu chí.
2. Lập một quy trình chạy lại cùng scene/impulse sau **200 fixed steps**, ghi rõ state đầu và nguồn input.
3. Nếu giảm `fixedDeltaTime` từ `0,02` sang `0,01`, cần chạy bao nhiêu bước mới so sánh được **cùng 4 giây thời gian mô phỏng**?
4. Đề xuất thứ tự điều tra hiện tượng đạn xuyên sàn và chồng hộp rung, trước khi tăng global solver settings.
5. Giải thích tại sao **chạy lại bằng cùng random seed** không đủ chứng minh determinism trên PC và Android.
6. Nêu kế hoạch đo Profiler và tiêu chí chấp nhận thay đổi trên thiết bị đích, có tình huống phải từ chối tối ưu dù FPS tăng.

### Gợi ý tự đối chiếu

- **Stability:** số lần đạn xuyên sàn, độ rung/sụp chồng hộp, contact sai. **Repeatability:** vị trí/góc tại tick cố định, collision event/tick, kết quả trúng đạn. **Cost:** Physics CPU, FixedUpdate steps/frame, p95/p99 main-thread time, GC alloc.
- Reset scene, thiết lập phiên bản/physics/collider/impulse/mass/layer giống nhau, gửi lệnh theo tick, chụp sau đúng 200 bước và chạy lặp. Không dùng thời lượng nhấn phím bằng tay.
- `200 × 0,02 = 4 s`. Với `fixedDeltaTime = 0,01 s` cần **400 bước** để mô phỏng cùng **4 s**.
- Với đạn: kiểm tra collider, layer, vận tốc, kích thước sàn, collision detection rồi thử CCD/cast phù hợp. Với chồng hộp: kiểm tra spawn overlap, mass ratio, collider shape, transform write/animation; sau đó mới thử solver iterations hoặc timestep và đo.
- Seed không kiểm soát mọi thứ: thứ tự callback, tiếp xúc gần ngưỡng, floating-point/platform, version và hoạt động async vẫn có thể khác nhau.
- Chỉ chấp nhận khi đạn trúng đúng, chồng hộp ổn trong dung sai, không gây regression gameplay, p95/max frame và Physics CPU phù hợp ngân sách trên Android. **Từ chối** nếu thay collider giúp nhanh hơn nhưng đạn xuyên vật hoặc hitbox sai.

## 11. Checklist đánh giá vật lý trước khi phát hành

- [ ] Đã mô tả riêng ba mục tiêu **stability – repeatability – cost** và ngưỡng chấp nhận.
- [ ] Kịch bản thử có scene, prefab, trạng thái đầu, mass/layer/solver/CCD/fixed timestep được ghi lại.
- [ ] Tác động được gửi theo **fixed tick** thay vì bấm input thủ công khi cần test tái lập.
- [ ] Đã phân biệt số fixed steps và thời gian mô phỏng khi so sánh các `fixedDeltaTime` khác nhau.
- [ ] Không coi `Random.InitState` hay chạy lại cùng prefab là bằng chứng determinism tuyệt đối.
- [ ] Đã tìm lỗi spawn chồng lấn, parent/Transform, physics material, collider và vòng đời trước khi tăng solver.
- [ ] CCD và các phép cast được dùng có chủ đích; không gây sát thương hai lần từ hai hệ thống.
- [ ] Đã kiểm tra callback collision/trigger, điều kiện hit gameplay và kết quả cuối chứ không chỉ tọa độ.
- [ ] Đã phân biệt Physics solver, script FixedUpdate, GC và rendering khi đọc Profiler.
- [ ] Thay đổi tối ưu được so sánh với baseline cùng scene, số actor và thiết bị.
- [ ] Đã đo p95/p99 frame time, fixed steps/frame và Physics CPU trên **player build** của nền tảng đích.
- [ ] Nếu mô phỏng thủ công, đã kiểm soát simulation mode và không gọi trùng physics step.

**Ghi nhớ:** Physics 3D “tốt” không chỉ là chạy nhanh. Một cấu hình phải tạo **hành vi ổn định**, đủ **tái lập trong dung sai của gameplay** và **phù hợp ngân sách CPU/frame**. Với Unity/PhysX, hãy kiểm soát fixed timestep, input theo tick, collider/solver/CCD và vòng đời object; sau đó xác minh bằng thí nghiệm lặp lại cùng Profiler trên thiết bị phát hành, thay vì tối ưu theo cảm giác.

## Tài liệu tham khảo chính thức

- [Unity Manual — Time and Frame Rate Management](https://docs.unity3d.com/Manual/TimeFrameManagement.html): fixed timestep, cập nhật và ngân sách thời gian.
- [Unity Manual — 3D Physics](https://docs.unity3d.com/Manual/PhysicsSection.html): các hệ thống vật lý 3D và thiết lập liên quan.
- [Unity Manual — Physics Manager](https://docs.unity3d.com/Manual/class-PhysicsManager.html): solver, gravity, collision matrix và các thiết lập mô phỏng.
- [Unity Scripting API — Physics.Simulate](https://docs.unity3d.com/ScriptReference/Physics.Simulate.html): nguyên tắc mô phỏng vật lý bằng lệnh.
- [Unity Scripting API — PhysicsScene.Simulate](https://docs.unity3d.com/ScriptReference/PhysicsScene.Simulate.html): chạy các bước trên PhysicsScene.
- [Unity Scripting API — Rigidbody.AddForce](https://docs.unity3d.com/ScriptReference/Rigidbody.AddForce.html): xung lực, force modes và fixed step.
- [Unity Scripting API — Time.fixedDeltaTime](https://docs.unity3d.com/ScriptReference/Time-fixedDeltaTime.html): kích thước bước thời gian fixed.
- [Unity Scripting API — Time.maximumDeltaTime](https://docs.unity3d.com/ScriptReference/Time-maximumDeltaTime.html): giới hạn xử lý khi frame chậm.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GC và chi phí theo frame.

> Hành vi và tên API `Rigidbody`, collision detection, simulation mode, profiler markers hoặc solver có thể thay đổi theo Unity version/backend. Dự án thật cần đối chiếu tài liệu đúng phiên bản Editor, kiểm tra hạn chế của nền tảng và xác minh kết quả trong player build trên thiết bị đích.
