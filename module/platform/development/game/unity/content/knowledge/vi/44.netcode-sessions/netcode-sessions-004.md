# Đồng bộ trạng thái công tắc bằng NetworkVariable và phát riêng hiệu ứng nhấn tức thời

> **Chương:** Phiên chơi với Netcode  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Trong một game giải đố hai người, có một công tắc điều khiển cửa. Máy A nhấn công tắc: **tiếng “tạch” và nảy nút phải xuất hiện ngay** để người chơi cảm thấy thao tác được nhận. Sau khi server chấp nhận, cửa chuyển sang trạng thái mở, và **cả A lẫn B đều thấy cửa mở**. Một người C vừa tham gia trận sau đó cũng phải thấy công tắc đang bật, nhưng **không được nghe lại tiếng nhấn đã xảy ra từ một phút trước**.

Nếu đưa tất cả vào một `NetworkVariable<bool>` rồi phát âm thanh trong `OnValueChanged`, người viết dễ nhầm **trạng thái lâu dài** với **sự kiện tức thời**: âm phản hồi có độ trễ khứ hồi mạng; hiệu ứng có thể bị phát trùng nếu client vừa dự đoán vừa phát khi trạng thái đổi; và một số cách khởi tạo/khôi phục trạng thái còn dễ phát hiệu ứng sai lúc người chơi đến muộn.

Bài này sử dụng **Netcode for GameObjects (NGO) 2.x** theo mô hình **server-authoritative**:

- `NetworkVariable<bool>` lưu **trạng thái BẬT/TẮT đã được server chấp nhận**; client chỉ đọc. Khi late join, NGO đồng bộ giá trị hiện tại.
- Lệnh **nhấn** đi từ client tới server bằng một **RPC yêu cầu**, có kiểm tra quyền/khoảng cách/cooldown ở phía server.
- **Hiệu ứng nhấn tức thời** được chơi ngay trên máy phát input, không đợi round-trip.
- Sau khi chấp nhận, server gửi **RPC hiệu ứng tạm thời** cho các client khác; máy vừa nhấn bỏ qua echo để tránh phát hai lần.
- Cửa/đèn/nhãn hiển thị **trạng thái xác nhận** từ NetworkVariable, không lấy local FX làm bằng chứng công tắc đã đổi.

Tập trung vào một công tắc và một phiên NGO, không trộn nhiệm vụ lập Lobby, Relay, matchmaking hay host migration vào logic công tắc. NGO 1.x sử dụng cú pháp `[ServerRpc]`/`[ClientRpc]` cũ thay vì Universal `[Rpc]` trong ví dụ; khi dùng phiên bản khác, cần đổi các declaration theo tài liệu package tương ứng, không ghép lẫn hai thế hệ API.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận biết sự khác nhau giữa **state synchronization** và **transient event** trong multiplayer.
2. Tạo `NetworkObject`/`NetworkBehaviour` trong scene và kiểm tra object thực sự được **spawn**.
3. Khởi tạo `NetworkVariable<bool>` với quyền **Everyone Read, Server Write**.
4. Hiểu tại sao phải áp trạng thái ban đầu ở `OnNetworkSpawn` thay vì chỉ chờ `OnValueChanged`.
5. Viết RPC client → server có `RequireOwnership = false` cho vật dùng chung; lấy **SenderClientId từ metadata do NGO cung cấp**, không tin ID client tự khai báo.
6. Kiểm tra khoảng cách, sự tồn tại của player và cooldown **trên server** trước khi đổi trạng thái.
7. Phát phản hồi nhấn ngay trên máy sở hữu input, rồi gửi sự kiện tạm thời cho máy khác mà **không nhân đôi hiệu ứng** trên requester/host.
8. Phân biệt **nhấn đã được tiếp nhận ở thiết bị** và **chuyển trạng thái đã được server xác nhận**.
9. Thử đồng bộ với host, nhiều client, late join, mất mạng, click nhanh và yêu cầu bị từ chối.
10. Dùng Unity Profiler/Multiplayer Tools đo tần suất NetworkVariable/RPC, độ trễ cảm nhận, GC và tính đúng trên build thiết bị đích.

## 2. Trạng thái bền vững và sự kiện thoáng qua

### 2.1. Công tắc có hai loại thông tin khác nhau

| Thông tin | Bản chất | Cần người tham gia muộn nhận? | Cách truyền phù hợp |
| --- | --- | --- | --- |
| **Công tắc đang BẬT hay TẮT** | Trạng thái tồn tại cho tới khi có lệnh mới | **Có** | `NetworkVariable<bool>` do server ghi. |
| **Người vừa nhấn nút** | Sự kiện xảy ra đúng lúc nhấn | Không | Local feedback + RPC sự kiện cho client đang kết nối. |
| **Âm “tạch” / tia lửa ngắn** | Hiệu ứng tức thời, không phải luật game | **Không** | Audio/ParticleSystem phát theo sự kiện. |
| **Cửa mở hay đóng** | Trạng thái gameplay quan trọng | **Có** | Phái sinh từ state có thẩm quyền hoặc biến trạng thái riêng nếu cần. |
| **Thông báo nhấn bị từ chối** | Kết quả cho một request cụ thể | Thường không | Ack/error hướng tới requester nếu UX cần. |
| **Lịch sử ai đã nhấn khi nào** | Dữ liệu lịch sử nếu game yêu cầu | Tùy sản phẩm | Event log/server storage, **không** suy từ FX RPC. |

**Nguyên tắc:** một `NetworkVariable` mô tả **giá trị hiện tại**, không phải lịch sử sự kiện. Một RPC mô tả **thông điệp khi nó được gửi**, không tự lưu trạng thái cho người đến sau.

### 2.2. Luồng nhấn từ máy A

```mermaid
sequenceDiagram
    participant A as Client A (requester)
    participant S as Server/Host
    participant B as Client B
    A->>A: Phát click/SFX cục bộ NGAY
    A->>S: RequestPressRpc()
    S->>S: Kiểm tra PlayerObject, khoảng cách, cooldown
    alt Request hợp lệ
        S->>S: isOn.Value = !isOn.Value
        S-->>A: Đồng bộ NetworkVariable<bool>
        S-->>B: Đồng bộ NetworkVariable<bool>
        S->>A: BroadcastPressFxRpc(sender=A)
        S->>B: BroadcastPressFxRpc(sender=A)
        A->>A: Bỏ qua echo FX (đã phát cục bộ)
        B->>B: Phát click/SFX khi nhận RPC
        A->>A: OnValueChanged: cập nhật BẬT/TẮT
        B->>B: OnValueChanged: cập nhật BẬT/TẮT
    else Không hợp lệ
        S--xA: Không đổi NetworkVariable
        Note over A: Click cơ học đã phát; trạng thái vẫn như cũ
    end
```

Thứ tự thực tế mà **RPC** và **delta của NetworkVariable** được xử lý ở client có thể phụ thuộc network tick, channel và phiên bản Netcode. **Đừng đặt luật game dựa vào giả định “RPC hiệu ứng luôn đến trước OnValueChanged”.** Hai callback độc lập: một cái cập nhật trạng thái, một cái phát hiệu ứng.

### 2.3. Hai loại “tức thời”

- **Tức thời đối với người vừa nhấn:** phát local input feedback trước khi gửi yêu cầu; không cần đợi ping.
- **Tức thời đối với người quan sát ở máy khác:** thực chất là **khi RPC tới**, chịu ảnh hưởng RTT, packet loss, network scheduling. Không có cách truyền Internet nào làm hiệu ứng xuất hiện đồng thời tuyệt đối trên mọi máy.

Nếu công tắc đóng vai trò phát hỏa, mua vật phẩm hoặc gây sát thương, **feedback thao tác không phải xác nhận thành công**. Server phải quyết định. Với một công tắc trang trí, click cơ học dù request bị từ chối có thể chấp nhận được; với trạng thái nguy hiểm, cần thêm thông báo bị từ chối/đã chấp nhận.

## 3. Mô hình quyền sở hữu và thẩm quyền

### 3.1. Phân biệt Owner và Server

Một công tắc trong scene có thể là `NetworkObject` thuộc sở hữu server. Điều đó **không có nghĩa** chỉ host được phép bấm. Để client bất kỳ gửi yêu cầu sử dụng một vật server-owned, RPC hướng server trong ví dụ sử dụng:

```csharp
[Rpc(SendTo.Server, RequireOwnership = false)]
private void RequestPressRpc(RpcParams rpcParams = default)
{
    ulong senderId = rpcParams.Receive.SenderClientId;
    TryAcceptPress(senderId);
}
```

`RequireOwnership = false` chỉ cho phép **gửi request**, không tự cấp quyền thay đổi trạng thái. Server vẫn phải kiểm tra người gửi có player hợp lệ, ở đủ gần, game cho phép tương tác và không spam.

Đừng viết RPC nhận `ulong claimedClientId` do client tự truyền rồi dùng ID đó làm bằng chứng danh tính. `SenderClientId` từ metadata do NGO xác định cho connection đang gửi; trong game có Authentication cần ánh xạ nó tới **stable PlayerId** đã xác thực khi cần lưu quyền/điểm/vật phẩm qua reconnect.

### 3.2. NetworkVariable chỉ do server ghi

```csharp
private NetworkVariable<bool> isOn =
    new NetworkVariable<bool>(
        false,
        NetworkVariableReadPermission.Everyone,
        NetworkVariableWritePermission.Server
    );
```

Với thiết kế này:

- Server/host được phép `isOn.Value = ...`.
- Client đọc `isOn.Value` để hiển thị và không tự đổi giá trị authoritative.
- Giá trị hiện tại được dùng khi NetworkObject spawn/synchronize cho client đến sau.
- `OnValueChanged` cho biết **giá trị đổi sau khi subscription được gắn**; không phải cách duy nhất để áp trạng thái ban đầu.

**Sai lầm dễ mắc:**

```csharp
// Sai cho mô hình server-authoritative:
private void OnClientClick()
{
    isOn.Value = !isOn.Value;
}
```

Ở client không có quyền ghi, thao tác này không phải request hợp lệ. Hãy **gửi RPC yêu cầu**; chỉ server đổi `Value` sau khi kiểm tra.

### 3.3. Tại sao không gửi Bool bằng RPC mỗi frame?

Công tắc chỉ đổi khi có hành động. Gửi `UpdateSwitchRpc(isOn)` trong mỗi `Update()` tạo traffic không cần thiết, lại phải tự xử lý late join và thứ tự cập nhật. `NetworkVariable<bool>` giải quyết mô hình đồng bộ **giá trị hiện tại** phù hợp hơn.

Ngược lại, biến `NetworkVariable<int> pressCounter` tăng mỗi lần nhấn để client phát SFX không phải thiết kế tốt mặc định: nó đặt **sự kiện tức thời** vào trạng thái liên tục, gây khó xử lý hiệu ứng lúc spawn/late join và làm phụ thuộc vào callback update value. RPC riêng là ranh giới rõ hơn cho **FX không cần tồn tại lâu**.

## 4. Dựng scene thử nghiệm NGO

### 4.1. Thành phần và package

Chuẩn bị Unity project với:

- Package **Netcode for GameObjects** thuộc nhánh **2.x** và **Unity Transport** tương thích.
- Một `NetworkManager` trong Bootstrap/scene và `UnityTransport` đã cấu hình; trong bài local test có thể dùng host + client trong mạng cục bộ.
- Một **Player Prefab** có `NetworkObject` được cấu hình để NGO spawn cho client theo workflow đang dùng.
- Một `NetworkObject` công tắc trong **network scene**; nếu dựng bằng prefab động, đăng ký prefab và để **server spawn**.
- Các GameObject hiển thị công tắc (tay gạt, icon BẬT/TẮT, ParticleSystem, AudioSource) nằm dưới NetworkObject root.
- Một camera và script input chỉ chạy trên **player sở hữu local input**, không chạy cho các remote PlayerObjects.

**Không tạo hai NetworkManager cùng hoạt động trong một phiên.** Với bài học đơn giản, bạn có thể tạo nút UI **StartHost** và **StartClient** ở menu thử nghiệm; bài này giả định session/transport đã kết nối và không hướng dẫn viết Lobby/Relay.

### 4.2. Hierarchy minh họa

```text
SwitchRoom
├── NetworkManager
│   └── UnityTransport
├── Light / Camera / Environment
├── SwitchRoot  (NetworkObject, NetworkedSwitch, Collider)
│   ├── LeverVisual   (Transform)
│   ├── StateOn       (GameObject: icon ✓ / chữ BẬT)
│   ├── StateOff      (GameObject: icon ○ / chữ TẮT)
│   ├── ClickParticles (ParticleSystem)
│   └── ClickAudio     (AudioSource)
└── Player Prefab (tài sản được cấu hình tại NetworkManager)
    ├── NetworkObject
    └── PlayerSwitchInteractor
```

Các tên trên chỉ minh họa, không yêu cầu tạo toàn bộ file/thư mục tự động. Với một **scene NetworkObject**, không gọi `Spawn()` lần hai ở `Start` chỉ vì thấy component NetworkObject. Nếu tạo công tắc bằng `Instantiate` runtime, **server** phải gọi `NetworkObject.Spawn()` theo workflow network prefab.

### 4.3. Chuẩn bị visual và collider

1. Tạo `SwitchRoot` ở vị trí dễ tới, ví dụ `(0, 1, 3)`; thêm `NetworkObject` và `NetworkedSwitch`.
2. Thêm Collider trên root hoặc child để camera/ray của player có thể tìm đối tượng; không đặt collider chặn vật lý một cách vô ý.
3. Tạo `LeverVisual` có pivot phù hợp. Chuyển góc từ vị trí TẮT sang BẬT mà không phải spawn object mới.
4. Tạo hai dấu hiệu trạng thái **StateOn/StateOff** có hình dạng/chữ khác nhau; không truyền thông tin chỉ bằng đổi màu đỏ/xanh.
5. Gắn `ParticleSystem` ngắn hoặc hoạt ảnh bật lên và một `AudioSource` cho tiếng nhấn. Không đặt `Play On Awake` cho SFX demo.
6. Đặt audio 3D/2D phù hợp: click trên công tắc ở world thường dùng **spatialBlend** gần 3D; kiểm tra độ lớn âm và khoảng cách.
7. Tạo `Player Prefab` có collider/transform được đồng bộ vị trí hợp lệ tới server theo kiến trúc di chuyển của game; trong demo, server xác minh khoảng cách từ **PlayerObject server-side**.
8. Với Network Scene Management đang bật, server chuyển scene qua cơ chế **NGO SceneManager**, không để mỗi client tự tải một scene khác tùy ý.

Nếu player network transform do client điều khiển, phải có kiểm tra movement/position server-side phù hợp. Kiểm tra khoảng cách tới một transform mà client có thể giả mạo tùy ý **chưa đủ chống gian lận**. Ví dụ dùng kiểm tra khoảng cách như **mức tối thiểu để học luồng quyền**, không phải hệ anti-cheat hoàn chỉnh.

## 5. Script chính — NetworkedSwitch.cs

Đoạn dưới nhắm tới **NGO 2.x sử dụng universal RPC attribute**. Script dùng UnityEngine/Unity.Netcode, không yêu cầu một hệ Lobby hay Relay. Tạo `Assets/Scripts/NetworkedSwitch.cs`:

```csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

[RequireComponent(typeof(NetworkObject))]
public sealed class NetworkedSwitch : NetworkBehaviour
{
    [Header("Authoritative persistent state")]
    private NetworkVariable<bool> isOn =
        new NetworkVariable<bool>(
            false,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server
        );

    [Header("Persistent visual state")]
    [SerializeField] private Transform leverVisual;
    [SerializeField] private GameObject stateOnMark;
    [SerializeField] private GameObject stateOffMark;
    [SerializeField] private float leverAngle = 35f;

    [Header("Transient press FX")]
    [SerializeField] private AudioSource clickSource;
    [SerializeField] private AudioClip clickClip;
    [SerializeField] private ParticleSystem clickParticles;

    [Header("Validation and throttling")]
    [SerializeField, Min(0.1f)]
    private float maxPressDistance = 2.5f;

    [SerializeField, Min(0.01f)]
    private float serverCooldownSeconds = 0.25f;

    [SerializeField, Min(0.01f)]
    private float localInputCooldownSeconds = 0.12f;

    private Quaternion leverInitialRotation;
    private double lastServerAcceptedAt =
        double.NegativeInfinity;
    private double nextLocalPressAt;

    // Dùng cho gameplay/UI đọc giá trị đã xác nhận.
    public bool IsOn => isOn.Value;

    private void Awake()
    {
        if (leverVisual != null)
        {
            leverInitialRotation =
                leverVisual.localRotation;
        }
    }

    public override void OnNetworkSpawn()
    {
        isOn.OnValueChanged += HandleStateChanged;

        // Rất quan trọng: client đến muộn đã có snapshot
        // trước callback này; không đợi OnValueChanged.
        ApplyPersistentVisual(isOn.Value);
    }

    public override void OnNetworkDespawn()
    {
        isOn.OnValueChanged -= HandleStateChanged;

        if (IsServer)
        {
            lastServerAcceptedAt =
                double.NegativeInfinity;
        }
    }

    private void HandleStateChanged(bool oldValue, bool newValue)
    {
        // Chỉ cập nhật trạng thái bền vững.
        // KHÔNG phát tiếng click hoặc hạt ở đây.
        ApplyPersistentVisual(newValue);
    }

    private void ApplyPersistentVisual(bool value)
    {
        if (leverVisual != null)
        {
            float angle = value
                ? -leverAngle : leverAngle;

            leverVisual.localRotation =
                leverInitialRotation *
                Quaternion.Euler(0f, 0f, angle);
        }

        if (stateOnMark != null)
            stateOnMark.SetActive(value);

        if (stateOffMark != null)
            stateOffMark.SetActive(!value);
    }

    // Chỉ gọi từ tương tác INPUT trên client sở hữu input.
    public void PressFromLocalPlayer()
    {
        if (!IsSpawned || !IsClient)
            return;

        double now = Time.unscaledTimeAsDouble;

        if (now < nextLocalPressAt)
            return;

        nextLocalPressAt =
            now + localInputCooldownSeconds;

        // Cảm giác nhấn ngay cả trước khi server phản hồi.
        // Đây là phản hồi cơ học, KHÔNG phải xác nhận đổi state.
        PlayTransientPressFx();

        if (IsServer)
        {
            // Host vừa là client vừa là server:
            // xử lý trực tiếp, không gửi RPC vòng về chính mình.
            TryAcceptPress(NetworkManager.LocalClientId);
        }
        else
        {
            RequestPressRpc();
        }
    }

    [Rpc(SendTo.Server, RequireOwnership = false)]
    private void RequestPressRpc(RpcParams rpcParams = default)
    {
        // Lấy ID thật của connection gửi từ metadata NGO.
        ulong senderId = rpcParams.Receive.SenderClientId;
        TryAcceptPress(senderId);
    }

    private void TryAcceptPress(ulong senderClientId)
    {
        if (!IsServer || !IsSpawned ||
            NetworkManager == null)
            return;

        // Trường hợp demo: người gửi phải có PlayerObject.
        if (!NetworkManager.ConnectedClients.TryGetValue(
                senderClientId, out NetworkClient client))
            return;

        if (client.PlayerObject == null)
            return;

        // Vị trí lấy từ player representation phía server,
        // KHÔNG từ một vector tùy ý trong RPC payload.
        Vector3 playerPosition =
            client.PlayerObject.transform.position;

        float maxSqr =
            maxPressDistance * maxPressDistance;

        if ((playerPosition - transform.position)
            .sqrMagnitude > maxSqr)
            return;

        // Chặn hai lần toggle quá sát nhau,
        // kể cả hai client cùng spam công tắc.
        double now = Time.unscaledTimeAsDouble;

        if (now - lastServerAcceptedAt <
            serverCooldownSeconds)
            return;

        // Trong game thật, xác minh thêm:
        // round active, quyền, line-of-sight, trạng thái khóa...
        lastServerAcceptedAt = now;

        // CHỈ SERVER thay đổi trạng thái chính thức.
        isOn.Value = !isOn.Value;

        // FX là sự kiện tức thời riêng, không nằm trong NV.
        BroadcastAcceptedPressFxRpc(senderClientId);
    }

    [Rpc(SendTo.ClientsAndHost)]
    private void BroadcastAcceptedPressFxRpc(
        ulong originClientId)
    {
        // Máy vừa nhấn đã phát local feedback ở trên.
        // Cả host lẫn client đều bỏ qua echo của chính mình.
        if (IsClient &&
            NetworkManager.LocalClientId == originClientId)
            return;

        PlayTransientPressFx();
    }

    private void PlayTransientPressFx()
    {
        if (clickSource != null && clickClip != null)
            clickSource.PlayOneShot(clickClip);

        if (clickParticles != null)
            clickParticles.Play();
    }
}
```

### 5.1. Bốn đoạn đảm bảo luồng đúng

**Một — NetworkVariable do server ghi.** Câu lệnh `isOn.Value = !isOn.Value` nằm riêng trong `TryAcceptPress`, vốn chỉ chạy khi `IsServer`. Người chơi client gửi ý định nhấn, không tự sửa công tắc được chấp nhận.

**Hai — trạng thái ban đầu không bị bỏ sót.** Trong `OnNetworkSpawn`, script vừa đăng ký `OnValueChanged` vừa gọi `ApplyPersistentVisual(isOn.Value)`. Người tham gia muộn thấy ngay **BẬT/TẮT** hiện tại dù biến không hề đổi kể từ lúc họ kết nối.

**Ba — click lập tức trên máy requester.** `PressFromLocalPlayer` gọi `PlayTransientPressFx` trước request RPC. Máy A không cần chờ nửa RTT để nghe một tiếng “tạch”.

**Bốn — không phát echo trùng.** Server gửi sự kiện FX tới `ClientsAndHost`; phía người vừa nhấn so `originClientId` với `NetworkManager.LocalClientId` và **bỏ qua**. Người khác vẫn thấy/nghe FX sau latency mạng.

### 5.2. Vì sao không phát SFX trong OnValueChanged?

`OnValueChanged` mô tả **state đã được đồng bộ**, không phải nguồn của click ngắn. Đặt `PlayOneShot` ở đó có ba vấn đề:

- Người nhấn phải chờ server/NV thay đổi mới nghe phản hồi, dù local input đã có.
- Nếu local prediction cũng chơi click, callback NV sẽ tạo tiếng **“tạch tạch”** trên requester.
- Khởi tạo/khôi phục UI từ snapshot có thể vô tình tạo hiệu ứng quá khứ nếu code trộn callback apply state và FX.

Bài mẫu chỉ cập nhật cần gạt và dấu **BẬT/TẮT** trong `OnValueChanged`; audio/particles thuộc **PressFromLocalPlayer/BroadcastAcceptedPressFxRpc**.

### 5.3. Tại sao dùng hai mức cooldown?

- **LocalInputCooldown** giảm số lần phát SFX/gửi request khi thiết bị phát input liên tục hoặc người chơi nhấn quá nhanh. Nó **chỉ là UX**, không phải bảo mật.
- **ServerCooldown** chặn toggle liên tiếp quá nhanh từ **bất kỳ client nào** trong cùng công tắc; đây là quy tắc có thẩm quyền trong phiên.

Nếu hai người nhấn cách nhau đúng 0,3 giây và cooldown server 0,25 giây, cả hai request có thể được chấp nhận: công tắc **BẬT → TẮT → BẬT**. Đây là hành vi bình thường của toggle, không phải bug NetworkVariable. Nếu yêu cầu nghiệp vụ là **bật một lần và giữ nguyên**, đừng dùng Toggle: thiết kế lệnh **SetOn** có điều kiện/version và rule idempotent.

### 5.4. Nếu request bị từ chối thì sao?

Trong demo, người vừa nhấn vẫn nghe **tiếng công tắc cơ học**, vì đó là feedback local; tuy nhiên **trạng thái BẬT/TẮT và cần gạt** không đổi nếu server từ chối. Người chơi khác không nhận FX chấp nhận. Tùy game, đây có thể chưa đủ UX: cần thêm phản hồi **“Quá xa”, “Đang khóa” hoặc “Không có quyền”** từ server tới **đúng requester**, bằng ack/targeted RPC hoặc response protocol.

Đừng phát cùng một tiếng “Mở cửa thành công” ngay khi input xảy ra nếu khả năng request bị từ chối tồn tại. Phân biệt **press cảm giác** và **xác nhận giao dịch**.

### 5.5. Giới hạn mã demo

- Xác thực vị trí từ `PlayerObject.transform.position` chỉ hợp lý nếu server có một representation player đủ tin cậy. Game có client-owned movement phải có kiểm tra vị trí server-side/anti-cheat phù hợp.
- Chưa kiểm tra line-of-sight, tường chắn, role hoặc logic “trận đang chạy”.
- Chưa gửi ack/reject reason cho requester.
- Dùng cooldown toàn công tắc để chống spam đơn giản, không triển khai dedupe request ID hay xử lý replay nâng cao.
- Chưa xử lý input mapping đa thiết bị hoặc loại audio theo khoảng cách; đó là phần hệ input/âm thanh của sản phẩm.
- Cấu hình code sử dụng `Rpc` của NGO 2.x; ở NGO 1.x phải thay bằng API tương đương sau khi đối chiếu phiên bản cài đặt.

Những giới hạn này cần được nêu trong checklist sản phẩm; demo có **server-authoritative state**, nhưng **không phải hệ chống gian lận hoàn chỉnh**.

## 6. Script input — PlayerSwitchInteractor.cs

Để tránh mỗi client điều khiển mọi nhân vật, script nhận input nằm trên **Player NetworkObject**, kiểm tra `IsOwner` và chỉ gọi công tắc từ input local. Tạo `Assets/Scripts/PlayerSwitchInteractor.cs`:

```csharp
using Unity.Netcode;
using UnityEngine;

public sealed class PlayerSwitchInteractor : NetworkBehaviour
{
    [SerializeField] private Camera viewCamera;
    [SerializeField, Min(0.1f)]
    private float rayDistance = 3f;

    [SerializeField] private LayerMask interactionLayers = ~0;

    private void Update()
    {
        // Script nằm trên player prefab:
        // chỉ PlayerObject sở hữu local mới đọc input.
        if (!IsSpawned || !IsClient || !IsOwner ||
            viewCamera == null)
            return;

        if (!Input.GetKeyDown(KeyCode.E))
            return;

        Ray ray = new Ray(
            viewCamera.transform.position,
            viewCamera.transform.forward
        );

        if (!Physics.Raycast(
                ray,
                out RaycastHit hit,
                rayDistance,
                interactionLayers,
                QueryTriggerInteraction.Ignore))
            return;

        NetworkedSwitch target =
            hit.collider.GetComponentInParent<
                NetworkedSwitch>();

        if (target != null)
            target.PressFromLocalPlayer();
    }
}
```

### 6.1. Thiết lập component

1. Gắn `PlayerSwitchInteractor` lên **Player Prefab** được spawn bởi NGO, không gắn trên tất cả camera của scene.
2. Với client local, gán `viewCamera` tới camera của **nhân vật do client sở hữu**. Tắt camera/audio listener trên các PlayerObjects của remote client để tránh nhiều camera/listener không mong muốn.
3. Gán Layer của công tắc vào `interactionLayers`; nếu collider của công tắc là child, `GetComponentInParent` tìm `NetworkedSwitch` trên root.
4. Kiểm tra `rayDistance` cho cảm giác ngắm, ví dụ 3 m; server có **maxPressDistance = 2,5 m** theo tâm công tắc để chặn request từ quá xa.
5. Dùng `E` để thử với **Legacy Input Manager** hoặc **Active Input Handling = Both**. Nếu project chỉ bật **Input System (New)**, chuyển sang callback từ Input Action, gamepad hoặc XR ray; **đừng bật Input.GetKeyDown** rồi thắc mắc ở build input-only.
6. Trong XR/touch, khi local interactor xác định đúng `NetworkedSwitch`, vẫn chỉ gọi `PressFromLocalPlayer()`; server validation không đổi.

**Một bẫy cấu hình:** nếu camera `viewCamera` không được gán, script không đọc được ray và không làm gì. Bản demo không tự gọi `Camera.main` trên mọi player vì có thể chọn nhầm camera khi có nhiều player hoặc camera bị disable.

### 6.2. Vì sao IsOwner chưa phải authorization?

`IsOwner` chỉ hạn chế **code input local** chạy trên đúng PlayerObject. Một client tùy chỉnh có thể cố gửi RPC tới công tắc từ bất kỳ đâu; bởi vậy **TryAcceptPress** vẫn phải xác minh connection, server-side player, khoảng cách, phase của trận và luật quyền. Đừng coi một điều kiện phía client là cơ chế chống cheat.

### 6.3. Dùng NetworkObject trên scene

Công tắc phải **IsSpawned** trước khi `PressFromLocalPlayer` gửi request. Nếu người chơi tương tác trong lúc scene đang tải hoặc NetworkObject chưa hoàn tất đồng bộ, nút không nên hoạt động. Ở UI, hiển thị trạng thái **Đang kết nối / Chưa sẵn sàng**, rồi mở input khi các NetworkObjects thiết yếu đã spawn.

Trong một game có **NetworkSceneManager** đồng bộ scene, ưu tiên server điều phối scene load; tránh cho client tự nạp local scene chứa một công tắc **có cùng tên nhưng NetworkObjectId khác** với server.

## 7. Vòng đời NetworkVariable và NetworkObject

### 7.1. OnNetworkSpawn phải áp trạng thái ban đầu

Một timeline ví dụ:

```text
Server tạo game/scene, isOn.Value = false.
A tham gia: nhận NetworkObject + snapshot false.
A nhấn: server đổi isOn.Value = true.
B tham gia sau 60 giây: nhận snapshot true.
B.OnNetworkSpawn():
  subscribe OnValueChanged
  ApplyPersistentVisual(true)   -> cần gạt ở BẬT.
B không nhận "click" từ 60 giây trước.
```

Đây là lý do `OnNetworkSpawn` khác `Awake`/`Start`. `Awake` chỉ là vòng đời MonoBehaviour cục bộ và có thể chạy khi network data chưa sẵn. `OnNetworkSpawn` là thời điểm NetworkBehaviour đã spawn theo NGO, thích hợp để đăng ký/áp dữ liệu đồng bộ. `OnValueChanged` **không phải** callback tự động phát lại mọi trạng thái hiện có.

### 7.2. OnNetworkDespawn phải gỡ callback

`isOn.OnValueChanged += HandleStateChanged` đăng ký một delegate. Khi object despawn, `OnNetworkDespawn` gỡ bằng `-=`. Nếu tái dùng prefab/pool hoặc scene được tải lại, không được để handler lặp dẫn tới cập nhật nhiều lần. Tránh đăng ký trong `Update` hoặc đăng ký ở cả `Awake` và `OnNetworkSpawn` mà không kiểm soát vòng đời.

### 7.3. Vì sao late join không cần Replay PressFxRpc?

RPC press FX là **sự kiện không bền vững**. Một client mới tham gia không cần nghe mọi tiếng nhấn trong quá khứ, chỉ cần:

- đúng **trạng thái công tắc hiện tại**;
- đúng **trạng thái cửa** phụ thuộc vào công tắc;
- không có hiệu ứng của hành động cũ nếu không còn liên quan.

Nếu game cần lịch sử (ví dụ replay hoặc nhật ký người bấm), lưu **event log có tick/player identity** ở tầng phù hợp, không coi RPC ngắn là kho dữ liệu lịch sử.

### 7.4. Despawn, reconnect và scene load

Khi một client mất mạng rồi reconnect, ClientId và NetworkObject representation có thể thay đổi tùy session. NGO cần đồng bộ lại NetworkObject và NetworkVariables; **giá trị đang BẬT phải đến từ server**. Đừng lưu state công tắc duy nhất ở `PlayerPrefs` mỗi client, vì các client có thể lệch nhau.

Nếu **host listen-server bị mất** và không có host migration/persistent authoritative state, cả phiên có thể dừng; NetworkVariable không tự bảo tồn trận trên Relay/Lobby. Vòng đời host migration/persistence là bài toán riêng.

## 8. Phản hồi tức thời, prediction và tính đúng

### 8.1. “Predict FX” không phải “predict state”

Trong demo, client **chỉ dự đoán phản hồi cơ học**:

```text
Ngay khi nhấn:
  local click sound + particle pulse

Sau khi server xác nhận:
  isOn.Value mới -> cập nhật cần gạt, nhãn BẬT/TẮT, cửa
```

Thiết kế này tránh rollback giá trị công tắc. Nếu client tự đặt `isOn = true` ngay rồi server từ chối, nó phải sửa lại UI và mọi tương tác phụ thuộc; đó là prediction của **gameplay state**, phức tạp hơn nhiều.

Với nút UI không có âm cơ học riêng, có thể hiện **pressed highlight/loading** ngay, sau đó hiện **accepted/rejected** khi server trả về. Giữ đúng nguyên tắc: **feedback input xuất hiện ngay**, còn **kết quả là authoritative**.

### 8.2. Đảm bảo một lần nhấn không phát trùng

| Tình huống | FX requester | FX host | FX client khác |
| --- | --- | --- | --- |
| A là remote client, request được chấp nhận | Một lần local; bỏ qua echo | Một lần khi RPC tới host | Một lần khi RPC tới |
| Host tự nhấn, được chấp nhận | Host chơi local; bỏ qua echo | Chính host, không phát thêm | Một lần khi RPC tới |
| A nhấn quá xa, bị từ chối | Một lần local **click cơ học** | Không phát | Không phát |
| B vừa join khi công tắc đã BẬT | Không phát sự kiện cũ | Không thay đổi | B chỉ áp state BẬT |
| A spam 10 phím trong một giây | Phụ thuộc local cooldown | Chỉ những request server chấp nhận | Chỉ những lần được chấp nhận |

Muốn đo chính xác số lần FX trong bài test, có thể thêm **counter debug ở Development Build** tại `PlayTransientPressFx` và kiểm tra mỗi event được xử lý đúng một lần trên máy cần nhận. Không log mỗi frame trong release.

### 8.3. Mạng trễ và FX thứ tự khác state

Giả sử A nhấn lúc local time \(t_0\), server chấp nhận ở \(t_0+80\text{ ms}\). A đã nghe “tạch” nhưng trạng thái BẬT có thể chỉ xuất hiện lúc \(t_0+120\text{ ms}\). Khoảng cách này là cảm giác **chờ kết quả**, không phải bug tự động.

Nếu cần, bổ sung UI nhẹ **Đang xác nhận** trong khoảng đó. Đừng phát “Đã mở cửa” trước khi state tới. Đối với người quan sát B, event FX và state có thể đến theo thứ tự khác; **không** cho phép một RPC FX tạm sửa state hoặc khiến cửa mở sai.

### 8.4. FX không cần gửi mọi frame

`ParticleSystem.Play()` và `AudioSource.PlayOneShot` chạy **cục bộ**. Không cần gửi vị trí từng hạt hay âm thanh qua network. Nếu FX dài phải khớp đồng hồ server, ví dụ đèn cảnh báo nhấp nháy trong 10 giây, nó đã trở thành **trạng thái có thời gian bắt đầu/kết thúc**, có thể cần đồng bộ timestamp hoặc state machine thay vì chỉ một RPC thoáng qua.

## 9. Mở rộng luật server: phòng chống request không hợp lệ

### 9.1. Những kiểm tra tối thiểu

Ví dụ đã kiểm tra:

- `IsServer` và `IsSpawned`;
- sender là một connected client;
- sender có `PlayerObject`;
- vị trí server-side của player đủ gần công tắc;
- công tắc chưa nằm trong global cooldown.

Production nên cân nhắc thêm:

- Trận có đang trong pha cho phép dùng công tắc?
- Công tắc có bị khóa, hỏng hoặc đã bị dùng một lần?
- Player còn sống, không bị stun và có quyền tương tác?
- Có tường chắn giữa player và công tắc (line-of-sight) theo luật game?
- Player position do server xác minh, không chỉ là transform mạng được client tùy ý điều khiển?
- Có rate-limit theo player và audit các request nghi ngờ?
- Khi dùng relay/reconnect, client identity đã ánh xạ tới player session hợp lệ?

Một kiểm tra **khoảng cách 2,5 m** trong code không tự ngăn bấm xuyên tường. Đó là **bộ lọc minh họa**, không phải một hệ permission/anti-cheat hoàn chỉnh.

### 9.2. Toggle và idempotency

Lệnh `Toggle()` **không idempotent**: gọi hai lần làm trạng thái trở lại ban đầu. Nếu một client tự retry RPC do timeout ở tầng ứng dụng và server nhận hai lần, công tắc có thể đổi hai lần dù người chơi chỉ muốn bật.

Các phương án cho hệ quan trọng:

1. **SetDesiredState(true/false)** với server validation thay vì toggle không điều kiện.
2. Gửi `requestId` duy nhất trong session; server lưu request đã xử lý và kết quả để không xử lý lại khi client retry.
3. Dùng `revision/version` để phát hiện người dùng dựa trên trạng thái cũ nếu nhiều client cùng điều khiển.
4. Xác định luật xung đột: ai đến trước, ưu tiên người giữ quyền, cooldown, hoặc yêu cầu hai player phối hợp.

Đây là phần mở rộng, không bắt buộc cho công tắc demo chỉ cần toggling tuần tự. Nhưng khi công tắc làm mở két thưởng, trừ tài nguyên, kết thúc nhiệm vụ hoặc ghi tiến độ, **server idempotency** trở nên quan trọng.

### 9.3. Đừng đồng bộ hiệu ứng quyền lực giả

Nếu có animation gạt cần 0,4 giây, có hai loại:

- **Gesture/press pulse:** hiệu ứng ngắn khi tay chạm, local trước; người khác nhận RPC.
- **Lever position BẬT/TẮT:** vị trí đích là **state chính thức**; trên mọi client, animate tới đích từ `OnValueChanged` nếu cần.

Không để một client phát hiệu ứng “cửa đã mở” chỉ vì nó nhấn nút và có âm thanh. Gameplay collider, hit detection, reward và trạng thái cửa đều phải theo **authority policy**. Nếu cửa là NetworkObject riêng, có thể dùng NetworkVariable hoặc một server-side state controller dẫn từ công tắc; dữ liệu nguồn phải nhất quán.

## 10. Kịch bản chạy thử từng bước

### 10.1. Chuẩn bị host và hai client

1. Đặt `NetworkManager`, Unity Transport và Player Prefab hợp lệ; bảo đảm mỗi client spawn đúng một PlayerObject.
2. Thêm `SwitchRoot` với `NetworkObject` và `NetworkedSwitch` trong scene network; map các trường lever, StateOn/Off, SFX và particles.
3. Bảo đảm `PressFromLocalPlayer` chỉ được gọi từ owner input local khi công tắc đã spawn.
4. Khởi chạy **Host H** và **Client A**, **Client B** bằng các player processes/builds hoặc Multiplayer Play Mode nếu tương thích.
5. Di chuyển Player A đến gần công tắc và nhìn vào collider, bấm E.
6. Quan sát **H/A/B**: cần gạt/nhãn đều chuyển BẬT/TẮT thống nhất; requester nghe click **một lần**.
7. Cho B nhấn ở khoảng cách hợp lệ sau cooldown: tất cả lại chuyển trạng thái, A/H nhận FX từ xa.
8. Cho một client **C tham gia muộn** sau khi trạng thái đã BẬT: C phải thấy BẬT mà không phát tiếng nhấn lịch sử.

Để kiểm tra hiệu năng/latency trên mục tiêu thực, chạy **Development Build** trên thiết bị, không chỉ dựa vào Editor Play Mode. Tách dữ liệu NGO network profiling khỏi số đo GPU/CPU/culling của scene.

### 10.2. Ma trận kiểm thử tối thiểu

| ID | Thao tác | Trạng thái BẬT/TẮT | Hiệu ứng nhấn |
| --- | --- | --- | --- |
| **S1** | Host nhấn ở gần | Mọi client đồng bộ | Host local đúng một lần; remote nhận RPC. |
| **S2** | A nhấn ở gần | Mọi client đồng bộ | A local một lần, echo bỏ qua; H/B nhận FX. |
| **S3** | A nhấn khi quá xa server threshold | Không đổi | Chỉ A có click cơ học; nên báo từ chối nếu game cần. |
| **S4** | A bấm hai lần trong 0,1 giây | Server nhận tối đa một trong cửa sổ cooldown | Local không spam FX do cooldown. |
| **S5** | A/B nhấn gần đồng thời | Server quyết định theo thứ tự và cooldown | Chỉ có FX của các request đã chấp nhận ở observer. |
| **S6** | C đến muộn khi state đang BẬT | C áp BẬT tại spawn | C không nghe sự kiện cũ. |
| **S7** | Công tắc despawn rồi spawn mới | Mọi client áp state theo phiên spawn | Không phát FX ở OnNetworkSpawn. |
| **S8** | A mất mạng trong lúc nhấn | Giá trị chính thức do server quyết định | Local click có thể có; không tự sửa state. |
| **S9** | A reconnect khi state đã đổi trong lúc offline | Nhận state hiện tại | Không replay chuỗi click quá khứ. |
| **S10** | Gói mạng bị trễ | State cuối thống nhất sau đồng bộ | FX có độ trễ trên observer, không dùng để quyết định cửa. |
| **S11** | PlayerObject chưa spawn/không hợp lệ | Request bị từ chối | Không chuyển state hay FX cho observer. |
| **S12** | Client tự sửa UI màu BẬT | Server state không đổi | Client không được xem local visual như authority. |
| **S13** | Client cố gửi ID khác của player | Không tin ID trong payload | Sender lấy từ RpcParams, server kiểm quyền. |
| **S14** | Thoát scene rồi trở lại | No duplicate OnValueChanged subscriptions | Không có FX lặp do handlers cũ. |
| **S15** | Hai công tắc ở hai vị trí | State/cooldown từng NetworkObject độc lập | FX phát đúng công tắc được nhấn. |

### 10.3. Những gì nên log khi kiểm thử

Chỉ trên **Development Build**:

- NetworkObjectId của công tắc;
- sender connection ID (không coi là ID tài khoản);
- request **accepted/rejected reason** ở server;
- thời điểm local press, server acceptance và observer FX;
- state trước/sau đổi;
- số FX đã phát trên từng client;
- client có bị despawn/respawn/reconnect không.

Không log credential, Relay ticket hoặc thông tin cá nhân. Không gọi `Debug.Log` mỗi frame. Nếu đo độ trễ các máy, cần **đồng hồ/timestamp so sánh hợp lệ**; không trừ trực tiếp hai local wall clock chưa đồng bộ rồi gọi là RTT chính xác.

## 11. Đo mạng, CPU và cảm nhận người chơi

### 11.1. Một lần nhấn tạo bao nhiêu loại công việc?

Với một công tắc, một request hợp lệ thường tạo:

1. **Request RPC** từ một client tới server (host có thể xử lý trực tiếp trong ví dụ);
2. **Đổi NetworkVariable** trên server, được đồng bộ cho các client theo tick/update;
3. **Broadcast FX RPC** tới các peer đang kết nối;
4. Mỗi client chỉ cập nhật tay gạt/trạng thái khi state đổi;
5. Mỗi client chỉ chạy SFX/particles khi nhận đúng sự kiện hoặc input local.

Không có `Update()` trên chính `NetworkedSwitch` chỉ để liên tục gửi state. Nếu hàng nghìn object động mỗi frame, kiến trúc và băng thông phải xem lại; demo công tắc sự kiện thấp không đại diện một hệ hit-scan 120 Hz.

### 11.2. Công cụ kiểm tra

- **Unity Profiler CPU Usage:** callback `OnValueChanged`, xử lý input, audio/ParticleSystem, GC.Alloc.
- **Multiplayer Tools/Network Profiler** (package hỗ trợ đúng NGO version): khối lượng RPC, NetworkVariable, bytes sent/received và message counts.
- **Transport/network simulator:** thêm latency/loss/jitter để quan sát feedback local và observer.
- **Build trên thiết bị đích:** kiểm tra audio latency, rendering, frame p95 và controller/touch UX.
- **Log trạng thái server:** phân biệt request được chấp nhận với request bị cooldown/distance từ chối.

Khi so A/B thay đổi mã, giữ **cùng NetworkManager config, số client, scene, transport và điều kiện mạng**. Không lấy kết quả từ máy host LAN rồi hứa mọi thiết bị Internet có hiệu ứng cùng lúc.

### 11.3. Các tiêu chí nên đặt

| Tiêu chí | Quan sát cần có |
| --- | --- |
| **Local press response** | Click/particle hoặc pressed highlight xuất hiện ngay sau input, không chờ RTT. |
| **Authoritative convergence** | Cuối cùng tất cả client có đúng `isOn.Value` khi kết nối khỏe. |
| **No duplicate FX** | Requester/host không nghe hai click cho cùng lần nhấn đã chấp nhận. |
| **Late join correctness** | Client mới có state mới nhất, không xem lại FX cũ. |
| **Server validation** | Client ngoài khoảng cách/điều kiện bị từ chối; state không đổi. |
| **Network cost** | Không phát giá trị bool hàng frame, chỉ phát khi thay đổi. |
| **User clarity** | Người chơi phân biệt “đã nhấn” với “server đã đổi công tắc”. |

Các tiêu chí thành công phải được kiểm tra trong **nhiều lượt**, gồm client với mạng trễ; đừng kết luận chỉ vì hai cửa sổ Editor cùng hiện chữ BẬT.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Host nhấn được nhưng client không | Request RPC mặc định yêu cầu ownership hoặc không có Server RPC path. | Dùng `RequireOwnership=false` và **server validation**. |
| Client tự gán `isOn.Value` không có tác dụng | Write permission là Server. | Chỉ server ghi, client gửi request. |
| A nghe hai tiếng click | A đã phát local và lại phát trong RPC echo/OnValueChanged. | Bỏ echo của origin client, không phát SFX từ NV change. |
| B thấy cửa đổi nhưng không có click | Chưa gọi RPC FX hoặc B audio/particle reference thiếu. | Kiểm tra `BroadcastAcceptedPressFxRpc` và local assets. |
| C join sau thì công tắc hiện TẮT sai | Chỉ xử lý `OnValueChanged`, không áp value ban đầu. | Gọi `ApplyPersistentVisual(isOn.Value)` trong `OnNetworkSpawn`. |
| C nghe tiếng cũ khi join | FX bị gắn vào state initialization. | Không phát FX ở OnNetworkSpawn/ApplyPersistentVisual. |
| Có thể nhấn từ rất xa | Chỉ kiểm tra khoảng cách trên client. | Kiểm tra server-side player/role/distance/LOS. |
| Không có phản hồi khi request bị từ chối | Chỉ có local mechanical click, chưa có ack reason. | Bổ sung targeted reject/ack và visual trạng thái lỗi. |
| Nhấn hai lần làm cửa trở lại như cũ | Toggle không idempotent, request đều hợp lệ. | Xác định cooldown, SetDesiredState hoặc idempotency key. |
| Host không nghe FX của client khác | RPC chỉ gửi client remote hoặc skip nhầm origin. | Dùng recipient gồm host và chỉ skip khi origin==LocalClientId. |
| Remote nhìn được FX nhưng state không đổi | RPC event chạy nhưng server không ghi NetworkVariable. | Kiểm tra request được chấp nhận và đúng NetworkObject. |
| Animation âm thanh xảy ra trước state | FX RPC và NV delta độc lập, timing khác. | Không phụ thuộc thứ tự, tách feedback/state. |
| Công tắc hoạt động trước khi NGO spawn | Object chỉ là GameObject local hoặc chưa sync. | Gán NetworkObject, chờ IsSpawned, scene/load đúng. |
| Một client nhận hai callback state | Handler được đăng ký nhiều lần. | Subscribe trong OnNetworkSpawn, unsubscribe OnNetworkDespawn. |
| Input E không chạy trên player | Camera chưa gán hoặc project dùng Input System mới. | Kiểm tra Owner camera/Input Actions/Active Input Handling. |
| Ray trúng nhưng server từ chối | Khoảng cách camera ray khác khoảng cách PlayerObject server tới tâm công tắc. | Hiển thị max distance, kiểm tra vị trí authoritative và luật distance. |
| Sau disconnect/reconnect mất trạng thái | State chỉ giữ local, host bị mất hoặc session khác. | Giữ state trên server hiện tại; có session persistence nếu cần. |
| NPC/cửa phụ thuộc visual local | Game logic đọc màu/animation chứ không đọc server state. | Gameplay sử dụng trạng thái authoritative, FX chỉ trang trí. |
| RPC báo lỗi compile | NGO version khác cú pháp `Rpc` mới. | Kiểm tra NGO 2.x/1.x và dùng API tương thích cùng version. |
| FPS thấp khi spam | Particle/audio quá nhiều, log/allocations, RPC flood. | Local/server cooldown, profile CPU/audio/network. |

## 13. Mở rộng để dùng trong game thật

### 13.1. Công tắc một chiều

Công tắc mở cửa **chỉ một lần**:

```csharp
// Pseudocode tại server, không phải method standalone:
if (!isOn.Value && IsAuthorized(senderId))
{
    isOn.Value = true;
    BroadcastAcceptedPressFxRpc(senderId);
}
```

Nhiều request sau đó sẽ không tự đảo trạng thái. Nếu muốn âm “cạch” riêng khi cố nhấn nút đã khóa, gửi **FX từ chối** có nghĩa, không lấy cùng SFX chấp nhận.

### 13.2. Cửa, collider và animation

Nếu công tắc điều khiển một cửa riêng, đừng gắn gameplay vào `ParticleSystem.Play()`. Một thiết kế dễ kiểm thử:

- Server cập nhật state cửa authoritative khi xử lý công tắc.
- Cửa có `NetworkVariable<bool> open` riêng nếu những object khác cần quan sát độc lập.
- Client có thể **animate từ vị trí hiện tại tới vị trí đích** khi NV đổi.
- Server/collision hệ gameplay cập nhật theo luật server, tránh client tự làm cửa “xuyên được” khi server còn khóa.

Đừng chỉ đổi màu/rotation cục bộ mà không bảo đảm collider/đường đi thực của game thống nhất.

### 13.3. Nhiều người chơi và chiến lược request

Với 20 người có thể nhấn cùng một nút, cooldown toàn công tắc giảm toggle liên tiếp quá nhanh nhưng có thể khiến một số người cảm thấy **bấm không ăn**. Cần design feedback/priority thích hợp, chẳng hạn báo **“Đang được người khác sử dụng”**, hoặc cho phép client gửi `SetDesiredState` gắn revision thay vì Toggle tùy luật game.

Đối với công tắc cần độ chính xác và replay/rollback, nên ghi nhận **server tick, request sequence và phiên/epoch**, tránh tin vào thứ tự arrival của dữ liệu ở UI.

### 13.4. Quyền, session và host migration

NetworkVariable là state của **NetworkObject trong một phiên đang tồn tại**. Nó không tự lưu vào Cloud Save, không đồng bộ qua hai session server khác nhau và không tự phục hồi sau khi host bị mất. Nếu game cần duy trì câu đố qua chuyển host/scene/session, thiết kế lưu state có thẩm quyền và restore khi spawn object mới, kèm ánh xạ switch ID ổn định.

Lobby/Relay giúp tổ chức/kết nối tùy stack; **Relay không tự giữ logic server** sau khi host listen-server rời. Đó là một bài toán session lifecycle khác với việc truyền bool và FX đúng trong phiên hiện tại.

## 14. Bài tập tự luyện

### Bài 1 — Phân biệt state và event

Một công tắc đã BẬT từ 30 giây trước. Client C vừa tham gia. C nên nhận gì qua `NetworkVariable`, nên nhận gì qua RPC “nhấn” cũ? Giải thích tác hại nếu phát tiếng click lúc C vừa spawn.

### Bài 2 — Tìm nguồn phát FX trùng

Client A gọi `PlayOneShot` trong input local. Server chấp nhận và đổi `isOn.Value`; code hiện tại cũng gọi `PlayOneShot` trong `OnValueChanged` và `BroadcastPressFxRpc`. A nghe ba tiếng, B có thể nghe hai. Hãy chỉ rõ những nơi cần giữ/bỏ FX.

### Bài 3 — Server authority

Một client gửi `RequestPressRpc` ở cách công tắc 12 m, trong khi max distance là 2,5 m. UI client đã phát click cơ học. Server phải làm gì với state? Nếu game yêu cầu báo lý do từ chối, phản hồi nào phù hợp?

### Bài 4 — Hai người nhấn gần đồng thời

Trạng thái đầu là TẮT; A nhấn ở \(t=1{,}00s\), B nhấn ở \(t=1{,}10s\). Server cooldown là 0,25 s. Giả định server nhận đúng theo thứ tự và cả hai ở gần. Trạng thái cuối là gì? Nếu B nhấn ở \(t=1{,}35s\), kết quả có thể khác ra sao?

### Bài 5 — Input và mạng trễ

A nhấn với độ trễ round-trip giả định khoảng 180 ms. Nếu chỉ phát tiếng click trong `OnValueChanged`, cảm giác tương tác bị ảnh hưởng ra sao? Đề xuất đường local feedback, request server, đồng bộ authoritative và FX cho B.

### Bài 6 — Sự kiện không phải kho lịch sử

Một game cần **phát lại 10 lần nhấn gần nhất** khi người chơi xem bảng camera an ninh, nhưng không muốn client mới nghe 10 tiếng click trong gameplay. Có nên dùng `NetworkVariable<bool>` hoặc RPC press FX để lưu lịch sử? Đề xuất một cách lưu phù hợp.

### Gợi ý tự đối chiếu

**Bài 1:** C nhận **`isOn.Value=true`** cùng NetworkObject snapshot, và `OnNetworkSpawn` áp visual BẬT. Không replay FX cũ; nếu C nghe tiếng click quá khứ, nó có thể tưởng vừa có người nhấn lúc mình vào trận, tạo thông tin sai.

**Bài 2:** A giữ **một local click** và bỏ qua echo của chính mình từ Broadcast RPC; B chỉ phát khi nhận **một broadcast RPC**. Không phát FX trong `OnValueChanged` hoặc `ApplyPersistentVisual`. State update chỉ chỉnh cần gạt/đèn/cửa.

**Bài 3:** Server kiểm tra vị trí player server-side, từ chối, **không đổi `isOn.Value`**, không phát accepted FX cho observer. Nếu cần UX, gửi **targeted reject reason** cho A; A phân biệt click vật lý với thay đổi công tắc đã xác nhận.

**Bài 4:** A được chấp nhận → BẬT. B trong cooldown 0,25 s bị từ chối → vẫn **BẬT**. Nếu B đến 1,35 s và không còn điều kiện chặn khác, B có thể được chấp nhận → **TẮT**. Đây là semantics của **Toggle**; nếu game cần một lần bật bất biến, dùng SetOn/idempotency.

**Bài 5:** Nếu chỉ chờ OnValueChanged, click có thể trễ gần round-trip và cảm giác nút “đơ”. A phát **mechanical press FX** ngay; request RPC tới server; server kiểm tra và ghi NV, broadcast FX cho B; A **bỏ qua echo**; mọi bên cập nhật trạng thái bền vững bằng NV.

**Bài 6:** Không. `NetworkVariable<bool>` chỉ giữ trạng thái hiện tại, RPC press FX không lưu lịch sử cho late join. Server ghi **event log** riêng gồm switch ID, player ID, tick/timestamp và trạng thái sau mỗi lần nhấn; replay UI đọc log có chủ đích, không làm gameplay tự phát lại FX.

## 15. Checklist trước khi hoàn tất

- [ ] Công tắc là `NetworkObject` thực sự được spawn và mọi client cùng tham chiếu đúng object.
- [ ] Có `NetworkBehaviour` chứa `NetworkVariable<bool>` với **Everyone Read / Server Write**.
- [ ] Client không gán state trực tiếp; chỉ gửi RPC yêu cầu tới server.
- [ ] RPC chia sẻ dùng `RequireOwnership=false` **kèm kiểm tra quyền ở server**.
- [ ] Server lấy sender từ `RpcParams.Receive.SenderClientId`, không tin ID do client tự khai.
- [ ] Server kiểm tra trạng thái trận, player có thật, khoảng cách, quyền và cooldown theo yêu cầu.
- [ ] `OnNetworkSpawn` áp state hiện tại; không trông chờ `OnValueChanged` phát initial value.
- [ ] `OnNetworkDespawn` gỡ callback; không giữ subscription lặp sau đổi scene.
- [ ] `OnValueChanged` chỉ điều chỉnh cần gạt, nhãn, đèn, trạng thái cửa; **không phát press SFX**.
- [ ] Người nhấn nhận local feedback ngay khi input hợp lệ về mặt thiết bị.
- [ ] Server chỉ broadcast FX sự kiện khi request được chấp nhận.
- [ ] Broadcast tới ClientsAndHost và **requester bỏ echo** để không phát hai lần.
- [ ] Client khác nhận FX có trễ mạng nhưng state vẫn đến từ NetworkVariable.
- [ ] Client đến muộn thấy BẬT/TẮT hiện tại, **không** nghe lại hiệu ứng cũ.
- [ ] Gameplay được quyết định bằng state server, không dựa vào click sound/particles.
- [ ] Request bị từ chối không thay state; có ack/reason nếu UX cần xác nhận.
- [ ] Đã xác định semantics Toggle hay SetDesiredState, cooldown và policy cho hai người nhấn đồng thời.
- [ ] Input trên PlayerObject chỉ chạy với `IsOwner`, đúng Camera/Input System.
- [ ] Đã test Host + ít nhất hai client, late join, reconnect, spam, khoảng cách xa và NGO scene load.
- [ ] Đã kiểm tra Network Profiler/Multiplayer Tools, GC và frame time trên Development Build thiết bị đích.
- [ ] Đã phân biệt NGO 2.x `[Rpc]` với NGO 1.x `[ServerRpc]`/`[ClientRpc]` và không trộn APIs khác version.
- [ ] Không nhận rằng Relay/Lobby tự giữ state hoặc tự triển khai host migration.

**Kết luận:** một công tắc multiplayer có **hai sự thật riêng**: nó **đang ở trạng thái nào** và **vừa có ai nhấn vào thời điểm nào**. Với GAME_UNITY, hãy dùng `NetworkVariable<bool>` do server ghi để mọi người — kể cả người tham gia muộn — thấy cùng trạng thái, và dùng **local feedback + RPC sự kiện tạm** cho cảm giác nhấn tức thời. Khi client không tự nhận quyền đổi state, server xác minh request, và requester bỏ qua echo FX của chính mình, ta có một mẫu Netcode rõ ràng, ít băng thông, dễ kiểm thử và không phát âm thanh quá khứ khi late join.
