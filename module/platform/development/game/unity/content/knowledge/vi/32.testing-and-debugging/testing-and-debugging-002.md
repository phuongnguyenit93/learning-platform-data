# Gắn debugger, breakpoint và theo dõi trạng thái lúc chạy

## Mục tiêu học tập

Khi nhấn Play trong Unity, một cánh cửa có thể không mở dù Player đã nhặt chìa khóa, một `NullReferenceException` chỉ xảy ra ở lần respawn thứ hai, hoặc một coroutine đôi lúc chạy sai thứ tự. Đọc Console là bước đầu, nhưng **gắn debugger vào tiến trình Unity và dừng đúng dòng C#** giúp thấy giá trị nào đi vào nhánh sai, ai gọi phương thức, và trạng thái GameObject ở thời điểm lỗi.

Bài thuộc chương **Kiểm thử và gỡ lỗi** của module **GAME_UNITY**: phát triển game bằng scene, GameObject/prefab, C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài tập trung vào **managed C# debugging**, không thay thế Unity Test Framework, Profiler hoặc công cụ phân tích GPU.

Sau bài học, bạn có thể:

1. Phân biệt **gắn debugger (attach)** với Play Mode, Pause trong Editor, ghi log và đo Profiler.
2. Cấu hình Visual Studio, JetBrains Rider hoặc VS Code để **gắn vào Unity Editor** và sử dụng breakpoint.
3. Dùng **Step Into/Over/Out, Call Stack, Locals, Watch và conditional breakpoint** để truy nguyên một giá trị sai.
4. Quan sát dữ liệu MonoBehaviour, Inspector, Transform và các sự kiện physics mà không sửa state mất kiểm soát.
5. Gắn vào **Development Build** chạy trên PC/Android/iOS khi lỗi không tái hiện trong Editor.
6. Hiểu những tình huống debugger dễ gây hiểu lầm với `Awake`, `OnEnable`, coroutine, `async/await`, object pool, domain reload và mã tối ưu.
7. Ghi báo cáo bug có **expected/actual, bước tái hiện và chứng cứ**, tách việc tìm nguyên nhân khỏi đo hiệu năng.

> **Tư duy chính:** một breakpoint là “ảnh chụp” tại **một điểm thực thi**, không phải bằng chứng về mọi frame hay mọi đối tượng. Đọc **thời điểm, Call Stack, instance và dữ liệu đầu vào** trước khi sửa code.

---

## 1. Quy trình gỡ lỗi: tái hiện trước, đoán sau

~~~mermaid
flowchart TD
    A["Mô tả Expected / Actual"] --> B["Tái hiện tối thiểu"]
    B --> C["Khoanh vùng: input, event, logic,<br/>scene/prefab, rendering, asset"]
    C --> D["Đặt breakpoint hoặc log có ngữ cảnh"]
    D --> E["Quan sát Call Stack + Locals"]
    E --> F{"Giả thuyết có khớp?"}
    F -- Không --> C
    F -- Có --> G["Sửa một nguyên nhân"]
    G --> H["Chạy lại case lỗi và regression test"]
    H --> I["Đo Player Build / đóng ticket"]
~~~

Thay vì ghi “cửa lỗi”, hãy ghi:

| Nội dung | Ví dụ kiểm chứng |
| --- | --- |
| **Bối cảnh** | Scene `SCN_Dungeon`, Player prefab `PF_Hero`, Gate prefab `PF_KeyDoor`. |
| **Expected** | Player có ít nhất **2 chìa** đi vào trigger thì cửa mở; nếu bật Consume Keys thì chìa bị trừ. |
| **Actual** | Cửa không mở; không xuất hiện animation; Console không có exception. |
| **Các bước** | Play → spawn Player 1 chìa → nhặt thêm 1 chìa → đi vào vùng cửa. |
| **Tần suất** | 5/5 lần trên Editor, hoặc 1/20 lần trên Android build. |
| **Môi trường** | Unity version, render pipeline, platform, scripting backend, build options. |
| **Giả thuyết** | `OnTriggerEnter` có chạy? Wallet đúng instance? `KeyCount` bao nhiêu? `isOpen` đổi chưa? |

**Một giả thuyết mỗi lần:** “Player chưa thực sự có 2 chìa” khác với “OnTriggerEnter không được gọi” và khác “Animator thiếu parameter Open”. Nếu sửa cả Input, Collider, Wallet và Animator một lúc, không thể khẳng định nguyên nhân gốc.

## 2. Những thành phần cần cho C# debugger

| Thành phần | Vai trò | Lỗi phổ biến |
| --- | --- | --- |
| **Unity Editor hoặc Player** | Tiến trình đang chạy mã managed game. | IDE gắn nhầm Editor thay vì Player trên điện thoại. |
| **IDE có Unity debugger support** | Visual Studio + VS Tools for Unity, JetBrains Rider hoặc VS Code + Unity extension. | Dùng “Run Console App” hay attach .NET thông thường thay vì Unity debugger. |
| **Script đã biên dịch** | Assembly chứa code đúng phiên bản đang chạy. | Có compile error, file sửa chưa build, Player chạy binary cũ. |
| **Symbols và debug mode** | Map mã thực thi về file/dòng C#. | Breakpoint rỗng/không bind khi tối ưu hoặc thiếu symbols. |
| **Cấu hình kết nối** | Editor Debug Mode, Player Development + Script Debugging. | Không thấy Player vì firewall/IP/USB/Wi-Fi. |

**Unity 6** hỗ trợ managed C# debugging bằng Visual Studio, Rider và VS Code có extension phù hợp. Các IDE đều có breakpoint, single stepping và xem biến, nhưng **tên menu/hỗ trợ condition hoặc logpoint khác nhau**. Unity tài liệu hóa managed debugging cho Mono và IL2CPP trên nền tảng được hỗ trợ; **Web/WebGL không hỗ trợ cùng đường debugger managed attach**.

### Debug Mode khác Development Build

- **Editor Code Optimization: Debug Mode**: cho phép IDE gắn vào Editor, nhưng hiệu năng C# trong Editor thường thấp hơn Release Mode.
- **Development Build**: bản Player để kiểm thử, có lựa chọn bật Script Debugging và Profiler.
- **Script Debugging**: cho debugger mã nguồn C# kết nối tới Player với debug symbols/code thích hợp.
- **Wait For Managed Debugger**: để Player chờ debugger trước khi chạy script; giúp bắt lỗi `Awake/Start` khi app vừa khởi động.
- **Deep Profiling**: instrument code để đo thời gian, **không phải** điều kiện gắn breakpoint.

Nguồn: [Set up C# debugging — Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/environment-and-tools/debugging-and-diagnostics/managed-code-debugging), [Build Profiles reference](https://docs.unity.com/en-us/engine/6000.0/manual/building-and-publishing/build-settings/build-profiles-reference).

## 3. Gắn debugger vào Unity Editor

### 3.1. Chuẩn bị

1. Mở project bằng Unity Editor, đợi script **biên dịch không lỗi**; xem **Window > General > Console**.
2. Vào **Edit > Preferences > External Tools** (macOS dùng menu Unity tương ứng); chọn IDE có tích hợp Unity và xác minh extension/plugin cần thiết.
3. Chuyển **Code Optimization** của Editor sang **Debug Mode** từ nút Debug ở góc dưới thanh trạng thái. Có thể cấu hình mode khởi động trong **Preferences > General > Code Optimization On Startup**.
4. Mở file C# thông qua Unity Project/Inspector để IDE dùng **solution đúng**; tránh mở nhầm file trùng ở repository khác.
5. Đặt breakpoint tại **dòng thực thi chắc chắn sẽ chạy**, ví dụ `OnTriggerEnter` hoặc câu lệnh trong `TryOpen`.

### 3.2. Gắn đúng tiến trình

| IDE | Hướng thao tác phổ biến |
| --- | --- |
| **Visual Studio** | `Debug > Attach Unity Debugger` hoặc `Attach to Unity` rồi chọn đúng Unity Editor instance. |
| **JetBrains Rider** | Dùng cấu hình **Attach to Unity Editor**/Unity debugging theo plugin phiên bản đang dùng. |
| **VS Code** | Cài Unity extension tương thích, chọn cấu hình attach **Unity Editor**, không chạy chương trình .NET độc lập. |

Tùy IDE, thứ tự attach/Play có thể khác. Quy trình dễ học:

1. **Attach debugger vào Unity Editor**.
2. Vào **Play Mode** hoặc tái hiện sự kiện trong scene đã chạy.
3. Khi dòng breakpoint được thực thi, IDE dừng và đánh dấu dòng nguồn.
4. Xem **Locals, Watch, Call Stack**; Step/Continue có chủ đích.
5. **Detach/Stop Debugging** và tắt các breakpoint gây dừng vô hạn khi hoàn tất.

Khi debugger dừng ở breakpoint, **Unity Editor có thể không phản hồi như bình thường** đến khi bạn Continue/Stop. Không tự kết luận đó là freeze gameplay.

### 3.3. Nhận biết kết nối thành công

| Dấu hiệu | Diễn giải |
| --- | --- |
| IDE thấy Unity instance trong debugger targets | Có khả năng kết nối; chưa chắc breakpoint hit. |
| Breakpoint đầy/đã bind | IDE map được source line sang code đang chạy. |
| IDE dừng đúng dòng và Call Stack hiển thị method | Attach/symbol mapping đang hoạt động. |
| Inspector đứng im lúc IDE đang break | Bình thường vì tiến trình bị tạm dừng. |
| Breakpoint rỗng/cảnh báo | Chưa bind; kiểm symbols, Debug Mode, mã nguồn và target. |

**Không đo FPS khi đang single-step.** Debugger thay đổi timing, có overhead và có thể làm lỗi race biến mất; muốn đo hiệu năng phải profile riêng.

## 4. Breakpoint, Step, Call Stack, Locals và Watch

### 4.1. Năm thao tác cơ bản

| Công cụ | Tác dụng | Dùng khi |
| --- | --- | --- |
| **Breakpoint** | Dừng khi code chạm điểm thực thi. | Xác định state trước/sau một nhánh. |
| **Step Over** | Chạy qua dòng hiện tại, không đi sâu hàm được gọi. | Theo dõi logic method đang mở. |
| **Step Into** | Vào phương thức được gọi **nếu có mã/symbol hỗ trợ**. | Kiểm `TrySpendKeys` trả false vì sao. |
| **Step Out** | Chạy đến khi method hiện tại trở về caller. | Đã đủ dữ liệu trong hàm con. |
| **Continue** | Chạy đến breakpoint kế tiếp hoặc kết thúc. | Đã ghi đủ trạng thái cần quan sát. |

**Step Into không đảm bảo bước vào nội bộ native Unity engine.** Khi IDE không có mã/symbol tương ứng, nó có thể chạy qua `GetComponent`, `Transform` hoặc plugin thay vì hiển thị từng dòng của engine.

### 4.2. Locals, Watch và Call Stack

Giả sử IDE dừng ở:

~~~csharp
int keysAtEntry = wallet.KeyCount;
if (keysAtEntry < keysRequired)
    return false;
~~~

Bạn có thể xem:

- **Locals**: `keysAtEntry`, `wallet`, `this` và các biến cục bộ trong frame hiện tại.
- **Watch**: `keysRequired`, `wallet.KeyCount`, `isOpen`, những biểu thức **đọc thuần**.
- **Call Stack**: ai gọi method? Ví dụ `OnTriggerEnter → TryOpen`. Chọn từng frame để xem local của caller.
- **Threads/Tasks**: với async/worker code, xem thread nào đang dừng và code gọi Unity API có ở main thread không.

**Cẩn trọng với Evaluate:** một getter hoặc biểu thức Watch có **side effects** có thể thực thi code khi debugger đánh giá. Không đưa `TrySpendKeys(2)`, `Instantiate(...)`, `LoadScene(...)` hay method làm thay đổi state vào Watch để “xem kết quả”. Getter phụ thuộc Unity main thread cũng có thể gặp hạn chế trong khi runtime đang tạm dừng.

### 4.3. Conditional breakpoint, hit count, logpoint

Khi `Update` chạy 60 lần mỗi giây, breakpoint thông thường quá ồn. Tùy IDE, dùng:

- **Condition:** chỉ dừng khi `attempts == 3` hoặc `keysAtEntry < keysRequired`.
- **Hit Count:** dừng ở lần gọi thứ 20, hữu ích với lỗi xuất hiện sau nhiều lần spawn.
- **Logpoint/Tracepoint:** ghi thông tin rồi tiếp tục nếu IDE hỗ trợ.
- **Exception Breakpoint:** dừng khi ngoại lệ managed được throw, thay vì chỉ nhìn message Console.

**Đặt condition tại đúng scope:** nếu `keysAtEntry` chỉ được gán **sau** dòng breakpoint, condition tham chiếu có thể chưa đúng. Đặt ở dòng sau phép gán hoặc dùng `wallet.KeyCount < keysRequired` khi wallet chắc chắn hợp lệ. Condition nên đơn giản, không gọi phương thức có side effects.

**Exception breakpoint “thrown” có thể dừng ở ngoại lệ được catch hợp lệ.** Xem exception type, call stack và policy xử lý trước khi coi mọi lần dừng là bug.

## 5. Ví dụ tự chứa: cánh cửa không mở dù đã có chìa

Để luyện debugger, ta tạo **một scene 3D nhỏ** với hai script, không cần phụ thuộc inventory framework lớn.

### 5.1. Cấu trúc scene

~~~text
SCN_DebugGate
├── Floor (Plane + Collider)
├── Player
│   ├── Rigidbody
│   ├── CapsuleCollider
│   └── PlayerKeyWallet      (keys = 1 ban đầu)
├── GateRoot
│   ├── BoxCollider          (Is Trigger = true)
│   ├── KeyDoorDebug         (keysRequired = 2)
│   ├── VisualDoor           (mesh + Animator tùy chọn)
│   └── BlockingDoor         (Collider thường, KHÁC trigger)
└── MainCamera
~~~

**Điều kiện Physics 3D:** các object cần Collider, ít nhất một là trigger và ít nhất một collider thuộc physics body có Rigidbody theo điều kiện trigger events. Với game 2D phải dùng **Rigidbody2D, Collider2D, OnTriggerEnter2D**, không trộn hệ 3D với 2D.

### 5.2. PlayerKeyWallet.cs

~~~csharp
using UnityEngine;

public sealed class PlayerKeyWallet : MonoBehaviour
{
    [SerializeField, Min(0)] private int keys = 1;

    public int KeyCount => keys;

    [ContextMenu("Add One Key (Play Mode)")]
    public void AddOneKey()
    {
        if (keys < 999)
            keys++;
    }

    public bool TrySpendKeys(int count)
    {
        if (count <= 0 || keys < count)
            return false;

        keys -= count;
        return true;
    }
}
~~~

Field `keys` hiển thị trong Inspector do `SerializeField`; code dùng `KeyCount`. Menu `Add One Key` chỉ nên được gọi trong **Play Mode** để kiểm thử runtime; gọi trong Edit Mode có thể thay đổi dữ liệu scene/prefab.

### 5.3. KeyDoorDebug.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(BoxCollider))]
public sealed class KeyDoorDebug : MonoBehaviour
{
    [SerializeField, Min(1)] private int keysRequired = 2;
    [SerializeField] private bool consumeKeys = true;
    [SerializeField] private Collider blockingCollider;
    [SerializeField] private Animator doorAnimator;

    [Header("Chỉ để quan sát trong bài lab")]
    [SerializeField] private bool isOpen;
    [SerializeField] private int attempts;

    private BoxCollider triggerCollider;

    private void Awake()
    {
        triggerCollider = GetComponent<BoxCollider>();

        if (!triggerCollider.isTrigger)
            Debug.LogWarning(
                "GateRoot phải có BoxCollider.IsTrigger = true.",
                this);

        if (blockingCollider == triggerCollider)
            Debug.LogWarning(
                "BlockingCollider phải khác trigger của GateRoot.",
                this);
    }

    private void OnTriggerEnter(Collider other)
    {
        PlayerKeyWallet wallet =
            other.GetComponentInParent<PlayerKeyWallet>();

        // BREAKPOINT A: có đúng PlayerKeyWallet không?
        if (wallet == null)
            return;

        bool opened = TryOpen(wallet);

        if (Debug.isDebugBuild)
        {
            Debug.Log(
                $"[Gate] Frame={Time.frameCount}, " +
                $"Attempt={attempts}, Opened={opened}, " +
                $"Keys={wallet.KeyCount}, Required={keysRequired}",
                this);
        }
    }

    public bool TryOpen(PlayerKeyWallet wallet)
    {
        attempts++;

        if (wallet == null || isOpen)
            return false;

        // BREAKPOINT B: số chìa ở đúng instance.
        int keysAtEntry = wallet.KeyCount;

        if (keysAtEntry < keysRequired)
            return false;

        if (consumeKeys &&
            !wallet.TrySpendKeys(keysRequired))
            return false;

        // BREAKPOINT C: thay đổi gameplay state.
        isOpen = true;

        if (blockingCollider != null &&
            blockingCollider != triggerCollider)
            blockingCollider.enabled = false;

        // Animator phải có Trigger tên "Open" nếu được gán.
        if (doorAnimator != null)
            doorAnimator.SetTrigger("Open");

        return true;
    }

    [ContextMenu("Trace Gate State")]
    private void TraceState()
    {
        Debug.Log(
            $"[GateState] Frame={Time.frameCount}; " +
            $"Required={keysRequired}; Attempts={attempts}; " +
            $"IsOpen={isOpen}; " +
            $"Trigger={triggerCollider}; " +
            $"Blocker={blockingCollider}; " +
            $"Animator={doorAnimator}",
            this);
    }

    private void OnDrawGizmosSelected()
    {
        BoxCollider box = GetComponent<BoxCollider>();
        if (box == null)
            return;

        Matrix4x4 oldMatrix = Gizmos.matrix;
        Color oldColor = Gizmos.color;

        Gizmos.matrix = box.transform.localToWorldMatrix;
        Gizmos.color = isOpen ? Color.green : Color.yellow;
        Gizmos.DrawWireCube(box.center, box.size);

        Gizmos.matrix = oldMatrix;
        Gizmos.color = oldColor;
    }
}
~~~

### Giới hạn của mẫu

- Script chỉ minh họa **event → kiểm chìa → gameplay state → collider/animation**, không phải inventory/animation production.
- `blockingCollider` phải là **Collider thường** khác trigger. Không disable trigger nếu còn cần nhận events khác.
- Nếu Animator không có parameter `Open`, hãy tạo đúng parameter trong Animator Controller hoặc bỏ field khi kiểm state; `isOpen=true` nhưng hình cửa đứng yên là một loại lỗi khác.
- `ContextMenu("Trace Gate State")` chỉ log khi gọi, không spam `Update`.
- `OnDrawGizmosSelected` vẽ bounds của BoxCollider trong Scene view để xem vùng trigger, **không chứng minh** physics callback đã chạy.
- Bài mẫu không tự lưu cửa mở qua respawn/scene. Game thật cần owner state và quy tắc save.

## 6. Truy vết cửa bằng ba breakpoint

### Vòng A: Player có 1 chìa, cửa cần 2

1. Trong Inspector, đặt `PlayerKeyWallet.keys=1`, `keysRequired=2`, `isOpen=false`.
2. IDE Attach to Unity Editor; đặt breakpoint A ở `OnTriggerEnter`, B tại `int keysAtEntry = wallet.KeyCount` và C tại `isOpen = true`.
3. Play, đi vào BoxCollider trigger.
4. Ở A, xem `other.name`, `other.gameObject.scene.name`, `wallet` và `this.name`. Có đúng Player instance không?
5. Step Over qua `wallet == null` rồi tới `TryOpen`. Step Into nếu muốn xem nội bộ.
6. Tại B, Locals/Watch mong đợi `keysAtEntry=1`, `keysRequired=2`, `isOpen=false`, `attempts=1`.
7. Step Over `if (keysAtEntry < keysRequired)`. Method trả `false`, breakpoint C **không được hit**.
8. Continue và xem Console: log `Opened=false`, `Keys=1`. Cửa không mở là **đúng luật**, không phải exception.

### Vòng B: cấp thêm một chìa

1. Rời trigger hoàn toàn để lần vào sau có event **OnTriggerEnter** mới.
2. Trong Play Mode, chọn Player → `PlayerKeyWallet` → Context Menu **Add One Key (Play Mode)**; xác nhận `keys=2` trong Inspector.
3. Đi vào trigger lại. B sẽ cho `keysAtEntry=2` và `keysRequired=2`.
4. Step Into `TrySpendKeys`: giá trị `keys` từ 2 về 0 nếu `consumeKeys=true`.
5. Ở breakpoint C, `isOpen` sắp đổi `false → true`; Step Over kiểm kết quả.
6. Continue: `blockingCollider` bị disable và Animator nhận Trigger nếu được gán đúng.
7. Nếu `isOpen=true` nhưng mesh cửa **không di chuyển**, kiểm Animator/visual thay vì tăng chìa vô ích.

### Vòng C: breakpoint A không bao giờ hit

Khi event không chạy, đặt breakpoint sâu trong `TryOpen` không có tác dụng. Kiểm:

- `GateRoot.BoxCollider.isTrigger` có bật không?
- Player có **Rigidbody** và Collider 3D không?
- **Physics Layer Collision Matrix** có cho cặp layer tương tác?
- Collider có enabled không; hai object thật sự giao nhau?
- Script gắn vào đúng **GateRoot instance** và GameObject có active không?
- Có nhầm `OnTriggerEnter(Collider)` với `OnTriggerEnter2D(Collider2D)`?
- Object có teleport xuyên trigger giữa hai physics steps không?
- Player đã ở sẵn trong vùng trigger từ trước nên cần exit/enter lại không?

**Đọc đúng đường gọi:** nếu code không hề được thực thi, việc sửa logic bên trong method thường không phải bước đầu.

## 7. Theo dõi state bằng Inspector, Console và Gizmos

### 7.1. Inspector và Hierarchy

Khi Play Mode:

- Chọn **instance** trong Hierarchy (không chỉ prefab asset) để xem `SerializeField`, Transform, Collider, Animator, Rigidbody.
- Quan sát `isOpen`, `attempts`, `keys` khi Continue giữa các breakpoint.
- Dùng **Inspector Debug Mode** nếu cần xem những field serializable không hiện trong Inspector thường; Debug Mode **không hiển thị mọi biến C# runtime không serialize**.
- Nếu object được Instantiate rồi Destroy/return pool, Instance ID/tham chiếu có thể đổi. Chọn đúng instance phát lỗi.
- Với Scene Additive, xem `gameObject.scene.name`; hai prefab cùng tên có thể nằm ở scene khác nhau.

**Lưu ý:** sửa giá trị scene instance trong Inspector lúc Play thường không lưu bền sau khi thoát Play, nhưng sửa **asset dùng chung** như ScriptableObject/Material trong Editor có thể tồn tại ngoài Play. Enter Play Mode reload options cũng ảnh hưởng việc reset. Ghi lại những thay đổi thủ công đã thực hiện trong phiên debug.

### 7.2. Console, log có ngữ cảnh và Error Pause

Mở **Window > General > Console**:

| Tùy chọn | Tác dụng |
| --- | --- |
| **Clear On Play** | Xóa log cũ để dễ quan sát lần tái hiện mới. |
| **Collapse** | Gom thông báo trùng; dễ đọc nhưng có thể che tần suất thật. |
| **Error Pause** | Pause Play Mode khi gặp `Debug.LogError`/lỗi theo cấu hình; khác IDE breakpoint. |
| **Stack Trace Logging** | Chọn mức stack trace cho từng loại log. |
| **Search/filter** | Tìm tag `[Gate]`, exception, instance hay sự kiện. |
| **Attach-to-Player** | Đọc log từ Development Player khi hỗ trợ. |

`Debug.Log(message, context)` cho phép click log để định vị GameObject/Component liên quan trong Editor, rất hữu ích khi 30 Enemy có cùng tên.

**Đừng log mỗi frame.** Format chuỗi, stack trace và Console có overhead; chỉ log khi state đổi, điều kiện sai, hoặc trace tạm rồi gỡ/giới hạn trước release.

### 7.3. DrawRay và Gizmos

~~~csharp
// Ví dụ trong một phương thức gameplay, khi cần kiểm tra
// hướng đi của AI hoặc hướng raycast.
Debug.DrawRay(
    transform.position, transform.forward * 3f,
    Color.cyan, 1f, depthTest: true);
~~~

`Debug.DrawRay` vẽ trong Scene view, Game view cần bật Gizmos nếu có hỗ trợ. Nó **không thực hiện Physics.Raycast**, chỉ là hình minh họa. Nếu raycast không hit, kiểm `origin`, `direction`, `distance`, layer mask và `RaycastHit` thật. Gizmos của Collider cũng **không chứng minh** có trigger event: phối hợp với breakpoint tại callback.

## 8. Những tình huống dễ nhầm: lifecycle, coroutine và async

### 8.1. Awake, OnEnable, Start

~~~text
Instantiate prefab
     │
  Awake / OnEnable
     │
  Start (trước Update đầu tiên theo lifecycle)
     │
  Update / FixedUpdate / LateUpdate
     │
  OnDisable / OnDestroy khi đổi vòng đời
~~~

Đây là **mô hình rút gọn**, không phải bảo đảm thứ tự toàn cục của callbacks giữa mọi GameObject. Nếu lỗi nằm trong `Awake` của Player, Attach **trước Play**; với Player Build có thể bật **Wait For Managed Debugger** để dừng trước khi script khởi chạy.

### 8.2. Coroutine chạy qua nhiều frame

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class DelayedGateTrace : MonoBehaviour
{
    [SerializeField] private KeyDoorDebug gate;
    [SerializeField] private PlayerKeyWallet wallet;

    public void TryAfterDelay()
    {
        StartCoroutine(OpenLater());
    }

    private IEnumerator OpenLater()
    {
        int startedOnFrame = Time.frameCount;

        // BREAKPOINT 1: trước khi yield.
        yield return new WaitForSeconds(0.5f);

        // BREAKPOINT 2: resume ở một frame sau.
        int resumedOnFrame = Time.frameCount;

        if (Debug.isDebugBuild)
            Debug.Log(
                $"Coroutine: {startedOnFrame} -> {resumedOnFrame}",
                this);

        if (gate != null && wallet != null)
            gate.TryOpen(wallet);
    }
}
~~~

Gắn component lên một GameObject, gán gate/wallet và gọi `TryAfterDelay` từ Button/event thử nghiệm. Breakpoint 1 dừng trước `yield`; **Continue** rồi breakpoint 2 hit ở lần thực thi sau, không phải trong cùng Call Stack ban đầu. Player có thể mất chìa, scene unload hoặc object bị disable giữa hai thời điểm.

`WaitForSeconds` sử dụng **scaled time**; `Time.timeScale=0` khiến việc chờ không tiến như bình thường. Nếu yêu cầu thời gian không phụ thuộc Time Scale, dùng `WaitForSecondsRealtime`. Coroutine có vòng đời gắn với MonoBehaviour/GameObject; phải hiểu các quy tắc dừng khi object bị Destroy/disable.

### 8.3. async/await và lỗi “đến muộn”

Với `async Task`, `await` chia method thành các đoạn. Sau `await`:

- Object/scene có thể đã Destroy/unload.
- Một request mới có thể thay request cũ, kết quả đến muộn không còn hợp lệ.
- Call Stack của state machine sau resume khác call stack đồng bộ ban đầu.
- Tránh `async void` trừ các entry points sự kiện phù hợp; dùng `Task`/cơ chế async project có hỗ trợ cancel và observe exceptions.
- Đánh dấu **request ID/generation, scene, frame** để truy vết kết quả cũ; kiểm cancellation và object lifetime.

**Unity API phần lớn phải dùng trên main thread.** Đừng dùng Watch để gọi `Transform`, `GameObject` hoặc `SceneManager` từ thread tùy ý.

### 8.4. Domain reload tắt: static fields/events giữ state

Trong **Project Settings > Editor > Enter Play Mode Settings**, dự án có thể chọn reload domain/scene theo nhiều cách. Khi tắt domain reload, static fields và event listeners **có thể giữ state giữa các phiên Play**:

~~~text
Play lần 1: onDamage += Handler     → 1 listener
Stop Play
Play lần 2: onDamage += Handler     → có thể 2 listeners
~~~

Cần unregister/resubscribe đúng vòng đời, và reset state lúc bắt đầu Play khi cần. Có thể dùng `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]` cho code quản lý static state, tùy phiên bản. **Không khẳng định mặc định giống nhau trong mọi bản Unity 6**; kiểm Enter Play Mode settings thực tế.

Nguồn: [Enter Play Mode/domain reload — Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/code-reloading-editor/domain-reloading).

## 9. Gắn debugger vào Player Build trên thiết bị

Một lỗi chỉ xảy ra trong Android/IL2CPP Player **không thể kết luận đã sửa vì Editor chạy ổn**.

### 9.1. Build có debug symbols và kết nối

1. Vào **File > Build Profiles**, chọn đúng platform/profile.
2. Bật **Development Build**.
3. Bật **Script Debugging** (cần Development Build).
4. Nếu muốn bắt từ `Awake/Start`, bật **Wait For Managed Debugger**.
5. **Build and Run**, đợi Player chạy/chờ attach.
6. Trong IDE, chọn **Attach Unity Debugger** → đúng **Player target** (không phải Editor).
7. Ghi Unity version, Mono/IL2CPP backend, profile, device và source revision đang debug.

| Target | Điều kiện kết nối thường gặp |
| --- | --- |
| **PC/macOS/Linux Player** | Có symbols, IDE hỗ trợ kết nối Unity Player. |
| **Android** | USB hoặc TCP theo công cụ Unity/IDE, thiết bị phát hiện được và cổng không bị chặn. |
| **iOS** | Managed debug qua **TCP/network** với toolchain được hỗ trợ; không mặc định USB giống Android. |
| **Web/WebGL** | Không dùng cùng managed debugger attach; dùng browser DevTools/logs và diagnostics phù hợp. |

**Không phát hành bản bật Script Debugging làm release.** Development Build có thêm symbol/diagnostics, debugger có thể lắng nghe kết nối, tăng overhead và rủi ro phân phối thông tin debug.

### 9.2. Khi IDE không thấy Player

Kiểm lần lượt:

1. Build profile đang chạy **thật sự** có Development Build + Script Debugging?
2. Có đang chọn Player **đúng IP, đúng build/version**, không phải Editor?
3. Firewall/VPN/USB/Wi-Fi/thiết bị có nhiều network interfaces làm sai discovery?
4. Unity Profiler có nhìn thấy Player không? Nếu cũng không, khoanh vùng kết nối mạng.
5. Thiết bị có bị lock/suspend làm debugger disconnect?
6. Attach được nhưng breakpoint không bind? Kiểm symbols và mã source/build revision.
7. Với managed DLL plugin bên ngoài, file `.pdb` tương ứng có ở bên cạnh DLL nếu muốn debug mã bên trong không?

Unity dùng kết nối **TCP** cho managed debugging và có thể dùng Player Log để kiểm thông tin discovery. Không hardcode một port luôn cố định vì cổng có thể khác theo platform/runtime.

Nguồn: [Unity 6 – Set up C# debugging](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/environment-and-tools/debugging-and-diagnostics/managed-code-debugging).

## 10. Breakpoint không hit: bảng khoanh vùng

| Triệu chứng | Khả năng | Bước tiếp theo |
| --- | --- | --- |
| **Breakpoint rỗng** | Symbols thiếu, code compile lỗi, Editor Release mode, source mismatch. | Kiểm Debug Mode, Console, đúng target và .pdb. |
| **Không vào Awake** | Attach sau khi Awake đã chạy. | Attach trước Play hoặc Wait For Managed Debugger. |
| **Không vào OnTriggerEnter** | Không có trigger physics event. | Collider/Rigidbody/IsTrigger/Layer Matrix, 2D–3D. |
| **Không vào Button Click** | Button OnClick chưa bind/CanvasGroup/raycast sai. | EventSystem, Button listeners, đúng instance. |
| **Không vào Update** | Script/GameObject inactive, method tên/signature sai. | Inspector, Console compile, attachment. |
| **Coroutine trước yield hit, sau yield không hit** | Pause, GameObject disable, coroutine stop, scene unload. | TimeScale, lifetime và owner. |
| **Async callback “lạc” qua scene khác** | Request cũ đến muộn, scene/owner đổi. | Request ID, generation/cancellation và thread. |
| **Watch báo cannot evaluate** | Biến ngoài scope, optimized, object Destroy, getter phức tạp. | Locals, symbols, Watch field thuần. |
| **Dòng IDE không khớp build** | Binary/assembly cũ, file trùng, solution cache. | Rebuild, reload solution, so source revision. |
| **IDE đứng khi breakpoint hit** | Unity đang bị debugger pause. | Step hoặc Continue, không chờ tự hết treo. |
| **Chỉ sai ở lần Play thứ hai** | Static fields/events còn do domain reload off. | Reset/unsubscribe và kiểm settings. |
| **Chỉ sai ở Release** | Timing, tối ưu, platform khác debug. | Log/Profiler/dev build, giảm giả định về thứ tự. |

**Managed symbols khác native engine symbols:** Unity tạo debug info cho project build cấu hình phù hợp. Managed DLL plugin phải có `.pdb` khớp nếu muốn debug nguồn của plugin; native symbol server của Unity không tự giải quyết mọi breakpoint C# trong plugin.

**Release optimization** có thể inline/loại biến/đổi mapping giữa source và instruction. Khi học debugger, bắt đầu Editor Debug Mode/Development Build, rồi xác nhận ở **Player không bật debugger**.

## 11. Phân biệt debugger, log, pause, Gizmos và Profiler

| Công cụ | Mạnh về | Giới hạn |
| --- | --- | --- |
| **IDE breakpoint** | Dừng dòng, Call Stack, Locals, Watch, Step. | Ảnh hưởng timing; cần attach/symbols. |
| **`Debug.Log(..., context)`** | Dấu sự kiện và instance sau khi xảy ra. | Nhiều log làm chậm/GC, Console ồn. |
| **`Debug.Break()`** | Pause Unity Editor ngay khi code tới điểm định trước. | Không thay IDE breakpoint/Watch; tránh gọi liên tục. |
| **Console Error Pause** | Pause khi script `Debug.LogError`/lỗi theo cài đặt. | Không bước từng dòng như IDE debugger. |
| **`Debug.DrawRay`/Gizmos** | Hình dung bounds/hướng/raycast. | Không tự chứng minh đã có physics hit. |
| **Unity Profiler** | CPU/GPU time, GC Alloc, memory/timeline. | Không cho mọi local của một dòng C#. |
| **Unity Test Framework** | Kiểm hành vi lặp lại, regression. | Không tự lý giải mọi bug tích hợp scene/runtime. |

### Tránh thông tin nhạy cảm và sai lệch timing

- Không ghi token, mật khẩu, thông tin cá nhân, save JSON bí mật vào Console/Player Log/analytics để tiện debug.
- Một session Development Build vẫn có thể tạo crash reports và logs chứa dữ liệu đó.
- Khi breakpoint dừng, `Time.deltaTime` sau Resume, lịch physics, Audio DSP, network requests và async timeouts có thể bị thay đổi.
- **Không benchmark khi đang single-step**. Dùng Profiler trên Development Build hoặc bản gần release theo cùng điều kiện.
- Với 60 FPS, ngân sách lý tưởng khoảng **16,67 ms/frame** nhưng không phải số đo thực của project.

Khi đã tìm nguyên nhân, thêm Edit Mode/Play Mode test phù hợp để chứng minh bug không quay lại. Không để fix phụ thuộc debugger phải luôn attached.

---

## 12. Ma trận kiểm thử kỹ thuật

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| **D01** | Editor Debug Mode, Attach IDE, breakpoint trong TryOpen. | IDE dừng đúng dòng, xem Call Stack/Locals. |
| **D02** | Player 1 chìa, Gate yêu cầu 2. | B đọc 1, cửa không mở; không exception. |
| **D03** | Cấp lên 2 chìa, enter trigger lại. | B đọc 2, Wallet trừ chìa, C hit, `isOpen=true`. |
| **D04** | Bỏ Rigidbody hoặc tắt Is Trigger ở scene test. | A không hit; nguyên nhân được xác nhận bằng physics. |
| **D05** | Animator không có parameter Open. | Phân biệt gameplay state với lỗi visual/Animator. |
| **D06** | Hai Gate cùng tên ở hai scene additive. | Log context/Watch xác định đúng instance/scene. |
| **D07** | Conditional breakpoint `attempts==3`. | Chỉ dừng đúng lần 3 (nếu IDE hỗ trợ). |
| **D08** | Coroutine chờ 0,5 s với TimeScale 1 và 0. | Hiểu vì sao resume/không resume theo scaled time. |
| **D09** | Destroy target trước khi coroutine/async resume. | Không dùng tham chiếu cũ; có policy lifetime. |
| **D10** | Tắt domain reload và Play hai lần có static event. | Không trùng callback khi reset/unsubscribe đúng. |
| **D11** | Error Pause + một LogError có chủ đích. | Editor pause theo setting, khác breakpoint IDE. |
| **D12** | PC Development Build + Script Debugging. | Attach đúng Player, không nhầm Editor. |
| **D13** | Android/iOS Player thiết bị hỗ trợ. | Breakpoint bind với symbols/source phù hợp. |
| **D14** | Player không hiện trong debugger targets. | Kiểm Profiler/IP/firewall trước khi sửa code. |
| **D15** | Release-like Build không attach, chạy case đã sửa. | Vẫn đúng, không phụ thuộc debug. |
| **D16** | Scene transition/respawn/prefab instance mới. | Callback và state đúng qua nhiều vòng lifecycle. |

Lưu **Unity/IDE/version, platform, scene, source revision, expected/actual, file+dòng, ảnh Call Stack/Locals đã che dữ liệu nhạy cảm, PASS/FAIL/BLOCKED**. Không ghi PASS cho Android nếu chỉ chạy Editor.

## 13. Bài thực hành: truy vết bug cửa khóa từ Editor tới Player

### Dữ kiện

Một scene Unity 6 `SCN_DebugGate`:

- Player bắt đầu **1 chìa**, Gate cần **2 chìa**, `consumeKeys=true`.
- GateRoot trigger và BlockingDoor là **hai Collider khác nhau**.
- Player có Rigidbody và CapsuleCollider.
- Animator trên VisualDoor tùy chọn; nếu dùng phải có trigger parameter `Open`.
- Button thử có thể gọi `DelayedGateTrace.TryAfterDelay()`, thời gian chờ **0,5 giây**.
- Thử trước trong **Editor**, sau đó **Development Build PC**, Android/iOS khi có.
- Mục tiêu 60 FPS cho build chỉ là ngân sách **16,67 ms/frame**; chưa có số liệu Profiler đo.

### Nhiệm vụ

1. Tạo scene, file `PlayerKeyWallet.cs` và `KeyDoorDebug.cs`; xác nhận compile không lỗi.
2. Bật **Editor Code Optimization: Debug Mode**, đặt breakpoint A/B/C và Attach IDE.
3. Test **1 chìa**: dừng ở A/B, ghi `wallet` instance, `keysAtEntry=1`, `keysRequired=2`, `attempts`, Call Stack.
4. Step Over chứng minh trả false và C không hit.
5. Trong Play Mode thêm một chìa qua Context Menu, exit/enter trigger; ghi `keys=2 → 0`, `isOpen=false → true`.
6. Thử tắt Is Trigger hoặc bỏ Rigidbody **trong bản sao scene**; quan sát A không hit, xác định nguyên nhân qua Inspector/Physics/Gizmos.
7. Đặt conditional breakpoint `attempts==3` trong một phiên có reset state hợp lý; xem cách IDE xử lý.
8. Thử `isOpen=true` nhưng visual không mở do Animator chưa gán; phân biệt animation với kiểm chìa.
9. Gắn `DelayedGateTrace`, thử TimeScale 0 và Destroy target trước resume; giải thích lifetime và breakpoint trước/sau yield.
10. Thử Enter Play Mode Settings có/không domain reload nếu Editor hỗ trợ; tạo static counter riêng để quan sát state.
11. Build **File > Build Profiles > Development Build + Script Debugging**, có thể bật Wait For Managed Debugger để bắt Awake/Start; Attach đúng Player.
12. Chạy lại bằng **release-like build** không bật Script Debugging, xác nhận hành vi. Đo Profiler riêng, không dùng single-step làm số FPS.
13. Lập bảng PASS/FAIL/BLOCKED cho D01–D16, ghi rõ những ca thiết bị chưa thể thực hiện và test regression cần giữ.

### Tự đối chiếu

- Với 1 chìa và yêu cầu 2, cửa **không mở là đúng thiết kế**.
- Nếu OnTriggerEnter không phát, kiểm **physics event** trước khi đặt breakpoint trong TryOpen.
- Nếu `isOpen=true` nhưng mesh không di chuyển, kiểm **Animator/visual**, không sửa Wallet vô lý.
- Breakpoint/Watch cho biết **state/call path tại thời điểm dừng**; muốn biết tần suất và performance cần công cụ khác.
- `Debug.Break` và Error Pause khác IDE C# breakpoint.
- Player Build cần **Development Build + Script Debugging** và debugger gắn đúng target.
- Debugger ảnh hưởng timing nên không dùng để chốt FPS, GC hoặc race-condition throughput.

## 14. Checklist trước khi đóng lỗi

- [ ] Bug có expected/actual, tần suất, build/device và bước tái hiện.
- [ ] Xác định đúng object instance, scene, owner và script assembly.
- [ ] IDE attach đúng Editor/Player, Code Optimization/Script Debugging phù hợp.
- [ ] Breakpoint đã bind; Call Stack và Locals/Watch chứng minh nhánh code.
- [ ] Watch expressions không side effects, không đổi state khi đang kiểm lỗi.
- [ ] Đã kiểm lifecycle, physics 2D/3D, Input/UI, coroutine/async nếu liên quan.
- [ ] Không nhầm Debug.Log, Debug.Break, Error Pause với managed debugger.
- [ ] Fix theo nguyên nhân gốc và chạy lại regression test.
- [ ] Có Player Build test nếu lỗi phụ thuộc mobile, IL2CPP, asset/scene loading.
- [ ] Không giữ log nhạy cảm/spam hoặc breakpoint gây dừng không kiểm soát.
- [ ] Profiler đo riêng, không dùng timing khi debugger đang dừng.
- [ ] Tắt Script Debugging/Wait For Managed Debugger ở bản phát hành.

## 15. Kết luận và tài liệu tham khảo

**Gỡ lỗi có hệ thống là chuỗi chứng minh:** tái hiện → breakpoint tại ranh giới sự kiện → đọc instance/Call Stack/Locals → xác định nhánh sai → sửa một nguyên nhân → kiểm lại và thêm regression test. Debugger trả lời **điều gì xảy ra ở dòng code đó**; Inspector/Console giúp thấy trạng thái Unity, Profiler định lượng chi phí, còn kiểm thử lặp lại giúp lỗi không quay trở lại.

**Tài liệu Unity chính thức:**

1. [Set up C# debugging — Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/environment-and-tools/debugging-and-diagnostics/managed-code-debugging): IDE, Attach Editor/Player, breakpoints, symbols, Android/iOS và troubleshooting.
2. [Build Profiles — Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/building-and-publishing/build-settings/build-profiles-reference): Development Build, Script Debugging và Wait For Managed Debugger.
3. [CodeOptimization](https://docs.unity3d.com/6000.0/ScriptReference/Compilation.CodeOptimization.html): Debug và Release mode trong Editor.
4. [Debug.Log](https://docs.unity3d.com/6000.0/ScriptReference/Debug.Log.html): log kèm context.
5. [Console window](https://docs.unity.com/en-us/engine/6000.5/manual/unity-editor/editor-windows-views-reference/console): Clear On Play, Collapse, Error Pause và Player Log.
6. [Debug.Break](https://docs.unity3d.com/6000.0/ScriptReference/Debug.Break.html) và [Debug.DrawRay](https://docs.unity3d.com/6000.0/ScriptReference/Debug.DrawRay.html): Pause Editor và trực quan hóa đường.
7. [MonoBehaviour.OnTriggerEnter](https://docs.unity3d.com/6000.0/ScriptReference/MonoBehaviour.OnTriggerEnter.html): Physics 3D trigger event.
8. [Order of execution](https://docs.unity3d.com/Manual/ExecutionOrder.html): lifecycle MonoBehaviour.
9. [Coroutines](https://docs.unity3d.com/Manual/Coroutines.html) và [WaitForSeconds](https://docs.unity3d.com/ScriptReference/WaitForSeconds.html): tách thực thi qua nhiều frame.
10. [Enter Play Mode without domain reload](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/code-reloading-editor/domain-reloading): static fields/events và reset.
11. [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU/GPU/memory profiling.
12. [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework%401.4/manual/index.html): Edit Mode/Play Mode tests.

> **Phạm vi:** hướng dẫn managed C# debugging theo Unity 6 với ví dụ MonoBehaviour/Physics 3D. Tên lệnh IDE, defaults của Play Mode reload và tùy chọn Build Profiles có thể khác giữa các phiên bản Unity/IDE. Mã minh họa chưa được biên dịch hoặc chạy trong Unity Player ở bước soạn tài liệu; Content QA học thuật chuyên sâu thuộc STEP 6.
