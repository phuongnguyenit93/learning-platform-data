# Ghép CharacterController với Cinemachine để camera bám đúng nhân vật sau khi hồi sinh

Trong game Unity góc nhìn thứ ba, nhân vật di chuyển bằng `CharacterController` và camera bám bằng Cinemachine. Người chơi rơi xuống vực, hệ thống hủy GameObject cũ rồi tạo lại Player prefab ở checkpoint. Nhân vật mới chạy, nhảy bình thường nhưng camera vẫn nhìn chỗ chết, đứng yên hoặc tiếp tục giữ `Follow` của Transform đã bị Destroy. Một cách vá nhanh là gọi `FindGameObjectWithTag("Player")` mỗi frame; cách ấy dễ chọn sai object khi prefab cũ chưa dọn xong, đổi scene hoặc có nhiều người chơi.

Bài thuộc chương **Mẫu gameplay Unity** của module **GAME_UNITY**: phát triển, đóng gói và phát hành game Unity, tổ chức scene, GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **quản lý vòng đời Player, CharacterController, camera target và Cinemachine** để sau khi hồi sinh camera luôn theo đúng nhân vật được điều khiển, không phải chỉ chỉnh damping trong Inspector.

Thiết kế sẽ đi theo một luồng: **Gameplay quyết định hồi sinh → gỡ đăng ký nhân vật cũ → chuẩn bị Player mới/đặt checkpoint → đặt lại vận tốc CharacterController → đăng ký camera anchors mới → Camera Director gán target cho Cinemachine**.

> **Giới hạn phiên bản:** Cinemachine 2.x thường dùng `CinemachineVirtualCamera` trong namespace `Cinemachine`; Cinemachine 3.x dùng `CinemachineCamera` trong `Unity.Cinemachine`. Body/aim components, tên API và inspector khác theo package. Mã mẫu tách logic chung khỏi **adapter theo version**; chỉ biên dịch adapter phù hợp Cinemachine đang cài và đối chiếu tài liệu đúng phiên bản trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích trách nhiệm của `CharacterController`, player root, camera anchor, Cinemachine camera và `CinemachineBrain`.
2. Tạo **Player prefab với FollowAnchor và LookAtAnchor** ổn định qua animation.
3. Phân biệt **hồi sinh cùng instance bằng teleport** với **hủy rồi tạo Player instance mới**.
4. Đặt lại velocity, gravity, input buffer và trạng thái jump/dash khi hồi sinh.
5. Ngắt liên kết với object cũ và **gán lại Follow/LookAt** cho đúng object mới.
6. Dùng sự kiện spawn/despawn thay vì tìm Player bằng tag mỗi frame.
7. Tránh camera jitter do thứ tự update, Cinemachine damping và teleport.
8. Xử lý scene reload, object pool, async spawning, multiple local players và Netcode.
9. Viết test tự động cho camera target và kiểm tra thủ công trên Player build.
10. Xác định khi nào cần reset camera history và khi nào nên blend/cut có chủ ý.

## 2. Sơ đồ trách nhiệm và vòng đời

| Thành phần | Chủ sở hữu | Công việc |
| --- | --- | --- |
| **Player prefab instance** | Gameplay/Session | Nhân vật hiện diện trong màn |
| **CharacterController** | Player instance | Va chạm capsule, Move/SimpleMove |
| **PlayerMotor** | Player instance | Movement state, gravity, jump, teleport |
| **FollowAnchor / LookAtAnchor** | Player instance | Transform camera theo dõi và ngắm |
| **LocalPlayerRegistry** | Session/Bootstrap | Công bố **Player cục bộ đang điều khiển** |
| **CameraDirector** | Camera rig | Nghe event đổi Player và cập nhật camera |
| **Cinemachine camera** | Camera rig | Tính vị trí/aim với damping/collision |
| **Main Camera + CinemachineBrain** | Local viewport | Áp góc nhìn của virtual camera đang active |
| **RespawnCoordinator** | Gameplay/Server nếu multiplayer | Chọn checkpoint, tạo/đặt Player và đăng ký |

~~~mermaid
flowchart TD
    A[Death / Fall / Restart] --> B[RespawnCoordinator]
    B --> C[Clear old player reference]
    C --> D[Disable/remove old instance]
    D --> E[Instantiate or reuse Player prefab]
    E --> F[Reset CharacterController + PlayerMotor]
    F --> G[Register new PlayerCameraTarget]
    G --> H[LocalPlayerRegistry Changed event]
    H --> I[CameraDirector]
    I --> J[Cinemachine Follow and LookAt]
    J --> K[Main Camera + CinemachineBrain]
~~~

**Không để Camera tự đoán nhân vật hiện tại.** Chính gameplay/session là nơi biết player nào đang sống và được điều khiển; Cinemachine chỉ được cung cấp đúng Transform target.

## 3. Player root và camera anchors

Tổ chức một prefab đơn giản:

~~~text
PlayerRoot                         CharacterController, PlayerMotor
├── ModelPivot                     Mesh/Animator, có thể xoay riêng
├── FollowAnchor                   Empty Transform khoảng ngang vai
└── LookAtAnchor                   Empty Transform ngang đầu/ngực

CameraRig                          Owner trong scene/bootstrap
├── Main Camera                    Camera + CinemachineBrain
└── Cinemachine Camera             Follow / LookAt được gán runtime
~~~

### Chọn điểm theo dõi

- **Follow PlayerRoot:** nhanh cho demo nhưng root nằm gần chân; cần offset hợp lý.
- **Follow FollowAnchor:** dễ điều chỉnh cao độ và ổn định khỏi chuyển động của Animator.
- **Follow bone đầu hoặc ModelPivot:** có thể rung theo animation đi/chạy/đánh.
- **Follow camera đang render:** gây vòng phụ thuộc, không phải mục tiêu gameplay.
- **Follow asset prefab hoặc object cũ:** sai instance sau respawn.

### LookAt khác Follow

`Follow` là mục tiêu định vị, `LookAt` là mục tiêu hướng nhìn nếu camera behavior hỗ trợ. Third-person camera có điều khiển yaw/pitch hoặc tracking pivot riêng nên cần quyết định **body/aim thực sự đọc biến nào**. Không cần ép LookAt vào mọi rig khi không dùng; nhưng khi có, phải gán target mới cùng lúc.

### Lỗi setup dễ bỏ qua

- Anchor là child của **ModelPivot bị Animator dịch chuyển**, dẫn đến head bob ngoài ý muốn.
- Cinemachine camera có Follow đúng nhưng **virtual camera khác đang live với priority cao hơn**.
- Hai `CinemachineBrain` cùng tác động lên một Unity Camera.
- Một `LateUpdate` khác ghi transform của Main Camera sau khi Cinemachine cập nhật.
- Main Camera bị Destroy khi scene chuyển nhưng CameraDirector còn sống.
- Các prefab Player có Main Camera riêng → nhiều AudioListeners hoặc nhiều render cameras.

## 4. Thiết lập CharacterController và Cinemachine

### Player prefab

1. Tạo PlayerRoot có `CharacterController`.
2. Kiểm tra `Height`, `Radius`, `Center`, `Slope Limit` và `Step Offset` theo kích thước nhân vật.
3. Gắn `PlayerMotor`, `PlayerCameraTarget`.
4. Tạo hai child Transforms trống `FollowAnchor`/`LookAtAnchor`, đặt local offsets phù hợp.
5. Không đưa Main Camera vào Player prefab nếu camera sẽ được giữ xuyên respawn.
6. Đảm bảo prefab có logic state chết/hồi sinh không gọi camera binding trực tiếp.

### Camera rig

1. Gắn `CinemachineBrain` vào Main Camera.
2. Tạo một Cinemachine camera và body/aim behavior phù hợp third-person.
3. Điều chỉnh camera distance, damping, rotation control, collision avoidance và camera near clip.
4. Trong prefab/scene chính thức, để CameraDirector gán Follow/LookAt từ runtime; không lưu reference tới một Player instance trong scene test khác.
5. Kiểm tra target camera đang **live** và camera priority/blend phù hợp.
6. Một camera follow cho một local viewpoint; split-screen tạo hệ camera riêng theo local player.

### Hai phương pháp respawn

| Phương pháp | Ưu điểm | Lưu ý |
| --- | --- | --- |
| **Teleport cùng Player object** | Giữ subscriptions, references và instance | Reset motor + camera damping/warp |
| **Destroy old → Instantiate new** | Vòng đời rõ, dễ reset state | **Bắt buộc rebind Follow/LookAt** |
| **Object pool reuse** | Giảm instantiate/destruction | Clear registry khi release, rebind khi acquire |
| **Reassign control giữa characters** | Phù hợp party/spectator | Chuyển target theo ownership, không theo tag |

## 5. Nhận diện ba kiểu lỗi sau khi chết

### A. Camera còn giữ Transform bị Destroy

~~~text
Frame 120:
  Player#7 chết; Destroy(Player#7)
  Player#9 được Instantiate từ cùng prefab

Frame 121:
  Player#9 nhận input và chạy
  Cinemachine.Follow vẫn trỏ tới Player#7/FollowAnchor
  → Camera đứng yên hoặc nhìn sai vị trí
~~~

Cùng tên prefab hay tag `Player` không biến `Follow` tự động thành reference mới.

### B. Player vẫn sống nhưng được teleport xa

~~~text
Player#7 đang ở đáy vực
  ↓
Tạm disable CharacterController
  ↓
Đặt vị trí checkpoint; reset gravity/jump buffer
  ↓
Enable CharacterController
  ↓
Camera vẫn Follow Anchor#7
  ↓
Damping có thể kéo góc nhìn xuyên toàn bộ map
~~~

Khi target không đổi instance, **rebind không phải vấn đề chính**. Cần reset camera history hoặc thông báo target warp bằng API Cinemachine đúng version và chủ ý chọn cut/blend.

### C. Object pooling hoặc scene reload

~~~text
Player#7 SetActive(false) để trả pool
Player#7 SetActive(true) rồi đặt tại checkpoint
Camera vẫn Follow object pooled cũ
~~~

`OnDestroy` không chạy khi chỉ SetActive(false). Cần một contract `Release → Clear registry` và `Acquire → Register` theo pool lifecycle; không gắn điều này vào mỗi `OnDisable` nếu pause/cutscene cũng disable Player.

## 6. Cấu hình đúng thứ tự di chuyển và teleport

`CharacterController` không phải Rigidbody; vertical speed, dash vector và jump buffer phần lớn là biến của script movement. Khi đặt `transform.position` sang điểm xa, các biến đó không tự reset.

### Trình tự hồi sinh

1. Gameplay quyết định điểm spawn/checkpoint hợp lệ.
2. Dừng điều khiển Player cũ và xử lý state death.
3. Nếu tạo instance mới, **clear registry cũ** trước.
4. Nếu reuse instance, tạm disable CharacterController khi đặt vị trí xa theo policy motor.
5. Đặt root world position/rotation.
6. Reset gravity velocity, horizontal impulse, jump buffer, coyote timer, dash state.
7. Khôi phục collider/controller, Animator và gameplay state.
8. Chỉ khi anchors sẵn sàng mới **đăng ký Player mới**.
9. CameraDirector gán target rồi Cinemachine cập nhật camera.
10. Sau đó mới nhận input và cho người chơi thấy trạng thái tương tác.

### Kiểm tra spawn point

- Capsule không đè collider/wall và chân không xuyên nền.
- `CharacterController.isGrounded` phản ánh trạng thái của lần `Move` gần nhất; teleport không đảm bảo cập nhật ngay.
- Khi root xoay, kiểm tra camera-relative movement và hướng của model.
- Nếu physics query chạy ngay sau transform change, cân nhắc `Physics.SyncTransforms()` theo timing thích hợp, không gọi không cần thiết mỗi frame.
- Với mạng, server phải xác nhận vị trí hồi sinh; client camera bám theo local-owned target theo replication/prediction policy.

## 7. PlayerMotor: reset state khi hồi sinh

Đoạn script chỉ minh họa teleport/reset, không viết lại movement logic. Tích hợp với movement hiện có của dự án.

### PlayerMotor.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public sealed class PlayerMotor : MonoBehaviour
{
    [SerializeField] private CharacterController controller;

    private Vector3 horizontalImpulse;
    private float verticalSpeed;
    private float jumpBufferSeconds;
    private float coyoteSeconds;
    private bool dashing;

    private void Awake()
    {
        if (controller == null)
            controller = GetComponent<CharacterController>();
    }

    public void TeleportTo(
        Vector3 position, Quaternion rotation)
    {
        if (controller == null)
            throw new System.InvalidOperationException(
                "CharacterController is missing.");

        bool wasEnabled = controller.enabled;

        if (wasEnabled)
            controller.enabled = false;

        transform.SetPositionAndRotation(position, rotation);
        ResetMotionState();

        if (wasEnabled)
            controller.enabled = true;
    }

    public void ResetMotionState()
    {
        horizontalImpulse = Vector3.zero;
        verticalSpeed = 0f;
        jumpBufferSeconds = 0f;
        coyoteSeconds = 0f;
        dashing = false;
    }

    // Gameplay movement calls CharacterController.Move
    // ở Update theo input/gravity và policy của project.
}
~~~

**Đừng để death/respawn code tự `controller.Move` và `transform.position` liên tục trong cùng frame** rồi thắc mắc Player giật. Phân biệt update movement hằng frame và hành động teleport có chủ ý.

Khi dùng Input System, có thể tạm vô hiệu hóa action map cho movement ở trạng thái dead/respawning, reset input buffer và bật lại sau khi camera/Player đã sẵn sàng.

## 8. PlayerCameraTarget công bố hai anchors

### PlayerCameraTarget.cs

~~~csharp
using UnityEngine;

public sealed class PlayerCameraTarget : MonoBehaviour
{
    [SerializeField] private Transform followAnchor;
    [SerializeField] private Transform lookAtAnchor;

    private LocalPlayerRegistry registry;

    public Transform FollowAnchor =>
        followAnchor != null ? followAnchor : transform;

    public Transform LookAtAnchor =>
        lookAtAnchor != null ? lookAtAnchor : FollowAnchor;

    public void RegisterWith(LocalPlayerRegistry owner)
    {
        if (owner == null)
            throw new System.ArgumentNullException(nameof(owner));

        if (registry != null && registry != owner)
            registry.ClearIfCurrent(this);

        registry = owner;
        registry.Register(this);
    }

    private void OnDestroy()
    {
        if (registry != null)
            registry.ClearIfCurrent(this);

        registry = null;
    }
}
~~~

### Những lưu ý

- Anchor fallback về root giúp scene demo chạy khi quên cấu hình, nhưng sản phẩm nên có **preflight kiểm tra đủ anchors** để không âm thầm thay góc quay.
- `OnDestroy` dọn khi object bị hủy. Nếu dùng pooling, gọi `ClearIfCurrent` từ pool release; không đợi Destroy.
- Có thể ghi log warning khi anchor bị thiếu, nhưng không gọi `GameObject.Find` mỗi frame.
- Không đăng ký Player vừa instantiate **trước khi motor đã đặt vào checkpoint và reset state**.

## 9. LocalPlayerRegistry: event thay cho tìm kiếm mỗi frame

### LocalPlayerRegistry.cs

~~~csharp
using System;
using UnityEngine;

public sealed class LocalPlayerRegistry : MonoBehaviour
{
    public event Action<PlayerCameraTarget> Changed;

    public PlayerCameraTarget Current { get; private set; }

    public void Register(PlayerCameraTarget next)
    {
        if (next == null)
            throw new ArgumentNullException(nameof(next));

        if (ReferenceEquals(Current, next))
            return;

        Current = next;
        Changed?.Invoke(Current);
    }

    public void ClearIfCurrent(PlayerCameraTarget expected)
    {
        if (!ReferenceEquals(Current, expected))
            return;

        Current = null;
        Changed?.Invoke(null);
    }

    private void OnDestroy()
    {
        Current = null;
        Changed = null;
    }
}
~~~

**Vì sao dùng `ReferenceEquals` ở `ClearIfCurrent`?** Player cũ A có thể bị Destroy vào cuối frame, trong khi Player B đã đăng ký trước đó. Khi A bị cleanup, chỉ được clear nếu **đúng instance A** vẫn là current; không được xóa B.

**Ownership khác nhau theo game:** single-player có một registry; split-screen có registry per viewport; multiplayer camera chỉ theo Player có quyền điều khiển cục bộ. Registry không tự suy local ownership từ tag hoặc tên object.

## 10. CameraFollowPort: tách gameplay khỏi version Cinemachine

### CameraFollowPort.cs

~~~csharp
using UnityEngine;

public abstract class CameraFollowPort : MonoBehaviour
{
    public abstract void Bind(
        Transform follow, Transform lookAt);

    public abstract void Unbind();
}
~~~

Respawn code không biết Cinemachine 2.x hay 3.x. CameraDirector chỉ gọi `Bind`/`Unbind`. Nhờ vậy có thể đổi package hoặc làm mock test mà không sửa quy trình spawn/death.

## 11. CameraDirector tự gán lại target khi Player thay đổi

### CameraDirector.cs

~~~csharp
using UnityEngine;

public sealed class CameraDirector : MonoBehaviour
{
    [SerializeField] private LocalPlayerRegistry registry;
    [SerializeField] private CameraFollowPort followPort;

    public void Configure(
        LocalPlayerRegistry nextRegistry,
        CameraFollowPort nextPort)
    {
        if (isActiveAndEnabled && registry != null)
            registry.Changed -= OnPlayerChanged;

        registry = nextRegistry;
        followPort = nextPort;

        if (isActiveAndEnabled)
            SubscribeAndRefresh();
    }

    private void OnEnable()
    {
        SubscribeAndRefresh();
    }

    private void OnDisable()
    {
        if (registry != null)
            registry.Changed -= OnPlayerChanged;

        if (followPort != null)
            followPort.Unbind();
    }

    private void SubscribeAndRefresh()
    {
        if (registry == null || followPort == null)
            return;

        // Chống đăng ký event trùng khi Configure lại.
        registry.Changed -= OnPlayerChanged;
        registry.Changed += OnPlayerChanged;

        OnPlayerChanged(registry.Current);
    }

    private void OnPlayerChanged(PlayerCameraTarget player)
    {
        if (followPort == null)
            return;

        if (player == null)
        {
            followPort.Unbind();
            return;
        }

        followPort.Bind(
            player.FollowAnchor,
            player.LookAtAnchor);
    }
}
~~~

### Hai yêu cầu lifecycle

- **Subscribe và đọc snapshot `Current` ngay:** nếu camera rig được load sau Player, nó vẫn nhận target hiện tại. Không phải chờ lần respawn tiếp theo.
- **OnDisable huỷ event:** camera rig đã unload không còn bị gọi khi Player mới spawn. Khi dùng `DontDestroyOnLoad`, phải có cơ chế không tạo duplicate camera rigs và giữ registry đúng lifetime.

Khi `Current == null`, port được Unbind; game có thể chuyển sang menu/spectator camera hoặc cố định góc nhìn bằng policy camera modes riêng.

## 12. Adapter Cinemachine 2.x: chỉ dùng với package 2.x

Dạng camera phổ biến là `CinemachineVirtualCamera` trong namespace `Cinemachine`, được `CinemachineBrain` trên Main Camera lựa chọn.

### Cinemachine2FollowPort.cs

~~~csharp
// Chỉ compile khi project đã cài Cinemachine 2.x.
using Cinemachine;
using UnityEngine;

public sealed class Cinemachine2FollowPort : CameraFollowPort
{
    [SerializeField]
    private CinemachineVirtualCamera virtualCamera;

    public override void Bind(
        Transform follow, Transform lookAt)
    {
        if (virtualCamera == null)
            throw new System.InvalidOperationException(
                "CinemachineVirtualCamera missing.");

        virtualCamera.Follow = follow;
        virtualCamera.LookAt = lookAt;

        // Đổi instance: bỏ lịch sử damping của target cũ.
        virtualCamera.PreviousStateIsValid = false;
    }

    public override void Unbind()
    {
        if (virtualCamera == null)
            return;

        virtualCamera.Follow = null;
        virtualCamera.LookAt = null;
        virtualCamera.PreviousStateIsValid = false;
    }
}
~~~

Trong Inspector, gắn camera ảo vào `virtualCamera` và port vào `CameraDirector.followPort`. Chọn body/aim pipeline phù hợp third-person (Transposer/3rd Person Follow và composer theo package).

**Không reset `PreviousStateIsValid` ở `LateUpdate` mỗi frame.** Chỉ làm khi đổi target hoặc teleport/cut có chủ đích; nếu reset liên tục, damping không còn hiệu quả.

## 13. Adapter Cinemachine 3.x: chỉ dùng với package 3.x

Cinemachine 3.x chuyển namespace thành `Unity.Cinemachine` và dùng `CinemachineCamera`. Ví dụ dưới đây minh họa cách gán target, cần kiểm tra chính xác API theo minor version đang cài.

### Cinemachine3FollowPort.cs

~~~csharp
// Chỉ compile khi project đã cài Cinemachine 3.x.
// Không giữ adapter 2.x nếu thiếu namespace tương ứng.
using Unity.Cinemachine;
using UnityEngine;

public sealed class Cinemachine3FollowPort : CameraFollowPort
{
    [SerializeField]
    private CinemachineCamera cinemachineCamera;

    public override void Bind(
        Transform follow, Transform lookAt)
    {
        if (cinemachineCamera == null)
            throw new System.InvalidOperationException(
                "CinemachineCamera missing.");

        cinemachineCamera.Follow = follow;
        cinemachineCamera.LookAt = lookAt;
        cinemachineCamera.PreviousStateIsValid = false;
    }

    public override void Unbind()
    {
        if (cinemachineCamera == null)
            return;

        cinemachineCamera.Follow = null;
        cinemachineCamera.LookAt = null;
        cinemachineCamera.PreviousStateIsValid = false;
    }
}
~~~

### Sự khác biệt cần nhớ

| Đặc điểm | Cinemachine 2.x | Cinemachine 3.x |
| --- | --- | --- |
| Namespace | `Cinemachine` | `Unity.Cinemachine` |
| Camera component | `CinemachineVirtualCamera` | `CinemachineCamera` |
| Body/Aim pipeline | Các Cinemachine component 2.x | Behavior/inspector có thể thay đổi |
| Main Camera | CinemachineBrain | CinemachineBrain |
| Gameplay binding | `CameraFollowPort` | Giữ nguyên `CameraFollowPort` |

**Chỉ một adapter được biên dịch trong project** hoặc dùng assembly/define constraints theo phiên bản. Nếu code cho 3.x có tên property khác ở minor release thực, sửa adapter theo docs của package; **không sửa gameplay registry/respawn** để né vấn đề version.


## 14. RespawnCoordinator: tạo Player mới trước khi camera theo

Giờ nối các script với nhau. `RespawnCoordinator` là nơi chủ động điều khiển thứ tự gỡ player cũ, tạo player mới, reset motor và thông báo registry. Ví dụ dùng `Instantiate` và `Destroy`, phù hợp prototype/single-player. Nếu dự án dùng object pool, thay phần tạo/hủy bằng `Acquire/Release` có cleanup rõ.

### RespawnCoordinator.cs

~~~csharp
using UnityEngine;

public sealed class RespawnCoordinator : MonoBehaviour
{
    [SerializeField] private PlayerCameraTarget playerPrefab;
    [SerializeField] private LocalPlayerRegistry registry;
    [SerializeField] private Transform initialSpawnPoint;

    private PlayerCameraTarget currentPlayer;
    private bool respawning;

    private void Start()
    {
        if (initialSpawnPoint != null)
            RespawnAt(initialSpawnPoint);
    }

    public void RespawnAt(Transform spawnPoint)
    {
        if (respawning)
            return;

        if (playerPrefab == null ||
            registry == null ||
            spawnPoint == null)
        {
            Debug.LogError(
                "Respawn references are not assigned.", this);
            return;
        }

        respawning = true;

        try
        {
            PlayerCameraTarget old = currentPlayer;

            if (old != null)
            {
                registry.ClearIfCurrent(old);

                // Disable ngay để input, movement và render của
                // player cũ ngừng trước khi Destroy cuối frame.
                old.gameObject.SetActive(false);
                Destroy(old.gameObject);
                currentPlayer = null;
            }

            PlayerCameraTarget spawned =
                Instantiate(
                    playerPrefab,
                    spawnPoint.position,
                    spawnPoint.rotation);

            if (!spawned.TryGetComponent(
                out PlayerMotor motor))
            {
                Debug.LogError(
                    "Player prefab lacks PlayerMotor.", spawned);
                Destroy(spawned.gameObject);
                return;
            }

            // Sau khi instance có mặt, đặt lại movement
            // trước khi CameraDirector nhìn thấy target.
            motor.TeleportTo(
                spawnPoint.position,
                spawnPoint.rotation);

            currentPlayer = spawned;
            spawned.RegisterWith(registry);

            Debug.Log(
                "[RESPAWN] newPlayer=" +
                spawned.GetInstanceID(), this);
        }
        finally
        {
            respawning = false;
        }
    }

    private void OnDestroy()
    {
        if (registry != null && currentPlayer != null)
            registry.ClearIfCurrent(currentPlayer);
    }
}
~~~

### Đọc trình tự theo các sự kiện Unity

1. `Instantiate` tạo ra object có `Awake` và `OnEnable` nếu prefab active; `Start` chạy theo lịch vòng đời thông thường, nên **đừng đặt việc đăng ký camera vào Start của Player** rồi hy vọng luôn đúng thứ tự.
2. `motor.TeleportTo` chuẩn bị vị trí/hướng và reset movement.
3. `spawned.RegisterWith(registry)` phát event đúng một lần cho CameraDirector.
4. CameraDirector bind hai anchors mới và reset camera history.
5. `Destroy(old)` có thể hoàn tất cuối frame; vì trước đó đã gọi `ClearIfCurrent(old)` nên không còn target cũ.
6. Nếu `OnDestroy` của old chạy sau new registration, `ClearIfCurrent(old)` không xóa new nhờ kiểm identity.

### Giới hạn của ví dụ

- Chưa có death animation, loading, scene fade, nhân vật bất tử ngắn hạn, checkpoint persistence hoặc network authority.
- Nếu prefab thiếu `PlayerMotor`, script báo lỗi và phá object mới; hệ UX cần chuyển sang error/retry state thay vì để người chơi không có nhân vật.
- `respawning` chỉ ngăn gọi lồng trong **cùng owner synchronous**; với asynchronous spawn phải có state machine/generation token.
- Với object pool, không gọi `Destroy` mà release instance và **clear registry trước khi release**.
- Mã không đánh giá collision spawn point. Hãy chọn marker hợp lệ trước khi gọi.
- Nếu `RespawnCoordinator` bị destroy do scene unload, phải chuyển quyền sở hữu registry/CameraDirector theo scene transition policy.
- Khi Player đang được điều khiển theo Netcode, **client không tự Instantiate networked Player**; cần đi qua cơ chế spawn/ownership phía server/NetworkObject. Phần này dùng cho single-player hoặc local prototype.

## 15. Hồi sinh bằng teleport cùng Player instance

Không phải game nào cũng Destroy rồi Instantiate. Khi giữ cùng Player:

~~~text
Death → Block input → PlayerMotor.TeleportTo(checkpoint)
      → Reset combat/animation → Camera snap/warp
      → Enable input → Respawn complete
~~~

Registry vẫn giữ cùng `PlayerCameraTarget` và `CameraDirector` không nhận event Changed. Nếu không cập nhật camera history, Cinemachine có thể kéo camera một đoạn rất dài do damping.

### Thêm hàm refresh có chủ đích vào CameraDirector

Đây là phần bổ sung **vào class `CameraDirector` ở mục 11**, không phải một script mới độc lập:

~~~csharp
public void SnapToCurrent()
{
    if (registry == null)
        return;

    // Gọi Bind một lần để reset previous state theo
    // adapter hiện tại. Không gọi mỗi frame.
    OnPlayerChanged(registry.Current);
}
~~~

Sau khi `motor.TeleportTo`, gọi `cameraDirector.SnapToCurrent()` nếu thiết kế muốn **cắt camera tới vị trí checkpoint**. Với teleports rất xa, có thể sử dụng API báo warp (`OnTargetObjectWarped` của virtual camera tương ứng theo version) để Cinemachine biết vị trí target vừa dịch chuyển bao xa; lựa chọn này cần kiểm tra **API/version và behavior cụ thể** vì lịch sử damp/smoothing khác nhau. Đừng vừa rebind/reset vừa tự di chuyển Main Camera bằng Transform mỗi frame.

### Khi nào không snap?

Nếu death animation/cutscene cần camera bay chậm tới nơi hồi sinh, có thể dùng một virtual camera riêng cho cutscene và một blend có kiểm soát; lúc trả gameplay camera, bind lại target đã chuẩn bị. “Camera chạy chậm từ nơi chết đến checkpoint” chỉ hợp lệ khi đó là **thiết kế camera được phê duyệt**, không phải tác dụng phụ của damping.

## 16. Thứ tự Update, LateUpdate và CinemachineBrain

Trong mẫu đơn giản, di chuyển CharacterController thường diễn ra trong `Update` với `deltaTime`, sau đó camera nên lấy **vị trí mới nhất** trong pha cập nhật hợp lý. CinemachineBrain có các Update Method như **Late Update**, **Fixed Update** hoặc **Smart Update** tùy phiên bản/component.

| Thành phần | Vòng lặp thông dụng | Rủi ro nếu lệch |
| --- | --- | --- |
| Player input | `Update` hoặc callback Input System | Input được áp một tick trễ |
| CharacterController Move | Thường `Update` cho character input theo frame | Camera đo vị trí chưa cập nhật |
| Rigidbody simulation | `FixedUpdate` theo physics tick | Jitter nếu camera không interpolate phù hợp |
| Cinemachine tracking | Brain Update Method phù hợp movement | Nhìn giật theo tick |
| Animator root motion | Tùy update mode và root-motion integration | Anchor rung vì Animator và camera đọc khác pha |
| Camera effects/UI | Sau khi xác định camera state | Script khác ghi transform chống lại Cinemachine |

### Cách chẩn đoán jitter

1. Ghi chính xác Player root position mỗi frame/tick.
2. So chuyển động `FollowAnchor` với Player root (gizmo và giá trị local offset).
3. Kiểm tra controller được Move ở `Update` hay `FixedUpdate`, có script khác dịch chuyển root nữa không.
4. Kiểm tra CinemachineBrain update method phù hợp mover; tránh đổi ngẫu nhiên nhiều thiết lập một lúc.
5. Kiểm tra Animator root motion/camera pivot đang thay đổi cùng Transform hay không.
6. Thử tạm đặt damping nhỏ/0 trong môi trường test để phân biệt **lag do damping** và **jitter do update order**.
7. Kiểm tra camera collision/extensions đang đẩy camera ra trước vật cản, không quy mọi giật là sai Follow.
8. Dùng Profiler đo camera/movement nếu có frame spikes; không đoán performance chỉ từ hình ảnh.

**Đừng gọi `CharacterController.Move` và tự set `transform.position` như hai hệ movement cạnh tranh trong cùng frame**. Lỗi vị trí root có thể nhìn giống Cinemachine jitter, nhưng phải sửa ownership movement trước.

## 17. Camera collision, damping và góc nhìn sau respawn

Đã bind target đúng chưa chắc góc nhìn đã đẹp. Cinemachine có thể đặt camera ở vị trí bị tường che, bị va chạm với geometry hoặc rất gần nhân vật.

### Các tình huống cần xét

| Hiện tượng | Điều cần kiểm tra |
| --- | --- |
| Camera lùi xa rồi tiến lại sau respawn | Damping history chưa reset/cut chưa đúng |
| Camera chui vào tường | Camera collider/deocclusion setup, spawn area, near clip |
| Nhìn lệch mặt nhân vật | FollowAnchor/LookAtAnchor offset, root rotation/aim behavior |
| Camera đứng dưới đất | Follow là PlayerRoot ở chân hoặc anchor sai local position |
| Camera rung theo head bob | Anchor đặt dưới animated bone |
| Camera nhảy giữa hai góc | Hai virtual cameras có priority bằng/khác không chủ ý |
| Camera xoay ngược hướng khi hồi sinh | Input yaw/pitch hoặc camera pivot chưa reset theo spawn rotation |
| UI bám vị trí sai | UI dùng world-to-screen cũ hoặc camera reference cũ |

### Đánh đổi cut và blend

- **Hard cut/snap:** phù hợp khi checkpoint xa, giảm cảm giác camera đi xuyên map.
- **Blend ngắn:** phù hợp khi chuyển mục tiêu gần, ví dụ đổi character trong cùng phòng.
- **Death cinematic:** camera tạm theo ragdoll/kẻ địch rồi chuyển về Player mới theo state machine.
- **Spectator:** sau khi chết nhưng chưa respawn, camera theo spectator target, không unbind vô hướng mà không có shot dự phòng.

Điểm chung: **camera mode thuộc một hệ quản lý có chủ đích**, không bị quyết định chỉ bởi sự tồn tại của Player Transform.

## 18. Spawn timing, scene chuyển bất đồng bộ và vòng đời đăng ký

### Trường hợp Player xuất hiện trước camera

Khi scene gameplay load xong, Player có thể spawn trước khi CameraDirector active. `CameraDirector.SubscribeAndRefresh` đọc `registry.Current` ngay khi bật, nên không cần chờ event spawn thứ hai.

### Trường hợp camera xuất hiện trước Player

CameraDirector subscribe, nhận Current null và Unbind. Khi Player spawn hoàn tất, `RegisterWith` phát event và camera bind.

### Trường hợp Player cũ Destroy sau khi Player mới được tạo

`PlayerCameraTarget.OnDestroy` có thể được gọi vào cuối frame. `ClearIfCurrent(old)` chỉ xóa đúng old instance nên không can thiệp registry đang trỏ new.

### Trường hợp chuyển scene

~~~text
Bootstrap:
  LocalPlayerRegistry + CameraRig + CameraDirector
         ↓
Load scene A: Spawn PlayerA → Register
         ↓
Unload scene A: Clear PlayerA → Unbind/spectator
         ↓
Load scene B: Spawn PlayerB → Register
         ↓
CameraRig vẫn còn, Camera target là PlayerB
~~~

**Cần chọn một owner:** nếu dùng `DontDestroyOnLoad` cho CameraRig/Registry, scene mới **không được spawn thêm một CameraRig/Registry persistent thứ hai**. Có thể dùng bootstrap manager với duplicate guard và dependencies rõ. Không dùng `DontDestroyOnLoad` tùy tiện trên cả Player cũ lẫn camera rồi tạo Player khác, vì sẽ xuất hiện nhiều local players.

### Với scene unload và UI

Khi người chơi chuyển từ gameplay về menu, CameraDirector có thể chuyển sang menu virtual camera hoặc tạm unbind. HUD camera-relative/minimap cũng cần được reconfigure theo Player mới, không chỉ Cinemachine. Các subscribers khác nên dùng cùng session event để tránh stale references.

## 19. Object pooling, multiplayer, Netcode và camera ownership

### Pool

~~~text
Release Player#7:
  registry.ClearIfCurrent(Player#7)
  stop input/movement
  pool.Release(Player#7)       // có thể không Destroy

Acquire Player#7:
  set transform/checkpoint
  motor.ResetMotionState()
  reenable gameplay
  Player#7.RegisterWith(registry)
~~~

Nếu pool phát Player#7 cho một NPC hoặc remote client, local camera phải **không nhận lại target** trừ khi hệ local session cố ý chuyển quyền điều khiển.

### Netcode multiplayer

| Trường hợp | Hướng xử lý |
| --- | --- |
| Client join thấy 5 PlayerObjects | Chỉ register Player **thuộc local owner** |
| Server respawn Player qua Spawn NetworkObject mới | Đợi local object spawn/ownership hợp lệ rồi bind target |
| PlayerObject cũ despawn | Clear registry trước hoặc khi lifecycle callback hợp lệ |
| Ownership chuyển giữa players | Rebind theo ownership event, không dựa vào tag |
| Dedicated server | **Không cần tạo gameplay Main Camera/Brain** trên server |
| Spectator sau chết | Camera mode xem đồng đội thay vì trỏ object đã despawn |
| Predict/reconcile movement | Camera theo local predicted rig hoặc authoritative snapshot theo thiết kế, test jitter/rollback |
| Split-screen | Camera/registry theo local player index, tránh dùng singleton toàn game |

Trong NGO, script chỉ đăng ký camera khi player thực sự là local-owned object theo lifecycle của Netcode, ví dụ trong callback tương ứng sau khi NetworkObject đã spawn, và dọn khi despawn/đổi owner. Không dùng bản demo `RespawnCoordinator.Instantiate` trực tiếp để tạo networked Player trên mỗi client: **server/session spawning và ownership** phải quyết định đối tượng mạng.

### Đừng coi local camera là gameplay authority

Một client có thể đặt camera nhìn đâu tùy ý mà không được tự quyết định checkpoint, máu, vị trí authoritative hoặc spawn state. Server quyết định respawn; camera chỉ theo mục tiêu đã được local session xác nhận.

## 20. Test giả lập CameraFollowPort mà không cần Cinemachine package

Vì CameraDirector dùng `CameraFollowPort`, có thể test vấn đề quan trọng nhất — **rebind đúng instance** — bằng mock port trong Unity PlayMode Test. Điều này giúp cô lập lifecycle khỏi camera visuals và package version.

### RecordingCameraFollowPort.cs (test assembly)

~~~csharp
using UnityEngine;

public sealed class RecordingCameraFollowPort : CameraFollowPort
{
    public Transform BoundFollow { get; private set; }
    public Transform BoundLookAt { get; private set; }
    public int BindCount { get; private set; }
    public int UnbindCount { get; private set; }

    public override void Bind(
        Transform follow, Transform lookAt)
    {
        BoundFollow = follow;
        BoundLookAt = lookAt;
        BindCount++;
    }

    public override void Unbind()
    {
        BoundFollow = null;
        BoundLookAt = null;
        UnbindCount++;
    }
}
~~~

### CameraRespawnPlayModeTests.cs

~~~csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class CameraRespawnPlayModeTests
{
    [UnityTest]
    public IEnumerator OldPlayerDestroyed_NewTargetRemainsBound()
    {
        var sessionGo = new GameObject("Session");
        var registry =
            sessionGo.AddComponent<LocalPlayerRegistry>();

        var cameraGo = new GameObject("CameraRig");
        var port =
            cameraGo.AddComponent<RecordingCameraFollowPort>();
        var director = cameraGo.AddComponent<CameraDirector>();
        director.Configure(registry, port);

        var oldGo = new GameObject("OldPlayer");
        var oldTarget =
            oldGo.AddComponent<PlayerCameraTarget>();
        oldTarget.RegisterWith(registry);

        Assert.AreSame(oldGo.transform, port.BoundFollow);

        var newGo = new GameObject("NewPlayer");
        var newTarget =
            newGo.AddComponent<PlayerCameraTarget>();
        newTarget.RegisterWith(registry);

        Assert.AreSame(newGo.transform, port.BoundFollow);

        // Old OnDestroy phải KHÔNG xóa Current của new.
        Object.Destroy(oldGo);
        yield return null;

        Assert.AreSame(newTarget, registry.Current);
        Assert.AreSame(newGo.transform, port.BoundFollow);
        Assert.AreSame(newGo.transform, port.BoundLookAt);

        Object.Destroy(newGo);
        Object.Destroy(cameraGo);
        Object.Destroy(sessionGo);
        yield return null;
    }

    [UnityTest]
    public IEnumerator CameraEnabledLate_BindsCurrentPlayer()
    {
        var sessionGo = new GameObject("Session");
        var registry =
            sessionGo.AddComponent<LocalPlayerRegistry>();

        var playerGo = new GameObject("Player");
        var player =
            playerGo.AddComponent<PlayerCameraTarget>();
        player.RegisterWith(registry);

        var cameraGo = new GameObject("CameraRig");
        cameraGo.SetActive(false);

        var port =
            cameraGo.AddComponent<RecordingCameraFollowPort>();
        var director =
            cameraGo.AddComponent<CameraDirector>();

        director.Configure(registry, port);
        cameraGo.SetActive(true);

        Assert.AreSame(playerGo.transform, port.BoundFollow);
        Assert.AreEqual(1, port.BindCount);

        Object.Destroy(playerGo);
        yield return null;

        Assert.IsNull(registry.Current);
        Assert.IsNull(port.BoundFollow);

        Object.Destroy(cameraGo);
        Object.Destroy(sessionGo);
        yield return null;
    }
}
~~~

### Test này chứng minh gì?

- Register Player cũ → port bind old.
- Register Player mới → port bind new ngay.
- Old Player bị Destroy trễ → registry vẫn giữ new.
- Camera bật sau Player → đọc snapshot và bind đúng.
- Khi Player hiện tại bị hủy → registry clear và port Unbind.

**Test không chứng minh Cinemachine Brain render đúng**, camera damping đẹp, collision tránh tường hay CharacterController Move hợp lệ. Phần đó cần thử prefab với Cinemachine thật ở PlayMode/Player builds. Trong sản phẩm, bổ sung test dọn object ở `finally`/[TearDown] ngay cả khi assertion fail để không ảnh hưởng test kế tiếp.

## 21. Checklist thực hành: camera vẫn theo Player mới sau ba lần chết

### Đề bài

Tạo một scene `ArenaRespawn` với một Player prefab có `CharacterController`, `PlayerMotor`, `PlayerCameraTarget`, hai anchors, một CameraRig có `CinemachineBrain` và đúng camera adapter theo package version. Có **hai checkpoint** cách xa nhau, ví dụ:

| Đối tượng | Vị trí giả định |
| --- | --- |
| Spawn A | `(0, 1, 0)` |
| Spawn B | `(35, 1, -12)` |
| FollowAnchor local | `(0, 1.55, 0)` |
| LookAtAnchor local | `(0, 1.7, 0)` |
| CharacterController Height | `1.8` units |
| Camera distance | khoảng `3.5` units, tùy thiết kế |
| Số vòng hồi sinh | **3** |
| Mục tiêu | Camera theo đúng local Player mỗi vòng |

Các số trên chỉ là **dữ liệu giả định** để người học thực hành, không phải cấu hình duy nhất đúng cho mọi nhân vật.

### Phần A — Lắp ghép

1. Chuẩn bị Player prefab, anchors tách khỏi animated head bone, controller có capsule đúng.
2. Tạo LocalPlayerRegistry trong scene hoặc bootstrap phù hợp.
3. Tạo Main Camera + CinemachineBrain + một virtual camera đang live.
4. Chọn **một** adapter Cinemachine 2.x **hoặc** 3.x khớp package.
5. Gắn CameraDirector và kết nối registry, port qua Inspector.
6. Tạo RespawnCoordinator với Player prefab và Spawn A.
7. Chạy PlayMode, ghi current Player instance ID, `FollowAnchor` instance ID và camera Follow.
8. Nhấn Interact/Debug Respawn để chuyển đến Spawn B, rồi trở lại A.
9. Mỗi lần so `registry.Current.FollowAnchor` với Transform mà adapter đang bind.

### Phần B — Tái hiện các lỗi

10. Cố ý bỏ bước register mới: nhân vật vẫn di chuyển, camera mất/giữ target — ghi fail.
11. Bật lại register: camera bám new target ngay cả khi old Destroy xảy ra cuối frame.
12. Kiểm tra `PlayerMotor.ResetMotionState`: không tiếp tục rơi bằng velocity cũ sau respawn.
13. Dùng teleport cùng Player tới Spawn B: kiểm tra camera damping. Thử `SnapToCurrent` hoặc warp notification phù hợp.
14. Thử một phiên bản không reset camera history để thấy khác biệt, giữ mọi tham số khác cố định.
15. Chuyển scene menu → Arena → menu → Arena; xác nhận không nhân đôi camera rig/registry/AudioListener.
16. Nếu dùng pooling, release old Player rồi acquire instance khác: old không còn Follow.
17. Nếu có NPC/remote Players, xác nhận camera **không đổi target** khi NPC/remote spawn.

### Phần C — Đo và chấp nhận

18. Ghi Unity version, Cinemachine version, target platform, build variant và camera body/aim behavior.
19. Quay video hoặc lưu PlayMode logs ở ba lần chết/hồi sinh, gồm current target IDs.
20. Chạy ít nhất một **Player build** trên target của game để kiểm tra update loop, jitter và collision thực.
21. Dùng Profiler nếu có frame spikes hoặc CameraDirector event bị gọi quá nhiều.
22. Kiểm tra click/keyboard/gamepad chuyển tiếp sau khi respawn, không bị action map chết giữ input.
23. Nếu split-screen/Netcode, thêm ca local owner A/B và scene rejoin theo policy.

### Bảng kết quả để điền

| Ca | Kỳ vọng | Kết quả đo |
| --- | --- | --- |
| Spawn lần đầu | Follow/LookAt = anchors Player #1 | … |
| Respawn #1 sang B | Camera bind Player #2, không giữ Player #1 | … |
| Respawn #2 sang A | Camera bind Player #3 | … |
| Respawn #3 sang B | Camera bind Player #4 | … |
| Old Player OnDestroy trễ | Current vẫn là Player mới | … |
| Teleport cùng instance | Camera snap/warp có chủ đích | … |
| CharacterController reset | Không còn gravity/jump buffer cũ | … |
| Scene reload | Không duplicate Brain/AudioListener | … |
| Pool release/acquire | Camera không trỏ pooled Player sai | … |
| NPC/remote Player spawn | Không cướp local camera | … |
| OnEnable camera sau Player | Bám current ngay | … |
| Player build | Không jitter/stale Follow | … |

Dấu “…” nghĩa là **chưa đo**. Các test mock ở mục 20 chỉ xác minh hướng sự kiện/binding; chưa thay thế kiểm thử Cinemachine, movement và thiết bị đích.

### Tự đối chiếu logic

- Hồi sinh bằng **instance mới** → bắt buộc rebind camera target.
- Hồi sinh bằng **cùng instance** → camera target còn đúng, nhưng phải giải quyết damping/warp nếu khoảng nhảy lớn.
- Destroy old vào cuối frame → old không được clear registry của new.
- CameraRig active sau Player → `SubscribeAndRefresh` vẫn bind current.
- Object pooling SetActive(false) → cần clear khi release, `OnDestroy` không chạy.
- Netcode → registry phải nhận đúng local-owned Player, không lấy Player đầu tiên theo tag.
- Player có thể chạy đúng nhưng camera sai: thường lỗi lifecycle binding, không phải CharacterController physics.

### Tiêu chí nghiệm thu

1. Mỗi local camera chỉ theo **đúng một Player instance được session công bố**.
2. Mọi lần spawn/despawn/reuse có event/cleanup xác định.
3. `FollowAnchor` và `LookAtAnchor` của new Player đúng, không giữ reference bị Destroy.
4. CharacterController và motor được đặt lại an toàn tại checkpoint.
5. Camera snap/blend sau teleport là quyết định thiết kế, không do damping ngẫu nhiên.
6. Update method của Cinemachine phù hợp movement loop, không có script cạnh tranh ghi Main Camera transform.
7. Không có duplicate CameraRig/Brain/AudioListener qua scene transitions.
8. Có PlayMode tests chứng minh rebind, và Player tests kiểm tra hình ảnh/collision/input.
9. Khi thiếu target, camera có UX policy (menu/spectator/loading), không tự chọn sai Player.
10. Không công bố “PASS trên thiết bị” nếu chỉ chạy EditMode/PlayMode trong Editor.

## 22. Ma trận lỗi và cách chẩn đoán nhanh

| Triệu chứng | Kiểm tra đầu tiên | Cách xác minh |
| --- | --- | --- |
| Sau chết camera đứng chỗ cũ | `Follow` còn Player cũ hay null? | Inspector runtime và registry Current |
| Camera theo NPC/remote Player | Registry chọn theo tag? | In local ownership và instance IDs |
| Camera kéo xuyên map sau teleport | Previous camera state/damping | So snap/cut với warp notification |
| Nhân vật mới đi nhưng camera không theo | RegisterWith đã gọi sau spawn? | Log event Changed và Bind |
| Camera vẫn đuổi object pooled | Pool release có ClearIfCurrent? | Pool lifecycle logs |
| Camera rung theo animation | Anchor nằm trong animated bone? | Gizmo anchor vs root motion |
| Camera lag theo tick | Brain update mode không khớp mover? | So Update/FixedUpdate/Smart Update |
| Camera chui vào tường | Collision/occlusion config | Kiểm scene geometry và camera extensions |
| Đã Bind đúng nhưng góc nhìn vẫn sai | Camera khác đang live | Brain active camera/priority/blend |
| Sau reload có hai cameras | Duplicate persistence/bootstrap | Hierarchy, AudioListeners, Brain count |
| Respawn xong nhân vật tiếp tục rơi | Vertical speed chưa reset | Motor state trước/sau TeleportTo |
| Player xuất hiện trong tường | Checkpoint/capsule không hợp lệ | Collider gizmo, overlap checks |
| Mới spawn bị nhảy ngay | Input jump buffer/held input | Reset motor, movement action map |
| Client multiplayer theo sai Player | Local ownership chưa được lọc | Network spawn/ownership logs |
| Build khác Editor | Package/target/scene order khác | Build ID, Unity/Cinemachine versions, Player log |

### Thứ tự debug tiết kiệm công sức

1. Xác nhận Player mới **đã spawn và điều khiển được**.
2. Ghi `registry.Current` và camera Follow; **chúng có trỏ tới cùng instance không?**
3. Nếu sai, kiểm tra `ClearIfCurrent`, `RegisterWith`, event subscription và scene ownership.
4. Nếu đúng nhưng camera vẫn không đi theo, kiểm tra **camera nào đang live**, Brain/priority và các script ghi Main Camera.
5. Nếu đi theo nhưng jitter, kiểm tra movement/update loop, anchors, damping và collision.
6. Nếu chỉ lỗi sau teleport, kiểm tra motor reset và camera previous state/warp.
7. Nếu chỉ lỗi sau scene reload, kiểm tra duplicate rig, persistence và object pooling.
8. Nếu chỉ lỗi trên Player build, ghi toolchain/platform/version/graphics và đo trên target, không kết luận từ Inspector Editor.

## 23. Câu hỏi ôn tập

1. Vì sao Cinemachine không tự theo Player mới khi old GameObject bị Destroy?
2. `CharacterController` và `CinemachineBrain` giải quyết hai trách nhiệm khác nhau nào?
3. Tại sao nên đặt `FollowAnchor` tách khỏi Animator bone?
4. `Follow` và `LookAt` khác nhau ở vai trò nào?
5. Khi nào cần rebind, khi nào chỉ cần reset camera history?
6. Vì sao phải reset verticalSpeed/jump buffer khi respawn?
7. `CharacterController.isGrounded` có tự cập nhật ngay sau teleport không?
8. Vì sao tìm Player bằng tag ở `LateUpdate` là giải pháp thiếu ổn định?
9. Registry giữ gì và vì sao camera nên nghe `Changed` event?
10. Vì sao `ClearIfCurrent(old)` không được xóa Player mới đã đăng ký?
11. CameraRig bật sau Player: làm sao nó nhận target đang tồn tại?
12. Tại sao `OnDestroy` không đủ khi object pool dùng `SetActive(false)`?
13. Khi dùng Netcode, tại sao chỉ local-owned Player mới được đăng ký?
14. `CameraFollowPort` giúp đổi Cinemachine 2.x sang 3.x như thế nào?
15. Vì sao không nên để adapter 2.x và 3.x phụ thuộc package không cài cùng build?
16. `PreviousStateIsValid` nên reset lúc nào và không nên reset lúc nào?
17. Camera đang Follow đúng object nhưng hình vẫn sai: cần kiểm camera nào?
18. Movement ở Update, Brain ở FixedUpdate có thể gây hiện tượng gì?
19. Vì sao gắn Main Camera trực tiếp dưới mỗi Player prefab có thể gây lỗi?
20. Làm thế nào kiểm thử rebind mà không cần chạy Cinemachine package thật?
21. Vì sao PlayMode mock PASS chưa đủ chứng minh camera không jitter trên thiết bị?
22. Những thông tin nào cần ghi khi lỗi chỉ xuất hiện sau scene reload hoặc trong Player build?

## 24. Tài liệu chính thức và điểm đối chiếu theo phiên bản

- [Unity Manual: Character Controller](https://docs.unity3d.com/Manual/class-CharacterController.html) — cấu hình capsule, step/slope và nguyên lý controller.
- [Unity Scripting API: CharacterController.Move](https://docs.unity3d.com/ScriptReference/CharacterController.Move.html) — di chuyển không tự áp gravity, cần motor tính vận tốc.
- [Unity Scripting API: Object.Destroy](https://docs.unity3d.com/ScriptReference/Object.Destroy.html) — vòng đời Destroy và timing.
- [Unity Cinemachine package](https://docs.unity3d.com/Packages/com.unity.cinemachine@latest) — xem phiên bản 2.x/3.x, camera/Brain, tracking, blend và warp APIs.
- [Unity Manual: Script execution order](https://docs.unity3d.com/Manual/ExecutionOrder.html) — hiểu Awake, OnEnable, Start, Update, LateUpdate và destruction.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@latest) — EditMode/PlayMode tests và cấu hình test assemblies.

Không trích mã `CinemachineVirtualCamera` từ 2.x sang project chỉ cài 3.x hoặc ngược lại. Tại bản Unity/Cinemachine đang dùng, kiểm tra đúng API cho reset camera history, follow target tracking và camera behavior; giữ nguyên nguyên tắc **register target khi Player sẵn sàng, unbind khi Player bị loại bỏ và dùng state camera phù hợp**.

**Kết luận:** Camera bám sai sau hồi sinh thường không phải do `CharacterController.Move` mà do **vòng đời Player và tham chiếu Follow/LookAt không được cập nhật**. Tách Player prefab khỏi camera rig, cung cấp anchors ổn định, dùng một registry công bố local Player, cho CameraDirector nghe spawn/despawn và đổi target qua adapter Cinemachine đúng version. Với teleport cùng instance, xử lý camera damping/warp; với Destroy–Instantiate hoặc pooling, **bắt buộc clear/rebind đúng instance**. Chỉ đánh giá hoàn thành khi camera vẫn theo đúng nhân vật qua nhiều lần chết, scene reload và Player build trên thiết bị đích.


