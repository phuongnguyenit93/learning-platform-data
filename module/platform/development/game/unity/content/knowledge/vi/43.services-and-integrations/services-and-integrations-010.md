# Cách ly SDK bên ngoài và kiểm thử khả năng nâng cấp

Một trò chơi Unity thường tích hợp dịch vụ ngoài để đăng nhập, lưu tiến trình đám mây, phân tích sự kiện, bảng xếp hạng, thanh toán, quảng cáo hoặc báo lỗi. Lúc phát triển bản đầu tiên, gọi trực tiếp `VendorSdk.SaveAsync(...)` trong `MonoBehaviour` có vẻ nhanh. Nhưng khi nhà cung cấp đổi tên API, thay kiểu kết quả, yêu cầu phiên bản Android mới hoặc phát sinh lỗi khi build IL2CPP, các lời gọi rải rác ở gameplay, UI và scene biến một lần nâng SDK thành công việc sửa toàn game.

Giải pháp là **cách ly SDK ở biên hệ thống**, không để kiểu dữ liệu, callback, exception hoặc trạng thái phiên của nhà cung cấp lan vào logic gameplay. Sau đó, ta kiểm thử **hợp đồng hành vi** ở cả bản adapter hiện tại và adapter dùng phiên bản SDK mới, thay vì chỉ nhìn xem dự án còn compile. Bài thuộc chương **Dịch vụ và tích hợp** của module **GAME_UNITY**, gắn với tổ chức scene, GameObject/prefab, lập trình C#/MonoBehaviour, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Ví dụ xuyên suốt là **lưu một ô tiến trình (save slot) lên dịch vụ đám mây**. Các interface và mã C# dưới đây do dự án **tự định nghĩa**, không giả định rằng một SDK cụ thể có tên hàm hoặc kiểu lỗi giống ví dụ. Với SDK bạn thật sự dùng, chỉ phần adapter/provider được viết lại theo tài liệu và phiên bản đã cài.

**Sau bài học, bạn có thể:**

- Nhận diện rủi ro khi một SDK bên ngoài thay đổi package, API, cấu hình build, quyền truy cập hoặc semantics dữ liệu.
- Thiết kế ranh giới **port–adapter (anti-corruption layer)** để gameplay độc lập với namespace/kiểu dữ liệu của SDK.
- Tách assemblies bằng `.asmdef`, cô lập package/UPM và kiểm soát dependencies theo nền tảng.
- Viết contract bất đồng bộ có kết quả ổn định, phân loại lỗi, cancellation và operation ID.
- Xây fake service cho EditMode/PlayMode test mà không cần tài khoản mạng thật.
- Phân biệt **unit tests, adapter contract tests, sandbox integration tests và Player smoke tests**.
- Lập kế hoạch nâng SDK có baseline, diff, migration, staging, rollback và ma trận Android/iOS/desktop/IL2CPP.
- Theo dõi lỗi, độ trễ, memory/frame spike, bảo mật và tính tương thích save data sau nâng cấp.

## 1. Vì sao nâng SDK khó hơn thay một DLL hoặc một package?

**SDK (Software Development Kit)** có thể mang runtime C#, native plugins, Android libraries, iOS frameworks, config assets, editor scripts, code generation và các bước khởi tạo. Một cập nhật package có thể tác động ngoài API mà Unity script nhìn thấy.

| Nhóm thay đổi | Ví dụ | Rủi ro đối với game Unity |
| --- | --- | --- |
| **Public API** | Đổi signature `SaveAsync`, callback thành `Task`, đổi exception. | Code không compile hoặc xử lý kết quả sai. |
| **Runtime behavior** | Callback được gọi trên thread khác; retry nội bộ thay đổi. | Đụng Unity API sai thread, lưu trùng, scene đã đóng vẫn nhận kết quả. |
| **Auth/session** | Token refresh hoặc trạng thái đăng nhập khác. | Request dùng identity hết hạn, player bị mất quyền truy cập save. |
| **Serialization/schema** | Đổi field, kiểu số, định dạng timestamp. | Bản mới đọc sai tiến trình cũ hoặc ghi đè dữ liệu hợp lệ. |
| **Platform/native** | Thay Android AAR, iOS framework, minimum OS/SDK. | Build Gradle/Xcode lỗi, ABI không khớp, plugin không load. |
| **IL2CPP/stripping** | SDK dùng reflection/generic serialization. | Chạy tốt Editor/Mono nhưng thiếu type/method trên Player. |
| **Dependencies** | SDK kéo version JSON, networking hoặc AndroidX khác. | Assembly conflicts, duplicate classes, version resolution. |
| **Permissions/privacy** | Thêm quyền mạng, tracking, identifier hoặc diagnostics. | Bị từ chối store, yêu cầu consent khác hoặc thu thập quá mức. |
| **Performance** | Thêm khởi tạo khi mở game, upload/alloc trong callback. | Startup chậm, GC spike, frame hitch trên điện thoại. |

**Nâng phiên bản thành công** cần đồng thời đúng về **compile/build**, **hành vi người chơi**, **tính toàn vẹn dữ liệu**, **pháp lý/quyền riêng tư** và **hiệu năng**. Một bản build mở được màn hình chính chưa chứng minh save game, login, purchase hay offline mode còn hoạt động.

### Ba phạm vi cần tách

1. **Ứng dụng/gameplay:** “Người chơi hoàn thành level thì lưu tiến trình”.
2. **Hợp đồng tích hợp:** “Lưu payload schema 2 vào slot A, biết thành công/thất bại/không chắc chắn”.
3. **SDK/provider:** “Gọi API, truyền credential, map mã lỗi, thao tác thread, dữ liệu mạng”.

Khi chỉ mục (3) phải đổi trong một lần nâng SDK, phạm vi rủi ro sẽ nhỏ hơn nhiều so với việc chỉnh cả (1) và (2) để chạy theo cách đặt tên mới của nhà cung cấp.

## 2. Port–adapter: game chỉ phụ thuộc hợp đồng của mình

Hãy vẽ dependency theo **chiều code tham chiếu**, không theo hướng mạng truyền dữ liệu:

```mermaid
flowchart TD
    G["GameFlow / Quest / Save UI"] --> P["IGameSaveGateway + SaveRequest + SaveResult"]
    A["VendorSaveAdapter"] -.->|implements| P
    A --> B["Vendor transport bridge"]
    B --> SDK["External SDK / native libraries"]
    F["FakeSaveGateway (tests)"] -.->|implements| P
    T["Contract tests"] --> P
    T --> F
    T --> A
```

Ứng dụng gọi `IGameSaveGateway.SaveAsync` với **DTO của game**. Adapter nhận DTO, chuyển sang kiểu SDK, gọi SDK, rồi chuyển kết quả về `SaveResult`. Không truyền `VendorSaveResponse` hoặc `VendorLoginException` xuyên qua port.

**Các nguyên tắc thiết kế ranh giới:**

- **Từ vựng do game sở hữu:** `SaveSlot`, `PlayerIdentity`, `CloudSyncStatus` phản ánh nghiệp vụ, không bám tên endpoint.
- **Không lộ vendor type:** assembly gameplay không `using Vendor.Namespace`, không serialize kiểu SDK trong scene/prefab hoặc ScriptableObject gameplay.
- **Không lấy vendor singleton làm service locator toàn cục:** khởi tạo ở Bootstrap, inject qua constructor/factory/MonoBehaviour binding rõ ràng.
- **Hợp đồng đủ nhỏ:** tách `ICloudSaveGateway`, `IAuthenticationGateway`, `IAnalyticsSink` khi chúng có vòng đời và failure policy khác nhau; tránh `IEverythingSdkService`.
- **Không “bọc mỏng rồi vẫn lộ hết”:** nếu interface sao chép nguyên tên enum/exception của vendor, lần đổi SDK vẫn lan tới gameplay.
- **Không bọc một cách máy móc mọi class:** chỉ tạo seam ở nơi có rủi ro phụ thuộc, nhu cầu fake/test hoặc khả năng thay đổi nhà cung cấp.

### Anti-corruption layer khác service locator

Một lớp static `CloudSave.Instance` đôi khi giúp gọi API ngắn hơn nhưng **không cách ly** nếu method trả về kiểu SDK, tự tìm dependency ở runtime hoặc buộc test chạy initialization của nhà cung cấp. Cách ly thật sự nghĩa là **logic nghiệp vụ compile, chạy test và xử lý lỗi khi SDK hoàn toàn vắng mặt**.

## 3. Tổ chức assembly và package trong Unity

Một cấu trúc tham khảo:

```text
Assets/
  Game/Core/
    SaveContracts.cs
    Game.Core.asmdef               (không tham chiếu SDK)
  Game/Gameplay/
    CheckpointLogic.cs
    Game.Gameplay.asmdef           (chỉ phụ thuộc Game.Core)
  Game/Integration/CloudSave/
    VendorSaveAdapter.cs
    VendorSaveBridge.cs           (đây mới là nơi import API SDK thật)
    Game.Integration.CloudSave.asmdef
  Game/Bootstrap/
    ServicesBootstrap.cs
    Game.Bootstrap.asmdef
  Game/UI/
    SavePanelPresenter.cs
    Game.UI.asmdef
  Tests/EditMode/
    FakeSaveGateway.cs
    SaveGatewayTests.cs
    Game.Tests.EditMode.asmdef
Packages/
  ...                             (SDK từ UPM/registry/git hoặc embedded)
```

| Assembly | Tham chiếu hợp lệ | Không nên tham chiếu |
| --- | --- | --- |
| `Game.Core` | .NET/C# cơ bản, data contract game. | SDK ngoài, UnityEditor, Game.Integration. |
| `Game.Gameplay` | Game.Core, hệ gameplay cần thiết. | Namespace vendor/native plugin. |
| `Game.Integration.CloudSave` | Game.Core + package SDK được tích hợp. | Game.UI tùy tiện, quest/business state. |
| `Game.Bootstrap` | Core + adapter + nơi chọn provider. | Chi tiết các request phát sinh trong combat. |
| `Game.UI` | Core và flow/presenter. | Kiểu trả về của SDK. |
| `Game.Tests` | Core, fake; test adapter thì tham chiếu adapter. | Credentials production hoặc network trong unit tests. |

**.asmdef** giúp biên dịch, phân chia tham chiếu và quản lý một số nền tảng/define constraints, nhưng **không tự cô lập native library hoặc giải quyết Gradle/Xcode conflicts**. Nếu plugin đặt file trong `Assets/Plugins/` hoặc mang native binaries, kiểm tra **Plugin Import Settings**, platform filters, CPU architectures và điều kiện đóng gói.

### Quản lý phiên bản package

- Với **Unity Package Manager (UPM)**, lưu `Packages/manifest.json` và `Packages/packages-lock.json` trong version control theo quy trình dự án; package có thể đến từ registry, scoped registry, Git hoặc embedded.
- Pin phiên bản/commit đúng mức có thể tái tạo; tránh để CI tự nhận “latest” của SDK rồi build khác máy lập trình.
- Lưu ghi chú **Unity Editor version**, .NET API compatibility, backend Mono/IL2CPP, target SDK/OS và phiên bản plugin/provider.
- Nếu SDK dùng **OpenUPM/third-party registry**, kiểm tra nguồn gói, tính toàn vẹn và license; một package Git không mặc nhiên an toàn chỉ vì URL hợp lệ.
- Khi nâng SDK, chỉ thay đúng dependency cần thiết trong branch kiểm thử; đừng cùng lúc nâng Unity, URP, Addressables và toàn bộ package nếu mục tiêu là phân lập nguyên nhân.

**Không sửa trực tiếp mã trong `Library/PackageCache`** để vá SDK, vì nội dung có thể được tái tạo khi resolve package. Nếu thật sự cần fork, quản lý trong embedded package hoặc nguồn fork được version control, nêu rõ khác biệt và kế hoạch bỏ fork.

## 4. Hợp đồng C#: DTO và lỗi thuộc quyền sở hữu của game

Ví dụ lưu một bản snapshot JSON vào một save slot. Mã bên dưới **không import SDK bên ngoài**, có thể nằm trong assembly Core. `OperationId` dùng để liên kết request và hỗ trợ idempotency **nếu server/provider thật sự cung cấp cơ chế tương ứng**.

Tạo file **`SaveContracts.cs`**:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public enum SaveStatus
{
    Saved,
    Offline,
    AuthenticationRequired,
    RateLimited,
    Conflict,
    InvalidData,
    OutcomeUnknown,
    Cancelled
}

public readonly struct SaveRequest
{
    public readonly string UserId;
    public readonly string SlotId;
    public readonly string JsonPayload;
    public readonly string OperationId;

    public SaveRequest(
        string userId, string slotId,
        string jsonPayload, string operationId)
    {
        UserId = userId;
        SlotId = slotId;
        JsonPayload = jsonPayload;
        OperationId = operationId;
    }
}

public readonly struct SaveResult
{
    public readonly SaveStatus Status;
    public readonly string RemoteRevision;
    public bool IsSaved => Status == SaveStatus.Saved;

    public SaveResult(SaveStatus status, string remoteRevision = null)
    {
        Status = status;
        RemoteRevision = remoteRevision;
    }
}

public interface IGameSaveGateway
{
    Task<SaveResult> SaveAsync(
        SaveRequest request, CancellationToken cancellationToken);
}
```

### Vì sao contract này cố ý nhỏ?

| Field / status | Ý nghĩa đối với gameplay | Cần suy nghĩ khi triển khai thật |
| --- | --- | --- |
| `UserId` | Phạm vi save người chơi. | **Không tin client tự chọn danh tính:** server phải xác thực identity từ token/session và kiểm tra quyền sở hữu slot. |
| `SlotId` | Một ô lưu có ý nghĩa với game. | Validate ký tự/độ dài, tránh collision và path traversal ở backend. |
| `JsonPayload` | Snapshot của một phiên bản schema. | Có field `schemaVersion`, giới hạn kích thước, không chứa access token/secret. |
| `OperationId` | ID của **một ý định lưu**, tái dùng khi retry cùng thao tác. | Provider có hỗ trợ dedup/idempotency không? Phạm vi lưu ID bao lâu? |
| `RemoteRevision` | Phiên bản/ETag phía server, nếu có. | Có thể dùng optimistic concurrency; nếu không có, đừng tự giả định conflict detection. |
| `Offline/RateLimited` | Có thể thử lại theo chính sách phù hợp. | Không retry vô hạn hoặc tạo request trùng mỗi frame. |
| `Conflict` | Bản lưu trên server đã thay đổi. | Không tự ghi đè; yêu cầu policy merge/choose local/remote. |
| `OutcomeUnknown` | Không biết server có commit không. | Kiểm tra trạng thái/idempotency trước khi thử lại. |
| `Cancelled` | Giao diện không còn chờ thao tác. | **Không có nghĩa server đã rollback** nếu request được gửi trước khi hủy. |

Hợp đồng này chỉ giải quyết **save**, chưa có `LoadAsync`, danh sách slot, cloud conflict merge hay offline queue. Khi game cần các tính năng đó, mở rộng **theo yêu cầu gameplay** và viết tests trước; không đưa toàn bộ đối tượng vendor vào một `object metadata` vì “để dành”.

## 5. Adapter C#: chuyển kiểu, lỗi và semantic từ SDK

Để tránh bịa API SDK cụ thể, bài tạo một **bridge interface do dự án sở hữu**. Chỉ một implementation nhỏ của bridge sẽ biết gọi package thật. Adapter được kiểm thử mà không cần instantiate SDK bên ngoài.

Tạo file **`VendorSaveAdapter.cs`** trong assembly Integration:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

// Những loại lỗi "ngoài biên" do bridge chuẩn hóa.
public enum VendorFailure
{
    Network,
    Unauthorized,
    Throttled,
    RevisionConflict,
    BadPayload,
    TimeoutOrUnknown,
    Unexpected
}

public sealed class VendorTransportException : Exception
{
    public VendorFailure Failure { get; }

    public VendorTransportException(VendorFailure failure)
        : base(failure.ToString())
    {
        Failure = failure;
    }
}

public readonly struct VendorWriteReply
{
    public readonly bool Accepted;
    public readonly string Revision;

    public VendorWriteReply(bool accepted, string revision)
    {
        Accepted = accepted;
        Revision = revision;
    }
}

public interface IVendorSaveTransport
{
    Task<VendorWriteReply> PutAsync(
        string userId, string slotId, string payload,
        string operationId, CancellationToken cancellationToken);
}

public sealed class VendorSaveAdapter : IGameSaveGateway
{
    private readonly IVendorSaveTransport transport;

    public VendorSaveAdapter(IVendorSaveTransport transport)
    {
        this.transport = transport ??
            throw new ArgumentNullException(nameof(transport));
    }

    public async Task<SaveResult> SaveAsync(
        SaveRequest request, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(request.UserId) ||
            string.IsNullOrWhiteSpace(request.SlotId) ||
            string.IsNullOrWhiteSpace(request.JsonPayload) ||
            string.IsNullOrWhiteSpace(request.OperationId))
        {
            return new SaveResult(SaveStatus.InvalidData);
        }

        if (cancellationToken.IsCancellationRequested)
            return new SaveResult(SaveStatus.Cancelled);

        try
        {
            VendorWriteReply reply = await transport.PutAsync(
                request.UserId,
                request.SlotId,
                request.JsonPayload,
                request.OperationId,
                cancellationToken);

            if (!reply.Accepted)
                return new SaveResult(SaveStatus.OutcomeUnknown);

            return new SaveResult(
                SaveStatus.Saved, reply.Revision);
        }
        catch (OperationCanceledException)
        {
            return new SaveResult(
                cancellationToken.IsCancellationRequested
                    ? SaveStatus.Cancelled
                    : SaveStatus.OutcomeUnknown);
        }
        catch (VendorTransportException error)
        {
            return new SaveResult(MapFailure(error.Failure));
        }
        catch (Exception)
        {
            // Adapter thực tế cần telemetry đã ẩn dữ liệu nhạy cảm.
            return new SaveResult(SaveStatus.OutcomeUnknown);
        }
    }

    private static SaveStatus MapFailure(VendorFailure failure)
    {
        switch (failure)
        {
            case VendorFailure.Network:
                return SaveStatus.Offline;
            case VendorFailure.Unauthorized:
                return SaveStatus.AuthenticationRequired;
            case VendorFailure.Throttled:
                return SaveStatus.RateLimited;
            case VendorFailure.RevisionConflict:
                return SaveStatus.Conflict;
            case VendorFailure.BadPayload:
                return SaveStatus.InvalidData;
            default:
                return SaveStatus.OutcomeUnknown;
        }
    }
}
```

**Chỗ thực sự viết integration:** triển khai `IVendorSaveTransport` bằng API **đã được xác minh** của nhà cung cấp đang dùng:

1. Chuyển `userId/slotId/payload` thành request vendor cho phép.
2. Đăng nhập/refresh token theo luồng SDK, **không hard-code secret sản phẩm hoặc service account key** trong Unity Player.
3. Chuyển callback/exception/status code của vendor sang `VendorWriteReply` hoặc `VendorTransportException`.
4. Tuân thủ thread affinity của SDK: có API chỉ được gọi trên Unity main thread; không tự dùng `Task.Run` để “biến lời gọi thành async”.
5. Nếu provider không hỗ trợ `CancellationToken`, phân biệt **hủy chờ kết quả của UI** với **hủy tác vụ thực trên server**.
6. Nếu provider không hỗ trợ operation ID/idempotency, **không tuyên bố retry an toàn**; cần xác minh server state hoặc thiết kế endpoint riêng khi thật sự cần.

**Không giả định tên `IVendorSaveTransport.PutAsync` là method của SDK.** Đây là contract ví dụ của dự án; implementation cụ thể sẽ gọi namespace/API chính thức. Khi đổi nhà cung cấp hoặc nâng major version, chỉ phần bridge/adapter (và config/Player build) lý tưởng phải thay.

### Một chi tiết cần lưu ý về cancellation

Nếu người dùng rời scene sau khi request đã lên mạng, `cancellationToken` có thể được báo hủy **trước khi server hoàn tất**. Adapter ở trên vẫn có thể trả `Saved` nếu transport đã commit thành công rồi mới trả reply; presentation phải kiểm tra **scene còn sống** trước khi cập nhật UI. Nếu request bị hủy ở phía client, **không suy diễn** rằng server đã rollback. Trạng thái `OutcomeUnknown` dành cho những trường hợp timeout/lỗi không biết kết quả, không đồng nghĩa `Offline` chắc chắn chưa lưu.

## 6. Fake gateway: kiểm thử gameplay mà không cần mạng

Một fake có thể mô phỏng **lưu thành công, offline, xác thực thất bại, conflict** và kiểm tra operation ID được tái sử dụng. Fake phục vụ **unit tests và UI flows**, không thay thế test adapter với SDK thật.

Tạo file **`FakeSaveGateway.cs`** trong assembly Tests hoặc development-only:

```csharp
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

public enum FakeSaveMode
{
    Success,
    Offline,
    AuthenticationRequired,
    Conflict
}

public sealed class FakeSaveGateway : IGameSaveGateway
{
    private readonly Dictionary<string, string> slots =
        new Dictionary<string, string>();
    private readonly Dictionary<string, string> completedOperations =
        new Dictionary<string, string>();

    public FakeSaveMode Mode { get; set; } = FakeSaveMode.Success;
    public int ActualWrites { get; private set; }

    public Task<SaveResult> SaveAsync(
        SaveRequest request, CancellationToken cancellationToken)
    {
        if (cancellationToken.IsCancellationRequested)
            return Task.FromResult(
                new SaveResult(SaveStatus.Cancelled));

        switch (Mode)
        {
            case FakeSaveMode.Offline:
                return Task.FromResult(
                    new SaveResult(SaveStatus.Offline));
            case FakeSaveMode.AuthenticationRequired:
                return Task.FromResult(
                    new SaveResult(SaveStatus.AuthenticationRequired));
            case FakeSaveMode.Conflict:
                return Task.FromResult(
                    new SaveResult(SaveStatus.Conflict));
        }

        if (string.IsNullOrWhiteSpace(request.UserId) ||
            string.IsNullOrWhiteSpace(request.SlotId) ||
            string.IsNullOrWhiteSpace(request.OperationId) ||
            string.IsNullOrWhiteSpace(request.JsonPayload))
        {
            return Task.FromResult(
                new SaveResult(SaveStatus.InvalidData));
        }

        string operationScope =
            request.UserId + "|" + request.SlotId + "|" +
            request.OperationId;

        if (completedOperations.TryGetValue(
            operationScope, out string oldRevision))
        {
            return Task.FromResult(
                new SaveResult(SaveStatus.Saved, oldRevision));
        }

        string slotScope = request.UserId + "|" + request.SlotId;
        string revision = "fake-rev-" + (++ActualWrites);
        slots[slotScope] = request.JsonPayload;
        completedOperations.Add(operationScope, revision);

        return Task.FromResult(
            new SaveResult(SaveStatus.Saved, revision));
    }
}
```

Fake này có chủ đích **chạy đồng bộ và trả Task đã hoàn thành**, lưu trong RAM của test process. Nó không mô phỏng latency, serializer vendor, token expiration thật, cạnh tranh nhiều thiết bị, data persistence hoặc semantics mạng. Trong production, idempotency và phân quyền phải được thực hiện/đảm bảo **ở server**, không dựa vào dictionary nằm trên máy người chơi.

Một fake hữu ích nên cho phép điều khiển **một lỗi cụ thể mỗi test**. Nếu cần kiểm tra response đến chậm sau khi scene bị đóng, dùng fake có `TaskCompletionSource<SaveResult>` để test tự quyết thời điểm hoàn thành, tránh `Thread.Sleep` làm test bất định.

## 7. MonoBehaviour chỉ điều phối UI, không gọi SDK trực tiếp

Scene `SaveSlotLab` chứa `SavePanelPresenter`. Service được **Bootstrap inject** bằng `Bind(gateway)` trước khi cho phép nút Save. Không serialize vendor client vào prefab và không gọi `FindObjectOfType<VendorSdkManager>()` từ mọi UI panel.

Ví dụ file **`SavePanelPresenter.cs`**:

```csharp
using System;
using System.Threading;
using UnityEngine;
using UnityEngine.UI;
using TMPro;

public sealed class SavePanelPresenter : MonoBehaviour
{
    [SerializeField] private Button saveButton;
    [SerializeField] private TMP_Text statusText;

    private IGameSaveGateway gateway;
    private CancellationTokenSource pending;
    private bool busy;

    // Bootstrap gọi sau khi chọn provider thực hoặc fake.
    public void Bind(IGameSaveGateway saveGateway)
    {
        gateway = saveGateway;
    }

    [Serializable]
    private struct ProgressSnapshot
    {
        public int schemaVersion;
        public int completedChapter;
        public int coins;
    }

    // Chỉ async void ở ranh giới event từ UI; lỗi phải được bắt.
    public async void OnSaveClicked()
    {
        if (busy || gateway == null || !isActiveAndEnabled)
            return;

        busy = true;
        if (saveButton != null)
            saveButton.interactable = false;

        // Trong game thật, snapshot phải lấy từ GameState,
        // userId lấy từ phiên đăng nhập đã xác thực.
        var snapshot = new ProgressSnapshot
        {
            schemaVersion = 2,
            completedChapter = 4,
            coins = 120
        };

        var request = new SaveRequest(
            "demo-only-user",
            "slot-1",
            JsonUtility.ToJson(snapshot),
            Guid.NewGuid().ToString("N"));

        var ownedCancellation = new CancellationTokenSource();
        pending = ownedCancellation;
        CancellationToken token = ownedCancellation.Token;

        try
        {
            SaveResult result =
                await gateway.SaveAsync(request, token);

            // Một async operation có thể kết thúc sau scene unload.
            if (!this || !isActiveAndEnabled ||
                token.IsCancellationRequested)
                return;

            if (statusText != null)
            {
                // Dùng String Table/localization ở sản phẩm thật.
                statusText.text = Describe(result.Status);
            }
        }
        catch (Exception)
        {
            if (this && isActiveAndEnabled && statusText != null)
                statusText.text = "Không xác định kết quả lưu.";
        }
        finally
        {
            if (ReferenceEquals(pending, ownedCancellation))
                pending = null;
            ownedCancellation.Dispose();
            busy = false;

            if (this && isActiveAndEnabled && saveButton != null)
                saveButton.interactable = true;
        }
    }

    private void OnDisable()
    {
        // Không gọi Dispose ở đây: await/finally còn sở hữu CTS.
        if (pending != null)
            pending.Cancel();
    }

    private static string Describe(SaveStatus status)
    {
        switch (status)
        {
            case SaveStatus.Saved: return "Đã lưu.";
            case SaveStatus.Offline: return "Đang ngoại tuyến.";
            case SaveStatus.AuthenticationRequired:
                return "Cần đăng nhập lại.";
            case SaveStatus.Conflict:
                return "Tiến trình trên đám mây đã thay đổi.";
            case SaveStatus.RateLimited:
                return "Thử lại sau.";
            case SaveStatus.InvalidData:
                return "Dữ liệu lưu không hợp lệ.";
            case SaveStatus.Cancelled:
                return "Đã hủy chờ thao tác.";
            default:
                return "Chưa rõ kết quả lưu.";
        }
    }
}
```

### Các giới hạn của Presenter minh họa

- `"demo-only-user"`, `completedChapter = 4` và `coins = 120` là **dữ liệu bài học**, không dùng trong sản phẩm. Game thật lấy player identity đã đăng nhập và snapshot hiện tại; **server phải kiểm tra quyền**.
- `Guid.NewGuid()` tạo một `OperationId` **cho một lần bấm Save**. Nếu cần retry cùng ý định, tái sử dụng **đúng request/OperationId**, không tạo GUID mới cho mỗi lần thử.
- `busy` tránh gửi trùng khi người dùng bấm liên tục, nhưng là trạng thái **của panel**. Game có thể có nhiều điểm save cùng lúc; production nên có service-level queue/serialization theo slot.
- `OnDisable` phát cancellation; **nếu SDK không hỗ trợ hủy**, operation có thể còn chạy và `busy` chưa reset cho tới khi Task kết thúc. Đây là hành vi bảo thủ, không phải queue manager hoàn chỉnh.
- `await` từ Unity main thread thường tiếp tục trên captured Unity synchronization context khi không bị thay đổi context trong tầng gọi; với SDK dạng callback, cần **xác minh thread callback** và đưa mọi thao tác `UnityEngine`/TMP về main thread nếu cần. Không chạm UI từ thread pool.
- Text trạng thái trong code chỉ minh họa; game đa ngôn ngữ nên dùng **Unity Localization String Table**, không hard-code nội dung tiếng Việt trong presenter.
- Không hiện nguyên văn exception của SDK hoặc token trong HUD/log người dùng.

**Lợi ích của ranh giới:** để test SavePanelPresenter, inject `FakeSaveGateway`; với bản Player, Bootstrap inject `VendorSaveAdapter`. Scene/prefab/UI không phải biết SDK nào đang chạy.

## 8. Khởi tạo SDK, scene lifecycle và thread affinity

Một SDK thường cần **Initialize → Auth/Consent → Ready → Use → Shutdown**. Nếu initialization nằm trong `Awake` của mười prefab khác nhau, thứ tự gọi và scene unload có thể tạo nhiều instance/hook trùng lặp.

```text
Bootstrap scene
  ├── Config / environment selection (dev, staging, production)
  ├── Consent and privacy gate (nếu chức năng yêu cầu)
  ├── Vendor SDK init / health check
  ├── Auth/session provider
  ├── IGameSaveGateway binding
  └── Startup state: Ready / Degraded / Unavailable
          |
          v
Gameplay scene → request SaveAsync → UI hiển thị SaveResult
          |
          v
Logout / application shutdown → gỡ listeners / dừng operations
```

**Các nguyên tắc vòng đời:**

1. **Một owner rõ ràng** ở Bootstrap hoặc composition root; không dùng `DontDestroyOnLoad` cho nhiều SDK manager vô tình trùng nhau.
2. **Không chặn Main Thread khi init/network:** tránh `Task.Result`, `Wait()` hoặc busy-wait trên Unity main thread vì dễ deadlock/stall.
3. **Sẵn sàng không đồng nghĩa đã đăng nhập:** SDK initialized, network available, consent granted và user authenticated là các điều kiện khác nhau.
4. **Thời điểm gọi API:** khi chưa ready, trả một trạng thái phù hợp hoặc queue có giới hạn, không gọi SDK ngẫu nhiên rồi bắt exception.
5. **Khôi phục khi app pause/resume:** một số SDK giữ session/connection; kiểm tra trên Player, không tự giả định token vẫn hợp lệ.
6. **Thoát account:** xóa/cập nhật state đăng nhập, ngừng sử dụng identity cũ; các request chậm của user trước không được cập nhật UI của user mới.
7. **Callback registration:** subscribe/unsubscribe đúng một lần; tránh handler còn giữ tham chiếu đến Scene/GameObject bị Destroy.

### Unity main thread và callback thread

Gameplay như `transform.position`, UI TMP, Instantiate/Destroy và đa số `UnityEngine.Object` API phải được sử dụng đúng thread. Một SDK có thể hoàn thành `Task` trên thread pool hoặc gọi callback trên worker. **Không chạy SDK Unity-bound API trong `Task.Run` chỉ để “tăng tốc”.** Adapter/bridge phải biết thread yêu cầu của SDK; lớp UI chỉ cập nhật ở main thread, có thể cần main-thread dispatcher/lifecycle queue nếu callback không được marshal.

**Cancellation trong Unity có hai nghĩa:** (1) UI không còn muốn chờ/hiển thị kết quả; (2) SDK/server thật sự hỗ trợ abort. Không đồng nhất hai hành động. Cần request generation hoặc user/session ID nếu một callback chậm có thể đến sau khi người chơi đăng xuất hoặc chuyển scene.

## 9. Retry, timeout, idempotency và đồng bộ tiến trình

Retry không phải “catch Exception rồi gọi lại vô hạn”. Với save game, yêu cầu tính nhất quán **quan trọng hơn tạo cảm giác mọi request đều thành công**.

| SaveStatus | Hành động UX đề xuất | Retry tự động? |
| --- | --- | --- |
| `Saved` | Đánh dấu thành công sau xác nhận từ provider/server. | Không. |
| `Offline` | Giữ snapshot pending cục bộ theo chính sách offline, báo chưa sync. | Có điều kiện khi kết nối trở lại; cần operation ID và chính sách queue. |
| `AuthenticationRequired` | Yêu cầu đăng nhập/refresh token an toàn. | Sau khi auth phục hồi, không lặp request cũ với user khác. |
| `RateLimited` | Chờ theo retry-after/backoff và giới hạn attempts. | Có, nếu endpoint idempotent và có lịch hợp lý. |
| `Conflict` | So revision; merge/chọn version theo thiết kế. | **Không ghi đè tự động** nếu có nguy cơ mất tiến trình. |
| `InvalidData` | Validate schema/size; báo lỗi nội bộ. | Không retry cùng payload chưa sửa. |
| `OutcomeUnknown` | Kiểm tra trạng thái/revision/idempotency trước khi khẳng định. | Không tự mù quáng gửi request mới với operation ID khác. |
| `Cancelled` | Dừng chờ UI; không tuyên bố server rollback. | Tùy trạng thái thật của operation. |

### Backoff và giới hạn

Một chính sách ví dụ cho **network transient có xác nhận idempotency**: thử tối đa ba lần, chờ lần lượt khoảng **0,5 s → 1 s → 2 s** cộng jitter nhỏ, tôn trọng `Retry-After` khi provider trả về. Đây chỉ là ví dụ; số lần/thời gian phải dựa trên SLA, user experience, quota và chính sách của provider.

**Không retry purchase/transaction/payment giống như ghi một blob save đơn giản.** Giao dịch có thể cần receipt verification, acknowledgment và server reconciliation riêng; cùng một phương thức `Retry()` cho mọi dịch vụ có thể làm phát sinh double-charge hoặc mất trạng thái giao dịch.

### Race giữa hai bản save

Người chơi nhấn Save ở checkpoint A rồi 1 giây sau tới checkpoint B. Nếu hai request chạy song song và **B hoàn tất trước A**, bản A có thể ghi đè tiến trình mới. Các chiến lược:

- **Serialize theo slot:** chỉ một write in-flight, request mới đợi hoặc thay snapshot pending cũ theo luật.
- **Revision/ETag compare-and-swap** nếu backend hỗ trợ: ghi có điều kiện theo revision đã đọc.
- **Version/timestamp có quy tắc:** chỉ chấp nhận bản tiến trình hợp lệ mới hơn ở server; không tin hoàn toàn đồng hồ client.
- **Operation ID/idempotency:** chống xử lý trùng **cùng ý định**, nhưng **không tự giải quyết thứ tự A/B** nếu hai ý định khác nhau.
- **Offline queue:** lưu bền vững queue/snapshot theo sản phẩm, giới hạn bytes và số request, định nghĩa rõ logout hoặc xóa account.

Một thao tác timeout có thể đã được server chấp nhận. Vì vậy trạng thái hiển thị phải phân biệt **“đã lưu trên đám mây”** và **“đã lưu cục bộ, đang chờ đồng bộ”** thay vì trả `Saved` ngay khi gửi request.

## 10. Bảo mật, quyền riêng tư và tương thích dữ liệu khi nâng SDK

SDK có thể mở đường tới dữ liệu cá nhân hoặc hệ thống thanh toán. Cách ly code giúp **dễ kiểm soát nơi dữ liệu rời khỏi game**, nhưng chưa đủ nếu server/secret bị cấu hình sai.

### Những việc cần làm

- **Không nhúng server secret, private key hoặc service account credentials** vào Unity Player, Prefab, ScriptableObject hay log. Client có thể bị dịch ngược.
- **Không tin playerId/slotId gửi từ client** để quyết định quyền truy cập. Backend xác minh authenticated identity và ownership theo session/token.
- **TLS/HTTPS và xác thực endpoint** theo SDK/provider; không tắt kiểm tra certificate để sửa lỗi staging.
- Chỉ gửi payload cần thiết; tránh đưa email, raw device identifiers, vị trí thật hoặc chi tiết cá nhân vào save nếu không bắt buộc.
- Kiểm soát analytics/crash SDK theo quyền riêng tư, consent, khu vực phát hành và chính sách nền tảng. **Đổi SDK** có thể làm thay đổi dữ liệu SDK thu thập mặc định.
- Không log token, full save JSON, raw exception chứa credentials hoặc nội dung có thể xác định người dùng. Dùng mã lỗi, duration, build ID và correlation ID được xử lý phù hợp.
- Đặt giới hạn payload bytes, schema và sanitization trước khi gửi; xác thực lại dữ liệu khi đọc từ cloud.

### Schema save phải sống độc lập với phiên bản SDK

Trong payload, nên có trường như:

```json
{
  "schemaVersion": 2,
  "completedChapter": 4,
  "coins": 120
}
```

`schemaVersion = 2` là **phiên bản dữ liệu gameplay**, không phải `VendorSdk 2.x`. Khi nâng SDK từ bản A sang B, không nên tự đổi schema save trừ khi có lý do nghiệp vụ. Nếu phải đổi schema, cần **migration test từ dữ liệu đã được phát hành**:

1. Tải bản save cũ có field thiếu/mới, giá trị zero/null hoặc phiên bản chưa biết.
2. Parse theo schema cũ, migrate vào DTO hiện tại mà không làm mất progress.
3. Kiểm tra **read-old/write-new**, rollback hoặc forward compatibility theo policy sản phẩm.
4. Không âm thầm ghi đè bản save của người dùng thật chỉ để thử adapter mới. Dùng staging environment + tài khoản giả + backup.

**Schema migration** và **SDK upgrade** là hai thay đổi độc lập; chỉ kết hợp trong một release khi đã có dữ liệu kiểm thử/phương án rollback cho cả hai.

## 11. Kiểm thử theo lớp: fake không đủ, Player compile cũng không đủ

Một chiến lược có ý nghĩa cho khả năng nâng cấp gồm nhiều lớp, mỗi lớp trả lời câu hỏi khác nhau:

| Lớp test | Dùng gì? | Chứng minh được gì? | Không chứng minh được |
| --- | --- | --- | --- |
| **Unit/logic** | FakeSaveGateway trong EditMode/PlayMode. | Game xử lý Saved/Offline/Auth/Conflict, không gọi vendor trực tiếp. | SDK thật, network, native plugin. |
| **Adapter contract** | Cùng tập hợp ca test trên adapter cũ/mới với transport stub hoặc staging. | Mapping status, request/response, cancellation, semantics ID. | Tất cả OS/native issues. |
| **Sandbox integration** | Tài khoản test + endpoint staging/provider sandbox. | Auth/session, load/save thật, quotas, callbacks, dữ liệu trên backend. | Trải nghiệm device/end-user/production traffic. |
| **Unity Player smoke** | Android/iOS/Windows/macOS theo hỗ trợ, IL2CPP/Mono tương ứng. | Native linking, stripping, startup, scene reload, permissions. | Chịu tải production quy mô lớn. |
| **Performance/soak** | Player trên thiết bị thấp nhất và phiên hoạt động dài. | Startup, memory, GC, frame spikes, lỗi qua nhiều lần chuyển cảnh. | Toàn bộ fault modes hiếm ở production. |
| **Release monitoring** | Canary/telemetry đã thiết kế. | Sự cố thực và khả năng rollback. | Thay thế các lớp test trước đó. |

### Ví dụ EditMode test với fake

File **`SaveGatewayTests.cs`** sử dụng **Unity Test Framework/NUnit**. Vì fake trả **Task hoàn thành đồng bộ**, bài minh họa có thể kiểm tra `.Result` trong unit test **chỉ cho fake này**; không áp dụng pattern chặn thread đó lên SDK thật hoặc Main Thread khi chờ network.

```csharp
using System.Threading;
using NUnit.Framework;

public sealed class SaveGatewayTests
{
    [Test]
    public void SameOperationIdDoesNotWriteTwiceInFake()
    {
        var fake = new FakeSaveGateway();
        var request = new SaveRequest(
            "test-user", "slot-1", "{\"schemaVersion\":2}",
            "operation-123");

        SaveResult first = fake.SaveAsync(
            request, CancellationToken.None).Result;
        SaveResult second = fake.SaveAsync(
            request, CancellationToken.None).Result;

        Assert.AreEqual(SaveStatus.Saved, first.Status);
        Assert.AreEqual(first.RemoteRevision, second.RemoteRevision);
        Assert.AreEqual(1, fake.ActualWrites);
    }

    [Test]
    public void OfflineReturnsExplicitResult()
    {
        var fake = new FakeSaveGateway
        {
            Mode = FakeSaveMode.Offline
        };
        var request = new SaveRequest(
            "test-user", "slot-1", "{\"schemaVersion\":2}",
            "operation-456");

        SaveResult result = fake.SaveAsync(
            request, CancellationToken.None).Result;

        Assert.AreEqual(SaveStatus.Offline, result.Status);
        Assert.AreEqual(0, fake.ActualWrites);
    }

    [Test]
    public void AlreadyCancelledDoesNotWrite()
    {
        var fake = new FakeSaveGateway();
        using (var cts = new CancellationTokenSource())
        {
            cts.Cancel();
            var request = new SaveRequest(
                "test-user", "slot-1", "{\"schemaVersion\":2}",
                "operation-789");

            SaveResult result = fake.SaveAsync(
                request, cts.Token).Result;

            Assert.AreEqual(SaveStatus.Cancelled, result.Status);
            Assert.AreEqual(0, fake.ActualWrites);
        }
    }
}
```

### Contract test cho adapter mới cần những ca nào?

**Dùng cùng dữ liệu/tiêu chí qua các phiên bản**:

1. **Success:** request một slot hợp lệ → provider xác nhận; revision được giữ nguyên khi map.
2. **Offline và timeout:** phân biệt request chưa gửi với kết quả không rõ; không đánh `Saved` giả.
3. **Auth expired:** lỗi xác thực được trả về đúng; refresh/logout/relogin không dùng identity cũ.
4. **Conflict:** server trả revision conflict → gameplay không tự overwrite.
5. **Rate limit:** tôn trọng retry-after và giới hạn retry.
6. **Cancellation:** hủy UI sau khi đã gửi request; kết quả trễ không sửa UI scene cũ.
7. **Duplicate operation:** nếu provider có idempotency, retry cùng ID không tạo hai commit; nếu không hỗ trợ thì test chính sách riêng.
8. **Unicode/save schema:** tiếng Việt, ký tự đặc biệt, JSON version cũ/mới và giới hạn bytes.
9. **Threading:** callback tới từ thread nào, không truy cập Unity API trên worker.
10. **Repeated lifecycle:** init → login → save → logout → init lại; không còn listeners và token cũ.

**Một fake tự viết có thể mang cùng lỗi thiết kế với production adapter.** Vì vậy bắt buộc có một **đường kiểm chứng integration** tới SDK thật/sandbox và ít nhất một build Player cho các nền tảng mà game tuyên bố hỗ trợ.

## 12. Nâng SDK bằng quy trình có khả năng rollback

Không coi upgrade là thao tác “Package Manager → Update → Commit”. Lập kế hoạch theo **một thay đổi có kiểm soát**, có bằng chứng trước/sau.

| Giai đoạn | Việc cần làm | Kết quả cần giữ |
| --- | --- | --- |
| **0. Lập danh mục** | Tên SDK, version, nguồn package, license, native deps, yêu cầu min OS/Unity. | Dependency inventory và owner. |
| **1. Baseline** | Build bản hiện tại, chạy contract/sandbox/Player tests, thu crash/perf metrics. | Baseline commit, test report, save sample giả. |
| **2. Đọc thay đổi** | Changelog, migration guide, deprecations, breaking changes, privacy/permissions. | Bảng diff API/behavior/platform. |
| **3. Branch nâng cấp** | Pin package mới, chỉnh **bridge/adapter và config** trước; giới hạn phạm vi. | Branch riêng và change list nhỏ. |
| **4. Compile/test tự động** | Unity Editor compilation, EditMode tests, package resolve/asmdef checks. | Không lỗi compile/dependency. |
| **5. Sandbox contracts** | Chạy tất cả ca success/failure/auth/conflict/timeout trên SDK mới. | So expected vs actual của adapter cũ/mới. |
| **6. Player matrix** | Android/iOS/desktop theo sản phẩm, IL2CPP, startup, offline, scene lifecycle. | Log/build artifacts và smoke test rõ thiết bị. |
| **7. So hiệu năng** | Startup ms, GC, frame p95/p99, RAM, network bytes và thời gian save. | Before/after cùng điều kiện. |
| **8. Canary/feature flag** | Bật dần theo môi trường/nhóm người dùng khi phù hợp. | Crash/error-rate, sync success và rollback trigger. |
| **9. Phát hành** | Ghi version, migration, rollback/forward compatibility, monitoring. | Release notes và trách nhiệm theo dõi. |

### Ma trận diff cần lập khi đọc changelog

| Câu hỏi | Ví dụ điền |
| --- | --- |
| API gọi đổi không? | `OldClient.Write(callback)` → `NewClient.WriteAsync(...)` (minh họa, không phải tên SDK thật). |
| Phân loại lỗi có đổi không? | Timeout trước trả exception A, bản mới trả status B. |
| Default retry có đổi không? | Bản mới tự retry, adapter cũng retry → có nguy cơ nhân requests. |
| Auth/session có khác không? | Refresh token chỉ hoạt động sau initialize/consent. |
| Payload limit/schema có đổi không? | SDK mới có kiểm tra size chặt hơn. |
| Native deps/permissions có đổi không? | Android min SDK hoặc iOS privacy manifest/config. |
| IL2CPP/linker có lưu ý không? | Reflection/generic code cần preserve theo hướng dẫn chính thức. |
| Có cơ chế rollback không? | Manifest/lockfile và backend tương thích với bản client cũ. |

### Rollback không chỉ là hạ version package

Nếu SDK mới đã **thay dữ liệu trên server**, trở lại SDK cũ có thể không đọc được dữ liệu nữa. Kế hoạch rollback cần phân biệt:

- **Client rollback:** xây lại bản cũ với manifest/lockfile và config cũ. Trên mobile store, không luôn có khả năng ép người dùng quay về app cũ tức thì.
- **Feature flag/server switch:** tắt một đường integration mới hoặc chuyển sang safe mode nếu kiến trúc hỗ trợ.
- **Schema compatibility:** bảo đảm bản mới không ghi dữ liệu phá bản cũ, hoặc có migration/dual-read/backup phù hợp.
- **Auth/token behavior:** SDK cũ có còn đăng nhập được nếu nhà cung cấp thay giao thức/endpoint không?
- **Data ownership:** có thể đối soát save/purchase/leaderboard sau sự cố hay không?

Không dùng production user save để “thử nhanh” phương án rollback. Dùng staging hoặc dữ liệu được phép thử và có đường phục hồi.

## 13. Ma trận kiểm thử trên Unity Player và thiết bị đích

Đối với GAME_UNITY, **Editor PASS** không đủ khi SDK chứa native plugin. Chọn các target đúng cam kết phát hành; mỗi ca dưới đây cần ghi **Unity version, SDK version, OS, device và scripting backend**.

| Đối tượng | Kịch bản | Điều cần xác nhận |
| --- | --- | --- |
| **Unity Editor / Mono** | Init adapter, fake tests, sandbox đơn giản. | C# API, Editor compilation, DTO/error mapping. |
| **Windows/macOS Player** | Startup/login/save/offline/resume, nếu hỗ trợ desktop. | Native DLL/dylib, sandbox environment, file permissions. |
| **Android IL2CPP** | Clean install, login, save, airplane mode, resume, low-memory. | AAR/Gradle/ABI, Android permissions, callback threading, stripping. |
| **iOS IL2CPP** | Xcode build, cold start, save, background/foreground, entitlement. | Framework linking, signing, iOS version, privacy config. |
| **Máy RAM thấp** | Save trong lúc load scene/VFX, lặp 100 requests có kiểm soát. | Peak memory, GC, UI responsiveness, cancellation. |
| **Không có mạng / mạng yếu** | Timeout, DNS, kết nối lại, rate limiting. | Kết quả `Offline/OutcomeUnknown` và queue policy. |
| **Hai thiết bị / hai phiên** | A và B cùng sửa save slot. | Revision conflict, thứ tự ghi, không mất dữ liệu im lặng. |
| **Đổi account** | Logout user A rồi login user B khi A có request pending. | Không hiển thị/lưu nhầm tiến trình giữa tài khoản. |
| **Nâng từ bản cũ** | Thiết bị có local save và app version trước. | Đọc dữ liệu cũ, schema compatibility, có backup. |

### Các lỗi thường chỉ xuất hiện ở Player

- **Managed stripping/IL2CPP:** reflection, serializer hoặc generic callback của SDK bị loại; kiểm tra linker log và hướng dẫn preserve của vendor. Chỉ thêm `link.xml` có chủ đích khi có bằng chứng; không tắt stripping toàn dự án để che lỗi.
- **Android Gradle:** plugin kéo nhiều phiên bản cùng thư viện, duplicate classes hoặc min SDK mismatch.
- **iOS native linking:** framework thiếu, symbol/architecture không khớp, permission/entitlement chưa khai báo.
- **WebGL:** không tự giả định SDK native/threads/file APIs chạy giống mobile; nếu hỗ trợ, cần adapter/nền tảng tương ứng.
- **Editor sandbox khác Player:** environment variables/config, product identifiers, auth redirect URI và app signing có thể khác.

Mỗi phát hiện phải có **minimal reproduction case**, version cụ thể, device/OS, stack trace đã loại dữ liệu nhạy cảm và loại test (EditMode/PlayMode/Player). Đừng đánh dấu “SDK hỗ trợ Android” chỉ vì package có thư mục Android: **build và flow chính trên thiết bị thật** mới tạo bằng chứng.

## 14. Quan sát và đo tác động của SDK lên trải nghiệm

Một tích hợp SDK có thể compile và lưu thành công nhưng làm game giật khi vào combat, tăng startup hoặc chiếm RAM do cache/native allocations. Theo dõi cả **kết quả dịch vụ** lẫn **hiệu năng gameplay**.

| Metric | Mục đích | Lưu ý |
| --- | --- | --- |
| **Initialization duration** | SDK làm startup chậm bao nhiêu? | Đo cold start và warm start riêng. |
| **Request latency p50/p95/p99** | Save mất bao lâu, đuôi chậm có tăng sau upgrade không? | Tách network time, auth refresh và serialization. |
| **Success/error rate** | Offline/Auth/RateLimit/Conflict/Unknown tăng không? | Đếm theo operation và build/SDK version, tránh đếm trùng retry. |
| **Main Thread frame p95/p99** | Callback, serialization hoặc init gây hitch không? | Unity CPU Timeline trên Player. |
| **GC Alloc/frame / retained memory** | SDK/callback/cache có leak hoặc áp lực GC không? | Memory Profiler + platform process memory. |
| **Network bytes / retries** | Upgrade thay payload, log upload hay retry mặc định? | Giới hạn telemetry và quota; không thu payload nhạy cảm. |
| **Pending queue depth** | Offline queue có tăng vô hạn không? | Có cap/expiry và policy logout. |
| **Duplicate/late callbacks** | SDK mới gọi callback khác lifecycle không? | Test state sau scene unload/account switch. |

### ProfilerMarker ở biên ứng dụng

Khi đo tác động **đồng bộ của code gọi SDK**, có thể đặt `ProfilerMarker` quanh bước **serialize/submit request** và callback processing trên Unity main thread. Đừng bao quanh `await SaveAsync` rồi đọc marker như thể nó chứa **toàn bộ network latency**: profiler sample đồng bộ trên frame không đại diện thời gian tạm dừng bất đồng bộ.

Nên có hai phép đo tách biệt:

1. **Wall-clock elapsed** dùng timestamp/`Stopwatch` phù hợp từ lúc gửi request đến khi có kết quả; báo phân vị latency và kết quả.
2. **Main Thread/worker CPU time** dùng Unity Profiler Timeline/markers và frame stats; phát hiện serialization, callback hoặc GC spike.

**Số liệu minh họa, không phải kết quả đo:** trước nâng SDK, p95 save latency là 620 ms, CPU frame p99 là 15,1 ms; sau nâng, latency p95 là 760 ms và CPU p99 là 19,4 ms. Không kết luận nguyên nhân từ hai con số: cần xem **network, server, callback thread, GC và thời điểm người chơi tương tác**. Đo cùng device, scenario, mạng hoặc dùng staging với điều kiện kiểm soát được, chạy nhiều lượt A/B/A và ghi nhiễu.

## 15. Bài thực hành: SaveSlotLab nâng adapter SDK

**Bối cảnh:** một game Unity có scene `Bootstrap`, `Town` và `SaveSlotLab`. Người chơi có 1 save slot chứa `schemaVersion = 2`, `completedChapter = 4`, `coins = 120`. Đội muốn đổi SDK lưu đám mây phiên bản cũ sang phiên bản mới mà không sửa logic Quest/HUD/Gameplay và không đánh mất save đã tồn tại.

### Dữ kiện cố định

| Thành phần | Quy ước cho bài học |
| --- | --- |
| Contract | `IGameSaveGateway.SaveAsync` + `SaveRequest` + `SaveResult`. |
| Test user | `test-user` trên sandbox; production phải dùng identity đã xác thực. |
| Save slot | `slot-1`. |
| Payload | JSON schema 2 với chương hoàn thành và số coin như trên. |
| Thử lỗi | `Saved`, `Offline`, `AuthenticationRequired`, `Conflict`, `OutcomeUnknown`, `Cancelled`. |
| Adapter | `VendorSaveAdapter`; provider mới có bridge implementation riêng. |
| Fake | `FakeSaveGateway` dùng trong unit/UI test. |
| Build targets | Một Player desktop/Android/iOS **đúng target dự án**; không buộc hỗ trợ nền tảng không phát hành. |
| Đánh giá | Compile, contract, sandbox, Player, latency p95, Main Thread p99, memory, dữ liệu cũ. |
| Rollback | Khôi phục version package + adapter, xác minh server/schema vẫn tương thích. |

### Phần A — dựng biên tích hợp

1. Tạo `SaveContracts.cs` trong `Game.Core`; xác nhận GameFlow/Quest chỉ reference `IGameSaveGateway`, **không reference vendor assembly**.
2. Tạo `VendorSaveAdapter.cs` và `IVendorSaveTransport` trong Integration assembly. Viết một bridge thực cho SDK/version mà nhóm đang có, **theo tài liệu chính thức của version đó**, không tự đoán tên method.
3. Tạo `FakeSaveGateway` trong tests, inject fake cho `SavePanelPresenter`. Bấm Save từ UI, xác minh trạng thái `Saved`; đổi Mode thành Offline/Conflict, kiểm tra UI không báo lưu thành công.
4. Gắn Bootstrap làm **composition root**, inject gateway một lần khi service ready. Khi scene `SaveSlotLab` được unload, không có callback chậm nào sửa UI cũ.

### Phần B — kiểm thử hợp đồng trước khi nâng

5. Chạy ba unit tests ở mục 11 và thêm test cho `AuthenticationRequired`, `Conflict`, validation payload rỗng.
6. Dùng staging/sandbox của vendor thật để lưu `slot-1`, đọc lại bằng API thích hợp, ghi revision và đối chiếu JSON schema.
7. Mô phỏng mất mạng trước khi gửi, timeout sau khi request đã đi và retry với **cùng operation ID** nếu endpoint hỗ trợ idempotency. Ghi rõ trường hợp `OutcomeUnknown`.
8. Thử logout user A rồi login user B trong lúc một save đang pending; xác nhận adapter/game không ghép kết quả cũ vào user mới.
9. Lưu baseline report: Unity/SDK version, manifest+lock, build target, OS/device, pass/fail, cold init time và latency/GC.

### Phần C — nâng SDK có kiểm soát

10. Tạo branch nâng phiên bản, đọc release/migration notes, cập nhật đúng package và bridge/provider config. Nếu contract cần thay, **viết lý do và test tương thích** trước khi sửa gameplay.
11. Chạy lại tất cả unit + adapter contract tests trên version mới; báo cụ thể lỗi mapping/exception/return semantics khác bản cũ.
12. Build Player IL2CPP/Mono theo nền tảng thật, kiểm tra native dependencies, permissions, code stripping và lifecycle background/resume.
13. Thử **save cũ** của staging trên bản SDK mới; xác minh schema 2 được giữ, không mất `coins` hoặc `completedChapter` và không có silent overwrite.
14. So startup, request latency p50/p95/p99, CPU frame p99 và memory với baseline cùng điều kiện. Không lấy hai mạng/thiết bị khác nhau rồi quy toàn bộ chênh lệch cho SDK.
15. Thử một lần rollback trên staging: dùng lại client/adapter cũ theo manifest/lock và xác minh đọc được dữ liệu mới đã ghi **hoặc** giải thích hạn chế rõ ràng.

### Báo cáo thực hành

| Test ID | Ca | Bản SDK cũ | Bản SDK mới | Bằng chứng cần thu |
| --- | --- | --- | --- | --- |
| T01 | Unit fake + save UI | Điền PASS/FAIL | Điền PASS/FAIL | Test runner. |
| T02 | Adapter success + revision mapping | Điền | Điền | Contract trace đã ẩn secrets. |
| T03 | Offline/auth/rate-limit/conflict | Điền | Điền | Sandbox outcomes. |
| T04 | Timeout và retry idempotency | Điền | Điền | Operation ID + server state. |
| T05 | Late callback sau unload/logout | Điền | Điền | UI/scene state và logs. |
| T06 | Save schema 2 từ phiên bản cũ | Điền | Điền | Data comparison. |
| T07 | Player Android/iOS/desktop đích | Điền | Điền | Device/build/version, runtime logs. |
| T08 | IL2CPP stripping/native plugin | Điền | Điền | Player smoke output. |
| T09 | Startup/save latency + frame pacing | Điền | Điền | p50/p95/p99 cùng scenario. |
| T10 | Rollback đọc được dữ liệu | Điền | Điền | Staging rehearsal. |

**Tiêu chí đạt:** gameplay không reference kiểu SDK; fake chạy được offline; adapter cũ/mới cùng đáp ứng contract đã công bố; có bằng chứng Player trên target thực; save cũ không mất dữ liệu; biết trường hợp rollback có/không khả thi; báo rõ những ca chưa có sandbox/device để đo thay vì ghi PASS giả.

## 16. Chẩn đoán lỗi thường gặp khi nâng và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Đổi SDK phải sửa 20 MonoBehaviours | Gameplay phụ thuộc trực tiếp namespace/kiểu vendor. | Tạo port–adapter, chuyển mapping vào Integration. |
| Test chỉ chạy được khi login Internet | Thiếu fake, logic tạo SDK singleton bên trong UI. | Inject `IGameSaveGateway`, test với FakeSaveGateway. |
| Compile Editor PASS, Android build lỗi | AAR/Gradle duplicate classes, ABI/min SDK không khớp. | Dependency tree, plugin import settings và Player logs. |
| Editor OK nhưng IL2CPP crash | Reflection/generic stripping, native symbol/delegate không tương thích. | IL2CPP logs, vendor preserve notes, minimal Player reproduction. |
| Callback save sửa UI đã Destroy | Không cancel/không kiểm tra lifecycle hoặc không marshal về main thread. | Scene unload test, active/instance checks, cancellation policy. |
| Save báo thành công khi offline | Adapter map mọi exception thành `Saved` hoặc UI báo thành công khi request được gửi. | Test result mapping và server acknowledgment. |
| Timeout gây mất tiến trình mới | Retry với ID mới, request cũ đến muộn ghi đè. | Idempotency, slot serialization, revision/conflict tests. |
| User B thấy dữ liệu user A | SDK singleton giữ account/token cũ hoặc callback không scope identity. | Logout/login test, request/session generation, server auth checks. |
| SDK mới tự retry làm nhiều write | Adapter và SDK đều retry, chưa có giới hạn attempts. | Kiểm tra changelog và network logs, kiểm thử duplicate operation. |
| Upgrade làm save cũ parse sai | Schema đổi ngầm hoặc serializing numeric/enum khác. | Golden test files, migration test và schemaVersion. |
| Editor test fake PASS nhưng staging lỗi | Fake không mô phỏng credential, network, quotas và provider behavior. | Adapter contract + sandbox integration. |
| Dữ liệu log bị lộ | In raw token, payload hoặc exception chứa credentials. | Redaction policy, kiểm tra logs và telemetry fields. |
| Game giật mỗi lần gọi Save | JSON serialization trên Main Thread, callback logging/GC hoặc SDK sync work. | CPU Timeline, payload size, request latency và workload staging. |
| Hạ SDK version nhưng save vẫn lỗi | Server/data schema và auth protocol không tương thích ngược. | Rollback rehearsal, dual-read/migration plan. |
| Một plugin không chạy trên WebGL | Plugin/native/threads không được platform hỗ trợ. | Capability matrix và fallback/adapter riêng, không ép dùng bản native. |

## 17. Tự kiểm tra kiến thức

1. Vì sao bọc một SDK bằng singleton có cùng API vendor **chưa đủ** để cách ly?
2. `IGameSaveGateway` nên khai báo ở assembly nào và vì sao gameplay không nên reference namespace SDK?
3. `VendorSaveAdapter` và `IVendorSaveTransport` đảm nhiệm những khác biệt gì?
4. Làm sao kiểm tra gameplay khi không có tài khoản đám mây và không có mạng?
5. Vì sao fake test PASS không chứng minh SDK mới chạy được trên Android IL2CPP?
6. `SaveStatus.OutcomeUnknown` khác `Offline` và `Saved` như thế nào?
7. Nếu request A timeout rồi người dùng retry, `OperationId` phải được xử lý ra sao?
8. Vì sao cancellation của UI không đồng nghĩa server đã rollback save?
9. Trường hợp nào `Task.Run` để gọi SDK có thể gây lỗi trên Unity?
10. Vì sao một callback sau scene unload hoặc logout phải kiểm tra lifecycle/session?
11. Nâng SDK có tự yêu cầu tăng `schemaVersion` của save data không?
12. Vì sao server không được tin `UserId` do Unity Player gửi?
13. Khi SDK đổi cách tự retry, ứng dụng có nguy cơ gì nếu vẫn bật retry của adapter?
14. Contract test và sandbox integration test khác nhau về loại lỗi có thể bắt?
15. Changelog đề cập nâng min Android SDK hoặc thay iOS framework; cần thêm test gì?
16. `packages-lock.json` giúp gì khi cần tái tạo baseline/rollback?
17. Vì sao rollback gói SDK có thể thất bại dù client cũ vẫn build được?
18. Khi đo hiệu năng tích hợp, vì sao không dùng một ProfilerMarker quanh `await` làm tổng thời gian mạng?

**Gợi ý tự đối chiếu:**

1. Nếu nó vẫn trả kiểu SDK, quản lý auth và bị gọi trực tiếp khắp gameplay, thay vendor vẫn lan rộng.
2. Ở `Game.Core` hoặc lớp contract do game sở hữu; gameplay chỉ phụ thuộc port ổn định.
3. Adapter map request/result/failure; transport bridge chứa lời gọi API vendor thật và đặc thù lifecycle/thread.
4. Inject `FakeSaveGateway`, chạy unit/PlayMode UI tests và điều khiển trạng thái lỗi.
5. Fake không chứa native plugin/permissions/stripping, không test provider thật.
6. OutcomeUnknown không biết commit; Offline biết vấn đề kết nối nhưng phải xác nhận tại điểm nào; Saved cần acknowledgment đáng tin.
7. Giữ **cùng ID cho cùng ý định** nếu backend hỗ trợ; tránh tạo ID mới làm mất tác dụng dedup.
8. UI không chờ nữa không chứng minh request chưa đến server.
9. Khi SDK yêu cầu Unity main thread hoặc sử dụng UnityEngine API không thread-safe.
10. Scene/UI/identity có thể đã đổi; không dùng kết quả cũ để ghi vào context mới.
11. **Không.** SDK version và schema của gameplay độc lập; migration chỉ khi dữ liệu thật đổi.
12. Client có thể giả mạo; server phải xác thực token và kiểm tra quyền sở hữu save slot.
13. Double retry, vượt quota, request trùng và race thứ tự write.
14. Contract xác minh mapping/hành vi đã cam kết; sandbox xác minh SDK/provider/network/auth thực.
15. Clean Player builds, linking/permission/min OS/ABI/entitlement và runtime flow trên thiết bị được hỗ trợ.
16. Giúp khóa dependency graph để tái tạo đúng tập package cùng manifest, nhưng vẫn phải giữ những nguồn/fork ngoài có thể truy cập.
17. Backend/auth/schema mới có thể không tương thích; store mobile cũng không ép hạ app ngay.
18. `await` tạm dừng qua nhiều frame; cần wall-clock latency riêng và CPU Timeline để đo main-thread work.

**Kết luận:** cách ly SDK trong Unity là thiết kế **quyền sở hữu phụ thuộc**, không chỉ thêm một lớp wrapper. Hãy giữ hợp đồng thuộc gameplay, tập trung API vendor trong adapter/bridge, tổ chức asmdef/UPM có thể tái tạo và cung cấp fake để test không cần mạng. Mỗi lần nâng SDK cần kiểm thử **hành vi, lỗi, auth, dữ liệu cũ, cancellation, lifecycle và Player IL2CPP/native** cùng kế hoạch rollback đã diễn tập. Chỉ coi nâng cấp thành công khi game vẫn giữ được tiến trình người chơi, không rò dữ liệu và không phát sinh hồi quy đáng kể về trải nghiệm trên thiết bị đích.
