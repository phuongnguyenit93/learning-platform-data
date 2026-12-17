# Tải và dỡ các vùng bằng scene additive khi người chơi quay đầu ngay tại ranh giới trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, một trò chơi Unity được tổ chức bằng scene, GameObject, prefab, các hành vi C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi bản đồ lớn hơn khả năng giữ toàn bộ trong bộ nhớ, người phát triển thường chia thế giới thành nhiều **scene additive** và tải/dỡ vùng theo vị trí người chơi.

Bài thuộc chương **Địa hình và tải vùng chơi**, tập trung vào tình huống dễ gây lỗi nhất: **người chơi đến sát ranh giới vùng A–B, chạy sang B, lập tức quay đầu về A trong khi B đang tải hoặc A đang dỡ**. Nếu chỉ dùng một trigger “vào thì load, ra thì unload”, game có thể tải/dỡ liên tục (*thrashing*), xuất hiện khoảng trống địa hình, mất Collider, nhân đôi NPC hoặc chặn main thread khi giải phóng tài nguyên.

Sau bài, bạn có thể:

1. Thiết kế **Bootstrap/Persistent scene** chứa player, world state và hệ thống streaming, tách khỏi các scene vùng được tải bất đồng bộ.
2. Phân biệt `LoadSceneAsync(..., Additive)`, `UnloadSceneAsync(...)`, **scene loaded**, **content ready** và **asset memory released**.
3. Sử dụng **hai ngưỡng vào/ra** (*hysteresis*), **dwell time** và **minimum residency** để tránh rung vùng khi quay đầu.
4. Viết state machine có trạng thái `Unloaded → Loading → Loaded → Unloading`, lưu **ý định mong muốn mới nhất** và không giả định có thể hủy thao tác async đang chạy.
5. Tránh gọi lặp `LoadSceneAsync` cho cùng scene; tuần tự hóa thao tác để giảm đỉnh I/O và kích hoạt scene.
6. Thiết kế **vùng đệm an toàn** để player không bao giờ đứng trên Collider đã bị dỡ.
7. Tạo component C# tham khảo quản lý scene paths, khoảng cách trên XZ và thời gian tải/dỡ.
8. Tạo một **probe QA** cho đường chạy A → ranh giới → quay đầu → B, ghi log đúng sự kiện.
9. Giữ save/progression, quest state, vật phẩm và định danh đối tượng qua việc unload/reload vùng.
10. Kiểm tra Terrain seams, light probes, NavMesh, audio, physics, memory, CPU/GPU và tốc độ streaming trên thiết bị.
11. Ước tính **khoảng đệm tải**, thời gian di chuyển, peak memory và frame budget bằng dữ liệu đo.
12. Hoàn thành ma trận kiểm thử với các tình huống đảo hướng ngay trước, trong và sau thao tác async.

**Giới hạn:** bài dùng `UnityEngine.SceneManagement.SceneManager` và các scene nằm trong **Build Settings/Build Profiles**; Addressables scene loading là một workflow **khác** với cơ chế handle riêng. Tên menu, quản lý Build Profiles và một số hành vi runtime phụ thuộc phiên bản Unity. Code dưới đây là **mẫu học tập một player, một world streamer**; chưa phải hệ streaming production đầy đủ cho multiplayer, seamless open world quy mô lớn hay floating-origin vô hạn.

## 1. Tại sao ranh giới vùng là nơi streaming dễ hỏng nhất?

Giả sử thế giới chia thành các ô địa hình vuông:

```text
                  Bắc
           ┌─────────────┐
           │  Zone C     │
┌──────────┼─────────────┼──────────┐
│ Zone A   │  Zone B     │ Zone D   │
│ Player → │             │          │
└──────────┴─────────────┴──────────┘
                    Đông →
```

Khi player di chuyển từ A sang B, streamer nên **tải B trước**, rồi chỉ **dỡ A khi player đã ở đủ xa**. Nếu player quay lại chỉ sau 0,2 giây, A cần vẫn ở trạng thái sẵn sàng. Nếu A đã bắt đầu dỡ, streamer phải nhớ người chơi **đang cần A trở lại** và tải lại A sau khi thao tác dỡ hoàn tất.

Một phương án sai thường gặp:

```csharp
// Ví dụ PHẢN DIỆN: không dùng để streaming thực tế.
private void OnTriggerEnter(Collider other)
{
    if (other.CompareTag("Player"))
        SceneManager.LoadSceneAsync(
            "Zone_B", LoadSceneMode.Additive);
}

private void OnTriggerExit(Collider other)
{
    if (other.CompareTag("Player"))
        SceneManager.UnloadSceneAsync("Zone_B");
}
```

Đoạn này thiếu:

- Kiểm tra scene đã `Loaded`, `Loading`, `Unloading` hay chưa tồn tại.
- Cơ chế giải quyết **load chưa hoàn tất mà đã exit**.
- Hysteresis, debounce và thời gian giữ vùng.
- Giới hạn I/O và số lần thao tác bất đồng bộ đồng thời.
- Điều kiện an toàn cho collider, NavMesh và quest objects.
- Cách xử lý **player quay đầu trong khi dỡ**.
- Ghi nhận lỗi nếu build không chứa scene, hoặc operation trả `null`.

**Quy tắc:** trigger/vị trí chỉ cập nhật **nhu cầu** (*desired state*). Bộ quản lý streaming mới thực sự thực thi load/unload có điều kiện.

## 2. Scene additive khác việc đổi scene thông thường

| API/khái niệm | Ý nghĩa | Lưu ý quan trọng |
| --- | --- | --- |
| `LoadScene(scene, Single)` | Đổi scene theo chế độ Single | Không phù hợp để duy trì nhiều ô thế giới đã tải |
| `LoadSceneAsync(path, Additive)` | Nạp thêm scene mà không tự unload các scene khác | Cần giữ handle trạng thái và chờ completion |
| `UnloadSceneAsync(scene)` | Dỡ scene đang được nạp | Không được coi là đồng nghĩa lập tức trả toàn bộ bộ nhớ |
| `SceneManager.GetSceneByPath(path)` | Truy vấn scene tương ứng đường dẫn | Kiểm tra `IsValid()` và `isLoaded` |
| `SceneManager.GetActiveScene()` | Scene active dùng cho một số thao tác instantiate/lighting | Active không đồng nghĩa duy nhất scene đang loaded |
| `SceneManager.SetActiveScene(scene)` | Chuyển scene active | Không tự load/unload hay bảo đảm mọi gameplay object đi theo |
| `SceneManager.sceneLoaded` | Event scene đã load | Cần unsubscribe đúng vòng đời |
| `SceneManager.sceneUnloaded` | Event scene đã dỡ | Không chứng minh mọi asset đã được thu hồi |
| `Resources.UnloadUnusedAssets()` | Cố gắng giải phóng asset không còn được tham chiếu | Có thể gây spike; không gọi liên tục tại mỗi ranh giới |

### Additive không phải asset streaming hoàn chỉnh

Một scene additive chứa Terrain, MeshRenderers, Colliders, AudioSources và MonoBehaviours có thể được tải bằng SceneManager. Nhưng:

- Những **texture/material/shared assets** còn tham chiếu có thể tiếp tục tồn tại sau khi scene dỡ.
- AssetBundles/Addressables có **reference counting/handle lifetimes** và cách unload riêng.
- Các đối tượng được chuyển ra khỏi scene vùng bằng `DontDestroyOnLoad` hoặc Instantiate vào scene persistent có thể tiếp tục tồn tại.
- Việc scene `isLoaded` chỉ xác nhận scene đã kích hoạt theo API, **chưa chắc NavMesh, AI, shader warm-up hoặc backend data đã sẵn sàng cho gameplay**.

Nên tách ba khái niệm:

\[
SceneLoaded \neq GameplayReady \neq MemoryReclaimed
\]

Một gameplay gate nên cho player tiến vào chỉ khi **vùng đủ điều kiện vận hành**: collider/terrain sẵn sàng, object bindings hợp lệ và các hệ quan trọng hoàn tất initialization.

## 3. Kiến trúc scene: Bootstrap không bao giờ nằm trong ô bị dỡ

Đề xuất cấu trúc:

```text
Assets/Game/World/Scenes/
  00_Bootstrap.unity         [luôn tồn tại]
  Zone_A.unity              [additive]
  Zone_B.unity              [additive]
  Zone_C.unity              [additive]
  Zone_D.unity              [additive]

00_Bootstrap
├── GameSession
│   ├── PlayerRoot
│   ├── CameraRig
│   ├── Input/Interaction service
│   ├── Quest/Save/Inventory state
│   ├── WorldStreamingManager
│   └── WorldEventBus
├── ZoneProxyData
│   ├── Zone_A (bounds/path metadata)
│   ├── Zone_B
│   ├── Zone_C
│   └── Zone_D
└── Loading/Streaming UI

Zone_A
├── Terrain_A / floor / colliders
├── Static environment
├── Local NPC/props/spawn points
└── Optional zone-scoped audio and lights

Zone_B
├── Terrain_B / floor / colliders
├── Static environment
├── Local NPC/props/spawn points
└── Optional zone-scoped audio and lights
```

### Tại sao đặt streamer ở Bootstrap?

Nếu `WorldStreamingManager` nằm bên trong `Zone_A`, khi A bị dỡ thì chính bộ quản lý cũng biến mất. Nếu player/camera cũng nằm trong A, người chơi có thể bị Destroy trong khi vượt ranh giới. Hệ thống cần một **lifetime owner** độc lập với các vùng được stream.

**Nguyên tắc sở hữu:**

| Loại dữ liệu/đối tượng | Đặt ở đâu | Lý do |
| --- | --- | --- |
| Player và camera chính | Bootstrap/persistent GameSession | Không bị dỡ theo vùng |
| Streaming manager và zone registry | Bootstrap | Luôn nhận yêu cầu kể cả khi vùng đang unload |
| Quest/save/inventory | Persistent state + storage | Không mất tiến trình |
| Terrain/collider/vegetation của một ô | Scene của ô | Được load/unload cùng ô |
| NPC/loot local | Scene vùng với stable IDs | Cần restore state nếu trở lại |
| VFX/sound ambience local | Scene vùng hoặc pooling theo chính sách | Cleanup đúng vòng đời |
| Shared mesh/material/texture | Quản lý bằng asset dependency/handles | Có thể dùng chung nhiều vùng |
| Boundary placeholder/corridor | Persistent hoặc vùng lân cận bảo đảm luôn có | Tránh rơi qua thế giới trong khi load |

Cần có **một streamer duy nhất** điều phối. Không tạo bản sao ở mỗi scene được nạp.

## 4. Định nghĩa vùng bằng metadata độc lập với scene

Một scene chưa được load thì GameObject nằm trong scene đó **chưa tồn tại để truy cập**. Vì vậy không thể phụ thuộc vào `BoxCollider` của Zone_B để quyết định có nên tải chính Zone_B hay không.

Thay vào đó, Bootstrap giữ một danh sách metadata:

```text
Zone ID:            B
Scene path:         Assets/Game/World/Scenes/Zone_B.unity
World XZ center:    (200, 0)
World XZ size:      (200, 200)
Load distance:      25 m
Unload distance:    50 m
Outside dwell:      2 s
Min loaded time:    5 s
```

Các thông số là **giả định của bài lab**, không phải mặc định Unity. Code sau dùng bounds **axis-aligned** trên mặt phẳng XZ, không dùng khoảng cách 3D để tránh ảnh hưởng độ cao Terrain.

### Khoảng cách từ player đến hình chữ nhật vùng

Với center \((c_x,c_z)\), size \((w,h)\), player \((x,z)\):

\[
d_x=\max(|x-c_x|-w/2,0)
\]

\[
d_z=\max(|z-c_z|-h/2,0)
\]

\[
d=\sqrt{d_x^2+d_z^2}
\]

- Player nằm trong hình chữ nhật vùng: \(d=0\).
- Player ở ngoài một cạnh: \(d\) là khoảng cách ngắn nhất tới cạnh.
- Player ở ngoài một góc: \(d\) là khoảng cách chéo tới góc gần nhất.

Dùng metadata này **chỉ cho streaming demand**, không thay physics Collider. Nếu vùng xoay theo hướng khác hoặc có hình dạng đặc biệt, dùng hình học phù hợp hơn (oriented bounds, polygon hoặc graph portals) nhưng phải giữ dữ liệu trong Bootstrap.

## 5. Chống rung bằng hai ngưỡng khoảng cách

Thay vì cùng một ranh giới làm cả load và unload, dùng **hysteresis**:

- **Load distance** \(d_{in}=25\) m: khi player cách vùng **không quá 25 m**, đặt `desiredLoaded=true`.
- **Unload distance** \(d_{out}=50\) m: chỉ xét `desiredLoaded=false` khi player cách vùng **từ 50 m trở lên**.
- Trong **vùng đệm 25–50 m**, giữ nguyên nhu cầu trước đó.

```text
                         Distance to zone
Inside zone        0m        25m             50m           Far
───────────────────┼─────────┼───────────────┼──────────────→
Desired load        TRUE      |  HOLD STATE    |  consider unload
                                            only after dwell
```

Điều kiện bắt buộc:

\[
0 \le d_{in} < d_{out}
\]

### Ví dụ quay đầu liên tục

Player từ A tiến tới B:

1. Còn 25 m tới B: `desired(B)=true` → yêu cầu tải B.
2. Đến sát biên B, sau đó quay về A.
3. Khi cách B 10 m, 20 m rồi 30 m: vẫn giữ `desired(B)=true`.
4. Phải ra xa B **ít nhất 50 m**, duy trì đủ **dwell** rồi mới xét dỡ.
5. Nếu quay lại trong dải 25–50 m, timer unload bị reset; B vẫn được giữ.

Như vậy **một cú quay đầu sát ranh giới không gây dỡ ngay**.

### Hysteresis cũng giúp bảo vệ trước dao động cảm biến

Đầu vào vị trí có thể dao động do physics interpolation, va chạm ở mép, camera/player root update order hoặc thiết bị network correction. Hai ngưỡng giúp tránh hàng loạt yêu cầu load/unload khi d dao động quanh một giá trị.

## 6. Dwell time và minimum residency giải quyết gì?

**Hysteresis** giảm số lần đổi nhu cầu, nhưng chưa đủ nếu player chạy xa rất nhanh rồi quay lại. Thêm hai bộ hẹn giờ khác nhau:

1. **Outside dwell:** khoảng cách \(d\ge d_{out}\) phải **liên tục** trong ít nhất 2 giây mới đổi `desiredLoaded=false`.
2. **Minimum loaded time:** một scene sau khi load xong phải được giữ tối thiểu 5 giây trước khi cho phép unload, kể cả khi player đã đi xa.

### Trục thời gian minh họa

```text
t=0.0  B bắt đầu Load (player vừa tới ngưỡng 25m)
t=1.2  B Load hoàn tất; loadedAt=1.2; min residency tới t=6.2
t=1.6  Player chạy qua ranh giới rồi quay đầu về A
t=2.1  Player đi xa B 52m: bắt đầu outside dwell
t=3.2  Player quay lại, cách B 40m: reset dwell; B giữ Loaded
t=5.0  Player lại tới B: dùng scene đã Loaded, không load lại
t=8.0  Player ra xa 60m và không quay lại
t=10.0 Dwell 2s hoàn tất; min residency đã hết → Unload B
```

Nếu player chạy từ vùng B sang C rồi lại B trong 1 giây, minimum residency có thể tránh tải lại B ngay. Nhưng nếu cấu hình **quá dài**, bộ nhớ giữ nhiều scene không cần thiết. Vì vậy cần chọn giá trị bằng **dữ liệu hành vi người chơi, tải scene và memory budget**, không dùng cố định cho mọi trò chơi.

### Hai quy tắc bất biến

- **Không dỡ ngay tại ranh giới chuyển vùng.**
- **Không hy sinh đường đi an toàn của player để đạt mục tiêu tiết kiệm RAM.**

Khi memory pressure cao, có thể giảm cosmetic content hoặc giữ ít distant zones, nhưng **vùng đang chứa player và collider cần thiết** phải được bảo vệ.

## 7. State machine cho thao tác async không hủy được

SceneManager có thể trả `AsyncOperation` từ `LoadSceneAsync` và `UnloadSceneAsync`. Một thao tác đã bắt đầu thường **không có API hủy an toàn tức thì** chỉ vì player đổi hướng. Không nên gọi unload khi load đang dở rồi hy vọng API tự giải quyết.

### Trạng thái thực thi

```mermaid
stateDiagram-v2
    [*] --> Unloaded
    Unloaded --> Loading: desired = true
    Loading --> Loaded: load completed
    Loaded --> Unloading: desired = false and safe to release
    Unloading --> Unloaded: unload completed
    Loaded --> Loaded: desired = true
    Loading --> Loading: player reverses, only update desired
    Unloading --> Unloading: player reverses, only update desired
    Unloaded --> Loading: desired rechecked after unload
```

**Hai biến độc lập:**

- `desiredLoaded`: ý định **mới nhất** từ vị trí, hysteresis và dwell.
- `phase`: điều **thực sự đang diễn ra** với scene.

Các lựa chọn đúng khi đảo chiều:

| Phase hiện tại | Nhu cầu mới | Cách xử lý |
| --- | --- | --- |
| `Unloaded` | Loaded | Bắt đầu load khi đủ budget |
| `Loading` | Unloaded | Không cố cancel; đợi load xong, sau đó có thể unload nếu vẫn an toàn |
| `Loading` | Loaded | Tiếp tục load hiện tại, không gọi load lần hai |
| `Loaded` | Unloaded | Chờ dwell, residency và điều kiện an toàn, rồi unload |
| `Unloading` | Loaded | Không gọi load đồng thời ngay; đợi unload xong rồi load lại |
| `Unloading` | Unloaded | Chờ unload hoàn tất |
| `Loaded` | Loaded | Không làm gì, reuse scene đã có |
| `Unloaded` | Unloaded | Không làm gì |

**Hệ thống vận hành trên “ý định mới nhất”, không dựa vào thứ tự event Enter/Exit cũ.**

## 8. C# lab A — Bộ quản lý scene additive với hysteresis và hàng đợi

Mẫu dưới đây là **một streamer ở Bootstrap** dành cho một player. Nó:

- Dùng **scene path đầy đủ** (không phụ thuộc tên scene trùng).
- Xác minh scene đã được đưa vào Build Settings/Build Profiles hỗ trợ `Application.CanStreamedLevelBeLoaded`.
- Tính khoảng cách ngang từ player đến bounds của từng vùng.
- Đặt `desiredLoaded` theo hai ngưỡng và dwell.
- Giữ scene tối thiểu trong `minLoadedSeconds`.
- Chỉ cho phép **một scene operation đang chạy toàn cục**.
- **Ưu tiên load** vùng cần thiết trước unload vùng cũ.
- Đợi async completion rồi kiểm tra `Scene.isLoaded`.
- Có **retry cooldown** để tránh spam load lỗi mỗi frame.
- Khi player quay đầu giữa load/unload, không gọi operation đối nghịch cho đến khi operation cũ xong.

Tạo file `AdditiveWorldStreamer.cs` trong project thực hành:

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

public enum StreamZonePhase
{
    Unloaded,
    Loading,
    Loaded,
    Unloading
}

[Serializable]
public sealed class StreamZoneDefinition
{
    [Tooltip("Đường dẫn scene đầy đủ trong Build Settings.")]
    public string scenePath;

    [Tooltip("Tâm hình chữ nhật vùng trên world XZ.")]
    public Vector2 centerXZ;

    [Tooltip("Chiều rộng X và chiều sâu Z, tính bằng mét.")]
    public Vector2 sizeXZ = new Vector2(200f, 200f);

    [NonSerialized] public bool valid;
    [NonSerialized] public bool desiredLoaded;
    [NonSerialized] public StreamZonePhase phase;
    [NonSerialized] public float outsideSince;
    [NonSerialized] public float loadedAt;
    [NonSerialized] public float retryAt;
}

public sealed class AdditiveWorldStreamer : MonoBehaviour
{
    [Header("Persistent references")]
    [SerializeField] private Transform player;
    [SerializeField] private StreamZoneDefinition[] zones;

    [Header("Distance hysteresis (metres)")]
    [SerializeField, Min(0f)]
    private float loadDistance = 25f;

    [SerializeField, Min(0.01f)]
    private float unloadDistance = 50f;

    [Header("Timing (unscaled seconds)")]
    [SerializeField, Min(0f)]
    private float outsideDwellSeconds = 2f;

    [SerializeField, Min(0f)]
    private float minLoadedSeconds = 5f;

    [SerializeField, Min(0.01f)]
    private float pollIntervalSeconds = 0.2f;

    [SerializeField, Min(0f)]
    private float retryCooldownSeconds = 10f;

    private bool _operationInFlight;
    private float _nextPollAt;

    private void Awake()
    {
        if (player == null || zones == null ||
            zones.Length == 0 ||
            unloadDistance <= loadDistance)
        {
            Debug.LogError(
                "[STREAM] Invalid player, zones or thresholds.",
                this);
            enabled = false;
            return;
        }

        var uniquePaths =
            new HashSet<string>(StringComparer.Ordinal);

        foreach (StreamZoneDefinition zone in zones)
        {
            if (zone == null)
                continue;

            zone.valid =
                !string.IsNullOrWhiteSpace(zone.scenePath) &&
                zone.sizeXZ.x > 0f &&
                zone.sizeXZ.y > 0f &&
                uniquePaths.Add(zone.scenePath) &&
                Application.CanStreamedLevelBeLoaded(
                    zone.scenePath);

            if (!zone.valid)
            {
                Debug.LogError(
                    "[STREAM] Invalid zone metadata: " +
                    zone.scenePath, this);
                continue;
            }

            Scene existing =
                SceneManager.GetSceneByPath(zone.scenePath);

            bool alreadyLoaded =
                existing.IsValid() && existing.isLoaded;

            zone.phase = alreadyLoaded
                ? StreamZonePhase.Loaded
                : StreamZonePhase.Unloaded;

            zone.desiredLoaded = alreadyLoaded;
            zone.loadedAt = Time.unscaledTime;
            zone.outsideSince = -1f;
            zone.retryAt = 0f;
        }
    }

    private void Update()
    {
        if (Time.unscaledTime < _nextPollAt)
            return;

        _nextPollAt =
            Time.unscaledTime + pollIntervalSeconds;

        float now = Time.unscaledTime;

        // Luôn cập nhật ý định, kể cả khi
        // một AsyncOperation đang diễn ra.
        foreach (StreamZoneDefinition zone in zones)
        {
            if (zone != null && zone.valid)
                UpdateDemand(zone, now);
        }

        // Chỉ một load/unload toàn cục đang chạy.
        if (_operationInFlight)
            return;

        // Ưu tiên vùng người chơi cần tải.
        foreach (StreamZoneDefinition zone in zones)
        {
            if (zone == null || !zone.valid)
                continue;

            if (zone.desiredLoaded &&
                zone.phase == StreamZonePhase.Unloaded &&
                now >= zone.retryAt)
            {
                _operationInFlight = true;
                StartCoroutine(LoadZone(zone));
                return;
            }
        }

        // Khi không cần load, mới xét unload.
        foreach (StreamZoneDefinition zone in zones)
        {
            if (zone == null || !zone.valid)
                continue;

            bool pastMinimumResidency =
                now - zone.loadedAt >= minLoadedSeconds;

            if (!zone.desiredLoaded &&
                zone.phase == StreamZonePhase.Loaded &&
                pastMinimumResidency &&
                now >= zone.retryAt)
            {
                _operationInFlight = true;
                StartCoroutine(UnloadZone(zone));
                return;
            }
        }
    }

    private void UpdateDemand(
        StreamZoneDefinition zone, float now)
    {
        float distance = HorizontalDistance(
            player.position, zone.centerXZ, zone.sizeXZ);

        if (distance <= loadDistance)
        {
            // Quay lại gần vùng: giữ hoặc yêu cầu load.
            zone.desiredLoaded = true;
            zone.outsideSince = -1f;
        }
        else if (distance >= unloadDistance)
        {
            if (zone.outsideSince < 0f)
                zone.outsideSince = now;

            // Chỉ dỡ nếu đã ở xa liên tục đủ lâu.
            if (now - zone.outsideSince >=
                outsideDwellSeconds)
            {
                zone.desiredLoaded = false;
            }
        }
        else
        {
            // Dải hysteresis: giữ ý định cũ,
            // nhưng hủy đếm dwell.
            zone.outsideSince = -1f;
        }
    }

    private static float HorizontalDistance(
        Vector3 position, Vector2 center, Vector2 size)
    {
        float dx = Mathf.Max(
            Mathf.Abs(position.x - center.x) -
                size.x * 0.5f, 0f);

        float dz = Mathf.Max(
            Mathf.Abs(position.z - center.y) -
                size.y * 0.5f, 0f);

        return Mathf.Sqrt(dx * dx + dz * dz);
    }

    private IEnumerator LoadZone(
        StreamZoneDefinition zone)
    {
        zone.phase = StreamZonePhase.Loading;
        float started = Time.unscaledTime;

        Debug.Log("[STREAM] LOAD START " +
            zone.scenePath, this);

        AsyncOperation operation = null;

        try
        {
            operation = SceneManager.LoadSceneAsync(
                zone.scenePath, LoadSceneMode.Additive);
        }
        catch (Exception exception)
        {
            Debug.LogError(
                "[STREAM] LOAD ERROR " +
                zone.scenePath + " " +
                exception.GetType().Name, this);
        }

        if (operation == null)
        {
            zone.phase = StreamZonePhase.Unloaded;
            zone.retryAt =
                Time.unscaledTime + retryCooldownSeconds;
            _operationInFlight = false;
            yield break;
        }

        yield return operation;

        Scene scene =
            SceneManager.GetSceneByPath(zone.scenePath);

        if (scene.IsValid() && scene.isLoaded)
        {
            zone.phase = StreamZonePhase.Loaded;
            zone.loadedAt = Time.unscaledTime;

            Debug.Log(
                "[STREAM] LOAD DONE " +
                zone.scenePath +
                " durationSec=" +
                (Time.unscaledTime - started)
                    .ToString("F3"), this);
        }
        else
        {
            zone.phase = StreamZonePhase.Unloaded;
            zone.retryAt =
                Time.unscaledTime + retryCooldownSeconds;

            Debug.LogError(
                "[STREAM] LOAD FAILED " +
                zone.scenePath, this);
        }

        // Không tự unload ngay trong coroutine:
        // Update sẽ đọc lại desired mới nhất
        // và kiểm tra minimum residency.
        _operationInFlight = false;
    }

    private IEnumerator UnloadZone(
        StreamZoneDefinition zone)
    {
        zone.phase = StreamZonePhase.Unloading;
        float started = Time.unscaledTime;

        Scene scene =
            SceneManager.GetSceneByPath(zone.scenePath);

        if (!scene.IsValid() || !scene.isLoaded)
        {
            zone.phase = StreamZonePhase.Unloaded;
            _operationInFlight = false;
            yield break;
        }

        Debug.Log("[STREAM] UNLOAD START " +
            zone.scenePath, this);

        AsyncOperation operation = null;

        try
        {
            operation = SceneManager.UnloadSceneAsync(scene);
        }
        catch (Exception exception)
        {
            Debug.LogError(
                "[STREAM] UNLOAD ERROR " +
                zone.scenePath + " " +
                exception.GetType().Name, this);
        }

        if (operation == null)
        {
            zone.phase = StreamZonePhase.Loaded;
            zone.retryAt =
                Time.unscaledTime + retryCooldownSeconds;
            _operationInFlight = false;
            yield break;
        }

        yield return operation;

        Scene after =
            SceneManager.GetSceneByPath(zone.scenePath);

        if (!after.IsValid() || !after.isLoaded)
        {
            zone.phase = StreamZonePhase.Unloaded;

            Debug.Log(
                "[STREAM] UNLOAD DONE " +
                zone.scenePath +
                " durationSec=" +
                (Time.unscaledTime - started)
                    .ToString("F3"), this);
        }
        else
        {
            zone.phase = StreamZonePhase.Loaded;
            zone.retryAt =
                Time.unscaledTime + retryCooldownSeconds;

            Debug.LogError(
                "[STREAM] UNLOAD FAILED " +
                zone.scenePath, this);
        }

        // Player có thể đã quay lại khi đang unload.
        // Update thấy desiredLoaded=true rồi nạp lại.
        _operationInFlight = false;
    }
}
```

### Cấu hình trong Inspector

1. Đặt script trên `WorldStreamingManager` thuộc **Bootstrap scene**, không nằm trong Zone_A/B.
2. Gán Transform `PlayerRoot` persistent vào `player`.
3. Tạo `zones` có một entry cho mỗi scene additive, sử dụng đường dẫn **đầy đủ và chính xác** như `Assets/Game/World/Scenes/Zone_B.unity`.
4. Nhập `centerXZ` và `sizeXZ` theo world grid thực; không lấy kích thước MeshRenderer bounds của một đối tượng chưa được load.
5. Đặt `loadDistance = 25`, `unloadDistance = 50`, `outsideDwellSeconds = 2`, `minLoadedSeconds = 5`, `pollIntervalSeconds = 0.2`.
6. Đưa tất cả scene vùng vào cấu hình build của target đang thử, bảo đảm `Application.CanStreamedLevelBeLoaded(scenePath)` trả true.
7. Mở Bootstrap khi chạy game; không làm một scene vùng thành Active scene rồi dỡ mà không có quy tắc.
8. Chạy sang B, quay đầu liên tục, xem log `LOAD START/DONE` và `UNLOAD START/DONE`.
9. Đảm bảo không có ngoại lệ hoặc cảnh báo `Invalid zone metadata` trước khi đánh giá hiệu năng.
10. Thử một scene path sai trên **bản sao QA**: streamer báo lỗi và không gọi load lặp theo frame.

### Hành vi của code này

- `UpdateDemand` vẫn chạy khi `_operationInFlight=true`, nên player quay đầu **không mất tín hiệu**.
- `LoadZone` và `UnloadZone` **chỉ bắt đầu một lần**, vì scheduler chỉ xử lý phase phù hợp và đặt cờ bận.
- Sau load nếu player đã chạy xa, scene vẫn tồn tại ít nhất `minLoadedSeconds`; khi hết điều kiện nó mới dỡ.
- Nếu player quay lại **đang unload**, thao tác dỡ được phép kết thúc, rồi scheduler **tải lại** khi thấy nhu cầu mới.
- Tại một thời điểm có tối đa **một** scene operation do streamer này khởi động, giúp hạn chế tải đồng thời nhưng có thể tăng độ trễ khi nhiều vùng cần load cùng lúc.
- `SceneManager.LoadSceneAsync` không tự gán scene mới làm Active scene; việc đặt scene active được xử lý riêng khi thật sự cần.
- Log chỉ báo **scene-level completion**. Hệ thống chưa có `GameplayReady` handshake.
- `retryCooldownSeconds` ngăn spam ngay khi gọi API lỗi, nhưng **không có max retry count**; production cần circuit breaker/telemetry và fallback.

### Các giới hạn cần nâng cấp trước production

1. **Không có dự báo hướng/tốc độ**, chỉ dùng vị trí. Nhân vật di chuyển quá nhanh có thể đến vùng chưa load xong.
2. **Không có kiểm tra “player đang đứng trên scene này?”** trước unload ngoài khoảng cách bounds; hãy bổ sung occupancy/physics safety gate nếu map topology hoặc teleport phức tạp.
3. **Không có per-zone priority** ngoài thứ tự mảng; muốn ưu tiên vùng ngay trước hướng chạy, dùng time-to-boundary, visibility hoặc route graph.
4. **Không có queue memory budget** dựa trên kích thước assets; một operation global không bảo đảm peak RAM an toàn.
5. **Không có timeout/progress UI**. AsyncOperation có thể không hoàn tất theo dự kiến khi activation/backpressure gặp vấn đề; phải có watchdog và kênh báo lỗi.
6. **Không quản lý global light probes, NavMesh, Terrain neighbors, Addressables handles** sau mỗi load.
7. **Không kiểm tra scene đã được hệ khác load/unload ngoài manager** sau Awake. Production cần một owner thống nhất và event synchronization.
8. **Không tự dừng/recover coroutine an toàn** nếu chính GameObject manager bị disable/destroy giữa thao tác. Giữ owner persistent và thiết kế shutdown policy riêng.
9. **Không tránh conflict với nhiều người chơi**. Nếu mỗi player cần nhiều vùng khác nhau, `desiredLoaded` là union theo all players hoặc stream theo server/client policy.
10. **Không đảm bảo deadline vùng sẵn sàng**; khi tốc độ cao/teleport, cần gate, preload xa hơn hoặc chờ để tránh rơi.
11. **Không dỡ textures/materials được giữ bởi nơi khác**; memory reclaim phải đo bằng Profiler và quản lý resource lifetime riêng.

Bài lab cố ý minh bạch giới hạn thay vì tuyên bố một coroutine là hệ open-world streaming hoàn chỉnh.

## 9. C# lab B — Đường chạy QA “tiến → quay đầu → quay lại”

Dễ nhất để kiểm tra hysteresis là cho một **proxy Transform** (không phải Player vật lý thực tế) di chuyển qua các mốc cố định, ghi các scene transitions. Hãy đặt các waypoint **trong Bootstrap**, vì waypoint nằm trong Zone_B sẽ bị Destroy khi B chưa load.

Tạo `BoundaryTurnbackProbe.cs`:

```csharp
using UnityEngine;

public sealed class BoundaryTurnbackProbe : MonoBehaviour
{
    [SerializeField]
    private Transform streamingPositionProxy;

    [SerializeField]
    private Transform[] waypoints;

    [SerializeField, Min(0.1f)]
    private float speedMetresPerSecond = 10f;

    [SerializeField, Min(0f)]
    private float pauseAtWaypointSeconds = 0.3f;

    [SerializeField]
    private bool runProbe;

    private int _nextWaypoint;
    private float _continueAt;

    private void OnEnable()
    {
        _nextWaypoint = 0;
        _continueAt = 0f;
    }

    private void Update()
    {
        if (!runProbe || streamingPositionProxy == null ||
            waypoints == null || waypoints.Length == 0)
        {
            return;
        }

        if (Time.unscaledTime < _continueAt)
            return;

        Transform waypoint =
            waypoints[_nextWaypoint];

        if (waypoint == null)
            return;

        Vector3 target = waypoint.position;

        streamingPositionProxy.position =
            Vector3.MoveTowards(
                streamingPositionProxy.position,
                target,
                speedMetresPerSecond *
                    Time.unscaledDeltaTime);

        if (Vector3.Distance(
            streamingPositionProxy.position,
            target) <= 0.05f)
        {
            Debug.Log(
                "[TURNBACK-QA] Reached waypoint " +
                _nextWaypoint +
                " at t=" +
                Time.unscaledTime.ToString("F2"),
                this);

            _nextWaypoint =
                (_nextWaypoint + 1) %
                waypoints.Length;

            _continueAt =
                Time.unscaledTime +
                pauseAtWaypointSeconds;
        }
    }
}
```

### Cấu hình đường đi mẫu

```text
Waypoint 0: sâu trong A
Waypoint 1: còn cách B 20 m
Waypoint 2: đi vào B 3 m
Waypoint 3: quay ngược về A 35 m
Waypoint 4: quay lại B 10 m
Waypoint 5: đi xa B hơn 50 m và ở đó >= 2 s
Waypoint 6: quay về B sau khi thấy unload
```

**Lưu ý:** `pauseAtWaypointSeconds` áp cho tất cả waypoint; để kiểm tra “ở xa >= 2 giây”, dùng một điểm dừng giữ lâu hơn hoặc dừng probe thủ công. Với đường đi dọc cùng trục, các waypoint trên giúp tạo test nhanh–chậm theo tốc độ. Vùng A/B phải được đặt phù hợp để waypoint mô tả đúng khoảng cách hình học; đừng lấy các con số “20 m, 35 m” làm world positions cố định.

### Ranh giới của probe

- Probe di chuyển Transform trực tiếp; nó **không mô phỏng chính xác** Rigidbody collisions, CharacterController, animation root motion, input prediction hoặc network correction.
- Chỉ dùng để test **demand/state machine**, tránh gửi Transform này vào hệ gameplay production.
- Khi cần test player thực, dùng đường di chuyển bằng **CharacterController.Move/Rigidbody.MovePosition** hoặc input replay thích hợp và đo physic contacts.
- Khi dùng proxy, có thể đặt nó là **GameObject riêng** và gán streamer.`player` vào proxy; không ghi đè PlayerRoot đang có controller thật.
- Dùng log scene transitions để thấy hiện tượng thrashing, không chỉ nhìn màu Terrain.
- Không đánh PASS kiểm tra Collider/physics thực chỉ từ probe này.

## 10. Vì sao không dùng `allowSceneActivation=false` để “hủy” tải?

Unity `AsyncOperation.allowSceneActivation` có thể trì hoãn **giai đoạn kích hoạt scene** trong một số workflow. Tuy nhiên, nếu giữ false, tiến độ có thể dừng quanh 0,9 và **các AsyncOperation khác có thể bị chặn trong hàng đợi**, tùy phiên bản/quy trình.

Ví dụ **phản diện**:

```csharp
var load = SceneManager.LoadSceneAsync(
    path, LoadSceneMode.Additive);

load.allowSceneActivation = false;

// Không có chiến lược activate/cancel:
// operation có thể treo ở ~0.9, cản unload khác.
```

Không coi `allowSceneActivation=false` là API “tải 90% rồi hủy dễ dàng”. Nếu muốn prefetch, cần quản lý:

- Khi nào được phép activate?
- Khi player quay đầu, **vùng đang chờ activation** có tiếp tục chiếm memory/queue?
- Có thao tác load/unload nào khác cần chạy không?
- Điều gì xảy ra khi timeout hoặc scene không còn mong muốn?
- Loading screen/progress nên mô tả progress 0–0,9 và activation như thế nào?

Với bài lab, **để activation theo mặc định**, đợi completion và dùng `desiredLoaded` quyết định bước sau. Điều này đơn giản và ít race hơn so với một bộ prefetch chưa có chính sách giải phóng rõ.

## 11. Tránh hố địa hình: loaded không đồng nghĩa an toàn để bước qua

Tình huống nguy hiểm:

1. Player đang ở mép Zone_A.
2. Zone_B đang `Loading`, collider chưa được kích hoạt.
3. Player đi vượt biên A sang vùng trống.
4. A được dỡ sớm hoặc B chưa có collider → player rơi xuyên “thế giới”.

### Các phương án bảo vệ

| Phương án | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Load trước bằng khoảng đệm** | Vùng B bắt đầu nạp khi player còn cách xa | Tăng memory residency |
| **Persistent safety corridor** | Lớp sàn/Collider nối vùng luôn tồn tại | Có thể thêm draw/physics cost |
| **Boundary gate** | Ngăn player đi qua trước khi B ready | Có thể gây cảm giác chờ |
| **Proxy terrain / low-detail mesh** | Mesh/collider tối thiểu thay thế trong lúc load | Cần đồng bộ hình học/switching |
| **Prefetch theo vận tốc** | Tăng load distance khi player chạy nhanh | Dự đoán sai khi quay đầu |
| **Velocity-aware priority** | Ưu tiên B theo hướng di chuyển | Phức tạp hơn distance-only |
| **Teleport transition screen** | Chuyển có chủ đích khi zone chưa ready | Không thật sự seamless |
| **World graph dependency** | Giữ A/B cùng resident khi đi qua cổng/hẻm | Tăng bộ nhớ ở các nút chuyển |

**Bộ quản lý trong mục 8 chưa tự bảo đảm physical safety.** Trong scene thật, cần ít nhất **prefetch đủ xa hoặc boundary gate có thể kiểm tra `GameplayReady`**.

### Thêm cờ readiness có ý nghĩa

`Scene.isLoaded` có thể true nhưng hệ sau còn đang:

- Link Terrain neighbors.
- Rebuild/enable NavMesh links.
- Khởi tạo NPC/AI spawners.
- Đăng ký World object IDs.
- Hoàn tất Addressables phụ thuộc riêng.
- Warm-up shader/VFX cho đoạn chuyển.
- Kết nối quest/interaction services.

Nên có giao thức:

```text
Unloaded
  → Loading
  → SceneLoaded
  → BindSystems
  → GameplayReady
  → CanCrossBoundary
```

Nếu hệ thống không có bước này, **đừng cho player băng qua chỉ vì `AsyncOperation.isDone`** khi những dependency thiết yếu chưa được khởi tạo.

## 12. Xử lý người chơi quay đầu trong các thời điểm khó

### Trường hợp A — Quay đầu khi B mới bắt đầu tải

```text
t=0.0: Player gần B → desired(B)=true; phase(B)=Loading
t=0.2: Player quay lại A; desired(B) có thể vẫn true do hysteresis
t=0.8: Player cách B > 50 m; bắt đầu outside dwell
t=1.2: Load B hoàn tất → phase(B)=Loaded
t=2.8: Player vẫn xa > 50m → desired(B)=false
t=6.2: Qua min loaded time → unload B
```

Không gọi `UnloadSceneAsync(B)` ở `t=0.8` khi B chưa load xong. **Đợi completion** rồi tính lại dựa trên ý định mới.

### Trường hợp B — Quay đầu khi A vừa bắt đầu dỡ

```text
t=0.0: A xa và đủ dwell → phase(A)=Unloading
t=0.1: Player quay đầu về A
t=0.5: Player vào load band của A → desired(A)=true
t=0.9: Unload A hoàn tất → phase(A)=Unloaded
t=1.0: Streamer thấy desired(A)=true → bắt đầu Load A
t=2.3: A Loaded → tiếp tục gameplay nếu GameplayReady
```

Mẫu giải quyết **đúng thứ tự trạng thái**, nhưng có thể có khoảng trống **0,9–2,3s** nếu player đủ nhanh. Vì vậy phải có **safety corridor/gate**, ưu tiên load A trở lại và xem min-residency/dwell có đặt quá ngắn không.

### Trường hợp C — Player đứng dao động quanh ranh giới

Một chuỗi vị trí cách B: `23, 26, 22, 28, 25, 30, 24 m`.

- B vào ngưỡng load từ 23 m.
- Các vị trí 26–30 m **không** vượt 50 m, nên `desired(B)` tiếp tục true.
- Không có unload B chỉ vì player rời ngưỡng 25 m.
- Bộ loader không tạo nhiều `LoadSceneAsync` cho cùng path.

### Trường hợp D — Player teleport sang vùng D

Teleport là bước nhảy không có thời gian prefetch. Khi position thay đổi từ A đến D:

- Streamer có thể chưa biết D cần thiết cho tới lần poll tiếp theo.
- D bắt đầu load, nhưng player có thể đã nằm trên vùng chưa có collider.
- Cần **explicit pre-teleport request + load/ready gate**, sau đó mới đặt player vào D.
- Không dùng riêng ngưỡng khoảng cách cho fast travel/respawn.

### Trường hợp E — Người chơi dừng ở sát mép B rất lâu

Khi cách B 18 m, B giữ Loaded dù player không đi vào. Đây là **đánh đổi có chủ đích**: giữ headroom khi player bất ngờ chuyển hướng. Nếu vùng này quá nặng, dùng distant LOD/proxy content hoặc policy khác theo memory budget — **không ép unload** ở sát mép rồi để player thấy loading pop-in.

## 13. Dữ liệu lưu, NPC và object pooling qua unload/reload

Một scene vùng được dỡ sẽ Destroy những scene objects thuộc vùng đó. Khi player quay lại, scene load lại từ asset, không tự khôi phục mọi thay đổi runtime.

### Ví dụ lỗi gameplay

- NPC quest ở Zone_B đã được người chơi cứu; sau khi quay về A rồi lại B, NPC lại “chưa được cứu”.
- Một rương đã mở ở B lại đóng và phát thưởng lần nữa.
- Một pickup đã nhặt xuất hiện lại.
- Một cánh cửa đã mở đóng trở lại.
- Enemy boss đã chết được spawn lại mà không có respawn rule.

### Tách định nghĩa và tiến trình

| Dữ liệu | Nơi sở hữu | Cách phục hồi |
| --- | --- | --- |
| Prefab/NPC definition | Asset/scene B | Tải mỗi khi B loaded |
| `npc_blacksmith_01` trạng thái cứu | World save store, stable ID | Apply khi B ready |
| `chest_b_003` đã mở | Save state + anti-duplicate policy | Không cấp thưởng lại |
| `ore_pickup_b_020` đã nhặt | World state/spawn system | Không spawn lại nếu one-shot |
| Enemy respawn timer | Gameplay state theo thiết kế | Recompute/resume sau unload |
| Ambient particles/audio | Scene hoặc pool đúng scope | Start/stop khi zone ready/unload |
| Persistent quest progress | GameSession | Không bị Destroy khi unload B |

**Không lưu runtime state trong ScriptableObject asset shared của scene** rồi kỳ vọng an toàn xuyên restart; dùng runtime state/serializable save data với IDs ổn định và versioned schema.

### State migration trước unload

Trước khi dỡ, service vùng có thể cần:

1. Dừng/flush những thao tác gameplay vùng đang thực hiện.
2. Hủy hoặc chuyển ownership của nhiệm vụ dài hạn.
3. Snapshot local runtime objects vào world state store.
4. Đảm bảo player không còn đứng trên floor/collider vùng đó.
5. Ngắt event subscriptions tới object sắp Destroy.
6. Unregister spatial/nav/interaction references.
7. Chờ những lưu trữ/bảo vệ dữ liệu cần thiết đã hoàn tất trước khi unload.

**Không gọi `UnloadSceneAsync` sau một snapshot lỗi rồi giả định dữ liệu đã an toàn**. Nếu dữ liệu có giá trị người chơi thật, cần save/commit contract và phương án phục hồi.

## 14. Terrain, seam, lighting và NavMesh giữa các vùng

Tải additive scene chỉ giải quyết **vòng đời scene**, không tự giải quyết mọi đường nối hình học.

### Terrain tiles

- Các ô Terrain kế nhau phải có **heightmap edge heights** tương thích, scale và offset đúng.
- Khi load thêm hoặc unload bớt Terrain, cập nhật quan hệ hàng xóm, ví dụ `Terrain.SetNeighbors` theo phiên bản/hệ tổ chức Terrain.
- Kiểm tra **Terrain LOD transition**, vegetation details, tree billboards và far-distance proxies.
- Cảnh A/B có thể dùng chung textures/terrain layers; tránh duplicate bundles/texture residency.
- Nếu Terrain collider A bị dỡ lúc player còn đứng trên mép A, physics có thể mất support. **Guard bằng vị trí/occupancy**.

### Lighting và reflection

- Baked lighting/lightmaps/light probes giữa các additive scenes cần workflow bake/authoring tương thích.
- Khi bổ sung hoặc tháo scene có light probes, có thể cần **tái xây/tetrahedralize** dữ liệu probe tùy pipeline/version; thực hiện ngoài frame nhạy cảm khi có thể.
- Lightmap indices, reflection probes, global volumes và skybox có thể thay khi scene active hoặc khi một vùng bị dỡ.
- Nếu nhiều vùng chứa Directional Light chính hoặc AudioListener/Camera, có thể gây **double lighting/audio**, không phải chỉ tăng memory.

### NavMesh và AI

- Một NPC đi từ A sang B có thể gặp **đường NavMesh bị cắt** nếu vùng B chưa ready.
- Cần xây hoặc nạp NavMeshData theo zone, nối biên bằng OffMeshLinks/links nếu phù hợp.
- AI path queries cần biết zone nào tồn tại; không ra lệnh đuổi theo target nằm trên vùng chưa load mà thiếu fallback.
- Nếu dỡ A trong khi agent ở A, nó có thể bị mất bề mặt điều hướng hoặc bị Destroy.
- Với AI sống lâu xuyên vùng, cân nhắc persistent entity + zone-local representation hoặc serialization/respawn rõ.

### Audio và VFX

- Âm thanh môi trường A/B nên cross-fade tại seam; unload scene không luôn tạo fade mượt.
- Particle systems có thể còn tail; nếu bị Destroy trực tiếp dễ pop. Cho lifecycle chuyển tiếp riêng hoặc giữ proxy.
- Không để mỗi zone prefab có AudioListener hoặc global EventSystem mới.
- Cinemachine virtual cameras, post-processing volumes và camera stacks phải có priority/ownership rõ.

## 15. Tối ưu thứ tự load/unload và tài nguyên

Mẫu mục 8 **ưu tiên load trước**, rồi unload. Lý do: người chơi đang tiến gần vùng B thì tính liên tục gameplay quan trọng hơn việc dỡ một vùng A xa thêm vài giây.

Tuy vậy, không nên giữ tất cả vùng Loaded vô hạn.

### Trade-off

| Chính sách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Load ưu tiên, unload sau | Ít lỗ hổng ở ranh giới | Peak RAM có thể tăng |
| Unload ưu tiên | Giảm bộ nhớ nhanh | Có thể chậm load vùng player sắp tới |
| Nhiều load đồng thời | Tăng tốc trong điều kiện I/O tốt | Burst CPU, IO, activation và peak RAM |
| Chỉ một operation | Dễ kiểm soát race/memory | Queue delay khi tới ngã tư có 3–4 vùng |
| Dwell dài | Ít thrash | Memory residency lớn |
| Dwell ngắn | Dỡ nhanh | Dễ phải tải lại khi đảo hướng |
| Preload theo velocity | Giảm chờ khi chạy nhanh | Tăng tải sai hướng khi quay đầu |

### Đề xuất mở rộng production

1. Tạo **priority queue** theo `estimatedTimeToBoundary`, player velocity và route accessibility.
2. Có budget giới hạn `maxLoadedZones`, `maxConcurrentLoads` và **peak memory** theo từng platform.
3. Phân biệt **zone geometry critical** với cosmetics/decoration; ưu tiên collider/terrain cho gameplay.
4. Dùng proxy LOD/safety corridor nếu scene thật chưa ready.
5. Khi unload, snapshot state/cleanup callbacks rồi mới release scene.
6. Sau thao tác, đo memory và load duration; điều chỉnh thresholds bằng **p95/p99** chứ không chỉ trung bình.
7. Khi nhiều người chơi, tính union của resident zones theo camera/player relevant; client/server khác nhau có thể cần chính sách khác.
8. Khi world quá rộng so với tọa độ float, áp dụng **floating origin** có đồng bộ metadata bounds/spawn và physics.
9. Không unload vùng đang chứa Player/AI critical dù một heuristic distance bị sai.
10. Có graceful fallback khi scene file không tồn tại hoặc device thiếu RAM.

## 16. Additive SceneManager và Addressables Scenes: không trộn handle

Nếu nội dung vùng đang nằm trong **Build Settings**, có thể dùng `SceneManager.LoadSceneAsync(path, LoadSceneMode.Additive)` như mẫu.

Nếu dùng **Addressables scene assets**, workflow thường sử dụng:

- `Addressables.LoadSceneAsync(key, LoadSceneMode.Additive, ...)`.
- Giữ đúng **AsyncOperationHandle<SceneInstance>` hoặc SceneInstance/handle type theo package.
- `Addressables.UnloadSceneAsync(handle/SceneInstance, ...)` tương ứng.
- Release dependencies/handles theo ownership và API đúng phiên bản.

Không làm điều này:

```csharp
// PHẢN DIỆN: không dùng SceneManager để dỡ
// thay cho Addressables handle đã sở hữu scene.
var addressableHandle = Addressables.LoadSceneAsync(
    "world/zone-b", LoadSceneMode.Additive);

// ... sau đó gọi UnloadSceneAsync bằng scene name
// mà quên quản lý Addressables handle/dependencies.
```

**Quy tắc:** nguồn nào load scene thì **owner đó phải quản unload/release** đúng API. Nếu dự án có cả SceneManager scenes và Addressables scenes, tạo **adapter/interface riêng** cho mỗi loại để giữ state machine/hysteresis giống nhau nhưng operation handles khác nhau.

### Memory khác nhau thế nào?

- Dỡ scene xóa GameObjects thuộc scene đó, nhưng **shared assets** có thể vẫn còn do tham chiếu nơi khác.
- Addressables quản lý reference counts/dependencies theo handle lifecycle; unload scene không có nghĩa mọi bundle đã được thu hồi.
- `Resources.UnloadUnusedAssets` có thể giải phóng một số unused assets nhưng thường gây spike; **không gọi ở mỗi lần quay đầu**.
- Memory Profiler trên Player cần kiểm tra native objects, textures, meshes, buffers, managed heap và loaded AssetBundles chứ không chỉ `SceneManager.sceneCount`.

## 17. Hiệu năng: tải bất đồng bộ vẫn có thể giật

`LoadSceneAsync` tránh chặn toàn bộ quy trình trong một lệnh đồng bộ, nhưng Unity vẫn phải **deserialize, instantiate, Awake/OnEnable, physics register, GPU resource upload và activation**.

### Các nguồn spike thường gặp

| Giai đoạn | Tác động | Cách đo |
| --- | --- | --- |
| File/asset I/O | Đọc dữ liệu từ đĩa/flash | Profiler/OS I/O |
| Deserialize | Parse Unity serialized objects | CPU timeline |
| Instantiate/activation | Nhiều GameObjects và `Awake/OnEnable` | Main Thread spikes |
| Physics registration | Colliders, Rigidbody, NavMesh updates | Physics Profiler |
| Texture/mesh upload | GPU memory và upload bandwidth | GPU/Memory Profiler |
| Shader warm-up | First-use shader variants | CPU/GPU frame spikes |
| Scene binding | Player/world state/NPC/nav registration | Custom markers |
| Unload cleanup | OnDisable/OnDestroy/event cleanup | CPU timeline |
| Unused assets reclaim | Memory release nếu chạy | CPU spike/GC/memory |
| Frame pacing | Chờ GPU/VSync/IO | Frame time p95/p99 |

### Cách ghi số liệu

Với mỗi operation, nên lưu:

- `operationId`, `scenePath`, `target build ID`.
- `requestedAt`, `startedAt`, `completedAt`.
- `desiredLoaded` tại thời điểm bắt đầu và hoàn tất.
- Số lượng load/unload/redo trong một cửa sổ.
- Frame time p50/p95/p99 **trước/trong/sau streaming**.
- CPU Main, Render Thread, GPU Frame (nếu hỗ trợ).
- Memory before/peak/after và Texture/Mesh usage.
- Số scene loaded, I/O bytes và GC spikes.
- Số lần player chạm **safety gate/void/địa hình chưa ready**.
- Thời gian bật gate, nếu có.

**Không lấy riêng “AsyncOperation.isDone trong 1,2 s” làm bằng chứng game không giật.** Nó có thể đã làm một frame mất 40 ms tại activation, dù duration tổng 1,2 s.

## 18. Tính khoảng đệm tải từ tốc độ player và p95

Một thiết kế streaming cần trả lời: **còn bao nhiêu thời gian để tải vùng trước khi player tới mép?**

Giả sử số liệu **giả định** trên thiết bị mục tiêu:

- Tốc độ chạy tối đa thường gặp: **10 m/s**.
- Thời gian tải và activation p95 của Zone_B: **1,7 s**.
- Thời gian binding/GameplayReady thêm: **0,3 s**.
- Safety margin cho polling/dao động: **0,4 s**.
- `loadDistance = 25 m` từ mép Zone_B.

### Thời gian đi tới mép

\[
T_{lead} = \frac{d_{in}}{v}
=\frac{25\ \text{m}}{10\ \text{m/s}}
=2{,}5\ \text{s}
\]

### Tổng thời gian cần chuẩn bị theo giả định

\[
T_{required} = 1{,}7+0{,}3+0{,}4
=2{,}4\ \text{s}
\]

Vậy 2,5 s > 2,4 s, có khoảng dư:

\[
2{,}5-2{,}4=0{,}1\ \text{s}
\]

**0,1 giây rất mỏng**; p95 không bảo đảm mọi lần tải đều kịp và còn có queue delay nếu một operation khác chạy trước. Có thể dùng `loadDistance` lớn hơn hoặc gate/terrain proxy.

### Nếu player tăng tốc tới 16 m/s

\[
T_{lead}=\frac{25}{16}
=1{,}5625\ \text{s}
\]

Khoảng này **nhỏ hơn 2,4 s** nên có nguy cơ player tới B khi scene chưa ready.

Khoảng cách tối thiểu lý thuyết:

\[
d_{required}=v\times T_{required}
=16\times2{,}4
=38{,}4\ \text{m}
\]

Cần xét **ít nhất hơn 38,4 m** cho mức p95 giả định, cộng thêm queue/địa hình/camera nhìn xa và margin mới; có thể chọn **45–50 m** rồi đo lại RAM/visual pop-in.

### Vì sao không chỉ tăng loadDistance mãi?

Vùng tải sớm hơn sẽ tồn tại lâu hơn, giữ texture/collider/AI trong RAM. Nếu có 3–4 zone ở ngã tư, peak memory có thể vượt giới hạn thiết bị. Khoảng đệm phải được cân đối giữa **deadline, memory, frame spikes, player speed và fallback**.

## 19. Ước lượng peak memory khi giữ hai bên ranh giới

Ví dụ bộ nhớ **giả định**:

- Bootstrap + persistent player + shared systems: **240 MiB**.
- Mỗi Zone_A/B/C khi loaded thêm khoảng **160 MiB** resident **không trùng lặp**.
- Hysteresis/min residency có thể khiến **A+B+C** cùng Loaded tại một ngã ba.
- Có thể cần thêm **temporary loading/activation overhead 70 MiB** trong lúc tải.
- Ngân sách tổng target cho những phần này là **800 MiB** (đặt riêng, chưa gồm toàn bộ OS/driver reservation).

### Một vùng

\[
240+160=400\ \text{MiB}
\]

### Hai vùng

\[
240+2\times160=560\ \text{MiB}
\]

### Ba vùng và overhead

\[
240+3\times160+70=790\ \text{MiB}
\]

Chỉ còn:

\[
800-790=10\ \text{MiB}
\]

**10 MiB dự phòng là quá mỏng** nếu chưa tính mọi thành phần ngoài mô hình, biến động GPU/driver, asset dependencies, network buffers và app allocations. Cần đo **peak real memory** trên thiết bị, không suy rằng 790 MiB chắc chắn an toàn.

### Những điều làm phép tính khác thực tế

- Texture/material dùng chung có thể chỉ resident một bản, không được cộng từng zone.
- Một zone có thể dùng nhiều memory hơn do Terrain detail, Lightmaps, collider và GPU buffers.
- Async loading có thể tăng peak trước khi unload cũ xong.
- Unload scene không nhất thiết trả ngay texture/native memory.
- Memory fragmentation, GC heap và platform graphics driver gây khác biệt.
- Có thể phải giữ một **safety corridor** thêm tài nguyên.
- Một vùng có thể preload nhưng chưa activate, tiêu thụ bộ nhớ theo cách khác.
- Camera ở biên có thể nhìn đồng thời 3–4 vùng, làm culling/overdraw tăng.

**Dùng Memory Profiler và device telemetry để kiểm tra**, không lấy 160 MiB như hằng số của mọi zone.

## 20. Chỉ số nhận diện thrashing khi quay đầu

Để biết streamer có “giữ vùng ổn định” hay không, cần đếm **operations** chứ không chỉ xem game còn chạy.

### Chỉ số đề xuất

| Chỉ số | Ý nghĩa | Kỳ vọng khi quay đầu sát ranh giới |
| --- | --- | --- |
| Loads per zone per traversal | Số load hoàn tất của vùng trong một lượt qua lại | Thường nên là **1** khi vùng được giữ |
| Unloads per zone | Số dỡ | Không có unload tức thì tại mép |
| Re-load within 5 s | Tải lại cùng zone quá sớm | Cần điều tra nếu lặp |
| Out-of-range dwell violations | Dỡ khi chưa đủ thời gian xa | **0** |
| Desired/phase conflicts | Desired=true nhưng phase=Unloading | Được phép tạm thời, phải hồi phục |
| Simultaneous scene ops | Số operation toàn cục đang chạy | ≤ 1 trong mẫu |
| Zone-ready latency p95 | Thời gian tới GameplayReady | Phải trong lead-time có margin |
| Boundary stalls | Số lần player bị gate chặn | Nên thấp và có UX |
| Missing-ground incidents | Player lọt qua địa hình chưa ready | **0** |
| Peak loaded zone count | Số ô cùng resident | Trong memory budget |
| Peak memory during transition | RAM/GPU memory cao nhất | Không vượt ngân sách |
| p95/p99 frame time during streaming | Độ giật trong lúc load/activate | Theo FPS target |

### Event log tối thiểu

```text
[STREAM] t=12.00 zone=B desired=true phase=Unloaded event=RequestLoad
[STREAM] t=12.03 zone=B phase=Loading event=LoadStart
[STREAM] t=13.25 zone=B phase=Loaded event=LoadDone duration=1.22s
[STREAM] t=13.80 zone=B desired=true event=PlayerReversedNearBoundary
[STREAM] t=18.40 zone=B desired=false event=FarDwellSatisfied
[STREAM] t=18.60 zone=B phase=Unloading event=UnloadStart
[STREAM] t=19.20 zone=B phase=Unloaded event=UnloadDone
```

Đây là **log minh họa**; script mục 8 hiện ghi `LOAD/UNLOAD START/DONE` nhưng **chưa ghi mọi thay đổi desired**. Muốn có báo cáo đầy đủ, mở rộng bằng event bus/structured logger và correlation ID trên cùng zone. Đừng log player position mỗi frame vào production gây tốn CPU/IO hoặc tiết lộ dữ liệu không cần thiết.

### Phân biệt “đỡ rung” và “ngầm che lỗi”

Một streamer có thể giảm số lần unload bằng cách **không bao giờ unload**. Đó không phải thành công nếu memory tăng vô hạn. Do đó phải theo dõi **cả thrashing rate và peak residency/memory**.

## 21. Ma trận kiểm thử WS-01 đến WS-32

Đặt máy kiểm thử có **Bootstrap + Zone_A + Zone_B + Zone_C**, metadata bounds đúng và player đi theo đường QA. Mỗi ca ghi build ID, Unity/platform version, world layout, values của hysteresis/dwell/residency và kết quả `PASS / FAIL / BLOCKED / NOT RUN`.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **WS-01** | Bootstrap khởi chạy không có Zone_B | Streamer vẫn tồn tại và xử lý vùng |
| **WS-02** | Scene path B thiếu trong build target | Lỗi cấu hình rõ, không spam load mỗi frame |
| **WS-03** | Hai metadata entries trỏ cùng path | Báo duplicate/không load hai lần |
| **WS-04** | `unloadDistance <= loadDistance` | Từ chối cấu hình không hợp lệ |
| **WS-05** | Player trong Zone_A | A được giữ loaded |
| **WS-06** | Player cách B đúng 25 m | `desired(B)=true`, nạp B nếu cần |
| **WS-07** | Player ở dải 25–50 m sau khi B đã cần | Giữ `desired(B)=true` |
| **WS-08** | Player ở dải 25–50 m khi B chưa từng cần | Không bắt đầu load chỉ vì vào dải |
| **WS-09** | Player cách B >= 50 m chưa đủ 2 s | Không unload vì dwell chưa đủ |
| **WS-10** | Player ra xa > 50 m đủ 2 s | Có thể đặt desired=false |
| **WS-11** | Player quay lại dải 25–50 m trước dwell | Hủy đếm dwell, không unload |
| **WS-12** | B vừa load xong chưa đủ 5 s | Không unload dù đã xa |
| **WS-13** | B qua min residency và đủ dwell | Unload đúng một lần |
| **WS-14** | Player quay đầu khi B đang Loading | Không gọi Unload đồng thời |
| **WS-15** | B load xong nhưng player đã đi xa | Lưu loadedAt và đợi safety policy rồi dỡ |
| **WS-16** | Player quay đầu trong lúc A đang Unloading | Sau unload xong, A được load lại khi desired=true |
| **WS-17** | Player dao động quanh ranh giới 10 lần | Không có chuỗi Load/Unload lặp từng frame |
| **WS-18** | A/B cùng cần tại biên | Cả hai có thể resident, không mất floor |
| **WS-19** | Cùng lúc B và C cần load | Tối đa một operation toàn cục trong mẫu |
| **WS-20** | Một scene load fail/return null | Retry cooldown và log lỗi, không kẹt scheduler |
| **WS-21** | Player tăng tốc tới 16 m/s | Prefetch/gate đủ để không vào vùng thiếu collider |
| **WS-22** | Fast travel đến D | Explicit prefetch/ready gate trước dịch chuyển |
| **WS-23** | Player đứng đúng seam giữa Terrain A/B | Collider liền và không rơi qua |
| **WS-24** | Terrain tile B load sau A | Neighbors/LOD/seam tương thích |
| **WS-25** | Additive light probes/NavMesh | Không mất lighting/path queries ở seam |
| **WS-26** | NPC/quest state trong B qua unload/reload | Restore bằng stable ID, không reset nhầm |
| **WS-27** | Pickup/rương đã thu trong B qua reload | Không cấp thưởng/thu hoạch lần hai trái luật |
| **WS-28** | Unload không còn listener/refs treo | Không MissingReferenceException hoặc callback trùng |
| **WS-29** | 3 zones resident tại ngã ba | Peak memory được đo và trong budget |
| **WS-30** | Streaming trên Android/target mobile | p95/p99 frame time và thermal đạt target |
| **WS-31** | Dùng Addressables scene thay vì Build scene | Handle được unload/release đúng owner |
| **WS-32** | Build Release-like trên thiết bị đích | Không chỉ PASS trong Editor Play Mode |

### Không đánh PASS dựa trên giả định

- `WS-21–WS-25` cần test **vật lý, geometry, lighting/nav** trên scene thực, không chỉ giá trị state.
- `WS-26–WS-28` cần test persistence/scene lifecycle với **QA save**, không gọi `Scene.isLoaded` rồi kết luận dữ liệu đã lưu.
- `WS-29–WS-32` cần Memory Profiler và Player trên target; nếu chưa có môi trường thì ghi **BLOCKED/NOT RUN**, không tự tạo số liệu.
- Code mẫu trong mục 8 **không bao gồm boundary gate**: chỉ được chấm WS-21/22 PASS nếu team đã triển khai và thử cơ chế bảo vệ phù hợp.
- Với Addressables, cần bài test handle ownership riêng, không dùng SceneManager callback như bằng chứng release resources.

### Mẫu báo cáo QA

```text
Run ID: stream-turnback-qa-01
Build ID / Platform: [ghi artifact đang chạy]
Scene paths: Zone_A, Zone_B, Zone_C
Hysteresis: load=25m; unload=50m
Outside dwell: 2s; minimum loaded: 5s
Player route: A → B edge → A → B → far
Load B start/done: [thời điểm]
Unload B start/done: [thời điểm]
Duplicate operations: [số]
Peak loaded zones: [số]
Peak memory / p95 frame: [số đo hợp lệ hoặc N/A]
Safety incidents: [số]
Outcome: PASS / FAIL / BLOCKED / NOT RUN
Evidence: Profiler capture / sanitized logs / video
```

## 22. Troubleshooting: lỗi khi đảo chiều tại mép vùng

| Triệu chứng | Nguyên nhân thường gặp | Bước điều tra |
| --- | --- | --- |
| Zone_B không tải | Path không có trong build, metadata sai | `CanStreamedLevelBeLoaded`, scene path, Build Profiles |
| A và B load/unload liên tục | Dùng một ngưỡng, thiếu dwell | Kiểm tra hysteresis và log desired |
| Quay đầu lúc đang Loading gây exception | Gọi Unload trước khi Load xong | State machine, chờ AsyncOperation completion |
| Unload đã chạy mà player quay về | Không re-evaluate desired sau unload | Lưu ý định mới nhất, queue load lại |
| Player rơi khỏi mép | Collider B chưa ready hoặc A dỡ sớm | Prefetch/gate/corridor, occupancy |
| Load mất 2 s nhưng có frame 60 ms | Activation/Awake/physics spikes | CPU Timeline, scene activation markers |
| FPS giảm khi đứng ở seam | Cùng render 2–3 vùng, overdraw/LOD | Culling, terrain LOD, GPU profiler |
| RAM tăng sau qua lại 20 lượt | Asset references/handles retained, pool không dọn | Memory Profiler, event refs, Addressables ownership |
| Mỗi lần vào B NPC quay về default | State để trong scene không restore | World state store, stable NPC IDs |
| Rương B phát thưởng lại | Object scene reload tạo state mặc định | Persist chest ID và transaction |
| Collider biên bị mất khi unload | Chính vùng chứa player bị dỡ | Physical safety gate/occupancy |
| Terrain B có khe trắng | Height edges/SetNeighbors/LOD | Tile topology và terrain settings |
| Lighting giật khi load B | Light probes/reflection/global volumes đổi | Lightmaps/probe updates và blending |
| AI path sang B fail | NavMeshData/links chưa ready | NavMesh lifecycle và GameplayReady |
| Âm thanh ambience bị cắt | AudioSource bị Destroy theo scene | Crossfade/persistent tail owner |
| LoadSceneAsync trả null | Path invalid hoặc operation không được cấp | Log config/error và retry cooldown |
| `allowSceneActivation=false` kẹt | Queue activation không được mở lại | Quản lý activation hoặc dùng mặc định |
| Không thể dỡ vì nhiều loads ưu tiên | Starvation do load priority/queue | Thêm fairness/memory budget |
| Đổi scene active gây spawn sai nơi | Instantiate không chỉ định owner scene | Dùng persistent owner/MoveGameObjectToScene |
| Đường đi QA không tái hiện bug | Probe teleport/đổi Transform, physics khác | Test CharacterController/rigidbody thực |
| Android giật mạnh hơn PC | Storage/thermal/GC/texture upload | Profile trên thiết bị thật |
| Unload gọi nhưng memory không giảm ngay | Shared assets còn tham chiếu | Memory Profiler, handle release, unused-assets policy |
| Scene loaded nhưng UI vẫn báo Loading | Readiness handshake chưa gửi | Tách SceneLoaded/GameplayReady |
| Một zone cùng lúc hai op | Nhiều hệ streamers hoặc race state | One owner/global operation gate |
| Teleport làm world trống | Distance-only không prefetch điểm đích | Pre-teleport ready gate |

**Trình tự chẩn đoán:** scene metadata/build paths → desired/phase transitions → AsyncOperation start/finish → player route/speed → collider/GameplayReady → world state persistence → memory/CPU/GPU evidence. Không tối ưu texture khi lỗi thực là **unload scene sai thứ tự**.

## 23. Bài tập tình huống

Một game thế giới mở của **GAME_UNITY** dùng các scene additive `Zone_A`, `Zone_B` và `Zone_C`. `00_Bootstrap` giữ player, camera, quest state và streaming manager. Mỗi zone là Terrain tile **200 m × 200 m**; người chơi có thể chạy qua biên và đảo hướng rất nhanh.

Cấu hình mẫu:

| Thông số | Giá trị |
| --- | ---: |
| `loadDistance` | 25 m |
| `unloadDistance` | 50 m |
| `outsideDwellSeconds` | 2 s |
| `minLoadedSeconds` | 5 s |
| `pollIntervalSeconds` | 0,2 s |
| Tốc độ chạy bình thường | 10 m/s |
| Tốc độ chạy tăng cường | 16 m/s |
| Load+activation p95 của B | 1,7 s |
| GameplayReady binding của B | 0,3 s |
| Margin/poll/dao động dự kiến | 0,4 s |
| Bootstrap memory | 240 MiB |
| Mỗi zone resident tăng | 160 MiB |
| Loading overhead tạm | 70 MiB |
| Budget giả định | 800 MiB |

Tình huống quan sát:

- Player ở A, đi tới còn 20 m đến B.
- B bắt đầu `Loading`; player sang B được 2 m rồi lập tức quay về A.
- Khi cách B 55 m, player quay lại ngay sau **1 giây**.
- Sau đó player đứng ở 30 m cách B một lúc trước khi đi vào B lần nữa.
- Một đợt khác, A đã bắt đầu `Unloading` thì player quay đầu và yêu cầu A trở lại.
- QA phát hiện Zone_B có một rương đã mở nhưng sau reload lại đầy.

### Câu hỏi

1. Vẽ state machine có `Unloaded, Loading, Loaded, Unloading` và biến `desiredLoaded`.
2. Giải thích vì sao không nên gọi `UnloadSceneAsync(B)` ngay khi player đổi hướng lúc B còn `Loading`.
3. Ở dải 25–50 m, `desiredLoaded` cần xử lý thế nào? Vì sao?
4. Player cách B 55 m trong 1 giây rồi quay lại: có đủ điều kiện unload theo dwell 2 giây không?
5. Khi B mới Loaded 3 giây nhưng player đã đi xa đủ lâu, có được unload với `minLoadedSeconds=5` không?
6. Nếu A đang `Unloading` mà player quay đầu, scheduler nên làm gì sau khi thao tác dỡ hoàn tất?
7. Vì sao **một operation toàn cục** giảm race nhưng có thể làm chậm prefetch ở ngã tư?
8. Tính lead-time khi `loadDistance=25m` và tốc độ 10 m/s.
9. Tính tổng thời gian cần chuẩn bị khi load p95=1,7 s, binding=0,3 s, margin=0,4 s.
10. Tính khoảng dư khi chạy 10 m/s và đánh giá an toàn.
11. Tính lead-time tại 16 m/s. Vì sao cấu hình 25 m không đủ theo dữ liệu giả định?
12. Tính loadDistance tối thiểu lý thuyết tại 16 m/s, chưa tính queue delay.
13. Tính memory với một zone, hai zones, ba zones và loading overhead.
14. Với budget 800 MiB, còn bao nhiêu dư trong tình huống ba zones+overhead?
15. Thiết kế đường probe A → ranh giới B → quay về A → B; đặt ít nhất 6 waypoints và expected load/unload transitions.
16. Đề xuất một cơ chế **GameplayReady** và physical gate để player không rơi qua sàn.
17. Sửa vấn đề rương phát thưởng trùng bằng stable object ID và world save state.
18. Nêu những lỗi ánh sáng/Terrain/NavMesh có thể xuất hiện khi load một scene additive cạnh vùng khác.
19. Chọn ít nhất 15 ca `WS-01–WS-32` và nêu điều kiện, expected/actual, evidence để quyết định PASS.
20. Nếu game chuyển sang Addressables scene loading, những nguyên tắc nào giữ nguyên và những API/handle nào phải đổi?

## 24. Đáp án tự đối chiếu

### A. State machine và việc quay đầu

- `Unloaded + desired=true` → load.
- `Loading + desired=false` → **không cancel**, đợi load hoàn tất; sau đó có thể unload nếu dwell/min-residency và safety đủ.
- `Loaded + desired=false` → xét unload khi ở xa và đã qua thời gian giữ tối thiểu.
- `Unloading + desired=true` → đợi unload xong; sau đó load lại nếu player vẫn cần.
- Nếu quay lại **dải hysteresis** thì giữ ý định cũ; chỉ đổi desired khi vào ngưỡng ≤25 m hoặc ra xa ≥50 m đủ 2 giây.
- Ở xa 55 m trong **1 giây** chưa đủ dwell 2 giây → chưa unload chỉ vì lần rời đó.
- Mới Loaded **3 giây** chưa đạt minimum residency 5 giây → chưa dỡ.

### B. Lead-time 10 m/s

\[
T_{lead}=\frac{25}{10}=2{,}5\text{ s}
\]

Thời gian chuẩn bị:

\[
T_{needed}=1{,}7+0{,}3+0{,}4
=2{,}4\text{ s}
\]

Dư:

\[
2{,}5-2{,}4=0{,}1\text{ s}
\]

**0,1 s rất nhỏ** và không đảm bảo tail latency hoặc queue delay. Nên tăng distance/fallback theo dữ liệu thiết bị.

### C. Lead-time 16 m/s

\[
T_{lead}=\frac{25}{16}
=1{,}5625\text{ s}
\]

Nhỏ hơn 2,4 s → **không đủ**. Khoảng cách lý thuyết:

\[
d=16\times2{,}4
=38{,}4\text{ m}
\]

Nên chọn lớn hơn mức 38,4 m để có dư và thêm readiness gate nếu cần, sau đó đo lại memory.

### D. Memory

- Bootstrap + một zone: \(240+160=400\) MiB.
- Bootstrap + hai zones: \(240+2\times160=560\) MiB.
- Bootstrap + ba zones + overhead: \(240+3\times160+70=790\) MiB.
- Budget 800 MiB, dư: \(800-790=10\) MiB.

Đây là mô hình giả định, **không chứng minh 10 MiB là đủ**. Phải đo peak native/graphics memory và tình trạng asset references.

### E. Rương reload và world state

Cần một `chestId` bất biến, ghi trạng thái `opened/rewardGranted` vào world state store khi người chơi mở. Khi Zone_B load lại, controller tra ID và khôi phục rương đã mở; không phát thưởng lần hai. Nếu multiplayer hoặc giao dịch có giá trị, phần thưởng phải được commit bởi authority với cơ chế chống cấp trùng.

### F. Unity scene và Addressables

Cả hai cách vẫn cần **hysteresis, dwell, state machine, serialization, physical safety và performance measurement**. Điểm đổi:

- SceneManager: `LoadSceneAsync(path, Additive)` và `UnloadSceneAsync(scene)`.
- Addressables: `Addressables.LoadSceneAsync(key, Additive, ...)` và `Addressables.UnloadSceneAsync` với đúng `AsyncOperationHandle<SceneInstance>`/SceneInstance.
- Không trộn ownership hoặc dỡ qua SceneManager rồi bỏ quên Addressables handles.

### G. Khi nào được đánh PASS?

Chỉ khi có evidence đúng loại: scene state logs cho race, PlayMode/Player collision test cho gap, QA save/reload cho rương, Memory/CPU/GPU capture trên thiết bị cho hiệu năng. Nếu chưa có Android device, không đánh `WS-30` PASS bằng số liệu desktop; ghi `NOT RUN/BLOCKED` và nêu khoảng trống.

## 25. Ghi nhớ

- **Scene additive giúp giữ nhiều vùng cùng loaded**, nhưng không tự biến thế giới thành một hệ streaming an toàn.
- **Bộ quản lý phải ở Bootstrap**, không sống trong vùng mà nó có thể unload.
- **Zone metadata phải tồn tại ngay cả khi scene vùng chưa loaded**, nên không phụ thuộc Collider/GameObject bên trong vùng đó để quyết định load.
- **Dùng hai ngưỡng load/unload**, dwell liên tục và minimum residency để tránh thrashing khi người chơi quay đầu sát mép.
- **Desired state khác phase thực tế**: chỉ có yêu cầu mới nhất có quyền quyết định bước tiếp theo.
- **AsyncOperation đang chạy không được coi là có thể hủy tức thì**; hãy chờ completion và reconcile state thay vì gọi operation đối nghịch cùng lúc.
- **Ưu tiên load vùng player cần**, nhưng đo memory và queue delay; một scheduler có thể cần budget/priorities ở production.
- **SceneLoaded không đồng nghĩa GameplayReady**, và dỡ scene không đồng nghĩa đã reclaim hết asset memory.
- **Player không được đứng trên Collider sắp dỡ hoặc đi vào vùng chưa có floor**. Cần safety corridor, gate hoặc prefetch đủ xa.
- **Terrain neighbors, NavMesh, light probes, audio và VFX** cần lifecycle riêng khi scene vùng xuất hiện/biến mất.
- **NPC, quest, rương và pickup đã thay đổi phải có stable IDs và world state persistence**; load lại scene không tự khôi phục progression.
- **Fast travel cần explicit prefetch/ready gate**; distance-only polling không đủ cho teleport.
- **Addressables scenes phải được dỡ qua đúng handle/owner**, không trộn vòng đời SceneManager và Addressables.
- **Đo p95 load duration, activation spikes, p95/p99 frame time và peak memory trên target**, không chỉ thấy async coroutine đã hoàn thành.
- **Đường chạy QA đảo hướng và ma trận WS** phải xác minh cả state machine lẫn việc người chơi không rơi qua địa hình.
- **Không có một loadDistance/dwell chung cho mọi game**; thông số phải phù hợp tốc độ nhân vật, bố cục bản đồ và ngân sách thiết bị.

Câu hỏi quyết định khi làm **GAME_UNITY** là: **“Khi người chơi quay đầu ngay tại ranh giới, streamer có giữ đúng vùng cần thiết, tránh tải/dỡ trùng trong lúc AsyncOperation chưa xong, bảo vệ sàn/collider và khôi phục đúng dữ liệu gameplay mà vẫn nằm trong ngân sách bộ nhớ và frame time trên thiết bị đích không?”** Một thiết kế đáng tin phải trả lời được bằng **state machine, thời gian đệm, bằng chứng về scene readiness và kiểm thử đảo hướng thực tế**, không chỉ bằng việc kéo vài trigger vào scene.
