# Tránh phụ thuộc mong manh vào tên và đường dẫn trong Hierarchy

> **Chương:** GameObject và Transform  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; xây dựng hành vi bằng C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

Khi bắt đầu học Unity, việc tìm đối tượng bằng tên thường có vẻ thuận tiện: camera tìm `"Player"`; vũ khí tìm `"Arm/Hand"`; cửa tìm `"Level/Doors/Exit"`. Cách viết này dễ hoạt động ở scene mẫu, nhưng một lần đổi tên, chuyển GameObject sang parent mới, tạo thêm bản sao prefab hoặc tải scene khác có thể khiến đoạn code tìm sai đối tượng hoặc không tìm thấy đối tượng nào.

Mục tiêu của bài này là **giữ quan hệ giữa các GameObject bằng tham chiếu và hợp đồng component rõ ràng**, để có thể sắp xếp Hierarchy, tái sử dụng prefab và tạo đối tượng lúc chạy mà không liên tục sửa chuỗi tên trong code. Đây là kỹ năng nền tảng để quản lý scene, prefab, hệ thống gameplay, camera, UI và tài nguyên trong dự án Unity.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao tìm đối tượng bằng tên, chuỗi đường dẫn trong Hierarchy hoặc chỉ số con dễ bị lỗi khi dự án phát triển.
2. Phân biệt **tên GameObject**, **đường dẫn Hierarchy**, **quan hệ parent–child** và **tham chiếu đến đối tượng/component**.
3. Dùng `[SerializeField]` để nối phụ thuộc qua Inspector; dùng `GetComponent<T>()` để truy cập component cùng GameObject và cache tham chiếu khi hợp lý.
4. Chọn đúng cách tra cứu component trong con/cha, tag, hoặc đối tượng runtime; biết khi nào mỗi cách có giới hạn.
5. Truyền tham chiếu khi gọi `Instantiate`, tránh tìm lại đối tượng mới sinh bằng tên.
6. Xây một scene có **camera theo dõi prefab được spawn**, thử đổi tên và tổ chức lại Hierarchy mà chức năng vẫn hoạt động.
7. Phát hiện các vấn đề reference bị thiếu, trỏ nhầm clone, mất kết nối sau khi đổi scene hoặc thay prefab.

## 2. Hiểu đúng Hierarchy và Transform

### 2.1. Hierarchy là sơ đồ tổ chức, không phải định danh ổn định

Trong mỗi scene, cửa sổ **Hierarchy** hiển thị các GameObject và quan hệ cha–con. Mỗi GameObject có tên để người phát triển dễ nhận biết; các tên **không buộc phải duy nhất**. Bạn có thể có hai GameObject cùng tên `Enemy`, hoặc nhiều bản clone có tên gần giống nhau.

Ví dụ:

```text
Scene: Level01
├── Environment
│   └── Props
│       └── Crate
├── Actors
│   ├── Player
│   │   ├── Graphics
│   │   └── WeaponSocket
│   └── Enemy
└── Main Camera
```

Đội làm game có thể đổi tên `Actors` thành `Characters`, đưa `Player` vào `GameplayRoot`, hoặc đổi `Graphics` thành `Visuals`. Những thay đổi này là thao tác tổ chức nội dung bình thường. Nếu code dựa vào chuỗi `"Actors/Player/Graphics"`, chính thao tác biên tập scene có thể làm hỏng logic.

Ngược lại, nếu camera **được gán tham chiếu tới Transform của Player**, việc đổi tên hoặc chuyển Player sang parent khác thường không làm mất tham chiếu đó, miễn là **đối tượng được tham chiếu vẫn là chính đối tượng ấy**, không bị hủy và tạo lại thành một instance khác.

### 2.2. Transform và quan hệ cha–con

Mọi GameObject trong scene đều có `Transform` (với UI thường là `RectTransform`, một lớp kế thừa Transform). Transform chứa vị trí, góc xoay và tỷ lệ, đồng thời tham gia cấu trúc parent–child.

| Thuộc tính/API | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| `transform.position` | Vị trí trong **world space**. | Camera theo nhân vật, spawn vật tại tọa độ thế giới. |
| `transform.localPosition` | Vị trí **tương đối với parent**. | Gắn phụ kiện lên socket bên trong prefab. |
| `transform.rotation` | Hướng xoay trong world space (quaternion). | Hướng camera, bắn projectile. |
| `transform.localRotation` | Hướng xoay tương đối parent. | Xoay bộ phận trong một mô hình. |
| `transform.parent` | Parent trực tiếp, có thể bằng `null`. | Xem quan hệ hoặc gắn vào parent mới. |
| `transform.SetParent(newParent, true)` | Đặt parent và yêu cầu giữ vị trí/rotation/scale world ở mức có thể. | Đổi tổ chức mà muốn hạn chế thay đổi pose world. |
| `transform.SetParent(newParent, false)` | Đặt parent và giữ local transform. | Đặt một object vào socket với offset local đã chuẩn bị. |
| `transform.GetChild(index)` | Lấy child trực tiếp theo thứ tự hiện tại. | Duyệt danh sách con khi **thứ tự thực sự là dữ liệu**. |

**Đổi parent không giống đổi reference.** Ví dụ, nếu bạn gán biến `playerTarget` tới Transform của Player rồi gọi `playerTarget.SetParent(newRoot, true)`, biến vẫn trỏ tới đúng Transform đó. Tuy nhiên, tọa độ local của Player có thể thay đổi do không gian của parent mới, và tọa độ world cũng có thể chịu ảnh hưởng của transform phức tạp như non-uniform scale. Vì vậy, một tham chiếu còn hợp lệ không tự đảm bảo hình ảnh hoặc chuyển động không đổi.

### 2.3. Tên hiển thị khác với định danh lưu trữ

Unity lưu liên kết giữa các asset/component bằng thông tin định danh của hệ thống serialization, chẳng hạn GUID asset và file ID tương ứng. Các file `.meta` đóng vai trò quan trọng trong việc giữ liên kết asset khi làm việc qua version control.

Bạn **không cần tự sao chép GUID hoặc file ID vào chuỗi C#** để tạo reference. Khi kéo một component/Transform vào trường tương thích trong Inspector, Unity ghi nhận tham chiếu theo cơ chế serialization của nó.

Điều đó có giới hạn: tham chiếu sẽ mất nếu đối tượng nguồn bị **xóa**, prefab được xây lại theo cách thay component đích, scene reference không được đưa theo môi trường mới, hoặc một instance runtime bị hủy. Vì vậy, cần phân biệt **đổi tên/đổi tổ chức** với **xóa và tạo lại đối tượng**.

## 3. Những cách phụ thuộc vào tên hoặc đường dẫn dễ vỡ

### 3.1. Tìm toàn cảnh bằng tên

```csharp
// Ví dụ dễ vỡ, không khuyến nghị cho gameplay lâu dài.
GameObject player = GameObject.Find("Player");

if (player != null)
{
    transform.LookAt(player.transform);
}
```

Vấn đề:

- Nếu đổi tên `Player` thành `Hero`, lời tìm có thể không trả kết quả.
- Nếu có nhiều GameObject cùng tên `Player`, không nên giả định bạn sẽ chọn đúng instance cần dùng.
- Với đối tượng không active, tìm toàn cảnh theo kiểu này không phải cơ chế đáng tin để lấy mọi trường hợp.
- Nếu gọi liên tục trong `Update`, bạn tạo thêm công việc tìm kiếm không cần thiết; đặc biệt bất lợi khi có nhiều object hoặc trên thiết bị yếu.
- Nếu scene chưa tải hoặc Player chỉ được tạo sau đó, việc tìm ngay trong `Awake`/`Start` có thể thất bại.

Một biến thể cũng dễ vỡ:

```csharp
GameObject weapon = GameObject.Find("Actors/Player/WeaponSocket");
```

Chuỗi chứa đường dẫn ngầm gắn logic của script vào một cấu trúc Hierarchy cụ thể. Khi parent thay tên hoặc được chèn thêm node, chuỗi có thể không còn khớp.

### 3.2. Tìm child bằng đường dẫn

```csharp
// Script đang nằm trên Player.
Transform muzzle = transform.Find("Visuals/Arm/WeaponSocket");
```

`Transform.Find` tra cứu tên/đường dẫn tương đối trong cấu trúc con; nó **không phải phép tìm đệ quy tự do** qua tất cả hậu duệ. Khi một mắt xích trong đường dẫn thay đổi, kết quả có thể là `null`. Sau đó truy cập `muzzle.position` sẽ phát sinh lỗi nếu không kiểm tra.

Đường dẫn có thể phù hợp cho **tool chỉnh sửa nội bộ** trong một Hierarchy được kiểm soát chặt, nhưng đối với logic game dài hạn nên ưu tiên tham chiếu tường minh tới socket, component hoặc đối tượng đã được tạo.

### 3.3. Lấy con theo số thứ tự

```csharp
// Giả định child 0 luôn là nòng súng.
Transform muzzle = transform.GetChild(0);
```

Chỉ cần người thiết kế kéo một child lên trên hoặc thêm object mới làm child đầu tiên, ý nghĩa của số `0` đã đổi. Code có thể nhận nhầm object **mà không báo lỗi**.

Chỉ nên dùng `GetChild(i)` nếu thứ tự child là một phần của mô hình dữ liệu **đã được định nghĩa và duy trì**, ví dụ danh sách điểm được sắp xếp có chủ đích. Khi một child mang vai trò cố định như `Muzzle`, `CameraPivot`, `HealthBar` hoặc `LeftHand`, **trường reference đặt tên rõ nghĩa** an toàn hơn.

### 3.4. Tìm bằng tag không giải quyết mọi vấn đề

`GameObject.FindWithTag("Player")` tìm theo tag đã khai báo. Điều này tránh ràng buộc vào **tên đối tượng**, nhưng vẫn có những điều cần cân nhắc:

- Nếu có nhiều GameObject cùng tag, phương thức trả về một đối tượng phù hợp; không nên coi đó là duy nhất khi game chưa đảm bảo bất biến này.
- Nếu scene chưa có đối tượng active thuộc tag cần tìm, có thể nhận `null`.
- Một tag là **nhãn phân loại**, không mang cấu trúc hoặc dữ liệu chi tiết của component cần dùng.

Tag vẫn rất hữu ích để **phân loại tương tác**, ví dụ trong trigger:

```csharp
private void OnTriggerEnter(Collider other)
{
    if (other.CompareTag("Player"))
    {
        Debug.Log("Một đối tượng Player đi vào vùng.");
    }
}
```

Đây là bài toán khác: `other` đã là **đối tượng cụ thể do hệ thống vật lý truyền vào**, còn `CompareTag` chỉ quyết định có xử lý hay không. Đoạn code không cần đi tìm một Player nào đó trong scene.

## 4. Chiến lược thay thế: tham chiếu trực tiếp và component

### 4.1. Gán reference trong Inspector bằng `[SerializeField]`

Nếu scene hoặc prefab biết trước đối tượng nào cần cộng tác, khai báo một field kiểu phù hợp:

```csharp
using UnityEngine;

public class LookAtTarget : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void LateUpdate()
    {
        if (target == null)
        {
            return;
        }

        transform.LookAt(target.position);
    }
}
```

Cách sử dụng:

1. Tạo file `LookAtTarget.cs` và gắn script lên một GameObject cần xoay nhìn mục tiêu, chẳng hạn camera thử nghiệm.
2. Trong Inspector, kéo **Transform hoặc GameObject cụ thể** từ Hierarchy vào field `Target`.
3. Chạy Play. Đổi tên target từ `Player` thành `Hero` hoặc chuyển nó sang parent khác, giữ nguyên instance: field `Target` vẫn tham chiếu tới đối tượng đó.
4. Thử xóa target rồi kiểm tra: field có thể mất tham chiếu, script sẽ không truy cập target vì đã kiểm tra `null`.

Điều quan trọng là **dùng kiểu `Transform` thay vì chuỗi `"Player"`**. Unity có cơ chế lưu reference trực tiếp trong scene/prefab. `[SerializeField] private` giúp field vẫn cấu hình được ở Inspector nhưng không phơi ra cho script khác tùy tiện sửa.

Một field serialize phù hợp thường tốt hơn việc biến field thành `public` chỉ để nó xuất hiện trong Inspector. Nếu script khác cần thay target lúc chạy, cung cấp phương thức có kiểm soát như `SetTarget(Transform value)`.

### 4.2. Lấy component cùng GameObject bằng `GetComponent<T>()`

Khi script cần một component cùng nằm trên **chính GameObject của nó**, không cần kéo reference hoặc tìm bằng tên:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public class RigidbodyReferenceExample : MonoBehaviour
{
    private Rigidbody body;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
    }

    private void FixedUpdate()
    {
        // Sử dụng body để làm việc với vật lý khi cần.
    }
}
```

`GetComponent<Rigidbody>()` tìm component thuộc kiểu cần thiết trên GameObject hiện tại. `[RequireComponent]` hỗ trợ bổ sung component khi script được thêm vào GameObject; không thay cho việc kiểm tra cấu hình physics phù hợp. Cache `body` trong `Awake` giúp không phải lặp lại truy vấn cùng component ở mọi bước vật lý.

Nếu component là tùy chọn, `TryGetComponent` cho phép kiểm tra rõ kết quả:

```csharp
if (TryGetComponent<Collider>(out Collider hitbox))
{
    Debug.Log($"Đã tìm thấy collider: {hitbox.GetType().Name}");
}
```

Đây là đoạn sử dụng **bên trong một phương thức của MonoBehaviour**. Nếu một GameObject có nhiều component cùng kiểu, `GetComponent<T>` trả về một component phù hợp; khi vai trò quan trọng, hãy làm rõ đối tượng/kiểu cần nhận hoặc gán reference chính xác.

### 4.3. Tìm theo loại trong con hoặc cha, khi cấu trúc cho phép

Trong prefab có cấu trúc riêng, đôi khi bạn cần lấy một component ở phần con:

```csharp
private AudioSource soundEmitter;

private void Awake()
{
    soundEmitter = GetComponentInChildren<AudioSource>(true);

    if (soundEmitter == null)
    {
        Debug.LogWarning("Prefab chưa có AudioSource.", this);
    }
}
```

`GetComponentInChildren<T>(true)` có thể bao gồm các GameObject con không active trong quá trình tìm; nó cũng xét component phù hợp trên object gọi. Đây là lựa chọn hợp lý khi **hợp đồng prefab đảm bảo chỉ có một `AudioSource` phù hợp**, hoặc bạn chấp nhận component đầu tiên được trả về.

Nếu prefab có **hai AudioSource** với ý nghĩa khác nhau (nhạc nền và âm thanh bước chân), việc chỉ gọi `GetComponentInChildren<AudioSource>()` vẫn có thể chọn sai. Khi đó hãy dùng hai field:

```csharp
[SerializeField] private AudioSource footstepAudio;
[SerializeField] private AudioSource voiceAudio;
```

Tương tự, `GetComponentInParent<T>()` dựa vào tổ chức parent, nên có thể đổi kết quả khi prefab được reparent hoặc có thêm component cùng kiểu ở cấp cha khác. Nó thích hợp với **hợp đồng cấu trúc có chủ đích**, ví dụ một Collider con tìm component điều khiển trên root, nhưng cần kiểm tra sau khi thay thiết kế prefab.

### 4.4. So sánh các cách kết nối

| Nhu cầu | Cách ưu tiên | Cảnh báo |
| --- | --- | --- |
| Camera có target cố định trong cùng scene | `[SerializeField] Transform target` | Cần kéo đúng object vào Inspector, kiểm tra `null`. |
| Script cần Rigidbody trên chính GameObject | `GetComponent<Rigidbody>()` trong `Awake` | Không có component sẽ trả `null`; cân nhắc `RequireComponent`. |
| Script cần một component duy nhất trên child của prefab | `GetComponentInChildren<T>()` khi cấu trúc được đảm bảo | Không nên giả định component nào sẽ được chọn nếu có nhiều kết quả. |
| Trigger biết object nào vừa đi vào | Dùng `Collider other` được Unity gửi tới; `CompareTag`/`TryGetComponent` | Không cần tìm đối tượng khác trên toàn scene. |
| Hệ thống spawn đối tượng mới | Lưu kết quả `Instantiate` rồi truyền reference | Mỗi clone là instance riêng; không đoán bằng tên. |
| Script cần kết nối nhiều đối tượng tùy chỉnh | Field serialize hoặc phương thức khởi tạo/đăng ký | Kiểm tra số lượng, thứ tự và từng reference. |
| Chuyển scene hoặc tạo object theo thời gian | Truyền reference khi scene/object sẵn sàng; hoặc registry/service rõ ràng | Phải xử lý vòng đời và đăng ký/hủy đăng ký. |
| Một công cụ editor tạm thời cần tra cứu theo tên | Có thể dùng tìm theo tên với kiểm tra kết quả | Không dùng kết quả mơ hồ làm phụ thuộc cốt lõi của gameplay. |

## 5. Scene, prefab và vòng đời tham chiếu

### 5.1. Tham chiếu lưu trong scene

Khi cả hai GameObject đều ở một scene, field serialize trên component trong scene có thể trỏ trực tiếp tới component ở GameObject khác trong cùng scene. Ví dụ, script camera đặt trên **Main Camera** có trường `target` trỏ đến **Player**.

Trạng thái reference được lưu cùng scene nếu bạn **lưu scene**. Khi đổi tên hoặc chuyển Player dưới parent khác, liên kết thường vẫn nguyên. Khi xóa Player hoặc thay bằng một clone mới, đó là đối tượng khác và bạn phải cập nhật reference.

### 5.2. Prefab asset và đối tượng trong scene

Một **prefab asset trong Project** là mẫu để tạo instance. Khi cấu hình prefab asset, không nên dựa vào việc kéo một GameObject chỉ tồn tại trong một scene vào field của prefab asset. Reference tới scene object thường **không thể lưu bền vững trên prefab asset**, vì asset phải có thể dùng ở nhiều scene.

Phân biệt ba trường hợp:

- **Reference bên trong prefab:** một component trên root có thể trỏ tới Transform/component con cùng prefab. Quan hệ này đi cùng từng instance khi clone.
- **Reference trên prefab instance trong scene:** bạn có thể đặt override trên instance để trỏ tới object khác của **scene đang mở**, rồi lưu scene. Tính phù hợp tùy vòng đời và cách tạo instance.
- **Reference từ prefab vừa được Instantiate tới object scene/runtime:** truyền lúc chạy từ script tạo instance hoặc một hệ thống đăng ký rõ ràng. Đây là cách phù hợp khi object cần liên hệ camera, UI, game manager hay player trong scene.

Nếu sao chép một prefab từ Project thành nhiều instance, những reference nội bộ thường được remap để trỏ về các object thuộc **đúng instance**. Không nên tìm mọi child prefab theo tên rồi trông chờ chúng vẫn duy nhất trên toàn scene.

### 5.3. Cấu hình trong Inspector không thay thế được xử lý runtime

Ví dụ, một `Enemy` prefab cần biết mục tiêu Player. Trong Editor, prefab asset không nên cố giữ reference đến Player của scene A. Khi spawn enemy:

```csharp
GameObject enemyInstance = Instantiate(enemyPrefab, spawnPosition, Quaternion.identity);

// Lấy đúng component trên instance mới được tạo.
EnemyChase chase = enemyInstance.GetComponent<EnemyChase>();
chase.SetTarget(playerTransform);
```

Đây là **đoạn mã minh họa**, giả sử `enemyPrefab`, `spawnPosition`, `playerTransform` đã được cung cấp, và component `EnemyChase` có phương thức `SetTarget(Transform)`. Điểm chính là **kết quả của `Instantiate`**, không phải chuỗi tên `"Enemy(Clone)"`, định danh clone cần cấu hình.

Trong code thật, cần kiểm tra `enemyPrefab`, `chase`, `playerTransform` trước khi sử dụng. Khi tạo nhiều enemy, phải gán đúng target cho từng instance.

### 5.4. Vòng đời và thời điểm kết nối

Thời điểm tham chiếu tồn tại ảnh hưởng tới callback:

- **`Awake()`:** thích hợp cache component trên **chính GameObject** hoặc reference đã có sẵn từ scene/prefab.
- **`Start()`:** thường dùng để kiểm tra/cấu hình khi các component ban đầu đã trải qua khởi tạo của chúng; tuy vậy thứ tự `Start` giữa các object không phải hợp đồng để tìm một object được spawn sau đó.
- **Sau `Instantiate()`:** caller nhận reference tới instance vừa tạo và có thể gọi phương thức cấu hình của nó.
- **`OnEnable()/OnDisable()`:** thích hợp đăng ký/hủy đăng ký sự kiện ở hệ thống có vòng đời rõ ràng.
- **`OnDestroy()`:** dọn dẹp đăng ký hoặc tài nguyên theo trách nhiệm của component, lưu ý object đã bị hủy có thể không sử dụng được nữa.

**Một điểm quan trọng:** Unity có thể gọi `Awake` và `OnEnable` của đối tượng được Instantiate trong quá trình tạo instance, **trước khi dòng `Instantiate` trả về**. Vì vậy, nếu component phải có target runtime mới chạy được, không nên dùng target đó ngay trong `Awake` rồi kỳ vọng spawner đã kịp gọi `SetTarget`. Hãy thiết kế bước khởi tạo có kiểm soát và sử dụng target sau khi đã gán.

## 6. Thực hành hoàn chỉnh: Camera theo dõi object được spawn

Bài thực hành này dùng hai script độc lập:

1. **`FollowTarget.cs`** đặt trên Main Camera; không biết target tên gì hoặc nằm dưới parent nào.
2. **`TargetSpawner.cs`** đặt trên một GameObject của scene; giữ reference tới **prefab asset**, **điểm spawn** và **component camera**, tạo instance rồi giao trực tiếp `Transform` của instance cho camera.

Sau đó bạn sẽ đổi tên, thêm parent và thay prefab để kiểm tra tính bền vững của cách kết nối.

### 6.1. Cấu hình scene

Tạo scene 3D mới, lưu `Assets/Scenes/ReferenceDemo.unity`. Trong Hierarchy:

```text
ReferenceDemo
├── Environment
│   └── Ground
├── Spawning
│   ├── SpawnPoint
│   └── TargetSpawner
└── Main Camera
```

Cách dựng:

1. Tạo **3D Object → Plane** và đổi tên `Ground`; đặt vị trí `(0, 0, 0)`.
2. Tạo **3D Object → Cube** đặt tên `RunnerTemplate`, Position `(0, 0.5, 0)`; kéo nó vào `Assets/Prefabs` để tạo **prefab asset**. Sau khi prefab được tạo, có thể xóa instance Cube mẫu khỏi scene để camera chỉ theo instance do spawner tạo.
3. Tạo Empty GameObject `Spawning`; tạo child `SpawnPoint` với Position `(0, 0.5, 0)` và child `TargetSpawner`.
4. Giữ **Main Camera** trong scene; đảm bảo nó nhìn thấy khu vực xung quanh điểm spawn và scene có ánh sáng.
5. Tạo thư mục `Assets/Scripts` và hai file tương ứng với hai script dưới đây.

Tên `Spawning`, `SpawnPoint` và `RunnerTemplate` chỉ giúp quan sát scene. **Script sẽ không chứa bất kỳ chuỗi đường dẫn nào đến những tên này.**

### 6.2. Script thứ nhất: `FollowTarget.cs`

```csharp
using UnityEngine;

public class FollowTarget : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 offset = new Vector3(0f, 4f, -7f);
    [SerializeField, Min(0f)] private float followSpeed = 8f;

    // Có thể gán từ Inspector (target có sẵn)
    // hoặc từ hệ thống spawn (target tạo lúc chạy).
    public void SetTarget(Transform newTarget)
    {
        target = newTarget;
    }

    private void LateUpdate()
    {
        // Unity coi object đã bị Destroy là null khi so sánh.
        if (target == null)
        {
            return;
        }

        Vector3 desiredPosition = target.position + offset;

        float blend = 1f - Mathf.Exp(
            -followSpeed * Time.deltaTime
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

Đặc điểm:

- `target` là **tham chiếu `Transform`**, không phải tên GameObject hay Hierarchy path.
- `SetTarget` cho phép code khác gán **instance vừa được spawn**.
- `LateUpdate` thường phù hợp cho camera follow khi cần đọc vị trí target sau các cập nhật theo frame. Nếu target di chuyển bằng Rigidbody, có thể cần thêm Rigidbody Interpolation hoặc chiến lược camera tương ứng.
- `target == null` bảo vệ trường hợp chưa gán hoặc object đã bị Destroy. Nó không tự sinh lại target mới; việc nối lại target thuộc trách nhiệm hệ thống spawn/gameplay.
- `followSpeed` điều khiển độ phản hồi của camera; khi đặt 0, vị trí camera sẽ không dịch chuyển bằng đoạn `Lerp` này.

Lưu file tên **`FollowTarget.cs`** và gắn lên **Main Camera**.

### 6.3. Script thứ hai: `TargetSpawner.cs`

```csharp
using UnityEngine;

public class TargetSpawner : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private GameObject targetPrefab;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private FollowTarget followCamera;

    private GameObject spawnedTarget;

    private void Start()
    {
        if (targetPrefab == null || spawnPoint == null || followCamera == null)
        {
            Debug.LogError(
                "Thiếu prefab, spawn point hoặc camera trong Inspector.",
                this
            );
            enabled = false;
            return;
        }

        spawnedTarget = Instantiate(
            targetPrefab,
            spawnPoint.position,
            spawnPoint.rotation
        );

        // Truyền chính instance mà Instantiate vừa trả về.
        followCamera.SetTarget(spawnedTarget.transform);
    }
}
```

Đặc điểm:

- `targetPrefab` trỏ tới **prefab asset** từ cửa sổ Project, không trỏ tới instance được đoán bằng tên.
- `spawnPoint` trỏ tới **Transform cụ thể** của scene. Nếu đổi tên `SpawnPoint` thành `EntryA`, reference vẫn trỏ tới đúng đối tượng.
- `followCamera` trỏ tới component **FollowTarget** của Main Camera; nó không cần tìm `"Main Camera"`.
- `Instantiate` trả về đúng `GameObject` vừa sinh; lấy `spawnedTarget.transform` rồi truyền qua `SetTarget` là một cách kết nối rõ ràng.
- Ba dependency được kiểm tra trước khi dùng. Nếu thiếu, script in lỗi có đối tượng nguồn, rồi tắt component để tránh lỗi phát sinh tiếp.

**Về thứ tự:** trong ví dụ này, camera chỉ sử dụng target tại `LateUpdate`; spawner gán target trong `Start`. Nếu bạn mở rộng prefab có script tự chạy logic trong `Awake` cần đến những reference runtime khác, cần thêm bước khởi tạo rõ ràng thay vì giả định chúng được truyền xong trước `Awake`.

### 6.4. Nối reference trong Inspector

1. Gắn `TargetSpawner.cs` lên GameObject **TargetSpawner** của scene.
2. Kéo prefab `RunnerTemplate` từ **Project** vào field **Target Prefab**.
3. Kéo object **SpawnPoint** từ **Hierarchy** vào field **Spawn Point**.
4. Kéo **Main Camera** (đã có component FollowTarget) từ Hierarchy vào field **Follow Camera**. Unity sẽ lấy component tương thích.
5. Đảm bảo không còn lỗi biên dịch trong **Console**, sau đó **lưu scene** và nhấn **Play**.

Kết quả mong đợi: một clone prefab xuất hiện ở vị trí của SpawnPoint; camera nhận đúng Transform của clone. Trong ví dụ clone đứng yên, camera sẽ dịch tới vị trí tương ứng offset rồi hướng về nó.

Để thấy camera theo mục tiêu chuyển động, có thể thêm một script độc lập sau vào **root của prefab**:

```csharp
using UnityEngine;

public class SimpleMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 1.5f;

    private void Update()
    {
        transform.position += Vector3.right * (speed * Time.deltaTime);
    }
}
```

Tạo file **`SimpleMover.cs`** rồi thêm component này vào prefab asset/Prefab Mode. Không gắn Rigidbody động cho prefab trong thí nghiệm này; chuyển động trực tiếp bằng Transform chỉ dùng để minh họa camera và reference. Play lại, clone di chuyển theo trục X và camera theo clone.

### 6.5. Thử thay đổi Hierarchy mà không sửa code

**Thử nghiệm A — Đổi tên:** đổi tên `SpawnPoint` thành `StartLocation`, `TargetSpawner` thành `SpawnController`, đổi tên prefab `RunnerTemplate` thành `MovingCube`. Lưu và chạy lại. Vì các field trỏ tới instance/asset cụ thể, việc đổi tên thông thường không yêu cầu sửa chuỗi trong hai script.

**Thử nghiệm B — Thêm cấp cha:** tạo Empty GameObject `RuntimeSystems` rồi chuyển `Spawning` vào bên trong. Nếu cần giữ vị trí world của SpawnPoint, kiểm tra Transform sau khi reparent. Tham chiếu trong `TargetSpawner` vẫn hướng tới Transform SpawnPoint như trước.

**Thử nghiệm C — Nhiều prefab cùng tên:** tạo thêm một bản sao của prefab Cube trong scene nhưng không gán nó làm `Target Prefab` hoặc mục tiêu camera. Khi chạy, camera vẫn theo **instance do TargetSpawner sinh ra**, không tự chọn một Cube theo tên.

**Thử nghiệm D — Reference thiếu:** xóa reference trong field **Spawn Point** ở Inspector (không cần xóa GameObject). Nhấn Play; Console phải có thông báo lỗi, script không cố truy cập `spawnPoint.position`. Sau đó gán lại reference.

**Thử nghiệm E — Thay instance:** dừng Play và thay prefab asset trong **Target Prefab** bằng một prefab khác có hình dạng dễ phân biệt. Khi chạy, camera theo instance mới được `Instantiate` tạo ra; không cần biết tên prefab mới. Nếu prefab có logic riêng, kiểm tra component, vật liệu và các dependency của prefab ấy.

> Lưu ý: đổi tên, xóa, sửa parenting và thay đổi Inspector **trong Play Mode** thường không được giữ nguyên khi tắt Play. Hãy thực hiện các chỉnh sửa cần lưu ở Edit Mode.

## 7. Khi nào nên dùng tìm kiếm runtime hoặc cơ chế đăng ký?

Không phải mọi dependency đều có thể kéo sẵn trong Inspector. Trong game lớn có nhiều scene, nhân vật được tạo bởi mạng, enemy spawn theo wave hoặc HUD phải theo dõi một entity được thay thế, bạn cần một **cách cung cấp reference theo vòng đời**.

### 7.1. Truyền tham chiếu từ nơi biết chắc đối tượng

Khi hệ thống spawn nắm kết quả `Instantiate`, chính nó là nơi có thông tin chính xác nhất về instance mới. Hãy dùng tham chiếu đó để:

- cấu hình component trên instance;
- đăng ký instance với một manager;
- thông báo UI/camera bằng sự kiện;
- bỏ đăng ký khi instance bị hủy.

Cách này không cần quét toàn bộ scene tìm tên `"Enemy(Clone)"` hoặc đoán rằng object mới nhất nằm cuối Hierarchy.

### 7.2. Đăng ký qua sự kiện hoặc registry có trách nhiệm rõ

Một game có thể có dịch vụ “Player hiện tại” để hệ thống camera/HUD lấy reference hoặc đăng ký khi player spawn/despawn. Khi áp dụng, cần định nghĩa rõ:

- **Ai có quyền đăng ký hoặc thay player hiện tại?**
- **Có thể tồn tại nhiều player không?** Nếu có, camera nào theo player nào?
- **Khi player bị Destroy hoặc đổi scene, ai xóa/cập nhật reference?**
- **Khi listener bị disable/destroy, ai hủy đăng ký sự kiện?**

Một registry hoặc event có thể giúp giảm phụ thuộc giữa hệ thống, nhưng không tự giải quyết sai thiết kế ownership. Tránh biến mọi reference thành biến `static` global chỉ để “dễ lấy”; cách đó có thể gây trạng thái cũ qua scene, xung đột giữa nhiều player và khiến test khó cô lập.

### 7.3. Nếu buộc phải tìm ở runtime

Đôi khi cần một phép tìm runtime, ví dụ công cụ debug, migration dữ liệu hoặc fallback tạm thời. Khi ấy:

1. **Giới hạn phạm vi** càng nhỏ càng tốt (component cùng GameObject, một parent/prefab, hay scene đã xác định).
2. **Tìm theo kiểu/component hoặc vai trò** khi có hợp đồng rõ; tránh phụ thuộc tên tự do.
3. **Kiểm tra 0 hoặc nhiều kết quả**; không mặc định duy nhất.
4. **Cache kết quả** nếu đối tượng có vòng đời ổn định; tránh tìm lặp lại mỗi frame.
5. **Ghi lỗi nêu rõ dependency nào bị thiếu**, giúp người khác cấu hình scene/prefab.
6. Với đối tượng có thể bị hủy/thay thế, có cơ chế **cập nhật hoặc bỏ tham chiếu** thay vì giữ mãi reference đã cũ.

Tên API tìm kiếm toàn cảnh theo type có thể thay đổi giữa các phiên bản Unity (ví dụ các biến thể `FindObjectOfType`/`FindAnyObjectByType`/`FindObjectsByType`). Hãy dùng API phù hợp phiên bản Editor của dự án; lựa chọn API mới không loại bỏ vấn đề **mơ hồ khi có nhiều object**, **thời điểm object xuất hiện** hoặc **chi phí quét scene**.

## 8. Kiểm tra mất reference và vòng đời đối tượng

### 8.1. Reference chưa gán, Missing và đối tượng đã bị Destroy

Ba tình huống cần phân biệt:

| Trạng thái | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **Chưa gán** | Field reference hiện `None` trong Inspector hoặc `null` khi đọc. | Gán dependency hoặc có quy trình khởi tạo ở runtime. |
| **Reference đã mất** | Inspector có thể hiển thị `Missing` sau khi object/component nguồn bị xóa. | Xác định đối tượng/component mới đúng vai trò rồi gán lại; kiểm tra prefab/scene override. |
| **Reference tới object runtime đã Destroy** | Unity object đã bị hủy; so sánh `== null` với kiểu Unity Object thường trả đúng. | Ngừng sử dụng reference cũ; nhận target mới hoặc rời trạng thái phụ thuộc target. |

Trong Unity, kiểu kế thừa `UnityEngine.Object` có phép so sánh `== null` đặc biệt để phản ánh native object đã bị hủy. Không suy rộng rằng mọi tham chiếu C# sẽ có cùng hành vi, và tránh thao tác lên object sau khi đã Destroy.

Ví dụ guard:

```csharp
private void LateUpdate()
{
    if (target == null)
    {
        return;
    }

    // Chỉ sử dụng target khi Unity vẫn xem reference là hợp lệ.
    Vector3 currentPosition = target.position;
}
```

Đoạn trên là một phần phương thức trong script có field `Transform target`. Nếu camera phải chuyển sang mục tiêu khác sau khi target bị Destroy, một cơ chế spawn/registry/event sẽ cung cấp reference thay thế; `null` guard chỉ ngăn exception.

### 8.2. Tránh đặt quá nhiều trách nhiệm lên hierarchy

Một prefab Player có thể thay hình ảnh, thay animation rig, tạo thêm VFX object hoặc thay vị trí socket. Nếu mọi hệ thống bên ngoài đều biết đường dẫn sâu như `"Player/Graphics/Armature/Spine/Hand"`, thay đổi asset rất tốn công.

Cách tổ chức tốt hơn:

- Script **PlayerWeapon** nằm trên Player hoặc một component chủ sở hữu phù hợp.
- Field `[SerializeField] Transform muzzle` trên PlayerWeapon trỏ trực tiếp tới socket đúng trong prefab.
- Hệ thống khác gọi phương thức `Fire()` hoặc đọc một interface/component được công khai có kiểm soát, thay vì tự lần đường dẫn con của Player để tìm socket.
- Khi thay model hoặc rig, người phụ trách prefab cập nhật **một reference nội bộ**, các caller giữ nguyên hợp đồng `Fire()`.

Ví dụ:

```csharp
using UnityEngine;

public class WeaponSocket : MonoBehaviour
{
    [SerializeField] private Transform muzzle;

    public Vector3 GetMuzzlePosition()
    {
        if (muzzle == null)
        {
            Debug.LogError("Chưa gán muzzle cho WeaponSocket.", this);
            return transform.position;
        }

        return muzzle.position;
    }
}
```

Lưu thành **`WeaponSocket.cs`**, gắn vào root hoặc một node sở hữu socket của prefab; gán field `Muzzle` trong Prefab Mode. Những script khác chỉ cần reference tới component `WeaponSocket` rồi gọi `GetMuzzlePosition()`. Đoạn mã này trả về vị trí GameObject sở hữu component khi thiếu socket để tránh exception; với gameplay thực tế, bạn có thể chọn bỏ hành động và báo lỗi thay vì dùng vị trí dự phòng.

## 9. Bài tập vận dụng

### Bài 1 — Nhận diện điểm dễ vỡ

Xem đoạn code:

```csharp
private void Start()
{
    cameraTransform = GameObject.Find("Main Camera").transform;
    muzzle = transform.Find("Body/Arm/Gun/Muzzle");
}

private void Update()
{
    if (Input.GetKeyDown(KeyCode.Space))
    {
        transform.GetChild(0).gameObject.SetActive(false);
    }
}
```

Giả sử `cameraTransform` và `muzzle` là các field của script. Hãy xác định ít nhất **bốn** điểm yếu nếu tên/Hierarchy thay đổi hoặc object chưa tồn tại. Đề xuất cách thay thế để tránh phụ thuộc vào tên và chỉ số.

### Bài 2 — Bảo toàn kết nối khi đổi parent

Scene có `Player` trỏ field `cameraTarget` tới Transform của `Main Camera` (hoặc chiều ngược lại). Bạn chuyển target sang parent mới bằng `SetParent(newParent, true)`. Hãy giải thích:

- Field reference có phải tự động trỏ sang object khác không?
- Vị trí `localPosition` và `position` có ý nghĩa gì sau khi đổi parent?
- Trường hợp nào chức năng camera vẫn có thể thay đổi dù reference không mất?

### Bài 3 — Prefab được spawn

Một prefab `Enemy` có script `EnemyChase` cần Player nhưng Enemy được tạo khi người chơi đi vào vùng. Hãy nêu từng bước để:

1. lấy đúng Enemy instance vừa tạo;
2. lấy component `EnemyChase` trên instance;
3. truyền Player Transform cho component;
4. kiểm tra reference cần thiết trước khi dùng.

### Bài 4 — Test ví dụ chính

Với scene `ReferenceDemo` đã tạo:

1. đổi tên `SpawnPoint` và đưa cả `Spawning` vào parent mới;
2. thêm một prefab Cube khác có tên giống prefab target;
3. xóa reference tới Main Camera trong `Follow Camera`;
4. thử chạy lại từng trường hợp, ghi điều quan sát ở Game view và Console.

Giải thích vì sao các thay đổi ở bước 1–2 không làm mất target đúng, còn bước 3 được script báo lỗi.

### Gợi ý tự đối chiếu

**Bài 1:** `GameObject.Find("Main Camera")` phụ thuộc tên, có thể trả `null` và chuỗi `.transform` sẽ lỗi; `transform.Find("Body/Arm/Gun/Muzzle")` phụ thuộc toàn bộ các node; `GetChild(0)` phụ thuộc thứ tự con và có thể lấy nhầm; tìm kiếm chỉ chạy ở `Start` nên không cập nhật nếu object được spawn sau đó. Nên dùng field serialize kiểu `Transform`/`Camera`, gán socket trực tiếp trong prefab và/hoặc truyền instance ở runtime; kiểm tra `null` trước khi dùng.

**Bài 2:** reference vẫn trỏ cùng Transform nếu object không bị thay thế; `localPosition` phụ thuộc parent mới, còn `position` biểu diễn tọa độ world; camera có thể cho kết quả khác do scale/rotation/animation hoặc logic di chuyển của parent mới, ngay cả khi reference giữ nguyên.

**Bài 3:** sử dụng `EnemyChase chase = spawnedEnemy.GetComponent<EnemyChase>();` sau khi `Instantiate` trả về; kiểm tra `chase` và `playerTransform`; sau đó gọi `chase.SetTarget(playerTransform);`. Phương thức và field phải tồn tại trong lớp `EnemyChase`, và logic sử dụng target cần đợi giai đoạn đã được cấu hình.

**Bài 4:** reference serialize được gán qua Inspector không dựa vào tên nên không tự mất sau rename/reparent; một clone cùng tên khác không thay kết quả `Instantiate`. Khi bỏ field `Follow Camera`, `TargetSpawner` ghi lỗi và không tiếp tục spawn theo mã hiện tại. Gán lại component đúng trên Main Camera để khôi phục chức năng.

## 10. Checklist khi làm việc nhóm với Hierarchy và prefab

- [ ] Mỗi script nêu rõ dependency bằng **kiểu component hoặc Transform**, có tên field thể hiện vai trò.
- [ ] Các dependency có thể kéo sẵn đã được nối trong **Inspector**; không dựa vào chuỗi tên/đường dẫn hard-code.
- [ ] Tham chiếu tới component cùng object được lấy bằng `GetComponent<T>()` và cache khi hợp lý.
- [ ] Khi tìm trong con/cha theo kiểu, prefab có quy ước rõ ràng để không chọn nhầm giữa nhiều component phù hợp.
- [ ] Khi spawn, code sử dụng **reference từ `Instantiate`** và truyền vào nơi cần dùng.
- [ ] Prefab asset không dựa vào reference scene không thể lưu bền vững; scene instance và cấu hình runtime có trách nhiệm rõ.
- [ ] Khi target bị hủy, đổi scene hoặc được thay bằng instance khác, có cơ chế bỏ/nối lại reference.
- [ ] Tránh tìm toàn cảnh trong `Update` và tránh dùng chỉ số `GetChild(0)` để biểu diễn một vai trò cố định.
- [ ] Sau khi rename/reparent, thử Play và kiểm tra **Inspector, Console, Scene và Game view**.
- [ ] Khi dùng Git/version control, giữ asset cùng `.meta` để tránh làm mất liên kết serialization.

**Kết quả mong đợi:** bạn có thể đổi tên, sắp xếp lại Hierarchy, thay prefab và tạo thêm instance mà logic camera/gameplay vẫn nhận đúng đối tượng. Tham chiếu trực tiếp, hợp đồng component và cơ chế truyền reference khi spawn giúp scene dễ bảo trì hơn, đồng thời làm nền tảng chắc chắn cho tổ chức GameObject/prefab, hành vi C#, hệ thống vật lý, UI, âm thanh và kiểm tra hiệu năng khi phát triển game Unity.
