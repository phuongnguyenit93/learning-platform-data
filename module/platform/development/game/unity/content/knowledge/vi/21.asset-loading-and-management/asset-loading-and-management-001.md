# Phân biệt tham chiếu trực tiếp, Resources, AssetBundle và Addressables

> **Chương:** Tải và quản lý tài nguyên  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, viết hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một trò chơi có **prefab nhân vật**, **ảnh giao diện**, **âm thanh**, **vật phẩm theo mùa** và **các màn chơi bổ sung**. Nếu mọi asset được kéo thẳng vào scene thì lập trình rất đơn giản, nhưng khó quyết định tải nội dung mới theo nhu cầu. Nếu chuyển hết vào `Resources`, game dễ phình bản build và khó kiểm soát tài nguyên bị kéo theo. Nếu dùng `AssetBundle`, bạn có thể phân phối nội dung theo gói nhưng phải tự quản lý gói phụ thuộc và thời điểm dọn. `Addressables` giải quyết nhiều phần của việc đặt địa chỉ, tải bất đồng bộ và quản lý tham chiếu, song **không tự giải phóng bộ nhớ nếu code giữ handle mãi**.

Bài này giúp chọn đúng cơ chế theo **cách tham chiếu, cách đóng gói, thời điểm tải, khả năng cập nhật và quyền sở hữu tài nguyên**. Sau phần so sánh, bạn sẽ làm thử bốn cách hiển thị prefab trong Unity, đối chiếu cách giải phóng và nhận diện những lỗi thường gặp trong bản build.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **asset trong Project**, **asset được đóng gói trong bản build**, **asset đã được nạp vào bộ nhớ** và **instance được tạo trong scene**.
2. Sử dụng tham chiếu trực tiếp qua `[SerializeField]` cho tài nguyên có sẵn cùng scene/prefab.
3. Giải thích `Resources.Load`/`LoadAsync`, quy tắc đường dẫn và chi phí của thư mục `Resources`.
4. Hiểu quy trình tạo, tải và giải phóng `AssetBundle`, bao gồm các dependency và khác biệt giữa `Unload(false)`/`Unload(true)`.
5. Sử dụng `Addressables.InstantiateAsync`, kiểm tra kết quả và giải phóng bằng `Addressables.ReleaseInstance`.
6. So sánh thời gian tải, cập nhật nội dung, phụ thuộc package, kiểm thử và rủi ro memory leak giữa bốn cách.
7. Chọn giải pháp theo yêu cầu sản phẩm thay vì chuyển tất cả tài nguyên sang một cơ chế duy nhất.
8. Kiểm tra một scene thực hành qua cả **Play Mode** và **player build** trên nền tảng đích.

## 2. Trước tiên: “có tham chiếu” không đồng nghĩa “đang chiếm RAM”

Hãy phân biệt bốn khâu:

```mermaid
flowchart LR
    A["Asset trong Assets/"] --> B["Đưa vào player build hoặc content bundle"]
    B --> C["Nạp asset vào bộ nhớ khi cần"]
    C --> D["Instantiate / gán lên Renderer, UI, AudioSource"]
    D --> E["Bỏ instance và reference"]
    E --> F["Giải phóng asset/handle theo owner"]
```

| Khâu | Ví dụ | Điều phải kiểm tra |
| --- | --- | --- |
| **Nguồn** | `Assets/Prefabs/Crate.prefab` | File gốc do Unity Editor quản lý. |
| **Đóng gói** | Scene dependency, Resources data, AssetBundle, Addressables group | Asset có được đưa vào bản build? Có thể tải từ đâu? |
| **Nạp** | Tải prefab, texture hoặc audio vào bộ nhớ | Đồng bộ hay bất đồng bộ? Có cần chờ? |
| **Sử dụng** | `Instantiate(prefab)` tạo GameObject trong scene | Ai quản lý instance? Có tài nguyên chia sẻ không? |
| **Dọn** | `Destroy` instance, `Release` handle hoặc `Unload` bundle | Còn consumer nào cần asset không? |

Ba sự nhầm lẫn đặc biệt phổ biến:

- **`Destroy(instance)` không tương đương giải phóng mọi asset gốc.** Một prefab instance có thể dùng texture, material và audio còn được chia sẻ bởi đối tượng khác.
- **Xóa một biến C# không đồng nghĩa bộ nhớ native Unity được thu hồi ngay.** Bộ nhớ asset có thể vẫn được giữ bởi scene, handle, bundle, cache hoặc đối tượng khác.
- **“Tải bất đồng bộ” không có nghĩa không tốn CPU/GPU hoặc không tạo spike.** Giải nén, tạo GameObject, upload texture và khởi tạo script vẫn có thể làm tăng thời gian frame.

Trong ví dụ, “quyền sở hữu” nghĩa là: **ai yêu cầu tải, ai đang giữ quyền dùng, và ai chịu trách nhiệm gọi API dọn tương ứng**.

## 3. Tham chiếu trực tiếp: đơn giản và an toàn cho nội dung cố định

### 3.1. Cơ chế

Một script có thể giữ tham chiếu prefab đã kéo từ Project vào Inspector:

```csharp
using UnityEngine;

public sealed class DirectPrefabSpawner : MonoBehaviour
{
    [SerializeField] private GameObject prefab;
    [SerializeField] private Transform spawnPoint;

    private GameObject instance;

    public void Spawn()
    {
        if (prefab == null || spawnPoint == null)
        {
            Debug.LogWarning("Thiếu Prefab hoặc Spawn Point.", this);
            return;
        }

        Clear();
        instance = Instantiate(
            prefab, spawnPoint.position, spawnPoint.rotation
        );
    }

    public void Clear()
    {
        if (instance == null)
            return;

        Destroy(instance);
        instance = null;
    }

    private void OnDestroy()
    {
        Clear();
    }
}
```

Lưu thành `DirectPrefabSpawner.cs` và gắn lên một GameObject trong scene. Field `prefab` là **tham chiếu trực tiếp được serialize**, không phải một đường dẫn chuỗi. Khi scene/prefab tham chiếu asset và được đưa vào build, Unity xử lý phụ thuộc asset tương ứng theo quá trình build và tải.

**Không kết luận rằng mọi prefab kéo vào Inspector đều được nạp hết vào RAM ngay lúc mở ứng dụng.** Thời điểm thực tế phụ thuộc scene/prefab nào đang được nạp, đối tượng nào đang được sử dụng và cách Unity quản lý asset. Tuy nhiên, cách tham chiếu này tạo **dependency trực tiếp**, nên không cung cấp cơ chế tải nội dung từ CDN theo địa chỉ runtime.

### 3.2. Nên dùng khi nào?

Phù hợp với:

- Prefab Player, HUD, camera rig, vật phẩm cốt lõi có mặt trong scene;
- Material, Sprite, AudioClip nhỏ và cố định;
- `ScriptableObject` cấu hình được kéo qua Inspector;
- Những nơi **tính rõ ràng của dependency** quan trọng hơn việc tải nội dung linh hoạt.

Ưu điểm là dễ kiểm tra trong Inspector, ít code quản lý loader và an toàn khi đổi tên asset vì reference thường dựa vào metadata Unity chứ không phụ thuộc chuỗi path tự gõ.

Hạn chế: những asset phụ thuộc trực tiếp thường được đóng gói theo nội dung build liên quan; muốn thay đổi nội dung phân phối sau khi phát hành thường phải xây dựng lại phần nội dung hoặc bản player phù hợp. Nó cũng không giúp tải một danh mục asset chưa biết trước chỉ bằng key/string tại runtime.

## 4. Resources: truy cập bằng đường dẫn, nhưng không phải kho nội dung cập nhật từ xa

### 4.1. Cơ chế và đường dẫn

Đặt prefab tại:

```text
Assets/
└── Resources/
    └── Demo/
        └── ResourceOrb.prefab
```

Sau đó nạp bằng:

```csharp
GameObject prefab = Resources.Load<GameObject>(
    "Demo/ResourceOrb"
);
```

Đường dẫn truyền vào `Resources.Load`:

- Bắt đầu **sau** thư mục `Resources`, dùng dấu `/`;
- **Không chứa phần mở rộng** `.prefab`;
- Có thể lấy asset ở các thư mục `Resources` khác nhau, nhưng phải tránh đường dẫn trùng gây nhầm lẫn;
- Không phải đường dẫn hệ điều hành như `C:\...` hay URL CDN.

Asset hợp lệ nằm trong các thư mục `Resources` của Project được Unity xử lý để đưa vào nội dung build; bạn không cần một reference trong scene để nạp chúng ở runtime. Đó là điểm tiện lợi và cũng là nguyên nhân dễ khiến bản build chứa tài nguyên không còn cần.

### 4.2. Đồng bộ và bất đồng bộ

```csharp
// Đồng bộ: kết quả phải sẵn trước khi hàm trả về.
GameObject prefab = Resources.Load<GameObject>("Demo/ResourceOrb");
```

```csharp
// Trong một coroutine MonoBehaviour:
ResourceRequest request =
    Resources.LoadAsync<GameObject>("Demo/ResourceOrb");

yield return request;

GameObject prefab = request.asset as GameObject;
```

`LoadAsync` giúp tổ chức công việc tải theo operation, nhưng **không có nghĩa mọi công đoạn tạo instance hoặc upload tài nguyên đều không gây spike**. Cả hai cách vẫn dựa trên tài nguyên đã được đưa vào bản build; `Resources` không tự tạo gói cập nhật từ xa.

### 4.3. Giải phóng như thế nào?

- Nếu bạn tạo instance bằng `Instantiate`, gọi `Destroy(instance)` khi không còn cần.
- Asset nguồn đã nạp có thể vẫn còn reference từ nơi khác. `Resources.UnloadUnusedAssets()` cho phép Unity rà soát và giải phóng những asset không còn được sử dụng theo quy tắc của engine; đây là operation có chi phí, không gọi trong mỗi frame.
- `Resources.UnloadAsset(asset)` chỉ áp dụng cho **loại đối tượng thích hợp**; không dùng nó để cố giải phóng một GameObject prefab đang có instance. Với prefab, hãy quản lý instance/reference và lựa chọn thời điểm dọn phù hợp.
- Xóa một field C# không đảm bảo texture/material liên quan được giải phóng ngay.

**Không nên đặt toàn bộ project vào `Resources` chỉ vì tiện gọi `Load`.** Resources hữu ích cho lượng nhỏ nội dung dùng theo đường dẫn, prototype hoặc ứng dụng có catalog cố định. Khi nội dung lớn, phân phối theo nhóm hoặc cần cập nhật, Addressables thường thích hợp hơn.

## 5. AssetBundle: chủ động đóng gói và phân phối, đổi lại phải tự quản lý

### 5.1. AssetBundle là gì?

`AssetBundle` là định dạng gói dữ liệu asset mà Unity xây dựng theo platform/build target. Một bundle có thể chứa prefab, texture, audio, material, scene hoặc các nội dung được hỗ trợ. Ứng dụng có thể tải bundle từ file hoặc địa chỉ mạng qua API thích hợp.

Một chu trình cơ bản:

```mermaid
flowchart TD
    A["Editor: gán asset vào bundle"] --> B["BuildAssetBundles cho nền tảng đích"]
    B --> C["Phân phối file bundle + manifest/dependency"]
    C --> D["Runtime: tải bundle"]
    D --> E["LoadAsset / LoadAssetAsync"]
    E --> F["Instantiate hoặc dùng asset"]
    F --> G["Không còn consumer: dọn instance, bundle và asset"]
```

Không nhầm **bundle file** với **asset được nạp từ bundle**. Một `AssetBundle` là container; sau khi gọi `LoadAsset`, các object Unity có thể tiếp tục tồn tại ngay cả khi đã bỏ dữ liệu container theo cách phù hợp.

### 5.2. Hai dạng tải phổ biến

```csharp
// Đường dẫn file cục bộ trên nền tảng hỗ trợ:
AssetBundle bundle = AssetBundle.LoadFromFile(filePath);

GameObject prefab = bundle != null
    ? bundle.LoadAsset<GameObject>(assetName)
    : null;
```

```csharp
// Trong coroutine, khi dùng local file API:
AssetBundleCreateRequest operation =
    AssetBundle.LoadFromFileAsync(filePath);

yield return operation;

AssetBundle bundle = operation.assetBundle;
```

Với bundle tải từ mạng, thường dùng `UnityWebRequestAssetBundle.GetAssetBundle(url)` và kiểm tra `UnityWebRequest.result`; đừng coi `AssetBundle.LoadFromFile` là API HTTP.

**Giới hạn nền tảng:** đường dẫn `Application.streamingAssetsPath` không luôn là một file path đọc trực tiếp bằng `System.IO` trên mọi nền tảng (ví dụ nội dung có thể nằm trong archive của ứng dụng). Khi chạy Android/WebGL hoặc tải CDN, chọn API tải phù hợp với platform thay vì sao chép code file-path của bản desktop.

### 5.3. AssetBundle không tự quản lý dependency

Giả sử bundle `characters` chứa prefab và bundle `sharedmaterials` chứa material mà prefab cần dùng. Với workflow bundle thủ công, bạn phải chú ý:

- Build đúng **BuildTarget** và phiên bản Unity tương thích;
- Phân phối bundle cùng manifest/hash/version tương ứng;
- Xác định và tải các bundle phụ thuộc **trước khi cần asset bên trong**;
- Quản lý cache/cập nhật file bundle, kể cả trường hợp mạng lỗi hoặc phiên bản không khớp;
- Không đóng gói trùng cùng texture/material vào nhiều bundle một cách vô tình;
- Đếm hoặc theo dõi consumer trước khi unload bundle dùng chung.

AssetBundle giúp **phân phối nội dung tách khỏi player** nếu bạn thiết kế hạ tầng phù hợp, nhưng **không tự làm toàn bộ việc download, catalog, dependency, retry và refcount**. Những phần đó là trách nhiệm của pipeline và code ứng dụng.

### 5.4. Phân biệt Unload(false) và Unload(true)

| Lệnh | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `bundle.Unload(false)` | Giải phóng dữ liệu container bundle nhưng **giữ các object đã load từ bundle** đang tồn tại. | Không đồng nghĩa lập tức thu hồi mọi RAM của prefab, texture và instance đã dùng. |
| `bundle.Unload(true)` | Unload cả những object đã nạp từ bundle. | Có thể làm các reference/instance vẫn dùng asset trở nên không hợp lệ. |
| `Destroy(instance)` | Hủy một clone GameObject trong scene. | Không tự xử lý toàn bộ bundle, dependency và các asset còn dùng chung. |

Đối với nội dung được chia sẻ cho nhiều scene/NPC, **không gọi `Unload(true)` khi vẫn còn consumer**. Với một demo đơn giản, `Unload(false)` sau khi dùng và `Destroy(instance)` khi kết thúc thể hiện rằng container và object khác nhau; việc giải phóng asset không còn tham chiếu là bước khác cần kiểm tra theo vòng đời.

## 6. Addressables: địa chỉ logic và ownership theo operation handle

### 6.1. Addressables bổ sung điều gì?

`Addressables` là package tổ chức asset theo **address/key/label**, groups và profile tải local/remote. Ở nhiều workflow, Addressables **xây dựng và sử dụng AssetBundles bên dưới**, đồng thời cung cấp cơ chế định vị asset, xử lý phụ thuộc và quản lý reference count thông qua các operation handle.

Ví dụ một prefab có address `demo/addressable-orb`:

```csharp
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

// Bắt đầu tải asset:
AsyncOperationHandle<GameObject> handle =
    Addressables.LoadAssetAsync<GameObject>(
        "demo/addressable-orb"
    );
```

**Lưu ý:** đoạn trên là snippet, chưa đủ xử lý kết quả/lifecycle. Phải đợi handle hoàn tất, kiểm tra `Status`, và cuối cùng gọi `Addressables.Release(handle)` đúng một lần cho quyền sở hữu đã nhận. Phần thực hành có ví dụ hoàn chỉnh cho tạo instance.

### 6.2. LoadAsset và Instantiate không phải một việc

| API | Nhận được | Cách quản lý |
| --- | --- | --- |
| `Addressables.LoadAssetAsync<T>(key)` | Handle tới asset đã tải. | Đợi kết quả, dùng asset, `Addressables.Release(handle)` khi không còn cần. |
| `Instantiate(prefab)` từ prefab đã tải | Clone thông thường. | `Destroy(clone)` khi xong; **giữ load handle** khi clone còn cần asset/dependency. |
| `Addressables.InstantiateAsync(key, ...)` | Handle tới một instance do Addressables tạo. | Dùng `Addressables.ReleaseInstance(handle)` hoặc overload phù hợp để dọn instance và dependency. |
| `Addressables.LoadAssetsAsync<T>` | Operation tải nhóm asset theo keys/label. | Quản lý handle và kết quả theo lifecycle của nhóm. |

**Sai lầm nguy hiểm:** tải prefab bằng `LoadAssetAsync`, `Instantiate` clone rồi `Release` load handle ngay trong khi clone vẫn dùng texture/material từ prefab. Addressables không tự đếm những clone do `Object.Instantiate` tạo ngoài API Addressables; giải phóng handle quá sớm có thể làm mất tài nguyên phụ thuộc. Hãy giữ quyền sở hữu load handle cho đến khi các clone liên quan đã được dọn, hoặc dùng `Addressables.InstantiateAsync`/`ReleaseInstance`.

### 6.3. Addressables không tự tải nội dung mới từ Internet

Để có nội dung cập nhật sau khi phát hành, cần cấu hình thực sự:

1. Nhóm Addressables có Build/Load Path phù hợp (local hoặc remote).
2. Một catalog, profile và bộ bundle tương ứng đã được build, phân phối đúng.
3. Server/CDN cung cấp các file mà client được cấu hình để truy cập.
4. Có chính sách cập nhật catalog/content, cache và tương thích phiên bản.
5. Có thông báo/lỗi dự phòng nếu thiết bị offline hoặc tải asset thất bại.

Chỉ thêm component `Addressable` lên prefab **không tự tạo CDN hay hệ thống hot-update hoàn chỉnh**. Nội dung local vẫn có thể được đóng gói cùng player. Một số nội dung/cấu hình code không thể thay thế đơn giản bằng asset từ xa, tùy nền tảng và yêu cầu sản phẩm.

### 6.4. Khi nào nên chọn Addressables?

Phù hợp với:

- Danh mục nhiều prefab/texture/audio được mở theo khu vực hoặc tiến trình;
- Màn chơi, skin, sự kiện theo mùa được tổ chức thành nhóm;
- Tải bất đồng bộ với dependency chung;
- Nội dung local/remote theo profile, khi có hạ tầng build và phân phối;
- Dự án cần quan sát và giảm lỗi ownership bằng handle thống nhất.

Đổi lại, bạn phải cài package và thiết lập groups, profile, build content, kiểm soát catalog, xử lý kết quả trả về muộn và **Release handle** khi hết quyền sở hữu. Addressables không loại bỏ hoàn toàn công việc tối ưu bộ nhớ.

## 7. Bảng so sánh quyết định

| Tiêu chí | Tham chiếu trực tiếp | Resources | AssetBundle | Addressables |
| --- | --- | --- | --- | --- |
| **Cách định vị** | Field serialized/reference trên scene/prefab. | Path string trong `Resources`. | Bundle file + asset name/path. | Address/key/label hoặc `AssetReference`. |
| **Đưa vào nội dung phát hành** | Qua scene/prefab và dependency được tham chiếu. | Nội dung trong các thư mục `Resources`. | Các bundle được build/phân phối riêng; có thể đặt trong player hoặc remote. | Theo groups/profile; thường xây bundle local/remote. |
| **Tải theo nhu cầu** | Giới hạn bởi reference/scene và cách preload. | `Resources.Load/LoadAsync`. | `LoadFromFile/UnityWebRequestAssetBundle`, `LoadAssetAsync`. | `LoadAssetAsync/InstantiateAsync`. |
| **Cập nhật nội dung độc lập player** | Thường phải build/phát hành lại nội dung liên quan. | Thường phải build/phát hành lại player. | Có thể, nếu đã thiết kế bundle/version/hosting. | Có thể, nếu remote groups/catalog/content pipeline đã cấu hình. |
| **Dependency và refcount** | Unity quản lý theo scene/asset reference. | Unity quản lý asset, nhưng logic dùng tài nguyên do code chịu trách nhiệm. | Phần lớn bạn tự quản lý bundle phụ thuộc và lifecycle. | Package hỗ trợ dependency/reference count qua handles. |
| **Dọn theo cơ chế chính** | `Destroy` instance; bỏ reference/scene. | `Destroy` instance; cân nhắc `UnloadUnusedAssets` khi phù hợp. | `Unload(false/true)` theo ownership, dọn clone/asset phụ thuộc. | `Release` hoặc `ReleaseInstance` đúng API và đúng owner. |
| **Độ phức tạp ban đầu** | Thấp | Thấp | Cao | Trung bình đến cao |
| **Rủi ro dễ gặp** | Phụ thuộc cứng, khó tải danh mục động. | Build lớn, path sai, quản lý tải thủ công. | Thiếu dependency, bundle/version sai, unload nhầm. | Leak handle, cấu hình group/catalog sai, giải phóng sớm. |

### 7.1. Chọn theo nhu cầu, không theo “mới nhất”

- **Prefab luôn có trong level:** dùng tham chiếu trực tiếp, đơn giản và dễ bảo trì.
- **Vài icon hoặc prefab dùng đường dẫn string trong prototype nhỏ:** `Resources` có thể đủ; tránh mở rộng thành kho mọi nội dung.
- **Có pipeline bundle tùy chỉnh hoặc bắt buộc tích hợp hệ phát hành riêng:** `AssetBundle` trực tiếp có thể phù hợp nếu đội ngũ chấp nhận tự quản dependency và bộ nhớ.
- **Danh mục nội dung lớn, tải theo nhu cầu, local/remote hoặc nhiều bundle chia sẻ:** ưu tiên đánh giá `Addressables`.
- **Một game có thể phối hợp nhiều cách:** UI cốt lõi tham chiếu trực tiếp, nội dung mở rộng qua Addressables, nhưng phải tránh đóng gói trùng asset/dependency không cần thiết.

Vấn đề cần kiểm chứng cuối cùng là **bản build có đúng asset, thời điểm tải có phù hợp và bộ nhớ có được giải phóng khi consumer kết thúc hay không**.

## 8. Thực hành A: direct reference so với Resources

### 8.1. Chuẩn bị prefab và scene

Tạo scene `Assets/Scenes/AssetLoadingLab.unity`:

1. Tạo `Assets/Prefabs/DirectCube.prefab` từ một Cube có màu khác biệt; sau khi tạo prefab, xóa Cube mẫu khỏi scene.
2. Tạo `Assets/Resources/Demo/ResourceOrb.prefab` từ Sphere, rồi xóa Sphere mẫu khỏi scene.
3. Tạo Empty GameObject `SpawnPoint` tại khoảng `(0, 1, 0)`.
4. Tạo Empty GameObject `LoadDemo` và gắn script `DirectResourcesPreview` bên dưới.
5. Tạo Canvas có các nút **Spawn Direct**, **Spawn Resources**, **Clear**; đảm bảo EventSystem/UI Input Module hoạt động với input backend dự án.
6. Đặt camera nhìn về SpawnPoint và có ánh sáng để thấy cả hai loại prefab.

Đây là bài demo **không dùng vật lý gameplay**: prefab chỉ để quan sát quá trình nạp và tạo GameObject. Nếu Cube/Sphere có collider cũng không ảnh hưởng bản chất so sánh.

### 8.2. Script `DirectResourcesPreview.cs`

```csharp
using UnityEngine;

public sealed class DirectResourcesPreview : MonoBehaviour
{
    [SerializeField] private GameObject directPrefab;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private string resourcesPath =
        "Demo/ResourceOrb";

    private GameObject currentInstance;

    public void SpawnDirect()
    {
        if (directPrefab == null)
        {
            Debug.LogWarning("Thiếu direct prefab.", this);
            return;
        }

        Replace(directPrefab);
    }

    public void SpawnResources()
    {
        GameObject loaded = Resources.Load<GameObject>(
            resourcesPath
        );

        if (loaded == null)
        {
            Debug.LogError(
                "Resources không tìm thấy: " + resourcesPath,
                this
            );
            return;
        }

        Replace(loaded);
    }

    private void Replace(GameObject prefab)
    {
        if (spawnPoint == null)
        {
            Debug.LogError("Thiếu SpawnPoint.", this);
            return;
        }

        Clear();

        currentInstance = Instantiate(
            prefab,
            spawnPoint.position,
            spawnPoint.rotation
        );
    }

    public void Clear()
    {
        if (currentInstance == null)
            return;

        Destroy(currentInstance);
        currentInstance = null;
    }

    private void OnDestroy()
    {
        Clear();
    }
}
```

Gán `DirectCube.prefab` vào field **Direct Prefab**, `SpawnPoint` vào **Spawn Point** và `Resources Path = Demo/ResourceOrb`. Nối Button.onClick với ba phương thức public.

**Quan sát:**

- **Spawn Direct:** tạo Cube từ asset đã tham chiếu trong Inspector.
- **Spawn Resources:** loader tìm prefab bằng path string, nếu path sai sẽ nhận `null` và log.
- **Clear:** xóa instance hiện hành, không xóa prefab trong Project.
- Đổi tên thư mục/asset ResourceOrb nhưng không cập nhật path → có thể gây lỗi runtime. Với direct reference, đổi tên asset trong Project thường vẫn giữ liên kết serialized khi metadata còn nguyên.
- Việc gọi Clear không bắt buộc khiến bộ nhớ của asset giảm ngay; để kiểm tra bộ nhớ phải dùng Profiler và hiểu reference còn tồn tại.

## 9. Thực hành B: build và nạp AssetBundle thủ công

Phần này dùng **local AssetBundle** để minh họa package/lifetime. Ví dụ runtime hướng tới môi trường file path thông thường (như desktop). Với Android/WebGL hoặc CDN, cần dùng API tải phù hợp nền tảng như `UnityWebRequestAssetBundle`.

### 9.1. Build một bundle từ Editor

1. Tạo `Assets/Prefabs/BundleCapsule.prefab`.
2. Trong Inspector của prefab, gán **AssetBundle name** là `demobundle` theo giao diện asset bundle workflow của Editor tương ứng.
3. Tạo thư mục `Assets/Editor` nếu chưa có; trong thư mục đó lưu script build dưới đây.
4. Chọn **Tools → Asset Loading Lab → Build Demo Bundles**.
5. Kiểm tra thư mục `Assets/StreamingAssets` có file bundle `demobundle` và các file manifest/catalog liên quan do pipeline tạo.
6. Trong player build, các file dưới StreamingAssets có thể được đóng gói cùng ứng dụng; đây là demo **local content**, không phải demo tải remote.

Script **`Assets/Editor/BuildDemoBundles.cs`** (Editor-only, không đặt vào thư mục runtime):

```csharp
#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEngine;

public static class BuildDemoBundles
{
    [MenuItem("Tools/Asset Loading Lab/Build Demo Bundles")]
    public static void Build()
    {
        const string output = "Assets/StreamingAssets";

        Directory.CreateDirectory(output);

        BuildPipeline.BuildAssetBundles(
            output,
            BuildAssetBundleOptions.None,
            EditorUserBuildSettings.activeBuildTarget
        );

        AssetDatabase.Refresh();
        Debug.Log("Đã build bundle vào " + output);
    }
}
#endif
```

**Cảnh báo quan trọng:** bundle phải được build cho **platform mục tiêu**. Nếu đổi BuildTarget, hãy build lại bundle tương ứng. Khi bundle có dependency giữa nhiều gói, không được chỉ copy một file chính rồi bỏ các bundle phụ thuộc.

### 9.2. Script `LocalBundlePreview.cs`

```csharp
using System.IO;
using UnityEngine;

public sealed class LocalBundlePreview : MonoBehaviour
{
    [SerializeField] private string bundleFile = "demobundle";
    [SerializeField] private string assetName =
        "assets/prefabs/bundlecapsule.prefab";
    [SerializeField] private Transform spawnPoint;

    private AssetBundle loadedBundle;
    private GameObject currentInstance;

    public void Spawn()
    {
        if (loadedBundle != null || spawnPoint == null)
        {
            Debug.LogWarning(
                "Bundle đang được dùng hoặc thiếu SpawnPoint.", this
            );
            return;
        }

        string path = Path.Combine(
            Application.streamingAssetsPath,
            bundleFile
        );

        loadedBundle = AssetBundle.LoadFromFile(path);

        if (loadedBundle == null)
        {
            Debug.LogError("Không thể mở bundle: " + path, this);
            return;
        }

        GameObject prefab =
            loadedBundle.LoadAsset<GameObject>(assetName);

        if (prefab == null)
        {
            Debug.LogError(
                "Không tìm thấy asset: " + assetName, this
            );

            // Không có asset đang dùng trong demo này.
            loadedBundle.Unload(false);
            loadedBundle = null;
            return;
        }

        currentInstance = Instantiate(
            prefab, spawnPoint.position, spawnPoint.rotation
        );
    }

    public void Clear()
    {
        if (currentInstance != null)
        {
            Destroy(currentInstance);
            currentInstance = null;
        }

        if (loadedBundle != null)
        {
            // Dọn container; asset đã load có vòng đời riêng.
            loadedBundle.Unload(false);
            loadedBundle = null;
        }
    }

    private void OnDestroy()
    {
        Clear();
    }
}
```

Gắn script lên một GameObject khác trong scene, gán SpawnPoint, thêm hai nút **Spawn Bundle** và **Clear Bundle** để gọi `Spawn()`/`Clear()`.

**Cách xác minh tên asset:** giá trị trong `assetName` phải khớp với tên asset bên trong bundle. Nếu khác, tạm log danh sách `loadedBundle.GetAllAssetNames()` khi debug, rồi cập nhật Inspector. Đường dẫn bundle file và tên asset trong bundle **là hai giá trị khác nhau**.

**Giới hạn của demo:** `LoadFromFile` và `LoadAsset` là cách **đồng bộ**, có thể gây khựng frame với gói lớn. `Unload(false)` không thu hồi toàn bộ asset đã load; nó thể hiện sự khác biệt giữa container và object. Trong game thật, cần xử lý dependency, tải async, version, cache và cleanup khi không còn consumer; không gọi `Unload(true)` nếu asset vẫn được dùng ở nơi khác.

## 10. Thực hành C: Addressables và giải phóng instance đúng API

### 10.1. Thiết lập

1. Cài package **Addressables** (`com.unity.addressables`) tương thích Unity Editor qua Package Manager.
2. Tạo prefab `Assets/Prefabs/AddressableOrb.prefab`.
3. Đánh dấu prefab là **Addressable**; đặt address đúng `demo/addressable-orb`.
4. Đặt prefab vào một **local Addressables group** trong demo; tạo Addressables Settings nếu Editor yêu cầu.
5. Chạy workflow **Build Addressables Content** tương ứng phiên bản package trước khi thử player build. Với Play Mode trong Editor, một số chế độ có thể dùng asset database hoặc nội dung đã build; test build thật để xác nhận cấu hình.
6. Trong `AssetLoadingLab.unity`, tạo Empty GameObject `AddressablesDemo` và gắn script bên dưới, gán SpawnPoint.
7. Nối UI Button **Spawn Addressable** tới `Spawn()` và **Clear Addressable** tới `Clear()`.

### 10.2. Script `AddressablePreview.cs`

Code dùng callback `Completed`, vì operation có thể hoàn tất **sau khi panel/scene đã tắt**. Khi kết quả cũ về muộn, callback tự giải phóng instance thay vì bỏ quên handle.

```csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressablePreview : MonoBehaviour
{
    [SerializeField] private string addressKey =
        "demo/addressable-orb";
    [SerializeField] private Transform spawnPoint;

    private int requestVersion;
    private AsyncOperationHandle<GameObject> displayedHandle;
    private bool hasDisplayedHandle;

    public void Spawn()
    {
        if (spawnPoint == null ||
            string.IsNullOrWhiteSpace(addressKey))
        {
            Debug.LogError(
                "Thiếu SpawnPoint hoặc Addressable key.", this
            );
            return;
        }

        int myVersion = ++requestVersion;
        Vector3 position = spawnPoint.position;
        Quaternion rotation = spawnPoint.rotation;

        AsyncOperationHandle<GameObject> pending =
            Addressables.InstantiateAsync(
                addressKey, position, rotation
            );

        pending.Completed += result =>
        {
            // Lỗi tải vẫn phải dọn operation handle.
            if (result.Status != AsyncOperationStatus.Succeeded)
            {
                Debug.LogWarning(
                    "Không tải được address: " + addressKey
                );

                if (result.IsValid())
                    Addressables.Release(result);

                return;
            }

            // Scene/UI có thể đã mất hoặc người chơi chọn lần mới.
            if (this == null ||
                !isActiveAndEnabled ||
                myVersion != requestVersion)
            {
                Addressables.ReleaseInstance(result);
                return;
            }

            // Chỉ kết quả hiện hành được phép thay preview.
            ReleaseDisplayed();

            displayedHandle = result;
            hasDisplayedHandle = true;
        };
    }

    public void Clear()
    {
        // Làm vô hiệu mọi yêu cầu chưa hoàn tất.
        requestVersion++;
        ReleaseDisplayed();
    }

    private void ReleaseDisplayed()
    {
        if (!hasDisplayedHandle)
            return;

        if (displayedHandle.IsValid())
            Addressables.ReleaseInstance(displayedHandle);

        hasDisplayedHandle = false;
    }

    private void OnDisable()
    {
        Clear();
    }

    private void OnDestroy()
    {
        Clear();
    }
}
```

### 10.3. Vì sao callback này an toàn hơn việc “load rồi quên”?

- Mỗi lượt `Spawn` tăng `requestVersion`. Chỉ request mới nhất và component còn active mới được quyền **giữ** instance.
- Nếu một request **thất bại**, handle được `Release` khi còn hợp lệ.
- Nếu request hoàn tất **sau khi scene/panel bị tắt** hoặc có request mới hơn, instance được `ReleaseInstance` ngay khi nhận kết quả.
- Với instance đang hiển thị, `Clear`/`OnDisable`/`OnDestroy` gọi `ReleaseInstance` **một lần cho quyền sở hữu đó**; không dùng `Destroy` thường rồi quên handle.
- Code không giả định có thể hủy ngay operation đang chạy. **Đánh dấu kết quả cũ rồi dọn khi hoàn tất** là cách xử lý khi API tải không cung cấp cancellation trực tiếp.
- Nếu request mới **thất bại**, instance trước đó có thể tiếp tục hiển thị; đây là chính sách “giữ preview hợp lệ cuối cùng”. Một sản phẩm muốn xóa ngay preview cũ khi người chơi chọn mới có thể gọi `ReleaseDisplayed()` từ đầu `Spawn` theo UX riêng.

Với nhiều đối tượng cùng dùng asset, Addressables quản lý refcount qua các handle nhưng **caller vẫn phải Release từng quyền sở hữu của mình**. Không tự giữ một handle trong `static` vô hạn, cũng không gọi Release hai lần cho cùng instance. Khi cần tải nhiều asset theo label hoặc giữ prefab lâu để tạo nhiều clone, xây một loader/service có hợp đồng ownership rõ thay vì mở rộng vô hạn script nút bấm trên.

### 10.4. Addressables profile và nội dung remote

Sau khi demo local chạy đúng, có thể thử remote:

1. Tạo group dùng Build/Load Paths remote theo profile.
2. Chuẩn bị hosting cho bundle và catalog tương ứng; kiểm tra đường dẫn tải từ player.
3. Build Addressables content, đưa file tới server/CDN theo pipeline đã định.
4. Xử lý lỗi mạng, thời gian chờ, không đủ dung lượng, cache/version và catalog update.
5. Kiểm tra offline: khi tài nguyên chưa nằm trong cache và không có mạng, cần thông báo/fallback thay vì để UI chờ vô hạn.

Không coi remote Addressables là thay thế cho kiểm tra phiên bản Unity, dependency hoặc quy tắc kiểm duyệt nội dung. Nếu một nội dung phụ thuộc code C# mới chưa có trong player, chỉ thay bundle asset có thể không đủ để tính năng chạy.

## 11. Quyền sở hữu tài nguyên: năm tình huống phải phân biệt

| Tình huống | Owner thực tế | Dọn đúng |
| --- | --- | --- |
| Scene có prefab serialized reference | Scene/component dùng prefab và các clone đã tạo | Destroy clone; Unity xử lý asset theo scene/reference. |
| `Resources.Load` rồi Instantiate | Component tải/clone | Destroy clone, bỏ reference; UnloadUnusedAssets khi hợp lý. |
| AssetBundle được mở để tải prefab | Loader/service giữ bundle và dependency | Dọn instance, cân nhắc Unload(false/true) đúng thời điểm; giải phóng dependency khi hết consumer. |
| `Addressables.LoadAssetAsync` rồi Instantiate thường | Loader giữ **load handle**, đồng thời sở hữu các clone | Destroy clone trước khi Release load handle. |
| `Addressables.InstantiateAsync` | Loader nhận **instance handle** | `ReleaseInstance(handle)` đúng một lần khi hết sử dụng. |

### 11.1. Scene đổi lúc asset còn đang tải

Giả sử người chơi mở cửa hàng, bấm skin A rồi nhanh chóng chuyển scene. Tải A hoàn tất sau khi cửa hàng đã bị Destroy:

- Với `Resources.LoadAsync` hoặc `AssetBundle.LoadAssetAsync`, loader phải biết vòng đời hiện tại và xử lý những asset/bundle đã nhận; nếu chỉ dừng coroutine mà bỏ một operation bên ngoài, có thể không có đường cleanup.
- Với `Addressables`, callback ở mục 10 cho kết quả stale gọi `ReleaseInstance` ngay khi hoàn tất.
- Nếu loader là service persistent, nó phải kiểm tra **scene/session ID** hoặc request generation trước khi áp kết quả lên GameObject mới.
- Nếu tài nguyên thuộc một service dùng chung, đóng một panel **không có quyền giải phóng** asset đang phục vụ panel khác.

Nguyên tắc: **từ chối kết quả không còn hợp lệ và vẫn dọn tài nguyên đã cấp phát**.

### 11.2. Gói nội dung có thể bị nhân bản

Một texture dùng cả trong scene tham chiếu trực tiếp, thư mục Resources và một bundle/Addressables group có thể khiến quá trình đóng gói hoặc nạp giữ các bản dữ liệu không cần thiết tùy dependency/layout. Đừng chỉ nhìn tên texture; hãy kiểm tra **Build Report**, Addressables Analyze/Build Layout và Memory Profiler theo công cụ/phiên bản package.

Khi muốn dùng nội dung chia sẻ, phải thiết kế ranh giới ownership và dependency phù hợp, tránh để hai pipeline đóng gói cùng asset vào nhiều nơi không cần thiết.

### 11.3. Pooling cần vòng đời dài hơn một lần Instantiate

Với object pool, bạn thường **giữ prefab/load handle** lâu hơn một lần sử dụng instance. Không `Release` bundle/addressable asset ngay sau khi tạo pool nếu các instance còn sống.

Cần phân biệt:

- **Trả clone về pool:** GameObject tạm không active nhưng asset vẫn cần được giữ.
- **Xóa pool:** Destroy/Release các instance theo API tạo, sau đó giải phóng handle của prefab dùng chung.
- **Đổi scene:** quyết định pool thuộc scene hay game session; nếu service persistent, tránh giữ tham chiếu tới object scene đã unload.

## 12. Kiểm thử và đo hiệu năng

### 12.1. Ma trận tối thiểu

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T1 — Direct | Nhấn Spawn Direct. | Cube xuất hiện từ reference Inspector; không dùng path string. |
| T2 — Resources | Nhấn Spawn Resources với `Demo/ResourceOrb`. | Sphere xuất hiện; Clear xóa instance. |
| T3 — Path sai | Đổi Resources Path thành `Demo/Missing`. | Log lỗi, không tạo prefab null. |
| T4 — Bundle đúng | Build bundle cho target, nhấn Spawn Bundle. | Đọc file bundle và tạo prefab như cấu hình. |
| T5 — Bundle sai | Sai bundle file hoặc asset name. | Log lỗi, không sử dụng asset null; dọn container đã mở nếu có. |
| T6 — Addressables | Build content, Spawn Addressable. | Prefab xuất hiện; Clear gọi ReleaseInstance. |
| T7 — Spam click | Bấm Spawn Addressable nhiều lần nhanh. | Chỉ instance của request mới nhất được giữ; kết quả cũ release. |
| T8 — Đổi scene khi đang tải | Bắt đầu tải, đóng panel/chuyển scene. | Kết quả muộn không cập nhật object chết; handle được cleanup. |
| T9 — Mở/đóng nhiều lần | Lặp lại 20 lượt tải rồi Clear. | Không tăng không kiểm soát số instance/handle còn giữ. |
| T10 — Player build | Build cho thiết bị đích. | Asset/path/catalog hoạt động theo chính platform, không chỉ Editor. |

### 12.2. Đo đúng thứ

- **CPU Profiler:** thời gian load, instantiate, Awake/OnEnable và spike giữa frame. Với tài nguyên lớn, đo cả thời điểm parse, giải nén và tạo component.
- **Memory Profiler:** managed allocations, Unity native objects, textures/meshes và tài nguyên còn reference sau Clear.
- **Build Report / Addressables Build Layout:** asset nào nằm trong player/bundle, kích thước gói, dependency chung hay bị trùng.
- **Frame Debugger / GPU profiling:** khi asset là texture/mesh/shader lớn, kiểm tra phần render; thao tác tải đúng không có nghĩa FPS đã đạt.
- **Device test:** lưu ý memory budget, I/O, tốc độ giải nén, tải mạng, mất kết nối và cache.

Đừng kết luận “memory leak” chỉ vì bộ nhớ không giảm ngay sau `Destroy` hoặc `Release`: allocator, cache, GC và asset references có thể giữ bộ nhớ tạm thời. Để kết luận, lặp chu kỳ có kiểm soát, kiểm tra các object/handle còn sống và so sánh snapshot trước–sau theo cùng điều kiện.

### 12.3. Câu hỏi để review code loader

Trước khi merge một hệ thống tải asset, hãy trả lời:

1. **Ai tạo yêu cầu?** Scene, UI, service hay pool?
2. **Asset được định danh bằng gì?** Serialized reference, Resources path, bundle + asset name, hay address/key?
3. **Tải có thất bại được không?** Nếu có, UI và gameplay fallback ra sao?
4. **Nếu người chơi đổi lựa chọn/scene giữa chừng?** Kết quả cũ được xử lý thế nào?
5. **Ai dọn?** Destroy, Unload, Release hay ReleaseInstance, theo API đã cấp phát?
6. **Có consumer chia sẻ không?** Nếu có, ai giữ refcount/handle?
7. **Bản build có thực sự chứa hoặc truy cập được nội dung?** Tên asset, platform bundle và catalog đã được test chưa?

## 13. Bài tập vận dụng

### Bài 1 — Chọn phương án

Một game có ba loại nội dung: (A) UI Pause prefab luôn dùng; (B) 200 skin người chơi có thể mua và chỉ tải khi mở cửa hàng; (C) một vài icon hỗ trợ menu prototype. Chọn cơ chế hợp lý cho từng loại và giải thích theo build, thời điểm tải và dọn.

### Bài 2 — Đường dẫn Resources

Prefab ở `Assets/Art/Resources/Enemies/Bat.prefab`. Người học viết:

```csharp
Resources.Load<GameObject>(
    "Assets/Art/Resources/Enemies/Bat.prefab"
);
```

Vì sao không đúng? Viết lại path, và cho biết nếu prefab bị đổi tên trong Project mà không sửa code thì có thể xảy ra gì.

### Bài 3 — Bundle container và asset

Một prefab từ bundle đã được Instantiate thành ba clone; code gọi `bundle.Unload(true)` ngay sau đó. Có rủi ro gì? Khi nào `Unload(false)` phù hợp hơn, và cần dọn thêm những gì?

### Bài 4 — Release handle quá sớm

Một loader:

1. `LoadAssetAsync<GameObject>("enemy")`;
2. `Instantiate(handle.Result)` ra 20 clone;
3. `Addressables.Release(handle)` ngay lập tức.

Hãy tìm lỗi ownership và đề xuất cách sửa bằng **giữ load handle** hoặc dùng `InstantiateAsync`/`ReleaseInstance`.

### Bài 5 — Cập nhật nội dung sau phát hành

Game đã phát hành trên mobile; đội ngũ muốn thêm một gói skin mới mà không phát hành player mới. Vì sao chỉ chuyển prefab sang thư mục Resources không giải quyết nhu cầu? Nêu các thành phần cần có nếu chọn Addressables remote.

### Gợi ý tự đối chiếu

**Bài 1:** A thường dùng serialized direct reference; B nên đánh giá Addressables để tải theo nhu cầu và quản lý catalog/handle; C có thể dùng Resources trong prototype nhỏ nếu đường dẫn tiện hơn Inspector. Không có nghĩa cả ba nhất thiết phải dùng ba hệ khác nhau.

**Bài 2:** path đúng là `Enemies/Bat` — tính từ thư mục Resources và bỏ extension. Nếu đổi tên Bat hoặc thư mục Enemies mà không sửa string, `Load` có thể trả null; direct serialized reference thường ít phụ thuộc string path hơn.

**Bài 3:** `Unload(true)` có thể làm invalid các object/asset vẫn đang dùng trong clone. Với gói nhỏ chỉ cần bỏ dữ liệu container nhưng giữ asset đã load, `Unload(false)` phù hợp hơn; vẫn cần Destroy clone khi hết dùng và giải phóng asset không còn reference theo vòng đời.

**Bài 4:** clone tạo bằng `Object.Instantiate` không tự tăng reference count của Addressables load handle. Giữ handle cho tới khi tất cả clone đã bị dọn, rồi Release một lần; hoặc tạo instance bằng `Addressables.InstantiateAsync` và ReleaseInstance từng quyền sở hữu tương ứng.

**Bài 5:** Resources nằm trong nội dung build, không tự tải asset mới từ server. Addressables remote cần nhóm/profile build–load path, bundle/catalog, hosting/CDN, pipeline cập nhật, xử lý lỗi tải và phiên bản tương thích. Nội dung phải được build và phân phối đúng platform.

## 14. Checklist hoàn thành

- [ ] Phân biệt asset trong Project, nội dung được đóng gói, asset đã load và instance đang hiện diện.
- [ ] Dùng tham chiếu trực tiếp cho asset cố định, không thêm loader phức tạp khi chưa cần.
- [ ] Hiểu `Resources` được đưa vào build, path tính từ thư mục Resources và không phải CDN.
- [ ] Biết AssetBundle có container, asset bên trong và dependency; build đúng target/version.
- [ ] Không nhầm `Unload(false)` với việc giải phóng toàn bộ memory hay `Unload(true)` với cleanup luôn an toàn.
- [ ] Addressables asset có address/group/profile đúng; local/remote content được build và test thực sự.
- [ ] Dùng `Addressables.Release` cho load handle hoặc `ReleaseInstance` cho instance handle đúng owner.
- [ ] Không release prefab asset handle khi clone thường hoặc pool vẫn cần dependencies.
- [ ] Kết quả tải muộn/stale được bỏ và cleanup; lỗi mạng/path/catalog có fallback.
- [ ] Kiểm tra asset duplication, dependency và kích thước build bằng công cụ phù hợp.
- [ ] Test nhiều chu kỳ spawn/clear, đổi scene, offline/remote và player build trên thiết bị đích.
- [ ] Dùng Profiler/Memory Profiler để xác định vấn đề đo được, không suy đoán từ một lần quan sát RAM.

**Kết luận:** tham chiếu trực tiếp thích hợp cho nội dung cố định và dễ kiểm soát; Resources tiện truy cập bằng path nhưng không tự mở rộng thành hệ phân phối; AssetBundle cho phép đóng gói riêng với trách nhiệm dependency và lifecycle; Addressables thêm địa chỉ logic và quản lý handle cho hệ thống tải theo nhu cầu. Chọn theo yêu cầu cập nhật, tải, chia sẻ tài nguyên và ngân sách thiết bị; với bất kỳ cách nào, **đúng ownership và đúng thời điểm cleanup** mới giúp GAME_UNITY hoạt động ổn định khi scene, prefab, âm thanh, hình ảnh và nội dung game ngày càng lớn.
