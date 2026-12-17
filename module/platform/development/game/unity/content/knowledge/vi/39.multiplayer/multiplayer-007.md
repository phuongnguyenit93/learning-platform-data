# Phân biệt trạng thái cục bộ với trạng thái được chia sẻ

Khi xây dựng game multiplayer bằng **Unity**, lỗi thường không đến từ việc thiếu một RPC, mà từ việc không xác định rõ **dữ liệu nào chỉ thuộc máy đang chơi, dữ liệu nào là sự thật chung và ai có quyền thay đổi nó**. Ví dụ, người chơi A chỉnh âm lượng hoặc quay camera: máy B không cần nhận thay đổi ấy. Nhưng khi A nhặt chìa khóa mở cửa trong scene, mọi người phải nhìn thấy **cùng một kết quả**, và server cần bảo đảm hai người không thể nhận cùng một vật phẩm chỉ vì cùng gửi yêu cầu.

Bài thuộc chương **Trò chơi nhiều người** của module GAME_UNITY. Ta sẽ tách trạng thái cục bộ (*local state*) khỏi trạng thái chia sẻ (*shared/replicated state*), làm rõ quyền sở hữu và thẩm quyền (*ownership/authority*), quy tắc công khai dữ liệu, trạng thái dự đoán, đồng bộ khi join/reconnect và vòng đời `GameObject`/prefab. Các ví dụ sử dụng C# và `MonoBehaviour`; phần thiết kế dùng được với Unity Netcode for GameObjects (NGO) hoặc thư viện mạng khác khi ánh xạ sang API thích hợp của phiên bản dự án.

## 1. Một hành động, nhiều loại trạng thái

Giả sử game co-op `DungeonRaid` có hai người chơi, một cánh cửa dùng chìa khóa và một con boss:

1. A nhấn nút tương tác. Trên máy A, nút có thể sáng lên và phát âm thanh UI **ngay lập tức**.
2. A gửi **yêu cầu** dùng chìa khóa cho server.
3. Server xác minh A thực sự có chìa, đang ở gần cửa và cửa chưa mở; nếu hợp lệ, server thay đổi trạng thái cửa.
4. Server gửi trạng thái được xác nhận đến những client cần biết. Cửa mở trên màn hình A và B.
5. Nếu yêu cầu bị từ chối, client A bỏ trạng thái “đang chờ” và đưa UI về trạng thái thích hợp.

Trong luồng này có ít nhất ba thực thể dữ liệu: **trạng thái UI local**, **yêu cầu chưa được xác nhận**, và **trạng thái cửa có thẩm quyền**. Nếu gộp cả ba thành biến `isOpen` rồi client nào cũng có thể ghi, game sẽ dễ bị lệch trạng thái.

### 1.1. Các nhóm trạng thái cần phân biệt

| Nhóm | Ví dụ trong Unity | Ai giữ? | Ai quyết định giá trị chính thức? |
| --- | --- | --- | --- |
| **Local-only** | Độ nhạy camera, vị trí con trỏ, tab inventory đang mở, âm lượng, tùy chọn subtitle | Mỗi client tự giữ | Chính client ấy; không cần replicate |
| **Local predicted / pending** | Vị trí nhân vật đang dự đoán, hiệu ứng nút bấm khi chờ xác nhận, UI báo “đang nhặt” | Client liên quan giữ tạm | Client suy đoán để hiển thị; **server xác nhận kết quả gameplay** |
| **Shared public / replicated** | HP boss, cửa đã mở, điểm đội, trạng thái trận, vị trí remote players | Server và những client quan tâm | Thường là server trong mô hình server-authoritative |
| **Shared nhưng giới hạn người nhận** | Inventory riêng, bài trên tay, thông tin nhiệm vụ bí mật của từng người | Server và client được cấp quyền xem | Server quyết định, chỉ gửi cho đúng recipient |
| **Server-only** | Bảng xác minh chống gian lận, hạt giống RNG chưa công bố, kết quả rút vật phẩm chưa xác nhận | Server | Server; client không cần/không được nhận trực tiếp |
| **Persistent/backend** | Tiến trình tài khoản, vật phẩm đã sở hữu qua nhiều phiên | Dịch vụ lưu bền vững/backend theo thiết kế | Nguồn dữ liệu có thẩm quyền của hệ thống lưu, không chỉ RAM client |

**“Shared” không có nghĩa “phát toàn bộ cho tất cả máy”.** Một inventory chỉ được gửi cho chủ sở hữu vẫn là dữ liệu được chia sẻ **giữa server và một client**, không phải local-only. Ngược lại, một hiệu ứng flash khi bị trúng đòn có thể chỉ là **biểu diễn local** được kích hoạt bởi một sự kiện sát thương đã xác nhận.

### 1.2. Bốn câu hỏi cho mỗi trường dữ liệu

Trước khi thêm `NetworkVariable`, RPC hoặc đồng bộ prefab, hãy ghi:

- **Scope:** máy nào thật sự cần biết dữ liệu này?
- **Authority:** máy nào có quyền ghi giá trị chính thức? Ai chỉ được đề xuất thay đổi?
- **Lifetime:** giá trị sống trong một frame, một nhân vật, một scene, một match hay nhiều phiên?
- **Consistency:** cần chính xác ngay/đúng thứ tự hay có thể hiển thị gần đúng, trễ một chút và nhận snapshot mới thay snapshot cũ?

Bốn câu trả lời này giúp tránh hai cực đoan: **đồng bộ mọi field** (tốn bandwidth, rò dữ liệu) và **để mỗi client tự quyết định** (dễ lệch trạng thái hoặc gian lận).

## 2. Ownership khác authority và quyền xem dữ liệu

Trong kiến trúc **server-authoritative**, server là nguồn quyết định gameplay; client sở hữu (*owner*) một nhân vật chủ yếu có quyền **gửi input/đề nghị thao tác liên quan đến nhân vật đó**. Quyền sở hữu **không mặc nhiên cho phép** tự đặt HP, tiền, damage hoặc kết quả nhiệm vụ tùy ý.

```text
             LOCAL CLIENT A                    SERVER
  Input di chuyển / bấm tương tác
                │                        kiểm tra owner, range,
                ├────── Request ───────► phase, cooldown, inventory
                │                               │
        UI hiển thị pending                     ▼
                │                      State có thẩm quyền
                │                               │
                ◄────── Replication/ack ────────┤
                │                               └────► CLIENT B
          Present kết quả                 Present kết quả chung
```

Ví dụ chọn sai thẩm quyền:

```csharp
// Không phải thiết kế server-authoritative hợp lệ:
// client tùy ý gọi SetBossHp(0) và các máy khác tin luôn.
void OnClientClickedAttack()
{
    BroadcastBossHp(0);
}
```

Thiết kế đúng theo hướng ý định:

```text
Client input: AttackCommand(inputTick, aimDirection)
     │
Server xác minh: player còn sống? cooldown? khoảng cách?
     │
Server mô phỏng hit theo luật trận
     │
Server thay boss HP, tăng revision
     │
Replicate boss HP + ack/sự kiện theo phạm vi cần biết
```

Không phải mọi game đều dùng dedicated server: listen-server/host và peer-to-peer có thẩm quyền hoặc trust model khác. Tuy vậy, **vẫn phải chỉ rõ ai sở hữu quyền thay đổi cuối cùng**, thay vì dựa vào nơi một `MonoBehaviour.Update()` tình cờ chạy.

### 2.1. Host mode dễ che lỗi

Khi Unity chạy **host**, một process đóng vai cả server lẫn client. `IsServer` và `IsClient` có thể cùng đúng tùy thư viện; một code branch ghi local state vào shared state có thể có vẻ chạy đúng trên host nhưng thất bại khi client từ xa tham gia.

Do đó, tối thiểu phải kiểm tra:

- **Host + remote client**: host mở cửa có hiện trên remote không?
- **Remote client + host**: remote yêu cầu mở cửa có được server xác nhận rồi replicate không?
- **Dedicated server + hai clients**, nếu dự án hỗ trợ: server không có camera/HUD/player input nhưng vẫn vận hành đúng.
- **Late join**: client đến sau nhìn thấy cửa đã mở và HP hiện tại, không quay về mặc định prefab.

## 3. Quyết định trạng thái nào cần replicate

### 3.1. Ma trận trách nhiệm trong một game co-op

| Dữ liệu | Local hay shared? | Quy tắc cập nhật |
| --- | --- | --- |
| Vị trí camera của A và độ nhạy chuột | **Local-only** | Cấu hình client; không gửi qua network |
| A đang giữ phím W ở thời điểm hiện tại | **Input local** | Có thể gửi command/tick cho server; không nhất thiết phát raw input tới mọi client |
| Vị trí A do client dự đoán | **Local predicted** | Hiển thị phản hồi tức thời; phải reconcile khi server xác nhận |
| Vị trí authoritative của A | **Shared** | Server tính/xác nhận; client quan tâm nhận snapshot |
| HP boss và trạng thái chết | **Shared public** | Server thay đổi; có snapshot đầy đủ cho late join |
| Số bình máu trong túi A | **Shared có giới hạn người nhận** | Server giữ, A được xem; B có thể chỉ nhận animation dùng bình |
| Nút “âm thanh tắt” của A | **Local-only** | A tự lưu preference; không ảnh hưởng mức âm lượng trên B |
| Cửa hang đã mở | **Shared public** | Server commit một lần; tất cả clients phù hợp nhận và late join khôi phục |
| Số điểm tạm đang hiện giữa animation +50 | **Local presentation** | UI tween từ shared score, không cần đồng bộ từng frame tween |
| Điểm đội | **Shared public** | Server quyết định và replicate theo thay đổi |
| RNG ẩn của boss trước khi công bố chiêu | **Server-only** | Chỉ công bố kết quả/cue đúng thời điểm |
| Tiến trình tài khoản qua nhiều phiên | **Persistent** | Backend/nguồn lưu đáng tin xác nhận; snapshot lúc join không thay thế lưu bền |

**Đừng đồng bộ cả `Transform` chỉ vì một GameObject tồn tại trong scene.** UI local, camera, audio mixer của người dùng hoặc animator purely cosmetic có thể tạo từ authoritative events/snapshots mà không trở thành state server phải gửi mỗi render frame.

### 3.2. State, event, command và presentation

Bốn loại dữ liệu thường bị nhầm:

- **Command**: “Tôi muốn mở cửa”, “Tôi di chuyển theo hướng này”. Server có thể từ chối.
- **Authoritative state**: “Cửa đang mở”, “HP boss = 70”; là kết quả chính thức hiện hành.
- **Event**: “Cửa vừa mở”, “Đòn đánh vừa trúng”; mô tả một chuyển tiếp để phát âm thanh/VFX. Event cũ có thể không cần replay cho late join.
- **Presentation state**: tween cửa đang ở 43%, số HP hiển thị 68, camera shake đã trôi 0,2 giây. Đây có thể chỉ là biểu diễn local của event/state chung.

Ví dụ khi B **late join** sau lúc cửa đã mở: B cần nhận **`door.isOpen = true`**, không thể chỉ trông chờ một RPC “PlayDoorOpen” đã được phát từ 30 giây trước. Event giúp hiển thị transition, còn state giúp khôi phục hiện tại.

### 3.3. Đồng bộ theo tần suất và tầm quan trọng

| Dữ liệu | Chiến lược thường phù hợp | Sai lầm thường gặp |
| --- | --- | --- |
| Position/rotation liên tục | Snapshot theo network tick, interpolation hoặc prediction | Gửi một RPC reliable ordered mỗi `Update` |
| HP/điểm/door status | Replicate khi thay đổi, gồm state hiện tại cho late join | Chỉ gửi event một lần, không có snapshot |
| Input | Tick/sequence, server validation, ack phù hợp | Để client tự cập nhật authoritative HP |
| Item pickup/inventory | Request ID, server validate, idempotency, owner-only replication | Tin client tự báo đã nhặt item, replicate cho mọi người |
| Local graphics/volume/UI layout | Không replicate | Tạo network message mỗi khi người chơi chỉnh volume |
| Chỉ báo hit/âm thanh/VFX | Hiệu ứng local từ event đã xác nhận hoặc dự đoán có policy | Đồng bộ từng frame particle hoặc audio waveform |

Mức tin cậy và thứ tự giao nhận do transport quyết định; **reliable** không đồng nghĩa operation đã được server commit. Với dữ liệu quan trọng, cần trạng thái đã được server xác nhận và cơ chế khôi phục sau reconnect.

## 4. Ví dụ: mô hình trạng thái public có kiểm soát

Để tránh phụ thuộc một thư viện Netcode cụ thể, trước tiên tạo **contract C# thuần** cho snapshot công khai. Nó mô tả HP và điểm hiển thị, kèm định danh phiên, thế hệ spawn và phiên bản cập nhật. Sau đó một adapter network chuyển payload thực nhận thành contract này.

### 4.1. DTO: PublicPlayerSnapshot.cs

```csharp
public readonly struct PublicPlayerSnapshot
{
    public readonly ulong SessionId;
    public readonly ulong PlayerId;
    public readonly uint SpawnGeneration;
    public readonly ulong Revision;
    public readonly int Health;
    public readonly int MaxHealth;
    public readonly int PublicScore;

    public PublicPlayerSnapshot(
        ulong sessionId, ulong playerId,
        uint spawnGeneration, ulong revision,
        int health, int maxHealth, int publicScore)
    {
        SessionId = sessionId;
        PlayerId = playerId;
        SpawnGeneration = spawnGeneration;
        Revision = revision;
        Health = health;
        MaxHealth = maxHealth;
        PublicScore = publicScore;
    }
}
```

Giá trị `SessionId` ở đây là **định danh phiên do server cấp**. `SpawnGeneration` tăng khi một entity ID được dùng cho một lần spawn mới; `Revision` tăng theo lần thay đổi state của **entity đó trong cùng generation**. Đây là contract để minh họa **từ chối bản cũ**, không phải định dạng wire tối ưu. Khi đóng gói mạng thực tế cần serializer phù hợp và chính sách vòng đời của các số đếm.

**Không đưa dữ liệu bí mật** như mật khẩu, token, bài trên tay, seed RNG ẩn hoặc inventory chỉ chủ sở hữu được xem vào `PublicPlayerSnapshot`. Một client có thể quan sát memory/network traffic của chính máy nó; **ẩn UI không phải cách bảo mật dữ liệu đã gửi xuống client**.

### 4.2. Replica store: snapshot mới không bị gói cũ ghi đè

Tạo `PublicPlayerReplicaStore.cs`:

```csharp
using System.Collections.Generic;

public sealed class PublicPlayerReplicaStore
{
    private sealed class Entry
    {
        public uint Generation;
        public ulong Revision;
        public bool Alive;
        public PublicPlayerSnapshot Snapshot;
    }

    private readonly Dictionary<ulong, Entry> entries =
        new Dictionary<ulong, Entry>();

    private ulong currentSession;
    private bool hasSession;
    private bool initialStateReady;

    public bool IsReady => hasSession && initialStateReady;

    public void BeginSession(ulong serverSessionId)
    {
        // Chỉ gọi sau khi network adapter xác nhận phiên mới.
        entries.Clear();
        currentSession = serverSessionId;
        hasSession = true;
        initialStateReady = false;
    }

    // Gọi sau khi áp xong full snapshot ban đầu.
    public void FinishInitialState()
    {
        if (hasSession)
            initialStateReady = true;
    }

    public bool Apply(PublicPlayerSnapshot state)
    {
        if (!hasSession || state.SessionId != currentSession ||
            state.MaxHealth <= 0 ||
            state.Health < 0 || state.Health > state.MaxHealth ||
            state.PublicScore < 0)
            return false;

        if (entries.TryGetValue(state.PlayerId, out Entry old))
        {
            if (state.SpawnGeneration < old.Generation)
                return false;

            if (state.SpawnGeneration == old.Generation &&
                state.Revision <= old.Revision)
                return false;
        }

        entries[state.PlayerId] = new Entry
        {
            Generation = state.SpawnGeneration,
            Revision = state.Revision,
            Alive = true,
            Snapshot = state
        };

        return true;
    }

    public bool Despawn(
        ulong sessionId, ulong playerId,
        uint generation, ulong revision)
    {
        if (!hasSession || sessionId != currentSession)
            return false;

        if (entries.TryGetValue(playerId, out Entry old))
        {
            if (generation < old.Generation)
                return false;

            if (generation == old.Generation &&
                revision <= old.Revision)
                return false;
        }

        // Tombstone: nhớ phiên bản đã despawn để gói cũ
        // không làm nhân vật sống lại trên client.
        entries[playerId] = new Entry
        {
            Generation = generation,
            Revision = revision,
            Alive = false
        };

        return true;
    }

    public bool TryGet(
        ulong playerId, out PublicPlayerSnapshot snapshot)
    {
        if (IsReady &&
            entries.TryGetValue(playerId, out Entry e) &&
            e.Alive)
        {
            snapshot = e.Snapshot;
            return true;
        }

        snapshot = default;
        return false;
    }

    public void EndSession()
    {
        entries.Clear();
        hasSession = false;
        initialStateReady = false;
    }
}
```

**Điểm phải hiểu:**

1. `Apply` kiểm tra `SessionId` trước tiên: trạng thái của trận cũ **không được nhập vào trận mới**.
2. Cùng một entity generation, `Revision` thấp hoặc bằng bản đã thấy bị từ chối. Điều này chặn packet trùng và packet đến muộn.
3. `Despawn` tạo **tombstone**: nếu nhân vật đã chết/despawn ở revision 9, gói position/HP revision 8 đến sau không thể làm nhân vật “sống lại”.
4. Một `SpawnGeneration` mới có thể hợp lệ dù `Revision` bắt đầu lại từ 1. Server phải quản lý generation **không tái sử dụng sai** trong cùng session.
5. `TryGet` chỉ trả state sau khi full snapshot đầu tiên đã được áp đầy đủ; UI không coi “chưa đồng bộ” là HP = 0.
6. Bản này không chứa prediction, interpolation hoặc network transport. Nó bảo vệ **định danh và trật tự snapshot**, không tự đảm bảo gameplay authority.

Trong project thật, **network adapter phải gate các delta trong khi full snapshot đang được tải**, hoặc dùng watermark/sequence của snapshot ban đầu; gọi `FinishInitialState` khi còn thiếu phần snapshot sẽ làm client hiện trạng thái chưa đầy đủ. Nếu server tick/revision có khả năng wrap, phiên/generation phải quy định cách so mới; không dùng phép so `<=` mãi với bộ đếm wrap không có quy tắc.

**Quy mô/lifetime:** tombstone tồn tại cho tới khi kết thúc phiên trong ví dụ. Nếu match tạo hàng triệu entity, cần chính sách garbage-collect tombstone chỉ sau khi biết không còn packet cũ có thể đến, hoặc thay bằng ID không tái sử dụng trong cùng phiên. Đây là quyết định giao thức, không đơn giản là `entries.Clear()` sau mỗi despawn.

## 5. Ví dụ MonoBehaviour: trạng thái trình bày local tách khỏi replica

Trên prefab player, nên tách **visual của nhân vật người khác** khỏi **camera/UI chỉ thuộc người chơi hiện tại**. Một client có thể tạo cùng prefab network cho nhiều player, nhưng **chỉ một instance local** được kích hoạt điều khiển camera và HUD riêng.

### 5.1. LocalPlayerView.cs

```csharp
using UnityEngine;

public sealed class LocalPlayerView : MonoBehaviour
{
    [SerializeField] private Camera localCamera;
    [SerializeField] private GameObject localHudRoot;
    [SerializeField, Range(0.1f, 5f)]
    private float cameraSensitivity = 1f;
    [SerializeField] private bool showDamageNumbers = true;

    private bool isLocalOwner;

    public void ConfigureOwnership(bool belongsToThisClient)
    {
        isLocalOwner = belongsToThisClient;

        if (localCamera != null)
            localCamera.enabled = isLocalOwner;

        if (localHudRoot != null)
            localHudRoot.SetActive(isLocalOwner);
    }

    public void SetLocalPreferences(
        float sensitivity, bool damageNumbers)
    {
        // Chỉ ảnh hưởng trình bày/input trên client này.
        cameraSensitivity = Mathf.Clamp(sensitivity, 0.1f, 5f);
        showDamageNumbers = damageNumbers;

        // Các camera/input/UI controllers local đọc dữ liệu này.
        // Không phát RPC/NetworkVariable cho hai preference.
    }

    public float CameraSensitivity => cameraSensitivity;
    public bool ShowDamageNumbers => showDamageNumbers;

    private void OnDisable()
    {
        if (localCamera != null)
            localCamera.enabled = false;
    }
}
```

`ConfigureOwnership` được gọi **khi network object đã xác định owner/local identity**. Đừng chỉ dựa vào `Awake()` rồi tự đoán GameObject nào là local player: ở thời điểm đó nhiều network library chưa gắn ownership. Nếu object được pool/tái dùng, phải gọi lại `ConfigureOwnership` theo lần spawn mới.

**Lưu ý về GameObject UI:** đây là object hiển thị local không cần `NetworkObject` riêng. Nếu game đang dùng split-screen hoặc nhiều local users trên một máy, mỗi local player có camera/UI/thiết bị input riêng; quy tắc “chỉ một camera local” sẽ cần sửa theo kiến trúc split-screen.

### 5.2. Adapter với Netcode for GameObjects

Với **Unity Netcode for GameObjects phiên bản có `NetworkBehaviour` và `NetworkVariable<T>`**, khái niệm có thể ánh xạ như sau:

- `NetworkBehaviour.IsOwner`: xác định client có sở hữu network object đó không; dùng để bật input/camera/HUD đúng owner.
- `IsServer`: xác định có đang chạy vai trò server không; chỉ server thay authoritative health/state khi áp dụng quyền ghi server.
- `NetworkVariable<T>` với cấu hình **read/write permissions** phù hợp: đồng bộ state. Một field public như HP có thể đọc ở mọi client quan tâm; field riêng tư phải có quyền đọc owner hoặc cơ chế gửi riêng khác.
- RPC client→server: gửi **yêu cầu gameplay**, không coi tham số do client nhập là kết quả chính thức; server validate sender, distance, cooldown và quyền thao tác.
- Cơ chế spawning/observer/interest management: chỉ gửi entity hoặc state cho client cần nhìn thấy khi thư viện/pipeline hỗ trợ.

Ví dụ rút gọn về field và lifecycle, dùng ký hiệu phổ biến của NGO; **cần kiểm tra package/namespace/constructor theo bản NGO đang cài**:

```csharp
using Unity.Netcode;
using UnityEngine;

public sealed class NetworkHealthExample : NetworkBehaviour
{
    private readonly NetworkVariable<int> health =
        new NetworkVariable<int>(
            100,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    [SerializeField] private LocalPlayerView playerView;

    public override void OnNetworkSpawn()
    {
        // Ownership lúc network spawn, không dự đoán từ Awake.
        if (playerView != null)
            playerView.ConfigureOwnership(IsOwner);

        health.OnValueChanged += OnHealthChanged;
        OnHealthChanged(health.Value, health.Value);
    }

    public override void OnNetworkDespawn()
    {
        health.OnValueChanged -= OnHealthChanged;

        if (playerView != null)
            playerView.ConfigureOwnership(false);
    }

    // Chỉ gọi từ simulation/validation ở phía server.
    public void ApplyServerValidatedDamage(int amount)
    {
        if (!IsServer || amount <= 0)
            return;

        health.Value = Mathf.Max(0, health.Value - amount);
    }

    private void OnHealthChanged(int previous, int current)
    {
        // Gửi current tới presenter/UI phù hợp.
        // Không để client tự đặt health.Value.
    }
}
```

**Không coi method `ApplyServerValidatedDamage` là bộ chống gian lận**: nó kiểm tra vai trò server, nhưng người gọi trên server vẫn phải kiểm tra hit/đòn đánh và quyền của client đã yêu cầu trước khi gọi. Khi server có HP authoritative, **client không cần ghi ngược** để cập nhật giao diện; nó chỉ đọc state mới và hiển thị.

NGO là **một ví dụ triển khai**, không phải yêu cầu của DOD/network architecture. Với NGO phiên bản khác hoặc Mirror/Photon/custom transport, API attribute/RPC/network variables khác; quy tắc **local-only vs authoritative shared** vẫn giữ nguyên.

## 6. Trạng thái dự đoán không phải shared truth

Game bắn súng hoặc action thường cần **local player phản hồi ngay** trong khi server xác nhận chậm hơn một round trip. Client có thể dự đoán kết quả di chuyển, sau đó dùng server state để hiệu chỉnh.

```text
Client local                       Server
  Input tick 501 ───────────────────► validate + simulate
  Predicted position (501)
  Input tick 502 ───────────────────►
  Predicted position (502)
  ◄──── state authoritative + ack(501)
  Reconcile tại tick 501
  Replay input tick 502
```

Trong ví dụ ấy có **hai phiên bản vị trí cùng tồn tại**:

- `predictedPosition`: phục vụ phản hồi **local**, có thể sửa khi sai.
- `authoritativePosition`: kết quả server xác nhận, được chuyển thành snapshot cho những client khác quan tâm.

Đừng ghi đè vị trí authoritative của server bằng client predicted position như thể nó là nguồn sự thật. Đừng so state server tick 501 với vị trí predicted **tick 502** rồi gọi đó là sai lệch cùng thời điểm; phải so đúng tick và replay các input chưa được ack.

Với nhân vật remote, client thường dùng **snapshot interpolation** có trì hoãn hiển thị để chống jitter. Đây là **presentation local** từ shared snapshots; nội suy Transform không đồng nghĩa thay đổi HP/vị trí có thẩm quyền trên server. Với teleport hoặc respawn, reset interpolation buffer thay vì lerp xuyên tường.

### 6.1. Một thay đổi local có cần RPC không?

Dùng phép thử đơn giản:

- Nếu A đổi độ nhạy chuột và B không cần biết: **không RPC**.
- Nếu A muốn đi về bên phải: gửi **input command** theo tick cho server; local prediction chạy trên A.
- Nếu A nhặt vật phẩm: gửi **request**; server xác nhận inventory và item despawn, rồi replicate đúng người nhận.
- Nếu A đang mở tab “Kỹ năng”: chỉ local UI; trừ khi game có cơ chế người khác xem trạng thái tương tác đó theo thiết kế.
- Nếu A bấm “Ready” ở lobby: server xác thực owner và phase, đổi **shared ready status**; người khác cần nhìn thấy.
- Nếu A chọn cách sắp xếp inventory trên màn hình: thứ tự **hiển thị local** có thể khác danh sách vật phẩm authoritative.

Không phải mọi state local đều “không được lưu”. Player preferences có thể lưu vào `PlayerPrefs` hoặc hệ thống cài đặt local phù hợp; chúng **vẫn local**, không thành state trận chia sẻ. Đồng bộ preference giữa thiết bị bằng account backend là một sản phẩm khác và cần chính sách riêng.

## 7. Bảo vệ vòng đời state khi spawn, despawn và reconnect

### 7.1. Spawn và late join

Khi client mới vào giữa trận, server cần cho nó biết **state hiện tại**: map/scene, cửa đã mở, HP boss, điểm đội, các network entities đang tồn tại. Chỉ phát những **event quá khứ** không đủ để tái tạo thế giới. Một quy trình thường là:

1. Client xác thực và nhận `SessionId`, world/scene generation, server time/tick theo giao thức.
2. Server gửi **full snapshot** hoặc một state baseline đủ để reconstruct các entity có liên quan.
3. Client tạo/bind prefab, áp state theo ID + generation và chỉ công khai UI “Ready” khi snapshot thiết yếu đã hoàn tất.
4. Sau đó nhận **delta** và snapshot định kỳ; cơ chế mạng giải quyết thứ tự với baseline, seq/tick và event cần thiết.
5. Không áp delta tham chiếu tới baseline chưa nhận. Dùng ack/resync theo transport.

**Scene object có sẵn** và **network-spawned object** có quy tắc lifetime khác nhau tùy thư viện. Đừng gắn một script vừa mang local camera vừa server-only inventory vào mọi prefab rồi hy vọng `OnEnable` tự chọn đúng role.

### 7.2. Despawn, pool và dữ liệu đã lỗi thời

Có thể có hai gói đến sai thứ tự:

```text
Gói 1: Enemy #42 HP=80, generation=5, revision=8
Gói 2: Enemy #42 despawn, generation=5, revision=9
Sau đó gói 1 mới tới
```

Nếu client chỉ dùng `Dictionary<id, health>` không kiểm tra revision, enemy #42 có thể **xuất hiện lại**. Tombstone trong `PublicPlayerReplicaStore` ngăn trường hợp này.

Nếu pool tái sử dụng ID #42 cho enemy mới **generation=6**, snapshot mới được chấp nhận theo quy tắc generation; snapshot generation=5 phải bị loại. Nếu chỉ kiểm tra `Transform != null`, lỗi vẫn có thể xảy ra vì object pooled được tái sử dụng mà không bị Destroy.

### 7.3. Ngắt mạng và kết nối lại

Reconnect không có nghĩa chỉ mở lại socket:

- Xác thực session/ownership, tránh client tự khai identity.
- Nhận full authoritative state/baseline và thông tin thế hệ session.
- **Xóa local predicted history** không còn phù hợp, reset remote interpolation buffers và các event listener liên quan tới world cũ.
- Khôi phục **private state** từ server/backend đúng recipient; không lấy private inventory của người khác từ cache.
- Tạo/bind lại camera local, Input System action maps, HUD và scene objects khi đã có local ownership.
- Với thao tác pending như nhặt vật phẩm/mua hàng, truy vấn kết quả theo **operation ID** để không gửi lại và áp đôi một giao dịch.
- Khi session hết hạn, đưa về lobby/menu theo UX đã thiết kế; không giả vờ vẫn chơi tiếp bằng snapshot cũ.

**Phân biệt dữ liệu bền vững:** mở cửa trong một match có thể chỉ sống tới khi trận kết thúc; sở hữu vật phẩm tài khoản có thể phải commit ở backend. NetworkVariable hay snapshot trong RAM **không phải cơ chế lưu bền vững tự động**.

## 8. Kiểm thử phân tách local và shared trên nhiều client

Một số lỗi chỉ thấy khi có **hai client thật** chứ không thể thấy khi thử host tự chơi. Dùng test scene có hai prefab player, cửa, boss dummy, HUD và log rõ ai là owner/server.

### 8.1. Ma trận kiểm thử

| Test | Hành động | Kỳ vọng |
| --- | --- | --- |
| Local settings | A tăng volume, đổi sensitivity | Chỉ A đổi, B không nhận update mạng cho setting đó |
| Local camera | A và B di chuyển camera độc lập | Mỗi client chỉ bật camera/HUD của local player của mình |
| Shared door | A yêu cầu mở cửa với chìa hợp lệ | Server xác nhận; A và B cùng thấy cửa mở |
| Denied door | B không có chìa hoặc đứng quá xa vẫn gửi request | Server từ chối; cửa không đổi trên bất cứ client nào |
| Concurrent pickup | A và B gửi request nhặt cùng item | Server chỉ chấp nhận theo chính sách một lần; không nhân đôi inventory |
| Owner-only inventory | A mở túi; B ở cùng trận | B không nhận item metadata bí mật nếu không có quyền |
| Late join | C vào sau khi cửa mở, boss còn 60 HP | C đọc state hiện tại, không cần replay mọi RPC quá khứ |
| Out-of-order packet | Snapshot revision 8 đến sau revision 9 | Replica bỏ gói cũ, không rollback HP |
| Despawn + reuse | Entity #42 bị xóa và dùng lại generation mới | Gói generation cũ không hồi sinh đối tượng |
| Reconnect | A mất mạng rồi join lại trận | Reset session/baseline đúng, không mang UI/prediction cũ |
| Host và remote | Làm cùng thao tác ở cả hai phía | Không phụ thuộc may mắn vào `IsServer` và `IsOwner` cùng true trên host |
| Dedicated server | Server chạy không camera/audio UI | Gameplay authority vẫn vận hành đúng |
| Scene change | Đổi Dungeon → Lobby → Dungeon | Không giữ delegate/Transform/network object của scene cũ |
| Packet loss/jitter | Tiêm loss/reorder theo profile test | State quan trọng khôi phục được, UI không tự biến pending thành success |

**Đo cả hiệu năng:** số bytes/s replicate theo client, số entities, tốc độ snapshot, CPU serialize/deserialise, GC Alloc trong callback và p95 frame time. Đồng bộ 30 field không cần thiết lên 50 clients có thể gây lãng phí lớn dù scene vẫn trông đúng.

### 8.2. Unit test cho replica store

Ví dụ dùng NUnit và Unity Test Framework, đặt trong **test assembly** có reference đến runtime code:

```csharp
using NUnit.Framework;

public sealed class PublicPlayerReplicaStoreTests
{
    [Test]
    public void OldPacketsAndOldSpawn_AreRejected()
    {
        var store = new PublicPlayerReplicaStore();
        store.BeginSession(serverSessionId: 100);

        var v8 = new PublicPlayerSnapshot(
            100, 42, 5, 8, 80, 100, 10);
        var v9 = new PublicPlayerSnapshot(
            100, 42, 5, 9, 60, 100, 10);

        Assert.IsTrue(store.Apply(v8));
        Assert.IsTrue(store.Apply(v9));
        Assert.IsFalse(store.Apply(v8)); // Packet cũ.

        Assert.IsTrue(store.Despawn(100, 42, 5, 10));
        Assert.IsFalse(store.Apply(v9)); // Không hồi sinh.

        var nextSpawn = new PublicPlayerSnapshot(
            100, 42, 6, 1, 100, 100, 0);

        Assert.IsTrue(store.Apply(nextSpawn));
        store.FinishInitialState();

        Assert.IsTrue(store.TryGet(
            42, out PublicPlayerSnapshot current));
        Assert.AreEqual((uint)6, current.SpawnGeneration);
        Assert.AreEqual(100, current.Health);

        // Dữ liệu phiên cũ sau reconnect không được áp.
        store.BeginSession(serverSessionId: 200);
        Assert.IsFalse(store.Apply(nextSpawn));
    }

    [Test]
    public void InitialStateMustFinishBeforePresenting()
    {
        var store = new PublicPlayerReplicaStore();
        store.BeginSession(55);
        Assert.IsTrue(store.Apply(
            new PublicPlayerSnapshot(
                55, 7, 1, 1, 50, 100, 0)));

        Assert.IsFalse(store.TryGet(7, out _));

        store.FinishInitialState();
        Assert.IsTrue(store.TryGet(
            7, out PublicPlayerSnapshot snapshot));
        Assert.AreEqual(50, snapshot.Health);
    }
}
```

Test chứng minh **quy tắc thứ tự và session** trong bộ nhớ client, không chứng minh network library đã truyền payload đúng người nhận hoặc server validate mọi request. Cần thêm Play Mode/integration tests với hai player/network processes và quyền visibility thật.

### 8.3. Chẩn đoán khi client lệch trạng thái

Khi B thấy boss còn 60 HP nhưng A thấy 80:

1. Ghi `SessionId`, entity ID, spawn generation, revision/tick và HP của **server**, A và B tại thời điểm lỗi.
2. Kiểm tra server **đã commit** authoritative change chưa hay chỉ A đang hiện predicted UI.
3. Kiểm tra replication **scope/observer/owner-only read permissions**: B có được phép và đang subscribe nhận đúng entity không?
4. Kiểm tra gói cũ bị áp sau gói mới, delta thiếu baseline hoặc callback unsubscribe sau scene change.
5. Kiểm tra GameObject prefab có **hai nguồn ghi** vào cùng field, ví dụ `Update` local đè lại value nhận qua network.
6. Nếu gặp host-only bug, tái hiện với **remote client và dedicated server**; xem logic role/ownership ở thời điểm network spawn.
7. Sửa nguồn dữ liệu/authority và chạy regression, không chỉ gửi thêm RPC liên tục để “ép B bằng A”.

Đừng dùng `Debug.Log` trong mỗi `Update` trên bản phát hành. Log theo sự kiện, revision hoặc lỗi, và không để lộ token/inventory bí mật trong diagnostic gửi tới client khác.

## 9. Bài thực hành: phân loại và đồng bộ trận co-op

### 9.1. Dữ kiện

Game `DungeonRaid` dùng server authoritative, ba client A, B và C. Ban đầu A và B ở trong match; C có thể **join muộn**. Một cánh cửa ở scene Dungeon có trạng thái `isOpen = false`, boss có `Health = 100`, A đang có **một chìa khóa** trong inventory riêng.

Các sự kiện diễn ra:

- A đổi độ nhạy camera từ 1,0 sang 1,8 và tắt âm thanh thông báo local.
- A gửi request mở cửa; server kiểm tra chìa khóa và khoảng cách, chấp nhận rồi đổi `isOpen = true`.
- A có nút UI “Mở cửa” sáng trong **0,2 giây**.
- Server cập nhật boss HP từ 100 xuống 70, gửi state entity #9 `generation=3, revision=12`; một packet cũ của cùng entity `revision=11` với HP=85 đến sau.
- Enemy #42 `generation=5` bị despawn tại revision 10; packet revision 9 đến trễ. Sau đó server spawn enemy mới với ID #42, `generation=6, revision=1`.
- C join sau khi cửa đã mở và boss HP=70.
- A mất mạng rồi reconnect sang session mới; transport báo kết nối thành công nhưng client vẫn có snapshot của session trước.

**Yêu cầu:**

1. Phân loại camera sensitivity, tắt âm thanh, UI nút sáng, yêu cầu mở cửa, trạng thái cửa, boss HP, inventory chìa khóa và enemy despawn thành nhóm local/pending/shared/private/server authoritative.
2. Vì sao thay đổi độ nhạy camera không cần RPC, nhưng mở cửa cần request để server xét quyền?
3. Khi C join muộn, tối thiểu phải nhận những trạng thái nào? Chỉ phát lại event “DoorOpened” có đủ không?
4. Trong hai gói HP boss revision 12 và 11, client phải chọn bản nào? Vì sao?
5. Khi ID #42 được tái dùng, cần so những trường nào để không áp kết quả của enemy cũ lên enemy mới?
6. A reconnect ở session khác nhưng giữ replica store cũ: cần làm gì trước khi tiếp tục hiển thị gameplay?
7. Nêu sáu ca test bao phủ host, remote, privacy, late join, packet reorder và reconnect.

### 9.2. Tự đối chiếu

**Câu 1.** Sensitivity và tắt âm thanh là **local-only**. Nút sáng 0,2 giây là **local presentation/pending**. Request mở cửa là **command** từ client; `isOpen = true` là **shared authoritative state**. Boss HP và enemy lifecycle là **shared authoritative state**. Inventory chìa khóa là **server authoritative nhưng chỉ replicate cho owner/recipient được phép**, không phát công khai.

**Câu 2.** Camera chỉ ảnh hưởng trải nghiệm của A; client khác không cần biết. Cửa ảnh hưởng map chung, inventory và quyền tương tác; server phải kiểm tra yêu cầu trước khi đổi state để tránh gian lận/lệch giữa clients.

**Câu 3.** C cần state hiện tại như `door.isOpen=true`, `boss.Health=70` và danh sách các entity còn tồn tại; không cần inventory bí mật của A. Chỉ event cũ không đảm bảo C tái tạo được world vì C đã bỏ lỡ thời điểm event phát.

**Câu 4.** Chọn `revision=12, HP=70` trong cùng session/generation. Gói `revision=11` đã cũ, không được ghi đè.

**Câu 5.** So `SessionId`, entity ID, `SpawnGeneration` và `Revision`. Despawn generation 5/revision 10 tạo tombstone; bản generation 5/revision 9 bị loại. Spawn generation 6/revision 1 hợp lệ theo giao thức, dù revision nhỏ hơn vì thuộc **đời mới**.

**Câu 6.** Đặt lại state của phiên trước, xác thực phiên mới, nhận full snapshot/baseline mới và chỉ hiện gameplay khi dữ liệu thiết yếu đã sẵn sàng. Reset prediction/interpolation và rebind camera/UI/network objects; không dùng session cũ để đoán state trận mới.

**Câu 7.** Ví dụ: A chỉnh sensitivity không ảnh hưởng B; remote B gửi request mở cửa trái phép bị từ chối; inventory A không lộ cho B/C; C late join thấy cửa/HP hiện tại; packet reorder không rollback HP hoặc hồi sinh enemy cũ; A reconnect không giữ replica cũ; dedicated server không yêu cầu UI; host không tự đi tắt logic quyền.

### 9.3. Tiêu chí hoàn thành

- Phân biệt được **local-only, local predicted/pending, shared public, shared owner-private và server-only** theo scope, authority và lifetime.
- Không nhầm **ownership** với **quyền ghi authoritative state**, không dùng UI visibility để bảo vệ dữ liệu bí mật.
- Thiết kế command → server validation → authoritative state → replication rõ ràng.
- Phân biệt **state/event/presentation**, có baseline cho late join và resync sau reconnect.
- Áp dụng session ID, spawn generation, revision/tick để chặn gói cũ và state của prefab đã despawn.
- Kiểm thử bằng hai client và server thật, bao gồm quyền đọc private state, host-only bug, packet reorder, scene reload và đo network overhead.

**Kết quả cần đạt:** người học tổ chức được trạng thái multiplayer của game Unity thành dữ liệu local, dữ liệu dự đoán và dữ liệu chia sẻ theo quyền rõ ràng; biết giới hạn nơi ghi, nơi đọc, cách đồng bộ và vòng đời của từng loại dữ liệu, xử lý join/despawn/reconnect mà không lệch world state, đồng thời bảo vệ dữ liệu riêng và kiểm chứng đúng đắn với nhiều client trên Player build.
